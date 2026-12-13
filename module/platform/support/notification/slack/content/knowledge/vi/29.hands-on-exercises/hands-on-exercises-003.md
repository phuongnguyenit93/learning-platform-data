# Tạo thông báo Block Kit có nội dung dễ đọc và fallback phù hợp

Trong bài thực hành này, bạn sẽ xây dựng một thông báo incident cho Slack bằng Java Slack SDK và Block Kit. Người đọc channel cần nhìn thấy tiêu đề, mức độ nghiêm trọng, dịch vụ, trạng thái và hướng xử lý theo thứ tự rõ ràng. Đồng thời, message cần có top-level fallback text chứa những thông tin cốt lõi để notification preview và công nghệ hỗ trợ vẫn truyền đạt được nội dung quan trọng.

Bài tập thuộc module SUPPORT_NOTIFICATION_SLACK: xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Phạm vi thực hành ở đây tập trung vào thiết kế nội dung và gửi một Block Kit message bằng Web API. Bạn sẽ kiểm tra cả phần hiển thị lẫn fallback, sau đó xác minh response của Slack.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Chọn cấu trúc Block Kit phù hợp cho một cảnh báo vận hành.
- Sắp xếp thông tin theo thứ tự giúp người trực hiểu nhanh vấn đề.
- Dùng `header`, `section`, `fields`, `divider` và `context` đúng mục đích.
- Viết top-level `text` làm fallback ngắn gọn nhưng đủ thông tin.
- Phân biệt nội dung hiển thị trong blocks với nội dung fallback.
- Dùng Java Slack SDK để gọi `chat.postMessage`.
- Kiểm tra `ok`, `channel` và `ts` trong response.
- Kiểm thử nội dung mà không cần gửi message thật vào Slack.
- Tránh đưa token, dữ liệu nhạy cảm hoặc nội dung không tin cậy vào message.

## 2. Tình huống thực hành

Ứng dụng Spring phát hiện dịch vụ checkout đang trả về nhiều lỗi HTTP 5xx sau một lần triển khai. Hệ thống cần gửi cảnh báo vào channel vận hành để người trực có thể xác định incident và mở runbook.

Dữ liệu đầu vào của bài tập:

| Trường | Giá trị mẫu |
|---|---|
| Incident | INC-4821 |
| Tiêu đề | Checkout API trả lỗi 5xx |
| Dịch vụ | checkout-api |
| Môi trường | PRODUCTION |
| Mức độ | SEV-2 |
| Trạng thái | Đang điều tra |
| Tóm tắt | Tỷ lệ lỗi 5xx tăng sau bản triển khai mới; một số yêu cầu thanh toán không hoàn tất. |
| Thời điểm | 13/12/2026 19:20 ICT |
| Nguồn | deployment-monitor |
| Runbook | https://runbooks.example.test/incidents/INC-4821 |

Các giá trị trên là dữ liệu minh họa. Trong ứng dụng thật, incident ID, trạng thái và thời điểm được lấy từ domain event hoặc incident service. Runbook URL phải đến từ cấu hình đáng tin cậy.

Người nhận cần trả lời được năm câu hỏi ngay khi nhìn message:

1. Sự cố nào đang xảy ra?
2. Dịch vụ và môi trường nào bị ảnh hưởng?
3. Mức độ nghiêm trọng và trạng thái hiện tại là gì?
4. Sự cố bắt đầu hoặc được phát hiện lúc nào?
5. Mở tài liệu hướng dẫn xử lý ở đâu?

## 3. Thiết kế bố cục trước khi viết code

Block Kit cho phép ghép nhiều block. Với cảnh báo này, dùng bố cục theo thứ tự:

1. Header nhận diện đây là cảnh báo production.
2. Section hiển thị incident ID và tiêu đề.
3. Section hiển thị phần tóm tắt.
4. Section fields trình bày dịch vụ, môi trường, mức độ, trạng thái và thời điểm.
5. Divider phân cách nội dung chính với metadata.
6. Context hiển thị nguồn phát hiện và liên kết runbook.

Sơ đồ bố cục:

~~~text
┌──────────────────────────────────────────┐
│ CẢNH BÁO PRODUCTION                      │  header
├──────────────────────────────────────────┤
│ INC-4821 — Checkout API trả lỗi 5xx      │  section
│ Tỷ lệ lỗi 5xx tăng sau bản triển khai... │  section
├──────────────────────┬───────────────────┤
│ Dịch vụ              │ Môi trường         │
│ checkout-api         │ PRODUCTION         │
│ Mức độ               │ Trạng thái         │  fields
│ SEV-2                │ Đang điều tra      │
│ Thời điểm                                 │
│ 13/12/2026 19:20 ICT                      │
├──────────────────────────────────────────┤
│ Nguồn: deployment-monitor                │  divider + context
│ Runbook: Mở runbook                      │
└──────────────────────────────────────────┘
~~~

Không đưa mọi dữ liệu vào một đoạn Markdown dài. Header giúp nhận diện loại thông báo; section tập trung vào nội dung; fields giúp so sánh các thuộc tính; context chứa metadata phụ trợ.

Block Kit có giới hạn số lượng và độ dài nội dung. Một message có tối đa 50 blocks. Section text có giới hạn 3.000 ký tự; mỗi section có tối đa 10 fields và mỗi field có giới hạn riêng. Hãy giữ cảnh báo ngắn và đẩy hướng dẫn dài sang runbook.

## 4. Hiểu vai trò của top-level fallback text

Khi gửi message có Block Kit, request vẫn có thể có trường top-level `text`. Trong bài này, `text` là fallback mô tả nội dung cốt lõi của cảnh báo.

Fallback cần:

- Tự hiểu được khi chỉ nhìn notification preview.
- Nêu môi trường và mức độ nghiêm trọng.
- Có incident ID và dịch vụ bị ảnh hưởng.
- Tóm tắt ngắn vấn đề và trạng thái.
- Có thời điểm và đường dẫn runbook khi phù hợp.
- Không chỉ ghi “Có cảnh báo mới” hoặc “Xem blocks bên dưới”.

Ví dụ fallback:

~~~text
[PRODUCTION][SEV-2] INC-4821 — Checkout API trả lỗi 5xx.
Dịch vụ: checkout-api. Trạng thái: Đang điều tra.
Tỷ lệ lỗi 5xx tăng sau bản triển khai mới; một số yêu cầu thanh toán không hoàn tất.
Thời điểm: 13/12/2026 19:20 ICT.
Runbook: https://runbooks.example.test/incidents/INC-4821
~~~

Fallback không cần sao chép toàn bộ bố cục. Nó cần giữ lại các dữ kiện quan trọng để người nhận hiểu cảnh báo mà không phụ thuộc vào cách render blocks.

**Lưu ý về khả năng tiếp cận:** khi message có top-level `text`, screen reader trong Slack mặc định dùng trường này thay vì đọc từng block bên trong. Vì vậy, nếu bạn cung cấp fallback, hãy bảo đảm trường đó chứa đầy đủ thông tin thiết yếu. Nếu muốn screen reader đọc trực tiếp cấu trúc blocks, Slack khuyến nghị cân nhắc bỏ top-level `text`; khi đó cần kiểm tra kỹ cách Slack tạo nội dung thay thế. Bài tập này chọn fallback tường minh và đưa các dữ kiện quan trọng vào fallback.

Không gọi fallback là read receipt hoặc bằng chứng người dùng đã đọc. Nó chỉ là nội dung thay thế cho message có cấu trúc.

## 5. Chuẩn bị project Java/Spring

Đảm bảo project có dependency Slack SDK Java (artifact `com.slack.api:slack-api-client`) và dependency test như JUnit 5, AssertJ. Dùng phiên bản đã được dự án quản lý tập trung; không tự chọn một phiên bản khác chỉ cho bài tập.

Tạo các thành phần:

~~~text
notification/
  IncidentNotice.java
  SlackIncidentMessageFactory.java
  SlackIncidentNotifier.java

src/test/java/
  SlackIncidentMessageFactoryTest.java
~~~

Trách nhiệm từng lớp:

| Thành phần | Trách nhiệm |
|---|---|
| `IncidentNotice` | Dữ liệu nghiệp vụ của cảnh báo |
| `SlackIncidentMessageFactory` | Tạo blocks và fallback text |
| `SlackIncidentNotifier` | Gửi request bằng Slack Web API, kiểm tra response |
| `SlackIncidentMessageFactoryTest` | Kiểm tra nội dung, thứ tự block và fallback |

Message factory không cần Bot Token hoặc kết nối Slack. Việc tách factory giúp kiểm thử nội dung nhanh và tránh tạo side effect.

## 6. Tạo model cho incident

Tạo record chứa dữ liệu cần thiết:

~~~java
import java.net.URI;

public record IncidentNotice(
        String incidentId,
        String title,
        String summary,
        String serviceName,
        String environment,
        String severity,
        String status,
        String occurredAt,
        String source,
        URI runbookUrl) {
}
~~~

Khởi tạo dữ liệu mẫu:

~~~java
import java.net.URI;

IncidentNotice notice = new IncidentNotice(
        "INC-4821",
        "Checkout API trả lỗi 5xx",
        "Tỷ lệ lỗi 5xx tăng sau bản triển khai mới; "
                + "một số yêu cầu thanh toán không hoàn tất.",
        "checkout-api",
        "PRODUCTION",
        "SEV-2",
        "Đang điều tra",
        "13/12/2026 19:20 ICT",
        "deployment-monitor",
        URI.create(
                "https://runbooks.example.test/incidents/INC-4821")
);
~~~

Trong production, không nên để controller nhận toàn bộ object này từ request rồi gửi thẳng tới Slack. Hãy lấy dữ liệu từ domain event và repository đã xác thực. Những trường như severity, environment, destination và runbook URL nên được xác định từ server-side policy.

Nếu summary có thể chứa dữ liệu do người dùng nhập, giới hạn độ dài và loại bỏ dữ liệu bí mật trước khi đưa vào notification. Không gửi access token, email cá nhân, payment data hoặc nội dung request nhạy cảm vào channel vận hành.

## 7. Tạo Block Kit bằng Java Slack SDK

Java Slack SDK cung cấp builder cho các Block Kit model. Dùng static imports để code dễ đọc:

~~~java
import com.slack.api.model.block.LayoutBlock;

import java.util.List;

import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;
~~~

Tạo factory:

~~~java
import com.slack.api.model.block.LayoutBlock;

import java.util.List;

import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;

public class SlackIncidentMessageFactory {

    public List<LayoutBlock> blocks(IncidentNotice notice) {
        String runbookUrl = requireHttpsUrl(notice.runbookUrl());

        return asBlocks(
                header(h -> h.text(
                        plainText("Cảnh báo production"))),

                section(s -> s.text(
                        plainText(
                                notice.incidentId()
                                        + " — "
                                        + notice.title()))),

                section(s -> s.text(
                        plainText(notice.summary()))),

                section(s -> s.fields(List.of(
                        plainText("Dịch vụ\n" + notice.serviceName()),
                        plainText("Môi trường\n" + notice.environment()),
                        plainText("Mức độ\n" + notice.severity()),
                        plainText("Trạng thái\n" + notice.status()),
                        plainText("Thời điểm\n" + notice.occurredAt())
                ))),

                divider(),

                context(c -> c.elements(List.of(
                        plainText("Nguồn: " + notice.source()),
                        markdownText(
                                "Runbook: <"
                                        + runbookUrl
                                        + "|Mở runbook>")
                )))
        );
    }

    private String requireHttpsUrl(java.net.URI uri) {
        if (uri == null
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null) {
            throw new IllegalArgumentException(
                    "Runbook URL must be an absolute HTTPS URL");
        }
        return uri.toASCIIString();
    }
}
~~~

Factory tạo sáu blocks theo thứ tự đã thiết kế. Nội dung động như incident title, summary, service name và status dùng `plainText`. Cách này tránh để ký tự do nguồn bên ngoài cung cấp vô tình trở thành cú pháp Markdown hoặc mention trong Slack.

Link runbook dùng `markdownText` vì cần tạo liên kết có nhãn. URL phải đến từ cấu hình hoặc dữ liệu nội bộ đáng tin cậy; kiểm tra HTTPS là điều kiện cơ bản, còn hệ thống thật nên giới hạn host theo allowlist runbook.

### Vì sao dùng từng block?

| Block | Vai trò trong thông báo |
|---|---|
| `header` | Nhận diện nhanh loại cảnh báo |
| `section` | Trình bày incident và tóm tắt |
| `fields` | Đặt các thuộc tính cạnh nhau để quét nhanh |
| `divider` | Phân cách phần chính với metadata |
| `context` | Hiển thị nguồn và liên kết phụ trợ |

Không dùng `header` cho toàn bộ nội dung. Header nên ngắn, có ý nghĩa phân loại. Không dùng context cho severity hoặc incident ID vì đây là thông tin chính, cần dễ nhìn hơn.

## 8. Tạo fallback text riêng

Không tạo fallback bằng cách serialize toàn bộ blocks thành một chuỗi JSON. Fallback là một bản tóm tắt có chủ đích.

Bổ sung import `java.util.Locale` ở đầu file `SlackIncidentMessageFactory.java`, sau đó chèn hai method dưới đây vào bên trong class:

~~~java
public String fallbackText(IncidentNotice notice) {
    String summary = compact(notice.summary(), 220);

    return String.format(
            Locale.ROOT,
            "[%s][%s] %s — %s. "
                    + "Dịch vụ: %s. Trạng thái: %s. "
                    + "%s Thời điểm: %s. Runbook: %s",
            notice.environment(),
            notice.severity(),
            notice.incidentId(),
            notice.title(),
            notice.serviceName(),
            notice.status(),
            summary,
            notice.occurredAt(),
            requireHttpsUrl(notice.runbookUrl())
    );
}

private String compact(String value, int maxLength) {
    if (value == null || value.isBlank()) {
        return "Không có tóm tắt.";
    }

    String normalized = value.replaceAll("\\s+", " ").trim();
    if (normalized.length() <= maxLength) {
        return normalized;
    }

    return normalized.substring(0, maxLength - 3) + "...";
}
~~~

Đặt hai method `fallbackText` và `compact` bên trong cùng class `SlackIncidentMessageFactory`. Method `requireHttpsUrl` đã được định nghĩa ở phần trước.

Fallback được giới hạn summary để notification không biến thành một bản log dài. Hãy kiểm tra độ dài thực tế của text theo quy ước nội bộ; khi nội dung vượt giới hạn, lưu chi tiết trong incident system và chỉ gửi phần tóm tắt.

Nếu dùng top-level `text`, hãy bảo đảm nội dung không chứa thông tin mà người nhận channel không được phép xem. Fallback cũng được gửi tới Slack và có thể xuất hiện trong notification preview.

## 9. Gửi message bằng chat.postMessage

Sau khi tạo blocks và fallback, tạo request bằng Slack SDK:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.io.IOException;

public class SlackIncidentNotifier {

    private final MethodsClient methods;
    private final SlackIncidentMessageFactory messageFactory;

    public SlackIncidentNotifier(
            String botToken,
            SlackIncidentMessageFactory messageFactory) {
        this.methods = Slack.getInstance().methods(botToken);
        this.messageFactory = messageFactory;
    }

    public ChatPostMessageResponse send(
            String channelId,
            IncidentNotice notice)
            throws IOException, SlackApiException {

        ChatPostMessageRequest request =
                ChatPostMessageRequest.builder()
                        .channel(channelId)
                        .text(messageFactory.fallbackText(notice))
                        .mrkdwn(false)
                        .blocks(messageFactory.blocks(notice))
                        .build();

        ChatPostMessageResponse response =
                methods.chatPostMessage(request);

        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }

        return response;
    }
}
~~~

`text` chứa fallback. `mrkdwn(false)` giữ fallback ở dạng văn bản thuần; phần runbook link trong blocks vẫn dùng `markdownText` riêng. `blocks` chứa bố cục giàu thông tin.

Token được inject từ secret store hoặc cấu hình runtime được bảo vệ. Không hardcode token trong constructor call, test fixture, source code hoặc log. Trong ứng dụng Spring, nên đăng ký notifier qua dependency injection và tạo Slack client theo installation đã resolve.

`channelId` phải được resolve từ logical destination phía server, ví dụ `INCIDENT_ALERTS`, rồi ánh xạ sang channel ID đã cấu hình cho workspace tương ứng. Không lấy channel ID tùy ý từ request người dùng để gửi bằng Bot Token.

Nếu Slack trả `ok=false`, response vẫn có thể đến qua HTTP 200. Vì vậy, luôn kiểm tra `response.isOk()` và xử lý `response.getError()`. Các lỗi transport như `IOException` cần được chuyển tới delivery/retry layer; không log token hoặc toàn bộ request có thông tin nhạy cảm.

## 10. Kiểm tra response và lưu message reference

Khi `chat.postMessage` thành công, response thường có:

- `ok=true`: Slack chấp nhận thao tác đăng message.
- `channel`: channel ID mà Slack trả về.
- `ts`: timestamp định danh message.

Lưu `channel` và `ts` nếu hệ thống cần gửi follow-up vào thread, đối soát interaction hoặc cập nhật message. Không tự tạo `ts` từ đồng hồ ứng dụng.

Ví dụ:

~~~java
ChatPostMessageResponse response = notifier.send(channelId, notice);

String acceptedChannelId = response.getChannel();
String messageTs = response.getTs();

deliveryRepository.markAccepted(
        deliveryId,
        acceptedChannelId,
        messageTs);
~~~

`ACCEPTED_BY_SLACK` chỉ có nghĩa Slack đã chấp nhận thao tác đăng message. Nó không chứng minh mọi thành viên trong channel đã thấy hoặc đọc nội dung.

Với Incoming Webhooks, response thành công không cung cấp cùng message reference như Web API. Bài thực hành này dùng Web API để có thể lưu channel và timestamp.

## 11. Kiểm thử fallback và cấu trúc blocks

Message factory là code thuần, không cần Slack client. Viết unit test để bảo đảm fallback chứa các dữ kiện cốt lõi và blocks có đúng số lượng.

Ví dụ JUnit 5 và AssertJ:

~~~java
import com.slack.api.model.block.LayoutBlock;
import org.junit.jupiter.api.Test;

import java.net.URI;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class SlackIncidentMessageFactoryTest {

    private final SlackIncidentMessageFactory factory =
            new SlackIncidentMessageFactory();

    private final IncidentNotice notice =
            new IncidentNotice(
                    "INC-4821",
                    "Checkout API trả lỗi 5xx",
                    "Tỷ lệ lỗi 5xx tăng sau bản triển khai mới; "
                            + "một số yêu cầu thanh toán không hoàn tất.",
                    "checkout-api",
                    "PRODUCTION",
                    "SEV-2",
                    "Đang điều tra",
                    "13/12/2026 19:20 ICT",
                    "deployment-monitor",
                    URI.create(
                            "https://runbooks.example.test/incidents/INC-4821")
            );

    @Test
    void fallbackContainsEssentialIncidentFacts() {
        String fallback = factory.fallbackText(notice);

        assertThat(fallback)
                .contains("PRODUCTION")
                .contains("SEV-2")
                .contains("INC-4821")
                .contains("checkout-api")
                .contains("Đang điều tra")
                .contains("Tỷ lệ lỗi 5xx")
                .contains("13/12/2026 19:20 ICT")
                .contains("https://runbooks.example.test/incidents/INC-4821");
    }

    @Test
    void blocksHaveExpectedCount() {
        List<LayoutBlock> blocks = factory.blocks(notice);

        assertThat(blocks)
                .extracting(LayoutBlock::getType)
                .containsExactly(
                        "header",
                        "section",
                        "section",
                        "section",
                        "divider",
                        "context");
        assertThat(blocks).hasSizeLessThanOrEqualTo(50);
    }

    @Test
    void rejectsNonHttpsRunbookUrl() {
        IncidentNotice invalidNotice = new IncidentNotice(
                notice.incidentId(),
                notice.title(),
                notice.summary(),
                notice.serviceName(),
                notice.environment(),
                notice.severity(),
                notice.status(),
                notice.occurredAt(),
                notice.source(),
                URI.create("http://example.test/runbook")
        );

        assertThatThrownBy(() -> factory.blocks(invalidNotice))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

Nếu bạn muốn kiểm tra chính xác loại và thứ tự từng block, serialize blocks bằng JSON serializer được cấu hình tương thích với Slack SDK rồi kiểm tra các trường `type` theo thứ tự. Đừng phụ thuộc vào chuỗi JSON được format đẹp hay thứ tự property; hãy kiểm tra cấu trúc dữ liệu.

Bổ sung test cho các trường hợp:

- Summary rỗng hoặc chỉ có khoảng trắng.
- Summary dài hơn giới hạn compact.
- Runbook URL thiếu host hoặc không dùng HTTPS.
- Nội dung có ký tự `&`, `<`, `>` hoặc chuỗi giống Slack mention.
- Thiếu incident ID hoặc severity.
- Fallback không vượt quá giới hạn nội dung mà ứng dụng quy định.

Trong production, nên validate dữ liệu đầu vào trước khi tạo message để lỗi cấu hình được phát hiện trước khi gọi Slack.

## 12. Kiểm tra message trên Slack sandbox

Sau khi unit test pass, chạy một integration test có chủ đích tới workspace và channel sandbox.

Chuẩn bị:

- Slack app sandbox đã cài vào workspace thử nghiệm.
- Bot Token sandbox có scope `chat:write`.
- Bot đã được mời vào channel sandbox.
- Channel ID lấy từ cấu hình sandbox.
- Token được cấp qua secret store hoặc biến môi trường của job được bảo vệ.
- Nội dung test có nhãn `[TEST]` để người trực nhận biết.

Thực hiện gửi và xác minh:

1. Gọi notifier với `IncidentNotice` giả.
2. Kiểm tra `response.isOk()` là true.
3. Ghi nhận `channel` và `ts` từ response.
4. Mở channel sandbox và xem message hiển thị.
5. Đối chiếu tiêu đề, tóm tắt, fields và runbook link.
6. Xem notification preview để xác minh fallback đủ thông tin.
7. Nếu có screen reader hoặc công cụ accessibility, kiểm tra nội dung fallback được đọc có đầy đủ dữ kiện chính.

Không chạy integration test này với Bot Token hoặc channel production. Nếu không có sandbox credential, dừng ở unit test và HTTP mock; bài tập vẫn có thể được đánh giá về mặt tạo nội dung và request.

## 13. Các lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Slack trả `ok=false` với `channel_not_found` | Channel ID sai hoặc bot không có quyền truy cập channel | Kiểm tra workspace, channel ID và bot membership |
| Slack trả `missing_scope` | App thiếu OAuth scope cần thiết | Kiểm tra scope đã cấp và quy trình reauthorization |
| Message chỉ hiện fallback, không có blocks | Request không gửi blocks đúng định dạng hoặc payload bị thay đổi | Kiểm tra JSON request trong HTTP mock |
| Preview chỉ hiện một dòng chung chung | Fallback quá ngắn hoặc chỉ chứa câu “Có cảnh báo mới” | Bổ sung incident, severity, service và status |
| Nội dung bị format ngoài ý muốn | Dữ liệu động được đưa vào mrkdwn | Dùng `plainText` cho nội dung động |
| Runbook link không mở | URL sai hoặc không phải HTTPS | Kiểm tra URI và host allowlist |
| Message trùng sau timeout | Request có thể đã tới Slack nhưng client không nhận response | Ghi trạng thái không xác định và đối soát trước khi gửi lại |
| Test gửi nhầm channel | Destination lấy từ request hoặc cấu hình không cô lập | Resolve logical route và kiểm tra allowlist trước network call |

Không retry lỗi `missing_scope`, `channel_not_found` hoặc lỗi cấu hình như thể đó là lỗi mạng. Retry phải dựa trên phân loại lỗi và policy delivery riêng.

## 14. Tiêu chí hoàn thành bài thực hành

Bài tập được xem là hoàn thành khi:

- [ ] Model `IncidentNotice` chứa đủ dữ liệu của tình huống.
- [ ] Factory tạo đúng thứ tự sáu blocks.
- [ ] Nội dung động được đặt trong `plainText`.
- [ ] Runbook link dùng URL HTTPS đáng tin cậy.
- [ ] Fallback nêu environment, severity, incident ID, service, status, summary và thời điểm.
- [ ] Fallback tự hiểu được mà không cần nhìn blocks.
- [ ] Request dùng `chat.postMessage`, `text` và `blocks`.
- [ ] Code kiểm tra `response.isOk()`.
- [ ] Khi thành công, lưu `channel` và `ts` từ Slack response.
- [ ] Unit test không cần token Slack.
- [ ] Unit test kiểm tra fallback và cấu trúc blocks.
- [ ] Integration test chỉ chạy với Slack app/workspace/channel sandbox.
- [ ] Không có token hoặc payload nhạy cảm trong log.

## 15. Bài mở rộng

Sau khi hoàn thành phiên bản cơ bản, chọn một hoặc hai phần mở rộng:

**A. Thêm nút mở incident**

Thêm một button có URL trỏ tới incident detail trong hệ thống nội bộ. Nút URL không cần xử lý callback. URL phải đến từ cấu hình đáng tin cậy và dùng HTTPS.

**B. Gửi follow-up vào thread**

Sau khi lưu `channel` và `ts` từ response `chat.postMessage`, gửi cập nhật tiến độ bằng request tiếp theo có `thread_ts` bằng timestamp của message gốc. Giữ fallback của follow-up đủ thông tin để người nhận hiểu nội dung độc lập.

**C. Thêm acknowledgement button**

Tạo button “Tôi đã tiếp nhận”. Khi bật interactivity, callback phải xác minh Slack signature, resolve installation và actor, kiểm tra quyền nghiệp vụ, deduplicate interaction rồi mới lưu acknowledgement. Không coi việc message có button là bằng chứng đã có người tiếp nhận.

**D. Thêm biến thể cho webhook**

Tạo cùng một block payload cho Incoming Webhook. So sánh response contract: webhook không trả `channel` và `ts` như Web API. Không giả định có thể dùng response webhook để lưu message reference.

**E. Thêm kiểm tra chất lượng nội dung**

Tạo rule kiểm tra fallback luôn có incident ID, severity và environment; summary không vượt độ dài quy định; message không chứa token, email hoặc dữ liệu nhạy cảm. Chạy rule này trước khi gửi Slack.

## Tài liệu tham khảo

- [Block Kit building blocks](https://docs.slack.dev/reference/block-kit/blocks/)
- [Block Kit composition objects](https://docs.slack.dev/reference/block-kit/composition-objects/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Message formatting](https://docs.slack.dev/messaging/formatting-message-text/)
- [Accessibility in Slack messages](https://docs.slack.dev/messaging/formatting-message-text/#accessibility)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
