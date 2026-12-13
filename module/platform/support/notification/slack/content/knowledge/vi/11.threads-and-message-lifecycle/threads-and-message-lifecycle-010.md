# Tin bị xóa, channel bị lưu trữ và xử lý tham chiếu không còn hợp lệ

Hệ thống thông báo Slack cho Java/Spring thường lưu channel ID và timestamp của message gốc để gửi các cập nhật tiếp theo vào đúng thread. Những định danh này do Slack cấp, nhưng vòng đời của chúng phụ thuộc vào trạng thái message, channel, app và workspace. Một message có thể bị xóa; channel có thể được lưu trữ hoặc xóa; app có thể mất quyền truy cập. Khi đó, bản ghi định tuyến trong cơ sở dữ liệu vẫn còn nhưng tham chiếu Slack mà nó lưu có thể không còn sử dụng được.

Bài học này tập trung vào cách phát hiện và xử lý các tham chiếu đã lỗi thời trong vòng đời thông báo. Cần phân biệt message bị xóa với channel bị lưu trữ, kiểm tra trạng thái trước khi phục hồi, xử lý event an toàn và quyết định rõ khi nào cần tạo message gốc mới. Mục tiêu là giữ thông báo đúng channel và đúng thread, đồng thời tránh gửi trùng hoặc tự động chuyển dữ liệu sang nơi nhận không phù hợp.

## 1. Phân biệt các trạng thái trong vòng đời Slack

Không phải mọi lỗi khi gửi reply đều có cùng nguyên nhân. Trước khi chọn cách xử lý, cần biết đối tượng nào đã thay đổi.

| Đối tượng | Trạng thái | Ý nghĩa đối với thông báo |
|---|---|---|
| Message gốc | Active | Có thể dùng timestamp làm thread reference nếu channel còn cho phép gửi |
| Reply | Deleted | Reply đó không còn tồn tại; message gốc và các reply khác có thể vẫn còn |
| Message gốc | Deleted | Tham chiếu parent timestamp không còn trỏ tới một message gốc có thể dùng |
| Channel | Archived | Channel vẫn có thể được nhận diện trong workspace nhưng đã lưu trữ và không nhận message mới như channel đang hoạt động |
| Channel | Deleted | Channel không còn là đích hợp lệ; channel ID cũ không thể dùng để gửi |
| App hoặc bot | Uninstalled / mất quyền | Channel và message có thể vẫn tồn tại, nhưng credential không còn quyền truy cập hoặc gửi |
| Workspace | Không còn khả dụng với app | Các tham chiếu gắn với workspace đó không thể dùng qua lần cài đặt/token hiện tại |

Cần phân biệt ba tình huống quan trọng:

- **Message bị xóa** không đồng nghĩa channel bị xóa. Channel có thể vẫn hoạt động và nhận thông báo mới.
- **Channel bị lưu trữ** không đồng nghĩa channel đã bị xóa. Channel có thể còn xuất hiện trong Slack và lịch sử, nhưng không còn phù hợp làm đích gửi.
- **Channel vẫn hoạt động** không đảm bảo bot có quyền truy cập. App có thể bị gỡ, bot bị loại khỏi channel hoặc token bị thu hồi.

Do đó, lỗi gửi phải được chẩn đoán theo cả message reference, channel state và credential. Không sửa lỗi bằng cách tạo thread mới ngay khi nhận bất kỳ response thất bại nào.

## 2. Nhận biết message bị xóa

### 2.1. Sự kiện message_deleted

Nếu ứng dụng cần theo dõi message bị xóa từ Slack client, có thể đăng ký Events API cho sự kiện xóa message phù hợp với loại conversation. Event thường cung cấp channel, timestamp của message bị xóa và thông tin message trước khi xóa.

Ví dụ payload minh họa:

~~~json
{
  "type": "message_deleted",
  "channel": "C012ABCDEF",
  "deleted_ts": "1730000000.000100",
  "previous_message": {
    "type": "message",
    "user": "U012ABCDEF",
    "ts": "1730000000.000100",
    "text": "Incident INC-2026-031 đã được mở."
  },
  "event_ts": "1730000300.000300"
}
~~~

Nếu message bị xóa là một reply, dữ liệu message trước khi xóa có thể chứa trường thread timestamp trỏ về message gốc:

~~~json
{
  "type": "message_deleted",
  "channel": "C012ABCDEF",
  "deleted_ts": "1730000120.000200",
  "previous_message": {
    "type": "message",
    "user": "U012ABCDEF",
    "ts": "1730000120.000200",
    "thread_ts": "1730000000.000100",
    "text": "Đã xác nhận lỗi kết nối database."
  },
  "event_ts": "1730000400.000400"
}
~~~

Hai trường hợp có ý nghĩa khác nhau:

- Nếu timestamp bị xóa trùng với parent timestamp đã lưu, message gốc của thread đã bị xóa. Không tiếp tục dùng parent timestamp đó để gửi reply.
- Nếu message bị xóa là reply, parent timestamp có thể vẫn còn hiệu lực. Chỉ đánh dấu reply tương ứng đã bị xóa; không vô hiệu hóa toàn bộ thread chỉ vì một reply biến mất.

Không chỉ dựa vào nội dung message để nhận diện. Dùng channel ID, timestamp và business reference đã lưu. Nội dung có thể trùng nhau hoặc đã được chỉnh sửa.

### 2.2. Không giả định các reply cũng bị xóa

Khi message gốc bị xóa, không nên tự suy luận rằng mọi reply liên quan cũng đã biến mất hoặc thread vẫn có thể tiếp tục bình thường. Hành vi hiển thị và khả năng đọc lại phụ thuộc trạng thái thực tế Slack trả về.

Nếu cần đồng bộ trạng thái, có thể thử đọc thread bằng **conversations.replies** khi token còn quyền truy cập. Đọc response và kiểm tra message thực sự còn tồn tại. Nếu Slack trả lỗi hoặc không còn tìm thấy parent, đánh dấu tham chiếu cũ không còn hợp lệ.

Không phục hồi nội dung đã xóa bằng cách tự dựng lại từ bản ghi ứng dụng rồi đăng lại như thể đó là message gốc. Nếu nghiệp vụ cần tiếp tục theo dõi, tạo một message gốc mới có liên kết tới cùng incident ID và ghi rõ đây là thread tiếp nối.

## 3. Nhận biết channel bị lưu trữ hoặc xóa

### 3.1. Channel archived

Slack có thể phát event lưu trữ channel, thường là **channel_archive** đối với public channel và event tương ứng cho loại conversation khác. Khi nhận event, ứng dụng cần xác định channel ID bị ảnh hưởng và tìm các thông báo đang tham chiếu tới channel đó.

Có thể kiểm tra metadata bằng **conversations.info** khi app còn quyền truy cập. Thông tin channel có thể cho biết trạng thái **is_archived**. Không chỉ dựa vào tên channel, vì channel có thể được đổi tên và tên cũ có thể được dùng lại.

Ví dụ response rút gọn:

~~~json
{
  "ok": true,
  "channel": {
    "id": "C012ABCDEF",
    "name": "support-alerts",
    "is_archived": true
  }
}
~~~

Channel archived vẫn có thể được nhận diện bằng ID, nhưng không còn là đích để gửi message mới. Request gửi có thể trả lỗi như **is_archived**. Hãy kiểm tra response thực tế thay vì giả định một mã lỗi duy nhất cho mọi endpoint.

### 3.2. Channel deleted

Khi channel bị xóa, ID cũ không còn trỏ tới một conversation có thể sử dụng. Tùy API và trạng thái workspace, request có thể trả **channel_not_found** hoặc một lỗi quyền/đích khác.

Không tạo channel mới rồi mặc định thay ID cũ. Channel mới có thể có thành viên, quyền riêng tư và mục đích khác. Việc chọn đích thay thế phải được xác nhận bởi người phụ trách thông báo hoặc quản trị viên workspace.

### 3.3. Phân biệt archived, deleted và mất quyền

| Dấu hiệu | Kiểm tra tiếp | Hướng xử lý |
|---|---|---|
| **is_archived = true** | Channel metadata và chính sách workspace | Yêu cầu khôi phục channel hoặc xác nhận channel mới |
| **channel_not_found** | Workspace, channel ID, trạng thái channel và quyền app | Xác minh channel đã xóa hay app không còn nhìn thấy channel |
| **not_in_channel** | Bot membership và loại channel | Mời bot vào channel nếu channel còn hoạt động |
| **missing_scope** | OAuth scopes của token | Cấp đúng scope và cài lại app theo quy trình |
| **invalid_auth / token_revoked** | Credential và trạng thái cài đặt app | Cấp lại credential an toàn, cập nhật secret |
| **message_not_found / thread_not_found** | Parent timestamp và trạng thái message | Đánh dấu thread reference không hợp lệ và đối soát |

Một lỗi **channel_not_found** không tự chứng minh channel đã bị xóa. App có thể không có quyền nhìn thấy channel riêng tư hoặc token thuộc workspace khác. Cần kiểm tra bằng credential đúng và xác minh với người quản lý workspace trước khi đổi định tuyến.

## 4. Theo dõi thay đổi bằng Events API

Nếu thông báo cần phản ứng với việc message hoặc channel bị thay đổi, có thể đăng ký những event liên quan như:

- **message_deleted**: message đã bị xóa.
- **channel_archive** và **channel_unarchive**: channel công khai được lưu trữ hoặc khôi phục.
- Các event tương ứng cho conversation riêng tư, nếu ứng dụng và quyền được hỗ trợ.
- Event message thay đổi nếu ứng dụng cần đồng bộ việc chỉnh sửa nội dung.

Chỉ đăng ký event phục vụ nghiệp vụ. Một dịch vụ chỉ gửi thông báo chủ động không cần đọc toàn bộ message của workspace. Scope cần thiết phụ thuộc loại event, loại conversation, token và cấu hình Slack app; kiểm tra danh sách scope hiện hành khi bật Event Subscriptions.

### 4.1. Xác thực request và xử lý event lặp

Endpoint nhận event cần xác minh chữ ký Slack bằng Signing Secret, kiểm tra timestamp của request để hạn chế replay và chỉ xử lý payload đã xác thực. Bot token không thay thế Signing Secret trong bước xác minh request.

Slack có thể gửi lại event khi endpoint không phản hồi đúng hạn hoặc gặp lỗi mạng. Vì vậy:

1. Xác thực request.
2. Kiểm tra event ID và loại event.
3. Ghi nhận event ID vào kho idempotency.
4. Trả HTTP 200 nhanh sau khi đã nhận và lưu event an toàn.
5. Xử lý nghiệp vụ trong worker hoặc hàng đợi.
6. Nếu event ID đã được xử lý, bỏ qua thay đổi lặp.

Envelope Events API có thể chứa **event_id**, **event_time** và object **event**. Dùng event ID để chống xử lý trùng; không dùng riêng timestamp message làm khóa duy nhất cho mọi event.

Ví dụ envelope rút gọn:

~~~json
{
  "type": "event_callback",
  "team_id": "T012ABCDEF",
  "event_id": "Ev012ABCDEF",
  "event_time": 1730000400,
  "event": {
    "type": "channel_archive",
    "channel": "C012ABCDEF",
    "user": "U012ABCDEF"
  }
}
~~~

Không xử lý một event archive bằng cách xóa ngay toàn bộ dữ liệu thread. Nên cập nhật trạng thái channel và đánh dấu những định tuyến bị ảnh hưởng để worker gửi thông báo có thể dừng hoặc chuyển sang trạng thái chờ xác nhận.

### 4.2. Tránh race condition và event đến trễ

Event có thể được gửi lại hoặc đến sau một thay đổi mới hơn. Ví dụ, channel đã được unarchive nhưng một event archive cũ mới tới hàng đợi. Nếu chỉ áp dụng event theo thứ tự nhận, ứng dụng có thể đánh dấu channel archived sai.

Khi xử lý event, lưu event ID, loại event, timestamp Slack và trạng thái đã áp dụng. Nếu event đến trễ, đối chiếu trạng thái hiện tại bằng **conversations.info** khi có thể. Chỉ cập nhật trạng thái theo thông tin mới nhất đã xác minh.

Không để một event cũ tự động ghi đè trạng thái mới hơn trong cơ sở dữ liệu.

## 5. Quản lý tham chiếu message và channel trong cơ sở dữ liệu

Ứng dụng nên lưu trạng thái tham chiếu riêng với nội dung nghiệp vụ. Một bản ghi thread có thể gồm:

~~~sql
CREATE TABLE slack_notification_thread (
    id BIGINT PRIMARY KEY,
    workspace_id VARCHAR(32) NOT NULL,
    channel_id VARCHAR(32) NOT NULL,
    parent_ts VARCHAR(32) NOT NULL,
    business_reference VARCHAR(128) NOT NULL,
    channel_state VARCHAR(24) NOT NULL,
    parent_state VARCHAR(24) NOT NULL,
    last_verified_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, business_reference)
);
~~~

Các trạng thái nội bộ có thể dùng:

| Field | Trạng thái gợi ý | Ý nghĩa |
|---|---|---|
| channel_state | ACTIVE | Channel đã được xác minh đang hoạt động |
| channel_state | ARCHIVED | Channel được xác minh đã lưu trữ |
| channel_state | DELETED | Channel đã được xác minh không còn tồn tại |
| channel_state | UNKNOWN | Chưa xác minh được trạng thái |
| parent_state | ACTIVE | Message gốc còn được xác minh |
| parent_state | DELETED | Message gốc đã bị xóa |
| parent_state | UNKNOWN | Chưa xác minh được message gốc |
| parent_state | REPLACED | Thread cũ đã được thay bằng thread mới |

Các trạng thái này là mô hình nội bộ của ứng dụng, không phải tên trạng thái Slack bắt buộc. Có thể thêm bảng message reply nếu cần theo dõi riêng timestamp của từng reply.

Không xóa bản ghi thread khi Slack message bị xóa. Giữ lại metadata cần thiết để truy vết: business reference, channel ID, parent timestamp, thời điểm phát hiện và nguyên nhân vô hiệu hóa. Không lưu lại toàn bộ nội dung message đã xóa nếu không có yêu cầu nghiệp vụ và chính sách lưu trữ phù hợp.

## 6. Xử lý khi tham chiếu đã lỗi thời

### 6.1. Trước khi gửi reply

Trước khi gọi **chat.postMessage** với **thread_ts**, lấy bản ghi định tuyến theo workspace và business reference. Kiểm tra:

- Channel ID có thuộc đúng workspace của credential đang dùng không?
- Channel đã được xác minh active chưa?
- Parent timestamp có còn được xác minh là message gốc hợp lệ không?
- Incident hoặc nghiệp vụ đó đã được chuyển sang thread mới chưa?
- App/bot vẫn có quyền gửi vào channel không?

Nếu bản ghi có trạng thái **DELETED**, **ARCHIVED**, **REPLACED** hoặc **UNKNOWN**, không gửi reply một cách mù quáng. Thực hiện bước xác minh hoặc chuyển sang quy trình khôi phục đã được định nghĩa.

### 6.2. Khi parent message đã bị xóa

Nếu message gốc đã bị xóa:

1. Đánh dấu parent reference cũ là **DELETED**.
2. Dừng gửi reply bằng parent timestamp cũ.
3. Giữ liên kết với business reference để bảo toàn lịch sử xử lý nội bộ.
4. Nếu incident vẫn cần cập nhật trên Slack, tạo message gốc mới trong channel đã được xác nhận.
5. Lưu timestamp mới và đánh dấu thread cũ là **REPLACED**.
6. Có thể ghi mã incident và tham chiếu tới thread cũ nếu dữ liệu còn phù hợp và được phép chia sẻ.

Không tự đăng lại nguyên văn message đã bị xóa. Message bị xóa có thể là quyết định của người dùng hoặc quản trị viên; việc tái tạo tự động có thể đi ngược chủ đích đó.

### 6.3. Khi channel bị lưu trữ

Nếu channel archived:

- Đánh dấu channel state là **ARCHIVED**.
- Tạm dừng gửi message mới tới channel đó.
- Xác minh xem channel có cần được khôi phục hay không.
- Nếu cần tiếp tục, nhờ người có quyền unarchive theo quy trình workspace.
- Nếu chọn channel mới, xác nhận quyền riêng tư, thành viên và mục đích sử dụng trước khi cập nhật định tuyến.

Không coi archived là deleted. Nếu channel được khôi phục, ID có thể vẫn giữ nguyên; tuy nhiên, ứng dụng nên kiểm tra lại trạng thái và quyền của bot trước khi tiếp tục gửi.

### 6.4. Khi channel đã bị xóa

Nếu xác minh channel đã bị xóa, đánh dấu channel reference là **DELETED** và yêu cầu xác nhận channel thay thế. Tạo hoặc chọn channel mới theo quy trình quản trị, mời bot nếu cần, tạo Incoming Webhook mới nếu dùng webhook, rồi cập nhật channel ID hoặc webhook secret trong cấu hình.

Với Web API, channel ID mới được dùng trong request tiếp theo. Với Incoming Webhook, cần tạo URL mới liên kết với channel mới. Không thể đổi đích của một webhook hiện tại bằng cách thêm trường channel vào payload.

## 7. Ví dụ xử lý trong Java/Spring

Có thể tách việc nhận sự kiện Slack khỏi việc cập nhật trạng thái nghiệp vụ. Ví dụ sau minh họa logic đánh dấu parent đã bị xóa; các lớp repository và event DTO là mô hình ứng dụng:

~~~java
public void handleMessageDeleted(SlackMessageDeletedEvent event) {
    String channelId = event.channel();
    String deletedTs = event.deletedTs();

    SlackThreadReference reference =
        threadRepository.findByWorkspaceAndChannelAndParentTs(
            event.workspaceId(),
            channelId,
            deletedTs
        );

    if (reference != null) {
        reference.markParentDeleted(event.eventTs());
        threadRepository.save(reference);
        notificationQueue.pauseForBusinessReference(
            reference.getBusinessReference()
        );
        return;
    }

    // Nếu deletedTs không phải parent timestamp đã lưu,
    // có thể đây là một reply. Đánh dấu reply tương ứng nếu có theo dõi.
    replyRepository.findByChannelAndMessageTs(channelId, deletedTs)
        .ifPresent(reply -> {
            reply.markDeleted(event.eventTs());
            replyRepository.save(reply);
        });
}
~~~

Logic này chỉ xử lý sự kiện đã được xác thực và chống trùng ở tầng tiếp nhận. Cần bảo đảm event DTO đã được kiểm tra chữ ký, workspace và event ID trước khi gọi service.

Trước khi gửi reply, có thể kiểm tra trạng thái nội bộ:

~~~java
public void sendThreadUpdate(String businessReference, String text) {
    SlackThreadReference reference =
        threadRepository.findByBusinessReference(businessReference)
            .orElseThrow(() ->
                new IllegalArgumentException("Unknown notification thread")
            );

    if (!reference.canReceiveReply()) {
        throw new IllegalStateException(
            "Slack thread reference is no longer active"
        );
    }

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request.channel(reference.getChannelId())
            .text(text)
            .threadTs(reference.getParentTs())
    );

    if (!response.isOk()) {
        slackFailureHandler.handle(reference, response.getError());
        return;
    }

    reference.recordReplySent(response.getTs());
    threadRepository.save(reference);
}
~~~

Hàm **canReceiveReply()** là quy tắc nội bộ: chỉ trả về true khi channel và parent reference đã được xác minh còn sử dụng được. Trong môi trường nhiều worker, cần kiểm tra trạng thái trong transaction hoặc dùng optimistic locking để tránh một worker gửi reply sau khi worker khác vừa đánh dấu thread bị xóa.

Không thể loại bỏ hoàn toàn race condition chỉ bằng kiểm tra trước khi gửi: message hoặc channel vẫn có thể bị xóa ngay sau bước kiểm tra. Vì vậy, luôn phải xử lý response lỗi từ Slack như một bước bắt buộc.

## 8. Phân loại lỗi và chính sách retry

Không phải lỗi nào cũng nên retry. Phân loại theo nguyên nhân và khả năng phục hồi:

| Nhóm lỗi | Ví dụ | Retry? | Hành động |
|---|---|---|---|
| Parent không còn tồn tại | thread/message reference không hợp lệ | Không retry cùng parent timestamp | Đánh dấu stale, đối soát và tạo thread mới nếu được duyệt |
| Channel archived | is_archived | Không retry khi channel vẫn archived | Chờ unarchive hoặc xác nhận channel mới |
| Channel đã xóa/không truy cập được | channel_not_found | Không retry mù quáng | Xác minh deleted, workspace và membership |
| Thiếu quyền | not_in_channel, missing_scope | Không retry trước khi sửa quyền | Mời bot hoặc cấp scope phù hợp |
| Credential không hợp lệ | token_revoked, invalid_auth | Không retry bằng token cũ | Cấp lại credential và cập nhật secret |
| Rate limit | HTTP 429 / ratelimited | Có | Tôn trọng Retry-After |
| Lỗi máy chủ tạm thời | HTTP 5xx | Có giới hạn | Exponential backoff và jitter |
| Timeout không rõ kết quả | Không nhận response | Chưa chắc chắn | Đánh dấu UNKNOWN, đối soát trước khi tạo message mới |

Với HTTP 429, đọc **Retry-After** và chỉ gửi lại sau thời gian Slack chỉ định. Với lỗi 5xx, dùng exponential backoff, jitter và số lần thử tối đa.

Với timeout sau khi gửi parent message, Slack có thể đã tạo message nhưng response bị mất. Không tạo parent mới ngay lập tức. Đánh dấu lần gửi là **UNKNOWN**, tìm cách đối soát theo business reference hoặc event đã nhận, sau đó mới quyết định tạo message thay thế.

## 9. Quy trình khôi phục an toàn

Một quy trình khôi phục thống nhất có thể thực hiện như sau:

1. **Dừng gửi vào tham chiếu lỗi**: tạm ngưng các reply dùng channel ID hoặc parent timestamp đang bị nghi ngờ.
2. **Xác định đối tượng**: kiểm tra lỗi liên quan message, channel, membership hay credential.
3. **Đối soát Slack**: dùng event đã xác thực, **conversations.info** hoặc **conversations.replies** khi token còn quyền.
4. **Cập nhật trạng thái nội bộ**: đánh dấu ACTIVE, ARCHIVED, DELETED, UNKNOWN hoặc REPLACED.
5. **Xin xác nhận đích mới nếu cần**: kiểm tra channel mới, quyền riêng tư, thành viên và người nhận.
6. **Tạo lại tham chiếu**: tạo parent mới bằng **chat.postMessage**, lưu timestamp trả về hoặc tạo webhook mới cho channel đã chọn.
7. **Tiếp tục hàng đợi**: chỉ mở lại việc gửi khi định tuyến đã được xác minh.
8. **Ghi nhận lịch sử**: lưu business reference, tham chiếu cũ/mới, nguyên nhân và thời điểm khôi phục.

Nếu không xác minh được trạng thái, giữ thông báo ở trạng thái chờ xử lý. Không tự động fallback sang channel gần giống hoặc gửi DM cho người tạo incident vì những đích đó có thể không được phép nhận nội dung.

## 10. Checklist kiểm thử

Dùng workspace và channel thử nghiệm để kiểm tra các tình huống:

1. Tạo parent message, lưu channel ID và timestamp.
2. Xóa một reply và xác nhận ứng dụng chỉ đánh dấu reply đó đã xóa.
3. Xóa parent message và xác nhận ứng dụng dừng gửi reply bằng parent timestamp cũ.
4. Nhận cùng một message_deleted event nhiều lần và xác nhận chỉ xử lý một lần theo event ID.
5. Lưu trữ channel thử nghiệm và xác nhận hàng đợi dừng gửi vào channel đó.
6. Khôi phục channel thử nghiệm và kiểm tra ứng dụng xác minh lại trạng thái trước khi gửi.
7. Xóa channel thử nghiệm hoặc mô phỏng channel không tồn tại; xác nhận không tự đổi sang channel khác.
8. Thu hồi quyền app trong môi trường thử nghiệm và xác nhận lỗi credential/quyền được phân loại riêng.
9. Gửi event đến trễ sau khi channel đã được unarchive và xác nhận trạng thái mới không bị ghi đè.
10. Mô phỏng timeout khi tạo parent và xác nhận không tạo thread trùng một cách mù quáng.
11. Xác nhận log lưu event ID, workspace ID, channel ID, timestamp và business reference nhưng không chứa token hoặc Signing Secret.
12. Kiểm tra luồng khôi phục tạo parent mới có liên kết với incident cũ và ghi nhận rõ trạng thái thread thay thế.

## 11. Nguyên tắc thiết kế

Lưu channel ID, parent timestamp và business reference như các tham chiếu có vòng đời, không xem chúng là dữ liệu bất biến. Dùng **message_deleted** để nhận biết message bị xóa và event archive/unarchive phù hợp để theo dõi trạng thái channel. Xác minh lại bằng Slack API khi cần, đồng thời chống xử lý event trùng và event đến trễ.

Khi parent bị xóa, dừng reply vào timestamp cũ. Khi channel archived, tạm dừng gửi và xác nhận có cần khôi phục hay chuyển đích. Khi channel bị xóa, chỉ cập nhật sang channel mới sau khi người phụ trách xác nhận. Với mọi lỗi không xác định, giữ trạng thái chờ đối soát thay vì retry mù quáng.

Cách quản lý này giúp hệ thống Java/Spring tiếp tục gửi thông báo đúng nơi, giữ được liên kết với incident nghiệp vụ và tránh gửi nội dung tới channel hoặc người nhận không phù hợp khi tham chiếu Slack đã thay đổi.

## 12. Tài liệu tham khảo chính thức

- [Slack Events API](https://docs.slack.dev/apis/events-api/)
- [message_deleted event](https://docs.slack.dev/reference/events/message_deleted/)
- [channel_archive event](https://docs.slack.dev/reference/events/channel_archive/)
- [channel_unarchive event](https://docs.slack.dev/reference/events/channel_unarchive/)
- [conversations.info](https://docs.slack.dev/reference/methods/conversations.info/)
- [conversations.replies](https://docs.slack.dev/reference/methods/conversations.replies/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [chat.delete](https://docs.slack.dev/reference/methods/chat.delete/)
