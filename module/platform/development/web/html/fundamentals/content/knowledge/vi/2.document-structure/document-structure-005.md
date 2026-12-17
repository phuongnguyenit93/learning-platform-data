# Tiêu đề tài liệu bằng `<title>` và ý nghĩa khi có nhiều trang

Khi mở một website học lập trình, người dùng có thể đồng thời mở trang chủ, danh sách khóa học và một bài học trong các tab khác nhau. Nếu mọi tab đều có tên “Học Web”, họ khó biết tab nào chứa nội dung cần tìm. Phần tử HTML `<title>` giúp mỗi tài liệu có **một tên rõ ràng, có thể phân biệt được**, ngay cả khi người dùng chưa nhìn thấy nội dung chính.

Trong phạm vi WEB_HTML, việc đặt tiêu đề tài liệu là một phần của cấu trúc HTML đúng ngữ nghĩa. Nó cũng giúp trình duyệt, công nghệ hỗ trợ và các hệ thống xử lý tài liệu xác định trang đang được mở.

## 1. `<title>` là gì và đặt ở đâu?

`<title>` khai báo **tiêu đề của toàn bộ tài liệu HTML**. Nó thuộc phần `<head>`, là nơi chứa thông tin mô tả và cấu hình tài liệu, không phải nội dung hiển thị trong `<body>`.

Một tài liệu HTML thông thường cần có **một phần tử `<title>` chứa văn bản có ý nghĩa**:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tiêu đề tài liệu | HTML cơ bản | Học Web</title>
</head>
<body>
  <header>
    <a href="/">Học Web</a>
  </header>
  <main>
    <h1>Tiêu đề tài liệu trong HTML</h1>
    <p>Tìm hiểu cách đặt tên cho trang bằng phần tử title.</p>
  </main>
</body>
</html>
```

Trong ví dụ này:

- `<title>` đặt tên cho **tài liệu đang mở**. Trình duyệt thường dùng tên đó làm nhãn tab; nó cũng có thể được dùng khi lưu dấu trang hoặc hiển thị lịch sử duyệt web.
- `<h1>` là tiêu đề **hiển thị trong nội dung trang**. Người đọc nhìn thấy nó trong `<main>` và dùng nó để hiểu chủ đề phần nội dung.
- `lang="vi"` xác định ngôn ngữ chính của tài liệu, giúp công nghệ hỗ trợ xử lý tiếng Việt phù hợp hơn. Thuộc tính này có vai trò riêng, không thay thế `<title>`.

Người dùng không thấy chữ trong `<title>` được vẽ trực tiếp thành một dòng trên trang. Nếu cần tiêu đề nằm trong vùng nội dung, hãy viết một heading như `<h1>` thay vì trông chờ `<title>` hiển thị.

## 2. Tiêu đề tài liệu được sử dụng ở đâu?

| Ngữ cảnh | Vì sao tên trang quan trọng? |
| --- | --- |
| Tab và cửa sổ trình duyệt | Cho biết tab hiện tại chứa nội dung nào; phần đầu tiêu đề có thể là phần dễ nhìn thấy nhất khi tab hẹp. |
| Dấu trang và lịch sử | Giúp người dùng nhận ra trang khi quay lại sau một thời gian. Trình duyệt có thể sử dụng tiêu đề làm nhãn mặc định. |
| Công nghệ hỗ trợ | Trình đọc màn hình thường thông báo tiêu đề tài liệu khi tải hoặc chuyển sang trang, giúp người dùng định hướng trước khi duyệt nội dung. |
| Kết quả tìm kiếm | Công cụ tìm kiếm có thể sử dụng `<title>` để tạo đường dẫn tiêu đề hiển thị, nhưng cũng có thể tạo lại tiêu đề từ nguồn khác. |
| Chia sẻ hoặc quản lý nhiều trang | Tên rõ ràng giúp nhận diện nội dung trong danh sách trang, giao diện chuyển cửa sổ hoặc công cụ quản lý phiên làm việc. |

`<title>` là thông tin cấu trúc hữu ích, nhưng **không bảo đảm** công cụ tìm kiếm sẽ dùng nguyên văn hoặc trang sẽ có thứ hạng cao. Chất lượng nội dung, cấu trúc trang và nhiều yếu tố khác cũng ảnh hưởng đến cách trang được tìm thấy.

## 3. Vì sao mỗi trang cần một `<title>` riêng?

Hãy xét một website “Học Web” có ba địa chỉ:

| Địa chỉ | Vai trò của trang | `<title>` đề xuất |
| --- | --- | --- |
| `/` | Trang chủ | `Trang chủ \| Học Web` |
| `/khoa-hoc/html/` | Tổng quan khóa HTML | `HTML cơ bản \| Học Web` |
| `/khoa-hoc/html/tieu-de-tai-lieu/` | Một bài học cụ thể | `Tiêu đề tài liệu \| HTML cơ bản \| Học Web` |

Nếu cả ba trang cùng đặt `<title>Học Web</title>`, trình duyệt có thể hiển thị ba tab giống nhau. Người học phải chuyển qua từng tab để xác định nội dung. Với các tiêu đề riêng ở bảng trên, **đọc tên tab đã cung cấp đủ dấu hiệu nhận diện**.

Một quy tắc thực dụng cho website nhiều trang là:

**Tên nội dung cụ thể → Tên nhóm/chuyên mục (khi cần) → Tên website.**

Ví dụ:

```html
<!-- Tại / -->
<title>Trang chủ | Học Web</title>

<!-- Tại /khoa-hoc/html/ -->
<title>HTML cơ bản | Học Web</title>

<!-- Tại /khoa-hoc/html/tieu-de-tai-lieu/ -->
<title>Tiêu đề tài liệu | HTML cơ bản | Học Web</title>
```

Các đoạn trên minh họa nội dung `<head>` của **ba tài liệu khác nhau**, không phải ba phần tử `<title>` được đặt chung trong một tài liệu.

Đưa thông tin phân biệt lên đầu giúp người dùng nhận ra trang khi phần còn lại bị cắt trong tab hoặc danh sách kết quả. Tên website lặp lại ở cuối giúp giữ ngữ cảnh chung. Đây là mẫu đặt tên tiện dùng, không phải cú pháp bắt buộc của HTML.

Đối với nhiều trang cùng khuôn mẫu, hãy lấy tiêu đề từ dữ liệu **của đúng trang hiện tại**. Chẳng hạn, trang chi tiết bài học lấy tên bài học; trang danh sách khóa học lấy tên khóa học. Không dùng cố định một tiêu đề cho mọi URL.

## 4. Phân biệt `<title>`, `<h1>` và thuộc tính `title`

Ba cách viết này có chữ “title” hoặc cùng mang nghĩa “tiêu đề”, nhưng phục vụ các mục đích khác nhau:

| Thành phần | Vị trí | Mục đích |
| --- | --- | --- |
| `<title>…</title>` | Trong `<head>` | Đặt tên toàn bộ tài liệu HTML. |
| `<h1>…</h1>` | Trong `<body>` | Đặt heading cấp cao nhất cho nội dung chính của trang. |
| `title="…"` | Thuộc tính trên phần tử HTML | Bổ sung thông tin tư vấn cho một phần tử cụ thể; cách trình duyệt và thiết bị hỗ trợ thể hiện có thể khác nhau. |

```html
<head>
  <title>Liên hệ hỗ trợ | Học Web</title>
</head>
<body>
  <main>
    <h1>Liên hệ với nhóm hỗ trợ</h1>
    <a href="/tro-giup/" title="Xem các câu hỏi thường gặp">Trung tâm trợ giúp</a>
  </main>
</body>
```

`<title>` và `<h1>` **có thể khác cách diễn đạt**: tiêu đề tài liệu thường có thêm tên website để phân biệt giữa các tab, còn `<h1>` hướng trực tiếp đến người đang đọc nội dung. Tuy nhiên, chúng phải cùng mô tả đúng trang, tránh mâu thuẫn như tab ghi “Liên hệ” nhưng nội dung lại là “Bảng giá”.

Thuộc tính `title` trên liên kết **không thay thế** văn bản liên kết có ý nghĩa hoặc nhãn mà người dùng cần thấy. Thông tin chỉ xuất hiện khi rê chuột có thể khó tiếp cận trên màn hình cảm ứng hoặc qua bàn phím.

## 5. Viết `<title>` rõ ràng và đúng cú pháp

Một tiêu đề tốt thường đáp ứng các tiêu chí sau:

1. **Cụ thể:** “Biểu mẫu đăng ký | HTML cơ bản | Học Web” cung cấp nhiều ngữ cảnh hơn “Bài viết” hoặc “Trang mới”.
2. **Phân biệt:** hai trang có nội dung khác nhau nên có tên phân biệt được, nhất là các trang chi tiết, trang kết quả hoặc bước trong quy trình.
3. **Phù hợp nội dung:** tiêu đề cho biết trang thật sự làm gì; không dùng từ khóa lặp lại hoặc lời quảng cáo gây hiểu nhầm.
4. **Ngắn gọn vừa đủ:** đặt phần khác biệt sớm, bỏ từ đệm không cần thiết. Không có giới hạn số ký tự cố định do HTML quy định; chỗ hiển thị có thể cắt bớt văn bản.
5. **Không lộ thông tin nhạy cảm:** tên trang có thể xuất hiện trong tab, lịch sử, dấu trang và ảnh chụp màn hình; không đưa mật khẩu, mã truy cập hoặc dữ liệu riêng tư vào đó.

Nội dung `<title>` là **văn bản**, không chèn các thẻ để tạo kiểu trong đó. Khi tiêu đề cần ký tự đặc biệt, dùng tham chiếu ký tự HTML phù hợp:

```html
<title>HTML &amp; CSS cơ bản | Học Web</title>
```

Trình duyệt sẽ diễn giải `&amp;` thành ký tự “&” trong tiêu đề. Không viết:

```html
<!-- Không đúng: title không phải vùng trình bày HTML -->
<title><strong>HTML cơ bản</strong> | Học Web</title>
```

Nếu bỏ `<title>` hoặc để nội dung như “Untitled”, “Loading…” kéo dài, người dùng thiếu dấu hiệu nhận diện. Một số trình duyệt có thể hiển thị URL hoặc nhãn dự phòng, nhưng không nên dựa vào hành vi này thay cho tiêu đề có ý nghĩa.

## 6. Nhiều trang tĩnh và điều hướng bằng JavaScript

### Mỗi URL tải một tài liệu HTML

Trong website nhiều trang thông thường, mỗi tài liệu gửi tới trình duyệt có `<head>` và `<title>` của chính nó. Liên kết HTML cho phép chuyển trang:

```html
<nav aria-label="Điều hướng khóa học">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc/html/">HTML cơ bản</a>
  <a href="/khoa-hoc/html/tieu-de-tai-lieu/">Bài: Tiêu đề tài liệu</a>
</nav>
```

Khi người dùng mở liên kết và trình duyệt tải tài liệu mới, tiêu đề của tài liệu mới sẽ được sử dụng. Các liên kết `href` vẫn có thể hoạt động theo cơ chế điều hướng chuẩn ngay cả khi JavaScript không tải được.

### Ứng dụng đổi nội dung mà không tải lại trang

Ở ứng dụng một trang (SPA), JavaScript có thể thay nội dung trong `<body>` mà không tải tài liệu HTML mới. Khi nội dung đại diện cho một trang hoặc bài học mới, ứng dụng cũng phải cập nhật tiêu đề tài liệu:

```javascript
function setLessonHeadingAndTitle(lessonName) {
  const heading = document.querySelector("main h1");
  if (heading) {
    heading.textContent = lessonName;
  }

  document.title = lessonName + " | HTML cơ bản | Học Web";
}

// Gọi sau khi nội dung của bài học tương ứng đã được chuyển đổi.
setLessonHeadingAndTitle("Tiêu đề tài liệu");
```

Thuộc tính `document.title` cho phép đọc hoặc gán tiêu đề hiện tại qua DOM. Nếu ứng dụng dùng `history.pushState()` để thay đổi URL, thao tác đó **không tự cập nhật `<title>` hoặc nội dung trang**. Ứng dụng cần đồng bộ URL, nội dung và tiêu đề cả khi điều hướng tiến và khi người dùng quay lại bằng nút Back/Forward.

Ngay cả với ứng dụng có JavaScript, nên tạo tiêu đề đúng ngay trong HTML trả về khi có thể, đặc biệt ở các trang được mở trực tiếp. Nếu chỉ hiển thị “Loading…” rồi chờ script để đổi tiêu đề, người dùng có thể gặp một tab không rõ nội dung khi mạng chậm hoặc script lỗi.

## 7. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Tất cả trang đều có `<title>Học Web</title>` | Các tab và dấu trang khó phân biệt. | Thêm tên trang hoặc tên bài học ở đầu tiêu đề. |
| Chỉ thêm `<h1>` mà quên `<title>` | Nội dung có heading, nhưng tên tài liệu không đầy đủ. | Khai báo `<title>` trong `<head>` của từng tài liệu. |
| Đặt `<title>` trong `<body>` | Sai vị trí trong cấu trúc HTML thông thường. | Chuyển phần tử vào `<head>`. |
| Chép nhiều thẻ `<title>` vào cùng một tài liệu | Tài liệu có cấu trúc không hợp lệ và tên trang không rõ ràng. | Mỗi tài liệu dùng một `<title>` mô tả đúng trang đó. |
| Đổi nội dung bằng JavaScript nhưng giữ tiêu đề cũ | Tab thể hiện tên của trang trước khi điều hướng. | Cập nhật `document.title` cùng lúc chuyển nội dung. |
| Dùng tiêu đề quá chung như “Chi tiết” | Người dùng không biết đó là chi tiết của mục nào. | Viết “Chi tiết khóa HTML | Học Web”, hoặc tên đối tượng cụ thể. |

## 8. Tự thực hành: đặt tên cho một website nhiều trang

Giả sử bạn xây dựng website học HTML có bốn trang:

1. Trang chủ tại `/`.
2. Danh sách các bài HTML tại `/html/`.
3. Bài “Liên kết trong HTML” tại `/html/lien-ket/`.
4. Bài “Biểu mẫu trong HTML” tại `/html/bieu-mau/`.

**Yêu cầu:** Viết `<title>` cho từng trang sao cho dễ phân biệt khi mở đồng thời bốn tab. Giải thích vì sao không dùng một tiêu đề chung. Sau đó viết `<h1>` phù hợp cho trang bài “Biểu mẫu trong HTML”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

```html
<!-- / -->
<title>Trang chủ | Học HTML</title>

<!-- /html/ -->
<title>Danh sách bài HTML | Học HTML</title>

<!-- /html/lien-ket/ -->
<title>Liên kết trong HTML | Học HTML</title>

<!-- /html/bieu-mau/ -->
<title>Biểu mẫu trong HTML | Học HTML</title>
```

Trong phần nội dung của trang `/html/bieu-mau/`:

```html
<main>
  <h1>Biểu mẫu trong HTML</h1>
</main>
```

Nhờ phần đầu mỗi `<title>` khác nhau, người dùng xác định được từng tab. `<h1>` giúp người đọc biết chủ đề bài hiện tại ngay trong trang.

</details>

## 9. Kiểm tra nhanh trong trình duyệt

Sau khi tạo các trang, hãy mở chúng thành nhiều tab và kiểm tra:

- Nhãn tab có mô tả đúng từng trang và có phân biệt được ngay khi tab bị thu hẹp không?
- Mã nguồn của **mỗi tài liệu** có một `<title>` nằm trong `<head>` không?
- `<h1>` có mô tả phần nội dung chính và nhất quán với `<title>` không?
- Khi lưu dấu trang hoặc quay lại một trang, tên hiển thị có đủ nghĩa không?
- Nếu trang đổi nội dung bằng JavaScript, `document.title` có đổi theo không?
- Nếu mạng chậm hoặc JavaScript lỗi, tài liệu được tải trực tiếp có tiêu đề ban đầu hữu ích không?

Có thể mở Developer Tools và chạy `document.title` trong Console để xem tiêu đề hiện tại. Bạn cũng có thể xem `<head>` trong tab Elements hoặc xem HTML nguồn để xác nhận tiêu đề có được gửi ngay từ đầu. Hai cách quan sát này hữu ích khi cần phân biệt tiêu đề được khai báo trong HTML ban đầu và tiêu đề được JavaScript thay đổi sau đó.

**Ghi nhớ:** `<title>` là tên của tài liệu HTML; `<h1>` là heading của nội dung. Với website nhiều trang, mỗi trang cần tiêu đề đủ riêng biệt, phù hợp nội dung và có ích ngay khi người dùng chỉ nhìn thấy một nhãn tab.
