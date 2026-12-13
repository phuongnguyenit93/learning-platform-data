# Tiêu chí chọn channel, thread hoặc tin nhắn trực tiếp

Một thông báo Slack có thể được gửi vào channel, nối tiếp một thread đang có hoặc gửi riêng cho một người. Chọn đúng hình thức giúp thông tin đến đúng nhóm, giữ được ngữ cảnh xử lý và tránh làm phiền những người không cần hành động. Chọn sai có thể khiến cảnh báo quan trọng bị chìm trong channel đông người, cập nhật sự cố bị tách rời hoặc thông tin nội bộ xuất hiện ở nơi quá rộng.

Bài học này thuộc chương **Chọn cơ chế gửi** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là xây dựng tiêu chí chọn đích nhận và cách tổ chức vòng đời của một thông báo.

Sau bài học, bạn có thể:

- Chọn channel khi một nhóm cần cùng nhìn thấy và phối hợp xử lý.
- Chọn thread khi thông báo là phần tiếp nối của một sự kiện đã có.
- Chọn DM khi một người cụ thể cần nhận và thực hiện hành động.
- Kết hợp channel, thread và DM trong một quy trình cảnh báo mà không gửi trùng không cần thiết.
- Biểu diễn quyết định định tuyến thành chính sách có thể kiểm thử trong ứng dụng Java/Spring.

## 1. Ba cách gửi giải quyết ba nhu cầu khác nhau

Channel, thread và DM không phải ba kiểu trình bày có thể thay thế tùy ý. Mỗi cách thể hiện một lựa chọn về người xem, ngữ cảnh và trách nhiệm xử lý.

| Hình thức | Dùng khi | Câu hỏi cần trả lời |
|---|---|---|
| Channel | Một nhóm hoặc nhiều vai trò cần cùng biết sự kiện | Ai trong nhóm cần nhìn thấy và phối hợp? |
| Thread | Tin nhắn mới là cập nhật của một thông báo đã gửi | Cập nhật này thuộc sự cố hoặc công việc nào? |
| DM | Một người nhận cụ thể cần biết hoặc thực hiện hành động | Ai chịu trách nhiệm tiếp theo? |

Channel xác định phạm vi người có thể xem theo quyền thành viên của channel. Thread gắn một hoặc nhiều câu trả lời với tin nhắn gốc trong chính conversation đó; thread không tạo ra một phạm vi quyền truy cập mới. DM hướng thông tin đến cuộc trò chuyện với người dùng đã xác định.

Một sự kiện có thể cần nhiều bước. Ví dụ, hệ thống gửi cảnh báo đầu tiên vào channel hỗ trợ để cả nhóm cùng biết; các cập nhật tiến độ nối tiếp trong thread; nếu sự cố chưa được nhận xử lý, hệ thống gửi DM cho người trực ca. Đây là ba lần gửi phục vụ ba mục đích khác nhau. Chỉ thực hiện bước nào có lý do nghiệp vụ rõ ràng và có chính sách giới hạn tần suất.

## 2. Tiêu chí chọn đích nhận

Trước khi chọn API hoặc viết code gửi tin, hãy đánh giá thông báo theo các tiêu chí sau.

### Phạm vi người xem

Xác định ai có quyền và cần biết nội dung:

- Nếu nhiều thành viên của một nhóm cần theo dõi, dùng channel của nhóm đó.
- Nếu chỉ một nhóm nhỏ được phép xem, dùng channel riêng tư đã được quản lý thành viên.
- Nếu chỉ một người cần nhận hành động, cân nhắc DM tới người đó.

Không chọn channel công khai chỉ vì dễ cấu hình. Nội dung phải phù hợp với phạm vi người xem của channel. Channel riêng tư cũng không tự động làm cho mọi dữ liệu trở nên an toàn; ứng dụng vẫn phải tuân thủ phân loại dữ liệu và chính sách lưu trữ của workspace.

### Trách nhiệm xử lý

Thông báo chỉ để nhiều người cùng biết thường phù hợp với channel. Thông báo yêu cầu một người xác nhận, phê duyệt hoặc xử lý một tác vụ có thể phù hợp với DM. Nếu người nhận chưa được phân công rõ ràng, không tự đoán người nhận từ tên hiển thị hoặc gửi hàng loạt cho nhiều người; hãy đưa sự kiện về hàng đợi cần phân công hoặc channel của nhóm chịu trách nhiệm.

### Mối liên hệ với thông báo trước

Nếu tin nhắn là cập nhật của một sự cố đang mở, hãy trả lời trong thread của thông báo gốc. Ví dụ: sự cố được tạo, có người nhận xử lý, trạng thái thay đổi và cuối cùng được khôi phục. Các cập nhật nên ở cùng thread để người đọc có thể xem toàn bộ diễn biến tại một nơi.

Chỉ tạo thread khi đã có tin nhắn gốc và ứng dụng lưu được conversation ID cùng timestamp `ts` của tin gốc. Nếu không có tin nhắn gốc, hãy gửi thông báo mới vào channel hoặc DM phù hợp.

### Mức độ nhạy cảm

Mức độ nhạy cảm quyết định phạm vi channel trước khi cân nhắc sự tiện lợi. Cảnh báo bảo mật hoặc dữ liệu vận hành bị giới hạn nên đi vào channel riêng tư có thành viên được xác nhận. Không chuyển một thông báo riêng tư sang channel công khai chỉ vì bot không gửi được vào đích ban đầu.

DM giới hạn người tham gia cuộc trò chuyện, nhưng không thay thế quy trình quản lý quyền truy cập và lưu trữ của tổ chức. Không đưa mật khẩu, bot token, webhook URL hoặc bí mật khác vào nội dung thông báo.

### Tần suất và mức độ gây nhiễu

Một channel có thể nhận nhiều sự kiện từ nhiều dịch vụ. Nếu gửi một tin cho mỗi lần kiểm tra định kỳ, một lỗi kéo dài có thể tạo ra hàng trăm tin giống nhau. Hãy gom nhóm sự kiện, giới hạn tần suất và dùng thread cho cập nhật cùng sự cố.

DM cũng có thể gây nhiễu nếu gửi cho mọi thành viên hoặc gửi lại cùng một nhắc việc liên tục. Chỉ gửi DM khi người nhận có hành động cụ thể hoặc đã đăng ký nhận loại thông báo đó. Có thể dùng một lần nhắc lại sau thời hạn đã định, sau đó chuyển trạng thái cho người trực hoặc hàng đợi xử lý.

### Khả năng theo dõi và kiểm toán

Thông báo cần được truy vết bằng mã sự kiện nội bộ, thời điểm, đích nhận và kết quả gửi. Với channel hoặc thread, lưu conversation ID và timestamp tin gốc để các cập nhật sau được nối đúng ngữ cảnh. Với DM, lưu user ID của người nhận và conversation ID được Slack trả về khi mở DM.

Không dùng tên channel hoặc tên hiển thị của người dùng làm khóa định tuyến bền vững vì chúng có thể thay đổi. Hãy lưu ID và quản lý ánh xạ ID qua cấu hình được kiểm soát.

## 3. Khi nào nên chọn channel?

Chọn channel khi thông báo có giá trị đối với một nhóm và cần tạo khả năng quan sát chung. Ví dụ:

- Dịch vụ bắt đầu suy giảm và nhóm hỗ trợ cần theo dõi.
- Một bản phát hành hoàn tất hoặc thất bại và nhóm triển khai cần biết.
- Một cảnh báo vận hành cần nhiều vai trò cùng phối hợp.
- Một thay đổi trạng thái ảnh hưởng tới cả nhóm trực ca.

Channel giúp mọi thành viên có quyền truy cập nhìn thấy cùng một thông tin. Nhóm có thể trao đổi, phân công và tìm lại lịch sử trong cùng không gian. Chọn channel theo trách nhiệm của nhóm, không chỉ theo tên dịch vụ phát sinh sự kiện.

Ví dụ, `#support-alerts` phù hợp với cảnh báo cần nhóm hỗ trợ theo dõi; `#deployments` phù hợp với kết quả triển khai. Sự kiện bảo mật bị giới hạn người xem cần một channel riêng tư như `security-incidents`, với bot đã được mời vào channel.

Với Web API, `chat.postMessage` nhận conversation ID ở trường `channel`. Bot cần quyền gửi phù hợp và phải là thành viên của channel nếu channel yêu cầu. Scope `chat:write.public` có thể cho phép bot đăng vào channel công khai mà chưa tham gia, nhưng không cấp quyền truy cập channel riêng tư. Với Incoming Webhook, đích nhận được gắn khi cấu hình webhook; cách này thích hợp với tuyến channel cố định. Nếu cần chọn đích khác nhau theo từng sự kiện, Web API thường phù hợp hơn.

Không gửi vào channel chỉ vì channel đó có nhiều thành viên. Nếu chỉ một nhóm chuyên trách cần hành động, gửi tới channel của nhóm đó để tránh làm loãng các kênh chung. Tránh dùng mention diện rộng như `@here` hoặc `@channel` cho sự kiện thông thường; chỉ dùng khi mức độ khẩn cấp và quy ước của nhóm thực sự yêu cầu.

## 4. Khi nào nên chọn thread?

Chọn thread khi thông báo mới thuộc cùng một sự kiện hoặc công việc đã có tin nhắn gốc. Thread giữ các cập nhật trong cùng conversation và gắn chúng với một mốc ban đầu.

Một vòng đời sự cố có thể diễn ra như sau:

1. Ứng dụng phát hiện lỗi và đăng cảnh báo gốc vào channel hỗ trợ.
2. Người trực nhận xử lý; ứng dụng cập nhật trạng thái trong thread.
3. Dịch vụ phục hồi; ứng dụng gửi thông báo khôi phục vào chính thread đó.
4. Sự cố được đóng; hệ thống lưu mã sự cố và kết quả cuối cùng.

Khi đăng tin gốc bằng Web API, Slack trả về `ts`. Ứng dụng cần lưu cặp `conversation_id` và `ts`. Khi gửi cập nhật, truyền conversation ID vào `channel` và timestamp tin gốc vào `thread_ts` của `chat.postMessage`.

```json
{
  "channel": "C0123456789",
  "thread_ts": "1732100000.000100",
  "text": "Đã xác định nguyên nhân và đang triển khai bản sửa."
}
```

`thread_ts` phải thuộc đúng conversation được truyền trong `channel`. Không dùng timestamp của một tin ở channel khác. Thread kế thừa phạm vi truy cập của conversation chứa tin gốc: thread trong channel riêng tư vẫn chỉ dành cho thành viên channel riêng tư.

Thread đặc biệt hữu ích khi có nhiều cập nhật liên tiếp, nhưng không nên biến nó thành nơi chứa mọi thông tin không liên quan. Một sự kiện mới độc lập nên có thông báo gốc riêng, để lịch sử và tìm kiếm phản ánh đúng từng sự kiện.

Không dùng thread nếu chưa có tin gốc, không xác định được conversation ID hoặc không có timestamp hợp lệ. Trong trường hợp đó, tạo thông báo mới theo chính sách channel hoặc DM. Nếu tin gốc không còn hợp lệ hoặc quyền truy cập đã thay đổi, ghi nhận lỗi để xử lý; không tự chuyển câu trả lời sang một channel rộng hơn.

## 5. Khi nào nên chọn DM?

Chọn DM khi một người dùng cụ thể cần nhận thông tin hoặc thực hiện một hành động riêng. Các ví dụ phù hợp:

- Nhắc người đang trực xác nhận cảnh báo.
- Thông báo một tác vụ được giao riêng đã thất bại.
- Gửi kết quả xử lý cho người đã yêu cầu hoặc đăng ký nhận.
- Escalate tới người chịu trách nhiệm khi channel chưa có người nhận xử lý sau thời hạn.

DM tạo một đường thông báo trực tiếp, nhưng không nên được dùng để thay thế channel của cả nhóm. Nếu nhiều người cần cùng theo dõi tiến độ, channel và thread giữ được ngữ cảnh chung tốt hơn. Nếu một nhóm cần không gian riêng tư liên tục, hãy cân nhắc private channel thay vì dùng group DM như một kênh vận hành lâu dài.

Ứng dụng nên xác định người nhận bằng user ID từ hệ thống danh tính hoặc dữ liệu phân công. Với Web API, gọi `conversations.open` để mở hoặc lấy DM conversation, sau đó dùng conversation ID trả về khi gọi `chat.postMessage`. Không dùng tên hiển thị làm định danh và không giả định user ID có thể thay thế conversation ID trong mọi phương thức gửi.

Trước khi gửi, kiểm tra người nhận còn hợp lệ và có quyền nhận loại thông tin đó. Nếu người phụ trách thay đổi, cập nhật tuyến gửi theo dữ liệu phân công mới. Không gửi một DM nhạy cảm cho người nhận cũ chỉ vì ID đã được lưu từ lần xử lý trước.

DM có thể phù hợp với nhắc việc cá nhân, nhưng cảnh báo nghiêm trọng cần khả năng giám sát của nhóm. Với sự cố cần cả nhóm biết và một cá nhân hành động, hãy đăng sự kiện vào channel rồi gửi DM ngắn cho người chịu trách nhiệm, dẫn chiếu mã sự cố hoặc đường dẫn nội bộ được phép truy cập. Tránh gửi toàn bộ nội dung cảnh báo lần thứ hai nếu người nhận có thể đọc thông tin gốc trong channel.

## 6. Kết hợp channel, thread và DM theo vòng đời sự kiện

Trong hệ thống hỗ trợ, một thông báo có thể đi qua nhiều giai đoạn. Cách tổ chức thường hiệu quả là:

| Giai đoạn | Hình thức | Mục đích |
|---|---|---|
| Phát hiện sự kiện mới | Channel | Tạo điểm bắt đầu chung cho nhóm chịu trách nhiệm |
| Cập nhật cùng sự cố | Thread | Giữ trạng thái và diễn biến ở cạnh tin gốc |
| Cần một người xác nhận | DM | Giao hành động cho người được phân công |
| Sự cố được khôi phục | Thread | Đóng vòng đời tại đúng ngữ cảnh ban đầu |

Ví dụ, khi `payment-api` suy giảm, ứng dụng đăng một cảnh báo gốc vào channel hỗ trợ. Hệ thống lưu `event_id`, conversation ID và `ts`. Khi nhóm xác định được nguyên nhân, một cập nhật được gửi trong thread. Nếu sau thời hạn chưa có ai nhận sự cố, bộ điều phối gửi DM cho người trực ca. Khi dịch vụ phục hồi, ứng dụng gửi kết quả cuối cùng vào thread và đánh dấu sự kiện đã đóng trong kho dữ liệu nội bộ.

Không phải mọi sự kiện đều cần cả ba hình thức. Một thông báo triển khai thành công có thể chỉ cần một tin trong channel. Một tác vụ cá nhân có thể chỉ cần DM. Một chuỗi cập nhật sự cố có thể chỉ cần channel cộng thread. Chính sách cần xác định điều kiện kích hoạt cho từng bước, chẳng hạn chỉ DM khi chưa có người nhận sau một khoảng thời gian và chỉ gửi tin khôi phục khi trạng thái thực sự chuyển từ lỗi sang khỏe.

Nếu cần gửi đồng thời vào channel và DM, hãy xác định rõ hai mục tiêu: channel để cả nhóm quan sát, DM để người được phân công hành động. Nội dung DM nên ngắn, chỉ rõ hành động và tham chiếu sự kiện; không sao chép mọi chi tiết từ channel. Lưu từng lần gửi như một đích giao nhận riêng để có thể theo dõi kết quả và retry độc lập.

## 7. Quy tắc định tuyến có thứ tự ưu tiên

Một chính sách định tuyến rõ ràng nên đánh giá các yếu tố theo thứ tự:

1. **Phạm vi được phép xem:** xác định dữ liệu có bị giới hạn người xem hay không và chọn channel có quyền phù hợp.
2. **Tính liên tục:** nếu là cập nhật của sự kiện đã có, dùng đúng conversation và thread gốc.
3. **Người chịu trách nhiệm:** nếu một cá nhân cần hành động, gửi DM tới người được phân công theo chính sách.
4. **Khả năng phối hợp:** nếu nhiều thành viên cần cùng biết, chọn channel của nhóm chịu trách nhiệm.
5. **Giới hạn tần suất:** gom nhóm, chống gửi trùng và tránh mention không cần thiết.

Quy tắc này giúp không chọn DM chỉ vì có sẵn user ID, hoặc chọn channel công khai chỉ vì bot dễ gửi vào đó. Phạm vi quyền truy cập phải được xác định trước; việc giữ ngữ cảnh và phân công hành động được quyết định sau.

Một quyết định định tuyến nên tạo ra dữ liệu rõ ràng, ví dụ:

```text
event_id: INC-2026-0042
audience: SUPPORT_TEAM
delivery_mode: THREAD
conversation_id: C0123456789
parent_ts: 1732100000.000100
reason: FOLLOW_UP_TO_EXISTING_INCIDENT
```

Đây là dữ liệu minh họa của ứng dụng. Giá trị `conversation_id` và `parent_ts` phải được lấy từ lần gửi gốc đã xác nhận, không tự tạo từ tên channel hoặc timestamp hiện tại.

Nếu không tìm được đích hợp lệ, chính sách phải trả về lỗi định tuyến có thể quan sát được hoặc đưa sự kiện vào hàng đợi chờ cấu hình. Không âm thầm bỏ thông báo, không gửi sang một đích có phạm vi rộng hơn và không retry vô hạn với cùng một cấu hình sai.

## 8. Mô hình hóa quyết định trong Java/Spring

Có thể tách quyết định chọn đích khỏi phần gọi Slack API. Lớp nghiệp vụ xác định loại người nhận và mối liên hệ với sự kiện trước; bộ định tuyến chuyển quyết định đó thành một target cụ thể; Slack client thực hiện gửi.

Ví dụ dưới đây dùng record và sealed interface của Java 17 để mô hình hóa ba đích:

```java
public enum Audience {
    TEAM,
    RESTRICTED,
    PERSON
}

public record NotificationIntent(
        Audience audience,
        boolean followUp,
        String conversationId,
        String parentTs,
        String recipientUserId) {}

public sealed interface DeliveryTarget
        permits ChannelTarget, ThreadTarget, DirectMessageTarget {}

public record ChannelTarget(String conversationId)
        implements DeliveryTarget {}

public record ThreadTarget(String conversationId, String parentTs)
        implements DeliveryTarget {}

public record DirectMessageTarget(String userId)
        implements DeliveryTarget {}
```

Chính sách chọn target có thể được viết thành một service thuần, dễ kiểm thử:

```java
public class SlackDeliveryPolicy {
    private final String teamChannelId;
    private final String restrictedChannelId;

    public SlackDeliveryPolicy(
            String teamChannelId,
            String restrictedChannelId) {
        this.teamChannelId = required(teamChannelId, "team channel");
        this.restrictedChannelId = required(
                restrictedChannelId, "restricted channel");
    }

    public DeliveryTarget select(NotificationIntent intent) {
        if (intent.audience() == Audience.PERSON) {
            return new DirectMessageTarget(
                    required(intent.recipientUserId(), "recipient user ID"));
        }

        if (intent.followUp()) {
            return new ThreadTarget(
                    required(intent.conversationId(), "conversation ID"),
                    required(intent.parentTs(), "parent timestamp"));
        }

        if (intent.audience() == Audience.RESTRICTED) {
            return new ChannelTarget(restrictedChannelId);
        }

        return new ChannelTarget(teamChannelId);
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value;
    }
}
```

Đây là ví dụ tối giản về chính sách. Trong ứng dụng thực tế, cần kiểm tra thêm rằng conversation ID của thread thuộc đúng workspace và đúng phạm vi audience của sự kiện. `conversationId` và `parentTs` phải được đọc từ bản ghi sự kiện đã gửi thành công. Không cho dữ liệu đầu vào không tin cậy tự chọn một channel tùy ý.

Dispatcher có thể xử lý từng loại target:

- `ChannelTarget`: gọi `chat.postMessage` với conversation ID và không truyền `thread_ts`.
- `ThreadTarget`: gọi `chat.postMessage` với conversation ID và `thread_ts` của tin gốc.
- `DirectMessageTarget`: gọi `conversations.open` với user ID, lấy conversation ID trả về rồi gọi `chat.postMessage`.

Incoming Webhook có thể được dùng cho một target channel cố định. Nếu policy cần chọn channel hoặc DM theo từng sự kiện, dùng Web API và một dispatcher có khả năng định tuyến động. Block Kit quyết định bố cục nội dung của tin nhắn; nó không quyết định ai có quyền xem hoặc thay đổi target.

## 9. Kiểm thử chính sách chọn đích

Hãy kiểm thử quyết định định tuyến độc lập với Slack API. Unit test có thể xác minh đầu vào nghiệp vụ tạo ra đúng loại target, conversation ID và timestamp.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Sự kiện thông thường cần nhóm hỗ trợ theo dõi | `ChannelTarget` với team channel ID |
| Sự kiện bị giới hạn người xem | `ChannelTarget` với private channel ID đã cấu hình |
| Cập nhật sự cố đã có tin gốc | `ThreadTarget` với đúng conversation ID và parent timestamp |
| Tác vụ cần một cá nhân xác nhận | `DirectMessageTarget` với user ID của người được phân công |
| DM không có user ID | Lỗi định tuyến rõ ràng, không gửi sang channel mặc định |
| Thread thiếu conversation ID hoặc parent timestamp | Lỗi định tuyến rõ ràng, không tạo thread giả |
| Sự kiện riêng tư nhưng cấu hình channel riêng tư thiếu | Đưa vào trạng thái lỗi cấu hình hoặc hàng đợi chờ xử lý |

Ở integration test, dùng workspace thử nghiệm với channel công khai, channel riêng tư và tài khoản bot riêng. Xác nhận bot có quyền gửi vào từng đích; kiểm tra DM được mở đúng người dùng; xác nhận tin trả lời xuất hiện trong thread của đúng tin gốc. Không dùng channel sản xuất để thử các trường hợp quyền bị từ chối hoặc gửi trùng.

Ngoài kết quả gửi, kiểm thử cả những điều kiện làm giảm nhiễu:

- Cùng một `event_id` không tạo nhiều thông báo gốc khi xử lý lặp.
- Cập nhật cùng sự cố nối vào một thread thay vì tạo tin gốc mới liên tục.
- DM chỉ được gửi khi điều kiện phân công hoặc escalation được thỏa mãn.
- Lỗi quyền không kích hoạt fallback sang channel có phạm vi rộng hơn.
- Retry tuân thủ rate limit và không gửi lặp vô hạn khi kết quả trước đó chưa xác định.
- Log có mã sự kiện và trạng thái gửi nhưng không chứa token hoặc webhook URL.

## 10. Những lỗi thiết kế thường gặp

**Dùng một channel cho mọi loại sự kiện.** Channel nhanh chóng trở nên ồn ào và thông tin nhạy cảm có thể bị gửi sai phạm vi. Hãy phân loại sự kiện theo audience và trách nhiệm xử lý.

**Tạo một tin mới cho mỗi lần cập nhật.** Lịch sử bị phân tán, khó biết cập nhật nào thuộc sự cố nào. Hãy lưu timestamp tin gốc và gửi tiếp vào thread.

**Gửi DM cho tất cả người trong nhóm.** Cách này tạo nhiều bản sao, khó phối hợp và khó quản lý người nhận khi thành viên thay đổi. Hãy dùng channel cho thông tin chung và DM cho người được giao hành động.

**Dùng DM để chứa quy trình của cả nhóm.** Khi người tham gia thay đổi hoặc cần truy vết lâu dài, group DM có thể không phù hợp. Hãy chọn channel có thành viên được quản lý cho hoạt động nhóm liên tục.

**Tự chuyển đích khi gửi thất bại.** Chuyển một cảnh báo riêng tư sang channel công khai có thể làm lộ thông tin. Lỗi quyền cần được xử lý như lỗi cấu hình hoặc quyền truy cập, không phải lý do để mở rộng audience.

**Để nội dung quyết định đích nhận.** Không nên cho phép văn bản tự do của sự kiện quyết định channel ID hoặc user ID. Bộ định tuyến cần dùng loại sự kiện, dữ liệu phân công và cấu hình đã được kiểm soát.

## 11. Ví dụ áp dụng cho hệ thống thông báo hỗ trợ

Giả sử ứng dụng Java/Spring nhận ba sự kiện:

- `SERVICE_DEGRADED`: dịch vụ suy giảm, nhóm hỗ trợ cần theo dõi. Gửi tin gốc vào channel hỗ trợ.
- `SECURITY_EVENT`: có dấu hiệu bất thường bảo mật. Gửi vào channel riêng tư của nhóm ứng phó sự cố.
- `ACTION_REQUIRED`: một nhân viên cần xác nhận thao tác. Mở DM với user ID của người phụ trách rồi gửi yêu cầu.

Khi `SERVICE_DEGRADED` được phát hiện, hệ thống tạo `event_id`, chọn channel hỗ trợ và lưu conversation ID cùng timestamp của tin gốc sau khi Slack xác nhận gửi thành công. Các thay đổi trạng thái tiếp theo sử dụng cặp ID đó để gửi trong thread. Nếu chưa có người nhận xử lý sau thời hạn quy định, bộ điều phối tạo một tác vụ escalation và gửi DM cho người trực hiện tại. Khi dịch vụ phục hồi, một cập nhật cuối được gửi trong thread và sự kiện được đánh dấu hoàn tất.

Với `SECURITY_EVENT`, audience được xác định là nhóm hạn chế ngay từ đầu. Nếu bot không thể gửi vào channel riêng tư, hệ thống giữ sự kiện ở trạng thái cần xử lý và phát tín hiệu vận hành qua một kênh quản trị đã được phê duyệt. Không sao chép nội dung nhạy cảm sang channel hỗ trợ công khai để báo lỗi gửi.

Với `ACTION_REQUIRED`, user ID được lấy từ dữ liệu phân công. Nếu không có người phụ trách hợp lệ, sự kiện chuyển sang hàng đợi phân công thay vì gửi DM cho một người ngẫu nhiên. Khi người phụ trách thay đổi trước lúc gửi, bộ định tuyến dùng dữ liệu phân công mới nhất và lưu lại người nhận thực tế để truy vết.

Thiết kế này cho phép phần nghiệp vụ mô tả điều cần xảy ra, còn chính sách định tuyến quyết định cách giao thông báo. Nhờ đó, nhóm có thể thay đổi channel, quy tắc escalation hoặc cách gom nhóm sự kiện mà không phải viết lại toàn bộ logic tạo nội dung.

## Kết luận

Chọn channel khi một nhóm cần cùng nhìn thấy và phối hợp; chọn thread khi thông báo tiếp nối một sự kiện đã có; chọn DM khi một người cụ thể cần nhận và thực hiện hành động. Hãy xác định phạm vi được phép xem trước, giữ các cập nhật trong thread của tin gốc, dùng dữ liệu phân công để chọn người nhận và giới hạn tần suất gửi. Khi chính sách định tuyến được tách khỏi Slack client và được kiểm thử theo từng loại target, ứng dụng Java/Spring có thể truyền cảnh báo đúng người nhận, giữ ngữ cảnh xử lý và giảm nhiễu.
