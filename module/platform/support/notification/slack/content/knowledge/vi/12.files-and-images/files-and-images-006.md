# `FilesUploadV2Request` trong Java Slack SDK và luồng upload tương ứng

## 1. Tổng quan về upload file lên Slack

Ứng dụng Java/Spring có thể gửi file như ảnh chụp màn hình, báo cáo, log đã làm sạch hoặc tài liệu runbook vào một Slack conversation. Với Java Slack SDK, lớp `FilesUploadV2Request` cung cấp cách khai báo dữ liệu upload và đích chia sẻ trong một request. SDK điều phối quy trình upload mới của Slack ở phía dưới.

Luồng upload hiện đại gồm ba giai đoạn:

1. Xin URL upload tạm thời và `file_id` từ Slack.
2. Gửi nội dung nhị phân của file đến URL upload được cấp.
3. Hoàn tất upload để Slack xử lý file và chia sẻ file vào channel hoặc thread nếu ứng dụng yêu cầu.

Java Slack SDK đóng gói các giai đoạn này trong `MethodsClient.filesUploadV2(...)`, nhận một `FilesUploadV2Request`. Nhờ vậy, ứng dụng không phải tự quản lý từng HTTP request ở luồng thông thường. Khi cần kiểm soát sâu hoặc tích hợp một transport riêng, có thể gọi trực tiếp các API `files.getUploadURLExternal` và `files.completeUploadExternal` theo đúng thứ tự.

Không dùng API `files.upload` cũ cho triển khai mới. Slack đã sunset API này vào ngày 12-11-2025; các ứng dụng cần dùng quy trình upload external hoặc wrapper V2 của SDK.

## 2. Các thành phần trong quy trình upload V2

| Thành phần | Vai trò |
|---|---|
| `FilesUploadV2Request` | Request Java mô tả file, tên file, metadata và nơi chia sẻ |
| `FilesUploadV2Request.UploadFile` | Mô tả từng file khi request chứa nhiều file |
| `files.getUploadURLExternal` | Cấp `upload_url` và `file_id` cho file |
| `upload_url` | URL tạm thời nhận dữ liệu file; không phải Slack Web API endpoint thông thường |
| `files.completeUploadExternal` | Hoàn tất upload và tùy chọn chia sẻ file vào conversation |
| `FilesUploadV2Response` | Kết quả tổng hợp sau khi SDK hoàn tất quy trình |
| `com.slack.api.model.File` | Metadata file Slack trả về, ví dụ ID, tên, tiêu đề và permalink |

Điểm cần nhớ là **upload dữ liệu** và **chia sẻ file** là hai bước riêng. Gửi byte đến upload URL mới chỉ chuyển dữ liệu lên vùng upload của Slack. Ứng dụng còn phải hoàn tất upload để Slack xử lý và có thể gắn file vào channel hoặc thread.

## 3. Chuẩn bị dependency và thông tin xác thực

Ứng dụng cần module `slack-api-client` của Java Slack SDK. Ví dụ Maven:

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>${slack.sdk.version}</version>
</dependency>
```

Quản lý `${slack.sdk.version}` trong dependency management của dự án và dùng phiên bản tương thích với Java runtime. Nếu dự án sử dụng nhiều module Slack SDK, nên giữ chúng cùng một phiên bản phát hành để tránh lệch model và client.

Upload file bằng bot token thường cần OAuth scope `files:write`. Bot cũng cần có quyền truy cập conversation đích theo chính sách Slack. Khi file được chia sẻ vào channel, thành viên có quyền xem channel có thể xem file theo quyền của conversation.

Token phải được lấy từ secret manager hoặc cấu hình bảo mật của môi trường chạy. Không hard-code token, không ghi token vào log và không đưa token vào URL upload tạm thời.

## 4. Những trường quan trọng của `FilesUploadV2Request`

Request hỗ trợ thông tin của một file hoặc danh sách file. Các thuộc tính thường gặp:

| Thuộc tính Java | Ý nghĩa |
|---|---|
| `file` | File nguồn dạng `java.io.File` cho trường hợp upload một file |
| `filename` | Tên file được gửi lên Slack; nên có phần mở rộng phù hợp với nội dung |
| `title` | Tiêu đề dễ đọc hiển thị trong Slack; có thể khác tên file |
| `altTxt` | Mô tả thay thế cho hình ảnh, hỗ trợ trình đọc màn hình |
| `snippetType` | Gợi ý kiểu cú pháp cho file dạng snippet, ví dụ `java` hoặc `python` khi phù hợp |
| `channel` | Channel ID nơi chia sẻ file trong trường hợp một đích |
| `channels` | Danh sách channel ID được SDK/API hỗ trợ cho trường hợp chia sẻ nhiều đích |
| `initialComment` | Nội dung lời nhắn đi kèm khi chia sẻ file |
| `threadTs` | Timestamp của message gốc nếu file được chia sẻ trong thread |
| `uploadFiles` | Danh sách `UploadFile` khi upload nhiều file trong một request |

Tên thuộc tính trong Java dùng camelCase; SDK ánh xạ sang tên trường API tương ứng như `thread_ts` và `initial_comment`. Hãy dùng channel ID, không dựa vào tên hiển thị của channel để định tuyến ổn định.

`filename` và `title` có mục đích khác nhau. `filename` là tên file thực tế, còn `title` là tiêu đề người đọc nhìn thấy trong Slack. Với ảnh, `altTxt` nên mô tả thông tin có ích của ảnh, không chỉ lặp lại tên file.

## 5. Upload một file bằng `FilesUploadV2Request`

Ví dụ sau gửi một file báo cáo vào channel vận hành. `MethodsClient` được tạo từ bot token; SDK xử lý các bước external upload ở phía dưới.

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.files.FilesUploadV2Response;
import com.slack.api.model.File;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

public class SlackFileUploader {
    private final MethodsClient methods;

    public SlackFileUploader(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public List<File> uploadReport(Path reportPath, String channelId)
            throws IOException, com.slack.api.methods.SlackApiException {
        java.io.File localFile = reportPath.toFile();

        if (!localFile.isFile() || !localFile.canRead()) {
            throw new IOException("Report file is not readable");
        }

        FilesUploadV2Response response = methods.filesUploadV2(request -> request
            .file(localFile)
            .filename(localFile.getName())
            .title("Báo cáo vận hành")
            .channel(channelId)
            .initialComment("Báo cáo đã được tạo tự động.")
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack file upload failed: " + response.getError()
            );
        }

        return response.getFiles();
    }
}
```

Đoạn mã dùng `java.io.File` cho file cục bộ và `com.slack.api.model.File` cho metadata trả về từ Slack. Đặt hai kiểu tên này rõ ràng giúp tránh nhầm lẫn khi import.

`response.isOk()` cần được kiểm tra trước khi sử dụng danh sách file. Với thành công, `response.getFiles()` trả về các đối tượng file đã hoàn tất. Ứng dụng có thể lấy `getId()`, `getName()`, `getTitle()` hoặc `getPermalink()` tùy nhu cầu; không ghi metadata nhạy cảm vào log.

## 6. Chia sẻ file vào thread

Nếu file là một phần của incident đã có message gốc, có thể chia sẻ file vào thread bằng `threadTs`. Giá trị này phải là `ts` của message gốc, không phải timestamp của reply mới nhất.

```java
FilesUploadV2Response response = methods.filesUploadV2(request -> request
    .file(screenshot.toFile())
    .filename("payment-error.png")
    .title("Ảnh chụp lỗi thanh toán")
    .altTxt("Ảnh chụp dashboard thể hiện tỷ lệ lỗi thanh toán tăng")
    .channel(channelId)
    .threadTs(rootTs)
    .initialComment("Ảnh chụp tại thời điểm phát hiện sự cố.")
);
```

File được chia sẻ trong ngữ cảnh thread. Điều này giúp người theo dõi incident xem tài liệu đính kèm cùng diễn biến xử lý. Nếu không truyền `threadTs`, file được chia sẻ như nội dung cấp cao nhất của channel theo request.

Không dùng một timestamp do ứng dụng tự tạo. Hãy lưu `rootTs` từ response `chat.postMessage` của message gốc và giữ nguyên chuỗi timestamp Slack.

## 7. Luồng external upload mà SDK thực hiện

`FilesUploadV2Request` là wrapper tiện dụng. Về mặt giao thức, SDK thực hiện các bước sau:

```mermaid
sequenceDiagram
    participant App as Java/Spring
    participant API as Slack Web API
    participant Store as Slack File Upload
    App->>API: files.getUploadURLExternal(filename, length)
    API-->>App: upload_url, file_id
    App->>Store: POST file bytes to upload_url
    Store-->>App: HTTP success
    App->>API: files.completeUploadExternal(file_id, title, channel, thread_ts)
    API-->>App: File metadata and completion result
```

### Bước 1: Xin URL upload

Ứng dụng gọi `files.getUploadURLExternal` với tên file và kích thước file tính bằng byte. Slack trả về `upload_url` và `file_id`.

Ví dụ request rút gọn:

```json
{
  "filename": "incident-report.pdf",
  "length": 245760
}
```

Ví dụ response:

```json
{
  "ok": true,
  "upload_url": "https://files.slack.com/upload/v1/temporary-value",
  "file_id": "F012ABCDEF"
}
```

`length` phải là kích thước thực của dữ liệu sẽ gửi, không phải số ký tự của tên file hay kích thước ước lượng. `upload_url` là URL tạm thời cho lần upload; hãy giữ nó trong bộ nhớ trong thời gian cần thiết, không ghi vào log hoặc tái sử dụng như URL công khai.

### Bước 2: Gửi nội dung file

Ứng dụng gửi nội dung nhị phân đến `upload_url` vừa nhận. Slack chấp nhận dữ liệu thô hoặc multipart form theo hướng dẫn của endpoint upload. Đây là request truyền file đến URL upload, không phải request JSON gọi một phương thức Web API.

Phản hồi HTTP thành công cho biết dữ liệu đã được tiếp nhận. Nó chưa thay thế bước hoàn tất upload. Không tự gửi bot token vào URL tạm thời; dùng URL và cách truyền dữ liệu Slack đã cấp.

### Bước 3: Hoàn tất và chia sẻ

Sau khi truyền dữ liệu, ứng dụng gọi `files.completeUploadExternal` với `file_id` và metadata cần thiết. Có thể truyền channel ID, lời nhắn ban đầu và `thread_ts` nếu chia sẻ vào thread.

Ví dụ payload khái niệm:

```json
{
  "files": [
    {
      "id": "F012ABCDEF",
      "title": "Báo cáo incident"
    }
  ],
  "channel_id": "C012ABCDEF",
  "initial_comment": "Báo cáo đã được đính kèm.",
  "thread_ts": "1733834700.000200"
}
```

Slack xử lý file bất đồng bộ. Theo quy trình API, ứng dụng không cần tự chờ một job xử lý file hoàn tất trước khi gọi `files.completeUploadExternal`; phương thức hoàn tất sẽ phối hợp với trạng thái xử lý. Nếu không gọi bước hoàn tất, upload và metadata liên quan sẽ bị hủy bỏ.

## 8. Khi nào gọi API thủ công thay vì dùng wrapper?

Trong đa số ứng dụng Spring, nên bắt đầu bằng `FilesUploadV2Request` vì SDK điều phối cả ba bước. Gọi API thủ công có thể phù hợp khi:

- Ứng dụng dùng một HTTP transport hoặc proxy upload riêng.
- File được truyền theo luồng (stream) từ một nguồn khác và cần kiểm soát bộ nhớ chặt chẽ.
- Cần đo thời gian riêng cho bước xin URL, truyền byte và hoàn tất.
- Muốn lưu trạng thái từng giai đoạn để khôi phục một workflow upload phức tạp.
- Có yêu cầu đặc biệt về xử lý nhiều file hoặc quản lý tiến trình upload.

Khi tự triển khai, phải lưu `file_id` và trạng thái từng giai đoạn. Không gọi `files.completeUploadExternal` trước khi dữ liệu được truyền thành công. Không bỏ qua bước hoàn tất. Với nhiều file, cần giữ đúng cặp `file_id` và title của từng file trong danh sách hoàn tất.

## 9. Upload nhiều file

SDK hỗ trợ mô tả nhiều file trong một `FilesUploadV2Request` bằng danh sách `uploadFiles`. Mỗi phần tử `FilesUploadV2Request.UploadFile` có thể khai báo file, filename, title và alt text.

Ví dụ tạo danh sách upload file:

```java
import com.slack.api.methods.request.files.FilesUploadV2Request;

import java.io.File;
import java.util.ArrayList;
import java.util.List;

List<FilesUploadV2Request.UploadFile> uploadFiles = new ArrayList<>();

uploadFiles.add(FilesUploadV2Request.UploadFile.builder()
    .file(new File("reports/summary.pdf"))
    .filename("summary.pdf")
    .title("Tóm tắt incident")
    .build());

uploadFiles.add(FilesUploadV2Request.UploadFile.builder()
    .file(new File("reports/latency.png"))
    .filename("latency.png")
    .title("Biểu đồ độ trễ")
    .altTxt("Biểu đồ độ trễ tăng trong khoảng thời gian xảy ra incident")
    .build());

FilesUploadV2Response response = methods.filesUploadV2(request -> request
    .uploadFiles(uploadFiles)
    .channel(channelId)
    .initialComment("Tài liệu bổ sung cho incident.")
);
```

Kiểm tra giới hạn file, tổng kích thước và quyền upload trước khi tạo request. Với nhiều file, ứng dụng cần xử lý trường hợp một phần dữ liệu không thể upload hoặc bước hoàn tất thất bại; không giả định tất cả file đều có metadata đầy đủ nếu request không thành công.

Nếu dùng một phiên bản SDK cũ, kiểm tra hỗ trợ của builder `UploadFile` và các bản sửa lỗi liên quan đến upload nhiều file. Nên dùng phiên bản Java Slack SDK tương thích mới và tham khảo Javadoc đúng phiên bản dự án.

## 10. Chọn channel, comment và thread

`FilesUploadV2Request` có thể chia sẻ file vào một channel đã xác định. Các quyết định cần làm rõ:

- **Channel:** file sẽ hiển thị cho thành viên có quyền truy cập conversation đó. Bot cần quyền gửi/chia sẻ phù hợp và phải truy cập được channel.
- **Initial comment:** lời nhắn giải thích file là gì và người nhận nên làm gì với nó.
- **Thread timestamp:** dùng khi file là tài liệu đính kèm cho một sự cố hoặc trao đổi đã có.
- **Audience:** file gửi vào channel Slack Connect có thể được thành viên từ tổ chức đối tác nhìn thấy; kiểm tra dữ liệu trước khi chia sẻ.

Nếu không chỉ định channel trong bước hoàn tất, file sẽ ở trạng thái riêng tư và không được chia sẻ vào channel. Việc có file ID hoặc upload thành công không đồng nghĩa file đã được đăng đến người nhận.

Tránh chia sẻ cùng một file vào channel rộng chỉ vì đó là channel mặc định. Đích nhận cần được lấy từ chính sách định tuyến đã được phê duyệt. Nếu tài liệu chứa log, ảnh màn hình hoặc dữ liệu khách hàng, hãy làm sạch và xác nhận audience trước khi upload.

## 11. `altTxt`, filename và title

Các metadata này giúp file dễ tìm và dễ tiếp cận:

| Trường | Khuyến nghị |
|---|---|
| `filename` | Giữ tên ngắn, có phần mở rộng chính xác; tránh tên chứa thông tin cá nhân hoặc bí mật |
| `title` | Mô tả nội dung cho người đọc, ví dụ `Ảnh dashboard tỷ lệ lỗi` |
| `altTxt` | Mô tả nội dung hoặc ý nghĩa của ảnh cho trình đọc màn hình; không chỉ ghi `image` |
| `snippetType` | Chỉ đặt khi file là snippet có kiểu cú pháp phù hợp |
| `initialComment` | Giải thích nguồn gốc, thời điểm hoặc mục đích của file |

Ví dụ, với ảnh chụp dashboard, `filename` có thể là `billing-error-rate.png`, `title` là `Tỷ lệ lỗi thanh toán`, và `altTxt` là `Biểu đồ thể hiện tỷ lệ lỗi thanh toán tăng vượt ngưỡng`. Không đưa tên khách hàng, email hoặc dữ liệu nhạy cảm vào metadata nếu không cần.

## 12. Scope và quyền truy cập file

Upload file bằng Slack Web API cần scope `files:write`. Ngoài scope, ứng dụng còn cần quyền truy cập conversation nơi chia sẻ. Các lỗi như `missing_scope`, `not_in_channel` hoặc `no_permission` cần được xử lý theo nguyên nhân tương ứng.

Một số lưu ý:

- `files:write` cho phép các thao tác upload/chia sẻ file; không cấp quyền đọc toàn bộ lịch sử channel.
- Bot cần có quyền truy cập channel đích theo yêu cầu của Slack.
- Chính sách workspace có thể hạn chế file upload, loại file hoặc kích thước file.
- File không chia sẻ vào channel sẽ không tự động hiển thị cho thành viên channel.
- File được chia sẻ vào Slack Connect có thể được người tham gia bên ngoài xem; kiểm tra audience và chính sách dữ liệu.
- Link hoặc permalink của file không cấp quyền cho người không được phép truy cập conversation.

Không cấp scope đọc history chỉ để upload file. Nếu ứng dụng chỉ gửi file vào channel đã biết, hãy dùng scope tối thiểu cho upload và quản lý đích gửi bằng cấu hình.

## 13. Bảo vệ file và thông tin nhạy cảm

File thường chứa nhiều dữ liệu hơn phần message mô tả. Trước khi upload, cần kiểm tra nội dung và metadata:

- Không upload log thô có access token, session cookie, mật khẩu hoặc khóa API.
- Che hoặc loại bỏ dữ liệu cá nhân, thông tin thanh toán và dữ liệu khách hàng không cần thiết.
- Kiểm tra ảnh chụp màn hình để tránh lộ tab trình duyệt, URL nội bộ, email hoặc thông tin đăng nhập.
- Xác minh loại file và kích thước theo chính sách workspace.
- Đặt tên file an toàn, tránh đưa bí mật hoặc thông tin cá nhân vào tên.
- Không ghi file bytes, upload URL hoặc token vào log.
- Xóa file tạm sau khi upload nếu ứng dụng tạo file trung gian và không cần giữ lại.

Upload URL tạm thời có thể được sử dụng để truyền dữ liệu đến Slack. Xem URL này như một credential ngắn hạn: không ghi vào log, không gửi cho người dùng cuối và không lưu trong database như permalink.

## 14. Xử lý lỗi, retry và tính nhất quán

Một upload V2 có nhiều giai đoạn nên lỗi có thể xảy ra trước, trong hoặc sau khi dữ liệu đã được truyền:

| Giai đoạn | Tình huống | Hướng xử lý |
|---|---|---|
| Xin upload URL | Token sai, thiếu scope, file type hoặc size không được phép | Sửa secret/quyền hoặc kiểm tra chính sách file; không retry vô hạn |
| Truyền dữ liệu | Timeout, kết nối đứt, HTTP response không thành công | Kiểm tra trạng thái transfer; nếu cần xin URL mới và upload lại theo trạng thái workflow |
| Hoàn tất upload | Channel không hợp lệ, bot không có quyền, lỗi API hoặc rate limit | Sửa đích/quyền hoặc tuân thủ `Retry-After`; giữ lại `file_id` để đối soát khi phù hợp |
| Đọc response | File đã hoàn tất nhưng ứng dụng không lưu được kết quả | Lưu trạng thái chưa xác định và đối soát trước khi khởi tạo upload mới |

Không retry mù quáng toàn bộ workflow sau timeout. Slack có thể đã nhận file hoặc đã hoàn tất chia sẻ dù ứng dụng chưa nhận được response. Gắn `event_id` hoặc `incident_id` nội bộ, lưu trạng thái các bước và đối soát file ID trước khi tạo upload mới.

Nếu Slack trả HTTP 429, tuân thủ `Retry-After`. Với lỗi xác thực hoặc quyền như `invalid_auth`, `missing_scope`, `not_in_channel`, hãy sửa cấu hình hoặc membership. Những lỗi này không được khắc phục bằng cách gửi lại request liên tục.

## 15. Kiểm thử upload trong Java/Spring

Kiểm thử lớp upload ở cả mức unit và integration:

1. File tồn tại, đọc được và kích thước lớn hơn 0.
2. `filename`, `title` và `altTxt` được ánh xạ đúng vào request.
3. Request có channel ID đúng theo route đã phê duyệt.
4. Khi gửi vào thread, `threadTs` là timestamp của message gốc.
5. Response `ok: false` được xử lý như lỗi, không trả về danh sách file rỗng như thành công.
6. Khi thành công, ứng dụng lưu `file_id` và metadata cần thiết.
7. Token, upload URL và file bytes không xuất hiện trong log.
8. File vượt giới hạn hoặc loại file bị chặn được từ chối trước khi upload nếu có thể.
9. Retry không tạo nhiều file hoặc nhiều comment trùng lặp.
10. File được chia sẻ đúng channel hoặc thread và người nhận đúng audience có thể truy cập.

Với integration test, dùng workspace và channel thử nghiệm, file vô hại và bot token có scope tối thiểu. Không thử upload log production hoặc file chứa dữ liệu khách hàng để kiểm tra quyền.

## 16. Ví dụ hoàn chỉnh: đính kèm ảnh vào incident thread

Giả sử `billing-api` phát hiện tỷ lệ lỗi tăng. Notification service đã gửi message gốc và lưu `channelId` cùng `rootTs`. Một worker tạo ảnh dashboard đã làm sạch rồi gọi `FilesUploadV2Request` với `file`, `filename`, `title`, `altTxt`, `channel` và `threadTs`.

SDK xin URL upload, chuyển dữ liệu file và hoàn tất upload vào đúng thread. Nếu thành công, ứng dụng lưu `file_id` và metadata file cùng incident. Các cập nhật tiếp theo có thể dẫn người xử lý đến file đã chia sẻ. Nếu thất bại ở bước hoàn tất, ứng dụng ghi nhận trạng thái cần đối soát thay vì tạo thêm một file mới ngay lập tức.

```mermaid
flowchart TD
    A[Incident da co message goc] --> B[Tao anh dashboard da lam sach]
    B --> C[Kiem tra file va audience]
    C --> D[FilesUploadV2Request]
    D --> E[files.getUploadURLExternal]
    E --> F[POST file bytes]
    F --> G[files.completeUploadExternal]
    G --> H[Chia se vao channel va thread]
    H --> I[Luu file ID va metadata]
```

## 17. Những lỗi thường gặp

- **Dùng `files.upload` cũ:** API đã sunset; chuyển sang `FilesUploadV2Request` hoặc external upload APIs.
- **Cho rằng gửi bytes là upload hoàn tất:** cần gọi bước complete; nếu bỏ qua, file sẽ bị hủy.
- **Không truyền `length` chính xác khi tự gọi upload URL:** Slack cần kích thước file tính theo byte.
- **Nhầm upload URL với Web API token:** URL tạm thời dùng cho truyền file; không gửi bot token vào URL đó.
- **Upload thành công nhưng không chia sẻ channel:** cần chỉ định channel trong bước hoàn tất.
- **Gửi file vào sai thread:** dùng `threadTs` của message gốc.
- **Không kiểm tra `response.isOk()`:** có thể sử dụng kết quả upload thất bại như thể thành công.
- **Đặt tên file hoặc alt text không rõ nghĩa:** người nhận khó tìm và người dùng trình đọc màn hình thiếu ngữ cảnh.
- **Đưa file nhạy cảm vào Slack Connect:** thành viên bên ngoài có quyền xem channel có thể xem file.
- **Retry toàn bộ upload sau timeout:** có thể tạo file trùng; cần lưu trạng thái và đối soát.
- **Ghi upload URL hoặc token vào log:** làm lộ thông tin xác thực hoặc URL tạm thời.

## 18. Tài liệu tham khảo

- [Slack: Working with files](https://docs.slack.dev/messaging/working-with-files/)
- [Slack API: `files.getUploadURLExternal`](https://docs.slack.dev/reference/methods/files.getUploadURLExternal/)
- [Slack API: `files.completeUploadExternal`](https://docs.slack.dev/reference/methods/files.completeUploadExternal/)
- [Slack changelog: chuyển từ `files.upload` sang external upload](https://docs.slack.dev/changelog/2024-04-a-better-way-to-upload-files-is-here-to-stay/)
- [Java Slack SDK: `FilesUploadV2Request` Javadoc](https://javadoc.io/doc/com.slack.api/slack-api-client/latest/com/slack/api/methods/request/files/FilesUploadV2Request.html)
