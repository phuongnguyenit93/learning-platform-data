# Giới hạn cập nhật tin ephemeral và thông điệp do danh tính khác gửi

Slack phân biệt message thông thường, message ephemeral và danh tính đã tạo message. Những khác biệt này quyết định ứng dụng có thể lưu tham chiếu, cập nhật, xóa hay tiếp tục một thread hay không. Một message xuất hiện trong giao diện Slack không có nghĩa mọi token của cùng một app đều có thể sửa nó.

Với `SUPPORT_NOTIFICATION_SLACK` trên Java/Spring, cần chọn đúng loại message theo mục tiêu. Dùng ephemeral để trả phản hồi riêng, ngắn hạn cho một người trong conversation; dùng `chat.postMessage` cho cảnh báo cần tồn tại trong lịch sử, có thể tham chiếu bằng timestamp và tiếp tục trong thread. Khi cập nhật hoặc xóa message thông thường, dùng token đại diện cho đúng tác giả đã gửi message đó. `chat.update` không phải công cụ sửa mọi message mà app nhìn thấy.

## 1. Message thông thường và ephemeral khác nhau thế nào?

### Message thông thường

`chat.postMessage` đăng message vào một conversation như channel hoặc DM. Message xuất hiện trong lịch sử conversation theo quyền truy cập của thành viên và có thể được tham chiếu bằng cặp `channel` và `ts` mà Slack trả về. Ứng dụng có thể lưu tham chiếu này để cập nhật message bằng `chat.update`, xóa bằng `chat.delete` hoặc đăng reply bằng `thread_ts`, miễn là đáp ứng quyền và điều kiện tác giả.

Đây là lựa chọn phù hợp cho cảnh báo vận hành, thông báo sự cố, báo cáo định kỳ hoặc thông tin cần giữ lại để người khác xem sau. Nếu một cảnh báo cần được theo dõi trong thread, hãy tạo message gốc bằng `chat.postMessage` và lưu `channel_id` cùng `ts`.

### Ephemeral message

`chat.postEphemeral` gửi một message chỉ hiển thị với user được chỉ định trong conversation. Người khác trong cùng channel không nhìn thấy nội dung ephemeral đó. Nó phù hợp với phản hồi riêng cho thao tác của một người, ví dụ báo lỗi nhập liệu, xác nhận một hành động hoặc nhắc rằng người dùng không có quyền thực hiện thao tác.

Ephemeral có những giới hạn quan trọng:

- Slack không bảo đảm ephemeral message luôn được giao tới người dùng.
- Ephemeral không tồn tại như message thông thường trong lịch sử conversation và có thể biến mất khi người dùng tải lại Slack.
- Không dùng ephemeral làm cảnh báo quan trọng cần được lưu giữ, kiểm toán hoặc chuyển giao cho người trực khác.
- Không dùng ephemeral làm message gốc của thread cần theo dõi lâu dài.
- Không thể cập nhật hoặc xóa ephemeral bằng `chat.update` hoặc `chat.delete` như message thông thường.

Response của `chat.postEphemeral` có thể cung cấp `message_ts` trong một số trường hợp, nhưng timestamp đó không biến ephemeral thành message bền vững và không làm cho `chat.update` có thể sửa nó. Hãy xem kết quả gửi ephemeral là phản hồi tạm thời, không phải một message reference có vòng đời giống message thường.

| Tiêu chí | `chat.postMessage` | `chat.postEphemeral` |
|---|---|---|
| Ai nhìn thấy? | Thành viên có quyền xem conversation | User được chỉ định |
| Lưu trong lịch sử conversation? | Có | Không như message thông thường |
| Có bảo đảm người dùng nhận được? | Không nên suy ra người dùng đã đọc chỉ từ API success | Slack không bảo đảm ephemeral được giao |
| Dùng làm thread root bền vững? | Phù hợp | Không phù hợp |
| `chat.update` / `chat.delete` | Có thể, nếu đúng tác giả và quyền | Không hỗ trợ cho ephemeral |
| Use case phù hợp | Cảnh báo, thông báo nhóm, nội dung cần theo dõi | Phản hồi riêng, ngắn hạn cho một người |

## 2. Gửi ephemeral đúng user và conversation

Method `chat.postEphemeral` cần xác định cả conversation và user nhận. `channel` là conversation ID; `user` là user ID. Hai giá trị này không thay thế nhau. User đích phải thuộc ngữ cảnh conversation phù hợp và token của installation phải có quyền thực hiện method.

Ví dụ Java Slack SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostEphemeralResponse;

public class SlackEphemeralNotifier {
    private final MethodsClient methods;

    public SlackEphemeralNotifier(MethodsClient methods) {
        this.methods = methods;
    }

    public void sendPrivateFeedback(
        String conversationId,
        String userId,
        String message
    ) throws Exception {
        ChatPostEphemeralResponse response = methods.chatPostEphemeral(request -> request
            .channel(conversationId)
            .user(userId)
            .text(message)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack ephemeral message failed: " + response.getError()
            );
        }
        // API chấp nhận request không có nghĩa user đã đọc hoặc chắc chắn đã nhận.
    }
}
```

`MethodsClient` phải được tạo từ token của đúng installation/workspace. Kiểm tra scope `chat:write` và điều kiện truy cập conversation theo loại channel cùng tài liệu method hiện hành. User nhận phải là người phù hợp trong conversation; nếu user không thuộc conversation hoặc token không truy cập được, Slack có thể từ chối request.

Không lấy user ID từ một trường tự do do client gửi lên rồi gửi ngay. Nếu user ID đến từ Slack interaction payload, xác minh nguồn request và đối chiếu `team_id`, installation cùng ngữ cảnh conversation. Nếu user ID đến từ hệ thống nội bộ, kiểm tra mapping tới Slack user trong đúng workspace.

## 3. Vì sao ephemeral không thể được cập nhật bằng `chat.update`?

`chat.update` làm việc với message thông thường đã được đăng và định danh bằng `channel` cùng `ts`. Ephemeral được Slack xử lý như phản hồi tạm thời dành cho một user, không có vòng đời message bền vững trong conversation. Vì vậy, việc lưu `message_ts` nếu response có trả về cũng không cho phép dùng `chat.update` để thay nội dung ephemeral.

Nếu cần thay đổi nội dung phản hồi riêng, hãy chọn một trong các cách sau:

- Gửi một ephemeral message mới giải thích trạng thái mới.
- Dùng response mechanism gắn với interaction, nếu thao tác bắt nguồn từ một interactive payload và còn trong thời hạn sử dụng.
- Nếu trạng thái cần được theo dõi lâu dài, đăng message thông thường bằng `chat.postMessage` rồi cập nhật chính message đó bằng `chat.update`.

Không cố gọi `chat.update` với timestamp của ephemeral rồi retry khi nhận lỗi. Đây là giới hạn về loại message, không phải lỗi mạng tạm thời.

## 4. Message thông thường chỉ có thể được sửa bởi đúng tác giả

Slack gắn message với danh tính đã tạo nó. Khi backend gọi `chat.postMessage`, tác giả là bot hoặc user tương ứng với token đã xác thực request. Việc cùng một Slack app có nhiều token không làm các danh tính đó trở thành một.

Trong trường hợp thông thường, `chat.update` và `chat.delete` chỉ cho phép tác giả đã xác thực thao tác với message do chính danh tính đó gửi. Ví dụ:

- Message do bot đăng bằng bot token có thể được cập nhật bằng bot token của đúng installation đó, nếu method và quyền vẫn hợp lệ.
- Message do người dùng đăng bằng user token thuộc danh tính người dùng đó; bot token của app không thể tự nhận là tác giả để sửa message.
- Message do một bot khác hoặc một user khác gửi không thể được sửa chỉ vì app hiện tại có thể đọc conversation.

Vì thế, một ứng dụng có cả bot token (`xoxb-...`) và user token (`xoxp-...`) phải theo dõi token identity đã tạo message. Dùng token khác loại hoặc token của user khác có thể dẫn tới lỗi như `cant_update_message`, `cant_delete_message` hoặc lỗi quyền tương ứng.

### Cập nhật message do bot tạo

Khi đăng message gốc, lưu `channel` và `ts` từ response thành công. Sau đó, dùng cùng bot identity để gọi `chat.update`:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import com.slack.api.methods.response.chat.ChatUpdateResponse;

public class SlackMessageLifecycle {
    private final MethodsClient methods;

    public SlackMessageLifecycle(MethodsClient methods) {
        this.methods = methods;
    }

    public MessageReference publish(String channelId, String text) throws Exception {
        ChatPostMessageResponse posted = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!posted.isOk() || posted.getTs() == null) {
            throw new IllegalStateException(
                "Slack post failed: " + posted.getError()
            );
        }

        return new MessageReference(posted.getChannel(), posted.getTs());
    }

    public void update(MessageReference message, String newText) throws Exception {
        ChatUpdateResponse updated = methods.chatUpdate(request -> request
            .channel(message.channelId())
            .ts(message.timestamp())
            .text(newText)
        );

        if (!updated.isOk()) {
            throw new IllegalStateException(
                "Slack update failed: " + updated.getError()
            );
        }
    }

    public record MessageReference(String channelId, String timestamp) {}
}
```

Đoạn mã giả định `MethodsClient` đã được khởi tạo với bot token đã tạo message và token vẫn thuộc installation có quyền truy cập conversation. Nếu message được tạo bởi user token hoặc bot identity khác, hãy dùng đúng credential của tác giả nếu ứng dụng được phép và còn có credential đó. Không dùng token của workspace khác chỉ vì `channel_id` có vẻ hợp lệ.

### Xóa message cũng có giới hạn tác giả

`chat.delete` tuân theo nguyên tắc tương tự: xác định message bằng `channel` và `ts`, sau đó gọi bằng danh tính có quyền xóa message đó. Không dùng xóa như cách sửa nội dung do người khác gửi. Nếu không có quyền xóa, hãy đăng phản hồi hoặc cập nhật một message do chính app sở hữu để làm rõ trạng thái.

Chính sách quản trị workspace hoặc các API quản trị chuyên biệt có thể có quyền kiểm duyệt rộng hơn trong một số bối cảnh. Đó là luồng quyền riêng, không nên suy ra từ bot token và `chat:write`; ứng dụng thông báo thông thường nên thiết kế theo quyền tác giả của message.

## 5. Phân biệt tác giả, người nhận và người tương tác

Một message có thể có nhiều danh tính liên quan nhưng mỗi danh tính mang ý nghĩa khác nhau:

| Danh tính | Ý nghĩa | Trường/ngữ cảnh thường gặp |
|---|---|---|
| Tác giả | Bot hoặc user đã tạo message | `user`, `bot_id`, app/installation và token dùng khi gửi |
| Người nhận ephemeral | User duy nhất được nhắm tới trong conversation | Tham số `user` của `chat.postEphemeral` |
| Người tương tác | User nhấn button, chọn menu hoặc gửi modal | `user` trong interaction payload |
| Người sở hữu nghiệp vụ | Người được gán xử lý incident trong hệ thống nội bộ | Dữ liệu ứng dụng, không suy ra chỉ từ tác giả Slack |

Ví dụ: bot gửi cảnh báo vào `#incident-response`; Alice nhấn button “Nhận xử lý”; backend ghi nhận Alice là người phụ trách và gửi ephemeral xác nhận riêng cho Alice. Tác giả message gốc vẫn là bot, người tương tác là Alice và người nhận ephemeral là Alice. Nếu sau đó bot muốn cập nhật message gốc thành “Đang được Alice xử lý”, nó dùng bot token đã tạo message gốc. Nếu muốn gửi riêng xác nhận, nó dùng `chat.postEphemeral` với user ID của Alice.

Không đổi vai trò của các danh tính trong dữ liệu nội bộ. `user_id` của người nhấn button không biến họ thành tác giả của message gốc. Tương tự, việc bot gửi ephemeral cho Alice không có nghĩa bot đã cập nhật message gốc trong channel.

## 6. Ngoại lệ có kiểm soát: response URL từ interaction

Một interactive payload có thể chứa `response_url`. Đây là URL phản hồi gắn với lần tương tác cụ thể, cho phép ứng dụng gửi phản hồi hoặc trong những trường hợp được Slack hỗ trợ thay thế/xóa message gốc bằng các trường như `replace_original` hoặc `delete_original`.

Đây là cơ chế riêng của interaction response, không phải quyền tổng quát để sửa bất kỳ message nào. Nó chỉ có khi Slack cung cấp response URL cho payload tương tác, bị giới hạn về thời gian và số lần sử dụng theo quy định của Slack. Ứng dụng không thể tự tạo URL này hoặc dùng nó cho một message bất kỳ.

Khi dùng response URL:

- Chỉ sử dụng cho phản hồi thuộc interaction đã phát sinh URL.
- Kiểm tra loại payload và khả năng thay thế/xóa original message theo tài liệu tương ứng.
- Không log, không trả response URL cho frontend và không lưu nó như credential lâu dài.
- Thực hiện acknowledgement đúng hạn; tác vụ dài nên chạy bất đồng bộ và dùng response URL khi vẫn còn hiệu lực.
- Nếu response URL hết hạn hoặc đã vượt giới hạn sử dụng, dùng một message mới qua Web API theo quyền thông thường.

Response URL có thể là cách phù hợp để cập nhật phản hồi tương tác hoặc một ephemeral response trong ngữ cảnh mà Slack cho phép. Nó không làm cho `chat.update` có thể cập nhật ephemeral, cũng không cho phép app sửa message do danh tính bất kỳ gửi.

## 7. Lưu message reference và credential identity

Đối với message thông thường cần cập nhật, không chỉ lưu `ts`. Một tham chiếu nội bộ nên chứa đủ ngữ cảnh để chọn đúng token và conversation:

| Trường | Ý nghĩa |
|---|---|
| `installationId` | Installation Slack đã gửi message |
| `teamId` | Workspace chứa conversation |
| `channelId` | Conversation ID |
| `messageTs` | Timestamp message do Slack trả về |
| `authorType` | `BOT` hoặc `USER` theo danh tính gửi |
| `authorId` | Bot/user ID của tác giả nếu có |
| `credentialRef` | Tham chiếu secret/token của đúng installation và identity |
| `deliveryType` | `PERSISTENT` hoặc `EPHEMERAL` |

Chỉ tạo bản ghi `MessageReference` có thể cập nhật cho message thông thường mà ứng dụng sở hữu. Với ephemeral, có thể ghi nhận một delivery attempt nội bộ gồm destination, user ID, kết quả API và correlation ID; không đánh dấu nó là message bền vững có thể update/delete. Nếu response ephemeral trả `message_ts`, lưu trường đó chỉ khi có mục đích đối soát rõ ràng và luôn giữ cờ loại message để không gọi nhầm `chat.update`.

Trong hệ thống nhiều workspace, credential reference phải gắn với installation. Cùng một app có thể được cài ở nhiều workspace; không chọn token chỉ từ `authorId` hoặc channel ID. Resolver cần xác định installation, loại token, tác giả và trạng thái credential trước khi gọi method.

## 8. Chọn cách phản hồi theo mục tiêu

| Mục tiêu | Cách phù hợp | Lý do |
|---|---|---|
| Báo riêng cho người nhấn button rằng thao tác đã được nhận | Ephemeral message hoặc interaction response | Chỉ người thao tác cần thấy phản hồi |
| Gửi cảnh báo P1 cho cả nhóm trực | `chat.postMessage` | Cần nội dung bền vững và nhiều người cùng theo dõi |
| Cập nhật trạng thái của cảnh báo do bot đăng | `chat.update` bằng cùng bot identity | Tác giả có quyền cập nhật message của mình |
| Trả lời trong thread của cảnh báo | `chat.postMessage` với `thread_ts` | Giữ trao đổi trong conversation và thread đã có |
| Sửa message do user khác gửi | Không dùng `chat.update` bằng bot token | App không phải tác giả; đăng phản hồi mới hoặc dùng luồng quản trị được cấp quyền nếu thực sự cần |
| Xóa ephemeral đã gửi | Không dùng `chat.delete` | Ephemeral không có vòng đời update/delete như message thường |
| Cập nhật phản hồi gốc của một interaction | Dùng `response_url` nếu payload hỗ trợ và còn hiệu lực | Đây là quyền phản hồi giới hạn theo interaction |

Nguyên tắc lựa chọn đơn giản: nếu thông tin phải tồn tại và có thể theo dõi, hãy tạo message thông thường; nếu chỉ cần phản hồi riêng cho một user trong lúc thao tác, dùng ephemeral hoặc interaction response. Khi muốn sửa message, xác định tác giả trước khi chọn token.

## 9. Lỗi thường gặp và cách xử lý

| Lỗi / tình huống | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `cant_update_message` | Token hiện tại không phải danh tính tạo message hoặc message không cho phép cập nhật | Kiểm tra tác giả, token identity và installation; đăng phản hồi mới nếu không sở hữu message |
| `cant_delete_message` | Danh tính hiện tại không có quyền xóa message | Không retry bằng cùng token; xác minh tác giả và chính sách quản trị |
| `message_not_found` | Sai `channel`/`ts`, message không còn tồn tại hoặc token không truy cập được conversation | Kiểm tra message reference và workspace; không suy đoán timestamp |
| `user_not_in_channel` | User đích không thuộc conversation hoặc không đáp ứng điều kiện method | Kiểm tra user mapping và membership trước khi gửi ephemeral |
| `missing_scope` | Installation chưa được cấp scope cần thiết | Đối chiếu method, xin scope tối thiểu và cấp quyền lại theo quy trình OAuth |
| Ephemeral không hiển thị với user | Slack không bảo đảm delivery, user không phù hợp hoặc ngữ cảnh conversation sai | Không dùng ephemeral cho cảnh báo bắt buộc; xác minh user, conversation và response |
| Ephemeral biến mất sau reload | Hành vi của message tạm thời | Dùng message thông thường nếu cần lưu giữ |
| Update nhầm message | Lưu thiếu installation hoặc ghép nhầm channel/ts | Dùng message reference có đủ workspace, channel, ts và author identity |
| HTTP 429 | Vượt rate limit của method | Tôn trọng `Retry-After`, backoff có jitter và giới hạn retry |

Không retry lỗi quyền hoặc lỗi tác giả như lỗi mạng. Retry một request `chat.update` bằng token sai identity sẽ không làm token có thêm quyền. Tương tự, gửi lại ephemeral không đảm bảo người dùng sẽ nhận được phản hồi và có thể tạo nhiều thông báo tạm thời.

## 10. Kiểm thử vòng đời message

Kiểm thử cần bao gồm cả loại message, tác giả và người nhận:

1. **Ephemeral đúng người:** gửi tới user A trong conversation hợp lệ; xác nhận user B không nhìn thấy nội dung.
2. **Ephemeral không bền vững:** kiểm tra message không xuất hiện như message thông thường trong history và có thể biến mất khi reload.
3. **Không update ephemeral:** thử `chat.update` với timestamp nếu response có trả về; xác nhận ứng dụng không coi ephemeral là message có thể cập nhật.
4. **Message do bot tạo:** đăng bằng bot token, lưu channel/ts và cập nhật bằng cùng bot identity.
5. **Sai tác giả:** đăng bằng user token hoặc bot identity khác rồi thử update/delete bằng token không phải tác giả; xác nhận lỗi được phân loại và không retry vô hạn.
6. **Thread:** tạo message gốc bằng `chat.postMessage`, sau đó reply bằng cùng conversation và `thread_ts` hợp lệ.
7. **Interaction response:** kiểm tra `response_url` chỉ được dùng trong payload có cung cấp URL, đúng mục đích và trong thời hạn.
8. **Đa workspace:** message reference của installation A không được gửi qua token của installation B.
9. **Thu hồi token:** token tác giả bị thu hồi phải tạo lỗi xác thực và chuyển sang quy trình cấp quyền lại, không đổi sang token khác để giả danh.
10. **Retry và trùng:** kiểm tra 429 theo `Retry-After`; bảo đảm retry không tạo nhiều hành động nghiệp vụ hoặc message ngoài ý muốn.

Trong unit test, mock `MethodsClient` để xác nhận `chat.postEphemeral` nhận đúng `channel` và `user`, còn `chat.update` dùng đúng `channel`, `ts` và client gắn với credential của tác giả. Trong integration test, dùng workspace thử nghiệm và hai danh tính riêng biệt để xác nhận ranh giới quyền thực tế. Không dùng channel production để thử xóa hoặc sửa message.

## 11. Checklist trước khi cập nhật hoặc xóa message

- Message là persistent hay ephemeral?
- Nếu là ephemeral, có đang cố dùng nhầm `chat.update` hoặc `chat.delete` không?
- Message được gửi trong installation/workspace nào?
- Tác giả là bot hay user, và ID tác giả nào đã tạo message?
- Token hiện tại có đại diện đúng tác giả không?
- `channel_id` và `ts` có thuộc cùng message reference không?
- Method có scope và quyền conversation cần thiết không?
- Nếu là interaction response, Slack có cung cấp `response_url` hợp lệ và còn hiệu lực không?
- Nếu không có quyền cập nhật, có thể đăng reply hoặc message mới để làm rõ trạng thái không?
- Log có tránh token, response URL và dữ liệu nhạy cảm không?

Ephemeral là phản hồi riêng và tạm thời; message thông thường có vòng đời gắn với conversation và tác giả. `chat.update`/`chat.delete` cần đúng danh tính đã tạo message, còn `response_url` chỉ là ngoại lệ giới hạn theo một interaction cụ thể. Khi lưu rõ loại message, workspace, channel, timestamp và author identity, ứng dụng Java/Spring có thể cập nhật đúng thông báo, giữ thread nhất quán và tránh nhầm quyền giữa bot với người dùng.
