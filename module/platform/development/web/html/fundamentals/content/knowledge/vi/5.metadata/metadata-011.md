# Phần tử `<base>`, URL cơ sở và tác động lên toàn bộ liên kết tương đối

Khi người dùng mở một trang HTML, trình duyệt thường gặp các đường dẫn như `images/logo.svg`, `../bai-tiep-theo.html` hoặc `#vi-du`. Những đường dẫn này chưa chứa đầy đủ địa chỉ tài nguyên. Trình duyệt phải kết hợp chúng với **URL cơ sở** (*base URL*) để tìm ra URL đích.

Phần tử `<base>` cho phép tài liệu HTML **chỉ định URL cơ sở dùng để phân giải các URL tương đối trong tài liệu**. Đây là một phần của metadata trong `<head>`. Một khai báo ngắn có thể thay đổi đồng thời đích của liên kết, ảnh, tệp CSS, script, biểu mẫu và cả liên kết đến đoạn trong cùng trang. Vì vậy, người viết HTML cần hiểu phạm vi ảnh hưởng của nó trước khi sử dụng.

Trong module **WEB_HTML**, kiến thức này gắn với cách viết tài liệu đúng ngữ nghĩa, cách trình duyệt phân tích HTML thành DOM và tải tài nguyên, cũng như cách giữ liên kết và nội dung hoạt động đáng tin cậy khi mạng chậm hoặc xảy ra lỗi.

## 1. URL cơ sở là gì?

**URL tuyệt đối** chỉ rõ vị trí đích mà không cần lấy thêm thông tin từ trang hiện tại, thường gồm giao thức và tên máy chủ:

```text
https://hoc.example/khoa-html/bai-02.html
https://static.example/images/logo.svg
```

**URL tương đối** cần một URL cơ sở để xác định đích. Ví dụ:

```text
bai-02.html
../images/logo.svg
/khoa-html/
#vi-du
```

Nếu tài liệu đang được mở tại:

```text
https://hoc.example/khoa-html/bai-01.html
```

và không khai báo `<base href>`, trình duyệt thường dùng URL của chính tài liệu làm URL cơ sở. Khi đó:

| URL tương đối | URL đích sau khi phân giải |
| --- | --- |
| `bai-02.html` | `https://hoc.example/khoa-html/bai-02.html` |
| `../images/logo.svg` | `https://hoc.example/images/logo.svg` |
| `/khoa-html/` | `https://hoc.example/khoa-html/` |
| `#vi-du` | `https://hoc.example/khoa-html/bai-01.html#vi-du` |

Quy tắc này còn phụ thuộc vào cấu trúc URL, chẳng hạn dấu `/` cuối đường dẫn biểu thị kiểu đường dẫn thư mục. Để tìm ra kết quả chính xác, trình duyệt áp dụng thuật toán phân giải URL chứ không đơn thuần nối hai chuỗi ký tự.

## 2. Cú pháp và vị trí của `<base>`

`<base>` là **phần tử rỗng** (*void element*): không có nội dung bên trong và không có thẻ đóng `</base>`. Nó được đặt trong `<head>`, với hai thuộc tính chính:

- `href`: đặt URL cơ sở dùng để phân giải các URL tương đối.
- `target`: đặt ngữ cảnh duyệt mặc định khi kích hoạt liên kết hoặc gửi biểu mẫu không có `target` riêng.

Ví dụ đầy đủ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <base href="https://hoc.example/khoa-html/">
  <title>Bài học về URL cơ sở</title>
</head>
<body>
  <main>
    <h1>HTML cơ bản</h1>
    <a href="bai-02.html">Sang bài 02</a>
    <img src="images/so-do.svg" alt="Sơ đồ cấu trúc HTML">
  </main>
</body>
</html>
```

Trình duyệt phân giải hai thuộc tính URL tương đối thành:

```text
href="bai-02.html"
  → https://hoc.example/khoa-html/bai-02.html

src="images/so-do.svg"
  → https://hoc.example/khoa-html/images/so-do.svg
```

Lưu ý:

1. `<base>` thuộc **phần metadata** và không tạo nội dung hiển thị trên trang.
2. Nếu dùng `<base>`, đặt nó **trước những phần tử có thuộc tính URL** trong `<head>`, chẳng hạn `<link href="...">` hoặc `<script src="...">`, để trình duyệt giải quyết đường dẫn theo đúng ý định ngay khi xử lý tài liệu.
3. Trong một tài liệu chỉ nên có **một phần tử `<base>`** với các thuộc tính cần dùng. Nếu có nhiều phần tử `<base>`, trình duyệt chỉ sử dụng `href` từ phần tử `<base>` đầu tiên có `href` và `target` từ phần tử `<base>` đầu tiên có `target`. Hai giá trị này có thể đến từ hai phần tử khác nhau, khiến mã khó bảo trì.
4. `<base>` không thay thế `<title>`, `<meta charset>` hay các phần tử metadata khác.

## 3. `<base href>` thay đổi cách phân giải URL như thế nào?

Giả sử URL tài liệu vẫn là:

```text
https://hoc.example/khoa-html/bai-01.html
```

nhưng trong phần `<head>` có:

```html
<base href="https://static.example/assets/">
```

Lúc này, **URL cơ sở là `https://static.example/assets/`**, dù người dùng đang đọc trang trên miền `hoc.example`.

| Viết trong HTML | URL sau khi phân giải với `<base>` | Điều cần chú ý |
| --- | --- | --- |
| `href="huong-dan.html"` | `https://static.example/assets/huong-dan.html` | Đường dẫn tương đối thông thường dùng thư mục của base. |
| `src="images/hinh.svg"` | `https://static.example/assets/images/hinh.svg` | Ảnh được lấy từ URL cơ sở mới. |
| `href="../index.html"` | `https://static.example/index.html` | `..` đi lên một cấp thư mục. |
| `href="/tro-giup/"` | `https://static.example/tro-giup/` | Dấu `/` giữ đường dẫn từ gốc **của miền trong base**, không phải miền của trang đang mở. |
| `href="#vi-du"` | `https://static.example/assets/#vi-du` | Liên kết fragment có thể rời khỏi tài liệu hiện tại. |
| `href="https://khac.example/tai-lieu"` | `https://khac.example/tai-lieu` | URL tuyệt đối có giao thức và host riêng không đổi đích. |
| `href="//media.example/anh.png"` | `https://media.example/anh.png` | URL dạng `//` lấy giao thức từ URL cơ sở. |

Điểm dễ nhầm nhất là **đường dẫn bắt đầu bằng `/` vẫn phụ thuộc vào URL cơ sở để lấy giao thức và tên miền**. Vì vậy, khi đổi `<base href>` sang miền khác, cả các đường dẫn “từ gốc website” cũng có thể chuyển sang miền đó.

### Trước và sau khi thêm `<base>`

Cùng một phần tử liên kết:

```html
<a href="bai-02.html">Bài tiếp theo</a>
```

Nếu **không có** `<base>`:

```text
Trang đang xem: https://hoc.example/khoa-html/bai-01.html
Đích liên kết: https://hoc.example/khoa-html/bai-02.html
```

Nếu thêm vào `<head>`:

```html
<base href="https://hoc.example/tai-lieu/">
```

Đích liên kết trở thành:

```text
https://hoc.example/tai-lieu/bai-02.html
```

Nội dung của `href` không thay đổi, nhưng **cách trình duyệt hiểu URL đã thay đổi**.

## 4. Dấu `/` cuối URL cơ sở có quan trọng không?

Có. URL cơ sở kết thúc bằng dấu `/` thường được hiểu như đường dẫn đến một thư mục. URL không có `/` cuối có thể được xem như đường dẫn đến một tệp khi phân giải đường dẫn tương đối.

Ví dụ với liên kết:

```html
<a href="bai-02.html">Bài tiếp theo</a>
```

So sánh:

| Giá trị `<base href>` | Đích của `bai-02.html` |
| --- | --- |
| `https://hoc.example/khoa-html/` | `https://hoc.example/khoa-html/bai-02.html` |
| `https://hoc.example/khoa-html` | `https://hoc.example/bai-02.html` |

Đây là nguyên nhân thường gặp khi người viết muốn mọi URL nằm dưới một thư mục nhưng quên dấu `/` cuối của `href`.

Nếu mục tiêu là dùng **một thư mục làm gốc**, hãy kiểm tra giá trị `href` thực tế và giữ dấu `/` kết thúc:

```html
<base href="https://hoc.example/khoa-html/">
```

Không tự động thêm dấu `/` vào một URL đại diện cho tệp cụ thể; hãy chọn URL cơ sở theo cấu trúc đường dẫn mong muốn.

## 5. `<base href>` có thể là đường dẫn tương đối

Không bắt buộc phải ghi URL tuyệt đối trong `href`. Ví dụ tài liệu tại:

```text
https://hoc.example/bai-hoc/html/gioi-thieu.html
```

có thể khai báo:

```html
<base href="/tai-nguyen/">
```

URL cơ sở cuối cùng là:

```text
https://hoc.example/tai-nguyen/
```

và:

```html
<img src="images/cay-dom.svg" alt="Sơ đồ cây DOM">
```

sẽ hướng tới `https://hoc.example/tai-nguyen/images/cay-dom.svg`.

Một điểm quan trọng: giá trị tương đối của **chính `<base href>` được phân giải dựa trên URL dự phòng của tài liệu**, không được dùng liên tiếp chính nó làm base của nó. Với trang `https://hoc.example/bai-hoc/html/gioi-thieu.html`, viết:

```html
<base href="../">
```

thì URL cơ sở cuối cùng là `https://hoc.example/bai-hoc/`.

Nên ưu tiên giá trị dễ xác định và kiểm tra khi xây dựng website nhiều thư mục hoặc sử dụng một khuôn mẫu HTML chung.

## 6. Phạm vi tác động: không chỉ thẻ `<a>`

Một `<base href>` ảnh hưởng đến cách phân giải **các URL tương đối trong tài liệu**, không chỉ URL của thẻ liên kết.

| Phần tử hoặc thuộc tính | Tác động tiêu biểu |
| --- | --- |
| `<a href="...">` | Đổi đích điều hướng khi nhấp liên kết. |
| `<area href="...">` | Đổi đích các vùng liên kết trong bản đồ ảnh. |
| `<img src="...">`, các URL trong `srcset` | Đổi nơi trình duyệt tìm hình ảnh. |
| `<link rel="stylesheet" href="...">` | Đổi nơi tải stylesheet nếu `href` là URL tương đối. |
| `<script src="...">` | Đổi nơi tải script nếu `src` là URL tương đối. |
| `<form action="...">` | Đổi nơi gửi biểu mẫu nếu `action` là URL tương đối. |
| `<iframe src="...">` | Đổi URL nội dung được nhúng nếu `src` là URL tương đối. |

Xét ví dụ:

```html
<head>
  <meta charset="utf-8">
  <base href="https://static.example/assets/">
  <link rel="stylesheet" href="css/site.css">
  <script defer src="js/app.js"></script>
</head>
<body>
  <img src="images/logo.svg" alt="Logo khóa học">
  <a href="bai-tiep.html">Bài tiếp theo</a>
  <form action="dang-ky" method="post">
    <label for="email">Email</label>
    <input id="email" name="email" type="email" required>
    <button type="submit">Đăng ký</button>
  </form>
</body>
```

Tất cả các đường dẫn tương đối đều hướng tới miền `static.example`:

- CSS: `https://static.example/assets/css/site.css`.
- JavaScript: `https://static.example/assets/js/app.js`.
- Ảnh: `https://static.example/assets/images/logo.svg`.
- Liên kết: `https://static.example/assets/bai-tiep.html`.
- Đích gửi form: `https://static.example/assets/dang-ky`.

Ví dụ trên minh họa **rủi ro khi dùng base của máy chủ tài nguyên tĩnh**: trong khi CSS và ảnh có thể tồn tại ở đó, trang bài học và máy chủ tiếp nhận dữ liệu biểu mẫu có thể không nằm trên miền ấy. Đây là một trong những lý do quan trọng để cân nhắc rất kỹ trước khi đặt `<base href>` trỏ sang CDN.

### Ngoại lệ đáng chú ý: URL trong tệp CSS ngoài

`<base>` có thể ảnh hưởng đến URL của chính stylesheet khi viết:

```html
<link rel="stylesheet" href="css/site.css">
```

Nhưng các URL tương đối bên trong **tệp CSS ngoài** như `url("../images/bg.svg")` thường được phân giải dựa trên URL của **tệp stylesheet**, không dựa trực tiếp vào `document.baseURI` của trang HTML. Tương tự, các đường dẫn `import` tương đối trong module JavaScript có quy tắc xác định theo URL của module chứa chúng.

Vì thế không nên kết luận `<base>` trực tiếp biến đổi mọi chuỗi URL tương đối ở mọi tệp được tải. Phải xem **URL đó nằm trong tài liệu HTML hay trong một tài nguyên độc lập**.

## 7. Liên kết `#fragment` và lỗi cuộn đến phần trong trang

Thông thường, liên kết sau giúp người dùng nhảy đến heading có `id="vi-du"` trong cùng tài liệu:

```html
<a href="#vi-du">Xem ví dụ</a>

<h2 id="vi-du">Ví dụ phân giải URL</h2>
```

Giả sử tài liệu được mở tại:

```text
https://hoc.example/khoa-html/base.html
```

Nếu **không có `<base href>`**, URL `#vi-du` hướng tới:

```text
https://hoc.example/khoa-html/base.html#vi-du
```

Nhưng nếu tài liệu đặt:

```html
<base href="https://hoc.example/khoa-html/">
```

thì liên kết `#vi-du` được phân giải thành:

```text
https://hoc.example/khoa-html/#vi-du
```

Nó có thể đưa trình duyệt sang URL **khác với URL của trang đang đọc**, nên không còn đảm bảo cuộn đúng đến `id="vi-du"` trong trang `base.html`.

Nếu thật sự phải sử dụng `<base>` và muốn liên kết tới fragment trên một trang cụ thể, hãy ghi URL của trang đó cùng fragment:

```html
<a href="https://hoc.example/khoa-html/base.html#vi-du">Xem ví dụ</a>
```

Khi có nhiều mục lục nội trang, thường **không đặt `<base href>`** sẽ đơn giản và ít rủi ro hơn.

## 8. Phân biệt `href` và `target` của `<base>`

`href` quyết định **URL đích** khi phân giải một URL tương đối. `target` quyết định **nơi mở kết quả điều hướng theo mặc định**.

Ví dụ:

```html
<head>
  <base href="https://hoc.example/khoa-html/" target="_blank">
</head>
<body>
  <a href="bai-02.html">Bài tiếp theo</a>
  <a href="bai-03.html" target="_self">Bài 03 trong tab hiện tại</a>
</body>
```

Trong ví dụ này:

- Liên kết “Bài tiếp theo” hướng tới `https://hoc.example/khoa-html/bai-02.html` và mặc định mở trong ngữ cảnh mới do `target="_blank"`.
- Liên kết “Bài 03” vẫn được phân giải dựa vào `href` của base nhưng `target="_self"` riêng trên liên kết sẽ ưu tiên mở trong ngữ cảnh hiện tại.

Các giá trị `target` quen thuộc:

| Giá trị | Ý nghĩa thông thường |
| --- | --- |
| `_self` | Mở trong ngữ cảnh duyệt hiện tại. |
| `_blank` | Mở trong ngữ cảnh duyệt mới, thường là tab mới. |
| `_parent` | Mở trong ngữ cảnh cha, nếu có. |
| `_top` | Mở trong ngữ cảnh cấp cao nhất. |
| Tên ngữ cảnh | Điều hướng đến ngữ cảnh được đặt tên nếu phù hợp. |

`<base target>` cũng có thể ảnh hưởng đến việc gửi `<form>` khi form không khai báo `target` riêng. Cần thận trọng với `target="_blank"` đặt ở mức toàn tài liệu: tất cả liên kết không có `target` riêng có thể mở tab mới, khiến việc điều hướng và sử dụng công nghệ hỗ trợ trở nên khó dự đoán.

Nếu chỉ một liên kết cần mở tab mới, hãy đặt `target` trên **chính liên kết ấy** thay vì trên `<base>`. Khi mở trang ngoài bằng `target="_blank"`, cân nhắc thêm `rel="noopener"` trên liên kết; các trình duyệt hiện đại có bảo vệ mặc định trong nhiều trường hợp, nhưng khai báo rõ giúp thể hiện chủ đích.

## 9. `document.baseURI` và quan sát DOM

Trình duyệt cung cấp thuộc tính `document.baseURI` để đọc URL cơ sở đang được dùng cho tài liệu.

Giả sử đang mở:

```text
https://hoc.example/khoa-html/bai-01.html
```

và HTML chứa:

```html
<head>
  <base href="https://hoc.example/tai-lieu/">
</head>
<body>
  <a id="bai-tiep" href="bai-02.html">Bài tiếp theo</a>
</body>
```

Chạy trong Console:

```javascript
document.location.href;
// "https://hoc.example/khoa-html/bai-01.html"

document.baseURI;
// "https://hoc.example/tai-lieu/"

const link = document.querySelector("#bai-tiep");

link.getAttribute("href");
// "bai-02.html" (giá trị được ghi trong thuộc tính HTML)

link.href;
// "https://hoc.example/tai-lieu/bai-02.html" (URL đã phân giải)

new URL("images/so-do.svg", document.baseURI).href;
// "https://hoc.example/tai-lieu/images/so-do.svg"
```

Ba giá trị có vai trò khác nhau:

- `location.href` là URL hiện tại của tài liệu trong trình duyệt.
- `document.baseURI` là URL cơ sở dùng để phân giải URL tương đối.
- `getAttribute("href")` đọc giá trị thuộc tính viết trong DOM; thuộc tính `link.href` trả về URL đã được phân giải đối với liên kết hợp lệ.

Nếu JavaScript thay đổi `href` của một `<base>` đang có hiệu lực, `document.baseURI` và các URL tương đối khi được phân giải có thể thay đổi. Tuy nhiên, **không nên giả định các tài nguyên đã tải trước đó sẽ được tải lại tự động** chỉ vì thay đổi base.

Các đoạn `document.baseURI` và `new URL(relative, base)` rất hữu ích khi kiểm tra bug liên kết trỏ sai miền hoặc sai thư mục.

## 10. Chọn khi nào nên dùng `<base>`

`<base>` có thể hữu ích nếu:

- Một tập trang được triển khai trong cùng một thư mục và tất cả URL tương đối cần giải quyết từ gốc thư mục đó.
- HTML được dựng từ một khuôn mẫu mà đường dẫn tương đối trong tài liệu cần một mốc ổn định, đã được kiểm soát.
- Bạn đã rà soát **tất cả** liên kết, hình ảnh, biểu mẫu, stylesheet, script và fragment chịu ảnh hưởng.

Ví dụ hợp lý khi toàn bộ liên kết tương đối thật sự đặt dưới `/tai-lieu/html/`:

```html
<head>
  <meta charset="utf-8">
  <base href="https://hoc.example/tai-lieu/html/">
  <title>Giới thiệu HTML</title>
</head>
<body>
  <a href="cu-phap.html">Cú pháp</a>
  <img src="images/so-do.svg" alt="Sơ đồ cú pháp HTML">
</body>
```

Ngược lại, khi website có tài nguyên trên CDN nhưng điều hướng, biểu mẫu và fragment ở trang hiện tại, hãy **tránh đặt base sang miền CDN chỉ để tải ảnh hoặc CSS**. Viết URL cụ thể cho các tài nguyên ấy:

```html
<head>
  <meta charset="utf-8">
  <title>Khóa HTML</title>
  <link rel="stylesheet" href="https://static.example/assets/css/site.css">
</head>
<body>
  <a href="/khoa-html/bai-02.html">Bài tiếp theo</a>
  <img src="https://static.example/assets/images/logo.svg"
       alt="Logo khóa học">
  <form action="/dang-ky" method="post">
    <label for="email">Email</label>
    <input id="email" name="email" type="email" required>
    <button type="submit">Đăng ký</button>
  </form>
</body>
```

Không có `<base>`, đường dẫn `/khoa-html/bai-02.html` và `/dang-ky` tiếp tục dùng giao thức và miền của tài liệu. Ảnh và CSS vẫn được tải từ địa chỉ `static.example` đã viết rõ ràng.

Lựa chọn còn phụ thuộc việc triển khai ứng dụng: khi chuyển website sang miền khác hoặc thư mục khác, base tuyệt đối có thể khiến liên kết tiếp tục trỏ về môi trường cũ. Cần kiểm tra URL cơ sở trong từng môi trường phát triển, thử nghiệm và sản xuất.

## 11. Khả năng truy cập, độ tin cậy và bảo mật

Một URL cơ sở sai có thể làm **cả trang cùng hỏng theo một kiểu**:

- Liên kết chuyển bài dẫn sang miền/thư mục không tồn tại, khiến người học mất khả năng điều hướng.
- Ảnh hoặc stylesheet tải lỗi; mô tả `alt` có ý nghĩa vẫn giúp người dùng hiểu phần ảnh, nhưng không thay thế việc sửa URL.
- Script không được tải đúng có thể khiến chức năng tương tác không hoạt động; những liên kết HTML chuẩn vẫn nên điều hướng được khi JavaScript lỗi.
- Biểu mẫu có `action` tương đối có thể gửi đến máy chủ không mong muốn, gây rủi ro nghiêm trọng với dữ liệu người dùng.
- Liên kết `#fragment` không còn đưa tới đúng heading, gây khó khăn cho người dùng bàn phím, trình đọc màn hình và mục lục nội trang.

Vì vậy, khi dùng `<base href>`:

1. Kiểm soát nguồn sinh giá trị `href`; không chèn URL cơ sở từ dữ liệu không đáng tin.
2. Kiểm tra riêng các liên kết chính, `form action`, liên kết fragment và tài nguyên được tải.
3. Ưu tiên các nhãn liên kết mô tả rõ mục đích và mô tả ảnh `alt` đúng nội dung.
4. Nếu áp dụng Content Security Policy (CSP), có thể dùng chỉ thị `base-uri 'self'` để hạn chế URL cơ sở về cùng origin, hoặc `base-uri 'none'` để không cho phép đặt URL cơ sở qua `<base href>`. Chỉ thị này giúp hạn chế rủi ro do phần tử base không mong muốn, nhưng không thay thế việc kiểm tra các URL khác.

Không nên dựa vào `<base>` để sửa một website mà cấu trúc URL còn thiếu nhất quán. Trước tiên cần xác định URL đích thực tế của từng loại tài nguyên và luồng điều hướng.

## 12. Lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân có thể gặp | Hướng xử lý |
| --- | --- | --- |
| `bai-02.html` dẫn về gốc miền thay vì thư mục khóa học | `<base href>` thiếu dấu `/` ở cuối. | Dùng URL cơ sở có dấu `/` khi muốn mốc là thư mục. |
| `/tro-giup/` dẫn sang tên miền CDN | `<base href>` trỏ sang CDN và root-relative lấy origin từ base. | Dùng URL tuyệt đối đúng miền cho tài nguyên CDN hoặc bỏ base. |
| Mục lục `href="#phan-2"` chuyển sang URL khác | Fragment được phân giải dựa trên base mới. | Tránh base hoặc liên kết trực tiếp tới URL của trang kèm fragment. |
| Tệp CSS, JS, ảnh báo lỗi 404 | URL tương đối đã bị thay đổi khi phân giải. | Kiểm tra giá trị `document.baseURI` và URL yêu cầu thực tế trong Network. |
| Biểu mẫu gửi dữ liệu sai đích | `form action` tương đối chịu ảnh hưởng của base. | Ghi đích gửi chính xác và rà soát base trước khi triển khai. |
| Mọi liên kết mở tab mới | Có `<base target="_blank">`. | Bỏ target mặc định, đặt `target` trên liên kết thật sự cần. |
| Thêm `<base>` nhưng script/ảnh cũ vẫn được tải từ URL trước | Các tài nguyên có thể đã được yêu cầu trước khi base được áp dụng. | Đặt base sớm trong `<head>`; kiểm tra thứ tự phân tích và Network. |

## 13. Thực hành: dự đoán URL trước khi thử trên trình duyệt

Giả sử tài liệu hiện tại có URL:

```text
https://learn.example/courses/html/lesson.html
```

Trong `<head>` có:

```html
<base href="https://learn.example/materials/html/" target="_self">
```

Và nội dung:

```html
<main>
  <a id="next" href="next.html">Bài kế tiếp</a>
  <a id="home" href="/courses/">Danh sách khóa</a>
  <a id="topic" href="#examples">Đến ví dụ</a>

  <img src="images/dom.svg" alt="Sơ đồ cây DOM">

  <form action="../submit" method="post">
    <label for="full-name">Họ tên</label>
    <input id="full-name" name="full-name" required>
    <button type="submit">Gửi</button>
  </form>

  <h2 id="examples">Ví dụ</h2>
</main>
```

Hãy trả lời trước khi xem đáp án:

1. `document.baseURI` nhận giá trị gì? `location.href` có thay đổi khi chỉ thêm base không?
2. Xác định URL cuối cùng của `next`, `home`, `topic`, ảnh và `action` của form.
3. Liên kết “Đến ví dụ” có chắc cuộn trong tài liệu `lesson.html` không? Vì sao?
4. Nếu thay `href` của `<base>` bằng `https://learn.example/materials/html` (không có dấu `/` cuối), `next.html` sẽ trỏ đi đâu?
5. Muốn ảnh lấy từ `https://static.example/assets/dom.svg` mà các liên kết vẫn theo tài liệu hiện tại, nên viết mã như thế nào để tránh tác dụng phụ toàn trang?

### Đáp án tự đối chiếu

| Thành phần | Kết quả |
| --- | --- |
| `document.baseURI` | `https://learn.example/materials/html/` |
| `location.href` | Vẫn là `https://learn.example/courses/html/lesson.html` |
| `next` | `https://learn.example/materials/html/next.html` |
| `home` | `https://learn.example/courses/` |
| `topic` | `https://learn.example/materials/html/#examples` |
| Ảnh `images/dom.svg` | `https://learn.example/materials/html/images/dom.svg` |
| Form `../submit` | `https://learn.example/materials/submit` |

Liên kết `#examples` ở đây trỏ đến URL `/materials/html/#examples`, **không bảo đảm cuộn** đến heading trong `/courses/html/lesson.html`. Khi thiếu dấu `/` cuối trong base `https://learn.example/materials/html`, đường dẫn `next.html` được phân giải thành `https://learn.example/materials/next.html`.

Với yêu cầu chỉ tải ảnh từ miền tĩnh, có thể **bỏ `<base>`** và viết rõ URL ảnh:

```html
<img src="https://static.example/assets/dom.svg" alt="Sơ đồ cây DOM">
```

Các liên kết còn lại sẽ dùng URL tài liệu làm base mặc định, tránh tác dụng phụ trên những URL không liên quan.

## 14. Checklist khi kiểm tra trên trình duyệt

- Xác định **URL tài liệu thực tế** trên thanh địa chỉ.
- Đọc khai báo `<base>` trong `<head>`, kiểm tra dấu `/` cuối và chỉ giữ khai báo cần thiết.
- Chạy `document.baseURI` trong Console để biết base đã được trình duyệt áp dụng.
- So sánh `getAttribute("href")` với thuộc tính `href` của liên kết để nhìn thấy giá trị viết trong HTML và URL đã phân giải.
- Dùng bảng Network trong Developer Tools để kiểm tra miền, thư mục và mã trạng thái của CSS, script, hình ảnh.
- Nhấp các liên kết bài học, fragment và thử biểu mẫu bằng dữ liệu giả phù hợp trên môi trường kiểm thử; xác nhận đích chính xác trước khi gửi dữ liệu thực.
- Thử trang khi ảnh/script không tải được: liên kết HTML vẫn phải dễ nhận diện, mô tả ảnh phải có ý nghĩa và cấu trúc nội dung vẫn đọc được.
- Kiểm tra các môi trường khác nhau nếu website được triển khai dưới nhiều miền hoặc đường dẫn gốc.

**Ghi nhớ:** `<base href>` thay đổi **mốc phân giải URL tương đối của toàn bộ tài liệu HTML**, kể cả liên kết, fragment, tài nguyên và đích gửi biểu mẫu. `<base target>` đặt **nơi điều hướng mặc định**. Hãy dùng phần tử này khi thực sự cần một URL cơ sở chung và đã kiểm tra tác động trên tất cả thành phần liên quan; nếu chỉ muốn thay URL của một vài tài nguyên, việc viết URL chính xác trực tiếp trên các phần tử đó thường dễ kiểm soát hơn.
