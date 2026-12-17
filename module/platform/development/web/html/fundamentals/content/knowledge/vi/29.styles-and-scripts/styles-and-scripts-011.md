# Tránh để nội dung và thao tác cơ bản phụ thuộc hoàn toàn vào script

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **nội dung quan trọng và thao tác thiết yếu** nên tồn tại trong HTML ngay cả khi JavaScript chưa tải, tải lỗi, bị chặn hoặc gặp ngoại lệ trong lúc chạy.
- Phân biệt **chức năng cốt lõi** với **tính năng tăng cường**, từ đó chọn cách triển khai *HTML-first* và *progressive enhancement* phù hợp.
- Dùng đúng `a href`, `form action/method`, `label`, `input` và `button type="submit"` để điều hướng, tìm kiếm và gửi yêu cầu mà không phải chờ script.
- Nhận ra các kiểu phụ thuộc dễ hỏng: giao diện chỉ có `div id="app"` rỗng, liên kết giả bằng `onclick`, form chỉ có nút `type="button"` gọi `fetch()`, vùng thông tin bắt buộc đặt `hidden` và nút tương tác xuất hiện trước khi listener được gắn.
- Giải thích sự khác nhau giữa `script` thông thường, `defer`, `async`, `type="module"` và những giới hạn của `noscript` trong xử lý lỗi.
- Sử dụng `details`/`summary` cho nội dung bổ sung, chỉ tăng cường với `dialog` hoặc JavaScript khi có một **đường đọc/điều hướng gốc độc lập**.
- Thiết kế thông báo tải, lỗi và trạng thái gửi form **đúng sự thật**, đặc biệt khi mạng ngắt nhưng máy chủ có thể đã xử lý request.
- Giữ **thứ tự đọc, tên truy cập, bàn phím và focus** đúng khi thêm hoặc thay đổi nội dung bằng script.
- Tạo một ví dụ trang phòng thuê hoạt động cơ bản không cần JavaScript; script chỉ thêm chức năng xem trước điều khoản.
- Kiểm thử với DevTools khi JavaScript tắt, script trả 404, lỗi runtime, mạng chậm, API không phản hồi, CSS tắt và khi dùng trình đọc màn hình.

## 1. Khi JavaScript lỗi, người dùng còn làm được gì?

Hãy hình dung một trang cho thuê phòng. Người dùng muốn biết giá thuê, tiền cọc và điều khoản, sau đó gửi yêu cầu xem phòng.

Một cách xây dựng dễ gặp:

```html
<body>
  <div id="app"></div>
  <script src="/assets/js/app.js"></script>
</body>
```

Toàn bộ tiêu đề, các khoản phí, nút và form chỉ được JavaScript tạo sau khi `app.js` chạy. Nếu file script trả 404, bị chính sách trình duyệt chặn hoặc mã gặp lỗi trước khi dựng giao diện, người dùng chỉ thấy một trang trống.

Một mẫu khác nhìn có vẻ “an toàn hơn” nhưng vẫn hỏng:

```html
<h1>Phòng P201</h1>
<p>Giá thuê: 5.000.000 đồng/tháng.</p>

<button type="button" onclick="moChiTiet()">
  Xem chi tiết chi phí
</button>

<div id="chi-tiet" hidden>
  <p>Tiền cọc: 5.000.000 đồng.</p>
  <p>Điện và nước tính riêng.</p>
</div>
```

Ở đây, người dùng nhìn thấy giá thuê nhưng **tiền cọc và phí khác bị khóa** trong vùng `hidden`. Nếu `moChiTiet()` không tồn tại, nội dung quan trọng có mặt trong DOM nhưng không được trình bày theo cách thông thường.

**Nguyên tắc của bài:**

> **Thông tin cần để hiểu, quyết định hoặc thực hiện tác vụ phải có một đường tiếp cận đáng tin cậy trong HTML. JavaScript được dùng để tăng cường trải nghiệm, không làm điều kiện duy nhất để người dùng biết điều quan trọng hoặc hoàn tất thao tác cơ bản.**

Điều đó không có nghĩa mọi tính năng của một ứng dụng phức tạp phải hoạt động đầy đủ khi không có JavaScript. Các chức năng như kéo thả, biểu đồ tương tác, trò chuyện thời gian thực hoặc chỉnh sửa trên canvas có thể thực sự cần script. Nhưng **đọc giá và điều khoản, đi đến trang khác, tìm kiếm và gửi một biểu mẫu đơn giản** thường có thể được thiết kế để không phụ thuộc hoàn toàn vào nó.

### Tình huống lỗi không chỉ là “người dùng tắt JavaScript”

JavaScript có thể không sử dụng được vì:

- Tệp `.js` tải chậm, mạng bị ngắt hoặc URL trả 404.
- CDN, proxy hoặc kết nối tới nguồn bên thứ ba bị lỗi.
- CSP (*Content Security Policy*) chặn script theo chính sách của trang.
- Có lỗi cú pháp, lỗi runtime hoặc một thư viện phụ trợ không tải.
- Script chạy khi một phần tử DOM chưa được tạo nên thao tác khởi tạo thất bại.
- API dùng bởi script trả lỗi 500, hết hạn xác thực, dữ liệu bất thường hoặc timeout.
- Trình duyệt hoặc môi trường không hỗ trợ API mà mã đang sử dụng.
- Người dùng chủ động tắt scripting hoặc sử dụng môi trường hạn chế.

Vì vậy, không chỉ hỏi **“Nếu tắt JS có hiện `noscript` không?”**. Hãy kiểm tra cả trường hợp **JavaScript vẫn bật nhưng một bước quan trọng thất bại**.

## 2. Xác định chức năng cốt lõi trước khi viết script

Bước thiết kế đầu tiên là liệt kê những việc người dùng phải làm được.

| Nhu cầu trên trang phòng thuê | Tính chất | Nền HTML nên có |
| --- | --- | --- |
| Đọc tên phòng, giá, tiền cọc, phí phát sinh | **Thiết yếu** để quyết định | `h1`, `h2`, `p`, `dl` hoặc `table` hiển thị rõ. |
| Biết điều kiện hủy và hoàn cọc | **Thiết yếu** với quyết định thuê | Tóm tắt hiển thị cùng `a href` tới bản đầy đủ. |
| Điều hướng đến danh sách phòng khác | Tác vụ cơ bản | `a href="/tim-phong"` có đích thật. |
| Tìm phòng theo từ khóa | Tác vụ cơ bản | `form method="get" action="/tim-phong"`. |
| Gửi yêu cầu xem phòng | Tác vụ cơ bản | `form method="post" action="..."` với nhãn và nút submit. |
| Xem gợi ý kiểm tra khóa cửa | Bổ sung | `details`/`summary` hoặc đoạn văn hiển thị. |
| Xem trước vài dòng giải thích điều khoản trong dialog | Tăng cường | Link tới điều khoản đầy đủ vẫn hiển thị; dialog chỉ là tiện ích. |
| Tự động gợi ý từ khóa tìm kiếm | Tăng cường | Có thể không hoạt động khi JS lỗi; form tìm kiếm vẫn gửi được. |
| Kiểm tra lịch còn trống theo thời gian thực | Dữ liệu động cần máy chủ | Ghi “Chưa kiểm tra được” khi lỗi; vẫn có đường gửi yêu cầu/tra cứu hợp lệ. |
| Giao diện kéo thả để sắp xếp ảnh | Tăng cường chuyên biệt | Có thể cần JS; lựa chọn cơ bản khác tùy yêu cầu. |

**Không phân loại dựa vào độ khó kỹ thuật.** Một tooltip đơn giản vẫn có thể chứa thông tin thiết yếu; một bộ lọc phức tạp vẫn chỉ là tính năng bổ sung nếu người dùng có form tìm kiếm hoàn chỉnh ở máy chủ.

### Câu hỏi quyết định

Với mỗi phần tử giao diện, hãy thử tự hỏi:

1. Người dùng có mất thông tin cần cho một quyết định nếu phần này không chạy không?
2. Có cách đọc hoặc thực hiện tác vụ bằng **HTML gốc** không?
3. Điều khiển có tên và hành vi đúng khi không có JavaScript không?
4. Khi phản hồi máy chủ chưa tới, trang có khẳng định điều gì chưa được xác nhận không?
5. Nếu script chạy một phần rồi lỗi, người dùng có bị kẹt trong trạng thái ẩn, chờ hoặc mất focus không?

Nếu câu trả lời cho một điểm cốt lõi là “có thể bị khóa”, cần sửa thiết kế **trước khi thêm hiệu ứng**.

## 3. Progressive enhancement: bắt đầu từ thứ chắc chắn nhất

*Progressive enhancement* (tăng cường dần) là cách xây dựng chức năng theo các lớp:

```text
LỚP NỀN: HTML
  ├─ Văn bản, heading, landmark
  ├─ Link có href thật
  ├─ Form có action/method/name/submit
  └─ Mô tả, trạng thái và hướng dẫn thiết yếu
            │
            ▼
LỚP TRÌNH BÀY: CSS
  ├─ Bố cục, màu sắc, khoảng cách
  ├─ Responsive, focus
  └─ Không thay thế dữ kiện cốt lõi
            │
            ▼
LỚP TĂNG CƯỜNG: JavaScript
  ├─ Xem trước, gợi ý, kiểm tra sớm
  ├─ Trạng thái tải động
  └─ Chỉ bật điều khiển mới khi xử lý đã sẵn sàng
            │
            ▼
MÁY CHỦ: nguồn dữ liệu có thẩm quyền
  ├─ Trả trang và endpoint thật
  ├─ Kiểm tra dữ liệu, quyền, quy tắc nghiệp vụ
  └─ Xác nhận kết quả hoặc trả lỗi có thể sửa
```

Nói “HTML-first” **không** có nghĩa CSS hoặc JavaScript là xấu. Nó giúp mọi lớp có trách nhiệm rõ ràng:

- HTML giải thích **nội dung và hành động**.
- CSS giải thích **cách trình bày**.
- JavaScript bổ sung **hành vi khi cần**.
- Máy chủ quyết định **dữ liệu nào hợp lệ, yêu cầu nào được chấp nhận**.

Một trang tốt có thể trải nghiệm giàu tính tương tác trên trình duyệt hiện đại mà vẫn có **nội dung chính và đường thao tác cơ bản** khi script gặp lỗi.

### Graceful degradation không hoàn toàn là cùng điểm xuất phát

*Graceful degradation* thường mô tả việc một chức năng nâng cao vẫn suy giảm về một mức sử dụng được nếu thiếu tính năng. Progressive enhancement nhấn mạnh **xây dựng từ nền HTML hữu dụng trước**. Hai hướng có liên quan, nhưng với mục tiêu bài này, bắt đầu từ HTML thường giúp dễ phát hiện những phụ thuộc không cần thiết hơn.

## 4. Điều hướng: `a href` thật thay vì `onclick` giả liên kết

Nếu mục đích là **đi đến một trang hoặc vị trí trong trang**, dùng liên kết có `href`.

```html
<nav aria-label="Chính">
  <a href="/tim-phong">Tìm phòng</a>
  <a href="/huong-dan-thue">Hướng dẫn thuê</a>
  <a href="/dieu-khoan">Điều khoản</a>
</nav>
```

Đây là các liên kết HTML thực. Trình duyệt có thể thực hiện điều hướng mà không cần JavaScript, đồng thời cung cấp:

- Vai trò link và tên truy cập từ văn bản.
- Khả năng tới bằng bàn phím theo thứ tự focus.
- Mở trong tab mới hoặc sao chép URL theo cơ chế trình duyệt.
- Đường đi thực sự khi CSS hoặc script không tải.

**Điều kiện:** các URL ví dụ phải được triển khai thật trong ứng dụng; một `href` đúng cú pháp không tạo ra trang đích hoặc giúp truy cập khi máy chủ ngừng hoạt động.

### Mẫu sai: `span onclick`

```html
<!-- Không nên -->
<span onclick="window.location.href='/dieu-khoan'">
  Đọc điều khoản thuê
</span>
```

Nếu scripting không chạy, `span` chỉ là văn bản. Nó không tự có hành vi link, keyboard activation, menu mở tab mới hay địa chỉ đích để sao chép.

### Mẫu sai: `href="#"`

```html
<!-- Không nên dùng thay liên kết tới tài liệu thật -->
<a href="#" onclick="moDieuKhoan()">Đọc điều khoản thuê</a>
```

Nếu script không hoạt động, nó chỉ hướng tới fragment rỗng/đầu tài liệu, không mở nội dung điều khoản. Ngay cả khi script chạy, người dùng không thể xem đích từ một URL có ý nghĩa.

### Liên kết fragment trong cùng tài liệu

```html
<a href="#chi-phi">Đi đến phần chi phí</a>

<section aria-labelledby="chi-phi">
  <h2 id="chi-phi">Chi phí thuê phòng</h2>
  <p>Tiền thuê: 5.000.000 đồng/tháng.</p>
</section>
```

Fragment `#chi-phi` có thể điều hướng tới phần tử mang `id="chi-phi"` mà không cần mã sự kiện. Nhưng nếu đích nằm trong vùng `hidden` hoặc `display: none`, kích hoạt liên kết **không tự bảo đảm nội dung được mở**. Đừng coi fragment là đường dự phòng nếu bản thân vùng đích vẫn bị khóa.

### Link hay button?

| Mục đích | Element thích hợp | Có nên phụ thuộc JS? |
| --- | --- | --- |
| Đi tới trang điều khoản | `<a href="/dieu-khoan">...` | Không cần. |
| Chuyển tới mục chi phí cùng trang | `<a href="#chi-phi">...` | Không cần. |
| Gửi form | `<button type="submit">...` | Không cần để kích hoạt gửi gốc. |
| Mở/đóng phần giải thích phụ | `<details><summary>...` | Có cơ chế HTML gốc trên trình duyệt hỗ trợ. |
| Mở dialog xem trước tùy chọn | `<button type="button">...` | Có thể cần JS, nên chỉ hiện khi đã sẵn sàng. |
| Thay đổi một trạng thái trong trang | `<button type="button">...` | Thường cần JS, phải cân nhắc fallback. |

CSS có thể làm một link trông như nút, nhưng **không thay đổi ý nghĩa điều hướng**. Nếu hành động thực sự là gửi form, đừng dùng `a href` giả thao tác submit.

## 5. Tìm kiếm bằng form HTML thay vì chờ một thư viện

Tìm phòng theo từ khóa là ví dụ điển hình cho chức năng có thể dùng HTML gốc.

```html
<form action="/tim-phong" method="get" role="search">
  <label for="tu-khoa">Tìm phòng theo từ khóa</label>
  <input
    id="tu-khoa"
    name="q"
    type="search"
    autocomplete="off"
  >
  <button type="submit">Tìm phòng</button>
</form>
```

Trong ví dụ:

- `form` biểu thị nhóm điều khiển gửi dữ liệu.
- `action="/tim-phong"` chỉ endpoint nhận yêu cầu.
- `method="get"` phù hợp với **tìm kiếm chỉ đọc**, có thể lặp lại/chia sẻ URL.
- `name="q"` là tên trường trong dữ liệu biểu mẫu. Thiếu `name` có thể khiến giá trị không được đưa vào request theo cách mong đợi.
- `label for="tu-khoa"` và `id="tu-khoa"` liên kết tên truy cập với ô nhập.
- `button type="submit"` kích hoạt **gửi form gốc**.
- `role="search"` giúp định danh vùng tìm kiếm khi phù hợp; không cần xây thêm một widget JavaScript chỉ để có hành vi submit.

Với người dùng nhập `quận 3`, trình duyệt có thể gửi request GET tới URL có query string tương ứng, ví dụ `/tim-phong?q=qu%E1%BA%ADn+3`, tùy mã hóa thực tế. **Máy chủ cần đọc và xử lý `q`, rồi trả trang kết quả HTML thật**.

### Khi nào dùng GET và khi nào dùng POST?

- **GET** cho truy xuất hoặc tìm kiếm không làm thay đổi trạng thái: dễ bookmark, làm mới, chia sẻ.
- **POST** cho yêu cầu ghi, ví dụ đăng ký xem phòng hoặc gửi thông tin liên hệ.

Không đưa mật khẩu, dữ liệu rất nhạy cảm hoặc thông tin người dùng không cần công khai vào query string của URL vì URL có thể xuất hiện trong lịch sử, log hoặc nơi chia sẻ.

Đổi `method="post"` thành GET bằng script không thay thế được thiết kế HTTP và quy tắc xử lý dữ liệu đúng.

### Khi JavaScript tăng cường tìm kiếm

Có thể thêm gợi ý từ khóa hoặc kết quả xem trước ngay khi gõ. Nhưng nút “Tìm phòng” và `action` gốc vẫn phải hoạt động. Nếu API gợi ý lỗi, người dùng vẫn có thể **gửi form để nhận kết quả từ máy chủ**.

Không thiết kế ô tìm kiếm chỉ có một thẻ `input` rồi đợi `keyup` để “tự gửi”; thao tác đó dễ hỏng với nhập bằng bàn phím khác, IME, dán nội dung, điều khiển giọng nói hoặc script lỗi.

## 6. Form gửi yêu cầu: HTML có khả năng submit mà không cần `fetch()`

Một mẫu phụ thuộc JavaScript:

```html
<!-- Dễ hỏng nếu guiYeuCau() không được định nghĩa -->
<form id="dang-ky">
  <input name="email" placeholder="Email">
  <button type="button" onclick="guiYeuCau()">
    Gửi yêu cầu
  </button>
</form>
```

Các vấn đề:

1. Form không khai báo `action` xử lý nghiệp vụ.
2. Không nêu `method`; mặc định có thể dẫn tới phương thức không phù hợp với thao tác ghi.
3. Nút `type="button"` không kích hoạt submit gốc.
4. `placeholder` không phải nhãn thay thế bền vững.
5. Script lỗi thì nút không làm gì.
6. Chưa có xử lý xác nhận/lỗi theo phản hồi thật của máy chủ.

Mẫu nền tốt hơn:

```html
<form action="/yeu-cau-xem-phong" method="post">
  <div>
    <label for="ho-ten">Họ tên (bắt buộc)</label>
    <input
      id="ho-ten"
      name="ho_ten"
      type="text"
      autocomplete="name"
      required
    >
  </div>

  <div>
    <label for="email">Email liên hệ (bắt buộc)</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required
    >
  </div>

  <button type="submit">Gửi yêu cầu xem phòng</button>
</form>
```

Nếu trang được phục vụ cùng một máy chủ có xử lý `/yeu-cau-xem-phong`, người dùng có thể gửi request theo cơ chế HTML. Không cần `onsubmit` hoặc `fetch()` chỉ để HTTP POST xảy ra.

### Có HTML form chưa đủ để tác vụ thành công

Trong hệ thống thật, endpoint phải:

- Kiểm tra loại dữ liệu, độ dài, nội dung và các giá trị được phép.
- Kiểm tra mã phòng, ngày/giờ và trạng thái lịch tại thời điểm ghi.
- Xác thực và phân quyền khi nghiệp vụ yêu cầu.
- Bảo vệ CSRF phù hợp với cơ chế xác thực dựa trên cookie/session.
- Giới hạn dữ liệu đầu vào, xử lý request trùng và lỗi giao dịch.
- Chỉ trả trạng thái thành công khi request thực sự được chấp nhận.
- Khi sai, trả thông báo lỗi có thể sửa, nhãn/trường liên quan và đường gửi lại an toàn.

**Kiểm tra ở trình duyệt không phải ranh giới bảo mật.** Thuộc tính `required`, `type="email"`, `min` hay `pattern` chỉ hỗ trợ phản hồi sớm; request trực tiếp vẫn có thể bỏ qua chúng.

### POST từ HTML vẫn cần chống gửi trùng

Sau khi xử lý POST thành công, máy chủ có thể dùng `303 See Other` để điều hướng tới trang xác nhận (mẫu *Post/Redirect/Get*). Điều này giảm rủi ro gửi lại do refresh trang sau POST nhưng **không ngăn mọi request trùng**, nhất là mạng chậm hoặc người dùng nhấn nhiều lần. Khi cần, backend sử dụng idempotency key, ràng buộc dữ liệu hoặc quy tắc nghiệp vụ.

## 7. Tài liệu HTML cần có nội dung trước khi script khởi tạo

Mẫu “ứng dụng rỗng”:

```html
<body>
  <div id="root"></div>
  <script src="/assets/js/ung-dung.js"></script>
</body>
```

Khi file script không tải, không có nội dung chính. Người dùng trình đọc màn hình có thể không thấy một `h1` hoặc `main` hữu dụng.

Một mẫu **HTML-first**:

```html
<body>
  <header>
    <nav aria-label="Chính">
      <a href="/tim-phong">Tìm phòng</a>
      <a href="/huong-dan">Hướng dẫn thuê</a>
    </nav>
  </header>

  <main>
    <h1>Thông tin phòng P201</h1>
    <p>Giá thuê tham khảo: 5.000.000 đồng/tháng.</p>
    <p>Tiền cọc tham khảo: 5.000.000 đồng.</p>
    <a href="/phong/P201">Đọc thông tin phòng P201 đầy đủ</a>
  </main>

  <script src="/assets/js/tang-cuong.js" defer></script>
</body>
```

Nếu `tang-cuong.js` thất bại, người dùng vẫn có tiêu đề, dữ liệu cần thiết và liên kết. Script chỉ nên đảm nhiệm những tiện ích **thực sự bổ sung**.

### Trang có thể được tạo sẵn hoặc kết xuất từ máy chủ

Không bắt buộc tác giả phải viết tay từng dòng HTML. Website có thể tạo HTML từ template ở server hoặc tạo bản tĩnh khi build. Điều cốt lõi là **phản hồi HTML ban đầu chứa phần nội dung cần thiết**, không chỉ một div chờ script trên máy người dùng.

Một ứng dụng render phía client hoàn toàn có thể đáp ứng nhiều tình huống, nhưng nếu sản phẩm yêu cầu nội dung/tác vụ cốt lõi khi JS lỗi, cần **một chiến lược fallback thật sự** như HTML từ server hoặc những trang cơ bản độc lập. Đừng giả định một spinner vĩnh viễn là phương án dự phòng.

## 8. `script` được tải và chạy như thế nào?

Biết cách gắn JavaScript vào HTML giúp chẩn đoán lỗi và chọn thời điểm chạy, nhưng **không biến script thành điều kiện duy nhất của nội dung chính**.

### Script cổ điển thông thường

```html
<head>
  <script src="/assets/js/app.js"></script>
</head>
```

Trong một trang HTML được phân tích theo cách thông thường, script cổ điển bên ngoài không có `async`/`defer` thường được tải và thực thi tại vị trí bộ phân tích gặp nó, có thể làm **tạm dừng việc phân tích HTML**. Nếu script dùng một phần tử viết phía sau trong `body`, phần tử đó có thể chưa có trong DOM.

```html
<head>
  <script>
    // Nút chưa chắc đã được phân tích ở thời điểm này.
    const button = document.getElementById('nut-gui');
    console.log(button); // có thể null
  </script>
</head>
<body>
  <button id="nut-gui" type="button">Thao tác phụ</button>
</body>
```

### `defer` cho script cổ điển bên ngoài

```html
<head>
  <script src="/assets/js/tang-cuong.js" defer></script>
</head>
```

Với một script cổ điển bên ngoài, `defer` cho phép trình duyệt tiếp tục phân tích HTML; script được thực thi **sau khi tài liệu đã được phân tích** và trước `DOMContentLoaded` theo quy tắc liên quan. Nhiều script `defer` cổ điển được thực thi theo thứ tự xuất hiện của chúng.

`defer` trên **script inline cổ điển không có `src`** không cung cấp cùng hành vi trì hoãn.

### `async` cho script độc lập

```html
<head>
  <script src="/assets/js/thong-ke.js" async></script>
</head>
```

`async` dùng khi một script không cần phụ thuộc thứ tự thực thi với phần HTML/script khác; nó có thể chạy ngay khi sẵn sàng. Không dùng `async` bừa bãi cho mã khởi tạo một nút ở cuối trang rồi giả định DOM đã hoàn chỉnh.

### JavaScript module

```html
<head>
  <script type="module" src="/assets/js/app-module.js"></script>
</head>
```

Script module có cơ chế tải/phụ thuộc riêng và thông thường được thực thi sau khi tài liệu được phân tích theo hành vi trì hoãn mặc định. Không coi module luôn tương đương script cổ điển về scope, CORS hoặc thứ tự tải.

| Cách gắn script | Khái quát hành vi | Khi nào cân nhắc? |
| --- | --- | --- |
| `<script src="app.js">` | Script cổ điển chạy khi parser tới, có thể chặn phân tích. | Khi thực sự cần thực thi tại vị trí đó. |
| `<script src="app.js" defer>` | Script cổ điển ngoài được thực thi sau parse, theo thứ tự phù hợp. | Mã bổ sung tương tác với DOM. |
| `<script src="independent.js" async>` | Thực thi khi sẵn sàng, không bảo đảm thứ tự so với script khác. | Công việc độc lập, không giả định DOM ở trạng thái cụ thể. |
| `<script type="module" src="app.js">` | Module với cách xử lý trì hoãn theo mặc định, trừ các điều kiện khác. | Mã tổ chức bằng import/export. |

Những mô tả trên chỉ là nền tảng. Thứ tự thực tế còn chịu ảnh hưởng bởi stylesheet liên quan, phụ thuộc module, cache và cách trình duyệt tải tài nguyên.

**Không dùng `defer` để “sửa” một thiết kế giấu toàn bộ giá, cọc và nội dung trong JavaScript.** `defer` giúp thời điểm chạy thuận lợi hơn; nếu script lỗi, nội dung do script tạo vẫn mất.

### Khởi tạo an toàn khi DOM đã có

```js
function khoiTaoTienIch() {
  const button = document.getElementById('nut-tien-ich');

  if (!button) return;

  button.addEventListener('click', () => {
    console.log('Tiện ích đã được kích hoạt.');
  });
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', khoiTaoTienIch);
} else {
  khoiTaoTienIch();
}
```

Ví dụ này áp dụng cho một script có thể chạy sớm hoặc sau `DOMContentLoaded`. Nếu dùng `defer` trong ngữ cảnh thông thường, DOM đã được phân tích khi script chạy, nên thường không cần lặp lại cơ chế chờ.

**Đừng nhầm DOM sẵn sàng với API/ảnh đã sẵn sàng.** `DOMContentLoaded` không đợi tất cả hình ảnh tải xong hoặc một request `fetch()` nào đó tự hoàn thành.

## 9. `noscript`: chỉ xử lý một số trường hợp

`noscript` có thể cung cấp lời giải thích khi scripting bị tắt hoặc không được hỗ trợ:

```html
<noscript>
  <p>
    Tiện ích xem trước điều khoản yêu cầu JavaScript.
    Bạn vẫn có thể
    <a href="/dieu-khoan">đọc điều khoản đầy đủ</a>
    và gửi biểu mẫu HTML trên trang.
  </p>
</noscript>
```

Nhưng đây **không phải cơ chế bắt mọi lỗi JavaScript**.

| Tình huống | `noscript` có tự xuất hiện như fallback không? |
| --- | --- |
| Người dùng tắt JavaScript | Có thể được hiển thị trong ngữ cảnh HTML phù hợp. |
| Trình duyệt không hỗ trợ scripting | Có thể được hiển thị. |
| JavaScript bật, file `app.js` trả 404 | **Không** dựa vào `noscript` để phát hiện. |
| JavaScript bật, mã gặp lỗi cú pháp/runtime | **Không** tự chuyển sang `noscript`. |
| Script chạy nhưng API trả 500 | **Không** tự chuyển sang `noscript`. |
| Một script bị CSP chặn trong khi scripting vẫn bật | Không coi `noscript` là bảo đảm sẽ hiển thị. |

Vì thế, không xây **đường thao tác cốt lõi duy nhất** bên trong `noscript`. Đường chính phải sẵn trong **HTML bình thường**; `noscript` chỉ bổ sung hướng dẫn nếu hữu ích.

### `noscript` cũng không phải một thông báo “JS hỏng”

Nếu ứng dụng muốn phát hiện lỗi tải thư viện, phải thiết kế cơ chế kiểm tra, xử lý lỗi hoặc fallback thích hợp cho từng phần, chứ không nhầm “JavaScript vẫn bật” với “mọi hàm đã chạy thành công”.

## 10. Nội dung có trong DOM chưa chắc người dùng đọc được

Một số cơ chế ẩn ảnh hưởng cách trình bày và tiếp cận:

| Cơ chế | Mục đích hoặc tác động chính | Rủi ro khi dùng cho thông tin cốt lõi |
| --- | --- | --- |
| Thuộc tính `hidden` | Nội dung không được hiển thị theo cách thông thường. | Script mở panel lỗi thì nội dung bị ẩn mãi. |
| CSS `display: none` | Loại bỏ box khỏi bố cục trình bày. | Thường loại nội dung khỏi cây tiếp cận thông thường. |
| CSS `visibility: hidden` | Giấu nội dung theo cách của CSS. | Không coi là vẫn đọc được chỉ vì có vị trí trong DOM. |
| `inert` | Vô hiệu hóa tương tác và focus trong một vùng theo cơ chế inert. | Không đặt trên vùng người dùng cần thao tác. |
| `aria-hidden="true"` | Yêu cầu ẩn khỏi cây tiếp cận. | Không tự ẩn phần tử về mặt thị giác, có thể gây bất nhất. |
| `aria-expanded="false"` | Thông báo trạng thái đóng của điều khiển. | **Không tự tạo** hành vi mở/đóng. |

Ví dụ sai:

```html
<p>Giá thuê: 5.000.000 đồng/tháng.</p>

<div id="thong-tin-bat-buoc" hidden>
  <p>Tiền cọc: 5.000.000 đồng.</p>
  <p>Điện, nước tính riêng.</p>
</div>

<button type="button" id="mo-phi">Xem phí bắt buộc</button>

<script src="/assets/js/mo-phi.js"></script>
```

Nếu script lỗi, phần cọc và điện/nước không thể đọc được qua giao diện bình thường. **Tìm thấy các chuỗi đó trong View Source hoặc DevTools không chứng minh tính tiếp cận.**

Mẫu sửa:

```html
<section aria-labelledby="chi-phi">
  <h2 id="chi-phi">Chi phí cần biết</h2>
  <p>Tiền thuê: 5.000.000 đồng/tháng.</p>
  <p>Tiền cọc: 5.000.000 đồng.</p>
  <p>Điện, nước tính riêng; cần xác nhận đơn giá.</p>
</section>
```

Thông tin chính luôn hiển thị. Nếu muốn giải thích thêm cách đọc công tơ, phần đó **có thể là nội dung phụ** và được thu gọn.

### Tránh ẩn một vùng chứa trường `required` đang cần sửa

```html
<form action="/dang-ky" method="post">
  <div hidden>
    <label for="ngay-xem">Ngày dự kiến xem phòng</label>
    <input id="ngay-xem" name="ngay_xem" type="date" required>
  </div>

  <button type="submit">Gửi</button>
</form>
```

Trường bên trong vùng `hidden` vẫn có thể tham gia kiểm tra hợp lệ theo cách khiến browser không thể focus trường sai và form khó gửi. Nếu thiết kế form nhiều bước, cần **đưa trường lỗi trở lại trạng thái có thể thao tác** hoặc dùng mô hình từng bước trên server, không ẩn toàn bộ các trường quan trọng rồi hy vọng trình duyệt tự giải quyết.

## 11. `details`/`summary`: tương tác có sẵn không cần JavaScript tự viết

Với **thông tin bổ sung**, HTML hỗ trợ phần tử có khả năng mở/đóng:

```html
<details>
  <summary>Mẹo kiểm tra phòng trước khi nhận</summary>
  <p>
    Kiểm tra cửa, ổ điện và nguồn nước khi được phép.
    Hỏi rõ cách đọc công tơ và thời điểm chốt chỉ số.
  </p>
</details>
```

Người dùng có thể kích hoạt `summary` bằng các cách tương tác mà trình duyệt hỗ trợ, thường gồm chuột, bàn phím và cảm ứng, **không cần tự gắn listener**.

```html
<details open>
  <summary>Những câu hỏi nên hỏi khi xem phòng</summary>
  <ul>
    <li>Thiết bị nào đã bao gồm trong tiền thuê?</li>
    <li>Phí quản lý và gửi xe có áp dụng không?</li>
  </ul>
</details>
```

Thuộc tính `open` làm phần nội dung bắt đầu ở trạng thái mở. Nhưng người dùng vẫn có thể đóng nó; vì thế **không nên đặt mọi khoản phí, tiền cọc hoặc điều khoản có tính quyết định chỉ trong `details`**, kể cả khi mở sẵn.

### `details` không thay thế điều hướng

Nếu muốn đưa người dùng tới trang điều khoản đầy đủ, dùng `a href`, không dùng `details` với hy vọng nó trở thành trang tài liệu khác. `details` phù hợp để tiết lộ **nội dung bổ sung ngay trên trang**.

### Hãy kiểm tra nhãn `summary`

Sai về mặt chất lượng thông tin:

```html
<details>
  <summary>Xem thêm</summary>
  <p>Mẹo kiểm tra công tơ điện...</p>
</details>
```

Rõ ràng hơn:

```html
<details>
  <summary>Giải thích cách kiểm tra công tơ điện</summary>
  <p>Đề nghị xác nhận chỉ số lúc bàn giao...</p>
</details>
```

Người dùng trình đọc màn hình hoặc chỉ nhìn một phần trang sẽ hiểu phần nào sắp được mở.

## 12. Xem trước bằng dialog, nhưng tài liệu thật phải còn đường truy cập

Một hộp thoại xem trước là tiện ích thường cần JavaScript. Nếu phần tử `dialog` không mở được, vẫn phải có **liên kết thật** tới thông tin cần đọc.

### HTML có đường cơ bản

```html
<p>
  Trước khi đặt cọc,
  <a href="/dieu-khoan-hoan-coc">
    đọc đầy đủ điều khoản hoàn cọc
  </a>.
</p>

<!-- Nút tùy chọn, ẩn cho tới khi JS đã gắn xử lý -->
<button id="mo-xem-truoc" type="button" hidden>
  Xem trước giải thích ngắn
</button>

<dialog id="xem-truoc" aria-labelledby="tieu-de-xem-truoc">
  <h2 id="tieu-de-xem-truoc">Giải thích ngắn về hoàn cọc</h2>
  <p>
    Các trường hợp khấu trừ và thời hạn hoàn cọc phải
    được đối chiếu với bản hợp đồng đầy đủ.
  </p>
  <form method="dialog">
    <button type="submit">Đóng phần xem trước</button>
  </form>
</dialog>
```

### JavaScript chỉ kích hoạt tiện ích khi có hỗ trợ

```js
const openButton = document.getElementById('mo-xem-truoc');
const dialog = document.getElementById('xem-truoc');

if (openButton &&
    dialog &&
    typeof dialog.showModal === 'function') {
  openButton.addEventListener('click', () => {
    if (!dialog.open) {
      dialog.showModal();
    }
  });

  // Bật nút sau khi xử lý sự kiện đã gắn thành công.
  openButton.hidden = false;
}
```

Nếu JavaScript không chạy:

- Nút xem trước vẫn ẩn.
- Dialog không mở, nhưng chỉ chứa **lời giải thích ngắn bổ sung**.
- **Liên kết điều khoản đầy đủ vẫn có mặt** và hoạt động nếu URL có trang đích thật.

Nếu JS chạy và dialog mở:

- Tiêu đề dialog cung cấp tên qua `aria-labelledby`.
- `form method="dialog"` có thể đóng hộp thoại mà không gửi request nghiệp vụ.
- Cần thử Tab, Shift+Tab, Escape, vị trí focus khi mở/đóng và tương tác với trình đọc màn hình.

**Đừng coi `dialog` là bản sao chắc chắn của trang điều khoản.** Trình duyệt/thiết bị có thể có sự khác biệt; tài liệu bắt buộc phải có đường xem chính thức, và hành vi focus cần được kiểm thử.

### `popover` cũng chỉ là tăng cường khi không thiết yếu

HTML có cơ chế popover khai báo trên những trình duyệt hỗ trợ, ví dụ dùng `popover` và `popovertarget`. Cơ chế này có thể không cần JavaScript tùy cách sử dụng, nhưng không nên là **nơi duy nhất chứa thông tin bắt buộc**. Nó cũng không mặc nhiên là dialog modal. Nếu mục tiêu chỉ là giải thích phụ, `details`, popover hoặc văn bản tĩnh đều có thể phù hợp tùy ngữ cảnh và mức hỗ trợ.

## 13. Tăng cường bằng JavaScript: chỉ chuyển trạng thái sau khi mã đã sẵn sàng

Một nguyên tắc quan trọng là **không trình bày một nút tương tác phụ khi chưa có xử lý phù hợp**.

Mẫu sai:

```html
<button id="nut-meo" type="button">Xem mẹo</button>

<div id="meo" hidden>
  <p>Kiểm tra thiết bị trước khi nhận phòng.</p>
</div>

<script src="/assets/js/meo.js"></script>
```

Nếu file `meo.js` lỗi, nút vẫn có vẻ có thể bấm nhưng không mở được nội dung.

Với **nội dung chỉ mang tính bổ sung**, có thể bắt đầu ở trạng thái đọc được và chỉ thu gọn sau khi xử lý đã gắn:

```html
<section aria-labelledby="tieu-de-meo">
  <h2 id="tieu-de-meo">Mẹo kiểm tra phòng</h2>

  <button
    id="dieu-khien-meo"
    type="button"
    aria-controls="noi-dung-meo"
    aria-expanded="true"
    hidden
  >
    Ẩn mẹo
  </button>

  <div id="noi-dung-meo">
    <p>
      Bạn có thể kiểm tra khóa cửa, nguồn nước và ổ cắm
      trước khi nhận phòng nếu được phép.
    </p>
  </div>
</section>
```

```js
const button = document.getElementById('dieu-khien-meo');
const panel = document.getElementById('noi-dung-meo');

if (button && panel) {
  button.addEventListener('click', () => {
    const isOpening = panel.hidden;

    panel.hidden = !isOpening;
    button.setAttribute('aria-expanded', String(isOpening));
    button.textContent = isOpening ? 'Ẩn mẹo' : 'Xem mẹo';
  });

  // Chỉ sau khi gắn listener mới chuyển nội dung phụ sang đóng.
  panel.hidden = true;
  button.setAttribute('aria-expanded', 'false');
  button.textContent = 'Xem mẹo';
  button.hidden = false;
}
```

Khi JS không chạy, nút không hiển thị và **mẹo vẫn có trong HTML đọc được**. Khi JS chạy, người dùng có thể đóng/mở. `aria-expanded` chỉ mô tả trạng thái, không tự thao tác với `hidden`.

### Giới hạn của mẫu

Nếu JavaScript lỗi **sau khi panel đã bị thu gọn**, người dùng có thể không mở lại được. Đó là lý do mẫu chỉ áp dụng cho **mẹo bổ sung**, không dùng làm cơ chế duy nhất hiển thị giá thuê, cọc, điều khoản hoặc trường nhập quan trọng.

Nếu nút đóng nằm **bên trong** panel, cần tránh ẩn panel khi focus vẫn ở bên trong. Trong mẫu này nút nằm **ngoài panel**, nên vấn đề focus đơn giản hơn.

### Phát hiện tính năng trước khi dùng

Trong script nâng cao, tránh giả định mọi API trình duyệt luôn tồn tại:

```js
const dialog = document.getElementById('xem-truoc');

if (dialog && typeof dialog.showModal === 'function') {
  // Có thể khởi tạo tiện ích dialog.
} else {
  // Giữ liên kết HTML cơ bản; không bật nút JS-only.
}
```

Kiểm tra hỗ trợ không thay thế thử nghiệm, nhưng giúp tránh phát sinh nút “giả hoạt động” trên môi trường không hỗ trợ.

## 14. Xử lý lỗi API: không thay trang chính bằng spinner vô thời hạn

Giả sử một trang có tiện ích kiểm tra lịch xem phòng đang trống.

Mẫu dễ hỏng:

```html
<div id="app">Đang tải...</div>
```

```js
// Nếu fetch lỗi mà không catch, cả trang có thể kẹt.
fetch('/api/phong/P201/lich')
  .then((response) => response.json())
  .then((data) => {
    document.getElementById('app').textContent =
      data.available ? 'Còn lịch' : 'Hết lịch';
  });
```

Ở đây:

- `app` chỉ có trạng thái chờ; nội dung chính chưa được HTML cung cấp.
- Không kiểm tra `response.ok`.
- Không xử lý lỗi JSON/schema hoặc mạng.
- Không có đường làm tiếp khi API thất bại.
- Nếu dữ liệu lịch đã cũ, “Còn lịch” có thể bị hiểu nhầm như xác nhận đặt chỗ.

### Thiết kế bền vững hơn

Giữ nội dung cốt lõi và form trong HTML, dùng API **chỉ cho kiểm tra bổ sung**:

```html
<section aria-labelledby="lich-xem-phong">
  <h2 id="lich-xem-phong">Lịch xem phòng</h2>

  <p>
    Thời gian cuối cùng cần được xác nhận bởi hệ thống.
    Bạn có thể gửi yêu cầu bằng biểu mẫu bên dưới.
  </p>

  <p id="thong-bao-lich" role="status">
    Lịch trực tuyến chưa được kiểm tra.
  </p>

  <button type="button" id="kiem-tra-lich" hidden>
    Kiểm tra lịch trực tuyến
  </button>
</section>
```

JS tăng cường (ví dụ giả định endpoint có thật và trả JSON):

```js
const checkButton = document.getElementById('kiem-tra-lich');
const message = document.getElementById('thong-bao-lich');

if (checkButton &&
    message &&
    typeof fetch === 'function' &&
    typeof AbortController === 'function') {

  checkButton.addEventListener('click', async () => {
    checkButton.disabled = true;
    message.textContent = 'Đang kiểm tra lịch xem phòng…';

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);

    try {
      const response = await fetch('/api/phong/P201/lich', {
        signal: controller.signal,
        headers: { Accept: 'application/json' }
      });

      if (!response.ok) {
        throw new Error('HTTP status khong thanh cong');
      }

      const data = await response.json();

      if (typeof data.available !== 'boolean') {
        throw new Error('Du lieu khong hop le');
      }

      message.textContent = data.available
        ? 'Hệ thống báo có thể còn lịch. Cần xác nhận khi gửi.'
        : 'Hiện không còn lịch trực tuyến.';
    } catch (error) {
      message.textContent =
        'Chưa kiểm tra được lịch. Hãy thử lại hoặc gửi ' +
        'yêu cầu để được xác nhận.';
    } finally {
      clearTimeout(timer);
      checkButton.disabled = false;
    }
  });

  // Chỉ hiện nút tăng cường khi đã có handler.
  checkButton.hidden = false;
}
```

Cần hiểu:

- Endpoint `/api/phong/P201/lich` và cấu trúc `{ "available": true }` chỉ là **giả định minh họa**; cần có backend thật nếu chạy.
- `AbortController` kết hợp timeout minh họa cách giới hạn chờ. Các môi trường thiếu API cần hướng thay thế hoặc bỏ tiện ích; **form cốt lõi vẫn hoạt động**.
- `role="status"` giúp công nghệ hỗ trợ nhận biết các cập nhật không khẩn cấp. Không cần gắn thêm `aria-live` trùng lặp nếu đã dùng role thích hợp.
- Khi API lỗi, thông báo **không khẳng định lịch còn chỗ hay đã giữ chỗ**.
- Tránh cập nhật trạng thái quá thường xuyên làm trình đọc màn hình thông báo liên tục.
- Tính năng này **không thay thế xác thực lịch tại lúc POST thực sự được lưu**.

### Không tự chuyển sang thành công khi vừa bắt đầu request

Một nút đổi từ “Gửi” sang “Đã gửi” ngay lúc gọi `fetch()` tạo thông tin sai. Cần phân biệt “đang gửi”, “đã được máy chủ xác nhận”, “bị từ chối” và “chưa xác định được vì mất phản hồi”.

## 15. Request đã gửi nhưng mất phản hồi: trạng thái không chắc chắn

Một tình huống cần xử lý trung thực:

```text
Người dùng nhấn Gửi yêu cầu
          │
          ▼
Trình duyệt gửi POST
          │
          ├── Server không nhận → Có thể chưa có yêu cầu
          │
          └── Server nhận và lưu
                    │
                    ▼
             Phản hồi bị mất trên mạng
                    │
                    ▼
  Client không biết chắc server đã lưu hay chưa
```

Vì vậy:

- “Mạng bị lỗi” **không tự chứng minh** request chưa tới máy chủ.
- “Đã nhấn nút Gửi” **không tự chứng minh** request được chấp nhận.
- Một lần thử lại có thể tạo request trùng nếu backend không quản lý idempotency.
- Trang cần phương án tra cứu, xác nhận qua tài khoản/email hoặc idempotency tùy nghiệp vụ.
- Máy chủ nên kiểm soát dữ liệu và phản hồi lỗi rõ ràng; không dựa vào JavaScript để ngăn tất cả request trùng.

Một trang HTML phản hồi an toàn khi trạng thái chưa xác định:

```html
<main>
  <h1>Chưa xác nhận được kết quả gửi yêu cầu</h1>
  <p>
    Kết nối bị gián đoạn nên chúng tôi chưa xác nhận được
    trạng thái. Vui lòng kiểm tra các yêu cầu đã gửi
    trước khi tạo yêu cầu mới.
  </p>
  <p>
    <a href="/yeu-cau-cua-toi">Kiểm tra trạng thái yêu cầu</a>
  </p>
  <p>
    <a href="/tim-phong">Quay lại danh sách phòng</a>
  </p>
</main>
```

Các URL trong mẫu là ví dụ. Một đường “Yêu cầu của tôi” phải tồn tại thật và được bảo vệ quyền truy cập phù hợp, không làm lộ dữ liệu người khác. Website công khai không có tài khoản có thể dùng cơ chế xác nhận khác.

## 16. JavaScript can thiệp vào form: cần giữ đường gửi gốc

Một số ứng dụng muốn gửi form bằng `fetch()` để hiện phản hồi ngay trên trang. Nếu chọn cách này, cần đặc biệt cẩn trọng với `preventDefault()`.

```js
form.addEventListener('submit', (event) => {
  event.preventDefault();

  // Nếu bên dưới có lỗi và không có fallback,
  // cơ chế gửi HTML mặc định đã bị chặn.
  guiBangFetch();
});
```

Sau `preventDefault()`, bạn đã nói với trình duyệt **không thực hiện thao tác submit gốc**. Nếu `guiBangFetch()` lỗi hoặc API chặn, người dùng có thể không có cách gửi.

### Chiến lược đơn giản và bền vững cho chức năng quan trọng

**Không cần chặn submit gốc** chỉ để thêm kiểm tra sớm hoặc hiển thị lời nhắc.

```html
<form action="/yeu-cau-xem-phong" method="post">
  <label for="email-lien-he">Email liên hệ</label>
  <input
    id="email-lien-he"
    name="email"
    type="email"
    required
  >

  <p id="goi-y-email">
    Chúng tôi sẽ dùng email để liên hệ xác nhận lịch.
  </p>

  <button type="submit">Gửi yêu cầu xem phòng</button>
</form>
```

Bạn có thể bổ sung mã kiểm tra **không cản cơ chế submit gốc** và để máy chủ trả trang thành công/lỗi. Nếu thiết kế yêu cầu AJAX thật sự, cần xử lý đầy đủ các nhánh thành công, HTTP lỗi, lỗi mạng, timeout, gửi trùng, thông báo tiếp cận được và đường gửi dự phòng. Đừng thêm AJAX chỉ để chứng minh “có dùng JavaScript”.

### Không dùng nút `type="button"` cho gửi form cốt lõi

```html
<!-- Không có submit HTML khi script tắt -->
<button type="button" onclick="guiBangAjax()">Gửi</button>
```

Nút phù hợp:

```html
<button type="submit">Gửi yêu cầu</button>
```

Cũng nên khai báo rõ `type="button"` cho những nút **không gửi form**, chẳng hạn nút xem trước điều khoản nằm trong form, vì `button` bên trong form mặc định có thể là nút submit trong nhiều trường hợp.

## 17. Accessibility: script không được làm mất tên và điểm focus

Một trang còn hoạt động về HTTP nhưng vẫn có thể khó dùng bằng bàn phím hoặc trình đọc màn hình nếu JavaScript thay đổi DOM thiếu kiểm soát.

### Thay văn bản đúng mục tiêu, tránh xóa cả nút

```html
<section>
  <h2>Kết quả đăng ký</h2>
  <p id="thong-bao">Chưa gửi yêu cầu.</p>
  <button id="thu-lai" type="button">Kiểm tra lại trạng thái</button>
</section>
```

Nếu script thay `textContent` của **cả `section`**, nó sẽ xóa luôn nút `thu-lai`, làm mất phần tử đang có thể nhận focus:

```js
// Không nên nếu muốn giữ cấu trúc và nút bên trong.
const section = document.querySelector('section');
section.textContent = 'Đang kiểm tra...';
```

Tốt hơn cập nhật đúng vùng trạng thái:

```js
const message = document.getElementById('thong-bao');
if (message) {
  message.textContent = 'Đang kiểm tra trạng thái...';
}
```

Khi kết quả cập nhật không khẩn cấp, có thể dùng `role="status"` trên vùng riêng:

```html
<p id="thong-bao" role="status">Chưa kiểm tra trạng thái.</p>
```

Không gắn `role="alert"` cho toàn bộ trang hoặc mọi cập nhật phím gõ; các thông báo liên tục có thể gây nhiễu.

### Nhãn và tên điều khiển

Đúng:

```html
<label for="email">Email liên hệ</label>
<input id="email" name="email" type="email">

<button type="submit">Gửi yêu cầu xem phòng</button>
```

Không nên:

```html
<input name="email" placeholder="Email">

<div onclick="guiForm()" class="nut">
  Gửi
</div>
```

`placeholder` không thay thế nhãn, còn `div` không trở thành nút đúng ngữ nghĩa chỉ vì CSS vẽ viền và gắn `onclick`.

### Đừng phụ thuộc chỉ vào hiệu ứng hover

```css
/* Không nên để thông tin bắt buộc chỉ hiện khi rê chuột */
.chi-phi-chi-tiet {
  display: none;
}

.the-phong:hover .chi-phi-chi-tiet {
  display: block;
}
```

Người dùng cảm ứng và bàn phím có thể không kích hoạt cùng trạng thái rê chuột. Nếu đây là **tiền cọc, phí hoặc điều kiện bắt buộc**, hiển thị trực tiếp trong HTML.

### Focus khi đổi màn hình bằng JavaScript

Nếu ứng dụng thay toàn bộ nội dung trong `main` mà không tải trang mới, người dùng công nghệ hỗ trợ có thể không biết chủ đề đã đổi. Tùy ngữ cảnh, cần cập nhật `document.title`, heading mới và **chuyển focus một cách có chủ đích** sau một thao tác điều hướng thật sự.

```html
<main>
  <h1 id="tieu-de-man-hinh" tabindex="-1">
    Kết quả tìm phòng
  </h1>
</main>
```

```js
// Minh họa sau khi điều hướng trong SPA thực sự hoàn tất.
document.title = 'Kết quả tìm phòng';
const heading = document.getElementById('tieu-de-man-hinh');
if (heading) heading.focus();
```

Không tự chuyển focus sau **mỗi ký tự nhập** hoặc một cập nhật phụ. Không xóa nút đang được focus rồi bỏ mặc người dùng. Với điều hướng bằng `a href` truyền thống, trình duyệt có cơ chế tải trang sẵn; không phải viết một router mới để có thể đến trang khác.

## 18. Các dạng tài nguyên khác cũng cần HTML thay thế

Bài tập trung vào script, nhưng “nội dung và thao tác cơ bản không phụ thuộc hoàn toàn vào script” còn liên quan tới những tài nguyên được script quản lý.

### Ảnh phòng

```html
<figure>
  <img
    src="/media/phong-P201.jpg"
    width="960"
    height="640"
    alt="Góc phòng P201 có giường, bàn và cửa sổ"
  >
  <figcaption>Ảnh minh họa phòng P201.</figcaption>
</figure>

<p>Giá thuê: 5.000.000 đồng/tháng.</p>
<p>Tiền cọc: 5.000.000 đồng.</p>
```

Nếu ảnh lỗi, `alt` truyền đạt ý nghĩa hình, còn **giá/cọc vẫn là văn bản**. Nếu ảnh chỉ mang tính trang trí, có thể dùng `alt=""` theo ngữ cảnh; không đưa bảng giá duy nhất vào ảnh.

### Video hướng dẫn

```html
<section aria-labelledby="huong-dan-xem">
  <h2 id="huong-dan-xem">Hướng dẫn xem phòng</h2>

  <video controls width="640">
    <source src="/media/huong-dan.mp4" type="video/mp4">
    <track
      kind="captions"
      src="/media/huong-dan.vi.vtt"
      srclang="vi"
      label="Phụ đề tiếng Việt"
      default
    >
    Trình duyệt không hỗ trợ phần tử video.
  </video>

  <p>
    <a href="/huong-dan/xem-phong-bang-chu">
      Đọc hướng dẫn xem phòng bằng văn bản
    </a>
  </p>
</section>
```

**Đặt liên kết bản chữ ngoài `video`.** Nội dung fallback bên trong phần tử media không bảo đảm được hiển thị khi file video lỗi mạng trong một trình duyệt vốn có hỗ trợ phần tử video.

### Bản đồ nhúng

Nếu trang nhúng bản đồ bằng iframe hoặc widget JavaScript, nên có **địa chỉ bằng văn bản** và liên kết thật tới thông tin vị trí/hướng dẫn, không đặt địa chỉ duy nhất trong bản đồ. `iframe title` chỉ nêu mục đích khung, không thay thế nội dung bên trong.

## 19. Ví dụ hoàn chỉnh: trang phòng thuê HTML-first với tiện ích JS tùy chọn

Ví dụ sau có hai phần mã: tài liệu HTML và một tệp JavaScript tăng cường. Mục tiêu là **HTML tự cung cấp đường đọc/điều hướng/gửi form**; JS chỉ bật nút xem trước giải thích điều khoản.

Thông tin giá là **dữ liệu giả định để học**. Các URL như `/tim-phong`, `/dieu-khoan`, `/yeu-cau-xem-phong` và `/assets/js/tang-cuong.js` chỉ hoạt động nếu bạn phục vụ những tài nguyên đó thật sự. Ví dụ không tạo backend.

### Cấu trúc tệp minh họa

```text
website/
├── index.html
└── assets/
    └── js/
        └── tang-cuong.js
```

Đây là cấu trúc để người học **tự tạo khi thực hành**, không phải các tệp bổ sung được tạo bởi bài Knowledge.

### Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P201 — Chi phí và xem phòng</title>

    <style>
      * {
        box-sizing: border-box;
      }

      body {
        max-width: 52rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.55 system-ui, sans-serif;
      }

      .skip-link {
        position: absolute;
        inset-block-start: 0.5rem;
        inset-inline-start: 0.5rem;
        transform: translateY(-200%);
        padding: 0.65rem 1rem;
        background: #fff;
        color: #111;
        border: 2px solid currentColor;
      }

      .skip-link:focus {
        transform: translateY(0);
        z-index: 100;
      }

      :focus-visible {
        outline: 3px solid #145d87;
        outline-offset: 3px;
      }

      section {
        margin-block: 1.5rem;
      }

      dl {
        display: grid;
        grid-template-columns: minmax(8rem, 1fr) 2fr;
        gap: 0.5rem 1rem;
      }

      dt {
        font-weight: 700;
      }

      dd {
        margin: 0;
      }

      .truong {
        margin-block: 1rem;
      }

      label,
      input {
        display: block;
      }

      input,
      button {
        font: inherit;
        max-width: 100%;
      }

      input {
        padding: 0.5rem;
      }

      dialog {
        max-width: min(32rem, calc(100vw - 2rem));
      }

      @media (max-width: 36rem) {
        dl {
          display: block;
        }

        dd {
          margin-block-end: 0.8rem;
        }
      }
    </style>

    <script src="assets/js/tang-cuong.js" defer></script>
  </head>

  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng, đến nội dung chính
    </a>

    <header>
      <p><strong>Ứng dụng tìm phòng — ví dụ HTML</strong></p>

      <nav aria-label="Chính">
        <a href="/tim-phong">Tìm phòng</a>
        <a href="/huong-dan-thue">Hướng dẫn thuê</a>
        <a href="/dieu-khoan">Điều khoản</a>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h1>Phòng P201 — Thông tin thuê</h1>

      <p>
        Các mức phí chỉ để minh họa;
        hãy xác nhận dữ liệu thật trước khi quyết định.
      </p>

      <form action="/tim-phong" method="get" role="search">
        <label for="tu-khoa">Tìm phòng theo từ khóa</label>
        <input
          id="tu-khoa"
          name="q"
          type="search"
        >
        <button type="submit">Tìm phòng</button>
      </form>

      <section aria-labelledby="tieu-de-chi-phi">
        <h2 id="tieu-de-chi-phi">Chi phí cần biết</h2>

        <dl>
          <dt>Tiền thuê</dt>
          <dd>5.000.000 đồng/tháng</dd>

          <dt>Tiền cọc</dt>
          <dd>5.000.000 đồng</dd>

          <dt>Điện và nước</dt>
          <dd>Tính riêng; cần xác nhận đơn giá</dd>
        </dl>
      </section>

      <section aria-labelledby="tieu-de-dieu-khoan">
        <h2 id="tieu-de-dieu-khoan">Điều khoản thuê</h2>

        <p>
          Cần đọc thời hạn thông báo trước, điều kiện khấu trừ
          và hoàn cọc trong hợp đồng.
          <a href="/dieu-khoan">
            Đọc điều khoản thuê đầy đủ
          </a>.
        </p>

        <!-- Tính năng JS phụ, ẩn cho tới khi hoạt động. -->
        <button
          id="mo-xem-truoc"
          type="button"
          hidden
        >
          Xem trước giải thích ngắn
        </button>

        <dialog
          id="xem-truoc"
          aria-labelledby="tieu-de-xem-truoc"
        >
          <h3 id="tieu-de-xem-truoc">
            Giải thích bổ sung về hoàn cọc
          </h3>

          <p>
            Xem kỹ thời hạn và điều kiện khấu trừ;
            nội dung đầy đủ ở trang điều khoản.
          </p>

          <form method="dialog">
            <button type="submit">Đóng xem trước</button>
          </form>
        </dialog>

        <details>
          <summary>Mẹo đối chiếu điều khoản trước khi ký</summary>
          <p>
            Ghi lại các khoản phí và yêu cầu bản hợp đồng
            để kiểm tra bằng văn bản trước khi thanh toán.
          </p>
        </details>
      </section>

      <section aria-labelledby="tieu-de-dang-ky">
        <h2 id="tieu-de-dang-ky">Đăng ký xem phòng</h2>

        <p>
          Gửi yêu cầu không đồng nghĩa đã giữ chỗ hoặc
          đã thanh toán tiền cọc. Hệ thống cần xác nhận lại.
        </p>

        <form action="/yeu-cau-xem-phong" method="post">
          <!-- Máy chủ thật cần kiểm tra dữ liệu và CSRF phù hợp. -->

          <input type="hidden" name="phong_id" value="P201">

          <div class="truong">
            <label for="ho-ten">Họ tên (bắt buộc)</label>
            <input
              id="ho-ten"
              name="ho_ten"
              type="text"
              autocomplete="name"
              required
            >
          </div>

          <div class="truong">
            <label for="email">Email liên hệ (bắt buộc)</label>
            <input
              id="email"
              name="email"
              type="email"
              autocomplete="email"
              required
            >
          </div>

          <button type="submit">
            Gửi yêu cầu xem phòng P201
          </button>
        </form>
      </section>
    </main>

    <footer>
      <p>Ví dụ học HTML và tăng cường bằng JavaScript.</p>
    </footer>

    <noscript>
      <p>
        Xem trước điều khoản cần JavaScript. Liên kết điều khoản
        và biểu mẫu HTML vẫn có thể sử dụng.
      </p>
    </noscript>
  </body>
</html>
```

### Tệp `assets/js/tang-cuong.js`

```js
// Script cổ điển bên ngoài được nạp bằng defer.
// Mục tiêu duy nhất: bật tiện ích xem trước không thiết yếu.

const openButton = document.getElementById('mo-xem-truoc');
const previewDialog = document.getElementById('xem-truoc');

if (openButton &&
    previewDialog &&
    typeof previewDialog.showModal === 'function') {

  openButton.addEventListener('click', () => {
    if (!previewDialog.open) {
      previewDialog.showModal();
    }
  });

  // Chỉ hiện nút khi đã gắn handler.
  openButton.hidden = false;
}
```

### Hoạt động trong từng tình huống

| Điều kiện | Người dùng làm được gì? |
| --- | --- |
| **HTML, CSS, JS đều hoạt động** | Đọc phí, điều khoản, gửi form, tìm kiếm; có thêm nút xem trước. |
| **JavaScript bị tắt** | Giá/cọc vẫn hiện; link điều khoản và form vẫn có; nút xem trước ẩn; `details` vẫn có tương tác gốc nếu được hỗ trợ. |
| **File `tang-cuong.js` trả 404** | Gần giống khi JS tắt; không xuất hiện nút JS-only bất động. `noscript` không nhất thiết hiện. |
| **Script chạy nhưng thiếu `showModal()`** | Nút xem trước không được mở; đường link điều khoản vẫn độc lập. |
| **CSS không được áp dụng** | Mất bố cục trang trí nhưng heading, liên kết, giá, form và nhãn vẫn đọc được. |
| **Mạng chậm** | Nội dung HTML chính đã có; không cần chờ tiện ích JS để hiểu phí, điều khoản. |
| **Endpoint tìm kiếm lỗi** | Trình duyệt đã có thể gửi request nhưng server phải cung cấp trang lỗi/đường thử lại; không thể tự tạo kết quả từ HTML. |
| **Endpoint POST lỗi hoặc mất phản hồi** | Không được mặc nhiên báo gửi thành công; backend cần kết quả rõ và đường kiểm tra trạng thái phù hợp. |

### Tại sao trang này là progressive enhancement?

1. **Dữ liệu quyết định nằm ngoài dialog.** Nếu dialog không mở, giá thuê, cọc và đường xem điều khoản vẫn có.
2. **Cả hai form đều có đường xử lý HTML.** Tìm kiếm dùng GET, yêu cầu xem phòng dùng POST.
3. **Nút xem trước bị ẩn ban đầu** và chỉ xuất hiện sau khi script kiểm tra hỗ trợ, gắn listener.
4. **Không dùng JS để vẽ toàn bộ trang.** Không có `div id="app"` rỗng chờ dựng giao diện.
5. **Không dùng `onclick` trên `span`.** Mọi điều hướng đều là link thật.
6. **Có nhãn rõ cho trường form**, tiêu đề và landmark để người dùng trình đọc màn hình điều hướng.
7. **Tiện ích bị lỗi chỉ làm mất tiện ích**, không làm mất hành động cơ bản.

### Giới hạn thực tế cần nói rõ

- Các URL `/tim-phong`, `/huong-dan-thue`, `/dieu-khoan`, `/yeu-cau-xem-phong` đều **chưa được cung cấp bởi mã minh họa**. Khi chạy bằng file cục bộ, form và link có thể không tới được endpoint; phải có máy chủ phục vụ những trang đó.
- Mẫu form POST không có CSRF token thật vì token cần được backend tạo và kiểm tra. Không sao chép nguyên mẫu này vào hệ thống có session cookie mà bỏ qua bảo vệ.
- Tính năng dialog là **bổ sung**. Sản phẩm thật nên kiểm tra quản lý focus, thao tác đóng, thiết bị cảm ứng và trình đọc màn hình.
- HTML chứa dữ liệu giá giả định. Một trang sản phẩm thật cần lấy dữ liệu có thẩm quyền và xử lý trường hợp giá được cập nhật.
- Nếu hệ thống cần xác nhận lịch, một yêu cầu xem phòng không có nghĩa **lịch đã được đặt thành công**; phải dựa trên trạng thái do server xác nhận.

## 20. Kiểm thử chủ động khi script bị lỗi

Chỉ thử trang khi script chạy thành công sẽ bỏ sót các lỗi đúng với mục tiêu bài.

### Ma trận kiểm thử

| Ca thử | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Tắt scripting | Tắt JavaScript trong trình duyệt và tải lại | Chi phí, điều khoản, form, link và heading vẫn dùng được. |
| Chặn tệp JS | Chặn `assets/js/tang-cuong.js` bằng DevTools | Nút JS-only không hiện; link điều khoản vẫn hoạt động; không có vùng thiết yếu bị ẩn. |
| Giả lập lỗi runtime | Dùng bản thử nghiệm có lỗi JS có kiểm soát | HTML gốc không biến mất; không có trạng thái thành công giả. |
| Giả lập mạng chậm | Network throttling, tải lại | Có thể đọc nội dung chính trước khi tiện ích tải xong hoặc thất bại. |
| Tắt CSS | Chặn stylesheet hoặc vô hiệu style tùy biến | Cấu trúc heading, nhãn, link và form vẫn có nghĩa. |
| Chặn API dữ liệu phụ | Trả lỗi 500/timeout khi kiểm tra lịch | Có thông báo chưa kiểm tra được, không kẹt “Đang tải”. |
| Form tìm kiếm không JS | Điền từ khóa và submit | Trình duyệt gửi GET với `q` tới endpoint thật. |
| Form POST không JS | Điền họ tên/email và submit | Trình duyệt gửi POST; kết quả phụ thuộc server, không bị `type=button` cản. |
| Trường sai | Bỏ trống họ tên, email sai | Trình duyệt hỗ trợ kiểm tra; server cũng từ chối dữ liệu sai. |
| Đường dẫn bị sai | Mở `/dieu-khoan` khi server chưa có | Có trạng thái lỗi/404 rõ; không coi `href` một mình là đủ. |
| Bàn phím | Tab, Shift+Tab, Enter, Space | Skip link, links, forms, `summary` và dialog tùy chọn có đường thao tác phù hợp. |
| Trình đọc màn hình | Duyệt landmark, heading, links và nhãn | Nội dung cơ bản có tên rõ, không bị khóa sau nút không hoạt động. |
| Zoom/màn hình hẹp | Phóng to và thử điện thoại | Nội dung không bị cắt không thể truy cập; focus có thể nhìn thấy. |
| Mạng mất sau POST | Gửi rồi ngắt kết nối trong môi trường thử nghiệm | Không tự tuyên bố server đã lưu/chưa lưu; có quy trình kiểm tra. |

### Quy trình kiểm thử nhanh với DevTools

1. **Đọc HTML ban đầu.** Mở View Page Source và xác nhận `h1`, giá thuê, tiền cọc, link, form có trong HTML. Sau đó kiểm tra chúng **thực sự hiển thị** trong trang, không chỉ nằm trong `hidden`.
2. **Tắt JavaScript.** Tải lại hoàn toàn, thử mở link điều khoản và gửi các form trong môi trường có backend thử nghiệm.
3. **Chặn đúng file script.** Trong Network, chặn request `assets/js/tang-cuong.js`. Đây là trường hợp **khác tắt JS**: `noscript` không tự thành fallback.
4. **Kiểm tra Console.** Nếu script có lỗi cú pháp/runtime, xem phần nào đã được khởi tạo và đảm bảo các hành động HTML gốc không bị chặn.
5. **Giả lập mạng chậm.** Quan sát trang trước/sau khi script sẵn sàng. Không nên xuất hiện một nút xem trước có vẻ bấm được nhưng vô tác dụng trước khi listener gắn.
6. **Thử bàn phím.** Nhấn Tab đầu tiên tới skip link; thử tới `main`, các link, form và nút submit. Kiểm tra focus khi dialog mở/đóng.
7. **Thử màn hình nhỏ và chữ lớn.** Không dùng CSS/JS để đảo thứ tự thao tác khác xa thứ tự đọc.
8. **Kiểm tra backend.** GET phải trả kết quả tìm kiếm, POST phải kiểm tra dữ liệu và trả phản hồi thật. Không giả định form thành công chỉ vì sự kiện submit đã chạy.

### Kiểm tra trạng thái UI trong Console

Trên ví dụ hoàn chỉnh:

```js
const opener = document.getElementById('mo-xem-truoc');
const link = document.querySelector('a[href="/dieu-khoan"]');
const form = document.querySelector(
  'form[action="/yeu-cau-xem-phong"]'
);

console.log({
  xemTruocDangAn: opener ? opener.hidden : null,
  coLinkDieuKhoan: Boolean(link),
  coFormPOST: Boolean(form && form.method.toLowerCase() === 'post')
});
```

Mã này chỉ quan sát **DOM hiện tại**. Nó không chứng minh endpoint tồn tại, không chứng minh bàn phím/reader hoạt động và không kiểm tra logic máy chủ. Đừng dùng một bảng log hoặc công cụ tự động làm kết luận duy nhất về khả năng tiếp cận.

### Kiểm thử từ góc nhìn người dùng

Hãy thử yêu cầu một người chỉ dùng bàn phím trả lời:

- “Tiền cọc của phòng này là bao nhiêu?”
- “Bạn có thể tới trang điều khoản mà không cần nhấn nút xem trước không?”
- “Nếu JavaScript không tải, bạn vẫn tìm phòng được không?”
- “Nút Gửi có thật sự gửi yêu cầu hay chỉ thay một dòng chữ?”
- “Nếu mạng lỗi sau khi nhấn Gửi, giao diện có khiến bạn tin nhầm rằng hệ thống đã ghi nhận không?”

Nếu câu trả lời phụ thuộc vào “mở DevTools xem DOM” hoặc “bật JavaScript thì sẽ thấy”, thiết kế phần cốt lõi cần được xem lại.

## 21. Các lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao gây vấn đề? | Cách sửa |
| --- | --- | --- |
| Toàn bộ trang là `<div id="app"></div>` rỗng chờ JS. | Script lỗi thì không có nội dung chính. | Kết xuất nội dung/đường thao tác cốt lõi trong HTML ban đầu. |
| Giá/cọc chỉ xuất hiện khi JS mở panel. | Người dùng mất thông tin quyết định khi script lỗi. | Hiển thị phí chính trong `p`, `dl` hoặc bảng HTML. |
| Dùng `span onclick` để chuyển trang. | Không có hành vi link gốc. | Dùng `a href` thật. |
| Dùng `href="#"` thay trang điều khoản. | Không dẫn tới nội dung cần đọc. | Dùng URL/fragment có đích thực và hiện hữu. |
| Không có `action`/`method` cho form gửi yêu cầu. | Không có đường xử lý nghiệp vụ rõ. | Khai báo endpoint/phương thức phù hợp. |
| Nút gửi là `type="button"` gọi `fetch()`. | JS lỗi thì form không submit. | Dùng `type="submit"` và HTTP xử lý ở server. |
| Dùng `placeholder` thay `label`. | Tên trường dễ thiếu và khó tiếp cận. | Dùng `label for`/`id` rõ ràng. |
| Mọi tương tác đều gọi `preventDefault()`. | Chặn hành vi link/form gốc mà không có fallback. | Chỉ chặn khi thật sự xử lý toàn bộ luồng và có phương án lỗi. |
| Hiển thị nút JS-only trước khi gắn listener. | Nút nhìn hoạt động nhưng nhấn không có tác dụng. | Ẩn mặc định, hiện sau khi khởi tạo thành công. |
| Ẩn toàn bộ vùng chính bằng `hidden`/`display:none`. | Script hoặc CSS lỗi làm mất dữ liệu. | Giữ nội dung thiết yếu luôn đọc được. |
| Đặt điều khoản chỉ trong `dialog`. | Dialog không mở nếu script lỗi. | Có liên kết tới điều khoản đầy đủ ngoài dialog. |
| Cho rằng `details open` đảm bảo điều kiện đã được đọc. | Người dùng có thể đóng hoặc bỏ qua. | Giữ dữ kiện thiết yếu ngoài nội dung thu gọn. |
| Cho rằng `noscript` bắt mọi lỗi JS. | JS bật nhưng 404/runtime lỗi vẫn không kích hoạt fallback đó. | Nội dung/đường chính là HTML bình thường. |
| Dùng `async` cho mã cần DOM cuối trang mà không kiểm tra. | Script có thể chạy quá sớm. | Dùng `defer`/khởi tạo phù hợp, kiểm tra tồn tại. |
| Cho rằng `DOMContentLoaded` nghĩa là mọi API đã tải. | API bên ngoài có thể vẫn lỗi hoặc chưa phản hồi. | Quản lý trạng thái dữ liệu bất đồng bộ riêng. |
| Một spinner thay toàn bộ `main` và kẹt mãi. | Người dùng không có đường đi tiếp. | Giữ nội dung cốt lõi, thêm lỗi/timeout và thử lại hợp lệ. |
| Báo “Đã gửi” ngay sau khi nhấn nút. | Không có bằng chứng server đã nhận/lưu. | Chờ phản hồi thực, xử lý trạng thái không chắc chắn. |
| Dùng `role="alert"` cho mọi thay đổi nhỏ. | Có thể làm công nghệ hỗ trợ phát thông báo liên tục. | Dùng vùng `role="status"` hợp lý, ít cập nhật. |
| Script thay `textContent` cả container chứa nút. | Xóa điều khiển và có thể làm mất focus. | Cập nhật đúng vùng trạng thái/văn bản. |
| Dùng CSS `cursor: pointer` để giả nút. | CSS không tạo ngữ nghĩa/keyboard activation. | Dùng `button`/`a` đúng mục đích. |
| Chỉ thử khi JS, CSS và API đều chạy. | Bỏ qua chính các trường hợp hỏng. | Tắt/chặn từng tài nguyên và kiểm thử tác vụ. |
| Tin kiểm tra native form là bảo mật. | Request không qua browser có thể bỏ qua. | Backend kiểm tra và kiểm soát nghiệp vụ. |
| Dùng POST cho tìm kiếm chỉ đọc rồi chỉ trả kết quả bằng AJAX. | URL khó bookmark/refresh, JS trở thành phụ thuộc không cần. | Ưu tiên GET + trang kết quả HTML khi phù hợp. |

## 22. Bài thực hành: sửa một trang phòng chỉ hoạt động khi JavaScript chạy

### Đề bài

Trang thuê **phòng P305 giả định** có các thông tin:

- Giá thuê tham khảo: **6.000.000 đồng/tháng**.
- Tiền cọc tham khảo: **6.000.000 đồng**.
- Điện, nước tính riêng; cần xác nhận đơn giá.
- Điều khoản hoàn cọc đầy đủ tại URL minh họa `/dieu-khoan-hoan-coc`.
- Tìm kiếm phòng bằng từ khóa: endpoint GET `/tim-phong`, trường `q`.
- Form đăng ký xem phòng: họ tên và email bắt buộc, POST đến `/yeu-cau-xem-phong`.
- Mẹo kiểm tra thiết bị là **nội dung bổ sung**, có thể dùng `details`.
- Tiện ích “Xem trước giải thích điều khoản” là **không bắt buộc**; có thể dùng JavaScript nếu được bật sau khi xử lý sẵn sàng.
- Khi JavaScript hoặc API gặp lỗi, trang **không được khẳng định** lịch đã được giữ chỗ.

Mã ban đầu có vấn đề:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Phòng P305</title>
    <script src="/js/app.js"></script>
  </head>

  <body>
    <div id="root">Đang tải thông tin phòng...</div>

    <span onclick="timPhong()">Tìm phòng</span>

    <button type="button" onclick="moPhi()">Xem phí</button>
    <div id="chi-phi" hidden>
      <p>Giá thuê: 6.000.000 đồng/tháng</p>
      <p>Tiền cọc: 6.000.000 đồng</p>
      <p>Điện, nước tính riêng</p>
    </div>

    <a href="#" onclick="moDieuKhoan()">
      Điều khoản hoàn cọc
    </a>

    <form id="dang-ky">
      <input name="ho_ten" placeholder="Họ tên">
      <input name="email" placeholder="Email">
      <button type="button" onclick="guiAjax()">Gửi</button>
    </form>

    <p id="ket-qua" style="color: green">Đã đặt lịch thành công</p>
  </body>
</html>
```

### Yêu cầu

1. Chỉ ra ít nhất **tám lỗi** về HTML, khả năng tiếp cận, phương án không JS và phản hồi từ máy chủ.
2. Đưa **giá thuê, cọc và điện/nước** ra HTML hiển thị ngay từ đầu.
3. Dùng `main`, `h1`, `h2` và các phần tử thích hợp để nhóm thông tin.
4. Sửa tìm kiếm thành `form action="/tim-phong" method="get"` với `label`, trường `name="q"` và nút submit.
5. Sửa liên kết điều khoản thành `a href="/dieu-khoan-hoan-coc"`.
6. Sửa form liên hệ thành POST HTML với `label`/`id`, `required`, `type="email"` và nút submit thật.
7. Đưa mẹo phụ vào `details`/`summary`, không giấu thông tin quan trọng.
8. Nếu viết JS xem trước, chỉ hiện nút sau khi đã gắn listener; phải giữ link điều khoản đầy đủ.
9. Giải thích trạng thái người dùng thấy khi JS tắt, file JS trả 404, CSS lỗi và khi POST bị mất phản hồi.
10. Nêu tối thiểu ba kiểm tra mà backend phải thực hiện trước khi xác nhận yêu cầu.

### Đáp án gợi ý: HTML nền

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P305 — Chi phí và đăng ký xem phòng</title>
  </head>

  <body>
    <main>
      <h1>Phòng P305 — Thông tin thuê</h1>
      <p>
        Các giá trị sau chỉ để minh họa, không phải báo giá thật.
      </p>

      <section aria-labelledby="tieu-de-tim-kiem">
        <h2 id="tieu-de-tim-kiem">Tìm phòng khác</h2>

        <form action="/tim-phong" method="get" role="search">
          <label for="q">Từ khóa tìm phòng</label>
          <input id="q" name="q" type="search">
          <button type="submit">Tìm phòng</button>
        </form>
      </section>

      <section aria-labelledby="tieu-de-chi-phi">
        <h2 id="tieu-de-chi-phi">Chi phí cần biết</h2>

        <dl>
          <dt>Tiền thuê</dt>
          <dd>6.000.000 đồng/tháng</dd>

          <dt>Tiền cọc</dt>
          <dd>6.000.000 đồng</dd>

          <dt>Điện và nước</dt>
          <dd>Tính riêng; cần xác nhận đơn giá</dd>
        </dl>
      </section>

      <section aria-labelledby="tieu-de-dieu-khoan">
        <h2 id="tieu-de-dieu-khoan">Điều khoản và lưu ý</h2>

        <p>
          Hãy đọc toàn bộ điều kiện hoàn cọc
          trước khi quyết định thuê.
          <a href="/dieu-khoan-hoan-coc">
            Đọc điều khoản hoàn cọc đầy đủ
          </a>.
        </p>

        <details>
          <summary>Mẹo kiểm tra phòng trước khi nhận</summary>
          <p>
            Thử khóa cửa, nguồn điện và nước khi được phép.
            Ghi nhận hiện trạng để đối chiếu lúc bàn giao.
          </p>
        </details>
      </section>

      <section aria-labelledby="tieu-de-dang-ky">
        <h2 id="tieu-de-dang-ky">Đăng ký xem phòng</h2>
        <p>
          Gửi yêu cầu không đồng nghĩa lịch đã được giữ chỗ;
          hệ thống cần phản hồi xác nhận.
        </p>

        <form action="/yeu-cau-xem-phong" method="post">
          <input type="hidden" name="phong_id" value="P305">

          <p>
            <label for="ho-ten">Họ tên (bắt buộc)</label>
            <input
              id="ho-ten"
              name="ho_ten"
              type="text"
              autocomplete="name"
              required
            >
          </p>

          <p>
            <label for="email">Email (bắt buộc)</label>
            <input
              id="email"
              name="email"
              type="email"
              autocomplete="email"
              required
            >
          </p>

          <button type="submit">Gửi yêu cầu xem phòng P305</button>
        </form>
      </section>
    </main>
  </body>
</html>
```

### Vì sao đây là phần nền thích hợp?

- Dữ liệu quyết định **không ẩn** và không cần `moPhi()`.
- Tìm kiếm dùng GET thông thường, có thể bookmark/chia sẻ URL khi server cung cấp trang kết quả.
- Liên kết điều khoản có URL thật, không phụ thuộc `moDieuKhoan()`.
- Form POST có nhãn và nút submit; không phụ thuộc `guiAjax()`.
- Mẹo bổ sung sử dụng `details` có ngữ nghĩa, không phải điều kiện quyết định.
- Không tự có dòng “Đã đặt lịch thành công” trước khi backend xác nhận.
- HTML có thể đọc được khi CSS bị vô hiệu hóa và khi JavaScript tải thất bại.

### Nếu muốn tăng cường xem trước điều khoản

Có thể thêm sau đoạn liên kết điều khoản:

```html
<button id="xem-truoc" type="button" hidden>
  Xem trước giải thích ngắn
</button>

<dialog id="hop-xem-truoc" aria-labelledby="tieu-de-xem-truoc">
  <h3 id="tieu-de-xem-truoc">Giải thích về hoàn cọc</h3>
  <p>Thông tin đầy đủ vẫn ở trang điều khoản đã liên kết.</p>

  <form method="dialog">
    <button type="submit">Đóng xem trước</button>
  </form>
</dialog>
```

Và khởi tạo bằng script chạy sau khi DOM chứa các phần tử đó (ví dụ file ngoài có `defer`):

```js
const button = document.getElementById('xem-truoc');
const dialog = document.getElementById('hop-xem-truoc');

if (button &&
    dialog &&
    typeof dialog.showModal === 'function') {
  button.addEventListener('click', () => dialog.showModal());
  button.hidden = false;
}
```

**Nếu script lỗi, nút tùy chọn không xuất hiện, còn trang điều khoản vẫn có đường truy cập độc lập.** Khi triển khai, cần kiểm tra focus và cơ chế đóng dialog trên các trình duyệt được hỗ trợ.

### Phân tích các lỗi trong mã ban đầu

- `div#root` chỉ có “Đang tải” và nếu mọi nội dung phụ thuộc script, trang dễ bị kẹt.
- Không có `main`/`h1` mô tả nội dung chính trong HTML ban đầu.
- `span onclick` làm điều hướng giả, thiếu `href` và hành vi bàn phím gốc.
- Giá thuê, cọc và điện/nước bị `hidden` khóa sau nút JavaScript.
- `href="#"` không tới được điều khoản đầy đủ.
- Form thiếu `action` và `method` thích hợp cho yêu cầu ghi.
- Trường không có `label` được liên kết; placeholder không phải nhãn đầy đủ.
- Email không khai báo `type="email"`.
- Nút `type="button"` gọi `guiAjax()` nên không gửi khi script lỗi.
- Mặc định báo “Đã đặt lịch thành công” mà **không có bằng chứng từ máy chủ**.
- Trạng thái chỉ dựa một màu xanh, không bảo đảm người dùng hiểu đúng.
- Không có đường báo lỗi, thử lại hoặc kiểm tra request đã được nhận.
- Không mô tả kiểm tra phía máy chủ và bảo vệ request.

### Tự kiểm chứng

1. Lưu HTML đáp án, xem dữ liệu giá thuê, cọc và phí **trước khi bật JavaScript**.
2. Tắt JavaScript rồi tải lại: link điều khoản, form GET/POST vẫn có khả năng gửi request HTML theo đúng endpoint khi server có thật.
3. Chặn script xem trước: thông tin quan trọng vẫn hiện, nút xem trước không xuất hiện như điều khiển bất động.
4. Tắt CSS: tiêu đề, nhãn và liên kết vẫn có thứ tự đọc có nghĩa.
5. Dùng bàn phím tới `summary` và thử mở; nhấn Enter trên link điều khoản.
6. Nhập email sai hoặc bỏ trống họ tên: trình duyệt hỗ trợ kiểm tra, backend phải tự kiểm tra lại.
7. Nếu thêm dialog, thử mở và đóng bằng bàn phím, kiểm tra tên dialog và điểm focus sau khi đóng.
8. Trong môi trường thử nghiệm có server, gửi form và xem phản hồi thật; không cho rằng nhấn nút đồng nghĩa đặt lịch thành công.
9. Giả lập mất mạng ngay sau khi gửi: ghi nhận rằng client có thể không biết server đã lưu hay chưa; cần quy trình tra cứu/chống gửi trùng.
10. Dùng trình đọc màn hình (nếu có) để kiểm tra các heading, label và tên nút; không dựa chỉ vào màu hay hiệu ứng.

## Ghi nhớ

- **Nội dung và thao tác cơ bản phải có nền HTML đáng tin cậy.** Đừng chỉ cung cấp một `div` trống chờ JavaScript để hiển thị giá, điều khoản hoặc form thiết yếu.
- **Điều hướng dùng `a href` thật; tìm kiếm dùng form GET; gửi yêu cầu ghi dùng form POST với `action`, `name` và nút submit.** JavaScript có thể tăng cường nhưng không phải điều kiện duy nhất.
- **Không giấu dữ liệu quyết định trong `hidden`, CSS hoặc dialog chỉ mở bằng script.** Có trong DOM không đồng nghĩa đang đọc được hoặc có thể thao tác.
- `details`/`summary` phù hợp cho **nội dung bổ sung**; dialog/popover và những nút JS-only cần được khởi tạo có kiểm tra hỗ trợ và có đường dự phòng khi là tính năng phụ.
- `defer`, `async` và `type="module"` điều chỉnh cách script được tải/chạy, **không bảo đảm script thành công**. `noscript` không tự xuất hiện khi một file JS bật nhưng 404 hoặc lỗi runtime.
- Khi AJAX/API lỗi, **thông báo đúng phần đã biết**; không kẹt spinner, không khẳng định “đã gửi”, “đã giữ lịch” hoặc “chưa gửi” khi kết quả POST chưa xác định.
- Giữ nhãn, thứ tự đọc, focus, keyboard và cập nhật trạng thái có nghĩa. JavaScript không được làm mất những điều khiển HTML vốn đã sử dụng được.
- **Kiểm thử khi tắt JS, chặn script, lỗi runtime, mạng chậm, CSS lỗi, API lỗi và POST mất phản hồi.** Máy chủ vẫn phải kiểm tra dữ liệu, quyền và trạng thái thật trước khi xác nhận.
