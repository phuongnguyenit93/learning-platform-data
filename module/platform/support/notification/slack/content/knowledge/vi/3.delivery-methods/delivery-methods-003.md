# So sánh webhook, chat.postMessage và chat.postEphemeral

Trong hệ thống `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi thông báo qua Incoming Webhooks hoặc Slack Web API. Slack SDK cung cấp API Java thuận tiện để gọi các phương thức như `chat.postMessage` và `chat.postEphemeral`. Ba cách gửi này đều tạo nội dung trong Slack, nhưng khác nhau về nơi nhận, khả năng định tuyến, mức độ lưu giữ và mục đích sử dụng.

Chọn đúng phương thức giúp cảnh báo đi tới đúng channel hoặc người dùng, giữ được lịch sử cần thiết và tránh dùng một thông báo tạm thời cho công việc cần theo dõi lâu dài.

## 1. Nhìn nhanh sự khác nhau

| Tiêu chí | Incoming Webhooks | `chat.postMessage` | `chat.postEphemeral` |
| --- | --- | --- | --- |
| Cơ chế | HTTP POST tới webhook URL | Gọi Slack Web API bằng token | Gọi Slack Web API bằng token |
| Nơi nhận | Channel được gắn với webhook | Channel hoặc cuộc hội thoại được chỉ định | Một người dùng trong channel được chỉ định |
| Định tuyến động | Hạn chế; webhook gắn với channel đã cấu hình | Linh hoạt theo channel ID và quyền của ứng dụng | Theo channel ID và user ID |
| Hiển thị | Thông điệp thông thường trong channel | Thông điệp thông thường trong channel hoặc cuộc hội thoại | Chỉ người dùng đích nhìn thấy trong ngữ cảnh channel |
| Lưu giữ | Là thông điệp thông thường trong channel | Là thông điệp thông thường trong channel/cuộc hội thoại | Tạm thời, không phải lịch sử thông điệp bền vững |
| Thread | Có thể gửi vào thread khi có `thread_ts` hợp lệ | Hỗ trợ thread qua `thread_ts` | Không nên chọn làm cơ chế phản hồi thread hoặc lưu vết sự cố |
| Phản hồi gửi | Thường là HTTP `200` với body `ok` | Response có `ok`, `channel`, `ts` khi thành công | Response API cho biết kết quả request, không phải biên nhận đọc |
| Phù hợp | Cảnh báo một chiều tới channel cố định | Cảnh báo cần định tuyến, lưu `ts`, phản hồi hoặc theo dõi | Phản hồi riêng, ngắn hạn cho một người trong channel |

Điểm cần nhớ: Incoming Webhooks và `chat.postMessage` tạo thông điệp thông thường có thể được thành viên channel xem trong lịch sử. `chat.postEphemeral` dành cho nội dung chỉ một người dùng nhìn thấy và không thay thế được thông điệp cảnh báo cần lưu trữ.

## 2. Incoming Webhooks: gửi đơn giản tới channel đã cấu hình

Incoming Webhook cung cấp cho ứng dụng một URL bí mật. Ứng dụng gửi HTTP POST với payload JSON; Slack đăng nội dung vào channel gắn với URL đó. Đây là lựa chọn gọn khi một loại cảnh báo luôn đi tới một channel cố định, chẳng hạn cảnh báo build tới `#ci-alerts` hoặc cảnh báo vận hành tới `#production-alerts`.

### Đặc điểm

- Cấu hình webhook gắn với workspace và channel cụ thể. Muốn định tuyến sang channel khác, thông thường cần một webhook được cấu hình cho channel đó.
- Payload hỗ trợ văn bản và Block Kit, nên vẫn có thể trình bày tiêu đề, ngữ cảnh, trường dữ liệu và liên kết hành động.
- Có thể gửi vào thread bằng `thread_ts` của thông điệp cha khi đã có timestamp hợp lệ.
- Luồng gửi chỉ cần HTTP POST và không cần tự quản lý bot token cho từng request.
- Phản hồi webhook thành công thường là HTTP `200 OK` với body `ok`; nó không trả về bộ thông tin `channel` và `ts` như `chat.postMessage`.

### Ví dụ Java với Spring và HTTP Client

Ví dụ dưới đây dùng Jackson để tạo JSON, tránh ghép chuỗi thủ công. URL webhook phải được đọc từ secret store hoặc cấu hình bí mật của môi trường chạy.

```java
Map<String, Object> payload = Map.of(
    "text", "Cảnh báo: dịch vụ payment-api đang lỗi"
);

String json = objectMapper.writeValueAsString(payload);
HttpRequest request = HttpRequest.newBuilder(URI.create(webhookUrl))
    .header("Content-Type", "application/json; charset=utf-8")
    .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
    .build();

HttpResponse<String> response = HttpClient.newHttpClient().send(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

if (response.statusCode() != 200 || !"ok".equals(response.body())) {
    throw new IllegalStateException("Slack webhook failed: "
        + response.statusCode() + " / " + response.body());
}
```

Trong ứng dụng thực tế, nên đặt HTTP Client dùng chung, cấu hình timeout, phân loại lỗi và ghi log có kiểm soát. Không ghi `webhookUrl` vào log vì bất kỳ ai có URL đều có thể sử dụng nó để đăng thông điệp.

### Khi nào nên dùng?

Chọn Incoming Webhooks khi đích đến ổn định, thông điệp chủ yếu là cảnh báo một chiều và ứng dụng không cần lấy `ts` ngay từ phản hồi để tiếp tục thao tác. Nếu phải định tuyến theo tenant, loại sự cố, ca trực hoặc người phụ trách, nhiều webhook có thể làm cấu hình phức tạp; lúc đó Web API thường phù hợp hơn.

## 3. `chat.postMessage`: gửi thông điệp thông thường với định tuyến linh hoạt

`chat.postMessage` là phương thức Slack Web API để đăng thông điệp vào channel hoặc cuộc hội thoại mà ứng dụng có quyền truy cập. Ứng dụng dùng bot token có scope phù hợp, thường là `chat:write`, và truyền channel ID làm đích gửi. Với channel công khai, quyền `chat:write.public` có thể cần thiết nếu ứng dụng muốn đăng mà không tham gia channel; hãy kiểm tra mô hình cài đặt và quyền thực tế của workspace.

### Đặc điểm

- Có thể chọn channel theo dữ liệu nghiệp vụ, ví dụ `#payments`, `#security-alerts` hoặc channel theo nhóm trực ca.
- Hỗ trợ văn bản, Block Kit và các tùy chọn định dạng của Web API.
- Có thể đăng phản hồi trong thread bằng `thread_ts` của thông điệp cha.
- Response thành công cung cấp `channel` và `ts`, cho phép lưu định danh thông điệp để tạo thread, đối chiếu log hoặc thực hiện thao tác tiếp theo.
- Có thể kết hợp với các phương thức Web API khác để cập nhật hoặc xóa thông điệp khi ứng dụng có nhu cầu và quyền tương ứng.

### Ví dụ Java với Slack SDK

Ví dụ dùng Slack Java SDK. Tên lớp và builder có thể thay đổi theo phiên bản SDK; hãy đồng bộ dependency và kiểm tra API của phiên bản dự án đang sử dụng.

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Cảnh báo: payment-api không xử lý được giao dịch")
);

if (!response.isOk()) {
    throw new IllegalStateException("Slack API error: " + response.getError());
}

String postedChannel = response.getChannel();
String messageTs = response.getTs();
notificationRepository.markSlackAccepted(eventId, postedChannel, messageTs);
```

Khi cần trả lời trong thread, dùng timestamp của thông điệp cha:

```java
ChatPostMessageResponse reply = methods.chatPostMessage(request -> request
    .channel(postedChannel)
    .threadTs(messageTs)
    .text("Đã tiếp nhận cảnh báo; đang kiểm tra nguyên nhân.")
);

if (!reply.isOk()) {
    // Ghi nhận lỗi và xử lý retry theo chính sách của ứng dụng.
}
```

Hãy lưu cặp `channel` và `ts` của thông điệp gốc cùng `eventId` nội bộ. Không dùng timestamp của một channel khác để tạo thread. Nếu response không thành công, kiểm tra trường `error` và mã HTTP; không coi việc request đã được gửi đi là bằng chứng Slack đã đăng thông điệp.

### Khi nào nên dùng?

Chọn `chat.postMessage` khi cần định tuyến động, gửi tới nhiều channel, tạo thread, lưu timestamp để theo dõi hoặc xây dựng quy trình xử lý sự cố. Đây thường là lựa chọn phù hợp cho hệ thống cảnh báo vận hành cần truy vết từ sự kiện nghiệp vụ tới thông điệp Slack và các phản hồi liên quan.

## 4. `chat.postEphemeral`: phản hồi tạm thời cho một người dùng

`chat.postEphemeral` gửi một thông điệp chỉ hiển thị với một người dùng cụ thể trong một channel. Thông điệp xuất hiện trong ngữ cảnh channel để cung cấp phản hồi riêng, nhưng các thành viên khác không nhìn thấy nội dung đó như một thông điệp channel thông thường.

### Đặc điểm

- Request cần channel ID và user ID của người nhận.
- Người dùng đích phải là thành viên của channel. Nếu user không thuộc channel hoặc ứng dụng thiếu quyền cần thiết, request có thể thất bại.
- Có thể dùng văn bản hoặc Block Kit để hiển thị hướng dẫn, kết quả thao tác hoặc lỗi dành riêng cho người dùng.
- Nội dung ephemeral có tính tạm thời và không phải bản ghi bền vững trong lịch sử hội thoại. Slack không bảo đảm mọi ephemeral message đều được chuyển tới người dùng.
- Không dùng phản hồi API thành công để kết luận người dùng đã nhìn thấy, đọc hoặc xử lý nội dung.

### Ví dụ Java với Slack SDK

```java
ChatPostEphemeralResponse response = methods.chatPostEphemeral(request -> request
    .channel(channelId)
    .user(userId)
    .text("Bạn chưa có quyền thực hiện thao tác này.")
);

if (!response.isOk()) {
    log.warn("Could not send ephemeral feedback: {}", response.getError());
}
```

Ví dụ phù hợp khi người dùng bấm một nút trong Block Kit và ứng dụng muốn báo riêng rằng thao tác đã được tiếp nhận, hoặc giải thích vì sao người dùng không thể thực hiện hành động. Nếu phản hồi đó cần được lưu làm bằng chứng nghiệp vụ, hãy ghi sự kiện vào cơ sở dữ liệu của ứng dụng; không dựa vào ephemeral message làm nhật ký.

### Khi nào nên dùng?

Chọn `chat.postEphemeral` cho hướng dẫn ngắn hạn hoặc phản hồi cá nhân trong một channel, ví dụ thông báo lỗi quyền, nhắc người thao tác bổ sung dữ liệu hoặc hiển thị kết quả tạm thời. Không dùng nó làm kênh cảnh báo sự cố quan trọng, thông báo tới cả nhóm trực hoặc thông điệp cần tra cứu về sau.

## 5. Chọn phương thức theo tình huống

| Tình huống nghiệp vụ | Phương thức nên chọn | Lý do |
| --- | --- | --- |
| Mọi cảnh báo CI luôn vào `#ci-alerts` | Incoming Webhooks | Đích cố định, tích hợp HTTP đơn giản |
| Cảnh báo thanh toán cần chuyển tới channel theo mức độ nghiêm trọng | `chat.postMessage` | Có thể chọn channel ID theo quy tắc định tuyến |
| Cảnh báo cần có thread để cập nhật tiến độ và kết quả | `chat.postMessage` | Lưu `channel` và `ts` để liên kết phản hồi |
| Người dùng bấm nút nhưng thiếu quyền | `chat.postEphemeral` | Phản hồi riêng cho đúng người thao tác |
| Nhóm trực cần thông báo có thể tìm lại trong lịch sử | Incoming Webhooks hoặc `chat.postMessage` | Cả hai tạo thông điệp thông thường; chọn theo nhu cầu định tuyến và truy vết |
| Cần lưu ai đã xác nhận hoặc thời điểm xử lý | `chat.postMessage` kết hợp tương tác và cơ sở dữ liệu | Thông điệp là điểm khởi đầu; xác nhận phải được backend ghi nhận riêng |

Một quy tắc quyết định thực tế:

1. Nếu nội dung chỉ dành cho một người và chỉ có giá trị tức thời, cân nhắc `chat.postEphemeral`.
2. Nếu nội dung cần tồn tại trong channel, hãy chọn Incoming Webhooks hoặc `chat.postMessage`.
3. Nếu channel cố định và luồng gửi đơn giản, Incoming Webhooks thường đủ dùng.
4. Nếu cần định tuyến động, thread, timestamp hoặc thao tác quản lý thông điệp, chọn `chat.postMessage`.

## 6. Rate limit, retry và xử lý lỗi

Ba phương thức đều cần xử lý lỗi mạng và giới hạn tốc độ. Với Web API, kiểm tra cả mã HTTP và trường `ok` trong response; HTTP response có thể đến được ứng dụng nhưng API vẫn báo lỗi ở nội dung JSON. Với webhook, kiểm tra mã HTTP và body theo hợp đồng webhook.

- **HTTP 429**: đọc header `Retry-After`, đưa request vào hàng đợi chờ và thử lại sau thời điểm Slack chỉ định. Có thể thêm jitter để các worker không gửi lại đồng loạt.
- **Lỗi xác thực hoặc thiếu scope**: kiểm tra bot token, scope đã cấp, quá trình cài đặt lại ứng dụng và quyền tham gia channel. Không retry vô hạn khi cấu hình chưa được sửa.
- **Channel hoặc user không hợp lệ**: xác thực ID và điều kiện thành viên trước khi gửi; ghi lỗi có ngữ cảnh để người vận hành sửa cấu hình.
- **Timeout sau khi gửi request**: kết quả có thể chưa xác định. Slack có thể đã đăng thông điệp dù ứng dụng không nhận được response. Lưu trạng thái `UNKNOWN` và cân nhắc khả năng tạo thông điệp trùng trước khi gửi lại.
- **Ephemeral không được hiển thị**: không xem đây là kênh giao nhận đáng tin cậy cho cảnh báo quan trọng. Nếu nghiệp vụ cần thông điệp có thể kiểm tra lại, hãy chọn thông điệp thông thường và ghi nhận trạng thái trong ứng dụng.

Nên dùng hàng đợi hoặc transactional outbox để tách sự kiện nghiệp vụ khỏi thao tác gọi Slack. Gắn `eventId` ổn định cho từng sự kiện, lưu phương thức gửi, đích đến, số lần thử, mã lỗi và định danh thông điệp khi có. Giới hạn retry, dùng backoff có jitter và áp dụng điều tiết theo channel để tránh gây nhiễu.

## 7. Bảo vệ token và webhook URL

Incoming Webhook URL là bí mật có khả năng đăng thông điệp vào channel được cấu hình. Bot token cũng là thông tin xác thực cho các Web API mà ứng dụng được cấp quyền. Cần:

- Lưu webhook URL và bot token trong secret manager hoặc kho bí mật của nền tảng triển khai; không commit vào Git, file cấu hình công khai hoặc ví dụ mã nguồn.
- Chỉ cấp scope cần thiết. Khi thay đổi scope, thực hiện quy trình cài đặt/cấp quyền lại theo yêu cầu của Slack.
- Không ghi token, webhook URL hoặc payload nhạy cảm vào log. Có thể ghi `eventId`, channel ID, phương thức gửi và mã lỗi đã loại bỏ dữ liệu bí mật.
- Có quy trình thu hồi và xoay vòng credential khi bị lộ; cập nhật secret ở môi trường chạy và kiểm tra lại kết nối.
- Phân biệt quyền đăng thông điệp với quyền xử lý tương tác. Nếu dùng nút Block Kit, backend cần xác minh chữ ký request từ Slack và kiểm tra quyền của người dùng trước khi thay đổi trạng thái nghiệp vụ.

## 8. Kiểm thử lựa chọn và hành vi gửi

| Kiểm thử | Điều cần xác nhận |
| --- | --- |
| Webhook gắn với channel cấu hình | Thông điệp xuất hiện ở đúng channel; ứng dụng xử lý body `ok` và lỗi HTTP |
| `chat.postMessage` với channel ID khác nhau | Quy tắc định tuyến chọn đúng đích; response `channel` và `ts` được lưu |
| Phản hồi trong thread | `thread_ts` trỏ đúng thông điệp cha và phản hồi nằm trong đúng thread |
| `chat.postEphemeral` với user thuộc channel | Chỉ người dùng đích nhìn thấy phản hồi |
| Ephemeral với user không thuộc channel | Ứng dụng xử lý lỗi và không coi request là đã được người dùng nhận |
| Token thiếu scope hoặc hết hiệu lực | Ghi lỗi cấu hình rõ ràng, không retry vô hạn |
| Slack trả HTTP 429 | Tuân thủ `Retry-After` và không tạo vòng gửi lặp liên tục |
| Timeout sau khi gửi | Chuyển sang trạng thái chưa xác định và xử lý nguy cơ trùng theo chính sách |
| Log khi gửi thành công hoặc thất bại | Không để lộ bot token hay webhook URL |

Nên dùng mock HTTP server hoặc mock Slack SDK trong kiểm thử đơn vị để kiểm tra payload, xử lý response và retry. Dành kiểm thử tích hợp cho workspace thử nghiệm, với channel và người dùng được chuẩn bị trước; tránh gửi dữ liệu thử vào channel vận hành.

## 9. Kết luận lựa chọn

Incoming Webhooks phù hợp với thông báo một chiều tới channel cố định. `chat.postMessage` phù hợp khi ứng dụng cần định tuyến linh hoạt, lưu timestamp, tạo thread và theo dõi thông điệp. `chat.postEphemeral` phù hợp với phản hồi tạm thời dành riêng cho một người trong channel.

Với hệ thống thông báo Java/Spring, có thể dùng kết hợp các phương thức: `chat.postMessage` để đăng cảnh báo chính có thể truy vết, sau đó dùng ephemeral để phản hồi riêng cho người thao tác. Dù chọn cách nào, trạng thái gửi tới Slack, xác nhận của người dùng và kết quả xử lý nghiệp vụ vẫn cần được lưu và quản lý riêng trong ứng dụng.
