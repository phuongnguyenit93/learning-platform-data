# Ảnh, font, media hoặc tài liệu nhúng lỗi mà nội dung vẫn hiểu được

Một trang hướng dẫn HTML có thể rất đẹp khi mọi tệp đều tải thành công: sơ đồ PNG minh họa cây DOM, font chữ riêng, video bài giảng và một tài liệu PDF nhúng bên cạnh. Nhưng người dùng không phải lúc nào cũng có kết nối ổn định. Ảnh có thể bị xóa khỏi máy chủ, font từ CDN bị chặn, video không phát được vì codec, hoặc trang trong `iframe` từ chối cho nhúng. Nếu thông tin quan trọng chỉ tồn tại trong các tài nguyên ấy, trang trở thành một bộ khung gần như vô nghĩa khi có sự cố.

**Trang chịu lỗi** không đòi mọi tài nguyên đều phải thành công. Trang cần **giữ được ý nghĩa và đường thực hiện tác vụ cốt lõi** khi một phần tài nguyên không sẵn sàng:

- Hình minh họa lỗi nhưng mô tả và các bước bằng chữ vẫn còn.
- Web font lỗi nhưng chữ vẫn được vẽ bằng font dự phòng dễ đọc.
- Video lỗi nhưng người học vẫn có bản ghi lời, phụ đề hoặc tài liệu tương đương khi cần.
- PDF hoặc tài liệu trong `iframe` không hiển thị nhưng vẫn có đường mở/tải và nội dung HTML nền quan trọng.
- JavaScript dùng để báo lỗi không chạy nhưng **thông tin cần thiết không bị phụ thuộc vào chính script ấy**.

Bài thuộc chương **Trang chịu lỗi**, học phần **WEB_HTML**, tập trung vào tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận. Người học sẽ tìm hiểu cách browser phân tích HTML, tải ảnh, font, media và tài liệu nhúng; từ đó thiết kế nguồn dự phòng, kiểm tra lỗi mạng và bảo vệ nội dung khi thiết bị hoặc đường truyền không đáp ứng kỳ vọng.

> **Thông điệp chính:** “Có phần tử fallback” chưa chắc bằng “người dùng vẫn hiểu được nội dung”. Hãy đánh giá dựa trên **thông tin và tác vụ còn lại**, không chỉ dựa trên việc website không hiện màn hình trắng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện các lỗi thường gặp của ảnh, font, audio, video và tài liệu nhúng.
2. Phân biệt tài nguyên **không hỗ trợ**, **không tải được**, **tải chậm**, **bị chặn** và **được tải nhưng không sử dụng được**.
3. Chọn `alt` cho ảnh thông tin, ảnh chức năng và ảnh trang trí.
4. Kết hợp `figure`, `figcaption`, mô tả dài và bản dữ liệu bằng chữ cho sơ đồ phức tạp.
5. Viết `picture`/`source`/`img` đúng, không tưởng rằng mọi `source` là bản fallback tuyệt đối khi network error.
6. Bảo đảm CSS background và icon font không phải phương tiện duy nhất truyền thông tin quan trọng.
7. Thiết kế `font-family` fallback, `@font-face` và `font-display` phù hợp với tiếng Việt.
8. Dùng `audio`/`video`, `source`, `track`, transcript và liên kết thay thế đúng vai trò.
9. Phân biệt fallback content nằm **bên trong** media element với nội dung thay thế được **đặt bên ngoài** để vẫn truy cập khi media load lỗi.
10. Đảm bảo `iframe` có tên dễ hiểu, kèm liên kết dự phòng ở ngoài cho tài liệu bên thứ ba.
11. Hiểu vai trò fallback của `object` và giới hạn của `embed` khi nhúng PDF.
12. Cung cấp bản chữ/bảng dữ liệu thay thế cho canvas, SVG hoặc biểu đồ khi phù hợp.
13. Thêm thông báo lỗi tùy chọn bằng JavaScript mà không làm nội dung nền biến mất nếu script thất bại.
14. Dùng DevTools Network để kiểm tra 404, CSP/CORS, MIME, redirect, caching và media errors.
15. Thử tắt ảnh, font, CSS, JavaScript và mô phỏng mạng chậm bằng một ma trận kiểm thử.
16. Lập tiêu chí chấp nhận cho các trang vẫn hiểu và dùng được trong điều kiện thất bại.
17. Hoàn thành bài tập và tự đối chiếu với đáp án thực hành.

## 2. Tư duy nền: tài nguyên hỗ trợ, nội dung cốt lõi

Điều cần giữ lại khác nhau tùy mục đích của tài nguyên:

| Loại | Vai trò thường gặp | Nếu không sẵn có, cần còn gì? |
| --- | --- | --- |
| Ảnh trang trí | Làm đẹp, phân cách | Nội dung và thao tác không bị mất nghĩa |
| Ảnh thông tin | Sơ đồ, công thức, ảnh minh chứng | Mô tả chính xác hoặc bản thay thế đủ để hiểu |
| Ảnh chứa chữ | Tiêu đề/banner chỉ là ảnh | Văn bản thật trong HTML hoặc phương án tương đương |
| Web font | Phong cách thương hiệu, typography | Chữ đọc được bằng font fallback |
| Icon font | Ký hiệu tìm kiếm/lưu/xóa | Accessible name và nhãn chữ không phụ thuộc glyph |
| Audio | Lời nói, phỏng vấn | Bản chép lời phù hợp nếu nội dung cần tiếp cận bằng chữ |
| Video | Hướng dẫn hình và tiếng | Captions, transcript, mô tả phần hình ảnh khi cần |
| `iframe` | Trang con, bản đồ, dashboard | Link mở nguồn và dữ liệu/chỉ dẫn thiết yếu ngoài iframe |
| PDF/`object` | Tài liệu tham khảo | Link mở/tải và bản HTML/text tiếp cận khi cần |
| Canvas/biểu đồ | Đồ họa hoặc dữ liệu | Mô tả/bảng dữ liệu hoặc đường thay thế phù hợp |

**Không có một cơ chế fallback chung đủ cho tất cả**. `alt` giải quyết một số tình huống ảnh; nó không biến video có lời nói thành transcript, không giải thích một dashboard tương tác và cũng không bảo đảm có đường đọc PDF trên mọi thiết bị.

### 2.1. Ba mức suy giảm

- **Mất thẩm mỹ:** font, màu hoặc ảnh trang trí lỗi; nội dung vẫn dùng được.
- **Mất tiện ích bổ sung:** bản xem trước hoặc video không phát; link tới bài văn bản vẫn còn.
- **Mất thông tin cốt lõi:** sơ đồ duy nhất không có giải thích, nút chỉ có icon biến thành ô trống, form bị khóa trong iframe.

Thiết kế tốt cố giữ các sự cố ở hai mức đầu, thay vì để chúng biến thành mất tác vụ cốt lõi.

### 2.2. “Fallback có tồn tại” phải được kiểm thử

Một đoạn chữ “Không phát được video” nằm trong nội dung fallback của `video` có thể **không hiển thị khi browser hỗ trợ phần tử `video` nhưng tất cả nguồn media đều lỗi**. Đây là khác biệt căn bản giữa **không hỗ trợ phần tử** và **không tải được một nguồn**.

## 3. Năm nhóm nguyên nhân thất bại thường gặp

| Nhóm | Ví dụ | Điều cần phân biệt |
| --- | --- | --- |
| Không tìm thấy tài nguyên | 404 ảnh, PDF bị xóa | URL sai hay tài nguyên đã bị di chuyển? |
| Mạng/tải | Timeout, mất mạng, kết nối bị ngắt | Request chưa hoàn tất hay response không hợp lệ? |
| Chính sách bảo mật | CSP chặn media, CORS font, mixed content | Đường dẫn đúng nhưng bị policy từ chối? |
| Không hỗ trợ định dạng | Video codec, image format, font format | Browser có nhận diện/giải mã được không? |
| Nguồn có nhưng nội dung lỗi | File ảnh hỏng, media stream không giải mã được | Status 200 không bảo đảm decode/hiển thị thành công |

### 3.1. Status 200 chưa đủ

HTTP 200 có thể là một response HTML lỗi được server trả nhầm với URL ảnh. Browser không thể giải mã nó thành PNG/WebP hợp lệ dù mạng “thành công”. Cần xem **Content-Type, body, console, loại lỗi và khả năng decode**.

### 3.2. Một lỗi không đồng nghĩa mọi tầng đều lỗi

Font thất bại không nhất thiết ngăn HTML parser tạo DOM; ảnh bị chặn không nhất thiết làm liên kết không hoạt động. Ngược lại, một JavaScript ngoại lệ khi khởi tạo có thể làm nhiều tính năng nâng cao cùng thất bại nếu được thiết kế phụ thuộc dây chuyền.

### 3.3. Tải chậm khác tải lỗi

Một ảnh có thể chưa xuất hiện vì network request vẫn đang chờ. Không nên tuyên bố “ảnh lỗi” ngay khi trang chưa vẽ xong. Các thông báo lỗi JS nên dựa trên signal thực tế hoặc timeout có ý nghĩa, thay vì đoán từ tốc độ người dùng.

## 4. Nội dung HTML làm khung hiểu biết trước tài nguyên

Giả sử bài học giải thích pipeline của trình duyệt. Thay vì chỉ có ảnh:

```html
<img src="/images/browser-pipeline.webp" alt="Sơ đồ">
```

hãy có nội dung nền:

```html
<section aria-labelledby="pipeline-title">
  <h2 id="pipeline-title">Các bước từ HTML tới màn hình</h2>

  <p>
    Browser nhận tài liệu HTML, phân tích thành DOM,
    kết hợp thông tin CSS để tính cách hiển thị,
    rồi thực hiện layout và paint.
  </p>

  <ol>
    <li>Nhận các byte của tài liệu HTML.</li>
    <li>Phân tích HTML thành các node DOM.</li>
    <li>Đọc và xử lý CSS cần thiết.</li>
    <li>Tính layout và vẽ nội dung.</li>
  </ol>

  <figure>
    <img
      src="/images/browser-pipeline.webp"
      width="960"
      height="540"
      alt="Sơ đồ trực quan các bước nhận HTML, tạo DOM,
           tính layout và vẽ trang">
    <figcaption>
      Sơ đồ minh họa các bước chính của quá trình hiển thị.
    </figcaption>
  </figure>
</section>
```

Ngay cả khi hình hỏng, người dùng vẫn có **đoạn giải thích và danh sách thứ tự**. Hình là phương tiện hỗ trợ hiểu, không phải nguồn dữ liệu duy nhất.

### 4.1. Nội dung chính nên có trong HTML

Nếu HTML chỉ có `<div id="app"></div>` rồi trông chờ JavaScript tải sơ đồ và dựng lời giải thích, thất bại của script có thể làm mất toàn bộ bài học. Trang chịu lỗi cần một đường HTML nền thích hợp với nội dung.

### 4.2. Đừng nhầm “có alt” với “đủ ý nghĩa”

Một alt chỉ ghi “Sơ đồ” nói **loại hình ảnh**, không truyền thông tin của sơ đồ. Với hình chứa dữ liệu phức tạp, cần bản văn bản hoặc bảng dữ liệu mô tả kết luận, mối quan hệ hoặc con số.

## 5. Viết `alt` theo chức năng của ảnh

`alt` là một trong những cơ chế quan trọng nhất để giữ ý nghĩa khi ảnh không được tải hoặc người dùng không thể nhìn ảnh. Giá trị nên dựa vào **vai trò ảnh trong ngữ cảnh**, không chỉ mô tả mọi pixel.

### 5.1. Ảnh cung cấp thông tin

```html
<img
  src="/images/dom-branches.png"
  alt="Cây DOM: phần tử html chứa head và body;
       body chứa header, main và footer"
  width="800"
  height="500">
```

Alt nêu thông tin quan trọng của sơ đồ. Nếu sơ đồ lớn hơn, bổ sung mô tả đầy đủ.

### 5.2. Ảnh làm liên kết hoặc nút

```html
<a href="/html">
  <img
    src="/images/home-icon.svg"
    alt="Về danh sách bài HTML"
    width="28"
    height="28">
</a>
```

Ở đây ảnh là **nội dung duy nhất của liên kết**; alt diễn đạt **đích/hành động** thay vì “hình ngôi nhà màu xanh”.

### 5.3. Ảnh đi cùng chữ trùng thông tin

```html
<a href="/html">
  <img
    src="/images/home-icon.svg"
    alt=""
    width="24"
    height="24">
  Danh sách bài HTML
</a>
```

Vì chữ “Danh sách bài HTML” đã là tên của link, icon có thể dùng alt rỗng để tránh lặp thông báo.

### 5.4. Ảnh trang trí

```html
<img
  src="/images/decorative-wave.svg"
  alt=""
  width="900"
  height="80">
```

Alt rỗng **có chủ đích** với ảnh hoàn toàn trang trí. Không nên thay bằng `alt="trang trí"` vì như thế tạo thêm thông tin không cần thiết cho người dùng screen reader.

### 5.5. Đừng bỏ hẳn `alt` một cách vô thức

`<img src="/images/star.svg">` thiếu alt có thể khiến công nghệ hỗ trợ thông báo tên file/URL, hoặc thiếu mô tả cần thiết. Hãy quyết định alt rỗng hay alt có nghĩa theo mục đích thật.

### 5.6. Không dùng filename làm alt

`alt="img_9382_v2_final.png"` hầu như vô nghĩa trong một bài học. Trình duyệt không có cách tự suy mô tả đúng từ tên tệp; người viết nội dung phải cung cấp ngữ cảnh.

## 6. Sơ đồ, biểu đồ và ảnh chứa nhiều dữ kiện

Alt ngắn tốt khi mục đích hình đơn giản. Nhưng một biểu đồ doanh thu, bảng so sánh hoặc sơ đồ có nhiều mối quan hệ cần **thông tin tương đương mà người đọc có thể truy cập**.

### 6.1. Ví dụ: biểu đồ phụ thuộc tài nguyên

Giả sử ảnh thể hiện:

- HTML bắt đầu ở 0 ms, hoàn tất ở 500 ms.
- CSS bắt đầu ở 220 ms, hoàn tất ở 620 ms.
- Ảnh đầu trang bắt đầu ở 500 ms, hoàn tất ở 980 ms.

Có thể tạo:

```html
<figure>
  <img
    src="/images/waterfall-chart.webp"
    alt="Biểu đồ thời gian tải của HTML, CSS và ảnh đầu trang"
    width="1000"
    height="460">

  <figcaption>
    Các yêu cầu tải chồng lấp; ảnh đầu trang kết thúc muộn nhất.
  </figcaption>
</figure>

<table>
  <caption>Dữ liệu dùng để dựng biểu đồ tải tài nguyên</caption>
  <thead>
    <tr>
      <th scope="col">Tài nguyên</th>
      <th scope="col">Bắt đầu</th>
      <th scope="col">Hoàn tất</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>0 ms</td>
      <td>500 ms</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>220 ms</td>
      <td>620 ms</td>
    </tr>
    <tr>
      <th scope="row">Ảnh đầu trang</th>
      <td>500 ms</td>
      <td>980 ms</td>
    </tr>
  </tbody>
</table>

<p>
  Từ các số trên, không thể cộng ba thời lượng request
  để tính thời gian tải trang, vì các request chồng lấp.
</p>
```

Nếu ảnh không tải, **bảng và kết luận vẫn có**. Đây là fallback **nội dung**, không phụ thuộc việc browser có thay ảnh bằng alt hay không.

### 6.2. Dùng `figure`/`figcaption` đúng vai trò

`figure` nhóm hình minh họa với chú thích; `figcaption` là caption của toàn figure. Nó **không tự thay thế** một mô tả chi tiết hoặc bảng dữ liệu khi biểu đồ phức tạp.

### 6.3. Không nhồi tất cả vào alt

Một alt dài hàng trăm từ có thể làm việc duyệt bằng công nghệ hỗ trợ khó khăn. Thường tốt hơn: alt cho mục đích chung; dữ liệu, kết luận và mô tả dài thành **HTML thường** gần hình.

### 6.4. Tránh truyền thông tin chỉ bằng màu

Nếu biểu đồ phân biệt “Đạt” và “Không đạt” chỉ bằng xanh/đỏ, khi ảnh hỏng hoặc người dùng không phân biệt màu, ý nghĩa có thể mất. Dùng tên trạng thái, ký hiệu và bảng dữ liệu theo ngữ cảnh.

## 7. `width`, `height`, responsive image và trạng thái ảnh hỏng

Khai báo kích thước giúp browser dự trù tỉ lệ ảnh trước khi nhận được tài nguyên:

```html
<img
  src="/images/dom-flow.webp"
  alt="Luồng từ HTML source tới DOM"
  width="960"
  height="540">
```

CSS có thể giữ ảnh không vượt container:

```css
img {
  max-width: 100%;
  height: auto;
}
```

### 7.1. Tại sao kích thước có ích khi ảnh chậm?

Khi thiếu kích thước, trang có thể bị dịch chuyển bố cục sau khi ảnh tải và decode. `width`/`height` giúp giữ tỉ lệ dự kiến, nhưng không làm request mạng tự nhanh hơn.

### 7.2. `srcset` không phải danh sách fallback do lỗi mạng

```html
<img
  src="/images/diagram-960.webp"
  srcset="
    /images/diagram-480.webp 480w,
    /images/diagram-960.webp 960w,
    /images/diagram-1440.webp 1440w"
  sizes="(max-width: 40rem) 100vw, 50rem"
  alt="Minh họa cách browser chọn tài nguyên ảnh"
  width="960"
  height="540">
```

`srcset`/`sizes` giúp browser **chọn biến thể theo điều kiện hiển thị**. Không nên giả định nếu biến thể đang chọn trả 404 thì browser tự thử mọi URL còn lại như một chiến lược khôi phục lỗi mạng.

### 7.3. `loading="lazy"` cũng không phải xử lý lỗi

```html
<img
  src="/images/appendix.webp"
  alt="Sơ đồ bổ sung về các tài nguyên của trang"
  loading="lazy"
  width="960"
  height="540">
```

Lazy-loading giúp trì hoãn request trong điều kiện phù hợp, không tự cung cấp bản thay thế khi request cuối cùng lỗi. Ảnh LCP đầu trang thường không nên bị lazy-load một cách máy móc.

### 7.4. Responsive layout khi ảnh mất

Đừng cố định container bằng những chiều cao quá lớn khiến alt/text bị cắt hoặc đè lên nội dung. Kiểm thử với ảnh bị chặn và zoom 200–400% để bảo đảm phần chữ vẫn dễ đọc.

## 8. `picture`: lựa chọn nguồn, không phải bảo đảm retry khi lỗi

`picture` cho phép chọn nguồn theo `media` và `type`:

```html
<picture>
  <source
    media="(max-width: 40rem)"
    srcset="/images/diagram-mobile.webp"
    type="image/webp">

  <source
    srcset="/images/diagram-wide.avif"
    type="image/avif">

  <img
    src="/images/diagram-wide.jpg"
    alt="Sơ đồ cấu trúc HTML với ba vùng header, main và footer"
    width="960"
    height="540">
</picture>
```

### 8.1. Vai trò của `img`

`img` là phần tử cung cấp nội dung hình ảnh, alt và fallback source khi browser không chọn `source` nào phù hợp. `picture` không tự tạo alt; phải đặt trên `img`.

### 8.2. Sai lầm phổ biến

Nghĩ rằng “AVIF trả 404 thì tự động chuyển sang JPG” trong mọi trường hợp là không an toàn. `picture` chủ yếu giải quyết **lựa chọn dựa trên hỗ trợ định dạng và điều kiện nguồn**. Khi browser đã chọn URL nhưng mạng lỗi, không có cam kết retry mọi URL trong `picture` theo ý định của tác giả.

### 8.3. Giữ nội dung chữ bên ngoài

Đối với sơ đồ quan trọng, vẫn viết lời giải thích, kết luận hoặc danh sách ở HTML. Nếu tất cả biến thể ảnh bị lỗi, người đọc còn hiểu bài.

### 8.4. Kiểm tra URL được chọn

Có thể quan sát trong DevTools hoặc:

```js
const img = document.querySelector("#diagram");

if (img instanceof HTMLImageElement) {
  console.log(img.currentSrc);
}
```

Nếu thử code này, gắn `id="diagram"` vào `img` cần kiểm tra. `currentSrc` phản ánh URL ảnh được chọn, hữu ích khi tìm nguồn lỗi trong `picture`/`srcset`.

## 9. CSS background, pseudo-element và icon

Đặt một thông điệp quan trọng chỉ trong CSS:

```css
.callout {
  background-image: url("/images/warning-text.png");
}
```

là lựa chọn mong manh. Nếu CSS hoặc ảnh lỗi, câu cảnh báo mất hoàn toàn; background image không có `alt`.

### 9.1. Sai: hình duy nhất chứa nội dung

```html
<div class="exam-warning"></div>
```

```css
.exam-warning {
  background: url("/images/warning.png") no-repeat;
  min-height: 100px;
}
```

Nội dung “Hết hạn nộp bài vào ngày...” chỉ nằm trong ảnh.

### 9.2. Tốt: chữ là nguồn thông tin

```html
<aside aria-labelledby="warning-title">
  <h2 id="warning-title">Lưu ý hạn nộp</h2>
  <p>
    Hãy gửi bài trước thời hạn được ghi trong hệ thống.
  </p>
</aside>
```

```css
aside {
  border-inline-start: 0.3rem solid currentColor;
  padding-inline-start: 1rem;
  background-image: url("/images/decorative-pattern.svg");
}
```

Ảnh nền chỉ tạo điểm nhấn; nếu ảnh hoặc CSS lỗi, lời nhắc vẫn tồn tại.

### 9.3. Không dùng pseudo-element làm tên điều khiển

```css
.save-button::before {
  content: "Lưu";
}
```

Nếu HTML chỉ có `<button class="save-button"></button>`, ý nghĩa có thể phụ thuộc CSS và công nghệ hỗ trợ có thể công bố nội dung generated không nhất quán. Nên viết chữ thật:

```html
<button type="submit" class="save-button">Lưu bài</button>
```

### 9.4. Icon fonts có rủi ro biến thành ký tự lạ

Nút được tạo bằng glyph từ font riêng có thể hiện ô vuông nếu font không tải. Nên dùng chữ thấy được hoặc accessible name rõ:

```html
<button type="submit">
  <span aria-hidden="true">🔎</span>
  Tìm bài học
</button>
```

Emoji mang sắc thái/hiển thị khác nhau; khi dùng icon chỉ để trang trí, văn bản “Tìm bài học” mới là thông tin chính.

## 10. JavaScript thay ảnh khi lỗi: chỉ là lớp tăng cường

JavaScript có thể thay URL ảnh lỗi bằng một ảnh khác hoặc hiển thị thông báo. Nhưng **không nên dùng nó làm cơ chế duy nhất cung cấp ý nghĩa của ảnh**.

### 10.1. Một ví dụ `onerror` đơn giản

```html
<img
  src="/images/lesson-diagram.webp"
  alt="Sơ đồ các phần chính của trang HTML"
  width="960"
  height="540">
```

Có thể dùng script riêng để hiển thị thông báo khi ảnh không tải, nhưng dù script bị chặn, alt và phần giải thích chữ cần còn.

### 10.2. Tránh vòng lặp thay URL khi cả hai nguồn đều lỗi

Mẫu không an toàn về logic:

```js
image.onerror = () => {
  image.src = "/images/fallback.png";
};
```

Nếu fallback cũng lỗi và handler vẫn chạy mỗi lần, việc gán lại cùng URL có thể tạo vòng lặp request/error. Nếu muốn chuyển nguồn, hãy dùng biến trạng thái một lần.

### 10.3. Nâng cấp có giới hạn

```html
<figure>
  <img
    id="diagram"
    src="/images/lesson-diagram.webp"
    alt="Sơ đồ từ tài liệu HTML đến DOM"
    width="960"
    height="540">

  <figcaption>
    HTML được browser phân tích thành DOM;
    DOM cung cấp cấu trúc cho việc hiển thị.
  </figcaption>
</figure>

<p id="diagram-error" role="status"></p>
```

```js
const image = document.querySelector("#diagram");
const message = document.querySelector("#diagram-error");

if (image && message) {
  function markUnavailable() {
    message.textContent =
      "Hình minh họa hiện không tải được. " +
      "Bạn vẫn có thể đọc mô tả ngay dưới hình.";
  }

  image.addEventListener("error", markUnavailable);

  // Script có thể chạy sau khi request ảnh đã thất bại.
  if (image.complete && image.naturalWidth === 0) {
    markUnavailable();
  }
}
```

Đoạn trên là **enhancement**: nó không cần chạy để người đọc hiểu quy trình, vì `figcaption` vẫn còn.

### 10.4. Giới hạn của kiểm tra ảnh

`complete` và `naturalWidth` có những chi tiết riêng theo loại ảnh/browser; đừng dùng một điều kiện đơn lẻ làm cơ sở quyết định xóa hoặc thay nội dung quan trọng. Nếu hình vẽ chứa dữ liệu phức tạp, cần bản chữ/bảng dữ liệu độc lập.

### 10.5. Không tạo HTML từ tên file/URL không tin cậy

Khi đưa lỗi hoặc dữ liệu ảnh vào giao diện, dùng `textContent` cho chữ. Đừng ghép response hoặc URL không được kiểm tra vào `innerHTML`.

## 11. Font tải lỗi: browser phải có đường hiển thị chữ

Một câu tiếng Việt không nên biến mất chỉ vì font thương hiệu không tải. Cách bảo vệ cơ bản:

```css
body {
  font-family:
    "Lesson Sans",
    system-ui,
    -apple-system,
    "Segoe UI",
    Arial,
    sans-serif;
}
```

Browser sẽ thử các font trong danh sách theo điều kiện và glyph coverage. Đừng dựa vào một font duy nhất.

### 11.1. Khai báo `@font-face`

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-regular.woff2") format("woff2");
  font-style: normal;
  font-weight: 400;
  font-display: swap;
}

body {
  font-family: "Lesson Sans", system-ui, sans-serif;
}
```

`font-display: swap` cho phép một giai đoạn sử dụng font fallback khi web font chưa sẵn sàng theo cơ chế browser, giúp tránh chờ vô hạn mới thấy chữ.

### 11.2. Font fallback không nhất thiết giống hệt bản thiết kế

Ký tự có thể khác chiều rộng, chiều cao dòng hoặc độ đậm. Cần kiểm tra:

- Tiêu đề không bị cắt khi font thay đổi.
- Button không mất nhãn vì width cố định quá nhỏ.
- Input/textarea vẫn chứa ký tự dài.
- Dấu tiếng Việt hiển thị đầy đủ.
- Zoom 200–400% và các kích thước viewport.
- Không có layout shift gây mất focus hoặc khiến nút dịch chuyển khó bấm.

### 11.3. `font-display` là lựa chọn có đánh đổi

Một số giá trị phổ biến:

| Giá trị | Ý nghĩa khái quát |
| --- | --- |
| `auto` | Browser quyết định chiến lược hiển thị |
| `block` | Cho phép một giai đoạn block khi chưa có font, sau đó swap theo quy tắc |
| `swap` | Ưu tiên dùng fallback nhanh, rồi thay web font khi sẵn sàng |
| `fallback` | Giảm thời gian block và giới hạn khoảng hoán đổi theo cơ chế |
| `optional` | Browser có thể bỏ qua việc thay font trong một số điều kiện để giữ ổn định |

Chọn theo trải nghiệm và đo trên thiết bị thực; `swap` không tự bảo đảm CLS bằng 0. Không nên dùng các giá trị chỉ theo thói quen mà không hiểu hành vi.

### 11.4. FOIT và FOUT

- **FOIT** (*Flash of Invisible Text*): chữ tạm không hiển thị trong thời gian chờ font theo chiến lược áp dụng.
- **FOUT** (*Flash of Unstyled Text*): chữ hiển thị bằng font dự phòng rồi chuyển sang web font.

Mục tiêu của bài không phải loại bỏ bằng mọi giá các thay đổi thị giác, mà là **giữ chữ đọc được và bố cục ổn định hợp lý**.

## 12. Font tiếng Việt, glyph, CORS và lỗi định dạng

### 12.1. Font phải thực sự hỗ trợ chữ cần dùng

Một font chỉ có Latin cơ bản có thể không chứa đủ dấu tiếng Việt. Browser có thể kết hợp glyph từ nhiều font hoặc fallback, làm đoạn chữ trông không đồng nhất. Kiểm tra các chữ có dấu như:

```text
Tiếng Việt: ă, â, đ, ê, ô, ơ, ư,
ắ, ằ, ẵ, ặ, ấ, ầ, ễ, ộ, ớ, ừ, ự.
```

Không giải quyết vấn đề bằng cách thay toàn bộ chữ có dấu thành ảnh.

### 12.2. Khi dùng `unicode-range`

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson-vietnamese.woff2") format("woff2");
  font-display: swap;
  unicode-range: U+0102-0103, U+0110-0111, U+0128-0129,
                 U+0168-0169, U+01A0-01A1, U+01AF-01B0,
                 U+0300-0301, U+0303-0304, U+0308-0309,
                 U+0323;
}
```

Đây là **đoạn ví dụ khái niệm**, chưa phải tập codepoint đầy đủ cho mọi văn bản tiếng Việt. Khi subset font, cần công cụ/build chính xác và kiểm tra ký tự thực tế; nếu thiếu glyph, font fallback có thể được dùng.

### 12.3. Font cross-origin và CORS

Web font tải từ origin khác thường chịu kiểm tra CORS. Font URL có thể trả 200 nhưng vẫn bị browser từ chối vì response không đáp ứng policy.

Nếu font công khai:

```http
Access-Control-Allow-Origin: https://learn.example.org
Content-Type: font/woff2
```

là một ví dụ header CORS tùy trường hợp. Phải thiết kế đúng origin, credentials và cache; **không tùy tiện mở CORS cho dữ liệu nhạy cảm**.

### 12.4. Font preload cần mode phù hợp

```html
<link
  rel="preload"
  href="/fonts/lesson-regular.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
```

Font preload thường cần `crossorigin` để match với CORS mode của font request, kể cả khi URL cùng origin. Nếu không khớp, browser có thể tải font hai lần. Nhưng bài học về chịu lỗi **không buộc preload mọi font**; font không quan trọng đầu trang có thể không nên tải trước.

### 12.5. Lỗi font không nên làm mất icon chức năng

Nếu một icon font chứa glyph “xóa”, mất font có thể làm nút trống. Bên cạnh icon phải có accessible name hoặc text trực quan:

```html
<button type="button" aria-label="Xóa mục đã chọn">
  <span aria-hidden="true" class="trash-icon"></span>
</button>
```

Nút trên có tên cho công nghệ hỗ trợ, nhưng **người dùng nhìn bình thường vẫn cần dấu hiệu thị giác** khi icon lỗi. Thực tế, thêm chữ “Xóa” vào nút sẽ bền vững hơn nếu không bị hạn chế thiết kế:

```html
<button type="button">
  Xóa mục đã chọn
</button>
```

## 13. Audio: transcript là bản thay thế nội dung, không chỉ đường tải

Với âm thanh có lời, nếu audio không phát vì mạng hoặc thiết bị, người học cần truy cập nội dung bằng chữ khi phù hợp:

```html
<section aria-labelledby="audio-title">
  <h2 id="audio-title">Phỏng vấn về HTML</h2>

  <audio controls preload="metadata">
    <source src="/media/interview.opus" type="audio/ogg">
    <source src="/media/interview.mp3" type="audio/mpeg">

    <p>
      Trình duyệt của bạn không hỗ trợ phần tử audio này.
      <a href="/media/interview.mp3">Tải tệp âm thanh</a>.
    </p>
  </audio>

  <h3>Bản chép lời</h3>
  <p>
    Người dẫn: HTML định nghĩa cấu trúc nội dung của trang.
    Khách mời: Phần tử ngữ nghĩa giúp việc điều hướng dễ hơn.
  </p>

  <p>
    <a href="/tai-lieu/interview-full">
      Đọc toàn bộ bản chép lời
    </a>.
  </p>
</section>
```

### 13.1. Nội dung trong `audio` có tác dụng gì?

Nội dung con của phần tử audio có thể là fallback khi browser **không hỗ trợ phần tử**. Nhưng nếu browser hỗ trợ audio mà URL không tải/codec không giải mã được, **không nên mong đoạn fallback bên trong tự xuất hiện đúng lúc**.

Do đó, bản chép lời và đường thay thế **đặt bên ngoài audio** mới là phần quan trọng để trang vẫn hiểu được khi nguồn lỗi.

### 13.2. `source` khác transcript

Các `source` cho browser chọn định dạng media có thể phát. Chúng không giải thích nội dung đã nói. Transcript chuyển nội dung lời nói thành chữ, phục vụ người không nghe được và người gặp lỗi phát âm thanh.

### 13.3. Audio không có lời

Với nhạc hoặc âm thanh phi ngôn ngữ quan trọng cho bài học, nội dung thay thế có thể cần mô tả đặc tính âm thanh, nhịp/đặc điểm hoặc ý nghĩa trong ngữ cảnh. Không nên tạo transcript lời nói giả cho một đoạn không có lời.

### 13.4. Kiểm soát tải dữ liệu

`preload="none"` hoặc `preload="metadata"` là các **hint**, không phải bảo đảm tuyệt đối browser tải chính xác bao nhiêu byte. Không nên ép tải một bản ghi âm dài khi người dùng chưa chọn nghe.

## 14. Video: caption, transcript và mô tả phần hình

Ví dụ bài giảng video có tiếng nói và thao tác trên màn hình:

```html
<section aria-labelledby="video-title">
  <h2 id="video-title">Cách dùng DevTools Network</h2>

  <video
    controls
    playsinline
    preload="metadata"
    width="960"
    height="540"
    poster="/images/network-poster.webp">

    <source src="/media/network-guide.webm" type="video/webm">
    <source src="/media/network-guide.mp4" type="video/mp4">

    <track
      kind="captions"
      src="/media/network-guide.vi.vtt"
      srclang="vi"
      label="Tiếng Việt"
      default>

    <p>
      Trình duyệt không hỗ trợ phần tử video.
      <a href="/media/network-guide.mp4">
        Tải video bài học
      </a>.
    </p>
  </video>

  <p>
    <a href="/html/network-guide-transcript">
      Đọc bản chép lời và mô tả thao tác trong video
    </a>.
  </p>
</section>
```

### 14.1. `controls` giúp gì?

Controls native cho phép phát/tạm dừng/tua âm lượng theo hỗ trợ trình duyệt. Không tự xây UI chỉ bằng một loạt `div` và click handler nếu không thật sự cần, vì hành vi keyboard và accessibility phức tạp.

### 14.2. `track kind="captions"`

Captions đồng bộ lời nói và những âm thanh cần thiết với thời gian video; người không nghe được có thể theo dõi. Cần chuẩn bị tệp VTT hợp lệ, đúng ngôn ngữ và nội dung.

Ví dụ tệp `network-guide.vi.vtt`:

```text
WEBVTT

00:00:00.000 --> 00:00:03.000
Mở DevTools và chọn tab Network.

00:00:03.000 --> 00:00:06.500
Reload trang để ghi lại các request đầu tiên.
```

Đây chỉ là mẫu VTT ngắn để minh họa, không phải caption đầy đủ của một video dài.

### 14.3. Transcript khác caption

- **Captions:** đồng bộ theo thời gian khi video phát.
- **Transcript:** đọc nội dung theo văn bản mà không cần media phát, thuận tiện khi video lỗi hoặc người dùng muốn tìm kiếm nội dung.
- **Mô tả âm thanh/nội dung hình ảnh:** có thể cần bổ sung nếu thông tin quan trọng chỉ có trên hình, chẳng hạn vị trí menu hoặc trạng thái màn hình không được đọc thành lời.

Nếu video hướng dẫn click một nút mà lời nói chỉ là “bấm ở đây”, transcript y nguyên lời nói **chưa đủ**. Cần mô tả nút nào, ở đâu và kết quả.

### 14.4. Poster không có `alt` như `img`

`poster` trên `video` là đường URL ảnh hiển thị trước khi phát. Nó không thay thế tên/mô tả cho nội dung video. Hãy dùng heading, câu giới thiệu, transcript và các nhãn thích hợp.

### 14.5. Nội dung bên trong `video` không giải quyết mọi lỗi tải

Browser đã hỗ trợ `video` nhưng file MP4/WebM lỗi thì fallback paragraph bên trong thường **không tự xuất hiện**. Luôn có link/transcript **bên ngoài** để người dùng vẫn có đường tiếp cận.

## 15. Media codec, MIME và những lỗi không hiển nhiên

Hai nguồn `video` không tự bảo đảm phát được trên mọi thiết bị. Browser chọn nguồn theo thông tin hỗ trợ và có thể thất bại vì codec bên trong container.

### 15.1. `type` cho media source

```html
<video controls>
  <source src="/media/lesson.webm" type="video/webm">
  <source src="/media/lesson.mp4" type="video/mp4">
</video>
```

`type` giúp browser xem xét nguồn có thể hỗ trợ. Nhưng container “MP4” chưa nói hết codec của video/audio bên trong; cần kiểm tra file thật và các browser mục tiêu.

### 15.2. Server gửi sai MIME

Nếu URL là MP4 nhưng response trả `text/html` hoặc một trang đăng nhập, browser có thể không phát được dù URL trả HTTP 200. Kiểm tra status, redirect, `Content-Type` và response thực tế.

### 15.3. Media error event

Có thể dùng JavaScript hiển thị thông báo:

```js
const video = document.querySelector("#lesson-video");
const note = document.querySelector("#video-error");

if (video && note) {
  video.addEventListener("error", () => {
    note.textContent =
      "Không phát được video. Hãy đọc bản hướng dẫn bằng chữ.";
  });
}
```

Tuy nhiên, xử lý lỗi media có thể liên quan sự kiện trên `source`, `video` và trạng thái của media element. Đừng dựa vào một event duy nhất để khẳng định mọi dạng lỗi đã được phát hiện. Quan trọng hơn: **bản hướng dẫn bằng chữ phải có sẵn dù script này không chạy**.

### 15.4. `play()` có thể bị từ chối

```js
try {
  await video.play();
} catch (error) {
  // Ví dụ: autoplay policy hoặc hạn chế ngữ cảnh.
  console.error(error);
}
```

Đoạn trên cần đặt trong async function/module hỗ trợ. Promise bị từ chối không nhất thiết có nghĩa file hỏng: có thể do browser chặn autoplay. Vì vậy, hãy giữ controls để người dùng chủ động phát.

### 15.5. Đừng mặc định tự phát media quan trọng

Autoplay gây tiêu tốn dữ liệu, có thể gây khó chịu và còn chịu policy trình duyệt. Trên trang học, người dùng nên có quyền chủ động chọn nghe/xem; đừng làm nội dung chữ phụ thuộc vào việc media tự phát.

## 16. `iframe`: tài liệu con không tải được nhưng trang mẹ vẫn hữu ích

`iframe` nhúng một tài liệu HTML khác trong trang hiện tại. Ví dụ trang học muốn cho xem ví dụ chạy thử:

```html
<section aria-labelledby="preview-title">
  <h2 id="preview-title">Ví dụ tương tác</h2>

  <p>
    Ví dụ hiển thị một tài liệu HTML có heading,
    đoạn văn và liên kết.
  </p>

  <iframe
    src="/examples/semantic-page.html"
    title="Bản xem trước trang HTML ngữ nghĩa"
    width="800"
    height="450"
    loading="lazy">
  </iframe>

  <p>
    <a href="/examples/semantic-page.html">
      Mở ví dụ trong trang riêng
    </a>.
  </p>

  <p>
    Nếu bản xem trước không hiển thị,
    bạn vẫn có thể đọc mô tả và mở liên kết bên trên.
  </p>
</section>
```

### 16.1. `title` cho `iframe`

`title` giúp công nghệ hỗ trợ nhận biết nội dung/đích của khung nhúng. Không dùng `title="iframe"` hoặc `title="video"` nếu có thể mô tả cụ thể hơn.

### 16.2. Liên kết ngoài iframe là đường dự phòng đáng tin hơn

Nội dung con đặt **bên trong** `iframe` không phải một cơ chế chắc chắn để hiển thị khi tài liệu nhúng trả 404, bị CSP từ chối hoặc trình duyệt hỗ trợ iframe nhưng mạng lỗi. Hãy đặt **liên kết và tóm tắt bên ngoài**.

### 16.3. Trường hợp tài liệu bên thứ ba

```html
<iframe
  src="https://docs.example.org/guide"
  title="Hướng dẫn tích hợp từ nhà cung cấp"
  loading="lazy">
</iframe>

<p>
  <a href="https://docs.example.org/guide">
    Mở hướng dẫn trên website nhà cung cấp
  </a>.
</p>
```

Đường link có thể mở tài liệu theo cách mà nhà cung cấp cho phép, trong khi họ có thể không cho phép **nhúng** qua `X-Frame-Options` hoặc CSP `frame-ancestors`.

### 16.4. Link không nhất thiết giải quyết mọi lỗi

Nếu nguồn đã bị xóa, đường link cũng có thể trả 404. Với thông tin học tập thiết yếu, cần thêm **bản tóm tắt hoặc nội dung HTML do mình kiểm soát** để người học vẫn hoàn thành mục tiêu.

### 16.5. `loading="lazy"` không phải dấu hiệu lỗi

Khi iframe ở xa dưới viewport, browser có thể trì hoãn tải. Đừng báo “iframe hỏng” chỉ vì request chưa bắt đầu trong lần mở trang đầu.

## 17. Cross-origin, CSP, sandbox và lỗi iframe khó quan sát

Một iframe có thể không hiển thị vì:

- Server gửi `X-Frame-Options` không cho nhúng.
- CSP `frame-ancestors` từ phía tài liệu đích từ chối ancestor.
- CSP `frame-src` của trang cha không cho tải origin.
- Mixed content (trang HTTPS cố nhúng HTTP trong điều kiện bị chặn).
- Tài liệu đích trả lỗi hoặc chuyển hướng sang đăng nhập.
- Người dùng chặn nội dung bên thứ ba.
- Sandbox hoặc permission policy ngăn một chức năng.
- Kết nối lỗi hoặc DNS không truy cập được.

### 17.1. Không dựa vào `iframe.onload` để xác nhận nội dung thành công

`load` của iframe có thể được phát ra trong những trường hợp nội dung thực tế **không sử dụng được**; và `error` thường không phải tín hiệu đáng tin để biết mọi lỗi tải tài liệu nhúng. Việc một handler `load` chạy không chứng minh người dùng có thể đọc/chạm vào nội dung bên trong.

### 17.2. Same-origin policy

Trang cha không được tự do đọc DOM của iframe cross-origin. Đừng viết:

```js
const text = iframe.contentDocument.body.innerText;
```

rồi giả định luôn đọc được nội dung nhúng bên thứ ba. Với cross-origin, truy cập như vậy có thể bị chặn; đây là bảo vệ bảo mật, không phải lỗi cần vượt qua.

### 17.3. `postMessage` chỉ khi hai bên phối hợp

Nếu bạn quản lý cả trang cha và trang nhúng, có thể thiết kế một giao thức `postMessage` để iframe báo “đã sẵn sàng”, nhưng cần kiểm tra `origin` và cấu trúc dữ liệu nhận được. **Không** mặc định tin mọi message gửi đến từ bất kỳ nguồn nào.

Ngay cả khi có handshake, vẫn phải có link/nội dung nền cho trường hợp iframe không khởi động.

### 17.4. `sandbox` là biện pháp bảo vệ có đánh đổi

```html
<iframe
  src="/examples/untrusted-preview.html"
  sandbox
  title="Bản xem trước ví dụ bị hạn chế quyền">
</iframe>
```

`sandbox` hạn chế nhiều khả năng của tài liệu nhúng. Không nên nới quyền bừa chỉ để một demo hoạt động; thay vào đó, thiết kế ví dụ phù hợp và tìm hiểu các token sandbox cần thiết.

### 17.5. Bảo mật và khả năng chịu lỗi không loại trừ nhau

Nếu CSP cần chặn một nguồn không đáng tin cậy, **đừng bỏ CSP** chỉ để iframe hiện. Hãy cung cấp đường thay thế an toàn như nội dung HTML nội bộ hoặc link đã đánh giá.

## 18. PDF và tài liệu nhúng bằng `object` hoặc `embed`

PDF thuận tiện cho việc phát hành tài liệu in, nhưng khả năng hiển thị trong browser phụ thuộc viewer, thiết bị, header và thiết lập người dùng. PDF không tự bảo đảm các yếu tố accessibility như heading/tagging hoặc thứ tự đọc.

### 18.1. Dùng `object` với nội dung dự phòng

```html
<section aria-labelledby="pdf-title">
  <h2 id="pdf-title">Tài liệu tham khảo</h2>

  <p>
    Tài liệu hướng dẫn cách tổ chức một trang HTML
    với header, main và footer.
  </p>

  <object
    data="/docs/html-semantics.pdf"
    type="application/pdf"
    width="100%"
    height="600">
    <p>
      Không thể nhúng tài liệu ở môi trường này.
      <a href="/docs/html-semantics.pdf">
        Mở hoặc tải tài liệu PDF
      </a>.
    </p>
  </object>

  <p>
    <a href="/docs/html-semantics.pdf">
      Mở tài liệu PDF trong trang riêng
    </a>.
  </p>

  <p>
    <a href="/docs/html-semantics.html">
      Đọc phiên bản HTML của tài liệu
    </a>.
  </p>
</section>
```

### 18.2. Giới hạn của fallback nằm trong `object`

Nội dung fallback bên trong `object` có thể xuất hiện khi không thể biểu diễn đối tượng theo quy tắc. Nhưng trình duyệt/viewer PDF có thể hiển thị giao diện lỗi riêng hoặc vùng trống trong một số tình huống; **đừng bảo đảm** fallback trong object luôn xuất hiện với mọi HTTP/network failure.

Bởi vậy, link **bên ngoài** object và bản HTML thay thế vẫn quan trọng.

### 18.3. `embed` có ít chỗ cho nội dung fallback

```html
<embed
  src="/docs/html-semantics.pdf"
  type="application/pdf"
  width="800"
  height="600">
```

`embed` là phần tử void, không chứa nội dung fallback HTML bên trong như `object`. Nếu sử dụng, cần **tóm tắt/link ngoài**.

### 18.4. Bản HTML không phải chỉ là link “Tải PDF”

Nếu PDF chứa nội dung bắt buộc để học và người dùng không thể mở PDF, link download đơn thuần có thể chưa đủ. Hãy cân nhắc một trang HTML với heading, bảng, hình/alt và phần giải thích tương đương.

### 18.5. Khả năng tiếp cận của PDF

PDF thật cần cấu trúc được gắn thẻ, thứ tự đọc, ngôn ngữ, tên các phần, alt của hình và các biểu mẫu phù hợp khi có. Chỉ đặt PDF vào `object`/`iframe` không làm PDF tự trở nên dễ tiếp cận.

### 18.6. Không ép download khi không cần

Thuộc tính `download` trên link có phạm vi và điều kiện hỗ trợ; browser có thể chọn mở PDF hoặc tải xuống theo policy. Hãy dùng văn bản link phù hợp như “Mở hoặc tải PDF” khi chưa chắc hành vi cụ thể.

## 19. SVG và Canvas: đồ họa không được là nguồn thông tin duy nhất

### 19.1. SVG được nhúng như ảnh

```html
<img
  src="/images/dom-tree.svg"
  alt="Cây DOM gồm html chứa head và body"
  width="800"
  height="500">
```

Nếu SVG không tải/parse được như ảnh, alt vẫn cung cấp tóm tắt. Với sơ đồ nhiều thông tin, cần mô tả dài hoặc bản chữ bên cạnh.

### 19.2. Inline SVG với `title` và `desc`

```html
<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 300 100"
  role="img"
  aria-labelledby="svg-title svg-desc">

  <title id="svg-title">Luồng xử lý HTML</title>
  <desc id="svg-desc">
    Mũi tên từ HTML sang DOM rồi tới hiển thị.
  </desc>

  <rect x="10" y="20" width="70" height="50" fill="none"
        stroke="currentColor"/>
  <rect x="110" y="20" width="70" height="50" fill="none"
        stroke="currentColor"/>
  <rect x="220" y="20" width="70" height="50" fill="none"
        stroke="currentColor"/>
  <text x="20" y="50">HTML</text>
  <text x="130" y="50">DOM</text>
  <text x="228" y="50">Paint</text>
  <path d="M80 45 H108 M180 45 H218" stroke="currentColor"
        fill="none"/>
</svg>

<p>
  Trình duyệt phân tích HTML thành DOM rồi kết hợp
  thông tin hiển thị để bố trí và vẽ trang.
</p>
```

Đây là **minh họa giản lược**. SVG có title/desc hỗ trợ đặt tên/mô tả cho đồ họa; đoạn chữ ngoài SVG vẫn là đường đọc nếu SVG không hiển thị hoặc công nghệ hỗ trợ xử lý không nhất quán.

### 19.3. Canvas có fallback content nhưng không đủ cho lỗi JS

```html
<canvas id="network-chart" width="800" height="400">
  <p>
    Biểu đồ minh họa tài nguyên được tải theo thời gian.
    <a href="#network-data">Xem bảng dữ liệu bên dưới</a>.
  </p>
</canvas>
```

Nội dung fallback trong `canvas` dành cho trường hợp môi trường không hỗ trợ canvas theo quy tắc. Nếu canvas được hỗ trợ nhưng JavaScript vẽ đồ thị lỗi, vùng canvas có thể **trống**, không tự hiện đoạn fallback.

### 19.4. Bảng dữ liệu bên ngoài Canvas

```html
<table id="network-data">
  <caption>Dữ liệu của biểu đồ Network</caption>
  <thead>
    <tr>
      <th scope="col">Tài nguyên</th>
      <th scope="col">Thời điểm hoàn tất</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>500 ms</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>620 ms</td>
    </tr>
    <tr>
      <th scope="row">Ảnh</th>
      <td>980 ms</td>
    </tr>
  </tbody>
</table>
```

Bảng ngoài canvas bảo đảm nội dung vẫn đọc được dù API canvas không hỗ trợ hoặc JS vẽ bị lỗi.

### 19.5. Đồ họa tương tác cần đường thao tác tương đương

Nếu một canvas cho người dùng chọn điểm dữ liệu, bảng tĩnh có thể chưa đủ cho **tác vụ**. Cân nhắc danh sách điều khiển HTML, form hoặc đường lọc dữ liệu thay thế có thể dùng bằng bàn phím.

## 20. Dùng DevTools để xác định tài nguyên lỗi ở tầng nào

Khi một ảnh/video/font/iframe không hiển thị, hãy phân biệt lỗi **mạng**, **chính sách** và **render**:

1. Mở DevTools **trước** khi reload trang.
2. Chọn **Network**, bật ghi request.
3. Nếu có điều hướng hoặc redirect, bật **Preserve log**.
4. Ghi trạng thái **Disable cache**, throttling và Service Worker.
5. Lọc theo Img, Font, Media, Doc hoặc URL cần kiểm tra.
6. Kiểm tra **Status, Request URL, Initiator, Type, Size/Transferred, Timing**.
7. Mở **Headers** để xem redirect, `Content-Type`, CORS/CSP và cache policy.
8. Mở **Console** nếu có lỗi decode, CSP, CORS, mixed content hoặc API.
9. Thử **chặn request** một cách có chủ đích để xem HTML thay thế có dùng được không.
10. Tắt JavaScript và CSS để kiểm tra phần cốt lõi còn hoạt động.
11. Đọc lại trải nghiệm bằng bàn phím và, khi có thể, công nghệ hỗ trợ.
12. Chỉ sửa sau khi có giả thuyết và đo lại.

### 20.1. Một bảng quan sát mẫu

| Hiện tượng | Bằng chứng cần tìm | Cải tiến hợp lý |
| --- | --- | --- |
| Ảnh 404 | Status 404, URL, Initiator | Sửa URL; giữ alt và mô tả chữ |
| Ảnh 200 nhưng lỗi | Content-Type/body, decode error | Sửa định dạng/tệp; giữ bản chữ |
| Font không dùng | Console CORS, Network Font | Sửa header/mode; có font fallback |
| Video không phát | Media request, codec, Console | Thêm nguồn được hỗ trợ, captions/transcript |
| Iframe trắng | CSP/X-Frame-Options/redirect | Không bỏ policy vô tội vạ; link và HTML nền |
| PDF viewer lỗi | Header và viewer support | Link mở/tải + bản HTML |
| Canvas trống | JS exception/Performance | Bảng dữ liệu HTML ngoài canvas |

### 20.2. Network request thành công khác nội dung hiển thị thành công

Một response hoàn tất ở 200 ms nhưng hình không xuất hiện vì decode không hỗ trợ. Một font được cache nhưng ký tự tiếng Việt thiếu glyph. Một iframe phát `load` nhưng document con chỉ là trang đăng nhập. Cần kiểm tra **nội dung thực người dùng nhận được**.

### 20.3. Không tự động làm yếu bảo mật để chữa lỗi nhúng

Nếu một bên không cho embedding, không nên bỏ CSP, nới sandbox hoặc dùng proxy bí mật chỉ để vượt chặn. Tìm phương án hợp lệ: link trực tiếp, API được phép sử dụng hoặc dữ liệu HTML do mình kiểm soát.

## 21. Trang HTML hoàn chỉnh: nhiều tài nguyên, một đường nội dung rõ

Trang minh họa dưới đây gồm:

- Nội dung giải thích chính trong HTML.
- Sơ đồ `img` có alt, caption và danh sách bước tương đương.
- `video` có nguồn/track và **transcript bên ngoài**.
- `iframe` cho bản xem thử, nhưng có link mở riêng và nội dung chữ.
- PDF nhúng trong `object` cùng link mở/tải và bản HTML.
- Link điều hướng và form đơn giản không cần JS.
- CSS và JavaScript chỉ làm đẹp/báo lỗi thêm; khi chúng mất, nội dung vẫn có.

### 21.1. `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1">

  <title>Trang HTML chịu lỗi | WEB_HTML</title>
  <meta
    name="description"
    content="Học cách giữ ý nghĩa khi ảnh, font,
             media hoặc tài liệu nhúng không tải.">

  <link rel="stylesheet" href="/assets/resilient.css">
  <script src="/assets/optional-notices.js" defer></script>
</head>

<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng khóa học">
      <a href="/html">Danh sách bài</a>
      <a href="/html/tro-giup">Trợ giúp</a>
    </nav>
  </header>

  <main id="main">
    <h1>Tài nguyên lỗi, nội dung vẫn có nghĩa</h1>

    <p>
      Trang này giải thích bằng chữ và dùng ảnh,
      video, tài liệu nhúng chỉ để bổ sung trải nghiệm.
    </p>

    <section aria-labelledby="dom-title">
      <h2 id="dom-title">HTML được phân tích thế nào?</h2>

      <p>
        Browser nhận HTML, phân tích thành các node DOM,
        rồi kết hợp CSS để tính layout và paint.
      </p>

      <ol>
        <li>Nhận tài liệu HTML.</li>
        <li>Tạo cây DOM.</li>
        <li>Tính kiểu, bố cục và hiển thị.</li>
      </ol>

      <figure>
        <img
          id="dom-diagram"
          src="/images/dom-pipeline.webp"
          alt="Ba giai đoạn: HTML, DOM và hiển thị"
          width="960"
          height="540">

        <figcaption>
          Sơ đồ hỗ trợ trình tự đã mô tả bằng chữ.
        </figcaption>
      </figure>

      <p id="diagram-notice" role="status"></p>
    </section>

    <section aria-labelledby="video-title">
      <h2 id="video-title">Video hướng dẫn</h2>

      <video
        id="lesson-video"
        controls
        preload="metadata"
        playsinline
        poster="/images/video-cover.webp"
        width="960"
        height="540">

        <source
          src="/media/dom-guide.webm"
          type="video/webm">

        <source
          src="/media/dom-guide.mp4"
          type="video/mp4">

        <track
          kind="captions"
          src="/media/dom-guide.vi.vtt"
          srclang="vi"
          label="Tiếng Việt"
          default>

        <p>
          Browser không hỗ trợ phần tử video.
          <a href="/media/dom-guide.mp4">
            Mở tệp video
          </a>.
        </p>
      </video>

      <p id="video-notice" role="status"></p>

      <h3>Bản hướng dẫn bằng chữ</h3>
      <ol>
        <li>Mở Developer Tools.</li>
        <li>Chọn tab Elements để xem DOM.</li>
        <li>Chọn Network để xem request tài nguyên.</li>
      </ol>

      <p>
        <a href="/html/dom-guide-transcript">
          Đọc bản transcript và mô tả chi tiết
        </a>.
      </p>
    </section>

    <section aria-labelledby="embed-title">
      <h2 id="embed-title">Ví dụ nhúng</h2>

      <p>
        Khung bên dưới minh họa một tài liệu HTML
        có heading, đoạn văn và liên kết.
      </p>

      <iframe
        src="/examples/semantic-page.html"
        title="Bản xem trước tài liệu HTML ngữ nghĩa"
        width="800"
        height="400"
        loading="lazy">
      </iframe>

      <p>
        <a href="/examples/semantic-page.html">
          Mở ví dụ trong trang riêng
        </a>.
      </p>
    </section>

    <section aria-labelledby="document-title">
      <h2 id="document-title">Tài liệu PDF tham khảo</h2>

      <p>
        Tài liệu mô tả cách tổ chức trang với
        header, main và footer.
      </p>

      <object
        data="/docs/semantic-html.pdf"
        type="application/pdf"
        width="100%"
        height="450">
        <p>
          Không thể nhúng tài liệu.
          <a href="/docs/semantic-html.pdf">
            Mở tệp PDF
          </a>.
        </p>
      </object>

      <p>
        <a href="/docs/semantic-html.pdf">
          Mở hoặc tải PDF
        </a>.
      </p>

      <p>
        <a href="/docs/semantic-html.html">
          Đọc tài liệu ở định dạng HTML
        </a>.
      </p>
    </section>

    <section aria-labelledby="feedback-title">
      <h2 id="feedback-title">Tự kiểm tra</h2>

      <form action="/bai-tap/resilient-media" method="post">
        <fieldset>
          <legend>
            Cách nào giữ thông tin khi ảnh sơ đồ bị lỗi?
          </legend>

          <label>
            <input
              type="radio"
              name="answer"
              value="text-equivalent"
              required>
            Có bản mô tả và dữ liệu bằng HTML
          </label>

          <label>
            <input
              type="radio"
              name="answer"
              value="image-only">
            Chỉ tải ảnh với URL dài hơn
          </label>
        </fieldset>

        <button type="submit">Gửi câu trả lời</button>
      </form>
    </section>
  </main>

  <footer>
    <p>Học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 21.2. Nội dung tồn tại khi JavaScript không chạy

- `h1`, các `h2`, giải thích và danh sách vẫn được server trả bằng HTML.
- Sơ đồ có alt và các bước tương đương.
- Video có bản hướng dẫn bằng chữ **nằm ngoài video**.
- Iframe có link riêng, PDF có link và bản HTML.
- Form có action/method/name và button submit thật.

Không có điều khiển nào chỉ tồn tại nhờ mã JS tạo nội dung cốt lõi.

### 21.3. Nội dung tồn tại khi CSS không tải

Các heading, link, ol, form và caption vẫn có thứ tự DOM có nghĩa. Người dùng có thể dùng keyboard với các control native. Cần kiểm thử focus mặc định và không dựa vào màu/ảnh nền để truyền trạng thái.

### 21.4. Những giới hạn cần nói rõ

Đây là **ví dụ minh họa**, không phải website đã triển khai. Các URL `/media/...`, `/docs/...`, `/examples/...` và endpoint POST cần được cung cấp thật trên server. Bản HTML thay thế PDF và bản transcript phải có nội dung đầy đủ; đặt link nhưng URL trả 404 chưa phải hoàn thành khả năng chịu lỗi.

## 22. CSS và JS nâng cao: thiếu chúng thì trang vẫn dùng được

### 22.1. CSS với font dự phòng

Tệp `/assets/resilient.css`:

```css
@font-face {
  font-family: "Lesson Sans";
  src: url("/fonts/lesson.woff2") format("woff2");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

body {
  margin-inline: auto;
  max-width: 56rem;
  padding: 1rem;
  line-height: 1.6;
  font-family: "Lesson Sans", system-ui, sans-serif;
}

img,
video,
iframe,
object {
  max-width: 100%;
}

img,
video {
  height: auto;
}

figure {
  margin-inline: 0;
}

a:focus-visible,
button:focus-visible,
input:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

@media (prefers-reduced-motion: reduce) {
  * {
    scroll-behavior: auto;
  }
}
```

Font lỗi → danh sách font fallback còn. CSS lỗi → cấu trúc nội dung vẫn đúng. CSS không tạo ra **tên** của link/button, chỉ trình bày.

### 22.2. JS bổ sung thông báo khi ảnh lỗi

Tệp `/assets/optional-notices.js`:

```js
const diagram = document.querySelector("#dom-diagram");
const diagramNotice = document.querySelector("#diagram-notice");

if (diagram && diagramNotice) {
  function showDiagramNotice() {
    diagramNotice.textContent =
      "Sơ đồ đang không tải được; " +
      "các bước bằng chữ vẫn ở phía trên.";
  }

  diagram.addEventListener("error", showDiagramNotice);

  // Khi script chạy muộn, lỗi ảnh có thể xảy ra trước đó.
  if (diagram.complete && diagram.naturalWidth === 0) {
    showDiagramNotice();
  }
}
```

### 22.3. JS thông báo media lỗi chỉ là tiện ích

```js
const video = document.querySelector("#lesson-video");
const videoNotice = document.querySelector("#video-notice");

if (video && videoNotice) {
  function showVideoNotice() {
    videoNotice.textContent =
      "Không phát được video. " +
      "Hãy đọc bản hướng dẫn bằng chữ bên dưới.";
  }

  video.addEventListener("error", showVideoNotice);
}
```

Lưu ý: media có những trạng thái và sự kiện lỗi khác nhau; một handler đơn lẻ không bắt được mọi trường hợp, đặc biệt khi metadata/source đã lỗi trước lúc gắn handler. Vì thế, bản chữ và link **đã luôn được hiển thị** trong HTML.

### 22.4. Vì sao không tự phát hiện iframe lỗi bằng `load`?

Iframe có thể phát `load` dù nội dung đích không hoạt động như người dùng mong muốn, và cross-origin hạn chế truy cập DOM. Mẫu này **không hứa một detector iframe hoàn hảo**. Link ngoài iframe là phương án chịu lỗi có thể kiểm chứng.

### 22.5. Đừng dựng nội dung lỗi từ HTML không tin cậy

Dùng `textContent` để ghi thông báo. Không lấy chuỗi URL, response hoặc query của người dùng ghép vào `innerHTML` tùy ý. Xử lý lỗi không được mở thêm rủi ro injection.

## 23. Hiệu năng, riêng tư và bảo mật khi thiết kế fallback

### 23.1. Không tải mọi phiên bản media chỉ để dự phòng

Nếu một video có MP4 và WebM, `source` giúp browser chọn nguồn. Không tự preload cả hai tệp lớn vào `head` “để chắc chắn” vì có thể tạo tải dữ liệu dư.

### 23.2. Đừng lazy-load ảnh thông tin đầu trang một cách máy móc

`loading="lazy"` giúp tránh tải ảnh ngoài màn hình khi phù hợp, nhưng ảnh LCP đầu trang thường cần được phát hiện sớm. Dù tối ưu thời điểm tải, bản chữ vẫn phải tồn tại để nội dung hiểu được trong lúc chờ.

### 23.3. Tài liệu nhúng bên thứ ba có chi phí khác

Iframe bên thứ ba có thể tạo request, cookies và script từ origin khác. Cân nhắc:

- Có thật sự cần nhúng ngay khi mở trang không?
- Liên kết mở ngoài có đủ cho phần nội dung không thiết yếu không?
- Người dùng có hiểu đang truy cập nội dung bên khác không?
- CSP, sandbox và các quyền được cấu hình hợp lý chưa?
- Nếu nguồn bên thứ ba mất hoặc chặn nhúng, phần nền còn đủ không?

### 23.4. Bản thay thế cũng cần được bảo trì

Nếu nội dung video đã sửa nhưng transcript không cập nhật, fallback có thể truyền kiến thức sai. Bản HTML của PDF và các bảng dữ liệu cũng cần có quy trình cập nhật cùng tài liệu nguồn.

### 23.5. Không làm yếu chính sách bảo mật vì tài nguyên phụ

Không bỏ CORS/CSP/sandbox chỉ để một font hoặc iframe phụ hiển thị. Xác định nguyên nhân và cấu hình đúng; nếu nguồn không được phép, dùng tài nguyên nội bộ hoặc liên kết hợp lệ.

### 23.6. Không log dữ liệu nhạy cảm khi điều tra

HAR và URL media/document có thể mang token, cookie, ID người dùng hoặc query chứa thông tin riêng tư. Dùng dữ liệu thử, loại bỏ bí mật và chia sẻ log qua kênh được kiểm soát.

## 24. Ma trận kiểm thử: từ tài nguyên lỗi đến tác vụ vẫn thành công

| Ca thử | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Chặn ảnh chính | DevTools Request blocking | Alt, caption, lời giải thích và bài tập còn |
| Ảnh 200 nhưng body sai | Mô phỏng response không phải ảnh | Browser có thể lỗi decode; nội dung chữ còn |
| Chặn web font | Chặn `.woff2` | Chữ tiếng Việt đọc được bằng system font |
| Font thiếu dấu | Thử font/subset thiếu glyph | Có fallback, không mất văn bản có dấu |
| Chặn CSS | Disable stylesheet | Heading, thứ tự đọc, link, form vẫn hợp lý |
| Chặn JavaScript | Disable JS | Không mất nội dung thay thế |
| Media 404 | Chặn video/audio URLs | Transcript/bản hướng dẫn chữ còn |
| Codec không hỗ trợ | Dùng file thử không hỗ trợ | Không mất transcript hoặc link |
| Captions 404 | Chặn `.vtt` | Không coi video có captions; transcript vẫn còn |
| Poster 404 | Chặn poster | Title/video transcript vẫn rõ |
| Iframe 404 | Đổi `src` tới URL không tồn tại | Link ngoài và mô tả HTML còn |
| CSP chặn iframe | Dùng chính sách kiểm thử hạn chế | Không xóa CSP để “sửa”; link ngoài còn |
| Iframe chuyển đăng nhập | Mô phỏng trang đích yêu cầu login | Bản tóm tắt ngoài khung còn |
| Object PDF lỗi | Chặn PDF | Link HTML ngoài object hoạt động |
| Browser không hiển thị PDF | Thử môi trường/viewer không hỗ trợ | Mở/tải PDF hoặc HTML được |
| Canvas script lỗi | Chặn module vẽ | Bảng dữ liệu nằm ngoài canvas vẫn có |
| Network Slow | Throttle trên di động | Văn bản cốt lõi xuất hiện trước media phụ |
| Offline sau load | Ngắt mạng khi mở video | Chữ và link cũ vẫn đọc được |
| Keyboard | Tab, Shift+Tab, Enter, Space | Link/form/controls native dùng được |
| Screen reader | Heading, alt, caption, iframe title | Tên/ý nghĩa rõ ràng, không lặp thừa |
| Zoom 200–400% | Phóng to và viewport hẹp | Không cắt chữ, nút hoặc bản thay thế |
| Reduced motion | Bật giảm chuyển động | Nội dung không phụ thuộc animation |

### 24.1. Trình tự kiểm thử có kiểm soát

1. Tải trang bình thường, ghi hành vi chuẩn.
2. Chặn **một** loại tài nguyên, không chặn tất cả cùng lúc ngay từ đầu.
3. Reload và quan sát.
4. Xác nhận HTML fallback thật sự dùng được.
5. Lặp lại với loại lỗi khác.
6. Chạy kết hợp nhiều lỗi sau khi từng đường đơn lẻ đã đạt.
7. Đo lại trên mạng chậm, bàn phím và thiết bị mục tiêu.
8. Ghi bằng chứng, ảnh chụp và điều kiện thử (không kèm dữ liệu nhạy cảm).

### 24.2. Đừng nhầm “tắt images” với “tắt JS”

Một trang có thể không tải ảnh nhưng JavaScript vẫn render được nội dung chữ; nếu tắt cả JS cùng lúc, không biết lỗi thuộc ảnh hay mã dựng DOM. Hãy kiểm thử độc lập trước khi thử tổ hợp.

### 24.3. Công nghệ hỗ trợ cần kiểm tra thủ công

Một công cụ tự động có thể báo “img có alt”, nhưng không biết alt có truyền đủ kết luận của sơ đồ hay không. Hãy đọc bằng screen reader hoặc kiểm tra nội dung tuyến tính để đánh giá **ý nghĩa**, không chỉ sự tồn tại của attribute.

## 25. Tiêu chí nghiệm thu: trang vẫn hiểu được nghĩa là gì?

Một bài học có thể được coi là chịu lỗi tốt nếu:

1. **Nội dung chính vẫn có:** tiêu đề, các luận điểm và các bước học không mất khi ảnh/font/media lỗi.
2. **Thông tin quan trọng còn tương đương:** dữ liệu biểu đồ ở HTML, transcript của video hoặc mô tả có đủ ngữ cảnh.
3. **Tác vụ cốt lõi còn thực hiện được:** điều hướng, đọc bài, làm bài và gửi form không phụ thuộc media.
4. **Không thông báo thành công giả:** trang không nói “video đã tải”, “bài đã gửi” hoặc “tài liệu đã lưu” khi chưa có xác nhận.
5. **Người dùng có lựa chọn:** mở trang/tài liệu khác, tải file hoặc đọc bản chữ phù hợp.
6. **Dễ tiếp cận:** bàn phím, heading, label, alt, caption và trạng thái không bị bỏ quên.
7. **Bảo mật không bị giảm:** CSP/CORS/sandbox giữ đúng mục đích.
8. **Cần dùng trên thiết bị thực:** trải nghiệm đáp ứng trong những môi trường browser và kết nối mục tiêu.

### 25.1. Không lấy “không trắng trang” làm chuẩn duy nhất

Một trang vẫn hiện logo nhưng mất toàn bộ bảng dữ liệu, tiêu đề bài và form khi PDF lỗi **không đạt** tiêu chí nội dung vẫn hiểu.

### 25.2. Không tự cam kết mọi lỗi sẽ có bản thay thế tương đương tuyệt đối

Một bài giảng phức tạp có tương tác trực tiếp có thể cần bài tập HTML riêng, ảnh mô tả, transcript hoặc hướng dẫn thay thế nhiều bước. Hãy nêu rõ phần nào đã được thay thế đầy đủ và phần nào còn cần khả năng cụ thể.

### 25.3. Đánh giá theo mục tiêu người dùng

Nếu người học muốn biết ba bước parse HTML và sơ đồ ảnh lỗi, danh sách ol có thể đáp ứng mục tiêu. Nếu họ cần thao tác trên một bản đồ nhúng để chọn vị trí, một link tới bản đồ có thể chưa đủ; cần form nhập địa chỉ/danh sách điểm hoặc cách chọn thay thế theo yêu cầu nghiệp vụ.

## 26. Những nhầm lẫn phổ biến cần tránh

**“Ảnh có `alt` là mọi sơ đồ đều truy cập đầy đủ.”** Không. Với dữ liệu phức tạp, cần mô tả và bảng dữ liệu độc lập.

**“Ảnh trang trí nên có `alt='decorative'`.”** Không. Ảnh trang trí thuần túy thường dùng `alt=""`.

**“Ảnh làm link chỉ cần alt mô tả màu sắc.”** Không. Nó phải truyền đạt đích/hành động khi ảnh là nhãn duy nhất.

**“Đã có `figcaption` thì không cần giải thích biểu đồ.”** Không nếu caption quá ngắn và biểu đồ có nhiều dữ liệu.

**“`srcset` là danh sách URL browser sẽ thử tuần tự khi mạng lỗi.”** Sai về mục đích; nó là cơ chế lựa chọn nguồn.

**“`picture` luôn fallback từ AVIF 404 sang JPG.”** Không có bảo đảm tổng quát như vậy.

**“Khai báo width/height làm ảnh tải nhanh hơn.”** Không trực tiếp. Chúng giúp browser dự kiến tỉ lệ/giảm layout shift.

**“Ảnh nền CSS có alt.”** Không. Nội dung quan trọng phải có HTML/ảnh semantic thích hợp.

**“Dùng icon font không có chữ vẫn bền vững.”** Font lỗi có thể làm biểu tượng biến mất hoặc thành glyph không hiểu được.

**“Đã có `font-display: swap` thì văn bản không dịch chuyển.”** Không. Font swap vẫn có thể gây thay đổi kích thước/bố cục.

**“Font có HTTP 200 nghĩa là đã được dùng.”** Không. Browser có thể từ chối do CORS, MIME hoặc thiếu glyph.

**“Đặt transcript bên trong `video` đủ để hiện khi video URL lỗi.”** Không. Khi phần tử video được hỗ trợ, nội dung fallback bên trong thường không hiện chỉ vì nguồn không phát.

**“`track kind=captions` là bản transcript đầy đủ.”** Không. Captions đồng bộ thời gian; transcript có vai trò khác, và video có thông tin hình cần mô tả thêm.

**“Poster video thay thế alt cho toàn video.”** Không. Poster không cung cấp ngữ nghĩa tương đương toàn bộ bài giảng.

**“Có hai `source` MP4/WebM là chắc chắn phát ở mọi browser.”** Không. Codec, file, MIME và policy đều ảnh hưởng.

**“Media `play()` reject chứng minh file hỏng.”** Không. Có thể do autoplay policy.

**“Iframe `load` phát nghĩa là người dùng đã đọc được nội dung.”** Không. Iframe có thể có trang lỗi/đăng nhập hoặc bị hạn chế.

**“Có thể đọc DOM cross-origin iframe để kiểm tra.”** Không theo same-origin policy.

**“Fallback viết bên trong iframe là đủ cho mọi lỗi nhúng.”** Không. Link và mô tả bên ngoài đáng tin hơn.

**“Nếu CSP chặn iframe thì bỏ CSP.”** Không. Cần giữ chính sách an toàn và dùng đường nội dung phù hợp.

**“`object` fallback luôn hiển thị với mọi lỗi PDF.”** Không bảo đảm ở mọi trình duyệt/viewer; link ngoài vẫn cần.

**“`embed` có chỗ chứa HTML fallback giống object.”** Không, `embed` là void element.

**“PDF luôn có cấu trúc accessible khi nhúng.”** Không. Chất lượng PDF riêng vẫn phải được kiểm tra.

**“Canvas có fallback content nên khi JS vẽ lỗi người dùng thấy fallback.”** Không mặc định; cần bảng/mô tả ngoài canvas.

**“Chỉ cần một đoạn `console.error` là người dùng biết media lỗi.”** Không. Thông báo hiển thị và bản thay thế phải phục vụ người dùng.

**“Thêm JS `onerror` là thay được `alt` và transcript.”** Không. JS có thể bị chặn/lỗi và không truyền toàn bộ nội dung.

**“Mọi URL media nên preload để đề phòng lỗi.”** Không. Nó có thể lãng phí byte và cạnh tranh với nội dung chính.

**“Tắt một tài nguyên trong DevTools giống mọi tình huống lỗi sản xuất.”** Không. Cần thử nhiều loại lỗi, browser, cache và thời điểm tải.

## 27. Bài tập thực hành

### Bài 1: Phân loại vai trò ảnh

Một trang có: icon ngôi nhà kèm chữ “Trang chủ”, ảnh sơ đồ DOM, ảnh nền trang trí, ảnh nút chỉ có biểu tượng kính lúp. Hãy viết cách xử lý `alt` hoặc chữ tương đương cho từng trường hợp.

### Bài 2: Sửa ảnh quan trọng

Cho:

```html
<img src="/images/process.png" alt="image">
```

Hình mô tả ba bước “Nhận HTML → Tạo DOM → Vẽ nội dung”. Hãy bổ sung HTML để trang vẫn truyền đạt ba bước khi hình lỗi.

### Bài 3: Đọc bảng khi biểu đồ hỏng

Biểu đồ cho HTML 500 ms, CSS 620 ms, ảnh 980 ms. Viết bảng HTML có `caption`, `th scope` và một câu kết luận phù hợp.

### Bài 4: `picture` và lựa chọn nguồn

Cho `picture` chứa AVIF và JPEG. Nếu AVIF được browser chọn nhưng server trả 404, có thể khẳng định browser luôn thử JPEG không? Cần làm gì để bảo toàn nghĩa của ảnh?

### Bài 5: CSS background

Một cảnh báo “Nộp bài trước hạn” chỉ nằm trong ảnh nền CSS. Hãy sửa thành HTML + CSS sao cho thông điệp vẫn hiện khi background hoặc stylesheet mất.

### Bài 6: Font fallback

```css
body {
  font-family: "Brand Font";
}
```

Web font bị chặn. Hãy sửa danh sách font và khai báo `@font-face` có `font-display` để tăng khả năng đọc.

### Bài 7: Chữ tiếng Việt

Một font hoạt động với “HTML Tutorial” nhưng có dấu tiếng Việt bị mất hoặc méo. Nêu ba kiểm tra và phương án dự phòng.

### Bài 8: Video và fallback content

Cho:

```html
<video controls>
  <source src="/media/lesson.mp4" type="video/mp4">
  <p>Không phát được video.</p>
</video>
```

Nếu browser hỗ trợ `video` nhưng file MP4 bị lỗi, đoạn `p` bên trong có chắc hiển thị không? Hãy bổ sung link/transcript đúng chỗ.

### Bài 9: Caption và transcript

Một video vừa có lời nói vừa có thao tác click menu trên màn hình. Hãy giải thích vai trò `track kind="captions"`, transcript và mô tả phần hình không được nói thành lời.

### Bài 10: Audio bị lỗi

Viết audio có hai `source`, controls và một đoạn transcript bên ngoài để người dùng vẫn hiểu nội dung nếu không phát được.

### Bài 11: Iframe bên thứ ba

Iframe dẫn tới trang tài liệu bên thứ ba; server từ chối nhúng bằng CSP. Có nên bỏ CSP phía mình hoặc tìm cách đọc DOM cross-origin không? Đề xuất ít nhất hai phương án thay thế.

### Bài 12: PDF nhúng

Viết `object type="application/pdf"` có fallback link bên trong, **và** link ngoài cùng bản HTML của tài liệu. Vì sao cả ba có ích?

### Bài 13: Canvas trống

Canvas biểu diễn ba request hoàn thành tại 500, 620 và 980 ms. JS bị lỗi trước khi vẽ. Thiết kế cách thể hiện HTML để người học vẫn hiểu dữ liệu.

### Bài 14: JavaScript ảnh lỗi

Một script `onerror` luôn gán `img.src = "/fallback.webp"`, nhưng file fallback cũng hỏng. Nêu rủi ro và cách khắc phục. Vì sao vẫn cần alt/bản chữ?

### Bài 15: DevTools chẩn đoán

Font trả 200 trong Network nhưng trang dùng font fallback. Liệt kê tối thiểu bốn nguyên nhân hoặc bằng chứng cần kiểm tra.

### Bài 16: Chi phí truyền dữ liệu

Một trang tự preload hai video 20 MiB và 30 MiB, dù người dùng chỉ đọc văn bản và không phát video. Giả sử mỗi lượt tải đủ 50 MiB, không có cache/hủy request. Sau 400 lượt không phát, bao nhiêu MiB và GiB dữ liệu được tải không cần thiết? Nêu giới hạn mô hình.

### Bài 17: Ma trận thử lỗi

Hãy đề xuất ít nhất tám ca kiểm thử cho một trang có sơ đồ, web font, video, iframe và PDF; gồm no-JS, mất mạng, bàn phím và screen reader.

### Bài 18: Thiết kế trang chịu lỗi hoàn chỉnh

Bạn chuẩn bị một bài học có sơ đồ pipeline, video hướng dẫn và PDF tham khảo. Hãy đề xuất HTML cấu trúc đúng, đường thay thế chữ, link dự phòng và hành vi khi CSS/JS/media thất bại. Nêu tiêu chí chứng minh người học vẫn hoàn tất được bài.

## 28. Đáp án tham khảo

### Đáp án bài 1

- Icon ngôi nhà **kèm chữ Trang chủ**: `alt=""` cho icon để tránh lặp tên link.
- Sơ đồ DOM có thông tin: alt ngắn mô tả mục đích và HTML liệt kê các mối quan hệ.
- Ảnh nền trang trí: không mang thông tin cốt lõi; không cần alt của ảnh nền, chữ vẫn nằm trong HTML.
- Nút chỉ có kính lúp: cần tên hành động “Tìm kiếm”, tốt nhất hiển thị chữ; nếu dùng ảnh làm nội dung duy nhất của nút, alt của ảnh phải truyền đạt chức năng.

### Đáp án bài 2

```html
<section aria-labelledby="flow-heading">
  <h2 id="flow-heading">Ba bước xử lý HTML</h2>

  <ol>
    <li>Nhận nội dung HTML.</li>
    <li>Phân tích HTML thành DOM.</li>
    <li>Tính bố cục và vẽ nội dung.</li>
  </ol>

  <img
    src="/images/process.png"
    alt="Sơ đồ ba bước: HTML đến DOM rồi đến hiển thị"
    width="960"
    height="540">
</section>
```

Nếu ảnh lỗi, danh sách vẫn có đầy đủ trình tự.

### Đáp án bài 3

```html
<table>
  <caption>Thời điểm hoàn tất tải tài nguyên</caption>
  <thead>
    <tr>
      <th scope="col">Tài nguyên</th>
      <th scope="col">Hoàn tất</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>500 ms</td></tr>
    <tr><th scope="row">CSS</th><td>620 ms</td></tr>
    <tr><th scope="row">Ảnh</th><td>980 ms</td></tr>
  </tbody>
</table>

<p>Ảnh hoàn tất sau HTML và CSS trong số liệu đã cho.</p>
```

Không tự kết luận LCP đúng 980 ms chỉ từ thời gian request ảnh.

### Đáp án bài 4

Không thể khẳng định browser luôn thử JPEG khi URL AVIF đã chọn bị 404. `picture` chủ yếu phục vụ selection theo hỗ trợ định dạng/media. Cần sửa tài nguyên, kiểm tra Network và giữ alt/bản mô tả HTML ngoài hình.

### Đáp án bài 5

```html
<aside aria-labelledby="notice-title">
  <h2 id="notice-title">Lưu ý thời hạn</h2>
  <p>Nộp bài trước hạn được ghi trong khóa học.</p>
</aside>
```

```css
aside {
  padding: 1rem;
  border-inline-start: 0.3rem solid currentColor;
  background-image: url("/images/pattern.svg");
}
```

Chữ vẫn có trong DOM nếu CSS hoặc background lỗi.

### Đáp án bài 6

```css
@font-face {
  font-family: "Brand Font";
  src: url("/fonts/brand.woff2") format("woff2");
  font-display: swap;
}

body {
  font-family: "Brand Font", system-ui, Arial, sans-serif;
}
```

Cần thử tiếng Việt, zoom, bố cục và trường hợp font chậm/lỗi.

### Đáp án bài 7

Kiểm tra bộ glyph tiếng Việt có đủ không; font subset/`unicode-range` có đúng không; response CSS/font và CORS/MIME có cho tải không; font weight/style có khớp không. Dùng system font dự phòng và không chuyển chữ có dấu thành ảnh.

### Đáp án bài 8

Không. Nội dung fallback trong video không bảo đảm hiển thị khi browser hỗ trợ phần tử nhưng media request thất bại.

```html
<video controls>
  <source src="/media/lesson.mp4" type="video/mp4">
  <p>Trình duyệt không hỗ trợ video.</p>
</video>

<p>
  <a href="/media/lesson.mp4">Mở tệp video</a>.
  <a href="/html/lesson-transcript">Đọc bản hướng dẫn bằng chữ</a>.
</p>
```

Bản hướng dẫn phải chứa nội dung thực, không chỉ một thông báo “video lỗi”.

### Đáp án bài 9

Captions là chữ đồng bộ với video cho lời nói và âm thanh cần thiết. Transcript là bản văn đọc độc lập, hữu ích khi media không phát. Nếu video chỉ vào phần tử trên màn hình mà không nói tên, bản chữ/mô tả cần cung cấp thông tin thị giác ấy để người đọc hiểu thao tác.

### Đáp án bài 10

```html
<audio controls preload="metadata">
  <source src="/audio/lesson.ogg" type="audio/ogg">
  <source src="/audio/lesson.mp3" type="audio/mpeg">
  <p>Trình duyệt không hỗ trợ audio.</p>
</audio>

<h2>Bản chép lời</h2>
<p>
  Người hướng dẫn: HTML mô tả cấu trúc nội dung.
  Người học: Vậy heading dùng để tổ chức các phần?
</p>
```

Bản chép lời ngoài audio còn đọc được khi tất cả media source đều lỗi.

### Đáp án bài 11

Không nên bỏ bảo vệ hoặc cố truy cập DOM cross-origin trái policy. Có thể giữ link mở trực tiếp tài liệu trên trang của nhà cung cấp, viết tóm tắt nội dung HTML nội bộ hoặc dùng API chính thức khi được phép. Nếu tài liệu cốt lõi, cần một đường thay thế thực sự hoàn thành tác vụ.

### Đáp án bài 12

```html
<object
  data="/docs/guide.pdf"
  type="application/pdf"
  width="100%"
  height="500">
  <p>
    Không thể hiển thị PDF.
    <a href="/docs/guide.pdf">Mở PDF</a>.
  </p>
</object>

<p><a href="/docs/guide.pdf">Mở hoặc tải PDF</a>.</p>
<p><a href="/docs/guide.html">Đọc bản HTML</a>.</p>
```

Fallback trong object có thể giúp khi không biểu diễn được đối tượng, link ngoài hữu ích khi viewer lỗi/trống, và HTML cho đường đọc có ngữ nghĩa hơn nếu PDF không thể sử dụng.

### Đáp án bài 13

Đưa một bảng `table` ngoài canvas với `caption` và các cột tài nguyên/thời gian. Bảng độc lập với JS nên vẫn hiển thị khi canvas trống. Nếu biểu đồ cho phép chọn dữ liệu tương tác, cần thêm form/danh sách chọn điểm bằng HTML tùy mục tiêu.

### Đáp án bài 14

Nếu URL dự phòng cũng lỗi, handler có thể tiếp tục gán lại và tạo vòng lặp yêu cầu/lỗi. Giới hạn số lần thử, kiểm tra đã chuyển nguồn hay chưa; khi thất bại, hiển thị thông báo không gây lặp. Alt, caption và mô tả bằng chữ vẫn cần vì chính JavaScript có thể không chạy.

### Đáp án bài 15

Có thể kiểm tra:

1. Console báo CORS/font decode không?
2. `Content-Type` thực có phải font đúng định dạng?
3. Response có bị redirect sang trang HTML/đăng nhập?
4. Font thiếu glyph hoặc weight/style đang dùng?
5. `@font-face` có family/URL trùng với CSS chọn font?
6. Network có thông báo policy/CSP hay cache khác không?

Status 200 của một request không chứng minh font cuối cùng được sử dụng để vẽ mọi ký tự.

### Đáp án bài 16

Mỗi lượt tải thừa:

\[
20 + 30 = 50\ \text{MiB}
\]

Trong 400 lượt:

\[
50\times400 = 20\,000\ \text{MiB}
\]

Đổi đơn vị:

\[
20\,000 / 1024 = 19.53125\ \text{GiB}
\]

Khoảng **19,53 GiB** theo mô hình. Thực tế `preload`/browser/cache/streaming có thể không tải hết body; người dùng có thể phát video sau đó, nên phải đo transferred bytes và tỷ lệ sử dụng thật.

### Đáp án bài 17

Các ca hợp lệ: chặn ảnh sơ đồ; chặn web font; font thiếu glyph; video URL 404; captions VTT 404; iframe bị CSP từ chối; PDF viewer không hỗ trợ; tắt CSS; tắt JS; throttling/mất mạng; dùng Tab/Enter/Space; screen reader đọc alt/caption/iframe title; zoom 200–400%; so sánh mobile/desktop. Mỗi ca cần xác nhận nội dung và đường thao tác **còn dùng được**, không chỉ không có lỗi Console.

### Đáp án bài 18

Một cấu trúc phù hợp gồm:

- `main`, `h1`, các `section` và heading thứ bậc rõ.
- Giải thích pipeline trong `p`/`ol` trước khi dùng hình.
- `figure` chứa ảnh có `alt`/`width`/`height`, caption và bảng dữ liệu nếu sơ đồ phức tạp.
- `video controls`, `source`, captions và transcript **bên ngoài video**.
- `object`/`iframe` cho PDF khi cần, luôn có link mở và bản HTML của tài liệu.
- Link điều hướng thật và form native nếu có bài tập.
- CSS với system font fallback; JS chỉ bổ sung thông báo lỗi.
- Kiểm thử chặn từng tài nguyên, no-JS/no-CSS, keyboard và screen reader.

Tiêu chí nghiệm thu: người học vẫn có thể nói lại trình tự pipeline, đọc nội dung video dưới dạng chữ, truy cập tài liệu tham khảo hoặc bản HTML và gửi bài tập dù tài nguyên phụ không thành công.

## 29. Checklist trước khi xuất bản

1. **Mục tiêu:** đã xác định thông tin và tác vụ nào là cốt lõi?
2. **HTML nền:** nội dung chính có trong heading, đoạn văn, danh sách hoặc bảng?
3. **Ảnh thông tin:** `alt` diễn đạt mục đích và ý nghĩa cơ bản?
4. **Ảnh trang trí:** `alt=""` được dùng đúng khi cần?
5. **Ảnh chức năng:** link/button có tên hành động phù hợp?
6. **Sơ đồ phức tạp:** có bản chữ hoặc bảng dữ liệu đủ chi tiết?
7. **`figure`:** caption không bị nhầm với mô tả dữ liệu đầy đủ?
8. **Hình chứa chữ:** thông tin chữ có bản HTML thay thế?
9. **Màu:** thông tin không chỉ phân biệt bằng màu sắc?
10. **Responsive:** `srcset`/`sizes`/`picture` có chọn nguồn đúng?
11. **Lỗi ảnh:** không giả định source khác sẽ luôn được retry khi URL đã chọn lỗi?
12. **Kích thước:** `width` và `height` giúp bố cục ổn định?
13. **CSS background:** không là nơi duy nhất chứa thông tin?
14. **Pseudo-element:** không làm tên điều khiển chỉ xuất hiện nhờ CSS?
15. **Icon font:** nút vẫn có chữ/tên khi font lỗi?
16. **Font stack:** có system fallback phù hợp?
17. **Font-display:** có chọn theo trải nghiệm và kiểm thử?
18. **Font tiếng Việt:** glyph, dấu và layout có đầy đủ?
19. **CORS/font MIME:** có kiểm tra lỗi khi font tải cross-origin?
20. **Audio:** có controls và transcript khi cần?
21. **Video:** có controls, nguồn phù hợp và transcript?
22. **Captions:** tệp VTT có tồn tại, hợp lệ và đúng nội dung?
23. **Thông tin hình trong video:** có mô tả khi lời nói chưa đủ?
24. **Poster:** không bị coi là tên thay thế toàn video?
25. **Media fallback:** không đặt tất cả thay thế chỉ bên trong `video`/`audio`?
26. **Codec:** nguồn và MIME đã thử trên browser mục tiêu?
27. **Iframe:** có `title` mô tả cụ thể?
28. **Iframe link:** có link ngoài tới tài liệu hoặc nguồn thích hợp?
29. **Iframe cốt lõi:** có bản HTML/tóm tắt khi khung không hiển thị?
30. **Iframe policy:** không bỏ CSP/sandbox để chữa lỗi tùy tiện?
31. **Cross-origin:** không cố đọc DOM iframe trái same-origin policy?
32. **PDF:** object/embed có đường mở/tải ngoài?
33. **PDF HTML:** có bản đọc HTML khi cần tiếp cận nội dung?
34. **PDF accessibility:** file gốc được kiểm tra cấu trúc/đọc?
35. **Canvas:** dữ liệu/mô tả nằm ngoài canvas?
36. **SVG:** có tên/mô tả và nội dung chữ nếu phức tạp?
37. **JS:** thông báo lỗi chỉ là enhancement, không phải nguồn nghĩa duy nhất?
38. **Xử lý error:** không tạo vòng lặp fallback URL khi cả hai hỏng?
39. **HTML injection:** dùng `textContent` cho thông báo không tin cậy?
40. **DevTools:** đã kiểm tra status, MIME, CORS/CSP, initiator và decode?
41. **Cache:** không nhầm 304/cache hit với lỗi tài nguyên?
42. **Slow network:** nội dung chữ không chờ media phụ hoàn tất?
43. **No-JS:** link, danh sách, form và transcript vẫn dùng?
44. **No-CSS:** thứ tự DOM và tên điều khiển vẫn rõ?
45. **Keyboard:** link/form/media controls được thử theo khả năng?
46. **Screen reader:** alt, heading, table, caption và iframe title hợp lý?
47. **Zoom:** nội dung không cắt mất khi phóng to?
48. **Tài nguyên thứ ba:** đã xét riêng tư/bảo mật và tải thừa?
49. **Bảo trì:** transcript và bản HTML được cập nhật theo nội dung mới?
50. **Đo lại:** đã mô phỏng từng lỗi và kiểm tra tác vụ người dùng thành công?
51. **Dữ liệu đo:** không đưa token/cookie/thông tin riêng tư vào HAR công khai?
52. **Kết quả:** người học thực sự hiểu được bài mà không phải nhìn hoặc phát tài nguyên lỗi?

## 30. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Embedded content:** https://html.spec.whatwg.org/multipage/embedded-content.html
- **WHATWG HTML Living Standard — The `img` element:** https://html.spec.whatwg.org/multipage/embedded-content.html#the-img-element
- **WHATWG HTML Living Standard — The `iframe` element:** https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element
- **WHATWG HTML Living Standard — Media elements:** https://html.spec.whatwg.org/multipage/media.html
- **MDN — `<img>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img
- **MDN — `<picture>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/picture
- **MDN — `<audio>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/audio
- **MDN — `<video>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/video
- **MDN — `<track>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/track
- **MDN — `<iframe>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe
- **MDN — `<object>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/object
- **MDN — `<canvas>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/canvas
- **MDN — `font-display`:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@font-face/font-display
- **MDN — `@font-face`:** https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@font-face
- **W3C WAI — Images tutorial:** https://www.w3.org/WAI/tutorials/images/
- **W3C WAI — Complex images:** https://www.w3.org/WAI/tutorials/images/complex/
- **W3C WAI — Audio and video media:** https://www.w3.org/WAI/media/av/
- **W3C WAI — WCAG 2.2:** https://www.w3.org/TR/WCAG22/
- **Chrome for Developers — Network DevTools:** https://developer.chrome.com/docs/devtools/network/

Các tên tệp, URL và chỉ số trong bài là ví dụ phục vụ học tập. Hệ thống thật phải triển khai tài nguyên và endpoint, kiểm thử trên những trình duyệt mục tiêu, và bảo đảm bản chữ/transcript/PDF HTML thực sự tồn tại. Sự hỗ trợ định dạng, hành vi fallback bên trong `object`/`video` và cách browser thể hiện lỗi có thể khác theo thiết bị và phiên bản. Vì vậy, hãy xác nhận bằng thử nghiệm thực, không suy từ mã HTML đơn thuần.

**Ghi nhớ:** Ảnh, font, audio, video hoặc tài liệu nhúng đều có thể lỗi vì mạng, định dạng, chính sách hoặc máy chủ. Cách chống mất ý nghĩa không phải chỉ thêm một URL dự phòng: hãy **đưa thông tin cốt lõi vào HTML có ngữ nghĩa**, dùng alt đúng vai trò, đặt bảng/mô tả cho biểu đồ, khai báo font fallback, có captions/transcript ngoài video và audio, cùng link/phiên bản HTML bên ngoài iframe hoặc PDF. JavaScript có thể thông báo lỗi, nhưng không được là cơ chế duy nhất để người đọc hiểu nội dung. Khi mạng chậm hoặc một tài nguyên lỗi, trang đạt yêu cầu nếu người dùng vẫn đọc, điều hướng và hoàn thành tác vụ quan trọng bằng nội dung và điều khiển còn sẵn.
