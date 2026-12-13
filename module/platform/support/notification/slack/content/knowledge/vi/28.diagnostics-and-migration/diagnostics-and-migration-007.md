# Thread reply thành tin mới do nhầm channel, ts hoặc thread_ts

Khi ứng dụng muốn trả lời trong một Slack thread nhưng message lại xuất hiện như một tin nhắn mới ở channel, nguyên nhân thường nằm ở bộ tham chiếu message được gửi tới chat.postMessage. Một thread reply cần đúng cặp channel và thread_ts: channel ID phải là channel chứa message gốc, còn thread_ts phải là timestamp của message gốc (root message). Nếu thiếu thread_ts, truyền nhầm timestamp của message khác hoặc ghép timestamp với channel sai, Slack có thể tạo một top-level message hoặc từ chối request.

Không được coi ts, thread_ts, event_ts và event_id là các tên khác nhau của cùng một giá trị. ts định danh một message cụ thể; thread_ts trỏ về message gốc của thread; event_ts là thời điểm event; event_id định danh event callback. Ứng dụng cần lưu message reference có kiểu rõ ràng, giữ timestamp dưới dạng chuỗi chính xác và kiểm tra channel/thread context trước khi gửi.

    flowchart TD
        A[Can gui thread reply] --> B[Resolve parent message reference]
        B --> C[Load channel_id and root_ts]
        C --> D{Both values valid?}
        D -->|No| E[Stop: invalid thread target]
        D -->|Yes| F[chat.postMessage with channel + thread_ts]
        F --> G{Slack response}
        G -->|Reply| H[Store reply ts and root thread_ts]
        G -->|Top-level or error| I[Inspect request fields and response]
        I --> J[Fix mapping and run regression test]

## 1. Cách Slack xác định một thread reply

Slack dùng timestamp của message để nhận diện message trong một channel. Một top-level message có ts riêng. Khi message đó trở thành gốc của thread, các reply tham chiếu tới timestamp này bằng trường thread_ts.

Ví dụ message gốc:

    {
      "channel": "C_SUPPORT",
      "ts": "1712345678.000100",
      "text": "Incident INC-2081 cần người xử lý."
    }

Reply trong thread:

    {
      "channel": "C_SUPPORT",
      "ts": "1712345690.000200",
      "thread_ts": "1712345678.000100",
      "text": "Tôi đang kiểm tra."
    }

Trong ví dụ này:

- channel xác định conversation chứa message.
- ts của message gốc là 1712345678.000100.
- thread_ts của reply cũng là 1712345678.000100, trỏ về root message.
- ts của reply là 1712345690.000200, định danh chính reply vừa tạo.

Khi gọi chat.postMessage để trả lời thread, truyền channel ID của message gốc và thread_ts bằng timestamp gốc. Không dùng timestamp của một message bất kỳ trong channel.

## 2. Phân biệt ts, thread_ts, event_ts và event_id

Các trường có hình thức gần giống nhau nhưng mang ý nghĩa khác nhau:

| Trường | Ý nghĩa | Dùng làm thread_ts? |
|---|---|---|
| message.ts | Timestamp định danh một message cụ thể | Có nếu message đó là top-level/root message |
| message.thread_ts | Timestamp root của thread mà message reply thuộc về | Có; đây là giá trị cần dùng khi xử lý một reply đã nằm trong thread |
| event_ts | Timestamp liên quan tới thời điểm event được phát sinh | Không |
| event_id | ID của event callback | Không |
| response.ts | Timestamp của message vừa được tạo bởi API call | Chỉ dùng làm root khi response đó tạo top-level message; nếu response là reply thì nó là timestamp của reply |
| message_ts trong interaction container | Timestamp message gắn với interaction context | Chỉ dùng sau khi xác minh message đó là root hay reply |

Một lỗi phổ biến là lấy event_ts hoặc timestamp của reply gần nhất rồi gán vào thread_ts. Giá trị đó có thể không phải root message. Một lỗi khác là dùng response.ts của reply trước làm root cho reply tiếp theo; Slack thread không phải cấu trúc cây lồng nhau. Hãy giữ root thread_ts xuyên suốt toàn bộ cuộc hội thoại.

## 3. Quy tắc xác định root timestamp từ một message

Khi nhận một message object từ Events API hoặc Web API, xác định root timestamp theo quy tắc:

1. Nếu message có thread_ts không rỗng, message đang là reply trong thread; root timestamp là thread_ts.
2. Nếu message không có thread_ts, message là top-level; root timestamp là ts.
3. Nếu thiếu cả hai, không thể xác định thread target; đánh dấu reference không hợp lệ và không gửi như một reply.

Ví dụ helper:

    public String resolveRootTs(SlackMessage message) {
        if (message.threadTs() != null && !message.threadTs().isBlank()) {
            return message.threadTs();
        }
        if (message.ts() != null && !message.ts().isBlank()) {
            return message.ts();
        }
        throw new MissingMessageReferenceException();
    }

Tên model/accessor phụ thuộc cách ứng dụng parse Slack payload. Quy tắc quan trọng là ưu tiên thread_ts khi message đã thuộc thread; chỉ dùng ts làm root khi message là top-level. Không lấy timestamp của reply rồi ghi đè root đã có.

Nếu payload chứa object root hoặc trường message reference khác do một API cụ thể cung cấp, kiểm tra schema của đúng payload và đối chiếu với thread_ts. Không suy ra root chỉ từ vị trí field hoặc tên biến nội bộ.

## 4. chat.postMessage phải có cả channel và thread_ts

Ví dụ gửi reply bằng Slack Java SDK:

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request
            .channel(parentChannelId)
            .threadTs(rootThreadTs)
            .text("Tôi đã nhận incident và đang điều tra.")
    );

Hai giá trị phải đến từ cùng một parent message reference:

- parentChannelId: channel ID chứa root message.
- rootThreadTs: ts của root message hoặc thread_ts đã được resolve từ một reply.

Không ghép channel lấy từ một delivery record với timestamp lấy từ message ở channel khác. Cũng không gửi thread_ts là chuỗi rỗng, null được stringify thành "null", hoặc một timestamp đã bị chuyển đổi định dạng.

Nếu muốn gửi top-level message, bỏ hẳn thread_ts theo ý định rõ ràng. Nếu muốn gửi thread reply nhưng không xác định được root, dừng với lỗi cấu hình/reference; không âm thầm bỏ thread_ts vì điều đó biến lỗi định tuyến thành một message mới ở channel.

## 5. Vì sao reply lại xuất hiện như tin nhắn mới?

Kiểm tra các nguyên nhân sau:

| Nguyên nhân | Điều xảy ra | Cách khắc phục |
|---|---|---|
| Bỏ sót thread_ts | chat.postMessage tạo top-level message | Bổ sung root timestamp đã xác minh |
| thread_ts rỗng hoặc null | SDK không gửi field hoặc field bị bỏ qua | Validate trước call; không cho phép thread target rỗng |
| Dùng event_ts | Giá trị không định danh root message | Dùng message.ts hoặc message.thread_ts theo loại message |
| Dùng ts của reply gần nhất | Timestamp không phải root của thread | Lấy thread_ts từ reply và giữ root xuyên suốt |
| Dùng channel ID khác | Cặp channel/thread không cùng conversation | Lấy channel ID từ cùng message reference |
| Dùng channel name thay ID | Resolver có thể chọn sai channel hoặc workspace | Lưu channel ID đã xác minh |
| Mapping lưu nhầm response.ts | Reply timestamp bị ghi thành parent/root timestamp | Phân biệt root_ts và last_reply_ts trong schema |
| Fallback tự động khi reference lỗi | Sender bỏ thread_ts và gửi top-level | Chuyển delivery sang BLOCKED_INVALID_THREAD_REFERENCE |

Một nguyên nhân khác có thể gây nhầm lẫn là reply_broadcast. Khi đặt reply_broadcast: true, reply trong thread cũng được broadcast ra channel timeline. Message vẫn thuộc thread, nhưng người dùng nhìn thấy nó trong channel như một activity nổi bật. Đây không giống một top-level message thực sự.

## 6. Phân biệt reply được broadcast với top-level message

Slack cho phép broadcast một thread reply ra channel bằng reply_broadcast. Tùy giao diện Slack, reply có thể xuất hiện trong channel feed và đồng thời vẫn nằm trong thread.

| Cấu hình | Kết quả |
|---|---|
| Có thread_ts, reply_broadcast không bật | Reply nằm trong thread |
| Có thread_ts, reply_broadcast: true | Reply thuộc thread và được broadcast ra channel |
| Không có thread_ts | Message mới ở top-level |

Nếu người dùng nói “reply xuất hiện ngoài thread”, hãy kiểm tra cả message metadata lẫn giao diện. Đừng kết luận chỉ từ việc message được nhìn thấy trong channel timeline. Xác nhận response/event có thread_ts trỏ về root hay không.

Nếu không muốn broadcast, không bật reply_broadcast. Trong Java SDK, chỉ set thuộc tính này khi yêu cầu nghiệp vụ cần đưa reply ra channel feed. Không bật toàn cục trong sender dùng chung cho mọi recipient.

## 7. Kiểm tra cặp channel và timestamp

Channel ID và root timestamp là một cặp reference. Timestamp của message chỉ có ý nghĩa trong context channel tương ứng; không nên coi một ts là khóa toàn cục để tìm message ở mọi workspace.

Một reference nội bộ nên lưu:

| Field | Ví dụ | Ghi chú |
|---|---|---|
| workspace_id | T_ACME | Workspace đã xác minh |
| channel_id | C_SUPPORT | Channel chứa root message |
| root_ts | 1712345678.000100 | Timestamp root |
| last_reply_ts | 1712345690.000200 | Reply gần nhất, chỉ để hiển thị/đối soát |
| installation_id | inst-acme | Installation được dùng để gửi |
| message_kind | THREAD_ROOT | Phân loại reference |

Không lưu một field chung tên ts rồi dùng nó cho cả root và reply. Tên field rõ ràng giúp ngăn việc một đoạn code ghi đè root timestamp bằng timestamp của message mới nhất.

Nếu message reference đến từ Slack Connect hoặc Enterprise Grid, giữ thêm team/enterprise context phù hợp. Không dùng channel ID từ workspace A với token installation B chỉ vì message có cùng nội dung hoặc tên channel giống nhau.

## 8. Lấy đúng reference từ Events API

Events API có thể gửi event message cho cả top-level message và thread reply. Với message event, hãy đọc channel và object message:

- Top-level message: thường có message.ts và không có message.thread_ts.
- Thread reply: có message.ts của reply và message.thread_ts của root.

Ví dụ payload message reply:

    {
      "type": "event_callback",
      "team_id": "T_ACME",
      "event_id": "Ev123",
      "event": {
        "type": "message",
        "channel": "C_SUPPORT",
        "ts": "1712345690.000200",
        "thread_ts": "1712345678.000100",
        "text": "Tôi đang kiểm tra."
      }
    }

Trong ví dụ này, nếu ứng dụng muốn tiếp tục trả lời thread, dùng channel C_SUPPORT và root timestamp 1712345678.000100. Không dùng event_id, không dùng timestamp của event delivery và không dùng ts của reply làm root.

Slack có nhiều subtype message event như message_changed, message_deleted hoặc bot_message. Không xử lý mọi event như một message mới có thể reply. Kiểm tra subtype, message object và quyền nghiệp vụ trước khi tạo delivery. Với event chỉnh sửa, payload có thể lồng message gốc trong message; hãy lấy reference từ message object thực tế theo schema.

## 9. Lấy đúng reference từ interaction payload

Button hoặc select trong Block Kit có thể gửi interaction payload chứa message context, container metadata và action data. Không mặc định container.message_ts luôn là root timestamp nếu action được bấm trên một reply trong thread.

Quy trình:

1. Xác thực Slack request signature trước khi parse payload.
2. Lấy channel ID từ context của message/container theo schema interaction.
3. Xác định message object có thread_ts hay không.
4. Nếu action nằm trên thread reply, lấy root từ message.thread_ts.
5. Nếu action nằm trên top-level message, dùng message.ts.
6. Lưu cặp channel/root timestamp trước khi đưa công việc sang worker.

Ví dụ helper nên nhận một object reference đã được resolve, không nhận hai chuỗi tự do từ nhiều nguồn:

    public record SlackThreadRef(
        String workspaceId,
        String channelId,
        String rootTs
    ) {}

    public SlackThreadRef fromMessage(
        String workspaceId,
        String channelId,
        SlackMessage message
    ) {
        return new SlackThreadRef(
            workspaceId,
            channelId,
            resolveRootTs(message)
        );
    }

Nếu interaction payload không có đủ thông tin, dùng Web API để xác minh theo một reference đã biết hoặc báo lỗi không thể định tuyến. Không đoán root từ text, user ID hoặc thời điểm action.

## 10. Kiểm tra thread bằng conversations.replies

Khi nghi ngờ thread_ts sai, có thể gọi conversations.replies bằng đúng channel ID và root timestamp để kiểm tra thread. Method này trả message gốc cùng các replies mà token được phép truy cập theo scope và membership.

Ví dụ Slack Java SDK:

    ConversationsRepliesResponse replies = methods.conversationsReplies(request ->
        request
            .channel(channelId)
            .ts(rootThreadTs)
            .limit(100)
    );

    if (!replies.isOk()) {
        throw new SlackThreadLookupException(replies.getError());
    }

    SlackMessage root = replies.getMessages().get(0);

Đây là ví dụ minh họa; kiểm tra kiểu response và pagination theo phiên bản SDK. Không giả định messages.get(0) luôn là root nếu code đã áp dụng sort/filter riêng; hãy xác định message có ts bằng root timestamp. Nếu thread có nhiều reply, xử lý pagination bằng cursor khi cần.

Nếu API trả channel_not_found, thread_not_found, message_not_found hoặc lỗi quyền, phân loại theo response thực tế. Không đổi thread_ts sang timestamp gần nhất chỉ để làm request chạy qua. Xác minh channel, workspace, membership và timestamp nguồn trước.

## 11. Lưu message reference ngay khi tạo root message

Khi ứng dụng tạo top-level message bằng chat.postMessage, response thành công trả về channel và ts của message mới. Hãy lưu hai giá trị đó làm thread root reference trước khi xử lý các follow-up.

Ví dụ:

    ChatPostMessageResponse response = methods.chatPostMessage(request ->
        request
            .channel(channelId)
            .text("Incident INC-2081 được mở.")
    );

    if (!response.isOk()) {
        throw new SlackSendException(response.getError());
    }

    SlackThreadRef ref = new SlackThreadRef(
        workspaceId,
        response.getChannel(),
        response.getTs()
    );
    threadReferenceRepository.save(ref);

Response ts ở đây là timestamp của top-level message nên dùng làm root. Nếu API call tạo reply, response ts lại là timestamp của reply mới; khi lưu kết quả reply, giữ root timestamp đã có và lưu response ts vào field riêng như last_reply_ts hoặc reply_ts.

Không tạo thread reference từ một request gửi thất bại hoặc timeout chưa rõ kết quả. Với timeout sau khi Slack có thể đã nhận message, xử lý trạng thái UNKNOWN và đối soát trước khi tạo một root message khác; nếu không có thể tạo hai thread cho cùng một incident.

## 12. Java model tách root timestamp và reply timestamp

Một model rõ ràng giúp tránh nhầm lẫn:

    public record SlackThreadReference(
        String installationId,
        String workspaceId,
        String channelId,
        String rootTs
    ) {}

    public record SlackReplyResult(
        String channelId,
        String replyTs,
        String rootTs
    ) {}

Sender nhận SlackThreadReference đã được resolve và không tự chọn timestamp từ payload tùy ý:

    public SlackReplyResult reply(
        SlackThreadReference thread,
        String text
    ) {
        ChatPostMessageResponse response = methodsFor(thread.installationId())
            .chatPostMessage(request -> request
                .channel(thread.channelId())
                .threadTs(thread.rootTs())
                .text(text)
            );

        if (!response.isOk()) {
            throw new SlackSendException(response.getError());
        }

        return new SlackReplyResult(
            response.getChannel(),
            response.getTs(),
            thread.rootTs()
        );
    }

Tên model và method là ví dụ, cần điều chỉnh theo dự án và phiên bản Slack Java SDK. Sender phải kiểm tra installation active, token đúng workspace và destination được phép trước khi gọi API. Không cho business caller tự truyền một channel ID và root timestamp không liên quan.

## 13. Không chuyển timestamp qua kiểu số thực

Slack message timestamp thường được biểu diễn dưới dạng chuỗi có phần giây và phần thập phân. Hãy giữ nguyên chuỗi nhận được từ Slack.

Không làm như sau:

    double ts = Double.parseDouble(messageTs);
    String threadTs = String.valueOf(ts);

Chuyển qua double có thể làm mất độ chính xác hoặc thay đổi biểu diễn. Một timestamp đã đổi từ "1712345678.000100" thành "1.7123456780001E9" không còn là chuỗi reference nên gửi lại cho API.

Nên:

- Dùng String cho ts, thread_ts, root_ts và reply_ts.
- Lưu trong database bằng kiểu chuỗi đủ độ dài, không dùng FLOAT/DOUBLE.
- Không trim hoặc chuẩn hóa dấu chấm/zero ở phần thập phân.
- Không chuyển sang epoch milliseconds rồi dựng lại.
- Validate format ở biên nhận nhưng giữ nguyên giá trị gốc đã xác thực.

Ví dụ validator đơn giản:

    private static final Pattern SLACK_TS =
        Pattern.compile("^[0-9]+\\.[0-9]+$");

    public String validateSlackTs(String value) {
        if (value == null || !SLACK_TS.matcher(value).matches()) {
            throw new InvalidSlackTimestampException();
        }
        return value;
    }

Regex trên chỉ là kiểm tra hình dạng cơ bản; không thay thế xác minh timestamp tồn tại trong channel. Không dùng validator để tự tạo timestamp hoặc chấp nhận giá trị do client không tin cậy cung cấp.

## 14. Phân loại lỗi khi gửi thread reply

Response và HTTP status giúp phân biệt lỗi reference với lỗi tạm thời:

| Lỗi hoặc dấu hiệu | Nguyên nhân có thể | Hành động |
|---|---|---|
| thread_not_found | Root timestamp không tồn tại hoặc không phải thread target hợp lệ trong channel | Xác minh root ts, channel và message lifecycle |
| channel_not_found | Channel ID sai, token thuộc workspace khác hoặc bot không được phép nhìn thấy channel | Kiểm tra installation, workspace và membership |
| message_not_found | Message gốc đã bị xóa hoặc reference không còn hợp lệ theo method | Kiểm tra lịch sử message và policy xử lý |
| not_in_channel | Bot không phải thành viên channel | Mời bot vào channel theo policy |
| invalid_ts hoặc lỗi timestamp tương tự | Timestamp sai định dạng hoặc giá trị không hợp lệ | Giữ timestamp gốc dạng string và kiểm tra nguồn |
| missing_scope | Token thiếu scope cần cho method | Cấp scope tối thiểu và authorize lại installation |
| HTTP 429 | Rate limit | Tôn trọng Retry-After, lên lịch retry |
| HTTP 5xx/timeout | Slack hoặc network tạm thời lỗi | Retry có giới hạn; đối soát trạng thái nếu kết quả không rõ |

Mã lỗi cụ thể có thể khác theo Slack method và tình huống quyền riêng tư. Không biến mọi lỗi thành “thread không tồn tại”. Ghi response error, HTTP status, Slack request ID nếu có và reference nội bộ đã dùng; không log token hoặc nội dung riêng tư không cần thiết.

## 15. Không tự động fallback thành top-level message

Một lỗi reference không nên khiến sender bỏ thread_ts rồi gửi lại cùng text như một message mới. Cách fallback này làm người nhận thấy thông báo rời rạc và có thể tạo duplicate hoặc làm lộ nội dung khỏi thread có phạm vi hẹp hơn.

Policy nên phân biệt:

- THREAD_REQUIRED: bắt buộc trả lời trong thread; reference lỗi thì BLOCKED_INVALID_THREAD_REFERENCE.
- TOP_LEVEL_ALLOWED: nghiệp vụ cho phép gửi mới nếu thread không còn; fallback phải được quyết định rõ và ghi audit.
- THREAD_OPTIONAL: có thể gửi top-level khi không có thread context, nhưng phải xác định từ đầu thay vì suy diễn sau lỗi.

Ví dụ enum:

    public enum MessagePlacement {
        TOP_LEVEL,
        THREAD_REQUIRED,
        THREAD_OPTIONAL
    }

Nếu THREAD_REQUIRED mà thiếu root timestamp, dừng delivery và yêu cầu sửa dữ liệu reference. Không âm thầm gọi chat.postMessage lần hai mà không có thread_ts.

## 16. Kiểm tra broadcast và hiển thị trong channel feed

Nếu reply có thread_ts đúng nhưng người dùng vẫn thấy nó xuất hiện như một message ở channel timeline, kiểm tra reply_broadcast. Slack có thể hiển thị broadcast reply ở feed mà không làm mất quan hệ thread.

Đối chiếu:

1. Response chat.postMessage có message.thread_ts hoặc metadata tương ứng không?
2. thread_ts có bằng root timestamp đã lưu không?
3. reply_broadcast có được bật trong request không?
4. Khi mở thread root trong Slack UI, reply có xuất hiện trong danh sách replies không?

Nếu reply vẫn thuộc thread, không sửa root timestamp chỉ vì nó được broadcast. Chỉ tắt broadcast khi yêu cầu sản phẩm muốn reply nằm yên trong thread.

## 17. Kiểm tra message lifecycle: root bị xóa hoặc thay đổi

Thread reference có thể mất hiệu lực khi message gốc bị xóa hoặc channel bị archive. Không nên giả định root tồn tại mãi.

Trước khi gửi một follow-up muộn:

- Kiểm tra delivery có còn trong thời hạn nghiệp vụ.
- Xác nhận installation và channel vẫn active.
- Nếu cần, gọi conversations.replies bằng channel/root timestamp để xác minh thread.
- Phân loại root deleted, channel archived hoặc access revoked.
- Không tự tạo root message mới trừ khi policy cho phép mở một thread/incident mới.

Nếu cần mở thread mới, tạo reference mới và liên kết với incident/event gốc bằng ID nghiệp vụ. Không tái sử dụng root_ts của thread đã bị xóa hoặc channel khác.

## 18. Sửa dữ liệu cũ đã lưu nhầm ts

Nếu database đang lưu ts chung cho cả root và reply, cần migration để tách field:

| Field cũ | Ý nghĩa có thể có | Field mới |
|---|---|---|
| ts của message gốc | Root message timestamp | root_ts |
| ts của reply | Timestamp của reply cụ thể | reply_ts |
| thread_ts của reply | Root timestamp | root_ts |
| channel name | Tên hiển thị | channel_id + channel_name_snapshot |

Không thể tự động suy ra root từ một ts reply nếu dữ liệu cũ không lưu thread_ts. Có thể đối soát bằng conversations.replies khi còn quyền truy cập, hoặc lấy lại từ event/audit history. Những record không xác minh được nên chuyển sang trạng thái NEEDS_RECONCILIATION.

Migration nên:

1. Thêm cột mới root_ts, reply_ts và channel_id nếu chưa có.
2. Backfill từ nguồn dữ liệu có thể xác minh.
3. So sánh workspace/installation context.
4. Đánh dấu record không đủ thông tin.
5. Chuyển sender sang đọc field mới.
6. Giữ field cũ trong thời gian quan sát nếu cần rollback.
7. Sau khi đối soát hoàn tất mới loại bỏ field cũ theo migration riêng.

Không cập nhật hàng loạt root_ts = ts cho mọi record; điều đó chỉ đúng với top-level message và sẽ làm sai các thread reply.

## 19. Xử lý message top-level đã gửi nhầm

Slack không cung cấp một thao tác chung để chuyển một top-level message đã tạo thành reply trong một thread chỉ bằng cách sửa thread_ts. chat.update cập nhật nội dung/blocks của message, không biến message thành một reply của thread khác.

Khi đã gửi nhầm:

- Giữ lại message nếu nó chứa thông tin cần audit hoặc người dùng đã tương tác.
- Gửi một reply đúng thread với nội dung tham chiếu tới message cũ nếu cần khôi phục luồng trao đổi.
- Nếu message cũ là duplicate và policy cho phép, operator có thể xóa bằng chat.delete với đúng channel và ts.
- Ghi audit cho thao tác xóa/repost; tránh xóa tự động khi chưa xác định message đã được đọc hoặc có phản hồi.
- Không retry top-level message cũ như thể đó là một thread reply.

Nếu phải repost vào thread, dùng cùng idempotency key/delivery state để không tạo nhiều reply khi thao tác repair bị retry. Lưu liên kết giữa message cũ và message mới để truy vết.

## 20. Kiểm thử hồi quy cho channel, ts và thread_ts

Unit test nên kiểm tra hàm resolve root:

- Top-level message có ts và không có thread_ts → root là ts.
- Thread reply có ts và thread_ts → root là thread_ts.
- Reply thứ hai trong cùng thread vẫn resolve cùng root.
- Thiếu cả hai timestamp → lỗi reference, không tạo request.
- event_ts không bao giờ được dùng thay root.
- Timestamp được giữ nguyên string, không chuyển qua số.

Sender test:

- Request có đúng channel ID và root thread_ts.
- reply_broadcast mặc định false nếu không được yêu cầu.
- Thread target lỗi không kích hoạt fallback top-level khi policy là THREAD_REQUIRED.
- Channel của installation khác bị từ chối.
- thread_ts rỗng/null không được gửi.

Integration/contract test:

- Mock chat.postMessage trả success với channel, ts và thread metadata phù hợp.
- Mock thread_not_found, channel_not_found, not_in_channel, missing_scope.
- Mock HTTP 429 và xác nhận retry giữ nguyên root reference.
- Mock timeout sau khi Slack có thể nhận request; delivery chuyển UNKNOWN và đối soát trước retry.
- Dùng conversations.replies để xác minh root và reply trong sandbox.

## 21. Ma trận chẩn đoán nhanh

| Triệu chứng | Kiểm tra đầu tiên | Kết quả mong đợi |
|---|---|---|
| Message xuất hiện top-level | Request có thread_ts không? | Có root timestamp hợp lệ |
| Reply nằm trong channel feed | reply_broadcast có bật không? | Tắt nếu không muốn broadcast |
| thread_not_found | thread_ts có phải root của channel đó không? | Root timestamp đúng |
| channel_not_found | Channel ID và installation team có khớp không? | Cùng workspace/context |
| Reply thứ hai tạo thread khác | Có dùng reply.ts thay root không? | Tất cả reply dùng cùng root_ts |
| Reply đi sai channel | Channel ID có được lấy từ cùng parent reference không? | Channel/root là một cặp |
| Thread reference sau migration bị sai | Backfill có dùng ts của mọi record làm root không? | Chỉ top-level mới lấy ts làm root |
| Message được broadcast ngoài feed | reply_broadcast và thread_ts trong response | Vẫn là reply nếu root khớp |

## 22. Ví dụ tổng hợp: sửa lỗi reply của incident

Ứng dụng tạo một top-level message cho incident INC-2081 trong channel C_SUPPORT. Slack trả response có channel=C_SUPPORT và ts=1712345678.000100. Ứng dụng lưu reference với root_ts=1712345678.000100.

Một kỹ sư trả lời thread. Events API gửi message reply có ts=1712345690.000200 và thread_ts=1712345678.000100. Worker đọc payload nhưng code cũ lấy message.ts làm timestamp cần gửi. Request chat.postMessage vì thế dùng channel C_SUPPORT cùng thread_ts=1712345690.000200, không phải root. API báo lỗi thread reference hoặc hành vi không khớp với thread mong muốn.

Nhóm phát triển sửa resolver: nếu message đã có thread_ts, dùng trường đó làm root; chỉ dùng ts khi message là top-level. Họ tách model thành root_ts và reply_ts, giữ timestamp dạng String, đồng thời lấy channel ID từ cùng message context. Sender chỉ nhận một SlackThreadReference đã được xác minh.

Khi reply tiếp theo được gửi, request chứa channel=C_SUPPORT, thread_ts=1712345678.000100 và reply_broadcast=false. Slack trả ts mới cho reply; ứng dụng lưu timestamp này riêng nhưng vẫn giữ root timestamp ban đầu. Những reply sau tiếp tục dùng cùng root, không tạo thread mới.

Nhóm cũng thêm test cho top-level, thread reply, reply thứ hai, timestamp sai channel, thiếu thread_ts, broadcast và timeout. Nếu một delivery bắt buộc vào thread mà reference không hợp lệ, worker chuyển BLOCKED_INVALID_THREAD_REFERENCE thay vì bỏ thread_ts rồi gửi top-level. Nhờ vậy, lỗi dữ liệu được phát hiện sớm và không làm channel bị nhiễu bởi các message rời rạc.

Khi thread reply xuất hiện thành tin mới, hãy kiểm tra request thực tế và xác minh cặp channel + thread_ts. Dùng root timestamp, không dùng timestamp của reply gần nhất hoặc event timestamp; giữ nguyên timestamp dạng chuỗi; kiểm tra reply_broadcast; và không fallback top-level khi nghiệp vụ yêu cầu thread. Các quy tắc này giúp Slack sender Java/Spring giữ đúng ngữ cảnh hội thoại qua Events API, Block Kit interaction, queue worker và retry.
