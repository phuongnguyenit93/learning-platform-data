# Khả năng tiếp cận của nội dung khi tài nguyên hoặc script bị lỗi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao khả năng tiếp cận (*accessibility*) phải được duy trì **khi một phần của trang tải chậm, tải thất bại hoặc không chạy**, chứ không chỉ khi mọi tài nguyên đều hoạt động.
- Phân biệt nội dung chính cần có trong HTML ban đầu với phần tăng cường phụ thuộc CSS, JavaScript, API, ảnh, phông chữ, âm thanh hoặc video.
- Thiết kế trang theo nguyên tắc **HTML-first** và *progressive enhancement* để liên kết, biểu mẫu, tiêu đề, landmark và thông tin quan trọng còn sử dụng được khi script lỗi.
- Viết văn bản thay thế `alt` cho ảnh, liên kết tới nội dung thay thế cho media/iframe và hướng dẫn không dùng ảnh hay biểu tượng làm nguồn thông tin duy nhất.
- Tránh các lỗi phổ biến: nội dung bắt buộc bị `hidden` đến khi JavaScript mở, nút `onclick` không hoạt động, menu chỉ hiện khi rê chuột, biểu mẫu chỉ có `fetch()` mà không có đường gửi HTML.
- Xử lý thông báo “Đang tải”, “Không tải được”, “Thử lại” và trạng thái xử lý thật; hiểu giới hạn của `noscript` và thông báo qua `role="status"`.
- Giữ **tên truy cập, thứ tự focus và khả năng điều hướng bằng bàn phím** khi dữ liệu động cập nhật hoặc bị lỗi.
- Kiểm thử chủ động việc chặn CSS, JavaScript, ảnh, phông chữ, API, tải chậm và ngắt mạng; kết hợp DevTools, bàn phím, trình đọc màn hình với đánh giá nội dung.
- Xây dựng một trang minh họa có thông tin phòng thuê, ảnh, liên kết, biểu mẫu và tiện ích kiểm tra lịch tùy chọn nhưng không để mất tác vụ chính khi tài nguyên phụ hỏng.

## 1. Khả năng tiếp cận không chỉ là một trang “trông đúng” khi mạng tốt

Hãy hình dung một người đang tìm phòng thuê qua điện thoại. Họ cần biết **giá thuê, tiền cọc, phí phát sinh, điều kiện thuê** và cách đăng ký xem phòng. Trang sử dụng CSS để bố cục, ảnh để minh họa, JavaScript để mở các bảng thông tin và API để tra cứu lịch.

Nếu mạng chậm:

- Ảnh có thể không xuất hiện.
- Phông chữ tùy chỉnh có thể chưa tải.
- Script có thể bị chặn, tải muộn hoặc lỗi trong quá trình chạy.
- API cung cấp lịch xem phòng có thể trả lỗi hoặc không phản hồi.
- Biểu mẫu có thể được người dùng gửi nhưng trang xác nhận không tới được.

Trong mỗi tình huống, câu hỏi quan trọng không phải chỉ là **“Trang có đẹp không?”**, mà là:

> **Người dùng còn đọc được thông tin quyết định, biết đang ở đâu, hiểu điều gì đã hoặc chưa xảy ra và có một cách hợp lệ để tiếp tục tác vụ không?**

Khả năng tiếp cận trong điều kiện lỗi không có nghĩa website có thể hoạt động hoàn toàn ngoại tuyến nếu mọi tác vụ cần máy chủ. Nó có nghĩa website **không để người dùng mất thông tin, không hiểu nhầm trạng thái và không bị khóa khỏi đường thực hiện tác vụ** chỉ vì một tài nguyên phụ gặp sự cố.

### Tình huống minh họa

```text
Người dùng mở trang phòng P201
       │
       ├── HTML tải thành công ─────► Giá, cọc, điều khoản, liên hệ
       │                                nên đọc được ngay
       │
       ├── CSS bị lỗi ──────────────► Bố cục kém đẹp nhưng nội dung
       │                                và thứ tự đọc vẫn có nghĩa
       │
       ├── Ảnh bị lỗi ──────────────► alt mô tả thông tin của ảnh;
       │                                ảnh trang trí không gây nhiễu
       │
       ├── JavaScript bị lỗi ───────► Link và form HTML cơ bản vẫn dùng;
       │                                nội dung chính không bị khóa
       │
       ├── API lịch xem bị lỗi ─────► Báo chưa kiểm tra được lịch;
       │                                không giả vờ còn chỗ
       │
       └── POST gặp lỗi mạng ───────► Nói rõ chưa xác nhận được kết quả;
                                        có đường tra cứu/giải quyết
                                        gửi trùng theo nghiệp vụ
```

Kết quả trên chỉ đạt được khi **cấu trúc HTML và luồng dự phòng được thiết kế trước**. Không thể chỉ thêm một câu `alert("Lỗi mạng")` vào phút cuối rồi coi toàn bộ trang đã có khả năng tiếp cận.

## 2. Phân loại tài nguyên: cái gì là thiết yếu, cái gì là tăng cường?

| Nội dung / tài nguyên | Đóng góp cho tác vụ | Khi không tải được cần làm gì? |
| --- | --- | --- |
| Tiêu đề, giá thuê, tiền cọc, điều kiện thuê | Thông tin thiết yếu | Có trong HTML đọc được, không phụ thuộc ảnh hoặc script. |
| Điều hướng tới trang tìm kiếm/chính sách | Đường đi thiết yếu | Dùng `a href` thật với tên rõ; không chỉ dùng `onclick`. |
| Nhãn trường và nút gửi yêu cầu | Tác vụ thiết yếu | Form có `action`, `method`, `name`; vẫn dùng được khi JS tắt. |
| Ảnh phòng | Bổ trợ thông tin thị giác, đôi khi có ý nghĩa quan trọng | `alt` phù hợp và văn bản/bảng chứa sự thật quyết định. |
| Biểu tượng chỉ trạng thái | Phản hồi giao diện | Có chữ “Còn lịch”, “Hết lịch”, “Chưa xác nhận”, không chỉ icon/màu. |
| CSS và phông chữ | Trình bày và nhận diện | Thứ tự DOM hợp lý, chữ vẫn đọc được với phông dự phòng. |
| Script mở phần giải thích | Tăng cường tương tác | Nội dung thiết yếu luôn hiện, hoặc dùng `details` có hành vi HTML gốc cho nội dung phụ. |
| API gợi ý phòng tương tự | Tính năng bổ sung | Báo không tải được, cho liên kết tìm phòng thật nếu phù hợp. |
| API tra cứu lịch hiện hành | Dữ liệu động quan trọng | Nêu rõ chưa kiểm tra được; không suy diễn trạng thái hoặc xác nhận chỗ. |
| Video giới thiệu | Phương tiện truyền đạt có thể mang thông tin | Phụ đề, bản chép lời và nội dung thay thế độc lập khi media lỗi. |
| Bản đồ nhúng | Công cụ định vị | Địa chỉ dạng văn bản và liên kết mở bản đồ/đường dẫn thật ở ngoài iframe. |

Một nguyên tắc áp dụng xuyên suốt:

**Không biến thông tin thiết yếu thành “phần thưởng” chỉ nhận được khi tải thành công một thư viện JavaScript, nhấp một biểu tượng hoặc xem được một bức ảnh.**

Ngược lại, không cần đặt mọi hình ảnh và mọi gợi ý mở sẵn nếu chúng thực sự là nội dung phụ. Mấu chốt là **phân cấp thông tin dựa vào hậu quả khi mất nội dung**.

## 3. HTML gốc là lớp nền

HTML cung cấp ngữ nghĩa và các thao tác cơ bản mà trình duyệt có thể thực hiện trước khi chạy JavaScript:

- `h1`–`h6` cho thứ bậc tiêu đề.
- `header`, `nav`, `main`, `aside`, `footer` cho cấu trúc vùng chức năng phù hợp.
- `a href` cho điều hướng tới URL hoặc fragment.
- `form`, `label`, `input`, `select`, `button type="submit"` cho gửi dữ liệu.
- `details`/`summary` cho nội dung bổ sung có thể mở/đóng.
- `table`, `th`, `caption` cho dữ liệu cần biểu diễn dưới dạng bảng.
- `img alt` cùng văn bản ngữ cảnh cho hình ảnh.
- `video`/`audio` và nội dung thay thế phù hợp cho phương tiện truyền đạt.

Ví dụ trang tối thiểu:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P201 — Thông tin thuê</title>
  </head>
  <body>
    <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung chính</a>

    <header>
      <nav aria-label="Chính">
        <a href="/tim-phong">Tìm phòng</a>
        <a href="/huong-dan">Hướng dẫn thuê</a>
      </nav>
    </header>

    <main id="noi-dung" tabindex="-1">
      <h1>Phòng P201</h1>
      <p>Giá thuê minh họa: 5.000.000 đồng/tháng.</p>
      <p>Tiền cọc minh họa: 5.000.000 đồng.</p>
      <p>
        <a href="/dieu-khoan">Đọc điều khoản thuê đầy đủ</a>
      </p>
    </main>
  </body>
</html>
```

Nếu CSS không tải, tên và thứ tự nội dung vẫn có nghĩa. Nếu JS không tải, các liên kết vẫn có `href`. Nếu trang đích có tồn tại, người dùng vẫn có thể điều hướng bằng phương thức HTTP thông thường.

**Lưu ý:** HTML **không tự tạo endpoint**. `/tim-phong`, `/huong-dan` và `/dieu-khoan` chỉ là URL minh họa; website thật cần phục vụ nội dung ở các đường dẫn đó. Thiết kế bền vững đòi hỏi cả frontend lẫn backend.

## 4. CSS tải thất bại: thứ tự đọc quan trọng hơn vị trí trên màn hình

CSS có thể khiến một phần tử nằm bên trái, bên phải, ở đầu hay cuối trang. Nhưng thứ tự đọc và phần lớn thứ tự Tab vẫn liên quan mật thiết tới **DOM và các phần tử có thể nhận focus**.

Một mẫu dễ gây sai ngữ cảnh:

```html
<div class="layout">
  <aside class="can-phai">
    <h2>Thông tin chính</h2>
    <p>Giá thuê và tiền cọc...</p>
  </aside>

  <main>
    <h1>Phòng P201</h1>
    <p>Đọc thông tin phòng...</p>
  </main>
</div>
```

Nếu CSS đặt `main` lên bên trái và `aside` lên bên phải, người nhìn có thể đọc tiêu đề trang trước. Nhưng khi CSS tắt hoặc dùng chế độ đọc theo DOM, `aside` lại xuất hiện **trước `main`**. Đây là vấn đề cấu trúc nội dung, không đơn thuần là màu hoặc khoảng cách.

Tốt hơn là đặt thứ tự HTML hợp lý trước:

```html
<main>
  <h1>Phòng P201</h1>
  <p>Thông tin và điều khoản chính...</p>
</main>

<aside aria-labelledby="ho-tro">
  <h2 id="ho-tro">Hỗ trợ khách thuê</h2>
  <p>Các mẹo kiểm tra hợp đồng...</p>
</aside>
```

Sau đó CSS có thể làm bố cục nhiều cột nhưng **không nên đảo thứ tự thị giác quá xa thứ tự focus/đọc**.

### Tránh dùng màu hoặc biểu tượng làm thông tin duy nhất

```html
<!-- Không đủ nghĩa khi màu hoặc CSS không có -->
<span class="cham-xanh"></span>
<span class="cham-do"></span>
```

Tốt hơn:

```html
<p>Trạng thái lịch xem: <strong>Chưa xác nhận</strong></p>
```

Bạn có thể bổ sung màu hoặc icon, nhưng văn bản “Chưa xác nhận” vẫn cần rõ khi CSS tắt, chế độ tương phản cao hoạt động hoặc người dùng không phân biệt màu.

### Phông chữ và biểu tượng tải lỗi

Nếu dùng webfont chỉ để hiển thị icon, khi font không tải có thể xuất hiện ký tự trống hoặc hình vuông không mang ý nghĩa. Một nút chỉ chứa glyph lạ là khó sử dụng.

```html
<!-- Không nên dựa vào glyph từ phông biểu tượng -->
<button type="button" aria-label="Mở bộ lọc">
  <span class="icon-font"></span>
</button>
```

Tốt hơn là dùng văn bản có ý nghĩa ngay trong nút:

```html
<button type="button">Mở bộ lọc</button>
```

Nếu cần SVG trang trí, đặt nó cùng văn bản hoặc cung cấp tên truy cập rõ; hình/icon không được là nguồn duy nhất để biết thao tác. CSS có thể dùng phông dự phòng dễ đọc:

```css
body {
  font-family: system-ui, Arial, sans-serif;
  line-height: 1.5;
}
```

Dù phông tùy chỉnh không tải, trang vẫn cần giữ kích thước chữ phù hợp, không cắt nội dung và không ẩn nút vì giả định mọi ký tự đều có cùng chiều rộng.

## 5. Ảnh tải lỗi: `alt` đúng ngữ cảnh và thông tin không chỉ ở trong ảnh

`alt` mô tả **ý nghĩa hoặc chức năng của ảnh trong ngữ cảnh**, không nhất thiết mô tả mọi chi tiết thị giác.

### Ảnh có ý nghĩa

```html
<figure>
  <img
    src="/media/phong-p201-cua-so.jpg"
    width="960"
    height="640"
    alt="Góc phòng P201 với cửa sổ lớn và bàn làm việc"
  >
  <figcaption>Góc phòng có cửa sổ và bàn làm việc.</figcaption>
</figure>
```

Nếu ảnh không tải hoặc người dùng dùng trình đọc màn hình, văn bản thay thế giúp họ biết ảnh đang truyền đạt thông tin gì. `figcaption` có thể cung cấp nhãn hoặc nội dung liên quan cho figure; tránh để `alt` và chú thích lặp lại nguyên văn không cần thiết.

**Không xem `alt` là cơ chế khôi phục tệp ảnh.** Khi ảnh lỗi, bố cục và cách hiển thị alt phụ thuộc trình duyệt, CSS và trạng thái tải. Người dùng vẫn cần **văn bản trên trang** cho những dữ kiện quan trọng.

### Ảnh chỉ trang trí

```html
<img src="/media/hoa-van.svg" alt="" width="24" height="24">
```

Nếu hình hoa văn hoàn toàn trang trí, `alt=""` giúp tránh đọc một mô tả không cần thiết. Nhưng nếu ảnh chính là bản đồ căn hộ, sơ đồ thoát hiểm hay thông báo phí, **không** dùng `alt=""`.

### Một bảng giá không nên chỉ là ảnh

Mẫu sai:

```html
<h2>Chi phí thuê</h2>
<img src="/media/bang-gia.png" alt="Bảng giá thuê phòng">
```

Nếu ảnh lỗi, người dùng chỉ biết có một bảng giá nhưng không biết **những khoản tiền cụ thể**. Nếu hình là nguồn duy nhất của giá, khả năng tiếp cận của tác vụ đã thất bại.

Mẫu tốt hơn:

```html
<section aria-labelledby="tieu-de-bang-phi">
  <h2 id="tieu-de-bang-phi">Chi phí thuê phòng P201</h2>

  <table>
    <caption>Các khoản chi phí minh họa</caption>
    <tbody>
      <tr>
        <th scope="row">Tiền thuê</th>
        <td>5.000.000 đồng/tháng</td>
      </tr>
      <tr>
        <th scope="row">Tiền cọc</th>
        <td>5.000.000 đồng</td>
      </tr>
      <tr>
        <th scope="row">Điện, nước</th>
        <td>Tính riêng, cần xác nhận đơn giá</td>
      </tr>
    </tbody>
  </table>

  <figure>
    <img
      src="/media/anh-phong-p201.jpg"
      width="960"
      height="640"
      alt="Ảnh minh họa phòng P201 với giường và cửa sổ"
    >
    <figcaption>Ảnh minh họa không thay thế thông tin chi phí.</figcaption>
  </figure>
</section>
```

Bảng HTML vẫn tồn tại dù ảnh không tải. `caption` và `th scope="row"` giúp nội dung bảng dễ hiểu hơn khi đọc bằng công nghệ hỗ trợ.

### `picture` và các nguồn ảnh

```html
<picture>
  <source
    srcset="/media/phong-p201.webp"
    type="image/webp"
  >
  <img
    src="/media/phong-p201.jpg"
    alt="Góc nhìn từ cửa phòng P201 về phía cửa sổ"
    width="960"
    height="640"
  >
</picture>
```

`img` là nội dung ảnh chính và mang `alt`; `source` cung cấp lựa chọn nguồn khác. **Không coi `src` JPG là phương án bảo đảm khi nguồn WebP tải lỗi mạng**: thuật toán chọn nguồn và hành vi thử lại không phải cơ chế tự động đảm bảo một tệp khác sẽ tải được. Cần thiết kế nội dung văn bản độc lập và kiểm thử các nguồn.

## 6. Hình ảnh nền CSS không được chứa dữ liệu thiết yếu duy nhất

Ảnh nền có thể biến mất khi CSS bị tắt hoặc tệp ảnh lỗi:

```css
.banner {
  background-image: url("/media/thong-bao-uu-dai.jpg");
}
```

Nếu mọi chữ “Hạn đăng ký: ngày 20/12” chỉ được vẽ trong bitmap nền, tắt CSS cũng làm mất thông báo. Thay vào đó, đưa chữ ra HTML:

```html
<section class="banner" aria-labelledby="thong-bao-lich">
  <h2 id="thong-bao-lich">Lịch xem phòng</h2>
  <p>
    Vui lòng gửi yêu cầu trước thời hạn đăng ký được công bố
    cho từng phòng. Lịch chỉ được xác nhận bởi bên vận hành.
  </p>
</section>
```

```css
.banner {
  background-image: url("/media/nen-trang-tri.jpg");
  background-size: cover;
  background-color: #f0f4f7;
}
```

Ảnh nền bây giờ chỉ tăng tính thẩm mỹ. Không có nó, người dùng vẫn biết nội dung thực.

Đối với biểu đồ, sơ đồ hoặc ảnh mang dữ liệu phức tạp, một `alt` ngắn có thể chưa đủ. Cần cân nhắc mô tả dài **trong văn bản liền kề**, dữ liệu bảng hoặc liên kết tới nội dung tương đương theo mục đích sử dụng.

## 7. JavaScript lỗi: tránh nội dung bị khóa sau `hidden`

Một lỗi phổ biến là **ẩn nội dung ngay trong HTML rồi chờ script hiện ra**:

```html
<h2>Điều kiện thuê</h2>
<button id="xem-dieu-kien" type="button">
  Xem điều kiện thuê
</button>

<div id="dieu-kien" hidden>
  <p>Tiền cọc: 5.000.000 đồng.</p>
  <p>Điện, nước tính riêng.</p>
  <p>Điều kiện hoàn cọc được xác định trong hợp đồng.</p>
</div>

<script src="/js/mo-dieu-kien.js"></script>
```

Nếu `/js/mo-dieu-kien.js` lỗi 404, bị CSP chặn hoặc JavaScript tắt, nội dung vẫn ẩn. Người dùng nhìn thấy một nút nhưng không mở được thông tin cần thiết.

**Không đặt giá, tiền cọc, quyền lợi, hạn chót hoặc điều kiện quan trọng chỉ trong một panel phụ thuộc script.**

### Mẫu sửa: thông tin chính luôn hiển thị

```html
<section aria-labelledby="dieu-kien-thue">
  <h2 id="dieu-kien-thue">Chi phí và điều kiện thuê</h2>
  <p>Tiền thuê: 5.000.000 đồng/tháng.</p>
  <p>Tiền cọc: 5.000.000 đồng.</p>
  <p>Điện, nước tính riêng.</p>
  <p>
    <a href="/dieu-khoan">Đọc điều khoản hoàn cọc đầy đủ</a>
  </p>

  <details>
    <summary>Mẹo kiểm tra điều khoản trước khi ký</summary>
    <p>
      Đối chiếu các khoản phí, thời hạn thông báo trước
      và điều kiện khấu trừ trong hợp đồng.
    </p>
  </details>
</section>
```

`details`/`summary` là tương tác HTML gốc thích hợp cho **mẹo bổ sung**. Nó không thay thế việc hiển thị dữ liệu chính. Nếu JavaScript không có, trình duyệt hỗ trợ `details` vẫn có thể mở/đóng phần phụ.

### Cẩn trọng với một nút chỉ có `onclick`

```html
<!-- Không phải liên kết điều hướng thật; JS lỗi sẽ không đi đâu -->
<span onclick="moChinhSach()">Chính sách hoàn cọc</span>
```

Nếu mục đích là **đi tới trang khác**, dùng `a href`:

```html
<a href="/chinh-sach-hoan-coc">
  Đọc chính sách hoàn cọc
</a>
```

Nếu mục đích là **thực hiện thao tác tại chỗ**, dùng `button type="button"` và cung cấp phương án khi script không chạy nếu thao tác thiết yếu. Không dùng `href="#"` để làm giả URL.

## 8. Progressive enhancement: chỉ kích hoạt UI khi hành vi đã sẵn sàng

*Progressive enhancement* bắt đầu từ **nội dung và chức năng HTML cơ bản**, sau đó mới tăng cường bằng CSS và JavaScript.

```text
HTML ban đầu
  ├─ Giá/điều kiện: đọc được
  ├─ Link: có href thật
  ├─ Form: có action/method/name/submit
  └─ Nội dung phụ: có thể đọc nếu chưa có script
           │
           ▼
CSS (tải được thì đẹp hơn)
           │
           ▼
JavaScript gắn event listener thành công
           │
           └─ Cho phép đóng/mở phần phụ, kiểm tra
              lịch tức thời hoặc bổ sung gợi ý
           │
           ▼
Máy chủ: xác nhận trạng thái và dữ liệu thật
```

### Thu gọn nội dung phụ sau khi script sẵn sàng

```html
<section aria-labelledby="meo-kiem-tra">
  <h2 id="meo-kiem-tra">Mẹo kiểm tra phòng</h2>

  <button
    id="nut-meo"
    type="button"
    aria-controls="noi-dung-meo"
    aria-expanded="true"
    hidden
  >
    Ẩn mẹo
  </button>

  <div id="noi-dung-meo">
    <p>
      Khi đi xem phòng, kiểm tra cửa, nước, ổ cắm và
      hỏi người quản lý về các khoản phí phát sinh.
    </p>
  </div>
</section>

<script>
  const toggle = document.getElementById('nut-meo');
  const panel = document.getElementById('noi-dung-meo');

  if (toggle && panel) {
    toggle.addEventListener('click', () => {
      const isOpening = panel.hidden;
      panel.hidden = !isOpening;
      toggle.setAttribute('aria-expanded', String(isOpening));
      toggle.textContent = isOpening
        ? 'Ẩn mẹo'
        : 'Xem mẹo';
    });

    // Chỉ thu gọn phần phụ sau khi đã gắn xử lý.
    panel.hidden = true;
    toggle.setAttribute('aria-expanded', 'false');
    toggle.textContent = 'Xem mẹo';
    toggle.hidden = false;
  }
</script>
```

Khi JS tắt, nút vẫn ẩn nhưng **nội dung mẹo vẫn đọc được**. Khi JS chạy, mã gắn listener trước rồi mới chuyển sang trạng thái đóng.

**Giới hạn:** nếu JS bị lỗi sau khi đã thu gọn nội dung, phần phụ vẫn có thể không mở lại được. Vì thế, mẫu này chỉ thích hợp cho **nội dung bổ sung**. Thông tin thiết yếu nên được giữ **luôn hiển thị**, không dựa vào việc script chạy đúng liên tục.

### `aria-expanded` và `aria-controls` không thay cho hành vi

`aria-expanded="false"` cho biết **trạng thái** của điều khiển. `aria-controls` chỉ ra vùng được điều khiển. Chúng không tự tạo sự kiện nhấp hoặc đổi `hidden`. Nếu UI hiển thị panel nhưng ARIA nói “đang thu gọn”, người dùng công nghệ hỗ trợ có thể bị cung cấp trạng thái sai.

### Focus khi vùng bị ẩn

Nếu nút đóng nằm **bên trong** panel và script ẩn panel khi focus còn ở đó, người dùng có thể mất vị trí tương tác. Hãy chuyển focus về nút mở hoặc phần tử hợp lý **trước hoặc khi** đóng vùng. Không tự động chuyển focus mỗi lần một đoạn văn cập nhật; chỉ quản lý khi thay đổi lớn hoặc có lý do rõ.

## 9. `noscript` hữu ích nhưng không giải quyết mọi lỗi script

`noscript` có thể hiển thị thông báo khi scripting bị vô hiệu hóa hoặc không được hỗ trợ trong ngữ cảnh tương ứng:

```html
<noscript>
  <p>
    Chức năng kiểm tra lịch trực tuyến cần JavaScript.
    Bạn vẫn có thể gửi yêu cầu qua biểu mẫu bên dưới
    để nhận xác nhận từ hệ thống.
  </p>
</noscript>
```

Nhưng hãy phân biệt:

| Tình huống | `noscript` có nhất thiết hiện không? |
| --- | --- |
| Người dùng tắt JavaScript | Có thể hiển thị theo cơ chế HTML. |
| Trình duyệt không hỗ trợ scripting | Có thể hiển thị trong ngữ cảnh phù hợp. |
| JavaScript **được bật** nhưng một tệp `.js` trả 404 | **Không nên trông đợi `noscript` xuất hiện.** |
| JavaScript bật nhưng chạy bị lỗi Runtime | **Không tự động hiển thị `noscript`.** |
| API trả 500 khi JS gọi `fetch()` | **Không tự động hiển thị `noscript`.** |
| Một script bị CSP chặn, scripting nhìn chung vẫn bật | **Không nên coi `noscript` là phương án phát hiện đáng tin.** |

Vì vậy, **đặt toàn bộ phương án dự phòng bên trong `noscript` là chưa đủ**. Tác vụ chính vẫn phải tồn tại trong HTML bình thường; `noscript` chỉ bổ sung lời giải thích cho một tình huống cụ thể.

Một cách phòng lỗi thực tế: nút chỉ dành cho JS nên **ẩn mặc định**, và chỉ được mở sau khi script thực sự gắn listener. Nhưng những liên kết/tác vụ thiết yếu phải có phiên bản HTML hoạt động độc lập.

## 10. Biểu mẫu phải còn đường gửi khi JavaScript không chạy

Một ứng dụng có thể dùng `fetch()` để gửi form mà không tải lại trang. Đó là một cải tiến trải nghiệm, không phải lý do bỏ `action` và `method`.

### Mẫu dễ hỏng

```html
<form id="dang-ky">
  <input id="email" name="email" type="email">
  <button type="button" onclick="guiBangFetch()">Gửi</button>
</form>
```

Nếu JavaScript không chạy, nút chỉ là `type="button"` và không thực hiện việc gửi form. Người dùng không thể hoàn tất tác vụ. Thiếu `label` cũng gây khó cho khả năng tiếp cận.

### Mẫu HTML-first

```html
<form action="/yeu-cau-xem-phong" method="post">
  <label for="ho-ten">Họ và tên (bắt buộc)</label>
  <input
    id="ho-ten"
    name="ho_ten"
    type="text"
    autocomplete="name"
    required
  >

  <label for="email">Email liên hệ (bắt buộc)</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required
  >

  <button type="submit">Gửi yêu cầu xem phòng</button>
</form>
```

Có `action`, `method="post"`, `name` và nút gửi thật. Nếu backend triển khai endpoint, người dùng có thể gửi bằng cơ chế trình duyệt dù JavaScript tắt.

**Đừng chỉ kiểm tra `required` ở client**. Máy chủ phải xác nhận:

- Email/họ tên có đúng cấu trúc, độ dài và chính sách?
- Mã phòng, ngày hẹn và khung giờ có tồn tại và được phép đặt?
- Người gửi có quyền thực hiện tác vụ không?
- Request có vượt giới hạn, chứa dữ liệu ngoài danh sách hợp lệ hoặc thiếu bảo vệ CSRF phù hợp không?
- Có yêu cầu trùng do người dùng gửi hai lần hoặc mạng chậm không?

Nếu dùng phiên cookie và endpoint làm thay đổi trạng thái, cần cơ chế **chống CSRF phù hợp**. Đường truyền phải được bảo vệ bằng HTTPS. HTML chỉ là lớp tương tác; backend mới quyết định lưu hay từ chối yêu cầu.

### Khi validation ở JS và HTML không đồng nhất

Nếu script thêm `novalidate`, ẩn trường `required` hoặc bỏ qua sự kiện `submit`, một số kiểm tra gốc của trình duyệt có thể bị thay đổi. Đừng vô hiệu hóa native validation nếu chưa có chiến lược kiểm tra và thông báo lỗi tương đương.

Với form nhiều bước, các trường `required` trong vùng `hidden` có thể vẫn cản trở submit mà người dùng không focus được. Cần **mở vùng chứa trường lỗi trước khi yêu cầu sửa**, hoặc tổ chức mỗi bước thành một trang được xử lý ở máy chủ.

## 11. Khi gửi dữ liệu bị lỗi: trạng thái phải nói đúng sự thật

Một form có thể gặp các tình huống:

1. Người dùng nhấn Gửi.
2. Trình duyệt gửi request.
3. Máy chủ **có thể** đã lưu yêu cầu.
4. Kết nối bị ngắt trước khi trình duyệt nhận phản hồi.

Vì vậy, **“Không nhận được phản hồi” không đồng nghĩa chắc chắn với “Máy chủ chưa xử lý”**.

Không nên tự hiển thị “Đã đăng ký thành công” ngay lúc nhấn nút hoặc ngay khi animation kết thúc. Cũng không nên khẳng định “Chưa gửi” nếu request đã có thể tới máy chủ nhưng phản hồi bị mất.

### Phản hồi lỗi bằng HTML có ngữ nghĩa

```html
<main>
  <h1>Chưa thể xác nhận yêu cầu xem phòng</h1>

  <p>
    Hệ thống chưa xác nhận được kết quả. Vui lòng kiểm tra
    danh sách yêu cầu đã gửi trước khi gửi lại.
  </p>

  <p>
    <a href="/yeu-cau-cua-toi">Xem trạng thái các yêu cầu đã gửi</a>
  </p>

  <p>
    <a href="/phong/P201">Quay lại trang phòng P201</a>
  </p>
</main>
```

Đây là **mẫu thông điệp minh họa**. Một website công khai không nhất thiết có trang “Yêu cầu của tôi”; nếu có, nó cần kiểm soát danh tính và quyền xem thông tin. Chỉ đưa đường dẫn tồn tại thực và phù hợp quy trình nghiệp vụ vào sản phẩm.

### Post/Redirect/Get và chống gửi trùng

Sau khi POST thành công, server có thể phản hồi `303 See Other` để trình duyệt mở một trang xác nhận bằng GET. Điều này giúp tránh việc **tải lại trang xác nhận** dẫn tới lặp POST theo cách thường thấy.

Tuy nhiên, PRG **không ngăn tất cả request trùng**. Khi nghiệp vụ cần, backend phải áp dụng **idempotency key**, ràng buộc dữ liệu, giao dịch hoặc quy trình kiểm tra trạng thái phù hợp. Vô hiệu hóa nút gửi bằng JavaScript chỉ là biện pháp giao diện phụ trợ.

## 12. Dữ liệu tải động/API hỏng: đừng hiển thị trạng thái giả

Một trang phòng có thể có nút “Kiểm tra lịch còn trống”. Dữ liệu này cần đến máy chủ. Nếu API lỗi, giao diện **không thể tự khẳng định** phòng còn lịch.

Mô hình trạng thái:

```text
Chưa kiểm tra
       │ người dùng yêu cầu kiểm tra
       ▼
Đang kiểm tra
       │
       ├── API trả kết quả hợp lệ ─► Hiển thị còn/hết lịch
       │
       └── API lỗi, timeout ──────► Không kiểm tra được
                                     + hướng dẫn thử lại
                                     + đường gửi yêu cầu khác
```

Một vùng phản hồi có tên, mô tả bằng chữ và được cập nhật khi có kết quả:

```html
<p id="trang-thai-lich" role="status">
  Lịch xem phòng chưa được kiểm tra trực tuyến.
</p>

<button id="kiem-tra-lich" type="button" hidden>
  Kiểm tra lịch còn trống
</button>

<p>
  Bạn cũng có thể gửi yêu cầu xem phòng bằng biểu mẫu
  trên trang; lịch cuối cùng sẽ được xác nhận bởi hệ thống.
</p>
```

Mã tăng cường:

```js
const button = document.getElementById('kiem-tra-lich');
const status = document.getElementById('trang-thai-lich');

if (button && status && typeof fetch === 'function') {
  button.addEventListener('click', async () => {
    button.disabled = true;
    status.textContent = 'Đang kiểm tra lịch còn trống…';

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8000);

    try {
      const response = await fetch('/api/phong/P201/lich', {
        signal: controller.signal,
        headers: { Accept: 'application/json' }
      });

      if (!response.ok) throw new Error('HTTP error');

      const data = await response.json();
      if (typeof data.available !== 'boolean') {
        throw new Error('Unexpected data');
      }

      status.textContent = data.available
        ? 'Hệ thống báo có thể còn lịch. Cần xác nhận khi gửi.'
        : 'Lịch trực tuyến hiện không còn chỗ.';
    } catch (error) {
      status.textContent =
        'Chưa kiểm tra được lịch. Bạn có thể thử lại ' +
        'hoặc gửi yêu cầu để được xác nhận.';
    } finally {
      clearTimeout(timeout);
      button.disabled = false;
    }
  });

  // Chỉ hiện nút khi xử lý sự kiện đã được gắn.
  button.hidden = false;
}
```

**Quan trọng:**

- Endpoint `/api/phong/P201/lich` và cấu trúc JSON `{ "available": true }` chỉ là **giả định của ví dụ**; máy chủ thật phải triển khai.
- Nút kiểm tra chỉ xuất hiện khi đã gắn trình xử lý; không tạo một nút bất động khi script tắt.
- `role="status"` có thể giúp công nghệ hỗ trợ công bố các cập nhật không khẩn cấp. Nội dung được cập nhật bằng `textContent`, không chèn HTML từ API bằng `innerHTML`.
- Khi lỗi, không để màn hình kẹt ở “Đang kiểm tra…” vô thời hạn.
- Lời báo “có thể còn lịch” **không phải đặt chỗ thành công**. Nếu nhiều người cùng đặt, máy chủ phải kiểm tra lại tại lúc ghi nhận.
- Đoạn mã chủ động có timeout 8 giây để minh họa cách tránh chờ vô hạn; giới hạn thời gian thật tùy sản phẩm, mạng và kiểm thử.
- Nếu người dùng bấm lại, kết quả cũ không nên bị xem là xác nhận mới. Luồng kiểm tra lại phải phản ánh thời điểm và ngữ cảnh thích hợp.

### Khi thông báo cập nhật quá dày

Nếu một vùng `role="status"` được cập nhật theo từng ký tự gõ hoặc từng phần trăm tải, trình đọc màn hình có thể phát ra quá nhiều lời thông báo. Chọn **mốc trạng thái có ý nghĩa**: bắt đầu, kết quả thành công, thất bại và hành động tiếp theo. Không gắn `role="alert"` lên toàn bộ trang hoặc mọi phần tử động một cách máy móc.

## 13. Video và âm thanh: bản thay thế phải nằm ngoài sự phụ thuộc vào media

Một video hướng dẫn xem phòng có thể cung cấp lời nói, thao tác kiểm tra thiết bị và nội dung có ý nghĩa. Khi video lỗi, không đủ nếu chỉ có một khung màn hình đen.

### Phụ đề và bản chép lời

```html
<section aria-labelledby="huong-dan-video">
  <h2 id="huong-dan-video">Hướng dẫn kiểm tra phòng</h2>

  <video controls width="640" poster="/media/kiem-tra-phong.jpg">
    <source src="/media/kiem-tra-phong.mp4" type="video/mp4">
    <track
      kind="captions"
      src="/media/kiem-tra-phong.vi.vtt"
      srclang="vi"
      label="Phụ đề tiếng Việt"
      default
    >
    Trình duyệt không hỗ trợ phần tử video.
  </video>

  <p>
    <a href="/huong-dan/kiem-tra-phong-bang-chu">
      Đọc hướng dẫn kiểm tra phòng bằng văn bản
    </a>
  </p>

  <h3>Các bước chính</h3>
  <ol>
    <li>Đối chiếu cửa, khóa và các ổ cắm.</li>
    <li>Kiểm tra nguồn nước và công tơ khi được phép.</li>
    <li>Ghi nhận hiện trạng và xác nhận phí phát sinh.</li>
  </ol>
</section>
```

Trong ví dụ:

- `controls` cho người dùng điều khiển phát video bằng giao diện hỗ trợ của trình duyệt.
- `track kind="captions"` chỉ định tệp phụ đề nếu tệp `.vtt` có tồn tại, đúng định dạng và nội dung khớp video.
- Liên kết bản hướng dẫn bằng chữ **nằm ngoài `video`**, vì nội dung fallback **bên trong** `video` chủ yếu dành cho trình duyệt không hỗ trợ phần tử, **không bảo đảm xuất hiện khi file video tải lỗi mạng**.
- Các bước chính nằm trong HTML nên vẫn đọc được dù video, poster hoặc phụ đề không tải.

Phụ đề cho nội dung lời nói và các âm thanh cần thiết, bản chép lời cho nội dung nghe và mô tả cần thiết, cùng các giải pháp mô tả âm thanh/hình ảnh khi thông tin thị giác không được thể hiện bằng lời là những yêu cầu cần xem xét theo nội dung cụ thể. Một liên kết “Video lỗi” không thay thế được toàn bộ thông tin đã mất.

### Audio có thông tin: cũng cần bản bằng chữ

```html
<section aria-labelledby="ghi-am">
  <h2 id="ghi-am">Giải thích quy trình đặt lịch</h2>

  <audio controls>
    <source src="/media/quy-trinh-dat-lich.mp3" type="audio/mpeg">
    Trình duyệt không hỗ trợ phần tử âm thanh.
  </audio>

  <p>
    <a href="/huong-dan/dat-lich-bang-chu">
      Đọc quy trình đặt lịch bằng chữ
    </a>
  </p>
</section>
```

Nếu audio chứa lời giải thích quan trọng, trang văn bản phải có **nội dung tương đương**, không chỉ tiêu đề. Nếu cả đường dẫn văn bản đều cần tải mạng, website phải có chiến lược phù hợp để phục vụ nó; bài này không giả định người dùng luôn có tài liệu ngoại tuyến.

## 14. Nội dung nhúng: iframe lỗi phải có đường thay thế độc lập

Một trang có thể nhúng bản đồ bằng `iframe`. Nếu bên cung cấp bản đồ không phản hồi, iframe chỉ hiện khung trống.

```html
<section aria-labelledby="vi-tri-phong">
  <h2 id="vi-tri-phong">Vị trí phòng</h2>
  <p>
    Địa chỉ minh họa: số 12 đường Ví Dụ,
    Quận 3, Thành phố Hồ Chí Minh, Việt Nam.
  </p>

  <iframe
    title="Bản đồ vị trí phòng minh họa"
    src="/ban-do-nhung/phong-P201"
    width="600"
    height="360"
    loading="lazy"
  ></iframe>

  <p>
    <a href="/vi-tri/phong-P201">
      Xem địa chỉ và hướng dẫn đường đi bằng văn bản
    </a>
  </p>
</section>
```

Các đường dẫn và địa chỉ trên là **dữ liệu giả định**. Trong sản phẩm, liên kết và bản đồ cần dẫn tới địa điểm thật.

Tại sao văn bản và liên kết nằm **ngoài iframe**?

- `title` cho biết **mục đích** của iframe, không cung cấp thay thế toàn bộ nội dung bản đồ.
- Nếu tài nguyên trong iframe tải lỗi, tên “Bản đồ vị trí phòng” không giúp người dùng biết địa chỉ.
- Nội dung nhúng có thể bị chặn theo chính sách bảo mật, cookie, mạng hoặc tình trạng dịch vụ thứ ba.
- Địa chỉ và hướng dẫn dạng HTML độc lập giúp người dùng không phải phụ thuộc một bản đồ tương tác.

Không đặt mọi thông tin địa điểm chỉ trong ảnh bản đồ, vì người dùng không nhìn được ảnh hoặc bản đồ lỗi sẽ mất dữ liệu cần thiết.

## 15. Điều hướng bàn phím và focus khi UI đang tải hoặc lỗi

Khả năng tiếp cận không chỉ là có văn bản; người dùng còn cần **đường đi tới nội dung và các điều khiển**.

### Skip link vẫn hoạt động khi không có JavaScript

```html
<a class="skip-link" href="#noi-dung-chinh">
  Bỏ qua điều hướng, đến nội dung chính
</a>

<header>
  <nav aria-label="Chính">
    <a href="/tim-phong">Tìm phòng</a>
    <a href="/huong-dan">Hướng dẫn thuê</a>
  </nav>
</header>

<main id="noi-dung-chinh" tabindex="-1">
  <h1>Phòng P201</h1>
  <p>Thông tin chi phí, điều kiện và cách liên hệ.</p>
</main>
```

`href="#noi-dung-chinh"` dẫn tới `id="noi-dung-chinh"`, không cần JS. `tabindex="-1"` cho phép vùng main nhận focus theo chương trình mà không thêm một điểm Tab thông thường. Hành vi focus chính xác của điều hướng fragment khác nhau theo user agent, nên cần kiểm tra thực tế.

CSS có thể làm skip link chỉ hiện khi nhận focus:

```css
.skip-link {
  position: absolute;
  inset-block-start: 0.5rem;
  inset-inline-start: 0.5rem;
  transform: translateY(-200%);
  background: white;
  color: black;
  padding: 0.75rem;
}

.skip-link:focus {
  transform: translateY(0);
}

:focus-visible {
  outline: 3px solid #165b8d;
  outline-offset: 3px;
}
```

Nếu CSS tắt, skip link hiển thị thường trực — điều này **không làm mất chức năng**. Không dùng `display: none` để giấu skip link vì nó có thể biến mất khỏi thứ tự Tab.

### Khi nội dung động thay thế một vùng lớn

Trong ứng dụng một trang (*SPA*), nếu trang “Kết quả tìm phòng” được thay bằng trang “Chi tiết phòng” mà không tải lại toàn bộ tài liệu, người dùng công nghệ hỗ trợ có thể không tự biết ngữ cảnh đã đổi.

Tùy kiểu điều hướng, cần:

1. Cập nhật `document.title` và heading trang.
2. Chỉ đưa focus tới **tiêu đề màn hình mới** sau khi nó đã hiển thị và việc điều hướng thực sự hoàn tất.
3. Cập nhật `aria-current="page"` ở navigation nếu áp dụng.
4. Không để focus nằm ở một nút thuộc vùng vừa bị xóa.
5. Nếu tải lỗi, giữ vùng cũ hoặc đưa ra trạng thái lỗi có cách phục hồi; **không thay toàn bộ main bằng spinner vô thời hạn**.

```html
<main id="noi-dung">
  <h1 id="tieu-de-trang" tabindex="-1">Kết quả tìm phòng</h1>
  <p>Danh sách được hiển thị theo các bộ lọc đã chọn.</p>
</main>
```

```js
// Chỉ thực hiện sau khi một thao tác điều hướng SPA hoàn tất.
// Không focus lại tiêu đề sau mỗi ký tự gõ vào ô tìm kiếm.
document.title = 'Kết quả tìm phòng';
const heading = document.getElementById('tieu-de-trang');
if (heading) heading.focus();
```

Mã này chỉ minh họa nguyên tắc focus, **không tự triển khai bộ định tuyến**. Với trang HTML điều hướng truyền thống, trình duyệt đã có cơ chế tải trang; không cần thêm script chỉ để làm lại chức năng đó.

### Không mất focus khi đóng panel

Nếu JS ẩn một panel đang chứa focus, đưa focus về nút mở hoặc phần tử hợp lý. Đừng ẩn cả menu điều hướng khi focus còn ở một liên kết bên trong khiến người dùng bàn phím “mất dấu” vị trí hiện tại.

## 16. Ví dụ trang HTML hoàn chỉnh có phương án khi tài nguyên hỏng

Ví dụ này sử dụng một **phòng P201 giả định** và minh họa nhiều lớp bền vững:

- HTML chứa **giá, cọc, phí, hướng dẫn, link và form** ngay từ đầu.
- Ảnh có `alt` phù hợp; nếu ảnh lỗi vẫn có dữ liệu văn bản.
- `details` dùng cho mẹo bổ sung.
- Form sử dụng POST gốc, không phụ thuộc JS.
- Nút “Kiểm tra lịch còn trống” là **tiện ích tùy chọn**, chỉ hiện khi JavaScript sẵn sàng; khi API hỏng sẽ báo rõ.
- Nếu CSS tải lỗi, thứ tự đọc và chức năng HTML vẫn có nghĩa.

Các URL `/tim-phong`, `/dieu-khoan`, `/yeu-cau-xem-phong` và API trong mã là ví dụ. Chức năng lưu và kiểm tra lịch chỉ hoạt động khi website có backend thật.

### Mã HTML/CSS/JavaScript

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P201 — Chi phí và yêu cầu xem phòng</title>
    <style>
      * {
        box-sizing: border-box;
      }

      body {
        margin: 0 auto;
        max-width: 48rem;
        padding: 1rem;
        font: 1rem/1.55 system-ui, sans-serif;
      }

      .skip-link {
        position: absolute;
        inset-block-start: 0.5rem;
        inset-inline-start: 0.5rem;
        transform: translateY(-200%);
        padding: 0.65rem 1rem;
        color: #111;
        background: #fff;
        border: 2px solid currentColor;
      }

      .skip-link:focus {
        transform: translateY(0);
        z-index: 10;
      }

      :focus-visible {
        outline: 3px solid #1d6388;
        outline-offset: 2px;
      }

      .anh-phong {
        max-width: 100%;
        height: auto;
      }

      table {
        width: 100%;
        border-collapse: collapse;
      }

      th,
      td {
        border: 1px solid #8f9ba4;
        padding: 0.65rem;
        text-align: start;
        vertical-align: top;
      }

      .truong {
        margin-block: 1rem;
      }

      .truong label,
      .truong input {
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

      [hidden] {
        display: none !important;
      }
    </style>
  </head>

  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng, đến nội dung chính
    </a>

    <header>
      <p><strong>Ứng dụng tìm phòng — ví dụ học HTML</strong></p>
      <nav aria-label="Chính">
        <a href="/tim-phong">Tìm phòng</a>
        <a href="/dieu-khoan">Điều khoản thuê</a>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h1>Phòng P201 — Thông tin thuê</h1>
      <p>
        Các mức giá và tình trạng trong trang chỉ để
        minh họa kỹ thuật, không phải báo giá có hiệu lực.
      </p>

      <figure>
        <img
          class="anh-phong"
          src="/media/phong-P201.jpg"
          alt="Phòng P201 có giường, bàn và cửa sổ"
          width="960"
          height="640"
        >
        <figcaption>Ảnh minh họa không thay thế điều kiện thuê.</figcaption>
      </figure>

      <section aria-labelledby="chi-phi">
        <h2 id="chi-phi">Chi phí cần biết</h2>

        <table>
          <caption>Chi phí minh họa của phòng P201</caption>
          <tbody>
            <tr>
              <th scope="row">Tiền thuê</th>
              <td>5.000.000 đồng/tháng</td>
            </tr>
            <tr>
              <th scope="row">Tiền cọc</th>
              <td>5.000.000 đồng</td>
            </tr>
            <tr>
              <th scope="row">Điện và nước</th>
              <td>Tính riêng; cần xác nhận đơn giá</td>
            </tr>
          </tbody>
        </table>

        <p>
          Điều kiện hoàn cọc và các khoản phí khác phải
          được đối chiếu trước khi ký hợp đồng.
          <a href="/dieu-khoan">Xem điều khoản thuê đầy đủ</a>.
        </p>
      </section>

      <section aria-labelledby="meo">
        <h2 id="meo">Mẹo chuẩn bị khi xem phòng</h2>
        <details>
          <summary>Các mục nên kiểm tra trước khi nhận phòng</summary>
          <ul>
            <li>Thử công tắc và nguồn nước nếu được phép.</li>
            <li>Kiểm tra khóa cửa và tình trạng thiết bị.</li>
            <li>Đối chiếu phí phát sinh với hợp đồng.</li>
          </ul>
        </details>
      </section>

      <section aria-labelledby="lien-he">
        <h2 id="lien-he">Đăng ký xem phòng</h2>
        <p>
          Yêu cầu xem phòng không đồng nghĩa lịch đã được giữ chỗ.
          Hệ thống sẽ xác nhận tình trạng trước khi chấp nhận lịch.
        </p>

        <p id="trang-thai-lich" role="status">
          Lịch xem phòng chưa được kiểm tra trực tuyến.
        </p>
        <button
          id="kiem-tra-lich"
          type="button"
          hidden
        >
          Kiểm tra lịch còn trống
        </button>

        <form action="/yeu-cau-xem-phong" method="post">
          <!-- Backend cần kiểm soát dữ liệu, quyền và CSRF phù hợp. -->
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

          <button type="submit">Gửi yêu cầu xem phòng</button>
        </form>
      </section>
    </main>

    <footer>
      <p>
        Thông tin trang chỉ dùng làm ví dụ học tập.
      </p>
    </footer>

    <script>
      const checkButton = document.getElementById('kiem-tra-lich');
      const statusText = document.getElementById('trang-thai-lich');

      if (checkButton && statusText && typeof fetch === 'function') {
        checkButton.addEventListener('click', async () => {
          checkButton.disabled = true;
          statusText.textContent = 'Đang kiểm tra lịch xem phòng…';

          const controller = new AbortController();
          const timeout = setTimeout(() => controller.abort(), 8000);

          try {
            const response = await fetch('/api/phong/P201/lich', {
              signal: controller.signal,
              headers: { Accept: 'application/json' }
            });

            if (!response.ok) throw new Error('HTTP error');
            const data = await response.json();

            if (typeof data.available !== 'boolean') {
              throw new Error('Invalid response');
            }

            statusText.textContent = data.available
              ? 'Hệ thống báo có thể còn lịch; sẽ xác nhận khi gửi.'
              : 'Hiện không còn lịch trực tuyến.';
          } catch (error) {
            statusText.textContent =
              'Không kiểm tra được lịch. Bạn có thể thử lại ' +
              'hoặc gửi yêu cầu để được xác nhận.';
          } finally {
            clearTimeout(timeout);
            checkButton.disabled = false;
          }
        });

        // Chỉ hiện chức năng bổ sung khi đã gắn xử lý.
        checkButton.hidden = false;
      }
    </script>
  </body>
</html>
```

### Khi không có JavaScript

HTML chứa bảng phí, điều khoản, ảnh, nhãn trường và form. Nút kiểm tra lịch đang `hidden` không xuất hiện, nhưng **tác vụ gửi yêu cầu** vẫn có thể được thực hiện bởi trình duyệt, nếu server hỗ trợ POST. Người dùng không phải chờ một thư viện giao diện để biết giá hoặc email cần nhập.

### Khi ảnh hoặc CSS lỗi

Ảnh không tải thì `alt` vẫn mang ý nghĩa ảnh; **bảng giá vẫn tồn tại độc lập**. CSS không tải thì cấu trúc `main`, `h1`, `h2`, bảng và liên kết vẫn có thứ tự; skip link có thể hiển thị luôn ở đầu trang.

### Khi API lịch lỗi

Bộ kiểm tra lịch chuyển sang trạng thái **không kiểm tra được**, không báo phòng chắc chắn còn lịch hay đã đặt thành công. Form gửi yêu cầu vẫn hiện, nên người dùng có thể hỏi thông tin qua con đường được phục vụ chính thức. Máy chủ phải kiểm tra lại lịch khi nhận yêu cầu.

### Khi POST thất bại hoặc phản hồi bị mất

Ví dụ không thể giải quyết tình trạng này chỉ bằng HTML. Backend phải trả kết quả/lỗi rõ ràng và cân nhắc cơ chế kiểm tra yêu cầu đã được nhận hay chưa, giới hạn gửi trùng, giao dịch và quyền truy cập. Không được suy ra thành công chỉ vì nút đã được kích hoạt.

### Giới hạn của ví dụ

- `/yeu-cau-xem-phong`, các đường liên kết, ảnh và `/api/phong/P201/lich` là **đường dẫn minh họa**, không mặc nhiên tồn tại.
- JSON API giả định có thuộc tính Boolean `available`; sản phẩm thật cần thống nhất schema, quyền truy cập và lỗi backend.
- Mã dùng `AbortController`; nếu cần hỗ trợ môi trường không có API này, phải bổ sung kiểm tra tính năng hoặc phương án phù hợp. Việc thiếu tiện ích kiểm tra lịch **không** được làm mất form chính.
- Chưa có xử lý phản hồi lỗi form tại server, CSRF token, xác thực và cơ chế chống gửi trùng. Những việc này thuộc hệ thống thật.
- Bài tập trung vào **khả năng tiếp cận khi tài nguyên lỗi**, không thể thay thế kiểm thử bảo mật, hiệu năng hay QA học thuật chuyên biệt.

## 17. Kiểm thử chủ động: không đợi người dùng gặp lỗi mới biết

Kiểm tra chỉ khi mạng nhanh, CDN tốt và mọi script hoạt động sẽ bỏ sót những tình huống khiến một số người không thể dùng trang.

### Ma trận kiểm thử theo tài nguyên

| Thử nghiệm | Cách thực hiện | Kết quả cần kiểm tra |
| --- | --- | --- |
| Tắt JavaScript | Tắt scripting, tải lại | Giá, cọc, điều khoản, điều hướng và form HTML vẫn đọc/dùng được. |
| Chặn một script | Dùng DevTools chặn URL script, tải lại | Không có nút JS thiết yếu “bất động”; nội dung chính không bị `hidden` khóa. |
| Gây lỗi runtime có kiểm soát | Dùng môi trường thử nghiệm có lỗi script | Lõi HTML vẫn có nghĩa; không giả trạng thái thành công. |
| Tắt CSS | Chặn stylesheet hoặc vô hiệu style tùy biến | Thứ tự DOM và nhãn có nghĩa; menu/link vẫn đi tới đích. |
| Chặn ảnh | Chặn file ảnh hoặc URL media | `alt` phù hợp và dữ liệu quan trọng có sẵn trong văn bản. |
| Chặn font tùy chỉnh | Chặn file font | Chữ/glyph quan trọng không mất; các nút có tên rõ. |
| Chặn API lịch | Trả lỗi 500 hoặc chặn API | Hiện thông báo “Không kiểm tra được”, có đường tiếp tục hợp lệ. |
| Giả lập request timeout | Mạng chậm đến mức API không phản hồi kịp | Không kẹt “Đang tải” vô hạn; có khả năng thử lại. |
| Ngắt mạng sau khi gửi | Gửi request thử nghiệm rồi ngắt kết nối | Không tự xác nhận thành công; có đường tra cứu hoặc giải quyết trạng thái. |
| Tắt video/audio | Chặn file media | Phụ đề/bản bằng chữ có đường truy cập độc lập. |
| Chặn iframe | Chặn nội dung nhúng | Địa chỉ và liên kết khác vẫn hiển thị. |
| Chỉ bàn phím | Tab, Shift+Tab, Enter, Space | Focus dễ nhận biết; link/button đúng hành vi. |
| Trình đọc màn hình | Duyệt landmarks, headings, images, labels và status | Nội dung có tên rõ; thông báo lỗi được tiếp cận; không chỉ có màu/icon. |
| Phóng to/chữ lớn | Zoom cao, thử viewport nhỏ | Không bị cắt nội dung, focus và nút vẫn thấy được. |

### Quy trình với DevTools

1. Mở trang thử nghiệm bằng trình duyệt; kiểm tra **HTML ban đầu** có các mục thiết yếu.
2. Trong tab **Network**, bật chế độ mạng chậm; quan sát nội dung nào xuất hiện trước CSS, ảnh và script.
3. Chặn một tài nguyên cụ thể (ảnh, stylesheet hoặc script), tải lại và thử tác vụ từ đầu.
4. Chặn endpoint API, nhấn “Kiểm tra lịch còn trống”; trạng thái phải chuyển từ “Đang kiểm tra” sang thông báo lỗi có hành động tiếp theo.
5. Tắt JavaScript và tải lại. Bấm Tab tới skip link, liên kết điều khoản, trường và nút Gửi. Không sử dụng DevTools để “mở thủ công” vùng hidden rồi coi đó là hành vi đạt yêu cầu.
6. Tắt CSS hoặc dùng chế độ đọc không có style; xác nhận các heading, bảng, nhãn và liên kết giữ thứ tự hợp lý.
7. Dùng một trình đọc màn hình khả dụng để kiểm tra ảnh có `alt`, tên nút và các thông báo `role="status"`; không chỉ dựa vào kết quả của công cụ tự động.
8. Với backend thử nghiệm được phép, thử trường sai, request quá lớn và gửi lặp; máy chủ phải thực sự từ chối/kiểm soát, không chỉ trình duyệt chặn.
9. Xác minh trạng thái sau khi gửi theo dữ liệu thật của hệ thống; không sử dụng thông tin cá nhân hoặc mật khẩu thật khi chụp log/ảnh thử nghiệm.

### Kiểm thử bằng người dùng: đọc ra điều họ hiểu

Ngoài xem thuộc tính trong DevTools, hãy thử đặt câu hỏi:

- “Tiền cọc của phòng này là bao nhiêu?”
- “Nếu không xem được ảnh, bạn còn biết khoản phí nào cần xác nhận?”
- “Bạn có thể tới trang điều khoản bằng bàn phím không?”
- “Khi hệ thống nói không kiểm tra được lịch, bạn hiểu rằng đã đặt được lịch hay chưa?”
- “Nếu gửi form mà mạng lỗi, bạn biết cách kiểm tra trạng thái không?”

Nếu câu trả lời không rõ khi một tài nguyên bị chặn, vấn đề thường nằm ở **mô hình thông tin và luồng tác vụ**, không chỉ ở một thuộc tính ARIA.

## 18. Những lỗi phổ biến và cách sửa

| Cách làm chưa phù hợp | Hệ quả | Cách sửa |
| --- | --- | --- |
| Nội dung giá/cọc chỉ có trong ảnh. | Ảnh lỗi hoặc không nhìn được là mất dữ liệu. | Đưa chi phí ra văn bản hoặc bảng HTML, thêm `alt` phù hợp cho ảnh. |
| Banner nền CSS chứa chữ khuyến mại duy nhất. | Tắt CSS là mất thông báo. | Đặt chữ thật trong HTML; nền chỉ trang trí. |
| Nút chỉ là glyph từ icon font. | Font lỗi là mất ý nghĩa, người dùng khó nhận biết. | Cho nút tên văn bản hoặc accessible name phù hợp. |
| Đảo thứ tự HTML để thuận tiện layout CSS. | Khi CSS tắt/thứ tự đọc, nội dung sai ngữ cảnh. | Chọn thứ tự DOM có nghĩa trước, CSS chỉ trình bày. |
| Ẩn điều khoản bắt buộc bằng `hidden` rồi chờ JS mở. | JS không tải là mất điều khoản. | Hiển thị thông tin thiết yếu ngay trong HTML. |
| Dùng `details` để giấu mọi khoản phí. | Người dùng có thể bỏ qua dữ liệu quyết định. | Giữ chi phí chính ngoài details; phần phụ mới thu gọn. |
| Dùng `span onclick` làm liên kết. | Không có hành vi liên kết/keyboard gốc khi JS lỗi. | Dùng `a href` thật. |
| Dùng `href="#"` để “xem điều khoản”. | Không có đích tài liệu thật. | Trỏ tới URL/fragment có nội dung thực. |
| Phương án dự phòng chỉ có trong `noscript`. | Script 404/runtime lỗi nhưng `noscript` không hiện. | HTML cơ bản tự hoàn chỉnh; noscript chỉ giải thích. |
| Nút phụ thuộc JS hiển thị ngay trước khi gắn handler. | Người dùng bấm mà không có tác dụng. | Ẩn nút phụ, chỉ hiện sau khi listener đã sẵn sàng. |
| Dùng `aria-expanded` mà không mở/đóng thật. | Trạng thái trợ năng không khớp giao diện. | Đồng bộ thuộc tính và trạng thái DOM. |
| Form chỉ có `button type="button"` gọi `fetch()`. | JS lỗi thì không gửi được. | Dùng `form action/method` + `button type="submit"`. |
| Chỉ kiểm tra trường ở JS rồi tin dữ liệu. | Request trực tiếp vượt qua ràng buộc. | Backend kiểm tra kiểu, độ dài, quyền và nghiệp vụ. |
| Để vùng “Đang tải” vô thời hạn khi API lỗi. | Người dùng không biết làm gì tiếp. | Bắt lỗi/timeout, thông báo trạng thái và đường thử lại. |
| Chỉ dùng spinner hoặc màu để báo kết quả. | Thông tin không rõ khi hình/CSS lỗi. | Dùng thông báo bằng văn bản có ý nghĩa. |
| Báo “Đã đặt lịch” sau khi người dùng nhấn nút. | Có thể sai nếu backend từ chối. | Chỉ báo thành công sau xác nhận thật. |
| Đặt transcript duy nhất bên trong `video`. | Video tải lỗi chưa chắc hiện nội dung fallback bên trong. | Bản chữ/liên kết đặt ngoài media element. |
| Iframe bản đồ không có tên/địa chỉ bên ngoài. | Không dùng được khi embed lỗi. | Dùng `title` và địa chỉ, hướng dẫn, link độc lập. |
| Ẩn vùng đang chứa focus. | Bàn phím/trình đọc màn hình có thể mất vị trí. | Quản lý focus về điểm điều khiển hợp lý. |
| Chỉ chạy kiểm tra tự động khi mạng tốt. | Bỏ sót lỗi tương tác và hiểu nhầm trạng thái. | Kết hợp kiểm thử tải lỗi, bàn phím, reader và người dùng. |

## 19. Bài thực hành: cứu một trang phòng khi script và ảnh không tải

### Đề bài

Một trang cho thuê có **phòng giả định P305**, với những dữ kiện bắt buộc:

- Giá thuê **6.000.000 đồng/tháng**.
- Tiền cọc **6.000.000 đồng**.
- Điện và nước **tính riêng**, cần xác nhận đơn giá.
- Điều khoản hoàn cọc có trang đầy đủ tại **`/hop-dong/hoan-coc`** (URL minh họa).
- Ảnh phòng là thông tin minh họa; khi ảnh không tải, **giá và điều kiện** vẫn phải đọc được.
- Mẹo kiểm tra phòng là nội dung **bổ sung**, có thể thu gọn.
- Biểu mẫu liên hệ gồm **họ tên**, **email**, gửi POST đến **`/yeu-cau-xem-phong`** (endpoint minh họa); backend phải kiểm tra lại dữ liệu.
- Nếu tính năng kiểm tra lịch qua API thất bại, không được báo “Đã có lịch”, chỉ được nói **“Chưa kiểm tra được; vui lòng thử lại hoặc gửi yêu cầu để xác nhận.”**

Mã ban đầu:

```html
<div class="phong">
  <img src="/media/phong-P305.jpg">

  <div id="phi-an" hidden>
    <p>Giá thuê: 6.000.000 đồng/tháng.</p>
    <p>Tiền cọc: 6.000.000 đồng.</p>
    <p>Điện, nước tính riêng.</p>
  </div>

  <span onclick="hienPhi()">Xem đầy đủ chi phí</span>
  <a href="#" onclick="moHopDong()">Điều khoản hoàn cọc</a>

  <div id="meo-an" hidden>
    <p>Thử khóa cửa, nước và ổ điện nếu được phép.</p>
  </div>

  <form id="lien-he">
    <input name="ho_ten" placeholder="Họ tên">
    <input name="email" placeholder="Email">
    <button type="button" onclick="guiAjax()">Gửi</button>
  </form>

  <p id="trang-thai" style="color: green">Đã có lịch</p>
</div>
```

**Yêu cầu:**

1. Chỉ ra ít nhất **tám vấn đề** về nội dung thiết yếu, ngữ nghĩa HTML, nhãn, điều hướng, phương án khi JS/ảnh/CSS lỗi và trạng thái từ API.
2. Viết HTML cho trang trong đó **giá/cọc/điện nước** hiện rõ mà không cần mở panel.
3. Thêm `alt` đúng ngữ cảnh cho ảnh phòng, hoặc `alt=""` nếu ảnh thật sự chỉ trang trí và đã có thông tin đầy đủ bằng chữ.
4. Dùng `a href="/hop-dong/hoan-coc"` cho điều khoản; không dùng `href="#"`.
5. Dùng `details`/`summary` cho **mẹo bổ sung**, không giấu điều khoản bắt buộc trong details.
6. Tạo biểu mẫu `method="post" action="/yeu-cau-xem-phong"`, có `label`/`id`/`name`/`type="email"` và nút submit thật.
7. Thay “Đã có lịch” mặc định bằng trạng thái **chưa kiểm tra**, có đường báo lỗi khi API không hoạt động; không tự xác nhận có lịch.
8. Mô tả cách trang hoạt động khi JS bị tắt, ảnh lỗi và CSS lỗi.
9. Nêu cách backend kiểm tra đầu vào, bảo vệ quyền và tránh báo thành công sai khi mạng bị ngắt.

### Đáp án gợi ý: phần HTML chính không phụ thuộc JS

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
      <h1>Phòng P305</h1>

      <figure>
        <img
          src="/media/phong-P305.jpg"
          width="960"
          height="640"
          alt="Ảnh minh họa không gian bên trong phòng P305"
        >
        <figcaption>Ảnh minh họa phòng; thông tin phí ở bên dưới.</figcaption>
      </figure>

      <section aria-labelledby="chi-phi-p305">
        <h2 id="chi-phi-p305">Chi phí cần biết</h2>
        <dl>
          <dt>Giá thuê</dt>
          <dd>6.000.000 đồng/tháng</dd>
          <dt>Tiền cọc</dt>
          <dd>6.000.000 đồng</dd>
          <dt>Điện, nước</dt>
          <dd>Tính riêng; cần xác nhận đơn giá</dd>
        </dl>
        <p>
          Hãy đọc điều kiện trả cọc trước khi quyết định thuê.
          <a href="/hop-dong/hoan-coc">
            Đọc điều khoản hoàn cọc đầy đủ
          </a>.
        </p>
      </section>

      <section aria-labelledby="meo-p305">
        <h2 id="meo-p305">Mẹo khi xem phòng</h2>
        <details>
          <summary>Những việc có thể kiểm tra</summary>
          <p>
            Thử khóa cửa, nguồn nước và ổ điện nếu được phép.
          </p>
        </details>
      </section>

      <section aria-labelledby="lien-he-p305">
        <h2 id="lien-he-p305">Đăng ký xem phòng</h2>
        <p id="trang-thai-lich" role="status">
          Lịch xem phòng chưa được kiểm tra trực tuyến.
        </p>

        <form action="/yeu-cau-xem-phong" method="post">
          <input type="hidden" name="phong_id" value="P305">

          <p>
            <label for="ho-ten-p305">Họ và tên (bắt buộc)</label>
            <input
              id="ho-ten-p305"
              name="ho_ten"
              type="text"
              autocomplete="name"
              required
            >
          </p>

          <p>
            <label for="email-p305">Email (bắt buộc)</label>
            <input
              id="email-p305"
              name="email"
              type="email"
              autocomplete="email"
              required
            >
          </p>

          <button type="submit">Gửi yêu cầu xem phòng</button>
        </form>
      </section>
    </main>
  </body>
</html>
```

**Giải thích:** mọi thông tin quan trọng ở dạng HTML đọc được; ảnh có `alt` nhưng không mang khoản phí duy nhất; điều khoản là liên kết thật; mẹo mới được thu gọn. `form` có URL/method và nút gửi thực, không cần `guiAjax()`. Trạng thái lịch là “chưa được kiểm tra”, không khẳng định “đã có lịch”.

### Nếu bổ sung kiểm tra lịch bằng JavaScript

Thực hiện theo nguyên tắc ở **mục 12 và ví dụ hoàn chỉnh mục 16**:

1. Thêm nút kiểm tra lịch có `type="button"` và `hidden` mặc định.
2. Gắn listener để gọi endpoint hợp lệ, kiểm tra `response.ok` và nội dung kết quả.
3. Khi thành công, cập nhật văn bản trạng thái theo thông tin máy chủ.
4. Khi timeout hoặc lỗi, cập nhật “Chưa kiểm tra được; vui lòng thử lại hoặc gửi yêu cầu để xác nhận.”
5. Chỉ bỏ `hidden` của nút **sau khi listener đã sẵn sàng**.
6. **Không** xóa form hoặc đổi kết quả thành “Đã đặt lịch” chỉ vì yêu cầu kiểm tra API đã hoàn tất; POST xác nhận là một nghiệp vụ riêng.

### Tự kiểm chứng

1. Mở HTML: phải đọc được ngay **6.000.000 đồng/tháng**, **6.000.000 đồng tiền cọc** và điện/nước tính riêng.
2. Chặn ảnh `/media/phong-P305.jpg`: nội dung chi phí **không biến mất**; văn bản thay thế mô tả ý nghĩa ảnh.
3. Tắt JavaScript, tải lại: điều khoản, `details` và form vẫn có đường sử dụng theo hỗ trợ của trình duyệt.
4. Tắt CSS: thông tin vẫn theo thứ tự tiêu đề, chi phí, mẹo, liên hệ.
5. Dùng bàn phím Tab/Enter để tới liên kết điều khoản và nút gửi; thử mở `summary` bằng thao tác phù hợp.
6. Dùng trình đọc màn hình (nếu có) để kiểm tra tên ảnh, nhãn email, tiêu đề và trạng thái lịch.
7. Nếu bổ sung API, chặn kết nối API: không để “Đang kiểm tra” vô thời hạn, không báo lịch đã xác nhận.
8. Trong môi trường backend thử nghiệm được phép, gửi form với email sai; server từ chối và trả lỗi có thể sửa.
9. Thử mất kết nối sau khi nhấn gửi; không mặc định kết quả đã thành công hoặc thất bại, cần đường kiểm tra trạng thái theo ứng dụng.
10. Thử phóng to trang và thiết bị cảm ứng: link/nút/nhãn vẫn dùng được, không có thông tin chỉ hiện khi rê chuột.

### Các lỗi của mã ban đầu

- Ảnh không có `alt`.
- Giá thuê, tiền cọc và điện/nước **bị ẩn**.
- Chỉ có `span onclick` để mở khoản phí; không có điều khiển đúng ngữ nghĩa.
- Điều khoản là `href="#"`, không có đích tài liệu thật.
- Mẹo phụ bị `hidden` nhưng không có đường HTML để mở khi JS tắt.
- Form thiếu `action`, `method`.
- Trường thiếu `label` và `id`; placeholder không thay được nhãn.
- Email không khai báo `type="email"`.
- Nút gửi là `type="button"` nên phụ thuộc `guiAjax()`.
- Trạng thái “Đã có lịch” không có cơ sở từ máy chủ và chỉ được thể hiện bằng màu xanh.
- Không có thông báo lỗi API hoặc cách thử lại.
- Không có phương án rõ khi mạng lỗi trong lúc gửi.
- Không nhắc kiểm tra lại dữ liệu và quyền ở backend.

## Ghi nhớ

- **Khả năng tiếp cận phải tồn tại ngay cả khi một tài nguyên phụ bị lỗi.** Trước hết hãy bảo đảm thông tin, liên kết và tác vụ thiết yếu có trong HTML ban đầu, có ngữ nghĩa và đường sử dụng thực.
- Khi ảnh lỗi, `alt` diễn đạt ý nghĩa ảnh, nhưng **dữ liệu quyết định như giá/cọc cần có văn bản hoặc bảng HTML độc lập**. Ảnh nền hoặc icon font không được là nguồn duy nhất của thông tin.
- Khi CSS không tải, thứ tự DOM, tiêu đề, landmark, nhãn và tên nút/liên kết vẫn phải hợp lý; tránh dùng màu sắc hoặc vị trí thị giác làm tín hiệu duy nhất.
- Khi JavaScript không chạy, dùng `a href` thật, `form action/method` với nút submit và `details`/`summary` khi phù hợp. **`noscript` không tự cứu được tình huống một script bật nhưng 404 hoặc lỗi runtime.**
- Chỉ kích hoạt **tính năng tăng cường** sau khi mã xử lý đã sẵn sàng; nội dung quan trọng không nên bị giấu sau trạng thái `hidden` chỉ có JS mới mở.
- Khi API hoặc POST lỗi, **thông báo chính xác điều đã biết**: chưa kiểm tra được, đang xử lý, được xác nhận hay thất bại theo dữ liệu thật. Không tự cho rằng request chưa tới server hoặc đã thành công.
- Cung cấp bản chép lời/phụ đề và đường xem thông tin độc lập ngoài `video`/`audio`/`iframe`; kiểm thử cả khi media hỏng.
- Kết hợp chặn tài nguyên, mạng chậm, bàn phím, trình đọc màn hình, zoom và thử backend được phép. Điểm số công cụ tự động hoặc việc “nội dung có trong DOM” **không đủ để kết luận người dùng còn hoàn tất được tác vụ**.
