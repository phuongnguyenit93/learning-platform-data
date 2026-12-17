# controls và các thao tác phát cơ bản

Khi đưa một bản ghi âm hoặc video vào trang HTML, điều quan trọng không chỉ là làm cho tệp phát được. Người dùng cần **bắt đầu, tạm dừng, nghe/xem lại một đoạn, điều chỉnh âm thanh và biết khi nào nội dung kết thúc**. Với nhiều người, việc điều khiển bằng bàn phím, trình đọc màn hình hoặc các thiết bị khác còn quan trọng hơn giao diện có đẹp hay không.

HTML cung cấp hai phần tử media là `<audio>` và `<video>`. Chỉ cần thuộc tính **`controls`**, trình duyệt có thể hiển thị bộ điều khiển phát cơ bản mà không cần bạn tự viết JavaScript. Giao diện thực tế phụ thuộc trình duyệt, hệ điều hành, kích thước khung và khả năng của tệp.

Bài này thuộc chương **Âm thanh và video** của module **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách trình duyệt phân tích trang thành DOM và tải tài nguyên để nội dung chính vẫn hữu ích khi mạng chậm hoặc tài nguyên gặp lỗi. Trọng tâm là dùng điều khiển gốc trước, hiểu những thao tác phát phổ biến, rồi mới cân nhắc bổ sung mã JavaScript.

Sau khi học, bạn có thể:

1. Tạo phần tử `audio` và `video` với `controls`, nguồn media và văn bản liên quan.
2. Giải thích cách phát, tạm dừng, tua đến thời điểm khác, chỉnh âm lượng, tắt tiếng, đổi tốc độ và phát lại.
3. Phân biệt `controls`, `autoplay`, `muted`, `loop`, `preload`, `poster` và `playsinline`.
4. Dùng API `HTMLMediaElement` cho các thao tác cơ bản mà không bỏ qua lỗi phát hoặc trạng thái tải.
5. Cung cấp phụ đề, bản chép lời và đường dẫn dự phòng để nội dung có thể tiếp cận hơn.
6. Kiểm thử khi JavaScript không chạy, nguồn phát không hỗ trợ, mạng tải chậm hoặc người dùng chỉ sử dụng bàn phím.

## 1. Hai phần tử media và vai trò của `controls`

`<audio>` dành cho nội dung âm thanh như bài giảng, bản ghi phỏng vấn hoặc phát âm từ vựng. `<video>` dành cho hình ảnh chuyển động, có thể kèm âm thanh, như video hướng dẫn hoặc minh họa thao tác.

~~~html
<audio controls src="/media/gioi-thieu-html.mp3">
  Trình duyệt của bạn không hỗ trợ phần tử audio.
</audio>
~~~

~~~html
<video controls
       src="/media/gioi-thieu-html.mp4"
       width="800"
       height="450">
  Trình duyệt của bạn không hỗ trợ phần tử video.
</video>
~~~

Khi có `controls`, trình duyệt tạo giao diện điều khiển theo khả năng của nó. Người dùng thường gặp nút phát/tạm dừng, thanh tiến trình và tùy chọn âm lượng; video có thể có thao tác toàn màn hình, còn điều chỉnh tốc độ phát có thể nằm trong menu. **Không có một bộ nút giống hệt ở mọi trình duyệt.**

| Thành phần | Vai trò | Có cần JavaScript để điều khiển cơ bản? |
| --- | --- | --- |
| `<audio>` | Đưa nguồn âm thanh vào tài liệu. | Không, nếu sử dụng `controls` và trình duyệt hỗ trợ tệp. |
| `<video>` | Đưa nguồn video vào tài liệu. | Không, nếu sử dụng `controls` và trình duyệt hỗ trợ tệp. |
| `controls` | Yêu cầu trình duyệt hiển thị các điều khiển phát gốc. | Không. |
| `src` hoặc các `<source>` | Xác định nguồn tệp media. | Không. |
| `<track>` | Liên kết phụ đề/chú thích hoặc dữ liệu văn bản đồng bộ với video/audio theo loại track. | Không cần JavaScript để cung cấp track chuẩn, nhưng giao diện chọn track tùy trình duyệt. |

**Lưu ý:** `controls` không tạo ra tệp media và không bảo đảm phát thành công. Máy chủ phải cung cấp tệp thật, định dạng/codec phải được trình duyệt hỗ trợ và kết nối mạng phải cho phép tải dữ liệu cần thiết.

## 2. Tạo audio có thể phát và dừng bằng HTML

Một bài học luyện nghe có thể trình bày:

~~~html
<section aria-labelledby="audio-heading">
  <h2 id="audio-heading">Nghe lời giới thiệu về HTML</h2>
  <p>Đoạn ghi âm giải thích HTML dùng để mô tả cấu trúc nội dung.</p>

  <audio controls preload="metadata">
    <source src="/media/html-introduction.mp3" type="audio/mpeg">
    <source src="/media/html-introduction.ogg" type="audio/ogg">
    Trình duyệt không hỗ trợ phần tử audio.
  </audio>

  <p>
    <a href="/media/html-introduction.mp3">
      Mở hoặc tải bản ghi âm giới thiệu HTML (MP3)
    </a>
  </p>
</section>
~~~

Ở đây:

- `h2` và `p` giúp người dùng biết đang nghe nội dung gì; không bắt họ phải đoán từ tên tệp.
- `controls` cho phép người dùng chủ động bắt đầu hoặc tạm dừng.
- `preload="metadata"` gợi ý chỉ tải phần dữ liệu cần thiết để biết thông tin như thời lượng ban đầu, thay vì ưu tiên tải toàn bộ tệp ngay.
- Các `source` cho phép trình duyệt thử những nguồn media phù hợp với khả năng hỗ trợ. `type` là gợi ý kiểu MIME, không phải công cụ chuyển đổi định dạng.
- Liên kết ngoài `audio` là một con đường bổ sung để mở hoặc tải file, kể cả khi giao diện media không hiển thị như mong đợi.

Văn bản đặt **bên trong `audio`** là nội dung dự phòng cho môi trường không nhận diện phần tử audio. Nếu trình duyệt **có hỗ trợ phần tử audio nhưng không phát được một codec hoặc tệp bị lỗi**, nội dung con này **không nhất thiết hiện ra**. Vì thế, liên kết dự phòng đặt **bên ngoài phần tử** sẽ đáng tin cậy hơn nếu cần luôn có phương án truy cập.

Không nên biến toàn bộ trang thành một nút `div onclick` tự dựng chỉ để phát audio. Dùng cấu trúc gốc với `controls` thường đơn giản, phù hợp bàn phím và ít phụ thuộc vào JavaScript hơn.

## 3. Tạo video với điều khiển, poster và phụ đề

Ví dụ một video hướng dẫn:

~~~html
<section aria-labelledby="video-heading">
  <h2 id="video-heading">Video: tạo trang HTML đầu tiên</h2>
  <p>Video trình bày cách thêm doctype, head và body.</p>

  <video controls
         preload="metadata"
         poster="/images/video-html-poster.jpg"
         width="800"
         height="450">
    <source src="/media/create-html-page.mp4" type="video/mp4">
    <source src="/media/create-html-page.webm" type="video/webm">
    <track kind="captions"
           src="/captions/create-html-page.vi.vtt"
           srclang="vi"
           label="Tiếng Việt"
           default>
    Trình duyệt không hỗ trợ phần tử video.
  </video>

  <p>
    <a href="/media/create-html-page.mp4">
      Mở hoặc tải video tạo trang HTML (MP4)
    </a>
  </p>
</section>
~~~

Trong ví dụ, `poster` là ảnh đại diện trước khi video phát (hoặc khi chưa có khung hình hiển thị, tùy tình huống), giúp người dùng nhận diện bài học. `width` và `height` hỗ trợ trình duyệt tính khung hình và giảm xê dịch bố cục; có thể dùng CSS để co giãn trên thiết bị nhỏ.

~~~css
video {
  display: block;
  max-width: 100%;
  height: auto;
}
~~~

`track kind="captions"` liên kết đến tệp văn bản đồng bộ dùng cho phụ đề/chú thích tiếng Việt. Phụ đề và bản chép lời được giải thích chi tiết hơn ở phần sau.

**Phân biệt `poster` với `alt`:** `video` không có thuộc tính `alt` tương tự `img`. Ảnh poster không thay thế cho tên bài, bản chép lời, phụ đề hay phần giải thích nội dung video. Hãy đặt tên video bằng heading, đoạn dẫn và văn bản có ngữ nghĩa xung quanh; không đưa nội dung quan trọng chỉ vào poster.

## 4. `controls` là thuộc tính Boolean

Trong HTML, `controls` là **thuộc tính Boolean**: **có mặt** nghĩa là bật điều khiển; **vắng mặt** nghĩa là không yêu cầu điều khiển gốc.

~~~html
<!-- Đúng: có điều khiển -->
<audio src="/media/lesson.mp3" controls></audio>

<!-- Cũng bật điều khiển -->
<audio src="/media/lesson.mp3" controls=""></audio>

<!-- Vẫn bật, không phải tắt -->
<audio src="/media/lesson.mp3" controls="false"></audio>

<!-- Không khai báo điều khiển gốc -->
<audio src="/media/lesson.mp3"></audio>
~~~

`controls="false"` **không tắt** điều khiển, vì chuỗi “false” không được diễn giải như giá trị Boolean `false` trong cú pháp thuộc tính HTML. Muốn không có `controls`, phải **bỏ thuộc tính**.

Với mục đích học tập và hầu hết nội dung media chính, nên để `controls` xuất hiện để người dùng có cách tự phát và dừng. Chỉ bỏ nó khi bạn **thật sự cung cấp một giao diện điều khiển thay thế đầy đủ và dễ tiếp cận**, hoặc khi nội dung có mục đích không yêu cầu tương tác trực tiếp và vẫn đáp ứng nhu cầu người dùng.

### Những thuộc tính thường đi cùng `controls`

| Thuộc tính | Áp dụng | Ý nghĩa / điều cần nhớ |
| --- | --- | --- |
| `controls` | Audio, video | Hiển thị bộ điều khiển gốc. |
| `autoplay` | Audio, video | Yêu cầu tự phát khi có thể; thường bị chính sách trình duyệt hoặc tùy chọn người dùng hạn chế, đặc biệt với âm thanh. |
| `muted` | Audio, video | Đặt trạng thái tắt tiếng mặc định. Là thuộc tính Boolean. |
| `loop` | Audio, video | Tự phát lại từ đầu sau khi kết thúc, khi áp dụng được. Là thuộc tính Boolean. |
| `preload="none"` | Audio, video | Gợi ý không tải trước dữ liệu media. |
| `preload="metadata"` | Audio, video | Gợi ý chỉ tải dữ liệu cần thiết để biết thời lượng, kích thước hoặc metadata. |
| `preload="auto"` | Audio, video | Cho phép trình duyệt cân nhắc tải trước nhiều dữ liệu hơn. |
| `poster` | Video | URL ảnh đại diện hiển thị trong các trạng thái phù hợp trước khi phát. |
| `width`/`height` | Video | Khai báo kích thước khung hiển thị nội tại để hỗ trợ bố cục. |
| `playsinline` | Video | Gợi ý video phát ngay trong vị trí của nó, thay vì bắt buộc toàn màn hình trong các môi trường áp dụng. |

`preload` là **gợi ý**, không phải cam kết về số byte được tải. Trình duyệt có thể điều chỉnh theo tiết kiệm dữ liệu, pin, tình trạng mạng và chính sách của nó. `autoplay` có thể làm hành vi tải dữ liệu khác với `preload` được khai báo. Không dựa vào `preload="none"` như một bảo đảm rằng không có yêu cầu mạng nào được gửi đi.

## 5. Các thao tác phát cơ bản mà người dùng cần

Với giao diện gốc từ `controls`, thao tác cụ thể có thể trông khác nhau. Tuy nhiên, mục tiêu của từng thao tác tương đối ổn định:

| Thao tác | Người dùng muốn | Điều cần hiểu |
| --- | --- | --- |
| **Play / Phát** | Bắt đầu hoặc tiếp tục nghe/xem. | Chỉ thành công nếu trình duyệt cho phép phát và nguồn media có thể sử dụng. |
| **Pause / Tạm dừng** | Dừng tạm thời tại vị trí hiện tại. | Không phải đặt thời điểm về 0; người dùng thường có thể phát tiếp từ vị trí cũ. |
| **Seek / Tua** | Chuyển đến một mốc thời gian khác. | Khả năng tua phụ thuộc metadata, dữ liệu đã tải và nguồn có hỗ trợ tìm đến mốc đó. |
| **Mute / Tắt tiếng** | Tắt âm thanh mà vẫn có thể tiếp tục phát hình. | Khác với tạm dừng video hoặc đặt âm lượng hệ thống. |
| **Volume / Âm lượng** | Điều chỉnh độ lớn âm thanh. | Kiểu điều khiển và mức hỗ trợ có thể khác theo thiết bị. |
| **Playback speed / Tốc độ** | Nghe nhanh hoặc chậm hơn bình thường. | Không phải mọi UI gốc đều hiển thị lựa chọn tốc độ. |
| **Fullscreen / Toàn màn hình** | Xem video trong vùng hiển thị lớn. | Tính khả dụng phụ thuộc trình duyệt, thiết bị và loại nội dung. |
| **Replay / Phát lại** | Xem từ đầu sau khi kết thúc. | Có thể phát lại qua điều khiển gốc hoặc đưa vị trí về 0 rồi phát. |

### Phát và tạm dừng khác dừng hẳn

Trong HTMLMediaElement, có phương thức `play()` và `pause()`, nhưng **không có phương thức `stop()` tương đương nút Stop của một số máy nghe nhạc**. Nếu ứng dụng cần thao tác “Dừng và trở về đầu”, có thể phối hợp `pause()` với `currentTime = 0` khi nguồn có thể tua:

~~~javascript
const media = document.querySelector("audio");

if (media) {
  media.pause();
  // Chỉ đưa về đầu nếu nguồn hỗ trợ tua về mốc 0.
  if (media.seekable.length > 0) {
    const firstAvailable = media.seekable.start(0);
    if (firstAvailable <= 0 && media.seekable.end(0) >= 0) {
      media.currentTime = 0;
    }
  }
}
~~~

Không nên khẳng định mọi luồng âm thanh trực tiếp đều có thể tua về 0. Với luồng trực tiếp hoặc media chưa có metadata, có thể không có vùng thời gian hợp lệ để tua như một tệp ghi sẵn.

### Giữ quyền chủ động cho người dùng

Với bài học, podcast hoặc video hướng dẫn, để người dùng **tự bấm phát** thường là lựa chọn thân thiện hơn tự phát ngay khi trang mở. Nội dung tự phát có âm thanh có thể gây bất ngờ, làm người dùng khó tập trung và xung đột với trình đọc màn hình. Nếu có âm thanh phát tự động kéo dài, cần đặc biệt chú ý cơ chế tạm dừng, dừng hoặc điều chỉnh âm lượng độc lập theo yêu cầu tiếp cận phù hợp.

## 6. `autoplay` không bảo đảm phát được

Ví dụ có yêu cầu tự phát:

~~~html
<video autoplay muted playsinline loop
       width="640" height="360"
       poster="/images/intro-poster.jpg">
  <source src="/media/short-intro.mp4" type="video/mp4">
</video>
~~~

Trình duyệt thường hạn chế phát tự động **có âm thanh** nếu người dùng chưa tương tác. Video đã tắt tiếng có nhiều khả năng được phép tự phát hơn trong một số môi trường, nhưng còn tùy chính sách, cài đặt người dùng, tình trạng tiết kiệm dữ liệu, trạng thái tab và thiết bị. `playsinline` có thể cần để tránh video chiếm toàn màn hình ở một số trình duyệt di động; nó **không đảm bảo autoplay**.

Không nên thiết kế bài giảng mà người học chỉ có thể xem được khi autoplay thành công. Với nội dung học tập:

~~~html
<video controls preload="metadata"
       poster="/images/intro-poster.jpg"
       width="640" height="360">
  <source src="/media/short-intro.mp4" type="video/mp4">
</video>
~~~

Việc giữ `controls` và bỏ `autoplay` giúp người học quyết định lúc nào bắt đầu. Nếu ứng dụng có nút phát riêng, gọi `play()` **ngay khi người dùng kích hoạt nút**, xử lý trường hợp lời gọi bị từ chối; không mặc định `play()` luôn thành công.

### `muted` và `loop` không phải điều khiển thay thế

~~~html
<audio controls muted loop>
  <source src="/media/practice.mp3" type="audio/mpeg">
</audio>
~~~

`muted` đặt âm thanh ban đầu ở trạng thái tắt tiếng; `loop` phát lại khi kết thúc nếu thích hợp. Cả hai không thay `controls`: một tệp đã bật `muted` vẫn cần người dùng có cách bật tiếng, tạm dừng hoặc điều chỉnh phát nếu nội dung thực sự để nghe.

`muted="false"` và `loop="false"` **không tắt** hai thuộc tính Boolean này. Muốn bỏ tắt tiếng mặc định hoặc phát lặp trong HTML nguồn, hãy **bỏ thuộc tính tương ứng**.

## 7. Nguồn media, định dạng và trường hợp tải lỗi

Một phần tử media có thể dùng `src` trực tiếp hoặc chứa nhiều `source`:

~~~html
<audio controls preload="metadata">
  <source src="/media/bai-giang.opus" type="audio/ogg">
  <source src="/media/bai-giang.mp3" type="audio/mpeg">
  Trình duyệt không hỗ trợ phần tử audio.
</audio>
~~~

~~~html
<video controls width="800" height="450">
  <source src="/media/demo.webm" type="video/webm">
  <source src="/media/demo.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ phần tử video.
</video>
~~~

Trình duyệt thường chọn nguồn mà nó tin là có thể phát, dựa trên `type` và khả năng thực tế. Tuy nhiên, **phần mở rộng `.mp4` hay `.webm` không đủ để đảm bảo hỗ trợ**: codec âm thanh/video bên trong container cũng quan trọng. `type` nên khớp với định dạng thực, và máy chủ phải trả MIME type thích hợp.

Ví dụ `type="video/mp4"` không tự chuyển một tệp chứa codec không hỗ trợ thành tệp có thể phát; cần mã hóa media bằng công cụ phù hợp trước khi triển khai. Không nên đổi tên phần mở rộng tệp để “sửa” codec.

### Khả năng tải và tua phụ thuộc phản hồi của máy chủ

Một số trình duyệt có thể cần **HTTP range requests** để tua hiệu quả trong tệp lớn hoặc phát tiếp khi tải dở. Máy chủ/CDN cần phục vụ media theo cách phù hợp với trình duyệt và loại nguồn. Khi thao tác tua lỗi, không chỉ kiểm tra JavaScript: hãy xem URL, status HTTP, `Content-Type`, khả năng tải từng đoạn, chuyển hướng, quyền truy cập và dữ liệu nguồn.

Nếu media bị lỗi giữa chừng, bộ điều khiển gốc không tự biến thành bản chép lời. Vì vậy, nên có **thông tin thay thế ngoài phần tử media**, đặc biệt với nội dung học tập.

### Đường dẫn dự phòng nên luôn nhìn thấy

~~~html
<audio controls>
  <source src="/media/bai-giang.mp3" type="audio/mpeg">
  Không hỗ trợ phần tử audio.
</audio>
<p>
  <a href="/media/bai-giang.mp3">
    Mở bản ghi âm bài giảng HTML (MP3)
  </a>
</p>
~~~

Liên kết có tên rõ nghĩa vẫn có giá trị khi script lỗi và cho phép thử mở media trong một trình duyệt hoặc ứng dụng khác. Tuy nhiên, nếu chính URL MP3 lỗi hoặc không có quyền truy cập, liên kết đó **cũng không phát được tệp**. Bản chép lời hoặc nội dung HTML tương đương mới giúp người dùng tiếp nhận kiến thức khi không thể nghe âm thanh.

## 8. Phụ đề, bản chép lời và khả năng tiếp cận

Điều khiển phát là thiết yếu nhưng **không đủ** nếu chỉ một số người mới tiếp nhận được âm thanh/hình. Người dùng khiếm thính có thể cần phụ đề hoặc bản chép lời; người khiếm thị có thể cần phần mô tả thông tin thị giác quan trọng; người học ở nơi ồn ào có thể muốn đọc thay vì nghe.

### Phụ đề/chú thích đồng bộ với `track`

~~~html
<video controls preload="metadata" width="800" height="450">
  <source src="/media/tao-trang-html.mp4" type="video/mp4">
  <track kind="captions"
         src="/captions/tao-trang-html.vi.vtt"
         srclang="vi"
         label="Phụ đề tiếng Việt"
         default>
</video>
~~~

Tệp `.vtt` thường dùng định dạng **WebVTT**. Ví dụ nội dung một tệp VTT:

~~~text
WEBVTT

00:00:00.000 --> 00:00:03.000
Xin chào, hôm nay chúng ta tạo trang HTML đầu tiên.

00:00:03.000 --> 00:00:07.000
[Tiếng gõ bàn phím] Bắt đầu bằng khai báo doctype.
~~~

Với `kind="captions"`, nội dung nên có lời nói và **những âm thanh quan trọng để hiểu nội dung**, không chỉ lời thoại nếu thông tin âm thanh khác có ý nghĩa. `kind="subtitles"` thường dành cho việc trình bày lời thoại dưới dạng chữ, như khi chuyển từ một ngôn ngữ sang ngôn ngữ khác; phân loại cụ thể phụ thuộc mục tiêu và dữ liệu của tệp.

`srclang="vi"` khai báo ngôn ngữ track, `label` là tên hiển thị trong danh sách lựa chọn khi có, `default` gợi ý track bật mặc định. `default` không bảo đảm phụ đề sẽ được hiển thị trong mọi môi trường, vì người dùng hoặc trình duyệt có thể có tùy chọn riêng.

### Bản chép lời cho âm thanh

Với bài giảng audio, nên cung cấp **bản chép lời** (transcript) bằng HTML thật:

~~~html
<h2>Bài nghe: phần tử HTML</h2>
<audio controls src="/media/phan-tu-html.mp3"></audio>

<details>
  <summary>Đọc bản chép lời bài nghe</summary>
  <p>
    Người dẫn: Phần tử HTML thường có thẻ mở, nội dung và thẻ đóng.
  </p>
  <p>
    Người dẫn: Một số phần tử rỗng, chẳng hạn img, không có thẻ đóng.
  </p>
</details>
~~~

`details` và `summary` là tương tác HTML gốc; người dùng có thể mở nội dung transcript mà không cần JavaScript. Trong một bài thực tế, transcript phải **đúng và đầy đủ** so với bản ghi âm, không dùng hai câu minh họa như thay thế cho bài nghe dài.

### Video có thông tin chỉ xuất hiện bằng hình

Nếu video chỉ rõ vị trí một nút mà không lời thuyết minh, phụ đề lời nói **không tự mô tả được chi tiết thị giác ấy**. Hãy bổ sung lời dẫn giải hoặc mô tả bằng HTML, và cân nhắc giải pháp mô tả âm thanh phù hợp khi nội dung yêu cầu. Ví dụ, thay vì chỉ nói “Bấm nút này”, nói “Chọn tab Elements ở hàng tab phía trên Developer Tools”.

**Nguyên tắc:** `controls` giúp người dùng điều khiển *thời điểm* nghe/xem; phụ đề, transcript và mô tả giúp người dùng nhận được *thông tin* ngay cả khi không tiếp cận được một kênh cảm giác.

## 9. API JavaScript: phát, tạm dừng và đọc trạng thái

Phần tử `audio` và `video` trong DOM chia sẻ nhiều thuộc tính/phương thức của **`HTMLMediaElement`**:

| API | Dùng để | Ghi chú |
| --- | --- | --- |
| `media.play()` | Yêu cầu bắt đầu/tiếp tục phát. | Trả về Promise trong các trình duyệt hiện đại; có thể bị từ chối. |
| `media.pause()` | Tạm dừng. | Không tự đưa về đầu. |
| `media.paused` | Đọc trạng thái hiện đang tạm dừng hay không. | Boolean. |
| `media.currentTime` | Đọc/đặt vị trí hiện tại, tính bằng giây. | Việc đặt phụ thuộc khả năng tua và dữ liệu nguồn. |
| `media.duration` | Đọc thời lượng media, tính bằng giây. | Có thể là `NaN` khi chưa biết, hoặc `Infinity` với một số nguồn. |
| `media.muted` | Đọc/đặt trạng thái tắt tiếng. | Boolean trong JavaScript. |
| `media.volume` | Đọc/đặt âm lượng trong khoảng 0–1. | Không bảo đảm mọi thiết bị cho phép ứng dụng thay đổi âm lượng. |
| `media.playbackRate` | Đọc/đặt hệ số tốc độ phát. | 1 là bình thường; hỗ trợ và giới hạn tốc độ tùy môi trường. |
| `media.ended` | Kiểm tra đã đến cuối nguồn hay chưa. | Có thể không hữu ích với luồng không có điểm kết thúc. |

### Ví dụ phát/tạm dừng bằng một nút bổ sung

Vẫn giữ `controls` để người dùng có giao diện gốc:

~~~html
<audio id="lesson-audio" controls preload="metadata">
  <source src="/media/lesson.mp3" type="audio/mpeg">
</audio>

<button id="toggle-audio" type="button">
  Phát bài nghe
</button>
<p id="play-message" role="status"></p>
~~~

~~~javascript
const audio = document.querySelector("#lesson-audio");
const toggle = document.querySelector("#toggle-audio");
const message = document.querySelector("#play-message");

if (audio && toggle && message) {
  function updateButton() {
    toggle.textContent = audio.paused
      ? "Phát bài nghe"
      : "Tạm dừng bài nghe";
  }

  toggle.addEventListener("click", async () => {
    if (!audio.paused) {
      audio.pause();
      message.textContent = "Đã tạm dừng.";
      return;
    }

    try {
      await audio.play();
      message.textContent = "Đang phát bài nghe.";
    } catch (error) {
      message.textContent =
        "Chưa thể phát. Hãy kiểm tra nguồn âm thanh và thử lại.";
      console.error("Không phát được:", error);
    }
  });

  audio.addEventListener("play", updateButton);
  audio.addEventListener("pause", updateButton);
  audio.addEventListener("ended", updateButton);
  updateButton();
}
~~~

Đây là một nút **bổ sung** nhằm học API, không phải ví dụ thay thế hoàn toàn trình điều khiển gốc. Nút HTML có thể nhận focus và kích hoạt bằng bàn phím; văn bản của nó cũng thay đổi theo trạng thái media. `role="status"` hỗ trợ công nghệ đọc màn hình thông báo trạng thái ngắn.

Điểm quan trọng: gọi `audio.play()` trong hành động click thực của người dùng và **xử lý Promise bị từ chối**. Lỗi có thể do chính sách autoplay/phát, nguồn không hỗ trợ, lỗi mạng, hoặc quá trình phát bị gián đoạn. Không tự thông báo “Đang phát” ngay trước khi biết lời gọi phát đã hoàn tất bước yêu cầu thành công.

Sự kiện `play` và `pause` cũng xuất hiện nếu người dùng thao tác ngay trên bộ điều khiển gốc. Nhờ đó tên nút ngoài được đồng bộ với trạng thái media, tránh hai giao diện nói trái nhau.

## 10. Tua đến một thời điểm: `currentTime` và `duration`

`currentTime` là vị trí phát hiện tại tính bằng **giây**. Chẳng hạn, khi tệp audio dài 120 giây:

~~~javascript
audio.currentTime = 30; // Yêu cầu chuyển đến mốc 00:30
~~~

Điều này không có nghĩa trình duyệt chắc chắn chuyển được đến 30 giây. Với nguồn trực tiếp, tệp chưa có dữ liệu, hoặc máy chủ không hỗ trợ tải đoạn cần thiết, phạm vi tua có thể bị giới hạn.

### Đừng sử dụng `duration` trước khi có metadata

Ngay sau khi tạo DOM, `duration` có thể chưa xác định:

~~~javascript
const player = document.querySelector("#lesson-audio");

if (player) {
  player.addEventListener("loadedmetadata", () => {
    const duration = player.duration;
    if (Number.isFinite(duration)) {
      console.log("Thời lượng (giây):", duration);
    } else {
      console.log("Chưa có thời lượng hữu hạn.");
    }
  });
}
~~~

`loadedmetadata` báo rằng trình duyệt đã có metadata liên quan. Tuy vậy, không phải mọi nguồn đều có `duration` hữu hạn ngay hoặc mãi về sau; với luồng trực tiếp, giá trị có thể là `Infinity`.

### Ví dụ nút tua trước 10 giây

~~~html
<audio id="review-audio" controls src="/media/review.mp3"></audio>
<button id="forward-ten" type="button">Tua tới 10 giây</button>
<p id="seek-notice" role="status"></p>
~~~

~~~javascript
const reviewAudio = document.querySelector("#review-audio");
const forwardTen = document.querySelector("#forward-ten");
const seekNotice = document.querySelector("#seek-notice");

if (reviewAudio && forwardTen && seekNotice) {
  forwardTen.addEventListener("click", () => {
    if (reviewAudio.seekable.length === 0) {
      seekNotice.textContent = "Nguồn này chưa có vùng có thể tua.";
      return;
    }

    const target = reviewAudio.currentTime + 10;
    const lastRange = reviewAudio.seekable.length - 1;
    const lastAvailable = reviewAudio.seekable.end(lastRange);
    const boundedTarget = Math.min(target, lastAvailable);

    try {
      reviewAudio.currentTime = boundedTarget;
      seekNotice.textContent = "Đã yêu cầu tua tới vị trí tiếp theo.";
    } catch (error) {
      seekNotice.textContent = "Không thể tua trên nguồn này.";
      console.error(error);
    }
  });
}
~~~

Đây là ví dụ minh họa **kiểm tra vùng có thể tua**. Nếu media có nhiều khoảng `seekable` rời rạc, mốc tính toán có thể rơi vào một khoảng không hợp lệ; sản phẩm thật cần chọn hoặc giới hạn mốc theo **từng khoảng `TimeRanges`**. Thông báo “Đã yêu cầu” cố ý không khẳng định việc tua chắc chắn hoàn tất; có thể lắng nghe `seeked` để biết khi thao tác tua kết thúc.

Với nhu cầu thông thường, hãy ưu tiên **thanh tiến trình sẵn có của `controls`**, không cần tự dựng một bộ seek slider phức tạp từ đầu.

## 11. Điều chỉnh tiếng và tốc độ bằng JavaScript

Những API sau thường hữu ích nếu người dùng cần một thao tác bổ sung bên cạnh bộ điều khiển gốc.

~~~html
<audio id="practice-audio" controls src="/media/practice.mp3"></audio>
<button id="mute-audio" type="button">Tắt tiếng</button>
<button id="normal-speed" type="button">Tốc độ bình thường</button>
<button id="slow-speed" type="button">Tốc độ 0,75×</button>
~~~

~~~javascript
const practice = document.querySelector("#practice-audio");
const muteButton = document.querySelector("#mute-audio");
const normalButton = document.querySelector("#normal-speed");
const slowButton = document.querySelector("#slow-speed");

if (practice && muteButton && normalButton && slowButton) {
  function updateMuteLabel() {
    muteButton.textContent = practice.muted ? "Bật tiếng" : "Tắt tiếng";
  }

  muteButton.addEventListener("click", () => {
    practice.muted = !practice.muted;
  });

  normalButton.addEventListener("click", () => {
    practice.playbackRate = 1;
  });

  slowButton.addEventListener("click", () => {
    practice.playbackRate = 0.75;
  });

  practice.addEventListener("volumechange", updateMuteLabel);
  updateMuteLabel();
}
~~~

Trong JavaScript:

- `practice.muted = true` tắt tiếng, `false` bật lại tiếng; đây là **Boolean JavaScript**, khác với cách viết thuộc tính Boolean trong HTML.
- `practice.volume` thường nhận số trong khoảng **0 đến 1**, nhưng có môi trường thiết bị không cho ứng dụng điều chỉnh âm lượng bằng API hoặc sử dụng phần điều khiển riêng của hệ điều hành.
- `practice.playbackRate = 1` là tốc độ bình thường, `0.75` là chậm hơn, `1.25` là nhanh hơn. Một số giá trị tốc độ có thể bị giới hạn hoặc cho trải nghiệm âm thanh khác nhau.
- `volumechange` cho phép đồng bộ nút tùy chỉnh khi âm lượng hoặc trạng thái tắt tiếng thay đổi từ bộ điều khiển gốc hoặc script.
- `ratechange` là sự kiện dùng để nhận biết tốc độ phát thay đổi, hữu ích nếu giao diện có nhiều tùy chọn tốc độ.

Đừng lạm dụng việc phát nhanh/chậm như điều kiện bắt buộc để hiểu bài; một số người cần tự chọn tốc độ theo khả năng tiếp nhận.

## 12. Các sự kiện media và trạng thái khi phát

Vì tệp có thể lớn và tải qua mạng, không phải mọi thông tin có sẵn ngay khi DOM hình thành. Những sự kiện phổ biến:

| Sự kiện | Khi thường xảy ra | Cách dùng |
| --- | --- | --- |
| `loadedmetadata` | Thông tin như thời lượng hoặc kích thước media đã được nạp. | Cập nhật hiển thị thời lượng, kiểm tra mốc tua. |
| `canplay` | Có thể bắt đầu phát từ vị trí hiện tại, nhưng chưa bảo đảm phát liên tục đến cuối. | Bật một số điều khiển phụ trợ nếu cần. |
| `play` | Trạng thái chuyển khỏi tạm dừng do yêu cầu phát. | Cập nhật nhãn Play/Pause; không đồng nghĩa đã phát đủ dữ liệu. |
| `playing` | Phát thực tế bắt đầu hoặc tiếp tục sau khi chờ dữ liệu. | Thông báo trạng thái đang phát khi thích hợp. |
| `pause` | Media bị tạm dừng. | Cập nhật nhãn nút. |
| `timeupdate` | Vị trí phát được cập nhật định kỳ. | Cập nhật đồng hồ/tiến trình; không dựa vào tần suất cố định. |
| `seeking` / `seeked` | Bắt đầu / hoàn thành thao tác tua. | Thể hiện trạng thái tua. |
| `waiting` | Phát tạm ngừng do cần thêm dữ liệu. | Báo đang chờ dữ liệu khi cần. |
| `ended` | Nguồn phát đến điểm kết thúc trong tình huống tương ứng. | Cập nhật trạng thái, cung cấp tùy chọn phát lại. |
| `volumechange` | Âm lượng hoặc chế độ tắt tiếng thay đổi. | Đồng bộ điều khiển tùy chỉnh. |
| `error` | Xảy ra lỗi ở phần tử media. | Cung cấp thông báo và liên kết hoặc transcript dự phòng. |

Không nên viết code giả định `timeupdate` xảy ra đúng mỗi 100 ms; trình duyệt điều chỉnh tần suất theo tải CPU và điều kiện khác. `canplay` cũng **không bảo đảm toàn bộ bài đã được tải**.

### Thông báo lỗi theo cách có ích

~~~html
<video id="lesson-video" controls width="800" height="450">
  <source src="/media/lesson.mp4" type="video/mp4">
</video>
<p id="video-status" role="status"></p>
<p>
  <a href="/bai-hoc/lesson-transcript">
    Đọc bản chép lời video bài học
  </a>
</p>
~~~

~~~javascript
const lessonVideo = document.querySelector("#lesson-video");
const videoStatus = document.querySelector("#video-status");

if (lessonVideo && videoStatus) {
  lessonVideo.addEventListener("waiting", () => {
    videoStatus.textContent = "Đang chờ tải thêm dữ liệu video…";
  });

  lessonVideo.addEventListener("playing", () => {
    videoStatus.textContent = "Video đang phát.";
  });

  lessonVideo.addEventListener("error", () => {
    videoStatus.textContent =
      "Không thể tải hoặc phát video. Bạn có thể đọc bản chép lời.";
  });
}
~~~

Ví dụ này không xử lý mọi trường hợp lỗi: một số lỗi nguồn, chuyển hướng, codec hoặc kết nối có thể được báo theo cách khác nhau. Luôn thử với URL thật và môi trường mục tiêu. Nếu video chỉ hiện lỗi do không có codec, người dùng vẫn có lối đọc bản chép lời mà không cần chờ sự kiện JavaScript.

## 13. Giao diện điều khiển gốc và giao diện tùy chỉnh

Tự thiết kế toàn bộ bộ điều khiển media có vẻ hấp dẫn, nhưng làm đúng thường phức tạp hơn chỉ tạo vài nút:

- Nút phát/tạm dừng phải có **tên dễ tiếp cận** và phản ánh trạng thái thực tế.
- Thanh thời gian cần cho phép **điều khiển bằng bàn phím**, thông báo mốc thời gian có nghĩa và xử lý nguồn không thể tua.
- Âm lượng và tốc độ phát cần có nhãn, trạng thái và giới hạn phù hợp.
- Điều khiển phải sử dụng được trên màn hình nhỏ và với công nghệ hỗ trợ.
- Chức năng chọn phụ đề, toàn màn hình, chế độ hình trong hình (nếu có) và quyền người dùng làm tăng khối lượng xử lý.
- Giao diện phải hoạt động khi phát lỗi hoặc đang chờ dữ liệu, không chỉ khi file đã tải thành công.

Nếu **không có yêu cầu sản phẩm đặc biệt**, cách làm mặc định nên là:

~~~html
<video controls preload="metadata" width="800" height="450">
  <source src="/media/lesson.mp4" type="video/mp4">
  <track kind="captions"
         src="/captions/lesson.vi.vtt"
         srclang="vi"
         label="Tiếng Việt"
         default>
</video>
~~~

Trình duyệt cung cấp UI, còn tác giả tập trung vào nội dung, track và trải nghiệm khi không phát được. Khi cần thêm nút “Lùi 10 giây” hoặc “Phát chậm”, có thể bổ sung ở ngoài **nhưng giữ `controls`** như trong ví dụ API ở trên.

Nếu quyết định bỏ `controls` để tự làm UI, cần một kế hoạch triển khai, kiểm thử và bảo trì về khả năng tiếp cận; không chỉ ẩn bộ điều khiển gốc và tạo nút `div onclick`. Không nên mặc định rằng một phần tử tương tác tự chế có hành vi bàn phím và vai trò giống điều khiển native.

## 14. Trang hoàn chỉnh: xem video bài học không phụ thuộc JavaScript

Ví dụ sau ghép các thành phần thành một trang tự chứa. Các đường dẫn là minh họa; tệp media, phụ đề và bản chép lời cần được xuất bản tương ứng.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Video: tạo tài liệu HTML</title>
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
      <article>
        <h1>Video: tạo tài liệu HTML</h1>
        <p>
          Bài học minh họa ba bước: tạo doctype, viết head,
          rồi thêm nội dung vào body.
        </p>

        <video controls
               preload="metadata"
               poster="/images/html-video-poster.jpg"
               width="800"
               height="450">
          <source src="/media/html-first-page.webm" type="video/webm">
          <source src="/media/html-first-page.mp4" type="video/mp4">
          <track kind="captions"
                 src="/captions/html-first-page.vi.vtt"
                 srclang="vi"
                 label="Phụ đề tiếng Việt"
                 default>
          Trình duyệt không hỗ trợ phần tử video.
        </video>

        <p>
          <a href="/media/html-first-page.mp4">
            Mở hoặc tải video tạo tài liệu HTML (MP4)
          </a>
        </p>

        <details>
          <summary>Đọc nội dung bài học dưới dạng văn bản</summary>
          <ol>
            <li>Đặt khai báo doctype ở đầu tài liệu.</li>
            <li>Trong head, thêm charset và title phù hợp.</li>
            <li>Trong body, thêm main, tiêu đề h1 và đoạn văn.</li>
          </ol>
        </details>

        <p>
          <a href="/bai-hoc/html-foundations">
            Đọc bài lý thuyết về cấu trúc HTML
          </a>
        </p>
      </article>
    </main>
  </body>
</html>
~~~

Phần `details` minh họa **bản tóm tắt nội dung dưới dạng văn bản**. Nếu muốn gọi nó là *bản chép lời đầy đủ*, cần cung cấp lời nói, dấu hiệu âm thanh và nội dung liên quan khớp toàn bộ video thật, chứ không chỉ có ba bước tóm tắt. Đây là khác biệt quan trọng khi thiết kế tài liệu dễ tiếp cận.

Những điều còn hoạt động trong các tình huống khác nhau:

| Tình huống | Cái gì còn dùng được? | Giới hạn |
| --- | --- | --- |
| JavaScript bị tắt | Video vẫn có điều khiển native nếu trình duyệt và media hỗ trợ; liên kết và `details` hoạt động. | Tính năng nâng cao viết bằng JS sẽ không có. |
| CSS bị lỗi | Cấu trúc `main`, `article`, `h1`, `p`, `video`, `details` và `a` vẫn có ngữ nghĩa. | Bố cục không còn giống thiết kế; video có thể lớn trên màn hình nhỏ nếu thiếu CSS. |
| Video tải chậm | Trình duyệt có thể hiển thị poster hoặc trạng thái chờ, người dùng đọc giới thiệu và phần văn bản. | Không nên hứa video luôn bắt đầu ngay. |
| Nguồn MP4/WebM không phát được | Người dùng còn văn bản và liên kết bổ sung. | Đường dẫn mở tệp cũng có thể lỗi; cần bản chép lời đầy đủ hoặc giải pháp khác để đảm bảo nội dung. |
| Người dùng cần phụ đề | Track WebVTT cung cấp phụ đề nếu nguồn và trình duyệt hỗ trợ. | Phải có tệp phụ đề thật, chính xác, đồng bộ. |

**Nguyên tắc chung của WEB_HTML:** cung cấp nội dung và đường dẫn có ý nghĩa bằng HTML trước; media và JavaScript tăng tính phong phú, không trở thành cách duy nhất truyền đạt kiến thức quan trọng.

## 15. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| Viết `controls="false"` rồi mong không có điều khiển. | `controls` là Boolean, sự hiện diện đã bật. | Bỏ thuộc tính khi thật sự muốn ẩn bộ điều khiển gốc. |
| Không có `controls` và không có nút khác. | Người dùng không có cách rõ ràng để phát/tạm dừng. | Thêm `controls`. |
| Dùng `autoplay` có tiếng cho mọi video bài học. | Có thể bị chặn hoặc gây khó chịu, mất quyền chủ động. | Để người dùng chủ động phát; chỉ autoplay khi có lý do và xử lý hạn chế. |
| Gán `autoplay="false"` để tắt tự phát. | Vẫn bật thuộc tính Boolean. | Bỏ `autoplay` khỏi HTML. |
| Chỉ khai báo nguồn `.mp4` nhưng không kiểm tra codec. | Tệp có thể không phát dù phần mở rộng đúng. | Kiểm tra codec, MIME, trình duyệt và nguồn thay thế. |
| Tin rằng `preload="auto"` sẽ luôn tải toàn bộ. | Chỉ là gợi ý và tùy chính sách tải. | Thiết kế cho mọi trạng thái mạng, không giả định đã có toàn bộ dữ liệu. |
| Hiển thị `duration` ngay khi tạo DOM rồi ra `NaN`. | Metadata chưa sẵn sàng hoặc nguồn vô hạn. | Đợi metadata và kiểm tra `Number.isFinite()`. |
| Gọi `play()` không xử lý Promise từ chối. | Lỗi autoplay/codec/mạng có thể khiến giao diện báo phát sai. | Gọi theo tương tác người dùng, dùng `try/catch` và thông báo phù hợp. |
| Tua đến bất kỳ mốc nào mà không xem nguồn có thể tua. | Luồng phát có thể không hỗ trợ mốc đó. | Kiểm tra `seekable` và trạng thái media. |
| Gọi `pause()` rồi tưởng sẽ quay về đầu. | Pause giữ vị trí hiện tại. | Nếu cần phát lại từ đầu, đặt vị trí về mốc hợp lệ khi nguồn hỗ trợ. |
| Đặt `poster` rồi nghĩ video có mô tả thay thế. | Poster là ảnh đại diện, không phải bản chép lời hay tên video. | Thêm tiêu đề, mô tả nội dung, phụ đề và văn bản tương đương. |
| Có `track` nhưng file VTT không tồn tại. | Phụ đề không tải. | Kiểm tra URL, cú pháp WebVTT, ngôn ngữ và đồng bộ. |
| Chỉ để thông báo dự phòng bên trong `video`. | Trình duyệt hỗ trợ phần tử nhưng lỗi tệp có thể không hiện nội dung ấy. | Thêm link/văn bản dự phòng ngoài `video`. |
| Tạo UI bằng `div onclick` không focus/không bàn phím. | Khó điều khiển bằng công nghệ hỗ trợ. | Dùng `controls` hoặc điều khiển HTML native có nhãn, trạng thái và keyboard. |

## 16. Bài tập thực hành

### Bài 1 — Đọc hiểu `controls`

Cho hai đoạn:

~~~html
<audio src="/media/a.mp3" controls="false"></audio>
<audio src="/media/b.mp3"></audio>
~~~

Hỏi: phần tử nào yêu cầu hiển thị điều khiển gốc? Cách sửa để **cả hai có điều khiển** là gì? Có cần JavaScript để phát/tạm dừng bằng giao diện native không?

### Bài 2 — Tạo audio học tập có nguồn và dự phòng

Viết HTML gồm:

- Tiêu đề `h2`: “Nghe giới thiệu về HTML”.
- `audio` có `controls` và `preload="metadata"`.
- Hai nguồn: `/media/html-intro.mp3` kiểu `audio/mpeg` và `/media/html-intro.ogg` kiểu `audio/ogg`.
- Liên kết ngoài phần tử để mở/tải tệp MP3.
- Một `details` với `summary` “Đọc bản chép lời” và đoạn: “HTML giúp mô tả cấu trúc nội dung trên web.”

Giải thích vì sao đoạn văn trong `details` vẫn đọc được nếu audio không phát.

### Bài 3 — Phân biệt tạm dừng, tắt tiếng và phát lặp

Cho:

~~~html
<video controls muted loop width="640" height="360">
  <source src="/media/demo.mp4" type="video/mp4">
</video>
~~~

Hãy cho biết `muted` ảnh hưởng gì, `loop` làm gì và khi người dùng bấm Pause điều gì xảy ra. Nếu muốn video **không tắt tiếng mặc định và không tự lặp**, cần sửa HTML ra sao? Có nên dùng `muted="false"`/`loop="false"` không?

### Bài 4 — Xử lý phát qua JavaScript

Có HTML:

~~~html
<audio id="audio-demo" controls src="/media/demo.mp3"></audio>
<button type="button" id="play-demo">Phát bản ghi âm</button>
<p id="demo-status" role="status"></p>
~~~

Hãy viết JavaScript để khi bấm nút, chương trình gọi `play()` và thông báo “Đang phát” **chỉ sau khi lời gọi phát được chấp nhận**; khi lỗi, thông báo “Không phát được”. Vì sao `await`/`catch` cần thiết?

### Bài 5 — Thời lượng và thao tác tua

Cho một media có `duration = 95`, `currentTime = 30` và có khả năng tua đến 95 giây. Nếu đặt `currentTime = 45`, người dùng nghe/xem từ mốc nào? `pause()` tại mốc 45 có đưa vị trí về 0 không? Nếu `duration` là `NaN`, có thể dùng nó ngay để xây thanh kéo từ 0 đến thời lượng không? Trình bày điều cần kiểm tra trước khi cho phép tua.

### Bài 6 — Video có phụ đề và văn bản thay thế

Viết đoạn HTML có:

- `h2` “Video tạo trang HTML”.
- `video controls preload="metadata" poster="/images/html-poster.jpg"` với kích thước 800 × 450.
- Hai nguồn: `/media/html.webm` kiểu `video/webm` và `/media/html.mp4` kiểu `video/mp4`.
- Track `captions` tiếng Việt từ `/captions/html.vi.vtt`, tên “Tiếng Việt”, bật mặc định.
- Một đoạn bên ngoài video giải thích video minh họa cấu trúc `doctype`, `head`, `body` và một liên kết mở tệp MP4.

Trả lời: `poster` có thay thế phụ đề hay bản chép lời không? Nếu video không phát, nguồn nào vẫn cho người đọc hiểu chủ đề?

### Bài 7 — Tìm và sửa lỗi trong ví dụ

Cho:

~~~html
<div onclick="document.querySelector('video').play()">
  Bấm vào đây để xem
</div>

<video autoplay="false" poster="/images/intro.jpg">
  <source src="/media/intro.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ video.
</video>
~~~

Hãy nêu tối thiểu **bốn vấn đề** về điều khiển, ngữ nghĩa, autoplay hoặc phương án dự phòng. Viết lại HTML để người dùng xem video bằng điều khiển gốc ngay cả khi JavaScript không chạy.

### Đáp án tự đối chiếu

**Bài 1:** `controls="false"` vẫn bật điều khiển trên audio A vì thuộc tính Boolean có mặt. Audio B không khai báo điều khiển. Để cả hai có UI:

~~~html
<audio src="/media/a.mp3" controls></audio>
<audio src="/media/b.mp3" controls></audio>
~~~

Không cần JavaScript để sử dụng bộ điều khiển native, miễn trình duyệt hỗ trợ tệp và tệp được tải thành công.

**Bài 2:**

~~~html
<section>
  <h2>Nghe giới thiệu về HTML</h2>
  <audio controls preload="metadata">
    <source src="/media/html-intro.mp3" type="audio/mpeg">
    <source src="/media/html-intro.ogg" type="audio/ogg">
    Trình duyệt không hỗ trợ phần tử audio.
  </audio>
  <p>
    <a href="/media/html-intro.mp3">
      Mở hoặc tải bài nghe giới thiệu HTML (MP3)
    </a>
  </p>
  <details>
    <summary>Đọc bản chép lời</summary>
    <p>HTML giúp mô tả cấu trúc nội dung trên web.</p>
  </details>
</section>
~~~

Văn bản trong `details` là nội dung HTML độc lập; không cần tệp MP3 hoặc JavaScript để đọc. Trong ứng dụng thật phải bảo đảm đây là bản chép lời đúng, đầy đủ của bản ghi tương ứng.

**Bài 3:** `muted` tắt tiếng mặc định; `loop` phát lại khi đến cuối nếu phù hợp; `pause()` hoặc nút Pause chỉ tạm dừng ở vị trí hiện tại. Bỏ hai thuộc tính:

~~~html
<video controls width="640" height="360">
  <source src="/media/demo.mp4" type="video/mp4">
</video>
~~~

`muted="false"` và `loop="false"` không phải cách tắt vì vẫn là thuộc tính Boolean hiện diện.

**Bài 4:**

~~~javascript
const demo = document.querySelector("#audio-demo");
const playButton = document.querySelector("#play-demo");
const status = document.querySelector("#demo-status");

if (demo && playButton && status) {
  playButton.addEventListener("click", async () => {
    try {
      await demo.play();
      status.textContent = "Đang phát";
    } catch (error) {
      status.textContent = "Không phát được";
      console.error(error);
    }
  });
}
~~~

Lời gọi `play()` có thể bị trình duyệt từ chối vì chính sách, định dạng hoặc lỗi tải. `await`/`catch` giúp không báo thành công trước khi biết yêu cầu được chấp nhận.

**Bài 5:** Đặt `currentTime = 45` yêu cầu tua đến **45 giây**, nếu phạm vi đó có thể phát. `pause()` không đưa về 0. `duration = NaN` nghĩa là chưa xác định thời lượng; phải chờ metadata và kiểm tra giá trị hữu hạn trước khi vẽ thanh tiến trình có độ dài cố định. Khi tua, xét `seekable` và phạm vi thời gian hợp lệ của nguồn, không tự cho rằng mọi giây đều sẵn sàng.

**Bài 6:**

~~~html
<section>
  <h2>Video tạo trang HTML</h2>
  <p>Video minh họa doctype, head và body của một tài liệu HTML.</p>

  <video controls preload="metadata"
         poster="/images/html-poster.jpg"
         width="800" height="450">
    <source src="/media/html.webm" type="video/webm">
    <source src="/media/html.mp4" type="video/mp4">
    <track kind="captions"
           src="/captions/html.vi.vtt"
           srclang="vi"
           label="Tiếng Việt"
           default>
  </video>

  <p><a href="/media/html.mp4">Mở hoặc tải video HTML (MP4)</a></p>
</section>
~~~

`poster` chỉ cung cấp ảnh đại diện, không tự tạo phụ đề hoặc bản chép lời. Nếu video lỗi, `h2` và `p` vẫn cho biết chủ đề; để bảo đảm người học tiếp nhận **đầy đủ** nội dung video, trang thật cần transcript hoặc giải thích tương đương.

**Bài 7:** Có ít nhất các vấn đề: `div onclick` không phải nút native và không có cách kích hoạt bàn phím mặc định; nội dung “Bấm vào đây” mơ hồ; video thiếu `controls`; `autoplay="false"` vẫn bật autoplay; chỉ có văn bản dự phòng bên trong video; thiếu phần giới thiệu nội dung và phương án truy cập khác khi file lỗi.

Cách sửa dùng điều khiển gốc:

~~~html
<section>
  <h2>Video giới thiệu HTML</h2>
  <p>Video giải thích cấu trúc cơ bản của một trang HTML.</p>

  <video controls preload="metadata"
         poster="/images/intro.jpg"
         width="640" height="360">
    <source src="/media/intro.mp4" type="video/mp4">
    Trình duyệt không hỗ trợ phần tử video.
  </video>

  <p>
    <a href="/media/intro.mp4">
      Mở hoặc tải video giới thiệu HTML (MP4)
    </a>
  </p>
</section>
~~~

Trang đã có cách phát/tạm dừng không cần JS. Nếu video thực tế chứa lời nói hoặc thông tin thị giác cần thiết, cần bổ sung phụ đề và transcript/mô tả phù hợp.

## Ghi nhớ

- **`controls`** trên `audio`/`video` là thuộc tính Boolean, cho phép trình duyệt cung cấp bộ điều khiển gốc. `controls="false"` vẫn bật; muốn tắt phải bỏ thuộc tính.
- Các thao tác nền tảng là **phát, tạm dừng, tua, tắt/bật tiếng, chỉnh âm lượng và tốc độ, phát lại**; khả năng thực tế phụ thuộc nguồn media, thiết bị và UI trình duyệt.
- `autoplay` có thể bị chặn, đặc biệt khi phát có âm thanh. `muted` và `loop` cũng là Boolean; `preload` chỉ là gợi ý tải dữ liệu.
- JavaScript cung cấp `play()`, `pause()`, `currentTime`, `duration`, `muted`, `volume`, `playbackRate` và các sự kiện media. Xử lý Promise `play()` bị từ chối, dữ liệu chưa sẵn sàng và phạm vi tua.
- **`controls` không thay thế phụ đề, bản chép lời hoặc mô tả nội dung.** Dùng `track`/WebVTT và văn bản HTML để người học có nhiều cách tiếp nhận bài.
- Đặt tiêu đề, giới thiệu, liên kết và nội dung dự phòng **bên ngoài media**. Khi CSS, JavaScript hoặc tệp phát lỗi, trang vẫn nên truyền đạt được nội dung chính thay vì chỉ còn một khung phát trống.
