# Xác định lúc trình duyệt phát hiện ảnh chính và đo ảnh hưởng đến LCP

Trong chương **Tải tài nguyên** của học phần **WEB_HTML**, chúng ta tìm hiểu một câu hỏi có tác động rất lớn đến trải nghiệm trang: **trình duyệt biết URL của ảnh chính từ lúc nào?** Một ảnh đã được nén tốt và đặt trên máy chủ nhanh vẫn có thể xuất hiện muộn nếu trình duyệt chỉ khám phá ra nó sau khi tải CSS, thực thi JavaScript hoặc hoàn tất một bước dựng giao diện.

Khi ảnh chính chiếm phần lớn vùng nhìn thấy ban đầu, nó thường là ứng viên của **Largest Contentful Paint (LCP)**. Việc phát hiện ảnh sớm, bắt đầu request đúng thời điểm và vẽ ảnh mà không bị trì hoãn có thể cải thiện LCP đáng kể. Ngược lại, đặt ảnh chính trong `background-image` của một stylesheet tải muộn, thêm `loading="lazy"` không phù hợp hoặc chỉ gán `src` bằng JavaScript sau khi fetch API xong có thể làm ảnh chính xuất hiện chậm.

Mục tiêu của bài **WEB_HTML** không phải tối ưu một con số bằng mọi giá. Chúng ta muốn trang có **HTML đúng ngữ nghĩa và dễ tiếp cận**, với tiêu đề, mô tả, liên kết, hình ảnh có văn bản thay thế và biểu mẫu vẫn dùng được khi CSS/JavaScript hoặc mạng chậm, lỗi. Việc cải thiện LCP cần phục vụ chính nội dung đó.

Sau bài học, bạn có thể:

- Giải thích ảnh chính (*hero image*) là gì, ảnh nào thực sự trở thành **LCP element** và vì sao không nên đoán chỉ từ tên tệp.
- Phân biệt **phát hiện tài nguyên**, **bắt đầu request**, **kết thúc tải** và **thời điểm render/LCP**.
- Mô tả vai trò HTML parser, preload scanner, `img src`, `srcset`, `picture`, CSS `background-image` và JavaScript trong việc phát hiện ảnh.
- Tránh `loading="lazy"` cho ảnh LCP xuất hiện ngay ở vùng đầu trang; biết lúc nào `fetchpriority="high"` hoặc `<link rel="preload" as="image">` hữu ích.
- Hiểu cách tránh preload thừa, trùng URL, sai biến thể responsive và cạnh tranh băng thông.
- Đo bằng Chrome DevTools **Network** và **Performance**, đối chiếu dữ liệu thực địa và số liệu trong môi trường thử.
- Phân rã thời gian LCP thành **TTFB, resource load delay, resource load duration, element render delay** và nhận diện điểm nghẽn.
- Xây dựng một trang HTML hoàn chỉnh có ảnh chính được khai báo sớm, nội dung dự phòng, ảnh phụ tải lười và khả năng nhập phản hồi bằng HTML gốc.
- Thiết kế thí nghiệm trước/sau có kiểm soát, không nhầm việc một request bắt đầu sớm hơn với việc LCP chắc chắn cải thiện đúng chừng ấy.

## 1. LCP đo điều gì?

**Largest Contentful Paint** là một chỉ số trải nghiệm tải trang thuộc nhóm **Core Web Vitals**. Nó mô tả thời điểm phần tử nội dung lớn nhất thuộc những loại đủ điều kiện trong vùng nhìn thấy của trang được vẽ, tính từ lúc bắt đầu điều hướng. Phần tử này có thể là:

- Một ảnh `<img>`.
- Một ảnh hiển thị qua `background-image: url(...)` theo điều kiện tính LCP.
- Một poster hoặc khung hình của video trong những môi trường đo hỗ trợ tương ứng.
- Một khối văn bản lớn như tiêu đề hoặc đoạn nội dung.

**Ảnh chính không tự động là LCP.** Một trang có tiêu đề rất lớn và ảnh nhỏ có thể đo LCP ở văn bản. Trên điện thoại, ảnh khác hoặc một khối chữ có thể lớn hơn. Khi responsive layout thay đổi, **phần tử LCP có thể đổi**.

Một mục tiêu thường dùng trong đánh giá trải nghiệm thực địa:

| LCP ở phân vị thứ 75 | Diễn giải |
| --- | --- |
| **Không quá 2,5 giây** | Tốt (*good*) |
| **Trên 2,5 đến không quá 4,0 giây** | Cần cải thiện (*needs improvement*) |
| **Trên 4,0 giây** | Kém (*poor*) |

Các mốc trên thường được áp dụng cho **phân vị thứ 75 của lượt tải trang thực tế**, phân nhóm thiết bị khi đánh giá phù hợp. Một lần chạy thử duy nhất không thể kết luận một website đã đạt chất lượng thực địa.

### Nhìn một trang giả định

```html
<main>
  <h1>Học HTML căn bản</h1>
  <p>Hiểu cấu trúc tài liệu và cách trình duyệt tải tài nguyên.</p>
  <img
    src="/images/anh-chinh.webp"
    width="1200"
    height="675"
    alt="Người học đang xem cấu trúc trang HTML trên màn hình">
  <a href="/bai-hoc">Mở danh sách bài học</a>
</main>
```

Nếu ảnh chiếm phần lớn vùng nhìn thấy, nó có thể là LCP element. Nhưng để **xác nhận**, bạn cần công cụ đo LCP trong phiên tải thực tế, thay vì chỉ nhìn kích thước file.

## 2. Bốn thời điểm khác nhau: discovery, request, load và render

Khi khảo sát ảnh chính, phải tách ít nhất bốn mốc:

1. **Discovery — phát hiện:** trình duyệt biết rằng một URL ảnh có thể cần tải.
2. **Request start — bắt đầu yêu cầu:** hệ thống tải tài nguyên bắt đầu yêu cầu mạng hoặc quá trình lấy tài nguyên tương ứng.
3. **Response end — nhận xong phản hồi:** tài nguyên ảnh đã được nhận xong theo thông tin thời gian tài nguyên.
4. **Render/LCP — được vẽ:** ảnh được giải mã và vẽ ở vị trí đủ điều kiện; nếu nó là ứng viên lớn nhất, thời điểm ấy góp vào LCP.

```text
Điều hướng trang
     |
     +---- HTML được nhận và phân tích
                       |
                       +-- Phát hiện URL ảnh
                              |
                              +-- Request ảnh bắt đầu
                                     |
                                     +-- Tải ảnh xong
                                            |
                                            +-- Ảnh được vẽ thành LCP
```

**Các mốc không nhất thiết sát nhau.**

- URL đã phát hiện nhưng request có thể bị **xếp hàng hoặc nhận ưu tiên thấp**.
- Request tải rất nhanh nhưng ảnh chưa được vẽ vì **CSS, layout, nội dung bị ẩn hoặc công việc trên main thread**.
- JavaScript có thể trì hoãn ngay bước **phát hiện URL** nếu ảnh không có `src` trong HTML ban đầu.

### Phân biệt “ảnh tải nhanh” và “ảnh xuất hiện sớm”

Giả sử ảnh A chỉ mất **200 ms** để tải nhưng request bắt đầu ở giây thứ 2,2. Ảnh B mất **500 ms** nhưng request bắt đầu ở giây thứ 0,8. Nếu những điều kiện hiển thị khác tương tự, B có thể xuất hiện **sớm hơn**, dù riêng thời gian tải của B lâu hơn.

Vì vậy đừng chỉ xem cột **Duration** trong Network và kết luận ảnh nào tốt cho LCP. Hãy xem **request bắt đầu khi nào**, nó do tài nguyên nào kích hoạt và nó được vẽ lúc nào.

## 3. HTML parser và preload scanner phát hiện ảnh ra sao?

Khi trang HTML được tải về, trình duyệt phân tích tài liệu và xây DOM. Những thẻ chứa tài nguyên như `img`, `link` và `script` có thể khiến trình duyệt bắt đầu các yêu cầu mạng tương ứng.

Trình duyệt hiện đại còn có cơ chế thường gọi là **preload scanner** hoặc **speculative parser**: trong một số tình huống parser chính phải chờ script hoặc điều kiện khác, bộ quét này có thể đọc trước phần HTML đã nhận để tìm các URL tài nguyên hiển thị tường minh.

Ví dụ:

```html
<body>
  <h1>Bài học HTML</h1>
  <img src="/images/anh-chinh.webp"
       alt="Minh họa nội dung HTML"
       width="1200"
       height="675">
</body>
```

Vì URL ảnh có ngay ở `src`, parser hoặc bộ quét sớm có thể phát hiện ảnh **mà không cần đợi JavaScript tạo một `img` mới**.

Tuy nhiên, **không có bảo đảm tuyệt đối rằng preload scanner luôn nhìn trước được mọi thẻ**, cũng không có một thời điểm chung cho mọi trình duyệt. Hành vi phụ thuộc vào lượng HTML đã nhận, cấu trúc markup, script chặn parser, cache, điều kiện mạng, responsive image selection và trình duyệt cụ thể.

### Một script có thể chặn parser chính, nhưng ảnh vẫn có cơ hội được khám phá

```html
<head>
  <script src="/js/legacy-blocking.js"></script>
</head>
<body>
  <img src="/images/anh-chinh.webp"
       alt="Minh họa trang học"
       width="1200"
       height="675">
</body>
```

Classic script đồng bộ ở `head` có thể làm parser chính tạm dừng. Preload scanner **có thể** tìm thấy ảnh ở phía sau trong HTML đã nhận, nhưng việc đó không có nghĩa ảnh chắc chắn được yêu cầu ngay hoặc script không gây ảnh hưởng LCP.

Đối với code hiện đại, nếu script không cần chạy giữa lúc parser tạo HTML:

```html
<script defer src="/js/enhance.js"></script>
```

hoặc:

```html
<script type="module" src="/js/enhance.js"></script>
```

có thể phù hợp hơn. Module script thông thường có cơ chế trì hoãn thực thi. **Nhưng đổi kiểu script không thay thế việc khai báo ảnh chính trực tiếp trong HTML**.

## 4. Ảnh chính được phát hiện sớm nhất khi URL đã có sẵn trong HTML cần thiết

Một mẫu tốt cho ảnh có ý nghĩa nội dung:

```html
<figure>
  <img
    src="/images/html-hero-1200.webp"
    alt="Màn hình hiển thị cấu trúc một tài liệu HTML"
    width="1200"
    height="675">
  <figcaption>
    Hình minh họa cách xây dựng cấu trúc một trang học.
  </figcaption>
</figure>
```

Những điểm có lợi:

- `src` cung cấp URL ảnh **ngay trong HTML**.
- `width` và `height` cung cấp tỷ lệ kích thước nội tại, giúp trình duyệt dự trù không gian và giảm **layout shift**; đây chủ yếu là cải thiện CLS chứ không tự đảm bảo LCP nhanh.
- `alt` mô tả nội dung ảnh trong ngữ cảnh có ý nghĩa, giúp người dùng không thấy hoặc không tải được ảnh.
- `figcaption` cung cấp chú thích khi cần; nó không thay `alt` trong mọi tình huống.
- Nếu JavaScript không chạy, cấu trúc bài học và phần tử ảnh vẫn tồn tại.

**Đặt URL trong HTML không bảo đảm ảnh đã được request ngay khi nhận byte đầu tiên.** Trình duyệt vẫn cần đọc đến phần markup hoặc preload hint liên quan, áp dụng lựa chọn nguồn, chính sách tải và mức ưu tiên.

### Tránh biến `data-src` thành nguồn duy nhất của ảnh chính

```html
<!-- Chưa tốt cho ảnh LCP -->
<img id="anh-chinh"
     data-src="/images/html-hero-1200.webp"
     alt="Màn hình hiển thị cấu trúc tài liệu HTML">
```

```js
const img = document.querySelector("#anh-chinh");
img.src = img.dataset.src;
```

Ảnh chỉ được yêu cầu khi script gán `src`, trừ khi có một cơ chế tải độc lập khác. Nếu script bị lỗi 404, ảnh có thể không bao giờ được tải. Nếu script phải đợi một API hoặc một thư viện lớn, việc phát hiện URL càng muộn.

**Giải pháp:** với ảnh chính đã biết URL tại thời điểm render HTML, khai báo `src`/`srcset` ngay trong markup. Chỉ dùng JavaScript để đổi nguồn khi có một lý do chức năng chính đáng và có phương án dự phòng.

## 5. Ảnh CSS background có thể là LCP nhưng thường được phát hiện khác

Xem mẫu:

```html
<section class="hero">
  <h1>Học HTML đúng ngữ nghĩa</h1>
  <p>Bắt đầu từ cấu trúc trang và liên kết.</p>
</section>
```

```css
.hero {
  min-height: 24rem;
  background-image: url("/images/html-hero-1200.webp");
  background-size: cover;
}
```

Ảnh nền lớn **có thể** trở thành ứng viên LCP. Nhưng trong nhiều tình huống, URL ảnh nền chỉ được phát hiện khi trình duyệt **nhận, phân tích và áp dụng CSS** chứa quy tắc tương ứng. Nếu stylesheet ngoài tải chậm, request ảnh cũng có thể bị trì hoãn.

Sơ đồ một trường hợp thường gặp:

```text
HTML đến
   |
   +-- Phát hiện stylesheet
             |
             +-- Tải CSS
                    |
                    +-- Phân tích CSS, nhận ra background-image
                             |
                             +-- Request ảnh nền
                                      |
                                      +-- Render ảnh
```

So với `<img src="...">` tường minh, ảnh nền CSS có thể có **chuỗi phụ thuộc dài hơn trước lúc request**.

### Khi nào vẫn nên dùng ảnh nền?

Ảnh nền phù hợp với các yếu tố **trang trí**, họa tiết hoặc hình ảnh không truyền tải thông tin độc lập. Nếu ảnh chứa nội dung thông tin quan trọng, dùng `img` với `alt` phù hợp sẽ dễ tạo văn bản thay thế và cấu trúc ngữ nghĩa hơn.

**Không nên đổi mọi ảnh nền thành `img` chỉ để cải thiện LCP.** Chọn phần tử đúng ngữ nghĩa trước, sau đó tối ưu phát hiện và tải của tài nguyên thực sự là LCP.

### Nếu bắt buộc dùng ảnh nền lớn

Khi ảnh nền thực sự cần xuất hiện sớm và URL đã biết, một preload phù hợp có thể giúp trình duyệt biết tài nguyên trước khi CSS được tải:

```html
<head>
  <link rel="preload"
        as="image"
        href="/images/html-hero-1200.webp">
  <link rel="stylesheet" href="/css/site.css">
</head>
```

Nhưng phải **đo trên trình duyệt mục tiêu**: nếu URL trong preload không trùng với URL mà CSS cuối cùng chọn (ví dụ do media query hoặc biến thể responsive), trình duyệt có thể tải nhầm hoặc tải thêm một ảnh không cần thiết.

## 6. JavaScript và hydration có thể làm chậm việc phát hiện ảnh

Một ứng dụng client-rendered có thể trả HTML ban đầu như sau:

```html
<main id="app"></main>
<script type="module" src="/js/render-app.js"></script>
```

Chỉ sau khi tải và chạy module, ứng dụng mới tạo:

```js
const image = document.createElement("img");
image.src = "/images/html-hero-1200.webp";
image.alt = "Minh họa cấu trúc trang HTML";
document.querySelector("#app").append(image);
```

Trong trường hợp này, trình duyệt **không thể phát hiện URL ảnh từ thẻ `img` có sẵn trong HTML**, vì thẻ đó chưa tồn tại. Chuỗi chờ có thể là:

```text
HTML tải xong
    |
    +-- Tải entry JS
           |
           +-- Tải phụ thuộc
                  |
                  +-- Thực thi/hydration
                         |
                         +-- Tạo img và gán src
                                 |
                                 +-- Request ảnh
                                         |
                                         +-- LCP
```

Nếu có thêm yêu cầu API trước khi tạo ảnh, sự chậm trễ có thể còn lớn hơn.

### Server-rendered HTML và progressive enhancement

Với một bài học có ảnh chính đã xác định, máy chủ có thể trả:

```html
<main>
  <h1>Học HTML căn bản</h1>
  <p>Đọc bài trước khi làm bài tập thực hành.</p>
  <img src="/images/html-hero-1200.webp"
       alt="Giao diện trình duyệt với mã HTML"
       width="1200"
       height="675">
  <a href="/bai-hoc/html">Đọc bài học</a>
</main>

<script type="module" src="/js/enhance.js"></script>
```

JavaScript vẫn có thể nâng cấp bộ đếm, bộ lọc hoặc hành vi tương tác sau. **Nội dung chính và URL ảnh đã hiện diện trong HTML**, nên việc khám phá tài nguyên không phải đợi module tạo toàn bộ cấu trúc.

**Lưu ý về hydration:** không phải mọi framework hoặc mọi kiểu hydration đều trì hoãn phát hiện ảnh giống nhau. Hãy kiểm tra **HTML phản hồi thực tế** và thời điểm request của ứng dụng, thay vì chỉ đoán theo tên công nghệ.

## 7. `srcset` và `sizes`: ảnh responsive vẫn có thể được phát hiện trong HTML

Một trang thường cần phiên bản ảnh khác nhau tùy kích thước vùng hiển thị và mật độ điểm ảnh. Thay vì dùng JavaScript tự tính rồi gán `src`, hãy dùng cơ chế HTML:

```html
<img
  src="/images/hero-1200.webp"
  srcset="
    /images/hero-640.webp 640w,
    /images/hero-960.webp 960w,
    /images/hero-1200.webp 1200w,
    /images/hero-1800.webp 1800w"
  sizes="(max-width: 48rem) 100vw, 48rem"
  width="1200"
  height="675"
  alt="Một người đang học cách tổ chức nội dung HTML">
```

Ở đây:

- `src` là nguồn dự phòng và tham gia lựa chọn theo quy tắc trình duyệt.
- `srcset` cung cấp nhiều ứng viên ảnh với **width descriptors** như `640w`.
- `sizes` mô tả **kích thước hiển thị dự kiến** của ảnh theo các điều kiện viewport; trình duyệt phối hợp viewport, mật độ điểm ảnh và những yếu tố khác để chọn ứng viên.
- `width`/`height` giữ tỷ lệ kích thước nội tại tương ứng, giúp giảm dịch chuyển layout.

**Đừng hiểu `sizes="100vw"` là ảnh luôn có chiều rộng đúng 100vw trên mọi layout.** Đây là gợi ý kích thước cho thuật toán chọn nguồn. Nếu CSS thực tế chỉ hiển thị ảnh rộng khoảng 48rem ở màn hình lớn, hãy mô tả đúng để tránh tải ảnh quá nặng.

### `currentSrc` cho biết trình duyệt đã chọn nguồn nào

```js
const image = document.querySelector("img");
console.log(image.currentSrc);
```

`image.currentSrc` có thể khác `image.src` vì trình duyệt chọn ứng viên từ `srcset` hoặc `picture`. Khi đo, phải đối chiếu **URL thực sự được yêu cầu**, không chỉ xem chuỗi trong `src`.

### `picture` cho nhiều định dạng hoặc art direction

```html
<picture>
  <source
    type="image/avif"
    srcset="/images/hero-960.avif 960w,
            /images/hero-1600.avif 1600w"
    sizes="(max-width: 48rem) 100vw, 48rem">
  <source
    type="image/webp"
    srcset="/images/hero-960.webp 960w,
            /images/hero-1600.webp 1600w"
    sizes="(max-width: 48rem) 100vw, 48rem">
  <img
    src="/images/hero-1200.jpg"
    width="1200"
    height="675"
    alt="Người học đang xem mã HTML trên màn hình">
</picture>
```

Trình duyệt chọn nguồn phù hợp theo `type`, `media` nếu có, và các quy tắc chọn nguồn. Ảnh được hiển thị và có văn bản thay thế thông qua `img`.

**Cạm bẫy khi preload:** preload bừa một `hero.jpg` trong khi phần lớn trình duyệt thực tế chọn `hero.avif` có thể làm tải thêm tài nguyên không dùng. Cần **khớp preload với nguồn thực tế**, hoặc không dùng preload nếu không có cách cấu hình đáng tin.

## 8. `loading="lazy"`: rất hữu ích cho ảnh dưới màn hình, dễ gây hại cho ảnh LCP

Thuộc tính `loading` của `img` có thể gợi ý chiến lược tải:

```html
<!-- Ảnh phụ nằm sâu phía dưới nội dung -->
<img src="/images/vi-du-phu.webp"
     alt="Ảnh minh họa phụ"
     width="800"
     height="450"
     loading="lazy">
```

Với ảnh dưới vùng nhìn thấy, lazy loading có thể tiết kiệm băng thông và giảm cạnh tranh tài nguyên.

Nhưng với ảnh chính ở ngay đầu trang:

```html
<!-- Dễ bất lợi cho ảnh LCP -->
<img src="/images/hero.webp"
     alt="Minh họa bài học"
     width="1200"
     height="675"
     loading="lazy">
```

lazy loading có thể làm trình duyệt **trì hoãn việc yêu cầu** cho đến khi nó quyết định ảnh ở đủ gần viewport theo ngưỡng tải. Ảnh nhìn thấy ngay ở màn hình đầu thường **không nên** được gắn `loading="lazy"`.

### Mẫu cho ảnh LCP

```html
<img src="/images/hero.webp"
     alt="Minh họa bài học"
     width="1200"
     height="675"
     fetchpriority="high">
```

Có thể viết `loading="eager"` để bày tỏ ý định rõ ràng; **eager là hành vi tải mặc định khi không có yêu cầu lazy**. Không thêm lazy rồi hy vọng `fetchpriority="high"` sẽ luôn hóa giải toàn bộ ảnh hưởng: hai thuộc tính phục vụ các quyết định khác nhau.

**Đừng áp dụng “không lazy” cho mọi ảnh của trang.** Chỉ ảnh quan trọng xuất hiện sớm mới cần ưu tiên như vậy; ảnh xa phía dưới vẫn có thể dùng lazy.

## 9. `fetchpriority="high"`: ưu tiên tài nguyên, không làm URL tự xuất hiện

Một ảnh đã có trong HTML:

```html
<img
  src="/images/hero.webp"
  width="1200"
  height="675"
  fetchpriority="high"
  alt="Ảnh chính của bài học HTML">
```

`fetchpriority="high"` là **gợi ý ưu tiên tải** cho trình duyệt trong môi trường hỗ trợ. Nó có thể giúp ảnh chính cạnh tranh tài nguyên hiệu quả hơn, nhưng:

- Không tự tạo URL ảnh nếu chưa có `src`, `srcset`, CSS rule hoặc preload.
- Không đảm bảo request chắc chắn đứng đầu hàng đợi trong mọi trình duyệt.
- Không giảm trực tiếp dung lượng ảnh hay thời gian xử lý máy chủ.
- Không đảm bảo ảnh được vẽ ngay sau khi tải nếu còn bị chặn bởi render/layout.
- Không nên thêm `high` cho mọi ảnh, vì khi mọi tài nguyên đều “ưu tiên cao”, độ ưu tiên tương đối trở nên kém hữu ích.

### Ba giá trị thường dùng

| Giá trị | Ý nghĩa khái quát | Trường hợp cân nhắc |
| --- | --- | --- |
| `high` | Gợi ý mức ưu tiên cao hơn. | Ảnh LCP đã xác định, hoặc một tài nguyên thực sự quan trọng. |
| `low` | Gợi ý mức ưu tiên thấp hơn. | Tài nguyên không thiết yếu ở giai đoạn đầu, có căn cứ đo. |
| `auto` | Để trình duyệt tự quyết định ưu tiên. | Mặc định cho phần lớn tài nguyên. |

Đừng nhầm `fetchpriority` với `loading`:

- `loading` liên quan tới **thời điểm có thể trì hoãn request**.
- `fetchpriority` liên quan tới **gợi ý mức ưu tiên** khi tài nguyên tham gia tải.

**Ưu tiên phát hiện đúng tài nguyên trước, rồi mới cân nhắc điều chỉnh priority** dựa trên số liệu thực.

## 10. `<link rel="preload" as="image">`: báo URL sớm hơn chỗ dùng thật

Khi ảnh LCP nằm sâu trong HTML hoặc URL bị che sau việc tải stylesheet, trình duyệt có thể được gợi ý tải trước ngay trong `head`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trang bài học</title>
  <link
    rel="preload"
    as="image"
    href="/images/hero-1200.webp"
    fetchpriority="high">
</head>
<body>
  <main>
    <h1>Học HTML</h1>
    <img
      src="/images/hero-1200.webp"
      alt="Người học đang khám phá cấu trúc HTML"
      width="1200"
      height="675"
      fetchpriority="high">
  </main>
</body>
</html>
```

Điều cần nhận ra:

1. `link rel="preload"` được đặt **trước** thẻ `img` trong tài liệu, nên trình duyệt có cơ hội phát hiện URL sớm hơn.
2. `as="image"` cho biết **loại tài nguyên đích** để áp dụng cơ chế tải và chính sách phù hợp.
3. `href` và `src` trỏ tới **cùng tài nguyên**, giúp trình duyệt có cơ hội dùng lại kết quả preload khi điều kiện request khớp.
4. `fetchpriority="high"` có thể kết hợp với preload và ảnh chính khi có căn cứ.

### Preload không phải lúc nào cũng cần

Nếu ảnh đã xuất hiện rất sớm trong HTML và Network cho thấy request bắt đầu sớm, thêm preload có thể **không đem lại nhiều lợi ích**. Nếu preload sai URL, sai mode tải, sai điều kiện thiết bị hoặc làm nhiều tài nguyên cạnh tranh, trang thậm chí có thể kém hơn.

Không nên mặc định: **“Ảnh quan trọng nào cũng phải preload.”** Hãy đo xem **resource load delay** có thực sự là nút thắt hay không.

### Phân biệt preload và prefetch

`preload` được dùng để chuẩn bị một tài nguyên dự kiến cần **cho trang hiện tại sớm**. `prefetch` thường gợi ý tài nguyên có thể cần **trong tương lai**; cơ chế và mức ưu tiên khác nhau. Đối với ảnh LCP hiện tại, dùng `prefetch` thay `preload` không phải phương án tương đương.

## 11. Responsive preload: phải khớp nguồn trình duyệt chọn

Với ảnh responsive, một preload cố định có nguy cơ chỉ tải đúng trên một kích thước màn hình:

```html
<!-- Dễ gây tải thừa nếu màn hình chọn ảnh 640w thay vì 1800w -->
<link rel="preload" as="image" href="/images/hero-1800.webp">
```

Trong môi trường hỗ trợ, `imagesrcset` và `imagesizes` trên preload ảnh có thể giúp gợi ý **cùng thuật toán chọn ứng viên** mà `img` sử dụng:

```html
<head>
  <link rel="preload"
        as="image"
        imagesrcset="/images/hero-640.webp 640w,
                     /images/hero-1200.webp 1200w,
                     /images/hero-1800.webp 1800w"
        imagesizes="(max-width: 48rem) 100vw, 48rem"
        fetchpriority="high">
</head>
<body>
  <img
    src="/images/hero-1200.webp"
    srcset="/images/hero-640.webp 640w,
            /images/hero-1200.webp 1200w,
            /images/hero-1800.webp 1800w"
    sizes="(max-width: 48rem) 100vw, 48rem"
    width="1200"
    height="675"
    fetchpriority="high"
    alt="Minh họa cách cấu trúc một tài liệu HTML">
</body>
```

Trong ví dụ này, `imagesrcset` và `imagesizes` là thông tin responsive cho **preload**. `srcset` và `sizes` thuộc **ảnh được hiển thị**. Không có `href` ở preload responsive để tránh buộc một fallback URL cố định bị tải ngoài ý muốn trong những trường hợp xử lý không hỗ trợ như mong đợi; vẫn cần **kiểm thử hỗ trợ trình duyệt mục tiêu**.

### Với `picture` và art direction

Nếu `picture` dùng nhiều `source media` hoặc `type` khác nhau, preload có thể cần khai báo **điều kiện và định dạng phù hợp**. Một số tình huống art direction/định dạng không đơn giản để preload một cách hoàn toàn tương ứng.

Khi chưa chắc:

1. Trước tiên hãy bảo đảm `picture`/`img` có cấu trúc đúng.
2. Xem URL ở `img.currentSrc` và các request thực tế trong Network.
3. Chỉ thêm preload khi biết browser cần nguồn nào trong từng trường hợp mục tiêu.
4. Thử ở viewport nhỏ/lớn và trên trình duyệt khác nhau.
5. Tìm dấu hiệu **tải hai biến thể ảnh nhưng chỉ dùng một**.

**Mục đích của preload là phát hiện sớm tài nguyên thật sự cần**, không phải tạo thêm một request chỉ để Network có dòng “preload”.

## 12. `decoding` và kích thước hiển thị: có lợi nhưng không thay discovery

Thuộc tính `decoding` trên `img` có thể cung cấp gợi ý về cách trình duyệt giải mã và phối hợp việc vẽ ảnh:

```html
<img
  src="/images/hero.webp"
  width="1200"
  height="675"
  decoding="async"
  alt="Minh họa nội dung bài học">
```

**Đừng coi `decoding="async"` là một mẹo chắc chắn làm LCP nhanh hơn.** Tác dụng cụ thể phụ thuộc trình duyệt, kích thước, thời điểm giải mã và công việc render. Trong một số hoàn cảnh, việc sắp lịch giải mã có thể thay đổi thời điểm ảnh được vẽ.

Tương tự:

```css
img.hero {
  display: block;
  width: 100%;
  height: auto;
}
```

và `width`/`height` trong HTML giúp trình duyệt dự trù không gian, giảm nguy cơ **CLS**. Nhưng giữ đúng tỷ lệ không tự làm URL ảnh **được phát hiện sớm hơn**.

### Dung lượng và định dạng cũng quan trọng

Khi ảnh đã được phát hiện sớm mà tải vẫn lâu, cần kiểm tra:

- Có thể giảm dung lượng thông qua nén, định dạng hiện đại hoặc độ phân giải phù hợp không?
- `srcset`/`sizes` có khiến trình duyệt chọn tệp quá lớn cho vùng hiển thị không?
- Máy chủ/CDN có phản hồi nhanh và cache phù hợp không?
- Có những request khác chiếm đường truyền trong giai đoạn đầu không?

**Không áp dụng cùng một giải pháp cho mọi pha:** preload chủ yếu nhắm tới phát hiện và bắt đầu tải; nén ảnh chủ yếu nhắm tới **resource load duration**; giảm tác vụ main thread có thể nhắm tới **element render delay**.

## 13. Phân rã LCP thành bốn phần để tìm nút thắt

Đối với một LCP được tạo bởi **ảnh có yêu cầu tài nguyên**, có thể chia thời gian đến LCP thành bốn phần thực dụng:

1. **TTFB:** thời gian từ bắt đầu điều hướng đến khi byte đầu tiên của tài liệu HTML đến theo định nghĩa đo tương ứng.
2. **Resource load delay:** thời gian từ mốc phản hồi tài liệu đến lúc yêu cầu ảnh LCP bắt đầu.
3. **Resource load duration:** thời gian yêu cầu/tải tài nguyên ảnh từ request start đến response end.
4. **Element render delay:** thời gian từ lúc tải xong ảnh đến khi phần tử được vẽ thành LCP.

Sơ đồ:

```text
Điều hướng   TTFB    Request ảnh     Ảnh tải xong       LCP
    |---------|-----------|---------------|----------------|
       (1)         (2)            (3)              (4)

(1) TTFB
(2) Resource load delay
(3) Resource load duration
(4) Element render delay
```

Đây là **mô hình chẩn đoán ảnh LCP** trong trường hợp thông thường. Khi LCP là văn bản, ảnh được lấy từ cache khác thường, ảnh hiển thị tiến dần, hoặc dữ liệu Performance API thiếu thông tin, cần điều chỉnh cách diễn giải; không cố áp bốn pha ảnh vào mọi loại LCP.

### Công thức định hướng

Nếu các mốc dùng chung một gốc thời gian từ điều hướng:

```text
TTFB                 = HTML responseStart
Resource load delay  = image requestStart - HTML responseStart
Resource load duration = image responseEnd - image requestStart
Element render delay = LCP time - image responseEnd

LCP ≈ TTFB
    + Resource load delay
    + Resource load duration
    + Element render delay
```

Các API và hệ thống đo có thể có chi tiết riêng về thời điểm bắt đầu, redirect, cache, Resource Timing và cross-origin. Vì vậy coi đây là **khung phân tích có kiểm tra dữ liệu**, không phải phép tính bất biến cho mọi phiên.

## 14. Ví dụ tính toán: phát hiện ảnh muộn làm LCP tăng

Giả sử một lần đo trong môi trường kiểm thử cho:

| Mốc | Thời gian từ điều hướng |
| --- | ---: |
| HTML bắt đầu trả về (TTFB) | 600 ms |
| Request ảnh chính bắt đầu | 1.650 ms |
| Request ảnh chính kết thúc | 2.250 ms |
| Ảnh được vẽ thành LCP | 2.700 ms |

Từ dữ liệu đó:

```text
TTFB                  = 600 ms
Resource load delay   = 1.650 - 600 = 1.050 ms
Resource load duration= 2.250 - 1.650 = 600 ms
Element render delay  = 2.700 - 2.250 = 450 ms

Tổng LCP             = 600 + 1.050 + 600 + 450
                     = 2.700 ms
```

Các pha có độ dài tương đối như sau (mỗi ký tự `#` tượng trưng cho khoảng 150 ms):

```text
TTFB                ####       600 ms
Chờ request ảnh     #######  1.050 ms
Tải ảnh             ####       600 ms
Chờ render          ###        450 ms
```

**Phần lớn thời gian sau TTFB đang nằm ở resource load delay (1.050 ms).** Điều này gợi ý nên điều tra **ảnh được phát hiện lúc nào** và có bị chặn/xếp hàng hay không trước khi chỉ tập trung nén ảnh.

### Giả thuyết cải thiện

Giả sử đổi từ tạo ảnh bằng JS muộn sang `img src` trong HTML, khiến request bắt đầu ở **950 ms** thay vì **1.650 ms**. Nếu trong một thí nghiệm giả định giữ nguyên TTFB, thời gian tải ảnh và render delay:

```text
LCP dự kiến = 600 + (950 - 600) + 600 + 450
            = 2.000 ms
```

Chênh lệch lý thuyết là **700 ms**.

Nhưng đây là **giả thuyết có điều kiện**, không phải cam kết. Khi đổi thời điểm request, trình duyệt có thể đổi ưu tiên, cạnh tranh băng thông, giải mã, lịch render hoặc phần tử LCP. Kết quả thực tế phải được đo lại.

### Câu hỏi chẩn đoán từ phép tính

- Nếu **TTFB** chiếm phần lớn: xem server, CDN, cache tài liệu, redirect.
- Nếu **resource load delay** lớn: xem vị trí `img`, CSS background, JavaScript tạo ảnh, lazy loading, preload/priority.
- Nếu **resource load duration** lớn: xem kích thước ảnh, định dạng, tốc độ mạng, cache, CDN.
- Nếu **element render delay** lớn: xem CSS, hiển thị, giải mã, main thread, script dài, animation và layout.

Một trang có thể có **nhiều điểm nghẽn cùng lúc**. Hãy ưu tiên pha lớn và nguyên nhân đã được quan sát.

## 15. Đo thời điểm phát hiện ảnh bằng Chrome DevTools Network

Không có một cột phổ quát mang tên “discovery timestamp” phản ánh chính xác **lúc parser nhìn thấy URL** trong mọi trường hợp. Trong thực tế, bạn dùng các dấu hiệu như **request start, Initiator, priority, waterfall và tài liệu HTML/CSS/JS đã tải** để suy luận giai đoạn phát hiện.

### Quy trình đo một lần tải

1. Mở trang trong Chrome, bật **DevTools → Network**.
2. Bật **Preserve log** khi cần theo dõi điều hướng; bật **Disable cache** trong điều kiện thử có DevTools đang mở để đánh giá đường tải nguội.
3. Chọn cấu hình mạng/CPU phù hợp với câu hỏi, ghi rõ thông số và giữ cố định giữa các lần đo.
4. Tải lại trang.
5. Lọc **Img** hoặc tìm URL ảnh chính.
6. Kiểm tra **Name/URL**, **Status**, **Initiator**, **Size**, **Priority** nếu có, và **Waterfall**.
7. Mở chi tiết request, xem mục **Timing** để biết thời gian chờ, request, response và các bước tương ứng.
8. So vị trí bắt đầu request ảnh với request HTML, CSS, JS và mốc LCP từ Performance.

**Không suy đoán ảnh LCP chỉ theo phần mở rộng `.webp` hoặc kích thước byte.** Xác nhận phần tử thực sự được báo là LCP trước khi quyết định URL nào cần xem.

### Đọc Initiator

Một số dấu hiệu thường gặp:

| Initiator / chuỗi nguyên nhân | Diễn giải có thể có | Việc cần kiểm tra thêm |
| --- | --- | --- |
| HTML parser / document | URL có thể được khám phá qua markup. | Ảnh ở vị trí nào trong HTML? Có lazy hoặc responsive source không? |
| Stylesheet | CSS có thể chứa `background-image` hoặc dẫn tới ảnh. | CSS tải khi nào? Rule nào được áp dụng? |
| Script | Mã có thể gán `src` hoặc tạo phần tử ảnh. | Script và dependencies tải khi nào? Có đợi API không? |
| Preload | Một `link rel="preload"` hoặc cơ chế preload đã yêu cầu tài nguyên. | Resource preload có được dùng lại hay bị tải thừa? |

Tên cột, cách hiển thị Initiator và phân loại có thể thay đổi giữa phiên bản DevTools. **Đây là dấu hiệu điều tra, không phải bằng chứng tuyệt đối về thời điểm parser nhận biết URL.**

### Dùng Waterfall để kiểm tra giả thuyết

Ví dụ giả định:

```text
0 ms                    1000 ms                 2000 ms
|------------------------|-----------------------|
HTML       [=====]
CSS             [==========]
main.js             [===============]
hero.jpg                                [==========]
```

Nếu ảnh bắt đầu rất muộn sau JavaScript, hãy tìm xem `src` có được gán bởi JS hay không. Nếu ảnh bắt đầu sau CSS, kiểm tra background image. Nếu ảnh được tải sớm nhưng LCP vẫn muộn, chuyển sang phân tích **render delay** thay vì tiếp tục thêm preload vô hạn.

## 16. Performance panel: xác nhận đúng phần tử LCP và thời điểm vẽ

Để kết luận một thay đổi ảnh hưởng LCP, Network **chưa đủ**: request start không phải thời điểm người dùng thấy ảnh.

Trong Chrome DevTools:

1. Mở **Performance**.
2. Bắt đầu một lần ghi quá trình tải trang (*record and reload*) trong cấu hình mạng/CPU đã chọn.
3. Tìm mốc **LCP** hoặc phần **Web Vitals / Timings / Insights** tùy phiên bản DevTools.
4. Xác định **phần tử LCP**: ảnh, poster, ảnh nền hay văn bản; kiểm tra URL nguồn khi có.
5. Xem vị trí LCP trên timeline so với các request ở Network.
6. Quan sát main thread, tác vụ JavaScript dài, stylesheet, layout/paint quanh thời điểm ảnh được vẽ.
7. Nếu DevTools có phần phân tích subparts, đối chiếu các pha **TTFB, load delay, load duration, render delay** với dữ liệu chi tiết.

### Hai hiện tượng cần chú ý

**Hiện tượng A: request ảnh bắt đầu muộn.** Ảnh chỉ được phát hiện khi JS chạy hoặc CSS đến. Khả năng cao tối ưu phát hiện/resource load delay có ích.

**Hiện tượng B: request ảnh tải xong sớm nhưng LCP muộn.** Có thể ảnh chờ CSS, giải mã, layout, thành phần bị ẩn hoặc main thread bận. Trong tình huống này, thêm một preload giống hệt không giải quyết nguyên nhân.

**LCP element có thể thay đổi trong quá trình tải.** Ban đầu tiêu đề có thể là ứng viên lớn nhất; khi ảnh lớn xuất hiện, ảnh trở thành ứng viên mới. Đừng lấy mốc sớm nhất được công bố rồi cho rằng đó là LCP cuối cùng của lượt tải.

## 17. Quan sát LCP với PerformanceObserver

Để nghiên cứu ngay trong Console hoặc trong một script thử nghiệm, có thể theo dõi các **largest-contentful-paint entries** ở trình duyệt hỗ trợ:

```js
if (
  "PerformanceObserver" in window &&
  PerformanceObserver.supportedEntryTypes?.includes(
    "largest-contentful-paint"
  )
) {
  const observer = new PerformanceObserver((list) => {
    for (const entry of list.getEntries()) {
      console.log({
        lcpCandidateTime: Math.round(entry.startTime),
        size: entry.size,
        element: entry.element,
        url: entry.url || "(không có URL ảnh)"
      });
    }
  });

  observer.observe({
    type: "largest-contentful-paint",
    buffered: true
  });
} else {
  console.log("Môi trường này không hỗ trợ LCP observer.");
}
```

Các trường thường hữu ích:

| Trường | Ý nghĩa khi điều tra |
| --- | --- |
| `entry.startTime` | Thời gian của ứng viên LCP tính từ gốc thời gian của tài liệu. |
| `entry.element` | Phần tử DOM liên quan khi có thể truy cập. |
| `entry.url` | URL ảnh nếu ứng viên có tài nguyên ảnh phù hợp và thông tin được cung cấp. |
| `entry.size` | Diện tích nội dung dùng trong thuật toán xét ứng viên LCP, không phải dung lượng tệp byte. |

### Giới hạn của ví dụ

- Đây là **quan sát các ứng viên**, không phải công cụ phân tích Core Web Vitals hoàn chỉnh.
- Thời điểm LCP cuối cùng thường chỉ có thể chốt khi xét các điều kiện tương tác/ẩn trang và đời sống của trang; entry cuối cùng quan sát được lúc đang xem Console chưa nhất thiết là giá trị RUM cuối.
- Thông tin element/URL có thể bị hạn chế bởi điều kiện riêng; API không có ở mọi trình duyệt.
- Một script quan sát đặt **sau khi load** có thể dùng `buffered: true` để nhận entry cũ khi được hỗ trợ, nhưng không đảm bảo truy xuất mọi tình huống lịch sử.
- Không dùng mã này để khẳng định website đã đạt ngưỡng LCP thực địa. Nên kết hợp công cụ đo hiện trường chuyên dụng hoặc bộ thư viện đo Web Vitals được duy trì.

## 18. Resource Timing giúp tìm các mốc tải ảnh

Trong Console, sau khi xác định ảnh LCP thực sự:

```js
const hero = document.querySelector("#anh-chinh");
const realUrl = hero?.currentSrc;

if (realUrl) {
  const resources = performance.getEntriesByName(
    realUrl,
    "resource"
  );

  for (const resource of resources) {
    console.table({
      url: resource.name,
      initiatorType: resource.initiatorType,
      startTime: Math.round(resource.startTime),
      requestStart: Math.round(resource.requestStart),
      responseEnd: Math.round(resource.responseEnd),
      duration: Math.round(resource.duration),
      transferSize: resource.transferSize
    });
  }
}
```

`currentSrc` có ý nghĩa đặc biệt khi dùng `srcset` hoặc `picture`, vì tài nguyên được chọn có thể khác `src`.

Lấy thời điểm nhận phản hồi HTML:

```js
const navigation = performance.getEntriesByType("navigation")[0];

if (navigation) {
  console.log({
    htmlResponseStart: Math.round(navigation.responseStart),
    domContentLoaded: Math.round(
      navigation.domContentLoadedEventEnd
    ),
    loadEventEnd: Math.round(navigation.loadEventEnd)
  });
}
```

### Cẩn thận khi đọc dữ liệu

- `resource.startTime`, `requestStart` và các trường khác **không phải tất cả đều là “thời điểm parser phát hiện URL”**.
- Nếu ảnh có cache, service worker, redirect, hoặc được preload, giá trị cần diễn giải theo cơ chế tương ứng.
- Với tài nguyên từ origin khác thiếu header **Timing-Allow-Origin**, trình duyệt có thể hạn chế chi tiết timing; một số mốc hiển thị bằng 0 hoặc không đủ để tính.
- Một số request có thể bị hợp nhất, lấy từ cache hoặc được đo khác nhau; đừng kết luận chính xác tới từng mili giây từ một lần thử.
- Mã đo thời gian tài nguyên **không tự xác định đây là ảnh LCP**. Phải đối chiếu LCP element từ Performance/observer.

### Tính pha chờ tải trong một trường hợp phù hợp

```js
const nav = performance.getEntriesByType("navigation")[0];
const img = document.querySelector("#anh-chinh");
const resource = img
  ? performance.getEntriesByName(img.currentSrc, "resource")[0]
  : null;

if (nav && resource && resource.requestStart > 0) {
  const delay = resource.requestStart - nav.responseStart;
  const duration = resource.responseEnd - resource.requestStart;

  console.log({
    resourceLoadDelayMs: Math.round(delay),
    resourceLoadDurationMs: Math.round(duration)
  });
}
```

Đoạn này **chỉ tính hai pha** khi có dữ liệu đủ dùng, chưa tính LCP render delay vì chưa có entry LCP xác thực. Nếu phép tính âm hoặc bất thường, đừng ép thành “lỗi trình duyệt”; hãy kiểm tra gốc thời gian, preload, cache và dữ liệu thực.

## 19. Thí nghiệm đối chứng: phát hiện sớm hơn có cải thiện LCP không?

Để kiểm tra một giả thuyết, hãy so sánh **cùng một trang và cùng một ảnh** theo các phương án:

| Phương án | Cách khai báo ảnh chính | Giả thuyết |
| --- | --- | --- |
| **A — CSS muộn** | `background-image` nằm trong stylesheet tải ngoài ở giai đoạn sau. | URL ảnh có thể phát hiện muộn khi CSS đến. |
| **B — HTML trực tiếp** | `<img src="...">` trong phần nội dung chính của HTML. | Trình duyệt có thể phát hiện sớm hơn mà không chờ CSS/JS. |
| **C — HTML + priority** | Như B, thêm `fetchpriority="high"` khi ảnh thực sự là LCP. | Có thể giảm thời gian xếp hàng/tải cạnh tranh. |
| **D — HTML + preload** | Như B, thêm preload URL khớp trong `head` khi còn độ trễ phát hiện đáng kể. | Có thể bắt đầu request sớm hơn nữa. |

### Điều kiện kiểm soát

Để so sánh có ý nghĩa, cố gắng giữ ổn định:

- Cùng thiết bị, kích thước viewport, DPR và loại kết nối mô phỏng.
- Cùng URL ảnh hoặc cùng dung lượng/định dạng tài nguyên khi khảo sát discovery.
- Cùng cấu hình cache (ví dụ đều đo tải nguội), cùng trạng thái service worker.
- Cùng phiên bản ứng dụng, máy chủ/CDN, CSS và bố cục cần thiết.
- Cùng cách ghi bằng Network/Performance.
- Nhiều lượt thử, không kết luận từ một lần; xem phân bố, trung vị hoặc phân vị phù hợp.

### Mẫu bảng ghi kết quả

| Mẫu | Request start ảnh | Response end ảnh | LCP | LCP element | Ghi chú |
| --- | ---: | ---: | ---: | --- | --- |
| A — CSS muộn | Ghi từ Network | Ghi từ Network | Ghi từ Performance | Ảnh hay chữ? | Initiator CSS? |
| B — HTML | Ghi từ Network | Ghi từ Network | Ghi từ Performance | Có đổi không? | Parser phát hiện? |
| C — Priority | Ghi từ Network | Ghi từ Network | Ghi từ Performance | Có đổi không? | Ưu tiên có khác? |
| D — Preload | Ghi từ Network | Ghi từ Network | Ghi từ Performance | Có đổi không? | Có request thừa? |

**Đừng điền con số dự đoán vào cột kết quả đo.** Các mốc trong phần 14 chỉ là dữ liệu giả định để luyện tính toán.

### Cách kết luận có trách nhiệm

Một kết luận mạnh nên có dạng:

> Trong cấu hình thử đã mô tả, việc đưa URL ảnh chính vào HTML giúp request bắt đầu sớm hơn trong đa số lượt chạy. LCP cũng được đo lại và cải thiện; không phát hiện tải trùng URL trên các viewport đã kiểm tra.

Một kết luận yếu là:

> Thêm `fetchpriority="high"` nên chắc chắn LCP giảm 500 ms trên mọi thiết bị.

Không có bảo đảm kiểu thứ hai. Trình duyệt và điều kiện thực tế có thể khác.

## 20. Ví dụ HTML hoàn chỉnh: ưu tiên ảnh LCP, giữ nội dung có thể dùng khi JS lỗi

Trang dưới đây thể hiện cấu trúc đề xuất cho một bài học:

- Có `doctype`, `html lang="vi"`, `head`/`body` tường minh.
- Ảnh chính có URL **ngay trong HTML**; dùng `fetchpriority="high"` và một preload cùng URL để minh họa trường hợp cần phát hiện sớm.
- Ảnh phụ dưới nội dung dùng `loading="lazy"`.
- Có tiêu đề, `figure/figcaption`, liên kết và biểu mẫu HTML native với nhãn.
- Mô-đun JavaScript chỉ bổ sung thông tin về nguồn ảnh thực tế. Nếu module lỗi, **nội dung và biểu mẫu không biến mất**.

Bạn có thể lưu tệp thành `index.html` rồi chạy qua một máy chủ HTTP local. Các URL `/images/...`, `/js/...` và `/gui-phan-hoi` chỉ là **đường dẫn minh họa**; chúng phải có tài nguyên/backend tương ứng khi triển khai thật.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Tải ảnh chính sớm trong HTML</title>

  <!-- Chỉ giữ preload khi đo thấy thật sự có lợi. -->
  <link
    rel="preload"
    as="image"
    href="/images/html-hero-1200.webp"
    fetchpriority="high">

  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 56rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    img {
      max-width: 100%;
      height: auto;
    }

    figure { margin: 1rem 0; }

    figcaption {
      margin-top: 0.4rem;
      font-size: 0.95rem;
    }

    textarea {
      display: block;
      width: 100%;
      max-width: 100%;
      min-height: 8rem;
      margin-top: 0.5rem;
      font: inherit;
    }

    button {
      padding: 0.55rem 0.9rem;
      font: inherit;
    }

    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>

  <script type="module" src="/js/enhance.js"></script>
</head>
<body>
  <header>
    <h1>Khám phá cách trình duyệt tải tài nguyên</h1>
    <p>
      Học cách phát hiện ảnh chính sớm, kiểm tra Network
      và tìm thời điểm ảnh được vẽ thành LCP.
    </p>
  </header>

  <main>
    <article>
      <h2>Ảnh chính của bài học</h2>
      <figure>
        <img
          id="anh-chinh"
          src="/images/html-hero-1200.webp"
          width="1200"
          height="675"
          fetchpriority="high"
          alt="Người học quan sát một trang HTML trong DevTools">
        <figcaption>
          Ảnh được khai báo trong HTML để trình duyệt
          không phải chờ script tạo thẻ img.
        </figcaption>
      </figure>

      <p>
        Để quan sát thời gian tải, mở DevTools
        và tìm request ảnh trong Network.
      </p>
      <p id="nguon-anh">
        Nguồn ảnh được khai báo ngay trong HTML.
      </p>

      <h2>Đọc thêm</h2>
      <p>
        <a href="/bai-hoc/html">
          Đọc bài học về cấu trúc tài liệu HTML
        </a>
      </p>

      <figure>
        <img
          src="/images/devtools-vi-du.webp"
          alt="Ảnh minh họa thứ hai về bảng Network trong DevTools"
          width="900"
          height="506"
          loading="lazy">
        <figcaption>
          Ảnh phụ nằm sau nội dung chính, có thể tải lười.
        </figcaption>
      </figure>
    </article>

    <section aria-labelledby="phan-hoi-title">
      <h2 id="phan-hoi-title">Phản hồi bài học</h2>
      <form action="/gui-phan-hoi" method="post">
        <label for="phan-hoi">
          Nội dung phản hồi (bắt buộc)
        </label>
        <textarea id="phan-hoi"
                  name="phan-hoi"
                  rows="4"
                  required></textarea>
        <button type="submit">Gửi phản hồi</button>
      </form>
      <p>
        Biểu mẫu vẫn có thể nhập và tạo yêu cầu gửi
        khi JavaScript không chạy.
      </p>
    </section>
  </main>
</body>
</html>
```

### Tệp JavaScript bổ sung — `/js/enhance.js`

```js
const image = document.querySelector("#anh-chinh");
const output = document.querySelector("#nguon-anh");

if (image && output) {
  const source = image.currentSrc || image.src;

  if (source) {
    output.textContent = "Ảnh trình duyệt chọn: " + source;
  }
}
```

Mô-đun này **không cần thiết để ảnh có `src` hoặc để form hoạt động**. Nếu file `enhance.js` trả 404, phần HTML vẫn chứa nội dung, ảnh và các điều khiển.

### Vì sao ví dụ không gắn lazy cho ảnh chính?

Ảnh chính được dự kiến hiển thị ở vùng đầu trang và có khả năng là LCP. Gắn lazy ở đây có thể trì hoãn request. Ảnh phụ xa hơn được gắn `loading="lazy"` vì không cần được tải trước nội dung quan trọng.

### Vì sao preload và `fetchpriority` không phải cấu hình bắt buộc?

Ví dụ cố ý trình bày cả hai để người học quan sát. Trong sản phẩm thật, **chỉ giữ những tối ưu đo thấy có lợi**. Nếu HTML đưa ảnh chính ra sớm và request đã bắt đầu kịp thời, preload có thể thừa. Nếu ảnh chính không phải LCP ở một viewport, gợi ý ưu tiên cao có thể cạnh tranh với tài nguyên cần thiết khác.

### Kiểm tra khả năng truy cập

- `alt` mô tả ảnh có ý nghĩa; không dùng tên tệp làm văn bản thay thế.
- Liên kết có `href` thật, không chỉ `onclick`.
- Biểu mẫu có `label` và `name`, có thể dùng bàn phím.
- `width`/`height` giúp giữ tỷ lệ trong lúc ảnh chờ tải, hạn chế chuyển động bố cục.
- Nội dung chữ vẫn đọc được khi ảnh, CSS hoặc JavaScript không tải.

## 21. So sánh hai phiên bản với cùng một ảnh

### Phiên bản A — phát hiện muộn

```html
<main>
  <h1>Học HTML</h1>
  <div id="vung-anh"></div>
</main>
<script type="module" src="/js/render-hero.js"></script>
```

```js
// render-hero.js
const response = await fetch("/api/thong-tin-bai-hoc");
const data = await response.json();

const image = document.createElement("img");
image.src = data.heroUrl;
image.alt = data.heroAlt;
document.querySelector("#vung-anh").append(image);
```

Trong tình huống này, trình duyệt không biết URL ảnh cho tới khi module và API hoàn thành. Nếu API gặp lỗi, ảnh có thể không hiện. Nếu dữ liệu quan trọng chỉ nằm trong API, nội dung cốt lõi cũng có nguy cơ biến mất.

### Phiên bản B — phát hiện từ HTML

Nếu máy chủ đã biết URL ảnh và nội dung ở thời điểm trả HTML:

```html
<main>
  <h1>Học HTML</h1>
  <figure>
    <img
      src="/images/html-hero-1200.webp"
      alt="Người học đang xem mã HTML"
      width="1200"
      height="675"
      fetchpriority="high">
    <figcaption>Học cấu trúc trang HTML qua ví dụ.</figcaption>
  </figure>
  <a href="/bai-hoc/html">Đọc bài học</a>
</main>
```

Ảnh có thể được phát hiện từ markup, không đợi API. Trang vẫn có tiêu đề, ảnh và liên kết nếu JavaScript lỗi. **Không có nghĩa B luôn thắng A trên mọi thiết bị**: vẫn phải so sánh Network, LCP element và kết quả thực tế.

## 22. Các lỗi thường gặp khi tối ưu ảnh LCP

| Dấu hiệu | Nguyên nhân thường gặp | Điều cần thử |
| --- | --- | --- |
| Hero được đặt `loading="lazy"` | Request có thể bị trì hoãn theo ngưỡng gần viewport. | Bỏ lazy trên ảnh thực sự ở vùng đầu trang. |
| Ảnh có `data-src` nhưng không có `src` | Cần đợi script gán URL. | Đưa nguồn thật vào HTML khi có thể. |
| CSS background tải rất muộn | URL xuất hiện sau khi stylesheet được nhận và áp dụng. | Đánh giá việc dùng `img` đúng ngữ nghĩa hoặc preload URL thật sự cần. |
| Request ảnh bắt đầu sau API | JS phải đợi dữ liệu để tạo ảnh. | Render thông tin ảnh có sẵn tại server, hoặc giảm chuỗi phụ thuộc. |
| Đã có `fetchpriority="high"` mà request vẫn muộn | Priority không tạo discovery. | Xem URL được phát hiện từ đâu và khi nào. |
| Thêm preload nhưng không cải thiện LCP | Ảnh có thể đã tải sớm; nút thắt là render delay. | Xem Performance và các pha LCP. |
| Preload tải bản JPEG, `picture` chọn AVIF | URL preload không khớp nguồn sử dụng. | So `currentSrc`, Network và điều kiện `source`. |
| Có hai request ảnh gần giống | Preload sai URL/biến thể/chế độ hoặc thay source. | Kiểm tra URL, request mode, responsive source và cache. |
| Tất cả ảnh đều `fetchpriority="high"` | Không còn sự phân biệt ưu tiên hữu ích. | Chỉ ưu tiên tài nguyên then chốt sau đo. |
| Ảnh lớn tải chậm dù request bắt đầu sớm | Resource load duration lớn. | Tối ưu dung lượng, định dạng, kích thước, CDN và cache. |
| Ảnh tải xong nhưng LCP chậm | Element render delay lớn. | Kiểm tra CSS, main thread, decode, animation và phần tử ẩn. |
| Ảnh khác trở thành LCP trên mobile | Thay đổi kích thước, layout và candidate. | Đo trên nhiều viewport/thiết bị, không chỉ desktop. |
| HTML không có `width`/`height` | Không gian ảnh có thể dịch chuyển khi tải. | Khai báo kích thước/tỷ lệ phù hợp để giảm CLS. |
| Chỉ xem Network Duration | Bỏ qua thời điểm bắt đầu request và render. | Đo request start **và** LCP trong Performance. |
| Lấy ảnh qua `file://` nhưng đo như website HTTP | Cách tải tài nguyên khác, khó đối chiếu. | Dùng HTTP local hoặc môi trường staging nhất quán. |
| Chạy một lần rồi kết luận tối ưu | Cache/mạng/CPU gây nhiễu. | Lặp lại nhiều lượt, giữ điều kiện thử cố định. |
| Dùng `innerHTML` với URL hoặc chữ từ API không tin cậy | Rủi ro chèn markup và làm hỏng DOM. | Xử lý dữ liệu đúng ngữ cảnh; dùng thuộc tính DOM/textContent khi có thể. |
| Script lỗi làm trang trắng | Nội dung và ảnh chỉ được JS tạo. | Giữ HTML cốt lõi và đường dự phòng. |

## 23. Đọc kết quả thực địa: CrUX và đo trong phòng thí nghiệm không giống nhau

**Lab data** như một lần ghi Performance hoặc chạy Lighthouse mô phỏng một tập điều kiện nhất định. Nó có ích để tìm nguyên nhân và kiểm tra một thay đổi kỹ thuật.

**Field data** như Chrome User Experience Report (CrUX), hoặc số liệu Real User Monitoring (RUM) từ người dùng thực, phản ánh các lượt truy cập với thiết bị, mạng, cache, quốc gia và hành vi khác nhau.

Những điểm cần nhớ:

- Một lần thử trên máy mạnh có thể cho LCP 1,5 giây, trong khi nhóm người dùng mạng yếu vẫn ở mức kém.
- Kết quả thực địa thường được tổng hợp theo **phân vị thứ 75** và giai đoạn thời gian xác định; nó không thay đổi tức thời sau mỗi lần deploy.
- Khi đối chiếu trước/sau, hãy phân biệt **URL-level và origin-level** nếu nguồn dữ liệu cung cấp các cấp khác nhau.
- Trong cùng một website, không phải mọi trang đều có cùng LCP element.
- Tốc độ request cải thiện không nhất thiết kéo theo LCP cải thiện tương ứng nếu element render delay tăng.

### Đặt mục tiêu đúng

Mục tiêu thực dụng không phải làm **mọi ảnh** tải sớm nhất, mà là **nội dung quan trọng nhất cho người dùng xuất hiện sớm và ổn định**, với khả năng truy cập tốt.

Một ảnh chính có giá trị thông tin nên được khai báo trong HTML phù hợp, có alt, kích thước, nguồn responsive và ưu tiên tải có căn cứ. Một ảnh trang trí cuối trang có thể tải lười để dành băng thông cho nội dung chính.

## 24. Checklist khi điều tra một ảnh LCP

Trước khi triển khai tối ưu, hãy đi qua danh sách:

1. **Xác nhận LCP element** trong Performance; nó có thật là ảnh đang định tối ưu không?
2. **Ghi URL thực tế** qua `currentSrc`/Network; có thay đổi theo viewport không?
3. **Xác định đường phát hiện:** `img src`, `srcset`, `picture`, CSS, JS hay preload?
4. **Xem khi nào request bắt đầu** so với HTML responseStart, CSS và JS.
5. **Đo resource load delay**; nếu lớn, điều tra discovery và priority.
6. **Đo resource load duration**; nếu lớn, xem kích thước, nén, cache, CDN.
7. **Đo element render delay**; nếu lớn, xem CSS, layout, decode và main thread.
8. **Kiểm tra `loading="lazy"`** có vô tình gắn lên ảnh đầu trang không.
9. **Kiểm tra `fetchpriority`** chỉ dùng cho tài nguyên thật sự quan trọng.
10. **Kiểm tra preload** có đúng URL/định dạng/viewport và được dùng lại không.
11. **Kiểm tra HTML fallback:** khi script lỗi, còn tiêu đề, ảnh có `src`, alt và liên kết không?
12. **Kiểm tra accessibility:** ảnh thông tin có alt đúng, focus các điều khiển còn hoạt động và nội dung không chỉ nằm trong ảnh không?
13. **Thử nhiều viewport** để không tối ưu nhầm một phiên bản ảnh duy nhất.
14. **Ghi điều kiện thử**, đo lại nhiều lần và so sánh LCP chứ không chỉ waterfall.
15. **Đối chiếu số liệu thực địa** để xem cải thiện có đến được người dùng thực không.

## 25. Bài tập thực hành

### Bài 1: Phát hiện ảnh qua HTML hay JavaScript?

Cho hai mẫu:

```html
<!-- Mẫu A -->
<img src="/images/hero.webp"
     alt="Minh họa bài học"
     width="1200" height="675">

<!-- Mẫu B -->
<img id="hero" data-src="/images/hero.webp"
     alt="Minh họa bài học">
<script type="module" src="/js/init.js"></script>
```

Với B, `init.js` chỉ gán `img.src = img.dataset.src` sau khi tải xong. Mẫu nào cung cấp URL sớm hơn cho browser? Điều gì xảy ra nếu script lỗi?

### Bài 2: Ảnh nền CSS

Một trang có `.hero { background-image: url("/images/cover.webp"); }` trong `/css/late.css`. Tệp CSS này chỉ được tải sau một số request khác. Hãy vẽ chuỗi phụ thuộc có thể khiến ảnh nền được phát hiện muộn. Nếu ảnh chứa thông tin quan trọng, nên cân nhắc phần tử HTML nào?

### Bài 3: Lazy loading trên ảnh chính

```html
<img src="/images/hero.webp"
     loading="lazy"
     fetchpriority="high"
     alt="Ảnh chính">
```

Ảnh xuất hiện ngay ở màn hình đầu. Giải thích vì sao `loading="lazy"` có thể gây bất lợi, và vì sao `fetchpriority="high"` không tự bảo đảm bỏ qua mọi cơ chế lazy.

### Bài 4: Tính bốn pha LCP

Một trang có các mốc:

- TTFB: **500 ms**.
- Request ảnh LCP bắt đầu ở **1.400 ms**.
- Request ảnh kết thúc ở **2.000 ms**.
- LCP tại **2.350 ms**.

Tính **resource load delay**, **resource load duration**, **element render delay** và tổng kiểm tra. Pha nào chiếm nhiều thời gian nhất sau TTFB?

### Bài 5: Giả thuyết phát hiện sớm hơn

Giữ nguyên ví dụ bài 4, giả định chỉ đổi request start ảnh từ 1.400 ms xuống **800 ms**, và giữ nguyên TTFB, thời gian tải ảnh, render delay. LCP **giả định** mới là bao nhiêu? Vì sao không nên cam kết số này khi deploy thật?

### Bài 6: Responsive preload

Ảnh dùng `picture` để chọn AVIF hoặc WebP, nhưng `head` luôn preload một tệp JPEG 1800px. Trên điện thoại, Network cho thấy cả JPEG 1800px và AVIF 640px đều được tải.

Nêu nguyên nhân có thể xảy ra, cách xác nhận URL ảnh thật qua DOM/Network, và một chiến lược sửa mà không làm tải thừa.

### Bài 7: Ưu tiên và preload

Một ảnh `img src` đã có ngay ở đầu `body` và request trong Network bắt đầu rất sớm, nhưng LCP vẫn muộn 800 ms sau khi ảnh tải xong.

Có nên thêm preload giống hệt một lần nữa không? Hãy nêu pha LCP đáng điều tra hơn và ba nguyên nhân có thể có.

### Bài 8: DevTools

Hãy mô tả các bước dùng Network và Performance để xác định:

1. Phần tử LCP thật.
2. URL ảnh được chọn.
3. Request được khởi tạo từ HTML, CSS hay JS.
4. Thời điểm request bắt đầu và kết thúc.
5. Thời điểm LCP.

Vì sao chỉ nhìn cột Duration trong Network là chưa đủ?

### Bài 9: Progressive enhancement

Trang trả về:

```html
<main id="app"></main>
<script type="module" src="/js/render-all.js"></script>
```

Hãy viết lại bằng HTML có **h1, đoạn mô tả, ảnh có `src`/`alt`/`width`/`height`, liên kết và form phản hồi native**. Script được phép bổ sung chức năng nào mà không xóa khả năng dùng trang khi JS lỗi?

### Bài 10: `currentSrc` và ảnh được chọn

Một `img` có `src="/images/hero-1200.jpg"` nhưng `srcset` đưa ra bản WebP theo kích thước, và browser chọn một URL khác trong mạng. Bạn nên đọc thuộc tính/property nào để biết URL ảnh thật đang sử dụng? Điều này ảnh hưởng việc tìm Resource Timing thế nào?

### Bài 11: Tối ưu ảnh nhưng không phá khả năng tiếp cận

Hãy giải thích vì sao việc thay một ảnh có thông tin bằng `background-image` chỉ vì nhìn đẹp có thể không phù hợp. Đề xuất markup với `img`, `alt`, kích thước, `figcaption` nếu cần và cách chọn loading/priority.

### Bài 12: Kế hoạch thử nghiệm có kiểm soát

Lập kế hoạch so sánh ba phiên bản:

- A: hero chỉ được tạo bằng JavaScript.
- B: hero có `img src` trực tiếp trong HTML.
- C: hero trong HTML, thêm `fetchpriority="high"`.

Hãy ghi rõ những điều kiện phải giữ cố định, số liệu cần lấy, cách ghi LCP element và cách tránh kết luận dựa trên một lượt thử đơn lẻ.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** A cung cấp URL ảnh ngay trong `src`, parser/preload scanner có thể phát hiện không cần script. B phải đợi module gán `src`; khi JS lỗi, ảnh có thể không được tải, dù `alt` vẫn là văn bản dự phòng theo điều kiện hiển thị.

**Bài 2:** HTML → phát hiện/tải `late.css` → parse/apply CSS → nhận `background-image` → request `cover.webp` → render. Nếu ảnh mang thông tin, nên xem xét `img` có `alt` và đặt nó trong HTML sẵn có.

**Bài 3:** `loading="lazy"` có thể trì hoãn request theo vị trí, không phù hợp với ảnh LCP đầu trang. Bỏ lazy hoặc khai báo eager khi cần rõ ý định; `fetchpriority` là hint ưu tiên, không thay logic phát hiện/tải lười.

**Bài 4:** Resource load delay = 1.400 − 500 = **900 ms**; duration = 2.000 − 1.400 = **600 ms**; render delay = 2.350 − 2.000 = **350 ms**. Tổng = 500 + 900 + 600 + 350 = **2.350 ms**. Trong ba pha sau TTFB, **resource load delay** lớn nhất.

**Bài 5:** LCP giả định = 500 + (800 − 500) + 600 + 350 = **1.750 ms**; giảm **600 ms**. Nhưng khi request thay đổi thời điểm, trình duyệt có thể đổi thứ tự mạng, cache, độ ưu tiên, render và LCP candidate. Cần đo lại trong điều kiện thực tế.

**Bài 6:** Preload tệp JPEG cố định không khớp ảnh AVIF mà `picture` chọn; có thể tải thừa. Xem `img.currentSrc` và Network. Có thể bỏ preload, hoặc thiết kế preload responsive/điều kiện phù hợp khi browser hỗ trợ rồi kiểm tra nhiều viewport.

**Bài 7:** Không cần thêm preload giống hệt nếu ảnh đã phát hiện và tải kịp. Nút thắt đáng điều tra là **element render delay**. Có thể do main thread bận, CSS/ẩn hiện hoặc giải mã/layout/animation.

**Bài 8:** Xác nhận LCP trong Performance trước; từ phần tử lấy URL, so với Network và Initiator; xem Waterfall/Timing của request; đối chiếu LCP marker. Cột Duration chỉ đo khoảng thời gian tài nguyên, không cho biết ảnh được phát hiện/kích hoạt request lúc nào hoặc vẽ ra lúc nào.

**Bài 9:** Ví dụ:

```html
<main>
  <h1>Bài học HTML</h1>
  <p>Tìm hiểu DOM và cách tải tài nguyên.</p>
  <img src="/images/hero.webp"
       alt="Minh họa cấu trúc tài liệu HTML"
       width="1200" height="675">
  <a href="/bai-hoc">Xem danh sách bài học</a>
  <form action="/gui-phan-hoi" method="post">
    <label for="phan-hoi">Phản hồi</label>
    <textarea id="phan-hoi" name="phan-hoi"></textarea>
    <button type="submit">Gửi phản hồi</button>
  </form>
</main>
<script type="module" src="/js/enhance.js"></script>
```

Script có thể bổ sung bộ đếm, bộ lọc hoặc xem trước. Việc gửi phản hồi cần endpoint thật; HTML vẫn đọc, nhập và tạo yêu cầu khi JS không chạy.

**Bài 10:** Đọc `img.currentSrc` để biết URL trình duyệt đã chọn, rồi tìm entry resource phù hợp bằng URL này. `img.src` có thể khác nguồn dùng sau lựa chọn responsive.

**Bài 11:** CSS background không cung cấp `alt` cho một ảnh mang thông tin. Nên dùng `img` đúng ngữ nghĩa, alt mô tả phù hợp, width/height, `figure/figcaption` khi cần. Ảnh LCP đầu trang không dùng lazy, chỉ dùng high priority nếu đã xác định và đo; ảnh phụ xa trang có thể lazy.

**Bài 12:** Cần giữ ảnh, máy chủ, viewport, DPR, mạng/CPU, cache và nội dung khác tương đồng. Đo nhiều lần bằng Network/Performance, ghi Initiator, request start/end, LCP time, LCP element và các pha; so phân bố chứ không chỉ một lần. Nếu LCP element chuyển từ ảnh sang văn bản, cần ghi nhận, không so sánh như thể phần tử không đổi.

</details>

## Tài liệu tham khảo

- [web.dev — Largest Contentful Paint (LCP)](https://web.dev/articles/lcp): định nghĩa, ngưỡng đánh giá và các yếu tố ảnh hưởng.
- [web.dev — Optimize LCP](https://web.dev/articles/optimize-lcp): các pha LCP và cách chọn hướng tối ưu.
- [web.dev — Optimize resource loading](https://web.dev/learn/performance/optimize-resource-loading): discovery, ưu tiên và tải tài nguyên.
- [web.dev — Responsive images](https://web.dev/learn/design/responsive-images): các nguồn ảnh responsive và lựa chọn ảnh phù hợp.
- [MDN — `<img>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): `src`, `srcset`, `sizes`, `loading`, `fetchpriority`, `width` và `height`.
- [MDN — `<picture>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/picture): lựa chọn nguồn theo `source` và ảnh dự phòng.
- [MDN — `rel="preload"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload): tải trước tài nguyên quan trọng.
- [MDN — HTMLImageElement.fetchPriority](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/fetchPriority): gợi ý ưu tiên ảnh.
- [MDN — HTMLImageElement.currentSrc](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/currentSrc): nguồn ảnh thực tế.
- [MDN — Largest Contentful Paint API](https://developer.mozilla.org/en-US/docs/Web/API/Largest_Contentful_Paint_API): quan sát các ứng viên LCP.
- [MDN — PerformanceResourceTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming): mốc thời gian request/response.
- [Chrome DevTools — Analyze runtime performance](https://developer.chrome.com/docs/devtools/performance/): Performance panel, timeline và kiểm tra thời điểm render.
- [Chrome DevTools — Network features reference](https://developer.chrome.com/docs/devtools/network/reference/): request, Initiator, priority, timing và waterfall.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): văn bản thay thế phù hợp ngữ cảnh.

## Ghi nhớ

- **Phát hiện URL ảnh sớm không giống tải xong hoặc vẽ xong sớm.** Hãy tách discovery, request start, response end và thời điểm LCP.
- **Ảnh LCP phải được xác định bằng đo**, không chỉ đoán đó là hero. Phần tử LCP có thể thay đổi theo viewport và quá trình tải.
- Với ảnh nội dung quan trọng, **khai báo `img src`/`srcset` trong HTML** giúp browser biết URL mà không đợi JavaScript tạo ảnh.
- Ảnh CSS background hoặc ảnh gán `src` bằng script muộn có thể tạo **resource load delay** lớn hơn; kiểm tra Initiator và waterfall để xác nhận.
- **Đừng dùng `loading="lazy"` trên ảnh quan trọng xuất hiện ngay đầu trang**; lazy phù hợp hơn cho ảnh ở dưới.
- `fetchpriority="high"` là **gợi ý ưu tiên**, không tự tạo URL hoặc giải quyết render delay; dùng có chọn lọc.
- `rel="preload" as="image"` có thể giúp phát hiện sớm hơn, nhưng **phải khớp nguồn được dùng** để tránh tải trùng hoặc cạnh tranh tài nguyên.
- Với `picture` và responsive images, quan sát **`currentSrc`**, `srcset`/`sizes` và request thật trước khi quyết định preload.
- Phân rã LCP thành **TTFB, resource load delay, resource load duration, element render delay** để tối ưu đúng điểm nghẽn.
- **Đo cả Network và Performance**, lặp lại trong điều kiện kiểm soát và đối chiếu dữ liệu thực địa; không lấy một lần thử làm cam kết chung.
- **HTML đúng ngữ nghĩa và dễ tiếp cận vẫn là nền tảng**: ảnh có alt, kích thước, liên kết và form native phải hữu ích ngay cả khi CSS hoặc JavaScript không tải.

Trong **WEB_HTML**, điều quan trọng không phải ép mọi ảnh được tải trước. Bạn cần tìm **ảnh nào thực sự là LCP**, hiểu **trình duyệt biết URL ảnh ấy lúc nào**, đo quãng đường từ request đến lúc được vẽ, rồi chọn giải pháp phù hợp cho đúng pha. Khi ảnh chính được khai báo rõ trong HTML, tài nguyên được ưu tiên có căn cứ và nội dung cơ bản không phụ thuộc script, trang vừa nhanh hơn trong những trường hợp đo được, vừa bền vững và dễ tiếp cận hơn khi mạng chậm hoặc gặp lỗi.
