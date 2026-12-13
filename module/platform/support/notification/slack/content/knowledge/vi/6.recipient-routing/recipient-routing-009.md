# Ràng buộc workspace, tenant và người nhận để tránh gửi nhầm

## 1. Vì sao định tuyến cần kiểm tra nhiều lớp?

Một thông báo Slack có thể được tạo đúng nội dung nhưng vẫn gây sự cố nếu được gửi tới sai workspace, sai khách hàng hoặc sai người nhận. Trong ứng dụng Java/Spring phục vụ nhiều tenant, lỗi định tuyến có thể làm lộ dữ liệu nghiệp vụ giữa các khách hàng. Ngay cả khi nội dung không nhạy cảm, cảnh báo vào sai channel cũng khiến đội vận hành bỏ lỡ sự kiện cần xử lý.

Định tuyến vì thế phải xác định được cả ngữ cảnh phát sinh lẫn đích đến. Trước khi gửi, hệ thống cần trả lời:

- Sự kiện thuộc tenant nào trong ứng dụng?
- Tenant đó được liên kết với Slack workspace hoặc installation nào?
- Credential hiện tại được cấp cho workspace nào?
- Loại sự kiện này được phép gửi tới channel hay người dùng nào?
- Người nhận có nằm trong phạm vi truy cập được phép của tenant và workspace không?

Module `SUPPORT_NOTIFICATION_SLACK` xây dựng hệ thống thông báo cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit. Những cơ chế gửi này chỉ vận chuyển message; chúng không tự quyết định message thuộc tenant nào. Ứng dụng phải áp dụng quy tắc định tuyến và kiểm soát quyền trước khi gọi Slack, đồng thời bảo vệ token, xử lý lỗi gửi và kiểm thử các trường hợp gửi nhầm.

## 2. Phân biệt tenant, Slack organization và workspace

Các khái niệm này nằm ở những lớp khác nhau và không nên dùng thay thế cho nhau.

**Tenant** là ranh giới dữ liệu và cấu hình trong ứng dụng của doanh nghiệp. Một tenant thường đại diện cho một khách hàng, một đơn vị kinh doanh hoặc một vùng dữ liệu được quản lý độc lập. Tenant ID do ứng dụng định nghĩa và dùng để phân vùng dữ liệu, quyền truy cập, cấu hình tích hợp và tác vụ nền.

**Slack workspace** là không gian cộng tác nơi có thành viên, channel và ứng dụng được cài đặt. Workspace có định danh riêng, thường được API trả về dưới trường `team_id` trong ngữ cảnh workspace.

**Slack organization** là phạm vi tổ chức, thường gặp trong Slack Enterprise Grid, có thể quản lý nhiều workspace. App có thể được cài theo workspace hoặc theo phạm vi tổ chức tùy mô hình cài đặt và chính sách của Slack.

Một tenant của ứng dụng có thể liên kết với một workspace, nhiều workspace hoặc một installation cấp tổ chức có quy tắc phân phối tới workspace cụ thể. Không nên giả định quan hệ một-một trong mọi hệ thống. Nếu sản phẩm chủ động cho phép một workspace dùng chung cho nhiều tenant, cần có mô hình phân vùng nội dung và quyền riêng được phê duyệt rõ ràng; mặc định an toàn là mỗi đích Slack chỉ được liên kết với một ngữ cảnh tenant đã xác định.

| Định danh | Được quản lý bởi | Dùng để |
| --- | --- | --- |
| `tenantId` | Ứng dụng Java/Spring | Phân vùng dữ liệu, cấu hình và quyền khách hàng. |
| `enterpriseId` | Slack, khi có Enterprise Grid | Nhận diện tổ chức Slack cấp cao. |
| `teamId` | Slack | Nhận diện workspace. |
| `installationId` | Ứng dụng | Nhận diện bản cài đặt Slack và bộ credential được lưu. |
| `channelId` | Slack | Nhận diện channel trong workspace tương ứng. |
| `userId` | Slack | Nhận diện thành viên hoặc bot user trong ngữ cảnh Slack. |

Không dùng tên workspace, tên channel, email hoặc display name làm khóa định tuyến chính. Tên có thể thay đổi, không duy nhất hoặc bị trùng; hãy dùng ID và lưu kèm ngữ cảnh installation/workspace.

## 3. Mô hình định tuyến có ràng buộc

Một luồng định tuyến an toàn có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[Business event or background job] --> B[Resolve trusted tenant context]
    B --> C[Load tenant Slack installation]
    C --> D[Verify workspace and credential context]
    D --> E[Resolve allowed recipient key]
    E --> F{Destination belongs to installation?}
    F -->|Yes| G[Build message and send]
    F -->|No| H[Reject and record routing error]
    G --> I[Verify send response and record delivery]
```

Quy trình nên thực hiện theo thứ tự:

1. Lấy `tenantId` từ ngữ cảnh đã được xác thực của request, sự kiện hoặc tác vụ nền.
2. Tải installation Slack đang hoạt động được gắn với tenant đó.
3. Kiểm tra credential thuộc workspace/organization mong đợi bằng kết quả xác minh đã lưu hoặc quy trình xác minh token phù hợp.
4. Dùng `eventType` và `recipientKey` để tìm destination đã được cho phép.
5. Kiểm tra destination gắn với đúng installation, workspace và tenant.
6. Render message, loại bỏ dữ liệu không được phép chia sẻ, rồi gửi bằng adapter.
7. Ghi nhận trạng thái gửi cùng tenant, installation, event ID và destination ID để truy vết.

Nếu thiếu bất kỳ liên kết bắt buộc nào, hệ thống nên từ chối định tuyến và đưa sự kiện vào trạng thái cần xử lý. Không tự chọn channel mặc định dùng chung hoặc dùng channel đầu tiên tìm thấy trong database.

## 4. Lưu mapping tenant với Slack installation

Thay vì lưu một biến `SLACK_CHANNEL_ID` duy nhất cho toàn bộ ứng dụng, hãy quản lý installation và destination theo tenant. Một mô hình dữ liệu tối thiểu có thể gồm:

| Bảng/đối tượng | Trường quan trọng | Ý nghĩa |
| --- | --- | --- |
| `slack_installation` | `installation_id`, `tenant_id`, `enterprise_id`, `team_id`, `credential_ref`, `status` | Liên kết tenant với installation và secret được quản lý bên ngoài database. |
| `slack_destination` | `destination_id`, `installation_id`, `destination_key`, `destination_type`, `channel_id`, `user_id`, `enabled` | Các channel hoặc người nhận được cho phép trong installation. |
| `notification_event` | `event_id`, `tenant_id`, `event_type`, `recipient_key`, `payload_ref`, `status` | Sự kiện cần gửi và trạng thái phân phối. |
| `slack_delivery` | `event_id`, `installation_id`, `destination_id`, `attempt`, `slack_ts`, `status`, `error_code` | Kết quả gửi tới Slack để truy vết và retry. |

Các ràng buộc dữ liệu quan trọng:

- `installation_id` phải thuộc đúng `tenant_id`.
- `destination_id` phải tham chiếu tới installation chứa destination đó.
- `destination_key` nên duy nhất trong phạm vi installation, không nhất thiết duy nhất toàn hệ thống.
- Một `event_id` phải gắn với tenant phát sinh sự kiện; không cho phép worker đổi tenant khi retry.
- `credential_ref` chỉ là tham chiếu tới secret manager, không phải nơi lưu token dạng rõ.
- Khi installation bị thu hồi hoặc vô hiệu hóa, router phải ngừng sử dụng destination thuộc installation đó.

Nếu một tenant có nhiều workspace, mỗi workspace nên có installation hoặc context riêng và các destination phải thuộc đúng context. Nếu một Slack Enterprise installation phục vụ nhiều workspace, lưu cả enterprise ID và workspace ID liên quan tới từng destination; không suy ra workspace đích chỉ từ enterprise ID.

## 5. Chọn channel bằng khóa định tuyến thay vì dữ liệu tùy ý

Service nghiệp vụ nên phát ra một khóa ngữ nghĩa, chẳng hạn `platform-operations`, `report-operations` hoặc `business-alerts`. Nó không nên nhận trực tiếp channel ID từ request bên ngoài rồi chuyển nguyên giá trị đó tới Slack.

Ví dụ, event có thể chứa:

```json
{
  "eventId": "evt-91d8f0",
  "tenantId": "tenant-42",
  "eventType": "REPORT_EXPORT_FAILED",
  "recipientKey": "report-operations",
  "subjectId": "EXP-8241",
  "severity": "ERROR"
}
```

`tenantId` trong ví dụ phải được gắn vào event từ ngữ cảnh server đã xác thực. Không tin một giá trị tenant do client tự gửi nếu chưa kiểm tra quyền của principal hiện tại. `recipientKey` là khóa logic, router sẽ tra cứu channel ID đã được cho phép trong installation của tenant.

Ví dụ cấu hình theo tenant:

```yaml
slack:
  tenants:
    tenant-42:
      installation-id: inst-42-prod
      expected-team-id: T012AB3CDE
      destinations:
        report-operations: C012REPORT
        platform-operations: C012PLATFORM
    tenant-77:
      installation-id: inst-77-prod
      expected-team-id: T077AB3CDE
      destinations:
        report-operations: C077REPORT
```

Đây là cấu trúc minh họa; trong môi trường production, credential nên được tham chiếu bằng secret manager và mapping thường được quản lý trong database hoặc cấu hình được bảo vệ. Không commit token hoặc webhook URL vào file YAML. Channel ID ví dụ chỉ là dữ liệu giả.

## 6. Ví dụ resolver trong Java/Spring

Đóng gói logic tìm destination trong một thành phần chuyên trách giúp mọi loại thông báo áp dụng cùng một chính sách. Các kiểu dữ liệu có thể mô hình hóa như sau:

```java
public record NotificationContext(
    String tenantId,
    String eventId,
    String eventType,
    String recipientKey
) {}

public record SlackInstallation(
    String installationId,
    String tenantId,
    String enterpriseId,
    String teamId,
    String credentialRef,
    boolean active
) {}

public record SlackDestination(
    String installationId,
    String teamId,
    String channelId
) {}
```

Resolver tra cứu tenant, installation và destination theo khóa đã được cho phép:

```java
@Service
public class SlackDestinationResolver {
    private final SlackInstallationRepository installations;
    private final SlackDestinationRepository destinations;

    public SlackDestinationResolver(
            SlackInstallationRepository installations,
            SlackDestinationRepository destinations) {
        this.installations = installations;
        this.destinations = destinations;
    }

    public SlackDestination resolve(NotificationContext context) {
        SlackInstallation installation = installations
            .findActiveByTenantId(context.tenantId())
            .orElseThrow(() -> new RoutingException("No Slack installation"));

        if (!installation.active()
                || !installation.tenantId().equals(context.tenantId())) {
            throw new RoutingException("Slack installation context mismatch");
        }

        return destinations.findEnabled(
                installation.installationId(),
                context.recipientKey())
            .filter(destination -> destination.installationId()
                .equals(installation.installationId()))
            .filter(destination -> destination.teamId()
                .equals(installation.teamId()))
            .orElseThrow(() -> new RoutingException(
                "Destination is not allowed for this installation"));
    }
}
```

Đây là phác thảo để thể hiện các ràng buộc. Trong triển khai thật, cần xác định cách xử lý khi một tenant có nhiều installation đang hoạt động: context phải chỉ rõ installation mong muốn hoặc router phải áp dụng một chính sách lựa chọn duy nhất, có kiểm tra workspace. Không dùng `findFirst()` trên danh sách installation mà không có quy tắc rõ ràng.

Lớp gửi nhận destination đã được resolver xác minh và lấy credential thông qua `credentialRef`. Không để service nghiệp vụ truyền token, webhook URL hoặc channel ID tự do vào sender. Nếu dùng Incoming Webhooks, destination phải trỏ tới webhook secret được tạo cho đúng channel; nếu dùng Web API, sender dùng bot token của installation và channel ID đã xác minh.

## 7. Định tuyến tới người dùng cụ thể

Một số sự kiện cần thông báo tới người phụ trách, chẳng hạn người yêu cầu tác vụ hoặc người đang xử lý ticket. Khi gửi trực tiếp tới người dùng, cần ánh xạ tài khoản nội bộ sang Slack user ID trong đúng workspace.

Không nên định tuyến chỉ dựa vào email hoặc display name. Email có thể thay đổi, bị ẩn theo chính sách quyền riêng tư hoặc trùng trong dữ liệu liên kết; display name không đảm bảo duy nhất. Hãy lưu mapping đã được xác minh như:

| Ngữ cảnh ứng dụng | Ngữ cảnh Slack | Ghi chú |
| --- | --- | --- |
| `tenantId` + `internalUserId` | `installationId` + `teamId` + `slackUserId` | Liên kết tài khoản trong đúng tenant và workspace. |
| `recipientKey=report-owner` | Slack user ID của người phụ trách | Chỉ sử dụng khi user mapping còn hiệu lực. |
| `recipientKey=report-operations` | Channel ID của nhóm báo cáo | Dùng cho nhóm thay vì một cá nhân. |

Nếu gửi DM qua Web API, ứng dụng thường cần mở hoặc tìm conversation phù hợp rồi gửi tới conversation ID trả về. Quyền và hành vi API cần được kiểm tra theo phương thức Slack đang dùng. Không giả định user ID có thể thay thế trực tiếp channel ID trong mọi phương thức gửi.

Trước khi nhắc tên hoặc mention người dùng trong message, kiểm tra người đó thuộc đúng workspace và có liên quan tới sự kiện. Mention nên được tạo từ Slack user ID đã xác minh, không nối trực tiếp chuỗi do người dùng nhập. Hạn chế mention `@here` hoặc `@channel` vì có thể làm gián đoạn cả nhóm; chỉ sử dụng khi chính sách cảnh báo cho phép.

Nếu user mapping bị thiếu, người dùng đã rời workspace hoặc không còn được phép nhận nội dung, router cần áp dụng fallback đã định nghĩa cho loại sự kiện, ví dụ channel của nhóm phụ trách. Fallback phải được cấu hình theo tenant và được kiểm thử; không chuyển sang DM của một tài khoản mặc định dùng chung.

## 8. Incoming Webhooks và Web API trong định tuyến nhiều tenant

Hai cơ chế gửi có cách gắn đích khác nhau:

| Tiêu chí | Incoming Webhooks | Slack Web API |
| --- | --- | --- |
| Credential | Webhook URL gắn với đích đã chọn | Token của app installation |
| Chọn channel | Router chọn URL webhook đã tạo cho channel đó | Request truyền channel ID đã được cho phép |
| Nhiều tenant | Quản lý webhook riêng theo tenant/workspace/channel | Quản lý installation/token riêng và mapping channel theo tenant |
| Thread | Có thể trả lời thread khi đã có `thread_ts` hợp lệ trong channel gắn với webhook | Có thể gửi `thread_ts` cùng channel ID qua phương thức phù hợp |
| Kiểm tra workspace | Đối chiếu metadata của webhook trong cấu hình; URL không dùng `auth.test` | Có thể xác minh token bằng `auth.test` và đối chiếu workspace/identity |

Không dùng chung một webhook URL hoặc bot token giữa các tenant nếu việc chia sẻ đó không phải một thiết kế cài đặt được kiểm soát. Với Web API, token hợp lệ chưa đủ: bot vẫn cần scope và quyền trong channel. Với webhook, URL phải thuộc đúng workspace và channel. Cả hai cơ chế đều cần kiểm tra installation context trước khi gửi.

## 9. Ngăn gửi nhầm dữ liệu qua Slack Connect và channel dùng chung

Channel Slack Connect có thể có thành viên từ tổ chức bên ngoài. Một channel được nhìn thấy trong workspace không có nghĩa mọi dữ liệu tenant đều được phép chia sẻ ở đó.

Trước khi định tuyến thông tin nhạy cảm tới channel có thành viên bên ngoài, cần có chính sách phân loại dữ liệu và xác nhận channel được phê duyệt cho loại nội dung đó. Ví dụ, cảnh báo tổng quát “tác vụ hoàn tất” có thể được phép chia sẻ, nhưng nội dung chứa tên khách hàng, dữ liệu giao dịch hoặc thông tin cá nhân có thể phải giữ trong hệ thống nội bộ.

Với channel dùng chung cho nhiều nhóm nội bộ, cần xác định rõ nhóm nào có quyền xem từng loại sự kiện. Không suy ra quyền nhận thông báo chỉ từ việc channel tồn tại hoặc bot có thể đăng tin. Quyền gửi của bot và quyền đọc của thành viên là hai vấn đề khác nhau; ứng dụng phải bảo đảm nội dung chỉ tới một đích đã được phê duyệt.

Nên lưu thuộc tính chính sách cho destination, chẳng hạn `allowedEventTypes`, `dataClassification`, `externalMembersAllowed` và `enabled`. Trước khi render, kiểm tra loại sự kiện cùng mức phân loại dữ liệu có tương thích với destination hay không. Nếu không, từ chối gửi hoặc chuyển sang đích nội bộ đã được phê duyệt cho tenant đó.

## 10. Xử lý khi installation hoặc mapping thay đổi

Các liên kết Slack có thể thay đổi khi khách hàng gỡ app, cài lại app, chuyển workspace, đổi channel hoặc thay đổi quyền thành viên. Hệ thống cần có trạng thái cho installation và destination, ví dụ `PENDING`, `ACTIVE`, `SUSPENDED`, `REVOKED`.

Khi app bị gỡ hoặc token bị thu hồi:

1. Đánh dấu installation là không hoạt động hoặc đã thu hồi.
2. Ngừng chọn các destination thuộc installation đó.
3. Giữ lại event chưa gửi trong hàng đợi theo tenant và đánh dấu lỗi định tuyến/xác thực phù hợp.
4. Khi admin cài lại app, tạo hoặc cập nhật installation theo quy trình xác minh mới.
5. Kiểm tra workspace ID, credential, channel membership và mapping trước khi phát lại event còn hợp lệ.

Khi channel bị xóa hoặc bot bị loại khỏi channel, không tiếp tục retry vô hạn cùng một destination. Đánh dấu lỗi cấu hình hoặc quyền, thông báo cho người quản trị qua kênh vận hành thích hợp và chỉ thử lại sau khi mapping hoặc quyền đã được sửa.

Nếu channel được thay thế, không tự chuyển message đang chờ sang channel mới chỉ vì tên channel giống nhau. Người quản trị cần xác nhận destination mới thuộc tenant và workspace đúng, sau đó mới cập nhật mapping. Với các event cũ, cần đánh giá thời hạn và tính nhạy cảm trước khi phát lại.

## 11. Kiểm thử chống gửi nhầm tenant và người nhận

Kiểm thử định tuyến cần chứng minh cả trường hợp đúng lẫn trường hợp bị từ chối. Các test quan trọng gồm:

- **Tenant isolation:** event của tenant A không thể lấy installation hoặc destination của tenant B.
- **Workspace mismatch:** token của workspace A không thể gửi tới channel ID được cấu hình cho workspace B.
- **Installation disabled:** installation đã bị thu hồi hoặc tạm khóa không được chọn làm đích.
- **Unknown recipient key:** `recipientKey` không có mapping phải trả lỗi rõ ràng; không dùng destination mặc định ngoài tenant.
- **Cross-tenant user mapping:** Slack user ID gắn với tenant/workspace khác không được dùng để gửi DM hoặc mention.
- **Channel policy:** destination không cho phép loại event hoặc phân loại dữ liệu đó phải bị từ chối.
- **Slack Connect:** nội dung bị hạn chế không được gửi tới channel có thành viên bên ngoài nếu chưa có phê duyệt.
- **Retry stability:** retry giữ nguyên tenant, installation và event ID ban đầu; không định tuyến lại sang tenant khác.
- **Revocation:** khi app bị gỡ hoặc credential bị thu hồi, hệ thống dừng gửi và ghi nhận trạng thái cần xử lý.

Ví dụ unit test cho ranh giới tenant:

```java
@Test
void mustRejectDestinationFromAnotherTenant() {
    NotificationContext context = new NotificationContext(
        "tenant-42", "evt-91d8f0", "REPORT_EXPORT_FAILED", "report-operations"
    );

    when(installations.findActiveByTenantId("tenant-42"))
        .thenReturn(Optional.of(installationFor("tenant-42", "inst-42", "T012")));
    when(destinations.findEnabled("inst-42", "report-operations"))
        .thenReturn(Optional.of(destinationFor("inst-77", "T077", "C077REPORT")));

    assertThrows(RoutingException.class, () -> resolver.resolve(context));
}
```

Đây là ví dụ minh họa cho một test âm: repository trả về destination có installation/workspace không khớp, resolver phải từ chối. Bộ test thực tế cũng cần xác minh repository query đã lọc theo tenant/installation ngay từ database, tránh tải dữ liệu sai tenant rồi mới dựa vào kiểm tra ở lớp Java.

Trong integration test, sử dụng workspace và channel thử nghiệm riêng cho từng tenant test. Không dùng credential production hoặc channel có dữ liệu khách hàng thật. Log kiểm thử chỉ ghi ID đã được cho phép, trạng thái và mã lỗi; không ghi token hoặc webhook URL.

## 12. Quan sát và truy vết một lần gửi

Mỗi lần gửi nên có một bản ghi delivery liên kết với event và tenant. Các trường hữu ích gồm:

- `eventId`, `tenantId` và `eventType`.
- `installationId`, `enterpriseId` và `teamId` đã chọn.
- `destinationId`, `destinationKey` và loại destination.
- `attempt`, thời điểm gửi, trạng thái và mã lỗi Slack.
- `channelId` cùng timestamp `ts` do Slack trả về nếu có.
- `correlationId` để liên kết với log và trace của tác vụ nguồn.

Không ghi access token, webhook URL hoặc nội dung payload nhạy cảm vào log. Nếu cần điều tra payload, hãy lưu tham chiếu tới bản ghi được kiểm soát truy cập và áp dụng thời hạn lưu giữ. Metric nên phân biệt lỗi định tuyến nội bộ với lỗi Slack API, ví dụ `routing_rejected`, `workspace_mismatch`, `credential_invalid`, `not_in_channel`, `rate_limited` và `delivery_failed`.

Khi điều tra một thông báo xuất hiện sai channel, cần truy vết từ event gốc: tenant nào phát sinh, installation nào được resolver chọn, destination nào được chọn, workspace ID nào được xác minh và Slack response trả channel nào. Không dựa chỉ vào nội dung message hoặc tên channel để kết luận.

## 13. Quy trình định tuyến an toàn

Trước khi đưa tích hợp vào production, hãy xác nhận các điểm sau:

- [ ] Tenant ID được lấy từ ngữ cảnh server đã xác thực và được gắn cố định vào event.
- [ ] Mỗi Slack installation có trạng thái, workspace/organization ID và tham chiếu credential riêng.
- [ ] Destination được lưu trong phạm vi installation và có khóa định tuyến rõ ràng.
- [ ] Router không nhận channel ID hoặc webhook URL tùy ý từ client hay payload không đáng tin cậy.
- [ ] Token được xác minh với workspace mong đợi; webhook được quản lý riêng theo đích đã cấp.
- [ ] Channel và user recipient thuộc đúng workspace, tenant và chính sách dữ liệu.
- [ ] Không dùng fallback toàn cục khi mapping thiếu hoặc không khớp.
- [ ] Retry giữ nguyên tenant và installation context của event gốc.
- [ ] Có test âm cho cross-tenant, workspace mismatch, installation bị thu hồi và destination không hợp lệ.
- [ ] Delivery log có đủ định danh để truy vết nhưng không chứa secret hoặc dữ liệu nhạy cảm.

## 14. Nguyên tắc cần ghi nhớ

Tenant của ứng dụng, Slack organization và Slack workspace là các ranh giới khác nhau. Hãy mô hình hóa quan hệ giữa chúng một cách tường minh và gắn mọi destination với installation cụ thể. Dùng ID ổn định như `tenantId`, `installationId`, `teamId`, `channelId` và `userId`; tránh định tuyến bằng tên hiển thị hoặc dữ liệu client tự cung cấp.

Router phải kiểm tra tenant, credential, workspace và destination trước khi gửi. Incoming Webhooks cần URL riêng cho đích đã được liên kết; Web API cần token của đúng installation và channel ID được cho phép. Với DM, mention và Slack Connect, áp dụng mapping người nhận cùng chính sách dữ liệu riêng. Khi bất kỳ ràng buộc nào không khớp, từ chối gửi và ghi nhận lỗi để xử lý. Các quy tắc này giúp thông báo tới đúng nhóm, giữ ranh giới dữ liệu giữa tenant và tránh biến một lỗi cấu hình thành sự cố rò rỉ thông tin.
