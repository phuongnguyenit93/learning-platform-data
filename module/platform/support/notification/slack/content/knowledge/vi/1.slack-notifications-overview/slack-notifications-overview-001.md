# Slack là gì và vai trò của kênh thông báo trong hệ thống

## 1. Slack trong môi trường phát triển phần mềm

**Slack** là nền tảng cộng tác và trao đổi thông tin theo thời gian thực. Một tổ chức thường tạo một **workspace** (không gian làm việc) để tập hợp thành viên, ứng dụng tích hợp và các cuộc trao đổi. Bên trong workspace, thông tin được tổ chức thành các **channel** (kênh), tin nhắn trực tiếp và các chuỗi thảo luận.

Trong một hệ thống Java/Spring, Slack thường đóng vai trò là nơi đưa thông tin vận hành đến đúng nhóm người cần xử lý. Ứng dụng có thể gửi thông báo khi một tác vụ nền thất bại, một dịch vụ suy giảm, một bản triển khai hoàn tất hoặc một quy trình nghiệp vụ cần con người can thiệp. Nhờ đó, nhóm phát triển và vận hành theo dõi tình trạng hệ thống ngay trong không gian làm việc chung.

Slack là đích nhận và trao đổi thông báo. Nghiệp vụ chính, dữ liệu chuẩn và trạng thái giao dịch vẫn thuộc về ứng dụng hoặc hệ thống lưu trữ của ứng dụng. Việc gửi một tin nhắn Slack thành công không có nghĩa là giao dịch nghiệp vụ đã thành công; tương tự, Slack tạm thời không truy cập được cũng không nên làm mất dữ liệu nghiệp vụ.

## 2. Các thành phần cơ bản của Slack

| Thành phần | Ý nghĩa | Cách dùng trong thông báo hệ thống |
|---|---|---|
| Workspace | Không gian làm việc của một tổ chức hoặc nhóm | Nơi quản lý thành viên, channel và ứng dụng Slack được cài đặt |
| Channel | Kênh trao đổi có tên, tập hợp những người cùng quan tâm một chủ đề | Phân phối cảnh báo theo dịch vụ, đội phụ trách, môi trường hoặc loại sự kiện |
| Tin nhắn trực tiếp (DM) | Cuộc trao đổi giữa một người với một người hoặc một nhóm nhỏ | Gửi thông tin cần xử lý riêng; không nên dùng làm nơi duy nhất lưu cảnh báo quan trọng của cả đội |
| Thread | Chuỗi trả lời gắn với một tin nhắn gốc | Gom các lần cập nhật, diễn biến và kết quả xử lý của cùng một sự cố |
| Slack app / bot | Ứng dụng được cài vào workspace và có quyền thực hiện một số thao tác | Cung cấp danh tính và quyền để hệ thống gửi hoặc tương tác với tin nhắn |

Channel có thể là **public** (thành viên đủ quyền trong workspace có thể tìm và tham gia) hoặc **private** (chỉ thành viên được mời mới truy cập). Việc chọn loại channel cần dựa trên phạm vi người nhận và chính sách bảo mật của tổ chức. Không đưa dữ liệu nhạy cảm vào channel rộng chỉ vì channel đó thuận tiện.

Một tin nhắn trong channel có thể mở đầu một thread. Khi một sự cố có nhiều cập nhật, thread giúp giữ channel dễ đọc: tin nhắn gốc mô tả vấn đề, các câu trả lời ghi nhận trạng thái điều tra, biện pháp khắc phục và kết quả cuối cùng. Với các API hỗ trợ thread, ứng dụng có thể lưu định danh tin nhắn gốc để gửi các cập nhật tiếp theo vào đúng chuỗi.

## 3. Vì sao hệ thống cần kênh thông báo

Kênh thông báo tạo một điểm tập trung để nhóm nhận biết sự kiện và phối hợp xử lý. Một thiết kế tốt cần đáp ứng các mục tiêu sau:

- **Đúng người nhận:** cảnh báo được gửi đến channel của đội chịu trách nhiệm, thay vì phát tán mọi sự kiện đến toàn công ty.
- **Đúng mức độ:** lỗi cần can thiệp ngay phải nổi bật; sự kiện thông tin hoặc báo cáo định kỳ không nên có mức khẩn cấp tương đương.
- **Đủ ngữ cảnh:** người đọc biết dịch vụ nào gặp vấn đề, môi trường nào bị ảnh hưởng, thời điểm xảy ra và nơi xem chi tiết.
- **Có thể theo dõi:** các cập nhật liên quan nằm trong cùng thread hoặc có mã tương quan để người xử lý nối các sự kiện với nhau.
- **Không làm gián đoạn nghiệp vụ:** lỗi gửi thông báo được ghi nhận và xử lý riêng, không làm hỏng luồng nghiệp vụ vốn đã hoàn tất.

Có thể phân loại thông báo thành ba nhóm. **Cảnh báo (alert)** báo một tình trạng cần chú ý hoặc hành động; **sự kiện (event)** ghi nhận điều vừa xảy ra, chẳng hạn triển khai thành công; **bản tổng hợp (digest)** gom nhiều số liệu hoặc sự kiện trong một khoảng thời gian. Phân loại trước khi gửi giúp chọn channel, định dạng và tần suất phù hợp.

## 4. Slack nằm ở đâu trong kiến trúc Java/Spring

Ứng dụng không nên để từng lớp nghiệp vụ tự tạo URL, tự quản lý token hoặc tự định dạng payload Slack. Thay vào đó, một thành phần thông báo nhận yêu cầu có cấu trúc, áp dụng chính sách định tuyến rồi chuyển yêu cầu đến adapter Slack.

```mermaid
flowchart TD
    A[Su kien tu ung dung Java/Spring] --> B[Notification service]
    B --> C[Chinh sach dinh tuyen]
    C --> D[Slack adapter]
    D --> E[Incoming Webhook hoac Slack Web API]
    E --> F[Workspace va channel]
    D --> G[Log, metric va ket qua gui]
```

Luồng điển hình gồm các bước:

1. Một thành phần nghiệp vụ hoặc tác vụ nền phát hiện sự kiện cần thông báo.
2. Notification service chuẩn hóa nội dung thành dữ liệu có cấu trúc, ví dụ loại sự kiện, dịch vụ, môi trường, mức độ và mã tương quan.
3. Chính sách định tuyến chọn channel đích dựa trên loại sự kiện, mức độ nghiêm trọng hoặc đội phụ trách.
4. Slack adapter chuyển nội dung thành yêu cầu phù hợp với phương thức tích hợp đã chọn.
5. Ứng dụng ghi nhận kết quả gửi, thời gian xử lý và lỗi để vận hành có thể theo dõi.

Trong hệ thống lớn, bước gửi thường được thực hiện bất đồng bộ qua hàng đợi hoặc cơ chế xử lý nền. Cách này giảm ảnh hưởng của độ trễ mạng Slack lên request nghiệp vụ và cho phép retry có kiểm soát. Với hệ thống nhỏ, có thể bắt đầu bằng một service riêng; dù triển khai theo cách nào, giao diện gửi thông báo vẫn nên tách khỏi logic nghiệp vụ.

## 5. Các cách ứng dụng Java/Spring gửi thông báo đến Slack

Slack cung cấp một số cách tích hợp. Trong phạm vi module này, cần phân biệt Incoming Webhooks, Slack Web API và Slack SDK:

| Cách tích hợp | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Incoming Webhooks | Ứng dụng gửi HTTP request đến webhook URL đã cấu hình cho một channel | Cần gửi thông báo đơn giản đến một đích đã xác định, với cấu hình tương đối gọn |
| Slack Web API | Ứng dụng gọi API của Slack, xác thực bằng token và truyền các tham số như channel hoặc thông tin thread | Cần chọn channel linh hoạt, gửi vào thread hoặc sử dụng thêm các thao tác được API hỗ trợ |
| Slack SDK | Thư viện client giúp ứng dụng gọi Slack API bằng các kiểu dữ liệu và phương thức có sẵn | Muốn tích hợp Web API thuận tiện hơn trong mã Java; SDK là cách dùng API, không phải một đích gửi độc lập |

**Block Kit** là hệ thống thành phần giao diện của Slack để xây dựng tin nhắn có cấu trúc, chẳng hạn section, context, button và các khối hiển thị. Block Kit là cách trình bày nội dung; nó có thể được dùng trong payload của phương thức gửi được hỗ trợ, chứ không thay thế webhook hoặc Web API.

Ví dụ, một thông báo triển khai có thể chứa tên dịch vụ, môi trường, phiên bản và liên kết đến bản triển khai. Một cảnh báo lỗi thanh toán có thể hiển thị mức độ, mã tương quan và liên kết đến dashboard. Với thông tin ngắn, dễ đọc, văn bản thường đã đủ; Block Kit hữu ích khi người đọc cần cấu trúc hoặc thao tác rõ ràng.

## 6. Chọn channel và định tuyến thông báo

Channel nên được đặt tên và phân công trách nhiệm đủ rõ để người gửi lẫn người nhận hiểu mục đích của nó. Một tổ chức có thể tổ chức channel theo dịch vụ (`#payments-ops`), theo hoạt động (`#deployments`) hoặc theo mức độ và môi trường (`#alerts-prod`). Tên cụ thể phụ thuộc quy ước của workspace; ví dụ trong bài chỉ minh họa cách phân nhóm.

Một chính sách định tuyến đơn giản có thể được mô tả như sau:

| Điều kiện | Đích nhận ví dụ | Mục đích |
|---|---|---|
| Lỗi nghiêm trọng trên production | `#alerts-prod` | Thu hút sự chú ý của nhóm trực vận hành |
| Lỗi nghiệp vụ thanh toán | `#payments-ops` | Đưa thông tin đến đội sở hữu luồng thanh toán |
| Triển khai hoàn tất | `#deployments` | Giúp các nhóm theo dõi thay đổi phiên bản |
| Cập nhật của một sự cố đã thông báo | Thread của thông báo sự cố gốc | Giữ các diễn biến trong cùng ngữ cảnh |

Không nên nhúng channel ID hoặc webhook URL rải rác trong mã nghiệp vụ. Hãy quản lý cấu hình định tuyến tập trung theo môi trường, đồng thời kiểm tra rằng channel đích tồn tại và ứng dụng có quyền gửi vào đó. Nếu thay đổi người sở hữu dịch vụ hoặc cấu trúc channel, nhóm có thể cập nhật cấu hình mà không phải sửa nhiều nơi trong mã nguồn.

Định tuyến cũng cần kiểm soát nhiễu. Ví dụ, một lỗi được lặp lại hàng nghìn lần có thể tạo ra hàng nghìn tin nhắn giống nhau. Hệ thống nên nhóm các sự kiện tương tự, giới hạn tần suất hoặc gửi một bản tổng hợp khi phù hợp. Chỉ tăng mức độ cảnh báo khi có tiêu chí rõ ràng, chẳng hạn tỷ lệ lỗi vượt ngưỡng trong một khoảng thời gian.

## 7. Nội dung của một thông báo hữu ích

Một thông báo vận hành nên trả lời nhanh các câu hỏi: chuyện gì xảy ra, ảnh hưởng ở đâu, ai cần xử lý và xem chi tiết ở đâu. Một cấu trúc cơ bản có thể gồm:

- **Tiêu đề:** mô tả sự kiện bằng câu ngắn, có thể kèm mức độ.
- **Dịch vụ và môi trường:** ví dụ `billing-api` trên `production`.
- **Thời điểm:** thời gian xảy ra hoặc thời gian hệ thống phát hiện sự kiện, kèm múi giờ khi cần.
- **Ngữ cảnh:** thông điệp lỗi đã được làm sạch, số lần xảy ra hoặc phạm vi ảnh hưởng.
- **Mã tương quan:** request ID, trace ID hoặc incident ID không chứa bí mật, giúp tìm log liên quan.
- **Liên kết hành động:** dashboard, log search, trang runbook hoặc bản triển khai tương ứng.

Ví dụ nội dung:

```text
[SEV-1] billing-api gặp lỗi xử lý thanh toán
Môi trường: production
Phát hiện: 2026-12-13 10:15 UTC
Tình trạng: tỷ lệ lỗi vượt ngưỡng trong 5 phút gần nhất
Correlation ID: inc-7f21
Theo dõi: https://monitoring.example.com/incidents/inc-7f21
```

Đây là dữ liệu minh họa. Trong hệ thống thực tế, liên kết phải trỏ đến tài nguyên nội bộ phù hợp. Không đưa access token, mật khẩu, session cookie, dữ liệu cá nhân hoặc toàn bộ nội dung request có thể chứa thông tin nhạy cảm vào Slack. Chỉ gửi phần thông tin cần thiết để nhận biết và bắt đầu xử lý.

## 8. Độ tin cậy, bảo mật và khả năng vận hành

Slack là dịch vụ bên ngoài ứng dụng nên việc gửi có thể thất bại do mạng, quyền truy cập, cấu hình sai hoặc giới hạn tốc độ. Thành phần thông báo cần xử lý các tình huống đó như một phần của thiết kế:

- **Bảo vệ thông tin xác thực:** lưu webhook URL và token trong secret manager hoặc cấu hình bảo mật của môi trường chạy; không commit vào Git, không ghi chúng vào log. Cấp quyền tối thiểu cần thiết và có quy trình thu hồi, xoay vòng khi lộ lọt.
- **Phân loại lỗi:** lỗi xác thực hoặc cấu hình thường cần sửa cấu hình; lỗi tạm thời như timeout hoặc một số lỗi máy chủ có thể được retry; phản hồi giới hạn tốc độ cần tuân thủ thời gian chờ Slack yêu cầu.
- **Retry có giới hạn:** dùng backoff tăng dần, thêm jitter và giới hạn số lần thử. Không retry vô hạn hoặc retry liên tục khiến tình trạng quá tải nặng hơn.
- **Hạn chế gửi trùng:** xác định khóa sự kiện hoặc mã incident để gộp thông báo lặp, đặc biệt khi xử lý lại message từ hàng đợi.
- **Quan sát được:** ghi log kết quả gửi mà không chứa secret, đồng thời theo dõi số lần gửi thành công, thất bại, retry và độ trễ.
- **Tách biệt với nghiệp vụ:** nếu Slack không sẵn sàng, lưu hoặc đưa yêu cầu thông báo vào cơ chế xử lý lại phù hợp; không tự động rollback một giao dịch nghiệp vụ đã thành công chỉ vì gửi Slack thất bại.

Khi gửi bằng Web API, ứng dụng phải có token và quyền phù hợp với thao tác cần thực hiện. Với Incoming Webhooks, URL webhook cũng là thông tin bí mật vì người có URL có thể sử dụng nó để gửi nội dung đến đích đã cấu hình. Không công khai URL này trong mã nguồn, tài liệu chia sẻ rộng hoặc thông báo lỗi.

## 9. Ví dụ xuyên suốt: thông báo lỗi thanh toán

Giả sử `billing-api` phát hiện tỷ lệ giao dịch thanh toán thất bại vượt ngưỡng trên production. Hệ thống có thể xử lý như sau:

1. Bộ theo dõi hoặc logic nghiệp vụ phát ra sự kiện `PaymentFailureRateExceeded` cùng thời điểm, môi trường và mã incident.
2. Notification service xác định đây là cảnh báo vận hành và chọn channel của đội thanh toán.
3. Slack adapter tạo tin nhắn ngắn, nêu mức độ, dịch vụ, phạm vi ảnh hưởng và liên kết dashboard.
4. Nếu cảnh báo đã có tin nhắn gốc, cập nhật tiếp theo được gửi vào thread tương ứng để tránh tạo nhiều cuộc trao đổi rời rạc.
5. Kết quả gửi được ghi nhận. Nếu Slack trả về lỗi tạm thời hoặc giới hạn tốc độ, cơ chế retry xử lý theo chính sách; nếu token sai, hệ thống báo lỗi cấu hình cho người vận hành.

Trong tình huống này, channel giúp đúng đội nhận được cảnh báo; thread giữ lịch sử xử lý; nội dung có cấu trúc giúp người trực nhanh chóng tìm dashboard; cơ chế gửi độc lập bảo vệ luồng thanh toán khỏi sự cố của dịch vụ thông báo.

## 10. Những cách dùng dễ gây nhiễu

- Gửi mọi log ở mức `INFO` vào channel cảnh báo khiến sự kiện quan trọng bị chìm.
- Dùng một channel chung cho mọi dịch vụ khiến khó xác định đội chịu trách nhiệm.
- Gửi tin nhắn mới cho từng lần cập nhật của cùng sự cố làm cuộc trao đổi bị phân mảnh; hãy cân nhắc thread.
- Đưa stack trace dài, payload thô hoặc dữ liệu nhạy cảm vào tin nhắn làm lộ thông tin và khó đọc.
- Coi phản hồi gửi thành công từ Slack là bằng chứng nghiệp vụ đã hoàn tất là sai ranh giới trách nhiệm giữa hai hệ thống.
- Retry không giới hạn hoặc không kiểm soát thông báo trùng có thể làm channel ngập tin nhắn khi hệ thống đang gặp sự cố.

Khi thiết kế tích hợp, hãy xác định rõ sự kiện nào cần gửi, ai chịu trách nhiệm nhận, channel nào phù hợp, nội dung tối thiểu cần có và cách xử lý khi Slack không phản hồi. Các bài tiếp theo của module sẽ đi sâu vào cách cấu hình Incoming Webhooks, gọi Web API bằng Java/Spring và Slack SDK, xây dựng Block Kit, định tuyến đến channel hoặc thread, bảo vệ thông tin xác thực, xử lý rate limit, retry và kiểm thử.
