# URL tuyệt đối, tương đối và tham chiếu tới thư mục cha

Trong mô-đun **WEB_HTML**, chúng ta tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, từ cấu trúc trang và siêu dữ liệu đến liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Trình duyệt phân tích HTML thành DOM và tải những tài nguyên được tham chiếu: trang khác, ảnh, CSS, JavaScript, video… Để nội dung và chức năng chính tiếp tục hoạt động khi mạng chậm hoặc JavaScript lỗi, **đường dẫn phải đúng và liên kết cần được biểu diễn bằng HTML thực sự**.

Ở chương **Liên kết và URL**, kỹ năng quan trọng là biết trình duyệt biến `href="bai-tiep.html"` hay `src="../images/hinh.png"` thành địa chỉ nào. Hai chuỗi có thể ngắn và giống nhau trên màn hình nhưng dẫn đến các tài nguyên khác nhau tùy **URL cơ sở** của tài liệu. Hiểu URL tuyệt đối, tham chiếu tương đối và `..` giúp tránh lỗi 404, đường dẫn ảnh bị vỡ, liên kết sai sau khi di chuyển trang, và các vấn đề khi triển khai website dưới một đường dẫn con.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt URL **tuyệt đối**, URL **tương đối theo vị trí tài liệu** và URL **bắt đầu từ gốc của website**.
2. Giải thích vai trò của `./`, `../`, dấu `/` cuối URL, phần truy vấn `?` và phân mảnh `#`.
3. Tính đúng URL đích từ một tham chiếu tương đối và URL cơ sở của trang.
4. Sử dụng `href`, `src`, `action` trong HTML mà không nhầm đường dẫn URL với đường dẫn tệp vật lý của máy chủ.
5. Nhận biết tác động của phần tử `<base>`, URL trong DOM và phương thức `new URL()`.
6. Thiết kế liên kết điều hướng hoạt động được bằng bàn phím và khi JavaScript không chạy; kiểm tra tài nguyên bằng DevTools.

## 2. URL là địa chỉ tài nguyên, không chỉ là đường dẫn tệp

Một **URL** (*Uniform Resource Locator*) là cách xác định địa chỉ để truy cập hoặc tham chiếu tới một tài nguyên. Tài nguyên có thể là trang HTML, hình ảnh, stylesheet, endpoint trả dữ liệu, tệp tải xuống hoặc một đích khác được xử lý theo giao thức tương ứng.

Ví dụ URL đầy đủ:

```text
https://hoc.example.vn/khoa/html/bai-2.html?chedo=doc#vi-du
```

Các thành phần thường gặp:

| Phần | Giá trị trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Scheme** (lược đồ) | `https:` | Cho biết cơ chế truy cập; ở đây là HTTPS. |
| **Host** | `hoc.example.vn` | Tên máy chủ/tên miền. |
| **Path** (đường dẫn URL) | `/khoa/html/bai-2.html` | Đường dẫn định danh tài nguyên trên website. |
| **Query** (truy vấn) | `?chedo=doc` | Thông tin tham số theo quy tắc của ứng dụng. |
| **Fragment** (phân mảnh) | `#vi-du` | Tham chiếu tới một phần/vị trí trong tài nguyên; với HTML thường khớp một `id`. |

Trong URL `https://hoc.example.vn/khoa/html/bai-2.html`, phần `https://hoc.example.vn` là **origin** của website này (gồm scheme, host và cổng nếu có). Hai trang có cùng origin có thể chia sẻ các quy tắc truy cập cùng nguồn của trình duyệt, nhưng việc có cùng origin **không tự bảo đảm** mọi đường dẫn đều tồn tại.

**Lưu ý:** `/khoa/html/bai-2.html` là *đường dẫn URL*, không chắc tương ứng với một tệp `bai-2.html` trên ổ đĩa máy chủ. Framework có thể nhận đường dẫn này bằng router rồi tạo HTML động; máy chủ cũng có thể cấu hình ánh xạ đường dẫn URL đến nơi lưu tệp khác.

## 3. URL tuyệt đối: tự chứa địa chỉ đích

URL tuyệt đối nêu rõ lược đồ và thông tin cần thiết cho loại URL tương ứng. Với trang trên web, dạng quen thuộc nhất là:

```html
<p>
  Tham khảo
  <a href="https://developer.mozilla.org/en-US/docs/Web/HTML">
    tài liệu HTML trên MDN
  </a>.
</p>
```

Chuỗi `https://developer.mozilla.org/en-US/docs/Web/HTML` không phụ thuộc việc tài liệu chứa liên kết được đặt tại `/`, `/khoa/` hay `/khoa/html/`. Vì vậy, URL tuyệt đối phù hợp khi:

- Trỏ đến **website khác**.
- Cần ghi rõ **tên miền và giao thức**, chẳng hạn trong một tài liệu được phân phối ở nhiều nơi.
- Một hệ thống cần địa chỉ đầy đủ để trao đổi giữa nhiều dịch vụ, với điều kiện URL đúng môi trường triển khai.

URL tuyệt đối không nhất thiết là địa chỉ ngoài website. Ví dụ `https://hoc.example.vn/khoa/index.html` vẫn là URL tuyệt đối ngay khi trang hiện tại ở cùng host.

### 3.1. URL có scheme không nhất thiết là một trang HTTPS

```html
<p>
  <a href="mailto:hotro@example.com">Gửi email hỗ trợ</a>
  hoặc <a href="tel:+842812345678">gọi bộ phận hỗ trợ</a>.
</p>
```

`mailto:` và `tel:` là những scheme dùng cho hành động liên hệ, không phải đường dẫn tương đối đến trang HTML. Khả năng hoạt động phụ thuộc thiết bị và ứng dụng xử lý email/cuộc gọi; liên kết không bảo đảm thiết bị có thể gửi email hoặc gọi điện.

Trong liên kết HTTPS thông thường, ưu tiên ghi rõ `https://`. Cú pháp `//cdn.example.vn/anh/logo.svg` là tham chiếu bắt đầu bằng `//` để dùng scheme của URL cơ sở (thường là HTTPS), **không giống** đường dẫn gốc bắt đầu bằng một dấu `/`. Khi không cần cơ chế kế thừa scheme, ghi HTTPS rõ ràng thường dễ kiểm tra hơn.

## 4. Tham chiếu tương đối: được giải theo URL cơ sở

Một tham chiếu như `bai-3.html` hoặc `images/logo.png` **chưa chứa đầy đủ địa chỉ website**. Trình duyệt phải kết hợp nó với **base URL** để tìm ra URL đích.

Giả sử tài liệu hiện tại nằm ở:

```text
https://hoc.example.vn/khoa/html/bai-2.html
```

Các ví dụ sau dùng URL này làm cơ sở và giả định **không có phần tử `<base>` thay đổi URL cơ sở**.

| Tham chiếu trong HTML | URL đích sau khi phân giải |
| --- | --- |
| `bai-3.html` | `https://hoc.example.vn/khoa/html/bai-3.html` |
| `./bai-3.html` | `https://hoc.example.vn/khoa/html/bai-3.html` |
| `assets/icon.svg` | `https://hoc.example.vn/khoa/html/assets/icon.svg` |
| `./assets/icon.svg` | `https://hoc.example.vn/khoa/html/assets/icon.svg` |
| `../index.html` | `https://hoc.example.vn/khoa/index.html` |
| `../images/so-do.png` | `https://hoc.example.vn/khoa/images/so-do.png` |
| `../../lien-he.html` | `https://hoc.example.vn/lien-he.html` |
| `/lien-he.html` | `https://hoc.example.vn/lien-he.html` |

Từ `/khoa/html/bai-2.html`, trình duyệt lấy **thư mục chứa tài liệu** là `/khoa/html/` để giải các đường dẫn không mở đầu bằng `/`, `?` hay `#`. Nó thay phần tên tài nguyên `bai-2.html` bằng đường dẫn tương đối được yêu cầu.

### 4.1. Không có tiền tố và `./`

```html
<nav aria-label="Điều hướng bài học">
  <a href="bai-1.html">Bài trước</a>
  <a href="./bai-3.html">Bài tiếp theo</a>
</nav>
```

Trong ngữ cảnh URL cơ sở ở trên, `bai-3.html` và `./bai-3.html` cùng trỏ tới `/khoa/html/bai-3.html`. Dấu `./` nói rõ “từ vị trí thư mục hiện tại”, nhưng thường không bắt buộc.

### 4.2. Thư mục con trong đường dẫn tương đối

```html
<img
  src="assets/so-do.svg"
  alt="Sơ đồ cấu trúc tài liệu HTML"
  width="640"
  height="360">
```

Tham chiếu `assets/so-do.svg` được giải thành `/khoa/html/assets/so-do.svg`. Nếu tệp thực tế được phục vụ tại `/assets/so-do.svg` ở gốc website, ảnh **không tự tìm đúng tệp** chỉ vì tên giống nhau; phải sửa `src` hoặc cấu hình đường dẫn phục vụ tài nguyên.

## 5. `../`: tham chiếu tới thư mục cha

Trong đường dẫn tương đối, `..` là phân đoạn đặc biệt để đi lên **một cấp trong đường dẫn URL đang được giải**. Có thể kết hợp nhiều lần để đi lên nhiều cấp.

Giữ URL cơ sở:

```text
https://hoc.example.vn/khoa/html/bai-2.html
```

Ta tính từng bước:

```text
Thư mục cơ sở:       /khoa/html/
../                  /khoa/
../../               /
../index.html        /khoa/index.html
../../index.html     /index.html
```

Ví dụ:

```html
<p>
  <a href="../index.html">Danh sách khóa học</a>
  ·
  <a href="../../gioi-thieu.html">Giới thiệu website</a>
</p>

<figure>
  <img
    src="../images/cay-dom.png"
    alt="Minh họa các nút trong cây DOM"
    width="640"
    height="320">
  <figcaption>Cây DOM minh họa.</figcaption>
</figure>
```

Kết quả dự kiến:

- `../index.html` → `https://hoc.example.vn/khoa/index.html`.
- `../../gioi-thieu.html` → `https://hoc.example.vn/gioi-thieu.html`.
- `../images/cay-dom.png` → `https://hoc.example.vn/khoa/images/cay-dom.png`.

**Đừng nhầm `../` trong URL với quyền đi lên thư mục vật lý của máy chủ.** Trình duyệt đang phân giải *đường dẫn URL* theo quy tắc URL, không trực tiếp truy cập hệ thống tệp riêng của máy chủ. Máy chủ vẫn quyết định phản hồi cho đường dẫn đã được tạo.

### 5.1. Không thể dùng `../` để “đi sang tên miền khác”

Một tham chiếu như `../../../index.html` tiếp tục chuẩn hóa về đường dẫn tại gốc của cùng website khi đã lên đủ cấp; nó không đi sang `hoc2.example.vn` và không tự đổi scheme. Muốn trỏ sang origin khác, hãy dùng URL có host tương ứng, chẳng hạn `https://tai-lieu.example.vn/index.html`.

### 5.2. Nhiều `../` có thể khó bảo trì

Nếu di chuyển bài từ `/khoa/html/` sang `/khoa/frontend/html/`, tham chiếu `../images/cay-dom.png` sẽ được giải theo đường dẫn **mới**. Một liên kết trước đó đúng có thể hỏng. Vì vậy, sau khi chuyển trang hoặc đổi cấu trúc route, cần kiểm tra các đường dẫn tương đối có `..` và không dựa vào việc bản xem trước nội bộ trước đây từng chạy đúng.

## 6. Bắt đầu bằng `/`: tham chiếu từ gốc URL của website

Khác với `../`, một đường dẫn bắt đầu bằng **một** dấu `/` được giải từ **gốc đường dẫn của host đang dùng**:

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa/">Các khóa học</a>
  <a href="/tro-giup">Trợ giúp</a>
</nav>

<img
  src="/assets/logo.svg"
  alt="Logo Cửa hàng Mẫu"
  width="120"
  height="48">
```

Dù tài liệu đang ở `/khoa/html/bai-2.html` hay `/blog/bai-5.html`, `/assets/logo.svg` đều được phân giải thành `https://hoc.example.vn/assets/logo.svg` khi origin là `https://hoc.example.vn`.

| Kiểu tham chiếu | Ví dụ | Mốc để phân giải |
| --- | --- | --- |
| Tương đối theo đường dẫn hiện tại | `assets/logo.svg` | Thư mục của URL cơ sở |
| Tham chiếu thư mục cha | `../assets/logo.svg` | Thư mục URL cơ sở, sau đó đi lên một cấp |
| Từ gốc đường dẫn của host | `/assets/logo.svg` | Root path của host thuộc URL cơ sở |
| URL tuyệt đối | `https://hoc.example.vn/assets/logo.svg` | Scheme + host + path đã ghi |

### 6.1. “Gốc website” không luôn là thư mục triển khai của ứng dụng

Giả sử ứng dụng được đặt dưới `https://hoc.example.vn/learning/`, nhưng host còn nhiều ứng dụng khác. Tham chiếu `/assets/logo.svg` vẫn trỏ tới `https://hoc.example.vn/assets/logo.svg`, **không phải** `https://hoc.example.vn/learning/assets/logo.svg`.

Điều này có thể khiến ứng dụng hoạt động ở môi trường phát triển (đặt tại `/`) nhưng lỗi ảnh/CSS/liên kết ở môi trường triển khai (đặt tại `/learning/`). Có thể chọn một trong những cách thiết kế sau, tùy dự án:

1. Dùng đường dẫn tương đối phù hợp với vị trí trang hoặc asset.
2. Cấu hình **base path** của ứng dụng/bộ build để sinh đúng tiền tố `/learning/`.
3. Sử dụng đường dẫn root-relative **có tiền tố triển khai**, ví dụ `/learning/assets/logo.svg`, nếu tiền tố ấy thực sự ổn định.

Không nên sửa bằng cách thêm `../` ngẫu nhiên cho đến khi ảnh hiện được: cần xác định đúng URL cơ sở và URL tài nguyên mà máy chủ phục vụ.

## 7. Dấu `/` cuối URL thay đổi cách phân giải

Một lỗi khó nhận ra là cho rằng URL **có** và **không có** dấu `/` cuối luôn giống nhau khi làm mốc phân giải.

So sánh ba địa chỉ:

```text
A. https://hoc.example.vn/khoa/html/bai-2.html
B. https://hoc.example.vn/khoa/html/
C. https://hoc.example.vn/khoa/html
```

Với tham chiếu `anh.svg`:

| URL cơ sở | URL đích của `anh.svg` |
| --- | --- |
| A: `…/khoa/html/bai-2.html` | `https://hoc.example.vn/khoa/html/anh.svg` |
| B: `…/khoa/html/` | `https://hoc.example.vn/khoa/html/anh.svg` |
| C: `…/khoa/html` | `https://hoc.example.vn/khoa/anh.svg` |

Lý do: URL kết thúc bằng dấu `/` được xem là **đường dẫn thư mục** khi phân giải tham chiếu; còn `…/khoa/html` có phân đoạn cuối `html`, nên tham chiếu `anh.svg` thay phân đoạn cuối đó.

Điều này đúng khi **tính URL**, cho dù máy chủ có thể trả về cùng nội dung cho hai địa chỉ B và C. Nếu máy chủ chuyển hướng từ C sang B, trình duyệt sẽ dùng URL đích sau chuyển hướng làm địa chỉ trang tương ứng, trừ khi có `<base>` thay đổi cơ sở.

### 7.1. Tên `index.html` không có ý nghĩa “tự động” trong phép phân giải

Với URL tài liệu `https://hoc.example.vn/khoa/html/`, máy chủ *có thể* phục vụ tệp `index.html` hoặc nội dung do router tạo ra. Trình duyệt không cần biết tệp thực tế nào tạo ra trang; nó chỉ biết URL kết thúc bằng `/`. Tham chiếu `bai-3.html` sẽ nối vào `/khoa/html/`.

Không suy ra đường dẫn tương đối từ vị trí của tệp HTML trong repository nếu URL phục vụ cho người dùng khác với đường dẫn lưu trên đĩa.

## 8. Query `?` và fragment `#` trong tham chiếu URL

URL không chỉ gồm các phân đoạn thư mục. Trình duyệt còn giải tham chiếu tới **cùng tài liệu** nhưng có query hoặc fragment khác.

Giả sử trang hiện tại là:

```text
https://hoc.example.vn/khoa/html/bai-2.html?chedo=doc
```

| `href` | URL đích dự kiến |
| --- | --- |
| `#vi-du` | `https://hoc.example.vn/khoa/html/bai-2.html?chedo=doc#vi-du` |
| `?chedo=in` | `https://hoc.example.vn/khoa/html/bai-2.html?chedo=in` |
| `bai-3.html?chedo=doc#tong-quan` | `https://hoc.example.vn/khoa/html/bai-3.html?chedo=doc#tong-quan` |
| `../index.html#danh-sach` | `https://hoc.example.vn/khoa/index.html#danh-sach` |

### 8.1. Liên kết tới vùng trong tài liệu

```html
<nav aria-label="Mục lục bài học">
  <a href="#khai-niem">Khái niệm</a>
  <a href="#thuc-hanh">Thực hành</a>
</nav>

<main>
  <h1>Bài học về đường dẫn URL</h1>
  <section aria-labelledby="khai-niem">
    <h2 id="khai-niem">Khái niệm</h2>
    <p>Nội dung giải thích URL.</p>
  </section>
  <section aria-labelledby="thuc-hanh">
    <h2 id="thuc-hanh">Thực hành</h2>
    <p>Bài tập tính đường dẫn.</p>
  </section>
</main>
```

`#thuc-hanh` khớp với một `id="thuc-hanh"` trong tài liệu; trình duyệt thường điều hướng/di chuyển đến đích đó. Không cần JavaScript để có một liên kết phân mảnh cơ bản. Trong ví dụ, `aria-labelledby` trên `section` tham chiếu heading cùng `id`; đó là một quan hệ ngữ nghĩa khác với việc điều hướng bằng fragment.

Nếu `id` không tồn tại, URL vẫn hợp lệ về hình thức nhưng người dùng không đến được vùng mong muốn. Tên `id` phải **duy nhất** trong tài liệu.

### 8.2. Query là dữ liệu dành cho URL đích

```html
<a href="/tim-kiem?q=html&amp;lang=vi">Tìm tài liệu HTML tiếng Việt</a>
```

Trong mã HTML, ký tự `&amp;` dùng để biểu diễn dấu `&` trong **giá trị thuộc tính**. Khi DOM giải mã thuộc tính, URL đích được hiểu có query `?q=html&lang=vi`. Các tham số `q` và `lang` do **ứng dụng đích** quy định; trình duyệt không tự biết `q` có nghĩa “tìm kiếm” nếu máy chủ không xử lý nó.

Không nhầm `?` là một thư mục, hoặc `#` là đường dẫn trên máy chủ. Phần fragment thường được xử lý ở phía trình khách và không được gửi như một phần của request-target HTTP thông thường.

## 9. `<base>` có thể thay đổi toàn bộ phép phân giải

Mặc định, URL cơ sở của các tham chiếu trong HTML thường là **URL của tài liệu**. Tuy nhiên, phần tử `<base href="...">` trong `head` có thể thay đổi URL cơ sở cho **những tham chiếu tương đối**.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Tài liệu khóa học</title>
    <base href="https://hoc.example.vn/khoa/html/">
  </head>
  <body>
    <a href="bai-3.html">Bài tiếp theo</a>
    <img src="assets/so-do.svg" alt="Sơ đồ bài học">
  </body>
</html>
```

Ngay cả khi HTML này được mở qua URL `https://hoc.example.vn/xem-truoc.html`, hai tham chiếu tương đối vẫn được giải lần lượt thành:

```text
https://hoc.example.vn/khoa/html/bai-3.html
https://hoc.example.vn/khoa/html/assets/so-do.svg
```

**Cẩn thận với tác dụng phụ:** `<base>` cũng ảnh hưởng tới liên kết chỉ có fragment `href="#muc-1"`. Nếu base đặt về `https://hoc.example.vn/khoa/html/`, liên kết fragment có thể được giải thành `https://hoc.example.vn/khoa/html/#muc-1` thay vì trỏ tới `#muc-1` của trang `/xem-truoc.html`. Như vậy, một mục lục tưởng là “trong cùng trang” có thể chuyển sang một URL khác.

### 9.1. Khi nào nên dùng `<base>`?

Chỉ dùng nếu bạn **muốn tất cả tham chiếu tương đối liên quan** nhận cùng URL cơ sở đã chọn. Cần kiểm tra liên kết, ảnh, stylesheet, script, form và fragment để tránh thay đổi đích không mong muốn.

Những điểm cần nhớ:

- `<base>` thuộc `head`; nên xuất hiện **trước** các phần tử dùng URL tương đối mà bạn muốn nó chi phối.
- Chỉ **`<base>` đầu tiên có `href`** trong tài liệu được dùng để xác định cơ sở theo quy tắc HTML; đừng tạo nhiều `base[href]` và kỳ vọng chúng áp dụng cho từng vùng.
- Một `<base target="...">` còn có thể thay đổi hành vi mở đích mặc định của một số liên kết/form. Không gắn `target` chỉ để chỉnh CSS.
- URL tuyệt đối có scheme riêng không bị `<base href>` đổi host; tuy nhiên, tham chiếu bắt đầu bằng `/` vẫn được giải theo **origin của base URL**, vốn có thể khác origin của tài liệu nếu `<base>` chỉ sang tên miền khác.
- Không coi `<base>` là cách tự động sửa tất cả link hỏng do cấu hình triển khai. Một base sai có thể làm **nhiều tài nguyên hỏng cùng lúc**.

Trong ứng dụng nhỏ, cấu trúc URL rõ và các tham chiếu được kiểm soát thường dễ bảo trì hơn việc thêm `<base>` mà không tính hết tác động.

## 10. HTML sử dụng URL ở đâu?

Nhiều phần tử dùng URL để tải tài nguyên hoặc thực hiện hành động. Về nguyên tắc, cách phân giải URL có cùng cơ sở, nhưng **ý nghĩa của mỗi thuộc tính khác nhau**.

| Vị trí | Ví dụ | Việc trình duyệt thực hiện |
| --- | --- | --- |
| Liên kết điều hướng | `<a href="../index.html">` | Người dùng kích hoạt để mở tài nguyên đích. |
| Ảnh | `<img src="../images/hinh.png">` | Trình duyệt có thể yêu cầu tài nguyên ảnh. |
| Stylesheet | `<link rel="stylesheet" href="/assets/site.css">` | Yêu cầu CSS để trình bày. |
| Script ngoài | `<script src="/assets/app.js" defer>` | Yêu cầu mã JavaScript và thực thi theo quy tắc của script. |
| Biểu mẫu | `<form action="/tim-kiem" method="get">` | Khi submit, gửi dữ liệu form tới URL tương ứng. |
| Video | `<video src="../media/intro.mp4" controls>` | Trình duyệt có thể tải/phát tệp media. |
| Nguồn trong `picture`/`video` | `<source srcset="/images/hinh.webp">` hoặc `<source src="...">` | Lựa chọn nguồn theo phần tử và thuộc tính áp dụng. |

### 10.1. Liên kết khác nút bấm

```html
<!-- Điều hướng đến trang khác: dùng liên kết có đích URL. -->
<a href="../index.html">Trở lại danh sách bài học</a>

<!-- Thực hiện thao tác hiện tại: dùng button. -->
<button type="button" id="mo-huong-dan">Mở hướng dẫn</button>
```

Đừng dùng `<a href="#" onclick="...">` để thay thế một nút thao tác tại chỗ. Liên kết thật hỗ trợ sao chép địa chỉ, mở tab khác, truy cập bằng bàn phím và điều hướng ngay cả khi JS lỗi. Nếu tác vụ là **gửi form**, dùng `<button type="submit">` trong `form` có `action`/`method` phù hợp.

### 10.2. Khi URL ảnh sai, `alt` vẫn quan trọng

```html
<figure>
  <img
    src="../images/cay-dom.svg"
    alt="Sơ đồ cây DOM gồm html, head, body và các phần tử con"
    width="640"
    height="360">
  <figcaption>Cấu trúc DOM cơ bản.</figcaption>
</figure>
```

Nếu tệp không tồn tại hoặc mạng lỗi, trình duyệt có thể không hiện được hình. Mô tả `alt` phù hợp giúp người dùng vẫn nhận thông tin quan trọng của ảnh trong nhiều tình huống. `alt` không “sửa” URL; sau khi kiểm tra Network, tác giả phải sửa `src` hoặc triển khai tệp tại đúng đường dẫn.

### 10.3. Biểu mẫu không nhất thiết cần JavaScript

```html
<form action="/tim-kiem" method="get">
  <label for="keyword">Từ khóa</label>
  <input id="keyword" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
```

Với `method="get"`, trình duyệt thường tạo URL yêu cầu có tham số `q` tương ứng với dữ liệu nhập. Ví dụ người dùng nhập `html` thì có thể dẫn đến `/tim-kiem?q=html`. Máy chủ phải xử lý route `/tim-kiem` và dữ liệu `q`; HTML không tự lập trình chức năng tìm kiếm.

Đừng dùng form GET cho mật khẩu hoặc dữ liệu nhạy cảm vì các giá trị nằm trong URL có thể bị ghi vào lịch sử, log hoặc xuất hiện ở nơi không mong muốn. Việc chọn GET hay POST phụ thuộc ngữ nghĩa yêu cầu và bảo vệ dữ liệu của hệ thống.

## 11. Kiểm tra phép phân giải qua DOM và JavaScript

Trong trình duyệt, thuộc tính HTML gốc và **URL đã phân giải** là hai thứ bạn có thể quan sát riêng.

```html
<a id="next-lesson" href="../index.html">Danh sách bài học</a>
```

Nếu URL cơ sở là `https://hoc.example.vn/khoa/html/bai-2.html`:

```js
const link = document.querySelector("#next-lesson");

console.log(link.getAttribute("href"));
// "../index.html" — chuỗi tác giả viết trong HTML.

console.log(link.href);
// "https://hoc.example.vn/khoa/index.html" — URL đã phân giải.

console.log(document.baseURI);
// URL cơ sở hiệu lực của tài liệu; có thể bị <base href> thay đổi.
```

Kết quả cuối cùng phụ thuộc **URL cơ sở hiệu lực khi chạy**. Nếu mẫu HTML được mở từ vị trí khác, giá trị `link.href` sẽ khác.

### 11.1. Dùng `new URL()` để tính địa chỉ

```js
const base = "https://hoc.example.vn/khoa/html/bai-2.html";

console.log(new URL("bai-3.html", base).href);
// https://hoc.example.vn/khoa/html/bai-3.html

console.log(new URL("../images/cay-dom.png", base).href);
// https://hoc.example.vn/khoa/images/cay-dom.png

console.log(new URL("/assets/site.css", base).href);
// https://hoc.example.vn/assets/site.css

console.log(new URL("#vi-du", base).href);
// https://hoc.example.vn/khoa/html/bai-2.html#vi-du
```

API `URL` giúp kiểm chứng phép phân giải theo quy tắc URL của trình duyệt mà không cần đoán từ tên thư mục trên ổ đĩa.

### 11.2. Thao tác query có mã hóa đúng

```js
const url = new URL("/tim-kiem", "https://hoc.example.vn");
url.searchParams.set("q", "HTML cơ bản");
url.searchParams.set("lang", "vi");

console.log(url.href);
// https://hoc.example.vn/tim-kiem?q=HTML+c%C6%A1+b%E1%BA%A3n&lang=vi
```

`URLSearchParams` mã hóa giá trị theo quy tắc của query, tránh nối chuỗi thủ công khiến dấu cách, dấu `&` hoặc dấu `#` trong dữ liệu bị hiểu thành ký hiệu cấu trúc URL. Khi ghi một URL có nhiều tham số trực tiếp trong mã nguồn HTML, hãy nhớ mã hóa dấu `&` trong **thuộc tính HTML** bằng `&amp;` như ví dụ ở phần 8.

**An toàn:** Không nhận một URL bất kỳ từ người dùng rồi gắn thẳng vào `href` mà không kiểm tra. Có những scheme như `javascript:` có thể dẫn tới hành vi không mong muốn; ngoài ra liên kết do người khác kiểm soát có thể chuyển người dùng đến website giả mạo. Đối với URL không tin cậy, cần kiểm tra scheme, origin và đích phù hợp theo chính sách ứng dụng, không chỉ dựa vào việc `new URL()` phân tích thành công.

## 12. Ví dụ hoàn chỉnh: trang bài học có nhiều kiểu URL

Giả định website minh họa có cấu trúc URL:

```text
https://hoc.example.vn/
├── index.html
├── gioi-thieu.html
├── assets/
│   ├── logo.svg
│   └── site.css
└── khoa/
    ├── index.html
    ├── images/
    │   └── cay-dom.svg
    └── html/
        ├── bai-2.html      ← trang hiện tại
        └── bai-3.html
```

Sơ đồ trên mô tả **những URL mà máy chủ phục vụ**, không cam kết về cây thư mục vật lý. Trang tại `https://hoc.example.vn/khoa/html/bai-2.html` có thể viết:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Bài 2: Liên kết và URL</title>
    <link rel="stylesheet" href="/assets/site.css">
  </head>
  <body>
    <a href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <a href="/index.html">
        <img
          src="/assets/logo.svg"
          alt="Trang chủ Học HTML"
          width="120"
          height="48">
      </a>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/index.html">Trang chủ</a></li>
          <li><a href="../index.html">Khóa học</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Bài 2: URL tương đối và tuyệt đối</h1>

      <p>
        Khi cần đọc thêm, bạn có thể mở
        <a href="https://developer.mozilla.org/en-US/docs/Web/HTML">
          tài liệu HTML trên MDN
        </a>.
      </p>

      <section aria-labelledby="anh-title">
        <h2 id="anh-title">Cây DOM</h2>
        <figure>
          <img
            src="../images/cay-dom.svg"
            alt="Sơ đồ phân cấp các nút trong tài liệu HTML"
            width="640"
            height="360">
          <figcaption>Ảnh minh họa từ thư mục của khóa học.</figcaption>
        </figure>
      </section>

      <section aria-labelledby="practice-title">
        <h2 id="practice-title">Thực hành</h2>
        <p>Thử tính các URL đích trước khi nhấp vào liên kết.</p>
        <p>
          <a href="bai-3.html">Chuyển tới bài 3</a>
          ·
          <a href="../../gioi-thieu.html">Giới thiệu website</a>
        </p>
      </section>
    </main>
  </body>
</html>
```

**Giải thích các URL:**

1. `/assets/site.css`, `/assets/logo.svg` và `/index.html` đi từ **gốc host**, không phụ thuộc thư mục trang.
2. `../index.html` quay từ `/khoa/html/` về `/khoa/index.html`.
3. `../images/cay-dom.svg` đi từ `/khoa/html/` về `/khoa/images/cay-dom.svg`.
4. `bai-3.html` nằm cùng thư mục URL với bài 2.
5. `../../gioi-thieu.html` đi lên hai cấp từ `/khoa/html/` về gốc `/gioi-thieu.html`.
6. URL MDN là tuyệt đối, hướng tới origin khác.
7. `href="#noi-dung"` tham chiếu đến `id="noi-dung"` trong cùng trang theo URL cơ sở mặc định.

Các điều hướng bằng `a[href]` vẫn hoạt động khi JavaScript không tải. Phần chữ và cấu trúc trang vẫn có thể sử dụng khi CSS không tải. Nếu ảnh bị lỗi mạng, `alt` cung cấp mô tả thay thế; tuy nhiên, **việc tài nguyên thật sự tồn tại** vẫn phải xác minh ở máy chủ.

## 13. Lỗi thường gặp và cách sửa

| Lỗi hoặc ngộ nhận | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “`bai-3.html` luôn nằm ở gốc website.” | Nó được giải từ thư mục URL cơ sở. | Xem URL của trang, tính đúng thư mục hiện tại. |
| “`../` đi lên thư mục của source code.” | Nó điều chỉnh các phân đoạn **URL**. | Dựa vào URL đang phục vụ, không dựa vào repository. |
| “`/assets/logo.svg` nằm trong thư mục con `/learning/` của app.” | Một dấu `/` đầu đường dẫn đưa về root path của host. | Sử dụng tiền tố triển khai hoặc cấu hình base path. |
| “`/khoa/html` và `/khoa/html/` luôn giải link như nhau.” | Dấu `/` cuối làm thay đổi thư mục cơ sở. | Phân giải thử bằng `new URL()` và xem redirect. |
| “Hai dấu `//` đầu URL cũng chỉ gốc host hiện tại.” | `//host/path` chỉ định host và kế thừa scheme. | Phân biệt `/path` với `//host/path`; ưu tiên HTTPS đầy đủ khi cần. |
| “`href="#muc"` chắc chắn là cùng trang.” | `<base href>` có thể chuyển URL cơ sở tới nơi khác. | Kiểm tra `document.baseURI` và `link.href`. |
| “Đường dẫn đúng cú pháp thì tệp sẽ tồn tại.” | Router/server có thể trả `404` hoặc redirect. | Kiểm tra phản hồi thực tế ở Network. |
| “Query và fragment là phần tên tệp.” | Chúng là những thành phần khác trong URL. | Phân biệt path, query và fragment. |
| “Nối query bằng chuỗi nào cũng được.” | Dữ liệu chứa ký tự `&`, `#`, khoảng trắng có thể gây lỗi. | Dùng `URL`/`URLSearchParams` và mã hóa HTML phù hợp. |
| “Dùng `div onclick` vẫn giống liên kết.” | Không có hành vi điều hướng gốc và dự phòng khi JS lỗi. | Dùng `a` với `href` thật cho điều hướng. |
| “Bật JavaScript là tự sửa các URL tương đối bị sai.” | Script không biết ý định liên kết của tác giả nếu không có quy tắc. | Sửa nguồn HTML/cấu hình route và kiểm tra tất cả URL đích. |

## 14. Quy trình kiểm tra trong trình duyệt

### Bước 1 — Xác định URL cơ sở thật

Mở trang qua địa chỉ sẽ dùng trong sản phẩm, không chỉ `file:///` từ ổ đĩa. Kiểm tra thanh địa chỉ sau redirect và chạy `document.baseURI` trong Console. Nếu tồn tại `<base href>`, ghi lại ảnh hưởng của nó.

### Bước 2 — Kiểm tra URL đích trước khi nhấp

Di chuột qua liên kết hoặc xem thuộc tính `href` đã phân giải trong DevTools. Đối chiếu `getAttribute("href")` với `element.href`. Với ảnh/CSS, xem `src`/`href` và request thực tế trong tab Network.

### Bước 3 — Thử các tài nguyên và tình huống lỗi

Tải lại trang với cache tắt nếu cần. Chú ý các response `404`, `403`, redirect, sai scheme/host, và tệp ở sai đường dẫn. Nếu phần HTML chính hiển thị nhưng ảnh vỡ, kiểm tra `src`; nếu mất trình bày, kiểm tra `link[rel="stylesheet"]`.

### Bước 4 — Thử website ở nhiều đường dẫn

Nếu dự án có môi trường staging tại `/test/` và production tại `/learning/`, hãy thử cả hai hoặc cấu hình base path nhất quán. Đường dẫn root-relative không tự thêm tiền tố deploy.

### Bước 5 — Thử thao tác bằng bàn phím và khi không có script

Sử dụng Tab/Shift+Tab để duyệt liên kết và Enter để kích hoạt. Tắt JavaScript rồi xác nhận liên kết, mục lục bằng fragment và form GET quan trọng vẫn hoạt động. Đảm bảo nhãn liên kết thể hiện đích hoặc mục đích rõ ràng; “Xem điều kiện giao hàng” hữu ích hơn nhiều liên kết chỉ ghi “Bấm vào đây”.

### Bước 6 — Kiểm tra HTML và kiểm tra thủ công

Chạy [Nu HTML Checker](https://validator.w3.org/nu/) để phát hiện nhiều lỗi cú pháp HTML. Nhưng validator không thể biết `../index.html` là đúng route trong dự án hay không: phải truy cập URL, xem request, xác minh máy chủ và thực hiện kiểm thử điều hướng.

## 15. Bài thực hành: tính URL đích và sửa liên kết

**Bối cảnh.** Một trang học tập đang được phục vụ tại:

```text
https://hoc.example.vn/hoc/web/html/bai-02.html
```

Giả định không có `<base>`, không có chuyển hướng, và máy chủ công bố các tài nguyên sau:

```text
https://hoc.example.vn/
├── index.html
├── tro-giup.html
└── hoc/
    ├── index.html
    ├── assets/
    │   └── bieu-do.svg
    └── web/
        ├── tong-quan.html
        └── html/
            ├── bai-02.html      ← tài liệu hiện tại
            └── bai-03.html
```

### Phần A — Tính địa chỉ sau khi phân giải

Cho các giá trị `href` hoặc `src` sau:

1. `bai-03.html`
2. `./bai-03.html`
3. `../tong-quan.html`
4. `../../index.html`
5. `../../../index.html`
6. `../../assets/bieu-do.svg`
7. `/tro-giup.html`
8. `#bai-tap`
9. `?chedo=in`

Hãy viết **URL đầy đủ** mà trình duyệt sẽ tính cho mỗi giá trị. Với 8 và 9, giả định URL tài liệu không có sẵn query/fragment.

### Phần B — Viết HTML đúng ngữ nghĩa

1. Tạo một `nav` chứa liên kết tới trang tiếp theo và trang tổng quan của chương web.
2. Chèn ảnh biểu đồ có `src` tương đối từ thư mục bài hiện tại, `alt` mô tả nội dung và kích thước dự kiến.
3. Thêm liên kết tới trang trợ giúp từ gốc host.
4. Tạo một `section` có `id="bai-tap"` cùng liên kết mục lục `href="#bai-tap"`.
5. Kiểm tra xem các liên kết còn đi đúng nếu chuyển URL trang thành `https://hoc.example.vn/hoc/web/html/bai-02/` hay không. Giải thích vì sao các tham chiếu tương đối bị đổi đích.

### Tự đối chiếu phần A

| Tham chiếu | URL đích |
| --- | --- |
| `bai-03.html` | `https://hoc.example.vn/hoc/web/html/bai-03.html` |
| `./bai-03.html` | `https://hoc.example.vn/hoc/web/html/bai-03.html` |
| `../tong-quan.html` | `https://hoc.example.vn/hoc/web/tong-quan.html` |
| `../../index.html` | `https://hoc.example.vn/hoc/index.html` |
| `../../../index.html` | `https://hoc.example.vn/index.html` |
| `../../assets/bieu-do.svg` | `https://hoc.example.vn/hoc/assets/bieu-do.svg` |
| `/tro-giup.html` | `https://hoc.example.vn/tro-giup.html` |
| `#bai-tap` | `https://hoc.example.vn/hoc/web/html/bai-02.html#bai-tap` |
| `?chedo=in` | `https://hoc.example.vn/hoc/web/html/bai-02.html?chedo=in` |

### Một mẫu tự đối chiếu phần B

```html
<nav aria-label="Điều hướng bài học">
  <a href="bai-03.html">Bài tiếp theo</a>
  <a href="../tong-quan.html">Tổng quan về web</a>
  <a href="#bai-tap">Đến bài tập</a>
</nav>

<main>
  <h1>Đường dẫn URL trong HTML</h1>

  <figure>
    <img
      src="../../assets/bieu-do.svg"
      alt="Sơ đồ mô tả cấu trúc các địa chỉ URL trong khóa học"
      width="640"
      height="360">
    <figcaption>Ví dụ phân giải URL tương đối.</figcaption>
  </figure>

  <section id="bai-tap" aria-labelledby="bai-tap-title">
    <h2 id="bai-tap-title">Bài tập</h2>
    <p>Thử tính địa chỉ của các liên kết ở trên.</p>
    <p><a href="/tro-giup.html">Xem trang trợ giúp</a>.</p>
  </section>
</main>
```

Nếu tài liệu được chuyển từ `…/bai-02.html` sang `…/bai-02/`, `bai-03.html` sẽ được giải thành `…/bai-02/bai-03.html`; `../tong-quan.html` sẽ thành `…/html/tong-quan.html`. Vì vậy, phải xem lại cấu trúc route, redirect hoặc đổi tham chiếu. Cách sửa nên dựa trên URL đích mong muốn, không chỉ thêm dấu `../` theo cảm giác.

## 16. Tài liệu tra cứu

- [WHATWG URL Standard](https://url.spec.whatwg.org/): mô hình URL, phân giải và chuẩn hóa tham chiếu.
- [WHATWG HTML Living Standard — Hyperlinks](https://html.spec.whatwg.org/multipage/links.html#links): quan hệ liên kết trong tài liệu HTML.
- [WHATWG HTML Living Standard — The base element](https://html.spec.whatwg.org/multipage/semantics.html#the-base-element): tác động của `base` tới URL cơ sở.
- [MDN — Resolving relative references to a URL](https://developer.mozilla.org/en-US/docs/Web/API/URL_API/Resolving_relative_references): quy tắc và ví dụ phân giải URL tương đối.
- [MDN — URL() constructor](https://developer.mozilla.org/en-US/docs/Web/API/URL/URL): tạo và phân giải URL trong JavaScript.
- [MDN — `<a>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): liên kết điều hướng và cách sử dụng ngữ nghĩa.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp tài liệu; không thay cho kiểm tra URL đích có hoạt động.

## Ghi nhớ

**URL tuyệt đối xác định địa chỉ đầy đủ; URL tương đối được tính theo URL cơ sở của tài liệu.** Không có dấu `/` đầu thì tham chiếu thường xuất phát từ thư mục của URL cơ sở; `./` chỉ cùng cấp, `../` đi lên một cấp, còn `/` bắt đầu từ gốc đường dẫn của host thuộc base URL. Dấu `/` cuối, `<base>`, query `?` và fragment `#` đều có thể thay đổi kết quả phân giải. Hãy dùng `a[href]` thật cho điều hướng, kiểm tra đích trong DOM/Network và bảo đảm nội dung thiết yếu vẫn sử dụng được khi CSS hay JavaScript không tải.
