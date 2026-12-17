# Xây dựng nội dung cốt lõi có thể đọc từ HTML ban đầu

Trong chương **Trang chịu lỗi** của học phần **WEB_HTML**, chúng ta giải quyết một yêu cầu tưởng đơn giản nhưng quyết định độ tin cậy của cả trang web: **người dùng phải nhận được nội dung thiết yếu từ HTML ban đầu, không cần chờ JavaScript tạo ra toàn bộ giao diện**.

Một trang có thể tải nhanh trên máy phát triển nhưng thành trang trắng khi gói JavaScript bị lỗi 404, API trả lỗi, mạng yếu, trình duyệt chặn script hoặc mã gặp ngoại lệ trước lúc dựng nội dung. Nếu phần thân tài liệu chỉ có `<div id="app"></div>`, trình duyệt có rất ít nội dung có ích để hiển thị ngay. Trái lại, nếu máy chủ trả về tiêu đề, đoạn mô tả, nội dung bài học, đường dẫn điều hướng và biểu mẫu HTML có ngữ nghĩa, người dùng vẫn có thể đọc và làm những tác vụ cốt lõi khi phần nâng cấp bị lỗi.

Điều này phù hợp với mục tiêu **WEB_HTML**: tạo tài liệu đúng ngữ nghĩa và dễ tiếp cận bằng cấu trúc trang, metadata, liên kết, bảng, biểu mẫu, ảnh và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, dựng DOM và tải các tài nguyên để trang vẫn hữu ích khi mạng chậm hoặc gặp sự cố.

**Nguyên tắc xuyên suốt:** HTML cung cấp ý nghĩa và đường đi cơ bản; CSS làm rõ cách trình bày; JavaScript bổ sung hành vi khi có thể. Ba lớp này phối hợp với nhau, nhưng không nên để toàn bộ giá trị của trang chỉ xuất hiện sau lớp thứ ba.

Sau bài học, bạn có thể:

- Xác định **nội dung cốt lõi** và các thao tác cốt lõi của một trang trước khi viết JavaScript.
- Phân biệt HTML trong **phản hồi ban đầu**, DOM sau khi trình duyệt phân tích và nội dung do script thêm về sau.
- Chọn `h1`–`h6`, `main`, `article`, `section`, `nav`, `a`, `form`, `label`, `input`, `button`, `details`, `table` và `img` đúng ngữ nghĩa.
- Thiết kế **baseline** hoạt động khi JavaScript không tải, CSS không tải, ảnh lỗi hoặc API tạm thời không phản hồi.
- Phân biệt **progressive enhancement** với việc chỉ đưa một thông báo `noscript` lên trang trắng.
- Hiểu quan hệ giữa HTML-first, server-side rendering (SSR), prerendering, hydration và ứng dụng dựng hoàn toàn trên client.
- Xây biểu mẫu có đường gửi/kiểm tra ở máy chủ, phản hồi lỗi rõ ràng và khả năng sử dụng bàn phím.
- Dùng JavaScript để nâng cấp trải nghiệm mà không xóa nội dung/giá trị do người dùng đã nhập.
- Kiểm thử bằng View Source, DevTools, chặn tài nguyên, tắt JavaScript và mô phỏng mạng chậm.

## 1. “HTML ban đầu” có nghĩa chính xác là gì?

Trong bài này, **HTML ban đầu** là nội dung HTML mà trình duyệt nhận được khi tải tài liệu chính, trước khi mã JavaScript của ứng dụng phải tạo thêm các phần thiết yếu.

Ví dụ một phản hồi có sẵn:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Học HTML căn bản</title>
</head>
<body>
  <main>
    <h1>Học HTML căn bản</h1>
    <p>Tìm hiểu cấu trúc tài liệu và các phần tử ngữ nghĩa.</p>
    <a href="/bai-hoc/phan-tu">Đọc bài về phần tử HTML</a>
  </main>
</body>
</html>
```

Khi parser nhận các phần này, trình duyệt có thể dựng cây DOM chứa `h1`, `p` và `a` mà không cần gọi một script để tạo chúng.

Một phản hồi khác:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Học HTML căn bản</title>
  <script type="module" src="/js/render-page.js"></script>
</head>
<body>
  <main id="app"></main>
</body>
</html>
```

chưa có tiêu đề và nội dung bài học trong `main`. Nếu mã `render-page.js` mới tạo mọi thứ, người dùng phải phụ thuộc vào việc tải và thực thi mã đó thành công.

### HTML nguồn không giống DOM hiện thời

Hãy phân biệt ba lớp:

| Lớp | Cách kiểm tra | Có thể chứa gì? |
| --- | --- | --- |
| **HTML phản hồi** | View Page Source hoặc tab Network → Document → Response | Markup được máy chủ gửi cho điều hướng đó. |
| **DOM hiện thời** | DevTools → Elements | Cây đã được HTML parser xây dựng, sửa lỗi markup nếu có, rồi có thể bị JavaScript thay đổi. |
| **Giao diện nhìn thấy** | Trang được trình bày | Kết quả của DOM, CSS, layout, ảnh, font và nhiều điều kiện khác. |

Với trang dựng hoàn toàn từ JavaScript, tab **Elements** có thể hiển thị một `h1` đầy đủ sau khi app chạy, dù **View Source** không có `h1` đó. Chỉ nhìn Elements sau khi tải xong **không chứng minh** nội dung vốn có trong HTML ban đầu.

**Lưu ý về streaming:** máy chủ có thể gửi HTML thành nhiều phần; phần HTML ở cuối phản hồi có thể đến sau phần đầu. “Có trong HTML phản hồi” không đồng nghĩa toàn bộ nội dung xuất hiện ở mili giây đầu tiên. Tuy nhiên, nội dung được cung cấp qua HTML **không phụ thuộc bắt buộc vào việc script dựng lại cả trang**.

## 2. Nội dung nào được coi là cốt lõi?

“Cốt lõi” phụ thuộc mục đích trang. Trước khi chọn framework hoặc viết mã, hãy trả lời: **nếu chỉ nhận được HTML, người dùng cần biết gì và làm được gì?**

Ví dụ cho các loại trang:

| Loại trang | Nội dung cần có trong HTML cơ bản | Chức năng có thể nâng cấp |
| --- | --- | --- |
| Bài học HTML | Tiêu đề, giải thích, ví dụ mã, liên kết bài liên quan, câu hỏi thực hành. | Sao chép code, đánh dấu tiến độ, xem trước tương tác. |
| Danh mục khóa học | Tên khóa học, mô tả, liên kết trang chi tiết, phân trang. | Lọc nhanh, sắp xếp tức thì, gợi ý tìm kiếm. |
| Bài viết | Tiêu đề, tác giả/ngày khi có, các đoạn, ảnh có alt, chú thích, tham khảo. | Mục lục dính, lưu bài, đánh dấu mục đã đọc. |
| Trang trợ giúp | Nội dung hướng dẫn, FAQ, đường dẫn hỗ trợ, liên hệ. | Tìm kiếm tức thì, phản hồi mở rộng, chat phụ trợ. |
| Trang có form phản hồi | Label, hướng dẫn, trường nhập, nút submit, đường xử lý máy chủ. | Đếm ký tự, kiểm tra tức thời, lưu nháp cục bộ. |
| Trang trạng thái dịch vụ | Trạng thái gần nhất có timestamp, mô tả tác động, kênh liên hệ. | Làm mới định kỳ hoặc thông báo thời gian thực. |

Với trang có thông tin **phụ thuộc vào thời điểm**, HTML ban đầu cần nói chính xác dữ liệu được cập nhật khi nào; đừng để thông điệp cũ như “mọi dịch vụ đang hoạt động” trở thành khẳng định sai nếu hệ thống không thể làm mới.

### Bài kiểm tra một phút

Hãy đọc HTML như một tài liệu:

1. Có **tên trang rõ ràng** trong `title` và tiêu đề nhìn thấy phù hợp?
2. Có **thông tin chính** dưới dạng văn bản hoặc nội dung có thay thế truy cập được?
3. Có **đường đi tiếp** bằng liên kết `href` thật?
4. Có **thao tác chính** thực hiện được với phần tử HTML native hoặc một trang dự phòng?
5. Có **thông báo giới hạn** nếu việc thiếu kết nối làm chức năng không thể hoàn thành?

Nếu câu trả lời là “đợi JavaScript khởi tạo rồi mới có”, nội dung ấy chưa có baseline phù hợp.

## 3. Cấu trúc tài liệu tường minh là nền móng

Trang có ý nghĩa từ HTML ban đầu nên bắt đầu bằng một tài liệu rõ ràng:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Phần tử ngữ nghĩa — Học HTML</title>
  <meta name="description"
        content="Tìm hiểu cách dùng các phần tử HTML đúng ngữ nghĩa.">
</head>
<body>
  <header>
    <p>Học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Danh sách bài học</a>
    </nav>
  </header>

  <main id="noi-dung-chinh">
    <article>
      <h1>Phần tử HTML ngữ nghĩa</h1>
      <p>Bắt đầu với tiêu đề, đoạn văn và liên kết.</p>
    </article>
  </main>

  <footer>
    <p>Tham khảo tài liệu HTML khi cần.</p>
  </footer>
</body>
</html>
```

Đây là HTML đọc được mà không cần CSS. Trình duyệt vẫn có thể trình bày tiêu đề, đoạn văn và liên kết theo stylesheet mặc định.

### Vai trò của từng phần

- `<!doctype html>` giúp trình duyệt sử dụng chế độ chuẩn theo quy tắc hiện hành.
- `<html lang="vi">` khai báo ngôn ngữ cho văn bản và công nghệ hỗ trợ.
- `meta charset` giúp giải mã đúng tiếng Việt; khai báo sớm trong `head`.
- `meta viewport` hỗ trợ cách hiển thị thích hợp trên thiết bị di động.
- `title` cung cấp tên tài liệu ở tab trình duyệt, lịch sử và các ngữ cảnh khác.
- `header`, `nav`, `main`, `article`, `footer` thể hiện vai trò của các khu vực.
- `h1` mô tả chủ đề chính, còn `h2`/`h3` tổ chức nội dung con.

Trình duyệt có thể tự thêm một số thẻ cấu trúc khi HTML thiếu, nhưng **viết tường minh giúp dễ kiểm tra hơn**. Đừng dựa vào cơ chế sửa lỗi parser để tạo ngữ nghĩa đúng.

## 4. Thứ tự DOM phải có nghĩa trước cả khi có CSS

CSS có thể tạo lưới, cột, thẻ hoặc đảo vị trí hiển thị. Nhưng khi CSS không tải, trình duyệt thường trình bày nội dung theo **thứ tự tài liệu**. Người dùng công nghệ hỗ trợ và bàn phím cũng cần một thứ tự hợp lý.

Ví dụ tốt:

```html
<main>
  <h1>Hướng dẫn sử dụng biểu mẫu</h1>
  <p>Đọc hướng dẫn trước khi nhập dữ liệu.</p>

  <section aria-labelledby="buoc-nhap">
    <h2 id="buoc-nhap">Bước 1: Nhập thông tin</h2>
    <p>Điền các trường được đánh dấu bắt buộc.</p>
  </section>

  <section aria-labelledby="buoc-gui">
    <h2 id="buoc-gui">Bước 2: Gửi biểu mẫu</h2>
    <p>Kiểm tra lại thông tin trước khi gửi.</p>
  </section>
</main>
```

Nếu dùng CSS Grid để đưa “Bước 2” lên trước “Bước 1” về mặt thị giác mà **DOM vẫn ngược**, thứ tự đọc và thứ tự focus có thể khó hiểu. Hãy tổ chức DOM đúng trình tự nội dung, rồi dùng CSS để trình bày chứ không sửa thứ tự logic bằng cách bố trí hình thức.

### Heading là cấu trúc, không phải chỉ là kích thước chữ

Không nên:

```html
<div class="chu-to">Cách gửi phản hồi</div>
<div class="chu-dam">Điền nội dung</div>
```

Nên:

```html
<h1>Cách gửi phản hồi</h1>
<h2>Điền nội dung</h2>
```

Khi stylesheet bị lỗi, heading HTML vẫn thể hiện ý nghĩa, và người dùng trình đọc màn hình có thể điều hướng theo tiêu đề thay vì phải suy đoán từ kiểu chữ.

## 5. Liên kết thật tạo đường đi tiếp khi JavaScript không chạy

Đối với điều hướng, phần tử cốt lõi là **liên kết có `href` thật**:

```html
<nav aria-label="Bài học liên quan">
  <a href="/bai-hoc/cau-truc">Cấu trúc tài liệu</a>
  <a href="/bai-hoc/lien-ket">Liên kết và URL</a>
  <a href="/bai-hoc/bieu-mau">Biểu mẫu HTML</a>
</nav>
```

Những liên kết này có thể được chọn bằng bàn phím, kích hoạt bằng Enter, mở trong tab mới theo cơ chế trình duyệt và sao chép URL.

Không nên thay toàn bộ bằng:

```html
<div class="muc"
     onclick="goToLesson('cau-truc')">
  Cấu trúc tài liệu
</div>
```

Nếu hàm `goToLesson()` không tải, phần tử không còn đường điều hướng. Nó cũng không tự là liên kết có ngữ nghĩa và hành vi bàn phím như `<a href>`.

### Liên kết và nút giải quyết hai việc khác nhau

| Mục đích | Phần tử nên ưu tiên | Khi script lỗi |
| --- | --- | --- |
| Chuyển đến URL khác | `<a href="/duong-dan">` | Trình duyệt vẫn điều hướng. |
| Chuyển đến vị trí trong trang | `<a href="#vi-du">` | Trình duyệt vẫn tìm đích ID phù hợp. |
| Gửi form | `<button type="submit">` | Browser vẫn có luồng gửi form nếu có endpoint. |
| Mở một vùng giải thích đơn giản | `<details>` / `<summary>` | Có cơ chế mở/đóng native. |
| Bật tính năng phụ chỉ có JS | `<button type="button" disabled>` và bật sau khởi tạo | Nút không giả vờ hoạt động khi JS lỗi. |

Đừng dùng nút `onclick="location.href=..."` để thay cho liên kết có URL thực, cũng đừng dùng liên kết `href="#"` để giả làm nút gửi dữ liệu.

## 6. Progressive enhancement: xây từ chức năng cơ bản rồi nâng cấp

**Progressive enhancement** là cách thiết kế:

1. Xác định nội dung và tác vụ thiết yếu.
2. Dùng HTML native để thể hiện chúng.
3. Dùng CSS cải thiện khả năng đọc, bố cục và focus.
4. Dùng JavaScript bổ sung trải nghiệm tương tác khi môi trường hỗ trợ.
5. Khi một phần nâng cấp không chạy, **baseline vẫn đủ để hoàn thành mục tiêu có thể thực hiện bằng HTML và máy chủ**.

Ví dụ nút mở hướng dẫn không cần script:

```html
<details>
  <summary>Xem cách điền biểu mẫu</summary>
  <ol>
    <li>Nhập họ tên vào ô có nhãn.</li>
    <li>Đọc lại nội dung.</li>
    <li>Chọn nút Gửi.</li>
  </ol>
</details>
```

Trình duyệt đã cung cấp phần lớn hành vi bàn phím cho `summary` và cơ chế mở/đóng của `details`. Không cần tạo `div role="button"` rồi viết lại các listener click/keydown.

### Nâng cấp không đồng nghĩa dựng lại tất cả

Một trang có HTML đầy đủ vẫn có thể dùng module JavaScript:

```html
<main>
  <h1>Học HTML ngữ nghĩa</h1>
  <p>Nội dung đã có trước khi script chạy.</p>
  <a href="/bai-hoc/html">Đọc bài học</a>
</main>

<script type="module" src="/js/enhance.js"></script>
```

Mã `enhance.js` có thể gắn trình theo dõi tiến độ, hỗ trợ tìm trong trang hoặc tính năng sao chép ví dụ. Nó **không phải điều kiện** để tạo `h1`, đoạn văn hay liên kết.

**Điểm quan trọng:** sự tồn tại của một thẻ `script type="module"` không làm trang “không bền vững”; vấn đề nằm ở việc bạn đặt **nội dung và chức năng thiết yếu** ở đâu.

## 7. Vì sao một `div id="app"` rỗng là rủi ro?

Một mẫu dựng toàn bộ nội dung bằng JavaScript:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Khóa học HTML</title>
  <script type="module" src="/js/app.js"></script>
</head>
<body>
  <div id="app"></div>
</body>
</html>
```

Để hiển thị nội dung, `app.js` có thể cần:

```text
Tải HTML
   |
   +-- Tải app.js
        |
        +-- Tải các module nhập vào
             |
             +-- Chạy khởi tạo
                  |
                  +-- Có thể tải dữ liệu API
                       |
                       +-- Tạo tiêu đề, văn bản, ảnh và link
```

Nếu bất kỳ bước bắt buộc nào thất bại, trang có thể chưa có nội dung hữu ích. Ngoài vấn đề khả năng truy cập, cách này còn có thể kéo dài thời gian hiển thị nội dung chính do chuỗi phụ thuộc.

### Một mẫu tốt hơn cho trang bài học

```html
<body>
  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/bai-hoc">Danh sách bài học</a>
    </nav>
  </header>
  <main id="app">
    <article>
      <h1>Cấu trúc tài liệu HTML</h1>
      <p>Học cách dùng html, head, body và các phần tử ngữ nghĩa.</p>
      <a href="/bai-hoc/cau-truc">Đọc nội dung chi tiết</a>
    </article>
  </main>
  <script type="module" src="/js/enhance.js"></script>
</body>
```

Ở đây `main` có thể vẫn là vùng ứng dụng được JavaScript nâng cấp, nhưng người dùng đã có nội dung cơ bản **trước khi app chạy**. Script không nên tự ý xóa cấu trúc này rồi chờ một API mới dựng lại tất cả.

## 8. SSR, prerendering, hydration và client rendering khác nhau ở đâu?

Muốn nội dung có trong HTML ban đầu **không bắt buộc từ bỏ framework**. Điều quan trọng là hình thức HTML trả về.

| Cách xây trang | HTML ban đầu có nội dung chính? | Điều cần kiểm chứng |
| --- | --- | --- |
| **Trang HTML tĩnh** | Có, nếu tác giả đặt nội dung trực tiếp vào tệp. | Tệp HTML chứa đủ nội dung, link và form. |
| **Server-side rendering (SSR)** | Có thể có: server sinh HTML từ dữ liệu trước khi gửi. | Phản hồi HTTP thật có chứa nội dung, hay chỉ có vỏ app? |
| **Prerender / static generation** | Có thể có: HTML được tạo trước lúc người dùng yêu cầu. | Bản build đã sinh đủ nội dung cần thiết chưa? |
| **Server streaming HTML** | Có thể có dần theo các phần phản hồi. | Nội dung thiết yếu có được gửi sớm, và khi stream lỗi còn phần nào hữu ích? |
| **Client-side rendering (CSR) thuần** | Thường chỉ có vùng chứa ban đầu nếu không có fallback. | JavaScript bị tắt thì người dùng còn đọc và điều hướng được gì? |
| **Hydration** | Phụ thuộc HTML ban đầu: script gắn hành vi lên markup đã được dựng. | Nội dung server có sẵn và dùng được chưa, hay chờ script kích hoạt tất cả? |

**SSR không tự bảo đảm trang chịu lỗi.** Nếu server chỉ trả skeleton, không có nội dung thiết yếu, hoặc CSS ẩn toàn bộ cho tới khi hydration hoàn thành, người dùng vẫn có thể gặp trang vô dụng khi script lỗi.

**CSR cũng không mặc nhiên là sai cho mọi ứng dụng.** Một công cụ chỉnh sửa rất phức tạp có thể bắt buộc cần JavaScript. Khi đó, hãy cung cấp **thông tin về chức năng, hướng dẫn, liên kết hỗ trợ và một cách truy cập nội dung/lựa chọn thay thế** bằng HTML, thay vì để toàn bộ trang trống hoặc một nút giả.

## 9. Dữ liệu động: đưa những gì đã biết lên server, không đợi API lần nữa

Giả sử một bài học có tiêu đề và nội dung đã nằm trong hệ thống lưu trữ phía máy chủ. Một giải pháp client-only:

```html
<article id="bai-hoc"></article>
<script type="module" src="/js/load-lesson.js"></script>
```

```js
// load-lesson.js
const response = await fetch("/api/lesson/101");
const data = await response.json();

const article = document.querySelector("#bai-hoc");
const heading = document.createElement("h1");
heading.textContent = data.title;
article.append(heading);
```

sẽ chưa có tiêu đề bài học nếu request hoặc script thất bại. Khi server đã có dữ liệu trước đó, có thể **render tiêu đề và nội dung vào HTML phản hồi**:

```html
<article>
  <h1>Cấu trúc cơ bản của tài liệu HTML</h1>
  <p>
    Một tài liệu HTML thường có vùng metadata trong head
    và nội dung trang trong body.
  </p>
  <a href="/bai-hoc/102">Sang bài tiếp theo</a>
</article>
```

JavaScript sau đó có thể tải **dữ liệu bổ sung** như tiến độ cá nhân hoặc gợi ý mới. Nếu một endpoint chỉ phục vụ tiện ích phụ lỗi, không nên xóa bài học đã có.

### Nếu dữ liệu không thể cung cấp trước?

Với một tính năng thực sự cần trạng thái tức thời — ví dụ kết quả kiểm tra một đơn hàng:

- HTML ban đầu nên có **tên tác vụ, hướng dẫn, nguồn trợ giúp và form** để người dùng nhập mã đơn.
- Server có thể xử lý form và trả trang kết quả mới khi đủ dữ liệu.
- Nếu thêm tính năng cập nhật tức thời, script có thể gọi API nhưng cần xử lý loading/error.
- Không hiển thị thông báo “Đã xác nhận thành công” trước khi server thực sự trả kết quả đáng tin cậy.

**Không bịa thông tin đang tải.** Nếu chưa biết trạng thái thật, nói rõ “Chưa có dữ liệu mới” và cung cấp đường để người dùng thử lại.

## 10. HTML phải giữ chức năng khi CSS không tải

CSS giúp trình bày đẹp hơn nhưng không nên là nơi duy nhất biểu diễn ý nghĩa.

Ví dụ chỉ dùng CSS để thể hiện trường bắt buộc:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email">
```

```css
label::after {
  content: " *";
  color: red;
}
```

Cách này không thực sự khai báo ràng buộc bắt buộc, có thể thiếu giải thích bằng chữ và bị mất dấu hiệu khi CSS không tải.

Thay bằng:

```html
<label for="email">Email liên hệ (bắt buộc)</label>
<input id="email" name="email" type="email" required>
```

Sau đó CSS có thể bổ sung chỉ báo trực quan, nhưng thông tin **bắt buộc** và native validation đã có trong HTML.

### Không ẩn nội dung chờ JavaScript báo đã sẵn sàng

Tránh:

```css
/* Dễ dẫn tới trang trắng nếu script không chạy */
body:not(.js-ready) main {
  display: none;
}
```

Nếu module lỗi trước khi thêm class `js-ready`, toàn bộ `main` sẽ bị ẩn.

Hãy để nội dung cốt lõi **hiển thị mặc định**. Khi một widget tùy chỉnh đã được khởi tạo an toàn, script mới thêm class hoặc attribute cần thiết cho **riêng widget ấy**.

### Focus cũng cần hoạt động khi CSS tải chậm

Nếu dùng CSS tùy chỉnh:

```css
a:focus-visible,
button:focus-visible,
input:focus-visible,
textarea:focus-visible,
summary:focus-visible {
  outline: 3px solid #005fcc;
  outline-offset: 3px;
}
```

Đừng xóa `outline` toàn cục mà không thay bằng dấu focus đủ rõ. Khi CSS không tải, nhiều điều khiển native vẫn có dấu focus mặc định của trình duyệt.

## 11. Ảnh bị lỗi: nội dung quan trọng không nên biến mất

Một ảnh có ý nghĩa cần có văn bản thay thế **phù hợp ngữ cảnh**:

```html
<figure>
  <img
    src="/images/so-do-dom.webp"
    alt="Cây DOM gồm html, head và body; dưới body có h1 và p"
    width="900"
    height="500">
  <figcaption>
    Sơ đồ minh họa quan hệ cha con trong một tài liệu HTML.
  </figcaption>
</figure>
```

Nếu ảnh lỗi, người dùng vẫn có thể nhận thông tin tương đương theo cách trình duyệt và công nghệ hỗ trợ cung cấp từ `alt`. Trong nhiều trường hợp, nội dung có ý nghĩa hơn một câu “ảnh không tải được”.

### Khi hình chứa nhiều dữ liệu?

Một biểu đồ nhiều giá trị không thể được mô tả đầy đủ chỉ bằng `alt="Biểu đồ"`. Hãy cung cấp dữ liệu quan trọng trong **văn bản hoặc bảng HTML**:

```html
<figure>
  <img
    src="/images/tien-do.webp"
    alt="Biểu đồ tiến độ học theo từng tuần; dữ liệu chi tiết ở bảng dưới"
    width="800"
    height="400">
  <figcaption>Tiến độ hoàn thành bài học trong ba tuần.</figcaption>
</figure>

<table>
  <caption>Số bài hoàn thành theo tuần</caption>
  <thead>
    <tr>
      <th scope="col">Tuần</th>
      <th scope="col">Bài hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">1</th><td>4</td></tr>
    <tr><th scope="row">2</th><td>7</td></tr>
    <tr><th scope="row">3</th><td>10</td></tr>
  </tbody>
</table>
```

Nhờ vậy người học vẫn nhận được **4, 7 và 10 bài** ngay cả khi tệp hình ảnh không tới được, đồng thời có cấu trúc bảng cho trình đọc màn hình.

### Ảnh trang trí

Với ảnh **thuần trang trí**, `alt=""` là lựa chọn phù hợp trong nhiều trường hợp:

```html
<img src="/images/hoa-van.webp"
     alt=""
     width="600"
     height="120">
```

Không biến thông tin thiết yếu thành ảnh nền CSS chỉ vì dễ đặt vị trí. Ảnh nền không có `alt` HTML trực tiếp; nếu nội dung quan trọng chỉ có trong ảnh nền, người dùng có thể bị mất ý nghĩa.

## 12. Audio và video: cung cấp phương án đọc nội dung

Khi một video chứa lời giải thích quan trọng, người dùng không nên bắt buộc phải tải và phát video để hiểu toàn bộ bài.

```html
<section aria-labelledby="video-title">
  <h2 id="video-title">Cách kiểm tra mã HTML</h2>

  <video controls preload="metadata" width="640">
    <source src="/media/kiem-tra-html.webm" type="video/webm">
    <track
      kind="captions"
      src="/media/kiem-tra-html.vi.vtt"
      srclang="vi"
      label="Phụ đề tiếng Việt">
    Trình duyệt không hỗ trợ video HTML.
  </video>

  <h3>Tóm tắt nội dung video</h3>
  <ol>
    <li>Mở trang trong trình duyệt.</li>
    <li>Dùng DevTools để xem cấu trúc DOM.</li>
    <li>Đối chiếu các phần tử với mã HTML nguồn.</li>
  </ol>
</section>
```

Trong sản phẩm, tệp phụ đề phải **thực sự tồn tại và phản ánh nội dung video**. Với nội dung học thuật quan trọng, cân nhắc **bản transcript đầy đủ**, mô tả hình ảnh thiết yếu và các nhu cầu tiếp cận tương ứng. Đoạn tóm tắt trên không thay thế một transcript chi tiết cho mọi tình huống.

### Một giới hạn cần nhìn nhận

HTML có thể cung cấp tóm tắt và transcript, nhưng **không tự thay thế** trải nghiệm nghe/nhìn trong mọi nội dung. Mục tiêu là giữ **thông tin và tác vụ thiết yếu** có một đường tiếp cận khác, không phải khẳng định mọi phương tiện trở nên tương đương tuyệt đối chỉ bằng một đoạn `alt` hoặc `p`.

## 13. Biểu mẫu HTML là ví dụ điển hình của baseline

Một biểu mẫu có thể sử dụng được mà không cần JavaScript:

```html
<form action="/phan-hoi" method="post">
  <label for="ho-ten">Họ tên (bắt buộc)</label>
  <input id="ho-ten" name="ho-ten" required>

  <label for="noi-dung">Nội dung phản hồi (bắt buộc)</label>
  <textarea
    id="noi-dung"
    name="noi-dung"
    rows="5"
    required></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

Trình duyệt cung cấp:

- Cơ chế focus và thao tác bàn phím cho input, textarea và button.
- Kết nối nhãn thông qua `for` và `id`.
- Native constraint validation cho `required` trên loại điều khiển hỗ trợ.
- Xây dựng dữ liệu biểu mẫu dựa vào các điều khiển có `name`.
- Gửi yêu cầu theo `action` và `method` tương ứng.

Nhưng **HTML không tự tạo máy chủ xử lý**. Endpoint `/phan-hoi` là URL minh họa. Để hoàn tất tác vụ gửi, backend phải tồn tại, kiểm tra dữ liệu, quyền truy cập và các biện pháp bảo vệ tương ứng.

### Tại sao đây là tiến bộ so với form chỉ có JavaScript?

Một mẫu dễ hỏng:

```html
<div id="form-root"></div>
<script src="/js/build-form.js"></script>
```

Nếu `build-form.js` không tải, người dùng không có ô nhập, nhãn hoặc nút gửi.

**Cách nên dùng:** đặt form native trong HTML, sau đó script có thể thêm thông báo độ dài, kiểm tra hỗ trợ hoặc trải nghiệm gửi không tải lại trang. Đừng biến script thành điều kiện để xuất hiện **trường nhập chính**.

## 14. Server-side validation là một phần của trang chịu lỗi

Ngay cả khi JavaScript có kiểm tra tức thời, **máy chủ vẫn phải xác minh dữ liệu**. Người dùng có thể tắt JavaScript, tự gửi HTTP request hoặc gặp lỗi mạng đúng lúc gửi form.

Một luồng HTML-first phù hợp:

```text
GET /phan-hoi
    |
    v
Server trả HTML có form
    |
    v
Người dùng nhập thông tin
    |
    v
POST /phan-hoi
    |
    +-- Dữ liệu sai -> Trả trang HTML có lỗi + giá trị có thể giữ
    |
    +-- Dữ liệu đúng -> Lưu trên server theo quy tắc nghiệp vụ
                         |
                         v
                      Trang xác nhận / redirect phù hợp
```

Đoạn sau minh họa **HTML do server render sau khi phát hiện lỗi**:

```html
<main>
  <h1>Gửi phản hồi</h1>
  <section aria-labelledby="tong-hop-loi">
    <h2 id="tong-hop-loi">Chưa thể gửi phản hồi</h2>
    <p>Vui lòng kiểm tra lỗi sau:</p>
    <ul>
      <li><a href="#noi-dung">Nội dung phản hồi đang để trống.</a></li>
    </ul>
  </section>

  <form action="/phan-hoi" method="post">
    <label for="ho-ten">Họ tên (bắt buộc)</label>
    <input id="ho-ten"
           name="ho-ten"
           value="Lan"
           required>

    <label for="noi-dung">Nội dung phản hồi (bắt buộc)</label>
    <p id="loi-noi-dung">Lỗi: Vui lòng nhập nội dung phản hồi.</p>
    <textarea
      id="noi-dung"
      name="noi-dung"
      required
      aria-invalid="true"
      aria-describedby="loi-noi-dung"></textarea>

    <button type="submit">Gửi phản hồi</button>
  </form>
</main>
```

Trong ví dụ:

- Phần tổng hợp lỗi có liên kết tới trường bị lỗi.
- Lỗi xuất hiện bằng chữ, không chỉ bằng màu.
- `aria-invalid="true"` được đặt **khi server đã xác định lỗi**.
- Trường hợp hợp lệ nên **không giữ thông báo lỗi và trạng thái aria-invalid cũ**.
- Họ tên được giữ lại để tránh buộc nhập lại dữ liệu không nhạy cảm; server phải **escape dữ liệu khi xuất HTML**.

### Cần kiểm thử đúng luồng lỗi thực tế

Form có `required` native thường chặn gửi rỗng **trước khi request lên server**. Để thử trang lỗi phía server, hãy dùng dữ liệu vượt quy tắc nghiệp vụ, gửi request ngoài trình duyệt hoặc thiết kế một trường hợp kiểm tra khác mà native validation chưa phát hiện. Không nên dùng một ảnh chụp “trang lỗi” giả để khẳng định server validation đã được triển khai.

### Bảo mật dữ liệu và nội dung phản hồi

Trang chịu lỗi không đồng nghĩa vô hiệu hóa bảo vệ:

- Xác minh dữ liệu, quyền và giới hạn tại máy chủ.
- Bảo vệ thao tác thay đổi trạng thái trước CSRF trong những ngữ cảnh có rủi ro.
- Escape nội dung do người dùng nhập theo đúng ngữ cảnh khi đưa vào HTML.
- Không tự điền lại mật khẩu, file input hoặc dữ liệu nhạy cảm trong phản hồi lỗi.
- Không lưu dữ liệu nhạy cảm vào URL/query string chỉ để form “hoạt động khi không có JS”.
- Không khẳng định “đã gửi thành công” trước khi server xác nhận thật.

## 15. `noscript` là thông báo hỗ trợ, không phải giải pháp duy nhất

Một đoạn `noscript` hợp lý:

```html
<noscript>
  <p>
    JavaScript hiện không hoạt động. Bạn vẫn có thể đọc
    bài học và gửi biểu mẫu HTML cơ bản.
  </p>
</noscript>
```

Nhưng `noscript` có giới hạn rõ ràng:

- Nếu scripting bị tắt hoặc không hoạt động theo điều kiện tương ứng, nội dung `noscript` có thể được hiển thị.
- Nếu JavaScript **vẫn được bật** nhưng tệp `app.js` trả 404, hàm khởi tạo throw lỗi, hoặc một dependency bị chặn bởi CSP, **`noscript` không tự động trở thành thông báo lỗi cho mọi trường hợp đó**.

Vì vậy mẫu sau vẫn dễ hỏng:

```html
<main id="app"></main>
<noscript>Hãy bật JavaScript để xem bài học.</noscript>
```

Người dùng có script bật nhưng app thất bại có thể thấy `main` rỗng và không thấy thông báo `noscript`. Trang nên có **nội dung chính ngay trong `main`**, còn `noscript` chỉ bổ sung hướng dẫn phù hợp.

### Có cần `nomodule` không?

`nomodule` giúp phục vụ classic script cho một số môi trường không hỗ trợ ES modules. Nó **không phải phương án tự động chạy khi module 404 hoặc gặp lỗi cú pháp** trong trình duyệt đã hỗ trợ modules.

Đừng lấy `nomodule` hoặc `noscript` để thay nguyên tắc **HTML-first**.

## 16. Khi script lỗi giữa chừng, đừng xóa baseline trước khi sẵn sàng

Một phản mẫu:

```js
const main = document.querySelector("main");
main.replaceChildren();

// Nếu fetch lỗi sau đây, main đã trống.
const response = await fetch("/api/bai-hoc");
const lesson = await response.json();
// Sau đó mới tạo DOM từ lesson.
```

Ngay cả khi HTML ban đầu có nội dung, đoạn script trên **xóa hết trước khi biết có dữ liệu thay thế**. Nếu request bị từ chối hoặc sai nội dung, người dùng mất bài học.

### Mẫu an toàn hơn: cập nhật phần phụ sau khi thành công

```html
<article id="bai-hoc">
  <h1>HTML đúng ngữ nghĩa</h1>
  <p>Nội dung bài học đã có sẵn.</p>
  <a href="/bai-hoc/tiep-theo">Bài tiếp theo</a>
</article>

<section aria-labelledby="tieu-de-goi-y">
  <h2 id="tieu-de-goi-y">Gợi ý mở rộng</h2>
  <p id="goi-y">Chưa có gợi ý mới. Bạn vẫn đọc được bài học.</p>
</section>
```

```js
const output = document.querySelector("#goi-y");

try {
  const response = await fetch("/api/goi-y");
  if (!response.ok) {
    throw new Error("Không tải được gợi ý");
  }

  const data = await response.json();
  if (typeof data.message === "string") {
    output.textContent = data.message;
  }
} catch (error) {
  console.warn(error);
  // Giữ nguyên thông báo dự phòng trong HTML.
}
```

Trong mẫu này, việc tải gợi ý thất bại **không xóa bài học**. Thông điệp dự phòng cũng không giả vờ rằng dữ liệu mới đã có.

**Giới hạn cần hiểu:** nếu API chứa toàn bộ nội dung bài học chỉ có trong JS, giữ một đoạn “đang tải” sẽ không tạo được nội dung đó. Muốn nội dung bài học đọc được từ HTML ban đầu, phải đưa **nội dung thực** hoặc một nguồn tương đương có ích vào phản hồi HTML.

## 17. Tránh trạng thái tải che kín toàn bộ trang

Một số ứng dụng tạo overlay:

```html
<div class="loading">Đang tải...</div>
<main hidden>
  <h1>Học HTML</h1>
  <p>Nội dung chính của bài học.</p>
</main>
```

và định bỏ `hidden` khi JavaScript báo sẵn sàng. Nếu script lỗi, phần nội dung chính **có sẵn trong HTML nhưng vẫn bị ẩn**.

Một thiết kế chịu lỗi tốt hơn:

```html
<main>
  <h1>Học HTML</h1>
  <p>Nội dung chính của bài học.</p>
</main>

<aside aria-labelledby="nang-cap">
  <h2 id="nang-cap">Tính năng bổ sung</h2>
  <p>
    Bộ lọc nhanh sẽ xuất hiện khi tải xong.
    Danh sách bài học vẫn có thể xem bên dưới.
  </p>
</aside>
```

Lúc đó không có lý do để giấu `main`. Có thể đặt trạng thái tải cho **khu vực phụ** nhưng không buộc nội dung chính chờ thành công của một widget không thiết yếu.

### Skeleton có thay thế nội dung không?

Một skeleton có thể giảm cảm giác đột ngột trong một giao diện thực sự cần dữ liệu, nhưng nó **không phải nội dung có nghĩa**. Để nó tồn tại vô thời hạn khi request lỗi là một trạng thái hỏng. Hãy cung cấp văn bản mô tả, một đường thử lại khi phù hợp và nội dung/điều hướng vẫn có thể sử dụng.

## 18. Thời điểm tải ảnh, CSS và JavaScript: ưu tiên thứ có ích cho người dùng

Trình duyệt phải tải nhiều loại tài nguyên:

```text
HTML phản hồi
   |
   +-- Parser dựng DOM
   |
   +-- CSS có thể ảnh hưởng render/layout
   |
   +-- Ảnh được phát hiện và tải
   |
   +-- Script có thể tải phụ thuộc, thực thi và sửa DOM
```

**Nội dung có trong HTML** không có nghĩa nó chắc chắn được vẽ trước mọi tài nguyên: stylesheet có thể ảnh hưởng render; script chặn parser có thể trì hoãn; ảnh lớn có thể đến sau. Nhưng việc đưa nội dung vào HTML giúp **giảm sự phụ thuộc bắt buộc vào khâu dựng DOM bằng script**.

### Lựa chọn hợp lý cho các loại tài nguyên

| Tài nguyên | Baseline chịu lỗi | Cải tiến có thể cân nhắc |
| --- | --- | --- |
| CSS | Markup đọc được, thứ tự nội dung đúng ngay cả khi stylesheet không đến. | Tối ưu CSS quan trọng, tránh ẩn nội dung chờ JS. |
| JavaScript | Nội dung, liên kết, form cơ bản tồn tại trong HTML. | Dùng `type="module"`/`defer` đúng mục đích, tách tính năng phụ. |
| Ảnh nội dung | `img src`, `alt`, kích thước, văn bản giải thích khi cần. | `srcset`/`sizes`, ưu tiên ảnh chính, lazy ảnh phụ. |
| Font | Văn bản dùng được với font dự phòng. | Tải font đúng cách, tránh giấu chữ vô hạn chờ font. |
| Video/audio | Tóm tắt/transcript/caption phù hợp nếu nội dung thiết yếu. | Tối ưu nguồn và cách tải media. |
| API bổ sung | Thông điệp dự phòng có nghĩa, không xóa nội dung đã có. | Tải động, xử lý retry/error và cập nhật vùng cụ thể. |

**Không thêm preload hoặc `fetchpriority="high"` cho mọi tài nguyên**: việc cạnh tranh băng thông có thể trì hoãn chính nội dung quan trọng nhất. Đo hiệu quả thực tế thay vì chọn tối ưu theo cảm tính.

## 19. Ví dụ HTML hoàn chỉnh: bài học có thể đọc trước khi script chạy

Trang mẫu dưới đây có đủ một bài học ngắn, mục lục liên kết nội trang, ví dụ code, bảng, ảnh có văn bản thay thế, phần hướng dẫn mở/đóng native và biểu mẫu phản hồi. JavaScript **chỉ nâng cấp một bộ đếm ký tự**; script lỗi không làm mất nội dung chính.

**Giả định triển khai:** URL `/bai-hoc` và `/phan-hoi` cần được máy chủ xử lý để điều hướng/gửi thật; tệp `/images/cay-dom.webp` là ảnh minh họa tùy chọn. Nếu chạy file HTML đơn lẻ mà chưa có backend, người dùng vẫn đọc được và dùng phần tử native, nhưng thao tác gửi form **chưa thể hoàn tất tại máy chủ**.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Học HTML ngữ nghĩa và cách làm trang chịu lỗi.">
  <title>Trang chịu lỗi — Bài học HTML</title>

  <style>
    * {
      box-sizing: border-box;
    }

    body {
      max-width: 56rem;
      margin: 0 auto;
      padding: 1rem;
      color: #222;
      background: #fff;
      font: 1rem/1.65 system-ui, sans-serif;
    }

    .skip-link {
      display: inline-block;
      margin-bottom: 1rem;
    }

    nav ul {
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      padding-left: 1.2rem;
    }

    img {
      display: block;
      max-width: 100%;
      height: auto;
    }

    figure {
      margin: 1.5rem 0;
    }

    figcaption {
      margin-top: 0.5rem;
    }

    table {
      width: 100%;
      border-collapse: collapse;
    }

    th, td {
      padding: 0.5rem;
      border: 1px solid #777;
      text-align: left;
    }

    pre {
      overflow-x: auto;
      padding: 1rem;
      background: #f2f2f2;
    }

    label {
      display: block;
      margin-block: 0.75rem 0.3rem;
    }

    textarea {
      display: block;
      width: 100%;
      max-width: 100%;
      min-height: 7rem;
      font: inherit;
    }

    button {
      margin-top: 1rem;
      padding: 0.65rem 1rem;
      font: inherit;
    }

    a:focus-visible,
    button:focus-visible,
    textarea:focus-visible,
    summary:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a class="skip-link" href="#noi-dung-chinh">
    Chuyển đến nội dung chính
  </a>

  <header>
    <p>Học HTML</p>
    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/bai-hoc">Các bài học</a></li>
        <li><a href="#vi-du">Ví dụ</a></li>
        <li><a href="#phan-hoi">Phản hồi</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung-chinh">
    <article>
      <h1>HTML có ngữ nghĩa và khả năng chịu lỗi</h1>
      <p>
        Trang này có nội dung cốt lõi trong phản hồi HTML.
        JavaScript chỉ bổ sung bộ đếm cho ô phản hồi.
      </p>

      <section aria-labelledby="kien-thuc-title">
        <h2 id="kien-thuc-title">Kiến thức chính</h2>
        <p>
          Trình duyệt phân tích HTML để tạo DOM.
          Các phần tử như h1, p, a và form có ý nghĩa
          và hành vi ngay cả khi JavaScript không tải.
        </p>

        <figure>
          <img
            src="/images/cay-dom.webp"
            width="900"
            height="500"
            alt="Cây DOM với html ở gốc; head và body là hai nhánh">
          <figcaption>
            Sơ đồ minh họa cấu trúc tài liệu;
            thông tin quan trọng được giải thích thêm bằng chữ.
          </figcaption>
        </figure>
      </section>

      <section id="vi-du" aria-labelledby="vi-du-title">
        <h2 id="vi-du-title">Ví dụ HTML</h2>
        <p>
          Nội dung có thể được tổ chức bằng tiêu đề
          và đoạn văn mà không cần script tạo chúng.
        </p>

        <pre><code>&lt;main&gt;
  &lt;h1&gt;Học HTML&lt;/h1&gt;
  &lt;p&gt;Một trang có ngữ nghĩa.&lt;/p&gt;
&lt;/main&gt;</code></pre>

        <table>
          <caption>Vai trò của một số phần tử HTML</caption>
          <thead>
            <tr>
              <th scope="col">Phần tử</th>
              <th scope="col">Công dụng</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">h1</th>
              <td>Tiêu đề chính của nội dung</td>
            </tr>
            <tr>
              <th scope="row">a</th>
              <td>Liên kết điều hướng có href</td>
            </tr>
            <tr>
              <th scope="row">form</th>
              <td>Nhóm các điều khiển gửi dữ liệu</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section aria-labelledby="thu-them-title">
        <h2 id="thu-them-title">Thử thêm</h2>
        <details>
          <summary>Vì sao phải có nội dung từ HTML ban đầu?</summary>
          <p>
            Vì script có thể tải chậm, bị chặn hoặc gặp lỗi.
            Khi ấy tiêu đề, văn bản và liên kết gốc
            vẫn có thể đọc và sử dụng.
          </p>
        </details>
      </section>
    </article>

    <section id="phan-hoi" aria-labelledby="phan-hoi-title">
      <h2 id="phan-hoi-title">Phản hồi bài học</h2>
      <p>
        Biểu mẫu này dùng cơ chế gửi HTML.
        Máy chủ cần xử lý URL /phan-hoi để lưu thật.
      </p>

      <form action="/phan-hoi" method="post">
        <label for="noi-dung-phan-hoi">
          Nội dung phản hồi (bắt buộc)
        </label>
        <p id="huong-dan">
          Nhập tối đa 200 đơn vị độ dài.
        </p>
        <textarea
          id="noi-dung-phan-hoi"
          name="noi-dung"
          rows="5"
          required
          maxlength="200"
          aria-describedby="huong-dan"></textarea>

        <p id="bo-dem" hidden></p>

        <button type="submit">Gửi phản hồi</button>
      </form>
    </section>
  </main>

  <footer>
    <p>
      Nội dung của trang vẫn có thể đọc
      khi script bổ sung không chạy.
    </p>
  </footer>

  <script type="module">
    const textarea = document.querySelector("#noi-dung-phan-hoi");
    const counter = document.querySelector("#bo-dem");

    if (textarea && counter) {
      function renderCounter() {
        const remaining = textarea.maxLength - textarea.value.length;
        counter.textContent =
          "Còn " + Math.max(0, remaining) + " đơn vị độ dài.";
      }

      textarea.addEventListener("input", renderCounter);
      renderCounter();
      counter.hidden = false;
    }
  </script>
</body>
</html>
```

### Khi JavaScript bị tắt

- Tiêu đề, các đoạn văn, bảng và ví dụ code vẫn tồn tại.
- Liên kết nội trang `href="#vi-du"` và `href="#phan-hoi"` vẫn đưa đến vị trí tương ứng.
- `details/summary` vẫn có thể mở phần giải thích.
- Textarea có nhãn và `maxlength`, `required` native.
- Nút submit vẫn có thể gửi yêu cầu nếu máy chủ có endpoint.
- Đoạn `#bo-dem` bị ẩn vì tính năng **đếm số đơn vị độ dài** phụ thuộc JavaScript.

### Khi CSS không tải

Trình duyệt vẫn hiển thị cấu trúc tài liệu theo cách mặc định. `h1`, `h2`, bảng, liên kết, form và đoạn mã có ngữ nghĩa. Điều đó không có nghĩa giao diện mặc định đẹp như thiết kế, nhưng **người dùng vẫn có thể nắm nội dung và thứ tự thao tác**.

### Khi ảnh lỗi

Ảnh sơ đồ có `alt` giải thích quan hệ gốc/nhánh, trong khi đoạn văn bên cạnh vẫn mô tả các phần tử HTML. Trang không dựa vào việc ảnh xuất hiện để người học hiểu rằng trình duyệt dựng DOM từ markup.

### Khi thiếu máy chủ `/phan-hoi`

Người dùng có thể nhập và yêu cầu gửi nhưng server không có endpoint sẽ không hoàn tất việc xử lý. Đây là giới hạn của **bài demo không có backend**. Không nên nói “form hoạt động hoàn chỉnh không có JavaScript” nếu không có đường xử lý ở server.

### Ghi chú về bộ đếm

`textarea.value.length` đo số **UTF-16 code units** của chuỗi JavaScript, không đồng nghĩa hoàn toàn với số ký tự người dùng nhìn thấy (ví dụ một số emoji có nhiều đơn vị). Vì vậy ví dụ dùng cụm **đơn vị độ dài**, không khẳng định bộ đếm là số ký tự trực quan tuyệt đối.

## 20. Một tình huống khác: điều khiển chỉ có JS nên hiển thị thế nào?

Không phải tính năng nào cũng có tương đương HTML native. Ví dụ một trình chỉnh sửa mã có chạy thử trực tiếp có thể cần JavaScript.

**Không nên** hiển thị nút trông như hoạt động nhưng không có listener:

```html
<button type="button" id="chay-ma">
  Chạy thử mã
</button>
```

Nếu toàn bộ chức năng chạy mã phụ thuộc vào module, khi module lỗi nút vẫn nhận click nhưng không làm gì.

**Giải pháp baseline trung thực:**

```html
<section aria-labelledby="thu-ma">
  <h2 id="thu-ma">Thực hành mã HTML</h2>
  <p>
    Bạn có thể đọc đoạn mã bên dưới.
    Chức năng chạy trực tiếp cần JavaScript.
  </p>
  <pre><code>&lt;p&gt;Xin chào!&lt;/p&gt;</code></pre>
  <button type="button" id="chay-ma" disabled>
    Chạy thử trong trang
  </button>
  <p id="trang-thai-ma">
    Trình chạy mã chưa sẵn sàng.
  </p>
</section>
```

Khi module thực sự đã được tải, gắn handler và khởi tạo thành công, hãy mới bỏ `disabled`:

```js
const runButton = document.querySelector("#chay-ma");
const status = document.querySelector("#trang-thai-ma");

if (runButton && status) {
  function runExample() {
    status.textContent = "Đã khởi chạy ví dụ.";
    // Trong sản phẩm thực, cần triển khai sandbox an toàn.
  }

  runButton.addEventListener("click", runExample);
  runButton.disabled = false;
  status.textContent = "Trình chạy mã đã sẵn sàng.";
}
```

Đây là ví dụ **chỉ thông báo trạng thái**: chưa xây môi trường thực thi mã an toàn. Không đưa HTML/JavaScript không tin cậy vào trang chính rồi dùng `innerHTML` như một cách “chạy thử” tùy tiện.

**Nguyên tắc:** tính năng phụ chỉ có JS có thể disabled trước khi khởi tạo, nhưng nội dung cốt lõi và đường học tiếp theo **không nên cùng bị khóa**.

## 21. Điều hướng và tìm kiếm: form GET là một baseline hữu ích

Tìm kiếm tức thời bằng JavaScript có thể tiện lợi, nhưng một **form GET** gửi truy vấn tới máy chủ cung cấp đường hoạt động khi script không tải:

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="q">Tìm bài học</label>
  <input id="q"
         name="q"
         type="search"
         required>
  <button type="submit">Tìm kiếm</button>
</form>
```

Khi người dùng nhập “DOM”, trình duyệt có thể điều hướng đến URL dạng:

```text
/tim-kiem?q=DOM
```

Máy chủ phải cung cấp trang kết quả và xử lý truy vấn đúng cách. Khi có JS, bạn có thể nâng cấp thành gợi ý tức thời nhưng vẫn giữ form GET làm đường dự phòng.

### Kết quả tìm kiếm nên có trong HTML phản hồi

Một trang kết quả mẫu:

```html
<main>
  <h1>Kết quả tìm kiếm cho “DOM”</h1>
  <p>Tìm thấy 2 bài học.</p>
  <ol>
    <li>
      <a href="/bai-hoc/dom">Tìm hiểu DOM</a>
      <p>Phân biệt HTML nguồn và cây DOM.</p>
    </li>
    <li>
      <a href="/bai-hoc/phan-tich">HTML parser</a>
      <p>Cách trình duyệt tạo cây từ HTML.</p>
    </li>
  </ol>
</main>
```

Nếu script lọc tức thời thất bại, trang kết quả do server trả vẫn có tiêu đề, số kết quả và các liên kết riêng. Không biến một tính năng “tìm nhanh” thành con đường duy nhất để truy cập bài học.

## 22. Kiểm thử thực tế: chặn từng loại tài nguyên

Để kiểm tra trang chịu lỗi, không chỉ cần một screenshot sau khi mọi thứ tải xong. Hãy tạo những tình huống mà từng phần có thể không sẵn sàng.

### Kiểm tra bằng DevTools

1. **View Page Source:** xác nhận có `h1`, nội dung chính, liên kết có `href`, form có nhãn ngay trong phản hồi.
2. **Elements:** quan sát DOM sau khi trang chạy; phân biệt nút do parser tạo và nút do JavaScript thêm.
3. **Network:** dùng chặn request hoặc điều kiện phù hợp để thử thiếu file JS.
4. **Disable JavaScript:** tải lại, không chỉ tắt JS khi trang đã được dựng xong.
5. **Chặn stylesheet:** xem thứ tự đọc, liên kết và form còn hợp lý không.
6. **Chặn ảnh:** kiểm tra alt và những giải thích thay thế có đủ ý nghĩa không.
7. **Thử request API thất bại:** nội dung chính có còn không; thông báo có khẳng định sai trạng thái không?
8. **Giảm tốc độ mạng/CPU:** kiểm tra trang có nội dung đọc được trước khi các module phụ hoàn thành.
9. **Chỉ dùng bàn phím:** Tab, Shift+Tab, Enter, Space hoạt động ở các điều khiển phù hợp không?
10. **Kiểm tra trên màn hình nhỏ:** nội dung có tràn, bị ẩn hoặc che nút quan trọng không?
11. **Dùng trình đọc màn hình nếu có điều kiện:** tiêu đề, liên kết, nhãn, bảng và lỗi có được công bố đúng?
12. **Thử đường gửi thật:** server có nhận form và trả kết quả hoặc trang lỗi tương ứng không?

### Không nhầm chế độ lỗi

| Tình huống | `noscript` tự hiển thị? | Cần kiểm tra |
| --- | --- | --- |
| JavaScript bị tắt trước khi tải trang | Thường có theo điều kiện rendering tương ứng | Nội dung gốc, liên kết, form, chi tiết. |
| JavaScript vẫn bật, file module 404 | Không tự động chỉ vì 404 | Trang gốc có bị xóa hoặc ẩn không? |
| JavaScript có lỗi cú pháp | Không tự động | Các phần HTML thiết yếu còn trong DOM không? |
| API phụ trả 500 | Không tự động | Vùng nâng cấp có giữ fallback và thông báo chính xác không? |
| CSS thất bại | Không liên quan trực tiếp | DOM order và ngữ nghĩa có đủ dùng không? |
| Ảnh thất bại | Không liên quan trực tiếp | Alt, mô tả và văn bản còn đủ thông tin không? |
| Backend form không tồn tại | Không liên quan trực tiếp | Người dùng có biết gửi thất bại, không bị báo thành công giả không? |

**Thử khi đã tải xong rồi mới tắt JS không tương đương tải lại từ đầu trong trạng thái không có JS.** Một ứng dụng có thể đã dựng DOM rồi; phải reload để biết HTML ban đầu thực sự cung cấp gì.

## 23. Checklist đánh giá một trang HTML-first

### Nội dung và ngữ nghĩa

- [ ] HTML phản hồi có `title` và `h1` mô tả đúng trang.
- [ ] Nội dung chính không nằm duy nhất trong script, `template` chưa clone hoặc `div` rỗng.
- [ ] Heading, đoạn, danh sách và bảng được dùng theo ý nghĩa.
- [ ] Thứ tự đọc trong DOM hợp lý khi tắt CSS.
- [ ] Thông tin quan trọng không chỉ có trong ảnh, màu sắc hoặc vị trí.
- [ ] Ảnh có alt phù hợp; bảng dữ liệu có header và caption khi cần.

### Tương tác cơ bản

- [ ] Điều hướng là liên kết `href` thật.
- [ ] Form có `action`, `method`, `name`, nhãn và nút submit phù hợp.
- [ ] Backend xử lý và xác minh form; có trang thành công hoặc lỗi dùng được không cần JS.
- [ ] Nội dung bổ sung đơn giản dùng `details/summary` khi phù hợp.
- [ ] Tính năng chỉ có JS không xuất hiện như điều khiển hoạt động trước khi khởi tạo.
- [ ] Không có bẫy focus hoặc điều khiển chỉ dùng được bằng chuột.

### Chịu lỗi và nâng cấp

- [ ] Script lỗi không làm `main` bị xóa hoặc ẩn vĩnh viễn.
- [ ] CSS lỗi không khiến mất thông tin bắt buộc.
- [ ] Ảnh/video lỗi không làm mất toàn bộ kiến thức thiết yếu.
- [ ] API phụ lỗi không xóa nội dung đã có.
- [ ] Nội dung báo tải/lỗi dùng chữ rõ ràng và không khẳng định thành công giả.
- [ ] Không xóa giá trị người dùng đã nhập khi script tải muộn.
- [ ] Đã thử bằng Network/Performance trong điều kiện mạng chậm và chặn tài nguyên.
- [ ] Đã thử lại sau khi **tắt JavaScript và reload**.

## 24. Các phản mẫu thường gặp

| Phản mẫu | Vì sao không chịu lỗi? | Hướng thay thế |
| --- | --- | --- |
| `<main id="app"></main>` là toàn bộ nội dung | JS lỗi khiến trang trống. | Render nội dung/điều hướng cơ bản vào HTML. |
| Chỉ hiển thị skeleton cho tới hydration | Có thể chờ vĩnh viễn nếu module lỗi. | Giữ phần đọc được trong HTML, skeleton cho vùng phụ thật sự cần. |
| CSS `body:not(.ready) main {display:none}` | Script lỗi khiến nội dung bị ẩn. | Hiển thị nội dung chính mặc định. |
| Dùng `onclick` trên `div` để điều hướng | Không có URL native, phụ thuộc JS. | Dùng `<a href>`. |
| Nút Gửi là `button type=button` chỉ có JS | Không gửi khi script lỗi. | `form action method` và `button type=submit` nếu có backend. |
| Input không có label, chỉ có placeholder | Thiếu tên ổn định và thông tin khi giá trị thay đổi. | Dùng `label for` và hướng dẫn nhìn thấy. |
| Chỉ tô viền đỏ để báo lỗi | CSS lỗi hoặc không nhận biết màu sẽ mất thông tin. | Lỗi bằng chữ, liên kết trường và trạng thái phù hợp. |
| Tất cả nội dung trong một ảnh nền | Không có văn bản truy cập được tương ứng. | Văn bản HTML, img alt và mô tả đầy đủ khi cần. |
| Tất cả thông tin chỉ có trong video | Video lỗi khiến người dùng mất kiến thức. | Phụ đề, transcript và tóm tắt phù hợp. |
| Script xóa nội dung trước khi fetch | API lỗi để lại trang trống. | Giữ baseline, chỉ cập nhật vùng phụ sau thành công. |
| `noscript` được coi là fallback cho lỗi module | JS vẫn bật nên `noscript` không tự xuất hiện. | HTML cốt lõi luôn có sẵn, xử lý lỗi JS riêng. |
| Biểu mẫu không có endpoint xử lý | HTML chỉ tạo yêu cầu, không tự lưu dữ liệu. | Triển khai backend hoặc nêu rõ chưa thể gửi. |
| Thông báo “Đã lưu” ngay khi click | Request có thể thất bại. | Đợi xác nhận server và xử lý lỗi. |
| `innerHTML` chứa dữ liệu không tin cậy | Có thể diễn giải chuỗi thành markup nguy hiểm. | Dùng `textContent` hoặc escape/sanitize đúng ngữ cảnh. |

## 25. Một ca cải tiến: từ trang rỗng sang trang hữu ích

### Phiên bản ban đầu

```html
<main id="app"></main>
<script type="module" src="/js/lesson-app.js"></script>
```

```js
// lesson-app.js
const response = await fetch("/api/lesson");
const data = await response.json();

document.querySelector("#app").innerHTML = data.html;
```

Phiên bản này có nhiều vấn đề:

1. Người dùng không có nội dung bài học trước khi module và API hoàn thành.
2. Khi `fetch()` thất bại, `main` có thể vẫn rỗng.
3. `response.ok` không được kiểm tra; một số phản hồi HTTP lỗi vẫn tạo Response hợp lệ để `fetch()` resolve.
4. `innerHTML` có thể nguy hiểm nếu `data.html` là chuỗi không tin cậy.
5. Liên kết và form nằm trong dữ liệu JS có thể không tồn tại nếu một bước thất bại.

### Phiên bản cải tiến

```html
<main>
  <article>
    <h1>Học HTML đúng ngữ nghĩa</h1>
    <p>
      Bài học giới thiệu các phần tử cấu trúc, liên kết và biểu mẫu.
    </p>
    <a href="/bai-hoc/101">Đọc nội dung bài học</a>
  </article>

  <section aria-labelledby="goi-y-title">
    <h2 id="goi-y-title">Gợi ý học tiếp</h2>
    <p id="goi-y">Đọc bài học hiện tại trước khi chuyển sang chủ đề khác.</p>
  </section>
</main>
<script type="module" src="/js/enhance-lesson.js"></script>
```

```js
// enhance-lesson.js
const status = document.querySelector("#goi-y");

if (status) {
  try {
    const response = await fetch("/api/suggested-next-lesson");
    if (!response.ok) {
      throw new Error("Không thể tải gợi ý học tiếp");
    }
    const data = await response.json();

    if (typeof data.message === "string" && data.message.trim()) {
      status.textContent = data.message;
    }
  } catch (error) {
    console.warn(error);
    // Không xóa trạng thái fallback ban đầu.
  }
}
```

Khi script/API lỗi, người dùng vẫn biết chủ đề trang và có liên kết đọc bài. Khi chạy tốt, vùng gợi ý được thay đổi mà không cần dựng lại toàn bộ nội dung.

**Ghi nhớ giới hạn:** nếu toàn bộ bài học chỉ tồn tại trong API và server không thể đưa nó vào HTML phản hồi, trang cải tiến trên mới cung cấp **một bản tóm tắt và đường đi**, chưa đảm bảo có toàn văn bài học. Nếu yêu cầu là **đọc toàn bộ bài từ HTML ban đầu**, hãy render **toàn văn thật** vào phản hồi chứ không thay bằng đường dẫn hoặc đoạn giới thiệu.

## 26. Bài tập thực hành

### Bài 1: Xác định nội dung cốt lõi

Bạn xây một trang học HTML có tiêu đề, bài viết, ảnh minh họa, đường dẫn bài tiếp theo, nút đổi giao diện sáng/tối và bộ đếm thời gian đọc.

Hãy phân loại thứ nào **phải có trong HTML ban đầu** và thứ nào có thể **nâng cấp bằng JavaScript**. Giải thích lựa chọn dựa trên mục tiêu đọc và điều hướng khi script lỗi.

### Bài 2: Phân biệt source với DOM

HTML phản hồi là:

```html
<main id="app"></main>
<script type="module" src="/js/render.js"></script>
```

Sau khi trang tải xong, DevTools Elements có `<h1>Học HTML</h1>` trong `main`. Điều này có chứng minh h1 có trong HTML ban đầu không? Nêu **hai cách** kiểm tra.

### Bài 3: Viết lại điều hướng không cần script

Cho:

```html
<div onclick="goTo('/bai-hoc')">Danh sách bài học</div>
<span onclick="goTo('/tro-giup')">Trợ giúp</span>
```

Hãy viết lại bằng HTML đúng ngữ nghĩa để người dùng có thể dùng Tab/Enter và mở trang mới không cần JavaScript.

### Bài 4: Tìm lỗi trong biểu mẫu

```html
<form id="gui">
  <input placeholder="Email">
  <button type="button" onclick="submitByJS()">
    Gửi
  </button>
</form>
```

Hãy chỉ ra ít nhất **bốn điểm** khiến form không có baseline đáng tin. Viết một mẫu HTML với email bắt buộc, nhãn rõ ràng, `name`, `method`, `action` và nút submit.

### Bài 5: Khi `noscript` không xuất hiện

Một trang có JS được bật nhưng `app.js` trả 404. Trang chỉ có `<div id="app"></div>` và `<noscript>Hãy bật JavaScript</noscript>`. Vì sao người dùng vẫn có thể thấy trang trống? Nêu cách sửa mà **không phụ thuộc vào trình phát hiện lỗi JS**.

### Bài 6: Ảnh không tải được

Một trang dạy về DOM chỉ có ảnh `dom-diagram.png` với `alt="ảnh"`. Ảnh chứa cấu trúc `html → body → main → h1`. Hãy viết lại để người không tải được ảnh vẫn hiểu quan hệ cốt lõi.

### Bài 7: Cải tiến script có nguy cơ xóa trang

Cho:

```js
const main = document.querySelector("main");
main.replaceChildren();

const result = await fetch("/api/more");
const data = await result.json();
main.textContent = data.text;
```

Nêu rủi ro và viết lại hướng xử lý để giữ nguyên nội dung chính trong HTML khi API lỗi. Tại sao cần kiểm tra `response.ok`?

### Bài 8: Kiểm tra một form khi JS tắt

Hãy nêu ít nhất **tám bước kiểm thử** để xác nhận trang phản hồi vẫn có thể đọc và gửi form khi script lỗi. Phân biệt điều gì có thể kiểm tra chỉ trên trình duyệt và điều gì **cần server thật**.

### Bài 9: Trang chỉ có widget bắt buộc cần JS

Bạn có một công cụ chỉnh sửa ảnh trong trình duyệt. Toàn bộ chức năng chỉnh sửa cần JavaScript, nhưng trang cần có hướng dẫn và phương án thay thế.

Hãy đề xuất HTML ban đầu gồm tiêu đề, mô tả tính năng, liên kết hướng dẫn, trạng thái editor chưa sẵn sàng và nút không tương tác trước khi khởi tạo. Nêu khi nào có thể bật nút và tại sao không nên hiển thị nút giả đang hoạt động.

### Bài 10: SSR có chắc chắn chịu lỗi không?

Một trang được giới thiệu là “SSR” nhưng server trả HTML với `<main hidden>...</main>` rồi JS hydration mới bỏ hidden. Khi script 404, người dùng không đọc được nội dung. Hãy giải thích vì sao có HTML trong phản hồi **vẫn chưa đủ** và đề xuất sửa.

### Bài 11: Bảng và ảnh biểu đồ

Trang công bố kết quả 3 tuần: **4, 7, 10 bài hoàn thành** tương ứng tuần 1, 2, 3. Hãy viết HTML gồm một hình minh họa có `alt` thích hợp và một bảng có `caption`, `th scope` để dữ liệu vẫn có thể đọc khi ảnh bị chặn.

### Bài 12: Lập kế hoạch nâng cấp theo từng lớp

Lập checklist **HTML → CSS → JavaScript → Server → Kiểm thử lỗi** cho một trang bài học có nội dung bài, điều hướng, nút mở hướng dẫn, ảnh và form phản hồi. Nêu hai ví dụ về **tính năng tiện ích chỉ nên khởi tạo khi JS sẵn sàng**, và hai ví dụ về **nội dung không được chờ JS**.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Nội dung bài, tiêu đề, ảnh có alt và liên kết bài tiếp theo nên có trong HTML phản hồi. Đổi theme và bộ đếm thời gian đọc có thể nâng cấp bằng JS; nếu lỗi, bài học vẫn đọc được. CSS có thể cung cấp theme mặc định đủ tương phản.

**Bài 2:** Không. DOM Elements có thể chứa những nút JS thêm. Kiểm tra View Page Source và Network → Document → Response (hoặc tắt JS rồi reload để kiểm tra baseline).

**Bài 3:**

```html
<nav aria-label="Điều hướng">
  <a href="/bai-hoc">Danh sách bài học</a>
  <a href="/tro-giup">Trợ giúp</a>
</nav>
```

**Bài 4:** Thiếu label, thiếu name, thiếu action, chưa khai báo method, nút `type=button` không submit native, xử lý phụ thuộc `onclick`, thiếu ràng buộc `required`. Ví dụ:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email (bắt buộc)</label>
  <input id="email" name="email"
         type="email" required>
  <button type="submit">Gửi</button>
</form>
```

Backend `/dang-ky` phải có thật để xử lý.

**Bài 5:** `noscript` không tự hiển thị khi scripting vẫn bật nhưng file JS lỗi. Sửa bằng cách đưa h1, đoạn nội dung và liên kết vào `main` ban đầu; script chỉ nâng cấp.

**Bài 6:**

```html
<figure>
  <img src="/images/dom-diagram.png"
       alt="Cây DOM: html chứa body; body chứa main; main chứa h1"
       width="800" height="450">
  <figcaption>Quan hệ cha con của các phần tử.</figcaption>
</figure>
<p>
  Trong ví dụ, html là phần tử gốc;
  body nằm trong html, main nằm trong body
  và h1 nằm trong main.
</p>
```

**Bài 7:** Không xóa main trước khi biết kết quả API. Giữ bài học và cập nhật một vùng phụ khi đã có response hợp lệ:

```js
const extra = document.querySelector("#thong-tin-bo-sung");
try {
  const response = await fetch("/api/more");
  if (!response.ok) throw new Error("Lỗi HTTP");
  const data = await response.json();
  if (typeof data.text === "string") {
    extra.textContent = data.text;
  }
} catch (error) {
  console.warn(error);
  // Giữ nội dung dự phòng đang có.
}
```

`fetch()` có thể resolve cả với phản hồi HTTP 404/500; `response.ok` giúp nhận biết status không thành công.

**Bài 8:** Xem source; tắt JS và reload; kiểm tra h1/p/link; Tab qua form; nhãn đúng; thử required; gửi form; chặn file JS; chặn ảnh/CSS; kiểm tra phản hồi lỗi server. Trình duyệt có thể xác nhận cấu trúc và thao tác native; chỉ server thật mới xác nhận xử lý dữ liệu, phân quyền và kết quả lưu.

**Bài 9:** Đưa tiêu đề, mô tả, liên kết hướng dẫn, ví dụ dữ liệu và thông báo “Trình chỉnh sửa chưa sẵn sàng” vào HTML. Nút chỉnh sửa có thể `disabled` ban đầu; chỉ bật sau khi tải module và gắn listener thành công. Tránh một nút click được nhưng không thực hiện gì.

**Bài 10:** Vì `hidden` vẫn ẩn nội dung nếu script không bỏ nó. Server nên render nội dung cốt lõi **hiển thị mặc định**. Hydration chỉ nâng cấp hành vi cho các vùng cần thiết.

**Bài 11:**

```html
<figure>
  <img src="/images/tien-do.webp"
       alt="Biểu đồ tiến độ học ba tuần; số liệu trong bảng bên dưới"
       width="800" height="400">
  <figcaption>Tiến độ học theo tuần.</figcaption>
</figure>
<table>
  <caption>Bài hoàn thành theo tuần</caption>
  <thead>
    <tr>
      <th scope="col">Tuần</th>
      <th scope="col">Số bài</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">1</th><td>4</td></tr>
    <tr><th scope="row">2</th><td>7</td></tr>
    <tr><th scope="row">3</th><td>10</td></tr>
  </tbody>
</table>
```

**Bài 12:** HTML gồm title, h1, văn bản, nav a href, details/summary, img alt, form label/action/method. CSS nâng khả năng đọc và focus, không ẩn nội dung mặc định. JavaScript chỉ bổ sung đếm ký tự, bộ lọc hoặc xem trước khi khởi tạo thành công. Server xử lý điều hướng và form, kiểm tra dữ liệu và trả lỗi. Kiểm thử khi JS/CSS/ảnh/API bị chặn. Nội dung bài và liên kết chính không nên đợi JS.

</details>

## Tài liệu tham khảo

- [MDN — HTML: HyperText Markup Language](https://developer.mozilla.org/en-US/docs/Web/HTML): các phần tử, cấu trúc và ngữ nghĩa tài liệu.
- [MDN — Introduction to the DOM](https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model/Introduction): mối quan hệ giữa HTML, parser và DOM.
- [MDN — `<a>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): hành vi liên kết native.
- [MDN — `<form>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form): gửi dữ liệu bằng biểu mẫu HTML.
- [MDN — `<details>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details): vùng nội dung mở/đóng không yêu cầu JavaScript.
- [MDN — `<noscript>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/noscript): giới hạn và mục đích của nội dung khi scripting không hoạt động.
- [MDN — Progressive enhancement](https://developer.mozilla.org/en-US/docs/Glossary/Progressive_Enhancement): tư duy xây nền tảng rồi bổ sung trải nghiệm.
- [web.dev — Learn HTML](https://web.dev/learn/html): sử dụng HTML native, nội dung ngữ nghĩa và các kỹ thuật viết tài liệu.
- [web.dev — Learn performance](https://web.dev/learn/performance): các nguyên tắc cải thiện hiệu năng khi tải tài nguyên.
- [W3C WAI — Page Structure Tutorial](https://www.w3.org/WAI/tutorials/page-structure/): heading, vùng trang và thứ tự nội dung.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): văn bản thay thế theo ngữ cảnh.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn, kiểm tra lỗi và biểu mẫu dễ tiếp cận.

## Ghi nhớ

- **HTML ban đầu phải mang nội dung cốt lõi**, không chỉ một vùng chứa chờ JavaScript tạo mọi thứ.
- **Kiểm tra View Source hoặc phản hồi Document**, không chỉ nhìn DOM ở Elements sau khi script đã chạy.
- **HTML trước, CSS nâng cách trình bày, JavaScript bổ sung hành vi** là cách thiết kế progressive enhancement; phần thiết yếu cần đường hoạt động độc lập với phần nâng cấp.
- **Dùng phần tử native**: `a href` cho điều hướng, `form action method` và `button type=submit` cho gửi dữ liệu, `details/summary` cho nội dung mở/đóng, heading và bảng đúng ngữ nghĩa.
- **CSS, ảnh hoặc video lỗi không nên làm mất kiến thức thiết yếu**; văn bản, alt, caption, transcript hoặc bảng dữ liệu phù hợp cần có trong HTML.
- **`noscript` không tự xử lý mọi lỗi JavaScript** khi scripting vẫn bật. Một module 404 không phải lý do để toàn bộ trang trở thành trống.
- **Đừng xóa nội dung baseline trước khi fetch thành công**; cập nhật riêng những vùng bổ sung và giữ fallback có nghĩa.
- **Biểu mẫu native vẫn cần backend thật** để hoàn tất gửi, xác minh, bảo vệ dữ liệu và thông báo kết quả chính xác.
- **Tính năng thực sự chỉ có JS** có thể được đánh dấu chưa sẵn sàng hoặc disabled, nhưng không nên làm mất nội dung học và đường đi tiếp theo.
- **Kiểm thử chịu lỗi bằng cách reload không có JS, chặn CSS/ảnh/API và thử bàn phím**, thay vì chỉ chụp trang khi mọi tài nguyên đều thành công.

Trong **WEB_HTML**, một trang chịu lỗi không nhất thiết loại bỏ JavaScript hoặc thiết kế hiện đại. Nó **phân tách điều phải luôn có** khỏi điều có thể nâng cấp: văn bản và cấu trúc từ HTML, đường điều hướng bằng liên kết, tác vụ cơ bản bằng phần tử native, xử lý dữ liệu đáng tin cậy ở máy chủ và tiện ích chạy thêm khi tài nguyên sẵn sàng. Nhờ đó, người dùng vẫn đọc được bài và biết phải làm gì tiếp theo khi CSS, JavaScript, ảnh hoặc mạng hoạt động không như dự kiến.
