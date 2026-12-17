# autoplay, muted, playsinline và các giới hạn của môi trường

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích chức năng và cách viết đúng của các thuộc tính Boolean `autoplay`, `muted` và `playsinline` trên phần tử media HTML.
2. Phân biệt **đề nghị phát tự động** của trang với **quyết định cho phép phát** của trình duyệt, người dùng và môi trường.
3. Hiểu vì sao video không có tiếng thường dễ được tự phát hơn media có âm thanh, và vì sao `playsinline` quan trọng trên một số thiết bị di động.
4. Viết HTML có điều khiển phát, văn bản thay thế, phụ đề/chú thích và phương án sử dụng khi video không tự chạy hoặc tải lỗi.
5. Xử lý Promise do phương thức JavaScript `play()` trả về, không giả định việc gọi `play()` là phát thành công.
6. Kiểm tra phát tự động, âm thanh, dữ liệu mạng và lỗi bằng DevTools trong nhiều tình huống thiết bị, kết nối và cài đặt.

Đây là bài của chương **Âm thanh và video** thuộc module **WEB_HTML**. Module hướng đến tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn sử dụng được khi trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên trong điều kiện không thuận lợi. Đối với media, điều đó có nghĩa là **không để khả năng hiểu nội dung hoặc thao tác chính của trang phụ thuộc vào autoplay**.

## 1. Trình duyệt phát âm thanh và video như thế nào?

HTML cung cấp hai phần tử media chính:

| Phần tử | Mục đích | Ví dụ nội dung |
| --- | --- | --- |
| `<audio>` | Phát tài nguyên âm thanh. | Bài nghe, podcast, lời thuyết minh. |
| `<video>` | Phát tài nguyên video, có thể kèm âm thanh. | Video bài giảng, hướng dẫn thao tác, hình động nền. |

Ví dụ cơ bản, **người dùng quyết định lúc nào phát**:

~~~html
<audio controls preload="metadata">
  <source src="media/gioi-thieu.mp3" type="audio/mpeg">
  Trình duyệt của bạn không hỗ trợ phần tử audio.
</audio>

<video controls preload="metadata" width="640" height="360"
       poster="images/bai-giang.jpg">
  <source src="media/bai-giang.webm" type="video/webm">
  <source src="media/bai-giang.mp4" type="video/mp4">
  Trình duyệt của bạn không hỗ trợ phần tử video.
</video>
~~~

Các đường dẫn chỉ minh họa. Muốn chạy thử, phải cung cấp những tệp thực sự tồn tại, có nội dung/codec được trình duyệt hỗ trợ và có quyền sử dụng phù hợp.

- `controls` yêu cầu trình duyệt cung cấp giao diện điều khiển media thông thường như phát, tạm dừng và thanh thời gian.
- `<source>` đưa ra các nguồn để trình duyệt cân nhắc theo kiểu dữ liệu và khả năng hỗ trợ.
- `preload="metadata"` gợi ý ưu tiên lấy thông tin như thời lượng, kích thước media, **không** buộc trình duyệt chỉ tải đúng lượng đó.
- `poster` là ảnh hiển thị ban đầu cho video, không phải ảnh thay thế cho mọi trường hợp lỗi.
- `width` và `height` tạo cơ sở cho vùng hiển thị có kích thước/tỉ lệ dự kiến, giúp hạn chế dịch chuyển bố cục.

Văn bản nằm bên trong `<video>` hoặc `<audio>` khi đặt sau các `<source>` chủ yếu là **fallback cho môi trường không hỗ trợ phần tử**. Nếu phần tử được hỗ trợ nhưng URL media lỗi hoặc codec không phù hợp, không nên giả định văn bản fallback đó sẽ xuất hiện cho người dùng. Hãy cung cấp **mô tả hoặc nội dung thay thế bên ngoài trình phát** nếu nội dung quan trọng.

## 2. Ba thuộc tính trọng tâm và ý nghĩa của chúng

### 2.1. `autoplay`: đề nghị bắt đầu phát tự động

~~~html
<video src="media/demo.mp4" autoplay controls></video>
~~~

`autoplay` cho biết tác giả muốn trình duyệt **tự bắt đầu phát khi có thể** mà không cần người dùng nhấn nút Play. Tuy nhiên, việc phát có được phép hay không còn phụ thuộc **chính sách autoplay**, cài đặt người dùng, quyền của tài liệu và trạng thái thiết bị. Đặt `autoplay` trong HTML **không phải cam kết** video sẽ phát.

Với media có âm thanh, nhiều trình duyệt hiện đại thường chặn phát tự động nếu chưa có hành động phù hợp từ người dùng hoặc chưa đáp ứng tiêu chí cho phép khác của trình duyệt.

### 2.2. `muted`: bắt đầu ở trạng thái tắt tiếng

~~~html
<video src="media/demo.mp4" muted controls></video>
~~~

`muted` yêu cầu video ở **trạng thái tắt tiếng ban đầu**. Đây không đồng nghĩa với việc tệp video không có track âm thanh: một video có âm thanh vẫn có thể được tải nhưng không phát tiếng ra loa khi trạng thái tắt tiếng đang có hiệu lực.

Trạng thái `muted` là yếu tố quan trọng của chính sách autoplay: **media không phát tiếng** thường có khả năng tự phát cao hơn media có tiếng. Nhưng môi trường vẫn có thể chặn hoặc trì hoãn nó.

### 2.3. `playsinline`: đề nghị phát video trong vùng trang

~~~html
<video src="media/demo.mp4" playsinline controls></video>
~~~

`playsinline` áp dụng cho `<video>`, báo rằng video nên được phát **ngay trong khung video thuộc trang** thay vì tự động chuyển sang chế độ toàn màn hình. Thuộc tính đặc biệt hữu ích trong thiết kế di động và với những trình duyệt mà chế độ toàn màn hình từng là hành vi mặc định.

Những điều `playsinline` **không làm**:

- Không bảo đảm autoplay sẽ được phép.
- Không tắt âm thanh.
- Không thay thế `controls` hoặc tạo điều khiển phát.
- Không ngăn người dùng chủ động mở toàn màn hình nếu trình duyệt hỗ trợ.
- Không thay đổi nội dung video hay codec của tệp nguồn.

### 2.4. Dùng chung các thuộc tính

Một mẫu thường gặp cho video ngắn phát không tiếng trong trang:

~~~html
<video
  autoplay
  muted
  playsinline
  loop
  controls
  width="640"
  height="360"
  poster="images/demo-poster.jpg">
  <source src="media/demo.webm" type="video/webm">
  <source src="media/demo.mp4" type="video/mp4">
</video>
~~~

Giải thích từng thành phần:

| Thuộc tính | Vai trò trong ví dụ |
| --- | --- |
| `autoplay` | Đề nghị tự bắt đầu phát. |
| `muted` | Khởi đầu không phát tiếng, tăng khả năng autoplay được phép trong nhiều môi trường. |
| `playsinline` | Đề nghị phát bên trong khung trang trên thiết bị hỗ trợ. |
| `loop` | Khi phát đến cuối thì lặp lại, phù hợp nếu video thực sự là đoạn lặp có chủ đích. |
| `controls` | Người dùng có cách dừng/tạm dừng hoặc thao tác media khi trình duyệt cung cấp. |
| `poster` | Ảnh minh họa khi video chưa phát; phải là tệp ảnh hợp lệ. |

**Không nên tự động dùng mẫu này cho mọi video bài giảng**: phát tự động có thể gây phân tâm, dùng dữ liệu ngoài ý muốn hoặc làm một số người gặp khó khăn với chuyển động liên tục. Video có lời giảng thường phù hợp hơn với **phát theo yêu cầu người dùng**.

## 3. Thuộc tính Boolean: có mặt là bật, không phải chuỗi true/false

`autoplay`, `muted`, `playsinline`, `controls` và `loop` là **Boolean attributes** trong HTML. Cách biểu diễn đúng để bật là **có thuộc tính**; để tắt thì **bỏ thuộc tính khỏi thẻ**.

| Cách viết | Ý nghĩa HTML |
| --- | --- |
| `<video autoplay>` | Có autoplay. |
| `<video autoplay="">` | Có autoplay. |
| `<video autoplay="autoplay">` | Có autoplay. |
| `<video autoplay="false">` | **Vẫn có autoplay**; chữ “false” không làm nó tắt. |
| `<video muted="false">` | **Vẫn khai báo muted**. |
| `<video playsinline="false">` | **Vẫn khai báo playsinline**. |
| `<video controls>` | Có điều khiển mặc định. |
| `<video>` | Không khai báo những thuộc tính Boolean nói trên. |

Ví dụ không đúng ý định:

~~~html
<!-- SAI nếu định tắt autoplay -->
<video src="media/bai-giang.mp4" autoplay="false" controls></video>
~~~

Muốn người dùng tự chọn thời điểm phát:

~~~html
<!-- ĐÚNG: bỏ autoplay, giữ controls -->
<video src="media/bai-giang.mp4" controls></video>
~~~

Trong JavaScript, một số trạng thái dùng **giá trị Boolean thực** để bật/tắt:

~~~js
const video = document.querySelector("video");

video.autoplay = false;
video.muted = true;
video.playsInline = true;
~~~

Ở đây `false` và `true` là **Boolean của JavaScript**, khác với chuỗi `"false"` nằm trong thuộc tính HTML. Với thuộc tính `muted`, cần phân biệt:

- `video.muted`: trạng thái tắt tiếng **đang có hiệu lực** trong trình phát.
- `video.defaultMuted`: phản ánh trạng thái tắt tiếng **mặc định theo thuộc tính** `muted` trên HTML.
- Khi người dùng tự bật tiếng bằng controls, `video.muted` có thể thay đổi trong khi thuộc tính `muted` trong HTML vẫn còn.

Để bỏ hẳn thuộc tính Boolean khỏi DOM:

~~~js
video.removeAttribute("autoplay");
video.removeAttribute("playsinline");
~~~

Thay đổi thuộc tính lúc media đang phát **không tự động đảo ngược mọi hành vi đã xảy ra**. Ví dụ bỏ `autoplay` không nhất thiết làm video hiện đang phát tự dừng; muốn dừng thì dùng phương thức `pause()`.

## 4. Vì sao autoplay có thể bị chặn?

Một video tự phát có tiếng có thể bất ngờ phát âm thanh khi người dùng mở trang; một trang có nhiều video tự phát cũng có thể tiêu thụ dữ liệu và năng lượng. Vì vậy, trình duyệt và nền tảng có **chính sách hạn chế autoplay** để bảo vệ trải nghiệm người dùng.

### Phát tự động có tiếng và không tiếng

| Trường hợp | Khả năng trong nhiều trình duyệt hiện đại | Thiết kế nên làm |
| --- | --- | --- |
| `<audio autoplay>` có âm thanh | Thường bị chặn nếu chưa có điều kiện cho phép. | Đưa controls và để người dùng tự bật phát. |
| `<video autoplay>` có tiếng | Thường bị chặn nếu chưa có tương tác/điều kiện phù hợp. | Tránh kỳ vọng tự phát; cho người dùng nhấn Play. |
| `<video autoplay muted>` | Thường được phép hơn vì không phát tiếng, nhưng **không bảo đảm**. | Có poster/controls và không phụ thuộc vào autoplay. |
| Video không có track âm thanh, có `autoplay` | Thường có thể được xem là media không phát tiếng theo chính sách. | Vẫn cần kiểm tra trên thiết bị thật. |
| Người dùng nhấn Play bằng controls | Hành động trực tiếp thường đáp ứng yêu cầu kích hoạt của trình duyệt. | Thiết kế mặc định đáng tin cậy cho bài giảng. |

Chính sách cụ thể khác nhau giữa trình duyệt, phiên bản, hệ điều hành và cài đặt. Một số trình duyệt có thể cân nhắc tương tác trước đó với website, quyền phát media, hoặc những điều kiện riêng. **Không xây dựng chức năng thiết yếu dựa vào ngoại lệ chính sách ở một trình duyệt**.

### “Có tương tác của người dùng” nghĩa là gì?

Một hành động thực như nhấp nút hoặc chạm vào điều khiển phát có thể tạo điều kiện cho phép phát media. Tuy nhiên:

- Không phải mọi thao tác cuộn trang hoặc chạm bất kỳ đều được coi là kích hoạt hợp lệ cho mọi trình duyệt.
- Điều kiện cho phép có thể chỉ tồn tại trong một khoảng hoặc ngữ cảnh nhất định.
- Gọi `play()` qua bộ hẹn giờ không biến lời gọi đó thành thao tác của người dùng.
- Một lần người dùng tương tác không bảo đảm mọi media hoặc iframe sau đó đều được phép tự phát.

Hãy thiết kế luồng **nhấp nút để phát** có ý nghĩa, thay vì cố tạo một lần “tương tác giả” để lách chính sách.

### Trình duyệt có thể từ chối vì nhiều lý do

Ngoài chính sách phát tự động, media còn có thể không chạy do:

1. URL sai hoặc máy chủ trả lỗi.
2. Định dạng/container hoặc codec không được trình duyệt hỗ trợ.
3. Mạng chậm, bị ngắt hoặc người dùng bật chế độ tiết kiệm dữ liệu.
4. Thiết bị đang ở chế độ tiết kiệm năng lượng, tab không hiển thị hoặc trình duyệt hạn chế xử lý trong nền.
5. Quyền của iframe hoặc chính sách của trang cha không cho phép autoplay.
6. Người dùng chủ động tắt autoplay trong phần cài đặt trình duyệt hoặc hệ thống.

Vì thế **“video không phát” không đồng nghĩa “HTML sai cú pháp”**. Cần kiểm tra cả tài nguyên, codec, chính sách và trạng thái thực tế.

## 5. `playsinline` trên thiết bị di động

### 5.1. Inline và fullscreen là hai cách trình bày khác nhau

**Inline:** video giữ vị trí trong tài liệu; người dùng vẫn thấy các nội dung xung quanh và có thể tiếp tục đọc trang.

**Fullscreen:** video chiếm một giao diện toàn màn hình hoặc chế độ xem chuyên dụng, tách khỏi bố cục đang đọc.

Trên một số phiên bản thiết bị/trình duyệt di động, đặc biệt trong lịch sử của Safari trên iPhone, video có thể tự chuyển sang cách phát toàn màn hình khi không được yêu cầu inline. `playsinline` giúp nêu rõ **ý định giữ video trong trang**:

~~~html
<video playsinline controls width="360" height="202">
  <source src="media/huong-dan.mp4" type="video/mp4">
</video>
~~~

`playsinline` chỉ là một phần của yêu cầu; cách trình duyệt xử lý còn chịu ảnh hưởng phiên bản, cài đặt và giao diện thiết bị. Đừng khẳng định nó buộc mọi môi trường phát inline hoặc cấm người dùng chọn toàn màn hình.

### 5.2. `playsinline` không thay thế `muted`

Ví dụ:

~~~html
<!-- Có ý định inline nhưng vẫn có thể bị chặn autoplay có tiếng -->
<video autoplay playsinline controls src="media/video-co-tieng.mp4"></video>
~~~

Muốn đề nghị video tự phát mà không phát tiếng:

~~~html
<video
  autoplay
  muted
  playsinline
  controls
  src="media/video-khong-tieng-ban-dau.mp4">
</video>
~~~

Trong ví dụ thứ hai, `muted` xử lý **trạng thái âm thanh**, `playsinline` xử lý **cách hiển thị**, `autoplay` đưa ra **yêu cầu phát tự động**. Ba thuộc tính phục vụ ba việc khác nhau.

### 5.3. Kiểm thử trên thiết bị thật

Giả lập giao diện di động bằng DevTools hữu ích để kiểm tra kích thước khung, nhưng không luôn mô phỏng toàn bộ chính sách media của Safari iOS, Android, chế độ tiết kiệm năng lượng hoặc tương tác chạm. Khi một tính năng phụ thuộc autoplay/inline trên di động, hãy thử ít nhất trên các trình duyệt và thiết bị mục tiêu của sản phẩm.

## 6. Phát theo yêu cầu người dùng: mẫu an toàn cho video bài học

Một video có lời giảng, phỏng vấn hoặc thông tin quan trọng nên ưu tiên cho **người học chủ động nhấn Play**. Bắt đầu với một tài liệu HTML có điều khiển, poster, phụ đề khi có âm thanh và nội dung mô tả ngoài trình phát:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bài học: Cấu trúc tài liệu HTML</title>
</head>
<body>
  <main>
    <h1>Cấu trúc tài liệu HTML</h1>
    <p>
      Video giải thích doctype, head và body.
      Hãy nhấn Play khi bạn muốn bắt đầu.
    </p>

    <video
      controls
      playsinline
      preload="metadata"
      poster="images/html-poster.jpg"
      width="640"
      height="360">
      <source src="media/html-lesson.webm" type="video/webm">
      <source src="media/html-lesson.mp4" type="video/mp4">
      <track
        kind="captions"
        src="captions/html-lesson.vi.vtt"
        srclang="vi"
        label="Tiếng Việt">
      Trình duyệt của bạn không hỗ trợ phần tử video.
    </video>

    <section aria-labelledby="noi-dung-thay-the">
      <h2 id="noi-dung-thay-the">Tóm tắt bài học bằng văn bản</h2>
      <p>
        Tài liệu HTML bắt đầu bằng doctype. Phần head chứa metadata,
        còn body chứa nội dung chính được trình bày cho người đọc.
      </p>
    </section>
  </main>
</body>
</html>
~~~

Đoạn mã trên **không có `autoplay`**. Điều này:

- Tôn trọng thời điểm người học muốn nghe lời giảng.
- Tránh phát âm thanh bất ngờ.
- Giảm phụ thuộc vào chính sách autoplay.
- Vẫn có nội dung tóm tắt HTML khi tệp video chưa tải hoặc nguồn gặp lỗi.

**Lưu ý thực thi:** Tệp `.vtt` phải tồn tại và có cú pháp WebVTT hợp lệ; tệp video phải có audio/captions phù hợp. Muốn thử caption, bạn phải chuẩn bị một tệp riêng trên máy chủ. Văn bản tóm tắt không tự động thay thế hoàn toàn phụ đề chính xác hay **bản chép lời đầy đủ** khi nội dung video mang nhiều thông tin; hãy cung cấp hình thức tương đương theo nhu cầu truy cập.

### Một đoạn WebVTT có thể dùng để hình dung

~~~vtt
WEBVTT

00:00:00.000 --> 00:00:03.000
Chào mừng đến với bài học cấu trúc HTML.

00:00:03.000 --> 00:00:07.000
Phần head chứa siêu dữ liệu, body chứa nội dung trang.
~~~

Đây chỉ là **ví dụ nội dung** của tệp `captions/html-lesson.vi.vtt`; trong bài đang soạn không tự tạo tệp đó. Thời gian phụ đề phải khớp media thực tế. Tại máy chủ, cần phục vụ tệp VTT phù hợp (thông thường với kiểu MIME `text/vtt`) và kiểm tra tải phụ đề trong trình duyệt.

## 7. Video nền hoặc hình động lặp: khi nào cân nhắc autoplay?

Đôi khi website dùng đoạn video **không có tiếng hoặc đã tắt tiếng**, ví dụ hình động minh họa một thao tác ngắn. Nếu video chỉ để trang trí và được dùng như ảnh động, `autoplay muted loop playsinline` có thể phù hợp hơn video bài giảng có lời.

~~~html
<figure>
  <video
    autoplay
    muted
    playsinline
    loop
    controls
    preload="metadata"
    poster="images/giao-dien-tinh.jpg"
    width="480"
    height="270">
    <source src="media/giao-dien-lap.webm" type="video/webm">
    <source src="media/giao-dien-lap.mp4" type="video/mp4">
  </video>
  <figcaption>
    Minh họa cách bố cục trang thay đổi khi thu hẹp cửa sổ.
  </figcaption>
</figure>
~~~

Ở đây, `controls` cho phép người dùng tạm dừng theo khả năng điều khiển gốc của trình duyệt. Nếu quyết định bỏ controls để tạo nền thuần trang trí, **phải có cách dừng hoặc ẩn chuyển động phù hợp** khi cần, đặc biệt nếu chuyển động lặp và diễn ra đồng thời với nội dung khác.

### Lưu ý về người nhạy cảm với chuyển động

Không phải ai cũng thoải mái với ảnh động tự phát. Hãy cân nhắc:

- Cài đặt **Reduce motion / Giảm chuyển động** của thiết bị hoặc trình duyệt.
- Khả năng dừng/tạm dừng nội dung chuyển động.
- Thông tin có thể đọc bằng văn bản hoặc ảnh tĩnh, không phụ thuộc vào video đang chạy.
- Chi phí dữ liệu và pin của việc phát liên tục.

CSS và JavaScript có thể kiểm tra media query `prefers-reduced-motion`, nhưng **trình duyệt không tự động xóa thuộc tính `autoplay` trên mọi video** chỉ vì người dùng bật giảm chuyển động. Tác giả phải thiết kế cách ứng xử phù hợp.

**Chú ý quan trọng:** Nếu bạn viết sẵn `autoplay` ngay trong HTML rồi mới chạy mã kiểm tra cài đặt giảm chuyển động, video có thể đã bắt đầu tải hoặc phát trước khi mã kịp xử lý. Với sản phẩm cần tôn trọng cài đặt này ngay từ đầu, nên **khởi đầu không autoplay**, rồi cân nhắc chỉ đề nghị phát bằng JavaScript khi điều kiện phù hợp (xem phần tiếp theo).

## 8. JavaScript: xử lý `play()` thành công hoặc bị từ chối

### 8.1. `play()` trả về Promise

Trong các trình duyệt hiện đại:

~~~js
const video = document.querySelector("video");
video.play();
~~~

`video.play()` **không đồng nghĩa** là trình duyệt đã phát được ngay. Phương thức thường trả về một **Promise**:

- Promise được **fulfill** khi trình duyệt đã bắt đầu phát.
- Promise có thể **reject** khi chính sách không cho phép hoặc có lỗi phát.
- `NotAllowedError` là một tên lỗi thường gặp khi việc phát bị chính sách chặn.
- `NotSupportedError` có thể xuất hiện khi media không được hỗ trợ; các lỗi khác cũng có thể xảy ra.

Nếu không xử lý Promise bị từ chối, Console có thể xuất hiện cảnh báo về Promise rejection, và giao diện có thể báo nhầm rằng video đang chạy.

Ví dụ xử lý:

~~~js
const video = document.getElementById("lesson-video");
const status = document.getElementById("playback-status");

async function tryPlay() {
  try {
    await video.play();
    status.textContent = "Video đã bắt đầu phát.";
  } catch (error) {
    console.warn("Không thể bắt đầu phát video:", error.name);
    status.textContent =
      "Video chưa thể phát tự động. Hãy dùng nút Play trên trình phát.";
  }
}
~~~

Đoạn mã trên **chỉ định nghĩa hàm**; chưa gọi `tryPlay()`. Trong ứng dụng thật, hãy gọi theo một điều kiện rõ ràng, không gọi ngẫu nhiên. Nếu chỉ cần phát khi người dùng nhấn Play, controls gốc đã đủ và thậm chí không cần viết JavaScript này.

### 8.2. Thiết kế video có thể dùng ngay cả khi JavaScript lỗi

Một cách an toàn là **không đặt `autoplay` trong HTML mặc định**:

~~~html
<video
  id="intro-video"
  controls
  muted
  playsinline
  preload="metadata"
  width="480"
  height="270"
  poster="images/intro.jpg">
  <source src="media/intro.mp4" type="video/mp4">
</video>

<p id="intro-status" role="status">
  Bạn có thể nhấn Play để xem video.
</p>
~~~

Khi video này chỉ mang tính trang trí và người dùng **không yêu cầu giảm chuyển động**, mã có thể thử phát:

~~~js
const introVideo = document.getElementById("intro-video");
const introStatus = document.getElementById("intro-status");
const reduceMotion = window.matchMedia(
  "(prefers-reduced-motion: reduce)"
).matches;

if (reduceMotion) {
  introStatus.textContent =
    "Video đang tạm dừng để tôn trọng cài đặt giảm chuyển động.";
} else {
  introVideo.play().then(
    () => {
      introStatus.textContent = "Video đang phát không có tiếng.";
    },
    () => {
      introStatus.textContent =
        "Không phát tự động được. Bạn có thể nhấn Play.";
    }
  );
}
~~~

**Điểm cần hiểu:**

1. HTML vẫn cung cấp controls và poster, không phụ thuộc vào JavaScript để người dùng bắt đầu phát.
2. Video ban đầu ở trạng thái `muted`, nên ứng dụng **đề nghị phát không tiếng**.
3. Nếu người dùng thích giảm chuyển động, mã không gọi `play()` tự động.
4. Nếu Promise bị từ chối, giao diện không giả vờ rằng video đã phát.
5. Việc phát có thể bị tạm dừng sau khi bắt đầu vì mất mạng, chuyển tab hoặc lựa chọn của người dùng; thông báo “đang phát” không phải cam kết trạng thái vĩnh viễn.

Ví dụ này phù hợp hơn cho minh họa chuyển động **không thiết yếu**, không nên tự ý áp dụng để phát lời giảng hoặc âm thanh quảng cáo.

### 8.3. Muốn tạo nút Play tùy chỉnh thì sao?

Nút thực hiện hành động phải là `<button>`, không phải `<a href="#">`:

~~~html
<button type="button" id="play-lesson">
  Phát bài học
</button>
<p id="play-message" role="status"></p>

<video id="lesson" controls playsinline preload="metadata">
  <source src="media/lesson.mp4" type="video/mp4">
</video>
~~~

~~~js
const button = document.getElementById("play-lesson");
const lesson = document.getElementById("lesson");
const message = document.getElementById("play-message");

button.addEventListener("click", async () => {
  try {
    await lesson.play();
    message.textContent = "Bài học đang phát.";
  } catch {
    message.textContent =
      "Không thể phát video. Hãy kiểm tra kết nối hoặc tệp media.";
  }
});
~~~

Lời gọi `play()` bắt đầu trực tiếp từ **sự kiện nhấp nút của người dùng**, nên có cơ hội đáp ứng chính sách kích hoạt hơn so với lời gọi trong bộ hẹn giờ. Tuy nhiên, có thể vẫn xảy ra lỗi media; vẫn cần xử lý từ chối.

## 9. Phát tự động trong iframe và Permissions Policy

Một video có thể được nhúng từ dịch vụ khác trong `<iframe>` thay vì phát trực tiếp qua `<video>` của trang cha. Khi đó, chính sách của trang cha, quyền được cấp cho iframe, trình duyệt và chương trình phát của bên thứ ba đều có thể ảnh hưởng.

Ví dụ minh họa:

~~~html
<iframe
  src="https://player.example/embed/lesson-01"
  title="Video bài học HTML"
  width="640"
  height="360"
  loading="lazy"
  allow="autoplay; fullscreen"
  allowfullscreen>
</iframe>
~~~

Tên miền `player.example` là địa chỉ giả định để giải thích cấu trúc, không phải một dịch vụ phát video cụ thể.

Ở đây:

- `allow="autoplay; fullscreen"` đề nghị cấp các tính năng tương ứng cho nội dung iframe, trong phạm vi chính sách mà tài liệu cha cho phép.
- `title` giúp đặt tên nội dung khung cho công nghệ hỗ trợ.
- `loading="lazy"` gợi ý trì hoãn tải iframe cho đến khi phù hợp; không phải chỉ thị autoplay.
- `allowfullscreen` là một cách khai báo quyền toàn màn hình được dùng rộng rãi; không liên quan trực tiếp đến việc tắt tiếng.

**Không nên hiểu nhầm:** `allow="autoplay"` **không ép** video phát tự động. Nó chỉ là một phần của cơ chế **Permissions Policy** cho iframe. Nếu người dùng/trình duyệt chặn autoplay có tiếng, nhà cung cấp video không yêu cầu autoplay, hoặc trang cha không thể cấp quyền, video vẫn có thể không phát. Ngoài ra, nhà cung cấp iframe có thể yêu cầu tham số URL hoặc API riêng để biểu thị mong muốn phát; không thể suy đoán một cú pháp dùng chung cho mọi dịch vụ.

Nếu phần tử `<video>` trực tiếp trong trang không phát, đừng thêm `allow="autoplay"` vào một thẻ khác rồi mong nó giải quyết vấn đề: `allow` trong ví dụ này dành cho **iframe**, không phải cách bật autoplay cho phần tử video trực tiếp.

## 10. Ưu tiên người dùng và khả năng tiếp cận

### 10.1. Không phát âm thanh bất ngờ

Âm thanh tự động có thể làm người dùng giật mình, ảnh hưởng đến những người đang dùng trình đọc màn hình hoặc đang ở nơi cần yên tĩnh. Với bài giảng, podcast và video có lời nói, phương án mặc định tốt thường là:

~~~html
<audio controls preload="metadata">
  <source src="media/podcast.mp3" type="audio/mpeg">
</audio>
~~~

hoặc:

~~~html
<video controls playsinline preload="metadata"
       poster="images/lesson-cover.jpg"
       width="640" height="360">
  <source src="media/lesson.mp4" type="video/mp4">
</video>
~~~

Không cần `autoplay`; người dùng tự chọn thời điểm phát. Với audio, `playsinline` không phải thuộc tính có cùng ý nghĩa như ở video.

### 10.2. Phụ đề và bản chép lời

`muted` không tự tạo phụ đề. Một video có lời giảng có thể cần:

- Phụ đề đồng bộ với lời nói và âm thanh có ý nghĩa (thường dùng `<track kind="captions">`).
- Bản chép lời văn bản cho âm thanh; bổ sung mô tả thông tin hình ảnh khi cần.
- Điều khiển phát/tạm dừng và khả năng điều chỉnh âm lượng khi có tiếng.
- Thông tin hướng dẫn hoặc bài đọc thay thế nếu tài nguyên không tải.

Một video có nội dung quan trọng không nên chỉ truyền kiến thức bằng hiệu ứng hình ảnh chuyển động mà không có phần mô tả tương đương.

### 10.3. Giảm chuyển động và quyền tạm dừng

Đối với nội dung chuyển động tự bắt đầu và kéo dài, hãy cung cấp cách **tạm dừng, dừng hoặc ẩn** theo nhu cầu truy cập, đặc biệt khi nội dung chạy bên cạnh chữ. Khi thiết kế, cân nhắc tiêu chí trợ năng phù hợp như WCAG 2.2.2 (Pause, Stop, Hide) trong trường hợp áp dụng; không phải mọi đoạn video đều có cùng yêu cầu chi tiết.

Nếu `controls` gốc không đáp ứng cách sử dụng mong muốn, có thể cần nút dừng riêng được lập trình và thử nghiệm, nhưng không thay thế nút thật bằng một biểu tượng không có tên hoặc không điều khiển được bằng bàn phím.

### 10.4. Autoplay và hiệu năng tải

`preload` chỉ là **gợi ý**, không bảo đảm trình duyệt sẽ tải đúng lượng media được khai báo. Nếu `autoplay` được bật và trình duyệt thực sự muốn bắt đầu phát, browser có thể cần tải đủ dữ liệu để phát bất kể `preload="none"` hay `preload="metadata"`.

Với video lớn hoặc mạng di động:

- Không tự phát nội dung không cần thiết.
- Dùng `poster` có dung lượng hợp lý và tỉ lệ khung hình đúng.
- Dùng `preload="metadata"` hoặc `none` theo nhu cầu và thử nghiệm thực tế.
- Đảm bảo server hỗ trợ phát và tải media theo cách trình duyệt cần; kiểm tra phản hồi, kiểu nội dung và tải từng phần khi có liên quan.
- Để người dùng chủ động bắt đầu khi nội dung phụ thuộc vào dữ liệu mạng đáng kể.

## 11. Kiểm tra media trong DevTools

### 11.1. Kiểm tra thẻ và trạng thái hiện tại

Mở trang bằng trình duyệt, vào **DevTools → Elements / Inspector** rồi chọn phần tử `<video>` hoặc `<audio>`. Đối chiếu:

1. Có `autoplay`, `muted` và `playsinline` không?
2. Có `controls` không?
3. Các đường dẫn `src` hoặc `<source src>` có đúng không?
4. Video có `poster` và kích thước phù hợp không?
5. Media có phụ đề hoặc mô tả văn bản cần thiết không?

Với đoạn HTML thử nghiệm có một phần tử `<video>`, mở **Console**:

~~~js
const v = document.querySelector("video");

console.table({
  autoplayAttribute: v?.hasAttribute("autoplay"),
  autoplayProperty: v?.autoplay,
  mutedAttribute: v?.hasAttribute("muted"),
  mutedNow: v?.muted,
  defaultMuted: v?.defaultMuted,
  playsinlineAttribute: v?.hasAttribute("playsinline"),
  paused: v?.paused,
  readyState: v?.readyState,
  networkState: v?.networkState,
  currentSource: v?.currentSrc,
  errorCode: v?.error?.code ?? "(không có lỗi media)"
});
~~~

Giải thích:

| Thuộc tính DOM | Ý nghĩa kiểm tra |
| --- | --- |
| `v.autoplay` | Giá trị Boolean phản ánh trạng thái thuộc tính autoplay trên phần tử. |
| `v.muted` | Trình phát **đang** bị tắt tiếng hay không. |
| `v.defaultMuted` | Mặc định tắt tiếng theo thuộc tính HTML. |
| `v.paused` | Trạng thái tạm dừng hiện tại, không phải kết luận toàn bộ quá trình phát. |
| `v.readyState` | Mức độ dữ liệu media đã sẵn sàng. |
| `v.networkState` | Trạng thái hoạt động tải media ở mức API. |
| `v.currentSrc` | Nguồn media đang được chọn, có thể khác với thuộc tính `src` trên thẻ. |
| `v.error` | Đối tượng lỗi media hiện tại nếu có. |

Lệnh trên chỉ **đọc trạng thái**. Một kết quả `paused: true` có thể do chính sách autoplay, người dùng đã tạm dừng, tệp chưa tải hoặc lý do khác. Đừng chẩn đoán lỗi chỉ bằng một giá trị.

### 11.2. Thử `play()` và ghi nhận lý do từ chối

Trong Console của trang thử nghiệm:

~~~js
const v = document.querySelector("video");

v.play().then(
  () => console.log("Phát bắt đầu"),
  (error) => console.log("Phát bị từ chối:", error.name, error.message)
);
~~~

**Cảnh báo phương pháp thử:** Việc người dùng mở DevTools và gõ lệnh có thể đã tạo ra ngữ cảnh tương tác khác so với lần tự phát khi trang mới tải. Kết quả chạy `play()` trong Console **không phải phép chứng minh** autoplay khi mở trang sẽ được phép. Để kiểm tra phát tự động ban đầu, tải lại trang trong điều kiện kiểm thử tương ứng và quan sát phát sinh mà không nhấp nút Play.

### 11.3. Quan sát Network

1. Mở **Network**, bật ghi nhận yêu cầu và tải lại trang.
2. Tìm yêu cầu đến `.mp4`, `.webm`, `.mp3`, phụ đề `.vtt` và poster nếu có.
3. Kiểm tra trạng thái HTTP, kiểu nội dung, dung lượng tải, thời điểm bắt đầu và lỗi mạng.
4. Nếu video không phát, phân biệt **lỗi tải nguồn** với **lỗi quyền autoplay**: một tệp tải thành công vẫn có thể bị chặn phát.
5. Thử chế độ mạng chậm trong môi trường phát triển; quan sát poster, trạng thái tải, controls và nội dung dự phòng.
6. Nếu DevTools có bảng **Media** chuyên dụng, sử dụng để xem trạng thái phát và lỗi pipeline; tên/vị trí có thể thay đổi giữa các trình duyệt.

Với file HTML được mở qua `file://`, phản hồi mạng không có cùng ngữ cảnh HTTP và việc kiểm tra `Content-Type`, hỗ trợ tải từng phần hoặc chính sách máy chủ có thể không phản ánh sản phẩm thật. Để đánh giá phát qua mạng, cần chạy qua HTTP(S) trong môi trường phát triển được cấu hình phù hợp.

### 11.4. Ma trận thử nghiệm

| Tình huống | Quan sát chính | Kết luận cần tránh |
| --- | --- | --- |
| Desktop, mở trang mới, video có tiếng và autoplay | Có tự phát không? Promise bị từ chối không? | “Nếu ở máy tôi phát thì mọi máy đều phát”. |
| Video có `autoplay muted playsinline` | Có bắt đầu không tiếng? Có poster/controls khi không phát? | “Muted chắc chắn sẽ được autoplay”. |
| Trình duyệt di động thật | Video giữ trong trang hay mở fullscreen? | “Giả lập desktop giống hệt thiết bị di động”. |
| Bật chế độ giảm chuyển động | Trang có bỏ qua tự phát và giữ phương án thủ công không? | “Hệ điều hành luôn tự dừng mọi video”. |
| Mạng chậm hoặc nguồn lỗi | Người dùng còn hiểu và điều khiển được nội dung không? | “Có autoplay là tệp chắc chắn tải được”. |
| Video nằm trong iframe | Policy và chương trình nhúng có cho phép không? | “allow=autoplay luôn vượt qua chặn autoplay”. |

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `autoplay="false"` nhưng vẫn tự phát | Thuộc tính Boolean chỉ cần **có mặt** là bật. | Bỏ `autoplay` nếu không muốn đề nghị phát tự động. |
| Video có tiếng không tự phát | Bị chính sách autoplay chặn. | Dùng phát theo thao tác người dùng; không ép phát tiếng. |
| Video `muted autoplay` vẫn không chạy | Hạn chế nền tảng, cài đặt, tab nền, tiết kiệm năng lượng hoặc nguồn lỗi. | Cung cấp controls, poster, nội dung thay thế; kiểm tra lỗi cụ thể. |
| Video iPhone tự vào fullscreen | Thuộc tính/cách hỗ trợ inline và phiên bản môi trường. | Khai báo `playsinline` và thử trên thiết bị mục tiêu. |
| Có `playsinline` nhưng autoplay bị chặn | `playsinline` không cấp quyền phát. | Xem muted, chính sách và sự kiện người dùng. |
| Mã gọi `play()` nhưng giao diện ghi “Đang phát” dù không phát | Không chờ Promise hoặc không xử lý reject. | Dùng `await`/`then` và `catch`; kiểm tra trạng thái thực tế. |
| Video lỗi 404 | URL `src`/`<source>` không tồn tại. | Sửa đường dẫn và triển khai tài nguyên, kiểm tra Network. |
| File tải được nhưng không phát | Codec/container không hỗ trợ hoặc dữ liệu tệp lỗi. | Cung cấp định dạng được hỗ trợ, kiểm tra pipeline media. |
| Video có `muted` vẫn chiếm dung lượng âm thanh | `muted` chỉ tắt **phát tiếng**, không xóa track âm thanh khỏi tệp. | Xuất biến thể không có track âm thanh nếu phù hợp với nội dung và mục đích. |
| Media liên tục gây mất tập trung | Tự phát và lặp không có cách dừng. | Tránh autoplay không cần thiết, cung cấp dừng/tạm dừng, tôn trọng giảm chuyển động. |
| `preload="none"` nhưng vẫn tải khi autoplay | Autoplay có thể đòi hỏi dữ liệu để phát; preload chỉ là gợi ý. | Không đồng thời kỳ vọng vừa tự phát vừa chắc chắn không tải media. |
| Video iframe không tự phát | Permissions Policy hoặc chính sách của player/trình duyệt. | Kiểm tra `allow`, quyền trang cha, tùy chọn dịch vụ nhúng và giới hạn môi trường. |
| Chỉ có dòng fallback trong `<video>`, file lỗi thì trang không nói gì | Fallback HTML chủ yếu cho môi trường không hỗ trợ phần tử. | Thêm mô tả, caption hoặc transcript **bên ngoài** media. |
| Gắn `playsinline` lên audio và mong thay đổi autoplay | `playsinline` liên quan cách phát video trong trang. | Với audio, dùng controls và thao tác phát phù hợp. |

## 13. Bài tập thực hành

### Bài 1: Nhận biết thuộc tính Boolean

Cho đoạn mã:

~~~html
<video
  src="media/intro.mp4"
  autoplay="false"
  muted="false"
  playsinline="false"
  controls>
</video>
~~~

**Yêu cầu:**

1. Ba thuộc tính đầu có đang **được khai báo** không?
2. Vì sao chuỗi `"false"` không tắt chúng?
3. Viết lại để video **không tự phát**, ban đầu **có tiếng** và vẫn phát inline khi người dùng nhấn Play.

### Bài 2: Chọn cách phát phù hợp cho hai loại nội dung

Một website có:

- Video A: đoạn hoạt hình giao diện dài 6 giây, không có lời nói, không chứa thông tin thiết yếu.
- Video B: bài giảng có âm thanh dài 20 phút.

**Yêu cầu:** Đề xuất có dùng `autoplay` hay không cho từng video; chọn `muted`, `playsinline`, `controls` và giải thích khả năng truy cập cùng nhu cầu giảm chuyển động.

### Bài 3: Xử lý lỗi `play()`

Mã sau có vấn đề:

~~~js
const video = document.querySelector("video");
video.play();
document.querySelector("#status").textContent = "Đang phát";
~~~

**Yêu cầu:** Viết lại để thông báo đúng sau khi `play()` thành công hoặc bị từ chối. Gợi ý dùng `async/await` và `try/catch`.

### Bài 4: Phát video trong iframe

Trang có một iframe nhúng video từ dịch vụ ngoài. Nhóm phát triển thêm:

~~~html
<iframe
  title="Bài giảng nhập môn"
  src="https://player.example/embed/001"
  allow="autoplay; fullscreen">
</iframe>
~~~

**Yêu cầu:** Giải thích `allow="autoplay"` có và không có tác dụng gì. Hãy nêu ít nhất **ba yếu tố khác** có thể khiến video không tự phát.

### Bài 5: Kiểm tra khi video không chạy

Tạo một trang với video có controls, poster, nguồn video và một đoạn tóm tắt. Thử:

1. Đặt `autoplay muted playsinline` rồi tải lại trang.
2. Bỏ `muted`, tải lại và quan sát sự khác biệt.
3. Xem `video.paused`, `video.muted`, `video.currentSrc` và `video.error` trong Console.
4. Thay đường dẫn media thành tệp không tồn tại **trong bản thử nghiệm**, quan sát Network.
5. Bảo đảm người dùng vẫn có thể đọc đoạn tóm tắt và biết phải làm gì khi media lỗi.

### Bài 6: Tôn trọng giảm chuyển động

Giả sử video chỉ làm nền trang trí. Hãy viết logic khởi đầu **không autoplay**; chỉ gọi `play()` khi `matchMedia("(prefers-reduced-motion: reduce)")` trả về `false`. Giữ điều khiển thủ công cho người muốn xem video, kể cả khi autoplay bị chặn.

## 14. Tự đối chiếu bài tập

**Bài 1:** Cả `autoplay`, `muted` và `playsinline` đều **có mặt** trong HTML, vì vậy về mặt thuộc tính chúng đều được bật dù giá trị viết `"false"`. Để không tự phát, có tiếng ban đầu và vẫn đề nghị phát inline:

~~~html
<video src="media/intro.mp4" playsinline controls></video>
~~~

**Bài 2:** Video A *có thể* dùng `autoplay muted playsinline loop` nếu chuyển động thực sự cần thiết và được kiểm soát. Cần có cách dừng/tạm dừng, phương án ảnh tĩnh và tôn trọng giảm chuyển động; autoplay vẫn có thể bị chặn. Video B thường **không nên** autoplay: dùng `controls playsinline`, poster, phụ đề và bản chép lời theo nhu cầu. Người dùng nhấn Play khi sẵn sàng.

**Bài 3:** Một phương án:

~~~js
const video = document.querySelector("video");
const status = document.querySelector("#status");

async function startVideo() {
  try {
    await video.play();
    status.textContent = "Video đã bắt đầu phát.";
  } catch (error) {
    status.textContent =
      "Không phát được video. Hãy nhấn Play hoặc kiểm tra nguồn media.";
    console.warn("Play thất bại:", error.name);
  }
}

startVideo();
~~~

Hàm `startVideo()` ở đây được gọi ngay để **kiểm tra yêu cầu phát từ mã**; nếu bạn muốn việc phát bắt đầu theo ý người dùng, hãy gọi hàm trong trình xử lý nhấp nút thay vì khi trang mới tải.

**Bài 4:** `allow="autoplay"` thể hiện quyền được ủy quyền trong phạm vi Permissions Policy của iframe, **không** buộc browser hay player phát. Những yếu tố khác gồm: chính sách chặn autoplay có tiếng, yêu cầu tương tác của người dùng, điều kiện trang cha, cài đặt người dùng, nguồn/codec lỗi, nền tảng di động và tham số của dịch vụ nhúng.

**Bài 5:** Kết quả có thể khác nhau theo trình duyệt, thiết bị và cài đặt. Cần dùng **cả trạng thái DOM lẫn Network**, không coi việc thiếu phát tự động là lỗi cú pháp. Media lỗi phải có mô tả hoặc hướng dẫn bằng chữ phù hợp.

**Bài 6:** Ví dụ:

~~~html
<video id="decoration" muted playsinline controls
       poster="images/still.jpg" width="480" height="270">
  <source src="media/decoration.mp4" type="video/mp4">
</video>
~~~

~~~js
const decoration = document.getElementById("decoration");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

if (!reduceMotion) {
  decoration.play().catch(() => {
    // Autoplay có thể bị chặn; controls vẫn cho phép người dùng tự phát.
  });
}
~~~

Trong trường hợp phát bị từ chối, bạn có thể bổ sung thông báo trạng thái cho người dùng. Không cần bật tiếng hoặc dùng thủ thuật giả lập nhấp chuột.

## 15. Checklist trước khi xuất bản

- [ ] Phân biệt rõ **video cần chủ động xem** và **đoạn trang trí có thể tự phát**.
- [ ] Không dùng `autoplay="false"` hay `muted="false"` để tắt thuộc tính Boolean; muốn tắt phải bỏ thuộc tính.
- [ ] Với video tự phát không tiếng, đã cân nhắc `muted` và `playsinline` nhưng **không coi đó là bảo đảm**.
- [ ] Video có nội dung âm thanh quan trọng không bắt đầu phát tiếng bất ngờ; có controls và cho người dùng quyết định.
- [ ] `playsinline` được dùng đúng cho video và thử trên thiết bị di động cần hỗ trợ.
- [ ] Lời gọi `play()` đã được xử lý thành công/thất bại; giao diện không báo sai khi autoplay bị từ chối.
- [ ] Nếu nhúng video qua iframe, đã xem xét `allow` và Permissions Policy nhưng không cố vượt chính sách của trình duyệt.
- [ ] Có poster, kích thước khung và nội dung thay thế phù hợp khi media tải chậm hoặc lỗi.
- [ ] Nội dung có tiếng có phụ đề/bản chép lời hoặc tài liệu tương đương theo nhu cầu tiếp cận.
- [ ] Chuyển động tự phát có phương án giảm chuyển động và dừng/tạm dừng khi thích hợp.
- [ ] Không dựa vào `preload` để bảo đảm hành vi mạng trái với mục tiêu autoplay.
- [ ] Đã thử DOM, Console, Network, codec, cài đặt giảm chuyển động và thiết bị mục tiêu.
- [ ] Trang vẫn có thể đọc và sử dụng các nội dung quan trọng khi CSS, JavaScript hoặc media không tải.

**Ghi nhớ:** `autoplay` là **yêu cầu phát**, `muted` là **trạng thái không phát tiếng**, còn `playsinline` là **ý định giữ video trong trang**. Quyền quyết định phát thực tế thuộc về trình duyệt, môi trường và người dùng. Hãy thiết kế theo hướng **không phụ thuộc autoplay**, kiểm tra Promise `play()` và luôn có điều khiển cùng nội dung dự phòng dễ tiếp cận.
