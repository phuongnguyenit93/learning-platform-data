# `track`, `kind`, `srclang`, `label` và phụ đề văn bản

Một video hướng dẫn có thể phát hình ảnh và âm thanh bình thường nhưng vẫn gây khó khăn cho người không nghe rõ lời thoại, người đang ở môi trường cần tắt tiếng hoặc người muốn đọc bản dịch. HTML cung cấp phần tử `<track>` để liên kết **dữ liệu văn bản có mốc thời gian** với nội dung `<video>` hoặc `<audio>`. Khi được cung cấp đúng cách, trình duyệt có thể hiển thị phụ đề, chú thích âm thanh hoặc khai thác các loại *text track* khác.

Bài này thuộc chương **Âm thanh và video** của học phần **WEB_HTML**. Bạn sẽ phân biệt vai trò của `track`, `kind`, `srclang`, `label` và `default`; viết tệp WebVTT; kiểm tra việc đồng bộ và khả năng tiếp cận; đồng thời bổ sung nội dung dự phòng để trang vẫn có ích khi video, âm thanh hoặc tệp phụ đề tải chậm hoặc bị lỗi.

Mục tiêu là **viết HTML có ngữ nghĩa, dễ tiếp cận và có khả năng chịu lỗi**, không chỉ làm cho dòng chữ xuất hiện phía dưới video.

## 1. Text track khác gì âm thanh và hình ảnh?

Một trang có thể cung cấp nội dung đa phương tiện ở nhiều tầng:

- **Tệp video/âm thanh**: chứa hình, lời nói, nhạc và âm thanh, ví dụ `lesson.mp4`.
- **Phần tử phát phương tiện**: `<video>` và `<audio>` tạo khu vực phát với điều khiển khi có `controls`.
- **Text track**: các đoạn văn bản gắn với khoảng thời gian của phương tiện, thường lưu trong tệp `.vtt`.
- **Bản ghi lời nói (*transcript*)**: nội dung văn bản đọc độc lập, thường nằm ngay trên trang hoặc có liên kết riêng.

Ví dụ ý tưởng:

```text
video/lesson.mp4 ──────┐
                       ├── <video controls> → trình duyệt phát nội dung
captions/vi.vtt ───────┤                    → chú thích theo thời gian
subtitles/en.vtt ──────┘                    → bản dịch theo thời gian

Transcript HTML ──────────→ người dùng có thể đọc cả khi video không tải
```

**Phụ đề đồng bộ và transcript không phải cùng một thứ**. Phụ đề gắn với những thời điểm cụ thể khi video phát; transcript là bản văn độc lập, dễ đọc, tìm kiếm hoặc tham khảo mà không cần mở trình phát. Nhiều bài học cần cả hai.

## 2. Cấu trúc `<track>` và các thuộc tính

Dạng thường gặp:

```html
<video controls>
  <source src="/media/bai-hoc.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/phu-de-vi.vtt"
    srclang="vi"
    label="Tiếng Việt (có âm thanh)"
    default>
</video>
```

Bảng ý nghĩa:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `<track>` | Liên kết tệp văn bản đồng bộ thời gian với phần tử media cha | `<track ...>` |
| `src` | URL tệp text track, thường là WebVTT | `src="/media/phu-de-vi.vtt"` |
| `kind` | Loại thông tin của text track | `kind="captions"` |
| `srclang` | Mã ngôn ngữ của **văn bản trong track** | `srclang="vi"` |
| `label` | Tên dễ nhận biết của track trong giao diện chọn phụ đề | `label="Tiếng Việt (có âm thanh)"` |
| `default` | Đánh dấu track được ưu tiên bật mặc định theo quy tắc lựa chọn của trình duyệt | `default` |

Điểm cần nhớ:

1. `<track>` là phần tử **rỗng** (*void element*), không có nội dung con và không viết thẻ đóng `</track>`.
2. Đặt `track` trong `video` hoặc `audio`. Nó không dùng để đưa đoạn văn bản trực tiếp vào trang như `p`.
3. Tệp `.vtt` chứa dữ liệu được tải riêng. Viết `track` trong HTML **không tạo ra tệp phụ đề**, cũng không tự tạo nội dung hay dịch lời thoại.
4. Với tệp ở miền khác, việc tải còn phụ thuộc cấu hình mạng, chính sách cùng nguồn/CORS và cách khai báo media; cần kiểm tra tài nguyên thật trong trình duyệt.

### Ví dụ có hai ngôn ngữ

Giả sử lời nói gốc của video là tiếng Việt. Ta có một track chú thích tiếng Việt và một track dịch lời thoại sang tiếng Anh:

```html
<video controls width="720">
  <source src="/media/gioi-thieu-html.mp4" type="video/mp4">

  <track
    kind="captions"
    src="/media/gioi-thieu-vi.vtt"
    srclang="vi"
    label="Tiếng Việt (có âm thanh)"
    default>

  <track
    kind="subtitles"
    src="/media/gioi-thieu-en.vtt"
    srclang="en"
    label="English">
</video>
```

Người dùng có thể chọn văn bản phù hợp trong điều khiển phụ đề **nếu trình duyệt/trình phát hỗ trợ và các tệp tải thành công**. Việc lựa chọn mặc định thực tế còn có thể chịu ảnh hưởng của thiết lập ngôn ngữ và sở thích trợ năng của người dùng.

## 3. `kind`: không phải track nào cũng là phụ đề hội thoại

Thuộc tính `kind` phân loại nội dung của text track. Các giá trị chính:

| `kind` | Ý nghĩa | Tình huống |
| --- | --- | --- |
| `subtitles` | Bản chép hoặc bản dịch lời thoại dùng để hiểu phần lời nói; thông thường không mô tả đầy đủ âm thanh phi lời nói | Dịch lời giảng tiếng Việt sang tiếng Anh |
| `captions` | Bản chép lời thoại **kèm thông tin âm thanh quan trọng** cho người không nghe hoặc nghe không rõ | “[Tiếng chuông]”, chỉ rõ người đang nói, lời thoại |
| `descriptions` | Mô tả bằng văn bản về thông tin thị giác quan trọng, có thể dành cho công nghệ đọc thành tiếng hỗ trợ | “Người hướng dẫn chọn nút Lưu trên góc phải” |
| `chapters` | Tên các phân đoạn theo thời gian để điều hướng nội dung | “Giới thiệu”, “Ví dụ”, “Thực hành” |
| `metadata` | Dữ liệu gắn mốc thời gian để chương trình xử lý, không dành để hiển thị như phụ đề thông thường | ID trang trình chiếu tương ứng với đoạn video |

Nếu bỏ `kind`, loại mặc định của `track` là `subtitles`. Tuy nhiên, khi giảng dạy hoặc bảo trì, **nên viết `kind` tường minh** để đồng nghiệp hiểu mục đích của từng track.

### 3.1. Phân biệt `subtitles` và `captions`

Ví dụ video có lời: “Hãy nhấn Lưu” và sau đó phát tiếng chuông xác nhận.

Một track `subtitles` có thể chỉ ghi:

```text
Hãy nhấn Lưu.
```

Track `captions` cần bao gồm nội dung âm thanh thiết yếu:

```text
Người hướng dẫn: Hãy nhấn Lưu.
[Tiếng chuông xác nhận]
```

`captions` đặc biệt quan trọng với người điếc hoặc khiếm thính vì âm thanh phi lời nói có thể mang thông tin về trạng thái hoặc hành động. Không phải mọi tiếng nền đều cần chép lại; hãy đưa vào **âm thanh giúp hiểu nội dung**, như tiếng cảnh báo, tiếng cửa mở quan trọng hoặc việc đổi người nói mà hình ảnh không làm rõ.

Trong thực tế, một số trình phát gọi chung cả hai là “phụ đề”. Khi viết HTML, hãy phân loại theo **nội dung thực sự của track**, không chỉ tên mà giao diện dùng.

### 3.2. `descriptions` không tự thay thế lời thuyết minh âm thanh

`kind="descriptions"` dành cho văn bản mô tả những điều chỉ có ở hình ảnh, chẳng hạn một biểu đồ mới xuất hiện hoặc người hướng dẫn kéo thả một khối. Cách phát mô tả bằng giọng nói từ text track có **mức hỗ trợ không đồng đều** giữa trình duyệt và công nghệ hỗ trợ.

Nếu người dùng cần nghe mô tả hình ảnh để hiểu video, đôi khi phải cung cấp **phiên bản video có mô tả âm thanh** hoặc cách trình bày khác được kiểm tra thực tế. Không nên cho rằng chỉ cần một track `descriptions` là mọi thiết bị sẽ phát lời mô tả.

### 3.3. `chapters` và `metadata` không phải phụ đề

`chapters` có thể đánh dấu các khoảng:

- 00:00–00:45: Giới thiệu
- 00:45–02:30: Cấu trúc HTML
- 02:30–04:00: Bài tập

Một trình phát có hỗ trợ có thể đưa các mốc này vào giao diện điều hướng chương. Tuy nhiên, **không phải mọi trình duyệt đều hiển thị mục lục chương** từ `track kind="chapters"`. Có thể bổ sung danh sách các mốc thời gian trong HTML, giúp người đọc biết nội dung video ngay cả khi điều khiển chương không xuất hiện.

`metadata` thường dành cho ứng dụng đọc cue bằng JavaScript để đồng bộ trình chiếu, làm nổi bật từ hoặc liên kết theo thời gian. Nó không phải cách tạo phụ đề hiển thị cho người dùng.

## 4. `srclang`: ngôn ngữ của văn bản track

Thuộc tính `srclang` chứa thẻ ngôn ngữ theo quy ước BCP 47, ví dụ:

```html
<track
  kind="subtitles"
  src="/subtitles/en.vtt"
  srclang="en"
  label="English">
```

Một số ví dụ:

| Giá trị | Cách hiểu |
| --- | --- |
| `vi` | Tiếng Việt |
| `en` | Tiếng Anh |
| `fr` | Tiếng Pháp |
| `vi-VN` | Tiếng Việt với phân biệt vùng Việt Nam khi cần |
| `en-US` | Tiếng Anh với phân biệt vùng Hoa Kỳ khi cần |

### Những lỗi thường gặp

**Lỗi 1: nhầm ngôn ngữ track với ngôn ngữ trang.** Trang có `<html lang="vi">` nhưng track tiếng Anh cần `srclang="en"`, vì nội dung trong tệp WebVTT là tiếng Anh.

**Lỗi 2: nhầm ngôn ngữ gốc của tiếng nói với ngôn ngữ phụ đề.** Video nói tiếng Việt nhưng dịch sang tiếng Anh thì track dịch mang `srclang="en"`, không phải `vi`.

**Lỗi 3: dùng tên hiển thị làm mã.** `srclang="Tiếng Việt"` không phải thẻ ngôn ngữ phù hợp. Viết `srclang="vi"` và cung cấp tên dễ đọc ở `label`.

**Lỗi 4: không chỉ ra ngôn ngữ cho `kind="subtitles"`.** Với track `subtitles`, `srclang` phải được cung cấp. Với các loại track có nội dung ngôn ngữ, khai báo mã chính xác cũng giúp trình duyệt và người dùng hiểu lựa chọn.

Một track chỉ chứa âm thanh phi lời nói hoặc các ký hiệu đặc biệt vẫn cần được thiết kế theo mục đích; đừng gán mã ngôn ngữ bừa để bỏ qua yêu cầu dữ liệu.

## 5. `label`: tên người dùng nhìn thấy khi chọn track

`label` là tên track để phân biệt các lựa chọn:

```html
<track
  kind="captions"
  src="/media/captions-vi.vtt"
  srclang="vi"
  label="Tiếng Việt (phụ đề cho người khiếm thính)">

<track
  kind="subtitles"
  src="/media/subtitles-en.vtt"
  srclang="en"
  label="English subtitles">
```

Các tên nên:

- **Dễ hiểu, ngắn gọn**, phản ánh ngôn ngữ và loại nội dung khi có nhiều lựa chọn.
- **Khác nhau** khi người dùng cần phân biệt các track cùng ngôn ngữ, chẳng hạn “Tiếng Việt – lời thoại” và “Tiếng Việt – có mô tả âm thanh”.
- **Trung thực** với tệp tương ứng. Không đặt `label="English"` nếu `src` chứa nội dung tiếng Việt.
- Không dựa vào tên tệp như `vi-02-final.vtt` để giải thích lựa chọn.

Trong một số trình phát, tên hiển thị cuối cùng có thể phụ thuộc giao diện, API, ngôn ngữ hệ thống hoặc thiết lập người dùng. `label` nên được cung cấp rõ ràng nhưng **không bảo đảm mọi trình phát sẽ vẽ menu giống nhau**.

### Đừng dùng `label` để thay `srclang`

Hai thuộc tính có vai trò khác nhau:

```html
<!-- Đúng: mã ngôn ngữ và tên hiển thị bổ sung cho nhau. -->
<track
  kind="subtitles"
  src="/media/en.vtt"
  srclang="en"
  label="English">
```

`label` không thay thế việc khai báo `srclang`; `srclang` cũng không phải tên thân thiện thay thế cho `label` nếu trang có nhiều track cần phân biệt.

## 6. `default` và hành vi chọn phụ đề

`default` là thuộc tính boolean: **chỉ cần có mặt là được coi là bật giá trị true** trong cú pháp HTML.

```html
<track
  kind="captions"
  src="/media/vi.vtt"
  srclang="vi"
  label="Tiếng Việt (có âm thanh)"
  default>
```

Không nên viết `default="false"` để biểu thị “không bật” vì trong HTML, **sự hiện diện** của thuộc tính boolean mới là điều quyết định. Muốn không đánh dấu mặc định, hãy bỏ hẳn `default`.

Cần phân biệt:

- `default` cho biết track được ưu tiên bật theo quy tắc chọn của trình duyệt.
- Người dùng có thể có **thiết lập phụ đề/trợ năng/ngôn ngữ riêng** được trình duyệt ưu tiên.
- Không có tệp `.vtt` hợp lệ hoặc tệp không tải được thì `default` cũng không tạo được lời phụ đề.
- **Tránh khai báo nhiều track mặc định xung đột** trong cùng nhóm caption/subtitle. Nên chọn một track mặc định phù hợp, rồi cho phép người dùng đổi hoặc tắt theo khả năng của trình phát.

Ví dụ không nên thiết kế:

```html
<!-- Không nên đánh dấu hai bản dịch cạnh tranh cùng là mặc định. -->
<track kind="subtitles" src="/vtt/vi.vtt"
       srclang="vi" label="Tiếng Việt" default>
<track kind="subtitles" src="/vtt/en.vtt"
       srclang="en" label="English" default>
```

Chọn một mặc định nhất quán và kiểm tra giao diện thực tế.

## 7. WebVTT: tệp văn bản có mốc thời gian

Định dạng phổ biến dùng với `track` là **WebVTT** (*Web Video Text Tracks*), thường có đuôi `.vtt`. Đây là văn bản được phân chia thành các **cue**: mỗi cue chứa khoảng thời gian và nội dung hiển thị khi phương tiện phát đến khoảng đó.

### 7.1. Cấu trúc cơ bản

Ví dụ tệp `/media/gioi-thieu-vi.vtt`:

```vtt
WEBVTT

00:00:00.000 --> 00:00:02.500
[Nhạc mở đầu]

00:00:02.500 --> 00:00:06.000
Người hướng dẫn: Xin chào!
Hôm nay chúng ta học về HTML.

00:00:06.000 --> 00:00:08.200
[Tiếng chuông báo hoàn tất]
```

Ý nghĩa:

1. Dòng đầu **`WEBVTT`** nhận diện định dạng tệp.
2. Sau dòng đầu là dòng trống để tách phần đầu và các cue.
3. Mỗi cue có **thời điểm bắt đầu**, dấu `-->` và **thời điểm kết thúc**.
4. Sau dòng thời gian là văn bản được hiển thị trong khoảng đó.
5. Các cue được ngăn cách bằng một dòng trống.
6. Mốc thời gian ví dụ dùng dạng `giờ:phút:giây.mili-giây`. Dấu phần thập phân là **dấu chấm**, không phải dấu phẩy như trong nhiều tệp SubRip/SRT.

Tệp `.vtt` phải được lưu bằng **UTF-8** để tiếng Việt có dấu được giữ đúng. Khi phục vụ qua HTTP, máy chủ nên dùng kiểu nội dung thích hợp, điển hình `Content-Type: text/vtt`.

### 7.2. Quy tắc thời gian

Xét cue:

```vtt
00:00:10.000 --> 00:00:13.500
Mở bảng điều khiển.
```

Văn bản này tương ứng khoảng **10,0 giây đến 13,5 giây**. Nếu dùng sai thời điểm, phụ đề có thể hiện trước khi người nói phát âm hoặc xuất hiện quá lâu.

Một số nguyên tắc:

- Thời gian kết thúc phải **lớn hơn** thời gian bắt đầu.
- Mốc phải phù hợp với **timeline của nội dung media** đang phát, không phải thời điểm trang HTML được tải.
- Tránh các cue nối nhau quá sát khiến người đọc không có thời gian nhận biết hoặc đọc hết câu.
- Khi nhiều người cùng nói, có thể cần cue chồng thời gian và kỹ thuật trình bày phù hợp; phải kiểm tra kết quả ở trình phát thực.
- Khi biên tập thay video (cắt đầu, chèn đoạn, đổi tốc độ), cần kiểm tra lại toàn bộ thời gian phụ đề.

### 7.3. Mỗi cue có thể có định danh riêng

Một cue có thể có dòng ID trước dòng thời gian:

```vtt
WEBVTT

intro-01
00:00:00.000 --> 00:00:03.000
Chào mừng bạn đến với bài học.

intro-02
00:00:03.000 --> 00:00:05.000
Chúng ta sẽ tạo một trang HTML.
```

ID cue là tùy chọn trong WebVTT; không phải số thứ tự bắt buộc như nhiều tệp `.srt`. Nếu không cần nhận diện từng cue bằng chương trình, có thể bỏ ID.

### 7.4. Không nhầm WebVTT với SRT

Dù hai định dạng đều chứa mốc thời gian và lời thoại, chúng có cú pháp khác nhau.

Ví dụ SRT thường dùng dấu phẩy cho mili-giây:

```text
1
00:00:01,000 --> 00:00:03,000
Xin chào.
```

WebVTT cần dấu đầu `WEBVTT` và thường dùng dấu chấm:

```vtt
WEBVTT

00:00:01.000 --> 00:00:03.000
Xin chào.
```

Không chỉ đổi đuôi `.srt` thành `.vtt` rồi cho rằng tệp sẽ hợp lệ. Cần **chuyển đổi cấu trúc và thời gian** đúng định dạng.

## 8. Ví dụ hoàn chỉnh: video tiếng Việt có caption và phụ đề tiếng Anh

Giả sử bạn có ba tài nguyên đã được tạo và kiểm tra:

- `/media/html-co-ban.mp4`: video nói tiếng Việt, thời lượng đủ cho các cue minh họa.
- `/media/html-co-ban-vi.vtt`: chú thích tiếng Việt có lời thoại và âm thanh quan trọng.
- `/media/html-co-ban-en.vtt`: bản dịch tiếng Anh.

### 8.1. HTML của trang

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Giới thiệu HTML qua video | WEB_HTML</title>
  <meta
    name="description"
    content="Video giới thiệu HTML kèm chú thích tiếng Việt và phụ đề tiếng Anh.">
  <style>
    video {
      display: block;
      max-width: 100%;
      height: auto;
    }
  </style>
</head>
<body>
  <main>
    <h1>Giới thiệu HTML qua video</h1>
    <p>
      Chọn phụ đề trong điều khiển của trình phát.
      Bạn cũng có thể đọc bản chép nội dung bên dưới.
    </p>

    <video controls preload="metadata" width="720">
      <source
        src="/media/html-co-ban.mp4"
        type="video/mp4">

      <track
        kind="captions"
        src="/media/html-co-ban-vi.vtt"
        srclang="vi"
        label="Tiếng Việt (có âm thanh)"
        default>

      <track
        kind="subtitles"
        src="/media/html-co-ban-en.vtt"
        srclang="en"
        label="English">

      Trình duyệt không hỗ trợ phần tử video.
    </video>

    <section aria-labelledby="transcript-title">
      <h2 id="transcript-title">Bản chép nội dung</h2>
      <p>[Nhạc mở đầu]</p>
      <p>
        Người hướng dẫn: Xin chào! Hôm nay chúng ta học về HTML.
      </p>
      <p>[Tiếng chuông báo hoàn tất]</p>
    </section>

    <p>
      <a href="/bai-hoc/html">Đọc bài học HTML dạng văn bản</a>.
    </p>
  </main>
</body>
</html>
```

**Đây là ví dụ học tập**: các URL, tệp video, phụ đề và đường dẫn bài học không được tạo kèm theo bài Markdown này. Nếu dùng mã để triển khai, phải cung cấp tài nguyên thật và đồng bộ nội dung của chúng.

### 8.2. Nội dung `html-co-ban-vi.vtt`

```vtt
WEBVTT

00:00:00.000 --> 00:00:02.500
[Nhạc mở đầu]

00:00:02.500 --> 00:00:06.000
Người hướng dẫn: Xin chào!
Hôm nay chúng ta học về HTML.

00:00:06.000 --> 00:00:08.200
[Tiếng chuông báo hoàn tất]
```

Vì đây là `kind="captions"`, nội dung bao gồm cả âm thanh quan trọng ngoài lời nói.

### 8.3. Nội dung `html-co-ban-en.vtt`

```vtt
WEBVTT

00:00:02.500 --> 00:00:06.000
Hello! Today we are learning about HTML.
```

Tệp tiếng Anh dịch lời thoại chính; trong ví dụ nó không cố cung cấp đầy đủ mọi âm thanh như track captions tiếng Việt. Vì nội dung viết bằng tiếng Anh, `srclang="en"` là phù hợp dù trang và video gốc dùng tiếng Việt.

### 8.4. Khi thiếu tài nguyên, người dùng còn gì?

- Nếu **CSS lỗi**, phần tử video, danh sách track và transcript vẫn có mặt trong HTML; bố cục có thể khác nhưng nội dung văn bản vẫn đọc được.
- Nếu **JavaScript không chạy**, thuộc tính `controls` vẫn cho phép điều khiển phát cơ bản khi trình duyệt hỗ trợ media; track chuẩn có thể hoạt động mà không cần script tùy chỉnh.
- Nếu **tệp WebVTT không tải**, video có thể vẫn phát nhưng người dùng cần phụ đề sẽ thiếu thông tin đồng bộ. Transcript và liên kết bài học là phương án hỗ trợ, **không làm cho video tự có phụ đề**.
- Nếu **video không tải hoặc codec không được hỗ trợ**, transcript và bài học dạng văn bản vẫn có ích. Văn bản bên trong `video` chỉ là fallback cho môi trường không hỗ trợ phần tử; **không nên dựa vào nó làm thông báo duy nhất cho mọi lỗi mạng hoặc lỗi codec**.

Thiết kế này phân biệt **khả năng xem media** với **khả năng tiếp nhận kiến thức**. Nội dung cơ bản cần có đường đi khác khi media không dùng được.

## 9. Transcript, captions và mô tả hình ảnh nên phối hợp ra sao?

Một video hướng dẫn HTML có thể gồm lời nói, thao tác chuột và những ký hiệu xuất hiện trên màn hình. Mỗi cách tiếp cận giải quyết một phần nhu cầu:

| Nhu cầu người dùng | Giải pháp chính | Lưu ý |
| --- | --- | --- |
| Không nghe hoặc khó nghe âm thanh | `captions` đồng bộ thời gian | Ghi cả lời thoại và âm thanh quan trọng |
| Muốn hiểu lời nói bằng ngôn ngữ khác | `subtitles` theo ngôn ngữ dịch | Có bản dịch chính xác và mã `srclang` phù hợp |
| Muốn đọc nhanh, tìm kiếm hoặc học khi không thể phát video | Transcript và bài viết HTML | Dễ điều hướng bằng heading và liên kết; có thể cung cấp mô tả phần hình ảnh quan trọng |
| Không nhìn thấy thao tác hoặc biểu đồ trên video | Mô tả âm thanh hoặc mô tả văn bản thích hợp | Track `descriptions` có hỗ trợ hạn chế; cần kiểm tra giải pháp đầu ra thực sự |
| Muốn đến thẳng một chương | Track `chapters` và/hoặc mục lục với thời gian | Giao diện chương phụ thuộc trình phát |

**Chỉ có transcript không tự đáp ứng nhu cầu phụ đề đồng bộ cho mọi loại video**. Người xem cần văn bản xuất hiện đúng lúc hình ảnh và lời nói diễn ra có thể cần captions/subtitles. Ngược lại, track phụ đề ngắn không thay thế được một bản hướng dẫn bằng chữ với các bước, mã ví dụ và hình minh họa có mô tả.

### Viết transcript sao cho hữu ích

- Dùng `h2` đặt tên phần bản chép.
- Chia đoạn theo nội dung, phân biệt người nói khi có nhiều người.
- Ghi thông tin âm thanh và hình ảnh **cần thiết để hiểu ý**, tránh ghi chi tiết không liên quan.
- Có thể bổ sung dấu thời gian cho những đoạn lớn nếu người học muốn quay lại video.
- Đưa liên kết/đường dẫn quan trọng vào HTML dạng `a href` thật, thay vì chỉ cho hiện URL trong một khung hình.
- Với video hướng dẫn thao tác phần mềm, mô tả được **động tác cần làm** và kết quả mong đợi, không chỉ chép nguyên lời thuyết minh.

## 10. Kiểm tra tính hợp lệ và chất lượng phụ đề

Đánh giá phụ đề gồm hai tầng: **tệp hợp lệ** và **nội dung thực sự sử dụng được**.

### 10.1. Kiểm tra dữ liệu WebVTT

Hãy xác nhận:

1. Tệp bắt đầu bằng `WEBVTT` ở đúng vị trí.
2. Các cue có thời gian bắt đầu/kết thúc hợp lệ, dùng dấu `-->` và dấu chấm cho phần mili-giây.
3. Cue có văn bản không rỗng khi cần công bố lời thoại hoặc âm thanh.
4. Văn bản tiếng Việt hiển thị đúng dấu, tệp lưu UTF-8.
5. Mốc thời gian được căn với **phiên bản video cuối cùng**, không phải bản trước khi biên tập.
6. Các cue không che khuất thông tin quan trọng của hình trong cách trình bày thực tế, khi có khả năng điều chỉnh vị trí và kiểu chữ.

### 10.2. Kiểm tra bằng tai, mắt và ngữ cảnh

Một tệp WebVTT có thể hợp lệ nhưng vẫn không hữu ích: chữ xuất hiện trễ ba giây, tên người nói bị sai, cụm từ bị chia khó đọc hoặc bỏ tiếng còi báo nguy hiểm.

Dùng một đoạn video thật để kiểm tra:

- Nghe lời thoại đồng thời nhìn caption: chữ có đúng thời điểm không?
- Tắt tiếng và xem caption: thông tin cần hiểu có bị thiếu không?
- Đổi từ caption sang subtitle: bản dịch có nhất quán, `label` có đúng không?
- Phóng to hoặc xem trên điện thoại: chữ có bị che bởi điều khiển trình phát hoặc tràn khung không?
- Thử các thiết lập hiển thị phụ đề của hệ điều hành/trình duyệt nếu người dùng có nhu cầu tùy chỉnh.
- Đọc transcript mà không xem video: có hiểu được mục tiêu và các bước chính không?

### 10.3. Không tự thêm văn bản quan trọng vào video rồi bỏ captions

Văn bản được vẽ sẵn lên hình (*burned-in subtitles*) có thể nhìn thấy khi phát, nhưng người dùng thường **không thể tắt, đổi ngôn ngữ hoặc tùy chỉnh theo nhu cầu** như với text track chuẩn. Nếu dùng phương án đó, cần xem xét yêu cầu tiếp cận thực tế và không tự cho rằng nó thay thế mọi dạng track có thể chọn.

## 11. Kiểm tra trong DevTools và JavaScript

### 11.1. Kiểm tra HTML và tải tài nguyên

Trong trình duyệt:

1. Mở **View Page Source** để xem `video`, `source` và `track` trong HTML đầu vào.
2. Mở **DevTools → Elements** để kiểm tra thuộc tính sau khi trình duyệt phân tích.
3. Trong tab **Network**, lọc theo `.vtt` để kiểm tra phản hồi thành công, URL, trạng thái HTTP và nội dung thực tế. Một số trình duyệt chỉ yêu cầu tệp track khi nó được chọn/kích hoạt; hãy bật track phù hợp trước khi kết luận không có yêu cầu mạng.
4. Kiểm tra mã hóa, kiểu nội dung `text/vtt` và nếu tải khác miền thì chính sách CORS.
5. Mở trình phát, thử chọn từng track và quan sát cue đúng thời gian.

### 11.2. Đọc danh sách track bằng Console

Ví dụ mã kiểm tra:

```js
const video = document.querySelector("video");

if (video) {
  const trackElements = [...video.querySelectorAll("track")];

  console.table(
    trackElements.map((track) => ({
      kind: track.kind,
      srclang: track.srclang,
      label: track.label,
      source: track.getAttribute("src"),
      isDefault: track.default
    }))
  );

  console.log("Text tracks:", video.textTracks.length);
}
```

`HTMLTrackElement` cho phép đọc thuộc tính khai báo của các `track`. `video.textTracks` là tập các đối tượng `TextTrack` do trình duyệt quản lý; bạn có thể quan sát `mode`, ví dụ `disabled`, `hidden` hoặc `showing`.

### 11.3. Thử chọn track bằng API khi cần

Nếu đang phát triển trình phát tùy chỉnh, có thể thử:

```js
const video = document.querySelector("video");

if (video) {
  for (const track of video.textTracks) {
    track.mode =
      track.kind === "captions" && track.language === "vi"
        ? "showing"
        : "disabled";
  }
}
```

Ý nghĩa:

- `disabled`: track không hoạt động theo chế độ hiển thị bình thường.
- `hidden`: track được kích hoạt nhưng cue không được trình duyệt vẽ như phụ đề; hữu ích trong một số trường hợp xử lý dữ liệu.
- `showing`: track được dùng ở chế độ hiển thị nếu loại track và trình duyệt hỗ trợ.

**Đây là đoạn thử nghiệm**, không phải yêu cầu bắt buộc để phụ đề hoạt động. Với trang thông thường, ưu tiên trình phát mặc định cùng `controls`; đừng tự ghi đè lựa chọn phụ đề mà người dùng đã đặt. Nếu xây dựng UI riêng, phải cung cấp điều khiển bàn phím, tên rõ ràng, trạng thái đang chọn và khả năng tắt/đổi phụ đề.

### 11.4. Tệp có mặt trong DOM chưa chắc đã tải thành công

`document.querySelector("track")` trả về phần tử nếu HTML có khai báo, nhưng **không xác nhận URL WebVTT có tồn tại**, nội dung đã được phân tích hoặc cue đang được hiển thị. Để xác nhận đầy đủ, cần kết hợp Network, sự kiện/tình trạng tải, thử phát và kiểm tra nội dung thực tế.

## 12. Những lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể có | Hướng xử lý |
| --- | --- | --- |
| Không thấy tùy chọn phụ đề | Thiếu `controls`, trình phát không hỗ trợ hoặc track lỗi tải | Kiểm tra trình phát, HTML và Network |
| Phụ đề tiếng Anh được giới thiệu là tiếng Việt | `srclang`/`label` sai hoặc tệp `src` sai | Đồng bộ mã ngôn ngữ, tên và nội dung tệp |
| Phụ đề không hiển thị dù có `track` | WebVTT sai cú pháp, chưa chọn track, URL 404/CORS | Mở `.vtt`, kiểm tra cú pháp, Network, trạng thái chọn |
| Chữ hiện nhưng trễ lời thoại | Thời gian cue không khớp video hiện tại | Căn lại cue theo bản video đã xuất bản |
| Người tắt tiếng vẫn không hiểu vì thiếu tiếng cảnh báo | Dùng `subtitles` chỉ chép lời, bỏ âm thanh quan trọng | Bổ sung `captions` đúng nội dung |
| Phụ đề mặc định không như mong muốn | Nhiều `default` xung đột hoặc trình duyệt ưu tiên sở thích người dùng | Chỉ định mặc định rõ ràng, kiểm tra lựa chọn thực tế |
| Tệp `.srt` đổi tên `.vtt` nhưng không chạy | Chưa chuyển đúng định dạng | Chuyển cấu trúc sang WebVTT và kiểm tra cue |
| Video không tải, không còn kiến thức để đọc | Toàn bộ nội dung nằm trong media | Cung cấp transcript và nội dung HTML cơ bản |
| Track mô tả hình ảnh không được phát thành tiếng | Khả năng hỗ trợ `descriptions` hạn chế | Kiểm tra thiết bị mục tiêu và chuẩn bị mô tả âm thanh/phương án khác |
| Chọn track được bằng chuột nhưng không bằng bàn phím | Trình phát tùy chỉnh không hỗ trợ keyboard | Ưu tiên native controls hoặc bổ sung điều khiển có ngữ nghĩa và focus đúng |

## 13. Tự luyện tập

### Bài 1: Chọn `kind`

Với mỗi tình huống sau, chọn `kind` thích hợp nhất:

1. Bản dịch tiếng Anh của lời nói tiếng Việt.
2. Bản chép lời nói kèm “[Tiếng chuông cảnh báo]” cho người không nghe rõ.
3. Tên các phần “Giới thiệu”, “Cấu trúc HTML”, “Bài tập” theo thời gian.
4. Thông tin ID slide để mã JavaScript đổi trang trình chiếu đúng mốc video.
5. Đoạn văn mô tả thao tác bằng hình, phục vụ người không nhìn thấy video, trong môi trường có hỗ trợ text description.

### Bài 2: Sửa track bị sai

Video nói tiếng Việt; tệp `/vtt/en.vtt` là bản dịch **tiếng Anh**. Đoạn HTML sau có vấn đề:

```html
<video controls>
  <source src="/video/bai-hoc.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/vtt/en.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default="false">
</video>
```

Hãy sửa `kind`, `srclang`, `label` và quyết định có giữ `default` không. Giải thích tác động của `default="false"`.

### Bài 3: Viết WebVTT

Tạo tệp WebVTT bằng văn bản để phát hai cue:

- Từ `00:00:01.000` đến `00:00:03.000`: “Xin chào!”
- Từ `00:00:03.500` đến `00:00:06.000`: “[Tiếng vỗ tay]”

Giả sử đây là track `captions` tiếng Việt. Hãy bảo đảm có dòng đầu bắt buộc và khoảng trống giữa các cue.

### Bài 4: Chọn `srclang` và `label`

Một video nói tiếng Anh, có hai tệp: `captions-en.vtt` ghi lời và âm thanh quan trọng bằng tiếng Anh; `subtitles-vi.vtt` dịch lời nói sang tiếng Việt.

Viết hai phần tử `track` với `kind`, `src`, `srclang`, `label` phù hợp; chỉ định một track mặc định mà bạn thấy hợp lý và giải thích lựa chọn.

### Bài 5: Đánh giá khả năng chịu lỗi

Trang chỉ có:

```html
<video src="/media/video.mp4" controls>
  <track kind="captions" src="/media/vi.vtt"
         srclang="vi" label="Tiếng Việt">
</video>
```

Nếu video hoặc track bị lỗi mạng, người dùng sẽ thiếu gì? Hãy đề xuất hai thay đổi trong HTML để thông tin chính vẫn có thể đọc được, đồng thời phân biệt **transcript** với **phụ đề đồng bộ**.

### Bài 6: Chẩn đoán trên DevTools

Bạn có `track` hợp lệ trong HTML nhưng không thấy chữ trên video. Nêu ít nhất bốn bước kiểm tra theo thứ tự hợp lý, từ đường dẫn tệp đến nội dung cue và lựa chọn trong trình phát.

## 14. Đáp án tham khảo

### Bài 1

1. `subtitles`.
2. `captions`.
3. `chapters`.
4. `metadata`.
5. `descriptions`, với lưu ý rằng việc công bố mô tả bằng giọng nói còn phụ thuộc môi trường hỗ trợ.

### Bài 2

```html
<video controls>
  <source src="/video/bai-hoc.mp4" type="video/mp4">
  <track
    kind="subtitles"
    src="/vtt/en.vtt"
    srclang="en"
    label="English">
</video>
```

Vì đây là bản **dịch lời thoại** tiếng Anh, `subtitles` và `srclang="en"` phù hợp hơn; `label` phải mô tả đúng ngôn ngữ. Bỏ `default` nếu không muốn ưu tiên track này. `default="false"` **không có nghĩa tắt**: nó vẫn là thuộc tính boolean có mặt trong HTML.

### Bài 3

```vtt
WEBVTT

00:00:01.000 --> 00:00:03.000
Xin chào!

00:00:03.500 --> 00:00:06.000
[Tiếng vỗ tay]
```

Tệp cần lưu ở UTF-8 với đuôi `.vtt`, rồi được khai báo bằng `track kind="captions" srclang="vi"` trong HTML.

### Bài 4

```html
<track
  kind="captions"
  src="/media/captions-en.vtt"
  srclang="en"
  label="English (with sound descriptions)">

<track
  kind="subtitles"
  src="/media/subtitles-vi.vtt"
  srclang="vi"
  label="Tiếng Việt"
  default>
```

Chọn tiếng Việt làm mặc định là một quyết định minh họa cho trang phục vụ người dùng tiếng Việt. Một website hướng đến người dùng khác có thể chọn mặc định khác hoặc tôn trọng lựa chọn cá nhân; không nên có các mặc định cạnh tranh.

### Bài 5

Khi video tải lỗi, người dùng không xem được hình và âm thanh; khi track lỗi, người cần captions không đọc được lời thoại đồng bộ. Hai bổ sung hữu ích: (1) có **transcript** và các mô tả quan trọng bằng đoạn văn/heading ngay trong `body`; (2) liên kết đến bài hướng dẫn bằng chữ hoặc trang chứa các bước thực hiện. Transcript giúp đọc độc lập nhưng **không thay thế hoàn toàn captions đồng bộ** trong mọi tình huống.

### Bài 6

Quy trình tham khảo:

1. Xác minh `src` của track có đúng đường dẫn và tệp tồn tại.
2. Mở Network, kích hoạt track nếu cần, kiểm tra phản hồi HTTP, Content-Type và CORS khi khác miền.
3. Mở tệp WebVTT và kiểm tra `WEBVTT`, thời gian cue, dòng trống, UTF-8.
4. Kiểm tra `kind`, `srclang`, `label` và lựa chọn phụ đề trong giao diện `controls`.
5. Phát video đến đúng khoảng thời gian của cue, kiểm tra chữ có hiện không và có bị che khuất không.
6. Nếu vẫn lỗi, thử trình duyệt khác và kiểm tra trạng thái `video.textTracks` để phân biệt vấn đề dữ liệu với khả năng hỗ trợ.

## 15. Checklist trước khi xuất bản video có text track

1. **Đúng mục đích:** track là `subtitles`, `captions`, `descriptions`, `chapters` hay `metadata`?
2. **Đúng tệp:** `src` có trỏ đến WebVTT tồn tại, được cung cấp dưới dạng phù hợp và tải thành công?
3. **Đúng ngôn ngữ:** `srclang` có phản ánh **ngôn ngữ của track**, không chỉ ngôn ngữ video hoặc trang?
4. **Tên rõ:** `label` giúp người dùng phân biệt các lựa chọn mà không phải đoán tên tệp?
5. **Mặc định hợp lý:** tránh nhiều `default` xung đột; người dùng vẫn có thể thay đổi nếu trình phát hỗ trợ?
6. **Thời gian:** cue có bắt đầu và kết thúc đúng lời nói/hành động trong bản video cuối?
7. **Nội dung:** captions có cả âm thanh quan trọng, không bỏ dấu hiệu cần thiết để hiểu câu chuyện?
8. **Khả năng tiếp cận:** người dùng bàn phím có thể điều khiển video và lựa chọn track theo cách hợp lý?
9. **Màn hình nhỏ:** phụ đề có đọc được khi zoom hoặc xoay màn hình, không bị che khuất quá mức?
10. **Tải chậm/lỗi:** transcript và nội dung thay thế có sẵn trong HTML ngay khi media hoặc WebVTT không tải?
11. **Mô tả hình:** thông tin thị giác quan trọng có phương án mô tả phù hợp ngoài lời thoại không?
12. **Kiểm tra thực tế:** đã thử phát, tắt tiếng, đổi ngôn ngữ, xem Network và kiểm tra một đoạn đầu–giữa–cuối video?

**Ghi nhớ:** `<track>` chỉ liên kết text track với phương tiện; **`kind` nói loại nội dung, `srclang` nói ngôn ngữ và `label` nói tên lựa chọn cho người dùng**. Giá trị thực sự nằm ở tệp WebVTT chính xác, thời gian đồng bộ, khả năng lựa chọn bằng bàn phím và nội dung văn bản dự phòng. Khi thiết kế cả những yếu tố này, video học tập dễ sử dụng hơn cho nhiều người và trang vẫn truyền đạt kiến thức khi tài nguyên đa phương tiện không hoạt động như mong đợi.
