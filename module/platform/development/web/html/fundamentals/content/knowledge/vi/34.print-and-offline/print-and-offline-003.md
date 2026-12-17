# Mở gói tài liệu ngoại tuyến và so sánh URL file với địa chỉ trên máy chủ cục bộ

Bạn tải một gói bài học HTML về máy, giải nén và nhấp đúp vào `index.html`. Trang hiện tiêu đề, đoạn văn, ảnh và vài liên kết. Nhưng khi mở bài tập dùng `fetch("./data/lessons.json")`, trình duyệt báo lỗi; một JavaScript module cũng không chạy. Sau đó bạn mở **chính thư mục đó** qua địa chỉ `http://127.0.0.1:8000/` và các tính năng lại hoạt động.

Hiện tượng này **không phải ngẫu nhiên** và không có nghĩa bạn cần kết nối Internet. Bạn đang so sánh **hai cách truy cập tài liệu khác nhau**:

- **Mở tệp trực tiếp:** `file:///.../index.html` — trình duyệt đọc tệp trên hệ thống tệp.
- **Truy cập máy chủ HTTP cục bộ:** `http://127.0.0.1:8000/index.html` — trình duyệt gửi HTTP request đến một tiến trình đang chạy trên máy bạn.

Cùng một tệp HTML có thể tạo DOM tương tự, nhưng **URL nền, origin, cách giải quyết đường dẫn, phản hồi HTTP, quy tắc truy cập tài nguyên và các API có thể dùng** không giống nhau. Một số ứng dụng chỉ cần HTML, CSS và ảnh thì mở qua `file:` vẫn hoạt động; các ứng dụng cần module, `fetch()`, service worker hoặc route HTTP thường phải được phục vụ bằng server phù hợp.

**Mục tiêu của bài:** biết mở một gói tài liệu ngoại tuyến đúng cách, dự đoán đường dẫn được giải quyết tới đâu, thiết lập một server thử nghiệm chỉ nghe trên máy cục bộ, so sánh kết quả bằng DevTools và chọn kiến trúc giúp tài liệu vẫn đọc được khi chậm mạng hoặc lỗi tài nguyên.

Bài thuộc chương **In và đọc ngoại tuyến** của mô-đun **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách browser parse HTML, tạo DOM và tải tài nguyên.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **gói tệp dùng ngoại tuyến**, **tài liệu mở bằng `file:`**, **website phục vụ qua HTTP cục bộ** và **PWA có cache ngoại tuyến**.
2. Mở đúng tệp khởi đầu `index.html` sau khi giải nén gói bài học, giữ nguyên cấu trúc thư mục.
3. Đọc và diễn giải `file:///C:/.../index.html`, `file:///home/.../index.html` và `http://127.0.0.1:8000/index.html`.
4. Giải thích **scheme, host, port, path, query và fragment** trong URL.
5. Dự đoán kết quả của `./assets/style.css`, `../index.html` và `/assets/style.css` dưới `file:` so với HTTP.
6. Sử dụng `document.URL`, `location.href`, `document.baseURI` và `new URL(relative, base)` để kiểm tra đường dẫn.
7. Hiểu tại sao **origin của `file:` có thể là opaque**, còn HTTP origin được xác định bằng scheme/host/port.
8. Mô tả giới hạn của `fetch()`, CORS, JavaScript modules, web storage và service worker trong bối cảnh mở tệp trực tiếp.
9. Khởi động một HTTP server phát tệp tĩnh **trên loopback** để kiểm tra trang mà không cần triển khai lên Internet.
10. Phân biệt **máy chủ HTTP cục bộ chạy khi offline** với **trang đã có bộ nhớ đệm để hoạt động khi không còn server**.
11. Dùng DevTools Network/Console/Elements để điều tra CSS, ảnh, JS, JSON và đường dẫn lỗi.
12. Thiết kế tài liệu có đường dẫn tương đối ổn định, nội dung HTML ngữ nghĩa, liên kết thật và bản in/đọc cơ bản khi tài nguyên phụ gặp sự cố.
13. Thực hiện bài tập so sánh hai cách mở **cùng một gói tài liệu**, có kiểm tra và đáp án.

## 2. Năm khái niệm cần tách bạch

| Khái niệm | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| **Gói ngoại tuyến** | Bộ tệp HTML/CSS/JS/ảnh/dữ liệu được phân phối để lưu cục bộ | Không tự bảo đảm mọi web API hoạt động với `file:` |
| **Mở trực tiếp qua `file:`** | Browser đọc tệp từ ổ đĩa | Không có server HTTP cùng origin chỉ vì các tệp ở cùng folder |
| **Máy chủ cục bộ** | Tiến trình HTTP phục vụ thư mục trên `localhost`/`127.0.0.1` | Không có nghĩa nội dung đã được cache khi tiến trình tắt |
| **Hoạt động không cần Internet** | Tài nguyên nằm trên máy, không phụ thuộc mạng ngoài | Có thể **vẫn cần tiến trình server cục bộ** đang chạy |
| **Offline web app/PWA** | Ứng dụng được thiết kế lưu tài nguyên và phản hồi khi mất kết nối, thường với service worker/cache | Không hình thành chỉ bằng cách giải nén ZIP hoặc thêm `manifest` |

**Offline** là một mô tả năng lực sử dụng, không phải một giao thức truyền tải. Một sách HTML tĩnh có thể đọc qua `file:` khi không có Internet, một server trên loopback cũng có thể phục vụ tài liệu mà không có Internet; nhưng việc server ấy tắt thì URL HTTP cục bộ có thể không còn truy cập được.

### Bốn tình huống dễ nhầm

```text
A. index.html mở bằng file:///...
   → có thể đọc HTML/CSS/ảnh tĩnh ngoại tuyến

B. index.html phục vụ qua http://127.0.0.1:8000/
   → cần server cục bộ đang chạy
   → KHÔNG bắt buộc có Internet nếu toàn bộ asset tại máy

C. Trang website HTTPS đã được service worker cache
   → có thể hoạt động offline theo chiến lược cache cụ thể

D. Trang website HTTPS chỉ từng mở một lần
   → KHÔNG mặc định có chế độ đọc offline đáng tin cậy
```

Đừng đồng nhất khả năng **trình duyệt hiện được trang từ cache trong một lần thử** với bảo đảm phân phối ngoại tuyến chính thức.

## 3. Gói tài liệu mẫu và cây thư mục

Trong bài, dùng một **gói giả định** có tên `web-html-offline.zip`. Hãy tưởng tượng sau khi giải nén nó có cấu trúc:

```text
web-html-offline/
├── index.html
├── lessons/
│   ├── introduction.html
│   └── forms.html
├── assets/
│   ├── style.css
│   ├── app.js
│   └── banner.webp
└── data/
    └── lessons.json
```

Không có tệp thực nào được cấp kèm bài học này; đường dẫn và tên file ở đây là **ví dụ để tự thực hành**.

Tập tin `index.html` là **entry point**: trang người học mở đầu tiên. Folder `lessons` chứa các bài; `assets` có tài nguyên trình bày và tăng cường giao diện; `data` chứa JSON.

### Vì sao phải giữ nguyên cấu trúc?

```html
<link rel="stylesheet" href="./assets/style.css">
<img src="./assets/banner.webp" alt="Sơ đồ chương trình học">
<a href="./lessons/introduction.html">Mở bài giới thiệu</a>
```

Các URL tương đối ở trên được giải quyết dựa trên địa chỉ hiện tại hoặc base URL. Nếu bạn chuyển `index.html` ra ngoài folder mà không chuyển `assets` và `lessons` đúng vị trí, tài nguyên có thể không tìm thấy.

**Đổi vị trí tệp không tương đương đổi đường dẫn trong HTML.** Trước khi chỉnh sửa code, hãy xác minh tệp đã được giải nén đúng cấu trúc.

## 4. Giải nén đúng: không mở trang trong cửa sổ xem trước ZIP

Một quy trình an toàn:

1. Tải gói từ nguồn bạn tin cậy, xác minh tên, phiên bản, nguồn tải và chữ ký/hash **nếu nhà phát hành cung cấp**.
2. Dùng chức năng **Extract/Extract All/Giải nén** của công cụ tin cậy.
3. Chọn một thư mục riêng có thể đọc/ghi; ví dụ `C:\HocWeb\web-html-offline\` trên Windows hoặc `~/HocWeb/web-html-offline/` trên macOS/Linux.
4. Đợi giải nén xong, đừng chỉ mở một tệp HTML nằm trong giao diện duyệt ZIP.
5. Mở folder đã giải nén và xác minh có `index.html` cùng các thư mục phụ.
6. **Không đổi tên/thứ bậc thư mục** trước khi thử.
7. Chỉ mở HTML nếu bạn tin cậy nguồn: tài liệu cục bộ vẫn có thể chứa JavaScript, URL bên ngoài hoặc form.
8. Để phát hành gói thật, tác giả nên cung cấp README ngắn về entry point, các phụ thuộc, cách chạy offline và những gì không dùng được với `file:`.

### Bẫy thư mục lồng hai tầng

Sau khi giải nén, đôi khi thấy:

```text
Downloads/
└── web-html-offline/
    └── web-html-offline/
        ├── index.html
        ├── assets/
        └── lessons/
```

Nếu chạy server ở folder **bên ngoài** nhưng truy cập `http://127.0.0.1:8000/`, có thể bạn chỉ thấy danh sách thư mục thay vì trang bài học. Cần chạy server ở folder chứa `index.html`, hoặc truy cập đúng đoạn path.

### An toàn khi giải nén

Không chạy các tệp thực thi lạ đi kèm gói. Với chương trình tự giải nén/custom unzip, cần chống **path traversal/Zip Slip**, entry bất thường và symlink vượt folder mục tiêu; công cụ giải nén có hỗ trợ bảo vệ sẽ giảm rủi ro. Đừng nhận gói HTML không tin cậy rồi chạy nó trên máy chứa dữ liệu nhạy cảm chỉ vì tệp có phần mở rộng `.html`.

## 5. Mở trang qua `file:` — điều gì xảy ra?

Giả sử trên Windows, trang ở:

```text
C:\HocWeb\web-html-offline\index.html
```

Khi nhấp đúp, thanh địa chỉ có thể hiển thị:

```text
file:///C:/HocWeb/web-html-offline/index.html
```

Trên môi trường Unix-like, ví dụ:

```text
file:///home/nguoi-hoc/HocWeb/web-html-offline/index.html
```

Trình duyệt đang truy cập **file URL**. Không có `http://` hoặc `https://` trong địa chỉ này. Mô hình thông thường là browser đọc byte của tệp từ hệ thống tệp, xác định loại nội dung bằng cơ chế liên quan, rồi dùng parser phù hợp với tài liệu HTML.

### Trang tĩnh có thể hoạt động ngay

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tài liệu HTML ngoại tuyến</title>
  <link rel="stylesheet" href="./assets/style.css">
</head>
<body>
  <main>
    <h1>Học HTML không cần Internet</h1>
    <p>Đây là nội dung nằm trực tiếp trong tệp HTML.</p>
    <img src="./assets/banner.webp"
         width="640" height="360"
         alt="Lộ trình học HTML">
    <a href="./lessons/introduction.html">Mở bài giới thiệu</a>
  </main>
</body>
</html>
```

Nội dung văn bản, link và ảnh có đường dẫn phù hợp thường hiển thị được khi tài nguyên nằm cạnh tệp theo đúng vị trí. **Nhưng không suy rộng thành mọi script, API hoặc cơ chế lưu trữ đều vận hành giống HTTP.**

## 6. Cấu trúc URL: scheme, host, port, path, query, fragment

So sánh hai URL ví dụ:

```text
file:///C:/HocWeb/web-html-offline/index.html
http://127.0.0.1:8000/index.html
```

Phân tích:

| Thành phần | `file:` | `http:` |
| --- | --- | --- |
| **Scheme** | `file` | `http` |
| **Host** | Thường rỗng với đường dẫn tệp cục bộ | `127.0.0.1` |
| **Port** | Không có port HTTP | `8000` |
| **Path** | `/C:/HocWeb/web-html-offline/index.html` | `/index.html` |
| **Query** | Có thể có, như `?mode=read` | Có thể có, như `?mode=read` |
| **Fragment** | Có thể có, như `#chuong-2` | Có thể có, như `#chuong-2` |
| **Nguồn tệp** | Trình duyệt truy cập filesystem | HTTP server ánh xạ URL tới folder |

Đường dẫn filesystem `C:\...` **không phải** URL theo cách browser ghi trong thanh địa chỉ. URL thường dùng dấu `/`, có scheme `file:` và các ký tự đặc biệt được mã hóa nếu cần.

### Tránh nhầm dấu `#` và `?`

```html
<a href="./lessons/forms.html#vi-du">Đi tới phần ví dụ</a>
<a href="./lessons/forms.html?mode=print">Mở với query minh họa</a>
```

- `#vi-du` là **fragment**; trình duyệt thường dùng nó để điều hướng tới ID trong tài liệu; fragment không phải tên tệp khác.
- `?mode=print` là **query**, không mặc nhiên làm trang in khác. Nếu HTML/JS/server không có logic xử lý, query đó có thể không thay giao diện.

Ở `file:` và HTTP, các thành phần URL vẫn có ý nghĩa URL, nhưng **không có backend** ở chế độ file để xử lý query như một request động của server.

## 7. `localhost`, `127.0.0.1` và cổng `8000` có nghĩa gì?

`127.0.0.1` là một địa chỉ **IPv4 loopback**: kết nối hướng về chính máy đang chạy browser. Tên `localhost` cũng thường được hệ thống phân giải về địa chỉ loopback thích hợp.

```text
http://127.0.0.1:8000/
http://localhost:8000/
```

Hai địa chỉ có thể trỏ tới **cùng một dịch vụ cục bộ**, nhưng chúng **không phải cùng origin** trong mô hình same-origin của browser, vì host trong URL khác nhau.

Đối với HTTP URL, **origin** thường được xác định bằng bộ ba:

```text
scheme + host + port
```

Vì vậy:

| URL A | URL B | Cùng origin? |
| --- | --- | --- |
| `http://127.0.0.1:8000/a` | `http://127.0.0.1:8000/b` | Có |
| `http://127.0.0.1:8000/` | `http://127.0.0.1:9000/` | **Không**: khác port |
| `http://localhost:8000/` | `http://127.0.0.1:8000/` | **Không**: khác host |
| `http://localhost:8000/` | `https://localhost:8000/` | **Không**: khác scheme |
| `http://localhost:8000/ch1` | `http://localhost:8000/ch2` | Có |

**Cùng máy, cùng folder hoặc cùng cổng không tự đồng nghĩa cùng origin.** Origin ảnh hưởng tới `fetch()`, storage và các cơ chế bảo mật web.

## 8. Dùng HTTP server cục bộ không phải “đăng trang lên Internet”

Một static local server đơn giản nhận request như:

```http
GET /index.html HTTP/1.1
Host: 127.0.0.1:8000
```

Nó có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html
```

cùng nội dung của `index.html`. Các request sau có thể lấy `/assets/style.css`, `/assets/app.js` và `/data/lessons.json`.

**Không cần kết nối Internet nếu toàn bộ tệp nằm trên máy và không dùng tài nguyên/API ngoài.** Tuy nhiên, **tiến trình HTTP server phải còn chạy** để xử lý những request mới.

### Ví dụ minh họa bằng Python có sẵn trên máy

Mở terminal **tại folder chứa `index.html`**. Nếu đã cài Python 3 và lệnh `python` hoạt động:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

Trình duyệt mở:

```text
http://127.0.0.1:8000/
```

Đây là **lệnh hướng dẫn để người học tự chạy trên máy**, không phải lệnh đã được thực thi trong quá trình biên soạn tài liệu. Nếu hệ thống chỉ có `python3` hoặc `py -3`, dùng cách gọi Python 3 tương ứng theo môi trường.

Để dừng: quay về terminal đang chạy server và nhấn **Ctrl+C**.

### Vì sao phải đặt `--bind 127.0.0.1`?

Lệnh `http.server` nếu không chỉ định địa chỉ bind có thể lắng nghe trên nhiều interface mạng. `--bind 127.0.0.1` giới hạn server ở **IPv4 loopback**, giảm khả năng thiết bị khác trong mạng truy cập được dịch vụ thử nghiệm.

**Lưu ý bảo mật:** `python -m http.server` là server phát tệp cơ bản phục vụ học tập, **không thích hợp cho production**. Chỉ chạy trong một folder chứa tài liệu bạn cho phép truy cập; không chạy ở thư mục chứa mật khẩu, mã nguồn bí mật hay tệp riêng tư. Nếu URL `localhost` không kết nối được do cấu hình IPv6/IPv4, thử chính xác `127.0.0.1` theo tham số bind.

## 9. Chọn đúng thư mục làm document root

HTTP server ánh xạ URL path tới các tệp theo **document root** mà nó phục vụ.

Giả sử thư mục làm việc:

```text
C:\HocWeb\web-html-offline\
├── index.html
├── assets\
└── lessons\
```

Nếu chạy server **tại thư mục đó**, đường dẫn:

```text
http://127.0.0.1:8000/index.html
http://127.0.0.1:8000/assets/style.css
http://127.0.0.1:8000/lessons/forms.html
```

có thể ánh xạ đúng.

Nếu lại chạy server **tại `C:\HocWeb\`**, lúc này:

```text
http://127.0.0.1:8000/web-html-offline/index.html
```

mới trỏ tới entry point mong muốn. URL `/assets/style.css` sẽ trỏ tới folder khác với dự kiến nếu server root là `C:\HocWeb\`.

### Quy tắc kiểm tra

1. Kiểm tra thư mục hiện tại trong terminal.
2. Mở `http://127.0.0.1:8000/index.html`.
3. Nếu 404, kiểm tra file `index.html` có ngay dưới document root không.
4. Kiểm tra Network xem URL thực tế browser yêu cầu.
5. Tránh đổi toàn bộ đường dẫn HTML khi vấn đề chỉ là **server chạy sai folder**.

## 10. URL tương đối: cùng biểu thức, kết quả khác nền

Một tài liệu tại:

```text
file:///C:/HocWeb/web-html-offline/index.html
```

và tài liệu cùng tên qua server:

```text
http://127.0.0.1:8000/index.html
```

đều có thể chứa:

```html
<link rel="stylesheet" href="./assets/style.css">
<a href="./lessons/forms.html">Bài về biểu mẫu</a>
```

Kết quả giải quyết tham chiếu `./assets/style.css`:

```text
Nền file:
file:///C:/HocWeb/web-html-offline/assets/style.css

Nền HTTP:
http://127.0.0.1:8000/assets/style.css
```

Vì cấu trúc folder được giữ lại và server root chọn đúng, cả hai có thể tìm thấy stylesheet.

**Đây là lý do URL tương đối thường phù hợp cho gói tài liệu di động:** bạn có thể chuyển cả folder sang vị trí khác mà không nhất thiết phải sửa tham chiếu nội bộ.

### Điều kiện quan trọng

Tham chiếu tương đối được giải quyết theo **base URL của tài liệu**, không đơn giản theo “folder nào người dùng đang xem trong File Explorer”. Nếu có `<base href="...">` hoặc script thay URL, hành vi có thể khác; xem phần tiếp theo.

## 11. Root-relative path: dấu `/` mở đầu là một bẫy trong gói offline

So sánh:

```html
<!-- Document-relative -->
<link rel="stylesheet" href="./assets/style.css">

<!-- Root-relative -->
<link rel="stylesheet" href="/assets/style.css">
```

Với URL nền HTTP:

```text
http://127.0.0.1:8000/index.html
```

thì `/assets/style.css` trở thành:

```text
http://127.0.0.1:8000/assets/style.css
```

**Dấu `/` đưa path về gốc của origin HTTP**, không có nghĩa “folder chứa `index.html`”.

Với URL nền `file:`, dấu `/` được giải quyết theo quy tắc file URL/root đường dẫn cục bộ, **không tự trỏ vào folder gói**. Trên Unix-like nó có thể trỏ tới:

```text
file:///assets/style.css
```

và trên Windows, kết quả có thể là root của ổ đĩa liên quan thay vì `C:/HocWeb/web-html-offline/assets`.

**Kết luận:** `/assets/style.css` tiện trong website HTTP đặt ở origin root, nhưng **không phải đường dẫn di động** cho gói HTML mở trực tiếp trong bất kỳ folder nào.

### Tương tự với link điều hướng

```html
<a href="/lessons/forms.html">Biểu mẫu</a>
```

Nếu đang ở `file:///C:/HocWeb/web-html-offline/index.html`, link đó **không có nghĩa** `file:///C:/HocWeb/web-html-offline/lessons/forms.html`. Với gói offline, ưu tiên:

```html
<a href="./lessons/forms.html">Biểu mẫu</a>
```

khi cấu trúc folder cho phép.

## 12. `./`, `../`, tên tệp và vị trí tài liệu con

Từ `lessons/forms.html`, nếu muốn quay về trang chủ:

```html
<a href="../index.html">Trở về thư viện</a>
```

Muốn dùng CSS ở folder `assets` cùng cấp với `lessons`:

```html
<link rel="stylesheet" href="../assets/style.css">
```

Sơ đồ:

```text
web-html-offline/
├── index.html
├── assets/
│   └── style.css
└── lessons/
    └── forms.html   ← từ đây:
                       ../index.html
                       ../assets/style.css
```

Không viết `./assets/style.css` bên trong `lessons/forms.html` nếu không có folder `lessons/assets`.

### Tránh đếm `../` theo cảm tính

Đường dẫn phụ thuộc **vị trí của tài liệu hiện tại**. Nếu gói có bài học lồng thêm tầng:

```text
lessons/forms/validation.html
```

đường trở về thư mục gốc phải là:

```html
<a href="../../index.html">Trang chủ</a>
```

Tốt nhất kiểm tra bằng phép giải URL (bên dưới) hoặc ngay từ sơ đồ folder.

## 13. `document.baseURI` và phần tử `<base>`

Mặc định, URL tương đối được giải quyết dựa vào URL của tài liệu hiện hành. Nhưng phần tử `base` trong `head` có thể **thay đổi URL nền** dùng cho những tham chiếu tương đối.

```html
<head>
  <base href="https://docs.example.org/">
  <link rel="stylesheet" href="./assets/style.css">
</head>
```

Dù HTML được mở từ file cục bộ, stylesheet sẽ được giải về domain HTTPS đã khai báo. Điều này làm gói “offline” **phụ thuộc mạng** nếu tài nguyên không có bản cục bộ.

Một đoạn kiểm tra:

```js
console.log("Địa chỉ tài liệu:", document.URL);
console.log("Base URL:", document.baseURI);
console.log("Đích CSS:", new URL("./assets/style.css", document.baseURI).href);
```

**`<base>` có thể ảnh hưởng cả link fragment tương đối như `href="#muc-1"`**, vì URL được giải theo base thay vì mặc nhiên theo tài liệu hiện tại. Do đó không nên thêm `<base>` chỉ để sửa tạm một đường dẫn hỏng.

### Đừng nhầm `<base>` với việc đổi origin của trang

`<base href="...">` thay **cách giải quyết URL tương đối**, không thay origin thực sự của `document`, không cấp thêm quyền cross-origin và không biến `file:` thành trang HTTP cùng origin.

## 14. Dùng `new URL()` để dự đoán đường dẫn thay vì đoán

`new URL(relative, base)` giải quyết URL theo quy tắc URL Standard, có ích khi kiểm thử mà chưa cần tải tài nguyên.

```js
const fromFile =
  "file:///C:/HocWeb/web-html-offline/index.html";

const fromHttp =
  "http://127.0.0.1:8000/index.html";

const references = [
  "./assets/style.css",
  "./lessons/forms.html",
  "../index.html",
  "/assets/style.css",
  "#gioi-thieu"
];

for (const ref of references) {
  console.log(ref, {
    file: new URL(ref, fromFile).href,
    http: new URL(ref, fromHttp).href
  });
}
```

Bài thử không cần tạo request, nên bạn có thể chạy nó trong Console của một trang có quyền dùng DevTools. URL `C:/HocWeb/...` chỉ minh họa một đường dẫn Windows; đổi thành đường dẫn thật khi cần.

### Tại sao cách này chính xác hơn nhìn chuỗi?

- Tự tính `./` và `../`.
- Biết dấu `/` trỏ tới root của URL nền, không phải root gói.
- Không vô tình nối URL bằng dấu gạch chéo sai.
- Có thể phân biệt `#fragment` và `?query`.
- Phát hiện việc `baseURI` không giống `location.href` khi trang có `base`.

**Giới hạn:** một URL giải đúng cú pháp **không đảm bảo tệp tồn tại, server trả 200 hoặc trình duyệt cho phép fetch**. URL resolution và resource access là hai bước khác nhau.

## 15. Dấu cách, Unicode và percent-encoding trong URL

Tên folder có thể chứa dấu cách hoặc tiếng Việt:

```text
C:\Tài liệu học\HTML cơ bản\index.html
```

Thanh địa chỉ có thể hiện các ký tự dưới dạng mã hóa percent, ví dụ `%20` cho dấu cách và các byte UTF-8 encoded cho ký tự Unicode.

**Không tự biến đường dẫn filesystem thành URL bằng cách cộng chuỗi `"file://" + path`**. Trên Windows, dấu `\`, ký tự ổ đĩa và khoảng trắng phải được xử lý theo URL Standard.

### Với tài liệu được đóng gói

Để giảm khác biệt giữa hệ điều hành và công cụ nén, có thể đặt tên file không dấu/không khoảng trắng:

```text
web-html-offline/
assets/style.css
lessons/forms.html
```

Đây là gợi ý **tính tương thích**, không có nghĩa URL không hỗ trợ Unicode. HTML hiển thị tiếng Việt vẫn dùng UTF-8 và `lang="vi"` bình thường.

### Cẩn trọng với chữ hoa/thường

Tên `Style.css` và `style.css` có thể được filesystem phân biệt hoặc không, tùy nền tảng/cấu hình. Một gói chạy trên Windows nhưng lỗi trên Linux vì sai chữ hoa/thường là tình huống phổ biến. Hãy kiểm tra tên thật, giữ cách viết nhất quán và đừng chỉ dựa vào môi trường phát triển.

## 16. Vì sao ảnh/CSS có thể hiện mà `fetch()` JSON bị lỗi ở `file:`?

Một ví dụ HTML:

```html
<link rel="stylesheet" href="./assets/style.css">
<img src="./assets/banner.webp"
     width="640" height="360"
     alt="Lộ trình bài học">

<script>
  fetch("./data/lessons.json")
    .then((response) => response.json())
    .then(console.log)
    .catch(console.error);
</script>
```

Khi mở trực tiếp bằng `file:`, stylesheet và ảnh cục bộ **có thể** hiện, nhưng request `fetch()` tới `file:///.../data/lessons.json` **thường bị chặn hoặc thất bại** do cơ chế origin/CORS và scheme được phép của web APIs.

Không nên hỏi “các file cùng folder thì tại sao fetch không đọc được?” theo giả định **cùng folder = cùng origin**. Với file URL, browser thường áp dụng **opaque origins** hoặc hành vi phụ thuộc triển khai để tránh các tệp tùy ý có thể đọc lẫn nhau.

### Không nhầm lỗi với việc tệp JSON không tồn tại

Tệp `data/lessons.json` có thể tồn tại hoàn toàn bình thường trên ổ đĩa. Lỗi nằm ở **quy tắc truy cập qua API**. DevTools Console có thể có thông báo CORS/origin/scheme không được hỗ trợ.

Khi phục vụ **cùng folder** qua HTTP:

```text
http://127.0.0.1:8000/data/lessons.json
```

và HTML ở `http://127.0.0.1:8000/index.html`, request là **same-origin HTTP** trong trường hợp này, nên `fetch()` thường có thể đọc JSON nếu server trả tệp đúng MIME/type và nội dung hợp lệ.

**CORS không phải cơ chế “bật quyền cho mọi URL”**: nó là một phần của kiểm soát truy cập web. Không tắt bảo mật trình duyệt để thử tài liệu không tin cậy.

## 17. Origin của `file:`: không phải “mọi tệp trên máy là một website”

Đối với HTTP, origin là bộ ba scheme/host/port. Với `file:`, URL Standard để một phần hành vi origin phụ thuộc browser; nhiều trình duyệt hiện đại coi file URLs có **opaque origins**.

Hệ quả:

- Hai tệp trong cùng folder **không được bảo đảm same-origin** theo nghĩa web security.
- `fetch()`, `XMLHttpRequest`, web fonts hoặc những yêu cầu CORS khác có thể thất bại.
- Cách báo lỗi có thể khác giữa browser/phiên bản.
- Một số navigation hoặc resource load vẫn hoạt động dù read access bằng JS bị hạn chế.
- Không nên thiết kế ứng dụng phụ thuộc quy tắc ngầm “file cùng folder có quyền đọc lẫn nhau”.

### Vì sao browser phải hạn chế?

Nếu bất kỳ HTML cục bộ nào cũng tự do đọc tệp khác trên máy, một tệp tải xuống không tin cậy có thể cố đọc dữ liệu không liên quan rồi gửi đi khi mạng sẵn có. Các giới hạn quanh `file:` nhằm giảm những lớp rủi ro này.

**Không đề nghị người học bật cờ tắt same-origin/CORS hoặc chạy browser ở chế độ không bảo mật**. Nếu cần thử ứng dụng web dùng HTTP APIs, chạy một server cục bộ giới hạn ở loopback.

## 18. JavaScript classic, module và JSON: cách mở có thể đổi kết quả

Một classic script đơn giản:

```html
<script src="./assets/app.js"></script>
```

có thể chạy khi mở `file:` nếu browser cho phép tệp đó và không có hạn chế khác. Nhưng:

```html
<script type="module" src="./assets/app.js"></script>
```

module scripts được tải với quy tắc fetch/CORS riêng; khi `src` là `file:`, nhiều trình duyệt **chặn module** hoặc các import liên quan. Module chạy ổn dưới same-origin HTTP **không chứng minh** nó phải chạy qua file URL.

### Khi nào nên dùng classic script cho gói trực tiếp?

Nếu mục tiêu thật sự là một gói **nhấp đúp HTML và đọc trực tiếp**, kiến trúc đơn giản như HTML tĩnh, CSS, ảnh và classic script không cần fetch có thể tương thích rộng hơn. Nhưng điều này **không cấp quyền** cho classic script đọc mọi tệp cục bộ. Nếu dữ liệu cần được tải bằng `fetch()` hoặc dùng module graph, hãy công bố rõ **yêu cầu mở qua local server**, hoặc thiết kế một định dạng offline khác.

### JSON không được “nạp như JS” tùy tiện

```json
{
  "title": "HTML căn bản",
  "lessons": ["Cấu trúc", "Biểu mẫu"]
}
```

Đây là JSON, không phải một thẻ `script` tự thực thi. Không biến dữ liệu JSON không tin cậy thành mã JavaScript chỉ để tránh lỗi `fetch` của file URL. Nếu cần nhúng dữ liệu ngoại tuyến trực tiếp, có thể cân nhắc **JSON inline được serialize an toàn theo ngữ cảnh** hoặc cấu trúc HTML tĩnh, không ghép raw data vào `script`.

## 19. Cùng một ví dụ `fetch()` dưới hai địa chỉ

Trong `index.html`:

```html
<p id="result">Danh sách bài học sẽ được tải nếu tính năng hỗ trợ.</p>

<script defer src="./assets/app.js"></script>
```

Trong `assets/app.js`:

```js
const output = document.querySelector("#result");

async function loadLessons() {
  try {
    const url = new URL("./data/lessons.json", document.baseURI);
    const response = await fetch(url);

    if (!response.ok) {
      throw new Error("HTTP status: " + response.status);
    }

    const data = await response.json();

    if (output) {
      output.textContent = data.lessons.join(", ");
    }
  } catch (error) {
    console.error("Không tải được dữ liệu:", error);

    if (output) {
      output.textContent =
        "Không tải được danh sách động. Bạn vẫn có thể đọc nội dung HTML.";
    }
  }
}

loadLessons();
```

Trong `data/lessons.json`:

```json
{
  "lessons": [
    "Cấu trúc tài liệu",
    "Biểu mẫu HTML",
    "Liên kết và điều hướng"
  ]
}
```

**Dự đoán:**

- Mở qua `file:`: `fetch` tới file URL thường không thành công trong browser hiện đại; thông báo dự phòng xuất hiện.
- Mở qua `http://127.0.0.1:8000/` với server đúng folder: request same-origin, dữ liệu có thể được đọc nếu MIME/nội dung/response hợp lệ.
- Nếu JSON lỗi cú pháp hoặc bị thiếu, **cả hai** cách có thể thất bại vì lý do khác, nên luôn đọc Console/Network.

**Ví dụ không có nghĩa `file:` luôn thất bại ở mọi browser với mọi API**; hành vi file origin có sự khác biệt triển khai. Hãy kiểm tra browser mục tiêu nhưng thiết kế không phụ thuộc vào quyền đọc tùy ý của file.

## 20. MIME type: HTTP có header, `file:` không phải phản hồi HTTP

Với HTTP, server trả `Content-Type` để mô tả dạng tài nguyên:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
```

Tương tự:

```http
Content-Type: text/css
```

```http
Content-Type: text/javascript
```

```http
Content-Type: application/json
```

Trình duyệt còn áp dụng các quy tắc kiểm tra MIME cụ thể tùy **request destination** và script type. Đặc biệt, JavaScript modules có **strict MIME type checking**. Nếu server trả nội dung HTML 404 hoặc một trang danh sách folder khi browser yêu cầu `.js`, module thường báo lỗi kiểu MIME dù URL nhìn qua có đuôi `.js`.

### Mở `file:` có gì khác?

Một file URL **không có HTTP response header** như `Content-Type: text/javascript`. Browser/hệ điều hành có thể nhận biết kiểu tệp bằng cơ chế riêng, nhưng không thể lấy sự tồn tại của extension làm tương đương một server gửi MIME đúng.

### Quy trình kiểm tra

1. Mở DevTools **Network**.
2. Chọn request JavaScript hoặc JSON.
3. Xem **Status**, **Response/Preview** và **Headers**.
4. Xác nhận URL thật, response có nội dung đúng loại.
5. Nếu module báo MIME, kiểm tra server có trả HTML fallback/404 thay vì JS không.
6. Không “sửa” bằng cách đổi JSON thành JavaScript thực thi khi yêu cầu chỉ là dữ liệu.

**Một URL chính xác về path vẫn chưa đủ**; response và chính sách truy cập phải đúng.

## 21. Web storage trên `file:` không có hợp đồng giống HTTP origin

Nhiều ứng dụng lưu tiến độ học bằng `localStorage`:

```js
localStorage.setItem("completed", "lesson-1");
```

Trên HTTP same-origin, dữ liệu storage gắn với origin phù hợp và còn chịu các giới hạn quyền riêng tư, quota, private browsing và chính sách browser. Các URL:

```text
http://127.0.0.1:8000/
http://localhost:8000/
http://127.0.0.1:9000/
```

**không phải cùng origin**, nên không nên kỳ vọng chúng chia sẻ một `localStorage`.

Với `file:`, hành vi storage **không được chuẩn hóa thành một contract ổn định cho mọi browser**. `localStorage` có thể bị từ chối, phân tách theo file hoặc thay đổi tùy phiên bản. API cũng có thể phát sinh `SecurityError` ở môi trường/nguồn không hợp lệ.

### Kiểm tra có xử lý lỗi

```js
function readProgress() {
  try {
    return localStorage.getItem("completed") || "";
  } catch (error) {
    console.warn("Storage không khả dụng:", error);
    return "";
  }
}

function saveProgress(id) {
  try {
    localStorage.setItem("completed", id);
    return true;
  } catch (error) {
    console.warn("Không lưu được tiến độ:", error);
    return false;
  }
}
```

**Không lấy đoạn mã này làm bảo đảm tiến độ được đồng bộ hoặc lưu vĩnh viễn.** Xóa dữ liệu trình duyệt, private mode hoặc đổi origin đều có thể làm trạng thái biến mất. Nếu tiến độ quan trọng, thiết kế cơ chế xuất/nhập hoặc lưu trên backend có quyền truy cập thích hợp.

## 22. `isSecureContext` và khái niệm “potentially trustworthy”

Một ngoại lệ kỹ thuật cần diễn đạt chính xác: một top-level `file:` document **có thể được browser xem là secure context**, dù nó vẫn gặp hạn chế ở origin, `fetch` hay service worker.

Trên nhiều browser hiện đại:

```js
console.log("Secure context?", window.isSecureContext);
```

Các URL có thể được coi là **potentially trustworthy** gồm HTTPS, loopback `http://localhost`/`http://127.0.0.1`, và trong mô hình secure contexts, cả `file:`.

**Không suy ngược:** `window.isSecureContext === true` **không có nghĩa**:

- Trang đang dùng HTTPS.
- Mọi tài nguyên có thể được đọc bằng `fetch()`.
- Tất cả web APIs đều có mặt.
- `file:` trở thành origin HTTP.
- Service worker có thể được đăng ký từ file URL.
- Tài liệu không thể chứa JavaScript nguy hiểm.

Secure context là **một điều kiện** của nhiều API, không phải giấy phép bỏ qua những ràng buộc về scheme, origin, MIME, sandbox hoặc quyền người dùng.

### Vì sao `localhost` được đối xử đặc biệt?

Để hỗ trợ phát triển cục bộ, `http://localhost` và loopback tương ứng thường được coi là potentially trustworthy, dù scheme là HTTP. Điều này **không biến HTTP công khai trên mạng thành an toàn**. Các ngoại lệ phát triển không nên được hiểu là khuyến nghị dùng HTTP không mã hóa trên Internet.

## 23. Service worker không phải cách làm cho `file:` hoạt động như một website

**Service worker** là một worker do ứng dụng web đăng ký, có thể tham gia xử lý request trong một **origin và scope** nhất định, hỗ trợ các chiến lược cache/offline.

Ví dụ đăng ký trên một trang HTTP loopback:

```js
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./sw.js")
    .then((registration) => {
      console.log("Service worker scope:", registration.scope);
    })
    .catch((error) => {
      console.error("Không đăng ký được:", error);
    });
}
```

Nhưng điều kiện của service worker **không chỉ là một secure context**:

- Trang và service worker script phải sử dụng **scheme và origin được cho phép**.
- Service worker được gắn với **origin/scope**; không đơn giản xử lý file URLs tùy ý.
- Script phải tải thành công và có MIME đúng.
- Browser và chính sách người dùng phải hỗ trợ.
- Có quy tắc về scope mặc định (thường bắt đầu từ thư mục chứa `sw.js`).
- Một service worker mới thường **không kiểm soát chính trang tải đầu tiên ngay lập tức** nếu không có cơ chế thích hợp; phải thiết kế vòng đời.

**Không dùng `file:///.../index.html` để thử đăng ký service worker.** Dù `file:` có thể là potentially trustworthy trong một số khái niệm, service worker không được phép hoạt động như một origin website HTTP trên file URL.

### Lợi ích của HTTP cục bộ ở bước phát triển

`http://127.0.0.1:8000/` cung cấp môi trường HTTP loopback, có thể hỗ trợ thử service worker khi browser cho phép. Nhưng **chỉ khởi động HTTP server không tự tạo offline cache**. Ứng dụng cần có code worker/caching và cần thử vòng đời, cách update và lỗi mạng.

## 24. Một ví dụ tối thiểu về cache ngoại tuyến qua service worker

**Phần này dành để hiểu kiến trúc**, không phải yêu cầu bắt buộc cho mọi gói tài liệu. Ví dụ chỉ cache một số tệp tĩnh đã biết, không xử lý mọi tình huống production.

Cấu trúc:

```text
web-html-offline/
├── index.html
├── sw.js
├── assets/
│   └── style.css
└── lessons/
    └── introduction.html
```

Trong `index.html`:

```html
<script>
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("./sw.js")
        .catch((error) => console.error(error));
    });
  }
</script>
```

`sw.js`:

```js
const CACHE_NAME = "web-html-offline-v1";
const SHELL = [
  "./",
  "./index.html",
  "./assets/style.css",
  "./lessons/introduction.html"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(SHELL))
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;

  if (request.method !== "GET") return;

  // Ví dụ tối giản: chỉ thử trả từ cache,
  // nếu không có thì dùng request bình thường.
  event.respondWith(
    caches.match(request)
      .then((cached) => cached || fetch(request))
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
});
```

### Giới hạn phải nói rõ

- Chỉ những tài nguyên có trong `SHELL`, hoặc được cache bằng chiến lược khác, mới có khả năng phục vụ offline từ cache.
- Lệnh `cache.addAll` có thể thất bại nếu một URL trả lỗi, gây thất bại install.
- Worker có thể chỉ kiểm soát lần điều hướng kế tiếp sau khi được cài/activate.
- Cache API có quota và bị browser xóa theo chính sách lưu trữ.
- Lỗi mạng đối với URL chưa có cache sẽ vẫn thất bại.
- Không nên xóa **mọi cache không phải của ứng dụng mình** bằng tên khác trong cùng origin trong ứng dụng thật. Mẫu `activate` ở trên giả định đây là **ứng dụng duy nhất sử dụng Cache Storage trong origin thử nghiệm**; production phải giới hạn namespace cache của ứng dụng.
- Đây là ví dụ **cache-first đơn giản**, không có quy trình cập nhật đồng bộ, fallback navigation phức tạp hay chiến lược cho dữ liệu nhạy cảm.

### Muốn thử mất mạng phải làm gì?

1. Phục vụ gói qua HTTP loopback.
2. Mở trang để đăng ký worker.
3. Kiểm tra **Application → Service Workers** xem đã active và trang được kiểm soát hay chưa.
4. Xác minh tệp đã nằm trong **Cache Storage**.
5. Thử **Offline mode** trong DevTools.
6. Reload **một URL thuộc scope đã cache**, quan sát có phục vụ đúng không.
7. Đừng dùng kết quả “server vẫn đang chạy” làm bằng chứng về khả năng offline của worker.

Nếu mục tiêu chỉ là đọc tài liệu HTML tĩnh từ ZIP, cách phục vụ trực tiếp `file:` có thể đơn giản hơn service worker rất nhiều.

## 25. Tại sao “chạy HTTP trên máy” và “offline sau khi tắt server” khác nhau?

Hãy xét tình huống:

```text
T1: chạy python -m http.server trên loopback
T2: mở http://127.0.0.1:8000/
T3: ngắt Wi-Fi nhưng giữ server chạy
T4: reload trang
T5: dừng HTTP server
T6: reload trang lần nữa
```

- Ở **T3–T4**, trang vẫn có thể hoạt động vì browser giao tiếp với **loopback**, không cần Internet cho asset cục bộ.
- Ở **T5–T6**, nếu không có cơ chế cache/offline đủ, browser có thể báo lỗi kết nối vì server đã dừng.
- Có thể browser trả một số dữ liệu từ HTTP cache trong vài lần thử, nhưng điều đó **không phải một hợp đồng offline**.
- Nếu đã cài service worker và cache đủ tài nguyên, trang **có thể** phục vụ một số điều hướng khi server không có; cần kiểm tra scope, phiên bản, URL và chiến lược.

### Ba câu hỏi khác nhau

| Câu hỏi | Điều kiện cần xem |
| --- | --- |
| “Không có Internet, còn dùng được không?” | Có tệp trên máy, có server loopback đang chạy nếu dùng HTTP, không cần nguồn ngoài |
| “Không chạy server, còn dùng được không?” | Dùng `file:` với gói thích hợp **hoặc** cơ chế offline cache/web app đã chuẩn bị |
| “Mở lần đầu khi hoàn toàn offline, được không?” | Gói tệp đã tồn tại, hoặc app đã được cài/cache trước; website chưa truy cập thì không tự xuất hiện |

**Mất Internet không đồng nghĩa mất loopback**, còn **đóng server là một trạng thái khác**.

## 26. Gói offline thực sự cần loại bỏ phụ thuộc Internet ngoài ý muốn

Một gói trông như đầy đủ tệp nhưng vẫn có:

```html
<link rel="stylesheet"
      href="https://cdn.example.org/theme.css">

<script src="https://cdn.example.org/library.js"></script>

<img src="https://images.example.org/banner.webp"
     alt="Ảnh minh họa khóa học">
```

Khi offline thật, các resource này có thể không tải. Đặc biệt:

- **Font Google/CDN** có thể không tới.
- Thư viện JavaScript ngoài có thể thất bại.
- Ảnh nền CSS trỏ ngoài có thể mất.
- API danh sách bài học có thể không có dữ liệu.
- Tài liệu link tới website ngoài không thể mở nếu không có kết nối.
- Link tới server cùng origin cục bộ chỉ hoạt động nếu local server còn chạy.

### Checklist phụ thuộc

1. Tìm mọi `src`, `href`, `srcset`, `poster`, CSS `url()`, `@import` và module `import`.
2. Kiểm tra URL tuyệt đối có scheme `https:`/`http:`.
3. Kiểm tra request do JS tạo qua `fetch()`/WebSocket/Worker.
4. Xem form `action` có trỏ tới backend ngoài hay không.
5. Xem font, ảnh, video và phụ đề có nằm trong gói.
6. Mở DevTools Network và thử **Offline mode**.
7. Ghi rõ tài nguyên nào chỉ là **tham khảo ngoài**, không phải điều kiện đọc bài.
8. Nếu cần phân phối asset trong gói, lưu đúng bản được cấp phép và dùng đường dẫn di động.
9. Xem kích thước gói và các giới hạn dung lượng bản tải xuống.

### Không nhất thiết sao chép toàn bộ Internet

Một tài liệu ngoại tuyến có thể chứa các link tham khảo ngoài. Nó chỉ cần **nội dung cốt lõi** vẫn dùng được và **nói rõ** link nào yêu cầu kết nối. Không biến việc hỗ trợ offline thành lý do sao chép tài nguyên không có bản quyền.

## 27. HTML nội dung trước, JS nâng cấp sau

Với tài liệu cần đọc ngoại tuyến, nội dung cơ bản nên có mặt trong HTML:

```html
<main>
  <h1>Danh sách bài học HTML</h1>

  <nav aria-label="Danh mục bài học">
    <ul>
      <li><a href="./lessons/introduction.html">Giới thiệu</a></li>
      <li><a href="./lessons/forms.html">Biểu mẫu</a></li>
    </ul>
  </nav>

  <section aria-labelledby="gioi-thieu">
    <h2 id="gioi-thieu">Giới thiệu</h2>
    <p>
      Các bài học này được đóng gói thành tệp HTML có thể
      đọc trực tiếp hoặc qua máy chủ HTTP cục bộ.
    </p>
  </section>
</main>
```

Sau đó, JS có thể thêm tìm kiếm hoặc lọc nhưng **không thay thế đường điều hướng gốc**.

Một thiết kế dễ lỗi:

```html
<div id="app"></div>
<script type="module" src="./assets/app.js"></script>
```

Nếu module không chạy ở `file:` hoặc JSON chưa tải được, trang có thể **trắng hoàn toàn**. Để gói mở trực tiếp, nên đặt heading, link và nội dung cơ bản ngay trong HTML, hoặc ghi rõ rằng gói **yêu cầu HTTP local server**.

### Đường liên kết phải đủ tự chứa

```html
<a href="./lessons/forms.html">Bài về biểu mẫu</a>
```

không cần JavaScript để điều hướng. Ngược lại:

```html
<button type="button" onclick="openLesson('forms')">
  Bài về biểu mẫu
</button>
```

phụ thuộc vào JS và không phải phần tử điều hướng gốc phù hợp cho mục tiêu mở trang bài học. Khi đó link `a` đơn giản hơn, rõ ngữ nghĩa và có thể mở ở tab mới, copy URL hoặc dùng bằng bàn phím.

## 28. In tài liệu không phụ thuộc việc dùng `file:` hay HTTP

Cùng một tài liệu HTML, người học có thể chọn **In/Print** hoặc “Save as PDF” trong giao diện browser. Chế độ in có thể được điều chỉnh bằng CSS:

```css
@media print {
  body {
    color: #000;
    background: #fff;
    font: 11pt/1.45 Georgia, serif;
  }

  nav,
  .print-hide {
    display: none;
  }

  a {
    text-decoration: underline;
  }

  article,
  section {
    break-inside: avoid;
  }
}
```

**Nhưng in không nhất thiết đồng nghĩa tạo bản offline tương tác**:

- PDF đã lưu có thể đọc không cần Internet, nhưng script/form động của bản web thường **không còn cùng hành vi**.
- `@media print` chỉ thay style khi render cho in; không làm mất nhu cầu tải ảnh nếu ảnh chưa có.
- Một bài HTML mở trực tiếp `file:` có thể in tốt, nếu toàn bộ nội dung cốt lõi là HTML và CSS/ảnh cần thiết có sẵn.
- Một bài HTML qua local server cũng có thể in tốt, dù khi server tắt thì việc điều hướng lại tới trang HTTP mới có thể thất bại.
- Không chỉ dựa vào in để đảm bảo accessibility; heading, link và mô tả ảnh vẫn cần ngữ nghĩa trong nguồn.

### Đừng ẩn toàn bộ link khi in

Link có thể là tài liệu tham khảo quan trọng. Nếu người đọc cần URL bản in, có thể thêm cách trình bày link đích trong print CSS khi phù hợp; nhưng tránh tạo văn bản dài, trùng lặp hoặc URL nhạy cảm không nên xuất hiện trên giấy.

## 29. URL khi in, lưu PDF và sử dụng lại

Giả sử tài liệu có:

```html
<a href="./lessons/forms.html">Đọc bài Biểu mẫu</a>
```

Khi còn ở gói HTML, link tương đối được giải trên base URL. Trong bản PDF xuất từ browser, cách lưu/giữ đích link phụ thuộc công cụ tạo PDF và browser. **Đừng coi PDF đã xuất là một gói website giữ nguyên mọi đường dẫn và tính năng**.

### Hai mục tiêu phát hành khác nhau

| Mục tiêu | Định dạng/phương án phù hợp |
| --- | --- |
| Đọc toàn bộ bài, điều hướng nội bộ bằng HTML | Folder HTML tĩnh có link tương đối đúng |
| Có dữ liệu JSON/module web dùng như website | HTTP server cục bộ hoặc nền tảng phân phối web phù hợp |
| Đọc/in một tài liệu cố định | Print CSS, PDF nếu được tạo và kiểm tra |
| Truy cập web app khi không có mạng sau khi đã cài | HTTPS/localhost + service worker + cache theo chiến lược |
| Mở trực tiếp mọi thứ chỉ bằng nhấp đúp `index.html` | Giảm phụ thuộc browser APIs hạn chế trên `file:`, kiểm thử đa trình duyệt |

**Không có lựa chọn duy nhất thắng trong mọi tình huống.** Hợp đồng phân phối cần được ghi rõ cho người học.

## 30. Ví dụ đầy đủ cho gói “mở trực tiếp để đọc”

Đây là một thiết kế **ưu tiên tương thích với `file:`**. Nó không gọi `fetch()`, không cần module, không cần service worker.

Cấu trúc:

```text
web-html-offline/
├── index.html
├── assets/
│   ├── style.css
│   └── banner.webp
└── lessons/
    └── forms.html
```

Tệp `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thư viện HTML ngoại tuyến</title>
  <link rel="stylesheet" href="./assets/style.css">
</head>
<body>
  <header>
    <p>WEB_HTML · Bài học tải về</p>
  </header>

  <main id="main">
    <h1>Thư viện HTML có thể đọc ngoại tuyến</h1>

    <p>
      Mở các bài học bên dưới mà không cần tải dữ liệu
      từ một API bên ngoài.
    </p>

    <figure>
      <img src="./assets/banner.webp"
           width="640" height="360"
           alt="Sơ đồ: tài liệu HTML liên kết tới các bài học">
      <figcaption>Gói gồm các trang HTML và tài nguyên cục bộ.</figcaption>
    </figure>

    <nav aria-label="Danh sách bài học">
      <ul>
        <li>
          <a href="./lessons/forms.html">
            Biểu mẫu có ngữ nghĩa
          </a>
        </li>
      </ul>
    </nav>

    <section aria-labelledby="help-title">
      <h2 id="help-title">Cách sử dụng</h2>
      <p>
        Bạn có thể nhấp đúp vào index.html sau khi
        giải nén. Nếu cần chạy chức năng web động,
        hãy sử dụng máy chủ HTTP cục bộ.
      </p>
    </section>
  </main>

  <footer>
    <p>Đọc nội dung bằng trình duyệt hoặc in ra giấy.</p>
  </footer>
</body>
</html>
```

Tệp `lessons/forms.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Biểu mẫu · Thư viện HTML ngoại tuyến</title>
  <link rel="stylesheet" href="../assets/style.css">
</head>
<body>
  <main>
    <p>
      <a href="../index.html">Trở về thư viện</a>
    </p>

    <h1>Biểu mẫu có ngữ nghĩa</h1>

    <p>
      Một form có label và input. Đây là bản trình diễn
      ngoại tuyến, không gửi dữ liệu tới server.
    </p>

    <form id="example-form">
      <label for="full-name">Họ và tên</label>
      <input id="full-name" name="fullName" type="text">

      <button type="reset">Xóa nội dung đã nhập</button>
    </form>
  </main>
</body>
</html>
```

**Điểm quan trọng:** nút `type="reset"` thực hiện chức năng gốc là đặt lại giá trị form; ví dụ chỉ có một ô nhập để tránh nhầm với thao tác gửi dữ liệu. Trong form thực, nút reset có thể làm mất nội dung người dùng đã nhập, nên chỉ dùng nếu thật sự cần và được giải thích rõ. Nếu bài cần cho người học thử gửi form, phải có endpoint/server phù hợp hoặc logic xử lý client rõ ràng; không viết nút submit trỏ tới API chưa tồn tại rồi báo người dùng đã gửi thành công.

Tệp `assets/style.css`:

```css
:root {
  color-scheme: light;
}

body {
  max-width: 48rem;
  margin: 2rem auto;
  padding: 0 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
  color: #20252a;
  background: #fff;
}

img {
  max-width: 100%;
  height: auto;
}

a:focus-visible,
button:focus-visible,
input:focus-visible {
  outline: 3px solid #174ea6;
  outline-offset: 3px;
}

@media print {
  nav,
  button {
    display: none;
  }
  body {
    margin: 0;
    max-width: none;
    font-size: 11pt;
  }
}
```

### Chất lượng bản in và nội dung

- HTML có `lang="vi"`, heading và `main` giúp hiểu cấu trúc.
- Link tương đối ở trang chủ và trang con có hướng đi rõ.
- CSS nằm trong gói, không cần CDN.
- Ảnh có `alt` và kích thước để giữ tỷ lệ.
- Print CSS có điều chỉnh vừa phải; nội dung chính không bị ẩn.
- Khi CSS hoặc ảnh hỏng, văn bản vẫn đọc được.
- Để gói thật hoạt động, người học phải **có các tệp `banner.webp`/`style.css` đúng vị trí**; ở đây chỉ mô tả nội dung của chúng, không tạo binary ảnh.

### Không nhận diện `file:` rồi mặc định chặn mọi chức năng

Đoạn HTML tĩnh ở trên **không cần kiểm tra scheme để đọc văn bản**. Đừng viết mã chỉ chặn tài liệu nếu `location.protocol === "file:"` trong khi chức năng đọc thực ra dùng được. Hãy chỉ giới hạn phần thật sự đòi hỏi HTTP.

## 31. Biến thể dành cho HTTP cục bộ: tải JSON và hiển thị fallback

Với cùng folder gói, bạn có thể thêm `data/lessons.json` và `assets/dynamic.js`:

```text
web-html-offline/
├── index.html
├── assets/
│   ├── style.css
│   └── dynamic.js
└── data/
    └── lessons.json
```

Trong `index.html`, **cần giữ danh sách link tĩnh**, rồi thêm một vùng dành cho nội dung nâng cấp:

```html
<nav aria-label="Bài học cơ bản">
  <ul>
    <li><a href="./lessons/forms.html">Biểu mẫu HTML</a></li>
  </ul>
</nav>

<section aria-labelledby="more-title">
  <h2 id="more-title">Danh sách bổ sung</h2>
  <p id="extra-status">
    Danh sách bổ sung sẽ xuất hiện khi dữ liệu có sẵn.
  </p>
  <ul id="extra-lessons"></ul>
</section>

<script defer src="./assets/dynamic.js"></script>
```

`data/lessons.json`:

```json
{
  "lessons": [
    { "title": "Liên kết HTML", "url": "./lessons/links.html" },
    { "title": "Bảng dữ liệu", "url": "./lessons/tables.html" }
  ]
}
```

`assets/dynamic.js`:

```js
const list = document.querySelector("#extra-lessons");
const status = document.querySelector("#extra-status");

async function loadMore() {
  if (!list || !status) return;

  try {
    const response = await fetch("./data/lessons.json");
    if (!response.ok) throw new Error("HTTP " + response.status);

    const data = await response.json();

    // Ví dụ này dùng dữ liệu mà ứng dụng kiểm soát.
    for (const entry of data.lessons) {
      const li = document.createElement("li");
      const a = document.createElement("a");

      // Trong ứng dụng thực, phải kiểm tra URL từ API
      // theo policy (same origin, đường dẫn cho phép).
      const url = new URL(entry.url, document.baseURI);
      if (url.origin !== location.origin) continue;

      a.href = url.href;
      a.textContent = String(entry.title);
      li.append(a);
      list.append(li);
    }

    status.textContent = "Danh sách bổ sung đã sẵn sàng.";
  } catch (error) {
    console.warn(error);
    status.textContent =
      "Không tải được phần bổ sung. Bài học cơ bản vẫn có sẵn.";
  }
}

loadMore();
```

**Lưu ý thiết kế:** việc chỉ kiểm tra `url.origin === location.origin` là **chưa đủ** nếu API không tin cậy; sản phẩm thật cần giới hạn path, scheme và quyền phù hợp. Tệp `links.html`/`tables.html` trong JSON phải tồn tại nếu muốn link hoạt động.

Đây là **biến thể yêu cầu môi trường HTTP để thử `fetch()` một cách đáng tin cậy**, không phải bản “nhấp đúp HTML và mọi thứ sẽ hoạt động”. Khi mở bằng file, fallback tĩnh vẫn đọc được dù phần bổ sung có thể lỗi.

## 32. Quy trình kiểm thử đối chiếu hai URL trên cùng một gói

Đây là phần quan trọng nhất của bài. **Giữ nguyên một cây thư mục**, chỉ thay **cách truy cập**.

### Chuẩn bị

Giả sử bạn có:

```text
web-html-offline/
├── index.html
├── assets/
│   ├── style.css
│   └── app.js
└── data/
    └── lessons.json
```

`index.html` chứa đường dẫn tương đối:

```html
<link rel="stylesheet" href="./assets/style.css">
<script defer src="./assets/app.js"></script>
```

Trong `app.js` có một request:

```js
fetch("./data/lessons.json")
  .then((response) => response.json())
  .then((data) => console.log("Dữ liệu:", data))
  .catch((error) => console.error("Lỗi:", error));
```

### Thử A — Mở trực tiếp

1. Nhấp đúp `index.html` đã giải nén.
2. Xác nhận thanh địa chỉ bắt đầu bằng `file:///`.
3. Mở DevTools → **Console** và **Network**.
4. Ghi xem CSS/JS/ảnh có tải không.
5. Ghi xem request JSON thành công hay bị chặn.
6. Trong Console, chạy:

```js
console.table({
  url: location.href,
  protocol: location.protocol,
  origin: location.origin,
  baseURI: document.baseURI,
  secureContext: window.isSecureContext
});
```

7. Không suy rằng giá trị `location.origin` hiển thị như `"null"` có nghĩa mọi file có cùng quyền đọc; origin kiểu opaque không hành xử như origin HTTP thông thường.

### Thử B — Phục vụ thư mục qua HTTP loopback

1. Giữ nguyên folder.
2. Mở terminal tại folder chứa `index.html`.
3. Khởi chạy:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

4. Mở:

```text
http://127.0.0.1:8000/index.html
```

5. Lặp lại kiểm tra Console/Network.
6. Ghi HTTP status và MIME của `assets/app.js`, `data/lessons.json`.
7. So `location.protocol`, `location.origin` và `document.baseURI` giữa A/B.
8. Đọc thứ tự network request, nhưng đừng lấy thứ tự đó làm kết luận bảo mật hay hiệu năng duy nhất.

### Thử C — Không có Internet nhưng server vẫn chạy

1. Đảm bảo các tài nguyên **không trỏ tới origin ngoài**.
2. Ngắt kết nối Internet theo cách thích hợp trên thiết bị hoặc mô phỏng chặn riêng các endpoint ngoài.
3. Giữ **server loopback chạy**.
4. Thử reload `http://127.0.0.1:8000/`.
5. Nếu nội dung tĩnh và server vẫn phục vụ, nó có thể dùng bình thường mà không có Internet.
6. Không nhầm thao tác **Network → Offline** của DevTools với việc chỉ ngắt Wi-Fi: tùy browser, chế độ mô phỏng offline của DevTools có thể chặn **cả các HTTP request tới loopback**. Ghi rõ phương pháp thử.

### Thử D — Dừng server

1. Dừng server bằng **Ctrl+C**.
2. Thử mở lại HTTP URL.
3. Ghi kết quả và kiểm tra cache/service worker nếu có.
4. Mở lại `file:///.../index.html` và so hành vi.
5. Kết luận rõ: file URL không cần tiến trình HTTP; HTTP URL cần server hoặc một cơ chế offline cache đã chuẩn bị.

### Mẫu bảng kết quả

| Kiểm tra | `file:///...` | `http://127.0.0.1:8000/...` |
| --- | --- | --- |
| HTML tĩnh có nội dung | Ghi kết quả | Ghi kết quả |
| CSS tương đối | Ghi kết quả | Ghi kết quả |
| Ảnh tương đối | Ghi kết quả | Ghi kết quả |
| Classic script tương đối | Ghi kết quả | Ghi kết quả |
| `fetch("./data/lessons.json")` | Ghi kết quả | Ghi kết quả |
| `type="module"` | Ghi kết quả | Ghi kết quả |
| `location.origin` | Ghi giá trị | Ghi giá trị |
| Server đã dừng | Không áp dụng | Ghi kết quả |
| Không có Internet, còn asset cục bộ | Ghi kết quả | Ghi kết quả nếu server chạy |
| PDF/Print preview | Ghi kết quả | Ghi kết quả |

**Kết quả phụ thuộc trình duyệt và gói cụ thể.** Đừng điền sẵn kết quả từ lý thuyết rồi coi đó là phép đo thật.

## 33. DevTools: điều tra URL, response và DOM theo thứ tự

Khi trang lỗi, một quy trình có thứ tự giúp tiết kiệm thời gian.

### Bước 1 — Xem thanh địa chỉ và URL nền

```js
console.log({
  href: location.href,
  protocol: location.protocol,
  origin: location.origin,
  base: document.baseURI
});
```

Nếu không biết trang đang ở `file:` hay HTTP, bạn không thể giải thích đúng phần lớn lỗi đường dẫn và request.

### Bước 2 — Xác định URL thực tế của tài nguyên

```js
console.log(
  new URL("./assets/style.css", document.baseURI).href
);
```

Nếu CSS không tải, URL dự đoán có trỏ tới folder đúng không? Có `<base>` nào làm thay URL không?

### Bước 3 — Mở Network

- `Status`: 200, 304, 404, lỗi kết nối hay bị chặn?
- `Initiator`: HTML parser, stylesheet, JavaScript?
- `Headers`: media type, cache headers, policy?
- `Response`: thật sự là CSS/JS/JSON hay trang HTML lỗi?
- `Timing`: request có tới server không?
- `Size`: tài nguyên tải từ cache hay phải truyền dữ liệu?

Tên cột khác nhau tùy DevTools, nhưng cách đặt câu hỏi giống nhau.

### Bước 4 — Xem Console

- CORS/opaque origin errors?
- Module MIME errors?
- `TypeError: Failed to fetch`?
- `404 Not Found`?
- JavaScript syntax/runtime errors?
- CSP violations?
- Sự kiện `DOMContentLoaded` có xảy ra dù một request khác thất bại không?

### Bước 5 — Xem Elements

Một đoạn HTML vẫn có thể được parser dựng DOM nhưng CSS/ảnh không tải. **Không thấy màu sắc không có nghĩa DOM không có nội dung.** Kiểm tra `h1`, `main`, `nav`, `a[href]` và đường dẫn trên DOM thật.

### Bước 6 — Ghi nhận môi trường

Ghi browser, phiên bản, OS, đường dẫn gói, cách giải nén, URL đầy đủ, trạng thái server, cache/Service Worker và phương pháp mô phỏng offline. Chỉ thế mới so sánh được hai lần thử.

## 34. Bảng chẩn đoán lỗi hay gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục |
| --- | --- | --- |
| Nhấp `index.html` nhưng CSS mất | Path sai, folder giải nén lệch, root-relative `/assets` | Kiểm tra `document.baseURI` và đường dẫn tương đối |
| Ảnh không xuất hiện | `src` sai, file không có, chữ hoa/thường lệch | Mở URL ảnh, xem Network; vẫn có `alt` |
| `fetch` JSON thất bại ở `file:` | Giới hạn scheme/origin/CORS | Dùng HTTP server cục bộ khi thiết kế cần fetch |
| Module lỗi chỉ ở `file:` | Module/CORS với file URL | Phục vụ qua HTTP loopback/HTTPS |
| HTML ở `localhost` nhưng JS 404 | Server chạy sai folder, `src` sai | Kiểm tra document root và request path |
| `localhost` bị từ chối kết nối | Server chưa chạy, port/bind không khớp | Kiểm tra tiến trình, cổng, thử `127.0.0.1` |
| `localhost:8000` mở được nhưng `127.0.0.1:8000` không cùng dữ liệu | Host/origin khác; có thể khác listener | Dùng nhất quán một địa chỉ khi thử |
| Browser mở danh sách folder | Server root không phải folder chứa `index.html` | Chạy server đúng folder hoặc truy cập path đúng |
| JSON trả trang HTML | Sai route/404 fallback/server config | Xem Response, sửa mapping và MIME |
| Script module báo lỗi MIME | Response không phải JavaScript hợp lệ | Xác minh status và `Content-Type` |
| Truy cập `/assets/...` bị lỗi ở file | Root-relative không trỏ vào folder gói | Đổi sang `./assets/...` nếu phù hợp |
| Link `../index.html` tới sai trang | Đếm nhầm cấp thư mục | Dùng sơ đồ folder và `new URL` |
| Tài liệu offline vẫn gọi CDN | CSS/JS/font/ảnh ngoài | Đóng gói asset được phép, đổi tham chiếu |
| Service worker không đăng ký ở `file:` | Scheme và origin không phù hợp | Dùng localhost/HTTPS với các điều kiện khác |
| Service worker đăng ký nhưng trang vẫn không offline | Chưa active/controlled, cache thiếu URL, scope sai | Kiểm tra Application → SW/Cache Storage |
| Không lưu được `localStorage` | Origin/policy/quota/Private mode | Bắt lỗi; không dựa vào file storage |
| Tiếng Việt hiển thị sai | Encoding/charset không khớp | Lưu UTF-8; khai báo `meta charset`, kiểm tra response |
| Tắt Wi-Fi vẫn mở `localhost` được | Loopback vẫn hoạt động | Đây là bình thường; không đồng nghĩa server đã tắt |
| Mô phỏng Offline làm `localhost` lỗi | DevTools có thể chặn toàn bộ network | Phân biệt giả lập offline với ngắt Internet |
| In từ trang làm mất ảnh | Ảnh chưa tải, URL sai, chế độ in | Kiểm tra nguồn, print preview, asset nội bộ |
| Trình duyệt hiển thị nội dung source thành text | Content-Type hoặc cách mở file không đúng | Kiểm tra phản hồi và loại tệp |

### Phân biệt lỗi `404` và lỗi CORS

- **404**: server đã được liên hệ và báo tài nguyên không tồn tại tại URL ấy.
- **CORS**: chính sách trình duyệt không cho phép một kiểu truy cập response/request nhất định; dữ liệu có thể tồn tại trên server hoặc ổ đĩa.
- **Connection refused**: không có tiến trình nghe tại địa chỉ/cổng mong đợi hoặc kết nối bị từ chối.
- **MIME error**: tài nguyên đã được nhận theo đường nào đó nhưng **không được chấp nhận dưới dạng mà script/stylesheet yêu cầu**.
- **Lỗi JavaScript runtime**: tài nguyên có thể đã tải đúng; bản thân code thực thi lỗi.

**Chỉ nhìn một dòng lỗi đỏ rồi đổi tất cả đường dẫn thường dẫn đến sửa sai nguyên nhân.**

## 35. Bảo mật khi mở gói HTML từ nguồn bên ngoài

Gói HTML không phải tài liệu hoàn toàn “bất động”. Nó có thể chứa:

- Classic JavaScript.
- Form gửi dữ liệu tới server ngoài.
- Link điều hướng tới trang không tin cậy.
- Ảnh, font, script yêu cầu tải từ mạng.
- Nội dung nhúng bên ngoài.
- Mã thử gọi các API lưu trữ hoặc cấp quyền.

Vì vậy:

1. Tải gói từ nguồn đáng tin, xác minh hash/chữ ký nếu được cung cấp.
2. Không chạy file thực thi đi kèm mà không hiểu nguồn.
3. Không mở gói đáng ngờ trên máy có dữ liệu nhạy cảm; tham khảo sandbox/VM nếu cần điều tra tệp không tin cậy.
4. Không bật cờ browser để tắt CORS/file security nhằm làm bài tập chạy.
5. Khi chạy local server, **chỉ bind loopback** và chỉ phục vụ folder tài liệu công khai.
6. Không đặt mật khẩu/token hoặc tệp cá nhân trong folder document root.
7. Dừng server sau khi thực hành.
8. Không coi `localhost` là hệ thống có authentication: những website/tiến trình khác trên cùng máy có thể thử giao tiếp tới dịch vụ loopback trong những điều kiện nhất định.
9. Không bật CORS mở rộng hoặc `Access-Control-Allow-Origin: *` cho toàn bộ nội dung chỉ để “hết lỗi”.
10. Không chạy một server đơn giản dùng cho phát tệp tĩnh như server production có dữ liệu nhạy cảm.

### `file:` không đồng nghĩa an toàn tuyệt đối

Những hạn chế file origin giúp giảm rủi ro, nhưng **không thay kiểm tra nguồn gói**. Một trang cục bộ vẫn có thể tạo giao diện lừa người dùng hoặc request tới website ngoài khi kết nối sẵn có.

### HTTP loopback cũng là một trust boundary

`127.0.0.1` bảo đảm đích mạng là loopback đối với địa chỉ đó; nó **không tự chứng minh server cục bộ an toàn** hoặc nội dung nhận được đáng tin. Không tải/gửi dữ liệu riêng tư chỉ vì thấy host là localhost.

## 36. Khả năng tiếp cận và độ bền khi tải chậm/lỗi

Một gói dùng ngoại tuyến chỉ hữu ích nếu người học vẫn có thể **đọc và điều hướng** khi không có JS/CSS hoặc ảnh.

### Nội dung nên có ngay trong HTML

```html
<main>
  <h1>Học HTML</h1>

  <nav aria-label="Mục lục">
    <ol>
      <li><a href="./lessons/introduction.html">Giới thiệu</a></li>
      <li><a href="./lessons/forms.html">Biểu mẫu</a></li>
    </ol>
  </nav>

  <section aria-labelledby="summary-title">
    <h2 id="summary-title">Tổng quan</h2>
    <p>
      Người học có thể đọc bài ngay từ HTML được giải nén
      mà không cần một API bên ngoài.
    </p>
  </section>
</main>
```

### Checklist trợ năng khi tạo gói

- `html lang="vi"` để công nghệ hỗ trợ biết ngôn ngữ.
- `meta charset="utf-8"` để tránh lỗi dấu tiếng Việt.
- Heading đúng cấp và một cấu trúc landmark rõ ràng.
- Link thật bằng `a href`, không dùng `div onclick` làm điều hướng.
- `alt` cho ảnh mang thông tin; ảnh trang trí có thể dùng `alt=""`.
- Form có `label`, thông báo rõ nếu không có backend khi mở qua `file:`.
- Focus bàn phím nhìn thấy được; không ẩn `outline` vô điều kiện.
- Bản in có thứ tự đọc hợp lý và không ẩn nội dung cốt lõi.
- Những nội dung chỉ tải bằng API cần bản fallback tĩnh hoặc thông báo khả dụng.
- Không để trang trắng khi module/CORS gây lỗi.

### Không hiển thị trạng thái “đã lưu” khi thực ra chỉ xử lý ở client

Một biểu mẫu demo chạy ngoại tuyến **không có backend** không được báo đã gửi thành công tới máy chủ. Nếu chỉ hiển thị dữ liệu trong trang hiện tại, hãy nói rõ “xem trước” hay “chưa lưu”. Tương tự, `localStorage` không tương đương hệ thống đồng bộ tài khoản.

## 37. Bài thực hành: cùng một gói, hai cách mở

**Bối cảnh:** đội nội dung đóng gói bài học HTML thành một thư mục cho người học tải về. Một số người chỉ đọc nội dung tĩnh, số khác muốn dùng bộ lọc bài học có JSON và JavaScript module. Bạn cần đề xuất cách mở phù hợp và giải thích lỗi.

Cấu trúc gói:

```text
web-html-offline/
├── index.html
├── assets/
│   ├── style.css
│   ├── classic.js
│   ├── module.js
│   └── cover.webp
├── lessons/
│   └── forms.html
└── data/
    └── lessons.json
```

Nguồn `index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thư viện bài học</title>

  <link rel="stylesheet" href="/assets/style.css">
  <script defer src="./assets/classic.js"></script>
  <script type="module" src="./assets/module.js"></script>
</head>
<body>
  <main>
    <h1>Học HTML ngoại tuyến</h1>

    <img src="./assets/cover.webp"
         alt="Ảnh bìa bài học"
         width="800" height="450">

    <a href="./lessons/forms.html">Mở bài Biểu mẫu</a>
    <p id="status">Chưa tải dữ liệu động.</p>
  </main>
</body>
</html>
```

`module.js` có:

```js
fetch("./data/lessons.json")
  .then((response) => response.json())
  .then((data) => console.log(data))
  .catch(console.error);
```

**Giả định:** file CSS, script, ảnh, JSON đều tồn tại đúng tên; server tĩnh cục bộ được dùng trong bài có thể phục vụ file bằng MIME phù hợp khi chạy đúng folder. Bài tập **không** yêu cầu chạy lệnh trên hệ thống thật nếu bạn chưa có bộ tệp; có thể trả lời bằng phân tích trước.

### Câu hỏi

1. Sau khi giải nén, nên mở file nào đầu tiên và vì sao không mở thẳng từ ZIP preview?
2. Dự đoán URL khi nhấp đúp `index.html` đặt ở `C:\HocWeb\web-html-offline\`.
3. Vì sao `href="/assets/style.css"` không di động khi mở qua `file:`?
4. Sửa `href` để tham chiếu tới CSS đúng cả khi mở file trực tiếp lẫn từ HTTP server có document root là folder gói.
5. Giải thích tại sao `./assets/cover.webp` có thể hoạt động trong cả hai cách.
6. Từ `lessons/forms.html`, viết đường dẫn về `index.html`.
7. Vì sao classic external script có thể chạy trong khi module lại bị chặn ở `file:`?
8. Khi JSON tồn tại trên ổ đĩa, `fetch("./data/lessons.json")` vẫn có thể thất bại vì sao?
9. Viết lệnh chạy HTTP server chỉ nghe trên `127.0.0.1:8000` từ folder chứa `index.html`.
10. Viết URL HTTP đầy đủ để mở trang, và URL HTTP của `data/lessons.json`.
11. Phân biệt origin của `http://localhost:8000/` và `http://127.0.0.1:8000/`.
12. `window.isSecureContext === true` trên file URL có chứng minh service worker sẽ chạy không?
13. Nếu tắt Wi-Fi nhưng giữ server loopback chạy, trang HTTP có thể dùng được không? Điều kiện gì cần có?
14. Nếu dừng server rồi reload HTTP URL, có chắc mở lại được không?
15. Chỉ ra một phương án **để tài liệu đọc được** ngay cả khi module hoặc JSON thất bại.
16. Muốn in bài học mà không cần Internet thì cần xét gì?
17. Nêu ít nhất năm kiểm tra DevTools giúp phân biệt lỗi URL, CORS, MIME và HTTP.
18. Nếu tác giả muốn phát hành gói nhấp đúp HTML và hỗ trợ mọi chức năng, cần sửa kiến trúc thế nào hoặc thay hướng dẫn ra sao?
19. Vì sao không nên bảo người học tắt bảo mật CORS để thử gói?
20. Phân biệt “HTTP server ở máy mình” và “website đã có service worker offline cache”.

### Nhiệm vụ nâng cao

Tạo hai bản thử nghiệm của `index.html`: bản A dùng các tham chiếu tương đối, bản B cố tình dùng root-relative cho một tài nguyên. Trên cả `file:` và HTTP loopback, ghi **URL thực tế** browser cố tải, không chỉ ghi “chạy/hỏng”. Sau đó giải thích kết quả bằng `new URL(ref, document.baseURI)`.

## 38. Đáp án gợi ý và giải thích

<details>
<summary>Mở đáp án sau khi tự giải bài tập</summary>

### Câu 1–6: Cấu trúc và URL

1. Giải nén hoàn chỉnh, giữ cây thư mục; mở `index.html` trong folder giải nén, vì ZIP preview không bảo đảm đầy đủ đường dẫn tương đối.
2. URL ví dụ `file:///C:/HocWeb/web-html-offline/index.html`; biểu diễn chính xác có thể thay đổi theo đường dẫn thực và percent-encoding.
3. `/assets/style.css` trỏ về root của URL nền, **không phải root folder gói** khi dùng `file:`.
4. Sửa thành:

```html
<link rel="stylesheet" href="./assets/style.css">
```

5. `./assets/cover.webp` giải dựa trên folder chứa `index.html`; nếu cấu trúc giữ nguyên, file có thể được tìm thấy trong cả hai cách.
6. Từ `lessons/forms.html` về `index.html`:

```html
<a href="../index.html">Trang chủ</a>
```

### Câu 7–8: Script và dữ liệu

7. Classic external script có mô hình tải khác module; module scripts thường dùng quy tắc fetch/CORS chặt hơn, nên file URL có thể bị chặn.
8. `fetch` dùng mô hình request/origin; file URL không được đảm bảo đáp ứng những yêu cầu CORS/scheme, dù tệp vật lý có sẵn.

### Câu 9–10: Server và URL

Từ folder gói:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

URL:

```text
http://127.0.0.1:8000/index.html
http://127.0.0.1:8000/data/lessons.json
```

### Câu 11–14: Origin, secure context và offline

11. Hai origin khác nhau vì host `localhost` khác `127.0.0.1`.
12. **Không.** Secure context chỉ là một trong nhiều điều kiện của API; service worker không thể được đăng ký như trang HTTP từ `file:`.
13. **Có thể**, vì loopback không cần Internet; tất cả tài nguyên cần thiết phải có trên máy và server còn chạy.
14. **Không chắc**. Nếu server dừng, request HTTP mới có thể thất bại; chỉ cơ chế cache/offline phù hợp mới có thể giúp trong những tình huống đã chuẩn bị.

### Câu 15–16: Fallback và in

15. Giữ heading, danh mục `a href` và nội dung bài học tĩnh trong HTML; tính năng JSON/module chỉ nâng cấp. Có thông báo rõ nếu tính năng không hoạt động.
16. Cần nội dung có sẵn, CSS/ảnh nội bộ hoặc fallback, `@media print` phù hợp, kiểm tra print preview. In PDF không đảm bảo giữ mọi tương tác web.

### Câu 17: DevTools

1. Thanh địa chỉ và `location.protocol`.
2. `document.baseURI`/`new URL`.
3. Network Status/URL/Initiator.
4. Network Headers, MIME và Response.
5. Console CORS/module/JavaScript errors.
6. Elements DOM, link và ảnh.
7. Application Service Workers/Cache Storage nếu có.
8. Trạng thái server, cache và cách mô phỏng offline.

### Câu 18–20: Quyết định kiến trúc

18. Nếu phải **nhấp đúp để đọc đầy đủ**, giảm phụ thuộc fetch/module và đóng gói HTML tĩnh. Nếu mọi tính năng phụ thuộc web APIs, hướng dẫn người học **chạy local server** hoặc phân phối ứng dụng offline có cơ chế chuẩn khác.
19. Tắt CORS/file security có thể cho HTML không tin cậy truy cập tài nguyên trái với ranh giới của browser; đó không phải cách phân phối sản phẩm.
20. Local server cần đang chạy, không bảo đảm cache. Service worker offline cache là cơ chế riêng trên website cùng origin/scope phù hợp, cần cài đặt, lưu tài nguyên và thử khi mất network/server.

### Đáp án nâng cao

Với nền `http://127.0.0.1:8000/index.html`:

```js
new URL("./assets/style.css",
        "http://127.0.0.1:8000/index.html").href;
// http://127.0.0.1:8000/assets/style.css

new URL("/assets/style.css",
        "http://127.0.0.1:8000/index.html").href;
// http://127.0.0.1:8000/assets/style.css
```

Với nền `file:///C:/HocWeb/web-html-offline/index.html`:

```js
new URL("./assets/style.css",
        "file:///C:/HocWeb/web-html-offline/index.html").href;
// file:///C:/HocWeb/web-html-offline/assets/style.css

new URL("/assets/style.css",
        "file:///C:/HocWeb/web-html-offline/index.html").href;
// Không nằm trong web-html-offline/assets;
// xem URL thực tế do browser/URL API trả theo file URL rules.
```

Đây là sự khác biệt chính giữa **folder-relative** và **root-relative** khi phân phối gói di động.

</details>

## 39. Danh sách kiểm tra trước khi phát hành gói ngoại tuyến

- [ ] Gói được phân phối dưới dạng folder/ZIP với nguồn và phiên bản rõ ràng?
- [ ] Có hướng dẫn giải nén hoàn chỉnh thay vì mở từ ZIP preview?
- [ ] Có xác định tệp khởi đầu `index.html`?
- [ ] Cây folder nhất quán giữa Windows, macOS và Linux?
- [ ] Tên tệp trong link khớp chữ hoa/thường trên filesystem mục tiêu?
- [ ] Có giải thích gói **mở trực tiếp** hay **yêu cầu server cục bộ**?
- [ ] Nếu cần server, có lệnh hoặc công cụ dễ chạy và hướng dẫn dừng?
- [ ] Server thử nghiệm chỉ bind loopback và không phục vụ file riêng tư?
- [ ] Không khuyến khích vô hiệu hóa browser security?
- [ ] Đã phân biệt `file:`, `http://localhost` và `http://127.0.0.1`?
- [ ] Các link nội bộ dùng relative URLs phù hợp?
- [ ] Không dùng root-relative `/assets` bừa bãi trong gói `file:`?
- [ ] Các link từ folder con có đủ `../` để trở về?
- [ ] Không có `<base>` vô tình trỏ tới website ngoài?
- [ ] Có kiểm tra `document.baseURI` và URL tài nguyên thực tế?
- [ ] HTML, CSS, ảnh, JS và dữ liệu nằm đúng folder?
- [ ] File JSON, module, font và CSS được phục vụ đúng MIME nếu dùng HTTP?
- [ ] Đã thử `fetch()` trên browser mục tiêu, không giả định file URL hỗ trợ?
- [ ] Không dựa vào `localStorage` ở file URL như hợp đồng ổn định?
- [ ] Không nhầm secure context với quyền dùng mọi API?
- [ ] Service worker chỉ được thử ở môi trường scheme/origin được phép?
- [ ] Có kiểm tra scope, registration, cache và vòng đời worker nếu dùng?
- [ ] Không gọi local server là offline cache khi nó chỉ phục vụ tệp?
- [ ] Khi không có Internet nhưng server còn chạy, các asset có dùng được?
- [ ] Khi server dừng, đã thử lại HTTP URL và ghi rõ giới hạn?
- [ ] Không có CDN/API ngoài làm hỏng nội dung cốt lõi?
- [ ] Link tham khảo ngoài có được ghi rõ cần Internet?
- [ ] Asset được đóng gói theo quyền sử dụng phù hợp?
- [ ] HTML có `lang="vi"` và `meta charset="utf-8"`?
- [ ] Có `main`, heading, danh sách và link điều hướng đúng ngữ nghĩa?
- [ ] Ảnh thông tin có `alt`, `width` và `height` thích hợp?
- [ ] Form có label và không báo “đã gửi” khi không có backend?
- [ ] Nội dung không phụ thuộc hoàn toàn vào module/JSON?
- [ ] Có fallback khi fetch, CSS, JS và ảnh lỗi?
- [ ] Có `@media print` hoặc đã kiểm tra bản in thực tế?
- [ ] PDF xuất từ browser được kiểm tra riêng, không coi là gói web tương tác?
- [ ] Đã thử bằng bàn phím, zoom và công nghệ hỗ trợ khi có điều kiện?
- [ ] Đã xem Network, Console, Elements và Application khi gặp lỗi?
- [ ] Đã kiểm tra cả `file:` và HTTP với **cùng một cây thư mục**?
- [ ] Không dùng kết quả cache ấm làm bằng chứng offline vĩnh viễn?
- [ ] Có mô tả rõ điều kiện hỗ trợ, browser mục tiêu và các giới hạn của gói?

## 40. Ghi nhớ

- **`file:///.../index.html` là mở tệp; `http://127.0.0.1:8000/index.html` là yêu cầu HTTP** tới một server cục bộ. Cùng dữ liệu nhưng **scheme, origin và API** khác nhau.
- Giải nén gói **đầy đủ**, giữ nguyên folder và mở đúng entry point. Không mặc định file mở từ ZIP preview có đủ mọi đường dẫn phụ.
- **URL tương đối** như `./assets/style.css` thường di động hơn root-relative `/assets/style.css` khi gói nằm trong folder bất kỳ.
- **`<base>` thay URL nền**, nhưng không đổi origin thật. `new URL(ref, document.baseURI)` giúp dự đoán đích.
- **`file:` không phải HTTP origin ổn định**; browser hiện đại thường coi file origins là opaque. `fetch()`, module và storage có thể bị hạn chế ngay cả khi tệp tồn tại.
- **Máy chủ loopback** giúp thử HTML, CSS, JS, JSON và MIME theo mô hình HTTP mà không cần Internet nếu tất cả tệp nằm cục bộ.
- **`localhost` và `127.0.0.1` có thể trỏ cùng máy nhưng khác origin**; port và scheme cũng là thành phần của origin.
- **Secure context không đồng nghĩa mọi API hoạt động.** `file:` có thể được coi là potentially trustworthy, nhưng không được dùng service worker như website HTTP.
- **Không có Internet** khác **server cục bộ đã dừng**. Service worker/cache là một thiết kế riêng, không tự xuất hiện khi chạy `http.server`.
- **Nội dung HTML cốt lõi, heading, link, nhãn và `alt`** giúp tài liệu đọc được khi CSS, ảnh, JS hoặc API lỗi.
- Với mục tiêu in/đọc, có thể dùng `@media print` hoặc PDF, nhưng **bản PDF không phải bản sao của ứng dụng web có tương tác**.
- **Đo và xác minh** bằng URL thật, DevTools và thử nghiệm có kiểm soát; không chỉ nhìn địa chỉ hoặc kết luận từ một lần reload.

**Tài liệu tham khảo:**

- [MDN – Working with files, set up a local testing server](https://developer.mozilla.org/en-US/docs/Learn_web_development/Howto/Tools_and_setup/set_up_a_local_testing_server): vì sao và cách phục vụ tài liệu trên server cục bộ.
- [MDN – Resolving relative references to a URL](https://developer.mozilla.org/en-US/docs/Web/API/URL_API/Resolving_relative_references): `./`, `../`, `/` và cách tạo URL tuyệt đối.
- [MDN – Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy): HTTP origin và file origins.
- [MDN – CORS error: CORS request not HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS/Errors/CORSRequestNotHttp): giới hạn dùng CORS/fetch với file URLs.
- [MDN – Secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts): loopback, `file:` và potentially trustworthy origins.
- [MDN – Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API): registration, cache/offline và secure contexts.
- [MDN – Using Service Workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers): vòng đời, origin/scope và cách thử.
- [MDN – Window.localStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage): lưu trữ theo origin và hạn chế file URLs.
- [MDN – JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules): module và sự khác biệt khi thử từ file.
- [MDN – HTML base element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/base): thay đổi base URL cho tham chiếu tương đối.
- [MDN – HTML img element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): ảnh và văn bản thay thế.
- [MDN – CSS printing](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_media_queries/Printing): `@media print` và hành vi in.
- [Python documentation – http.server](https://docs.python.org/3/library/http.server.html): lệnh server thử nghiệm, `--bind` và cảnh báo không dùng production.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): chuẩn URL, file URL và origin.
- [WHATWG HTML Standard](https://html.spec.whatwg.org/): cú pháp HTML, parsing, media type và phần tử.
- [W3C WAI – Images Tutorial](https://www.w3.org/WAI/tutorials/images/): `alt` và ý nghĩa hình ảnh.
- [W3C WAI – Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): form và nhãn có ngữ nghĩa.
