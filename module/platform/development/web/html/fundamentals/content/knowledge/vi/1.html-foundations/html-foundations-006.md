# Tạo tệp HTML, mở bằng trình duyệt và quan sát bằng công cụ phát triển

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Tạo và lưu một tệp `.html` đúng định dạng, mã hóa UTF-8 và có cấu trúc HTML cơ bản.
2. Mở tệp trực tiếp trong trình duyệt, chỉnh sửa mã nguồn và tải lại trang để xem kết quả.
3. Dùng **Developer Tools (DevTools)** để xác định phần tử trên trang, quan sát cây DOM và thử thay đổi nội dung tạm thời.
4. Kiểm tra **Console** và **Network** để phát hiện một số vấn đề khi trình duyệt phân tích HTML hoặc tải tài nguyên.
5. Phân biệt nội dung trong tệp HTML, cấu trúc DOM mà trình duyệt tạo ra và giao diện đang hiển thị.

Đây là bài thực hành thuộc phần **Nền tảng HTML** của module **WEB_HTML**. Những thói quen tạo tài liệu đúng ngữ nghĩa, khai báo siêu dữ liệu và kiểm tra cách trình duyệt xử lý tài nguyên sẽ là nền tảng để xây dựng trang dễ tiếp cận, dùng được cả khi kết nối chậm hoặc một tài nguyên bị lỗi.

## 1. Cần chuẩn bị gì?

- Một **trình soạn thảo văn bản thuần**, chẳng hạn Visual Studio Code, Notepad hoặc trình soạn thảo tương tự. Không dùng trình xử lý văn bản như Word để tạo mã HTML.
- Một **trình duyệt hiện đại**, chẳng hạn Chrome, Edge hoặc Firefox.
- Một thư mục riêng cho bài tập, ví dụ `thuc-hanh-html`.

Bạn **chưa cần cài thư viện, framework hay máy chủ web**. Trình duyệt có thể đọc trực tiếp tệp HTML trên máy tính. Sau này, khi cần kiểm tra yêu cầu HTTP và hành vi tải tài nguyên chính xác hơn, bạn sẽ dùng máy chủ phát triển cục bộ.

### Tạo đúng tên tệp

Tạo thư mục và một tệp có tên chính xác là `index.html`:

~~~text
thuc-hanh-html/
└── index.html
~~~

Nếu dùng Windows File Explorer, hãy bật hiển thị **phần mở rộng tên tệp** để chắc chắn tên thật là `index.html`, không phải `index.html.txt`. Chọn mã hóa **UTF-8** trong trình soạn thảo để tiếng Việt có dấu được lưu đúng. HTML là văn bản thuần; phần mở rộng `.html` giúp hệ điều hành và trình duyệt nhận biết cách mở tệp.

## 2. Viết tài liệu HTML đầu tiên

Mở `index.html` trong trình soạn thảo, nhập toàn bộ nội dung dưới đây rồi lưu bằng **Ctrl+S** (hoặc **Cmd+S** trên macOS).

~~~html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Trang thực hành HTML đầu tiên.">
  <title>Nhật ký học HTML</title>
</head>
<body>
  <header>
    <h1>Nhật ký học HTML</h1>
    <p>Tôi đang học cách tạo và kiểm tra một trang web.</p>
  </header>

  <main>
    <h2>Việc cần làm</h2>
    <ul>
      <li>Tạo tệp HTML.</li>
      <li>Mở tệp trong trình duyệt.</li>
      <li>Quan sát DOM bằng DevTools.</li>
    </ul>

    <p><a href="#ghi-chu">Chuyển đến ghi chú</a></p>

    <section id="ghi-chu">
      <h2>Ghi chú</h2>
      <p>Trình duyệt đọc HTML để tạo cấu trúc trang.</p>
    </section>
  </main>

  <footer>
    <p>Đây là trang thực hành trên máy cá nhân.</p>
  </footer>
</body>
</html>
~~~

### Hiểu cấu trúc trước khi chạy

| Thành phần | Vai trò |
| --- | --- |
| `<!DOCTYPE html>` | Yêu cầu trình duyệt dùng chế độ tiêu chuẩn của HTML hiện đại. |
| `<html lang="vi">` | Phần tử gốc; `lang="vi"` xác định ngôn ngữ tài liệu, hỗ trợ công cụ đọc màn hình và xử lý ngôn ngữ. |
| `<head>` | Chứa siêu dữ liệu; thông tin bên trong thường không được hiển thị như nội dung trang. |
| `<meta charset="UTF-8">` | Khai báo bộ mã ký tự để trình duyệt giải mã chính xác tiếng Việt. |
| `<meta name="viewport" ...>` | Hướng dẫn cách đặt vùng nhìn trên thiết bị di động. |
| `<meta name="description" ...>` | Cung cấp mô tả ngắn về tài liệu cho những hệ thống có sử dụng siêu dữ liệu này. |
| `<title>` | Tên trang thường xuất hiện trên tab trình duyệt và trong dấu trang. |
| `<body>` | Chứa nội dung hiển thị: tiêu đề, đoạn văn, liên kết và danh sách. |
| `<header>`, `<main>`, `<section>`, `<footer>` | Đánh dấu các vùng nội dung theo ý nghĩa, hỗ trợ việc đọc và điều hướng trang. |
| `<h1>`, `<h2>`, `<p>`, `<ul>`, `<li>` | Biểu diễn hệ thống tiêu đề, đoạn văn và danh sách; mỗi thẻ có ngữ nghĩa riêng. |
| `<a href="#ghi-chu">` | Liên kết đến phần tử có `id="ghi-chu"` trong cùng tài liệu. |

Thụt đầu dòng và dòng trống giúp **con người** đọc mã dễ hơn; chính các thẻ và quan hệ lồng nhau mới quyết định cấu trúc HTML. Trang chưa có CSS vẫn dùng được: người xem đọc được nội dung, kích hoạt liên kết và nhận biết các tiêu đề. Đó là một lợi ích của HTML đúng ngữ nghĩa.

## 3. Mở tệp trong trình duyệt

Có hai cách thông dụng:

1. Mở thư mục `thuc-hanh-html`, nhấp đúp vào `index.html` và chọn trình duyệt nếu hệ thống yêu cầu.
2. Mở trình duyệt, dùng **Ctrl+O** (trên macOS thường là **Cmd+O**) rồi chọn tệp `index.html`.

Kết quả mong đợi:

- Tab có tiêu đề **Nhật ký học HTML**.
- Trang có tiêu đề lớn, đoạn giới thiệu, danh sách ba việc, liên kết **Chuyển đến ghi chú** và phần ghi chú bên dưới.
- Nhấp liên kết sẽ chuyển đến vị trí có `id="ghi-chu"`; URL có thể xuất hiện đoạn `#ghi-chu` ở cuối.

Thanh địa chỉ có thể bắt đầu bằng `file:///` vì trình duyệt đang đọc **tệp cục bộ**. Đây không phải địa chỉ website được phục vụ qua `http://` hoặc `https://`. Một số khả năng như truy cập tài nguyên từ mã JavaScript, kiểm tra mã trạng thái HTTP hoặc xử lý yêu cầu qua mạng sẽ khác khi trang chạy bằng `file://`.

### Quan sát vòng lặp sửa – lưu – tải lại

Trong trình soạn thảo, đổi:

~~~html
<h1>Nhật ký học HTML</h1>
~~~

thành:

~~~html
<h1>Tôi đang thực hành HTML</h1>
~~~

Lưu tệp, quay lại trình duyệt rồi nhấn **F5** hoặc **Ctrl+R** (macOS: **Cmd+R**). Tiêu đề lớn trên trang phải thay đổi. Nếu bạn chỉ sửa trong trình soạn thảo mà **chưa lưu**, trình duyệt vẫn đọc nội dung cũ. Nếu đã lưu nhưng chưa tải lại, tab đang mở có thể vẫn hiển thị bản cũ.

Lưu ý rằng tiêu đề lớn `<h1>` và tiêu đề tab `<title>` là **hai phần tử khác nhau**. Sửa `<h1>` không làm thay đổi `document.title` hoặc chữ trên tab.

## 4. Quan sát HTML bằng DevTools

DevTools là bộ công cụ có sẵn trong trình duyệt. Bạn có thể mở bằng **F12**, **Ctrl+Shift+I** (Windows/Linux) hoặc **Cmd+Option+I** (macOS); cũng có thể nhấp chuột phải lên nội dung và chọn **Inspect / Kiểm tra**. Giao diện và tên tab khác nhau đôi chút giữa các trình duyệt.

### 4.1. Elements / Inspector: nhìn cây DOM

1. Chọn tab **Elements** (Chrome/Edge) hoặc **Inspector** (Firefox).
2. Bấm biểu tượng **chọn phần tử trên trang** (thường là hình con trỏ trong ô vuông), rồi nhấp vào tiêu đề lớn.
3. Quan sát thẻ `<h1>` được chọn trong cây. Mở rộng các nút `<html>`, `<head>` và `<body>` để thấy quan hệ cha – con.
4. Tìm `<section id="ghi-chu">` và xác minh nó nằm trong `<main>`.

Hình dung một phần cây DOM tương ứng:

~~~text
#document
└── html (lang="vi")
    ├── head
    │   ├── meta (charset="UTF-8")
    │   ├── meta (viewport)
    │   ├── meta (description)
    │   └── title
    └── body
        ├── header
        │   ├── h1
        │   └── p
        ├── main
        │   ├── h2
        │   ├── ul
        │   ├── p → a
        │   └── section#ghi-chu
        └── footer
~~~

**HTML nguồn** là chuỗi ký tự bạn lưu trong `index.html`. Trình duyệt **phân tích cú pháp (parse)** chuỗi đó và tạo **Document Object Model (DOM)** gồm các nút có quan hệ cha – con. DevTools hiển thị **DOM hiện tại**, có thể đã được trình duyệt sửa lỗi cấu trúc hoặc đã bị JavaScript thay đổi. Giao diện nhìn thấy trên màn hình là kết quả trình duyệt dùng DOM cùng các quy tắc trình bày để dựng trang.

Chẳng hạn, nếu thẻ HTML được lồng sai hoặc thiếu thẻ đóng, trình duyệt có thể tự điều chỉnh DOM. Vì vậy **trang vẫn hiển thị không có nghĩa mã HTML đã đúng**. Khi cần so sánh, hãy xem cả nội dung tệp trong trình soạn thảo và cây Elements; bạn cũng có thể dùng **View Page Source / Xem nguồn trang** để xem HTML nguồn.

### 4.2. Sửa thử trong Elements và hiểu giới hạn

Nhấp đúp vào nội dung chữ bên trong `<h1>` ở bảng Elements, đổi thành **Đã sửa trong DevTools** rồi nhấn Enter. Văn bản trên trang sẽ đổi ngay.

Nhấn tải lại trang: thay đổi vừa rồi **biến mất**. Lý do là bạn đã sửa **DOM trong bộ nhớ của tab**, không sửa tệp `index.html`. Muốn lưu thay đổi vĩnh viễn cho bài tập này, hãy chỉnh trong trình soạn thảo, lưu và tải lại.

### 4.3. Console: hỏi trình duyệt đang hiểu gì

Mở tab **Console**. Nhập từng biểu thức dưới đây, nhấn Enter và xem kết quả:

~~~js
document.title
document.documentElement.lang
document.querySelector("h1").textContent
document.querySelector("#ghi-chu") !== null
location.protocol
~~~

| Biểu thức | Điều cần quan sát |
| --- | --- |
| `document.title` | Trả về `"Nhật ký học HTML"` nếu bạn chưa sửa `<title>`. |
| `document.documentElement.lang` | Trả về `"vi"`. |
| `document.querySelector("h1").textContent` | Trả về nội dung hiện có của tiêu đề lớn trong DOM. |
| `document.querySelector("#ghi-chu") !== null` | Trả về `true` nếu tìm thấy phần tử có ID tương ứng. |
| `location.protocol` | Thường là `"file:"` khi mở trực tiếp tệp từ máy. |

Chưa cần học cú pháp JavaScript ở đây: các lệnh chỉ giúp **đọc trạng thái trang**. Console còn hiển thị lỗi và cảnh báo, nhưng một Console không có lỗi **không đảm bảo** HTML hợp lệ hoặc trang đã dễ tiếp cận. Đừng dán lệnh không rõ nguồn gốc vào Console.

### 4.4. Network: trình duyệt tải gì và khi nào?

1. Mở tab **Network / Mạng** trước khi tải lại.
2. Tải lại trang. Tìm mục tài liệu chính, thường có tên `index.html`; có thể dùng bộ lọc **Doc / Document**.
3. Nhấp vào tài nguyên nếu nó xuất hiện, quan sát thông tin về tên, đường dẫn, loại và thời điểm tải. Nếu dùng `file://`, trình duyệt có thể không hiển thị mã HTTP như `200` hay `404`.
4. Để tự tạo một lỗi có thể quan sát, tạm thêm dòng sau vào bên trong `<main>`, lưu và tải lại:

~~~html
<img src="images/khong-ton-tai.png" alt="Ảnh minh họa chưa có sẵn">
~~~

Vì chưa tạo tệp `images/khong-ton-tai.png`, trình duyệt **không tải được ảnh**. Giao diện có thể hiển thị dấu ảnh hỏng hoặc văn bản thay thế, tùy trình duyệt. Kiểm tra Network và Console để tìm đường dẫn lỗi; với tệp cục bộ, bạn có thể thấy lỗi kiểu `ERR_FILE_NOT_FOUND` thay vì HTTP `404`. Thuộc tính `alt` giúp truyền đạt ý nghĩa của ảnh khi người dùng không nhìn thấy ảnh, nhưng **không sửa được đường dẫn sai**.

Xóa dòng ảnh thử nghiệm sau khi quan sát. Nếu muốn ảnh tải thành công, bạn phải đặt **tệp ảnh thực** vào thư mục `images` và dùng đúng tên, đúng đường dẫn tương đối, kể cả chữ hoa/chữ thường trên hệ thống phân biệt chúng.

Khi học về yêu cầu HTTP hoặc mô phỏng mạng chậm, hãy mở trang qua **máy chủ phát triển cục bộ** để tab Network phản ánh yêu cầu và mã trạng thái HTTP. Chẳng hạn, nếu máy đã cài Python, có thể mở terminal tại thư mục `thuc-hanh-html`, chạy `python -m http.server 8000` rồi truy cập `http://localhost:8000/`. Đây là bước **tùy chọn**; bài học tạo tệp và quan sát DOM vẫn thực hiện được qua `file://`. Với trang phục vụ qua HTTP, tùy chọn **Throttling** trong Network giúp thử kết nối chậm; một nội dung HTML có ngữ nghĩa vẫn phải đọc và sử dụng được khi ảnh hoặc tài nguyên phụ chưa tải xong.

## 5. Ba lớp cần phân biệt

| Lớp | Bạn quan sát ở đâu? | Khi nào thay đổi? |
| --- | --- | --- |
| **Tệp HTML nguồn** | Trình soạn thảo; View Page Source | Khi bạn sửa và **lưu** tệp. |
| **DOM hiện tại** | DevTools → Elements/Inspector; Console | Khi trình duyệt phân tích tài liệu hoặc JavaScript/DevTools sửa các nút. |
| **Giao diện trang** | Vùng hiển thị của trình duyệt | Khi DOM, kiểu hiển thị hoặc điều kiện hiển thị thay đổi. |

Một cách hình dung đơn giản:

~~~text
Tệp index.html
      │ Trình duyệt đọc và phân tích cú pháp
      ▼
     DOM ───────────► Nội dung được bố trí và vẽ lên màn hình
      │
      └── Gặp tham chiếu đến ảnh/CSS/JS → tìm và tải tài nguyên liên quan
~~~

Trong thực tế, trình duyệt có thể **phân tích và hiển thị dần** khi dữ liệu tới, đồng thời tải các tài nguyên được tham chiếu. Bởi vậy, kiểm tra cả Elements và Network giúp xác định lỗi đến từ **cấu trúc HTML** hay **đường dẫn/tải tài nguyên**.

## 6. Xử lý những trục trặc phổ biến

| Hiện tượng | Nguyên nhân nên kiểm tra | Cách xác minh và xử lý |
| --- | --- | --- |
| Tệp mở trong trình soạn thảo, hoặc hiển thị như văn bản thay vì trang | Tên tệp thật là `index.html.txt` hoặc mở bằng ứng dụng không phù hợp | Hiển thị phần mở rộng; đổi đúng thành `index.html` và mở bằng trình duyệt. |
| Chữ tiếng Việt bị sai dấu | Nội dung lưu sai mã hóa hoặc khai báo `charset` không khớp | Lưu lại tệp dưới UTF-8, giữ `<meta charset="UTF-8">` gần đầu `<head>`, tải lại. |
| Sửa mã nhưng trang không đổi | Chưa lưu, chưa tải lại hoặc đang mở nhầm tệp | Lưu bằng Ctrl+S, kiểm tra đường dẫn trên thanh địa chỉ, tải lại. |
| Tab hiển thị tên khác tiêu đề lớn | Nhầm `<title>` với `<h1>` | Kiểm tra từng phần tử trong `<head>` và `<body>`. |
| Liên kết trong trang không nhảy đúng vị trí | Giá trị sau `#` không khớp `id` hoặc có ID trùng nhau | Đối chiếu `href="#ghi-chu"` với `id="ghi-chu"` trong Elements. |
| Ảnh không hiển thị | Tệp ảnh thiếu, đường dẫn tương đối sai, tên tệp sai | Xem thuộc tính `src` trong Elements, đường dẫn lỗi trong Network/Console và vị trí tệp trên đĩa. |
| Cây DOM khác với mã vừa gõ | HTML bị lồng sai, trình duyệt tự sửa cấu trúc, hoặc có script sửa DOM | So sánh tệp nguồn và Elements; kiểm tra các thẻ mở/đóng và quan hệ lồng nhau. |
| Không thấy mã `200`/`404` trong Network | Trang được mở bằng giao thức `file://` | Dùng máy chủ phát triển cục bộ khi bài thực hành yêu cầu kiểm tra HTTP. |

## 7. Bài tập tự thực hành

Trên chính `index.html` của bài, thực hiện các yêu cầu sau:

1. Thay nội dung `<title>` thành **Trang thực hành của tôi**. Dự đoán vị trí nào trong trình duyệt thay đổi, sau đó lưu và tải lại để kiểm chứng.
2. Thêm một đoạn `<section>` bên trong `<main>`, có `<h2>Điều tôi vừa học</h2>` và một đoạn `<p>` mô tả điều bạn quan sát được. Mở Elements và xác nhận phần tử mới nằm trong `<main>`.
3. Chọn một đoạn văn trong Elements, đổi chữ trực tiếp bằng DevTools, rồi tải lại. Giải thích vì sao nội dung quay về bản đã lưu.
4. Cố ý tham chiếu đến một ảnh chưa tồn tại bằng `<img>` có `alt` phù hợp; tìm dấu hiệu lỗi trong Network/Console, sau đó xóa tham chiếu hoặc bổ sung tệp ảnh thật.
5. Mở Console, dùng `document.title` và `document.querySelector("h2").textContent` để so sánh tiêu đề tab với tiêu đề nội dung.

**Tự đối chiếu:** Bước 1 đổi tên tab, không tự đổi `<h1>`; bước 2 tạo thêm nhánh trong cây DOM; bước 3 chứng minh thay đổi bằng DevTools chỉ tồn tại trong tab đang mở; bước 4 cho thấy thiếu tài nguyên không làm toàn bộ nội dung HTML biến mất; bước 5 đọc giá trị từ DOM hiện tại.

### Tiêu chí hoàn thành

- [ ] Tệp `index.html` có phần mở rộng và mã hóa đúng; trình duyệt mở được.
- [ ] Có `<!DOCTYPE html>`, `lang="vi"`, `<head>` với `<title>` và `<body>` chứa nội dung theo ngữ nghĩa.
- [ ] Có thể giải thích khác biệt giữa **lưu tệp**, **tải lại** và **sửa tạm trong DevTools**.
- [ ] Tìm được một phần tử trong Elements và đọc được ít nhất một thuộc tính hoặc nội dung bằng Console.
- [ ] Biết mở Network để kiểm tra tài nguyên bị lỗi và hiểu giới hạn khi dùng `file://`.

Bạn đã có một tài liệu HTML có thể sử dụng mà không phụ thuộc CSS hay JavaScript. Hãy tiếp tục giữ cấu trúc ngữ nghĩa, siêu dữ liệu phù hợp và thói quen quan sát DevTools khi bổ sung liên kết, biểu mẫu, bảng hoặc nội dung đa phương tiện ở các bài sau.
