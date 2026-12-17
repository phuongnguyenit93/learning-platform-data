# Lazy loading cho nội dung chưa cần ngay

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Giải thích **lazy loading** là gì, khi nào hoãn tải tài nguyên có lợi và khi nào hoãn tải có thể làm trải nghiệm tệ hơn.
2. Dùng `loading="lazy"` đúng mục đích cho ảnh `<img>` và khung nhúng `<iframe>`, đồng thời hiểu đây là **gợi ý cho trình duyệt**, không phải cam kết về một mốc tải chính xác.
3. Phân biệt ảnh/nội dung **cần ngay** với tài nguyên ở xa vùng nhìn thấy, kể cả trên thiết bị và kích thước màn hình khác nhau.
4. Giữ kích thước bố cục bằng `width`/`height` hoặc `aspect-ratio` để hạn chế **layout shift** khi ảnh hay iframe tải muộn.
5. Tránh áp dụng lazy loading tùy tiện cho ảnh quan trọng của màn hình đầu tiên và tài nguyên có thể quyết định **Largest Contentful Paint (LCP)**.
6. Phân biệt `loading` với `decoding`, `fetchpriority`, `srcset`/`sizes`, `preload` và việc trì hoãn dựng giao diện bằng CSS.
7. Dùng `IntersectionObserver` để tải **dữ liệu hoặc tiện ích bổ sung** khi gần vùng nhìn thấy mà vẫn có liên kết/chức năng dự phòng khi JavaScript lỗi.
8. Kiểm tra request, timing, kích thước truyền tải và trạng thái lỗi bằng DevTools để xác minh **hành vi thực tế** thay vì đoán theo thuộc tính HTML.
9. Xây dựng trang HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn có nội dung chính khi mạng chậm, script bị chặn hoặc ảnh/iframe không tải được.

Bài thuộc chương **Tải tài nguyên** trong module **WEB_HTML**. Mục tiêu chung của module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên. Lazy loading là một quyết định **ưu tiên tài nguyên**: tiết kiệm việc chưa cần làm để nội dung người dùng đang cần có cơ hội xuất hiện và hoạt động sớm hơn.

## 1. Vấn đề: trang dài có thể yêu cầu nhiều tài nguyên quá sớm

Một trang bài học có thể gồm:

- Tiêu đề và phần mở đầu ở ngay đầu trang.
- Một ảnh minh họa quan trọng gần đoạn mở đầu.
- Hàng chục ảnh ở những phần bên dưới.
- Một iframe video minh họa ở gần cuối bài.
- Một danh sách tài liệu tham khảo được lấy từ API khi người học cuộn tới.

Nếu trình duyệt cố tải tất cả ngay từ đầu, các request không cần ngay có thể **tranh băng thông, kết nối, thời gian phân tích và tài nguyên thiết bị** với nội dung đang được đọc.

~~~text
Một trang rất dài
┌────────────────────────────────────────────┐
│ Phần đầu trang: tiêu đề + đoạn mở đầu       │
│ Ảnh chính: người dùng có thể cần ngay       │  <- Vùng nhìn thấy đầu tiên
├────────────────────────────────────────────┤
│ Mục 2: ví dụ                               │
│                                            │
│ Mục 3: ảnh tham khảo                       │
│                                            │
│ Mục 4: ảnh minh họa khác                   │
│                                            │
│ Mục 5: iframe video                        │
│                                            │
│ Mục 6: danh sách bổ sung từ API            │
└────────────────────────────────────────────┘

Không phải mọi tài nguyên đều có cùng mức cấp thiết.
~~~

**Lazy loading (tải trì hoãn)** là kỹ thuật để **chưa tải hoặc chưa khởi tạo một tài nguyên/chức năng cho tới khi có nhu cầu đủ gần**. Trình duyệt hoặc ứng dụng sẽ quyết định khi nào bắt đầu công việc đó.

### Ba mục tiêu thường gặp

1. **Giảm dữ liệu ban đầu** được tải nếu người dùng không cuộn hết trang.
2. **Giảm cạnh tranh tài nguyên** trong giai đoạn render phần quan trọng.
3. **Trì hoãn chi phí xử lý** của những thành phần không cần thiết ngay lúc mở trang.

### Không phải cứ tải muộn là tốt

Nếu người dùng cuộn nhanh tới một ảnh mà ảnh vẫn chưa đến, họ sẽ phải nhìn placeholder hoặc khoảng trống. Nếu một ảnh quan trọng của màn hình đầu bị lazy, nội dung có thể xuất hiện **muộn hơn**. Vì vậy câu hỏi đúng không phải “Có bật lazy hết chưa?” mà là:

> Tài nguyên này **có cần ngay** cho mục tiêu hiện tại và vùng nhìn thấy ban đầu không?

## 2. Tách năm khái niệm: HTML, request, tải, giải mã và hiển thị

Một phần tử đã có trong DOM **không đồng nghĩa** mọi tài nguyên liên quan đã tải xong.

~~~html
<img
  src="/images/lesson-diagram.webp"
  alt="Sơ đồ các thành phần của tài liệu HTML"
  width="960"
  height="540"
  loading="lazy">
~~~

Với ví dụ trên:

1. **HTML parser** nhận diện thẻ `img` và các thuộc tính.
2. DOM có một `HTMLImageElement` tương ứng.
3. Trình duyệt quyết định **khi nào yêu cầu** ảnh theo quy tắc và heuristic tải tài nguyên.
4. Sau khi nhận đủ dữ liệu cần thiết, trình duyệt có thể **giải mã ảnh** để chuẩn bị hiển thị.
5. CSS/layout xác định kích thước và vị trí, rồi trình duyệt vẽ hình khi thích hợp.

Lazy loading chủ yếu ảnh hưởng **quyết định khởi động tải**; nó **không xóa thẻ khỏi DOM** và không phải là API để tự thay đổi cấu trúc HTML.

| Khái niệm | Câu hỏi | Điều lazy loading không tự bảo đảm |
| --- | --- | --- |
| HTML/DOM | Phần tử đã tồn tại chưa? | Không phải cứ `img` có mặt là byte ảnh đã đến. |
| Request | Browser đã bắt đầu yêu cầu tài nguyên chưa? | `loading="lazy"` không hứa “chỉ tải khi đúng một pixel đi vào viewport”. |
| Download | Byte đã truyền xong chưa? | Bắt đầu tải không có nghĩa đã tải thành công. |
| Decode | Ảnh có thể được giải mã/hiển thị chưa? | Tải xong không đồng nghĩa mọi công việc decode đã hoàn tất. |
| Render | Người dùng đã nhìn thấy nội dung chưa? | Có thể còn CSS ẩn, không đủ kích thước, hoặc ảnh lỗi. |

### “Lazy” không đồng nghĩa “không bao giờ tải”

Khi người dùng tiến gần tới vùng chứa ảnh hoặc iframe, trình duyệt có thể bắt đầu request **trước khi phần tử đi hẳn vào vùng nhìn thấy** để tránh nhấp nháy lúc cuộn.

Khoảng cách kích hoạt là **heuristic do trình duyệt chọn**, có thể phụ thuộc loại tài nguyên, điều kiện mạng, thiết bị và phiên bản. Không có một mốc pixel duy nhất có thể áp dụng cho mọi môi trường.

## 3. Native lazy loading cho ảnh: `loading="lazy"`

Mẫu đơn giản nhất:

~~~html
<figure>
  <img
    src="/images/html-elements.webp"
    alt="Sơ đồ nhóm phần tử tiêu đề, văn bản và liên kết"
    width="960"
    height="540"
    loading="lazy">
  <figcaption>
    Nhóm phần tử HTML có ngữ nghĩa được minh họa ở phần sau.
  </figcaption>
</figure>
~~~

### Các thuộc tính đảm nhiệm việc gì?

| Thuộc tính/phần tử | Mục đích |
| --- | --- |
| `src` | Địa chỉ ảnh có thể tải được. |
| `alt` | Văn bản thay thế diễn tả ý nghĩa hoặc chức năng của ảnh. |
| `width`, `height` | Kích thước nội tại/quan hệ tỷ lệ giúp trình duyệt dự trữ không gian. |
| `loading="lazy"` | Gợi ý trì hoãn tải nếu ảnh chưa cần ngay. |
| `<figure>` | Nhóm ảnh với nội dung minh họa theo ngữ cảnh. |
| `<figcaption>` | Chú thích nhìn thấy cho toàn bộ figure. |

**Điểm cần nhớ:** `loading="lazy"` không thay `src`, `alt` hoặc kích thước bố cục. Nếu `src` sai, thuộc tính lazy không thể giúp ảnh xuất hiện.

### Những giá trị thường gặp

~~~html
<!-- Ảnh ưu tiên nội dung đầu trang, không lazy -->
<img
  src="/images/cover.webp"
  alt="Minh họa mở đầu khóa HTML"
  width="1280"
  height="720"
  loading="eager">

<!-- Ảnh minh họa ở xa đầu trang -->
<img
  src="/images/detail.webp"
  alt="Chi tiết sơ đồ phân tích HTML"
  width="960"
  height="540"
  loading="lazy">
~~~

- `loading="lazy"`: browser **có thể** trì hoãn tải ảnh.
- `loading="eager"`: yêu cầu tải theo cơ chế không lazy do thuộc tính này; browser vẫn có quyền **lập lịch/prioritize request** theo các quy tắc khác.
- Không có thuộc tính `loading`: hành vi mặc định tương ứng với eager, nhưng đừng diễn giải thành bảo đảm request được gửi sớm nhất có thể.

### Vì sao vẫn giữ ảnh trong HTML?

Trình duyệt có đầy đủ `src` và `alt` ngay từ source. Nếu ứng dụng không dùng JavaScript để thay ảnh bằng `data-src`, trang còn khả năng hiển thị ảnh theo cơ chế của trình duyệt.

Đặc biệt, các trình duyệt có thể áp dụng **quy tắc khác khi scripting bị vô hiệu hóa** đối với native lazy loading; không được hứa rằng ảnh luôn chỉ tải gần viewport trong mọi trạng thái JavaScript. Nhưng cách viết `src` thật trong HTML **không tự làm mất nội dung** khi script ứng dụng không chạy.

## 4. Ảnh nào không nên lazy?

Không nên gắn lazy một cách cơ học cho tất cả thẻ `img`.

### 4.1. Ảnh xuất hiện trong màn hình đầu

~~~html
<header>
  <h1>Khóa học HTML cơ bản</h1>
  <img
    src="/images/html-cover.webp"
    alt="Một tài liệu HTML với các phần tử có ngữ nghĩa"
    width="1280"
    height="720">
</header>
~~~

Nếu ảnh nằm ngay trong vùng nhìn thấy khi mở trang, browser **cần** tải nó sớm. Gắn `loading="lazy"` có thể trì hoãn request hoặc làm xấu trải nghiệm trong điều kiện cụ thể.

### 4.2. Ảnh có khả năng quyết định LCP

**Largest Contentful Paint (LCP)** liên quan thời điểm phần tử nội dung lớn nhất phù hợp trong viewport được hiển thị. Một ảnh hero lớn hoặc poster ảnh chính có thể là ứng viên LCP.

Nếu làm lazy ảnh quan trọng như vậy, trình duyệt có thể chờ đến khi thuật toán phát hiện nó gần viewport, thay vì ưu tiên tải như tài nguyên nhìn thấy ngay.

Một lựa chọn có chủ đích:

~~~html
<img
  src="/images/hero-course.webp"
  alt="Minh họa tổng quan học HTML"
  width="1440"
  height="810"
  loading="eager"
  fetchpriority="high">
~~~

`fetchpriority="high"` là **gợi ý ưu tiên**, không phải mệnh lệnh bảo đảm LCP tốt. Chỉ cân nhắc mức ưu tiên cao cho tài nguyên thực sự quan trọng; không đặt `high` đồng loạt cho mọi ảnh. Không cần thêm preload cho mọi ảnh hero chỉ vì đã đặt eager.

### 4.3. Ảnh là nội dung người dùng đang cần để hoàn thành nhiệm vụ

Ví dụ một trang hướng dẫn sửa thiết bị: hình vị trí nút nguồn nằm **ngay cạnh bước 1**. Nếu bước đó xuất hiện trong viewport ban đầu, nên để ảnh tải bình thường để người dùng không phải chờ dữ liệu quan trọng.

### 4.4. Không lấy “vị trí trong HTML source” thay cho vị trí thực

Một ảnh đứng sau nhiều đoạn HTML **không luôn** nằm dưới màn hình đầu:

- Màn hình lớn có thể nhìn thấy nhiều nội dung cùng lúc.
- CSS responsive có thể đổi thứ tự bố cục.
- Font hoặc chữ người dùng phóng to có thể làm trang dài hơn.
- Dữ liệu được chèn động có thể đẩy ảnh xuống.

**Hãy kiểm tra trên kích thước viewport và thiết bị mục tiêu**, không gắn lazy chỉ dựa vào số thứ tự thẻ trong source.

## 5. Giữ kích thước trước khi ảnh tải: tránh layout shift

Lazy loading có thể tạo tình huống ảnh chỉ đến khi người dùng đã cuộn gần vùng của nó. Nếu vùng ảnh trước đó **không chiếm không gian**, khi ảnh xuất hiện trang có thể nhảy, đẩy đoạn văn hoặc nút bấm đi nơi khác.

Ví dụ dễ gặp:

~~~html
<!-- Thiếu kích thước, có nguy cơ gây chuyển dịch bố cục -->
<img
  src="/images/lesson-step.webp"
  alt="Sơ đồ bước phân tích HTML"
  loading="lazy">
~~~

Mẫu nên dùng:

~~~html
<img
  src="/images/lesson-step.webp"
  alt="Sơ đồ bước phân tích HTML"
  width="960"
  height="540"
  loading="lazy">
~~~

Với CSS responsive:

~~~css
img {
  max-width: 100%;
  height: auto;
}
~~~

Hai thuộc tính kích thước giúp trình duyệt có cơ sở xác định tỷ lệ khung ảnh trước khi dữ liệu ảnh đến. CSS cho phép ảnh co theo vùng chứa mà không kéo méo tỷ lệ.

### Khi thiết kế cần khung cắt cố định

~~~html
<img
  class="thumbnail"
  src="/images/thumbnail.webp"
  alt="Ảnh thu nhỏ bài học về biểu mẫu"
  width="640"
  height="360"
  loading="lazy">
~~~

~~~css
.thumbnail {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
}
~~~

`object-fit: cover` có thể **cắt bớt vùng ảnh** để lấp đầy khung. Nếu hình là sơ đồ hoặc chứa thông tin quan trọng ở rìa, cách cắt này có thể làm mất nội dung cần xem; khi đó ưu tiên `contain` hoặc không cắt.

### Kích thước phải phản ánh ảnh thật

Không đặt `width="960" height="540"` tùy ý nếu file thực có tỷ lệ 1:1 mà CSS khác lại khiến tỷ lệ bố cục sai. Giá trị minh họa trong bài chỉ hợp lý khi ảnh tương ứng có tỷ lệ đã mô tả.

### CLS và lazy loading

**Cumulative Layout Shift (CLS)** đo sự thay đổi bố cục không mong muốn theo quy tắc của chỉ số. Việc dự trữ kích thước cho ảnh, iframe và placeholder có thể giảm nguy cơ dịch chuyển khi tài nguyên đến muộn.

Nhưng không nên quy mọi layout shift cho ảnh lazy: font swap, quảng cáo, banner động hoặc nội dung mới được chèn phía trên cũng có thể gây thay đổi. Cần kiểm tra nguyên nhân thực tế trong công cụ đo.

## 6. Lazy loading kết hợp `srcset`, `sizes` và `<picture>`

Lazy loading quyết định **khi nào cần tải**. Responsive images giúp trình duyệt cân nhắc **tài nguyên ảnh nào phù hợp** với viewport, mật độ điểm ảnh và bố cục.

### 6.1. Một ảnh có các kích thước khác nhau

~~~html
<img
  src="/images/dom-800.webp"
  srcset="
    /images/dom-480.webp 480w,
    /images/dom-800.webp 800w,
    /images/dom-1280.webp 1280w"
  sizes="(max-width: 640px) 100vw, 800px"
  width="1280"
  height="720"
  alt="Sơ đồ cây DOM của một trang HTML"
  loading="lazy">
~~~

Trong ví dụ:

- `srcset` liệt kê những **ứng viên ảnh** và chiều rộng nội tại tương ứng (đơn vị `w`).
- `sizes` gợi ý chiều rộng vùng ảnh trong bố cục ở các điều kiện viewport.
- Trình duyệt lựa chọn ứng viên phù hợp theo điều kiện thực tế; không bảo đảm luôn chọn tệp nhỏ nhất.
- `loading="lazy"` vẫn nói về **thời điểm tải**, không quyết định riêng việc chọn ảnh.
- `width`/`height` mô tả tỷ lệ ảnh để tránh nhảy bố cục.

Các đường dẫn chỉ là ví dụ. Khi triển khai, mỗi file ứng viên phải tồn tại, thể hiện đúng cùng nội dung/tỷ lệ như mong đợi và descriptor kích thước phải đúng thực tế.

### 6.2. Dùng `<picture>` khi cần art direction

~~~html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="/images/diagram-portrait.webp">
  <img
    src="/images/diagram-landscape.webp"
    alt="Sơ đồ các bước tạo DOM từ tài liệu HTML"
    width="960"
    height="540"
    loading="lazy">
</picture>
~~~

`<source>` cung cấp ứng viên theo điều kiện; **`loading="lazy"` được đặt trên `<img>`**, không phải tự gắn lên `<source>`. Nếu các biến thể có **tỷ lệ ảnh khác nhau**, phải bảo đảm kích thước và CSS ở từng breakpoint được tổ chức để tránh layout shift và không làm nội dung thiết yếu bị cắt.

### Phân biệt ba quyết định

~~~text
Tài nguyên nào?         src / srcset / source / sizes
Khi nào nên tải?        loading="lazy" hoặc "eager"
Cần giữ kích thước gì?  width + height / CSS aspect-ratio
~~~

Đây là ba câu hỏi riêng, dù thường cần trả lời cùng lúc.

## 7. Native lazy loading cho iframe

Một trang bài học có thể nhúng bản trình diễn hoặc video ở đoạn cuối:

~~~html
<section aria-labelledby="demo-title">
  <h2 id="demo-title">Video mô phỏng trình duyệt tạo DOM</h2>
  <p>
    Phần mô phỏng chỉ là tài liệu bổ sung sau phần giải thích chính.
  </p>

  <iframe
    src="https://example.org/embeds/dom-demo"
    title="Trình diễn cách HTML được chuyển thành DOM"
    width="560"
    height="315"
    loading="lazy"></iframe>

  <p>
    <a href="https://example.org/watch/dom-demo">
      Mở tài liệu trình diễn trong trang riêng
    </a>
  </p>
</section>
~~~

Ví dụ sử dụng miền **minh họa** `example.org`; phải thay bằng URL thực sự có nội dung nhúng và trang thay thế tương ứng.

### Vì sao iframe cần cân nhắc lazy?

Một iframe có thể tạo **một ngữ cảnh duyệt riêng**, tải HTML, CSS, JavaScript, hình ảnh và các tài nguyên liên quan từ tài liệu nhúng. Nếu khung nằm rất xa vùng người dùng đang đọc, tải ngay có thể tạo chi phí không cần thiết.

`loading="lazy"` trên iframe gợi ý **trì hoãn tải khung** cho đến thời điểm browser cho là hợp lý.

### Những thứ cần có dù iframe lazy

| Thành phần | Tại sao cần? |
| --- | --- |
| `title` rõ nghĩa | Đặt tên cho iframe để công nghệ hỗ trợ phân biệt mục đích khung. |
| `width`/`height` hoặc khung có tỷ lệ ổn định | Dự trữ không gian để hạn chế layout shift. |
| Đoạn văn giải thích | Người đọc hiểu khung chứa gì trước khi khung đến. |
| Liên kết trang thay thế | Có đường tiếp tục nếu iframe tải lỗi, bị chặn hoặc người dùng muốn mở riêng. |
| Xem xét quyền nhúng | Chính sách CSP, `X-Frame-Options`, `sandbox`, `allow` và yêu cầu riêng của dịch vụ có thể ảnh hưởng khung. |

### Không nên coi iframe là nội dung duy nhất

Nếu bài học chỉ nằm trong iframe, khi khung không tải, trang có thể mất toàn bộ nội dung. Với những thông tin thiết yếu, đưa phần giải thích chính bằng HTML bên ngoài và dùng iframe để **minh họa hoặc tăng cường** khi phù hợp.

### Trường hợp iframe cần tải ngay

Nếu iframe là biểu mẫu tương tác **ngay trong vùng đầu trang**, việc lazy có thể làm người dùng phải chờ trước khi thao tác. Hãy quyết định theo mức độ quan trọng và cách dùng thực tế, không chỉ theo loại thẻ.

## 8. Phân biệt `loading` với các tối ưu khác

Những thuộc tính sau thường xuất hiện cạnh nhau nhưng **không đồng nghĩa**:

| Cơ chế | Dùng cho | Thực chất làm gì? | Không đồng nghĩa |
| --- | --- | --- | --- |
| `loading="lazy"` | `img`, `iframe` | Gợi ý trì hoãn tải tài nguyên chưa cần ngay. | Không tự giải mã ảnh nhanh hơn. |
| `loading="eager"` | `img`, `iframe` | Dùng hành vi tải không lazy theo thuộc tính. | Không đảm bảo được ưu tiên cao nhất. |
| `decoding="async"` | `img` | Gợi ý cách lập lịch giải mã ảnh. | **Không** quyết định bắt đầu tải sớm hay muộn. |
| `fetchpriority="high/low/auto"` | Một số tài nguyên được hỗ trợ | Gợi ý **độ ưu tiên tương đối** khi tải. | Không phải cơ chế hoãn request cho tới lúc cuộn. |
| `srcset`/`sizes` | Ảnh đáp ứng | Cho browser chọn ứng viên theo điều kiện. | Không hẹn giờ bắt đầu tải. |
| `<link rel="preload">` | Tài nguyên cần sớm | Gợi ý tải tài nguyên sớm. | Có thể **đi ngược mục tiêu lazy** nếu preload ảnh dưới màn hình. |
| `<link rel="preconnect">` | Kết nối đến nguồn | Gợi ý thiết lập kết nối sớm. | Không tự tải nội dung iframe/ảnh cần dùng. |
| `content-visibility: auto` | Render CSS của vùng nội dung | Có thể hoãn một số công việc rendering của vùng chưa liên quan tới viewport. | Không tự có nghĩa là byte ảnh/API không được tải. |
| `<video preload="none">` | Video native | Gợi ý không tải sẵn dữ liệu media. | **Không** phải `loading="lazy"` cho video. |

### Ví dụ gợi ý giải mã khác gợi ý tải

~~~html
<img
  src="/images/secondary.webp"
  alt="Một minh họa bổ sung cho bài học"
  width="900"
  height="600"
  loading="lazy"
  decoding="async">
~~~

`loading` giúp browser cân nhắc thời điểm tải, `decoding` giúp browser cân nhắc cách giải mã. Browser có quyền điều phối, nên không thể suy từ hai thuộc tính này một mốc chắc chắn ảnh sẽ xuất hiện.

### Ưu tiên thấp không phải lazy

~~~html
<img
  src="/images/secondary.webp"
  alt="Ảnh bổ sung"
  width="900"
  height="600"
  fetchpriority="low">
~~~

`fetchpriority="low"` có thể khiến request bị ưu tiên thấp hơn những tài nguyên khác nhưng không hứa chờ đến lúc ảnh gần viewport. Nếu yêu cầu là **trì hoãn ảnh dưới màn hình**, `loading="lazy"` là cơ chế trực tiếp hơn.

### Đừng preload ảnh chỉ để sau này lazy

~~~html
<!-- Tư duy mâu thuẫn nếu ảnh này thực sự chưa cần ngay -->
<link rel="preload" as="image" href="/images/far-below.webp">
<img
  src="/images/far-below.webp"
  alt="Minh họa ở cuối bài"
  width="960"
  height="540"
  loading="lazy">
~~~

Preload gợi ý tải ảnh **sớm**, trong khi lazy muốn trì hoãn. Hai khai báo có thể gây tải không cần thiết. Chỉ preload tài nguyên khi đã có lý do cụ thể và kiểm chứng bằng đo đạc.

### Không gắn `loading="lazy"` lên mọi loại thẻ

Thuộc tính lazy loading native đang bàn ở đây áp dụng trực tiếp cho **`<img>` và `<iframe>`** theo mô hình HTML. Đừng mặc định `<video loading="lazy">`, `<script loading="lazy">` hoặc `<link loading="lazy">` có ý nghĩa tương đương.

Đối với video, `preload`, `poster`, khả năng phát và tải dữ liệu media có quy tắc riêng; đối với script có `async`/`defer`/module; đối với CSS có các cơ chế tải và xử lý stylesheet riêng.

## 9. Lazy loading cho dữ liệu hoặc tính năng riêng bằng `IntersectionObserver`

`loading="lazy"` không phải công cụ để trì hoãn mọi loại công việc. Nếu một trang muốn **chỉ lấy dữ liệu API của một danh sách bổ sung khi người dùng cuộn gần đó**, JavaScript có thể dùng `IntersectionObserver`.

### IntersectionObserver quan sát điều gì?

API này cung cấp các thông báo khi một phần tử mục tiêu **giao với viewport hoặc một vùng gốc được quan sát**, dựa trên ngưỡng và lề bạn cấu hình.

Ví dụ:

~~~js
const section = document.getElementById("extra-content");

const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    if (entry.isIntersecting) {
      console.log("Vùng phụ đang tới gần vùng quan sát.");
      observer.unobserve(entry.target);
    }
  }
}, {
  root: null,
  rootMargin: "300px 0px",
  threshold: 0
});

observer.observe(section);
~~~

Giải thích:

- `root: null`: quan sát giao với viewport của tài liệu theo mô hình API.
- `rootMargin: "300px 0px"`: mở rộng vùng quan sát theo chiều dọc để có thể kích hoạt **trước khi** phần tử thực sự đi vào viewport.
- `threshold: 0`: quan tâm tới trạng thái giao qua ngưỡng thấp.
- `entry.isIntersecting`: kiểm tra trạng thái giao, không mặc định callback nào cũng có nghĩa cần tải.
- `observer.unobserve(...)`: ngừng theo dõi mục tiêu đã xử lý, tránh kích hoạt lặp lại không cần thiết.

**Root margin là lựa chọn của ứng dụng**, không phải con số chuẩn áp dụng cho mọi trang. Cần cân nhắc tốc độ cuộn, kích thước nội dung, độ trễ mạng và tác động tới dữ liệu sử dụng. `rootMargin` quá lớn có thể khiến việc “lazy” gần giống tải ngay.

### Không nhầm quan sát với yêu cầu mạng

`IntersectionObserver` **không tự gọi `fetch()` hoặc `import()`**. Nó chỉ báo điều kiện giao; ứng dụng quyết định có cần thực hiện công việc không, xử lý lỗi ra sao và có cần fallback không.

### Khác với nghe sự kiện scroll thủ công

Không cần liên tục đọc `getBoundingClientRect()` trong mỗi `scroll` event chỉ để biết một vùng đang đến gần:

~~~js
// Không phải lựa chọn mặc định tốt cho nhiều mục tiêu:
window.addEventListener("scroll", () => {
  const rect = document.getElementById("extra-content")
    .getBoundingClientRect();
  // Ứng dụng tự tính toán trong rất nhiều lần scroll.
});
~~~

`IntersectionObserver` cung cấp mô hình thông báo giao phù hợp hơn với nhiều ca quan sát. Tuy nhiên, callback cũng không phải đồng hồ chính xác đến từng frame, và API không tự bảo đảm toàn bộ công việc đã hoàn tất trước khi người dùng cuộn đến.

## 10. Progressive enhancement cho danh sách bài học bổ sung

Giả sử trang có danh sách tài liệu đọc thêm, chỉ cần khi người học gần đến cuối bài. **Thông tin chính phải có sẵn**, còn danh sách mở rộng có thể tải theo nhu cầu.

### 10.1. HTML gốc có đường đi dự phòng

~~~html
<section id="extra-content" aria-labelledby="extra-title">
  <h2 id="extra-title">Các bài đọc thêm</h2>
  <p>
    Bài viết chính đã có đầy đủ ở phía trên.
    Danh sách liên quan có thể tải khi bạn đến gần phần này.
  </p>
  <ul id="extra-list"></ul>
  <p id="extra-status" role="status">
    Bạn cũng có thể mở danh mục bài học để tìm tài liệu liên quan.
  </p>
  <p>
    <a href="/lessons">Xem tất cả bài học</a>
  </p>
  <button type="button" id="extra-button" hidden>
    Tải danh sách bổ sung
  </button>
</section>
~~~

Nếu JavaScript **không chạy**:

- Tiêu đề và lời giải thích vẫn có mặt.
- Người học có liên kết thật `<a href="/lessons">` để mở danh mục.
- Nút chỉ dành cho JS đang `hidden` nên **không trở thành một điều khiển không hoạt động**.
- Không có vòng chờ “Đang tải…” vô hạn.

Nếu JavaScript hoạt động, ứng dụng **hiện nút tải** để người dùng có phương án chủ động nếu cần.

### 10.2. JavaScript khởi tạo một lần, có trạng thái lỗi

~~~js
(function () {
  function setupExtraContent() {
    const section = document.getElementById("extra-content");
    const list = document.getElementById("extra-list");
    const status = document.getElementById("extra-status");
    const button = document.getElementById("extra-button");

    if (!section || !list || !status || !button) return;

    button.hidden = false;
    let running = false;
    let completed = false;

    async function loadExtra() {
      if (running || completed) return;
      running = true;
      button.disabled = true;
      status.textContent = "Đang tải danh sách bổ sung…";

      try {
        const response = await fetch("/api/related-lessons", {
          headers: { Accept: "application/json" }
        });

        if (!response.ok) {
          throw new Error("HTTP " + response.status);
        }

        const data = await response.json();
        if (!Array.isArray(data.items)) {
          throw new Error("Định dạng dữ liệu không hợp lệ.");
        }

        const fragment = document.createDocumentFragment();
        let count = 0;

        for (const item of data.items) {
          if (!item || typeof item.title !== "string" ||
              typeof item.url !== "string") {
            continue;
          }

          // Bản demo chỉ chấp nhận liên kết cùng nguồn HTTP(S).
          let url;
          try {
            url = new URL(item.url, document.baseURI);
          } catch {
            continue;
          }
          if (url.origin !== location.origin ||
              !["http:", "https:"].includes(url.protocol)) {
            continue;
          }

          const li = document.createElement("li");
          const link = document.createElement("a");
          link.href = url.href;
          link.textContent = item.title;
          li.append(link);
          fragment.append(li);
          count += 1;
        }

        list.replaceChildren(fragment);
        status.textContent = count > 0
          ? "Đã tải " + count + " bài đọc thêm."
          : "Hiện chưa có bài đọc thêm phù hợp.";

        completed = true;
        button.hidden = true;
      } catch (error) {
        console.error("Không tải được tài liệu đọc thêm:", error);
        status.textContent =
          "Chưa tải được danh sách bổ sung. Bạn có thể thử lại " +
          "hoặc dùng liên kết xem tất cả bài học.";
        button.disabled = false;
      } finally {
        running = false;
      }
    }

    button.addEventListener("click", loadExtra);

    if ("IntersectionObserver" in window) {
      const observer = new IntersectionObserver((entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          observer.disconnect();
          loadExtra();
        }
      }, {
        rootMargin: "300px 0px",
        threshold: 0
      });

      observer.observe(section);
    }
    // Không có IntersectionObserver: vẫn có nút tải chủ động.
  }

  if (document.readyState === "loading") {
    document.addEventListener(
      "DOMContentLoaded",
      setupExtraContent,
      { once: true }
    );
  } else {
    setupExtraContent();
  }
})();
~~~

### Những điểm chính của ví dụ

1. **Không chạy `fetch()` ngay khi script được đánh giá**; chỉ chạy khi observer báo mục tiêu gần vùng cần xem hoặc khi người dùng bấm nút.
2. `running` ngăn các yêu cầu trùng khi observer và thao tác nút xuất hiện gần nhau.
3. `completed` ngăn tải lại vô ý sau khi thành công.
4. Nút bị vô hiệu hóa **trong lúc có request**, sau lỗi được mở lại để người dùng chủ động thử lần nữa.
5. Có đường điều hướng HTML `/lessons`, hoạt động cả khi script hoặc API không sẵn sàng.
6. Dữ liệu trả về được đưa vào DOM bằng `createElement` và `textContent`, **không nối dữ liệu API vào `innerHTML`**.
7. Ví dụ giới hạn URL tới cùng origin và giao thức HTTP(S) để không tự tạo liên kết tùy ý từ dữ liệu API. Ứng dụng thật cần chính sách URL phù hợp nghiệp vụ.
8. Nếu browser không hỗ trợ `IntersectionObserver`, người dùng có **nút tải thủ công** khi JS hoạt động, thay vì một vùng vĩnh viễn không thể tải.

### Giả định của API minh họa

Endpoint `/api/related-lessons` cần tồn tại và trả dữ liệu có cấu trúc tương tự:

~~~json
{
  "items": [
    {
      "title": "Cách trình duyệt xây DOM",
      "url": "/lessons/dom"
    },
    {
      "title": "Tối ưu hình ảnh trong HTML",
      "url": "/lessons/images"
    }
  ]
}
~~~

**Đây chỉ là một API mẫu.** Nếu backend không có endpoint, yêu cầu sẽ thất bại và trang hiển thị trạng thái lỗi như đã thiết kế. Không tuyên bố rằng bài học này đã tạo ra backend hoặc dữ liệu thật.

### Phân biệt lazy loading với phân trang

Lazy loading quyết định **khi nào cần yêu cầu** một nhóm dữ liệu. Phân trang (pagination) quyết định **bao nhiêu dữ liệu** trả về và cách điều hướng giữa các nhóm. Một ứng dụng có thể kết hợp hai kỹ thuật, nhưng:

- Một API trả toàn bộ 20.000 bản ghi trong một request không trở thành nhẹ chỉ vì request được hoãn.
- Tự thêm mục vào cuối danh sách khi cuộn (“infinite scroll”) phải có phương án tìm/điều hướng, trạng thái tải và khả năng truy cập bằng bàn phím.
- Với nội dung thiết yếu hoặc cần địa chỉ truy cập ổn định, phân trang bằng liên kết thật thường là fallback mạnh hơn chỉ dựa vào cuộn và JavaScript.

## 11. Tải tiện ích bổ sung khi cần bằng dynamic `import()`

Ngoài dữ liệu, ứng dụng có thể trì hoãn **mã JavaScript của một tính năng phụ**.

Giả sử trang có phần xem thử mã nguồn ở cuối:

~~~html
<section id="code-preview" aria-labelledby="preview-title">
  <h2 id="preview-title">Xem thử ví dụ tương tác</h2>
  <p>
    Bài học vẫn đọc được khi tiện ích xem thử chưa tải.
  </p>
  <a href="/examples/dom">Mở trang ví dụ đầy đủ</a>
</section>
~~~

Nếu có module tiện ích `/js/code-preview.js` với hàm `mountPreview()` được export, ứng dụng có thể:

~~~js
const region = document.getElementById("code-preview");

if (region && "IntersectionObserver" in window) {
  const observer = new IntersectionObserver(async (entries) => {
    if (!entries.some((entry) => entry.isIntersecting)) return;
    observer.disconnect();

    try {
      const module = await import("/js/code-preview.js");
      module.mountPreview(region);
    } catch (error) {
      console.error("Không tải được tiện ích xem thử:", error);
      // Link mở trang ví dụ vẫn có trong HTML.
    }
  }, { rootMargin: "250px 0px" });

  observer.observe(region);
}
~~~

Ở đây:

- `IntersectionObserver` chọn **thời điểm** nên yêu cầu tiện ích.
- `import()` tải/đánh giá **module phụ thuộc** theo cơ chế ES modules.
- `mountPreview()` là **hàm do ứng dụng phải cài đặt**, không có sẵn trong HTML.
- Liên kết gốc vẫn cho người dùng một cách xem ví dụ nếu module tải lỗi.

Nếu tiện ích rất quan trọng hoặc người dùng muốn kích hoạt bằng nút, cần có **điều khiển tải thủ công** và cơ chế khởi tạo phù hợp, thay vì chỉ phụ thuộc việc cuộn đến gần.

### Không lẫn lazy loading với script async

~~~html
<script src="/js/optional-tool.js" async></script>
~~~

`async` cho phép tải và thực thi script theo mô hình bất đồng bộ của nó, nhưng **vẫn bắt đầu yêu cầu tài nguyên script khi trình duyệt phát hiện thẻ**, không có nghĩa “đợi người dùng cuộn đến cuối trang rồi mới tải”.

Dynamic `import()` chỉ được gọi khi cần là một cách khác để trì hoãn **việc khởi động tải mã**. Khi dùng nó phải quản lý lỗi, tương thích browser và ngữ nghĩa nội dung dự phòng.

## 12. `<template>`, `<details>` và `content-visibility` không giống tải lazy qua mạng

Một số kỹ thuật hoãn hiển thị hoặc dựng nội dung dễ bị gọi nhầm là “lazy loading” theo cùng một nghĩa.

### 12.1. `<template>` chứa DOM inert

~~~html
<template id="extra-card-template">
  <article>
    <h3>Bài đọc thêm</h3>
    <p>Thông tin chỉ được đưa vào trang khi mã sử dụng template.</p>
  </article>
</template>
~~~

Nội dung trong `template.content` **không tự hiển thị như nội dung thường**. Chỉ đặt thông tin quan trọng vào template rồi chờ JavaScript clone có thể làm nó **biến mất khi script lỗi**.

Mục đích của template là lưu cấu trúc có thể tái sử dụng; nó không tự bảo đảm những tài nguyên bên ngoài chỉ được tải khi người dùng cuộn tới.

### 12.2. `<details>` thu gọn nội dung nhưng không hứa hoãn mọi request

~~~html
<details>
  <summary>Xem thêm hình minh họa</summary>
  <img
    src="/images/extra-diagram.webp"
    alt="Sơ đồ bổ sung về tạo DOM"
    width="960"
    height="540"
    loading="lazy">
</details>
~~~

`<details>` cho người dùng **mở/thu gọn nội dung native**. Không được mặc định rằng chỉ cần đặt ảnh trong một details đang đóng thì mọi request của ảnh đều bị hoãn theo ý định. Nếu muốn gợi ý trì hoãn ảnh, đặt `loading="lazy"` trên `img` và kiểm tra Network.

### 12.3. CSS `content-visibility: auto`

~~~html
<section class="long-section">
  <h2>Ví dụ ở cuối bài</h2>
  <p>Nội dung vẫn nằm trong HTML và DOM.</p>
</section>
~~~

~~~css
.long-section {
  content-visibility: auto;
  contain-intrinsic-size: auto 600px;
}
~~~

Khi browser hỗ trợ, `content-visibility: auto` có thể **bỏ qua một phần công việc rendering** cho nội dung chưa liên quan tới vùng hiển thị, giúp giảm chi phí của trang dài. `contain-intrinsic-size` giúp cung cấp kích thước thay thế nhằm giảm thay đổi bố cục.

Nhưng:

- Đây **không phải** thuộc tính `loading="lazy"`.
- Nội dung vẫn hiện diện trong DOM.
- Không được suy rằng mọi `img`, script hay request API bên trong **đều chưa tải**.
- Cần kiểm tra việc tìm kiếm nội dung, focus, accessibility và tương tác trong môi trường mục tiêu.
- Giá trị kích thước dự phòng chỉ là minh họa, phải điều chỉnh theo bố cục thật.

### 12.4. `hidden` chỉ ẩn, không phải công cụ hẹn giờ request

~~~html
<section hidden>
  <img src="/images/optional.webp" alt="Minh họa tùy chọn">
</section>
~~~

Không nên dùng `hidden` làm “cam kết” rằng browser chưa bao giờ tải `optional.webp`. Nếu việc tránh request là yêu cầu quan trọng, hãy chọn cơ chế tải có kiểm soát, đo hành vi thực tế, và không xóa lối truy cập của người dùng khi JS không chạy.

## 13. Trợ năng: nội dung lazy phải vẫn tìm và dùng được

Lazy loading là quyết định **khi nào yêu cầu tài nguyên**, không phải quyền bỏ qua chất lượng HTML.

### 13.1. Ảnh vẫn cần `alt` đúng

~~~html
<img
  src="/images/form-labels.webp"
  alt="Sơ đồ label nối tới ô email bằng for và id trùng nhau"
  width="1024"
  height="640"
  loading="lazy">
~~~

Văn bản `alt` cần diễn tả **nội dung quan trọng** của hình. Nếu hình chỉ trang trí, dùng `alt=""` khi phù hợp, không để trống vô ý vì “ảnh tải muộn”.

Nếu ảnh không tải được, văn bản thay thế và nội dung giải thích xung quanh có thể giúp người dùng hiểu thông tin, nhưng **không phải mọi sơ đồ phức tạp đều có thể được mô tả đầy đủ bằng một câu alt ngắn**.

### 13.2. Iframe cần tên nhận biết và đường thay thế

~~~html
<iframe
  src="https://example.org/embed/example"
  title="Ví dụ thực hành nhập liệu HTML"
  width="640"
  height="360"
  loading="lazy"></iframe>

<p>
  <a href="https://example.org/example">
    Mở ví dụ nhập liệu trong trang riêng
  </a>
</p>
~~~

Không đặt một tiêu đề mơ hồ như `title="iframe"`. Link bên ngoài giúp người dùng có cách truy cập nội dung khi khung không hiển thị hoặc bị chính sách nhúng từ chối.

### 13.3. Đừng lazy nội dung cần để hiểu tác vụ đầu tiên

Đối với một form:

~~~html
<form action="/register" method="post">
  <label for="email">Địa chỉ email</label>
  <p id="help">Nhập email để nhận tài liệu hướng dẫn.</p>
  <input
    id="email"
    name="email"
    type="email"
    aria-describedby="help"
    required>
  <button type="submit">Đăng ký</button>
</form>
~~~

Không nên chờ JavaScript hay IntersectionObserver mới tạo **label** hoặc nút submit cho form quan trọng đang hiển thị. Hãy giữ cấu trúc và cách dùng HTML native ngay từ đầu; có thể lazy **ảnh minh họa phụ** ở đoạn sau.

### 13.4. Người dùng có thể không cuộn như bạn dự đoán

Các cách truy cập không chỉ gồm kéo thanh cuộn bằng chuột:

- Dùng bàn phím Tab tới liên kết/nút.
- Dùng trình đọc màn hình chuyển theo heading hoặc landmark.
- Tìm kiếm trong trang.
- Mở URL có fragment, ví dụ `#example-10`.
- Phóng to trang hoặc thay đổi cỡ chữ.
- Dùng công nghệ hỗ trợ hoặc chức năng tự cuộn của trình duyệt.

Nếu JavaScript chỉ kích hoạt tải khi nhận **một sự kiện scroll cụ thể**, có thể bỏ sót các cách điều hướng này. `IntersectionObserver` hoặc native lazy loading thường phù hợp hơn để phản ứng theo vị trí, nhưng nội dung chính vẫn nên có sẵn và có phương án truy cập khi API không chạy.

### 13.5. Trạng thái tải phải có nghĩa

Trong ví dụ nội dung phụ:

~~~html
<p id="extra-status" role="status">
  Bạn có thể xem danh mục bài học bằng liên kết bên dưới.
</p>
~~~

Khi bắt đầu yêu cầu, ứng dụng có thể đổi thành **“Đang tải…”**; khi thất bại, đổi thành **“Không tải được; thử lại hoặc mở danh mục”**. Hãy cân nhắc vùng live polite cho thông báo ngắn, tránh làm trình đọc màn hình phải đọc lại toàn bộ danh sách dài khi cập nhật.

### 13.6. Giữ vị trí và trạng thái focus

Nếu nội dung được chèn động **phía trên** điều khiển người dùng đang tương tác, bố cục có thể nhảy. Nếu code thay toàn bộ vùng đang chứa phần tử được focus, focus có thể bị mất. Hạn chế chèn nội dung làm dịch chuyển trang bất ngờ, dự trữ không gian hợp lý và kiểm tra với bàn phím.

## 14. Chi phí, quyền riêng tư và tính đúng đắn của “tải khi cần”

### 14.1. Hoãn request không bảo đảm giảm dữ liệu cho mọi lượt xem

Nếu người dùng luôn cuộn hết bài, các ảnh lazy cuối cùng vẫn có thể được tải. Lợi ích lớn hơn thường xuất hiện khi nhiều người **không đến phần nội dung phụ** hoặc cần ưu tiên tài nguyên khác ở giai đoạn đầu.

Đừng đánh giá “tốt” chỉ bằng tổng số thẻ có `loading="lazy"`; hãy đo dữ liệu truyền, thời điểm xuất hiện nội dung quan trọng, độ trễ khi cuộn, lỗi tải và trải nghiệm thực.

### 14.2. Trì hoãn iframe bên thứ ba không thay thế cơ chế đồng ý

Một iframe bên thứ ba có thể gửi request hoặc chia sẻ thông tin môi trường khi được tải. `loading="lazy"` **chỉ liên quan thời điểm tải**, không phải bảo đảm về quyền riêng tư, sự đồng ý hay chính sách cookie.

Nếu yêu cầu sản phẩm là **chỉ liên hệ với nhà cung cấp sau khi người dùng chủ động chọn mở**, cần thiết kế một placeholder có nút/liên kết rõ ràng và chỉ gán `src` theo hành động được phép. Một phương án như vậy cần xử lý riêng trường hợp JavaScript không chạy, và không được gắn mặc định `src` nếu mục tiêu là chưa gửi request.

### 14.3. Tối ưu không được che lỗi nguồn

Ảnh trả 404 hoặc bị chặn bởi chính sách mạng không thể được sửa bằng cách tăng `rootMargin`. API trả dữ liệu sai hoặc thiếu quyền không thể được sửa bằng cách thêm `loading="lazy"`. Hãy phân biệt:

- **Vấn đề thời điểm:** tài nguyên đến quá sớm hoặc quá muộn.
- **Vấn đề dữ liệu:** URL sai, response sai, thiếu phân quyền hoặc nội dung hỏng.
- **Vấn đề trình bày:** kích thước không được dự trữ, font lỗi, alt thiếu.
- **Vấn đề chức năng:** nút chỉ hoạt động khi script đến được.

### 14.4. Server cần hỗ trợ fallback và URL thật

Với trang bài học có nội dung chính sẵn trong HTML:

~~~html
<main>
  <h1>Học HTML: Tải tài nguyên</h1>
  <p>Giải thích cách browser ưu tiên nội dung đang được đọc.</p>
  <a href="/lessons/resource-loading">Đọc bài chi tiết</a>
</main>
~~~

Nếu link đích không tồn tại trên server, người dùng vẫn thất bại khi điều hướng. **HTML có ngữ nghĩa không tự tạo endpoint**, cũng như lazy loading không tự bảo đảm nguồn ảnh/iframe/API hoạt động.

## 15. Ví dụ HTML hoàn chỉnh: ưu tiên nội dung đầu trang, lazy tài nguyên phía sau

Trang thực hành dưới đây **không cần JavaScript** để cung cấp tiêu đề, đoạn văn, hình ảnh, liên kết hoặc phần mở rộng native. Ảnh đầu bài được tải theo cơ chế eager; ảnh minh họa ở các phần sau và iframe dùng `loading="lazy"`.

Lưu file với mã hóa **UTF-8**, ví dụ `lazy-loading-demo.html`:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta
    name="description"
    content="Thực hành lazy loading ảnh và iframe trong HTML.">
  <title>Lazy loading cho bài học HTML</title>
  <style>
    body {
      max-width: 54rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    nav a {
      margin-inline-end: 1rem;
    }

    section {
      margin-block: 2rem;
    }

    img {
      display: block;
      max-width: 100%;
      height: auto;
    }

    figure {
      margin: 1.5rem 0;
    }

    figcaption {
      margin-top: 0.5rem;
    }

    iframe {
      display: block;
      max-width: 100%;
      width: 640px;
      aspect-ratio: 16 / 9;
      height: auto;
      border: 1px solid #888;
    }

    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a href="#main-content">Bỏ qua điều hướng</a>

  <header>
    <p><strong>Thư viện WEB_HTML</strong></p>
  </header>

  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/lessons">Danh sách bài học</a>
  </nav>

  <main id="main-content">
    <h1>Lazy loading cho tài nguyên chưa cần ngay</h1>
    <p>
      Tài nguyên nằm xa vùng nhìn thấy có thể được tải muộn.
      Nội dung quan trọng vẫn cần được ưu tiên.
    </p>

    <figure>
      <img
        src="/images/html-overview.webp"
        alt="Sơ đồ tổng quan cấu trúc một tài liệu HTML"
        width="1200"
        height="675"
        loading="eager">
      <figcaption>
        Ảnh giới thiệu quan trọng ở đầu bài: không đặt lazy.
      </figcaption>
    </figure>

    <section aria-labelledby="intro-title">
      <h2 id="intro-title">Vì sao cần lựa chọn thời điểm tải?</h2>
      <p>
        Nếu trang dài yêu cầu nhiều tài nguyên cùng lúc,
        các tệp chưa cần ngay có thể cạnh tranh với nội dung đầu trang.
      </p>
      <p>
        Lazy loading có thể giảm tải ban đầu, nhưng phải kiểm tra
        độ trễ khi người dùng cuộn đến phần nội dung tương ứng.
      </p>
    </section>

    <section aria-labelledby="diagram-title">
      <h2 id="diagram-title">Sơ đồ minh họa bổ sung</h2>
      <p>
        Hình ảnh phía dưới không phải điều kiện để hiểu đoạn mở đầu.
      </p>

      <figure>
        <img
          src="/images/lazy-timeline.webp"
          alt="Sơ đồ request ảnh bắt đầu khi vùng ảnh tiến gần viewport"
          width="960"
          height="540"
          loading="lazy"
          decoding="async">
        <figcaption>
          Ảnh phụ được gợi ý tải trì hoãn.
        </figcaption>
      </figure>

      <p>
        Thuộc tính width và height giúp trình duyệt dự trữ
        tỷ lệ khung hình trong lúc chờ tài nguyên.
      </p>
    </section>

    <section aria-labelledby="responsive-title">
      <h2 id="responsive-title">Ảnh đáp ứng cho nội dung phía sau</h2>
      <p>
        Nhiều kích thước ảnh giúp trình duyệt chọn nguồn
        thích hợp; loading vẫn quyết định cơ chế tải.
      </p>

      <figure>
        <img
          src="/images/html-layout-800.webp"
          srcset="
            /images/html-layout-480.webp 480w,
            /images/html-layout-800.webp 800w,
            /images/html-layout-1280.webp 1280w"
          sizes="(max-width: 640px) 100vw, 800px"
          width="1280"
          height="720"
          loading="lazy"
          alt="Sơ đồ các khu vực header, nav, main và footer">
        <figcaption>
          Ảnh có nhiều ứng viên kích thước và được lazy.
        </figcaption>
      </figure>
    </section>

    <section aria-labelledby="embed-title">
      <h2 id="embed-title">Mô phỏng bổ sung trong iframe</h2>
      <p>
        Phần mô phỏng chỉ là tài nguyên tham khảo.
        Bạn vẫn có thể đọc bài nếu iframe chưa tải.
      </p>

      <iframe
        src="https://example.org/embed/html-dom"
        title="Mô phỏng cách trình duyệt tạo DOM từ HTML"
        width="640"
        height="360"
        loading="lazy"></iframe>

      <p>
        <a href="https://example.org/examples/html-dom">
          Mở mô phỏng HTML và DOM trong trang riêng
        </a>
      </p>
    </section>

    <section aria-labelledby="extra-title">
      <h2 id="extra-title">Ghi nhớ và bài tập</h2>
      <details>
        <summary>Vì sao không lazy ảnh đầu bài?</summary>
        <p>
          Ảnh đầu bài có thể nằm trong viewport ban đầu và ảnh hưởng
          LCP. Hãy ưu tiên nó theo nhu cầu thực tế.
        </p>
      </details>

      <p>
        <a href="/lessons/resource-loading">
          Mở bài học về cách tải tài nguyên
        </a>
      </p>
    </section>
  </main>

  <footer>
    <p>Nội dung minh họa cách ưu tiên tài nguyên trong HTML.</p>
  </footer>
</body>
</html>
~~~

### Những gì cần quan sát

1. **Ảnh đầu bài** không có `loading="lazy"`. Việc đặt `loading="eager"` giúp thể hiện chủ đích; nó vẫn chịu sự điều phối request của browser.
2. Hai ảnh **phía sau** có `loading="lazy"`; khoảng cách kích hoạt thực tế do trình duyệt lựa chọn.
3. `width`/`height` cung cấp tỷ lệ nhằm hạn chế chuyển dịch bố cục lúc ảnh xuất hiện.
4. Ảnh responsive có `srcset`/`sizes` để browser lựa chọn một trong các nguồn phù hợp.
5. Iframe có `title` và **liên kết thay thế** mở ngoài khung.
6. Nội dung chính viết bằng HTML có ngữ nghĩa, với heading, đoạn văn, `figure`, `figcaption`, liên kết và `details`.
7. Nếu tắt JavaScript, không có tính năng nội dung nào phụ thuộc JS để hiện ra. Một số browser có thể xử lý thời điểm tải lazy khác khi scripting bị tắt.
8. Nếu tắt CSS, HTML vẫn có cấu trúc đọc được; kích thước và cách trình bày có thể thay đổi theo style mặc định.

### Điều kiện để chạy thật

- Các đường dẫn `/images/...` là **tên file minh họa**; phải được tạo/cung cấp bằng các file ảnh thực, đúng kích thước/tỷ lệ, nếu muốn xem ảnh và đo request.
- Các đường dẫn `/lessons/...` cần trỏ tới trang thật trên web server.
- Miền `example.org` chỉ minh họa cho iframe; thay bằng dịch vụ cho phép nhúng và URL mở riêng có thật.
- Nếu mở HTML bằng `file://`, các URL tuyệt đối dạng `/images/...` không tự trỏ tới ảnh trong dự án. Hãy dùng HTTP server hoặc đổi URL trong **bản thực hành riêng** cho phù hợp.
- Không có backend hoặc thư viện bổ sung được tạo bởi đoạn HTML này.

### Kiểm thử bằng tình huống giả lập

| Lần thử | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| 1 | Mở trang ở đầu | Tiêu đề, mô tả và ảnh chính được ưu tiên phù hợp. |
| 2 | Không cuộn tới cuối | Một số ảnh/iframe phía xa **có thể** chưa được tải, tùy heuristics browser. |
| 3 | Cuộn dần đến sơ đồ | Request ảnh phụ được gửi khi browser nhận thấy cần thiết. |
| 4 | Cuộn tới iframe | Khung nhúng có cơ hội bắt đầu tải; nếu bị chặn vẫn còn link ngoài. |
| 5 | Chặn ảnh phụ | Văn bản alt/chú thích và nội dung xung quanh vẫn truyền tải ngữ cảnh. |
| 6 | Tắt JavaScript | Nội dung HTML gốc vẫn có, cơ chế native lazy có thể thay đổi. |
| 7 | Tắt CSS | Cấu trúc heading, danh sách, liên kết và details vẫn có ý nghĩa. |
| 8 | Mô phỏng màn hình nhỏ | Ảnh responsive chọn ứng viên phù hợp; không tạo layout shift lớn ngoài dự tính. |

## 16. Kiểm tra bằng DevTools: lazy có thực sự hoạt động?

### 16.1. Quan sát Network và waterfall

1. Mở DevTools → **Network** trước khi reload.
2. Chọn chế độ thử tải mới (ví dụ tắt cache khi DevTools đang mở) để kết quả không bị che bởi cache đã có.
3. Reload trang khi ở đầu tài liệu và **chưa cuộn**.
4. Quan sát những request đến ảnh đầu bài, ảnh dưới màn hình và iframe.
5. Cuộn từng phần, xem request mới xuất hiện vào lúc nào.
6. Giả lập mạng chậm, reload, kiểm tra ảnh phụ có xuất hiện quá muộn sau khi vào viewport không.
7. Thử kích thước viewport lớn/nhỏ và so sánh.

Không phải môi trường nào cũng có cùng khoảng cách kích hoạt. Nếu một ảnh lazy được yêu cầu ngay khi trang mở, có thể do nó nằm **đủ gần viewport** theo heuristic của browser; **đó chưa tự động là lỗi**.

### 16.2. Đừng chỉ nhìn thuộc tính `loading="lazy"` rồi kết luận

Trong Console:

~~~js
const images = [...document.querySelectorAll("img")];

console.table(images.map((image) => ({
  src: image.getAttribute("src"),
  loading: image.loading,
  complete: image.complete,
  naturalWidth: image.naturalWidth,
  selectedUrl: image.currentSrc
})));
~~~

Giải thích:

- `image.loading`: thuộc tính cấu hình hiện tại của ảnh, **không phải thời điểm request đã bắt đầu**.
- `image.complete`: trạng thái hoàn tất của ảnh theo API; cần lưu ý **nó có thể là `true` ngay cả khi ảnh thất bại hoặc chưa có nguồn hợp lệ**.
- `image.naturalWidth`: chiều rộng nội tại của ảnh khi đã có dữ liệu ảnh hợp lệ; `0` có thể gợi ý ảnh chưa có dữ liệu hoặc lỗi.
- `image.currentSrc`: URL ứng viên ảnh hiện tại đã được browser chọn (quan trọng với `srcset`).

**Không dùng `complete === true` đơn lẻ để khẳng định ảnh tải thành công.** Kết hợp kiểm tra `naturalWidth`, tình trạng request trong Network và hiển thị thực tế.

### 16.3. Xem các phần tử có cấu hình lazy

~~~js
const lazyImages = document.querySelectorAll('img[loading="lazy"]');
const lazyFrames = document.querySelectorAll('iframe[loading="lazy"]');

console.log("Số img khai báo lazy:", lazyImages.length);
console.log("Số iframe khai báo lazy:", lazyFrames.length);
~~~

Đây chỉ là **đếm cấu hình HTML**, không phải kết luận browser đã trì hoãn đúng từng request. Một ảnh có thuộc tính lazy nhưng đủ gần viewport vẫn có thể được tải ngay.

### 16.4. Kiểm tra Layout Shifts và LCP

Trong DevTools **Performance** hoặc công cụ hiệu năng tương ứng:

1. Ghi lại quá trình tải trang ở điều kiện mạng/CPU thử nghiệm.
2. Quan sát phần tử nào đóng góp tới **Largest Contentful Paint**, thay vì tự đoán tất cả ảnh hero đều là LCP.
3. Xem có layout shift khi ảnh hoặc iframe tải hay không.
4. So sánh phiên bản có và không có kích thước dự trữ phù hợp.
5. Nếu ảnh đầu bài là LCP candidate, thử **không dùng lazy** và đo tác động.
6. Không chỉ so sánh một lần chạy: cache, network, thiết bị và nội dung thay đổi có thể làm kết quả lệch.

`loading="lazy"` có thể giảm tài nguyên tải sớm nhưng đồng thời tăng độ trễ xuất hiện của ảnh khi cuộn. Kết luận nên dựa vào **cả tốc độ đầu trang lẫn trải nghiệm khi đến vùng lazy**.

### 16.5. Kiểm tra request của iframe

- Xác nhận URL khung được gửi khi browser quyết định tải.
- Kiểm tra response có bị chặn bởi `X-Frame-Options` hoặc CSP `frame-ancestors` không.
- Thử dùng liên kết mở ngoài để chắc chắn người dùng có đường thay thế.
- Kiểm tra tên iframe trong Accessibility Tree.
- Không coi sự kiện `load` của iframe là chứng cứ nội dung bên trong luôn có chức năng hoàn chỉnh hoặc đáp ứng mọi yêu cầu nghiệp vụ.

### 16.6. Kiểm tra IntersectionObserver

Với ví dụ phần 10:

1. Mở trang khi chưa cuộn tới phần danh sách bổ sung.
2. Xem Network: có request `/api/related-lessons` quá sớm không?
3. Cuộn tới gần phần danh sách, kiểm tra request có bắt đầu.
4. Thử trả lỗi HTTP hoặc chặn API: trạng thái lỗi có hiển thị và nút **Thử lại/Tải** có còn dùng được không?
5. Bấm nút khi request đang chạy: có tạo **nhiều request trùng** không?
6. Tắt JavaScript: có còn link `/lessons` và lời giải thích không?
7. Dùng Tab, chuyển focus và thử zoom: nội dung không nên chỉ kích hoạt khi có `scroll` event từ chuột.

### 16.7. Dùng Performance API với giới hạn rõ ràng

Trong Console:

~~~js
const resourceEntries = performance.getEntriesByType("resource");

console.table(resourceEntries
  .filter((entry) => /\.(webp|png|jpe?g)(\?|$)/i.test(entry.name))
  .map((entry) => ({
    name: entry.name,
    startTime: Math.round(entry.startTime),
    duration: Math.round(entry.duration)
  })));
~~~

Các số đo là **thông tin quan sát thêm**, không phải chuẩn chứng minh chính xác toàn bộ quá trình lazy loading. Danh sách resource entries có giới hạn bộ đệm; thông tin tài nguyên khác origin có thể bị hạn chế; cache hoặc cơ chế tải có thể ảnh hưởng số liệu. Network và Performance của DevTools vẫn cần được dùng để đối chiếu.

## 17. Ma trận chọn chiến lược theo loại nội dung

| Nội dung/tài nguyên | Có nên lazy? | Lý do và điều kiện |
| --- | --- | --- |
| Logo ở đầu trang | Thường **không** | Có mặt ngay; ưu tiên hiển thị ổn định. |
| Ảnh hero lớn trong màn hình đầu | Thường **không** | Có thể liên quan LCP, cần đo trước khi quyết định. |
| Ảnh minh họa ở đoạn rất xa | Thường **có** | Cơ hội tiết kiệm request khi không cuộn tới. |
| Ảnh trong danh sách dài | **Cân nhắc có** | Kiểm tra ngưỡng browser và kích thước dự trữ. |
| Hình biểu đồ thiết yếu của bước đầu tiên | Thường **không** | Người học cần xem để hoàn thành tác vụ ngay. |
| Iframe video ở cuối bài | Thường **có** | Khung có thể kéo theo nhiều request. |
| Iframe chứa tương tác chính ở đầu trang | Thường **không**, cần cân nhắc | Người dùng sẽ cần thao tác sớm; cần link/fallback. |
| Danh sách tài liệu phụ từ API | **Có thể** | Dùng IO hoặc kích hoạt theo người dùng, có link dự phòng. |
| Nội dung bài học chính bằng chữ | **Không nên phụ thuộc tải JS để có** | Ưu tiên HTML ngay từ response đầu tiên. |
| Script chẩn đoán không bắt buộc | **Có thể trì hoãn theo nhu cầu** | Dùng dynamic import/điều kiện phù hợp; `async` không tự là on-scroll lazy. |
| Video native dưới bài | **Cân nhắc `preload` phù hợp** | Đây là cơ chế media riêng, không mặc định là `loading="lazy"`. |
| CSS quan trọng để trang đọc/dùng được | Thường **không trì hoãn tùy tiện** | Thiếu style quan trọng có thể gây nhấp nháy và đổi bố cục. |

Không dùng bảng như quy tắc tuyệt đối. Cần xét **ý nghĩa nội dung, thiết bị, viewport, hành vi người dùng, network, tài nguyên bên ngoài và số đo thật**.

## 18. Lỗi thường gặp khi áp dụng lazy loading

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gắn `loading="lazy"` cho mọi ảnh | Ảnh đầu trang quan trọng có thể đến muộn. | Chọn theo vùng nhìn thấy và vai trò nội dung; đo LCP. |
| Lazy ảnh hero rồi đặt `fetchpriority="high"` để “bù” | Hai ý định tối ưu mâu thuẫn, không chắc cải thiện. | Nếu cần ngay, cân nhắc bỏ lazy và ưu tiên có chủ đích. |
| Cho rằng lazy nghĩa là request chỉ bắt đầu khi ảnh hiện đúng một pixel | Heuristic browser có thể tải trước. | Quan sát Network và điều kiện viewport cụ thể. |
| Coi `loading="eager"` là luôn được ưu tiên cao nhất | Browser còn lập lịch theo nhiều tín hiệu khác. | Phân biệt eagerness với fetch priority. |
| Không đặt `width`/`height` cho ảnh phía sau | Ảnh đến muộn có thể gây layout shift. | Dự trữ đúng tỷ lệ trước tải. |
| Đặt kích thước sai tỷ lệ ảnh | Có thể méo hình hoặc nhảy bố cục. | Dùng tỷ lệ nội tại đúng và CSS responsive. |
| Dùng `object-fit: cover` để cắt sơ đồ nhiều thông tin | Mất chữ hoặc chi tiết quan trọng ở rìa. | Dùng ảnh/khung không cắt nội dung thiết yếu. |
| Bỏ `alt` vì “ảnh chỉ là lazy” | Khi ảnh lỗi hoặc không nhìn được, mất mô tả. | Viết alt theo mục đích; `alt=""` cho ảnh thuần trang trí. |
| Dùng `loading="lazy"` nhưng `src` sai | Ảnh vẫn lỗi khi đến lúc tải. | Xác minh URL và response thực. |
| Đặt lazy trên `<source>` thay `<img>` | Không thực hiện ý định tải lazy của ảnh. | Đặt `loading` ở `<img>` trong picture. |
| Chỉ dùng `srcset` rồi nghĩ đã có lazy loading | Responsive selection không quyết định lúc bắt đầu tải. | Thêm `loading="lazy"` nếu ảnh thực sự chưa cần. |
| Coi `decoding="async"` là trì hoãn download | Đây là gợi ý giải mã, không phải thời điểm request. | Phân biệt decode và load. |
| Coi `fetchpriority="low"` là lazy loading | Ưu tiên thấp không phải chờ gần viewport. | Dùng `loading` khi muốn browser cân nhắc trì hoãn. |
| Preload mọi ảnh dưới màn hình | Tạo request sớm, triệt tiêu mục tiêu giảm tải. | Chỉ preload tài nguyên quan trọng đã đo được lợi ích. |
| Dùng `<iframe loading="lazy">` nhưng không có `title` | Công nghệ hỗ trợ khó xác định mục đích khung. | Thêm title rõ nghĩa và nội dung giải thích. |
| Chỉ chứa bài học thiết yếu trong iframe xa đầu trang | Khung chậm/lỗi khiến người học thiếu thông tin. | Đưa nội dung cốt lõi ra HTML, iframe là tăng cường. |
| Coi lazy iframe là đủ cho yêu cầu consent/privacy | Request bên thứ ba vẫn có thể xảy ra khi khung tải. | Xây quy trình đồng ý/kích hoạt riêng khi cần. |
| Đặt `loading="lazy"` cho video/script và mong hành vi như img | Không phải cùng cơ chế native. | Dùng media preload, async/defer/module hoặc import đúng mục đích. |
| Đưa toàn bộ nội dung chính vào `<template>` và chỉ clone bằng JS | Không có JS, nội dung không xuất hiện. | HTML-first, dùng template cho phần tăng cường. |
| Nghĩ `<details>` đóng luôn trì hoãn request ảnh bên trong | Thu gọn hiển thị không phải cam kết network. | Kiểm tra tải thực, dùng lazy trên img khi phù hợp. |
| Dùng `hidden` thay lazy loading | Ẩn phần tử không đồng nghĩa trì hoãn mạng. | Chọn cơ chế điều khiển tải thật. |
| Gọi API từ callback IntersectionObserver nhiều lần | Request trùng hoặc chèn nội dung lặp. | Ghi nhận trạng thái và `unobserve/disconnect`. |
| Gắn observer cho một vùng không có kích thước/bố cục hợp lý | Trải nghiệm tải/cuộn có thể khó dự đoán. | Dự trữ không gian và kiểm tra điều kiện giao. |
| Chỉ tải khi sự kiện `scroll` của chuột xảy ra | Bỏ sót keyboard, tìm kiếm, fragment, công nghệ hỗ trợ. | Dùng native lazy/observer và đường truy cập dự phòng. |
| Không xử lý API 404/timeout | Spinner có thể chạy mãi. | Có trạng thái lỗi, nút thử lại hoặc link dự phòng. |
| Dùng `innerHTML` với dữ liệu API không tin cậy | Có nguy cơ chèn markup/XSS. | Tạo node và gán `textContent`; kiểm tra URL. |
| Không có đường đi nếu script không chạy | Tính năng phụ trở thành ngõ cụt. | Giữ liên kết native tới tài liệu tương ứng. |
| Cho rằng `img.complete === true` là thành công | Có trường hợp ảnh lỗi vẫn complete. | Kết hợp `naturalWidth` và Network. |
| Thử một kích thước màn hình rồi kết luận đủ | Viewport khác làm tài nguyên trở nên cần sớm hoặc muộn. | Kiểm tra nhiều kích thước và điều kiện mạng. |
| Đếm thẻ lazy rồi gọi đó là tối ưu hiệu năng | Cấu hình không chứng minh đã giảm request hay tăng trải nghiệm. | Đo network, LCP, CLS và độ trễ khi cuộn. |

## 19. Bài tập thực hành

### Bài 1: Phân loại ảnh nên lazy

Một trang có bốn ảnh:

1. Logo ngay trên thanh điều hướng.
2. Ảnh lớn bên cạnh tiêu đề chính trong màn hình đầu.
3. Một ảnh hướng dẫn ở đoạn thứ bảy của bài viết dài.
4. Một ảnh minh họa ở cuối phần hỏi đáp.

**Yêu cầu:** Chọn ảnh nào thường nên dùng `loading="lazy"`, ảnh nào nên cân nhắc tải bình thường. Nêu ít nhất hai điều kiện có thể khiến lựa chọn thay đổi.

### Bài 2: Viết HTML ảnh lazy đúng ngữ nghĩa

Một sơ đồ ở cuối bài có file `/images/form-flow.webp`, kích thước thật **960 × 540**, mô tả “Sơ đồ người dùng nhập dữ liệu, kiểm tra và gửi biểu mẫu”.

**Yêu cầu:** Viết `<figure>` với `<img>` có `src`, `alt`, `width`, `height`, `loading` và chú thích rõ nghĩa. Giải thích vì sao không nên bỏ hai thuộc tính kích thước.

### Bài 3: Sửa ảnh hero bị lazy

~~~html
<img
  src="/images/hero.webp"
  alt="Trang khóa học HTML"
  width="1440"
  height="810"
  loading="lazy"
  fetchpriority="high">
~~~

Giả sử ảnh này chắc chắn ở ngay vùng nhìn thấy ban đầu và là một ứng viên LCP đáng kể.

**Yêu cầu:** Đề xuất thay đổi hợp lý, chỉ ra vì sao `fetchpriority="high"` không phải lý do để giữ lazy và mô tả cách kiểm chứng cải thiện.

### Bài 4: Phân biệt các tín hiệu tải

Giải thích mỗi thuộc tính sau ảnh hưởng chủ yếu tới điều gì:

~~~html
<img
  src="/images/chart.webp"
  srcset="/images/chart-480.webp 480w, /images/chart-960.webp 960w"
  sizes="(max-width: 600px) 100vw, 600px"
  width="960"
  height="540"
  loading="lazy"
  decoding="async"
  fetchpriority="low"
  alt="Biểu đồ số lượt tải tài nguyên">
~~~

**Yêu cầu:** Phân biệt **chọn ảnh**, **thời điểm tải**, **ưu tiên request**, **giải mã** và **dự trữ không gian**.

### Bài 5: Lazy iframe với fallback

Một bài học có video bổ sung tại `https://example.org/embed/tutorial` và trang xem ngoài `https://example.org/watch/tutorial`, khung mong muốn 640 × 360.

**Yêu cầu:** Viết đoạn HTML có h2, p giới thiệu, iframe có title/width/height/loading và liên kết mở riêng. Nếu URL nhúng bị CSP hoặc X-Frame-Options chặn, người học có thể làm gì?

### Bài 6: Chiến lược cho video

Một đồng nghiệp viết:

~~~html
<video src="/media/lesson.mp4" loading="lazy" controls></video>
~~~

**Yêu cầu:** Giải thích vì sao không nên coi `loading="lazy"` là cơ chế lazy video native tương đương `img`. Đề xuất một thuộc tính thuộc nhóm media nếu muốn gợi ý giảm tải dữ liệu ban đầu và nêu giới hạn của gợi ý đó.

### Bài 7: Nội dung phía sau nhưng cần JS

Một trang có:

~~~html
<section id="related"></section>
<script src="/js/load-related.js"></script>
~~~

Script lấy tất cả bài liên quan từ API rồi dựng mọi nội dung. Khi JS bị chặn, không còn thông tin hay liên kết ở phần này.

**Yêu cầu:** Thiết kế lại HTML ban đầu có heading, lời giải thích, liên kết native tới danh mục, và một vùng mà JavaScript có thể tăng cường về sau.

### Bài 8: Observer chạy lặp

~~~js
const observer = new IntersectionObserver((entries) => {
  for (const entry of entries) {
    if (entry.isIntersecting) {
      fetch("/api/related-lessons");
    }
  }
});
observer.observe(document.getElementById("related"));
~~~

**Yêu cầu:** Chỉ ra hai vấn đề chính về số request và trạng thái hiển thị. Nêu một cách ngăn kích hoạt trùng và một cách xử lý lỗi cho người dùng.

### Bài 9: Native lazy và JavaScript tắt

~~~html
<img
  src="/images/end-of-article.webp"
  alt="Sơ đồ tổng kết bài học"
  width="960"
  height="540"
  loading="lazy">
~~~

**Yêu cầu:** Khi tắt JavaScript, có đúng là trình duyệt chắc chắn không yêu cầu ảnh cho tới khi người dùng cuộn đúng vào vùng ảnh không? Vì sao việc giữ `src` thật hữu ích hơn chỉ dùng `data-src` rồi chờ JavaScript?

### Bài 10: Tránh layout shift

Cho:

~~~html
<img src="/images/diagram.webp" alt="Sơ đồ cấu trúc HTML"
     loading="lazy">
~~~

Ảnh thực có kích thước **1200 × 800**.

**Yêu cầu:** Bổ sung thuộc tính kích thước và CSS responsive. Nếu hình chứa chữ quan trọng sát mép, có nên mặc định dùng `object-fit: cover` để cắt không?

### Bài 11: Đọc kết quả Network

Khi mở một trang, DevTools ghi nhận ảnh có `loading="lazy"` đã được request trước khi người dùng cuộn. Ảnh nằm gần phía dưới viewport ban đầu, nhưng chưa xuất hiện trên màn hình.

**Yêu cầu:** Điều này có đủ chứng minh browser bỏ qua lazy loading không? Nêu ba yếu tố cần kiểm tra trước khi kết luận.

### Bài 12: Mâu thuẫn giữa preload và lazy

~~~html
<link rel="preload" as="image" href="/images/far-diagram.webp">
<img
  src="/images/far-diagram.webp"
  alt="Sơ đồ ở cuối bài"
  width="960"
  height="540"
  loading="lazy">
~~~

**Yêu cầu:** Giải thích tại sao hai ý định có thể mâu thuẫn và đề xuất cách sửa nếu sơ đồ thực sự chỉ cần ở cuối trang.

### Bài 13: Giữ chức năng khi dữ liệu động lỗi

Danh sách đọc thêm được lấy từ `/api/related-lessons`, nhưng API có thể trả HTTP 503 hoặc dữ liệu không đúng định dạng.

**Yêu cầu:** Mô tả cách:

- Không báo thành công khi request thất bại.
- Thông báo lỗi ngắn, dễ hiểu.
- Có phương án thử lại khi JS còn hoạt động.
- Giữ một đường xem danh mục bài học không phụ thuộc API mới tải.

### Bài 14: Quyền riêng tư của iframe

Sản phẩm yêu cầu **không liên hệ nhà cung cấp video bên thứ ba trước khi người dùng bấm đồng ý**.

**Yêu cầu:** Chỉ thêm `loading="lazy"` vào iframe có `src` bên thứ ba đã đủ chưa? Hãy mô tả mẫu click-to-load có placeholder và lựa chọn khi JS không hoạt động.

### Bài 15: Chọn cách tải tiện ích

Một thư viện mã nguồn dùng để tô màu cú pháp chỉ cần khi người dùng mở panel ví dụ nâng cao ở cuối trang.

**Yêu cầu:** So sánh:

1. `<script src="/js/highlighter.js" async>` ở đầu head.
2. Gọi `import("/js/highlighter.js")` khi đến gần panel hoặc khi người dùng chủ động mở.

Cách nào trì hoãn **việc bắt đầu request** rõ ràng hơn? Làm sao giữ được nội dung mã dạng `<pre><code>` khi module không tải?

### Bài 16: Kiểm thử tổng hợp

**Yêu cầu:** Lập ma trận ít nhất tám tình huống cho trang có ảnh hero, ảnh lazy, iframe lazy và một vùng API đọc thêm: viewport lớn/nhỏ, mạng chậm, ảnh 404, iframe bị chặn, JavaScript tắt, CSS tắt, API lỗi và cuộn nhanh. Nêu tiêu chí thành công của **nội dung cốt lõi**.

## 20. Tự đối chiếu bài tập

**Bài 1:** Logo/ảnh hero ở đầu thường **không lazy**. Ảnh đoạn thứ bảy và cuối bài thường là ứng viên lazy. Nhưng nếu CSS đưa ảnh thứ bảy lên đầu hoặc viewport đủ lớn để thấy nó ngay, cần xem lại. Nếu hero không nằm trong màn hình đầu trên một biến thể bố cục, cũng phải đo điều kiện thực tế thay vì suy từ tên “hero”.

**Bài 2 – một phương án:**

~~~html
<figure>
  <img
    src="/images/form-flow.webp"
    alt="Sơ đồ người dùng nhập dữ liệu, kiểm tra và gửi biểu mẫu"
    width="960"
    height="540"
    loading="lazy">
  <figcaption>
    Quy trình nhập, kiểm tra và gửi biểu mẫu HTML.
  </figcaption>
</figure>
~~~

Kích thước giúp browser dự trữ tỷ lệ khung khi ảnh chưa tải, giảm nguy cơ nội dung bên dưới bị đẩy đi sau khi nhận ảnh.

**Bài 3:** Khi ảnh chắc chắn cần ngay và có thể là LCP, hãy **bỏ `loading="lazy"`** hoặc đổi thành `loading="eager"`. Có thể cân nhắc giữ `fetchpriority="high"` nếu chỉ định ưu tiên thực sự có lợi. Đo LCP và waterfall bằng DevTools trên những lần thử có kiểm soát; không coi `high` là cam kết sửa mọi tác động của lazy.

~~~html
<img
  src="/images/hero.webp"
  alt="Trang khóa học HTML"
  width="1440"
  height="810"
  loading="eager"
  fetchpriority="high">
~~~

**Bài 4:** `srcset`/`sizes` giúp browser **chọn ảnh thích hợp**; `loading` nói về **cơ chế thời điểm tải**; `fetchpriority` gợi ý **độ ưu tiên tải**; `decoding` gợi ý **cách giải mã ảnh**; `width`/`height` giúp **dự trữ tỷ lệ bố cục**; `alt` cung cấp văn bản thay thế. Không thuộc tính nào hoàn toàn thay thế các thuộc tính còn lại.

**Bài 5 – một phương án:**

~~~html
<section aria-labelledby="video-heading">
  <h2 id="video-heading">Video hướng dẫn bổ sung</h2>
  <p>Đây là phần minh họa không bắt buộc của bài học.</p>
  <iframe
    src="https://example.org/embed/tutorial"
    title="Video hướng dẫn sử dụng HTML"
    width="640"
    height="360"
    loading="lazy"></iframe>
  <p>
    <a href="https://example.org/watch/tutorial">
      Mở video trong trang riêng
    </a>
  </p>
</section>
~~~

Nếu bị chặn nhúng, người dùng có link mở trang riêng. URL trên chỉ để minh họa, phải thay bằng URL thực.

**Bài 6:** Không coi `loading="lazy"` trên video là cơ chế HTML tương đương native `img loading=lazy`. Với media:

~~~html
<video controls preload="none" width="640" height="360">
  <source src="/media/lesson.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ phát video này.
</video>
~~~

`preload="none"` là **gợi ý** về việc không tải trước dữ liệu video; trình duyệt có thể quyết định theo điều kiện riêng. Cần kiểm tra hành vi thực tế và bổ sung liên kết/tài liệu thay thế khi video quan trọng.

**Bài 7 – một phương án:**

~~~html
<section id="related" aria-labelledby="related-heading">
  <h2 id="related-heading">Bài học liên quan</h2>
  <p>Các bài liên quan có thể được tải bổ sung khi cần.</p>
  <ul id="related-list"></ul>
  <a href="/lessons">Xem tất cả bài học</a>
</section>
~~~

Nếu JavaScript bị chặn, heading, giải thích và link vẫn có. Nếu dữ liệu là thiết yếu, nên cân nhắc server-render ít nhất danh sách cốt lõi thay vì để `ul` trống.

**Bài 8:** Observer có thể gọi `fetch()` nhiều lần trong những callback khác nhau; đoạn mã cũng không kiểm tra HTTP status hoặc hiển thị lỗi/đã tải cho người học. Đặt trạng thái `running/completed` và `observer.unobserve(...)` hoặc `disconnect()` trước khi gọi request. Bao bọc request trong `try/catch`, kiểm tra `response.ok`, có thông báo lỗi và nút thử lại; link HTML dự phòng vẫn còn.

**Bài 9:** Không có bảo đảm “đợi tới đúng vị trí” trong mọi browser/trạng thái scripting. Một số cơ chế native lazy có điều kiện liên quan scripting và có thể thay đổi khi JS tắt. Việc dùng `src` thật và `alt` trong HTML giúp trình duyệt vẫn có thông tin tài nguyên và nội dung thay thế; một ảnh chỉ có `data-src` phụ thuộc vào JavaScript để chuyển thành `src` có thể không xuất hiện nếu script không chạy.

**Bài 10:**

~~~html
<img
  src="/images/diagram.webp"
  alt="Sơ đồ cấu trúc HTML"
  width="1200"
  height="800"
  loading="lazy"
  class="diagram">
~~~

~~~css
.diagram {
  display: block;
  max-width: 100%;
  height: auto;
}
~~~

Không nên mặc định `object-fit: cover` cho sơ đồ quan trọng vì cách cắt có thể làm mất chữ hoặc nội dung ở mép.

**Bài 11:** Chưa đủ chứng minh browser bỏ qua lazy. Cần kiểm tra **khoảng cách ảnh so với viewport**, heuristic của trình duyệt, kích thước viewport/thay đổi responsive, trạng thái cache và điều kiện mạng. Có thể browser tải trước khi ảnh được nhìn thấy để giảm độ trễ khi cuộn.

**Bài 12:** `preload` gợi ý lấy tài nguyên **sớm**, còn lazy muốn **hoãn**. Nếu ảnh thực sự chưa cần ngay, thường bỏ preload:

~~~html
<img
  src="/images/far-diagram.webp"
  alt="Sơ đồ ở cuối bài"
  width="960"
  height="540"
  loading="lazy">
~~~

**Bài 13:** Chỉ báo thành công sau khi `fetch()` thành công, `response.ok` đúng, dữ liệu được parse/kiểm tra và nội dung được cập nhật. Khi lỗi, hiển thị “Không tải được bài đọc thêm. Thử lại hoặc mở danh mục”, kích hoạt lại nút để thử khi JS hoạt động. Giữ `<a href="/lessons">Xem tất cả bài học</a>` trong HTML ban đầu.

**Bài 14:** Không đủ. `loading="lazy"` chỉ trì hoãn khi tải, **không thể thay quy trình đồng ý**. Nếu phải chờ đồng ý, ban đầu hiển thị giải thích và nút “Cho phép tải video”, không đặt `src` đến dịch vụ bên thứ ba trong iframe trước thời điểm được phép. Sau thao tác đồng ý, JS tạo/đặt `src` theo chính sách; khi JS không hoạt động, có thể hiển thị hướng dẫn hoặc liên kết mở trang nhà cung cấp **nếu người dùng tự quyết định bấm liên kết**, và phải phù hợp quy định sản phẩm.

**Bài 15:** Dynamic `import()` gọi **khi cần** trì hoãn việc bắt đầu yêu cầu module rõ ràng hơn một `<script async>` ở head (trường hợp thứ hai vẫn tải sớm khi parser gặp thẻ). Dùng:

~~~html
<section id="code-example">
  <h2>Ví dụ mã nguồn</h2>
  <pre><code>&lt;h1&gt;Học HTML&lt;/h1&gt;</code></pre>
  <p>
    <a href="/examples/html-intro">Mở ví dụ đầy đủ</a>
  </p>
</section>
~~~

Khi module tô màu không tải, người dùng vẫn **đọc được mã nguồn** trong `pre/code` và có liên kết thay thế.

**Bài 16 – ma trận tham khảo:**

| Điều kiện | Kiểm tra | Tiêu chí đạt |
| --- | --- | --- |
| Viewport lớn | Ảnh nào nằm gần màn hình đầu? | Không lazy nhầm ảnh quan trọng đang thấy. |
| Viewport nhỏ | Srcset/sizes và tỷ lệ ảnh | Không bị méo hoặc dịch chuyển lớn. |
| Mạng chậm | Request và ảnh khi cuộn | Có placeholder/kích thước, không chờ vô hạn. |
| Ảnh phụ 404 | Alt, chú thích, lỗi request | Nội dung xung quanh vẫn hiểu được. |
| Iframe bị chặn | Title, link mở ngoài | Người học còn cách truy cập thay thế. |
| JavaScript tắt | Native HTML, link, details | Bài chính vẫn đọc và điều hướng được. |
| CSS tắt | Thứ tự HTML, heading, link | Cấu trúc không bị mất. |
| API lỗi | Status, nút thử lại, link fallback | Không báo thành công sai; vẫn có lối đi. |
| Cuộn nhanh | Thời điểm ảnh bắt đầu tải | Không có khoảng trống kéo dài không cần thiết. |

Các con số đo hiệu năng phải xuất phát từ môi trường thử nghiệm, **không tự bịa tỷ lệ tiết kiệm hoặc thời gian tải** chỉ từ việc thêm thuộc tính lazy.

## 21. Checklist trước khi xuất bản

- [ ] Đã xác định **nội dung nào cần ngay** và nội dung nào có thể tải khi gần viewport hoặc có tương tác.
- [ ] Ảnh lớn đầu trang và các ứng viên LCP quan trọng **không bị lazy theo thói quen**.
- [ ] Ảnh ở xa có `src` thật, `alt` phù hợp và `loading="lazy"` nếu hợp lý.
- [ ] Những hình cần rõ ngay không bị trì hoãn chỉ vì đứng ở cuối HTML source.
- [ ] Ảnh lazy có `width`/`height` đúng tỷ lệ hoặc không gian được dự trữ bằng CSS thích hợp.
- [ ] Đã kiểm tra khả năng layout shift khi ảnh, iframe và dữ liệu phụ xuất hiện.
- [ ] Nếu dùng `object-fit: cover`, đã chắc không cắt mất thông tin thiết yếu.
- [ ] `srcset`/`sizes` và `<picture>` được dùng theo mục tiêu chọn ảnh, không nhầm là cơ chế lazy.
- [ ] `loading="lazy"` được đặt trên `<img>` khi dùng picture, không chỉ trên source.
- [ ] Hiểu `loading="eager"`, `decoding="async"` và `fetchpriority` làm những việc khác nhau.
- [ ] Không preload ảnh ở xa nếu mục tiêu là **không tải sớm**.
- [ ] Không gắn `loading="lazy"` lên video/script rồi kỳ vọng hành vi của img/iframe.
- [ ] Iframe lazy có `title` rõ nghĩa, tỷ lệ khung và link thay thế.
- [ ] Nội dung cốt lõi không chỉ tồn tại trong iframe bên thứ ba hoặc phần HTML phải chờ JS.
- [ ] Nếu yêu cầu consent/privacy, đã thiết kế quy trình riêng, không coi native lazy là đủ.
- [ ] Với dữ liệu API phụ, đã cân nhắc `IntersectionObserver` hoặc nút tải theo nhu cầu.
- [ ] Observer có cơ chế ngừng theo dõi/khóa trùng yêu cầu và xử lý lỗi.
- [ ] Nếu browser không hỗ trợ observer, có cách tiếp tục phù hợp khi JS còn chạy.
- [ ] Nếu JavaScript không chạy, trang vẫn có heading, giải thích và liên kết native cần thiết.
- [ ] Không giữ người dùng ở trạng thái “Đang tải…” vô hạn nếu request lỗi.
- [ ] Không chèn dữ liệu API chưa tin cậy qua `innerHTML`; dùng phương thức tạo node an toàn.
- [ ] Nếu dùng dynamic `import()`, có xử lý lỗi module và nội dung dự phòng.
- [ ] Không coi `<template>`, `<details>`, `hidden` hay `content-visibility` là cam kết trì hoãn mọi request.
- [ ] Đã thử điều hướng bằng bàn phím, zoom, heading, landmark và công nghệ hỗ trợ khi phù hợp.
- [ ] Đã kiểm tra cả Network request, tình trạng ảnh và trạng thái iframe, không chỉ xem thuộc tính.
- [ ] Không dùng `img.complete` một mình làm bằng chứng tải thành công.
- [ ] Đã thử mạng nhanh/chậm, cache mới/cũ và nhiều kích thước viewport.
- [ ] Đã xem chỉ số LCP/CLS và độ trễ khi người dùng cuộn tới nội dung lazy.
- [ ] Đã thử ảnh lỗi, iframe bị chặn, API lỗi, JavaScript tắt và CSS tắt.
- [ ] Các URL ảnh, iframe, API và liên kết đều có tài nguyên/endpoint thật trong môi trường triển khai.
- [ ] Chỉ kết luận lợi ích hiệu năng dựa trên **đo đạc thực tế**, không suy từ số lượng thuộc tính lazy.

## 22. Ghi nhớ trọng tâm

**Lazy loading có ích nhất khi trì hoãn công việc người dùng chưa cần, nhưng không làm chậm nội dung quan trọng họ đang cần.**

Đối với HTML, hãy bắt đầu từ **`<img loading="lazy">`** và **`<iframe loading="lazy">`** cho tài nguyên ở xa vùng nhìn thấy, luôn giữ `src` thật, văn bản thay thế/tên khung và kích thước hợp lý. Với dữ liệu hoặc tiện ích phụ, `IntersectionObserver` và dynamic `import()` có thể giúp quyết định **khi nào yêu cầu**, nhưng phải có quản lý lỗi, tránh request trùng và đường truy cập không phụ thuộc JS.

Đừng nhầm **lazy loading** với **mức ưu tiên tải**, **giải mã ảnh**, **lựa chọn nguồn responsive**, **ẩn nội dung**, **đợi dữ liệu API** hoặc **xin phép tải tài nguyên bên thứ ba**. Cách làm đúng là viết HTML có ngữ nghĩa và hữu ích trước, rồi giảm chi phí tải những phần chưa cần ngay; sau đó kiểm tra bằng Network, Performance, bàn phím và các tình huống lỗi để trang WEB_HTML vẫn sử dụng được khi tài nguyên tải chậm hoặc gặp lỗi.
