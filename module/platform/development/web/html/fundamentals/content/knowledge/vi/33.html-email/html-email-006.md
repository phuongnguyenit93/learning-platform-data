# Chuẩn bị phiên bản văn bản thuần nhất quán với nội dung và liên kết của email HTML

**Chương:** HTML email  
**Học phần:** WEB_HTML

Một nền tảng học HTML gửi thư thông báo có bài học mới. Người đọc dùng Gmail thấy một nút màu xanh **“Xem bài học”**. Người đọc khác cấu hình ứng dụng thư để xem văn bản thuần chỉ thấy câu “Chúng tôi có bài học mới”, không có URL nào để mở bài. Một người thứ ba dùng công cụ hỗ trợ đọc màn hình hoặc chuyển tiếp email sang hệ thống chỉ nhận text cũng không thể hoàn thành hành động quan trọng.

Vấn đề không chỉ là email HTML có đẹp hay không. **Một thông điệp có hai cách trình bày phải truyền đạt cùng ý nghĩa và dẫn người đọc tới cùng đích đến.**

Một thông báo đơn giản có thể có hai phiên bản:

**Phần HTML:**

```html
<h1>Bài học mới: Liên kết trong HTML</h1>

<p>
  Bài học giải thích cách dùng thẻ a để điều hướng
  giữa các tài liệu.
</p>

<p>
  <a href="https://hoc.example.org/vi/bai-hoc/lien-ket-html">
    Xem bài học
  </a>
</p>
```

**Phần văn bản thuần (`text/plain`):**

```text
BÀI HỌC MỚI: LIÊN KẾT TRONG HTML

Bài học giải thích cách dùng thẻ a để điều hướng
giữa các tài liệu.

Xem bài học:
https://hoc.example.org/vi/bai-hoc/lien-ket-html
```

Hai phiên bản khác **hình thức**, nhưng nhất quán về tiêu đề, thông tin chính, hành động và URL.

Bài này hướng dẫn xây dựng, kiểm tra và gửi **phiên bản văn bản thuần tương ứng với email HTML**. Trọng tâm vẫn là HTML: ngữ nghĩa của `<a>`, văn bản thay thế cho hình ảnh, cấu trúc thông tin, nội dung email thân thiện với các ứng dụng thư khác nhau và thiết kế có thể sử dụng được khi style, ảnh hoặc khả năng hiển thị HTML bị hạn chế. Đồng thời, bạn sẽ làm quen với **MIME `multipart/alternative`**, cơ chế phổ biến dùng để đóng gói hai cách biểu diễn của **cùng một email**.

Các URL `hoc.example.org`, địa chỉ `@example.org` và ngày giờ trong ví dụ là **dữ liệu minh họa**; chúng không đại diện một dịch vụ đã triển khai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tại sao một email HTML nên có phần **`text/plain`** thực sự hữu ích thay vì một dòng “Hãy bật HTML để xem”.
2. Phân biệt **hai phần MIME của cùng thông điệp** với việc gửi hai email riêng biệt.
3. Mô tả vai trò của `Content-Type: text/plain`, `Content-Type: text/html`, `charset=UTF-8` và `multipart/alternative`.
4. Dựng phiên bản text giữ nguyên **thông tin chính, tiêu đề, thời gian, điều kiện, lời kêu gọi hành động và URL** của bản HTML.
5. Biết chuyển `<a href>` thành **nhãn có nghĩa đi kèm URL đầy đủ**, kể cả liên kết hình ảnh hoặc CTA trình bày bằng bảng.
6. Phân biệt dấu `&amp;` dùng trong **HTML source** với `&` trong URL thật của phần văn bản thuần.
7. Trình bày nội dung text dễ đọc bằng đoạn ngắn, danh sách, tiêu đề và khoảng trắng mà không dựa vào CSS/Markdown renderer.
8. Dùng đúng mã hóa UTF-8, hiểu khác nhau giữa **charset** và **Content-Transfer-Encoding**, tránh làm hỏng dấu tiếng Việt.
9. Giữ nhất quán các liên kết cá nhân hóa, liên kết quản lý tùy chọn hoặc hủy nhận thư khi chúng có trong thông điệp.
10. Kiểm tra email ở chế độ HTML, plain text, chặn ảnh, màn hình hẹp, trình đọc màn hình và nguồn MIME thực tế.
11. Tạo mẫu email HTML và text song song từ cùng dữ liệu nguồn để giảm nguy cơ hai phiên bản lệch nhau.
12. Biết giới hạn kiểm thử: cùng nội dung không tự bảo đảm khả năng giao thư, bảo mật, tuân thủ pháp luật hay ứng dụng thư nào cũng hiển thị giống nhau.

---

## 1. Vì sao email cần cả HTML và văn bản thuần?

Trang web HTML được trình duyệt tải qua một URL. Email lại được **đóng gói thành thông điệp** và được nhiều ứng dụng thư xử lý theo khả năng hoặc cấu hình riêng.

Một số người nhận:

- Thích đọc văn bản thuần.
- Dùng ứng dụng thư hoặc bộ xử lý ít hỗ trợ HTML/CSS.
- Trích xuất nội dung thư để chuyển vào hệ thống khác.
- Dùng công nghệ hỗ trợ và cần cấu trúc chữ/link rõ ràng.
- Mở thư khi ảnh bên ngoài bị chặn hoặc mạng kém.
- Xem phần preview hoặc nội dung được chuyển tiếp dưới dạng văn bản.

**Không nên giả định người đọc luôn thấy đúng giao diện HTML do người gửi thiết kế.**

### 1.1. Văn bản thuần không phải một bản tóm tắt tùy ý

Email HTML:

```text
Bài mới: HTML Forms
Ngày học: 20/03/2027
Thời gian: 19:00 (UTC+07:00)
Mở bài học: URL A
Xem hướng dẫn: URL B
Ngừng nhận thông báo: URL C
```

Nếu phiên bản text chỉ có:

```text
Đã có bài học mới.
```

thì người nhận text bị mất **thời gian, thông tin hành động và đường dẫn**. Đây là sự khác biệt có ý nghĩa, không phải khác biệt giao diện.

### 1.2. “Nhất quán” không có nghĩa giống từng ký tự

HTML dùng heading, đoạn, danh sách, bảng trình bày và nút giả lập bằng liên kết. Text không có những thành phần đó.

| Thành phần HTML | Cách diễn đạt tương ứng trong text |
| --- | --- |
| `<h1>Thông báo bài học mới</h1>` | Một dòng tiêu đề rõ ràng |
| `<p>` | Đoạn văn, phân tách bằng dòng trống |
| `<ul><li>` | Danh sách bằng `-` hoặc số |
| `<strong>` | Dùng từ ngữ, dấu câu hoặc vị trí để tạo nhấn mạnh |
| `<a href="URL">Xem bài</a>` | `Xem bài: URL` |
| Hình chứa sơ đồ quan trọng | Mô tả nội dung sơ đồ bằng văn bản |
| CTA màu sắc | Nhãn hành động và URL trực tiếp |
| Bảng dữ liệu | Dòng có nhãn/trường hoặc danh sách dễ hiểu |
| Footer quản lý thông báo | Câu giải thích và URL tương ứng |

**Điều cần giống là ý nghĩa và khả năng hoàn thành tác vụ.**

### 1.3. Sự khác biệt nào chấp nhận được?

HTML có thể có:

- Logo trang trí.
- Màu thương hiệu.
- Border, khoảng trắng và font.
- Biểu tượng không cung cấp thông tin độc lập.
- Bố cục nhiều cột được trình bày đẹp.

Text không cần tái tạo những yếu tố trang trí đó. Nhưng text phải giữ những **thông tin được dùng để quyết định và hành động**.

### 1.4. Text cũng là một phần của khả năng chịu lỗi

Nếu ứng dụng thư không hiển thị HTML theo ý muốn, người đọc vẫn có thể:

1. Biết ai đang gửi và mục đích.
2. Hiểu nội dung chính.
3. Tìm được các URL quan trọng.
4. Biết phải làm gì tiếp theo.
5. Nhận ra điều kiện, thời hạn, giá hoặc cảnh báo liên quan nếu email có chúng.

Cũng như một trang web HTML nên có nội dung có nghĩa trước khi JavaScript tăng cường hoạt động, **email nên có một biểu diễn text độc lập**.

---

## 2. MIME `multipart/alternative`: hai cách biểu diễn của cùng thư

### 2.1. Phân biệt `text/plain` và `text/html`

Hai kiểu nội dung phổ biến:

```text
Content-Type: text/plain; charset=UTF-8
```

và:

```text
Content-Type: text/html; charset=UTF-8
```

Đây là **header MIME của từng phần thông điệp**, không phải HTML tag đặt trong `<body>`.

- `text/plain`: dữ liệu văn bản thuần; những chuỗi như `<h1>` hoặc `**đậm**` chỉ là ký tự nếu không có xử lý bổ sung.
- `text/html`: nội dung được ứng dụng thư diễn giải như HTML trong phạm vi mà nó hỗ trợ.

### 2.2. Dùng `multipart/alternative` để nhóm hai phiên bản

Một email có thể chứa:

```text
Email thông báo
└── multipart/alternative
    ├── text/plain; charset=UTF-8
    └── text/html; charset=UTF-8
```

Hai phần **không phải hai thông điệp độc lập** và thông thường không phải hai mục nội dung để người đọc buộc phải đọc nối tiếp. Chúng là **hai biểu diễn thay thế** của một nội dung.

Ứng dụng thư chọn biểu diễn mà nó có thể hoặc được cấu hình để sử dụng. Người dùng có thể ưu tiên chế độ text nếu ứng dụng hỗ trợ.

### 2.3. Thứ tự các phần

Theo quy ước của MIME `multipart/alternative`, các phần thường được xếp **từ định dạng ít phong phú hơn đến phong phú hơn**:

1. `text/plain`.
2. `text/html`.

Một ứng dụng hỗ trợ nhiều biểu diễn có thể ưu tiên biểu diễn phù hợp và thường chọn biểu diễn cuối mà nó hỗ trợ, theo cơ chế MIME tương ứng.

Điều đó **không có nghĩa** mọi ứng dụng thư đều luôn chọn HTML, hoặc text sẽ tự hiển thị nếu một ảnh trong HTML bị chặn.

### 2.4. Sơ đồ MIME tối giản bằng nội dung ASCII

Ví dụ sau minh họa **hình dạng một thông điệp MIME**, dùng chữ ASCII để tách riêng ý tưởng MIME khỏi phần mã hóa tiếng Việt. Đây là mẫu học thuật, chưa phải một thông điệp sản xuất có đầy đủ mọi header vận chuyển.

```text
From: "HTML Lessons" <notice@example.org>
To: "Learner" <learner@example.net>
Subject: New HTML lesson
MIME-Version: 1.0
Content-Type: multipart/alternative; boundary="alt-demo"

--alt-demo
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 7bit

New lesson: HTML links.

Read the lesson:
https://hoc.example.org/en/lessons/html-links

--alt-demo
Content-Type: text/html; charset=UTF-8
Content-Transfer-Encoding: 7bit

<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>New HTML lesson</title>
</head>
<body>
  <h1>New lesson: HTML links</h1>
  <p>
    <a href="https://hoc.example.org/en/lessons/html-links">
      Read the lesson
    </a>
  </p>
</body>
</html>

--alt-demo--
```

Trong một thông điệp MIME thực, các dòng và ranh giới phần được mã hóa/vận chuyển theo các quy tắc của định dạng email; thư viện gửi email thường tự xử lý những chi tiết đó.

### 2.5. Không tự gõ boundary trong body HTML

Giá trị:

```text
boundary="alt-demo"
```

thuộc phần **đóng gói MIME bên ngoài**, không phải thuộc tính của thẻ HTML.

Không viết:

```html
<body>
  --alt-demo
  ...
</body>
```

và nghĩ rằng ứng dụng thư sẽ tự nhận ra phiên bản text. Thay vào đó, hệ thống gửi email phải tạo **đúng MIME parts**.

### 2.6. `multipart/alternative` khác `multipart/mixed`

`multipart/mixed` thường dùng khi thông điệp gồm nhiều phần độc lập như nội dung thư và tệp đính kèm.

`multipart/alternative` biểu diễn **nhiều phiên bản thay thế của cùng nội dung**.

Email có file đính kèm hoặc ảnh nội tuyến có thể có cấu trúc MIME lồng nhau, chẳng hạn dùng `multipart/related` hoặc `multipart/mixed` bao quanh các phần thích hợp. Không nên tùy tiện nhồi tệp đính kèm vào plain text như thể nó là một đoạn văn.

### 2.7. Nên để thư viện tạo MIME

Ở mức triển khai, một dịch vụ gửi email đáng tin cậy thường nhận hai trường dữ liệu tương đương:

```text
subject   = Tiêu đề email
text      = Bản văn bản thuần
html      = Bản HTML
```

Sau đó nó tạo thông điệp MIME và xử lý encoding/headers theo API thực tế của thư viện.

Đây là **mô hình giao diện** chứ không phải tên trường bắt buộc trong mọi SDK. Không nên tự nối chuỗi MIME thủ công rồi gửi như một tệp HTML thông thường.

---

## 3. Bước đầu tiên: lập “hợp đồng nội dung”

Trước khi viết HTML/CSS, hãy liệt kê những thông tin **bắt buộc xuất hiện ở cả hai phiên bản**.

Ví dụ một email thông báo giả định:

| Mã | Thành phần | Giá trị cần có |
| --- | --- | --- |
| `TITLE` | Tiêu đề nội dung | Bài học mới: Liên kết trong HTML |
| `SUMMARY` | Mô tả | Cách tạo liên kết điều hướng, hiểu `href` và văn bản liên kết |
| `TIME` | Thời điểm mở buổi học | 20/03/2027, 19:00 (UTC+07:00) |
| `CTA_LABEL` | Nhãn hành động chính | Xem bài học |
| `CTA_URL` | URL bài học | `https://hoc.example.org/vi/bai-hoc/lien-ket-html` |
| `HELP_LABEL` | Nhãn hỗ trợ | Xem hướng dẫn truy cập |
| `HELP_URL` | URL hỗ trợ | `https://hoc.example.org/vi/huong-dan/truy-cap` |
| `PREFERENCES` | Quản lý thông báo | `https://hoc.example.org/vi/tai-khoan/thong-bao` |

Đây là dữ kiện **minh họa để học cách đối chiếu**. Trong sản phẩm thật, dữ liệu thời gian, link và trạng thái phải đến từ nguồn chính thức.

### 3.1. Phân biệt nội dung và trình bày

**Nội dung:**

```text
Xem bài học → URL
```

**Trình bày HTML:**

```html
<a
  href="https://hoc.example.org/vi/bai-hoc/lien-ket-html"
  style="display:inline-block;padding:12px 18px;background:#174e82;color:#fff"
>
  Xem bài học
</a>
```

**Trình bày text:**

```text
Xem bài học:
https://hoc.example.org/vi/bai-hoc/lien-ket-html
```

Màu xanh, padding và border không nằm trong hợp đồng nội dung. Nhãn và URL **có**.

### 3.2. Hợp đồng nội dung giúp phát hiện lỗi

Nếu HTML ghi:

```text
Thời gian: 19:00
```

nhưng text ghi:

```text
Thời gian: 20:00
```

thì hai phiên bản **mâu thuẫn**. Lỗi này nguy hiểm hơn việc bản text không có khung màu.

Nếu HTML có link quản lý tùy chọn thông báo mà text thiếu hoàn toàn, người dùng chế độ text không có cùng cách tự quản lý nhận thư.

### 3.3. Nhóm thông tin theo mức quan trọng

Một mẫu phân loại:

- **Bắt buộc:** tiêu đề, mục đích, thời điểm, giá/điều kiện/giới hạn nếu liên quan, CTA và URL, thông tin hỗ trợ quan trọng.
- **Nên có:** giới thiệu ngắn, chi tiết giúp người đọc quyết định, thông tin quản lý tùy chọn hoặc ngừng nhận thông báo khi thông điệp có chức năng đó.
- **Trang trí:** logo lặp lại tên thương hiệu, viền màu, nền ảnh, icon không mang thông tin.

Với thông điệp có nội dung nghiệp vụ quan trọng, không được bỏ các điều kiện chỉ vì “phiên bản text cần ngắn”.

---

## 4. Cặp email hoàn chỉnh: bản HTML và bản văn bản thuần

Phần này dùng **cùng một thông báo** với các liên kết và thời điểm giống nhau.

### 4.1. Email HTML

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1"
  >

  <title>Bài học mới: Liên kết trong HTML</title>
</head>

<body style="margin:0;padding:0;background:#f3f6f9;">
  <table
    role="presentation"
    width="100%"
    cellspacing="0"
    cellpadding="0"
    border="0"
  >
    <tr>
      <td align="center" style="padding:24px 12px;">
        <table
          role="presentation"
          width="100%"
          cellspacing="0"
          cellpadding="0"
          border="0"
          style="max-width:600px;background:#fff;"
        >
          <tr>
            <td
              style="padding:24px;font-family:Arial,sans-serif;
                     color:#1d2935;line-height:1.5;"
            >
              <p style="margin:0 0 16px;">
                Nền tảng học HTML
              </p>

              <h1
                style="font-size:26px;line-height:1.25;
                       margin:0 0 18px;"
              >
                Bài học mới: Liên kết trong HTML
              </h1>

              <p>
                Bài học giải thích cách tạo liên kết
                điều hướng, sử dụng thuộc tính
                <code>href</code> và viết văn bản
                liên kết có ý nghĩa.
              </p>

              <p>
                <strong>Thời gian:</strong>
                20/03/2027, 19:00 (UTC+07:00)
              </p>

              <p>
                <a
                  href="https://hoc.example.org/vi/bai-hoc/lien-ket-html"
                  style="display:inline-block;
                         padding:12px 18px;
                         background:#174e82;
                         color:#fff;
                         text-decoration:none;"
                >
                  Xem bài học
                </a>
              </p>

              <p>
                Nếu không mở được nút, hãy dùng
                liên kết trực tiếp:
                <a
                  href="https://hoc.example.org/vi/bai-hoc/lien-ket-html"
                >
                  https://hoc.example.org/vi/bai-hoc/lien-ket-html
                </a>
              </p>

              <h2
                style="font-size:18px;margin:24px 0 10px;"
              >
                Cần hỗ trợ?
              </h2>

              <p>
                <a href="https://hoc.example.org/vi/huong-dan/truy-cap">
                  Xem hướng dẫn truy cập
                </a>
              </p>

              <p style="font-size:14px;">
                Bạn có thể
                <a href="https://hoc.example.org/vi/tai-khoan/thong-bao">
                  quản lý tùy chọn thông báo
                </a>.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
```

**Điểm cần chú ý:**

- `<html lang="vi">` mô tả ngôn ngữ nội dung của HTML.
- `<h1>` chứa tên bài học thực, không chỉ là chữ được vẽ trong ảnh.
- CTA là `<a href>`, không phải `<button onclick>`; ứng dụng thư thường hạn chế JavaScript.
- Các bảng trong ví dụ dùng **bố cục trình bày**, không chứa dữ liệu dạng bảng. `role="presentation"` diễn tả ý định này trong môi trường hỗ trợ ARIA; hỗ trợ email client có thể khác nhau.
- Các link xuất hiện trong HTML là **URL minh họa**, không dẫn tới trang được bảo đảm tồn tại.
- Có một liên kết trực tiếp dự phòng bên dưới nút, nhưng nó trỏ **cùng URL**. Không xem đây là hai hành động khác nhau.

### 4.2. Email văn bản thuần

```text
NỀN TẢNG HỌC HTML

BÀI HỌC MỚI: LIÊN KẾT TRONG HTML

Bài học giải thích cách tạo liên kết điều hướng,
sử dụng thuộc tính href và viết văn bản liên kết
có ý nghĩa.

Thời gian:
20/03/2027, 19:00 (UTC+07:00)

Xem bài học:
https://hoc.example.org/vi/bai-hoc/lien-ket-html

CẦN HỖ TRỢ?

Xem hướng dẫn truy cập:
https://hoc.example.org/vi/huong-dan/truy-cap

Quản lý tùy chọn thông báo:
https://hoc.example.org/vi/tai-khoan/thong-bao
```

Đây là **text thật**, không phải HTML đã xóa thẻ nhưng còn các ký tự không đọc được. Người nhận có thể hiểu nội dung, mở bài và tìm hỗ trợ nếu ứng dụng thư hiển thị plain text.

### 4.3. Đối chiếu hai phiên bản

| Nội dung | HTML | Text | Kết luận |
| --- | --- | --- | --- |
| Tên đơn vị | Nền tảng học HTML | NỀN TẢNG HỌC HTML | Nhất quán |
| Tiêu đề bài | Bài học mới: Liên kết trong HTML | Cùng tiêu đề | Nhất quán |
| Mô tả chính | Có | Có | Nhất quán |
| Thời điểm | 20/03/2027, 19:00 (UTC+07:00) | Giống hệt | Nhất quán |
| Nhãn CTA | Xem bài học | Xem bài học | Nhất quán |
| URL CTA | `/vi/bai-hoc/lien-ket-html` | Cùng URL | Nhất quán |
| Hỗ trợ | Hướng dẫn truy cập | Cùng URL | Nhất quán |
| Tùy chọn thông báo | Có | Có | Nhất quán |
| Màu, padding, nền | Có | Không | Khác biệt trình bày chấp nhận được |

### 4.4. Không nhất thiết lặp URL hai lần trong plain text

HTML dùng một nút và thêm một link trực tiếp dự phòng **cùng đích**. Plain text chỉ cần một nhãn và URL:

```text
Xem bài học:
https://hoc.example.org/vi/bai-hoc/lien-ket-html
```

Không cần lặp cùng URL hai lần chỉ vì HTML có hai phần tử `<a>` trùng đích. Yêu cầu là bảo toàn **đường hành động**, không phải giữ số lượng thẻ hay số lần liên kết xuất hiện.

### 4.5. Trường hợp email có dữ liệu thay đổi theo người nhận

Nếu thời gian, ngôn ngữ hoặc link được cá nhân hóa, cả hai phiên bản phải được dựng từ **cùng dữ liệu của đúng người nhận**.

Không viết một bản HTML bằng dữ liệu mới và bản text từ cache cũ. Sai lệch có thể dẫn người nhận đến sai buổi học hoặc tài khoản.

---

## 5. Chuyển liên kết HTML sang văn bản thuần đúng cách

Trong email HTML, một link có hai phần quan trọng:

```html
<a href="https://hoc.example.org/vi/bai-hoc/lien-ket-html">
  Xem bài học
</a>
```

- **Nhãn:** “Xem bài học”.
- **Đích:** URL trong `href`.

Bản text phải làm rõ cả hai:

```text
Xem bài học:
https://hoc.example.org/vi/bai-hoc/lien-ket-html
```

### 5.1. Không chỉ giữ nhãn, bỏ URL

Sai:

```text
Xem bài học
```

Người nhận plain text không biết phải mở ở đâu.

### 5.2. Không chỉ giữ URL nếu ý định không rõ

Một chuỗi dài:

```text
https://hoc.example.org/vi/bai-hoc/lien-ket-html
```

có thể đủ với trang đơn giản, nhưng nếu thư có nhiều liên kết, nên ghi nhãn cụ thể:

```text
Bài học Liên kết trong HTML:
https://hoc.example.org/vi/bai-hoc/lien-ket-html

Hướng dẫn truy cập:
https://hoc.example.org/vi/huong-dan/truy-cap
```

### 5.3. Không dùng một nhãn mơ hồ cho nhiều đích

Trong HTML:

```html
<p><a href="/vi/bai-hoc/html">Bấm vào đây</a></p>
<p><a href="/vi/bai-hoc/css">Bấm vào đây</a></p>
```

Người dùng đọc qua danh sách link khó phân biệt ý định, còn bản text nếu chỉ giữ “Bấm vào đây” sẽ càng khó hiểu.

Cải thiện cả hai phiên bản:

```html
<p><a href="/vi/bai-hoc/html">Đọc bài HTML</a></p>
<p><a href="/vi/bai-hoc/css">Đọc bài CSS</a></p>
```

```text
Đọc bài HTML:
https://hoc.example.org/vi/bai-hoc/html

Đọc bài CSS:
https://hoc.example.org/vi/bai-hoc/css
```

Trong email thật, ưu tiên URL đầy đủ cho bản text.

### 5.4. Link chỉ nằm trên hình ảnh cũng phải có đường text

Ví dụ yếu:

```html
<a href="https://hoc.example.org/vi/bai-hoc/html">
  <img src="https://cdn.example.org/banner.png" alt="">
</a>
```

Nếu không có nhãn chữ và ảnh bị chặn, người đọc có thể không nhận ra đây là một liên kết quan trọng.

Tốt hơn:

```html
<p>
  <a href="https://hoc.example.org/vi/bai-hoc/html">
    <img
      src="https://cdn.example.org/banner.png"
      alt="Mở bài học HTML"
      width="560"
      height="240"
    >
  </a>
</p>

<p>
  <a href="https://hoc.example.org/vi/bai-hoc/html">
    Mở bài học HTML
  </a>
</p>
```

Và text:

```text
Mở bài học HTML:
https://hoc.example.org/vi/bai-hoc/html
```

Tránh lặp tên truy cập gây rối trong HTML nếu bố cục đã có một link text tương ứng; cần kiểm tra cách client công bố liên kết ảnh và nội dung gần kề bằng công nghệ hỗ trợ.

### 5.5. Link `mailto:` cũng cần mô tả ý định

HTML:

```html
<a href="mailto:hotro@example.org">
  Liên hệ hỗ trợ
</a>
```

Text:

```text
Liên hệ hỗ trợ:
hotro@example.org
```

Bạn có thể dùng `mailto:hotro@example.org` nếu muốn biểu diễn URI, nhưng địa chỉ email thuần thường dễ đọc và sao chép hơn.

### 5.6. Link `tel:` và các URI khác

HTML:

```html
<a href="tel:+842800000000">
  Gọi bộ phận hỗ trợ
</a>
```

Text:

```text
Gọi bộ phận hỗ trợ:
+84 28 0000 0000
```

Hai cách có thể khác định dạng nhưng phải cùng **đích liên hệ**. Chỉ đưa số điện thoại nếu dịch vụ thực sự có số đó; các số ở đây hoàn toàn giả định.

### 5.7. Đường dẫn tương đối thường không phù hợp cho email

Trong một trang web, có thể viết:

```html
<a href="/vi/bai-hoc/html">Mở bài</a>
```

Nhưng nội dung email không có một base URL website ổn định giống trang web. Các ứng dụng thư có thể xử lý link tương đối không nhất quán hoặc không thể xác định được origin.

Nên tạo URL tuyệt đối:

```html
<a href="https://hoc.example.org/vi/bai-hoc/html">
  Mở bài
</a>
```

Bản text cũng dùng:

```text
https://hoc.example.org/vi/bai-hoc/html
```

---

## 6. Điểm dễ sai: `&amp;` trong HTML khác `&` trong URL text

Giả sử URL thật:

```text
https://hoc.example.org/vi/bai-hoc/html?src=email&campaign=co-ban
```

Đường dẫn có hai query parameters:

- `src=email`
- `campaign=co-ban`

### 6.1. Trong HTML source, encode dấu `&` của thuộc tính

```html
<a
  href="https://hoc.example.org/vi/bai-hoc/html?src=email&amp;campaign=co-ban"
>
  Xem bài HTML
</a>
```

`&amp;` là **HTML character reference** biểu diễn ký tự `&` trong giá trị thuộc tính sau khi HTML được parse.

### 6.2. Trong text/plain, viết URL thật

```text
Xem bài HTML:
https://hoc.example.org/vi/bai-hoc/html?src=email&campaign=co-ban
```

Không viết:

```text
https://hoc.example.org/vi/bai-hoc/html?src=email&amp;campaign=co-ban
```

trong phần text/plain thông thường. Ở đó, `&amp;` có thể bị hiểu như **chuỗi ký tự** và làm sai URL thật.

### 6.3. So sánh URL đã được HTML parser giải mã

HTML:

```html
<a
  id="cta"
  href="https://hoc.example.org/vi/bai-hoc/html?src=email&amp;campaign=co-ban"
>
  Xem bài
</a>
```

Khi browser parse:

```js
const link = document.querySelector("#cta");

console.log(link.href);
```

Giá trị thường là URL tuyệt đối chứa ký tự `&` thực tế, không phải chuỗi source `&amp;`.

Khi đối chiếu HTML với text, cần so sánh **đích URL sau khi giải mã HTML entity**, không so sánh nguyên từng ký tự source HTML.

### 6.4. URL-encoding là tầng khác HTML-encoding

Nếu query parameter chứa dấu cách, ký tự Unicode hoặc những ký tự đặc biệt, URL cần được tạo/percent-encode đúng cách.

Ví dụ minh họa:

```text
https://hoc.example.org/tim-kiem?q=HTML%20email
```

Đây là **percent-encoding trong URL**, không phải HTML entity.

Khi nhúng URL đó vào HTML, vẫn phải escape `&` nếu có nhiều query parameters.

**Quy trình đúng:** Tạo URL hợp lệ → dùng cùng URL cho hai phiên bản → escape cho **ngữ cảnh HTML attribute** ở bản HTML → xuất URL trực tiếp đã mã hóa hợp lệ trong bản text.

### 6.5. Đừng làm mất tham số phân biệt URL

Nếu HTML trỏ:

```text
https://hoc.example.org/bai-hoc/html?language=vi
```

nhưng text trỏ:

```text
https://hoc.example.org/bai-hoc/html?language=en
```

đây là **sai khác nghiệp vụ**.

Tương tự, việc bỏ một tham số định tuyến, xác nhận hoặc chiến dịch có thể làm hai bản không còn cùng hành động. Không được tùy tiện “rút gọn URL cho đẹp” khi đó là URL chứa thông tin thiết yếu.

---

## 7. Văn bản thuần không phải Markdown

Một email text/plain thông thường không được bảo đảm có renderer Markdown.

Đừng tạo:

```text
# Bài học mới

[Xem bài học](https://hoc.example.org/vi/bai-hoc/html)

**Thời gian:** 19:00
```

rồi mặc định mọi ứng dụng thư sẽ tự biến nó thành heading, link và chữ đậm. Nhiều ứng dụng có thể hiển thị **nguyên dấu `#`, `[]()`, `**`**.

### 7.1. Dùng cấu trúc chữ đơn giản

```text
BÀI HỌC MỚI: LIÊN KẾT HTML

Nội dung:
- Tạo liên kết bằng thẻ a.
- Hiểu href.
- Viết tên liên kết rõ ràng.

Thời gian:
20/03/2027, 19:00 (UTC+07:00)

Xem bài:
https://hoc.example.org/vi/bai-hoc/html
```

Ưu điểm:

- Không cần HTML renderer.
- Không cần CSS.
- Có thể đọc theo thứ tự từ trên xuống.
- Nhãn của URL vẫn có nghĩa khi văn bản được sao chép.

### 7.2. Khoảng trắng phải có chủ ý

Nên:

```text
HƯỚNG DẪN TRUY CẬP

1. Mở đường dẫn bài học.
2. Đăng nhập nếu hệ thống yêu cầu.
3. Đọc phần mục tiêu trước khi làm bài tập.
```

Tránh:

```text
HƯỚNG DẪN     TRUY CẬP     1. Mở...    2. Đăng nhập...
```

vì khoảng trắng có thể bị hiển thị khác nhau trên mobile hoặc khi copy.

### 7.3. Không căn cột bằng nhiều khoảng trắng

Một bảng văn bản kiểu:

```text
Bài                       Giá   Trạng thái
HTML                      0     Mở
CSS                       0     Mở
```

có thể bị lệch nếu ứng dụng thư dùng font tỷ lệ hoặc màn hình hẹp.

Với dữ liệu ít, dùng bản ghi có nhãn:

```text
Bài: HTML
Giá: 0
Trạng thái: Mở

Bài: CSS
Giá: 0
Trạng thái: Mở
```

Nếu cần bảng dữ liệu phức tạp, có thể cung cấp link tới trang web dễ tiếp cận chứa bảng đầy đủ, đồng thời vẫn giữ **thông tin quyết định quan trọng** trong text.

### 7.4. Đừng lạm dụng ký hiệu nghệ thuật

Các đoạn:

```text
==============================================
****  XEM BÀI NGAY!!!  ****
==============================================
```

có thể làm một số công cụ hỗ trợ đọc khó chịu hoặc tạo nhiễu trên màn hình hẹp.

Dùng tiêu đề ngắn, dòng trống và dấu câu tự nhiên. Không cần mô phỏng mọi viền khung HTML.

### 7.5. Emoji là bổ sung, không thay thế nội dung

Nếu HTML dùng biểu tượng lịch cùng thời gian, text có thể ghi:

```text
Thời gian: 20/03/2027, 19:00 (UTC+07:00)
```

Không cần dùng biểu tượng lịch làm tín hiệu duy nhất. Emoji có thể hiển thị/phát âm khác nhau; **nhãn văn bản** bền vững hơn.

---

## 8. Độ dài dòng, URL dài và xuống dòng

### 8.1. Đoạn văn nên dễ đọc trên màn hình hẹp

Với phần văn bản thường, có thể cân nhắc giới hạn dòng quanh **mức 70–78 ký tự** để người đọc dễ theo dõi trong nhiều môi trường. Đây là **hướng dẫn trình bày**, không phải yêu cầu cắt mọi dòng bằng mọi giá.

Ví dụ:

```text
Bài học này giới thiệu cách tạo liên kết đến trang khác,
liên kết nội bộ và liên kết đến một đoạn trong tài liệu.
```

### 8.2. Không chèn dòng mới vào giữa URL

Không nên:

```text
https://hoc.example.org/vi/bai-hoc/
lien-ket-html?src=email
```

Ứng dụng thư có thể không ghép hai dòng thành một URL. Người đọc cũng khó sao chép.

Tốt hơn:

```text
https://hoc.example.org/vi/bai-hoc/lien-ket-html?src=email
```

Hãy để ứng dụng thư tự hiển thị URL dài theo khả năng; đừng tự tạo khoảng trắng hoặc dấu xuống dòng bên trong chuỗi đích.

### 8.3. Không tự cắt bỏ query parameter

Một URL dài có thể chứa các tham số giúp hệ thống xác định đúng tác vụ. Cắt bớt phần cuối để phù hợp một dòng có thể làm link không hoạt động.

Nếu URL thật quá dài, có thể cung cấp một **URL ngắn thuộc domain được kiểm soát và chuyển hướng được kiểm thử**, nhưng phải bảo đảm:

- Link HTML và text đều dẫn tới cùng hành động.
- Không làm lộ dữ liệu nhạy cảm.
- URL ngắn không hết hạn trước khi người dùng cần.
- Redirect minh bạch và phù hợp.
- Không biến hành động thành một đích khác.

### 8.4. Các giới hạn vận chuyển email không đồng nghĩa giới hạn hiển thị

Chuẩn email có các quy tắc về độ dài dòng trong thông điệp vật lý và phương pháp **Content-Transfer-Encoding**. Nhưng người biên soạn thường nên giao văn bản Unicode cho thư viện tạo MIME hợp lệ thay vì tự thêm ký tự xuống dòng/escape vào giữa một URL chỉ để đo độ dài.

Không nhầm:

- **Độ dài dòng để người đọc dễ xem**.
- **Độ dài dòng và encoding của thông điệp MIME trên đường truyền**.

Cách xử lý đúng ở tầng vận chuyển có thể bao gồm quoted-printable hoặc base64; phần được giải mã mà người đọc thấy vẫn phải là URL **nguyên vẹn**.

---

## 9. Tiếng Việt, UTF-8 và mã hóa nội dung email

### 9.1. Khai báo `charset=UTF-8` cho từng phần phù hợp

Phần văn bản:

```text
Content-Type: text/plain; charset=UTF-8
```

Phần HTML:

```text
Content-Type: text/html; charset=UTF-8
```

Bên trong HTML cũng có thể có:

```html
<meta charset="utf-8">
```

Nhưng trong email, **MIME Content-Type** của phần thông điệp là một nguồn thông tin quan trọng để ứng dụng thư giải mã nội dung. Không nên chỉ dựa vào `<meta charset>` bên trong HTML.

### 9.2. Charset khác Content-Transfer-Encoding

- **Charset** xác định cách diễn giải byte thành ký tự, ví dụ UTF-8.
- **Content-Transfer-Encoding** xác định cách byte của phần MIME được biểu diễn để vận chuyển an toàn theo hệ thống email, ví dụ `quoted-printable` hoặc `base64`.

Một phần có thể được ghi bằng charset UTF-8 nhưng truyền dưới dạng quoted-printable. Khi ứng dụng thư giải mã đúng, người đọc vẫn thấy:

```text
Bài học mới: Liên kết trong HTML
```

chứ không thấy chuỗi mã hóa.

### 9.3. Vì sao không tự đặt `7bit` cho tiếng Việt chưa mã hóa?

`7bit` mô tả dữ liệu được vận chuyển trong giới hạn 7-bit tương ứng. Chữ tiếng Việt UTF-8 có thể chứa byte ngoài phạm vi này.

Đừng ghép raw MIME kiểu:

```text
Content-Transfer-Encoding: 7bit

Đây là email tiếng Việt.
```

rồi cho rằng luôn hợp lệ chỉ vì phần text nhìn bình thường trong trình soạn thảo.

Để thư viện gửi email chọn/áp dụng Content-Transfer-Encoding phù hợp cho UTF-8. Nếu tự xây MIME, phải thực sự hiểu encoding và quy tắc truyền tải.

### 9.4. Subject cũng cần xử lý Unicode đúng cách

Một header:

```text
Subject: Bài học mới: Liên kết trong HTML
```

có thể cần cơ chế mã hóa header phù hợp tùy đường truyền/khả năng hệ thống. Đừng tự nối header tùy ý hoặc gắn HTML entity vào subject:

```text
Subject: B&#224;i học mới
```

vì HTML entity không phải phương pháp chung để mã hóa subject email.

Dùng API/thư viện hỗ trợ Unicode và chuẩn email tương ứng.

### 9.5. Kiểm tra dấu tiếng Việt trên nhiều client

Những lỗi thường gặp:

- `Tiếng Việt` thành ký tự lỗi hiển thị.
- `Đã xác nhận` mất dấu.
- Dấu ngoặc kép cong/đặc biệt bị thay bằng dấu hỏi.
- URL bị cắt ở ký tự Unicode không percent-encode hợp lệ.
- Dấu xuống dòng bị thay đổi.

Khi kiểm tra, so sánh **nội dung người nhận thấy sau giải mã** chứ không chỉ bản nháp UTF-8 trong editor.

---

## 10. Hình ảnh và nội dung không thể chuyển nguyên xi sang text

Một email HTML có thể chứa ảnh sản phẩm, banner, biểu đồ, QR hoặc sơ đồ kỹ thuật. Phiên bản text không cần mô phỏng hình ảnh bằng ký tự ASCII phức tạp.

### 10.1. Ảnh trang trí

HTML:

```html
<img
  src="https://cdn.example.org/decorative-line.png"
  alt=""
  width="560"
  height="12"
>
```

Nếu ảnh chỉ trang trí, plain text **không cần tương đương trực tiếp**. Không có thông tin bị mất.

### 10.2. Ảnh chứa thông tin thiết yếu

Ví dụ email HTML có một sơ đồ DOM quan trọng:

```html
<figure>
  <img
    src="https://cdn.example.org/dom-tree.png"
    alt="Sơ đồ: document chứa html; html có head và body."
    width="560"
    height="260"
  >

  <figcaption>
    Mô hình cây tài liệu HTML.
  </figcaption>
</figure>
```

Bản text nên diễn đạt **thông tin**:

```text
MÔ HÌNH CÂY TÀI LIỆU HTML

Document
  → html
     → head
     → body

Mô hình cho thấy html là phần tử gốc; head chứa
metadata và body chứa nội dung chính của trang.
```

Không chỉ viết:

```text
[Xem hình ảnh]
```

nếu hình là nguồn duy nhất của kiến thức.

### 10.3. QR code có thể cần URL thay thế

Một QR trong email HTML để mở bài:

```html
<img
  src="https://cdn.example.org/qr-lesson.png"
  alt="Mã QR mở bài học HTML"
>
```

Bản text không thể truyền ảnh QR dưới dạng chữ thông thường. Hãy đưa **URL đích**:

```text
Mở bài học HTML:
https://hoc.example.org/vi/bai-hoc/html
```

Với HTML, cũng nên có đường link chữ cạnh QR, vì không phải người đọc nào cũng quét QR từ thiết bị đang đọc email.

### 10.4. Video/âm thanh trong email

Ứng dụng thư có mức hỗ trợ media khác nhau. Nếu HTML email có hình preview dẫn tới video, bản text nên đưa:

```text
Xem video hướng dẫn:
https://hoc.example.org/vi/video/huong-dan-html
```

Không chỉ ghi “Nhấn nút phát trên video” vì bản text không có nút phát.

### 10.5. Không phụ thuộc ảnh để hiển thị giá và thời hạn

Nếu một chương trình ưu đãi có giá và ngày hết hạn chỉ được vẽ trong banner, người nhận plain text hoặc HTML chặn ảnh có thể không thấy điều kiện.

Hãy cung cấp **nội dung giá, điều kiện và thời hạn bằng văn bản thật** trong cả hai phiên bản, khi chúng có liên quan đến quyết định của người nhận.

---

## 11. Bảng, danh sách và nhiều lựa chọn

### 11.1. Danh sách bài học

HTML:

```html
<h2>Ba nội dung sẽ học</h2>

<ol>
  <li>Tạo liên kết với thuộc tính href.</li>
  <li>Phân biệt đường dẫn tương đối và tuyệt đối.</li>
  <li>Viết văn bản liên kết dễ hiểu.</li>
</ol>
```

Text:

```text
BA NỘI DUNG SẼ HỌC

1. Tạo liên kết với thuộc tính href.
2. Phân biệt đường dẫn tương đối và tuyệt đối.
3. Viết văn bản liên kết dễ hiểu.
```

Nội dung và thứ tự giữ nguyên.

### 11.2. Bảng dữ liệu phải được chuyển thành thông tin đọc được

HTML:

```html
<table>
  <caption>Lịch học</caption>

  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Thời gian</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Liên kết HTML</th>
      <td>19:00, 20/03/2027</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu HTML</th>
      <td>19:00, 22/03/2027</td>
    </tr>
  </tbody>
</table>
```

Text:

```text
LỊCH HỌC

Bài: Liên kết HTML
Thời gian: 19:00, 20/03/2027

Bài: Biểu mẫu HTML
Thời gian: 19:00, 22/03/2027
```

Đây là cách chuyển dữ liệu dạng bảng sang các bản ghi dễ hiểu khi font hoặc chiều rộng màn hình thay đổi.

### 11.3. Bảng bố cục email không cần phiên bản bảng trong text

Nếu HTML dùng `<table role="presentation">` chỉ để xếp layout hai cột, text có thể chuyển thành các đoạn tuần tự.

Đừng giữ nguyên các cột trống, dấu phân cách hoặc khoảng trắng chỉ để “giống hình”.

### 11.4. Các lựa chọn cần nhãn và URL riêng

HTML:

```html
<p><a href="https://hoc.example.org/vi/co-ban">Học cơ bản</a></p>
<p><a href="https://hoc.example.org/vi/nang-cao">Học nâng cao</a></p>
```

Text:

```text
Chọn lộ trình:

Học cơ bản:
https://hoc.example.org/vi/co-ban

Học nâng cao:
https://hoc.example.org/vi/nang-cao
```

Không gộp hai lựa chọn thành một URL chung nếu HTML cung cấp hai hành động khác nhau.

---

## 12. CTA chính, CTA phụ và mức ưu tiên thông tin

### 12.1. Giữ một hành động chính rõ ràng

Email:

```text
Xem bài học
```

nên có một đích mà người nhận hiểu được. Các URL khác như hướng dẫn, quản lý thông báo hoặc xem trên web là **hành động phụ**.

Trong phần text, đặt CTA sau đoạn giải thích chính và trước những liên kết phụ nếu điều đó phản ánh thứ tự nội dung của bản HTML.

### 12.2. Tránh đổi hành động ở bản text

HTML:

```html
<a href="https://hoc.example.org/vi/xac-nhan">
  Xác nhận tham gia
</a>
```

Text **không được** tự đổi thành:

```text
Đăng ký khóa học:
https://hoc.example.org/vi/dang-ky
```

Dù hai link liên quan cùng sản phẩm, **xác nhận** và **đăng ký mới** là hai tác vụ khác nhau.

### 12.3. Không tuyên bố hành động đã hoàn tất chỉ vì người dùng nhận thư

Sai:

```text
Bạn đã hoàn tất xác nhận.
```

trong khi email thực chất yêu cầu bấm một URL để xác nhận.

Đúng theo mục đích:

```text
Để xác nhận tham gia, mở đường dẫn:
https://hoc.example.org/vi/xac-nhan
```

Nếu URL cần token riêng của người nhận, phải đưa đúng URL được tạo cho **người nhận đó** ở cả HTML và text, không dùng URL thử chung.

### 12.4. Email có nhiều CTA phải có cách phân biệt

Nếu có “Xem bài”, “Tải tài liệu” và “Quản lý thông báo”, bản text nên viết ba nhãn:

```text
Xem bài học:
https://hoc.example.org/vi/bai-hoc/html

Tải tài liệu:
https://hoc.example.org/vi/tai-lieu/html.pdf

Quản lý thông báo:
https://hoc.example.org/vi/tai-khoan/thong-bao
```

Không nên đặt cả ba URL cùng một dòng không chú giải.

### 12.5. Liên kết phụ không được bị giấu chỉ vì text ngắn

Nếu HTML có đường “Ngừng nhận email” hoặc “Quản lý tùy chọn”, bản text không nên bỏ hoàn toàn trong khi vẫn cho người nhận HTML khả năng tự lựa chọn.

Các yêu cầu pháp lý và chính sách liên quan đến thư thương mại thay đổi theo khu vực; bài này không thay thế kiểm tra pháp lý. Về mặt **tính nhất quán**, người nhận text không nên bị mất những hành động quản lý quan trọng đã có ở bản HTML.

---

## 13. Cá nhân hóa: cùng dữ liệu nguồn cho cả hai phiên bản

Một mẫu email thật có thể chứa:

- Tên hiển thị.
- ID bài học.
- Thời gian theo nhóm học.
- Ngôn ngữ.
- URL bài học.
- URL xác nhận tham gia riêng.
- URL hủy hoặc điều chỉnh nhận thông báo.

Nếu hai phiên bản được dựng từ **hai bảng dữ liệu khác nhau**, rất dễ tạo sai lệch.

### 13.1. Mô hình dữ liệu chung

Ví dụ đối tượng minh họa:

```js
const message = {
  title: "Bài học mới: Liên kết trong HTML",
  description:
    "Tạo liên kết điều hướng và viết văn bản liên kết có ý nghĩa.",
  schedule: "20/03/2027, 19:00 (UTC+07:00)",
  links: {
    lesson: "https://hoc.example.org/vi/bai-hoc/lien-ket-html",
    help: "https://hoc.example.org/vi/huong-dan/truy-cap",
    preferences: "https://hoc.example.org/vi/tai-khoan/thong-bao"
  }
};
```

Đây là **dữ liệu ở tầng xây dựng email**, không phải JavaScript đặt trong HTML email. Ứng dụng thư thường không chạy JS nhúng và không được yêu cầu làm vậy.

### 13.2. Mô hình tạo hai đầu ra

```text
Dữ liệu thông điệp đã kiểm chứng
          |
          +-----------------------+
          |                       |
          v                       v
  Render HTML email       Render plain text
          |                       |
          +-----------+-----------+
                      |
                      v
        Kiểm tra nội dung/URL
                      |
                      v
             multipart/alternative
                      |
                      v
                 Gửi email
```

Ưu điểm: nếu URL bài học đổi, cả hai bản được tạo từ **một giá trị mới**.

### 13.3. Không ghép URL từ input không tin cậy

Nếu dữ liệu người dùng tham gia tạo URL:

```js
const url = base + "?name=" + userName;
```

có thể gây lỗi URL hoặc truyền ký tự đặc biệt không đúng. Hãy dùng API URL phù hợp ở tầng tạo dữ liệu:

```js
const url = new URL(
  "https://hoc.example.org/vi/bai-hoc/lien-ket-html"
);

url.searchParams.set("src", "email");
url.searchParams.set("campaign", "khoa-co-ban");

const destination = url.toString();
```

Sau đó:

- HTML renderer **escape chuỗi URL đúng ngữ cảnh thuộc tính**.
- Text renderer xuất chính URL hợp lệ.
- Bộ đối chiếu so sánh đích URL đã giải mã HTML.

### 13.4. Escape HTML nhưng không làm thay đổi URL nghiệp vụ

Giả sử URL:

```text
https://hoc.example.org/vi/bai-hoc/html?src=email&group=co-ban
```

HTML renderer cần tạo:

```html
<a href="https://hoc.example.org/vi/bai-hoc/html?src=email&amp;group=co-ban">
  Xem bài
</a>
```

Text renderer tạo:

```text
Xem bài:
https://hoc.example.org/vi/bai-hoc/html?src=email&group=co-ban
```

Không lưu một giá trị dữ liệu nguồn đã được escape thành `&amp;` rồi tái sử dụng nguyên văn cho text; hãy escape **ở bước xuất HTML**.

### 13.5. Kiểm tra tên hiển thị và nội dung không tin cậy

Một tên người dùng như:

```text
Mai <HTML>
```

phải hiển thị an toàn trong HTML bằng cách escape các ký tự có ý nghĩa markup. Trong text, tên có thể được trình bày như văn bản bình thường sau khi xử lý ký tự điều khiển không hợp lệ.

Không đưa tên hoặc dữ liệu tùy ý trực tiếp vào HTML template như đoạn markup đáng tin cậy. Dùng thư viện template có auto-escape phù hợp hoặc hàm escape được kiểm thử.

### 13.6. Token xác nhận cần được bảo vệ

Một URL xác nhận có token có thể là **thông tin nhạy cảm** vì ai sở hữu URL có thể thực hiện hành động trong thời hạn hiệu lực.

Nguyên tắc:

- Tạo đúng token/URL cho đúng người nhận.
- Không in token thật trong log hoặc ảnh chụp báo cáo kiểm thử.
- Không gửi URL cá nhân hóa của người này cho người khác.
- Giữ nhất quán đích HTML và text.
- Giảm rủi ro lộ qua analytics/redirect bên thứ ba theo thiết kế bảo mật.
- Không giả định email được chuyển tiếp sẽ vẫn bảo mật token.

Bài tập dùng URL minh họa **không có token thật**.

---

## 14. Tracking, redirect và kiểm tra URL thực tế

### 14.1. URL hiển thị khác URL đích có thể gây mất tin cậy

Một email HTML có thể ghi:

```html
<a href="https://redirect.example.org/c/abc">
  https://hoc.example.org/vi/bai-hoc/html
</a>
```

Dù redirect có thể dẫn đến trang đúng, nhãn hiển thị không phản ánh URL thực. Người đọc có thể nghi ngờ hoặc bị dẫn đến trang khác nếu redirect sai.

Ưu tiên nhãn hành động tự nhiên:

```html
<a href="https://hoc.example.org/vi/bai-hoc/html">
  Xem bài học HTML
</a>
```

Nếu có cơ chế tracking hợp lệ, phải kiểm soát redirect, an toàn người dùng và tính minh bạch; không dùng lời hứa URL gây hiểu nhầm.

### 14.2. Cùng hành động có thể qua redirect, nhưng cần kiểm tra

Về mặt QA, hai URL có thể có hình thức khác nhau nhưng cuối cùng dẫn đến cùng trang. Tuy nhiên, việc “có vẻ cùng đích sau redirect” chưa đủ nếu:

- Một URL gắn nhầm người nhận.
- Một URL mất token.
- Một URL hết hạn sớm.
- Một URL chuyển qua domain không tin cậy.
- Một URL cần JavaScript mới chuyển tiếp.
- Một URL bị chặn trong ứng dụng thư.

Thiết kế đơn giản nhất là **dùng cùng URL do hệ thống tạo** cho cả HTML và text, rồi escape theo định dạng.

### 14.3. Không tự bỏ tham số tracking của một phiên bản

Nếu hệ thống dùng tham số để phân biệt nguồn truy cập, HTML có:

```text
?src=email&campaign=html-new
```

mà text chỉ có:

```text
?src=email
```

thì hành động có thể vẫn mở đúng bài nhưng thống kê và logic có thể khác. Hãy quyết định có chủ ý, thay vì để lỗi do hai template lệch nhau.

### 14.4. Đừng để tracking làm mất khả năng sử dụng

Link phải mở được bài học nếu browser hỗ trợ URL bình thường. Không nên bắt người đọc chạy một JavaScript trong email để tạo URL cuối; nhiều ứng dụng thư không thực thi script.

Khi cần thử link, dùng URL **dành cho QA**, không kích hoạt một thao tác thật trên tài khoản người nhận.

---

## 15. Liên kết quản lý email và ngừng nhận thông báo

Một số loại email thông báo có:

- “Quản lý tùy chọn thông báo”.
- “Ngừng nhận những email dạng này”.
- “Xem email trên web”.
- “Liên hệ hỗ trợ”.

### 15.1. Bản text phải có cùng đường quản lý

HTML:

```html
<p>
  <a href="https://hoc.example.org/vi/tai-khoan/thong-bao">
    Quản lý tùy chọn thông báo
  </a>
</p>
```

Text:

```text
Quản lý tùy chọn thông báo:
https://hoc.example.org/vi/tai-khoan/thong-bao
```

Nếu HTML có nút hủy đăng ký:

```html
<a href="https://hoc.example.org/vi/email/huy-dang-ky">
  Ngừng nhận thông báo
</a>
```

text cũng cần hành động tương ứng:

```text
Ngừng nhận thông báo:
https://hoc.example.org/vi/email/huy-dang-ky
```

Các URL chỉ là minh họa; trong thực tế thường phải liên kết đúng danh tính người nhận bằng cơ chế an toàn.

### 15.2. Không thêm link hủy nhận không có thật

Nếu hệ thống chưa có endpoint tương ứng, đừng đưa URL giả vào email rồi cho rằng đã hoàn tất yêu cầu quản lý thông báo.

Ngược lại, không bỏ một hành động quản lý bắt buộc chỉ vì “plain text không hỗ trợ nút”.

### 15.3. Header gửi thư và link trong thân email là hai tầng khác nhau

Một số hệ thống email dùng các header chuyên biệt như `List-Unsubscribe` để hỗ trợ thao tác quản lý thư tại giao diện ứng dụng. Các header đó **không tự thay thế** nội dung giúp người nhận hiểu cách quản lý thông báo trong thân thư theo yêu cầu sản phẩm/chính sách tương ứng.

Việc triển khai one-click unsubscribe và tuân thủ chính sách nhà cung cấp/pháp luật là chủ đề rộng hơn. Bài này tập trung vào **tính nhất quán giữa hai biểu diễn thân thư**.

### 15.4. Email giao dịch và email tiếp thị không có cùng mục đích

Một thư xác nhận bảo mật, reset mật khẩu hoặc thông báo hoàn thành tác vụ có chức năng khác thư quảng bá khóa học. Không tự thêm lời mời quảng cáo hoặc link hủy toàn bộ thông báo bảo mật vào phiên bản text khi bản HTML không có và nghiệp vụ không cho phép.

Hãy theo **nội dung thực của thông điệp** và các quy tắc gửi thư phù hợp, không dùng một footer chung bất kể loại email.

---

## 16. Khả năng tiếp cận: HTML và plain text bổ sung nhau

### 16.1. HTML vẫn cần ngữ nghĩa đúng

Dù có phần text riêng, HTML email vẫn nên có:

- Ngôn ngữ văn bản phù hợp, ví dụ `<html lang="vi">` khi được client hỗ trợ.
- Thứ tự đọc có nghĩa.
- Heading và đoạn văn rõ.
- Link có nhãn mô tả đích.
- `alt` phù hợp cho ảnh có nội dung.
- Văn bản có đủ thông tin nếu ảnh bị chặn.
- Bảng dữ liệu dùng cấu trúc phù hợp; bảng bố cục không giả làm bảng dữ liệu.

Plain text **không phải lý do để HTML email thiếu accessible name hoặc ngữ nghĩa**.

### 16.2. Chặn ảnh trong HTML không tự chuyển sang plain text

Nếu email đang hiển thị ở chế độ HTML nhưng ảnh ngoài bị chặn, ứng dụng thư thường vẫn cố hiển thị **HTML không có ảnh**, thay vì tự động thay toàn bộ body bằng phần text/plain.

Vì vậy:

- HTML cần `alt`/văn bản đủ nghĩa.
- Text/plain cần bản nội dung độc lập.
- Hai phép kiểm là **khác nhau**.

### 16.3. Trình đọc màn hình với plain text

Plain text không có heading DOM hay ARIA giống HTML. Người đọc vẫn có thể dựa vào dòng, đoạn, từ ngữ và thứ tự.

Đừng tạo một khối dài không dấu ngắt, hoặc dùng hàng chục dấu trang trí khiến việc đọc theo dòng trở nên khó khăn.

### 16.4. Văn bản liên kết vẫn phải rõ khi đọc riêng

Trong HTML:

```html
<a href="https://hoc.example.org/vi/bai-hoc/form">
  Bài học Biểu mẫu HTML
</a>
```

và text:

```text
Bài học Biểu mẫu HTML:
https://hoc.example.org/vi/bai-hoc/form
```

có thể hiểu mà không cần câu quanh nó.

Không nên dùng nhãn “Tại đây” cho mọi link.

### 16.5. Không dùng bảng layout như dữ liệu

Các ứng dụng thư có truyền thống sử dụng table để dựng bố cục vì hỗ trợ CSS không đồng nhất. Điều đó không có nghĩa mọi `<table>` trong email đều chứa dữ liệu để công nghệ hỗ trợ đọc theo hàng/cột.

Nếu dùng table cho layout, cân nhắc `role="presentation"` và kiểm tra các client mục tiêu. Nếu có bảng dữ liệu thực, giữ `<th>`, caption, cấu trúc rõ khi có thể.

### 16.6. Thử màn hình hẹp và chế độ tăng cỡ chữ

URL text rất dài có thể tự xuống dòng theo khả năng của ứng dụng thư, hoặc tạo cuộn ngang. Kiểm tra thực tế trên điện thoại và giao diện phóng to.

Đừng làm hỏng link bằng cách chèn khoảng trắng vào URL để ép xuống dòng. Nếu phải dùng URL rất dài, xem lại thiết kế link ở cấp hệ thống.

---

## 17. Kiểm thử hai phiên bản trước khi gửi

### 17.1. Không chỉ preview HTML

Một quy trình tối thiểu:

1. Dựng HTML và text từ cùng dữ liệu.
2. Kiểm tra nội dung HTML.
3. Kiểm tra phần text thật được hệ thống gửi.
4. Gửi email thử tới hộp thư QA.
5. Xem thư ở chế độ HTML.
6. Nếu client cho phép, xem **plain text view**.
7. Xem **Show original / View source** để biết MIME thật.
8. Xác nhận có **hai MIME parts** đúng.
9. So sánh từng URL và hành động.
10. Thử với ảnh bị chặn, màn hình hẹp và link keyboard khi có thể.

### 17.2. Bảng kiểm nội dung

| Mã kiểm tra | Câu hỏi |
| --- | --- |
| PLAIN-01 | HTML và text có cùng tên bài học/mục đích không? |
| PLAIN-02 | Cả hai có cùng thời điểm, múi giờ và điều kiện không? |
| PLAIN-03 | CTA chính có cùng nhãn hành động về ý nghĩa không? |
| PLAIN-04 | URL của CTA có cùng đích không? |
| PLAIN-05 | Text có mọi link chức năng cần thiết không? |
| PLAIN-06 | URL có giữ đủ query parameters quan trọng không? |
| PLAIN-07 | `&amp;` chỉ nằm ở ngữ cảnh HTML cần escape không? |
| PLAIN-08 | Link cá nhân hóa có đúng người nhận không? |
| PLAIN-09 | Text có mô tả nội dung quan trọng của hình không? |
| PLAIN-10 | Phần text có đủ thông tin để quyết định và thực hiện tác vụ không? |
| PLAIN-11 | Tiếng Việt có hiển thị đúng dấu sau giải mã không? |
| PLAIN-12 | Có đoạn văn, danh sách và ngắt dòng dễ đọc không? |
| PLAIN-13 | URL không bị cắt/chèn khoảng trắng không? |
| PLAIN-14 | HTML chặn ảnh có vẫn hiểu được nội dung không? |
| PLAIN-15 | Footer quản lý thông báo có nhất quán không? |
| PLAIN-16 | MIME có `multipart/alternative` với plain/html phù hợp không? |
| PLAIN-17 | Link thật có dẫn tới đúng trang trong môi trường thử không? |
| PLAIN-18 | Không có token/người nhận thật trong log hoặc báo cáo QA không? |

### 17.3. Kiểm thử MIME khác kiểm thử giao diện

Một email có `multipart/alternative` đúng nhưng nội dung text có thể sai hoặc thiếu. Ngược lại, hai chuỗi nội dung được viết đúng nhưng hệ thống gửi có thể chỉ đặt HTML mà không tạo phần text.

Vì vậy, cần **hai tầng**:

- **Tầng dữ liệu/render:** HTML và text đầy đủ, nhất quán.
- **Tầng MIME/gửi:** nội dung thực sự được đóng gói và đến ứng dụng thư dưới dạng đúng.

### 17.4. Kiểm tra nhiều loại client

Ví dụ ma trận thử nghiệm, tùy nguồn lực và đối tượng:

| Môi trường | Mục đích |
| --- | --- |
| Gmail web | Giao diện HTML và các link cơ bản |
| Gmail mobile | Chiều rộng nhỏ, URL dài |
| Outlook desktop/web | Kiểm tra tương thích HTML/CSS và click |
| Apple Mail | Khả năng hiển thị và xem text nếu được cấu hình |
| Client có chế độ plain text | Nội dung và link không dựa vào HTML |
| Trình đọc màn hình với client phù hợp | Tên link, thứ tự đọc và thông tin ảnh |
| Mail source viewer | Xác minh MIME parts và encoding |

Tên và chức năng menu của từng ứng dụng có thể thay đổi theo phiên bản. Không nên dựa vào một ảnh chụp màn hình cũ để kết luận tất cả client luôn có cùng giao diện.

### 17.5. Chặn ảnh và chuyển plain text là hai thử nghiệm

- **Thử A:** Mở HTML, chặn ảnh. Kiểm tra alt, text, CTA.
- **Thử B:** Mở **text/plain**. Kiểm tra tiêu đề, nội dung, URL trực tiếp.
- **Thử C:** Xem MIME raw. Xác minh cả hai phần có thật.

Mỗi thử nghiệm phát hiện một loại lỗi khác nhau.

---

## 18. Tự động hóa kiểm tra tính nhất quán

Không cần xây một hệ thống lớn mới có thể phát hiện lỗi cơ bản.

### 18.1. Đối chiếu dữ liệu nội dung

Nếu template dùng cùng một đối tượng `message`, có thể kiểm tra:

```text
title_html == title_text
schedule_html == schedule_text
cta_url_html == cta_url_text
help_url_html == help_url_text
preferences_url_html == preferences_url_text
```

Dấu `==` ở đây là mô tả logic, không có nghĩa bạn phải lấy raw HTML source và so với text.

### 18.2. So sánh URL đã chuẩn hóa về ý nghĩa

Nếu HTML attribute có:

```html
href="https://hoc.example.org/vi/bai-hoc/html?src=email&amp;group=1"
```

và text có:

```text
https://hoc.example.org/vi/bai-hoc/html?src=email&group=1
```

chúng **có cùng đích** khi HTML entity được giải mã.

Một bài test tự động có thể:

1. Parse HTML thành DOM phù hợp.
2. Lấy giá trị URL từ các `<a href>`.
3. Trích URL cần có từ đối tượng dữ liệu chuẩn.
4. Kiểm tra văn bản thuần chứa đúng URL.
5. Kiểm tra mọi hành động bắt buộc có trong cả hai.
6. Kiểm tra tham số quan trọng không mất.

Tránh so sánh riêng raw strings khi một phía đã escape cho HTML.

### 18.3. Không chỉ đếm số `<a>`

HTML có thể lặp một link bài học dưới nút và dòng URL dự phòng, còn text chỉ cần một đường. Vậy **số thẻ `<a>` không bằng số URL text** vẫn có thể đúng.

Hãy kiểm tra **tập hành động và đích duy nhất cần thiết**, không đòi số lần xuất hiện giống hệt.

### 18.4. Kiểm tra các biến thể dữ liệu

Nếu hệ thống có những loại email:

- Bài học miễn phí và bài trả phí.
- Buổi học có hoặc không có thời gian.
- Có hoặc không có PDF tài liệu.
- Người dùng có hoặc không có tùy chọn hủy một loại thông báo.
- Ngôn ngữ Việt/Anh.

Hãy kiểm tra **mọi nhánh điều kiện quan trọng**. Một template có thể đúng cho bản mặc định nhưng bản text lại giữ một link tài liệu khi bản HTML không có, hoặc ngược lại.

### 18.5. Link chưa xác định không nên xuất hiện

Khi dữ liệu URL rỗng:

```text
Xem bài:
undefined
```

hoặc:

```html
<a href="undefined">Xem bài</a>
```

là lỗi nghiêm trọng hơn việc thiếu icon. Nếu CTA bắt buộc mà không có URL hợp lệ, quá trình tạo email nên báo lỗi/không gửi, thay vì tạo thông điệp hỏng.

---

## 19. Cách chuyển HTML sang text: thủ công hay tự động?

### 19.1. Tự động bỏ tag không phải lúc nào cũng đủ

Giả sử:

```html
<p>
  <a href="https://hoc.example.org/vi/bai-hoc/html">
    Xem bài học
  </a>
</p>
```

Nếu một hàm chỉ xóa `<a>` và các tag, kết quả có thể là:

```text
Xem bài học
```

**URL trong thuộc tính `href` bị mất.** Người đọc text không còn đường để đi.

### 19.2. Chuyển HTML-to-text cần hiểu link

Một công cụ chuyển đổi tốt phải có chiến lược:

- Heading → dòng tiêu đề.
- Paragraph → ngắt đoạn.
- List → dấu đầu dòng hoặc số.
- Anchor → nhãn và URL.
- Image có nội dung → mô tả thay thế/hành động phù hợp.
- Table → chuỗi bản ghi có nhãn.
- Bỏ CSS, script và nội dung trang trí.
- Giữ tiếng Việt đúng encoding.

Nhưng **không công cụ tự động nào hiểu chắc mọi ý nghĩa nghiệp vụ**. Ví dụ một banner chứa điều kiện giảm giá chỉ là ảnh sẽ rất khó chuyển đầy đủ nếu HTML không có dữ liệu chữ.

### 19.3. Khi nào nên viết template text riêng?

Nếu email có:

- Nhiều CTA.
- Bảng chi tiết.
- Thời gian và điều kiện quan trọng.
- Link riêng cho người nhận.
- Nội dung phụ thuộc trạng thái tài khoản.
- Thông điệp pháp lý/nghiệp vụ cần chính xác.

thì một **template text được biên tập có chủ đích**, dùng cùng dữ liệu chuẩn với HTML, thường đáng tin hơn việc chỉ xóa tag.

### 19.4. Khi nào chuyển tự động hữu ích?

Với email thông báo đơn giản, công cụ chuyển HTML-to-text có thể giảm công sức. Nhưng vẫn cần:

1. Kiểm tra URL.
2. Kiểm tra dấu xuống dòng.
3. Kiểm tra nhãn hành động.
4. Kiểm tra văn bản của ảnh có nội dung.
5. Kiểm tra Unicode.
6. Kiểm tra footer.
7. Gửi thử đúng MIME.

Đừng xem “công cụ tạo text đã chạy không lỗi” là chứng nhận nội dung đã nhất quán.

---

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ gửi HTML | Người dùng/công cụ cần text không có biểu diễn tương đương | Thêm phần `text/plain` khi phù hợp |
| Dùng text `Hãy bật HTML để đọc thư` | Không có nội dung/hành động độc lập | Viết text đầy đủ |
| Gửi HTML và text thành hai email riêng | Người nhận có thể nhận hai thông điệp | Dùng MIME `multipart/alternative` |
| Đặt text và HTML nối tiếp trong một body | Người đọc thấy cả code/tag | Tạo hai MIME parts đúng |
| Đảo lộn nội dung giữa các bản | Mâu thuẫn thông tin | Lấy dữ liệu từ một nguồn |
| Bản text thiếu CTA | Không hoàn thành tác vụ | Viết nhãn và URL |
| Text chỉ có nhãn “Xem bài” | Thiếu đích | Hiển thị URL đầy đủ |
| Text chỉ có URL không nhãn | Khó phân biệt nhiều đích | Ghi nhãn theo hành động |
| Copy `&amp;` vào plain text | Có thể làm URL sai | Dùng ký tự `&` thật trong URL |
| Không escape `&` ở HTML attribute | Markup kém chuẩn, có thể bị diễn giải sai | Escape cho ngữ cảnh HTML |
| Dùng URL tương đối trong email | Không có base URL website đáng tin | Dùng URL tuyệt đối |
| Bỏ query parameter quan trọng | Link sai tác vụ/người nhận | Dùng cùng URL canonical của nội dung email |
| Cắt URL thành hai dòng | Link có thể hỏng | Không chèn dòng/space vào URL |
| Dùng cú pháp Markdown mặc định | Nhiều client hiển thị nguyên ký tự | Viết plain text thật |
| Căn bảng bằng nhiều khoảng trắng | Mất bố cục trên mobile/font tỷ lệ | Dùng danh sách bản ghi |
| HTML có ảnh duy nhất chứa thông tin | Người đọc text mất nội dung | Thêm văn bản tương đương |
| QR không có URL text | Không có cách quét trong text | Đưa URL đích |
| Chỉ đưa link trên banner | Ảnh bị chặn, khó biết đường mở | Thêm liên kết chữ trong HTML và text |
| Bản text thiếu thời hạn/giá/điều kiện | Người đọc quyết định sai | Giữ dữ liệu nghiệp vụ đầy đủ |
| HTML ghi 19:00, text ghi 20:00 | Mâu thuẫn | So sánh từ nguồn dữ liệu chung |
| Dùng mã `7bit` cho UTF-8 chưa encode đúng | Có thể hỏng vận chuyển | Để thư viện tạo MIME/encoding hợp lệ |
| Subject dùng HTML entity | Subject có thể hiện chuỗi mã | Dùng encoding header phù hợp |
| Tự viết `multipart/alternative` trong HTML body | Không tạo MIME parts | Dùng thư viện gửi email |
| Xem text là tóm tắt marketing khác | Không phải biểu diễn thay thế thật | Giữ ý nghĩa và hành động |
| Bỏ URL quản lý thông báo trong text | Người đọc text không tự quản lý được | Giữ cùng hành động phù hợp |
| Link HTML/text dùng token của hai người | Rủi ro bảo mật và sai nghiệp vụ | Một bộ dữ liệu đúng người nhận |
| Log nguyên URL token vào báo cáo | Có thể lộ quyền truy cập | Dùng dữ liệu thử/che thông tin nhạy cảm |
| Chỉ preview HTML | Không phát hiện text rỗng | Xem plain view và MIME raw |
| Chặn ảnh rồi tưởng đã thử text | Vẫn là HTML không ảnh | Thử riêng `text/plain` |
| Chỉ kiểm tra có `Content-Type` đúng | Chưa chắc nội dung đúng | Đối chiếu content và link |
| Chỉ đếm `<a>` với URL text | Có thể báo lỗi giả khi trùng link | So hành động/đích duy nhất |
| Không thử nhánh dữ liệu | Template lệch khi có/không có URL | Kiểm tra trạng thái khác nhau |

---

## 21. Bài thực hành

Hãy làm bài trước khi xem đáp án. Các domain, email, ngày giờ và đường dẫn đều là giả định.

### Bài 1 — Viết phần plain text cho CTA

HTML:

```html
<h1>Bài học HTML mới</h1>
<p>Tìm hiểu thẻ a và thuộc tính href.</p>
<a href="https://hoc.example.org/vi/bai-hoc/lien-ket">
  Xem bài học
</a>
```

Viết text/plain giữ nguyên tiêu đề, mô tả và hành động.

### Bài 2 — Phát hiện mâu thuẫn thời gian

HTML:

```text
Buổi học: 20/03/2027, 19:00 (UTC+07:00)
```

Text:

```text
Buổi học: 20/03/2027, 20:00 (UTC+07:00)
```

Hãy chỉ ra lỗi, hậu quả và cách tránh khi dùng template.

### Bài 3 — Khôi phục URL sau khi bỏ tag

Một hàm HTML-to-text tạo ra:

```text
Xem hướng dẫn truy cập
```

từ:

```html
<a href="https://hoc.example.org/vi/huong-dan/truy-cap">
  Xem hướng dẫn truy cập
</a>
```

Hãy sửa kết quả text.

### Bài 4 — URL có query parameters

HTML source:

```html
<a
  href="https://hoc.example.org/vi/bai-hoc/html?src=email&amp;campaign=bai-moi"
>
  Đọc bài HTML
</a>
```

Viết URL cần có trong text và giải thích vì sao không dùng `&amp;`.

### Bài 5 — Chuyển danh sách

HTML:

```html
<ol>
  <li>Đọc bài học.</li>
  <li>Làm bài thực hành.</li>
  <li>Kiểm tra đáp án.</li>
</ol>
```

Viết phiên bản text giữ thứ tự và ý nghĩa.

### Bài 6 — Chuyển bảng lịch học

HTML:

```html
<table>
  <tr><th>Bài</th><th>Ngày</th></tr>
  <tr><td>HTML</td><td>20/03/2027</td></tr>
  <tr><td>CSS</td><td>22/03/2027</td></tr>
</table>
```

Chuyển thành text dễ đọc **không căn cột bằng khoảng trắng**.

### Bài 7 — Ảnh là nguồn thông tin duy nhất

Email HTML có ảnh sơ đồ cây DOM với `alt="Sơ đồ HTML"` và không có đoạn mô tả. Bản text ghi:

```text
Hãy xem ảnh sơ đồ trong email HTML.
```

Hãy đề xuất sửa **cả HTML và text** để người đọc có thể hiểu quan hệ document → html → head/body.

### Bài 8 — Phân biệt MIME

Một lập trình viên định gửi:

```text
Content-Type: text/html

<h1>Xin chào</h1>

NỘI DUNG TEXT:
Xin chào
```

và nghĩ rằng đây là email có cả hai phiên bản. Hãy giải thích vấn đề và phác sơ đồ MIME đúng.

### Bài 9 — UTF-8 và tiếng Việt

Một email có chữ:

```text
Đăng ký học HTML
```

và HTML body khai báo `<meta charset="utf-8">` nhưng MIME part lại không được tạo với charset/encoding đúng. Vì sao có thể lỗi? Nêu trách nhiệm của công cụ gửi email.

### Bài 10 — Quản lý tùy chọn

Email HTML có link:

```html
<a href="https://hoc.example.org/vi/tai-khoan/thong-bao">
  Quản lý tùy chọn thông báo
</a>
```

nhưng bản text không có. Hãy sửa và giải thích vì sao đây không phải chi tiết trang trí.

### Bài 11 — Hai link CTA trùng đích

HTML có một nút “Xem bài học” và một dòng “Nếu nút không hoạt động, mở URL này”, đều trỏ cùng URL. Bản text có cần in URL đó **hai lần** để đạt yêu cầu nhất quán không? Vì sao?

### Bài 12 — Nhiều liên kết chức năng

Email HTML có:

```text
Xem bài → URL A
Tải PDF → URL B
Xem hướng dẫn → URL C
```

Bản text chỉ có URL A. Hãy thiết kế phần link text tương ứng và nêu khi nào một link có thể được lược bỏ.

### Bài 13 — Chọn cách kiểm thử

Bạn cần xác minh:

1. Email thật có cả hai MIME parts.
2. Text hiển thị đủ dấu tiếng Việt.
3. HTML vẫn hiểu được khi ảnh bị chặn.
4. URL HTML có trùng URL text về đích không.
5. Người đọc text trên điện thoại có đọc được URL dài không.

Nêu công cụ/phương pháp cho từng mục.

### Bài 14 — Link cá nhân hóa

Hệ thống tạo URL xác nhận cho từng người nhận. HTML lấy URL của người A, text lấy URL của người B do hai template dùng hai nguồn dữ liệu khác nhau.

Hãy nêu rủi ro, cách tổ chức dữ liệu đúng và quy tắc bảo mật khi kiểm thử.

### Bài 15 — Viết một cặp bản đầy đủ

Cho dữ liệu:

```text
Tên: Bài học mới: Biểu mẫu HTML
Mô tả: Dùng label, input và button trong form.
Thời gian: 24/03/2027, 19:00 (UTC+07:00)
CTA: Mở bài học
URL: https://hoc.example.org/vi/bai-hoc/bieu-mau
Hỗ trợ: https://hoc.example.org/vi/huong-dan/truy-cap
```

Hãy viết một bản HTML đơn giản và bản text tương ứng, có đủ những thành phần trên.

### Bài 16 — Quy trình phát hành

Một nhóm đã có template HTML đẹp, nhưng chưa từng xem text/plain của email gửi thật. Hãy lập danh sách **ít nhất tám bước** để phát hành an toàn: dữ liệu nguồn, render, MIME, link, encoding, ảnh, mobile, kiểm thử tài khoản giả và xác nhận lỗi.

---

## 22. Đáp án tự đối chiếu

### Đáp án bài 1

```text
BÀI HỌC HTML MỚI

Tìm hiểu thẻ a và thuộc tính href.

Xem bài học:
https://hoc.example.org/vi/bai-hoc/lien-ket
```

Đầy đủ tiêu đề, mô tả và URL để thực hiện hành động.

### Đáp án bài 2

Hai phiên bản mâu thuẫn **một giờ**. Người đọc có thể nhầm lịch. Hãy chọn **một giá trị thời gian chính thức** trong dữ liệu sự kiện, đưa vào hai renderer, ghi rõ múi giờ và kiểm thử giá trị cuối cùng trong email gửi thử.

### Đáp án bài 3

```text
Xem hướng dẫn truy cập:
https://hoc.example.org/vi/huong-dan/truy-cap
```

Chỉ xóa tag sẽ làm mất `href`, khiến bản text thiếu đường hành động.

### Đáp án bài 4

```text
https://hoc.example.org/vi/bai-hoc/html?src=email&campaign=bai-moi
```

Trong HTML source, `&amp;` biểu diễn `&` sau HTML parsing. Trong text/plain, ta cần URL thật chứa ký tự `&`, không phải HTML entity.

### Đáp án bài 5

```text
1. Đọc bài học.
2. Làm bài thực hành.
3. Kiểm tra đáp án.
```

### Đáp án bài 6

```text
LỊCH HỌC

Bài: HTML
Ngày: 20/03/2027

Bài: CSS
Ngày: 22/03/2027
```

Không phụ thuộc font đơn cách hoặc độ rộng cột.

### Đáp án bài 7

HTML nên có `alt` đủ mô tả và đoạn văn thật:

```html
<img
  src="https://cdn.example.org/dom-tree.png"
  alt="Document chứa html; html gồm head và body."
>

<p>
  Trong cây DOM, document là đối tượng tài liệu;
  phần tử html chứa head và body.
</p>
```

Text:

```text
CẤU TRÚC DOM

Document
  → html
     → head
     → body

Document đại diện tài liệu. Phần tử html chứa
head và body.
```

Không chỉ nói người dùng phải xem ảnh vốn không có trong text.

### Đáp án bài 8

Đó chỉ là **một phần text/html** có thêm chuỗi văn bản, không phải hai MIME alternatives.

Sơ đồ hợp lý:

```text
multipart/alternative
├── text/plain; charset=UTF-8
│   └── Nội dung văn bản thuần
└── text/html; charset=UTF-8
    └── Nội dung HTML tương ứng
```

Thư viện gửi email tạo boundary/header phù hợp.

### Đáp án bài 9

`<meta charset>` bên trong HTML không thay hoàn toàn các header MIME và cơ chế transfer encoding. Nếu mã hóa phần MIME sai, người đọc có thể thấy dấu tiếng Việt bị lỗi.

Dùng thư viện gửi email biết xử lý Unicode, `charset=UTF-8`, Content-Transfer-Encoding và header Subject tương ứng.

### Đáp án bài 10

```text
Quản lý tùy chọn thông báo:
https://hoc.example.org/vi/tai-khoan/thong-bao
```

Đây là một chức năng để người nhận quản lý thông điệp, không phải border, logo hoặc màu trang trí.

### Đáp án bài 11

**Không bắt buộc.** Bản text có thể viết một lần:

```text
Xem bài học:
https://hoc.example.org/vi/bai-hoc/html
```

Hai `<a>` ở HTML chỉ là hai cách trình bày cùng một hành động. Cần đối chiếu **đích và ý nghĩa**, không số lần link xuất hiện.

### Đáp án bài 12

```text
Xem bài học:
https://hoc.example.org/vi/bai-hoc/html

Tải tài liệu PDF:
https://hoc.example.org/vi/tai-lieu/html.pdf

Xem hướng dẫn:
https://hoc.example.org/vi/huong-dan/truy-cap
```

Các URL trên là ví dụ thay cho A/B/C. Chỉ lược một link nếu link đó **thực sự không cần** cho hợp đồng nội dung và việc lược được áp dụng nhất quán, không phải do người biên tập quên phiên bản text.

### Đáp án bài 13

1. Dùng **Show original/View source** hoặc MIME inspector của thư nhận thử.
2. Xem email ở chế độ text/plain trên client mục tiêu, kiểm tra UTF-8.
3. Mở HTML view với ảnh ngoài bị chặn.
4. Parse giá trị `href` từ HTML và so với URL text sau khi giải mã HTML entity.
5. Xem bản text trên điện thoại/màn hình hẹp, bấm và sao chép URL dài, xác minh nó không bị chèn ký tự.

### Đáp án bài 14

Rủi ro:

- Link xác nhận có thể dẫn tới tài khoản/người nhận khác.
- Token có thể bị lộ hoặc được sử dụng sai.
- Người nhận HTML và text thực hiện hai hành động khác nhau.

Sửa: tạo **một URL xác nhận cho đúng người nhận**, sau đó truyền cùng giá trị qua cả renderer HTML và text. Kiểm thử bằng token giả hoặc dữ liệu thử; không đưa token thật vào log, ảnh chụp hoặc tài liệu công khai.

### Đáp án bài 15

HTML:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Bài học mới: Biểu mẫu HTML</title>
</head>
<body>
  <h1>Bài học mới: Biểu mẫu HTML</h1>

  <p>
    Dùng label, input và button trong form.
  </p>

  <p>
    <strong>Thời gian:</strong>
    24/03/2027, 19:00 (UTC+07:00)
  </p>

  <p>
    <a href="https://hoc.example.org/vi/bai-hoc/bieu-mau">
      Mở bài học
    </a>
  </p>

  <p>
    <a href="https://hoc.example.org/vi/huong-dan/truy-cap">
      Xem hướng dẫn truy cập
    </a>
  </p>
</body>
</html>
```

Text:

```text
BÀI HỌC MỚI: BIỂU MẪU HTML

Dùng label, input và button trong form.

Thời gian:
24/03/2027, 19:00 (UTC+07:00)

Mở bài học:
https://hoc.example.org/vi/bai-hoc/bieu-mau

Xem hướng dẫn truy cập:
https://hoc.example.org/vi/huong-dan/truy-cap
```

Hai phiên bản dùng cùng dữ kiện và URL.

### Đáp án bài 16

Một checklist tối thiểu:

1. Xác định thông tin và hành động bắt buộc của thư.
2. Chuẩn hóa một bộ dữ liệu nguồn theo từng người nhận.
3. Render HTML, escape đúng các giá trị thuộc tính/văn bản.
4. Render text/plain có nhãn và URL đầy đủ.
5. Đối chiếu tiêu đề, thời gian, điều kiện, CTA và các link quan trọng.
6. Kiểm tra query parameters và URL cá nhân hóa không bị thay đổi.
7. Gửi thư thử bằng hệ thống thật tới địa chỉ QA.
8. Kiểm tra MIME `multipart/alternative` có đúng hai phần liên quan.
9. Kiểm tra dấu tiếng Việt sau giải mã.
10. Xem HTML với ảnh bị chặn.
11. Xem text/plain và thử click/copy các URL.
12. Thử giao diện mobile, màn hình hẹp và công nghệ hỗ trợ khi phù hợp.
13. Kiểm tra footer/quản lý thông báo.
14. Thử các nhánh có/không có dữ liệu tùy chọn.
15. Xác minh không log hoặc làm lộ token thật.
16. Chỉ phát hành khi các lỗi quan trọng đã được sửa và kiểm thử lại.

---

## 23. Checklist kiểm tra trước khi gửi

1. **Đã có `text/plain` thật chưa?** Không dùng lời nhắn yêu cầu bật HTML.
2. **Email có `text/html` và `text/plain` là hai alternatives chưa?** Không gửi hai email độc lập.
3. **Thứ tự MIME phù hợp chưa?** Thông thường text/plain trước, text/html sau.
4. **HTML và text cùng tên bài và mục đích chưa?**
5. **Mô tả chính có nhất quán chưa?**
6. **Ngày, giờ, múi giờ và điều kiện có giống nhau chưa?**
7. **CTA chính có nhãn và URL đúng chưa?**
8. **Các CTA phụ có đầy đủ khi cần chưa?**
9. **Những link quản lý tùy chọn/hủy nhận phù hợp có được giữ trong cả hai không?**
10. **URL text có dùng ký tự `&` đúng, không copy `&amp;` từ HTML source không?**
11. **URL HTML đã escape đúng cho attribute chưa?**
12. **Có dùng URL tuyệt đối thay vì đường tương đối không?**
13. **URL có giữ đủ query parameters, token và định tuyến không?**
14. **Không có link `undefined`, rỗng hoặc sai domain không?**
15. **Link trong text không bị ngắt dòng hoặc chèn khoảng trắng không?**
16. **Không dựa vào Markdown rendering trong plain text không?**
17. **Đoạn, tiêu đề và danh sách text dễ đọc không?**
18. **Bảng dữ liệu đã chuyển thành thông tin có nhãn chưa?**
19. **Thông tin trong ảnh/QR có đường text tương đương chưa?**
20. **HTML vẫn có link chữ và `alt` phù hợp khi ảnh bị chặn chưa?**
21. **HTML dùng `lang` và ngữ nghĩa cơ bản phù hợp chưa?**
22. **Có tránh nội dung quan trọng chỉ tồn tại trong CSS hoặc ảnh không?**
23. **MIME parts dùng charset UTF-8 và transfer encoding hợp lệ chưa?**
24. **Subject tiếng Việt đã được mã hóa đúng chưa?**
25. **Có test bằng email gửi thật, không chỉ editor preview không?**
26. **Đã xem nguồn MIME trong hộp thư thử chưa?**
27. **Đã xem plain text view trên client hỗ trợ chưa?**
28. **Đã thử HTML chặn ảnh và mobile chưa?**
29. **Đã thử các link quan trọng và xác nhận đúng trang chưa?**
30. **Đã thử nhánh dữ liệu tùy chọn và nhiều ngôn ngữ nếu có chưa?**
31. **Có tránh log token/link cá nhân hóa của người thật không?**
32. **Có kiểm tra chính sách/quy định gửi thư ngoài phạm vi HTML khi cần không?**
33. **Có ghi lại bằng chứng và sửa lỗi trước khi phát hành không?**

---

## 24. Tài liệu đọc thêm

- [RFC 2046 – Multipurpose Internet Mail Extensions (MIME) Part Two: Media Types](https://www.rfc-editor.org/rfc/rfc2046): định nghĩa `multipart/alternative` và quan hệ giữa các phần.
- [RFC 2045 – MIME Part One: Format of Internet Message Bodies](https://www.rfc-editor.org/rfc/rfc2045): MIME headers, media type, charset và Content-Transfer-Encoding.
- [RFC 5322 – Internet Message Format](https://www.rfc-editor.org/rfc/rfc5322): định dạng header và body của thông điệp email.
- [MDN – The `<a>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): liên kết và `href`.
- [MDN – HTML attribute values and character references](https://developer.mozilla.org/en-US/docs/Glossary/Character_reference): escape `&amp;` và ký tự đặc biệt trong HTML.
- [MDN – The `<img>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): văn bản thay thế, kích thước và thông tin của ảnh.
- [W3C WAI – Images Tutorial](https://www.w3.org/WAI/tutorials/images/): phân biệt ảnh mang thông tin với ảnh trang trí và viết `alt`.
- [W3C WAI – Links Tutorial](https://www.w3.org/WAI/tutorials/links/): viết tên liên kết rõ ràng, dễ hiểu.
- [WHATWG HTML Living Standard](https://html.spec.whatwg.org/multipage/): ngữ nghĩa phần tử HTML và quy tắc phân tích tài liệu.
- [RFC 3986 – Uniform Resource Identifier](https://www.rfc-editor.org/rfc/rfc3986): cú pháp URI và percent-encoding.

**Ghi nhớ cốt lõi:** **Một email HTML và phần `text/plain` phải là hai cách thể hiện của cùng một thông điệp**. Bản văn bản thuần không cần màu, bảng bố cục hay hình trang trí, nhưng phải giữ **tiêu đề, thông tin cần quyết định, thời điểm, điều kiện, nhãn hành động và URL thật**. Đặc biệt, `&amp;` trong HTML source phải trở về `&` trong URL plain text; link cá nhân hóa phải cùng người nhận; tiếng Việt cần MIME encoding đúng. Hãy gửi thử và kiểm tra **HTML, plain text, MIME raw, chế độ chặn ảnh, màn hình hẹp và URL thực tế**. Khi người đọc không xem được giao diện HTML như thiết kế, họ vẫn cần đủ thông tin và đường liên kết để hoàn thành tác vụ.
