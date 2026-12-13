# Ảnh hưởng của gói dịch vụ, chính sách quản trị và lưu giữ dữ liệu

## Vì sao cần xét mô hình Slack trước khi tích hợp

Một ứng dụng Java/Spring có thể tạo payload hợp lệ và gọi Slack API đúng cách nhưng thông báo vẫn không tới được người nhận. Workspace có thể không cho phép cài Slack app, bot chưa được mời vào channel, quyền OAuth chưa được phê duyệt hoặc chính sách quản trị giới hạn nơi ứng dụng được đăng nội dung. Ngay cả khi gửi thành công, thông điệp cũng có thể bị xóa theo chính sách lưu giữ dữ liệu của workspace.

Vì vậy, khi thiết kế hệ thống thông báo Slack, cần hiểu ba lớp có liên quan nhưng khác nhau:

1. **Gói dịch vụ (plan)** quyết định những tính năng và khả năng quản lý nào workspace hoặc tổ chức có thể sử dụng.
2. **Chính sách quản trị** quy định những gì người dùng và ứng dụng được phép làm trong workspace, kể cả khi gói dịch vụ có hỗ trợ tính năng đó.
3. **Chính sách lưu giữ dữ liệu (retention)** quy định thông điệp, tệp và dữ liệu liên quan được giữ trong bao lâu, cũng như cách xử lý khi hết thời hạn.

```mermaid
flowchart TD
    A[Ứng dụng Java/Spring] --> B[Slack app và quyền OAuth]
    B --> C{Workspace cho phép?}
    C -->|Có| D[Channel hoặc thread]
    C -->|Không| E[Lỗi quyền hoặc chính sách]
    D --> F[Người nhận xem thông điệp]
    F --> G[Chính sách lưu giữ áp dụng]
    G --> H[Giữ, ẩn hoặc xóa theo cấu hình]
```

Gói dịch vụ tạo ra tập hợp khả năng có thể bật; quản trị viên quyết định cách sử dụng các khả năng đó; retention quyết định vòng đời dữ liệu đã được tạo. Không nên coi ba lớp này là một thiết lập duy nhất.

## Gói dịch vụ ảnh hưởng đến khả năng tích hợp

Slack cung cấp các gói dịch vụ với tập hợp tính năng khác nhau. Tên gói, giới hạn và quyền lợi có thể thay đổi theo thời gian, hợp đồng hoặc loại workspace. Do đó, khi triển khai cần kiểm tra tài liệu gói dịch vụ hiện hành và cấu hình thực tế của tổ chức, thay vì đóng cứng một bảng tính năng theo tên gói vào mã nguồn.

Đối với hệ thống thông báo, những khác biệt có thể ảnh hưởng trực tiếp gồm:

- **Quản lý ứng dụng và tích hợp:** khả năng cài ứng dụng tùy chỉnh, quản lý ứng dụng được phê duyệt, giới hạn tích hợp bên thứ ba và quy trình yêu cầu quyền.
- **Quản trị ở cấp tổ chức:** tổ chức có thể quản lý nhiều workspace với chính sách chung hoặc tập trung hay không, và quản trị viên nào có quyền phê duyệt thay đổi.
- **Bảo mật và tuân thủ:** khả năng sử dụng các công cụ kiểm toán, xuất dữ liệu, quản lý truy cập, eDiscovery hoặc tích hợp DLP có thể phụ thuộc gói dịch vụ và cấu hình bổ sung.
- **Lưu giữ dữ liệu:** mức độ tùy chỉnh thời hạn lưu thông điệp và tệp, cũng như khả năng áp dụng chính sách khác nhau cho các nhóm dữ liệu, có thể khác nhau giữa các gói.
- **Hạn mức sử dụng:** một số tính năng hoặc hoạt động có giới hạn riêng. Hạn mức API cũng chịu quy tắc của Slack theo phương thức và ứng dụng; không nên giả định nâng cấp gói sẽ loại bỏ rate limit.

Đây là các nhóm khả năng cần xác minh, không phải cam kết rằng một tính năng cụ thể luôn thuộc một gói nhất định. Ví dụ, tổ chức có thể mua gói hỗ trợ một tính năng quản trị nhưng vẫn chưa bật tính năng đó, hoặc quản trị viên có thể đặt chính sách nghiêm ngặt hơn quyền mặc định.

### Lập bảng khả năng trước khi triển khai

Trước khi chọn Incoming Webhooks hay Web API, nhóm phát triển nên ghi lại khả năng thực tế của workspace:

| Hạng mục cần xác minh | Câu hỏi cần trả lời | Ảnh hưởng tới ứng dụng |
|---|---|---|
| Cài Slack app | Ai được cài app tùy chỉnh? Có cần phê duyệt không? | Xác định quy trình triển khai và người chịu trách nhiệm cài app |
| Incoming Webhooks | Tổ chức có cho phép bật Incoming Webhooks cho app không? | Xác định có thể gửi tới channel đã cấu hình trước hay không |
| Web API và OAuth | Scope nào được chấp thuận? Có quy trình phê duyệt lại khi thêm scope không? | Xác định phương thức API và thao tác được phép |
| Channel riêng tư | Bot có thể được mời vào channel đích không? Ai có quyền mời? | Quyết định cách cấp quyền và định tuyến cảnh báo |
| DM và Slack Connect | Các loại cuộc trò chuyện này có được phép dùng cho thông báo không? | Tránh chọn đích không được chính sách cho phép |
| Retention và export | Dữ liệu nào được giữ, trong bao lâu, ai có quyền xuất? | Quyết định nội dung được gửi và nơi lưu hồ sơ chính thức |
| Giới hạn API | Các phương thức được dùng có hạn mức nào và cách Slack báo throttling ra sao? | Thiết kế retry, hàng đợi và giám sát |

Thông tin nên được xác nhận với Slack admin hoặc owner của workspace trước khi phát hành. Nếu tổ chức có nhiều workspace, hãy kiểm tra từng workspace đích; không suy luận rằng cài đặt của một workspace tự động áp dụng giống hệt cho workspace khác.

## Chính sách quản trị quyết định ứng dụng được phép làm gì

Slack app có danh tính, OAuth scope và cấu hình riêng. Tuy nhiên, scope được khai báo trong app không đồng nghĩa ứng dụng luôn được phép thực hiện thao tác đó ở mọi channel. Quyền thực tế còn phụ thuộc việc app đã được cài vào workspace, token đang dùng, tư cách thành viên của bot và các chính sách quản trị.

### Phê duyệt ứng dụng và OAuth scope

Quản trị viên có thể giới hạn ai được cài ứng dụng, yêu cầu phê duyệt app mới hoặc xem xét các scope mà app yêu cầu. Khi app cần thêm quyền, quy trình phê duyệt hoặc cài đặt lại có thể cần được thực hiện theo chính sách của tổ chức.

Ví dụ, một ứng dụng chỉ gửi cảnh báo tới channel cố định có thể dùng Incoming Webhooks và không cần yêu cầu một bot token với nhiều scope. Nếu cần gọi `chat.postMessage` để chọn channel động hoặc đăng vào thread, ứng dụng cần Web API cùng scope phù hợp, thường là `chat:write`. Chỉ yêu cầu quyền thật sự cần thiết; scope rộng hơn làm tăng phạm vi mà token có thể thực hiện.

Quản trị viên cũng có thể thu hồi app, thay đổi quyền hoặc gỡ cài đặt app. Vì thế, ứng dụng phải xử lý trường hợp thông tin xác thực không còn hợp lệ hoặc quyền đã bị thu hồi như một lỗi vận hành có thể quan sát được. Không tự động thử một token khác hoặc chuyển cảnh báo sang channel công khai khi bị từ chối quyền.

### Quyền truy cập channel và người nhận

Với Web API, bot thường phải là thành viên của channel đích để đăng thông điệp. Channel riêng tư yêu cầu được mời vào; biết channel ID không cấp quyền truy cập. Một số workspace còn áp dụng quy định riêng về việc ai có thể đăng, ai có thể mời app hoặc liệu app có được dùng trong channel nhất định hay không.

Incoming Webhook thường gắn với channel được chọn khi cấu hình webhook. Điều này giúp đơn giản hóa việc gửi tới một đích cố định, nhưng không thay thế việc kiểm tra ai có quyền tạo, quản lý hoặc thu hồi webhook đó. Webhook URL là bí mật có khả năng cho phép đăng thông điệp vào đích tương ứng, vì vậy cần bảo vệ tương tự credential.

Đối với DM, channel có người dùng bên ngoài hoặc Slack Connect, cần xác minh riêng quyền app và chính sách chia sẻ của tổ chức. Không giả định rằng bot có thể nhắn trực tiếp cho mọi thành viên hoặc đăng vào mọi cuộc trò chuyện mà người dùng có thể truy cập.

### Phân biệt lỗi cấu hình, lỗi quyền và rate limit

Khi Slack từ chối yêu cầu, bộ gửi cần lưu đủ thông tin chẩn đoán an toàn để phân loại nguyên nhân. Một số tình huống thường gặp:

| Tình huống | Nguyên nhân có thể | Cách xử lý phù hợp |
|---|---|---|
| Token không hợp lệ hoặc bị thu hồi | Secret sai, app bị gỡ hoặc quyền bị thay đổi | Kiểm tra secret và trạng thái cài đặt; báo quản trị viên, không retry liên tục |
| Thiếu scope | App chưa được cấp quyền cần cho phương thức API | Đối chiếu scope, xin phê duyệt và cài đặt lại theo quy trình |
| Bot không có trong channel | Bot chưa được mời hoặc channel ID không đúng | Xác minh đích và yêu cầu người có quyền mời bot |
| Thao tác bị chính sách từ chối | Workspace hạn chế app, channel hoặc loại cuộc trò chuyện | Chuyển cho Slack admin xác nhận chính sách và đích được phép |
| Bị giới hạn tốc độ | Gửi quá nhanh hoặc vượt hạn mức của phương thức | Tôn trọng thời gian chờ Slack trả về và xếp hàng gửi lại |

Không nên gom mọi lỗi thành một lần retry giống nhau. Lỗi quyền hoặc cấu hình thường không tự hết sau vài giây; retry dồn dập chỉ tạo thêm tải và log nhiễu. Với HTTP 429, hãy tuân thủ `Retry-After` nếu được trả về, giới hạn số lần thử và dùng backoff cho các lỗi tạm thời phù hợp.

## Chính sách lưu giữ dữ liệu ảnh hưởng tới vòng đời thông báo

Retention quy định dữ liệu Slack được giữ trong bao lâu và xử lý thế nào khi hết thời hạn. Chính sách có thể áp dụng cho thông điệp, tệp đính kèm hoặc các loại dữ liệu khác tùy khả năng của gói dịch vụ và cấu hình workspace. Quản trị viên có thể đặt thời hạn hoặc quy tắc xóa khác nhau theo phạm vi mà Slack hỗ trợ.

Điểm quan trọng đối với hệ thống tích hợp là **Slack không nên mặc nhiên được coi là kho lưu trữ hồ sơ nghiệp vụ lâu dài**. Một thông điệp có thể đã được Slack chấp nhận, được thành viên đọc và sau đó không còn hiển thị vì chính sách retention. Việc tìm lại thông điệp hoặc thread sau này vì vậy có thể không còn khả thi.

### Tách thông báo khỏi hồ sơ nghiệp vụ chính thức

Giả sử hệ thống hỗ trợ khách hàng gửi cảnh báo ticket khẩn cấp vào `#support-oncall`. Workspace chỉ giữ thông điệp trong một khoảng thời gian do tổ chức quy định. Sau khi hết thời hạn, thông điệp có thể bị xóa theo chính sách. Nếu nhóm cần lưu lịch sử xử lý ticket trong nhiều năm, hồ sơ đó phải được lưu trong hệ thống ticket hoặc kho dữ liệu được tổ chức chỉ định.

Một kiến trúc phù hợp thường có hai luồng dữ liệu:

```mermaid
flowchart LR
    A[Sự kiện nghiệp vụ] --> B[Kho sự kiện hoặc hệ thống nguồn]
    A --> C[Bộ gửi thông báo]
    C --> D[Slack channel hoặc thread]
    B --> E[Hồ sơ và lịch sử theo retention của hệ thống nguồn]
    D --> F[Lịch sử Slack theo retention workspace]
```

Ứng dụng nên lưu trạng thái gửi ở hệ thống do mình quản lý nếu nghiệp vụ cần đối soát, chẳng hạn event ID, loại cảnh báo, đích dự kiến, thời điểm gửi và kết quả Slack trả về. Không nhất thiết phải sao chép toàn bộ nội dung nhạy cảm của thông điệp vào log. Hãy xác định rõ nguồn dữ liệu nào là bản ghi chính thức và thời hạn lưu của nguồn đó.

### Giảm dữ liệu nhạy cảm trong thông điệp

Thông điệp Slack có thể được thành viên tìm kiếm, chuyển tiếp, chụp lại hoặc nhìn thấy trên thiết bị cá nhân tùy quyền truy cập và cài đặt. Retention của workspace không đảm bảo mọi bản sao bên ngoài Slack cũng bị xóa. Điều này càng cần chú ý khi gửi vào channel có khách mời hoặc Slack Connect, nơi tổ chức khác có thể áp dụng chính sách riêng.

Nên gửi nội dung tối thiểu để người nhận nhận biết và xử lý sự kiện:

- Mã ticket hoặc mã giao dịch thay vì toàn bộ hồ sơ khách hàng.
- Mức độ nghiêm trọng, trạng thái và mô tả ngắn gọn đã được phân loại.
- Liên kết tới hệ thống nguồn, nơi áp dụng xác thực và phân quyền chi tiết.
- Không đưa mật khẩu, token, thông tin thanh toán hoặc dữ liệu cá nhân nhạy cảm vào text, Block Kit hay trường metadata không cần thiết.

Ví dụ, thay vì đưa toàn bộ nội dung trao đổi của khách hàng vào Slack, thông báo có thể ghi “Ticket `SUP-4821` chuyển sang mức khẩn cấp” và liên kết tới màn hình ticket. Người nhận cần đăng nhập hệ thống nguồn để xem thông tin chi tiết theo quyền của họ.

### Export, eDiscovery, legal hold và các yêu cầu tuân thủ

Một số tổ chức cần xuất dữ liệu, kiểm tra lịch sử trao đổi, đáp ứng yêu cầu pháp lý hoặc giữ dữ liệu trong thời gian có legal hold. Các khả năng này phụ thuộc gói dịch vụ, cấu hình, công cụ tuân thủ được cấp và chính sách của tổ chức. Không nên tự suy ra rằng có thể xuất mọi tin nhắn, tệp hoặc dữ liệu của mọi channel chỉ vì workspace có gói trả phí.

Nhóm phát triển cần phối hợp với quản trị viên và bộ phận phụ trách tuân thủ để làm rõ:

- Những channel nào được phép nhận dữ liệu thuộc từng mức phân loại.
- Dữ liệu Slack nào thuộc phạm vi lưu giữ hoặc xuất dữ liệu của tổ chức.
- Log và bản ghi gửi do ứng dụng Java/Spring tạo ra phải lưu ở đâu, ai được truy cập và xóa khi nào.
- Cách xử lý khi có yêu cầu xóa dữ liệu, thu hồi quyền hoặc giữ dữ liệu phục vụ điều tra.

Chính sách retention của Slack và chính sách lưu trữ của ứng dụng là hai phạm vi riêng. Cần thiết kế và vận hành chúng nhất quán với quy định nội bộ và nghĩa vụ pháp lý áp dụng.

## Đưa chính sách vào thiết kế Java/Spring

Không nên rải tên gói Slack, thời hạn retention hoặc giả định về quyền workspace vào nhiều nhánh logic. Hãy cấu hình đích, bật/tắt thông báo và mức chi tiết nội dung ở một nơi; lưu token và webhook URL trong secret store; để chính sách quản trị do workspace kiểm soát.

Ví dụ cấu hình ứng dụng:

```yaml
notifications:
  slack:
    enabled: true
    destinations:
      support: ${SLACK_SUPPORT_CHANNEL_ID}
      oncall: ${SLACK_ONCALL_CHANNEL_ID}
    include-sensitive-details: false
    max-attempts: 4
    # Secret được nạp từ secret manager hoặc biến môi trường bảo mật.
    bot-token: ${SLACK_BOT_TOKEN}
```

Đây là ví dụ cấu hình minh họa; cách bind property cụ thể tùy cấu trúc ứng dụng. Không commit giá trị token thật vào repository. Channel ID là cấu hình định tuyến, còn quyền sử dụng channel vẫn do Slack kiểm soát.

Một lớp chính sách nội dung có thể giới hạn những trường được đưa vào Slack:

```java
public record SlackAlertMessage(
    String title,
    String summary,
    String sourceUrl
) {}

public SlackAlertMessage toSlackMessage(SupportAlert alert) {
    return new SlackAlertMessage(
        "Ticket cần được chú ý",
        "Ticket " + alert.ticketId() + " đang ở mức " + alert.severity(),
        alert.ticketUrl().toString()
    );
}
```

Ví dụ chỉ đưa mã ticket, mức độ và liên kết vào thông điệp. Trong ứng dụng thực tế, cần kiểm tra URL thuộc domain tin cậy, tránh đưa thông tin không được phân loại vào summary và bảo đảm người nhận có quyền xem trang đích.

### Các nguyên tắc vận hành

1. **Xác minh workspace trước khi phát hành:** ghi nhận gói dịch vụ, workspace đích, người phê duyệt app, scope được cấp và channel được phép nhận cảnh báo.
2. **Cấp quyền tối thiểu:** chỉ bật phương thức gửi và OAuth scope cần thiết; không dùng token của người dùng cá nhân nếu bot token đáp ứng yêu cầu.
3. **Coi thay đổi quản trị là thay đổi cấu hình vận hành:** khi app bị thu hồi, scope thay đổi hoặc bot bị xóa khỏi channel, phát cảnh báo vận hành và hướng dẫn khắc phục rõ ràng.
4. **Tôn trọng rate limit:** xếp hàng, giới hạn số lần retry và áp dụng thời gian chờ do Slack trả về; không xem nâng cấp gói là cách xử lý mặc định cho HTTP 429.
5. **Lưu hồ sơ ở đúng hệ thống:** Slack dùng để truyền tín hiệu và phối hợp; hệ thống nguồn hoặc kho được phê duyệt giữ hồ sơ cần lưu lâu dài.
6. **Kiểm soát dữ liệu đầu ra:** chỉ gửi thông tin tối thiểu, dùng liên kết có xác thực và kiểm tra quyền của người nhận.
7. **Kiểm thử bằng workspace thử nghiệm:** xác minh app installation, scope, quyền channel, webhook, Web API, thread và hành vi khi bị từ chối quyền trước khi bật ở môi trường thật.

## Ví dụ tình huống tổng hợp

Một tổ chức có nhiều workspace và yêu cầu gửi cảnh báo vận hành vào channel on-call. Nhóm phát triển cần thực hiện các bước sau:

1. Hỏi Slack admin workspace nào là đích chính thức và ai phê duyệt Slack app.
2. Xác nhận workspace cho phép Incoming Webhooks hay yêu cầu Web API; nếu dùng Web API, thống nhất scope tối thiểu và cách mời bot vào channel.
3. Xác nhận channel on-call có được phép nhận loại dữ liệu cảnh báo dự kiến hay không, đặc biệt khi channel có khách mời hoặc thành viên từ tổ chức khác.
4. Làm rõ retention của thông điệp và tệp, yêu cầu export hoặc legal hold, cùng hệ thống nào lưu hồ sơ sự cố chính thức.
5. Cấu hình ứng dụng để gửi mã sự cố, mức độ và liên kết đã xác thực; lưu event ID và kết quả gửi trong hệ thống nguồn theo chính sách lưu trữ nội bộ.
6. Thử các trường hợp token bị thu hồi, bot bị xóa khỏi channel, scope không đủ, channel không hợp lệ và HTTP 429. Đảm bảo lỗi được phân loại, có thể quan sát và không tạo vòng lặp gửi lại vô hạn.

Kết quả là thông báo chỉ được gửi tới workspace và channel đã được phê duyệt, nội dung tuân theo phân loại dữ liệu, còn lịch sử nghiệp vụ được lưu ở nơi đáp ứng yêu cầu lưu giữ của tổ chức.

## Kết luận

Gói dịch vụ xác định khả năng Slack có thể cung cấp; chính sách quản trị quyết định ứng dụng nào và thao tác nào được phép; retention quyết định dữ liệu Slack tồn tại trong bao lâu. Một tích hợp Java/Spring đáng tin cậy phải xác minh cả ba lớp, xử lý quyền và rate limit rõ ràng, gửi dữ liệu tối thiểu và giữ hồ sơ nghiệp vụ trong hệ thống có chính sách lưu trữ phù hợp. Khi gói dịch vụ hoặc chính sách workspace thay đổi, cần rà soát lại cấu hình và kiểm thử luồng gửi trước khi tiếp tục vận hành.
