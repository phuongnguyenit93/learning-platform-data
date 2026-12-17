# Giữ ổn định vị trí nội dung trong lúc tài nguyên tải dần

Một trang có thể hiển thị chữ rất nhanh nhưng vẫn khó sử dụng nếu ảnh, video hoặc thông báo tải về sau khiến các đoạn văn và nút bấm bất ngờ đổi vị trí. Ví dụ, người đọc chuẩn bị nhấn **Đăng ký** thì một hình ảnh phía trên xuất hiện, đẩy nút xuống dưới. Họ có thể nhấn nhầm, mất chỗ đang đọc hoặc phải tìm lại thông tin.

Trong mô-đun **WEB_HTML**, chương **Trang chịu lỗi** hướng đến tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn dùng được khi tài nguyên tải chậm hoặc thất bại. Bài này tập trung vào một nguyên tắc: **trình duyệt nên biết trước không gian dành cho nội dung, ngay cả khi tài nguyên chưa đến**. Cấu trúc HTML hợp lý kết hợp CSS giữ kích thước ổn định sẽ giúp trang ít “nhảy” trong khi trình duyệt phân tích HTML, tạo DOM, tính layout và tải thêm tài nguyên.

## 1. Layout shift là gì và vì sao xảy ra?

**Layout shift** (dịch chuyển bố cục) xảy ra khi một hoặc nhiều phần tử đang hiển thị đổi vị trí giữa các khung hình, dù người dùng không chủ động yêu cầu thay đổi đó. Điều thường gặp là trình duyệt dành quá ít hoặc không dành sẵn không gian cho một phần tử chưa tải xong.

Ví dụ trình tự khi đường truyền chậm:

1. Trình duyệt nhận HTML, tạo các nút DOM và hiển thị tiêu đề, đoạn văn, nút bấm.
2. Vùng ảnh chưa có chiều cao xác định nên đoạn văn phía sau được xếp sát lên trên.
3. Tệp ảnh tải xong và trình duyệt biết tỷ lệ ảnh; ảnh chiếm thêm chiều cao.
4. Đoạn văn và nút phía sau bị đẩy xuống, làm vị trí trên màn hình thay đổi.

Vấn đề nằm ở việc **kích thước vùng hiển thị chưa được dự tính từ đầu**, không nhất thiết ở tốc độ tải ảnh. Ảnh tải nhanh hơn có thể giảm khả năng người dùng thấy cú nhảy, nhưng việc đặt trước kích thước giải quyết nguyên nhân trực tiếp.

Một số nguồn gây dịch chuyển thường gặp:

| Nguồn | Nguyên nhân | Cách phòng tránh chính |
| --- | --- | --- |
| Ảnh trong bài viết hoặc thẻ sản phẩm | Không biết trước chiều cao | Khai báo `width`, `height`; CSS giữ tỷ lệ |
| Video, iframe, bản đồ nhúng | Nội dung bên thứ ba xuất hiện muộn | Tạo hộp chứa có kích thước hoặc `aspect-ratio` |
| Quảng cáo, widget, kết quả API | Chèn thêm nội dung phía trên phần đã hiển thị | Dành vùng trước khi yêu cầu dữ liệu; tránh chèn đột ngột |
| Web font | Font sau khi tải có độ rộng hoặc độ cao dòng khác font thay thế | Chọn font thay thế phù hợp, kiểm soát thời điểm đổi font |
| CSS tải muộn | Kiểu chữ hoặc kích thước được áp dụng sau lần vẽ đầu | Đưa stylesheet chính vào `<head>`, ưu tiên CSS quyết định hình học |
| Thông báo hoặc thanh quảng bá | Một thanh mới được thêm ở đầu trang | Có chỗ dành trước hoặc hiển thị kiểu phủ không đẩy nội dung |

### CLS đo điều gì?

**Cumulative Layout Shift (CLS)** là một chỉ số Core Web Vitals đánh giá mức độ dịch chuyển bố cục không mong đợi trong quá trình người dùng trải nghiệm trang. Điểm số phản ánh **phần diện tích khung nhìn bị ảnh hưởng** và **mức dịch chuyển tương đối**, được tổng hợp theo các nhóm dịch chuyển trong phiên truy cập. Nó không đơn thuần là số pixel mà một phần tử đã di chuyển.

Các mức tham khảo phổ biến:

- **Tốt:** CLS ≤ 0,1.
- **Cần cải thiện:** CLS > 0,1 và ≤ 0,25.
- **Kém:** CLS > 0,25.

Một số dịch chuyển xảy ra sát sau tương tác trực tiếp của người dùng có thể được loại trừ khi tính CLS; điều đó không có nghĩa chúng luôn tạo trải nghiệm tốt. Ví dụ, mở rộng một hộp theo yêu cầu người dùng là hành vi có thể đoán trước, còn nội dung tự động chen vào khi họ đang đọc là điều cần tránh.

## 2. Dành không gian cho ảnh ngay trong HTML

Cách đơn giản nhất để trình duyệt biết tỷ lệ ảnh trước khi tải là khai báo **kích thước gốc tương ứng** qua hai thuộc tính HTML:

```html
<figure>
  <img
    src="/media/phong-doc.webp"
    width="1200"
    height="800"
    alt="Bàn đọc sách cạnh cửa sổ tại thư viện"
  >
  <figcaption>Không gian đọc sách của thư viện.</figcaption>
</figure>
```

Với `width="1200"` và `height="800"`, trình duyệt có thể suy ra tỷ lệ **3:2**. Dù ảnh chưa đến, nó đã có cơ sở để giữ chỗ. Đây là thông tin kích thước/tỷ lệ hình học, **không bắt buộc ảnh phải hiển thị rộng 1.200 CSS pixel**.

Áp dụng CSS cho trang co giãn:

```css
img {
  max-width: 100%;
  height: auto;
}

figure {
  margin: 1rem 0;
}
```

Nếu khung chứa rộng 600 px, ảnh sẽ hiển thị tối đa 600 px và cao khoảng 400 px, vẫn giữ tỷ lệ 3:2. Với ảnh có `width` và `height` đúng, trình duyệt có thể dự trù chiều cao ngay cả trước khi biết kích thước thực từ tệp.

**Cần chú ý:**

- Khai báo đúng tỷ lệ của ảnh nguồn; ghi `width="1200" height="800"` cho một ảnh thực tế 16:9 có thể khiến vùng giữ chỗ sai và vẫn tạo thay đổi khi ảnh tải xong.
- Nếu đặt CSS `width: 100%`, thường đi kèm `height: auto` để giữ tỷ lệ. Với ảnh bị cắt trong khung có tỷ lệ cố định, có thể đặt `aspect-ratio` cho khung và `object-fit: cover` cho ảnh.
- Ảnh có `srcset` vẫn cần tỷ lệ phù hợp. Nếu nguồn ảnh đổi sang tỷ lệ khác theo điểm ngắt (ví dụ ảnh dọc trên điện thoại, ảnh ngang trên desktop), phải giữ chỗ theo **tỷ lệ thực của nguồn được chọn**, thay vì dùng một tỷ lệ chung cho tất cả.
- `loading="lazy"` có thể trì hoãn tải ảnh ở phía dưới; **nó không tự dành không gian**. Hãy luôn khai báo kích thước dù dùng lazy loading.
- `alt` giúp truyền đạt ý nghĩa khi ảnh không hiện và hỗ trợ công cụ đọc màn hình; `alt` **không thay thế** việc đặt tỷ lệ ảnh.

Đối với ảnh quan trọng ở phần đầu trang, nên cân nhắc cho tải thông thường thay vì đặt `loading="lazy"`, để không trì hoãn tài nguyên người dùng nhìn thấy trước tiên. Với ảnh phía dưới, có thể dùng:

```html
<img
  src="/media/goc-thu-vien.webp"
  width="900"
  height="600"
  alt="Một góc thư viện với các kệ sách"
  loading="lazy"
  decoding="async"
>
```

Cả trước và sau khi tải, vùng ảnh vẫn có tỷ lệ 3:2. `decoding="async"` là gợi ý về cách giải mã ảnh, không phải cơ chế chống layout shift.

## 3. Giữ kích thước của video và nội dung nhúng

Video và `<iframe>` thường cần thêm thời gian để tải metadata hoặc nội dung từ dịch vụ khác. Nếu kích thước phụ thuộc vào dữ liệu nhận về sau, những phần bên dưới có thể dịch chuyển.

**Video tự lưu trữ:** khai báo `width` và `height` để thể hiện tỷ lệ nội dung:

```html
<video
  controls
  width="1280"
  height="720"
  poster="/media/bai-giang-poster.webp"
  preload="metadata"
>
  <source src="/media/bai-giang.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ phát video này.
  <a href="/media/bai-giang.mp4">Tải video</a>.
</video>
```

```css
video {
  display: block;
  max-width: 100%;
  height: auto;
}
```

**Nội dung nhúng có tỷ lệ đã biết:** dành sẵn vùng bằng CSS trước khi iframe tải:

```html
<div class="embed-16-9">
  <iframe
    src="/nhung/video-gioi-thieu"
    title="Video giới thiệu cách sử dụng thư viện"
    loading="lazy"
    allowfullscreen
  ></iframe>
</div>
```

```css
.embed-16-9 {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  background: #e9edf0;
}

.embed-16-9 iframe {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  border: 0;
}
```

Vùng nền xám xuất hiện ngay, iframe chỉ chiếm phần đã dành. Đường dẫn `/nhung/video-gioi-thieu` ở đây là đường dẫn minh họa; trong ứng dụng thật, dùng URL nhúng hợp lệ. Thuộc tính `title` giúp người dùng công cụ hỗ trợ nhận biết nội dung iframe.

Nếu một widget có chiều cao thay đổi theo nội dung, **không nên ép cố định chiều cao** đến mức che chữ, cắt điều khiển hoặc tạo thanh cuộn không mong muốn. Thay vào đó, xác định kích thước tối thiểu hợp lý và thiết kế các trạng thái nội dung sao cho vùng được giữ chỗ phù hợp.

## 4. Dữ liệu đến muộn: đặt vị trí trước, thay nội dung sau

Trang web thường tải kết quả tìm kiếm, tình trạng chỗ trống, lịch sự kiện hoặc quảng cáo sau khi HTML ban đầu đã hiển thị. Nếu một khối mới xuất hiện *phía trên* đoạn văn người dùng đang đọc, tất cả phần bên dưới có thể bị đẩy đi.

Mẫu cấu trúc ổn định là tạo vùng ngay trong HTML ban đầu:

```html
<section aria-labelledby="tieu-de-su-kien">
  <h2 id="tieu-de-su-kien">Buổi hướng dẫn HTML</h2>
  <p>Thứ Bảy, 09:00–11:00. Tham gia miễn phí.</p>

  <div class="so-cho" role="status">
    Đang cập nhật số chỗ còn lại.
  </div>

  <a href="/dang-ky">Xem thông tin và đăng ký</a>
</section>
```

```css
.so-cho {
  box-sizing: border-box;
  min-height: 4.5rem;
  padding: 1rem;
  border: 1px solid #cbd5e1;
  background: #f8fafc;
}
```

Khi có dữ liệu, ứng dụng cập nhật **nội dung của vùng `.so-cho`** thay vì chèn một khối hoàn toàn mới phía trên liên kết đăng ký. Vì có `role="status"`, thay đổi trạng thái ngắn và có ý nghĩa có thể được công cụ đọc màn hình thông báo một cách lịch sự.

`min-height` chỉ giữ chiều cao tối thiểu, **không bảo đảm chiều cao không thay đổi** nếu thông điệp mới dài hơn, trình duyệt phóng to chữ hoặc màn hình hẹp làm văn bản xuống nhiều dòng. Cần thiết kế và kiểm thử các trạng thái *đang tải*, *thành công*, *không có dữ liệu* và *lỗi* tại các kích thước màn hình khác nhau.

### Chọn cách giữ chỗ phù hợp

| Loại nội dung | Cách tổ chức |
| --- | --- |
| Ảnh/video có tỷ lệ biết trước | Dùng thuộc tính kích thước hoặc `aspect-ratio` |
| Thông báo trạng thái ngắn | Giữ sẵn vùng với `min-height` vừa đủ, kiểm thử nhiều dòng |
| Danh sách được lấy từ API | Hiển thị các hàng placeholder có chiều cao gần với hàng thật; thay thế tại cùng vị trí |
| Quảng cáo hoặc widget có nhiều kích thước | Dành slot tương ứng điểm ngắt màn hình; tránh trả về chiều cao 0 rồi tăng đột ngột |
| Thông tin bổ sung không cần xuất hiện ngay | Đặt bên dưới nội dung chính, cho mở rộng qua điều khiển có nhãn rõ ràng |
| Thanh thông báo xuất hiện bất chợt | Giữ vùng đầu trang từ trước hoặc dùng lớp phủ thiết kế có chủ đích, bảo đảm không che nội dung/điều khiển |

Với **skeleton loading**, kích thước hộp chờ nên gần với nội dung thực tế. Skeleton chỉ mang tính trang trí nên không cần được công cụ đọc màn hình đọc từng khối; thông báo trạng thái “Đang tải…” một cách ngắn gọn là đủ. Nếu dữ liệu thất bại, vùng chờ phải đổi sang thông báo lỗi/hành động thay thế, tránh để người dùng tưởng hệ thống còn tải vô hạn.

Một số thư viện giao diện chèn phần tử vào đầu danh sách khi phản hồi về. Nếu đây không phải cập nhật người dùng vừa yêu cầu, nên sắp xếp để phần tử mới **không đẩy** vùng người dùng đang đọc, chẳng hạn đưa cập nhật vào hàng chờ với nút “Xem mục mới”.

## 5. Font chữ có thể làm đoạn văn đổi chiều cao

Font tải qua mạng không nhất thiết có cùng chiều rộng chữ, độ cao dòng hoặc hình dạng dấu với font thay thế. Trang được hiển thị bằng font hệ thống trước; khi font web đến, một dòng có thể xuống hàng khác, làm chiều cao đoạn văn thay đổi và đẩy nội dung phía dưới.

Ví dụ:

```css
@font-face {
  font-family: "ThuVien";
  src: url("/fonts/thu-vien.woff2") format("woff2");
  font-display: swap;
}

body {
  font-family: "ThuVien", Arial, sans-serif;
  line-height: 1.5;
}
```

Với `font-display: swap`, trình duyệt có thể hiển thị font dự phòng trước rồi chuyển sang font web khi tải xong. Nhờ đó người đọc thấy chữ sớm, **nhưng vẫn có thể xảy ra layout shift** nếu hai font có metrics khác nhau.

Các hướng cải thiện gồm:

1. Chọn font dự phòng có tỷ lệ ký tự và chiều cao dòng gần font chính; dùng `line-height` nhất quán.
2. Chỉ tải các bộ font và kiểu chữ thực sự cần; cân nhắc preload đúng tài nguyên font quan trọng để giảm thời gian chờ, nhưng không lạm dụng preload.
3. Cân nhắc `font-display: optional` khi ưu tiên ổn định: trình duyệt có thể tiếp tục dùng font dự phòng trong lần tải đó nếu font web chưa sẵn sàng, đổi lại giao diện có thể không dùng font thương hiệu ngay.
4. Với hệ thống thiết kế nâng cao, có thể dùng các descriptor như `size-adjust`, `ascent-override`, `descent-override`, `line-gap-override` trong `@font-face` để hiệu chỉnh metrics của font dự phòng. Các giá trị cần đo trên font thực, không đoán tùy ý.

Không nên cố giữ các đoạn chữ trong hộp `height` cố định chỉ để điểm CLS đẹp hơn: người dùng phóng to chữ hoặc có nội dung dài sẽ bị cắt và giảm khả năng tiếp cận.

## 6. Ổn định bố cục khi CSS và JavaScript đến muộn

Ngay cả khi ảnh có tỷ lệ đúng, một stylesheet đến muộn có thể thay `padding`, `font-size`, `display` hoặc kích thước cột, làm phần đã vẽ nhảy vị trí. Các quy tắc CSS ảnh hưởng mạnh đến hình học vùng đầu trang nên được tải đủ sớm.

- Đặt liên kết stylesheet chính trong `<head>` và tránh thiết kế mà nội dung quan trọng phải đợi JavaScript mới có kích thước.
- HTML có ý nghĩa đầy đủ ngay từ ban đầu: `<main>`, `<h1>`, `<p>`, `<a>`, `<figure>` và mô tả ảnh giúp trang vẫn có cấu trúc đọc được nếu script hoặc tài nguyên thứ cấp thất bại.
- Nếu sử dụng CSS quan trọng nội tuyến để giữ kích thước vùng đầu trang, chỉ đưa phần cần thiết vào `<head>`; không lặp quy tắc xung đột khi CSS chính về sau.
- Không tạo hiệu ứng mở rộng vùng phía trên nội dung đang đọc mà không có sự tham gia của người dùng. Với hiệu ứng chuyển động chỉ mang tính trang trí, `transform` và `opacity` thường không buộc tính lại bố cục như thay `width`, `height` hoặc `margin`; vẫn phải xét khả năng ảnh hưởng thị giác và hỗ trợ `prefers-reduced-motion`.
- Việc trình duyệt có **scroll anchoring** (cố giữ vị trí cuộn trong một số trường hợp) không thay thế cách giữ kích thước: nó không giải quyết mọi dịch chuyển hoặc mọi tình huống người dùng bấm nhầm.

Với nội dung nằm rất xa dưới khung nhìn, có thể nghiên cứu `content-visibility: auto` và `contain-intrinsic-size` để trì hoãn công việc dựng hình. Nếu dùng, cần đặt kích thước ước lượng phù hợp; ước lượng sai vẫn có thể gây dịch chuyển lúc nội dung vào vùng nhìn thấy. Đây là tối ưu nâng cao, không phải giải pháp thay cho khai báo kích thước ảnh/iframe.

## 7. Ví dụ hoàn chỉnh: trang giới thiệu sự kiện ít xê dịch

Tài liệu sau đặt trước vùng ảnh và trạng thái đăng ký. Nội dung chính và liên kết vẫn đọc, truy cập được khi ảnh tải chậm hoặc không có JavaScript.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Buổi học HTML tại thư viện</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 46rem;
      margin: 0 auto;
      padding: 1rem;
      color: #1d2733;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }

    .cover {
      margin: 1rem 0;
      background: #e4ecf1;
    }

    .cover img {
      display: block;
      width: 100%;
      height: auto;
    }

    .cover figcaption { padding: 0.5rem; }

    .availability {
      min-height: 5rem;
      padding: 1rem;
      border: 1px solid #9baab8;
      border-radius: 0.25rem;
    }

    a:focus-visible {
      outline: 3px solid #155eef;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Buổi học HTML tại thư viện</h1>
    <p>Thứ Bảy, 09:00–11:00. Tham gia miễn phí.</p>

    <figure class="cover">
      <img
        src="/media/lop-hoc.webp"
        width="1200"
        height="675"
        alt="Người học thực hành HTML trên máy tính"
      >
      <figcaption>Hình ảnh minh họa buổi thực hành.</figcaption>
    </figure>

    <section aria-labelledby="dang-ky">
      <h2 id="dang-ky">Đăng ký tham gia</h2>
      <div class="availability" role="status">
        Số chỗ còn lại đang được cập nhật.
      </div>
      <p>
        <a href="/dang-ky">Xem cách đăng ký và liên hệ</a>
      </p>
    </section>
  </main>
</body>
</html>
```

Điểm cần quan sát:

- Ảnh khai báo kích thước gốc 1200 × 675 nên vùng hiển thị có tỷ lệ **16:9** ngay cả khi `/media/lop-hoc.webp` chưa tải.
- CSS `width: 100%; height: auto` giữ tỷ lệ và thích ứng với vùng nội dung hẹp.
- Phần trạng thái có một chiều cao dự trù; liên kết đăng ký đứng bên ngoài vùng trạng thái và vẫn có thể sử dụng.
- Trang dùng tiêu đề, `<main>`, `<section>`, `<figure>`, `<figcaption>` và văn bản thay thế phù hợp để trình bày rõ ý nghĩa nội dung.
- CSS quan trọng về bố cục đã có sẵn trong `<head>`, không phải đợi script chạy mới thiết lập hình học.
- Đường dẫn ảnh và đăng ký là ví dụ; trong sản phẩm thực tế cần cung cấp tài nguyên và đích liên kết tương ứng. Nếu ảnh lỗi, văn bản và liên kết vẫn tồn tại.

**Giới hạn của ví dụ:** `.availability` được dự trù cho một thông báo ngắn. Nếu sau này thay bằng bảng dài, thiết kế phải mở rộng đúng cách; tránh che nội dung chỉ để giữ chiều cao không đổi. Ví dụ không tải dữ liệu thực hoặc xử lý trạng thái mạng.

## 8. Kiểm tra trong điều kiện tải dần và lỗi tài nguyên

Không nên chỉ kiểm tra trang khi mạng nhanh và cache đã có sẵn. Một trang ít nhảy phải được thử khi các tài nguyên về không đồng thời.

**Quy trình thực hành với DevTools:**

1. Mở trang bằng trình duyệt có DevTools; trong **Network** chọn chế độ kết nối chậm (ví dụ Slow 3G nếu công cụ hỗ trợ) và bật **Disable cache** trong lúc DevTools mở.
2. Tải lại từ đầu. Quan sát ngay trước khi ảnh hoặc font xuất hiện: tiêu đề, đoạn văn và liên kết có đổi vị trí không?
3. Trong **Performance**, ghi lại lần tải và tìm các sự kiện/đánh dấu **Layout shift**. Xem những phần tử liên quan để tìm vùng chưa được dành kích thước.
4. Lặp lại ở màn hình nhỏ và ở chế độ phóng to chữ, bởi các đoạn văn xuống dòng có thể làm kích thước placeholder không còn đủ.
5. Mô phỏng ảnh/video không tải được hoặc tắt JavaScript. Đảm bảo vẫn thấy tiêu đề, nội dung chính, thông tin thay thế và liên kết hành động.
6. Thử cuộn đến giữa bài khi ảnh phía trên còn tải. Vị trí đọc và nút bấm không nên bất ngờ thay đổi khi tài nguyên hoàn tất.

Nếu muốn quan sát các sự kiện dịch chuyển trong trình duyệt hỗ trợ API tương ứng, có thể dùng đoạn mã sau trong **Console**:

```js
if (
  "PerformanceObserver" in window &&
  PerformanceObserver.supportedEntryTypes?.includes("layout-shift")
) {
  const observer = new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) {
      if (!entry.hadRecentInput) {
        console.log("Layout shift:", entry.value, entry.sources);
      }
    }
  });

  observer.observe({ type: "layout-shift", buffered: true });
}
```

Đoạn mã trên ghi **từng sự kiện** để chẩn đoán. Nó không tự tính chính xác chỉ số CLS cuối cùng, vì cách tính CLS còn liên quan đến việc nhóm các lần dịch chuyển theo khoảng thời gian; dùng công cụ đo Web Vitals chuyên dụng khi cần số liệu đánh giá đầy đủ. Không phải trình duyệt nào cũng hỗ trợ cùng tập API hoặc cùng cách hiển thị sự kiện.

### Bài tập

Một trang bài viết có các thành phần theo thứ tự: tiêu đề, ảnh minh họa 1600 × 900, nội dung bài, khối “Số chỗ còn lại” tải từ API và nút Đăng ký. Ảnh không có `width`/`height`; khối API ban đầu không xuất hiện trong DOM. Khi mạng chậm, ảnh và khối API đến sau khiến nút Đăng ký đổi vị trí hai lần.

**Yêu cầu:**

1. Sửa HTML của ảnh để trình duyệt biết trước tỷ lệ; viết CSS để ảnh co giãn theo chiều rộng trang.
2. Đề xuất HTML cho khu vực số chỗ có trạng thái “Đang cập nhật”, sau đó thay thành “Còn 8 chỗ”, có cách thông báo dễ tiếp cận.
3. Nếu API trả về một thông báo lỗi dài ba dòng, cần kiểm thử thêm điều gì để không cắt chữ và không đẩy phần còn lại quá bất ngờ?
4. Liệt kê ít nhất hai thao tác trong DevTools để chứng minh trang ổn định ở mạng chậm.

**Gợi ý tự đối chiếu:** Ảnh cần `width="1600" height="900"` (tỷ lệ 16:9) kết hợp `max-width: 100%; height: auto`; khu vực số chỗ phải nằm sẵn trong HTML, có vùng dự trù và có thể dùng `role="status"` cho thay đổi ngắn. Kiểm tra trạng thái lỗi nhiều dòng, màn hình hẹp, phóng to chữ và khả năng truy cập khi JavaScript lỗi. Dùng Network throttling và Performance/Layout Shift để quan sát, sau đó lặp lại với ảnh hoặc API bị chặn.

## Ghi nhớ

Giữ ổn định vị trí nội dung khi tài nguyên tải dần bắt đầu từ **dự trù hình học trong HTML và CSS**: ảnh có `width`/`height`, nội dung nhúng có vùng tỷ lệ rõ ràng, khối bất đồng bộ có chỗ đứng ngay từ đầu và font được chọn để giảm thay đổi độ dài dòng. Đồng thời, HTML ngữ nghĩa, mô tả thay thế và liên kết hoạt động độc lập với script giúp người dùng vẫn hoàn thành mục đích khi kết nối chậm hoặc một tài nguyên thất bại.
