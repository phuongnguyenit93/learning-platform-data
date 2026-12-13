# Thread reply bằng thread_ts và điều kiện biết timestamp của tin cha

Incoming Webhooks có thể gửi một message mới vào thread Slack nếu payload chứa trường **thread_ts** hợp lệ. Giá trị này phải là timestamp của message gốc trong thread, thường được gọi là timestamp của tin cha. Webhook URL đã gắn với một channel, vì vậy message cha cũng phải nằm trong chính channel đó.

Điểm cần chuẩn bị trước khi gửi là biết chính xác timestamp của tin cha. Incoming Webhook không trả về timestamp của message vừa tạo trong response thành công thông thường. Nếu ứng dụng tự tạo message gốc bằng webhook, nó cần một cách khác để lấy và lưu timestamp trước khi gửi reply. Nếu không có timestamp đáng tin cậy, không thể xác định đúng thread chỉ bằng user ID, tên channel hoặc nội dung message.

## 1. thread_ts là gì?

Mỗi message Slack có timestamp riêng, thường được biểu diễn dưới dạng chuỗi gồm phần giây và phần thập phân, ví dụ **1712345678.000100**. Timestamp này thường được gọi là **ts**.

- Message gốc trong channel có **ts** của chính nó.
- Message reply trong thread có **ts** riêng và trường **thread_ts** trỏ về message gốc.
- Khi gửi thêm một reply vào cùng thread, dùng timestamp của message gốc làm **thread_ts**.

Ví dụ, message gốc có **ts = 1712345678.000100**. Reply thứ nhất có thể có một **ts** khác, nhưng reply tiếp theo vẫn dùng **thread_ts = 1712345678.000100**. Không dùng timestamp của reply trước làm thread_ts nếu mục tiêu là tiếp tục cùng thread gốc.

~~~mermaid
flowchart TB
    R["Message gốc<br/>ts = 1712345678.000100"]
    R --> A["Reply 1<br/>thread_ts = ts của gốc"]
    R --> B["Reply 2<br/>thread_ts = ts của gốc"]
    R --> C["Reply 3<br/>thread_ts = ts của gốc"]
~~~

Slack thread là một nhóm reply gắn với message gốc. Không nên xem reply mới nhất là cha của reply tiếp theo. Hãy giữ timestamp gốc làm định danh thread trong toàn bộ vòng đời của sự kiện.

## 2. Payload Incoming Webhook để gửi reply

Với Incoming Webhook, đặt **thread_ts** ngay trong JSON body cùng với nội dung message:

~~~json
{
  "text": "Đã nhận sự cố và đang kiểm tra nguyên nhân.",
  "thread_ts": "1712345678.000100"
}
~~~

Gửi payload tới webhook URL đã được cấu hình cho channel chứa message gốc:

~~~bash
curl -X POST \
  -H 'Content-Type: application/json' \
  --data '{
    "text": "Đã nhận sự cố và đang kiểm tra nguyên nhân.",
    "thread_ts": "1712345678.000100"
  }' \
  "$SLACK_WEBHOOK_URL"
~~~

Trong payload, **thread_ts** là chuỗi timestamp chính xác. Không chuyển timestamp sang số thực, làm tròn hoặc tự định dạng lại vì phần thập phân có ý nghĩa định danh message. Không đặt thread_ts trong query string của webhook; gửi nó trong JSON body.

Nếu bỏ trường **thread_ts**, webhook tạo message mới ở cấp channel thay vì reply vào thread. Nếu timestamp không tồn tại, không thuộc channel webhook hoặc không được Slack chấp nhận, request có thể thất bại. Hãy kiểm tra response và xác minh channel cùng timestamp trước khi retry.

## 3. Điều kiện để reply đúng thread

Trước khi gọi webhook, ứng dụng cần đáp ứng tất cả điều kiện sau:

1. Có đúng webhook URL của môi trường và channel dự kiến.
2. Biết timestamp của message gốc, không phải timestamp của reply bất kỳ.
3. Message gốc nằm trong channel đã gắn với webhook URL.
4. Timestamp được lưu và truyền dưới dạng chuỗi nguyên vẹn.
5. Người nhận và loại nội dung reply đã được kiểm tra theo chính sách thông báo.

Incoming Webhook không cho phép chọn channel tùy ý trong payload. Nếu message gốc nằm ở channel khác, dùng webhook gắn với channel đó hoặc chọn Slack Web API với channel ID tương ứng. Không thể dùng webhook của channel A để reply vào thread trong channel B.

Ngoài ra, timestamp phải thuộc message mà ứng dụng có thể truy cập trong workspace đó. Không ghép timestamp từ workspace này với webhook của workspace khác. Khi hệ thống phục vụ nhiều workspace, lưu cả workspace/team ID, channel ID và thread timestamp trong cùng bản ghi tham chiếu.

## 4. Lấy timestamp của message gốc từ đâu?

### Cách 1: Tạo message gốc bằng Slack Web API

Đây là cách đơn giản và đáng tin cậy khi ứng dụng cần chủ động tạo thread. Gọi **chat.postMessage** để gửi message gốc. Response thành công chứa **ts** của message vừa tạo. Lưu giá trị này cùng mã sự kiện nghiệp vụ và channel ID.

Khi cần gửi reply, có thể dùng Incoming Webhook gắn với cùng channel và truyền timestamp đã lưu vào **thread_ts**. Hoặc tiếp tục dùng **chat.postMessage** với channel ID và thread_ts.

~~~java
ChatPostMessageResponse root = methods.chatPostMessage(request ->
    request.channel(channelId)
        .text("Sự cố thanh toán đã được ghi nhận.")
);

if (!root.isOk() || root.getTs() == null) {
    throw new SlackDeliveryException("Unable to create Slack thread root");
}

String rootTs = root.getTs();
// Persist rootTs together with eventId, workspaceId and channelId.
~~~

Không ghi timestamp vào log như một định danh nhạy cảm nếu chính sách yêu cầu hạn chế dữ liệu hội thoại. Thông thường, lưu nó trong bản ghi trạng thái thông báo cùng quyền truy cập phù hợp là đủ.

### Cách 2: Nhận timestamp từ message event

Nếu message gốc do người dùng hoặc một tích hợp khác tạo, Slack Events API có thể cung cấp event message với **channel**, **ts** và đôi khi **thread_ts**. Ứng dụng cần đăng ký event phù hợp, có quyền truy cập channel và xác minh request/event theo hướng dẫn Slack.

Nếu event là message gốc, dùng trường **ts** làm timestamp gốc. Nếu event là một reply trong thread, dùng **thread_ts** của event để tham chiếu về message gốc. Không giả định mọi message do chính app gửi bằng webhook đều sẽ được phản hồi lại qua event; hãy xác nhận hành vi event của tích hợp và chuẩn bị phương án tra cứu khác.

### Cách 3: Tra cứu lịch sử channel

Nếu biết channel ID và có quyền đọc lịch sử tương ứng, ứng dụng có thể dùng **conversations.history** để tìm message gốc và lấy trường **ts**. Cần lọc bằng tiêu chí đủ tin cậy như event ID trong metadata, dấu tham chiếu duy nhất hoặc một khoảng thời gian đã biết. Không chọn message chỉ vì nội dung text giống nhau, vì có thể có nhiều message trùng nội dung.

Đọc lịch sử channel cần scope và quyền phù hợp. Với public channel, scope thường liên quan đến **channels:history**; với private channel, thường liên quan đến **groups:history**. Token cũng phải có quyền truy cập channel. Chỉ yêu cầu scope đọc lịch sử khi ứng dụng thực sự cần tính năng tra cứu.

### Lưu timestamp ngay khi có

Đừng chờ đến lúc cần reply mới tìm cách đoán timestamp. Khi nhận được timestamp từ API response hoặc event đã xác thực, lưu nó cùng định danh sự kiện:

| Trường lưu | Ý nghĩa |
|---|---|
| **workspaceId** | Workspace chứa message |
| **channelId** | Channel chứa message gốc |
| **eventId** | Mã sự kiện nghiệp vụ ổn định |
| **rootTs** | Timestamp của message gốc, dùng làm thread_ts |
| **createdAt** | Thời điểm ứng dụng ghi nhận tham chiếu |
| **status** | Trạng thái gửi hoặc cập nhật thông báo |

Lưu **rootTs** dưới dạng chuỗi. Nếu hệ thống nhận event reply, chuẩn hóa tham chiếu về timestamp gốc trước khi lưu: dùng **thread_ts** khi trường đó tồn tại; nếu không, dùng **ts** của message gốc.

## 5. Không lấy được timestamp từ response Incoming Webhook

Khi gửi Incoming Webhook thành công, Slack thường trả HTTP 200 với nội dung **ok**. Response này không cung cấp trường **ts** như response của **chat.postMessage**. Vì vậy, chỉ lưu kết quả HTTP 200 không đủ để biết timestamp của message gốc.

Nếu ứng dụng cần mở thread và reply về sau, có ba hướng thiết kế:

- Dùng **chat.postMessage** để tạo message gốc và lưu **ts** từ response.
- Dùng Incoming Webhook để tạo message gốc, sau đó tra cứu timestamp qua lịch sử channel với quyền đọc phù hợp và một khóa đối chiếu ổn định.
- Nhận timestamp từ một event hoặc hệ thống khác đã biết chính xác message gốc, rồi lưu tham chiếu trước khi gửi reply.

Không dùng timestamp của thời điểm ứng dụng gửi request làm **thread_ts**. Thời gian hệ thống và timestamp do Slack cấp không phải cùng một định danh. Cũng không suy ra timestamp từ thứ tự message hoặc nội dung message.

## 6. Tích hợp reply bằng Spring RestClient

Nếu webhook URL được cấu hình trong Spring, có thể gửi reply bằng một payload có cả **text** và **thread_ts**. Ví dụ:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class SlackWebhookThreadSender {
    private final RestClient client;
    private final URI webhookUrl;

    public SlackWebhookThreadSender(
            RestClient.Builder builder,
            SlackProperties properties) {
        this.client = builder.build();
        this.webhookUrl = properties.webhookUrl();
    }

    public void reply(String rootTs, String text) {
        if (rootTs == null || rootTs.isBlank()) {
            throw new IllegalArgumentException("Root message timestamp is required");
        }
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Message text must not be blank");
        }

        client.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of(
                "text", text,
                "thread_ts", rootTs
            ))
            .retrieve()
            .toBodilessEntity();
    }
}
~~~

Ví dụ giả định **SlackProperties** đã được bind từ cấu hình an toàn và **webhookUrl** trỏ tới channel chứa message gốc. **RestClient** sẽ báo lỗi với response HTTP không thành công theo cấu hình mặc định. Trong production, nên chuẩn hóa lỗi, ghi nhận status và response đã làm sạch; không ghi webhook URL hoặc payload nhạy cảm.

Trước khi gọi hàm **reply**, lớp định tuyến phải xác minh bản ghi thread thuộc đúng workspace và channel của webhook đang sử dụng. Không để caller truyền một **rootTs** tùy ý từ request bên ngoài.

## 7. Block Kit trong thread reply

Incoming Webhook có thể gửi Block Kit payload vào thread bằng cách kết hợp **blocks** với **thread_ts**. Ví dụ:

~~~json
{
  "text": "Cập nhật xử lý sự cố",
  "thread_ts": "1712345678.000100",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Trạng thái:* Đã xác định nguyên nhân\n*Tiếp theo:* Đang triển khai bản sửa."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Event: incident-482 · Environment: staging"
        }
      ]
    }
  ]
}
~~~

Giữ **text** làm nội dung dự phòng để thông báo vẫn có ngữ cảnh khi client không hiển thị đầy đủ blocks. Dùng **plain_text** cho dữ liệu không tin cậy; chỉ dùng **mrkdwn** khi đã xử lý nội dung đầu vào. Không đưa token, dữ liệu cá nhân hoặc chi tiết nội bộ nhạy cảm vào thread chỉ vì thread có ít người chú ý hơn channel.

## 8. Thiết kế vòng đời thread cho sự kiện nghiệp vụ

Một sự cố có thể tạo nhiều cập nhật: phát hiện, phân công, xác định nguyên nhân, khắc phục và đóng sự cố. Thay vì tạo một message cấp channel cho mỗi cập nhật, tạo một message gốc và gửi các thay đổi sau vào cùng thread.

Luồng đề xuất:

1. Nhận sự kiện mới và tạo **eventId** ổn định.
2. Chọn channel đã được allowlist cho loại sự kiện.
3. Tạo message gốc và nhận **ts**, hoặc lấy timestamp đã được xác minh từ nguồn khác.
4. Lưu cặp **channelId + rootTs** với event ID.
5. Mỗi lần có cập nhật, tải tham chiếu thread từ kho dữ liệu và xác minh workspace/channel.
6. Gửi reply với **thread_ts = rootTs**.
7. Khi sự cố đóng, gửi cập nhật cuối cùng và đánh dấu thread không còn nhận cập nhật tự động.

Không tạo message gốc mới cho mỗi retry của cùng một sự kiện. Nếu request tạo message gốc bị timeout, Slack có thể đã nhận message dù ứng dụng không nhận response. Cần đối soát trước khi tạo root mới để tránh hai thread cho một sự cố.

Nếu nhiều worker có thể cập nhật cùng sự kiện, dùng cơ chế khóa hoặc cập nhật có kiểm soát để không tạo nhiều root đồng thời. Lưu trạng thái gửi và mã tương quan để xử lý tình huống worker bị dừng giữa lúc gửi và lúc ghi nhận kết quả.

## 9. Lỗi thường gặp khi gửi thread reply

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Reply xuất hiện thành message mới ở channel | Payload thiếu **thread_ts** hoặc field bị serialize sai | Kiểm tra JSON body và kiểu dữ liệu của timestamp |
| Slack từ chối thread reply | Timestamp không tồn tại, sai channel hoặc sai workspace | Đối chiếu **rootTs**, channel ID và webhook URL |
| Reply nằm trong thread khác | Dùng timestamp của reply trước thay cho timestamp gốc | Chuẩn hóa về **thread_ts** của message cha |
| Webhook thành công nhưng ứng dụng không biết root timestamp | Incoming Webhook không trả **ts** trong response thành công thông thường | Lấy timestamp qua Web API, event hoặc nguồn đã xác thực |
| Reply gửi nhầm môi trường | Secret webhook hoặc tham chiếu thread bị dùng chéo | Tách cấu hình và dữ liệu tham chiếu theo workspace/môi trường |
| Gửi lặp reply | Timeout sau khi Slack đã nhận message hoặc retry không có trạng thái | Dùng event ID, lưu trạng thái và đối soát trước khi retry |

Khi gặp lỗi, kiểm tra response HTTP và nội dung phản hồi của Slack. Không retry vô hạn với timestamp sai hoặc thread không tồn tại. Nếu tham chiếu không thể xác minh, chuyển sự kiện sang trạng thái cần xử lý thay vì gửi thành message cấp channel ngoài ý muốn.

## 10. Rate limit và retry

Gửi reply vẫn chịu rate limit của Slack. Khi nhận HTTP 429, đọc **Retry-After** và chờ ít nhất khoảng thời gian Slack yêu cầu. Với lỗi kết nối hoặc HTTP 5xx, dùng exponential backoff có jitter và số lần thử tối đa.

Lưu trạng thái cho từng cập nhật:

- **pending**: đã tạo yêu cầu reply nhưng chưa gửi.
- **sent**: Slack xác nhận gửi thành công.
- **retrying**: lỗi tạm thời và còn lượt thử.
- **failed**: lỗi không thể tự khắc phục hoặc đã hết lượt.

Timeout sau khi gửi là trường hợp không chắc chắn: Slack có thể đã tạo reply nhưng client không nhận được response. Không thể coi retry như thao tác chắc chắn an toàn. Gắn mã cập nhật duy nhất vào nội dung hoặc metadata phù hợp để hỗ trợ đối soát, kiểm tra trạng thái thread trước khi gửi lại nếu cần và tránh tạo nội dung trùng.

## 11. Kiểm thử thread reply

Kiểm thử với mock HTTP client trước, rồi dùng channel thử nghiệm để xác nhận hành vi thực tế:

1. Payload có **thread_ts** chính xác và Slack đặt reply vào đúng thread.
2. Payload không có **thread_ts** tạo message mới ở cấp channel.
3. Timestamp được giữ dưới dạng chuỗi, không bị đổi độ chính xác.
4. Timestamp của reply trước không bị dùng nhầm làm timestamp gốc.
5. Webhook gắn với channel khác không được dùng cho thread hiện tại.
6. Không có root timestamp thì ứng dụng từ chối gửi reply và ghi nhận nguyên nhân.
7. HTTP 429 được xử lý theo **Retry-After**.
8. HTTP 4xx do timestamp hoặc quyền sai không bị retry vô hạn.
9. Timeout sau khi gửi được ghi nhận là trạng thái chưa xác định để đối soát.
10. Log không chứa webhook URL hoặc nội dung nhạy cảm.

Trong workspace thử nghiệm, tạo một message gốc, lấy timestamp từ response Web API hoặc nguồn đã xác thực, sau đó gửi reply bằng webhook và xác nhận nó xuất hiện dưới message cha. Kiểm tra thêm reply thứ hai vẫn dùng timestamp gốc, không dùng timestamp của reply thứ nhất.

## 12. Checklist trước khi gửi thread reply

- [ ] Đã có timestamp chính xác của message gốc.
- [ ] Timestamp được lưu và truyền dưới dạng chuỗi nguyên vẹn.
- [ ] Đã xác minh message gốc thuộc đúng workspace và channel.
- [ ] Webhook URL được gắn với chính channel chứa message gốc.
- [ ] Payload chứa **thread_ts** trong JSON body.
- [ ] Reply tiếp theo vẫn tham chiếu timestamp của message gốc.
- [ ] Ứng dụng có phương án lấy timestamp khi root được tạo bằng webhook.
- [ ] Có trạng thái gửi, chống trùng và retry có giới hạn.
- [ ] Đã kiểm thử reply và lỗi trong channel sandbox.
- [ ] Không ghi webhook URL hoặc dữ liệu nhạy cảm vào log.

Thread reply chỉ hoạt động đúng khi ứng dụng có tham chiếu message gốc đáng tin cậy. Hãy lấy timestamp từ response Web API, event đã xác thực hoặc truy vấn lịch sử có quyền phù hợp, lưu nó cùng workspace và channel, rồi mới gửi **thread_ts** qua Incoming Webhook.
