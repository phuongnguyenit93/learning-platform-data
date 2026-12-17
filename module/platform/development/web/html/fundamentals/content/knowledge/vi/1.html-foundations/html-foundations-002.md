# Quan hệ giữa HTML, CSS, JavaScript và trình duyệt

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt trách nhiệm của HTML, CSS, JavaScript và trình duyệt; giải thích vì sao một trang vẫn cần dùng được khi CSS hoặc JavaScript không tải.
- Mô tả đường đi từ tài liệu HTML nhận qua mạng đến DOM, CSSOM và các bước hiển thị trên màn hình.
- Giải thích cách đặt và tải `<script>`, `<link>`, hình ảnh ảnh hưởng đến quá trình phân tích và thời điểm trang có thể tương tác.
- Tổ chức một trang HTML đúng ngữ nghĩa, có bổ sung giao diện và tương tác mà vẫn giữ được nội dung, liên kết và biểu mẫu cơ bản.
- Dùng công cụ của trình duyệt để nhận biết lỗi tài nguyên, lỗi JavaScript và vấn đề khi tải chậm.

Trong module **WEB_HTML**, HTML là nền tảng cho cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. CSS và JavaScript làm phong phú trải nghiệm đó; **trình duyệt** tiếp nhận tài liệu, tạo DOM, tải tài nguyên và hiển thị nội dung. Hiểu quan hệ này giúp bạn xây dựng trang có ý nghĩa với người dùng, công cụ hỗ trợ tiếp cận và trình duyệt ngay cả khi một phần tài nguyên đến muộn hoặc gặp lỗi.

## 1. Mỗi thành phần làm công việc gì?

Hãy tưởng tượng một trang giới thiệu khóa học có tiêu đề, danh sách bài học, biểu mẫu tìm kiếm và nút đổi giao diện:

| Thành phần | Vai trò chính | Ví dụ | Nếu không hoạt động |
| --- | --- | --- | --- |
| **HTML** | Mô tả **nội dung và ngữ nghĩa**: đâu là tiêu đề, đoạn văn, liên kết, bảng dữ liệu, biểu mẫu... | `<h1>`, `<a>`, `<form>`, `<label>` | Thiếu HTML thì trình duyệt không có cấu trúc nội dung tương ứng để trình bày. |
| **CSS** | Quy định **cách trình bày**: màu sắc, khoảng cách, bố cục, kiểu chữ, trạng thái theo kích thước màn hình... | `color`, `display: grid`, `@media` | Nội dung HTML thường vẫn đọc và thao tác được bằng kiểu hiển thị mặc định. |
| **JavaScript** | Bổ sung **hành vi** và cập nhật nội dung/trạng thái theo sự kiện. | Đổi chủ đề màu, kiểm tra dữ liệu bổ sung, mở rộng một giao diện động | Nội dung và chức năng thiết yếu vẫn nên có đường sử dụng không phụ thuộc JavaScript khi khả thi. |
| **Trình duyệt** | Nhận HTML và tài nguyên, phân tích cú pháp, tạo các mô hình nội bộ, thực thi script, dựng và cập nhật trang. | Chrome, Firefox, Safari | Đây là môi trường thực thi của ba thành phần trên, không phải một “ngôn ngữ thứ tư”. |

**HTML nói “đây là gì”; CSS nói “trông như thế nào”; JavaScript nói “điều gì xảy ra”; trình duyệt thực hiện và phối hợp cả ba.** Đó là phân chia trách nhiệm, không phải ba lớp hoàn toàn độc lập. Chẳng hạn, JavaScript có thể thêm một phần tử HTML mới vào DOM hoặc gắn một lớp CSS lên phần tử; CSS có thể thay đổi cách phần tử được bố trí sau thay đổi đó.

Xét cùng một liên kết:

~~~html
<a href="/bai-hoc/html">Đọc bài học HTML</a>
~~~

- HTML cung cấp một **liên kết có đích đến thật**; người dùng có thể kích hoạt bằng chuột hoặc bàn phím, trình duyệt có thể mở trong tab mới.
- CSS có thể đổi màu, gạch chân, tạo khoảng cách hoặc kiểu hiển thị khi lấy nét.
- JavaScript có thể bổ sung thống kê lượt nhấp hoặc xác nhận nếu cần, nhưng không cần tự dựng lại chức năng điều hướng vốn đã có trong `<a>`.

Nếu cần **nút thực hiện một hành động** trong trang, dùng `<button>`; nếu cần **đi đến địa chỉ khác**, dùng `<a href="...">`. Chọn đúng phần tử HTML thường giúp hành vi bàn phím và khả năng tiếp cận hoạt động ngay từ đầu.

## 2. Từ mã nguồn đến trang nhìn thấy được

Khi người dùng truy cập một URL, có thể hình dung luồng chính như sau:

~~~text
URL → yêu cầu mạng → phản hồi HTML (và các tài nguyên liên quan)
                         │
                         ▼
                 Phân tích HTML
                         │
                         ▼
                        DOM ◀──── JavaScript có thể đọc/sửa DOM
                         │
CSS được tải → phân tích CSS → CSSOM
                         │
                         ▼
          Xác định kiểu và phần tử cần hiển thị
                         │
                         ▼
                 Bố cục (layout)
                         │
                         ▼
              Vẽ (paint), ghép lớp
                         │
                         ▼
                 Trang trên màn hình
~~~

Sơ đồ là mô hình khái niệm: các trình duyệt hiện đại có thể **tải, phân tích, tính toán và vẽ xen kẽ hoặc song song**. Không phải lúc nào cũng có một chuỗi tuyến tính đợi tải xong mọi tệp rồi mới hiển thị.

### 2.1. HTML được phân tích thành DOM

Máy chủ thường trả về một tài liệu dưới dạng byte; trình duyệt giải mã theo bộ mã ký tự và phân tích cú pháp HTML. Ví dụ:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Giới thiệu khóa học</title>
  </head>
  <body>
    <main>
      <h1>Học HTML</h1>
      <p>Bắt đầu với tài liệu có ngữ nghĩa.</p>
    </main>
  </body>
</html>
~~~

DOM (*Document Object Model*) là **cây đối tượng trong bộ nhớ** biểu diễn tài liệu. Ta có thể hình dung phần cấu trúc như sau:

~~~text
Document
└── html (lang="vi")
    ├── head
    │   ├── meta
    │   └── title
    └── body
        └── main
            ├── h1
            │   └── "Học HTML"
            └── p
                └── "Bắt đầu với tài liệu có ngữ nghĩa."
~~~

DOM không đồng nghĩa với chuỗi văn bản HTML ban đầu. Trình duyệt có quy tắc xử lý cú pháp lỗi và có thể tự bổ sung hoặc sắp xếp lại một số nút theo thuật toán phân tích HTML; JavaScript cũng có thể sửa DOM sau đó. Vì vậy, trong DevTools, cây **Elements** đôi khi khác với nội dung **View Source**. Khả năng tự sửa lỗi của trình duyệt không thay thế việc viết HTML hợp lệ.

Một số thành phần quan trọng của tài liệu:

- `<!doctype html>` yêu cầu chế độ tiêu chuẩn (*standards mode*) của HTML hiện đại.
- `<html lang="vi">` khai báo ngôn ngữ chính, hữu ích cho trình đọc màn hình và công cụ xử lý ngôn ngữ.
- `<meta charset="utf-8">` xác định mã hóa ký tự; nên đặt sớm trong `<head>`.
- `<title>` cung cấp tên tài liệu cho tab, dấu trang và nhiều ngữ cảnh tìm kiếm.
- `<meta name="viewport" content="width=device-width, initial-scale=1">` giúp cách bố trí đáp ứng chiều rộng thiết bị trên trình duyệt di động.

### 2.2. CSS được phân tích và áp vào DOM

CSS thường đến qua `<link rel="stylesheet" href="styles.css">`, cũng có thể nằm trong `<style>`. Trình duyệt phân tích các quy tắc kiểu thành một biểu diễn nội bộ thường được gọi là **CSSOM** (*CSS Object Model*), sau đó xác định kiểu thực tế cho phần tử theo cơ chế chọn phần tử, **cascade**, kế thừa, giá trị mặc định và các điều kiện như media query.

~~~css
h1 {
  color: #174ea6;
}

main {
  max-width: 42rem;
  margin-inline: auto;
  padding: 1rem;
}
~~~

Quy tắc CSS không biến `<h1>` thành một phần tử khác. Nó thay đổi cách tiêu đề được trình bày. Nếu CSS không tải được, tiêu đề **vẫn là tiêu đề cấp 1** trong cấu trúc tài liệu.

Từ DOM và thông tin kiểu, trình duyệt xác định các đối tượng cần hiển thị, tính **layout** (kích thước, vị trí), **paint** (màu, chữ, viền, hình ảnh), rồi ghép lớp (*compositing*) khi cần. Không phải mọi nút DOM đều xuất hiện trong phần hiển thị: ví dụ `<head>` không được vẽ, còn `display: none` có thể loại một phần tử khỏi bố cục. Cây hiển thị vì thế **không phải bản sao 1–1 của DOM**.

### 2.3. JavaScript hoạt động trên các API của trình duyệt

JavaScript không phải một phần của cú pháp HTML hoặc CSS. Trình duyệt cung cấp môi trường thực thi và các **Web API** để chương trình tìm phần tử, lắng nghe sự kiện, thay đổi DOM hoặc yêu cầu tài nguyên.

~~~js
const heading = document.querySelector("h1");

if (heading) {
  heading.textContent = "Chào mừng đến với HTML";
}
~~~

Đoạn mã truy vấn DOM và sửa nội dung văn bản của tiêu đề; trình duyệt cập nhật phần cần thiết trên trang. Một thay đổi có thể dẫn đến tính lại kiểu, bố cục, vẽ hoặc ghép lớp tùy thuộc thuộc tính bị ảnh hưởng. Không có quy tắc rằng **mỗi câu lệnh JavaScript** đều vẽ lại toàn bộ trang.

JavaScript còn có thể gọi `fetch()` để trao đổi dữ liệu với máy chủ. Tuy vậy, **máy chủ** và **trình duyệt** là hai phía khác nhau: HTML có thể được tạo sẵn trên máy chủ rồi gửi xuống; JavaScript chạy trong trình duyệt không tự thay thế yêu cầu phải có máy chủ nếu biểu mẫu hoặc API cần nơi tiếp nhận dữ liệu.

## 3. Ví dụ trọn vẹn: HTML vẫn hữu ích khi thiếu CSS hoặc JS

Giả sử một trang giới thiệu bài học có biểu mẫu tìm kiếm và nút tùy chọn đổi giao diện. Ba tệp được đặt cạnh nhau:

~~~text
vi-du/
├── index.html
├── styles.css
└── main.js
~~~

**`index.html` — nội dung và ngữ nghĩa**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học HTML từ nền tảng</title>
    <link rel="stylesheet" href="styles.css">
    <script src="main.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Học HTML từ nền tảng</h1>
      <p>Khám phá cấu trúc tài liệu và cách trình duyệt hoạt động.</p>

      <section aria-labelledby="topics-heading">
        <h2 id="topics-heading">Nội dung chính</h2>
        <ul>
          <li>Cấu trúc và siêu dữ liệu</li>
          <li>Liên kết, bảng và biểu mẫu</li>
          <li>Hình ảnh và nội dung đa phương tiện</li>
        </ul>
      </section>

      <form action="/tim-kiem" method="get" role="search">
        <label for="keyword">Tìm bài học</label>
        <input id="keyword" name="q" type="search" required>
        <button type="submit">Tìm kiếm</button>
      </form>

      <button id="theme-toggle" type="button" hidden>
        Dùng giao diện tối
      </button>
    </main>
  </body>
</html>
~~~

**`styles.css` — trình bày**

~~~css
:root {
  color-scheme: light;
  --background: #ffffff;
  --foreground: #1d2533;
}

:root.theme-dark {
  color-scheme: dark;
  --background: #171b24;
  --foreground: #f7f7f7;
}

body {
  margin: 0;
  padding: 1.5rem;
  background: var(--background);
  color: var(--foreground);
  font: 1rem/1.6 system-ui, sans-serif;
}

main {
  max-width: 44rem;
  margin-inline: auto;
}

input,
button {
  font: inherit;
}

input:focus-visible,
button:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

**`main.js` — hành vi bổ sung**

~~~js
const themeButton = document.querySelector("#theme-toggle");

if (themeButton) {
  themeButton.hidden = false;

  themeButton.addEventListener("click", () => {
    const isDark = document.documentElement.classList.toggle("theme-dark");

    themeButton.textContent = isDark
      ? "Dùng giao diện sáng"
      : "Dùng giao diện tối";
  });
}
~~~

Điểm đáng chú ý:

1. **Nội dung được viết trực tiếp trong HTML.** Tiêu đề, danh sách, nhãn trường và nút gửi có thể xuất hiện khi JavaScript chưa tải.
2. **Biểu mẫu có `action`, `method`, `name`, `label` và `type` rõ ràng.** Nếu ứng dụng có tuyến máy chủ `GET /tim-kiem` nhận tham số `q`, trình duyệt có thể gửi tìm kiếm mà không cần JavaScript. Đây là tuyến minh họa; phải triển khai ở máy chủ nếu muốn ví dụ tìm kiếm thực sự trả kết quả.
3. Nút đổi chủ đề được ẩn bằng thuộc tính HTML `hidden` cho tới khi JavaScript khởi tạo xong. Nếu không có JS, người dùng không nhìn thấy nút không hoạt động.
4. `defer` cho phép trình duyệt tải `main.js` mà không dừng phân tích HTML chỉ để chờ tải script; script chạy sau khi tài liệu đã được phân tích, nên có thể truy cập nút ở phần cuối `<body>`.
5. CSS dùng các biến màu để dễ đổi chủ đề. Nếu CSS bị lỗi mạng, người dùng vẫn đọc được nội dung và dùng các điều khiển HTML cơ bản, dù không còn giao diện tùy chỉnh.

Đây là một ví dụ về **progressive enhancement** (tăng cường lũy tiến): xây dựng phần cốt lõi dùng được bằng HTML, rồi thêm CSS và JavaScript để cải thiện cách trình bày và tương tác.

## 4. Khi nào trình duyệt tải và chạy tài nguyên?

Tệp HTML có thể chứa các tham chiếu đến nhiều tài nguyên: CSS, JS, ảnh, phông chữ, video... Trình duyệt thường bắt đầu tải chúng trong khi tiếp tục phân tích HTML, tùy ưu tiên, cache và điều kiện mạng. Vì vậy, **thứ tự viết thẻ không hoàn toàn là thứ tự mọi tài nguyên hoàn tất tải**.

### 4.1. Phân biệt ba cách tải script thường gặp

| Cách khai báo | Khi nào chạy? | Điểm cần nhớ |
| --- | --- | --- |
| `<script src="app.js"></script>` | Script cổ điển thường được tải và chạy tại vị trí gặp thẻ; bộ phân tích HTML phải chờ script hoàn tất. | Có thể chặn quá trình phân tích HTML; phần tử ở phía sau thẻ có thể chưa tồn tại khi script chạy. |
| `<script src="app.js" defer></script>` | Sau khi phân tích HTML hoàn tất, trước `DOMContentLoaded`; các script `defer` cổ điển được thực thi theo thứ tự tài liệu. | Phù hợp với nhiều script thao tác DOM sau khi tài liệu sẵn sàng. `defer` chỉ có tác dụng với script ngoài cổ điển, không áp dụng cho script nội tuyến. |
| `<script src="analytics.js" async></script>` | Khi script tải xong và sẵn sàng chạy; không bảo đảm thứ tự so với các script `async` khác. | Phù hợp với tác vụ độc lập, không phụ thuộc thứ tự hoặc DOM đã phân tích hết. |
| `<script type="module" src="app.js"></script>` | Module mặc định được hoãn thực thi tương tự `defer`; hệ thống module có thể tải các phụ thuộc. | Có phạm vi module riêng và hỗ trợ `import`/`export`; thêm `async` sẽ thay đổi lịch thực thi. |

Một stylesheet ở `<head>` có thể **chặn việc hiển thị** cho tới khi thông tin kiểu cần thiết sẵn sàng, hạn chế hiện tượng trang thoáng xuất hiện chưa được tạo kiểu. Stylesheet cũng có thể khiến một số script phải chờ vì script có khả năng đọc thông tin kiểu. Không nên suy ra rằng `defer` luôn bảo đảm trang đã **vẽ xong** khi script chạy.

Ví dụ khác biệt khi đặt script thường ở phần đầu:

~~~html
<head>
  <script src="app.js"></script>
</head>
<body>
  <h1 id="title">Xin chào</h1>
</body>
~~~

Nếu `app.js` thực hiện `document.querySelector("#title")` ngay lúc chạy, có thể nhận `null` do trình duyệt chưa phân tích tới `<h1>`. Đổi sang `defer` đối với script ngoài hoặc chờ sự kiện thích hợp giúp tránh lỗi thời điểm. Đặt script ở cuối `<body>` cũng có thể giúp, nhưng với script ngoài phụ thuộc DOM, `defer` thường diễn đạt ý định rõ hơn.

### 4.2. `DOMContentLoaded` và `load` khác nhau

- **`DOMContentLoaded`** báo rằng tài liệu HTML đã được phân tích xong và các script `defer`/module thích hợp đã được thực thi. Sự kiện không đợi tất cả hình ảnh tải xong. Stylesheet không trực tiếp là điều kiện của sự kiện này, nhưng có thể gián tiếp trì hoãn script mà sự kiện đang chờ.
- **`load`** của cửa sổ xảy ra muộn hơn, sau khi tài liệu và các tài nguyên phụ thuộc cần thiết hoàn tất tải hoặc gặp lỗi; các tài nguyên được tải lười (*lazy loading*) không nhất thiết phải hoàn tất trước sự kiện đó.

Khi cần thao tác với cấu trúc DOM, phần lớn trường hợp **không cần chờ đến `load`**. Khi cần kích thước tự nhiên của một ảnh, lại có thể phải chờ riêng ảnh đó sẵn sàng.

### 4.3. Đường dẫn tài nguyên không phải tên tùy ý

Trong ví dụ, `href="styles.css"` và `src="main.js"` là **URL tương đối** so với URL gốc của tài liệu (có thể bị ảnh hưởng bởi `<base>` nếu được khai báo). Nếu tệp thực tế nằm ở thư mục khác hoặc máy chủ trả về lỗi `404`, trình duyệt không thể áp CSS hoặc chạy JS ấy. DevTools → **Network** giúp đối chiếu URL yêu cầu, mã trạng thái, kiểu nội dung và thời gian tải.

Nhiều tài nguyên có thể được tải từ cache; việc không thấy một lượt tải mạng mới không có nghĩa là trình duyệt bỏ qua tài nguyên.

## 5. Thiết kế trang vẫn dùng được khi tải chậm hoặc lỗi

Đây là yêu cầu thực tế của HTML chất lượng: đường truyền di động có thể chậm, một CDN có thể không phản hồi, script có thể lỗi cú pháp, hoặc người dùng có thể tắt JavaScript. Chỉ cần những thất bại đó không làm mất thông tin và thao tác quan trọng.

| Tình huống | Điều người dùng vẫn nên nhận được | Cách thiết kế |
| --- | --- | --- |
| CSS chưa tải hoặc thất bại | Thứ tự nội dung hợp lý, tiêu đề dễ nhận ra, liên kết và biểu mẫu dùng được | Dùng `<main>`, `<nav>`, `<h1>`–`<h6>`, danh sách, bảng và biểu mẫu đúng vai trò; đừng dùng CSS để tạo ra nội dung cốt lõi. |
| JavaScript chưa tải hoặc gặp lỗi | Có thể đọc và điều hướng; gửi biểu mẫu qua cơ chế HTML khi có máy chủ xử lý | Dùng `<a href>` thật, `<form action method>` thật; để JS tăng cường thay vì bắt buộc JS mới sinh toàn bộ nội dung thiết yếu. |
| Hình ảnh không tải | Người dùng vẫn hiểu ý nghĩa ảnh khi ảnh mang thông tin | Viết `alt` phù hợp; dùng `alt=""` với ảnh thuần trang trí, không lặp lại nguyên văn chú thích kế bên. |
| Mạng chậm | Văn bản chính xuất hiện sớm, bố cục ít xê dịch | Đặt nội dung quan trọng trong HTML; cân nhắc `width`/`height` cho ảnh theo tỉ lệ thực và `loading="lazy"` cho ảnh ngoài vùng nhìn đầu tiên. |
| Phông chữ tùy chỉnh chưa tải | Văn bản vẫn đọc được | Khai báo danh sách phông chữ dự phòng; tránh giấu toàn bộ nội dung chỉ để chờ font. |
| Video/audio không thể phát | Có cách hiểu nội dung chính hoặc truy cập phương án thay thế | Dùng phần tử media có `controls` khi thích hợp, phụ đề `<track>` cho video và bản chép lời khi cần. |

Ví dụ một hình có thông tin:

~~~html
<figure>
  <img
    src="so-do-trang.png"
    width="800"
    height="450"
    alt="Sơ đồ gồm head chứa siêu dữ liệu và body chứa nội dung hiển thị">
  <figcaption>Cấu trúc cơ bản của tài liệu HTML.</figcaption>
</figure>
~~~

Thuộc tính `alt` phục vụ việc thay thế **ý nghĩa** ảnh khi cần, không phải nơi nhồi từ khóa. `width` và `height` gợi ý tỉ lệ khung hình, giúp trình duyệt dành chỗ sớm khi chưa tải được dữ liệu ảnh.

Đối với dữ liệu hai chiều, hãy dùng `<table>` cùng `<caption>` và các ô tiêu đề `<th scope="col">`/`<th scope="row">` khi phù hợp; đừng dùng bảng chỉ để dàn trang. Với biểu mẫu, nối `<label for="...">` với `id` của điều khiển; dùng `name` để trường được gửi đi; chọn kiểu nhập liệu như `email` hoặc `search` nhằm tận dụng hành vi gốc của trình duyệt.

**Ngữ nghĩa HTML và khả năng tiếp cận liên quan trực tiếp đến độ bền của trang.** Trình duyệt và công nghệ hỗ trợ có thể hiểu phần tử theo vai trò của nó trước khi CSS hoặc JavaScript thay đổi hình thức, giúp người dùng bàn phím, trình đọc màn hình và các cách tương tác khác sử dụng trang đáng tin cậy hơn.

## 6. Quan sát và gỡ lỗi ngay trong trình duyệt

Mở DevTools (thường bằng `F12` hoặc lệnh **Inspect**) và dùng các khu vực sau:

1. **Elements / Inspector:** kiểm tra cây DOM thực tế, thuộc tính `lang`, `href`, `for`/`id`, lớp CSS và các kiểu tính toán. So sánh với mã nguồn nếu nghi ngờ trình duyệt đã sửa cấu trúc.
2. **Network:** tải lại trang để xem HTML, CSS, JS và ảnh có được yêu cầu không; kiểm tra `404`, `500`, tài nguyên tải lâu hoặc bị chặn, đường dẫn sai và thời điểm hoàn tất.
3. **Console:** xem lỗi cú pháp JavaScript, lỗi khi gọi API hoặc `Cannot read properties of null`. Một lỗi JS không có nghĩa HTML đã biến mất; hãy xác định chức năng nào thực sự bị ảnh hưởng.
4. **Performance / Lighthouse hoặc công cụ tương đương:** quan sát thời gian tải, các lần thay đổi bố cục và việc thực thi JavaScript; đừng suy luận hiệu năng chỉ từ kích thước mã nguồn.

Để tự kiểm tra khả năng chịu lỗi, thử tải trang với mạng bị làm chậm, chặn `styles.css`, chặn `main.js` và dùng bàn phím (Tab, Enter, Space). Kỳ vọng ở ví dụ mục 3: tiêu đề, danh sách và biểu mẫu vẫn hiện khi thiếu CSS hoặc JS; nút đổi chủ đề chỉ xuất hiện khi JS chạy được. Tìm kiếm chỉ trả kết quả khi máy chủ thực sự hỗ trợ `/tim-kiem`.

## 7. Lỗi hiểu nhầm thường gặp

- **“HTML chỉ để tạo khung; mọi nội dung nên sinh bằng JavaScript.”** HTML có thể chứa đầy đủ văn bản, liên kết, bảng và biểu mẫu. Việc tạo toàn bộ nội dung bằng JS là một lựa chọn kiến trúc có chi phí về tải trang và khả năng chịu lỗi, không phải yêu cầu của web.
- **“DOM chính là tệp HTML.”** DOM là biểu diễn đang hoạt động trong bộ nhớ. Nó có thể khác mã nguồn vì quy tắc phân tích và thay đổi do script.
- **“CSS sửa ngữ nghĩa của phần tử.”** CSS thay đổi trình bày; tiêu đề được xác định bằng thẻ tiêu đề, không phải chỉ bằng chữ to hoặc đậm.
- **“`async` và `defer` giống nhau.”** `async` chạy khi sẵn sàng, không bảo đảm thứ tự; `defer` dành cho script ngoài cổ điển chạy sau khi phân tích tài liệu, theo thứ tự xuất hiện.
- **“`DOMContentLoaded` nghĩa là ảnh và toàn bộ tài nguyên đã tải.”** Sự kiện chủ yếu gắn với việc hoàn thành phân tích HTML và các script cần chờ; ảnh thường vẫn có thể đang tải.
- **“CSS hoặc JS không tải thì trang bắt buộc phải trắng.”** Kết quả phụ thuộc cách xây dựng. HTML ngữ nghĩa với chức năng nền tảng tạo điều kiện để trang tiếp tục hữu ích.

## 8. Tự luyện tập

**Bài 1 — Phân loại trách nhiệm.** Với một trang tin tức, hãy quyết định HTML, CSS hay JavaScript chịu trách nhiệm chính cho (a) tiêu đề bài báo, (b) căn hai cột, (c) nút chuyển chế độ tối, (d) liên kết đến bài viết khác, (e) thông báo khi người dùng nhấp “Lưu bài”.

**Bài 2 — Dự đoán khi lỗi tài nguyên.** Từ ví dụ ba tệp ở mục 3, trả lời: (a) điều gì xảy ra nếu `styles.css` trả `404`; (b) điều gì xảy ra nếu `main.js` trả `404`; (c) liệu biểu mẫu có thể gửi khi JS lỗi hay không, và cần điều kiện nào ở máy chủ?

**Bài 3 — Thử thời điểm script.** Tạo một `app.js` chỉ có lệnh dưới đây, đặt script ở `<head>` và quan sát với/không với `defer`:

~~~js
console.log(document.querySelector("#message"));
~~~

~~~html
<p id="message">Trang đã sẵn sàng để đọc.</p>
~~~

Hãy giải thích kết quả dựa trên thời điểm trình duyệt phân tích đến `<p>`, rồi đối chiếu với `async`. Nếu thử `async`, kết quả có thể thay đổi theo tốc độ tải script; đó chính là điều cần quan sát.

<details>
<summary><strong>Gợi ý tự đối chiếu</strong></summary>

- **Bài 1:** (a) HTML; (b) CSS; (c) JavaScript để đổi trạng thái và CSS để hiển thị; (d) HTML với `<a href>`; (e) thường JavaScript, có thể cập nhật vùng thông báo trong DOM.
- **Bài 2:** (a) HTML vẫn có cấu trúc và kiểu mặc định; (b) nút chủ đề giữ `hidden`, nội dung khác vẫn hiện; (c) biểu mẫu `GET` vẫn có thể gửi bằng cơ chế HTML, nhưng tuyến `/tim-kiem` phải tồn tại và xử lý tham số `q`.
- **Bài 3:** Script cổ điển ở `<head>` thường gặp `null` khi đoạn `<p>` chưa được phân tích; `defer` chạy sau khi phân tích xong nên tìm thấy phần tử. Với `async`, không thể dựa vào thứ tự hoàn thành tải để chắc chắn phần tử đã tồn tại.

</details>

## Ghi nhớ

Một trang web là kết quả của **tài liệu HTML có ngữ nghĩa**, **quy tắc CSS**, **hành vi JavaScript** và **quy trình phân tích, tải, hiển thị của trình duyệt**. Hãy bắt đầu bằng HTML thể hiện đúng nội dung và thao tác cần thiết, bổ sung CSS để trình bày, dùng JavaScript ở nơi thực sự cần tương tác, rồi thử nghiệm điều gì xảy ra khi một phần tài nguyên chậm hoặc không tải được.

