# Webhook bị thu hồi, channel bị lưu trữ và lỗi payload

Incoming Webhook là một endpoint bí mật mà ứng dụng Java/Spring dùng để gửi thông báo vào một channel Slack đã chọn. Endpoint được liên kết với Slack app và channel trong quá trình cấu hình. Khi webhook bị thu hồi, channel đích bị lưu trữ hoặc payload không hợp lệ, request có thể thất bại dù ứng dụng vẫn khởi động bình thường.

Để xử lý ổn định, cần phân biệt ba nhóm nguyên nhân:

- **Credential hoặc webhook không còn hiệu lực**: URL bị thu hồi, bị vô hiệu hóa hoặc cấu hình sai.
- **Đích nhận không còn dùng được**: channel bị lưu trữ, xóa hoặc không còn phù hợp với cấu hình webhook.
- **Request không hợp lệ hoặc bị giới hạn**: JSON sai, cấu trúc Block Kit không hợp lệ, chính sách workspace từ chối hoặc Slack rate limit.

Không nên xử lý tất cả lỗi bằng cách gửi lại cùng một request. Lỗi cấu hình và payload cần được sửa trước khi gửi tiếp; lỗi tạm thời mới phù hợp với retry có kiểm soát.

## 1. Vòng đời của Incoming Webhook

Một Incoming Webhook thường được tạo từ Slack API Dashboard trong phần Incoming Webhooks. Sau khi bật tính năng, người có quyền cài app chọn **Add New Webhook to Workspace**, chọn channel và chấp thuận quyền. Slack cấp một URL riêng cho webhook đó.

Webhook URL có thể được xem như một credential dạng bearer: bất kỳ tiến trình hoặc người nào nắm được URL đều có thể gửi thông báo qua endpoint đó theo quyền được cấp. Vì vậy, cần quản lý URL như một secret:

- Lưu trong secret manager hoặc biến môi trường của dịch vụ.
- Không commit URL vào Git, file cấu hình công khai hoặc tài liệu hướng dẫn.
- Không ghi URL đầy đủ vào log, exception, trace hoặc hệ thống giám sát.
- Hạn chế người và service có quyền đọc secret.
- Khi nghi ngờ URL bị lộ, thu hồi webhook cũ và tạo URL mới.

Một webhook gắn với channel đã chọn. Không dùng trường channel trong payload để chuyển webhook sang channel khác. Nếu ứng dụng cần định tuyến động đến nhiều channel, hãy quản lý webhook riêng cho từng channel hoặc dùng Web API với bot token và channel ID.

Có thể hình dung luồng gửi như sau:

~~~text
Java/Spring service
       |
       | HTTPS POST + JSON payload
       v
Incoming Webhook URL
       |
       v
Slack app đã cài trong workspace
       |
       v
Channel được liên kết với webhook
~~~

Khi endpoint không còn hoạt động, cần kiểm tra cả secret URL, trạng thái app, workspace và channel đích. Một lỗi HTTP đơn lẻ không đủ để kết luận webhook đã bị thu hồi; cần đối chiếu với cấu hình trong Slack API Dashboard.

## 2. Khi webhook bị thu hồi hoặc không còn hiệu lực

### 2.1. Các nguyên nhân thường gặp

Webhook có thể không còn sử dụng được trong các tình huống sau:

- Quản trị viên hoặc người quản lý app xóa hay thu hồi webhook.
- App hoặc quyền tích hợp bị gỡ khỏi workspace.
- Slack phát hiện URL webhook bị công khai và thu hồi credential để bảo vệ workspace.
- Secret trong môi trường chạy bị thay bằng URL cũ hoặc URL của workspace khác.
- Giá trị URL bị cắt, thêm dấu cách, xuống dòng hoặc bị escape sai khi inject vào cấu hình.
- Channel gắn với webhook đã bị xóa hoặc không còn tồn tại.

Slack có thể chủ động thu hồi URL bị phát hiện rò rỉ. Không cố tiếp tục sử dụng URL cũ sau khi nhận được thông báo thu hồi hoặc xác nhận webhook đã bị xóa. Cần tạo webhook mới từ Dashboard, lưu URL mới vào secret manager và cập nhật dịch vụ.

### 2.2. Nhận biết lỗi endpoint

Incoming Webhooks thường phản hồi bằng HTTP status cùng nội dung dạng text. Không nên mặc định body luôn là JSON. Một số lỗi thường gặp:

| Response hoặc lỗi | Ý nghĩa có thể có | Hướng xử lý |
|---|---|---|
| HTTP 200, body **ok** | Slack đã nhận request thành công | Ghi nhận lần gửi thành công |
| **no_service** | Webhook service hoặc endpoint không còn tồn tại | Kiểm tra URL và trạng thái webhook trong Dashboard |
| **no_service_id** | Thành phần định danh webhook trong URL không hợp lệ hoặc không còn tồn tại | Kiểm tra secret được inject và tạo webhook mới nếu đã bị xóa |
| **no_active_hooks** | Không còn webhook đang hoạt động cho endpoint/service tương ứng | Kiểm tra webhook đã bị vô hiệu hóa hoặc thu hồi |
| **no_team** | Workspace liên quan không còn hợp lệ hoặc không được tìm thấy | Xác minh workspace và webhook URL |
| **no_user** | Danh tính hoặc cấu hình người dùng liên quan không còn hợp lệ | Kiểm tra trạng thái app, người cài đặt và webhook |
| **channel_not_found** | Channel đích không tồn tại hoặc không còn khả dụng | Kiểm tra channel gắn với webhook |
| HTTP 403 hoặc **action_prohibited** | Workspace hoặc chính sách quản trị chặn thao tác | Kiểm tra chính sách và quyền của app với quản trị viên |

Các mã lỗi cụ thể có thể thay đổi theo trạng thái tích hợp và phản hồi của Slack. Hãy ghi nhận status code và body trả về đã được làm sạch, sau đó đối chiếu với trạng thái webhook trong Dashboard. Không phân loại mọi lỗi 404 thành webhook bị thu hồi; channel hoặc workspace cũng có thể là nguyên nhân.

### 2.3. Quy trình khôi phục webhook

Khi xác nhận webhook cũ không còn hiệu lực:

1. Mở Slack API Dashboard và chọn đúng Slack app.
2. Mở **Incoming Webhooks** và kiểm tra danh sách webhook đang hoạt động.
3. Nếu webhook cũ đã bị thu hồi hoặc xóa, chọn **Add New Webhook to Workspace**.
4. Chọn đúng workspace và channel cần nhận thông báo.
5. Chấp thuận quyền theo quy trình của workspace.
6. Lưu URL mới vào secret manager với đúng tên cấu hình của môi trường.
7. Khởi động lại hoặc reload cấu hình service theo cơ chế triển khai.
8. Gửi một thông báo thử nghiệm có mã tương quan để xác nhận endpoint mới.

Không gửi URL mới qua chat công khai hoặc đưa vào ticket không được bảo vệ. Nếu URL cũ đã lộ, xóa secret cũ khỏi nơi lưu trữ và lịch sử cấu hình có thể truy cập; đồng thời kiểm tra log để bảo đảm URL không tiếp tục bị ghi ra.

## 3. Khi channel bị lưu trữ hoặc xóa

### 3.1. Phân biệt channel archived và channel deleted

Channel bị lưu trữ vẫn có thể xuất hiện trong lịch sử Slack nhưng không còn nhận tin nhắn mới như channel đang hoạt động. Channel bị xóa thì không còn là đích hợp lệ cho thông báo. Trong cả hai trường hợp, webhook gắn với channel đó có thể không gửi được.

Không nên tự động đổi sang channel có tên gần giống. Channel mới có thể có người nhận và phạm vi dữ liệu khác với channel cũ. Việc thay đích thông báo phải được xác nhận theo cấu hình nghiệp vụ.

| Trạng thái channel | Ảnh hưởng | Cách xử lý |
|---|---|---|
| Active | Có thể nhận thông báo nếu webhook và app còn hiệu lực | Tiếp tục gửi và theo dõi response |
| Archived | Không nhận thông báo mới như channel đang hoạt động | Xác minh channel đã được lưu trữ; yêu cầu người có quyền khôi phục hoặc chọn channel thay thế |
| Deleted | Channel ID cũ không còn là đích gửi hợp lệ | Tạo/chọn channel mới và cấu hình webhook mới |
| Private, bot/app không còn quyền phù hợp | Request có thể bị từ chối dù channel vẫn tồn tại | Kiểm tra membership, quyền app và chính sách workspace |

### 3.2. Xử lý channel archived

Khi nhận lỗi cho thấy channel đã lưu trữ hoặc không còn cho phép gửi:

1. Kiểm tra channel đích trong Slack và xác nhận trạng thái archived.
2. Đối chiếu channel ID hoặc webhook đã cấu hình với channel thực tế.
3. Nếu channel cần tiếp tục sử dụng, nhờ người có quyền khôi phục channel theo chính sách workspace.
4. Nếu channel đã được thay thế, xác nhận channel mới với người phụ trách nghiệp vụ.
5. Tạo webhook gắn với channel mới trong Dashboard.
6. Cập nhật secret và cấu hình định tuyến, sau đó gửi thử nghiệm.

Incoming Webhook gắn với channel đã chọn khi tạo. Không thể sửa channel đích chỉ bằng cách thêm hoặc đổi trường channel trong JSON payload. Khi chuyển channel, hãy tạo webhook mới cho đích mới hoặc chuyển sang Web API nếu ứng dụng cần định tuyến động.

### 3.3. Không tự động fallback sang channel khác

Tự động gửi cảnh báo sang channel khác khi channel chính bị lưu trữ có thể làm lộ thông tin vận hành hoặc gửi nội dung tới nhóm người không được phép nhận.

Nếu nghiệp vụ cần channel dự phòng, hãy khai báo rõ trong cấu hình và xác định trước:

- Sự kiện nào được phép chuyển sang channel dự phòng.
- Ai có quyền phê duyệt channel dự phòng.
- Loại thông tin nào được phép gửi tới đích dự phòng.
- Cách ghi nhận việc chuyển đích để kiểm toán và truy vết.

Nếu không có chính sách dự phòng, đánh dấu thông báo chưa gửi được và chuyển lỗi tới luồng vận hành nội bộ. Không tự suy luận channel thay thế từ tên hoặc ID.

## 4. Kiểm tra payload trước khi gửi

### 4.1. Payload JSON hợp lệ

Incoming Webhooks nhận request HTTP POST với payload JSON. Ứng dụng cần gửi đúng Content-Type và mã hóa UTF-8:

~~~http
POST <INCOMING_WEBHOOK_URL>
Content-Type: application/json; charset=utf-8

{
  "text": "Dịch vụ support-api vừa triển khai thành công."
}
~~~

Các lỗi payload thường đến từ:

- JSON sai cú pháp, thiếu dấu ngoặc hoặc dấu phẩy.
- Giá trị không được encode đúng, đặc biệt khi nội dung chứa dấu nháy, xuống dòng hoặc ký tự Unicode.
- Thiếu nội dung hiển thị phù hợp.
- Kiểu dữ liệu của trường không đúng với cấu trúc Slack yêu cầu.
- Block Kit chứa block hoặc phần tử con không hợp lệ.
- Trường channel được thêm vào với kỳ vọng thay đổi channel đích.
- Payload được serialize hai lần, khiến Slack nhận một chuỗi JSON thay vì object JSON.

Nên dùng JSON serializer của thư viện thay vì tự nối chuỗi JSON. Điều này giúp escape nội dung đúng và tránh lỗi khi thông báo chứa tên người dùng, log hoặc nội dung tiếng Việt.

### 4.2. Dùng text và Block Kit đúng cách

Payload đơn giản có thể dùng trường **text**:

~~~json
{
  "text": "[PRODUCTION] support-api không kết nối được database."
}
~~~

Nếu cần bố cục rõ hơn, có thể dùng **blocks**:

~~~json
{
  "text": "Cảnh báo production: support-api không kết nối được database.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Database connection failed"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* support-api\n*Environment:* production\n*Status:* connection timeout"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Incident: INC-2026-0142"
        }
      ]
    }
  ]
}
~~~

Khi dùng Block Kit, cần kiểm tra:

- Mỗi block có trường **type** hợp lệ.
- Cấu trúc con đúng với loại block.
- Trường text dùng đúng loại, ví dụ **plain_text** hoặc **mrkdwn**.
- Không truyền object tùy ý vào vị trí Slack yêu cầu chuỗi hoặc mảng block.
- Nội dung từng phần tuân thủ giới hạn kích thước và số lượng của Block Kit.
- Có trường **text** cấp cao nhất làm nội dung dự phòng cho thông báo và trình đọc màn hình khi phù hợp.

Không phải mọi JSON hợp lệ đều là payload Slack hợp lệ. JSON parser chỉ xác nhận cú pháp; Slack còn xác thực schema và quy tắc của từng block.

### 4.3. Gửi vào thread

Nếu cần phản hồi trong thread, thêm timestamp của message cha bằng trường **thread_ts**:

~~~json
{
  "text": "Đã hoàn tất kiểm tra incident INC-2026-0142.",
  "thread_ts": "1730000000.000100"
}
~~~

Timestamp phải lấy từ message Slack đã tồn tại và thuộc đúng channel được liên kết với webhook. Không dùng timestamp tự tạo hoặc timestamp của message ở channel khác.

Incoming Webhook vẫn gửi tới channel được gắn với URL. Trường **thread_ts** chỉ xác định thread trong channel đó; nó không chuyển thông báo sang channel khác.

### 4.4. Những trường không nên dùng để đổi danh tính hoặc channel

Một số ví dụ cũ trên Internet có thể chứa các trường như **channel**, **username** hoặc **icon_emoji**. Với Incoming Webhooks hiện đại, channel và danh tính gửi được xác định bởi cấu hình app/webhook. Không thiết kế payload mới dựa trên giả định có thể tùy ý ghi đè channel hoặc danh tính qua các trường này.

Nếu cần thay đổi người gửi theo nghiệp vụ, hãy xem xét thiết kế app hoặc bot user phù hợp. Nếu cần chọn channel theo từng request, dùng Web API với bot token và channel ID, đồng thời kiểm tra membership và scope.

## 5. Phân loại response và quyết định retry

Incoming Webhooks trả về HTTP status và nội dung response. Ứng dụng cần lưu kết quả gửi theo từng thông báo để quyết định hành động tiếp theo.

| Nhóm phản hồi | Ví dụ | Hành động |
|---|---|---|
| Thành công | HTTP 200, body **ok** | Đánh dấu SENT và lưu thời điểm gửi |
| Payload không hợp lệ | HTTP 400, **invalid_payload**, **no_text** | Đánh dấu lỗi dữ liệu; sửa payload trước khi gửi lại |
| Credential/endpoint không hợp lệ | HTTP 404, **no_service**, **no_service_id** | Kiểm tra webhook; tạo URL mới nếu đã bị thu hồi |
| Chính sách từ chối | HTTP 403, **action_prohibited** | Kiểm tra chính sách workspace hoặc quyền tích hợp |
| Channel không còn khả dụng | **channel_not_found** hoặc lỗi liên quan trạng thái channel | Kiểm tra channel và cấu hình webhook |
| Rate limit | HTTP 429 hoặc **rate_limited** | Đọc Retry-After và thử lại sau khoảng thời gian được chỉ định |
| Lỗi phía dịch vụ | HTTP 5xx | Retry có giới hạn với exponential backoff và jitter |
| Lỗi mạng hoặc timeout | Không nhận được response chắc chắn | Ghi nhận trạng thái chưa xác định và đánh giá nguy cơ gửi trùng |

Không retry vô hạn đối với lỗi 4xx. Việc gửi lại payload sai, webhook đã bị thu hồi hoặc channel đã bị lưu trữ sẽ tiếp tục thất bại và tạo nhiễu log.

### 5.1. Xử lý rate limit

Khi Slack trả về HTTP 429, kiểm tra header **Retry-After** và chỉ gửi lại sau thời điểm Slack cho phép. Không dùng vòng lặp gửi liên tục hoặc retry tức thì.

Nếu dịch vụ gửi nhiều thông báo, nên đưa chúng vào hàng đợi và điều tiết tốc độ theo webhook/channel. Có thể gom các thông báo cùng loại hoặc giảm tần suất cảnh báo lặp để tránh gây nhiễu cho người nhận.

### 5.2. Retry lỗi tạm thời

Với lỗi 5xx hoặc lỗi kết nối được xác định là tạm thời, dùng exponential backoff kèm jitter và giới hạn số lần thử. Ví dụ:

~~~text
Lần gửi đầu: gửi ngay
Thử lại 1: chờ khoảng 1 giây + jitter
Thử lại 2: chờ khoảng 2 giây + jitter
Thử lại 3: chờ khoảng 4 giây + jitter
Hết giới hạn: chuyển trạng thái FAILED và phát cảnh báo vận hành
~~~

Các khoảng chờ chỉ là ví dụ cho chính sách nội bộ; khi Slack cung cấp Retry-After, phải ưu tiên thời gian đó. Cần đặt giới hạn tổng thời gian xử lý để hàng đợi không bị chiếm vô thời hạn.

### 5.3. Tránh gửi trùng khi timeout

Một timeout không chứng minh Slack chưa nhận được thông báo. Có thể Slack đã xử lý request nhưng response bị mất trên đường truyền. Nếu ứng dụng gửi lại ngay, người nhận có thể nhận hai tin giống nhau.

Incoming Webhooks không cung cấp cơ chế idempotency key để đảm bảo một sự kiện chỉ tạo một message. Vì vậy:

- Gán mã sự kiện hoặc correlation ID cho thông báo trong hệ thống nội bộ.
- Lưu trạng thái gửi như PENDING, SENT, FAILED hoặc UNKNOWN.
- Khi timeout xảy ra sau khi request có thể đã được gửi, đánh dấu UNKNOWN và xử lý theo chính sách đối soát.
- Chỉ tự động retry khi biết request chưa được gửi hoặc response xác nhận lỗi có thể thử lại.
- Nếu nội dung cảnh báo cho phép, đưa mã incident hoặc mã sự kiện vào message để người vận hành nhận biết các bản trùng.

Không đánh dấu SENT chỉ vì HTTP client đã ghi request ra socket. Chỉ đánh dấu thành công khi nhận response thành công từ Slack.

## 6. Triển khai xử lý response trong Java/Spring

Ví dụ dưới đây dùng Spring WebClient để gửi JSON và giữ lại status/body nhằm phân loại lỗi. URL webhook được inject từ cấu hình bí mật:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public class SlackWebhookClient {
    private final WebClient webClient;
    private final String webhookUrl;

    public SlackWebhookClient(WebClient.Builder builder, String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUrl = webhookUrl;
    }

    public Mono<Void> send(Object payload) {
        return webClient.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(payload)
            .exchangeToMono(response ->
                response.bodyToMono(String.class)
                    .defaultIfEmpty("")
                    .flatMap(body -> {
                        if (response.statusCode().is2xxSuccessful()
                                && "ok".equalsIgnoreCase(body.trim())) {
                            return Mono.empty();
                        }

                        return Mono.error(new SlackWebhookException(
                            response.statusCode().value(),
                            body
                        ));
                    })
            );
    }
}
~~~

Exception riêng có thể giữ status và response body đã làm sạch:

~~~java
public class SlackWebhookException extends RuntimeException {
    private final int statusCode;
    private final String responseBody;

    public SlackWebhookException(int statusCode, String responseBody) {
        super("Slack Incoming Webhook failed with HTTP " + statusCode);
        this.statusCode = statusCode;
        this.responseBody = responseBody;
    }

    public int getStatusCode() {
        return statusCode;
    }

    public String getResponseBody() {
        return responseBody;
    }
}
~~~

Đoạn mã minh họa cách thu thập response, không phải chính sách retry hoàn chỉnh. Trong triển khai thật:

- Không log giá trị **webhookUrl** hoặc đưa URL vào exception message.
- Giới hạn độ dài response body lưu trong log và loại bỏ dữ liệu không cần thiết.
- Không để response body chưa kiểm soát chứa dữ liệu nhạy cảm đi vào log công khai.
- Phân loại 400/403/404 để sửa cấu hình hoặc payload, không retry tự động.
- Với 429, đọc Retry-After từ response header và lên lịch gửi lại.
- Với 5xx, dùng backoff có giới hạn.
- Với lỗi mạng không xác định, cân nhắc trạng thái UNKNOWN để tránh gửi trùng.

Trong ứng dụng Spring, nên đặt việc gửi thông báo sau một hàng đợi hoặc outbox nếu thông báo gắn với giao dịch nghiệp vụ quan trọng. Điều này giúp tách xử lý giao dịch khỏi thời gian phản hồi của Slack và cho phép theo dõi trạng thái gửi.

## 7. Checklist chẩn đoán theo thứ tự

Khi thông báo không đến channel, kiểm tra theo thứ tự để thu hẹp nguyên nhân:

1. **Kiểm tra cấu hình URL**: secret có tồn tại, đúng môi trường, không bị cắt hoặc chứa khoảng trắng không?
2. **Kiểm tra webhook trong Dashboard**: URL có còn trong danh sách webhook đang hoạt động của đúng app và workspace không?
3. **Kiểm tra channel**: channel còn tồn tại, đang active và đúng là channel đã chọn khi tạo webhook không?
4. **Kiểm tra response HTTP**: status code và body là **invalid_payload**, **no_service**, **channel_not_found**, **action_prohibited**, **rate_limited** hay lỗi khác?
5. **Kiểm tra JSON**: payload có được serialize một lần, Content-Type đúng và có nội dung hiển thị không?
6. **Kiểm tra Block Kit**: từng block có schema đúng, trường text đúng loại và nội dung không vượt giới hạn không?
7. **Kiểm tra thread**: timestamp của message cha có tồn tại và thuộc channel của webhook không?
8. **Kiểm tra retry**: hệ thống có tôn trọng Retry-After, giới hạn số lần thử và tránh gửi trùng sau timeout không?
9. **Kiểm tra log**: có đủ correlation ID và response đã làm sạch để truy vết mà không lộ webhook URL không?

Bảng quyết định nhanh:

| Dấu hiệu | Việc cần làm trước |
|---|---|
| **no_service** hoặc **no_service_id** | Xác minh webhook URL và trạng thái thu hồi |
| **channel_not_found** | Kiểm tra channel đã xóa, archived hoặc webhook trỏ sai đích |
| **invalid_payload** hoặc **no_text** | Kiểm tra JSON, text và Block Kit |
| HTTP 403 | Kiểm tra chính sách workspace và quyền app |
| HTTP 429 | Tôn trọng Retry-After và điều tiết hàng đợi |
| HTTP 5xx | Retry có giới hạn với backoff |
| Timeout không có response | Ghi nhận UNKNOWN và tránh retry mù |

## 8. Kiểm thử các tình huống lỗi

Dùng app và channel thử nghiệm để xác minh hành vi của ứng dụng. Không cố tình làm lộ webhook production hoặc thu hồi credential đang phục vụ cảnh báo thật.

| Tình huống kiểm thử | Cách mô phỏng an toàn | Kết quả mong đợi |
|---|---|---|
| Payload JSON sai | Gửi payload thử nghiệm thiếu dấu ngoặc hoặc sai kiểu dữ liệu | Ghi nhận lỗi payload, không retry vô hạn |
| Block Kit sai schema | Gửi block thử nghiệm thiếu trường bắt buộc | Ghi response của Slack và chỉ sửa payload |
| Webhook cũ | Dùng một URL thử nghiệm đã bị xóa hoặc thu hồi | Nhận diện lỗi endpoint, không lặp gửi |
| Channel archived | Dùng channel thử nghiệm được quản trị viên lưu trữ | Xác định đích không còn hoạt động và yêu cầu cấu hình lại |
| Rate limit | Tạo tải thử nghiệm có kiểm soát theo chính sách workspace | Đọc Retry-After và trì hoãn request |
| HTTP 5xx hoặc lỗi mạng mô phỏng | Dùng mock server trong test tích hợp | Backoff có giới hạn và ghi trạng thái phù hợp |
| Timeout sau khi gửi | Mô phỏng mất response sau khi server nhận request | Đánh dấu UNKNOWN và kiểm tra nguy cơ gửi trùng |
| Payload có tiếng Việt và ký tự đặc biệt | Gửi thông báo thử nghiệm có dấu, dấu nháy và xuống dòng | JSON được encode đúng và hiển thị nguyên vẹn |

Nên kiểm thử cả đường đi thành công: webhook hợp lệ nhận payload text, webhook nhận Block Kit, và webhook gửi phản hồi vào một thread hợp lệ. Sau mỗi lần thử, xác nhận message xuất hiện ở đúng channel và không có URL bí mật trong log.

## 9. Nguyên tắc vận hành

Incoming Webhook phù hợp với thông báo một chiều đến channel đã cấu hình. Khi webhook bị thu hồi, hãy cấp URL mới và cập nhật secret; khi channel bị lưu trữ hoặc xóa, xác nhận đích thay thế trước khi thay đổi cấu hình. Khi payload lỗi, sửa dữ liệu và schema trước khi gửi lại. Khi Slack rate limit hoặc gặp lỗi tạm thời, retry có giới hạn và tôn trọng Retry-After.

Đối với cảnh báo quan trọng, cần theo dõi trạng thái từng lần gửi, correlation ID, response HTTP và thời điểm thử lại. Cách này giúp phân biệt thông báo đã gửi, bị từ chối và chưa xác định kết quả, đồng thời giảm nguy cơ gửi trùng hoặc làm nhiễu channel.
