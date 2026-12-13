# Slack, SlackConfig và phạm vi tái sử dụng đối tượng

Khi tích hợp Slack vào ứng dụng Java/Spring, cần tổ chức các đối tượng SDK theo vòng đời phù hợp. Một request gửi thông báo chỉ tồn tại trong một lần gọi, nhưng cấu hình HTTP, kết nối mạng và client gắn với bot token thường được dùng lặp lại trong suốt thời gian ứng dụng chạy.

Java Slack SDK cung cấp lớp **Slack** làm điểm khởi tạo client, **SlackConfig** để điều chỉnh cấu hình dùng chung và **MethodsClient** để gọi Slack Web API bằng một credential cụ thể. Hiểu đúng vai trò và phạm vi tái sử dụng của từng đối tượng giúp tránh tạo quá nhiều kết nối, tránh trộn token giữa workspace và giữ cấu hình nhất quán trong ứng dụng Spring.

## 1. Các thành phần chính của Java Slack SDK

Một tích hợp thông báo thường làm việc với các đối tượng sau:

| Thành phần | Vai trò | Vòng đời nên dùng |
|---|---|---|
| **Slack** | Điểm truy cập chính để khởi tạo các client của SDK | Một instance dùng chung cho cấu hình của ứng dụng |
| **SlackConfig** | Cấu hình endpoint, HTTP transport và hành vi của SDK | Khởi tạo khi ứng dụng khởi động, sau đó giữ ổn định |
| **MethodsClient** | Client gọi Web API bằng token đã cung cấp | Tái sử dụng theo từng token/workspace |
| Request object hoặc request builder | Mô tả tham số của một API call | Tạo mới cho mỗi lần gọi |
| Response object | Kết quả của một API call | Xử lý trong phạm vi lần gọi đó |
| Token | Credential xác định principal và quyền API | Lấy từ secret store; không ghi log hoặc chia sẻ tùy tiện |

**Slack** không phải là bot user và cũng không phải token. Đây là lớp façade của SDK. Khi cần gọi API, ứng dụng lấy **MethodsClient** từ instance Slack và truyền bot token tương ứng.

**SlackConfig** mô tả cách SDK hoạt động ở cấp client, chẳng hạn cấu hình HTTP hoặc endpoint. Nó không thay thế OAuth scopes, không cấp quyền cho bot và không biến một user token thành bot token.

**MethodsClient** đại diện cho khả năng gọi Web API bằng credential cụ thể. Nếu hai workspace dùng hai bot token khác nhau, cần giữ hai client tách biệt để request không đi nhầm workspace.

## 2. Khởi tạo dependency và Slack instance

Với Maven, ứng dụng có thể thêm module client của Java Slack SDK:

~~~xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>1.x.y</version>
</dependency>
~~~

Quản lý phiên bản SDK tập trung trong Maven property hoặc dependency management để các module dùng cùng phiên bản tương thích. Không khai báo nhiều phiên bản khác nhau cho các module Slack trong cùng ứng dụng.

Tạo instance Slack một lần trong cấu hình ứng dụng. Ví dụ:

~~~java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackSdkConfiguration {

    @Bean
    public Slack slack() {
        SlackConfig config = new SlackConfig();

        // Tắt pretty response logging trong môi trường ứng dụng.
        config.setPrettyResponseLoggingEnabled(false);

        return Slack.getInstance(config);
    }
}
~~~

Ví dụ sử dụng API cấu hình của Java Slack SDK. Các tùy chọn có sẵn và cách cấu hình HTTP transport có thể khác theo phiên bản SDK đang dùng; hãy đối chiếu API của đúng phiên bản trong dependency management.

Trong ứng dụng Spring, bean mặc định có scope singleton. Nhờ đó, các service có thể dùng chung Slack instance thay vì tự tạo instance trong từng method hoặc từng request HTTP đến ứng dụng.

Không nên gọi **Slack.getInstance()** liên tục trong mỗi lần gửi thông báo. Việc tạo client mới theo từng request có thể làm tăng số đối tượng HTTP, giảm hiệu quả connection pooling và khiến cấu hình bị phân tán.

## 3. SlackConfig quản lý cấu hình dùng chung

**SlackConfig** là nơi điều chỉnh hành vi của SDK và lớp giao tiếp HTTP. Các nhóm cấu hình có thể gặp gồm:

- Endpoint của Slack Web API và các dịch vụ liên quan.
- HTTP client hoặc transport mà SDK sử dụng.
- Timeout và cấu hình kết nối.
- Proxy hoặc môi trường mạng đặc thù.
- Hành vi ghi log response và xử lý dữ liệu response.
- Các tùy chọn tương thích hoặc retry được phiên bản SDK hỗ trợ.

Không phải mọi phiên bản SDK đều có cùng tên setter hoặc cùng danh sách tùy chọn. Khi cần thay đổi một thiết lập cụ thể, kiểm tra Javadoc/API của phiên bản đang được khóa trong dự án.

Một số nguyên tắc khi cấu hình:

1. Khởi tạo cấu hình một lần ở giai đoạn startup.
2. Đọc các giá trị môi trường từ cấu hình Spring hoặc secret/config provider.
3. Không sửa đối tượng cấu hình dùng chung trong lúc các request đang chạy.
4. Chỉ thay endpoint khi có nhu cầu rõ ràng, chẳng hạn môi trường test hoặc proxy được tổ chức phê duyệt.
5. Tắt log chi tiết có thể làm lộ nội dung message, metadata hoặc thông tin nhạy cảm trong production.

**SlackConfig không phải nơi lưu bot token.** Token nên được quản lý riêng và chỉ được truyền vào client cần xác thực. Cách tách này giúp dùng chung cấu hình transport mà vẫn giữ credential theo từng workspace.

## 4. Tạo và tái sử dụng MethodsClient

Sau khi có Slack instance, lấy MethodsClient bằng token:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
public MethodsClient slackMethods(
        Slack slack,
        @Value("${slack.bot-token}") String botToken
) {
    return slack.methods(botToken);
}
~~~

Với một workspace và một bot token cố định, bean MethodsClient có thể được tái sử dụng bởi các service gửi thông báo. Không cần tạo MethodsClient mới cho từng lần gọi chat.postMessage, conversations.open hoặc conversations.replies.

Ví dụ cấu hình Spring Boot:

~~~yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
~~~

Biến môi trường SLACK_BOT_TOKEN cần được cấp từ secret manager hoặc cơ chế quản lý bí mật của môi trường chạy. Không đặt token thật trong application.yml được commit vào Git.

Có thể dùng service nhận MethodsClient qua constructor:

~~~java
import com.slack.api.methods.MethodsClient;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;

    public SlackNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public void send(String channelId, String text) throws Exception {
        var response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }
    }
}
~~~

Request builder được tạo trong mỗi lần gọi. Response là kết quả riêng của lần gọi đó. Cách tổ chức này cho phép nhiều service dùng chung client mà vẫn giữ tham số từng request độc lập.

## 5. Phạm vi tái sử dụng của từng đối tượng

Điểm quan trọng là phân biệt đối tượng có thể chia sẻ lâu dài với đối tượng chỉ thuộc một lần gọi.

| Đối tượng | Có nên tái sử dụng? | Lý do |
|---|---|---|
| Slack instance | Có | Giữ cấu hình SDK và transport dùng chung |
| SlackConfig | Có, sau khi khởi tạo | Là cấu hình chung; không nên thay đổi động trong lúc gửi |
| MethodsClient | Có, theo token | Tránh khởi tạo client lặp lại; credential được gắn với client |
| Request builder | Không | Tham số cần được tạo riêng cho từng API call |
| Response object | Không cần lưu dùng chung | Đại diện kết quả của một request |
| Nội dung message | Có thể tái sử dụng dữ liệu nguồn | Nhưng payload cuối cùng cần được dựng theo từng sự kiện |
| Bot token | Chỉ giữ trong phạm vi quản lý secret/client | Không chia sẻ qua log hoặc đầu vào không tin cậy |

Ví dụ không nên tạo client mới trong mỗi lần gửi:

~~~java
public void sendBad(String token, String channelId, String text)
        throws Exception {

    Slack slack = Slack.getInstance();
    MethodsClient methods = slack.methods(token);

    methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text)
    );
}
~~~

Cách này làm vòng đời client phụ thuộc vào tần suất gửi thông báo. Khi lưu lượng tăng, ứng dụng có thể tạo nhiều client và gây khó khăn cho việc kiểm soát cấu hình, kết nối và credential.

Thay vào đó, inject MethodsClient đã được cấu hình:

~~~java
public class SlackAlertService {
    private final MethodsClient methods;

    public SlackAlertService(MethodsClient methods) {
        this.methods = methods;
    }

    public void sendAlert(String channelId, String text) throws Exception {
        var response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(response.getError());
        }
    }
}
~~~

Không giữ request builder hoặc mutable payload dùng chung giữa nhiều thread. Hãy dựng request mới cho từng lần gửi để dữ liệu của hai cảnh báo không ghi đè lên nhau.

## 6. Tách client theo workspace và bot token

Một ứng dụng SaaS hoặc nền tảng đa tenant có thể gửi thông báo đến nhiều Slack workspace. Mỗi lần cài đặt app có thể cấp một bot token khác nhau, gắn với workspace và bot user riêng.

Không dùng một MethodsClient cho tất cả workspace nếu các workspace có token khác nhau. Nên quản lý client theo định danh cài đặt đã được xác thực:

~~~text
Slack SDK configuration
        |
        v
Shared Slack instance
        |
        +-- Installation A -> MethodsClient A -> Bot token A
        |
        +-- Installation B -> MethodsClient B -> Bot token B
        |
        +-- Installation C -> MethodsClient C -> Bot token C
~~~

Ví dụ mô hình registry đơn giản:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class SlackMethodsClientRegistry {
    private final Slack slack;
    private final ConcurrentMap<String, MethodsClient> clients =
        new ConcurrentHashMap<>();

    public SlackMethodsClientRegistry(Slack slack) {
        this.slack = slack;
    }

    public MethodsClient getForInstallation(
            String installationId,
            String botToken
    ) {
        return clients.computeIfAbsent(
            installationId,
            ignored -> slack.methods(botToken)
        );
    }

    public void evict(String installationId) {
        clients.remove(installationId);
    }
}
~~~

Đây là ví dụ minh họa cho registry theo installation ID. Trong ứng dụng thật, token phải được lấy từ kho credential đã xác thực theo installation ID; không nhận token tùy ý từ request của người dùng. Cần xử lý vòng đời khi app bị gỡ, token bị thu hồi hoặc token được xoay vòng.

Không dùng token làm cache key nếu không cần thiết, vì key có thể xuất hiện trong dump hoặc công cụ giám sát. Dùng installation ID hoặc workspace/install identifier đã được kiểm soát và bảo vệ giá trị token.

Nếu token thay đổi, client cũ vẫn có thể giữ token cũ. Sau khi cập nhật secret, cần thay thế hoặc loại bỏ client tương ứng để request tiếp theo dùng credential mới. Không thay đổi credential của một client đang được nhiều request sử dụng nếu SDK không hỗ trợ thao tác đó an toàn.

## 7. Quản lý HTTP transport và kết nối

Slack SDK dùng HTTP transport để gọi API. Việc tái sử dụng cấu hình và client giúp tận dụng connection pooling, giảm chi phí thiết lập kết nối và giữ timeout nhất quán.

Khi tùy chỉnh HTTP client:

- Dùng một transport có vòng đời dài theo cấu hình SDK.
- Không tạo HTTP client mới trong mỗi lần gửi.
- Đặt timeout kết nối và timeout đọc phù hợp với SLA của ứng dụng.
- Cấu hình proxy theo môi trường nếu hệ thống yêu cầu.
- Đảm bảo transport được quản lý và đóng đúng cách khi ứng dụng dừng, theo hướng dẫn của SDK/HTTP client đang sử dụng.
- Không thay đổi endpoint Slack sang URL không tin cậy do request bên ngoài cung cấp.

Nếu ứng dụng dùng nhiều loại tích hợp, ví dụ Web API và Incoming Webhooks, hãy tách rõ client và credential cho từng cơ chế. MethodsClient dùng bot token để gọi Web API; Incoming Webhook gửi HTTP POST tới URL webhook được cấp. Không truyền webhook URL vào MethodsClient hoặc dùng bot token thay cho webhook URL.

## 8. Xử lý lỗi và retry tại tầng service

Việc tái sử dụng MethodsClient không loại bỏ yêu cầu xử lý lỗi. Mỗi lần gọi API vẫn cần kiểm tra response:

~~~java
var response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(text)
);

if (!response.isOk()) {
    String error = response.getError();

    // Phân loại lỗi theo chính sách ứng dụng.
    // Không log token hoặc toàn bộ credential-bearing request.
    throw new IllegalStateException(
        "Slack message was not accepted: " + error
    );
}
~~~

Nên phân loại các lỗi phổ biến:

| Lỗi | Hướng xử lý |
|---|---|
| missing_scope | Kiểm tra OAuth scope, cài đặt lại app nếu cần |
| not_in_channel | Kiểm tra bot membership và channel đích |
| channel_not_found | Kiểm tra workspace, channel ID và quyền truy cập |
| invalid_auth hoặc token_revoked | Kiểm tra secret và vòng đời token |
| ratelimited / HTTP 429 | Tôn trọng Retry-After và điều tiết hàng đợi |
| HTTP 5xx | Retry có giới hạn với backoff và jitter |
| Timeout không rõ kết quả | Đối soát trước khi gửi lại để giảm nguy cơ message trùng |

Không đặt một vòng retry vô hạn bên trong mọi service method. Chính sách retry nên được quản lý tập trung ở tầng gửi thông báo hoặc hàng đợi để tránh nhiều lớp cùng retry và nhân số request.

Nếu phiên bản SDK có tùy chọn retry rate limit, hãy xác định rõ SDK đang tự retry hay ứng dụng tự retry. Tránh bật đồng thời nhiều cơ chế mà không hiểu tổng số lần thử. Khi Slack trả Retry-After, thời điểm thử lại phải tuân theo giới hạn Slack.

## 9. Cấu hình log và bảo vệ credential

Thông tin chẩn đoán hữu ích gồm API method, workspace/install ID, channel ID, correlation ID, HTTP status và mã lỗi Slack. Những dữ liệu này giúp tìm nguyên nhân mà không cần ghi token.

Không log:

- Bot token hoặc user token.
- Incoming Webhook URL.
- Signing Secret.
- Authorization header.
- Payload có dữ liệu cá nhân hoặc nội dung nhạy cảm không cần thiết.

Không bật pretty response logging trong production nếu chưa đánh giá dữ liệu mà SDK có thể ghi. Log request/response đầy đủ có thể chứa nội dung thông báo, thông tin user hoặc dữ liệu nghiệp vụ.

Nên dùng một lớp wrapper hoặc service gateway để tập trung việc log đã làm sạch, phân loại lỗi và retry. Các service nghiệp vụ chỉ gọi phương thức gửi và nhận kết quả phù hợp, không tự ghi credential hoặc tự triển khai chính sách retry khác nhau.

## 10. Kiểm thử vòng đời và tái sử dụng client

Có thể kiểm thử ở ba cấp:

**Unit test:** mock gateway hoặc MethodsClient wrapper để xác nhận service tạo request với đúng channel, nội dung và xử lý response lỗi. Không cần gọi Slack thật trong unit test.

**Spring context test:** xác nhận cấu hình tạo đúng số bean Slack và MethodsClient theo mô hình workspace đã chọn. Với một installation, client nên được quản lý như bean dùng chung.

**Integration test:** dùng Slack app và workspace thử nghiệm để gọi auth.test, gửi một message thử nghiệm và xác nhận danh tính bot. Không chạy test gửi tin vào channel production.

Các trường hợp nên kiểm tra:

1. Nhiều service gọi gửi đồng thời nhưng không chia sẻ request builder.
2. Một Slack instance được tái sử dụng qua nhiều lần gọi.
3. MethodsClient luôn dùng đúng bot token của installation tương ứng.
4. Token bị thu hồi được phân loại thành lỗi xác thực.
5. Khi token được xoay vòng, client cũ được thay thế.
6. HTTP timeout và rate limit không tạo vòng retry vô hạn.
7. Log không chứa token hoặc webhook URL.
8. Ứng dụng dừng đúng cách và giải phóng tài nguyên HTTP theo cấu hình transport.

## 11. Các lỗi thiết kế thường gặp

| Cách làm | Hệ quả | Cách sửa |
|---|---|---|
| Gọi Slack.getInstance() trong mỗi request | Khởi tạo và cấu hình bị phân tán | Tạo Slack bean dùng chung |
| Tạo MethodsClient mới cho từng message | Tăng số client và khó quản lý vòng đời | Tái sử dụng client theo token |
| Dùng một MethodsClient cho nhiều workspace | Request có thể dùng nhầm credential | Tách client theo installation |
| Dùng chung request builder giữa các thread | Tham số request có thể bị ghi đè | Tạo builder mới cho từng API call |
| Thay đổi SlackConfig trong lúc gửi | Hành vi client không nhất quán | Cấu hình một lần khi startup |
| Ghi token vào log để debug | Credential có thể bị lộ | Log ID cài đặt và mã lỗi đã làm sạch |
| Cập nhật secret nhưng giữ client token cũ | Request vẫn dùng credential cũ | Evict/recreate client theo installation |
| Retry ở nhiều tầng | Số request tăng ngoài dự kiến | Tập trung chính sách retry tại một tầng |

## 12. Nguyên tắc triển khai trong Java/Spring

Trong ứng dụng một workspace, tạo một **Slack** bean, cấu hình **SlackConfig** một lần và tạo một **MethodsClient** từ bot token được inject an toàn. Các service nghiệp vụ nhận client qua constructor injection và tạo request builder riêng cho từng lần gọi.

Trong ứng dụng nhiều workspace, có thể chia sẻ Slack instance và cấu hình transport, nhưng cần tách MethodsClient theo installation/token. Khi app bị gỡ hoặc token bị thu hồi/xoay vòng, cập nhật registry và loại bỏ client cũ theo vòng đời đã định nghĩa.

Giữ cấu hình SDK ổn định, quản lý token riêng, tái sử dụng client phù hợp và kiểm tra response của mọi API call. Cách tổ chức này làm cho tích hợp Slack dễ kiểm thử, kiểm soát credential tốt hơn và giảm chi phí tạo kết nối khi hệ thống gửi nhiều thông báo.

## 13. Tài liệu tham khảo chính thức

- [Java Slack SDK](https://slack.dev/java-slack-sdk/)
- [Java Slack SDK API documentation](https://javadoc.io/doc/com.slack.api/slack-api-client/latest/index.html)
- [Slack Web API methods](https://docs.slack.dev/reference/methods/)
- [Slack API authentication](https://docs.slack.dev/authentication/)
