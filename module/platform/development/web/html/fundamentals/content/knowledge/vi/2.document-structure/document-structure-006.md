# Metadata viewport và nền tảng hiển thị trên thiết bị di động

Trong chương **Cấu trúc tài liệu** của học phần **WEB_HTML**, bên cạnh `<!doctype html>`, `<html>`, `<head>` và `<body>`, một thông tin nhỏ trong phần `<head>` có ảnh hưởng lớn đến cách trang được hiển thị trên điện thoại: **metadata viewport**. Thiết lập đúng viewport giúp trình duyệt bố trí trang theo bề rộng thiết bị, tạo nền tảng để CSS thích ứng với màn hình nhỏ. Tuy vậy, bản thân thẻ này không tự biến một giao diện có chiều rộng cố định thành giao diện responsive.

Sau bài này, bạn có thể giải thích sự khác nhau giữa màn hình vật lý và viewport, viết thẻ viewport thông dụng, kết hợp nó với bố cục responsive, nhận diện các cấu hình gây khó khăn khi phóng to, và kiểm thử trang trên thiết bị di động.

## 1. Viewport là gì?

**Viewport** là vùng nhìn mà trình duyệt dùng để hiển thị nội dung web. Khi xây dựng giao diện di động, cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Ảnh hưởng đến trang |
| --- | --- | --- |
| Pixel vật lý | Các điểm ảnh thực của màn hình thiết bị. | Quyết định mật độ và độ sắc nét hiển thị, không đồng nghĩa trực tiếp với số pixel trong CSS. |
| **Layout viewport** | Vùng tọa độ để trình duyệt tính toán bố cục CSS. | Chi phối chiều rộng phần tử, ngắt dòng và các media query dựa trên bề rộng viewport. |
| **Visual viewport** | Phần nội dung mà người dùng đang thực sự nhìn thấy. | Có thể thu hẹp khi người dùng phóng to bằng cử chỉ chụm/mở ngón tay hoặc khi bàn phím ảo xuất hiện, tùy trình duyệt. |

CSS thường đo chiều rộng bằng **CSS pixel** (`px`), không phải pixel vật lý. Chẳng hạn, một điện thoại có layout viewport rộng **390 CSS px** vẫn có thể sở hữu màn hình với số pixel vật lý lớn hơn nhiều. Tỷ lệ giữa hai hệ đo chịu ảnh hưởng của mật độ điểm ảnh (`devicePixelRatio`) và cơ chế hiển thị; không nên lấy độ phân giải vật lý làm chiều rộng cho CSS.

Khi người dùng phóng to bằng cử chỉ, phần nhìn thấy có thể hẹp đi trong khi layout viewport chưa đổi. Vì vậy, “kích thước màn hình”, “kích thước viewport” và “vùng đang nhìn thấy” không phải lúc nào cũng là một.

## 2. Khai báo metadata viewport trong HTML

Đặt thẻ sau trong phần `<head>` của mỗi tài liệu HTML cần hiển thị trên thiết bị di động:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trang web phù hợp với thiết bị di động</title>
</head>
<body>
  <h1>Xin chào!</h1>
  <p>Nội dung có thể đọc trên nhiều kích thước màn hình.</p>
</body>
</html>
```

Đây là một phần của **metadata tài liệu**: thẻ `<meta>` cung cấp chỉ dẫn cho trình duyệt, không tạo nội dung hiển thị trong `<body>`. Hai giá trị thường dùng là:

| Thành phần | Chức năng |
| --- | --- |
| `name="viewport"` | Cho trình duyệt biết `content` đang chứa cấu hình viewport. |
| `width=device-width` | Yêu cầu layout viewport lấy bề rộng phù hợp với thiết bị, tính bằng CSS pixel. |
| `initial-scale=1` | Đặt mức phóng ban đầu theo tỷ lệ 1, tránh khởi tạo trang ở tỷ lệ thu nhỏ/phóng lớn bất thường. |

Các cặp giá trị trong `content` được phân cách bằng dấu phẩy. Thẻ `<meta>` là phần tử rỗng trong HTML, không có thẻ đóng. Chỉ nên có **một khai báo viewport rõ ràng**, tránh nhiều khai báo xung đột khiến hành vi phụ thuộc vào trình duyệt.

### Điều gì xảy ra nếu thiếu viewport?

Một số trình duyệt di động, nhằm tương thích với trang web cũ thiết kế cho máy tính, có thể giả lập layout viewport rộng khoảng **980 CSS px** rồi thu nhỏ toàn bộ trang để vừa màn hình. Con số và cách xử lý cụ thể phụ thuộc trình duyệt; đây không phải chiều rộng cố định áp dụng cho mọi điện thoại.

Ví dụ, người dùng mở trang trên thiết bị có bề rộng thích hợp khoảng 390 CSS px:

| Trường hợp | Kết quả điển hình |
| --- | --- |
| Thiếu thẻ viewport | Trình duyệt có thể bố trí trang như màn hình desktop rộng, sau đó thu nhỏ; chữ và nút bấm trông rất nhỏ. |
| Có `width=device-width, initial-scale=1` | Trình duyệt bố trí theo chiều rộng thiết bị; nội dung và media query có cơ sở đúng để thích ứng. |
| Có viewport nhưng phần tử đặt `width: 600px` | Phần tử vẫn có thể tràn ngang trên màn hình 390 CSS px; cần sửa CSS, không thể trông chờ thẻ viewport tự co phần tử. |

Trình duyệt đọc metadata trong quá trình phân tích HTML, xây dựng DOM và kết hợp CSS để tính toán bố cục, sau đó vẽ nội dung lên màn hình. Viewport tác động tới **hệ tọa độ bố cục** trong quá trình đó. Dù CSS, ảnh hoặc JavaScript tải chậm, tài liệu vẫn nên có cấu trúc HTML có nghĩa và thứ tự đọc hợp lý để phần nội dung đã tải sử dụng được.

## 3. Kết hợp viewport với bố cục responsive

Cách tiếp cận **mobile-first** bắt đầu bằng bố cục dễ đọc ở màn hình hẹp, rồi mở rộng khi có thêm không gian. Ví dụ dưới đây là một trang HTML hoàn chỉnh; hãy lưu thành `index.html` và mở bằng trình duyệt:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thư viện kiến thức HTML</title>
  <style>
    * { box-sizing: border-box; }

    body {
      margin: 0;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #202124;
      background: #fff;
    }

    .container {
      max-width: 72rem;
      margin-inline: auto;
      padding: 1rem;
    }

    .cards {
      display: grid;
      grid-template-columns: 1fr;
      gap: 1rem;
    }

    .card {
      min-width: 0;
      padding: 1rem;
      border: 1px solid #b8b8b8;
      border-radius: 0.5rem;
    }

    @media (min-width: 48rem) {
      .cards {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
    }
  </style>
</head>
<body>
  <header class="container">
    <h1>Học HTML</h1>
    <nav aria-label="Điều hướng chính">
      <a href="#noi-dung">Xem nội dung học</a>
    </nav>
  </header>

  <main id="noi-dung" class="container">
    <h2>Các chủ đề</h2>
    <section class="cards" aria-label="Danh sách chủ đề">
      <article class="card">
        <h3>Cấu trúc tài liệu</h3>
        <p>Viết HTML có ngữ nghĩa và metadata phù hợp.</p>
      </article>
      <article class="card">
        <h3>Biểu mẫu</h3>
        <p>Tạo nhãn và điều khiển dễ sử dụng.</p>
      </article>
    </section>
  </main>
</body>
</html>
```

Ở màn hình nhỏ, `.cards` chỉ có **một cột**. Khi layout viewport đủ rộng theo media query `min-width: 48rem`, trang dùng **hai cột**. `max-width` ngăn dòng nội dung kéo dài quá mức trên màn hình lớn; `padding` chừa khoảng trống ở cạnh màn hình nhỏ. `box-sizing: border-box` giúp chiều rộng phần tử tính cả padding và border.

Các thẻ `<header>`, `<nav>`, `<main>`, `<section>` và `<article>` thể hiện vai trò nội dung. Chúng vẫn có ích cho người đọc và công nghệ hỗ trợ khi giao diện chưa tải CSS hoặc phải hiển thị tuyến tính. Breakpoint chỉ thay đổi cách **trình bày**, không làm mất nội dung hay đảo thứ tự đọc trong DOM.

### Hình ảnh và nội dung có bề rộng linh hoạt

Một ảnh có kích thước gốc lớn không nên buộc điện thoại phải cuộn ngang:

```html
<img
  src="minh-hoa.webp"
  alt="Sơ đồ cấu trúc phần head và body của tài liệu HTML"
  width="960"
  height="540"
>
```

```css
img {
  display: block;
  max-width: 100%;
  height: auto;
}
```

Thay `minh-hoa.webp` bằng đường dẫn ảnh thực trong dự án. `width` và `height` trong HTML cho trình duyệt biết tỷ lệ khung hình để dành chỗ khi ảnh chưa tải; CSS giữ ảnh không vượt quá vùng chứa và bảo toàn tỷ lệ. Nội dung `alt` mô tả ý nghĩa ảnh để hỗ trợ người không nhìn thấy ảnh hoặc khi tài nguyên tải lỗi. Với hình ảnh lớn, có thể dùng thêm `srcset` và `sizes` để trình duyệt chọn tệp phù hợp, giảm dữ liệu tải trên thiết bị di động.

Không chỉ ảnh, các bảng dữ liệu lớn, chuỗi URL dài và đoạn mã dài cũng có thể gây tràn. Với bảng nhiều cột, có thể cho **vùng chứa bảng** cuộn ngang và đặt nhãn bảng rõ ràng; đừng thu nhỏ toàn bộ trang hoặc cắt mất dữ liệu:

```html
<div class="table-scroll" role="region"
     aria-label="Bảng thông số thiết bị" tabindex="0">
  <table>
    <caption>Thông số tham khảo</caption>
    <thead>
      <tr><th scope="col">Thiết bị</th><th scope="col">Viewport</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">Ví dụ A</th><td>390 CSS px</td></tr>
    </tbody>
  </table>
</div>
```

```css
.table-scroll { max-width: 100%; overflow-x: auto; }
```

Các con số trong bảng chỉ là ví dụ minh họa, không phải cấu hình bắt buộc của một mẫu điện thoại.

## 4. Vùng an toàn và đơn vị chiều cao viewport

Trên thiết bị có phần khuyết màn hình, góc bo hoặc thanh chỉ báo thao tác, cần cân nhắc **safe area** khi nội dung được phép trải sát các cạnh. Trường hợp đặc biệt muốn sử dụng toàn bộ vùng hiển thị, có thể khai báo:

```html
<meta name="viewport"
      content="width=device-width, initial-scale=1, viewport-fit=cover">
```

Khi dùng `viewport-fit=cover`, cần tự chừa khoảng an toàn cho nội dung quan trọng, chẳng hạn thanh điều hướng cố định:

```css
.bottom-nav {
  padding: 1rem;
  padding-bottom: max(1rem, env(safe-area-inset-bottom, 0px));
  padding-left: max(1rem, env(safe-area-inset-left, 0px));
  padding-right: max(1rem, env(safe-area-inset-right, 0px));
}
```

`viewport-fit=cover` là tùy chọn cho bố cục cần phủ sát mép, không phải yêu cầu của mọi trang. Hỗ trợ và giá trị safe area tùy thiết bị, trình duyệt và chế độ hiển thị; phải kiểm tra trên thiết bị mục tiêu.

Chiều cao viewport cũng cần được hiểu đúng vì thanh địa chỉ của trình duyệt di động có thể ẩn/hiện:

| Đơn vị CSS | Cách dùng thường gặp |
| --- | --- |
| `vh` | Đơn vị viewport truyền thống; trên di động, quan hệ của nó với thanh trình duyệt có thể khiến nội dung bị che hoặc không vừa như dự kiến. |
| `svh` | Chiều cao viewport **nhỏ** (khi giao diện trình duyệt chiếm nhiều diện tích); hữu ích khi cần một khu vực ổn định, không bị che bởi thanh công cụ. |
| `lvh` | Chiều cao viewport **lớn** (khi giao diện trình duyệt chiếm ít diện tích). |
| `dvh` | Chiều cao viewport **động**, thay đổi khi vùng hiển thị do giao diện trình duyệt biến đổi; có thể gây tái bố cục khi thanh công cụ ẩn/hiện. |

Ví dụ một vùng giới thiệu cần ít nhất bằng chiều cao phần nhìn nhỏ:

```css
.hero {
  min-height: 100vh;  /* Dự phòng cho trình duyệt cũ */
  min-height: 100svh;
}
```

Không nên dựa hoàn toàn vào `100vh` để định vị nút quan trọng ở sát đáy điện thoại. Bàn phím ảo và hành vi của visual viewport còn khác nhau giữa các trình duyệt; cần kiểm tra khi người dùng tập trung vào trường nhập liệu.

## 5. Giữ khả năng truy cập và tránh cấu hình gây lỗi

Một thiết lập phổ biến nhưng cần **tránh** là:

```html
<!-- Không khuyến nghị -->
<meta name="viewport"
      content="width=device-width, initial-scale=1, user-scalable=no, maximum-scale=1">
```

`user-scalable=no` và giới hạn `maximum-scale=1` có thể cản trở người dùng phóng to để đọc chữ nhỏ hoặc xem chi tiết. Một số trình duyệt có thể bỏ qua các hạn chế này, nhưng tác giả trang vẫn không nên áp đặt chúng. Hãy cho phép người dùng zoom và thiết kế bố cục chịu được phóng to, tăng kích thước chữ và thu hẹp cửa sổ.

Những sai sót khác cần nhận diện:

- **`width=1024` hoặc chiều rộng cố định:** có thể khiến trang bị thu nhỏ trên điện thoại; dùng `device-width` và xử lý kích thước nội dung bằng CSS.
- **`initial-scale` bất thường:** có thể khiến lần mở trang đầu tiên quá phóng to hoặc quá thu nhỏ; thông thường dùng `initial-scale=1`.
- **Chỉ thêm viewport rồi coi là responsive:** phần tử `width: 900px`, ảnh không giới hạn kích thước và bảng quá rộng vẫn tràn.
- **Chữ hoặc điều khiển quá nhỏ:** bố cục vừa chiều ngang vẫn khó đọc và khó thao tác. Dùng cỡ chữ dễ đọc, khoảng cách đủ giữa các mục tương tác và nhãn biểu mẫu rõ ràng.
- **Dùng CSS để đổi thứ tự trực quan nhưng không xét thứ tự DOM:** người dùng bàn phím hoặc trình đọc màn hình có thể gặp thứ tự điều hướng khác với thứ tự nhìn thấy.

Metadata viewport có liên quan đến trải nghiệm hiển thị nhưng khác với các metadata tùy chọn như `theme-color` (gợi ý màu giao diện trình duyệt ở nơi được hỗ trợ) hoặc `color-scheme` (khai báo chế độ màu trang hỗ trợ). Các thẻ này không thay thế viewport hay media query. Ưu tiên cấu trúc HTML có nghĩa, màu tương phản phù hợp, điều khiển dễ thao tác và khả năng đọc khi zoom.

## 6. Cách kiểm tra trang trên điện thoại

Thử nghiệm bằng chế độ mô phỏng thiết bị trong DevTools, sau đó kiểm tra trên ít nhất một điện thoại thực tế nếu có. Không chỉ nhìn ảnh chụp màn hình; hãy tương tác với trang:

1. **Bề rộng khác nhau:** kiểm tra khoảng 320, 390, 768 CSS px và kích thước lớn hơn; xem chữ có tự ngắt dòng, ảnh có co phù hợp, có cuộn ngang ngoài ý muốn không.
2. **Xoay ngang và dọc:** khi layout viewport thay đổi, bố cục vẫn dễ đọc và không che phần tử tương tác.
3. **Phóng to và tăng cỡ chữ:** thử zoom 200% hoặc cao hơn khi có thể; bảo đảm người dùng tiếp cận đầy đủ thông tin, không cần vừa cuộn ngang vừa cuộn dọc để đọc từng dòng văn bản thông thường.
4. **Tương tác:** kiểm tra kích thước vùng chạm, focus khi dùng bàn phím, nhãn của biểu mẫu và việc bàn phím ảo có che ô nhập hay nút gửi.
5. **Tải chậm hoặc lỗi tài nguyên:** thử tắt CSS, chặn ảnh hoặc làm chậm mạng; nội dung HTML vẫn có tiêu đề, đoạn văn, liên kết có nghĩa và văn bản thay thế cho ảnh.

DevTools rất hữu ích để kiểm tra media query và tràn nội dung, nhưng không tái hiện chính xác mọi thanh công cụ, safe area, bàn phím ảo và thao tác chạm của từng thiết bị.

## 7. Bài tập tự kiểm tra

**Tình huống:** Một trang có khai báo `<meta name="viewport" content="width=device-width, initial-scale=1">`. Trên điện thoại có layout viewport rộng 390 CSS px, một khối nội dung được đặt `width: 600px`.

**Câu hỏi:**

1. Thêm thẻ viewport đã đủ để khối nội dung vừa màn hình chưa? Vì sao?
2. Có nên thêm `user-scalable=no` để người dùng khỏi phóng to trang không?
3. Viết CSS để khối chiếm tối đa 600 CSS px trên màn hình lớn nhưng không tràn viewport ở màn hình nhỏ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **Chưa.** Viewport xác định hệ tọa độ bố cục; `width: 600px` vẫn vượt 390 CSS px và có thể gây cuộn ngang.
2. **Không.** Cần giữ quyền phóng to cho người dùng, đặc biệt khi họ cần đọc chữ hoặc xem chi tiết.
3. Có thể dùng:

```css
.content {
  width: 100%;
  max-width: 600px;
  box-sizing: border-box;
}
```

Nếu khối nằm trong vùng chứa có padding, nó sẽ rộng tối đa bằng **vùng nội dung** của phần tử cha, không vượt quá `600px`.
</details>

## Ghi nhớ

Thẻ `<meta name="viewport" content="width=device-width, initial-scale=1">` đặt nền tảng để trình duyệt di động tính bố cục theo chiều rộng thích hợp. Trang thực sự dễ dùng trên điện thoại khi nền tảng đó được kết hợp với **CSS linh hoạt, HTML có ngữ nghĩa, ảnh thích ứng, quyền phóng to và kiểm thử thực tế**. Hãy đánh giá khả năng đọc và thao tác của người dùng, không chỉ việc mọi phần tử có “vừa màn hình” lúc mở trang hay không.
