# invalid_payload, no_service, channel_is_archived và lỗi Incoming Webhook

Incoming Webhook của Slack thường trả về HTTP **200** cùng body văn bản **ok** khi message được đăng thành công. Khi có lỗi, response có thể chứa một mã ngắn như **invalid_payload**, **no_service** hoặc **channel_is_archived**. Ứng dụng Java/Spring cần đọc cả HTTP status lẫn body, phân loại lỗi theo nguyên nhân và quyết định sửa payload, thay webhook, đổi channel hay retry.

Điểm quan trọng là các lỗi này không cùng một loại. **invalid_payload** thường xuất phát từ request mà ứng dụng tạo ra; **no_service** cho biết webhook không còn khả dụng; **channel_is_archived** cho biết channel đích không nhận message mới. Retry nguyên request không thể sửa được JSON sai, webhook đã bị thu hồi hoặc channel đã archive.

## 1. Incoming Webhook trả kết quả như thế nào?

Ứng dụng gửi HTTP **POST** tới URL webhook với **Content-Type: application/json** và payload message. Khi thành công, Slack thường trả HTTP **200** và body plain text **ok**. Khi thất bại, Slack trả status phù hợp cùng body plain text là mã lỗi.

Khác với nhiều Web API method trả JSON có trường **ok** và **error**, response Incoming Webhook thường không phải JSON. Không cố parse body **invalid_payload** thành JSON hoặc chỉ kiểm tra HTTP status mà bỏ qua body.

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

ok
~~~

Ví dụ một response lỗi:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: text/plain

invalid_payload
~~~

Với Java Slack SDK, **WebhookResponse** cung cấp status code, status message và body. Phương thức **Slack.send(...)** có thể ném **IOException** khi gặp lỗi kết nối; lỗi do Slack từ chối request thường được biểu diễn trong **WebhookResponse**. Vì vậy, cần phân biệt lỗi truyền tải với response lỗi đã nhận được từ Slack.

## 2. Phân biệt ba lỗi trọng tâm

| Mã lỗi | Ý nghĩa | Hướng xử lý |
|---|---|---|
| **invalid_payload** | Payload không đúng cấu trúc hoặc nội dung không thể được Slack phân tích | Sửa JSON, content type, escaping hoặc Block Kit rồi gửi lại |
| **no_service** | Webhook đã bị tắt, bị xóa hoặc URL/service không còn hợp lệ | Kiểm tra installation và tạo/cấp webhook mới |
| **channel_is_archived** | Channel gắn với webhook đã được archive và không nhận message mới | Unarchive channel nếu được phép hoặc chọn channel đang hoạt động rồi tạo webhook phù hợp |

Slack hiện mô tả các ý nghĩa trên trong tài liệu Incoming Webhooks. Changelog về lỗi webhook công bố **invalid_payload** là HTTP **400** và **channel_is_archived** là HTTP **410 Gone**. Với **no_service**, tài liệu hiện hành mô tả nguyên nhân nhưng không cam kết một status duy nhất trong danh sách lỗi; hãy ghi nhận cả status thực tế và body mà endpoint trả về. [Tài liệu xử lý lỗi Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/) · [Changelog về HTTP status cho webhook](https://docs.slack.dev/changelog/2016-05-17-changes-to-errors-for-incoming-webhooks/).

Không dùng riêng status code để quyết định hành động. Body cho biết loại lỗi cụ thể, còn status giúp phân nhóm request, quyền truy cập và lỗi phía dịch vụ. Nếu status/body không nằm trong nhóm đã biết, giữ nguyên mã đã làm sạch để điều tra và áp dụng chính sách lỗi mặc định an toàn.

## 3. invalid_payload: request không thể được phân tích

**invalid_payload** thường có nghĩa dữ liệu gửi tới webhook không đúng định dạng mà Slack mong đợi. Nguyên nhân có thể là:

- JSON không hợp lệ, thiếu dấu ngoặc hoặc dấu phẩy.
- Chuỗi chứa dấu nháy kép hoặc ký tự xuống dòng chưa được escape.
- Body không khớp với **Content-Type**.
- Ứng dụng gửi form data trong khi endpoint đang chờ JSON.
- Payload được ghép thủ công bằng nối chuỗi và làm hỏng cấu trúc.
- Một phần nội dung được serialize sai hoặc bị encode nhiều lần.

Ví dụ JSON sai:

~~~json
{
  "text": "Thanh toán "txn-204" thất bại"
}
~~~

Các dấu nháy quanh **txn-204** làm chuỗi JSON bị đóng sớm. Payload đúng:

~~~json
{
  "text": "Thanh toán \"txn-204\" thất bại"
}
~~~

Trong Java, tránh tự ghép JSON bằng chuỗi. Dùng object payload của Slack SDK hoặc JSON serializer đã được cấu hình:

~~~java
import com.slack.api.Slack;
import com.slack.api.webhook.Payload;
import com.slack.api.webhook.WebhookResponse;

Slack slack = Slack.getInstance();

Payload payload = Payload.builder()
    .text("Thanh toán txn-204 thất bại")
    .build();

WebhookResponse response = slack.send(webhookUrl, payload);
~~~

Ví dụ dùng **Payload** để SDK serialize nội dung. Nếu xây payload bằng DTO riêng, dùng Jackson **ObjectMapper** để serialize thay vì tự escape từng dấu nháy.

### Kiểm tra payload trước khi gửi

Khi nhận **invalid_payload**, kiểm tra theo thứ tự:

1. Xác nhận request dùng HTTP **POST**.
2. Xác nhận **Content-Type** là **application/json**.
3. Ghi lại payload đã loại bỏ dữ liệu nhạy cảm để tái hiện lỗi.
4. Parse JSON bằng serializer/parser tại ứng dụng trước khi gửi.
5. Kiểm tra trường **text**, **blocks**, **attachments** và các nested object.
6. Kiểm tra ký tự đặc biệt, Unicode, xuống dòng và dữ liệu động.
7. Nếu dùng Block Kit, kiểm tra schema và giới hạn của từng block.

Một JSON parse được vẫn có thể không hợp lệ theo schema Slack. Ví dụ, **blocks** có thể là mảng JSON hợp lệ nhưng một section block lại thiếu trường text bắt buộc. Khi đó, kiểm tra bằng Block Kit Builder hoặc test payload với cấu trúc Slack yêu cầu.

### Không retry nguyên payload

**invalid_payload** là lỗi request. Gửi lại cùng bytes sẽ tiếp tục thất bại và chỉ tạo thêm request vô ích. Đánh dấu lỗi là permanent đối với phiên bản payload hiện tại, lưu mã lỗi, sửa renderer hoặc dữ liệu đầu vào rồi tạo attempt mới.

Không tự động cắt bỏ trường ngẫu nhiên để làm payload “gửi được”. Việc đó có thể khiến message thiếu thông tin quan trọng hoặc thay đổi ý nghĩa nghiệp vụ. Nếu cần fallback, hãy tạo một template dự phòng đã được kiểm thử, ví dụ text ngắn chỉ chứa dịch vụ, mức độ, event ID và liên kết tra cứu.

## 4. no_service: webhook không còn khả dụng

**no_service** cho biết Incoming Webhook đang được sử dụng đã bị vô hiệu hóa, bị xóa hoặc không còn hợp lệ. Có thể gặp trường hợp này khi:

- Người quản trị hoặc người quản lý app xóa webhook khỏi cấu hình workspace.
- App hoặc installation liên quan bị gỡ bỏ hoặc thay đổi.
- URL bị nhập sai, bị cắt mất một phần hoặc dùng nhầm URL cũ.
- Webhook đã bị thu hồi sau khi secret bị lộ.

Webhook URL là một secret có quyền đăng message vào đích được liên kết. Không đưa URL vào log, ticket công khai, source control hoặc message Slack. Slack chủ động tìm và thu hồi webhook URL bị lộ.

### Cách khôi phục

1. Xác định workspace và destination key của job bị lỗi.
2. Kiểm tra webhook còn tồn tại trong cấu hình app của đúng workspace.
3. Xác minh URL được lấy từ secret manager hoặc cấu hình cài đặt đã xác thực, không phải một giá trị cũ trong file cấu hình.
4. Nếu webhook đã bị xóa hoặc thu hồi, tạo webhook mới qua quy trình cài đặt/ủy quyền Slack app.
5. Cập nhật secret tương ứng trong secret manager.
6. Chạy một message thử nghiệm an toàn vào channel sandbox.
7. Chỉ redrive các job lỗi sau khi webhook mới được xác minh.

Không cố “sửa” một URL webhook bằng cách đoán hoặc thay các đoạn trong URL. URL mới phải được Slack cấp. Cũng không nên lặp lại cùng URL cũ với exponential backoff: nếu service đã bị xóa, chờ lâu hơn không làm nó hoạt động trở lại.

### Quản lý webhook theo workspace và channel

Incoming Webhook được tạo cho một app installation và gắn với một channel được chọn trong quá trình cài đặt. Một webhook cụ thể không phải URL dùng chung cho mọi channel. Lưu metadata định tuyến cùng secret reference:

| Metadata | Ví dụ | Lưu ý |
|---|---|---|
| **workspace_id** | T01234567 | Xác định workspace |
| **destination_key** | payment-alerts | Khóa nội bộ đã allowlist |
| **channel_id** | C01234567 | Channel đã chọn khi cấp webhook |
| **webhook_secret_ref** | secret/slack/payment-alerts | Tham chiếu secret, không lưu URL thô |
| **installation_version** | v3 | Hỗ trợ xoay vòng cấu hình |

Khi nhận **no_service**, chỉ đánh dấu destination/installation liên quan cần sửa. Không vô hiệu hóa toàn bộ Slack sender nếu các webhook khác vẫn hoạt động.

## 5. channel_is_archived: channel không nhận message mới

**channel_is_archived** có nghĩa channel mà webhook gắn vào đã được archive. Channel đã archive không nhận thêm message mới, kể cả message từ Incoming Webhook. Đây là trạng thái của đích nhận, không phải lỗi JSON hay lỗi kết nối.

Slack changelog công bố mã này cùng HTTP **410 Gone**. Hãy lưu cả response body và status code để có thể phân biệt với **channel_not_found**, **no_service** hoặc **no_active_hooks**. Tài liệu hiện hành cũng liệt kê **no_active_hooks** khi Incoming Webhook bị vô hiệu hóa. [Nguồn Slack](https://docs.slack.dev/changelog/2016-05-17-changes-to-errors-for-incoming-webhooks/) · [Danh sách lỗi hiện hành](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/).

### Khôi phục channel đích

Có hai hướng:

- **Unarchive channel:** nếu channel vẫn cần dùng và người quản trị có quyền khôi phục, unarchive rồi kiểm tra webhook bằng message thử nghiệm.
- **Chuyển sang channel đang hoạt động:** tạo/cấp webhook cho channel đích mới, cập nhật destination mapping và xác minh người nhận.

Không đổi URL webhook hoặc chỉ thay **channel_id** trong payload để chuyển channel. Incoming Webhook kế thừa channel được chọn trong cấu hình; tài liệu Slack cũng nêu webhook không cho phép ghi đè channel mặc định bằng payload. Nếu cần chọn channel động cho từng message, cân nhắc Web API **chat.postMessage** với token và scope phù hợp.

### Tránh gửi nhầm thông báo sang channel thay thế

Không tự động chuyển mọi message lỗi sang một channel mặc định chung. Một cảnh báo thanh toán, cảnh báo bảo mật hoặc dữ liệu hỗ trợ có thể chỉ được phép tới nhóm nhận đã xác định. Khi destination bị archive:

1. Đánh dấu destination là **BLOCKED** hoặc **NEEDS_RECONFIGURATION**.
2. Giữ job ở trạng thái chờ xử lý hoặc chuyển dead-letter theo chính sách.
3. Gửi tín hiệu vận hành tới một kênh dự phòng đã được phê duyệt riêng.
4. Chỉ chuyển destination sau khi cấu hình mới được chủ sở hữu nghiệp vụ xác nhận.

## 6. Các lỗi Incoming Webhook liên quan cần nhận biết

Ngoài ba mã chính, Slack còn mô tả các response khác:

| Body | Ý nghĩa | Hành động thường phù hợp |
|---|---|---|
| **no_text** | Payload thiếu trường **text** | Thêm text hợp lệ; nếu dùng blocks, vẫn cung cấp text fallback |
| **invalid_token** | Token/secret không hợp lệ, hết hạn hoặc thiếu | Kiểm tra credential và cấp lại theo quy trình |
| **no_active_hooks** | Incoming Webhook đã bị vô hiệu hóa | Kiểm tra cấu hình app và tạo/cấp webhook mới nếu cần |
| **no_service_id** | service_id thiếu hoặc không hợp lệ | Kiểm tra cấu hình/URL được cấp |
| **no_team** | Workspace thiếu hoặc không hợp lệ | Xác minh installation và workspace |
| **channel_not_found** | Channel không tồn tại hoặc không hợp lệ | Kiểm tra channel và cấu hình đích |
| **user_not_found** | User được tham chiếu không tồn tại | Kiểm tra user ID và nội dung mention |
| **action_prohibited** | Quản trị viên hạn chế việc đăng qua webhook | Dừng retry và trao đổi với admin |
| **posting_to_general_channel_denied** | Webhook không được phép đăng vào **#general** theo chính sách workspace | Chọn đích hợp lệ hoặc xin quyền từ admin |
| **team_disabled** | Workspace không còn hoạt động | Dừng gửi cho workspace đó và xử lý installation |
| **too_many_attachments** | Vượt giới hạn attachment của webhook | Giảm số attachment hoặc chia nội dung theo thiết kế |
| **rollup_error** | Lỗi máy chủ bất thường | Retry có giới hạn và theo dõi tình trạng Slack |

Các mô tả này dựa trên tài liệu Slack; status code cụ thể có thể phụ thuộc loại lỗi và trạng thái webhook. Không suy đoán status từ body nếu Slack chưa công bố mapping rõ ràng.

## 7. Phân loại lỗi thành permanent, retryable và cần cấu hình

Ứng dụng nên chuyển mã lỗi thành nhóm hành động nội bộ thay vì để mọi nơi xử lý chuỗi tự do.

| Nhóm | Ví dụ | Chính sách |
|---|---|---|
| Permanent payload | **invalid_payload**, **no_text**, **too_many_attachments** | Không retry nguyên payload; sửa nội dung hoặc template |
| Destination/configuration | **no_service**, **no_active_hooks**, **no_service_id**, **no_team**, **channel_is_archived**, **channel_not_found** | Đánh dấu destination cần sửa; chờ cấu hình được cập nhật |
| Permission/policy | **action_prohibited**, **posting_to_general_channel_denied** | Dừng retry tự động; cần admin hoặc chủ sở hữu workspace |
| Credential | **invalid_token** | Xoay vòng hoặc cấp lại secret theo quy trình |
| Transient service | HTTP 5xx, **rollup_error**, lỗi mạng, timeout | Retry có giới hạn với backoff và jitter |
| Rate limit | HTTP 429 nếu endpoint trả về | Tôn trọng **Retry-After** trước khi thử lại |

Không coi tất cả HTTP 4xx là cùng một hành động. Ví dụ **invalid_payload** cần sửa JSON, **no_service** cần webhook mới, còn **channel_is_archived** cần xử lý channel. Mã lỗi giúp chọn hành động chính xác hơn.

Với lỗi timeout, kết quả có thể chưa xác định: Slack có thể đã nhận message nhưng client không nhận response. Không tự động retry vô hạn. Lưu attempt ID và trạng thái **UNKNOWN**; nếu hệ thống cần tránh duplicate, thực hiện đối soát theo event ID và channel trước khi redrive.

## 8. Đọc WebhookResponse trong Java Slack SDK

Java Slack SDK trả về **WebhookResponse** với HTTP code, message và body. Ví dụ:

~~~java
import com.slack.api.Slack;
import com.slack.api.webhook.Payload;
import com.slack.api.webhook.WebhookResponse;

import java.io.IOException;

public class SlackWebhookSender {
    private final Slack slack = Slack.getInstance();

    public void send(String webhookUrl, String text) throws IOException {
        Payload payload = Payload.builder()
            .text(text)
            .build();

        WebhookResponse response = slack.send(webhookUrl, payload);
        int status = response.getCode();
        String body = response.getBody();

        if (status == 200 && "ok".equalsIgnoreCase(body)) {
            return;
        }

        throw classify(status, body);
    }

    private RuntimeException classify(int status, String body) {
        String error = body == null ? "" : body.trim();
        return switch (error) {
            case "invalid_payload", "no_text", "too_many_attachments" ->
                new SlackPermanentPayloadException(status, error);
            case "no_service", "no_active_hooks", "no_service_id",
                 "no_team", "channel_is_archived", "channel_not_found" ->
                new SlackDestinationException(status, error);
            case "action_prohibited", "posting_to_general_channel_denied" ->
                new SlackPolicyException(status, error);
            case "invalid_token" ->
                new SlackCredentialException(status, error);
            case "rollup_error" ->
                new SlackTransientException(status, error);
            default -> new SlackWebhookException(status, error);
        };
    }
}
~~~

Các exception trong ví dụ là kiểu nội bộ của ứng dụng. Tùy phiên bản SDK, kiểm tra tên getter của **WebhookResponse** bằng IDE hoặc Javadoc đã pin; tài liệu Java Slack SDK minh họa response có **code**, **message** và **body**. Phương thức **send** có thể ném **IOException** khi có sự cố kết nối, nên lớp gọi cũng cần bắt và phân loại lỗi truyền tải.

Đừng gộp mọi response khác **200** thành **IOException**. Một response **invalid_payload** chứng minh Slack đã trả lời và từ chối request; nó cần quy trình sửa payload, không phải quy trình xử lý mất kết nối.

## 9. Gửi bằng Spring RestClient và đọc body lỗi

Nếu ứng dụng dùng Spring Framework 6.1+ với **RestClient** trực tiếp, cần giữ quyền đọc response body của cả status thành công và thất bại. **exchange** cho phép kiểm tra status cùng body mà không để cơ chế mặc định ném exception trước khi ứng dụng phân loại:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public class SpringSlackWebhookClient {
    private final RestClient client;

    public SpringSlackWebhookClient(RestClient.Builder builder) {
        this.client = builder.build();
    }

    public void send(String webhookUrl, String jsonPayload) {
        client.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .body(jsonPayload)
            .exchange((request, response) -> {
                int status = response.getStatusCode().value();
                String body = new String(
                    response.getBody().readAllBytes(),
                    java.nio.charset.StandardCharsets.UTF_8
                ).trim();

                if (status == 200 && "ok".equalsIgnoreCase(body)) {
                    return null;
                }

                throw SlackWebhookErrors.toException(status, body);
            });
    }
}
~~~

**SlackWebhookErrors.toException** là hàm phân loại nội bộ tương tự ví dụ trước. Trong production, nên dùng **ObjectMapper** để serialize DTO thành JSON thay vì nhận JSON tùy ý từ caller. Không ghi **webhookUrl** vào log hoặc exception message; URL chứa secret.

## 10. Retry có giới hạn và không làm lộ secret

Chính sách retry nên dựa trên nhóm lỗi:

- **invalid_payload:** dừng ngay; sửa payload trước khi tạo attempt mới.
- **no_service** hoặc **no_active_hooks:** dừng cho destination đó; cấp webhook mới rồi redrive.
- **channel_is_archived:** dừng cho destination; unarchive hoặc xác nhận channel thay thế.
- **action_prohibited:** dừng và chuyển cho quản trị viên.
- HTTP **429:** chờ theo **Retry-After** nếu response cung cấp.
- HTTP **5xx**, **rollup_error**, timeout hoặc lỗi kết nối: retry có giới hạn bằng exponential backoff và jitter.

Ví dụ lịch retry cho lỗi tạm thời có thể là 5 giây, 15 giây, 45 giây, 2 phút rồi tối đa 10 phút. Đây chỉ là cấu hình minh họa; điều chỉnh theo SLO, lượng cảnh báo và chính sách của workspace. Không retry **invalid_payload** với cùng body, cũng không retry URL đã bị xóa như thể đó là lỗi mạng.

Khi một destination bị lỗi cấu hình, có thể tạm dừng các job cùng destination thay vì để mọi job lặp lại cùng một lỗi. Các destination khác vẫn có thể tiếp tục gửi nếu dùng webhook/credential riêng.

### Bảo vệ webhook URL

- Lưu URL trong secret manager hoặc cơ chế quản lý secret của nền tảng.
- Không commit URL vào Git, Docker image, application log hoặc CI output.
- Không đưa URL vào exception, trace span, metric label hoặc báo cáo lỗi.
- Không gửi URL tới frontend hoặc client bên ngoài.
- Hạn chế quyền đọc secret theo service account và môi trường.
- Xoay vòng URL ngay khi nghi ngờ bị lộ; cập nhật cấu hình và thu hồi webhook cũ.

Slack cảnh báo rằng webhook URL chứa secret và có thể bị Slack chủ động thu hồi nếu bị lộ. [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/).

## 11. Ghi log và trạng thái giao hàng

Log lỗi phải đủ để điều tra nhưng không làm lộ URL hoặc nội dung nhạy cảm:

| Trường log | Ví dụ |
|---|---|
| **event_id** | payment-failed-204 |
| **workspace_id** | T01234567 |
| **destination_key** | payment-alerts |
| **attempt** | 2 |
| **http_status** | 400 |
| **webhook_error** | invalid_payload |
| **failure_category** | PERMANENT_PAYLOAD |
| **next_action** | FIX_PAYLOAD |

Không ghi webhook URL, token, request body đầy đủ hoặc dữ liệu khách hàng. Nếu cần tái hiện payload, dùng fixture đã làm sạch và lưu ở môi trường phát triển có kiểm soát.

Một trạng thái job có thể gồm:

- **PENDING:** chờ gửi.
- **SENDING:** worker đang thực hiện request.
- **SENT:** Slack trả HTTP **200** và body **ok**.
- **RETRY_WAIT:** lỗi tạm thời, chờ đến thời điểm thử lại.
- **NEEDS_CONFIGURATION:** webhook, channel hoặc quyền cần được sửa.
- **PERMANENT_FAILURE:** payload không hợp lệ hoặc lỗi không thể khắc phục bằng retry.
- **UNKNOWN:** timeout khiến kết quả giao hàng chưa xác định.

Không đánh dấu **SENT** chỉ vì request đã được đưa vào executor hoặc vì không có exception. Với Incoming Webhook, tiêu chí thành công là response xác nhận **200** cùng **ok**.

## 12. Quy trình xử lý sự cố theo mã lỗi

Khi một job gửi thất bại, worker có thể làm theo quy trình:

1. Đọc HTTP status và body plain text.
2. Chuẩn hóa body bằng cách trim khoảng trắng; không parse như JSON.
3. Phân loại mã lỗi.
4. Lưu mã lỗi, destination key, event ID và attempt.
5. Áp dụng hành động: sửa payload, sửa webhook, sửa channel, yêu cầu admin hoặc retry.
6. Chỉ redrive sau khi nguyên nhân đã được xử lý.
7. Kiểm tra response lần gửi lại và cập nhật trạng thái.

Ví dụ:

| Response | Chẩn đoán | Bước tiếp theo |
|---|---|---|
| **400 invalid_payload** | JSON/Block Kit sai | Sửa serializer hoặc template và test fixture |
| **no_service** | Webhook không còn hợp lệ | Cấp URL mới và cập nhật secret |
| **410 channel_is_archived** | Channel đã archive | Unarchive hoặc chọn channel mới được phê duyệt |
| **403 action_prohibited** | Workspace chặn hành động | Nhờ admin kiểm tra chính sách |
| **200 ok** | Slack xác nhận nhận message | Đánh dấu **SENT** |

Nếu Slack trả một mã chưa biết, không xóa response. Ghi status và body đã làm sạch, phân loại tạm thời là lỗi chưa xác định và tránh retry dồn dập. Có thể thêm mapping sau khi đối chiếu tài liệu Slack.

## 13. Kiểm thử lỗi webhook mà không dùng secret production

Kiểm thử classifier bằng response giả lập, không cần cố tình làm hỏng webhook production. Dùng mock HTTP server hoặc mock **WebhookResponse**:

1. **200** + **ok** được phân loại là thành công.
2. **400** + **invalid_payload** thành permanent payload error.
3. **no_service** yêu cầu cấu hình webhook mới và không retry liên tục.
4. **channel_is_archived** chặn destination hiện tại.
5. **no_text** được nhận diện riêng với **invalid_payload**.
6. **action_prohibited** được chuyển sang xử lý chính sách.
7. HTTP **429** tôn trọng **Retry-After** khi có.
8. HTTP **5xx** được retry có giới hạn.
9. **IOException** được phân loại là lỗi truyền tải.
10. Body có khoảng trắng đầu/cuối vẫn được normalize trước khi phân loại.
11. Body rỗng hoặc mã lỗi chưa biết không làm worker đánh dấu **SENT**.
12. Log không chứa webhook URL hoặc payload nhạy cảm.

Với kiểm thử tích hợp, dùng webhook riêng trong workspace sandbox và channel thử nghiệm. Không lưu URL sandbox vào source control; dùng secret test của pipeline và thu hồi sau khi không còn cần.

## 14. Checklist xử lý invalid_payload, no_service và channel_is_archived

- [ ] Đọc cả HTTP status và body plain text.
- [ ] Xác nhận thành công bằng HTTP **200** và body **ok**.
- [ ] **invalid_payload** được xử lý bằng sửa payload; không retry nguyên request.
- [ ] JSON được serialize bằng thư viện, không nối chuỗi thủ công.
- [ ] Block Kit được kiểm tra cấu trúc và giới hạn trước khi gửi.
- [ ] **no_service** làm destination chuyển sang trạng thái cần cấp webhook mới.
- [ ] Webhook URL được lưu trong secret manager và không xuất hiện trong log.
- [ ] **channel_is_archived** làm dừng gửi tới channel đã archive.
- [ ] Channel thay thế phải được phê duyệt và có webhook phù hợp.
- [ ] Lỗi quyền được chuyển cho admin, không retry vô hạn.
- [ ] HTTP **429**, **5xx** và lỗi mạng có retry/backoff phù hợp.
- [ ] Timeout được ghi nhận là kết quả chưa xác định khi cần đối soát.
- [ ] Có test classifier cho mã lỗi đã biết và mã chưa biết.

Incoming Webhook có response đơn giản nhưng đủ thông tin để ứng dụng chọn hành động phù hợp. Hãy đọc status cùng body, sửa payload khi gặp **invalid_payload**, cấp lại webhook khi gặp **no_service**, xử lý đích nhận khi gặp **channel_is_archived**, và chỉ retry những lỗi thực sự có khả năng tự phục hồi.

## Tài liệu Slack

- [Sending messages using incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Changes to errors for incoming webhooks](https://docs.slack.dev/changelog/2016-05-17-changes-to-errors-for-incoming-webhooks/)
- [Incoming webhooks trong Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/guides/incoming-webhooks/)
