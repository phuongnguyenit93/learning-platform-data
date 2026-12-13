# Workspace, Enterprise organization và phạm vi cài đặt ứng dụng

Trong hệ thống thông báo Slack cho ứng dụng Java/Spring, việc chọn đúng channel chỉ là một phần của bài toán định tuyến. Ứng dụng còn phải biết channel đó thuộc workspace nào, workspace nằm trong Enterprise organization nào và Slack app đã được cài đặt ở phạm vi nào. Mô hình này quyết định token nào được dùng, channel nào có thể nhận thông báo và cấu hình nào cần được lưu riêng.

Phần này đặt nền tảng cho dịch vụ `SUPPORT_NOTIFICATION_SLACK`: gửi thông báo bằng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit; định tuyến tới channel hoặc thread; bảo vệ thông tin xác thực; xử lý giới hạn tốc độ, retry và lỗi gửi. Hiểu đúng ranh giới workspace và organization giúp hệ thống gửi cảnh báo tới đúng người nhận mà không vô tình đưa dữ liệu của workspace này sang workspace khác.

## 1. Workspace và Enterprise organization là hai cấp khác nhau

### Workspace

Workspace là không gian cộng tác Slack mà thành viên sử dụng hằng ngày. Workspace có thành viên, channel, cuộc trò chuyện, ứng dụng được cài đặt và các thiết lập riêng. Ví dụ, một công ty có thể có workspace `support`, nơi nhóm hỗ trợ vận hành các channel như `#support-alerts` và `#incident-response`.

Trong Slack API, workspace thường được nhận diện bằng `team_id`. Channel được nhận diện bằng `channel_id`. Khi lưu đích gửi, nên giữ cả hai giá trị vì tên channel có thể thay đổi, có thể trùng giữa các workspace và không đủ để xác định duy nhất một đích gửi trong hệ thống đa workspace.

### Enterprise organization

Với Slack Enterprise Grid, Enterprise organization là cấp quản trị tập hợp nhiều workspace. Quản trị viên tổ chức có thể quản lý chính sách, quyền truy cập và việc sử dụng ứng dụng trên các workspace thuộc tổ chức. Một workspace vẫn giữ các channel và thành viên của riêng nó, dù được quản lý trong cùng một organization.

Ví dụ, một doanh nghiệp có thể tổ chức các workspace `engineering`, `customer-support` và `operations` trong cùng Enterprise organization. Cả ba cùng chịu một số chính sách cấp tổ chức, nhưng channel `#alerts` trong `engineering` và channel `#alerts` trong `operations` vẫn là hai đích gửi khác nhau.

Trong dữ liệu Slack, `enterprise_id` nhận diện organization khi ngữ cảnh API cung cấp trường này. `team_id` nhận diện workspace. Không phải mọi payload hay loại cài đặt đều có đủ cả hai trường, vì vậy mã xử lý cần cho phép `enterprise_id` vắng mặt và không được suy ra `team_id` từ tên organization.

```mermaid
flowchart TB
    E[Enterprise organization\nenterprise_id = E123]
    E --> W1[Workspace engineering\nteam_id = T001]
    E --> W2[Workspace support\nteam_id = T002]
    E --> W3[Workspace operations\nteam_id = T003]
    W1 --> C1[#alerts\nchannel_id = C101]
    W2 --> C2[#support-alerts\nchannel_id = C201]
    W3 --> C3[#alerts\nchannel_id = C301]
```

Sơ đồ thể hiện ranh giới quan trọng: một organization có thể quản lý nhiều workspace, và mỗi workspace có các channel riêng. Tên channel giống nhau không có nghĩa là cùng một channel.

## 2. Phạm vi cài đặt Slack app

Slack app là ứng dụng được cấu hình với các tính năng, OAuth scopes và thông tin xác thực để tương tác với Slack. Phạm vi cài đặt trả lời câu hỏi app được cấp quyền hoạt động ở workspace nào hoặc dưới sự quản trị của organization nào. Phạm vi này là một chiều độc lập với các OAuth scopes mà app yêu cầu.

### Cài đặt vào một workspace

Khi app được cài vào một workspace, việc cấp quyền áp dụng cho workspace đó. Quá trình OAuth tạo thông tin cài đặt gắn với workspace, bao gồm token và các scopes được chấp thuận. Bot token thường có dạng `xoxb-...`; ứng dụng phải lưu token cùng định danh workspace tương ứng.

Nếu cùng một app cần hoạt động ở ba workspace, mỗi workspace phải có ngữ cảnh cài đặt hợp lệ của nó. Không được lấy token của workspace `support` rồi dùng như thể token đó tự động có quyền gửi tới channel của workspace `engineering`.

### Cài đặt ở cấp organization

Trong Enterprise Grid, quản trị viên có thể cho phép hoặc thực hiện cài đặt app ở cấp organization theo chính sách của tổ chức. Cách triển khai này giúp quản lý app tập trung trên nhiều workspace. Tùy cấu hình quản trị, app có thể được cung cấp cho toàn bộ hoặc một tập con workspace; quyền sử dụng thực tế vẫn chịu các chính sách và cấu hình của organization.

Cài đặt cấp organization không biến mọi channel trong tổ chức thành một channel chung, cũng không tự động cấp mọi quyền API. Ứng dụng vẫn cần kiểm tra workspace đích, scopes được cấp, trạng thái cài đặt và quyền truy cập channel. Một channel riêng tư vẫn có thể yêu cầu bot là thành viên; chính sách quản trị cũng có thể giới hạn workspace được phép sử dụng app.

### Phạm vi cài đặt không đồng nghĩa với OAuth scopes

Hai khái niệm cần được kiểm tra riêng:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Phạm vi cài đặt | App được cài hoặc được cung cấp ở đâu? | Một workspace hoặc Enterprise organization trong Enterprise Grid |
| OAuth scopes | App được phép thực hiện hành động API nào? | `chat:write` để gửi tin nhắn bằng bot token; `incoming-webhook` để dùng Incoming Webhooks |
| Loại token | Hành động được thực hiện dưới danh tính nào? | Bot token hoặc user token |

Không suy ra quyền từ tên app, tên workspace hay tiền tố token. Hãy đối chiếu token với bản ghi cài đặt, scopes thực tế và workspace mà token thuộc về. Khi thay đổi scopes, app có thể cần được quản trị viên hoặc người cài đặt chấp thuận lại để quyền mới có hiệu lực.

## 3. Điều gì thay đổi đối với Incoming Webhooks và Web API?

### Incoming Webhooks: URL gắn với cấu hình đích

Incoming Webhook cung cấp một URL bí mật để gửi payload tới cuộc trò chuyện Slack đã chọn trong quá trình cấu hình/cấp quyền webhook. URL này mang ngữ cảnh cài đặt và đích nhận cụ thể. Vì vậy, nếu ứng dụng gửi thông báo tới nhiều workspace hoặc nhiều channel, cần lưu và quản lý webhook tương ứng với từng đích được cấp.

Ví dụ, dịch vụ có thể có một webhook cho channel `#support-alerts` trong workspace `support` và một webhook khác cho channel `#ops-alerts` trong workspace `operations`. Hai URL không thể được hoán đổi chỉ vì tên channel có vẻ tương tự. Khi cấu hình lại app hoặc tạo webhook mới, cần cập nhật đúng bản ghi đích và quản lý vòng đời URL cũ.

Webhook URL là bí mật xác thực. Không đưa URL vào mã nguồn, file cấu hình được commit, log, thông báo lỗi hay dữ liệu telemetry. Chỉ lưu tham chiếu tới secret manager trong cấu hình ứng dụng; khi gửi, tải giá trị bí mật từ nơi lưu trữ được bảo vệ.

### Web API: token và channel phải thuộc cùng ngữ cảnh

Với Web API, ứng dụng thường gọi `chat.postMessage` bằng bot token và truyền `channel_id` làm đích. Token phải thuộc về cài đặt có quyền truy cập workspace chứa channel đó, đồng thời phải có scope phù hợp, chẳng hạn `chat:write`. Bot cũng cần quyền tham gia hoặc truy cập cuộc trò chuyện đích theo quy tắc của Slack. Với channel riêng tư, việc có `chat:write` không thay thế yêu cầu bot được thêm vào channel.

Web API phù hợp khi cần chọn channel theo loại sự kiện, gửi tới nhiều channel, quản lý thread hoặc cần xử lý phản hồi API. Khi gửi vào thread, truyền `thread_ts` của tin nhắn gốc trong đúng channel. Không tái sử dụng `thread_ts` giữa các workspace hoặc channel.

### Block Kit không thay đổi phạm vi quyền

Block Kit định nghĩa cách trình bày nội dung tin nhắn bằng các block như section, context, divider và actions. Block Kit có thể dùng với Incoming Webhooks hoặc các phương thức Web API hỗ trợ blocks. Việc một payload có block hợp lệ không làm tăng quyền truy cập của app và không thay đổi workspace/channel mà thông tin xác thực được phép sử dụng.

## 4. Mô hình dữ liệu định tuyến cho ứng dụng Java/Spring

Một hệ thống hỗ trợ nhiều workspace nên lưu bản ghi cài đặt và bản ghi đích gửi tách biệt. Bản ghi cài đặt mô tả thông tin xác thực của app trong một workspace; bản ghi đích mô tả channel hoặc thread mà một loại thông báo cần sử dụng.

Các trường cốt lõi có thể gồm:

| Trường | Ý nghĩa | Quy tắc |
|---|---|---|
| `enterpriseId` | Organization chứa workspace, nếu có | Có thể rỗng với cài đặt không thuộc Enterprise Grid hoặc payload không cung cấp |
| `teamId` | Workspace đích | Bắt buộc trong bản ghi định tuyến tới workspace |
| `channelId` | Channel đích | Dùng ID do Slack cấp, không dùng tên hiển thị làm khóa |
| `threadTs` | Timestamp của tin nhắn gốc trong thread | Chỉ dùng với channel và workspace tương ứng |
| `credentialRef` | Tham chiếu tới bot token hoặc webhook URL trong secret manager | Không lưu giá trị bí mật trực tiếp trong bản ghi nghiệp vụ |
| `deliveryMode` | Cơ chế gửi | Ví dụ `WEB_API` hoặc `INCOMING_WEBHOOK` |

Ví dụ cấu hình minh họa:

```yaml
slack:
  installations:
    - enterprise-id: E123
      team-id: T002
      bot-token-secret-ref: secret/slack/T002/bot-token
    - enterprise-id: E123
      team-id: T003
      bot-token-secret-ref: secret/slack/T003/bot-token
  destinations:
    support-alerts:
      team-id: T002
      channel-id: C201
      delivery-mode: WEB_API
    operations-alerts:
      team-id: T003
      channel-id: C301
      delivery-mode: INCOMING_WEBHOOK
      webhook-secret-ref: secret/slack/T003/operations-alerts-webhook
```

Đây là cấu trúc ví dụ để thể hiện cách tách workspace, channel và secret; tên khóa có thể điều chỉnh theo quy ước cấu hình của dự án. Không đưa token hoặc webhook URL thật vào YAML được lưu trong repository.

Có thể biểu diễn đích gửi bằng Java record:

```java
public record SlackDestination(
    String enterpriseId,
    String teamId,
    String channelId,
    String threadTs,
    DeliveryMode deliveryMode,
    String credentialRef
) {}

public enum DeliveryMode {
    WEB_API,
    INCOMING_WEBHOOK
}
```

Khi nhận sự kiện nghiệp vụ, dịch vụ nên thực hiện tuần tự: xác định khóa tenant hoặc workspace từ sự kiện; tra cứu đích gửi đã cấu hình; xác nhận bản ghi cài đặt tương ứng; lấy secret qua `credentialRef`; sau đó gọi phương thức gửi phù hợp. Nếu sự kiện không xác định được workspace hoặc bản ghi đích không khớp với cài đặt, cần dừng gửi và ghi nhận lỗi cấu hình có thể xử lý, thay vì tự chọn channel theo tên.

```mermaid
flowchart TD
    A[Sự kiện từ ứng dụng Spring] --> B[Xác định tenant / team_id]
    B --> C[Tra cứu destination]
    C --> D{Có installation hợp lệ?}
    D -- Không --> E[Ghi nhận lỗi cấu hình]
    D -- Có --> F[Lấy secret theo credentialRef]
    F --> G{deliveryMode}
    G -- WEB_API --> H[Slack Web API với token và channel_id]
    G -- INCOMING_WEBHOOK --> I[POST tới webhook URL đã gắn đích]
    H --> J[Ghi nhận kết quả gửi]
    I --> J
```

Với Slack SDK for Java, lớp tích hợp có thể dùng `MethodsClient` cho Web API và client Incoming Webhook cho webhook. Nên đặt việc chọn installation và credential ở một lớp chuyên trách, ví dụ `SlackInstallationRegistry` hoặc `SlackDestinationResolver`, để các service nghiệp vụ không tự giữ token hay tự ghép channel.

## 5. Chọn cách cài đặt và gửi theo nhu cầu

| Nhu cầu | Hướng triển khai phù hợp | Điều cần xác minh |
|---|---|---|
| Một workspace, một channel cảnh báo cố định | Incoming Webhook | URL thuộc đúng workspace/channel; secret được bảo vệ |
| Nhiều workspace với cấu hình riêng | Bản ghi cài đặt theo workspace; Web API hoặc webhook riêng cho từng đích | Token/URL, `team_id` và `channel_id` phải khớp |
| Định tuyến động theo loại sự kiện hoặc tenant | Web API với bot token và channel ID | `chat:write`, quyền truy cập channel và membership của bot |
| Quản trị app tập trung trong Enterprise Grid | Cài đặt hoặc phê duyệt ở cấp organization theo chính sách quản trị | Workspace nào được phép dùng app và quyền nào được cấp |
| Cập nhật một thread đã có | Web API với `thread_ts` phù hợp; webhook có thể dùng khi đã có ngữ cảnh thread được hỗ trợ | Thread thuộc đúng channel và installation |

Không có lựa chọn nào tự động giải quyết toàn bộ quyền truy cập. Cài đặt tập trung giúp quản trị app, còn ứng dụng vẫn phải xác định đúng workspace và đích gửi cho từng thông báo.

## 6. Quản lý cài đặt và quyền trong môi trường doanh nghiệp

Trước khi triển khai lên Enterprise Grid, nhóm phát triển cần phối hợp với quản trị viên Slack để thống nhất cách phân phối app, workspace nào được bật app, ai được phép cài đặt và quy trình phê duyệt scopes. Việc này đặc biệt quan trọng với thông báo hỗ trợ, sự cố hoặc dữ liệu khách hàng vì một channel sai có thể làm lộ thông tin giữa các nhóm.

Khi cài đặt hoặc cài đặt lại app, hệ thống cần lưu trạng thái và thông tin nhận diện installation mới. Nếu app bị gỡ khỏi workspace, token bị thu hồi hoặc quyền bị thay đổi, các lần gửi tiếp theo phải phản ánh trạng thái đó. Không tiếp tục retry vô hạn một token đã bị thu hồi; hãy đánh dấu installation cần được xử lý và chuyển lỗi tới cơ chế vận hành phù hợp.

Một số nguyên tắc vận hành:

- Dùng nguyên tắc quyền tối thiểu: chỉ yêu cầu scopes cần cho chức năng thông báo.
- Lưu credential theo từng installation hoặc đích gửi; giới hạn dịch vụ và người có quyền đọc secret.
- Không dùng tên workspace/channel làm định danh duy nhất. Lưu ID và cập nhật mapping khi người quản trị thay đổi cấu hình.
- Khi chuyển workspace, đổi channel hoặc cài lại app, xác minh lại `team_id`, `channel_id`, scopes và secret trước khi bật định tuyến.
- Ghi log các ID cần thiết để truy vết, nhưng che token, webhook URL và nội dung nhạy cảm.
- Với app được quản lý tập trung, ghi nhận workspace nào đã được bật và installation nào đang hoạt động để hỗ trợ thu hồi hoặc xoay vòng credential có kiểm soát.

## 7. Kiểm thử ranh giới workspace và organization

Kiểm thử cần xác nhận rằng định tuyến giữ đúng ranh giới ngay cả khi nhiều workspace có cấu trúc tên giống nhau. Có thể dùng hai workspace giả lập trong cùng organization, mỗi workspace có một channel cùng tên `#alerts` nhưng có `team_id` và `channel_id` khác nhau.

Các tình huống quan trọng gồm:

1. **Một workspace:** sự kiện của workspace `T002` được gửi bằng installation và đích `T002/C201`.
2. **Nhiều workspace trong cùng organization:** sự kiện của `T003` không được gửi bằng credential của `T002`, dù cả hai cùng có channel tên `#alerts`.
3. **Thiếu installation:** workspace có trong sự kiện nhưng không có credential hợp lệ; dịch vụ trả lỗi cấu hình và không gửi sang workspace mặc định.
4. **Sai channel hoặc sai workspace:** `team_id` của destination không khớp installation; resolver từ chối gửi.
5. **Bot chưa có quyền truy cập channel:** Slack trả lỗi quyền hoặc channel; dịch vụ ghi nhận lỗi có thể xử lý, không retry liên tục như lỗi mạng tạm thời.
6. **Token hoặc webhook bị thu hồi:** credential không còn hiệu lực; đánh dấu installation cần được cấp quyền lại.
7. **Thread không hợp lệ:** `thread_ts` không thuộc channel đích; không tự động chuyển thông báo sang channel khác.
8. **Cài đặt organization:** chỉ những workspace được quản trị viên cho phép mới được xem là có installation khả dụng trong registry của ứng dụng.

Trong kiểm thử tích hợp, nên kiểm tra cả nội dung Block Kit và metadata định tuyến. Một tin nhắn trình bày đúng nhưng gửi nhầm workspace vẫn là lỗi nghiêm trọng. Với kiểm thử đơn vị, có thể giả lập `SlackDestinationResolver`, `SlackInstallationRegistry` và client gửi để xác nhận credential được chọn theo đúng `team_id`.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Enterprise organization là một workspace lớn | Organization trong Enterprise Grid quản lý nhiều workspace; mỗi workspace vẫn có channel và thành viên riêng |
| Cài app ở cấp organization nghĩa là app có thể gửi tới mọi channel | Còn phụ thuộc workspace được bật app, scopes, membership và quyền truy cập channel |
| `chat:write` cho phép bot gửi tới mọi workspace | Scope chỉ mô tả loại hành động; token vẫn gắn với ngữ cảnh cài đặt và quyền truy cập cụ thể |
| Channel có cùng tên là cùng một đích | Phải định danh bằng workspace và channel ID |
| Một webhook URL dùng chung cho mọi workspace | Mỗi URL có ngữ cảnh cài đặt và cuộc trò chuyện đích; lưu đúng URL cho từng cấu hình |
| Có thể dùng `thread_ts` ở workspace khác | Thread timestamp chỉ có ý nghĩa trong ngữ cảnh channel chứa thread đó |

Khi thiết kế hệ thống thông báo Slack, hãy coi organization là lớp quản trị, workspace là ranh giới cộng tác và installation là ngữ cảnh cấp quyền của ứng dụng. Từ đó, mọi quyết định định tuyến đều dựa trên installation hợp lệ cùng `team_id` và `channel_id`; Incoming Webhooks hoặc Web API chỉ là hai cách vận chuyển thông báo trong ngữ cảnh đã được xác định.
