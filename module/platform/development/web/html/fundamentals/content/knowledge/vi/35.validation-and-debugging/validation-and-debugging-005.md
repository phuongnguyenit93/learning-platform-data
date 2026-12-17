# Kiểm tra liên kết, đường dẫn tương đối và fragment không tồn tại

> **Chương:** Kiểm tra và gỡ lỗi  
> **Phạm vi:** HTML nền tảng (`WEB_HTML`) — xác minh các liên kết `<a href>` dẫn đúng URL, phân giải chính xác đường dẫn tương đối trong từng ngữ cảnh và tìm ra fragment `#...` không khớp phần tử đích. Trọng tâm là cách đọc **HTML source**, **DOM**, **URL đã phân giải** và **Network/HTTP**, để trang điều hướng rõ ràng, có ngữ nghĩa và vẫn sử dụng được khi CSS, JavaScript hoặc tài nguyên khác tải chậm hay gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **link không có đích**, **URL bị phân giải sai**, **tài nguyên trả lỗi** và **fragment không có phần tử tương ứng**.
2. Giải thích vai trò của `href`, document URL, document base URL và phần tử `<base>`.
3. Tính URL kết quả từ `./`, `../`, đường dẫn bắt đầu bằng `/`, URL tuyệt đối, query và fragment.
4. Nhận ra sự khác biệt quan trọng giữa URL kết thúc bằng dấu `/` và URL không có dấu `/` cuối.
5. Kiểm tra `id` duy nhất, đúng chữ hoa/thường, không chứa ASCII whitespace, và các liên kết `#fragment`.
6. Giải thích tại sao fragment thường **không được gửi trong HTTP request** và tại sao server trả 200 vẫn chưa chứng minh liên kết tới mục trong trang hoạt động.
7. Dùng DevTools **Elements**, **Network**, **Console**, **View Source** và `new URL()` để lần theo lỗi.
8. Viết một đoạn JavaScript **kiểm tra sơ bộ** các fragment cùng tài liệu, đồng thời hiểu giới hạn của trình kiểm tra đó.
9. Nhận diện các lỗi do `<base>`, redirect, server cấu hình sai, đường dẫn trên môi trường triển khai dưới thư mục con và SPA chỉ hoạt động khi JavaScript chạy.
10. Thiết kế cấu trúc điều hướng HTML có liên kết thật và khả năng dùng khi CSS hoặc JavaScript không tải.
11. Lập ma trận kiểm thử có **đầu vào, kết quả mong đợi, bằng chứng kiểm tra, nguyên nhân và cách sửa**.

## 2. Một liên kết “hỏng” có thể hỏng ở nhiều tầng

Cho một trang tài liệu:

~~~html
<nav aria-label="Các mục bài học">
  <a href="bai-2.html">Bài tiếp theo</a>
  <a href="#vi-du">Đến ví dụ</a>
  <a href="/tai-nguyen/cheatsheet.pdf">Tải tài liệu</a>
</nav>
~~~

Người dùng báo rằng cả ba liên kết đều “không tới đúng chỗ”. Không nên ngay lập tức sửa chúng theo cùng một cách.

| Biểu hiện | Khả năng cần kiểm tra | Nơi kiểm tra đầu tiên |
| --- | --- | --- |
| “Bài tiếp theo” mở URL sai thư mục | Phân giải đường dẫn tương đối dựa trên URL trang hiện tại, có thể bị `<base>` thay đổi | DOM `a.href`, `document.baseURI` |
| “Đến ví dụ” không cuộn tới đâu | Thiếu `id="vi-du"`, sai tên, trùng ID hoặc đích bị ảnh hưởng bởi CSS/JS | Elements, `getElementById()` |
| PDF mở trang 404 | URL đúng cú pháp nhưng server không có tài nguyên tại URL đó | Network, response status |
| Click dẫn tới trang đăng nhập | Redirect, quyền truy cập hoặc phiên người dùng | Network redirects, URL cuối |
| Link chạy trên localhost nhưng lỗi sau deploy | Base path, case sensitivity, reverse proxy, rewrite, cấu hình server | URL môi trường triển khai, Network |
| Nhấn link thấy trang nhưng không có nội dung mong đợi | Server trả fallback HTML (có thể HTTP 200) hoặc trang đích chưa render | Network Response, DOM, title |
| Có fragment trên URL nhưng mục không được nhấn mạnh | Không có target khớp, target không hiển thị hoặc style/scroll behavior | `:target`, Elements, Computed |

**Nguyên tắc:** phân biệt ba bước **phân giải URL → tải/chuyển tài liệu → tìm vị trí fragment**. Một bước đúng không bảo đảm các bước sau đúng.

### 2.1. Sơ đồ gỡ lỗi

~~~text
<a href="..."> trong HTML/DOM
            |
            v
Đọc giá trị href gốc và document.baseURI
            |
            v
Phân giải thành URL tuyệt đối
            |
            +-- URL sai path/query/origin?
            |      └─ Sửa relative path, base URL hoặc routing
            |
            v
Điều hướng tới URL đích (nếu cần request)
            |
            +-- Request 404/403/500/redirect sai?
            |      └─ Sửa server, quyền, file đích hoặc rewrite
            |
            v
Tài liệu đích đã có đúng nội dung?
            |
            +-- Sai trang, app shell trống, lỗi JS?
            |      └─ Sửa bản HTML hoặc cơ chế render
            |
            v
Có fragment #muc?
            |
            +-- Không ──> Kiểm thử điều hướng hoàn tất
            |
            +-- Có ────> Tài liệu đích có target tương ứng?
                            |
                            +-- Không ──> Sửa ID hoặc href
                            |
                            +-- Có ────> Kiểm tra cuộn/focus/
                                         CSS sticky header/visibility
~~~

Sơ đồ là **mô hình thực hành**, không thay cho toàn bộ thuật toán điều hướng HTML hay xử lý URL/fragment trong WHATWG standards.

## 3. `<a>` phải có `href` có ý nghĩa khi dùng để điều hướng

### 3.1. Liên kết thật

~~~html
<a href="/khoa-hoc/html/">Mở khóa học HTML</a>
~~~

`<a href>` biểu thị một **hyperlink** và có hành vi điều hướng native. Người dùng có thể kích hoạt bằng chuột, bàn phím hoặc mở URL trong tab riêng theo lựa chọn của họ.

### 3.2. Phần tử `a` không có `href` không phải một hyperlink

~~~html
<!-- Không có đích điều hướng. -->
<a>Bài tiếp theo</a>
~~~

Đây là một phần tử `a` không có thuộc tính `href`, **không tương đương với một link hoạt động**. Không nên dùng nó thay cho văn bản nhấn mạnh hoặc nút bấm.

Nếu cần hành động tại chỗ, dùng `button`:

~~~html
<button type="button">Hiện lời giải</button>
~~~

Nếu cần mở tài liệu, dùng anchor có `href` thật.

### 3.3. `href="#"` không phải placeholder vô hại

~~~html
<a href="#">Xem bài học</a>
~~~

Đích `#` là một **fragment rỗng**, thông thường điều hướng tới **đầu tài liệu**. Vì vậy:

- Click có thể thay đổi URL/history hoặc vị trí cuộn.
- Không đưa người dùng tới bài học như nhãn hứa hẹn.
- Không phải thay thế tốt khi tài nguyên chưa có.
- Nếu thêm `onclick` và JavaScript lỗi, hành vi fallback có thể chỉ là nhảy đầu trang.

Viết đúng đích:

~~~html
<a href="/bai-hoc/html-co-ban">Xem bài HTML cơ bản</a>
~~~

Nếu mục tiêu là bật/tắt một đoạn giải thích không cần JS, cân nhắc `<details><summary>...` thay vì link giả.

### 3.4. `href=""` không có nghĩa “không làm gì”

~~~html
<a href="">Tải lại trang này?</a>
~~~

Chuỗi URL rỗng được giải quyết dựa trên **base URL** của tài liệu; trong trường hợp thông thường không có `<base>`, nó trỏ tới tài liệu hiện tại theo cơ chế phân giải URL, không phải một giá trị null. Với `<base href>`, kết quả có thể **không còn là URL tài liệu hiện tại**.

Không dùng `href=""` để làm menu giả hoặc hành động chỉ chạy script.

### 3.5. Tên liên kết là một phần của kiểm thử

Không tốt:

~~~html
<a href="/huong-dan/form">Bấm vào đây</a>
~~~

Tốt hơn:

~~~html
<a href="/huong-dan/form">Hướng dẫn biểu mẫu HTML</a>
~~~

Đoạn thứ hai tốt hơn vì tên liên kết mô tả mục đích. Khi kiểm thử, kiểm tra cả đích kỹ thuật lẫn khả năng người dùng hiểu link khi nó xuất hiện trong danh sách liên kết của trình đọc màn hình.

## 4. URL tuyệt đối, tương đối và fragment: cách browser hiểu

Giả sử tài liệu hiện tại được phục vụ tại:

~~~text
https://hoc.example.test/khoa/html/bai/intro.html
~~~

Đây là **URL giả định dùng cho bài học**, không phải dịch vụ thật cần truy cập.

### 4.1. Bảng phân giải URL

| `href` trong source HTML | URL kết quả dựa trên tài liệu giả định | Giải thích |
| --- | --- | --- |
| `bai-2.html` | `https://hoc.example.test/khoa/html/bai/bai-2.html` | Tương đối với thư mục chứa `intro.html`. |
| `./bai-2.html` | `https://hoc.example.test/khoa/html/bai/bai-2.html` | `./` chỉ thư mục hiện tại. |
| `../index.html` | `https://hoc.example.test/khoa/html/index.html` | Lên một thư mục từ `/bai/`. |
| `../../index.html` | `https://hoc.example.test/khoa/index.html` | Lên hai thư mục. |
| `/bai-2.html` | `https://hoc.example.test/bai-2.html` | Bắt đầu ở **root của origin**, không phải root của khóa học. |
| `/khoa/html/bai/bai-2.html` | `https://hoc.example.test/khoa/html/bai/bai-2.html` | Đường dẫn bắt đầu từ root của origin. |
| `#vi-du` | `https://hoc.example.test/khoa/html/bai/intro.html#vi-du` | Fragment trong chính tài liệu hiện tại. |
| `?che-do=ngan` | `https://hoc.example.test/khoa/html/bai/intro.html?che-do=ngan` | Giữ path, thay query. |
| `?che-do=ngan#vi-du` | `https://hoc.example.test/khoa/html/bai/intro.html?che-do=ngan#vi-du` | Có query và fragment. |
| `https://developer.mozilla.org/` | Chính URL đó | URL tuyệt đối có scheme và host riêng. |
| `//cdn.example.test/tai-lieu` | `https://cdn.example.test/tai-lieu` | Scheme-relative, kế thừa scheme `https:` từ base. |

**Chú ý:** URL được tạo từ thuật toán phân giải, **không phải** nối hai chuỗi bằng tay. Bằng chứng nhanh nhất là `new URL(href, baseURI)`.

### 4.2. Dùng `new URL()` để kiểm tra trước khi sửa

Trong Console:

~~~js
const base = "https://hoc.example.test/khoa/html/bai/intro.html";

console.log(new URL("bai-2.html", base).href);
// https://hoc.example.test/khoa/html/bai/bai-2.html

console.log(new URL("../index.html", base).href);
// https://hoc.example.test/khoa/html/index.html

console.log(new URL("/bai-2.html", base).href);
// https://hoc.example.test/bai-2.html

console.log(new URL("#vi-du", base).href);
// https://hoc.example.test/khoa/html/bai/intro.html#vi-du
~~~

Đoạn mã chỉ **tính URL**. Nó **không gửi request** và không chứng minh tài nguyên tồn tại ở đích.

### 4.3. Đường dẫn bắt đầu bằng dấu `/` không phải “tương đối với thư mục đang làm”

Đây là lỗi quan trọng khi website được host dưới thư mục con:

~~~html
<!-- URL tuyệt đối theo root origin. -->
<a href="/assets/so-do.svg">Xem sơ đồ</a>
~~~

Nếu website đang được triển khai tại:

~~~text
https://hoc.example.test/khoa/html/
~~~

thì `/assets/so-do.svg` vẫn trỏ tới:

~~~text
https://hoc.example.test/assets/so-do.svg
~~~

**Không tự động** trỏ tới:

~~~text
https://hoc.example.test/khoa/html/assets/so-do.svg
~~~

Nếu các asset nằm trong thư mục riêng của khóa học, cân nhắc `assets/so-do.svg` trong **đúng base URL**, hoặc dùng path bắt đầu từ root có đầy đủ prefix `/khoa/html/assets/so-do.svg`.

### 4.4. `../` lên một mức — nhưng mức nào?

Giả sử hiện tại:

~~~text
https://hoc.example.test/khoa/html/bai/intro.html
~~~

Thư mục tham chiếu của tài liệu là:

~~~text
https://hoc.example.test/khoa/html/bai/
~~~

Nên:

~~~html
<a href="../index.html">Về trang HTML</a>
~~~

sẽ đi tới `/khoa/html/index.html`.

Nhưng nếu URL tài liệu thực sự là:

~~~text
https://hoc.example.test/khoa/html/bai/
~~~

thì `../index.html` vẫn đi tới `/khoa/html/index.html`. Kết quả giống **vì vị trí thư mục của hai base** trùng nhau; đừng suy rằng URL nào chứa “bai” cũng cho cùng kết quả.

### 4.5. Nên dùng URL tuyệt đối ở đâu?

URL tuyệt đối hữu ích khi link sang website khác hoặc cần mô tả một tài nguyên **không phụ thuộc vị trí tài liệu nguồn**:

~~~html
<a href="https://www.w3.org/WAI/">Tài liệu W3C WAI</a>
~~~

Đối với link nội bộ, URL tương đối hoặc root-relative đều có thể phù hợp. Hãy quyết định theo **cấu trúc deploy thực tế**, không chỉ theo chỗ bạn lưu tệp khi đang phát triển.

## 5. Dấu `/` cuối: lỗi một ký tự làm thay đổi mọi URL tương đối

Hai URL có vẻ cùng chỉ một “thư mục”:

~~~text
https://hoc.example.test/khoa/html/bai
https://hoc.example.test/khoa/html/bai/
~~~

Nhưng **đối với URL resolution**, chúng **không tương đương**.

### 5.1. Khi base URL không kết thúc bằng `/`

~~~js
new URL("tiep.html", "https://hoc.example.test/khoa/html/bai").href;
// "https://hoc.example.test/khoa/html/tiep.html"
~~~

Thuật toán coi đoạn cuối `bai` là segment có vai trò giống tên tệp, nên lấy thư mục hiện tại là `/khoa/html/`.

### 5.2. Khi base URL kết thúc bằng `/`

~~~js
new URL("tiep.html", "https://hoc.example.test/khoa/html/bai/").href;
// "https://hoc.example.test/khoa/html/bai/tiep.html"
~~~

Ở đây thư mục hiện tại là `/khoa/html/bai/`.

### 5.3. Bảng thử trailing slash

| Base | Reference | Kết quả |
| --- | --- | --- |
| `https://hoc.example.test/docs` | `chap-2.html` | `https://hoc.example.test/chap-2.html` |
| `https://hoc.example.test/docs/` | `chap-2.html` | `https://hoc.example.test/docs/chap-2.html` |
| `https://hoc.example.test/docs/index.html` | `chap-2.html` | `https://hoc.example.test/docs/chap-2.html` |
| `https://hoc.example.test/docs/topic` | `../assets/a.svg` | `https://hoc.example.test/assets/a.svg` |
| `https://hoc.example.test/docs/topic/` | `../assets/a.svg` | `https://hoc.example.test/docs/assets/a.svg` |

### 5.4. Phân biệt URL resolution với server routing

Server **có thể** tự redirect `/docs` sang `/docs/` (ví dụ 301/308) hoặc phục vụ cùng một HTML cho cả hai URL mà không redirect. Hành vi này phụ thuộc cấu hình server.

Nếu server phục vụ nội dung giống nhau mà **không chuẩn hóa trailing slash**, các link tương đối trong tài liệu có thể chỉ đúng ở một URL:

~~~html
<a href="chap-2.html">Chương 2</a>
~~~

Đây là lỗi triển khai cần xử lý bằng **URL chuẩn hóa, redirect phù hợp, cấu trúc link rõ ràng và kiểm thử cả URL có/không có slash**. Không có quy tắc “trình duyệt sẽ tự hiểu đây là thư mục thật trên ổ đĩa” để sửa URL sai.

### 5.5. Phân giải URL không kiểm tra file system

`new URL()` không cần biết `chap-2.html` có nằm trên ổ đĩa server hay không. Thuật toán hoạt động **trên chuỗi URL**.

Muốn biết đường dẫn thật sự truy cập được, cần:

- Request qua server.
- Kiểm tra HTTP status và response.
- Kiểm tra quyền/cấu hình rewrite khi có.
- Xác minh nội dung đích, không chỉ kết quả 200.

## 6. Phần tử `<base>`: một dòng có thể làm lệch tất cả liên kết tương đối

Trong `head`, phần tử `<base href="...">` có thể xác định **document base URL** dùng để phân giải các tham chiếu tương đối trong tài liệu.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <base href="https://hoc.example.test/tai-lieu/">
    <title>Trang hướng dẫn</title>
  </head>
  <body>
    <a href="bai-2.html">Bài 2</a>
  </body>
</html>
~~~

Với base đó, link `bai-2.html` phân giải thành:

~~~text
https://hoc.example.test/tai-lieu/bai-2.html
~~~

**Không nhất thiết** dựa trên URL mà người dùng thấy ở thanh địa chỉ. Đó là lý do mỗi khi đường dẫn tương đối bỗng “nhảy sang thư mục khác”, hãy kiểm tra `<base>`.

### 6.1. Hai giá trị phải đọc khi gỡ lỗi

~~~js
console.log("URL tài liệu:", document.URL);
console.log("Base URL:", document.baseURI);
~~~

- `document.URL` liên quan tới URL của tài liệu.
- `document.baseURI` là base URL hiệu lực theo mô hình DOM, có thể chịu tác động của phần tử `base`.

Không nên tự giả định hai giá trị này luôn bằng nhau.

### 6.2. `getAttribute("href")` khác `link.href`

~~~html
<a id="tai-lieu" href="chuong-2.html">Chương 2</a>
~~~

~~~js
const a = document.getElementById("tai-lieu");

console.log(a.getAttribute("href"));
// "chuong-2.html" — giá trị thuộc tính trong DOM.

console.log(a.href);
// URL tuyệt đối được phân giải theo base URL hiệu lực.

console.log(new URL(a.getAttribute("href"), document.baseURI).href);
// Cách kiểm tra kết quả phân giải tường minh.
~~~

**Quan trọng:** `getAttribute()` lấy **giá trị thuộc tính hiện có trong DOM** (đã được HTML parser xử lý character references nếu có), không cam kết khôi phục nguyên byte của HTML source. Nếu JavaScript đã thay đổi thuộc tính, nó còn có thể khác nội dung ban đầu.

### 6.3. `<base>` cũng ảnh hưởng liên kết chỉ có fragment

Một bẫy lớn:

~~~html
<head>
  <base href="https://hoc.example.test/tai-lieu/">
</head>
<body>
  <a href="#faq">Đến FAQ</a>
  <section id="faq">Câu hỏi thường gặp</section>
</body>
~~~

Ngay cả khi `#faq` là fragment, URL link vẫn phân giải theo base thành:

~~~text
https://hoc.example.test/tai-lieu/#faq
~~~

Nếu tài liệu hiện tại đang ở `https://hoc.example.test/khoa/html/bai.html`, link này **không nhất thiết điều hướng trong tài liệu hiện tại**. Trình duyệt có thể phải chuyển sang URL khác trước khi xử lý fragment.

Khi dùng `<base>`, có thể phải viết **đường dẫn tài liệu tường minh kèm fragment**:

~~~html
<a href="/khoa/html/bai.html#faq">Đến FAQ trong bài hiện tại</a>
~~~

hoặc cân nhắc **không dùng `<base>`** nếu lợi ích không đủ lớn so với rủi ro nhầm đường dẫn.

### 6.4. `<base target>` cũng ảnh hưởng ngữ cảnh mở liên kết

~~~html
<base target="_blank">
~~~

Nếu tài liệu có base target như trên, những liên kết không khai báo target riêng có thể được mở ở ngữ cảnh mới. Người dùng có thể báo “mọi link đều mở tab mới” dù không nhìn thấy `target` trên từng anchor.

Khi gỡ lỗi:

1. Kiểm tra `<base href>` nếu URL cuối sai.
2. Kiểm tra `<base target>` nếu cách mở link bất ngờ.
3. Kiểm tra `target` riêng trên từng link.
4. Không lẫn mục tiêu bảo mật opener với việc phân giải path.

### 6.5. Chỉ khai báo base có chủ đích

Theo quy tắc HTML, **chỉ `href` đầu tiên và `target` đầu tiên** trong các phần tử `base` tương ứng được áp dụng cho tài liệu. Không tạo nhiều thẻ base để “đổi thư mục theo section”.

Ví dụ nên tránh:

~~~html
<head>
  <base href="/khoa-1/">
  <base href="/khoa-2/">
</head>
~~~

Bạn không thể mong link trong phần nội dung sau dùng `/khoa-2/` chỉ vì thẻ base thứ hai tồn tại.

### 6.6. Tương đối với base của tài liệu khác tương đối với đường dẫn trên ổ đĩa

Khi website có build pipeline, một tệp HTML có thể được viết ở:

~~~text
source/pages/intro.html
~~~

nhưng URL sau triển khai lại là:

~~~text
https://hoc.example.test/docs/getting-started/
~~~

Trình duyệt phân giải link theo **URL tài liệu trên web và base URL**, không theo nơi tệp source nằm trong dự án.

Do đó, phải chạy bài kiểm thử trên **URL của môi trường triển khai**, không chỉ click file local rồi suy kết quả là tương đương.

## 7. Fragment: phần sau `#` được xử lý khác path và query

Xét URL:

~~~text
https://hoc.example.test/khoa/html/intro.html?lang=vi#vi-du
~~~

Nó có thể được chia thành:

~~~text
scheme:   https
host:     hoc.example.test
pathname: /khoa/html/intro.html
query:    ?lang=vi
fragment: #vi-du
~~~

**Fragment không được gửi như một phần HTTP request target** đến server khi lấy tài nguyên. Nó được trình duyệt hoặc ứng dụng xử lý ở phía client theo loại tài liệu/đặc tả tương ứng.

### 7.1. Một liên kết tới phần tử có `id`

~~~html
<nav aria-label="Nội dung bài">
  <a href="#vi-du">Đến ví dụ</a>
</nav>

<main>
  <h1>Học HTML</h1>

  <section id="vi-du">
    <h2>Ví dụ</h2>
    <p>Đây là phần được chỉ định bởi fragment.</p>
  </section>
</main>
~~~

Khi kích hoạt `href="#vi-du"`, trình duyệt có thể cuộn/điều hướng tới element `id="vi-du"`. Điều này không yêu cầu JavaScript.

### 7.2. Fragment không tạo ID

~~~html
<a href="#loi-giai">Đến lời giải</a>
<section>
  <h2>Lời giải</h2>
</section>
~~~

Link có `#loi-giai` nhưng section **không có ID**. Trình duyệt không tự suy `id` từ heading hay từ nhãn link. Sửa:

~~~html
<a href="#loi-giai">Đến lời giải</a>
<section id="loi-giai">
  <h2>Lời giải</h2>
</section>
~~~

### 7.3. `id` phân biệt chữ hoa/chữ thường khi khớp

~~~html
<a href="#BaiTap">Đến bài tập</a>
<section id="baitap">
  <h2>Bài tập</h2>
</section>
~~~

`BaiTap` và `baitap` **không phải cùng chuỗi ID**. Đừng dựa vào quy tắc tên thẻ HTML không phân biệt ASCII case để suy rằng fragment cũng không phân biệt hoa/thường.

Sửa bằng cách thống nhất:

~~~html
<a href="#bai-tap">Đến bài tập</a>
<section id="bai-tap">
  <h2>Bài tập</h2>
</section>
~~~

### 7.4. ID phải duy nhất trong tài liệu

Không tốt:

~~~html
<section id="ket-qua"><h2>Kết quả phần A</h2></section>
<section id="ket-qua"><h2>Kết quả phần B</h2></section>
~~~

Cả hai cùng `id="ket-qua"`. Với `#ket-qua`, browser có thể chọn **phần tử đầu tiên theo thứ tự cây** ở những quy tắc tìm đích tương ứng, làm người dùng đến sai mục. Duplicate IDs còn phá quan hệ `label for`, `aria-labelledby` hoặc selector/script dựa trên ID.

Sửa bằng hai ID khác nhau:

~~~html
<section id="ket-qua-a"><h2>Kết quả phần A</h2></section>
<section id="ket-qua-b"><h2>Kết quả phần B</h2></section>
~~~

### 7.5. Không dùng khoảng trắng ASCII trong ID

Ví dụ không conforming:

~~~html
<h2 id="muc gioi thieu">Giới thiệu</h2>
~~~

Giá trị `id` phải **không rỗng và không chứa ASCII whitespace** theo quy tắc tác giả HTML. Không dùng:

~~~html
<a href="#muc gioi thieu">Đến giới thiệu</a>
~~~

Thay bằng slug ổn định:

~~~html
<a href="#muc-gioi-thieu">Đến giới thiệu</a>
<h2 id="muc-gioi-thieu">Giới thiệu</h2>
~~~

**Lưu ý:** ID có thể chứa nhiều ký tự Unicode hoặc ký tự đặc biệt không phải whitespace; việc chúng có hợp lệ trong HTML không có nghĩa tiện viết CSS selector bằng tay. Dùng ID ngắn, ổn định, dễ gõ thường giảm lỗi.

### 7.6. `name` trên anchor là cách lịch sử, nên ưu tiên `id`

Trong HTML có trường hợp fragment hỗ trợ những anchor dùng `name` từ tài liệu cũ:

~~~html
<a name="chuong-cu"></a>
~~~

Để viết trang mới, ưu tiên một phần tử mang ý nghĩa nội dung:

~~~html
<h2 id="chuong-cu">Chương cũ</h2>
~~~

Không nên tạo các anchor rỗng chỉ vì cần cuộn nếu heading/section đã có thể mang ID.

### 7.7. `href="#"` và `href="#top"` có trường hợp đặc biệt

`#` là fragment rỗng, thường yêu cầu đưa người dùng tới đầu tài liệu. Ngoài ra, khi fragment `top` không có đích element/anchor phù hợp, HTML còn có xử lý đặc biệt cho `top` trong thuật toán điều hướng fragment.

Vì vậy, đừng viết một công cụ kiểm tra kiểu “không tìm thấy `id=top` thì `#top` chắc chắn hỏng” mà không nêu ngoại lệ. Để dễ hiểu và tránh phụ thuộc cơ chế đặc biệt, vẫn nên tạo đích tường minh:

~~~html
<header id="dau-trang">
  <h1>Khóa học HTML</h1>
</header>
<a href="#dau-trang">Quay lại đầu trang</a>
~~~

### 7.8. Fragment từ URL **không** nhất thiết phải là HTML `id`

Đối với tài liệu HTML thông thường, fragment hay dùng để nhận dạng phần tử. Nhưng URL fragment có semantics tùy **media type và tính năng trình duyệt**.

Ví dụ:

- `#muc-a`: thường trỏ đến element `id="muc-a"`.
- `#:~:text=...`: **text fragment** ở trình duyệt hỗ trợ, không phải ID nguyên văn có tên `:~:text=...`.
- `#t=10,20`: có thể mang ý nghĩa media fragment với tài nguyên media.

Một link checker chỉ nhìn mọi chuỗi sau dấu `#` rồi gọi `getElementById()` sẽ **báo sai** cho những cơ chế đặc biệt. Phải xác định đang kiểm tra **fragment HTML theo ID** hay một cơ chế khác.

### 7.9. Fragment trong URL không do server tự xử lý thành heading

Nếu URL:

~~~text
https://hoc.example.test/intro.html#khong-ton-tai
~~~

được mở và server trả HTML của `intro.html` với status 200, điều đó **không chứng minh** có phần tử `id="khong-ton-tai"`. Phần sau dấu `#` không nằm trong HTTP request thông thường, nên một máy chủ có thể không biết fragment người dùng muốn đến.

**Vì thế phải kiểm tra thêm DOM của tài liệu đích.**

## 8. Unicode, percent-encoding và cách so khớp fragment

Không phải tất cả ID đều là ASCII. Một trang tiếng Việt có thể dùng:

~~~html
<h2 id="giới-thiệu">Giới thiệu</h2>
~~~

Một URL tới heading này có thể chứa các ký tự UTF-8 đã được **percent-encode** trong fragment, ví dụ chuỗi fragment được biểu diễn bằng các byte escape.

### 8.1. `URL.hash` thường giữ percent-encoded fragment

~~~js
const u = new URL("https://hoc.example.test/intro.html#gi%E1%BB%9Bi-thi%E1%BB%87u");

console.log(u.hash);
// "#gi%E1%BB%9Bi-thi%E1%BB%87u"

console.log(decodeURIComponent(u.hash.slice(1)));
// "giới-thiệu"
~~~

Theo URL API, khi **đọc** thuộc tính `hash`, giá trị không tự được percent-decode. Đây là bẫy trong những hàm kiểm tra ID tự viết.

### 8.2. Dùng `getElementById()` với một giá trị ID đã hiểu đúng

~~~js
const id = "giới-thiệu";
const target = document.getElementById(id);

console.log(target !== null);
~~~

`getElementById()` nhận một **chuỗi ID**, không nhận một CSS selector. Vì vậy đừng vô tình truyền vào `"#giới-thiệu"` hoặc dãy `"%E1..."` rồi mong nó tự làm bước giải mã.

### 8.3. Mã hóa Unicode cần nhất quán

Hai chuỗi có thể hiển thị giống nhau nhưng chứa các chuỗi code point khác nhau (chẳng hạn chữ có dấu được biểu diễn bằng ký tự dựng sẵn hoặc ký tự nền cộng dấu kết hợp).

Nếu `id` và fragment do hai hệ thống khác nhau tạo ra, hãy kiểm tra:

- Chuỗi Unicode thực tế.
- Cách slug được chuẩn hóa.
- Percent-encoding khi tạo URL.
- Có vô tình thay dấu gạch ngang hoặc loại bỏ dấu tiếng Việt không.

**Khuyến nghị thực dụng:** dùng slug ASCII nhất quán, chẳng hạn `id="gioi-thieu"`, khi không cần giữ chữ có dấu trong chính ID. Đây là **quy ước giảm lỗi**, không phải quy tắc cấm Unicode trong `id`.

### 8.4. `decodeURIComponent()` có thể ném lỗi

~~~js
try {
  console.log(decodeURIComponent("%E0%A4%A"));
} catch (error) {
  console.log("Chuỗi percent-encoding không hợp lệ.");
}
~~~

Nếu viết link checker cho URL không tin cậy, cần xử lý mã hóa sai thay vì làm công cụ tự dừng bởi `URIError`.

### 8.5. Kết quả của checker đơn giản là **ước lượng**, không phải bản sao mọi bước của HTML Standard

HTML Standard có thuật toán xử lý **đích fragment** với cả trường hợp tra cứu fragment nguyên bản/đã decode và các ngoại lệ nhất định. Một script thử nghiệm `decodeURIComponent(url.hash.slice(1))` rồi `getElementById()` sẽ hữu ích cho nhiều ID phổ biến nhưng **không khớp toàn bộ thuật toán trình duyệt**.

Đặc biệt cần chú ý:

- Fragment raw chứa dấu phần trăm literal trong ID.
- Anchor legacy `name`.
- Fragment rỗng hoặc `top`.
- Text fragment/selector đặc biệt.
- Phần tử trong tài liệu nhúng hoặc Shadow DOM.

Vì vậy, khi checker nói “không tìm thấy”, phải xem đây là **phát hiện cần xác minh**. Bước xác nhận cuối là thao tác trình duyệt thực và đối chiếu DOM.

## 9. Fragment hợp lệ nhưng vẫn “không cuộn tới đúng chỗ”

Không phải mọi lỗi nhìn như fragment không tồn tại đều do sai `id`.

### 9.1. Header cố định che mục tiêu

Ví dụ:

~~~html
<a href="#muc-3">Đến mục 3</a>
<section id="muc-3">
  <h2>Mục 3</h2>
  <p>Nội dung của mục này.</p>
</section>
~~~

Nếu trang có sticky/fixed header lớn, browser có thể cuộn tới đúng mục nhưng heading bị che. Khi đó hãy kiểm tra computed styles và cân nhắc:

~~~css
[id] {
  scroll-margin-top: 5rem;
}
~~~

Giá trị `5rem` là ví dụ; cần khớp chiều cao header/thiết kế thật. **CSS trên điều chỉnh vị trí cuộn**, không sửa ID sai hoặc request 404.

### 9.2. Target bị ẩn

Nếu:

~~~html
<section id="loi-giai" hidden>
  <h2>Lời giải</h2>
</section>
~~~

người dùng có thể không thấy nội dung như mong đợi. Trình duyệt hiện đại có những cơ chế và thuật toán liên quan tới **reveal targets**, `hidden="until-found"` hoặc chi tiết `details`, nhưng không nên suy rằng mọi trường hợp ẩn bằng CSS/HTML **đều sẽ tự hiện** chỉ vì fragment khớp.

Khi gỡ lỗi:

1. Xác nhận `document.getElementById("loi-giai")` trả element.
2. Kiểm tra `hidden`, `display:none`, `visibility`, `content-visibility` và ancestor.
3. Kiểm tra khả năng trình duyệt đưa target vào viewport trong ngữ cảnh thực tế.
4. Nếu app có cơ chế ẩn/hiện, đồng bộ trạng thái với fragment khi cần.

**Đừng sửa bằng cách xóa ID** — nó vốn đang đúng.

### 9.3. Fragment được tạo trước khi nội dung động xuất hiện

Giả sử trang được mở bằng:

~~~text
https://hoc.example.test/bai.html#bai-tap-2
~~~

nhưng `id="bai-tap-2"` chỉ được tạo sau khi một request API kết thúc. Tại một thời điểm nào đó khi browser cố xác định fragment, element có thể **chưa tồn tại**.

Một số trình duyệt có thể thử lại ở các giai đoạn khác nhau, nhưng **không nên thiết kế tính năng cốt lõi phụ thuộc vào suy đoán thời điểm tự cuộn**. Tốt hơn:

- Đặt heading/section chính trong HTML từ đầu.
- Nếu nội dung buộc tạo động, xử lý lúc dữ liệu thực sự có và có phương án điều hướng rõ.
- Xác nhận không tạo duplicate IDs sau mỗi lần render.
- Đừng yêu cầu script chỉ để mở những mục nội dung vốn có thể có trong HTML.

### 9.4. SPA router có thể “giữ nguyên URL nhưng không tạo đúng DOM”

Một ứng dụng client-side có thể:

1. Nhận URL `/bai.html#vi-du`.
2. Render vùng `#app` trống ban đầu.
3. Chạy router và component.
4. Chỉ sau đó tạo element `id="vi-du"`.

Nếu script bị chặn, trang có thể trống; fragment không có đích. Nếu script chạy lỗi, cũng có thể không tạo target. Đây là vấn đề **progressive enhancement và vòng đời render**, không chỉ cú pháp `href`.

### 9.5. Thay đổi lịch sử bằng JS có thể bỏ lỡ thao tác cuộn

~~~js
history.pushState({}, "", "#chi-tiet");
~~~

Thao tác này thay URL/history theo API nhưng không nên được xem như một lệnh “bắt buộc cuộn tới ID tương ứng” trong mọi ngữ cảnh. Nếu tính năng dùng History API, cần **quản lý điều hướng, focus và cuộn** có chủ đích.

Nếu chỉ cần link tới đoạn HTML, anchor native:

~~~html
<a href="#chi-tiet">Đến chi tiết</a>
~~~

thường đơn giản và chịu lỗi hơn.

### 9.6. Fragment đích ở tài liệu khác

~~~html
<a href="chuong-2.html#vi-du">Xem ví dụ ở chương 2</a>
~~~

Ở đây cần **hai điều kiện**:

1. `chuong-2.html` được phân giải và tải đúng.
2. Tài liệu `chuong-2.html` thật sự có `id="vi-du"`.

Kiểm tra `document.getElementById("vi-du")` trên **trang nguồn** không chứng minh điều kiện 2. Phải mở trang đích hoặc phân tích tài liệu đích theo quyền và ngữ cảnh được phép.

## 10. Quy trình dùng DevTools để xác định lỗi

### 10.1. Bước 1 — kiểm tra anchor thực sự có gì trong DOM

Giả sử đoạn HTML:

~~~html
<a id="link-bi-loi" href="../bai-2.html#vi-du">Mở ví dụ</a>
~~~

Mở DevTools, tab **Elements**, chọn anchor. Ở Console:

~~~js
const a = document.getElementById("link-bi-loi");

console.log("href trong DOM:", a.getAttribute("href"));
console.log("URL cuối:", a.href);
console.log("baseURI:", document.baseURI);
console.log("document.URL:", document.URL);
~~~

Phân biệt:

- `getAttribute("href")`: giá trị thuộc tính đang có trong DOM.
- `a.href`: URL tuyệt đối đã được phân giải.
- `document.baseURI`: ngữ cảnh base có thể bị `<base>` thay đổi.
- `document.URL`: URL của tài liệu bạn đang kiểm tra.

**Không sửa ngay** khi chỉ nhìn source thấy `../`. Trước tiên cần biết URL đích thật mà browser đang tính.

### 10.2. Bước 2 — phân tích URL thành từng phần

~~~js
const a = document.getElementById("link-bi-loi");
const url = new URL(a.href);

console.table({
  origin: url.origin,
  pathname: url.pathname,
  search: url.search,
  hash: url.hash,
});
~~~

Kết quả cho biết:

1. Có chuyển tới origin khác ngoài dự kiến không?
2. Path có đi lên quá nhiều thư mục không?
3. Có mất prefix triển khai dưới thư mục con không?
4. Query có vô tình thay đổi không?
5. Fragment có đúng cú pháp như mong muốn không?

### 10.3. Bước 3 — nếu tài nguyên phải được tải, xem Network

Trong DevTools **Network**:

1. Bật **Preserve log** nếu việc điều hướng làm mất lịch sử request của tab hiện tại.
2. Kích hoạt liên kết.
3. Kiểm tra **Request URL** sau phân giải.
4. Kiểm tra **Status Code** và chuỗi redirect nếu có.
5. Kiểm tra **Response headers**, Content-Type và nội dung phản hồi khi cần.
6. Kiểm tra URL cuối trên thanh địa chỉ.

Nhớ rằng các devtools/browsers có thể hiển thị các request của tab mới khác với request trong tab cũ. Khi `target="_blank"` mở ngữ cảnh mới, mở DevTools của **tab đích** hoặc dùng công cụ/server logs thích hợp.

### 10.4. Bước 4 — không xem HTTP 200 là “fragment đúng”

Giả sử request:

~~~http
GET /khoa/html/bai-2.html HTTP/1.1
Host: hoc.example.test
~~~

Server trả 200 với body:

~~~html
<!doctype html>
<html lang="vi">
  <body>
    <h1>Bài học 2</h1>
    <p>Trang này chưa có ví dụ.</p>
  </body>
</html>
~~~

Nếu người dùng đi tới:

~~~text
https://hoc.example.test/khoa/html/bai-2.html#vi-du
~~~

thì response 200 **không nói lên** `#vi-du` có đúng. Phải xem DOM đích và tìm `id="vi-du"`. Mức độ kiểm tra có thể:

~~~js
console.log(document.getElementById("vi-du"));
// null nếu trang thực sự không có phần tử đó.
~~~

### 10.5. Bước 5 — nếu DOM có target nhưng vẫn không cuộn

Trong tab **Elements**:

- Tìm `id` chính xác.
- Xem ID có bị lặp không.
- Xem target có bị ẩn hay không.
- Xem layout và phần tử ancestor có giới hạn vùng cuộn không.
- Xem có sticky header che nội dung không.
- Xem script có gọi `scrollTo()`, `scrollIntoView()` hay cập nhật history sau điều hướng không.

Nếu target tồn tại nhưng không đọc được vì CSS/JS, đây là lỗi **hiển thị/điều hướng**, không hẳn lỗi link URL.

### 10.6. Bước 6 — so với View Source

**View Source** cho biết HTML được server trả về (hoặc bản thể hiện nguồn của tài liệu), còn **Elements** hiển thị DOM đã được browser phân tích và có thể được script chỉnh sửa.

Một script có thể:

~~~js
const link = document.querySelector("a[data-dynamic-link]");
link.href = "/bai-khac.html";
~~~

Khi đó `href` trong DOM có thể đã thay đổi so với response HTML ban đầu. Nếu chỉ kiểm tra source, bạn không thấy trạng thái thực tế sau script.

### 10.7. Bước 7 — xác nhận lỗi trên URL triển khai

Một đường dẫn có thể:

- Đúng khi trang mở bằng `http://localhost:3000/`.
- Sai trên `https://hoc.example.test/khoa-hoc/`.
- Đúng sau chuyển hướng `/docs` → `/docs/` nhưng sai trước redirect.
- Hoạt động khi SPA client router đã chạy, lỗi khi mở deep link trực tiếp.

Hãy ghi **URL nguồn**, **URL cuối**, **HTTP response**, **fragment** và **môi trường**, không chỉ mô tả “click không được”.

## 11. Các status HTTP và redirect thường gây hiểu nhầm

| Kết quả Network | Ý nghĩa thường gặp | Việc cần kiểm tra |
| --- | --- | --- |
| **200 OK** | Tài nguyên được phản hồi thành công ở mức HTTP | Có đúng tài liệu, đúng nội dung và đúng fragment không? |
| **301/308** | Redirect thường mang tính lâu dài theo semantics HTTP | URL cuối, slash chuẩn hóa, cache redirect. |
| **302/303/307** | Redirect theo semantics tương ứng | Có bị chuyển sang login/fallback hoặc origin khác không? |
| **401** | Yêu cầu cần xác thực | Phiên, cơ chế đăng nhập, quyền vào tài liệu. |
| **403** | Server từ chối truy cập | Quyền, chính sách, cấu hình máy chủ. |
| **404** | Đích không tìm thấy theo response | Sai URL, file chưa build/deploy, rewrite hoặc dữ liệu bị xóa. |
| **410** | Tài nguyên đã không còn được cung cấp | Link cũ cần sửa hoặc thay tài nguyên. |
| **5xx** | Lỗi từ phía server/proxy ở mức HTTP | Logs và hạ tầng server; không chỉ sửa `href`. |
| **Request blocked/failed** | Request không hoàn tất như mong đợi | Network, DNS/TLS, CSP, tiện ích chặn, mixed content. |

### 11.1. Redirect có thể sửa đường dẫn, nhưng cũng có thể giấu lỗi

Ví dụ:

~~~text
/docs → 308 → /docs/ → 200
~~~

Nếu link tương đối ở HTML phản hồi cuối phù hợp, trang có thể hoạt động bình thường. Nhưng:

~~~text
/docs → 302 → /login → 200
~~~

không chứng minh “link tài liệu đúng”. Người dùng đã tới trang đăng nhập, không phải nội dung họ muốn đọc.

**Phải xác minh URL và nội dung đích sau toàn bộ chuỗi redirect.**

### 11.2. Một trang lỗi có thể trả 200

Một server hoặc SPA fallback có thể phục vụ:

~~~html
<h1>Không tìm thấy nội dung</h1>
~~~

với HTTP status 200. Máy kiểm tra chỉ dựa vào status có thể đánh dấu link “tốt” dù người dùng thực sự đến trang báo lỗi.

Trong môi trường triển khai, nên cấu hình response status phù hợp với tài nguyên không tồn tại và có trang 404 hữu ích.

### 11.3. HEAD không thay thế hoàn toàn GET

Một công cụ kiểm tra link có thể gửi `HEAD` để giảm tải vì không cần toàn bộ body. Tuy nhiên:

- Server có thể không hỗ trợ HEAD đúng.
- HEAD có thể đi qua cơ chế auth/redirect khác.
- Không lấy được HTML để kiểm tra fragment/ID.
- Không biết trang đích là một shell trống hay tài liệu sai.

Do đó, `HEAD` hữu ích cho **một kiểm tra sơ bộ**, nhưng khi cần xác minh nội dung/fragment phải dùng GET hoặc mở trang trong môi trường phù hợp.

### 11.4. Không thể dùng `fetch()` để đọc tùy ý mọi website khác origin

Ví dụ:

~~~js
fetch("https://some-other-site.example.test/guide")
  .then((r) => r.text())
  .then((html) => console.log(html));
~~~

Nếu website đích không cấp quyền CORS phù hợp, JavaScript từ origin của bạn **không thể tùy ý đọc response** như một công cụ crawler. Điều đó **không đồng nghĩa** người dùng không thể điều hướng đến website bằng `<a href>`.

Khi kiểm tra link ngoài:

- Dùng trình duyệt để mở đường dẫn.
- Dùng kiểm thử backend/crawler với quyền và chính sách truy cập phù hợp khi cần.
- Không tấn công, crawl quá tải hoặc gửi dữ liệu nhạy cảm để đo tình trạng link.
- Hiểu giới hạn CORS của công cụ chạy ngay trong Console.

### 11.5. Fragment không nằm trong HTTP request

Một link:

~~~html
<a href="/bai-2.html#vi-du">Xem ví dụ</a>
~~~

thường khiến trình duyệt request phần tài nguyên:

~~~text
/bai-2.html
~~~

**Không phải** gửi nguyên `/bai-2.html#vi-du` làm HTTP request target. Vì vậy, nếu server trả 200 thì không thể dùng status server làm kết luận cho fragment.

### 11.6. Khi link chỉ đổi fragment trong cùng tài liệu

~~~html
<a href="#faq">FAQ</a>
~~~

Trong trường hợp link trỏ đúng **tài liệu hiện tại**, trình duyệt có thể xử lý điều hướng fragment mà không cần tải lại toàn bộ tài liệu. Tab Network có thể **không xuất hiện một request HTML mới**. Đó là hành vi bình thường, không phải bằng chứng link “không hoạt động”.

Nếu `<base>` làm link `#faq` trỏ sang tài liệu khác, hành vi request lại có thể khác — luôn xem URL đã phân giải.

## 12. Công cụ Console: kiểm tra sơ bộ fragment **trong chính tài liệu hiện tại**

Đoạn dưới đây dùng cho mục đích học/gỡ lỗi trên tài liệu mà bạn có quyền kiểm tra. Nó:

1. Duyệt các `<a href>` đang có trong DOM.
2. Phân giải `href` từ `document.baseURI`.
3. Chỉ xét URL trỏ tới **cùng tài liệu hiện tại**, được ước lượng bằng origin + path + query.
4. Bỏ qua link không có fragment và một số fragment đặc biệt.
5. Thử giải mã fragment rồi tìm `id` tương ứng.
6. Báo kết quả **OK**, **MISSING**, **SKIP** hoặc **INVALID**.

**Nó không gửi request, không truy cập website khác và không thay đổi DOM.**

~~~js
function kiemTraFragmentTrongTrang() {
  const results = [];
  const pageURL = new URL(document.URL);
  const baseURL = document.baseURI;

  for (const link of document.querySelectorAll("a[href]")) {
    const raw = link.getAttribute("href");
    const label = (link.textContent || "").trim().slice(0, 80);

    if (raw === "") {
      results.push({
        label,
        href: raw,
        result: "SKIP",
        reason: "href rỗng: cần kiểm tra ý định điều hướng",
      });
      continue;
    }

    let url;

    try {
      url = new URL(raw, baseURL);
    } catch (error) {
      results.push({
        label,
        href: raw,
        result: "INVALID",
        reason: "Không phân giải được URL",
      });
      continue;
    }

    // Không suy ra target của tài liệu khác từ DOM trang này.
    const sameDocument =
      url.origin === pageURL.origin &&
      url.pathname === pageURL.pathname &&
      url.search === pageURL.search;

    if (!sameDocument) {
      results.push({
        label,
        href: raw,
        result: "SKIP",
        reason: "URL không trỏ tới cùng tài liệu hiện tại",
      });
      continue;
    }

    if (!url.hash || url.hash === "#") {
      results.push({
        label,
        href: raw,
        result: "SKIP",
        reason: "Không có fragment ID cần xác minh",
      });
      continue;
    }

    // Text-fragment/directive cần kiểm tra bằng browser riêng.
    if (url.hash.includes(":~:")) {
      results.push({
        label,
        href: raw,
        result: "SKIP",
        reason: "Có fragment directive đặc biệt",
      });
      continue;
    }

    let id;

    try {
      id = decodeURIComponent(url.hash.slice(1));
    } catch (error) {
      results.push({
        label,
        href: raw,
        result: "INVALID",
        reason: "Percent-encoding không hợp lệ",
      });
      continue;
    }

    const target = document.getElementById(id);

    if (target) {
      results.push({
        label,
        href: raw,
        result: "OK",
        reason: "Tìm thấy id trong DOM hiện tại",
      });
    } else if (id.toLowerCase() === "top") {
      results.push({
        label,
        href: raw,
        result: "SKIP",
        reason: "top có xử lý đặc biệt khi không có target",
      });
    } else {
      results.push({
        label,
        href: raw,
        result: "MISSING",
        reason: "Không tìm thấy id (cần xác minh thủ công)",
      });
    }
  }

  console.table(results);
  return results;
}

kiemTraFragmentTrongTrang();
~~~

### 12.1. Kết quả có ý nghĩa gì?

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| `OK` | Có element ID trùng chuỗi đã giải mã trong DOM hiện tại | Thử click và kiểm tra cuộn/focus/visibility. |
| `MISSING` | Không tìm thấy ID theo phép kiểm tra đơn giản | Rà source, duplicate/typo, legacy name, percent-encoding và dynamic DOM. |
| `SKIP` | Không thể/không nên kết luận bằng phép kiểm tra hiện tại | Mở tài liệu đích hoặc dùng trình duyệt kiểm tra cơ chế tương ứng. |
| `INVALID` | Không phân giải URL hoặc percent-encoding không hợp lệ đối với phép thử | Sửa/kiểm tra link và thuật toán encoding. |

### 12.2. Vì sao không dùng `document.querySelector("#" + id)`?

Với những ID có dấu chấm, dấu hai chấm, khoảng cách thuộc CSS syntax hoặc ký tự đặc biệt, việc ghép chuỗi vào CSS selector có thể:

- Trả kết quả sai.
- Ném `SyntaxError`.
- Bị hiểu là pseudo-class hoặc selector khác.

`document.getElementById(id)` tìm theo **chuỗi ID trực tiếp**, thường phù hợp hơn cho bài kiểm tra fragment này.

Nếu thật sự cần tạo CSS selector từ một ID không cố định, xem xét `CSS.escape(id)` trong bối cảnh phù hợp.

### 12.3. Giới hạn quan trọng của đoạn mã

Nó **không**:

- Kiểm tra fragment ở **tài liệu khác**.
- Đọc DOM khác origin.
- Gửi HTTP request để xác minh 404, 403, 500 hay redirect.
- Khớp đầy đủ thuật toán chọn fragment của HTML Standard.
- Kiểm tra mọi anchor legacy `name` hoặc text fragments.
- Bảo đảm ID thấy trong DOM hiện tại đã có trong HTML ban đầu.
- Chứng minh một target hiện diện trên màn hình hoặc có thể được người dùng tiếp cận.
- Tự mở nội dung trong `details`, xử lý sticky header hay quản lý focus.
- Xác minh một ID chưa tồn tại ở hiện tại sẽ được tạo sau khi JS tải xong.

Vì vậy đây là **link-audit helper sơ bộ**, không phải công cụ kiểm định tuyệt đối.

### 12.4. Nếu `MISSING` không phải lỗi thật?

Ví dụ trang dùng anchor legacy:

~~~html
<a href="#chuong-cu">Đến chương cũ</a>
<a name="chuong-cu"></a>
~~~

Checker trên tìm `id`, không kiểm tra `a[name]`. Nó có thể báo `MISSING` trong khi browser vẫn xử lý fragment legacy.

Đây là lý do thông báo kết quả yêu cầu **xác minh thủ công**. Nếu muốn hỗ trợ tài liệu cũ, mở rộng checker theo thuật toán phù hợp thay vì khẳng định đã phát hiện lỗi.

### 12.5. Nếu `OK` nhưng click không thấy mục?

Kiểm tra:

- Target đang `hidden` hoặc bị CSS ẩn.
- Header cố định che đích.
- Vùng scroll thực sự là container khác.
- JavaScript sau click lại cuộn tới chỗ khác.
- ID trùng, checker chỉ thấy một phần tử.
- Fragment được thay đổi mà không qua native navigation.

Kết quả `OK` chỉ xác nhận **tồn tại ID** tại thời điểm kiểm tra.

## 13. Phát hiện ID bị trùng: lỗi không phải do URL

Một liên kết `#ket-qua` có thể tới **mục sai** do ID bị lặp.

### 13.1. Đoạn JavaScript kiểm tra trùng ID

~~~js
function timIdTrung() {
  const count = new Map();

  for (const element of document.querySelectorAll("[id]")) {
    const id = element.getAttribute("id");
    if (id === "") continue;

    count.set(id, (count.get(id) || 0) + 1);
  }

  const duplicates = [...count.entries()]
    .filter(([, n]) => n > 1)
    .map(([id, count]) => ({ id, count }));

  console.table(duplicates);
  return duplicates;
}

timIdTrung();
~~~

Đoạn này kiểm tra **các element trong cây DOM có thể duyệt bằng selector** của document hiện tại. Nó không tự quét mọi nội dung bên trong Shadow DOM đóng hoặc tài liệu iframe khác.

### 13.2. Vì sao duplicate ID còn là lỗi khả năng tiếp cận?

Ngoài fragment, ID thường được dùng trong:

~~~html
<label for="email">Email</label>
<input id="email" name="email" type="email">
~~~

hoặc:

~~~html
<h2 id="chu-de-heading">Chủ đề</h2>
<section aria-labelledby="chu-de-heading">
  <p>Nội dung.</p>
</section>
~~~

Nếu ID bị trùng hoặc sai, việc xác định **nhãn/tiêu đề được tham chiếu** có thể trở nên sai hoặc mơ hồ. Do đó, kiểm tra ID duy nhất vừa giúp navigation vừa giúp tiếp cận.

### 13.3. Không tự suy trùng ID từ tên class

~~~html
<section class="bai-tap">...</section>
<section class="bai-tap">...</section>
~~~

Class có thể dùng cho nhiều element; **trùng class không đồng nghĩa lỗi**. Trong khi đó, `id` có kỳ vọng duy nhất trong cây tài liệu cho mục đích định danh.

### 13.4. ID do component hoặc template tạo động

Một hệ thống component có thể render cùng khối hai lần:

~~~html
<section id="bai-tap">Lần 1</section>
<section id="bai-tap">Lần 2</section>
~~~

Nếu cần tạo ID động, phải có chiến lược định danh ổn định, tránh tái sử dụng cùng chuỗi cho hai instance. Không dùng ngẫu nhiên thiếu kiểm soát nếu link cần chia sẻ/đánh dấu lâu dài: mỗi lần render tạo ID mới có thể khiến URL fragment cũ hỏng.

## 14. Lỗi trong website nhiều trang và các môi trường triển khai

### 14.1. Đường dẫn đúng trên máy local nhưng sai trên server

Giả sử khi phát triển bạn chạy:

~~~text
http://localhost:3000/
~~~

Trang khóa học ở:

~~~text
http://localhost:3000/bai-1.html
~~~

và liên kết:

~~~html
<a href="/bai-2.html">Bài 2</a>
~~~

Sau khi triển khai, toàn bộ website thực tế ở:

~~~text
https://hoc.example.test/chuong-html/
~~~

Nếu trang mở tại `/chuong-html/bai-1.html`, link `/bai-2.html` **vẫn trỏ tới root origin**, không giữ `/chuong-html/`.

**Cách sửa phụ thuộc cấu trúc triển khai:**

~~~html
<!-- Nếu hai file nằm cùng thư mục và base URL không đổi bất ngờ: -->
<a href="bai-2.html">Bài 2</a>

<!-- Hoặc nếu muốn path bắt đầu từ origin root: -->
<a href="/chuong-html/bai-2.html">Bài 2</a>
~~~

Đừng thay tất cả `/` bằng `./` một cách máy móc. Hãy tính URL cuối cho từng dạng rồi chọn quy ước phù hợp với routing và build pipeline.

### 14.2. Khi URL đẹp được map sang file vật lý

Ví dụ URL người dùng nhìn thấy:

~~~text
https://hoc.example.test/docs/html/
~~~

nhưng server nội bộ đang dùng file:

~~~text
/var/www/docs/html/index.html
~~~

Trình duyệt **không biết** layout đường dẫn file vật lý trong server. Nó phân giải dựa trên URL `/docs/html/`, không dựa trên `index.html` ẩn phía server.

Vì thế `href="images/diagram.svg"` trỏ tới:

~~~text
https://hoc.example.test/docs/html/images/diagram.svg
~~~

Nếu file vật lý khác đường dẫn public, cần cấu hình server/static asset mapping đúng. **Đừng gỡ lỗi bằng cách suy từ filesystem khi chưa biết URL public.**

### 14.3. Case sensitivity: môi trường khác nhau có thể phản hồi khác nhau

~~~html
<a href="Bai-2.html">Bài tiếp theo</a>
~~~

trong khi bản deploy chỉ có:

~~~text
bai-2.html
~~~

URL path có thể **phân biệt hoa/thường** tùy server và cơ chế routing. Một số môi trường local có thể không lộ lỗi, nhưng hosting tĩnh hoặc máy chủ khác có thể trả 404.

Chọn một quy tắc nhất quán:

- Slug chữ thường.
- Gạch ngang giữa từ.
- Không thay tên file/link mà không cập nhật tham chiếu.
- Kiểm thử trên môi trường triển khai thật hoặc staging tương đương.

**Không khẳng định mọi filesystem/server đều xử lý case giống nhau**; đó chính là lý do cần kiểm tra.

### 14.4. SPA fallback trả 200 cho URL không tồn tại

Một single-page app có thể cấu hình server:

~~~text
/bai-1        → trả index.html (200)
/bai-2        → trả index.html (200)
/khong-ton-tai → vẫn trả index.html (200)
~~~

Mọi request đều nhận HTML shell, sau đó client router quyết định nội dung. Máy kiểm tra chỉ dựa HTTP 200 có thể hiểu sai.

Cần kiểm thử:

1. Mở deep link bằng cách **dán URL vào thanh địa chỉ rồi Enter**.
2. Tải lại khi đang ở deep link.
3. Tắt JavaScript rồi tải lại.
4. Xác nhận server trả nội dung/404 hoặc fallback hữu ích phù hợp với kiến trúc.
5. Nếu có fragment, xác nhận phần tử đích tồn tại khi cần.

Nếu một trang thông tin công khai chỉ render bằng JS, người dùng khi script lỗi có thể thấy một container trống; đó là rủi ro lớn cho mục tiêu module **trang vẫn dùng được khi tải chậm hoặc gặp lỗi**.

### 14.5. Redirect thay đổi URL cơ sở

Trang `/docs` redirect sang `/docs/`, khiến URL dùng để resolve relative link thay đổi. Ngược lại, nếu server bỏ trailing slash một cách thiếu nhất quán, link có thể lệch thư mục.

Hãy luôn ghi:

~~~text
URL người dùng gõ ban đầu
    ↓ redirect?
URL thực tế sau điều hướng
    ↓ <base href>?
document.baseURI
    ↓ href tương đối
URL đích được tính
~~~

Nếu thiếu một trong các bước, chẩn đoán “sai ../” có thể nhầm nguyên nhân.

### 14.6. Link tới file PDF/ảnh tải được nhưng sai Content-Type

~~~html
<a href="/tai-lieu/bang-tom-tat.pdf">
  Xem bảng tóm tắt
</a>
~~~

Server có thể:

- Trả đúng PDF.
- Trả HTML lỗi với status 200.
- Redirect tới trang đăng nhập.
- Trả response không đúng Content-Type hoặc bị download policy làm thay đổi hành vi mở.

Nếu click “mở PDF” nhưng thấy trang HTML lạ, kiểm tra response **thật**. Đường dẫn có đuôi `.pdf` **không chứng minh** body là PDF hợp lệ.

### 14.7. Link trong menu do JavaScript tạo

~~~html
<nav id="menu"></nav>
<script src="/js/render-menu.js" defer></script>
~~~

Nếu script lỗi, menu trống; không có gì để người dùng điều hướng. **Đường dẫn có thể đúng trong dữ liệu JS nhưng trang vẫn không dùng được**.

Tốt hơn khi có thể:

~~~html
<nav aria-label="Điều hướng bài học">
  <ul>
    <li><a href="/bai-hoc/1">Bài 1</a></li>
    <li><a href="/bai-hoc/2">Bài 2</a></li>
  </ul>
</nav>
<script src="/js/enhance-menu.js" defer></script>
~~~

JavaScript có thể thêm tìm kiếm/lọc/đánh dấu mục hiện tại; **không phải cách duy nhất cung cấp đích điều hướng**.

### 14.8. Cân nhắc URL canonical, nhưng đừng nhầm nó với liên kết điều hướng

Trong `head`:

~~~html
<link rel="canonical" href="https://hoc.example.test/docs/html/">
~~~

Đây là **metadata** thông báo URL canonical cho những tác nhân hiểu quan hệ này. Nó **không bắt trình duyệt tự redirect** `/docs` sang `/docs/`, cũng không thay `document.baseURI` như `<base>`.

Đừng sửa lỗi link chỉ bằng việc thêm canonical. Hãy sửa URL, redirect hoặc route thật.

## 15. Liên kết giữa nhiều tài liệu: phải kiểm tra ở **đúng trang đích**

### 15.1. Một link hoàn chỉnh có hai câu hỏi

~~~html
<!-- Trên trang A -->
<a href="chuong-2.html#bai-tap">Đến bài tập ở chương 2</a>
~~~

Cần kiểm tra:

**A. Tài liệu B tồn tại và đúng?**

~~~text
new URL("chuong-2.html", document.baseURI)
→ URL tài liệu B
~~~

**B. Tài liệu B có target?**

~~~html
<!-- Trên trang B -->
<section id="bai-tap">
  <h2>Bài tập</h2>
</section>
~~~

Không đủ nếu A có `id="bai-tap"`; fragment được tìm trên **tài liệu mà URL đích đưa tới**.

### 15.2. Link ngoài có thể thay nội dung mà bạn không kiểm soát

Ví dụ:

~~~html
<a href="https://example.org/docs/#examples">Xem ví dụ</a>
~~~

Tài liệu ngoài có thể:

- Đổi URL hoặc slug section.
- Chuyển trang sang phiên bản ngôn ngữ khác.
- Xóa heading `id="examples"`.
- Redirect sang URL mới.
- Chặn crawler hoặc yêu cầu login.

Với các tài nguyên quan trọng cho bài học, cân nhắc link đến URL tài liệu ổn định hoặc phiên bản có kiểm soát, và đặt lịch rà soát liên kết theo quy trình xuất bản. Không dùng một lần kiểm thử thành công rồi coi URL bên thứ ba sẽ ổn định mãi.

### 15.3. Link checker tự động phải phân biệt nội bộ và bên ngoài

| Loại link | Có thể kiểm tra tự động ở build thời điểm nào? | Cần kiểm tra gì thêm? |
| --- | --- | --- |
| `#id` trong HTML cùng trang | Sau khi tạo HTML cuối | ID, trùng ID, CSS/JS ẩn target. |
| `bai-2.html#id` nội bộ | Sau build, quét mọi trang được tạo | File/route, ID của **trang đích**, redirect khi deploy. |
| `/assets/file.pdf` | Sau build/deploy | Tài nguyên tồn tại, Content-Type, quyền, đường dẫn root. |
| Link HTTPS bên ngoài | Có thể gửi request hợp lệ theo chính sách | Redirect, auth, trạng thái tạm thời, fragment ở trang ngoài. |
| `mailto:` / `tel:` | Chủ yếu kiểm tra cú pháp và ý định | Không mong HTTP 200; handler do thiết bị cung cấp. |
| Link do JS tạo | Cần chạy UI/trình duyệt hoặc kiểm tra dữ liệu nguồn | Không đảm bảo nếu chỉ phân tích HTML source. |

### 15.4. Không coi mọi chuỗi có dấu `:` là URL HTTP

~~~html
<a href="mailto:ho-tro@example.org">Gửi email hỗ trợ</a>
<a href="tel:+84123456789">Gọi hỗ trợ</a>
~~~

Đây là những URL scheme với hành vi do hệ điều hành/trình duyệt xử lý. Một công cụ chỉ gửi HTTP `HEAD/GET` tới chúng sẽ không cho kết quả hợp lệ.

Hãy phân loại **scheme** trước khi chọn cách kiểm tra.

### 15.5. Lưu ý `download` là một yêu cầu hành vi, không bảo đảm file tồn tại

~~~html
<a href="/tai-lieu/bang-tom-tat.pdf" download>
  Tải bảng tóm tắt
</a>
~~~

`download` có thể gợi ý tải tệp trong ngữ cảnh áp dụng, nhưng:

- Không tạo file nếu URL không tồn tại.
- Không sửa response 404/403.
- Có giới hạn về origin, chính sách browser và header.
- Không tự bảo đảm tệp tải về an toàn.

Do đó, khi link tải file lỗi, trước tiên hãy kiểm tra **URL đích, response và quyền truy cập**.

## 16. Progressive enhancement: điều hướng phải dùng được ngay khi HTML được đọc

Một yêu cầu quan trọng của module là tài liệu có ngữ nghĩa và trang còn dùng được khi **tải chậm hoặc tài nguyên lỗi**. Điều này tác động trực tiếp tới cách tạo liên kết.

### 16.1. Link native vẫn có giá trị khi JavaScript không chạy

~~~html
<nav aria-label="Mục lục">
  <a href="#tong-quan">Tổng quan</a>
  <a href="#vi-du">Ví dụ</a>
</nav>

<main>
  <section id="tong-quan">
    <h1>Tổng quan HTML</h1>
  </section>
  <section id="vi-du">
    <h2>Ví dụ</h2>
  </section>
</main>
~~~

Các liên kết fragment có thể hoạt động **không cần listener JavaScript**. HTML đã đủ thông tin về đích.

### 16.2. Thiết kế yếu: link chỉ dựa trên JS

~~~html
<a href="#" id="den-vi-du">Đến ví dụ</a>
<script>
  document.getElementById("den-vi-du").onclick = () => {
    document.getElementById("vi-du").scrollIntoView();
  };
</script>
~~~

Nếu JavaScript bị chặn, link `#` chỉ có hành vi về đầu trang; **không thực hiện điều nhãn hứa hẹn**.

Sửa:

~~~html
<a href="#vi-du">Đến ví dụ</a>
~~~

Script có thể bổ sung animation khi thật sự cần, nhưng đích điều hướng phải có trong HTML.

### 16.3. CSS không nên là nguồn duy nhất tạo tên link

Không tốt:

~~~html
<a href="#faq" class="icon-faq"></a>
~~~

và dự định dùng CSS `::before` tạo toàn bộ chữ “FAQ”. Khi CSS hỏng, anchor không còn nhãn dễ hiểu. Đối với trình đọc màn hình, một link rỗng cũng có thể thiếu accessible name.

Tốt hơn:

~~~html
<a href="#faq">Câu hỏi thường gặp</a>
~~~

CSS có thể thay màu/icon/khoảng cách, **không thay thế nội dung tên link**.

### 16.4. HTML vẫn phải có ID khi script lỗi

Nếu heading/section chính được tạo sau:

~~~html
<main id="app"></main>
<script src="/js/app.js" defer></script>
~~~

thì khi script lỗi, cả nội dung và fragment target có thể mất. Với trang học/tài liệu, nên ưu tiên **render sẵn cấu trúc chính bằng HTML**, rồi dùng script để tăng cường.

### 16.5. Nếu phải tải dữ liệu động

Một ứng dụng có thể buộc phải hiển thị dữ liệu theo quyền hoặc trạng thái người dùng. Khi đó:

1. HTML ban đầu phải mô tả rõ chức năng và điều gì sẽ xảy ra.
2. Có liên kết hoặc điều hướng thay thế phù hợp.
3. Hiển thị trạng thái lỗi nếu tải dữ liệu thất bại.
4. Không để một link fragment chỉ tới element sẽ **không bao giờ được tạo** khi request lỗi.
5. Khi tạo target động, xét việc đồng bộ fragment/scroll/focus theo trạng thái đã render.

### 16.6. Sticky header có thể che đích khi CSS hoạt động, nhưng không khi CSS hỏng

Một trang có fixed header có thể “lỗi cuộn” **chỉ khi CSS tải thành công**. Khi tắt CSS, link fragment lại nhìn như đúng. Điều này là bằng chứng rằng ID/URL có thể đúng nhưng **bố cục** đang gây lỗi. Sửa offset bằng CSS theo thiết kế, không đổi ID vốn đúng.

### 16.7. Không phụ thuộc `:target` để cung cấp thông tin duy nhất

~~~css
:target {
  outline: 3px solid;
}
~~~

Selector `:target` giúp làm nổi bật phần đang được fragment chỉ tới, nhưng phần nội dung của target vẫn phải có thể **đọc và hiểu khi không có style**.

Nếu một câu hướng dẫn chỉ xuất hiện qua CSS khi target khớp, người dùng không có CSS có thể mất thông tin quan trọng.

### 16.8. Đừng “sửa” link bằng JavaScript nếu HTML source vẫn sai

Một script có thể tự tìm:

~~~js
document.querySelectorAll("a[data-fix]").forEach((a) => {
  a.href = "/docs/" + a.getAttribute("data-page");
});
~~~

Nếu script không tải, anchor source vẫn có thể sai. Khi biết URL đúng từ build/server, hãy viết nó **đúng trong HTML** ngay từ đầu. JS nên tăng cường, không làm lớp vá bắt buộc cho sai sót cơ bản.

## 17. Ví dụ HTML hoàn chỉnh: mục lục và fragment hoạt động không cần JavaScript

Trang dưới đây **độc lập**: bạn có thể lưu thành `vi-du-fragment.html` rồi mở trong trình duyệt. Nó có:

- `<!doctype html>` và khai báo ngôn ngữ/mã hóa.
- Một liên kết **bỏ qua điều hướng** tới nội dung chính.
- Mục lục bằng `<nav>` với các `href="#..."` tường minh.
- Các section có ID **duy nhất** và trùng đúng fragment.
- Một `details/summary` hoạt động native.
- CSS chỉ tăng cường trình bày/đánh dấu `:target`.
- Không có JavaScript bắt buộc.
- Một liên kết tới tài liệu MDN với URL tuyệt đối (tùy kết nối mạng).

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Thực hành điều hướng fragment và kiểm tra liên kết HTML.">
    <title>Thực hành fragment HTML</title>
    <style>
      body {
        font-family: system-ui, sans-serif;
        max-width: 60rem;
        padding: 1rem;
        margin-inline: auto;
        line-height: 1.65;
      }

      nav ul {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
        padding-inline-start: 1.5rem;
      }

      section {
        padding: 1rem;
        margin-block: 1.5rem;
        border: 1px solid currentColor;
      }

      /* Chỉ là hiệu ứng tăng cường cho fragment hợp lệ. */
      :target {
        outline: 3px solid;
        outline-offset: 3px;
      }

      /* Dùng giá trị phù hợp nếu trang thực tế có sticky header. */
      [id] {
        scroll-margin-top: 1rem;
      }

      :focus-visible {
        outline: 3px solid;
        outline-offset: 3px;
      }

      code {
        overflow-wrap: anywhere;
      }
    </style>
  </head>
  <body>
    <header id="dau-trang">
      <a href="#noi-dung">Bỏ qua mục lục, đến nội dung chính</a>
      <p>Thư viện học HTML</p>

      <nav aria-label="Mục lục bài thực hành">
        <ul>
          <li><a href="#tong-quan">Tổng quan</a></li>
          <li><a href="#duong-dan">Đường dẫn</a></li>
          <li><a href="#vi-du">Ví dụ</a></li>
          <li><a href="#cau-hoi">Câu hỏi</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Kiểm tra liên kết và fragment</h1>
      <p>
        Tài liệu này có đủ phần tử đích cho mọi liên kết
        fragment trong mục lục, không cần JavaScript
        để điều hướng giữa các phần.
      </p>

      <section id="tong-quan">
        <h2>Tổng quan</h2>
        <p>
          Fragment <code>#tong-quan</code> trỏ tới
          phần tử đang chứa heading này.
        </p>
      </section>

      <section id="duong-dan">
        <h2>Đường dẫn và URL</h2>
        <p>
          Một link có đường dẫn tương đối được phân giải
          theo URL nền của tài liệu hiện hành.
          Dùng Console để thử <code>new URL()</code>.
        </p>
        <p>
          Đọc thêm
          <a href="https://developer.mozilla.org/en-US/docs/Web/API/URL_API/Resolving_relative_references">
            cách MDN giải thích phân giải URL tương đối
          </a>.
        </p>
      </section>

      <section id="vi-du">
        <h2>Ví dụ một fragment hợp lệ</h2>
        <p>
          Link <code>href="#vi-du"</code> trong mục lục
          khớp chính xác với <code>id="vi-du"</code>.
        </p>

        <p>
          Bạn có thể mở phần câu hỏi bằng
          <a href="#cau-hoi">liên kết này</a>.
        </p>
      </section>

      <section id="cau-hoi">
        <h2>Câu hỏi thường gặp</h2>

        <details>
          <summary>Fragment có phải là request mới lên server không?</summary>
          <p>
            Khi link trỏ tới cùng tài liệu, trình duyệt có thể
            xử lý fragment mà không tải lại HTML.
            Fragment không nằm trong HTTP request target.
          </p>
        </details>

        <details>
          <summary>Vì sao không có fragment lại không cuộn?</summary>
          <p>
            Có thể thiếu hoặc sai ID, trùng ID, target bị ẩn,
            hoặc layout/JavaScript ảnh hưởng thao tác cuộn.
          </p>
        </details>
      </section>
    </main>

    <footer>
      <a href="#dau-trang">Quay lại đầu trang</a>
    </footer>
  </body>
</html>
~~~

### 17.1. Kỳ vọng khi click từng link

| Link | Target trong DOM | Kết quả cơ bản |
| --- | --- | --- |
| `#noi-dung` | `main#noi-dung` | Đưa người dùng vào khu vực nội dung chính. |
| `#tong-quan` | `section#tong-quan` | Điều hướng tới phần tổng quan. |
| `#duong-dan` | `section#duong-dan` | Điều hướng tới phần đường dẫn. |
| `#vi-du` | `section#vi-du` | Điều hướng tới ví dụ. |
| `#cau-hoi` | `section#cau-hoi` | Điều hướng tới câu hỏi. |
| `#dau-trang` | `header#dau-trang` | Trở về header đầu tài liệu. |

### 17.2. Kiểm tra bằng Console

~~~js
console.log(document.baseURI);
console.log(document.getElementById("vi-du"));
console.log(document.querySelectorAll('[id="vi-du"]').length);
// 1 nếu ID duy nhất trong DOM của ví dụ.
~~~

Bạn cũng có thể chạy hàm `kiemTraFragmentTrongTrang()` ở mục 12 sau khi dán/định nghĩa nó trong Console. Với link external tới MDN, checker chỉ **SKIP**, không được báo “lỗi” vì nó không hề đọc tài liệu khác origin.

### 17.3. Nếu CSS bị tắt

Màu viền, bố cục ngang của menu, đánh dấu `:target` và scroll margin có thể mất; nhưng:

- Tên link vẫn hiện trong HTML.
- `href` và `id` vẫn có.
- Header, main, section, heading theo thứ tự có ngữ nghĩa.
- `details/summary` vẫn có thể hoạt động bằng điều khiển native.

Đừng coi việc không thấy outline `:target` khi CSS lỗi là chứng minh fragment không có đích.

### 17.4. Nếu JavaScript bị tắt

Trang ví dụ không yêu cầu script. Các liên kết trong mục lục vẫn dùng được và không cần một file JS để sinh ID.

Đây là chuẩn thiết kế hữu ích cho tài liệu, bài học, FAQ và nội dung dạng bài dài.

### 17.5. Nếu mạng offline

Khi tệp HTML đã được mở trực tiếp hoặc trang đã có sẵn theo cơ chế tải phù hợp, các link fragment nội bộ vẫn có thể sử dụng. Tuy nhiên link tới MDN **không bảo đảm truy cập thành công khi mất mạng**.

Không nên tuyên bố “trang chạy offline hoàn toàn” chỉ vì fragment cùng tài liệu hoạt động. Những tài nguyên khác như ảnh, CSS ngoài, API hoặc tài liệu tham khảo vẫn có điều kiện riêng.

### 17.6. Nếu có sticky header trong dự án thật

Điều chỉnh `scroll-margin-top` cho phần tử đích và kiểm tra với viewport nhỏ, zoom lớn, thay đổi cỡ chữ. Không sửa href/ID đúng chỉ vì heading bị che bởi một thanh cố định.

## 18. Phòng lab hai trang: link tải đúng nhưng fragment sai

Hãy tưởng tượng site có cấu trúc **URL public**:

~~~text
https://hoc.example.test/
└── docs/
    ├── index.html
    ├── images/
    │   └── flow.svg
    └── bai/
        ├── intro.html
        └── bai-2.html
~~~

Cấu trúc trên dùng để giải thích; **không cần tồn tại thật**. Nếu bạn muốn chạy thử, hãy tự tạo các tệp trong một thư mục lab riêng do bạn quản lý; nhiệm vụ viết bài này chỉ tạo nội dung Markdown hiện tại, không tạo những tệp lab.

### 18.1. Trang nguồn: `/docs/bai/intro.html`

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Giới thiệu HTML</title>
  </head>
  <body>
    <main>
      <h1>Giới thiệu HTML</h1>

      <nav aria-label="Điều hướng bài">
        <ul>
          <li><a href="../index.html">Trang tài liệu</a></li>
          <li><a href="bai-2.html">Sang bài 2</a></li>
          <li><a href="bai-2.html#vi-du">Đến ví dụ ở bài 2</a></li>
        </ul>
      </nav>

      <p>
        Sơ đồ tại
        <a href="../images/flow.svg">thư mục ảnh của tài liệu</a>.
      </p>
    </main>
  </body>
</html>
~~~

### 18.2. Trang đích: `/docs/bai/bai-2.html` — phiên bản đúng

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Bài 2</title>
  </head>
  <body>
    <main>
      <h1>Bài 2: Đường dẫn</h1>
      <p><a href="intro.html">Quay lại bài nhập môn</a></p>

      <section id="vi-du">
        <h2>Ví dụ</h2>
        <p>Đây là target cho fragment #vi-du.</p>
      </section>
    </main>
  </body>
</html>
~~~

### 18.3. Phiên bản sai: URL có thật nhưng thiếu target

Giả sử trang B đổi:

~~~html
<section id="examples">
  <h2>Ví dụ</h2>
</section>
~~~

nhưng trang A **vẫn liên kết `bai-2.html#vi-du`**.

Kết quả dự kiến:

- Tài liệu `bai-2.html` có thể vẫn trả HTTP 200.
- Trang B có nội dung và heading.
- Fragment `#vi-du` **không khớp** ID mới `examples`.
- Người dùng không được đưa tới đúng mục như liên kết mô tả.

Sửa **một trong hai phía**:

~~~html
<!-- Sửa trang nguồn cho khớp target mới: -->
<a href="bai-2.html#examples">Đến ví dụ ở bài 2</a>
~~~

hoặc:

~~~html
<!-- Giữ URL cũ ổn định bằng cách giữ ID ở trang đích: -->
<section id="vi-du">
  <h2>Ví dụ</h2>
</section>
~~~

### 18.4. Phiên bản sai khác: link nằm sai thư mục

Trên `/docs/bai/intro.html`:

~~~html
<a href="../bai-2.html#vi-du">Đến ví dụ ở bài 2</a>
~~~

URL kết quả là:

~~~text
https://hoc.example.test/docs/bai-2.html#vi-du
~~~

Nó **không** trỏ tới `/docs/bai/bai-2.html` như dự định. Nếu server không có `/docs/bai-2.html`, request trả 404. Đây là **lỗi đường dẫn**, khác với lỗi ID trong mục trước.

### 18.5. Phiên bản sai khi deploy dưới prefix

~~~html
<a href="/bai/bai-2.html#vi-du">Đến ví dụ ở bài 2</a>
~~~

Nếu website thực ở prefix `/docs/`, link dẫn tới:

~~~text
https://hoc.example.test/bai/bai-2.html#vi-du
~~~

Không có `/docs/`. Trong lab, sửa bằng đường dẫn tương đối đúng `bai-2.html#vi-du` hoặc root-relative có prefix `/docs/bai/bai-2.html#vi-du`.

### 18.6. Ma trận bốn trạng thái của lab

| Cấu hình | URL B tải đúng? | B có `id="vi-du"`? | Kết quả |
| --- | --- | --- | --- |
| `bai-2.html#vi-du` + B có ID đúng | Có | Có | Link hoạt động theo mục đích. |
| `bai-2.html#vi-du` + B chỉ có `id="examples"` | Có | Không | Trang tải, fragment thiếu. |
| `../bai-2.html#vi-du` + file ngoài thư mục không có | Không | Không thể kiểm tra B | Lỗi URL/path hoặc server 404. |
| `/bai/bai-2.html#vi-du` trên site prefix `/docs/` | Không đúng URL đích mong muốn | Chưa xác định | Sai root-relative path trước khi xét fragment. |

**Bài học:** không được kết luận mọi liên kết “không cuộn” đều là lỗi `id`, cũng không kết luận mọi HTTP 200 là fragment hoạt động.

## 19. Quy trình kiểm tra thủ công khi bàn giao một bài HTML

### 19.1. Chọn danh sách liên kết cần rà

Đối với một bài có nhiều link, bắt đầu:

1. Link mục lục nội bộ `#...`.
2. Link sang bài trước/sau.
3. Link đến trang cha trong thư mục.
4. Link tải ảnh/PDF/file.
5. Link tới tài liệu bên ngoài.
6. Link được tạo từ dữ liệu người dùng (nếu có).
7. Link do JavaScript chỉnh sửa/khởi tạo.

### 19.2. Ghi bảng quan sát có thể tái lập

| Trường | Ví dụ |
| --- | --- |
| Trang nguồn | `https://hoc.example.test/docs/bai/intro.html` |
| Raw `href` | `../bai-2.html#vi-du` |
| `document.baseURI` | `https://hoc.example.test/docs/bai/intro.html` |
| URL đã phân giải | `https://hoc.example.test/docs/bai-2.html#vi-du` |
| URL mong đợi | `https://hoc.example.test/docs/bai/bai-2.html#vi-du` |
| Network | 404 ở `/docs/bai-2.html` (nếu file đó không có) |
| DOM fragment | Chưa kiểm tra vì sai tài liệu đích |
| Nguyên nhân | Thừa `../` |
| Cách sửa | `href="bai-2.html#vi-du"` |
| Đã retest? | Cần mở lại URL và kiểm tra target |

Sử dụng **URL giả định của bài lab** hoặc môi trường thử đã được cấp quyền. Không đăng công khai URL có token, phiên đăng nhập hoặc dữ liệu riêng tư khi báo lỗi.

### 19.3. Xử lý lỗi theo thứ tự ưu tiên

**Ưu tiên 1: ngăn người dùng mắc kẹt.** Sửa điều hướng chính, liên kết quay lại và route 404 quan trọng.

**Ưu tiên 2: sửa fragment nội bộ** làm mục lục, skip link hoặc hướng dẫn bàn phím không đưa tới đâu.

**Ưu tiên 3: sửa link tài liệu ngoài hoặc tài sản phụ** theo tầm quan trọng.

**Ưu tiên 4: thêm kiểm thử tự động** để hạn chế lỗi tái xuất hiện.

Thứ tự cụ thể có thể thay đổi theo sản phẩm; nguyên tắc là ưu tiên rủi ro **làm mất khả năng hoàn thành nhiệm vụ của người dùng**.

### 19.4. Sau khi sửa, thử từ ba cách vào trang

1. **Click link từ trang nguồn**.
2. **Dán URL đích trực tiếp** vào thanh địa chỉ.
3. **Reload** khi đang ở URL có fragment.

Nếu chỉ click nội bộ mới chạy, còn dán URL hoặc reload bị 404, có thể vấn đề nằm ở **server routing, SPA fallback hoặc deployment rewrite**, không phải ở một sự kiện click.

### 19.5. Kiểm thử cùng và không cùng stylesheet/script

Thử:

- CSS bình thường, JavaScript bình thường.
- CSS bị chặn hoặc không tải.
- JavaScript bị tắt trước khi parse HTML.
- JavaScript bật nhưng script tăng cường không tải.

Nếu link chỉ hoạt động ở trạng thái thứ nhất, trang chưa đạt mục tiêu **nội dung và điều hướng bền vững** cho HTML fundamentals.

## 20. Ma trận kiểm thử liên kết, đường dẫn và fragment

Ma trận này là bộ ca độc lập. Không cộng dồn URL hoặc kết quả giữa các ca nếu điều kiện không yêu cầu. Với ca dùng origin giả định, hãy thay bằng origin của môi trường thử nghiệm do bạn quản lý.

| Mã | Đầu vào hoặc thao tác | Kết quả mong đợi |
| --- | --- | --- |
| LNK-01 | `<a href="/docs/">` có đích thật | Anchor là hyperlink và mở đường dẫn phù hợp. |
| LNK-02 | `<a>` không có `href` | Không có hành vi hyperlink native chỉ vì dùng tên thẻ `a`. |
| LNK-03 | `href="#"` | Fragment rỗng, thường đưa về đầu trang; không thay URL bài học thật. |
| LNK-04 | `href=""` | URL được phân giải theo base, không có nghĩa “không có đích”. |
| LNK-05 | `href="bai-2.html"` từ `/docs/bai/intro.html` | Kết quả `/docs/bai/bai-2.html`. |
| LNK-06 | `href="./bai-2.html"` từ cùng base | Cùng kết quả với LNK-05. |
| LNK-07 | `href="../index.html"` từ `/docs/bai/intro.html` | Kết quả `/docs/index.html`. |
| LNK-08 | `href="../../index.html"` từ `/docs/bai/intro.html` | Kết quả `/index.html`. |
| LNK-09 | `href="/bai-2.html"` khi site nằm dưới `/docs/` | URL bắt đầu ở root của origin, không tự thêm `/docs/`. |
| LNK-10 | Base `https://hoc.example.test/docs`, ref `bai.html` | Kết quả `https://hoc.example.test/bai.html`. |
| LNK-11 | Base `https://hoc.example.test/docs/`, ref `bai.html` | Kết quả `https://hoc.example.test/docs/bai.html`. |
| LNK-12 | `<base href="/tai-lieu/">` | Link tương đối được phân giải theo base URL hiệu lực. |
| LNK-13 | `<base href="/tai-lieu/">` + `href="#faq"` | Link có thể trỏ tới `/tai-lieu/#faq` thay vì tài liệu đang xem. |
| LNK-14 | `<base target="_blank">` | Kiểm tra cách mở của link không có target riêng. |
| LNK-15 | `getAttribute("href")` so với `a.href` | Một bên là attribute DOM, bên kia là URL đã phân giải. |
| LNK-16 | `href="#vi-du"` và `id="vi-du"` cùng tài liệu | Tìm được target tương ứng; thử thao tác cuộn. |
| LNK-17 | `href="#vi-du"` nhưng không có target | Phát hiện thiếu ID; không suy từ HTTP 200. |
| LNK-18 | `href="#BaiTap"` và `id="baitap"` | Không khớp ID theo case như mong đợi. |
| LNK-19 | Hai element cùng `id="ket-qua"` | Phát hiện duplicate ID; có nguy cơ tới sai mục. |
| LNK-20 | `id="muc gioi thieu"` | Giá trị có ASCII whitespace, không conforming; cần slug phù hợp. |
| LNK-21 | `href="#gioi-thieu"` và ID Unicode khác chuỗi | Phải khớp chuỗi thực tế, không chỉ nhìn gần giống. |
| LNK-22 | `URL.hash` với percent-encoded UTF-8 | Getter có thể trả chuỗi encoded; checker giải mã có kiểm soát. |
| LNK-23 | Fragment có percent-encoding lỗi | Công cụ kiểm tra không crash; ghi lỗi/đề nghị rà. |
| LNK-24 | `href="#"` hoặc fragment `top` | Xem ngoại lệ top/fragment rỗng, không báo thiếu ID máy móc. |
| LNK-25 | Link dùng `#:~:text=...` | Không coi toàn bộ fragment directive là tên ID thông thường. |
| LNK-26 | Link `bai-2.html#vi-du` tới B có ID | Cần vừa tải đúng B vừa tìm đúng fragment trong B. |
| LNK-27 | B trả HTTP 200 nhưng thiếu `id="vi-du"` | HTTP 200 không chứng minh anchor hoàn chỉnh. |
| LNK-28 | B trả 404 | Lỗi tài nguyên/route, chưa tới bước fragment B. |
| LNK-29 | B redirect sang login trả 200 | URL và nội dung cuối không phải B đã dự tính. |
| LNK-30 | Server trả index.html cho mọi URL SPA | Link checker chỉ dùng status có thể bỏ sót URL sai. |
| LNK-31 | Cùng link tương đối trên `/docs` và `/docs/` | Kết quả có thể khác do trailing slash. |
| LNK-32 | File thực chỉ là `bai-2.html` nhưng link `Bai-2.html` | Có thể lỗi tùy server/case sensitivity. |
| LNK-33 | Anchor `href="#muc"` trỏ tới same document | Không nhất thiết phát sinh HTML request mới trên Network. |
| LNK-34 | Link có `#frag` | Fragment không được gửi trong HTTP request target. |
| LNK-35 | Target có ID nhưng bị `display:none` | Gỡ lỗi CSS/visibility, không chỉ sửa `href`. |
| LNK-36 | Target nằm sau sticky header | Kiểm tra offset/scroll margin/viewport. |
| LNK-37 | ID chỉ tạo sau API fetch | Có thể thiếu lúc đầu; cần HTML nền tảng hoặc đồng bộ điều hướng. |
| LNK-38 | JS sửa `a.href` sau parsing | DOM có thể khác View Source. |
| LNK-39 | Tắt CSS trên trang ví dụ | Mục lục và liên kết vẫn có tên, URL và target. |
| LNK-40 | Tắt JavaScript trước khi mở trang ví dụ | Link fragment native vẫn hoạt động. |
| LNK-41 | JS bật nhưng script render menu bị 404 | Menu phụ thuộc JS có nguy cơ rỗng; cần HTML nền tảng. |
| LNK-42 | `mailto:` hoặc `tel:` | Không dùng kiểm tra HTTP 200 như với URL HTTPS. |
| LNK-43 | URL PDF trả 200 nhưng body HTML | Phải kiểm tra Content-Type và response đúng tài nguyên. |
| LNK-44 | HEAD trả lỗi nhưng GET hoạt động | Không kết luận mọi link hỏng chỉ từ HEAD; kiểm tra GET hợp lệ. |
| LNK-45 | Fetch cross-origin bị CORS chặn | Không đồng nghĩa link điều hướng browser sẽ thất bại. |
| LNK-46 | `#faq` nằm ở document khác với source | Kiểm tra DOM đích, không kiểm tra ID ở source. |
| LNK-47 | URL có query thay đổi cùng path | Không suy rằng một fragment tại trang không query cũng có trên response mới. |
| LNK-48 | `<link rel="canonical">` được thêm | Không làm browser tự sửa base URL hoặc redirect. |
| LNK-49 | Nút “đến ví dụ” dùng `href="#"` + JS | Hỏng khi JS bị chặn; thay bằng anchor fragment thật. |
| LNK-50 | Link có href đúng nhưng tên “Bấm vào đây” | Cải thiện accessible name để nêu rõ đích. |

### 20.1. Mỗi ca kiểm thử cần bằng chứng cụ thể

Không chỉ ghi “Pass” hoặc “Fail”. Một biên bản có thể gồm:

- URL của trang nguồn.
- Mã HTML hoặc selector của link.
- Giá trị `href` trong DOM.
- `document.baseURI`.
- URL tuyệt đối được phân giải.
- HTTP status / redirect chain (nếu có).
- ID thực ở tài liệu đích (nếu có fragment).
- Ảnh/ghi nhận kết quả focus, scroll và hiển thị khi cần.
- Môi trường, trạng thái CSS/JS, ngày kiểm tra khi là tài nguyên ngoài.

### 20.2. Lưu ý khi kiểm thử đường dẫn tài liệu giả định

Tên host `hoc.example.test` được dùng trong bảng để tính URL, không phải chỉ thị kết nối tới một server có thật. Các kiểm thử **Network/HTTP** chỉ có kết quả xác minh khi bạn triển khai các endpoint trong môi trường được cấp quyền.

Tương tự, một link tham khảo bên ngoài có thể đổi nội dung hoặc cần mạng. Không ghi “đã kiểm thử thành công” chỉ vì syntax của URL trông hợp lệ.

### 20.3. Kiểm tra tự động cần có giới hạn

Công cụ chạy lúc build có thể kiểm tra link nội bộ và ID trong **HTML đã xuất bản**, nhưng:

- Các route động có thể không tồn tại dưới dạng tệp tĩnh.
- Link được tạo trong browser lúc chạy có thể không có trong HTML source.
- Tài liệu ngoài có thể yêu cầu đăng nhập hoặc chặn crawler.
- HEAD không chứa body cho kiểm tra fragment.
- HTTP 200 có thể là trang lỗi/fallback.

Vì thế hãy kết hợp **static analysis**, **trình duyệt thực** và **kiểm tra chức năng** theo rủi ro.

## 21. Những lỗi thường gặp và cách sửa

### Lỗi A — Nghĩ `href="../x.html"` luôn đi lên từ root site

Sai: `../` tính từ **thư mục của base URL**, không phải luôn từ origin root.

~~~js
new URL("../x.html", "https://hoc.example.test/docs/bai/intro.html").href;
// https://hoc.example.test/docs/x.html
~~~

### Lỗi B — Dùng `/` ở đầu mà quên prefix triển khai

~~~html
<!-- Site triển khai dưới /docs/, nhưng link lại trỏ /bai-2.html. -->
<a href="/bai-2.html">Bài 2</a>
~~~

Cần root-relative có đủ prefix hoặc dùng đường dẫn tương đối đúng ngữ cảnh.

### Lỗi C — Không phân biệt `/docs` và `/docs/`

Một link `chap-2.html` có thể trỏ tới hai path khác nhau tùy base có slash cuối. Xem URL đã phân giải và redirect trên server trước khi sửa.

### Lỗi D — Quên `<base href>` đang có trong tài liệu

Một fragment `#faq` có thể bị phân giải tới trang base khác. Dùng `document.baseURI` để kiểm tra, không chỉ nhìn URL trên thanh địa chỉ.

### Lỗi E — Cố dùng nhiều `<base>` cho nhiều vùng nội dung

HTML không hoạt động như “mỗi section có base riêng” chỉ bằng nhiều thẻ base. Chọn một base có chủ đích, hoặc viết URL tường minh.

### Lỗi F — Tin link thành công vì nó có HTTP 200

Trang đích có thể không có ID, trả login, shell trống hoặc error page với status 200. Phải xác minh **nội dung và fragment**.

### Lỗi G — Cho rằng HTTP 404 của trang đích là lỗi `#fragment`

Fragment thường không đi tới server; khi tài liệu còn không được tải, cần sửa **path/route/quyền** trước khi kiểm tra ID.

### Lỗi H — Dùng `getAttribute("href")` như URL tuyệt đối

`getAttribute()` có thể trả `../bai-2.html`; nếu muốn biết URL cuối, dùng `a.href` hoặc `new URL(raw, document.baseURI)`.

### Lỗi I — Dùng `a.href` rồi đoán lại folder từ vị trí tệp source

Browser đã có URL public và base URL. Đường dẫn repo/file vật lý không quyết định kết quả phân giải của người dùng.

### Lỗi J — `href="#ViDu"` nhưng `id="vidu"`

ID không khớp chính xác. Chọn slug thống nhất:

~~~html
<a href="#vi-du">Ví dụ</a>
<section id="vi-du">...</section>
~~~

### Lỗi K — Không cấp ID cho heading/section đích

Tên heading không tự trở thành ID. Phải khai báo giá trị ID rõ:

~~~html
<h2 id="cau-hoi">Câu hỏi</h2>
~~~

### Lỗi L — ID trùng nhiều lần

Duplicate ID có thể làm link đến phần đầu tiên ngoài ý muốn, phá nhãn input/ARIA và gây selector ambiguity. Dùng validator và script kiểm tra ID trùng.

### Lỗi M — Dùng khoảng trắng ASCII trong `id`

Giá trị có whitespace không conforming. Dùng slug như `id="mo-dau"`.

### Lỗi N — Dùng `querySelector("#" + id)` với ID chứa ký tự đặc biệt

CSS selector có ngữ pháp riêng. Dùng `document.getElementById(id)` cho một chuỗi ID, hoặc `CSS.escape()` nếu bắt buộc tạo selector.

### Lỗi O — So `URL.hash` percent-encoded trực tiếp với ID Unicode

`URL.hash` có thể còn dạng `%...`. Cần hiểu encoding và kiểm tra có kiểm soát, không suy tên ID chỉ bằng mắt.

### Lỗi P — Checker tự viết báo “hỏng” cho mọi `#top` hoặc `#:~:text=...`

Những trường hợp này có xử lý đặc biệt; một hàm tìm ID đơn giản không đủ diễn giải. Ghi trạng thái **SKIP/cần xác minh**, không tự đổi chúng thành ID khác.

### Lỗi Q — Chỉ kiểm tra fragment trên trang nguồn

Link `chuong-2.html#vi-du` cần tìm ID ở **chuong-2.html**, không phải ở tài liệu hiện hành.

### Lỗi R — Target có thật nhưng bị che bởi sticky header

Đó có thể là lỗi CSS layout/scroll. Thử `scroll-margin-top` và kiểm tra viewport/focus, không sửa href đang đúng.

### Lỗi S — Target nằm trong phần tử đang ẩn

Có ID đúng nhưng nội dung không hiện. Phải xem `hidden`/CSS, logic mở panel/accordion và khả năng reveal target phù hợp.

### Lỗi T — Chỉ tạo ID bằng JavaScript sau khi tải API

Nếu JS hoặc API lỗi, fragment không có đích. Với nội dung nền tảng, viết ID/heading từ server/HTML ban đầu khi có thể.

### Lỗi U — Dùng `href="#"` thay URL thực trong menu

Khi JS lỗi, người dùng có thể chỉ bị đưa về đầu trang. Thay bằng link `href` thật.

### Lỗi V — Dùng `href=""` như một nút không hành động

URL rỗng vẫn được phân giải theo base. Nếu là thao tác, dùng `button`; nếu là điều hướng, dùng URL thật.

### Lỗi W — Đổi URL bằng `history.pushState` nhưng không quản lý cuộn/focus

URL thay đổi không luôn dẫn tới trải nghiệm điều hướng như anchor native. Khi viết router tùy biến, phải thiết kế bước focus/scroll có chủ đích.

### Lỗi X — Tin rằng link “tốt” vì fetch cross-origin bị lỗi CORS

CORS chặn quyền đọc response của script, không nhất thiết chặn người dùng điều hướng tới website đó. Dùng công cụ kiểm tra phù hợp, không suy từ một `fetch()` thất bại.

### Lỗi Y — Dùng HEAD để kiểm tra được cả fragment

HEAD không có body HTML để tìm ID. Muốn xác minh anchor ở tài liệu khác, phải kiểm tra nội dung đích trong môi trường được phép.

### Lỗi Z — Quên kiểm tra response cuối sau redirect

Request đầu có thể là 301/302, cuối là login hoặc fallback 200. Xem redirect chain và nội dung cuối.

### Lỗi AA — Server trả 200 cho mọi route không tồn tại

SPA/static fallback thiếu 404 phù hợp có thể đánh lừa crawler/link checker. Cần kiểm tra route thật, thông báo trang không tìm thấy và cả reload/deep link.

### Lỗi AB — Sai hoa/thường ở file path

Một server có thể phân biệt `Bai-2.html` và `bai-2.html`. Chuẩn hóa slug và test trên môi trường deploy.

### Lỗi AC — Tin `rel="canonical"` sửa URL sai

Canonical là metadata, không đổi cách browser phân giải `href` hoặc tự redirect.

### Lỗi AD — Link chỉ có icon do CSS hoặc label rất mơ hồ

Khi CSS mất, tên liên kết có thể rỗng; người dùng công nghệ hỗ trợ có thể không biết đích. Giữ nhãn có ý nghĩa trong HTML.

### Lỗi AE — Gắn `onclick` để sửa mọi link nhưng không có fallback

Một link chỉ hoạt động nhờ JavaScript có thể hỏng khi JS bị tắt, tải lỗi hoặc bị CSP chặn. Sửa source `href` trước, chỉ tăng cường bằng JS khi cần.

### Lỗi AF — Không thử deep link trực tiếp

Click trong SPA có thể chạy, nhưng mở một URL con trực tiếp trả 404 từ server. Luôn thử **click, dán URL và reload**.

### Lỗi AG — Dùng `download` để “bảo đảm file tồn tại”

Thuộc tính download không cấp tài nguyên mới cho URL sai. Kiểm tra path, status, response body và quyền.

### Lỗi AH — Tạo mã ID mới sau mỗi render

URL chia sẻ/bookmark chứa fragment cũ sẽ không khớp ID vừa thay. Chọn ID ổn định theo nội dung khi mục tiêu là deep link bền vững.

### Lỗi AI — Chỉ test bằng chuột

Một liên kết có đích đúng vẫn có thể bị ẩn, khó nhận focus, tên mơ hồ hoặc dùng sai loại điều khiển. Thử Tab, Enter, phóng to và trình đọc màn hình khi có môi trường phù hợp.

### Lỗi AJ — Coi `#fragment` là bằng chứng server đã nhận thông tin đó

Fragment không được gửi trong HTTP request target. Nếu server cần tham số, cần thiết kế đường dẫn/query/request thích hợp, không dùng fragment như một kênh backend tự động nhận.

## 22. Bài tập thực hành

### Bài A — Phân loại lỗi thành đúng tầng

Một người kiểm thử gửi các báo cáo:

1. “Click **Bài 2** mở URL có thư mục sai.”
2. “URL của Bài 2 đúng, nhưng Network báo 404.”
3. “Trang Bài 2 trả 200, nhưng `#vi-du` không cuộn tới đâu.”
4. “ID `vi-du` có thật, nhưng heading bị thanh menu cố định che.”
5. “Mọi link tương đối trong trang bị chuyển sang một website khác.”

Hãy phân loại mỗi trường hợp vào một hoặc nhiều nhóm:

- **URL resolution/base URL**.
- **Network/server/resource**.
- **Fragment/DOM**.
- **CSS/scroll/visibility**.
- **Tác động của `<base>`**.

Với mỗi trường hợp, đề xuất một công cụ kiểm tra và **một bằng chứng** bạn muốn ghi lại.

### Bài B — Tính đường dẫn tương đối

Giả sử URL tài liệu:

~~~text
https://hoc.example.test/chuong/html/bai/intro.html
~~~

Không có `<base>`. Hãy tính URL tuyệt đối cho:

1. `bai-2.html`.
2. `./bai-2.html`.
3. `../index.html`.
4. `../../index.html`.
5. `/bai-2.html`.
6. `/chuong/html/bai/bai-2.html`.
7. `#bai-tap`.
8. `?lang=en#bai-tap`.

Sau khi tự tính, dùng `new URL(relative, base)` để đối chiếu. Chỉ tính URL, **chưa kết luận các tài nguyên có tồn tại**.

### Bài C — Chỉ một dấu `/` làm kết quả đổi

Cho hai base:

~~~text
A = https://hoc.example.test/docs/html
B = https://hoc.example.test/docs/html/
~~~

Với reference:

~~~text
bai-3.html
~~~

1. Tính kết quả từ A.
2. Tính kết quả từ B.
3. Giải thích vì sao kết quả khác.
4. Nếu server phục vụ cùng nội dung ở A và B nhưng không redirect, lỗi gì có thể xảy ra?
5. Nêu một cách làm giảm rủi ro này ở server hoặc trong cấu trúc link.

### Bài D — `<base>` làm hỏng fragment tưởng là nội bộ

Trang hiện tại:

~~~text
https://hoc.example.test/khoa/bai.html
~~~

HTML:

~~~html
<head>
  <base href="https://hoc.example.test/tai-lieu/">
</head>
<body>
  <a href="#faq">Đến FAQ</a>
  <section id="faq"><h2>Câu hỏi</h2></section>
</body>
~~~

Hãy:

1. Tính URL thật của liên kết `#faq`.
2. Nêu vì sao không bảo đảm nó dẫn tới section hiện tại.
3. Viết một `href` cho trang hiện tại có thể tránh nhầm base trong ngữ cảnh này.
4. Nêu hai thuộc tính/giá trị DOM nên kiểm tra trong Console.

### Bài E — Tìm fragment sai và ID trùng

Cho:

~~~html
<nav>
  <a href="#TongQuan">Tổng quan</a>
  <a href="#bai-tap">Bài tập</a>
</nav>

<section id="tongquan">
  <h2>Tổng quan</h2>
</section>

<section id="bai-tap">
  <h2>Bài tập 1</h2>
</section>

<section id="bai-tap">
  <h2>Bài tập 2</h2>
</section>
~~~

1. Tìm ít nhất hai lỗi.
2. Viết lại `href` và `id` để mọi link chỉ đúng mục dự định.
3. Cho biết `document.getElementById("bai-tap")` có giúp phát hiện trùng ID trực tiếp không.
4. Đề xuất một cách tìm số lần ID xuất hiện.

### Bài F — Unicode và percent-encoding

Cho:

~~~html
<h2 id="giới-thiệu">Giới thiệu</h2>
~~~

Và URL:

~~~text
https://hoc.example.test/bai.html#gi%E1%BB%9Bi-thi%E1%BB%87u
~~~

Hãy:

1. Viết giá trị dự kiến của `new URL(url).hash`.
2. Viết chuỗi ID sau khi decode phần sau dấu `#`.
3. Kiểm tra `getElementById()` bằng JavaScript.
4. Nếu có một percent sequence sai, đoạn checker nên làm gì?
5. Vì sao không nên nói “decodeURIComponent + getElementById” là **toàn bộ** thuật toán fragment của HTML Standard?

### Bài G — `getAttribute("href")` và thuộc tính `href` của anchor

Cho tài liệu đang mở tại:

~~~text
https://hoc.example.test/docs/html/bai-1.html
~~~

Không có `<base>`. HTML:

~~~html
<a id="next" href="../bai-2.html#vi-du">Đọc tiếp</a>
~~~

Hãy dự đoán:

1. `document.getElementById("next").getAttribute("href")`.
2. `document.getElementById("next").href`.
3. `document.baseURI`.
4. Khi nào hai kết quả đầu có thể thay đổi trong DOM?
5. Kết quả nào giúp bạn biết **URL cuối trước khi click**?

### Bài H — Một tài liệu trả 200 nhưng fragment thiếu

Trang A:

~~~html
<a href="chuong-2.html#examples">Xem ví dụ ở chương 2</a>
~~~

Trang B (response 200):

~~~html
<h1>Chương 2</h1>
<section id="vi-du">
  <h2>Ví dụ</h2>
</section>
~~~

1. Request tới B có gửi phần `#examples` không?
2. Có thể kết luận link hoạt động từ HTTP status 200 không?
3. Có lỗi ở `href` hay `id`? Đề xuất hai cách sửa.
4. Tại sao kiểm tra ID trên trang A là chưa đủ?
5. Sau khi sửa, phải retest những điều gì?

### Bài I — Phân biệt 404 với redirect tới login

Người kiểm thử thấy ba kết quả:

~~~text
T1: /bai-2.html → 404
T2: /bai-2.html → 302 → /dang-nhap → 200
T3: /bai-2.html → 200, body là "Không tìm thấy"
~~~

Hãy:

1. Giải thích mỗi trường hợp.
2. Nêu vì sao chỉ kiểm tra status của response cuối có thể sai ở T2 và T3.
3. Chọn dữ liệu DevTools/Network cần ghi.
4. Đề xuất một cách xử lý ở server cho T3 nếu tài nguyên thật sự không tồn tại.

### Bài J — Site chuyển từ root sang thư mục con

Trước deploy:

~~~text
http://localhost:3000/bai-1.html
http://localhost:3000/bai-2.html
~~~

Sau deploy:

~~~text
https://hoc.example.test/chuong-html/bai-1.html
https://hoc.example.test/chuong-html/bai-2.html
~~~

HTML cũ:

~~~html
<a href="/bai-2.html">Bài tiếp theo</a>
~~~

1. Tính URL link cũ sau deploy.
2. Sửa link theo hai cách khác nhau.
3. Giải thích ưu/nhược của relative và root-relative có prefix.
4. Nêu một kiểm thử giúp bắt lỗi này **trước khi publish**.

### Bài K — Lỗi khi dùng `href="#"` với JavaScript

Cho:

~~~html
<a href="#" id="go">Đến phần giải thích</a>
<script src="/js/scroll.js" defer></script>
<section id="giai-thich">
  <h2>Giải thích</h2>
</section>
~~~

Hãy:

1. Chỉ ra trường hợp lỗi khi script bị chặn.
2. Sửa anchor để hoạt động không cần script.
3. Nêu cách dùng CSS giúp heading không bị che khi có sticky header.
4. Vì sao không nên dùng class CSS để tạo toàn bộ tên link?
5. Nếu JS được dùng để tăng cường hiệu ứng cuộn, nguyên tắc fallback là gì?

### Bài L — Trình kiểm tra fragment sơ bộ

Với đoạn code ở mục 12, hãy trả lời:

1. Vì sao phải sử dụng `document.baseURI`?
2. Vì sao checker không thể xác minh ID ở `chuong-2.html#vi-du` bằng DOM trang hiện tại?
3. Vì sao cần `try/catch` quanh `new URL()` và `decodeURIComponent()`?
4. Vì sao checker bỏ qua `#:~:text=...`?
5. Vì sao `MISSING` chỉ là tín hiệu cần xác minh?
6. Khi checker trả `OK`, cần thử thao tác bổ sung nào?

### Bài M — `mailto:`, `tel:` và file PDF

Cho:

~~~html
<a href="mailto:tro-giup@example.org">Gửi email</a>
<a href="tel:+84123456789">Gọi hỗ trợ</a>
<a href="/tai-lieu/giao-trinh.pdf" download>Tải giáo trình</a>
~~~

1. Liên kết nào là URL HTTP(S) cần kiểm tra response trực tiếp?
2. Vì sao gửi HTTP HEAD đến `mailto:` là sai cách?
3. Thuộc tính `download` có bảo đảm file PDF tồn tại không?
4. Nếu URL PDF trả 200 với HTML trang lỗi, phát hiện bằng cách nào?
5. Với link email/điện thoại, còn cần kiểm tra nội dung tên link ra sao?

### Bài N — Phân biệt lỗi CSS với lỗi fragment

Cho:

~~~html
<a href="#ket-luan">Đến kết luận</a>
<section id="ket-luan">
  <h2>Kết luận</h2>
</section>
~~~

Trang có sticky header cao khoảng 80 px. Khi click, heading bị che.

1. Đây có chắc là fragment không tồn tại không?
2. Cần xem gì trong DevTools?
3. Đề xuất một đoạn CSS điều chỉnh scroll offset.
4. Nếu tắt CSS mà link lại nhìn như đúng, điều đó gợi ý nguyên nhân nào?
5. Có cần thay `id="ket-luan"` không?

### Bài O — Kiểm thử với JavaScript bị tắt và bị lỗi

Một trang tạo menu như sau:

~~~html
<nav id="menu"></nav>
<script src="/js/render-menu.js" defer></script>
~~~

Yêu cầu:

1. Giải thích vì sao menu có thể rỗng khi JS bị tắt.
2. Nếu scripting enabled nhưng `render-menu.js` trả 404, menu có sẵn không?
3. Viết lại HTML với hai liên kết thật và một fragment hợp lệ.
4. Đề xuất một tính năng mà script có thể thêm nhưng không làm menu gốc biến mất.
5. Viết hai bài thử độc lập: **scripting disabled** và **script 404**.

### Bài P — Xây dựng ma trận kiểm thử tổng hợp

Hãy tự viết **ít nhất mười hai test case** cho một website tài liệu có:

- Một trang tại `/docs/html/intro.html`.
- Một trang `/docs/html/bai-2.html` có section `id="vi-du"`.
- Mục lục gồm `#tong-quan` và `#bai-tap`.
- Một liên kết tới tài liệu PDF nội bộ.
- Một liên kết sang MDN.
- Bản deploy dưới `/docs/` (không phải root).
- Một trang SPA có router client-side.

Mỗi test case phải ghi:

1. Source URL và raw `href`.
2. URL cuối theo base.
3. Đối tượng cần kiểm tra (request hoặc DOM fragment).
4. Công cụ kiểm tra.
5. Kết quả mong đợi.
6. Trường hợp CSS/JavaScript tải lỗi ảnh hưởng ra sao.

### Bài Q — Sửa một trang có nhiều lỗi

Cho trang lỗi:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Trang bài học</title>
    <base href="/tai-lieu/">
  </head>
  <body>
    <nav>
      <a href="#TongQuan">Tổng quan</a>
      <a href="../bai-2.html">Bài 2</a>
      <a href="#" onclick="moBaiTap()">Bài tập</a>
    </nav>

    <main>
      <h1 id="tong-quan">Tổng quan</h1>
      <section id="bai-tap">
        <h2>Bài tập 1</h2>
      </section>
      <section id="bai-tap">
        <h2>Bài tập 2</h2>
      </section>
    </main>
  </body>
</html>
~~~

Giả sử tài liệu thật được phục vụ tại:

~~~text
https://hoc.example.test/docs/html/intro.html
~~~

và Bài 2 tại:

~~~text
https://hoc.example.test/docs/html/bai-2.html
~~~

Hãy:

1. Nêu ít nhất **năm** lỗi/rủi ro.
2. Sửa đường dẫn Bài 2.
3. Sửa `#TongQuan`.
4. Biến “Bài tập” thành link HTML native.
5. Sửa duplicate IDs.
6. Xử lý `<base>` phù hợp với mục đích.
7. Kiểm tra lại khi CSS và JavaScript đều không tải.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý và đáp án sau khi tự làm bài</summary>

**Bài A — Tách tầng lỗi:**

1. URL cuối sai thư mục → **URL resolution/base URL**. Kiểm tra `a.href` và `document.baseURI`.
2. URL đúng nhưng 404 → **Network/server/resource**. Kiểm tra Request URL, status, route/file được deploy.
3. Trang 200 nhưng thiếu `#vi-du` → **fragment/DOM**. Kiểm tra ID trên trang B.
4. ID tồn tại nhưng bị che → **CSS/scroll/visibility**. Kiểm tra computed styles, offset và viewport.
5. Mọi link tương đối chuyển origin khác → nghi vấn **`<base href>`** hoặc script sửa link. Kiểm tra thẻ `base` và DOM `href`.

Trong mọi trường hợp, cần ghi **URL nguồn và URL đích đã phân giải**, không chỉ lỗi nhìn thấy.

**Bài B — Kết quả URL:**

Base:

~~~text
https://hoc.example.test/chuong/html/bai/intro.html
~~~

| Reference | Kết quả |
| --- | --- |
| `bai-2.html` | `https://hoc.example.test/chuong/html/bai/bai-2.html` |
| `./bai-2.html` | `https://hoc.example.test/chuong/html/bai/bai-2.html` |
| `../index.html` | `https://hoc.example.test/chuong/html/index.html` |
| `../../index.html` | `https://hoc.example.test/chuong/index.html` |
| `/bai-2.html` | `https://hoc.example.test/bai-2.html` |
| `/chuong/html/bai/bai-2.html` | `https://hoc.example.test/chuong/html/bai/bai-2.html` |
| `#bai-tap` | `https://hoc.example.test/chuong/html/bai/intro.html#bai-tap` |
| `?lang=en#bai-tap` | `https://hoc.example.test/chuong/html/bai/intro.html?lang=en#bai-tap` |

Các kết quả chỉ xác nhận **phân giải URL**, không xác nhận tài liệu hay ID đã tồn tại.

**Bài C — Trailing slash:**

~~~js
new URL("bai-3.html", "https://hoc.example.test/docs/html").href;
// https://hoc.example.test/docs/bai-3.html

new URL("bai-3.html", "https://hoc.example.test/docs/html/").href;
// https://hoc.example.test/docs/html/bai-3.html
~~~

URL đầu coi `html` là segment cuối giống tên tệp; URL thứ hai coi `html/` là thư mục. Nếu server không chuẩn hóa đường dẫn, link có thể đúng ở một URL nhưng hỏng ở URL kia. Có thể dùng redirect canonical phù hợp hoặc root-relative có prefix/đường dẫn chính xác, cùng kiểm thử trên URL cuối.

**Bài D — Base và fragment:**

Vì có `<base href="https://hoc.example.test/tai-lieu/">`, `href="#faq"` phân giải thành:

~~~text
https://hoc.example.test/tai-lieu/#faq
~~~

Nó không mặc định trỏ tới `https://hoc.example.test/khoa/bai.html#faq`. Một cách sửa:

~~~html
<a href="/khoa/bai.html#faq">Đến FAQ</a>
~~~

Hoặc bỏ `<base>` nếu không cần. Kiểm tra `document.URL`, `document.baseURI`, `getAttribute("href")` và `a.href`.

**Bài E — Hai lỗi:**

- `#TongQuan` không khớp `id="tongquan"` vì case.
- `id="bai-tap"` bị lặp.

Một bản sửa:

~~~html
<nav aria-label="Mục lục">
  <a href="#tong-quan">Tổng quan</a>
  <a href="#bai-tap-1">Bài tập 1</a>
  <a href="#bai-tap-2">Bài tập 2</a>
</nav>

<section id="tong-quan">
  <h2>Tổng quan</h2>
</section>

<section id="bai-tap-1">
  <h2>Bài tập 1</h2>
</section>

<section id="bai-tap-2">
  <h2>Bài tập 2</h2>
</section>
~~~

`getElementById()` chỉ trả một phần tử, không cho biết trực tiếp số lần ID bị dùng lại. Có thể dùng:

~~~js
document.querySelectorAll('[id="bai-tap"]').length;
~~~

hoặc hàm `timIdTrung()` ở mục 13.

**Bài F — Unicode:**

~~~js
const url =
  "https://hoc.example.test/bai.html#gi%E1%BB%9Bi-thi%E1%BB%87u";

const hash = new URL(url).hash;
console.log(hash);
// "#gi%E1%BB%9Bi-thi%E1%BB%87u"

const id = decodeURIComponent(hash.slice(1));
console.log(id);
// "giới-thiệu"

console.log(document.getElementById(id));
// Trả phần tử nếu tài liệu hiện tại có ID đó.
~~~

Với percent sequence sai, ghi trạng thái lỗi và không làm checker crash. HTML Standard có các quy tắc thêm về raw fragment, legacy `name` và fragment đặc biệt, nên ví dụ chỉ là phép kiểm tra thông dụng, không phải thuật toán đầy đủ.

**Bài G — Phân biệt thuộc tính và URL cuối:**

~~~js
const a = document.getElementById("next");

console.log(a.getAttribute("href"));
// "../bai-2.html#vi-du"

console.log(a.href);
// "https://hoc.example.test/docs/bai-2.html#vi-du"

console.log(document.baseURI);
// "https://hoc.example.test/docs/html/bai-1.html"
~~~

`a.href` là URL tuyệt đối đã resolve; `getAttribute()` phản ánh thuộc tính DOM. Nếu script sửa `href` hoặc `<base>` thay đổi, kết quả có thể khác. Dùng `a.href` hoặc `new URL(raw, document.baseURI)` để biết URL trước khi click.

**Bài H — 200 nhưng fragment sai:**

Request HTTP tới `chuong-2.html` không gửi `#examples` làm request target. Status 200 chỉ cho biết tài liệu phản hồi; ở B ID đang là `vi-du`, không phải `examples`.

Hai hướng sửa:

~~~html
<!-- Sửa link ở A: -->
<a href="chuong-2.html#vi-du">Xem ví dụ</a>
~~~

hoặc:

~~~html
<!-- Giữ URL ở A, sửa ID của B: -->
<section id="examples">
  <h2>Ví dụ</h2>
</section>
~~~

Sau sửa, mở lại **trang B**, kiểm tra DOM ID, URL cuối, cuộn/focus và khả năng dùng khi JS lỗi. Tìm ID trên A không nói gì về B.

**Bài I — Ba loại phản hồi:**

- **T1:** HTTP 404 cho B. Kiểm tra path, file/route, redirect không có.
- **T2:** Redirect tới `/dang-nhap` trả 200. URL cuối không còn là tài liệu mong muốn; cần kiểm tra quyền/xác thực và thiết kế đường quay lại.
- **T3:** Trang thông báo lỗi nhưng trả HTTP 200. Đây có thể là cấu hình sai response status hoặc SPA fallback không phân biệt tài nguyên không tồn tại.

Cần ghi Request URL, status từng chặng, Location header, URL cuối, Content-Type và Response body. Với T3, nếu tài nguyên thật sự không tồn tại, server nên trả status thích hợp (thường 404) cùng trang lỗi hữu ích thay vì giả một tài liệu thành công.

**Bài J — Website dưới thư mục con:**

Link cũ:

~~~text
https://hoc.example.test/bai-2.html
~~~

Trong khi mục tiêu là:

~~~text
https://hoc.example.test/chuong-html/bai-2.html
~~~

Hai cách sửa:

~~~html
<!-- Cùng thư mục với bai-1.html, không có base khác: -->
<a href="bai-2.html">Bài tiếp theo</a>

<!-- Hoặc URL bắt đầu từ origin root có đầy đủ prefix: -->
<a href="/chuong-html/bai-2.html">Bài tiếp theo</a>
~~~

Relative giúp di chuyển cả thư mục khi hai trang có cùng cấu trúc, nhưng phụ thuộc base/trailing slash. Root-relative có prefix dễ dự đoán hơn tại origin cụ thể nhưng phải cập nhật khi deploy path thay đổi. Kiểm thử trên staging dưới cùng base path với production.

**Bài K — Hành vi không cần JS:**

~~~html
<a href="#giai-thich">Đến phần giải thích</a>
<section id="giai-thich">
  <h2>Giải thích</h2>
</section>
~~~

Nếu muốn bù sticky header:

~~~css
#giai-thich {
  scroll-margin-top: 5rem;
}
~~~

CSS có thể mất mà tên link vẫn phải đọc được trong HTML. Nếu dùng JS tăng cường cuộn, giữ `href="#giai-thich"` làm fallback native, không chặn mặc định khi tính năng nâng cao chưa sẵn sàng.

**Bài L — Giới hạn checker:**

1. `document.baseURI` là cơ sở đúng để phân giải liên kết tương đối, nhất là khi có `<base>`.
2. DOM trang hiện tại không chứa các ID trong tài liệu khác.
3. URL/percent-encoding không hợp lệ có thể ném lỗi; phải ghi nhận và tiếp tục kiểm tra.
4. Fragment directive không phải ID nguyên văn, nên không dùng một hàm `getElementById()` để kết luận.
5. Legacy `name`, raw fragment, target tạo động hoặc fragment đặc biệt có thể làm checker đơn giản báo `MISSING` không chính xác.
6. Với `OK`, thử click thật, kiểm tra focus/cuộn/visibility, không chỉ nhìn kết quả trong Console.

**Bài M — Scheme và PDF:**

`mailto:` và `tel:` không phải HTTP request thông thường; chúng dựa vào handler phù hợp của hệ điều hành/ứng dụng. Link PDF dùng `/tai-lieu/giao-trinh.pdf` là URL HTTP(S) theo origin trang nếu base phù hợp; kiểm tra Network, status, redirect, Content-Type và body thực. `download` không tạo file hoặc đảm bảo URL tồn tại.

Tên link “Gửi email” và “Gọi hỗ trợ” cần phản ánh hành vi và đối tượng người dùng muốn liên hệ; có thể nêu địa chỉ/số cụ thể khi phù hợp. Không giả định mọi thiết bị đều có app xử lý `mailto:`/`tel:`.

**Bài N — CSS che target:**

Không phải fragment thiếu vì `id="ket-luan"` có sẵn. Kiểm tra DOM, computed position, sticky header height, scroll container và trạng thái `:target`. Một cách:

~~~css
#ket-luan {
  scroll-margin-top: 5rem;
}
~~~

Nếu tắt CSS và link nhìn như đúng, đây là dấu hiệu layout/offset đang gây trở ngại. Không cần thay ID đúng; cần điều chỉnh CSS.

**Bài O — Điều hướng nền tảng:**

Nếu JS bị tắt hoặc `render-menu.js` tải lỗi, vùng `<nav>` nguồn không có link nên người dùng không có menu. Sửa:

~~~html
<nav aria-label="Điều hướng bài học">
  <ul>
    <li><a href="#tong-quan">Tổng quan</a></li>
    <li><a href="#vi-du">Ví dụ</a></li>
  </ul>
</nav>

<main>
  <section id="tong-quan">
    <h1>Kiến thức nền</h1>
  </section>
  <section id="vi-du">
    <h2>Ví dụ</h2>
  </section>
</main>
<script src="/js/enhance-menu.js" defer></script>
~~~

Script có thể thêm đánh dấu mục hiện tại hoặc tìm kiếm. Thử **scripting disabled** và **scripting enabled nhưng script 404** riêng: cả hai trường hợp menu native vẫn hoạt động; thẻ `noscript` (nếu có) không tự trở thành fallback cho 404.

**Bài P — Ma trận gợi ý:** chọn ít nhất 12 ca độc lập từ LNK-05, LNK-07, LNK-09, LNK-12, LNK-16, LNK-17, LNK-19, LNK-26, LNK-27, LNK-28, LNK-30, LNK-33, LNK-39, LNK-40, LNK-43, LNK-45 và LNK-50. Cần ghi rõ điều kiện base, response của server và DOM target của tài liệu đích, không chỉ đặt cột “đúng/sai”. Với tài liệu MDN bên ngoài, kiểm tra truy cập theo thời điểm cụ thể; không coi URL luôn bất biến.

**Bài Q — Một bản HTML sửa phù hợp với điều kiện đã cho:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Trang bài học</title>
    <!-- Không cần <base> khi mọi URL đã có ngữ cảnh rõ. -->
  </head>
  <body>
    <nav aria-label="Mục lục bài">
      <ul>
        <li><a href="#tong-quan">Tổng quan</a></li>
        <li><a href="bai-2.html">Bài 2</a></li>
        <li><a href="#bai-tap-1">Bài tập 1</a></li>
        <li><a href="#bai-tap-2">Bài tập 2</a></li>
      </ul>
    </nav>

    <main>
      <h1 id="tong-quan">Tổng quan</h1>

      <section id="bai-tap-1">
        <h2>Bài tập 1</h2>
      </section>

      <section id="bai-tap-2">
        <h2>Bài tập 2</h2>
      </section>
    </main>
  </body>
</html>
~~~

Đã sửa:

1. Bỏ `<base href="/tai-lieu/">` vốn làm `#...` trỏ tới base khác; có thể giữ base nếu thật sự cần, nhưng khi ấy phải viết URL phù hợp và kiểm tra toàn trang.
2. `#TongQuan` đổi thành `#tong-quan`.
3. `../bai-2.html` đổi thành `bai-2.html` vì hai trang nằm cùng `/docs/html/`.
4. `href="#" onclick="moBaiTap()"` đổi thành link fragment thật.
5. Hai ID `bai-tap` trùng được tách thành `bai-tap-1` và `bai-tap-2`.
6. Menu được tổ chức trong `nav` có danh sách và accessible name.
7. Không cần JS/CSS để các liên kết native có đích.

Khi kiểm tra, mở trang tại đúng `https://hoc.example.test/docs/html/intro.html`, xác nhận URL tuyệt đối của link Bài 2 là `https://hoc.example.test/docs/html/bai-2.html`, và thử các fragment trực tiếp cùng reload.

</details>

## 23. Câu hỏi tự kiểm tra

1. Khi một link “không hoạt động”, cần phân biệt ba tầng kỹ thuật nào trước khi sửa?
2. `href` thuộc thẻ nào để tạo hyperlink native?
3. `<a>` không có `href` có hoạt động như một link thông thường không?
4. Vì sao `href="#"` không phải placeholder tốt?
5. `href=""` có ý nghĩa gì khi phân giải URL?
6. `getAttribute("href")` khác `HTMLAnchorElement.href` như thế nào?
7. `document.baseURI` có luôn bằng `document.URL` không?
8. `<base href>` có thể ảnh hưởng `href="#faq"` như thế nào?
9. `<base target>` có thể giải thích hiện tượng link mở tab mới ngoài dự kiến không?
10. `./`, `../` và `/` đầu URL dùng ba cách tham chiếu nào?
11. Vì sao `/assets/file.svg` có thể sai khi site nằm dưới `/docs/`?
12. Tại sao `https://site.test/docs` và `https://site.test/docs/` cho kết quả relative link khác nhau?
13. `new URL(relative, base)` chứng minh tài nguyên đích có tồn tại không?
14. Nếu server redirect `/docs` tới `/docs/`, cần kiểm tra URL nào để dự đoán link tương đối?
15. Fragment nằm ở vị trí nào trong URL có path, query và fragment?
16. Khi điều hướng tới `/bai.html#vi-du`, phần `#vi-du` có được gửi như HTTP request target không?
17. Vì sao HTTP 200 của tài liệu không chứng minh `#vi-du` hợp lệ?
18. `href="#BaiTap"` có khớp `id="baitap"` không?
19. Vì sao các ID phải duy nhất trong tài liệu?
20. Giá trị `id` có được chứa ASCII whitespace trong HTML conforming không?
21. `name` trên anchor có thể liên quan tới fragment của tài liệu cũ không?
22. Vì sao một checker ID đơn giản có thể báo sai cho `#top`?
23. Fragment `#:~:text=...` có nhất thiết là ID của một element không?
24. `URL.hash` có tự percent-decode khi được đọc không?
25. Vì sao `decodeURIComponent()` có thể ném `URIError`?
26. Vì sao không tự ghép `"#" + id` thành CSS selector khi ID có ký tự đặc biệt?
27. `getElementById()` và `querySelector()` khác nhau về cách nhận đối số như thế nào?
28. Khi ID có thật nhưng heading bị che, bạn nên kiểm tra lớp nào?
29. `scroll-margin-top` có thể giúp trong tình huống nào?
30. Nếu ID chỉ xuất hiện sau khi API chạy, rủi ro với deep link là gì?
31. Vì sao ID tạo ngẫu nhiên ở mỗi lần render có thể làm hỏng bookmark cũ?
32. Link `chuong-2.html#vi-du` phải tìm ID ở tài liệu nào?
33. HTTP status 404, 403 và 5xx có thể gợi ý những lớp lỗi gì?
34. Vì sao trang redirect tới login trả 200 không đồng nghĩa link tài liệu đã hoạt động?
35. Vì sao HTTP 200 của trang 404 giả/fallback có thể đánh lừa link checker?
36. Tại sao HTTP HEAD không kiểm tra được fragment trong body HTML?
37. Một `fetch()` cross-origin lỗi CORS có chứng minh người dùng không thể click link đó không?
38. Vì sao `mailto:` và `tel:` không phù hợp để kiểm tra bằng HEAD/GET HTTP?
39. Khi CSS tải lỗi, điều gì của anchor HTML vẫn cần còn nguyên?
40. Khi JavaScript bị tắt, một mục lục bằng `<a href="#...">` có còn hoạt động không?
41. Vì sao `onclick` cộng `href="#"` không phải fallback tốt?
42. `rel="canonical"` có làm browser tự redirect hoặc sửa `document.baseURI` không?
43. Vì sao cần thử click từ trang nguồn, dán URL đích và reload riêng biệt?
44. Khi một static site deploy dưới subdirectory, hai cách viết link nội bộ thường cần cân nhắc là gì?
45. Người dùng bàn phím và trình đọc màn hình cần gì ngoài một URL đích đúng?

## 24. Ghi nhớ và checklist trước khi bàn giao

**Công thức gỡ lỗi nhanh:**

> **Đọc raw `href` → xác định `document.baseURI` → tính URL tuyệt đối → kiểm tra request/redirect/nội dung tài liệu đích → nếu có `#fragment`, kiểm tra ID trong chính DOM của tài liệu đích → kiểm tra cuộn, focus và khả năng dùng khi CSS/JavaScript lỗi.**

### 24.1. Checklist trước khi kiểm tra link

- Có đúng URL của trang nguồn trong môi trường mục tiêu không?
- Link có `href` thật, tên dễ hiểu và mô tả đúng đích không?
- Có tránh dùng `href="#"` hoặc `href=""` làm placeholder không?
- Có phân biệt hành động (button) với điều hướng (anchor) không?
- Đã ghi `getAttribute("href")` và URL tuyệt đối sau phân giải chưa?
- Có biết `document.baseURI` chịu ảnh hưởng của `<base>` không?
- Có kiểm tra `<base target>` nếu link mở ngữ cảnh ngoài ý muốn không?
- Có nhớ root-relative `/` bắt đầu từ origin root, không phải thư mục của ứng dụng không?
- Có thử cả URL base có và không có trailing slash khi server cho phép không?

### 24.2. Checklist đường dẫn và server

- URL sau phân giải có đúng path, query, scheme và host không?
- Website có prefix triển khai như `/docs/` cần được giữ đúng trong link không?
- Các file/route được tham chiếu đã thực sự được build/deploy chưa?
- Có lỗi chữ hoa/thường trong tên path/file không?
- Có redirect đang thay đổi URL hoặc đưa tới login không?
- Server trả HTTP status phù hợp khi tài liệu thật không tồn tại không?
- Có trường hợp trang lỗi/fallback trả 200 không?
- Có kiểm tra response body/Content-Type khi link tới PDF/ảnh không?
- Có thử deep link trực tiếp và reload, không chỉ click từ client router không?
- Có phân biệt HTTP URL với `mailto:`/`tel:` và các scheme khác không?

### 24.3. Checklist fragment/DOM

- Fragment `#...` có đúng ID trong **tài liệu đích** không?
- ID có phân biệt case, đúng dấu gạch nối và đúng Unicode không?
- ID có duy nhất và không chứa ASCII whitespace không?
- Có nhận biết `#`, `#top`, legacy `a[name]` và text fragments đặc biệt không?
- Nếu URL có percent-encoding, checker có giải mã đúng và xử lý lỗi không?
- Có tránh dùng `querySelector("#" + id)` với ID tùy ý không?
- Có hiểu `URL.hash` không tự decode khi đọc không?
- Nếu ID tồn tại, có kiểm tra target đang bị ẩn hoặc bị header che không?
- Fragment có bị phụ thuộc vào script/API tạo DOM quá muộn không?
- ID có ổn định để bookmark/share URL lâu dài không?
- Có kiểm tra target trong iframe/tài liệu khác thay vì nhầm DOM nguồn không?

### 24.4. Checklist progressive enhancement và khả năng tiếp cận

- Mục lục chính, heading và ID có trong HTML nền tảng chưa?
- Khi JavaScript bị tắt, link native và mục lục có vẫn dùng được không?
- Khi script tải lỗi nhưng scripting bật, menu có còn link HTML thật không?
- Khi CSS không tải, tên link và cấu trúc DOM có còn rõ không?
- Link có accessible name tốt, không chỉ “Bấm vào đây” hoặc icon CSS không?
- Khi điều hướng fragment, người dùng bàn phím có tìm được mục và tiếp tục thao tác không?
- Có xử lý sticky header/offset nếu heading bị che không?
- Các phần tử `details/summary` hoặc nội dung ẩn có cần cơ chế reveal rõ ràng không?
- Có thử trên kích thước màn hình nhỏ và zoom lớn không?

### 24.5. Checklist kiểm thử tự động và báo cáo

- Có ma trận phân biệt URL resolution, HTTP và fragment không?
- Mỗi lỗi có lưu URL nguồn, raw href, baseURI và URL cuối không?
- Có phân biệt kết quả **OK** với **SKIP** hoặc **MISSING cần xác minh** không?
- Công cụ có tránh fetch/chạy code trên website bên ngoài trái quyền không?
- Có nhớ CORS có thể giới hạn crawler chạy trong browser không?
- Có phân biệt `HEAD` với `GET` và nội dung HTML thật không?
- Có kiểm tra cả trang đã build/deploy, không chỉ source repository không?
- Sau sửa, có retest click, dán URL trực tiếp, reload và fragment không?
- Có ghi rõ môi trường và trạng thái CSS/JS khi báo “đã sửa” không?

**Kết luận:** kiểm tra liên kết HTML không chỉ là hỏi “URL có trả HTTP 200 không?”. Một liên kết dùng được cần **đúng địa chỉ sau phân giải**, **đúng tài nguyên**, **đúng fragment trong DOM của tài liệu đích** và **tương tác rõ ràng cho người dùng**. Khi xây tài liệu HTML với liên kết native, ID ổn định và cấu trúc có ngữ nghĩa, bạn vừa giảm lỗi điều hướng vừa giúp trang vẫn hữu ích lúc CSS, JavaScript hoặc mạng gặp sự cố.

### Tài liệu tham khảo

- [WHATWG HTML Living Standard — Links](https://html.spec.whatwg.org/multipage/links.html)
- [WHATWG HTML Living Standard — Browsing the web and fragment navigation](https://html.spec.whatwg.org/multipage/browsing-the-web.html)
- [WHATWG URL Living Standard — Parsing and resolution](https://url.spec.whatwg.org/)
- [MDN — Creating links](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Structuring_content/Creating_links)
- [MDN — Resolving relative references to a URL](https://developer.mozilla.org/en-US/docs/Web/API/URL_API/Resolving_relative_references)
- [MDN — What is a URL?](https://developer.mozilla.org/en-US/docs/Learn_web_development/Howto/Web_mechanics/What_is_a_URL)
- [MDN — `URL()` constructor](https://developer.mozilla.org/en-US/docs/Web/API/URL/URL)
- [MDN — `URL.hash`](https://developer.mozilla.org/en-US/docs/Web/API/URL/hash)
- [MDN — `<a>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a)
- [MDN — `<base>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/base)
- [MDN — `Node.baseURI`](https://developer.mozilla.org/en-US/docs/Web/API/Node/baseURI)
- [MDN — `id` global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/id)
- [MDN — URI fragment](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Fragment)
- [MDN — Text fragments](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Fragment/Text_fragments)
- [MDN — CSS `:target`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:target)
- [MDN — CSS `scroll-margin-top`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/scroll-margin-top)
- [MDN — `Document.getElementById()`](https://developer.mozilla.org/en-US/docs/Web/API/Document/getElementById)
- [MDN — HTTP response status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status)
- [W3C WAI — Links Tutorial](https://www.w3.org/WAI/tutorials/links/)
- [W3C WAI — H93: Ensuring that `id` attributes are unique](https://www.w3.org/WAI/WCAG21/Techniques/html/H93)
- [Nu HTML Checker](https://validator.w3.org/nu/)
