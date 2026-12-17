# Liên kết thật, action thật và đường thao tác khi script chưa sẵn sàng

Trong chương **Trang chịu lỗi** của học phần **WEB_HTML**, chúng ta nghiên cứu một yêu cầu thực tế: **người dùng phải có đường để đọc tiếp, điều hướng hoặc gửi dữ liệu ngay cả khi JavaScript chưa tải, đang khởi tạo hay gặp lỗi**. Một phần tử có vẻ giống liên kết hoặc nút chưa chắc thực sự thực hiện được tác vụ. Trang có thể hiển thị hoàn chỉnh nhưng người dùng vẫn mắc kẹt nếu mọi thao tác chỉ dựa vào `onclick`, một router chưa khởi tạo hoặc form không có endpoint.

Ví dụ, một học viên mở trang bài giảng và bấm “Bài tiếp theo” ngay trong lúc file JavaScript còn tải. Nếu đó là `<a href="/bai-hoc/bai-tiep-theo">` và máy chủ phục vụ được URL đích, trình duyệt có thể tự điều hướng. Nếu chỉ có `<div onclick="goNext()">`, thao tác có thể vô hiệu trước khi hàm `goNext()` tồn tại. Với biểu mẫu cũng vậy: một `<form action="/phan-hoi" method="post">` có thể gửi request theo cơ chế HTML, còn nút `type="button"` chỉ gọi `fetch()` trong script thì không có đường gửi nếu script không chạy.

Bài học liên hệ trực tiếp với định hướng **WEB_HTML**: sử dụng HTML đúng ngữ nghĩa và dễ tiếp cận cho cấu trúc trang, siêu dữ liệu, liên kết, biểu mẫu và nội dung đa phương tiện; hiểu cách trình duyệt phân tích HTML thành DOM và tải tài nguyên để phần cốt lõi vẫn dùng được khi mạng chậm hoặc lỗi. **Chịu lỗi không có nghĩa chỉ cần HTML là hoàn thành mọi tác vụ:** liên kết vẫn cần trang đích, biểu mẫu vẫn cần máy chủ xử lý; điều quan trọng là không thêm một phụ thuộc JavaScript không cần thiết vào đường thao tác đó.

Sau bài học, bạn có thể:

- Phân biệt liên kết có **`href` thực** với phần tử chỉ giả làm liên kết bằng click handler.
- Chọn đúng `<a>`, `<button>`, `<form>` và `<details>` tùy mục đích.
- Giải thích chuyện gì xảy ra khi người dùng bấm trước lúc script/hydration sẵn sàng.
- Thiết kế đường điều hướng có thể tải trực tiếp, mở tab mới, quay lại và chia sẻ URL.
- Xây form có **`action`, `method`, `name`, submitter và validation** hoạt động theo cơ chế native.
- Phân biệt form `GET` với `POST`, xử lý lỗi ở server và quy trình **POST/Redirect/GET**.
- Dùng JavaScript để **nâng cấp** nhưng không phá hành vi liên kết/gửi form có sẵn.
- Không dùng `noscript` hoặc một nút giả để che giấu sự thiếu vắng đường dự phòng.
- Kiểm thử thao tác bằng bàn phím, tắt JS, chặn request, mạng chậm, refresh URL đích và phản hồi lỗi server.

## 1. Ba thời điểm khác nhau của cùng một trang

Hãy hình dung một trang có CSS và một module JavaScript:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Bài học HTML</title>
  <script type="module" src="/js/enhance.js"></script>
</head>
<body>
  <main>
    <h1>Bài học HTML</h1>
    <a href="/bai-hoc/tiep-theo">Bài tiếp theo</a>
  </main>
</body>
</html>
```

Có ba giai đoạn người dùng có thể gặp:

1. **HTML đang được nhận và phân tích.** Trình duyệt đã tạo một số phần tử DOM từ markup, còn file module có thể chưa thực thi.
2. **HTML đã dựng xong nhưng JavaScript chưa sẵn sàng.** Link đã có thể hoạt động theo cơ chế mặc định; hành vi nâng cấp chưa được gắn.
3. **JavaScript đã khởi tạo.** Có thể xuất hiện bộ lọc, xem trước, thông báo tức thời hoặc cơ chế điều hướng nâng cao.

```text
Điều hướng
   |
   v
Nhận HTML -> Parser tạo <a href>, <form>, <button>
   |                   |
   |                   +--> Người dùng có thể thao tác native
   |
   +--> Tải CSS / JS / phụ thuộc
                          |
                          +--> JS khởi tạo thành công: nâng cấp
                          |
                          +--> JS lỗi: baseline vẫn có đường đi
```

**Mục tiêu:** đừng tạo “khoảng chết” trong đó giao diện trông sẵn sàng nhưng người dùng không thể điều hướng hoặc gửi dữ liệu vì script chưa gắn sự kiện.

### Phải hiểu giới hạn của thời gian nhận HTML

Một liên kết chỉ hoạt động khi phần tử của nó **đã có trong DOM** và trình duyệt cho phép tương tác. Nếu HTML truyền theo nhiều đợt và markup liên kết chưa được nhận, tất nhiên người dùng chưa thể bấm nó. Nhưng **một khi liên kết native đã được phân tích**, nó không cần đợi module JS để có cơ chế điều hướng.

## 2. Thế nào là một liên kết “thật”?

Đối với điều hướng, mẫu nền tảng là `<a>` có `href` trỏ tới đích có nghĩa:

```html
<a href="/bai-hoc/html-co-ban">Học HTML cơ bản</a>
```

Khi có URL đích thực sự được phục vụ, trình duyệt hỗ trợ:

- Bấm chuột hoặc dùng Enter khi liên kết được focus.
- Mở trong tab mới, sao chép địa chỉ, mở từ lịch sử/dấu trang.
- Nhận biết liên kết trong menu ngữ cảnh và nhiều công nghệ hỗ trợ.
- Điều hướng khi handler JavaScript chưa được tải.
- Lấy trang đích trực tiếp bằng URL, **nếu máy chủ hoặc kiến trúc định tuyến hỗ trợ tải trực tiếp**.

**`href` không chỉ là một chuỗi bất kỳ.** Liên kết `href="/bai-hoc/html-co-ban"` chỉ thật sự giúp người dùng đến nơi khi server đáp ứng được đường dẫn đó. Nếu server trả 404, HTML có link đúng cú pháp nhưng **hành trình chức năng chưa hoàn chỉnh**.

### Phản mẫu: phần tử giả làm liên kết

```html
<!-- Không nên dùng để điều hướng cơ bản -->
<div class="duong-dan"
     onclick="window.app.navigate('/bai-hoc/html-co-ban')">
  Học HTML cơ bản
</div>
```

Vấn đề:

- `div` không tự có ngữ nghĩa liên kết.
- Không tự nhận focus qua Tab như một link thông thường.
- Không tự hoạt động bằng Enter.
- Không có URL để sao chép hoặc mở tab mới theo cách native.
- Khi `window.app` chưa tồn tại hoặc script lỗi, click có thể không làm gì.

**Thay bằng:**

```html
<a class="duong-dan" href="/bai-hoc/html-co-ban">
  Học HTML cơ bản
</a>
```

Bạn có thể dùng CSS tạo hình như một thẻ hoặc một nút lớn, nhưng **vai trò HTML phải phản ánh hành động điều hướng**.

## 3. Những `href` “có vẻ có” nhưng không có đường đi hữu ích

Không phải một thuộc tính `href` bất kỳ đều tạo ra đường thao tác tốt.

### `href="#"`

```html
<!-- Không phải URL của bài học -->
<a href="#" onclick="openLesson()">Mở bài học</a>
```

Nếu script không chạy, bấm liên kết này thường chỉ chuyển tới fragment rỗng/đầu tài liệu theo cơ chế URL, **không mở bài học**. Điều đó có thể khiến người dùng nhầm rằng link “không phản hồi”.

### `href="javascript:..."`

```html
<!-- Không dùng làm baseline điều hướng -->
<a href="javascript:openLesson()">Mở bài học</a>
```

Đây không phải URL tài liệu độc lập; nó phụ thuộc trực tiếp vào JavaScript và có thêm rủi ro bảo mật, chính sách CSP và khả năng truy cập. Không dùng cách này để thay đường dẫn tới tài nguyên thật.

### `<a>` không có `href`

```html
<a class="muc-menu">Danh sách bài học</a>
```

Phần tử này **không có hành vi hyperlink** giống `<a href>`. Đừng tưởng chỉ dùng tag `a` hoặc CSS đổi màu xanh là đủ.

### Đường dẫn giả hoặc route chỉ biết bởi JavaScript

```html
<a href="/app/lesson/101">Mở bài 101</a>
```

Markup có thể hợp lệ, nhưng nếu server không thể trả trang/hệ thống điều hướng phù hợp khi người dùng **refresh trực tiếp** tại `/app/lesson/101`, đường này vẫn kém bền vững.

**Tiêu chí của “liên kết thật”:** có URL phù hợp, tài nguyên đích thực sự được phục vụ trong môi trường sản phẩm, và người dùng có thể tải trực tiếp bằng cơ chế trình duyệt mà không bắt buộc một router đang chạy.

## 4. URL tương đối, URL gốc và liên kết nội trang

Viết `href` đúng còn liên quan cách trình duyệt giải quyết URL.

Giả sử trang hiện tại ở:

```text
https://hoc.example.test/khoa/html/bai-1
```

Các cách viết có nghĩa khác nhau:

| Giá trị `href` | Đích khái quát |
| --- | --- |
| `"/bai-hoc"` | `https://hoc.example.test/bai-hoc`, tính từ gốc origin. |
| `"bai-2"` | Đường tương đối theo URL cơ sở của trang, trong ví dụ thường hướng tới `/khoa/html/bai-2`. |
| `"../css"` | Đi lên một cấp theo quy tắc URL từ đường cơ sở. |
| `"#vi-du"` | Fragment `vi-du` của tài liệu hiện tại theo URL cơ sở. |
| `"https://developer.mozilla.org/"` | URL tuyệt đối tới origin khác. |

**Lưu ý:** đường dẫn tương đối phụ thuộc **document base URL**. Nếu tài liệu có `<base href="...">`, kết quả có thể thay đổi. Với ứng dụng nhiều route, hãy kiểm tra lại các liên kết tương đối khi truy cập trang ở URL sâu.

### Liên kết nội trang là một khả năng chịu lỗi

```html
<nav aria-label="Mục lục bài học">
  <a href="#tong-quan">Tổng quan</a>
  <a href="#vi-du">Ví dụ</a>
  <a href="#bai-tap">Bài tập</a>
</nav>

<main>
  <h1>Học HTML</h1>
  <section id="tong-quan">
    <h2>Tổng quan</h2>
    <p>HTML mô tả cấu trúc và ý nghĩa nội dung.</p>
  </section>
  <section id="vi-du">
    <h2>Ví dụ</h2>
    <p>Liên kết có href thật.</p>
  </section>
  <section id="bai-tap">
    <h2>Bài tập</h2>
    <p>Hãy tạo mục lục cho trang này.</p>
  </section>
</main>
```

Không cần viết hàm `scrollTo()` chỉ để nhảy tới một phần có `id`. Khi script không chạy, fragment link vẫn có cơ chế native. Tên `id` phải tồn tại và duy nhất trong phạm vi tài liệu phù hợp.

### Skip link

```html
<a href="#noi-dung-chinh">Chuyển đến nội dung chính</a>
<nav aria-label="Điều hướng chính">
  <a href="/bai-hoc">Các bài học</a>
</nav>
<main id="noi-dung-chinh">
  <h1>Nội dung bài học</h1>
</main>
```

Đây là một đường truy cập hữu ích cho người dùng bàn phím. Khi CSS/JS lỗi, liên kết này vẫn có giá trị; không nên dùng JavaScript làm điều kiện để xuất hiện `href="#noi-dung-chinh"`.

## 5. Dùng `a` khi điều hướng, dùng `button` khi thực hiện thao tác

Một cách ra quyết định dễ nhớ:

| Người dùng muốn | Phần tử HTML nên chọn | Vì sao? |
| --- | --- | --- |
| Đến bài học khác | `<a href="/bai-hoc/102">` | Hành động chính là điều hướng tới URL. |
| Nhảy tới tiêu đề trong trang | `<a href="#bai-tap">` | Trình duyệt hiểu fragment. |
| Tải một tài liệu | `<a href="/tai-lieu/huong-dan.pdf">` | Tài nguyên có URL có thể truy cập; cách mở/tải tùy browser/headers. |
| Gửi các trường trong form | `<button type="submit">` | Kích hoạt thuật toán gửi form native. |
| Đặt lại giá trị form | `<button type="reset">` | Kích hoạt thuật toán reset native. |
| Bật một widget tương tác JS | `<button type="button">` | Có ngữ nghĩa button, nhưng handler phải sẵn sàng. |
| Mở/đóng giải thích đơn giản | `<details><summary>` | Có hành vi native, không cần JS. |

**Đừng dùng `button onclick="location.href=..."` để thay hyperlink** khi đích là một trang. Một button không cho đầy đủ hành vi mở tab mới, sao chép URL và ngữ nghĩa liên kết.

### Loại button quan trọng

Trong một `form`:

```html
<form action="/phan-hoi" method="post">
  <label for="nhan-xet">Nhận xét</label>
  <textarea id="nhan-xet" name="nhan-xet"></textarea>

  <button type="button" id="xem-truoc">Xem trước bằng JS</button>
  <button type="submit">Gửi phản hồi</button>
  <button type="reset">Khôi phục giá trị ban đầu</button>
</form>
```

- `type="submit"` là nút gửi native.
- `type="button"` không gửi form, phù hợp cho một thao tác riêng.
- `type="reset"` có hành vi đặt lại điều khiển theo cấu hình mặc định, **không nhất thiết xóa trắng**.

Khi `button` nằm trong form, nếu không khai báo `type`, mặc định trong nhiều ngữ cảnh nó là **submit button**. Nên viết loại tường minh để không vô tình gửi form khi chỉ muốn mở xem trước.

## 6. Điều gì thực sự xảy ra trước lúc JavaScript khởi tạo?

Giả sử có:

```html
<a id="bai-tiep" href="/bai-hoc/102">
  Bài tiếp theo
</a>

<script type="module" src="/js/route-enhance.js"></script>
```

Module `route-enhance.js` có thể gắn listener để chuyển trang không tải lại:

```js
const link = document.querySelector("#bai-tiep");

link?.addEventListener("click", (event) => {
  // Đây chỉ là minh họa: chưa phải router hoàn chỉnh.
  console.log("Người dùng chọn liên kết:", event.currentTarget.href);
  // Không preventDefault, nên browser vẫn điều hướng.
});
```

Trước khi script tải xong, `href` vẫn tồn tại. Người dùng có thể bấm link theo cách native. Sau khi script hoạt động, listener này chỉ bổ sung ghi log; nó không cướp đường điều hướng.

**Ngược lại,** nếu dùng một phần tử không có `href` và chỉ chờ listener gọi router, giai đoạn trước khởi tạo sẽ không có đường đi.

### Vì sao không nên gọi `preventDefault()` vô điều kiện?

```js
link.addEventListener("click", (event) => {
  event.preventDefault();
  startClientNavigation(); // Có thể thất bại.
});
```

Ngay khi `preventDefault()` được gọi, **hành vi điều hướng native của click ấy bị hủy**. Nếu `startClientNavigation()` lỗi, người dùng có thể không đi được đâu.

Chỉ can thiệp hành vi mặc định khi bạn đã triển khai và kiểm thử **đường thay thế thật**, bao gồm lỗi, phím bổ trợ, download, liên kết ra ngoài, history, focus, nút Back/Forward và khả năng tải trực tiếp URL. Đối với bài học HTML cơ bản, **không chặn click thường là lựa chọn bền vững nhất**.

## 7. Một route client-side chưa chắc là một URL tải trực tiếp được

Trong ứng dụng SPA, JavaScript có thể điều hướng giữa các route mà không tải lại trang:

```text
/bai-hoc/101 -> /bai-hoc/102
```

Nếu router JS đã chạy, màn hình mới có thể được dựng. Nhưng hãy thử:

1. Sao chép URL `/bai-hoc/102`.
2. Mở tab ẩn danh hoặc tab mới.
3. Dán URL và Enter.
4. Thử với JavaScript tắt.

Các kết quả có thể xảy ra:

- Máy chủ trả **HTML bài 102** hoặc HTML đầy đủ tương ứng → đường đi vững vàng hơn.
- Máy chủ trả **HTML shell rỗng** rồi đợi JS → có route nhưng nội dung chưa sẵn từ HTML.
- Máy chủ trả **404** → route không có đường tải trực tiếp thực tế.

Việc server cấu hình **SPA fallback trả `index.html` cho mọi route** có thể tránh 404 khi JS hoạt động, nhưng **không tự giải quyết yêu cầu đọc nội dung cốt lõi khi JS lỗi**. Muốn có baseline cho nội dung bài học, server/prerender cần cung cấp markup có ích hoặc một đường dự phòng thực sự.

### Lựa chọn kiến trúc

| Kiến trúc | Đường điều hướng khi JS không sẵn sàng |
| --- | --- |
| Nhiều trang HTML do server phục vụ (MPA) | Link dẫn đến URL server có thể trả HTML tương ứng. |
| SSR/prerender theo route | URL có thể trả HTML nội dung đã render; hydration sau đó nâng cấp. |
| CSR chỉ có một shell | Link có thể tải shell nhưng thiếu nội dung nếu JS hỏng. |
| SPA có fallback server nhưng không render nội dung | Tránh 404 chưa chắc tránh màn hình trống. |

Không phải mọi hệ thống đều cần chuyển thành MPA; bài toán cốt lõi là **người dùng có thể nhận nội dung thực qua đường URL khi script chưa sẵn sàng không**.

## 8. `form action` là một URL xử lý, không phải tên hàm JavaScript

Một biểu mẫu gửi phản hồi căn bản:

```html
<form action="/phan-hoi" method="post">
  <label for="ho-ten">Họ tên (bắt buộc)</label>
  <input id="ho-ten"
         name="ho-ten"
         autocomplete="name"
         required>

  <label for="noi-dung">Nội dung phản hồi (bắt buộc)</label>
  <textarea id="noi-dung"
            name="noi-dung"
            rows="5"
            required></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

Ý nghĩa:

- `action="/phan-hoi"` chỉ URL nhận request.
- `method="post"` chọn phương thức gửi HTTP theo quy tắc form.
- `name` đặt tên những mục dữ liệu được đưa vào request theo điều kiện form.
- `label for` và `id` gắn tên điều khiển cho người dùng và công nghệ hỗ trợ.
- `required` yêu cầu giá trị với loại điều khiển áp dụng.
- `type="submit"` cho phép trình duyệt kích hoạt luồng gửi form.

**Điều kiện không thể bỏ qua:** backend phải hỗ trợ `POST /phan-hoi`. Nếu endpoint không tồn tại hoặc lỗi, trình duyệt **có thể gửi request** nhưng **không thể tự hoàn tất nghiệp vụ**. Đó là khác biệt giữa *đường gửi native* và *hệ thống gửi thành công*.

### Action không phải `onclick`

```html
<!-- Có đường action/method native -->
<form action="/phan-hoi" method="post">
  <input name="noi-dung">
  <button type="submit">Gửi</button>
</form>
```

khác với:

```html
<!-- Chỉ thực hiện nếu script khởi tạo thành công -->
<div id="phan-hoi-root"></div>
<button type="button" onclick="sendFeedback()">Gửi</button>
```

Trong ví dụ thứ hai, không có một form native với URL xử lý và dữ liệu có tên. Nếu `sendFeedback()` chưa tồn tại, không có thao tác gửi.

## 9. `GET` và `POST` phải được chọn theo mục đích

### Form GET cho tìm kiếm/điều hướng đến kết quả

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="tu-khoa">Tìm bài học</label>
  <input id="tu-khoa"
         name="q"
         type="search"
         required>
  <button type="submit">Tìm kiếm</button>
</form>
```

Khi nhập `DOM`, trình duyệt có thể tạo URL dạng:

```text
/tim-kiem?q=DOM
```

Với từ khóa có dấu cách hoặc ký tự đặc biệt, trình duyệt mã hóa các giá trị theo cơ chế form. Không cần viết hàm JavaScript tự ghép chuỗi query bằng tay.

Lợi ích của GET cho tìm kiếm:

- Kết quả có thể chia sẻ bằng URL.
- Có thể dùng lịch sử, reload hoặc mở tab mới khi server hỗ trợ.
- Việc truy vấn không nên tạo tác dụng thay đổi trạng thái máy chủ như lưu/chuyển tiền.

**Không gửi dữ liệu nhạy cảm trong query URL** nếu nó không phù hợp chính sách bảo mật, vì URL có thể xuất hiện trong lịch sử, log, referrer và nhiều bề mặt khác.

### Form POST cho thay đổi dữ liệu

```html
<form action="/phan-hoi" method="post">
  <label for="binh-luan">Bình luận</label>
  <textarea id="binh-luan"
            name="binh-luan"
            required></textarea>
  <button type="submit">Gửi bình luận</button>
</form>
```

POST phù hợp với tác vụ tạo/chỉnh sửa dữ liệu theo thiết kế API. Nhưng **POST không tự mã hóa bảo mật hoặc xác thực người dùng**; backend cần HTTPS, xác thực, phân quyền, CSRF protection và kiểm tra dữ liệu theo tình huống.

### Nếu bỏ `action` hoặc `method`?

- Không khai báo `method` thì mặc định của form thông thường là **GET**.
- Không khai báo `action` thì URL gửi theo hành vi mặc định liên quan đến URL tài liệu hiện tại, có thể không đúng endpoint tác giả dự định.

Đối với bài học và hệ thống thực, **khai báo rõ action/method** giúp người đọc mã biết đường gửi và tránh lỡ gửi dữ liệu thay đổi trạng thái bằng GET.

## 10. `name`, `id`, trạng thái điều khiển và dữ liệu thực sự gửi

HTML không tự gửi tất cả những gì nhìn thấy bên trong form. Trình duyệt xây danh sách dữ liệu theo các quy tắc **submittable controls** và trạng thái hiện tại.

Ví dụ:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" type="email" name="email" required>

  <label>
    <input type="checkbox"
           name="nhan-tin"
           value="co">
    Nhận tin học tập
  </label>

  <button type="submit">Đăng ký</button>
</form>
```

| Thành phần | Vai trò |
| --- | --- |
| `id="email"` | Để label `for="email"` trỏ đúng phần tử và script có thể tìm. |
| `name="email"` | Tên trường trong dữ liệu form. |
| `type="email"` | Điều khiển email, hỗ trợ kiểm tra định dạng theo HTML. |
| `required` | Bật ràng buộc bắt buộc phù hợp. |
| Checkbox chưa chọn | Thường **không đóng góp** mục dữ liệu `nhan-tin`. |
| Checkbox đã chọn | Đóng góp `nhan-tin=co` nếu điều khiển đủ điều kiện. |
| Điều khiển `disabled` | Thường bị loại khỏi dữ liệu gửi. |

Một input **chỉ có `id` mà thiếu `name`** có thể hiển thị và nhận nhập liệu, nhưng không đóng góp mục dữ liệu như tác giả mong đợi.

### Kiểm tra bằng `FormData` mà không gửi request

```js
const form = document.querySelector("form");
const data = new FormData(form);

console.log(data.get("email"));
console.log(data.has("nhan-tin"));
```

`new FormData(form)` giúp quan sát dữ liệu form hiện thời, **không tự gửi mạng**. Cần phân biệt dữ liệu đang chuẩn bị gửi với việc máy chủ thực sự nhận và lưu thành công.

### `readonly` và `disabled` không như nhau

Với input văn bản phù hợp, `readonly` thường giữ điều khiển trong dữ liệu gửi và có thể cho focus, còn `disabled` làm nó không tương tác và bị loại khỏi dữ liệu gửi theo quy tắc.

Đặc biệt, các điều khiển nằm trong `fieldset disabled` có thể bị disabled hiệu dụng **ngay cả khi chính chúng không có thuộc tính `disabled`**. Khi debug, hãy xem trạng thái thực và cấu trúc fieldset.

## 11. Enter, Space, submitter và hành vi bàn phím

Sử dụng HTML native không chỉ là việc “không cần JS”. Nó còn cung cấp mô hình bàn phím quen thuộc.

### Với link

```html
<a href="/bai-hoc/102">Bài tiếp theo</a>
```

Người dùng có thể Tab tới link và bấm Enter. Liên kết không yêu cầu tác giả phải viết `keydown` chỉ để chuyển trang.

### Với nút

```html
<button type="button">Mở tiện ích</button>
```

Nút native có cơ chế kích hoạt bằng bàn phím thích hợp, trong đó Enter hoặc Space thường được hỗ trợ theo ngữ cảnh. Tuy nhiên, nếu đây là nút chỉ có JS, **nội dung và hành vi bổ sung phải thật sự được triển khai**; ngữ nghĩa button không tự gọi một tính năng bạn chưa viết.

### Submit bằng Enter

Trong nhiều form thích hợp, Enter trong một trường có thể kích hoạt **implicit submission** theo thuật toán HTML. Vì thế việc chỉ gắn một listener click vào nút Gửi là một cách tổ chức dễ bỏ sót những đường kích hoạt khác.

Khi cần quan sát/hỗ trợ gửi bằng JS, dùng **sự kiện `submit` trên form**, không chỉ xử lý `click` trên button:

```js
const form = document.querySelector("#mau-dang-ky");

form?.addEventListener("submit", (event) => {
  console.log("Form đang được gửi theo cơ chế submit.");
  console.log("Submitter:", event.submitter);
  // Không gọi preventDefault trong ví dụ; browser vẫn gửi native.
});
```

**Sự kiện `submit` không phải là bằng chứng backend đã lưu xong.** Nó xuất hiện trong quy trình gửi trên client, trước kết quả request.

## 12. Nhiều nút submit: đường xử lý nào được chọn?

HTML cho phép một nút submit trong form **ghi đè một số thuộc tính gửi của form** thông qua `formaction`, `formmethod`, `formenctype`, `formtarget` và `formnovalidate` khi áp dụng.

Ví dụ hai mục đích:

```html
<form action="/phan-hoi/gui" method="post">
  <label for="noi-dung">Nội dung</label>
  <textarea id="noi-dung"
            name="noi-dung"
            required></textarea>

  <button type="submit">
    Gửi phản hồi
  </button>

  <button type="submit"
          formaction="/phan-hoi/luu-nhap"
          formnovalidate>
    Lưu nháp
  </button>
</form>
```

Khi người dùng chọn:

- **Gửi phản hồi:** request dùng `POST /phan-hoi/gui` và các ràng buộc validation native áp dụng bình thường.
- **Lưu nháp:** request dùng `POST /phan-hoi/luu-nhap` theo `formaction`; `formnovalidate` cho phép bỏ qua kiểm tra constraint validation native của thao tác này.

**Quan trọng:** cả hai URL phải có backend xử lý. Nếu `/phan-hoi/luu-nhap` không tồn tại, nút Lưu nháp vẫn có action ghi trong HTML nhưng chưa cung cấp tác vụ hoàn chỉnh.

### Phân biệt `formnovalidate` với bỏ kiểm tra ở server

`formnovalidate` chỉ ảnh hưởng **constraint validation của trình duyệt** khi gửi bằng submitter phù hợp. **Không được dùng nó làm lý do bỏ kiểm tra dữ liệu/định dạng/điều kiện an toàn ở backend**.

### Dữ liệu submitter

Nếu một nút submit có `name` và `value`, dữ liệu của nút được dùng để gửi có thể góp phần vào request theo quy tắc. Hai nút có thể chuyển **cùng một action** nhưng báo loại thao tác cho server:

```html
<form action="/phan-hoi" method="post">
  <textarea name="noi-dung"></textarea>
  <button type="submit" name="hanh-dong" value="gui">Gửi</button>
  <button type="submit" name="hanh-dong" value="nhap"
          formnovalidate>Lưu nháp</button>
</form>
```

Ở đây server cần kiểm tra giá trị `hanh-dong` như dữ liệu người dùng, không tin rằng nó chỉ có thể là hai chuỗi xuất hiện trên nút.

## 13. `requestSubmit()` khác `submit()` khi có JavaScript

Khi một script cần kích hoạt luồng gửi form, có hai API dễ nhầm:

```js
const form = document.querySelector("#phan-hoi-form");

// Gần với việc người dùng kích hoạt submitter:
form.requestSubmit();

// Cơ chế submit trực tiếp, bỏ qua nhiều bước tương tác:
// form.submit();
```

**Khác biệt quan trọng:**

- `form.requestSubmit()` yêu cầu gửi theo luồng form với kiểm tra ràng buộc và sự kiện `submit` thích hợp.
- `form.submit()` truyền thống **không kích hoạt sự kiện submit** và **bỏ qua constraint validation tương tác** theo cách của việc kích hoạt nút submit.
- Khi có nhiều nút submit với `formaction` khác nhau, bạn có thể truyền **submitter phù hợp** cho `requestSubmit(submitter)`.

Ví dụ:

```js
const form = document.querySelector("#phan-hoi-form");
const saveButton = document.querySelector("#luu-nhap");

if (form && saveButton) {
  form.requestSubmit(saveButton);
}
```

Đoạn mã trên giả định `saveButton` thực sự là submit button thuộc form tương ứng. Nếu không hợp lệ, API có thể báo lỗi.

### Cạm bẫy khi đặt tên `submit`

Một điều khiển form có `name="submit"` hoặc `id="submit"` có thể che khuất phương thức `form.submit` khi truy cập theo tên/property ở một số tình huống:

```html
<!-- Tránh đặt tên dễ che khuất method của form -->
<form>
  <input name="submit">
</form>
```

Hãy dùng tên trường mang nghĩa nghiệp vụ, như `noi-dung` hoặc `email`.

**Trong bài học về khả năng chịu lỗi, nút submit HTML trực tiếp vẫn là giải pháp dễ kiểm chứng nhất**. Các API trên chỉ nên dùng khi cần hành vi được thiết kế rõ và đã xử lý trường hợp JS không chạy.

## 14. Phản hồi của server mới hoàn tất con đường thao tác

Một form có `action` đúng chưa đủ nếu backend trả trang trắng, báo lỗi khó hiểu hoặc không giữ dữ liệu khi validation thất bại.

Luồng điển hình:

```text
GET /phan-hoi
    |
    v
HTML có form và hướng dẫn
    |
    v
Người dùng nhập + submit
    |
    v
POST /phan-hoi
    |
    +-- Không hợp lệ -> HTML mô tả lỗi và cho sửa
    |
    +-- Hợp lệ -> Server thực hiện nghiệp vụ
                       |
                       +-- Redirect 303 tới trang xác nhận
                                |
                                v
                         GET /phan-hoi/da-gui
```

### Khi form hợp lệ

Sau khi xử lý POST thành công, máy chủ có thể trả:

```http
HTTP/1.1 303 See Other
Location: /phan-hoi/da-gui
```

Trình duyệt sau đó tải URL xác nhận bằng GET theo cơ chế chuyển hướng phù hợp. Đây là một cách áp dụng **POST/Redirect/GET (PRG)**: người dùng có trang xác nhận riêng, thao tác Reload không đơn giản là gửi lại POST trước đó.

**Giới hạn:** PRG không thay thế kiểm soát gửi trùng, idempotency ở backend hoặc xác minh dữ liệu. Nếu request bị gửi nhiều lần trước khi redirect hoàn tất, server vẫn cần biện pháp phù hợp để tránh tạo kết quả trùng không mong muốn.

### Khi dữ liệu không hợp lệ

Máy chủ có thể trả HTML với:

- Tổng hợp các lỗi bằng chữ.
- Liên kết tới trường lỗi.
- Giá trị không nhạy cảm đã nhập để người dùng không phải nhập lại.
- Nhãn và hướng dẫn rõ ràng.
- `aria-invalid` / `aria-describedby` theo tình huống thực.
- Một nút submit native để gửi lại.

**Đừng tuyên bố “Đã lưu” chỉ vì client kích hoạt submit.** Cần dựa vào phản hồi server đủ tin cậy.

## 15. Ví dụ HTML cho trang lỗi do server trả

Giả sử server nhận một form nhưng không chấp nhận địa chỉ email. Nó có thể trả về một trang tương tự:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Kiểm tra lại phản hồi</title>
</head>
<body>
  <main>
    <h1>Kiểm tra lại thông tin</h1>

    <section aria-labelledby="loi-title">
      <h2 id="loi-title">Chưa gửi được phản hồi</h2>
      <p>Vui lòng sửa lỗi sau:</p>
      <ul>
        <li>
          <a href="#email">
            Email không được hệ thống chấp nhận.
          </a>
        </li>
      </ul>
    </section>

    <form action="/phan-hoi" method="post">
      <label for="email">Email liên hệ (bắt buộc)</label>
      <p id="email-error">
        Lỗi: Hãy nhập địa chỉ email khác.
      </p>
      <input id="email"
             type="email"
             name="email"
             value="lan@example.test"
             autocomplete="email"
             aria-invalid="true"
             aria-describedby="email-error"
             required>

      <label for="noi-dung">Nội dung phản hồi</label>
      <textarea id="noi-dung"
                name="noi-dung"
                rows="5">Tôi muốn học thêm về biểu mẫu HTML.</textarea>

      <button type="submit">Gửi lại phản hồi</button>
    </form>
  </main>
</body>
</html>
```

Đây là **mẫu HTML giả định do server tạo sau một lần gửi không thành công**; địa chỉ ví dụ không chứa dữ liệu cá nhân thật. Một hệ thống cần escape giá trị được người dùng nhập đúng ngữ cảnh HTML để tránh lỗi markup và XSS.

Nếu trường thực sự sai:

- Dùng văn bản lỗi cụ thể, không chỉ viền đỏ.
- Chỉ đặt `aria-invalid="true"` vào trường được xác định không hợp lệ.
- Dùng `aria-describedby` nối lỗi và hướng dẫn phù hợp.
- Không khôi phục mật khẩu hoặc file input nhạy cảm bằng cách điền lại từ server.

**Cần hiểu:** constraint validation native như `required` và `type="email"` có thể chặn nhiều giá trị sai **trước khi gửi**. Trang lỗi phía server vẫn cần cho những điều kiện nghiệp vụ không được hoặc không thể kiểm tra đầy đủ ở client.

## 16. Đừng nhầm “form có action” với “form gửi an toàn”

Một form native không phải lá chắn bảo mật. Máy chủ phải tự kiểm tra mọi input và ngữ cảnh.

| Vấn đề | Tại sao HTML không tự giải quyết? | Vai trò backend |
| --- | --- | --- |
| Dữ liệu sai/giả | Người dùng có thể sửa HTML/request thủ công. | Kiểm tra loại, độ dài, định dạng, quyền và điều kiện nghiệp vụ. |
| CSRF | Một request đổi trạng thái có thể bị kích hoạt từ ngữ cảnh không mong muốn. | Dùng cơ chế bảo vệ phù hợp: token, SameSite, xác minh origin theo mô hình hệ thống. |
| XSS | Dữ liệu nhập có thể chứa chuỗi được diễn giải thành markup nếu render không an toàn. | Escape/encode hoặc xử lý an toàn theo ngữ cảnh khi xuất. |
| Gửi trùng | Người dùng có thể bấm nhiều lần hoặc retry. | Kiểm soát idempotency/deduplication tùy nghiệp vụ. |
| Quyền truy cập | Ẩn hoặc disabled điều khiển không ngăn request thủ công. | Xác thực và phân quyền trên mỗi thao tác. |
| Tiết lộ dữ liệu | Query URL và phản hồi có thể bị log/lưu lịch sử. | Chọn phương thức, chính sách lưu, xác thực và bảo vệ dữ liệu đúng mục đích. |

**Không đặt token bảo mật giả và khẳng định form đã an toàn.** Khi viết ứng dụng thật, cơ chế token/cookie/session phải được triển khai đầy đủ ở server và trình duyệt theo kiến trúc được chọn.

## 17. Tải chậm và hydration: người dùng có thể bấm trước khi JS sẵn sàng

Khi một trang được server render rồi client **hydrate**, trình duyệt có thể hiển thị HTML trước khi các module JavaScript tải xong. Trong giai đoạn này:

- Link `<a href>` có thể điều hướng native.
- Form có action và submitter có thể gửi native.
- `<details><summary>` có thể mở/đóng theo cơ chế HTML.
- Các control native như checkbox, radio, select có thể tương tác.
- Tính năng do JS thuần quản lý có thể **chưa có handler**, trừ khi hệ thống áp dụng một cơ chế xử lý sự kiện đặc biệt đã được triển khai.

Không nên giả định framework nào cũng replay những sự kiện xảy ra trước hydration. Việc tạm giữ, bỏ qua hoặc xử lý lại sự kiện phụ thuộc thư viện/cấu hình và cần được kiểm thử thực tế.

### Tác động của việc “hydrate rồi thay cả cây DOM”

Nếu client xoá và tạo lại tất cả các input sau khi script khởi tạo, người dùng có thể **mất dữ liệu đã gõ trước đó**.

Hãy hạn chế thay toàn bộ cây nếu không cần. Khi framework hydration yêu cầu khớp markup client/server, cố giữ cấu trúc và giá trị nhất quán; điều này có thể đòi công việc thiết kế cụ thể của framework.

### Điều hướng trước hydration

Nếu router chỉ gắn handler sau hydration nhưng link vốn có `href`, người dùng vẫn có đường native. Nếu router dựa vào `onClick` của một `div` không có URL, không có khả năng tương ứng.

**Đây là một lợi thế lớn của markup native:** nó thu hẹp khoảng trống giữa “trang đã xuất hiện” và “ứng dụng đã tương tác được”.

## 18. Progressive enhancement: gắn tiện ích mà không cướp tác vụ chính

Một kiểu nâng cấp an toàn cho người mới học là:

1. Giữ link điều hướng thật và form submit native.
2. Đưa tiêu đề/hướng dẫn/nội dung vào HTML trước.
3. Thêm script để hiển thị thông tin hỗ trợ, đếm ký tự, gợi ý hay sao chép địa chỉ.
4. Không gọi `preventDefault()` trên link hoặc form trừ khi có một luồng thay thế hoàn chỉnh.
5. Không xoá giá trị người dùng nhập khi script đến muộn.

Ví dụ script chỉ đếm ký tự:

```html
<form action="/phan-hoi" method="post">
  <label for="phan-hoi">Phản hồi</label>
  <textarea id="phan-hoi"
            name="phan-hoi"
            maxlength="200"
            required></textarea>
  <p id="so-ky-tu" hidden></p>
  <button type="submit">Gửi phản hồi</button>
</form>
```

```js
const textarea = document.querySelector("#phan-hoi");
const counter = document.querySelector("#so-ky-tu");

if (textarea && counter) {
  function renderCounter() {
    counter.textContent =
      "Độ dài hiện tại: " + textarea.value.length + " / 200.";
  }

  textarea.addEventListener("input", renderCounter);
  renderCounter();
  counter.hidden = false;
}
```

Nếu script thất bại:

- `textarea` vẫn có nhãn và nhận văn bản.
- `maxlength` / `required` vẫn áp dụng ở điều khiển hỗ trợ.
- `button type="submit"` vẫn gửi theo action.
- Bộ đếm không có, nhưng **nó chỉ là tiện ích**, không phải tác vụ chính.

**Về cách đếm:** `value.length` của JavaScript đếm UTF-16 code units, không luôn bằng số ký tự trực quan. Vì vậy ví dụ dùng “độ dài” chứ không coi đó là bộ đếm grapheme chính xác.

## 19. Nếu thực sự muốn gửi bằng `fetch()`, phải xử lý đường dự phòng

Một tính năng gửi không tải lại trang có thể đem lại trải nghiệm tốt, nhưng code AJAX không nên cướp hành vi native rồi thất bại im lặng.

Phản mẫu:

```js
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  await fetch("/api/phan-hoi", {
    method: "POST",
    body: new FormData(form)
  });
  alert("Đã gửi thành công!");
});
```

Các vấn đề:

- `preventDefault()` đã chặn native submit.
- `fetch()` có thể reject do mạng.
- `fetch()` vẫn có thể resolve với status HTTP lỗi (ví dụ 400/500); phải kiểm tra `response.ok` hoặc status theo hợp đồng API.
- Thông báo “thành công” có thể xuất hiện dù server chưa lưu.
- Nếu nút có `formaction`, `formmethod` hoặc có nhiều submitter, đoạn mã có thể **gửi sai đích**.
- Nếu thử gửi lại bằng native sau khi request thất bại, server có thể đã xử lý request đầu nhưng response bị mất; cần kiểm soát nguy cơ gửi trùng.

### Cách chọn phạm vi nâng cấp dễ tin cậy hơn

Đối với các form cốt lõi, trước tiên hãy triển khai **gửi native và phản hồi HTML từ backend**. Chỉ thêm AJAX khi:

- Đã có một luồng thông báo lỗi/thành công rõ ràng.
- Backend trả response có hợp đồng phù hợp, có biện pháp chống gửi trùng khi cần.
- Có xử lý mất mạng, timeout/abort, trạng thái submit và thử lại.
- Không phá định dạng dữ liệu, submitter và constraint validation.
- Có đường truy cập khi JavaScript không tải.

Nếu cần form AJAX nhưng chưa có đủ điều kiện trên, lựa chọn **không intercept submit** là một thiết kế hợp lý, không phải sự lạc hậu.

### Không thể bảo đảm “fallback native” chỉ bằng một câu lệnh

Một số đoạn code dùng `catch(() => form.submit())` để thử lại. Điều này **không chắc an toàn** vì `form.submit()` bỏ qua những phần của luồng submit native; đồng thời request AJAX trước có thể đã được server xử lý. Cần thiết kế retry, idempotency, phương thức gửi và xác nhận riêng thay vì tự phát gửi hai request.

## 20. Tính năng chỉ có JS nên được đánh dấu chưa sẵn sàng

Một số tác vụ như sao chép vào clipboard, biên tập tương tác hoặc chạy ví dụ trong sandbox có thể không thực hiện được bằng HTML thuần trong mọi ngữ cảnh. Nếu vậy, **đừng cho nút trông như bấm được trước khi handler sẵn sàng**.

```html
<p>
  <a href="/bai-hoc/102">Bài tiếp theo</a>
</p>

<button type="button"
        id="sao-chep-link"
        disabled>
  Sao chép URL bài này
</button>
<p id="trang-thai-sao-chep">
  Tính năng sao chép cần JavaScript và quyền clipboard.
</p>
```

Script có thể bật nút **sau khi xác định API được hỗ trợ và listener đã gắn**:

```js
const button = document.querySelector("#sao-chep-link");
const status = document.querySelector("#trang-thai-sao-chep");

if (button && status && navigator.clipboard?.writeText) {
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      status.textContent = "Đã sao chép địa chỉ bài học.";
    } catch {
      status.textContent =
        "Không thể sao chép tự động. Hãy dùng thanh địa chỉ.";
    }
  });

  button.disabled = false;
}
```

Đây là **tiện ích phụ**, không thay `<a href>` để đi tới bài tiếp theo. Clipboard API có thể bị từ chối do quyền, secure context hoặc chính sách trình duyệt. Có handler không bảo đảm thao tác sẽ thành công; vì vậy vẫn cần bắt lỗi.

**Ngoại lệ cần cân nhắc:** nếu nút là thao tác quan trọng mà không có một hành vi HTML tương đương, hãy cung cấp đường thay thế bằng URL, hướng dẫn hoặc chức năng server khi khả thi; đừng chỉ để người dùng mắc kẹt với nút disabled.

## 21. `details/summary` cho tương tác đơn giản không cần script

Một trang hỏi đáp có thể sử dụng:

```html
<section aria-labelledby="faq-title">
  <h2 id="faq-title">Câu hỏi thường gặp</h2>

  <details>
    <summary>Nếu JavaScript không tải thì sao?</summary>
    <p>
      Bạn vẫn có thể đọc bài học và dùng liên kết,
      biểu mẫu có action được máy chủ hỗ trợ.
    </p>
  </details>

  <details>
    <summary>Tôi có thể mở bài học khác không?</summary>
    <p>
      Có. <a href="/bai-hoc">Đến danh sách bài học</a>.
    </p>
  </details>
</section>
```

Ưu điểm:

- `summary` là điều khiển mở/đóng native cho `details`.
- Các nội dung `p` và link có sẵn trong HTML.
- Người dùng không phải chờ một module tạo accordion.
- Có hành vi bàn phím và trạng thái mở/đóng do browser quản lý.

Không biến `<div onclick="toggle()">` thành một bản sao kém tin cậy của một thành phần HTML đã có.

## 22. `noscript` không bảo vệ khỏi mọi lỗi tải module

Ví dụ:

```html
<noscript>
  <p>
    JavaScript đang bị tắt. Các liên kết và form gốc
    của trang vẫn có thể dùng.
  </p>
</noscript>
```

Đây là thông báo hữu ích cho trường hợp scripting không hoạt động. Nhưng xét ba tình huống:

| Tình huống | `noscript` có tự xuất hiện? | Baseline nên làm gì? |
| --- | --- | --- |
| Người dùng tắt JavaScript rồi tải trang | Có thể hiện theo cơ chế `noscript`. | Link `href` và form `action` vẫn có sẵn. |
| JavaScript bật nhưng tệp module 404 | Không tự hiện chỉ vì file 404. | Link/form vẫn hoạt động mà không cần module. |
| Script chạy được nhưng throw lỗi trước khi gắn listener | Không tự hiện. | Không được để mọi tác vụ chính phụ thuộc listener. |

Tương tự, `nomodule` dùng cho môi trường không hỗ trợ modules theo điều kiện, **không phải fallback tự động khi module gặp lỗi mạng**.

**Đừng dùng `noscript` để thay thế nội dung cốt lõi** của trang. Nó chỉ là một lớp bổ sung.

## 23. Giao diện điều hướng nâng cấp: không được phá cách mở tab mới

Nếu ứng dụng thêm router client-side, cần bảo toàn những hành vi có kỳ vọng:

- Bấm **Ctrl/Cmd + click** để mở tab mới.
- Bấm chuột giữa hoặc dùng menu ngữ cảnh.
- Liên kết có `target` hoặc `download` đặc biệt.
- Liên kết tới origin khác.
- Liên kết tới fragment trong cùng trang.
- Nút Back/Forward, refresh và URL trực tiếp.
- Trạng thái focus và tiêu đề khi điều hướng client-side.

Ví dụ minh họa **chỉ nhận diện click trái bình thường** trước khi xem xét intercept:

```js
function isPlainLeftClick(event) {
  return (
    event.button === 0 &&
    !event.ctrlKey &&
    !event.metaKey &&
    !event.shiftKey &&
    !event.altKey
  );
}
```

Đây **chưa phải** một router an toàn và đầy đủ. Còn phải xét URL, `target`, `download`, các event bị xử lý từ nơi khác, trạng thái app, lịch sử và lỗi mạng. Người học không nên chép hàm này rồi gắn `preventDefault()` lên toàn bộ link.

**Điểm chính:** dù có nâng cấp bằng router, markup `<a href>` và URL được server phục vụ vẫn là nền tảng đáng tin.

## 24. Khi backend trả lỗi hoặc mạng mất, trang cần phản hồi trung thực

“Action thật” không có nghĩa một lần submit sẽ luôn thành công. Có những trạng thái khác nhau:

| Tình huống | Trình duyệt có thể làm gì? | Người dùng cần biết gì? |
| --- | --- | --- |
| Server xử lý thành công và trả xác nhận | Điều hướng tới trang thành công hoặc trang theo redirect. | Tác vụ đã hoàn tất theo xác nhận thực. |
| Server kiểm tra và từ chối dữ liệu | Nhận trang lỗi/biểu mẫu có thể sửa. | Trường nào sai, sửa thế nào. |
| Server trả 500 | Nhận trang lỗi HTTP hoặc một giao diện lỗi được server cung cấp. | Chưa có xác nhận thành công; có thể thử lại theo hướng dẫn. |
| Mạng mất trước khi gửi | Browser có thể hiển thị lỗi kết nối. | Không thể xác định đã gửi tới server hay chưa. |
| Request gửi đi nhưng response mất | Browser có thể báo lỗi sau khi server đã xử lý. | Không tự kết luận thất bại hoàn toàn; thận trọng với retry/gửi trùng. |
| Route đích trả 404 | Điều hướng vẫn xảy ra nhưng tài nguyên không có. | Link hoặc định tuyến server phải sửa. |

### Trang lỗi cũng cần HTML có ích

Ví dụ một trang lỗi server:

```html
<main>
  <h1>Chưa thể hoàn tất yêu cầu</h1>
  <p>
    Hiện chưa xác nhận được phản hồi đã được lưu.
    Bạn có thể kiểm tra trạng thái hoặc liên hệ hỗ trợ.
  </p>
  <a href="/phan-hoi">Quay lại trang phản hồi</a>
  <a href="/tro-giup">Xem hướng dẫn hỗ trợ</a>
</main>
```

Các đường liên kết này phải dẫn tới tài nguyên **thực tế tồn tại**, không phải route giả. Với thao tác có thể tạo giao dịch trùng, server nên cung cấp cơ chế kiểm tra trạng thái hoặc mã tham chiếu phù hợp thay vì chỉ yêu cầu “cứ bấm Gửi lại”.

## 25. Ví dụ HTML hoàn chỉnh: link, tìm kiếm và form đều có đường native

Trang mẫu dưới đây minh họa một website học HTML:

- **Liên kết thật:** điều hướng đến bài học, trợ giúp và fragment mục lục.
- **Form GET:** tìm bài học bằng URL truy vấn có thể chia sẻ.
- **Form POST:** gửi phản hồi bằng HTML native tới backend.
- **Details:** mở hướng dẫn không cần script.
- **Tính năng JS phụ:** đếm độ dài phản hồi và sao chép URL, chỉ bật nút sao chép sau khi mã sẵn sàng.
- **Tài nguyên lỗi:** nội dung bài học, các link và form vẫn có mặt dù module không chạy.

**Quan trọng:** các endpoint `/bai-hoc`, `/tim-kiem`, `/phan-hoi` và `/tro-giup` là **hợp đồng URL minh họa**. Để dùng thật, server phải triển khai các route tương ứng và xử lý GET/POST. Bài học này chỉ cung cấp mã HTML/JS, không tạo backend.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Học liên kết và biểu mẫu HTML có đường hoạt động độc lập với JavaScript.">
  <title>Đường thao tác chịu lỗi — Học HTML</title>

  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 60rem;
      margin: 0 auto;
      padding: 1rem;
      color: #222;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    nav ul {
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      padding-left: 1.2rem;
    }

    fieldset {
      border: 1px solid #777;
      margin-block: 1rem;
    }

    label {
      display: block;
      margin-top: 0.6rem;
    }

    input[type="search"],
    input[type="email"],
    textarea {
      display: block;
      width: 100%;
      max-width: 100%;
      padding: 0.45rem;
      font: inherit;
    }

    textarea { min-height: 7rem; }

    button {
      margin-block: 0.5rem;
      padding: 0.6rem 1rem;
      font: inherit;
    }

    pre {
      overflow-x: auto;
      padding: 0.8rem;
      background: #f2f2f2;
    }

    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a href="#noi-dung-chinh">Chuyển đến nội dung chính</a>

  <header>
    <p>Học HTML</p>
    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/bai-hoc">Các bài học</a></li>
        <li><a href="#huong-dan">Hướng dẫn</a></li>
        <li><a href="#phan-hoi">Phản hồi</a></li>
        <li><a href="/tro-giup">Trợ giúp</a></li>
      </ul>
    </nav>

    <form action="/tim-kiem" method="get" role="search">
      <label for="tim-kiem">Tìm bài học</label>
      <input id="tim-kiem"
             name="q"
             type="search"
             required>
      <button type="submit">Tìm kiếm</button>
    </form>
  </header>

  <main id="noi-dung-chinh">
    <article>
      <h1>Liên kết thật và action thật</h1>
      <p>
        Một liên kết có href và máy chủ phục vụ URL đích
        có thể hoạt động ngay cả khi JavaScript chưa tải.
        Biểu mẫu có action, method và submitter cũng có
        đường gửi bằng trình duyệt.
      </p>

      <section id="huong-dan" aria-labelledby="huong-dan-title">
        <h2 id="huong-dan-title">Hướng dẫn</h2>
        <p>
          Hãy dùng liên kết thật để đi tới bài tiếp theo,
          và dùng form bên dưới để thực hành gửi dữ liệu.
        </p>
        <details>
          <summary>Nếu JavaScript bị lỗi thì sao?</summary>
          <p>
            Liên kết, ô tìm kiếm và form phản hồi vẫn có
            markup và hành vi trình duyệt. Máy chủ cần có
            endpoint để xử lý các yêu cầu tương ứng.
          </p>
        </details>
      </section>

      <section aria-labelledby="vi-du-title">
        <h2 id="vi-du-title">Mẫu mã HTML cơ bản</h2>
        <pre><code>&lt;a href="/bai-hoc/102"&gt;Bài tiếp theo&lt;/a&gt;
&lt;form action="/phan-hoi" method="post"&gt;
  &lt;textarea name="noi-dung" required&gt;&lt;/textarea&gt;
  &lt;button type="submit"&gt;Gửi&lt;/button&gt;
&lt;/form&gt;</code></pre>

        <p>
          <a href="/bai-hoc/102">
            Đi đến bài tiếp theo
          </a>
        </p>
      </section>
    </article>

    <section id="phan-hoi" aria-labelledby="phan-hoi-title">
      <h2 id="phan-hoi-title">Gửi phản hồi</h2>
      <p>
        Phản hồi được gửi bằng POST tới máy chủ.
        Bộ đếm độ dài chỉ là tiện ích phụ.
      </p>

      <form id="form-phan-hoi"
            action="/phan-hoi"
            method="post">
        <label for="email">Email liên hệ (bắt buộc)</label>
        <input id="email"
               name="email"
               type="email"
               autocomplete="email"
               required>

        <label for="noi-dung">Nội dung phản hồi (bắt buộc)</label>
        <p id="mo-ta-noi-dung">
          Tối đa 200 đơn vị độ dài. Không nhập mật khẩu.
        </p>
        <textarea id="noi-dung"
                  name="noi-dung"
                  rows="5"
                  maxlength="200"
                  required
                  aria-describedby="mo-ta-noi-dung"></textarea>

        <p id="bo-dem" hidden></p>

        <button type="submit">Gửi phản hồi</button>
      </form>
    </section>

    <section aria-labelledby="cong-cu-title">
      <h2 id="cong-cu-title">Công cụ bổ sung</h2>
      <p>
        Bạn vẫn có thể sao chép URL từ thanh địa chỉ
        khi tính năng JavaScript không sẵn sàng.
      </p>
      <button type="button"
              id="sao-chep-url"
              disabled>
        Sao chép URL trang
      </button>
      <p id="thong-bao-sao-chep" aria-live="polite">
        Chức năng sao chép tự động chưa sẵn sàng.
      </p>
    </section>
  </main>

  <footer>
    <p>
      Link và form native không cần đợi module JavaScript.
    </p>
  </footer>

  <script type="module">
    const textarea = document.querySelector("#noi-dung");
    const counter = document.querySelector("#bo-dem");

    if (textarea && counter) {
      function updateCounter() {
        counter.textContent =
          "Độ dài đang nhập: " + textarea.value.length + " / 200.";
      }

      textarea.addEventListener("input", updateCounter);
      updateCounter();
      counter.hidden = false;
    }

    const copyButton = document.querySelector("#sao-chep-url");
    const copyStatus = document.querySelector("#thong-bao-sao-chep");

    if (
      copyButton &&
      copyStatus &&
      navigator.clipboard?.writeText
    ) {
      copyButton.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(location.href);
          copyStatus.textContent = "Đã sao chép URL trang.";
        } catch {
          copyStatus.textContent =
            "Không sao chép được tự động. Hãy dùng thanh địa chỉ.";
        }
      });
      copyButton.disabled = false;
      copyStatus.textContent = "Có thể sao chép URL.";
    }
  </script>
</body>
</html>
```

### Chuyện gì xảy ra nếu JavaScript không hoạt động?

- Tiêu đề `h1`, các đoạn `p` và ví dụ `pre/code` vẫn đọc được.
- Skip link, mục lục fragment, “Các bài học”, “Trợ giúp”, “Bài tiếp theo” vẫn có URL và hành vi native (nếu server phục vụ đường đích).
- Form GET dùng `/tim-kiem` và form POST dùng `/phan-hoi` vẫn có đường tạo yêu cầu theo HTML.
- `details/summary` vẫn mở/đóng giải thích bằng cách native.
- Bộ đếm không xuất hiện, nhưng `maxlength` và `required` vẫn hoạt động khi áp dụng.
- Nút sao chép URL vẫn `disabled`; chức năng sao chép tự động không giả vờ sẵn sàng.

### Chuyện gì xảy ra nếu CSS không tải?

Tiêu đề, link, form, nhãn và trường nhập vẫn có cấu trúc HTML và thứ tự đọc. Người dùng không cần style tùy chỉnh để biết link nằm ở đâu hoặc để submit native. Browser vẫn có style mặc định cho các phần tử.

### Chuyện gì xảy ra nếu endpoint không tồn tại?

Người dùng có thể kích hoạt link hoặc submit, nhưng request sẽ dẫn tới lỗi HTTP hay trạng thái máy chủ tương ứng. **Mẫu HTML này không thể chứng minh backend đã hoàn thành tác vụ.** Hãy triển khai route, validation và trang phản hồi thật trước khi coi trang đã sẵn sàng đưa vào sử dụng.

### Vì sao script không bắt sự kiện `submit`?

Nâng cấp trong ví dụ chỉ là **đếm độ dài và sao chép URL**. Hai chức năng này không yêu cầu chặn việc gửi form. Tránh `preventDefault()` giúp giữ nguyên đường POST native khi module không chạy hoặc khi tiện ích gặp lỗi.

## 26. Trang kết quả tìm kiếm cũng cần liên kết thật

Form GET chỉ hữu ích nếu trang kết quả có nội dung và đường đi rõ ràng. Giả sử người dùng tìm “DOM”, server có thể trả:

```html
<main>
  <h1>Kết quả tìm kiếm cho “DOM”</h1>
  <p>Tìm thấy 2 bài học.</p>
  <ol>
    <li>
      <a href="/bai-hoc/201">DOM là gì?</a>
      <p>Giới thiệu cây tài liệu trong trình duyệt.</p>
    </li>
    <li>
      <a href="/bai-hoc/202">Phân tích HTML</a>
      <p>Tokenizer và tree construction.</p>
    </li>
  </ol>
  <a href="/bai-hoc">Xem tất cả bài học</a>
</main>
```

Trong ví dụ này, “2 bài học” là **dữ liệu giả định cho tình huống học tập**. Trang thực phải hiển thị số lượng và các liên kết đúng với kết quả truy vấn. Server cũng phải escape chuỗi tìm kiếm do người dùng cung cấp khi đưa vào HTML.

**Không cần JavaScript để biến mỗi kết quả thành một link.** Nếu ứng dụng thêm gợi ý tìm kiếm tức thời, những link kết quả gốc vẫn là baseline đáng tin khi JS hoặc API gợi ý lỗi.

## 27. Nút reset, nút lưu nháp và trạng thái dữ liệu người dùng

Hai nhầm lẫn thường dẫn đến trải nghiệm xấu:

### Reset không đồng nghĩa xóa trắng

```html
<form action="/phan-hoi" method="post">
  <label for="ten">Tên</label>
  <input id="ten" name="ten" value="Lan">

  <button type="reset">Khôi phục giá trị ban đầu</button>
  <button type="submit">Gửi</button>
</form>
```

Nếu người dùng sửa “Lan” thành “Mai”, reset đưa về mặc định “Lan”, không nhất thiết thành chuỗi rỗng. Đừng đặt nhãn “Xóa tất cả” nếu hành vi thực là khôi phục mặc định.

### Lưu nháp cần backend hoặc lưu trữ thật

Một nút `type="button"` ghi “Lưu nháp” mà chỉ đổi chữ “Đã lưu!” trong giao diện **không đồng nghĩa dữ liệu đã lưu**. Nếu lưu nháp cần tồn tại sau refresh, phải thiết kế nơi lưu đáng tin và cơ chế xác nhận, ví dụ endpoint server phù hợp hoặc chiến lược lưu cục bộ được giải thích đúng giới hạn.

Nếu có đường server:

```html
<form action="/phan-hoi/gui" method="post">
  <textarea name="noi-dung" required></textarea>

  <button type="submit">Gửi</button>
  <button type="submit"
          formaction="/phan-hoi/nhap"
          formnovalidate>
    Lưu nháp
  </button>
</form>
```

Hai thao tác có thể được thực hiện **không cần JavaScript** nếu cả hai endpoint được xây dựng. Server phải phân biệt điều kiện chấp nhận nháp và điều kiện gửi chính thức.

## 28. Kiểm thử thực tế: trước script, sau script và lúc script lỗi

Để đánh giá đúng đường thao tác chịu lỗi, cần kiểm thử **cùng một chức năng dưới nhiều điều kiện**.

### A. Kiểm tra HTML phản hồi

1. Mở **View Page Source** hoặc Network → request Document → Response.
2. Tìm `<a href>` của điều hướng chính, không chỉ tìm onclick.
3. Tìm `<form action="..." method="...">`, các input có `name`, label và submit button.
4. Xác nhận nội dung và đường đi tồn tại trong HTML nhận từ server, không chỉ được script thêm sau.

### B. Kiểm tra khi JavaScript tắt

1. Tắt JavaScript trong môi trường kiểm thử.
2. **Reload** trang từ đầu; không chỉ tắt JS sau khi app đã dựng xong.
3. Bấm liên kết tới bài học khác.
4. Dán URL đích vào tab mới và refresh để xác minh server route.
5. Dùng Tab/Enter để đi theo link.
6. Mở `details/summary` bằng bàn phím.
7. Nhập dữ liệu form và thử validation native.
8. Gửi form rồi kiểm tra phản hồi server hoặc trang lỗi.

### C. Kiểm tra script bật nhưng module lỗi

1. Bật JavaScript.
2. Dùng Network request blocking chặn module chính hoặc một dependency.
3. Reload trang.
4. Xác nhận link và form vẫn hoạt động, không phải chỉ có thông báo `noscript`.
5. Kiểm tra nút chỉ có JS vẫn được đánh dấu chưa sẵn sàng nếu cần.
6. Kiểm tra người dùng không bị ép chờ một overlay/loading không kết thúc.

### D. Kiểm tra tải chậm/hydration

1. Giảm tốc độ mạng hoặc CPU trong DevTools ở điều kiện kiểm soát.
2. Khi HTML và link đã xuất hiện nhưng module chưa sẵn sàng, thử điều hướng.
3. Gõ vào input trước lúc hydration hoàn tất; xem dữ liệu có bị ghi đè không.
4. Nếu router intercept link, thử click bổ trợ, tab mới, back/forward và refresh.
5. Xác minh trang vẫn có đường đi ngay cả khi một phần script bị lỗi sau khi tải.

### E. Kiểm tra backend

1. Đảm bảo GET/POST đúng endpoint và phương thức.
2. Với tìm kiếm GET, kiểm tra URL truy vấn và trang kết quả.
3. Với POST hợp lệ, xác minh dữ liệu thực sự được lưu, phản hồi đúng và điều hướng xác nhận.
4. Với POST không hợp lệ, xác minh trang lỗi có thể sửa và không mất dữ liệu không nhạy cảm.
5. Thử xử lý gửi trùng và điều kiện mất response cho thao tác cần thận trọng.

**Không thể kết luận backend hoạt động chỉ từ HTML, DevTools Elements hoặc một click thành công trên máy không có server.**

## 29. Ma trận lỗi và phương án xử lý

| Trạng thái | Liên kết thật | Form action thật | Tính năng chỉ có JS |
| --- | --- | --- | --- |
| CSS tải chậm | Vẫn có URL và tương tác native. | Vẫn có điều khiển và đường gửi. | Có thể chưa hiển thị đẹp; tránh phụ thuộc CSS cho ý nghĩa. |
| JS chưa tải | Link vẫn điều hướng. | Form vẫn có luồng submit native. | Chưa bật; hiển thị chưa sẵn sàng hoặc phương án khác. |
| JS bị tắt | Link vẫn điều hướng. | Form vẫn gửi nếu có backend. | Không hoạt động; phải công bố giới hạn phù hợp. |
| Module 404 | Link không cần module. | Form không cần module để tạo request. | Có thể không khởi tạo; không giả vờ thành công. |
| Hydration muộn | Link có `href` vẫn có đường native. | Form có đường submit native. | Handler có thể chưa gắn. |
| API phụ trả lỗi | Điều hướng chính không nên mất. | Form native không nên bị xóa. | Giữ fallback bằng chữ và báo lỗi trung thực. |
| Server route 404 | Link dẫn đến 404 → route cần sửa. | Action 404 → nghiệp vụ chưa hoàn tất. | JS không thể bù một endpoint thiếu một cách tự động. |
| Mất mạng hoàn toàn | Có thể không tải được đích chưa cache. | Không thể cam kết request đến server. | Cũng bị hạn chế; không hứa tự lưu thành công. |

### Một điều cần nói rõ về offline

**Link native không có nghĩa website tự hoạt động offline.** Nếu mạng mất và trang đích chưa nằm trong cache hoặc không có cơ chế offline được triển khai, điều hướng vẫn có thể thất bại. Progressive enhancement làm giảm phụ thuộc JavaScript cho thao tác cơ bản; nó **không tự tạo hệ thống lưu offline hoặc hàng đợi gửi lại**.

Service worker có thể hỗ trợ chiến lược offline trong một kiến trúc phù hợp, nhưng phải thiết kế dữ liệu, cache, cập nhật và xử lý trạng thái riêng. Đừng coi đó là mặc định của `<a href>` hoặc `<form>`.

## 30. Các phản mẫu cần tránh

| Phản mẫu | Vì sao dễ hỏng? | Hướng thay thế |
| --- | --- | --- |
| `<div onclick="navigate(...)">` | Thiếu URL và ngữ nghĩa hyperlink, phụ thuộc JS. | `<a href="/duong-dan">`. |
| `<a href="#">Mở bài</a>` + handler | JS lỗi chỉ còn fragment vô nghĩa. | Dùng URL bài học thật. |
| `href="javascript:..."` | Hành động chỉ có JS, thiếu tài nguyên đích. | Link tài liệu hoặc button phù hợp. |
| `<a>Trang khác</a>` thiếu href | Không có hyperlink behavior native. | Thêm href đúng. |
| `<button onclick="location.href=...">` | Không có URL/link semantics đầy đủ. | Dùng a href nếu điều hướng. |
| Nút `type="button"` duy nhất trong form | Không kích hoạt native submit. | Dùng `type="submit"` cho gửi. |
| Form không có `name` trên input | Dữ liệu có thể không được gửi. | Thêm name phù hợp. |
| Form POST thiếu action thật | Browser không thể hoàn tất nghiệp vụ với endpoint không có. | Triển khai server và khai báo action rõ. |
| Chỉ có router client-side | Refresh route có thể 404 hoặc shell trống. | Hỗ trợ URL trực tiếp với HTML có ích. |
| Xóa nội dung chờ hydration | JS lỗi khiến trang rỗng. | Giữ baseline, nâng cấp từng phần. |
| `preventDefault()` mọi click | Hủy đường native trước khi chắc đường mới hoạt động. | Không intercept nếu chưa cần/đủ. |
| `preventDefault()` mọi submit | Form không gửi nếu AJAX lỗi mà không có xử lý. | Giữ POST native hoặc thiết kế đầy đủ AJAX/retry. |
| Báo “Đã gửi” ngay khi click | Server có thể từ chối hoặc request mất. | Đợi xác nhận thành công. |
| Nút tiện ích JS trông hoạt động từ đầu | Click không làm gì trước khi handler gắn. | Disabled tới khi khởi tạo thành công. |
| Dựa duy nhất vào `noscript` | Không phát hiện lỗi module khi JS vẫn bật. | Nội dung và hành động native có sẵn. |
| Chỉ thử sau khi JS đã tải xong | Bỏ lỡ khoảng trước hydration. | Tắt JS/reload/chặn request/throttle. |
| Dùng query GET cho dữ liệu nhạy cảm | URL có thể bị lưu/log/chia sẻ ngoài ý muốn. | Chọn phương thức và bảo vệ phù hợp. |
| Chỉ kiểm tra validation ở client | Request vẫn có thể bị giả mạo. | Xác minh tại server. |
| Retry POST mù quáng | Có thể gửi trùng khi response mất. | Thiết kế idempotency và xác nhận. |

## 31. Checklist trước khi xuất bản một đường thao tác

### Liên kết

- [ ] Có `href` cụ thể, không phải `#` giả hoặc `javascript:`.
- [ ] URL đích có nội dung thực, đúng với văn bản link.
- [ ] Đường dẫn hoạt động khi mở tab mới, refresh và truy cập trực tiếp.
- [ ] Có thể kích hoạt bằng bàn phím, mở trong tab mới/sao chép URL.
- [ ] Nếu dùng router client-side, chưa làm mất hành vi click bổ trợ hoặc Back/Forward.
- [ ] Tên link diễn tả đích, không chỉ là “Bấm vào đây”.

### Form

- [ ] Form có `action` và `method` rõ ràng theo nghiệp vụ.
- [ ] Backend xử lý đúng route và phương thức đó.
- [ ] Input có label, `name` và loại điều khiển phù hợp.
- [ ] Submitter có `type="submit"`; nút tiện ích có `type="button"`.
- [ ] Nếu có nhiều nút submit, `formaction`/`formmethod` được kiểm tra.
- [ ] Native validation không thay server validation.
- [ ] Server trả trang lỗi có thể sửa và trang kết quả/xác nhận đúng.
- [ ] Không đưa dữ liệu nhạy cảm vào GET không phù hợp.
- [ ] Không khẳng định đã lưu trước khi có xác nhận server.

### Thời điểm script chưa sẵn sàng

- [ ] HTML ban đầu có nội dung, link và form thiết yếu.
- [ ] Script lỗi không xóa hoặc ẩn nội dung baseline.
- [ ] Không có thao tác cốt lõi phụ thuộc `onclick` trên `div`.
- [ ] Nút chỉ có JS được đánh dấu không sẵn sàng cho tới khi listener gắn.
- [ ] Dữ liệu đã nhập trước hydration không bị xóa.
- [ ] Không dùng `noscript` như phương án duy nhất chống lỗi script.
- [ ] Đã thử với JS tắt, module bị chặn, mạng chậm và bàn phím.

## 32. Bài tập thực hành

### Bài 1: Nhận diện liên kết thật

Cho:

```html
<div onclick="go('/bai-hoc/102')">Bài 102</div>
<a href="#" onclick="go('/bai-hoc/103')">Bài 103</a>
<a href="/bai-hoc/104">Bài 104</a>
```

Hãy xác định lựa chọn nào có đường điều hướng HTML phù hợp khi JS không chạy. Sửa hai lựa chọn đầu; nêu điều kiện để đường dẫn mới thực sự hoạt động ngoài trình duyệt.

### Bài 2: Tab mới và URL trực tiếp

Một router JS hỗ trợ click trái vào `/bai-hoc/105`, nhưng refresh URL đó trả 404. Tại sao chưa thể coi đây là đường thao tác bền vững? Nêu ít nhất ba cách kiểm thử và một hướng sửa ở server.

### Bài 3: Chọn link hay button

Chọn thẻ HTML phù hợp cho bốn tác vụ:

1. Mở trang danh sách bài học.
2. Gửi form phản hồi.
3. Mở/đóng đoạn hướng dẫn đơn giản.
4. Bật tiện ích sao chép URL cần Clipboard API.

Giải thích trạng thái nên có **trước khi JavaScript sẵn sàng**.

### Bài 4: Sửa form không có đường gửi

```html
<form>
  <input id="email" placeholder="Email">
  <button type="button" onclick="send()">Đăng ký</button>
</form>
```

Viết lại có label, type email, name, required, action `/dang-ky`, method POST và submit button. Nêu điều kiện backend cần đáp ứng.

### Bài 5: Form GET và URL tìm kiếm

Viết form tìm bài học theo từ khóa, gửi GET tới `/tim-kiem` với tên trường `q`. Cho biết URL khái quát khi nhập `HTML forms`; giải thích vì sao không nên dùng GET cho mật khẩu.

### Bài 6: Hai submitter

Một form cho phép **Gửi chính thức** đến `/phan-hoi/gui` và **Lưu nháp** đến `/phan-hoi/nhap`. Hãy viết hai nút submit để lưu nháp không kích hoạt native constraint validation, nhưng backend vẫn phân biệt/kiểm tra phù hợp.

### Bài 7: Click trước hydration

Trang SSR đã có link `<a href="/bai-hoc/102">` và button `<button type="button" id="xem-truoc">`, còn mã JavaScript chưa tải. Dự đoán điều gì xảy ra nếu bấm mỗi điều khiển. Đề xuất thiết kế để nút xem trước không giả vờ hoạt động.

### Bài 8: `noscript` khi module 404

JavaScript còn bật nhưng module chính trả 404. `noscript` có phải cơ chế tự động hiển thị thông báo thất bại không? Bạn cần thay đổi gì ở HTML để người dùng vẫn đọc bài và đi tiếp?

### Bài 9: `preventDefault()` và AJAX

Một script hủy submit, gọi `fetch("/api/phan-hoi")` rồi luôn báo “Đã gửi!”. Hãy chỉ ra ít nhất bốn lỗi hoặc rủi ro. Khi nào nên giữ nguyên native POST?

### Bài 10: Trang lỗi server

Sau khi người dùng gửi form, server từ chối tên người học vì dài quá giới hạn nghiệp vụ. Hãy mô tả HTML của trang phản hồi: tổng hợp lỗi, liên kết tới trường, nhãn, giá trị không nhạy cảm có thể giữ lại, thuộc tính truy cập và nút gửi lại. Vì sao server phải escape giá trị khi render?

### Bài 11: Mất response sau POST

Server có thể đã lưu phản hồi, nhưng trình duyệt mất kết nối trước khi nhận response. Vì sao không nên tự động gửi lại nhiều lần mà không kiểm soát? Nêu một giải pháp ở mức thiết kế backend.

### Bài 12: Kiểm thử đường thao tác

Lập danh sách ít nhất mười bước thử cho một trang có nav, search GET, feedback POST, accordion `details` và nút sao chép URL phụ thuộc JS. Phải có các trường hợp: no JS, module 404, mạng chậm, keyboard, refresh URL, lỗi validation server và backend 404.

### Bài 13: Sửa một đường đi không tồn tại

Trên trang `/bai-hoc/101` có link `href="/bai-hoc/102"`. Browser có thể điều hướng tới URL đó, nhưng backend chỉ phục vụ `/bai-hoc/101`. Nêu sự khác biệt giữa **markup link đúng** và **đích có thể sử dụng**, rồi đề xuất cách sửa mà không thêm một hàm `onclick` bắt buộc.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Chỉ lựa chọn cuối có URL thực trong markup; vẫn cần server phục vụ `/bai-hoc/104`. Sửa hai lựa chọn đầu thành `<a href="/bai-hoc/102">Bài 102</a>` và `<a href="/bai-hoc/103">Bài 103</a>`. Không dùng `onclick` làm điều kiện điều hướng.

**Bài 2:** Click client-side không chứng minh URL truy cập trực tiếp được. Thử dán URL vào tab mới, reload trực tiếp, tắt JS và dùng bàn phím. Cấu hình backend hoặc SSR/prerender để trả nội dung HTML phù hợp cho route đích, không chỉ shell rỗng.

**Bài 3:** (1) `a href`, (2) `button type="submit"` trong form, (3) `details/summary`, (4) `button type="button" disabled` ban đầu, chỉ bật sau khi Clipboard API/handler sẵn sàng. Tác vụ (4) nên có chỉ dẫn sao chép từ thanh địa chỉ nếu chưa có JS.

**Bài 4:**

```html
<form action="/dang-ky" method="post">
  <label for="email">Email (bắt buộc)</label>
  <input id="email"
         name="email"
         type="email"
         autocomplete="email"
         required>
  <button type="submit">Đăng ký</button>
</form>
```

Server phải có route POST `/dang-ky`, kiểm tra dữ liệu/quyền/chống spam hoặc CSRF tùy ngữ cảnh, trả kết quả thật.

**Bài 5:**

```html
<form action="/tim-kiem" method="get" role="search">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search">
  <button type="submit">Tìm</button>
</form>
```

URL có thể là `/tim-kiem?q=HTML+forms` theo mã hóa form; không ghép chuỗi thủ công. GET có thể đưa dữ liệu vào URL/history/log, không thích hợp cho mật khẩu.

**Bài 6:**

```html
<form action="/phan-hoi/gui" method="post">
  <textarea name="noi-dung" required></textarea>
  <button type="submit">Gửi chính thức</button>
  <button type="submit"
          formaction="/phan-hoi/nhap"
          formnovalidate>Lưu nháp</button>
</form>
```

Server của cả hai endpoint phải có, xác minh và xử lý điều kiện phù hợp; `formnovalidate` không tắt server validation.

**Bài 7:** Link có thể điều hướng native nếu URL đích được server phục vụ. Nút type button không có JS handler sẽ không thực hiện tính năng, dù vẫn nhận click. Nếu tính năng chỉ có JS, đánh dấu disabled ban đầu; bật sau khởi tạo và có mô tả/đường thay thế.

**Bài 8:** Không. `noscript` không tự xuất hiện chỉ vì file module lỗi trong khi scripting vẫn bật. Cần HTML có h1, đoạn nội dung, liên kết và form native; JS chỉ nâng cấp.

**Bài 9:** `preventDefault` hủy native; `fetch` có thể reject hoặc trả HTTP lỗi; thông báo thành công giả; thiếu xử lý submitter, trạng thái chờ, retry/gửi trùng; có nguy cơ bỏ sót security/CSRF contract. Giữ native POST khi chưa có luồng AJAX hoàn chỉnh và server response rõ.

**Bài 10:** Server trả một trang HTML nêu “Chưa gửi được”, liên kết `href="#ho-ten"` tới trường sai, một đoạn lỗi có `id`, input có label và `aria-invalid="true" aria-describedby="..."`, giá trị không nhạy cảm được giữ và nút submit native. Escape dữ liệu để không biến input thành markup có thể thực thi.

**Bài 11:** Request có thể đã tới và được xử lý dù response mất. Gửi lại mù quáng có thể tạo hai phản hồi/giao dịch. Cân nhắc mã idempotency do server quản lý hoặc cơ chế truy vấn trạng thái theo mã tham chiếu, với quyền và thời hạn phù hợp.

**Bài 12:** Kiểm tra View Source; xác minh href và action; tắt JS + reload; tab/Enter/Space; mở tab mới; refresh URL đích; gửi GET và xem query; gửi POST hợp lệ và phản hồi thật; gửi POST sai và xem lỗi; chặn module; thử nút sao chép vẫn disabled; throttle mạng; chặn CSS; test route 404; kiểm tra submitter nếu có.

**Bài 13:** `href` tạo đường điều hướng trình duyệt, nhưng chỉ có backend/hosting mới đảm bảo đích tồn tại và trả HTML phù hợp. Cần tạo route `/bai-hoc/102` với nội dung thật hoặc sửa href đến một URL đang phục vụ hợp lệ. Không thêm `onclick` để che một URL 404.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Links](https://html.spec.whatwg.org/multipage/links.html): cách tạo hyperlink và xử lý thuộc tính URL.
- [WHATWG HTML Living Standard — The a element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element): vai trò của hyperlink trong HTML.
- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): `action`, `method`, submitter, ràng buộc và quy trình gửi.
- [MDN — `<a>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): cấu trúc và khả năng sử dụng của liên kết.
- [MDN — `<form>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form): đường gửi và dữ liệu biểu mẫu.
- [MDN — `<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): `type="submit"`, `button` và `reset`.
- [MDN — `HTMLFormElement.requestSubmit()`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit): luồng gửi form bằng DOM API.
- [MDN — SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter): xác định nút gửi biểu mẫu.
- [MDN — `<details>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details): mở/đóng nội dung bằng HTML native.
- [MDN — `<noscript>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/noscript): giới hạn nội dung dự phòng khi scripting không hoạt động.
- [MDN — Progressive enhancement](https://developer.mozilla.org/en-US/docs/Glossary/Progressive_Enhancement): phát triển trải nghiệm từ baseline tới tính năng nâng cấp.
- [MDN — HTTP 303 See Other](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/303): chuyển hướng đến trang kết quả sau một thao tác thích hợp.
- [W3C WAI — Links Tutorial](https://www.w3.org/WAI/tutorials/menus/): tổ chức điều hướng dễ tiếp cận.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn và lỗi biểu mẫu.

## Ghi nhớ

- **Liên kết thật = `<a href>` có URL đích hữu ích, được server/hosting phục vụ.** Một `onclick` trên `div` hoặc `href="#"` không thay được đường điều hướng.
- **Form action thật = `<form action method>` có endpoint backend và phản hồi phù hợp.** Native submit có thể tạo request mà không cần JavaScript, nhưng HTML không tự lưu dữ liệu.
- **Dùng đúng phần tử cho đúng tác vụ:** `a` để điều hướng; `button type=submit` để gửi; `details/summary` cho hướng dẫn mở/đóng; `button type=button` cho tiện ích tương tác riêng.
- **GET phù hợp tác vụ truy xuất/tìm kiếm**, còn **POST** thường dùng cho thay đổi dữ liệu; cả hai vẫn cần lựa chọn đúng về bảo mật.
- **Trước hydration, link và form native vẫn có thể hoạt động.** Đừng chặn hành vi mặc định khi chưa triển khai một lựa chọn thay thế hoàn chỉnh.
- **`preventDefault()` có thể cắt đường dự phòng.** Hãy giữ native submit và điều hướng trừ khi nâng cấp thật sự có xử lý lỗi, trạng thái và hành vi bàn phím.
- **Nút chỉ có JavaScript nên được đánh dấu chưa sẵn sàng** cho tới khi chức năng được khởi tạo, với thông điệp và lựa chọn thay thế khi cần.
- **`noscript` không tự xử lý mọi lỗi module**; nội dung, href, action phải có sẵn trong HTML.
- **Server phải xác minh dữ liệu, trả trang lỗi/success thực và xử lý nguy cơ gửi trùng.** Client không thể khẳng định “đã lưu” chỉ từ một click.
- **Kiểm thử cả giai đoạn JS chưa chạy, JS lỗi và JS chạy thành công**, cộng với reload URL đích, bàn phím, mất CSS và phản hồi server.

Trong **WEB_HTML**, mục tiêu không phải loại bỏ JavaScript mà là **không để một đường thao tác quan trọng phụ thuộc vô ích vào nó**. Một link với `href` thật, một form có `action` thật và một phản hồi server có thể đọc được tạo thành đường đi ổn định. JavaScript có thể làm trải nghiệm nhanh, mượt và tiện lợi hơn; khi nó chưa sẵn sàng hoặc thất bại, người dùng vẫn có thể đọc bài, đến trang cần tìm và thực hiện những tác vụ cơ bản mà HTML cùng máy chủ đã hỗ trợ.
