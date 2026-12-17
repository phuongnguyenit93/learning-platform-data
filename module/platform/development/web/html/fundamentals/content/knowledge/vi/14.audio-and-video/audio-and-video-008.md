# Nội dung dự phòng và liên kết truy cập media theo cách khác

Trong mô-đun **WEB_HTML**, chúng ta học xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, bao gồm cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Một trang phải tiếp tục có giá trị khi trình duyệt đang phân tích HTML, tạo DOM, tải tài nguyên chậm hoặc gặp lỗi. Ở chương **Âm thanh và video**, kỹ năng quan trọng là **không để thông tin và tác vụ chỉ tồn tại trong một trình phát media**.

Một bản tin bằng âm thanh có thể không phát được vì thiết bị thiếu codec, máy chủ trả lỗi, người dùng muốn tiết kiệm dữ liệu hoặc người dùng không thể nghe. Video hướng dẫn có thể thiếu phụ đề, không tải trên kết nối yếu hoặc không phù hợp với người không thể xem hình ảnh. HTML cho phép cung cấp **nguồn thay thế**, **nội dung dự phòng** và, quan trọng nhất, **liên kết cùng nội dung tương đương bằng cách truy cập khác**.

Bài này phân biệt ba tầng thường bị trộn lẫn:

1. **Thử nhiều tệp/định dạng** bằng `<source>` trong `<audio>` hoặc `<video>`.
2. **Nội dung nằm giữa thẻ mở và đóng** của `audio`/`video`, chủ yếu dành cho trình duyệt **không hỗ trợ phần tử**.
3. **Tài nguyên thay thế độc lập, hiển thị ngoài trình phát**: liên kết tới tệp, bản chép lời, phụ đề, hướng dẫn dạng chữ hoặc phương án liên hệ. Các phương án này vẫn có thể truy cập nếu trình phát được hỗ trợ nhưng không phát được tệp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Viết `audio`/`video` với `controls`, danh sách `source` đúng mục đích và nội dung dự phòng bên trong.
2. Giải thích vì sao nội dung bên trong `video` **không bảo đảm xuất hiện** khi trình duyệt hỗ trợ phần tử nhưng tệp video trả lỗi.
3. Cung cấp liên kết phát/mở media trực tiếp và liên kết tới **bản chép lời** hoặc nội dung tương đương ngay trong HTML.
4. Phân biệt **caption**, **subtitle**, **transcript** và **audio description**; chọn phương án phù hợp với thông tin thực tế.
5. Sử dụng `track` và WebVTT cho phụ đề/caption, hiểu các trường hợp lỗi tải track hoặc sai `srclang`.
6. Thiết kế trải nghiệm có thể dùng bằng bàn phím, không yêu cầu tự phát media, không phụ thuộc JavaScript cho đường truy cập cơ bản.
7. Kiểm thử trình duyệt với định dạng không hỗ trợ, tệp 404, mạng chậm, chặn JavaScript, không có âm thanh và nhu cầu đọc thay vì phát.

## 2. Trình phát HTML và tài nguyên media là hai thứ khác nhau

Phần tử `<audio>` đại diện cho nội dung âm thanh; `<video>` đại diện cho nội dung video. Trình duyệt có thể hiển thị một bộ điều khiển phát/tạm dừng/tua hoặc điều chỉnh âm lượng nếu ta khai báo `controls` và môi trường hỗ trợ.

```html
<audio controls src="/media/thong-bao.mp3"></audio>

<video controls src="/media/huong-dan.mp4"
       width="800" height="450"></video>
```

Hai thẻ trên mô tả **nguồn cần tải**, nhưng không xác nhận rằng:

- Tệp thật sự tồn tại tại các URL đó.
- Máy chủ trả đúng kiểu dữ liệu và hỗ trợ yêu cầu của trình duyệt.
- Thiết bị hiểu **container** và **codec** dùng để mã hóa âm thanh/hình ảnh.
- Người dùng có thể nghe, nhìn, hoặc muốn tải cả tệp.
- Media có caption, transcript hoặc mô tả những thông tin chỉ xuất hiện trong hình.

**Không có `controls` không có nghĩa trình duyệt không thể phát**, nhưng người dùng có thể mất phương tiện điều khiển bằng giao diện gốc nếu tác giả không cung cấp cách khác. Với nội dung cần người dùng chủ động nghe hoặc xem, `controls` là lựa chọn nền tảng tốt hơn việc tự thiết kế trình phát chỉ hoạt động nhờ JavaScript.

## 3. Nội dung dự phòng *bên trong* `audio` và `video`

HTML cho phép viết nội dung nằm giữa cặp thẻ:

```html
<audio controls src="/media/gioi-thieu.mp3">
  <p>
    Trình duyệt của bạn không hỗ trợ phần tử âm thanh.
    <a href="/media/gioi-thieu.mp3">Mở tệp giới thiệu</a>.
  </p>
</audio>
```

```html
<video controls width="800" height="450"
       src="/media/huong-dan.mp4">
  <p>
    Trình duyệt của bạn không hỗ trợ phần tử video.
    <a href="/media/huong-dan.mp4">Mở video hướng dẫn</a>.
  </p>
</video>
```

Đoạn chữ bên trong được gọi là **fallback content** của phần tử media. Trong trình duyệt **hỗ trợ `audio`/`video`**, nội dung này thường **không được hiển thị như một vùng văn bản dự phòng**, kể cả khi tệp media bị lỗi tải hoặc định dạng không giải mã được. Phần tử vẫn tồn tại và trình duyệt có thể cho thấy trạng thái lỗi trong trình phát.

Đây là điểm quyết định:

> **Fallback content bên trong phần tử không giống một thông báo lỗi nguồn luôn hiển thị.**

Nếu muốn người dùng có lựa chọn khác **ngay cả khi trình phát hiện lên nhưng bị lỗi**, hãy đặt **liên kết và thông tin thay thế bên ngoài** phần tử media, gần vị trí nội dung được nhắc đến.

### 3.1. Cùng video, nhưng liên kết thay thế ở ngoài

```html
<section aria-labelledby="demo-title">
  <h2 id="demo-title">Hướng dẫn thao tác cơ bản</h2>

  <video controls width="800" height="450"
         src="/media/huong-dan.mp4">
    <p>Trình duyệt không hỗ trợ video HTML5.</p>
  </video>

  <p>
    Nếu không phát được,
    <a href="/media/huong-dan.mp4">mở video dưới dạng tệp riêng</a>
    hoặc
    <a href="/huong-dan-bang-chu">đọc hướng dẫn từng bước</a>.
  </p>
</section>
```

Hai liên kết luôn là **nội dung HTML thông thường**, không phụ thuộc việc trình duyệt có hiển thị fallback trong `video` hay không. Tất nhiên, liên kết tệp MP4 **không giải quyết** lỗi nếu chính tệp MP4 không tồn tại hoặc không tương thích; liên kết hướng dẫn chữ mới là cách truy cập nội dung theo phương thức khác.

## 4. Thử nhiều định dạng bằng `<source>`

Trong một phần tử `audio` hoặc `video`, có thể cung cấp nhiều nguồn media với `source`:

```html
<audio controls preload="metadata">
  <source src="/media/bai-giang.opus"
          type="audio/ogg">
  <source src="/media/bai-giang.mp3"
          type="audio/mpeg">
  <p>
    Không hỗ trợ phần tử âm thanh.
    <a href="/media/bai-giang.mp3">Mở tệp MP3</a>.
  </p>
</audio>
```

```html
<video controls width="800" height="450"
       poster="/images/khung-mo-dau.jpg">
  <source src="/media/huong-dan.webm"
          type="video/webm">
  <source src="/media/huong-dan.mp4"
          type="video/mp4">
  <p>
    Không hỗ trợ phần tử video.
    <a href="/media/huong-dan.mp4">Mở tệp MP4</a>.
  </p>
</video>
```

Trong hai ví dụ:

- `source[src]` là địa chỉ tài nguyên media. `source[type]` là gợi ý **MIME type** để trình duyệt quyết định có thể dùng nguồn đó hay không.
- Trình duyệt có thể thử nguồn phù hợp theo thứ tự và khả năng hỗ trợ, nhưng **hỗ trợ container không đồng nghĩa mọi codec bên trong đều được hỗ trợ**. Ví dụ `video/mp4` vẫn có thể chứa codec mà thiết bị không giải mã được.
- `source` ở đây dùng **`src`** cho `audio`/`video`. Đừng nhầm với `source` của `picture`: trong `picture` nguồn ảnh được cung cấp bằng `srcset`.
- `source` không có thẻ đóng `</source>`.
- Nhiều nguồn định dạng có thể mở rộng khả năng phát, nhưng tạo thêm yêu cầu kiểm thử và bảo trì tệp.

**Điều kiện rất quan trọng:** Nếu một nguồn được trình duyệt chọn vì khả năng hỗ trợ nhưng **tệp trả 404 hoặc bị hỏng**, không nên mặc định rằng trình duyệt sẽ tự động thử mọi nguồn còn lại trong mọi tình huống. Thực tế còn tùy trạng thái lỗi và thuật toán lựa chọn nguồn. Vì vậy, danh sách `source` **không thay thế** liên kết độc lập tới nội dung chữ hay phương án truy cập khác.

### 4.1. Tệp khác định dạng phải cùng nội dung chính

Nếu `bai-giang.opus` dài 20 phút nhưng `bai-giang.mp3` chỉ dài 4 phút, đó không phải hai bản định dạng tương đương. Người dùng các trình duyệt khác nhau có thể nhận những nội dung khác nhau.

Tốt nhất, các nguồn trong cùng một phần tử nên là những bản **mã hóa khác nhau của cùng bản ghi**, có nội dung, ngôn ngữ và thời lượng tương đương. Nếu một tệp là bản tóm tắt hoặc được biên tập khác, hãy gắn nhãn riêng và cho người dùng **chủ động chọn**.

### 4.2. Phân biệt định dạng, lỗi URL và hạn chế truy cập

| Tình huống | Triệu chứng có thể gặp | Hướng kiểm tra |
| --- | --- | --- |
| Trình duyệt không hỗ trợ định dạng | Không chọn/không giải mã được nguồn | Kiểm tra container, codec, `type` và trình duyệt mục tiêu. |
| URL trả 404 | Media không tải; Network báo Not Found | Kiểm tra đường dẫn, tên tệp, phân biệt chữ hoa/chữ thường trên máy chủ. |
| URL trả 403/401 | Không có quyền tải | Kiểm tra xác thực, chính sách máy chủ, URL cấp quyền. |
| Tệp tải nhưng không phát | Có dữ liệu nhưng codec/định dạng lỗi | Kiểm tra codec, tệp được tạo hoàn chỉnh, response type. |
| Kết nối yếu hoặc bị ngắt | Phát dừng, buffering kéo dài | Kiểm tra dung lượng tệp, mạng, máy chủ, phương án bản chữ. |
| Không tua đến vị trí mong muốn | Tua không hoạt động hoặc tải lại nhiều | Kiểm tra cách phục vụ media, khả năng đáp ứng yêu cầu phạm vi byte `Range` khi thích hợp. |
| Âm thanh không nghe được | Tệp có thể vẫn phát bình thường | Cung cấp transcript/caption, không chỉ sửa đường dẫn. |

## 5. Liên kết truy cập media theo cách khác phải tồn tại ngoài trình phát

**Liên kết HTML thật** là cách đơn giản và bền vững để người dùng có đường đi thay thế:

```html
<figure>
  <audio controls preload="none">
    <source src="/media/ban-tin.mp3" type="audio/mpeg">
    <p>Trình duyệt này không hỗ trợ phát âm thanh trực tiếp.</p>
  </audio>

  <figcaption>Bản tin dịch vụ, thời lượng khoảng 4 phút.</figcaption>
</figure>

<p>
  Bạn có thể
  <a href="/media/ban-tin.mp3">mở tệp âm thanh MP3</a>
  hoặc
  <a href="/ban-tin-dang-chu">đọc toàn bộ bản tin dạng chữ</a>.
</p>
```

Liên kết tới `ban-tin.mp3` cho phép trình duyệt hoặc ứng dụng khác thử xử lý tệp độc lập. Nhưng nếu người dùng cần **không dùng âm thanh**, vẫn phải có bản chữ. Ngược lại, nếu người dùng không đọc được chữ hoặc muốn nghe bằng ứng dụng chuyên biệt, liên kết tệp trực tiếp có thể hữu ích.

### 5.1. Phân biệt “mở tệp” và “tải xuống”

```html
<p>
  <a href="/media/ban-tin.mp3">Mở tệp âm thanh MP3</a>
  ·
  <a href="/media/ban-tin.mp3" download="ban-tin.mp3">
    Tải MP3 về thiết bị
  </a>
</p>
```

Thuộc tính `download` **gợi ý** tải tệp và có thể đề xuất tên tệp. Tuy nhiên, hành vi thực tế tùy trình duyệt, nguồn URL, chính sách cùng nguồn và phản hồi HTTP (ví dụ `Content-Disposition`). Đừng hứa rằng nhấn vào liên kết **luôn** tải xuống trên mọi thiết bị hoặc từ mọi origin. Nếu máy chủ yêu cầu đăng nhập hoặc chặn truy cập, cả `href` và `download` đều không tự sửa được.

Nhãn liên kết nên nói rõ tài nguyên và loại tệp: “Mở bản ghi MP3”, “Đọc bản chép lời”, “Xem hướng dẫn từng bước” hữu ích hơn nhiều lần lặp “Bấm vào đây”.

### 5.2. Một phương án thay thế tốt phải thực sự khác điểm lỗi

Nếu video không phát vì tệp MP4 lỗi, hai liên kết khác nhau nhưng cùng trỏ đúng MP4 bị lỗi **không phải hai phương án độc lập**. Một chiến lược bền vững có thể kết hợp:

1. Phát bằng trình phát HTML với nguồn WebM/MP4 tương đương.
2. Mở/tải tệp để thử trong một trình phát ngoài nếu tệp có thể truy cập.
3. Đọc transcript/hướng dẫn bằng văn bản HTML hoặc một trang tài liệu độc lập.
4. Nếu thao tác quan trọng còn phụ thuộc hình ảnh (ví dụ hướng dẫn lắp đặt), cung cấp **các bước có mô tả thao tác** và ảnh/sơ đồ có `alt` thích hợp.

Không phải bài nào cũng cần đủ bốn cách, nhưng **nội dung thiết yếu không nên chỉ ở trong file media**.

## 6. Transcript, caption, subtitle và audio description khác nhau thế nào?

Các tài nguyên thay thế đáp ứng các nhu cầu khác nhau:

| Loại | Nội dung | Ví dụ công dụng |
| --- | --- | --- |
| **Transcript** (bản chép lời/bản chữ) | Văn bản chứa lời nói và thông tin âm thanh quan trọng; với video có thể bổ sung mô tả phần hình ảnh có ý nghĩa. | Đọc thay vì nghe; tìm kiếm, trích dẫn, dùng kết nối yếu. |
| **Captions** (phụ đề cho nội dung âm thanh) | Văn bản được đồng bộ với thời điểm phát, bao gồm lời nói và **âm thanh có ý nghĩa** như nhạc, tiếng cảnh báo, người đang nói. | Người điếc/khiếm thính, xem khi không bật âm lượng. |
| **Subtitles** (phụ đề ngôn ngữ) | Thường chuyển lời thoại sang ngôn ngữ khác hoặc thể hiện lời thoại, không nhất thiết mô tả đầy đủ âm thanh phi lời nói. | Xem nội dung nói ngôn ngữ khác. |
| **Audio description** (mô tả bằng âm thanh) | Giải thích thông tin thị giác quan trọng không được lời thoại nói tới. | Người không xem được hình ảnh có thể hiểu thao tác/cảnh/biểu đồ. |
| **Hướng dẫn văn bản độc lập** | Các bước, mục tiêu, mã lệnh, liên kết, cảnh báo, kết quả. | Người không thể hoặc không muốn phát video vẫn hoàn thành tác vụ. |

### 6.1. Transcript không tự thay thế caption đồng bộ

Một video có **bản chép lời** ngoài trình phát là rất hữu ích, nhưng người xem muốn theo dõi hình ảnh và chữ **cùng lúc** vẫn có thể cần captions hiển thị theo từng thời điểm. Ngược lại, chỉ có captions trong video chưa tiện cho người muốn đọc nhanh toàn bộ thông tin, tìm bằng trình duyệt, sao chép mã hoặc xem khi video không tải.

Với một video đào tạo có âm thanh và thao tác trên màn hình, phương án mạnh thường gồm:

- `track kind="captions"` cho lời nói và âm thanh quan trọng, đồng bộ với video.
- Một **trang HTML hướng dẫn có các bước và mã lệnh** dưới dạng văn bản thật.
- Mô tả bằng âm thanh hoặc mô tả bổ sung bằng chữ cho thao tác thị giác quan trọng không được lời nói diễn giải.

### 6.2. Transcript của video cần đủ thông tin

Nếu người hướng dẫn nói “bấm vào nút này” nhưng video chỉ hiển thị vị trí chuột, bản chép nguyên lời thoại “bấm vào nút này” **không đủ** cho người không xem được hình. Nên chuyển thành câu có ý nghĩa độc lập, ví dụ “Trong thanh điều hướng, chọn **Xuất báo cáo**, rồi chọn định dạng CSV”.

Đối với bài giảng có sơ đồ, biểu đồ hoặc phản hồi lỗi xuất hiện trên màn hình, bản chữ cần đưa ra nội dung cần thiết để người đọc **thực hiện hoặc hiểu cùng mục tiêu**.

## 7. `<track>` và WebVTT cho captions

Để cung cấp dữ liệu captions cho video HTML, có thể dùng `track`:

```html
<video controls width="800" height="450"
       poster="/images/huong-dan-bat-dau.jpg">
  <source src="/media/huong-dan.webm" type="video/webm">
  <source src="/media/huong-dan.mp4" type="video/mp4">

  <track
    kind="captions"
    src="/captions/huong-dan.vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default>

  <p>
    Trình duyệt không hỗ trợ phát video.
    <a href="/media/huong-dan.mp4">Mở MP4</a>.
  </p>
</video>

<p>
  <a href="/huong-dan-bang-chu">
    Đọc hướng dẫn bằng chữ, có mô tả các thao tác
  </a>.
</p>
```

Ý nghĩa các thuộc tính:

- `kind="captions"` nêu loại track chứa caption; không dùng `kind="subtitles"` nếu tệp có cả mô tả âm thanh quan trọng và mục đích là captions.
- `src` trỏ tới tệp WebVTT; đây là một **yêu cầu tải tài nguyên khác** với video.
- `srclang="vi"` nói track thuộc tiếng Việt, còn `label` là nhãn người dùng có thể thấy trong menu phụ đề.
- `default` thể hiện mong muốn lựa chọn track mặc định nếu phù hợp; người dùng và trình duyệt có thể có lựa chọn/phương pháp hiển thị khác.
- `track` là **void element**, không có `</track>`.

Mẫu nội dung **của tệp `/captions/huong-dan.vi.vtt`** (chỉ để minh họa, bài học này không tạo tệp VTT):

```vtt
WEBVTT

00:00:00.000 --> 00:00:03.200
[Nhạc mở đầu nhẹ]
Chào mừng bạn đến với bài hướng dẫn.

00:00:03.200 --> 00:00:07.000
Trên thanh điều hướng, chọn mục Đơn hàng.

00:00:07.000 --> 00:00:10.500
[Âm báo xác nhận]
Chọn nút Xem chi tiết để mở thông tin.
```

Ở đây, `WEBVTT` là dòng mở đầu, và mỗi cue có mốc bắt đầu/kết thúc. Những dòng `[Nhạc mở đầu nhẹ]`, `[Âm báo xác nhận]` mô tả âm thanh có ý nghĩa, không chỉ nhắc lại lời nói.

**Một track có URL đúng không đảm bảo captions sẽ hoạt động:** cần tệp tồn tại, đúng định dạng/timestamp, đường dẫn truy cập được, được máy chủ phục vụ phù hợp và tương thích với trình duyệt. Với track tải từ origin khác, cần xem xét cấu hình CORS và thuộc tính `crossorigin` của media theo yêu cầu trình duyệt. Hãy kiểm tra thực tế trong DevTools.

### 7.1. Ví dụ `kind="subtitles"` cho phụ đề dịch

```html
<video controls src="/media/intro-english.mp4"
       width="800" height="450">
  <track kind="captions"
         src="/captions/intro.en.vtt"
         srclang="en"
         label="English captions">
  <track kind="subtitles"
         src="/captions/intro.vi.vtt"
         srclang="vi"
         label="Phụ đề tiếng Việt">
</video>
```

Ví dụ giả định nội dung video nói tiếng Anh, track tiếng Anh có captions (kể cả âm thanh quan trọng) còn track tiếng Việt là bản dịch lời nói. Nếu bản dịch cũng được tạo như **captions đầy đủ**, hãy khai báo theo mục đích và cấu trúc thực tế thay vì dựa vào tên tệp. Đừng gắn `srclang="vi"` cho một tệp thực tế viết bằng tiếng Anh.

## 8. Dùng bản chữ HTML như một đường truy cập độc lập

Một transcript hoặc hướng dẫn bằng chữ không nhất thiết phải đặt ở trang riêng. Nếu nội dung không dài, có thể để ngay bên dưới media:

```html
<section aria-labelledby="notice-title">
  <h2 id="notice-title">Thông báo bảo trì</h2>

  <audio controls preload="none">
    <source src="/media/thong-bao.mp3" type="audio/mpeg">
    <p>Trình duyệt không hỗ trợ phần tử audio.</p>
  </audio>

  <p>
    <a href="/media/thong-bao.mp3">Mở bản ghi MP3</a>.
  </p>

  <section aria-labelledby="transcript-title">
    <h3 id="transcript-title">Nội dung thông báo dạng chữ</h3>
    <p>
      Hệ thống sẽ bảo trì từ 22:00 đến 23:00 ngày 20/12/2026.
      Trong thời gian này, việc tra cứu đơn hàng có thể gián đoạn.
    </p>
    <p>
      Nếu cần trợ giúp, hãy
      <a href="/tro-giup">mở Trung tâm trợ giúp</a>.
    </p>
  </section>
</section>
```

Đây là **nội dung chữ thật**, nên người dùng có thể đọc trong khi âm thanh chưa tải; công cụ tìm kiếm và công nghệ hỗ trợ cũng có thể tiếp cận nó dưới dạng HTML. Nếu bài dài, dùng một trang riêng:

```html
<p>
  <a href="/bai-hoc/html/tai-lieu">Đọc bản hướng dẫn bằng chữ</a>
  hoặc <a href="/media/bai-hoc-html.mp4">mở video MP4</a>.
</p>
```

Đừng chỉ cung cấp một liên kết ghi “Transcript” mà đích trả `404` hoặc yêu cầu đăng nhập khi video là công khai. Cũng đừng đặt toàn bộ nội dung thay thế vào `data-*` hay một khối chỉ được hiện sau yêu cầu JavaScript; đường truy cập cơ bản cần làm việc ngay từ HTML ban đầu.

### 8.1. Khi dùng `details` cho bản chép lời ngắn

Nếu muốn tiết kiệm không gian giao diện, có thể dùng phần tử gốc `details`:

```html
<details>
  <summary>Đọc bản chép lời của âm thanh</summary>
  <p>Chào mừng bạn đến với buổi hướng dẫn...</p>
  <p>Trong bài này, chúng ta sẽ tìm hiểu...</p>
</details>
```

`summary` có hành vi mở/đóng bằng bàn phím trong trình duyệt hỗ trợ, không bắt buộc thêm script. Nội dung cần xuất hiện khi mở và được đặt trong HTML, không chỉ là lời hứa “sẽ tải sau”. Với transcript dài, trang riêng có tiêu đề, mục lục và liên kết quay lại có thể dễ đọc hơn.

## 9. Video hướng dẫn phải có đường làm nhiệm vụ không cần xem video

Một video “Cách đổi địa chỉ nhận hàng” có thể hữu ích khi kết hợp hình ảnh và thao tác chuột. Nhưng nếu chỉ có video, người dùng không thể hoặc không muốn phát video sẽ không có cách hoàn thành tác vụ.

**Cách diễn đạt nhiệm vụ bằng HTML**:

```html
<section aria-labelledby="change-address-title">
  <h2 id="change-address-title">Đổi địa chỉ nhận hàng</h2>

  <p>Bạn có thể xem video, hoặc thực hiện trực tiếp các bước sau:</p>
  <ol>
    <li>Mở <a href="/don-hang">Danh sách đơn hàng</a>.</li>
    <li>Chọn đơn hàng có trạng thái cho phép sửa thông tin.</li>
    <li>Mở mục <strong>Địa chỉ nhận hàng</strong>.</li>
    <li>Chọn <strong>Chỉnh sửa</strong>, nhập địa chỉ mới và xác nhận.</li>
  </ol>

  <p>
    Nếu không thấy nút Chỉnh sửa, hãy
    <a href="/tro-giup">liên hệ bộ phận hỗ trợ</a>.
  </p>
</section>
```

Lúc này, video chỉ **minh họa và tăng cường hiểu biết**; người dùng vẫn có thể tự thao tác qua tài liệu văn bản. Đây là cách cụ thể để đạt mục tiêu “trang dùng được khi tải chậm hoặc gặp lỗi”: nội dung và liên kết thực hiện tác vụ không bị khóa sau một trình phát.

## 10. Thuộc tính tải media và hiệu năng

Ảnh, video và âm thanh có thể tiêu thụ nhiều dung lượng. Một số thuộc tính hỗ trợ thiết kế trải nghiệm phù hợp, nhưng không thay nội dung dự phòng:

| Thuộc tính | Ý nghĩa | Giới hạn cần nhớ |
| --- | --- | --- |
| `controls` | Yêu cầu trình duyệt cung cấp điều khiển phát gốc. | Giao diện/phím tắt khác nhau theo hệ điều hành, trình duyệt. |
| `preload="none"` | Gợi ý không tải trước media. | Không bảo đảm tuyệt đối không có request; người dùng vẫn cần chủ động phát. |
| `preload="metadata"` | Gợi ý chỉ tải thông tin cần thiết như thời lượng/kích thước. | Có thể phát sinh request; máy chủ và trình duyệt quyết định chi tiết. |
| `preload="auto"` | Cho phép trình duyệt cân nhắc tải trước nhiều dữ liệu. | Có thể tốn băng thông; trình duyệt có thể bỏ qua gợi ý. |
| `poster` trên video | URL ảnh đại diện trước khi có khung hình video. | **Không phải** văn bản thay thế cho video và cũng có thể tải lỗi. |
| `width`/`height` trên video | Gợi ý kích thước và giúp bố cục dự trữ không gian. | Cần CSS phù hợp khi viewport nhỏ. |
| `autoplay` | Yêu cầu tự phát khi đủ điều kiện. | Chính sách trình duyệt thường hạn chế tự phát có tiếng; có thể làm phiền người dùng. |
| `muted` | Khởi đầu tắt âm. | Không làm nội dung có caption hoặc transcript. |
| `playsinline` trên video | Gợi ý phát trong vùng trang ở thiết bị hỗ trợ. | Phụ thuộc nền tảng; không tự giải quyết trợ năng. |
| `loop` | Phát lại khi đến cuối. | Không dùng cho nội dung có lời dài nếu người dùng khó tắt. |

### 10.1. Tránh tự phát media có âm thanh

```html
<!-- Thường phù hợp cho bài hướng dẫn: để người dùng chủ động phát. -->
<video controls preload="metadata"
       width="800" height="450"
       poster="/images/gioi-thieu.jpg">
  <source src="/media/gioi-thieu.mp4" type="video/mp4">
</video>
```

Tự phát âm thanh ngoài ý muốn có thể gây khó khăn cho người dùng trình đọc màn hình, người ở nơi công cộng hoặc người nhạy cảm với âm thanh. Nếu có lý do sử dụng autoplay cho video trang trí, cần cân nhắc `muted`, `playsinline`, khả năng tạm dừng và các yêu cầu trợ năng; không coi tự phát là mặc định cho video có nội dung học tập.

### 10.2. Giữ tỷ lệ khung hình khi video co giãn

```css
.lesson-video {
  display: block;
  width: 100%;
  max-width: 800px;
  height: auto;
}
```

```html
<video class="lesson-video"
       controls width="800" height="450"
       poster="/images/huong-dan.jpg">
  <source src="/media/huong-dan.mp4" type="video/mp4">
</video>
```

Khai báo kích thước giúp bố cục có chỗ dành cho video, còn CSS giữ video không vượt quá vùng chứa dự kiến. Tệp `poster` là tài nguyên riêng nên phải kiểm tra đường dẫn; nếu không tải được poster, **phần chữ và liên kết ngoài media** vẫn phải có ý nghĩa.

## 11. Điều hướng bằng bàn phím và trợ năng

Người dùng bàn phím cần có thể đến trình phát, nhận biết điều khiển và rời khỏi nó mà không mắc kẹt. Với `controls` gốc, trình duyệt cung cấp cơ chế điều khiển phù hợp nền tảng; **phím tắt trong giao diện phát không giống nhau ở mọi trình duyệt**.

Các nguyên tắc thực hành:

1. **Dùng `controls`** thay vì chỉ hiển thị video mà không có cách dừng/tua.
2. **Đặt liên kết thay thế bằng `a href` thật** bên ngoài media để người dùng Tab tới và kích hoạt bằng Enter.
3. **Cung cấp caption** cho lời nói và âm thanh quan trọng của video, trong trường hợp nội dung cần phụ đề đồng bộ.
4. **Cung cấp transcript/hướng dẫn chữ** cho người không thể phát hoặc không thể nghe nội dung.
5. **Không dựa vào màu sắc hoặc poster** để giải thích thao tác duy nhất; dữ liệu quan trọng cần có văn bản.
6. **Đặt tên liên kết rõ ràng**, có tiêu đề vùng `h2`/`h3` hoặc `figcaption` nếu cần bối cảnh.
7. **Không ẩn đường truy cập khác** khỏi bàn phím/công nghệ hỗ trợ bằng `display: none`, `aria-hidden="true"` hoặc thành phần chỉ hiện khi JavaScript bật.

Ví dụ nhóm liên kết:

```html
<nav aria-label="Các cách truy cập nội dung bài giảng">
  <ul>
    <li><a href="/media/bai-giang.mp4">Mở bản video MP4</a></li>
    <li><a href="/tai-lieu/bai-giang">Đọc bài giảng dạng chữ</a></li>
    <li><a href="/tai-lieu/bai-giang-noi-dung">
      Xem danh sách thao tác và hình minh họa
    </a></li>
  </ul>
</nav>
```

`nav` phù hợp nếu đây thực sự là một **cụm liên kết điều hướng quan trọng**. Với chỉ một liên kết dưới video, một `p` bình thường có thể phù hợp hơn. Không lạm dụng landmark chỉ để bọc các dòng văn bản.

### 11.1. Không phải mọi thông tin cần thiết đều là lời thoại

Giả sử video hiển thị dòng lỗi “Không tìm thấy đơn hàng” nhưng người dẫn chỉ nói “Bạn sẽ thấy một thông báo”. Caption lời nói thôi chưa đủ. Hãy bổ sung nội dung phù hợp:

```html
<p>
  Nếu hệ thống hiển thị thông báo
  <strong>Không tìm thấy đơn hàng</strong>,
  hãy kiểm tra lại mã đơn và thử tìm kiếm lần nữa.
</p>
```

Với biểu đồ, sơ đồ luồng hoặc thao tác phụ thuộc vị trí, cung cấp mô tả bằng chữ đủ chi tiết để người không xem video vẫn hiểu hoặc hoàn thành nhiệm vụ. Điều này cũng giúp người tìm kiếm trong tài liệu thay vì tua qua đoạn ghi hình.

## 12. Khi JavaScript tăng cường phát media

JavaScript có thể cung cấp thông báo khi xảy ra lỗi hoặc thay đổi nguồn theo yêu cầu người dùng. Tuy nhiên, **đường dẫn media và nội dung thay thế phải tồn tại trong HTML ban đầu** nếu có thể.

```html
<section aria-labelledby="video-title">
  <h2 id="video-title">Video hướng dẫn tra cứu</h2>

  <video id="tutorial-video" controls
         width="800" height="450"
         preload="metadata">
    <source src="/media/tra-cuu.mp4" type="video/mp4">
    <p>Trình duyệt không hỗ trợ video HTML.</p>
  </video>

  <p id="video-status" role="status"></p>

  <p>
    <a href="/media/tra-cuu.mp4">Mở video MP4 trực tiếp</a>
    hoặc
    <a href="/huong-dan/tra-cuu">đọc hướng dẫn tra cứu bằng chữ</a>.
  </p>
</section>
```

```js
const video = document.querySelector("#tutorial-video");
const status = document.querySelector("#video-status");

video.addEventListener("error", () => {
  status.textContent =
    "Không thể tải hoặc phát video. Hãy dùng các liên kết thay thế bên dưới.";
});

// Ví dụ chỉ thông báo lỗi tăng cường.
// Các liên kết ở trên đã có sẵn trong HTML và không phụ thuộc script.
```

`role="status"` giúp một số công nghệ hỗ trợ nhận thông báo trạng thái không khẩn cấp mà không cần chuyển focus. Mã minh họa chỉ xử lý sự kiện `error` trên phần tử video; các trường hợp không có nguồn phù hợp, lỗi trên `source` hoặc thất bại xảy ra trong khi phát có thể cần kiểm tra thêm trạng thái/sự kiện media như `networkState`, `readyState` hoặc `stalled`. Đừng coi handler ngắn này là một bộ phát hiện lỗi hoàn chỉnh.

**Khi JavaScript không chạy**, nội dung vẫn có `video[controls]` cùng hai liên kết HTML. Nếu bạn chỉ tạo liên kết bằng `document.createElement()` trong callback lỗi, người dùng không có script sẽ mất hẳn phương án dự phòng.

## 13. Ví dụ hoàn chỉnh: trang bài học có audio, video và bản chữ

Giả định website phục vụ các tài nguyên minh họa sau:

```text
/media/huong-dan-html.webm
/media/huong-dan-html.mp4
/media/gioi-thieu-bai-hoc.mp3
/captions/huong-dan-html.vi.vtt
/images/huong-dan-html.jpg
/tai-lieu/huong-dan-html
```

Các URL trên là **giả định dùng để dạy học**. Khi áp dụng, phải triển khai tệp/route thật, kiểm tra mã HTTP, định dạng, nội dung caption và bản chữ tương đương.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học cấu trúc tài liệu HTML</title>
    <style>
      .media-player {
        display: block;
        max-width: 100%;
        height: auto;
      }
      a:focus-visible {
        outline: 3px solid #1849a9;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
      </nav>
    </header>

    <main>
      <h1>Cấu trúc tài liệu HTML</h1>
      <p>
        Bài học gồm một bản giới thiệu bằng âm thanh,
        một video thao tác và nội dung hướng dẫn dạng chữ.
      </p>

      <section aria-labelledby="audio-title">
        <h2 id="audio-title">Giới thiệu bài học bằng âm thanh</h2>

        <audio controls preload="none">
          <source src="/media/gioi-thieu-bai-hoc.mp3"
                  type="audio/mpeg">
          <p>Trình duyệt của bạn không hỗ trợ audio HTML.</p>
        </audio>

        <p>
          <a href="/media/gioi-thieu-bai-hoc.mp3">
            Mở bản ghi âm MP3
          </a>.
        </p>

        <details>
          <summary>Đọc nội dung giới thiệu thay vì nghe</summary>
          <p>
            Trong bài này, chúng ta học cách sử dụng các phần tử
            html, head và body để tạo một tài liệu có cấu trúc.
          </p>
          <p>
            Sau khi học, bạn sẽ biết kiểm tra cây DOM và đường dẫn
            tới các tài nguyên được dùng trên trang.
          </p>
        </details>
      </section>

      <section aria-labelledby="video-title">
        <h2 id="video-title">Video minh họa thao tác</h2>

        <figure>
          <video class="media-player"
                 controls preload="metadata"
                 width="800" height="450"
                 poster="/images/huong-dan-html.jpg">
            <source src="/media/huong-dan-html.webm"
                    type="video/webm">
            <source src="/media/huong-dan-html.mp4"
                    type="video/mp4">
            <track kind="captions"
                   src="/captions/huong-dan-html.vi.vtt"
                   srclang="vi"
                   label="Tiếng Việt"
                   default>
            <p>
              Trình duyệt không hỗ trợ video HTML.
              <a href="/media/huong-dan-html.mp4">
                Mở tệp MP4
              </a>.
            </p>
          </video>
          <figcaption>
            Video giới thiệu cách đọc cấu trúc HTML và DOM.
          </figcaption>
        </figure>

        <p>
          Nếu không phát được,
          <a href="/media/huong-dan-html.mp4">
            mở video MP4 dưới dạng tệp riêng
          </a>
          hoặc
          <a href="/tai-lieu/huong-dan-html">
            đọc hướng dẫn đầy đủ dạng chữ
          </a>.
        </p>
      </section>

      <section aria-labelledby="steps-title">
        <h2 id="steps-title">Các bước thực hành chính</h2>
        <ol>
          <li>Tạo một tệp HTML có khai báo doctype.</li>
          <li>Thêm phần tử html, head và body theo cấu trúc hợp lệ.</li>
          <li>Đặt một tiêu đề h1 bên trong nội dung body.</li>
          <li>Mở DevTools để quan sát cây DOM được trình duyệt tạo ra.</li>
        </ol>
        <p>
          Bạn có thể hoàn thành bài tập bằng danh sách trên
          mà không cần xem hoặc nghe bất kỳ tệp media nào.
        </p>
      </section>
    </main>

    <footer>
      <p><a href="/tro-giup">Trung tâm trợ giúp</a></p>
    </footer>
  </body>
</html>
```

### 13.1. Phân tích thiết kế dự phòng

1. `audio` có trình phát gốc và **liên kết MP3 ở ngoài**; bản chữ ngắn được viết ngay trong HTML bằng `details`.
2. `video` có WebM/MP4 để tăng khả năng tương thích, `track` cho captions và `poster` hiển thị hình đại diện.
3. Video có **liên kết MP4 độc lập** cùng liên kết hướng dẫn chữ nằm ngoài `video`.
4. Danh sách `ol` đưa ra các bước cốt lõi; khi video tải lỗi, người học vẫn hiểu và thực hiện được thao tác.
5. Mọi liên kết dùng `href` thật, không yêu cầu JavaScript để điều hướng.
6. `figcaption` mô tả bối cảnh video nhưng không phải là transcript hoặc captions.
7. CSS giữ video không vượt quá chiều rộng vùng chứa; khi CSS bị lỗi, các phần tử HTML và liên kết vẫn hiển thị dưới kiểu mặc định.

**Giới hạn của mẫu:** Đoạn transcript trong `details` là ví dụ ngắn. Nếu audio thực tế có nội dung dài, cần xuất bản **bản chép lời đầy đủ và chính xác**; nếu video có bước quan trọng chỉ xuất hiện bằng hình ảnh, cần mô tả rõ trong trang `/tai-lieu/huong-dan-html` hoặc một phương án phù hợp khác. Không gọi một bản tóm tắt hai câu là “transcript đầy đủ”.

## 14. Kiểm thử đa chiều: không chỉ bấm Play

Một trang có video phát tốt trên máy người phát triển vẫn có thể gặp lỗi ở thiết bị khác. Hãy kiểm thử theo cả **truy cập nội dung** và **tải tài nguyên**.

| Tình huống thử | Cách thử | Kỳ vọng |
| --- | --- | --- |
| Trình duyệt thông thường | Mở trang, thử Play/Pause, tua và chỉnh âm lượng. | Bộ điều khiển dùng được; media phát đúng tệp. |
| Một nguồn không được hỗ trợ | Thử trình duyệt mục tiêu/định dạng khác. | `source` phù hợp có thể được chọn; nếu không, liên kết/bản chữ vẫn có. |
| Nguồn trả 404 | Chặn request hoặc thử URL lỗi trong môi trường test. | Không đánh đồng fallback trong `video` với thông báo lỗi; phương án chữ bên ngoài vẫn truy cập được. |
| Kết nối chậm, tiết kiệm dữ liệu | Giới hạn mạng trong DevTools. | Văn bản chính, liên kết và hướng dẫn không bị chặn sau việc tải video. |
| Tắt JavaScript | Vô hiệu hóa script rồi tải lại. | `controls` gốc, liên kết tệp và bản chữ vẫn hiện và có thể dùng. |
| Tắt CSS | Chặn stylesheet rồi tải lại. | Cấu trúc trang, tiêu đề, link, nội dung chữ vẫn có thứ tự đọc hợp lý. |
| Không bật âm thanh | Tắt âm/không dùng loa, thử video. | Captions chứa lời nói và âm thanh quan trọng; transcript có thể đọc. |
| Không nhìn được video | Dùng bản chữ/hướng dẫn thao tác. | Nội dung thiết yếu không phụ thuộc con trỏ hoặc vị trí trên khung hình. |
| Chỉ dùng bàn phím | Tab/Shift+Tab, Enter, điều khiển trình phát theo nền tảng. | Link ngoài media dùng được, focus có thể nhận biết; không bị bẫy. |
| Caption lỗi | Chặn tệp VTT hoặc đổi URL tạm trên test. | Phát hiện thiếu caption; transcript/hướng dẫn chữ vẫn sẵn có. |
| Kích thước màn hình nhỏ | Thu hẹp viewport, phóng to chữ. | Trình phát không che link; nội dung không tràn gây mất thao tác. |

### 14.1. Dùng DevTools để tìm lỗi thật

1. Mở **Network** và lọc tài nguyên media/caption; xác minh mã HTTP, URL đích, phản hồi máy chủ và dung lượng tải.
2. Kiểm tra thuộc tính `src`, các `source[src]` và `track[src]` trong **Elements**; so sánh với URL thật sau khi phân giải.
3. Nếu video không phát, xem lỗi trong **Console/Network**, kiểm tra codec và MIME type; đừng kết luận rằng trình duyệt không hỗ trợ `video`.
4. Nếu tua không hoạt động như mong đợi, kiểm tra việc máy chủ phục vụ tệp và request byte range; không vội sửa HTML trước khi biết lỗi phía máy chủ.
5. Kiểm tra các liên kết tới bản chữ: mở được trang, đọc được nội dung, không bị mắc vào vòng redirect hay yêu cầu quyền truy cập không phù hợp.
6. Thử trực tiếp từ bàn phím và trình đọc màn hình nếu có, vì kiểm tra tệp tải thành công **không chứng minh** người dùng có thể thao tác hoặc tiếp cận nội dung.

### 14.2. Kiểm tra DOM và trạng thái media cơ bản

```js
const video = document.querySelector("video");

if (video) {
  console.log("Nguồn hiện tại:", video.currentSrc);
  console.log("Đã có dữ liệu đến đâu:", video.readyState);
  console.log("Trạng thái mạng:", video.networkState);
  console.log("Lỗi media:", video.error);
}
```

`currentSrc` thể hiện URL nguồn hiện được dùng khi đã chọn; `readyState` và `networkState` phản ánh trạng thái theo mô hình của media element; `error` có thể cho biết lỗi ở phần tử. Các thuộc tính này có thể thay đổi trong lúc tải/phát và **không tự giải thích nguyên nhân** mà không có ngữ cảnh Network, codec và phản hồi máy chủ.

## 15. Những lỗi và ngộ nhận phổ biến

| Ngộ nhận hoặc lỗi | Vì sao rủi ro | Cách xử lý |
| --- | --- | --- |
| “Có chữ giữa `video` và `/video` thì tệp lỗi sẽ hiện chữ.” | Trình duyệt hỗ trợ `video` thường không hiển thị fallback đó khi nguồn hỏng. | Đặt link và bản chữ **ngoài** phần tử. |
| “Có nhiều `source` thì bất kỳ lỗi mạng nào cũng tự thử tệp tiếp.” | Hành vi sau lỗi tải/giải mã không bảo đảm như fallback định dạng. | Kiểm tra tất cả URL và cung cấp lựa chọn độc lập. |
| “Liên kết MP4 là đủ cho người không nghe/không nhìn.” | MP4 có thể vẫn không phát hoặc không truyền đạt nội dung theo dạng người dùng cần. | Thêm caption, transcript và hướng dẫn chữ khi phù hợp. |
| “Transcript và captions là một.” | Transcript là bản chữ liên tục; captions đồng bộ theo thời điểm phát. | Cung cấp đúng loại theo nhu cầu. |
| “Subtitle luôn ghi cả tiếng báo và tên người nói.” | Một bản dịch lời thoại không nhất thiết là captions đầy đủ. | Tạo captions có thông tin âm thanh quan trọng. |
| “`poster` là văn bản thay thế.” | Poster là ảnh đại diện, không truyền tải mô tả đầy đủ nội dung video. | Dùng phần chữ, transcript, hướng dẫn, mô tả theo ngữ cảnh. |
| “`preload="none"` nghĩa là không bao giờ tải.” | Đây là gợi ý, phụ thuộc triển khai và thao tác người dùng. | Kiểm tra Network và hành vi thực tế. |
| “Nên tự phát video có tiếng để người dùng chú ý.” | Có thể làm phiền, che âm thanh của công nghệ hỗ trợ hoặc bị chặn. | Ưu tiên phát theo yêu cầu, có điều khiển. |
| “`download` bảo đảm tệp được lưu.” | Browser, origin và header máy chủ có thể quyết định hành vi khác. | Đặt nhãn chính xác, kiểm tra thiết bị và cấu hình server. |
| “Tệp WebVTT có đuôi `.vtt` là chắc chắn hoạt động.” | Có thể sai cue/timestamp, 404, MIME, CORS, ngôn ngữ. | Kiểm tra nội dung tệp và thao tác bật caption. |
| “Tắt JavaScript rồi mới hiện link dự phòng bằng script.” | Link không thể xuất hiện khi script tắt. | Viết `a href` trong HTML gốc. |
| “Video có chú thích dưới ảnh là đủ thay transcript.” | Một câu chú thích không cung cấp nội dung dài hoặc bước thao tác. | Xuất bản bản chữ tương đương, đủ nội dung. |
| “HTML hợp lệ nghĩa là media dùng được.” | Validator không kiểm tra codec, quyền tải, file trên server. | Kiểm tra Network và phát thử trên thiết bị mục tiêu. |

## 16. Bài thực hành: thiết kế đường truy cập thay thế cho video hướng dẫn

**Tình huống.** Một trang công khai có video hướng dẫn “Cách tra cứu đơn hàng”. Các tệp/đường dẫn được **giả định đã tồn tại**:

```text
/media/tra-cuu.webm
/media/tra-cuu.mp4
/captions/tra-cuu.vi.vtt
/images/tra-cuu-poster.jpg
/huong-dan/tra-cuu
```

Nội dung thao tác chính:

1. Mở trang **Danh sách đơn hàng** tại `/don-hang`.
2. Trong ô **Mã đơn hàng**, nhập mã đã nhận khi đặt hàng.
3. Chọn **Tra cứu**.
4. Nếu kết quả báo **Không tìm thấy đơn hàng**, kiểm tra lại mã hoặc mở `/tro-giup` để yêu cầu hỗ trợ.

Trang cần:

- Phát được video qua phần tử gốc khi trình duyệt hỗ trợ nguồn phù hợp.
- Có captions tiếng Việt đồng bộ, bao gồm lời nói và âm thanh cảnh báo quan trọng.
- Có đường mở tệp MP4 riêng cho người muốn dùng trình phát khác.
- Có hướng dẫn **dạng chữ trong HTML**, không bắt buộc phát video.
- Giữ được liên kết và các bước khi tắt JavaScript/CSS; liên kết dùng được bằng bàn phím.

### 16.1. Yêu cầu thực hiện

1. Tạo `main`, `h1`, `section` có heading rõ cho video và hướng dẫn chữ.
2. Viết `video controls`, `poster`, `width`/`height` và hai `source` WebM/MP4.
3. Thêm `track kind="captions"`, `src` VTT, `srclang="vi"` và `label` tiếng Việt.
4. Ghi một đoạn fallback ngắn **bên trong** `video` cho môi trường không hỗ trợ phần tử.
5. Ghi **bên ngoài video** liên kết MP4 và liên kết tới `/huong-dan/tra-cuu`.
6. Viết `ol` gồm đủ bốn bước để người đọc vẫn làm được nhiệm vụ khi video không tải.
7. Giải thích sự khác biệt giữa việc trình duyệt không hỗ trợ `video`, không hỗ trợ WebM nhưng hỗ trợ MP4, và trường hợp nguồn MP4 trả 404.
8. Kiểm thử khi chặn video/VTT, tắt JavaScript, thu hẹp màn hình, chỉ dùng bàn phím và không bật âm thanh.

### 16.2. Một lời giải để tự đối chiếu

```html
<main>
  <h1>Tra cứu đơn hàng</h1>

  <section aria-labelledby="video-title">
    <h2 id="video-title">Xem video hướng dẫn</h2>

    <video controls preload="metadata"
           width="800" height="450"
           poster="/images/tra-cuu-poster.jpg">
      <source src="/media/tra-cuu.webm"
              type="video/webm">
      <source src="/media/tra-cuu.mp4"
              type="video/mp4">
      <track kind="captions"
             src="/captions/tra-cuu.vi.vtt"
             srclang="vi"
             label="Tiếng Việt"
             default>
      <p>
        Trình duyệt không hỗ trợ video HTML.
        <a href="/media/tra-cuu.mp4">Mở tệp MP4</a>.
      </p>
    </video>

    <p>
      Nếu video không phát,
      <a href="/media/tra-cuu.mp4">mở video MP4 riêng</a>
      hoặc
      <a href="/huong-dan/tra-cuu">đọc hướng dẫn dạng chữ</a>.
    </p>
  </section>

  <section aria-labelledby="steps-title">
    <h2 id="steps-title">Các bước tra cứu không cần video</h2>
    <ol>
      <li>Mở <a href="/don-hang">Danh sách đơn hàng</a>.</li>
      <li>Nhập mã đã nhận vào ô Mã đơn hàng.</li>
      <li>Chọn nút Tra cứu.</li>
      <li>
        Nếu thấy Không tìm thấy đơn hàng, kiểm tra mã hoặc
        <a href="/tro-giup">liên hệ hỗ trợ</a>.
      </li>
    </ol>
  </section>
</main>
```

```css
video {
  display: block;
  width: 100%;
  max-width: 800px;
  height: auto;
}
```

**Tự đối chiếu:**

- `<source>` cung cấp hai khả năng định dạng, nhưng **không bảo đảm** khắc phục lỗi server 404 hay tệp hỏng.
- Nội dung fallback bên trong `video` chỉ nhắm đến môi trường không hỗ trợ phần tử; hai liên kết ở **ngoài** luôn hiện như HTML.
- Bản hướng dẫn `ol` chứa đủ thao tác và thông báo lỗi cần biết, nên người dùng không cần nhìn khung video.
- `track` chỉ hữu ích khi tệp VTT hợp lệ, đúng ngôn ngữ, tải được và trình duyệt hỗ trợ.
- `controls` và các liên kết thật tạo đường thao tác gốc; CSS có thể lỗi mà cấu trúc còn nguyên.
- Nếu MP4 bị 404, liên kết MP4 cũng có thể lỗi; **bản chữ** là phương án độc lập. Đừng đánh dấu “hoàn thành” chỉ vì link có `href`: phải mở URL và kiểm tra phản hồi.

## 17. Tài liệu tra cứu

- [WHATWG HTML Living Standard — Video and audio](https://html.spec.whatwg.org/multipage/media.html): mô hình phần tử media, lựa chọn tài nguyên, trạng thái và điều khiển.
- [WHATWG HTML Living Standard — `source`](https://html.spec.whatwg.org/multipage/embedded-content.html#the-source-element): khai báo nguồn trong media.
- [WHATWG HTML Living Standard — `track`](https://html.spec.whatwg.org/multipage/media.html#the-track-element): track phụ đề/caption và metadata liên quan.
- [MDN — `<audio>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/audio): phần tử âm thanh, nguồn và fallback.
- [MDN — `<video>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/video): video, điều khiển, nguồn dự phòng và phụ đề.
- [MDN — `<track>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/track): loại track, ngôn ngữ và ví dụ WebVTT.
- [MDN — WebVTT](https://developer.mozilla.org/en-US/docs/Web/API/WebVTT_API): nội dung cue và định dạng phụ đề.
- [W3C WAI — Audio and video media](https://www.w3.org/WAI/media/av/): lập kế hoạch caption, transcript, audio description và các hình thức hỗ trợ truy cập.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp và cấu trúc; không thay thế thử codec, HTTP hoặc tính tương đương nội dung.

## Ghi nhớ

**Nội dung dự phòng nằm trong `audio`/`video` không bảo đảm hiện lên khi tệp media lỗi trong trình duyệt có hỗ trợ phần tử.** Hãy dùng `source` để cung cấp các định dạng tương đương, nhưng đồng thời đặt **liên kết mở media và bản chữ/hướng dẫn độc lập ở ngoài trình phát**. Với video có lời nói và âm thanh quan trọng, cung cấp captions bằng `track`/WebVTT; với thông tin cần hiểu hoặc thao tác khi không xem/nghe, cung cấp transcript hay hướng dẫn có đủ nội dung. Chọn `controls` gốc, tránh tự phát gây phiền, kiểm tra các URL/codec/track trên trình duyệt thực tế và bảo đảm nội dung HTML chính vẫn hữu ích khi tài nguyên tải chậm, bị chặn hoặc lỗi.
