# Xây dựng bài viết có metadata, mục lục và cấu trúc tiêu đề

Một bài viết trên web không chỉ là nhiều đoạn văn đặt nối tiếp nhau. Người đọc cần biết **bài viết nói về gì**, **đang ở phần nào**, **có thể nhảy đến nội dung cần đọc ra sao** và **nguồn thông tin có đáng hiểu, đáng tin hay không**. Trình duyệt, công cụ tìm kiếm và công nghệ hỗ trợ cũng cần những dấu hiệu nhất quán để diễn giải tài liệu.

HTML cung cấp các thành phần nền tảng cho nhiệm vụ này:

- **Metadata của tài liệu** trong `<head>`: ngôn ngữ, bộ mã ký tự, tiêu đề tab, mô tả và thông tin hiển thị trên thiết bị di động.
- **Cấu trúc bài viết** trong `<main>` và `<article>`, kèm `<header>`, các phần nội dung, `<figure>` và `<footer>` khi phù hợp.
- **Hệ thống tiêu đề** từ `<h1>` đến `<h6>` để diễn đạt thứ bậc ý tưởng.
- **Mục lục** bằng `<nav>` và những liên kết fragment `href="#..."` đến các ID duy nhất trong bài.
- **Thông tin biên tập** như tên tác giả, ngày xuất bản dùng `<time datetime>`, tài liệu tham khảo và cập nhật nội dung.

Bài học thuộc chương **Mẫu trang và thực hành** của module **WEB_HTML**. Module hướng tới xây dựng tài liệu HTML **đúng ngữ nghĩa, dễ tiếp cận** qua cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Bài này triển khai một **dự án trang bài viết hoàn chỉnh**, không phụ thuộc JavaScript để mở mục lục hoặc đọc nội dung.

Sau khi học, bạn có thể:

1. Phân tích yêu cầu của bài viết thành **tiêu đề chính, mục lớn, mục nhỏ và mục lục**.
2. Viết metadata cơ bản đúng vị trí và phân biệt `<title>`, `<h1>`, `<meta name="description">`.
3. Dùng `<main>`, `<article>`, `<header>`, `<section>`, `<nav>` và `<footer>` đúng mục đích.
4. Xây hệ thống `h1`–`h3` có trật tự, không chọn cấp heading chỉ vì cỡ chữ.
5. Viết mục lục với `href="#id"` trỏ chính xác đến ID duy nhất, hoạt động không cần script.
6. Thêm ngày cập nhật, trích dẫn, hình/figure và liên kết tài liệu tham khảo có ý nghĩa.
7. Đánh giá khả năng tiếp cận, metadata, validator, hành vi fragment, màn hình nhỏ và tình trạng mất tài nguyên.
8. Thực hiện bài tập xây một trang riêng, tự chấm theo tiêu chí và nhận biết những lỗi thường gặp.

## 1. Đầu bài dự án và sản phẩm cần hoàn thành

Giả sử bạn đang làm một trang bài viết hướng dẫn người mới học HTML. Chủ đề mẫu:

> **Xây dựng trang HTML dễ đọc và dùng được khi mạng chậm**

Đây là **dữ liệu minh họa cho bài học**, không phải thông tin xuất bản thật của một tổ chức. Chúng ta muốn người đọc:

- Biết ngay tên bài viết khi nhìn tab, kết quả tìm kiếm hoặc tiêu đề trên trang.
- Đọc đoạn giới thiệu trước khi đi vào chi tiết.
- Dùng mục lục nhảy đến **Nền tảng HTML**, **Liên kết và mục lục**, **Tải tài nguyên bền vững** hoặc **Danh sách kiểm tra**.
- Trong mỗi mục lớn, tìm được một số mục con bằng heading đúng cấp.
- Đọc ngày xuất bản/cập nhật dưới dạng dễ hiểu, và mở tài liệu tham khảo khi cần.
- Vẫn đọc được bài, nhảy giữa các phần và quay lại mục lục khi **JavaScript bị tắt**.
- Khi CSS hoặc ảnh không tải, nội dung thiết yếu và thứ tự đọc vẫn rõ ràng.

### 1.1. Các sản phẩm đầu ra

| Sản phẩm | Tiêu chí quan sát |
| --- | --- |
| Tài liệu HTML đầy đủ | Có doctype, `html`, `head`, `body`, mã hóa UTF-8. |
| Metadata nền tảng | `lang="vi"`, `title`, `description`, `viewport` đúng mục đích. |
| Bài viết có ngữ nghĩa | Một vùng `main` chính và một `article` tự chứa. |
| Dàn ý heading | Một tiêu đề bài chính `h1`, các phần `h2`, mục con `h3` khi cần. |
| Mục lục hoạt động | Một `nav` có tên, các liên kết fragment và ID đích duy nhất. |
| Thông tin biên tập | Có tác giả giả định, ngày bằng `time[datetime]` và nguồn tham khảo nếu có. |
| Khả năng sử dụng | Bàn phím, zoom, màn hình nhỏ, không JS và tài nguyên lỗi không làm mất nội dung chính. |
| Kiểm tra | HTML checker, DevTools và kiểm tra thủ công cho các hành vi không tự động kết luận được. |

**Tiêu chí quan trọng:** Một trang có nhiều thẻ `h2` và mục lục nhìn đẹp **chưa đủ**. Mối quan hệ giữa tiêu đề, nội dung và liên kết phải có ý nghĩa và hoạt động thực sự.

### 1.2. Ranh giới của bài thực hành

Trang mẫu không cần cơ sở dữ liệu, framework JavaScript, API hoặc máy chủ đăng nhập. Có thể lưu một file `article.html` rồi mở để xem phần lớn hành vi, vì các liên kết fragment nội bộ là HTML chuẩn.

Một số đường dẫn ngoài trong các ví dụ bổ sung có thể chỉ là giả định. **Không đưa URL chưa triển khai vào trang xuất bản thực**; thay bằng đường dẫn hoặc tài nguyên mà bạn quản lý.

## 2. Lập dàn ý nội dung trước khi viết HTML

Cách dễ nhất để tạo cấu trúc heading tốt là bắt đầu với **dàn ý nội dung**, không phải các class CSS.

Dàn ý cho bài mẫu:

```text
Bài viết: Xây dựng trang HTML dễ đọc và dùng được khi mạng chậm
|
+-- Giới thiệu bài viết
|
+-- Mục lục
|
+-- 1. Nền tảng HTML ngữ nghĩa
|   +-- 1.1. Tiêu đề và dàn ý
|   +-- 1.2. Landmark và cấu trúc bài viết
|
+-- 2. Liên kết và mục lục
|   +-- 2.1. Tên liên kết có ý nghĩa
|   +-- 2.2. Điều hướng tới fragment
|
+-- 3. Tải tài nguyên bền vững
|   +-- 3.1. Hình minh họa có phương án thay thế
|   +-- 3.2. Không phụ thuộc JavaScript
|
+-- 4. Danh sách kiểm tra
|
+-- Nguồn tham khảo
|
+-- Thông tin biên tập và liên kết quay lại đầu bài
```

Từ dàn ý trên, ta suy ra:

- Tên bài viết là **`<h1>`**.
- Những mục chính là **`<h2>`**.
- Những phần con thuộc một mục `h2` dùng **`<h3>`**.
- Mục lục có heading riêng và liên kết đến những mục chính, có thể thêm mục con nếu bài dài.
- Thông tin tác giả/ngày là metadata **hiển thị được** trong phần header của bài, không thay tiêu đề bài.

### 2.1. Dàn ý phải phản ánh câu hỏi của người đọc

Một bài viết hướng dẫn thường dễ tìm thông tin hơn nếu heading mô tả **vấn đề hoặc hành động cụ thể**:

| Mơ hồ | Có ích hơn |
| --- | --- |
| “Tổng hợp” | “Kiểm tra cấu trúc heading trước khi xuất bản” |
| “Nội dung khác” | “Điều hướng bằng mục lục và liên kết fragment” |
| “Phần 3” | “Giữ ảnh và liên kết hoạt động khi mạng chậm” |
| “Thông tin” | “Ngày cập nhật và nguồn tham khảo” |

Cấp heading chỉ diễn đạt **quan hệ ý tưởng**, không phải mức độ quan trọng của công ty hoặc độ to chữ.

### 2.2. Đừng đặt mục lục trước khi biết phần đích

Nếu người biên tập thêm một mục `h2` mới, mục lục cần được cập nhật. Nếu đổi tên hoặc ID của mục, các liên kết cũ có thể gãy.

Một quy trình hợp lý:

1. Lập dàn ý.
2. Viết heading cùng ID ổn định.
3. Tạo mục lục dựa trên ID đã có.
4. Thêm nội dung bên dưới mỗi heading.
5. Kiểm tra từng link tới đúng đích.
6. Mỗi lần biên tập dàn ý, đối chiếu mục lục lần nữa.

## 3. Metadata của tài liệu trong head

`<head>` chứa metadata và tham chiếu tài nguyên của tài liệu, **không phải nơi đặt phần nội dung bài viết hiển thị cho người đọc**.

Một phần `head` cơ bản:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">

  <title>
    Xây dựng trang HTML dễ đọc | Thư viện WEB_HTML
  </title>

  <meta
    name="description"
    content="Hướng dẫn lập dàn ý, mục lục và heading HTML có ngữ nghĩa; kiểm tra khả năng đọc trên màn hình nhỏ và khi mạng chậm.">
</head>
<body>
  <!-- Nội dung bài viết được đặt trong body. -->
</body>
</html>
```

### 3.1. Doctype: yêu cầu standards mode

```html
<!doctype html>
```

Doctype hiện đại giúp trình duyệt sử dụng chế độ phân tích/bố cục phù hợp thay vì rơi vào những chế độ tương thích cũ. Đây **không phải phần metadata do người dùng đọc** và cũng không bảo đảm toàn bộ tài liệu hợp lệ.

### 3.2. Ngôn ngữ tài liệu bằng lang

```html
<html lang="vi">
```

`lang="vi"` cho công nghệ hỗ trợ, trình duyệt và các công cụ xử lý ngôn ngữ biết rằng ngôn ngữ chính là tiếng Việt. Nếu trong bài có đoạn thực sự bằng tiếng Anh, có thể đánh dấu riêng:

```html
<p>
  Thuật ngữ
  <span lang="en">progressive enhancement</span>
  nói về cách nâng cấp trải nghiệm từ HTML nền tảng.
</p>
```

Không đánh dấu mọi từ tiếng Anh bằng `lang` một cách máy móc; chọn phạm vi có ích cho phát âm và ý nghĩa.

### 3.3. Charset và dữ liệu tiếng Việt

```html
<meta charset="utf-8">
```

Khai báo UTF-8 **không tự chuyển đổi encoding của file**. File HTML phải được lưu bằng encoding phù hợp, và header HTTP nếu có cần thống nhất. Khi kiểm thử, hãy quan sát các dấu tiếng Việt như “mục lục”, “đường dẫn”, “khả năng tiếp cận”.

Nên đặt khai báo charset **sớm trong head**, tránh những vấn đề giải mã ở giai đoạn parser chưa xác định encoding.

### 3.4. Viewport cho màn hình nhỏ

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

Đây là khai báo thường dùng để bố cục trên thiết bị di động vận hành theo viewport mong đợi. Nó **không tự bảo đảm giao diện responsive**; CSS và nội dung vẫn cần thích ứng với màn hình hẹp, phóng to và cỡ chữ người dùng chọn.

### 3.5. title khác h1

| `<title>` | `<h1>` |
| --- | --- |
| Nằm trong `head`. | Nằm trong phần nội dung của trang. |
| Thường xuất hiện trên tab, bookmark hoặc nhiều ngữ cảnh điều hướng. | Là tiêu đề nội dung chính để người đọc và công nghệ hỗ trợ nắm chủ đề. |
| Có thể thêm tên website để phân biệt tài liệu. | Nên mô tả chính xác bài viết. |
| Không tự xuất hiện như heading bên trong body. | Không tự thay thế metadata title. |

Ví dụ:

```html
<title>Xây dựng mục lục HTML | Thư viện WEB_HTML</title>
<!-- Trong body: -->
<h1>Xây dựng bài viết có mục lục dễ điều hướng</h1>
```

Hai chuỗi **không cần giống hệt từng ký tự**, nhưng phải thống nhất về chủ đề; không đặt title quảng cáo một nội dung khác bài viết.

### 3.6. Meta description và giới hạn của nó

```html
<meta
  name="description"
  content="Học cách tạo bài viết HTML với mục lục, heading rõ ràng và cấu trúc dễ tiếp cận.">
```

Description giúp mô tả nội dung tài liệu cho một số hệ thống hiển thị và lập chỉ mục. **Không có bảo đảm** mọi công cụ tìm kiếm sẽ hiển thị đúng chuỗi description, hay chỉ cần thêm description là tăng thứ hạng.

Một description tốt:

- Nói đúng nội dung người đọc sẽ thấy.
- Không nhồi lặp từ khóa.
- Không chứa lời hứa hoặc thông tin không tồn tại trong trang.
- Được biên tập cho **từng bài** thay vì sao chép nguyên văn cho toàn website.

### 3.7. Metadata cho máy không thay metadata hiển thị

Ngày xuất bản, tên tác giả và tóm tắt quan trọng nên **có mặt bằng nội dung đọc được trong body**. Chỉ thêm chúng trong một thẻ `meta` hoặc JSON-LD rồi không hiển thị gì cho người đọc là chưa đáp ứng nhu cầu hiểu bài viết.

## 4. Bố cục HTML ngữ nghĩa của một bài viết

Khung thích hợp cho một bài viết độc lập:

```html
<body>
  <a href="#noi-dung">Đến nội dung chính</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng website">
      <a href="/">Trang chủ</a>
      <a href="/bai-viet">Bài viết</a>
    </nav>
  </header>

  <main id="noi-dung">
    <article aria-labelledby="tieu-de-bai">
      <header>
        <h1 id="tieu-de-bai">Xây dựng trang HTML dễ đọc</h1>
        <p>Biên soạn bởi Nhóm học HTML (dữ liệu ví dụ).</p>
      </header>

      <nav aria-labelledby="muc-luc-title">
        <h2 id="muc-luc-title">Mục lục</h2>
        <ol>
          <li><a href="#nen-tang">Nền tảng</a></li>
        </ol>
      </nav>

      <section>
        <h2 id="nen-tang">Nền tảng</h2>
        <p>Phần nội dung bài viết.</p>
      </section>

      <footer>
        <p><a href="#muc-luc-title">Quay lại mục lục</a></p>
      </footer>
    </article>
  </main>

  <footer>
    <p>Thông tin website.</p>
  </footer>
</body>
```

**Lưu ý:** Đường dẫn `/` và `/bai-viet` là minh họa; khi xuất bản cần trỏ tới trang có thật. Phần `header`/`footer` có thể xuất hiện ở cấp trang **và** bên trong `article` với mục đích khác nhau.

### 4.1. main là nội dung chính của tài liệu

Thông thường một trang chỉ có **một vùng `main` chính đang hiển thị**. Nó giúp người dùng công nghệ hỗ trợ tìm tới nội dung chủ đạo, bỏ qua điều hướng website lặp lại.

Không dùng `<main>` cho menu, footer chung hoặc một widget phụ. Khi có nhiều bài viết tóm tắt trên trang danh sách, từng mục có thể là `<article>` nhưng không nhất thiết mỗi mục đều có một `main` riêng.

### 4.2. article biểu diễn nội dung tương đối độc lập

Một bài viết hướng dẫn, tin tức, bài blog hoặc một bình luận có thể là `<article>` khi nội dung có thể đứng độc lập trong ngữ cảnh phù hợp.

Đừng dùng `<article>` chỉ vì muốn một container để đặt CSS. Nếu nội dung chỉ là nhóm liên quan trong một bài lớn, `<section>` hoặc phần tử thông thường có thể phù hợp hơn.

### 4.3. header và footer theo ngữ cảnh

Bên trong article:

- `<header>` chứa tiêu đề bài, tác giả, ngày/tóm tắt.
- `<footer>` có thể chứa nguồn, ghi chú bản quyền, ngày cập nhật hoặc liên kết quay lên.

Ở cấp body, `<header>` và `<footer>` thường là thông tin chung của website. **Không phải mọi header/footer bên trong article đều trở thành landmark banner/contentinfo cấp trang.**

### 4.4. section phải tạo nhóm có chủ đề

```html
<section>
  <h2>Cách tạo mục lục</h2>
  <p>Mỗi mục lục liên kết đến một ID trong bài.</p>
</section>
```

Một section có chủ đề rõ ràng, thường nhận diện bằng heading. Không bắt buộc bọc **mọi** đoạn văn riêng lẻ trong section. Đừng dùng section thay div cho mục đích trang trí thuần túy.

### 4.5. Nav dành cho nhóm liên kết điều hướng

Một mục lục thực sự là một nhóm **liên kết điều hướng**, nên `<nav>` rất phù hợp. Tuy nhiên, một nhóm đường dẫn tham khảo cuối bài **không bắt buộc** luôn là nav; tùy mục đích, nó có thể là danh sách bình thường trong phần “Tài liệu tham khảo”.

## 5. Xây cấu trúc tiêu đề h1–h6 hợp lý

HTML có các cấp heading từ `<h1>` đến `<h6>`. Chọn cấp theo quan hệ nội dung, **không** theo font mặc định.

### 5.1. Quy tắc thực hành dễ dùng

Với một trang bài viết đơn giản:

- `h1`: tiêu đề chính của bài.
- `h2`: các chủ đề lớn bên trong bài.
- `h3`: các chủ đề con trực thuộc một h2.
- `h4` trở xuống: chỉ khi thật sự có thêm mức phân cấp có ý nghĩa.

Ví dụ:

```html
<article>
  <h1>Cách xây dựng bài viết HTML</h1>

  <section>
    <h2>Chuẩn bị nội dung</h2>
    <p>Tập hợp các ý chính.</p>

    <h3>Đối tượng người đọc</h3>
    <p>Xác định mức kiến thức cần có.</p>

    <h3>Dàn ý bài viết</h3>
    <p>Nhóm các ý liên quan.</p>
  </section>

  <section>
    <h2>Kiểm tra trước xuất bản</h2>
    <p>Kiểm tra liên kết và heading.</p>
  </section>
</article>
```

### 5.2. Không chọn h3 vì “trông vừa đẹp”

Ví dụ sai về tổ chức:

```html
<h1>Bài học HTML</h1>
<h3>Chuẩn bị</h3>
<h5>Kiểm tra dữ liệu</h5>
```

Một trình duyệt vẫn có thể hiển thị chuỗi trên và validator không nhất thiết coi mọi lần nhảy cấp là lỗi cú pháp, nhưng **người dùng điều hướng bằng danh sách heading có thể khó hiểu mối quan hệ**. Khi không có cấu trúc trung gian thực sự, thường nên dùng h2 rồi h3.

### 5.3. Có thể có nhiều h1 không?

HTML không nên được dạy bằng quy tắc tuyệt đối “hễ có hai h1 là file tự động sai” trong mọi hoàn cảnh. Tuy nhiên, với **một trang có một bài viết chính**, dùng **một h1 rõ ràng cho tiêu đề bài** là quy ước dễ bảo trì và dễ hiểu.

Không dựa vào ý tưởng cũ rằng việc lồng nhiều `<section>` sẽ khiến trình duyệt tự chuyển cấp outline heading theo cách bạn mong đợi. **Hãy viết cấp heading tường minh**.

### 5.4. Heading không phải nút hoặc vùng chứa mọi thứ

```html
<h2>Ví dụ có thể tải về</h2>
<p><a href="/files/example.html">Tải trang HTML mẫu</a></p>
```

Không đưa một bảng dài hoặc biểu mẫu đầy đủ vào trong heading. Heading nên ngắn gọn, mô tả đúng phần nội dung; các phần tử tương tác riêng vẫn dùng đúng thẻ như `a`, `button`, `form`.

### 5.5. Đừng bỏ heading thật và thay bằng chữ in đậm

```html
<!-- Chưa phải heading ngữ nghĩa. -->
<p><strong>Kiểm tra mục lục</strong></p>

<!-- Nếu đây là mục lớn, dùng heading. -->
<h2>Kiểm tra mục lục</h2>
```

Chữ in đậm tạo nhấn mạnh, không tự đưa nội dung vào hệ thống điều hướng heading của screen reader.

## 6. Tạo mục lục HTML bằng nav và liên kết fragment

Một mục lục trên cùng trang **không cần JavaScript**. HTML hỗ trợ điều hướng fragment bằng giá trị `href` bắt đầu bằng dấu `#`.

```html
<nav aria-labelledby="muc-luc">
  <h2 id="muc-luc">Mục lục bài viết</h2>
  <ol>
    <li><a href="#tong-quan">Tổng quan</a></li>
    <li>
      <a href="#viet-bai">Viết bài</a>
      <ol>
        <li><a href="#tieu-de">Cấu trúc tiêu đề</a></li>
        <li><a href="#muc-luc-lien-ket">Mục lục có liên kết</a></li>
      </ol>
    </li>
    <li><a href="#kiem-tra">Kiểm tra</a></li>
  </ol>
</nav>

<section>
  <h2 id="tong-quan">Tổng quan</h2>
  <p>...</p>
</section>

<section>
  <h2 id="viet-bai">Viết bài</h2>

  <h3 id="tieu-de">Cấu trúc tiêu đề</h3>
  <p>...</p>

  <h3 id="muc-luc-lien-ket">Mục lục có liên kết</h3>
  <p>...</p>
</section>

<section>
  <h2 id="kiem-tra">Kiểm tra</h2>
  <p>...</p>
</section>
```

Ở đây:

- `nav` biểu diễn nhóm liên kết.
- `aria-labelledby="muc-luc"` đặt tên vùng nav dựa trên heading nhìn thấy.
- `ol` diễn đạt **danh sách có thứ tự** nếu thứ tự bài viết có ý nghĩa; `ul` cũng hợp lệ nếu thứ tự không mang ý nghĩa đặc biệt.
- `href="#tieu-de"` tìm phần tử có `id="tieu-de"` trong cùng tài liệu.
- Mục con của “Viết bài” có danh sách con, biểu diễn quan hệ với mục lớn.
- Trình duyệt có thể điều hướng và cập nhật fragment **không cần script**.

### 6.1. ID phải là duy nhất

```html
<!-- Không đúng: hai phần tử cùng id. -->
<h2 id="gioi-thieu">Giới thiệu</h2>
<h2 id="gioi-thieu">Giới thiệu nâng cao</h2>
```

Nếu hai ID trùng, `href="#gioi-thieu"` có thể không dẫn đến phần người đọc muốn. Hãy dùng:

```html
<h2 id="gioi-thieu">Giới thiệu</h2>
<h2 id="gioi-thieu-nang-cao">Giới thiệu nâng cao</h2>
```

Các giá trị ID cần **duy nhất trong phạm vi cây tài liệu áp dụng**. Để dễ biên tập và chia sẻ URL, bài mẫu dùng các slug chữ thường không dấu, gạch nối, ví dụ `#tai-nguyen`. Đây là **quy ước đặt tên hữu ích**, không phải yêu cầu HTML buộc ID phải viết ASCII.

### 6.2. Tên mục lục phải khớp phần đích về ý nghĩa

Mục lục ghi “Biểu mẫu đăng ký” nhưng dẫn tới mục “Tài liệu tham khảo” là lỗi trải nghiệm, dù HTML vẫn có thể pass validator. Tên link có thể **rút gọn** heading, nhưng không nên đánh lừa người đọc về đích đến.

### 6.3. Mục lục không cần liệt kê mọi h4, h5

Với bài rất dài, đưa mọi heading vào mục lục có thể tạo cây điều hướng khó sử dụng. Có thể chọn:

- Chỉ các h2 chính.
- Các h2 và những h3 quan trọng.
- Cây mục lục đầy đủ nhưng có cách trình bày gọn, giữ cấu trúc rõ.

**Quy tắc:** người dùng phải nắm được cấu trúc lớn và nhảy đến phần quan trọng, không phải thấy mọi câu trong bài được biến thành link.

### 6.4. Có thể tạo tự động nhưng phải có fallback

Nếu dùng build tool để sinh mục lục từ heading khi **build nội dung**, HTML đầu ra vẫn có link thật và hoạt động không cần JavaScript. Nếu chỉ dùng client JS để tạo mục lục sau khi trang tải, hãy bảo đảm:

- Nội dung bài vẫn đọc được khi JS lỗi.
- Link fragment đến các phần vẫn tồn tại ở nơi hợp lý nếu đó là chức năng thiết yếu.
- Quá trình sinh ID không tạo trùng hoặc làm thay đổi URL fragment đã được chia sẻ.
- Không nhầm mục lục tạo động với HTML có sẵn trong View Source.

Với dự án học này, **viết mục lục tĩnh trước** để hiểu mối quan hệ `href`–`id`.

## 7. Fragment, URL và cách cuộn tới phần đích

Một URL có fragment thường có dạng:

```text
https://school.example.test/bai-viet/html#tai-nguyen
```

Phần sau `#` là **fragment identifier**. Với một trang HTML, trình duyệt có thể tìm phần tử đích mang ID tương ứng và di chuyển vị trí đọc/hiển thị tới đó theo quy tắc.

Trong một file:

```html
<a href="#tai-nguyen">Đến mục tải tài nguyên</a>

<!-- Ở vị trí khác trong cùng document: -->
<h2 id="tai-nguyen">Tải tài nguyên bền vững</h2>
```

### 7.1. Link fragment có thể được chia sẻ

Khi người dùng nhấn `href="#tai-nguyen"`, URL thường thay đổi để chứa fragment. Người khác có thể mở đường dẫn chứa fragment để tới đúng phần, miễn là **địa chỉ trang và ID vẫn tồn tại**.

Vì vậy, tránh đổi `id` không cần thiết sau khi xuất bản; nếu đổi, cần tính tới các link chia sẻ/bookmark cũ.

### 7.2. CSS chỉ để hỗ trợ hiển thị vị trí đích

Khi website có header cố định, heading đích có thể bị che một phần. CSS sau có thể giúp tạo khoảng khi cuộn đến phần đích:

```css
article h2[id],
article h3[id] {
  scroll-margin-block-start: 5rem;
}
```

Đây là **cải thiện bố cục**, không phải thứ tạo khả năng điều hướng fragment. Nếu CSS không tải, link vẫn là HTML hợp lệ và có thể hoạt động theo cơ chế trình duyệt.

### 7.3. Đừng giả định fragment luôn chuyển focus giống mọi browser

Khi nhấn link fragment, trình duyệt có thể cuộn đến đích và cập nhật vị trí điều hướng tuần tự; chi tiết **focus** có thể thay đổi theo loại phần tử, trình duyệt và công nghệ hỗ trợ.

Nếu thiết kế yêu cầu điều khiển focus rất cụ thể — ví dụ mở dialog, chuyển bước ứng dụng — cần kiểm tra và có thể viết logic bổ sung phù hợp. Nhưng **không thêm script focus cưỡng bức cho mỗi link mục lục** nếu cơ chế native đã đáp ứng.

### 7.4. Nhãn “Trở lại mục lục” phải trỏ đúng ID

```html
<p>
  <a href="#muc-luc">Trở lại mục lục</a>
</p>
```

Phải có phần tử thật mang `id="muc-luc"`. Không dùng `href="#"` như một nút giả để chạy script; nếu muốn **tác vụ**, dùng `button`, còn điều hướng dùng `a[href]`.

## 8. Thông tin tác giả, thời gian, tóm tắt và trích dẫn

Bài viết không chỉ có heading. Metadata **hiển thị** giúp người đọc hiểu nguồn và thời điểm của nội dung.

### 8.1. Thời gian với time datetime

```html
<p>
  Xuất bản:
  <time datetime="2026-04-10">10 tháng 4 năm 2026</time>.
</p>
```

`datetime` chứa giá trị máy đọc được theo cú pháp thích hợp, còn text bên trong là cách hiển thị cho người dùng. Đây là **ngày minh họa**, không chứng nhận ngày xuất bản của tài liệu thực.

Nếu bài có ngày cập nhật, có thể đặt riêng:

```html
<p>
  Cập nhật:
  <time datetime="2026-05-02">02/05/2026</time>.
</p>
```

Chỉ hiển thị “đã cập nhật” nếu thật sự có thay đổi nội dung đáng kể; không tự đổi ngày chỉ để bài trông mới.

### 8.2. Tác giả phải là thông tin chính xác khi xuất bản thật

```html
<p class="byline">Biên soạn: Nhóm biên tập (ví dụ).</p>
```

Một đoạn byline thường là đủ; không bắt buộc mọi bài phải dùng `<address>`. Phần tử `address` dành cho **thông tin liên hệ** của article hoặc body gần nhất, không phải thẻ đại diện chung cho tên tác giả.

### 8.3. Tóm tắt giúp người đọc quyết định có đọc sâu

```html
<p class="lead">
  Bài viết giới thiệu cách đặt heading, tạo mục lục
  và giữ nội dung hữu ích khi tài nguyên tải chậm.
</p>
```

Đoạn tóm tắt hiển thị trong body có thể giống ý của `meta description`, nhưng không nên giả định trình duyệt sẽ tự đưa metadata ở `head` ra thành đoạn văn.

### 8.4. Trích dẫn và nguồn

Khi trích nguyên văn một đoạn dài, `<blockquote>` có thể phù hợp; câu trích ngắn nằm trong đoạn dùng `<q>` nếu thích hợp. Khi dẫn nguồn, dùng liên kết mô tả đích rõ ràng.

```html
<blockquote cite="https://example.test/reference">
  <p>Nội dung trích dẫn minh họa.</p>
</blockquote>

<p>
  Đọc thêm:
  <a href="https://example.test/reference">
    Tài liệu tham khảo gốc
  </a>.
</p>
```

Thuộc tính `cite` trên `blockquote` không thay thế **liên kết hiển thị** cho người đọc. URL trên chỉ là minh họa và cần thay bằng nguồn thực khi xuất bản.

## 9. Hình minh họa và danh sách trong bài viết

Một hình ảnh có thể giúp người đọc hiểu cấu trúc trang, nhưng cần giữ **ý nghĩa khi ảnh không tải**.

### 9.1. figure và figcaption

```html
<figure>
  <img
    src="./images/article-outline.webp"
    alt="Sơ đồ: tiêu đề bài viết dẫn tới các mục lớn, mỗi mục lớn có mục con."
    width="800"
    height="450">

  <figcaption>
    Hình 1. Dàn ý một bài viết HTML có các cấp heading.
  </figcaption>
</figure>
```

- `figure` nhóm nội dung minh họa tương đối độc lập với đoạn văn.
- `figcaption` là chú thích hình.
- `alt` cung cấp **phương án văn bản** phù hợp với vai trò của ảnh.
- `width`/`height` giúp trình duyệt dự trù không gian, hạn chế dịch chuyển bố cục.

Ví dụ trên giả định file ảnh **đã có trong dự án**. Nếu không có file, request sẽ lỗi; cần tạo ảnh đúng đường dẫn hoặc dùng minh họa khác. Đừng để người học hiểu rằng `img` có thể tự tạo ảnh.

### 9.2. Alt không phải bản sao máy móc của caption

Nếu caption chỉ ghi “Hình 1. Dàn ý bài viết”, alt nên diễn đạt **thông tin trực quan quan trọng** mà người đọc không nhìn thấy ảnh cần biết. Tránh cả hai cực đoan: alt rỗng cho hình mang ý nghĩa và alt lặp nguyên văn caption nhưng thiếu nội dung sơ đồ.

Nếu hình thuần trang trí và không bổ sung thông tin, `alt=""` có thể đúng; quyết định dựa trên **vai trò của ảnh**, không phải mọi file ảnh đều cần một câu alt dài.

### 9.3. Danh sách phải đúng mục đích

- `ul` cho các mục không có thứ tự quan trọng.
- `ol` cho các bước hoặc thứ tự có ý nghĩa.
- `dl` có thể phù hợp cho thuật ngữ và định nghĩa trong ngữ cảnh tương ứng.

Không tạo một “danh sách” bằng cách thêm ký tự dấu gạch trước các `<p>` khi nội dung thực sự là các mục liên quan; phần tử danh sách native giúp duyệt và thông báo số mục.

### 9.4. Tài nguyên lỗi và media fallback

Nếu có video trong bài, dùng `controls`, nguồn phù hợp, văn bản thay thế khi tính năng không hỗ trợ, và caption/transcript khi nội dung cần thiết. Một validator có thể chấp nhận markup nhưng **không xác minh video có phát được, caption có chính xác hoặc file có tồn tại**.

Đối với bài dự án này, hình minh họa là tùy chọn: nội dung quan trọng phải nằm trong **văn bản chính**, không chỉ trong một file hình hay video ngoài.

## 10. Trang HTML hoàn chỉnh: bài viết có metadata và mục lục

Đây là ví dụ **một file HTML tự chứa**, không yêu cầu JavaScript hay web font bên ngoài. Để không phụ thuộc file ảnh chưa tồn tại, bản mẫu dùng **sơ đồ ký tự trong figure**; phần chú thích truyền đạt cùng cấu trúc bằng chữ. Khi có ảnh thật, bạn có thể thay bằng `img` như mục trước.

Lưu mã vào `article.html` dưới dạng UTF-8 rồi mở trong trình duyệt. Ngày/tác giả là **dữ liệu ví dụ**, không phải thông tin xuất bản thực.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">

  <title>
    Xây dựng trang HTML dễ dùng | Bài viết WEB_HTML
  </title>

  <meta
    name="description"
    content="Hướng dẫn dùng heading, mục lục và cấu trúc HTML
             có ngữ nghĩa để bài viết dễ đọc và dùng khi mạng chậm.">

  <style>
    :root {
      color-scheme: light;
    }

    body {
      max-width: 52rem;
      margin-inline: auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.65;
    }

    .site-name {
      font-weight: 700;
    }

    .byline {
      font-size: 0.95rem;
    }

    .toc {
      border: 1px solid #888;
      border-radius: 0.5rem;
      padding: 0.75rem 1rem;
      margin-block: 1.5rem;
    }

    .toc ol {
      padding-inline-start: 1.6rem;
    }

    .toc li {
      margin-block: 0.3rem;
    }

    a:focus-visible {
      outline: 3px solid #165ba4;
      outline-offset: 3px;
    }

    article h2[id],
    article h3[id] {
      scroll-margin-block-start: 1rem;
    }

    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      border-inline-start: 3px solid #888;
      padding: 0.8rem;
    }

    figure {
      margin-inline: 0;
    }

    figcaption {
      font-style: italic;
    }

    @media (max-width: 36rem) {
      body {
        padding: 0.75rem;
      }
    }
  </style>
</head>

<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung</a>

  <header>
    <p class="site-name">Thư viện WEB_HTML – Trang ví dụ</p>

    <nav aria-label="Điều hướng trang">
      <a href="#muc-luc">Mục lục</a>
      <a href="#tai-nguyen">Tải tài nguyên</a>
      <a href="#kiem-tra">Kiểm tra</a>
    </nav>
  </header>

  <main id="noi-dung">
    <article aria-labelledby="tieu-de-bai">
      <header>
        <h1 id="tieu-de-bai">
          Xây dựng trang HTML dễ đọc và dùng được khi mạng chậm
        </h1>

        <p class="byline">
          Biên soạn: Nhóm học HTML (tác giả minh họa).
          Xuất bản:
          <time datetime="2026-04-10">10/04/2026</time>.
        </p>

        <p>
          Bài viết trình bày cách tổ chức heading, liên kết
          và nội dung nền tảng để người đọc tiếp cận
          thông tin ngay cả khi tài nguyên phụ tải chậm.
        </p>
      </header>

      <nav class="toc" aria-labelledby="muc-luc">
        <h2 id="muc-luc">Mục lục bài viết</h2>

        <ol>
          <li>
            <a href="#nen-tang">Nền tảng HTML ngữ nghĩa</a>
            <ol>
              <li><a href="#tieu-de">Tiêu đề và dàn ý</a></li>
              <li><a href="#landmark">Landmark của trang</a></li>
            </ol>
          </li>

          <li>
            <a href="#dieu-huong">Liên kết và mục lục</a>
            <ol>
              <li><a href="#ten-lien-ket">Tên liên kết</a></li>
              <li><a href="#fragment">Điều hướng fragment</a></li>
            </ol>
          </li>

          <li>
            <a href="#tai-nguyen">Tải tài nguyên bền vững</a>
            <ol>
              <li><a href="#minh-hoa">Minh họa có chú thích</a></li>
              <li><a href="#khong-js">Không phụ thuộc JS</a></li>
            </ol>
          </li>

          <li><a href="#kiem-tra">Danh sách kiểm tra</a></li>
          <li><a href="#tham-khao">Tài liệu tham khảo</a></li>
        </ol>
      </nav>

      <section>
        <h2 id="nen-tang">Nền tảng HTML ngữ nghĩa</h2>
        <p>
          Thẻ HTML cho trình duyệt và công nghệ hỗ trợ
          biết nội dung nào là tiêu đề, danh sách
          hoặc phần chính của bài viết.
        </p>

        <h3 id="tieu-de">Tiêu đề và dàn ý</h3>
        <p>
          Dùng h1 cho tên bài, h2 cho các phần lớn,
          h3 cho mục con. Không chọn cấp chỉ vì cỡ chữ.
        </p>

        <h3 id="landmark">Landmark của trang</h3>
        <p>
          main chứa nội dung chính; article đánh dấu
          nội dung có thể đứng độc lập.
        </p>
      </section>

      <section>
        <h2 id="dieu-huong">Liên kết và mục lục</h2>
        <p>
          Mục lục là nhóm liên kết đến các ID trong trang.
          Nó hoạt động theo HTML native, không cần script.
        </p>

        <h3 id="ten-lien-ket">Tên liên kết</h3>
        <p>
          Viết tên link thể hiện đích đến, tránh lặp
          nhiều liên kết chỉ ghi "Xem thêm".
        </p>

        <h3 id="fragment">Điều hướng fragment</h3>
        <p>
          Một link tới #kiem-tra sẽ tìm phần tử có
          id="kiem-tra" trong cùng tài liệu.
        </p>
      </section>

      <section>
        <h2 id="tai-nguyen">Tải tài nguyên bền vững</h2>
        <p>
          Văn bản quan trọng nên có trong HTML ban đầu,
          không đợi một API hoặc module JavaScript trả dữ liệu.
        </p>

        <h3 id="minh-hoa">Minh họa có chú thích</h3>
        <figure>
          <pre aria-hidden="true">Bài viết (h1)
  |
  +-- Mục lớn (h2)
  |     +-- Mục con (h3)
  |
  +-- Mục lớn (h2)</pre>

          <figcaption>
            Sơ đồ: một tiêu đề h1 dẫn tới các h2;
            một mục h2 có thể chứa nhiều h3.
          </figcaption>
        </figure>

        <h3 id="khong-js">Không phụ thuộc JavaScript</h3>
        <p>
          Khi script không chạy, heading, đoạn văn,
          mục lục và liên kết vẫn dùng được.
        </p>
      </section>

      <section>
        <h2 id="kiem-tra">Danh sách kiểm tra</h2>
        <ol>
          <li>Title và h1 mô tả cùng chủ đề.</li>
          <li>Mỗi ID trong mục lục đều có đích duy nhất.</li>
          <li>Cấp heading phản ánh dàn ý.</li>
          <li>Link dùng được bằng bàn phím.</li>
          <li>Nội dung vẫn đọc được khi CSS/JS lỗi.</li>
        </ol>
      </section>

      <section>
        <h2 id="tham-khao">Tài liệu tham khảo</h2>
        <ul>
          <li>
            <a href="https://html.spec.whatwg.org/multipage/">
              HTML Living Standard
            </a>
          </li>
          <li>
            <a href="https://www.w3.org/WAI/">
              Hướng dẫn khả năng tiếp cận web của W3C
            </a>
          </li>
        </ul>
      </section>

      <footer>
        <p>
          Đây là bài viết minh họa để thực hành HTML.
          Nội dung và ngày xuất bản là dữ liệu giả định.
        </p>

        <p><a href="#muc-luc">Trở lại mục lục</a></p>
        <p><a href="#tieu-de-bai">Trở lại tiêu đề bài</a></p>
      </footer>
    </article>
  </main>

  <footer>
    <p>Ví dụ học tập trong module WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 10.1. Những tính chất quan trọng của bản mẫu

- Toàn bộ **tiêu đề, bài viết, mục lục và link fragment** đã có trong HTML.
- `title` và `h1` mô tả cùng nội dung ở hai ngữ cảnh khác nhau.
- Một `main` chứa một `article` có tên truy cập thông qua `aria-labelledby`.
- Điều hướng website và mục lục bài viết có **tên khác nhau** để người dùng công nghệ hỗ trợ phân biệt hai nav.
- Các `h2` và `h3` xuất hiện theo **trật tự dàn ý**.
- Mỗi liên kết `href="#..."` trong mục lục có ID đích thật; ID **không bị trùng**.
- `time[datetime]` biểu diễn ngày minh họa nhất quán với text hiển thị.
- Sơ đồ nằm ngay trong HTML dưới dạng ký tự, nên không cần file ảnh; `figcaption` diễn đạt nội dung tương đương cho người không xem sơ đồ.
- CSS chỉ cải thiện khả năng đọc, focus và khoảng cuộn; **không quyết định cấu trúc nội dung**.
- Trang không phụ thuộc thư viện JavaScript, font ngoài hoặc request dữ liệu từ API.

### 10.2. Một giới hạn cần biết

Trang mẫu có hai link tài liệu tham khảo ngoài. Khi offline, người dùng có thể **đọc bài hiện có và dùng mục lục**, nhưng **không thể tải tài liệu bên ngoài**. Đừng tuyên bố “hoạt động offline hoàn toàn” chỉ vì nội dung chính là HTML tĩnh.

Ngoài ra, CSS được viết inline để ví dụ chỉ cần một file. Trong dự án thật, có thể đưa CSS sang file riêng và kiểm tra nội dung vẫn dùng được khi stylesheet không tải. Nếu dùng chính sách CSP nghiêm ngặt không cho phép inline style, phải điều chỉnh nguồn CSS theo chính sách ấy.

### 10.3. Về các mốc thời gian

`datetime="2026-04-10"` và dòng “tác giả minh họa” chỉ là **dữ liệu bài tập**. Khi xuất bản nội dung thật, phải dùng ngày và tác giả chính xác, không giữ nguyên thông tin ví dụ để tạo cảm giác một bài thật đã được kiểm chứng.

## 11. Phân tích chi tiết các thành phần của trang mẫu

### 11.1. Hai nav có mục đích khác nhau

Trang mẫu có:

```html
<nav aria-label="Điều hướng trang">
  <!-- Link đến khu vực chính trên trang. -->
</nav>

<nav class="toc" aria-labelledby="muc-luc">
  <h2 id="muc-luc">Mục lục bài viết</h2>
  <!-- Link đến các phần bài viết. -->
</nav>
```

Vì một trang có thể có nhiều vùng `nav`, đặt **tên truy cập khác biệt** giúp người dùng công nghệ hỗ trợ không thấy hai mục điều hướng giống hệt nhau.

Ưu tiên `aria-labelledby` nếu có heading hiển thị đã mô tả tốt. Không thêm ARIA trùng hoặc thừa nếu HTML native đã đủ ngữ nghĩa.

### 11.2. Mục lục phản ánh cấp heading

Trong mẫu:

```text
h1  Bài viết
h2  Mục lục
h2  Nền tảng HTML ngữ nghĩa
h3    Tiêu đề và dàn ý
h3    Landmark của trang
h2  Liên kết và mục lục
h3    Tên liên kết
h3    Điều hướng fragment
h2  Tải tài nguyên bền vững
h3    Minh họa có chú thích
h3    Không phụ thuộc JavaScript
h2  Danh sách kiểm tra
h2  Tài liệu tham khảo
```

Những heading “Nền tảng”, “Liên kết”, “Tải tài nguyên” là cấp h2; các mục con trực thuộc chúng là h3. Đây là thứ bậc nội dung, không phụ thuộc việc CSS định dạng h3 to hay nhỏ.

### 11.3. Mọi link mục lục cần một đích rõ

Ví dụ:

```html
<a href="#minh-hoa">Minh họa có chú thích</a>

<h3 id="minh-hoa">Minh họa có chú thích</h3>
```

Hai chuỗi ID phải **khớp từng ký tự**. Một lỗi gõ như `href="#minh-hoaa"` khiến link không tìm thấy đích. HTML validator có thể hỗ trợ phát hiện một số tham chiếu không hợp lệ, nhưng hãy kiểm tra trực tiếp trong trình duyệt.

### 11.4. Không tự thêm tabindex cho mọi heading

Để mục lục hoạt động, **không bắt buộc** gắn `tabindex="0"` cho mọi h2/h3. Làm vậy có thể tạo quá nhiều điểm dừng Tab mà người dùng không cần.

Nếu có một luồng JavaScript cần điều khiển focus programmatically, đôi khi `tabindex="-1"` trên đích là phù hợp. Nhưng đó là **kỹ thuật theo yêu cầu tương tác cụ thể**, không phải bước mặc định cho link fragment native.

### 11.5. Figure có nội dung thay thế

Sơ đồ trong `pre` được đặt `aria-hidden="true"` để trình đọc màn hình không phải đọc từng ký tự vẽ sơ đồ khó hiểu. `figcaption` cung cấp mô tả đầy đủ về quan hệ heading.

Khi chuyển sang ảnh, hãy thay bằng một `img` có alt tương xứng, và tránh làm người dùng phải nghe cùng mô tả dài hai lần.

## 12. Kiểm thử khả năng tiếp cận cho bài viết

Một bài viết hợp lệ về cú pháp không tự đảm bảo người dùng đọc được bằng công nghệ hỗ trợ. Dự án này cần kiểm tra cả **cấu trúc heading, điều hướng, liên kết và nội dung tương đương**.

### 12.1. Chỉ dùng bàn phím

Thử những thao tác:

1. Tải trang, nhấn `Tab`.
2. Kiểm tra liên kết “Bỏ qua điều hướng, đến nội dung” có thể focus và kích hoạt.
3. Dùng `Tab` tới điều hướng trang và từng link trong mục lục.
4. Nhấn `Enter` trên một link fragment để tới phần tương ứng.
5. Quan sát URL chứa fragment và vị trí hiển thị.
6. Nhấn `Shift+Tab` để kiểm tra điều hướng ngược.
7. Kiểm tra focus có thể nhìn rõ mà không chỉ dựa vào màu chữ.

Không bắt buộc người dùng phải Tab qua **tất cả đoạn văn và heading**. Nội dung văn bản thường được duyệt bằng phương thức đọc hoặc điều hướng heading của công nghệ hỗ trợ.

### 12.2. Kiểm tra trình đọc màn hình

Trong môi trường bạn có, có thể dùng NVDA (Windows), VoiceOver (macOS/iOS) hoặc TalkBack (Android). Kiểm tra:

- Tiêu đề tài liệu `title` được thông báo đúng khi mở/truy cập trang.
- Ngôn ngữ tiếng Việt được khai báo trên `html`.
- Danh sách headings cho thấy **h1, h2, h3** theo cấu trúc đã thiết kế.
- Vùng `main` và các `nav` được nhận diện đúng.
- Mục lục có tên riêng và link có tên mô tả đích.
- Nội dung figure/figcaption không làm người đọc mất ý nghĩa.
- Ngày tháng trong `time` có văn bản dễ hiểu.

Phát âm tiếng Việt phụ thuộc **voice và cấu hình thiết bị**; nếu không có giọng đọc phù hợp, cần phân biệt lỗi cấu hình với lỗi markup `lang`.

### 12.3. Zoom và màn hình hẹp

Tăng mức zoom, giảm chiều rộng viewport và kiểm tra:

- Heading không bị cắt hoặc đè lên nội dung.
- Link mục lục đủ dễ kích hoạt.
- Không có phần nội dung thiết yếu chỉ nhìn thấy bằng cuộn ngang bất tiện.
- Danh sách con thụt lề vừa phải, không đẩy chữ ra ngoài màn hình.
- Nếu có ảnh, nó co vừa vùng chứa và vẫn giữ tỉ lệ thích hợp.

Có thể dùng CSS bổ sung như:

```css
img {
  max-width: 100%;
  height: auto;
}
```

Đừng đặt chiều cao cố định làm ảnh bị méo khi ảnh co theo bề rộng.

### 12.4. Kiểm tra tên liên kết ngoài

Đọc danh sách link trong screen reader: “HTML Living Standard”, “Hướng dẫn khả năng tiếp cận web của W3C” cho biết đích tốt hơn “Xem thêm”, “Chi tiết” hoặc những URL thô khó đọc.

Nếu một link mở tab mới, có thể thêm mô tả ngắn trong tên hoặc ngữ cảnh phù hợp. Không ép mọi link ngoài mở tab mới khi người dùng chỉ cần điều hướng thông thường.

## 13. Tải chậm, CSS lỗi và trang không có JavaScript

Một mục tiêu của WEB_HTML là **trang vẫn dùng được trong điều kiện không lý tưởng**. Trang bài viết đặc biệt phù hợp với phương pháp **progressive enhancement**: xuất nội dung chính bằng HTML, dùng CSS để trình bày và chỉ dùng JavaScript nếu tính năng bổ sung thật sự cần.

### 13.1. Nếu CSS không tải

Nhờ cấu trúc HTML:

- `h1`, `h2`, `h3` vẫn là heading.
- `nav` vẫn chứa link.
- `ol` vẫn là danh sách có thứ tự.
- `time`, `figure`, `figcaption` vẫn truyền đạt cấu trúc.
- Các link fragment vẫn điều hướng theo quy tắc browser.

Trình duyệt có kiểu mặc định cho nhiều phần tử. **Đừng dùng CSS pseudo-element làm nơi duy nhất chứa thông tin** như số thứ tự quan trọng, tên heading hoặc hướng dẫn bắt buộc.

### 13.2. Nếu JavaScript không chạy

Trang mẫu không dùng script nên **mục lục, điều hướng và nội dung vẫn hoạt động**. Nếu thêm JS về sau, chỉ dùng cho việc như:

- Làm nổi bật mục đang đọc, nhưng không xóa liên kết mục lục native.
- Thêm nút “Sao chép link đến mục” với fallback là URL chứa fragment.
- Tạo công cụ in/xuất, nhưng không chặn cách dùng trình duyệt cơ bản.
- Nâng cấp việc tìm kiếm trong bài, nhưng văn bản vẫn nằm trong HTML.

Không đặt toàn bộ bài viết vào một script rồi chờ `fetch()` nếu nội dung có thể xuất trực tiếp từ server. Nếu client rendering là yêu cầu của dự án, cần trạng thái tải/lỗi và phương án truy cập phù hợp.

### 13.3. Nếu ảnh không tải

Nên có `alt` hữu ích, caption và văn bản bài viết diễn đạt nội dung thiết yếu. Với ảnh quan trọng trong vùng nhìn đầu trang, không tự áp `loading="lazy"` khiến việc tải có thể bị trì hoãn không cần thiết.

Với ảnh nằm sâu trong bài:

```html
<img
  src="./images/optional-diagram.webp"
  alt="Sơ đồ phân nhóm các mục chính và mục con."
  width="800"
  height="450"
  loading="lazy">
```

Đây là ảnh tùy chọn, file cần được tạo hoặc thay đúng URL khi triển khai. `loading="lazy"` là gợi ý trì hoãn tải tùy điều kiện, không phải cơ chế tự xác minh ảnh.

### 13.4. Nếu link tham khảo ngoài không mở được

Nội dung chính vẫn phải đứng độc lập đủ để người học hiểu hướng dẫn. Phần tham khảo giúp mở rộng hoặc đối chiếu, **không nên là nơi duy nhất chứa toàn bộ câu trả lời**.

### 13.5. Không tuyên bố hoàn tất khi request lỗi

Nếu sau này bài viết có form nhận phản hồi, hệ thống chỉ báo **gửi thành công** khi có phản hồi đáng tin từ server. Một nút có thể đổi text trong DOM nhưng đó không đồng nghĩa dữ liệu đã được lưu. Nên thiết kế hành vi native trước và kiểm tra lỗi mạng thực tế.

## 14. Metadata mở rộng khi đưa bài viết lên website thật

Metadata cơ bản của trang mẫu đủ để học cấu trúc. Khi xuất bản thật, nhóm quản lý site có thể cần thêm **canonical URL**, metadata cho mạng xã hội hoặc dữ liệu có cấu trúc.

Đây là các khả năng **tùy nhu cầu**; không phải mọi bài HTML đều phải có toàn bộ.

### 14.1. Canonical URL

Nếu bài có một địa chỉ chính thức:

```html
<link
  rel="canonical"
  href="https://learning.example.test/bai-viet/html-de-doc">
```

Dòng này là **mẫu cú pháp**, domain giả. Khi xuất bản, dùng URL **tuyệt đối, đúng trang chuẩn thực tế**. Không copy canonical của trang mẫu sang tất cả bài viết. Canonical là **tín hiệu** giúp hệ thống tìm kiếm hiểu phiên bản được ưu tiên; không phải lệnh bảo đảm mọi công cụ lập chỉ mục sẽ tuân theo.

### 14.2. Open Graph

Ví dụ:

```html
<meta
  property="og:title"
  content="Xây dựng trang HTML dễ đọc">

<meta
  property="og:description"
  content="Hướng dẫn metadata, heading và mục lục.">

<meta
  property="og:type"
  content="article">

<meta
  property="og:url"
  content="https://learning.example.test/bai-viet/html-de-doc">
```

Nếu hệ thống chia sẻ sử dụng Open Graph, các trường có thể giúp tạo preview. Nhưng **không bảo đảm mọi mạng xã hội sẽ dùng toàn bộ metadata**, và URL phải là địa chỉ thật.

Nếu khai báo `og:image`, cần ảnh thực sự truy cập được, kích thước/định dạng phù hợp với nền tảng đích; không dùng đường dẫn local giả cho ảnh chia sẻ.

### 14.3. Structured data cho Article

Một số hệ thống có thể thêm dữ liệu JSON-LD theo vocabulary phù hợp. Nội dung trong structured data phải **khớp với bài viết thực và dữ kiện xuất bản**, không bịa tác giả, ngày hay rating.

JSON-LD không thay thế:

- `<title>` và `h1` có ý nghĩa.
- Dàn ý heading rõ ràng.
- Mục lục fragment và nội dung hiển thị.
- Kiểm tra thông tin tác giả và ngày.
- HTML ngữ nghĩa, khả năng tiếp cận và liên kết thật.

### 14.4. Tránh meta keywords và metadata lặp vô ích

`meta name="keywords"` không phải giải pháp thay thế việc tổ chức bài có nội dung và heading rõ. Đừng biến `head` thành nơi nhồi hàng chục từ khóa hoặc chuỗi quảng cáo không liên quan đến body.

**Ưu tiên chất lượng và tính nhất quán giữa metadata với nội dung mà người dùng thực sự đọc.**

## 15. Dùng validator và DevTools kiểm tra trang

Để kiểm tra HTML hiện đại `text/html`, có thể dùng **Nu Html Checker** (v.Nu) hoặc công cụ phù hợp với HTML Standard hiện hành:

[W3C Nu Html Checker](https://validator.w3.org/nu/).

### 15.1. Kiểm tra tính hợp lệ

1. Lưu file bằng UTF-8.
2. Chọn công cụ kiểm tra HTML hiện đại.
3. Dán mã hoặc gửi tệp bài tập **không chứa dữ liệu nhạy cảm**.
4. Đọc lỗi cú pháp, cấu trúc và các warning được báo.
5. Sửa từ lỗi gốc, chạy lại.
6. Lưu kết quả và phiên bản/cách kiểm tra nếu làm báo cáo kỹ thuật.

Validator có thể phát hiện một số ID trùng, thẻ lồng sai hoặc thuộc tính không hợp lệ. Nhưng **không thể kết luận mọi link có đích thật, câu chữ dễ hiểu, ảnh hiển thị đúng hay người đọc tìm được nội dung bằng bàn phím**.

### 15.2. Kiểm tra DOM trong Elements

- Xem `<main>` chứa đúng article.
- Xem vùng `nav` mục lục có đủ `ol/li/a`.
- Kiểm tra heading h1–h3 không bị script chuyển đổi.
- Xem các ID thực tế và so với `href="#..."`.
- Nếu dùng parser/template, so **View Source** hoặc **Network → Response** với DOM hiện tại.

**View Source không phải DOM sống**: script có thể thêm node, còn parser có thể sửa một số cấu trúc khi tạo DOM.

### 15.3. Kiểm tra mục lục không cần script

Tắt JavaScript, tải lại và lần lượt kích hoạt những mục tiêu:

| Link | ID đích dự kiến |
| --- | --- |
| “Nền tảng HTML ngữ nghĩa” | `nen-tang` |
| “Tiêu đề và dàn ý” | `tieu-de` |
| “Liên kết và mục lục” | `dieu-huong` |
| “Điều hướng fragment” | `fragment` |
| “Tải tài nguyên bền vững” | `tai-nguyen` |
| “Danh sách kiểm tra” | `kiem-tra` |
| “Tài liệu tham khảo” | `tham-khao` |

Nếu click không chuyển tới đích, kiểm tra lỗi chính tả ID, trùng ID, fragment đã bị đổi tên hoặc script can thiệp vào hành vi mặc định.

### 15.4. Kiểm tra mạng và tài nguyên

Trong DevTools Network:

- Thử mạng chậm hoặc offline sau khi bài đã mở.
- Xem những resource nào được yêu cầu và khi nào.
- Nếu có ảnh ngoài, kiểm tra trạng thái request và nội dung thay thế khi lỗi.
- Nếu CSS/JS được tách file riêng, thử chặn chúng và xem nội dung cốt lõi còn dùng được không.
- Với liên kết ngoài, kiểm tra đích thật khi xuất bản — URL đúng cú pháp không đảm bảo HTTP 200.

### 15.5. Kiểm tra bố cục dưới zoom cao

Dùng zoom lớn và viewport nhỏ. Nếu vùng mục lục tràn ngang vì padding hoặc nhiều cấp quá sâu, có thể giảm độ thụt lề bằng CSS; **không sửa bằng cách biến danh sách thành những div không có ý nghĩa**.

## 16. Quy trình biên tập để mục lục không bị hỏng

Khi bài viết phát triển qua nhiều phiên bản, vấn đề thường gặp không nằm ở lần tạo ban đầu mà ở **bảo trì mục lục và đường dẫn chia sẻ**.

Một quy trình ngắn:

1. **Soạn dàn ý:** các ý chính và ý phụ.
2. **Đặt heading:** một h1 cho bài, h2/h3 theo nhóm ý.
3. **Đặt ID:** slug duy nhất và dễ duy trì.
4. **Viết mục lục:** link tới ID của heading tương ứng.
5. **Biên tập metadata:** title, description, lang và thời gian thật.
6. **Bổ sung nội dung:** đoạn văn, list, figure, link tham khảo.
7. **Kiểm tra syntax:** HTML checker.
8. **Kiểm tra hành vi:** fragment links, bàn phím, screen reader, zoom.
9. **Thử khi tài nguyên lỗi:** CSS, script, hình ảnh, mạng.
10. **Ghi bản cập nhật:** ngày và thay đổi quan trọng nếu bài thật được chỉnh sửa.

### 16.1. Khi đổi heading nhưng vẫn giữ chủ đề

Ví dụ h2 đổi từ “Tải tài nguyên” thành “Tải tài nguyên bền vững”. Bạn có thể **giữ ID `tai-nguyen`** để các bookmark cũ vẫn hoạt động, đồng thời sửa nhãn link trong mục lục cho khớp heading mới.

Chỉ đổi ID khi thực sự cần. Nếu buộc phải đổi, cân nhắc cơ chế tương thích với fragment đã chia sẻ.

### 16.2. Khi thêm mục con

Ví dụ thêm phần “Bảng dữ liệu có tiêu đề” vào dưới “Nền tảng HTML ngữ nghĩa”:

```html
<h2 id="nen-tang">Nền tảng HTML ngữ nghĩa</h2>
<!-- Các nội dung cũ. -->

<h3 id="bang-du-lieu">Bảng dữ liệu có tiêu đề</h3>
<p>Quan hệ giữa các ô cần được diễn đạt rõ ràng.</p>
```

Đồng thời, nếu mục lục liệt kê các h3 của phần này, thêm link:

```html
<li><a href="#bang-du-lieu">Bảng dữ liệu có tiêu đề</a></li>
```

Đừng chỉ thêm heading mà quên cập nhật TOC, hoặc thêm link nhưng quên tạo ID đích.

### 16.3. Khi dùng CMS hoặc generator

Nếu bài dài, việc sinh mục lục ở giai đoạn build có thể giảm sai sót. Hãy bảo đảm **HTML đã render** chứa:

- Link fragment thật.
- ID duy nhất, ổn định.
- Heading đúng thứ bậc.
- Nội dung đọc được khi client JS không hoạt động.

Không coi quá trình sinh tự động là bảo đảm mọi ID đều có ý nghĩa; vẫn cần kiểm thử khi người biên tập đổi hoặc xóa heading.

## 17. Lỗi thường gặp trong dự án bài viết

| Sai lầm | Vì sao chưa đúng | Cách sửa |
| --- | --- | --- |
| Dùng `<title>` nhưng không có h1 | Tab có tên nhưng phần nội dung thiếu tiêu đề chính. | Thêm h1 diễn đạt chủ đề bài. |
| Có h1 nhưng `title` là “Untitled” | Người dùng khó phân biệt tab, bookmark. | Viết title riêng, thống nhất với bài. |
| Tất cả heading đều là h2 | Mục con mất thứ bậc. | Dùng h3 dưới h2 khi đúng dàn ý. |
| Nhảy thẳng h1 → h4 để chữ nhỏ | Cấp heading không phản ánh cấu trúc. | Chọn cấp đúng, dùng CSS chỉnh kích thước. |
| Dùng p/strong thay mọi heading | Công nghệ hỗ trợ khó điều hướng theo heading. | Dùng h1–h6 đúng vai trò. |
| Dùng div làm mục lục nhưng không có link | Chỉ là danh sách chữ, không điều hướng được. | Dùng nav và a[href="#..."]. |
| Viết `href="#nguon"` nhưng không có `id="nguon"` | Link không có mục đích đến. | Kiểm tra cặp href–id. |
| Trùng ID ở hai heading | Link có thể tới phần không mong đợi. | ID duy nhất. |
| Viết `href="#"` làm nút tương tác | Sai mục đích của liên kết. | Dùng button native cho hành động. |
| Mục lục ghi “Ví dụ” nhưng đích là “Kết luận” | Đánh lừa kỳ vọng của người đọc. | Đặt nhãn khớp đích. |
| Tạo mục lục chỉ bằng JavaScript | Mất chức năng nếu script không chạy. | Có mục lục trong HTML hoặc render sẵn khi build. |
| Thêm `tabindex="0"` cho mọi h2 | Tạo quá nhiều điểm dừng Tab. | Dùng heading/fragment native. |
| Đặt mọi đoạn văn trong section riêng | Tạo cấu trúc thừa, khó đọc mã. | Section khi có nhóm nội dung theo chủ đề. |
| Dùng article cho một container trang trí | Không phản ánh nội dung có thể đứng độc lập. | Chọn section/div theo mục đích thật. |
| Nhồi keyword vào description | Metadata không trung thực với nội dung. | Viết mô tả ngắn, đúng chủ đề. |
| Copy canonical URL từ bài mẫu | Gây tín hiệu chuẩn hóa sai cho trang xuất bản. | Dùng URL thật, riêng cho từng bài. |
| Giữ ngày xuất bản giả | Tạo thông tin biên tập sai sự thật. | Thay bằng ngày chính xác. |
| Figure không có alt phù hợp khi dùng ảnh | Người không xem ảnh mất nội dung. | Viết alt dựa trên vai trò ảnh, caption phù hợp. |
| Không khai báo width/height cho ảnh | Dễ xê dịch khi tải chậm. | Cung cấp kích thước/tỉ lệ phù hợp. |
| Chỉ kiểm tra validator | Không biết link 404, focus, zoom hay JS lỗi. | Kết hợp kiểm thử runtime và thủ công. |
| Coi CSS là yếu tố duy nhất tạo thứ bậc | Mất cấu trúc khi CSS không tải. | Dùng heading, list, nav native. |
| Nhấn mạnh “SEO” mà bỏ chất lượng bài | Metadata không thay nội dung hữu ích. | Ưu tiên nội dung có ý nghĩa và nguồn rõ. |

## 18. Bài thực hành: xây trang bài viết theo yêu cầu

**Đề bài:** Viết một trang HTML tên **“Học HTML từ cấu trúc tài liệu”** dành cho người mới. Bài phải có metadata, mục lục và hệ thống heading rõ ràng; nội dung chính có thể sử dụng **khi tắt JavaScript**.

Tất cả dữ kiện dưới đây là **giả định phục vụ học tập**. Bạn không cần tạo server, API hoặc dữ liệu người dùng thật.

### 18.1. Dữ kiện biên tập

| Trường | Giá trị yêu cầu |
| --- | --- |
| Tiêu đề bài (h1) | Học HTML từ cấu trúc tài liệu |
| Tên website | Thư viện WEB_HTML |
| Ngôn ngữ chính | `vi` |
| Tóm tắt trong bài | “Bài viết hướng dẫn tổ chức head, heading và liên kết giữa các phần.” |
| Tác giả minh họa | Nhóm biên soạn HTML (ví dụ) |
| Ngày xuất bản minh họa | 15/03/2026, `datetime="2026-03-15"` |
| Định dạng | Một tệp HTML, UTF-8 |
| JavaScript | **Không bắt buộc**; mục lục phải hoạt động khi JS tắt |
| Hình ảnh | Tùy chọn; nếu có, cần alt/caption và tài nguyên thật |

### 18.2. Dàn ý bắt buộc

```text
h1 Học HTML từ cấu trúc tài liệu

h2 Mục lục

h2 Tài liệu HTML cơ bản
  h3 Head và metadata
  h3 Body và nội dung

h2 Cấu trúc tiêu đề và liên kết
  h3 Hệ thống h1-h3
  h3 Liên kết fragment

h2 Kiểm tra trước xuất bản

h2 Tài liệu tham khảo
```

Đặt ID cho mỗi h2/h3 trong phần bài viết để link mục lục có thể trỏ đến. Không đặt ID trùng, không dùng ID là chuỗi chứa dấu cách.

### 18.3. Phần A — Cấu trúc tài liệu

1. Viết doctype, `html lang="vi"`, head và body.
2. Thêm `meta charset="utf-8"` sớm trong head.
3. Thêm `meta name="viewport"`.
4. Viết `title` chứa tên bài và website, phù hợp với h1.
5. Viết `meta name="description"` tóm tắt đúng đề.
6. Dùng `main` và `article` để đặt bài viết.
7. Viết header bài có h1, tác giả giả định và ngày `time`.

### 18.4. Phần B — Mục lục và heading

1. Đặt một `nav` cho mục lục, có heading nhìn thấy và tên truy cập.
2. Viết danh sách có thứ tự chứa link đến bốn mục h2 của bài viết.
3. Với hai mục có h3, tạo danh sách con chứa link tới mỗi h3.
4. Mỗi href fragment phải khớp một ID duy nhất.
5. Không chọn h3/h4 chỉ vì cỡ chữ; cấp heading phải theo dàn ý.
6. Cuối bài có link quay lại mục lục.
7. Không dùng `href="#"` để thay nút hoặc để trống đường dẫn.

### 18.5. Phần C — Nội dung và nguồn

1. Viết ít nhất hai đoạn văn có ý nghĩa trong mỗi h2 chính.
2. Trong mục “Head và metadata”, giải thích khác biệt `title` và `h1`.
3. Trong mục “Body và nội dung”, giải thích vai trò main/article.
4. Trong mục “Liên kết fragment”, có một ví dụ link tới ID thật.
5. Thêm danh sách kiểm tra ít nhất bốn mục.
6. Thêm ít nhất một tài liệu tham khảo có **tên link mô tả rõ đích**.
7. Nếu có ảnh, dùng `figure`, `img[alt]`, kích thước và `figcaption` phù hợp.
8. Không giữ link trỏ tới URL giả nếu định xuất bản thật.

### 18.6. Phần D — Kiểm thử

1. Mở trang ở viewport hẹp và phóng to.
2. Tắt JavaScript, kiểm tra mục lục vẫn hoạt động.
3. Dùng Tab và Enter mở từng link trong mục lục.
4. Dùng trình đọc màn hình nếu có, liệt kê headings và landmarks.
5. Kiểm tra mọi ID là duy nhất, mọi link fragment có đích.
6. Chạy HTML checker phù hợp với `text/html`.
7. Tắt CSS, xem cấu trúc có còn rõ không.
8. Nếu có ảnh, chặn file ảnh và kiểm tra alt/caption.
9. Xem trang trong DevTools Elements và so với HTML nguồn.
10. Ghi ít nhất ba giới hạn mà HTML checker **không tự xác minh**.

## 19. Gợi ý lời giải và tiêu chí tự chấm

Đây là **mẫu đối chiếu**, không phải đáp án duy nhất. Người học nên tự viết trước, sau đó so cấu trúc, nội dung và hành vi.

### 19.1. Khung HTML đáp ứng yêu cầu chính

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>
    Học HTML từ cấu trúc tài liệu | Thư viện WEB_HTML
  </title>
  <meta name="description"
        content="Bài viết hướng dẫn tổ chức head,
                 heading và liên kết giữa các phần.">
</head>
<body>
  <main>
    <article>
      <header>
        <h1>Học HTML từ cấu trúc tài liệu</h1>
        <p>
          Biên soạn: Nhóm biên soạn HTML (ví dụ).
          Xuất bản:
          <time datetime="2026-03-15">15/03/2026</time>.
        </p>
        <p>
          Bài viết hướng dẫn tổ chức head,
          heading và liên kết giữa các phần.
        </p>
      </header>

      <nav aria-labelledby="toc-title">
        <h2 id="toc-title">Mục lục</h2>
        <ol>
          <li>
            <a href="#tai-lieu">Tài liệu HTML cơ bản</a>
            <ol>
              <li><a href="#head">Head và metadata</a></li>
              <li><a href="#body">Body và nội dung</a></li>
            </ol>
          </li>
          <li>
            <a href="#cau-truc">Cấu trúc tiêu đề và liên kết</a>
            <ol>
              <li><a href="#headings">Hệ thống h1-h3</a></li>
              <li><a href="#fragments">Liên kết fragment</a></li>
            </ol>
          </li>
          <li>
            <a href="#kiem-tra">Kiểm tra trước xuất bản</a>
          </li>
          <li>
            <a href="#nguon">Tài liệu tham khảo</a>
          </li>
        </ol>
      </nav>

      <section>
        <h2 id="tai-lieu">Tài liệu HTML cơ bản</h2>
        <p>
          Tài liệu HTML có head để mô tả metadata
          và body để chứa nội dung chính của trang.
        </p>

        <h3 id="head">Head và metadata</h3>
        <p>
          title đặt tên tài liệu trong tab;
          h1 là tiêu đề nội dung hiển thị.
        </p>

        <h3 id="body">Body và nội dung</h3>
        <p>
          main nhận diện nội dung chính,
          article chứa một bài có thể đứng độc lập.
        </p>
      </section>

      <section>
        <h2 id="cau-truc">Cấu trúc tiêu đề và liên kết</h2>
        <p>
          Heading tạo thứ bậc, liên kết giúp
          người đọc đến phần mình cần.
        </p>

        <h3 id="headings">Hệ thống h1-h3</h3>
        <p>
          h1 đặt tên bài; h2 là mục lớn;
          h3 là mục con của h2.
        </p>

        <h3 id="fragments">Liên kết fragment</h3>
        <p>
          Ví dụ:
          <a href="#kiem-tra">
            Đến phần kiểm tra trước xuất bản
          </a>.
        </p>
      </section>

      <section>
        <h2 id="kiem-tra">Kiểm tra trước xuất bản</h2>
        <ol>
          <li>Metadata đúng nội dung bài.</li>
          <li>Heading có cấp hợp lý.</li>
          <li>Mục lục có ID đích duy nhất.</li>
          <li>Trang đọc được khi không có JavaScript.</li>
        </ol>
      </section>

      <section>
        <h2 id="nguon">Tài liệu tham khảo</h2>
        <p>
          Đọc thêm:
          <a href="https://html.spec.whatwg.org/multipage/">
            HTML Living Standard
          </a>.
        </p>
      </section>

      <footer>
        <p><a href="#toc-title">Quay lại mục lục</a></p>
      </footer>
    </article>
  </main>
</body>
</html>
```

Để đáp ứng **mức nội dung chi tiết trong đề**, người học cần **mở rộng những đoạn văn ngắn ở khung trên** thành ít nhất hai đoạn có ý nghĩa trong mỗi mục h2 chính theo yêu cầu Phần C. Mẫu code chủ yếu giúp tự đối chiếu **khung ngữ nghĩa và liên kết**, không được xem là đã hoàn thiện mọi tiêu chí độ sâu nội dung.

### 19.2. Bảng tự chấm

| Tiêu chí | Điểm tối đa | Điều kiện đạt |
| --- | ---: | --- |
| Document và metadata | 20 | Doctype, UTF-8, lang, title, description, viewport. |
| Cấu trúc ngữ nghĩa | 15 | Main/article/header/section/footer dùng đúng mục đích. |
| Hệ thống heading | 15 | H1–H3 phản ánh dàn ý, tên mục rõ ràng. |
| Mục lục và fragment | 20 | Nav có tên, link có đích, ID duy nhất, hoạt động không JS. |
| Nội dung và thông tin biên tập | 10 | Tóm tắt, tác giả/ngày giả định, đoạn văn, nguồn rõ ràng. |
| Khả năng tiếp cận | 10 | Bàn phím, screen reader, zoom và tên liên kết phù hợp. |
| Kiểm tra và fallback | 10 | Validator, no-JS/no-CSS và thử tài nguyên lỗi. |
| **Tổng** | **100** | Điểm là hướng dẫn tự đánh giá, không phải chứng nhận tiêu chuẩn. |

### 19.3. Ví dụ lỗi để tự sửa

Cho đoạn:

```html
<title>Trang chủ</title>

<!-- Trong body -->
<h1>Học HTML từ cấu trúc tài liệu</h1>

<h3 id="muc-1">Tài liệu HTML cơ bản</h3>

<nav>
  <a href="#muc-2">Đi tới phần tài liệu</a>
</nav>
```

Hãy nhận diện:

1. `title` không thể hiện cùng chủ đề với h1.
2. “Tài liệu HTML cơ bản” là mục lớn nên thường dùng `h2`, không phải h3 ngay sau h1.
3. `href="#muc-2"` không khớp ID `muc-1` nếu không có đích khác.
4. `nav` chưa có tên mô tả khi trang có thể có nhiều vùng điều hướng.
5. Mục lục chưa có danh sách rõ nếu thực tế có nhiều mục; cần xây theo dàn ý đầy đủ.

Mẫu sửa:

```html
<!-- Trong head -->
<title>
  Học HTML từ cấu trúc tài liệu | Thư viện WEB_HTML
</title>

<!-- Trong body, dưới h1 -->
<nav aria-label="Mục lục bài viết">
  <ol>
    <li><a href="#muc-1">Tài liệu HTML cơ bản</a></li>
  </ol>
</nav>

<h2 id="muc-1">Tài liệu HTML cơ bản</h2>
```

### 19.4. Câu hỏi tự kiểm tra

1. Vì sao `<title>` không thể thay thế `<h1>`?
2. Vì sao dùng `lang="vi"` trên `html`?
3. Meta description có tự bảo đảm xuất hiện trên trang kết quả tìm kiếm không?
4. Khi nào nội dung nên nằm trong `article` thay vì một div trang trí?
5. `main` và `nav` có vai trò khác nhau thế nào?
6. Một h3 đặt ngay sau h1 có nên là lựa chọn mặc định để “chữ nhỏ” không?
7. Vì sao các liên kết mục lục cần `href="#..."` và ID duy nhất?
8. Nếu hai phần tử có cùng ID, điều gì có thể xảy ra?
9. Mục lục có cần JavaScript để hoạt động không?
10. Khi thêm một h3 mới, người biên tập cần kiểm tra gì trong mục lục?
11. `time[datetime]` giúp gì cho bài viết?
12. `figure`, `figcaption` và `img[alt]` có các vai trò nào?
13. Nếu CSS không tải, cấu trúc heading có còn nguyên không?
14. Vì sao không nên đặt nội dung chính chỉ trong file JavaScript tải từ ngoài?
15. HTML validator có chứng minh các link ngoài trả HTTP 200 không?
16. Khi đổi tên h2, có luôn cần đổi ID của nó không?
17. Link “Xem thêm” lặp nhiều lần có dễ hiểu bằng danh sách link của screen reader không?
18. Canonical URL trong một bài xuất bản thật nên lấy từ đâu?
19. Khi zoom lớn, yếu tố nào của mục lục cần quan sát?
20. Bài viết có metadata đẹp nhưng thiếu nội dung hữu ích có đạt mục tiêu dự án không?

**Tự đối chiếu:** (1) Title dùng cho tên tài liệu/tab, h1 là heading nội dung. (2) Mô tả ngôn ngữ chính để các công cụ xử lý đúng hơn. (3) Không. (4) Khi nội dung có thể đứng độc lập theo ngữ cảnh. (5) Main là nội dung chính, nav là nhóm điều hướng. (6) Không; cấp theo dàn ý. (7) Để link dẫn tới đúng phần. (8) Có thể dẫn sai hoặc gây tham chiếu mơ hồ. (9) Không. (10) ID và link tương ứng nếu mục con được liệt kê. (11) Biểu diễn thời gian máy đọc được cùng bản hiển thị. (12) Nhóm minh họa, chú thích và văn bản thay thế. (13) Có. (14) Mạng/JS lỗi làm mất bài. (15) Không. (16) Không; giữ ID ổn định giúp link cũ tiếp tục hoạt động. (17) Không. (18) URL chính thức của từng trang đã triển khai. (19) Chữ/link không tràn và focus còn nhìn thấy. (20) Không.

## 20. Ghi nhớ và cách áp dụng

- **Bắt đầu từ dàn ý nội dung**: xác định một tiêu đề bài, các mục chính và mục con trước khi chọn class CSS.
- **Metadata trong head và nội dung trong body có nhiệm vụ khác nhau**: `title` cho tên tài liệu, `meta description` cho mô tả, `h1` cho tiêu đề hiển thị. Kết hợp với `lang`, `charset` và `viewport` thích hợp.
- **Dùng HTML ngữ nghĩa**: `main` cho nội dung chính, `article` cho bài viết tương đối độc lập, `header/footer` cho thông tin mở/kết theo ngữ cảnh, `section` cho nhóm nội dung có chủ đề.
- **Cấp heading phản ánh thứ bậc ý tưởng**, không phải độ lớn font: h1 cho bài, h2 cho phần lớn, h3 cho mục con.
- **Mục lục là điều hướng thật**: `nav` có tên, các `a href="#id"` và ID duy nhất. Không cần JavaScript để nhảy đến phần đích.
- **Nội dung biên tập phải trung thực**: ngày trong `time`, tác giả, nguồn, canonical hoặc Open Graph phải dựa trên thông tin thật khi xuất bản, không giữ dữ kiện mẫu.
- **Kiểm tra cả cấu trúc lẫn trải nghiệm**: validator, Elements, bàn phím, trình đọc màn hình, zoom, viewport hẹp và liên kết fragment.
- **Bền vững trước lỗi tài nguyên**: nội dung cốt lõi phải nằm trong HTML, không phụ thuộc hoàn toàn script, font hay ảnh; link và heading vẫn có ý nghĩa khi CSS tải lỗi.

### Tài liệu tham khảo kỹ thuật

- [HTML Living Standard](https://html.spec.whatwg.org/multipage/).
- [MDN – Phần tử article](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/article).
- [MDN – Phần tử nav](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/nav).
- [MDN – Các phần tử h1–h6](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/Heading_Elements).
- [MDN – Global attribute id](https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes/id).
- [MDN – Phần tử meta](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/meta).
- [W3C WAI – Tutorials về cấu trúc trang](https://www.w3.org/WAI/tutorials/page-structure/).
- [Nu Html Checker](https://validator.w3.org/nu/).

Một bài viết WEB_HTML tốt phải cho người đọc **biết mình đang ở đâu, tìm được phần cần đọc và hiểu nội dung ngay cả khi công nghệ bổ trợ không hoạt động**. Metadata rõ ràng, mục lục có link fragment thật và heading đúng cấp tạo nên nền tảng cho mục tiêu đó; kiểm thử trên trình duyệt và công nghệ hỗ trợ giúp xác nhận bài viết không chỉ đúng mã mà còn thực sự sử dụng được.

