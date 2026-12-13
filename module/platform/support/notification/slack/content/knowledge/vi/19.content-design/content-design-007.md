# Chính sách mention theo mức độ khẩn cấp và trách nhiệm xử lý

Một thông báo Slack có thể được gửi đúng channel nhưng vẫn không tới đúng người cần hành động. Nếu mọi cảnh báo đều dùng `@here`, `@channel` hoặc mention cùng một nhóm, người trực sẽ bị làm phiền bởi thông tin không cần xử lý ngay và dần bỏ qua các cảnh báo quan trọng. Ngược lại, nếu không mention ai trong một sự cố cần phản ứng khẩn cấp, thông báo có thể nằm yên trong channel mà không ai nhận trách nhiệm.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, chính sách mention cần kết hợp **mức độ khẩn cấp**, **nhóm sở hữu dịch vụ**, **vai trò đang trực** và **hành động mong đợi**. Mention là tín hiệu thu hút sự chú ý; nó không thay thế việc định tuyến tới channel đúng, lưu incident, theo dõi xác nhận hoặc escalation. Mục tiêu là gọi đúng người có trách nhiệm ở đúng thời điểm, với phạm vi nhỏ nhất đủ để xử lý sự cố.

## 1. Phân biệt định tuyến và mention

Định tuyến chọn nơi thông báo được đăng. Mention chọn người hoặc nhóm cần được Slack chú ý trong thông báo đó.

| Quyết định | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Routing | Thông báo thuộc channel nào? | `payment-api` production gửi tới `#payments-alerts` |
| Mention | Ai cần phản ứng hoặc theo dõi? | Nhóm on-call Payments được mention khi severity là `CRITICAL` |
| Escalation | Nếu người nhận không xác nhận thì bước tiếp theo là gì? | Sau thời hạn, chuyển tới incident commander hoặc nhóm platform on-call |

Không dùng mention để bù cho route sai. Một cảnh báo database của `inventory-api` gửi nhầm vào channel Payments vẫn là lỗi định tuyến, kể cả khi mention đúng nhóm Platform. Tương tự, không cần mention cả channel chỉ để chắc chắn ai đó nhìn thấy thông báo; hãy xác định nhóm chịu trách nhiệm và cơ chế escalation.

## 2. Chuẩn hóa severity và ý nghĩa hành động

Trước khi quyết định mention, cần có định nghĩa severity nhất quán. Severity phản ánh tác động và mức độ cần phản ứng, không đơn thuần là loại exception hoặc số lần log lỗi.

| Severity | Ý nghĩa | Hành động mong đợi |
| --- | --- | --- |
| `INFO` | Sự kiện thông tin, không cần phản ứng ngay | Ghi nhận hoặc xem trong digest; không mention |
| `WARN` | Có dấu hiệu bất thường nhưng chưa cần người trực xử lý ngay | Nhóm sở hữu có thể theo dõi trong channel; mention chỉ khi có yêu cầu hành động rõ ràng |
| `ERROR` | Chức năng hoặc dịch vụ đang lỗi, cần người phụ trách điều tra | Mention nhóm sở hữu dịch vụ hoặc nhóm hỗ trợ phù hợp |
| `CRITICAL` | Tác động lớn, dịch vụ ngừng hoạt động, mất dữ liệu hoặc có nguy cơ vi phạm SLA nghiêm trọng | Mention on-call đang trực và vai trò chỉ huy sự cố nếu quy trình yêu cầu |

Đừng nâng severity chỉ vì cùng một lỗi xuất hiện nhiều lần. Tần suất có thể là một tín hiệu để nâng mức, nhưng quyết định cần xét tác động, phạm vi người dùng bị ảnh hưởng, thời gian kéo dài và khả năng phục hồi. Quy tắc nâng severity phải được định nghĩa rõ để tránh một đợt log tăng đột biến tự động đánh thức toàn bộ tổ chức.

## 3. Ma trận mention theo severity và trách nhiệm

Một ma trận mẫu cho ứng dụng Java/Spring có thể như sau:

| Severity | Channel | Đối tượng mention | Điều kiện |
| --- | --- | --- | --- |
| `INFO` | Channel thông tin hoặc digest | Không mention | Sự kiện đã được ghi nhận, không cần hành động |
| `WARN` | Channel của nhóm sở hữu | Mặc định không mention | Chỉ mention nhóm owner khi có yêu cầu kiểm tra trước một deadline cụ thể |
| `ERROR` | Channel cảnh báo của dịch vụ | User group sở hữu dịch vụ | Lỗi ảnh hưởng chức năng và cần điều tra trong giờ làm việc hoặc theo SLA |
| `CRITICAL` | Channel incident của dịch vụ hoặc incident command | User group on-call; có thể thêm incident commander | Cần phản ứng ngay và có runbook hoặc bước hành động cụ thể |

Ví dụ trách nhiệm:

- `payment-api`: nhóm Payments sở hữu dịch vụ; nhóm Payments On-call chịu trách nhiệm trực.
- Database dùng chung: nhóm Database/Platform chịu trách nhiệm hạ tầng; các nhóm dịch vụ bị ảnh hưởng được thông báo theo phạm vi.
- Deployment: nhóm sở hữu service chịu trách nhiệm xác nhận bản phát hành; nhóm Release/Platform chỉ tham gia khi sự cố thuộc pipeline hoặc nền tảng.
- Bảo mật: chuyển tới channel và nhóm Security Incident theo quy trình riêng; không mention một channel kỹ thuật rộng nếu chưa cần thiết.

Ma trận phải được chủ sở hữu dịch vụ và nhóm trực xác nhận. Tên channel và user group trong ví dụ chỉ mô tả vai trò; cấu hình thực tế phải dùng ID Slack đã xác minh.

## 4. Chọn đúng đối tượng: cá nhân, user group hay channel

Slack hỗ trợ một số dạng mention trong nội dung message:

| Đối tượng | Cú pháp trong message | Khi sử dụng |
| --- | --- | --- |
| Một người dùng | `<@U01234567>` | Người đang giữ vai trò xử lý cụ thể, có trách nhiệm rõ ràng |
| Slack user group | `<!subteam^S01234567>` | Nhóm on-call hoặc nhóm sở hữu có lịch trực thay đổi |
| Người đang hoạt động trong channel | `<!here>` | Chỉ khi cần người đang online trong channel chú ý ngay và policy cho phép |
| Tất cả thành viên channel | `<!channel>` | Chỉ cho tình huống thật sự ảnh hưởng toàn channel và đã được phê duyệt |
| Mọi người trong workspace `#general` | `<!everyone>` | Trường hợp thông báo toàn workspace đặc biệt; thường không phù hợp với cảnh báo dịch vụ |

Ưu tiên user group cho vai trò trực vì thành viên nhóm có thể thay đổi theo lịch. Mention một cá nhân cụ thể chỉ khi hệ thống biết người đó đang giữ trách nhiệm tại thời điểm gửi, ví dụ incident commander đã được phân công. Không dùng display name hoặc email làm định danh mention; lấy user ID hoặc user group ID từ cấu hình/dữ liệu Slack đã được xác minh.

`<!here>` và `<!channel>` có phạm vi rộng, có thể làm gián đoạn nhiều người. Không dùng chúng như fallback khi không tìm được user group. Nếu không xác định được người nhận có trách nhiệm, ghi nhận route/ownership chưa đầy đủ và chuyển theo quy trình vận hành đã định nghĩa.

## 5. Lưu ID nhóm và người dùng trong cấu hình

Không ghép mention từ tên hiển thị như `@payments-oncall`. Slack có thể không nhận diện tên đó như một mention có định danh. Hãy lưu ID đã xác minh trong cấu hình được quản lý:

```yaml
slack:
  mention-policy:
    defaults:
      allow-broad-mentions: false
      mention-info: false
    owners:
      payment-api:
        owner-user-group-id: S_PAYMENTS_OWNERS
        oncall-user-group-id: S_PAYMENTS_ONCALL
      inventory-api:
        owner-user-group-id: S_INVENTORY_OWNERS
        oncall-user-group-id: S_INVENTORY_ONCALL
      platform-database:
        owner-user-group-id: S_DATABASE_OWNERS
        oncall-user-group-id: S_PLATFORM_ONCALL
```

Các giá trị `S_...` là placeholder, không phải Slack ID thật. Trong workspace, user group ID thường có dạng bắt đầu bằng `S`; user ID thường bắt đầu bằng `U` hoặc định dạng ID được Slack cấp. Lấy ID qua Slack admin/configuration hoặc API phù hợp, sau đó kiểm tra bot có thể đăng vào channel và workspace cho phép mention nhóm đó.

Nên validate cấu hình khi ứng dụng khởi động:

- ID không rỗng và đúng định dạng dự kiến.
- Mỗi service có owner group và on-call group phù hợp với policy.
- Không có rule `CRITICAL` trỏ tới user group không tồn tại.
- Broad mention bị tắt mặc định; chỉ bật qua rule có phê duyệt rõ ràng.
- Thay đổi owner/on-call group có người chịu trách nhiệm và lịch sử phiên bản.

Nếu ứng dụng hỗ trợ nhiều workspace, không dùng ID của một workspace cho workspace khác. Lưu mapping theo `teamId`/installation và chọn ID từ đúng workspace trước khi tạo message.

## 6. Tạo mention an toàn trong Java

Tạo cú pháp mention từ ID đã được kiểm tra, không từ dữ liệu tự do do event producer gửi lên:

```java
public final class SlackMentions {
    private SlackMentions() {}

    public static String user(String userId) {
        requireSlackId(userId, 'U');
        return "<@" + userId + ">";
    }

    public static String userGroup(String userGroupId) {
        requireSlackId(userGroupId, 'S');
        return "<!subteam^" + userGroupId + ">";
    }

    private static void requireSlackId(String id, char expectedPrefix) {
        if (id == null || id.isBlank() || id.charAt(0) != expectedPrefix) {
            throw new IllegalArgumentException("Invalid Slack recipient ID");
        }
    }
}
```

Hàm trên chỉ kiểm tra sơ bộ prefix để minh họa. Trong production, nên validate toàn bộ định dạng ID theo dữ liệu Slack và chỉ nhận ID từ cấu hình đã kiểm duyệt hoặc installation store. Không cho phép event payload tự cung cấp chuỗi `<@...>` để chèn mention tùy ý.

Khi tạo message, tách phần nội dung và phần mention:

```java
String text = SlackMentions.userGroup(oncallGroupId)
    + " *CRITICAL: payment-api không kết nối được database.*\n"
    + "Môi trường: `prod`\n"
    + "Incident: `INC-4821`\n"
    + "Hành động: kiểm tra runbook và xác nhận nhận sự cố.\n"
    + "Runbook: <https://docs.example.com/runbooks/payment|Mở runbook>";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(text)
    .mrkdwn(true)
    .unfurlLinks(false)
    .unfurlMedia(false)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Trong Slack Java SDK, tên builder có thể khác theo phiên bản. Với Block Kit, mention phải nằm trong text object hỗ trợ `mrkdwn`; `plain_text` sẽ không diễn giải cú pháp mention. Top-level `text` cũng nên có bản tóm tắt rõ ràng cho notification preview và trình đọc màn hình.

## 7. Quyết định mention bằng policy, không rải điều kiện trong service

Không viết nhiều nhánh `if (severity == CRITICAL)` ở các service nghiệp vụ khác nhau. Tạo một policy resolver nhận sự kiện đã chuẩn hóa và thông tin owner, rồi trả về danh sách recipient đã được cho phép.

Ví dụ mô hình:

```java
enum Severity {
    INFO, WARN, ERROR, CRITICAL
}

record NotificationEvent(
    String eventId,
    String service,
    String environment,
    String eventType,
    Severity severity,
    boolean requiresAction,
    String incidentId
) {}

record ServiceOwnership(
    String ownerUserGroupId,
    String oncallUserGroupId
) {}

record MentionDecision(
    List<String> userGroupIds,
    List<String> userIds,
    boolean immediate,
    String reason
) {}
```

Một resolver đơn giản có thể áp dụng ma trận:

```java
MentionDecision decide(
    NotificationEvent event,
    ServiceOwnership ownership
) {
    return switch (event.severity()) {
        case INFO -> new MentionDecision(
            List.of(), List.of(), false, "Informational event"
        );
        case WARN -> event.requiresAction()
            ? new MentionDecision(
                List.of(ownership.ownerUserGroupId()),
                List.of(), false, "Owner review requested"
            )
            : new MentionDecision(
                List.of(), List.of(), false, "No immediate action"
            );
        case ERROR -> new MentionDecision(
            List.of(ownership.ownerUserGroupId()),
            List.of(), false, "Service owner investigation"
        );
        case CRITICAL -> new MentionDecision(
            List.of(ownership.oncallUserGroupId()),
            List.of(), true, "On-call response required"
        );
    };
}
```

Đây là policy minh họa. Trong thực tế cần kiểm tra ID không rỗng trước khi tạo decision, xét environment và loại sự kiện, đồng thời có thể thêm incident commander hoặc nhóm chuyên môn. Không tự động thêm cả owner group và on-call group nếu một nhóm đã đủ trách nhiệm; chỉ fan-out khi quy trình yêu cầu.

Lưu `reason` hoặc `policyRuleId` cùng bản ghi notification để giải thích vì sao một nhóm được mention. Điều này giúp audit khi người nhận phản ánh bị ping không đúng hoặc khi cảnh báo quan trọng không gọi đúng nhóm.

## 8. Mention theo trách nhiệm đang trực

Nhóm sở hữu dịch vụ và nhóm on-call có thể khác nhau. Owner chịu trách nhiệm dài hạn về chất lượng dịch vụ; on-call chịu trách nhiệm phản ứng trong ca trực hiện tại. Với `ERROR` trong giờ làm việc, mention owner group có thể phù hợp. Với `CRITICAL` ngoài giờ, mention on-call group thường đúng hơn.

Nếu lịch trực thay đổi, không hard-code danh sách cá nhân vào ứng dụng. Có thể đồng bộ user group hoặc người đang trực từ hệ thống lịch trực/incident management, sau đó lưu snapshot người nhận cho từng notification event. Snapshot giúp giải thích ai được chỉ định khi thông báo được tạo, ngay cả khi lịch trực thay đổi sau đó.

Nếu lấy danh sách người trực từ một hệ thống ngoài Slack:

- Xác thực dữ liệu trả về và ánh xạ sang Slack user ID.
- Có fallback rõ ràng nếu lịch trực không truy cập được.
- Không fallback sang `@channel` chỉ vì không tìm được người trực.
- Lưu thời điểm tra cứu và nguồn phân công để audit.
- Có thể mention user group on-call đã được quản trị trong Slack nếu danh sách nhóm luôn đồng bộ với lịch trực.

Với sự cố nghiêm trọng, xác định rõ một vai trò incident commander hoặc incident lead. Vai trò này điều phối và cập nhật tình hình; nhóm on-call xử lý kỹ thuật. Tách vai trò giúp tránh mọi người cùng được ping nhưng không ai chịu trách nhiệm điều phối.

## 9. Quy tắc giới hạn broad mention

`<!here>`, `<!channel>` và `<!everyone>` có phạm vi lớn. Đặt chúng sau một policy allowlist, không cho phép service nghiệp vụ gọi trực tiếp.

Một chính sách kiểm soát có thể gồm:

- Mặc định cấm broad mention cho tất cả severity.
- Chỉ cho phép `<!here>` trong channel incident được chỉ định, khi incident critical và không có user group on-call đáng tin cậy.
- `<!channel>` chỉ được dùng khi sự cố ảnh hưởng toàn bộ thành viên channel và owner đã phê duyệt.
- `<!everyone>` không dùng cho cảnh báo dịch vụ thông thường; chỉ quy trình truyền thông toàn workspace mới có thể cân nhắc.
- Mỗi lần dùng broad mention cần lưu `policyRuleId`, lý do và người/role phê duyệt.

Workspace administrator có thể giới hạn khả năng dùng mention rộng hoặc cấu hình ai được phép sử dụng. Ứng dụng không nên giả định request có cú pháp mention là chắc chắn tạo notification; cần kiểm thử với workspace thực tế và tôn trọng chính sách quản trị.

## 10. Tránh mention lặp và kiểm soát escalation

Một incident có thể phát ra nhiều event giống nhau. Nếu mỗi event đều mention on-call, một nhóm có thể nhận hàng chục notification trong vài phút. Nên tách thông báo mở incident khỏi các cập nhật tiếp theo:

1. Khi incident được tạo, mention nhóm chịu trách nhiệm theo severity.
2. Các event lặp cùng incident được gom vào thread hoặc cập nhật message gốc, không mention lại mặc định.
3. Khi severity tăng, phạm vi ảnh hưởng mở rộng hoặc incident chưa được xác nhận tới deadline, policy có thể tạo escalation mới.
4. Khi incident được acknowledge, dừng các mention lặp theo cùng escalation stage; vẫn gửi cập nhật trạng thái trong thread nếu cần.
5. Khi incident phục hồi, gửi thông báo resolve và ghi rõ thời gian ảnh hưởng.

Escalation nên dựa trên trạng thái incident và thời gian chưa được acknowledge, không dựa vào số lần event lặp đơn thuần. Ví dụ: `CRITICAL` chưa được nhóm on-call xác nhận trong 5 phút thì chuyển tới incident commander; sau đó mới áp dụng bước tiếp theo theo runbook. Các mốc 5 phút chỉ là ví dụ, phải theo SLA thực tế.

Không coi Slack API trả `ok: true` là người trực đã đọc hoặc nhận trách nhiệm. Đó chỉ là xác nhận Slack chấp nhận message. Muốn biết đã có người tiếp nhận, cần một quy trình acknowledge riêng như button interaction, reaction được xử lý qua event, hoặc hệ thống incident management.

## 11. Mention trong Block Kit và notification preview

Block Kit giúp trình bày cảnh báo rõ ràng, nhưng mention vẫn phải nằm trong trường văn bản hỗ trợ Slack formatting. Ví dụ:

```java
List<LayoutBlock> blocks = List.of(
    HeaderBlock.builder()
        .text(PlainTextObject.builder().text("Critical payment incident").build())
        .build(),
    SectionBlock.builder()
        .text(MarkdownTextObject.builder().text(
            SlackMentions.userGroup(oncallGroupId)
                + " *payment-api production mất kết nối database.*"
        ).build())
        .fields(List.of(
            MarkdownTextObject.builder().text("*Severity*\nCRITICAL").build(),
            MarkdownTextObject.builder().text("*Incident*\n`INC-4821`").build()
        ))
        .build()
);

String fallback = "CRITICAL: payment-api production mất kết nối database. "
    + "Nhóm Payments On-call cần phản ứng. Incident INC-4821.";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(fallback)
    .blocks(blocks)
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

Top-level fallback cần nêu rõ nhóm/role được yêu cầu hành động và lý do. Khi message được hiển thị trong notification preview hoặc qua trình đọc màn hình, người nhận vẫn hiểu ai cần phản ứng ngay. Kiểm tra cách Slack render mention trong block text ở workspace thử nghiệm; đừng đặt mention trong `plain_text` rồi kỳ vọng Slack biến nó thành notification.

## 12. Nội dung mention phải kèm hành động cụ thể

Một mention chỉ có ích khi người nhận hiểu cần làm gì. Tránh gửi message chỉ có `<!subteam^...> Có lỗi!`. Hãy cung cấp bối cảnh đủ để người được gọi quyết định hành động:

- **Sự kiện:** điều gì đang xảy ra, viết bằng ngôn ngữ rõ ràng.
- **Tác động:** dịch vụ, môi trường, nhóm người dùng hoặc chức năng bị ảnh hưởng.
- **Mức độ:** `WARN`, `ERROR` hoặc `CRITICAL` cùng lý do.
- **Người chịu trách nhiệm:** owner, on-call hoặc incident commander.
- **Hành động:** xác nhận nhận sự cố, kiểm tra dashboard, chạy runbook hoặc cập nhật incident.
- **Liên kết:** dashboard/runbook/ticket an toàn, không chứa token hoặc dữ liệu nhạy cảm.

Ví dụ message:

```text
<!subteam^S_PAYMENTS_ONCALL> *CRITICAL — payment-api production không kết nối được primary database.*

Tác động: checkout đang thất bại.
Incident: INC-4821
Hành động: xác nhận nhận sự cố và kiểm tra runbook database connectivity.
Dashboard: <https://monitoring.example.com/incidents/INC-4821|Mở dashboard>
```

ID nhóm trong ví dụ là placeholder. Nội dung thực tế nên tránh đưa thông tin thanh toán, dữ liệu cá nhân, access token hoặc URL có chữ ký vào Slack.

## 13. Kiểm thử chính sách mention

Kiểm thử cả quyết định policy lẫn message payload:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `INFO` ở mọi môi trường | Không có mention |
| `WARN` không cần hành động | Không mention, có thể đưa vào digest |
| `WARN` có yêu cầu owner review | Chỉ mention owner group theo rule |
| `ERROR` của `payment-api` | Mention nhóm owner Payments |
| `CRITICAL` của `payment-api` production | Mention nhóm Payments On-call và gửi vào channel incident đúng |
| `CRITICAL` của database dùng chung | Mention nhóm Database/Platform On-call; fan-out tới owner dịch vụ bị ảnh hưởng nếu policy quy định |
| Không tìm được on-call group | Không fallback sang `@channel`; đánh dấu thiếu ownership và dùng quy trình dự phòng |
| User group ID không hợp lệ | Validation thất bại trước khi gửi |
| Incident đã được acknowledge | Không lặp lại mention cùng escalation stage |
| Severity tăng từ `WARN` lên `CRITICAL` | Áp dụng policy mới và mention đúng on-call |
| Hai event cùng incident | Chỉ một mention mở incident; cập nhật tiếp theo được gom theo policy |
| Broad mention không được allowlist | Resolver từ chối tạo `<!here>`/`<!channel>`/`<!everyone>` |
| Message có Block Kit | Mention nằm trong `mrkdwn`; fallback text vẫn diễn đạt được hành động |

Trong unit test, mock `MentionPolicyResolver` dependencies và xác nhận danh sách recipient theo từng trường hợp. Kiểm tra message renderer không tạo mention từ chuỗi tùy ý. Trong integration test, dùng Slack workspace thử nghiệm với user group và channel riêng; xác minh Slack nhận diện mention, quyền bot và hành vi notification. Không thử nghiệm broad mention trong channel vận hành.

## 14. Theo dõi chất lượng mention

Mention policy cũng cần được quan sát để phát hiện quá nhiều ping hoặc thiếu người chịu trách nhiệm. Theo dõi:

- Số mention theo severity, service, channel và user group.
- Tỷ lệ cảnh báo `CRITICAL` được acknowledge trong SLA.
- Số mention lặp cho cùng incident/escalation stage.
- Số lần policy không tìm được owner/on-call group.
- Số lần broad mention được yêu cầu, bị từ chối hoặc được phê duyệt.
- Số incident phải escalation do chưa được acknowledge.
- Phản hồi của người trực về cảnh báo không cần hành động hoặc sai nhóm.

Log nên lưu `eventId`, `incidentId`, `policyRuleId`, severity, route, recipient group ID và lý do quyết định. Không ghi token hoặc thông tin cá nhân không cần thiết. Định kỳ review mapping service-owner và lịch trực để nhóm được mention vẫn đúng với cơ cấu vận hành hiện tại.

## 15. Nguyên tắc áp dụng

- Xác định severity dựa trên tác động và hành động cần thiết.
- Tách quyết định channel routing khỏi quyết định mention.
- Dùng user group ID cho nhóm owner/on-call và user ID cho cá nhân có trách nhiệm cụ thể.
- Không mention `INFO`; giới hạn `WARN`; mention owner cho `ERROR`; gọi on-call cho `CRITICAL` theo policy.
- Cấm broad mention mặc định; chỉ cho phép qua allowlist và quy trình phê duyệt.
- Không lấy tên hiển thị hoặc email làm định danh mention; không nhận mention markup tùy ý từ event payload.
- Chỉ mention khi có hành động mong đợi, runbook hoặc quy trình tiếp nhận rõ ràng.
- Gom cập nhật cùng incident và chỉ mention lại khi severity/escalation stage thay đổi.
- Không coi Slack response `ok: true` là xác nhận con người đã tiếp nhận sự cố.
- Kiểm thử recipient, Block Kit, fallback text và hành vi notification trong workspace thử nghiệm.

Chính sách mention tốt đưa cảnh báo tới đúng vai trò chịu trách nhiệm mà không đánh thức những người không cần tham gia. Khi severity, ownership và escalation được mô hình hóa tập trung, ứng dụng Java/Spring có thể dùng Slack như kênh điều phối sự cố rõ ràng, có thể audit và ít gây nhiễu hơn.
