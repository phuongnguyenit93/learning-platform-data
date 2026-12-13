# Bài toán cảnh báo vận hành, kết quả tác vụ và cập nhật nghiệp vụ

## 1. Vì sao ứng dụng cần gửi thông báo tới Slack?

Trong một ứng dụng Java/Spring, thông tin về những gì đang diễn ra thường nằm rải rác ở log, metric, trace, cơ sở dữ liệu và trạng thái của các tác vụ nền. Những nguồn này hữu ích cho việc điều tra, nhưng người cần hành động thường không thể liên tục mở từng hệ thống để tìm xem có điều gì vừa xảy ra.

Slack cung cấp một nơi làm việc chung để đưa những sự kiện quan trọng tới đúng nhóm người. Ví dụ, đội vận hành cần biết một dịch vụ đang trả lỗi tăng đột biến; người yêu cầu cần biết một tác vụ xuất dữ liệu đã hoàn tất; nhóm chăm sóc khách hàng cần biết một trường hợp nghiệp vụ sắp vi phạm SLA. Một thông báo tốt giúp người nhận nhận ra sự kiện, hiểu mức độ ảnh hưởng và biết bước tiếp theo cần thực hiện.

Phạm vi của hệ thống trong module này là xây dựng cơ chế thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit. Hệ thống cần định tuyến thông báo tới channel hoặc thread phù hợp, bảo vệ thông tin xác thực, xử lý giới hạn tốc độ, retry khi gửi thất bại và kiểm thử để cảnh báo đến đúng người nhận mà không tạo thêm nhiễu.

Slack nên được xem là kênh cộng tác và phân phối thông tin. Nó không thay thế log, hệ thống giám sát, cơ sở dữ liệu hay màn hình quản trị. Thông báo có thể tóm tắt điều đã xảy ra và dẫn người nhận tới nguồn dữ liệu chính thức để xem chi tiết hoặc thực hiện hành động.

## 2. Ba nhóm sự kiện thường cần thông báo

### 2.1. Cảnh báo vận hành

Cảnh báo vận hành phản ánh tình trạng kỹ thuật có thể ảnh hưởng đến tính sẵn sàng, hiệu năng hoặc độ tin cậy của hệ thống. Một số ví dụ:

- Một dịch vụ Spring Boot không thể khởi động hoặc liên tục bị health check đánh dấu không khỏe.
- Tỷ lệ lỗi của API tăng vượt ngưỡng trong một khoảng thời gian.
- Hàng đợi xử lý tích tụ, độ trễ tăng hoặc consumer ngừng tiến triển.
- Kết nối tới cơ sở dữ liệu, dịch vụ thanh toán hay API bên ngoài liên tục thất bại.
- Một quy trình retry đã hết số lần cho phép và chuyển sang trạng thái cần người kiểm tra.

Thông báo vận hành cần làm rõ môi trường (production, staging hay development), dịch vụ bị ảnh hưởng, mức độ nghiêm trọng, thời điểm bắt đầu, tín hiệu phát hiện và liên kết tới dashboard hoặc trang xử lý sự cố. Nếu có thể, thông báo nên nêu phạm vi ảnh hưởng thay vì chỉ ghi một dòng exception.

Không phải mọi lỗi đều cần gửi Slack. Lỗi đầu vào không hợp lệ đã được xử lý theo thiết kế, một lần timeout đã tự phục hồi hoặc một bản ghi bị từ chối vì quy tắc nghiệp vụ có thể chỉ cần được ghi log hoặc thống kê. Cảnh báo nên gắn với ngưỡng, xu hướng hoặc trạng thái cần con người can thiệp. Nếu gửi một tin nhắn cho mỗi lỗi lặp lại, channel sẽ nhanh chóng trở thành luồng log ồn ào và cảnh báo quan trọng dễ bị bỏ qua.

### 2.2. Kết quả của tác vụ

Nhiều thao tác trong ứng dụng không hoàn thành ngay trong HTTP request. Chúng được đưa vào hàng đợi hoặc chạy bằng scheduler, chẳng hạn nhập dữ liệu, xuất báo cáo, đồng bộ hệ thống, xử lý thanh toán theo lô hay tạo tài liệu. Người khởi tạo thường cần biết tác vụ đã kết thúc ra sao.

Một thông báo kết quả nên cho biết:

- Tên tác vụ và mã định danh để tra cứu.
- Trạng thái: thành công, thất bại, hoàn tất một phần hoặc cần xử lý thủ công.
- Thời gian bắt đầu, thời gian kết thúc và thời lượng nếu có ý nghĩa.
- Số lượng bản ghi hoặc đơn vị công việc đã xử lý, thành công và thất bại.
- Người hoặc hệ thống khởi tạo, cùng liên kết tới trang chi tiết.
- Hành động tiếp theo, ví dụ tải báo cáo, xem danh sách bản ghi lỗi hoặc chạy lại theo quy trình được phép.

Ví dụ, thay vì gửi “Export failed”, ứng dụng có thể gửi “Tác vụ xuất báo cáo doanh thu tháng 11 thất bại; mã tác vụ EXP-8241; đã xử lý 8.200/10.000 bản ghi; xem chi tiết lỗi tại trang tác vụ”. Nội dung này giúp người nhận biết tác vụ nào gặp vấn đề và đi đâu để xử lý.

Với tác vụ kéo dài, có thể gửi một thông báo bắt đầu và cập nhật kết quả trong cùng một thread. Cách này giữ các cập nhật liên quan gần nhau. Tuy nhiên, chỉ nên gửi cập nhật khi có thay đổi đáng kể, chẳng hạn hoàn tất, thất bại hoặc chuyển sang trạng thái cần can thiệp; không nên gửi một tin nhắn cho từng bước nhỏ của tiến trình.

### 2.3. Cập nhật nghiệp vụ

Cập nhật nghiệp vụ là những sự kiện có ý nghĩa với hoạt động của tổ chức hoặc một quy trình, không nhất thiết là lỗi kỹ thuật. Ví dụ:

- Một đơn hàng có giá trị lớn chuyển sang trạng thái cần phê duyệt.
- Một yêu cầu hỗ trợ sắp vượt thời hạn cam kết.
- Số lượng tồn kho của mặt hàng quan trọng xuống dưới ngưỡng đã cấu hình.
- Một giao dịch cần đối soát hoặc một khoản thanh toán chuyển sang trạng thái bất thường.
- Một quy trình onboarding hoàn tất và cần nhóm phụ trách tiếp nhận bước tiếp theo.

Những thông báo này cần diễn đạt theo ngôn ngữ nghiệp vụ. Người nhận thường quan tâm đến đối tượng, trạng thái, tác động và việc cần làm hơn là tên class Java hay mã lỗi nội bộ. Chỉ đưa thông tin mà người nhận có quyền xem; dữ liệu cá nhân, thông tin thanh toán và bí mật khách hàng phải được lược bỏ hoặc thay bằng mã tham chiếu cùng liên kết tới hệ thống có kiểm soát truy cập.

## 3. Vấn đề cần giải quyết khi thiết kế hệ thống thông báo

Một lời gọi gửi tin nhắn tới Slack có thể rất ngắn, nhưng hệ thống thực tế phải giải quyết nhiều vấn đề xung quanh nó.

**Đúng người nhận:** cảnh báo cơ sở dữ liệu nên tới nhóm vận hành phù hợp; kết quả một tác vụ nên tới người hoặc nhóm đã yêu cầu; cập nhật nghiệp vụ nên tới channel của bộ phận phụ trách. Gửi đúng nội dung vào sai channel vẫn là một lần gửi thất bại về mặt nghiệp vụ.

**Đủ ngữ cảnh để hành động:** một thông báo chỉ có câu “Có lỗi xảy ra” buộc người nhận phải tự tìm kiếm. Cần có mã sự kiện hoặc tác vụ, môi trường, thời gian, mức độ ảnh hưởng và liên kết tới nơi điều tra. Nội dung cần ngắn gọn, có cấu trúc và không nhồi toàn bộ stack trace vào Slack.

**Mức độ ưu tiên rõ ràng:** sự cố production cần phản ứng khác với một tác vụ staging hoàn tất. Hệ thống nên có quy ước severity hoặc loại sự kiện nhất quán, ví dụ `INFO`, `WARNING`, `ERROR`, `CRITICAL`, đồng thời định nghĩa nhóm người nhận và kỳ vọng phản hồi tương ứng. Không nên dùng mức nghiêm trọng cao chỉ để thu hút sự chú ý.

**Kiểm soát trùng lặp và tần suất:** cùng một sự cố có thể được phát hiện bởi nhiều instance hoặc lặp lại qua nhiều lần kiểm tra. Cần có khóa sự kiện, cơ chế gộp hoặc giới hạn tần suất để tránh gửi hàng trăm tin giống nhau. Khi trạng thái thay đổi, có thể cập nhật thread hoặc gửi một thông báo khôi phục thay vì tiếp tục lặp cảnh báo cũ.

**Gửi tin cậy:** Slack hoặc mạng có thể tạm thời không sẵn sàng, ứng dụng có thể bị giới hạn tốc độ, token có thể hết hiệu lực hoặc request có thể timeout. Ứng dụng cần phân loại lỗi, retry có kiểm soát và ghi nhận những thông báo không thể gửi sau khi hết chính sách retry.

**Bảo vệ dữ liệu:** webhook URL và bot token là thông tin xác thực. Nội dung thông báo cũng có thể chứa dữ liệu nội bộ. Cần quản lý bí mật an toàn, giới hạn quyền truy cập, tránh ghi token vào log và chỉ gửi dữ liệu tối thiểu cần thiết.

**Có thể kiểm thử và quan sát:** nhóm phát triển cần biết thông báo nào đã được tạo, gửi, retry hoặc đưa vào hàng đợi lỗi. Cần kiểm thử quy tắc định tuyến, nội dung render và các trường hợp lỗi mà không phụ thuộc vào một channel production.

## 4. Mô hình hóa sự kiện trước khi gửi

Không nên để từng service tự ghép chuỗi Slack theo cách riêng. Hãy chuẩn hóa sự kiện nghiệp vụ hoặc vận hành thành một cấu trúc chung, sau đó để lớp thông báo quyết định cách định tuyến và trình bày.

Một sự kiện thông báo có thể gồm các trường sau:

| Trường | Ý nghĩa |
| --- | --- |
| `eventId` | Mã duy nhất để truy vết và hỗ trợ chống gửi trùng. |
| `eventType` | Loại sự kiện, ví dụ `TASK_FAILED` hoặc `PAYMENT_RECONCILIATION_REQUIRED`. |
| `occurredAt` | Thời điểm sự kiện xảy ra, kèm múi giờ rõ ràng. |
| `service` | Tên dịch vụ phát sinh sự kiện. |
| `environment` | Môi trường phát sinh sự kiện. |
| `severity` | Mức độ ưu tiên theo quy ước của hệ thống. |
| `title` và `summary` | Tiêu đề cùng phần tóm tắt dễ hiểu cho người nhận. |
| `subjectId` | Mã tham chiếu của tác vụ, đơn hàng hoặc đối tượng liên quan; không phải dữ liệu bí mật. |
| `correlationId` | Mã liên kết sự kiện với log, trace hoặc request liên quan. |
| `recipientKey` | Khóa để tra cứu channel hoặc nhóm nhận theo cấu hình. |
| `threadKey` | Khóa nhóm các cập nhật thuộc cùng một tiến trình hoặc sự cố. |
| `detailsUrl` | Liên kết tới hệ thống nguồn để xem chi tiết. |

Ví dụ payload nội bộ trước khi render:

```json
{
  "eventId": "evt-7f2a91",
  "eventType": "TASK_FAILED",
  "occurredAt": "2026-12-13T09:15:00Z",
  "service": "report-service",
  "environment": "production",
  "severity": "ERROR",
  "title": "Tác vụ xuất báo cáo thất bại",
  "summary": "Đã xử lý 8.200 trên 10.000 bản ghi; cần kiểm tra các bản ghi lỗi.",
  "subjectId": "EXP-8241",
  "correlationId": "corr-a18d2c",
  "recipientKey": "report-operations",
  "threadKey": "task-EXP-8241",
  "detailsUrl": "https://internal.example/tasks/EXP-8241"
}
```

Đây là dữ liệu minh họa của ứng dụng, không phải payload bắt buộc của Slack. Lớp render sẽ chuyển nó thành nội dung Slack phù hợp. Việc tách mô hình sự kiện khỏi định dạng đích giúp ứng dụng có thể thay đổi cách trình bày hoặc thêm một kênh thông báo khác mà không phải sửa logic nghiệp vụ ở mọi nơi.

## 5. Chọn channel hay thread

Channel phù hợp với thông báo độc lập hoặc sự kiện mà cả nhóm cần nhìn thấy ngay. Ví dụ: cảnh báo production mới, thông báo một đợt triển khai hoàn tất hoặc cập nhật tồn kho cần nhóm nghiệp vụ xử lý. Channel nên được phân chia theo mục đích và quyền truy cập, không nên tạo channel riêng cho mọi loại sự kiện nhỏ.

Thread phù hợp với các cập nhật thuộc cùng một sự việc. Ví dụ, ứng dụng đăng thông báo “Tác vụ đồng bộ bắt đầu” làm tin nhắn gốc, sau đó trả lời trong thread khi tác vụ hoàn tất hoặc thất bại. Với sự cố, tin nhắn gốc có thể mô tả lần phát hiện đầu tiên; các lần cập nhật trạng thái và thông báo khôi phục được nối vào cùng thread. Cách này giúp channel dễ theo dõi hơn và giữ được lịch sử của một sự kiện.

Để gửi vào thread, ứng dụng cần lưu hoặc tra cứu timestamp của tin nhắn gốc (`ts`) và truyền giá trị đó làm `thread_ts` khi gọi Slack Web API. Vì vậy, nếu muốn tiếp tục cập nhật một thread sau khi ứng dụng khởi động lại, cần lưu mối liên hệ giữa `threadKey` nội bộ và timestamp Slack ở một nơi bền vững. Không nên dựa vào biến trong bộ nhớ của một instance duy nhất.

Quy tắc định tuyến nên nằm trong cấu hình hoặc một thành phần chuyên trách. Ví dụ, `recipientKey=report-operations` có thể được ánh xạ tới channel vận hành báo cáo; cảnh báo `CRITICAL` ở production có thể được gửi tới channel sự cố. Không nên rải channel ID hoặc tên channel khắp các lớp nghiệp vụ. Khi thay đổi người nhận, nhóm vận hành có thể cập nhật cấu hình theo quy trình quản trị mà không cần sửa nhiều service.

## 6. Chọn cách tích hợp Slack

### 6.1. Incoming Webhooks

Incoming Webhooks phù hợp khi ứng dụng cần đăng thông báo tới một channel đã được cấu hình sẵn và luồng gửi tương đối đơn giản. Ứng dụng gửi HTTP POST tới webhook URL với nội dung JSON. Cách này dễ bắt đầu và không cần tự quản lý nhiều thao tác của Web API.

Webhook URL đóng vai trò thông tin xác thực. Ai có URL đều có thể sử dụng nó để đăng vào đích đã cấu hình, vì vậy URL phải được giữ bí mật, không commit vào Git, không ghi vào log và cần được thay mới nếu bị lộ. Một webhook thường gắn với đích đã cấu hình trong Slack; nếu ứng dụng cần chọn channel linh hoạt theo từng sự kiện hoặc cần thao tác phong phú hơn, nên đánh giá Slack Web API.

### 6.2. Slack Web API và Slack SDK

Slack Web API cung cấp các phương thức để ứng dụng thao tác với Slack thông qua bot token và các quyền (scope) tương ứng. Ví dụ, `chat.postMessage` có thể gửi tin nhắn tới channel được chỉ định và hỗ trợ gửi câu trả lời trong thread bằng `thread_ts`.

Slack SDK cho Java cung cấp lớp client và kiểu dữ liệu giúp gọi API từ ứng dụng Java thuận tiện hơn. Trong ứng dụng Spring, nên đóng gói việc tạo client, nạp token và gọi API trong một adapter hoặc service chuyên trách. Các service nghiệp vụ chỉ phát ra sự kiện hoặc yêu cầu gửi thông báo; chúng không nên tự quản lý token và tự gọi Slack ở nhiều nơi.

Bot token cần được cấp các scope tối thiểu theo chức năng thực tế và bot phải được thêm vào channel cần gửi nếu cấu hình Slack yêu cầu. Không nên cấp quyền rộng chỉ để tránh phải tìm hiểu quyền cần thiết. Việc cài đặt app, cấp quyền và mời bot vào channel là một phần của cấu hình tích hợp, cần được kiểm tra ở môi trường triển khai.

### 6.3. Block Kit

Block Kit là hệ thống khối giao diện của Slack, giúp trình bày thông tin có cấu trúc thay vì một đoạn văn bản dài. Một thông báo có thể có phần tiêu đề, nội dung tóm tắt, các trường như môi trường và mã tác vụ, cùng nút hoặc liên kết mở trang chi tiết.

Block Kit hữu ích khi người nhận cần quét nhanh thông tin và nhận diện hành động tiếp theo. Tuy nhiên, bố cục cần có phương án dự phòng bằng văn bản dễ hiểu, không phụ thuộc hoàn toàn vào màu sắc hoặc biểu tượng. Nội dung cũng cần tuân thủ giới hạn kích thước và cấu trúc mà Slack quy định; lớp render nên kiểm tra dữ liệu đầu vào trước khi gửi.

## 7. Luồng xử lý điển hình trong ứng dụng Java/Spring

Một thiết kế dễ bảo trì thường tách luồng thông báo thành các bước:

1. **Phát sinh sự kiện:** service nghiệp vụ hoặc thành phần vận hành tạo sự kiện có cấu trúc khi một điều kiện đáng chú ý xảy ra.
2. **Chuẩn hóa:** lớp ứng dụng kiểm tra trường bắt buộc, chuẩn hóa thời gian, severity và mã tham chiếu.
3. **Định tuyến:** tra cứu `recipientKey`, loại sự kiện, môi trường và mức độ ưu tiên để xác định channel hoặc thread.
4. **Render:** chuyển sự kiện thành Slack message hoặc Block Kit blocks.
5. **Gửi:** adapter sử dụng Incoming Webhook hoặc Slack SDK/Web API để thực hiện request.
6. **Xử lý kết quả:** ghi nhận thành công, phân loại lỗi, lên lịch retry nếu được phép hoặc chuyển thông báo vào hàng đợi lỗi để điều tra.
7. **Quan sát:** phát metric và log có cấu trúc để nhóm vận hành theo dõi độ tin cậy của chính hệ thống thông báo.

Ví dụ dưới đây minh họa cách tách sự kiện khỏi thao tác gửi trong Java. Đây là phác thảo để thể hiện ranh giới trách nhiệm; phần triển khai thực tế cần bổ sung validation, cấu hình, xử lý lỗi và cơ chế lưu trữ phù hợp.

```java
public record NotificationEvent(
    String eventId,
    String eventType,
    Instant occurredAt,
    String environment,
    String severity,
    String title,
    String summary,
    String recipientKey,
    String threadKey,
    String detailsUrl
) {}

public interface SlackNotificationSender {
    SendResult send(NotificationEvent event);
}

@Service
public class NotificationApplicationService {
    private final NotificationRouter router;
    private final SlackMessageRenderer renderer;
    private final SlackClientAdapter slackClient;

    public NotificationApplicationService(
            NotificationRouter router,
            SlackMessageRenderer renderer,
            SlackClientAdapter slackClient) {
        this.router = router;
        this.renderer = renderer;
        this.slackClient = slackClient;
    }

    public SendResult notify(NotificationEvent event) {
        SlackDestination destination = router.route(event);
        SlackMessage message = renderer.render(event);
        return slackClient.send(destination, message);
    }
}
```

Ví dụ cho thấy ba trách nhiệm riêng: router chọn đích nhận, renderer tạo nội dung, adapter giao tiếp với Slack. Trong hệ thống có tải lớn hoặc yêu cầu độ tin cậy cao, phương thức `notify` thường chỉ nên ghi nhận yêu cầu gửi vào hàng đợi; worker nền sẽ thực hiện việc gọi Slack để không kéo dài thời gian xử lý request nghiệp vụ.

Không nên gọi Slack trực tiếp bên trong một transaction cập nhật dữ liệu quan trọng. Nếu transaction rollback sau khi Slack đã nhận tin, người dùng có thể thấy một thông báo về thay đổi chưa thực sự được lưu. Ngược lại, nếu transaction commit nhưng ứng dụng dừng trước khi gửi, thông báo có thể bị mất. Với luồng cần độ tin cậy cao, có thể dùng Transactional Outbox: ghi thay đổi nghiệp vụ và bản ghi sự kiện cần gửi trong cùng transaction, sau đó một worker đọc outbox và phân phối thông báo. Thiết kế này giúp đồng bộ trạng thái nghiệp vụ với yêu cầu phát thông báo.

## 8. Xử lý rate limit, retry và lỗi gửi

Slack áp dụng giới hạn tốc độ theo API và phạm vi sử dụng. Khi Web API trả HTTP `429 Too Many Requests`, response có thể cung cấp header `Retry-After` cho biết thời điểm nên thử lại. Client cần tôn trọng thông tin này thay vì gửi request liên tục. Với các lỗi tạm thời như một số lỗi mạng hoặc lỗi máy chủ, có thể áp dụng exponential backoff kèm jitter để các worker không đồng loạt retry cùng lúc.

Không phải lỗi nào cũng nên retry:

| Tình huống | Cách xử lý gợi ý |
| --- | --- |
| HTTP 429 | Chờ theo `Retry-After`, sau đó thử lại trong giới hạn chính sách. |
| Lỗi mạng hoặc timeout tạm thời | Retry có backoff và jitter; giới hạn số lần thử. |
| Lỗi máy chủ tạm thời | Có thể retry có kiểm soát và ghi nhận số lần thử. |
| Token không hợp lệ hoặc thiếu quyền | Đánh dấu lỗi cấu hình, cảnh báo người quản trị; không retry liên tục. |
| Channel không tồn tại hoặc bot không có quyền truy cập | Kiểm tra cấu hình và quyền của bot; chỉ thử lại sau khi có thay đổi phù hợp. |
| Payload không hợp lệ | Sửa dữ liệu hoặc renderer; retry nguyên payload thường không giải quyết được lỗi. |

Một timeout không luôn cho biết Slack chưa nhận được tin. Slack có thể đã xử lý request nhưng response bị thất lạc trên đường về. Nếu ứng dụng retry mù quáng, người nhận có thể nhận hai tin giống nhau. Vì vậy, cần lưu `eventId`, trạng thái gửi và thông tin liên quan để phát hiện lần gửi lặp. Với những thông báo quan trọng, có thể dùng khóa idempotency ở tầng ứng dụng và cơ chế tra cứu trạng thái trước khi gửi lại. Không nên giả định mọi phương thức Slack đều cung cấp bảo đảm idempotency giống nhau.

Chính sách retry nên có số lần tối đa, khoảng chờ tối đa và nơi lưu những yêu cầu đã hết retry. Một dead-letter queue hoặc bảng trạng thái lỗi giúp nhóm vận hành xem lại, sửa cấu hình rồi phát lại khi thích hợp. Cần tránh retry vô hạn vì nó vừa tạo tải, vừa có thể gây spam khi channel hoặc token đang cấu hình sai.

Kết quả gọi Slack cũng cần được kiểm tra ở cấp ứng dụng. Với Web API, không chỉ kiểm tra HTTP status; cần kiểm tra trường `ok` trong response và thông tin lỗi do Slack trả về. Với Incoming Webhooks, cần kiểm tra mã HTTP và nội dung response theo hợp đồng của webhook. Mỗi adapter nên chuyển lỗi từ nhà cung cấp thành nhóm lỗi nội bộ nhất quán để lớp retry và giám sát có thể xử lý.

## 9. Bảo vệ token và nội dung thông báo

Webhook URL và bot token phải được quản lý như secret. Có thể nạp chúng từ biến môi trường được cấp bởi nền tảng triển khai hoặc từ secret manager. Không đặt secret trực tiếp trong mã nguồn, file cấu hình được commit, ví dụ tài liệu, log hay thông báo lỗi. Khi cấu hình bị lộ, cần thu hồi hoặc xoay vòng thông tin xác thực theo quy trình của Slack và cập nhật secret trong môi trường chạy.

Ngoài thông tin xác thực, nội dung message cũng cần được kiểm soát. Tránh gửi mật khẩu, access token, session cookie, dữ liệu thẻ, thông tin định danh cá nhân hoặc toàn bộ request body. Stack trace có thể chứa URL nội bộ, tham số hoặc dữ liệu nhạy cảm; hãy gửi mã lỗi và correlation ID, rồi dẫn tới hệ thống log có phân quyền. Cần kiểm tra quyền truy cập của channel vì một channel đông thành viên có thể làm lộ thông tin vượt quá nhóm cần biết.

Nội dung do người dùng nhập cũng cần được xử lý an toàn khi đưa vào message hoặc Block Kit. Giới hạn độ dài, chuẩn hóa dữ liệu và tránh để nội dung đầu vào làm hỏng cấu trúc message. Liên kết nên trỏ tới domain nội bộ đáng tin cậy, có cơ chế xác thực và phân quyền tương ứng.

## 10. Kiểm thử và theo dõi chất lượng thông báo

Kiểm thử cần bao phủ cả quyết định nghiệp vụ lẫn giao tiếp bên ngoài. Một số nhóm kiểm thử quan trọng:

- **Kiểm thử router:** sự kiện thuộc dịch vụ, môi trường và severity khác nhau phải được gửi tới đúng destination; trường hợp thiếu cấu hình phải trả lỗi rõ ràng.
- **Kiểm thử renderer:** tiêu đề, summary, mã tham chiếu, liên kết và Block Kit blocks được tạo đúng; nội dung dài hoặc thiếu trường được xử lý theo quy tắc.
- **Kiểm thử retry:** xác minh HTTP 429 sử dụng `Retry-After`, lỗi tạm thời được backoff, lỗi cấu hình không bị retry vô hạn và giới hạn số lần thử có hiệu lực.
- **Kiểm thử chống trùng:** cùng một `eventId` không tạo ra nhiều thông báo ngoài chính sách đã định; cập nhật của cùng `threadKey` được nối đúng thread khi có timestamp gốc.
- **Kiểm thử tích hợp:** gửi tới Slack app hoặc channel thử nghiệm với secret của môi trường kiểm thử; xác minh quyền bot, cấu trúc payload và response thực tế.
- **Kiểm thử bảo mật:** xác nhận token không xuất hiện trong log, exception hoặc artifact kiểm thử; nội dung message không chứa dữ liệu bị cấm.

Không nên để unit test phụ thuộc vào Slack thật. Có thể mock adapter hoặc dùng HTTP stub để mô phỏng response thành công, 429, lỗi xác thực, timeout và lỗi máy chủ. Kiểm thử tích hợp với Slack thật nên chạy có chủ đích trong môi trường thử nghiệm và dùng channel riêng.

Hệ thống thông báo cũng cần metric riêng, chẳng hạn số sự kiện được tạo, số lần gửi thành công, tỷ lệ thất bại, độ trễ gửi, số lần retry, số response 429 và số thông báo vào dead-letter queue. Log nên chứa `eventId`, `eventType`, `recipientKey`, `correlationId` và trạng thái gửi; tuyệt đối không chứa token hoặc webhook URL. Những số liệu này giúp phân biệt “ứng dụng không phát sinh sự kiện” với “sự kiện đã phát sinh nhưng không tới Slack”.

## 11. Ví dụ hoàn chỉnh: thông báo một tác vụ nền thất bại

Giả sử người dùng yêu cầu xuất báo cáo. Ứng dụng tạo tác vụ `EXP-8241` và worker nền xử lý dữ liệu. Khi worker phát hiện tác vụ thất bại, nó phát ra sự kiện `TASK_FAILED` với `eventId` duy nhất, `recipientKey=report-operations`, `threadKey=task-EXP-8241`, severity `ERROR` và liên kết tới trang chi tiết.

Notification application service kiểm tra sự kiện, router ánh xạ `report-operations` tới channel vận hành báo cáo, renderer tạo message có tiêu đề “Tác vụ xuất báo cáo thất bại”, môi trường, mã tác vụ, số bản ghi đã xử lý và liên kết xem chi tiết. Adapter gọi Slack Web API hoặc Incoming Webhook tùy cấu hình của ứng dụng. Nếu API trả 429, worker chờ theo `Retry-After`; nếu token sai, yêu cầu được đánh dấu lỗi cấu hình và chuyển tới nơi cần điều tra. Trạng thái gửi được lưu cùng `eventId` để hỗ trợ truy vết.

Nếu tác vụ đã có thông báo bắt đầu, hệ thống tra cứu timestamp của message gốc và gửi kết quả vào thread tương ứng. Người nhận nhìn thấy toàn bộ vòng đời của `EXP-8241` trong một cuộc hội thoại. Nếu chưa có message gốc, hệ thống gửi một message mới và lưu timestamp Slack trả về để phục vụ cập nhật sau này.

Qua ví dụ này, có thể thấy thông báo Slack là kết quả của một chuỗi quyết định: sự kiện nào đáng thông báo, ai cần nhận, nội dung nào đủ để hành động, gửi bằng cơ chế nào và xử lý ra sao khi giao tiếp thất bại. Chỉ khi các quyết định đó được thiết kế nhất quán, Slack mới giúp nhóm phối hợp nhanh hơn mà không biến channel thành một luồng cảnh báo khó theo dõi.

## 12. Nguyên tắc thiết kế cần ghi nhớ

Một hệ thống thông báo Slack hữu ích bắt đầu từ sự kiện có ý nghĩa và người nhận có trách nhiệm xử lý. Hãy chuẩn hóa dữ liệu sự kiện, định tuyến bằng cấu hình, chọn channel cho sự kiện độc lập và thread cho các cập nhật cùng vòng đời. Dùng Incoming Webhooks cho luồng đơn giản tới đích đã cấu hình; dùng Web API/Slack SDK khi cần chọn channel, quản lý thread hoặc thao tác linh hoạt hơn; dùng Block Kit khi cấu trúc trực quan giúp người nhận hiểu và hành động nhanh.

Trong ứng dụng Java/Spring, hãy đóng gói tích hợp Slack sau một adapter, quản lý secret an toàn, xử lý rate limit và retry có giới hạn, ghi nhận trạng thái gửi, chống trùng ở tầng ứng dụng và kiểm thử cả đường thành công lẫn thất bại. Quan trọng nhất, mỗi thông báo phải trả lời được ba câu hỏi: chuyện gì đã xảy ra, ai cần quan tâm và người nhận nên làm gì tiếp theo.
