# Ảnh không tải do quyền truy cập, URL hết hạn hoặc Slack không truy cập được

## 1. Nhận diện đúng kiểu ảnh đang được gửi

Một message Slack có thể hiển thị ảnh theo nhiều cách: Block Kit `image` block dùng `image_url`, một image element trong block khác, preview/unfurl của một đường dẫn, hoặc file ảnh đã upload vào Slack. Những cách này có cơ chế tải và quyền truy cập khác nhau.

Với `SUPPORT_NOTIFICATION_SLACK`, trước khi sửa lỗi cần xác định ảnh được đưa vào message theo cách nào:

| Cách hiển thị | Dữ liệu được gửi | Cơ chế cần kiểm tra |
|---|---|---|
| Block Kit image | `image_url`, `alt_text` | Slack/client phải truy cập được URL ảnh |
| Link preview/unfurl | URL trang hoặc media link trong text | Slack phải truy cập link và có thể lấy metadata/media |
| Slack file | File được upload và chia sẻ vào conversation | Quyền file, channel share và trạng thái upload |
| Link thông thường | URL trong `text` hoặc button | Quyền truy cập trang đích của người dùng |

Không áp dụng cách sửa của link unfurl cho Block Kit image. Ví dụ, bật `unfurl_media` không làm cho một `image_url` cần cookie hoặc URL đã hết hạn trở nên truy cập được.

## 2. Cấu trúc Block Kit image

Một image block cơ bản có dạng:

```json
{
  "type": "image",
  "image_url": "https://cdn.example.com/alerts/latency-chart.png",
  "alt_text": "Biểu đồ cho thấy p95 latency tăng trong 15 phút gần đây"
}
```

Khi gửi message bằng `chat.postMessage`, block nằm trong mảng `blocks`:

```json
{
  "channel": "C012ABCDEF",
  "text": "Biểu đồ latency của billing-api cho thấy p95 vượt ngưỡng. Mở dashboard để xem dữ liệu mới nhất.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Billing API:* p95 latency đang vượt ngưỡng."
      }
    },
    {
      "type": "image",
      "image_url": "https://cdn.example.com/alerts/latency-chart.png",
      "alt_text": "Biểu đồ p95 latency tăng trên production"
    }
  ]
}
```

`image_url` phải trỏ trực tiếp đến tài nguyên ảnh mà Slack có thể truy cập. Một URL dẫn đến trang đăng nhập, trang HTML xem trước file hoặc endpoint yêu cầu session cookie không phải URL ảnh phù hợp. `alt_text` cần mô tả nội dung để message vẫn có ý nghĩa khi ảnh không hiển thị hoặc người nhận dùng công nghệ hỗ trợ.

## 3. Phân biệt quyền truy cập của ứng dụng và quyền truy cập của Slack

Một URL tải được từ trình duyệt của developer chưa chắc Slack tải được. Trình duyệt có thể đang có:

- Cookie đăng nhập của storage provider.
- VPN hoặc route nội bộ.
- Header `Authorization` do proxy hoặc browser extension thêm.
- Quyền truy cập theo IP của mạng công ty.
- Một session được cấp quyền trước đó.

Slack fetcher không tự động kế thừa cookie, VPN hay header đăng nhập của người tạo message. Với `image_url`, hãy giả định Slack cần truy cập URL như một client bên ngoài, không có session riêng của người dùng.

Kiểm tra từ hai vị trí: máy chạy notification service và một máy/probe bên ngoài mạng nội bộ. Nếu chỉ máy trong VPN tải được, URL chưa thể coi là public. Ngay cả khi một probe bên ngoài tải được, vẫn cần kiểm tra firewall, WAF, CDN và TLS có cho phép request từ hạ tầng Slack hay không.

## 4. Triệu chứng và nhóm nguyên nhân

| Triệu chứng | Nguyên nhân có thể |
|---|---|
| 401 Unauthorized | URL cần đăng nhập, thiếu credential hoặc signed URL không hợp lệ |
| 403 Forbidden | ACL, token, WAF, IP restriction hoặc signed URL hết hạn/bị thu hồi |
| 404 Not Found | Object key sai, file bị xóa, đường dẫn sai hoặc CDN chưa có object |
| 410 Gone | Tài nguyên hoặc URL tạm thời đã bị thu hồi/hết hạn theo cách provider biểu diễn |
| 3xx Redirect | URL chuyển đến login page, trang xem trước hoặc host khác không truy cập được |
| 200 nhưng ảnh vẫn không hiện | Response là HTML, Content-Type sai, bytes hỏng hoặc client không hỗ trợ nội dung |
| Timeout | Origin/CDN chậm, firewall chặn, server quá tải hoặc kết nối không ổn định |
| DNS/TLS error | Hostname không public, DNS sai, certificate hết hạn hoặc chain không hợp lệ |
| 429 | CDN/WAF giới hạn request từ crawler hoặc Slack fetcher |

Mã HTTP chỉ là tín hiệu đầu tiên. Hãy kiểm tra response cuối cùng sau redirect, `Content-Type`, kích thước bytes và log ở origin/CDN để xác định nguyên nhân.

## 5. Kiểm tra URL có trỏ trực tiếp đến ảnh không

Một URL tốt thường có các đặc điểm:

- Dùng HTTPS với certificate hợp lệ.
- Trả response thành công khi GET mà không cần cookie hoặc Authorization header.
- Response cuối có `Content-Type` thuộc nhóm `image/*`.
- Body thực sự là bytes ảnh, không phải HTML hoặc JSON báo lỗi.
- URL không phụ thuộc vào session của người dùng.
- Hostname có DNS public và có thể được truy cập từ Internet.
- Không chuyển hướng sang trang đăng nhập hoặc trang preview cần JavaScript.

Đuôi `.png`, `.jpg` hoặc `.gif` không chứng minh nội dung là ảnh. Ngược lại, một URL không có phần mở rộng vẫn có thể trả đúng MIME type và bytes ảnh. Hãy dựa vào response thực tế.

## 6. Kiểm tra bằng GET thay vì chỉ dùng HEAD

Một số object storage, CDN hoặc reverse proxy không hỗ trợ `HEAD` giống `GET`. Vì vậy, kiểm tra `curl -I` có thể trả 403/405 trong khi GET vẫn hoạt động, hoặc ngược lại. Hãy thử GET và kiểm tra header cùng body.

Ví dụ trên Linux/macOS:

```bash
curl --silent --show-error --location \
  --dump-header response-headers.txt \
  --output /dev/null \
  --write-out 'status=%{http_code} type=%{content_type} bytes=%{size_download} redirects=%{num_redirects}\n' \
  "$IMAGE_URL"
```

Ví dụ PowerShell:

```powershell
curl.exe --silent --show-error --location `
  --dump-header response-headers.txt `
  --output NUL `
  --write-out "status=%{http_code} type=%{content_type} bytes=%{size_download} redirects=%{num_redirects}`n" `
  "$IMAGE_URL"
```

Thay `IMAGE_URL` bằng URL cần kiểm tra trong môi trường an toàn. Nếu URL có query string chứa chữ ký hoặc token, không bật verbose logging, không chia sẻ command history và không đính kèm URL nguyên vẹn vào ticket. Header dump cũng có thể chứa thông tin nhạy cảm; lưu file kiểm tra ở vị trí có quyền truy cập hạn chế và xóa sau khi dùng.

Nếu cần kiểm tra bytes thực tế, tải file vào thư mục tạm rồi xác định định dạng bằng công cụ nhận diện file hoặc thư viện ảnh. Không chỉ dựa vào `Content-Type` do server khai báo.

## 7. Kiểm tra chuỗi redirect

URL có thể trả 302 đến một URL khác. Hãy kiểm tra toàn bộ chuỗi redirect và response cuối:

1. URL ban đầu trả status nào?
2. `Location` trỏ đến hostname nào?
3. Redirect có yêu cầu cookie hoặc đăng nhập không?
4. Host cuối có certificate hợp lệ không?
5. Response cuối có `Content-Type: image/...` và bytes ảnh không?
6. Redirect có chuyển sang URL ký mới hoặc URL đã hết hạn không?

Tránh redirect sang trang HTML login, trang preview storage hoặc link chia sẻ cần JavaScript. Nếu CDN đổi URL sau redirect, bảo đảm hostname đích được phép truy cập công khai và không bị WAF chặn.

Không tắt kiểm tra TLS để làm cho URL hoạt động. Certificate lỗi là vấn đề cần sửa ở origin/CDN; Slack có thể từ chối hoặc không tải được kết nối TLS không hợp lệ.

## 8. Chẩn đoán 401 và 403

401/403 thường chỉ ra vấn đề quyền hoặc URL có chữ ký. Kiểm tra lần lượt:

- Object có đang private không?
- URL có yêu cầu cookie/session không?
- Signed URL có hết hạn hoặc bị thu hồi không?
- Chữ ký có được tạo trên đúng object key, method và query parameters không?
- Server có yêu cầu header mà Slack không gửi không?
- WAF có chặn request không có browser cookie hoặc user-agent quen thuộc không?
- CDN có policy giới hạn IP hoặc quốc gia không?

Không đưa bot token của Slack vào `image_url` hoặc query string để chữa lỗi 401/403. Block Kit image không có cơ chế truyền header Authorization tùy ý. Nếu ảnh cần quyền riêng tư, dùng phương thức chia sẻ file qua Slack hoặc một thiết kế truy cập được phê duyệt.

## 9. Chẩn đoán URL hết hạn và signed URL

Signed URL thường chứa query parameters có chữ ký và thời điểm hết hạn. Nó có thể tải được ngay sau khi tạo nhưng thất bại khi Slack truy cập muộn hơn.

Các tình huống thường gặp:

- TTL quá ngắn so với thời gian xếp hàng notification.
- Worker tạo URL sớm nhưng delivery bị retry sau khi URL hết hạn.
- URL hết hạn trước khi Slack hoặc client cần tải lại ảnh.
- Đồng hồ tạo chữ ký lệch đáng kể so với thời gian của storage provider.
- Query string bị encode hoặc decode sai khi ghép URL.
- Object key hoặc HTTP method dùng để ký không khớp request thực tế.

Nếu vẫn dùng signed URL, tạo URL sát thời điểm gửi và chọn TTL có đủ dư địa cho queue delay, retry và thời gian fetch. Không giả định Slack tải ảnh ngay lập tức sau khi `chat.postMessage` trả thành công. Với nội dung cần hiển thị lâu dài, URL public ổn định hoặc Slack file upload thường đáng tin cậy hơn URL ký rất ngắn.

## 10. Chẩn đoán Slack không truy cập được host

Slack không thể tải ảnh từ địa chỉ chỉ tồn tại trong mạng riêng. Những địa chỉ/host sau thường không phù hợp làm `image_url`:

- `localhost`, `127.0.0.1` hoặc địa chỉ loopback.
- IP private như dải mạng nội bộ.
- Hostname chỉ phân giải trong VPN hoặc DNS công ty.
- Server chỉ cho phép kết nối từ subnet của ứng dụng.
- Endpoint nằm sau firewall yêu cầu client certificate hoặc proxy nội bộ.
- Storage chỉ cho phép IP đã allowlist nhưng chưa cho phép nguồn truy cập cần thiết.

Đặt ảnh lên object storage hoặc CDN có endpoint HTTPS truy cập được theo policy. Nếu không thể public nội dung vì yêu cầu bảo mật, upload file vào Slack và chia sẻ trong conversation có quyền phù hợp.

Không mở firewall toàn bộ mạng nội bộ chỉ để Slack lấy một ảnh. Chọn một vùng lưu trữ chuyên dụng, giới hạn nội dung được phép chia sẻ và kiểm soát quyền đọc.

## 11. Kiểm tra DNS, TLS và kết nối mạng

Khi origin trả lời được từ một máy nhưng Slack vẫn không tải được, kiểm tra các lớp hạ tầng:

- DNS public trả về địa chỉ có thể truy cập, không phải IP private.
- Cả bản ghi A và AAAA (nếu có) đều trỏ đến endpoint hợp lệ.
- Certificate còn hạn, hostname khớp SAN và chain đầy đủ.
- TLS version/cipher tương thích với client hiện đại.
- Firewall, WAF và CDN không chặn request từ nguồn bên ngoài.
- Origin không yêu cầu client certificate hoặc custom header.
- Server có thể phục vụ request ổn định và không đóng kết nối quá sớm.

Nếu chỉ IPv4 hoạt động nhưng AAAA trỏ sai, một client chọn IPv6 có thể gặp lỗi. Sửa DNS hoặc cấu hình endpoint nhất quán. Không tắt IPv6 tùy tiện ở toàn hệ thống nếu chỉ một hostname có vấn đề.

## 12. Kiểm tra MIME type và nội dung bytes

Slack cần nhận được một tài nguyên ảnh hợp lệ. Kiểm tra:

- `Content-Type` phản ánh đúng loại ảnh.
- Body không phải HTML error page, JSON hoặc trang login.
- File không bị cắt giữa chừng.
- Bytes không bị gzip/proxy transform sai cách.
- Kích thước nằm trong giới hạn của Slack và hạ tầng origin.
- Định dạng ảnh được Slack hỗ trợ trong bề mặt hiển thị đang dùng.

Nếu server trả `Content-Type: text/html` với status 200, có thể URL đang trỏ đến trang preview hoặc trang lỗi tùy chỉnh. Nếu `Content-Type` là `application/octet-stream`, một số client có thể xử lý khác nhau; hãy cấu hình MIME type chính xác nếu có thể.

Không đổi header thành `image/png` khi nội dung thật là PDF hoặc HTML. MIME type phải khớp bytes, nếu không người nhận có thể gặp ảnh hỏng hoặc hành vi không nhất quán.

## 13. Phân biệt lỗi ở Slack message và lỗi ở image origin

Một response `ok: true` từ `chat.postMessage` xác nhận Slack chấp nhận message. Nó không xác nhận ảnh ở URL ngoài đã tải và render thành công.

Hãy điều tra hai lớp riêng:

| Lớp | Bằng chứng | Kết luận có thể rút ra |
|---|---|---|
| Message delivery | `chat.postMessage` trả `ok: true`, có `channel` và `ts` | Message đã được Slack chấp nhận |
| Image fetch/render | Origin/CDN access log, response headers, bytes và Slack client behavior | Ảnh có thể được truy cập và hiển thị |

Không retry `chat.postMessage` chỉ vì ảnh không tải. Retry message có thể tạo duplicate trong channel trong khi nguyên nhân thật nằm ở URL hoặc quyền của image origin. Sửa URL hoặc chuyển ảnh sang Slack file upload rồi cập nhật message theo workflow phù hợp.

## 14. Kiểm tra từ phía origin và CDN

Nếu storage/CDN có access log, lọc theo khoảng thời gian gửi message và object key. Xem:

- Có request đến object không?
- Request method là GET hay HEAD?
- Status trả về là gì?
- Có redirect không?
- User-agent/request source có bị WAF rule chặn không?
- Response bytes và Content-Type có đúng không?
- Có 429, 5xx hoặc timeout ở origin không?

Nếu không có request tương ứng, Slack có thể không truy cập được DNS/network hoặc chưa fetch URL tại thời điểm bạn kiểm tra. Không kết luận URL hết hạn chỉ vì log không thấy request. Nếu có request 403, đối chiếu rule ACL/WAF và thời gian hết hạn signed URL.

Không yêu cầu nhà cung cấp mở access log chứa query string signed URL cho nhiều người. Redact query token trước khi chia sẻ log; giữ correlation bằng object key hoặc request ID đã làm sạch.

## 15. Kiểm tra URL trong Block Kit payload trước khi gửi

Ứng dụng nên validate URL trước khi tạo message:

- Scheme là HTTPS.
- Hostname thuộc danh sách storage/CDN được phép.
- URL không chứa username/password.
- URL không chứa token hoặc secret không được phép ghi log.
- URL không phải địa chỉ localhost/private network.
- Nếu dùng signed URL, expiration còn đủ lâu.
- URL trả về đúng MIME type và ảnh hợp lệ trong preflight nếu use case cần.

Đừng tải URL tùy ý từ event hoặc request người dùng để kiểm tra mà không có bảo vệ SSRF. Resolver phải giới hạn hostname, kiểm tra DNS/IP sau resolve và sau redirect, chặn loopback/link-local/private ranges, giới hạn redirect count, response size và timeout. Không follow redirect sang hostname ngoài allowlist.

Với URL ký có query token, tránh đưa nguyên URL vào log, trace, exception hoặc metric. Ghi hostname, object reference đã làm sạch và expiry timestamp thay vì credential trong URL.

## 16. Ví dụ Java kiểm tra metadata của ảnh

Một preflight có thể kiểm tra status, MIME type và kích thước tải về từ storage mà ứng dụng quản lý. Ví dụ dùng Java `HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Set;

public final class ImageOriginProbe {
    private static final Set<String> ALLOWED_HOSTS = Set.of(
        "cdn.example.com",
        "images.example.com"
    );

    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public ImageProbeResult check(URI uri) throws Exception {
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || !ALLOWED_HOSTS.contains(uri.getHost().toLowerCase())) {
            throw new IllegalArgumentException("Image host is not allowed");
        }

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        HttpResponse<byte[]> response = client.send(
            request, HttpResponse.BodyHandlers.ofByteArray()
        );

        String contentType = response.headers()
            .firstValue("Content-Type").orElse("");
        boolean image = contentType.toLowerCase().startsWith("image/");

        return new ImageProbeResult(
            response.statusCode(), contentType,
            response.body().length, image
        );
    }
}

public record ImageProbeResult(
    int statusCode, String contentType, int bytes, boolean imageContent
) {}
```

Đây là probe đơn giản cho hostname cố định; production cần giới hạn kích thước response, kiểm tra IP đã resolve để chống SSRF/DNS rebinding, validate bytes thực tế bằng image decoder và xử lý redirect theo allowlist. Không truyền signed URL tùy ý vào probe. Nếu cần hỗ trợ redirect, hãy kiểm tra từng `Location` trước khi gửi request tiếp theo.

Probe từ notification service chỉ xác nhận URL truy cập được từ mạng của ứng dụng. Nó không chứng minh Slack có cùng đường mạng hoặc quyền truy cập. Kết hợp với CDN access log và test trong Slack workspace thử nghiệm.

## 17. Khi nào nên dùng URL public ổn định?

Dùng URL public ổn định khi ảnh không nhạy cảm và được phép truy cập công khai:

- Dashboard snapshot đã được làm sạch.
- Logo hoặc ảnh minh họa sản phẩm.
- Biểu đồ tổng hợp không chứa dữ liệu khách hàng.
- Tài liệu truyền thông đã được duyệt.

Đặt ảnh trên CDN/object storage có hostname ổn định, TLS hợp lệ, MIME type đúng và cache policy rõ ràng. Nếu thay ảnh ở cùng URL, dùng versioned path hoặc query version không nhạy cảm để tránh cache cũ.

Public URL có nghĩa bất kỳ ai có URL đều có thể truy cập theo policy của host. Không dùng cách này cho stack trace, dashboard nội bộ, thông tin khách hàng hoặc file cần authorization. Hãy đánh giá audience trước khi public hóa.

## 18. Khi nào nên dùng signed URL?

Signed URL có thể phù hợp nếu cần truy cập có thời hạn và nội dung được phép chia sẻ trong một khoảng thời gian. Tuy nhiên, cần hiểu rằng Slack và các client có thể fetch ảnh muộn hơn thời điểm message được tạo.

Nếu dùng signed URL:

1. Sinh URL từ storage provider đáng tin cậy, chỉ cho phép GET object cụ thể.
2. TTL đủ dài cho queue delay, retry và fetch delay dự kiến.
3. Không tạo URL quá sớm trước khi delivery được gửi.
4. Không log query string chữ ký.
5. Không dùng URL có quyền ghi/xóa object.
6. Kiểm thử trước và sau thời điểm expiry.
7. Có phương án fallback nếu URL hết hạn.

Signed URL là bearer capability: người có URL có thể truy cập tài nguyên trong phạm vi quyền và thời hạn được ký. Vì vậy, coi URL như secret và không đưa vào audit hoặc error message nguyên vẹn.

## 19. Khi nào nên upload ảnh vào Slack?

Nếu ảnh nằm trong storage private, yêu cầu đăng nhập hoặc cần tuân theo quyền channel Slack, upload ảnh thành Slack file thường phù hợp hơn việc nhúng URL private vào Block Kit.

Quy trình:

1. Xác minh caller và audience được phép chia sẻ file.
2. Lấy file bytes từ storage nội bộ bằng credential của ứng dụng.
3. Gọi `files.getUploadURLExternal` với `filename` và `length` tính bằng byte.
4. Upload bytes đến `upload_url` Slack trả về, không gửi bot token đến URL này.
5. Gọi `files.completeUploadExternal` với `file_id` và `channel_id` đã được allowlist.
6. Xác minh response hoàn tất và lưu file reference.

Bot cần scope file phù hợp, thường là `files:write`, và phải có quyền truy cập conversation đích. Kiểm tra scope chính xác theo loại token và method đang dùng. Nếu file có nội dung nhạy cảm, xác nhận channel membership và Slack Connect policy trước khi share.

## 20. Không dùng private URL trong `image_url` rồi kỳ vọng Slack dùng token bot

Một lỗi thiết kế thường gặp là gửi:

```json
{
  "type": "image",
  "image_url": "https://private-storage.example.com/image.png",
  "alt_text": "Biểu đồ nội bộ"
}
```

và kỳ vọng Slack sẽ dùng bot token của `chat.postMessage` để đọc storage. Bot token chỉ xác thực thao tác Slack Web API. Nó không được tự động chuyển tiếp thành credential cho host ảnh bên ngoài.

Nếu origin yêu cầu Authorization header, Block Kit image URL không có chỗ để cấu hình header đó. Chọn URL public/signed URL theo policy, hoặc upload file vào Slack. Không nhúng credential trong URL như `https://user:password@host/...`.

## 21. Tạo fallback khi ảnh không tải

Message phải truyền đạt ý chính ngay cả khi ảnh lỗi. Cung cấp text summary, alt text và link dashboard có quyền truy cập phù hợp:

```json
{
  "channel": "C012ABCDEF",
  "text": "Billing API p95 latency đạt 2.4 giây, vượt ngưỡng 1.5 giây. Mở dashboard để xem biểu đồ đầy đủ.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Billing API:* p95 latency đạt *2.4 giây* (ngưỡng 1.5 giây)."
      },
      "accessory": {
        "type": "button",
        "text": {"type": "plain_text", "text": "Mở dashboard"},
        "url": "https://monitoring.example.com/d/billing"
      }
    },
    {
      "type": "image",
      "image_url": "https://cdn.example.com/alerts/billing-latency.png",
      "alt_text": "Biểu đồ p95 latency tăng lên 2.4 giây"
    }
  ]
}
```

Fallback `text` nên chứa kết quả quan trọng, không chỉ ghi “Có ảnh đính kèm”. Link dashboard cũng phải phù hợp với audience; người nhận không có quyền xem dashboard không nên được gửi một link nội bộ như thể đó là giải pháp thay thế.

## 22. Chẩn đoán ảnh hiển thị ở workspace này nhưng không hiển thị ở workspace khác

Nếu cùng một message template hoạt động ở workspace A nhưng lỗi ở workspace B, kiểm tra:

- Workspace B có policy hoặc proxy riêng không?
- CDN có WAF rule theo địa chỉ nguồn hoặc user-agent không?
- URL có được ký theo tenant hoặc session của workspace A không?
- Ảnh được upload thành Slack file ở workspace A nhưng đang dùng file reference ở workspace B không?
- Channel của workspace B có quyền truy cập file không?
- URL có hết hạn trước khi workspace B render không?

Slack file ID và quyền chia sẻ file gắn với Slack workspace/conversation context. Không tái sử dụng file reference của workspace này như thể nó là file thuộc workspace khác. Nếu cần nhiều workspace, thực hiện upload/share riêng cho từng installation theo allowlist.

## 23. Chẩn đoán ảnh cũ vẫn xuất hiện sau khi đã thay file

CDN, Slack và client có thể cache ảnh. Nếu URL không đổi nhưng bytes thay đổi, người nhận có thể tiếp tục thấy ảnh cũ trong một thời gian.

Các cách xử lý:

- Dùng versioned object path, ví dụ `latency-chart-v2.png`.
- Dùng query version không nhạy cảm nếu CDN cache key có tính đến query.
- Thiết lập `Cache-Control` phù hợp ở origin/CDN.
- Không đặt TTL quá dài cho ảnh thay đổi thường xuyên.
- Kiểm tra CDN cache hit/miss và purge theo quy trình nếu cần.

Không đưa token hoặc signed credential vào version query. Khi đổi URL, đảm bảo message mới tham chiếu URL mới và không vô tình dùng cache key cũ.

## 24. Kiểm thử ảnh trước khi gửi message

Unit/contract test cho image renderer và URL validator nên bao gồm:

1. URL HTTPS thuộc hostname allowlist được chấp nhận.
2. URL HTTP hoặc hostname ngoài allowlist bị từ chối theo policy.
3. URL localhost/private IP bị từ chối.
4. URL chứa userinfo hoặc credential rõ ràng bị từ chối.
5. Redirect đến hostname ngoài allowlist bị chặn.
6. Response 401/403 được phân loại là lỗi truy cập.
7. Response 404/410 được phân loại là tài nguyên không tồn tại/hết hạn theo provider.
8. Response 200 với `text/html` không được xem là ảnh hợp lệ.
9. Response image bytes bị cắt hoặc không giải mã được bị từ chối.
10. Signed URL còn hạn được chấp nhận; URL hết hạn bị phát hiện hoặc fallback.
11. Alt text và fallback text luôn có nội dung hữu ích.
12. URL nhạy cảm không xuất hiện trong log, trace hoặc exception.

Không để unit test gọi URL Internet thật. Dùng mock HTTP server và clock có thể điều khiển. Integration test truy cập CDN thật nên chạy riêng, dùng ảnh thử nghiệm không nhạy cảm và không làm chậm suite mặc định.

## 25. Kiểm thử end-to-end trong Slack workspace thử nghiệm

Một quy trình E2E hữu ích:

1. Tạo một ảnh PNG nhỏ trên storage/CDN thử nghiệm với quyền public.
2. Dùng endpoint kiểm tra từ mạng ngoài để xác nhận HTTPS, GET 200, MIME type và bytes.
3. Gửi Block Kit image message đến channel test.
4. Kiểm tra ảnh hiển thị trên Slack desktop và mobile nếu sản phẩm hỗ trợ cả hai.
5. Thử URL cần đăng nhập để xác nhận hệ thống cảnh báo/fallback đúng.
6. Thử signed URL ngắn hạn và xác nhận hành vi trước/sau expiry.
7. Thử URL trỏ đến host private để xác nhận validation từ chối.
8. Upload một ảnh private qua Slack file upload v2 và xác nhận file được share đúng channel.
9. Kiểm tra alt text và fallback khi ảnh không render.
10. Thu thập origin/CDN access log đã redact để đối chiếu request.

Không dùng ảnh khách hàng hoặc dữ liệu incident thật trong workspace test. Không thử nghiệm bằng cách public hóa một bucket chứa dữ liệu nội bộ.

## 26. Test matrix theo nguyên nhân

| Nhóm lỗi | Cách mô phỏng | Kết quả mong đợi |
|---|---|---|
| Permission | Origin trả 401/403 | Chẩn đoán quyền; không retry message mù |
| Expiration | Signed URL hết hạn | Tạo URL mới hoặc chuyển sang Slack file upload |
| Missing object | Origin trả 404 | Sửa object key hoặc đánh dấu ảnh không khả dụng |
| Gone | Origin trả 410 | Không dùng lại URL đã thu hồi |
| Redirect | Chuyển sang login page | Validator phát hiện response cuối không phải ảnh |
| Network | DNS/TLS/timeout | Phân loại lỗi hạ tầng và cảnh báo |
| Firewall/WAF | Request bị chặn | Kiểm tra rule, không mở toàn bộ mạng nội bộ |
| MIME | 200 `text/html` | Không đánh dấu image URL hợp lệ |
| Corrupt bytes | Nội dung không decode được | Từ chối hoặc tạo lại ảnh |
| Cache | URL không đổi, nội dung đổi | Dùng versioned URL hoặc cập nhật cache policy |
| Slack file | Complete/share lỗi | Không đánh dấu file đã share |
| Fallback | Image unavailable | Text/alt/link vẫn truyền tải thông tin chính |

## 27. Observability cho image delivery

Tạo metric theo nhóm lỗi, không gắn URL hoặc object ID làm label:

| Metric | Mục đích |
|---|---|
| `slack.image.preflight.duration` | Thời gian kiểm tra URL trước khi gửi |
| `slack.image.preflight.failures` | Số lỗi theo nhóm `permission`, `expired`, `network`, `mime`, `invalid_url` |
| `slack.image.url.expired` | Số signed URL hết hạn trước khi dùng |
| `slack.image.file_upload.duration` | Thời gian upload ảnh vào Slack |
| `slack.image.file_upload.failures` | Số lỗi upload/complete file |
| `slack.image.fallback.used` | Số lần renderer dùng fallback không có ảnh |

Log có thể chứa destination key, workspace alias, status code, hostname đã được phép, request ID và correlation ID. Không log signed query string, Authorization header, raw file bytes hoặc URL có secret.

Một `chat.postMessage` thành công không chứng minh image fetch thành công. Nếu Slack không cung cấp callback render/fetch cho use case, hãy kết hợp preflight, origin/CDN logs và kiểm tra E2E thay vì tạo metric “Slack image rendered” không có bằng chứng.

## 28. Quy trình xử lý sự cố

Khi người dùng báo ảnh không hiện:

1. Lấy `channel`, `ts` và loại hiển thị ảnh từ delivery record.
2. Xác định payload dùng `image_url`, unfurl hay Slack file.
3. Kiểm tra message API có `ok: true` hay không.
4. Kiểm tra URL từ một mạng bên ngoài, không dùng browser session đã đăng nhập.
5. Ghi nhận status, redirect cuối, Content-Type và kích thước bytes.
6. Kiểm tra signed URL expiry, ACL, WAF, DNS, TLS và origin logs.
7. Nếu ảnh private, chuyển sang Slack file upload và share theo channel policy.
8. Gửi message sửa/cập nhật có fallback text và link hợp lệ.
9. Ghi nguyên nhân, policy và biện pháp khắc phục trong incident record.

Không gửi lại cùng message nhiều lần chỉ vì ảnh không hiển thị. Nếu text message đã được Slack chấp nhận, sửa phần ảnh hoặc gửi một update có kiểm soát để tránh spam channel.

## 29. Những lỗi thường gặp

- **URL tải được trên laptop nhưng Slack không tải được:** laptop có cookie, VPN hoặc quyền IP riêng.
- **Dùng trang preview thay URL ảnh:** response cuối là HTML thay vì bytes ảnh.
- **Dùng signed URL TTL quá ngắn:** URL hết hạn trước khi Slack fetch.
- **Gắn bot token vào image URL:** token không được dùng làm credential cho origin ảnh.
- **Dùng private hostname/IP:** Slack không có đường mạng đến host nội bộ.
- **Bỏ qua redirect:** URL cuối có thể là trang đăng nhập hoặc CDN bị chặn.
- **Chỉ kiểm tra HEAD:** origin có thể xử lý HEAD khác GET.
- **Chỉ kiểm tra HTTP 200:** body có thể là HTML hoặc ảnh hỏng.
- **Tắt TLS verification:** che giấu lỗi certificate thay vì sửa origin.
- **Bật `unfurl_media` để sửa Block Kit image:** hai cơ chế khác nhau.
- **Retry `chat.postMessage` khi ảnh lỗi:** tạo message trùng mà không sửa origin.
- **Public hóa bucket nội bộ:** làm lộ nhiều object ngoài phạm vi cần chia sẻ.
- **Không có alt text/fallback:** message mất thông tin khi ảnh không render.
- **Dùng file ID giữa nhiều workspace:** file reference và quyền không tự dùng chung giữa installations.

## 30. Nguyên tắc triển khai

Với Block Kit `image_url`, dùng URL HTTPS trực tiếp, có thể truy cập mà không cần cookie hoặc header đăng nhập, trả đúng MIME type và bytes ảnh. Kiểm tra GET, redirect, expiry, DNS, TLS, WAF và origin logs từ góc nhìn bên ngoài. Signed URL phải có TTL đủ dư địa và được bảo vệ như secret; không nhúng bot token vào URL ảnh.

Nếu ảnh là private hoặc Slack không thể truy cập origin, dùng upload file v2 và chia sẻ vào channel được allowlist. Tách lỗi message delivery khỏi lỗi image fetch, không retry message mù, và luôn cung cấp fallback text cùng alt text để thông báo vẫn hữu ích khi ảnh không tải.

## 31. Tài liệu tham khảo

- [Slack API: Block Kit image block](https://docs.slack.dev/reference/block-kit/blocks/image-block/) — trường `image_url` và `alt_text`.
- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/) — gửi message có blocks.
- [Slack API: Uploading files](https://docs.slack.dev/messaging/working-with-files/) — upload và chia sẻ file trong Slack.
- [Slack API: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/) — lấy URL upload file.
- [Slack API: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/) — hoàn tất và chia sẻ file.
