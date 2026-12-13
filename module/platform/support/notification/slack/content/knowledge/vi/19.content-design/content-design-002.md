# Nội dung tối thiểu giúp người nhận hiểu sự kiện mà không mở nhiều liên kết

Một thông báo Slack tốt cần giúp người nhận trả lời nhanh bốn câu hỏi: **điều gì vừa xảy ra, ảnh hưởng tới đâu, ai cần làm gì và xem chi tiết ở đâu**. Nếu người nhận phải mở nhiều dashboard, tìm mã incident trong log rồi mới hiểu thông báo nói về service nào, nội dung đang thiếu thông tin quan trọng.

Trong hệ thống thông báo Slack cho Java/Spring, nội dung nên được thiết kế như một bản tóm tắt vận hành có thể hiểu độc lập. Message cần đưa sự kiện, mức độ, đối tượng bị ảnh hưởng, trạng thái và hành động tiếp theo lên trước; liên kết chỉ dùng để mở rộng thông tin hoặc thực hiện một hành động cụ thể.

Bài học này trình bày cách chọn thông tin tối thiểu, tổ chức thứ tự đọc, thiết kế message text và Block Kit, chọn liên kết chính, viết nội dung theo từng loại sự kiện và kiểm tra khả năng hiểu nhanh của người nhận. Mục tiêu là giảm số lần phải mở liên kết, giảm nhiễu channel và giúp người nhận quyết định đúng ngay từ thông báo.

## 1. Thế nào là một thông báo tự đủ thông tin?

Một thông báo tự đủ thông tin cho phép người nhận hiểu bản chất sự kiện mà không cần mở liên kết đầu tiên. Người nhận vẫn có thể cần dashboard để điều tra sâu, nhưng không cần mở dashboard chỉ để biết thông báo đang nói về vấn đề gì.

Một message vận hành nên trả lời được các câu hỏi sau:

| Câu hỏi | Thông tin cần có | Ví dụ |
|---|---|---|
| Điều gì xảy ra? | Sự kiện hoặc thay đổi trạng thái | Payment API không kết nối được database |
| Ảnh hưởng tới đâu? | Service, môi trường, phạm vi hoặc người dùng bị ảnh hưởng | Production, thanh toán mới bị gián đoạn |
| Mức độ ra sao? | Severity hoặc mức ưu tiên có ý nghĩa | High |
| Khi nào xảy ra? | Thời điểm và múi giờ nếu cần | 10:42 ICT |
| Hiện trạng là gì? | Đang điều tra, đã giảm ảnh hưởng, đã phục hồi | Đang điều tra |
| Ai cần làm gì? | Owner hoặc hành động kế tiếp | Payment on-call kiểm tra DB connection pool |
| Xem thêm ở đâu? | Một liên kết chính tới nguồn chi tiết | Mở incident |

Không phải message nào cũng cần mọi trường. Một thông báo deployment thành công có thể chỉ cần service, version, environment và kết quả. Một cảnh báo incident cần thêm impact, owner và next action.

Điều quan trọng là thông tin có ích phải nằm trong message. Không dùng một câu chung chung như “Có sự cố, xem dashboard” rồi yêu cầu người nhận tự tìm ngữ cảnh.

## 2. Xây dựng thứ tự thông tin theo mức độ quan trọng

Người đọc thường quét message trong channel trước khi quyết định có mở thread hoặc liên kết hay không. Đặt thông tin quan trọng nhất ở đầu và dùng nhãn nhất quán.

Một thứ tự phù hợp cho cảnh báo vận hành:

1. **Sự kiện và mức độ**: vấn đề hoặc thay đổi gì vừa xảy ra.
2. **Đối tượng bị ảnh hưởng**: service, môi trường, region hoặc thành phần.
3. **Impact**: người dùng hoặc luồng nghiệp vụ bị ảnh hưởng thế nào.
4. **Trạng thái và owner**: ai đang xử lý, đã làm gì.
5. **Next action**: bước tiếp theo và thời điểm cập nhật dự kiến nếu có.
6. **Liên kết chi tiết**: nơi cần mở khi muốn điều tra sâu.

Ví dụ message yếu:

~~~text
:warning: Alert triggered. Please investigate.
Details: https://monitoring.example.com
~~~

Người nhận chưa biết alert thuộc service nào, môi trường nào, điều kiện nào đã kích hoạt và ai chịu trách nhiệm.

Ví dụ rõ hơn:

~~~text
:warning: [HIGH] Payment API mất kết nối database
Service: payment-api | Environment: production
Impact: Yêu cầu thanh toán mới có thể thất bại.
Trạng thái: Đang điều tra | Owner: Payment on-call
Next: Kiểm tra connection pool và trạng thái db-prod-02.
Mở incident: <https://status.example.com/incidents/INC-2026-031|INC-2026-031>
~~~

Người nhận đã hiểu vấn đề và hướng xử lý mà chưa cần mở incident. Liên kết cung cấp lịch sử, log và dữ liệu chuyên sâu.

### 2.1. Đặt mức độ rõ ràng, tránh chỉ dựa vào màu hoặc emoji

Nếu dùng emoji để biểu thị severity, vẫn phải ghi nhãn bằng chữ. Emoji có thể hiển thị khác nhau trên client, theme hoặc thiết bị hỗ trợ tiếp cận.

| Nhãn | Ý nghĩa cần thống nhất |
|---|---|
| `CRITICAL` | Sự cố nghiêm trọng cần phản ứng ngay theo quy trình on-call |
| `HIGH` | Ảnh hưởng đáng kể, cần người phụ trách xử lý sớm |
| `MEDIUM` | Có suy giảm hoặc rủi ro nhưng còn biện pháp giảm ảnh hưởng |
| `LOW` | Thông tin cần theo dõi, không cần phản ứng khẩn cấp |
| `INFO` | Thông tin trạng thái, không phải cảnh báo lỗi |

Định nghĩa severity phải thống nhất với quy trình vận hành của tổ chức. Không gán `CRITICAL` chỉ vì một metric vượt ngưỡng trong thời gian ngắn nếu chưa có tác động tương ứng.

Tránh gửi `@here`, `@channel` hoặc `@everyone` cho mọi cảnh báo. Mention hàng loạt chỉ nên dùng khi có quy trình và lý do rõ ràng. Nếu có owner cụ thể, ưu tiên mention đúng người hoặc nhóm chịu trách nhiệm bằng ID đã được cấu hình và xác minh.

## 3. Phân biệt thông tin bắt buộc và thông tin mở rộng

Nội dung tối thiểu không có nghĩa là đưa mọi trường dữ liệu vào một message. Cần chọn thông tin theo mục tiêu của sự kiện.

### 3.1. Thông tin cốt lõi

Thông thường, một thông báo cần:

- Tên sự kiện hoặc trạng thái thay đổi.
- Service hoặc đối tượng bị ảnh hưởng.
- Môi trường khi có nhiều môi trường.
- Impact ngắn gọn, cụ thể.
- Trạng thái hiện tại hoặc hành động tiếp theo.
- Một mã tham chiếu ổn định để trao đổi và truy vết.

### 3.2. Thông tin mở rộng

Các dữ liệu sau thường phù hợp với dashboard hoặc thread:

- Stack trace đầy đủ.
- Danh sách hàng trăm request lỗi.
- Toàn bộ log hoặc payload.
- Các metric chi tiết theo từng node.
- Danh sách nhiều liên kết phụ.
- Lịch sử mọi lần retry.
- Thông tin cấu hình nội bộ không cần cho người nhận đầu tiên.

Không chèn log dài vào channel chỉ vì có thể. Nếu cần giữ bằng chứng, gửi phần tóm tắt và link tới hệ thống log có quyền truy cập phù hợp.

### 3.3. Bảng chọn trường theo loại thông báo

| Loại thông báo | Trường nên có | Có thể để ở liên kết chi tiết |
|---|---|---|
| Incident mở mới | ID, severity, service, environment, impact, owner, next action | Timeline, log, biểu đồ, danh sách request lỗi |
| Incident cập nhật | ID, trạng thái mới, thay đổi từ lần trước, owner/next step | Toàn bộ lịch sử xử lý |
| Incident phục hồi | ID, service, thời điểm phục hồi, impact đã hết hay giảm, bước theo dõi | Root cause đầy đủ, báo cáo hậu kiểm |
| Deployment | Service, version, environment, kết quả, thời điểm | Build log, diff, pipeline |
| Job thất bại | Tên job, lần chạy, nguyên nhân ngắn, retry state, owner | Log chi tiết và input/output |
| Security event | Loại sự kiện, phạm vi, mức độ, hành động đã thực hiện | Evidence, audit trail, điều tra chuyên sâu |
| Báo cáo định kỳ | Khoảng thời gian, kết quả chính, thay đổi đáng chú ý | Dashboard và dữ liệu thô |

## 4. Viết impact và next action cụ thể

Impact cần mô tả hệ quả có ý nghĩa với người dùng hoặc nghiệp vụ. Câu “CPU cao” là một quan sát kỹ thuật; câu “API thanh toán phản hồi chậm, tỷ lệ timeout tăng” giải thích tác động.

So sánh:

| Mô tả yếu | Mô tả hữu ích hơn |
|---|---|
| Database error | Payment API không lấy được connection từ database |
| Latency high | p95 của API checkout tăng lên 4,2 giây trong 5 phút gần nhất |
| Queue full | Job xử lý thanh toán đang chờ, thời gian chờ lâu nhất là 8 phút |
| Deployment failed | Release `v2.8.1` thất bại ở bước health check; production vẫn chạy `v2.8.0` |
| Service down | Endpoint checkout không phản hồi tại production; yêu cầu thanh toán mới bị ảnh hưởng |

Chỉ đưa số liệu khi có nguồn đo và cửa sổ thời gian rõ ràng. Không biến ước lượng thành số chính xác hoặc tuyên bố toàn bộ người dùng bị ảnh hưởng nếu chỉ có một region gặp lỗi.

Next action phải là việc có thể thực hiện:

- “Kiểm tra connection pool của `payment-api`.”
- “Rollback release `v2.8.1` theo runbook.”
- “Xác minh replication lag trước khi chuyển traffic.”
- “On-call của Search xác nhận trạng thái index.”

Tránh các câu không có hành động như “Cần chú ý”, “Vui lòng xử lý” hoặc “Hãy kiểm tra ngay” nếu không nói rõ cần kiểm tra điều gì.

Nếu chưa có owner, ghi rõ `Owner: Chưa phân công` hoặc `Owner: Đang xác định`. Không tự gán người chịu trách nhiệm dựa trên tên service hoặc lịch sử không được xác minh.

## 5. Chỉ chọn một liên kết chính cho mỗi thông báo

Nhiều liên kết trong cùng một message khiến người nhận phải tự chọn nơi bắt đầu. Hãy chọn **một liên kết chính** đáp ứng hành động quan trọng nhất của người nhận.

Ví dụ, với incident đang mở, link chính có thể là trang incident chứa timeline, owner và liên kết tới dashboard. Nếu link đó đã cung cấp đường dẫn tới log và metrics, không cần liệt kê thêm ba URL tương tự trong message đầu tiên.

Một liên kết tốt nên:

- Có nhãn mô tả đích đến, ví dụ `Mở incident INC-2026-031`.
- Mở đúng đối tượng đã được nhắc trong message.
- Đưa người nhận tới trang có ngữ cảnh sẵn, không bắt họ tìm lại bằng ID.
- Có quyền truy cập phù hợp với nhóm nhận thông báo.
- Không chứa token, secret hoặc dữ liệu nhạy cảm trong URL.
- Duy trì ổn định trong suốt vòng đời của sự kiện.

Cú pháp link có nhãn của Slack mrkdwn:

~~~text
<https://status.example.com/incidents/INC-2026-031|Mở incident INC-2026-031>
~~~

Tránh nhãn chung chung như `Click here`, `Link` hoặc `Details`. Nhãn nên nói rõ người nhận sẽ mở gì.

### 5.1. Khi nào cần hơn một liên kết?

Có thể có nhiều link khi mỗi link phục vụ một hành động khác nhau và người nhận thực sự cần chúng ngay trong message. Ví dụ một thông báo deployment có thể cần link tới pipeline và link tới release dashboard nếu hai hệ thống không có trang tổng hợp.

Nếu cần nhiều link:

- Đặt link quan trọng nhất trước.
- Dùng nhãn rõ ràng cho từng link.
- Không lặp link tới cùng một dashboard ở nhiều vị trí.
- Chỉ đưa link liên quan tới sự kiện hiện tại.
- Cân nhắc gom các link phụ vào thread hoặc trang chi tiết.

Mặc định hãy bắt đầu bằng một link chính. Chỉ thêm link thứ hai khi nó hỗ trợ một hành động độc lập mà người nhận cần thực hiện ngay.

## 6. Chọn nội dung cho message gốc và thread reply

Không nên đăng mỗi cập nhật nhỏ thành một message mới trong channel. Với một incident có nhiều lần thay đổi, tạo message gốc tóm tắt sự cố rồi đưa cập nhật tiếp theo vào thread.

### 6.1. Message gốc

Message gốc nên chứa bức tranh ban đầu:

- Incident ID và severity.
- Service và environment.
- Impact hiện tại.
- Owner hoặc nhóm phụ trách.
- Next action.
- Link chính.

Ví dụ:

~~~text
:rotating_light: [HIGH] Incident INC-2026-031 — Payment API lỗi database
Service: payment-api | Environment: production
Impact: Yêu cầu thanh toán mới có thể thất bại.
Trạng thái: Đang điều tra
Owner: Payment on-call
Next: Kiểm tra kết nối tới db-prod-02.
Mở incident: <https://status.example.com/incidents/INC-2026-031|INC-2026-031>
~~~

### 6.2. Reply trong thread

Reply chỉ cần nêu điều mới so với trạng thái trước:

~~~text
10:48 ICT — Đã xác nhận lỗi kết nối tại db-prod-02.
Ảnh hưởng: payment-api vẫn có thể timeout.
Next: Database on-call kiểm tra connection limit.
~~~

Cập nhật tiếp:

~~~text
11:02 ICT — Đã chuyển traffic sang node dự phòng.
Ảnh hưởng: Tỷ lệ lỗi đã giảm; tiếp tục theo dõi checkout.
~~~

Khi phục hồi:

~~~text
:white_check_mark: 11:15 ICT — Payment API đã phục hồi.
Tỷ lệ lỗi trở về ngưỡng bình thường.
Next: Theo dõi thêm 15 phút và hoàn tất hậu kiểm.
~~~

Mọi reply trong cùng thread dùng `thread_ts` của message gốc. Nếu trạng thái phục hồi cần được nhìn thấy ở channel chính, có thể cân nhắc broadcast reply theo chính sách channel; không broadcast mọi cập nhật trung gian.

### 6.3. Khi cập nhật thay đổi mức độ

Nếu severity tăng từ `MEDIUM` lên `CRITICAL`, thông tin này cần được thể hiện rõ trong reply và có thể cần broadcast theo quy trình. Không chỉ sửa một trường trong dashboard mà không thông báo thay đổi cho người nhận đang theo dõi thread.

## 7. Thiết kế Block Kit để quét nhanh

Block Kit giúp nhóm thông tin thành các vùng có cấu trúc. Không cần dùng nhiều block chỉ để trang trí; mỗi block nên phục vụ một câu hỏi của người nhận.

Một cấu trúc thường hữu ích:

- **Header**: sự kiện và mức độ.
- **Section**: service, environment và impact.
- **Fields**: trạng thái, owner, thời điểm.
- **Section**: next action.
- **Context**: incident ID hoặc nguồn phát sinh.
- **Link hoặc button**: hành động chính.

Ví dụ payload:

~~~json
{
  "text": "[HIGH] Payment API lỗi database tại production. Yêu cầu thanh toán mới có thể thất bại. Payment on-call đang kiểm tra db-prod-02. Mở incident INC-2026-031.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "HIGH — Payment API lỗi database",
        "emoji": true
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* `payment-api`\n*Environment:* `production`\n*Impact:* Yêu cầu thanh toán mới có thể thất bại."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Trạng thái*\nĐang điều tra"
        },
        {
          "type": "mrkdwn",
          "text": "*Owner*\nPayment on-call"
        },
        {
          "type": "mrkdwn",
          "text": "*Phát hiện lúc*\n10:42 ICT"
        },
        {
          "type": "mrkdwn",
          "text": "*Next action*\nKiểm tra db-prod-02"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "<https://status.example.com/incidents/INC-2026-031|Mở incident INC-2026-031>"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Source: incident-service | Reference: INC-2026-031"
        }
      ]
    }
  ]
}
~~~

Trong ví dụ:

- Header cho biết ngay mức độ và sự kiện.
- Section đầu mô tả service và impact.
- Fields cho phép quét trạng thái, owner và hành động.
- Một link chính dẫn tới incident.
- Context cung cấp nguồn và mã tham chiếu.

### 7.1. Fallback text và khả năng tiếp cận

Khi message có Block Kit, trường `text` cấp cao nhất nên tóm tắt đầy đủ nội dung quan trọng. Screen reader thường dựa vào text cấp cao nhất thay vì đọc từng block theo cách người dùng nhìn thấy trên màn hình.

Fallback text không nên chỉ là “Có cảnh báo mới”. Nó cần chứa sự kiện, service, impact và hành động chính. Ví dụ trong payload trên, text cấp cao nhất đã tóm tắt các thông tin đó và nhắc tới incident link.

Nếu message được thiết kế để screen reader tự đọc các block, hãy kiểm tra hướng dẫn accessibility của Slack và cách các client hiển thị message. Không giả định việc bố trí đẹp bằng mắt đồng nghĩa với khả năng tiếp cận tốt.

### 7.2. Dùng plain_text và mrkdwn có chủ đích

- Dùng `plain_text` cho tiêu đề, nhãn hoặc nội dung cần hiển thị nguyên văn.
- Dùng `mrkdwn` cho nhấn mạnh, inline code và link có nhãn.
- Escape dữ liệu động trước khi đưa vào mrkdwn.
- Không đưa mention hàng loạt vào nội dung lấy từ người dùng.
- Không dùng emoji làm tín hiệu duy nhất cho severity hoặc trạng thái.

Không biến mọi trường thành in đậm. Nếu toàn bộ message đều nhấn mạnh, người đọc sẽ khó nhận ra điểm quan trọng.

## 8. Viết nội dung theo loại sự kiện

### 8.1. Incident mới

~~~text
:warning: [HIGH] Checkout lỗi khi tạo payment
Service: checkout-api | Environment: production
Impact: Một phần yêu cầu thanh toán mới thất bại.
Trạng thái: Đang điều tra
Owner: Checkout on-call
Next: Kiểm tra lỗi gọi payment-provider trong 5 phút gần nhất.
Mở incident: <https://status.example.com/incidents/INC-2026-044|INC-2026-044>
~~~

Message này đủ để người nhận biết service, impact, trạng thái và bước tiếp theo.

### 8.2. Deployment thành công

~~~text
:white_check_mark: [INFO] Deployment hoàn tất
Service: catalog-api | Environment: production
Version: v3.4.2
Kết quả: Health check đạt; traffic đã chuyển sang bản mới.
Owner: Release automation
Pipeline: <https://ci.example.com/runs/8472|Mở pipeline #8472>
~~~

Không cần đưa toàn bộ build log vào channel. Nếu deployment có cảnh báo cần theo dõi, nêu rõ metric và khoảng thời gian giám sát.

### 8.3. Job thất bại

~~~text
:warning: [MEDIUM] Job invoice-reconciliation thất bại
Environment: production | Run: 8472
Impact: Đối soát hóa đơn của kỳ hiện tại đang chậm.
Retry: Đã thử 3 lần; lần tiếp theo lúc 11:30 ICT.
Owner: Finance operations
Run details: <https://jobs.example.com/runs/8472|Mở lần chạy 8472>
~~~

Thông tin về retry giúp người nhận biết hệ thống đang tự phục hồi hay cần can thiệp thủ công.

### 8.4. Incident đã phục hồi

~~~text
:white_check_mark: [RESOLVED] Incident INC-2026-031
Service: payment-api | Environment: production
Phục hồi lúc: 11:15 ICT
Impact: Tỷ lệ lỗi thanh toán đã trở về ngưỡng bình thường.
Next: Theo dõi thêm 15 phút; sau đó hoàn tất hậu kiểm.
Incident: <https://status.example.com/incidents/INC-2026-031|Mở timeline>
~~~

Không chỉ gửi “Resolved”. Người nhận cần biết đối tượng nào đã phục hồi, thời điểm nào và có cần theo dõi tiếp không.

## 9. Giữ nội dung ngắn nhưng không làm mất ngữ cảnh

Ngắn gọn là loại bỏ chi tiết không phục vụ quyết định đầu tiên, không phải bỏ mất chủ thể hoặc impact.

Một cách biên tập:

1. Viết một câu mô tả sự kiện.
2. Thêm service và environment nếu chưa rõ từ câu đầu.
3. Viết impact bằng một câu cụ thể.
4. Ghi trạng thái, owner và next action.
5. Chọn một link chính.
6. Đưa log và dữ liệu sâu vào dashboard hoặc thread.

Ví dụ bản dài:

~~~text
The payment-api service in the production environment started returning
database connection timeout errors after the latest deployment. We have
observed multiple failed requests and the database team is currently
investigating. More details are available in the monitoring dashboard,
deployment pipeline, log search and database metrics pages.
~~~

Bản cô đọng:

~~~text
:warning: [HIGH] payment-api timeout khi kết nối database
Environment: production
Impact: Yêu cầu thanh toán mới có thể thất bại.
Trạng thái: Database on-call đang điều tra.
Next: Kiểm tra connection limit sau deployment mới nhất.
Mở incident: <https://status.example.com/incidents/INC-2026-031|INC-2026-031>
~~~

Bản ngắn vẫn giữ được nguyên nhân, môi trường, impact, owner/action và nơi xem chi tiết.

### 9.1. Tránh từ viết tắt không phổ biến

Người nhận có thể thuộc nhiều nhóm khác nhau. Chỉ dùng viết tắt mà nhóm đã thống nhất. Nếu thuật ngữ chỉ quen thuộc với một team, hãy viết đầy đủ ở lần đầu hoặc thay bằng mô tả dễ hiểu.

Ví dụ:

- `p95 latency` có thể giữ nếu người nhận vận hành quen metric này; nếu không, thêm “thời gian phản hồi của 95% request”.
- `DB pool exhausted` có thể đổi thành “ứng dụng đã dùng hết connection tới database”.
- `DLQ` có thể viết “dead-letter queue” hoặc “hàng chờ lỗi cần xử lý”.

## 10. Chọn thời gian, số liệu và mã tham chiếu

Thông báo có thể được đọc sau khi sự kiện xảy ra. Thời gian nên có múi giờ khi người nhận ở nhiều khu vực hoặc dashboard dùng UTC.

Ví dụ:

- `10:42 ICT (03:42 UTC)`
- `Phát hiện lúc 10:42 ICT`
- `Ảnh hưởng trong 5 phút gần nhất`

Không chỉ ghi “vừa xảy ra” nếu message có thể được xem nhiều giờ sau đó.

Số liệu cần có đơn vị và khoảng thời gian:

- Tốt: `p95 latency: 4,2 giây trong 5 phút gần nhất`.
- Thiếu ngữ cảnh: `Latency: 4200`.
- Tốt: `Tỷ lệ lỗi: 8,1% trong 10 phút`.
- Thiếu ngữ cảnh: `Errors increased`.

Mã tham chiếu như incident ID, deployment ID hoặc job run ID nên ổn định và có thể tìm kiếm. Dùng cùng mã trong message gốc, thread reply và dashboard để người nhận dễ liên kết các cập nhật.

Không đưa dữ liệu nhạy cảm vào mã hoặc URL. Không hiển thị email, access token, session ID, thông tin thanh toán hay nội dung request cá nhân chỉ để tăng ngữ cảnh.

## 11. Thiết kế thông báo chống trùng và giảm nhiễu

Nội dung tốt vẫn có thể gây nhiễu nếu cùng một sự kiện được gửi lặp lại liên tục.

Có thể áp dụng:

- **Deduplication**: một incident và một trạng thái chỉ tạo một thông báo mở đầu trong khoảng thời gian xác định.
- **Aggregation**: gom nhiều lần lỗi giống nhau thành một thông báo tổng hợp.
- **Throttling**: giới hạn số lần cập nhật cho cùng một sự kiện.
- **Threading**: dùng reply cho cập nhật của incident hiện có.
- **State transition**: chỉ gửi khi trạng thái hoặc mức độ thay đổi đáng kể.
- **Recovery message**: luôn có thông báo phục hồi nếu trước đó đã gửi cảnh báo mở sự cố.

Ví dụ, thay vì gửi một message mỗi phút khi tỷ lệ lỗi vẫn ở cùng mức, có thể giữ message gốc và chỉ reply khi impact, owner hoặc next action thay đổi.

Không gộp cảnh báo của các service hoặc incident độc lập chỉ vì chúng cùng xuất hiện trong một khoảng thời gian. Gộp sai có thể làm người nhận bỏ sót một sự cố quan trọng.

## 12. Nội dung động và bảo vệ dữ liệu

Một phần message có thể lấy từ log, tên service, exception hoặc dữ liệu người dùng. Cần kiểm soát nội dung trước khi gửi.

- Escape ký tự đặc biệt khi đưa dữ liệu động vào Slack mrkdwn.
- Giới hạn độ dài exception summary và loại bỏ stack trace khỏi message channel.
- Không đưa token, webhook URL, password, header xác thực hoặc secret vào message.
- Không gửi dữ liệu cá nhân hoặc dữ liệu khách hàng nếu người nhận không cần để xử lý.
- Dùng link tới hệ thống có authentication và authorization phù hợp.
- Không tạo URL từ dữ liệu đầu vào không tin cậy rồi gửi như link đã xác minh.

Ví dụ, thay vì gửi nguyên exception:

~~~text
java.sql.SQLException: connection failed
jdbc:postgresql://db-prod-02.internal:5432/payments
user=payment_service
password=...
...
~~~

Hãy gửi phần tóm tắt đã làm sạch:

~~~text
Nguyên nhân quan sát: Không lấy được database connection.
Thành phần: payment-api → db-prod-02.
Chi tiết kỹ thuật: <https://logs.example.com/query/abc123|Mở log đã phân quyền>
~~~

Đảm bảo link chỉ hiển thị cho người có quyền xem. Slack channel có thể có thành viên rộng hơn hệ thống log; không nên giả định quyền truy cập hai nơi giống nhau.

## 13. Tổ chức formatter trong Java/Spring

Tách nội dung khỏi logic gửi để có thể kiểm thử và tái sử dụng. Một formatter nhận dữ liệu sự kiện đã chuẩn hóa rồi trả về message text hoặc Block Kit payload.

Ví dụ model:

~~~java
public record SlackNotificationContent(
    String title,
    String severity,
    String service,
    String environment,
    String impact,
    String status,
    String owner,
    String nextAction,
    String primaryUrl,
    String primaryLinkLabel,
    String referenceId
) {}
~~~

Formatter có thể kiểm tra trường bắt buộc và tạo fallback text:

~~~java
public String toFallbackText(SlackNotificationContent content) {
    return "[%s] %s | %s | %s | Status: %s | Next: %s"
        .formatted(
            content.severity(),
            content.title(),
            content.service(),
            content.environment(),
            content.status(),
            content.nextAction()
        );
}
~~~

Ví dụ trên chỉ là text dự phòng. Khi dựng Block Kit, cần escape các trường động trước khi đưa vào mrkdwn và tạo link từ URL đã được kiểm tra. Không nối trực tiếp dữ liệu không tin cậy vào cú pháp link Slack.

Có thể tách formatter theo loại sự kiện:

~~~java
public interface SlackNotificationFormatter<T> {
    SlackMessagePayload format(T event);
}
~~~

Các formatter riêng như `IncidentOpenedFormatter`, `IncidentUpdatedFormatter`, `IncidentResolvedFormatter` và `DeploymentCompletedFormatter` giúp nội dung phù hợp với ngữ cảnh. `SlackMessagePayload` là kiểu dữ liệu do ứng dụng định nghĩa, chứa fallback text và blocks.

Đặt quy tắc nội dung ở formatter, còn sender chỉ chịu trách nhiệm gửi payload qua Web API hoặc Incoming Webhooks. Nhờ đó, cùng một nội dung có thể được kiểm thử độc lập với HTTP transport.

## 14. Kiểm thử khả năng hiểu nhanh của thông báo

Không chỉ kiểm tra JSON hợp lệ hoặc API trả `ok: true`. Cần kiểm tra message có giúp người nhận hiểu và hành động được hay không.

Một bộ tiêu chí:

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| Sự kiện | Có hiểu điều gì đã xảy ra chỉ từ dòng đầu không? |
| Đối tượng | Có biết service/environment nào bị ảnh hưởng không? |
| Impact | Có hiểu hệ quả với người dùng hoặc nghiệp vụ không? |
| Severity | Nhãn mức độ có nhất quán với quy trình không? |
| Owner | Có biết ai hoặc nhóm nào đang chịu trách nhiệm không? |
| Next action | Có biết bước tiếp theo là gì không? |
| Link | Có một đích chính rõ ràng và đúng đối tượng không? |
| Ngắn gọn | Có chi tiết nào không giúp người nhận quyết định không? |
| Accessibility | Fallback text có chứa thông tin thiết yếu không? |
| Security | Có secret hoặc dữ liệu nhạy cảm nào bị lộ không? |

### 14.1. Bài kiểm tra không mở link

Đưa message cho một người không tham gia tạo nội dung và yêu cầu họ trả lời:

1. Sự kiện gì đã xảy ra?
2. Service hoặc môi trường nào bị ảnh hưởng?
3. Mức độ và impact là gì?
4. Ai đang xử lý?
5. Bước tiếp theo là gì?

Nếu người đọc phải mở link để trả lời các câu hỏi cơ bản này, message chưa đủ thông tin.

### 14.2. Kiểm thử trên Slack client

Gửi payload vào channel thử nghiệm và kiểm tra:

- Header, section, fields và context có hiển thị đúng không.
- Link có nhãn mô tả đúng đích không.
- Fallback text có thể hiểu độc lập không.
- Message có dễ quét trên desktop và mobile không.
- Thread reply có giữ đúng ngữ cảnh không.
- Mention có chỉ gửi tới đúng người cần thiết không.
- Nội dung động có bị biến thành link hoặc mention ngoài ý muốn không.

### 14.3. Regression test cho formatter

Giữ các mẫu input và output mong đợi cho từng loại sự kiện. Khi thay đổi formatter, kiểm tra lại:

- Incident mới.
- Incident tăng severity.
- Incident cập nhật owner.
- Incident phục hồi.
- Deployment thành công và thất bại.
- Job thất bại có retry.
- Dữ liệu thiếu owner hoặc thiếu impact.
- Nội dung có ký tự đặc biệt và dữ liệu dài.
- URL không hợp lệ hoặc không được phép.

Không dùng dữ liệu production có thông tin nhạy cảm làm fixture kiểm thử.

## 15. Các lỗi thiết kế nội dung thường gặp

| Cách làm | Vấn đề | Cách sửa |
|---|---|---|
| Chỉ ghi “Alert triggered” | Thiếu sự kiện và đối tượng | Nêu service, môi trường và điều kiện xảy ra |
| Chỉ ghi tên metric | Người nhận không hiểu impact | Thêm hệ quả với nghiệp vụ |
| Có nhiều URL ngang hàng | Người nhận không biết mở link nào trước | Chọn một link chính |
| Chỉ dùng emoji màu sắc | Không rõ severity với một số client | Ghi nhãn bằng chữ |
| Gửi stack trace vào channel | Message dài, có thể lộ dữ liệu | Gửi summary và link log có phân quyền |
| Mỗi lần cập nhật tạo message mới | Channel bị nhiễu | Dùng thread reply |
| Không ghi owner hoặc next action | Không rõ ai cần làm gì | Nêu nhóm phụ trách và bước tiếp theo |
| Chỉ ghi “Resolved” | Không rõ service nào đã phục hồi | Nêu incident, service, thời điểm và trạng thái |
| Fallback text quá chung | Screen reader thiếu ngữ cảnh | Tóm tắt sự kiện và impact ở cấp message |
| Dùng mention hàng loạt | Nhiều người bị làm phiền | Mention owner/nhóm cụ thể khi cần |

## 16. Checklist trước khi phát hành formatter

- [ ] Dòng đầu cho biết sự kiện và severity.
- [ ] Có service/đối tượng và environment khi cần.
- [ ] Impact được mô tả bằng hệ quả cụ thể.
- [ ] Có trạng thái hiện tại.
- [ ] Owner và next action rõ ràng hoặc ghi rõ chưa xác định.
- [ ] Thời gian có múi giờ khi người nhận cần đối chiếu.
- [ ] Số liệu có đơn vị và khoảng thời gian.
- [ ] Có mã tham chiếu ổn định.
- [ ] Chỉ có một link chính nếu không có lý do cần thêm.
- [ ] Link có nhãn mô tả và mở đúng đối tượng.
- [ ] Fallback text phản ánh các thông tin thiết yếu.
- [ ] Dữ liệu động được escape và làm sạch.
- [ ] Không có secret hoặc dữ liệu cá nhân không cần thiết.
- [ ] Cập nhật của cùng incident được gom trong thread.
- [ ] Có kiểm thử đọc hiểu mà không mở link.
- [ ] Payload hiển thị tốt trên desktop và mobile.

## 17. Nguyên tắc áp dụng

Một thông báo Slack nên là bản tóm tắt vận hành tự đủ thông tin: nêu sự kiện, đối tượng, impact, trạng thái và next action theo thứ tự người đọc cần biết. Chọn một liên kết chính để đi sâu; đưa log, metric và lịch sử dài vào hệ thống chi tiết hoặc thread.

Dùng Block Kit để làm rõ thứ bậc nội dung, nhưng giữ fallback text có ý nghĩa cho thông báo và khả năng tiếp cận. Viết formatter riêng theo loại sự kiện, kiểm soát dữ liệu động, tránh mention hàng loạt và gộp cập nhật liên quan vào thread.

Trước khi phát hành, hãy thử cho người khác đọc message mà không mở link. Nếu họ vẫn xác định được điều gì xảy ra, ảnh hưởng tới đâu, ai đang xử lý và bước tiếp theo là gì, nội dung đã cung cấp đủ ngữ cảnh cho quyết định ban đầu.

## 18. Tài liệu tham khảo chính thức

- [Formatting message text](https://docs.slack.dev/messaging/formatting-message-text/)
- [Block Kit overview](https://docs.slack.dev/block-kit/)
- [Text object](https://docs.slack.dev/reference/block-kit/composition-objects/text-object/)
- [Section block](https://docs.slack.dev/reference/block-kit/blocks/section-block/)
- [Header block](https://docs.slack.dev/reference/block-kit/blocks/header-block/)
- [Accessibility in Slack messages](https://docs.slack.dev/messaging/formatting-message-text/#accessibility)
