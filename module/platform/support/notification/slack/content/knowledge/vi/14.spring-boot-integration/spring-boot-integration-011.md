# Bolt adapter và khả năng tương thích Servlet khi bổ sung tương tác

Khi ứng dụng Java/Spring chỉ gửi thông báo Slack, Slack API Client với `MethodsClient` hoặc Incoming Webhook thường đã đủ. Khi cần nhận slash command, Events API, nút Block Kit, menu chọn, shortcut hoặc modal, ứng dụng phải tiếp nhận request từ Slack và chuyển chúng đến handler. **Bolt for Java** cung cấp lớp xử lý tương tác; **Servlet adapter** nối Bolt với HTTP Servlet container mà Spring Boot MVC đang chạy.

Điểm dễ gây lỗi khi tích hợp là khác biệt giữa hai hệ sinh thái Servlet: Spring Boot 2 sử dụng `javax.servlet`, còn Spring Boot 3 sử dụng `jakarta.servlet`. Slack Java SDK cung cấp artifact riêng cho từng namespace. Chọn nhầm adapter hoặc trộn hai namespace thường dẫn đến lỗi biên dịch, `ClassNotFoundException`, `NoClassDefFoundError` hoặc lỗi khởi tạo servlet khi chạy.

## 1. Khi nào cần Bolt và khi nào chỉ cần Slack API Client?

Hai phần của Slack Java SDK giải quyết hai nhu cầu khác nhau:

| Thành phần | Vai trò | Dùng khi |
|---|---|---|
| Slack API Client (`slack-api-client`) | Gọi Slack Web API từ ứng dụng, ví dụ `chat.postMessage`, `files.completeUploadExternal` | Ứng dụng chủ động gửi thông báo hoặc thực hiện thao tác với Slack |
| Bolt for Java (`bolt`) | Định nghĩa listener và middleware xử lý request/sự kiện đến từ Slack | Ứng dụng nhận slash command, event, action, shortcut, option request hoặc modal submission |
| Bolt Servlet adapter (`bolt-servlet` hoặc `bolt-jakarta-servlet`) | Nhận HTTP request trong Servlet container và chuyển đến Bolt `App` | Ứng dụng chạy trên Spring Boot MVC/Tomcat hoặc Servlet container tương thích |

Không cần thêm Bolt chỉ để gửi Incoming Webhook hoặc gọi `chat.postMessage`. Thêm Bolt khi có nhu cầu xử lý tương tác hoặc sự kiện đến. Một ứng dụng có thể dùng cả Bolt và Slack API Client: Bolt nhận lệnh, còn `ctx.client()` hoặc `MethodsClient` thực hiện hành động trả lời Slack.

## 2. Bolt `App` và Servlet adapter phối hợp như thế nào?

`App` là nơi đăng ký các listener nghiệp vụ. Servlet adapter cung cấp endpoint HTTP để Slack gửi payload tới ứng dụng. `SlackAppServlet` nhận request, chuyển request qua middleware của Bolt, tìm handler phù hợp và trả response tương ứng.

```mermaid
flowchart LR
    S[Slack Platform] -->|HTTPS POST| P[Spring Boot Servlet container]
    P --> R[SlackAppServlet]
    R --> M[Bolt middleware]
    M --> A[Bolt App listeners]
    A --> B[Spring service / business logic]
    A --> C[Slack Web API qua Bolt Context]
    C --> S
```

Ví dụ: người dùng chạy slash command `/support-status`. Slack gửi request đến endpoint của ứng dụng. Servlet adapter chuyển payload vào Bolt; Bolt xác minh request, tìm listener `app.command(...)`, rồi listener trả lời bằng `ctx.ack(...)`. Nếu listener cần dữ liệu từ hệ thống nội bộ, nó có thể gọi Spring service đã được inject vào bean tạo Bolt `App`.

`SlackAppServlet` không thay thế Spring MVC controller cho toàn bộ ứng dụng. Nó chỉ xử lý route Slack đã được ánh xạ. Các REST API khác vẫn có thể tiếp tục chạy qua `@RestController`.

## 3. Chọn đúng adapter theo Servlet namespace

Đây là điều kiện quan trọng nhất khi tích hợp với Spring Boot.

| Nền tảng | Servlet namespace | Slack artifact | Import servlet |
|---|---|---|---|
| Spring Boot 2.x với Servlet stack | `javax.servlet.*` | `com.slack.api:bolt-servlet` | `com.slack.api.bolt.servlet.SlackAppServlet` và `javax.servlet.annotation.WebServlet` |
| Spring Boot 3.x với Servlet stack | `jakarta.servlet.*` | `com.slack.api:bolt-jakarta-servlet` | `com.slack.api.bolt.jakarta_servlet.SlackAppServlet` và `jakarta.servlet.annotation.WebServlet` |

Spring Boot 3 chuyển sang Jakarta EE APIs. Đây là thay đổi namespace ở cấp package; hai loại class không tương thích nhị phân dù tên class và chức năng tương tự. Không import `javax.servlet.*` vào ứng dụng Boot 3 và không thêm adapter Jakarta vào ứng dụng Boot 2 dùng Servlet API cũ.

`SlackAppServlet` yêu cầu Servlet runtime. Nếu dự án chỉ dùng `spring-boot-starter-webflux` với Reactor Netty, không có Servlet container để đăng ký adapter này. Khi đó, hãy chọn một adapter Bolt phù hợp với framework đang chạy, tự xây lớp chuyển đổi HTTP sang Bolt theo hợp đồng của SDK, hoặc triển khai Bolt ở một service Servlet riêng. Không thêm `bolt-jakarta-servlet` vào WebFlux rồi kỳ vọng Spring tự tạo Servlet container.

### Ví dụ dependency cho Spring Boot 3

Với Spring Boot 3, dùng `spring-boot-starter-web` và artifact Jakarta:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>bolt-jakarta-servlet</artifactId>
    <version>${slack-java-sdk.version}</version>
</dependency>
```

### Ví dụ dependency cho Spring Boot 2

Với Spring Boot 2, dùng Servlet adapter cũ:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>bolt-servlet</artifactId>
    <version>${slack-java-sdk.version}</version>
</dependency>
```

`slack-java-sdk.version` là property quản lý tập trung trong Maven. Hãy chọn một phiên bản Slack Java SDK tương thích với JDK, Spring Boot và Servlet API của ứng dụng, rồi dùng cùng phiên bản cho tất cả artifact `com.slack.api` đang khai báo. Không copy một số dependency từ ví dụ cũ và một số dependency từ phiên bản mới vào cùng build.

### Kiểm tra dependency tree

Khi gặp lỗi namespace, kiểm tra dependency tree để tìm adapter hoặc Servlet API bị kéo vào ngoài ý muốn:

```bash
mvn dependency:tree -Dincludes=com.slack.api,javax.servlet,jakarta.servlet
```

Với Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Tìm dấu hiệu ứng dụng có đồng thời adapter `bolt-servlet` và `bolt-jakarta-servlet`, hoặc có dependency Servlet API không khớp với container. Giữ một nhánh tương thích cho một runtime.

## 4. Tạo Bolt `App` dưới dạng Spring bean

Spring Boot quản lý dependency injection và vòng đời bean. Tạo `App` trong một class `@Configuration`, sau đó đăng ký các listener cần thiết. Có thể inject service nghiệp vụ trực tiếp vào method tạo bean.

Ví dụ:

```java
package com.example.notification.slack;

import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackBoltConfiguration {

    @Bean
    public App slackBoltApp(
            SupportStatusService supportStatusService,
            SlackProperties properties) {

        AppConfig config = new AppConfig();
        config.setSingleTeamBotToken(properties.botToken());
        config.setSigningSecret(properties.signingSecret());

        App app = new App(config);

        app.command("/support-status", (req, ctx) -> {
            String status = supportStatusService.currentSummary();
            return ctx.ack(status);
        });

        return app;
    }
}
```

`SlackProperties` và `SupportStatusService` là các class do ứng dụng định nghĩa. `botToken` và `signingSecret` phải được nạp từ cấu hình bí mật. Ví dụ dùng `setSingleTeamBotToken` cho app cài trong một workspace cố định. Nếu app phục vụ nhiều workspace, không gắn một bot token toàn cục; hãy cấu hình OAuth installation store và cơ chế authorization phù hợp.

Bolt `App` bật các middleware quan trọng theo mặc định, trong đó có `RequestVerification` để xác minh chữ ký request HTTP, middleware authorization và cơ chế bỏ qua event do chính bot tạo ra. Không tắt request verification chỉ để làm cho request thử nghiệm đi qua.

## 5. Đăng ký `SlackAppServlet` cho Spring Boot 3

Với Spring Boot 3, import class Jakarta của Slack SDK và annotation Jakarta Servlet:

```java
package com.example.notification.slack;

import com.slack.api.bolt.App;
import com.slack.api.bolt.jakarta_servlet.SlackAppServlet;
import jakarta.servlet.annotation.WebServlet;

@WebServlet("/slack/events")
public class SlackEventsServlet extends SlackAppServlet {

    public SlackEventsServlet(App app) {
        super(app);
    }
}
```

Để Spring Boot quét servlet được đánh dấu bằng `@WebServlet`, bật `@ServletComponentScan`:

```java
package com.example.notification;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.web.servlet.ServletComponentScan;

@SpringBootApplication
@ServletComponentScan
public class NotificationApplication {

    public static void main(String[] args) {
        SpringApplication.run(NotificationApplication.class, args);
    }
}
```

Theo hướng dẫn Slack, `@ServletComponentScan` giúp Spring Boot phát hiện servlet class. Nếu dự án có nhiều servlet hoặc `ServletContextListener`, hãy giới hạn package scan cho package tích hợp Slack để tránh quét ngoài phạm vi cần thiết.

## 6. Đăng ký Servlet cho Spring Boot 2

Với Spring Boot 2, logic handler và class `App` vẫn giống nhau, nhưng import Servlet phải dùng `javax`:

```java
package com.example.notification.slack;

import com.slack.api.bolt.App;
import com.slack.api.bolt.servlet.SlackAppServlet;
import javax.servlet.annotation.WebServlet;

@WebServlet("/slack/events")
public class SlackEventsServlet extends SlackAppServlet {

    public SlackEventsServlet(App app) {
        super(app);
    }
}
```

Class ứng dụng vẫn bật `@ServletComponentScan`, nhưng import annotation từ Spring Boot 2:

```java
import org.springframework.boot.web.servlet.ServletComponentScan;
```

Annotation của Spring Boot có cùng tên qua hai thế hệ; điểm cần thay đổi là Servlet API và package adapter của Slack. Không thay import Jakarta bằng `javax` một cách riêng lẻ mà quên đổi Maven artifact tương ứng.

## 7. Cấu hình Request URL trong Slack app

Sau khi ứng dụng chạy, cần công bố endpoint HTTPS mà Slack có thể truy cập. Nếu servlet được ánh xạ bằng `@WebServlet("/slack/events")`, Request URL thường có dạng:

```text
https://notify.example.com/slack/events
```

Nếu ứng dụng đặt context path, ví dụ `/notification`, URL thực tế phải bao gồm context path:

```text
https://notify.example.com/notification/slack/events
```

Đường dẫn phải khớp với cấu hình trong Slack app:

- Với slash command, đặt Request URL của command vào endpoint Bolt.
- Với Events API, bật Event Subscriptions và đặt Request URL tương ứng.
- Với Interactivity & Shortcuts, bật Interactivity và đặt Request URL phù hợp.

Slack có thể gửi URL verification hoặc request xác minh khi cấu hình endpoint. Bolt và servlet adapter xử lý các request theo loại payload; endpoint phải có thể truy cập công khai qua HTTPS trong HTTP mode. Trong local development, có thể dùng tunnel HTTPS như ngrok để Slack gọi vào máy phát triển.

Không dùng URL Incoming Webhook làm Request URL nhận event. Webhook URL là đích ứng dụng gọi để gửi thông báo; `/slack/events` là endpoint Slack gọi vào ứng dụng.

## 8. Xác minh chữ ký và Spring Security

Request đến từ Slack là request internet-facing. Bolt bật middleware `RequestVerification` để xác minh `X-Slack-Signature` bằng Signing Secret và timestamp của request. Chỉ request hợp lệ mới được chuyển đến listener.

Không tắt middleware này để bỏ qua lỗi cấu hình. Nếu có reverse proxy, gateway hoặc WAF phía trước, phải bảo đảm body và các header cần thiết được chuyển nguyên vẹn đến servlet. Không parse rồi serialize lại raw body trước bước xác minh chữ ký.

### Khi có Spring Security

Spring Security có thể yêu cầu session đăng nhập hoặc CSRF token cho request POST. Slack không gửi CSRF token của ứng dụng, nên cần cấu hình route Slack riêng. Có thể cho phép route đó qua authorization filter và bỏ qua CSRF cho đúng endpoint, vì Bolt sẽ xác minh chữ ký Slack ở tầng ứng dụng.

Ví dụ minh họa với Spring Security hiện đại:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/slack/events").permitAll()
            .anyRequest().authenticated())
        .csrf(csrf -> csrf
            .ignoringRequestMatchers("/slack/events"))
        .build();
}
```

Đây là cấu hình khái niệm; nếu có context path hoặc servlet mapping khác, hãy dùng đúng request matcher của ứng dụng. Với Spring Security phiên bản cũ, API cấu hình có thể khác. Không tắt CSRF toàn bộ ứng dụng và không cho phép mọi endpoint công khai chỉ để Slack hoạt động. Giữ nguyên Bolt request verification.

Nếu ứng dụng có nhiều `SecurityFilterChain`, bảo đảm chain dành cho Slack route thực sự được áp dụng và không bị một chain khác chặn trước. Kiểm thử bằng request có chữ ký hợp lệ và chữ ký sai để xác nhận cả lớp Spring Security lẫn Bolt đều hoạt động như dự kiến.

## 9. Acknowledge request đúng thời hạn

Slack yêu cầu các thao tác tương tác như slash command, button action và option request được acknowledge nhanh; Bolt hướng dẫn trả kết quả `ctx.ack()` trong vòng 3 giây. Nếu listener chạy truy vấn chậm hoặc gọi hệ thống bên ngoài lâu, Slack có thể timeout và retry request hoặc hiển thị lỗi cho người dùng.

Mẫu xử lý:

1. Xác thực request và kiểm tra dữ liệu đầu vào.
2. Thực hiện công việc nhẹ cần thiết để tạo phản hồi ban đầu.
3. Trả `ctx.ack(...)` trong thời hạn.
4. Đưa công việc dài vào executor, queue hoặc worker riêng.
5. Khi hoàn tất, dùng Slack Web API để cập nhật message hoặc gửi phản hồi tiếp theo phù hợp.

Ví dụ minh họa ack sớm và xử lý bất đồng bộ:

```java
app.command("/create-report", (req, ctx) -> {
    String userId = req.getPayload().getUserId();
    String requestText = req.getText();

    app.executorService().submit(() -> {
        reportService.createAndNotify(userId, requestText);
    });

    return ctx.ack("Đã nhận yêu cầu. Báo cáo sẽ được gửi khi hoàn tất.");
});
```

Đoạn code là mẫu cấu trúc; `reportService` cần được cung cấp theo cách phù hợp với vòng đời ứng dụng. Trong production, nên dùng hàng đợi bền vững cho công việc quan trọng, bắt exception bên trong worker và ghi correlation ID để đối soát. Không để exception của tác vụ nền biến thành lỗi sau khi đã ack mà không có log/monitoring.

## 10. Bolt middleware và xác thực request

Bolt cung cấp một số middleware mặc định để bảo vệ và định tuyến request:

| Middleware | Vai trò |
|---|---|
| `RequestVerification` | Kiểm tra chữ ký request trong HTTP mode bằng Signing Secret |
| `SingleTeamAuthorization` hoặc `MultiTeamsAuthorization` | Xác định installation/token hợp lệ cho request |
| `IgnoringSelfEvents` | Bỏ qua event do bot của chính app tạo ra để tránh vòng lặp |
| `SSLCheck` | Xử lý request `ssl_check=1` trong các luồng tương thích |

Không tự xây lại các bước này nếu không có lý do rõ ràng. Nếu cần tùy biến middleware, hiểu thứ tự thực thi và cách middleware dừng chuỗi xử lý. Không tắt `RequestVerification` chỉ vì reverse proxy hoặc test local đang cấu hình sai; chỉ xem xét bỏ kiểm tra trùng khi một lớp phía trước thực sự xác minh chữ ký đúng chuẩn và có thiết kế bảo mật được kiểm soát.

## 11. Khi nào dùng Servlet adapter và khi nào dùng Socket Mode?

Servlet adapter phù hợp với Spring Boot MVC có Servlet container và endpoint HTTPS công khai. Nếu môi trường không nhận inbound HTTP, Slack Socket Mode có thể là lựa chọn khác. Khi dùng Socket Mode, app mở WebSocket outbound tới Slack và nhận event qua kết nối đó; không cần công bố Request URL cho luồng event.

| Tiêu chí | Bolt Servlet adapter | Bolt Socket Mode |
|---|---|---|
| Kết nối | Slack gửi HTTP request đến endpoint ứng dụng | Ứng dụng mở WebSocket đến Slack |
| Hạ tầng | Cần Servlet container và HTTPS ingress | Không cần public inbound endpoint cho event transport |
| Adapter | `bolt-servlet` hoặc `bolt-jakarta-servlet` | `bolt-socket-mode` hoặc module Jakarta tương ứng nếu dùng Jakarta WebSocket |
| Credential chính | Signing Secret và Bot Token theo cấu hình app | App-level Token với `connections:write`, cùng Bot Token nếu cần gọi Web API |
| Handler | Cùng mô hình `App` và listener Bolt | Cùng mô hình `App` và listener Bolt |
| Phù hợp | Ứng dụng đã có Spring MVC/Servlet ingress | Mạng nội bộ hoặc không thể mở endpoint nhận HTTP |

Không cần đổi toàn bộ listener khi chuyển giữa HTTP mode và Socket Mode; phần transport/adapter thay đổi, còn `App` và các handler có thể được dùng lại. Tuy nhiên, phải kiểm tra dependency, token và lifecycle của Socket Mode client theo runtime.

## 12. Lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `package jakarta.servlet does not exist` | Dự án Boot 2 hoặc thiếu Jakarta Servlet API phù hợp | Dùng adapter và import `javax` cho Boot 2; hoặc nâng cấp stack sang Boot 3 một cách đồng bộ |
| `package javax.servlet does not exist` | Dự án Boot 3 nhưng code/adaptor dùng Servlet namespace cũ | Chuyển sang `bolt-jakarta-servlet` và import `jakarta.servlet` |
| `NoClassDefFoundError` cho `javax.servlet` hoặc `jakarta.servlet` | Artifact Bolt không khớp container/runtime | Kiểm tra dependency tree và đổi adapter đúng namespace |
| Servlet không được đăng ký | Thiếu `@ServletComponentScan` hoặc package scan không bao gồm class | Bật scan hoặc đăng ký servlet theo cơ chế Servlet của Spring Boot |
| Slack nhận 404 tại Request URL | URL path, context path hoặc servlet mapping sai | So sánh URL Slack cấu hình với route thực tế |
| Slack nhận 401/403 hoặc Bolt từ chối request | Signing Secret sai, body/header bị thay đổi hoặc request không hợp lệ | Kiểm tra Signing Secret, proxy và raw body; giữ RequestVerification bật |
| Request bị 403 trước khi vào Bolt | Spring Security chặn POST hoặc CSRF filter từ chối | Cấu hình matcher riêng cho Slack route và bỏ qua CSRF đúng route; để Bolt xác minh chữ ký |
| Slack báo timeout khi chạy command/action | Listener xử lý quá lâu trước `ctx.ack()` | Ack trong thời hạn và chuyển việc dài sang worker |
| Bean `App` khởi tạo thất bại | Thiếu Bot Token/Signing Secret hoặc cấu hình App sai | Kiểm tra secret theo đúng mode, không ghi giá trị vào log |

## 13. Checklist triển khai

- [ ] Đã xác định ứng dụng cần Bolt listener hay chỉ cần Slack API Client.
- [ ] Dự án dùng Spring Boot Servlet stack (`spring-boot-starter-web`) nếu dùng `SlackAppServlet`.
- [ ] Boot 2 dùng `bolt-servlet` và `javax.servlet`; Boot 3 dùng `bolt-jakarta-servlet` và `jakarta.servlet`.
- [ ] Các artifact `com.slack.api` dùng phiên bản đồng bộ.
- [ ] `App` được tạo thành Spring bean và nhận service nghiệp vụ qua dependency injection.
- [ ] `SlackAppServlet` được ánh xạ vào route riêng như `/slack/events`.
- [ ] `@ServletComponentScan` phát hiện servlet class hoặc servlet được đăng ký bằng cơ chế phù hợp.
- [ ] Request URL trong Slack app khớp HTTPS URL, context path và servlet mapping.
- [ ] Signing Secret được cấu hình; Bolt `RequestVerification` vẫn bật.
- [ ] Spring Security chỉ mở route Slack cần thiết và không tắt CSRF toàn ứng dụng.
- [ ] Listener ack command/action trong thời hạn và xử lý công việc dài bất đồng bộ.
- [ ] Integration test bao gồm chữ ký hợp lệ/sai, URL verification, command, event và action.
- [ ] Log không chứa Bot Token, Signing Secret hoặc payload nhạy cảm.

## 14. Kiểm thử adapter và listener

Nên kiểm thử ở nhiều lớp:

**Unit test cho listener:** gọi handler với request giả lập và xác nhận nội dung ack, service được gọi đúng, trường hợp thiếu quyền được xử lý phù hợp. Không cần khởi động Servlet container cho mọi unit test.

**Spring context test:** xác nhận `App` bean được tạo, `SlackEventsServlet` được đăng ký và route không xung đột với controller khác. Kiểm tra classpath chỉ có adapter tương thích với Servlet namespace đang dùng.

**Integration test HTTP:** gửi request có chữ ký hợp lệ tới route Slack và xác nhận Bolt chuyển request đến listener. Gửi request chữ ký sai và xác nhận bị từ chối trước khi listener chạy. Nếu test URL verification, dùng payload tương ứng và kiểm tra response theo giao thức Slack.

**Kiểm thử bảo mật:** xác nhận request đến endpoint Slack không cần session trình duyệt nhưng vẫn phải vượt qua Bolt signature verification; endpoint API nghiệp vụ khác vẫn yêu cầu xác thực theo chính sách. Kiểm tra reverse proxy không làm biến đổi raw request body.

**Kiểm thử hiệu năng:** mô phỏng listener chạy lâu và xác nhận ack vẫn được trả trong thời hạn. Worker phải có giới hạn concurrency, timeout và quan sát lỗi để tránh dồn công việc khi Slack retry.

## 15. Quy tắc cần ghi nhớ

Bolt `App` chứa listener và middleware; `SlackAppServlet` là adapter nhận HTTP request trong Servlet container. Khi tích hợp Spring Boot, chọn adapter theo Servlet namespace: Boot 2 dùng `bolt-servlet`/`javax.servlet`, Boot 3 dùng `bolt-jakarta-servlet`/`jakarta.servlet`. Không trộn hai hệ sinh thái trong cùng runtime.

Đăng ký `App` như Spring bean, ánh xạ `SlackAppServlet` vào route riêng và bật `@ServletComponentScan` khi dùng `@WebServlet`. Giữ Bolt request verification, cấu hình Spring Security riêng cho endpoint Slack và ack tương tác nhanh trước khi xử lý công việc dài. Nếu chỉ gửi thông báo, API Client thường đủ; thêm Bolt khi ứng dụng cần nhận và xử lý tương tác từ người dùng Slack.

## Tài liệu tham khảo

- [Slack: Supported Web Frameworks](https://docs.slack.dev/tools/java-slack-sdk/guides/supported-web-frameworks/)
- [Slack: Getting Started with Bolt for Java](https://docs.slack.dev/tools/java-slack-sdk/guides/getting-started-with-bolt/)
- [Slack: Bolt Basics](https://docs.slack.dev/tools/java-slack-sdk/guides/bolt-basics/)
- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: App Distribution (OAuth)](https://docs.slack.dev/tools/java-slack-sdk/guides/app-distribution/)
