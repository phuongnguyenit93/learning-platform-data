# Viết `alt` theo vai trò ảnh và giữ thông tin quan trọng bằng văn bản khi client chặn hình

Bạn nhận một email giới thiệu bài học HTML: phần đầu là banner ghi **“Buổi hướng dẫn HTML — 19:00 ngày 20/04/2027”**, giữa email là một nút được vẽ thành ảnh ghi **“Xem chương trình”**, cuối email có một ảnh bản đồ. Nếu ứng dụng email chặn tải ảnh từ xa, người nhận có thể chỉ thấy các khung trống. Nếu cả ngày giờ, hành động và địa điểm đều nằm trong ảnh, email gần như **không còn sử dụng được**.

HTML có thuộc tính **`alt`** để cung cấp văn bản thay thế cho phần tử `<img>`. Tuy nhiên, với **HTML email**, không được giả định mọi ứng dụng email (*email client*) đều hiển thị văn bản `alt` khi ảnh bị chặn: cách xử lý thay đổi theo phần mềm, hệ điều hành, chế độ bảo mật và kích thước khung ảnh. Ngoài ra, `alt` vốn là **văn bản thay thế theo ngữ nghĩa của ảnh**, không phải nơi lưu toàn bộ nội dung một email.

Hai nguyên tắc làm trục chính cho bài:

1. **Viết `alt` theo vai trò thực của mỗi ảnh**: ảnh cung cấp thông tin, ảnh trang trí, logo nhận diện, ảnh liên kết thực hiện hành động, ảnh chứa chữ hoặc sơ đồ phức tạp.
2. **Giữ thông tin thiết yếu bằng văn bản HTML và liên kết thật**: tiêu đề, thời gian, địa điểm, giá/điều kiện, bước tiếp theo, nút hành động, hướng dẫn quan trọng và dữ liệu xác nhận phải vẫn đọc được khi **không hiển thị ảnh**.

Bài thuộc chương **HTML email** trong module **WEB_HTML**, với mục tiêu xây dựng HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách tài liệu được phân tích thành DOM và cách tài nguyên được tải để nội dung vẫn hữu ích khi tải chậm hoặc lỗi. HTML email có môi trường hiển thị khác trang web thông thường, nhưng những nguyên tắc về **văn bản có cấu trúc, thay thế ảnh đúng mục đích và dự phòng đáng tin cậy** vẫn áp dụng.

Sau bài học, bạn có thể:

- Phân loại ảnh để chọn `alt` có nội dung hoặc `alt=""`.
- Phân biệt `alt` cho ảnh thông tin với `alt` của **ảnh nằm trong liên kết**.
- Giữ lời mời, ngày giờ, giá, mã tham chiếu và CTA bằng **văn bản HTML thật**.
- Soạn mẫu email chịu lỗi khi ảnh từ xa bị chặn, CSS bị lược hoặc font thay thế.
- Hiểu giới hạn của `alt`, background image, animated GIF, ảnh chứa chữ và QR code.
- Viết bản `text/plain` độc lập cho email đa phần (*multipart/alternative*).
- Kiểm thử ảnh bật/tắt, liên kết, màn hình nhỏ, công nghệ hỗ trợ và các email client khác nhau.

## 1. HTML email không có điều kiện hiển thị giống trang web

Một trang web thường được người dùng mở trong trình duyệt, nơi tác giả có thể chủ động kiểm tra phần lớn cơ chế tải tài nguyên và JavaScript. HTML email lại được trình bày bởi những ứng dụng khác nhau như webmail, chương trình trên máy tính và ứng dụng điện thoại.

Mỗi email client có thể:

- Chặn hoặc hoãn **ảnh từ xa** vì quyền riêng tư, bảo mật hoặc tiết kiệm dữ liệu.
- Thay đổi, loại bỏ hoặc diễn giải khác một phần HTML/CSS.
- Sử dụng công cụ dựng nội dung riêng, không tương đương một trình duyệt hiện đại đầy đủ.
- Hiển thị ảnh, vùng ảnh lỗi hoặc văn bản `alt` theo những cách khác nhau.
- Thay màu, font, độ rộng hoặc cách trình bày trong chế độ tối.
- Cho phép người dùng tự chọn tải hoặc không tải ảnh.

Vì thế, phương pháp thiết kế “ảnh đẹp trước, nội dung nằm hoàn toàn trong ảnh, rồi hy vọng alt xuất hiện khi ảnh bị chặn” **không đủ đáng tin cậy**.

**Mục tiêu thực tế:** Người nhận phải hiểu **email nói về việc gì, cần làm gì và đến đâu để thực hiện** ngay cả khi không một ảnh từ xa nào xuất hiện.

## 2. Hình ảnh được tải và hiển thị theo cơ chế riêng

Trong email HTML:

```html
<img
  src="https://example.org/email/lesson-banner.png"
  alt="Ảnh minh họa bài học HTML"
  width="600"
  height="240"
>
```

Các thành phần có chức năng riêng:

| Thuộc tính | Vai trò | Không nên hiểu thành |
| --- | --- | --- |
| `src` | Địa chỉ nguồn ảnh. | Bảo đảm email client sẽ tải hoặc hiển thị ảnh. |
| `alt` | Văn bản thay thế theo **mục đích ảnh**. | Lời hứa rằng văn bản chắc chắn sẽ hiện khi ảnh bị chặn. |
| `width`/`height` | Kích thước dự kiến của ảnh; hỗ trợ bố cục. | Bảo đảm đủ không gian hiển thị toàn bộ `alt`. |
| `style` | Gợi ý trình bày, tùy mức hỗ trợ của client. | Cơ chế thay thế bắt buộc cho nội dung chữ. |
| `title` | Thông tin phụ trong những môi trường hỗ trợ. | Thay thế `alt` hay một nút/link rõ ràng. |

Địa chỉ `https://example.org/...` trong bài là **URL minh họa**, không phải tài nguyên email thật đã được xuất bản. Muốn gửi email thực tế, phải thay bằng URL HTTPS của tài nguyên được phép truy cập và kiểm tra trên email client mục tiêu.

## 3. Điều gì xảy ra khi client chặn ảnh?

Khi ảnh không được tải, người nhận có thể thấy một trong các tình huống:

1. Vùng trắng hoặc khung có biểu tượng ảnh.
2. Một phần văn bản `alt`.
3. Văn bản `alt` bị cắt do khung quá nhỏ.
4. Không thấy cả ảnh lẫn văn bản thay thế ở vị trí mong đợi.
5. Chỉ thấy nội dung HTML khác của email.

Trình đọc màn hình có thể sử dụng `alt` nếu cấu trúc được ứng dụng giữ lại và diễn giải đúng, nhưng cũng cần thử tổ hợp email client/công nghệ hỗ trợ cụ thể.

**Không được thiết kế nghiệp vụ dựa trên giả định “ảnh bị chặn thì `alt` luôn xuất hiện đầy đủ”.** Đặc biệt, nếu ngày giờ của lớp chỉ nằm trong `alt` của một banner, email có thể không cho người dùng nhìn màn hình biết ngày giờ khi ảnh bị chặn.

Cách vững hơn là đặt thông tin thiết yếu **bên ngoài `<img>`**, dưới dạng text node có thể đọc, chọn và phóng to.

## 4. `alt` là văn bản thay thế theo **vai trò**, không theo tên tệp

Ví dụ không tốt:

```html
<img
  src="https://example.org/email/hero-v3-final.png"
  alt="hero-v3-final.png"
>
```

Tên file không nói ảnh đóng góp gì cho người đọc.

Ví dụ tốt hơn nếu ảnh minh họa một thao tác chưa được diễn giải ở phần chữ:

```html
<img
  src="https://example.org/email/form-example.png"
  alt="Biểu mẫu HTML có nhãn Email nằm ngay trước ô nhập"
>
```

`alt` mô tả **thông tin cần hiểu**, không bắt buộc kể ra màu sắc, kích thước hoặc loại tệp. Chỉ kể những chi tiết thị giác có liên quan tới mục đích email.

Một câu hỏi hữu ích: **Nếu ảnh không xuất hiện, người nhận cần biết điều gì để hiểu hoặc thực hiện công việc?** Câu trả lời giúp quyết định nội dung `alt` hoặc xem ảnh có thật sự chỉ là trang trí.

## 5. Bảng quyết định nhanh theo vai trò ảnh

| Vai trò ảnh | Cách viết `alt` thường phù hợp | Có cần văn bản HTML ngoài ảnh? |
| --- | --- | --- |
| Ảnh trang trí thuần túy | `alt=""` | Nội dung chính phải tự đủ nghĩa. |
| Ảnh minh họa có thông tin ngắn | Mô tả ngắn ý nghĩa quan trọng. | Nên có diễn giải nếu thông tin thiết yếu. |
| Logo là nơi duy nhất có tên đơn vị | Tên thương hiệu/đơn vị, không cần chữ “logo” máy móc. | Có thể thêm tên bằng text để chống chặn ảnh. |
| Logo kèm tên đơn vị đã có bằng text | Thường `alt=""` để tránh lặp. | Tên đơn vị đã hiện bằng text. |
| Ảnh là nội dung duy nhất của link | `alt` mô tả **đích/hành động** của link. | Nên có link chữ thay thế cho email image-off. |
| Ảnh banner chứa ngày giờ/giá | `alt` ngắn có thể phản ánh nội dung, nhưng không đủ thay text HTML. | **Có**: ngày giờ/giá/điều kiện bằng text thật. |
| Biểu đồ nhiều số liệu | `alt` tóm tắt xu hướng/chức năng. | **Có**: bảng/mô tả đầy đủ gần ảnh hoặc liên kết. |
| QR code | `alt` nói mục đích, không chỉ “QR”. | **Có**: đường link hoặc mã được cấp theo chính sách. |
| Icon cạnh chữ cùng ý nghĩa | `alt=""` nếu hoàn toàn lặp/thuần trang trí. | Chữ cạnh icon là nội dung chính. |
| Ảnh chứa nút “Đăng ký” | `alt` nếu vẫn là link chỉ chứa ảnh; tốt hơn dùng CTA chữ. | **Có**: liên kết HTML thật, đọc được khi ảnh tắt. |

Đây là **quy tắc biên tập theo vai trò**, không phải bảng gắn cứng theo tên loại ảnh. Cùng một bức ảnh có thể cần `alt` khác nhau trong những email có mục tiêu khác nhau.

## 6. Ảnh trang trí: dùng `alt=""`

Một ảnh đường phân cách hoặc họa tiết không truyền đạt thông tin:

```html
<p>Chào mừng bạn đến với bài HTML cơ bản.</p>

<img
  src="https://example.org/email/decorative-line.png"
  alt=""
  width="560"
  height="16"
>

<p>Bài này hướng dẫn cách dùng thẻ và thuộc tính.</p>
```

`alt=""` là văn bản thay thế **rỗng có chủ đích**, giúp công nghệ hỗ trợ không phải đọc một lời mô tả vô ích.

Phân biệt:

- `alt=""`: tác giả xác định ảnh **không có thông tin hoặc chức năng riêng** trong ngữ cảnh đó.
- **Thiếu thuộc tính `alt`**: không thể khẳng định tác giả muốn ảnh trang trí; một số ứng dụng/công nghệ hỗ trợ có thể cố đọc tên tệp hoặc URL.
- `alt=" "`: chuỗi có khoảng trắng, không phải cách rõ ràng để biểu đạt ý nghĩa rỗng.
- `alt="ảnh trang trí"`: đưa một thông báo thừa vào luồng đọc.

Trong email client, dù `alt=""`, một vùng ảnh bị chặn có thể vẫn xuất hiện dưới dạng khung/icon theo cách phần mềm xử lý. Điều đó **không làm `alt=""` trở nên sai về ngữ nghĩa**. Cần kiểm tra bố cục ảnh-tắt riêng.

## 7. Ảnh cung cấp thông tin: mô tả thông tin chứ không chỉ nói “ảnh”

Giả sử email học HTML có một ảnh minh họa cấu trúc biểu mẫu. Nếu phần chữ chưa giải thích điều quan trọng, `alt` nên chuyển tải ý đó:

```html
<p>
  Nhãn giúp người dùng xác định mục đích của ô nhập.
</p>

<img
  src="https://example.org/email/label-example.png"
  alt="Nhãn Email liên kết với ô nhập email trong một biểu mẫu"
  width="560"
  height="260"
>
```

So sánh:

| `alt` | Đánh giá |
| --- | --- |
| `"ảnh"` | Không cho biết thông tin. |
| `"hình minh họa"` | Không mô tả mục đích. |
| `"form.png"` | Chỉ là tên file. |
| `"Biểu mẫu có nhãn Email liên kết với ô nhập email"` | Truyền được ý chính của ví dụ. |

Không cần luôn bắt đầu bằng “Ảnh về…”. Công nghệ hỗ trợ thường đã có thông tin đây là một ảnh; mô tả nên tập trung vào **nội dung**.

Nếu nội dung vừa quan trọng vừa dài, **không cố nhồi toàn bộ bài học vào `alt`**. Hãy giải thích bằng đoạn văn và dùng `alt` ngắn gọn.

## 8. Ảnh trùng thông tin với văn bản bên cạnh

Giả sử email đã ghi:

```html
<h2>Buổi thực hành về biểu mẫu HTML</h2>
<p>Chủ đề: viết label đúng cách cho input.</p>
```

Ngay sau đó là banner chỉ lặp hai dòng này:

```html
<img
  src="https://example.org/email/forms-banner.png"
  alt=""
  width="560"
  height="220"
>
```

Nếu banner **chỉ trang trí/lặp đúng thông điệp đã được thể hiện đầy đủ** ở văn bản, `alt=""` là lựa chọn hợp lý để không đọc lặp.

Ngược lại, nếu banner thể hiện một quy trình mà văn bản chưa diễn giải, hãy viết `alt` ngắn mô tả ý nghĩa đó hoặc bổ sung mô tả bằng văn bản ngoài ảnh.

**Không có một `alt` vĩnh viễn đúng cho mọi lần tái sử dụng cùng tệp ảnh.** Phải xét **ngữ cảnh xung quanh**.

## 9. Logo: thông tin nhận diện hay trang trí lặp?

Trường hợp **logo là nơi duy nhất thể hiện tên đơn vị**:

```html
<img
  src="https://example.org/email/hoc-html-logo.png"
  alt="Học HTML"
  width="140"
  height="48"
>
```

`alt` chứa tên đơn vị, không bắt buộc ghi “Logo Học HTML” nếu từ “logo” không cần thiết để hiểu.

Trường hợp **tên đơn vị đã có ở chữ thật**:

```html
<p><strong>Học HTML</strong></p>

<img
  src="https://example.org/email/hoc-html-logo.png"
  alt=""
  width="140"
  height="48"
>
```

Nếu logo chỉ lặp tên và không thực hiện chức năng riêng, `alt=""` có thể phù hợp.

**Ngoại lệ quan trọng:** Nếu logo là **một liên kết chỉ chứa ảnh**, vai trò ảnh lúc đó còn là **tên truy cập của link**. Không thể mặc định dùng `alt=""` nếu kết quả tạo ra một link không có tên. Phần tiếp theo bàn về ảnh liên kết.

## 10. Ảnh trong liên kết: `alt` mô tả **hành động hoặc đích**

Ví dụ email có một ảnh duy nhất để mở giáo trình:

```html
<a href="https://example.org/khoa-hoc/html/chuong-1">
  <img
    src="https://example.org/email/open-chapter.png"
    alt="Mở chương 1: Cấu trúc tài liệu HTML"
    width="240"
    height="64"
  >
</a>
```

Với ảnh dùng làm **nội dung duy nhất của link**, `alt` là một phần quan trọng trong cách đặt tên liên kết. “Nút màu xanh có mũi tên trắng” không hữu ích bằng “Mở chương 1”.

Sai về chức năng:

```html
<a href="https://example.org/khoa-hoc/html/chuong-1">
  <img
    src="https://example.org/email/open-chapter.png"
    alt=""
  >
</a>
```

Trong tình huống **link chỉ chứa ảnh**, `alt=""` có thể khiến liên kết không có tên truy cập hữu ích khi công nghệ hỗ trợ xử lý nội dung.

**Tốt hơn cho HTML email:** Tránh biến **CTA chính thành ảnh duy nhất**; dùng link chữ thật để nó vẫn hiển thị được khi client chặn ảnh.

## 11. CTA dạng văn bản HTML thay vì nút chỉ là ảnh

Một lời mời đăng ký không nên phụ thuộc vào banner hoặc ảnh nút.

Cách không bền vững:

```html
<a href="https://example.org/khoa-hoc/html">
  <img
    src="https://example.org/email/dang-ky-ngay.png"
    alt="Xem thông tin khóa HTML"
    width="220"
    height="52"
  >
</a>
```

`alt` tốt hơn một link ảnh không có tên, nhưng **chưa bảo đảm người dùng nhìn màn hình có CTA rõ ràng khi ảnh bị chặn**.

Cách nền tảng:

```html
<p>
  <a
    href="https://example.org/khoa-hoc/html"
    style="display:inline-block;padding:12px 20px;
           background-color:#174ea6;color:#ffffff;
           text-decoration:underline;font-weight:bold;"
  >
    Xem thông tin khóa HTML
  </a>
</p>
```

Nếu client bỏ phần lớn CSS, người dùng vẫn có **văn bản link thật** với `href`. Màu nền và padding chỉ là trình bày.

Khi dùng table-based email và muốn nút bền vững hơn trong nhiều email client, có thể đặt link chữ trong ô bảng trình bày. **Dù dùng bảng hay CSS, nội dung của link phải là văn bản HTML**, không phải chỉ ảnh.

## 12. Nếu ảnh liên kết đi kèm một link chữ cùng chức năng

Ví dụ:

```html
<a href="https://example.org/khoa-hoc/html">
  <img
    src="https://example.org/email/html-preview.png"
    alt=""
    width="280"
    height="140"
  >
  <span>Xem thông tin khóa HTML</span>
</a>
```

Trong cùng một link, văn bản `Xem thông tin khóa HTML` đã cung cấp tên/đích; nếu ảnh chỉ minh họa, `alt=""` giúp tránh đọc lặp.

Tuy nhiên, khi HTML email được dựng theo bảng hoặc các client xử lý thành phần inline khác nhau, cần kiểm tra **vùng bấm, tên liên kết và thứ tự đọc** thực tế. Có thể tách ảnh minh họa và link chữ thành hai thành phần nếu như vậy dễ bảo trì hơn.

Không tạo hai link cạnh nhau cùng đích với tên quá giống nhau một cách vô ý nếu điều đó làm người dùng bàn phím phải đi qua quá nhiều mục trùng lặp. Có thể chấp nhận khi bố cục/khả năng sử dụng có lý do rõ, nhưng nên kiểm thử.

## 13. Ảnh chứa chữ: giữ chữ quan trọng bên ngoài ảnh

Banner có dòng:

```text
Buổi học HTML dành cho người mới
19:00 ngày 20/04/2027 (UTC+07:00)
Xem chương trình
```

Nếu mọi dòng chỉ được raster hóa trong file PNG, người dùng chặn ảnh **không đọc được** nội dung cốt lõi, dù có `alt` dài.

Cách nên làm:

```html
<h1>Buổi học HTML dành cho người mới</h1>

<p>
  Thời gian minh họa:
  <strong>19:00 ngày 20/04/2027 (UTC+07:00)</strong>.
</p>

<p>
  <a href="https://example.org/khoa-hoc/html/chuong-trinh">
    Xem chương trình học
  </a>
</p>

<img
  src="https://example.org/email/workshop-art.png"
  alt=""
  width="560"
  height="220"
>
```

Ở đây, banner chỉ **bổ trợ trình bày**; tiêu đề, ngày giờ và CTA đã là text thật nên `alt=""` có thể phù hợp nếu ảnh không bổ sung thông tin.

**Ngày giờ và URL trong ví dụ là dữ liệu giả định để học cách viết email**, không phải thông báo về một sự kiện có thật. Với email thực tế, hệ thống gửi phải xác minh thông tin nguồn trước khi tạo nội dung.

## 14. Thông tin quan trọng phải độc lập với ảnh

Trong email học tập, nhóm thông tin cần kiểm tra bao gồm:

- **Mục đích email:** thông báo lớp, hướng dẫn, xác nhận, thay đổi lịch.
- **Người/đơn vị gửi:** tên bằng văn bản, không chỉ logo.
- **Thông tin thời gian:** ngày, giờ, múi giờ và tình trạng thay đổi.
- **Địa điểm/hình thức:** địa chỉ hoặc link họp thật nếu được phép chia sẻ.
- **Giá và điều kiện:** số tiền, đơn vị, thời hạn, điều kiện áp dụng nếu có.
- **Dữ liệu giao dịch:** mã đăng ký, trạng thái được máy chủ xác nhận, bước tiếp theo.
- **Lời kêu gọi hành động:** link chữ thật với đích đúng.
- **Thông tin hỗ trợ:** hướng dẫn, liên hệ hoặc cách xem nội dung trực tuyến nếu phù hợp.

**Đừng chỉ đưa những dòng này vào `alt` của một banner dài.** Văn bản HTML thật cho phép đọc, sao chép, phóng to, tìm kiếm và xuất hiện trong các tình huống tắt ảnh, dù client có hiển thị alt hay không.

## 15. Tránh mâu thuẫn giữa ảnh và văn bản

Một lỗi khác: ảnh banner vẫn ghi “19:00” nhưng đoạn văn HTML đã cập nhật thành “20:00”. Nếu ảnh hiện, người đọc nhận hai giờ khác nhau; nếu ảnh bị chặn, họ lại nhận một giờ khác.

Giải pháp:

1. Dữ liệu **ngày/giờ/giá/mã** phải có **nguồn chính thức**.
2. Ưu tiên **một vị trí văn bản HTML có thẩm quyền** cho dữ liệu quan trọng.
3. Nếu đồ họa cũng chứa dữ liệu đó, phải tạo/tái xuất bản ảnh từ **cùng phiên bản dữ liệu**.
4. Khi nội dung thay đổi, kiểm tra đồng thời ảnh, `alt`, preheader, body HTML và bản text/plain.
5. Nếu ảnh chỉ cần trang trí, **không in lại dữ liệu thời gian nhạy cảm** lên ảnh để giảm nguy cơ mâu thuẫn.

**HTML email đã gửi không thể được “sửa trực tiếp” trong hộp thư người nhận theo cách một trang web được cập nhật.** Những số liệu nhạy cảm với thời gian phải được xác minh ngay lúc gửi, có mốc/điều kiện rõ và không hứa chắc trạng thái sẽ còn đúng khi người nhận mở email sau nhiều ngày.

## 16. Ví dụ email mời học: nội dung thiết yếu là text

Giả sử đây là thư mời **minh họa**, với thông tin ví dụ do người soạn cung cấp:

- Tên nội dung: **Giới thiệu HTML ngữ nghĩa**.
- Thời gian: **19:00 ngày 20/04/2027 (UTC+07:00)**.
- Hình thức: **trực tuyến**.
- Link chương trình: `https://example.org/khoa-hoc/html/chuong-trinh`.
- Ảnh banner chỉ có mục đích nhận diện/trang trí.

Nội dung HTML chính:

```html
<h1>Giới thiệu HTML ngữ nghĩa</h1>

<p>Xin chào,</p>

<p>
  Bạn được mời xem chương trình buổi học minh họa
  về cấu trúc tài liệu và khả năng tiếp cận.
</p>

<p>
  <strong>Thời gian:</strong>
  19:00 ngày 20/04/2027 (UTC+07:00).
</p>

<p><strong>Hình thức:</strong> Trực tuyến.</p>

<p>
  <a href="https://example.org/khoa-hoc/html/chuong-trinh">
    Xem chương trình học
  </a>
</p>

<img
  src="https://example.org/email/html-decorative-banner.png"
  alt=""
  width="560"
  height="180"
>
```

Nếu ảnh bị chặn hoàn toàn, người nhận vẫn biết **chủ đề, thời gian, hình thức và nơi xem thêm**.

Không có trường hợp nào nên đặt dữ liệu ngày giờ này **chỉ trong hình** để “email đẹp hơn”.

## 17. Mẫu HTML email đầy đủ có bảng trình bày

Các ứng dụng email hỗ trợ HTML/CSS không đồng nhất; nhiều template dùng **bảng trình bày** để tăng tính tương thích bố cục. Ví dụ dưới đây là một mẫu giáo dục đơn giản, cố ý ưu tiên nội dung chữ và dùng CSS inline để nhiều client có cơ hội giữ định dạng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Giới thiệu HTML ngữ nghĩa</title>
</head>
<body style="margin:0;padding:0;background:#f3f5f7;
             color:#222222;font-family:Arial,sans-serif;">
  <table
    role="presentation"
    border="0"
    cellpadding="0"
    cellspacing="0"
    width="100%"
    style="border-collapse:collapse;background:#f3f5f7;"
  >
    <tr>
      <td align="center" style="padding:24px 12px;">
        <table
          role="presentation"
          border="0"
          cellpadding="0"
          cellspacing="0"
          width="600"
          style="border-collapse:collapse;
                 max-width:100%;background:#ffffff;"
        >
          <tr>
            <td style="padding:24px;">
              <p style="margin:0 0 8px;">
                <strong>Học HTML</strong>
              </p>

              <h1 style="margin:0 0 16px;font-size:24px;
                         line-height:1.3;">
                Giới thiệu HTML ngữ nghĩa
              </h1>

              <p style="margin:0 0 16px;line-height:1.5;">
                Khám phá cấu trúc trang và cách viết HTML
                có thể tiếp cận.
              </p>

              <img
                src="https://example.org/email/html-decorative-banner.png"
                alt=""
                width="552"
                height="180"
                style="display:block;max-width:100%;
                       height:auto;border:0;"
              >

              <p style="margin:20px 0 8px;line-height:1.5;">
                <strong>Thời gian minh họa:</strong>
                19:00 ngày 20/04/2027 (UTC+07:00).
              </p>

              <p style="margin:0 0 20px;line-height:1.5;">
                <strong>Hình thức:</strong> Trực tuyến.
              </p>

              <p style="margin:0 0 20px;">
                <a
                  href="https://example.org/khoa-hoc/html/chuong-trinh"
                  style="display:inline-block;
                         padding:12px 18px;
                         background:#174ea6;color:#ffffff;
                         text-decoration:underline;
                         font-weight:bold;"
                >
                  Xem chương trình học
                </a>
              </p>

              <p style="margin:0;line-height:1.5;">
                Nếu liên kết không mở được, xem tại:
                <a href="https://example.org/khoa-hoc/html/chuong-trinh">
                  https://example.org/khoa-hoc/html/chuong-trinh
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

**Những điểm cần kiểm tra:**

- `role="presentation"` mô tả các bảng chỉ làm nhiệm vụ bố cục, **không phải bảng dữ liệu**. Mức hỗ trợ của email client/công nghệ hỗ trợ khác nhau; thử thứ tự đọc.
- `<h1>`, `<p>`, `<strong>` và `<a>` là nội dung/điều hướng **thật**.
- Banner dùng `alt=""` vì không chứa thông tin riêng ngoài nội dung đã viết.
- CTA chính có **chữ trong `<a>`** và `href` tuyệt đối.
- Nếu CSS bị lược, nội dung chính vẫn có trong HTML, nhưng bố cục thực tế cần được kiểm tra.
- Kích thước 600px là một lựa chọn bố cục minh họa, **không phải chuẩn bắt buộc** cho mọi client.
- Tài nguyên và đường dẫn `example.org` là mẫu minh họa, cần thay bằng tài nguyên/URL thật trước khi gửi.

## 18. CSS email là phần hỗ trợ, không phải nơi chứa thông tin

Email CSS có thể bị lược bớt, không hỗ trợ hoặc bị thay đổi bởi chế độ hiển thị của client.

Không nên đặt nội dung chính như:

```css
.hero::after {
  content: "Học HTML ngày 20/04/2027, 19:00";
}
```

Rủi ro:

- Nếu CSS bị loại bỏ, **dữ kiện biến mất**.
- Nội dung tạo bởi CSS không phải nền tảng đáng tin cậy để người dùng công nghệ hỗ trợ luôn nhận được thông tin.
- Nếu CSS và HTML được cập nhật không đồng thời, hai bản có thể mâu thuẫn.

Nên đặt thời gian trong HTML:

```html
<p>
  <strong>Thời gian:</strong>
  19:00 ngày 20/04/2027 (UTC+07:00).
</p>
```

CSS chỉ điều chỉnh kích thước chữ, màu, khoảng cách hoặc nền.

## 19. Ảnh nền CSS không có `alt` như `<img>`

Trong email, có thể dùng background image để trang trí:

```html
<td
  style="background-image:
         url('https://example.org/email/bg-pattern.png');
         background-color:#edf2fa;"
>
  <h2>Nội dung buổi học</h2>
  <p>HTML, DOM và khả năng tiếp cận.</p>
</td>
```

Ở đây:

- Ảnh nền không có thuộc tính `alt` như `<img>`.
- Nếu ảnh nền không tải hoặc CSS bị bỏ, chữ trong `<h2>` và `<p>` **vẫn còn**.
- `background-color` cung cấp nền dự phòng khi được hỗ trợ.
- Màu chữ và nền cần có **độ tương phản đủ đọc**, cả trong trường hợp nền thay đổi.

Không dùng ảnh nền chứa **thời gian, mã thanh toán hoặc CTA chính**, vì ảnh có thể biến mất mà không có văn bản thay thế tương ứng.

Với những client cần kỹ thuật nền đặc thù, việc thêm mã tương thích phải được kiểm thử; không lấy sự hiện diện của một giải pháp nền riêng làm lý do loại bỏ văn bản HTML thật.

## 20. Ảnh phức tạp: `alt` ngắn và mô tả dài ở văn bản

Giả sử email có biểu đồ cột so sánh tỷ lệ hoàn thành ba bài HTML:

- Bài 1: 60%.
- Bài 2: 75%.
- Bài 3: 90%.

Đây là dữ liệu **giả định cho bài học**.

Nếu chỉ viết:

```html
<img
  src="https://example.org/email/completion-chart.png"
  alt="Biểu đồ"
>
```

người nhận không biết kết quả nào quan trọng.

Một cách tốt hơn:

```html
<p>
  Tỷ lệ hoàn thành tăng từ 60% ở bài 1 lên
  90% ở bài 3.
</p>

<img
  src="https://example.org/email/completion-chart.png"
  alt="Biểu đồ cho thấy tỷ lệ hoàn thành tăng qua ba bài"
  width="560"
  height="260"
>

<table border="1" cellpadding="6" cellspacing="0">
  <caption>Tỷ lệ hoàn thành theo bài</caption>
  <tr>
    <th scope="col">Bài</th>
    <th scope="col">Tỷ lệ</th>
  </tr>
  <tr><td>Bài 1</td><td>60%</td></tr>
  <tr><td>Bài 2</td><td>75%</td></tr>
  <tr><td>Bài 3</td><td>90%</td></tr>
</table>
```

**Khác biệt quan trọng:** Bảng ở đây là **bảng dữ liệu** nên dùng heading `<th>` và có thể có `<caption>`; không gắn `role="presentation"` lên bảng thông tin thật.

Một số email client có thể làm thay đổi cách trình bày/đọc bảng, nên cần kiểm thử. Nếu bảng bị ảnh hưởng nghiêm trọng, có thể viết thêm mô tả dạng câu hoặc danh sách văn bản ngắn để đảm bảo thông tin không phụ thuộc vào định dạng bảng.

## 21. QR code: cần đường truy cập thay thế thực sự

QR code có thể dùng để mở tài liệu, xem vé tham dự hoặc xác minh ở một điểm dịch vụ.

Chỉ đưa ảnh:

```html
<img
  src="https://example.org/email/qr-example.png"
  alt="Mã QR"
>
```

không giúp người dùng chặn ảnh hoặc không thể quét mã thực hiện hành động.

Ví dụ tốt hơn khi QR chỉ dùng để mở **trang công khai**:

```html
<p>
  Bạn có thể quét mã QR để mở bài học, hoặc
  <a href="https://example.org/khoa-hoc/html/chuong-1">
    mở chương 1 bằng liên kết
  </a>.
</p>

<img
  src="https://example.org/email/qr-example.png"
  alt="Mã QR mở trang chương 1 về cấu trúc HTML"
  width="160"
  height="160"
>
```

Nếu QR chứa **mã vé cá nhân, token đăng nhập hoặc thông tin nhạy cảm**, không sao chép vô điều kiện dữ liệu đó vào `alt` hoặc một URL công khai. Cần phương thức thay thế an toàn theo hệ thống, có xác thực phù hợp.

Bài học ở đây là **không biến mã quét thành con đường duy nhất** nếu người nhận có thể không xem được ảnh hoặc không có thiết bị thứ hai để quét.

## 22. Ảnh biểu tượng nhỏ và icon mạng xã hội

Một hàng icon với link:

```html
<a href="https://example.org/cong-dong">
  <img
    src="https://example.org/email/community-icon.png"
    alt="Mở cộng đồng học HTML"
    width="32"
    height="32"
  >
</a>
```

Vì ảnh là **nội dung duy nhất của liên kết**, `alt` mô tả đích hoặc hành động.

Nếu thêm link chữ:

```html
<p>
  Tham gia
  <a href="https://example.org/cong-dong">
    cộng đồng học HTML
  </a>.
</p>
```

thì icon có thể chỉ còn là **trang trí** nếu được đặt bên ngoài link hoặc trong cùng link đã có tên rõ.

Đối với icon trạng thái như dấu tích xanh, dấu cảnh báo hoặc dấu sao, hỏi: **màu/biểu tượng có truyền đạt điều mà văn bản chưa nói không?** Nếu dấu tích là chỉ báo “đã xác nhận”, nội dung quan trọng này cần xuất hiện bằng chữ HTML, không chỉ là màu xanh hoặc ảnh icon.

## 23. Animated GIF: thông tin cốt lõi không nằm ở khung hình sau

Một số email sử dụng GIF động để minh họa các bước:

```text
Khung 1: Mở biểu mẫu
Khung 2: Nhập email
Khung 3: Chọn Gửi
```

Các client có thể hỗ trợ ảnh động theo cách khác nhau; một số môi trường có thể chỉ hiển thị khung hình đầu hoặc không phát GIF như dự kiến.

Không được đặt **bước quan trọng duy nhất** ở khung hình cuối. Cung cấp mô tả bằng chữ:

```html
<ol>
  <li>Mở biểu mẫu đăng ký.</li>
  <li>Nhập địa chỉ email hợp lệ.</li>
  <li>Kiểm tra thông tin rồi chọn Gửi.</li>
</ol>

<img
  src="https://example.org/email/form-steps.gif"
  alt="Minh họa ba bước mở biểu mẫu, nhập email và gửi"
  width="560"
  height="280"
>
```

`alt` ở đây tóm tắt mục đích của GIF; danh sách bên ngoài chứa **đầy đủ các bước** và vẫn đọc được nếu ảnh hoặc chuyển động bị chặn.

Nếu hoạt ảnh chỉ trang trí sau danh sách đầy đủ, `alt=""` cũng có thể hợp lý để tránh lặp. Chọn theo ngữ cảnh, không có một quy tắc cố định cho mọi GIF.

## 24. Giới hạn của ảnh thay văn bản HTML

Ảnh chứa chữ có thể khó:

- Phóng to mà vẫn sắc nét.
- Chọn/sao chép văn bản.
- Hiển thị khi người nhận chặn ảnh hoặc tiết kiệm dữ liệu.
- Đổi font/màu theo nhu cầu đọc.
- Tương thích với chế độ tối.
- Cập nhật nhất quán khi thay thời gian hoặc giá.
- Được đọc chính xác bởi công nghệ hỗ trợ.

Nếu cần một dòng tiêu đề đẹp, ưu tiên:

```html
<h1 style="font-family:Arial,sans-serif;
           font-size:26px;line-height:1.3;">
  Học HTML theo từng ví dụ
</h1>
```

Thay vì một ảnh PNG chứa toàn bộ câu tiêu đề và chỉ có:

```html
<img
  src="https://example.org/email/title.png"
  alt="Học HTML theo từng ví dụ"
>
```

Trường hợp thật sự cần chữ trong ảnh, hãy **đặt lại nội dung thiết yếu trong văn bản HTML**; có thể dùng `alt` tương ứng với mục đích ảnh, nhưng đừng coi nó là bản sao duy nhất.

## 25. Nên viết `alt` ngắn đến mức nào?

Không có một giới hạn ký tự cứng áp dụng cho mọi ảnh trong mọi email client. Nguyên tắc hữu ích:

1. **Ngắn gọn**, ưu tiên mục đích quan trọng nhất.
2. Không viết một đoạn dài thay toàn bộ nội dung thư.
3. Không nhồi danh sách từ khóa quảng cáo.
4. Không lặp “ảnh của…” khi không cần.
5. Nếu cần trình bày nhiều con số hoặc hướng dẫn, dùng **HTML text/bảng/danh sách** bên ngoài.

Ví dụ:

```html
<img
  src="https://example.org/email/label-example.png"
  alt="Nhãn Email gắn với ô nhập email"
>
```

Tốt hơn:

```html
<img
  src="https://example.org/email/label-example.png"
  alt="Đây là một hình ảnh minh họa rất đẹp về
       các thành phần của một biểu mẫu trong
       ứng dụng của chúng tôi..."
>
```

**Nội dung `alt` không nên là lời quảng cáo độc lập** mà người đọc bị buộc nghe khi đi qua ảnh; nó cần bám sát **chức năng hoặc thông tin thực** của ảnh.

## 26. Khi nào dùng `alt=""`, khi nào không?

Bảng tình huống:

| Tình huống | Quyết định |
| --- | --- |
| Một đường phân cách trang trí | `alt=""`. |
| Ảnh sản phẩm có đặc điểm người mua cần nhận biết, chưa được mô tả ở text | `alt` diễn tả đặc điểm quan trọng; thông tin mua hàng vẫn ở text. |
| Ảnh sản phẩm chỉ trùng với tên và mô tả đủ ở ngay bên cạnh | Có thể `alt=""` nếu thật sự không thêm thông tin. |
| Ảnh logo là tên duy nhất của tổ chức | `alt` là tên tổ chức. |
| Ảnh logo đã có tên tổ chức đầy đủ bằng text, không là link | Thường `alt=""`. |
| Icon là nội dung duy nhất của một link | `alt` nói đích/hành động. |
| Icon nằm cạnh link chữ cùng đích trong cùng một link | Có thể `alt=""` nếu ảnh chỉ trang trí. |
| Banner chỉ lặp tiêu đề, ngày giờ, CTA đã có bằng text | `alt=""` khi không mang ý nghĩa bổ sung. |
| Sơ đồ nhiều bước quan trọng | `alt` ngắn, cộng hướng dẫn chi tiết bằng text. |

Nếu phân vân, hãy đọc email **như thể ảnh không tồn tại**. Nếu nội dung vẫn đầy đủ và ảnh không thêm ý nghĩa, `alt=""` thường đúng. Nếu không, bổ sung **ý nghĩa thiếu** — nhưng có thể cần văn bản ngoài ảnh chứ không chỉ `alt`.

## 27. HTML đúng ngữ nghĩa vẫn quan trọng trong email

Tùy email client, nhiều thẻ HTML ngữ nghĩa có thể được giữ, diễn giải khác nhau hoặc bị thay đổi; nhưng tác giả vẫn nên bắt đầu với cấu trúc dễ hiểu:

- Heading mô tả mục đích nội dung.
- Đoạn văn cho diễn giải.
- Danh sách cho các bước.
- Link `<a href>` thật cho hành động.
- Bảng dữ liệu nếu thực sự có dữ liệu cần so sánh.
- `alt` cho ảnh.
- Ngôn ngữ phù hợp với người nhận, ví dụ `<html lang="vi">` trong HTML email.

Cấu trúc này giúp email vẫn có **thứ tự đọc hợp lý** khi CSS không hoạt động. Với bảng trình bày, `role="presentation"` là một cách mô tả ý định, nhưng phải kiểm thử hỗ trợ thực tế và tránh dùng nó trên bảng dữ liệu.

Không nên dựa vào JavaScript trong email để chuyển ảnh sang văn bản dự phòng. Phần lớn email client giới hạn script vì an toàn; **nội dung chính cần có sẵn trong HTML gửi đi**.

## 28. Bản `text/plain` phải là một thông điệp độc lập

Nhiều email được gửi theo cấu trúc MIME **`multipart/alternative`**, chứa hai lựa chọn biểu diễn cùng thông điệp:

- `text/plain`: bản văn bản thuần.
- `text/html`: bản HTML có cấu trúc, link và ảnh.

Ví dụ bản text/plain của thư mời giả định:

```text
HỌC HTML — GIỚI THIỆU HTML NGỮ NGHĨA

Xin chào,

Bạn được mời xem chương trình học về cấu trúc tài liệu
và khả năng tiếp cận.

Thời gian minh họa: 19:00 ngày 20/04/2027 (UTC+07:00).
Hình thức: Trực tuyến.

Xem chương trình:
https://example.org/khoa-hoc/html/chuong-trinh

Đây là thông tin giả định dùng để minh họa HTML email.
```

Bản này **không chứa `<img>`** nhưng vẫn đủ mục đích, thời gian và link. Trong hệ thống gửi thực tế, hai bản phải được tạo **từ cùng dữ liệu nội dung đã kiểm chứng**, không cập nhật HTML rồi bỏ quên plain text.

**Lưu ý:** Việc gửi `multipart/alternative` do máy chủ/nhà cung cấp gửi email đảm nhiệm; viết hai đoạn trong một file HTML không tự tạo MIME multipart.

## 29. Đồng bộ `text/plain` với HTML và ảnh

Một lỗi khó phát hiện:

```text
HTML body:    Lớp bắt đầu 19:00
Banner image: Lớp bắt đầu 20:00
Plain text:   Lớp bắt đầu 18:00
```

Khi người nhận dùng mỗi client/chế độ khác nhau, họ thấy ba lời hẹn mâu thuẫn.

Quy trình tốt hơn:

```text
Dữ liệu đã xác minh (thời gian, đích URL, nội dung)
                    |
          +---------+---------+
          |                   |
      Render HTML         Render text/plain
          |
     Render đồ họa bổ trợ
     (nếu thật sự cần)
                    |
                    v
        Kiểm tra nhất quán trước gửi
```

Đối với email đã gửi, không thể chắc người nhận mở thư ngay. Nếu dữ liệu có thể đổi, cân nhắc ghi **thời điểm hiệu lực** và đặt link kiểm tra trạng thái mới nhất, thay vì viết câu khẳng định “hôm nay chắc chắn còn 8 chỗ”.

`alt` cũng là một **bản biểu diễn thông tin** cần được đối chiếu khi nội dung nguồn thay đổi.

## 30. URL trong HTML email cần dùng được khi ảnh tắt

Đối với các liên kết quan trọng:

```html
<p>
  <a href="https://example.org/khoa-hoc/html/chuong-trinh">
    Xem chương trình học
  </a>
</p>
```

Tránh:

```html
<!-- Không có đích hữu ích khi script không chạy -->
<a href="#" onclick="openProgram()">Xem chương trình</a>
```

Email client thường giới hạn JavaScript; link trên có thể không hoạt động đúng.

Các điểm cần kiểm tra:

- `href` là URL thật, thường nên dùng **HTTPS** và **tuyệt đối**.
- Tên liên kết nói rõ đích/hành động, không chỉ “Bấm vào đây”.
- Link vẫn nhận diện được nếu CSS mất.
- Không chỉ dùng **màu** để phân biệt link trong một câu.
- Link không phụ thuộc ảnh banner.
- Các URL trong text/plain tương ứng đích trong HTML.

Nếu URL có tham số như `?a=1&b=2` trong **HTML nguồn**, cần encode dấu `&` đúng thành `&amp;`:

```html
<a href="https://example.org/chuong-trinh?ma=html&amp;ngon-ngu=vi">
  Xem chương trình tiếng Việt
</a>
```

## 31. Đừng đặt dữ liệu nhạy cảm không cần thiết trong `alt`

Một số email liên quan giao dịch, đặt chỗ hoặc xác minh danh tính. Khi soạn `alt`, tránh sao chép vô tội vạ:

- Mã đăng nhập dùng một lần.
- Token truy cập, liên kết có bí mật.
- Mã thẻ hoặc thông tin thanh toán.
- Dữ liệu cá nhân không cần cho mục đích ảnh.
- Dữ liệu QR mà hệ thống yêu cầu bảo vệ.

Ví dụ nếu ảnh chứa một mã QR riêng cho người nhận, một `alt` như “Mã QR cho thông tin tham gia” có thể mô tả chức năng, nhưng **không cung cấp cách sử dụng thay thế đầy đủ**. Hệ thống cần một đường thay thế an toàn với xác thực/phân quyền phù hợp, chứ không chỉ chép toàn bộ token vào `alt`.

Quy tắc là **giữ thông tin cần thiết có thể truy cập bằng phương pháp đúng**, đồng thời bảo vệ thông tin nhạy cảm. Accessibility không đồng nghĩa công khai bí mật không đúng nơi.

## 32. Dark mode và màu sắc: chữ phải còn đọc được

Một email có chữ màu trắng trên background image tối có thể khó đọc khi:

- Ảnh nền bị chặn.
- Client thay đổi background sang màu trắng hoặc tối.
- CSS bị loại bỏ.
- Người dùng dùng chế độ tương phản cao.

Ví dụ dễ vỡ:

```html
<td
  style="background-image:
         url('https://example.org/email/dark-banner.png');
         color:#ffffff;"
>
  Lịch học: 19:00
</td>
```

Nếu background image mất và nền trở thành trắng, chữ trắng có thể không đọc được.

Cách thận trọng hơn:

```html
<td style="background-color:#17365d;color:#ffffff;
           padding:16px;">
  <strong>Thời gian:</strong>
  19:00 ngày 20/04/2027 (UTC+07:00).
</td>
```

Dù vậy, các email client có thể **thay đổi màu** trong dark mode, nên vẫn cần kiểm thử. Nếu đoạn văn thực sự quan trọng, hãy tránh phụ thuộc vào một hiệu ứng hình ảnh/màu duy nhất.

## 33. Phông chữ, cỡ chữ và thứ tự đọc

Ảnh chứa chữ còn hạn chế khả năng phóng to và thay font. Văn bản HTML có thể dùng các font fallback phổ biến:

```html
<p style="font-family:Arial,Helvetica,sans-serif;
          font-size:16px;line-height:1.5;">
  Buổi học về cấu trúc HTML và cách viết nội dung dễ tiếp cận.
</p>
```

Các điểm thực hành:

1. Dùng cỡ chữ và khoảng cách đủ đọc, không cố ép mọi thông tin vào một banner nhỏ.
2. Bảo đảm thứ tự văn bản **từ trên xuống dưới hợp lý** ngay khi bảng trình bày xếp lại.
3. Không dùng ảnh để thay tiêu đề chỉ vì muốn phông chữ trang trí.
4. Với nội dung tiếng Việt, giữ dấu tiếng Việt trong email và mã hóa đúng.
5. Không dùng khoảng trắng/số lượng ký tự để giả căn cột trong body chữ.
6. Khi thiết kế hai cột, hãy kiểm tra thứ tự đọc của từng ô trên mobile và công nghệ hỗ trợ.

HTML email là môi trường có tính tương thích cao/thấp khác nhau; không nên đưa một CSS feature vào mẫu rồi mặc định Gmail, Outlook, Apple Mail và mọi webmail hỗ trợ cùng mức.

## 34. Cách kiểm thử email khi ảnh bị chặn

Không chỉ kiểm tra mẫu email trong trình duyệt. Phải xem bản **đã được gửi và nhận** trong email client đích.

Một quy trình:

1. Gửi email kiểm thử qua đúng luồng tạo nội dung thật.
2. Mở thư với ảnh **được tải**; xác định thông tin và CTA có đầy đủ.
3. Chặn hiển thị ảnh từ xa hoặc dùng chế độ không tải ảnh của client.
4. Không dựa vào `alt`: đọc toàn bộ email bằng **chữ HTML còn lại**.
5. Thử nhấn Tab qua các link; tên link có nghĩa, link chính còn hoạt động.
6. Kiểm tra từng ảnh: `alt` có phù hợp vai trò, không trùng thừa, không nói sai.
7. Kiểm tra bản `text/plain` (nếu hệ thống gửi có) với cùng thời gian, giá, hành động.
8. Mở trên mobile và desktop; thử zoom/tăng cỡ chữ.
9. Thử dark mode hoặc cài đặt tương phản khi môi trường cho phép.
10. Nếu có công nghệ hỗ trợ, kiểm tra tên ảnh/link và thứ tự đọc.
11. Kiểm tra email khi **mạng rất chậm** và khi URL ảnh trả lỗi.
12. Kiểm tra những nội dung có thể thay đổi theo thời gian có cùng bản dữ liệu.

**Không kết luận “có `alt` là đã đạt” chỉ bằng kiểm tra mã nguồn.** Khả năng sử dụng phụ thuộc **email được render thực**.

## 35. Ma trận kiểm thử theo loại email client

Một bảng QA nên ghi **môi trường đã thử và kết quả quan sát** thay vì chép một danh sách “client A luôn thế này” không kiểm chứng.

| Trường hợp | Điều cần xác nhận | Lỗi thường tìm thấy |
| --- | --- | --- |
| Webmail desktop, ảnh bật | Ảnh, chữ, CTA, bố cục. | Ảnh che chữ, CTA quá thấp. |
| Webmail desktop, ảnh tắt | Body vẫn đủ nội dung. | Chỉ còn khung ảnh, mất giờ học. |
| Email app mobile, ảnh bật | Chữ và link dễ đọc/chạm. | Banner quá rộng, chữ nhỏ. |
| Email app mobile, ảnh tắt | CTA bằng chữ còn hiện. | Alt không xuất hiện hoặc bị cắt. |
| Outlook desktop trong môi trường mục tiêu | Bảng, link, ảnh bị chặn, thứ tự đọc. | Khung ảnh, khoảng trắng và xử lý alt khác mong đợi. |
| Chế độ tối | Tương phản chữ/nền, CTA. | Chữ mất trên nền mới. |
| Text-only | Bản `text/plain` đủ dữ liệu. | Thiếu URL, sai thời gian. |
| Trình đọc màn hình | Tên ảnh/link, thứ tự đọc. | Lặp banner; link ảnh không tên. |
| Ảnh lỗi 404 | Nội dung vẫn hiểu được. | Câu “xem ảnh để biết lịch”. |

**Kết luận đúng từ ma trận:** “Đã kiểm tra trên tổ hợp X, kết quả Y”. Tránh khẳng định toàn bộ các phiên bản Outlook/Gmail/Apple Mail giống nhau; ứng dụng và hỗ trợ HTML email có thể đổi theo thời gian.

## 36. Một email giao dịch cần chính xác, không chỉ dễ đọc

Nếu email xác nhận đăng ký:

```html
<h1>Yêu cầu đăng ký đã được ghi nhận</h1>

<p>
  Mã yêu cầu: <strong>HTML-2027-0420</strong>.
</p>

<p>
  Trạng thái: Đã ghi nhận yêu cầu, đang chờ xác nhận chỗ học.
</p>

<p>
  <a href="https://example.org/ho-tro/dang-ky">
    Xem hướng dẫn kiểm tra trạng thái
  </a>
</p>
```

Ở đây, dòng **“đang chờ xác nhận”** khác với **“đã có chỗ”**. Không được đặt banner ảnh “Bạn đã đăng ký thành công!” nếu hệ thống mới chỉ nhận yêu cầu.

Thông tin và mã trong ví dụ là **giả định để học cách viết email**, không phải mã đăng ký hợp lệ thực tế.

Nguyên tắc khi tạo email giao dịch:

- Chỉ công bố trạng thái mà hệ thống nguồn đã xác nhận.
- Không biến `alt` thành nơi thông báo một kết quả khác với body text.
- Tránh in mã nhạy cảm vào ảnh hoặc thuộc tính không cần thiết.
- Mốc thời gian, thông tin hỗ trợ và link xác minh phải đúng tại thời điểm gửi.
- Nếu thông tin có thể đổi sau khi gửi, nêu rõ cách xem trạng thái mới nhất.

Một email **chống chặn ảnh** mà lại nói sai trạng thái giao dịch vẫn là email không đạt.

## 37. Checklist biên tập `alt` theo vai trò ảnh

Trước khi gửi, xét từng `<img>`:

- Ảnh có thông tin riêng không? Nếu có, `alt` có truyền ý quan trọng không?
- Ảnh chỉ trang trí/lặp nội dung không? Nếu đúng, `alt=""` có phù hợp không?
- Ảnh nằm trong link chỉ chứa ảnh? Nếu đúng, `alt` có đặt **tên hành động/đích** cho link không?
- Logo có thực sự là nguồn duy nhất của tên đơn vị không, hay tên đã có bằng chữ?
- Ảnh chứa chữ quan trọng không? Nếu có, những chữ đó đã có **bản HTML text thật** chưa?
- Biểu đồ/sơ đồ có thông tin nhiều hơn một câu? Nếu có, có mô tả hoặc bảng bên ngoài không?
- Icon trạng thái có đi kèm chữ “đã xác nhận”, “cảnh báo”... phù hợp không?
- QR code có phương án thay thế dùng được và an toàn không?
- Nội dung `alt` có ngắn, đúng ngữ cảnh, không bị nhồi quảng cáo hoặc lặp từ “ảnh” vô ích không?
- Khi ảnh bị chặn và `alt` **không hiện**, toàn bộ email còn sử dụng được không?

**Câu kiểm tra cuối là quan trọng nhất cho HTML email:** ngay cả khi mọi `alt` được viết đúng, người nhận chặn ảnh vẫn phải hoàn thành công việc mà email yêu cầu.

## 38. Bài tập A–E: chọn `alt` theo vai trò

Mỗi tình huống là một **bài độc lập**. Nội dung/địa chỉ được cho là giả định phục vụ thực hành, không cộng dồn giữa các bài.

**Bài A — Trang trí.** Email có một ảnh hoa văn ngăn cách phần giới thiệu và phần link. Hoa văn không truyền đạt thông tin mới. Viết markup `<img>` với `alt` đúng.

**Bài B — Logo.** Email không có tên “Học HTML” ở đâu ngoài logo. `alt` nên là gì? Nếu có chữ **Học HTML** ngay trước logo và logo chỉ để trang trí, `alt` có thay đổi không?

**Bài C — Ảnh thông tin.** Ảnh cho thấy nhãn “Email” gắn với một ô nhập. Phần chữ bên ngoài chưa diễn giải quan hệ đó. Hãy viết `alt` có ý nghĩa.

**Bài D — Link chỉ chứa ảnh.** Một ảnh mũi tên được bọc bằng `<a href="https://example.org/tai-lieu">`. Link mở tài liệu HTML. `alt="mũi tên"` có phù hợp không? Hãy sửa.

**Bài E — Icon lặp.** Trong một link có icon cuốn sách và văn bản “Mở giáo trình HTML”. Icon chỉ trang trí, không thêm thông tin. Chọn `alt` cho icon và giải thích.

## 39. Bài tập F–J: giữ thông tin khi ảnh tắt

**Bài F — Banner chứa chữ.** Banner có ba dòng “Lớp HTML”, “19:00 ngày 20/04/2027 (UTC+07:00)” và “Xem chương trình”. Hãy viết ít nhất một heading, một đoạn văn và một link HTML để nội dung còn đọc được khi ảnh không tải.

**Bài G — CTA bằng ảnh.** Email có nút PNG ghi “Xem lịch học”, bọc trong link tới `https://example.org/lich-hoc`. Hãy thay bằng CTA chữ thật, có `href` đúng.

**Bài H — Biểu đồ.** Biểu đồ ảnh cho biết tỷ lệ hoàn thành bài 1/2/3 là 60%/75%/90%. Viết `alt` ngắn và một cách đưa dữ liệu đầy đủ ra ngoài ảnh.

**Bài I — QR code.** QR dẫn tới trang bài học công khai `https://example.org/khoa-hoc/html/chuong-1`. Viết phương án giúp người không quét được QR vẫn mở được bài.

**Bài J — Ảnh nền.** Email đặt chữ trắng trên background image tối, nhưng background image có thể bị chặn. Nêu hai cách tránh chữ biến mất hoặc mất độ tương phản.

## 40. Bài tập K–O: nhất quán và kiểm thử

**Bài K — Bản plain text.** Bản HTML ghi giờ `19:00`, text/plain ghi `20:00`. Đây là vấn đề gì và cần sửa ở đâu trong quy trình gửi?

**Bài L — Không thể tin `alt` luôn hiện.** Một người gửi viết toàn bộ ngày giờ và CTA trong `alt` của ảnh banner, không có text HTML nào khác. Khi client chặn ảnh, người nhận có chắc đọc được không? Vì sao?

**Bài M — Ảnh động.** Một GIF chứa 3 bước thao tác, nhưng có client chỉ hiện khung đầu. Hãy nêu cấu trúc nội dung nền có thể thay GIF.

**Bài N — Dữ liệu nhạy cảm.** QR code của email chứa token truy cập cá nhân. Có nên chép token đầy đủ vào `alt` để “đảm bảo accessibility” không? Đề xuất cách thay thế hợp lý.

**Bài O — Kiểm thử thực tế.** Hãy liệt kê tối thiểu 6 bước QA để xác nhận email vẫn dùng được khi ảnh từ xa bị chặn.

### Đáp án tự đối chiếu

**Bài A:**

```html
<img
  src="https://example.org/email/divider.png"
  alt=""
  width="560"
  height="12"
>
```

Ảnh thuần trang trí nên dùng `alt=""`, không bỏ thuộc tính `alt`.

**Bài B:** Khi logo là nơi duy nhất thể hiện tên đơn vị, `alt="Học HTML"` có ý nghĩa. Nếu đã có tên **Học HTML** bằng text và logo chỉ lặp/trang trí, `alt=""` giúp tránh đọc lặp. Nếu logo là **link chỉ chứa ảnh**, cần kiểm tra lại tên truy cập của link.

**Bài C:**

```html
<img
  src="https://example.org/email/form-label.png"
  alt="Nhãn Email liên kết với ô nhập email"
  width="560"
  height="240"
>
```

Câu mô tả tập trung vào **mối quan hệ cần học**, không chỉ tên “hình minh họa”.

**Bài D:** `alt="mũi tên"` chỉ tả hình dáng, không tả đích. Nên dùng:

```html
<a href="https://example.org/tai-lieu">
  <img
    src="https://example.org/email/arrow.png"
    alt="Mở tài liệu HTML"
    width="100"
    height="50"
  >
</a>
```

Trong email thực tế nên bổ sung **link chữ** để chống trường hợp ảnh bị chặn mà `alt` không hiển thị.

**Bài E:**

```html
<a href="https://example.org/giao-trinh-html">
  <img src="https://example.org/email/book.png" alt=""
       width="24" height="24">
  <span>Mở giáo trình HTML</span>
</a>
```

Văn bản đã nêu chức năng của link, icon chỉ trang trí nên `alt=""`.

**Bài F:**

```html
<h1>Lớp HTML</h1>

<p>
  Thời gian minh họa:
  <strong>19:00 ngày 20/04/2027 (UTC+07:00)</strong>.
</p>

<p>
  <a href="https://example.org/khoa-hoc/html/chuong-trinh">
    Xem chương trình
  </a>
</p>

<img
  src="https://example.org/email/banner.png"
  alt=""
  width="560"
  height="180"
>
```

Chữ quan trọng không nằm trong ảnh. Banner được coi là ảnh bổ trợ nếu không có thông tin riêng.

**Bài G:**

```html
<p>
  <a href="https://example.org/lich-hoc">
    Xem lịch học
  </a>
</p>
```

Có thể thêm CSS inline để tạo cảm giác nút, nhưng tên link và URL phải là HTML thật.

**Bài H:**

```html
<p>
  Tỷ lệ hoàn thành tăng từ 60% ở bài 1 lên 90% ở bài 3.
</p>

<img
  src="https://example.org/email/progress.png"
  alt="Biểu đồ tỷ lệ hoàn thành tăng qua ba bài"
  width="560"
  height="250"
>

<ul>
  <li>Bài 1: 60%.</li>
  <li>Bài 2: 75%.</li>
  <li>Bài 3: 90%.</li>
</ul>
```

Danh sách là bản dữ liệu bằng văn bản, không phụ thuộc ảnh.

**Bài I:**

```html
<p>
  Quét QR để mở chương 1, hoặc dùng
  <a href="https://example.org/khoa-hoc/html/chuong-1">
    liên kết mở chương 1
  </a>.
</p>

<img
  src="https://example.org/email/qr.png"
  alt="Mã QR mở chương 1 về HTML"
  width="160"
  height="160"
>
```

**Bài J:** (1) Đặt màu nền dự phòng đủ tương phản với màu chữ, không chỉ background image; (2) giữ nội dung bằng text HTML thay vì biến toàn bộ chữ thành ảnh. Sau đó cần thử dark mode/ảnh-tắt trong client mục tiêu, vì màu có thể bị thay.

**Bài K:** Có **hai bản nội dung mâu thuẫn**. Dữ liệu giờ học phải đến từ một nguồn đã xác minh rồi render đồng thời HTML, text/plain và đồ họa bổ trợ nếu có. Kiểm tra cả hai bản trước gửi.

**Bài L:** **Không chắc.** Các email client khác nhau có thể không hiển thị `alt` đầy đủ khi chặn ảnh. `alt` hỗ trợ ngữ nghĩa và công nghệ hỗ trợ, nhưng **ngày giờ và CTA phải được viết thành văn bản HTML/link thật**.

**Bài M:** Viết một `<ol>` ba bước trong HTML, giữ GIF làm minh họa; `alt` tóm tắt ý nghĩa GIF hoặc rỗng nếu ảnh hoàn toàn trùng nội dung đã có. Danh sách còn sử dụng được khi GIF không tải/chỉ hiện khung đầu.

**Bài N:** **Không sao chép token bí mật vô điều kiện vào `alt`**. Cung cấp một đường thay thế có xác thực/kiểm soát quyền phù hợp, chẳng hạn một liên kết đăng nhập vào trang xem mã/điểm danh, và mô tả mục đích ảnh thay vì lộ dữ liệu nhạy cảm.

**Bài O:** Ví dụ: (1) gửi qua hệ thống email thật; (2) mở thư với ảnh bật; (3) tắt/chặn ảnh từ xa; (4) kiểm tra tiêu đề, ngày giờ, điều kiện và CTA vẫn là text; (5) thử link bằng Tab/click; (6) xem từng `alt` theo vai trò; (7) kiểm tra text/plain; (8) thử mobile/desktop; (9) thử dark mode; (10) thử screen reader và kiểm tra tên các link ảnh.

## 41. Những lỗi phổ biến trong email ảnh-tắt

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Email chỉ là một ảnh duy nhất. | Người chặn ảnh không đọc được nội dung. | Chuyển mục đích, thông tin, link sang HTML text. |
| Không có `alt` cho ảnh thông tin. | Mất ý nghĩa khi ảnh không truy cập được. | Viết `alt` theo vai trò. |
| Dùng `alt="image"` hoặc tên file. | Không có nội dung hữu ích. | Mô tả chức năng/ý chính. |
| Dùng `alt="trang trí"` cho ảnh trang trí. | Tạo tiếng ồn với công nghệ hỗ trợ. | Dùng `alt=""`. |
| Bỏ `alt` thay vì dùng `alt=""`. | Có thể bị công bố tên tệp/URL. | Xác định rõ ý định trang trí. |
| Ảnh-link chỉ chứa icon và `alt=""`. | Link có thể không có tên truy cập. | `alt` mô tả hành động hoặc thêm link chữ thật. |
| CTA chính là PNG. | Nút biến mất/không rõ khi ảnh bị chặn. | CTA bằng `<a>` có chữ. |
| Ngày giờ chỉ nằm trong banner. | Người nhận không biết lịch. | Viết ngày, giờ, múi giờ bằng text HTML. |
| Giá chỉ nằm trong CSS/background. | Dễ mất hoặc mâu thuẫn. | Nội dung nghiệp vụ trong HTML. |
| `alt` quá dài thay toàn bộ thông điệp. | Bị cắt, khó đọc, không tương đương body. | Alt ngắn và body đầy đủ. |
| Logo đã có tên nhưng `alt` đọc lặp. | Gây phiền cho screen reader. | `alt=""` khi hoàn toàn dư thừa. |
| Sơ đồ phức tạp chỉ có `alt="biểu đồ"`. | Mất dữ liệu quan trọng. | Tóm tắt và cung cấp bảng/mô tả. |
| GIF chỉ đặt bước cuối ở khung sau. | Một số client không phát đủ. | Viết các bước bằng danh sách thật. |
| QR là cách duy nhất mở tài liệu. | Không quét được sẽ bị chặn. | Cung cấp link text thay thế. |
| Token được chép vào `alt` không kiểm soát. | Tăng nguy cơ lộ thông tin nhạy cảm. | Cung cấp đường thay thế an toàn. |
| CSS chữ trắng phụ thuộc ảnh nền tối. | Khi chặn nền có thể mất tương phản. | Có màu nền dự phòng và kiểm thử. |
| Bảng bố cục bị coi như bảng dữ liệu. | Thứ tự đọc có thể gây nhầm lẫn. | Bảng trình bày `role="presentation"` khi phù hợp, kiểm thử. |
| Bảng dữ liệu bị gắn `role="presentation"`. | Mất ngữ nghĩa bảng. | Dùng `table/th/caption` có ý nghĩa. |
| Không có `text/plain` hoặc hai bản mâu thuẫn. | Một số người nhận thiếu thông tin. | Render đồng bộ từ cùng dữ liệu. |
| Link là `href="#"` và xử lý bằng JS. | Không hoạt động trong nhiều email client. | URL thật, liên kết HTML gốc. |
| Chỉ kiểm tra trong trình duyệt. | Bỏ sót email client chặn ảnh/đổi CSS. | Test email thật ở client mục tiêu. |
| Khẳng định mọi client luôn hiện `alt`. | Thiết kế dự phòng không đáng tin. | Đặt nội dung thiết yếu ngoài ảnh. |

## 42. Checklist trước khi xuất bản

- Email còn **hiểu và dùng được khi toàn bộ ảnh từ xa bị chặn**?
- Tiêu đề/mục đích, ngày giờ, múi giờ, địa điểm/hình thức, giá/điều kiện và bước tiếp theo có bằng text HTML?
- CTA chính có `<a href>` chứa **văn bản thật**, không chỉ một PNG/GIF?
- Mọi `<img>` đã được phân loại: thông tin, trang trí, chức năng, logo, sơ đồ hay ảnh chữ?
- Ảnh trang trí có `alt=""` thay vì bỏ thuộc tính hoặc viết “ảnh trang trí”?
- Ảnh thông tin có `alt` ngắn diễn đạt đúng phần thông tin chưa có?
- Ảnh trong link chỉ chứa ảnh có `alt` mô tả **đích/hành động**?
- Nếu logo/ảnh đã lặp hoàn toàn text bên cạnh, `alt` có tránh đọc lặp?
- Với sơ đồ, có dữ liệu/mô tả dài bằng HTML text thay vì dồn hết vào `alt`?
- Với QR, có phương án link/mã thay thế **không làm lộ bí mật**?
- Với GIF, các bước quan trọng có văn bản ngoài ảnh và không phụ thuộc khung hình sau?
- Khi CSS/background image bị lược, chữ còn đọc được và có tương phản phù hợp?
- Khi client chuyển dark mode, các khối thông tin/CTA còn nhìn thấy?
- Với bảng trình bày, có kiểm tra thứ tự đọc và không gắn trình bày lên bảng dữ liệu?
- HTML và `text/plain` có cùng thông tin, thời gian, giá, URL?
- Nếu thông tin đổi theo thời gian, ảnh, `alt`, preheader và body text có cùng phiên bản dữ liệu?
- Có tránh đưa dữ liệu cá nhân/token nhạy cảm vào `alt` hoặc URL không cần thiết?
- Các URL tuyệt đối HTTPS có dẫn đến trang phù hợp; không dựa vào JavaScript trong email?
- Nếu URL ảnh lỗi/404, nội dung chính vẫn tồn tại?
- Email được kiểm tra **trong ứng dụng email thật**, không chỉ xem HTML trên trình duyệt?
- Đã thử mobile/desktop, chặn ảnh, zoom, bàn phím và công nghệ hỗ trợ khi có thể?
- Những ví dụ tài liệu/địa chỉ minh họa đã được thay bằng dữ liệu/tài nguyên thực trước khi gửi?
- Có xác nhận trạng thái giao dịch bằng hệ thống nguồn thay vì tuyên bố thành công nhờ một ảnh/banner?

## 43. Tài liệu chuẩn để đối chiếu

Các nguồn giúp kiểm tra vai trò ảnh và vấn đề riêng của HTML email. Các ví dụ trong bài đã có đủ dữ kiện để tự học mà không cần mở liên kết.

- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): ảnh thông tin, trang trí, chức năng, ảnh chữ và biểu đồ phức tạp.
- [W3C WAI — Informative Images](https://www.w3.org/WAI/tutorials/images/informative/): viết mô tả ảnh ngắn theo ý nghĩa.
- [W3C WAI — Decorative Images](https://www.w3.org/WAI/tutorials/images/decorative/): khi nào dùng `alt=""`.
- [W3C WAI — Functional Images](https://www.w3.org/WAI/tutorials/images/functional/): ảnh làm liên kết/hành động cần tên theo chức năng.
- [W3C WAI — Images of Text](https://www.w3.org/WAI/tutorials/images/textual/): ưu tiên chữ HTML thật hơn ảnh chữ.
- [W3C WAI — Complex Images](https://www.w3.org/WAI/tutorials/images/complex/): mô tả dài hoặc dữ liệu tương đương.
- [Microsoft Support — Make Outlook email accessible](https://support.microsoft.com/en-us/accessibility/outlook/make-your-outlook-email-accessible-to-people-with-disabilities): không dùng ảnh chữ làm cách duy nhất truyền tải thông tin quan trọng.
- [Email on Acid — Image Blocking](https://www.emailonacid.com/glossary/image-blocking/): lý do ảnh bị chặn, vai trò CTA chữ và kiểm thử email khi ảnh tắt.
- [MDN — `<img>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): ý nghĩa thuộc tính `alt` trong HTML.
- [MDN — `<a>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a): liên kết thật và tên liên kết.

**Ghi nhớ:** `alt` phải phản ánh **vai trò ảnh**: ảnh trang trí dùng `alt=""`; ảnh thông tin mô tả ý chính; ảnh là link duy nhất cần mô tả **hành động/đích**; biểu đồ phức tạp cần nội dung văn bản đầy đủ ở nơi khác. Với **HTML email**, không được trông chờ mọi client sẽ hiện `alt` khi chặn ảnh. Vì vậy **tiêu đề, ngày giờ, giá, điều kiện, mã tham chiếu khi phù hợp và CTA quan trọng phải có bằng văn bản HTML và liên kết thật**, với bản `text/plain` nhất quán. Hãy kiểm tra ảnh tắt, CSS bị lược, dark mode, email client và công nghệ hỗ trợ để email vẫn truyền đạt đúng nội dung ngay cả khi ảnh không tải.
