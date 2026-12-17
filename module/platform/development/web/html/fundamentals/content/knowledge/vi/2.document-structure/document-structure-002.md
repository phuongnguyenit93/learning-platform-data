# Phần tử `html`, `head`, `body` và trách nhiệm từng phần

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện ba phần tử nền tảng `html`, `head`, `body` trong cấu trúc một tài liệu HTML và giải thích trách nhiệm của từng phần.
- Phân biệt thông tin dành cho trình duyệt, công cụ tìm kiếm và các hệ thống khác trong `head` với nội dung trang trong `body`.
- Viết tài liệu HTML có ngôn ngữ, bộ mã ký tự, tiêu đề, cấu hình hiển thị trên thiết bị di động và cấu trúc nội dung hợp lý.
- Dự đoán những điều cơ bản về cách trình duyệt phân tích HTML, tạo DOM, xử lý cấu trúc thiếu hoặc sai vị trí và tải tài nguyên.
- Kiểm tra cấu trúc bằng DevTools, đồng thời thiết kế nội dung vẫn có ích khi CSS, JavaScript hoặc tài nguyên mạng chưa tải được.

## 1. Khung tài liệu HTML

HTML (*HyperText Markup Language*) mô tả cấu trúc và ý nghĩa của nội dung web. Một tài liệu HTML thường bắt đầu bằng khai báo loại tài liệu rồi đến phần tử gốc `html`, bên trong chứa `head` và `body`.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Danh sách phòng cho thuê | Ví dụ</title>
    <meta name="description" content="Khám phá các phòng cho thuê và thông tin liên hệ.">
    <link rel="stylesheet" href="/styles.css">
    <script src="/main.js" defer></script>
  </head>
  <body>
    <header>
      <h1>Phòng cho thuê</h1>
    </header>
    <main>
      <p>Xem thông tin phòng, mức giá và cách liên hệ.</p>
      <a href="/phong/101">Xem phòng 101</a>
    </main>
  </body>
</html>
```

`<!doctype html>` là **khai báo doctype**, không phải một phần tử HTML. Với tài liệu HTML hiện đại, khai báo này giúp trình duyệt dùng *standards mode*, tránh nhiều quy tắc bố cục tương thích ngược của *quirks mode*. Phần tử `html` là phần tử gốc của cây phần tử tài liệu; `head` và `body` là hai phần tử con chính của nó.

| Thành phần | Vai trò | Ví dụ thường gặp |
| --- | --- | --- |
| `<!doctype html>` | Chọn chế độ phân tích/hiển thị chuẩn của HTML hiện đại. | Dòng đầu tài liệu. |
| `<html>` | Bao bọc tài liệu; khai báo ngôn ngữ chính qua `lang`. | `<html lang="vi">` |
| `<head>` | Chứa siêu dữ liệu và khai báo tài nguyên liên quan đến tài liệu. | `meta`, `title`, `link`, `style`, `script`. |
| `<body>` | Chứa nội dung và giao diện của trang. | Tiêu đề, đoạn văn, liên kết, bảng, biểu mẫu, ảnh, video. |

Mô hình khái quát:

```text
Document
├── doctype: html
└── html [lang="vi"]
    ├── head
    │   ├── meta [charset="utf-8"]
    │   ├── title
    │   └── link [rel="stylesheet"]
    └── body
        ├── header
        └── main
            ├── p
            └── a
```

Sơ đồ trên minh họa **DOM sau khi phân tích**, không phải bản sao từng ký tự của mã nguồn. DOM (*Document Object Model*) là cấu trúc nút để trình duyệt và JavaScript truy cập, thay đổi tài liệu.

## 2. `html`: phần tử gốc và ngôn ngữ tài liệu

`html` chứa `head` và `body`, thường chỉ có một phần tử `html` trong một tài liệu HTML hoàn chỉnh. Thuộc tính `lang` mô tả ngôn ngữ chính của nội dung, hỗ trợ trình đọc màn hình phát âm phù hợp, công cụ dịch và một số cơ chế xử lý ngôn ngữ khác.

```html
<html lang="vi">
  <!-- head và body -->
</html>
```

`lang="vi"` là mã ngôn ngữ tiếng Việt; `lang="en"` là tiếng Anh. Nếu một đoạn dùng ngôn ngữ khác với phần lớn trang, khai báo ngay tại đoạn đó:

```html
<p>Thuật ngữ <span lang="en">Document Object Model</span> thường viết tắt là DOM.</p>
```

`lang` **không** làm thay đổi bộ mã ký tự. Bộ mã ký tự thường được khai báo riêng bằng `<meta charset="utf-8">` trong `head`. Cũng không nên dùng `lang` như công cụ dịch nội dung; nó chỉ mô tả ngôn ngữ.

Ngoài `lang`, một số tài liệu có thể dùng `dir="rtl"` nếu hướng đọc chủ đạo từ phải sang trái, hoặc khai báo `dir` cục bộ cho đoạn cần thiết. Đối với nội dung tiếng Việt thông thường, không cần thêm `dir`.

## 3. `head`: mô tả tài liệu và khai báo tài nguyên

`head` chứa **metadata content**: thông tin giúp trình duyệt và các hệ thống khác hiểu, xử lý hoặc liên kết tài liệu với tài nguyên. Hầu hết nội dung trong `head` không xuất hiện như nội dung đọc trực tiếp trên trang, nhưng ảnh hưởng đáng kể đến trải nghiệm người dùng.

### 3.1. Bộ mã ký tự

```html
<meta charset="utf-8">
```

UTF-8 biểu diễn tiếng Việt và nhiều hệ chữ viết khác. Đặt khai báo bộ mã ký tự sớm trong `head` (thực tế nên nằm trong 1024 byte đầu của tài liệu) để trình duyệt nhận diện mã hóa kịp thời. Máy chủ cũng có thể gửi charset trong HTTP `Content-Type`; nếu thông tin mã hóa mâu thuẫn, việc hiển thị ký tự có thể sai. Lưu tệp thực tế bằng UTF-8 tương ứng với khai báo.

### 3.2. Tiêu đề tài liệu

```html
<title>Chi tiết phòng 101 | Ví dụ cho thuê</title>
```

`title` đặt tên cho **tài liệu**, thường được dùng trong tab trình duyệt, lịch sử, dấu trang và có thể được công cụ tìm kiếm tham khảo. Đây không phải tiêu đề hiển thị trong thân trang. Dùng `h1` trong `body` cho tiêu đề nội dung:

```html
<h1>Phòng 101 – Căn hộ một phòng ngủ</h1>
```

Mỗi trang nên có `title` ngắn, phân biệt được với những trang khác và phản ánh đúng nội dung.

### 3.3. Thiết lập viewport

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

Khai báo này giúp nhiều trình duyệt di động dùng chiều rộng thiết bị làm viewport bố cục và mức thu phóng ban đầu hợp lý. Nó **không tự tạo giao diện responsive**: bố cục vẫn cần CSS phù hợp. Tránh tự ý chặn người dùng phóng to bằng `user-scalable=no` hoặc đặt `maximum-scale=1`, vì có thể gây trở ngại về khả năng tiếp cận.

### 3.4. Mô tả và đường dẫn tài nguyên

```html
<meta name="description" content="Thông tin diện tích, giá thuê và tiện ích của phòng 101.">
<link rel="stylesheet" href="/assets/site.css">
<link rel="icon" href="/favicon.ico">
<script src="/assets/site.js" defer></script>
```

- `meta name="description"` mô tả ngắn nội dung trang; công cụ tìm kiếm có thể sử dụng, nhưng không được bảo đảm sẽ hiển thị nguyên văn.
- `link rel="stylesheet"` liên kết CSS. CSS có thể ảnh hưởng thời điểm trình duyệt vẽ trang; nếu tải thất bại, HTML có cấu trúc tốt vẫn đọc và tương tác cơ bản được.
- `link rel="icon"` khai báo biểu tượng trang.
- `script src` tải JavaScript từ tệp ngoài. Với script cổ điển, `defer` giúp tải không chặn quá trình phân tích HTML và chạy sau khi tài liệu được phân tích, trước sự kiện `DOMContentLoaded`. Script `type="module"` mặc định có hành vi trì hoãn thực thi tương tự, với chi tiết về dependency và thứ tự riêng.

Không đặt văn bản hiển thị như `<h1>`, `<p>`, biểu mẫu hay nội dung bài viết vào `head`. Trình phân tích HTML có cơ chế tự sửa lỗi; một phần tử nội dung đặt sai trong `head` có thể khiến trình duyệt kết thúc `head` sớm và chuyển các nút sau sang `body`, tạo DOM khác ý định.

## 4. `body`: nội dung mà người dùng sử dụng

`body` chứa nội dung trang: văn bản, liên kết, hình ảnh, danh sách, bảng dữ liệu, biểu mẫu, âm thanh, video và các thành phần giao diện. Một trang có cấu trúc dễ hiểu nên dùng các phần tử HTML theo **ý nghĩa**, thay vì chỉ dựa vào CSS để tạo hình thức.

```html
<body>
  <header>
    <a href="/">Trang chủ</a>
    <nav aria-label="Điều hướng chính">
      <a href="/phong">Danh sách phòng</a>
      <a href="/lien-he">Liên hệ</a>
    </nav>
  </header>

  <main>
    <article>
      <h1>Phòng 101</h1>
      <p>Diện tích: 28 m². Giá thuê: 5.000.000 đồng/tháng.</p>
      <img src="/images/phong-101.jpg"
           alt="Góc phòng 101 có cửa sổ và bàn làm việc"
           width="640" height="420">
      <h2>Tiện ích</h2>
      <ul>
        <li>Wi-Fi</li>
        <li>Chỗ để xe</li>
      </ul>
      <a href="/lien-he?phong=101">Liên hệ về phòng 101</a>
    </article>
  </main>

  <footer>
    <p>Thông tin phòng có thể thay đổi; vui lòng xác nhận trước khi đặt.</p>
  </footer>
</body>
```

Ở ví dụ này, `header` nhóm phần đầu trang; `nav` chỉ khu vực điều hướng; `main` xác định nội dung chính; `article` mô tả một nội dung có thể hiểu tương đối độc lập; `footer` chứa thông tin cuối trang. `h1`, `h2` hình thành cấp bậc tiêu đề. `ul`/`li` thể hiện danh sách thật và `a href` tạo liên kết hoạt động ngay cả khi JavaScript chưa chạy.

Một số điểm cần nhớ khi tổ chức thân trang:

- **Tiêu đề**: `h1`–`h6` thể hiện cấp độ phần nội dung; chọn cấp theo cấu trúc, không theo kích cỡ chữ mong muốn.
- **Liên kết**: dùng `<a href="...">` cho điều hướng; dùng `<button>` cho hành động tại chỗ như mở hộp thoại hoặc gửi tác vụ.
- **Bảng**: dùng `<table>` cho dữ liệu có quan hệ hàng/cột, với `caption`, `th` và phạm vi tiêu đề phù hợp; không dùng bảng chỉ để dàn trang.
- **Biểu mẫu**: kết hợp `form`, `label`, `input`, `button`; gắn `label` với ô nhập để người dùng và công nghệ hỗ trợ hiểu mục đích trường.
- **Đa phương tiện**: cung cấp văn bản thay thế có ích cho ảnh mang thông tin, phụ đề cho video khi cần; cân nhắc nội dung dự phòng và tài nguyên tải chậm.

Ví dụ biểu mẫu cơ bản vẫn có thể gửi dữ liệu bằng cơ chế trình duyệt, nếu máy chủ hỗ trợ endpoint tương ứng:

```html
<form action="/tim-kiem" method="get">
  <label for="khu-vuc">Khu vực muốn thuê</label>
  <input id="khu-vuc" name="khu-vuc" type="search" required>
  <button type="submit">Tìm phòng</button>
</form>
```

## 5. Từ mã HTML đến DOM

Trình duyệt không chỉ lấy văn bản HTML rồi vẽ nguyên xi lên màn hình. Nó nhận các byte từ mạng hoặc tệp, xác định mã hóa, phân tích các token HTML và xây dựng cây DOM; đồng thời phát hiện tài nguyên cần tải như CSS, ảnh và script. CSS được phân tích để phục vụ tạo kiểu; trình duyệt kết hợp thông tin thích hợp cho bố cục và hiển thị.

Quá trình này có những điểm quan trọng:

1. **Thẻ có thể được suy ra**: HTML cho phép bỏ một số thẻ mở hoặc đóng trong các điều kiện xác định. Trình duyệt vẫn có thể tạo phần tử `html`, `head`, `body` trong DOM dù mã nguồn không viết đầy đủ. Tuy nhiên, khi học và bảo trì nên viết tường minh để dễ đọc.
2. **Parser sửa một số lỗi cấu trúc**: Ví dụ lồng `<p>` sai hoặc đặt nội dung vào `head` có thể cho DOM khác với mã nguồn. Không nên dựa vào cơ chế sửa lỗi để thiết kế trang.
3. **Tài nguyên tải ở nhiều thời điểm**: stylesheet thường ảnh hưởng khả năng hiển thị; script đồng bộ truyền thống trong lúc phân tích có thể chặn parser. `defer` và `async` thay đổi lịch tải/chạy script, nhưng không có nghĩa mọi tài nguyên đều chạy theo thứ tự xuất hiện.
4. **DOM có thể thay đổi sau tải**: JavaScript có thể thêm/xóa phần tử; do đó tab *Elements* trong DevTools có thể khác *View Page Source*. *Elements* biểu diễn DOM hiện tại, còn *View Source* thể hiện HTML nguồn nhận được.

Ví dụ mã nguồn thiếu `head`/`body`:

```html
<!doctype html>
<html lang="vi">
  <title>Ví dụ thiếu thẻ</title>
  <h1>Xin chào</h1>
</html>
```

Trình duyệt HTML thường suy ra `head` quanh `title`, rồi tạo `body` chứa `h1`. Việc trình duyệt khôi phục được không có nghĩa mã nguồn này là mẫu nên sao chép. Viết rõ `head` và `body` giúp giảm hiểu lầm, nhất là khi có tài nguyên hoặc script.

### Khi mạng chậm hoặc có lỗi

Trang vẫn nên truyền đạt được nội dung cốt lõi trong HTML đầu tiên. Một số cách thực tế:

- Đưa tiêu đề, mô tả, liên kết chính và biểu mẫu quan trọng vào `body` dưới dạng HTML có nghĩa; tránh chỉ tạo mọi nội dung bằng JavaScript sau tải.
- Dùng liên kết thật với `href` và biểu mẫu có `action` phù hợp khi kiến trúc máy chủ cho phép; JavaScript có thể bổ sung trải nghiệm thay vì là điều kiện duy nhất để truy cập nội dung.
- Viết thuộc tính `alt` mô tả ảnh có thông tin. Khai báo `width`/`height` phù hợp để giảm thay đổi bố cục trong quá trình tải ảnh.
- Với video, có thể cung cấp phụ đề bằng `track` và đường dẫn tải hoặc bản tóm tắt văn bản cho nội dung cần thiết; kiểm tra khả năng dùng khi video không phát.
- Kiểm tra trang bằng cách tắt JavaScript hoặc chặn CSS/ảnh trong DevTools. Một số trải nghiệm động có thể giảm chức năng, nhưng nội dung và hướng dẫn thiết yếu vẫn nên dễ hiểu.

## 6. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| `<title>` là tiêu đề lớn hiển thị trong trang. | `title` ở `head` đặt tên tài liệu; tiêu đề nội dung là `h1`–`h6` ở `body`. |
| Có `meta viewport` thì trang tự responsive. | Cần thêm CSS và bố cục thích ứng. |
| `head` là phần đầu trang nhìn thấy. | `head` chứa metadata; `header` trong `body` thường là phần đầu nội dung nhìn thấy. |
| `html lang="vi"` bảo đảm tiếng Việt không lỗi font/mã hóa. | `lang` khai báo ngôn ngữ; dữ liệu và charset phải khớp, thường là UTF-8. |
| HTML viết sai vẫn trông đúng nên không cần sửa. | Parser có thể tự sửa, nhưng DOM, script và khả năng tiếp cận có thể khác mong đợi. |
| Nội dung chỉ cần xuất hiện sau khi script tải xong. | Nội dung cốt lõi nên có cấu trúc HTML hữu ích để chống chịu khi mạng hoặc script gặp lỗi. |

## 7. Thực hành: hoàn thiện cấu trúc tài liệu

Một trang giới thiệu phòng có mã sau:

```html
<html>
  <head>
    <h1>Phòng 101</h1>
    <title>Phòng 101</title>
  </head>
  <p>Giá thuê: 5.000.000 đồng/tháng</p>
</html>
```

**Yêu cầu:** Chỉnh mã để (1) sử dụng doctype hiện đại; (2) khai báo tiếng Việt và UTF-8; (3) khai báo viewport; (4) phân biệt tiêu đề tài liệu với tiêu đề nội dung; (5) đặt nội dung đọc được trong `body`; (6) thêm liên kết liên hệ có thể dùng khi JavaScript chưa tải.

<details>
<summary>Gợi ý lời giải để tự đối chiếu</summary>

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng 101 | Ví dụ cho thuê</title>
  </head>
  <body>
    <main>
      <h1>Phòng 101</h1>
      <p>Giá thuê: 5.000.000 đồng/tháng.</p>
      <a href="/lien-he?phong=101">Liên hệ về phòng này</a>
    </main>
  </body>
</html>
```

`h1` được chuyển khỏi `head` sang `body`; đoạn văn nay nằm trong `main`. Liên kết thật có `href` sẽ hoạt động theo cơ chế điều hướng thông thường nếu đích `/lien-he` tồn tại.

</details>

### Tự kiểm tra trong trình duyệt

1. Lưu ví dụ thành tệp `.html` theo mã hóa UTF-8 rồi mở trong trình duyệt.
2. Mở DevTools → *Elements* và xác nhận cây `html > head` và `html > body`; quan sát `title` nằm trong `head`, `h1` nằm trong `body`.
3. Quan sát tên tab để thấy hiệu lực của `title`. Thay đổi `title` rồi tải lại trang.
4. Tắt JavaScript trong DevTools và tải lại; kiểm tra tiêu đề, giá và liên kết vẫn có thể đọc hoặc nhấp.
5. Thử cố tình chuyển `h1` vào `head`, sau đó so sánh *View Page Source* và cây *Elements* để thấy trình duyệt xử lý HTML sai cấu trúc.

## Ghi nhớ

Một tài liệu HTML dễ hiểu và dễ tiếp cận bắt đầu từ việc phân đúng vai trò: `html` làm phần tử gốc và khai báo ngôn ngữ; `head` mô tả tài liệu và tài nguyên; `body` chứa nội dung có ý nghĩa đối với người dùng. Trình duyệt có thể sửa lỗi và tải tài nguyên không đồng thời, vì vậy hãy viết cấu trúc rõ ràng và giữ nội dung quan trọng hữu ích ngay cả trước khi CSS hoặc JavaScript hoàn tất.
