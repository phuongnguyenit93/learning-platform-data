# Template cho cảnh báo, kết quả tác vụ, báo cáo và thay đổi trạng thái

## 1. Vì sao cần thiết kế template thông báo?

Một hệ thống Slack notification thường gửi nhiều loại nội dung: cảnh báo sự cố, kết quả một tác vụ nền, báo cáo định kỳ và cập nhật trạng thái. Nếu mỗi service tự nối chuỗi message theo cách riêng, nội dung dễ thiếu thông tin, khó đọc trên mobile, khó kiểm thử và không nhất quán giữa các nhóm.

Template giúp chuẩn hóa cách trình bày mà vẫn giữ dữ liệu của từng sự kiện. Với `SUPPORT_NOTIFICATION_SLACK`, mục tiêu là để người nhận có thể nhanh chóng trả lời bốn câu hỏi:

1. Điều gì đã xảy ra?
2. Mức độ hoặc kết quả hiện tại là gì?
3. Phạm vi ảnh hưởng và thông tin quan trọng nằm ở đâu?
4. Người nhận nên làm gì tiếp theo?

Một template tốt có thứ tự thông tin ổn định, nhãn rõ nghĩa, dữ liệu có thể hành động và nội dung vừa đủ. Slack Block Kit cung cấp các thành phần như `header`, `section`, `fields`, `context` và `actions` để tổ chức message. Không phải thông báo nào cũng cần tất cả thành phần; chỉ thêm thành phần khi nó giúp người nhận hiểu hoặc hành động nhanh hơn.

## 2. Bốn nhóm template chính

Nên bắt đầu với bốn nhóm theo mục đích của message:

| Nhóm | Câu hỏi người nhận cần trả lời | Thông tin cốt lõi |
|---|---|---|
| Alert | Có vấn đề gì cần chú ý ngay? | Tên dịch vụ, severity, môi trường, triệu chứng, ảnh hưởng, thời điểm và đường dẫn điều tra |
| Task result | Tác vụ vừa chạy có kết quả gì? | Tên tác vụ, trạng thái, thời gian chạy, số lượng xử lý, lỗi và liên kết kết quả |
| Report | Xu hướng hoặc kết quả trong một khoảng thời gian là gì? | Kỳ báo cáo, phạm vi, chỉ số chính, thay đổi đáng chú ý và nguồn chi tiết |
| State change | Trạng thái đã thay đổi từ đâu sang đâu? | Trạng thái trước/sau, thời điểm, tác nhân, lý do và bước tiếp theo |

Không nên dùng một template chung rồi chỉ thay tiêu đề cho cả bốn nhóm. Alert cần làm nổi bật mức độ và hành động khẩn cấp; task result cần nói rõ hoàn tất hay thất bại; report cần thể hiện phạm vi và xu hướng; state change cần làm rõ chuyển đổi trạng thái và tác nhân.

## 3. Khung bố cục dùng chung

Có thể thống nhất một cấu trúc nền cho các template:

1. **Tiêu đề:** mô tả sự kiện hoặc đối tượng, ngắn và có ngữ cảnh.
2. **Tóm tắt:** một hoặc hai câu nêu điều đã xảy ra và kết quả hiện tại.
3. **Thông tin chính:** các trường có nhãn, ưu tiên giá trị người nhận cần để ra quyết định.
4. **Hành động hoặc liên kết:** dashboard, runbook, trang tác vụ, báo cáo hoặc incident.
5. **Ngữ cảnh phụ:** thời điểm, nguồn phát sinh, mã tham chiếu hoặc môi trường.

Với Block Kit, khung này thường được ánh xạ như sau:

| Vai trò nội dung | Block Kit element gợi ý |
|---|---|
| Tiêu đề | `header` với `plain_text` hoặc `section` nếu cần định dạng |
| Tóm tắt | `section` với `mrkdwn` |
| Thông tin chính | `section.fields` hoặc một số section riêng |
| Hành động | `actions` với button URL hoặc button tương tác |
| Ngữ cảnh phụ | `context` với `plain_text` hoặc `mrkdwn` |

Message có `blocks` nên có trường `text` cấp cao nhất chứa bản tóm tắt hữu ích. Đây là nội dung fallback cho notification hoặc client không hiển thị đầy đủ blocks và hỗ trợ khả năng tiếp cận. Đừng để `text` chỉ là một từ chung như `Notification`.

## 4. Template cảnh báo (alert)

Alert thường xuất hiện khi hệ thống phát hiện điều kiện cần chú ý. Người nhận phải nhận biết mức độ, dịch vụ bị ảnh hưởng và việc cần làm ngay mà không phải đọc một đoạn log dài.

Một alert nên có:

- Tên dịch vụ hoặc thành phần bị ảnh hưởng.
- Severity theo quy ước thống nhất của tổ chức.
- Environment và region nếu có ý nghĩa.
- Triệu chứng hoặc điều kiện kích hoạt, kèm số liệu và ngưỡng nếu có.
- Thời điểm phát hiện và thời gian kéo dài nếu đã biết.
- Tác động đã xác minh; nếu chưa biết, ghi rõ đang đánh giá.
- Một hành động chính như mở dashboard hoặc runbook.

Ví dụ payload Block Kit:

```json
{
  "channel": "C012ABCDEF",
  "text": "SEV-2: billing-api có tỷ lệ giao dịch thất bại tăng trên production. Mở dashboard thanh toán để điều tra.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API: tỷ lệ lỗi tăng"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*SEV-2* — tỷ lệ giao dịch thất bại đã vượt ngưỡng cảnh báo. Nhóm đang điều tra nguyên nhân."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Dịch vụ*\nbilling-api"
        },
        {
          "type": "mrkdwn",
          "text": "*Môi trường*\nproduction"
        },
        {
          "type": "mrkdwn",
          "text": "*Tỷ lệ lỗi*\n8.4% (ngưỡng 5%)"
        },
        {
          "type": "mrkdwn",
          "text": "*Phát hiện lúc*\n2026-12-13 10:15 UTC"
        }
      ]
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Mở dashboard"
          },
          "url": "https://monitoring.example.com/d/billing",
          "action_id": "open_billing_dashboard"
        },
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Mở runbook"
          },
          "url": "https://wiki.example.com/runbooks/billing-errors",
          "action_id": "open_billing_runbook"
        }
      ]
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Nguồn: Support Notification · Incident: inc-7f21"
        }
      ]
    }
  ]
}
```

Số liệu và URL trong ví dụ là dữ liệu minh họa. Khi triển khai, phải lấy severity, ngưỡng và đường dẫn từ nguồn có thẩm quyền. Không tự suy diễn tác động nếu chưa có bằng chứng.

### Quy ước severity

Hãy định nghĩa severity ở cấp sản phẩm hoặc tổ chức, không để từng service tự đặt nhãn tùy ý. Ví dụ:

| Mức | Ý nghĩa | Nội dung nên thể hiện |
|---|---|---|
| `SEV-1` | Sự cố nghiêm trọng, ảnh hưởng lớn hoặc gián đoạn dịch vụ trọng yếu | Tác động đã xác minh, người/nhóm chịu trách nhiệm và hành động khẩn cấp |
| `SEV-2` | Sự cố đáng kể cần đội phụ trách xử lý sớm | Thành phần ảnh hưởng, triệu chứng và đường dẫn điều tra |
| `SEV-3` | Vấn đề có phạm vi hạn chế hoặc đã có biện pháp giảm thiểu | Tóm tắt và bước theo dõi |
| `INFO` | Thông tin vận hành, không yêu cầu phản ứng khẩn cấp | Sự kiện và liên kết tham khảo |

Đây chỉ là ví dụ. Nếu tổ chức đã có ma trận severity riêng, template phải dùng đúng ma trận đó. Không dựa vào màu sắc hoặc emoji duy nhất để truyền mức độ; ghi rõ nhãn văn bản như `SEV-2` để dễ đọc và dễ tìm kiếm.

## 5. Template kết quả tác vụ (task result)

Task result thông báo một job, batch, pipeline hoặc thao tác tự động đã hoàn tất. Người nhận cần biết tác vụ có chạy xong không, kết quả bao nhiêu, có phần nào thất bại và có cần can thiệp không.

Các trường thường cần:

- Tên tác vụ và mã lần chạy (`run_id`).
- Trạng thái cuối cùng: `SUCCEEDED`, `PARTIAL`, `FAILED` hoặc trạng thái đã chuẩn hóa.
- Thời điểm bắt đầu, kết thúc và thời lượng.
- Số bản ghi hoặc đơn vị đã xử lý, thành công, bỏ qua và thất bại.
- Lỗi đại diện đã được làm sạch; không đưa stack trace dài vào channel.
- Liên kết đến log, artifact hoặc trang chi tiết lần chạy.

Ví dụ task thành công:

```json
{
  "channel": "C012ABCDEF",
  "text": "Tác vụ đồng bộ khách hàng đã hoàn tất: 12.480 bản ghi thành công, không có lỗi.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Customer sync hoàn tất"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Tác vụ đã kết thúc với trạng thái *SUCCEEDED*."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "plain_text",
          "text": "Run ID: run-20261213-014"
        },
        {
          "type": "plain_text",
          "text": "Thời lượng: 4 phút 32 giây"
        },
        {
          "type": "mrkdwn",
          "text": "*Thành công*\n12.480"
        },
        {
          "type": "mrkdwn",
          "text": "*Thất bại*\n0"
        }
      ]
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Xem chi tiết lần chạy"
          },
          "url": "https://jobs.example.com/runs/run-20261213-014",
          "action_id": "open_customer_sync_run"
        }
      ]
    }
  ]
}
```

Với trạng thái `PARTIAL`, phải nói rõ phần nào thành công và phần nào cần xử lý. Không gắn nhãn `SUCCEEDED` chỉ vì process kết thúc với exit code 0 nếu có record bị bỏ sót hoặc bước nghiệp vụ chưa hoàn thành.

## 6. Template kết quả thất bại

Thông báo lỗi nên đưa ra thông tin đủ để bắt đầu điều tra mà không làm lộ dữ liệu nội bộ. Một cấu trúc hữu ích:

- Tên tác vụ và run ID.
- Trạng thái `FAILED`.
- Bước thất bại hoặc nhóm lỗi.
- Thời điểm và thời lượng trước khi thất bại.
- Một dòng mô tả đã làm sạch.
- Liên kết đến log có kiểm soát quyền truy cập.
- Hành động tiếp theo như kiểm tra credential, retry thủ công hoặc liên hệ owner.

Ví dụ nội dung:

```text
Customer sync thất bại ở bước fetch-source.
Run ID: run-20261213-015
Đã xử lý: 4.200 / 12.480 bản ghi
Nguyên nhân: upstream_timeout
Hành động: kiểm tra trạng thái upstream trước khi chạy lại.
```

Không đưa nguyên văn exception có thể chứa query, email, access token, URL nội bộ hoặc dữ liệu khách hàng vào message. Hãy dùng mã lỗi ổn định và liên kết đến log chi tiết đã được phân quyền.

Nếu job có thể chạy lại, nêu rõ retry có an toàn hay không. Ví dụ, một job idempotent có thể được chạy lại sau khi upstream phục hồi; một tác vụ ghi dữ liệu không idempotent cần bước đối soát trước khi chạy lại.

## 7. Template báo cáo (report)

Report thường tổng hợp nhiều event hoặc metric trong một khoảng thời gian. Người đọc cần biết kỳ báo cáo, phạm vi, chỉ số chính và điều gì thay đổi so với kỳ trước.

Một report Slack nên là bản tóm tắt, không phải bản sao của toàn bộ báo cáo phân tích. Nên có:

- Tên báo cáo và kỳ báo cáo, gồm timezone.
- Phạm vi: dịch vụ, workspace, region, tenant hoặc nhóm dữ liệu.
- Hai đến năm chỉ số quan trọng nhất cho quyết định.
- So sánh với baseline hoặc kỳ trước nếu có dữ liệu tương đương.
- Điểm bất thường hoặc xu hướng đáng chú ý.
- Liên kết đến dashboard hoặc tài liệu đầy đủ.

Ví dụ payload:

```json
{
  "channel": "C012ABCDEF",
  "text": "Báo cáo vận hành tuần 50: 99.95% availability, 3 incident và thời gian phản hồi trung vị 182 ms. Xem dashboard để biết chi tiết.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Báo cáo vận hành — Tuần 50"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Phạm vi: production · 07–13/12/2026 · UTC"
        }
      ]
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Availability*\n99.95%"
        },
        {
          "type": "mrkdwn",
          "text": "*Incidents*\n3"
        },
        {
          "type": "mrkdwn",
          "text": "*Median latency*\n182 ms"
        },
        {
          "type": "mrkdwn",
          "text": "*Error rate*\n0.08%"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Điểm đáng chú ý:* availability giảm nhẹ so với tuần trước; cả ba incident đã được đóng. Cần theo dõi latency của payment gateway trong tuần tới."
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": {
            "type": "plain_text",
            "text": "Mở báo cáo đầy đủ"
          },
          "url": "https://reports.example.com/operations/week-50",
          "action_id": "open_weekly_operations_report"
        }
      ]
    }
  ]
}
```

Các chỉ số trong ví dụ là dữ liệu giả định. Khi tạo report, phải ghi rõ timezone và khoảng thời gian bao gồm hay không bao gồm mốc cuối. Không so sánh hai kỳ có độ dài hoặc phạm vi khác nhau mà không giải thích.

## 8. Template thay đổi trạng thái (state change)

State change thông báo một đối tượng đã chuyển từ trạng thái cũ sang trạng thái mới. Đối tượng có thể là incident, deployment, ticket, payment, job hoặc subscription.

Một message state change cần có:

- Tên đối tượng và ID tham chiếu.
- Trạng thái trước và trạng thái sau.
- Thời điểm chuyển đổi, kèm timezone.
- Tác nhân hoặc hệ thống tạo thay đổi nếu đã biết.
- Lý do hoặc điều kiện dẫn đến chuyển đổi.
- Bước tiếp theo hoặc owner nếu trạng thái mới yêu cầu hành động.

Ví dụ:

```json
{
  "channel": "C012ABCDEF",
  "text": "Incident inc-7f21 đã chuyển từ INVESTIGATING sang RESOLVED lúc 10:42 UTC. Dịch vụ đã phục hồi; tiếp tục theo dõi sau khắc phục.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Incident đã được khôi phục"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*inc-7f21* — trạng thái đã thay đổi."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Trước*\nINVESTIGATING"
        },
        {
          "type": "mrkdwn",
          "text": "*Sau*\nRESOLVED"
        },
        {
          "type": "plain_text",
          "text": "Thời điểm: 10:42 UTC"
        },
        {
          "type": "plain_text",
          "text": "Tác nhân: incident automation"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Lý do:* tỷ lệ lỗi đã trở về dưới ngưỡng trong thời gian xác nhận. *Tiếp theo:* tiếp tục theo dõi và hoàn tất post-incident review."
      }
    }
  ]
}
```

Trạng thái trước/sau nên lấy từ state transition đã được ghi nhận trong hệ thống nghiệp vụ, không tự dựng từ nội dung message. Nếu không biết tác nhân, ghi `Hệ thống tự động` hoặc bỏ trường đó; không bịa tên người thực hiện.

## 9. Chọn update message hay gửi reply khi trạng thái thay đổi

Một state change có thể được thể hiện bằng cách cập nhật message gốc hoặc gửi reply trong thread. Chọn cách phù hợp với mục tiêu thông tin:

| Cách thể hiện | Khi phù hợp | API thường dùng |
|---|---|---|
| Cập nhật message hiện tại | Message đại diện cho trạng thái mới nhất và người đọc chỉ cần thấy trạng thái hiện tại | `chat.update` với `channel` và `ts` đã lưu |
| Gửi reply trong thread | Cần giữ lịch sử từng chuyển đổi hoặc diễn biến điều tra | `chat.postMessage` với `thread_ts` của message gốc |
| Reply và broadcast | Một mốc trong thread cần xuất hiện ở luồng chính của channel | `chat.postMessage` với `thread_ts` và `reply_broadcast: true` |
| Message mới | Một sự kiện độc lập hoặc incident mới cần một thông báo gốc riêng | `chat.postMessage` không có `thread_ts` |

`chat.update` cần tham chiếu message đã có và token có quyền phù hợp. Không dùng Incoming Webhooks để cập nhật một message đã gửi; webhook phù hợp cho việc đăng nội dung đến đích đã cấu hình. Nếu cần update, reply hoặc lưu `ts`, Slack Web API thường phù hợp hơn.

Đừng tạo một message mới cho mọi lần polling trạng thái nếu mục tiêu chỉ là cập nhật một bảng trạng thái. Ngược lại, nếu cần audit đầy đủ từng chuyển đổi, không ghi đè message cũ đến mức làm mất lịch sử. Quyết định này nên nhất quán theo loại đối tượng.

## 10. Data contract tách khỏi cách trình bày

Không nên để template đọc trực tiếp một entity database lớn hoặc nhận một `Map` tùy ý chứa mọi trường. Hãy tạo một model chỉ chứa dữ liệu được phép xuất hiện trong Slack.

Ví dụ Java records:

```java
import java.time.Instant;
import java.util.List;

public record AlertTemplateData(
    String serviceName,
    String severity,
    String environment,
    String summary,
    String impact,
    String metricLabel,
    String metricValue,
    String threshold,
    Instant detectedAt,
    String dashboardUrl,
    String runbookUrl,
    String incidentId
) {}

public record TaskResultTemplateData(
    String taskName,
    String runId,
    String status,
    Instant startedAt,
    Instant finishedAt,
    long processedCount,
    long successCount,
    long failureCount,
    String safeErrorCode,
    String detailsUrl
) {}

public record StateChangeTemplateData(
    String entityType,
    String entityId,
    String previousState,
    String currentState,
    Instant changedAt,
    String actorLabel,
    String reason,
    String nextActionUrl
) {}
```

Các record trên là ví dụ rút gọn. Report có thể có model riêng gồm `periodStart`, `periodEnd`, `timezone`, danh sách metric đã chọn và phần insight đã xác minh. Dùng kiểu dữ liệu rõ ràng giúp kiểm tra trường bắt buộc, định dạng thời gian và quyền chia sẻ trước khi render.

Không đưa token, webhook URL, raw exception, stack trace hoặc entity có trường nhạy cảm vào template data. Model của template là ranh giới kiểm soát dữ liệu trước khi nội dung rời khỏi ứng dụng.

## 11. Tách template renderer khỏi Slack sender

Nên chia luồng thành các bước:

1. **Event handler:** nhận event và xác định loại thông báo.
2. **Data assembler:** lấy dữ liệu nghiệp vụ, xác minh và tạo typed template data.
3. **Policy check:** kiểm tra severity, audience, quyền chia sẻ và nội dung được phép.
4. **Template renderer:** tạo `text` fallback và danh sách Block Kit blocks.
5. **Slack sender:** chọn Web API hoặc Incoming Webhooks và gửi payload.
6. **Delivery recorder:** lưu kết quả gửi và tham chiếu message nếu Slack trả về.

```mermaid
flowchart TD
    A[Business event] --> B[Event handler]
    B --> C[Data assembler]
    C --> D[Audience and content policy]
    D --> E[Template renderer]
    E --> F[Fallback text + Block Kit]
    F --> G[Slack sender]
    G --> H[Web API / Incoming Webhook]
    H --> I[Delivery history]
```

Renderer không nên tự gọi Slack API. Sender không nên tự quyết định nội dung nghiệp vụ. Khi tách như vậy, có thể unit test template mà không cần mạng và thay đổi cách gửi mà không phải viết lại quy tắc trình bày.

## 12. Quản lý template ID và version

Mỗi template nên có ID ổn định, version và loại thông báo. Ví dụ:

| Template ID | Version | Loại |
|---|---:|---|
| `slack.alert.default` | 1 | Alert |
| `slack.task-result.success` | 1 | Task success |
| `slack.task-result.failure` | 1 | Task failure |
| `slack.report.weekly-operations` | 2 | Weekly report |
| `slack.state-change.incident` | 1 | Incident state change |

Version giúp giải thích vì sao hai message được tạo ở hai thời điểm có bố cục khác nhau. Nếu template thay đổi theo cách không tương thích, hãy tăng version và giữ khả năng đọc lại metadata cũ trong thời gian cần audit.

Không nhất thiết phải lưu toàn bộ JSON đã render cho mọi message. Có thể lưu `template_id`, `template_version`, event ID và payload reference theo chính sách retention. Với các thông báo quan trọng cần tái dựng chính xác, có thể lưu bản payload đã làm sạch hoặc hash cùng dữ liệu phiên bản.

Không sửa template để âm thầm đổi ý nghĩa một field. Ví dụ, nếu `duration` trước đây tính bằng giây rồi chuyển sang milliseconds, phải đổi tên hoặc version để người đọc không hiểu nhầm.

## 13. Định dạng thời gian, số liệu và đơn vị

Thông báo vận hành thường có timestamp và metric. Định dạng không nhất quán khiến người nhận so sánh sai hoặc không biết số liệu thuộc khoảng thời gian nào.

Các quy tắc nên áp dụng:

- Hiển thị timezone, chẳng hạn `UTC` hoặc `Asia/Ho_Chi_Minh`, đặc biệt với report và state change.
- Dùng một định dạng ngày giờ nhất quán trong cùng hệ thống.
- Giữ đơn vị cạnh giá trị: `182 ms`, `4.2 GB`, `8.4%`.
- Phân biệt giá trị tuyệt đối và tỷ lệ phần trăm.
- Với report, nêu rõ kỳ bắt đầu/kết thúc và phạm vi dữ liệu.
- Nếu metric chưa có dữ liệu, ghi `Chưa có dữ liệu` thay vì hiển thị `0`.
- Nếu impact chưa xác minh, ghi `Đang đánh giá` thay vì suy đoán.

Không hiển thị số thập phân quá dài nếu không giúp ra quyết định. Có thể làm tròn để đọc nhanh nhưng không làm thay đổi ngưỡng hoặc che mất một cảnh báo quan trọng.

## 14. Kiểm soát nội dung động và escaping

Nội dung động có thể đến từ tên service, tenant, ticket, error code hoặc comment. Khi đưa dữ liệu vào `mrkdwn`, phải xử lý ký tự đặc biệt `&`, `<` và `>` theo cú pháp Slack. Khi tạo JSON, vẫn phải serialize bằng Jackson hoặc Slack SDK; escaping mrkdwn và JSON serialization là hai bước khác nhau.

Ví dụ hàm escape văn bản chèn vào mrkdwn:

```java
public static String escapeSlackMrkdwn(String value) {
    if (value == null) {
        return "";
    }

    return value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Hàm thay `&` trước để không escape lại dấu `&` vừa tạo. Chỉ áp dụng nó cho phần văn bản động được chèn vào mrkdwn; không escape URL tùy tiện rồi đặt vào vị trí URL. URL cần được tạo bằng URI builder, xác thực scheme/host và kiểm tra audience.

Với trường không cần định dạng, ưu tiên vị trí `plain_text` được schema hỗ trợ. Không dùng dữ liệu không tin cậy làm cú pháp mention như `<!channel>` hoặc `<@U...>`.

## 15. Bảo vệ dữ liệu theo audience

Một event có thể được gửi đến channel nội bộ và channel Slack Connect. Hai nhóm người nhận không nhất thiết được phép xem cùng một nội dung.

Hãy phân loại dữ liệu trước khi render:

| Nhóm dữ liệu | Channel nội bộ | Channel có đối tác |
|---|---|---|
| Tên dịch vụ và trạng thái công khai của dịch vụ | Theo chính sách | Theo chính sách chia sẻ |
| Incident ID nội bộ | Có thể được phép | Chỉ chia sẻ nếu đã phê duyệt |
| Stack trace, hostname hoặc URL nội bộ | Chỉ nhóm có quyền cần thiết | Không chia sẻ mặc định |
| Email, thông tin khách hàng hoặc dữ liệu thanh toán | Chỉ khi thực sự cần và được phép | Che hoặc loại bỏ trừ khi có phê duyệt rõ |
| Runbook nội bộ | Theo quyền truy cập | Không đưa vào message đối tác nếu không thể truy cập |
| Tóm tắt tác động dành cho khách hàng | Có thể dùng | Dùng bản đã được phê duyệt |

Không render một message nội bộ rồi gửi nguyên văn sang channel đối tác. Hãy tạo model hoặc template riêng theo audience, dùng allowlist field và URL phù hợp. Quyền truy cập Slack channel không thay thế việc kiểm tra dữ liệu trước khi gửi.

## 16. Kiểm soát độ dài và lượng thông tin

Message quá dài làm người nhận khó quét nhanh và có thể vượt giới hạn của Slack. Nên ưu tiên:

- Tóm tắt ngắn ở phần đầu.
- Chỉ đưa các metric quan trọng nhất vào fields.
- Đưa log chi tiết, danh sách record và báo cáo lớn vào hệ thống lưu trữ có kiểm soát.
- Dùng một liên kết có nhãn để mở nội dung đầy đủ.
- Giới hạn số button vào các hành động chính.
- Cắt bớt nội dung dài theo ranh giới có ý nghĩa và chỉ rõ phần chi tiết nằm ở đâu.

Slack có giới hạn về số block, số phần tử trong một số block và độ dài text. Các giới hạn có thể khác nhau theo element và thay đổi theo tài liệu nền tảng. Hãy kiểm tra giới hạn hiện hành của Block Kit khi triển khai, validate payload trước khi gửi và không dựa vào việc Slack sẽ tự cắt nội dung theo cách mong muốn.

## 17. Tái sử dụng message và gom cập nhật

Không phải mọi event đều cần tạo message mới. Để giảm channel noise:

- Alert mới hoặc incident mới thường tạo message gốc.
- Cập nhật chi tiết của cùng incident có thể gửi reply trong thread.
- Nếu chỉ cần hiển thị trạng thái mới nhất, có thể dùng `chat.update` để cập nhật message hiện tại.
- Mốc quan trọng có thể broadcast reply bằng `reply_broadcast: true` theo chính sách.
- Report định kỳ nên có một message cho mỗi kỳ hoặc mỗi phạm vi đã xác định, tránh gửi lại do job retry.

Nếu dùng `chat.update`, cần lưu `channel_id` và `ts` của message gốc. Incoming Webhooks không cung cấp khả năng cập nhật message theo cách tương đương; trường hợp cần update hoặc thread lifecycle nên dùng Web API.

Có thể gom nhiều thay đổi nhỏ trong một khoảng thời gian thành một bản cập nhật nếu nghiệp vụ cho phép. Không gom các alert độc lập có mức độ khẩn cấp khác nhau đến mức người nhận không phân biệt được.

## 18. Kiểm thử template

Template cần được kiểm thử độc lập với transport. Một bộ test có thể bao gồm:

1. Mỗi template có `template_id` và version đúng.
2. Alert luôn có service, severity, môi trường và thời điểm; trường impact không được bịa khi chưa có dữ liệu.
3. Task result thể hiện đúng `SUCCEEDED`, `PARTIAL` hoặc `FAILED` và các bộ đếm khớp dữ liệu nguồn.
4. Report có kỳ báo cáo, timezone, phạm vi và đơn vị metric.
5. State change thể hiện đúng trạng thái trước/sau và tác nhân nếu biết.
6. Fallback `text` truyền đạt ý chính ngay cả khi không hiển thị blocks.
7. Button label là `plain_text`; URL đã xác thực và phù hợp audience.
8. Dữ liệu động chứa `&`, `<`, `>` không phá cú pháp mrkdwn.
9. Nội dung không chứa token, webhook URL, stack trace thô hoặc dữ liệu ngoài allowlist.
10. Payload tuân thủ schema và giới hạn Block Kit hiện hành.
11. Message hiển thị dễ đọc trên desktop và mobile.
12. Template thay đổi có version rõ ràng và không làm sai ý nghĩa dữ liệu cũ.

Có thể snapshot JSON đã render để so sánh thay đổi template trong pull request. Snapshot không thay thế kiểm thử schema; nên validate payload bằng Block Kit Builder hoặc công cụ kiểm tra phù hợp và gửi thử vào channel phát triển.

## 19. Ví dụ Java: chọn renderer theo loại thông báo

Có thể dùng một interface renderer chung và implementation riêng cho từng loại message:

```java
public interface SlackTemplateRenderer<T> {
    RenderedSlackMessage render(T data);
}

public record RenderedSlackMessage(
    String templateId,
    int templateVersion,
    String fallbackText,
    java.util.List<java.util.Map<String, Object>> blocks
) {}
```

Các renderer cụ thể:

```java
public final class AlertTemplateRenderer
        implements SlackTemplateRenderer<AlertTemplateData> {
    @Override
    public RenderedSlackMessage render(AlertTemplateData data) {
        // Validate required alert fields, escape dynamic mrkdwn,
        // build header/section/fields/actions and fallback text.
        throw new UnsupportedOperationException("Illustrative template");
    }
}

public final class TaskResultTemplateRenderer
        implements SlackTemplateRenderer<TaskResultTemplateData> {
    @Override
    public RenderedSlackMessage render(TaskResultTemplateData data) {
        // Render status, duration, counts and a safe details link.
        throw new UnsupportedOperationException("Illustrative template");
    }
}
```

Các method body trên được để ở dạng minh họa vì việc dựng block có thể dùng Slack Java SDK model builders hoặc DTO JSON của ứng dụng. Trong code thật, thay phần placeholder bằng builder tương ứng và kiểm thử JSON đầu ra. Không đưa `UnsupportedOperationException` vào implementation production.

Sau khi renderer trả `RenderedSlackMessage`, sender chuyển `fallbackText` và `blocks` vào request Web API hoặc webhook payload. Delivery history lưu template ID/version cùng event và kết quả gửi để có thể truy vết.

## 20. Ví dụ quy trình chọn template

Giả sử notification service nhận các event:

| Event | Renderer | Cách gửi gợi ý |
|---|---|---|
| `PAYMENT_ERROR_THRESHOLD_EXCEEDED` | Alert renderer | Message gốc, các cập nhật sau vào thread |
| `CUSTOMER_SYNC_COMPLETED` | Task result success renderer | Một message kết quả, có link đến run |
| `CUSTOMER_SYNC_FAILED` | Task result failure renderer | Một message lỗi đã làm sạch, có link log |
| `WEEKLY_OPERATIONS_SUMMARY` | Report renderer | Một message tóm tắt theo kỳ |
| `INCIDENT_STATE_CHANGED` | State change renderer | Reply hoặc update message theo chính sách incident |

```mermaid
flowchart TD
    A[Notification event] --> B{Event type}
    B -->|Alert| C[Alert renderer]
    B -->|Task result| D[Task result renderer]
    B -->|Report| E[Report renderer]
    B -->|State change| F[State change renderer]
    C --> G[Rendered message]
    D --> G
    E --> G
    F --> G
    G --> H[Audience policy + validation]
    H --> I[Slack sender]
    I --> J[Delivery history]
```

Việc chọn renderer dựa trên event type đã chuẩn hóa, không dựa vào nội dung chuỗi tự do. Nếu event type không được nhận diện, đưa event vào dead-letter hoặc trạng thái lỗi cấu hình; không tự chọn template gần giống.

## 21. Những lỗi thiết kế thường gặp

- **Dùng cùng một template cho alert, report và task result:** người nhận không thấy ngay thông tin quan trọng của từng loại.
- **Tiêu đề không có ngữ cảnh:** `Failed` hoặc `Update` không cho biết dịch vụ hay tác vụ nào gặp vấn đề.
- **Không có fallback text:** message có blocks khó sử dụng trong notification hoặc client không hiển thị đầy đủ.
- **Dựa vào emoji hoặc màu sắc để biểu thị severity:** nhãn văn bản phải thể hiện rõ mức độ.
- **Đưa toàn bộ stack trace vào channel:** gây nhiễu và có thể lộ secret; dùng error code và link log được bảo vệ.
- **Không ghi timezone hoặc đơn vị:** người nhận có thể đọc sai thời điểm và metric.
- **Hiển thị `0` khi chưa có dữ liệu:** phân biệt giá trị bằng 0 với dữ liệu chưa có.
- **Gửi cùng message nội bộ cho đối tác:** phải kiểm tra audience và dùng template/field allowlist riêng.
- **Chèn dữ liệu động vào mrkdwn mà không escape:** có thể làm hỏng định dạng hoặc tạo mention/link ngoài ý muốn.
- **Đặt URL tùy ý vào button:** xác minh scheme, host và quyền truy cập trước khi render.
- **Tạo message mới cho mọi lần polling:** làm channel bị ngập; cân nhắc thread hoặc `chat.update`.
- **Không version template:** khó giải thích khác biệt giữa các message lịch sử.
- **Không validate giới hạn Block Kit:** payload có thể bị Slack từ chối.

## 22. Nguyên tắc triển khai

Hãy thiết kế template theo mục đích của người nhận: alert làm nổi bật mức độ và hành động; task result cho biết kết quả cùng số liệu; report tóm tắt kỳ và xu hướng; state change ghi rõ trạng thái trước/sau và bước tiếp theo. Giữ data contract riêng khỏi renderer và sender, tạo fallback text hữu ích, dùng đúng loại text object theo schema, kiểm tra dữ liệu động và audience trước khi gửi.

Chuẩn hóa template ID/version, định dạng thời gian và đơn vị, giới hạn nội dung trong Slack và đưa dữ liệu chi tiết vào liên kết có kiểm soát. Dùng thread hoặc update message khi cần duy trì ngữ cảnh, đồng thời kiểm thử payload và khả năng đọc trên client Slack trước khi phát hành.
