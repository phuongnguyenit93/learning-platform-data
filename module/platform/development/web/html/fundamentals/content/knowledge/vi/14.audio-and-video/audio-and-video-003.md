# Nhiều phần tử source và lựa chọn định dạng được hỗ trợ

Một video hướng dẫn HTML có thể phát tốt trên máy tính của người biên soạn nhưng không phát được trên một điện thoại, trình duyệt cũ hoặc thiết bị chưa có bộ giải mã tương ứng. Lý do thường nằm ở **định dạng vùng chứa (container)**, **codec** và khả năng giải mã của môi trường phát. Trong HTML, phần tử `<source>` đặt bên trong `<video>` hoặc `<audio>` cho phép cung cấp **nhiều tệp ứng viên** để trình duyệt chọn một nguồn có thể sử dụng.

Bài học thuộc chương **Âm thanh và video** của module **WEB_HTML**: xây dựng nội dung HTML đúng ngữ nghĩa, dễ tiếp cận, đồng thời hiểu trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên sao cho trang vẫn hữu ích khi tải chậm hoặc gặp lỗi. Trọng tâm ở đây là cách tổ chức các phần tử `<source>`, chỉ rõ định dạng bằng `type`, hiểu những giới hạn của cơ chế lựa chọn và xây dựng nội dung dự phòng thực sự có thể sử dụng.

Sau khi hoàn thành, bạn có thể:

- Viết một phần tử `<video>` hoặc `<audio>` với nhiều phần tử con `<source>`.
- Phân biệt **container**, **codec**, **MIME type**, phần mở rộng tên tệp và trình duyệt hỗ trợ.
- Giải thích vai trò của `src` và `type` trên `<source>`, thứ tự ứng viên và việc trình duyệt thử chọn nguồn.
- Nhận biết giới hạn của fallback: không phải mọi lỗi mạng, lỗi giải mã hoặc chính sách tự phát đều tự động chuyển sang tệp khác.
- Cung cấp điều khiển, phụ đề, bản chép lời và liên kết dự phòng ngay trong HTML.
- Kiểm tra khả năng phát trong môi trường thật thông qua Network, Media/Console và những tình huống lỗi có chủ đích.

## 1. Vì sao cần nhiều nguồn âm thanh và video?

Không có một tổ hợp container/codec nào được bảo đảm phát trên **mọi** trình duyệt, hệ điều hành và thiết bị. Với video, có thể gặp tệp MP4 dùng H.264 và AAC, hoặc WebM dùng VP9 và Opus. Với âm thanh, có thể gặp MP3, AAC, Opus hoặc Vorbis trong những vùng chứa phù hợp.

Giả sử máy chủ có hai bản xuất của **cùng một bài giảng**:

- `/media/lesson.webm`: WebM, video VP9 và âm thanh Opus.
- `/media/lesson.mp4`: MP4, video H.264 và âm thanh AAC.

Thay vì chỉ liên kết một bản, bạn có thể cung cấp cả hai:

```html
<video controls width="960" height="540">
  <source src="/media/lesson.webm" type="video/webm">
  <source src="/media/lesson.mp4" type="video/mp4">

  Trình duyệt này không hỗ trợ phần tử video.
</video>
```

Trình duyệt có cơ hội kiểm tra các nguồn theo thứ tự và chọn **một nguồn mà nó cho rằng có thể phát**. Nó không ghép hình ảnh từ `lesson.webm` với âm thanh từ `lesson.mp4`: mỗi `<source>` trong ví dụ là **một tệp media hoàn chỉnh**.

Những URL và tên tệp trong bài chỉ minh họa. Muốn chạy thử thật, cần xuất đúng các tệp với codec được mô tả và đưa chúng lên máy chủ hoặc cấu hình môi trường phục vụ tệp.

### 1.1. Âm thanh cũng dùng cùng ý tưởng

```html
<audio controls preload="metadata">
  <source src="/audio/huong-dan.opus" type='audio/ogg; codecs="opus"'>
  <source src="/audio/huong-dan.mp3" type="audio/mpeg">

  Trình duyệt này không hỗ trợ phần tử audio.
</audio>
```

Ở đây, hai tệp cần chứa **cùng nội dung âm thanh**. Trình duyệt chọn một bản phù hợp; người dùng không cần tự xác định định dạng máy mình hỗ trợ.

Một lưu ý quan trọng: tệp có phần mở rộng `.opus` trong ví dụ được giả định sử dụng **container Ogg chứa codec Opus**, tương ứng với MIME `audio/ogg; codecs="opus"`. Nếu nguồn thực tế là một container khác, chẳng hạn WebM chứa Opus, phải sửa tên tệp, khai báo `type` và cấu hình máy chủ cho khớp. **Đuôi tệp không tự chứng minh codec.**

## 2. Container, codec và MIME type không phải cùng một thứ

Đây là nền tảng để chọn đúng `<source>`.

**Container** là cách đóng gói dữ liệu âm thanh, video, thông tin thời gian và các luồng khác vào tệp. **Codec** là phương pháp mã hóa/giải mã dữ liệu nghe nhìn bên trong. **MIME type** là nhãn mô tả loại tài nguyên để trình duyệt và máy chủ nhận biết.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Container | MP4, WebM, Ogg | Đóng gói các luồng media. |
| Video codec | H.264/AVC, VP9, AV1 | Mã hóa và giải mã khung hình. |
| Audio codec | AAC, Opus, Vorbis, MP3 | Mã hóa và giải mã âm thanh. |
| MIME type | `video/mp4`, `video/webm`, `audio/mpeg` | Nhận diện loại nội dung media. |
| Tham số `codecs` | `codecs="vp9, opus"` | Nêu rõ các codec mà nguồn media sử dụng, khi biết chắc. |
| Phần mở rộng | `.mp4`, `.webm`, `.mp3` | Gợi ý tên tệp; không phải chứng cứ đầy đủ về khả năng phát. |

Ví dụ, **hai tệp cùng có đuôi `.mp4` vẫn có thể dùng codec hoặc profile khác nhau**. Một thiết bị phát được tệp MP4 dùng H.264 không có nghĩa là nó phát được mọi video MP4 với bất kỳ codec hay cấu hình giải mã nào.

Một số tổ hợp thường gặp:

| Nội dung | Container/codec điển hình | Giá trị `type` minh họa |
| --- | --- | --- |
| Video + audio | WebM với VP9 + Opus | `video/webm` hoặc `video/webm; codecs="vp9, opus"` |
| Video + audio | MP4 với H.264 + AAC | `video/mp4` hoặc chuỗi `codecs` chính xác cho tệp |
| Audio | MP3 | `audio/mpeg` |
| Audio | Ogg với Opus | `audio/ogg; codecs="opus"` |
| Audio | MP4 với AAC | `audio/mp4; codecs="mp4a.40.2"`, khi cấu hình thực sự tương ứng |

Các tổ hợp này là **ví dụ kỹ thuật**, không phải cam kết hỗ trợ trên mọi thiết bị. Khả năng giải mã có thể phụ thuộc vào trình duyệt, phiên bản, phần cứng, hệ điều hành và cấu hình tệp.

### 2.1. Ý nghĩa của phần mở rộng trong thực tế

Nếu đội sản xuất chỉ nói “chúng tôi có file `video.mp4`”, bạn vẫn chưa đủ dữ kiện để khai báo chuỗi `codecs` chính xác. Cần biết tệp đã được **encode** bằng codec, profile và mức tương ứng nào. Nếu không chắc, có thể khai báo MIME ở mức container, ví dụ `type="video/mp4"`, rồi kiểm tra thực tế. Đừng viết một chuỗi codec chỉ vì sao chép từ ví dụ: thông tin sai có thể khiến trình duyệt bỏ qua nguồn dù tệp thực có thể phát.

Ở môi trường triển khai, header HTTP `Content-Type` do máy chủ trả về cũng cần phù hợp với **tài nguyên thực**, không chỉ với tên tệp.

## 3. Cấu trúc nhiều source trong video và audio

Bố cục khuyến nghị:

```html
<video controls preload="metadata"
       poster="/media/bai-giang-poster.webp"
       width="960" height="540">
  <source
    src="/media/bai-giang.webm"
    type='video/webm; codecs="vp9, opus"'>
  <source
    src="/media/bai-giang.mp4"
    type='video/mp4; codecs="avc1.42E01E, mp4a.40.2"'>

  Trình duyệt của bạn không hỗ trợ phần tử video.
</video>
```

Các phần tử có nhiệm vụ khác nhau:

- `<video>` xác định bộ phát video và các thuộc tính chung như `controls`, `poster`, `preload`, `width` và `height`.
- Mỗi `<source>` cung cấp **một URL ứng viên** bằng `src` cùng gợi ý loại media bằng `type`.
- Trình duyệt xét các ứng viên có trong phần tử media để chọn tài nguyên.
- Văn bản nằm trực tiếp trong `<video>` là **nội dung dự phòng cho trình duyệt không hỗ trợ phần tử video**, không phải thông báo lỗi bảo đảm hiển thị bất cứ khi nào tệp media không phát được.

**Cần tạo thật các file media đúng thông số đã khai báo.** Ví dụ chuỗi `avc1.42E01E` mô tả một cấu hình H.264 cụ thể; nếu bản MP4 của bạn được encode khác, chuỗi này có thể không đúng. Không được đoán chuỗi codec dựa trên phần mở rộng.

### 3.1. Đặt source theo thứ tự nào?

Trình duyệt thường xét các phần tử `<source>` **theo thứ tự trong HTML** và tìm một ứng viên được hỗ trợ. Vì vậy, thứ tự thể hiện mức ưu tiên dự kiến của người biên soạn.

Một chiến lược thực tế:

1. Đặt bản phù hợp với định hướng sản phẩm (chất lượng, dung lượng, mức hỗ trợ) trước.
2. Đặt bản có độ tương thích rộng hơn tiếp theo, **nếu thực tế đã thử trên các thiết bị mục tiêu**.
3. Bảo đảm mỗi bản có cùng nội dung chính, có âm thanh đúng kênh/ngôn ngữ và đồng bộ hình–tiếng.
4. Không thêm nhiều bản khác tên nhưng thực ra dùng cùng một tệp codec và cùng mức tương thích; điều đó không tạo fallback hữu ích.

Không có một thứ tự cố định “WebM luôn tốt hơn MP4” hoặc “MP4 luôn tốt hơn WebM”. Thứ tự cần xuất phát từ tập thiết bị hỗ trợ, kích thước thực tế của các tệp và dữ liệu kiểm thử.

### 3.2. Không dùng src trên video/audio nếu muốn các source con là danh sách chọn

Hai kiểu chỉ định nguồn:

```html
<!-- Kiểu một nguồn duy nhất -->
<video controls src="/media/bai-giang.mp4"></video>

<!-- Kiểu nhiều nguồn -->
<video controls>
  <source src="/media/bai-giang.webm" type="video/webm">
  <source src="/media/bai-giang.mp4" type="video/mp4">
</video>
```

Khi `<video>` hoặc `<audio>` có thuộc tính `src` riêng, trình duyệt ưu tiên tài nguyên từ thuộc tính đó, **không dùng danh sách `<source>` như các ứng viên thay thế theo cách mong đợi**.

Ví dụ gây nhầm lẫn:

```html
<!-- Không phù hợp nếu mục đích là fallback WebM -> MP4. -->
<video controls src="/media/chi-co-mot-ban.mp4">
  <source src="/media/ban-khac.webm" type="video/webm">
</video>
```

Nếu mục đích là chọn trong nhiều định dạng, hãy **bỏ `src` trên phần tử cha** và đặt mỗi URL trong `<source>`.

## 4. type giúp trình duyệt bỏ qua ứng viên không phù hợp

`type` là **gợi ý MIME**. Trình duyệt có thể dựa vào nó để đánh giá khả năng hỗ trợ trước khi yêu cầu tải toàn bộ tài nguyên, nhờ đó tránh tải vô ích một tệp mà nó chắc chắn không giải mã được.

Ví dụ video:

```html
<video controls>
  <source src="/media/bai-hoc.webm"
          type='video/webm; codecs="vp9, opus"'>
  <source src="/media/bai-hoc.mp4"
          type='video/mp4; codecs="avc1.42E01E, mp4a.40.2"'>
</video>
```

Ví dụ audio:

```html
<audio controls>
  <source src="/audio/bai-hoc.ogg"
          type='audio/ogg; codecs="vorbis"'>
  <source src="/audio/bai-hoc.mp3"
          type="audio/mpeg">
</audio>
```

Có ba mức độ khai báo cần hiểu:

- **Có MIME và chuỗi codec chính xác:** trình duyệt có nhiều thông tin hơn để đánh giá khả năng phát trước khi tải.
- **Chỉ có MIME của container:** trình duyệt biết loại tệp ở mức tổng quát nhưng có thể cần xem thêm dữ liệu mới biết codec thực.
- **Không có `type`:** trình duyệt có thể cần thử tải hoặc kiểm tra tài nguyên để biết định dạng, gây thêm công việc mạng tùy cách triển khai.

`type` không **chuyển mã** tệp và cũng không bảo đảm phát thành công. Nếu viết `type="video/mp4"` trong khi URL trả một trang lỗi HTML, browser không thể biến HTML thành video. Nếu chuỗi codecs quá cụ thể nhưng không đúng với tệp, trình duyệt có thể bỏ qua một nguồn thực chất phát được.

### 4.1. Cú pháp của codecs trong thuộc tính type

Giá trị `type` có thể chứa dấu ngoặc kép bên trong tham số `codecs`. Trong HTML, dùng dấu nháy đơn cho toàn bộ thuộc tính giúp mã dễ đọc:

```html
<source
  src="/media/demo.webm"
  type='video/webm; codecs="vp9, opus"'>
```

Cũng có thể escape dấu ngoặc kép bên trong một giá trị được bao bằng dấu ngoặc kép, nhưng phải viết đúng cú pháp HTML. Chuỗi `codecs` không phải một danh sách các **tệp dự phòng**: nó mô tả những codec **bên trong cùng một nguồn media**.

### 4.2. Trình duyệt quyết định “được hỗ trợ” như thế nào?

Để phát thành công, nhiều điều kiện phải cùng đáp ứng:

- Trình duyệt nhận biết container và codec thực.
- Trình duyệt/hệ điều hành/thiết bị có bộ giải mã phù hợp.
- File không hỏng, thông tin thời gian và cấu trúc container hợp lệ.
- Máy chủ cho phép truy cập và gửi dữ liệu đúng.
- Chính sách an toàn, mạng và cài đặt phát media cho phép hoạt động.
- Nếu có mã hóa bảo vệ nội dung/DRM, các cơ chế và quyền bổ sung cũng phải phù hợp; khai báo `type` không tự giải quyết DRM.

Vì thế, “MIME được hỗ trợ” và “tệp chắc chắn phát từ đầu đến cuối” là hai mức khẳng định khác nhau.

## 5. Quy trình lựa chọn source và giới hạn của fallback

Xem một media element có các nguồn theo thứ tự:

```text
<video>
  ├── source A: video/webm, VP9 + Opus
  ├── source B: video/mp4, H.264 + AAC
  └── nội dung dự phòng cho phần tử video
</video>
```

Sơ đồ khái niệm:

```text
Trình duyệt nhận phần tử video
             |
             v
   Xét ứng viên theo thứ tự
             |
       +-----+------+
       | Hỗ trợ?    |
       +-----+------+
        |         |
       Không      Có thể
        |         |
        v         v
    Ứng viên    Thử tải và
    tiếp theo   phân tích/phát
                  |
           +------+------+
           |             |
         Phát được     Gặp lỗi
           |             |
           v             v
      Dùng nguồn      Xử lý lỗi,
      đã chọn         có thể xét
                      ứng viên khác
                      tùy giai đoạn
                      và trình duyệt
```

Đây là sơ đồ **giải thích ở mức ý tưởng**, không phải biểu diễn đầy đủ thuật toán chuẩn của mọi trình duyệt.

### 5.1. Các trường hợp có thể bỏ qua source

Trình duyệt có thể bỏ qua một ứng viên khi:

- Giá trị `type` cho biết định dạng/codec mà môi trường hiện tại không hỗ trợ.
- URL không hợp lệ hoặc không thể dùng trong ngữ cảnh hiện tại.
- Tài nguyên trả lỗi hoặc nội dung không được giải mã như một media hợp lệ.

Khi sử dụng nhiều `<source>` con, trình duyệt có cơ chế thử các ứng viên. Tuy nhiên, đừng hứa với người học rằng **bất cứ lỗi mạng hay lỗi phát ở bất cứ thời điểm nào cũng tự động chuyển sang tệp tiếp theo**. Một nguồn đã được chọn và đang phát có thể dừng giữa chừng do mất mạng; lỗi giải mã xuất hiện muộn, quyền truy cập, redirect hoặc chính sách bảo mật có thể tạo hành vi khác nhau. Nên kiểm tra đúng tình huống sản phẩm cần hỗ trợ.

### 5.2. Các nguồn không được phát đồng thời

Khác với một playlist, nhiều `<source>` ở đây là **các phương án cho một nội dung**. Người dùng không chọn “phát lần lượt video A rồi video B”. Nếu muốn playlist nhiều bài, cần xây dựng cấu trúc danh sách và điều hướng riêng, hoặc dùng JavaScript chỉ khi nó thật sự cần thiết.

### 5.3. Định dạng dự phòng không thay thế nội dung dự phòng

Nếu cả WebM và MP4 đều không phát được, người dùng vẫn cần cách tiếp cận bài học:

- Bản chép lời HTML của nội dung lời nói.
- Hình ảnh hoặc mô tả văn bản cho thao tác minh họa quan trọng.
- Liên kết đến file media trực tiếp để người dùng thử ứng dụng phát khác, khi điều đó phù hợp và được phép.
- Thông báo/tài liệu hướng dẫn khi tệp bị lỗi, không có quyền truy cập hoặc hết hạn.

Không nên chỉ trông chờ vào văn bản nằm bên trong `<video>`, vì phần lớn trình duyệt hiện đại hỗ trợ **phần tử video** ngay cả khi chúng không phát được **nguồn cụ thể**.

## 6. Ví dụ hoàn chỉnh với hai định dạng video, phụ đề và bản chép lời

Một trang HTML có thể có nội dung nền tảng, bộ phát video đa nguồn, phụ đề và liên kết bản chép lời độc lập:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Bài học HTML có video, phụ đề và bản chép lời.">
  <title>HTML và DOM – Video minh họa</title>
  <style>
    body {
      max-width: 56rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }
    video {
      display: block;
      max-width: 100%;
      height: auto;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Đến nội dung chính</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Các bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Trình duyệt tạo cây DOM như thế nào?</h1>
    <p>
      Trình duyệt phân tích HTML để xây dựng cây phần tử.
      Video dưới đây minh họa ví dụ đơn giản.
    </p>

    <figure>
      <video
        controls
        preload="metadata"
        poster="/media/dom-poster.webp"
        width="960"
        height="540">
        <source
          src="/media/dom.webm"
          type='video/webm; codecs="vp9, opus"'>
        <source
          src="/media/dom.mp4"
          type='video/mp4; codecs="avc1.42E01E, mp4a.40.2"'>
        <track
          kind="captions"
          src="/media/dom.vi.vtt"
          srclang="vi"
          label="Phụ đề tiếng Việt"
          default>
        Trình duyệt không hỗ trợ phần tử video.
      </video>
      <figcaption>
        Video 1. Từ mã HTML đến cấu trúc cây DOM.
      </figcaption>
    </figure>

    <section aria-labelledby="phuong-an-khac">
      <h2 id="phuong-an-khac">Đọc nội dung nếu không xem được video</h2>
      <p>
        <a href="/tai-lieu/dom-transcript.html">
          Đọc bản chép lời và mô tả thao tác trong video
        </a>.
      </p>
      <p>
        Hoặc thử <a href="/media/dom.mp4">mở bản video MP4</a>
        bằng ứng dụng phát phù hợp.
      </p>
    </section>
  </main>
</body>
</html>
```

Các điểm quan trọng:

1. Mã HTML chính của bài học và phần giới thiệu **không phụ thuộc JavaScript**.
2. `<video controls>` cung cấp điều khiển phát cơ bản của trình duyệt; không dùng autoplay có âm thanh.
3. Hai `<source>` là hai bản xuất của cùng nội dung; chuỗi codecs **phải khớp với tệp thật**.
4. `<track kind="captions">` liên kết tệp phụ đề WebVTT. Tệp `.vtt__ phải tồn tại và có nội dung đúng, không chỉ có tên.
5. `<figcaption>` đặt tên và ngữ cảnh cho video; nó không thay thế phụ đề hoặc bản chép lời.
6. Hai liên kết bên ngoài video vẫn có trong DOM và vẫn đọc được khi phần tử video không có nguồn phát được.
7. `width="960" height="540"` giúp trình duyệt dự trù tỷ lệ khung hình 16:9 trước khi media tải xong; CSS làm video co theo màn hình hẹp.

**Ràng buộc triển khai:** Các URL `/media/dom.webm`, `/media/dom.mp4`, `/media/dom.vi.vtt`, `/media/dom-poster.webp` và `/tai-lieu/dom-transcript.html` chỉ mang tính minh họa. Để trang thật hoạt động, phải cung cấp các tệp này, xác minh codec/định dạng, đường dẫn, phụ đề và quyền truy cập. Liên kết đến bản chép lời không giúp ích nếu chính trang đích trả lỗi.

### 6.1. Ví dụ một tệp WebVTT cho phụ đề

```vtt
WEBVTT

00:00:00.000 --> 00:00:03.500
Trình duyệt nhận các thẻ HTML từ tài liệu.

00:00:03.500 --> 00:00:07.200
Sau đó trình duyệt xây dựng cây DOM.
```

Đây chỉ là đoạn mẫu. Với bài giảng thật, thời gian phải khớp với tiếng nói, lời phụ đề phải thể hiện nội dung cần thiết và, khi phù hợp, cả âm thanh phi lời nói có ý nghĩa. Tệp phụ đề cần được phục vụ đúng định dạng, thường với MIME `text/vtt`.

Một đường dẫn `track` sai không nhất thiết ngăn video phát, nhưng người dùng cần phụ đề sẽ mất khả năng tiếp cận. Do vậy, khi kiểm thử phải kiểm tra **cả media lẫn track**.

## 7. Ví dụ hoàn chỉnh với hai định dạng âm thanh

Một bài nghe có thể dùng Ogg Opus và MP3 làm ứng viên. Đi kèm là bản chép lời ngay bên dưới, dễ truy cập khi âm thanh không phát được.

```html
<section aria-labelledby="bai-nghe-title">
  <h2 id="bai-nghe-title">Bài nghe: HTML ngữ nghĩa</h2>

  <audio controls preload="metadata">
    <source
      src="/audio/html-semantics.ogg"
      type='audio/ogg; codecs="opus"'>
    <source
      src="/audio/html-semantics.mp3"
      type="audio/mpeg">
    Trình duyệt không hỗ trợ phần tử audio.
  </audio>

  <details>
    <summary>Đọc bản chép lời bài nghe</summary>
    <p>
      HTML ngữ nghĩa giúp xác định phần nội dung chính,
      điều hướng, tiêu đề và những nhóm nội dung theo chủ đề.
    </p>
  </details>
</section>
```

Ở đây:

- `<audio>` không cần `poster` hay thuộc tính `width`/`height` của video.
- Hai `<source>` cần chứa **cùng bài nghe**.
- `<details>` và `<summary>` cung cấp cơ chế mở/đóng bằng HTML; không cần JavaScript để đọc bản chép lời.
- Bản chép lời là **nội dung văn bản thực tế**, chứ không chỉ là dòng "Không hỗ trợ audio".
- Nếu trình duyệt hỗ trợ audio nhưng không phát được hai file, phần bản chép lời bên ngoài `<audio>` vẫn tiếp cận được.

### 7.1. Khi nào cần nhiều file hơn?

Một sản phẩm có thể cân nhắc xuất thêm các phiên bản:

- Âm thanh: Opus/Ogg và MP3, hoặc AAC/MP4, tùy thiết bị cần hỗ trợ.
- Video: WebM và MP4 với những codec/profile đã kiểm chứng.
- Độ phân giải hoặc bitrate khác nhau: cần thiết kế riêng khi muốn tối ưu mạng chậm. **Nhiều source trong HTML không tự cung cấp adaptive bitrate streaming**.

Không nên tạo thêm tệp khi chưa xác định được thiết bị sử dụng, chi phí lưu trữ hoặc yêu cầu chất lượng. Mục đích của nhiều source là **tương thích định dạng**, không phải một giải pháp toàn diện cho mọi vấn đề hiệu năng mạng.

## 8. Điều gì xảy ra khi trình duyệt tải tài nguyên?

Khi trình duyệt phân tích HTML, nó tạo DOM và nhận diện `<audio>`, `<video>` cùng các `<source>` con. Sau đó, media element thực hiện quá trình chọn tài nguyên và có thể phát sinh yêu cầu tải. Thời điểm tải dữ liệu, lượng dữ liệu được nhận và bộ đệm phụ thuộc vào thuộc tính, chính sách trình duyệt và điều kiện mạng.

### 8.1. preload chỉ là gợi ý

```html
<video controls preload="none" width="960" height="540">
  <source src="/media/video.webm" type="video/webm">
  <source src="/media/video.mp4" type="video/mp4">
</video>
```

Các giá trị thông dụng:

| Giá trị | Ý định của người viết | Giới hạn |
| --- | --- | --- |
| `preload="none"` | Gợi ý không tải sẵn media trước khi cần phát. | Trình duyệt có thể vẫn cần một số dữ liệu trong trường hợp nhất định. |
| `preload="metadata"` | Gợi ý chỉ lấy thông tin cơ bản như thời lượng, kích thước và metadata. | Không cam kết chỉ tải đúng một lượng byte cố định. |
| `preload="auto"` | Cho phép trình duyệt chủ động tải thêm dữ liệu nếu phù hợp. | Trình duyệt vẫn có thể giới hạn vì mạng, tiết kiệm dữ liệu hoặc thiết lập người dùng. |

`preload` không làm thay đổi định dạng được hỗ trợ. Thêm nguồn MP4 đúng codec vẫn cần thiết nếu nguồn WebM không được thiết bị hỗ trợ, bất kể `preload` là gì.

Nếu dùng `autoplay`, trình duyệt có thể áp dụng chính sách tự phát và thay đổi cách tải; nhiều môi trường chặn autoplay có âm thanh. Với nội dung học tập, **`controls` và quyền chủ động phát của người dùng** thường phù hợp hơn.

### 8.2. HTTP và khả năng tua video

Khi media được yêu cầu qua HTTP(S), máy chủ cần phục vụ tệp cùng dữ liệu và header hợp lệ. Một số trình duyệt sử dụng **yêu cầu Range** để chỉ lấy phần byte cần thiết, chẳng hạn khi người dùng tua tới đoạn giữa video:

```http
GET /media/dom.mp4 HTTP/1.1
Host: hoc-html.example
Range: bytes=1000000-
```

Máy chủ hỗ trợ yêu cầu này có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Content-Range: bytes 1000000-1999999/5000000
Content-Length: 1000000
```

Đây là ví dụ minh họa về **partial content**, không phải dữ liệu thực từ máy chủ. Khả năng tua, tải nhanh đến đoạn cần xem và phát lại có thể được cải thiện khi máy chủ hỗ trợ Range phù hợp và file có cấu trúc thuận lợi cho truyền phát.

Nếu máy chủ không hỗ trợ Range, điều đó **không luôn đồng nghĩa video không thể phát**, nhưng khả năng tua và hiệu suất có thể kém hơn trong một số môi trường. Cần kiểm tra trên hạ tầng và thiết bị mục tiêu.

### 8.3. MIME từ HTML và MIME từ máy chủ

Ví dụ `<source type="video/mp4">` khai báo loại mong đợi trong HTML. Khi tải, máy chủ nên trả `Content-Type: video/mp4` cho tệp MP4 thực. Sự khác biệt giữa hai lớp có thể gây lỗi khó tìm:

| HTML khai báo | Phản hồi thực tế | Vấn đề |
| --- | --- | --- |
| `video/mp4` | `video/mp4`, nội dung H.264/AAC hợp lệ | Cấu hình nhất quán; vẫn cần codec được hỗ trợ. |
| `video/mp4` | `text/html`, nội dung là trang 404/đăng nhập | Trình duyệt không nhận được tệp video mong muốn. |
| `audio/mpeg` | `application/octet-stream` chứa MP3 | Có thể phát ở một số môi trường, nhưng MIME chưa rõ ràng; nên cấu hình đúng. |
| `video/webm` | `video/webm` nhưng codec không được hỗ trợ | Container đúng không bảo đảm giải mã được nội dung. |

Đừng “chữa” một tệp lỗi bằng cách chỉ sửa `type` trong HTML. Phải kiểm tra tệp thật, header và khả năng giải mã.

## 9. Nhiều nguồn không có nghĩa là tự chữa mọi lỗi

Phân biệt những nhóm lỗi sau:

### 9.1. Không hỗ trợ định dạng

Nếu trình duyệt không nhận biết nguồn đầu tiên nhưng hỗ trợ nguồn tiếp theo, nó có thể bỏ qua nguồn đầu và sử dụng bản sau. Đây chính là tình huống `<source>` dự kiến giải quyết.

### 9.2. HTTP 404, 403 hoặc trả trang đăng nhập

Nguồn media có thể có URL đúng cú pháp nhưng máy chủ không trả file:

- `404 Not Found`: không có tệp tại URL.
- `403 Forbidden`: người xem không có quyền truy cập.
- Redirect tới trang đăng nhập hoặc `200 OK` nhưng trả HTML thay vì media.
- URL hết hạn hoặc cookie xác thực không còn hiệu lực.

Với trường hợp này, phải sửa đường dẫn, quyền hoặc phản hồi server. Việc bổ sung một ứng viên codec khác **không thay thế được dữ liệu bị thiếu**. Nếu một bản được phục vụ ở URL khác và còn hoạt động, hành vi fallback tùy giai đoạn chọn nguồn; không nên coi đó là giải pháp xác thực.

### 9.3. Mạng gián đoạn giữa lúc đang phát

Một media đã bắt đầu phát có thể bị ngừng do mạng yếu hoặc mất kết nối. Trình duyệt có thể chờ thêm dữ liệu, báo lỗi hoặc dừng phát. Nó không nhất thiết tự chuyển sang `<source>` khác, vì hai bản có thể có cấu trúc thời gian/codec khác nhau và việc chuyển tiếp không phải lúc nào cũng giữ được vị trí phát.

Giữ bản chép lời và các nội dung quan trọng trong HTML để người học không bị mất toàn bộ bài.

### 9.4. Chính sách và bối cảnh an toàn

Các yếu tố khác có thể ảnh hưởng:

- Trình duyệt có thể chặn **mixed content** khi trang HTTPS cố tải tài nguyên HTTP.
- Chính sách `Content-Security-Policy` của trang, đặc biệt `media-src`, có thể hạn chế nguồn được phép tải.
- Nguồn ngoài origin thường **có thể phát bằng media element** mà không cần cấu hình CORS để JavaScript đọc phản hồi; tuy nhiên các tính năng cần truy cập dữ liệu qua API/canvas hoặc dùng `crossorigin` có quy tắc và yêu cầu CORS riêng.
- Một số file được bảo vệ bằng cơ chế DRM cần khả năng và quyền riêng; nhiều source thông thường không tự cung cấp quyền giải mã.
- Cài đặt người dùng, quyền phát media, tiết kiệm dữ liệu hoặc giới hạn của thiết bị có thể ảnh hưởng hành vi.

Đặt `type` đúng là cần thiết nhưng không phải đủ để bỏ qua các chính sách bảo mật hoặc quyền truy cập này.

## 10. Khả năng tiếp cận: chọn đúng file vẫn chưa đủ

Một bộ phát hoạt động với nhiều định dạng chưa chắc phục vụ tốt người dùng không nghe được âm thanh, không nhìn thấy hình ảnh, hoặc chỉ dùng bàn phím.

### 10.1. Điều khiển, tên và bối cảnh

```html
<section aria-labelledby="huong-dan-title">
  <h2 id="huong-dan-title">Video: Cách tạo liên kết HTML</h2>
  <p>Video dài khoảng ba phút, minh họa cú pháp a và href.</p>

  <video controls width="800" height="450">
    <source src="/media/links.webm" type="video/webm">
    <source src="/media/links.mp4" type="video/mp4">
    <track kind="captions" src="/media/links.vi.vtt"
           srclang="vi" label="Phụ đề tiếng Việt" default>
    Trình duyệt không hỗ trợ video.
  </video>

  <p><a href="/tai-lieu/links-transcript.html">
    Đọc bản chép lời và mô tả thao tác
  </a></p>
</section>
```

Đặt tiêu đề hiển thị trước media giúp người dùng hiểu họ sắp phát gì. `controls` cho phép người dùng chủ động phát, dừng, tua và điều chỉnh âm lượng theo mức hỗ trợ của trình duyệt.

### 10.2. Phụ đề khác với bản chép lời

- `<track kind="captions">` cung cấp phụ đề đồng bộ thời gian; cần bao gồm lời nói và những âm thanh quan trọng mà người không nghe được vẫn cần hiểu.
- `kind="subtitles"` thường dùng bản dịch hoặc lời thoại bằng ngôn ngữ khác; không hoàn toàn đồng nghĩa captions mô tả mọi âm thanh cần thiết.
- **Bản chép lời** là văn bản đầy đủ, có thể đọc với thiết bị hỗ trợ hoặc khi tệp media lỗi.
- Với video chứa thao tác trực quan không được nói thành lời, bản chép lời có thể cần **mô tả thao tác/hình ảnh quan trọng**, hoặc một phương án mô tả âm thanh phù hợp.

Không dùng `<figcaption>` để thay thế toàn bộ các yêu cầu này: figcaption chỉ chú thích nội dung trong figure.

### 10.3. Tránh autoplay ngoài ý muốn

Tự động phát âm thanh gây khó khăn cho người dùng công nghệ hỗ trợ và người cần kiểm soát môi trường nghe. Nhiều trình duyệt hạn chế autoplay có tiếng. Với bài học, ưu tiên `controls` và **để người học chủ động phát**. Nếu có yêu cầu autoplay đặc thù, cần xem xét thuộc tính `muted`, `playsinline` trên thiết bị di động, chính sách trình duyệt và việc người dùng có thể dừng dễ dàng; không được giả định nó hoạt động đồng nhất.

### 10.4. Không phụ thuộc vào chữ trong video để truyền tải mọi thông tin

Nếu video có một dòng mã quan trọng hiện trên màn hình nhưng không được đọc thành tiếng, người nghe bằng trình đọc màn hình hoặc người không xem video có thể bỏ lỡ. Nên đưa mã vào **đoạn HTML `<pre><code>`** hoặc trang mô tả độc lập:

```html
<p>Ví dụ về liên kết được nhắc tới trong video:</p>
<pre><code>&lt;a href="/bai-hoc"&gt;Xem bài học&lt;/a&gt;</code></pre>
```

Văn bản này vẫn xuất hiện khi video không tải, không phát, hoặc JavaScript bị tắt.

## 11. Tìm lỗi bằng Developer Tools và API trình duyệt

### 11.1. Quy trình kiểm tra thủ công

1. **Kiểm tra HTML:** xác nhận `<audio>` hoặc `<video>` có các `<source>` đúng thứ tự; không đặt `src` trên cha nếu muốn dùng nhiều nguồn con.
2. **Kiểm tra tệp thật:** tệp WebM/MP4/MP3/Ogg đã tồn tại chưa, kích thước có hợp lý không, codec và thời lượng có đúng không?
3. **Kiểm tra Network:** xem URL đã yêu cầu, status HTTP, redirect, `Content-Type`, phạm vi `Range`/`Content-Range` nếu có, và tệp thực sự được trả về.
4. **Kiểm tra Console/Media:** tìm thông báo kiểu media không hỗ trợ, lỗi giải mã hoặc lỗi tải. Tên bảng Media/Developer Tools khác nhau giữa trình duyệt.
5. **Thử những trình duyệt mục tiêu:** kiểm tra trên ít nhất một môi trường hỗ trợ mỗi nhánh dự kiến; không kết luận từ một máy đang phát được WebM.
6. **Chặn từng nguồn:** trong môi trường thử nghiệm, chặn nguồn đầu và quan sát phản ứng; phân biệt lỗi do định dạng với lỗi HTTP và lỗi giữa lúc đang phát.
7. **Kiểm tra phụ đề:** mở chức năng bật/tắt captions trên trình phát, xác minh tệp VTT tải được và đồng bộ với tiếng.
8. **Tắt JavaScript và mạng chậm:** xác nhận tiêu đề, phần giới thiệu, bản chép lời, đường liên kết media trực tiếp vẫn có thể đọc; kiểm tra media có thể bắt đầu phát khi mạng chậm và thông báo lỗi khi không phát.
9. **Thử bàn phím:** dùng Tab/Shift+Tab và Enter/Space theo cách điều khiển trình duyệt hỗ trợ; bảo đảm không có điều khiển tự viết chỉ chạy bằng chuột.

Lưu ý: khi một `<source>` bị bỏ qua do `type` không hỗ trợ, **có thể không có yêu cầu HTTP** dành cho URL đó. Vì vậy, việc một tệp không xuất hiện ở tab Network không tự có nghĩa URL sai.

### 11.2. Xem nguồn đang được chọn qua JavaScript

Phần sau chỉ dùng để **chẩn đoán**, không cần thiết để HTML phát media:

```javascript
const video = document.querySelector("video");

if (video) {
  video.addEventListener("loadedmetadata", () => {
    console.log("Nguồn đang dùng:", video.currentSrc);
    console.log("Thời lượng (giây):", video.duration);
    console.log("Khung hình:", video.videoWidth, video.videoHeight);
  });

  video.addEventListener("error", () => {
    console.log("Không tải/phát được media:", video.error?.code);
  });
}
```

- `currentSrc` là URL mà media element **đã chọn** (có thể rỗng trước khi chọn xong).
- `duration` có thể chưa xác định hoặc là `Infinity` với một số loại nội dung phát trực tiếp.
- `videoWidth`/`videoHeight` mô tả kích thước video nội tại khi metadata sẵn sàng.
- `error` trên media element cung cấp thông tin lỗi ở mức API, nhưng không phải mọi lý do chi tiết đều được bộc lộ nhất quán.

Đoạn mã này **không tự đổi sang source khác**. Nếu xây dựng một cơ chế đổi nguồn chủ động bằng JavaScript, việc thay danh sách nguồn và gọi `load()` có thể khởi tạo lại quá trình chọn tài nguyên, làm gián đoạn phát/vị trí tua. Cần thiết kế và kiểm tra riêng; không đưa cơ chế đó vào trang cơ bản nếu hai nguồn HTML đã đáp ứng yêu cầu.

### 11.3. Thăm dò hỗ trợ định dạng bằng canPlayType

Để tìm hiểu trình duyệt hiện tại **dự đoán** khả năng phát một MIME/codec, có thể dùng `canPlayType()`:

```javascript
const thu = document.createElement("video");

console.log(
  thu.canPlayType('video/webm; codecs="vp9, opus"')
);
console.log(
  thu.canPlayType('video/mp4; codecs="avc1.42E01E, mp4a.40.2"')
);
```

Kết quả có thể là chuỗi rỗng `""` (không hỗ trợ), `"maybe"` (có thể hỗ trợ) hoặc `"probably"` (khả năng cao). Đây **không phải cam kết phát thành công**; URL lỗi, file hỏng, chính sách hoặc vấn đề codec cụ thể vẫn có thể khiến việc phát thất bại.

Với nhu cầu bình thường, bạn **không cần JavaScript này** để chọn tệp: `<source>` cùng `type` đã cung cấp cơ chế lựa chọn sẵn của HTML.

## 12. Lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao không đúng | Cách sửa |
| --- | --- | --- |
| Chỉ cung cấp một file định dạng ít được hỗ trợ | Một số thiết bị không có codec phù hợp | Xuất thêm bản tương thích đã được kiểm thử và khai báo nhiều `<source>`. |
| Cho rằng `.mp4` luôn phát được | MP4 là container, codec/profile vẫn có thể không được hỗ trợ | Xác định cấu hình encode và thử trên thiết bị mục tiêu. |
| Khai báo `type` hoặc `codecs` không đúng tệp | Trình duyệt có thể bỏ qua nguồn hoặc phát lỗi | Dựa trên thông số file thực, không đoán từ đuôi. |
| Vừa đặt `src` trên `<video>` vừa đặt nhiều `<source>` | Danh sách nguồn con không được dùng như fallback mong đợi | Bỏ `src` ở cha và đặt URL vào các source con. |
| Xem nhiều source như playlist | Chỉ một nguồn được chọn để phát nội dung | Tạo danh sách bài riêng nếu muốn phát nhiều bài. |
| Nghĩ lỗi giữa chừng chắc chắn tự đổi tệp | Chuyển codec/URL khi đang phát có nhiều giới hạn | Có nội dung dự phòng và thử lỗi thực; xử lý nâng cao riêng nếu cần. |
| Chỉ có văn bản fallback bên trong `<video>` | Không xuất hiện trong nhiều trường hợp element hỗ trợ nhưng file không phát | Thêm bản chép lời và liên kết bên ngoài media element. |
| Không có `controls`, chỉ dùng sự kiện chuột tự viết | Người dùng bàn phím/thiết bị hỗ trợ khó điều khiển | Bắt đầu với điều khiển tích hợp và kiểm tra bàn phím. |
| Thêm captions nhưng không có tệp VTT thật | Người xem cần phụ đề không nhận được thông tin | Cung cấp VTT hợp lệ, đúng ngôn ngữ và đồng bộ thời gian. |
| URL trả HTML đăng nhập hoặc 404 thay video | MIME/nguồn thực không phù hợp | Kiểm tra status, redirect, quyền, `Content-Type` và dữ liệu. |
| Tạo nhiều nguồn chỉ khác độ phân giải rồi kỳ vọng tự thích ứng theo băng thông | Nhiều source thông thường không phải adaptive streaming | Thiết kế cơ chế phát thích ứng riêng khi thực sự cần. |
| Cho rằng `preload="none"` ngăn mọi yêu cầu mạng | Preload là gợi ý, trình duyệt có chính sách riêng | Đo trong Network và tránh kết luận tuyệt đối. |
| Đặt video lớn mà không có kích thước dự trù | Bố cục có thể dịch chuyển khi metadata tải xong | Dùng `width`/`height` và CSS responsive. |

## 13. Bài thực hành: hai định dạng video và bản nghe dự phòng

**Bối cảnh:** Nhóm nội dung muốn đăng bài "HTML ngữ nghĩa" cho người học trên máy tính và điện thoại. Nhóm có hai bản video của **cùng một nội dung** dài ba phút: `/media/html-semantics.webm` (WebM, VP9/Opus) và `/media/html-semantics.mp4` (MP4, H.264/AAC); đồng thời có hai bản âm thanh của phần thuyết minh: `/audio/html-semantics.ogg` (Ogg/Opus) và `/audio/html-semantics.mp3` (MP3). Tệp `/media/html-semantics.vi.vtt` chứa captions tiếng Việt. Bản chép lời có tại `/tai-lieu/html-semantics-transcript.html`. Đây là các **đường dẫn và file giả định dành cho thực hành**; nếu chạy thử cần tạo/cung cấp dữ liệu thật.

### Yêu cầu

1. Tạo tài liệu HTML có `<!doctype html>`, `<html lang="vi">`, `<title>`, `<main>`, `<h1>` và đoạn giới thiệu mục tiêu bài học.
2. Tạo `<video controls preload="metadata" width="960" height="540">` với hai `<source>` theo thứ tự WebM rồi MP4. Dùng `type` mô tả đúng container; chỉ thêm chuỗi `codecs` nếu biết chắc cấu hình tệp.
3. Thêm `<track kind="captions">` với `src` là file VTT tiếng Việt, `srclang="vi"` và nhãn rõ ràng.
4. Thêm liên kết tới bản chép lời **bên ngoài video** để khi media không phát được vẫn có nội dung học.
5. Tạo `<audio controls>` với hai nguồn Ogg/Opus và MP3. Không đặt `src` trên thẻ audio hoặc video nếu đã dùng source con.
6. Dùng CSS giúp video không tràn màn hình hẹp; giải thích vì sao cặp width/height hỗ trợ bố cục ổn định trước khi media tải.
7. Trong Developer Tools, xác minh URL media được chọn, `Content-Type`, khả năng phát, phụ đề và điều khiển bàn phím.
8. Trong **môi trường thử nghiệm**, thay nguồn WebM bằng một định dạng có `type` chắc chắn không được hỗ trợ, rồi quan sát trình duyệt có chọn MP4 không. Sau đó thử một tệp MP4 trả 404 và ghi lại sự khác biệt giữa **không hỗ trợ codec** và **nguồn bị lỗi mạng**.
9. Tắt JavaScript và kiểm tra tiêu đề, liên kết bản chép lời cùng nội dung chữ vẫn xuất hiện, kể cả khi các file media không tải.

### Tự đối chiếu sau khi hoàn thành

- Mỗi phần tử `<source>` có URL và khai báo loại dữ liệu **khớp với tệp thật**.
- Không có thuộc tính `src` trên `<video>` hoặc `<audio>` khi muốn trình duyệt chọn nhiều source con.
- Thứ tự source thể hiện ưu tiên, không phải playlist.
- Phụ đề VTT là tài nguyên độc lập cần được kiểm tra như video/audio.
- Bản chép lời nằm **ngoài** media element, nên không biến mất chỉ vì browser hiểu thẻ video nhưng không phát được file.
- Phần nội dung chính không phụ thuộc vào JavaScript; video có controls và kích thước dự trù hợp lý.
- Khi MP4 có đúng codec nhưng URL trả 404, vấn đề là **không có dữ liệu hợp lệ**, không phải chỉ là chọn sai type.

### Câu hỏi kiểm tra hiểu biết

1. Sự khác biệt giữa container MP4 và codec H.264 là gì?
2. Vì sao `type="video/mp4"` không bảo đảm file chắc chắn phát được?
3. Browser xử lý nhiều source như một playlist hay các phương án cùng nội dung?
4. Điều gì có thể xảy ra nếu bạn vừa viết `<video src="a.mp4">` vừa thêm `<source src="b.webm">`?
5. Tại sao không nên đặt toàn bộ phương án dự phòng trong phần văn bản bên trong `<video>`?
6. `preload="metadata"` có buộc trình duyệt chỉ tải metadata không?
7. Phụ đề `<track>` khác bản chép lời ở điểm nào?
8. `canPlayType()` trả `"probably"` có bảo đảm video không gặp lỗi mạng không?

**Gợi ý trả lời:** (1) MP4 đóng gói media, H.264 mã hóa luồng video. (2) Codec/profile, file, máy chủ và môi trường phát còn có thể không phù hợp. (3) Các phương án để chọn một nguồn. (4) `src` trên video được ưu tiên, danh sách con không được dùng như fallback mong đợi. (5) Văn bản đó dành cho trường hợp trình duyệt không hỗ trợ phần tử video, không bảo đảm hiện khi file lỗi. (6) Không, chỉ là gợi ý. (7) Captions đồng bộ theo thời gian, bản chép lời là nội dung văn bản có thể đọc độc lập. (8) Không.

## 14. Ghi nhớ

- Đặt **nhiều `<source>` bên trong `<audio>` hoặc `<video>`** để trình duyệt chọn một tệp có định dạng được hỗ trợ.
- `src` nêu URL của mỗi ứng viên; `type` giúp trình duyệt đánh giá loại media và, nếu được khai báo chính xác, codec.
- **Container, codec và MIME không đồng nghĩa**; một phần mở rộng tệp không bảo đảm khả năng giải mã.
- Thứ tự source biểu thị **ưu tiên lựa chọn**, không phải thứ tự phát playlist. Nhiều source không tự bảo đảm chuyển tiếp khi mạng lỗi hoặc phát bị gián đoạn.
- Cần kiểm tra **tệp thực, header HTTP, đường dẫn, codec và trình duyệt mục tiêu**; không chỉ kiểm tra cú pháp HTML.
- `controls`, captions, bản chép lời và các liên kết dự phòng **bên ngoài media element** giúp bài học dễ tiếp cận và hữu ích khi nguồn media tải chậm hoặc không phát được.

