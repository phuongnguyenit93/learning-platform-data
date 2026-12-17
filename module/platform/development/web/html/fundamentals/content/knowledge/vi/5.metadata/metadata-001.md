# Mô tả trang bằng `meta name` và `content`

Khi mở một trang HTML, người dùng thường đọc tiêu đề, đoạn văn, liên kết và hình ảnh trong `body`. Tuy nhiên, trình duyệt và một số phần mềm khác còn cần **thông tin mô tả về tài liệu**: trang đang nói về gì, nên hiển thị theo chiều rộng thiết bị ra sao hoặc có chỉ dẫn nào dành cho công cụ tìm kiếm. Trong HTML, nhiều thông tin như vậy được khai báo bằng phần tử `<meta>` đặt trong `<head>`.

Bài học thuộc chương **Metadata** của học phần **WEB_HTML**. Bạn sẽ biết cách dùng đúng cặp thuộc tính **`name` và `content`**, phân biệt loại metadata này với các cách khai báo khác, tự kiểm tra trong DOM và lựa chọn nội dung mô tả hữu ích. Đây là một phần của việc xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và có nội dung nền tảng vẫn sử dụng được khi mạng chậm hoặc tài nguyên tải lỗi.

## 1. Metadata là gì và vì sao không nằm trong nội dung chính?

**Metadata** là dữ liệu nói về tài liệu hoặc cách tài liệu được xử lý. Ví dụ: một trang giới thiệu khóa học có tiêu đề “Học HTML căn bản”, đoạn giới thiệu dành cho công cụ tìm kiếm và hướng dẫn trình duyệt thiết lập vùng hiển thị trên thiết bị di động. Những thông tin này phục vụ các mục đích khác nhau:

- **Nội dung trong `body`:** người dùng nhìn thấy và tương tác trực tiếp, chẳng hạn `<h1>`, đoạn văn, liên kết, biểu mẫu hoặc ảnh.
- **`<title>`:** đặt tên tài liệu; thường xuất hiện ở tab trình duyệt và có thể được sử dụng trong kết quả tìm kiếm.
- **`<meta>`:** cung cấp thông tin có cấu trúc về tài liệu cho phần mềm có hỗ trợ loại metadata tương ứng. Hầu hết khai báo `meta` không tự tạo ra văn bản hiển thị trong nội dung trang.

Ví dụ một trang tự chứa:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học HTML căn bản</title>
  <meta
    name="description"
    content="Tìm hiểu cấu trúc tài liệu HTML, liên kết, biểu mẫu và cách trình duyệt tạo DOM.">
</head>
<body>
  <main>
    <h1>Học HTML căn bản</h1>
    <p>Khóa học giúp bạn viết tài liệu rõ ràng và dễ tiếp cận.</p>
    <a href="/bai-hoc">Xem danh sách bài học</a>
  </main>
</body>
</html>
```

Trong ví dụ này, `meta name="description"` không làm xuất hiện đoạn văn mô tả ở trong trang. Người dùng vẫn cần `h1`, `p` và liên kết thật trong `body` để hiểu nội dung và điều hướng. Metadata **bổ sung thông tin**, không thay thế nội dung có ngữ nghĩa của tài liệu.

## 2. Cú pháp `<meta name="..." content="...">`

Dạng cơ bản:

```html
<meta name="tên-loại-metadata" content="giá-trị-metadata">
```

Ý nghĩa từng thành phần:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| `meta` | Phần tử khai báo metadata trong tài liệu HTML | `<meta ...>` |
| `name` | Xác định **loại thông tin** được khai báo | `name="description"` |
| `content` | Cung cấp **giá trị** cho loại thông tin đó | `content="Hướng dẫn học HTML"` |
| `head` | Vị trí chuẩn để đặt các khai báo metadata mức tài liệu | `<head> ... </head>` |

Ví dụ:

```html
<head>
  <meta name="author" content="Nhóm biên soạn tài liệu">
  <meta name="description" content="Tổng quan về tài liệu HTML và DOM.">
</head>
```

Ở đây, thuộc tính `name` **không phải một tên tùy ý có thể được mọi phần mềm tự hiểu**. Mỗi giá trị như `description`, `viewport` hay `robots` mang một mục đích cụ thể và chỉ có tác dụng khi trình duyệt hoặc chương trình đọc metadata đó biết cách xử lý.

Lưu ý cú pháp:

- `<meta>` là **void element**: trong HTML, phần tử này không chứa nội dung con và không có thẻ đóng `</meta>`.
- Giá trị của `name` và `content` nằm trong **thuộc tính**, không đặt giữa thẻ mở và thẻ đóng.
- Các thuộc tính có thể viết trên nhiều dòng để dễ đọc; dùng dấu nháy quanh giá trị giúp tránh lỗi khi có khoảng trắng hoặc dấu đặc biệt.
- Nếu giá trị `content` chứa dấu `&` dưới dạng văn bản HTML, nên viết `&amp;`; nếu chứa dấu nháy trùng loại dấu bao thuộc tính, phải thay cách bao hoặc mã hóa thích hợp.
- Không nên tạo hàng loạt thẻ `meta` chỉ vì “càng nhiều metadata càng tốt”. Chọn các loại có mục đích rõ ràng và nội dung thực sự đúng với trang.

Trong HTML, `name` và `content` chỉ là một **cách dùng** của phần tử `meta`; không phải mọi `meta` đều có cả hai thuộc tính này.

## 3. `name="description"`: mô tả nội dung trang

Đây là một trong những khai báo dễ gặp nhất:

```html
<meta
  name="description"
  content="Hướng dẫn viết HTML ngữ nghĩa với tiêu đề, liên kết và biểu mẫu dễ tiếp cận.">
```

Giá trị `content` là mô tả **ngắn, cụ thể, đúng với nội dung thực của trang**. Một số công cụ tìm kiếm có thể cân nhắc giá trị này khi tạo đoạn giới thiệu (snippet) trong kết quả tìm kiếm. Tuy nhiên, **công cụ tìm kiếm không bắt buộc hiển thị nguyên văn** mô tả đó; đôi khi nó tạo đoạn trích từ nội dung trang tùy theo truy vấn.

### Cách viết mô tả có ích

Một trang bài học về biểu mẫu:

**Chưa tốt:**

```html
<meta name="description" content="HTML, biểu mẫu, HTML tốt, học HTML, HTML miễn phí">
```

Đoạn này là chuỗi từ khóa rời rạc, không nói rõ bài viết giúp người đọc làm được gì.

**Tốt hơn:**

```html
<meta
  name="description"
  content="Học cách tạo biểu mẫu HTML với label, input và button, kèm ví dụ kiểm tra dữ liệu và gửi biểu mẫu.">
```

Người đọc nhận biết được chủ đề, phạm vi và nội dung chính. Khi viết, hãy kiểm tra:

1. Mô tả có **phản ánh trung thực** nội dung đang có trên trang không?
2. Người đọc có phân biệt được trang này với những trang khác cùng website không?
3. Nội dung có súc tích, dễ hiểu, tránh lặp từ khóa một cách gượng ép không?
4. Khi nội dung trang thay đổi đáng kể, mô tả đã được rà soát lại chưa?

Không có một **giới hạn số ký tự chuẩn HTML** bảo đảm mô tả sẽ được hiển thị đầy đủ trong mọi kết quả tìm kiếm. Độ dài snippet do công cụ và hoàn cảnh hiển thị quyết định. Hãy ưu tiên chất lượng câu mô tả; tránh cắt ý giữa chừng chỉ để đạt một con số cố định.

### Mô tả cần đi kèm nội dung có thể đọc

Giả sử một trang có metadata tốt nhưng phần `body` rỗng vì toàn bộ nội dung phải chờ JavaScript tải. Khi mạng lỗi, người dùng không thể học được gì từ metadata đó. Thiết kế bền vững hơn:

```html
<head>
  <title>Liên kết trong HTML</title>
  <meta name="description" content="Cách dùng thẻ a và href để tạo liên kết điều hướng.">
</head>
<body>
  <main>
    <h1>Liên kết trong HTML</h1>
    <p>Thẻ a dùng cùng href tạo một liên kết có địa chỉ đích.</p>
    <a href="/vi-du">Xem ví dụ</a>
  </main>
</body>
```

Đoạn này minh họa hai tầng có chức năng riêng: `meta` mô tả tài liệu cho phần mềm; `h1`, `p` và `a` cung cấp nội dung và khả năng sử dụng thực tế cho người dùng.

## 4. Các giá trị `name` thường gặp

Ngoài `description`, một số loại metadata đáng biết:

| `name` | Ví dụ `content` | Mục đích và lưu ý |
| --- | --- | --- |
| `description` | `"Hướng dẫn HTML căn bản"` | Mô tả nội dung trang; có thể được một số dịch vụ dùng làm gợi ý trích đoạn |
| `viewport` | `"width=device-width, initial-scale=1"` | Cung cấp cấu hình vùng hiển thị cho trình duyệt di động |
| `author` | `"Nhóm tài liệu WEB_HTML"` | Ghi thông tin người/đơn vị biên soạn theo dạng metadata |
| `robots` | `"noindex, nofollow"` | Chỉ dẫn dành cho crawler có hỗ trợ; việc tuân theo không được bảo đảm |
| `theme-color` | `"#ffffff"` | Gợi ý màu giao diện trình duyệt ở những nền tảng có hỗ trợ |
| `color-scheme` | `"light dark"` | Khai báo tài liệu có khả năng hỗ trợ giao diện sáng/tối phù hợp |
| `referrer` | `"strict-origin-when-cross-origin"` | Cấu hình một chính sách referrer cho các yêu cầu phát sinh từ tài liệu, trong phạm vi trình duyệt hỗ trợ |

Mỗi loại có đối tượng sử dụng riêng. Không nên dự đoán rằng **mọi trình duyệt, crawler và ứng dụng** sẽ hiểu tất cả các giá trị trong bảng theo cùng cách. Một số có tác dụng lên giao diện trình duyệt, một số là gợi ý cho công cụ tìm kiếm, một số phục vụ chính sách gửi thông tin mạng.

### 4.1. `viewport` giúp bố cục đáp ứng kích thước thiết bị

Dạng phổ biến:

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

- `width=device-width` gợi ý đặt chiều rộng vùng hiển thị dựa trên chiều rộng thiết bị (theo cách trình duyệt diễn giải).
- `initial-scale=1` đặt mức phóng đại ban đầu bằng 1.

Điều này hỗ trợ các bố cục responsive, nhưng **không tự làm trang responsive**. CSS vẫn cần bố cục linh hoạt, hình ảnh co giãn và media query khi thích hợp:

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  main {
    width: min(100% - 2rem, 60rem);
    margin-inline: auto;
  }
  img {
    max-width: 100%;
    height: auto;
  }
</style>
```

Không nên hạn chế người dùng phóng to chỉ để giữ bố cục, vì phóng to rất quan trọng đối với người có nhu cầu hỗ trợ thị giác.

### 4.2. `robots` là chỉ dẫn cho crawler, không phải kiểm soát truy cập

Ví dụ:

```html
<meta name="robots" content="noindex, nofollow">
```

Đây là yêu cầu đối với các crawler **có hỗ trợ và chọn tuân thủ**: không lập chỉ mục trang (`noindex`) và không theo các liên kết trên trang (`nofollow`). Các hệ thống có thể có quy tắc riêng; không phải ai truy cập trang cũng phải tuân theo.

Hai điều quan trọng:

- `robots` **không khóa quyền truy cập**, **không bảo vệ dữ liệu riêng tư** và không ngăn người dùng mở URL trực tiếp. Với nội dung nhạy cảm, cần kiểm soát quyền truy cập ở máy chủ.
- Để crawler nhìn thấy chỉ dẫn `noindex` trong HTML, nó phải có khả năng truy xuất trang đó. Nếu chặn truy cập trước khi crawler đọc được metadata, chỉ dẫn trong trang có thể không được biết đến.

Với trang cần xuất hiện trong tìm kiếm, không nên tùy tiện đặt `noindex`. Thiếu thẻ `robots` không bảo đảm trang sẽ được lập chỉ mục, vì việc này còn tùy nội dung, khả năng truy cập và chính sách của công cụ tìm kiếm.

### 4.3. `author`, `theme-color` và `color-scheme`

```html
<meta name="author" content="Ban biên tập Học HTML">
<meta name="theme-color" content="#ffffff">
<meta name="color-scheme" content="light dark">
```

`author` chỉ nêu thông tin tác giả ở mức metadata; nếu người đọc cần thấy tác giả, hãy đưa thông tin đó vào phần nội dung hiển thị. `theme-color` là gợi ý về màu cho một số phần giao diện của trình duyệt và có thể bị bỏ qua. `color-scheme` biểu thị khả năng hỗ trợ phối màu sáng/tối; chỉ khai báo `light dark` khi giao diện thật sự được thiết kế và kiểm tra để hoạt động ở cả hai chế độ.

## 5. Phân biệt `name/content` với các cú pháp metadata khác

Phần tử `meta` có nhiều dạng nhưng **không được trộn lẫn các thuộc tính chỉ vì chúng cùng nằm trong `head`**.

| Cú pháp | Vai trò | Có phải `meta name/content` không? |
| --- | --- | --- |
| `<meta name="description" content="...">` | Mô tả tài liệu | **Có** |
| `<meta name="viewport" content="...">` | Thiết lập viewport | **Có** |
| `<meta charset="utf-8">` | Khai báo mã hóa ký tự của tài liệu HTML | **Không**: dùng `charset` |
| `<meta http-equiv="refresh" content="30">` | Chỉ thị làm mới/chuyển hướng theo cơ chế được hỗ trợ | **Không**: dùng `http-equiv` |
| `<meta property="og:title" content="...">` | Metadata theo quy ước Open Graph của bên thứ ba | **Không**: dùng `property`, không phải `name` |
| `<title>Tiêu đề trang</title>` | Đặt tên tài liệu | **Không**: là phần tử `title` |
| `<link rel="canonical" href="https://example.com/page">` | Khai báo URL được ưu tiên theo quy ước của hệ thống hỗ trợ | **Không**: là phần tử `link` |
| `<html lang="vi">` | Khai báo ngôn ngữ của nội dung tài liệu | **Không**: là thuộc tính `lang` của `html` |

### Tại sao không thay `title` bằng `description`?

Ví dụ:

```html
<head>
  <title>Cách tạo biểu mẫu HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Hướng dẫn tạo biểu mẫu bằng form, label, input và button với ví dụ thực hành.">
</head>
```

`title` là tên của tài liệu; `description` là phần tóm lược. Hai trường có thể bổ sung cho nhau nhưng không nên chứa một câu giống hệt nhau chỉ vì thuận tiện.

### Tại sao không dùng `name="charset"` để khai báo UTF-8?

Khai báo mã hóa chuẩn trong tài liệu HTML là:

```html
<meta charset="utf-8">
```

Không thay bằng:

```html
<!-- Sai mục đích: không phải cú pháp khai báo mã hóa ký tự. -->
<meta name="charset" content="utf-8">
```

Trình duyệt cần biết bảng mã để giải mã byte thành văn bản; vì thế hãy đặt khai báo `charset` **sớm trong `head`** theo yêu cầu chuẩn HTML. Trong tài liệu này, UTF-8 là lựa chọn thực tế cho nội dung tiếng Việt.

### Metadata Open Graph khác gì?

Một số nền tảng mạng xã hội dùng các thẻ theo quy ước Open Graph:

```html
<meta property="og:title" content="Học HTML căn bản">
<meta property="og:description" content="Ví dụ thực hành HTML ngữ nghĩa.">
```

Đây là cú pháp dựa trên `property` được các dịch vụ hỗ trợ Open Graph sử dụng. Nó **không đồng nghĩa** với `meta name="description"`; tùy mục tiêu chia sẻ và các dịch vụ cần hỗ trợ, trang có thể khai báo cả hai theo từng quy ước. Không thể dùng một thẻ `name="og:title"` rồi mặc nhiên cho rằng các dịch vụ sẽ nhận như khai báo Open Graph.

## 6. Vị trí đặt, trùng lặp và giá trị trong `content`

### 6.1. Đặt metadata ở đâu?

Đối với metadata ở mức toàn tài liệu, hãy đặt các thẻ `meta` trong `head`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tài liệu HTML</title>
  <meta name="description" content="Giới thiệu thành phần cơ bản của tài liệu HTML.">
</head>
<body>
  <main>
    <h1>Tài liệu HTML</h1>
  </main>
</body>
</html>
```

Trình duyệt phân tích nội dung HTML để tạo DOM. Nếu viết phần tử không đúng vị trí hoặc thiếu cấu trúc, trình phân tích có thể xử lý khác với cách người viết suy đoán. Tổ chức `head` rõ ràng giúp dễ kiểm tra và giảm phụ thuộc vào cơ chế sửa lỗi.

### 6.2. Hạn chế khai báo mâu thuẫn

Ví dụ khó đoán ý nghĩa:

```html
<meta name="description" content="Trang về bảng HTML">
<meta name="description" content="Trang về biểu mẫu HTML">
```

Cùng một tài liệu lại có hai mô tả khác nội dung. Cách các dịch vụ lựa chọn hoặc bỏ qua chúng có thể khác nhau. Cách thực hành tốt là **một mô tả chính xác, nhất quán cho mỗi trang**; tương tự, tránh những cấu hình `viewport` hoặc `robots` trùng lặp và xung đột.

Lưu ý “một mô tả cho mỗi trang” là hướng dẫn thực hành, không phải lời khẳng định rằng mọi thẻ `meta` có cùng `name` đều bị cấm theo cùng một quy tắc. Quy tắc cụ thể tùy loại metadata.

### 6.3. Viết giá trị `content` an toàn

Trong HTML:

```html
<meta name="description" content="Học HTML &amp; CSS từ cơ bản.">
```

Giá trị chuỗi khi đọc bằng DOM API sẽ là `Học HTML & CSS từ cơ bản.`. Dấu `&amp;` trong nguồn là cách biểu diễn ký tự `&`.

Nếu metadata được tạo từ nội dung do người dùng cung cấp, hãy **thoát ký tự theo ngữ cảnh thuộc tính HTML** hoặc dùng các API DOM phù hợp. Không nối trực tiếp chuỗi chưa được xử lý vào mã HTML vì có thể phá cấu trúc thuộc tính hoặc gây lỗ hổng chèn mã. Đồng thời tránh đưa email riêng tư, token hoặc dữ liệu nhạy cảm vào metadata: nội dung `head` vẫn có thể được xem trong nguồn trang.

## 7. Cách kiểm tra metadata trong trình duyệt

Bạn có thể so sánh mã nguồn HTML với DOM đang được trình duyệt sử dụng.

### 7.1. Trong DevTools

1. Mở trang, chọn **View Page Source** để kiểm tra chuỗi HTML nhận được.
2. Mở **DevTools → Elements** (hoặc *Inspector*), tìm `head` và mở rộng các phần tử `meta`.
3. Mở **Console**, sử dụng các truy vấn dưới đây để đọc giá trị tại thời điểm hiện tại.

```js
const description = document.querySelector('meta[name="description"]');
console.log(description?.getAttribute("content") ?? "Không có description");

const viewport = document.querySelector('meta[name="viewport"]');
console.log(viewport?.content ?? "Không có viewport");

console.log(document.title);
console.log(document.documentElement.lang);
```

- `document.querySelector(...)` lấy phần tử từ **DOM hiện tại**, không đọc lại nguyên byte nguồn HTTP.
- `getAttribute("content")` và thuộc tính `content` của một phần tử `meta` cho phép đọc giá trị metadata.
- `?.` và `??` giúp đoạn kiểm tra không lỗi khi phần tử vắng mặt.
- `document.title` đọc tiêu đề tài liệu; `document.documentElement.lang` đọc khai báo ngôn ngữ trên phần tử `html`. Chúng không phụ thuộc vào `meta name="description"`.

### 7.2. Thay đổi metadata bằng JavaScript

```js
const tag = document.querySelector('meta[name="description"]');

if (tag) {
  tag.setAttribute(
    "content",
    "Hướng dẫn HTML đã được cập nhật trong DOM."
  );
}
```

Đoạn mã thay đổi giá trị `content` của phần tử `meta` trong **DOM hiện tại**; nó không chỉnh sửa tệp gốc trên máy chủ. Các công cụ thu thập dữ liệu hoặc dịch vụ xem trước có thể chỉ đọc HTML ban đầu hoặc không chạy JavaScript như trình duyệt người dùng. Vì vậy, với metadata quan trọng cho khả năng tìm thấy hoặc chia sẻ, cần bảo đảm nội dung mong muốn đã có trong **HTML phản hồi từ máy chủ** khi phù hợp, thay vì giả định mọi dịch vụ sẽ thực thi script để đọc thay đổi.

Một số metadata được trình duyệt sử dụng trong quá trình tải và có thể không được xử lý lại giống nhau khi sửa động. Không nên coi việc đổi thuộc tính ở DOM là bằng chứng mọi chính sách hay cách hiển thị bên ngoài đã đổi tương ứng.

## 8. Ví dụ thực tế: trang hướng dẫn đặt lịch

Yêu cầu: trang cung cấp hướng dẫn đặt lịch, có tiêu đề rõ, mô tả cho các dịch vụ hỗ trợ và hiển thị tốt trên điện thoại. Nội dung cơ bản phải đọc được ngay cả khi không tải JavaScript.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn đặt lịch | Trung tâm hỗ trợ</title>
  <meta
    name="description"
    content="Hướng dẫn chọn ngày, nhập thông tin liên hệ và xác nhận lịch hẹn tại Trung tâm hỗ trợ.">
  <meta name="author" content="Trung tâm hỗ trợ">
</head>
<body>
  <main>
    <h1>Hướng dẫn đặt lịch</h1>
    <p>Chọn thời gian phù hợp và cung cấp thông tin liên hệ để yêu cầu đặt lịch.</p>

    <h2>Các bước thực hiện</h2>
    <ol>
      <li>Chọn ngày và khung giờ còn trống.</li>
      <li>Điền thông tin liên hệ.</li>
      <li>Kiểm tra và xác nhận yêu cầu.</li>
    </ol>

    <p><a href="/dat-lich">Chuyển đến trang đặt lịch</a></p>
  </main>
</body>
</html>
```

**Phân tích:**

- `title` đặt tên trang; `description` tóm lược nội dung hướng dẫn, không chứa tuyên bố gây hiểu nhầm như “đặt lịch thành công ngay” nếu trang không thực hiện việc đó.
- `viewport` hỗ trợ điều kiện nền cho giao diện responsive; CSS vẫn chịu trách nhiệm trình bày và khả năng phóng to.
- `author` là thông tin về người/đơn vị biên soạn, không thay thế các thông tin liên hệ mà người dùng cần trong `body`.
- `h1`, `h2`, `ol` và `a href` cho người dùng cấu trúc đọc và điều hướng có ý nghĩa ngay khi tài nguyên khác chưa tải.
- Nếu dịch vụ đặt lịch chưa hoạt động, trang hướng dẫn vẫn còn nội dung hữu ích; liên kết đến hệ thống đặt lịch cần được xử lý trạng thái lỗi phù hợp ở trang đích.

## 9. Những nhầm lẫn thường gặp

**“Metadata nằm trong `head` nên người dùng không bao giờ thấy.”** Hầu hết `meta` không hiện như văn bản trong `body`, nhưng metadata có thể ảnh hưởng cách hiển thị của trình duyệt hoặc được dịch vụ bên ngoài dùng trong giao diện của họ. Nội dung `head` cũng có thể đọc qua View Source và DevTools.

**“`meta name="description"` chắc chắn là đoạn mô tả Google hiển thị.”** Không có bảo đảm như vậy. Công cụ tìm kiếm có thể chọn đoạn trích khác phù hợp hơn với truy vấn.

**“Càng nhiều từ khóa trong `content` thì thứ hạng càng cao.”** Nhồi từ khóa khiến mô tả thiếu tự nhiên và không cung cấp giá trị rõ ràng cho người đọc. Metadata mô tả không thay thế nội dung trang tốt, khả năng truy cập hay chất lượng tổng thể.

**“`name="viewport"` làm mọi trang tự co giãn.”** Nó cung cấp thông tin để trình duyệt xác lập viewport; CSS và cách thiết kế mới quyết định bố cục có thật sự đáp ứng kích thước màn hình không.

**“`meta name="robots" content="noindex"` bảo vệ một trang riêng tư.”** Không. Đây là chỉ dẫn cho crawler có hỗ trợ; quyền truy cập phải được kiểm soát bằng cơ chế xác thực và phân quyền thích hợp.

**“Khai báo UTF-8 bằng `name="charset"`.”** Sai cú pháp và mục đích; hãy dùng `<meta charset="utf-8">`.

**“Open Graph cũng dùng `name="description"` nên không cần phân biệt.”** Các hệ thống có quy ước nhận metadata riêng. `name="description"` và `property="og:description"` là hai khai báo khác nhau.

**“Sửa `content` bằng JavaScript cũng là sửa mã HTML do máy chủ trả về.”** Không. Đó là thay đổi DOM phía trình duyệt; dịch vụ khác có thể không thấy hoặc không áp dụng thay đổi đó.

## 10. Tự kiểm tra kiến thức

### Bài 1: Chọn đúng cú pháp

Chọn cách khai báo **mô tả trang** đúng trong các đoạn dưới đây:

**A**

```html
<meta name="description" content="Tìm hiểu cách tạo liên kết bằng thẻ a.">
```

**B**

```html
<meta charset="description" content="Tìm hiểu liên kết HTML.">
```

**C**

```html
<meta name="description">Tìm hiểu liên kết HTML.</meta>
```

Giải thích vì sao hai lựa chọn còn lại không đúng mục đích.

### Bài 2: Viết phần `head`

Bạn xây một trang tên **“Hướng dẫn tạo bảng HTML”**, nội dung giải thích `table`, `caption`, `th` và `td` bằng tiếng Việt. Hãy viết một phần `head` chứa:

1. Khai báo UTF-8.
2. Cấu hình viewport thường dùng cho di động.
3. Tiêu đề tài liệu.
4. Mô tả trung thực, ngắn gọn bằng `meta name="description"`.

Phần tài liệu còn lại vẫn cần `html lang="vi"` và nội dung chính trong `body`; bài này chỉ yêu cầu phần `head`.

### Bài 3: Phân biệt những gì người dùng thấy

Cho tài liệu:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Liên kết</title>
  <meta name="description" content="Học cách dùng thẻ a trong HTML.">
</head>
<body>
  <h1>Tạo liên kết</h1>
  <p>Liên kết dẫn đến một tài liệu khác.</p>
</body>
</html>
```

Trả lời:

1. Văn bản nào là heading người dùng đọc trực tiếp trong trang?
2. Giá trị nào là `description` mà JavaScript có thể đọc qua DOM?
3. Một công cụ tìm kiếm có **bắt buộc** hiển thị nguyên chuỗi `description` làm snippet không?
4. Nếu JavaScript cập nhật `content` sau khi tải, có bảo đảm mọi dịch vụ thu thập dữ liệu dùng mô tả mới không?

### Bài 4: Phát hiện lỗi mục đích

Một nhóm muốn “giữ bí mật” trang nội bộ bằng cách thêm:

```html
<meta name="robots" content="noindex">
```

Hãy cho biết vì sao cách này không đủ và nêu một loại cơ chế phù hợp để thực sự hạn chế ai có thể đọc nội dung.

### Đáp án và giải thích

**Bài 1:** Chọn **A**. Trong **B**, `charset` có mục đích khai báo mã hóa ký tự, không phải phân loại mô tả. Trong **C**, `meta` là void element, không có nội dung con hay thẻ đóng; giá trị cần đặt trong `content`.

**Bài 2:** Một phương án:

```html
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn tạo bảng HTML</title>
  <meta
    name="description"
    content="Học cách dùng table, caption, th và td để trình bày dữ liệu dạng bảng trong HTML.">
</head>
```

**Bài 3:** (1) Heading là **“Tạo liên kết”** trong `h1`. (2) `description` có giá trị **“Học cách dùng thẻ a trong HTML.”**. (3) **Không**; dịch vụ tìm kiếm có thể dùng đoạn trích khác. (4) **Không**; một số công cụ không chạy JavaScript hoặc đọc phiên bản HTML ban đầu.

**Bài 4:** `noindex` chỉ gửi chỉ dẫn đến các crawler có hỗ trợ, không cấm truy cập URL, không ngăn tải nội dung và không bảo vệ dữ liệu. Nếu trang nội bộ không được công khai, cần **xác thực và phân quyền phía máy chủ** để chỉ người có quyền truy cập đọc được nội dung.

## 11. Ghi nhớ khi áp dụng

Khi viết `<meta name="..." content="...">`, trước tiên hãy xác định **ai sẽ sử dụng metadata này** và **giá trị nào phù hợp với mục đích đó**. `name` chọn loại thông tin, `content` cung cấp giá trị; không thể tự ý thay một dạng khai báo khác như `charset`, `title`, `lang` hay `property` bằng cú pháp `name`.

Một trang HTML tốt có cả metadata rõ ràng lẫn nội dung thân trang đúng ngữ nghĩa: tiêu đề dễ hiểu, liên kết thật, bảng và biểu mẫu có cấu trúc, hình ảnh có mô tả phù hợp. Nhờ vậy, trình duyệt và các dịch vụ liên quan có thêm ngữ cảnh để xử lý tài liệu, trong khi người dùng vẫn có thể đọc và thao tác với phần nội dung chính khi tài nguyên bên ngoài gặp sự cố.
