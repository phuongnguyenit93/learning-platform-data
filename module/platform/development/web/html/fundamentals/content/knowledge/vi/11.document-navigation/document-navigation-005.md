# Điều hướng giữa các trang và giữ ngữ cảnh người dùng

Một người học đang đọc bài “Biểu mẫu HTML”, chuyển sang bài “Kiểm tra dữ liệu”, rồi quay lại danh sách khóa học. Nếu trang không cho biết **người đó đang ở đâu, đã đi qua đâu và làm cách nào trở lại công việc đang dở**, trải nghiệm sẽ bị đứt đoạn. Điều hướng tốt cần giúp người dùng trả lời ba câu hỏi:

1. **Tôi đang ở đâu?** Tiêu đề, đường dẫn phân cấp và trạng thái trang hiện tại phải rõ ràng.
2. **Tôi có thể đi đâu tiếp?** Liên kết phải có tên dễ hiểu và đưa đến đích thực sự.
3. **Làm sao tiếp tục từ ngữ cảnh trước đó?** Bộ lọc, từ khóa tìm kiếm, trang danh sách và vị trí đọc cần được giữ theo cách phù hợp.

HTML cung cấp các cơ chế nền tảng cho việc này: liên kết `<a href>`, vùng điều hướng `<nav>`, cấu trúc danh sách, địa chỉ URL, dấu neo `#fragment`, biểu mẫu `method="get"` và các thuộc tính trợ năng như `aria-current`.

Bài học thuộc chương **Điều hướng tài liệu** trong mô-đun **WEB_HTML**: xây dựng tài liệu HTML có ngữ nghĩa, dễ tiếp cận và vẫn hoạt động khi CSS, JavaScript hoặc tài nguyên mạng tải chậm hay gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **liên kết điều hướng** với **nút thực hiện hành động** và chọn phần tử đúng.
- Xây dựng điều hướng chính, đường dẫn phân cấp (*breadcrumbs*), điều hướng giữa các bài và liên kết trở về danh sách.
- Sử dụng URL đường dẫn, query string và fragment để giữ ngữ cảnh có thể chia sẻ.
- Đánh dấu trang hoặc bước hiện tại bằng `aria-current` và đặt tên cho nhiều vùng `nav`.
- Tạo biểu mẫu tìm kiếm bằng `GET` để từ khóa/bộ lọc được thể hiện trên URL.
- Hiểu điều gì được trình duyệt khôi phục khi dùng Back/Forward và điều gì cần ứng dụng quản lý.
- Kiểm tra thứ tự tập trung bàn phím, tiêu đề trang, vị trí đọc và khả năng hoạt động khi script không sẵn sàng.

## 2. Điều hướng là quan hệ giữa các tài liệu

Liên kết là cách HTML gốc thể hiện khả năng chuyển từ tài liệu này đến tài liệu khác. Ví dụ:

```html
<p>
  Đọc tiếp:
  <a href="/html/bieu-mau">Biểu mẫu HTML</a>
</p>
```

Khi người dùng kích hoạt liên kết, trình duyệt có thể điều hướng đến URL đích theo cơ chế thông thường. Người dùng cũng có thể mở liên kết trong tab khác, sao chép địa chỉ, dùng Back hoặc lưu dấu trang, tùy môi trường trình duyệt.

Ngược lại, nút thường dành cho **hành động tại chỗ**, như mở bảng điều khiển, gửi biểu mẫu hoặc bật một phần nội dung:

```html
<!-- Đúng: điều hướng đến tài liệu khác -->
<a href="/html/bieu-mau">Đọc bài Biểu mẫu HTML</a>

<!-- Đúng: thực hiện hành động trong giao diện -->
<button type="button">Mở bộ lọc</button>
```

Không tạo một `<button>` rồi gắn `onclick` chỉ để thay thế liên kết khi mục đích thật sự là chuyển trang:

```html
<!-- Phụ thuộc JavaScript và không có ngữ nghĩa liên kết -->
<button type="button" onclick="location.href='/html/bieu-mau'">
  Đọc bài
</button>

<!-- Phù hợp hơn -->
<a href="/html/bieu-mau">Đọc bài Biểu mẫu HTML</a>
```

Liên kết `href` là **khả năng sẵn có trong HTML**, nên vẫn dùng được khi JavaScript bị lỗi. Nếu liên kết thay đổi vị trí trong trang hiện tại, vẫn dùng `<a href="#...">` thay vì nút chỉ vì nó có thể cuộn màn hình.

### Tên liên kết phải giúp hiểu điểm đến

```html
<!-- Kém rõ ràng khi đọc độc lập -->
<a href="/html/form">Bấm vào đây</a>

<!-- Rõ nghĩa hơn -->
<a href="/html/form">Học cách tạo biểu mẫu HTML</a>
```

Người dùng công nghệ hỗ trợ có thể liệt kê liên kết ngoài ngữ cảnh của đoạn văn. Vì vậy, tên liên kết nên mô tả nội dung đích, thay vì lặp đi lặp lại “Xem thêm”.

## 3. Các thành phần của URL dùng để giữ ngữ cảnh

Một URL có thể mang nhiều thành phần; mỗi thành phần phục vụ một mục đích riêng. Xét địa chỉ minh họa:

```text
https://example.org/bai-viet?chu-de=html&trang=2#ket-qua
                   └───────┘ └─────────────────┘ └──────┘
                    đường dẫn   chuỗi truy vấn     fragment
```

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Đường dẫn (*path*) | Xác định tài nguyên hoặc trang | `/bai-viet` |
| Chuỗi truy vấn (*query string*) | Mang tham số như tìm kiếm, lọc, phân trang | `?chu-de=html&trang=2` |
| Dấu neo (*fragment*) | Xác định vị trí hoặc trạng thái trong tài liệu đích | `#ket-qua` |

Với một người đang xem **bài viết chủ đề HTML ở trang danh sách số 2**, phần `?chu-de=html&trang=2` có thể giúp tái tạo danh sách đã lọc khi họ quay lại. `#ket-qua` có thể giúp đưa màn hình tới khu vực kết quả.

**Giới hạn quan trọng:** URL chỉ giữ được ngữ cảnh mà website có thiết kế để diễn giải. Viết một tham số `?trang=2` không tự khiến trang hiển thị dữ liệu trang 2; máy chủ hoặc ứng dụng phải đọc tham số và trả về đúng nội dung.

### Đường dẫn tuyệt đối và tương đối

```html
<!-- Đường dẫn theo gốc website -->
<a href="/khoa-hoc/html">Khóa học HTML</a>

<!-- Đường dẫn tương đối với URL hiện tại -->
<a href="bai-tiep-theo.html">Bài tiếp theo</a>

<!-- Liên kết đầy đủ đến website khác -->
<a href="https://html.spec.whatwg.org/">HTML Standard</a>
```

Đường dẫn bắt đầu bằng `/` được phân giải theo gốc của origin hiện tại. Đường dẫn không bắt đầu bằng `/` thường phụ thuộc vị trí URL hiện tại (và URL cơ sở của tài liệu, nếu được đặt). Khi một bài được chuyển sang thư mục khác, liên kết tương đối có thể trỏ sang đích mới ngoài ý muốn.

Không có một dạng URL phù hợp với mọi dự án. Điều quan trọng là chọn quy ước nhất quán, kiểm tra các đường dẫn thực tế và tránh làm mất query/fragment có ý nghĩa.

### Dấu `&` trong thuộc tính `href`

Trong HTML nguồn, khi có nhiều tham số query, nên viết `&amp;` trong thuộc tính:

```html
<a href="/bai-viet?chu-de=html&amp;trang=2">
  Danh sách bài HTML – trang 2
</a>
```

Trình duyệt diễn giải `&amp;` thành ký tự `&` trong địa chỉ điều hướng thực tế. Không phải URL hiển thị ra thanh địa chỉ sẽ chứa nguyên chuỗi `&amp;`.

## 4. Tạo điều hướng chính bằng `<nav>`

`<nav>` được sử dụng cho những nhóm liên kết điều hướng quan trọng. Danh sách `<ul>` là cấu trúc phổ biến để nhóm các liên kết ngang cấp.

```html
<header>
  <p>Thư viện HTML</p>

  <nav aria-label="Điều hướng chính">
    <ul>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/khoa-hoc">Khóa học</a></li>
      <li><a href="/tai-lieu">Tài liệu</a></li>
      <li><a href="/ho-tro">Hỗ trợ</a></li>
    </ul>
  </nav>
</header>
```

Từ cấu trúc này:

- `header` cung cấp vùng đầu trang.
- `nav` xác định khu vực điều hướng.
- `aria-label` giúp đặt tên vùng, hữu ích khi trang có nhiều `nav`.
- `ul` và `li` tạo tập hợp liên kết có ngữ nghĩa.
- `a href` giúp các mục hoạt động mà không phải đợi mã JavaScript.

Không cần dùng `nav` cho **mọi** liên kết đơn lẻ trong bài viết. Liên kết “Đọc bài khác” trong một đoạn văn có thể chỉ cần `<a>`. Dùng `nav` khi các liên kết tạo thành **một nhóm điều hướng có vai trò riêng**.

### Đặt tên cho các vùng `nav` khác nhau

```html
<nav aria-label="Điều hướng chính">
  <!-- Các trang chính của website -->
</nav>

<main>
  <article>
    <h1>Biểu mẫu HTML</h1>
    <!-- Nội dung bài học -->
  </article>

  <nav aria-label="Điều hướng bài học">
    <!-- Bài trước và bài tiếp theo -->
  </nav>
</main>
```

Khi tên các vùng rõ ràng và khác nhau, người dùng trình đọc màn hình có thể dễ phân biệt vùng điều hướng chung với điều hướng riêng cho bài học. Trong ví dụ này, các chú thích chỉ là chỗ giữ chỗ để minh họa vị trí, không thay cho các liên kết thực khi triển khai.

## 5. Giữ định hướng bằng đường dẫn phân cấp (*breadcrumbs*)

Breadcrumbs mô tả đường đi từ cấp bao quát đến trang hiện tại. Đây là **quan hệ phân cấp nội dung**, không nhất thiết là lịch sử nhấp thực tế của người dùng.

```html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/khoa-hoc/html">HTML cơ bản</a></li>
    <li><span aria-current="page">Biểu mẫu HTML</span></li>
  </ol>
</nav>
```

Vì đường dẫn có thứ tự từ cấp cao xuống cấp chi tiết, `ol` là lựa chọn thường phù hợp. `aria-current="page"` cho biết đây là trang đang được trình bày; phần tử hiện tại có thể là `span` không có liên kết, hoặc là một `a` trỏ tới trang hiện tại.

Breadcrumbs giúp người học hiểu **bài đang thuộc khóa học nào** và nhanh chóng quay về cấp cao hơn. Tuy nhiên, không nên coi breadcrumbs là nút “Quay lại” vì người dùng có thể đến bài này từ trang tìm kiếm, một email hoặc một liên kết trực tiếp, không đi qua các cấp phân cấp ấy.

### Trạng thái hiện tại với `aria-current`

`aria-current` là thuộc tính ARIA nhận các giá trị như `page`, `step`, `location`, `date`, `time` hoặc `true`/`false`. Với điều hướng giữa các trang, `aria-current="page"` thường rõ nghĩa nhất:

```html
<nav aria-label="Danh mục">
  <ul>
    <li><a href="/html">Tổng quan</a></li>
    <li><a href="/html/forms" aria-current="page">Biểu mẫu</a></li>
    <li><a href="/html/tables">Bảng</a></li>
  </ul>
</nav>
```

Đừng mặc định dùng `aria-selected` để đánh dấu trang đang xem; `aria-selected` thuộc những mẫu tương tác khác như tab, listbox hoặc grid. `aria-current` phù hợp khi muốn đánh dấu **mục hiện tại trong tập các mục liên quan**.

Tác giả phải cập nhật `aria-current` cho đúng trang sau mỗi lần điều hướng. Việc đặt lớp CSS `class="active"` riêng lẻ không tự cung cấp thông tin hiện tại cho công nghệ hỗ trợ.

## 6. Điều hướng bài trước, bài sau và quay lại khóa học

Trong một lộ trình học có trình tự, liên kết “Bài trước” và “Bài tiếp theo” giúp tiếp tục mà không phải mở lại toàn bộ danh mục.

```html
<article>
  <h1>Biểu mẫu HTML</h1>
  <p>Học cách tạo và gắn nhãn trường nhập.</p>
</article>

<nav aria-label="Điều hướng bài học">
  <ul>
    <li><a href="/khoa-hoc/html/bang">Bài trước: Bảng HTML</a></li>
    <li><a href="/khoa-hoc/html">Trở về mục lục HTML</a></li>
    <li><a href="/khoa-hoc/html/media">Bài tiếp theo: Đa phương tiện</a></li>
  </ul>
</nav>
```

Tên liên kết nêu rõ nội dung đích. Trên trang đầu hoặc cuối của khóa học, chỉ hiển thị những liên kết có đích hợp lệ; tránh hiển thị một liên kết thiếu `href` nhưng trông như có thể nhấp.

### “Trở về mục lục” và “Quay lại trang trước” khác nhau

Một liên kết `href="/khoa-hoc/html"` luôn dẫn đến mục lục HTML. Trong khi đó, nút Back của trình duyệt thường quay về **mục trong lịch sử điều hướng** trước đó; đó có thể là trang tìm kiếm, một bài khác hoặc một website ngoài.

Không nên đặt tên “Quay lại trang trước” cho một liên kết cố định tới mục lục, vì lời hứa và hành vi không khớp. Hãy dùng “Trở về mục lục HTML” hoặc “Xem các bài trong khóa học HTML” khi URL đã cố định.

## 7. Giữ ngữ cảnh tìm kiếm và lọc bằng query string

Giả sử người dùng đang xem danh sách bài viết với:

- Từ khóa: `html`
- Chủ đề: `forms`
- Trang kết quả: `3`

Một URL có thể biểu diễn ngữ cảnh đó:

```text
/tai-lieu?q=html&chu-de=forms&trang=3
```

Khi từ khóa, bộ lọc và số trang nằm trong URL, người dùng có thể đánh dấu, chia sẻ và quay lại danh sách đã chọn, **nếu website triển khai việc đọc tham số và dựng lại trạng thái tương ứng**.

### Biểu mẫu tìm kiếm `GET` có thể hoạt động không cần JavaScript

```html
<form action="/tai-lieu" method="get" role="search">
  <label for="tu-khoa">Tìm tài liệu</label>
  <input id="tu-khoa"
         name="q"
         type="search"
         value="html">

  <label for="chu-de">Chủ đề</label>
  <select id="chu-de" name="chu-de">
    <option value="">Tất cả chủ đề</option>
    <option value="forms" selected>Biểu mẫu</option>
    <option value="tables">Bảng</option>
  </select>

  <button type="submit">Tìm kiếm</button>
</form>
```

Khi gửi biểu mẫu với `method="get"`, trình duyệt tạo URL có các cặp tên – giá trị từ những điều khiển gửi được, theo quy tắc mã hóa của biểu mẫu. Với lựa chọn minh họa, kết quả tương đương:

```text
/tai-lieu?q=html&chu-de=forms
```

Máy chủ cần đọc các tham số, chọn đúng dữ liệu và **render lại biểu mẫu với từ khóa/bộ lọc đang chọn**. Những giá trị `value="html"` và `selected` trong mã chỉ minh họa trạng thái khi trang đã được trả về cho người dùng; để giữ trạng thái thật, ứng dụng phải lấy chúng từ truy vấn hợp lệ.

Nếu trang có nhiều bộ lọc, hãy giữ các tham số có ý nghĩa khi đổi một bộ lọc hoặc chuyển trang. Ví dụ:

```html
<nav aria-label="Các trang kết quả">
  <a href="/tai-lieu?q=html&amp;chu-de=forms&amp;trang=2">
    Trang trước
  </a>
  <a href="/tai-lieu?q=html&amp;chu-de=forms&amp;trang=4">
    Trang tiếp theo
  </a>
</nav>
```

Ở ví dụ, đang xem trang 3. Hai liên kết giữ nguyên `q=html` và `chu-de=forms`, thay đổi duy nhất `trang`.

**Quy tắc thực tế:** Nếu một bộ lọc thay đổi làm kết quả hiện tại không còn nằm trên trang đang xem, ứng dụng nên xác định cách cập nhật số trang, thường quay về trang đầu khi có bộ lọc mới. Không để người dùng gặp “Không có kết quả” giả chỉ vì giữ lại số trang vượt quá phạm vi.

### Không đưa dữ liệu nhạy cảm lên URL

Query string phù hợp cho trạng thái **có thể chia sẻ và không nhạy cảm** như từ khóa công khai, trang kết quả hoặc loại tài liệu. Tránh đặt mật khẩu, mã truy cập riêng hoặc thông tin cá nhân nhạy cảm trong URL: URL có thể xuất hiện trong lịch sử trình duyệt, log hoặc công cụ phân tích.

## 8. Giữ vị trí đọc bằng fragment

Fragment bắt đầu bằng dấu `#`. Khi liên kết trỏ đến một `id` có trong tài liệu, trình duyệt có thể cuộn đến phần tử tương ứng theo hành vi mặc định:

```html
<nav aria-label="Mục lục bài viết">
  <ul>
    <li><a href="#gioi-thieu">Giới thiệu</a></li>
    <li><a href="#cau-truc">Cấu trúc HTML</a></li>
    <li><a href="#thuc-hanh">Thực hành</a></li>
  </ul>
</nav>

<main>
  <h1>Hướng dẫn HTML</h1>

  <section id="gioi-thieu">
    <h2>Giới thiệu</h2>
    <p>HTML mô tả cấu trúc nội dung web.</p>
  </section>

  <section id="cau-truc">
    <h2>Cấu trúc HTML</h2>
    <p>Doctype, html, head và body tạo khung tài liệu.</p>
  </section>

  <section id="thuc-hanh">
    <h2>Thực hành</h2>
    <p>Tạo một trang có tiêu đề và đoạn văn.</p>
  </section>
</main>
```

Tác dụng:

- `href="#thuc-hanh"` đưa người dùng tới vùng có `id="thuc-hanh"`.
- URL có thể trở thành `.../huong-dan#thuc-hanh` và được chia sẻ để mở thẳng phần thực hành.
- Cơ chế điều hướng này có thể dùng **không cần JavaScript**.
- `id` trong tài liệu phải duy nhất và ổn định; thay đổi `id` có thể làm hỏng liên kết cũ.

Có thể trỏ đến một phần của **trang khác**:

```html
<a href="/html/huong-dan#thuc-hanh">
  Mở phần thực hành trong bài hướng dẫn
</a>
```

Đối với các trang dài, fragment giúp giữ **vị trí nội dung cụ thể** tốt hơn một URL chỉ đến đầu trang. Tuy nhiên, việc khôi phục chính xác vị trí cuộn vẫn chịu ảnh hưởng của nội dung tải động, kích thước tài nguyên và hành vi trình duyệt.

### Thanh đầu trang cố định không được che tiêu đề đích

Nếu website dùng header cố định hoặc sticky, phần tử đích có thể bị che khi trình duyệt cuộn tới nó. CSS có thể tạo khoảng đệm hợp lý:

```css
[id] {
  scroll-margin-top: 5rem;
}
```

Giải pháp này phục vụ trình bày; liên kết fragment vẫn mang ngữ nghĩa và vẫn có thể hoạt động khi CSS không tải.

## 9. Tạo liên kết bỏ qua điều hướng (*skip link*)

Khi mỗi trang đều có nhiều liên kết trong header, người dùng bàn phím phải đi qua chúng trước khi tới nội dung. Một liên kết bỏ qua điều hướng giúp chuyển nhanh tới vùng chính:

```html
<a class="skip-link" href="#noi-dung">Bỏ qua điều hướng đến nội dung chính</a>

<header>
  <nav aria-label="Điều hướng chính">
    <ul>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/khoa-hoc">Khóa học</a></li>
    </ul>
  </nav>
</header>

<main id="noi-dung">
  <h1>Biểu mẫu HTML</h1>
  <p>Nội dung bài học bắt đầu tại đây.</p>
</main>
```

Có thể tạo kiểu để skip link chỉ xuất hiện rõ khi nhận tiêu điểm:

```css
.skip-link {
  position: absolute;
  left: 1rem;
  top: -5rem;
}

.skip-link:focus {
  top: 1rem;
  background: white;
  color: black;
  padding: 0.5rem;
}
```

Điều quan trọng là người dùng **nhìn thấy liên kết khi dùng bàn phím** và nó trỏ tới đúng vùng chính. Đừng xóa outline lấy tiêu điểm mà không cung cấp chỉ báo thay thế rõ ràng.

## 10. Giữ ngữ cảnh khi dùng Back và Forward

Trình duyệt duy trì **lịch sử điều hướng**. Với các liên kết trang thông thường, người dùng có thể sử dụng Back/Forward để quay lại tài liệu đã mở. Tùy trình duyệt và điều kiện, vị trí cuộn, giá trị một số biểu mẫu hoặc trạng thái trang có thể được khôi phục.

Tuy nhiên, không nên hứa rằng mọi trạng thái sẽ **luôn** được khôi phục:

| Loại ngữ cảnh | Có thể dựa vào điều gì? | Giới hạn |
| --- | --- | --- |
| Trang vừa truy cập | Lịch sử điều hướng và Back/Forward | Người dùng có thể đến từ nguồn khác hoặc mở tab mới. |
| Trang danh sách, từ khóa, bộ lọc | Tham số trong URL và ứng dụng render trạng thái | Ứng dụng phải đọc/kiểm tra tham số. |
| Một phần cụ thể trong bài | Fragment và `id` ổn định | Nội dung động có thể làm thay đổi vị trí cuộn. |
| Vị trí cuộn trước đó | Cơ chế khôi phục cuộn của trình duyệt | Không bảo đảm trong mọi điều kiện tải. |
| Dữ liệu biểu mẫu chưa gửi | Có thể được trình duyệt giữ trong một số trường hợp | Không thể coi là lưu nháp đáng tin cậy. |
| Bản nháp hoặc tác vụ đang làm dở | Cơ chế lưu trạng thái do ứng dụng thiết kế | Cần xử lý riêng, thường cần JavaScript và/hoặc máy chủ. |

### Điều gì xảy ra khi trang tải lại?

URL có thể vẫn chứa từ khóa và bộ lọc, nên ứng dụng có cơ hội khôi phục lại **trạng thái có thể suy ra từ URL**. Nhưng một bộ lọc chỉ được lưu trong biến JavaScript không có trong URL sẽ bị mất nếu ứng dụng không có cơ chế lưu hoặc phục hồi khác.

Vì vậy, khi người dùng cần “quay lại danh sách đã lọc”, việc thiết kế URL rõ ràng và render từ URL thường đáng tin cậy hơn chỉ dựa vào nút Back.

### Đừng thay lịch sử của người dùng một cách bất ngờ

Một website nên tránh các kỹ thuật chặn Back hoặc tự đẩy nhiều mục lịch sử không cần thiết. Nếu người dùng bấm “Trang trước”, họ phải có thể quay về một bước hợp lý. Điều hướng không nên khiến họ bị kẹt trong vòng lặp quay lại.

## 11. Phân biệt trạng thái trong URL với trạng thái giao diện tạm thời

Không phải trạng thái nào cũng có cùng yêu cầu duy trì.

| Trạng thái | Nơi lưu phù hợp thường gặp | Vì sao |
| --- | --- | --- |
| Từ khóa tìm kiếm công khai | Query string | Có thể chia sẻ, đánh dấu và tải lại. |
| Bộ lọc danh sách | Query string | Tái tạo cùng tập kết quả theo quy tắc ứng dụng. |
| Trang phân trang | Query string hoặc đường dẫn nhất quán | Dễ quay lại đúng trang. |
| Mục tiêu đọc trong bài | Fragment | Dẫn trực tiếp đến một vị trí có `id`. |
| Một menu phụ đang mở | Trạng thái giao diện tạm thời | Không phải mọi lần mở menu đều cần URL riêng. |
| Nội dung đang nhập chưa gửi | Lưu nháp phù hợp khi cần | Tránh mất dữ liệu khi tải lại hoặc bị lỗi mạng. |
| Đăng nhập và quyền truy cập | Cơ chế xác thực, phiên đăng nhập phía ứng dụng | Không lưu bí mật trong query string. |

Không nên bắt đầu bằng JavaScript cho mọi nhu cầu điều hướng. HTML cơ bản với `href`, `GET` và `fragment` đã xử lý được phần lớn nhu cầu **chuyển tài liệu và giữ vị trí thông tin**.

Những trạng thái phức tạp hơn có thể cần mã ứng dụng, nhưng nên có phương án phục hồi khi script không có sẵn nếu đó là chức năng cốt lõi.

## 12. Điều hướng trong ứng dụng JavaScript: những nghĩa vụ bổ sung

Một ứng dụng dùng JavaScript có thể chuyển nội dung mà không tải lại toàn bộ trang, đồng thời cập nhật URL bằng History API như `history.pushState()` hoặc `history.replaceState()`. Nhưng **việc thay đổi URL không tự tạo trang có ngữ nghĩa và dễ tiếp cận**.

Nếu triển khai điều hướng kiểu ứng dụng một trang, cần chú ý:

1. URL phải mô tả đúng màn hình hiện tại và có thể mở trực tiếp khi tải trang mới.
2. Nội dung chính cần được cập nhật thực sự, không chỉ đổi thanh địa chỉ.
3. `document.title` cần phù hợp với màn hình mới.
4. `aria-current="page"` trong điều hướng phải được cập nhật.
5. Tiêu điểm bàn phím cần được quản lý để người dùng hiểu mình đã tới nội dung mới, thường bằng cách chuyển tiêu điểm tới tiêu đề hoặc vùng chính thích hợp.
6. Back/Forward phải được xử lý để quay lại màn hình tương ứng (ví dụ lắng nghe `popstate` khi phù hợp).
7. Trang phải có cách xử lý lỗi tải nội dung, URL không tồn tại và liên kết mở trong tab mới.

### Ví dụ phân biệt hai lời gọi History API

```js
// Thêm một mục lịch sử mới khi chuyển đến trạng thái có thể quay lại.
history.pushState({ trang: 2 }, "", "/tai-lieu?trang=2");

// Thay URL của mục hiện tại khi cần chuẩn hóa hoặc chỉnh tham số
// mà không muốn tạo thêm một bước Back.
history.replaceState({ trang: 2 }, "", "/tai-lieu?trang=2");
```

Đoạn trên **chỉ thao tác trạng thái lịch sử và URL**. Nó không lấy dữ liệu trang 2, không render nội dung mới, không quản lý tiêu điểm và không tự thực hiện điều hướng mạng. Không dùng nó như một “trang mới hoàn chỉnh” nếu chưa có logic ứng dụng tương ứng.

Khi trang cần hoạt động ổn định dưới mạng kém, liên kết `<a href>` đến URL thật và máy chủ có thể trả về nội dung hữu ích là nền tảng đáng ưu tiên. JavaScript có thể nâng cấp trải nghiệm sau.

## 13. Khi chuyển trang, giúp người dùng nhận biết điểm đến

Một trang mới nên tự trả lời được “Tôi đang ở đâu?” ngay cả khi được mở trực tiếp qua liên kết chia sẻ.

Ví dụ cấu trúc cơ bản:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Biểu mẫu HTML – Khóa học HTML cơ bản</title>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/">Trang chủ</a></li>
        <li><a href="/khoa-hoc">Khóa học</a></li>
      </ul>
    </nav>
  </header>

  <nav aria-label="Đường dẫn phân cấp">
    <ol>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/khoa-hoc">Khóa học</a></li>
      <li><a href="/khoa-hoc/html">HTML cơ bản</a></li>
      <li><span aria-current="page">Biểu mẫu HTML</span></li>
    </ol>
  </nav>

  <main id="noi-dung">
    <article>
      <h1>Biểu mẫu HTML</h1>
      <p>Tìm hiểu cách dùng form, label và input.</p>
    </article>
  </main>
</body>
</html>
```

Các yếu tố phối hợp:

- `title` giúp nhận diện tài liệu trong tab và lịch sử.
- `lang="vi"` cho biết ngôn ngữ chính của nội dung.
- `h1` đặt tiêu đề rõ ràng ở vùng chính.
- Breadcrumbs thể hiện quan hệ phân cấp.
- Skip link hỗ trợ người dùng bàn phím.
- Các URL là liên kết HTML thực sự.

Trong ví dụ, breadcrumbs đánh dấu “Biểu mẫu HTML” là trang hiện tại bằng `aria-current="page"`. Mục “Khóa học” trong điều hướng chung vẫn là liên kết đến cấp bao quát, nên không tự nhận là trang đang mở.

## 14. Chuyển trang trong tab mới: cân nhắc ngữ cảnh

Liên kết thông thường được mở trong cùng tab:

```html
<a href="/html/danh-sach">Đọc bài Danh sách HTML</a>
```

Chỉ dùng `target="_blank"` khi có lý do rõ ràng. Việc mở tab mới có thể làm người dùng bối rối nếu không được báo trước:

```html
<a href="https://html.spec.whatwg.org/"
   target="_blank"
   rel="noopener">
  HTML Standard (mở trong tab mới)
</a>
```

`rel="noopener"` bảo đảm tài liệu đích không có quyền truy cập đối tượng `window.opener` của trang mở trong những trường hợp liên quan. Đây là lựa chọn phòng ngừa tốt khi mở tab mới, dù nhiều trình duyệt hiện đại đã áp dụng ngầm tương tự cho `target="_blank"`.

Nếu người dùng đang làm một tác vụ nhiều bước, tự động mở tab mới không phải cách đáng tin cậy để “giữ ngữ cảnh”. Nên xem xét **liên kết cùng tab, URL trạng thái rõ ràng và nút Back**, vì chúng hỗ trợ hành trình dự đoán được hơn.

## 15. Ví dụ hoàn chỉnh: danh sách đã lọc và trang chi tiết

Một hành trình thường gặp:

1. Người học mở danh sách tài liệu về biểu mẫu ở trang 2.
2. Họ chọn bài “Gắn nhãn cho ô nhập”.
3. Ở trang chi tiết, họ muốn quay lại danh sách cùng bộ lọc để đọc tiếp.

Danh sách có URL:

```text
/tai-lieu?chu-de=forms&trang=2
```

Trang danh sách có thể cung cấp liên kết trực tiếp tới bài viết; URL của danh sách đã lưu bộ lọc để lịch sử Back có cơ sở khôi phục trang trước đó:

```html
<main>
  <h1>Tài liệu về biểu mẫu – trang 2</h1>

  <ul>
    <li>
      <a href="/bai-viet/gan-nhan-o-nhap">
        Gắn nhãn cho ô nhập
      </a>
    </li>
    <li>
      <a href="/bai-viet/kiem-tra-du-lieu">
        Kiểm tra dữ liệu biểu mẫu
      </a>
    </li>
  </ul>
</main>
```

Trên trang bài viết, cách đơn giản hơn việc tự mang mã ngữ cảnh qua mọi URL là cung cấp đường dẫn quay lại cụ thể khi ứng dụng đã biết danh sách người dùng đến từ đâu, chẳng hạn:

```html
<article>
  <h1>Gắn nhãn cho ô nhập</h1>
  <p>Phần tử label giúp người dùng hiểu ý nghĩa trường nhập.</p>
</article>

<nav aria-label="Liên kết liên quan">
  <a href="/tai-lieu?chu-de=forms&amp;trang=2">
    Trở lại tài liệu biểu mẫu – trang 2
  </a>
</nav>
```

Đoạn trên là **ví dụ đã biết trước ngữ cảnh**. Trong hệ thống thực tế, máy chủ hoặc ứng dụng cần tạo liên kết quay lại dựa trên trạng thái hợp lệ đã nhận; không nên mặc định mọi người đều đến từ “trang 2”. Với người mở trực tiếp trang bài viết, một liên kết ổn định như “Xem tất cả tài liệu biểu mẫu” là phương án hữu ích.

### Khi nào nên mang query khi chuyển sang trang chi tiết?

- Nếu trạng thái giúp người học quay lại đúng tập kết quả, có thể tạo một **tham số quay lại có kiểm soát** hoặc liên kết quay lại do ứng dụng sinh ra.
- Chỉ chấp nhận các tham số đích quay lại **được kiểm tra** để tránh tạo liên kết chuyển hướng ngoài ý muốn.
- Không yêu cầu người dùng phụ thuộc vào một mã ngữ cảnh bí ẩn; liên kết quay lại nên có tên diễn đạt rõ đích đến.
- Nếu không cần lưu ngữ cảnh chi tiết, có thể dựa vào Back và một liên kết tới danh mục chính.

## 16. Những lỗi thường gặp và cách sửa

### Lỗi 1: Dùng nút thay liên kết để chuyển trang

```html
<!-- Không cần JavaScript chỉ để mở một bài học -->
<button type="button" onclick="location.href='/html/danh-sach'">
  Đọc danh sách HTML
</button>

<!-- Phù hợp hơn -->
<a href="/html/danh-sach">Đọc bài Danh sách HTML</a>
```

### Lỗi 2: Mọi liên kết đều mang tên “Xem thêm”

```html
<!-- Khó hiểu khi công nghệ hỗ trợ liệt kê riêng các liên kết -->
<a href="/html/forms">Xem thêm</a>
<a href="/html/tables">Xem thêm</a>

<!-- Rõ đích đến -->
<a href="/html/forms">Tìm hiểu biểu mẫu HTML</a>
<a href="/html/tables">Tìm hiểu bảng HTML</a>
```

### Lỗi 3: Quên giữ bộ lọc khi phân trang

```html
<!-- Sai ngữ cảnh: làm mất q và chu-de hiện tại -->
<a href="/tai-lieu?trang=3">Trang tiếp theo</a>

<!-- Giữ bộ lọc và từ khóa -->
<a href="/tai-lieu?q=html&amp;chu-de=forms&amp;trang=3">
  Trang tiếp theo
</a>
```

### Lỗi 4: Đánh dấu sai trang hiện tại

```html
<!-- Giả sử đang ở /khoa-hoc/html/forms -->
<nav aria-label="Bài học">
  <a href="/khoa-hoc/html" aria-current="page">Tổng quan</a>
  <a href="/khoa-hoc/html/forms">Biểu mẫu</a>
</nav>
```

Đúng hơn:

```html
<nav aria-label="Bài học">
  <a href="/khoa-hoc/html">Tổng quan</a>
  <a href="/khoa-hoc/html/forms" aria-current="page">Biểu mẫu</a>
</nav>
```

### Lỗi 5: Fragment trỏ đến phần tử không tồn tại

```html
<!-- Không có id tương ứng thì điều hướng đến phần có thể thất bại -->
<a href="#thuc-hanh">Đến bài tập</a>

<!-- Cần phần tử đích thực sự -->
<section id="thuc-hanh">
  <h2>Bài tập</h2>
  <p>Viết một danh sách HTML.</p>
</section>
```

### Lỗi 6: Breadcrumbs bị nhầm với lịch sử nhấp

Người học có thể mở trang chi tiết trực tiếp từ công cụ tìm kiếm; breadcrumbs vẫn nên diễn đạt cấu trúc trang: Trang chủ → Khóa học → HTML → Bài hiện tại. Nó không cần, và thường không thể, mô phỏng những trang mà người dùng đã nhấp trước đó.

### Lỗi 7: Dùng `pushState()` nhưng không xử lý điều hướng thực tế

Đổi URL sang `/bai-viet/khac` trong khi `h1` và nội dung vẫn là bài cũ sẽ khiến người dùng bị lạc và tạo địa chỉ không tương ứng với màn hình. Chỉ sử dụng History API khi phần mềm có cơ chế cập nhật nội dung, tiêu đề, trạng thái điều hướng và Back/Forward tương ứng.

## 17. Bài thực hành: giữ bộ lọc khi xem tài liệu

**Bối cảnh.** Trang danh sách tài liệu có từ khóa `html`, lọc chủ đề `forms` và đang ở trang `2`. Người học cần chuyển qua trang `3`, đọc một bài chi tiết rồi quay lại danh sách đã lọc.

Đoạn HTML sau có một số điểm cần sửa:

```html
<nav>
  <a href="/tai-lieu">Tài liệu</a>
  <a href="/tai-lieu/forms" aria-current="page">Biểu mẫu</a>
</nav>

<main>
  <h1>Kết quả tìm kiếm</h1>

  <a href="/bai-viet/nhan-bieu-mau">Xem thêm</a>

  <p>
    <a href="/tai-lieu?trang=3">Trang tiếp theo</a>
  </p>

  <p>
    <a href="#thuc-hanh">Đi tới bài thực hành</a>
  </p>
</main>
```

**Yêu cầu:**

1. Đặt tên có ý nghĩa cho vùng `nav`.
2. Dùng tên liên kết rõ ràng cho bài chi tiết.
3. Giữ `q=html` và `chu-de=forms` khi tạo liên kết trang 3.
4. Tạo phần tử có `id="thuc-hanh"` để liên kết fragment hoạt động.
5. Đánh giá việc đặt `aria-current="page"` trên liên kết `/tai-lieu/forms` có đúng không, biết URL hiện tại thực tế là `/tai-lieu?q=html&chu-de=forms&trang=2`.
6. Viết một liên kết ở trang chi tiết giúp quay về danh sách trang 2 với đúng bộ lọc.

<details>
<summary>Đáp án gợi ý và cách tự kiểm tra</summary>

**Trang danh sách:**

```html
<nav aria-label="Danh mục tài liệu">
  <a href="/tai-lieu">Tất cả tài liệu</a>
  <a href="/tai-lieu/forms">Chủ đề biểu mẫu</a>
</nav>

<main>
  <h1>Tài liệu về biểu mẫu – trang 2</h1>

  <p>
    <a href="/bai-viet/nhan-bieu-mau">
      Đọc bài: Gắn nhãn cho biểu mẫu HTML
    </a>
  </p>

  <nav aria-label="Các trang kết quả">
    <a href="/tai-lieu?q=html&amp;chu-de=forms&amp;trang=3">
      Trang tiếp theo
    </a>
  </nav>

  <p><a href="#thuc-hanh">Đi tới bài thực hành</a></p>

  <section id="thuc-hanh">
    <h2>Bài thực hành</h2>
    <p>Tự tạo một liên kết đến trang đã lọc.</p>
  </section>
</main>
```

Không để `aria-current="page"` trên liên kết `/tai-lieu/forms` khi nó không phải chính URL hoặc trang được biểu diễn là hiện tại. Nếu muốn đánh dấu bộ lọc hiện tại, cần thiết kế thành phần bộ lọc và trạng thái riêng cho phù hợp, không tùy ý dùng `aria-current="page"`.

**Trên trang bài chi tiết**, nếu ứng dụng biết chắc người dùng đến từ danh sách đã lọc:

```html
<nav aria-label="Quay về danh sách">
  <a href="/tai-lieu?q=html&amp;chu-de=forms&amp;trang=2">
    Trở lại kết quả tìm “html”, chủ đề biểu mẫu – trang 2
  </a>
</nav>
```

Trong một ứng dụng thực, URL quay lại phải được lấy từ ngữ cảnh đã xác thực hoặc dựng từ tham số cho phép. Nếu không biết ngữ cảnh, một liên kết ổn định đến danh mục chung vẫn đúng.

**Kiểm tra:** Mở trực tiếp từng URL, dùng Tab để chọn liên kết, chuyển sang trang 3 và xác nhận từ khóa/bộ lọc còn đó; thử fragment và thử tắt JavaScript. Các URL trong ví dụ là đường dẫn minh họa, cần có tuyến và dữ liệu thật mới hoạt động trong website triển khai.

</details>

## 18. Danh sách kiểm tra trước khi xuất bản

- Các mục chuyển trang được viết bằng `<a href>` có URL thật?
- Link text có nói rõ điểm đến ngay cả khi đọc độc lập?
- Các nhóm liên kết chính dùng `nav`, và nhiều `nav` có tên rõ ràng?
- Breadcrumbs mô tả phân cấp trang, không giả làm lịch sử Back?
- `aria-current="page"` được đặt đúng trang hiện tại trong từng bộ điều hướng?
- Tiêu đề `title` và `h1` đủ rõ để người đọc nhận biết tài liệu mới?
- Từ khóa, bộ lọc, phân trang có được lưu trong URL khi cần chia sẻ và quay lại?
- Fragment có trỏ đến một `id` duy nhất, tồn tại thật?
- Người dùng bàn phím có skip link và dấu nhận biết tiêu điểm?
- Trang còn dùng được khi CSS hoặc JavaScript chưa tải?
- Khi Back/Forward, trang và trạng thái đã lọc có khớp URL không?
- Nếu dùng điều hướng JavaScript, ứng dụng đã cập nhật tiêu đề, tiêu điểm, `aria-current` và xử lý lịch sử chưa?

## 19. Ghi nhớ

- **Liên kết `<a href>`** là thành phần nền tảng cho điều hướng giữa các trang và tới vị trí trong tài liệu.
- **`<nav>`** mô tả nhóm điều hướng quan trọng; breadcrumbs cung cấp đường phân cấp, còn Back thuộc lịch sử người dùng.
- **`aria-current="page"`** giúp đánh dấu trang đang xem; hãy cập nhật nó chính xác.
- **Query string** giúp giữ từ khóa, bộ lọc và trang kết quả nếu ứng dụng đọc và dựng lại trạng thái.
- **Fragment** giúp liên kết đến `id` trong cùng tài liệu hoặc tài liệu khác, đồng thời cho phép chia sẻ vị trí đọc.
- **Biểu mẫu `method="get"`** cung cấp điều hướng tìm kiếm với URL có tham số mà không cần JavaScript.
- Lịch sử trình duyệt và vị trí cuộn có thể được khôi phục, nhưng không đảm bảo mọi trạng thái tạm thời; ứng dụng phải thiết kế việc lưu ngữ cảnh cần thiết.
- Ưu tiên HTML có ngữ nghĩa, URL có thể mở trực tiếp, tiêu đề rõ ràng và thứ tự DOM hợp lý để trang vẫn sử dụng được khi tải chậm hoặc xảy ra lỗi.

**Tài liệu tham khảo:** [HTML Living Standard – Links](https://html.spec.whatwg.org/multipage/links.html), [HTML Living Standard – The nav element](https://html.spec.whatwg.org/multipage/sections.html#the-nav-element), [MDN – The a element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a), [MDN – History API](https://developer.mozilla.org/en-US/docs/Web/API/History_API), [W3C WAI – Breadcrumb Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/breadcrumb/).
