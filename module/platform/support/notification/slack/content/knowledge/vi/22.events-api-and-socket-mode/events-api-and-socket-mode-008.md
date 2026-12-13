# Reconnect, vòng đời kết nối và xử lý nhiều instance

Events API cho phép Slack chủ động gửi sự kiện tới ứng dụng. Khi dùng HTTP, mỗi sự kiện đi tới Request URL như một request riêng. Khi dùng Socket Mode, ứng dụng giữ một kết nối WebSocket hai chiều tới Slack và nhận event envelope trên kết nối đó. Hai cách nhận sự kiện có vòng đời và cách mở rộng khác nhau, vì vậy một ứng dụng Java/Spring cần quản lý rõ kết nối, acknowledgement, reconnect và trạng thái dùng chung giữa các instance.

Với Socket Mode, WebSocket URL được cấp động bằng phương thức **apps.connections.open** và phải được làm mới định kỳ. Slack có thể chủ động gửi thông báo disconnect hoặc đóng kết nối. Một ứng dụng chỉ chạy tốt khi khởi động lần đầu nhưng không xử lý được refresh, rolling deployment hoặc nhiều instance sẽ sớm bỏ lỡ event.

## 1. Chọn HTTP Events API hay Socket Mode

Hai chế độ nhận event có chung payload nghiệp vụ nhưng khác cách vận hành:

| Tiêu chí | Events API qua HTTP | Socket Mode |
|---|---|---|
| Kết nối | Request ngắn, stateless | WebSocket dài hạn, stateful |
| Điểm nhận | Public Request URL có HTTPS | WebSocket do ứng dụng chủ động mở |
| Xác thực request | Kiểm tra Slack request signature bằng signing secret | Kết nối WSS được thiết lập bằng app-level token |
| Xác nhận nhận event | Trả HTTP 2xx | Gửi response chứa **envelope_id** |
| Deadline | Slack cần response trong 3 giây | Acknowledge envelope trong 3 giây |
| Retry | Slack retry HTTP delivery theo lịch được công bố | Slack dùng acknowledgement để xác định event có được nhận hay không |
| Mở rộng nhiều instance | Dễ đặt sau load balancer | Phải quản lý số WebSocket connection và phân phối stateful connection |
| Phù hợp | Dịch vụ production có endpoint HTTPS công khai | Local development, môi trường sau firewall hoặc nơi không thể nhận HTTP inbound |

Slack khuyến nghị cân nhắc HTTP cho ứng dụng production nếu có thể vận hành Request URL công khai ổn định. Socket Mode hữu ích khi không thể mở inbound endpoint, khi phát triển cục bộ hoặc khi cần kết nối hai chiều qua firewall. Không nên chọn Socket Mode chỉ vì WebSocket nghe có vẻ nhanh hơn; cần tính đến reconnect, giới hạn connection và vận hành nhiều instance.

Khi bật Socket Mode trong cấu hình app, Slack gửi event và interactive payload qua WebSocket thay cho Request URL. Nếu chuyển chế độ khi ứng dụng chưa có connection hoạt động, có thể có khoảng thời gian không nhận được event. Hãy lên lịch chuyển đổi, xác nhận connection đã nhận **hello**, sau đó mới coi đường nhận mới đã sẵn sàng.

## 2. Token và quyền cần cho Socket Mode

Socket Mode cần một app-level token bắt đầu bằng **xapp-** với scope **connections:write**. Token này được dùng để gọi **apps.connections.open** và lấy URL WebSocket. Khi app được cài vào workspace, bot token bắt đầu bằng **xoxb-** vẫn được dùng cho các Web API như **chat.postMessage**.

Không nhầm hai token:

- **App-level token (xapp-)**: mở và quản lý Socket Mode connection.
- **Bot token (xoxb-)**: thực hiện các hành động Web API theo bot scopes đã được cấp.
- **Signing secret**: xác minh HTTP request từ Slack khi dùng Events API qua public endpoint; không thay thế app-level token.

Giữ app-level token và bot token trong secret manager hoặc biến môi trường được bảo vệ. Không log token, URL WebSocket có ticket, envelope payload nhạy cảm hoặc response chứa credential. Chỉ cấp **connections:write** cho app-level token cần mở Socket Mode.

## 3. Vòng đời của một Socket Mode connection

Socket Mode URL không phải Request URL cố định để lưu vào cấu hình. Ứng dụng gọi **apps.connections.open** bằng app-level token, nhận URL **wss://...**, rồi dùng URL đó mở WebSocket.

Một vòng đời cơ bản:

1. Spring khởi động thành phần Socket Mode.
2. SDK gọi **apps.connections.open** để lấy WebSocket URL mới.
3. Client mở kết nối tới URL được cấp.
4. Slack gửi message **hello** khi connection được thiết lập.
5. Ứng dụng nhận event envelope và acknowledgement từng envelope.
6. Slack có thể gửi **disconnect** để cảnh báo hoặc yêu cầu refresh.
7. Client lấy URL mới và kết nối lại.
8. Khi Spring dừng, ứng dụng ngừng nhận việc mới và đóng connection có kiểm soát.

Không tái sử dụng URL cũ sau khi connection đã đóng. URL được cấp tại runtime và refresh thường xuyên; luôn yêu cầu URL mới bằng app-level token khi cần kết nối lại.

Ví dụ **hello** từ Slack:

~~~json
{
  "type": "hello",
  "connection_info": {
    "app_id": "A123456"
  },
  "num_connections": 1,
  "debug_info": {
    "approximate_connection_time": 3600
  }
}
~~~

**approximate_connection_time** là thời lượng ước tính connection có thể tồn tại, tính bằng giây. Có thể dùng thông tin này để dự kiến thời điểm refresh, nhưng vẫn phải xử lý disconnect thực tế vì thời gian đóng có thể khác dự kiến.

## 4. Nhận biết hello, warning và refresh_requested

Slack có thể gửi message **disconnect** với trường **reason**. Các tín hiệu cần quan tâm:

| Reason | Ý nghĩa vận hành | Hành động |
|---|---|---|
| **warning** | Slack cảnh báo connection sắp bị đóng; tài liệu mô tả cảnh báo có thể xuất hiện khoảng 10 giây trước disconnect | Chuẩn bị connection mới và giảm công việc phụ thuộc connection cũ |
| **refresh_requested** | Slack yêu cầu làm mới connection | Lấy URL mới, kết nối lại và chuyển nhận event sang connection mới |
| **link_disabled** | Socket Mode đã bị tắt trong app settings | Dừng reconnect lặp; kiểm tra cấu hình app hoặc chuyển về HTTP mode theo kế hoạch |

Không đợi tới khi TCP/WebSocket đóng hẳn mới chuẩn bị reconnect. Khi nhận **warning** hoặc **refresh_requested**, bắt đầu quy trình thay thế connection. Nếu dùng nhiều connection, có thể mở connection mới trước rồi đóng connection cũ sau khi connection mới đã xác nhận **hello**, miễn là tổng số connection không vượt giới hạn Slack.

Ví dụ **disconnect**:

~~~json
{
  "type": "disconnect",
  "reason": "refresh_requested",
  "debug_info": {
    "host": "wss-111.slack.com"
  }
}
~~~

**disconnect** là thông điệp điều khiển vòng đời. Không đưa nó vào queue nghiệp vụ như một event của người dùng. Hãy chuyển nó tới connection manager để quản lý refresh.

## 5. Mở connection mới và reconnect có backoff

Khi connection bị mất do lỗi mạng, DNS, proxy hoặc Slack server recycle, client cần lấy URL mới. Dùng backoff có jitter để tránh nhiều instance đồng loạt gọi **apps.connections.open** sau một lần gián đoạn diện rộng.

Một lịch retry minh họa:

| Lần thử | Khoảng chờ cơ sở |
|---:|---:|
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| Tiếp theo | Tăng dần, giới hạn ở 1 phút |

Thêm jitter ngẫu nhiên để mỗi instance không thử cùng thời điểm. Khi nhận HTTP 429 từ **apps.connections.open**, tuân thủ **Retry-After**. Khi connection ổn định trong một khoảng thời gian, reset bộ đếm backoff.

Phân biệt lỗi tạm thời và lỗi cấu hình:

- Lỗi mạng, timeout hoặc HTTP 5xx: reconnect có backoff.
- HTTP 429: chờ theo **Retry-After**.
- App token bị thu hồi hoặc thiếu scope: dừng retry dồn dập, báo quản trị viên sửa credential/quyền.
- Socket Mode bị tắt: không tiếp tục gọi open vô hạn; kiểm tra cấu hình app.

Không dùng vòng lặp reconnect không giới hạn với delay cố định. Cách đó có thể tạo reconnect storm, tăng tải Slack API và làm log ngập lỗi.

Với primitive **SocketModeClient** của Java Slack SDK, phương thức **connectToNewEndpoint()** yêu cầu một WebSocket URL mới và kết nối tới endpoint đó. Connection manager nên tuần tự hóa thao tác này để hai callback disconnect không đồng thời tạo hai lần reconnect cho cùng một connection.

## 6. State machine cho connection manager

Một connection manager nên có trạng thái rõ ràng thay vì chỉ lưu một boolean **connected**:

~~~mermaid
stateDiagram-v2
    [*] --> STOPPED
    STOPPED --> CONNECTING: Spring start
    CONNECTING --> CONNECTED: WebSocket open + hello
    CONNECTING --> RECONNECT_WAIT: open/connect failed
    CONNECTED --> REFRESHING: warning / refresh_requested
    REFRESHING --> CONNECTED: new connection hello
    CONNECTED --> RECONNECT_WAIT: unexpected close
    RECONNECT_WAIT --> CONNECTING: backoff elapsed
    CONNECTED --> STOPPING: Spring shutdown
    REFRESHING --> STOPPING: Spring shutdown
    RECONNECT_WAIT --> STOPPING: Spring shutdown
    STOPPING --> STOPPED: socket closed
~~~

Ý nghĩa:

- **STOPPED**: chưa mở connection hoặc đã đóng hoàn toàn.
- **CONNECTING**: đang gọi **apps.connections.open** hoặc thiết lập WebSocket.
- **CONNECTED**: đã nhận **hello** và có thể nhận envelope.
- **REFRESHING**: đang tạo connection thay thế.
- **RECONNECT_WAIT**: đang chờ backoff trước khi thử lại.
- **STOPPING**: ngừng nhận việc mới, xử lý phần đang dở và đóng socket.

Chỉ đánh dấu connection healthy sau khi nhận **hello**, không chỉ sau khi constructor hoặc **connect()** trả về. Nếu có nhiều connection, theo dõi trạng thái riêng từng connection và trạng thái tổng của app.

## 7. Acknowledge envelope trong ba giây

Mỗi payload Socket Mode có **envelope_id**. Ứng dụng phải gửi response có **envelope_id** tương ứng để xác nhận đã nhận. Slack yêu cầu acknowledgement trong 3 giây. Nếu xử lý nghiệp vụ hoặc gọi Web API trước khi ack, handler có thể vượt deadline và làm Slack gửi lại event.

Luồng xử lý nên là:

1. Nhận envelope.
2. Kiểm tra tối thiểu loại envelope và metadata cần thiết.
3. Ghi event vào durable inbox/queue, có idempotency key.
4. Gửi acknowledgement ngay sau khi ghi bền vững thành công.
5. Worker riêng xử lý nghiệp vụ sau acknowledgement.

Ack chỉ có nghĩa ứng dụng đã nhận trách nhiệm xử lý envelope. Nó không có nghĩa thao tác nghiệp vụ đã hoàn tất hoặc message phản hồi đã được đăng lên Slack.

Ví dụ response ack tối thiểu:

~~~json
{
  "envelope_id": "dbdd0ef3-1543-4f94-bfb4-133d0e6c1545"
}
~~~

Một số envelope có **accepts_response_payload: true**; trong trường hợp đó, ứng dụng có thể gửi thêm payload phản hồi phù hợp với loại tương tác. Nếu trường này là false, chỉ gửi acknowledgement. Không gửi payload response tùy ý cho mọi loại envelope.

## 8. Lưu durable inbox trước khi ack

Nếu ứng dụng ack ngay khi nhận WebSocket frame rồi process trong bộ nhớ, một lần restart ngay sau ack có thể làm mất event. Hãy lưu event vào database hoặc broker bền vững trước khi ack.

Một bản ghi inbox tham khảo:

| Trường | Vai trò |
|---|---|
| **id** | ID nội bộ |
| **event_id** | ID sự kiện của Events API nếu payload có cung cấp |
| **envelope_id** | ID envelope dùng để ack và chẩn đoán |
| **workspace_id** | Workspace/installation liên quan |
| **payload_type** | events_api, interactive, slash_commands... |
| **payload** | Nội dung đã được giới hạn và lưu an toàn |
| **received_at** | Thời điểm nhận |
| **status** | RECEIVED, PROCESSING, PROCESSED, FAILED |

Đối với Events API event có **event_id**, đặt unique constraint hoặc idempotency key theo event ID và installation phù hợp. Với interactive payload hoặc slash command không có cùng định danh event, tạo khóa chống trùng từ các ID ổn định của loại payload, hoặc lưu envelope và áp dụng quy tắc nghiệp vụ phù hợp. Không giả định **envelope_id** là khóa idempotency nghiệp vụ cho mọi lần retry.

Nếu durable store tạm thời không ghi được, không ack envelope như thể đã nhận an toàn. Ghi lỗi, để Slack có cơ hội retry và phục hồi database. Vì deadline chỉ 3 giây, thao tác inbox phải ngắn, có timeout và không chạy thêm truy vấn nghiệp vụ nặng.

## 9. Ví dụ dùng SocketModeClient của Java Slack SDK

Java Slack SDK cung cấp **SocketModeClient** ở module **slack-api-client**. Đoạn dưới minh họa listener cho Events API envelope; **inboxRepository** là thành phần do ứng dụng triển khai:

~~~java
import com.slack.api.Slack;
import com.slack.api.socket_mode.SocketModeClient;
import com.slack.api.socket_mode.request.EventsApiEnvelope;
import com.slack.api.socket_mode.response.AckResponse;
import com.slack.api.socket_mode.response.SocketModeResponse;

String appToken = System.getenv("SLACK_APP_TOKEN");

SocketModeClient client = Slack.getInstance().socketMode(appToken);

client.addWebSocketErrorListener(error -> {
    // Ghi nhận loại lỗi và cập nhật trạng thái connection.
    // Không log appToken hoặc URL WebSocket.
});

client.addEventsApiEnvelopeListener((EventsApiEnvelope envelope) -> {
    try {
        inboxRepository.persistIfAbsent(envelope);

        SocketModeResponse ack = AckResponse.builder()
            .envelopeId(envelope.getEnvelopeId())
            .build();

        client.sendSocketModeResponse(ack);
    } catch (Exception storageError) {
        // Không ack khi durable inbox chưa lưu được.
        // Ghi nhận lỗi đã làm sạch và để delivery được thử lại.
    }
});

client.connect();
// Giữ client sống trong lifecycle của ứng dụng.
// Đóng client khi Spring shutdown; không đóng ngay sau connect().
~~~

Các phương thức **addEventsApiEnvelopeListener**, **sendSocketModeResponse**, **connect** và **connectToNewEndpoint** thuộc API được Java Slack SDK hướng dẫn. Tên package hoặc cách đóng client có thể khác giữa phiên bản/module; kiểm tra dependency đang pin. Nếu dùng Bolt, **SocketModeApp** là adapter thuận tiện hơn và có **startAsync()** để không chặn thread khởi động Spring.

Không để listener làm công việc dài như truy vấn nhiều hệ thống, render báo cáo lớn hoặc gửi hàng loạt message trước khi ack. Hãy lưu envelope nhanh rồi đẩy phần còn lại sang worker.

## 10. Dùng Bolt for Java với Spring

Nếu ứng dụng đã dùng Bolt, có thể tạo **App**, đăng ký event handler rồi chạy **SocketModeApp**. Token app-level và bot token vẫn là hai giá trị riêng:

~~~java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;

String botToken = System.getenv("SLACK_BOT_TOKEN");
String appToken = System.getenv("SLACK_APP_TOKEN");

AppConfig appConfig = AppConfig.builder()
    .singleTeamBotToken(botToken)
    .build();

App app = new App(appConfig);

app.event(AppMentionEvent.class, (req, ctx) -> {
    // Ghi event vào durable inbox trước khi acknowledge.
    inboxRepository.persistMention(req);
    return ctx.ack();
});

SocketModeApp socketModeApp = new SocketModeApp(appToken, app);
socketModeApp.startAsync();
~~~

Đây là ví dụ cấu trúc; phần repository và dependency injection cần được tích hợp theo ứng dụng. **start()** của **SocketModeApp** chặn thread gọi nó; dùng **startAsync()** khi khởi động từ Spring lifecycle để không chiếm thread điều phối application context.

Nếu dùng **bolt-socket-mode**, bổ sung WebSocket backend mà module yêu cầu, ví dụ Tyrus. Với Jakarta EE có thể chọn **bolt-jakarta-socket-mode** và backend tương thích. Giữ các module Java Slack SDK cùng phiên bản đã pin để tránh xung đột dependency.

## 11. Quản lý SocketModeApp theo vòng đời Spring

Không khởi động WebSocket connection từ controller hoặc mỗi lần nhận HTTP request. Connection là tài nguyên dài hạn của ứng dụng; chỉ nên có một lifecycle owner cho mỗi connection.

Một cách tổ chức trong Spring:

- Khởi tạo **App** và đăng ký listeners bằng bean.
- Khởi tạo **SocketModeApp** hoặc **SocketModeClient** bằng bean riêng.
- Dùng **SmartLifecycle** hoặc lifecycle bean để gọi **startAsync()** khi application context sẵn sàng.
- Khi shutdown, ngừng nhận việc mới, đợi phần xử lý đang dở trong giới hạn cho phép rồi đóng connection.
- Chỉ báo readiness khi connection đã mở và nhận **hello**.

Pseudocode cho wrapper lifecycle:

~~~java
public final class SlackSocketLifecycle implements SmartLifecycle {
    private final SocketModeApp socketModeApp;
    private final SlackConnectionManager connectionManager;
    private volatile boolean running;

    public SlackSocketLifecycle(
            SocketModeApp socketModeApp,
            SlackConnectionManager connectionManager) {
        this.socketModeApp = socketModeApp;
        this.connectionManager = connectionManager;
    }

    @Override
    public void start() {
        socketModeApp.startAsync();
        running = true;
    }

    @Override
    public void stop(Runnable callback) {
        try {
            // Manager đóng connection bằng API của SDK đã pin.
            connectionManager.close();
        } finally {
            running = false;
            callback.run();
        }
    }

    @Override
    public boolean isRunning() {
        return running;
    }
}
~~~

Đây là khung minh họa lifecycle. **SlackConnectionManager** là thành phần của ứng dụng, chịu trách nhiệm drain listener và gọi API disconnect/close có trong phiên bản SDK đã pin. **running = true** chỉ cho biết lifecycle đã khởi động, không thay thế trạng thái health của WebSocket. Nên cập nhật connection health từ callback/listener sau khi nhận **hello**.

Không để Spring tạo nhiều bean **SocketModeApp** giống nhau do component scan và cấu hình thủ công cùng lúc. Một app instance có thể vô tình mở nhiều connection và vượt quota khi mỗi pod đều khởi tạo lặp.

## 12. Refresh connection không làm gián đoạn nhận event

Slack cho phép tối đa 10 WebSocket connection đang mở cho một app. Khi cần refresh định kỳ hoặc rolling deployment, có thể dùng connection bổ sung để duy trì khả năng nhận event:

1. Đọc thời gian ước tính từ **hello**.
2. Trước khi connection cũ tới hạn, xin URL mới.
3. Mở connection thay thế.
4. Chờ **hello** từ connection mới.
5. Xác nhận connection mới healthy.
6. Đóng connection cũ và giải phóng slot.

Nếu không còn slot connection, cần chọn cách thay thế có kiểm soát: đóng connection cũ rồi mở mới hoặc giảm số connection đang dùng ở một instance khác trước khi mở. Không vượt giới hạn 10 chỉ để cố giữ cả connection cũ lẫn mới.

Slack có thể gửi payload tới bất kỳ connection đang mở nào và không cam kết một pattern phân phối cố định. Vì vậy, sau khi mở connection mới, không giả định instance mới chỉ nhận event mới hoặc event của một workspace cụ thể.

## 13. Xử lý nhiều instance: giới hạn 10 connection mỗi app

Socket Mode cho phép tối đa 10 WebSocket connection mở đồng thời cho một Slack app. Khi có nhiều connection, mỗi payload có thể đến bất kỳ connection nào. Slack không đảm bảo event của một workspace, channel hoặc người dùng luôn tới cùng một instance.

Điều đó có nghĩa:

- Không dựa vào session memory của một pod để xử lý event tiếp theo.
- Không giả định sticky session sẽ giữ cùng một event stream.
- Không khởi tạo một connection cho mỗi thread hoặc mỗi tenant.
- Không tăng số replica Socket Mode vô hạn; connection count có giới hạn ở cấp app.
- Phải dùng shared durable inbox, installation store và idempotency để các instance phối hợp.

Ví dụ, nếu triển khai 6 pod và mỗi pod mở 2 connection, ứng dụng đã dùng hết quota 10 connection. Nếu một pod restart và mở connection thay thế trước khi connection cũ đóng, có thể tạm thời vượt quota hoặc thất bại khi cấp connection mới.

## 14. Ba mô hình triển khai nhiều instance

### Active-active với connection pool giới hạn

Một số instance giữ các connection Socket Mode và nhận payload phân phối từ Slack. Mỗi instance ghi envelope vào shared durable inbox; worker pool xử lý từ inbox chung.

Phù hợp khi cần throughput và khả năng chịu lỗi tốt hơn. Cần quản lý tổng số connection trên toàn app, không chỉ số connection mỗi pod.

### Active-standby với leader lease

Một instance được bầu làm leader và sở hữu connection. Instance standby không mở connection nhưng sẵn sàng tiếp quản khi leader mất lease.

Mô hình này giảm số connection và dễ quản lý hơn, nhưng failover có thể tạo một khoảng gián đoạn trong lúc standby lấy URL mới. Lease cần có fencing/version để leader cũ không tiếp tục ghi trạng thái sau khi quyền sở hữu đã chuyển.

### Socket ingress riêng và worker scale độc lập

Chạy một nhóm nhỏ ingress process chỉ làm nhiệm vụ giữ WebSocket, ack và ghi durable inbox. Các worker downstream được scale độc lập để xử lý business event và gọi Slack Web API.

Mô hình này thường dễ kiểm soát hơn khi tải xử lý nghiệp vụ tăng mạnh: tăng số worker không làm tăng số Socket Mode connection.

| Mô hình | Ưu điểm | Đổi lại |
|---|---|---|
| Active-active | Tăng throughput, có connection dự phòng | Cần quản lý connection quota và shared state |
| Active-standby | Ít connection, mô hình sở hữu đơn giản | Failover có thể có khoảng trống nhận event |
| Ingress + worker | Tách nhận event khỏi xử lý nghiệp vụ, scale độc lập | Cần durable inbox và vận hành thêm thành phần |

## 15. Shared state cho ứng dụng Bolt phân tán

Nếu ứng dụng hỗ trợ OAuth và nhiều workspace installation, mọi instance xử lý event cần tra được installation tương ứng. Java Slack SDK hỗ trợ **InstallationStore**; khi tách OAuth web app và Socket Mode process, hai thành phần cần dùng cùng một store để lưu và tra installation data.

Các trạng thái nên được chia sẻ qua database hoặc broker:

- Installation theo workspace/team và enterprise context.
- Bot token đã mã hóa hoặc secret reference.
- Durable inbox và idempotency record.
- Trạng thái xử lý event.
- Connection ownership/lease nếu dùng leader election.
- Mapping tenant tới cấu hình và audience policy.

Không lưu bot token trong local file của từng pod rồi giả định mọi instance có cùng trạng thái. Dùng shared **InstallationStore** hoặc secret manager theo thiết kế OAuth của ứng dụng. Kiểm tra team/workspace trong envelope trước khi chọn installation; không dùng token của workspace khác.

## 16. Idempotency khi Slack retry hoặc nhiều connection nhận event

Slack có thể gửi lại event khi acknowledgement không đến đúng hạn. Ứng dụng cũng có thể xử lý lặp sau khi worker restart hoặc broker redeliver. Do đó, handler cần idempotent.

Với Events API event, dùng **event_id** làm khóa chống trùng trong phạm vi installation/app phù hợp. Ghi unique constraint trong durable inbox. Nếu event đã tồn tại, bỏ qua phần enqueue trùng nhưng vẫn ack envelope mới sau khi xác định event đã được lưu an toàn.

Với interactive payload, dùng các định danh phù hợp như action timestamp, view ID, callback/action ID và user ID tùy loại interaction. Không dùng duy nhất thời gian nhận request vì cùng payload retry có thể đến ở thời điểm khác.

Không coi **envelope_id** là event ID nghiệp vụ. Envelope ID dùng để gửi acknowledgement cho một delivery cụ thể; event ID dùng để nhận diện sự kiện trong Events API.

## 17. HTTP Events API cũng cần acknowledgement nhanh

Khi dùng public HTTP Request URL, Slack cần nhận HTTP 2xx trong 3 giây. Nếu không, Slack coi lần delivery thất bại và retry tối đa ba lần theo lịch được công bố:

1. Lần retry đầu gần như ngay lập tức.
2. Lần retry thứ hai sau khoảng một phút.
3. Lần retry cuối sau khoảng năm phút.

Slack gửi các header:

- **x-slack-retry-num**: số thứ tự retry (**1**, **2** hoặc **3**).
- **x-slack-retry-reason**: nguyên nhân như timeout, connection failure hoặc HTTP error.

Nếu ứng dụng chủ động không muốn nhận lại một event cụ thể, có thể trả non-2xx kèm header **x-slack-no-retry: 1**. Chỉ dùng khi đã quyết định bỏ event theo chính sách; không dùng để che lỗi hạ tầng.

HTTP handler cũng nên theo mô hình durable inbox: xác minh request signature, lưu event bền vững, trả 2xx nhanh, rồi xử lý bất đồng bộ. Không thực hiện công việc dài trước khi response. Nếu tỷ lệ delivery thất bại quá cao trong thời gian dài, Slack có thể tạm vô hiệu hóa event subscriptions; theo dõi response success rate và khôi phục qua app settings sau khi sửa lỗi.

## 18. Xác thực inbound: HTTP khác Socket Mode

Với HTTP Events API, endpoint công khai phải xác minh Slack request signature bằng signing secret, timestamp và raw request body trước khi tin payload. Kiểm tra timestamp để chống replay và so sánh HMAC theo cách constant-time.

Với Socket Mode, ứng dụng nhận dữ liệu qua WebSocket đã được mở bằng app-level token. Không áp dụng quy trình xác minh HTTP signature lên raw WebSocket envelope như thể nó là HTTP request. Tuy vậy, vẫn cần kiểm tra:

- App ID và workspace/team có nằm trong installation đã biết không.
- User có quyền thực hiện hành động nghiệp vụ không.
- Channel hoặc resource được tham chiếu có thuộc workspace hợp lệ không.
- Payload type có được handler dự kiến hỗ trợ không.
- Các trường dữ liệu đầu vào có hợp lệ và an toàn không.

Socket Mode không có nghĩa mọi thao tác trong payload đều được tin cậy về mặt nghiệp vụ. Nó chỉ thay đổi cơ chế xác thực đường truyền.

## 19. Graceful shutdown và rolling deployment

Khi Spring nhận tín hiệu shutdown:

1. Đánh dấu instance không nhận thêm công việc mới.
2. Ngừng claim thêm event từ durable inbox nếu instance đang đóng.
3. Cho listener hoàn tất thao tác persist/ack đang chạy trong deadline.
4. Đợi worker đang xử lý hoàn tất hoặc để lease hết hạn theo cơ chế phục hồi.
5. Đóng WebSocket connection.
6. Release leader lease hoặc connection ownership nếu có.
7. Hoàn tất shutdown trước khi platform kill process.

Không ack event chỉ vì nó đã vào một executor queue trong bộ nhớ. Nếu process bị kill trước khi xử lý, event có thể mất. Không giữ WebSocket mở vô thời hạn sau khi pod đã vào trạng thái terminating.

Với rolling deployment, có thể mở connection ở pod mới trước khi đóng pod cũ nếu còn slot. Chờ pod mới nhận **hello**, kiểm tra readiness rồi mới drain pod cũ. Nếu quota không cho phép overlap, thực hiện chuyển giao theo lease và chấp nhận khoảng gián đoạn có kiểm soát.

## 20. Readiness, liveness và health check

Tách trạng thái process khỏi trạng thái Slack connection:

- **Liveness:** JVM và Spring process còn sống, event loop không deadlock.
- **Readiness:** ứng dụng có đủ connection healthy hoặc HTTP endpoint sẵn sàng để nhận event.
- **Dependency health:** Slack API có phản hồi khi cần mở connection hoặc gọi Web API.

Không nên restart pod liên tục chỉ vì Slack đang có sự cố ngắn hạn. Với lỗi tạm thời, có thể để process sống, readiness chuyển false hoặc degraded, connection manager tiếp tục reconnect theo backoff. Nếu mọi pod đều bị liveness probe kill khi Slack mất kết nối, hệ thống có thể tạo restart storm đúng lúc Slack đang lỗi.

Đối với active-active, readiness có thể dựa trên số connection healthy tối thiểu và trạng thái durable inbox. Đối với active-standby, standby không có WebSocket vẫn có thể healthy nếu nó sẵn sàng nhận lease; cần biểu diễn trạng thái này riêng để load balancer không loại nhầm.

## 21. Quan sát connection và delivery

Theo dõi các metric sau:

| Metric | Ý nghĩa |
|---|---|
| **slack_socket_connections_active** | Số WebSocket connection đang mở |
| **slack_socket_connection_age_seconds** | Tuổi của connection hiện tại |
| **slack_socket_reconnect_total** | Tổng số lần reconnect |
| **slack_socket_disconnect_total** | Số disconnect theo reason |
| **slack_socket_hello_total** | Số lần connection xác nhận đã mở |
| **slack_socket_ack_latency_seconds** | Thời gian từ nhận envelope tới ack |
| **slack_socket_ack_timeout_total** | Số envelope không ack đúng deadline |
| **slack_event_inbox_pending** | Số event đang chờ worker |
| **slack_event_duplicate_total** | Số event đã nhận trước đó |
| **slack_event_processing_duration** | Thời gian xử lý nghiệp vụ sau ack |

Log có cấu trúc nên có **connection_id**, **instance_id**, **envelope_id**, **event_id** nếu có, workspace ID, payload type, disconnect reason và attempt. Không log app token, bot token, WebSocket URL, signing secret hoặc payload chứa dữ liệu riêng tư.

Đặt cảnh báo khi connection count tiến sát giới hạn 10, connection không nhận **hello**, reconnect tăng liên tục, ack latency tiến gần 3 giây hoặc inbox backlog tăng. Những chỉ số này cho biết sự cố nằm ở kết nối, acknowledgement hay worker xử lý.

## 22. Kiểm thử reconnect và nhiều instance

Kiểm thử vòng đời không nên chỉ dừng ở việc mở connection thành công một lần. Dùng workspace sandbox và app thử nghiệm để kiểm tra:

1. App khởi động và nhận **hello**.
2. **approximate_connection_time** được ghi nhận để theo dõi refresh.
3. **warning** kích hoạt quy trình chuẩn bị connection thay thế.
4. **refresh_requested** làm client lấy URL mới và kết nối lại.
5. Connection bị ngắt do mạng được reconnect với backoff và jitter.
6. HTTP 429 từ **apps.connections.open** tôn trọng **Retry-After**.
7. **link_disabled** không tạo vòng reconnect vô hạn.
8. Envelope được persist rồi ack trong giới hạn 3 giây.
9. Durable store lỗi thì handler không ack giả.
10. Event retry được nhận nhưng chỉ enqueue một lần theo idempotency key.
11. Hai connection cùng hoạt động có thể nhận payload ở instance khác nhau.
12. Rolling deployment không vượt giới hạn 10 connection.
13. Worker restart không làm mất event đã ack.
14. Shared **InstallationStore** tra đúng bot token theo workspace.
15. Shutdown đóng socket và giải phóng lease.

Slack cung cấp cách thử reconnect trong môi trường phát triển: thêm **&debug_reconnects=true** vào WebSocket URL để rút ngắn thời gian connection xuống khoảng 360 giây. Chỉ dùng tùy chọn này trong app sandbox; không đưa vào URL production. Cách này giúp kiểm tra refresh mà không cần đợi connection chạy nhiều giờ.

Với HTTP Events API, kiểm thử endpoint phản hồi chậm hơn 3 giây, trả 5xx, mất kết nối và nhận header retry. Xác nhận handler dùng **event_id** để chống enqueue trùng.

## 23. Khi nào nên chuyển từ Socket Mode sang HTTP?

Socket Mode phù hợp khi ứng dụng không thể nhận HTTP inbound hoặc khi đang phát triển cục bộ. Khi đưa vào production với nhiều replica, cần đánh giá chi phí quản lý WebSocket connection và giới hạn 10 connection/app.

Nên cân nhắc HTTP Events API khi:

- Có public HTTPS endpoint ổn định.
- Cần mở rộng ingress bằng load balancer và nhiều replica.
- Không muốn quản lý connection stateful và refresh định kỳ.
- Cần tích hợp observability, WAF hoặc API gateway ở lớp HTTP.

Nên giữ Socket Mode khi:

- Ứng dụng chạy trong mạng riêng không thể mở inbound endpoint.
- Môi trường triển khai cho phép outbound WebSocket nhưng không cho inbound HTTP.
- Số connection cần thiết nằm trong giới hạn và có connection manager đáng tin cậy.

Việc chuyển đổi cần kiểm tra app settings, event subscriptions, Request URL và trạng thái connection. Chỉ một chế độ nhận event được dùng tại một thời điểm theo cấu hình app. Lên kế hoạch chuyển đổi để không tạo khoảng trống giữa lúc tắt một chế độ và mở chế độ còn lại.

## 24. Checklist vận hành reconnect và nhiều instance

- [ ] App-level token có scope **connections:write** và được lưu an toàn.
- [ ] Bot token được dùng riêng cho Web API.
- [ ] Mỗi connection lấy URL mới từ **apps.connections.open**.
- [ ] Client nhận **hello** trước khi được đánh dấu healthy.
- [ ] **warning**, **refresh_requested** và **link_disabled** có hành động riêng.
- [ ] Reconnect dùng backoff, jitter và tôn trọng **Retry-After**.
- [ ] Mỗi envelope được persist bền vững trước khi ack.
- [ ] Ack được gửi trong vòng 3 giây bằng đúng **envelope_id**.
- [ ] Event ID được dùng để chống enqueue trùng khi có.
- [ ] Không dựa vào sticky session hoặc memory riêng của pod.
- [ ] Tổng số Socket Mode connection không vượt 10 cho một app.
- [ ] Shared **InstallationStore** được dùng khi tách OAuth và Socket Mode process.
- [ ] Worker downstream được scale độc lập với ingress connections.
- [ ] Shutdown/rolling deployment có drain và lease phù hợp.
- [ ] Readiness phản ánh connection health; liveness không restart storm khi Slack tạm lỗi.
- [ ] Metric connection, ack, retry, inbox backlog và duplicate được theo dõi.
- [ ] Reconnect và retry đã được kiểm thử trong workspace sandbox.

Reconnect và xử lý nhiều instance là một phần của thiết kế nhận event, không phải thao tác chữa cháy sau khi WebSocket rớt. Hãy để connection manager quản lý URL và vòng đời socket, ghi envelope vào durable inbox trước khi ack, dùng shared state và idempotency giữa các instance, đồng thời giữ tổng connection trong giới hạn Slack. Nhờ đó, ứng dụng Java/Spring có thể phục hồi sau refresh, restart hoặc scale mà không phụ thuộc vào một tiến trình duy nhất.

## Tài liệu tham khảo

- [Slack: Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack: The Events API](https://docs.slack.dev/apis/events-api/)
- [Slack: Comparing HTTP and Socket Mode](https://docs.slack.dev/apis/events-api/comparing-http-socket-mode/)
- [Java Slack SDK: Socket Mode](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/)
- [Java Slack SDK reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
