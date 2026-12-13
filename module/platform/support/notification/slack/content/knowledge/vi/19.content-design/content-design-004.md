# Liên kết đến nguồn dữ liệu hoặc trang nghiệp vụ có thẩm quyền

## Thông báo nên dẫn người nhận tới nơi có dữ liệu chính thức

Thông báo Slack giúp người nhận biết điều gì vừa xảy ra và quyết định có cần hành động hay không. Slack không nên trở thành nơi lưu bản sao chính thức của ticket, incident, đơn hàng hoặc trạng thái triển khai. Nguồn dữ liệu có thẩm quyền vẫn nằm trong hệ thống nghiệp vụ chịu trách nhiệm quản lý đối tượng đó.

Với hệ thống Java/Spring gửi thông báo hỗ trợ, mỗi message nên có một phần tóm tắt đủ để người nhận hiểu sự kiện và một liên kết ổn định dẫn tới trang nghiệp vụ tương ứng. Khi người nhận mở link, ứng dụng nguồn hiển thị trạng thái hiện tại, lịch sử và các thao tác được phép theo quyền của họ.

Ví dụ, một cảnh báo ticket có thể hiển thị mã ticket, mức độ ưu tiên, trạng thái và người phụ trách. Liên kết “Mở ticket SUP-4821” đưa người nhận tới trang ticket trong hệ thống hỗ trợ. Nếu trạng thái thay đổi sau khi Slack message được gửi, trang nguồn hiển thị trạng thái mới nhất; thông điệp Slack chỉ là bản tóm tắt tại thời điểm phát sự kiện.

```mermaid
flowchart TD
    A[Hệ thống nghiệp vụ phát sự kiện] --> B[Notification service tạo bản tóm tắt]
    B --> C[Tạo link từ ID đối tượng và base URL tin cậy]
    C --> D[Gửi Slack message hoặc Block Kit]
    D --> E[Người nhận mở link]
    E --> F[Ứng dụng nguồn xác thực người dùng]
    F --> G[Kiểm tra quyền trên đối tượng]
    G --> H[Hiển thị dữ liệu có thẩm quyền]
```

Thiết kế này có ba lợi ích: giảm dữ liệu trùng lặp trong Slack, giúp người nhận xem thông tin mới nhất và giữ các thao tác thay đổi dữ liệu ở đúng hệ thống có quy tắc nghiệp vụ.

## Xác định nguồn dữ liệu có thẩm quyền

Một nghiệp vụ có thể xuất hiện trong nhiều hệ thống: ticket được đồng bộ sang dashboard, incident được gửi tới Slack, báo cáo được lưu trong data warehouse và một bản tóm tắt được gửi qua email. Không phải hệ thống nào cũng là nguồn chính thức cho mọi trường dữ liệu.

Trước khi tạo link, nhóm phát triển cần xác định hệ thống nào chịu trách nhiệm cho từng loại đối tượng và thao tác. Ví dụ:

| Đối tượng hoặc dữ liệu | Nguồn có thẩm quyền nên dẫn tới | Vai trò của Slack |
|---|---|---|
| Ticket hỗ trợ | Trang ticket trong support platform | Hiển thị mã, mức độ, trạng thái tại thời điểm cảnh báo và link mở ticket |
| Incident vận hành | Trang incident trong hệ thống incident management | Tóm tắt tác động, severity và link tới timeline/owner |
| Trạng thái deployment | Trang release hoặc deployment trong CI/CD | Nêu môi trường, phiên bản và kết quả; link tới lần triển khai cụ thể |
| Trạng thái dịch vụ | Trang status hoặc dashboard vận hành chính thức | Hiển thị tín hiệu cần chú ý; link tới biểu đồ và lịch sử sự cố |
| Hồ sơ khách hàng | CRM hoặc hệ thống quản lý khách hàng được phê duyệt | Chỉ hiển thị ID tham chiếu cần thiết; link tới hồ sơ có kiểm tra quyền |

Không nên dẫn tới một bản export, ảnh chụp dashboard hoặc trang tìm kiếm chung nếu đã có trang chi tiết ổn định cho đối tượng. Một trang có thẩm quyền cần trả lời được: đối tượng nào đang được xem, trạng thái hiện tại là gì, dữ liệu thuộc tenant nào và người dùng có quyền thực hiện thao tác nào.

### Phân biệt bản tóm tắt sự kiện và trạng thái hiện tại

Thông báo thường được tạo từ một sự kiện tại thời điểm `occurred_at`. Khi người nhận mở link vài phút hoặc vài giờ sau, trạng thái đối tượng có thể đã thay đổi.

Vì vậy, cần phân biệt:

- **Snapshot trong thông báo:** những dữ liệu được ghi nhận tại thời điểm phát sự kiện, dùng để giải thích vì sao cảnh báo được tạo.
- **Dữ liệu hiện tại ở trang nguồn:** trạng thái mới nhất sau các cập nhật tiếp theo.
- **Lịch sử hoặc event detail:** bản ghi bất biến cho biết điều gì đã xảy ra tại một thời điểm, cần thiết khi kiểm toán hoặc điều tra.

Ví dụ, Slack thông báo “Ticket SUP-4821 được nâng lên P1”. Khi người nhận mở ticket, ticket có thể đã được hạ về P2 sau khi phân loại lại. Trang nguồn cần hiển thị trạng thái hiện tại và, nếu cần, lịch sử thay đổi ghi nhận lần nâng mức độ trước đó. Không nên thay đổi nội dung message cũ để giả vờ sự kiện P1 chưa từng xảy ra.

Nếu nghiệp vụ cần kiểm toán, link có thể trỏ tới trang event detail hoặc phiên bản lịch sử có ID riêng. Không dùng một URL chung chỉ hiển thị trạng thái mới nhất khi người nhận cần bằng chứng về trạng thái tại thời điểm phát cảnh báo.

## Thiết kế URL ổn định cho đối tượng nghiệp vụ

Một liên kết có thẩm quyền nên được tạo từ base URL tin cậy của ứng dụng và ID đối tượng đã được xác thực. Ví dụ:

```text
https://support.example.com/tickets/SUP-4821
https://ops.example.com/incidents/INC-2048
https://deploy.example.com/projects/payments/deployments/dep-93a1
```

URL nên có các đặc điểm sau:

- **Canonical:** mỗi đối tượng có một địa chỉ chính thức, tránh nhiều link khác nhau cho cùng một ticket.
- **Ổn định:** không phụ thuộc vào hostname tạm thời, pod, IP nội bộ hoặc URL chỉ có hiệu lực trong một phiên làm việc.
- **Có ngữ nghĩa:** đường dẫn thể hiện loại đối tượng và định danh dễ nhận biết.
- **Được bảo vệ:** trang đích xác thực người dùng và kiểm tra quyền trên đối tượng ở mỗi lần truy cập.
- **Không chứa credential:** không nhúng access token, session ID, API key hoặc signed URL vào path/query.
- **Phân biệt môi trường:** link staging không được tạo từ base URL production và ngược lại.

Ưu tiên URL tới trang giao diện nghiệp vụ mà con người có thể sử dụng. Không dẫn người nhận tới endpoint API nội bộ như `/api/v1/tickets/SUP-4821` nếu mục đích là để họ xem hoặc xử lý ticket. API endpoint có thể trả JSON, yêu cầu credential riêng hoặc thay đổi theo phiên bản; nó không phải trải nghiệm người dùng có thẩm quyền.

### Dùng ID thay vì tên hoặc dữ liệu do người dùng nhập

Tên ticket, tiêu đề incident hoặc tên khách hàng có thể chứa dấu cách, dấu `/`, ký tự đặc biệt hoặc nội dung không đáng tin cậy. Không ghép trực tiếp các giá trị đó vào URL.

Hãy dùng ID có định dạng được kiểm tra. Nếu hệ thống cần slug để URL dễ đọc, slug chỉ nên là phần phụ; backend vẫn phải tra cứu và phân quyền theo ID chuẩn. Không coi slug là bằng chứng quyền truy cập.

### Tránh URL tạm thời và redirect không kiểm soát

Không dùng URL từ request người dùng hoặc payload sự kiện làm đích link trực tiếp. Nếu dữ liệu có thể cung cấp hostname tùy ý, kẻ tấn công có thể biến thông báo thành link lừa đảo hoặc open redirect.

Không dùng URL tạm thời từ:

- Localhost, địa chỉ IP của container hoặc máy phát triển.
- Hostname nội bộ chỉ truy cập được từ một pod hoặc VPN riêng mà người nhận không có.
- URL ký có thời hạn ngắn nếu trang nghiệp vụ có thể tạo link canonical yêu cầu đăng nhập.
- URL có query string chứa token hoặc dữ liệu xác thực.

Nếu ứng dụng có nhiều tenant hoặc môi trường, hãy chọn base URL từ cấu hình được quản trị, không lấy từ `Host` header của request đến notification service.

## Xác thực và phân quyền tại trang đích

Một liên kết trong Slack không nên là cơ chế cấp quyền. Người nhận có thể chuyển tiếp URL, sao chép nó sang trình duyệt khác hoặc mở từ thiết bị chưa đăng nhập. Vì vậy, trang nguồn phải kiểm tra danh tính và quyền mỗi khi truy cập.

Luồng truy cập thông thường:

1. Người nhận mở link từ Slack.
2. Ứng dụng nguồn kiểm tra phiên đăng nhập hoặc chuyển tới quy trình SSO.
3. Sau khi xác thực, ứng dụng xác định tenant và tài khoản nội bộ của người dùng.
4. Backend tải đối tượng bằng ID từ URL.
5. Backend kiểm tra người dùng có quyền xem đối tượng trong tenant đó không.
6. Chỉ sau khi kiểm tra thành công, ứng dụng mới trả dữ liệu hoặc cho phép thao tác.

Không dựa vào việc người dùng thuộc Slack channel để cho phép họ đọc ticket. Slack membership và quyền trong support platform là hai hệ thống phân quyền khác nhau. Nếu cần ánh xạ Slack user ID sang tài khoản nội bộ, ánh xạ đó phải được xác minh và quản lý; không tin một `user_id` trong query string hoặc message payload.

### Deep link và chuyển hướng sau đăng nhập

Nếu người nhận chưa đăng nhập, ứng dụng có thể chuyển họ tới SSO rồi quay lại trang ticket. Tham số return URL phải được giới hạn trong cùng ứng dụng hoặc allowlist route nội bộ. Không nhận một URL redirect đầy đủ tùy ý từ Slack message hay người dùng.

Sau khi đăng nhập, backend vẫn phải kiểm tra quyền trên ticket. Một URL hợp lệ và một phiên đăng nhập hợp lệ chưa đủ nếu người dùng không thuộc tenant hoặc không có quyền xem đối tượng.

Nếu người dùng không có quyền, trang nguồn nên hiển thị thông báo phù hợp và hướng dẫn yêu cầu quyền qua quy trình chính thức. Không trả về dữ liệu một phần, tiêu đề ticket hoặc tên khách hàng chỉ vì ID tồn tại.

## Đưa link vào Slack text và Block Kit

Slack hỗ trợ link trong mrkdwn theo dạng `<URL|nhãn>`. Nhãn nên nói rõ hành động và đối tượng, ví dụ “Mở ticket SUP-4821”, thay vì “Click here”.

Ví dụ text:

```text
*Ticket SUP-4821 cần được xử lý*
Mức độ: *P1 - Critical*
Trạng thái tại thời điểm cảnh báo: Open
Nguồn chính thức: <https://support.example.com/tickets/SUP-4821|Mở ticket SUP-4821>
```

Trong Block Kit, có thể dùng `button` với thuộc tính `url` để tạo hành động mở trang:

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Mở ticket SUP-4821"
      },
      "url": "https://support.example.com/tickets/SUP-4821",
      "action_id": "ticket_open"
    }
  ]
}
```

Button URL mở trang trong trình duyệt. Nếu cần backend nhận thao tác nghiệp vụ như “Nhận xử lý” hoặc “Đóng incident”, dùng interaction với `action_id` và kiểm tra quyền tại backend; không dùng link GET để thực hiện thay đổi trạng thái chỉ bằng cách mở URL.

### Chọn nhãn link rõ ràng

Nhãn link nên cho người nhận biết:

- Hành động: mở, xem lịch sử, xem deployment hoặc kiểm tra dashboard.
- Đối tượng: ticket, incident, deployment hoặc dịch vụ nào.
- Định danh ngắn: `SUP-4821`, `INC-2048` hoặc phiên bản triển khai.

Tránh nhãn chung như “Xem thêm” nếu message có nhiều link. Nếu có nhiều nguồn, ghi rõ nguồn chính thức và mục đích từng link.

### Text fallback khi dùng blocks

Khi gửi Block Kit, trường `text` cấp cao nhất nên có bản tóm tắt và link quan trọng nếu cần hỗ trợ notification hoặc client không hiển thị đầy đủ blocks. Nội dung fallback phải có nghĩa độc lập, không chỉ ghi “Có một cảnh báo mới”.

Nếu link nhạy cảm không cần preview, có thể tắt unfurl khi gọi `chat.postMessage`. Tắt preview chỉ thay đổi cách Slack hiển thị link; nó không thay thế xác thực hoặc phân quyền tại trang nguồn.

## Tạo link an toàn trong Java/Spring

Base URL nên được quản lý bằng cấu hình theo môi trường. Ví dụ:

```yaml
notifications:
  links:
    support-base-url: ${SUPPORT_BASE_URL}
    operations-base-url: ${OPERATIONS_BASE_URL}
```

Không lưu hostname do người dùng gửi vào database rồi dùng trực tiếp làm base URL. Giá trị cấu hình cần được kiểm soát qua quy trình triển khai và chỉ cho phép scheme/host đã được phê duyệt.

Ví dụ một factory tạo ticket link:

```java
@Component
public class SupportLinkFactory {
    private static final Pattern TICKET_ID =
        Pattern.compile("[A-Z0-9-]{1,32}");

    private final URI supportBaseUrl;

    public SupportLinkFactory(
            @Value("${notifications.links.support-base-url}") URI supportBaseUrl) {
        validateBaseUrl(supportBaseUrl);
        this.supportBaseUrl = supportBaseUrl;
    }

    public URI ticket(String ticketId) {
        if (ticketId == null || !TICKET_ID.matcher(ticketId).matches()) {
            throw new IllegalArgumentException("Invalid ticket ID");
        }

        return UriComponentsBuilder.fromUri(supportBaseUrl)
            .pathSegment("tickets", ticketId)
            .build()
            .encode()
            .toUri();
    }

    private static void validateBaseUrl(URI baseUrl) {
        if (!"https".equalsIgnoreCase(baseUrl.getScheme())
                || baseUrl.getHost() == null
                || baseUrl.getUserInfo() != null
                || baseUrl.getQuery() != null
                || baseUrl.getFragment() != null) {
            throw new IllegalArgumentException("Untrusted support base URL");
        }
    }
}
```

Đây là ví dụ minh họa; dự án cần kiểm tra host theo allowlist cấu hình cụ thể, giới hạn port và quy tắc path prefix nếu có. `pathSegment` giúp mã hóa từng đoạn đường dẫn, nhưng ID vẫn nên được kiểm tra theo định dạng nghiệp vụ. Không nối chuỗi tùy tiện hoặc dùng `URLEncoder` cho toàn bộ URL vì nó có thể mã hóa sai dấu phân cách của URL.

### Định dạng link trong mrkdwn

Sau khi factory tạo URI, formatter có thể tạo link Slack:

```java
public String ticketLink(String ticketId, URI ticketUri) {
    String label = "Mở ticket " + escapeSlackText(ticketId);
    return "<" + ticketUri.toASCIIString() + "|" + label + ">";
}

private String escapeSlackText(String value) {
    return value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Chỉ đưa URI đã được factory tạo từ base URL tin cậy vào cú pháp link. Hàm escape trên dành cho nhãn văn bản, không áp dụng lên toàn bộ chuỗi mrkdwn sau khi đã ghép. Nếu nhãn chứa dữ liệu tùy ý do người dùng nhập, cân nhắc dùng `plain_text` trong Block Kit thay vì chèn trực tiếp vào mrkdwn.

## Giữ link đúng tenant và đúng môi trường

Trong hệ thống multi-tenant, cùng một ticket ID có thể chỉ có ý nghĩa trong tenant cụ thể hoặc được lặp ở nhiều hệ thống. Link phải đưa người nhận tới đúng tenant và đúng bản ghi.

Một số nguyên tắc:

- Xác định tenant từ dữ liệu nghiệp vụ đã được xác thực, không từ tham số URL do người gửi thông báo tự chọn.
- Dùng route có tenant context được quản lý bởi ứng dụng; backend vẫn kiểm tra quyền và tenant sau khi mở.
- Nếu mỗi tenant có hostname riêng, ánh xạ tenant tới hostname qua registry tin cậy.
- Không đưa secret hoặc mã phiên vào subdomain/path/query để “chọn tenant”.
- Tách base URL development, staging và production; không để thông báo production trỏ tới staging.
- Với Slack Connect hoặc channel có thành viên bên ngoài, kiểm tra audience trước khi gửi link tới hệ thống nội bộ.

Nếu người nhận mở link từ thiết bị bên ngoài VPN, ứng dụng cần có quy trình truy cập hợp lệ như SSO hoặc access gateway. Không thay link bằng một URL công khai chỉ để tránh yêu cầu VPN nếu dữ liệu không được phép công khai.

## Link tới trang nghiệp vụ hay API endpoint?

Người nhận thông báo thường cần trang giao diện, không phải API response. Hãy phân biệt rõ:

| Đích | Dùng khi nào | Lưu ý |
|---|---|---|
| Trang chi tiết nghiệp vụ | Người nhận cần xem và thao tác ticket/incident | Phải xác thực và kiểm tra quyền đối tượng |
| Trang lịch sử/event detail | Cần kiểm toán hoặc xem trạng thái tại thời điểm phát sự kiện | Nên dùng event/version ID ổn định |
| Dashboard | Cần quan sát nhiều tín hiệu liên quan | Deep link nên giữ bộ lọc/đối tượng có ý nghĩa nhưng không chứa credential |
| API endpoint | Chỉ dành cho tích hợp máy-máy có xác thực riêng | Không nên gửi như link thao tác cho người dùng Slack |
| Trang tài liệu hướng dẫn | Người nhận cần quy trình xử lý hoặc runbook | Dùng nguồn tài liệu được duy trì và có quyền truy cập phù hợp |

Một runbook có thể là nguồn có thẩm quyền cho cách xử lý, còn ticket system là nguồn có thẩm quyền cho trạng thái ticket. Nếu message cần cả hai, ghi nhãn rõ “Mở ticket” và “Runbook xử lý”, không trộn chúng thành một link chung.

## Xử lý khi nguồn hoặc đối tượng không còn tồn tại

Link có thể được mở sau khi ticket đã bị xóa, incident đã được hợp nhất hoặc dự án đã kết thúc. Trang nguồn cần trả kết quả có ý nghĩa thay vì chuyển hướng sang một đối tượng gần giống.

Các trường hợp cần xác định:

- **Đối tượng đã đóng:** vẫn hiển thị trang chi tiết hoặc lịch sử, nhưng khóa các thao tác không còn hợp lệ.
- **Đối tượng đã hợp nhất:** hiển thị trang cũ với liên kết tới đối tượng thay thế và lý do hợp nhất nếu chính sách cho phép.
- **Đối tượng đã xóa theo retention:** hiển thị thông báo không còn dữ liệu hoặc trang tombstone tối thiểu; không phục hồi bản sao từ Slack ngoài quy trình.
- **Người dùng mất quyền:** từ chối truy cập và hướng dẫn yêu cầu quyền.
- **Ứng dụng nguồn tạm thời không khả dụng:** hiển thị trang lỗi có mã tham chiếu hoặc trạng thái dịch vụ, không tạo một URL dự phòng công khai.

Notification service nên lưu event ID và source ID để vận hành có thể truy vết link đã gửi. Nếu route thay đổi, hệ thống nguồn nên duy trì redirect nội bộ có kiểm soát hoặc version route trong thời gian chuyển đổi; tránh làm hỏng toàn bộ message lịch sử.

## Kiểm thử liên kết có thẩm quyền

Kiểm thử không chỉ xác nhận chuỗi URL đúng định dạng. Cần xác minh rằng người nhận đúng đối tượng, đúng tenant và đúng quyền khi mở link.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Ticket ID hợp lệ | Link dẫn tới đúng trang ticket trong support platform |
| Ticket ID chứa `/`, `?` hoặc ký tự ngoài pattern | Factory từ chối hoặc xử lý theo quy tắc ID; không làm thay đổi route |
| Base URL không dùng HTTPS hoặc có user-info/query bất thường | Cấu hình bị từ chối khi khởi động |
| Base URL trỏ tới hostname không nằm trong allowlist | Không tạo link và phát sinh lỗi cấu hình |
| Người dùng chưa đăng nhập | Được chuyển tới SSO rồi quay lại route hợp lệ |
| Người dùng đã đăng nhập nhưng không có quyền xem ticket | Trang nguồn từ chối, không tiết lộ dữ liệu |
| User thuộc tenant khác | Backend không trả dữ liệu của tenant đích |
| Ticket thay đổi trạng thái sau khi Slack gửi | Trang hiển thị trạng thái hiện tại và lịch sử phù hợp |
| Event cần kiểm toán | Link event detail hiển thị bản ghi lịch sử đúng thời điểm |
| URL nguồn bị thay đổi route | Redirect nội bộ có kiểm soát hoặc route cũ được duy trì theo chính sách |
| Slack message có blocks | Button URL và text fallback cùng trỏ tới đúng đối tượng |
| Link được chuyển tiếp sang người không có quyền | Người đó vẫn bị từ chối tại hệ thống nguồn |

Unit test cho `LinkFactory` nên kiểm tra scheme, host, port, path segment và ID. Integration test cho trang nguồn nên kiểm tra quyền object-level, tenant isolation và luồng SSO. Có thể dùng workspace staging để xác minh nhãn link, button và trải nghiệm mở từ Slack desktop/mobile.

## Ví dụ một thông báo hoàn chỉnh

Một cảnh báo ticket có thể giữ nội dung ngắn và dẫn tới nguồn chính thức:

```text
*Ticket SUP-4821 cần được xử lý*
Mức độ tại thời điểm cảnh báo: *P1 - Critical*
Trạng thái tại thời điểm cảnh báo: Open
Người phụ trách: Chưa được gán
Nguồn chính thức: <https://support.example.com/tickets/SUP-4821|Mở ticket SUP-4821>
```

Nếu dùng Block Kit, có thể đặt tiêu đề và các trường tóm tắt trong `section`, sau đó thêm button “Mở ticket SUP-4821”. Trường `text` fallback cấp cao nhất nên giữ mã ticket, mức độ và URL/nhãn link cần thiết để người nhận vẫn hiểu nội dung khi blocks không hiển thị.

Thông báo không cần sao chép toàn bộ mô tả khách hàng hoặc lịch sử trao đổi. Người nhận có thể mở trang nguồn nếu có quyền. Cách này giúp Slack channel gọn hơn và giảm nguy cơ một bản sao cũ tiếp tục được xem như dữ liệu chính thức.

## Checklist trước khi phát hành

- [ ] Mỗi loại đối tượng có hệ thống nguồn và trang nghiệp vụ có thẩm quyền được xác định.
- [ ] Message phân biệt snapshot tại thời điểm sự kiện với trạng thái hiện tại.
- [ ] Link được tạo từ base URL tin cậy theo môi trường, không lấy hostname từ payload người dùng.
- [ ] URL dùng ID đối tượng đã kiểm tra; không ghép tiêu đề hoặc tên người dùng tùy ý vào path.
- [ ] Link dẫn tới giao diện nghiệp vụ hoặc event detail phù hợp, không trỏ nhầm API endpoint.
- [ ] Trang nguồn xác thực người dùng và kiểm tra quyền trên đối tượng cùng tenant.
- [ ] SSO return URL và redirect được giới hạn trong hostname/route được phép.
- [ ] URL không chứa token, session ID, API key hoặc signed credential.
- [ ] Nhãn link nói rõ hành động và đối tượng, ví dụ “Mở ticket SUP-4821”.
- [ ] Block Kit button URL và text fallback trỏ tới cùng nguồn có thẩm quyền.
- [ ] Có cách xử lý đối tượng đã đóng, hợp nhất, xóa hoặc người dùng mất quyền.
- [ ] Unit test bao phủ URL factory; integration test bao phủ tenant và object-level authorization.
- [ ] Audience của Slack channel phù hợp với loại dữ liệu và link được chia sẻ.

## Kết luận

Thông báo Slack nên tóm tắt sự kiện và dẫn người nhận tới nguồn dữ liệu hoặc trang nghiệp vụ có thẩm quyền. Hãy xác định system of record cho từng đối tượng, phân biệt snapshot sự kiện với trạng thái hiện tại, tạo URL canonical từ base URL được quản lý và ID đã xác thực. Trang đích phải tự xác thực người dùng, kiểm tra quyền trên đối tượng và tenant; link không phải credential hay cơ chế phân quyền. Trong Java/Spring, tập trung việc tạo link trong factory, dùng nhãn rõ ràng trong mrkdwn hoặc Block Kit và kiểm thử cả URL lẫn quyền truy cập thực tế. Cách này giữ Slack ở vai trò kênh thông báo, còn dữ liệu và thao tác chính thức vẫn nằm trong hệ thống nghiệp vụ.
