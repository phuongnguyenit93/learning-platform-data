# Thông báo tiến trình, kết quả cuối và tránh ghi đè trạng thái mới bằng trạng thái cũ

Một tác vụ nền trong ứng dụng Java/Spring có thể kéo dài từ vài giây tới nhiều phút. Người dùng cần biết tác vụ đã bắt đầu, đang chạy tới đâu và kết thúc với kết quả nào. Slack thread là nơi phù hợp để gom các cập nhật liên quan tới cùng một sự kiện. Tuy nhiên, khi nhiều worker xử lý song song hoặc retry, một cập nhật cũ có thể tới Slack muộn và ghi đè trạng thái mới hơn.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, hãy coi trạng thái trong cơ sở dữ liệu ứng dụng là nguồn sự thật, còn message Slack là bản trình bày trạng thái đó. Mỗi lần thay đổi trạng thái cần có phiên bản hoặc số thứ tự tăng dần; việc gửi tới Slack phải được tuần tự hóa theo từng message để cập nhật tiến trình không thể ghi đè kết quả cuối.

## 1. Phân biệt thông báo tiến trình và kết quả cuối

Một tác vụ có thể phát sinh nhiều loại cập nhật:

| Loại thông báo | Ví dụ | Mục đích |
| --- | --- | --- |
| Bắt đầu | `Đã tiếp nhận yêu cầu triển khai version 2.8.1` | Xác nhận tác vụ đã được hệ thống tiếp nhận |
| Tiến trình | `Đã build xong; đang chạy integration tests` | Cho biết tác vụ vẫn đang thực hiện và bước hiện tại |
| Cảnh báo | `Integration tests có 2 retry; đang thử lại` | Thông báo vấn đề có thể ảnh hưởng tiến trình |
| Kết quả cuối thành công | `Triển khai hoàn tất; health check đã PASS` | Đóng tác vụ với kết quả thành công |
| Kết quả cuối thất bại | `Triển khai thất bại tại bước migration` | Đóng tác vụ với kết quả thất bại và nơi xem log |

Không nên gửi một message mới cho mỗi thay đổi nhỏ nếu chúng chỉ làm channel nhiễu. Có hai cách trình bày thường dùng:

- **Cập nhật message gốc:** đăng một message khi bắt đầu, sau đó dùng `chat.update` để thay nội dung message đó theo tiến trình. Người đọc luôn thấy trạng thái mới nhất ở một vị trí.
- **Ghi các phản hồi trong thread:** đăng message gốc làm tiêu đề tác vụ, sau đó gửi từng bước bằng `chat.postMessage` với `thread_ts` trỏ tới message gốc. Cách này giữ lịch sử theo thời gian và hữu ích khi cần audit.

Có thể kết hợp hai cách: cập nhật message gốc thành bản tóm tắt trạng thái hiện tại, còn thread chứa một số mốc quan trọng như bắt đầu, retry, phê duyệt và kết quả cuối. Tránh đăng mọi heartbeat vào thread; chỉ gửi khi có thay đổi có ý nghĩa.

## 2. Lưu định danh message để quản lý vòng đời

Khi đăng message gốc bằng `chat.postMessage`, Slack trả về `channel` và `ts`. Lưu cả hai giá trị cùng mã tác vụ nội bộ. `ts` là định danh message trong channel và cũng được dùng làm `thread_ts` khi gửi phản hồi.

Một bản ghi theo dõi có thể chứa:

| Trường | Ý nghĩa |
| --- | --- |
| `taskId` | Mã tác vụ nội bộ, ổn định trong toàn bộ vòng đời |
| `channelId` | Channel Slack đã đăng message gốc |
| `rootMessageTs` | Timestamp của message gốc, dùng cho `chat.update` hoặc `thread_ts` |
| `status` | Trạng thái nghiệp vụ hiện tại |
| `version` | Số phiên bản tăng dần mỗi khi trạng thái thay đổi |
| `lastPublishedVersion` | Phiên bản mới nhất đã được xác nhận gửi tới Slack |
| `updatedAt` | Thời điểm trạng thái nghiệp vụ thay đổi |

Ràng buộc duy nhất trên `taskId` hoặc `incidentKey` giúp tránh tạo nhiều message gốc cho cùng một tác vụ khi worker retry. Nếu tác vụ cần gửi vào nhiều channel, lưu một bản ghi đích gửi riêng cho từng channel vì mỗi message có `ts` khác nhau.

Ví dụ đăng message gốc bằng Slack Java SDK:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Đang chuẩn bị triển khai payment-api version 2.8.1")
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

taskNotificationRepository.saveRootMessage(
    taskId,
    response.getChannel(),
    response.getTs()
);
```

Chỉ lưu `rootMessageTs` sau khi Slack xác nhận đăng thành công. Nếu request timeout và không biết message đã được đăng hay chưa, ghi trạng thái gửi chưa xác định và xử lý theo cơ chế đối soát/idempotency của ứng dụng; không tạo root message mới ngay lập tức mà không kiểm tra nguy cơ trùng.

## 3. Thiết kế state machine cho tác vụ

Trạng thái cần thể hiện tiến trình nghiệp vụ và giới hạn các chuyển đổi hợp lệ. Ví dụ:

```text
PENDING -> RUNNING -> SUCCEEDED
                   -> FAILED
                   -> CANCELLED
```

Nếu tác vụ có retry, có thể bổ sung `RETRY_WAIT` hoặc `RETRYING`, nhưng phải xác định rõ trạng thái này có quay lại `RUNNING` được hay không. Một tập trạng thái mẫu:

| Trạng thái | Nhóm | Có được xem là kết thúc? |
| --- | --- | --- |
| `PENDING` | Chờ xử lý | Không |
| `RUNNING` | Đang thực hiện | Không |
| `RETRY_WAIT` | Đang chờ retry | Không |
| `SUCCEEDED` | Kết quả cuối | Có |
| `FAILED` | Kết quả cuối | Có |
| `CANCELLED` | Kết quả cuối | Có |

Không dùng một phép so sánh thứ tự enum đơn giản để quyết định trạng thái mới có hợp lệ hay không. Chẳng hạn `FAILED` và `SUCCEEDED` đều là trạng thái cuối, nhưng chúng không có quan hệ lớn/nhỏ. Hãy kiểm tra chuyển đổi theo state machine: trạng thái hiện tại, trạng thái đích và điều kiện nghiệp vụ.

Khi tác vụ đã ở trạng thái cuối, mọi progress update đến muộn từ worker cũ phải bị từ chối. Nếu nghiệp vụ cho phép chạy lại sau kết quả cuối, nên tạo `taskRunId` hoặc `generation` mới cho lần chạy mới. Không mở lại cùng generation rồi để thông điệp progress từ lần chạy trước có thể tác động tới trạng thái mới.

## 4. Vì sao cập nhật cũ có thể ghi đè cập nhật mới?

Giả sử hai worker xử lý cùng tác vụ:

1. Worker A đọc trạng thái `RUNNING`, phiên bản 4.
2. Worker B hoàn tất tác vụ, cập nhật thành `SUCCEEDED`, phiên bản 5 và gửi kết quả cuối lên Slack.
3. Worker A tiếp tục sau một khoảng chờ và gửi progress `RUNNING` lên Slack.

Nếu cả hai worker gọi `chat.update` trực tiếp mà không có điều phối, message có thể kết thúc ở trạng thái `RUNNING` dù tác vụ đã thành công. Slack không biết phiên bản nghiệp vụ của ứng dụng và `chat.update` không cung cấp điều kiện compare-and-set theo `version` do ứng dụng định nghĩa.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant DB as Database
    participant S as Slack
    A->>DB: Đọc RUNNING v4
    B->>DB: Ghi SUCCEEDED v5
    B->>S: chat.update(SUCCEEDED)
    S-->>B: ok
    A->>S: chat.update(RUNNING cũ)
    S-->>A: ok
    Note over S: Message bị lùi về trạng thái cũ
```

Điểm quan trọng là response `ok` từ Slack chỉ cho biết request update được chấp nhận. Nó không bảo đảm nội dung update mới hơn về mặt nghiệp vụ. Vì thế, phải ngăn trạng thái cũ đi tới Slack sau trạng thái mới.

## 5. Dùng optimistic locking hoặc compare-and-set ở database

Mỗi thay đổi trạng thái cần tăng `version`. Worker chỉ được cập nhật nếu phiên bản nó đã đọc vẫn là phiên bản hiện tại và chuyển đổi trạng thái hợp lệ.

Ví dụ SQL compare-and-set:

```sql
UPDATE task_notification
SET status = :new_status,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE task_id = :task_id
  AND version = :expected_version
  AND status IN ('PENDING', 'RUNNING', 'RETRY_WAIT');
```

Nếu số dòng được cập nhật là `1`, thay đổi đã thắng và có phiên bản mới. Nếu là `0`, một worker khác đã thay đổi trạng thái hoặc trạng thái hiện tại không cho phép chuyển đổi đó. Worker cần đọc lại bản ghi, đánh giá trạng thái mới rồi quyết định bỏ qua hay thử lại theo nghiệp vụ. Không được gửi Slack update dựa trên dữ liệu cũ khi câu lệnh compare-and-set thất bại.

Với Spring Data JPA, có thể dùng `@Version` để bật optimistic locking:

```java
@Entity
class TaskNotification {
    @Id
    private String taskId;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private TaskStatus status;
}
```

Khi hai transaction cùng ghi một entity, transaction dùng version cũ sẽ gặp `OptimisticLockException` hoặc lỗi tương ứng của persistence provider. Bắt lỗi ở ranh giới transaction, đọc lại trạng thái hiện tại và không phát thông báo từ snapshot đã lỗi thời.

## 6. Tuần tự hóa việc gửi Slack theo từng message

Optimistic locking bảo vệ trạng thái trong database, nhưng chưa đủ nếu các request Slack đã được xếp lịch gửi đồng thời. Ví dụ, worker A cập nhật database phiên bản 4 thành công rồi bị chậm trước khi gửi; worker B ghi phiên bản 5 và gửi ngay. Sau đó request của A vẫn có thể tới Slack muộn.

Để bảo vệ message Slack, hãy tuần tự hóa các thao tác publish theo khóa `channelId + rootMessageTs` hoặc `taskId`:

1. Transaction ghi trạng thái mới và một bản ghi outbox cùng lúc.
2. Worker gửi outbox theo thứ tự tăng dần `version` cho từng khóa message.
3. Trước khi publish, worker lấy trạng thái mới nhất từ database; nếu event trong outbox đã cũ, bỏ qua và chỉ publish snapshot mới nhất.
4. Không cho hai worker cùng gửi update cho một root message tại cùng thời điểm. Có thể dùng partition key của message trong queue, distributed lock hoặc một dispatcher duy nhất theo key.
5. Nếu nhận `429`, giữ thứ tự của message key đó và chờ `Retry-After`; không để một update cũ vượt qua update mới trong lúc request đang chờ.

Không cần tuần tự hóa toàn bộ hệ thống. Mỗi task/message có thể được xử lý độc lập; chỉ các update cùng một root message cần có thứ tự nhất quán.

### Dùng transactional outbox

Không gọi Slack bên trong transaction nghiệp vụ rồi giả định hai hệ thống cùng commit. Ghi trạng thái và outbox record trong cùng transaction; một publisher riêng gửi tới Slack sau khi transaction commit. Cấu trúc outbox có thể gồm `taskId`, `messageKey`, `version`, `eventType`, `createdAt`, `publishedAt` và số lần thử.

Khi nhiều progress update đến nhanh, có thể coalesce chúng: giữ snapshot mới nhất cho mỗi message key thay vì gửi từng phiên bản trung gian. Tuy nhiên, không được loại bỏ mốc audit bắt buộc như phê duyệt, hủy tác vụ hoặc kết quả cuối. Những mốc cần lưu lịch sử có thể được ghi thành thread reply riêng.

## 7. Cập nhật message gốc bằng `chat.update`

Nếu muốn người đọc luôn thấy trạng thái mới nhất ở đầu thread, dùng `chat.update` với `channel` và `ts` đã lưu. Request thay thế nội dung message hiện tại; do đó phải tạo text/blocks từ snapshot trạng thái mới nhất.

```java
ChatUpdateResponse response = methods.chatUpdate(request -> request
    .channel(notification.channelId())
    .ts(notification.rootMessageTs())
    .text("SUCCEEDED: payment-api version 2.8.1 đã triển khai xong. "
        + "Health check: PASS. Run: " + notification.taskId())
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Nếu message gốc dùng Block Kit, hãy cập nhật `blocks` và top-level `text` cùng nhau. Nếu chỉ cập nhật `text` nhưng giữ các blocks cũ, nội dung trực quan có thể không còn khớp với fallback. Tạo cả hai từ cùng một đối tượng snapshot để tránh chênh lệch.

`chat.update` chỉ có thể cập nhật message mà token đang dùng có quyền sửa, thường là message do chính bot đăng. Cần bảo đảm ứng dụng có `chat:write` và dùng đúng channel/message timestamp. Nếu Slack từ chối update, giữ trạng thái nghiệp vụ trong database và retry hoặc đưa lỗi vào hàng đợi xử lý; không đảo ngược trạng thái tác vụ chỉ vì việc cập nhật giao diện thất bại.

## 8. Ghi tiến trình và kết quả cuối vào thread

Nếu cần lịch sử từng mốc, dùng `chat.postMessage` với `thread_ts` trỏ tới message gốc. Ví dụ:

```java
ChatPostMessageResponse progress = methods.chatPostMessage(request -> request
    .channel(notification.channelId())
    .threadTs(notification.rootMessageTs())
    .text("Đã hoàn tất integration tests; đang chạy smoke tests.")
);

if (!progress.isOk()) {
    throw new SlackDeliveryException(progress.getError());
}
```

Khi kết thúc, gửi một reply cuối có kết quả và mã tác vụ. Nếu đồng thời cập nhật message gốc, hãy dùng cùng snapshot và cùng quy tắc phiên bản. Một message cuối có thể nói rõ `SUCCEEDED`, `FAILED` hoặc `CANCELLED`, thời điểm hoàn tất và liên kết tới log.

Thread reply là lịch sử append-only nên không ghi đè nội dung progress trước đó. Dù vậy, vẫn cần kiểm soát thứ tự khi có nhiều worker: một reply `RUNNING` tới muộn sau reply `SUCCEEDED` sẽ khiến lịch sử trông như tác vụ vẫn chạy. Chỉ publisher được phép phát mốc trạng thái đã commit và phải giữ thứ tự version; nếu update đã lỗi thời, không đăng reply.

Không đăng reply cho mỗi phần trăm tiến trình hoặc heartbeat ngắn. Có thể gửi khi thay đổi phase, vượt ngưỡng thời gian, phát hiện vấn đề cần chú ý hoặc có kết quả cuối. Nhờ đó thread giữ được lịch sử hữu ích.

## 9. Chống cập nhật trùng và xử lý timeout

Mỗi thay đổi trạng thái nên có `eventId` hoặc khóa idempotency nội bộ, chẳng hạn `taskId + version`. Trước khi gửi, publisher kiểm tra event đã được publish chưa và chỉ đánh dấu `published` sau khi nhận phản hồi Slack thành công.

Tuy nhiên, có một khoảng không chắc chắn: Slack có thể đã nhận update nhưng response bị mất trên đường về. Khi retry, cùng một `chat.update` snapshot thường có tính chất idempotent về nội dung vì nó thay thế message bằng cùng text/blocks; với thread reply, retry có thể tạo reply trùng vì mỗi lần gọi là một message mới. Do đó:

- Với `chat.update`, retry cùng snapshot mới nhất và không gửi lại snapshot cũ.
- Với thread reply, lưu event ID, trạng thái gửi và cơ chế đối soát; chấp nhận rằng timeout có thể cần xử lý thủ công hoặc có nguy cơ reply trùng.
- Không tạo root message mới khi chỉ mất response của lần gửi đầu; đối soát trước để tránh tạo nhiều thread cho cùng task.
- Khi có trạng thái mới hơn trong database, bỏ qua retry của phiên bản cũ và gửi snapshot mới nhất.

Slack không cung cấp compare-and-set theo version tùy ý của ứng dụng cho `chat.update`. Bảo đảm chống ghi đè phải được thực hiện ở phía ứng dụng bằng database version, outbox có thứ tự và một publisher duy nhất theo message key.

## 10. Mô hình Java cho cập nhật có phiên bản

Một publisher nên nhận một snapshot đã được commit, không nhận chuỗi text tự do từ worker nghiệp vụ:

```java
record TaskSnapshot(
    String taskId,
    String channelId,
    String rootMessageTs,
    TaskStatus status,
    long version,
    String summary
) {}

void publishLatest(String taskId) {
    // Được gọi trong dispatcher đã tuần tự hóa theo taskId.
    TaskSnapshot latest = repository.loadSnapshot(taskId);

    if (latest.version() <= repository.lastPublishedVersion(taskId)) {
        return;
    }

    String text = renderFallback(latest);
    List<LayoutBlock> blocks = renderBlocks(latest);

    ChatUpdateResponse response = methods.chatUpdate(request -> request
        .channel(latest.channelId())
        .ts(latest.rootMessageTs())
        .text(text)
        .blocks(blocks)
    );

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }

    repository.markPublished(taskId, latest.version());
}
```

Đoạn code giả định dispatcher đã khóa hoặc partition theo `taskId`, repository đọc snapshot nhất quán và `markPublished` không làm giảm version đã ghi nhận. Nếu message được gửi tới nhiều channel, khóa và `lastPublishedVersion` cần được quản lý riêng cho từng đích.

Với progress event đến dồn dập, publisher có thể chờ một khoảng debounce ngắn rồi đọc snapshot mới nhất. Debounce chỉ giảm số lần gọi Slack; nó không thay thế kiểm soát version hoặc tuần tự hóa. Kết quả cuối cần được ưu tiên và publish ngay theo hàng đợi cùng message key.

## 11. Kiểm thử vòng đời và race condition

Kiểm thử nên tập trung vào những tình huống có thể khiến Slack hiển thị trạng thái cũ:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tác vụ bắt đầu và đăng root message | Lưu đúng `channelId` và `rootMessageTs` |
| Progress version 2 sau version 1 | Message hiển thị version 2 |
| Worker gửi progress version 3 sau khi DB đã có `SUCCEEDED` version 4 | Version 3 bị bỏ qua |
| Hai worker cùng cập nhật từ một expected version | Chỉ một compare-and-set thành công |
| Hai outbox event cho cùng message key | Publisher gửi theo thứ tự hoặc chỉ publish snapshot mới nhất |
| Final `FAILED` đã commit, worker cũ gửi `RUNNING` | Không có update hoặc reply cũ sau kết quả cuối |
| Slack trả `429` cho progress update | Chờ `Retry-After` và vẫn giữ thứ tự message key |
| `chat.update` timeout sau khi Slack có thể đã xử lý | Retry snapshot mới nhất; không gửi snapshot cũ |
| Thread reply timeout | Đối soát hoặc xử lý nguy cơ reply trùng theo event ID |
| Tác vụ được chạy lại | Generation/taskRun mới không nhận progress từ lần chạy cũ |
| Slack từ chối update do quyền hoặc message không hợp lệ | DB vẫn giữ trạng thái nghiệp vụ; lỗi publish được theo dõi riêng |

Nên có test tích hợp với mock Slack API để kiểm tra request `channel`, `ts`, `thread_ts`, text và blocks. Để kiểm tra race condition, dùng hai worker giả lập với barrier để điều khiển thứ tự commit và publish; xác nhận một trạng thái cuối không thể bị trạng thái tiến trình cũ ghi đè. Thử nghiệm trên workspace Slack riêng trước khi bật publisher ở production.

## 12. Nguyên tắc vận hành

- Lưu `channelId` và `rootMessageTs` ngay sau khi Slack xác nhận đăng message gốc.
- Dùng state machine để xác định trạng thái hợp lệ; coi `SUCCEEDED`, `FAILED` và `CANCELLED` là trạng thái cuối của một lần chạy.
- Tăng `version` mỗi lần trạng thái nghiệp vụ thay đổi và dùng optimistic locking/compare-and-set.
- Ghi trạng thái và outbox trong cùng transaction; publish theo thứ tự trên từng message key.
- Khi cập nhật root, tạo `text` và `blocks` từ cùng snapshot rồi gọi `chat.update`.
- Khi cần lịch sử, dùng thread reply với `thread_ts` và chỉ phát sự kiện đã commit theo đúng thứ tự.
- Bỏ qua progress event lỗi thời; không để worker cũ thay thế kết quả cuối.
- Xử lý timeout và retry theo loại thao tác; `chat.update` có thể retry snapshot, thread reply cần chống trùng riêng.
- Theo dõi riêng trạng thái nghiệp vụ và trạng thái gửi Slack; lỗi hiển thị không làm thay đổi kết quả tác vụ.

Khi database quản lý phiên bản trạng thái và publisher tuần tự hóa việc gửi theo message, Slack thread sẽ phản ánh đúng tiến trình và kết quả cuối. Người nhận có thể theo dõi một tác vụ xuyên suốt mà không gặp tình huống thông báo cũ làm sai lệch trạng thái mới nhất.
