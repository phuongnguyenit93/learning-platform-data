# Thông báo hết hạn, trạng thái nghiệp vụ thay đổi và điều kiện bỏ gửi

Một thông báo được tạo đúng lúc có thể trở nên sai hoặc vô ích trước khi worker gửi nó. Ví dụ: reminder thanh toán vẫn nằm trong hàng đợi sau khi hóa đơn đã được thanh toán; cảnh báo “dịch vụ đang lỗi” được gửi sau khi service đã phục hồi; hoặc lời nhắc cuộc hẹn đến sau giờ hẹn.

Vì vậy, việc đến thời điểm scheduled_at chưa đủ để gửi. Worker cần kiểm tra thông báo còn trong thời hạn, sự kiện nghiệp vụ vẫn phù hợp, người nhận và đích gửi còn hợp lệ, đồng thời không có điều kiện nào yêu cầu bỏ qua hoặc hủy gửi.

Trong hệ thống thông báo Slack cho Java/Spring, hãy coi một lịch gửi là một công việc có vòng đời và điều kiện rõ ràng. Lưu lịch bền vững, xử lý thay đổi trạng thái, kiểm tra hết hạn và quyết định gửi/bỏ gửi ngay trước khi gọi Slack. Cách làm này giúp tránh thông báo lỗi thời, giảm nhiễu channel và giữ nội dung phù hợp với trạng thái thực tế.

## 1. Vì sao cần kiểm tra lại trước khi gửi?

Một notification thường được tạo tại thời điểm phát sinh sự kiện, nhưng có thể được gửi sau đó vài giây, vài phút hoặc vài giờ. Trong khoảng thời gian này, dữ liệu nghiệp vụ có thể thay đổi.

Ví dụ:

| Lúc tạo lịch | Thay đổi trước giờ gửi | Kết quả đúng |
|---|---|---|
| Nhắc thanh toán hóa đơn lúc 09:00 | Hóa đơn đã được thanh toán lúc 08:50 | Bỏ gửi reminder |
| Cảnh báo incident đang mở | Incident được resolve trước khi worker xử lý | Bỏ cảnh báo mở mới hoặc thay bằng thông báo phục hồi |
| Nhắc cuộc hẹn trước 30 phút | Cuộc hẹn bị hủy | Hủy reminder |
| Báo job xử lý thất bại | Job đã retry và hoàn tất thành công | Bỏ cảnh báo thất bại cũ |
| Nhắc ticket sắp quá SLA | Ticket đã đóng | Bỏ gửi |
| Báo deployment bắt đầu | Release bị hủy trước khi bắt đầu | Bỏ gửi hoặc phát thông báo hủy theo chính sách |

Nếu worker chỉ kiểm tra scheduled_at <= now rồi gửi, thông báo cũ vẫn có thể xuất hiện dù không còn đúng. Điều này làm người nhận mất niềm tin vào channel và có thể dẫn tới hành động sai.

Một lịch gửi cần trả lời ba câu hỏi:

1. Đã đến thời điểm gửi chưa?
2. Thông báo còn hiệu lực không?
3. Có lý do nào phải bỏ qua hoặc hủy gửi không?

Chỉ khi cả ba điều kiện phù hợp, worker mới chuyển sang bước gửi Slack.

## 2. Phân biệt thời điểm gửi và thời hạn hiệu lực

Mỗi lịch gửi nên có ít nhất hai mốc thời gian:

- **scheduled_at**: thời điểm sớm nhất notification được phép gửi.
- **expires_at**: thời điểm notification hết hiệu lực.

Quy tắc thời gian phổ biến:

\[
scheduled\_at \le now < expires\_at
\]

Nếu now nhỏ hơn scheduled_at, job còn chờ. Nếu now bằng hoặc lớn hơn expires_at, job đã hết hạn và không được gửi.

Ví dụ:

~~~text
Tạo reminder:       08:00
scheduled_at:       09:00
expires_at:         09:15
                 |-----------|
                 09:00       09:15
                 gửi được    hết hạn
~~~

Giả sử worker bị dừng từ 08:55 đến 09:20. Khi khởi động lại, nó tìm thấy reminder đã đến giờ nhưng now đã vượt expires_at. Worker phải đánh dấu EXPIRED, không gửi reminder muộn.

Không phải mọi loại thông báo đều cần cùng một TTL:

| Loại thông báo | Thời hạn có thể áp dụng |
|---|---|
| Nhắc cuộc hẹn | Hết hạn khi cuộc hẹn bắt đầu hoặc bị hủy |
| Nhắc thanh toán | Hết hạn khi hóa đơn được thanh toán, hủy hoặc quá hạn chính sách |
| Cảnh báo incident | Hết hạn khi incident đóng hoặc chuyển sang trạng thái không còn cần cảnh báo |
| Nhắc SLA | Hết hạn khi ticket đóng hoặc SLA được gia hạn |
| Báo cáo định kỳ | Có thể vẫn hữu ích sau giờ dự kiến, nhưng nên có giới hạn trễ |
| Thông báo trạng thái deployment | Hết hạn nếu release bị hủy hoặc bị thay thế |

expires_at nên thể hiện hạn sử dụng của thông báo theo nghiệp vụ. Không lấy một TTL chung cho mọi notification chỉ vì dễ cấu hình.

## 3. Mô hình dữ liệu cho lịch gửi

Một bảng lịch gửi nên lưu dữ liệu đủ để xác định thời gian, đối tượng nghiệp vụ, trạng thái mong đợi và điều kiện hủy.

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE slack_notification_schedule (
    id BIGSERIAL PRIMARY KEY,
    notification_id VARCHAR(64) NOT NULL UNIQUE,
    event_id VARCHAR(64) NOT NULL,
    business_type VARCHAR(64) NOT NULL,
    business_id VARCHAR(128) NOT NULL,
    expected_state VARCHAR(64),
    expected_version BIGINT,
    notification_type VARCHAR(64) NOT NULL,
    workspace_id VARCHAR(32) NOT NULL,
    destination_key VARCHAR(128) NOT NULL,
    transport VARCHAR(24) NOT NULL,
    payload_json JSONB NOT NULL,
    scheduled_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    status VARCHAR(24) NOT NULL,
    cancel_reason VARCHAR(128),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    available_at TIMESTAMPTZ NOT NULL,
    lease_owner VARCHAR(64),
    lease_until TIMESTAMPTZ,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Ý nghĩa các trường chính:

| Trường | Mục đích |
|---|---|
| notification_id | Định danh duy nhất của một lịch gửi |
| event_id | Liên kết với sự kiện nghiệp vụ nguồn |
| business_type, business_id | Xác định đối tượng cần kiểm tra lại |
| expected_state | Trạng thái nghiệp vụ cần còn đúng tại thời điểm gửi |
| expected_version | Phiên bản dữ liệu tại lúc tạo lịch |
| notification_type | Loại notification để áp dụng chính sách riêng |
| workspace_id | Chọn đúng Slack installation |
| destination_key | Chọn channel hoặc webhook đã cấu hình |
| scheduled_at | Thời điểm sớm nhất được gửi |
| expires_at | Hạn cuối còn được phép gửi |
| status | Trạng thái vòng đời lịch gửi |
| cancel_reason | Lý do đã hủy hoặc bỏ gửi |
| available_at | Thời điểm job được phép claim tiếp, gồm cả retry |
| lease_owner, lease_until | Quyền xử lý tạm thời của worker |
| sent_at | Thời điểm gửi thành công được ghi nhận |

Không lưu bot token hoặc Incoming Webhook URL trong payload_json. Worker lấy credential từ secret store hoặc installation repository theo workspace_id và destination_key.

Khi tạo lịch mới, available_at thường được khởi tạo bằng scheduled_at. Khi lên lịch retry, cập nhật available_at bằng thời điểm thử lại; scheduled_at vẫn giữ mốc gửi ban đầu để audit và phân tích độ trễ.

expected_state và expected_version là dữ liệu kiểm tra nghiệp vụ, không phải thay thế cho việc truy vấn trạng thái mới nhất. Với notification phức tạp, nên dùng một policy/service kiểm tra điều kiện thay vì nhét biểu thức tùy ý vào database.

## 4. State machine cho lịch gửi

Một mô hình trạng thái gợi ý:

~~~mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> READY: đến scheduled_at
    SCHEDULED --> CANCELLED: nghiệp vụ đổi trạng thái
    SCHEDULED --> EXPIRED: quá expires_at
    READY --> CLAIMED: worker claim
    READY --> CANCELLED: không còn đủ điều kiện
    READY --> EXPIRED: hết hạn
    CLAIMED --> SENT: Slack xác nhận
    CLAIMED --> RETRY_WAIT: lỗi tạm thời
    CLAIMED --> CANCELLED: phát hiện không còn hợp lệ
    CLAIMED --> EXPIRED: hết hạn trước lần thử tiếp
    CLAIMED --> FAILED: lỗi vĩnh viễn
    RETRY_WAIT --> CLAIMED: đến available_at và còn hiệu lực
    RETRY_WAIT --> EXPIRED: hết hạn
    RETRY_WAIT --> CANCELLED: nghiệp vụ thay đổi
~~~

| Trạng thái | Ý nghĩa |
|---|---|
| SCHEDULED | Đã tạo lịch nhưng chưa đến giờ |
| READY | Đến giờ và có thể được worker kiểm tra |
| CLAIMED | Một worker đang giữ lease |
| RETRY_WAIT | Chờ thử lại sau lỗi tạm thời hoặc rate limit |
| SENT | Slack xác nhận gửi thành công |
| CANCELLED | Bị hủy vì nghiệp vụ thay đổi hoặc chính sách |
| EXPIRED | Đã quá thời hạn hiệu lực |
| SUPPRESSED | Bỏ gửi theo chính sách chống nhiễu hoặc điều kiện nhận |
| FAILED | Lỗi vĩnh viễn cần xử lý vận hành |

Có thể bỏ trạng thái READY nếu worker claim trực tiếp các dòng SCHEDULED đến hạn. Điều quan trọng là phân biệt được lịch chưa tới giờ, đang xử lý, đã gửi, bị hủy và hết hạn.

CANCELLED, EXPIRED và SUPPRESSED không giống nhau:

- CANCELLED: có sự kiện hoặc yêu cầu cụ thể làm lịch gửi mất hiệu lực.
- EXPIRED: thời hạn gửi đã qua.
- SUPPRESSED: chính sách quyết định không gửi, ví dụ deduplication hoặc quiet hours.

Lưu cancel_reason hoặc suppression_reason để có thể giải thích vì sao notification không xuất hiện trong Slack.

## 5. Kiểm tra điều kiện gửi tại thời điểm xử lý

Worker nên dùng một policy tập trung để quyết định job có còn đủ điều kiện hay không.

Một bộ điều kiện cơ bản:

1. Trạng thái job là SCHEDULED, READY hoặc RETRY_WAIT và đã đến available_at.
2. now chưa vượt expires_at.
3. Job chưa bị hủy hoặc gửi thành công.
4. Đối tượng nghiệp vụ vẫn tồn tại.
5. Trạng thái hiện tại vẫn phù hợp với notification.
6. Phiên bản nghiệp vụ chưa bị thay thế nếu policy yêu cầu khớp version.
7. Người nhận vẫn được phép nhận loại thông báo đó.
8. Destination và Slack installation vẫn hợp lệ.
9. Không có suppression rule đang áp dụng.
10. Notification chưa bị deduplicate bởi một delivery tương đương.

Ví dụ:

~~~java
public record NotificationEligibility(
    boolean eligible,
    String reason
) {
    public static NotificationEligibility allow() {
        return new NotificationEligibility(true, null);
    }

    public static NotificationEligibility skip(String reason) {
        return new NotificationEligibility(false, reason);
    }
}
~~~

Policy kiểm tra thời hạn và trạng thái:

~~~java
import java.util.Objects;

public class NotificationEligibilityPolicy {
    private final Clock clock;
    private final BusinessStateReader businessStateReader;

    public NotificationEligibilityPolicy(
            Clock clock,
            BusinessStateReader businessStateReader
    ) {
        this.clock = clock;
        this.businessStateReader = businessStateReader;
    }

    public NotificationEligibility evaluate(
            ScheduledNotification job
    ) {
        Instant now = clock.instant();

        if (job.expiresAt() != null
                && !now.isBefore(job.expiresAt())) {
            return NotificationEligibility.skip("expired");
        }

        BusinessSnapshot current =
            businessStateReader.load(
                job.businessType(),
                job.businessId()
            );

        if (current == null) {
            return NotificationEligibility.skip(
                "business_record_missing"
            );
        }

        if (job.expectedState() != null
                && !job.expectedState().equals(current.state())) {
            return NotificationEligibility.skip(
                "business_state_changed"
            );
        }

        if (job.expectedVersion() != null
                && !Objects.equals(
                    job.expectedVersion(),
                    current.version()
                )) {
            return NotificationEligibility.skip(
                "business_version_changed"
            );
        }

        return NotificationEligibility.allow();
    }
}
~~~

Clock, BusinessStateReader, BusinessSnapshot và ScheduledNotification là kiểu do ứng dụng định nghĩa. Trong code thật, cần xử lý riêng các điều kiện như người nhận opt-out, quiet hours, maintenance window và destination đã bị vô hiệu hóa.

Không dùng chuỗi expectedState tùy ý do request bên ngoài cung cấp để tạo câu truy vấn động. Hãy ánh xạ business_type và notification_type tới policy đã được đăng ký trong ứng dụng.

## 6. Hủy hoặc thay thế lịch khi trạng thái nghiệp vụ thay đổi

Một lịch gửi thường được tạo vì một trạng thái cụ thể. Khi trạng thái đó thay đổi, lịch cũ có thể không còn phù hợp.

Ví dụ vòng đời hóa đơn:

~~~text
UNPAID
   |
   +--> Tạo reminder thanh toán lúc 09:00
   |
   +--> PAID lúc 08:50
             |
             +--> Hủy reminder đang chờ
             +--> Không gửi Slack lúc 09:00
~~~

Ví dụ incident:

~~~text
OPEN
  |
  +--> Tạo cảnh báo mở incident
  |
  +--> RESOLVED trước giờ worker gửi
            |
            +--> Hủy cảnh báo OPEN chưa gửi
            +--> Tạo thông báo RESOLVED nếu policy yêu cầu
~~~

Khi xử lý state transition, cập nhật trạng thái nghiệp vụ và lịch gửi trong cùng database transaction nếu chúng cùng database:

~~~java
@Transactional
public void markInvoicePaid(String invoiceId) {
    Invoice invoice = invoiceRepository.findById(invoiceId)
        .orElseThrow();

    invoice.markPaid();

    scheduleRepository.cancelPending(
        "INVOICE_PAYMENT_REMINDER",
        invoiceId,
        "invoice_paid"
    );
}
~~~

cancelPending nên cập nhật có điều kiện, chỉ tác động tới các lịch chưa gửi và chưa ở trạng thái kết thúc. Không đổi một notification SENT thành CANCELLED; nếu cần thông báo thay đổi, tạo notification mới.

Ví dụ SQL:

~~~sql
UPDATE slack_notification_schedule
SET status = 'CANCELLED',
    cancel_reason = 'invoice_paid',
    updated_at = CURRENT_TIMESTAMP
WHERE business_type = 'INVOICE'
  AND business_id = :invoice_id
  AND notification_type = 'INVOICE_PAYMENT_REMINDER'
  AND status IN ('SCHEDULED', 'READY', 'RETRY_WAIT');
~~~

Nếu lịch gửi nằm ở broker ngoài database nghiệp vụ, không thể giả định transaction trên tự động hủy message đã publish. Cần lưu cancellation/tombstone event hoặc để consumer kiểm tra trạng thái mới nhất từ database trước khi gửi.

## 7. Dùng business version để nhận biết lịch đã lỗi thời

Chỉ kiểm tra trạng thái đôi khi chưa đủ. Đối tượng có thể chuyển qua nhiều lần cùng một trạng thái.

Ví dụ ticket:

~~~text
OPEN (version 4)
  |
  +--> Tạo reminder sắp quá SLA, expected_version = 4
  |
  +--> WAITING_FOR_CUSTOMER (version 5)
  |
  +--> OPEN (version 6)
~~~

Nếu worker chỉ kiểm tra state == OPEN, lịch cũ ở version 4 có thể được gửi dù ticket đã qua một chu kỳ xử lý khác.

Lưu expected_version hoặc một generation riêng cho loại reminder. Khi trạng thái liên quan thay đổi, tăng version. Worker chỉ gửi nếu version hiện tại vẫn bằng version của lịch.

Cách này đặc biệt hữu ích với:

- Reminder theo thời gian của ticket.
- Nhắc thanh toán theo từng kỳ hạn.
- Nhắc phê duyệt theo một phiên bản yêu cầu.
- Thông báo deployment theo release ID.
- Cảnh báo incident theo một lần mở incident.

Không phải mọi thay đổi dữ liệu đều cần hủy lịch. Chỉ tăng generation khi thay đổi đó làm notification mất hiệu lực hoặc cần tạo lịch mới.

Ví dụ kiểm tra version trong SQL:

~~~sql
SELECT id, status, version
FROM invoice
WHERE id = :invoice_id;
~~~

Nếu version không khớp expected_version, worker đánh dấu job CANCELLED với reason business_version_changed hoặc SUPERSEDED nếu hệ thống có trạng thái riêng cho lịch bị thay thế.

## 8. Tách kiểm tra hết hạn khỏi việc gửi

Có thể có một tác vụ dọn lịch đã hết hạn để trạng thái database phản ánh đúng vòng đời:

~~~sql
UPDATE slack_notification_schedule
SET status = 'EXPIRED',
    cancel_reason = 'schedule_expired',
    updated_at = CURRENT_TIMESTAMP
WHERE status IN ('SCHEDULED', 'READY', 'RETRY_WAIT')
  AND expires_at IS NOT NULL
  AND expires_at <= CURRENT_TIMESTAMP;
~~~

Tác vụ này hữu ích cho báo cáo và giảm số job không còn giá trị. Tuy nhiên, worker gửi vẫn phải kiểm tra expires_at ngay trước khi gọi Slack. Không dựa hoàn toàn vào một scheduled cleanup job vì cleanup có thể chạy trễ hoặc bị dừng.

Có thể chia công việc thành hai truy vấn:

- **Expiry sweeper**: đánh dấu lịch chưa claim đã hết hạn.
- **Due worker**: claim lịch đến giờ, kiểm tra eligibility rồi gửi.

Không để expiry sweeper chuyển một job đang có lease hợp lệ thành EXPIRED trong lúc request Slack đang chạy mà không có quy tắc rõ ràng. Với job CLAIMED, worker cần kiểm tra expiry trước khi bắt đầu HTTP request; nếu request đã gửi đi, không thể thu hồi message khỏi Slack chỉ bằng cập nhật database.

## 9. Claim job và kiểm tra eligibility an toàn

Khi có nhiều worker, cần claim job nguyên tử. Với PostgreSQL, có thể dùng FOR UPDATE SKIP LOCKED:

~~~sql
WITH due AS (
    SELECT id
    FROM slack_notification_schedule
    WHERE status IN ('SCHEDULED', 'READY', 'RETRY_WAIT')
      AND scheduled_at <= CURRENT_TIMESTAMP
      AND available_at <= CURRENT_TIMESTAMP
      AND (
          expires_at IS NULL
          OR expires_at > CURRENT_TIMESTAMP
      )
      AND (
          lease_until IS NULL
          OR lease_until < CURRENT_TIMESTAMP
      )
    ORDER BY scheduled_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE slack_notification_schedule job
SET status = 'CLAIMED',
    lease_owner = :worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '45 seconds',
    attempt_count = attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
FROM due
WHERE job.id = due.id
RETURNING job.*;
~~~

Đây là ví dụ cho PostgreSQL; điều chỉnh cú pháp theo database thực tế.

Sau khi claim:

1. Commit transaction claim ngắn.
2. Đọc trạng thái nghiệp vụ mới nhất.
3. Đánh giá expiry, version, recipient và suppression rules.
4. Nếu không đủ điều kiện, cập nhật CANCELLED, EXPIRED hoặc SUPPRESSED.
5. Nếu đủ điều kiện, dựng payload và gửi Slack.
6. Ghi SENT hoặc lịch retry theo kết quả.
7. Mọi cập nhật kết quả phải kiểm tra lease_owner để tránh worker cũ ghi đè.

Không giữ row lock hoặc transaction database trong khi chờ Slack HTTP response. Request mạng có thể chậm; giữ transaction lâu sẽ gây nghẽn và tăng nguy cơ deadlock.

Nếu worker chết khi job đang ở trạng thái CLAIMED, lease hết hạn chỉ cho biết worker không còn giữ quyền xử lý; nó không chứng minh Slack chưa nhận request. Recovery nên chuyển job sang trạng thái cần đối soát (ví dụ UNKNOWN) nếu request có thể đã bắt đầu. Chỉ đưa thẳng về READY/RETRY_WAIT khi hệ thống xác định chắc chắn worker chưa gửi request.

## 10. Kiểm tra lại ngay trước HTTP call

Có thể có race condition: worker đọc trạng thái OPEN, sau đó ticket được đóng, rồi worker gửi reminder. Cần thu hẹp khoảng thời gian giữa kiểm tra và gửi.

Một trình tự hợp lý:

~~~text
Claim job
   |
   v
Load current business snapshot
   |
   v
Evaluate expiry/state/version/recipient
   |
   +--> invalid --> CANCELLED / EXPIRED / SUPPRESSED
   |
   v
Build payload
   |
   v
Final eligibility check
   |
   v
Send Slack
   |
   v
Persist delivery result
~~~

Kiểm tra cuối cùng có thể xác nhận:

- Job vẫn thuộc worker đang xử lý.
- expires_at chưa qua.
- Business version vẫn phù hợp.
- Notification chưa bị hủy.
- Destination chưa bị vô hiệu hóa.
- Không có trạng thái mới làm thay đổi nội dung.

Không thể tạo bảo đảm tuyệt đối rằng trạng thái nghiệp vụ sẽ không đổi đúng sau lần kiểm tra cuối cùng và trước khi Slack nhận request. Slack là hệ thống bên ngoài, không tham gia transaction database của ứng dụng.

Nếu nghiệp vụ cần thứ tự nghiêm ngặt, có thể serialize notification theo business_id hoặc dùng generation/lease cho aggregate. Tuy vậy, vẫn cần xác định cách xử lý khi state transition xảy ra trong lúc HTTP request đang bay.

Một số lựa chọn:

- Chấp nhận cửa sổ race rất ngắn và gửi một reply đính chính nếu cần.
- Dùng message gốc có thể cập nhật bằng chat.update khi app có quyền và đã lưu message timestamp.
- Gửi notification mới mô tả trạng thái hiện tại nếu thông báo cũ đã đi ra ngoài.
- Với thông báo có độ nhạy cao, yêu cầu người vận hành xác nhận trước khi phát.

Không giữ database lock xuyên suốt HTTP call chỉ để cố loại bỏ race; điều đó có thể làm hệ thống nghiệp vụ bị treo khi Slack chậm.

## 11. Xử lý hết hạn khi retry hoặc rate limit

Một job có thể còn hiệu lực lúc gửi lần đầu nhưng hết hạn trước lần thử lại.

Ví dụ:

- Reminder có expires_at = 10:15.
- Slack trả 429 lúc 10:12 với Retry-After: 300.
- Thời điểm thử lại sớm nhất là 10:17.

Job không còn giá trị tại 10:17. Worker phải đánh dấu EXPIRED, không thử gửi sau khi cooldown kết thúc.

Khi lên lịch retry:

~~~java
public RetryDecision planRetry(
        Instant retryAt,
        Instant expiresAt
) {
    if (expiresAt != null && !retryAt.isBefore(expiresAt)) {
        return RetryDecision.expired("retry_after_expiry");
    }

    return RetryDecision.retryAt(retryAt);
}
~~~

RetryDecision là kiểu dữ liệu do ứng dụng định nghĩa. Tính retryAt theo Retry-After nếu có; với lỗi tạm thời khác, dùng exponential backoff có jitter và giới hạn số lần thử.

Cũng cần kiểm tra expiry khi worker thực sự claim lại job. available_at có thể đã tới nhưng expires_at có thể đã qua trong thời gian chờ.

Không dùng một TTL ngắn cho mọi thông báo. Cảnh báo incident có thể vẫn cần được gửi sau vài phút, trong khi reminder cuộc hẹn chỉ hữu ích trước giờ hẹn. Hạn hiệu lực phải theo mục đích nghiệp vụ.

## 12. Điều kiện bỏ gửi và suppression policy

Không phải mọi job chưa hết hạn đều phải gửi. Một số điều kiện có thể yêu cầu bỏ gửi:

| Điều kiện | Ví dụ | Hành động |
|---|---|---|
| Trạng thái nghiệp vụ thay đổi | Hóa đơn đã thanh toán | CANCELLED |
| Đối tượng bị xóa | Ticket không còn tồn tại | CANCELLED |
| Version/generation cũ | Reminder thuộc chu kỳ trước | CANCELLED hoặc SUPERSEDED |
| Đã gửi notification tương đương | Duplicate event hoặc retry tạo job trùng | SUPPRESSED |
| Người nhận tắt loại thông báo | User opt-out với thông báo không bắt buộc | SUPPRESSED |
| Quiet hours | Reminder không khẩn cấp rơi vào khung giờ yên lặng | Dời lịch hoặc SUPPRESSED theo policy |
| Maintenance window | Thông báo lặp của service đang bảo trì | Gộp hoặc bỏ gửi theo quy định |
| Channel bị vô hiệu hóa | Route đã bị admin tắt | BLOCKED để sửa cấu hình |
| Vượt giới hạn nội bộ | Quá nhiều reminder cùng nhóm | Gộp hoặc trì hoãn |
| Không còn owner phù hợp | Nhóm nhận đã bị thay đổi | Resolve recipient mới hoặc BLOCKED |

Phân biệt dời lịch và bỏ gửi:

- Quiet hours thường có thể dời lịch tới thời điểm hợp lệ tiếp theo.
- Deduplication có thể bỏ một bản sao vì notification tương đương đã được gửi.
- Hóa đơn đã thanh toán là lý do hủy vì điều kiện nghiệp vụ không còn đúng.
- Destination không hợp lệ thường là lỗi cần xử lý, không nên âm thầm bỏ thông báo quan trọng.

Với thông báo bắt buộc như security incident hoặc critical alert, không áp dụng opt-out hoặc quiet hours nếu quy trình vận hành yêu cầu gửi ngay. Chính sách phải phân loại theo notification_type và severity.

## 13. Quiet hours, múi giờ và lịch định kỳ

Nếu thông báo có thể dời theo giờ địa phương, lưu thời điểm tuyệt đối dưới dạng Instant/TIMESTAMPTZ, đồng thời lưu timezone ID nếu cần tính lịch theo địa phương.

Ví dụ người nhận ở Asia/Ho_Chi_Minh muốn nhận reminder trong khoảng 08:00–20:00:

- Sự kiện tạo lúc 21:30.
- Notification không khẩn cấp được dời sang 08:00 ngày hôm sau.
- scheduled_at lưu instant tương ứng với 08:00 theo timezone đã chọn.
- expires_at vẫn giữ hạn nghiệp vụ; nếu tới 08:00 mà reminder đã hết hạn thì bỏ gửi.

Không chỉ lưu UTC+7 nếu lịch có thể áp dụng cho người nhận ở nhiều khu vực. Dùng IANA Zone ID như Asia/Ho_Chi_Minh, Asia/Tokyo hoặc Europe/London để tính giờ địa phương và thay đổi DST.

Với cron định kỳ, khai báo timezone rõ ràng:

~~~java
@Scheduled(
    cron = "0 0 8 * * MON-FRI",
    zone = "Asia/Ho_Chi_Minh"
)
public void createDailyDigestSchedules() {
    // Tạo lịch gửi digest cho ngày làm việc.
}
~~~

@Scheduled phù hợp để chạy tác vụ tạo lịch hoặc poll database. Không nên tạo một method @Scheduled riêng cho từng notification vì số lượng lịch động có thể lớn, khó phục hồi sau restart và khó hủy khi trạng thái nghiệp vụ đổi.

## 14. Triển khai worker lập lịch trong Spring Boot

Một worker poll database theo chu kỳ là cách đơn giản khi đã có bảng lịch bền vững:

~~~java
@Component
public class SlackNotificationScheduleWorker {
    private final ScheduleClaimer claimer;
    private final NotificationEligibilityPolicy eligibility;
    private final SlackDeliveryService delivery;
    private final ScheduleRepository schedules;
    private final Clock clock;

    public SlackNotificationScheduleWorker(
            ScheduleClaimer claimer,
            NotificationEligibilityPolicy eligibility,
            SlackDeliveryService delivery,
            ScheduleRepository schedules,
            Clock clock
    ) {
        this.claimer = claimer;
        this.eligibility = eligibility;
        this.delivery = delivery;
        this.schedules = schedules;
        this.clock = clock;
    }

    @Scheduled(fixedDelayString =
        "${app.slack.scheduling.poll-interval:1000}")
    public void poll() {
        for (ScheduledNotification job : claimer.claimBatch(25)) {
            process(job);
        }
    }

    private void process(ScheduledNotification job) {
        NotificationEligibility decision =
            eligibility.evaluate(job);

        if (!decision.eligible()) {
            schedules.markSkipped(
                job.id(),
                job.leaseOwner(),
                decision.reason()
            );
            return;
        }

        SlackDeliveryResult result = delivery.send(job);

        schedules.markSent(
            job.id(),
            job.leaseOwner(),
            result.messageTs(),
            clock.instant()
        );
    }
}
~~~

ScheduleClaimer, ScheduledNotification, ScheduleRepository, SlackDeliveryService, SlackDeliveryResult và NotificationEligibility là các kiểu do ứng dụng định nghĩa. markSkipped cần ánh xạ reason sang trạng thái cụ thể: expired thành EXPIRED, state/version mismatch thành CANCELLED hoặc SUPERSEDED, duplicate thành SUPPRESSED. Ví dụ minh họa luồng chính; triển khai thật cần thêm xử lý riêng cho rate limit, lỗi tạm thời, lỗi quyền, timeout không rõ kết quả và retry.

Bật scheduling:

~~~java
@SpringBootApplication
@EnableScheduling
public class NotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            NotificationApplication.class,
            args
        );
    }
}
~~~

Inject Clock thay vì gọi Instant.now() rải rác giúp kiểm thử thời gian hết hạn và lịch gửi. Có thể dùng bean mặc định:

~~~java
@Bean
Clock clock() {
    return Clock.systemUTC();
}
~~~

Nếu cần nhiều worker hoặc nhiều pod, dùng claim nguyên tử và lease. Không chỉ dùng một @Scheduled poller với SELECT thông thường, vì nhiều instance có thể cùng gửi một job.

## 15. Chọn giữa Spring Scheduler, Quartz và queue có thời điểm giao

Có nhiều lựa chọn triển khai scheduling:

| Cách làm | Ưu điểm | Giới hạn |
|---|---|---|
| Spring @Scheduled poll database | Đơn giản, dễ tích hợp với outbox | Cần tự quản lý trạng thái, claim và lease |
| Spring TaskScheduler | Linh hoạt để lên lịch trong JVM | Lịch trong bộ nhớ không tự bền vững qua restart |
| Quartz JDBC JobStore | Có lịch bền vững, trigger và misfire policy | Cần quản lý schema, cluster và lifecycle job |
| Queue hỗ trợ delayed delivery | Consumer tách biệt và mở rộng theo broker | Cần xử lý cancellation/state revalidation ở consumer |
| Database outbox + worker | Trạng thái nghiệp vụ, retry và audit tập trung | Cần thiết kế poller và cleanup |

Chọn theo yêu cầu:

- Nếu notification là một phần của giao dịch nghiệp vụ, bảng lịch/outbox thường phù hợp vì có thể ghi cùng transaction.
- Nếu cần cron phức tạp, misfire policy hoặc quản lý nhiều trigger, Quartz có thể phù hợp.
- Nếu hạ tầng đã có broker hỗ trợ delayed delivery, có thể publish job có thời điểm giao nhưng vẫn phải kiểm tra trạng thái nghiệp vụ khi consumer nhận.
- Không dùng lịch trong bộ nhớ làm nguồn sự thật duy nhất cho reminder cần tồn tại qua restart.

Dù chọn công cụ nào, dữ liệu nghiệp vụ mới nhất vẫn quyết định có gửi hay không. Một trigger đến đúng giờ không có nghĩa notification chắc chắn còn hiệu lực.

## 16. Xử lý race condition giữa hủy lịch và worker gửi

Một tình huống cần quan tâm:

1. Worker claim reminder.
2. Worker kiểm tra hóa đơn vẫn UNPAID.
3. Người dùng thanh toán hóa đơn.
4. Transaction nghiệp vụ hủy reminder.
5. Worker gửi Slack.

Nếu worker đã claim và đang thực hiện HTTP call, việc cập nhật CANCELLED trong database không thể thu hồi request đã gửi tới Slack.

Có thể giảm rủi ro bằng:

- Kiểm tra trạng thái nghiệp vụ sát thời điểm gửi.
- Dùng expected_version để nhận biết dữ liệu đã thay đổi.
- Kiểm tra lease ownership trước khi gửi.
- Serialize xử lý theo business ID nếu thứ tự rất quan trọng.
- Giữ khoảng thời gian từ final check tới HTTP call ngắn.
- Dùng message update hoặc reply đính chính nếu đã gửi một thông tin lỗi thời.

Có thể dùng một generation counter:

~~~sql
UPDATE invoice
SET status = 'PAID',
    notification_generation = notification_generation + 1
WHERE id = :invoice_id;
~~~

Lịch cũ giữ generation tại lúc tạo. Worker chỉ gửi khi generation vẫn trùng. Khi trạng thái thay đổi, generation tăng và mọi lịch cũ trở thành stale.

Đây là cơ chế phát hiện lịch cũ; nó không thể ngăn tuyệt đối một request đã bắt đầu trước khi transaction thay đổi trạng thái. Nếu nghiệp vụ cần bảo đảm mạnh hơn, cần thiết kế tuần tự hóa theo aggregate và xác định chính sách bù trừ khi trạng thái đổi trong lúc gửi.

## 17. Retry và expiry phải phối hợp với nhau

Một notification có thể gặp rate limit hoặc lỗi mạng. Retry chỉ hợp lệ nếu notification vẫn còn hiệu lực.

Ví dụ:

- Reminder có expires_at = 10:15.
- Slack trả 429 lúc 10:12 với Retry-After: 300.
- Thời điểm thử lại sớm nhất là 10:17.

Job không còn giá trị tại 10:17. Worker phải đánh dấu EXPIRED, không thử gửi sau khi cooldown kết thúc.

Khi lên lịch retry:

~~~java
public RetryDecision planRetry(
        Instant retryAt,
        Instant expiresAt
) {
    if (expiresAt != null && !retryAt.isBefore(expiresAt)) {
        return RetryDecision.expired("retry_after_expiry");
    }

    return RetryDecision.retryAt(retryAt);
}
~~~

RetryDecision là kiểu dữ liệu do ứng dụng định nghĩa. Tính retryAt theo Retry-After nếu có; với lỗi tạm thời khác, dùng exponential backoff có jitter và giới hạn số lần thử.

Cũng cần kiểm tra expiry khi worker thực sự claim lại job. available_at có thể đã tới nhưng expires_at có thể đã qua trong thời gian chờ.

Không dùng một TTL ngắn cho mọi thông báo. Cảnh báo incident có thể vẫn cần được gửi sau vài phút, trong khi reminder cuộc hẹn chỉ hữu ích trước giờ hẹn. Hạn hiệu lực phải theo mục đích nghiệp vụ.

## 18. Ghi nhận lý do bỏ gửi và khả năng vận hành

Bỏ gửi là một kết quả có chủ đích, không phải job biến mất. Cần lưu lý do để người vận hành phân biệt notification bị hủy hợp lệ với lỗi hệ thống.

Một bộ reason code có thể gồm:

| Reason code | Ý nghĩa |
|---|---|
| expired | Đã qua expires_at |
| business_state_changed | Trạng thái hiện tại không còn khớp |
| business_version_changed | Lịch thuộc phiên bản cũ |
| business_record_missing | Đối tượng nghiệp vụ không còn tồn tại |
| duplicate_notification | Đã có delivery tương đương |
| recipient_opted_out | Người nhận không muốn nhận loại thông báo này |
| quiet_hours_deferred | Dời lịch do khung giờ yên lặng |
| maintenance_suppressed | Bị suppression trong maintenance window |
| destination_disabled | Đích gửi bị vô hiệu hóa |
| retry_would_exceed_expiry | Thử lại sẽ vượt hạn hiệu lực |

Metric gợi ý:

- slack_notification_scheduled_total
- slack_notification_sent_total
- slack_notification_cancelled_total
- slack_notification_expired_total
- slack_notification_suppressed_total
- slack_notification_retry_total
- slack_notification_stale_state_total
- slack_notification_oldest_due_age_seconds

Log nên có notification_id, event_id, business_type, business_id hoặc reference đã làm sạch, notification_type, reason_code, workspace_id, destination_key và correlation ID.

Không ghi bot token, webhook URL, Signing Secret hoặc dữ liệu cá nhân không cần thiết. Nếu business_id có thể nhận diện khách hàng hoặc chứa dữ liệu nhạy cảm, dùng reference đã mã hóa hoặc giá trị rút gọn phù hợp với chính sách log.

## 19. Kiểm thử hết hạn và thay đổi trạng thái

Dùng Clock cố định trong unit test để kiểm tra chính xác ranh giới thời gian.

Ví dụ:

~~~java
@Test
void expiredNotificationMustBeSkipped() {
    Instant now = Instant.parse("2026-12-13T03:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);

    ScheduledNotification job = new ScheduledNotification(
        "ntf-100",
        Instant.parse("2026-12-13T02:00:00Z"),
        Instant.parse("2026-12-13T02:59:59Z"),
        "UNPAID",
        7L
    );

    NotificationEligibilityPolicy policy =
        new NotificationEligibilityPolicy(clock, businessReader);

    NotificationEligibility result = policy.evaluate(job);

    assertThat(result.eligible()).isFalse();
    assertThat(result.reason()).isEqualTo("expired");
}
~~~

Các trường hợp cần kiểm tra:

| Test case | Trạng thái đầu vào | Kết quả mong đợi |
|---|---|---|
| Chưa đến giờ | now < scheduled_at | Chưa claim để gửi |
| Đúng giờ | now == scheduled_at | Có thể xử lý nếu còn hiệu lực |
| Hết hạn | now == expires_at | EXPIRED |
| Hóa đơn đã thanh toán | Expected UNPAID, current PAID | CANCELLED |
| Ticket đổi version | Expected version khác current | CANCELLED hoặc SUPERSEDED |
| Incident đã resolve | Job cảnh báo OPEN, current RESOLVED | Bỏ cảnh báo cũ |
| Notification trùng | Delivery tương đương đã gửi | SUPPRESSED |
| Quiet hours | Reminder không khẩn cấp rơi vào khung giờ cấm | Dời lịch hoặc suppression theo policy |
| Retry sau expiry | retryAt >= expires_at | EXPIRED |
| Destination bị tắt | Route không còn hoạt động | BLOCKED |
| Worker restart | Job còn hạn trong database | Tiếp tục xử lý sau khi claim lại |
| Hủy đồng thời | State transition xảy ra khi job đang claim | Kiểm tra version/lease và ghi nhận race policy |

Ngoài unit test, cần integration test với database thật hoặc Testcontainers để xác minh:

- Hai worker không claim cùng một lịch.
- Transaction nghiệp vụ và cancellation cùng commit hoặc cùng rollback.
- Lease hết hạn được phục hồi.
- Cleanup không hủy job đang gửi sai quy tắc.
- Retry không vượt expires_at.
- Job đã SENT không bị gửi lại.
- Lý do CANCELLED, EXPIRED và SUPPRESSED được lưu đúng.

Mock Slack sender trong hầu hết test. Chỉ dùng Slack workspace thử nghiệm khi cần xác nhận payload và transport thực tế.

## 20. Các lỗi thiết kế thường gặp

| Cách làm | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ kiểm tra scheduled_at | Gửi reminder dù nghiệp vụ đã thay đổi | Kiểm tra state và version trước gửi |
| Không có expires_at | Worker restart có thể gửi thông báo quá muộn | Đặt hạn hiệu lực theo loại notification |
| Chỉ dùng cleanup job | Cleanup chạy trễ vẫn có thể gửi job hết hạn | Kiểm tra expiry trong due worker |
| Không hủy lịch khi state transition | Reminder cũ vẫn nằm trong queue | Cancel pending schedules cùng transaction |
| Chỉ kiểm tra trạng thái, không kiểm tra version | Lịch thuộc chu kỳ cũ vẫn có thể gửi | Dùng version hoặc generation |
| Retry bất kể expiry | Notification cũ được gửi sau thời gian chờ | Kiểm tra retryAt với expires_at |
| Dùng @Scheduled riêng cho từng notification | Khó quản lý và không bền vững qua restart | Lưu lịch trong DB/Quartz/queue bền vững |
| Bỏ job mà không lưu reason | Không thể giải thích vì sao không có message | Lưu trạng thái và reason code |
| Giữ transaction khi gọi Slack | Lock database kéo dài theo network latency | Claim transaction ngắn, gửi bên ngoài |
| Giả định cancellation thu hồi request đang bay | Message vẫn có thể tới Slack sau khi hủy | Final check và chính sách bù trừ |
| Dùng một quiet-hours rule cho mọi alert | Critical alert có thể bị trì hoãn sai | Policy theo notification type/severity |

## 21. Checklist trước khi phát hành lịch gửi

- [ ] Mỗi lịch có notification_id ổn định và duy nhất.
- [ ] Có scheduled_at và expires_at phù hợp với nghiệp vụ.
- [ ] Xác định rõ ranh giới hết hạn, ví dụ now >= expires_at.
- [ ] Có business_type và business_id để đọc trạng thái mới nhất.
- [ ] Lưu expected_state hoặc expected_version khi cần.
- [ ] State transition hủy hoặc thay thế các lịch chưa gửi.
- [ ] Worker kiểm tra eligibility trước khi gửi.
- [ ] Job hết hạn không được retry.
- [ ] Rate limit và Retry-After được tính cùng expiry.
- [ ] Quiet hours và suppression policy có ngoại lệ cho thông báo khẩn cấp.
- [ ] Lịch được lưu bền vững qua restart.
- [ ] Claim job an toàn khi chạy nhiều worker.
- [ ] Cancellation và send race có chính sách rõ ràng.
- [ ] Lý do CANCELLED, EXPIRED, SUPPRESSED được ghi nhận.
- [ ] Không lưu credential trong payload.
- [ ] Có unit test với fixed Clock và integration test concurrency.

## 22. Nguyên tắc áp dụng

Một lịch gửi chỉ cho biết khi nào notification có thể được xử lý; nó không chứng minh notification vẫn còn đúng. Trước khi gọi Slack, worker phải xác nhận chưa hết hạn, đối tượng nghiệp vụ vẫn tồn tại, trạng thái/version còn phù hợp, người nhận và destination còn hợp lệ, và không có suppression rule áp dụng.

Khi trạng thái nghiệp vụ thay đổi, hủy hoặc thay thế lịch chưa gửi trong cùng transaction nếu có thể. Dùng expected_version hoặc generation để nhận biết lịch cũ; kiểm tra expiry cả lúc claim và trước retry. Ghi rõ lý do bỏ gửi để vận hành có thể truy vết.

Không thể thu hồi một HTTP request đã tới Slack chỉ bằng cách đổi trạng thái database. Vì vậy, cần thu hẹp race window, serialize theo aggregate khi cần và có cách đính chính nếu thông báo cũ đã được gửi. Thiết kế này giúp reminder và cảnh báo đúng thời điểm, đúng trạng thái và không tạo thêm nhiễu khi dữ liệu nghiệp vụ đã thay đổi.

## 23. Tài liệu tham khảo chính thức

- [Spring Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring TaskScheduler](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-task-scheduler)
- [Spring Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
