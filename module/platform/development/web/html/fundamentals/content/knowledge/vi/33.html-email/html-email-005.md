# Dùng URL tuyệt đối và nội dung liên kết rõ ràng cho hành động hoặc tài nguyên ngoài email

Trong chương **HTML email** của học phần **WEB_HTML**, chúng ta học cách thiết kế một thông điệp có thể được đọc trong nhiều ứng dụng thư, đồng thời đưa người nhận tới **trang web, biểu mẫu, tài liệu hoặc hành động bên ngoài email** bằng những liên kết đáng tin cậy.

Một email có vẻ hoàn hảo trong trình duyệt vẫn có thể trở nên vô dụng trong hộp thư nếu nút “Xem bài học” trỏ tới `/bai-hoc/101`. Trình duyệt web thường giải quyết đường dẫn tương đối dựa trên URL tài liệu; email thì không có một URL gốc ổn định và được bảo đảm như vậy. Ứng dụng thư có thể hiển thị HTML trong một ngữ cảnh đặc biệt, chỉnh sửa markup, chuyển hướng liên kết qua hệ thống an toàn hoặc chặn hình ảnh từ xa. Bởi vậy, **URL tuyệt đối và văn bản liên kết có nghĩa** là một phần thiết yếu của thiết kế email chịu lỗi.

Ví dụ: thay vì ghi “Nhấn vào đây” với `href="/start"`, hãy dùng **“Mở bài học HTML cơ bản”** trỏ tới một địa chỉ đầy đủ như `https://hoc.example.org/bai-hoc/html-co-ban`. Người dùng biết họ sắp đến đâu; ứng dụng thư có địa chỉ đích không phụ thuộc thư mục của hộp thư; và nếu kiểu dáng nút bị mất, một liên kết văn bản thông thường vẫn có thể hoạt động.

Bài học gắn với mục tiêu **WEB_HTML**: cấu trúc đúng ngữ nghĩa, văn bản thay thế, siêu dữ liệu, liên kết và khả năng truy cập; hiểu cách các môi trường đọc HTML phân tích markup và tải tài nguyên; bảo toàn nội dung khi CSS, hình ảnh hay các tính năng mở rộng bị chặn. **HTML email không phải trang web thu nhỏ có đầy đủ JavaScript và DOM tương tác**: nhiều ứng dụng thư hạn chế hoặc loại bỏ script, form và một phần CSS. Các thao tác quan trọng nên có **đường dẫn tới một trang web thực sự được máy chủ phục vụ**.

> Các tên miền `example.org`, `example.com` và các đường dẫn trong bài là **địa chỉ minh họa**, không phải dịch vụ học tập đã triển khai. Khi đưa email vào sử dụng, thay chúng bằng tên miền/đường dẫn chính thức, kiểm tra TLS và tải trực tiếp từng URL.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **đường dẫn tương đối** và `<base>` không đáng tin cậy trong HTML email.
- Viết URL web **tuyệt đối** gồm `https://`, tên miền và đường dẫn, phân biệt với URI có scheme `mailto:` hoặc `tel:`.
- Sử dụng `href` đúng cú pháp HTML, mã hóa ký tự trong query và escape dấu `&` thành `&amp;` trong thuộc tính.
- Viết **tên liên kết rõ nghĩa khi đọc riêng lẻ**, kể cả liên kết mở tài liệu, đăng nhập hoặc phản hồi.
- Thiết kế CTA (*call to action*) bằng **`<a href>` thật**, không dùng nút giả phụ thuộc `onclick`.
- Làm rõ đích đến, rủi ro và kỳ vọng trước khi người nhận chuyển sang một trang ngoài email.
- Tránh liên kết đánh lừa, URL chuyển hướng không kiểm soát, token nhạy cảm hoặc hành động đổi trạng thái chỉ bằng GET.
- Hiểu giới hạn hình ảnh từ xa, nội dung bị chặn, văn bản `alt` và liên kết dự phòng.
- Phân biệt liên kết hủy đăng ký trong nội dung email với cơ chế **List-Unsubscribe / one-click** trong header thư.
- Tạo bản HTML và **plain text** tương ứng, kiểm thử trên các ứng dụng thư/màn hình khác nhau.
- Chẩn đoán các tình huống nút có vẻ đúng nhưng người dùng không thể truy cập tài nguyên hoặc hoàn tất thao tác.

## 1. HTML email là một môi trường hiển thị khác trang web

Đối với một tài liệu HTML thông thường được phục vụ qua:

```text
https://hoc.example.org/tin-tuc/thang-12
```

trình duyệt có cơ sở để giải quyết:

```html
<a href="../bai-hoc">Xem bài học</a>
```

thành một URL dựa trên địa chỉ của tài liệu và quy tắc URL cơ sở.

**Nội dung HTML của email không có một URL tài liệu web ổn định như trên.** Nó được đưa vào một phần MIME của email và được ứng dụng thư hiển thị theo cách của ứng dụng đó. Có ứng dụng nhúng email vào một tài liệu web, có ứng dụng dựng một khung đọc riêng, có ứng dụng lọc URL hoặc viết lại liên kết để kiểm tra an toàn.

Do đó, trong email:

```html
<!-- Không nên dùng -->
<a href="../bai-hoc">Mở bài học</a>
<a href="/bai-hoc/101">Mở bài 101</a>
<a href="bai-hoc/102">Mở bài 102</a>
```

không bảo đảm đưa người nhận tới website bạn muốn. Đường dẫn có thể bị bỏ qua, được giải quyết theo origin của webmail, hoặc tạo ra một URL sai.

Thay bằng:

```html
<a href="https://hoc.example.org/bai-hoc/101">
  Mở bài học 101: Cấu trúc HTML
</a>
```

### Có nên dùng `<base href="...">` trong email?

Không nên dựa vào:

```html
<base href="https://hoc.example.org/">
<a href="bai-hoc/101">Mở bài 101</a>
```

Phần tử `base` có ý nghĩa trong tài liệu HTML web phù hợp, nhưng nhiều ứng dụng thư có thể loại bỏ hoặc không dùng nó theo cách bạn mong đợi. Với email, **viết URL đầy đủ trên từng liên kết** là một quy ước ổn định và dễ kiểm tra hơn.

### Vì sao “không có JS” lại liên quan?

Đừng giả định email sẽ chạy đoạn:

```html
<a href="#" onclick="goToLesson(101)">Mở bài học</a>
```

Ứng dụng email thường hạn chế JavaScript vì lý do bảo mật. Kể cả khi markup hiển thị, hành động `onclick` có thể không chạy. **Liên kết HTTP(S) thông thường mới là đường thao tác đáng tin cậy** để rời email tới trang học.

## 2. URL tuyệt đối gồm những thành phần nào?

Ví dụ:

```text
https://hoc.example.org/bai-hoc/101?lang=vi#vi-du
|----|   |-------------| |-----------| |------| |----|
scheme       host           path       query   fragment
```

| Thành phần | Ý nghĩa trong ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| `https` | Scheme xác định giao thức truy cập web. | Với trang đích, ưu tiên HTTPS chính thức, chứng chỉ hợp lệ. |
| `hoc.example.org` | Host/tên miền đích. | Có thực sự do tổ chức quản lý và phục vụ nội dung không? |
| `/bai-hoc/101` | Đường dẫn tới tài nguyên. | Mở trực tiếp URL có trả đúng trang không? |
| `?lang=vi` | Tham số truy vấn. | Có được mã hóa, cần thiết và không tiết lộ dữ liệu nhạy cảm không? |
| `#vi-du` | Fragment của trang đích. | Trang đích có phần tử hoặc hành vi phù hợp để đi tới mục đó không? |

**URL tuyệt đối cho web trong bài này** thường bắt đầu bằng `https://` rồi tới tên miền cụ thể. Một số URI có scheme khác, như `mailto:` và `tel:`, cũng là địa chỉ xác định hành động nhưng **không phải URL HTTPS tới một trang web**; chúng có mức hỗ trợ riêng.

### Ví dụ đúng và sai

| `href` | Nên dùng trong HTML email? | Vì sao? |
| --- | --- | --- |
| `https://hoc.example.org/bai-hoc/101` | **Có**, sau khi xác minh đích. | Đủ scheme, host và path. |
| `http://hoc.example.org/bai-hoc/101` | Thường nên thay bằng HTTPS. | Không cung cấp bảo vệ HTTPS khi truy cập ban đầu. |
| `/bai-hoc/101` | **Không.** | Đường dẫn tương đối theo gốc không ổn định trong email. |
| `../bai-hoc/101` | **Không.** | Cần URL cơ sở không đáng tin cậy. |
| `//hoc.example.org/bai-hoc/101` | Tránh. | Protocol-relative, cần ngữ cảnh scheme hiện tại. |
| `#bai-tap` | Không nên làm đường chính. | Fragment nội bộ email được hỗ trợ không đồng nhất giữa ứng dụng thư. |
| `javascript:openLesson()` | **Không.** | Phụ thuộc script, có vấn đề bảo mật và thường bị chặn. |
| `mailto:hotro@example.org` | Có thể phù hợp nếu muốn mở ứng dụng email. | Không dẫn tới trang web; cần đường liên hệ thay thế khi cần. |
| `tel:+842812345678` | Có thể phù hợp cho gọi điện. | Phụ thuộc thiết bị và ứng dụng được cấu hình. |

## 3. `href` có đích thật và văn bản liên kết là hai phần của một lời hứa

Xét:

```html
<a href="https://hoc.example.org/bai-hoc/101">
  Mở bài 101: Cấu trúc tài liệu HTML
</a>
```

Người nhận có thể hiểu rằng họ sẽ:

1. Rời ứng dụng email hoặc mở chế độ trình duyệt tích hợp.
2. Đến bài học 101 của trang học.
3. Nhận nội dung về cấu trúc HTML.

Để lời hứa đó đúng, **máy chủ phải thực sự phục vụ bài 101**; URL không thể chỉ là chuỗi minh họa, route JavaScript không hoạt động khi mở trực tiếp, hoặc endpoint trả một trang đăng nhập không được thông báo.

### Kiểm tra liên kết bằng cách mở trực tiếp

Với mỗi đường dẫn quan trọng:

1. Sao chép URL đích từ mã nguồn email.
2. Mở trong tab riêng, không đi qua ứng dụng email.
3. Kiểm tra HTTPS và tên miền.
4. Kiểm tra phản hồi cuối cùng sau redirect.
5. Kiểm tra nội dung cuối cùng khớp với tên liên kết.
6. Kiểm tra trên di động và trong trạng thái chưa đăng nhập nếu nhóm người nhận có thể chưa đăng nhập.

**Phân biệt đúng cú pháp với đúng nghiệp vụ:** một `href` hoàn chỉnh vẫn có thể dẫn tới 404, trang không đúng ngôn ngữ hoặc yêu cầu quyền mà người nhận không có.

## 4. Đọc độc lập từng tên liên kết: tránh “Bấm vào đây”

Người dùng có thể quét nội dung email rất nhanh hoặc dùng trình đọc màn hình để đi qua **danh sách các liên kết**. Khi tách khỏi câu xung quanh, tên liên kết cần vẫn cho biết đích hoặc tác vụ.

Không nên:

```html
<p>
  Bài học về liên kết đã có. <a href="https://hoc.example.org/bai-hoc/lien-ket">
  Bấm vào đây</a> để xem.
</p>
<p>
  Muốn mở tài liệu PDF, <a href="https://hoc.example.org/tai-lieu/huong-dan.pdf">
  bấm vào đây</a>.
</p>
```

Người dùng nghe hai liên kết cùng tên **“bấm vào đây”**, khó phân biệt.

Nên:

```html
<p>
  <a href="https://hoc.example.org/bai-hoc/lien-ket">
    Đọc bài: Liên kết và URL trong HTML
  </a>
</p>
<p>
  <a href="https://hoc.example.org/tai-lieu/huong-dan.pdf">
    Tải hướng dẫn HTML (PDF)
  </a>
</p>
```

### Mẫu đặt tên liên kết

Một nhãn tốt thường nêu:

**Động từ hoặc loại tác vụ + tên tài nguyên/đích + thông tin quan trọng nếu có.**

Ví dụ:

- **“Mở bài học về biểu mẫu HTML”** — đích đọc bài.
- **“Xem lịch học tháng 12 trên website”** — đích tra lịch.
- **“Tải tài liệu thực hành (PDF, 1,2 MB)”** — khi định dạng và kích thước đã được kiểm chứng.
- **“Xem hướng dẫn đặt lại mật khẩu”** — khác với “Đặt lại mật khẩu ngay”, vốn có thể làm người dùng tưởng bấm một cái là đổi được mật khẩu.
- **“Quản lý tùy chọn nhận email”** — diễn đạt đúng trang quản lý tùy chọn.
- **“Xem chi tiết đơn đăng ký”** — đích kiểm tra, không phải thao tác xác nhận.

Không cần lặp cả tên sản phẩm trong mọi liên kết nếu ngữ cảnh đủ rõ. Nhưng **không viết các liên kết khác đích cùng tên chung chung**, đặc biệt ở email dài có nhiều phần.

## 5. Tên liên kết phải trung thực về thao tác thực tế

Một email gửi thông báo “Đã có khóa học mới” có thể có các bước khác nhau:

```text
Email
  |
  +--> Xem thông tin khóa học
            |
            +--> Đăng nhập (nếu cần)
                     |
                     +--> Xác nhận đăng ký
```

Nếu `href` chỉ mở trang giới thiệu, đừng đặt nhãn **“Đăng ký thành công”** hay “Hoàn tất đăng ký” như thể kết quả đã xảy ra.

| Trang đích thực tế | Nhãn nên dùng | Nhãn dễ gây hiểu nhầm |
| --- | --- | --- |
| Trang mô tả khóa học | “Xem thông tin khóa học” | “Đã đăng ký khóa học” |
| Trang đăng nhập trước khi xem hồ sơ | “Đăng nhập để xem hồ sơ học tập” | “Mở hồ sơ ngay” nếu người dùng không biết sẽ cần đăng nhập. |
| Trang biểu mẫu đăng ký | “Mở biểu mẫu đăng ký” | “Xác nhận đăng ký” nếu chưa có xác nhận. |
| Tài liệu PDF được trả về trực tiếp | “Mở tài liệu PDF” hoặc “Tải PDF” tùy hành vi đã kiểm thử. | “Xem video” |
| Trang quản lý email | “Quản lý tùy chọn nhận email” | “Hủy đăng ký ngay” nếu trang chỉ cho chọn tùy chọn và chưa thực hiện hủy. |

### Nếu trang yêu cầu xác thực

Đường dẫn vẫn nên đầy đủ:

```html
<a href="https://hoc.example.org/tai-khoan/ket-qua">
  Đăng nhập để xem kết quả học tập
</a>
```

Website cần hỗ trợ quay lại đúng nội dung sau đăng nhập theo cách an toàn. **Không nhúng mật khẩu, session cookie hoặc thông tin nhạy cảm trong URL email** để “bỏ qua đăng nhập”.

## 6. CTA phải là liên kết thật, không phải phần tử giả có thể bấm

CTA (*call to action*) là hành động chính email mời người nhận thực hiện. Đối với hành động chuyển tới website, **dùng phần tử `a` có `href` HTTPS tuyệt đối**.

Ví dụ đơn giản:

```html
<p>
  <a href="https://hoc.example.org/bai-hoc/html-co-ban">
    Bắt đầu bài học HTML cơ bản
  </a>
</p>
```

Đây đã là một CTA có chức năng, dù chưa có màu nền hay viền bo.

Phản mẫu:

```html
<!-- Có thể trông như nút, nhưng không có đường điều hướng native -->
<div class="btn" onclick="openCourse()">
  Bắt đầu học
</div>
```

hoặc:

```html
<button onclick="location.href='/bai-hoc/html-co-ban'">
  Bắt đầu học
</button>
```

Trong nhiều ứng dụng thư, script/handler bị loại bỏ. Hơn nữa, URL tương đối trong code không đáng tin cậy. Nút thật của trang web dùng cho hành động tại trang; **nút nhìn thấy trong email để mở trang nên dựa vào hyperlink**.

### CTA chính và liên kết dự phòng

Với email dài hoặc ứng dụng thư có hỗ trợ CSS hạn chế, có thể cung cấp một liên kết văn bản bình thường sau nút:

```html
<p>
  <a href="https://hoc.example.org/bai-hoc/html-co-ban"
     style="display:inline-block;padding:12px 18px;
            background-color:#154a80;color:#ffffff;
            text-decoration:none;font-weight:bold;">
    Mở bài học HTML cơ bản
  </a>
</p>

<p>
  Nếu nút không hiển thị đúng, bạn có thể
  <a href="https://hoc.example.org/bai-hoc/html-co-ban">
    mở bài học bằng liên kết văn bản
  </a>.
</p>
```

Khi lặp hai liên kết cùng đích, giữ nhãn rõ ràng và tránh làm email lộn xộn. **Không phải email nào cũng cần hai liên kết giống nhau**: chỉ dùng phương án dự phòng khi nó thực sự giúp người nhận.

## 7. CTA dạng “nút” tương thích hơn với HTML email

Nhiều email thương mại sử dụng **bảng trình bày** để tạo nút vì sự khác biệt hỗ trợ CSS giữa các ứng dụng thư. Bảng ở đây chỉ dùng cho **layout**, không phải biểu diễn dữ liệu.

```html
<table role="presentation"
       cellpadding="0"
       cellspacing="0"
       border="0">
  <tr>
    <td bgcolor="#154a80"
        style="background-color:#154a80;
               border-radius:6px;
               text-align:center;">
      <a href="https://hoc.example.org/bai-hoc/html-co-ban"
         style="display:inline-block;
                padding:14px 22px;
                color:#ffffff;
                font-family:Arial,sans-serif;
                font-size:16px;
                font-weight:bold;
                line-height:22px;
                text-decoration:none;">
        Mở bài học HTML cơ bản
      </a>
    </td>
  </tr>
</table>
```

Giải thích:

- **`href` nằm trên phần tử `a` thật.** Nếu màu nền hoặc padding bị bỏ qua, tên link vẫn còn.
- `role="presentation"` đánh dấu bảng chỉ làm nhiệm vụ trình bày trong môi trường hỗ trợ thuộc tính này.
- `bgcolor` và inline CSS là các kỹ thuật tương thích thường dùng cho email, nhưng không bảo đảm mọi client hiển thị giống nhau.
- Phần bấm được đáng tin nhất là chính vùng **anchor**; không mặc định cả ô `td` đều có thể click.
- `text-decoration:none` làm mất gạch chân trong kiểu nút; vì vậy cần tương phản và hình thức đủ rõ, đồng thời nên giữ các link văn bản khác được nhận biết là link.

**Không có một mẫu nút CSS duy nhất bảo đảm pixel-perfect ở mọi email client.** Một số phiên bản Outlook desktop dựa trên công cụ dựng hình có giới hạn riêng. Có thể cần mẫu “bulletproof button” với VML hoặc công cụ dựng email chuyên biệt, nhưng **đường `<a href>` và văn bản rõ vẫn là yêu cầu bất biến**.

### Vì sao không gắn `target="_blank"` là điều kiện hoạt động?

Một vài mẫu sử dụng:

```html
<a href="https://hoc.example.org/bai-hoc/101"
   target="_blank">
  Đọc bài học
</a>
```

Ứng dụng thư có thể quyết định mở trong trình duyệt ngoài, tab, webview hoặc cách khác. `target="_blank"` **không bảo đảm một cửa sổ hay tab mới ở tất cả client** và không cần thiết để URL tuyệt đối hoạt động. Đừng dựa vào target để truyền đạt thông tin quan trọng.

## 8. Một email có nhiều liên kết cần thứ tự và mức ưu tiên rõ

Giả sử một thông báo khóa học có bốn đường dẫn:

1. **Mở bài học mới** (mục tiêu chính).
2. Xem tài liệu thực hành.
3. Tìm trợ giúp.
4. Quản lý email đăng ký.

Khi mọi liên kết đều biến thành nút màu nổi bật, người nhận khó thấy ưu tiên. Một cấu trúc dễ hiểu:

```html
<h1>Bài học HTML mới đã sẵn sàng</h1>
<p>
  Bài học này hướng dẫn cách tạo liên kết và biểu mẫu
  đúng ngữ nghĩa.
</p>

<p>
  <a href="https://hoc.example.org/bai-hoc/101">
    Mở bài học 101: Liên kết và URL
  </a>
</p>

<h2>Tài nguyên đi kèm</h2>
<ul>
  <li>
    <a href="https://hoc.example.org/tai-lieu/lien-ket-html.pdf">
      Mở tài liệu thực hành liên kết HTML (PDF)
    </a>
  </li>
  <li>
    <a href="https://hoc.example.org/tro-giup">
      Xem hướng dẫn và hỗ trợ học tập
    </a>
  </li>
</ul>
```

**Cấu trúc h1/h2/ul/li là nội dung HTML có nghĩa**, không cần CSS hay hình ảnh để phân biệt phần chính với tài nguyên phụ. Trong email, vẫn cần thử các client cụ thể vì một số ứng dụng có thể điều chỉnh khoảng cách, font và style danh sách.

## 9. Ký tự `&` trong `href`: URL và HTML là hai lớp mã hóa khác nhau

Giả sử trang đích cần hai tham số:

```text
https://hoc.example.org/tim-kiem?q=html&lang=vi
```

Trong **mã HTML**, dấu `&` trong giá trị thuộc tính nên được escape thành `&amp;`:

```html
<a href="https://hoc.example.org/tim-kiem?q=html&amp;lang=vi">
  Xem kết quả tìm kiếm HTML bằng tiếng Việt
</a>
```

Khi phân tích HTML, `&amp;` trở thành ký tự `&` **trong giá trị URL**. Người nhận vẫn đi tới URL có query được ngăn bằng `&`; họ không phải nhập `amp;`.

### Hai tầng cần phân biệt

1. **URL encoding:** mã hóa dữ liệu nằm trong path hoặc query, ví dụ dấu cách, dấu `&` xuất hiện như dữ liệu tìm kiếm và ký tự Unicode.
2. **HTML escaping:** mã hóa những ký tự có ý nghĩa trong cú pháp HTML khi URL được đặt vào thuộc tính `href`, đặc biệt `&` và dấu nháy theo ngữ cảnh.

Ví dụ muốn tìm chuỗi **“HTML & CSS”**:

```text
Giá trị dữ liệu: HTML & CSS
Query URL:      q=HTML+%26+CSS
```

Trong markup:

```html
<a href="https://hoc.example.org/tim-kiem?q=HTML+%26+CSS&amp;lang=vi">
  Tìm bài học về HTML và CSS
</a>
```

**Sai thường gặp:** tự ghép dữ liệu thành `?q=HTML & CSS`. Lúc này `&` có thể được diễn giải như dấu ngăn tham số, khiến nội dung query không còn đúng.

### Dấu nháy trong thuộc tính

Luôn dùng dấu nháy rõ ràng:

```html
<a href="https://hoc.example.org/bai-hoc/101">Mở bài 101</a>
```

Nếu URL hoặc dữ liệu được chèn động vào thuộc tính trong hệ thống gửi mail, hãy dùng **bộ dựng template/escaping đúng ngữ cảnh**; không tự nối chuỗi chứa ký tự `"`, `<` hoặc `&` rồi tin rằng HTML sẽ còn hợp lệ.

## 10. Tạo query an toàn ở phía hệ thống gửi, không phải script trong email

Bạn có thể dựng URL trước khi sinh email bằng một chương trình ở server hoặc build pipeline. Ví dụ JavaScript minh họa **chạy ở môi trường tạo email**, không đặt trong nội dung email:

```js
// Chạy trong ứng dụng tạo thư, KHÔNG gửi thẻ script này vào email.
const url = new URL("https://hoc.example.org/tim-kiem");
url.searchParams.set("q", "HTML & CSS");
url.searchParams.set("lang", "vi");

console.log(url.href);
// https://hoc.example.org/tim-kiem?q=HTML+%26+CSS&lang=vi
```

Khi chèn kết quả thành thuộc tính HTML, **escape thuộc tính**:

```html
<a href="https://hoc.example.org/tim-kiem?q=HTML+%26+CSS&amp;lang=vi">
  Tìm bài học HTML và CSS
</a>
```

Quy tắc:

- Đầu tiên tạo URL đúng bằng công cụ xử lý URL/URLSearchParams hoặc thư viện tương ứng.
- Tiếp theo escape theo ngữ cảnh HTML của thuộc tính.
- Cuối cùng kiểm tra URL được client thực sự mở.

**Không double-encode:** nếu một giá trị đã có `%26` mà lại được encode như dữ liệu thô thêm lần nữa, dấu phần trăm có thể biến thành `%25`, tạo query khác. Tương tự, `&amp;` là ký hiệu **trong HTML nguồn** chứ không phải đoạn cần gắn nguyên văn vào tham số URL.

## 11. Chữ tiếng Việt, dấu cách và URL

Tên bài học có thể chứa dấu:

```text
Cấu trúc tài liệu HTML
```

Nếu muốn đưa nó vào query, hãy để công cụ xây URL mã hóa phù hợp. Đừng tùy ý thay mọi dấu cách bằng dấu gạch nối rồi giả định server sẽ hiểu, cũng đừng gửi URL chứa chuỗi chưa được mã hóa vào thuộc tính rồi hy vọng mọi client xử lý giống nhau.

Ví dụ hệ thống tạo thư:

```js
const url = new URL("https://hoc.example.org/tim-kiem");
url.searchParams.set("q", "Cấu trúc tài liệu HTML");
console.log(url.href); // URL có query được mã hóa.
```

**Khi đường dẫn có dấu tiếng Việt**, server cần hỗ trợ đường dẫn/slug đã thiết kế; người gửi và người nhận phải dùng cùng quy tắc. Trong ứng dụng thực tế, slug ổn định như `/bai-hoc/cau-truc-tai-lieu` thường dễ vận hành, nhưng **đừng tự chuyển tên bài thành slug khác với route đang tồn tại**.

### Fragment dẫn tới vị trí trên website

Đây là URL web tuyệt đối có fragment:

```html
<a href="https://hoc.example.org/bai-hoc/101#thuc-hanh">
  Mở phần Thực hành của bài 101
</a>
```

Nó có thể hữu ích nếu website có `id="thuc-hanh"` và trình duyệt điều hướng đúng. **Đừng đánh đồng** với fragment link `href="#thuc-hanh"` nằm bên trong email: cơ chế cuộn đến vị trí **trong email** không thống nhất giữa các ứng dụng thư.

## 12. Liên kết tới tài nguyên ngoài email: PDF, trang học, biểu mẫu và nội dung đa phương tiện

Email nên cung cấp **một lời giới thiệu đủ rõ** về tài nguyên, rồi chuyển người nhận tới trang hoặc tệp được phục vụ trên website. Không phải tài nguyên nào cũng thích hợp để nhúng trực tiếp vào nội dung email.

### Tài liệu PDF

```html
<p>
  Tài liệu thực hành gồm các ví dụ liên kết HTML.
  <a href="https://hoc.example.org/tai-lieu/lien-ket-html.pdf">
    Mở tài liệu thực hành liên kết HTML (PDF)
  </a>.
</p>
```

Nếu tệp có dung lượng đáng kể và hệ thống đã xác minh thông số, có thể bổ sung kích thước:

```html
<a href="https://hoc.example.org/tai-lieu/lien-ket-html.pdf">
  Tải tài liệu thực hành (PDF, khoảng 1,2 MB)
</a>
```

**Đừng tự ghi kích thước tệp giả khi chưa đo.** Tài liệu có thể được cập nhật, và kích thước có thể thay đổi. Nếu server trả PDF theo cơ chế mở trong trình duyệt thay vì tải về, nhãn **“Mở tài liệu PDF”** có thể chính xác hơn “Tải về ngay”.

### Trang bài học

```html
<a href="https://hoc.example.org/bai-hoc/html-forms">
  Đọc bài học về biểu mẫu HTML
</a>
```

Nếu trang yêu cầu đăng nhập, nội dung xung quanh nên nói rõ:

```html
<p>
  Bài học này dành cho người đã có tài khoản.
  <a href="https://hoc.example.org/bai-hoc/html-forms">
    Đăng nhập để mở bài học về biểu mẫu HTML
  </a>.
</p>
```

### Biểu mẫu khảo sát

```html
<p>
  Chúng tôi muốn biết nội dung nào cần cải thiện.
  <a href="https://hoc.example.org/khao-sat/phan-hoi">
    Mở biểu mẫu phản hồi khóa học
  </a>.
</p>
```

Đây là **liên kết tới một trang có form**, không phải form hoạt động ngay trong email. Người nhận được đưa tới website nơi có thể xác thực, kiểm tra dữ liệu, báo lỗi và xác nhận gửi.

### Video hoặc bài giảng trực tuyến

```html
<p>
  <a href="https://hoc.example.org/video/nhap-mon-html">
    Xem bài giảng nhập môn HTML trên website
  </a>.
</p>
```

Nếu video chứa thông tin quan trọng, trang đích nên cung cấp phụ đề/transcript hoặc hình thức tiếp cận phù hợp. Email không nên chỉ có một ảnh thumbnail để người dùng đoán nó có thể mở video.

### Tệp lịch và tài nguyên tải xuống

```html
<a href="https://hoc.example.org/lich/hoc-html.ics">
  Tải lịch học HTML (tệp ICS)
</a>
```

Kiểm tra định dạng MIME, tiêu đề phản hồi và hành vi thực tế. Đừng giả định chỉ dựa vào đuôi `.ics` mà mọi thiết bị sẽ tự tạo sự kiện trong lịch. Người nhận cần biết rằng họ **đang mở/tải một tệp lịch**, không phải xác nhận tham gia trong hệ thống.

## 13. Tài nguyên có thể bị chặn bởi đăng nhập, hết hạn hoặc quyền truy cập

Một URL HTTPS tuyệt đối không có nghĩa mọi người đều xem được nội dung. Trang đích có thể yêu cầu:

- Đăng nhập.
- Quyền thành viên hoặc quyền sở hữu tài liệu.
- Mã truy cập có thời hạn.
- Chọn lại ngôn ngữ hoặc điều khoản truy cập.
- Xác nhận hành động trên một trang riêng.

### Hãy nói rõ điều kiện trước khi bấm

Không rõ:

```html
<a href="https://hoc.example.org/tai-khoan/ho-so">
  Xem ngay
</a>
```

Rõ:

```html
<a href="https://hoc.example.org/tai-khoan/ho-so">
  Đăng nhập để xem hồ sơ học tập
</a>
```

Nếu email chứa liên kết mời tham gia có thời hạn, nội dung nên nói đúng hạn được cấu hình ở server và cung cấp đường yêu cầu lại liên kết khi hết hạn. **Không hứa “Liên kết này luôn dùng được”** nếu backend có chính sách hết hạn.

### Đừng nhúng dữ liệu bí mật vào URL chỉ để bỏ qua bước đăng nhập

Không nên:

```text
https://hoc.example.org/ket-qua?password=mat-khau-gia-dinh
```

URL có thể xuất hiện trong lịch sử trình duyệt, log, hệ thống kiểm tra liên kết và các luồng chuyển hướng. **Mật khẩu và session secret không nên được đặt trong URL**.

Một số luồng hợp pháp như xác minh email hoặc đặt lại mật khẩu cần **token truy cập một lần hoặc có thời hạn**. Những trường hợp đó cần thiết kế riêng: token khó đoán, giới hạn phạm vi, hết hạn, chống tái sử dụng khi phù hợp, kiểm soát phản hồi và cân nhắc khả năng máy quét liên kết truy cập trước người nhận. Không dùng ví dụ bài học này để triển khai cơ chế đăng nhập.

## 14. `mailto:`: mở chức năng soạn thư, không phải gửi thư tự động

Một liên kết email:

```html
<a href="mailto:hotro@example.org">
  Gửi email tới bộ phận hỗ trợ
</a>
```

thường yêu cầu thiết bị có ứng dụng hoặc trình xử lý email được cấu hình. Nó **không tự động gửi nội dung** khi người dùng bấm; người dùng vẫn cần soạn và gửi trong ứng dụng thư của họ.

### Có tiêu đề và nội dung mẫu

Một liên kết có thể cung cấp gợi ý subject/body đã được mã hóa:

```html
<a href="mailto:hotro@example.org?subject=Hoi%20ve%20HTML&amp;body=Xin%20chao">
  Soạn email hỏi về HTML
</a>
```

Ở đây:

- `mailto:hotro@example.org` xác định địa chỉ người nhận.
- `subject=Hoi%20ve%20HTML` gợi ý tiêu đề.
- `body=Xin%20chao` gợi ý phần nội dung.
- Trong mã HTML, dấu ngăn query viết thành `&amp;`.

**Không đưa thông tin cá nhân hoặc dữ liệu nhạy cảm vào subject/body mặc định.** Người nhận nên được tự quyết định nội dung họ muốn gửi.

### Có luôn hoạt động không?

Không. Người nhận có thể:

- Chưa cài ứng dụng email hoặc chưa chọn ứng dụng mặc định.
- Đang đọc mail trong môi trường doanh nghiệp hạn chế protocol handler.
- Không muốn mở một tài khoản email thứ hai.

Nếu liên hệ hỗ trợ là hành động thiết yếu, nên cho thêm **địa chỉ hiển thị bằng chữ** hoặc một **trang hỗ trợ HTTPS**:

```html
<p>
  Email hỗ trợ:
  <a href="mailto:hotro@example.org">hotro@example.org</a>.
  Hoặc
  <a href="https://hoc.example.org/tro-giup">
    mở trang hỗ trợ trên website
  </a>.
</p>
```

Địa chỉ trong ví dụ là địa chỉ giả định; không mặc nhiên là hộp thư được theo dõi.

## 15. `tel:`: hỗ trợ gọi điện trên thiết bị phù hợp

Một liên kết gọi điện có thể dùng:

```html
<a href="tel:+842812345678">
  Gọi bộ phận hỗ trợ: +84 28 1234 5678
</a>
```

**Số này chỉ là số minh họa, không phải số tổng đài thực tế.** Ở ứng dụng chính thức, cần dùng số đã xác minh, định dạng gọi được từ những khu vực người nhận dự kiến và kiểm thử trên thiết bị mục tiêu.

Không phải mọi ứng dụng email trên desktop đều có trình xử lý `tel:`. Nếu gọi điện là kênh hỗ trợ quan trọng, hãy **viết số dễ đọc** và cung cấp lựa chọn khác như email hoặc trang hỗ trợ.

### Tránh mô tả quá mức

Một liên kết `tel:` chỉ yêu cầu hệ điều hành ứng dụng xử lý cuộc gọi. Nó **không bảo đảm** người nhận được kết nối ngay, không phát sinh chi phí hoặc hoàn tất tác vụ. Nội dung nên nói **“Gọi hỗ trợ”** thay vì “Đã kết nối hỗ trợ”.

## 16. Ảnh từ xa trong email cũng cần URL tuyệt đối

Không chỉ `href`, thuộc tính `src` của hình ảnh trong HTML email cũng cần được thiết kế cẩn thận.

Không nên:

```html
<img src="/images/html-hero.png" alt="Bài học HTML">
```

Nên:

```html
<img
  src="https://static.example.org/email/html-hero.png"
  width="560"
  height="280"
  alt="Minh họa cây cấu trúc HTML gồm head và body"
  style="display:block;max-width:100%;height:auto;">
```

**Chỉ dùng URL tuyệt đối không có nghĩa hình sẽ chắc chắn hiện.** Ứng dụng email hoặc người nhận có thể chặn tải ảnh từ xa nhằm bảo vệ riêng tư; hệ thống lọc có thể thay đổi cách fetch hoặc cache; server ảnh có thể trả 404 hoặc sai kiểu nội dung.

### Nội dung quan trọng không nằm duy nhất trong ảnh

Không nên gửi một email chỉ gồm ảnh chứa toàn bộ lời mời, ngày giờ và nút CTA. Khi ảnh bị chặn:

- Thông điệp quan trọng biến mất.
- Người dùng khó kiểm tra đường dẫn.
- Người dùng công nghệ hỗ trợ không có văn bản phù hợp.

Hãy dùng **tiêu đề, đoạn văn và liên kết HTML thật**, coi ảnh là hỗ trợ trực quan:

```html
<h1>Buổi học HTML diễn ra vào thứ Sáu</h1>
<p>Đọc hướng dẫn tham gia trên website để xem giờ theo múi giờ của bạn.</p>
<img
  src="https://static.example.org/email/ve-hinh-minh-hoa.png"
  width="560"
  height="280"
  alt="Hình trang trí về chủ đề học HTML">
<p>
  <a href="https://hoc.example.org/su-kien/hoc-html">
    Xem thông tin và lịch học HTML
  </a>
</p>
```

Trong ví dụ, thông tin thiết yếu vẫn đọc được ngay khi `img` không tải.

### Ảnh chức năng có thể là liên kết, nhưng phải có tên phù hợp

Một logo liên kết tới trang chủ:

```html
<a href="https://hoc.example.org/">
  <img
    src="https://static.example.org/email/logo.png"
    width="140"
    height="44"
    alt="Học HTML — Trang chủ">
</a>
```

Nếu ảnh trong link là nội dung duy nhất của liên kết, `alt` phải giúp xác định **đích hoặc chức năng**. Với ảnh trang trí đứng riêng, `alt=""` có thể phù hợp; đừng để liên kết chỉ có ảnh `alt=""` mà không có tên truy cập được.

## 17. Ảnh nhúng `cid:` và ảnh từ xa không giống nhau

Một số hệ thống email đính kèm hình ảnh vào MIME và tham chiếu qua **Content-ID**:

```html
<img src="cid:html-hero" alt="Minh họa trang HTML">
```

Đây là một kỹ thuật khác với URL HTTPS từ xa. Nó cần MIME message được cấu hình đúng phần inline attachment và Content-ID tương ứng. **Không tự thay đường `https://` thành `cid:` rồi mong ảnh xuất hiện.**

| Nguồn ảnh | Đặc điểm | Lưu ý |
| --- | --- | --- |
| `https://static.example.org/email/hero.png` | Ứng dụng thư lấy tài nguyên từ server ảnh. | Có thể bị chặn hoặc proxy/cache; cần alt và nội dung bằng chữ. |
| `cid:html-hero` | Tham chiếu phần hình gắn trong email MIME. | Cần phần MIME tương ứng; hỗ trợ hiển thị khác nhau giữa client. |
| `data:image/...;base64,...` | Hình dữ liệu nhúng trong URL. | Một số email client lọc hoặc không hỗ trợ; không nên mặc định là phương án tương thích. |

**Phạm vi bài học này tập trung vào những liên kết dẫn tới website/tài nguyên ngoài email.** `cid:` có ích để phân biệt kỹ thuật ảnh inline, nhưng không thay URL HTTPS cho liên kết mở bài học, PDF hay form ngoài email.

## 18. Không dùng `background-image` hoặc biểu tượng như đường duy nhất tới CTA

Một mẫu dễ hỏng:

```html
<table>
  <tr>
    <td style="background-image:url('/img/button.png')">
      &nbsp;
    </td>
  </tr>
</table>
```

Nếu CSS background bị chặn hoặc không được hỗ trợ, không còn nội dung nút. Đồng thời URL hình tương đối không đáng tin cậy.

Thay bằng văn bản hyperlink:

```html
<p>
  <a href="https://hoc.example.org/bai-hoc/101"
     style="background-color:#154a80;color:#fff;
            display:inline-block;padding:12px 18px;">
    Bắt đầu bài 101
  </a>
</p>
```

Nếu muốn có hình nền trang trí, phải bảo đảm:

1. URL ảnh nền tuyệt đối nếu dùng tài nguyên từ xa.
2. Email vẫn có nội dung và liên kết có nghĩa khi hình nền không hiển thị.
3. Chữ có độ tương phản đủ tốt cả khi nền bị loại bỏ.
4. Không biến ảnh thành nơi duy nhất chứa ngày, nút hoặc hướng dẫn.

## 19. Bảo mật: tên liên kết và tên miền không được đánh lừa người nhận

Một dạng phishing phổ biến là **văn bản hiển thị nói một tên miền**, còn `href` dẫn tới tên miền khác.

Không nên:

```html
<!-- Ví dụ phản mẫu: chữ và đích không khớp -->
<a href="https://account.example.net/confirm">
  https://hoc.example.org/tai-khoan
</a>
```

Đây là một ví dụ về **sự không khớp tên miền** (các miền đều giả định). Người nhận có thể tin họ đang mở website học nhưng thực tế URL đích lại khác.

### Các nguyên tắc cần tuân thủ

- Nếu hiển thị một URL thô như văn bản, **đích liên kết phải trùng hoặc được giải thích rõ**.
- Ưu tiên tên miền chính thức, dễ nhận biết thay vì các tên miền ngẫu nhiên khó đoán.
- Tránh dịch vụ rút gọn URL khi người nhận cần kiểm tra độ tin cậy của đích.
- Nếu chuyển tới trang của đối tác/dịch vụ ngoài, nói rõ tên đơn vị hoặc đích: **“Mở tài liệu trên website của đối tác”** khi đúng thực tế.
- Không dùng liên kết có tên “Đăng nhập an toàn” để dẫn tới một domain lạ không được giới thiệu.
- Tránh dùng ký tự Unicode dễ nhầm lẫn trong tên miền hoặc đường dẫn như một cách che giấu đích.

### Link rewriting bởi dịch vụ email

Một số hệ thống thư và bảo mật có thể **viết lại URL** qua máy chủ kiểm tra an toàn hoặc truy vết trước khi đưa người dùng đến đích. Điều này không tự động có nghĩa email bị giả mạo. Nhưng khi vận hành cần:

- Kiểm tra URL cuối cùng sau chuỗi redirect.
- Đảm bảo HTTPS, kiểm tra chứng chỉ và tên miền cuối cùng.
- Không yêu cầu người nhận tự bỏ qua các cảnh báo bảo mật.
- Không phụ thuộc vào việc một link sẽ giữ nguyên từng byte trong hệ thống thư.

**Không cố vượt bộ lọc an toàn bằng cách giấu URL hoặc làm rối link.** Mục tiêu của email HTML là đưa người nhận đến đúng nội dung một cách minh bạch.

## 20. Theo dõi click và URL chuyển hướng: thận trọng với dữ liệu người dùng

Email marketing hoặc thông báo sản phẩm đôi khi thêm tham số chiến dịch:

```html
<a href="https://hoc.example.org/bai-hoc/101?utm_source=email&amp;utm_medium=notification">
  Đọc bài 101
</a>
```

Về mặt kỹ thuật, query chứa thông tin nguồn truy cập có thể hỗ trợ đo lường. Nhưng không phải dữ liệu nào cũng nên có trong đường link.

### Không để thông tin nhạy cảm trong query

Tránh đường dẫn như:

```text
https://hoc.example.org/bai-hoc/101?email=nguoi-dung@example.org&password=secret
```

Đây là **phản mẫu tuyệt đối không sử dụng**. URL có thể đi vào log server, lịch sử trình duyệt, cơ chế bảo mật của hệ thống thư và các bề mặt phân tích.

Khi thực sự cần nhận diện người dùng/phiên truy cập qua liên kết:

- Dùng cơ chế được thiết kế có quyền hạn tối thiểu và thời hạn phù hợp.
- Hạn chế dữ liệu cá nhân trong query; tuân thủ chính sách riêng tư/đồng ý áp dụng.
- Không cho phép redirect mở tùy ý theo tham số chưa được kiểm tra.
- Tách liên kết đo lường khỏi hành động thay đổi trạng thái nguy hiểm.

### Vì sao open redirect là rủi ro?

Một hệ thống redirect kiểu:

```text
https://hoc.example.org/chuyen-huong?next=https://example.net/
```

có thể bị lạm dụng nếu tham số `next` được chấp nhận tùy ý để đưa người dùng tới website bất kỳ. Một đường đi an toàn cần kiểm tra danh sách đích hợp lệ, hành vi redirect và mối quan hệ tên miền; **không tin dữ liệu redirect do người nhận tự thay đổi**.

## 21. Liên kết trong email có thể bị máy quét truy cập trước người dùng

Nhiều hệ thống bảo mật email tự động kiểm tra hoặc truy cập URL để phát hiện nguy cơ. Do đó **một HTTP GET từ link email không chắc chắn do chính người nhận bấm**.

Điều này quan trọng khi URL được thiết kế như một hành động làm thay đổi dữ liệu:

```text
GET /xoa-tai-khoan?token=...
GET /xac-nhan-thanh-toan?token=...
GET /hoan-tat-dang-ky?token=...
```

Các endpoint như vậy **không nên tự thực hiện tác vụ nguy hiểm chỉ vì có ai đó GET URL**. Một bộ quét hoặc proxy có thể khiến hành động xảy ra ngoài ý định của người nhận.

### Mô hình phù hợp hơn cho các tác vụ có hậu quả

1. Email đưa người dùng tới **trang giải thích hành động** qua liên kết HTTPS tuyệt đối.
2. Trang đích hiển thị đối tượng, tác động và điều kiện cần biết.
3. Người dùng xác nhận bằng một **thao tác POST được server kiểm tra**, hoặc cơ chế chuyên biệt an toàn theo tiêu chuẩn.
4. Server xác nhận kết quả và đưa ra trang thành công/lỗi có thể đọc.

Ví dụ email:

```html
<a href="https://hoc.example.org/tai-khoan/quan-ly">
  Mở trang quản lý tài khoản
</a>
```

Không nên đặt nhãn “Xóa tài khoản ngay” trên link mà chỉ một lần GET đã xóa tài khoản.

**Ngoại lệ theo giao thức:** hủy đăng ký danh sách thư có cơ chế **one-click unsubscribe** được định nghĩa riêng ở header và yêu cầu xử lý POST tương ứng; xem phần tiếp theo. Không đồng nhất cơ chế chuyên biệt đó với một URL GET tùy ý.

## 22. Liên kết hủy đăng ký và `List-Unsubscribe`

Đối với nhiều email thông báo/tiếp thị, người nhận cần có cách quản lý hoặc dừng nhận thư phù hợp với loại thư và yêu cầu áp dụng. Nội dung email có thể có:

```html
<p>
  Bạn không muốn tiếp tục nhận thông báo học tập?
  <a href="https://hoc.example.org/email/tuy-chon">
    Quản lý tùy chọn nhận email
  </a>.
</p>
```

hoặc, nếu đúng hành vi server:

```html
<p>
  <a href="https://hoc.example.org/email/huy-dang-ky">
    Mở trang hủy đăng ký email
  </a>.
</p>
```

**Không gọi là “Hủy đăng ký thành công” nếu link chỉ mở một trang quản lý và người nhận chưa thực hiện/xác nhận thao tác.**

### Liên kết trong nội dung khác với header của email

Một email có thể dùng các **header MIME/SMTP** chuyên biệt, chẳng hạn:

```text
List-Unsubscribe: <https://hoc.example.org/unsubscribe/token>
List-Unsubscribe-Post: List-Unsubscribe=One-Click
```

Đây chỉ là **ví dụ minh họa hình dạng header**, không phải một cơ chế one-click hoàn chỉnh hay token thật. Theo mô hình one-click của RFC 8058, hệ thống gửi và endpoint phải được cấu hình để ứng dụng thư có thể gửi **POST theo quy tắc** và yêu cầu được xử lý an toàn. Các yêu cầu xác thực/thỏa thuận gửi thư cũng cần được tuân thủ theo hệ sinh thái và chính sách áp dụng.

**Không đặt những dòng header trên vào HTML body và mong chúng tự có tác dụng.** Header là metadata do hệ thống gửi email thiết lập.

### Cẩn thận với GET hủy đăng ký

Vì phần mềm bảo mật có thể truy cập link qua GET trước người dùng, một URL GET tự hủy đăng ký ngay có thể gây hành vi không mong muốn. Trang hủy đăng ký trong nội dung có thể hiển thị bước xác nhận phù hợp, trong khi **one-click header** dùng giao thức POST chuyên biệt. Phải thiết kế hệ thống đúng yêu cầu chính sách/luật áp dụng, không tự thêm bước gây khó khăn không hợp lý.

### Không đưa email cá nhân ra URL khi không cần

Thay vì:

```text
https://hoc.example.org/huy?email=nguoi-nhan@example.org
```

một hệ thống có thể dùng token có phạm vi và thời hạn được quản lý phù hợp, hoặc trang quản lý có xác thực. Token này **cũng là dữ liệu nhạy cảm cần bảo vệ**, không phải thứ có thể ghi log/chia sẻ tùy tiện.

## 23. Plain text alternative là đường dự phòng quan trọng

HTML email không nên là nơi duy nhất chứa thông điệp. Trong hệ thống gửi thư hỗ trợ, thường nên tạo **hai phần nội dung cùng ý nghĩa** trong một email dạng `multipart/alternative`:

1. **`text/plain`:** văn bản thuần, URL hiển thị đầy đủ, không phụ thuộc markup/CSS.
2. **`text/html`:** heading, đoạn văn, liên kết và trình bày có ngữ nghĩa.

Ví dụ nội dung plain text:

```text
BÀI HỌC HTML MỚI

Bài 101: Liên kết và URL trong HTML đã sẵn sàng.

Mở bài học:
https://hoc.example.org/bai-hoc/101

Mở tài liệu thực hành PDF:
https://hoc.example.org/tai-lieu/lien-ket-html.pdf

Cần hỗ trợ?
https://hoc.example.org/tro-giup

Quản lý tùy chọn nhận email:
https://hoc.example.org/email/tuy-chon
```

Đường dẫn trong bản plain text nên dùng **URL tuyệt đối đầy đủ**, không có ký hiệu HTML `&amp;` trong URL văn bản thường. Nếu query có hai tham số, bản plain text sẽ dùng `&` thật.

### Lợi ích của bản plain text

- Nội dung vẫn dễ tiếp cận ở ứng dụng hoặc chế độ chỉ hiển thị chữ.
- Người nhận có thể đọc và sao chép URL nếu không có cách render nút HTML.
- Hệ thống kiểm thử có thể đối chiếu đích giữa HTML và text.
- Email có lời giải thích, liên kết và phương án liên hệ mà không phụ thuộc ảnh.

**Chỉ viết một đoạn `<pre>` trong HTML không tạo ra MIME `text/plain` alternative.** Hệ thống gửi thư phải thực sự cấu hình các phần MIME tương ứng.

## 24. Khi link mở một trang web, chính trang đó cũng cần chịu lỗi

Một URL tuyệt đối không tự bảo đảm trải nghiệm sau click là tốt. Trang đích phải:

- Phục vụ qua HTTPS với tên miền đã công bố.
- Trả nội dung HTML có ý nghĩa hoặc trang xác thực phù hợp.
- Hỗ trợ mở trực tiếp URL, refresh và quay lại.
- Hiển thị lỗi rõ ràng nếu tài nguyên không tồn tại hoặc hết quyền truy cập.
- Có `h1`, nhãn form và nút submit native cho tác vụ phù hợp.
- Không yêu cầu JavaScript để **biết nội dung cốt lõi là gì** nếu loại trang cho phép HTML-first.
- Không thực hiện hành động thay đổi trạng thái nguy hiểm chỉ vì URL bị GET.

### Một trang tài nguyên được nhận dạng rõ

Ví dụ trang đích (đây là **HTML của website**, không phải nội dung trong email):

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Bài 101: Liên kết HTML</title>
</head>
<body>
  <main>
    <h1>Bài 101: Liên kết và URL</h1>
    <p>
      Tìm hiểu cách tạo liên kết rõ nghĩa và sử dụng URL
      theo ngữ cảnh HTML.
    </p>
    <a href="/bai-hoc/102">Đọc bài 102</a>
  </main>
</body>
</html>
```

**Sự khác biệt quan trọng:** trên website này, URL tương đối `/bai-hoc/102` có thể hợp lý vì trình duyệt có document base URL. **Trong chính HTML email**, phải viết URL đầy đủ `https://hoc.example.org/bai-hoc/102` để không dựa vào ngữ cảnh không ổn định.

## 25. Ví dụ HTML email hoàn chỉnh: bài học mới với CTA và tài nguyên ngoài email

Một email mẫu cần cung cấp được các thông tin sau **ngay trong nội dung HTML**, trước khi tính đến CSS hoặc hình ảnh:

1. Tên thông điệp và lý do người nhận nhận được thư.
2. Bài học hoặc tài nguyên được giới thiệu.
3. Một CTA chính có `href` HTTPS tuyệt đối.
4. Tài liệu bổ sung với tên và định dạng rõ.
5. Cách liên hệ hoặc nhận trợ giúp.
6. Đường quản lý tùy chọn nhận thư.

Đây là mã HTML minh họa **cho nội dung phần `text/html` của một email**. Nó không chứa JavaScript hay form bên trong email; các đường dẫn đều là địa chỉ ví dụ cần được thay bằng URL chính thức đã kiểm chứng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Bài học HTML mới</title>
</head>
<body style="margin:0;padding:0;background-color:#f4f6f8;">
  <table
    role="presentation"
    width="100%"
    cellpadding="0"
    cellspacing="0"
    border="0"
    style="border-collapse:collapse;">
    <tr>
      <td align="center"
          style="padding:20px 12px;">

        <table
          role="presentation"
          width="600"
          cellpadding="0"
          cellspacing="0"
          border="0"
          style="width:100%;max-width:600px;
                 background-color:#ffffff;
                 border-collapse:collapse;">

          <tr>
            <td style="padding:24px 24px 8px;
                       font-family:Arial,sans-serif;
                       color:#1b2630;">
              <p style="margin:0 0 12px;font-size:14px;">
                Chương trình học WEB_HTML
              </p>
              <h1 style="margin:0 0 16px;
                         font-size:26px;line-height:32px;">
                Bài học mới: Liên kết và URL trong HTML
              </h1>
              <p style="margin:0 0 16px;
                        font-size:16px;line-height:24px;">
                Bài học hướng dẫn cách viết liên kết
                có nghĩa, chọn URL phù hợp và xử lý
                trường hợp tài nguyên không tải được.
              </p>
            </td>
          </tr>

          <tr>
            <td style="padding:0 24px 12px;">
              <img
                src="https://static.example.org/email/html-links.png"
                width="552"
                height="276"
                alt="Minh họa các liên kết trong một trang học HTML"
                style="display:block;
                       width:100%;max-width:552px;
                       height:auto;">
            </td>
          </tr>

          <tr>
            <td style="padding:4px 24px 20px;">
              <table role="presentation"
                     cellpadding="0"
                     cellspacing="0"
                     border="0">
                <tr>
                  <td bgcolor="#154a80"
                      style="background-color:#154a80;
                             border-radius:6px;
                             text-align:center;">
                    <a
                      href="https://hoc.example.org/bai-hoc/lien-ket-html"
                      style="display:inline-block;
                             padding:14px 22px;
                             font-family:Arial,sans-serif;
                             font-size:16px;
                             font-weight:bold;
                             line-height:22px;
                             color:#ffffff;
                             text-decoration:none;">
                      Mở bài học về liên kết HTML
                    </a>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <tr>
            <td style="padding:0 24px 18px;
                       font-family:Arial,sans-serif;
                       font-size:15px;line-height:23px;
                       color:#1b2630;">
              <p style="margin:0 0 12px;">
                Nếu nút không hiển thị đúng,
                <a
                  href="https://hoc.example.org/bai-hoc/lien-ket-html"
                  style="color:#154a80;text-decoration:underline;">
                  mở bài học bằng liên kết văn bản
                </a>.
              </p>
              <h2 style="font-size:20px;line-height:26px;
                         margin:18px 0 10px;">
                Tài nguyên kèm theo
              </h2>
              <p style="margin:0 0 10px;">
                <a
                  href="https://hoc.example.org/tai-lieu/lien-ket-html.pdf"
                  style="color:#154a80;text-decoration:underline;">
                  Mở tài liệu thực hành liên kết HTML (PDF)
                </a>
              </p>
              <p style="margin:0 0 10px;">
                <a
                  href="https://hoc.example.org/tro-giup"
                  style="color:#154a80;text-decoration:underline;">
                  Xem hướng dẫn hỗ trợ học tập
                </a>
              </p>
            </td>
          </tr>

          <tr>
            <td style="padding:18px 24px 24px;
                       border-top:1px solid #cbd5e1;
                       font-family:Arial,sans-serif;
                       font-size:13px;line-height:20px;
                       color:#334155;">
              <p style="margin:0 0 10px;">
                Bạn nhận email này vì đã đăng ký
                thông báo bài học trong hệ thống.
              </p>
              <p style="margin:0;">
                <a
                  href="https://hoc.example.org/email/tuy-chon"
                  style="color:#154a80;text-decoration:underline;">
                  Quản lý tùy chọn nhận email
                </a>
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

### Vì sao mẫu này phù hợp với mục tiêu bài học?

- Tất cả link ra website/tài nguyên dùng **HTTPS và URL tuyệt đối**.
- CTA là một **`a href` thật** trong bảng trình bày, không dùng `onclick`.
- Tên CTA diễn tả **mở bài học**, không khẳng định người nhận đã hoàn thành đăng ký.
- PDF được ghi rõ **loại tài nguyên**.
- Hình minh họa có `alt` và **không chứa thông điệp duy nhất**.
- Header, nội dung, tài nguyên phụ và footer có văn bản dễ hiểu khi CSS bị loại bỏ.
- Footer có đường quản lý tùy chọn nhận email, trong khi cơ chế List-Unsubscribe nếu cần phải được xử lý **ở hệ thống gửi và server**, không phải chỉ trong body.
- Không có biểu mẫu hoặc mã JavaScript mà email client thường không hỗ trợ.

### Những phần bắt buộc thay khi triển khai thật

Tên miền học tập, CDN, ảnh, PDF, trang hỗ trợ và trang quản lý email trong ví dụ đều là **giả định**. Không gửi mẫu nguyên xi cho người dùng rồi tuyên bố các liên kết hoạt động. Cũng không gửi hình ảnh/tệp tài nguyên thử nghiệm có URL không thuộc tổ chức quản lý nếu chưa có quyền.

### Không nhầm khả năng hiển thị với khả năng hoạt động

Một ứng dụng email có thể hiển thị:

- Nút có màu và bo góc đúng.
- Ảnh minh họa.
- Văn bản trông như liên kết.

Nhưng chất lượng vẫn chưa đạt nếu URL đích trả 404, bị chặn bởi đăng nhập không có hướng dẫn, hoặc trang PDF chỉ tải được trong mạng nội bộ. **Phải kiểm thử hành trình sau click**, không chỉ xem ảnh chụp email.

## 26. Bản văn bản thuần đi kèm mẫu HTML

Bản `text/plain` tương ứng nên giữ **cùng thông tin thiết yếu và đích liên kết**:

```text
BÀI HỌC MỚI: LIÊN KẾT VÀ URL TRONG HTML

Bài học hướng dẫn cách viết liên kết có nghĩa,
chọn URL phù hợp và xử lý tài nguyên lỗi.

Mở bài học về liên kết HTML:
https://hoc.example.org/bai-hoc/lien-ket-html

Mở tài liệu thực hành liên kết HTML (PDF):
https://hoc.example.org/tai-lieu/lien-ket-html.pdf

Xem hướng dẫn hỗ trợ học tập:
https://hoc.example.org/tro-giup

Bạn nhận email này vì đã đăng ký thông báo bài học.
Quản lý tùy chọn nhận email:
https://hoc.example.org/email/tuy-chon
```

Trong hệ thống gửi, tạo một email có **hai phần MIME** theo cơ chế phù hợp. Không gửi hai email riêng chỉ vì có hai định dạng nếu mục tiêu là multipart/alternative.

### Khi HTML có query

Trong HTML:

```html
<a href="https://hoc.example.org/tim-kiem?q=html&amp;lang=vi">
  Tìm bài học HTML bằng tiếng Việt
</a>
```

Trong plain text:

```text
Tìm bài học HTML bằng tiếng Việt:
https://hoc.example.org/tim-kiem?q=html&lang=vi
```

**`&amp;` chỉ là cú pháp escape trong markup HTML.** Bản plain text phải thể hiện URL bình thường, không thêm `amp;` như một tham số giả.

## 27. Mẫu thứ hai: thư mời hoàn thành thao tác trên website

Không phải email nào cũng giới thiệu bài học. Một email có thể mời người nhận xem và xác nhận đăng ký:

```html
<h1>Kiểm tra thông tin đăng ký khóa học</h1>
<p>
  Hệ thống đã nhận yêu cầu bắt đầu quy trình đăng ký.
  Bạn cần kiểm tra thông tin trên website trước khi hoàn tất.
</p>
<p>
  <a href="https://hoc.example.org/dang-ky/kiem-tra">
    Mở trang kiểm tra thông tin đăng ký
  </a>
</p>
<p>
  Nếu bạn không thực hiện yêu cầu này,
  <a href="https://hoc.example.org/tro-giup">
    xem hướng dẫn bảo vệ tài khoản
  </a>.
</p>
```

Mẫu này cố ý dùng **“Mở trang kiểm tra”** thay vì “Đã đăng ký thành công”. Việc hoàn tất cần kết quả xác nhận của server ở trang đích.

### Hành động đổi trạng thái không nên dựa chỉ vào GET

Đối với các thao tác có hậu quả như đổi mật khẩu, hủy đơn hàng, xóa dữ liệu hoặc thanh toán:

- Link trong email có thể đưa tới **trang giải thích** qua HTTPS.
- Người nhận thực hiện **bước xác nhận phù hợp** trên website.
- Backend kiểm tra danh tính/quyền và thực hiện hành động qua cơ chế HTTP phù hợp.
- Kết quả được xác nhận bằng một trang HTML thành công/lỗi có nghĩa.

Máy quét link có thể theo URL trước người dùng; vì vậy **không coi GET từ email là bằng chứng đủ rằng người dùng đã xác nhận một thao tác nguy hiểm**.

## 28. Kiểm tra URL bằng bảng inventory trước khi gửi

Đối với một mẫu email có nhiều liên kết, một bảng kiểm tra riêng giúp tránh sót:

| Vị trí trong email | Nhãn người nhận đọc | URL tuyệt đối dự kiến | Loại đích | Điều phải xác minh |
| --- | --- | --- | --- | --- |
| CTA chính | “Mở bài học HTML” | `https://hoc.example.org/bai-hoc/101` | HTML page | Có bài 101, HTTPS và nội dung đúng. |
| Tài liệu phụ | “Mở tài liệu (PDF)” | `https://hoc.example.org/tai-lieu/html.pdf` | PDF | Tệp tồn tại, đúng định dạng/quyền. |
| Hỗ trợ | “Xem hướng dẫn hỗ trợ” | `https://hoc.example.org/tro-giup` | HTML page | Có cách liên hệ thật. |
| Tùy chọn email | “Quản lý tùy chọn nhận email” | `https://hoc.example.org/email/tuy-chon` | Trang quản lý | Người dùng thực hiện được đúng tùy chọn. |

Đây là bảng **giả định phục vụ luyện tập**, không phải kết quả xác minh URL thật. Trong sản phẩm, cột xác minh cần được điền bằng kết quả thử của môi trường triển khai.

### Phát hiện lỗi nhãn và đích

So sánh từng cặp:

- Nhãn **“Mở tài liệu PDF”** nhưng máy chủ trả HTML login không giải thích → cần thông tin về đăng nhập hoặc đổi nhãn.
- Nhãn **“Xem hướng dẫn”** nhưng đích là trang thanh toán → không khớp, phải sửa.
- Nhãn chứa URL nhìn thấy `hoc.example.org` nhưng href qua một website khác không được thông báo → cần xem xét minh bạch và bảo mật.
- Nhãn **“Hủy nhận thư”** nhưng đích chỉ là trang thông tin không có cách hủy → không đáp ứng lời hứa của nhãn.

## 29. Kiểm thử email trong ứng dụng nhận thực tế

Một file HTML mở bằng Chrome không chứng minh nó hiển thị đúng trong Gmail, Outlook, Apple Mail hoặc những ứng dụng thư di động. Chúng có thể xử lý HTML, CSS, ảnh và liên kết khác nhau.

### Quy trình thử có kiểm soát

1. **Tạo bản gửi thử** theo cùng hệ thống MIME/template dự kiến dùng thật, không chỉ mở HTML ở trình duyệt.
2. **Kiểm tra nguồn `text/html`:** tất cả `href` dẫn ra ngoài có scheme, host và đường dẫn đúng.
3. **Kiểm tra HTML escaping:** query trong markup có `&amp;` ở vị trí cần thiết, khi click URL đúng không có tham số `amp;` thừa.
4. **Kiểm tra bản `text/plain`:** chứa cùng nội dung và URL đầy đủ ở dạng văn bản.
5. **Gửi tới các ứng dụng thư mục tiêu:** ít nhất một webmail, một client desktop và một client di động nếu đối tượng nhận dùng những môi trường này.
6. **Bật chế độ chặn hình ảnh từ xa:** tiêu đề, nội dung, CTA, tên link và cách liên hệ còn rõ không?
7. **Tắt/giảm CSS nếu công cụ kiểm thử cho phép:** link có thể nhận ra bằng chữ và thao tác không?
8. **Kiểm tra bàn phím và công nghệ hỗ trợ khi có thể:** người dùng có thể duyệt các link theo tên riêng biệt không?
9. **Bấm CTA:** trình duyệt/webview mở đúng URL cuối cùng sau redirect không?
10. **Mở URL trực tiếp trong tab mới hoặc ẩn danh:** có sai quyền, sai ngôn ngữ, mất trang hay không?
11. **Kiểm tra tài liệu tải xuống:** Content-Type, quyền truy cập và cách mở file đúng lời hứa không?
12. **Kiểm tra `mailto:`/`tel:`:** thiết bị có handler; có kênh dự phòng nếu không?
13. **Kiểm tra hủy đăng ký:** link hiển thị đúng và hệ thống gửi thiết lập header cần thiết khi chính sách yêu cầu.
14. **Kiểm tra máy quét/chuyển hướng:** endpoint GET có vô tình thực hiện hành động thay đổi dữ liệu không?
15. **Kiểm tra link tracking/redirect:** URL cuối đúng tên miền, không có redirect mở tùy ý hoặc lộ dữ liệu không phù hợp.
16. **Kiểm tra với mạng chậm:** nội dung chữ và URL vẫn hiện, ảnh không phải điều kiện để hiểu email.

**Không cần thử mọi client có trên thế giới**, nhưng phải ghi rõ các client/phiên bản/thiết bị quan trọng với người nhận và không suy rộng kết quả từ một ảnh chụp duy nhất.

### Bảng ghi kết quả thử

| Client/môi trường | CTA chính | PDF | Chặn ảnh | Plain text | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| Webmail A | Chưa thử | Chưa thử | Chưa thử | Chưa thử | Điền sau khi gửi thử. |
| Desktop B | Chưa thử | Chưa thử | Chưa thử | Chưa thử | Kiểm tra padding/bảng trình bày. |
| Di động C | Chưa thử | Chưa thử | Chưa thử | Chưa thử | Kiểm tra kích thước chữ/vùng bấm. |

Đây là **mẫu trống**, không phải dữ liệu đo đã thu thập. Không ghi “PASS” trước khi kiểm tra thực tế.

## 30. Các lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| `href="/bai-hoc/101"` | Không có URL cơ sở đáng tin trong email. | Dùng URL HTTPS đầy đủ. |
| `href="../tai-lieu.pdf"` | Đường dẫn có thể được giải quyết sai. | Trỏ trực tiếp tới URL tài nguyên. |
| `href="//cdn.example.org/file.pdf"` | Phụ thuộc scheme trong ngữ cảnh hiển thị. | Dùng `https://...`. |
| Chỉ dùng `<base>` để sửa link tương đối | Nhiều client loại bỏ/không dùng như web browser. | URL tuyệt đối trên từng `href`/`src`. |
| `href="#"` với `onclick` | JavaScript thường bị chặn; click không mở nội dung. | Dùng `<a href="https://...">`. |
| `href="javascript:..."` | Có thể bị chặn và có rủi ro. | Dẫn tới trang web thật. |
| Link tên “Bấm vào đây” | Không rõ đích khi tách khỏi ngữ cảnh. | Nêu “Mở bài học…” hoặc “Tải PDF…”. |
| Hai link khác đích cùng tên “Xem thêm” | Người dùng khó phân biệt. | Đặt tên theo chủ đề/tài nguyên. |
| Chữ hiển thị là miền A, href là miền B | Dễ gây hiểu nhầm hoặc gợi phishing. | Cho nội dung khớp đích, minh bạch chuyển hướng. |
| CTA chỉ là ảnh có chữ | Mất CTA khi chặn ảnh; không có link tên rõ. | Dùng anchor chữ thật. |
| CTA dùng `button onclick` | Không có hành vi ổn định trong email. | Dùng anchor styled như nút. |
| URL query chứa `&` chưa escape trong HTML | Có thể bị parser diễn giải khác khi có entity. | Dùng `&amp;` trong thuộc tính HTML. |
| Dữ liệu query chứa dấu `&` chưa encode | Tách sai tham số. | Dùng URLSearchParams/URL encoding trước khi HTML escape. |
| Nhúng nguyên `&amp;` trong plain text URL | Bản text có thể chứa query sai. | Dùng dấu `&` bình thường. |
| `src="/images/banner.png"` | Ảnh có thể không tải trong email. | Dùng URL HTTPS tuyệt đối và alt phù hợp. |
| Toàn bộ nội dung là hình | Mất thông tin khi chặn ảnh. | Tiêu đề, mô tả và link là văn bản HTML. |
| Chỉ dùng link PDF đã hết quyền | Người dùng nhận 403/404. | Kiểm tra endpoint/quyền hoặc giải thích điều kiện đăng nhập. |
| Dùng URL rút gọn khó nhận biết | Người dùng khó xác minh đích. | Ưu tiên miền chính thức, minh bạch. |
| GET từ email tự xóa tài khoản | Máy quét link có thể kích hoạt. | Trang xác nhận/POST an toàn theo nghiệp vụ. |
| Link hủy đăng ký body bị coi là one-click header | Không thiết lập giao thức header/MIME. | Cấu hình List-Unsubscribe/one-click ở tầng gửi/server nếu cần. |
| Không có bản plain text | Email kém hữu dụng ở client chỉ hiển thị chữ. | Tạo multipart/alternative có text/plain tương đương. |
| Chỉ kiểm tra HTML bằng trình duyệt | Bỏ sót khác biệt ứng dụng thư. | Gửi email thử tới client mục tiêu. |
| Trang đích chỉ chạy được qua SPA router | Refresh/link trực tiếp có thể hỏng. | Hỗ trợ URL trực tiếp bằng server/prerender phù hợp. |
| Thông báo “Đã gửi” chỉ nhờ click | Chưa có xác nhận backend. | Trang xác nhận dựa trên kết quả thật. |

## 31. Checklist trước khi phát hành

### URL và kỹ thuật

- [ ] Mọi link tới website/file dùng URL **HTTPS tuyệt đối**, không dùng đường tương đối.
- [ ] Các link `mailto:`/`tel:` được dùng đúng mục đích và có phương án khác khi cần.
- [ ] Không phụ thuộc `<base>`, `onclick`, `javascript:` hoặc nội bộ hash email để hoàn tất tác vụ chính.
- [ ] Query được encode đúng trước khi escape cho HTML; dấu `&` trong markup là `&amp;`.
- [ ] URL đích sau redirect đã được kiểm tra.
- [ ] Không chứa mật khẩu, session secret hoặc PII không cần thiết trong URL.
- [ ] Các URL hình ảnh từ xa có HTTPS và `alt` phù hợp.
- [ ] Link đến tệp đúng loại tài nguyên được thông báo.

### Ngữ nghĩa và khả năng tiếp cận

- [ ] CTA chính có tên rõ ý nghĩa khi đọc độc lập.
- [ ] Những link khác đích có tên giúp phân biệt.
- [ ] Không chỉ dùng hình ảnh, màu hoặc CSS để truyền đạt một hành động.
- [ ] CTA dùng `<a href>` thật; bảng layout nếu có dùng `role="presentation"` khi phù hợp.
- [ ] Font, tương phản, khoảng cách và vùng bấm được kiểm tra trên màn hình nhỏ.
- [ ] HTML có heading/đoạn/list rõ ràng và lang khi môi trường email giữ được.
- [ ] Bản `text/plain` mang cùng thông tin chính và URL đủ dùng.

### Hành động và vận hành

- [ ] Nhãn nói đúng liệu người dùng đang **xem**, **mở form**, **xác nhận** hay **tải tệp**.
- [ ] Route đích phục vụ được khi người nhận mở trực tiếp.
- [ ] Nếu cần đăng nhập, đã thông báo và thiết kế điều hướng sau đăng nhập an toàn.
- [ ] GET từ email không tự thực hiện hành động nguy hiểm chỉ vì máy quét link truy cập.
- [ ] Các token đặc biệt có phạm vi, thời hạn và xử lý server phù hợp.
- [ ] Đường quản lý/hủy nhận email thực sự được triển khai theo yêu cầu áp dụng.
- [ ] Các header one-click, nếu cần, được cấu hình ở hệ thống gửi chứ không phải chỉ trong HTML body.
- [ ] Đã gửi thử đến các client, thử chặn ảnh và đối chiếu plain text.

## 32. Bài tập thực hành

### Bài 1: Sửa URL tương đối

Hãy sửa:

```html
<a href="/bai-hoc/101">Bài học 101</a>
<a href="../tai-lieu/huong-dan.pdf">Hướng dẫn</a>
<img src="/images/logo.png" alt="Logo">
```

Giả sử website chính `https://hoc.example.org` và server ảnh ở `https://static.example.org`. Viết markup với URL tuyệt đối; giải thích vì sao không chỉ thêm `<base>`.

### Bài 2: Đặt tên liên kết rõ nghĩa

Một email chứa ba liên kết cùng nhãn “Bấm vào đây”, lần lượt dẫn tới:

- Bài học về bảng dữ liệu.
- File PDF thực hành.
- Trang hỗ trợ.

Hãy đổi tên ba liên kết sao cho một người chỉ đọc danh sách link vẫn hiểu đích.

### Bài 3: Sửa CTA có `onclick`

```html
<div class="button" onclick="open('https://hoc.example.org/bai-hoc/101')">
  Bắt đầu học
</div>
```

Viết lại bằng HTML có `a href` thật. Nếu dùng CSS để tạo hình nút, phần nào vẫn phải còn lại khi CSS bị loại?

### Bài 4: Mã hóa query

Bạn muốn dẫn tới tìm kiếm chuỗi **“HTML & CSS”** bằng tiếng Việt:

```text
https://hoc.example.org/tim-kiem
```

Hãy viết `href` trong HTML email chứa hai tham số `q` và `lang`, và URL trong bản text/plain. Phân biệt `%26` với `&amp;`.

### Bài 5: Liên kết tải PDF

Mẫu ban đầu:

```html
<a href="https://hoc.example.org/tai-lieu/huong-dan.pdf">Xem thêm</a>
```

Đổi nhãn cho rõ. Nếu server yêu cầu đăng nhập trước khi tải, nội dung email nên báo gì?

### Bài 6: Phân biệt `mailto:` và HTTPS

Thiết kế hai lựa chọn liên hệ: soạn email cho `hotro@example.org` và mở trang trợ giúp `https://hoc.example.org/tro-giup`. Vì sao `mailto:` không thể được coi là đường liên hệ duy nhất có bảo đảm?

### Bài 7: `tel:` trên điện thoại và desktop

Viết link gọi tới số minh họa `+84 28 1234 5678`; giải thích vì sao phải hiển thị số dạng chữ và không khẳng định mọi thiết bị đều thực hiện cuộc gọi.

### Bài 8: Ảnh bị chặn

Email chỉ gồm banner `hero.png` chứa câu “Bài học mới” và hình nút “Mở bài”, không có văn bản nào khác. Hãy đề xuất HTML có tiêu đề, mô tả, `alt` và liên kết thật để người nhận vẫn hiểu khi ảnh không tải.

### Bài 9: Tên miền hiển thị không khớp đích

Cho:

```html
<a href="https://portal.example.net/dang-nhap">
  https://hoc.example.org/dang-nhap
</a>
```

Nêu vấn đề về độ tin cậy. Đề xuất hai cách sửa **chỉ khi bạn đã xác minh tên miền chính thức**.

### Bài 10: Máy quét link

Một link trong email dẫn tới `GET /xoa-tai-khoan?token=...` và xóa ngay dữ liệu khi được truy cập. Vì sao thiết kế này nguy hiểm? Phác thảo luồng trang xác nhận và thao tác server phù hợp.

### Bài 11: Hủy đăng ký email

Giải thích khác biệt giữa liên kết “Quản lý tùy chọn nhận email” trong HTML body với header `List-Unsubscribe` và `List-Unsubscribe-Post`. Vì sao không nên thực hiện hủy đăng ký tự động chỉ bởi GET từ một link thông thường?

### Bài 12: Plain text alternative

Viết bản text/plain ngắn tương đương một email HTML có:

- Một bài học mới với URL HTTPS.
- Một tài liệu PDF.
- Một liên kết trang hỗ trợ.

Giải thích vì sao không dùng `&amp;` trong URL văn bản thuần.

### Bài 13: Kiểm tra trang đích thực

Một link dùng `href="https://hoc.example.org/bai-hoc/102"`, nhưng sau click server trả 404. Markup có đúng cú pháp không? Tại sao vẫn chưa đạt tiêu chí “liên kết thật và tài nguyên có ích”?

### Bài 14: Xây mẫu email hoàn chỉnh

Viết HTML email ngắn cho bài “Biểu mẫu HTML”, có:

1. `h1` và mô tả bằng chữ.
2. CTA chính `a href` HTTPS tuyệt đối.
3. Tài nguyên PDF có nhãn định dạng.
4. Đường trợ giúp.
5. Liên kết quản lý email.
6. Một đoạn plain text alternative tương ứng.

Giải thích những gì hệ thống gửi phải thiết lập thêm để hai dạng là một email multipart/alternative thật.

### Bài 15: Kế hoạch kiểm thử

Hãy lập ít nhất mười bước kiểm tra trước khi gửi cho người dùng thật: URL tuyệt đối, query escaping, tên link, redirect, đăng nhập, PDF, chặn ảnh, client di động, bàn phím, plain text, one-click header (nếu cần), đường đi tới trang xác nhận và sự an toàn với link scanner.

<details>
<summary>Gợi ý tự đối chiếu và đáp án</summary>

**Bài 1:** Dùng URL tuyệt đối:

```html
<a href="https://hoc.example.org/bai-hoc/101">
  Mở bài học 101
</a>
<a href="https://hoc.example.org/tai-lieu/huong-dan.pdf">
  Mở hướng dẫn học HTML (PDF)
</a>
<img src="https://static.example.org/images/logo.png"
     alt="Logo chương trình học HTML">
```

Chỉ dùng `base` không bảo đảm client email giữ hoặc áp dụng URL cơ sở như mong đợi.

**Bài 2:** “Đọc bài: Bảng dữ liệu HTML”; “Mở tài liệu thực hành bảng HTML (PDF)”; “Xem hướng dẫn hỗ trợ học tập”. Các tên vẫn rõ khi đứng riêng.

**Bài 3:**

```html
<a href="https://hoc.example.org/bai-hoc/101"
   style="display:inline-block;padding:12px 18px;
          background:#154a80;color:#fff;">
  Mở bài học 101
</a>
```

Khi CSS mất, phần tử anchor, URL tuyệt đối và chữ “Mở bài học 101” vẫn còn.

**Bài 4:** URL query mã hóa giá trị `HTML & CSS` thành `HTML+%26+CSS`:

```html
<a href="https://hoc.example.org/tim-kiem?q=HTML+%26+CSS&amp;lang=vi">
  Tìm bài học HTML và CSS
</a>
```

```text
https://hoc.example.org/tim-kiem?q=HTML+%26+CSS&lang=vi
```

`%26` là mã hóa **dấu & như dữ liệu query**; `&amp;` là escape **dấu & ngăn tham số trong HTML source**.

**Bài 5:** “Mở tài liệu hướng dẫn HTML (PDF)”. Nếu cần đăng nhập: “Đăng nhập để mở tài liệu hướng dẫn HTML (PDF)” hoặc thêm lời giải thích tương đương ở cạnh link; không hứa tải trực tiếp khi thực tế phải đăng nhập.

**Bài 6:**

```html
<p>
  <a href="mailto:hotro@example.org">
    Soạn email tới bộ phận hỗ trợ
  </a>.
  Hoặc
  <a href="https://hoc.example.org/tro-giup">
    mở trang trợ giúp
  </a>.
</p>
```

`mailto:` phụ thuộc mail handler của thiết bị và không tự gửi thư.

**Bài 7:**

```html
<a href="tel:+842812345678">
  Gọi hỗ trợ: +84 28 1234 5678
</a>
```

Số giả định phải được thay bằng số thật. Desktop có thể không có chương trình gọi được cấu hình; người nhận vẫn nên nhìn thấy số để chép hoặc gọi theo cách khác.

**Bài 8:** Nội dung thiết yếu cần ở HTML:

```html
<h1>Bài học HTML mới</h1>
<p>Học cách tạo liên kết có nghĩa và URL đúng.</p>
<img src="https://static.example.org/email/hero.png"
     width="560" height="280"
     alt="Minh họa về liên kết trong HTML">
<p>
  <a href="https://hoc.example.org/bai-hoc/101">
    Mở bài học mới
  </a>
</p>
```

Khi ảnh không tải, heading, mô tả và link vẫn đầy đủ.

**Bài 9:** Đây là tình huống chữ hiển thị một host nhưng `href` đi tới host khác. Sau khi xác nhận đích chính thức: hoặc sửa `href` về đúng host hiển thị, hoặc đổi nhãn thành “Mở cổng học tập trên portal.example.net” và giải thích lý do chuyển miền. Không tùy tiện hợp thức hóa một URL chưa kiểm tra.

**Bài 10:** Máy quét link có thể gửi GET trước người nhận. Dùng URL tới trang quản lý/xác nhận; server hiển thị ý nghĩa thao tác và yêu cầu xác nhận có kiểm tra quyền qua POST hoặc cơ chế chuyên biệt phù hợp, không xóa dữ liệu chỉ vì GET.

**Bài 11:** Link body là đường điều hướng/thao tác của người nhận, còn List-Unsubscribe/one-click là metadata và cơ chế server cho ứng dụng thư xử lý theo giao thức (ví dụ POST theo RFC 8058). GET tự hủy không an toàn trước máy quét URL; phải triển khai đúng quy định/chính sách có hiệu lực.

**Bài 12:** Ví dụ:

```text
Bài học mới: Liên kết HTML
https://hoc.example.org/bai-hoc/101

Tài liệu thực hành (PDF):
https://hoc.example.org/tai-lieu/html.pdf

Trợ giúp:
https://hoc.example.org/tro-giup
```

Văn bản thuần dùng URL thực, không sử dụng HTML entity `&amp;`.

**Bài 13:** Markup có URL tuyệt đối đúng cú pháp nhưng **đích chưa tồn tại** hoặc server định tuyến sai. Cần triển khai route/tài nguyên đúng hoặc sửa `href` tới trang hiện có. Không thay bằng `onclick` để che lỗi backend.

**Bài 14:** Có thể rút gọn từ mẫu ở phần 25, thay tên bài bằng “Biểu mẫu HTML” và dùng các URL `https://hoc.example.org/bai-hoc/bieu-mau`, `https://hoc.example.org/tai-lieu/bieu-mau.pdf`, `https://hoc.example.org/tro-giup`, `https://hoc.example.org/email/tuy-chon`. Bản plain text cần các đích đó ở dạng URL đầy đủ. Hệ thống gửi phải cấu hình phần MIME `text/plain` và `text/html` trong `multipart/alternative` phù hợp, không chỉ thêm thẻ `pre` trong HTML.

**Bài 15:** Kiểm tra source email/absolute URL; query encoding; chữ của từng link; URL cuối sau redirect; trang đích khi chưa login; MIME/khả năng truy cập tệp PDF; chặn ảnh; ít nhất webmail/desktop/mobile mục tiêu; keyboard và tên link; plain text; header hủy đăng ký nếu áp dụng; thao tác GET không gây hậu quả nguy hiểm; trang xác nhận dựa trên server; không lộ token/PII hoặc open redirect.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Links](https://html.spec.whatwg.org/multipage/links.html): ngữ nghĩa của hyperlink và cơ chế URL trong HTML.
- [WHATWG HTML Living Standard — The a element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element): thuộc tính `href` và nội dung anchor.
- [WHATWG URL Living Standard](https://url.spec.whatwg.org/): parsing, serialization và các quy tắc URL.
- [MDN — URL](https://developer.mozilla.org/en-US/docs/Web/API/URL): API xây và kiểm tra URL trong ứng dụng tạo email.
- [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): xử lý tham số truy vấn đúng cú pháp.
- [MDN — The a element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): liên kết tới website, email và số điện thoại.
- [MDN — The img element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): `src`, `alt` và hình ảnh trong HTML.
- [W3C WAI — Link Purpose](https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-context.html): hiểu mục đích của liên kết trong ngữ cảnh.
- [W3C WAI — Menus Tutorial](https://www.w3.org/WAI/tutorials/menus/): tổ chức liên kết điều hướng và menu dễ tiếp cận.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): văn bản thay thế cho ảnh thông tin/chức năng/trang trí.
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): cú pháp và tham chiếu URI.
- [RFC 6068 — The mailto URI Scheme](https://www.rfc-editor.org/rfc/rfc6068): cấu trúc và mã hóa `mailto:`.
- [RFC 8058 — Signaling One-Click Functionality for List Email Headers](https://www.rfc-editor.org/rfc/rfc8058): cơ chế one-click unsubscribe ở header và server.
- [RFC 2369 — The Use of URLs as Meta-Syntax for Core Mail List Commands](https://www.rfc-editor.org/rfc/rfc2369): List-Unsubscribe và các header danh sách thư.
- [RFC 2046 — Multipurpose Internet Mail Extensions Part Two: Media Types](https://www.rfc-editor.org/rfc/rfc2046): mô hình MIME multipart, bao gồm multipart/alternative.

## Ghi nhớ

- **Trong HTML email, liên kết tới trang/tệp web nên dùng URL HTTPS tuyệt đối**: gồm scheme, tên miền và đường dẫn đúng. Không dựa vào đường tương đối hoặc `<base>`.
- **Tên liên kết cần tự mô tả đích hoặc tác vụ**. “Mở bài học HTML”, “Tải tài liệu (PDF)” và “Quản lý tùy chọn email” rõ hơn “Bấm vào đây”.
- **CTA mở trang phải là `<a href>` thật**, có tên rõ và vẫn hoạt động khi CSS nút bị loại. Không dùng `onclick`/JavaScript như đường duy nhất.
- **URL query phải được encode trước rồi HTML escape**: trong thuộc tính `href` dùng `&amp;` cho dấu ngăn query; bản plain text dùng `&` thật.
- **`mailto:` và `tel:` có thể hữu ích nhưng phụ thuộc trình xử lý của thiết bị**; không bảo đảm tự gửi thư hoặc gọi điện.
- **Ảnh ngoài email cần URL tuyệt đối và alt**, nhưng có thể bị chặn; tiêu đề, thông tin thiết yếu và CTA vẫn phải là văn bản HTML.
- **Những đường dẫn sau click phải thực sự tồn tại**, có quyền truy cập phù hợp và nêu rõ điều kiện đăng nhập, định dạng tài nguyên hoặc bước xác nhận.
- **Tránh sự không khớp giữa chữ hiển thị và tên miền đích**, open redirect, dữ liệu nhạy cảm trong URL và hành động nguy hiểm chỉ bằng GET từ email.
- **Hủy đăng ký qua link body khác với one-click header**; hệ thống gửi và server cần triển khai đúng cơ chế, không chỉ thêm chữ vào HTML.
- **Cung cấp bản `text/plain` tương ứng và kiểm thử email trong những client mục tiêu**; một ảnh chụp đẹp trong trình duyệt không chứng minh người nhận có thể hoàn thành tác vụ.

Trong **WEB_HTML**, chất lượng một email không chỉ đo bằng việc màu sắc, nút hay hình minh họa có đẹp hay không. Một email tốt **cho người nhận biết họ sẽ đến đâu, làm gì và điều gì có thể xảy ra sau khi mở liên kết**. URL tuyệt đối, tên liên kết rõ ràng, HTML có ngữ nghĩa và đường đến tài nguyên thật giúp email tiếp tục hữu ích ngay cả khi hình ảnh bị chặn, CSS không như mong đợi hoặc môi trường đọc thư không chạy JavaScript.


