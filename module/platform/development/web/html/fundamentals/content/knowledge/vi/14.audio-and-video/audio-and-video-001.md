# audio, video và nội dung đa phương tiện trong tài liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `<audio>` và `<video>` trong một tài liệu HTML, phân biệt nội dung nghe/nhìn với các phần tử chỉ dùng để nhúng một tài nguyên khác.
- Tạo trình phát có điều khiển gốc bằng `controls`, khai báo một hoặc nhiều nguồn phát qua `src` và `<source>`, đồng thời cung cấp phương án tiếp cận khi tài nguyên tải lỗi hoặc không phát được.
- Hiểu sự khác nhau giữa **định dạng tệp, loại MIME và bộ mã hóa/giải mã (codec)**, từ đó kiểm tra lỗi “tệp có tải nhưng không phát được”.
- Dùng `poster`, `width`, `height`, `preload`, `autoplay`, `muted`, `loop` và `playsinline` theo ý nghĩa, tránh tự động phát gây khó chịu.
- Bổ sung **phụ đề/chú thích âm thanh** bằng `<track>` và WebVTT; cung cấp bản chép lời, mô tả hình ảnh có ý nghĩa và điều khiển dễ tiếp cận.
- Thiết kế nội dung đa phương tiện theo nguyên tắc **tăng cường lũy tiến**: HTML vẫn có thông tin và liên kết dự phòng khi CSS, JavaScript, ảnh áp phích hoặc tệp âm thanh/video tải chậm hay gặp lỗi.
- Dùng DevTools để kiểm tra URL, phản hồi mạng, hỗ trợ codec, trạng thái tải và các lỗi thường gặp.

Đây là bài thuộc chương **Âm thanh và video** của module **WEB_HTML**. Trong module này, chúng ta xây dựng tài liệu HTML có ngữ nghĩa và dễ tiếp cận — từ cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu đến nội dung đa phương tiện — đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên. Bài học tập trung vào cách trình bày âm thanh, video như **một phần của nội dung có thể sử dụng được**, chứ không chỉ là một tệp được đặt trên trang.

## 1. Vì sao HTML có các phần tử đa phương tiện riêng?

Trước khi có các phần tử media của HTML hiện đại, nhiều website phụ thuộc vào trình phát bên ngoài hoặc plugin riêng. `<audio>` và `<video>` đưa nội dung đa phương tiện vào **mô hình tài liệu HTML**:

~~~html
<audio controls src="/media/loi-chao.mp3"></audio>

<video controls width="640" height="360" src="/media/gioi-thieu.mp4"></video>
~~~

Điều này có một số lợi ích:

- Trình duyệt biết một phần tử chứa **nội dung có thể phát**, không chỉ là hình ảnh hoặc một vùng `<div>` bất kỳ.
- Người dùng có thể sử dụng **điều khiển phát, tạm dừng, tua, âm lượng** do trình duyệt cung cấp khi có `controls`; mức độ và giao diện điều khiển khác nhau tùy môi trường.
- JavaScript có thể tương tác với phần tử thông qua các API của `HTMLMediaElement` khi ứng dụng thật sự cần.
- Nội dung được đặt trong một tài liệu ngữ nghĩa, có thể đi kèm tiêu đề, mô tả, bản chép lời, phụ đề và liên kết.
- Không bắt buộc viết JavaScript để phát một tệp media cơ bản.

Tuy nhiên, phần tử HTML **không tự tạo ra tệp âm thanh/video**, không tự chuyển mã, không bảo đảm mọi trình duyệt hiểu mọi định dạng, cũng không tự sinh phụ đề. Tác giả phải chuẩn bị tài nguyên và nội dung thay thế phù hợp.

### Chọn phần tử nào?

| Nội dung cần trình bày | Lựa chọn | Ví dụ |
| --- | --- | --- |
| Bài nghe, podcast, hướng dẫn bằng tiếng nói | `<audio>` | Bản ghi bài giảng. |
| Video minh họa có hình chuyển động | `<video>` | Video thao tác trên giao diện. |
| Hình tĩnh | `<img>` | Sơ đồ cấu trúc HTML. |
| Văn bản chép lại nội dung nói | HTML như `<p>`, `<section>`, `<ol>` | Transcript của bài nghe. |
| Nhúng trang hoặc trình phát từ dịch vụ khác | Có thể dùng `<iframe>` theo nhu cầu | Trình phát do bên thứ ba cung cấp. |

`<iframe>` không thay thế mặc nhiên cho `<video>`: nó nhúng một **ngữ cảnh duyệt khác** và thường kéo theo chính sách quyền riêng tư, kết nối, điều khiển, nội dung bên thứ ba và khả năng truy cập khác. Khi sở hữu tệp trực tiếp và chỉ cần phát nội dung, `<audio>`/`<video>` thường là nền tảng đơn giản hơn.

## 2. `<audio>`: thêm nội dung âm thanh vào tài liệu

Cấu trúc đơn giản nhất có điều khiển:

~~~html
<section aria-labelledby="audio-title">
  <h2 id="audio-title">Nghe lời giới thiệu</h2>

  <audio controls src="/media/gioi-thieu.mp3">
    Trình duyệt của bạn không hỗ trợ phần tử âm thanh HTML.
  </audio>

  <p>
    <a href="/media/gioi-thieu.mp3">
      Mở hoặc tải tệp âm thanh giới thiệu
    </a>
  </p>
</section>
~~~

Các phần của ví dụ:

1. `<h2>` đặt tên cho nội dung nghe. Người dùng không cần đoán ý nghĩa của một trình phát đứng riêng.
2. `<audio>` cho trình duyệt biết đây là âm thanh.
3. `controls` yêu cầu trình duyệt hiển thị giao diện điều khiển gốc. Đây là **thuộc tính boolean**, viết `controls` là đủ.
4. `src` trỏ đến URL tệp âm thanh thật trên máy chủ. Đường dẫn trong bài chỉ là ví dụ.
5. Văn bản nằm giữa hai thẻ `<audio>` là **nội dung dự phòng cho trình duyệt không hỗ trợ phần tử**; nó không bảo đảm được hiển thị chỉ vì định dạng âm thanh không phát được.
6. Liên kết **đặt bên ngoài phần tử** vẫn nhìn thấy ngay cả khi trình duyệt hiểu `<audio>` nhưng không giải mã được tệp, giúp người dùng có một phương án khác.

**Đừng nhầm văn bản dự phòng với bản chép lời.** Một dòng “Trình duyệt không hỗ trợ audio” không giúp người khiếm thính tiếp cận nội dung bài nghe. Với nội dung nói có ý nghĩa, cần bản chép lời hoặc phương án nội dung tương đương.

### Vì sao nên để `controls` ngay trong HTML?

Nếu bỏ `controls`:

~~~html
<audio src="/media/bai-nghe.mp3"></audio>
~~~

phần tử vẫn tồn tại trong DOM, nhưng người dùng thường **không có điều khiển phát được hiển thị**. Bạn có thể xây trình phát tùy chỉnh bằng JavaScript, song nếu script chưa tải hoặc lỗi thì người dùng không thể khởi động nội dung.

Vì vậy, với bài học, podcast, hướng dẫn và video có nội dung quan trọng, **ưu tiên bật `controls`**. Chỉ cân nhắc ẩn điều khiển gốc khi đã xây một cơ chế điều khiển thay thế đáp ứng đầy đủ thao tác bàn phím, tên truy cập, trạng thái, phản hồi lỗi và phương án khi JavaScript không có.

### Tách bài nghe thành nội dung có mục đích rõ

~~~html
<article>
  <h2>Phát âm thuật ngữ HTML</h2>
  <p>Nghe cách phát âm tên một số thuật ngữ trước khi luyện tập.</p>

  <audio controls preload="none">
    <source src="/media/thuat-ngu.mp3" type="audio/mpeg">
    Trình duyệt không hỗ trợ phần tử âm thanh.
  </audio>

  <details>
    <summary>Xem bản chép lời</summary>
    <p>HTML: HyperText Markup Language.</p>
    <p>DOM: Document Object Model.</p>
  </details>
</article>
~~~

`<details>`/`<summary>` cho phép người dùng mở bản chép lời bằng khả năng HTML sẵn có, không cần JavaScript. Nếu transcript là phần trọng tâm hoặc cần được tìm kiếm và đọc ngay, có thể để **hiện trực tiếp** thay vì đặt trong vùng thu gọn.

## 3. `<video>`: hiển thị hình ảnh chuyển động

Một trình phát video cơ bản:

~~~html
<figure>
  <video
    controls
    width="640"
    height="360"
    poster="/media/bai-hoc-poster.jpg"
    preload="metadata">
    <source src="/media/bai-hoc.mp4" type="video/mp4">
    Trình duyệt của bạn không hỗ trợ phần tử video HTML.
  </video>

  <figcaption>Hướng dẫn tạo tài liệu HTML đầu tiên.</figcaption>
</figure>

<p>
  <a href="/media/bai-hoc.mp4">Mở tệp video hướng dẫn</a>
</p>
~~~

Ý nghĩa:

- `<video>` đại diện cho nội dung video trong tài liệu.
- `controls` hiển thị các điều khiển do trình duyệt cung cấp.
- `poster` là ảnh đại diện trước khi video được phát hoặc khi chưa có khung hình phù hợp; **không phải văn bản thay thế hay phụ đề**.
- `width` và `height` cung cấp kích thước hiển thị đề xuất/tỉ lệ ban đầu, giúp dự tính chỗ đặt media. CSS có thể làm video co giãn để phù hợp màn hình.
- `preload="metadata"` gợi ý chỉ cần tải thông tin như thời lượng và kích thước trước; trình duyệt có quyền lựa chọn chiến lược tải khác.
- `<source>` khai báo nguồn media và loại tài nguyên.
- `<figcaption>` đặt một chú thích **nhìn thấy** về video, không thay cho phụ đề hoặc bản chép lời.
- Liên kết bên ngoài cung cấp một đường dẫn trực tiếp nếu việc phát nhúng không thành công.

Một video có tiếng nói cần **phụ đề/chú thích âm thanh**, và nếu nội dung hình ảnh chứa thông tin không được nói ra, cần cách truyền đạt thông tin hình ảnh ấy bằng âm thanh hoặc mô tả tương đương. Các phần này sẽ được thực hành ở mục sau.

### `poster` nên chứa thông tin gì?

Ảnh áp phích có thể là khung hình tiêu biểu, ảnh đại diện có chữ “Hướng dẫn HTML” hoặc hình minh họa. Nhưng người dùng công nghệ hỗ trợ **không nên phải đoán chủ đề từ poster**. Hãy đặt tên video bằng tiêu đề/đoạn giới thiệu HTML thực:

~~~html
<section aria-labelledby="video-heading">
  <h2 id="video-heading">Cách tạo tệp index.html</h2>
  <p>Video hướng dẫn từng bước tạo và mở trang HTML.</p>

  <video
    controls
    poster="/media/index-poster.jpg"
    width="640"
    height="360">
    <source src="/media/tao-trang.mp4" type="video/mp4">
  </video>
</section>
~~~

Nếu poster không tải, nội dung mô tả vẫn còn. Nếu poster chứa chữ quan trọng chỉ xuất hiện trong ảnh, hãy chuyển thông tin đó thành **văn bản HTML** vì thuộc tính `poster` không có cơ chế `alt` như `<img>`.

## 4. `src`, `<source>`, định dạng tệp, MIME và codec

Một trong những lỗi thường gặp nhất là **tệp có trên máy chủ nhưng trình duyệt không phát được**. Nguyên nhân có thể là định dạng hoặc codec, không chỉ là đường dẫn.

### 4.1. Một nguồn và nhiều nguồn

Nếu chỉ có một tệp, bạn có thể viết:

~~~html
<audio controls src="/media/bai-giang.mp3"></audio>
~~~

Nếu có nhiều tệp thay thế, dùng các phần tử `<source>` bên trong, **không cần đặt thêm `src` trên phần tử mẹ**:

~~~html
<audio controls>
  <source src="/media/bai-giang.opus" type="audio/ogg">
  <source src="/media/bai-giang.mp3" type="audio/mpeg">
  Trình duyệt không hỗ trợ phần tử audio.
</audio>
~~~

Với video:

~~~html
<video controls width="640" height="360">
  <source src="/media/huong-dan.webm" type="video/webm">
  <source src="/media/huong-dan.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ phần tử video.
</video>
~~~

Trình duyệt xem xét các nguồn theo thứ tự và có thể sử dụng `type` để **bỏ qua nguồn biết chắc không hỗ trợ**, sau đó thử nguồn phù hợp. Cung cấp nhiều nguồn **thực sự tương đương về nội dung** giúp tăng khả năng phát trên các môi trường khác nhau. Thứ tự nguồn không phải bảo đảm nguồn đầu tiên sẽ phát trên mọi thiết bị.

**Quan trọng:** `<source>` không yêu cầu trình duyệt tự chuyển mã tệp. Mỗi URL phải trỏ đến một tệp media có thật, được mã hóa hợp lệ. Khi nguồn đầu không hỗ trợ, trình duyệt có thể chọn nguồn khác; văn bản nằm bên trong `<video>` không nhất thiết xuất hiện khi mọi tệp đều lỗi dù phần tử video được hỗ trợ.

### 4.2. Tệp, định dạng chứa, codec và MIME là những lớp khác nhau

| Khái niệm | Ví dụ | Vì sao cần hiểu? |
| --- | --- | --- |
| **Đuôi tệp** | `.mp3`, `.mp4`, `.webm`, `.ogg` | Chỉ là gợi ý đặt tên; không tự chứng minh dữ liệu bên trong hợp lệ. |
| **Định dạng chứa (container)** | MP4, WebM, Ogg | Có thể chứa các luồng video, âm thanh và siêu dữ liệu. |
| **Codec** | H.264, VP9, AV1, AAC, Opus | Quy định cách nén/giải mã âm thanh hoặc hình ảnh. |
| **MIME type** | `audio/mpeg`, `video/mp4`, `video/webm` | Mô tả loại tài nguyên cho trình duyệt và máy chủ. |
| **Codec được hỗ trợ** | Phụ thuộc trình duyệt, OS và thiết bị | Quyết định khả năng giải mã thực tế. |

Ví dụ **hai tệp đều có đuôi `.mp4`** nhưng có thể sử dụng các codec khác nhau. Một môi trường có thể phát MP4 chứa video H.264 và audio AAC, nhưng không phát được một cấu hình codec khác. Khả năng hỗ trợ cũng phụ thuộc phiên bản trình duyệt và phần cứng.

Khai báo kiểu MIME rõ:

~~~html
<video controls>
  <source src="/media/demo.mp4" type="video/mp4">
  <source src="/media/demo.webm" type="video/webm">
</video>
~~~

Có thể khai báo tham số `codecs` để mô tả chính xác hơn khi biết chắc dữ liệu đã được mã hóa bằng codec nào. Không tự bịa thông số `codecs` dựa vào tên tệp. Ví dụ đơn giản trên đủ minh họa cách khai báo nhiều nguồn.

### 4.3. `type` trong HTML khác header `Content-Type` từ máy chủ

`type="video/mp4"` trên `<source>` là **thông tin gợi ý trong HTML** để trình duyệt lựa chọn. Máy chủ vẫn cần trả tệp với header `Content-Type` đúng, như `video/mp4` cho tệp MP4.

Nếu máy chủ trả loại MIME sai, trả HTML trang lỗi dưới tên `.mp4` hoặc chặn yêu cầu từng phần (*byte range request*), khả năng tải/phát/tua có thể gặp sự cố dù mã HTML trông đúng.

Không nên kết luận vấn đề chỉ vì tên tệp có đuôi `.mp4`; hãy kiểm tra **nội dung thật, MIME, codec và phản hồi mạng**.

## 5. Những thuộc tính quan trọng trên `<audio>` và `<video>`

| Thuộc tính | Áp dụng | Ý nghĩa | Lưu ý thực tế |
| --- | --- | --- | --- |
| `controls` | Audio, video | Yêu cầu hiển thị điều khiển trình phát gốc. | Nên dùng cho media có nội dung cần tiếp cận. |
| `src` | Audio, video | URL nguồn trực tiếp. | Nếu dùng danh sách `<source>`, thường không khai báo `src` trên mẹ. |
| `preload="none"` | Audio, video | Gợi ý không tải trước nội dung. | Không phải bảo đảm tuyệt đối; người dùng vẫn có thể phát. |
| `preload="metadata"` | Audio, video | Gợi ý tải siêu dữ liệu ban đầu. | Hữu ích để có thời lượng hoặc kích thước khi sẵn có. |
| `preload="auto"` | Audio, video | Cho phép trình duyệt cân nhắc tải trước nhiều hơn. | Có thể tiêu tốn dữ liệu; chỉ là gợi ý. |
| `autoplay` | Audio, video | Yêu cầu tự phát khi có thể. | Trình duyệt thường chặn tự phát có tiếng; có rủi ro truy cập và trải nghiệm. |
| `muted` | Audio, video | Bắt đầu ở trạng thái tắt tiếng. | Không thay bản chép lời hoặc phụ đề. |
| `loop` | Audio, video | Phát lại sau khi kết thúc. | Tránh áp dụng cho bài học có điểm kết thúc rõ ràng. |
| `poster` | Chỉ video | URL ảnh áp phích. | Không có `alt` riêng; cần mô tả nội dung qua HTML khác. |
| `width`, `height` | Chỉ video | Kích thước trình phát. | CSS có thể chỉnh responsive. |
| `playsinline` | Video | Đề nghị phát video trong vị trí của nó thay vì buộc vào chế độ toàn màn hình trên môi trường hỗ trợ. | Không bảo đảm hành vi giống nhau trên mọi thiết bị. |
| `crossorigin` | Audio, video | Chỉ định chế độ yêu cầu CORS cho media. | Cần phối hợp cấu hình server, nhất là với text track khác nguồn. |

Các thuộc tính boolean như `controls`, `autoplay`, `muted`, `loop` và `playsinline` được bật khi **có mặt trong HTML**, kể cả nếu viết `autoplay="false"`. Nếu muốn tắt tự động phát, **bỏ hẳn thuộc tính `autoplay`**.

### 5.1. Vì sao nên tránh `autoplay` cho bài học?

Một video có tiếng bắt đầu phát bất ngờ có thể gây khó khăn cho người dùng trình đọc màn hình, người nhạy cảm với âm thanh, người học trong môi trường công cộng hoặc người dùng có gói dữ liệu hạn chế.

~~~html
<!-- Không khuyến khích cho video bài giảng có tiếng -->
<video autoplay controls src="/media/bai-giang.mp4"></video>
~~~

Thay bằng:

~~~html
<video controls preload="metadata" src="/media/bai-giang.mp4"></video>
~~~

Trình duyệt hiện đại thường có chính sách giới hạn `autoplay`, đặc biệt khi nội dung phát có tiếng. Một video `autoplay muted playsinline` có khả năng được cho phép phát tự động cao hơn trong một số trình duyệt, nhưng không bảo đảm. **Chính sách trình duyệt và lựa chọn người dùng có thể ghi đè ý định của tác giả.**

Nếu video chỉ là hình nền trang trí, cần cân nhắc việc tự phát vì chuyển động có thể gây mất tập trung. Cung cấp lựa chọn tạm dừng/dừng, tránh âm thanh không mong muốn và bảo đảm nội dung thiết yếu không phụ thuộc video nền. Với nội dung hướng dẫn, đa số trường hợp **để người dùng chủ động nhấn Phát** là đơn giản và dễ tiếp cận nhất.

### 5.2. `preload` chỉ là gợi ý tải trước

~~~html
<audio controls preload="none">
  <source src="/media/podcast.mp3" type="audio/mpeg">
</audio>
~~~

`preload="none"` phù hợp khi trang có nhiều bài nghe và người dùng có thể không mở tất cả. `preload="metadata"` có thể hỗ trợ hiển thị thời lượng. `preload="auto"` có thể cho trình duyệt quyền tải trước nhiều dữ liệu hơn, nhưng tiêu tốn băng thông và bộ nhớ.

Trình duyệt có thể lựa chọn tải dựa trên trạng thái mạng, bộ nhớ, việc người dùng bật tiết kiệm dữ liệu hoặc chính sách của nó. `autoplay` cũng có thể khiến trình duyệt tải bất kể gợi ý `preload`. Không hứa rằng một thuộc tính preload sẽ bảo đảm tiết kiệm đúng số byte cụ thể.

## 6. Khả năng tiếp cận: phụ đề, bản chép lời và mô tả hình ảnh

Một trình phát có `controls` **chưa đủ** để khiến video hoặc audio trở nên tiếp cận được với tất cả người dùng. Cần xem **nội dung được truyền đạt qua kênh nào**:

- Người không nghe được cần truy cập nội dung nói và các âm thanh quan trọng.
- Người không nhìn thấy nội dung hình cần biết những sự kiện và thông tin trực quan thiết yếu.
- Người dùng thao tác bằng bàn phím phải có thể phát, dừng và chuyển tới nội dung thay thế.
- Người đọc tài liệu trên mạng chậm hoặc không thể phát media cần một cách tiếp cận khác khi phù hợp.

### 6.1. Chú thích âm thanh (captions) và phụ đề (subtitles)

Trong HTML, `<track>` khai báo một **luồng văn bản theo thời gian** cho media:

~~~html
<video controls width="640" height="360">
  <source src="/media/bai-hoc.mp4" type="video/mp4">

  <track
    kind="captions"
    src="/media/bai-hoc.vi.vtt"
    srclang="vi"
    label="Chú thích tiếng Việt"
    default>
</video>
~~~

Ý nghĩa các thuộc tính:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `kind="captions"` | Chú thích gồm lời nói và, khi cần, âm thanh phi lời nói có ý nghĩa, dành cho người không nghe được nội dung. |
| `kind="subtitles"` | Phụ đề hội thoại, thường dùng để dịch hoặc hỗ trợ hiểu lời nói; không nhất thiết ghi âm thanh phi ngôn ngữ. |
| `src` | URL tệp văn bản theo thời gian, thường là WebVTT `.vtt`. |
| `srclang="vi"` | Mã ngôn ngữ cho track; cần khai báo phù hợp. |
| `label` | Tên hiển thị trong danh sách track cho người dùng lựa chọn. |
| `default` | Gợi ý bật track này mặc định khi các điều kiện lựa chọn của trình duyệt phù hợp. |

Dùng `captions` cho video hướng dẫn bằng tiếng Việt khi cần truyền đạt **cả lời nói và các âm thanh có ý nghĩa**, chẳng hạn tiếng chuông báo kết thúc. Nếu có bản dịch sang tiếng Anh, có thể thêm `<track kind="subtitles" srclang="en" ...>` bằng tệp WebVTT riêng.

**Không thêm một tệp `.vtt` trống để “đủ thuộc tính”.** Track cần đúng ngôn ngữ, khớp thời gian và phản ánh nội dung nghe thật. Một tệp caption tự tạo nhưng sai từ, bỏ sót âm thanh hoặc lệch nhịp sẽ gây khó hơn là hỗ trợ.

### 6.2. Cấu trúc tệp WebVTT

Ví dụ về nội dung tệp **`/media/bai-hoc.vi.vtt`** (đây là ví dụ trong tài liệu, không phải tệp cần tạo khi đọc bài):

~~~vtt
WEBVTT

00:00:00.000 --> 00:00:03.000
Chào mừng bạn đến với bài thực hành HTML.

00:00:03.200 --> 00:00:06.500
Trước tiên, chúng ta tạo tệp index.html.

00:00:06.700 --> 00:00:08.500
[Tiếng chuông báo hoàn thành]
~~~

Cần nhớ:

1. Tệp bắt đầu bằng dòng `WEBVTT`.
2. Các cue có thời gian bắt đầu và kết thúc theo cấu trúc `HH:MM:SS.mmm --> HH:MM:SS.mmm`, hoặc biến thể hợp lệ tùy thời lượng.
3. Nội dung văn bản đặt sau mốc thời gian; cue tách nhau bởi dòng trống.
4. Thời gian phải khớp với lời nói, hành động và âm thanh quan trọng trong media thực.
5. Máy chủ cần phục vụ tệp WebVTT hợp lệ, thường với MIME `text/vtt`.

Đây là ví dụ kỹ thuật. Khi làm bài học thật, hãy đồng bộ từng cue theo bản ghi, kiểm tra hiển thị và khả năng lựa chọn track trong trình phát mục tiêu.

### 6.3. Bản chép lời (transcript) cho audio và video

Phụ đề giúp người xem theo dõi **cùng thời điểm phát**, còn bản chép lời là nội dung văn bản có thể đọc độc lập, tìm kiếm hoặc sao chép.

~~~html
<section aria-labelledby="listen-heading">
  <h2 id="listen-heading">Bài nghe: HTML là gì?</h2>

  <audio controls preload="none">
    <source src="/media/html-la-gi.mp3" type="audio/mpeg">
  </audio>

  <section aria-labelledby="transcript-heading">
    <h3 id="transcript-heading">Bản chép lời</h3>
    <p>
      <strong>Người hướng dẫn:</strong>
      HTML là ngôn ngữ đánh dấu giúp cấu trúc
      các phần nội dung trên web.
    </p>
    <p>
      <strong>Người học:</strong>
      CSS có vai trò gì?
    </p>
    <p>
      <strong>Người hướng dẫn:</strong>
      CSS trình bày nội dung, còn HTML cho biết ngữ nghĩa.
    </p>
  </section>
</section>
~~~

Bản chép lời nên bao gồm nội dung lời nói và âm thanh đáng chú ý nếu âm thanh đó quan trọng để hiểu bài. Với video, transcript có thể cần mô tả thêm hình ảnh hoặc thao tác không được lời dẫn giải thích.

Một tệp `.vtt` không tự thay cho transcript đầy đủ. Tương tự, transcript không hoàn toàn thay vai trò caption đồng bộ khi người dùng đang **xem video** và cần theo dõi cùng lúc hình ảnh với lời thoại. Chọn phương án theo chức năng và tiêu chí khả năng tiếp cận của nội dung.

### 6.4. Mô tả thông tin chỉ có trên hình

Giả sử video hướng dẫn có thao tác kéo một thẻ HTML vào vùng bố cục, nhưng người dẫn chỉ nói: “Bây giờ làm như thế này”. Người không nhìn thấy video không biết thao tác nào đang xảy ra.

Các phương án:

- **Sửa lời dẫn của video** để mô tả hành động: “Kéo thẻ tiêu đề từ danh sách phần tử sang vị trí đầu trang”.
- Cung cấp **phiên bản có mô tả bằng âm thanh** (*audio description*) nếu hình chứa thông tin quan trọng không có trong lời nói.
- Thêm phần mô tả từng bước bằng HTML bên dưới video để người học có thể đọc độc lập.

Nếu video chỉ gồm ảnh trang trí và lời nói đã truyền đạt toàn bộ thông tin, yêu cầu mô tả bổ sung có thể khác. Điều quan trọng là **thông tin cần thiết không bị khóa trong một kênh cảm giác duy nhất**.

### 6.5. Điều khiển và tên nội dung

Một `<audio>` hoặc `<video>` đứng giữa trang mà không có tiêu đề rất khó hiểu khi tài liệu có nhiều trình phát. Hãy đặt một tiêu đề rõ ràng ở trước, chẳng hạn “Nghe bài giới thiệu” hay “Xem video tạo tệp HTML”. Với nhiều media trong cùng một trang, thêm mô tả ngắn về thời lượng, nội dung hoặc mục đích khi hữu ích.

Trình duyệt thường cung cấp điều khiển gốc có hỗ trợ bàn phím và công nghệ hỗ trợ, nhưng **cách thao tác có thể khác nhau**. Hãy kiểm tra trên thiết bị mục tiêu, không giả định mọi trình phát đều có phím tắt và hành vi giống nhau.

Nếu tự làm điều khiển bằng `<button>` và JavaScript, phải tự bảo đảm tên nút, trạng thái phát/tạm dừng, hỗ trợ bàn phím, focus, âm lượng, tua, lựa chọn track và các thông báo lỗi. Trừ khi có nhu cầu đặc biệt, **ưu tiên `controls` gốc**.

## 7. Ví dụ hoàn chỉnh: trang bài học có audio, video và nội dung thay thế

Tình huống: một bài học giới thiệu HTML gồm **một đoạn nghe** và **một video thực hành**. Trang phải có tiêu đề, trình phát gốc, bản chép lời, chú thích WebVTT và liên kết mở tệp trực tiếp. Các đường dẫn media sau là **dữ liệu minh họa**: khi triển khai thật, cần tạo tệp và phục vụ chúng từ máy chủ.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Bài học HTML: âm thanh và video</title>
    <link rel="stylesheet" href="/assets/media-lesson.css">
  </head>

  <body>
    <a href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Học Web</a></p>

      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/html">HTML</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <article>
        <h1>Âm thanh và video trong HTML</h1>
        <p>
          Nghe phần giới thiệu và xem minh họa tạo
          cấu trúc HTML. Nội dung văn bản luôn có
          sẵn nếu bạn không phát được tệp media.
        </p>

        <section aria-labelledby="audio-heading">
          <h2 id="audio-heading">Nghe: HTML tổ chức nội dung</h2>
          <p>Đoạn ghi âm tóm tắt vai trò của HTML.</p>

          <audio controls preload="none">
            <source
              src="/media/html-gioi-thieu.mp3"
              type="audio/mpeg">
            <source
              src="/media/html-gioi-thieu.ogg"
              type="audio/ogg">
            Trình duyệt không hỗ trợ phần tử audio.
          </audio>

          <p>
            <a href="/media/html-gioi-thieu.mp3">
              Mở trực tiếp tệp âm thanh giới thiệu
            </a>
          </p>

          <section aria-labelledby="audio-transcript-heading">
            <h3 id="audio-transcript-heading">Bản chép lời</h3>
            <p>
              <strong>Người hướng dẫn:</strong>
              HTML tạo ra cấu trúc và ý nghĩa cho
              các tiêu đề, đoạn văn, liên kết
              và biểu mẫu trong tài liệu web.
            </p>
          </section>
        </section>

        <section aria-labelledby="video-heading">
          <h2 id="video-heading">Xem: tạo tài liệu HTML đầu tiên</h2>
          <p>
            Video minh họa tạo tệp index.html và mở
            nội dung trong trình duyệt.
          </p>

          <figure>
            <video
              controls
              preload="metadata"
              poster="/media/html-poster.jpg"
              width="640"
              height="360">
              <source
                src="/media/html-thuc-hanh.webm"
                type="video/webm">
              <source
                src="/media/html-thuc-hanh.mp4"
                type="video/mp4">

              <track
                kind="captions"
                src="/media/html-thuc-hanh.vi.vtt"
                srclang="vi"
                label="Chú thích tiếng Việt"
                default>

              Trình duyệt không hỗ trợ phần tử video.
            </video>

            <figcaption>
              Minh họa thao tác tạo trang HTML.
            </figcaption>
          </figure>

          <p>
            <a href="/media/html-thuc-hanh.mp4">
              Mở trực tiếp tệp video thực hành
            </a>
          </p>

          <section aria-labelledby="steps-heading">
            <h3 id="steps-heading">Các bước bằng văn bản</h3>
            <ol>
              <li>Tạo tệp có tên <code>index.html</code>.</li>
              <li>Thêm <code>&lt;!doctype html&gt;</code>
                  và các phần tử cấu trúc cơ bản.</li>
              <li>Đặt một tiêu đề
                  <code>&lt;h1&gt;</code> trong body.</li>
              <li>Lưu tệp và mở bằng trình duyệt.</li>
            </ol>
          </section>
        </section>

        <p>
          Xem thêm
          <a href="/html/huong-dan">hướng dẫn HTML bằng văn bản</a>.
        </p>
      </article>
    </main>

    <footer>
      <p>Tài liệu minh họa cho người học WEB_HTML.</p>
    </footer>
  </body>
</html>
~~~

### Tại sao ví dụ này vẫn hữu ích khi tài nguyên gặp lỗi?

1. **HTML có cấu trúc:** `<main>`, `<article>`, `<section>`, `<h1>` đến `<h3>` đặt tên và phân nhóm nội dung rõ ràng.
2. **Âm thanh/video có điều khiển:** `controls` không phụ thuộc JavaScript do tác giả viết.
3. **Nguồn thay thế:** mỗi media có nhiều `<source>`. Đây là phương án hỗ trợ định dạng, không phải bảo đảm tệp nào cũng phát được.
4. **Liên kết bên ngoài phần tử:** vẫn hiển thị khi nguồn media không hỗ trợ, giúp người dùng thử mở hoặc tải tệp trực tiếp.
5. **Bản chép lời và các bước văn bản:** người dùng có thể học nội dung chính mà không cần phát được audio/video.
6. **Track WebVTT:** dùng cho chú thích âm thanh theo thời gian của video; cần tệp thật được biên soạn chính xác.
7. **Poster chỉ bổ sung:** nếu ảnh `poster` lỗi, tên và mô tả video vẫn nằm trong HTML.
8. **Không có JavaScript:** trình phát cơ bản, liên kết, mục lục điều hướng và transcript không cần script để tồn tại.

Trong ứng dụng thật, transcript và danh sách bước phải được kiểm tra **khớp với nội dung media thực**, không chỉ đặt một đoạn văn bất kỳ để có hình thức “đã có phương án thay thế”.

### CSS bổ sung, không quyết định nội dung

Có thể tạo stylesheet `/assets/media-lesson.css` trong dự án thật:

~~~css
body {
  max-width: 72rem;
  margin-inline: auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

article {
  max-width: 55rem;
}

audio,
video {
  display: block;
  max-width: 100%;
}

video {
  height: auto;
}

figure {
  margin: 1rem 0;
}

figcaption {
  font-style: italic;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

Nếu stylesheet không tải, các tiêu đề, đoạn văn, `<audio>`, `<video>` và liên kết vẫn có mặt. CSS giúp bố cục video phù hợp màn hình hơn, nhưng không nên là nơi lưu lời thoại hoặc hướng dẫn thiết yếu.

## 8. Trình duyệt tạo DOM và tải media như thế nào?

Quá trình tổng quát:

~~~text
Tải tài liệu HTML
        │
        ▼
Phân tích thẻ và tạo DOM
        │
        ├── Gặp <audio> / <video>
        │      ├── Đọc thuộc tính và danh sách <source>
        │      ├── Xem xét loại MIME / khả năng phát
        │      ├── Chọn nguồn phù hợp nếu có
        │      └── Tùy preload, chính sách và điều kiện:
        │             tải siêu dữ liệu hoặc dữ liệu media
        │
        ├── Gặp <track> → có thể tải tệp WebVTT khi cần
        │
        └── Gặp stylesheet / script → tải, xử lý theo quy tắc riêng
        │
        ▼
Người dùng điều khiển phát, dừng, tua và chọn track
~~~

Mô hình này là sơ đồ học tập, không phải một lịch trình cứng cho mọi trình duyệt. Lựa chọn nguồn, thời điểm tải, cách xử lý khi mất mạng và lượng dữ liệu lấy trước phụ thuộc trình duyệt, thiết bị và chính sách mạng.

### Các trạng thái và sự kiện cơ bản

Nếu ứng dụng cần hiển thị thông báo tình trạng tải, JavaScript có thể lắng nghe một số sự kiện của media:

| Sự kiện | Ý nghĩa thường gặp | Dùng để làm gì? |
| --- | --- | --- |
| `loadstart` | Trình duyệt bắt đầu quá trình tải tài nguyên media. | Hiển thị rằng nguồn đang được kiểm tra/tải. |
| `loadedmetadata` | Siêu dữ liệu như thời lượng hoặc kích thước đã sẵn có. | Hiển thị thời lượng nếu có. |
| `canplay` | Trình duyệt ước tính có thể bắt đầu phát với dữ liệu hiện có. | Cập nhật trạng thái sẵn sàng. |
| `play` | Trạng thái phát được yêu cầu/bắt đầu. | Cập nhật giao diện mô tả. |
| `pause` | Media chuyển sang trạng thái tạm dừng. | Cập nhật chỉ báo tạm dừng. |
| `ended` | Media phát đến cuối. | Hiển thị thông báo hoàn thành. |
| `error` | Xảy ra lỗi với nguồn media. | Hướng dẫn người dùng dùng liên kết hoặc bản chép lời. |

Không nên hiển thị “Lỗi 404” chỉ dựa trên `error`: lỗi media có thể do codec, dữ liệu hỏng, yêu cầu bị hủy hoặc lỗi mạng. Để biết HTTP status cụ thể, xem **Network** hoặc nhật ký phía máy chủ.

Ví dụ tăng cường bằng JavaScript, **không thay thế trình phát gốc**:

~~~html
<video id="demo-video" controls width="640" height="360">
  <source src="/media/demo.mp4" type="video/mp4">
</video>

<p id="video-status" role="status">
  Bạn có thể nhấn Phát để xem video.
</p>

<p>
  <a href="/media/demo.mp4">Mở video trực tiếp</a>
</p>

<script>
  const video = document.getElementById("demo-video");
  const status = document.getElementById("video-status");

  video.addEventListener("loadedmetadata", () => {
    status.textContent = "Đã nhận thông tin video; có thể thử phát.";
  });

  video.addEventListener("error", () => {
    status.textContent =
      "Không thể phát video. Hãy dùng liên kết hoặc hướng dẫn bằng văn bản.";
  });

  video.addEventListener("ended", () => {
    status.textContent = "Video đã phát xong.";
  });
</script>
~~~

Khi script bị chặn, `<video controls>` và liên kết vẫn có thể dùng, còn đoạn trạng thái ban đầu vẫn mô tả thao tác cơ bản. Ứng dụng phức tạp nên tránh thông báo live region quá dày gây nhiễu khi có nhiều sự kiện tải.

## 9. Kiểm tra và xử lý lỗi khi media không phát

Đối với audio/video, cách kiểm tra có hệ thống thường nhanh hơn việc sửa HTML theo phỏng đoán.

### Bước 1 — Kiểm tra URL nguồn và lỗi HTTP

- Mở DevTools → **Network**, tải lại trang và kích hoạt nút Phát nếu media chưa được tải theo gợi ý `preload`.
- Tìm yêu cầu đến tệp `.mp3`, `.mp4`, `.webm` hoặc `.vtt`.
- Kiểm tra **Request URL**, **Status**, **Content-Type** và phản hồi thực.
- `404` thường chỉ ra URL không có tài nguyên được phục vụ; `403` có thể là vấn đề quyền; `5xx` có thể do máy chủ; lỗi kết nối có thể xảy ra trước khi nhận HTTP status.
- Nếu nguồn bị chuyển hướng, xem URL sau chuyển hướng và liệu tài nguyên đích có còn truy cập được không.

Đường dẫn `/media/bai-hoc.mp4` bắt đầu từ gốc đường dẫn của website, không phải thư mục của tệp HTML. `media/bai-hoc.mp4` không có dấu `/` đầu thì được phân giải tương đối từ URL cơ sở. Việc thiếu/sai dấu gạch chéo thường gây lỗi khác nhau giữa môi trường phát triển và triển khai.

### Bước 2 — Kiểm tra MIME, codec và dữ liệu thật

Một tệp MP4 có thể tải thành công nhưng vẫn không phát:

- Máy chủ có trả nội dung HTML báo lỗi thay vì tệp video không?
- Codec video/âm thanh bên trong có được trình duyệt trên thiết bị đó hỗ trợ không?
- Tệp có bị hỏng hoặc chưa được tạo đầy đủ không?
- Có cấu hình máy chủ hoặc yêu cầu byte range ảnh hưởng khả năng tua không?
- Có thể mở tệp trực tiếp trong một trình duyệt khác hoặc môi trường phát thử khác không?

Không dựa vào `type="video/mp4"` để bảo đảm giải mã: đó là khai báo về tài nguyên, không phải công cụ chuyển mã. Khi cần hỗ trợ nhiều trình duyệt, hãy xuất ra các phiên bản media phù hợp và kiểm tra trên thiết bị mục tiêu.

### Bước 3 — Kiểm tra phụ đề/chú thích âm thanh

Nếu video phát nhưng không thấy caption:

1. Tệp `.vtt` có tồn tại, trả nội dung hợp lệ và đúng MIME không?
2. Tệp có dòng `WEBVTT` và cue đúng cú pháp/thời gian không?
3. `src` của `<track>` có trỏ đúng đường dẫn?
4. `srclang` và `kind` có phù hợp không?
5. Trình phát có hỗ trợ bật/chọn track và người dùng đã bật caption chưa?
6. Nếu track khác nguồn, cấu hình CORS có cho phép tải không?

Nên phục vụ media và WebVTT cùng origin khi có thể để đơn giản hóa triển khai. Với track cross-origin, cần cấu hình `crossorigin` và header CORS tương ứng theo yêu cầu trình duyệt; thêm thuộc tính một phía mà máy chủ không cho phép **không giải quyết được lỗi**.

### Bước 4 — Xác nhận điều khiển và phương án nội dung thay thế

- Dùng Tab và các phím thích hợp để tiếp cận điều khiển native; thử phát, tạm dừng, tua và thay đổi âm lượng.
- Thử phóng to trang và dùng màn hình nhỏ; trình phát có bị tràn khung hoặc bị lớp CSS che không?
- Chặn CSS/JavaScript; đảm bảo `controls` vẫn có mặt.
- Chặn tệp video/audio và hình poster; xác nhận **liên kết trực tiếp, transcript và hướng dẫn văn bản** vẫn hữu ích.
- Với video có lời nói, thử bật caption; với phần hình ảnh quan trọng, kiểm tra mô tả bằng lời nói hoặc bằng văn bản.
- Nếu có trình đọc màn hình, kiểm tra thứ tự đọc tiêu đề, trình phát, transcript và các liên kết.

### Bảng phân loại lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Không thấy nút phát | Thiếu `controls` hoặc CSS/JS che giao diện. | Bật `controls`, thử không có CSS. |
| Trình phát hiện nhưng không phát | Đường dẫn lỗi, codec không hỗ trợ hoặc tệp hỏng. | Network, MIME, thử nguồn khác, kiểm tra tệp. |
| Video có tiếng nhưng không có phụ đề | Thiếu/mất WebVTT, track không chọn, cue sai. | Kiểm tra `<track>`, tệp `.vtt` và lựa chọn trong trình phát. |
| Poster không hiện | URL `poster` lỗi hoặc ảnh không được tải. | Kiểm tra Network; tên video vẫn phải có trong HTML. |
| Autoplay không chạy | Chính sách trình duyệt chặn, nhất là khi phát có tiếng. | Tránh coi autoplay là yêu cầu bắt buộc; dùng `controls`. |
| Không tua được | Tệp/server/khả năng xử lý byte range hoặc siêu dữ liệu có vấn đề. | Kiểm tra phản hồi khi tua và cấu hình máy chủ. |
| Trình phát hoạt động trên một máy nhưng lỗi ở máy khác | Codec, trình duyệt, hệ điều hành hoặc chính sách khác. | Thử trên thiết bị mục tiêu và cung cấp nhiều nguồn phù hợp. |
| Mất toàn bộ bài học khi media lỗi | Nội dung thiết yếu chỉ nằm trong video/audio. | Thêm transcript, bước hướng dẫn, văn bản thay thế và liên kết. |

## 10. Lỗi thường gặp khi viết audio/video trong HTML

**Lỗi 1 — Chỉ đặt `src` mà quên `controls` cho nội dung cần phát.** Người dùng không thấy cách điều khiển khi không có JavaScript tùy chỉnh.

**Lỗi 2 — Nghĩ chữ bên trong `<video>` luôn xuất hiện nếu không phát được MP4.** Nội dung dự phòng bên trong chủ yếu dành cho trường hợp phần tử media không được hỗ trợ; khi codec lỗi nhưng `<video>` vẫn được hỗ trợ, không thể trông cậy vào nó. Đặt **liên kết và transcript bên ngoài**.

**Lỗi 3 — Coi đuôi `.mp4` là bằng chứng codec được hỗ trợ.** MP4 là định dạng chứa; cần kiểm tra các codec bên trong và môi trường phát.

**Lỗi 4 — Khai báo nhiều `<source>` nhưng tất cả đều sai URL hoặc chứa cùng một tệp lỗi.** Nguồn dự phòng phải là tệp thực, có nội dung tương đương và được chuẩn bị đúng.

**Lỗi 5 — Dùng `autoplay` cho nội dung học có tiếng.** Trình duyệt có thể chặn; người dùng cũng có thể bị gián đoạn. Nên để họ chủ động phát.

**Lỗi 6 — Đặt `autoplay="false"` và tưởng đã tắt.** Đây là thuộc tính boolean; chỉ sự hiện diện đã bật. Hãy bỏ thuộc tính.

**Lỗi 7 — Cho rằng `poster` hoặc `<figcaption>` thay thế caption/transcript.** Poster là hình đại diện, figcaption là chú thích hình; chúng không chuyển lời nói trong video thành văn bản theo thời gian.

**Lỗi 8 — Có WebVTT nhưng cue sai nội dung hoặc không đồng bộ.** Phụ đề phải phản ánh nội dung thật và thời gian đúng, không chỉ hợp lệ về cú pháp.

**Lỗi 9 — Chỉ có nội dung nói mà không có bản chép lời.** Người không nghe được hoặc không phát được tệp mất nội dung học; thêm văn bản tương đương.

**Lỗi 10 — Đặt thao tác quan trọng trong video nhưng lời dẫn không mô tả.** Người không nhìn thấy hình khó theo dõi; thêm mô tả âm thanh hoặc hướng dẫn văn bản.

**Lỗi 11 — Xây trình phát bằng các `<div>` có sự kiện click nhưng không hỗ trợ bàn phím.** Các phần tử không có vai trò điều khiển gốc không tự có tên, hành vi và thứ tự focus của nút; ưu tiên native controls.

**Lỗi 12 — Quên thử khi CSS, JS, media hoặc VTT không tải.** Một trang có hình thức đẹp chưa chắc truy cập được khi thiếu tài nguyên; phải kiểm tra kịch bản lỗi.

## 11. Thực hành

### Bài 1 — Viết bài nghe có nội dung tương đương

Bạn có tệp ghi âm minh họa tại `/media/gioi-thieu.mp3`, nội dung:

> Người hướng dẫn: HTML giúp cấu trúc trang web. CSS giúp trình bày nội dung.

Hãy viết HTML có:

1. Một `<h2>` đặt tên đoạn nghe.
2. `<audio controls>` và nguồn với MIME phù hợp.
3. Một liên kết mở trực tiếp tệp.
4. Một phần bản chép lời **hiển thị trong HTML**, khớp nội dung đã cho.

Giải thích vì sao văn bản “Trình duyệt không hỗ trợ audio” trong phần tử media không thay cho bản chép lời.

### Bài 2 — Cấu hình video có nguồn dự phòng

Một bài thực hành có hai tệp tương đương:

- `/media/thao-tac.webm` — tệp WebM đã được mã hóa tương thích với thiết bị mục tiêu.
- `/media/thao-tac.mp4` — tệp MP4 đã được mã hóa tương thích với thiết bị mục tiêu.

Có ảnh poster `/media/thao-tac.jpg` và tệp chú thích tiếng Việt `/media/thao-tac.vi.vtt`.

Hãy viết `<video>` có `controls`, `width="640"`, `height="360"`, `preload="metadata"`, hai `<source>` với MIME tương ứng và một `<track kind="captions">` có `srclang="vi"`, `label` dễ hiểu. Viết thêm một liên kết mở MP4 bên ngoài `<video>`.

### Bài 3 — Phân tích tình huống lỗi

Cho đoạn HTML:

~~~html
<video
  src="/media/bai-1.mp4"
  autoplay="false"
  poster="/media/bai-1.jpg">
  Trình duyệt không phát được video.
</video>
~~~

Giả sử `/media/bai-1.mp4` có codec trình duyệt không hỗ trợ.

Hãy chỉ ra ít nhất bốn vấn đề về khả năng dùng hoặc về giả định kỹ thuật, rồi đề xuất bản sửa phù hợp cho **video bài giảng có tiếng nói**.

### Bài 4 — Tạo WebVTT ngắn

Một video có:

- Từ giây 0,0 đến 2,5: “Mở trình soạn thảo.”
- Từ giây 2,8 đến 6,0: “Tạo tệp index.html.”
- Từ giây 6,2 đến 7,5: tiếng chuông báo hoàn thành.

Hãy viết nội dung tệp WebVTT với ba cue, đúng cấu trúc thời gian và có mô tả tiếng chuông ở cue cuối. Giải thích vì sao caption này tốt hơn việc chỉ viết hai câu lời nói.

### Bài 5 — Kiểm tra khi tải chậm hoặc lỗi

Dùng ví dụ ở mục 7 và lập bảng ghi nhận cho bốn trường hợp:

1. Tắt stylesheet do tác giả cung cấp.
2. Chặn JavaScript.
3. Chặn tệp MP4/WebM/MP3 nhưng vẫn tải HTML.
4. Chặn tệp `.vtt` hoặc poster.

Với từng trường hợp, cho biết trình phát, tiêu đề, bản chép lời, các bước bằng văn bản, liên kết dự phòng và caption còn hoạt động ở mức nào; nêu những điểm cần kiểm tra thêm bằng DevTools.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1 — Một cách viết:**

~~~html
<section aria-labelledby="listen-heading">
  <h2 id="listen-heading">Lời giới thiệu HTML</h2>
  <audio controls>
    <source src="/media/gioi-thieu.mp3" type="audio/mpeg">
    Trình duyệt không hỗ trợ phần tử audio.
  </audio>
  <p><a href="/media/gioi-thieu.mp3">Mở bài nghe</a></p>

  <h3>Bản chép lời</h3>
  <p>
    <strong>Người hướng dẫn:</strong>
    HTML giúp cấu trúc trang web.
    CSS giúp trình bày nội dung.
  </p>
</section>
~~~

Bản chép lời giúp người không nghe được hoặc không thể phát tệp tiếp cận nội dung nói, kể cả khi trình duyệt hỗ trợ phần tử audio nhưng tệp lỗi.

**Bài 2 — Khung tham khảo:**

~~~html
<video
  controls
  preload="metadata"
  poster="/media/thao-tac.jpg"
  width="640"
  height="360">
  <source src="/media/thao-tac.webm" type="video/webm">
  <source src="/media/thao-tac.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/thao-tac.vi.vtt"
    srclang="vi"
    label="Chú thích tiếng Việt"
    default>
</video>
<p>
  <a href="/media/thao-tac.mp4">Mở video thực hành</a>
</p>
~~~

**Bài 3:** Thiếu `controls`; `autoplay="false"` vẫn là autoplay vì thuộc tính có mặt; codec có thể không hỗ trợ dù tệp tồn tại; văn bản bên trong `<video>` không bảo đảm hiện ra khi codec lỗi; chưa có caption/transcript. Bản sửa nên bỏ autoplay, thêm controls, cung cấp nguồn thay thế có codec phù hợp, `<track>`, bản chép lời/mô tả cần thiết và liên kết trực tiếp bên ngoài.

**Bài 4 — Một tệp hợp lệ về cấu trúc:**

~~~vtt
WEBVTT

00:00:00.000 --> 00:00:02.500
Mở trình soạn thảo.

00:00:02.800 --> 00:00:06.000
Tạo tệp index.html.

00:00:06.200 --> 00:00:07.500
[Tiếng chuông báo hoàn thành]
~~~

Caption cuối mang thông tin âm thanh phi lời nói cần thiết cho người không nghe thấy chuông.

**Bài 5:** Khi thiếu CSS hoặc JS, HTML vẫn chứa tiêu đề, trình phát gốc, transcript, các bước và liên kết. Khi media lỗi, không phát được âm thanh/hình nhưng người dùng vẫn đọc được các nội dung thay thế; cần xem Network để phân loại lỗi. Khi VTT lỗi, video có thể vẫn phát nhưng caption không sẵn có; khi poster lỗi, video có thể vẫn phát và thông tin bằng văn bản vẫn phải rõ ràng.

</details>

## Ghi nhớ

`<audio>` và `<video>` là những **phần tử HTML có ngữ nghĩa cho nội dung đa phương tiện**. Bật `controls` cho nội dung người dùng cần phát, cung cấp nguồn và MIME phù hợp, kiểm tra codec thực tế, dùng `preload` thận trọng và tránh `autoplay` không cần thiết. **Video có lời nói cần caption phù hợp; audio/video có nội dung học cần bản chép lời hoặc hướng dẫn tương đương; thông tin hình ảnh quan trọng cần được mô tả.** Tất cả tiêu đề, liên kết và nội dung dự phòng quan trọng nên nằm trong HTML để trang còn hữu ích khi CSS, JavaScript hoặc media tải thất bại.

## Tài liệu tham khảo

- [WHATWG HTML Standard — Media elements](https://html.spec.whatwg.org/multipage/media.html)
- [WHATWG HTML Standard — The track element](https://html.spec.whatwg.org/multipage/media.html#the-track-element)
- [MDN — The audio element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/audio)
- [MDN — The video element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/video)
- [MDN — The source element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/source)
- [MDN — The track element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/track)
- [MDN — Web Video Text Tracks Format (WebVTT)](https://developer.mozilla.org/en-US/docs/Web/API/WebVTT_API/Web_Video_Text_Tracks_Format)
- [W3C WAI — Audio and Video Accessibility](https://www.w3.org/WAI/media/av/)

