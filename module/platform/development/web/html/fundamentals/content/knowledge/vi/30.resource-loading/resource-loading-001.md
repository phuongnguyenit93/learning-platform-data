# Cách trình duyệt phát hiện URL tài nguyên trong markup

Một trang học **WEB_HTML** có tiêu đề, đoạn văn, ảnh minh họa, stylesheet, JavaScript và liên kết tới bài tiếp theo. Khi máy khách nhận HTML, trình duyệt không tải mọi địa chỉ URL xuất hiện trong nguồn theo cùng một cách. Nó phải xác định **phần tử nào đang yêu cầu tài nguyên**, **URL nào là ứng viên**, **tài nguyên đó được dùng vào việc gì** và **khi nào cần bắt đầu tải**.

Ví dụ:

```html
<link rel="stylesheet" href="/css/bai-hoc.css">
<script src="/js/bai-hoc.js" defer></script>
<img src="/images/cay-dom.png" alt="Sơ đồ cây DOM">
<a href="/bai-tiep-theo">Đọc bài tiếp theo</a>
```

Ba dòng đầu thường khiến trình duyệt phát hiện **tài nguyên phụ thuộc** cho trang hiện tại: CSS, script và ảnh. Nhưng `href` của liên kết cuối là **đích điều hướng**; việc parser nhìn thấy liên kết không có nghĩa lập tức tải toàn bộ trang đích. Điều hướng thường bắt đầu khi người dùng kích hoạt liên kết, trừ các cơ chế tải dự đoán riêng nếu được áp dụng.

Điểm mấu chốt của bài là phân biệt:

1. **Phát hiện URL** (*discovery*): parser hoặc bộ xử lý khác nhận biết một tham chiếu có ý nghĩa.
2. **Chọn tài nguyên** (*selection*): quyết định URL ứng viên nào phù hợp, ví dụ giữa nhiều ảnh `srcset`.
3. **Yêu cầu tải** (*fetch/request*): trình duyệt có cần lấy tài nguyên này không, lúc nào và theo chính sách gì?
4. **Sử dụng** (*apply/decode/execute/render*): áp dụng CSS, chạy script, giải mã ảnh hoặc hiển thị nội dung.
5. **Kết quả**: thành công, bị chặn, lấy từ bộ nhớ đệm, thay thế bằng fallback hoặc thất bại.

Bài thuộc chương **Tải tài nguyên** của module **WEB_HTML**, trong phạm vi xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, và hiểu cách trình duyệt **phân tích tài liệu, tạo DOM và tải tài nguyên** để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Tài liệu tự chứa, có ví dụ từng bước, bảng so sánh, tình huống thực tế và bài tập với đáp án.

**Mục tiêu học tập:** Sau bài này, bạn có thể phân loại các URL trong markup, giải thích URL tương đối và `<base>`, chọn `src`/`srcset`/`<picture>` phù hợp, nhận biết tài nguyên được phát hiện sớm hoặc muộn, hiểu `preload`/`lazy`/`fetchpriority`, đọc Network panel và thiết kế nội dung nền không phụ thuộc tài nguyên thứ yếu.

## 1. URL trong HTML không đồng nghĩa có một HTTP request ngay lập tức

Xét một trang:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Học tài nguyên HTML</title>
  <link rel="stylesheet" href="/css/site.css">
</head>
<body>
  <h1>Học HTML</h1>

  <img
    src="/images/html.png"
    alt="Minh họa cấu trúc tài liệu HTML"
    width="640"
    height="360"
  >

  <a href="/khoa-hoc/tiep-theo">Bài tiếp theo</a>

  <script src="/js/site.js" defer></script>
</body>
</html>
```

Khi phân tích trang, trình duyệt có thể phát hiện và bắt đầu tải `/css/site.css`, `/images/html.png`, `/js/site.js`. Ngược lại, `/khoa-hoc/tiep-theo` trong thẻ `<a>` là địa chỉ **điều hướng**; không tự động trở thành một request trang đích chỉ bởi thẻ xuất hiện.

Một địa chỉ khác có thể được parser đọc nhưng chưa cần tải, chẳng hạn một ứng viên ảnh không được chọn trong `srcset` hoặc video chỉ cần metadata. Đường dẫn có thể bị chính sách bảo mật chặn, bị cache đáp ứng hoặc không được yêu cầu do điều kiện hiển thị.

Vì thế, trong bài này, câu “trình duyệt phát hiện URL” **không phải** một cam kết “có request mới trên mạng ngay lúc đó”.

## 2. Những phần tử và thuộc tính chứa URL thường gặp

| Phần tử / thuộc tính | Mục đích | Phát hiện có thường dẫn tới tải cho trang hiện tại? |
| --- | --- | --- |
| `<img src>` | Ảnh nhúng. | Thường có, tùy lựa chọn ảnh, lazy loading, chính sách và cache. |
| `<img srcset>` | Danh sách ứng viên ảnh đáp ứng. | Chọn ứng viên phù hợp; **không tải tất cả** ứng viên. |
| `<picture><source srcset>` | Ứng viên ảnh theo điều kiện `media`/`type`. | Dùng trong quá trình chọn ảnh cho `img` bên trong. |
| `<script src>` | Script bên ngoài. | Thường có, tùy `type`, chính sách, thời điểm và kết quả. |
| `<link rel="stylesheet" href>` | Stylesheet ngoài. | Thường có, với quy tắc tải/ap dụng theo media, disabled và khác biệt triển khai. |
| `<link rel="preload" href>` | Gợi ý tải sớm tài nguyên sắp cần. | Có thể chủ động khởi tạo yêu cầu, nhưng không tự dùng/chạy tài nguyên. |
| `<link rel="modulepreload" href>` | Tải sớm module. | Có thể tải và chuẩn bị module; không tự chạy module như script được gắn. |
| `<link rel="icon" href>` | Biểu tượng trang. | Trình duyệt có thể chọn/tải biểu tượng phù hợp. |
| `<link rel="manifest" href>` | Web app manifest. | Trình duyệt có thể yêu cầu khi cần xử lý manifest. |
| `<iframe src>` | Tài liệu nhúng. | Thường tạo một lần tải tài liệu nhúng, trừ điều kiện trì hoãn/chặn. |
| `<video src>`, `<audio src>` | Nội dung media. | Phụ thuộc chính sách media, `preload`, autoplay, tương tác. |
| `<video poster>` | Ảnh poster video. | Có thể tải ảnh poster dù dữ liệu video chưa tải. |
| `<source src>` trong audio/video | Ứng viên media. | Trình duyệt chọn nguồn phù hợp, không bắt buộc tải tất cả. |
| `<track src>` | Phụ đề/chú giải thời gian cho media. | Tải khi cần theo chế độ track và trình duyệt. |
| `<input type="image" src>` | Ảnh của nút submit. | Thường tải ảnh để hiển thị nút. |
| `<object data>` | Tài nguyên hoặc tài liệu nhúng. | Phụ thuộc loại nội dung và chính sách. |
| `<a href>` | Đích liên kết. | **Không tự tải trang đích** trong quy tắc thông thường. |
| `<form action>` | Đích gửi biểu mẫu. | **Không gửi** chỉ vì form được parse. |
| `<link rel="canonical" href>` | Metadata về URL ưu tiên. | Không phải lệnh tải trang đích làm tài nguyên hiển thị. |

Bảng mô tả các trường hợp quen thuộc; **thuộc tính giống tên chưa chắc có cùng cơ chế**. Cần xem **phần tử, `rel`/`type`, vị trí, trạng thái và chính sách trình duyệt**, không chỉ tìm chữ `src` hoặc `href`.

## 3. Từ HTML response đến DOM và tải tài nguyên

Khi mở một URL trả `text/html`, trình duyệt thường thực hiện các công việc có thể chồng lấn:

```text
Máy chủ trả HTML
        |
        v
Giải mã byte theo mã hóa tài liệu
        |
        v
HTML tokenizer / tree builder
        |                      \
        v                       \  Khám phá sớm có tính suy đoán
DOM được xây dần                 ->  Yêu cầu CSS, script, ảnh...
        |                              |
        +------------------------------+
        |
        v
Xử lý CSS, JS, ảnh, iframe, media theo ngữ cảnh
        |
        v
Tính style / layout / render, tương tác
        |
        v
Vẫn có thể tải thêm tài nguyên sau lần tải ban đầu
```

Không nhất thiết đợi tạo xong toàn bộ DOM mới bắt đầu tải ảnh hoặc stylesheet. Phát hiện sớm cho phép **tải song song**, rút ngắn thời gian trang có nội dung hữu ích.

Cũng không nên coi parser, tải tài nguyên, CSSOM, thực thi script, layout và vẽ màn hình là **một bước tuần tự duy nhất**. Chúng có quy tắc phối hợp riêng, trong đó script đồng bộ hoặc stylesheet liên quan có thể ảnh hưởng đến tiến trình xử lý.

## 4. HTML parser phát hiện tham chiếu như thế nào?

Khi parser gặp các token HTML, trình duyệt hiểu ngữ nghĩa của thẻ và thuộc tính:

```html
<link rel="stylesheet" href="/css/layout.css">
<img src="/images/so-do.png" alt="Sơ đồ nội dung">
<script src="/js/interaction.js" defer></script>
```

Không phải parser chỉ “quét regex lấy mọi chuỗi bắt đầu bằng `http`”. Nó biết `<link rel="stylesheet">` khai báo stylesheet, `<img>` khai báo ảnh, `<script src>` khai báo script. Khi điều kiện phù hợp, bộ tải tài nguyên có thể chuẩn bị và bắt đầu yêu cầu.

Tương phản:

```html
<p>
  Xem ảnh tại /images/so-do.png
  hoặc đọc https://example.org/html.
</p>
```

Hai đường dẫn trong **văn bản thường** không tạo yêu cầu tài nguyên chỉ vì ký tự trông giống URL.

Ngay cả khi `href` hoặc `src` có mặt, **ngữ cảnh vẫn quyết định ý nghĩa**. Thẻ `<a href>` thường tạo liên kết điều hướng, còn `<link rel="stylesheet" href>` khai báo một tài nguyên cần cho việc tạo kiểu.

## 5. Preload scanner: phát hiện sớm trước khi parser chính đi tới

Nhiều trình duyệt triển khai **speculative preload scanner** (*trình quét tải sớm*) để phát hiện tham chiếu tới CSS, script và ảnh **trong HTML đầu vào** khi parser chính đang bị chặn bởi script hoặc công việc khác.

Ví dụ:

```html
<head>
  <script src="/js/thu-vien-lon.js"></script>
</head>
<body>
  <img
    src="/images/anh-quan-trong.jpg"
    alt="Ảnh minh họa bài học"
    width="1000"
    height="650"
  >
</body>
```

Classic script bên trên có thể **chặn HTML parser chính**. Trong một trình duyệt có preload scanner, bộ quét có thể nhìn trước phần HTML nhận được để tìm `/images/anh-quan-trong.jpg` và khởi tạo tải ảnh sớm hơn thời điểm parser chính chạm đến `<img>`.

Nhưng cần giữ bốn giới hạn:

1. Preload scanner là **tối ưu hóa của trình duyệt**, không phải một API JavaScript đảm bảo thứ tự request cố định.
2. Nó có thể đọc **HTML ban đầu đã nhận**, chứ không nhìn thấu nội dung mà JavaScript sau này mới tính toán.
3. Nó không phân tích nội dung của stylesheet ngoài để khám phá ngay CSS `background-image` hoặc `@font-face`.
4. Nó không thể bảo đảm mọi tài nguyên phù hợp sẽ được tải ngay: điều kiện `media`, lựa chọn ảnh, cache, chính sách và ưu tiên vẫn tác động.

**Kết luận thực hành:** Những tài nguyên **thực sự quan trọng cho nội dung đầu tiên** nên được biểu diễn rõ trong HTML sớm, thay vì ẩn trong một chuỗi JavaScript phải chạy sau.

## 6. Thứ tự phát hiện không phải thứ tự hoàn tất

Giả sử parser thấy:

```html
<link rel="stylesheet" href="/css/main.css">
<script src="/js/app.js" defer></script>
<img src="/images/anh-minh-hoa.jpg" alt="Ảnh minh họa">
```

Trình duyệt có thể bắt đầu các yêu cầu gần nhau, nhưng:

- CSS tải nhanh hay chậm phụ thuộc mạng/cache.
- JS có thể có kích thước khác và chờ điều kiện thực thi.
- Ảnh cần tải, giải mã và có thể chọn nguồn theo responsive logic.
- Ưu tiên tải không nhất thiết giống thứ tự thẻ.
- Một tài nguyên có thể được trả về từ cache mà không có lượt tải mạng mới.

Không suy từ “thẻ xuất hiện trước” thành “file luôn hoàn tất trước” hoặc “file chắc chắn được dùng trước”. Việc ứng dụng cần đảm bảo thứ tự **thực thi** hai module phải dùng cơ chế import/lập lịch phù hợp, không dựa vào waterfall tình cờ.

## 7. URL tương đối được giải quyết dựa trên URL gốc

Các đường dẫn trong markup có thể ở nhiều dạng:

```html
<img src="/images/banner.png" alt="Banner bài học">
<img src="images/minh-hoa.png" alt="Minh họa">
<img src="../assets/vi-du.png" alt="Ví dụ">
<img src="https://cdn.example.org/media/anh.png" alt="Ảnh trên CDN">
```

Nếu tài liệu đang ở URL giả định:

```text
https://learn.example.org/khoa/html/bai-03
```

và không có `<base>` thay đổi base URL, ta có những kết quả:

| Giá trị thuộc tính | URL đích suy ra |
| --- | --- |
| `/images/banner.png` | `https://learn.example.org/images/banner.png` |
| `images/minh-hoa.png` | `https://learn.example.org/khoa/html/images/minh-hoa.png` |
| `../assets/vi-du.png` | `https://learn.example.org/khoa/assets/vi-du.png` |
| `https://cdn.example.org/media/anh.png` | Giữ URL tuyệt đối đã chỉ định. |

**Lưu ý:** URL tài liệu kết thúc bằng `bai-03` (không có dấu `/`), nên phần cuối được coi là một đoạn đường dẫn có thể bị thay thế khi giải quyết URL tương đối. Nếu trang là `/khoa/html/bai-03/`, kết quả cho `images/minh-hoa.png` sẽ nằm **bên dưới thư mục `bai-03/`**. Dấu gạch chéo cuối có thể làm khác kết quả!

Kiểm tra bằng JavaScript:

```javascript
const base = "https://learn.example.org/khoa/html/bai-03";

new URL("images/minh-hoa.png", base).href;
// "https://learn.example.org/khoa/html/images/minh-hoa.png"

new URL("/images/banner.png", base).href;
// "https://learn.example.org/images/banner.png"
```

Không ghép URL tương đối bằng nối chuỗi tùy tiện như `base + "/images/a.png"`; hãy dùng quy tắc giải quyết URL chuẩn hoặc API `URL`.

## 8. `<base href>` có thể thay đổi cách giải quyết URL

Trong `<head>`, phần tử `<base>` có thể xác định **document base URL** cho các URL tương đối.

Ví dụ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <base href="https://static.example.org/lesson/">
  <title>Ví dụ base URL</title>
</head>
<body>
  <img src="images/so-do.png" alt="Sơ đồ HTML">
  <a href="chuong-tiep">Chương tiếp</a>
</body>
</html>
```

Với `<base>` này:

- Ảnh có thể được giải quyết thành `https://static.example.org/lesson/images/so-do.png`.
- Link tương đối có thể trở thành `https://static.example.org/lesson/chuong-tiep`.
- `document.baseURI` phản ánh base URL đã được áp dụng theo quy tắc.

Một số lưu ý quan trọng:

1. Phần tử `<base>` cần thuộc `<head>` và thường chỉ nên có **một** giá trị `href` có chủ đích; trong nhiều phần tử `base`, giá trị `href` đầu tiên hợp lệ theo quy tắc có hiệu lực.
2. `<base>` ảnh hưởng **nhiều URL tương đối**, kể cả `href="#muc"`. Khi base ở tài liệu khác, một liên kết fragment có thể dẫn tới **URL khác** thay vì chỉ cuộn trong trang hiện tại.
3. URL tuyệt đối đã có scheme/host thường không bị đổi đích bởi base.
4. Base URL của **CSS ngoài** dùng để giải quyết `url()` trong stylesheet ngoài thường là **URL của stylesheet**, không phải `document.baseURI`.
5. Không dùng `<base>` tùy tiện chỉ để “chữa” một link hỏng: nó có thể làm thay đổi hàng loạt liên kết, ảnh và hành vi form.

Phần lớn trang nhỏ có thể dùng URL tương đối/URL gốc site rõ ràng mà **không cần** `<base>`.

## 9. `href` của `<a>` là điều hướng, không mặc định là phụ thuộc tải

Ví dụ:

```html
<a href="/huong-dan/html">
  Đọc hướng dẫn HTML
</a>
```

Parser nhận biết đây là **liên kết** và trình duyệt có thể chuẩn bị hành vi điều hướng, nhưng không nhất thiết yêu cầu HTML của `/huong-dan/html` ngay khi thẻ xuất hiện.

Một request trang đích thường được phát sinh khi:

- Người dùng nhấp/nhấn Enter kích hoạt liên kết.
- Script thực hiện điều hướng phù hợp.
- Trình duyệt dùng **cơ chế speculative navigation/prefetch riêng** nếu có điều kiện/hint áp dụng.

Điều này khác:

```html
<link rel="stylesheet" href="/css/site.css">
```

Stylesheet là tài nguyên phục vụ **trang hiện tại**; trình duyệt có thể cần tải nó ngay để áp dụng CSS.

Đừng nhầm `href` của `<a>` với `href` của mọi `<link>`. **Ngữ nghĩa phần tử và `rel` quyết định**.

## 10. `action` của `<form>` và `href` của liên kết không tự gửi dữ liệu

Một biểu mẫu HTML:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email đăng ký</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
```

Khi parser nhìn thấy `action="/dang-ky"`, nó không tự gửi email hay request POST. `action` là **đích sử dụng khi biểu mẫu được submit** theo điều kiện tương ứng.

Không nên phân loại mọi URL trong HTML thành “tài nguyên cần tải ngay”. Các thuộc tính URL có thể đại diện:

- **Phụ thuộc tải**: `img.src`, `script.src`, `link[rel=stylesheet].href`.
- **Đích điều hướng**: `a.href`.
- **Đích gửi form**: `form.action`.
- **Metadata/quan hệ**: `link[rel=canonical].href`.
- **Chỉ dẫn ưu tiên/tương lai**: `link[rel=preload]`, `link[rel=prefetch]`.

Đồng thời, **không dùng sự kiện `load` của trang để xác nhận đã gửi form thành công**. Kết quả xử lý biểu mẫu do máy chủ và quy trình submit quyết định.

## 11. `<img src>`: tham chiếu ảnh có ngữ nghĩa

Ảnh nhúng đơn giản:

```html
<figure>
  <img
    src="/images/cau-truc-dom.png"
    alt="Sơ đồ cây gồm Document, html, head và body"
    width="800"
    height="450"
  >
  <figcaption>Ví dụ một phần cây DOM.</figcaption>
</figure>
```

Trình duyệt đọc `src` để biết **URL ảnh ứng viên**, rồi quyết định yêu cầu/giải mã/hiển thị theo chính sách.

Những thuộc tính khác có vai trò riêng:

- `alt`: văn bản thay thế phù hợp, **không phải URL** và không có nhiệm vụ tải file.
- `width`/`height`: hỗ trợ kích thước/tỉ lệ bố cục, không yêu cầu tải hai tài nguyên riêng.
- `loading`: điều khiển gợi ý thời điểm tải ảnh (`eager` hoặc `lazy`).
- `decoding`: gợi ý cách giải mã để hiển thị, **không phải cách đặt URL**.
- `fetchpriority`: gợi ý độ ưu tiên fetch, không phải đảm bảo tài nguyên hoàn tất đầu tiên.

Một ảnh có thể báo lỗi khi URL trả 404, bị chính sách chặn hoặc dữ liệu không giải mã được. Vì vậy **luôn thiết kế `alt` theo mục đích ảnh** và cung cấp nội dung chữ cho thông tin thiết yếu.

## 12. `srcset` và `sizes`: một ảnh, nhiều ứng viên

Một ảnh có nhiều phiên bản theo chiều rộng:

```html
<img
  src="/images/lesson-800.jpg"
  srcset="
    /images/lesson-400.jpg 400w,
    /images/lesson-800.jpg 800w,
    /images/lesson-1200.jpg 1200w
  "
  sizes="(max-width: 600px) 100vw, 50vw"
  alt="Sơ đồ tài liệu HTML có head và body"
  width="800"
  height="450"
>
```

Phân tích:

1. `srcset` liệt kê **ứng viên** cùng chỉ dẫn chiều rộng ảnh thực tế (`400w`, `800w`, `1200w`).
2. `sizes` cho biết **dự kiến chiều rộng hiển thị** theo điều kiện media: màn hình hẹp dùng gần `100vw`, rộng hơn dùng `50vw`.
3. Trình duyệt kết hợp kích thước dự kiến, device pixel ratio, điều kiện mạng và thuật toán chọn ảnh để chọn ứng viên phù hợp.
4. Trình duyệt **không phải tải tất cả ba URL** chỉ vì chúng đều xuất hiện trong `srcset`.
5. `src` cung cấp nguồn cơ bản/dự phòng theo quy tắc chọn nguồn; không kết luận `src` luôn luôn là file được tải nếu `srcset` có ứng viên hợp lệ.

**Không dùng `400w` để nói ảnh hiển thị rộng 400 CSS pixel.** Descriptor `w` nói về độ rộng nội tại của tài nguyên ảnh; chiều rộng layout còn do `sizes` và CSS.

Khi dùng width descriptor `w`, cần một `sizes` phù hợp để việc chọn ứng viên phản ánh layout dự định. Với density descriptor (`1x`, `2x`), cơ chế chọn lại khác; không nên trộn hai loại descriptor tùy tiện trong cùng một danh sách.

## 13. `srcset` với mật độ pixel `1x` và `2x`

Khi ảnh luôn chiếm một kích thước CSS dự kiến, có thể cung cấp hai bản theo mật độ:

```html
<img
  src="/images/icon-1x.png"
  srcset="
    /images/icon-1x.png 1x,
    /images/icon-2x.png 2x
  "
  alt="Biểu tượng bài học"
  width="80"
  height="80"
>
```

Trình duyệt chọn giữa các ứng viên theo mật độ thiết bị và các yếu tố khác. Đây không phải lời hứa rằng:

- Thiết bị 2x **luôn** tải file 2x trong mọi điều kiện.
- Hai file bắt buộc được tải cùng lúc.
- `srcset` làm hai ảnh cùng xuất hiện trên trang.

Nếu chỉ cần một ảnh đúng nghĩa, `<img>` vẫn là **một phần tử ảnh** với một nguồn hiện tại được chọn. Kiểm tra nguồn đã chọn bằng thuộc tính DOM `currentSrc` thay vì chỉ đọc `getAttribute("src")`.

## 14. `<picture>` và `<source>`: chọn nguồn theo `media` hoặc `type`

Đối với **art direction** — dùng hình cắt khác nhau theo màn hình — phần tử `<picture>` giúp cung cấp nhóm nguồn:

```html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="/images/so-do-mobile.jpg"
  >
  <source
    type="image/webp"
    srcset="/images/so-do-desktop.webp"
  >
  <img
    src="/images/so-do-desktop.jpg"
    alt="Sơ đồ quan hệ giữa phần tử HTML và DOM"
    width="900"
    height="500"
  >
</picture>
```

Cách hiểu:

- `<picture>` là container chọn nguồn ảnh, **không phải chính một ảnh khác phải tải**.
- `<source srcset>` mô tả ứng viên ảnh theo `media`/`type`.
- `<img>` là phần tử ảnh **bắt buộc cho kết quả hiển thị** trong mô hình `picture`; `alt` phải nằm trên `img`.
- Trình duyệt xét điều kiện và khả năng hỗ trợ định dạng để chọn nguồn phù hợp; **không yêu cầu tất cả URL trong mọi `source`**.
- Khi `media`/kích thước viewport thay đổi, trình duyệt có thể đánh giá lại nguồn ảnh theo quy tắc lựa chọn.

Một lỗi là viết chỉ có:

```html
<!-- Không có img nên chưa là mô hình picture ảnh đúng -->
<picture>
  <source srcset="/images/so-do.webp" type="image/webp">
</picture>
```

`source` tự nó không thay cho `img`. Trong bài học liên quan khả năng tiếp cận, ảnh mang thông tin phải có **tên/mô tả thay thế thích hợp**, không chỉ đặt URL.

## 15. `<script src>`: phát hiện URL không đồng nghĩa thực thi ngay

Ví dụ:

```html
<script src="/js/app.js" defer></script>
```

Parser có thể phát hiện `/js/app.js` sớm. Tuy nhiên **thời điểm thực thi** phụ thuộc loại script và thuộc tính:

| Kiểu | Tải/phát hiện | Thực thi liên quan parser |
| --- | --- | --- |
| Classic script bên ngoài, không `async`/`defer` | Được phát hiện khi parser đi tới hoặc quét trước. | Thường chặn parser khi thực thi theo quy tắc parser-inserted classic script. |
| Classic external `defer` | Có thể tải song song. | Thực thi sau khi parse xong, trước `DOMContentLoaded`. |
| Classic external `async` | Tải song song. | Thực thi khi sẵn sàng, không giữ thứ tự với các script async khác. |
| Module script không `async` | Tải module và phụ thuộc. | Hành vi trì hoãn thông thường, theo quy tắc module. |
| Module script `async` | Tải module graph theo cơ chế async. | Khi sẵn sàng, không cùng lời hứa thứ tự như module thường. |

Hai URL script có thể được phát hiện gần như cùng lúc nhưng chạy theo thứ tự khác, tùy kiểu script. Để giải quyết **phụ thuộc mã**, dùng `import` hoặc quy tắc lập lịch rõ ràng thay vì suy từ thứ tự request mạng.

Một script có `src` nhưng bị CSP chặn hay không trả dữ liệu hợp lệ có thể không thực thi; chỉ thấy URL trong markup không bảo đảm tính năng script hoạt động.

## 16. `<link rel="stylesheet">` và điều kiện tải CSS

Stylesheet ngoài:

```html
<link
  rel="stylesheet"
  href="/css/lesson.css"
>
```

Trình duyệt nhận `rel="stylesheet"` và có thể tải tài nguyên CSS để phân tích, áp dụng quy tắc.

Ví dụ với `media`:

```html
<link
  rel="stylesheet"
  href="/css/print.css"
  media="print"
>
```

`media="print"` ảnh hưởng **điều kiện áp dụng** stylesheet. Nó **không bảo đảm** trình duyệt sẽ hoàn toàn không yêu cầu file khi trang đang ở chế độ màn hình. Một số trình duyệt có thể tải CSS không khớp media với ưu tiên thấp hơn.

Phân biệt:

- **Phát hiện URL:** đọc `href` của link stylesheet.
- **Có yêu cầu tải hay không:** chịu ảnh hưởng của kiểu tài nguyên, điều kiện, chính sách và cache.
- **Áp dụng CSS:** phụ thuộc `media`, disabled, kết quả tải và CSS parser.
- **Ảnh/fonts tham chiếu bên trong CSS:** được phát hiện ở bước xử lý CSS, **không chỉ từ HTML parser**.

Không viết `<link href="/css/lesson.css">` rồi mặc định đó là stylesheet; **`rel` cần đúng** để trình duyệt biết quan hệ mong muốn.

## 17. CSS `url()` là một nguồn phát hiện tài nguyên khác

Một stylesheet có thể tham chiếu ảnh nền:

```css
.lesson-hero {
  background-image: url("../images/banner.webp");
}
```

Ở đây, HTML parser của trang **không nhìn thấy URL ảnh nền trong markup ban đầu** nếu quy tắc nằm trong file CSS ngoài. Trình duyệt phải:

1. Phát hiện và tải stylesheet.
2. Phân tích CSS.
3. Tính toán style nào được áp dụng.
4. Quyết định khi nào ảnh nền cần tải.

Dạng chuỗi:

```text
HTML có <link rel="stylesheet" href="/css/site.css">
               |
               v
Tải /css/site.css
               |
               v
CSS parser thấy url("../images/banner.webp")
               |
               v
Quyết định yêu cầu ảnh nền khi phù hợp
```

**Quan trọng về base URL:** URL tương đối trong stylesheet **ngoài** thường được giải quyết theo URL file CSS, không phải URL trang HTML.

Ví dụ:

```text
Stylesheet: https://learn.example.org/css/lesson/site.css
CSS URL:    ../images/banner.webp
Kết quả:    https://learn.example.org/css/images/banner.webp
```

Với CSS **inline trong tài liệu** (`<style>` hoặc thuộc tính `style`), URL tương đối dùng cơ sở theo tài liệu tương ứng.

Không nghĩ rằng preload scanner HTML mặc định có thể đoán mọi URL `background-image` nằm trong các file CSS chưa được tải.

## 18. `@import` trong CSS và khám phá muộn

CSS có thể tải thêm stylesheet:

```css
@import url("./components/cards.css");

body {
  font-family: system-ui, sans-serif;
}
```

Trong ví dụ:

1. HTML phát hiện stylesheet chính qua `<link>`.
2. Trình duyệt tải, phân tích stylesheet chính.
3. CSS parser gặp `@import` phù hợp, từ đó mới phát hiện stylesheet nhập thêm.
4. Tài nguyên bên trong `cards.css` có thể còn được phát hiện **sau nữa**.

Chuỗi phụ thuộc:

```text
HTML -> main.css -> cards.css -> ảnh/font tham chiếu bên trong
```

Những chuỗi tài nguyên phụ thuộc kiểu này có thể làm tăng thời gian khám phá tài nguyên quan trọng. Khi phù hợp, ưu tiên khai báo stylesheet quan trọng rõ ràng trong HTML hoặc tổ chức build CSS để tránh chuỗi tải quá sâu.

Không phải mọi `@import` đều luôn được tải/ap dụng cùng cách trong mọi điều kiện `media` hay hỗ trợ trình duyệt; ví dụ nhằm minh họa **lớp phát hiện ở CSS**, không phải cam kết về mọi request.

## 19. `@font-face`: phát hiện URL phông khi xử lý CSS

Font web thường được khai báo trong CSS:

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-sans.woff2") format("woff2");
  font-weight: 400;
  font-style: normal;
}

body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
```

HTML parser có thể thấy file CSS ngoài, nhưng **không tự suy ra URL font** chỉ từ `<link>`. Font URLs được biết khi trình duyệt **phân tích CSS**.

Quan trọng hơn, sự tồn tại của một `@font-face` không đảm bảo mọi file font được khai báo đều phải tải ngay; việc dùng font, biến thể chữ, unicode-range và các điều kiện tải có thể quyết định request.

Đối với nội dung học HTML:

- Dùng font dự phòng để chữ vẫn đọc được khi font web chậm hoặc lỗi.
- Nếu cần tải sớm font thực sự quan trọng, xem `preload` và yêu cầu CORS tương ứng.
- Không preload hàng loạt tất cả font và biến thể chỉ vì chúng được khai báo.
- Kiểm tra ký tự tiếng Việt và các hệ chữ khác có glyph phù hợp khi font thay thế.

`@font-face` là cú pháp **CSS**, không phải một thuộc tính URL trực tiếp của HTML markup.

## 20. URL nằm trong JavaScript không được HTML preload scanner biết trước

Ví dụ:

```html
<div id="hinh-vi-du"></div>

<script src="/js/render-image.js" defer></script>
```

Trong file JS:

```javascript
const image = document.createElement("img");
image.src = "/images/anh-ve-sau.png";
image.alt = "Minh họa được tạo từ JavaScript";

document.querySelector("#hinh-vi-du").append(image);
```

HTML scanner có thể thấy `/js/render-image.js`, nhưng **không thấy URL `/images/anh-ve-sau.png` trong HTML ban đầu**. URL ảnh chỉ được phát hiện khi mã JS được tải, thực thi và tạo/phân bổ thuộc tính liên quan.

Nếu file JS không tải:

- `#hinh-vi-du` vẫn rỗng.
- Ảnh không xuất hiện.
- Người học có thể mất minh họa quan trọng nếu nội dung chỉ nằm trong JS.

Với hình ảnh quan trọng cho việc đọc bài đầu tiên, đặt `<img>` trong HTML nguồn thường giúp trình duyệt khám phá sớm hơn và làm nội dung bền vững hơn.

Tương tự, `fetch("/api/lessons")` và `import("/js/feature.js")` là **lời gọi động**: URL chỉ được đưa vào yêu cầu khi mã liên quan chạy. Không coi chúng là URL mà HTML parser phải phát hiện trong tài liệu gốc.

## 21. `loading="lazy"` làm thay đổi thời điểm tải

Ảnh ở xa vùng nhìn thấy có thể tải trì hoãn:

```html
<img
  src="/images/phu-luc.png"
  alt="Sơ đồ bổ sung trong phụ lục"
  loading="lazy"
  width="800"
  height="500"
>
```

Đối với ảnh lazy:

- Trình duyệt có thể đã **biết URL** từ markup ban đầu.
- Nhưng có thể **chưa bắt đầu yêu cầu tải** cho tới khi gần vùng nhìn thấy theo chính sách.
- Vì vậy “đã phát hiện `src`” khác “đã download xong”.
- `window.load` của tài liệu **không phải** lời đảm bảo mọi ảnh lazy đã tải.

Với một ảnh quan trọng ở đầu trang, tránh dùng `loading="lazy"` chỉ vì bạn muốn “mọi ảnh đều lazy”: có thể làm ảnh xuất hiện muộn hơn và ảnh hưởng trải nghiệm ban đầu.

Cân nhắc:

```html
<!-- Hình quan trọng ở đầu bài, tải thông thường -->
<img
  src="/images/so-do-chinh.webp"
  alt="Sơ đồ tổng quan cách trình duyệt tải tài nguyên"
  width="1000"
  height="580"
>

<!-- Ảnh phụ ở cuối bài -->
<img
  src="/images/vi-du-cuoi-bai.webp"
  alt="Ví dụ một waterfall mạng"
  loading="lazy"
  width="800"
  height="450"
>
```

Với iframe cũng có thuộc tính `loading="lazy"` ở những môi trường hỗ trợ. Đừng dùng tải trì hoãn như lý do bỏ `alt`, `title`, kích thước hay nội dung dự phòng.

## 22. `fetchpriority` là gợi ý ưu tiên, không phải lệnh tuyệt đối

Một ảnh quan trọng có thể được đánh dấu:

```html
<img
  src="/images/banner-chinh.webp"
  alt="Sơ đồ tổng quan các bước phân tích HTML"
  width="1200"
  height="650"
  fetchpriority="high"
>
```

`fetchpriority` hỗ trợ các giá trị `high`, `low` và `auto` trong những ngữ cảnh phù hợp như `img`, `script`, `link`.

Hiểu đúng:

- Nó **gợi ý** mức quan trọng khi tải, không thay đổi ý nghĩa URL.
- Trình duyệt vẫn có thuật toán ưu tiên và có thể cân đối các yêu cầu.
- Đặt `high` cho quá nhiều tài nguyên làm mất ý nghĩa ưu tiên.
- Gợi ý ưu tiên **không làm tài nguyên bị lỗi trở thành thành công**.
- `fetchpriority="high"` không thay thế việc đặt tài nguyên quan trọng ở nơi trình duyệt có thể **phát hiện sớm**.

Khi dùng `loading="lazy"` và `fetchpriority` cùng một ảnh, phải hiểu hai thuộc tính phục vụ mục tiêu khác: một bên ảnh hưởng **thời điểm đủ điều kiện tải**, bên kia là **độ ưu tiên** khi fetch. Không nên mặc định ưu tiên cao sẽ “ép” ảnh lazy tải ngay ở mọi trình duyệt.

## 23. `<link rel="preload">`: khai báo tài nguyên cần sớm

Một số URL chỉ xuất hiện **muộn**, ví dụ ảnh nền LCP trong CSS. Khi biết chắc tài nguyên quan trọng cần cho trang hiện tại, tác giả có thể gợi ý tải trước:

```html
<head>
  <link
    rel="preload"
    href="/images/hero.webp"
    as="image"
    fetchpriority="high"
  >
  <link rel="stylesheet" href="/css/site.css">
</head>
```

Ví dụ giả định `/css/site.css` dùng ảnh đó làm hero background:

```css
.hero {
  background-image: url("/images/hero.webp");
}
```

`preload` cho phép trình duyệt **biết URL ảnh sớm từ HTML**, trước khi CSS được tải và phân tích. Tuy nhiên:

1. `preload` chỉ thúc đẩy tải sớm, **không tự chèn ảnh vào DOM** hoặc áp dụng CSS.
2. `as="image"` mô tả đúng loại tài nguyên để trình duyệt xử lý request phù hợp.
3. Nếu URL không được dùng, preload có thể lãng phí băng thông.
4. Nếu thông số request không khớp với request dùng thật (đặc biệt `as`, `crossorigin`, URL hoặc nguồn ảnh đáp ứng), có thể gây tải lặp.
5. Đừng preload mọi tài nguyên “cho chắc”; những file kém quan trọng có thể tranh tài nguyên với nội dung đầu trang.

Khi `<img>` quan trọng đã xuất hiện rõ và đủ sớm trong HTML nguồn, thường **không cần** thêm preload trùng nếu trình duyệt đã khám phá ảnh sớm.

## 24. Preload ảnh responsive phải khớp lựa chọn nguồn

Nếu ảnh dùng `srcset` và `sizes`, một preload cứng tới file desktop có thể tải nhầm tài nguyên trên mobile.

Markup ảnh:

```html
<img
  src="/images/hero-800.jpg"
  srcset="
    /images/hero-400.jpg 400w,
    /images/hero-800.jpg 800w,
    /images/hero-1200.jpg 1200w
  "
  sizes="100vw"
  alt="Ảnh minh họa bài học HTML"
  width="1200"
  height="700"
>
```

Nếu **thực sự cần preload một ảnh responsive được phát hiện muộn**, có thể dùng những thuộc tính dành cho preload ảnh responsive:

```html
<link
  rel="preload"
  as="image"
  imagesrcset="
    /images/hero-400.jpg 400w,
    /images/hero-800.jpg 800w,
    /images/hero-1200.jpg 1200w
  "
  imagesizes="100vw"
>
```

Ví dụ này chủ động **không gắn `href`**, nhằm tránh một tài nguyên mặc định không khớp ứng viên trên một số trình duyệt cũ; hành vi hỗ trợ tính năng responsive preload có thể khác nhau theo phiên bản.

**Không thêm preload này vào mọi ảnh `srcset` một cách máy móc.** Nó hữu ích nhất khi tài nguyên quan trọng **khó phát hiện sớm**, ví dụ ảnh được đưa vào CSS hoặc markup chậm. Phải kiểm tra Network để chắc rằng trình duyệt chọn đúng file và không tải lặp.

Nếu ảnh thuộc `<picture>` với art direction, thiết kế preload phức tạp hơn vì cần đồng bộ cả điều kiện nguồn; hãy tránh gợi ý sai tệp chỉ để “tối ưu”.

## 25. `modulepreload`: tải sớm module nhưng không tự chạy ứng dụng

Đối với ES modules, có thể khai báo:

```html
<link rel="modulepreload" href="/js/app-core.js">

<script type="module" src="/js/app-core.js"></script>
```

`modulepreload` có thể tải, phân tích và chuẩn bị module cho việc sử dụng sau; nó không tương đương một thẻ `<script>` tự khởi chạy mã ứng dụng.

Phân biệt:

| Cơ chế | Mục đích |
| --- | --- |
| `<script type="module" src="...">` | Tải module và thực thi module trong ngữ cảnh script theo quy tắc. |
| `<link rel="modulepreload" href="...">` | Bắt đầu tải và chuẩn bị module sớm trong module map. |
| `<link rel="preload" as="script" href="...">` | Gợi ý tải script như tài nguyên; không nhất thiết có cùng xử lý chuyên biệt của modulepreload. |
| `import "./helper.js"` trong module | Khám phá phụ thuộc khi xử lý module graph. |
| `import("/js/feature.js")` động | Bắt đầu tải module khi lời gọi động chạy. |

Một số trình duyệt có thể chủ động tải các phụ thuộc của modulepreload, nhưng **không nên dựa vào việc mọi dependency luôn được preload tự động ở mọi môi trường**.

Cũng không nên preload nguyên cả đồ thị module lớn nếu chỉ cần một nhánh không thiết yếu; mọi byte tải sớm đều có chi phí.

## 26. `preconnect`, `dns-prefetch` và `prefetch` không giống `preload`

Các `rel` liên quan hiệu năng thường bị nhầm lẫn:

```html
<link rel="preconnect" href="https://cdn.example.org">
<link rel="dns-prefetch" href="//cdn.example.org">
<link rel="prefetch" href="/bai-tiep-theo">
```

| Hint | Nó chủ yếu gợi ý điều gì? |
| --- | --- |
| `dns-prefetch` | Phân giải DNS sớm cho host. |
| `preconnect` | Chuẩn bị kết nối mạng sớm với origin, nếu phù hợp. |
| `preload` | Tải sớm **tài nguyên cần cho trang hiện tại** với `as` phù hợp. |
| `modulepreload` | Tải/chuẩn bị module cho việc dùng sau trong trang. |
| `prefetch` | Gợi ý lấy **tài nguyên có thể cần trong tương lai**, chẳng hạn điều hướng sau này, nếu điều kiện cho phép. |

Không nên nói `preconnect` “đã tải file CSS” — nó chuẩn bị kết nối, không lấy nội dung file cụ thể. `dns-prefetch` còn không phải một request tải file. `prefetch` là gợi ý có thể bị bỏ qua và có độ hỗ trợ/chính sách khác nhau; không dùng nó như đảm bảo trang đích luôn có sẵn offline.

**Quy tắc tối ưu:** Đưa hint có chủ đích cho tài nguyên/origin thực sự cần. Tập trung vào nội dung đầu tiên trước khi tải trước những trang hoặc tiện ích chưa chắc người dùng sẽ mở.

## 27. Video, audio và `<source>`: chọn URL theo điều kiện

Một video có poster và nhiều nguồn:

```html
<video
  controls
  width="720"
  height="405"
  preload="metadata"
  poster="/images/video-poster.jpg"
>
  <source src="/media/bai-hoc.webm" type="video/webm">
  <source src="/media/bai-hoc.mp4" type="video/mp4">

  <p>
    Trình duyệt không phát được video này.
    <a href="/tai-lieu/bai-hoc.html">Đọc bản chữ của bài học</a>.
  </p>
</video>
```

Có ít nhất **ba loại tham chiếu**:

1. `poster`: URL **ảnh poster** cho vùng video.
2. `source[src]`: các **ứng viên video** để trình duyệt chọn theo hỗ trợ định dạng và điều kiện.
3. `href` của link fallback: **đích điều hướng** tới bản chữ, không phải video request.

`preload="metadata"` là một **hint** yêu cầu ưu tiên metadata hơn việc tải toàn bộ media, không phải hợp đồng chắc chắn rằng trình duyệt chỉ tải một lượng byte cố định. Autoplay, chính sách tiết kiệm dữ liệu và trình duyệt có thể ảnh hưởng.

Với `<audio>`, cơ chế `<source src>` tương tự cho các nguồn âm thanh.

Không nên hiểu “có hai `source`” là **trình duyệt bắt buộc tải hai video đầy đủ**. Nó thường chọn nguồn có thể phát và có thể thử nguồn khác khi cần.

## 28. `<track src>` và phụ đề là tài nguyên riêng

Với video:

```html
<video controls width="720" height="405">
  <source src="/media/html-intro.mp4" type="video/mp4">

  <track
    kind="captions"
    src="/captions/html-intro.vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default
  >

  <p>
    <a href="/transcript/html-intro">Đọc bản chép lời</a>.
  </p>
</video>
```

`/captions/html-intro.vi.vtt` là **tài nguyên text track** phục vụ phụ đề, không phải một file video thứ hai.

- `kind="captions"` nói loại track.
- `srclang="vi"` mô tả ngôn ngữ.
- `label` cung cấp tên track cho người dùng.
- `default` gợi ý track mặc định.
- Thời điểm tải track phụ thuộc việc sử dụng/điều kiện trình duyệt.

Nếu track không tải được hoặc thiếu, nội dung video có thể vẫn phát nhưng người dùng cần phụ đề sẽ bị ảnh hưởng. Với học liệu cần tiếp cận, hãy bảo đảm file track đúng định dạng và có **bản chép lời** khi thích hợp.

Không dùng `load` của trang để mặc định mọi phụ đề đã có thể sử dụng; cần kiểm tra chức năng media cụ thể.

## 29. `<iframe src>` có thể tạo lần tải tài liệu nhúng

Ví dụ:

```html
<iframe
  src="/demo/form-html"
  title="Bản xem trước biểu mẫu HTML"
  width="720"
  height="420"
  loading="lazy"
></iframe>
```

Trình duyệt xử lý `src` của iframe như **tài liệu nhúng**, không phải ảnh hay stylesheet.

- Iframe có lifecycle và DOM của tài liệu con, không phải chỉ chèn các node vào DOM cha.
- `loading="lazy"` có thể hoãn tải tùy môi trường.
- `title` cần mô tả mục đích frame cho công nghệ hỗ trợ.
- Chính sách same-origin và sandbox có thể hạn chế hành vi/truy cập.
- `load` của iframe chỉ đánh dấu mốc tải tương ứng, không tự chứng minh nghiệp vụ trong frame thành công.

Nếu demo có thể thay bằng HTML/ảnh minh họa trực tiếp, hãy cân nhắc chi phí của việc nhúng một tài liệu riêng, đặc biệt trên mạng chậm. Đừng để toàn bộ bài học chỉ tồn tại **bên trong iframe phụ thuộc bên thứ ba** mà không có bản nội dung nền đọc được.

## 30. Những URL khác: icon, manifest, object và input image

Một số URL vẫn được trình duyệt phát hiện theo ngữ nghĩa riêng:

```html
<head>
  <link rel="icon" href="/icons/favicon.svg" type="image/svg+xml">
  <link rel="manifest" href="/site.webmanifest">
</head>

<body>
  <form action="/tim-kiem" method="get">
    <label for="q">Từ khóa</label>
    <input id="q" name="q" type="search">
    <input
      type="image"
      src="/icons/search.png"
      alt="Tìm kiếm"
      width="32"
      height="32"
    >
  </form>
</body>
```

Phân biệt:

- `rel="icon"`: trình duyệt có thể tải/ chọn icon theo môi trường.
- `rel="manifest"`: URL bản mô tả web app, có thể được yêu cầu khi xử lý manifest.
- `input[type=image][src]`: URL ảnh dùng làm **nút submit bằng ảnh**; `alt` cần diễn đạt hành động.
- `form[action]`: đích gửi form **chỉ khi submit**, không do parser tự gửi.

Với `<object data="/demo/file.pdf">`, thuộc tính `data` có thể yêu cầu một tài nguyên nhúng; hành vi phụ thuộc loại, hỗ trợ và chính sách. Nếu cần cung cấp tài liệu PDF, có thể đưa thêm **liên kết tải/đọc thật** thay vì phụ thuộc hoàn toàn vào object.

Một `<link rel="canonical" href="/bai-hoc-chinh">` thông báo metadata URL cho mục đích tương ứng, **không phải lệnh tải trang đích để hiển thị trong trang hiện tại**.

## 31. HTML entity và ký tự đặc biệt trong giá trị URL

URL nằm trong **thuộc tính HTML** phải tuân thủ quy tắc cú pháp HTML. Đặc biệt, ký tự `&` phân cách tham chiếu ký tự nên cần được encode thành `&amp;` khi là dấu nối tham số literal trong markup.

Ví dụ:

```html
<a href="/tim-kiem?chu-de=html&amp;trang=2">
  Xem trang 2
</a>
```

Giá trị URL mà DOM cung cấp tương ứng:

```text
/tim-kiem?chu-de=html&trang=2
```

Với nội dung trong JavaScript:

```javascript
const params = new URLSearchParams({
  "chu-de": "html",
  "trang": "2"
});

const url = "/tim-kiem?" + params.toString();

console.log(url);
// "/tim-kiem?chu-de=html&trang=2"
```

Khi gán `element.href = url` qua DOM API, bạn **không viết lại dấu `&amp;`** như trong nguồn HTML vì API nhận **chuỗi URL**, không phải markup HTML nguồn.

Không nối dữ liệu người dùng chưa được mã hóa vào URL bằng chuỗi thủ công. Dùng `URL`/`URLSearchParams` để xử lý tham số; vẫn cần xác thực giá trị ở server.

Trong HTML nguồn, nên dùng dấu ngoặc kép cho các thuộc tính chứa URL, nhất là khi có ký tự đặc biệt hoặc khoảng trắng cần được mã hóa thích hợp.

## 32. DOM cho biết URL trong markup và URL thực đã chọn

Bạn có thể kiểm tra các giá trị:

```html
<img
  id="anh-bai"
  src="/images/lesson-800.jpg"
  srcset="
    /images/lesson-400.jpg 400w,
    /images/lesson-800.jpg 800w,
    /images/lesson-1200.jpg 1200w
  "
  sizes="100vw"
  alt="Ảnh nội dung bài học"
  width="800"
  height="450"
>
```

JavaScript:

```javascript
const image = document.querySelector("#anh-bai");

console.log(image.getAttribute("src"));
// "/images/lesson-800.jpg" (giá trị viết trong markup)

console.log(image.src);
// URL tuyệt đối được giải quyết từ thuộc tính src

console.log(image.currentSrc);
// URL của nguồn ảnh thực hiện đang được chọn

console.log(document.baseURI);
// Base URL hiện tại dùng giải quyết URL tương đối
```

Khác biệt quan trọng:

| Giá trị | Ý nghĩa |
| --- | --- |
| `getAttribute("src")` | Giá trị thuộc tính trong DOM, có thể vẫn tương đối. |
| `image.src` | Thuộc tính IDL thường được giải quyết thành URL tuyệt đối theo base. |
| `image.currentSrc` | URL **nguồn ảnh hiện tại** do thuật toán chọn ảnh quyết định. |
| `document.baseURI` | Base URL của tài liệu. |
| `new URL(relative, document.baseURI)` | Kiểm tra cách giải quyết một URL tương đối. |

Nếu đọc quá sớm, `currentSrc` có thể chưa có giá trị hữu ích. Với bài kiểm tra, thực hiện sau khi trình duyệt có cơ hội lựa chọn nguồn hoặc khi ảnh đã bắt đầu tải.

Đối với nguồn ảnh responsive, **không dùng `img.src` làm bằng chứng chắc chắn trình duyệt đã tải file đó**. Kiểm tra `currentSrc` và DevTools Network.

## 33. Network panel: xác nhận request thật thay vì suy từ markup

Trong Developer Tools, mở **Network** và reload trang. Những thông tin có ích:

- **Name/URL**: yêu cầu tới tài nguyên nào.
- **Type**: stylesheet, script, image, font, document, media…
- **Initiator**: tài nguyên/lệnh nào khởi phát yêu cầu.
- **Priority**: mức ưu tiên mà trình duyệt cho biết.
- **Timing/Waterfall**: thời điểm request bắt đầu/kết thúc, có chờ hay không.
- **Status**: HTTP status hoặc thông tin lỗi tải.
- **Size/Transferred**: kích thước và thông tin cache.

Thử phân tích trang:

```html
<link rel="stylesheet" href="/css/main.css">
<script src="/js/app.js" defer></script>
<img
  src="/images/so-do-800.jpg"
  srcset="/images/so-do-400.jpg 400w, /images/so-do-800.jpg 800w"
  sizes="100vw"
  alt="Sơ đồ HTML"
  width="800"
  height="450"
>
<a href="/bai-sau">Bài sau</a>
```

Tìm trong Network:

1. Có request `main.css` không?
2. Có request `app.js` không và thứ tự/timing ra sao?
3. Ảnh 400 hay 800 được chọn trong điều kiện viewport hiện tại?
4. Có request tới `/bai-sau` **trước khi nhấp** không? Nếu có, kiểm tra cơ chế prefetch/speculation, service worker hoặc logic khác — đừng quy kết ngay cho `<a>`.
5. URL có được đáp ứng từ cache hay mạng không?

Không có request mới trong Network **chưa đủ để kết luận parser không thấy URL**: cache, service worker, DevTools filter hoặc lazy loading có thể khiến quan sát khác kỳ vọng.

## 34. Cache và service worker: phát hiện không nhất thiết tải qua mạng

Cùng một URL có thể được dùng nhiều lần:

```html
<img src="/images/logo.svg" alt="Logo khóa học">
<img src="/images/logo.svg" alt="">
```

Trình duyệt không nhất thiết phải tải hai bản dữ liệu độc lập từ mạng; nó có cơ chế cache và tái sử dụng tài nguyên.

Tương tự, khi một service worker đã được đăng ký và có quyền kiểm soát trang, nó có thể xử lý các request phù hợp. Network có thể thể hiện dữ liệu đến từ cache hoặc service worker.

Do đó cần tách:

1. **Tham chiếu URL** trong markup.
2. **Yêu cầu logical fetch** mà trình duyệt cần giải quyết.
3. **HTTP request qua mạng** thực sự, có thể tránh nhờ cache hoặc bị chặn.
4. **Tài nguyên được hiển thị/thực thi** sau khi dữ liệu sẵn.

Đừng tính “số lần xuất hiện của `src`” rồi cho rằng đó là **số lần tải HTTP**. Muốn phân tích lưu lượng, đọc Network và điều kiện cache; muốn phân tích nội dung được dùng, đọc DOM và các thuộc tính hiện hành.

## 35. Chính sách bảo mật có thể chặn hoặc điều chỉnh việc tải

Một URL trong HTML không phải giấy phép để trình duyệt tải bất kỳ tài nguyên nào.

Những cơ chế liên quan:

- **Content Security Policy (CSP):** ví dụ `img-src`, `script-src`, `style-src`, `connect-src` có thể chặn loại nguồn không được phép.
- **CORS:** quyết định cách tài nguyên cross-origin được yêu cầu/sử dụng trong những tình huống cần kiểm soát truy cập, chẳng hạn module, font, canvas hoặc fetch.
- **Mixed content:** trang HTTPS có thể chặn hoặc nâng cấp yêu cầu HTTP không an toàn theo loại tài nguyên/chính sách.
- **`crossorigin`:** thay đổi chế độ yêu cầu/credentials cho một số phần tử.
- **`referrerpolicy`:** ảnh hưởng thông tin referrer gửi khi yêu cầu theo cơ chế hỗ trợ.
- **`integrity`:** cung cấp thông tin kiểm tra toàn vẹn cho những tài nguyên phù hợp như script/stylesheet.
- **Iframe `sandbox`:** giới hạn khả năng của tài liệu nhúng.

Ví dụ stylesheet/script có kiểm tra toàn vẹn **khi tác giả biết hash chính xác**:

```html
<!-- Minh họa cú pháp: phải thay HASH_THAT bằng digest thật -->
<script
  src="https://cdn.example.org/app.js"
  integrity="sha384-HASH_THAT"
  crossorigin="anonymous"
  defer
></script>
```

**Đây là ví dụ sơ đồ, không phải hash có thể sử dụng.** Nếu đặt giá trị integrity không đúng với tài nguyên, trình duyệt có thể từ chối sử dụng nội dung. Không đưa ví dụ hash giả vào production.

Các cơ chế bảo mật có thể ảnh hưởng **có tải không, dữ liệu có được dùng không, lỗi được báo thế nào**. Chúng không thay thế việc xác thực dữ liệu và phân quyền ở máy chủ.

## 36. URL phát hiện được không có nghĩa tài nguyên hợp lệ hoặc dùng được

Một ảnh có thể thất bại vì:

- URL sai hoặc trả 404/500.
- Bị CSP/mixed content/CORS trong ngữ cảnh liên quan.
- Dữ liệu nhận về không phải định dạng ảnh hợp lệ.
- Người dùng mất mạng hoặc request bị hủy.
- Nguồn responsive được chọn không tồn tại.
- Trình duyệt không hỗ trợ định dạng.
- Tài nguyên nằm trong iframe bị chính sách hạn chế.

Một script có thể **được tải** nhưng chạy lỗi cú pháp, hoặc stylesheet có thể tải được nhưng không chứa quy tắc hữu ích. Một module có thể tải entry point nhưng thiếu một import phụ thuộc.

Vì vậy quy trình thực tế là:

```text
Phát hiện URL
    |
    v
Lựa chọn nguồn / chính sách tải
    |
    v
Yêu cầu tài nguyên (có thể từ cache)
    |
    v
Nhận dữ liệu hoặc lỗi
    |
    v
Giải mã / parse / xác minh / thực thi / hiển thị
    |
    v
Nội dung có thể dùng được hay không?
```

Không báo “ảnh đã tải thành công” chỉ vì trang đã phát sự kiện `load`. Với ảnh cụ thể, có thể kiểm tra sự kiện `load`/`error`, `complete` và `naturalWidth` theo yêu cầu.

## 37. Tương tác với `DOMContentLoaded` và `window.load`

Tài liệu ban đầu có các mốc tải liên quan đến cách trình duyệt phát hiện và xử lý tài nguyên:

- **`DOMContentLoaded`:** HTML đã được parse xong và các script trì hoãn liên quan đã được xử lý; **không đợi ảnh, iframe hoặc script `async`** theo cùng cách.
- **`window.load`:** mốc những tài nguyên thuộc diện phải chờ cho lần tải trang ban đầu đã hoàn tất, nhưng **không chờ toàn bộ tài nguyên lazy hoặc mọi request động sau này**.
- **`readystatechange`:** phản ánh `document.readyState` thay đổi giữa `loading`, `interactive` và `complete`.

Ví dụ:

```javascript
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOM đã parse xong; chưa chắc ảnh đã tải xong.");
});

window.addEventListener("load", () => {
  console.log("Trang đã qua mốc load; ảnh lazy vẫn có thể chưa tải.");
});
```

Không cần đợi `window.load` chỉ để gắn handler cho một nút đã có trong HTML. Nếu logic cần **đọc kích thước ảnh cụ thể**, theo dõi chính ảnh đó. Nếu logic cần dữ liệu API, chờ Promise/response của API đó.

Phát hiện sớm tài nguyên có thể làm tải trang nhanh hơn, nhưng **ngữ nghĩa của sự kiện tải vẫn phải được hiểu đúng**, không dựa vào thứ tự ngẫu nhiên quan sát trong một lần reload.

## 38. Progressive enhancement: tài nguyên lỗi nhưng nội dung chính vẫn dùng được

Trang học HTML nên có **nội dung thiết yếu ngay trong phản hồi HTML**, không chỉ là vỏ rỗng phụ thuộc JavaScript.

Mô hình yếu:

```html
<div id="app"></div>
<script src="/js/render-all-content.js"></script>
```

Nếu file JS không tải, người học có thể thấy vùng trống, dù HTML parser đã phát hiện script URL.

Mô hình bền vững hơn:

```html
<main>
  <h1>Đọc cấu trúc HTML</h1>

  <p>
    Trình duyệt phát hiện URL tài nguyên theo ngữ nghĩa
    phần tử và các điều kiện tải.
  </p>

  <figure>
    <img
      src="/images/cay-dom.png"
      alt="Cây DOM với nút Document, html, head và body"
      width="800"
      height="450"
    >
    <figcaption>Sơ đồ một cấu trúc tài liệu.</figcaption>
  </figure>

  <p>
    <a href="/bai-hoc/tiep-theo">Đọc bài tiếp theo</a>.
  </p>

  <form action="/tim-kiem" method="get">
    <label for="q">Tìm bài học</label>
    <input id="q" name="q" type="search">
    <button type="submit">Tìm kiếm</button>
  </form>
</main>

<script src="/js/enhance.js" defer></script>
```

Nếu ảnh lỗi, `alt` vẫn chuyển tải mục đích ảnh; nếu CSS lỗi, HTML vẫn có heading, paragraph và form; nếu JS không tải, liên kết thật và form submit vẫn có thể hoạt động **nếu máy chủ phục vụ endpoint tương ứng**.

Không nên ẩn toàn bộ bài bằng CSS hoặc vô hiệu hóa nút thiết yếu đến khi mọi ảnh tải xong. **Tài nguyên hỗ trợ không được trở thành điều kiện bắt buộc để đọc nội dung gốc**.

## 39. Ví dụ tích hợp: trang học có nhiều loại URL

Trang sau minh họa cách phân nhóm URL trong một tài liệu có nội dung nền:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Khám phá tài nguyên HTML</title>

  <link rel="icon" href="/icons/lesson.svg" type="image/svg+xml">
  <link rel="stylesheet" href="/css/lesson.css">
  <script src="/js/enhance-lesson.js" defer></script>
</head>
<body>
  <main>
    <h1>Khám phá tài nguyên HTML</h1>

    <p>
      Địa chỉ trong HTML được dùng theo vai trò phần tử,
      không phải mọi địa chỉ đều được tải ngay.
    </p>

    <figure>
      <picture>
        <source
          media="(max-width: 600px)"
          srcset="/images/resource-small.webp"
          type="image/webp"
        >
        <source
          srcset="/images/resource-large.webp"
          type="image/webp"
        >
        <img
          src="/images/resource-large.jpg"
          alt="Sơ đồ các bước phát hiện, chọn và tải tài nguyên"
          width="1000"
          height="600"
        >
      </picture>
      <figcaption>
        Một nhóm ứng viên nguồn, một ảnh hiển thị.
      </figcaption>
    </figure>

    <section aria-labelledby="media-title">
      <h2 id="media-title">Giải thích bằng video</h2>

      <video controls preload="metadata"
             poster="/images/video-preview.jpg"
             width="720" height="405">
        <source src="/media/lesson.webm" type="video/webm">
        <source src="/media/lesson.mp4" type="video/mp4">
        <track kind="captions"
               src="/captions/lesson-vi.vtt"
               srclang="vi"
               label="Tiếng Việt"
               default>
        <p>Video không phát được.</p>
      </video>

      <p>
        <a href="/tai-lieu/transcript">
          Đọc bản chép lời video
        </a>.
      </p>
    </section>

    <form action="/tim-kiem" method="get">
      <label for="tu-khoa">Từ khóa</label>
      <input id="tu-khoa" name="q" type="search">
      <button type="submit">Tìm</button>
    </form>

    <p>
      <a href="/bai-hoc/ke-tiep">Bài tiếp theo</a>.
    </p>

    <img
      src="/images/phu-luc.png"
      alt="Bảng kiểm tra phát hiện tài nguyên"
      loading="lazy"
      width="800"
      height="500"
    >
  </main>
</body>
</html>
```

### Đọc ví dụ theo từng nhóm

| Nhóm | URL nào? | Khi nào cần chú ý? |
| --- | --- | --- |
| CSS/script | `/css/lesson.css`, `/js/enhance-lesson.js` | Tài nguyên hỗ trợ trang hiện tại, có thể khám phá sớm. |
| Icon | `/icons/lesson.svg` | Trình duyệt có thể tải tùy nhu cầu icon. |
| Ảnh responsive | Ảnh mobile/webp/jpg | Chọn **nguồn phù hợp**, không tải tất cả file. |
| Video | `.webm` và `.mp4` | Chọn nguồn phù hợp, `preload="metadata"` ảnh hưởng chiến lược tải. |
| Poster | `/images/video-preview.jpg` | Ảnh riêng với video. |
| Captions | `/captions/lesson-vi.vtt` | Track phụ đề, cần kiểm tra hoạt động. |
| Liên kết transcript | `/tai-lieu/transcript` | Đích điều hướng, không phải phụ đề tự tải. |
| Form | `/tim-kiem` | Đích submit, không tự gửi khi parse. |
| Link bài tiếp | `/bai-hoc/ke-tiep` | Đích điều hướng. |
| Ảnh phụ | `/images/phu-luc.png` | Lazy loading, có thể tải sau `window.load`. |

**Các đường dẫn là ví dụ**, không phải file thật đã được tạo. Muốn xem kết quả mạng, cần phục vụ tài nguyên đó từ server thử nghiệm hoặc thay bằng tài nguyên thực mà bạn kiểm soát.

## 40. Thí nghiệm có thể thực hiện bằng DevTools

Để tự khám phá, tạo một trang thử nghiệm có:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thử phát hiện tài nguyên</title>
  <link rel="stylesheet" href="/css/test.css">
</head>
<body>
  <h1>Thí nghiệm Network</h1>

  <img
    id="anh-thu"
    src="/images/demo-800.jpg"
    srcset="/images/demo-400.jpg 400w,
            /images/demo-800.jpg 800w"
    sizes="100vw"
    alt="Ảnh thử tải nguồn đáp ứng"
    width="800" height="450"
  >

  <a href="/next-page">Trang tiếp theo</a>

  <script>
    window.addEventListener("load", () => {
      const image = document.querySelector("#anh-thu");
      console.log("Nguồn đang chọn:", image.currentSrc);
    });
  </script>
</body>
</html>
```

**Giả định:** các file ví dụ có thật trên server thử nghiệm; nếu không, ta sẽ quan sát các request lỗi, không phải ảnh hiển thị thành công.

Thử từng bước:

1. Mở DevTools → Network, bật Preserve log nếu muốn quan sát cả chuyển trang.
2. Reload trang, tìm request CSS và ảnh.
3. Thu/phóng viewport hoặc thay DPR trong công cụ giả lập để xem `currentSrc`/ảnh được chọn thay đổi.
4. Xem `Initiator`, `Priority`, `Status` và cache.
5. Trước khi nhấn link “Trang tiếp theo”, quan sát có request tới `/next-page` không; nếu có, tìm nguyên nhân cụ thể như prefetch/speculation.
6. Nhấn link để thấy **điều hướng** khác với một subresource request.
7. Thêm một ảnh `loading="lazy"` cuối trang, quan sát thời điểm bắt đầu tải khi cuộn.
8. Đổi ảnh đầu thành CSS `background-image` để thấy sự khác biệt về giai đoạn khám phá.
9. Thử chặn ảnh hoặc CSS và xác minh tiêu đề, `alt`, link vẫn có nghĩa.

Không cần chạy thử ở mạng thật ngoài ý muốn: có thể dùng máy chủ local và dữ liệu ảnh nhỏ. Đừng dùng đường dẫn vào hệ thống nội bộ hoặc tài nguyên có thông tin bí mật.

## 41. Những ngộ nhận và cách sửa

| Ngộ nhận | Vì sao chưa đúng | Cách suy nghĩ chính xác |
| --- | --- | --- |
| “Có URL trong HTML thì lập tức có request.” | Có URL điều hướng/metadata và các điều kiện tải khác nhau. | Phân loại **ngữ nghĩa phần tử**. |
| “`<a href>` tự tải trang đích.” | Link thường chỉ định điều hướng khi kích hoạt. | Tách navigation khỏi subresource. |
| “`<form action>` gửi POST khi parse.” | Submit cần thao tác/quy trình tương ứng. | Action là đích gửi, không phải tự gọi API. |
| “Mỗi `srcset` tải tất cả ảnh.” | Trình duyệt chọn ứng viên. | Kiểm tra `currentSrc`. |
| “Mỗi `picture source` là một ảnh hiển thị.” | `picture` chọn nguồn cho một `img`. | Giữ `img` và `alt` đúng. |
| “Script nào tải xong trước sẽ luôn chạy trước.” | Async/defer/module có quy tắc riêng. | Phân biệt tải và thực thi. |
| “CSS background được HTML preload scanner đọc như `img`.” | URL trong CSS chỉ được phát hiện khi CSS được xử lý. | Nhận diện late discovery và cân nhắc preload có chọn lọc. |
| “Mọi `@font-face` đều tải ngay.” | Tải font tùy việc sử dụng và điều kiện. | Kiểm tra CSS và Network. |
| “`loading="lazy"` khiến trình duyệt không nhìn thấy URL.” | URL có thể đã biết nhưng fetch bị trì hoãn. | Phân biệt discovery với request. |
| “`fetchpriority="high"` bảo đảm tải trước tất cả.” | Đây là gợi ý ưu tiên, không phải mệnh lệnh tuyệt đối. | Chỉ đánh dấu ít tài nguyên quan trọng. |
| “`preload` tự chạy script hoặc render ảnh.” | Nó chỉ tạo điều kiện tải sớm. | Cần phần tử/lệnh dùng tài nguyên thật. |
| “Preload nhiều là luôn nhanh hơn.” | Tốn băng thông, có thể tải trùng hoặc tranh tài nguyên. | Dùng khi có cơ sở hiệu năng. |
| “`preconnect` đã tải file.” | Chỉ chuẩn bị kết nối. | Phân biệt kết nối, fetch và dùng tài nguyên. |
| “`<base>` chỉ ảnh hưởng ảnh.” | Ảnh hưởng nhiều URL tương đối. | Kiểm tra `document.baseURI` và link/form. |
| “`src` trong DOM luôn là ảnh đã tải.” | `srcset`/`picture` có thể chọn file khác. | Đọc `currentSrc`. |
| “Không thấy request mạng nghĩa là không phát hiện URL.” | Cache/service worker/lazy/filter ảnh hưởng quan sát. | Kiểm tra toàn bộ điều kiện. |
| “`window.load` chắc chắn ảnh lazy đã hoàn tất.” | Lazy có thể tải sau. | Theo dõi ảnh riêng khi cần. |
| “CSS/JS/ảnh tải lỗi thì bài học phải trống.” | HTML ngữ nghĩa có thể đọc trước tài nguyên phụ. | Progressive enhancement và fallback. |
| “URL được phát hiện là an toàn.” | CSP, CORS, integrity, mixed content và chính sách còn áp dụng. | Phân biệt phát hiện, cho phép và sử dụng. |
| “`alt` không quan trọng vì ảnh luôn được tải.” | Mạng, định dạng, trình duyệt và người dùng khác nhau. | Đặt alt theo ý nghĩa ảnh. |

## 42. Bài thực hành: phát hiện URL và dự đoán request

**Giả định chung:** Mỗi bài là một tình huống **độc lập** trên website thử nghiệm `https://learn.example.org`. Không giả định có service worker, prefetch tự động, cache nóng hoặc mã JavaScript khác ngoài những gì đề nêu, trừ khi bài yêu cầu xét chúng. Các đường dẫn là ví dụ, không cần truy cập thực để tự giải.

**Bài A — Phân loại:** Cho markup:

```html
<link rel="stylesheet" href="/css/a.css">
<a href="/lesson/2">Bài 2</a>
<img src="/images/a.png" alt="Ảnh A">
<form action="/save" method="post">
  <button type="submit">Lưu</button>
</form>
```

Chỉ ra các URL thuộc nhóm **tài nguyên trang hiện tại**, **điều hướng**, **submit**.

**Bài B — URL tương đối:** Tài liệu ở `https://learn.example.org/khoa/html/bai-03` và **không có `<base>`**. URL tuyệt đối của `src="images/x.png"` là gì? Nếu tài liệu đổi sang `https://learn.example.org/khoa/html/bai-03/`, kết quả có khác không?

**Bài C — `<base>`:** Trang ở `https://learn.example.org/lesson/1` có `<base href="https://cdn.example.org/assets/">`. Xác định URL của `<img src="img/a.png">` và `<a href="next">`; nêu một rủi ro khi thêm `<base>`.

**Bài D — Responsive:** Với `<img srcset="a-400.jpg 400w, a-800.jpg 800w" sizes="100vw">`, trình duyệt có phải tải **cả hai** file không? Nên dùng thuộc tính DOM nào để xem nguồn được chọn?

**Bài E — `<picture>`:** Vì sao `<picture><source srcset="x.webp"></picture>` chưa phải ví dụ ảnh hoàn chỉnh? Thuộc tính `alt` nên đặt ở đâu?

**Bài F — CSS URL:** Trang có `<link rel="stylesheet" href="/css/app/site.css">`; bên trong CSS có `background-image: url("../images/hero.webp")`. URL ảnh nền được giải quyết thành gì? HTML preload scanner có nhất thiết thấy URL này trước khi tải CSS không?

**Bài G — JavaScript động:** HTML chỉ có `<script src="/js/render.js" defer>`. Trong JS có lệnh tạo `img.src="/images/hero.png"`. URL ảnh được HTML parser biết từ markup ban đầu hay chỉ khi JS chạy?

**Bài H — Lazy:** Ảnh có `src` và `loading="lazy"` ở cuối trang. URL đã xuất hiện trong markup nhưng chưa có request. Điều này có mâu thuẫn không? `window.load` có phải chờ ảnh này không?

**Bài I — Preload:** Một ảnh nền quan trọng chỉ nằm trong CSS và được khám phá muộn. Hãy viết `<link rel="preload">` với `as` thích hợp. Tại sao không nên thêm preload cho **mọi ảnh**?

**Bài J — Module:** Phân biệt `<link rel="modulepreload" href="/js/x.js">` với `<script type="module" src="/js/x.js">`. Cái nào thực sự dùng để chạy module theo ngữ cảnh script?

**Bài K — Form và link:** Bạn chưa nhấp `<a href="/next">`, chưa submit `<form action="/save">`. Có thể khẳng định hai URL này đã tạo request chỉ vì parser đọc thấy chúng không?

**Bài L — Media:** Một video có `poster`, hai `source[src]` và một `track[src]`. Có phải trình duyệt tải toàn bộ các file video ngay lập tức không? Vai trò của `preload="metadata"` là gì?

**Bài M — Network:** Sau reload, không thấy request ảnh trong Network, nhưng ảnh đang hiển thị. Nêu ít nhất ba khả năng giải thích trước khi khẳng định trình duyệt không tải ảnh.

**Bài N — Tải lỗi và accessibility:** Ảnh giải thích DOM không tải được; trang chỉ hiển thị một icon ảnh lỗi và không có chữ. Bạn sửa HTML và cách trình bày thế nào để người học vẫn hiểu bài?

**Bài O — Bảo mật:** Trình duyệt thấy URL `http://cdn.example.org/app.js` trong trang HTTPS, nhưng không thực thi script. Nêu các cơ chế có thể khiến URL bị chặn, không dùng câu “parser không thấy URL”.

### Đáp án tự đối chiếu

**Bài A:** `/css/a.css` và `/images/a.png` là tài nguyên phục vụ trang hiện tại. `/lesson/2` trong `<a>` là đích điều hướng. `/save` trong `<form action>` là đích submit khi form được gửi. Có URL không đồng nghĩa có request ngay.

**Bài B:**

- Không có dấu `/` cuối: `https://learn.example.org/khoa/html/images/x.png`.
- Có dấu `/` cuối: `https://learn.example.org/khoa/html/bai-03/images/x.png`.
- Đây là lý do nên kiểm tra cách giải quyết URL tương đối, không đoán bằng đường dẫn trực quan.

**Bài C:**

- Ảnh: `https://cdn.example.org/assets/img/a.png`.
- Link: `https://cdn.example.org/assets/next`.
- Rủi ro: `<base>` đổi cả những liên kết tương đối và fragment links ngoài ý muốn; thêm nó chỉ để sửa đường dẫn ảnh có thể làm link/form trỏ sai.

**Bài D:** Không bắt buộc. Trình duyệt chọn ứng viên theo kích thước hiển thị và môi trường, không tự tải cả hai. Dùng `HTMLImageElement.currentSrc` để quan sát nguồn hiện được chọn; DevTools Network để xem request.

**Bài E:** `<picture>` cần một `<img>` để cung cấp phần tử ảnh và fallback theo mô hình này. `alt` thuộc `<img>`, ví dụ:

```html
<picture>
  <source srcset="/images/x.webp" type="image/webp">
  <img src="/images/x.jpg" alt="Sơ đồ HTML" width="800" height="450">
</picture>
```

**Bài F:** URL stylesheet là `https://learn.example.org/css/app/site.css`, nên ảnh nền là `https://learn.example.org/css/images/hero.webp`. HTML preload scanner thường không đọc `url()` bên trong file CSS ngoài chưa tải; URL được phát hiện khi CSS được xử lý.

**Bài G:** HTML parser thấy URL script `/js/render.js`, nhưng không thấy `/images/hero.png` trong HTML ban đầu. URL ảnh được khám phá khi JavaScript chạy và tạo/cập nhật thuộc tính ảnh.

**Bài H:** Không mâu thuẫn. URL có thể đã được **phát hiện**, nhưng `loading="lazy"` hoãn yêu cầu tải cho tới khi đủ điều kiện. `window.load` không phải chờ ảnh lazy theo cách tải eager thông thường.

**Bài I:**

```html
<link
  rel="preload"
  href="/images/hero.webp"
  as="image"
>
```

Preload có ích khi tài nguyên thật sự quan trọng và khó phát hiện sớm. Preload mọi ảnh dễ lãng phí băng thông, tranh ưu tiên và có thể tải file không được dùng.

**Bài J:** `modulepreload` chuẩn bị module sớm; `<script type="module" src>` mới tạo một script module được thực thi theo quy tắc. Một preload không tự chạy hàm khởi động ứng dụng.

**Bài K:** Không. Khi không có cơ chế speculative navigation riêng, parser đọc hai đích không tự điều hướng hoặc gửi form. Link cần kích hoạt; form cần submit theo quy tắc.

**Bài L:** Không bắt buộc tải tất cả file video. Trình duyệt có thể chọn một nguồn tương thích theo `type`/khả năng phát; `preload="metadata"` gợi ý tải thông tin cần thiết về media thay vì chủ động tải toàn bộ file. Poster và track là các tài nguyên riêng có điều kiện tải khác.

**Bài M:** Có thể: (1) ảnh được đáp ứng từ memory/disk cache; (2) request xảy ra trước khi DevTools bắt đầu ghi; (3) ảnh được phục vụ qua service worker; (4) Network filter đang ẩn loại image; (5) ảnh là data URL hoặc được nhúng theo cách không có HTTP request riêng; (6) ảnh được tạo từ một dữ liệu mà trang đã có. Cần xem `currentSrc`, cache và Network settings.

**Bài N:** Đưa thông tin chính thành văn bản, ảnh có `alt` phù hợp và nếu cần một `figcaption` giải thích:

```html
<figure>
  <img
    src="/images/dom.png"
    alt="Cây DOM: Document chứa html; html chứa head và body"
    width="800"
    height="450"
  >
  <figcaption>
    DOM là cây các nút được trình duyệt xây từ HTML.
  </figcaption>
</figure>
```

Bài học vẫn có ý nghĩa khi ảnh lỗi; không phụ thuộc hoàn toàn vào ảnh hoặc JS.

**Bài O:** Có thể có **mixed content** (HTTPS tải script HTTP không an toàn), **CSP `script-src`** không cho phép, hoặc cơ chế bảo mật/trình duyệt khác chặn hay nâng cấp URL, và cũng có thể request thất bại/network lỗi. Parser vẫn có thể đã nhận diện `src`; phát hiện khác việc được phép tải và thực thi.

## 43. Checklist trước khi xuất bản

- Bạn đã phân biệt **URL được phát hiện**, **ứng viên được chọn**, **request tải** và **tài nguyên được dùng**?
- Có hiểu vì sao `href` của `<a>` thường không tải trang đích ngay, trong khi `<link rel="stylesheet">` có thể khởi tạo tải CSS?
- Có phân biệt `form.action` (đích submit) với `img.src` (tài nguyên ảnh)?
- Các URL tương đối có được tính đúng theo URL tài liệu hoặc `<base>` thích hợp?
- Nếu dùng `<base>`, đã thử cả liên kết fragment, đường dẫn tương đối và đích form?
- Trong nguồn HTML, đã escape `&` thành `&amp;` khi cần và dùng URL encoding đúng với dữ liệu?
- Với `<img>`, có `src`/`alt` phù hợp và `width`/`height` để hạn chế layout shift?
- Với `srcset`/`sizes`, descriptor và kích thước hiển thị có đúng; có kiểm tra `currentSrc`?
- Với `<picture>`, có `<img>` và nguồn fallback, không nghĩ mọi `source` đều tải?
- Với video/audio, có hiểu `source` là ứng viên, `poster` là ảnh riêng, `track` là phụ đề?
- Với iframe, có `title`, kích thước và chính sách phù hợp?
- Có tránh nhầm CSS `url()`/`@import`/`@font-face` với URL được HTML preload scanner phát hiện?
- Tài nguyên quan trọng có nằm trực tiếp trong HTML ban đầu khi khả thi, thay vì được tạo quá muộn bởi JS?
- Nếu dùng `preload`, có `as` chính xác và kiểm tra tài nguyên thật được sử dụng?
- Với preload ảnh responsive, đã cân nhắc `imagesrcset`/`imagesizes` và tải lặp?
- Với modules, có phân biệt `modulepreload` và `script type="module"`?
- Có dùng `preconnect`/`dns-prefetch`/`prefetch` đúng mục tiêu, không hiểu chúng như một lượt tải file chắc chắn?
- Có chọn `loading="lazy"` cho nội dung thứ yếu, không khiến ảnh đầu trang quan trọng tải muộn?
- Có sử dụng `fetchpriority` có chọn lọc, không gắn `high` lên mọi nguồn?
- Đã kiểm tra CSP, CORS, mixed content, cache và lỗi tải trước khi kết luận URL không được phát hiện?
- Đã dùng DevTools Network, `Initiator`, `Status`, `Priority`, `Timing` và `currentSrc` để kiểm chứng?
- Khi CSS, JS, ảnh hoặc media lỗi, HTML chính vẫn có thể đọc và thao tác cơ bản?
- Biểu mẫu có label, nút submit đúng và endpoint thật; link có `href` thật; ảnh có alt theo ý nghĩa?
- Có tránh tuyên bố “`window.load` = mọi ảnh lazy và API đã xong”?
- Có kiểm thử trên mạng chậm, điện thoại, zoom lớn và bàn phím/công nghệ hỗ trợ?

## 44. Tài liệu chuẩn và hướng dẫn đọc thêm

Các nguồn dưới đây được dùng để kiểm tra khái niệm về phát hiện/tải tài nguyên; bài học vẫn tự chứa và không bắt buộc người học phải truy cập.

- [WHATWG HTML Living Standard — Images](https://html.spec.whatwg.org/multipage/images.html): `img`, `picture`, `srcset`, `sizes` và thuật toán chọn nguồn.
- [WHATWG HTML Living Standard — Links](https://html.spec.whatwg.org/multipage/semantics.html#the-link-element): `link`, `rel` và những liên hệ tài nguyên.
- [MDN — `<img>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): nguồn ảnh, `loading`, `fetchpriority` và các thuộc tính liên quan.
- [MDN — `<picture>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/picture): chọn ảnh qua `source`.
- [MDN — `<link>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/link): liên kết stylesheet và resource hints.
- [MDN — `rel="preload"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload): tải sớm và `as`.
- [MDN — `rel="modulepreload"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/modulepreload): chuẩn bị module sớm.
- [MDN — `fetchpriority`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority): gợi ý độ ưu tiên.
- [web.dev — Optimize resource loading](https://web.dev/learn/performance/optimize-resource-loading): preload scanner và late discovery.
- [web.dev — Don't fight the browser preload scanner](https://web.dev/articles/preload-scanner): vì sao tài nguyên khai báo rõ trong HTML có lợi.
- [web.dev — Resource hints](https://web.dev/learn/performance/resource-hints): preload, preconnect, dns-prefetch và chiến lược tài nguyên quan trọng.

**Ghi nhớ:** Trình duyệt **không tải mọi URL xuất hiện trong HTML như nhau**. Nó dựa vào **ngữ nghĩa phần tử, các thuộc tính như `rel`/`type`/`media`/`srcset`, URL gốc, chính sách tải và điều kiện hiển thị** để chọn tài nguyên và thời điểm yêu cầu. `<img src>`, `<script src>` và `<link rel="stylesheet" href>` thường là tài nguyên phục vụ trang hiện tại; `<a href>` và `<form action>` chủ yếu xác định đích điều hướng/gửi dữ liệu. Preload scanner có thể tìm tham chiếu sớm trong HTML nhưng không đọc trước nội dung CSS/JS chưa tải; CSS `url()`, module dependency và tài nguyên tạo động có thể được khám phá muộn. `preload`, `lazy` và `fetchpriority` tác động chiến lược tải, không thay thế ngữ nghĩa và không bảo đảm thành công. Hãy kiểm tra **DOM, `currentSrc` và Network**, đồng thời giữ HTML đúng ngữ nghĩa để người học vẫn đọc, điều hướng và gửi form khi tài nguyên hoặc mạng gặp lỗi.
