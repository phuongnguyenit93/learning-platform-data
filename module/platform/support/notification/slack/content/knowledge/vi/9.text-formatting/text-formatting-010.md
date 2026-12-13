# Giới hạn độ dài, nội dung bị cắt và cách chia thông báo

Slack message có giới hạn độ dài. Khi ứng dụng gửi văn bản quá dài, Slack có thể cắt phần nội dung vượt giới hạn hoặc từ chối một thành phần Block Kit vượt giới hạn riêng. Vì vậy, hệ thống Java/Spring cần kiểm tra độ dài trước khi gửi, chọn phần thông tin quan trọng để hiển thị và chia nội dung dài thành các phần có thứ tự.

Mục tiêu không chỉ là tránh lỗi API. Người nhận cần đọc được cảnh báo, hiểu phần nào là phần tiếp theo và biết nơi mở nội dung đầy đủ nếu message chứa log hoặc báo cáo dài. Một message ngắn, có cấu trúc thường hữu ích hơn một đoạn văn rất dài bị cắt ở giữa.

## 1. Các giới hạn độ dài cần phân biệt

Giới hạn phụ thuộc vào loại message và từng trường. Không nên lấy giới hạn của trường text cấp message để áp dụng cho mọi thành phần Block Kit.

| Thành phần | Giới hạn thường dùng | Cách áp dụng |
|---|---:|---|
| Text cấp message của Web API | Tối đa 40.000 ký tự | Slack khuyến nghị giữ khoảng 4.000 ký tự để dễ đọc |
| Section block, trường text | Tối đa 3.000 ký tự | Chia nội dung thành nhiều section hoặc message |
| Header block, trường text | Tối đa 150 ký tự | Giữ tiêu đề ngắn, nêu sự kiện và dịch vụ |
| Section block, mỗi field | Tối đa 2.000 ký tự | Dùng field cho các giá trị ngắn, không nhét đoạn log dài |
| Section block, số field | Tối đa 10 field | Tách thành nhiều section nếu có nhiều thuộc tính |

Đây là các giới hạn phổ biến của Slack message và Block Kit; Slack có thể điều chỉnh giới hạn hoặc quy định riêng cho thành phần mới. Trước khi phát hành, đối chiếu tài liệu hiện hành của phương thức API và loại block đang dùng. Payload có nhiều block còn chịu giới hạn về số block của message.

Với text cấp message, Slack có thể cắt nội dung quá dài ở ngưỡng 40.000 ký tự. Ngay cả khi nội dung chưa chạm ngưỡng này, một message dài vài chục nghìn ký tự vẫn khó đọc trên Slack. Dùng mốc khoảng 4.000 ký tự làm mục tiêu thiết kế thực tế, rồi giảm thêm nếu message có nhiều định dạng hoặc cần hiển thị tốt trên thiết bị di động.

## 2. Độ dài ký tự khác với kích thước byte

Giới hạn message được mô tả theo ký tự, không phải số byte UTF-8 của request HTTP. Tiếng Việt có dấu, emoji và ký tự ngoài Basic Multilingual Plane có thể chiếm số byte hoặc đơn vị mã khác nhau.

Trong Java, **String.length()** đếm đơn vị mã UTF-16, không nhất thiết bằng số Unicode code point mà người đọc cảm nhận. Một emoji có thể được biểu diễn bằng một cặp surrogate và làm **length()** tăng hai đơn vị. Một ký tự hiển thị cũng có thể gồm nhiều code point kết hợp.

Khi kiểm tra giới hạn ở phía ứng dụng:

- Không cắt chuỗi bằng chỉ số tùy ý nếu có thể chia đôi cặp surrogate.
- Dùng **codePointCount** và **offsetByCodePoints** khi cần giới hạn theo Unicode code point.
- Với nội dung đa ngôn ngữ, ưu tiên ngắt tại ranh giới đoạn hoặc từ để giữ khả năng đọc.
- Chừa khoảng an toàn dưới giới hạn Slack vì prefix, số thứ tự phần và định dạng có thể làm message dài thêm.

Không nên dùng kích thước byte của JSON làm phép kiểm tra thay thế cho giới hạn ký tự của từng trường. Kích thước request vẫn có thể cần giới hạn riêng ở tầng HTTP, nhưng đó là một kiểm soát khác.

## 3. Thiết kế message ngắn trước khi nghĩ tới chia phần

Trước khi chia một thông báo, hãy xác định người nhận cần biết gì để hành động. Một cảnh báo vận hành thường chỉ cần:

1. Tiêu đề và mức độ nghiêm trọng.
2. Dịch vụ, môi trường và thời điểm xảy ra.
3. Tác động hoặc triệu chứng ngắn gọn.
4. Mã sự kiện/correlation ID.
5. Hành động tiếp theo và liên kết tới dashboard hoặc bản ghi chi tiết.

Ví dụ message ngắn:

~~~text
[HIGH] Payment API: tỷ lệ giao dịch thất bại tăng
Environment: production
Detected: 2026-12-13 10:42 UTC
Impact: 18% giao dịch thất bại trong 5 phút gần nhất.
Event: pay-4821
Next: kiểm tra dashboard thanh toán và log theo correlation ID.
~~~

Không đưa toàn bộ stack trace, request body hoặc dữ liệu người dùng vào message cảnh báo. Nếu cần điều tra, đính kèm liên kết tới hệ thống log có xác thực và giới hạn quyền truy cập. Tóm tắt giúp người nhận quyết định nhanh, còn dữ liệu dài nằm ở nơi phù hợp.

## 4. Khi nào nên chia thành nhiều message?

Chia message khi nội dung có nhiều phần độc lập mà người nhận cần đọc theo thứ tự, hoặc khi một trường Block Kit vượt giới hạn. Không chia chỉ để đạt một con số máy móc nếu có thể tóm tắt tốt hơn.

Các tình huống phù hợp:

- Báo cáo có nhiều mục hoặc nhiều dịch vụ.
- Danh sách lỗi dài cần giữ từng dòng.
- Kết quả kiểm tra có nhiều nhóm dữ liệu.
- Một sự cố cần cập nhật nhiều lần theo tiến trình.
- Nội dung vượt ngưỡng hiển thị mục tiêu dù chưa vượt giới hạn API.

Các tình huống nên dùng file hoặc hệ thống lưu trữ:

- Stack trace dài, log thô hoặc JSON lớn.
- Báo cáo nhiều trang hoặc bảng dữ liệu lớn.
- Nội dung cần tải xuống, lưu trữ hoặc xử lý bằng công cụ khác.
- Dữ liệu chứa thông tin nhạy cảm cần kiểm soát truy cập riêng.

Quy tắc thực tế là gửi một message tóm tắt, sau đó gửi các phần chi tiết vào thread hoặc đính kèm liên kết tới file/báo cáo. Không gửi hàng chục message cấp channel liên tiếp vì sẽ làm loãng cuộc trò chuyện chung.

## 5. Chia nội dung thành các phần có thứ tự

Khi chia thành nhiều message, mỗi phần cần có nhãn rõ ràng như **[1/3]**, **[2/3]**, **[3/3]**. Người đọc phải biết phần nào thuộc cùng một thông báo và có thể nhận ra nếu bị thiếu phần.

Một cách trình bày:

~~~text
[Incident INC-4821] Báo cáo điều tra (1/3)
Tóm tắt và phạm vi ảnh hưởng...

[Incident INC-4821] Báo cáo điều tra (2/3)
Các dịch vụ và lỗi quan sát được...

[Incident INC-4821] Báo cáo điều tra (3/3)
Hành động đã thực hiện và bước tiếp theo...
~~~

Nếu các phần liên quan cùng một sự kiện, ưu tiên gửi message đầu làm message gốc rồi đưa phần còn lại vào thread của nó. Với Web API, response của **chat.postMessage** cung cấp **ts** của message gốc; lưu timestamp đó và dùng **thread_ts** cho các phần tiếp theo. Với Incoming Webhooks, cần có timestamp gốc từ một nguồn đáng tin cậy trước khi gửi reply; webhook không trả timestamp của message vừa tạo trong response thành công thông thường.

Nếu không có thread gốc, có thể gửi các phần thành message riêng trong channel, nhưng cần prefix chung, thứ tự phần và khoảng gửi hợp lý. Với thông báo dài hoặc nhiều cập nhật, thread thường giữ channel dễ theo dõi hơn.

## 6. Chia chuỗi trong Java mà không làm hỏng Unicode

Ví dụ dưới đây chia chuỗi theo số Unicode code point tối đa. Thuật toán ưu tiên ngắt ở dòng mới hoặc dấu cách gần cuối phần, đồng thời giữ nguyên các ký tự đã chia:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class SlackTextChunker {
    private SlackTextChunker() {}

    public static List<String> split(String text, int maxCodePoints) {
        if (text == null || text.isEmpty()) {
            return List.of();
        }
        if (maxCodePoints <= 0) {
            throw new IllegalArgumentException("maxCodePoints must be positive");
        }

        List<String> chunks = new ArrayList<>();
        int start = 0;

        while (start < text.length()) {
            int remaining = text.codePointCount(start, text.length());
            int count = Math.min(maxCodePoints, remaining);
            int end = text.offsetByCodePoints(start, count);

            if (end < text.length()) {
                int newline = text.lastIndexOf('\n', end - 1);
                if (newline > start
                        && text.codePointCount(start, newline + 1) >= maxCodePoints / 2) {
                    end = newline + 1;
                } else {
                    int space = text.lastIndexOf(' ', end - 1);
                    if (space > start
                            && text.codePointCount(start, space + 1) >= maxCodePoints / 2) {
                        end = space + 1;
                    }
                }
            }

            chunks.add(text.substring(start, end));
            start = end;
        }

        return List.copyOf(chunks);
    }
}
~~~

Hàm trên tránh cắt đôi cặp surrogate và ưu tiên ranh giới dòng hoặc dấu cách. Nó không đảm bảo giữ nguyên mọi cụm ký tự hiển thị gồm nhiều code point, chẳng hạn emoji có skin tone hoặc chuỗi emoji nối bằng zero-width joiner. Nếu ứng dụng cần xử lý chính xác ranh giới grapheme cho nhiều ngôn ngữ, dùng thư viện Unicode có hỗ trợ grapheme segmentation và vẫn chừa khoảng an toàn.

Khi thêm số thứ tự vào mỗi phần, phải tính cả prefix vào giới hạn. Ví dụ, nếu mục tiêu tổng là khoảng 3.900 code point, chỉ dành khoảng 3.800 cho nội dung và phần còn lại cho nhãn, số thứ tự hoặc tiêu đề. Giới hạn này là chính sách ứng dụng để dễ đọc, không phải giới hạn API bắt buộc.

## 7. Gửi các phần trong cùng thread bằng Slack Java SDK

Đoạn ví dụ sau tạo message gốc, lấy **ts**, sau đó gửi từng chunk vào cùng thread. Các request được gửi tuần tự để giữ thứ tự:

~~~java
import java.io.IOException;
import java.util.List;

import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackLongMessageSender {
    private static final int MAX_BODY_CODE_POINTS = 3800;
    private final MethodsClient methods;

    public SlackLongMessageSender(MethodsClient methods) {
        this.methods = methods;
    }

    public void sendReport(String channelId, String eventId, String report)
            throws IOException, SlackApiException {
        List<String> chunks = SlackTextChunker.split(
            report, MAX_BODY_CODE_POINTS
        );
        if (chunks.isEmpty()) {
            throw new IllegalArgumentException("Report must not be empty");
        }

        ChatPostMessageResponse root = methods.chatPostMessage(request ->
            request.channel(channelId)
                .text("Báo cáo " + eventId + " gồm " + chunks.size()
                    + " phần. Chi tiết được gửi trong thread này.")
        );
        requireSuccess(root.isOk(), root.getError());

        String rootTs = root.getTs();
        if (rootTs == null || rootTs.isBlank()) {
            throw new SlackDeliveryException("Slack did not return root timestamp");
        }

        for (int i = 0; i < chunks.size(); i++) {
            String part = "[" + (i + 1) + "/" + chunks.size() + "] "
                + chunks.get(i);

            ChatPostMessageResponse reply = methods.chatPostMessage(request ->
                request.channel(channelId)
                    .threadTs(rootTs)
                    .text(part)
            );
            requireSuccess(reply.isOk(), reply.getError());
        }
    }

    private static void requireSuccess(boolean ok, String error) {
        if (!ok) {
            throw new SlackDeliveryException("Slack rejected message: " + error);
        }
    }
}
~~~

Ví dụ dùng giới hạn nội dung 3.800 code point để chừa chỗ cho prefix. Hãy kiểm tra thêm tổng độ dài sau khi gắn nhãn phần, nhất là khi tiêu đề hoặc event ID dài. Trong ứng dụng thực tế, cần lưu **rootTs**, số phần và trạng thái gửi từng phần để có thể tiếp tục sau lỗi.

Không gửi song song tất cả phần nếu thứ tự là quan trọng. Nếu phần thứ ba gửi trước phần thứ hai, người nhận khó hiểu tiến trình và retry có thể làm đảo thứ tự. Dùng worker tuần tự theo từng thread hoặc một cơ chế sắp thứ tự tương đương.

## 8. Chia Block Kit theo giới hạn từng block

Block Kit có giới hạn riêng cho mỗi loại block và trường text. Ví dụ:

- Header block chỉ phù hợp với tiêu đề ngắn.
- Section block phù hợp với một đoạn mô tả vừa phải.
- Fields phù hợp với các giá trị ngắn đặt cạnh nhau.
- Context phù hợp với metadata ngắn như mã sự kiện, dịch vụ hoặc môi trường.

Nếu phần mô tả vượt giới hạn section, tách thành nhiều section block hoặc gửi thành các message trong thread. Không đưa cả báo cáo dài vào một section text duy nhất. Theo dõi số block trong message và kiểm tra giới hạn của từng loại block trong tài liệu Block Kit.

Ví dụ chia một cảnh báo thành các section:

~~~json
{
  "text": "Cảnh báo payment-api: tỷ lệ giao dịch thất bại tăng.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Payment API cần kiểm tra"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Mức độ:* Cao\n*Environment:* production\n*Event:* pay-4821"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Tác động:* 18% giao dịch thất bại trong 5 phút gần nhất."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Xem dashboard và log theo correlation ID."
        }
      ]
    }
  ]
}
~~~

Trường **text** ở cấp message là nội dung dự phòng cho notification và các client không hiển thị đầy đủ blocks. Hãy giữ nó ngắn, nêu nguồn cảnh báo và tác động chính. Đừng giả định Slack sẽ tự tạo một bản text đầy đủ từ mọi block.

## 9. Giữ định dạng khi chia nội dung

Chia chuỗi tùy ý có thể làm hỏng cấu trúc Markdown hoặc cú pháp message:

- Bảng có thể bị tách giữa hai hàng và mất tiêu đề cột.
- Code fence có thể mở ở một message nhưng không được đóng.
- Danh sách có thể mất ngữ cảnh nếu phần tiếp theo không có tiêu đề.
- Một câu hoặc URL có thể bị chia giữa chừng.
- Nội dung tiếng Việt hoặc emoji có thể bị cắt tại ranh giới Unicode không phù hợp.

Đối với nội dung có cấu trúc, hãy chia ở cấp đoạn hoặc mục thay vì cắt ký tự:

1. Phân tích tài liệu thành các đoạn, heading, bảng và code block.
2. Gom các phần liên tiếp sao cho tổng độ dài nằm dưới ngưỡng ứng dụng.
3. Lặp lại tiêu đề hoặc tên mục ở đầu chunk tiếp theo khi cần.
4. Với code block dài, chia theo dòng và mở/đóng code fence trong từng message.
5. Với bảng dài, lặp lại hàng tiêu đề ở mỗi phần.
6. Giữ nguyên URL và mã tham chiếu; nếu một URL quá dài, gửi liên kết rút gọn do hệ thống nội bộ quản lý.

Nếu không thể chia mà vẫn giữ cấu trúc, đính kèm file hoặc liên kết tới bản đầy đủ và gửi phần tóm tắt trong Slack.

## 10. Dùng file hoặc liên kết cho nội dung rất dài

Slack message phù hợp để thông báo và hướng người nhận tới nội dung cần xử lý. Nó không phải nơi lưu toàn bộ log hoặc báo cáo lớn. Với nội dung dài:

- Lưu báo cáo trong hệ thống tài liệu hoặc log có xác thực.
- Dùng cơ chế upload file Slack được hỗ trợ hiện hành nếu người nhận cần xem file ngay trong workspace.
- Gửi message tóm tắt kèm tên file, thời điểm tạo và liên kết tới nguồn đầy đủ.
- Đặt thời hạn lưu và quyền truy cập cho file hoặc liên kết.
- Không upload secret, token, dữ liệu cá nhân hoặc log chưa được làm sạch.

Khi dùng Slack file upload, kiểm tra phương thức upload hiện hành và scope cần thiết của Slack app. Không dựa vào hướng dẫn cũ nếu quy trình API đã thay đổi. Nếu file được lưu ngoài Slack, xác nhận người nhận có quyền truy cập trước khi gửi liên kết.

## 11. Retry và xử lý khi chỉ gửi được một phần

Khi chia thông báo thành nhiều message, có thể một số phần đã gửi thành công còn phần sau thất bại. Không gửi lại toàn bộ từ đầu một cách mù quáng vì sẽ tạo nội dung trùng.

Lưu trạng thái theo từng phần:

| Trường | Ý nghĩa |
|---|---|
| **eventId** | Sự kiện nghiệp vụ gốc |
| **rootTs** | Timestamp message gốc của thread |
| **partIndex** | Số thứ tự phần |
| **partCount** | Tổng số phần |
| **status** | pending, sent, retrying hoặc failed |
| **attempts** | Số lần đã thử gửi |

Mỗi phần cần một khóa idempotency nội bộ, ví dụ event ID cộng với số thứ tự phần. Trước khi retry, kiểm tra trạng thái phần đó. Slack có thể đã nhận message dù ứng dụng timeout trước khi nhận response, nên trạng thái timeout cần được coi là chưa xác định và có thể cần đối soát.

Khi nhận HTTP 429, tôn trọng **Retry-After**. Với lỗi kết nối hoặc HTTP 5xx, dùng exponential backoff có jitter và giới hạn số lần thử. Với lỗi payload hoặc thiếu scope, dừng retry và sửa nguyên nhân. Không gửi phần sau khi phần trước chưa được xác nhận nếu nội dung cần đọc theo thứ tự.

## 12. Kiểm thử giới hạn và nội dung bị cắt

Kiểm thử bằng mock client hoặc HTTP server giả lập trước khi gửi tới workspace thử nghiệm:

1. Text ngắn gửi thành công và giữ nguyên nội dung.
2. Text gần ngưỡng ứng dụng được chia thành số phần dự kiến.
3. Text vượt ngưỡng Slack được chia hoặc chuyển thành file/link trước khi gửi.
4. Section text không vượt giới hạn riêng của block.
5. Header và field nằm trong giới hạn tương ứng.
6. Tiếng Việt có dấu và emoji không bị tách thành ký tự lỗi.
7. Chunk giữ nguyên nội dung và thứ tự sau khi ghép lại.
8. Prefix phần không làm tổng độ dài vượt ngưỡng đã đặt.
9. Lỗi ở một phần không khiến các phần đã gửi bị gửi lại.
10. HTTP 429, timeout và HTTP 5xx được xử lý theo chính sách retry.
11. Message có Block Kit vẫn có text dự phòng hữu ích.
12. Log không chứa nội dung nhạy cảm hoặc token.

Với hàm chia chuỗi, kiểm tra tính chất quan trọng: nối tất cả chunk theo thứ tự phải khôi phục chính xác chuỗi đầu vào; mỗi chunk phải nằm trong giới hạn code point đã cấu hình; không có ký tự bị mất hoặc lặp. Thử với chuỗi không có dấu cách, nhiều dòng, emoji và tiếng Việt.

## 13. Checklist trước khi gửi thông báo dài

- [ ] Đã tóm tắt nội dung và xác định thông tin người nhận cần hành động.
- [ ] Text cấp message nằm dưới ngưỡng ứng dụng và thấp hơn giới hạn Slack.
- [ ] Từng trường Block Kit tuân thủ giới hạn riêng.
- [ ] Nội dung được chia ở ranh giới đoạn, dòng hoặc mục phù hợp.
- [ ] Chunk có số thứ tự, event ID và ngữ cảnh cần thiết.
- [ ] Các phần liên quan được gửi trong cùng thread khi phù hợp.
- [ ] Timestamp gốc được lưu trước khi gửi thread reply.
- [ ] Có trạng thái và retry riêng cho từng phần.
- [ ] Log dài được lưu thành file hoặc liên kết có kiểm soát truy cập.
- [ ] Đã kiểm thử Unicode, thứ tự, lỗi một phần và nội dung bị cắt.

Thiết kế thông báo dài tốt bắt đầu từ việc giữ message chính ngắn và dễ hành động. Khi cần nhiều chi tiết, chia theo cấu trúc, gắn nhãn từng phần và theo dõi trạng thái gửi để người nhận không bỏ lỡ nội dung hoặc nhận bản sao ngoài ý muốn.
