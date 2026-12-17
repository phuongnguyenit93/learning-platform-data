# Mô hình nội dung, phần tử được phép lồng và các cấu trúc không hợp lệ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **mô hình nội dung** (*content model*) là gì và phân biệt nó với cách CSS hiển thị phần tử.
- Nhận diện những nhóm nội dung HTML thường gặp như *flow content*, *phrasing content*, *metadata content* và *interactive content*.
- Xác định phần tử nào có thể là con của phần tử nào trong đoạn văn, danh sách, liên kết, nút bấm, biểu mẫu, bảng và nội dung đa phương tiện.
- Phát hiện các cấu trúc lồng không hợp lệ, sửa chúng bằng HTML đúng ngữ nghĩa và dự đoán trình duyệt có thể điều chỉnh DOM ra sao.
- Kiểm tra cây DOM thực tế và tài liệu nguồn để bảo đảm trang dễ tiếp cận, có hành vi ổn định kể cả khi CSS hoặc JavaScript tải chậm.

Trong module **WEB_HTML**, tài liệu HTML cần có cấu trúc, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện đúng ngữ nghĩa. Trình duyệt phân tích HTML thành **DOM**, nên cách **lồng phần tử** ảnh hưởng không chỉ đến tính hợp lệ của mã mà còn đến cây DOM, CSS, JavaScript và công nghệ hỗ trợ tiếp cận. Chủ đề này thuộc chương **Cú pháp và lồng phần tử**.

## 1. Lồng phần tử khác với việc viết thẻ đúng dấu

Cú pháp lồng thông thường có dạng:

~~~html
<article>
  <h2>Giới thiệu HTML</h2>
  <p>HTML mô tả <strong>nội dung có ngữ nghĩa</strong>.</p>
</article>
~~~

Ở đây, `<article>` là phần tử cha của `<h2>` và `<p>`; `<strong>` nằm trong `<p>`. Trình duyệt tạo các nút tương ứng trong DOM.

Nhưng **đóng đủ thẻ chưa chắc đã hợp lệ**. Ví dụ sau có thứ tự thẻ mở/đóng cân bằng mà vẫn sai:

~~~html
<!-- KHÔNG HỢP LỆ: div không được là con của p -->
<p>
  Đoạn giới thiệu
  <div>Thông tin mở rộng</div>
</p>
~~~

Lý do không nằm ở thụt lề hay ở việc `<div>` trông như một khối. Lý do là phần tử `<p>` chỉ chấp nhận **phrasing content**; `<div>` thuộc **flow content** nhưng không thuộc phrasing content.

Hai câu hỏi khác nhau cần được trả lời khi viết HTML:

1. **Cú pháp và cấu trúc có đúng không?** Thẻ có mở/đóng đúng cách, phần tử rỗng có được dùng đúng không, các phần tử có được đặt đúng vị trí trong tài liệu không?
2. **Mô hình nội dung có cho phép quan hệ cha–con đó không?** Chẳng hạn, `<li>` phải thuộc một danh sách, `<tr>` phải nằm trong cấu trúc bảng, và `<a>` chứa liên kết không được lồng một nút bấm tương tác.

## 2. Mô hình nội dung là gì?

**Mô hình nội dung** là quy tắc của HTML quy định **những loại nút hoặc phần tử con được phép xuất hiện bên trong một phần tử**, đôi khi kèm yêu cầu về thứ tự hay ngữ cảnh. Ví dụ:

- `<p>` nhận nội dung ở mức câu chữ (*phrasing content*).
- `<div>` nhận nội dung thông thường của thân trang (*flow content*).
- `<ul>` chứa các phần tử `<li>` (ngoài một số phần tử hỗ trợ script được cho phép).
- `<table>` yêu cầu các thành phần bảng theo cấu trúc riêng.
- `<img>` là phần tử **rỗng** (*void element*), không có nội dung con.

Một phần tử có thể thuộc **nhiều nhóm nội dung cùng lúc**. Nhóm là cách HTML mô tả quy tắc lồng; chúng không tương ứng một-một với các giá trị `display` của CSS.

### 2.1. Những nhóm nội dung quan trọng

| Nhóm | Ý nghĩa | Một vài phần tử tiêu biểu |
| --- | --- | --- |
| **Metadata content** | Siêu dữ liệu và tài nguyên mô tả tài liệu, thường nằm trong `<head>`. | `<title>`, `<meta>`, `<link>`, `<style>` |
| **Flow content** | Phần lớn nội dung có thể xuất hiện trong `<body>` và các vùng chứa chung. | `<div>`, `<section>`, `<article>`, `<p>`, `<ul>`, `<table>`, `<form>` |
| **Phrasing content** | Văn bản và các thành phần ở mức câu chữ. Đây là **tập con** của flow content. | Văn bản, `<span>`, `<em>`, `<strong>`, `<code>`, `<a>`, `<img>` |
| **Heading content** | Tiêu đề biểu thị cấp bậc thông tin. | `<h1>` đến `<h6>` |
| **Sectioning content** | Những vùng nội dung có chủ đề hoặc chức năng riêng. | `<article>`, `<aside>`, `<nav>`, `<section>` |
| **Embedded content** | Nội dung được nhúng hoặc thể hiện từ tài nguyên khác. | `<img>`, `<audio>`, `<video>`, `<iframe>`, `<picture>` |
| **Interactive content** | Thành phần tương tác theo cơ chế của HTML. | `<button>`, `<select>`, `<textarea>`, `<a href="...">`, `<details>` |
| **Form-associated content** | Những phần tử có quan hệ với biểu mẫu. | `<input>`, `<button>`, `<select>`, `<textarea>`, `<fieldset>`, `<output>` |
| **Script-supporting elements** | Các phần tử hỗ trợ script/mẫu, được cho phép ở một số vị trí đặc biệt. | `<script>`, `<template>` |

Ví dụ `<img>` vừa là **embedded content**, vừa thường được xem là **phrasing content**. Vì thế một hình ảnh có thể nằm trong đoạn văn:

~~~html
<p>
  Biểu tượng trạng thái:
  <img src="status-ok.svg" alt="Thành công" width="20" height="20">
</p>
~~~

Ngược lại, `<section>` là flow content và sectioning content, nhưng **không** là phrasing content; không thể đặt trực tiếp trong `<p>`.

Nhóm **palpable content** còn dùng để mô tả các phần tử có nội dung người dùng cảm nhận được; tuy nhiên, nó không phải quy tắc duy nhất để quyết định việc lồng thẻ. Khi kiểm tra hợp lệ, hãy xem **mô hình nội dung của phần tử cha cùng các hạn chế riêng của phần tử con**.

### 2.2. “Block” và “inline” không quyết định việc lồng hợp lệ

Trong CSS, `display: block` và `display: inline` mô tả cách trình bày. Chúng **không thay đổi mô hình nội dung HTML**.

~~~html
<p>
  <span class="notice">Lưu ý quan trọng.</span>
</p>
~~~

~~~css
.notice {
  display: block;
}
~~~

`<span>` vẫn là phần tử phrasing dù được CSS hiển thị dạng khối; ví dụ **hợp lệ**. Nhưng viết `<div>` bên trong `<p>` rồi áp `display: inline` cho `<div>` **không khiến cấu trúc đó hợp lệ**.

## 3. Quy tắc lồng thường gặp

### 3.1. Tài liệu gốc, `<head>` và `<body>`

Một tài liệu HTML thường có bố cục:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Trang giới thiệu</title>
    <link rel="stylesheet" href="styles.css">
  </head>
  <body>
    <header>
      <h1>Trang giới thiệu</h1>
    </header>
    <main>
      <p>Nội dung chính có thể đọc ngay trong HTML.</p>
    </main>
  </body>
</html>
~~~

- `<head>` dành cho **siêu dữ liệu** như tiêu đề tài liệu, metadata và liên kết stylesheet; không đặt một tiêu đề nội dung `<h1>` ở đây.
- `<body>` chứa nội dung của trang; các vùng `<header>`, `<main>`, `<nav>`, `<article>` và `<footer>` giúp mô tả vai trò của nội dung.
- `<!doctype html>` là khai báo kiểu tài liệu, **không phải** một phần tử có thẻ đóng.
- `<meta>` và `<link>` là phần tử rỗng, không bao bọc nội dung con.

Lưu ý: một số phần tử hoặc thuộc tính có quy tắc ngữ cảnh đặc biệt; bảng nhóm ở mục 2 chỉ là điểm bắt đầu, không thay thế quy tắc cụ thể của từng phần tử.

### 3.2. Đoạn văn và tiêu đề

`<p>` và các tiêu đề `<h1>`–`<h6>` nhận **phrasing content**. Ví dụ hợp lệ:

~~~html
<h2>Tài liệu <em>đúng ngữ nghĩa</em></h2>
<p>
  Đọc thêm tại
  <a href="/huong-dan/html">hướng dẫn HTML</a>.
</p>
~~~

Ví dụ không hợp lệ:

~~~html
<!-- SAI: p không thể chứa ul -->
<p>
  Các mục cần học:
  <ul>
    <li>Phần tử</li>
    <li>Thuộc tính</li>
  </ul>
</p>

<!-- SAI: h2 không thể chứa p -->
<h2><p>Danh sách bài học</p></h2>
~~~

Cách sửa:

~~~html
<p>Các mục cần học:</p>
<ul>
  <li>Phần tử</li>
  <li>Thuộc tính</li>
</ul>

<h2>Danh sách bài học</h2>
~~~

`<div>` hoặc `<section>` có thể chứa đoạn văn, danh sách và tiêu đề vì nhận flow content. Khi cần gom nhiều loại nội dung, hãy **chọn phần tử cha có mô hình nội dung phù hợp**, đồng thời bảo đảm ý nghĩa của phần tử cha thực sự đúng với nội dung.

### 3.3. Danh sách `<ul>`, `<ol>` và `<li>`

Trong danh sách có thứ tự hoặc không có thứ tự, các mục trực tiếp là `<li>` (ngoài phần tử hỗ trợ script được phép). Văn bản, `<p>` và danh sách con nên nằm **bên trong `<li>`**.

~~~html
<ul>
  <li>
    <strong>HTML</strong>
    <p>Xác định cấu trúc tài liệu.</p>
    <ul>
      <li>Tiêu đề</li>
      <li>Biểu mẫu</li>
    </ul>
  </li>
  <li>CSS</li>
</ul>
~~~

Không hợp lệ:

~~~html
<!-- SAI: danh sách con đặt trực tiếp trong ul cha -->
<ul>
  <li>HTML</li>
  <ul>
    <li>Biểu mẫu</li>
  </ul>
</ul>

<!-- SAI: đoạn văn là con trực tiếp của ul -->
<ul>
  <p>Các chủ đề:</p>
  <li>HTML</li>
</ul>
~~~

Sửa bằng cách đưa `<ul>` con và đoạn `<p>` vào `<li>` thích hợp, hoặc đặt đoạn giới thiệu **trước** danh sách cha nếu nó không phải một mục.

Danh sách mô tả `<dl>` có cấu trúc khác: các nhóm thuật ngữ `<dt>` đi với mô tả `<dd>`; không dùng `<li>` để thay cho `<dt>` hoặc `<dd>`.

~~~html
<dl>
  <dt>DOM</dt>
  <dd>Cây đối tượng đại diện tài liệu HTML.</dd>
  <dt>CSS</dt>
  <dd>Ngôn ngữ mô tả cách trình bày.</dd>
</dl>
~~~

### 3.4. Liên kết `<a>` và mô hình nội dung trong suốt

`<a>` là ví dụ điển hình của **transparent content model** (*mô hình nội dung trong suốt*). Nói đơn giản: loại nội dung bên trong `<a>` thường phải hợp lệ **ở vị trí mà chính `<a>` đang đứng**.

Trong đoạn văn, liên kết có thể chứa nội dung phrasing:

~~~html
<p>
  <a href="/docs">
    <strong>Xem tài liệu</strong>
  </a>
</p>
~~~

Trong một vùng cho phép flow content, liên kết có thể bao bọc nhiều loại nội dung hơn:

~~~html
<div>
  <a href="/khoa-hoc/html">
    <h2>Khóa HTML cơ bản</h2>
    <p>Xem nội dung và lộ trình học.</p>
  </a>
</div>
~~~

Nhưng liên kết `<a href="...">` **không được chứa** một `<a>` khác, nội dung tương tác như `<button>`, hoặc phần tử con được gán thuộc tính `tabindex`. Ví dụ sai:

~~~html
<!-- SAI: phần tử tương tác lồng trong liên kết -->
<a href="/dang-ky">
  Đăng ký
  <button type="button">Xác nhận</button>
</a>
~~~

Hãy dùng liên kết để **đi tới địa chỉ** và nút bấm để **thực hiện hành động**; tách chúng khi có hai mục đích khác nhau:

~~~html
<a href="/dang-ky">Mở trang đăng ký</a>
<button type="button" id="show-help">Hiện trợ giúp</button>
~~~

Mô hình “trong suốt” **không có nghĩa là muốn lồng gì cũng được**. Ngoài điều kiện từ phần tử cha, các phần tử như `<a>` còn có những cấm đoán riêng.

### 3.5. Nút bấm `<button>`, nhãn `<label>` và biểu mẫu `<form>`

Nội dung thông thường trong `<button>` là phrasing content, nhưng không được lồng nội dung tương tác bên trong:

~~~html
<!-- ĐÚNG -->
<button type="submit">
  <span>Gửi đăng ký</span>
</button>

<!-- SAI: button lồng button -->
<button type="button">
  Mở
  <button type="button">Đóng</button>
</button>
~~~

Không được đặt phần tử con có `tabindex` bên trong `<button>`. Ngay cả khi CSS khiến nút con “trông bình thường”, cấu trúc vẫn sai và điều hướng bàn phím có thể trở nên khó đoán.

Với biểu mẫu, chọn đúng nơi chứa từng điều khiển:

~~~html
<form action="/dang-ky" method="post">
  <fieldset>
    <legend>Thông tin liên hệ</legend>

    <label for="email">Email</label>
    <input id="email" name="email" type="email" required>

    <button type="submit">Đăng ký</button>
  </fieldset>
</form>
~~~

Trong ví dụ này:

- `<form>` nhận flow content như `<fieldset>`, nhãn và điều khiển.
- `<fieldset>` nhóm các điều khiển liên quan; `<legend>` đặt tên nhóm.
- `<label for="email">` gắn với điều khiển có `id="email"`, giúp người dùng kích hoạt trường nhập và giúp công nghệ hỗ trợ hiểu tên trường.
- `<form>` **không được chứa một `<form>` khác**. Cấu trúc biểu mẫu lồng nhau là không hợp lệ; trình duyệt có thể bỏ qua thẻ `<form>` bên trong khi phân tích HTML.

Một `<label>` cũng có giới hạn riêng: không chứa `<label>` khác; không chứa các phần tử *labelable* khác ngoài điều khiển mà nhãn ấy gắn tới. Tránh cho các điều khiển tương tác không liên quan nằm trong nhãn.

Sai:

~~~html
<label for="email">
  Email
  <input id="email" name="email" type="email">
  <button type="button">Trợ giúp</button>
</label>
~~~

Sửa bằng cách tách nút hỗ trợ ra ngoài nhãn, như mẫu biểu mẫu đúng ở trên.

### 3.6. Bảng `<table>` có cấu trúc riêng

Một bảng dữ liệu không phải vùng chứa bất kỳ phần tử nào theo ý muốn. Những thành phần phổ biến là `<caption>`, `<thead>`, `<tbody>`, `<tfoot>`, `<tr>`, `<th>` và `<td>`; cấu trúc và thứ tự của chúng phải tuân thủ quy tắc bảng.

~~~html
<table>
  <caption>Danh sách bài học</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML căn bản</th>
      <td>30 phút</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>45 phút</td>
    </tr>
  </tbody>
</table>
~~~

- `<tr>` biểu diễn một hàng; `<th>` và `<td>` là các ô trong hàng.
- Bên trong `<td>` hoặc `<th>` có thể có nội dung thông thường phù hợp (chẳng hạn `<p>`, `<a>` hoặc danh sách).
- Không đặt `<div>` hay `<p>` làm **con trực tiếp** của `<table>` hoặc `<tr>`.
- `<caption>` mô tả bảng. Thuộc tính `scope` của `<th>` giúp xác định quan hệ tiêu đề với hàng/cột.

Ví dụ không hợp lệ:

~~~html
<!-- SAI: một div nằm trực tiếp trong table -->
<table>
  <div>Thông tin phụ</div>
  <tr><td>Giá trị</td></tr>
</table>
~~~

Đưa phần thông tin đó **ra ngoài bảng** hoặc **vào một ô thích hợp**, tùy ý nghĩa nội dung.

Một điểm dễ gây nhầm: mã `<table><tr><td>A</td></tr></table>` là cách viết được HTML cho phép trong ngữ cảnh thông thường, nhưng khi trình duyệt dựng DOM, thường sẽ thấy `<tbody>` được **chèn ngầm** để bao quanh `<tr>`. Điều đó khác với lỗi đặt `<div>` trực tiếp trong bảng.

### 3.7. Hình ảnh, nội dung đa phương tiện và các phần tử có thứ tự đặc biệt

`<img>` là phần tử rỗng, nên **không** chứa chú thích dưới dạng con. Muốn ghép ảnh với chú thích, dùng `<figure>` và `<figcaption>`:

~~~html
<figure>
  <img
    src="dom-tree.png"
    alt="Cây DOM gồm nút html, head và body"
    width="800"
    height="500">
  <figcaption>Các nút chính trong một tài liệu HTML.</figcaption>
</figure>
~~~

`<figcaption>` nằm ở đầu hoặc cuối nội dung của `<figure>`, tối đa một phần tử chú thích.

Với `<picture>`, các `<source>` cung cấp lựa chọn nguồn ảnh, tiếp theo phải có `<img>`:

~~~html
<picture>
  <source srcset="banner.webp" type="image/webp">
  <img
    src="banner.jpg"
    alt="Minh họa trình duyệt phân tích HTML"
    width="960"
    height="360">
</picture>
~~~

`<audio>` và `<video>` có thể dùng `<source>`, `<track>` và nội dung dự phòng theo quy tắc riêng. Những phần tử nguồn `<source>` và phụ đề `<track>` là phần tử rỗng. Đối với `<details>`, phần tử `<summary>` dùng làm nhãn mở/đóng và phải được đặt ở **đầu** nội dung phù hợp của `<details>`:

~~~html
<details>
  <summary>Xem giải thích thêm</summary>
  <p>Trình duyệt xây dựng DOM khi phân tích mã HTML.</p>
</details>
~~~

`<summary>` không phải một tiêu đề chung tùy ý chuyển đi đâu cũng được trong `<details>`. Mô hình nội dung có thể quy định **cả vị trí lẫn loại phần tử con**.

## 4. Phần tử rỗng và thẻ tự đóng

Một số phần tử HTML **không được có nội dung con hoặc thẻ đóng** (*void elements*), chẳng hạn:

| Phần tử | Mục đích |
| --- | --- |
| `<br>` | Ngắt dòng có ý nghĩa trong nội dung. |
| `<hr>` | Chuyển chủ đề giữa các đoạn nội dung. |
| `<img>` | Hình ảnh. |
| `<input>` | Điều khiển nhập liệu. |
| `<meta>`, `<link>` | Siêu dữ liệu và liên kết tài nguyên. |
| `<source>`, `<track>` | Nguồn media và thông tin phụ trợ. |
| `<area>`, `<col>`, `<embed>`, `<wbr>` | Những mục đích đặc thù khác. |

Ví dụ:

~~~html
<p>Dòng thứ nhất<br>Dòng thứ hai</p>
<img src="logo.svg" alt="Logo của trang" width="120" height="50">
~~~

Không viết `<img>Chú thích</img>` hoặc `<input></input>` như thể chúng là vùng chứa. Đặc biệt, **dấu gạch chéo ở cuối thẻ mở không tự đóng mọi phần tử HTML**:

~~~html
<!-- SAI kỳ vọng trong HTML thông thường: section không tự đóng -->
<section/>
<p>Nội dung phía sau</p>
~~~

Khi tài liệu được phân tích theo cú pháp **HTML** (`text/html`), dấu `/` trên thẻ mở của phần tử HTML **không rỗng** như `<section>` bị bỏ qua về ý nghĩa tự đóng; `<section>` vẫn mở, nên đoạn văn phía sau có thể trở thành con của nó. Ngược lại, các quy tắc XML/XHTML là một chế độ phân tích khác. Viết rõ cặp `<section>...</section>` để tránh hiểu sai DOM.

## 5. Trình duyệt xử lý HTML lồng sai như thế nào?

Trình duyệt có **thuật toán phân tích HTML để khôi phục từ nhiều lỗi**, nhằm tiếp tục hiển thị tài liệu. Điều đó không đồng nghĩa mã nguồn sai sẽ được biến thành cấu trúc bạn mong muốn.

### 5.1. Tự kết thúc `<p>` khi gặp cấu trúc không phù hợp

Mã nguồn:

~~~html
<p>Giới thiệu <div>Chi tiết</div></p>
~~~

Khi parser gặp `<div>`, nó kết thúc đoạn `<p>` đang mở. Sau đó, thẻ đóng `</p>` cuối có thể tạo thêm một đoạn rỗng khi parser khôi phục lỗi. DOM thu được có thể tương đương:

~~~html
<p>Giới thiệu </p>
<div>Chi tiết</div>
<p></p>
~~~

Vì vậy, CSS chọn `p > div` hoặc JavaScript dùng `document.querySelector("p div")` sẽ **không tìm được cấu trúc mong đợi** từ mã nguồn ban đầu.

### 5.2. Parser có thể tự đóng mục danh sách hoặc chèn cấu trúc bảng

Ví dụ mã nguồn thiếu `</li>`:

~~~html
<ul>
  <li>HTML
  <li>CSS
</ul>
~~~

Parser có thể hiểu mục `<li>` thứ hai là điểm bắt đầu một mục mới và đóng mục trước. Một số **thẻ kết thúc có thể được bỏ qua hợp lệ** trong những điều kiện nhất định theo cú pháp HTML; tuy nhiên, khi đang học hoặc phối hợp nhóm, viết thẻ đóng rõ ràng thường dễ đọc và ít gây nhầm hơn.

Với bảng, parser có thể tự chèn `<tbody>` hoặc chuyển một số nút không hợp lệ ra ngoài vị trí bảng (*foster parenting*). Vì thế, kiểm tra **DOM thực tế** quan trọng hơn suy đoán từ thụt lề mã nguồn.

### 5.3. Trình duyệt hiển thị được không có nghĩa là hợp lệ

Bốn điều cần phân biệt:

1. **HTML nguồn:** chuỗi ký tự bạn viết hoặc máy chủ gửi.
2. **DOM sau khi phân tích:** cây nút mà trình duyệt thực sự tạo.
3. **Cách hiển thị:** phần hình ảnh trên màn hình, có thể bị CSS thay đổi.
4. **Tính hợp lệ và ngữ nghĩa:** cấu trúc có tuân mô hình nội dung và thể hiện đúng vai trò hay không.

JavaScript cũng có thể sửa DOM sau khi tải trang; một thao tác DOM API có thể tạo ra cây không phù hợp quy tắc nội dung dù parser HTML thông thường đã sửa dạng tương tự trong chuỗi nguồn. Vì thế, **DOM dựng được** vẫn không bảo đảm **HTML đúng mô hình nội dung**.

Nesting sai có thể gây hậu quả thực tế: CSS không áp đúng phần tử con, bộ chọn JavaScript trả về `null` hoặc chọn sai, thứ tự lấy nét không như dự kiến, trình đọc màn hình nhận thông tin mâu thuẫn, và một số phần biểu mẫu có thể hoạt động khác mong muốn.

## 6. Ví dụ sửa cấu trúc sai thành trang có ngữ nghĩa

Hãy xem một đoạn mã dễ gặp khi người mới học muốn tạo thẻ thông tin khóa học:

~~~html
<!-- PHIÊN BẢN SAI -->
<main>
  <p>
    <h1>Khóa học HTML</h1>
    <ul>
      <li>Cú pháp</li>
      <li>Lồng phần tử</li>
    </ul>
  </p>

  <a href="/ghi-danh">
    <button>Ghi danh</button>
  </a>

  <form action="/tim-kiem" method="get">
    <form action="/loc" method="get">
      <input name="q">
    </form>
  </form>
</main>
~~~

Các vấn đề: `<p>` không chứa được tiêu đề và danh sách; `<a>` có nội dung tương tác `<button>`; hai `<form>` bị lồng nhau; trường tìm kiếm thiếu nhãn. Bản sửa sau sử dụng rõ vai trò nội dung và giữ hành vi cơ bản hoạt động bằng HTML:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Khóa học HTML</title>
  </head>
  <body>
    <main>
      <article>
        <h1>Khóa học HTML</h1>
        <p>Học cách viết tài liệu có cấu trúc và ngữ nghĩa.</p>

        <section aria-labelledby="outline-heading">
          <h2 id="outline-heading">Nội dung khóa học</h2>
          <ul>
            <li>Cú pháp HTML</li>
            <li>Lồng phần tử đúng quy tắc</li>
          </ul>
        </section>

        <p>
          <a href="/ghi-danh">Mở trang ghi danh</a>
        </p>
      </article>

      <form action="/tim-kiem" method="get" role="search">
        <label for="search-query">Tìm bài học</label>
        <input
          id="search-query"
          name="q"
          type="search"
          required>
        <button type="submit">Tìm</button>
      </form>
    </main>
  </body>
</html>
~~~

Nếu máy chủ triển khai các URL `/ghi-danh` và `/tim-kiem`, liên kết và biểu mẫu có thể hoạt động không cần JavaScript. Trang vẫn giữ thứ tự nội dung có thể đọc được khi CSS chưa tải. Các nhóm `<article>`, `<section>`, `<ul>` và `<form>` phản ánh ý nghĩa thực tế thay vì chỉ dùng để dàn trang.

## 7. Bảng nhận diện nhanh cấu trúc không hợp lệ

| Cấu trúc có vấn đề | Nguyên nhân | Hướng sửa |
| --- | --- | --- |
| `<p><div>...</div></p>` | `<p>` chỉ cho phép phrasing content. | Đóng `<p>` rồi mới mở `<div>`. |
| `<h2><p>...</p></h2>` | Tiêu đề nhận phrasing content, không chứa `<p>`. | Đặt văn bản trực tiếp trong `<h2>`. |
| `<ul><p>...</p><li>...</li></ul>` | `<p>` không là mục trực tiếp hợp lệ của `<ul>`. | Đặt `<p>` bên ngoài danh sách hoặc trong `<li>`. |
| `<ul><ul>...</ul></ul>` | Danh sách con cần nằm trong một mục `<li>`. | `<ul><li>...<ul>...</ul></li></ul>`. |
| `<a href="/x"><button>...</button></a>` | Lồng thành phần tương tác trong liên kết. | Dùng `<a>` hoặc `<button>` đúng mục đích; nếu cần cả hai, tách thành phần riêng. |
| `<button><a href="/x">...</a></button>` | Nội dung tương tác nằm trong nút. | Dùng liên kết nếu mục đích là điều hướng. |
| `<form><form>...</form></form>` | Cấm biểu mẫu lồng nhau. | Dùng một biểu mẫu hoặc các biểu mẫu anh em. |
| `<table><div>...</div>...</table>` | `<table>` có cấu trúc con chuyên biệt. | Đặt `<div>` ngoài bảng hoặc trong `<td>` phù hợp. |
| `<head><h1>...</h1></head>` | Nội dung hiển thị không thuộc metadata của `<head>`. | Đưa `<h1>` vào `<body>`. |
| `<img>mô tả</img>` | `<img>` là phần tử rỗng. | Dùng `alt` cho văn bản thay thế, `<figcaption>` cho chú thích. |
| `<details><p>...</p><summary>...</summary></details>` | `<summary>` phải xuất hiện trước nội dung chi tiết còn lại. | Đặt `<summary>` đầu tiên trong `<details>`. |

Bảng trên là các trường hợp tiêu biểu, không phải toàn bộ quy tắc HTML. Với cấu trúc đặc biệt, hãy kiểm tra mô hình nội dung và những giới hạn riêng của chính phần tử đó.

## 8. Cách kiểm tra khi phát triển

1. **Đọc theo cặp cha–con.** Với từng phần tử cha, tự hỏi: “Nó cho phép nhóm nội dung nào? Có ràng buộc về thứ tự, số lượng hoặc hậu duệ không?” Kiểm tra thêm ngữ cảnh cha của phần tử con.
2. **So sánh View Source với DevTools → Elements.** Nếu DOM khác HTML nguồn, tìm xem parser đã tự đóng `<p>`, tự thêm `<tbody>` hoặc xử lý lồng thẻ sai hay chưa.
3. **Dùng trình kiểm tra HTML (HTML validator).** Tìm lỗi về vị trí và mô hình nội dung ngay cả khi giao diện có vẻ bình thường. Một số quy tắc liên quan ngữ cảnh và mối quan hệ giữa các phần tử không thể phát hiện chỉ bằng xem hình thức.
4. **Kiểm thử không có CSS/JavaScript.** Thử tắt stylesheet hoặc chặn script trong DevTools: tiêu đề, danh sách, liên kết và biểu mẫu thiết yếu có còn đọc, dùng được không? Việc dùng HTML đúng ngữ nghĩa giúp tạo nền tảng này.
5. **Kiểm thử bàn phím và tên điều khiển.** Dùng phím Tab, Enter/Space và kiểm tra nhãn nhập liệu. Tránh lồng điều khiển tương tác làm thứ tự lấy nét hoặc khả năng kích hoạt khó đoán.

Một lỗi phổ biến khi gỡ rối là dùng CSS hoặc JavaScript để “vá” bề ngoài của HTML sai. Hãy sửa **cấu trúc và mô hình nội dung** trước, sau đó mới chỉnh cách trình bày và hành vi.

## 9. Bài tập tự luyện

**Bài 1 — Đánh giá và giải thích.** Các đoạn sau hợp lệ hay không? Nếu sai, hãy chỉ ra quan hệ cha–con có vấn đề.

~~~html
<!-- A -->
<p>Học <strong>HTML</strong> mỗi ngày.</p>

<!-- B -->
<h3><span>Mục tiêu học tập</span></h3>

<!-- C -->
<p>Chủ đề: <section>Biểu mẫu</section></p>

<!-- D -->
<ol>
  <li>HTML</li>
  <li>CSS
    <ol><li>Chọn phần tử</li></ol>
  </li>
</ol>

<!-- E -->
<button type="button"><span>Mở chi tiết</span></button>
~~~

**Bài 2 — Sửa cấu trúc danh sách và biểu mẫu.** Cho mã nguồn:

~~~html
<ul>
  <li>Đăng nhập</li>
  <p>Các cách khác</p>
  <li>Khôi phục mật khẩu</li>
</ul>

<form action="/login" method="post">
  <label>Tên tài khoản</label>
  <input id="username" name="username">
  <button type="submit">Đăng nhập</button>
</form>
~~~

Hãy sửa để danh sách có cấu trúc hợp lệ, đồng thời nhãn được liên kết rõ với điều khiển. Không cần thay đổi URL xử lý biểu mẫu.

**Bài 3 — Dự đoán DOM.** Cho mã nguồn:

~~~html
<p>Xin chào <div>Thế giới</div></p>
~~~

Hãy giải thích vì sao cây DOM có thể không có một `<div>` bên trong `<p>`, và vì sao một bộ chọn CSS `p > div` không khớp được phần tử như người viết dự kiến.

<details>
<summary><strong>Gợi ý tự đối chiếu</strong></summary>

- **Bài 1:** A, B, D và E hợp lệ theo mô hình nội dung liên quan. C sai vì `<section>` không phải phrasing content; đưa `<section>` ra ngoài `<p>`.
- **Bài 2:** Chuyển đoạn “Các cách khác” ra trước `<ul>` hoặc vào một `<li>` có ý nghĩa; đổi nhãn thành `<label for="username">Tên tài khoản</label>` để khớp `id="username"`.
- **Bài 3:** Parser kết thúc `<p>` khi gặp `<div>` và có thể thêm `<p>` rỗng từ thẻ đóng còn lại; vì vậy DOM không có quan hệ con `p > div`.

</details>

## Ghi nhớ

**Mô hình nội dung** là tập quy tắc xác định phần tử nào được xuất hiện ở đâu và trong quan hệ cha–con nào. Hãy dùng **phrasing content** trong đoạn văn và tiêu đề; đặt danh sách con trong `<li>`; tôn trọng cấu trúc chuyên biệt của bảng, biểu mẫu, nhãn, liên kết và media; ghi nhớ các phần tử rỗng không có nội dung con. Trình duyệt có thể tự phục hồi HTML sai nhưng DOM thu được không nhất thiết giống ý định ban đầu. Viết HTML hợp lệ giúp CSS, JavaScript và công nghệ hỗ trợ tiếp cận hoạt động dễ dự đoán hơn, kể cả khi tài nguyên khác tải chậm hoặc gặp lỗi.

