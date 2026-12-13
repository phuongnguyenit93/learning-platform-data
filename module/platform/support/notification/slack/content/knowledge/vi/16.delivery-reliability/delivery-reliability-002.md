# Timeout sau khi Slack tiếp nhận và kết quả gửi chưa xác định

## 1. Vì sao timeout không đồng nghĩa với gửi thất bại?

Khi ứng dụng Java/Spring gửi thông báo tới Slack, client chờ response để biết request đã được xử lý hay chưa. Tuy nhiên, request và response đi qua mạng theo hai chiều độc lập. Slack có thể đã nhận và lưu message, nhưng response bị mất trên đường về do kết nối bị ngắt, proxy timeout, process khởi động lại hoặc client hết thời gian chờ.

Trong tình huống này, ứng dụng chỉ biết rằng nó không nhận được kết quả đúng hạn. Nó không biết chắc Slack đã đăng message hay chưa. Nếu retry ngay, người nhận có thể thấy hai message giống nhau. Nếu đánh dấu thất bại và bỏ qua, ứng dụng có thể làm mất một thông báo thực sự chưa được Slack tiếp nhận.

Đây là trạng thái **kết quả gửi chưa xác định** (*ambiguous delivery outcome*). Hệ thống thông báo đáng tin cậy phải lưu trạng thái này riêng, thực hiện đối soát khi có thể và áp dụng chính sách retry phù hợp.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng sử dụng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi cảnh báo đúng người nhận. Timeout có thể xuất hiện ở bất kỳ transport nào. Cách xử lý cần phân biệt rõ request chắc chắn chưa được gửi, response xác nhận thành công, response xác nhận lỗi và trường hợp không thể biết Slack đã tiếp nhận hay chưa.

## 2. Điều gì xảy ra trong một lần gửi bị timeout?

Một lần gọi `chat.postMessage` có thể diễn ra theo trình tự:

1. Worker đọc notification từ Outbox và tạo request.
2. HTTP client mở kết nối tới Slack và gửi request body.
3. Slack nhận request, xác thực token, kiểm tra channel và xử lý message.
4. Slack lưu message và tạo timestamp `ts`.
5. Slack gửi response thành công về phía ứng dụng.
6. Kết nối bị đứt trước khi ứng dụng đọc được response; client báo read timeout.

Ở bước cuối, message có thể đã xuất hiện trong channel dù ứng dụng ghi nhận exception. Ứng dụng không có `ts` vì response chứa timestamp chưa tới được client. Việc không có timestamp trong database không chứng minh message không tồn tại.

```mermaid
sequenceDiagram
    participant W as Spring worker
    participant S as Slack Web API
    W->>S: chat.postMessage(channel, text)
    S->>S: Validate and persist message
    S-->>W: Success response with ts
    Note over W: Response bị mất trước khi client nhận được
    W--xS: Client báo read timeout
    Note over W: Delivery outcome = UNKNOWN
```

Timeout cũng có thể xảy ra trước khi Slack nhận request, ví dụ lỗi kết nối ngay lúc thiết lập TCP. Nhưng nhiều HTTP client không thể chứng minh chính xác request body đã được gửi tới đâu khi lỗi xuất hiện. Vì vậy, nếu không có bằng chứng chắc chắn request chưa rời client, hãy xử lý bảo thủ như một kết quả chưa xác định.

## 3. Phân biệt các loại kết quả gửi

Không nên gom mọi exception thành `FAILED`. Ít nhất cần phân biệt các trường hợp sau:

| Kết quả | Điều ứng dụng biết | Trạng thái nên ghi |
| --- | --- | --- |
| Slack trả `ok: true` và có `ts` | Message đã được Slack xác nhận tạo. | `CONFIRMED_SENT` |
| Slack trả response `ok: false` | Slack đã trả kết quả lỗi cụ thể cho request. | `REJECTED` hoặc lỗi cấu hình tương ứng |
| Slack trả HTTP 429 kèm `Retry-After` | Request bị rate limit; Slack cho biết thời gian cần chờ. | `RETRY_WAIT` |
| Lỗi kết nối chắc chắn xảy ra trước khi gửi request | Có bằng chứng request chưa được chuyển đi. | `NOT_SENT` hoặc `RETRY_WAIT` |
| Read timeout sau khi request được dispatch | Không biết Slack đã lưu message hay chưa. | `UNKNOWN` |
| Process dừng sau khi gửi nhưng trước khi lưu response | Có thể Slack đã xử lý; trạng thái local chưa được cập nhật. | `UNKNOWN` khi phục hồi |

HTTP status thành công không đủ để kết luận Slack API đã chấp nhận nghiệp vụ. Với Web API, cần kiểm tra trường `ok` trong JSON response. Ngược lại, nếu không nhận được response, không thể suy ra `ok: false`.

Với lỗi HTTP 429, hãy đọc `Retry-After` và lên lịch gửi lại sau thời gian đó. Với timeout hoặc mất kết nối sau khi request có thể đã được gửi, hãy chuyển sang `UNKNOWN` và đối soát trước khi retry.

## 4. Vì sao không thể mặc định bảo đảm exactly-once?

Ứng dụng và Slack là hai hệ thống độc lập. Ứng dụng có thể lưu trạng thái gửi trong database của mình, còn Slack lưu message ở hệ thống của Slack. Không có một transaction phân tán chung bao trùm cả hai thao tác.

Giả sử Slack đã lưu message nhưng response bị mất. Ứng dụng không thể commit trạng thái `SENT` vì chưa nhận được xác nhận. Nếu retry, có thể tạo message thứ hai. Nếu không retry, có thể bỏ sót trường hợp Slack chưa nhận request. Đây là khoảng trống giữa trạng thái thực tế ở Slack và trạng thái mà ứng dụng quan sát được.

Vì vậy, cần chọn và mô tả rõ ngữ nghĩa giao nhận:

- **At-most-once:** tránh gửi trùng bằng cách không retry khi kết quả chưa rõ. Đổi lại, một số thông báo có thể không xuất hiện nếu request thực sự chưa tới Slack.
- **At-least-once:** retry để tăng khả năng cuối cùng có message. Đổi lại, có thể xuất hiện message trùng khi lần đầu đã được Slack tiếp nhận.
- **Exactly-once về mặt hiển thị:** không thể mặc định đạt được chỉ bằng một lần gọi HTTP và một bảng Outbox. Cần cơ chế đối soát, khóa định danh ổn định và giới hạn trùng ở tầng ứng dụng; ngay cả khi đó vẫn phải hiểu rõ giới hạn của API và cửa sổ lỗi.

Với cảnh báo nghiêm trọng, nhiều hệ thống ưu tiên at-least-once kèm phát hiện trùng. Với thông báo tham khảo ít quan trọng, at-most-once có thể phù hợp hơn. Chính sách cần dựa trên tác động của việc mất tin và việc người nhận thấy tin trùng.

## 5. Lưu trạng thái delivery trước và sau khi gọi Slack

Outbox giúp bảo đảm sự kiện thông báo không bị mất giữa transaction nghiệp vụ và worker gửi. Tuy nhiên, chỉ có Outbox là chưa đủ để xử lý timeout sau khi Slack tiếp nhận. Cần một bản ghi delivery/attempt theo dõi từng lần gọi ra bên ngoài.

Một mô hình dữ liệu tham khảo:

| Trường | Mục đích |
| --- | --- |
| `notificationId` | ID ổn định của thông báo trong ứng dụng. |
| `tenantId` | Tenant sở hữu thông báo. |
| `installationId` và `teamId` | Slack installation/workspace đã được xác minh. |
| `destinationId` và `channelId` | Đích gửi đã được router chọn. |
| `transport` | `WEB_API` hoặc `INCOMING_WEBHOOK`. |
| `attemptId` và `attemptNumber` | Nhận diện một lần dispatch cụ thể. |
| `payloadHash` | Hash của nội dung chuẩn hóa để đối chiếu lần retry. |
| `state` | Trạng thái hiện tại của delivery. |
| `messageTs` | Timestamp Slack trả về nếu đã xác nhận hoặc tìm thấy khi đối soát. |
| `dispatchedAt`, `lastCheckedAt` | Thời điểm gửi và lần đối soát gần nhất. |
| `lastErrorCode` | Mã lỗi đã chuẩn hóa, không chứa secret. |

Trước khi gọi Slack, worker ghi nhận `attemptId`, `attemptNumber`, `payloadHash` và chuyển trạng thái sang `IN_FLIGHT`. Sau khi nhận response thành công, lưu `messageTs` và chuyển sang `CONFIRMED_SENT`. Nếu nhận response lỗi rõ ràng, phân loại lỗi. Nếu timeout sau dispatch hoặc process phục hồi thấy một attempt bị bỏ dở, chuyển sang `UNKNOWN`.

Không lưu bot token, webhook URL hoặc upload URL trong bản ghi delivery. Chỉ lưu tham chiếu tới secret manager. Payload hash giúp nhận diện nội dung, nhưng không thay thế `notificationId`: hai notification khác nhau có thể có nội dung giống nhau.

## 6. State machine cho kết quả chưa xác định

Một state machine rõ ràng ngăn worker retry tùy tiện:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT: claim attempt
    IN_FLIGHT --> CONFIRMED_SENT: success response
    IN_FLIGHT --> REJECTED: definitive API error
    IN_FLIGHT --> RETRY_WAIT: known retryable response
    IN_FLIGHT --> UNKNOWN: timeout / lost response
    UNKNOWN --> RECONCILING: start lookup
    RECONCILING --> CONFIRMED_SENT: matching message found
    RECONCILING --> RETRY_WAIT: absence verified and policy allows retry
    RECONCILING --> MANUAL_REVIEW: cannot establish outcome
    RETRY_WAIT --> IN_FLIGHT: retry due
```

Ý nghĩa các trạng thái:

- `PENDING`: notification đã được lưu và chờ worker xử lý.
- `IN_FLIGHT`: một attempt đang được thực hiện.
- `CONFIRMED_SENT`: Slack đã xác nhận thành công hoặc đối soát tìm được message khớp.
- `REJECTED`: Slack trả lỗi xác định cần sửa dữ liệu, quyền hoặc cấu hình.
- `RETRY_WAIT`: đã biết có thể retry và thời điểm retry tiếp theo.
- `UNKNOWN`: request có thể đã được Slack tiếp nhận nhưng ứng dụng chưa có kết quả.
- `RECONCILING`: đang tìm message tương ứng trong Slack.
- `MANUAL_REVIEW`: không đủ bằng chứng để tự quyết định gửi lại an toàn.

Các chuyển trạng thái cần được cập nhật có điều kiện trong database, ví dụ compare-and-set theo `attemptId` hoặc version. Điều này ngăn worker cũ ghi đè trạng thái mà worker khác đã xác nhận.

## 7. Gắn định danh ổn định vào nội dung thông báo

Muốn đối soát một message sau timeout, ứng dụng cần tìm ra dấu hiệu nhận diện duy nhất. Có thể đưa `notificationId` hoặc mã tham chiếu rút gọn vào phần context của Block Kit hoặc cuối fallback text.

Ví dụ:

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] Tác vụ EXP-8241 thất bại. Tham chiếu thông báo: ntf-7f2a91.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Tác vụ xuất báo cáo thất bại*\nĐã xử lý 8.200/10.000 bản ghi."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Notification ID: ntf-7f2a91"
        }
      ]
    }
  ]
}
```

ID cần ổn định qua các lần retry của cùng một notification và không được tái sử dụng cho sự kiện khác. Không đưa thông tin cá nhân hoặc dữ liệu bí mật vào marker. Nếu không muốn hiển thị ID kỹ thuật, có thể dùng một mã tham chiếu ngắn có thể tra ngược trong hệ thống nội bộ; vẫn cần bảo đảm nó có thể tìm thấy trong message history.

Slack Web API có hỗ trợ metadata cho message trong một số luồng, nhưng chỉ dùng khi app, scope và API version phù hợp. Không giả định metadata là cơ chế idempotency hoặc có thể truy vấn mà không cần quyền tương ứng. Một marker hiển thị trong nội dung thường dễ đối soát hơn khi chưa có hạ tầng metadata.

## 8. Đối soát message bằng Slack Web API

Với `chat.postMessage`, nếu timeout khiến ứng dụng không nhận được `ts`, một cách đối soát là đọc lịch sử channel và tìm message chứa marker ổn định. Có thể sử dụng phương thức đọc hội thoại phù hợp, ví dụ `conversations.history`, và nếu thông báo nằm trong thread thì xem xét `conversations.replies`.

Quy trình đối soát:

1. Xác định chính xác installation, workspace và channel đã dùng trong attempt.
2. Lấy khoảng thời gian quanh `dispatchedAt`, có thêm biên an toàn cho sai lệch đồng hồ.
3. Đọc các message trong channel theo pagination; không chỉ xem trang đầu.
4. So sánh marker `notificationId`, bot/user ID của tác giả, loại sự kiện và nội dung/hash phù hợp.
5. Nếu tìm thấy đúng một message, lưu `channel` và `ts`, chuyển delivery sang `CONFIRMED_SENT`.
6. Nếu tìm thấy nhiều message khớp, ghi nhận duplicate và chọn một message chuẩn theo chính sách; không tiếp tục retry.
7. Nếu không tìm thấy, chỉ kết luận chưa gửi khi phạm vi truy vấn đầy đủ, quyền đọc hợp lệ và chính sách đối soát cho phép.

Đối soát cần các OAuth scope đọc lịch sử phù hợp với loại channel, cùng quyền truy cập conversation. Bot thường cần tham gia channel để đọc lịch sử channel đó; private channel yêu cầu quyền truy cập tương ứng. Không tự thêm scope đọc rộng nếu sản phẩm không cần. Nếu app chỉ có `chat:write`, nó có thể không đủ quyền để tự xác minh message đã được tạo hay chưa.

Không tìm thấy message trong một response không phải lúc nào cũng là bằng chứng chắc chắn message chưa tồn tại. Có thể truy vấn chưa đầy đủ, thiếu quyền, sai channel/workspace, chưa đọc hết pagination hoặc message nằm trong thread. Khi không thể chứng minh phạm vi tìm kiếm đầy đủ, giữ trạng thái `UNKNOWN` hoặc chuyển `MANUAL_REVIEW` thay vì tự động gửi lại.

## 9. Đối soát khi dùng Incoming Webhooks

Incoming Webhooks có đặc điểm khác Web API. Khi nhận request hợp lệ, webhook thường trả response văn bản `ok`; response không cung cấp message timestamp `ts` như `chat.postMessage`. Vì vậy, nếu client timeout sau khi webhook có thể đã nhận request, ứng dụng cũng không biết chắc message đã xuất hiện hay chưa và không có `ts` để lưu.

Để hỗ trợ đối soát, có thể:

- Đưa `notificationId` ổn định vào fallback text hoặc context block.
- Lưu workspace, channel đã gắn với webhook và thời điểm dispatch.
- Nếu app có bot token với scope đọc lịch sử phù hợp, dùng Web API để tìm marker trong đúng channel.
- Nếu không có quyền đọc, áp dụng chính sách at-most-once, at-least-once hoặc chuyển người vận hành kiểm tra tùy mức độ quan trọng.

Không gửi webhook URL vào `auth.test`; webhook URL không phải Web API token. Cũng không thể dùng riêng response `ok` đã mất để suy ra message chắc chắn chưa được tạo. Nếu hệ thống cần cập nhật message, lấy timestamp hoặc đối soát tự động thường xuyên, cân nhắc dùng Web API ngay từ đầu.

## 10. Quyết định retry sau khi đối soát

Sau khi một attempt chuyển sang `UNKNOWN`, worker không nên gọi lại ngay. Trước tiên hãy xác định có thể đối soát tự động hay không và tác động của duplicate ra sao.

| Kết quả đối soát | Hành động |
| --- | --- |
| Tìm thấy đúng một message có marker và tác giả đúng | Lưu `ts`, đánh dấu `CONFIRMED_SENT`, không retry. |
| Tìm thấy nhiều message giống nhau | Đánh dấu đã gửi và ghi nhận duplicate; dừng retry, có thể cảnh báo vận hành. |
| Không tìm thấy sau khi đã đọc đủ phạm vi, có quyền và hết khoảng chờ đối soát | Có thể lên lịch retry theo chính sách, giữ nguyên `notificationId` và marker. |
| Không có scope/quyền đọc hoặc truy vấn không đầy đủ | Giữ `UNKNOWN` hoặc chuyển `MANUAL_REVIEW`; không coi kết quả rỗng là chưa gửi. |
| Đích hoặc credential đã thay đổi kể từ attempt | Không gửi lại theo mapping mới một cách âm thầm; xác minh lại tenant và destination trước. |

Khi retry, tạo `attemptId` mới nhưng giữ `notificationId` gốc. Dùng cùng marker để lần đối soát sau có thể tìm mọi message được tạo bởi cùng một notification. Không thay nội dung hoặc channel tùy tiện giữa các attempt; nếu cần thay đổi, tạo phiên bản notification mới hoặc ghi nhận rõ quyết định điều chỉnh.

## 11. Thiết kế retry theo loại lỗi

Retry phải dựa trên bằng chứng và loại lỗi:

| Lỗi | Có thể biết Slack đã nhận chưa? | Cách xử lý |
| --- | --- | --- |
| DNS/connect failure trước khi gửi body, được client xác định rõ | Thường biết request chưa được gửi tới Slack. | Retry có backoff. |
| Write failure giữa lúc gửi body | Không chắc Slack nhận đủ request hay chưa. | `UNKNOWN`; đối soát hoặc áp dụng chính sách. |
| Read timeout sau khi gửi request | Không chắc; Slack có thể đã tạo message. | `UNKNOWN`; không retry mù quáng. |
| HTTP 429 có `Retry-After` | Có response xác nhận bị rate limit. | `RETRY_WAIT` theo header. |
| Slack API response `ok: false` | Có response lỗi cụ thể. | Phân loại; sửa cấu hình/dữ liệu hoặc retry nếu lỗi được xác định là tạm thời. |
| HTTP 5xx sau khi request đã gửi | Có thể chưa xử lý hoặc đã xử lý nhưng lỗi response. | Coi là kết quả chưa rõ nếu không chứng minh được; đối soát trước khi retry message tạo mới. |
| Process crash sau dispatch trước khi lưu kết quả | Không biết kết quả. | Khi phục hồi, phát hiện attempt `IN_FLIGHT` quá hạn và chuyển `UNKNOWN`. |

Exponential backoff và jitter phù hợp với lỗi tạm thời, nhưng không giải quyết được tính mơ hồ của một lần gửi. Backoff quyết định **khi nào** retry; đối soát và chính sách delivery quyết định **có nên** retry hay không.

## 12. Ví dụ điều phối trạng thái trong Java/Spring

Ví dụ dưới đây minh họa cách xử lý response thành công, response lỗi và timeout. Các kiểu exception cụ thể phụ thuộc HTTP client; điểm quan trọng là không chuyển mọi timeout thành `FAILED`.

```java
public void dispatch(Notification notification) {
    DeliveryAttempt attempt = deliveryRepository.claimAttempt(
        notification.notificationId()
    );

    try {
        ChatPostMessageResponse response = slack.methods(botToken)
            .chatPostMessage(request -> request
                .channel(attempt.channelId())
                .text(renderer.renderFallback(notification))
                .blocks(renderer.renderBlocks(notification))
            );

        if (response.isOk()) {
            deliveryRepository.markConfirmed(
                attempt.attemptId(), response.getChannel(), response.getTs()
            );
        } else {
            deliveryRepository.markRejected(
                attempt.attemptId(), response.getError()
            );
        }
    } catch (SocketTimeoutException | HttpTimeoutException ex) {
        deliveryRepository.markUnknown(
            attempt.attemptId(), "RESPONSE_TIMEOUT"
        );
        reconciliationQueue.enqueue(notification.notificationId());
    } catch (IOException ex) {
        deliveryRepository.markUnknown(
            attempt.attemptId(), "TRANSPORT_OUTCOME_UNKNOWN"
        );
        reconciliationQueue.enqueue(notification.notificationId());
    }
}
```

Đây là phác thảo. Không phải mọi `IOException` đều xảy ra sau khi request đã được gửi; nếu HTTP client cung cấp bằng chứng chắc chắn lỗi xảy ra trước dispatch, có thể ghi `NOT_SENT` thay vì `UNKNOWN`. Ngược lại, với write/read failure không rõ ranh giới, hãy giữ trạng thái chưa xác định.

`claimAttempt` cần dùng transaction ngắn hoặc cơ chế khóa để chỉ một worker gửi notification tại một thời điểm. Không giữ transaction database mở trong lúc gọi Slack. Sau khi gửi, cập nhật attempt bằng `attemptId` và version để worker cũ không thể ghi đè trạng thái mới.

## 13. Phục hồi khi process khởi động lại

Worker có thể bị dừng sau khi gửi request và trước khi ghi response. Khi ứng dụng khởi động lại, một tác vụ recovery nên tìm các attempt `IN_FLIGHT` quá thời hạn.

Quy trình recovery:

1. Tìm attempt `IN_FLIGHT` có `updatedAt` cũ hơn ngưỡng timeout vận hành.
2. Kiểm tra lease của worker cũ đã hết hạn để tránh xử lý đồng thời với worker vẫn đang chạy.
3. Chuyển attempt sang `UNKNOWN` bằng cập nhật có điều kiện.
4. Đưa notification vào hàng đợi đối soát.
5. Đối soát Slack hoặc chuyển `MANUAL_REVIEW` nếu không đủ quyền/dữ liệu.
6. Chỉ retry sau khi chính sách cho phép và attempt trước đã được phân loại.

Không đơn giản đặt mọi bản ghi `IN_FLIGHT` về `PENDING`. Làm vậy có thể gửi lại những message Slack đã tiếp nhận trước khi process dừng. Recovery phải giữ được sự khác biệt giữa công việc chưa dispatch và công việc có kết quả chưa rõ.

## 14. Kiểm soát cập nhật đồng thời và gửi trùng

Nhiều worker có thể cùng đọc một notification nếu cơ chế claim không nguyên tử. Dùng trạng thái có điều kiện, optimistic locking, lease hoặc khóa phân tán để đảm bảo chỉ một attempt đang hoạt động cho một `notificationId` và destination.

Các ràng buộc hữu ích:

- Chỉ claim notification ở `PENDING` hoặc `RETRY_WAIT` đã tới hạn.
- Một notification không có hai attempt `IN_FLIGHT` cùng lúc, trừ khi có thiết kế fan-out với từng destination riêng.
- `attemptId` duy nhất cho mỗi lần dispatch.
- `notificationId` giữ nguyên qua retry của cùng sự kiện.
- Khi đối soát tìm thấy message, ghi `messageTs` và đóng các attempt retry còn chờ.
- Nếu phát hiện duplicate, lưu tham chiếu tới tất cả message tìm thấy để phục vụ xử lý vận hành.

Nếu một notification được gửi tới nhiều channel, cần một delivery record riêng cho mỗi destination. Kết quả thành công ở channel A không chứng minh channel B đã nhận message. Không gộp tất cả thành một trạng thái duy nhất nếu cần retry độc lập.

## 15. Quan sát và cảnh báo các delivery chưa xác định

`UNKNOWN` là trạng thái vận hành cần được theo dõi riêng. Nếu để tồn đọng lâu, hệ thống có thể âm thầm mất thông báo hoặc tạo duplicate khi worker tự retry.

Nên theo dõi:

- Số lượng delivery đang `UNKNOWN`.
- Tuổi của trạng thái `UNKNOWN` lâu nhất.
- Tỷ lệ timeout theo transport, workspace và phương thức API.
- Số message tìm thấy khi reconciliation.
- Số trường hợp duplicate được phát hiện.
- Số delivery chuyển sang `MANUAL_REVIEW`.
- Tỷ lệ retry thành công sau khi đối soát.
- Số notification quá hạn chưa có kết quả cuối cùng.

Log cần có `notificationId`, `attemptId`, tenant, installation, workspace, destination, transport và mã lỗi chuẩn hóa. Không log bot token, webhook URL, upload URL hoặc toàn bộ nội dung nhạy cảm. Có thể dùng payload hash để đối chiếu mà không cần ghi nguyên message.

Một cảnh báo vận hành có thể kích hoạt khi số `UNKNOWN` vượt ngưỡng hoặc trạng thái tồn tại quá lâu. Cảnh báo đó nên tới một kênh độc lập với Slack integration đang gặp sự cố, nếu có, để đội vận hành vẫn nhận được tín hiệu.

## 16. Kiểm thử tình huống Slack đã nhận nhưng response bị mất

Đây là test quan trọng nhất cho chủ đề này. Không chỉ mô phỏng timeout trước khi gửi; cần mô phỏng đúng tình huống server đã xử lý request nhưng client không nhận response.

Các trường hợp nên có:

1. **Accepted then response dropped:** HTTP stub ghi nhận request, tạo message giả và sau đó đóng kết nối trước khi trả response. Ứng dụng phải ghi `UNKNOWN`, reconciliation tìm thấy marker và chuyển `CONFIRMED_SENT` mà không gửi lại.
2. **Not accepted before dispatch:** mô phỏng connect failure chắc chắn trước khi gửi body. Ứng dụng ghi `NOT_SENT` hoặc `RETRY_WAIT` theo phân loại của client.
3. **Read timeout, marker found:** history chứa đúng notification ID; worker lưu `ts` và không retry.
4. **Read timeout, marker absent with complete search:** sau thời gian đối soát và phạm vi tìm kiếm hợp lệ, policy cho phép retry; retry giữ nguyên notification ID.
5. **History permission missing:** API đọc trả lỗi quyền; ứng dụng không diễn giải kết quả thành “không có message” và chuyển `MANUAL_REVIEW` hoặc policy at-most-once.
6. **Multiple matches:** history chứa hai message cùng marker; hệ thống phát hiện duplicate, dừng retry và ghi nhận cả hai tham chiếu.
7. **Process crash after dispatch:** khởi động recovery và xác minh attempt `IN_FLIGHT` quá hạn chuyển sang `UNKNOWN`, không quay thẳng về `PENDING`.
8. **429:** Slack trả `Retry-After`; ứng dụng lên lịch retry theo header, không đưa vào reconciliation như timeout mơ hồ.
9. **Incoming Webhook timeout:** webhook giả nhận payload nhưng đóng kết nối trước response; ứng dụng dùng marker và quyền đọc history nếu có để đối soát.

Dùng mock HTTP server hoặc transport test double để mô phỏng việc server đã lưu request rồi làm rơi response. Integration test với Slack thật nên chạy trên workspace/channel thử nghiệm và không cố tình tạo tải hoặc duplicate trong production.

## 17. Quy trình vận hành khi không thể xác định kết quả

Không phải integration nào cũng có đủ scope đọc history hoặc quyền truy cập để đối soát. Khi không thể tự xác minh, cần một quy trình rõ ràng cho người vận hành:

1. Hiển thị `notificationId`, tenant, workspace, channel, thời điểm và nội dung rút gọn.
2. Cho phép người có quyền kiểm tra channel đích bằng công cụ Slack phù hợp.
3. Ghi nhận kết quả kiểm tra: đã thấy message, không thấy message hoặc chưa thể kết luận.
4. Nếu đã thấy, nhập hoặc liên kết `ts` khi có thể và đánh dấu `CONFIRMED_SENT`.
5. Nếu không thấy và người vận hành xác nhận có thể gửi lại, tạo retry attempt mới với cùng `notificationId`.
6. Nếu vẫn chưa rõ, giữ `MANUAL_REVIEW`; không tự động xóa bản ghi hoặc retry vô hạn.

Giao diện vận hành không nên hiển thị secret hoặc cho phép người dùng sửa channel tùy ý. Mọi thao tác xác nhận hoặc retry phải được audit với người thực hiện, thời gian và lý do.

## 18. Checklist triển khai

- [ ] Timeout sau dispatch được phân loại là `UNKNOWN`, không tự động là `FAILED`.
- [ ] Outbox và delivery attempt được lưu bền vững.
- [ ] Mỗi notification có ID ổn định; mỗi attempt có ID riêng.
- [ ] Message có marker có thể dùng để đối soát mà không lộ dữ liệu nhạy cảm.
- [ ] Web API reconciliation kiểm tra đúng workspace, channel, tác giả, khoảng thời gian và pagination.
- [ ] App có scope đọc history cần thiết; thiếu quyền không bị hiểu thành không tìm thấy message.
- [ ] Incoming Webhook được xử lý riêng vì response không cung cấp message `ts`.
- [ ] Chính sách at-most-once/at-least-once được xác định theo mức độ quan trọng của thông báo.
- [ ] HTTP 429 được xử lý theo `Retry-After`, tách khỏi timeout mơ hồ.
- [ ] Recovery không chuyển mọi attempt `IN_FLIGHT` về `PENDING`.
- [ ] Claim/lease ngăn nhiều worker gửi đồng thời cùng notification/destination.
- [ ] `UNKNOWN`, duplicate và `MANUAL_REVIEW` có metrics và quy trình xử lý.
- [ ] Có test “Slack accepted, response dropped” cho Web API và webhook.

## 19. Nguyên tắc cần ghi nhớ

Timeout chỉ cho biết ứng dụng không nhận được response đúng hạn; nó không chứng minh Slack chưa tạo message. Sau khi request có thể đã được dispatch, hãy lưu kết quả là `UNKNOWN`, giữ `notificationId` ổn định và đối soát message trong đúng workspace/channel trước khi quyết định retry. Với Web API, có thể tìm marker trong history nếu app có scope và quyền đọc phù hợp; với Incoming Webhooks, response không cung cấp `ts`, nên việc đối soát phụ thuộc vào marker và quyền đọc riêng.

Phân biệt lỗi chắc chắn chưa gửi, response lỗi rõ ràng, HTTP 429 và kết quả chưa xác định. Lưu từng attempt, phục hồi các attempt bị bỏ dở sau process crash, kiểm soát worker đồng thời và chọn ngữ nghĩa at-most-once hoặc at-least-once theo tác động nghiệp vụ. Nếu không đủ bằng chứng để kết luận, giữ `MANUAL_REVIEW` thay vì giả định thành công hoặc gửi lại vô hạn. Cách xử lý này giúp giảm mất cảnh báo và hạn chế duplicate khi Slack đã tiếp nhận request nhưng response bị thất lạc.
