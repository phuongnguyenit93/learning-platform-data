# Thực hành xây dựng email thông báo và kiểm tra trên client mục tiêu với ảnh bị chặn, bàn phím và trình đọc màn hình

Một email thông báo về thay đổi lịch học có thể trông rất rõ trong trình duyệt: banner lớn, logo, nút xanh “Xem lịch mới” và các khối nội dung hai cột. Nhưng email không được đọc trong một môi trường thống nhất như trang web. Người nhận có thể mở email bằng Gmail trên web, Apple Mail trên iPhone, Outlook trên Windows, một ứng dụng di động hoặc một giao diện thư điện tử với công nghệ hỗ trợ. Mỗi client có thể áp dụng, sửa đổi hoặc bỏ qua một phần HTML/CSS, chặn ảnh từ xa và đưa người dùng qua nhiều lớp điều hướng trước khi đến nội dung thư.

Nếu chữ “Lịch học chuyển sang 19:00” chỉ nằm trong một ảnh banner, người tắt tải ảnh có thể mất thông tin quan trọng. Nếu link chỉ được vẽ như một nút không có văn bản dễ hiểu, người dùng bàn phím và trình đọc màn hình có thể không biết phải làm gì. Nếu bảng dùng để căn layout bị công nghệ hỗ trợ đọc như bảng dữ liệu, người nhận có thể phải nghe những thông báo hàng/cột không cần thiết.

**Mục tiêu thực hành:** xây dựng một email HTML thông báo mà người nhận vẫn **hiểu nội dung, nhận biết thông tin cần hành động và mở được liên kết chính** khi ảnh bị chặn, CSS hỗ trợ không đầy đủ hoặc họ tương tác bằng bàn phím và trình đọc màn hình.

Đây là bài thuộc chương **HTML email** trong học phần **WEB_HTML**: sử dụng HTML có cấu trúc và ngữ nghĩa, liên kết và nội dung đa phương tiện phù hợp, đồng thời hiểu việc ứng dụng khách tải tài nguyên, chuyển đổi DOM/giao diện và xử lý thất bại. HTML email khác trang web thông thường ở chỗ **môi trường hiển thị do ứng dụng email kiểm soát** và thường hạn chế mạnh JavaScript, biểu mẫu, CSS hiện đại hoặc nội dung bên ngoài.

> **Tiêu chuẩn thành công:** Người nhận phải đọc được “điều gì thay đổi”, “khi nào”, “cần làm gì” và “bấm vào đâu” mà **không cần tải ảnh, không cần chuột và không phụ thuộc vào việc client hiểu mọi quy tắc CSS**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt HTML email với một trang HTML thông thường về tải tài nguyên, CSS và hành vi tương tác.
2. Chuyển yêu cầu nghiệp vụ thành cấu trúc thông báo có tiêu đề, thông tin thay đổi, lời nhắc và đường hành động.
3. Viết một **email HTML đơn cột** có nội dung chữ hoàn chỉnh và giao diện đọc được khi ảnh bị chặn.
4. Dùng bảng `role="presentation"` cho layout khi cần tương thích client, không làm mất ngữ nghĩa các bảng dữ liệu thật.
5. Phối hợp thuộc tính HTML email truyền thống và inline CSS theo nguyên tắc hỗ trợ của client mục tiêu.
6. Tạo CTA bằng link `a href` có nhãn mô tả, không phụ thuộc background image, JavaScript hoặc form.
7. Phân biệt ảnh mang thông tin, logo, icon và ảnh trang trí; chọn `alt`, kích thước và bản chữ tương ứng.
8. Cung cấp **bản plain text** trong email multipart/alternative để người dùng có thêm đường đọc phù hợp.
9. Thiết kế subject và preheader rõ ràng, không dùng lời hù dọa hay nội dung gây hiểu lầm.
10. Kiểm tra thư với **remote images disabled** và chú ý các client hiển thị alt khác nhau.
11. Kiểm tra thao tác bàn phím: thứ tự Tab, focus, Enter, liên kết và khả năng đọc mà không hover.
12. Thử trình đọc màn hình với tổ hợp ứng dụng thực tế như NVDA, VoiceOver hoặc TalkBack.
13. Phân biệt vấn đề accessibility của nội dung email với giao diện bao quanh do email client cung cấp.
14. Xác định ma trận client cần hỗ trợ dựa trên người nhận, không giả định “đã thử trên Chrome” là đủ.
15. Đánh giá khả năng đọc khi Dark Mode, high contrast, viewport nhỏ và phóng to.
16. Chẩn đoán lỗi ảnh/CSS/link khi thư được email client chỉnh sửa, proxy, chặn hoặc tải từ cache.
17. Ghi biên bản kiểm thử có **bước tái hiện, kết quả thực tế, kết quả mong đợi và mức nghiêm trọng**.
18. Hoàn thành các bài tập thực hành, tự đối chiếu đáp án và checklist trước khi gửi.

## 2. Bài toán thực hành và phạm vi

Giả sử hệ thống học tập gửi email tới một người đã đăng ký khóa **HTML căn bản**. Hệ thống cần thông báo:

- Buổi học dự kiến được chuyển từ **18:00 sang 19:00** ngày **15/01/2027**.
- Thời gian tính theo **UTC+07:00**.
- Người học có thể xem lịch chi tiết trong tài khoản học tập.
- Nếu không mở được nút, người học vẫn có một **liên kết bằng chữ**.
- Nội dung không được yêu cầu trả lời email bằng mật khẩu, OTP hoặc mã đăng nhập.

Đây là **dữ liệu giả định dành cho bài học**, không phải lịch học thực tế của một tổ chức.

### 2.1. Những gì email cần truyền đạt

| Câu hỏi của người nhận | Thông tin phải có bằng chữ |
| --- | --- |
| Có chuyện gì? | Lịch học HTML căn bản được điều chỉnh |
| Trước đây là khi nào? | 18:00 ngày 15/01/2027 |
| Lịch mới là khi nào? | 19:00 ngày 15/01/2027 |
| Múi giờ nào? | UTC+07:00 |
| Cần làm gì? | Xem lịch học mới trong hệ thống |
| Đi đâu để xem? | Link HTTPS có tên rõ |
| Không tải ảnh thì sao? | Thông báo đầy đủ vẫn đọc được |
| Không dùng chuột thì sao? | Tab đến link và nhấn Enter |
| Trình đọc màn hình đọc thế nào? | Heading, đoạn văn, link có tên rõ; không bị lạm dụng bảng layout |

### 2.2. Sản phẩm thực hành cần có

1. Một **HTML email** với thông tin quan trọng nằm trong HTML text.
2. Một **plain-text body** mang cùng dữ kiện và liên kết.
3. Một **ma trận client mục tiêu** có điều kiện kiểm thử.
4. Ghi nhận ba nhánh bắt buộc: **ảnh bị chặn**, **bàn phím**, **trình đọc màn hình**.
5. Bảng kết quả Pass/Fail và danh sách vấn đề cần sửa.
6. Bản sửa cuối cùng sau kiểm tra thực tế.

### 2.3. Những gì nằm ngoài bài

Bài không triển khai máy chủ gửi email, cơ chế xác thực SMTP, chiến dịch marketing, quản lý unsubscribe hay phân tích mở thư. Các khái niệm đó chỉ được nhắc ở nơi ảnh hưởng tới khả năng đọc, liên kết, quyền riêng tư hoặc tính chính xác của thông báo. Không dùng HTML email để chứa form đăng nhập hoặc thu mật khẩu.

## 3. HTML email không phải trang web thu nhỏ

Một trang web thường được mở trong trình duyệt, nơi bạn kiểm soát tài liệu và phần lớn chuỗi tài nguyên. Email HTML được **nhúng trong giao diện của ứng dụng nhận thư**. Client có thể:

- Lọc, sửa hoặc loại bỏ các phần tử/thuộc tính không an toàn.
- Không thực thi JavaScript.
- Bỏ qua một phần CSS selector hoặc layout.
- Dùng engine render khác với trình duyệt bạn dùng kiểm tra ban đầu.
- Chặn hoặc proxy ảnh từ xa.
- Tự đổi màu theo dark mode.
- Thay cách hiển thị link, kích thước chữ và khoảng cách.
- Rút gọn hoặc thay đổi DOM vì lý do bảo mật.
- Thay đổi cách công nghệ hỗ trợ đọc các bảng và link.

### 3.1. Quy tắc chọn công nghệ

**Nên ưu tiên:**

- Nội dung chữ thật.
- `h1`/`h2` ở những nơi client giữ ngữ nghĩa hợp lý.
- `p`, danh sách ngắn và `a href`.
- Bảng layout đơn giản với `role="presentation"` khi client mục tiêu cần.
- Inline CSS tối thiểu cho kiểu dáng quan trọng.
- Font hệ thống dự phòng.
- Kích thước linh hoạt/đơn cột khi có thể.
- `alt` chính xác và chữ tương đương ngoài ảnh.

**Không nên phụ thuộc:**

- JavaScript hoặc onClick.
- Form tương tác nhúng trong email.
- Tải stylesheet bên ngoài như điều kiện hiển thị.
- CSS animation hoặc hover để mở nội dung.
- Background image là nơi duy nhất chứa thông tin.
- Web font là nơi duy nhất cung cấp icon hoặc ký tự.
- CSS Grid/Flex phức tạp khi chưa có bằng chứng hỗ trợ trên target client.
- Các điều khiển custom không có hành vi native.

### 3.2. Tính tương thích là một ma trận, không phải nhãn “HTML5”

Một client có thể hỗ trợ `max-width` nhưng xử lý `margin:auto` khác client khác; có thể hỗ trợ một số media queries nhưng bỏ qua selector khác. Không nên khẳng định một thuộc tính “dùng được trên tất cả Gmail/Outlook/Apple Mail” nếu chưa kiểm tra **phiên bản và nền tảng cụ thể**.

### 3.3. Tính chịu lỗi phải có từ nội dung

Một email “đẹp” nhưng chỉ gồm một ảnh lớn chứa văn bản sẽ mất phần lớn ý nghĩa khi ảnh bị chặn. Không có lượng CSS responsive nào có thể sửa việc **thông tin gốc chưa hề nằm trong text**.

## 4. Nguyên tắc thiết kế từ nội dung tới giao diện

Bắt đầu bằng phiên bản chữ thuần, chưa nghĩ tới màu và banner:

> Lịch học HTML căn bản thay đổi. Buổi ngày 15/01/2027 chuyển từ 18:00 sang 19:00 (UTC+07:00). Hãy mở trang lịch học trong tài khoản để kiểm tra chi tiết.

Từ đó chia thành:

1. **Tiêu đề thông báo:** lịch học đã thay đổi.
2. **Dữ kiện chính:** ngày, giờ cũ, giờ mới, múi giờ.
3. **Hành động:** xem lịch chi tiết.
4. **Đường thay thế:** link bằng chữ nếu nút không hiển thị như dự kiến.
5. **Ngữ cảnh:** thông báo dành cho người học đã đăng ký.
6. **Hỗ trợ:** đường dẫn tới trung tâm hỗ trợ, khi có.

### 4.1. Nội dung quan trọng không được “đặt vào banner”

Sai về kiến trúc:

```html
<img
  src="https://assets.example.org/mail/new-schedule.png"
  alt="Lịch học đã thay đổi">
```

Nếu ảnh chứa thông tin **18:00 → 19:00**, alt chỉ nói lịch thay đổi nhưng không truyền chính xác giờ. Người không nhìn ảnh hoặc ảnh bị chặn không có dữ kiện.

Tốt hơn:

```html
<h1>Lịch học HTML căn bản đã được điều chỉnh</h1>

<p>
  Buổi học ngày <strong>15/01/2027</strong>
  chuyển từ <strong>18:00</strong>
  sang <strong>19:00</strong>
  (UTC+07:00).
</p>
```

Ảnh có thể được thêm như trang trí, không phải nguồn thông tin duy nhất.

### 4.2. Đơn cột làm nền

Một layout đơn cột thường dễ đọc hơn trên mobile và ít phụ thuộc CSS layout nâng cao. Với email thông báo ngắn, không cần tạo các card hai cột chỉ để đạt vẻ giống dashboard.

### 4.3. Mỗi link phải có mục tiêu rõ

Chưa tốt:

```html
<a href="https://learn.example.org/schedule">Bấm vào đây</a>
```

Tốt hơn:

```html
<a href="https://learn.example.org/schedule">
  Xem lịch học mới
</a>
```

Người dùng trình đọc màn hình có thể duyệt danh sách liên kết ngoài ngữ cảnh. Tên link “Xem lịch học mới” vẫn truyền đạt mục đích.

## 5. Subject, sender và preview text là phần của trải nghiệm

Không phải mọi dữ kiện đều nằm trong HTML body. Trước khi mở thư, người nhận thường thấy:

- Tên người gửi (From).
- Chủ đề (Subject).
- Một đoạn xem trước (preview/snippet) do client chọn hoặc hệ thống gửi cung cấp.
- Thời điểm thư đến.

### 5.1. Một chủ đề thông báo phù hợp

```text
[Lịch học] HTML căn bản chuyển sang 19:00 ngày 15/01/2027
```

Chủ đề nên nói **điều gì thay đổi**, thay vì chỉ “Thông báo quan trọng!!!”.

### 5.2. Một đoạn preview hữu ích

```text
Giờ bắt đầu thay đổi từ 18:00 sang 19:00 (UTC+07:00).
```

Preview có thể được suy từ body hoặc từ một vùng preheader được thiết kế. Nhưng các client có thể cắt ngắn, bỏ qua hoặc hiển thị nội dung ẩn theo cách khác.

### 5.3. Preheader ẩn cần kiểm thử accessibility

Một số mẫu email thêm `div` hoặc `span` ẩn bằng nhiều quy tắc CSS để điều khiển inbox preview. Điều đó có thể mang lại trải nghiệm tốt, nhưng:

- Client có thể bỏ một vài quy tắc ẩn và làm dòng preview lộ ra trong body.
- Screen reader có thể đọc lặp nội dung nếu cách ẩn không khớp.
- Nếu nội dung preview là dữ kiện bắt buộc nhưng body không có, người nhận sẽ thiếu thông tin.

**Trong mẫu chính của bài**, body bắt đầu ngay bằng nội dung thật. Có thể triển khai preheader riêng khi đã kiểm tra trên client mục tiêu, không coi một đoạn “ẩn bằng CSS” là cách duy nhất truyền thông điệp.

### 5.4. Đừng tạo cảm giác phishing

Không dùng chủ đề gây hoảng sợ, giả danh hệ thống bảo mật hoặc ép người dùng nhập mật khẩu qua một link lạ. Email thông báo nên dẫn về domain chính thức và cho phép người nhận mở ứng dụng bằng cách tự truy cập nếu họ không tin link.

## 6. HTML email có thể gửi kèm plain text

Một email có thể được đóng gói theo MIME `multipart/alternative` với hai phần thể hiện cùng thông tin:

- `text/plain; charset=UTF-8`.
- `text/html; charset=UTF-8`.

Ứng dụng gửi thư tạo MIME, boundary, headers và cơ chế gửi; đó không phải những thành phần nhúng vào `<body>` của HTML.

### 6.1. Bản plain text của tình huống

```text
LỊCH HỌC HTML CĂN BẢN ĐÃ ĐƯỢC ĐIỀU CHỈNH

Buổi học ngày 15/01/2027 đổi từ 18:00 sang 19:00
(múi giờ UTC+07:00).

Xem lịch học mới:
https://learn.example.org/lich-hoc

Nếu cần hỗ trợ:
https://learn.example.org/tro-giup

Đây là thông báo cho người học đã đăng ký khóa HTML căn bản.
Không trả lời email này bằng mật khẩu hoặc mã xác thực.
```

### 6.2. Vì sao plain text quan trọng?

- Phục vụ client hoặc cài đặt ưu tiên thư dạng văn bản.
- Giữ thông tin khi phần HTML không được hiển thị như mong đợi.
- Dễ đọc lại/copy link.
- Không phụ thuộc ảnh, màu hoặc bảng layout.

Không nên dùng plain-text part như cái cớ để bỏ accessibility của HTML part. Hai phiên bản đều cần đủ dữ kiện và đường hành động.

### 6.3. Hai phần phải nhất quán

Nếu HTML ghi 19:00 nhưng plain text ghi 18:30, đó là lỗi nghiệp vụ nghiêm trọng. Nên tạo cả hai từ **cùng bộ dữ liệu đã được kiểm tra**, không nhập lại thủ công những dữ kiện dễ sai.

### 6.4. MIME body không phải file HTML chạy độc lập

Mở một file `email.html` trong Chrome giúp xem markup, nhưng **không mô phỏng đầy đủ** việc ứng dụng thư lọc HTML, proxy ảnh, chọn MIME part và xử lý liên kết. Phải gửi qua môi trường thử tới client thật hoặc công cụ preview có cơ sở thích hợp.

## 7. Bảng dùng để căn layout, không phải bảng dữ liệu

Trong một số email client, layout bằng bảng vẫn là phương án thực dụng để đạt khả năng hiển thị tương đối nhất quán.

### 7.1. Dùng `role="presentation"` cho bảng chỉ để bố trí

```html
<table
  role="presentation"
  border="0"
  cellpadding="0"
  cellspacing="0"
  width="100%">
  <tr>
    <td align="center">
      <p>Nội dung thông báo</p>
    </td>
  </tr>
</table>
```

`role="presentation"`/`role="none"` được dùng để yêu cầu công nghệ hỗ trợ không diễn giải bảng layout như bảng dữ liệu, **khi thuộc tính được client giữ lại và hỗ trợ**. Không có bảo đảm mọi email client giữ mọi thuộc tính ARIA.

### 7.2. Bảng dữ liệu thật không được xóa ngữ nghĩa

Nếu có bảng so sánh lịch:

```html
<table>
  <caption>Thời gian buổi học ngày 15/01/2027</caption>
  <thead>
    <tr>
      <th scope="col">Trạng thái</th>
      <th scope="col">Giờ</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Lịch trước</th>
      <td>18:00</td>
    </tr>
    <tr>
      <th scope="row">Lịch mới</th>
      <td>19:00</td>
    </tr>
  </tbody>
</table>
```

Đây là **bảng dữ liệu**; không thêm `role="presentation"` vì sẽ làm mất mối quan hệ hàng/cột được công nghệ hỗ trợ diễn giải.

### 7.3. Với hai thời điểm, đoạn văn thường đơn giản hơn bảng

```html
<p>
  <strong>Giờ cũ:</strong> 18:00.
  <strong>Giờ mới:</strong> 19:00.
  Ngày 15/01/2027, UTC+07:00.
</p>
```

Email thông báo ngắn không cần bảng dữ liệu chỉ để trình bày hai giá trị. Ưu tiên cấu trúc ít tạo tiếng ồn nhất khi đọc bằng trình đọc màn hình.

### 7.4. Bảng layout lồng nhiều tầng cần tiết chế

Mỗi bảng lồng thêm có thể làm source khó bảo trì, dễ sai kích thước trên mobile và tạo nội dung không cần thiết khi client bỏ `role="presentation"`. Chỉ dùng ở những nơi có bằng chứng tương thích và mục đích rõ ràng.

## 8. Kiểu dáng email: inline CSS, fallback và nguyên tắc màu

Một số email client hỗ trợ `style` trong `head`, một số có giới hạn với selector/media query và một số có hành vi không nhất quán. Cách bền vững thường là **đặt phần CSS cần thiết nhất trực tiếp trên phần tử**.

### 8.1. Ví dụ chữ và nền

```html
<td
  bgcolor="#ffffff"
  style="background-color:#ffffff; color:#1b2733;
         font-family:Arial,Helvetica,sans-serif;
         font-size:16px; line-height:24px;">
  Nội dung thông báo
</td>
```

`bgcolor` là thuộc tính trình bày cũ nhưng đôi khi vẫn hữu ích cho email client legacy; đây **không phải mẫu khuyến khích dùng cho web hiện đại**. Chỉ dùng khi ma trận email client mục tiêu cho thấy giá trị và kiểm thử thực tế xác nhận.

### 8.2. Cặp màu không nên tách rời

Nếu CSS chữ trắng được áp dụng còn nền xanh bị client đổi thành trắng, CTA có thể khó đọc. Nên đặt cặp màu chữ/nền trên cùng phần tử khi phù hợp và thử dark mode.

### 8.3. Font stack

```html
<p
  style="font-family:Arial,Helvetica,sans-serif;
         font-size:16px; line-height:24px;">
  Lịch học đã được điều chỉnh.
</p>
```

Không dựa vào web font thương hiệu để người nhận đọc tiếng Việt có dấu; Arial, system font và những lựa chọn khác cần được kiểm tra trên thiết bị mục tiêu.

### 8.4. Đừng tạo nội dung quan trọng bằng `::before`

Nếu chữ “Giờ mới” chỉ được chèn bởi CSS pseudo-element, client bỏ CSS có thể khiến người dùng chỉ thấy “19:00” không có ngữ cảnh.

Tốt hơn:

```html
<p>
  <strong>Giờ mới:</strong> 19:00 (UTC+07:00).
</p>
```

### 8.5. CSS responsive là tăng cường, không phải điều kiện sinh tồn

Một media query tối ưu padding/font khi màn hình nhỏ là hữu ích, nhưng nội dung và CTA phải hoạt động **khi client bỏ qua toàn bộ media query**.

## 9. CTA trong email phải là một liên kết thực

Trong email, hành động “Xem lịch học mới” phải đưa người nhận tới website/app bằng một `a href` thực. Đừng dùng:

```html
<button onclick="openSchedule()">Xem lịch mới</button>
```

JavaScript thường bị loại bỏ hoặc không được thực thi; button không tự điều hướng.

### 9.1. Mẫu link dạng nút có ý nghĩa

```html
<a
  href="https://learn.example.org/lich-hoc"
  style="display:inline-block;
         background-color:#124b93;
         color:#ffffff;
         border:2px solid #124b93;
         padding:12px 20px;
         font-family:Arial,Helvetica,sans-serif;
         font-size:16px;
         font-weight:bold;
         line-height:22px;
         text-decoration:none;">
  Xem lịch học mới
</a>
```

Nếu một client không vẽ được mọi tính năng nút, **link vẫn có URL và tên rõ**. Kích thước vùng click/padding trong một số bản Outlook desktop dùng engine Word có thể khác browser; đừng hứa toàn bộ diện tích nút click được nếu chưa thử.

### 9.2. Link dự phòng bằng chữ

```html
<p>
  Nếu nút không hiển thị như mong đợi, bạn có thể
  <a href="https://learn.example.org/lich-hoc">
    mở lịch học tại đây
  </a>.
</p>
```

Link này giúp người đọc có thêm cách mở đích khi nút bị biến dạng. Một link dự phòng **cũng phải cùng đích** với CTA để tránh gây nhầm lẫn.

### 9.3. Tên link phải hiểu khi đọc riêng

Không tốt:

```html
<a href="https://learn.example.org/lich-hoc">Bấm vào đây</a>
```

Tốt:

```html
<a href="https://learn.example.org/lich-hoc">
  Xem lịch học HTML căn bản
</a>
```

### 9.4. Không đặt mật khẩu hoặc token nhạy cảm trong URL thông thường

Một đường link email có thể được chuyển tiếp, quét bởi hệ thống bảo vệ liên kết và ghi vào log. Nếu cần token dùng một lần, thiết kế security riêng với giới hạn thời gian/quyền và xử lý tự động quét link; bài học minh họa bằng URL chung, không chèn bí mật.

### 9.5. Không nhờ người nhận thực hiện thao tác bảo mật qua email

Không đưa form nhập password/OTP trong body và không yêu cầu gửi lại mã xác thực. Hãy dẫn tới kênh chính thức được xác định rõ nếu có thao tác cần xác thực.

## 10. Ảnh trong email: khi bị chặn có thể không thấy cả `alt`

Email clients có chính sách tải ảnh từ xa đa dạng. Khi ảnh bị chặn:

- Vùng ảnh có thể thành khoảng trống.
- Có client hiển thị alt; có client thể hiện khác.
- Kích thước ảnh có thể vẫn chiếm chỗ hoặc bị co.
- Link nằm **bên trong ảnh** có thể khó nhận ra khi không có hình.
- Ảnh từ xa có thể được tải qua proxy/cache; không thể suy trực tiếp hành vi riêng tư từ một test duy nhất.

### 10.1. Ảnh trang trí: alt rỗng

```html
<img
  src="https://assets.example.org/mail/decoration.png"
  width="520"
  height="80"
  alt=""
  style="display:block; width:100%;
         max-width:520px; height:auto; border:0;">
```

Nếu hình chỉ trang trí, `alt=""` giúp tránh công bố nội dung thừa trên screen reader.

### 10.2. Logo có chữ thương hiệu bên cạnh

```html
<p>
  <img
    src="https://assets.example.org/mail/brand-mark.png"
    width="32"
    height="32"
    alt=""
    style="vertical-align:middle; border:0;">
  <strong>Học phần HTML</strong>
</p>
```

Brand text có trong HTML nên mất logo vẫn hiểu ai gửi. Nếu logo **là thành phần duy nhất có tên thương hiệu**, alt cần nêu tên phù hợp, nhưng nhiều client có thể không hiện alt khi ảnh bị chặn; vì vậy chữ thật vẫn bền hơn.

### 10.3. Ảnh thông tin có alt chính xác

```html
<img
  src="https://assets.example.org/mail/schedule-chart.png"
  alt="Lịch học mới bắt đầu lúc 19:00 ngày 15/01/2027,
       thay cho 18:00 trước đây."
  width="520"
  height="180">
```

Alt có ý nghĩa hơn “Banner lịch học”. Nhưng nếu đây là dữ kiện cốt lõi, **vẫn viết bằng HTML text** ngay gần hình.

### 10.4. Tránh ảnh nền là nguồn nội dung

Nếu toàn bộ thông báo được vẽ trong một background image hoặc VML background, người chặn ảnh không có gì để đọc. Background chỉ nên hỗ trợ trình bày; thông điệp cần có trong HTML.

### 10.5. Tránh chỉ một ảnh dài chứa toàn bộ email

Mẫu “image-only email” thất bại với images-off, screen reader, chế độ phóng to và các client giới hạn ảnh. Nó cũng làm text khó tìm/copy. Chọn HTML text làm nội dung chính.

## 11. Mẫu HTML email hoàn chỉnh cho thông báo thay đổi lịch học

Mẫu dưới đây được thiết kế để **chạy qua email client**, không phải để tận dụng JavaScript của trang web. Những điểm chính:

- Nội dung thông báo nằm trong `h1`, `p` và văn bản thực.
- Bảng ngoài chỉ phục vụ layout; có `role="presentation"`.
- Các thông tin quan trọng không nằm riêng trong ảnh.
- Nút CTA là `a href`; có thêm link bằng chữ.
- Nền/chữ có màu inline và thuộc tính trình bày phù hợp khi cần.
- Font có dự phòng.
- Một ảnh nhỏ mang tính trang trí được cho phép chặn mà không mất nghĩa.
- Không có script, form, video, tài nguyên CSS bên ngoài hoặc UI điều khiển bằng hover.

Các tên miền `learn.example.org` và `assets.example.org` là địa chỉ **minh họa**, cần thay bằng domain HTTPS do tổ chức kiểm soát trước khi thử gửi.

### 11.1. Toàn bộ HTML

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1">
  <title>Thông báo điều chỉnh lịch học HTML căn bản</title>
</head>

<body
  bgcolor="#f3f6f9"
  style="margin:0; padding:0; background-color:#f3f6f9;">

  <table
    role="presentation"
    border="0"
    cellpadding="0"
    cellspacing="0"
    width="100%"
    bgcolor="#f3f6f9"
    style="border-collapse:collapse;
           width:100%;
           background-color:#f3f6f9;">
    <tr>
      <td
        align="center"
        style="padding:20px 12px;">

        <!-- Bảng dùng để căn nội dung email, không chứa dữ liệu dạng bảng. -->
        <table
          role="presentation"
          border="0"
          cellpadding="0"
          cellspacing="0"
          width="600"
          bgcolor="#ffffff"
          style="border-collapse:collapse;
                 width:100%;
                 max-width:600px;
                 background-color:#ffffff;">
          <tr>
            <td
              align="left"
              bgcolor="#ffffff"
              style="padding:28px 24px 12px;
                     background-color:#ffffff;
                     color:#1b2733;
                     font-family:Arial,Helvetica,sans-serif;
                     font-size:16px;
                     line-height:24px;">

              <!-- Ảnh chỉ trang trí. Không phụ thuộc nó để nhận biết thương hiệu. -->
              <img
                src="https://assets.example.org/mail/decorative-line.png"
                width="160"
                height="18"
                alt=""
                style="display:block;
                       border:0;
                       width:160px;
                       height:18px;">

              <p
                style="margin:16px 0 0;
                       font-family:Arial,Helvetica,sans-serif;
                       font-size:16px;
                       line-height:24px;
                       color:#1b2733;">
                <strong>Học phần HTML</strong>
              </p>

              <h1
                style="margin:20px 0 14px;
                       font-family:Arial,Helvetica,sans-serif;
                       font-size:26px;
                       line-height:34px;
                       color:#1b2733;">
                Lịch học HTML căn bản đã được điều chỉnh
              </h1>

              <p
                style="margin:0 0 16px;
                       font-family:Arial,Helvetica,sans-serif;
                       font-size:16px;
                       line-height:25px;
                       color:#1b2733;">
                Xin chào,
              </p>

              <p
                style="margin:0 0 18px;
                       font-family:Arial,Helvetica,sans-serif;
                       font-size:16px;
                       line-height:25px;
                       color:#1b2733;">
                Buổi học ngày
                <strong>15/01/2027</strong>
                được chuyển từ
                <strong>18:00</strong>
                sang
                <strong>19:00</strong>
                (múi giờ <strong>UTC+07:00</strong>).
              </p>

              <p
                style="margin:0 0 20px;
                       font-family:Arial,Helvetica,sans-serif;
                       font-size:16px;
                       line-height:25px;
                       color:#1b2733;">
                Vui lòng kiểm tra lịch mới trong tài khoản
                học tập trước khi tham gia buổi học.
              </p>

              <!-- CTA là một link có văn bản thật, không phải JavaScript button. -->
              <table
                role="presentation"
                border="0"
                cellpadding="0"
                cellspacing="0">
                <tr>
                  <td
                    align="center"
                    bgcolor="#124b93"
                    style="background-color:#124b93;
                           border:2px solid #124b93;">

                    <a
                      href="https://learn.example.org/lich-hoc"
                      style="display:inline-block;
                             padding:13px 20px;
                             color:#ffffff;
                             background-color:#124b93;
                             font-family:Arial,Helvetica,sans-serif;
                             font-size:16px;
                             font-weight:bold;
                             line-height:24px;
                             text-decoration:none;">
                      Xem lịch học mới
                    </a>
                  </td>
                </tr>
              </table>

              <p
                style="margin:20px 0 8px;
                       font-family:Arial,Helvetica,sans-serif;
                       font-size:15px;
                       line-height:23px;
                       color:#1b2733;">
                Nếu nút hiển thị không đúng, hãy dùng
                <a
                  href="https://learn.example.org/lich-hoc"
                  style="color:#124b93;
                         text-decoration:underline;">
                  liên kết xem lịch học
                </a>.
              </p>

              <p
                style="margin:0 0 24px;
                       font-family:Arial,Helvetica,sans-serif;
                       font-size:14px;
                       line-height:22px;
                       color:#1b2733;">
                Địa chỉ trang:
                <a
                  href="https://learn.example.org/lich-hoc"
                  style="color:#124b93;
                         text-decoration:underline;
                         overflow-wrap:anywhere;">
                  https://learn.example.org/lich-hoc
                </a>
              </p>

              <p
                style="margin:0 0 16px;
                       font-family:Arial,Helvetica,sans-serif;
                       font-size:15px;
                       line-height:24px;
                       color:#1b2733;">
                Bạn cần hỗ trợ?
                <a
                  href="https://learn.example.org/tro-giup"
                  style="color:#124b93;
                         text-decoration:underline;">
                  Mở trung tâm trợ giúp
                </a>.
              </p>
            </td>
          </tr>

          <tr>
            <td
              bgcolor="#edf2f7"
              style="padding:18px 24px 24px;
                     background-color:#edf2f7;
                     color:#263645;
                     font-family:Arial,Helvetica,sans-serif;
                     font-size:13px;
                     line-height:21px;">

              <p style="margin:0 0 8px;">
                Đây là thông báo gửi tới người học
                đã đăng ký khóa HTML căn bản.
              </p>

              <p style="margin:0;">
                Không gửi mật khẩu hoặc mã xác thực
                qua email khi yêu cầu hỗ trợ.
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

### 11.2. Vì sao mẫu này không khóa nội dung sau ảnh?

Ảnh `decorative-line.png` chỉ là một đường trang trí; nó có `alt=""`. Toàn bộ các dữ kiện quan trọng—ngày, giờ, múi giờ, hành động và trang trợ giúp—được viết bằng **văn bản HTML**. Khi ảnh bị chặn, người nhận vẫn có thể đọc thư.

### 11.3. Vì sao không dùng một ảnh banner chứa lịch mới?

Nếu banner chỉ hiển thị khi remote images được cho phép, người tắt ảnh sẽ không biết buổi học chuyển giờ nào. Ngay cả khi alt có mô tả, một số email client có thể **không hiện alt theo cách bạn dự đoán**. Chữ trong `p` là phương án độc lập.

### 11.4. Vì sao CTA đặt trong bảng nhỏ?

Một số email client legacy không render padding/border của link giống trình duyệt hiện đại. Bảng ngoài và ô `td` có nền giúp bố cục CTA ổn định hơn. Tuy vậy, clickable area và kích thước của nút **vẫn phải thử trên Outlook desktop dùng Word rendering engine và các client mục tiêu**, không được tuyên bố bulletproof tuyệt đối.

### 11.5. Vì sao có ba đường cùng đến lịch học?

CTA, link dự phòng và URL hiển thị đều dẫn tới cùng một đích. Đây là lựa chọn cố ý trong **bài kiểm thử resilience**. Trong sản phẩm, ba link có thể gây lặp khi screen reader duyệt danh sách link. Có thể rút thành CTA cộng một link dự phòng rõ ràng sau khi kiểm thử; điểm bắt buộc là **ít nhất một đường đọc được và thao tác được**.

### 11.6. `width="600"` và `max-width` có hoạt động ở mọi client?

Không thể cam kết. Một số email client áp dụng `max-width`, một số phiên bản Outlook desktop cổ điển có giới hạn. Mẫu dùng bảng đơn cột và `width:100%;max-width:600px` để làm nền linh hoạt, nhưng phải kiểm tra **màn hình hẹp và Outlook thực**. Khi có lỗi, dùng kỹ thuật “hybrid/fluid” hoặc conditional markup phù hợp với client đã xác nhận, không bổ sung workaround không có bằng chứng.

### 11.7. HTML email không phải HTML5 web-app

Trong email mẫu không có script, form, thao tác yêu cầu fetch, cookie hoặc client-side router. Nếu người nhận cần thay đổi lịch hoặc xác nhận tham dự, CTA phải mở **website có server xử lý** và hỗ trợ riêng việc điều hướng/xác thực.

### 11.8. Email mẫu không thay toàn bộ hạ tầng gửi thư

Ứng dụng gửi cần tạo MIME, headers, mã hóa phù hợp, kiểm tra domain/links, quyền gửi, SPF/DKIM/DMARC và xử lý bounce theo chính sách. Đây là các phần việc riêng của hệ thống gửi email, không được tạo bằng cách thêm vài `meta` trong HTML.

## 12. Mẫu bản plain text khớp với HTML

Có thể dùng body text sau làm phần `text/plain`:

```text
LỊCH HỌC HTML CĂN BẢN ĐÃ ĐƯỢC ĐIỀU CHỈNH

Xin chào,

Buổi học ngày 15/01/2027 đã được điều chỉnh:
- Giờ cũ: 18:00
- Giờ mới: 19:00
- Múi giờ: UTC+07:00

Vui lòng kiểm tra lịch mới trong tài khoản học tập
trước khi tham gia buổi học.

Xem lịch học mới:
https://learn.example.org/lich-hoc

Cần hỗ trợ:
https://learn.example.org/tro-giup

Đây là thông báo gửi tới người học đã đăng ký
khóa HTML căn bản.

Không gửi mật khẩu hoặc mã xác thực qua email
khi yêu cầu hỗ trợ.
```

### 12.1. Kiểm tra đối chiếu hai phần

| Dữ kiện | HTML | Plain text | Kết quả mong đợi |
| --- | --- | --- | --- |
| Tên khóa | HTML căn bản | HTML căn bản | Khớp |
| Ngày | 15/01/2027 | 15/01/2027 | Khớp |
| Giờ cũ | 18:00 | 18:00 | Khớp |
| Giờ mới | 19:00 | 19:00 | Khớp |
| Múi giờ | UTC+07:00 | UTC+07:00 | Khớp |
| Trang lịch | /lich-hoc | /lich-hoc | Cùng URL đầy đủ |
| Trang hỗ trợ | /tro-giup | /tro-giup | Cùng URL đầy đủ |

### 12.2. Không dùng multipart/alternative sai nghĩa

Hai part là hai cách biểu diễn **cùng một thông điệp**, không phải nơi chứa các nội dung mâu thuẫn hoặc phần HTML có nhiều thông tin hơn hẳn. Nếu có thay đổi dữ liệu trước khi gửi, tạo cả hai part từ cùng nguồn.

### 12.3. Kiểm tra UTF-8

Nếu chữ “điều chỉnh” trở thành “Ä‘iá»u chá»‰nh” ở một client, kiểm tra khai báo charset và quá trình MIME transfer encoding, không chỉ `meta charset` bên trong HTML.

### 12.4. Plain text cũng cần link đáng tin

Một URL bị rút gọn hoặc domain lạ làm người nhận khó đánh giá độ tin cậy. Trong bài thực hành, dùng HTTPS domain do tổ chức quản lý, không giả mạo hoặc giấu đích quan trọng bằng chữ khác.

## 13. Kiểm tra email khi ảnh bị chặn

Đây là kiểm thử bắt buộc đầu tiên. Không chỉ đơn giản tắt ảnh trong trình duyệt: **cấu hình ảnh của email client** có thể khác cơ chế của browser.

### 13.1. Quy trình chung

1. Gửi email thử tới hộp thư có thể kiểm soát, không dùng dữ liệu học viên thật.
2. Mở thư bằng **client mục tiêu**.
3. Đặt tùy chọn **không tự động tải remote images** hoặc chặn domain ảnh thử.
4. Đóng và mở lại thư khi cần để tránh ảnh đã được cache.
5. Xác nhận thật sự ảnh `decorative-line.png` bị chặn, không chỉ bật một thiết lập mà ảnh vẫn tải từ cache.
6. Đọc từ đầu tới cuối **không bấm “Hiển thị ảnh”**.
7. Đánh dấu những dữ kiện còn thấy: tên khóa, ngày, giờ cũ, giờ mới, múi giờ, CTA, link hỗ trợ.
8. Thử mở CTA/link bằng chuột hoặc bàn phím.
9. Ghi có hay không khoảng trắng vô lý làm người nhận phải cuộn qua một vùng lớn.
10. Bật ảnh lại, kiểm tra rằng ảnh trang trí không đẩy nội dung chính đến vị trí khó đọc.

### 13.2. Một bảng kết quả cần điền

| Tiêu chí images-off | Quan sát | Trạng thái |
| --- | --- | --- |
| Tiêu đề có chữ thật | Đọc được heading và nội dung | Pass/Fail |
| Ngày và giờ vẫn thấy | 15/01/2027, 18:00 → 19:00 | Pass/Fail |
| Múi giờ thấy rõ | UTC+07:00 | Pass/Fail |
| CTA có tên và link | “Xem lịch học mới” | Pass/Fail |
| Link dự phòng mở đúng | /lich-hoc | Pass/Fail |
| Tên người gửi/đơn vị rõ | Học phần HTML | Pass/Fail |
| Không có thông tin chỉ nằm trong ảnh | Có bản chữ tương đương | Pass/Fail |
| Không có vùng ảnh khổng lồ che nội dung | Không chặn nhiệm vụ | Pass/Fail |

### 13.3. Không dựa duy nhất vào alt của ảnh bị chặn

Tác dụng của `alt` có thể khác theo client, đặc biệt khi ảnh bị chặn ở cấp ứng dụng thư và khi ô ảnh có kích thước hạn chế. **Alt cần đúng**, nhưng bài kiểm thử phải chứng minh nội dung quan trọng vẫn có ở **văn bản riêng biệt**.

### 13.4. Nếu ảnh là link

Một logo ảnh bấm được có thể không còn nhận diện được như link khi ảnh bị chặn. Không để nó là **đường duy nhất** tới website hoặc thao tác chính. Có thể đặt một link chữ riêng, ví dụ “Mở trang khóa học”.

### 13.5. Ảnh được proxy không đồng nghĩa người nhận đã xem

Một số client tải ảnh qua máy chủ proxy và cache, nên request ở server ảnh không phải phép đo chắc chắn rằng người nhận đã nhìn thư. Bài này đánh giá khả năng sử dụng, không dựa vào tracking pixel như bằng chứng người dùng đọc.

### 13.6. Khi ảnh chưa tải xong nhưng chưa lỗi

Thử throttling nếu công cụ hỗ trợ, phân biệt **ảnh chưa xuất hiện** với **ảnh đã bị chặn**. Trong cả hai trạng thái, chữ và CTA vẫn phải dùng được.

## 14. Kiểm thử bằng bàn phím: bước cụ thể

Người dùng bàn phím có thể di chuyển bằng Tab và Shift+Tab giữa các liên kết trong nội dung email; ứng dụng mail còn có thanh điều hướng, danh sách thư và các control riêng.

### 14.1. Kịch bản kiểm thử

1. Mở email trong client mục tiêu.
2. Đưa focus vào khu vực đọc thư bằng cách phù hợp với client đó.
3. Dùng **Tab** để di chuyển tới link đầu tiên trong body email.
4. Ghi tên và thứ tự của các link: CTA, link dự phòng, URL hiển thị, hỗ trợ.
5. Xác nhận có chỉ dấu focus nhìn thấy được. Có thể là outline native hoặc style từ client, không nhất thiết giống browser preview.
6. Dùng **Shift+Tab** để quay về link trước.
7. Với một link thử an toàn, nhấn **Enter**.
8. Xác nhận trình duyệt mở **đúng domain/path** và có thể quay lại thư.
9. Lặp lại với ảnh bị chặn.
10. Nếu client có phím tắt riêng, ghi rõ cách di chuyển focus đến body; không nhầm lỗi giao diện hộp thư với lỗi cấu trúc email.

### 14.2. Những kết luận cần tránh

- “Tab không bắt đầu ở CTA” chưa chắc là lỗi: focus có thể nằm ở thanh công cụ của email client.
- “Link có nền xanh” chưa chứng minh keyboard-accessible.
- “Bấm được bằng chuột” chưa chứng minh Tab/Enter hoạt động.
- “Không thấy CSS outline do mình viết” chưa chắc là lỗi của email nếu client tự quản lý focus ring; phải đánh giá **focus thực tế có nhận biết được không**.

### 14.3. Không cố tùy chỉnh `tabindex` trong email

Các email client có thể loại bỏ hoặc xử lý khác nhau với `tabindex` và ARIA. Với thông báo đơn giản, **thứ tự link trong DOM** nên chính là thứ tự mong muốn; không dùng tabindex dương để ép điều hướng.

### 14.4. Không dùng link chỉ phản hồi khi hover

Trên màn hình cảm ứng không có hover theo cách desktop; người dùng keyboard không nên phải hover để thấy nhãn hoặc hành động. Nhãn CTA cần luôn ở trong nội dung `a`.

### 14.5. Nhiều link cùng đích có thể tạo lặp

Nếu CTA, link dự phòng và URL hiển thị đều cùng đích, người dùng Tab qua ba mục. Hãy cân nhắc cắt giảm sự lặp sau khi chứng minh một CTA và một link dự phòng đủ chắc chắn; bài này giữ ba đường để học viên quan sát sự đánh đổi.

## 15. Kiểm thử bằng trình đọc màn hình

Một email có thể nhìn rõ khi ảnh bị chặn nhưng vẫn khó hiểu với người dùng trình đọc màn hình. Kiểm thử cần chú ý **cấu trúc, tên liên kết, thứ tự, mô tả ảnh và bảng layout**.

### 15.1. Chọn tổ hợp thiết bị và công nghệ hỗ trợ

Ví dụ:

- **Windows + Outlook classic + NVDA**.
- **Windows + Gmail web + NVDA** với browser mục tiêu.
- **macOS + Apple Mail + VoiceOver**.
- **iPhone + Apple Mail + VoiceOver**.
- **Android + Gmail + TalkBack**.

Các tổ hợp trên là **gợi ý kiểm thử**, không khẳng định mọi phiên bản sẽ cho cùng kết quả. Ghi rõ version, hệ điều hành, cách client xử lý HTML và công nghệ hỗ trợ được bật.

### 15.2. Kịch bản đọc tuyến tính

1. Mở email và vào phần nội dung.
2. Đọc từ đầu tới cuối bằng các lệnh của trình đọc màn hình.
3. Xác nhận heading “Lịch học HTML căn bản đã được điều chỉnh” có ý nghĩa và xuất hiện gần đầu.
4. Xác nhận các dữ kiện **15/01/2027**, **18:00**, **19:00**, **UTC+07:00** được đọc theo thứ tự hợp lý.
5. Xác nhận tên khóa và đơn vị gửi có thể nhận biết bằng chữ.
6. Xác nhận ảnh trang trí không tạo ra một chuỗi tên file/URL không cần thiết.
7. Duyệt các liên kết, chỉ từ tên của link vẫn biết link dẫn tới mục đích gì.
8. Xác nhận bảng layout không gây ra nhiều thông báo hàng/cột không liên quan; nếu client bỏ `role="presentation"`, ghi nhận hành vi thực tế.
9. Khi có link dự phòng, xác nhận nó không bị gộp hoặc mất tên.
10. Lặp lại với ảnh bị chặn và với cài đặt chữ lớn/zoom khi có thể.

### 15.3. Kiểm tra heading

Một số client có thể giữ `h1` và hỗ trợ điều hướng theo heading; client khác có thể xử lý khác. Nên dùng heading hợp lý trong HTML nhưng **không phụ thuộc hoàn toàn** vào việc mọi client bảo toàn semantics của heading. Nếu heading bị thay đổi, nội dung tuyến tính vẫn phải hiểu được.

### 15.4. Bảng layout phải không làm phiền người nghe

Mục đích `role="presentation"` là để bảng cấu trúc không bị công bố như dữ liệu. Nếu client loại bỏ role, screen reader có thể đọc số hàng/cột. Giảm tầng bảng lồng và thử thực tế; không đổi role của bảng dữ liệu thật chỉ để dập thông báo.

### 15.5. Tên link có ý nghĩa khi tách khỏi ngữ cảnh

Khi screen reader liệt kê link, một nhóm “Bấm vào đây”, “Xem thêm”, “Tại đây” sẽ khó hiểu. “Xem lịch học mới” và “Mở trung tâm trợ giúp” xác định đích rõ hơn.

### 15.6. Kiểm tra `alt=""` và ảnh bị chặn

Ảnh trang trí nên không bị công bố như một nội dung quan trọng. Nếu client biến nó thành tên URL/filename dù alt rỗng, ghi nhận bằng chứng; cân nhắc bỏ ảnh trang trí nếu nó gây tiếng ồn đáng kể.

### 15.7. Không dựa vào `aria-label` như cách duy nhất đặt tên

Một số email client có thể chỉnh sửa hoặc loại bỏ ARIA. Đặt tên link/CTA bằng chữ thật trong `a` thường bền hơn. Chỉ bổ sung ARIA khi cần và có kiểm chứng trong ma trận mục tiêu.

### 15.8. Đánh giá nội dung, không chỉ âm thanh của voice

Cần kiểm tra người nghe **có thể trả lời bốn câu hỏi**: lịch nào, ngày nào, giờ mới là gì, link nào để mở? Nếu phải nghe quá nhiều cấu trúc bảng layout hoặc nội dung thừa mới tìm được đáp án, email chưa tối ưu.

## 16. Lập ma trận email client mục tiêu

Không cần thử mọi ứng dụng từng tồn tại, nhưng phải chọn **những môi trường đại diện và có liên quan đến người nhận thật**. Nếu chưa có số liệu người dùng, có thể bắt đầu với một ma trận nhỏ đa dạng engine/nền tảng và cập nhật khi có dữ liệu.

### 16.1. Ma trận gợi ý

| Client/môi trường | Lý do kiểm tra | Images-off | Keyboard | Screen reader |
| --- | --- | --- | --- | --- |
| Gmail web (browser phổ biến) | Webmail có thể lọc HTML/CSS và dùng ảnh proxy | Bắt buộc | Bắt buộc | NVDA/VoiceOver tùy hệ |
| Gmail Android | Màn hình hẹp, touch, xử lý hình ảnh theo app | Bắt buộc | Có thể thử keyboard ngoài | TalkBack |
| Apple Mail iOS | Native mail và VoiceOver trên mobile | Bắt buộc | Có thể thử keyboard ngoài | VoiceOver |
| Apple Mail macOS | Native app trên desktop | Bắt buộc | Bắt buộc | VoiceOver |
| Outlook classic Windows | Engine render truyền thống có giới hạn CSS | Bắt buộc | Bắt buộc | NVDA hoặc công nghệ hỗ trợ mục tiêu |
| New Outlook Windows/web | Hành vi có thể khác Outlook classic | Bắt buộc | Bắt buộc | Theo nền tảng |
| Outlook mobile | Kiểm tra mobile và cách app trình bày email | Bắt buộc | Khi phù hợp | Theo nền tảng |
| Thunderbird hoặc client chính của người nhận | Bổ sung đại diện không thuộc bộ trên | Bắt buộc nếu liên quan | Bắt buộc | Theo tổ hợp thực |

### 16.2. “Outlook” không phải một môi trường đơn nhất

Outlook classic cho Windows, new Outlook, Outlook web và Outlook trên mobile có thể dùng nền tảng render khác nhau. Đừng ghi kết luận “Outlook: Pass” nếu chỉ test một phiên bản.

### 16.3. Chọn client theo dữ liệu nào?

- Phân bố client của người nhận nếu có dữ liệu đáng tin.
- Hệ điều hành và mức dùng mobile/desktop.
- Các client mà tổ chức chính thức hỗ trợ.
- Nhu cầu accessibility thực tế của người nhận.
- Những tính năng email dự kiến sử dụng.
- Rủi ro của thông báo: thay đổi lịch đơn giản khác thông báo tài chính/pháp lý.

### 16.4. Ma trận phải có phiên bản và ngày

Hỗ trợ email HTML/CSS thay đổi theo bản cập nhật của ứng dụng. Ghi thời điểm thử, phiên bản và account mode; không tái sử dụng một bảng Pass/Fail cũ như bằng chứng mọi client hiện tại đều tương thích.

## 17. Kiểm tra mobile, phóng to và dark mode

### 17.1. Màn hình hẹp

Với email đơn cột, kiểm tra:

- Nội dung không bị cắt ở hai bên.
- CTA có thể bấm, không bị tràn khỏi viewport.
- Dòng ngày giờ và múi giờ không bị ép vào không gian quá hẹp.
- URL dài xuống dòng hợp lý; một số client có thể bỏ qua `overflow-wrap`.
- Khoảng padding không làm vùng chữ quá nhỏ.
- Không cần cuộn ngang để đọc một thông báo ngắn.

### 17.2. Tăng cỡ chữ và zoom

Một số client cho phép người dùng tăng cỡ chữ hoặc có text scaling riêng. Không khóa vùng cao cố định khiến hai dòng nút đè lên nhau. Đặc biệt kiểm tra khi font fallback tiếng Việt có kích thước glyph khác font dự kiến.

### 17.3. Dark mode

Client có thể giữ nguyên màu, tự đảo màu hoặc chỉnh một phần màu nền/chữ. Vì vậy:

- Không chọn màu chữ chỉ dựa trên hình nền.
- Đảm bảo thông tin vẫn có cả chữ và cấu trúc.
- Tránh icon/ảnh logo trong suốt chỉ đọc được trên nền trắng.
- Thử dark mode **trực tiếp trên client mục tiêu**.
- Đừng coi `prefers-color-scheme` trong email là được hỗ trợ giống trang web.

### 17.4. High contrast và forced colors

Nếu môi trường hỗ trợ chế độ tương phản cao, thử xem ranh giới CTA/link và chữ còn dễ nhận biết. Trong email, không phải mọi style định nghĩa đều được tôn trọng; vì thế **tên link và nội dung chữ** là lớp bảo vệ bền vững.

### 17.5. Tối giản hiệu ứng

Thông báo thay đổi lịch không cần animation, auto-playing media, hoặc thông tin chỉ xuất hiện khi hover. Mọi phần nâng cao đó đều có thể thất bại, bị chặn hoặc khiến trải nghiệm kém dễ tiếp cận.

## 18. Kiểm tra link và miền đích trước khi gửi

Một email thông báo tốt có thể thất bại ở bước quan trọng nhất nếu CTA mở sai trang, redirect vòng lặp hoặc bị hệ thống bảo mật chặn.

### 18.1. Checklist đường liên kết

Với từng link:

1. Có `href` không?
2. URL có dùng HTTPS không?
3. Tên miền hiển thị có thuộc tổ chức được phép không?
4. Link có dẫn đúng đến lịch học hoặc trang trợ giúp không?
5. Redirect cuối cùng có còn ở nguồn phù hợp không?
6. Có yêu cầu đăng nhập hợp lý tại website không, thay vì form nhúng trong email?
7. Sau khi đăng nhập, có trở lại đúng trang dự kiến không?
8. Link có mở được từ mobile và desktop không?
9. Có thể mở bằng Enter khi dùng keyboard không?
10. Plain-text part có cùng URL không?

### 18.2. Hệ thống bảo vệ email có thể kiểm tra link

Một số hệ thống bảo mật email tự động mở link để phân tích rủi ro. Vì vậy **không nên đặt hành động đổi trạng thái quan trọng vào GET chỉ cần mở URL**, chẳng hạn “xác nhận hủy đăng ký” hoặc “xóa tài khoản” ngay khi tải trang.

Nếu email có nút “Xác nhận”, website cần thiết kế thao tác server an toàn, có tương tác/xác nhận thích hợp và chống gửi lặp, không suy rằng chỉ người nhận nhấn mới tạo một request.

### 18.3. Không phụ thuộc redirect tracking

Link tracking có thể thay URL thành miền trung gian và làm khó việc kiểm tra sự tin cậy hoặc bị bộ lọc chặn. Nếu tổ chức cần analytics, phải cân nhắc quyền riêng tư, độ tin cậy và độ rõ ràng của đích; email thông báo cốt lõi nên có đường truy cập qua miền chính thức.

### 18.4. Link bằng chữ phải giúp người dùng quyết định

Một số người không muốn nhấn CTA trong email vì lo phishing. Cung cấp tên tổ chức, mục đích cụ thể và chỉ dẫn có thể mở website/app chính thức theo cách họ tin cậy; không bắt họ nhập bí mật chỉ để xem một thông báo.

### 18.5. Sửa đúng đường đích trước khi đánh giá accessibility

Một CTA có link name rất rõ nhưng URL trả 404 vẫn không giúp người dùng hoàn tất tác vụ. Kết quả Pass chỉ có giá trị nếu **nội dung HTML + đích mở được** đều đúng.

## 19. Chuẩn bị môi trường thử: không thử bằng dữ liệu thật

Trước khi gửi bản thử:

- Dùng hộp thư kiểm thử mà nhóm có quyền truy cập hợp pháp.
- Dùng dữ kiện minh họa không chứa thông tin của người học thật.
- Dùng domain thử hoặc endpoint an toàn đã được tổ chức cho phép.
- Tránh đặt mật khẩu, OTP, session token vào nội dung hoặc URL.
- Không gửi hàng loạt tới người ngoài khi chưa được duyệt.
- Tránh ảnh theo dõi ngoài ý muốn trong bài thực hành.
- Nếu dùng dịch vụ preview bên thứ ba, xác nhận chính sách dữ liệu và quyền sử dụng.

### 19.1. Đường đi của một bản thử

```text
Bộ dữ kiện đã duyệt
        │
        ▼
Tạo text/plain và text/html từ cùng nguồn
        │
        ▼
Đóng gói email MIME hợp lệ
        │
        ▼
Gửi tới hộp thư thử
        │
        ├── Client A: ảnh bị chặn
        ├── Client B: keyboard
        ├── Client C: screen reader
        ├── Client D: dark mode/mobile
        └── Client E: Outlook engine khác
        │
        ▼
Ghi lỗi → sửa HTML → gửi bản thử mới → kiểm tra hồi quy
```

### 19.2. Tại sao không chỉ xem file HTML trong Chrome?

Chrome không mô phỏng đầy đủ:

- Bộ lọc HTML/CSS của Gmail/Outlook.
- Proxy ảnh hoặc chính sách chặn ảnh.
- Định dạng lại link.
- Kiểu hiển thị do ứng dụng email áp dụng.
- Mô hình điều hướng của trình đọc màn hình trong email client.
- MIME charset và plain-text alternative.

Preview trình duyệt có ích để phát hiện **markup hỏng rõ ràng**, nhưng là **bước chuẩn bị**, không phải kết quả nghiệm thu client mục tiêu.

### 19.3. Ghi phiên bản mẫu

Mỗi lần thử nên gắn mã bản dựng, ví dụ `EMAIL-HTML-007-v1`. Khi sửa, dùng `v2` và ghi client được thử lại. Không so screenshot của v1 với nội dung v2 rồi kết luận không có lỗi.

### 19.4. Kiểm tra email thật đã nhận

Sau gửi, cần mở thư đã đến inbox, không chỉ dựa vào HTML đầu vào. Nếu có quyền và công cụ phù hợp, kiểm tra source của email đã nhận để biết những gì client/server biến đổi, nhưng không đăng toàn bộ raw source chứa dữ liệu cá nhân hoặc headers nhạy cảm lên nơi công khai.

## 20. Quy trình kiểm thử ba nhánh bắt buộc

Với mỗi client mục tiêu, thực hiện tối thiểu ba nhánh **images-off**, **keyboard** và **screen reader**. Một người thử có thể ghi phần họ quan sát được và đánh dấu nhánh chưa thử thực tế là **Not tested**, không được chuyển thành Pass.

### 20.1. Nhánh A — ảnh bị chặn

**Dàn xếp:** tắt tải ảnh từ xa hoặc chặn domain ảnh thử, xác minh ảnh thật sự không hiển thị.

**Thao tác:** đọc email từ đầu, tìm giờ mới, dùng CTA hoặc link dự phòng.

**Kết quả mong đợi:** người nhận đọc được “15/01/2027, 18:00 → 19:00, UTC+07:00”, tên khóa và link lịch. Không có thông tin chỉ nằm trong ảnh.

### 20.2. Nhánh B — bàn phím

**Dàn xếp:** mở mail bằng client desktop hoặc có bàn phím phù hợp.

**Thao tác:** Tab đến các link trong body, dùng Shift+Tab, Enter mở link.

**Kết quả mong đợi:** link có thể focus và kích hoạt; tên có nghĩa; focus nhận biết được; thứ tự tương đối hợp lý theo DOM.

### 20.3. Nhánh C — trình đọc màn hình

**Dàn xếp:** chọn tổ hợp đã xác định: ví dụ Apple Mail/VoiceOver hoặc Gmail web/NVDA.

**Thao tác:** đọc tuyến tính và duyệt link; xác nhận tên link, giờ mới, múi giờ và thông báo bảng layout.

**Kết quả mong đợi:** dữ kiện và hành động rõ ràng; ảnh trang trí không tạo nhiễu đáng kể; layout table không làm người dùng phải đi qua cấu trúc hàng/cột vô nghĩa khi có thể tránh.

### 20.4. Nhánh kết hợp A + C

Đây là bài thử quan trọng: **tắt ảnh và bật trình đọc màn hình cùng lúc**. Một số vấn đề chỉ xuất hiện trong tổ hợp, ví dụ client đổi alt thành tên file hoặc vùng ảnh trống gây gián đoạn thứ tự đọc.

### 20.5. Nhánh kết hợp A + B

Đặt images-off và thử Tab/Enter. Nếu link chính vốn nằm trên ảnh banner, nó có thể khó nhận biết ngay lúc này. CTA của bài mẫu là link chữ nên phải tiếp tục dùng được.

### 20.6. Không bỏ qua kết quả ngoài dự kiến

Nếu client tự tạo link từ chuỗi URL hoặc tự chèn control bảo mật, hãy ghi nhận chúng trong thử nghiệm. Không tùy tiện thay email để “điều khiển” giao diện của ứng dụng thư; tập trung bảo đảm nội dung của mình có cấu trúc và đích đúng.

## 21. Ghi biên bản kiểm thử có thể tái hiện

Một báo cáo chỉ ghi “Outlook lỗi” quá mơ hồ để người khác sửa.

### 21.1. Mẫu biên bản

```text
Mã bản dựng: EMAIL-HTML-007-v2
Client: [tên app và phiên bản]
Hệ điều hành: [tên và phiên bản]
Thiết bị/viewport: [mẫu máy, độ rộng nếu biết]
Công nghệ hỗ trợ: [tên/phiên bản hoặc Không]
Cài đặt ảnh: [Cho tải / Chặn; đã xác minh]
Chế độ màu: [Light / Dark / Forced colors]
Plain-text/HTML: [phần được hiển thị]
Ngày kiểm thử: [YYYY-MM-DD]

Mục tiêu:
- Đọc thời gian mới 19:00 (UTC+07:00).
- Mở lịch học bằng link.

Các bước:
1. ...
2. ...
3. ...

Kết quả mong đợi:
...

Kết quả thực tế:
...

Ảnh/chứng cứ:
[đính kèm nội bộ đã loại dữ liệu riêng tư]

Trạng thái: PASS / FAIL / NOT TESTED / BLOCKED
Mức độ: P0 / P1 / P2 / P3
Người xử lý: ...
Ghi chú kiểm tra lại: ...
```

### 21.2. Ví dụ báo cáo lỗi tốt

```text
Client: Outlook classic Windows [version thực tế]
Case: KEYBOARD-02
Điều kiện: Ảnh bị chặn, focus đã đưa vào body email.

Bước:
1. Nhấn Tab tới "Xem lịch học mới".
2. Quan sát dấu focus.
3. Nhấn Enter.

Mong đợi:
Focus có thể nhận biết; Enter mở trang /lich-hoc.

Thực tế:
[ghi đúng quan sát, không suy đoán].

Bằng chứng:
[screenshot hoặc ghi màn hình nội bộ nếu được phép].

Mức độ:
[đánh giá sau khi có bằng chứng].
```

Đây là **khung báo cáo**, chưa phải kết quả thử nghiệm thực tế. Không được điền “Pass” chỉ từ việc code nhìn có vẻ đúng.

### 21.3. Phân biệt FAIL và BLOCKED

- **FAIL:** đã thử được nhưng hành vi sai so với tiêu chí.
- **BLOCKED:** không thể thử vì thiếu quyền, môi trường, phần mềm hoặc link thử không truy cập được.
- **NOT TESTED:** ca chưa thực hiện.
- **PASS:** đã quan sát và đạt tiêu chí trong điều kiện ghi rõ.

Gộp BLOCKED/NOT TESTED thành PASS sẽ tạo cảm giác an toàn giả.

## 22. Phân loại mức nghiêm trọng

| Mức | Định nghĩa gợi ý | Ví dụ |
| --- | --- | --- |
| **P0** | Người nhận không thể hiểu hoặc thực hiện hành động quan trọng; có nguy cơ bảo mật nghiêm trọng | Giờ mới chỉ có trong ảnh, images-off mất toàn bộ thông báo; link chính dẫn sai miền nguy hiểm |
| **P1** | Accessibility hoặc khả năng thao tác bị ảnh hưởng rõ rệt ở client được hỗ trợ | CTA không thể kích hoạt bằng keyboard; screen reader không đọc được giờ mới; contrast quá kém |
| **P2** | Gây khó khăn nhưng vẫn có đường dùng được | CTA hình dạng lệch, link dự phòng còn; layout quá rộng trên mobile nhưng có thể đọc |
| **P3** | Chủ yếu thẩm mỹ | Viền bo góc không hiện; ảnh trang trí bị cắt nhưng chữ đầy đủ |

### 22.1. Độ nghiêm trọng không chỉ do hình ảnh

Một nút lệch vài pixel thường không nghiêm trọng bằng link mở sai trang. Một dấu mũi tên trang trí mất có thể là P3, còn chữ “19:00” biến mất là P0/P1 theo tác động.

### 22.2. Client mục tiêu ảnh hưởng ưu tiên

Nếu một client được nhiều người nhận sử dụng, lỗi ở đó ảnh hưởng lớn. Nhưng vấn đề accessibility chặn tác vụ không nên bị bỏ qua chỉ vì tổng số người dùng công nghệ hỗ trợ chưa đo được.

### 22.3. Cần kiểm thử hồi quy

Sửa lỗi Outlook có thể làm Gmail mobile vỡ layout hoặc làm VoiceOver đọc trùng. Mỗi thay đổi quan trọng cần kiểm tra lại những client đang Pass.

## 23. Các lỗi thường gặp và cách khắc phục

### 23.1. Lỗi: giờ mới chỉ nằm trong ảnh

**Hậu quả:** images-off mất dữ kiện.

**Sửa:** thêm ngày/giờ/múi giờ bằng HTML text và plain text; giữ ảnh chỉ để bổ sung.

### 23.2. Lỗi: CTA là ảnh không có nhãn chữ

**Hậu quả:** ảnh bị chặn tạo vùng trống; screen reader có thể không biết chức năng.

**Sửa:** dùng `a href` chứa văn bản “Xem lịch học mới”, có cặp màu tương phản và link dự phòng.

### 23.3. Lỗi: layout table bị đọc từng hàng/cột

**Hậu quả:** quá nhiều thông báo không liên quan.

**Sửa:** dùng `role="presentation"` trên bảng layout khi client giữ hỗ trợ; giảm bảng lồng. Không gắn role presentation cho bảng dữ liệu có header thực.

### 23.4. Lỗi: link nào cũng tên “Bấm vào đây”

**Hậu quả:** danh sách liên kết của screen reader không phân biệt đích.

**Sửa:** thay bằng link text mô tả tác vụ/đích rõ ràng.

### 23.5. Lỗi: nút có màu chữ trắng nhưng nền bị dark mode đổi

**Hậu quả:** độ tương phản giảm.

**Sửa:** kiểm tra cặp màu chữ/nền trên client thật, đặt nền/tên rõ, giữ link chữ có underline làm đường dự phòng; đừng tin một screenshot ở chế độ sáng.

### 23.6. Lỗi: Outlook classic không hiển thị nút như Chrome

**Hậu quả:** padding/bo góc có thể khác hoặc clickable area nhỏ.

**Sửa:** giữ link `a` thật, thử layout button bằng bảng/td phù hợp; nếu cần cách viết riêng cho MSO/VML, chỉ đưa vào sau khi kiểm tra khả năng tương thích và đảm bảo link chữ dự phòng không biến mất.

### 23.7. Lỗi: client bỏ CSS trong `head`

**Hậu quả:** font, spacing, nút hoặc mobile styling mất.

**Sửa:** chuyển **những quy tắc cốt lõi** sang inline CSS, giữ HTML text đủ nghĩa; dùng media query như enhancement và thử lại.

### 23.8. Lỗi: email giống web-app dùng script

**Hậu quả:** tương tác không hoạt động vì client loại bỏ JS.

**Sửa:** biến hành động thành link tới website; không chờ JavaScript trong email để xử lý điều hướng hoặc xác nhận.

### 23.9. Lỗi: preheader lộ và được screen reader đọc hai lần

**Hậu quả:** phần đầu email dài và lặp, đôi khi làm mất nội dung chính trong preview.

**Sửa:** điều chỉnh thiết kế preheader theo client thực hoặc bỏ nếu không cần; đảm bảo body mở đầu bằng heading có nghĩa.

### 23.10. Lỗi: plain text có giờ khác HTML

**Hậu quả:** người nhận dùng chế độ khác nhận thông tin mâu thuẫn.

**Sửa:** sinh cả hai part từ cùng dữ kiện đã duyệt, kiểm tra bản email cuối cùng trước gửi.

### 23.11. Lỗi: link HTTPS đúng tên nhưng trả 404

**Hậu quả:** email không hoàn thành tác vụ.

**Sửa:** triển khai route và test từ inbox, trên mobile và desktop; kiểm tra redirect/xác thực.

### 23.12. Lỗi: hình ảnh không tải do bộ chặn quyền riêng tư

**Hậu quả:** mất trang trí; có thể ảnh quan trọng mất nếu kiến trúc kém.

**Sửa:** đừng ép người dùng bật tải ảnh như điều kiện đọc; cho nội dung chính bằng text.

## 24. Bài thực hành theo từng vòng kiểm thử

### Vòng 1: xây dựng nền

- Viết nội dung thông báo bằng text.
- Đánh dấu `h1`, `p`, `strong` và `a href` đúng mục đích.
- Chèn một ảnh trang trí alt rỗng, không chứa giờ học.
- Dùng layout table đơn giản và inline CSS tối thiểu.
- Tạo plain text nhất quán.
- Soát tất cả link.

**Điều kiện hoàn thành:** HTML và plain text đều trả lời được “đổi cái gì, khi nào, làm gì”.

### Vòng 2: kiểm tra images-off

- Chặn ảnh từ xa ở client đã chọn.
- Đọc lại thông tin mà không nhìn banner.
- Ghi trường nào có thể không đọc được, nếu có.
- Sửa để thông tin quan trọng nằm trong HTML text.
- Thử lại ở hai client có nền tảng khác nhau.

**Điều kiện hoàn thành:** không mất ngày/giờ/múi giờ/CTA.

### Vòng 3: bàn phím

- Tab/Shift+Tab trong body.
- Mở link với Enter.
- Ghi thứ tự và chỉ dấu focus.
- Nếu click area của CTA hẹp trong một client, xác định liệu link chữ còn dùng được không.
- Sửa HTML/link markup, không dựa vào hover.

**Điều kiện hoàn thành:** ít nhất một đường truy cập lịch học có thể dùng hoàn toàn bằng bàn phím trong client hỗ trợ bàn phím.

### Vòng 4: screen reader

- Bật công nghệ hỗ trợ phù hợp với client.
- Đọc heading và thông tin thay đổi.
- Duyệt danh sách link.
- Kiểm tra ảnh trang trí và bảng layout.
- Chạy lại với ảnh bị chặn.

**Điều kiện hoàn thành:** người dùng có thể xác định thời gian mới và tên link cần mở, không phải đoán.

### Vòng 5: mobile/dark mode/hồi quy

- Thử email ở màn hình hẹp.
- Thử cỡ chữ lớn.
- Bật dark mode.
- So lại plain text.
- Sửa lỗi phát hiện được, gửi bản thử mới.

**Điều kiện hoàn thành:** không còn lỗi chặn nội dung/tác vụ trên ma trận đã cam kết hỗ trợ.

## 25. Bài tập thực hành

### Bài 1: Xác định thông tin cốt lõi

Một email thông báo buổi học chuyển từ 18:00 sang 19:00 ngày 15/01/2027 (UTC+07:00). Hãy lập danh sách tối thiểu năm dữ kiện phải được thể hiện bằng HTML text, không chỉ bằng ảnh.

### Bài 2: Sửa email chỉ có banner

Cho:

```html
<img
  src="https://assets.example.org/mail/schedule.png"
  alt="Thông báo đổi lịch">
```

Hình chứa ngày và giờ mới. Hãy bổ sung markup để người chặn ảnh vẫn hiểu thông báo.

### Bài 3: Chọn alt cho ba loại ảnh

Một email có ảnh trang trí, logo kèm chữ thương hiệu và ảnh biểu đồ thời gian học. Nêu `alt` phù hợp và nội dung chữ cần bổ sung.

### Bài 4: Link CTA

Cho:

```html
<button onclick="openSchedule()">
  Xem lịch mới
</button>
```

Sửa thành CTA có thể dùng trong email client mà không có JavaScript và có link dự phòng.

### Bài 5: Link text có nghĩa

Thay ba nhãn “Bấm vào đây”, “Xem thêm”, “Tại đây” cho ba link lần lượt dẫn tới lịch học, trung tâm hỗ trợ và danh sách bài học.

### Bài 6: Layout table và data table

Một table dùng để căn nội dung ở giữa; một table khác hiển thị cột “Giờ cũ/Giờ mới”. Table nào dùng `role="presentation"`? Giải thích.

### Bài 7: Plain text khớp HTML

Viết bản `text/plain` có khóa, ngày, giờ cũ, giờ mới, múi giờ, URL xem lịch và URL hỗ trợ. Nêu cách tránh HTML và plain text lệch dữ liệu.

### Bài 8: Images-off

Một người dùng chặn remote images. Logo, banner và CTA dạng ảnh đều mất. Hãy liệt kê ít nhất sáu điều cần kiểm tra để quyết định email còn dùng được hay không.

### Bài 9: Bàn phím

Một email có CTA dạng link nhìn như nút và hai link hỗ trợ. Mô tả các bước kiểm thử chỉ bằng bàn phím; phân biệt lỗi nội dung email với toolbar của client.

### Bài 10: Trình đọc màn hình

Đề xuất ít nhất bảy bước thử với NVDA, VoiceOver hoặc TalkBack nhằm kiểm tra heading, ngày/giờ, link name, ảnh trang trí và layout table.

### Bài 11: Outlook vs Gmail

Một email đẹp khi mở file HTML trong Chrome nhưng button bị lệch trong Outlook classic. Tại sao không thể coi Chrome preview là bằng chứng tương thích email? Nêu hướng sửa không làm mất đường link.

### Bài 12: Dark mode

Dark mode của một client đổi nền xanh thành nền rất sáng nhưng giữ chữ nút trắng. Người dùng có thể gặp gì? Hãy đề xuất cách phát hiện và sửa.

### Bài 13: Client matrix

Chọn ít nhất bốn môi trường nhận thư gồm một webmail, một desktop, một mobile và một tổ hợp screen reader. Với mỗi môi trường, ghi ba nhánh images-off, keyboard và screen reader cần thử hoặc lý do Not tested.

### Bài 14: Phân loại kết quả

Một client chưa cài được trình đọc màn hình; một client đã thử và CTA Enter không hoạt động; một client đã thử images-off và dữ kiện vẫn đủ. Gán `BLOCKED`, `FAIL`, `PASS` đúng tình huống.

### Bài 15: Cặp thông tin HTML/plain-text

HTML ghi 19:00, plain text ghi 18:30, subject ghi “20:00”. Đây là lỗi gì và cần thay đổi quy trình tạo nội dung ra sao?

### Bài 16: Rủi ro link trong email

Email có URL GET mở ra là tự hủy lịch ngay lập tức. Tại sao hệ thống quét link tự động có thể gây sự cố? Đề xuất thiết kế an toàn hơn.

### Bài 17: Bài toán tỉ lệ kiểm thử

Một ma trận có 6 email client. Mỗi client dự kiến thử 3 nhánh images-off, keyboard và screen reader, tổng cộng bao nhiêu case? Đã PASS 13 case, FAIL 2, BLOCKED 1 và NOT TESTED 2. Tính tỷ lệ PASS trên **tổng case dự kiến** và tỷ lệ PASS trên **case thực sự đã được thử** (chỉ PASS + FAIL). Giải thích vì sao hai tỷ lệ khác nhau.

### Bài 18: Bài tổng hợp và bàn giao

Từ bài toán đổi lịch nêu ở đầu, hãy đề xuất một gói phát hành có: HTML email, plain text, bộ dữ kiện nguồn, ma trận target client, kết quả images-off/keyboard/screen reader, ghi lỗi và tiêu chí nghiệm thu. Liệt kê các lỗi buộc phải sửa trước khi gửi.

## 26. Đáp án tham khảo

### Đáp án bài 1

Tối thiểu: tên khóa HTML căn bản; ngày 15/01/2027; giờ cũ 18:00; giờ mới 19:00; múi giờ UTC+07:00; lời nhắc xem lịch mới; URL/tên link lịch; đường hỗ trợ nếu có. Không đặt chỉ trong banner hoặc subject.

### Đáp án bài 2

```html
<h1>Lịch học HTML căn bản được điều chỉnh</h1>

<p>
  Buổi học ngày <strong>15/01/2027</strong>
  chuyển từ <strong>18:00</strong>
  sang <strong>19:00</strong>
  (UTC+07:00).
</p>

<p>
  <a href="https://learn.example.org/lich-hoc">
    Xem lịch học mới
  </a>
</p>

<img
  src="https://assets.example.org/mail/schedule.png"
  alt=""
  width="520"
  height="180">
```

Ở đây ảnh chỉ lặp lại thông tin bằng chữ và có thể dùng alt rỗng **nếu thật sự không mang thông tin bổ sung**. Nếu hình chứa dữ liệu không có trong HTML, phải bổ sung nội dung tương đương hoặc alt phù hợp.

### Đáp án bài 3

- Ảnh trang trí: `alt=""`.
- Logo kèm chữ thương hiệu: có thể `alt=""` để không đọc trùng; tên thương hiệu vẫn là HTML text.
- Biểu đồ có dữ liệu: alt mô tả mục đích/điểm chính và có bảng/mô tả bằng chữ cho dữ kiện cần hiểu. Khi images-off không nên lệ thuộc việc client hiển thị alt.

### Đáp án bài 4

```html
<a
  href="https://learn.example.org/lich-hoc"
  style="display:inline-block;
         padding:12px 20px;
         background-color:#124b93;
         color:#fff;
         text-decoration:none;">
  Xem lịch học mới
</a>

<p>
  <a href="https://learn.example.org/lich-hoc">
    Mở lịch học qua liên kết bằng chữ
  </a>.
</p>
```

`a href` vẫn có hành vi điều hướng khi email không chạy JavaScript. Nên thử padding/clickable area trên client mục tiêu.

### Đáp án bài 5

Nhãn phù hợp: “Xem lịch học HTML căn bản”, “Mở trung tâm trợ giúp”, “Xem danh sách bài học HTML”. Tên mỗi link cho biết mục tiêu khi được đọc riêng.

### Đáp án bài 6

Bảng chỉ để căn layout dùng `role="presentation"` khi client giữ thuộc tính và hỗ trợ. Bảng chứa dữ liệu giờ cũ/mới giữ ngữ nghĩa bảng; nếu trình bày theo hàng/cột, dùng `caption` và `th scope` phù hợp, **không** gắn presentation role.

### Đáp án bài 7

```text
LỊCH HỌC HTML CĂN BẢN ĐÃ THAY ĐỔI

Ngày: 15/01/2027
Giờ cũ: 18:00
Giờ mới: 19:00
Múi giờ: UTC+07:00

Xem lịch mới: https://learn.example.org/lich-hoc
Trợ giúp: https://learn.example.org/tro-giup
```

Sinh HTML và text từ cùng bộ dữ liệu, đối chiếu các trường trước khi gửi.

### Đáp án bài 8

Kiểm tra: tên đơn vị gửi vẫn có chữ; tiêu đề thông báo đọc được; ngày giờ cũ/mới và múi giờ còn; CTA/link bằng chữ vẫn rõ; không có vùng ảnh trống cản đọc; link mở đúng đích; có đường hỗ trợ; không cần bật ảnh mới hiểu tác vụ. Không mặc định alt luôn hiển thị khi ảnh bị chặn.

### Đáp án bài 9

Mở email, đưa focus vào phần body theo client; Tab qua link; ghi thứ tự và chỉ dấu focus; Shift+Tab quay lại; Enter kích hoạt một link thử; kiểm tra domain/path; chạy lại khi ảnh bị chặn. Nếu focus đầu ở toolbar, đó có thể là hành vi của client, cần phân biệt với lỗi HTML.

### Đáp án bài 10

Kiểm tra: tiêu đề đọc gần đầu; tên khóa đọc được; ngày/giờ/múi giờ đúng; link name rõ khi duyệt danh sách; ảnh trang trí không tạo tên file; bảng layout không gây hàng/cột thừa; link dự phòng nhận diện được; đọc lại với images-off; thông tin không lặp đến mức gây khó theo dõi.

### Đáp án bài 11

Chrome preview không áp dụng chính xác bộ lọc HTML/CSS và engine render của Outlook classic. Giữ `a href` có text, kiểm tra bảng/td và inline styles, cân nhắc workaround tương thích sau khi có bằng chứng, và giữ link chữ dự phòng.

### Đáp án bài 12

Chữ trắng trên nền sáng giảm tương phản, CTA khó đọc. Thử dark mode thật trên client, xem cả foreground/background, sửa cặp màu phù hợp hoặc kiểu CTA đơn giản hơn; giữ tên link và đường dự phòng có underline. Không chỉ nhìn browser preview ở light mode.

### Đáp án bài 13

Ví dụ: Gmail web/Chrome + NVDA; Outlook classic Windows + NVDA; Apple Mail iOS + VoiceOver; Gmail Android + TalkBack. Với mỗi client, ghi images-off, keyboard nếu có điều kiện/hardware phù hợp, screen reader thực tế hoặc `NOT TESTED/BLOCKED` khi chưa thử. Thêm phiên bản app/OS và ngày.

### Đáp án bài 14

- Chưa cài được screen reader nên không thể thử: `BLOCKED`.
- Đã thử Enter trên CTA nhưng không mở: `FAIL`.
- Đã thử images-off, đủ dữ kiện và link dùng được: `PASS`.

Một case chưa được thực hiện vì chưa tới lượt là `NOT TESTED`, không phải `PASS`.

### Đáp án bài 15

Lỗi **mâu thuẫn dữ kiện cốt lõi** giữa các thể hiện của cùng thông báo. Không phát hành; tạo subject, HTML và plain text từ cùng nguồn sự thật và có bước kiểm tra/tự động đối chiếu các trường ngày/giờ/múi giờ.

### Đáp án bài 16

Một số bộ lọc bảo mật mở link tự động trước người dùng. GET không nên lập tức thực hiện hành động phá hủy/thay đổi trạng thái quan trọng. Link nên mở trang có thông tin/xác nhận; hành động cuối được thực hiện bằng phương thức và xác thực phù hợp với chống CSRF, chống lặp, quyền và user intent.

### Đáp án bài 17

Tổng case dự kiến:

\[
6\times3=18
\]

Số case thực sự đã thử:

\[
13+2=15
\]

Tỷ lệ PASS theo toàn bộ kế hoạch:

\[
\frac{13}{18}\times100\%\approx72{,}22\%
\]

Tỷ lệ PASS trong case đã thử:

\[
\frac{13}{15}\times100\%\approx86{,}67\%
\]

Hai con số khác nhau vì tổng kế hoạch còn một `BLOCKED` và hai `NOT TESTED`. Không được gọi 86,67% là “toàn bộ hệ thống đạt” khi ba case chưa có kết quả thực.

### Đáp án bài 18

Gói bàn giao nên có:

1. Bộ dữ kiện nguồn: HTML căn bản, 15/01/2027, 18:00 → 19:00, UTC+07:00, URL lịch và trợ giúp.
2. Subject ngắn, nêu thay đổi.
3. HTML với h1/p/link chữ, một ảnh trang trí alt rỗng, bảng layout `role="presentation"` nếu cần.
4. Plain text nhất quán.
5. Ma trận có client/platform/version và ba nhánh bắt buộc.
6. Bằng chứng images-off cho thấy vẫn đủ dữ kiện.
7. Biên bản Tab/Enter và focus trên desktop mục tiêu.
8. Biên bản đọc bằng screen reader, cả khi ảnh bị chặn.
9. Kết quả mobile/dark mode và QA link.
10. Danh sách lỗi, ưu tiên, người xử lý, kết quả thử lại.

**Phải sửa trước khi gửi:** giờ/ngày mâu thuẫn, URL sai hoặc độc hại, thông tin quan trọng chỉ trong ảnh, CTA không có đường thao tác, link không dùng được trên client đã cam kết, screen reader không nhận được dữ kiện quan trọng, plain text thiếu hoặc sai nội dung cốt lõi. Những vấn đề thẩm mỹ không chặn tác vụ được ưu tiên theo tác động và chính sách phát hành.

## 27. Checklist nghiệm thu trước khi gửi

1. **Subject:** nêu rõ nội dung thông báo, không gây hoảng sợ?
2. **Sender:** tên và miền gửi hợp lệ, không giả danh?
3. **Bộ dữ liệu:** ngày/giờ/múi giờ đã được kiểm tra?
4. **HTML:** có heading và đoạn thông báo bằng chữ?
5. **Thông tin cốt lõi:** không nằm duy nhất trong ảnh?
6. **CTA:** dùng `a href` với URL HTTPS thật?
7. **Tên link:** có nghĩa khi đọc riêng?
8. **Link đích:** đã thử trên client và website thật?
9. **Đường dự phòng:** còn link bằng chữ nếu CTA biến dạng?
10. **Plain text:** đã tạo đúng cùng dữ kiện?
11. **MIME:** có text/plain và text/html khi thiết kế yêu cầu?
12. **Charset:** UTF-8 hoạt động với dấu tiếng Việt?
13. **Bảng layout:** chỉ dùng bảng khi thực sự cần?
14. **Layout role:** dùng `role="presentation"` đúng chỗ?
15. **Data table:** không bị xóa semantic header/caption?
16. **Ảnh trang trí:** `alt=""` khi đúng vai trò?
17. **Ảnh thông tin:** có alt và bản chữ tương đương?
18. **Images-off:** đã xác minh thật ảnh bị chặn?
19. **Images-off:** ngày/giờ/múi giờ vẫn đọc được?
20. **Images-off:** link chính/dự phòng vẫn dùng được?
21. **Images-off:** không có khoảng trống quá lớn cản tác vụ?
22. **Keyboard:** Tab đến link trong body?
23. **Keyboard:** Shift+Tab quay lại hợp lý?
24. **Keyboard:** Enter mở đúng đích?
25. **Focus:** người dùng biết đang ở link nào?
26. **Hover:** thông tin không chỉ xuất hiện khi hover?
27. **Screen reader:** tên khóa và heading đọc được?
28. **Screen reader:** giờ cũ/giờ mới không bị lẫn?
29. **Screen reader:** múi giờ có được thông báo?
30. **Screen reader:** link name đủ nghĩa?
31. **Screen reader:** ảnh trang trí không gây tiếng ồn?
32. **Screen reader:** bảng layout không gây cấu trúc thừa đáng kể?
33. **Screen reader + images-off:** đã thử kết hợp?
34. **Client webmail:** đã thử ứng dụng thật, không chỉ Chrome preview?
35. **Outlook:** phân biệt classic/new/web/mobile?
36. **iOS/Android:** đã thử mobile liên quan?
37. **Text scaling:** chữ lớn không bị cắt?
38. **Viewport nhỏ:** không bắt buộc cuộn ngang vô lý?
39. **Dark mode:** tương phản chữ/nền còn đủ?
40. **High contrast:** link/CTA vẫn có dấu hiệu nhận biết?
41. **CSS:** kiểu cốt lõi dùng inline/fallback phù hợp?
42. **Ảnh nền:** không là nguồn dữ kiện duy nhất?
43. **Fonts:** không phụ thuộc web font hoặc icon font?
44. **JavaScript:** không có tương tác bắt buộc trong email?
45. **Form:** không yêu cầu nhập mật khẩu/OTP trong email?
46. **Security:** link không kích hoạt hành động nhạy cảm qua GET đơn thuần?
47. **Privacy:** không gửi dữ liệu nhạy cảm tới công cụ thử ngoài chính sách?
48. **Domain:** link không tự ý dùng shortener/tracker không được duyệt?
49. **Client matrix:** ghi app/OS/version và ngày thử?
50. **Trạng thái:** PASS/FAIL/BLOCKED/NOT TESTED phân biệt rõ?
51. **Bằng chứng:** có bước tái hiện và kết quả thực tế?
52. **Hồi quy:** đã thử lại client Pass sau khi sửa lỗi chính?
53. **Plain text:** đã thử nhận và đọc phần văn bản?
54. **Ảnh được proxy/cache:** không suy sai rằng “đã chặn” khi ảnh vẫn hiện?
55. **Nội dung lặp:** CTA và link dự phòng không gây nhiễu quá mức?
56. **Thời gian:** không dùng giờ thiếu múi giờ khi thông báo xuyên vùng?
57. **Trợ giúp:** có đường hỗ trợ phù hợp?
58. **Nội dung thật:** tất cả URL minh họa đã thay bằng URL triển khai?
59. **Phát hành:** không còn lỗi P0/P1 trên client đã cam kết?
60. **Nghiệm thu:** người dùng vẫn hiểu thông báo và mở được lịch học?

## 28. Tài liệu tham khảo và giới hạn hỗ trợ

- **WHATWG HTML Living Standard — Semantics:** https://html.spec.whatwg.org/multipage/semantics.html
- **WHATWG HTML Living Standard — Tables:** https://html.spec.whatwg.org/multipage/tables.html
- **MDN — HTML Accessibility:** https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility/HTML
- **W3C WAI — Images tutorial:** https://www.w3.org/WAI/tutorials/images/
- **W3C WAI — Tables tutorial:** https://www.w3.org/WAI/tutorials/tables/
- **W3C WAI — Links and navigation:** https://www.w3.org/WAI/tutorials/menus/
- **W3C WAI — WCAG 2.2:** https://www.w3.org/TR/WCAG22/
- **RFC 2046 — Multipurpose Internet Mail Extensions, Media Types:** https://www.rfc-editor.org/rfc/rfc2046
- **RFC 6532 — Internationalized Email Headers:** https://www.rfc-editor.org/rfc/rfc6532
- **Can I Email — HTML/CSS support by email client:** https://www.caniemail.com/
- **Litmus — Email testing and client behavior:** https://www.litmus.com/
- **Email on Acid — Email rendering testing:** https://www.emailonacid.com/
- **NV Access — NVDA:** https://www.nvaccess.org/
- **Apple — VoiceOver accessibility:** https://www.apple.com/accessibility/vision/
- **Android Accessibility — TalkBack:** https://support.google.com/accessibility/android/

**Giới hạn quan trọng:** khả năng hỗ trợ CSS/HTML trong email client thay đổi theo ứng dụng, hệ điều hành, phiên bản, tài khoản và các bộ lọc bảo mật. Tài liệu tham khảo giúp định hướng, nhưng không thay **gửi email thử và quan sát trên client mục tiêu**. Các URL, domain, dữ kiện lịch và mã phiên bản trong bài là ví dụ giả định. Mẫu HTML có thể cần điều chỉnh cho Outlook legacy hoặc những môi trường cụ thể sau khi đo kiểm.

## 29. Tổng kết: bài kiểm tra cốt lõi của HTML email

### 29.1. Không tải ảnh: thông tin còn đủ?

Người nhận phải đọc được tên khóa, ngày, giờ cũ, giờ mới, múi giờ và link. Nếu mất những dữ kiện này, sửa **nội dung HTML**, không chỉ tăng `alt` hoặc nhắc người dùng bật ảnh.

### 29.2. Không dùng chuột: có hoàn tất tác vụ?

Người dùng phải có thể đưa focus đến link, nhận biết link, nhấn Enter và tới đúng trang. Một nút trông đẹp trong ảnh chụp không chứng minh keyboard support.

### 29.3. Dùng trình đọc màn hình: nội dung có mạch lạc?

Heading, đoạn văn, link text và bảng layout phải cho người nghe hiểu điều gì thay đổi. Đừng tạo thông tin chỉ trong icon/ảnh hoặc đặt tên link “Bấm vào đây”.

### 29.4. Trên client khác: dữ kiện có bất biến?

Gmail, Apple Mail, Outlook classic/new và mobile client có thể khác nhau về CSS và cách hiển thị ảnh. Chọn ma trận mục tiêu, ghi phiên bản, thử thật, phân biệt `PASS`, `FAIL`, `BLOCKED` và `NOT TESTED`.

**Ghi nhớ:** HTML email chịu lỗi không nhất thiết đẹp hệt trên mọi ứng dụng, nhưng **phải truyền đạt đúng thông điệp và cung cấp đường hành động rõ**. Hãy bắt đầu từ chữ và link, thêm hình ảnh mang tính bổ sung, dùng bảng layout có mục đích, tạo plain text nhất quán, rồi kiểm tra trên email client thật với **ảnh bị chặn, bàn phím và trình đọc màn hình**. Không tuyên bố tương thích khi chưa thử; bản gửi chỉ sẵn sàng khi các dữ kiện quan trọng và CTA tiếp tục dùng được ở những môi trường đã cam kết hỗ trợ.
