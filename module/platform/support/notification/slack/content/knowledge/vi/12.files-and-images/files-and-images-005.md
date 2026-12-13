# Hoàn tất, đặt tiêu đề và chia sẻ bằng `files.completeUploadExternal`

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi file log đã lọc, báo cáo, ảnh biểu đồ hoặc tài liệu runbook vào Slack cùng cảnh báo. Với luồng upload hiện đại, Slack tách việc truyền byte của file khỏi bước hoàn tất và chia sẻ file. Ứng dụng lấy URL upload tạm thời bằng `files.getUploadURLExternal`, gửi nội dung file đến URL đó, rồi gọi `files.completeUploadExternal` để hoàn tất file và tùy chọn chia sẻ vào channel hoặc thread.

`files.completeUploadExternal` là bước chốt của quy trình. Nó nhận danh sách file ID đã upload, cho phép đặt title hiển thị và có thể chia sẻ file tới conversation. Nếu chỉ upload bytes mà không gọi bước complete, file chưa được hoàn tất để sử dụng như một file Slack đã chia sẻ. Vì vậy, ứng dụng cần quản lý trạng thái của cả ba bước và không coi upload thành công là toàn bộ quy trình đã xong.

## Quy trình upload external gồm ba bước

Luồng cơ bản:

```text
Ứng dụng Java/Spring
       |
       | 1. files.getUploadURLExternal(filename, length)
       v
Slack Web API ----------------------> upload_url + file_id
       |
       | 2. POST file bytes tới upload_url
       v
Slack file upload service
       |
       | 3. files.completeUploadExternal(files, channel_id, ...)
       v
Slack conversation / file storage
```

| Bước | API/đích gọi | Dữ liệu quan trọng | Kết quả cần lưu |
| --- | --- | --- | --- |
| 1. Xin URL upload | `files.getUploadURLExternal` qua Slack Web API | Tên file và kích thước tính bằng byte | `upload_url`, `file_id` |
| 2. Upload bytes | HTTP `POST` tới `upload_url` do Slack trả về | Nội dung file, thường gửi dưới dạng multipart với part tên `file` | HTTP response của dịch vụ upload |
| 3. Hoàn tất và chia sẻ | `files.completeUploadExternal` qua Slack Web API | `file_id`, title và tùy chọn conversation/thread | Response xác nhận file đã complete và thông tin file |

Các API Web API cần bot token hợp lệ và scope `files:write`. Để chia sẻ file vào channel, app còn phải có quyền truy cập conversation đích theo chính sách của workspace; với channel riêng tư, bot thường cần được mời vào channel. Nếu cần đọc hoặc tra cứu file về sau, hãy cấp thêm scope đọc phù hợp thay vì giả định `files:write` bao gồm mọi thao tác đọc.

## Bước 1: xin URL upload và file ID

Trước khi gọi API, ứng dụng cần biết tên file và kích thước chính xác của nội dung sẽ upload. `length` là số byte, không phải số ký tự. Với file trên đĩa, dùng `Files.size(path)`; với nội dung trong bộ nhớ, dùng `byte[].length`.

Ví dụ bằng Slack Java SDK:

```java
long fileLength = Files.size(path);
String filename = path.getFileName().toString();

FilesGetUploadURLExternalResponse uploadInfo = methods.filesGetUploadURLExternal(request -> request
    .filename(filename)
    .length(fileLength));

if (!uploadInfo.isOk()) {
    throw new SlackFileUploadException(uploadInfo.getError());
}

String uploadUrl = uploadInfo.getUploadUrl();
String fileId = uploadInfo.getFileId();
```

Slack trả về `upload_url` và `file_id`. `upload_url` là URL tạm thời để truyền nội dung file; `file_id` là ID dùng trong bước complete. Hãy giữ cả hai trong bộ nhớ của tác vụ upload hoặc kho trạng thái tạm có bảo vệ. Không ghi upload URL vào log, vì URL này là capability URL cho phép gửi nội dung tới phiên upload đã cấp.

Tên file nên được chuẩn hóa trước khi gọi API: loại bỏ path từ máy người dùng, ký tự điều khiển và tên rỗng; giới hạn độ dài theo yêu cầu ứng dụng. Không để tên file do người dùng cung cấp tạo đường dẫn đọc file tùy ý trên máy chủ.

## Bước 2: upload bytes tới URL được cấp

Sau khi nhận `upload_url`, gửi nội dung file đến URL đó bằng HTTP `POST`. Với cách upload multipart phổ biến, part file có tên `file`. Đây là endpoint upload do Slack trả về, không phải endpoint `files.completeUploadExternal`.

Ví dụ dùng Spring `RestTemplate` để gửi một file dạng byte array:

```java
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestTemplate;

public void uploadBytes(
        RestTemplate restTemplate,
        String uploadUrl,
        byte[] fileBytes,
        String filename) {

    ByteArrayResource resource = new ByteArrayResource(fileBytes) {
        @Override
        public String getFilename() {
            return filename;
        }
    };

    MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
    form.add("file", resource);

    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.MULTIPART_FORM_DATA);

    ResponseEntity<String> response = restTemplate.postForEntity(
        uploadUrl,
        new HttpEntity<>(form, headers),
        String.class);

    if (!response.getStatusCode().is2xxSuccessful()) {
        throw new SlackFileUploadException(
            "File bytes upload failed with HTTP " + response.getStatusCode().value());
    }
}
```

Spring sẽ tạo multipart boundary và gửi file part. Ví dụ dùng `byte[]` để minh họa; với file lớn, tránh đọc toàn bộ nội dung vào heap. Dùng `FileSystemResource`, `InputStreamResource` hoặc HTTP client hỗ trợ streaming phù hợp với phiên bản Spring đang triển khai. Đặt timeout upload, giới hạn kích thước file và đóng stream đúng cách.

URL upload đã được cấp thường không cần gửi bot token trong request truyền bytes; token được dùng cho các lời gọi Slack Web API ở bước xin URL và complete. Không tự thêm token vào query string của upload URL. Chỉ gửi request đến URL HTTPS do Slack trả về, không cho người dùng chỉ định URL này.

Nếu upload endpoint trả lỗi hoặc timeout, không gọi complete như thể bytes đã được nhận đầy đủ. Ghi nhận tác vụ ở trạng thái upload chưa thành công và xử lý lại theo chính sách retry. URL upload có thời hạn, vì vậy khi URL đã hết hạn hoặc không còn dùng được, xin URL mới và thực hiện lại luồng theo file ID mới.

## Bước 3: đặt title và hoàn tất/chia sẻ file

Khi upload bytes thành công, gọi `files.completeUploadExternal` với file ID nhận ở bước 1. Trong phần `files`, có thể cung cấp `id` và `title` để đặt tên hiển thị trong Slack. Nếu muốn chia sẻ file vào channel, truyền `channel_id`; có thể thêm `initial_comment` để gửi lời nhắn kèm file. Nếu muốn gắn file vào một thread đã có, truyền `thread_ts` của message gốc trong channel đó.

Ví dụ payload Web API ở dạng JSON:

```json
{
  "files": [
    {
      "id": "F0123456789",
      "title": "Báo cáo lỗi payment-api - 2026-12-13"
    }
  ],
  "channel_id": "C0123456789",
  "initial_comment": "Báo cáo đã lọc thông tin nhạy cảm được đính kèm.",
  "thread_ts": "1734000000.000100"
}
```

Trong ví dụ, `F0123456789` là file ID được Slack trả về, `C0123456789` là channel ID đích và `thread_ts` là root timestamp của thread. Đây là giá trị minh họa; ứng dụng phải dùng ID và timestamp thật lấy từ Slack. Nếu chia sẻ thành một message mới ở channel, có thể bỏ `thread_ts`. Nếu chỉ muốn hoàn tất file mà chưa chia sẻ, bỏ thông tin conversation theo mục đích nghiệp vụ.

Với Slack Java SDK, dùng phương thức `filesCompleteUploadExternal` và model file tương ứng của phiên bản SDK đang dùng. Tên model lồng nhau và builder có thể khác giữa các phiên bản, nhưng dữ liệu gửi lên phải có dạng `files: [{id, title}]` cùng các trường chia sẻ như `channel_id`, `initial_comment` và `thread_ts` khi cần. Sau khi gọi, luôn kiểm tra `isOk()` và xử lý `error` trước khi đánh dấu tác vụ hoàn tất.

Không gọi complete trước khi bước upload bytes đã thành công. Không gọi complete lặp lại một cách mù quáng sau timeout, vì lần gọi đầu có thể đã được Slack xử lý. Nếu response bị mất, hãy đối soát trạng thái file bằng API đọc phù hợp hoặc trạng thái nghiệp vụ trước khi quyết định thử lại.

## Đặt tên file và title hiển thị

`filename` ở bước `files.getUploadURLExternal` mô tả tên file được upload. `title` trong đối tượng file của `files.completeUploadExternal` là tiêu đề hiển thị trong Slack. Có thể đặt title thân thiện hơn tên file kỹ thuật:

| Thuộc tính | Ví dụ | Mục đích |
| --- | --- | --- |
| `filename` | `payment-api-errors-20261213.json` | Tên file gốc khi upload |
| `title` | `Lỗi payment-api ngày 13/12/2026` | Tên dễ hiểu trong giao diện Slack |
| `initial_comment` | `Log đã loại bỏ token và thông tin cá nhân.` | Ngữ cảnh khi chia sẻ file |

Không đưa token, email cá nhân, ID khách hàng nhạy cảm hoặc thông tin bí mật vào filename/title/comment. Title là metadata hiển thị cho người có quyền xem file; nó không thay đổi nội dung file. Nếu cần đổi tên file thực tế, hãy đổi tên dữ liệu trước khi upload.

## Chia sẻ vào channel hoặc thread

Để chia sẻ file, `channel_id` phải xác định đúng conversation và installation phải có quyền gửi file vào đó. Dùng channel ID đã được cấu hình hoặc xác minh, không truyền tên như `#alerts` làm định danh.

Để gắn file với một thread, `thread_ts` phải là timestamp của message gốc trong chính channel đó. Không dùng `ts` của một reply khác nếu mục tiêu là nối file vào thread hiện có. Nếu thiếu root timestamp, chia sẻ file thành message mới hoặc lấy lại thread metadata từ dữ liệu đã lưu.

| Mục tiêu | Cách gọi complete |
| --- | --- |
| Hoàn tất file, chưa chia sẻ vào conversation | Chỉ truyền `files` |
| Chia sẻ vào channel | Truyền `files` và `channel_id` |
| Chia sẻ file kèm lời nhắn | Thêm `initial_comment` |
| Chia sẻ vào thread | Truyền `channel_id` và `thread_ts` của message gốc |

Bot thường cần được mời vào channel đích để chia sẻ file. Không giả định `chat:write.public` tự động thay thế mọi yêu cầu quyền chia sẻ file hoặc membership. Nếu Slack từ chối do quyền, kiểm tra scope `files:write`, installation, channel membership và chính sách workspace.

## Ví dụ tổ chức service trong Java/Spring

Nên tách quy trình thành các bước nhỏ để dễ kiểm thử và phục hồi. Ví dụ phác thảo service điều phối:

```java
public UploadedSlackFile uploadAndShare(
        Path path,
        String title,
        String channelId,
        String rootTs,
        String initialComment) throws IOException {

    long length = Files.size(path);
    String filename = path.getFileName().toString();

    UploadReservation reservation = requestUploadUrl(filename, length);
    uploadFileBytes(reservation.uploadUrl(), path, filename);

    CompleteUploadResult completed = completeUpload(
        reservation.fileId(),
        title,
        channelId,
        rootTs,
        initialComment);

    if (!completed.ok()) {
        throw new SlackFileUploadException(completed.error());
    }

    return new UploadedSlackFile(
        reservation.fileId(),
        title,
        channelId,
        rootTs);
}
```

Các hàm `requestUploadUrl`, `uploadFileBytes` và `completeUpload` là adapter nội bộ bao quanh Slack SDK/HTTP client, không phải API Slack có cùng chữ ký. Trong code production, nên lưu trạng thái tác vụ sau từng bước, ví dụ `URL_RESERVED`, `BYTES_UPLOADED`, `COMPLETED`, `SHARED` hoặc `FAILED`. Việc tách trạng thái giúp worker nền tiếp tục hoặc đối soát tác vụ sau khi tiến trình bị dừng.

Với file lớn, xử lý theo stream thay vì `Files.readAllBytes`. Có thể đưa upload vào job queue để tránh giữ request HTTP của người dùng quá lâu. Giới hạn dung lượng, loại MIME và phần mở rộng theo chính sách ứng dụng trước khi xin upload URL.

## Bảo mật và kiểm soát dữ liệu file

File log và báo cáo có thể chứa token, email, thông tin khách hàng hoặc dữ liệu vận hành nhạy cảm. Trước khi upload:

- Lọc hoặc che token, mật khẩu, cookie, thông tin cá nhân và dữ liệu không cần thiết.
- Kiểm tra quyền của người yêu cầu upload và người nhận ở channel đích.
- Chỉ cho phép loại file và kích thước được chính sách ứng dụng chấp thuận.
- Dùng filename an toàn; không dùng tên file để truy cập đường dẫn tùy ý.
- Không log bot token, upload URL, nội dung file hoặc URL chứa thông tin xác thực.
- Lưu file ID, channel ID, title và trạng thái nghiệp vụ cần thiết; hạn chế lưu upload URL lâu hơn thời gian thực hiện tác vụ.

Chia sẻ file vào channel có thể làm nội dung trở nên sẵn có cho mọi thành viên có quyền trong conversation. Kiểm tra phân loại dữ liệu và người nhận trước khi gọi complete với `channel_id`. Với dữ liệu chỉ dành cho một nhóm nhỏ, chọn channel riêng tư phù hợp hoặc cơ chế lưu trữ có kiểm soát.

## Xử lý lỗi và phục hồi theo từng bước

| Giai đoạn | Dấu hiệu lỗi | Hành động |
| --- | --- | --- |
| `files.getUploadURLExternal` | `missing_scope`, `invalid_auth`, lỗi tham số | Kiểm tra `files:write`, token, filename và length; sửa cấu hình trước khi thử lại |
| Upload bytes | HTTP lỗi, timeout hoặc URL hết hạn | Xin URL mới khi cần; upload lại đúng bytes; không complete khi chưa xác nhận upload thành công |
| `files.completeUploadExternal` | File ID không hợp lệ, upload chưa sẵn sàng, quyền chia sẻ bị từ chối | Kiểm tra file ID, trạng thái upload, channel ID và membership; không tạo file ID mới nếu chưa đối soát lần trước |
| HTTP `429` | Slack áp dụng rate limit | Tôn trọng `Retry-After`, retry có giới hạn |
| HTTP `5xx` hoặc lỗi mạng | Lỗi tạm thời | Backoff có jitter; kiểm tra khả năng request đã được xử lý trước khi gửi lại |
| File hoàn tất nhưng chưa được chia sẻ | Complete không có thông tin channel hoặc thao tác chia sẻ không thành công | Đọc trạng thái file và thực hiện bước chia sẻ phù hợp theo API/flow được hỗ trợ |

Không retry vô hạn lỗi scope, token, file ID hoặc quyền conversation. Với timeout ở bước complete, lưu trạng thái `COMPLETION_UNKNOWN` và đối soát trước khi gọi lại. Dùng một khóa nghiệp vụ như `incidentId + artifactType + version` để tránh tạo nhiều file trùng cho cùng một sự kiện.

## Kiểm thử quy trình upload và complete

Nên kiểm thử từng bước độc lập và toàn bộ luồng trong workspace thử nghiệm:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| File hợp lệ, kích thước đúng | Nhận `upload_url` và `file_id` |
| Kích thước gửi khác `length` đã khai báo | Upload bị từ chối hoặc validation nội bộ phát hiện trước khi gửi |
| Upload bytes thành công | HTTP upload trả kết quả thành công trước khi complete |
| Upload bytes thất bại | Không gọi `files.completeUploadExternal` |
| Complete có title | File hiển thị đúng title trong Slack |
| Complete có `channel_id` | File được chia sẻ tới đúng channel đã cấu hình |
| Complete có `thread_ts` | File được gắn vào đúng thread root trong channel đó |
| Bot thiếu `files:write` | Lời gọi Web API bị từ chối; không retry mù quáng |
| Bot không có quyền vào channel đích | Chia sẻ thất bại và route được báo lỗi quyền |
| Timeout ở bước complete | Tác vụ chuyển sang trạng thái cần đối soát, tránh tạo file trùng |
| Filename chứa ký tự điều khiển hoặc path | Validation từ chối hoặc chuẩn hóa an toàn |
| File có dữ liệu bí mật | Bộ lọc/kiểm tra dữ liệu chặn trước khi upload |

Unit test nên mock Web API client và HTTP upload transport để xác minh thứ tự ba bước, `length`, file ID, title, channel ID và root timestamp. Integration test xác nhận file xuất hiện trong Slack với tên hiển thị và vị trí chia sẻ đúng. Không dùng file chứa secret thật trong fixture kiểm thử.

## Nguyên tắc triển khai

- Thực hiện đúng thứ tự `files.getUploadURLExternal` → upload bytes → `files.completeUploadExternal`.
- Dùng `length` tính theo byte và gửi đúng nội dung file đã khai báo.
- Đặt title trong đối tượng file ở bước complete; không nhầm title với filename.
- Chỉ truyền `channel_id` và `thread_ts` khi muốn chia sẻ, và xác minh chúng thuộc cùng conversation context.
- Dùng scope `files:write`, token và membership phù hợp; không giả định upload URL thay thế OAuth cho Web API.
- Không log bot token, upload URL hoặc nội dung file nhạy cảm.
- Lưu trạng thái sau từng bước và đối soát trước khi retry thao tác complete có kết quả không xác định.
- Giới hạn kích thước, MIME type, filename và người nhận theo chính sách của ứng dụng.

`files.completeUploadExternal` hoàn tất file đã upload và có thể đặt title, thêm lời nhắn rồi chia sẻ tới channel hoặc thread. Khi ứng dụng Java/Spring quản lý đúng file ID, upload URL, timestamp gốc và trạng thái từng bước, việc gửi báo cáo hay hình ảnh vào Slack sẽ đáng tin cậy hơn và hạn chế file trùng hoặc chia sẻ nhầm người nhận.
