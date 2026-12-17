# `<iframe>` và mục đích nhúng một tài liệu khác

**Chương:** Nội dung nhúng  
**Học phần:** WEB_HTML

Hãy tưởng tượng một trang hướng dẫn HTML muốn cho người học thử một ví dụ tương tác ngay trong bài, hoặc một trang báo cáo muốn hiển thị biểu đồ từ một tài liệu web khác. Ta có thể đưa người đọc sang trang mới bằng liên kết `<a>`, nhưng đôi khi muốn **hiển thị tài liệu đó ngay bên trong trang hiện tại**. Phần tử `<iframe>` được tạo ra cho tình huống này.

```html
<iframe
  src="/vi-du/trang-thu-nghiem.html"
  title="Ví dụ HTML có thể tương tác"
  width="800"
  height="450"
></iframe>
```

Ví dụ trên giả định máy chủ có đường dẫn `/vi-du/trang-thu-nghiem.html`. Trình duyệt tải tài liệu tại URL đó rồi trình bày nó trong vùng của `<iframe>`. Trang cha và trang được nhúng có **cây DOM, tài nguyên và ngữ cảnh tài liệu riêng**. Chúng có thể cùng xuất hiện trên màn hình nhưng không phải một tài liệu HTML duy nhất.

Bài học thuộc WEB_HTML: xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, liên kết, nội dung đa phương tiện và các tài nguyên bên ngoài; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM, tải tài nguyên và giữ trang hữu ích khi mạng chậm hoặc xảy ra lỗi.

Sau bài này, bạn có thể:

- Giải thích `<iframe>` được dùng để **nhúng một tài liệu khác**, thay vì chỉ chèn một hình hay đoạn văn.
- Phân biệt DOM của trang cha với DOM của tài liệu được nhúng và hiểu ranh giới **cùng nguồn/khác nguồn** (*same-origin/cross-origin*).
- Dùng đúng `src`, `title`, `width`, `height`, `loading`, `referrerpolicy`, `sandbox` và `allow` theo mục đích.
- Phân biệt `src` với `srcdoc`, biết khi nào một tài liệu HTML nhúng nội tuyến có thể thích hợp.
- Thiết kế **liên kết hoặc nội dung thay thế bên ngoài iframe** để người dùng vẫn có đường tiếp cận khi nội dung nhúng không hiển thị.
- Kiểm thử hành vi điều hướng bàn phím, kích thước, thời gian tải, quyền nhúng và hạn chế bảo mật.

## 1. `<iframe>` là gì?

`iframe` là viết tắt của *inline frame*. Phần tử `<iframe>` tạo ra một **vùng hiển thị tài liệu được nhúng** trong tài liệu hiện tại. Theo thuật ngữ nền tảng web, nó tạo một ngữ cảnh duyệt được lồng vào (*nested browsing context*; trong thuật ngữ hiện đại còn gọi là một *navigable* được lồng).

```html
<main>
  <h1>Bài học về biểu mẫu</h1>
  <p>Hãy quan sát biểu mẫu mẫu bên dưới.</p>

  <iframe
    src="/vi-du/bieu-mau.html"
    title="Biểu mẫu minh họa nhập thông tin"
    width="700"
    height="350"
  ></iframe>

  <p>Quay lại phần hướng dẫn để thực hành.</p>
</main>
```

Nếu tài liệu `/vi-du/bieu-mau.html` tồn tại, iframe có thể hiển thị một trang HTML riêng với các phần tử như `<html>`, `<head>`, `<body>`, `<form>` và `<button>`. Trang cha vẫn có `<h1>` và các đoạn văn của chính nó.

### 1.1. Sơ đồ trang cha và trang con

```text
Tài liệu cha: /bai-hoc.html
html
├── head
└── body
    └── main
        ├── h1
        ├── p
        ├── iframe[src="/vi-du/bieu-mau.html"]
        │       |
        │       v
        │   Tài liệu được nhúng: /vi-du/bieu-mau.html
        │   html
        │   ├── head
        │   └── body
        │       ├── h1
        │       └── form
        │           └── button
        └── p
```

**Chú ý:** Sơ đồ dùng đường nối để biểu diễn việc nhúng cho dễ hiểu. Trong DOM của **tài liệu cha**, các phần tử `<html>` và `<form>` thuộc tài liệu con **không trở thành con DOM thông thường của `<iframe>`**. Tài liệu con được quản lý trong một ngữ cảnh riêng, không phải các nút mà `iframe.querySelector(...)` có thể tìm thấy.

### 1.2. Trang con có thể làm gì?

Tùy khả năng của tài liệu được nhúng, chính sách bảo mật và quyền được cấp, nó có thể:

- Hiển thị nội dung HTML hoàn chỉnh, chẳng hạn bản đồ hoặc trình diễn giao diện.
- Có CSS và JavaScript riêng.
- Có các liên kết, điều khiển, biểu mẫu, ảnh, video hoặc âm thanh của riêng nó.
- Điều hướng đến trang khác trong iframe hoặc yêu cầu mở tài liệu ở nơi khác, nếu chính sách cho phép.
- Gửi thông điệp cho trang cha qua cơ chế liên lạc được thiết kế rõ ràng.

**Không nên suy ra** rằng cứ có `<iframe>` là mọi quyền và thao tác nói trên đều tự động được cho phép. Tài liệu con có thể bị chặn nhúng, sandbox có thể giới hạn tính năng, và chính sách nguồn gốc chi phối việc các tài liệu truy cập lẫn nhau.

## 2. Khi nào nên nhúng bằng `<iframe>`?

Dùng iframe khi thứ bạn muốn đưa vào trang là **một tài liệu hoặc ứng dụng web độc lập** cần hiển thị trong bối cảnh của trang cha.

Ví dụ phù hợp:

- Một bài thực hành HTML hiển thị **trang kết quả** bên cạnh phần giải thích.
- Một báo cáo hiển thị **biểu đồ tương tác** do dịch vụ khác cung cấp.
- Một trang sự kiện nhúng **bản đồ tương tác** có các thao tác phóng to/di chuyển.
- Một trang bài học nhúng **trình phát** do một dịch vụ khác cung cấp.
- Một bảng điều khiển nội bộ nhúng **tài liệu con** đã được thiết kế để tích hợp.

Tuy nhiên, **không phải nội dung bên ngoài nào cũng nên dùng iframe**.

| Nhu cầu | Phần tử/cách tiếp cận thường phù hợp | Lý do |
| --- | --- | --- |
| Chèn một ảnh | `<img>` hoặc `<picture>` | Đó là tài nguyên ảnh, không phải một tài liệu web riêng. |
| Phát tệp video có nguồn tương thích | `<video>` và `<source>` | Điều khiển media gốc, không cần một trang nhúng trung gian. |
| Phát âm thanh | `<audio>` | Điều khiển audio gốc. |
| Liên kết sang một bài viết khác | `<a href="...">` | Người dùng muốn điều hướng, không nhất thiết cần nhúng cả trang. |
| Hiển thị một đoạn mã nguồn | `<pre><code>...</code></pre>` | Nội dung là văn bản mã, không phải trang con cần chạy. |
| Hiển thị một ví dụ web độc lập có giao diện và hành vi riêng | `<iframe>` | Cần một ngữ cảnh tài liệu được nhúng. |
| Chèn một phần HTML cùng ứng dụng | Thành phần HTML/DOM bình thường | Không tự tạo tài liệu con chỉ để thay `<div>` hoặc `<section>`. |

Nếu chỉ cần hiện ba đoạn văn từ một trang khác, iframe thường quá nặng và khiến nội dung khó tích hợp vào cấu trúc đọc, tìm kiếm và tạo kiểu của trang cha. Nếu muốn một ứng dụng mini thật sự độc lập, iframe có thể là ranh giới hữu ích.

### 2.1. Nhúng không đồng nghĩa với sao chép nội dung

```html
<iframe
  src="https://example.org/minh-hoa/bieu-do"
  title="Biểu đồ minh họa"
></iframe>
```

Đoạn trên **tham chiếu tới** một URL. Nó không sao chép mã HTML của trang kia vào trang nguồn và không biến nội dung trang kia thành một phần tĩnh được lưu cùng trang cha.

Nếu dịch vụ ở URL đó đổi nội dung, chặn nhúng hoặc ngừng hoạt động, vùng iframe có thể thay đổi hoặc không dùng được. Vì vậy, nội dung chính của bài học nên được giải thích bằng **HTML trong trang cha**, thay vì để toàn bộ thông tin quan trọng chỉ tồn tại trong iframe.

## 3. `src` tải tài liệu nào?

Thuộc tính `src` cho biết URL của tài liệu sẽ được nhúng:

```html
<iframe
  src="/vi-du/danh-sach.html"
  title="Trang minh họa danh sách HTML"
></iframe>
```

URL có thể là đường dẫn tương đối hoặc tuyệt đối theo quy tắc phân giải URL của trình duyệt.

```html
<!-- Đường dẫn tương đối so với URL cơ sở của trang cha -->
<iframe src="vi-du/bieu-do.html" title="Biểu đồ"></iframe>

<!-- Đường dẫn bắt đầu từ gốc của website hiện tại -->
<iframe src="/vi-du/bieu-do.html" title="Biểu đồ"></iframe>

<!-- URL tuyệt đối đến một website khác -->
<iframe
  src="https://example.org/vi-du/bieu-do.html"
  title="Biểu đồ từ nguồn ngoài"
></iframe>
```

Các URL nêu trên chỉ là minh họa cú pháp. Tài nguyên phải tồn tại và **cho phép được nhúng** thì mới hiển thị theo ý định.

### 3.1. Nếu không có `src` thì sao?

Một iframe không có `src` không tự biết phải tải tài liệu nào. Nó có thể có tài liệu rỗng ban đầu, nhưng không tạo ra trang minh họa hữu ích chỉ từ tên thẻ.

```html
<!-- Không chỉ định nội dung cần nhúng -->
<iframe title="Vùng tài liệu chưa có nguồn"></iframe>
```

Trong trang thực tế, hãy xác định rõ tài liệu bằng `src` hoặc dùng `srcdoc` nếu cố ý tạo nội dung HTML nội tuyến.

### 3.2. Không viết `src` như một liên kết văn bản

```html
<!-- iframe: hiển thị tài liệu trong vùng lồng -->
<iframe
  src="/huong-dan/vidu.html"
  title="Ví dụ trong trang"
></iframe>

<!-- a: đưa người dùng tới địa chỉ của tài liệu -->
<a href="/huong-dan/vidu.html">Mở ví dụ trong trang riêng</a>
```

Hai phần tử thực hiện hai công việc khác nhau; trong nhiều trường hợp chúng **nên xuất hiện cùng nhau** để người dùng có cả cách xem nhúng và cách mở riêng.

## 4. `title`: đặt tên có nghĩa cho vùng iframe

Một iframe có thể là vùng tương tác nằm xen giữa các đoạn văn. Người dùng trình đọc màn hình cần biết **vùng đó đang chứa gì**, để quyết định có đi vào hay bỏ qua.

```html
<iframe
  src="/vi-du/form-dang-ky.html"
  title="Ví dụ biểu mẫu đăng ký khóa học"
  width="760"
  height="420"
></iframe>
```

`title` trên `<iframe>` cung cấp **tên truy cập** cho vùng tài liệu nhúng. Tên nên ngắn, mô tả đúng mục đích hoặc nội dung của tài liệu con.

### 4.1. Viết tên có thể phân biệt

Không nên:

```html
<iframe src="/vi-du/bieu-do-a.html" title="Iframe"></iframe>
<iframe src="/vi-du/bieu-do-b.html" title="Iframe"></iframe>
```

Người dùng khó phân biệt hai vùng.

Nên:

```html
<iframe
  src="/vi-du/bieu-do-doanh-thu.html"
  title="Biểu đồ doanh thu theo tháng"
></iframe>

<iframe
  src="/vi-du/bieu-do-don-hang.html"
  title="Biểu đồ số đơn hàng theo tháng"
></iframe>
```

Tên iframe không thay thế phần chú giải phức tạp nếu nội dung là biểu đồ dữ liệu. Cần cung cấp thông tin cốt lõi dưới dạng văn bản/bảng HTML ngoài iframe khi thích hợp.

### 4.2. `title` của iframe khác `<title>` trong tài liệu con

- `title="Biểu đồ doanh thu"` là tên gắn trên **phần tử `<iframe>` của trang cha**.
- `<title>Biểu đồ doanh thu | Báo cáo</title>` nằm trong **`<head>` của tài liệu con** và mô tả chính tài liệu con.

Một tài liệu được nhúng nên có `<title>` và cấu trúc heading của riêng nó, nhưng điều đó **không loại bỏ** nhu cầu đặt tên có ý nghĩa cho iframe trong trang cha.

### 4.3. Không dùng thuộc tính `title` để che nội dung thiết yếu

Tên iframe cho biết **đó là vùng gì**, chứ không thay toàn bộ nội dung cần học. Ví dụ, một trang giải thích cách xử lý biểu mẫu phải chứa lời giải thích trong HTML cha, không chỉ đặt `title="Hướng dẫn biểu mẫu"` lên iframe rồi coi đó là nội dung học tập.

## 5. Kích thước hiển thị và cuộn trong iframe

`width` và `height` trên iframe cung cấp kích thước gợi ý ban đầu cho vùng được nhúng:

```html
<iframe
  src="/vi-du/bang-so-lieu.html"
  title="Bảng số liệu minh họa"
  width="800"
  height="450"
></iframe>
```

Một iframe thường được trình bày như một **hộp có kích thước và vùng hiển thị riêng**. Nếu nội dung trang con dài, có thể xuất hiện cuộn trong iframe, trong khi trang cha cũng có thể cuộn. Hai vùng cuộn lồng nhau có thể gây khó chịu trên thiết bị nhỏ hoặc với người dùng bàn phím.

### 5.1. Thiết kế vùng nhúng thích ứng

Có thể dùng CSS để điều chỉnh kích thước:

```html
<iframe
  class="khung-bieu-do"
  src="/vi-du/bieu-do.html"
  title="Biểu đồ minh họa"
  width="800"
  height="450"
></iframe>
```

```css
.khung-bieu-do {
  display: block;
  width: 100%;
  max-width: 800px;
  aspect-ratio: 16 / 9;
  height: auto;
  border: 0;
}
```

`aspect-ratio` có ích khi muốn dành một vùng theo tỷ lệ 16:9. Chiều cao thực tế và khả năng thích ứng của nội dung con vẫn cần được kiểm tra: iframe không tự đổi chiều cao theo toàn bộ nội dung HTML bên trong, nhất là với trang **khác nguồn** mà trang cha không thể đọc kích thước nội dung tùy ý.

### 5.2. Đừng giả định iframe tự điều chỉnh chiều cao theo nội dung

Nếu trang con hiển thị biểu mẫu dài 900px nhưng iframe cao 300px, người dùng có thể phải cuộn **bên trong** khung. Có thể khắc phục bằng cách:

- Thiết kế trang con theo bố cục thích ứng với không gian iframe.
- Đặt chiều cao đủ lớn theo nội dung dự kiến.
- Cung cấp liên kết “Mở tài liệu trong trang riêng” để người đọc xem toàn màn hình.
- Với tài liệu con **do bạn quản lý**, cân nhắc một giao thức trao đổi kích thước an toàn qua `postMessage` khi thực sự cần.

Tránh giải pháp `document.querySelector("iframe").contentWindow.document.body.scrollHeight` cho nội dung khác nguồn; chính sách cùng nguồn sẽ ngăn việc đọc trực tiếp đó.

### 5.3. Tránh làm mất dấu focus

Nếu iframe chứa nút và liên kết, người dùng bàn phím có thể đi từ trang cha **vào tài liệu con**, sử dụng các điều khiển của tài liệu con rồi quay lại các nội dung khác. Cần kiểm tra rằng thứ tự Tab có thể dự đoán được, không có bẫy bàn phím và các điều khiển trong tài liệu con có nhãn rõ ràng.

Không mặc định đặt `tabindex="-1"` lên iframe để “sửa” vấn đề bàn phím; điều đó có thể làm người dùng khó đi vào nội dung tương tác. Cách đúng phụ thuộc mục đích nhúng và khả năng điều khiển tài liệu con.

## 6. `srcdoc`: nhúng HTML được khai báo trực tiếp

Ngoài `src`, iframe có thể dùng **`srcdoc`** để cung cấp mã HTML của tài liệu con ngay trong một thuộc tính.

```html
<iframe
  title="Trang con dùng srcdoc"
  width="560"
  height="180"
  srcdoc="<html lang='vi'><head><meta charset='utf-8'><title>Thí nghiệm</title></head><body><h2>Xin chào từ iframe</h2><p>Đây là tài liệu con.</p></body></html>"
></iframe>
```

Trong ví dụ này, người đọc có thể thấy trang con ngay cả khi không có tệp HTML riêng trên máy chủ. Trình duyệt phân tích nội dung `srcdoc` thành **một tài liệu HTML riêng**, chứ không biến các phần tử trong chuỗi đó thành con DOM bình thường của iframe ở trang cha.

### 6.1. `srcdoc` khác `src`

| Đặc điểm | `src` | `srcdoc` |
| --- | --- | --- |
| Giá trị | URL của một tài liệu | Nội dung HTML được khai báo trong thuộc tính |
| Nguồn của tài liệu con | Tài nguyên được tải theo URL | Nội dung HTML nội tuyến |
| Thường dùng khi | Nhúng tài liệu có địa chỉ riêng, ứng dụng ngoài hoặc nội dung do máy chủ phục vụ | Ví dụ nhỏ, trình diễn nội tuyến hoặc nội dung đã được chuẩn bị an toàn |
| Có phải tạo tài liệu riêng không? | Có | Có |
| Dùng `title` trên iframe không? | Có | Có |
| Rủi ro cần chú ý | Phụ thuộc tài nguyên/máy chủ, quyền nhúng, quyền riêng tư | Đặc biệt nguy hiểm nếu chèn HTML không tin cậy mà không cách ly đúng |

Khi cả `srcdoc` và `src` hiện diện, `srcdoc` có **ưu tiên** trong các trình duyệt hỗ trợ nó. Đừng viết cả hai rồi mong trình duyệt tự hợp nhất hai nguồn nội dung.

### 6.2. Cẩn trọng với HTML không tin cậy

Một lỗi thiết kế là lấy nội dung HTML do người dùng gửi rồi đưa thẳng vào `srcdoc` để chạy. Trong điều kiện thông thường, tài liệu `srcdoc` **có thể kế thừa nguồn gốc của trang nhúng** nếu không được sandbox cách ly; nội dung độc hại có thể trở thành rủi ro nghiêm trọng.

Không coi `<iframe srcdoc="...">` là công cụ lọc HTML độc hại. Nếu cần trình bày HTML không tin cậy, phải có chính sách tách biệt nguồn gốc, lọc nội dung, CSP và cấu hình sandbox thích hợp. Bài này dùng **HTML tĩnh do người biên soạn kiểm soát**, không nhận đầu vào tùy ý từ người dùng.

## 7. DOM của trang cha khác DOM của trang con

Giả sử có trang cha:

```html
<main>
  <h1>Bài thực hành HTML</h1>

  <iframe
    id="khung-vi-du"
    src="/vi-du/danh-sach.html"
    title="Trang danh sách minh họa"
  ></iframe>
</main>
```

và tài liệu `/vi-du/danh-sach.html` chứa:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ danh sách</title>
</head>
<body>
  <h1>Danh sách trong tài liệu con</h1>
  <ul>
    <li>Mục A</li>
    <li>Mục B</li>
  </ul>
</body>
</html>
```

Phía trang cha, `document.querySelectorAll("li")` **không tự truy vấn vào trong iframe**. Trình duyệt có hai đối tượng tài liệu được phân biệt.

### 7.1. Khi hai tài liệu cùng nguồn

Nếu trang cha và con **cùng origin** và không bị sandbox/chính sách khác ngăn truy cập, JavaScript của trang cha có thể truy cập tài liệu con:

```js
const iframe = document.querySelector("#khung-vi-du");

iframe.addEventListener("load", () => {
  const taiLieuCon = iframe.contentDocument;

  if (!taiLieuCon) return;

  console.log(taiLieuCon.querySelectorAll("li").length);
});
```

Trong ví dụ giả định ở trên, nếu tài liệu con tải thành công và có hai mục danh sách, kết quả là `2`.

**Đừng nhầm:** *cùng đường dẫn website* không phải tiêu chí đầy đủ của same-origin. Một **origin** được xác định bởi tổ hợp **scheme (giao thức), host (máy chủ/tên miền) và port (cổng)**. Ví dụ `https://example.org` và `http://example.org` khác origin vì giao thức khác; hai port khác nhau cũng không phải cùng origin.

### 7.2. Khi tài liệu con khác nguồn

```html
<iframe
  src="https://example.org/bao-cao"
  title="Báo cáo từ website khác"
></iframe>
```

Nếu trang cha ở một origin khác, chính sách cùng nguồn (*same-origin policy*) thường **không cho phép** trang cha đọc DOM và dữ liệu riêng tư bên trong tài liệu con bằng `contentDocument`/`contentWindow.document`.

Điều này là cơ chế bảo mật quan trọng của trình duyệt. Không dùng iframe như đường vòng để lấy dữ liệu của website khác hoặc bỏ qua giới hạn CORS/same-origin.

### 7.3. Nếu cần liên lạc giữa hai tài liệu

Các tài liệu có thể dùng `window.postMessage()` để trao đổi **thông điệp được phép**, kể cả trong tình huống khác nguồn. Tuy nhiên, phải kiểm tra nguồn gửi và định danh cửa sổ tương ứng; đừng tin bất kỳ thông điệp nào chỉ vì trang đang có iframe.

Ví dụ ý tưởng ở trang cha:

```js
const iframe = document.querySelector("#khung-bao-cao");
const originDuKien = "https://example.org";

window.addEventListener("message", (event) => {
  if (event.origin !== originDuKien) return;
  if (event.source !== iframe.contentWindow) return;

  if (event.data?.type === "READY") {
    console.log("Trang báo cáo đã sẵn sàng.");
  }
});
```

Đoạn mã chỉ minh họa **bước kiểm tra đầu vào**, chưa tạo ứng dụng trao đổi dữ liệu hoàn chỉnh. Cần thiết kế cấu trúc thông điệp, kiểm tra kiểu dữ liệu và quyền của từng hành động. Khi gửi tin tới cửa sổ khác, dùng một `targetOrigin` cụ thể thay vì `"*"` khi biết chính xác bên nhận.

**Lưu ý:** `postMessage` là công cụ liên lạc; không phải cách vô hiệu hóa same-origin policy hay quyền sandbox.

## 8. Bảo mật: `sandbox` giới hạn quyền của tài liệu nhúng

`<iframe>` có thuộc tính `sandbox` để yêu cầu trình duyệt **hạn chế khả năng** của tài liệu bên trong. Nó đặc biệt quan trọng khi cần nhúng nội dung không hoàn toàn do trang cha kiểm soát.

```html
<iframe
  src="/vi-du/noi-dung-tinh.html"
  title="Nội dung minh họa chỉ đọc"
  sandbox
  width="720"
  height="360"
></iframe>
```

Thuộc tính `sandbox` **có mặt nhưng không có token cho phép** sẽ kích hoạt nhiều hạn chế, chẳng hạn đối với script, biểu mẫu, điều hướng cấp cao và một số quyền khác, tùy đặc tả và trình duyệt. Một trang con cần JavaScript hoặc biểu mẫu có thể không còn hoạt động khi sandbox nghiêm ngặt.

### 8.1. Cấp quyền từng phần theo nhu cầu

```html
<iframe
  src="/vi-du/bieu-mau.html"
  title="Biểu mẫu minh họa có mã JavaScript"
  sandbox="allow-scripts allow-forms"
  width="760"
  height="420"
></iframe>
```

Hai token trong ví dụ diễn đạt:

- `allow-scripts`: cho phép script chạy trong giới hạn sandbox còn lại và các chính sách khác.
- `allow-forms`: cho phép gửi biểu mẫu trong giới hạn sandbox còn lại.

Không phải cứ cấp quyền script là mọi thao tác đều được phép; quyền và hành vi còn phụ thuộc các hạn chế khác và cách trang con vận hành.

### 8.2. Cẩn thận khi kết hợp `allow-scripts` với `allow-same-origin`

Đây là điểm bảo mật quan trọng:

```html
<!-- Không nên dùng tùy tiện cho nội dung cùng nguồn mà không tin cậy -->
<iframe
  src="/noi-dung-khong-tin-cay.html"
  title="Nội dung chưa được kiểm soát"
  sandbox="allow-scripts allow-same-origin"
></iframe>
```

Đối với tài liệu **cùng origin với trang cha**, cho phép đồng thời script và cùng nguồn có thể làm mất hiệu quả cách ly mong muốn: trang con có thể có khả năng tác động tới thuộc tính sandbox của iframe rồi tải lại trong những điều kiện nhất định. Đừng dùng kết hợp này như biện pháp tin cậy để chạy HTML nguy hiểm trên cùng origin.

Để nhúng nội dung không tin cậy, cần cân nhắc **origin riêng**, cấu hình quyền chặt chẽ, CSP và kiểm thử bảo mật; không chỉ dựa vào một chuỗi token sandbox.

### 8.3. `sandbox` không tự sửa mọi rủi ro

Sandbox không thay thế việc kiểm tra URL, chính sách nguồn, quy tắc nội dung, quyền riêng tư và cách xử lý thông điệp. Mỗi token cấp thêm quyền cần có lý do cụ thể; tránh sao chép một danh sách dài token từ ví dụ trên Internet mà không hiểu tác dụng.

## 9. Website được nhúng có thể từ chối iframe

Không phải URL nào mở được trong tab mới cũng cho phép hiển thị trong iframe. Máy chủ của tài liệu con có thể gửi các chính sách như:

- Header **`Content-Security-Policy` với chỉ thị `frame-ancestors`**, quy định những trang nào được phép nhúng nó.
- Header **`X-Frame-Options`**, cơ chế cũ hạn chế việc nhúng để chống các kiểu tấn công như *clickjacking*.

Nếu nguồn từ chối bị nhúng, bạn **không thể sửa chỉ bằng cách thêm `allow` hay `sandbox` ở trang cha**. Phải dùng phương thức tích hợp do nhà cung cấp hỗ trợ, được cấp quyền phù hợp, hoặc chỉ liên kết đến tài liệu thay vì nhúng.

### 9.1. Đường dẫn nhúng khác đường dẫn xem thông thường

Một dịch vụ bên ngoài có thể cung cấp URL **dành riêng cho nhúng** và các tùy chọn điều khiển. Đừng mặc định lấy URL trang chủ hoặc URL đang xem rồi đặt vào `src` sẽ tạo được trải nghiệm tương tự.

Trước khi triển khai, cần xác minh dịch vụ cho phép nhúng, điều khoản sử dụng, giới hạn quyền riêng tư và cấu hình cần thiết. Bài này không dùng một dịch vụ ngoài cụ thể để tránh phụ thuộc vào đường dẫn có thể thay đổi.

### 9.2. Chính sách bảo vệ của trang cha cũng quan trọng

Trang cha có thể dùng **CSP `frame-src`** để hạn chế các nguồn được phép tải trong iframe. Nếu trang cha chặn origin của tài liệu con, iframe cũng không thể hoạt động như mong đợi.

Phân biệt:

| Chính sách | Chủ thể thường quyết định | Ý nghĩa |
| --- | --- | --- |
| `frame-ancestors` trên tài liệu con | Máy chủ của nội dung được nhúng | Ai được phép **nhúng tài liệu này**? |
| `X-Frame-Options` trên tài liệu con | Máy chủ của nội dung được nhúng | Có được hiển thị trong frame của trang khác không, theo cơ chế cũ? |
| `frame-src` trên trang cha | Máy chủ của trang cha | Trang cha được phép **tải frame từ nguồn nào**? |
| `sandbox` trên `<iframe>` của trang cha | Tác giả trang nhúng | Nếu iframe tải được, tài liệu con bị giới hạn những khả năng nào? |

Các chính sách này có mục đích khác nhau. Một iframe có thể bị chặn bởi bất kỳ chính sách liên quan nào.

## 10. `allow` và các quyền tính năng

Thuộc tính `allow` trên iframe dùng để khai báo một số **quyền tính năng** được phép trong tài liệu con, theo cơ chế Permissions Policy và hỗ trợ của trình duyệt.

Ví dụ:

```html
<iframe
  src="/vi-du/trinh-phat.html"
  title="Trình phát video minh họa"
  allow="fullscreen"
  width="800"
  height="450"
></iframe>
```

Giá trị `allow="fullscreen"` chỉ là **một khai báo chính sách quyền**; nó không tự tạo nút toàn màn hình, không phát media và không bảo đảm quyền luôn được cấp trong mọi ngữ cảnh.

### 10.1. Không cấp mọi quyền theo thói quen

Một đoạn nhúng từ dịch vụ ngoài đôi khi có nhiều token như quyền camera, microphone, vị trí hoặc clipboard. Mỗi quyền đều có thể ảnh hưởng đến riêng tư và trải nghiệm. Chỉ cấp quyền thực sự cần thiết sau khi đã hiểu ứng dụng con và các chính sách liên quan.

### 10.2. `allow` không giống `sandbox`

- `sandbox` đặt **những hạn chế** cho tài liệu nhúng và có các token cho phép ngoại lệ.
- `allow` khai báo **quyền sử dụng tính năng** qua Permissions Policy.

Chúng không thể thay thế cho nhau. Ngoài ra, việc cấp quyền ở iframe không đủ nếu quyền còn bị hạn chế bởi trình duyệt, chính sách trang hoặc yêu cầu đồng ý của người dùng.

## 11. Hiệu năng và riêng tư khi nhúng tài liệu

Một iframe có thể tải **cả một trang web**, cùng CSS, JavaScript, ảnh, font và các yêu cầu mạng của trang con. Vì vậy, iframe thường đắt tài nguyên hơn một hình ảnh tĩnh có cùng kích thước.

### 11.1. Trì hoãn tải nội dung bên dưới vùng nhìn

```html
<iframe
  src="/vi-du/bieu-do.html"
  title="Biểu đồ minh họa bên dưới nội dung bài"
  loading="lazy"
  width="800"
  height="450"
></iframe>
```

`loading="lazy"` là gợi ý để trình duyệt trì hoãn tải iframe khi phù hợp, nhất là vùng nhúng nằm xa khỏi khung nhìn ban đầu. Không nên mặc định mọi iframe đều cần lazy loading: một bài thực hành quan trọng hiện ngay ở đầu trang có thể cần sẵn sàng sớm.

Quyết định tải còn phụ thuộc trình duyệt và các điều kiện khác, vì vậy cần đo và thử thay vì giả định `loading="lazy"` sẽ luôn trì hoãn chính xác đến lúc người dùng cuộn tới.

### 11.2. Dành chỗ trước khi tải xong

Đặt `width`, `height` hoặc CSS giữ tỷ lệ khung hình phù hợp để tránh nội dung xung quanh nhảy khi iframe xuất hiện. Điều này đặc biệt quan trọng trên trang dài có nhiều ví dụ nhúng.

```html
<iframe
  src="/vi-du/giao-dien.html"
  title="Giao diện minh họa"
  width="960"
  height="540"
  loading="lazy"
></iframe>
```

Các kích thước trên là gợi ý bố cục, không phải kích thước bắt buộc của màn hình người xem. Hãy kết hợp CSS thích ứng và kiểm tra ở thiết bị nhỏ.

### 11.3. `referrerpolicy`

Thuộc tính `referrerpolicy` cho phép kiểm soát thông tin *Referer* mà trình duyệt có thể gửi khi tải tài liệu được nhúng.

```html
<iframe
  src="https://example.org/tai-lieu"
  title="Tài liệu tham khảo"
  referrerpolicy="no-referrer"
></iframe>
```

`no-referrer` yêu cầu không gửi thông tin Referer trong yêu cầu này. Điều đó **không đồng nghĩa** iframe không tạo yêu cầu mạng, không gửi cookie theo chính sách hiện hành hoặc không cho bên nhận biết IP/thiết bị. Chính sách cookie, theo dõi bên thứ ba và các luật về quyền riêng tư cần được xét riêng.

### 11.4. Có cần nút “Tải nội dung nhúng” không?

Với iframe nặng từ bên thứ ba, một số sản phẩm trước tiên chỉ hiện **mô tả và nút chọn tải**, sau đó mới tạo iframe khi người dùng đồng ý. Đây là một chiến lược giảm tải và tăng quyền lựa chọn, nhưng yêu cầu JavaScript và thiết kế trải nghiệm rõ ràng.

Nếu áp dụng, vẫn phải giữ **liên kết ngoài** có thể dùng mà không cần script; không được để người dùng thấy một vùng trống mà không có cách mở tài liệu khi JavaScript lỗi.

## 12. Đường thay thế khi iframe không dùng được

Đây là nguyên tắc quan trọng của bài: **iframe không nên là cách duy nhất để truy cập nội dung thiết yếu**.

Giả sử một báo cáo có biểu đồ nhúng. Hãy cung cấp liên kết mở báo cáo trực tiếp:

```html
<section aria-labelledby="bao-cao">
  <h2 id="bao-cao">Báo cáo minh họa</h2>

  <p>
    Biểu đồ cho thấy xu hướng số lượt truy cập.
    Nếu không xem được vùng nhúng, hãy mở báo cáo riêng.
  </p>

  <iframe
    src="/bao-cao/bieu-do.html"
    title="Biểu đồ số lượt truy cập"
    width="800"
    height="450"
    loading="lazy"
  ></iframe>

  <p>
    <a href="/bao-cao/bieu-do.html">
      Mở biểu đồ trong trang riêng
    </a>
  </p>
</section>
```

Nếu `/bao-cao/bieu-do.html` chưa được máy chủ triển khai, **cả iframe và liên kết đều không thể mở tài liệu**; ví dụ minh họa cấu trúc, không tự tạo tài nguyên bên ngoài.

### 12.1. Vì sao liên kết nên nằm **ngoài** iframe?

Một số người viết:

```html
<iframe src="/bao-cao/bieu-do.html" title="Biểu đồ">
  <a href="/bao-cao/bieu-do.html">Mở biểu đồ</a>
</iframe>
```

Đoạn văn bên trong phần tử `<iframe>` **không phải một cơ chế dự phòng đáng tin cậy khi tài liệu nhúng bị lỗi tải hoặc bị chặn**. Trong các trình duyệt hỗ trợ iframe, nội dung trong thẻ có thể không được hiển thị theo cách bạn mong muốn, ngay cả khi nguồn bên ngoài gặp lỗi.

Thay vì trông chờ vào nội dung con của iframe, hãy đưa đường dẫn và lời giải thích **ra bên ngoài**, nơi chúng vẫn nằm trong trang cha và dễ tiếp cận:

```html
<iframe
  src="/bao-cao/bieu-do.html"
  title="Biểu đồ minh họa"
></iframe>

<a href="/bao-cao/bieu-do.html">Mở biểu đồ ở trang riêng</a>
```

### 12.2. Liên kết ngoài không thay thế giải thích nội dung

Nếu biểu đồ là nguồn duy nhất chứa dữ liệu “tháng 1: 120 lượt, tháng 2: 160 lượt”, người dùng không thể mở iframe hoặc liên kết vẫn thiếu thông tin. Với bài học hoặc báo cáo quan trọng, nên viết **kết luận, số liệu chính hoặc một bảng HTML** trong trang cha.

```html
<section aria-labelledby="so-lieu">
  <h2 id="so-lieu">Số lượt truy cập minh họa</h2>

  <table>
    <caption>Dữ liệu ví dụ theo tháng</caption>
    <thead>
      <tr>
        <th scope="col">Tháng</th>
        <th scope="col">Lượt truy cập</th>
      </tr>
    </thead>
    <tbody>
      <tr><th scope="row">Tháng 1</th><td>120</td></tr>
      <tr><th scope="row">Tháng 2</th><td>160</td></tr>
    </tbody>
  </table>

  <p>Số lượt truy cập tăng 40 lượt từ tháng 1 sang tháng 2.</p>

  <iframe
    src="/bao-cao/bieu-do.html"
    title="Biểu đồ tương tác của dữ liệu hai tháng"
    loading="lazy"
    width="760"
    height="420"
  ></iframe>

  <p>
    <a href="/bao-cao/bieu-do.html">Mở biểu đồ trong trang riêng</a>
  </p>
</section>
```

Dữ liệu trên là **giả định phục vụ học HTML**, không phải dữ liệu đo lường có thật. Nếu iframe hoặc máy chủ báo cáo lỗi, bảng và kết luận vẫn đọc được.

## 13. Ví dụ HTML hoàn chỉnh, mở được không cần máy chủ

Để thử iframe trong một tệp HTML độc lập, ta dùng `srcdoc` với nội dung tĩnh **do người biên soạn kiểm soát**. Điều này giúp thấy sự khác biệt giữa trang cha và tài liệu con ngay cả khi không có endpoint bên ngoài.

Lưu nội dung sau thành `iframe-co-ban.html` và mở bằng trình duyệt. Ở ví dụ này, nút trong iframe là nút của **tài liệu con**, không được tự động nối với ứng dụng trang cha.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành iframe</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 52rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
      line-height: 1.5;
    }

    iframe {
      display: block;
      width: 100%;
      max-width: 720px;
      height: 260px;
      border: 1px solid #888;
    }
  </style>
</head>
<body>
  <header>
    <h1>Trang cha: bài học về iframe</h1>
  </header>

  <main>
    <p>
      Khung dưới đây chứa một tài liệu HTML độc lập
      được tạo bằng thuộc tính srcdoc.
    </p>

    <section aria-labelledby="minh-hoa">
      <h2 id="minh-hoa">Khung minh họa</h2>

      <iframe
        id="khung-thuc-hanh"
        title="Tài liệu con: ví dụ danh sách ngắn"
        width="720"
        height="260"
        srcdoc="
          <!doctype html>
          <html lang='vi'>
            <head>
              <meta charset='utf-8'>
              <title>Trang con minh họa</title>
            </head>
            <body>
              <h2>Đây là tài liệu con</h2>
              <p>Danh sách được hiển thị trong iframe:</p>
              <ul>
                <li>Phân tích HTML</li>
                <li>Tạo cây DOM</li>
                <li>Hiển thị nội dung</li>
              </ul>
              <button type='button'>Nút ở tài liệu con</button>
            </body>
          </html>
        "
      ></iframe>

      <p>
        Nếu không thể dùng vùng nhúng, nội dung chính là:
        trình duyệt phân tích HTML, tạo cây DOM rồi dùng
        cấu trúc cùng tài nguyên để hiển thị trang.
      </p>
    </section>
  </main>

  <footer>
    <p>Ví dụ minh họa ngữ cảnh tài liệu được nhúng.</p>
  </footer>
</body>
</html>
```

### 13.1. Đọc cấu trúc ví dụ

Trong trang cha có:

- `<header>` và `<main>` cho cấu trúc trang chính.
- `<section>` với heading “Khung minh họa”.
- Một `<iframe>` có `title` mô tả rõ vùng nhúng.
- Đoạn văn sau iframe giải thích thông tin chính ngay trong trang cha.

Trong giá trị `srcdoc` có một tài liệu HTML khác, có `<html>`, `<head>`, `<body>`, `<h2>`, `<ul>` và `<button>` của **chính tài liệu con**.

### 13.2. Vì sao dùng dấu nháy đơn bên trong `srcdoc`?

Thuộc tính `srcdoc` trong ví dụ được bao bằng dấu nháy kép (`"`); các thuộc tính HTML bên trong chuỗi nội dung dùng dấu nháy đơn (`'`) để tránh đóng sớm giá trị `srcdoc`. Với ví dụ phức tạp hơn, cần xử lý escape ký tự và không đưa thẳng dữ liệu chưa tin cậy vào thuộc tính.

### 13.3. Trang con có tác dụng gì khi nút được nhấn?

Nút `<button type='button'>` không có xử lý JavaScript nên **chưa thực hiện thao tác ứng dụng**. Nó có chức năng minh họa: cho thấy người dùng có thể đi bằng Tab vào điều khiển thuộc tài liệu con. Không nên giới thiệu ví dụ này như một ứng dụng tương tác hoàn chỉnh.

### 13.4. Vì sao vẫn có đoạn giải thích ngoài iframe?

Nếu vì lý do nào đó vùng nhúng không sử dụng được, người đọc vẫn thấy thông điệp chính: HTML được phân tích, DOM được tạo và nội dung được hiển thị. Đây là **progressive enhancement** ở mức tài liệu: khả năng đọc thông tin không phụ thuộc hoàn toàn vào một tài nguyên nhúng.

## 14. Cách kiểm tra iframe trong DevTools

### 14.1. Kiểm tra phần tử trong DOM trang cha

Mở trang ví dụ ở mục 13 và dùng Console:

```js
const khung = document.querySelector("#khung-thuc-hanh");

console.log(khung.tagName);             // "IFRAME"
console.log(khung.getAttribute("title")); // "Tài liệu con: ví dụ danh sách ngắn"
console.log(khung.hasAttribute("srcdoc")); // true
```

Các giá trị là kết quả dự kiến đối với HTML ví dụ.

### 14.2. Kiểm tra DOM riêng của trang con

Với `srcdoc` không sandbox trong ví dụ, trang cha thường có thể đọc tài liệu con theo quyền cùng nguồn:

```js
const khung = document.querySelector("#khung-thuc-hanh");
const taiLieuCon = khung.contentDocument;

console.log(taiLieuCon?.title); // "Trang con minh họa"
console.log(taiLieuCon?.querySelectorAll("li").length); // 3
```

Việc truy cập cần thực hiện **sau khi tài liệu con đã được tạo và sẵn sàng**. Với iframe khác origin hoặc sandbox hạn chế, `contentDocument` có thể là `null` và việc đọc qua `contentWindow.document` có thể bị chặn.

### 14.3. Kiểm tra tab Network

Với iframe dùng `src`, vào DevTools → **Network** để xem:

1. Trình duyệt có gửi yêu cầu tới URL tài liệu con không?
2. Yêu cầu trả về mã thành công hay mã lỗi?
3. Có chính sách chặn frame từ máy chủ hoặc CSP không?
4. Tài liệu con còn tải CSS, ảnh hoặc script nào khác?
5. Việc đặt `loading="lazy"` có phù hợp với vị trí của iframe không?

Với `srcdoc`, không cần yêu cầu mạng để tải **HTML nội tuyến của tài liệu con**; nếu nội dung srcdoc tham chiếu ảnh/script bên ngoài thì các tài nguyên đó vẫn có thể phát sinh yêu cầu theo chính sách và quyền của tài liệu.

### 14.4. Kiểm tra bằng bàn phím và công nghệ hỗ trợ

Hãy thử:

- `Tab` đến iframe và các điều khiển trong tài liệu nhúng, nếu iframe có nội dung tương tác.
- `Shift+Tab` để quay lại những phần tử trước đó.
- Xem công nghệ hỗ trợ có công bố tên iframe từ `title` hay không.
- Kiểm tra tiêu đề, nhãn của nút, thứ bậc heading **trong tài liệu con**.
- Đảm bảo không có bẫy focus hoặc vùng cuộn khó thao tác.
- Tắt JavaScript và chặn tải tài nguyên bên ngoài: nội dung giải thích cùng liên kết thay thế ở trang cha vẫn phải dùng được.

Tùy trình duyệt và công nghệ hỗ trợ, cách vào/ra tài liệu nhúng có thể khác; cần thử trên môi trường mục tiêu thay vì suy đoán.

## 15. Sai lầm thường gặp

| Cách làm | Vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng `<iframe>` chỉ để hiển thị một ảnh JPEG | Tạo tài liệu con không cần thiết. | Dùng `<img>` hoặc `<picture>`. |
| Để `title="iframe"` hoặc bỏ `title` | Người dùng công nghệ hỗ trợ khó biết vùng nhúng là gì. | Đặt `title` mô tả nội dung/mục đích. |
| Chỉ để nội dung quan trọng trong iframe | Khi iframe lỗi, trang cha mất thông tin chính. | Cung cấp phần giải thích/bảng HTML và liên kết ngoài. |
| Đặt liên kết dự phòng chỉ trong thân iframe | Không đáng tin khi nhúng bị chặn hoặc lỗi tải. | Đặt liên kết bên ngoài iframe. |
| Nghĩ `iframe.querySelector(...)` tìm được phần tử tài liệu con | DOM con không phải DOM descendants bình thường của iframe. | Dùng `contentDocument` khi hợp lệ cùng origin; không truy cập trái phép khác origin. |
| Nghĩ `sandbox` chỉ là thuộc tính trang trí | Sandbox có thể chặn script, form và điều hướng. | Chọn hạn chế và token cần thiết sau khi hiểu nghiệp vụ. |
| Dùng `allow-scripts allow-same-origin` cho nội dung cùng nguồn không tin cậy | Có thể làm mất hiệu quả cách ly mong muốn. | Cân nhắc origin riêng và chính sách sandbox nghiêm ngặt. |
| Nghĩ `allow="fullscreen"` tự tạo nút phóng to | `allow` khai báo quyền, không tạo UI. | Tài liệu con phải triển khai hành vi phù hợp. |
| Nhúng bất kỳ website nào qua URL đang xem | Website có thể chặn iframe bằng header bảo mật. | Dùng URL nhúng được hỗ trợ hoặc liên kết trực tiếp. |
| Cho rằng iframe tự cao bằng nội dung con | Có thể xuất hiện cuộn lồng nhau khó dùng. | Thiết kế vùng hiển thị, kiểm tra responsive và cung cấp cách mở riêng. |
| Đặt mọi iframe thành `loading="lazy"` | Nội dung quan trọng đầu trang có thể xuất hiện muộn. | Chọn chính sách tải theo vị trí và tầm quan trọng. |
| Chèn HTML người dùng trực tiếp vào `srcdoc` | Rủi ro script/nội dung độc hại và quyền nguồn gốc. | Chỉ dùng nội dung tin cậy hoặc xử lý cách ly/lọc đúng. |
| Tin `iframe.onload` chứng minh nội dung thành công | Sự kiện `load` không phải phép kiểm tra đáng tin để xác nhận mọi loại lỗi tải hoặc chặn. | Kiểm tra Network, chính sách frame và đường thay thế. |
| Thêm JavaScript để thay một liên kết đơn giản | Mất lợi ích điều hướng URL, copy link và hoạt động khi script lỗi. | Dùng `<a href>` khi mục đích chỉ là mở tài liệu. |

## 16. Bài tập thực hành

### Bài 1 — Chọn phần tử phù hợp

Với từng tình huống, chọn phần tử HTML phù hợp và giải thích:

1. Hiển thị ảnh chụp màn hình của một biểu mẫu.
2. Hiển thị một **trang biểu mẫu có thể tương tác** bên trong bài học.
3. Mở một tài liệu tham khảo ở trang khác khi người dùng nhấn tên tài liệu.
4. Chèn một video từ tệp MP4 mà bạn kiểm soát.
5. Nhúng một bản đồ có giao diện phóng to/di chuyển từ dịch vụ cung cấp URL nhúng hợp lệ.

### Bài 2 — Viết iframe có phương án mở riêng

Một báo cáo có tài liệu con tại `/bao-cao/thong-ke.html`. Hãy viết:

- Heading `<h2>` giới thiệu vùng báo cáo.
- Iframe có `src`, `title` rõ nghĩa và kích thước 800 × 450.
- Một liên kết `<a>` **nằm ngoài iframe** để mở báo cáo ở trang riêng.
- Một câu tóm tắt nội dung để người đọc không phải phụ thuộc hoàn toàn vào iframe.

Giả định máy chủ có tài liệu tại URL trên.

### Bài 3 — Phân biệt hai DOM

Cho trang cha:

```html
<iframe
  id="doc-con"
  src="/vi-du/danh-sach.html"
  title="Danh sách minh họa"
></iframe>
```

Trang con chứa ba `<li>`, trang cha không có `<li>`.

Trả lời:

1. `document.querySelectorAll("li").length` chạy trong trang cha có kết quả bao nhiêu?
2. Với tài liệu cùng origin, bạn lấy DOM của trang con bằng thuộc tính nào trên iframe?
3. Nếu trang con khác origin, tại sao không được đọc trực tiếp các `<li>`?
4. Nếu hai trang cần trao đổi một trạng thái hợp lệ, có thể dùng cơ chế nào và cần kiểm tra điều gì?

### Bài 4 — Tìm lỗi về khả năng tiếp cận và dự phòng

```html
<h2>Kết quả</h2>

<iframe src="https://example.org/bao-cao" width="100%" height="200">
  <a href="https://example.org/bao-cao">Mở báo cáo</a>
</iframe>
```

Hãy nêu ít nhất ba điểm cần cải thiện, rồi viết lại bằng cách dùng thuộc tính kích thước và CSS/HTML thích hợp. Giả định URL của nhà cung cấp cho phép nhúng.

### Bài 5 — Phân biệt `src` với `srcdoc`

Một trang thử nghiệm không có máy chủ muốn hiển thị một đoạn HTML ngắn trong iframe. Hãy viết một iframe dùng `srcdoc` để hiển thị heading “Ví dụ độc lập” và đoạn văn “Tôi là tài liệu con”. Đặt `title` cho iframe.

Giải thích vì sao không nên lấy đoạn HTML tùy ý do người dùng nhập rồi gán trực tiếp vào `srcdoc` mà không áp dụng biện pháp bảo vệ phù hợp.

### Bài 6 — Tình huống chặn nhúng

Bạn đặt một trang ngoài vào `iframe.src`, nhưng vùng nhúng không hiển thị. Khi mở URL đó trong tab mới, trang vẫn chạy.

Hãy nêu:

1. Hai loại chính sách từ phía tài liệu con có thể liên quan.
2. Một chính sách phía trang cha có thể ngăn tải frame.
3. Vì sao chỉ thêm `allow="fullscreen"` không giải quyết vấn đề.
4. Một phương án giúp người đọc tiếp tục tiếp cận nội dung ngay cả khi không được phép nhúng.

---

## 17. Đáp án tự đối chiếu

### Đáp án bài 1

1. **`<img>`**, vì đây là tệp ảnh.
2. **`<iframe>`**, vì đó là tài liệu con có giao diện và tương tác riêng.
3. **`<a href="...">`**, vì mục đích là điều hướng sang tài liệu khác.
4. **`<video>`** với nguồn phù hợp, nếu nhu cầu là phát tệp media.
5. **`<iframe>`** nếu nhà cung cấp có trang nhúng được cấp phép, và nên có liên kết mở bản đồ riêng. Cần cân nhắc riêng tư và tải tài nguyên.

### Đáp án bài 2

```html
<section aria-labelledby="tieu-de-bao-cao">
  <h2 id="tieu-de-bao-cao">Báo cáo thống kê</h2>

  <p>
    Báo cáo trình bày xu hướng số liệu theo thời gian.
    Mở bản đầy đủ để xem chi tiết.
  </p>

  <iframe
    src="/bao-cao/thong-ke.html"
    title="Báo cáo thống kê tương tác"
    width="800"
    height="450"
    loading="lazy"
  ></iframe>

  <p>
    <a href="/bao-cao/thong-ke.html">
      Mở báo cáo thống kê trong trang riêng
    </a>
  </p>
</section>
```

`src` chọn tài liệu con, `title` cho biết nội dung nhúng, kích thước dự trù chỗ hiển thị. Liên kết nằm ngoài iframe và có thể dùng ngay cả khi nội dung nhúng không hiển thị. `loading="lazy"` chỉ phù hợp nếu báo cáo nằm dưới vùng nhìn ban đầu; hãy bỏ nếu cần hiện ngay.

### Đáp án bài 3

1. Kết quả **0**, vì truy vấn đang chạy trên DOM trang cha.
2. Dùng `iframe.contentDocument` (hoặc qua `contentWindow.document` khi được phép), sau khi tài liệu con sẵn sàng.
3. *Same-origin policy* hạn chế truy cập DOM của tài liệu khác origin để bảo vệ dữ liệu và quyền riêng tư.
4. Có thể dùng **`postMessage`**, nhưng phải kiểm tra `event.origin`, `event.source`, định dạng/thông tin thông điệp và dùng `targetOrigin` cụ thể khi gửi.

### Đáp án bài 4

Vấn đề gồm: iframe **thiếu `title`**; liên kết thay thế đặt **bên trong** iframe không đáng tin khi nguồn lỗi; thuộc tính `width="100%"` không đúng kiểu kích thước của thuộc tính HTML `width` — hãy dùng CSS để đặt phần trăm; chiều cao 200px có thể gây cuộn lồng nhau khó dùng; thiếu mô tả nội dung ngoài iframe.

Ví dụ sửa:

```html
<section aria-labelledby="ket-qua">
  <h2 id="ket-qua">Kết quả</h2>

  <p>
    Báo cáo minh họa gồm biểu đồ và phần mô tả số liệu.
  </p>

  <iframe
    class="khung-bao-cao"
    src="https://example.org/bao-cao"
    title="Báo cáo kết quả minh họa"
    width="800"
    height="450"
  ></iframe>

  <p>
    <a href="https://example.org/bao-cao">
      Mở báo cáo kết quả trong trang riêng
    </a>
  </p>
</section>
```

```css
.khung-bao-cao {
  width: 100%;
  max-width: 800px;
  height: 450px;
  border: 0;
}
```

Kích thước là ví dụ và cần điều chỉnh cho nội dung thực. Với trang nhỏ, cần kiểm tra cuộn trong iframe; nếu báo cáo cao/dài, cân nhắc vùng cao hơn hoặc dẫn người dùng sang trang riêng.

### Đáp án bài 5

```html
<iframe
  title="Thí nghiệm trang HTML độc lập"
  width="500"
  height="180"
  srcdoc="<h2>Ví dụ độc lập</h2><p>Tôi là tài liệu con.</p>"
></iframe>
```

`srcdoc` tạo một tài liệu HTML nhúng từ chuỗi khai báo. Nếu chuỗi được tạo từ HTML của người dùng, nội dung có thể chứa mã độc, đặc biệt nguy hiểm khi tài liệu srcdoc không được cách ly nguồn gốc. Cần cơ chế lọc/cách ly và chính sách an toàn thích hợp, không dùng trực tiếp dữ liệu chưa được tin cậy.

### Đáp án bài 6

1. **`Content-Security-Policy: frame-ancestors`** và **`X-Frame-Options`** trên tài liệu con có thể chặn nhúng.
2. **CSP `frame-src`** của trang cha có thể giới hạn nguồn được tải trong iframe.
3. `allow="fullscreen"` chỉ liên quan quyền tính năng, không thay chính sách cho phép nhúng của máy chủ.
4. Đặt **liên kết `<a href>` bên ngoài iframe** để mở tài liệu trong trang riêng; thêm tóm tắt hoặc thông tin cốt lõi trong HTML cha nếu nội dung quan trọng.

## 18. Checklist trước khi triển khai

Trước khi thêm một `<iframe>`, hãy kiểm tra:

1. **Có thực sự cần một tài liệu con không?** Nếu chỉ là ảnh, video hay đoạn văn, chọn phần tử HTML đơn giản hơn.
2. **Nguồn có hợp lệ và cho phép nhúng không?** Xác minh URL, chính sách của nhà cung cấp, CSP và điều khoản tích hợp.
3. **`title` đã diễn đạt đúng nội dung chưa?** Nếu có nhiều iframe, tên phải phân biệt được.
4. **Có cách đọc hoặc mở nội dung khi nhúng lỗi không?** Đặt đường dẫn ngoài iframe và văn bản/bảng quan trọng trong trang cha.
5. **Kích thước và cuộn có phù hợp không?** Thử cả màn hình hẹp, phóng to và tương tác bằng bàn phím.
6. **Bảo mật đúng mức chưa?** Chọn `sandbox`, `allow`, nguồn gốc và chính sách phù hợp, không cấp quyền tùy tiện.
7. **Có dữ liệu người dùng hoặc HTML không tin cậy không?** Không chèn trực tiếp vào `srcdoc` mà thiếu kiểm soát.
8. **Hiệu năng và riêng tư ra sao?** Cân nhắc `loading="lazy"`, vùng chờ, tài nguyên từ bên thứ ba và `referrerpolicy`.
9. **Hai DOM có bị nhầm lẫn không?** Không giả định có thể đọc nội dung iframe khác origin bằng JavaScript của trang cha.
10. **Đã kiểm thử điều kiện lỗi chưa?** Chặn yêu cầu iframe, thử máy chủ từ chối nhúng, tắt JavaScript và xác nhận nội dung chính vẫn dùng được.

**Ghi nhớ cốt lõi:** `<iframe>` không đơn thuần là một hộp hiển thị: nó **nhúng một tài liệu có ngữ cảnh riêng** vào tài liệu cha. Dùng đúng `src`, `title`, kích thước, chính sách bảo mật và đường tiếp cận thay thế giúp trang có thêm nội dung tương tác mà không đánh đổi ngữ nghĩa, khả năng tiếp cận hoặc khả năng đọc khi tài nguyên tải chậm hay gặp lỗi.
