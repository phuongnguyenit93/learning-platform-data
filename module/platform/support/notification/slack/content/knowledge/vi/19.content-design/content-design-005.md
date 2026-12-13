# Chọn bản tin mới, cập nhật tin cũ hoặc thêm phản hồi trong thread

Khi một sự kiện nghiệp vụ thay đổi, ứng dụng Slack cần quyết định nên tạo message mới, cập nhật message đã gửi hay thêm reply vào thread hiện có. Ba cách này tạo ra trải nghiệm rất khác nhau: message mới thu hút sự chú ý như một sự kiện độc lập; cập nhật giữ một bản tin đại diện cho trạng thái mới nhất; reply lưu diễn biến và trao đổi dưới một message gốc. Chọn sai cách có thể làm channel ngập thông báo lặp, che mất lịch sử hoặc khiến người trực không biết đâu là trạng thái hiện tại.

Trong ứng dụng Java/Spring, quyết định này nên dựa trên ý nghĩa của event và vòng đời của đối tượng được theo dõi, ví dụ incident, payment, deployment hoặc job. Hãy lưu tham chiếu message Slack gồm workspace, channel và timestamp; sau đó dùng `chat.postMessage` để tạo bản tin, `chat.update` để sửa message của ứng dụng hoặc `chat.postMessage` với `thread_ts` để thêm reply. Incoming Webhook phù hợp cho gửi một chiều; nếu cần cập nhật message hoặc quản lý thread có kiểm soát, Slack Web API thường phù hợp hơn.

```mermaid
flowchart TD
    A[Event moi tu nghiep vu] --> B[Tim delivery/message reference]
    B --> C{Da co message goc?}
    C -->|Chua| D{Su kien doc lap?}
    D -->|Co| E[chat.postMessage tao message moi]
    D -->|Khong| F[Cho du lieu hoac tao delivery theo policy]
    C -->|Co| G{Can cap nhat trang thai chinh?}
    G -->|Co| H[chat.update message goc]
    G -->|Khong| I{La mot moc dien bien?}
    I -->|Co| J[chat.postMessage voi thread_ts]
    I -->|Khong| K[Coalesce hoac suppress]
    E --> L[Luu channel va ts]
    H --> M[Luu revision va trang thai]
    J --> N[Luu ts cua reply]
```

## 1. Ba lựa chọn tạo ra ba kiểu thông tin

| Cách gửi | Slack method | Ý nghĩa với người đọc | Khi phù hợp |
|---|---|---|---|
| Message mới | `chat.postMessage` không có `thread_ts` | Một sự kiện hoặc thông báo độc lập trong channel | Incident mới, deploy mới, báo cáo định kỳ mới |
| Cập nhật message cũ | `chat.update` | Thay nội dung của message đã gửi để phản ánh trạng thái hiện tại | Một cảnh báo đang mở chuyển sang acknowledged/resolved, tiến độ của cùng một đối tượng |
| Reply trong thread | `chat.postMessage` có `thread_ts` | Thêm một mốc diễn biến dưới message gốc | Ghi nhận người nhận xử lý, kết quả điều tra, các bước khắc phục |

Không nên chọn phương thức chỉ dựa trên việc event đến sau event khác. Hãy hỏi event mới có đại diện cho một sự kiện độc lập, có thay đổi trạng thái của cùng một bản tin, hay là một mốc diễn biến cần lưu lại. Một incident có thể dùng kết hợp: message gốc làm bản tóm tắt trạng thái hiện tại, `chat.update` sửa phần tóm tắt, còn reply ghi lại các mốc quan trọng.

## 2. Khi nào nên tạo message mới?

Tạo message mới khi người nhận cần nhận biết một sự kiện độc lập và việc thêm một dòng thông báo mới có ý nghĩa. Ví dụ:

- Một incident mới được mở, có incident ID khác.
- Một deployment mới bắt đầu, có release/version riêng.
- Một báo cáo ngày mới được tạo.
- Một giao dịch khác gặp lỗi, cần người trực xử lý riêng.
- Một dịch vụ mới chuyển sang trạng thái degraded.

Message mới nên có đủ thông tin để người đọc hiểu sự kiện mà không cần tìm message cũ: tên sự kiện, mã đối tượng, môi trường, mức độ và hành động cần thực hiện. Nếu có một message cũ cùng incident nhưng event mới chỉ là cập nhật trạng thái, hãy cân nhắc update hoặc thread thay vì tạo thêm message độc lập.

Ví dụ gửi message mới bằng Slack Java SDK:

```java
var response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("[HIGH] Incident INC-2081 vừa được mở trong production.")
    .blocks(blocks)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

String messageTs = response.getTs();
String actualChannelId = response.getChannel();
```

Message mới không truyền `thread_ts`. Sau khi Slack trả `ok: true`, lưu `channel` và `ts` để những event tiếp theo có thể tìm đúng bản tin gốc. Lưu `ts` dưới dạng chuỗi; không chuyển sang `double` hoặc tự dựng timestamp.

Không gửi một message mới cho mọi lần poll trạng thái. Nếu hệ thống kiểm tra incident mỗi vài giây, chỉ phát event khi có thay đổi đáng kể hoặc khi policy yêu cầu nhắc lại. Nếu không, channel sẽ nhận hàng loạt message gần giống nhau và người trực khó nhận ra thay đổi thật sự.

## 3. Khi nào nên cập nhật message đã gửi?

Dùng `chat.update` khi message hiện có là bản tin đại diện cho một đối tượng và nội dung cần phản ánh trạng thái mới nhất của chính đối tượng đó. Ví dụ, message incident ban đầu hiển thị “Đang điều tra”; sau đó ứng dụng cập nhật thành “Đã xác định nguyên nhân”; cuối cùng cập nhật thành “Đã khôi phục”. Người đọc luôn thấy trạng thái hiện tại ở cùng vị trí trong channel.

Các trường hợp phù hợp:

- Cảnh báo có vòng đời rõ ràng như `OPEN → ACKNOWLEDGED → RESOLVED`.
- Một deployment status card cần thay tiến độ phần trăm hoặc trạng thái.
- Một job summary cần cập nhật kết quả cuối cùng.
- Một bản tin tổng hợp có cùng định danh và được refresh theo lịch.

Ví dụ update message:

```java
var response = methods.chatUpdate(request -> request
    .channel(channelId)
    .ts(originalMessageTs)
    .text("[RESOLVED] Incident INC-2081 đã được khôi phục.")
    .blocks(updatedBlocks)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

`channel` và `ts` phải xác định đúng message đã được tạo. Với Slack Web API, app/token chỉ có thể cập nhật message mà danh tính gọi API có quyền cập nhật, thường là message do chính bot/user đó đăng. Không thể tùy ý sửa message của người khác. Cần dùng đúng workspace và token đã tạo message; kiểm tra quyền và response thực tế của method.

`chat.update` thay nội dung message được chỉ định. Hãy gửi đầy đủ text/blocks mà ứng dụng muốn message có sau cập nhật; đừng giả định Slack sẽ tự ghép block mới vào block cũ. Nếu bỏ trường hoặc gửi nội dung không nhất quán, message có thể mất phần hiển thị trước đó. Giữ fallback `text` có ý nghĩa khi message dùng Block Kit.

### Cập nhật có nên ghi lại lịch sử không?

Update giúp channel gọn, nhưng người đọc có thể không còn thấy các trạng thái trước đó ngay trên message hiện tại. Nếu lịch sử chuyển trạng thái có giá trị điều tra hoặc audit, lưu các revision trong database và/hoặc thêm reply cho những mốc quan trọng. Không nên phụ thuộc vào nội dung hiện tại của Slack message làm bản ghi audit duy nhất.

## 4. Khi nào nên thêm reply trong thread?

Dùng thread khi message gốc là một chủ đề hoặc đối tượng cần theo dõi, còn event mới là một diễn biến liên quan. Reply giữ các cập nhật dưới message gốc, tránh tạo nhiều message độc lập trong channel và giúp người đọc mở toàn bộ trao đổi khi cần.

Ví dụ các reply có ích:

- “Nhóm payments đã nhận xử lý lúc 10:05 UTC.”
- “Đã xác định lỗi do kết nối tới provider bị timeout.”
- “Đã rollback phiên bản 2.8.1; tỷ lệ lỗi đang giảm.”
- “Đã xác minh giao dịch và đóng incident.”

Gửi reply bằng `chat.postMessage` với `thread_ts` là timestamp của message gốc:

```java
var reply = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootMessageTs)
    .text("Nhóm payments đã nhận xử lý INC-2081.")
);

if (!reply.isOk()) {
    throw new SlackDeliveryException(reply.getError());
}

String replyTs = reply.getTs();
```

Mọi reply thuộc cùng thread đều dùng timestamp của message gốc làm `thread_ts`, không dùng timestamp của reply gần nhất. Response của mỗi reply có `ts` riêng. Lưu `replyTs` nếu sau này cần liên kết tới hoặc cập nhật chính reply đó.

Không tạo thread mới cho mọi event nhỏ. Nếu event chỉ là bản cập nhật trạng thái chính, có thể update message gốc; nếu event là một mốc cần lưu, reply vào thread. Với những thay đổi quan trọng, có thể vừa update phần tóm tắt trên root vừa thêm một reply ghi lại diễn biến.

## 5. Bảng quyết định chọn phương thức

| Câu hỏi | Chọn phương thức |
|---|---|
| Đây là sự kiện độc lập, có đối tượng hoặc incident ID mới? | Message mới |
| Đây là trạng thái mới nhất của cùng một cảnh báo hoặc đối tượng? | Update message gốc |
| Đây là một bước điều tra, xác nhận, hành động hoặc trao đổi liên quan tới message gốc? | Reply trong thread |
| Cần giữ trạng thái hiện tại và đồng thời lưu các mốc quan trọng? | Update root + reply có chọn lọc |
| Event lặp lại, không thay đổi trạng thái và không cần người nhận hành động? | Coalesce, digest hoặc suppress |
| Message gốc không còn tồn tại hoặc không có quyền cập nhật? | Theo policy: tạo message mới có liên kết tham chiếu, hoặc chuyển lỗi để xử lý |
| Không xác định được lần gửi trước đã thành công hay chưa? | Đối soát trạng thái trước khi tạo message mới |

Quyết định cần ổn định theo loại event. Không để mỗi worker tự suy luận khác nhau từ text hoặc timestamp. Hãy đưa loại hành động vào notification command hoặc policy service để mọi instance áp dụng cùng quy tắc.

## 6. Mô hình dữ liệu tham chiếu message

Để cập nhật hoặc reply đúng message, ứng dụng cần lưu tham chiếu Slack gắn với đối tượng nghiệp vụ. Một bản ghi có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `workspace_key` | Workspace Slack đã nhận thông báo |
| `recipient_key` | Người nhận logic trong cấu hình ứng dụng |
| `channel_id` | Conversation chứa message gốc |
| `root_message_ts` | Timestamp của message gốc |
| `last_reply_ts` | Timestamp reply gần nhất nếu ứng dụng cần theo dõi |
| `permalink` | Link tới message gốc nếu đã tra cứu |
| `business_key` | Incident ID, payment ID hoặc deployment ID |
| `message_purpose` | Loại bản tin, ví dụ `INCIDENT_SUMMARY` |
| `current_status` | Trạng thái nghiệp vụ cuối đã phản ánh |
| `revision` | Phiên bản nội dung đã áp dụng |
| `last_event_id` | Event cuối cùng đã xử lý |
| `updated_at` | Thời điểm cập nhật tham chiếu |

Khóa tìm kiếm nên gồm workspace, recipient/channel và business key. Một incident có thể có message riêng ở nhiều workspace hoặc channel; không chỉ lưu một `ts` toàn cục. Nếu cùng incident có nhiều loại bản tin, thêm `message_purpose` để không update nhầm summary bằng một message digest.

Ví dụ entity nội bộ:

```java
public record SlackMessageReference(
    String workspaceKey,
    String recipientKey,
    String channelId,
    String rootMessageTs,
    String lastReplyTs,
    String businessKey,
    String messagePurpose,
    String currentStatus,
    long revision
) {}
```

Không lưu bot token hoặc webhook URL trong message reference. Token được tra từ secret store theo workspace. `channel_id` và timestamp là metadata định tuyến, không phải thông tin xác thực.

## 7. Tạo quyết định nội dung tách khỏi Slack adapter

Không nên để event listener trực tiếp quyết định gọi `chat.postMessage`, `chat.update` hay reply bằng các nhánh rải rác. Tạo một policy layer trả về command rõ ràng; adapter chỉ thực hiện Slack API tương ứng.

Ví dụ command model:

```java
public enum MessageAction {
    POST_NEW,
    UPDATE_ROOT,
    REPLY_IN_THREAD,
    COALESCE,
    SUPPRESS
}

public record SlackMessageCommand(
    MessageAction action,
    String eventId,
    String workspaceKey,
    String recipientKey,
    String businessKey,
    String channelId,
    String rootMessageTs,
    String text,
    java.util.List<java.util.Map<String, Object>> blocks
) {}
```

Policy service có thể dựa trên loại event, trạng thái trước/sau, message reference và yêu cầu giữ lịch sử:

```java
public MessageAction chooseAction(
    NotificationEvent event,
    SlackMessageReference reference
) {
    if (reference == null) {
        return MessageAction.POST_NEW;
    }

    if (event.isDuplicateOf(reference.lastEventId())) {
        return MessageAction.SUPPRESS;
    }

    if (event.changesCurrentSummary()) {
        return MessageAction.UPDATE_ROOT;
    }

    if (event.isMeaningfulTimelineEntry()) {
        return MessageAction.REPLY_IN_THREAD;
    }

    return MessageAction.COALESCE;
}
```

Các method như `isDuplicateOf`, `changesCurrentSummary` và `isMeaningfulTimelineEntry` là logic nghiệp vụ minh họa. Trong ứng dụng thực tế, định nghĩa rõ event type và state transition; không suy ra hành động từ việc hai chuỗi text có giống nhau hay không.

## 8. Triển khai sender cho ba hành động

Sender nhận command và gọi đúng method. Ví dụ khung điều phối:

```java
public SlackSendResult execute(SlackMessageCommand command) throws Exception {
    return switch (command.action()) {
        case POST_NEW -> postNew(command);
        case UPDATE_ROOT -> updateRoot(command);
        case REPLY_IN_THREAD -> replyInThread(command);
        case COALESCE, SUPPRESS -> SlackSendResult.notSent(command.action().name());
    };
}

private SlackSendResult postNew(SlackMessageCommand command) throws Exception {
    var response = methods.chatPostMessage(request -> request
        .channel(command.channelId())
        .text(command.text())
        .blocks(command.blocks())
    );
    return toResult(response);
}

private SlackSendResult updateRoot(SlackMessageCommand command) throws Exception {
    var response = methods.chatUpdate(request -> request
        .channel(command.channelId())
        .ts(command.rootMessageTs())
        .text(command.text())
        .blocks(command.blocks())
    );
    return toResult(response);
}

private SlackSendResult replyInThread(SlackMessageCommand command) throws Exception {
    var response = methods.chatPostMessage(request -> request
        .channel(command.channelId())
        .threadTs(command.rootMessageTs())
        .text(command.text())
        .blocks(command.blocks())
    );
    return toResult(response);
}
```

Đây là ví dụ cấu trúc; kiểu response, builder và overload `blocks` cần được đối chiếu với phiên bản Slack Java SDK trong dự án. `toResult` cần kiểm tra `isOk()`, lấy `error` khi thất bại và lấy `channel`/`ts` khi thành công. Với `UPDATE_ROOT`, lưu revision mới; với `POST_NEW`, tạo message reference mới; với `REPLY_IN_THREAD`, lưu timestamp reply nếu cần theo dõi.

Không gọi `chat.update` khi `rootMessageTs` rỗng hoặc thuộc workspace/channel khác. Không gọi reply khi chưa có root message reference hợp lệ. Những trường hợp này là lỗi dữ liệu định tuyến và nên được xử lý trước khi gửi.

## 9. Kết hợp update root và reply để giữ cả trạng thái lẫn lịch sử

Với incident quan trọng, một cách trình bày hiệu quả là:

- Root message luôn hiển thị trạng thái hiện tại, severity, owner và liên kết runbook.
- Reply ghi lại các mốc có ý nghĩa như nhận xử lý, xác định nguyên nhân, rollback và xác minh phục hồi.

Ví dụ root ban đầu:

```text
[HIGH] INC-2081 — Payment service degraded
Status: OPEN
Owner: Unassigned
Started: 10:00 UTC
Action: Kiểm tra lỗi timeout với payment provider.
```

Khi nhóm trực nhận xử lý, có thể cập nhật root:

```text
[HIGH] INC-2081 — Payment service degraded
Status: ACKNOWLEDGED
Owner: payments-on-call
Started: 10:00 UTC
Action: Đang kiểm tra lỗi timeout với payment provider.
```

Đồng thời thêm reply:

```text
10:05 UTC — payments-on-call đã nhận xử lý. Đang kiểm tra log provider và request ID liên quan.
```

Khi incident phục hồi, update root thành `RESOLVED` và thêm một reply tóm tắt nguyên nhân/biện pháp nếu cần lưu timeline. Không cần reply cho mọi thay đổi nhỏ như cập nhật phần trăm tiến độ mỗi giây; có thể chỉ update root hoặc coalesce các lần thay đổi.

## 10. Kiểm soát thứ tự và cập nhật đồng thời

Khi nhiều event của cùng incident đến gần nhau, hai worker có thể cùng đọc revision cũ rồi gọi `chat.update`. Worker xử lý event cũ có thể hoàn tất sau worker xử lý event mới và ghi đè trạng thái mới hơn. Slack không tự biết revision nghiệp vụ nào mới nhất.

Để tránh cập nhật ngược:

- Gắn `eventVersion` hoặc sequence number tăng dần cho mỗi business key.
- Claim/serialize việc gửi theo khóa `(workspace, channel, businessKey, messagePurpose)`.
- Chỉ áp dụng update nếu version lớn hơn version đã lưu.
- Dùng optimistic locking (`revision`) trong database.
- Không để nhiều worker cùng update một root message đồng thời.
- Nếu event đến sai thứ tự, lưu lại và chỉ áp dụng trạng thái hợp lệ theo state machine.

Ví dụ kiểm tra version trước khi cập nhật:

```java
public boolean applyUpdate(
    String referenceId,
    long incomingVersion,
    String newStatus
) {
    return repository.updateIfVersionIsOlder(
        referenceId,
        incomingVersion,
        newStatus
    );
}
```

`updateIfVersionIsOlder` nên là câu lệnh update có điều kiện nguyên tử, chẳng hạn `WHERE revision < :incomingVersion`. Nếu không cập nhật được vì version đã bằng hoặc lớn hơn, coi event là stale/duplicate theo policy. Không chỉ kiểm tra version trong JVM vì các replica khác không chia sẻ bộ nhớ.

Với thread reply, thứ tự timeline cũng có thể quan trọng. Nếu nhiều worker gửi reply đồng thời, thứ tự hiển thị có thể khác thứ tự event nghiệp vụ. Có thể phân vùng queue theo incident key và xử lý tuần tự các timeline entry cần giữ thứ tự.

## 11. Idempotency và timeout của từng hành động

Ba hành động có rủi ro retry khác nhau:

| Hành động | Nếu timeout sau khi Slack có thể đã nhận request | Hướng xử lý |
|---|---|---|
| `POST_NEW` | Có thể đã tạo message nhưng ứng dụng chưa nhận `ts` | Chuyển `UNKNOWN`, đối soát trước khi post lại |
| `UPDATE_ROOT` | Message có thể đã được cập nhật dù response mất | Có thể retry cùng channel/ts và cùng nội dung revision; không tạo message mới |
| `REPLY_IN_THREAD` | Có thể đã tạo reply nhưng ứng dụng chưa nhận `ts` | Chuyển `UNKNOWN`, đối soát trước khi reply lại để tránh trùng |

Tạo unique key nội bộ theo event, business key, recipient và action. Lưu trạng thái `PENDING`, `IN_FLIGHT`, `SENT`, `UNKNOWN`, `RETRY_WAIT` hoặc `FAILED`. Với `POST_NEW` và `REPLY_IN_THREAD`, một timeout sau khi gửi cần được xem là chưa xác định vì hai hành động này tạo message mới. `UPDATE_ROOT` nhắm vào cùng message nên retry cùng nội dung thường ít rủi ro hơn, nhưng vẫn phải giữ thứ tự revision.

Không giả định gửi `eventId` trong text sẽ khiến Slack tự deduplicate. Có thể thêm mã tham chiếu ngắn trong message để hỗ trợ tìm kiếm/đối soát, nhưng tính idempotency phải được quản lý trong ứng dụng.

## 12. Khi message gốc không còn cập nhật được

`chat.update` có thể thất bại nếu message không tồn tại, channel sai, token không có quyền hoặc message không thuộc danh tính được phép sửa. Không tự động chuyển mọi lỗi update thành `chat.postMessage`, vì việc đó có thể tạo nhiều bản tin đại diện cho cùng incident.

Khi gặp lỗi:

1. Kiểm tra `error` từ Slack và workspace/channel của reference.
2. Xác nhận message gốc còn tồn tại và token có quyền cập nhật message đó.
3. Kiểm tra reference có bị stale do channel/archive hoặc dữ liệu migration không.
4. Nếu message không thể cập nhật, áp dụng fallback đã định nghĩa: tạo message mới có liên kết tới incident/root cũ, hoặc yêu cầu can thiệp vận hành.
5. Lưu lý do fallback và tạo reference mới; không ghi đè lịch sử reference cũ.

Nếu channel đã archive hoặc bot bị remove, cần sửa recipient mapping/membership theo quy trình. Tạo message mới ở channel khác mà không xác minh có thể gửi dữ liệu tới nhóm không phù hợp.

## 13. Incoming Webhook có thể làm gì?

Incoming Webhook là cách gửi message một chiều tới channel được cấu hình. Nó phù hợp cho message mới với text hoặc Block Kit. Tuy nhiên, response webhook không cung cấp metadata phong phú như `chat.postMessage`, thường không trả channel ID và `ts` để ứng dụng quản lý vòng đời message.

Vì vậy:

- Dùng webhook khi chỉ cần gửi message mới và không cần giữ tham chiếu message để update/reply.
- Dùng Slack Web API khi cần `channel` và `ts` từ response, cập nhật message bằng `chat.update` hoặc thêm reply bằng `thread_ts`.
- Không giả định có thể thêm trường `ts`, `thread_ts` hoặc `channel` vào payload webhook để biến webhook thành API quản lý message.
- Nếu một luồng bắt đầu bằng webhook nhưng sau đó cần update, hãy chuyển luồng đó sang Web API hoặc thiết kế cơ chế tham chiếu được Slack hỗ trợ; không tự dựng timestamp.

## 14. Nội dung nên thay đổi như thế nào?

Khi update message, giữ cấu trúc ổn định để người đọc nhận ra bản tin. Các phần thường thay đổi:

- `Status`: `OPEN`, `ACKNOWLEDGED`, `INVESTIGATING`, `MITIGATING`, `RESOLVED`.
- `Owner`: người hoặc nhóm chịu trách nhiệm.
- `Last updated`: thời điểm trạng thái mới được xác nhận.
- `Action`: bước xử lý tiếp theo.
- `Impact`: phạm vi ảnh hưởng hiện tại nếu có thay đổi đáng kể.

Các phần thường nên giữ ổn định:

- Business key/incident ID.
- Tên service và môi trường.
- Liên kết tới runbook hoặc trang chi tiết.
- Mô tả ngắn sự kiện ban đầu.

Không đổi tiêu đề root thành một sự kiện hoàn toàn khác chỉ để tái sử dụng message. Nếu đối tượng nghiệp vụ khác hoặc incident mới, tạo message mới. Nếu nội dung cũ đã được giải quyết và một sự cố khác xuất hiện sau đó, không tái dùng root message đã đóng trừ khi đó là cùng một incident theo định nghĩa nghiệp vụ.

Với thread reply, mỗi reply nên có thời điểm hoặc mốc event, actor/service và kết quả. Tránh gửi log thô, stack trace dài hoặc nội dung lặp; liên kết tới hệ thống log có phân quyền sẽ phù hợp hơn.

## 15. Mention và broadcast reply

Reply trong thread mặc định giữ diễn biến trong thread. Slack hỗ trợ tùy chọn broadcast một reply ra channel trong những trường hợp được method cho phép, nhưng không nên bật theo mặc định. Broadcast làm reply xuất hiện nổi bật hơn trong channel và có thể gây nhiễu nếu dùng cho mọi mốc tiến độ.

Chỉ broadcast khi nội dung cần cả channel biết ngay, chẳng hạn incident đã phục hồi hoặc cần một quyết định chung. Các ghi chú điều tra, log tiến độ và trao đổi kỹ thuật thường nên ở trong thread. Mention user/group chỉ dùng khi recipient ID đã được xác minh và policy cho phép; không chèn `@here` hoặc `@channel` vào nội dung tùy ý.

Nếu dùng Slack Java SDK, kiểm tra tên builder tương ứng với `reply_broadcast` trong phiên bản SDK hiện tại. Không giả định tất cả phiên bản có cùng overload. Trong mọi trường hợp, broadcast chỉ thay đổi cách reply được hiển thị; nó không thay đổi việc reply phải dùng `thread_ts` của message gốc.

## 16. Quyền, giới hạn và các lỗi thường gặp

| Lỗi/tình huống | Nguyên nhân có thể | Hành động |
|---|---|---|
| `message_not_found` hoặc lỗi tương đương | `ts` sai, message đã bị xóa hoặc channel không đúng | Đối chiếu reference và response ban đầu |
| `cant_update_message` hoặc lỗi quyền tương đương | Token không sở hữu message hoặc không được phép sửa | Dùng đúng bot/user identity đã đăng message hoặc fallback có kiểm soát |
| `not_in_channel` | Bot chưa tham gia channel | Mời bot vào channel hoặc sửa mapping |
| `channel_not_found` | Sai workspace/channel ID hoặc không có quyền truy cập | Kiểm tra workspace mapping và channel ID |
| `missing_scope` | Token thiếu scope cần thiết | Cập nhật OAuth scope và cài lại app theo quy trình |
| `invalid_blocks` / `invalid_arguments` | Payload update hoặc reply không hợp lệ | Validate Block Kit trước khi gọi API |
| HTTP 429 | Rate limit | Tôn trọng `Retry-After` và đưa lại queue |
| Timeout | Không rõ thao tác đã hoàn tất hay chưa | Phân biệt POST/reply với update; dùng `UNKNOWN` khi cần đối soát |

Mã lỗi chính xác tùy method và response. Luôn kiểm tra cả HTTP status và `ok`; không đánh dấu thành công chỉ vì HTTP 200. Không retry lỗi quyền hoặc payload sai theo vòng lặp vô hạn.

## 17. Kiểm thử quyết định nội dung và sender

Kiểm thử nên tách hai lớp: policy quyết định hành động và adapter thực thi Slack API.

**Unit test cho policy:**

- Không có message reference và incident mới → `POST_NEW`.
- Cùng incident chuyển `OPEN` sang `ACKNOWLEDGED` → `UPDATE_ROOT`.
- Cùng incident có mốc điều tra quan trọng → `REPLY_IN_THREAD`.
- Event trùng `lastEventId` → `SUPPRESS` hoặc xử lý duplicate theo policy.
- Event lặp không thay đổi summary → `COALESCE`.
- Incident mới có business key khác → `POST_NEW`.

**Unit test cho adapter:**

- `POST_NEW` gọi `chat.postMessage` không có `thread_ts`.
- `UPDATE_ROOT` gọi `chat.update` với đúng channel và root `ts`.
- `REPLY_IN_THREAD` gọi `chat.postMessage` với `thread_ts` bằng root timestamp.
- `ok: false` được chuyển thành lỗi có mã rõ ràng.
- Response thành công lưu `channel`, `ts` và revision tương ứng.

**Test thứ tự và concurrency:**

- Event version cũ đến sau không ghi đè revision mới.
- Hai worker không update cùng root đồng thời ngoài policy.
- Hai reply cần giữ thứ tự được xử lý theo partition business key.
- Timeout của post/reply chuyển `UNKNOWN`, không tạo message mới ngay.
- Timeout của update có thể retry cùng revision theo chính sách.

**Integration test:**

- Dùng workspace và channel thử nghiệm.
- Tạo root message, update root, thêm reply và xác minh cả ba hành vi.
- Kiểm tra broadcast reply chỉ bật ở loại event được phép.
- Xác nhận bot có thể update message do chính bot tạo.
- Không dùng channel production hoặc dữ liệu khách hàng thật để thử nghiệm.

## 18. Ví dụ tổng hợp: vòng đời một incident

Giả sử payment service phát event `IncidentOpened` với ID `INC-2081`. Router chọn workspace production và channel `payments-on-call`. Chưa có message reference nên policy chọn `POST_NEW`. Sender gọi `chat.postMessage`, Slack trả `channel` và `ts`; ứng dụng lưu root reference với trạng thái `OPEN` và revision 1.

Năm phút sau, người trực nhận xử lý. Event `IncidentAcknowledged` có cùng business key nhưng thay đổi trạng thái summary, nên policy chọn `UPDATE_ROOT`. Ứng dụng gọi `chat.update` với cùng channel và root timestamp, cập nhật owner và status thành `ACKNOWLEDGED`. Đồng thời, vì đây là mốc quan trọng, ứng dụng có thể thêm một reply “payments-on-call đã nhận xử lý” vào thread.

Khi nhóm xác định nguyên nhân và thực hiện rollback, các mốc điều tra được thêm thành reply trong thread. Root message chỉ cập nhật khi trạng thái hoặc hành động chính thay đổi đáng kể. Khi hệ thống ổn định, ứng dụng update root thành `RESOLVED` và thêm một reply tổng kết nếu cần. Incident mới có ID khác sẽ nhận message gốc mới.

Nếu một event cũ đến trễ sau khi incident đã resolved, revision check ngăn nó ghi đè root thành `INVESTIGATING`. Nếu `chat.update` timeout, worker retry cùng root timestamp và revision sau khi kiểm tra trạng thái; nếu reply timeout, delivery chuyển `UNKNOWN` để tránh thêm reply trùng. Khi người trực mở root message, họ thấy trạng thái cuối; khi mở thread, họ thấy các mốc xử lý có ý nghĩa.

Quy tắc này giữ channel có một bản tin đại diện cho mỗi đối tượng cần theo dõi, lưu các diễn biến quan trọng trong thread và dành message mới cho sự kiện độc lập. Nhờ policy tách khỏi Slack adapter và tham chiếu message được lưu bền vững, ứng dụng Java/Spring có thể điều chỉnh nội dung theo vòng đời nghiệp vụ mà không tạo quá nhiều message hoặc làm mất ngữ cảnh xử lý.
