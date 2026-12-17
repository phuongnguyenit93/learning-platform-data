# Giới hạn URL và giao thức trong thuộc tính nhận dữ liệu ngoài

Một trang HTML có thể dùng rất nhiều thuộc tính chứa URL: `<a href>` dẫn tới một trang khác, `<img src>` tải ảnh, `<form action>` gửi dữ liệu, `<iframe src>` nhúng tài liệu, `<script src>` tải mã và `<link href>` tham chiếu tài nguyên. Nếu các giá trị đó đến từ người dùng, API, hệ thống quản trị nội dung hoặc đối tác bên ngoài, tác giả cần biết **trình duyệt sẽ làm gì với từng URL**.

Không phải mọi chuỗi “trông giống URL” đều được xử lý như một địa chỉ website HTTPS. Ví dụ, `https:`, `http:`, `mailto:`, `tel:`, `data:`, `blob:`, `file:` và `javascript:` có mục đích, quyền hạn, cách tải và rủi ro khác nhau. Một URL an toàn để hiển thị như văn bản **không có nghĩa an toàn khi gán vào mọi thuộc tính HTML**.

Bài này thuộc chương **Ranh giới bảo mật** của module **WEB_HTML**. Module hướng tới việc viết tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi mạng chậm hoặc gặp lỗi. Trong bài, chúng ta xem **thuộc tính URL là điểm giao giữa nội dung HTML và khả năng điều hướng/tải/gửi dữ liệu của trình duyệt**, rồi thiết kế giới hạn thích hợp cho từng tình huống.

Sau bài học, bạn có thể:

1. Phân biệt **scheme/protocol**, **origin**, **host**, **path**, **query** và **fragment**; giải thích URL tương đối và URL bắt đầu bằng `//`.
2. Xác định các thuộc tính HTML có thể gây **điều hướng**, **tải tài nguyên**, **gửi biểu mẫu**, **nhúng tài liệu** hoặc **làm thay đổi cơ sở phân giải URL**.
3. Hiểu vì sao `javascript:`, `data:`, `blob:` và `file:` cần được đánh giá khác `https:`.
4. Không nhầm kiểm tra cú pháp `type="url"` với kiểm tra chính sách bảo mật.
5. Xây chính sách **cho phép giao thức và origin** bằng `new URL()` mà không chỉ kiểm tra tiền tố chuỗi.
6. Sử dụng `rel="noopener"`, `referrerpolicy`, `sandbox` và CSP đúng vai trò; phân biệt CSP, CORS và Same-Origin Policy.
7. Tránh chèn HTML hoặc gán thuộc tính URL không đáng tin cậy trong JavaScript.
8. Kiểm tra hành vi bằng DevTools, bàn phím và trình đọc màn hình; giữ nội dung và đường điều hướng cơ bản khi JavaScript bị vô hiệu hóa.

## 1. URL trong HTML không chỉ là một đoạn chữ

Xét những khai báo sau:

```html
<a href="https://docs.example.test/html">Đọc tài liệu</a>

<img
  src="/images/dom-tree.webp"
  alt="Sơ đồ cây DOM."
  width="640"
  height="360">

<form action="/dang-ky" method="post">
  <!-- Các trường có name phù hợp. -->
  <button type="submit">Gửi đăng ký</button>
</form>

<iframe
  title="Tài liệu bổ sung"
  src="https://partner.example.test/guide"
  loading="lazy"></iframe>
```

Cả bốn đều có URL, nhưng **hành vi khác nhau**:

| Thuộc tính | Trình duyệt thường làm gì? | Câu hỏi bảo mật |
| --- | --- | --- |
| `a[href]` | Điều hướng khi người dùng kích hoạt. | URL có thuộc scheme/đích được chấp nhận? Có mở trang lừa đảo hoặc bối cảnh nguy hiểm? |
| `img[src]` | Tải và giải mã ảnh. | Nguồn ảnh có được phép? Có làm lộ dữ liệu qua request hoặc gây nội dung không mong muốn? |
| `form[action]` | Xác định endpoint nhận dữ liệu khi submit. | Có gửi trường nhập đến máy chủ không được phép không? Dùng HTTPS và bảo vệ dữ liệu thế nào? |
| `iframe[src]` | Nạp một tài liệu trong khung riêng. | Tài liệu được nhúng từ origin nào, quyền nào, chính sách sandbox/CSP nào? |
| `script[src]` | Tải mã JavaScript để thực thi theo quy tắc script. | Có thực thi mã từ nguồn không đáng tin cậy không? CSP, SRI, CORS có phù hợp? |
| `link[href]` | Tham chiếu tài nguyên theo `rel`, như stylesheet, icon, preconnect, preload. | Loại tài nguyên, origin và chính sách tải có được kiểm soát? |

**Không có một “danh sách giao thức an toàn cho mọi thuộc tính”.** Ví dụ `mailto:` có thể có ý nghĩa trong liên kết liên hệ, nhưng không nên được nhận như URL ảnh. Một URL `https:` có thể hợp lệ về scheme nhưng lại dẫn tới một origin không được phép nhận thông tin biểu mẫu.

### 1.1. Nguồn dữ liệu nào được coi là bên ngoài?

Trong bài này, **dữ liệu ngoài** gồm những giá trị không hoàn toàn do mã nguồn tin cậy và quy trình triển khai hiện tại quyết định:

- URL do người dùng điền vào hồ sơ.
- Đường dẫn ảnh trả về từ API.
- Liên kết trong nội dung CMS do người biên tập nhập.
- URL sản phẩm do một đối tác cung cấp.
- Tham số truy vấn hoặc fragment từ đường dẫn hiện tại.
- Thuộc tính được sinh động từ dữ liệu trong database.

Nội dung đến từ API của chính ứng dụng **không tự động an toàn**, vì dữ liệu đó có thể bắt nguồn từ người dùng hoặc bị nhập sai. Cần xem **độ tin cậy của giá trị**, không chỉ xem nó đi qua máy chủ nào.

## 2. Đọc cấu trúc URL trước khi đặt chính sách

Một URL đầy đủ có thể có các phần:

```text
https://user:password@docs.example.test:8443/guide/page?q=html#section-2
└─┬─┘  └─────┬──────┘ └───────┬───────┘└─┬┘└────┬─────┘└─┬─┘└───┬─────┘
scheme    userinfo          hostname      port    path     query  fragment
```

Ví dụ trên chỉ để nhận diện cấu trúc; **không nên đặt username/password vào URL trong HTML thật**, vì URL có thể xuất hiện trong lịch sử, log hoặc nơi khác. Khi viết kiểm tra URL, nên cân nhắc từ chối URL có `username` hoặc `password`.

### 2.1. Scheme/protocol là gì?

Phần đầu `https:`, `mailto:` hoặc `javascript:` là **scheme**; trong giao diện JavaScript `URL.protocol` thường được gọi là protocol và có dấu hai chấm ở cuối:

```javascript
const url = new URL("https://docs.example.test/guide");

console.log(url.protocol); // "https:"
console.log(url.hostname); // "docs.example.test"
console.log(url.origin);   // "https://docs.example.test"
console.log(url.pathname); // "/guide"
```

Đừng so sánh `url.protocol === "https"`; giá trị thường là `"https:"`.

### 2.2. Origin khác domain và khác URL

Một **origin** trong mô hình web thông thường được xác định bởi bộ ba **scheme + hostname + port**. Vì vậy:

| URL | Cùng origin với `https://docs.example.test/guide`? |
| --- | --- |
| `https://docs.example.test/other` | Có. |
| `https://docs.example.test:443/other` | Có theo cách chuẩn hóa port HTTPS mặc định. |
| `http://docs.example.test/guide` | Không, khác scheme. |
| `https://api.docs.example.test/guide` | Không, khác hostname. |
| `https://docs.example.test:8443/guide` | Không, khác port. |
| `https://docs.example.test.evil.test/guide` | Không, hostname khác. |

**Cùng hostname không đủ để cùng origin.** Các subdomain không tự động cùng origin với domain cha. Ngược lại, URL có path khác nhau trong cùng origin vẫn cùng origin, nhưng **không mặc nhiên cùng quyền nghiệp vụ**.

### 2.3. URL tương đối phải được phân giải từ base URL

```html
<!-- Tương đối theo document base URL. -->
<a href="guide.html">Xem hướng dẫn</a>

<!-- Bắt đầu từ gốc path của origin hiện hành. -->
<img src="/images/guide.webp"
     alt="Hình minh họa hướng dẫn.">

<!-- Dựa vào scheme của tài liệu/base hiện hành. -->
<a href="//partner.example.test/guide">Mở tài liệu đối tác</a>
```

`href="//partner.example.test/guide"` **không phải URL bắt đầu bằng `/` để chỉ path nội bộ**. Nó là **scheme-relative URL** (network-path reference), có thể dẫn tới origin khác theo scheme đang áp dụng.

Các dạng như `./guide.html`, `../guide.html`, `/guide.html`, `?q=html` và `#section` được phân giải từ **base URL** theo quy tắc của trình duyệt. Dùng `new URL(input, base)` để thấy kết quả thực, thay vì tự ghép chuỗi.

### 2.4. Thẻ base có thể đổi nghĩa nhiều URL

```html
<head>
  <base href="https://content.example.test/course/">
</head>
<body>
  <a href="lesson-2.html">Bài 2</a>
</body>
```

Khi `base[href]` có hiệu lực, URL tương đối của link có thể được phân giải tới `https://content.example.test/course/lesson-2.html` thay vì origin đang hiển thị trang.

Vì `base` ảnh hưởng **nhiều URL tương đối trên toàn tài liệu**, không để dữ liệu không đáng tin cậy tự quyết định `<base href>`. Có thể dùng CSP `base-uri` để hạn chế hành vi này, nhưng vẫn cần viết HTML đúng.

## 3. Phân loại giao thức trước khi chấp nhận URL

Không nên chỉ có quy tắc “chuỗi có dấu hai chấm là URL hợp lệ”. Những scheme dưới đây có ngữ nghĩa rất khác nhau:

| Scheme | Công dụng thường gặp | Chính sách khởi đầu với dữ liệu ngoài |
| --- | --- | --- |
| `https:` | Truy cập tài nguyên web qua TLS. | Thường là scheme web ưu tiên, **nhưng vẫn kiểm tra origin/đích** tùy tác vụ. |
| `http:` | Truy cập tài nguyên web không có bảo vệ TLS của HTTPS. | Tránh khi trang/sản phẩm cần bảo vệ dữ liệu; không dùng cho form nhạy cảm. |
| `mailto:` | Gọi ứng dụng email hoặc handler tương ứng. | Chỉ chấp nhận có chủ đích cho **liên kết email**. |
| `tel:` | Gọi handler điện thoại trên nền tảng hỗ trợ. | Chỉ chấp nhận cho **liên kết số điện thoại**. |
| `javascript:` | Scheme có hành vi gắn với JavaScript trong một số ngữ cảnh điều hướng. | **Từ chối** trong URL do người dùng cung cấp cho liên kết/tài nguyên thông thường. |
| `data:` | Mã hóa dữ liệu ngay trong URL. | **Từ chối mặc định** với dữ liệu ngoài; chỉ dùng theo chính sách nghiêm ngặt của ngữ cảnh thật. |
| `blob:` | URL đối tượng do môi trường browser tạo. | Không coi là URL ngoài công khai; chỉ dùng với object URL do ứng dụng quản lý phù hợp. |
| `file:` | Tài nguyên hệ thống tệp. | Không chấp nhận cho link/resource web thông thường do người dùng gửi. |
| `about:` | Các địa chỉ nội bộ như `about:blank`. | Không nhận như URL web của đối tác; chỉ dùng khi có yêu cầu cụ thể. |
| Scheme do ứng dụng/nền tảng đăng ký | Mở ứng dụng ngoài hoặc handler tùy nền tảng. | Chỉ cho phép khi đã xác định rõ hành vi và trải nghiệm người dùng. |

**Có thể có ngoại lệ hợp lệ theo nghiệp vụ**, nhưng mỗi ngoại lệ cần lý do, kiểu thuộc tính được phép, xử lý khi thất bại và kiểm thử. Không tạo một allowlist quá rộng chỉ vì “trình duyệt có thể hiểu nhiều giao thức”.

### 3.1. HTTPS không đồng nghĩa với website đáng tin

```text
https://docs.example.test/guide
https://docs.example.test.evil.test/guide
```

Cả hai bắt đầu bằng `https:`, nhưng **khác hostname**. Nếu yêu cầu là chỉ hiển thị tài liệu từ một đối tác cụ thể, kiểm tra mỗi `https:` **không đủ**.

HTTPS chủ yếu bảo vệ kênh kết nối tới máy chủ được xác thực theo cơ chế TLS; nó **không tự chứng minh nội dung là hợp pháp, không lừa đảo hoặc an toàn để thực thi**.

### 3.2. data và blob không giống HTTPS có máy chủ ở xa

`data:` đưa nội dung vào ngay trong URL; `blob:` tham chiếu dữ liệu gắn với môi trường/tác giả tạo object URL. Cả hai **không có mô hình “tải từ một HTTPS origin đối tác”** giống URL web thông thường.

Ví dụ dữ liệu ảnh nhỏ do ứng dụng kiểm soát có thể dùng `data:image/png;base64,...`, nhưng việc chấp nhận **bất kỳ** `data:` từ người dùng có thể tạo nội dung không mong muốn hoặc làm nổ kích thước dữ liệu.

### 3.3. Chỉ mở mailto/tel cho đúng tình huống

```html
<a href="mailto:support@example.test">Gửi email hỗ trợ</a>
<a href="tel:+84123456789">Gọi hỗ trợ</a>
```

Đây là **liên kết kích hoạt handler phù hợp**, không phải URL ảnh, video hoặc form endpoint. Người dùng có thể không cài handler hoặc không thể thực hiện cuộc gọi, nên vẫn cần **hiển thị địa chỉ/đầu mối liên hệ bằng chữ** nếu đó là thông tin thiết yếu.

## 4. href của a và area: liên kết điều hướng cũng là ranh giới bảo mật

Phần tử `<a href>` có thể dẫn người dùng ra ngoài ứng dụng. Nó thường nhận URL tương đối và nhiều scheme tùy trình duyệt, chứ không chỉ `https:`.

### 4.1. Viết liên kết bằng URL cố định, rõ tên

```html
<a href="/bai-hoc/cau-truc-html">
  Đọc bài về cấu trúc HTML
</a>

<a
  href="https://docs.example.test/guide"
  target="_blank"
  rel="noopener noreferrer">
  Mở hướng dẫn trên website đối tác
</a>
```

Những điểm cần đánh giá:

- Tên liên kết mô tả **đích đến** thay vì chỉ “Bấm vào đây”.
- Với nguồn bên ngoài, giao diện nên giúp người dùng **biết họ sắp sang trang khác** khi điều đó quan trọng.
- Khi mở tab mới bằng `target="_blank"`, `rel="noopener"` giúp ngăn trang đích truy cập tới cửa sổ mở thông qua `window.opener` trong các trường hợp áp dụng.
- `rel="noreferrer"` yêu cầu không gửi Referer theo liên kết và cũng có tác dụng liên quan đến opener. Dùng khi chính sách quyền riêng tư yêu cầu, nhưng nhớ rằng nó có thể ảnh hưởng số liệu nguồn truy cập của bên đích.

Nhiều trình duyệt hiện đại đã mặc định bảo vệ `target="_blank"` theo cách tương đương noopener; **viết rõ `rel="noopener"` vẫn giúp thể hiện ý định và hỗ trợ môi trường cần thiết**.

### 4.2. javascript: trong href không phải liên kết web

Ví dụ **không nên đưa vào trang sản phẩm**:

```html
<!-- Mẫu phản diện: không sử dụng URL javascript: từ dữ liệu ngoài. -->
<a href="javascript:void(0)">Mở hướng dẫn</a>
```

`javascript:` không phải URL HTTP dẫn đến một tài liệu bình thường. Trong những ngữ cảnh được phép, trình duyệt có thể đánh giá mã khi điều hướng tới scheme này. Vì vậy, **đừng xem việc kiểm tra HTML escaping là đủ để làm URL an toàn**.

Nếu muốn kích hoạt hành vi trên trang, dùng **`<button type="button">` và event listener**; nếu muốn điều hướng, dùng `<a href>` với URL thuộc chính sách cho phép.

### 4.3. Không dùng startsWith để tin một host

Cách dễ mắc lỗi:

```javascript
// KHÔNG dùng làm kiểm tra origin đáng tin.
if (candidate.startsWith("https://docs.example.test")) {
  // Tin nhầm những hostname dài hơn có cùng tiền tố.
}
```

Một hostname khác như `docs.example.test.evil.test` vẫn có thể khớp tiền tố chuỗi. Tương tự, URL có **userinfo và ký tự @** cũng có thể đánh lừa cách đọc bằng mắt.

Hãy parse URL trước, rồi so sánh **`URL.origin` hoặc `URL.hostname` đã chuẩn hóa** với danh sách chính xác.

### 4.4. download không làm URL ngoài tự an toàn

```html
<a href="/files/huong-dan.pdf" download>
  Tải hướng dẫn PDF
</a>
```

Thuộc tính `download` là một gợi ý hành vi tải xuống, có **giới hạn phụ thuộc nguồn tài nguyên, scheme, header phản hồi và trình duyệt**. Nó không xác thực tệp, không làm nguồn bên ngoài trở nên đáng tin, và không bỏ qua kiểm soát truy cập.

Với tài nguyên do người dùng tải lên, máy chủ vẫn cần giới hạn loại tệp, quyền truy cập và các header tải phù hợp.

## 5. src, srcset và poster: không phải URL nào cũng là một ảnh đơn

Những thuộc tính thường tham chiếu tài nguyên đa phương tiện:

```html
<img
  src="/images/cover.webp"
  alt="Bìa bài học HTML"
  width="640"
  height="360">

<video controls poster="/images/video-cover.webp">
  <source src="/media/html-intro.webm" type="video/webm">
  <source src="/media/html-intro.mp4" type="video/mp4">
  <p>Thiết bị chưa hỗ trợ phát video trong trang.</p>
</video>

<audio controls>
  <source src="/media/html-audio.mp3" type="audio/mpeg">
  Thiết bị chưa hỗ trợ phát âm thanh trong trang.
</audio>
```

Tác giả cần biết mỗi URL thuộc nguồn nào, loại dữ liệu nào và có thực sự cần tải hay không.

### 5.1. img[src] và liên kết URL ngoài

Ảnh từ origin khác có thể **hiển thị được mà JavaScript vẫn không có quyền đọc trực tiếp pixel của ảnh**. Trình duyệt áp dụng ranh giới Same-Origin/CORS khi script cố sử dụng dữ liệu ảnh theo những API như Canvas.

Ví dụ:

```html
<img
  src="https://images.example.test/diagram.webp"
  alt="Sơ đồ các thành phần HTML."
  width="800"
  height="450">
```

Ảnh hiển thị được **không chứng minh rằng origin ảnh an toàn, đáng tin hoặc cho phép truy cập dữ liệu bằng JS**. Request ảnh cũng có thể mang thông tin mạng/nguồn tham chiếu theo chính sách; cần cân nhắc quyền riêng tư và `referrerpolicy`.

### 5.2. srcset chứa nhiều URL

```html
<img
  src="/images/card-640.webp"
  srcset="
    /images/card-320.webp 320w,
    /images/card-640.webp 640w,
    /images/card-960.webp 960w
  "
  sizes="(max-width: 600px) 100vw, 640px"
  alt="Một thẻ bài học HTML."
  width="640"
  height="360">
```

`srcset` không chỉ có **một URL** mà có các **ứng viên URL với descriptor**. Trình duyệt có thể chọn ứng viên khác nhau theo viewport, mật độ điểm ảnh và điều kiện khác.

Nếu ứng dụng nhận `srcset` từ dữ liệu ngoài, **mọi ứng viên** đều cần tuân theo chính sách URL. Không chỉ xác thực `src` rồi cho `srcset` chứa giá trị tùy ý.

**Đừng tự tách srcset bằng một phép `split(",")` ngây thơ.** Cú pháp URL/descriptor và trường hợp URL dạng data có thể phức tạp hơn. Nếu không có parser phù hợp, tốt hơn là **tự sinh `srcset` từ danh sách URL/descriptor đã kiểm soát**.

### 5.3. picture/source có điều kiện media hoặc type

```html
<picture>
  <source
    media="(max-width: 600px)"
    srcset="/images/diagram-small.webp"
    type="image/webp">

  <img
    src="/images/diagram-large.webp"
    alt="Sơ đồ cây HTML đơn giản."
    width="800"
    height="450">
</picture>
```

Kiểm tra URL của **mọi `source[srcset]`**, không chỉ fallback `img[src]`. Nếu một ứng viên bị chặn hay không tải được, fallback có thể giúp nhưng **không bảo đảm mọi trường hợp sẽ hiện ảnh**. Văn bản `alt` và nội dung gần ảnh vẫn cần diễn đạt ý nghĩa.

### 5.4. type và phần mở rộng không phải cơ chế tin cậy

`type="image/webp"`, `type="video/mp4"` hay tên file `.jpg` cho trình duyệt thông tin định dạng theo ngữ cảnh, nhưng **không xác nhận nguồn là vô hại**. Máy chủ còn cần trả MIME type đúng và kiểm soát nội dung tệp.

Đối với SVG, cần phân biệt SVG dùng như **ảnh** với SVG được nhúng hoặc điều hướng như **tài liệu**. Hành vi cho phép script và quyền truy cập có thể khác giữa các ngữ cảnh. Không dùng “đã hiển thị được bằng `img`” để suy ra cùng nội dung an toàn khi đưa vào `iframe` hoặc `object`.

## 6. action và formaction: URL có thể là nơi gửi dữ liệu người dùng

Đối với biểu mẫu, rủi ro không chỉ là “đi đến trang xấu” mà còn là **gửi dữ liệu đã nhập tới endpoint ngoài ý muốn**.

```html
<form action="/dang-ky" method="post">
  <label for="email">Email liên hệ</label>
  <input id="email" name="email" type="email" required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

`action="/dang-ky"` là endpoint tiếp nhận dữ liệu. Khi người dùng gửi, trình duyệt xử lý request theo `method`, encoding, chính sách bảo mật và tình trạng kết nối.

### 6.1. formaction có thể ghi đè action của form

```html
<form action="/don-hang/luu-nhap" method="post">
  <label for="note">Ghi chú</label>
  <textarea id="note" name="note"></textarea>

  <button type="submit">Lưu bản nháp</button>

  <button
    type="submit"
    formaction="/don-hang/gui-duyet">
    Gửi duyệt
  </button>
</form>
```

Khi nhấn nút thứ hai, `formaction` có thể **thay URL đích** so với `action` của form. Vì vậy, chính sách kiểm tra URL gửi form phải bao gồm:

- `form[action]`.
- `button[formaction]` và `input[formaction]` khi có.
- Những thay đổi DOM sau khi tải, không chỉ HTML nguồn.

Không để dữ liệu ngoài tùy ý quyết định `formaction` của một nút chứa dữ liệu người dùng quan trọng.

### 6.2. GET và POST khác nhau nhưng đều cần đích tin cậy

| Phương thức | Đặc điểm | Lưu ý |
| --- | --- | --- |
| `GET` | Trường form thường được biểu diễn trong query URL. | Không đưa mật khẩu, token bí mật hoặc dữ liệu nhạy cảm vào query. |
| `POST` | Trường form thường gửi trong phần thân request. | **Không tự bảo mật** nếu đích dùng HTTP hoặc server xử lý sai. |

Đối với dữ liệu nhạy cảm, dùng **HTTPS** và cơ chế xác thực, phân quyền, chống CSRF và xác thực dữ liệu phía server phù hợp với nghiệp vụ. `method="post"` không thay thế những biện pháp ấy.

### 6.3. type=url không kiểm tra chính sách đích

```html
<label for="website">Địa chỉ website</label>
<input id="website" name="website" type="url">
```

`type="url"` cung cấp kiểu điều khiển và kiểm tra cú pháp theo HTML, **không tự giới hạn URL thành HTTPS của một đối tác đã phê duyệt**. Một giá trị có cú pháp URL hợp lệ vẫn có thể chứa scheme hoặc đích không phù hợp với nghiệp vụ.

**Kiểm tra phía máy chủ luôn cần thiết** nếu server lưu, chuyển hướng, tải hoặc xử lý URL từ người dùng. Kiểm tra JavaScript phía client chỉ giúp phản hồi sớm, không đủ làm ranh giới bảo mật đáng tin cậy.

## 7. iframe: nhúng một tài liệu nghĩa là mở thêm bề mặt tương tác

Một `<iframe>` nạp tài liệu khác vào một khung trên trang:

```html
<iframe
  src="https://partner.example.test/help"
  title="Hướng dẫn của đối tác"
  loading="lazy"
  referrerpolicy="no-referrer"
  sandbox></iframe>
```

Các thuộc tính này giải quyết nhiều mục tiêu khác nhau:

| Thuộc tính | Vai trò |
| --- | --- |
| `src` | URL tài liệu được nhúng. |
| `title` | Tên mô tả khung cho người dùng công nghệ hỗ trợ. |
| `loading="lazy"` | Có thể trì hoãn tải khung khi thích hợp. |
| `referrerpolicy` | Giới hạn thông tin referrer gửi với request tương ứng. |
| `sandbox` | Áp các hạn chế bổ sung lên tài liệu trong khung, với những token cho phép ngoại lệ nếu tác giả chỉ định. |
| `allow` | Cấp/chỉ định chính sách tính năng cho iframe theo cơ chế Permissions Policy tương ứng. |

**Một iframe có URL HTTPS vẫn có thể chứa nội dung không đáng tin**. HTTPS không xác định chính sách script hoặc quyền điều hướng bên trong iframe.

### 7.1. sandbox rỗng có ý nghĩa

```html
<iframe
  title="Bản xem nội dung hạn chế"
  src="https://partner.example.test/preview"
  sandbox></iframe>
```

Sự hiện diện của `sandbox` với giá trị rỗng **bật tập hợp hạn chế sandbox mặc định**. Không hiểu `sandbox=""` là “không có sandbox”.

Nếu nhúng nội dung đòi một số chức năng, có thể cho phép ngoại lệ theo token phù hợp:

```html
<iframe
  title="Mô phỏng bài tập"
  src="https://exercises.example.test/demo"
  sandbox="allow-scripts"></iframe>
```

`allow-scripts` cho phép script trong phạm vi sandbox nhưng **không tự cấp cùng origin** hay mọi quyền khác. Chỉ thêm quyền cần thiết, không copy một danh sách token dài tùy tiện.

### 7.2. Cẩn thận allow-scripts cùng allow-same-origin

Kết hợp:

```html
<!-- Không khuyến nghị cho nội dung không đáng tin cùng origin. -->
<iframe
  src="/uploads/untrusted-content.html"
  title="Nội dung không tin cậy"
  sandbox="allow-scripts allow-same-origin"></iframe>
```

có thể làm mất mục tiêu cô lập khi iframe chứa nội dung **cùng origin** với trang cha và được phép chạy script. Vì vậy, không đặt hai token này vào một mẫu “cho tất cả iframe” mà không đánh giá mô hình tin cậy. Nếu cần nhúng HTML không tin cậy, cân nhắc **origin tách biệt, sandbox nghiêm ngặt và chính sách server**.

### 7.3. srcdoc chứa HTML, không phải URL

```html
<iframe
  title="Ví dụ HTML tĩnh"
  sandbox
  srcdoc="<p>Ví dụ tĩnh trong khung.</p>">
</iframe>
```

`srcdoc` **không phải thuộc tính URL**, nhưng rất liên quan đến ranh giới nhúng: nó chứa **chuỗi HTML được phân tích thành tài liệu trong iframe**.

Đừng gán HTML do người dùng nhập trực tiếp vào `srcdoc` rồi cho rằng nó an toàn vì không có URL bên ngoài. Nếu cần hiển thị nội dung không tin cậy, dùng **sanitization phù hợp, sandbox chặt và chính sách nguồn**, hoặc hiển thị văn bản bằng DOM API thay vì parse HTML.

Nếu không có sandbox phù hợp, tài liệu `srcdoc` có thể có **quan hệ origin với trang nhúng** theo quy tắc trình duyệt, nên cần coi nó là nội dung có khả năng rủi ro cao, không phải “hộp cách ly mặc định”.

### 7.4. Same-Origin Policy giới hạn truy cập DOM xuyên origin

Một iframe khác origin có thể hiển thị nội dung nhưng JavaScript ở trang cha thường **không được tự do đọc/sửa DOM bên trong iframe**.

Nếu cần giao tiếp giữa hai tài liệu, có thể dùng `postMessage` theo giao thức rõ ràng, kiểm tra `event.origin` và nội dung thông điệp phù hợp. Đừng thay việc kiểm tra origin bằng giả định “iframe đã được nhúng trong trang mình nên tin được”.

## 8. object, embed, link và base: thuộc tính URL có tác dụng khác nhau

### 8.1. object[data] và embed[src]

```html
<object
  data="/docs/overview.pdf"
  type="application/pdf"
  width="700"
  height="500">
  <p>
    Không mở được tài liệu trong trang.
    <a href="/docs/overview.pdf">Tải tài liệu PDF</a>.
  </p>
</object>
```

`object[data]` và `embed[src]` có thể mở hoặc hiển thị nhiều dạng tài nguyên tùy khả năng hỗ trợ và chính sách. Chúng có bề mặt hành vi rộng hơn việc gắn một ảnh thông thường.

Với nội dung không đáng tin, nên **hạn chế hoặc tránh cho dữ liệu ngoài điều khiển URL của object/embed**. Nhiều ứng dụng đặt CSP `object-src 'none'` để cấm cơ chế nhúng legacy không cần thiết, rồi dùng liên kết tải hoặc trình xem tài liệu được thiết kế riêng.

Nếu chính sách `object-src 'none'` được dùng, ví dụ `object` ở trên sẽ bị chặn trong môi trường có CSP tương ứng; **đây là chủ đích chính sách**, không phải lỗi markup.

### 8.2. link[href] phụ thuộc rel

```html
<link rel="stylesheet" href="/assets/site.css">
<link rel="icon" href="/images/favicon.svg">
<link rel="preconnect" href="https://media.example.test">
<link rel="modulepreload" href="/assets/app-module.js">
```

Cả bốn cùng dùng `href`, nhưng tác động khác nhau: áp CSS, lấy biểu tượng, chuẩn bị kết nối, chuẩn bị module.

Không để một giá trị dữ liệu ngoài trở thành `rel="stylesheet"` hoặc `rel="modulepreload"` với URL tùy ý nếu ứng dụng không có lý do hợp lệ và chính sách bảo vệ tương ứng.

### 8.3. base[href] có ảnh hưởng diện rộng

Một base URL sai hoặc bị thay bởi nội dung ngoài có thể làm các đường dẫn tương đối như `/images/a.webp`, `guide.html` hoặc action khác hành vi mong đợi theo quy tắc phân giải URL.

Đừng xây hệ thống để nội dung bài viết người dùng có thể chèn một `<base>` vào `head` của tài liệu chính. CSP `base-uri 'none'` hoặc danh sách nguồn giới hạn có thể giúp giảm nguy cơ, nhưng **không thay thế việc kiểm soát HTML đầu vào**.

### 8.4. Meta refresh có thể tạo điều hướng

```html
<!-- Chỉ minh họa cơ chế: không dùng tùy tiện cho chuyển hướng. -->
<meta http-equiv="refresh" content="5; url=/trang-moi">
```

`meta http-equiv="refresh"` có thể kích hoạt điều hướng theo quy tắc browser và chính sách tương ứng. Không cho dữ liệu không đáng tin quyết định URL đích hoặc thời điểm chuyển trang. Chuyển trang tự động còn có thể gây vấn đề **khả năng tiếp cận và mất ngữ cảnh**; khi có thể, ưu tiên liên kết rõ ràng để người dùng chủ động.

## 9. Chi tiết các scheme dễ bị hiểu sai

### 9.1. javascript: không phải con đường tải tài liệu HTTP

```text
javascript:...
```

Trong những ngữ cảnh điều hướng được phép, scheme này có thể kích hoạt JavaScript. Do đó, khi nhận URL từ người dùng cho `a[href]`, `form[action]` hoặc nơi điều hướng khác, **từ chối `javascript:` theo mặc định**.

Chỉ HTML-escape các dấu nháy hoặc dấu ngoặc nhọn **không biến một URL javascript: thành https:**. Cần **kiểm tra scheme sau khi parse URL**, trước khi gán vào thuộc tính liên quan.

**Không dựa vào việc một trình duyệt hiện tại chặn javascript: ở một thuộc tính cụ thể** để suy ra chuỗi này an toàn trong mọi ngữ cảnh. Chính sách nên được quyết định bởi ứng dụng.

### 9.2. data: chứa dữ liệu ngay trong URL

```text
data:[media-type][;base64],data
```

Một số tài nguyên như ảnh rất nhỏ có thể được mã hóa bằng data URL khi ứng dụng tự tạo và kiểm soát nội dung. Nhưng scheme này cũng có thể mô tả **HTML hoặc các kiểu dữ liệu khác**, với hành vi tùy ngữ cảnh nhúng/điều hướng và CSP.

Trình duyệt hiện đại thường hạn chế nhiều loại điều hướng top-level tới `data:`, nhưng đây **không phải lý do để mặc định tin mọi data URL**.

**Khuyến nghị:** Từ chối `data:` cho liên kết web và URL ngoài thông thường. Nếu nghiệp vụ cần ảnh data URL, chỉ mở ngoại lệ cho **định dạng, kích thước, bối cảnh và nguồn dữ liệu cụ thể**; không suy ra an toàn chỉ nhờ tiền tố `data:image/`.

### 9.3. blob: được tạo trong môi trường ứng dụng

Ví dụ hợp lệ cho file do ứng dụng tạo:

```javascript
const content = new Blob(
  ["Ví dụ dữ liệu tài liệu HTML."],
  { type: "text/plain;charset=utf-8" }
);

const objectUrl = URL.createObjectURL(content);

// Chỉ dùng URL này cho đối tượng do ứng dụng vừa tạo.
// Giải phóng khi không còn cần; tránh revoke trước khi tác vụ sử dụng xong.
const downloadLink = document.createElement("a");
downloadLink.href = objectUrl;
downloadLink.download = "ghi-chu.txt";
downloadLink.textContent = "Tải ghi chú văn bản";
document.body.append(downloadLink);

// Ví dụ giải phóng sau khi đã hoàn tất nhu cầu dùng:
// URL.revokeObjectURL(objectUrl);
```

`blob:` URL không nên được coi là một **đường dẫn ngoài tùy ý có thể lưu dùng mãi**. Nó có ràng buộc với môi trường, tài nguyên và vòng đời object URL; cần quản lý thời điểm thu hồi bằng `URL.revokeObjectURL()` thích hợp.

Blob URL do ứng dụng tạo từ dữ liệu **không tự làm nội dung bên trong an toàn để parse như HTML**.

### 9.4. file: phụ thuộc hệ thống và chính sách browser

`file:` tham chiếu dữ liệu cục bộ theo mô hình URL tương ứng. Một website HTTPS/HTTP thông thường không nên trông chờ có quyền đọc đường dẫn `file:` tùy ý; browser áp các ranh giới bảo mật và hành vi có thể khác nhau.

Đừng dùng `file:` như cơ chế chia sẻ tài nguyên sản phẩm. Muốn người dùng chọn file cục bộ để tải lên, dùng **`<input type="file">`** với thao tác chọn tệp và xử lý upload phù hợp; không gán một đường dẫn file máy người dùng vào `img[src]` rồi trông chờ truy cập được.

### 9.5. about:blank không tự cô lập nội dung

`about:blank` có những quy tắc origin và khởi tạo document theo ngữ cảnh. Một iframe trống không mặc nhiên là vùng thực thi an toàn chỉ vì URL bắt đầu bằng `about:`. Nếu nhúng nội dung không tin cậy, cần chính sách sandbox/origin phù hợp.

## 10. Kiểm tra URL bằng URL API và allowlist

**Mục tiêu của kiểm tra** là biến một chuỗi dữ liệu thành một URL đã parse, rồi chỉ chấp nhận những **scheme và origin** mà nghiệp vụ thực sự cho phép.

Ví dụ: trang bài học chỉ cho phép liên kết tới:

- Những trang **HTTPS cùng origin** với website.
- Tài liệu trên đối tác chính xác `https://docs.example.test`.

Không cho phép `javascript:`, `data:`, `http:`, `file:`, URL có userinfo hoặc các origin khác.

### 10.1. Một hàm kiểm tra theo mục tiêu

```javascript
function parseAllowedLessonLink(raw, baseUrl, siteOrigin) {
  if (typeof raw !== "string" || raw.trim() === "") {
    return null;
  }

  let url;

  try {
    // Phân giải cả URL tuyệt đối và URL tương đối.
    url = new URL(raw, baseUrl);
  } catch {
    return null;
  }

  const allowedOrigins = new Set([
    siteOrigin,
    "https://docs.example.test"
  ]);

  if (url.protocol !== "https:") return null;
  if (url.username || url.password) return null;
  if (!allowedOrigins.has(url.origin)) return null;

  return url;
}
```

Đây là **chính sách mẫu cho liên kết bài học**, không phải thư viện xác thực mọi URL của web. Khi website thực không dùng HTTPS, chính sách này sẽ từ chối liên kết cùng origin HTTP; đó là chủ đích của ví dụ. Trong thử nghiệm local HTTP, cần cấu hình riêng và **không vô tình mang ngoại lệ phát triển sang sản xuất**.

Ví dụ sử dụng:

```javascript
const input = "/bai-hoc/semantic-html";
const parsed = parseAllowedLessonLink(
  input,
  document.baseURI,
  window.location.origin
);

if (parsed) {
  console.log(parsed.href);
} else {
  console.log("URL không thuộc chính sách cho phép.");
}
```

**Lưu ý quan trọng với base URL:** Nếu tài liệu chứa `<base href>`, `document.baseURI` có thể khác URL trang hiện tại. Khi chính sách đòi liên kết **cùng website** theo một quy tắc cố định, hãy chọn base được tin cậy, không lấy một base tùy ý từ dữ liệu ngoài.

### 10.2. Vì sao new URL tốt hơn tự nối chuỗi?

```javascript
const candidate = "../bai-hoc/html";
const resolved = new URL(
  candidate,
  "https://school.example.test/course/module/"
);

console.log(resolved.href);
// "https://school.example.test/course/bai-hoc/html"
```

`new URL()` xử lý quy tắc chuẩn về URL tương đối, path, hostname, scheme và cách chuẩn hóa. Tự viết `base + "/" + input` dễ sai với `../`, dấu hỏi, fragment, port hoặc scheme-relative URL.

### 10.3. URL API không thay thế chính sách bảo mật

```javascript
const url = new URL("javascript:void(0)");
console.log(url.protocol); // "javascript:"
```

`new URL()` có thể parse nhiều scheme, kể cả scheme **không được phép dùng theo nghiệp vụ**. Parse thành công chỉ chứng minh chuỗi có thể được biểu diễn bằng URL object; **không chứng minh nó nên được đưa vào `href` hoặc `src`**.

### 10.4. Dùng origin allowlist thay vì so chuỗi đầu URL

Giả sử ứng dụng chỉ tin `https://docs.example.test`:

```javascript
const expectedOrigin = "https://docs.example.test";
const candidate = new URL("https://docs.example.test/guide");

if (candidate.protocol === "https:" &&
    candidate.origin === expectedOrigin) {
  // URL thuộc origin đã cho phép.
}
```

Cách kiểm tra này không nhầm những hostname dài hơn có tiền tố giống nhau. Nếu cần cho phép subdomain, phải viết **quy tắc subdomain rõ ràng**, đồng thời cân nhắc việc mỗi subdomain có thật sự được tin hay không. Không coi mọi `*.example.test` là đáng tin chỉ vì chia sẻ hậu tố.

### 10.5. Origin hợp lệ chưa đủ nếu path có redirect

Ngay cả URL thuộc origin cho phép cũng có thể trỏ tới một endpoint redirect sang nơi khác. Ví dụ một website có trang `/redirect?to=...`, người dùng có thể tới origin khác **sau khi điều hướng**.

Vì vậy, nếu nghiệp vụ yêu cầu “chỉ mở tài liệu chính thức”, hãy kiểm tra **chức năng của đường dẫn và chính sách redirect phía server**. Không coi phép so sánh origin ở một bước là chứng minh mọi bước chuyển hướng tiếp theo đều an toàn.

## 11. Gán URL động vào DOM an toàn hơn

Khi cần tạo liên kết từ dữ liệu ngoài, nên:

1. Kiểm tra **kiểu dữ liệu và cú pháp**.
2. Parse bằng `new URL()` với base tin cậy.
3. Áp chính sách scheme, origin và điều kiện nghiệp vụ.
4. Tạo phần tử HTML native.
5. Gán nội dung văn bản qua `textContent`.
6. Chỉ gán thuộc tính URL **sau khi** kiểm tra qua chính sách.
7. Chỉ hiển thị hành động khi URL được chấp nhận.

Ví dụ:

```html
<div id="link-result"></div>
```

```javascript
const result = document.getElementById("link-result");

// Dữ liệu minh họa được giả định lấy từ API.
const externalData = {
  label: "Đọc tài liệu HTML",
  href: "https://docs.example.test/guide"
};

const safeUrl = parseAllowedLessonLink(
  externalData.href,
  document.baseURI,
  window.location.origin
);

if (result) {
  if (safeUrl) {
    const link = document.createElement("a");
    link.href = safeUrl.href;
    link.textContent = externalData.label;
    link.target = "_blank";
    link.rel = "noopener noreferrer";

    result.replaceChildren(link);
  } else {
    result.textContent = "Đường dẫn chưa được chấp nhận.";
  }
}
```

Ở đây, tên liên kết trở thành **text node**, không được parse như HTML; URL được kiểm tra scheme/origin riêng.

### 11.1. Chỉ dùng textContent chưa đủ nếu href chưa kiểm tra

```javascript
// Chỉ tên link được xử lý như văn bản;
// href vẫn có thể chứa scheme không phù hợp!
link.textContent = externalData.label;
link.href = externalData.href;
```

`textContent` bảo vệ **ngữ cảnh văn bản**. Nó **không kiểm tra scheme của một URL** được gán ở thuộc tính khác. Cần xử lý đúng **từng ngữ cảnh**.

### 11.2. Gán qua DOM property cũng cần kiểm tra

```javascript
// Gán DOM property không tự biến URL ngoài thành URL đáng tin.
anchor.href = untrustedUrl;
image.src = untrustedUrl;
iframe.src = untrustedUrl;
```

API DOM giúp tránh một số lỗi nối markup, nhưng **browser vẫn thực hiện hành vi của URL được gán**. Không nghĩ rằng tránh `innerHTML` đồng nghĩa mọi URL đều đã an toàn.

### 11.3. HTML escaping không tương đương URL allowlist

Nếu HTML được render trên server, phải **escape thuộc tính đúng cách** để dữ liệu không phá cú pháp HTML. Đồng thời vẫn phải **kiểm tra scheme và đích**: escape dấu nháy không biến `javascript:` thành HTTPS.

Hai trách nhiệm độc lập:

- **Output encoding** cho bối cảnh HTML/attribute.
- **URL policy** cho hành vi của giá trị được phép sử dụng.

## 12. CSP: lớp phòng vệ để giới hạn nguồn tải và hành vi

**Content Security Policy (CSP)** giúp trình duyệt thực thi một tập chính sách hạn chế một số nguồn tài nguyên và hành vi. Nó **không thay thế kiểm tra dữ liệu từ người dùng**, nhưng là lớp phòng vệ quan trọng.

Một policy minh họa, giả định mọi tài nguyên thiết yếu của trang nằm cùng origin và ảnh có thể lấy từ đối tác chính xác:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https://images.example.test; connect-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'self'
```

Ý nghĩa từng directive:

| Directive | Chức năng |
| --- | --- |
| `default-src` | Giá trị dự phòng cho **một số** fetch directive khi không khai báo riêng. |
| `script-src` | Hạn chế nguồn/hành vi script theo CSP. |
| `style-src` | Hạn chế nguồn và cách dùng style theo CSP. |
| `img-src` | Hạn chế nguồn ảnh. |
| `connect-src` | Hạn chế những kết nối do các API như fetch, WebSocket trong phạm vi CSP tương ứng. |
| `frame-src` | Hạn chế nguồn tài liệu có thể đưa vào iframe/frame ở trang này. |
| `object-src` | Hạn chế `object`, `embed` và cơ chế liên quan. |
| `base-uri` | Hạn chế URL được phép dùng bởi `base[href]`. |
| `form-action` | Hạn chế URL đích khi gửi form. |

**Chú ý:** `form-action` và `base-uri` **không mặc nhiên kế thừa `default-src`** như nhiều fetch directive. Nếu cần hạn chế form và base, **khai báo riêng** thay vì nghĩ default-src đủ.

### 12.1. Policy mẫu phải khớp trang thật

Nếu trang cần CSS inline hay script inline, policy `style-src 'self'` và `script-src 'self'` sẽ chặn một số cách dùng inline theo quy tắc CSP. Ví dụ policy trên được thiết kế cho tình huống **tài nguyên được phục vụ bằng file cùng origin**, không phải copy một cách nguyên xi vào trang chứa inline script/style.

Một sản phẩm thực cần rà soát script, stylesheet, font, ảnh, API, iframe và cơ chế vận hành rồi xây CSP phù hợp; tránh sửa CSP bằng cách thêm `'unsafe-inline'` quá rộng chỉ để hết lỗi.

### 12.2. frame-src không giống frame-ancestors

- `frame-src` giới hạn **trang hiện tại được nhúng những tài liệu nào**.
- `frame-ancestors` trên **phản hồi của tài liệu đích** giới hạn **những trang nào được phép nhúng tài liệu ấy**.

`frame-ancestors` được thực thi qua **CSP HTTP response header**, không dựa vào cách đặt nó trong thẻ meta CSP. Trong ngữ cảnh chống bị nhúng trái phép, máy chủ còn có thể dùng `X-Frame-Options` phù hợp với yêu cầu tương thích.

Không nhầm `frame-src 'none'` với chính sách “không cho ai nhúng trang của tôi”.

### 12.3. CSP không phải bộ lọc liên kết href tổng quát

CSP có thể hạn chế script, hình ảnh, khung, form và những nhóm request khác, nhưng **không nên giả định mọi cú nhấp vào `<a href>` sẽ bị chặn bởi default-src**. Một số cơ chế điều hướng có chính sách riêng với hỗ trợ trình duyệt khác nhau.

Với liên kết do người dùng cung cấp, vẫn phải **kiểm tra scheme/đích**, ngay cả khi ứng dụng đã có CSP.

### 12.4. Không thêm CORS vào CSP theo cảm tính

CSP quy định **nguồn tài nguyên trình duyệt được phép tải/sử dụng** theo các directive; CORS lại quyết định **trong những điều kiện nào trình duyệt cho mã ở origin này truy cập phản hồi từ origin khác**. Hai cơ chế khác nhau, không thay thế nhau.

## 13. CORS, Same-Origin Policy và mixed content

### 13.1. Cross-origin không có nghĩa request nào cũng bị chặn

Một trang có thể tải/hiển thị ảnh từ origin khác qua `img[src]` theo các điều kiện cho phép, nhưng script đọc dữ liệu ảnh qua Canvas có thể bị hạn chế.

Một trang có thể hiển thị iframe cross-origin, nhưng mã của trang cha không được tự do đọc DOM của iframe ấy. Còn `fetch()` tới API khác origin cần đáp ứng chính sách CORS phù hợp khi ứng dụng muốn đọc phản hồi.

| Trường hợp | Điều cần nhớ |
| --- | --- |
| `<img src="https://...">` | Ảnh có thể hiển thị cross-origin mà không có quyền đọc pixel bằng JS. |
| `fetch("https://api...")` | Quyền đọc response chịu các quy tắc CORS. |
| `<iframe src="https://...">` | Có thể nhúng tùy chính sách, nhưng DOM access bị Same-Origin Policy hạn chế. |
| `<script type="module" src="https://...">` | Module có yêu cầu CORS và MIME thích hợp. |
| `<form action="https://...">` | Đích submit cần chính sách ứng dụng và CSP form-action thích hợp; CORS không phải cơ chế tổng quát chặn HTML form gửi dữ liệu. |

**Không dùng `fetch(..., { mode: "no-cors" })` như cách “vượt CORS để đọc JSON”.** Response opaque không cho phép mã đọc tùy ý nội dung cần bảo vệ.

### 13.2. Mixed content trên trang HTTPS

Một trang HTTPS dùng URL `http:` cho tài nguyên phụ có thể gặp **mixed content**. Trình duyệt có các quy tắc nâng cấp/chặn tùy loại resource và điều kiện; nhiều tài nguyên chủ động như script bị chặn hoặc yêu cầu kênh bảo vệ.

Ví dụ:

```html
<!-- Không phù hợp cho trang HTTPS trong môi trường sản xuất. -->
<script src="http://cdn.example.test/app.js"></script>
```

Không dựa vào việc một số loại ảnh HTTP được tự nâng cấp sang HTTPS trong một số trình duyệt để coi mixed content là an toàn. Hãy dùng **URL HTTPS hợp lệ của nguồn tài nguyên** và kiểm tra server thật sự phục vụ HTTPS.

### 13.3. SRI khi nhúng script/stylesheet từ nguồn cố định

Với những tài nguyên tĩnh từ origin ngoài, **Subresource Integrity (SRI)** có thể giúp kiểm tra nội dung tải về khớp digest dự kiến.

```html
<!-- Ví dụ cú pháp; hash phải lấy từ đúng file thực tế. -->
<script
  src="https://cdn.example.test/library.js"
  integrity="sha384-HASH_THUC_TE_CUA_FILE"
  crossorigin="anonymous"
  defer></script>
```

`HASH_THUC_TE_CUA_FILE` chỉ là **placeholder minh họa, không phải digest hợp lệ**; cần thay bằng digest tính từ **nội dung tài nguyên đúng phiên bản**. Với tài nguyên cross-origin, cơ chế CORS phải phù hợp.

SRI không xác minh **độ tin cậy nghiệp vụ của URL**, không cho phép bỏ qua CSP và không thay kiểm tra mã nguồn trước khi triển khai.

## 14. Referrer, dữ liệu nhạy cảm và quyền riêng tư

Một liên kết ngoài có thể làm lộ một phần **URL của trang đang đứng** qua header `Referer` theo chính sách hiện hành. Cấu hình `referrerpolicy` giúp hạn chế thông tin gửi đi trong những request áp dụng.

```html
<a
  href="https://partner.example.test/guide"
  referrerpolicy="no-referrer"
  rel="noopener noreferrer"
  target="_blank">
  Mở hướng dẫn đối tác
</a>
```

Dùng `no-referrer` khi cần không gửi thông tin trang nguồn qua header referrer ở request tương ứng. Tuy nhiên, **nó không giấu URL đích khỏi máy chủ đích** và không làm máy chủ không thấy dữ liệu gửi tới chính nó.

### 14.1. Không đặt token bí mật trong query URL

Ví dụ **không nên đưa vào sản phẩm**:

```text
https://service.example.test/view?access_token=SECRET
```

URL có thể xuất hiện trong lịch sử trình duyệt, log server, ảnh chụp màn hình, công cụ giám sát hoặc thông tin referrer trong những điều kiện áp dụng.

Đối với dữ liệu nhạy cảm, cần thiết kế cơ chế xác thực và truyền tải đúng; không suy ra rằng dùng HTTPS hoặc `referrerpolicy` có thể xóa mọi rủi ro của bí mật nằm trong URL.

### 14.2. Link ngoài không phải lúc nào cũng cần target blank

Mở tab mới có thể hữu ích trong vài luồng, nhưng đôi khi người dùng muốn điều hướng bình thường và dùng nút Back. **Không bắt buộc mọi link ngoài phải mở tab mới**. Nếu mở tab mới, tên hoặc thông tin gần link nên giúp người dùng biết cách tương tác khi điều đó quan trọng.

### 14.3. Thuộc tính ping và cơ chế theo dõi

Một số liên kết có thể dùng cơ chế gửi yêu cầu phụ khi kích hoạt, chẳng hạn `ping` theo hỗ trợ trình duyệt. Nếu đang đánh giá trang có liên kết do CMS/đối tác tạo, cũng cần xem **các thuộc tính hoặc script tạo request theo dõi**, không chỉ URL đích `href`. Áp chính sách quyền riêng tư và sự đồng ý phù hợp.

## 15. URL nhận từ client rồi được server tải: thêm rủi ro khác

Giả sử người dùng nhập một URL ảnh và máy chủ của ứng dụng tự tải ảnh ấy để tạo thumbnail. Khi này, dữ liệu ngoài không chỉ tác động lên trình duyệt: nó còn quyết định **máy chủ của bạn sẽ gửi request tới đâu**.

Đây là một bối cảnh cần phòng vệ trước **Server-Side Request Forgery (SSRF)**. Nếu máy chủ chấp nhận URL tùy ý, có thể xuất hiện nguy cơ request tới địa chỉ nội bộ, tài nguyên nhạy cảm hoặc đích không được phép.

### 15.1. Những giới hạn server cần cân nhắc

- Chỉ cho phép **giao thức thực sự cần**, thường là HTTPS cho tài nguyên web bên ngoài.
- Kiểm tra hostname/origin hoặc dịch vụ đã cho phép theo nghiệp vụ.
- Đánh giá DNS resolution, địa chỉ IP, redirect và các trường hợp thay đổi đích, không chỉ chuỗi URL đầu vào.
- Hạn chế truy cập tới các vùng mạng hoặc dịch vụ nội bộ không được phép.
- Giới hạn kích thước response, thời gian request, số lần redirect và loại nội dung được chấp nhận.
- Xác minh tệp tải về theo chính sách, không chỉ tin extension hoặc header do bên ngoài cung cấp.
- Không dựa vào kiểm tra JavaScript phía client để bảo vệ server.
- Ghi log phù hợp và tránh lưu dữ liệu riêng tư không cần thiết.

### 15.2. Vì sao client-side allowlist không bảo vệ server?

Người dùng có thể gửi HTTP request trực tiếp tới endpoint server mà không chạy JavaScript của trang. Bất kỳ kiểm tra nào chỉ tồn tại trong hàm `parseAllowedLessonLink()` ở browser đều có thể bị bỏ qua.

**Quy tắc:** nơi nào trực tiếp tạo hành động nguy hiểm thì nơi đó phải thực hiện kiểm soát bắt buộc. Browser kiểm tra URL để tránh giao diện sai; server kiểm tra lại trước khi lưu, chuyển hướng hoặc fetch dữ liệu.

### 15.3. Redirect có thể làm đích cuối khác đích ban đầu

Một URL ban đầu trỏ tới host cho phép nhưng trả HTTP redirect tới đích khác. Khi máy chủ tự fetch URL, cần đánh giá **từng bước redirect và đích cuối** theo chính sách, không chỉ origin của URL đầu tiên.

Đây là nguyên tắc phòng vệ tổng quát; bài này không xây một trình tải URL server hoàn chỉnh vì việc đó đòi cơ chế mạng và quyền truy cập chuyên biệt.

## 16. Trang HTML hoàn chỉnh: liên kết an toàn, nội dung dự phòng và kiểm tra nâng cao

Ví dụ sau dùng HTML ngữ nghĩa để hiển thị một bài học. **Nội dung chính, liên kết cùng website và biểu mẫu tìm kiếm có sẵn từ HTML**. Một vùng nâng cấp bằng JavaScript cho phép người học thử nhập URL để xem nó có thuộc **chính sách HTTPS cùng origin hoặc origin tài liệu đối tác được chấp nhận** hay không.

Để giữ minh họa tập trung, đoạn JS **không tải URL từ người dùng**, không thực hiện POST, không chèn HTML tùy ý và **không tự điều hướng**. Nó chỉ hiện liên kết preview sau khi kiểm tra.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta
    name="description"
    content="Bài thực hành kiểm tra URL và ranh giới bảo mật trong HTML.">
  <title>Giới hạn URL và giao thức – WEB_HTML</title>

  <style>
    body {
      max-width: 50rem;
      margin-inline: auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.55;
    }

    label { display: block; margin-block: 0.5rem; }

    input, button { font: inherit; }

    input {
      max-width: 100%;
      width: 100%;
      box-sizing: border-box;
      padding: 0.55rem;
    }

    button { padding: 0.55rem 0.9rem; }

    a:focus-visible, input:focus-visible,
    button:focus-visible {
      outline: 3px solid #1463a3;
      outline-offset: 3px;
    }

    .note {
      border-inline-start: 3px solid #666;
      padding-inline-start: 1rem;
    }
  </style>
</head>

<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Các bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>URL và ranh giới bảo mật</h1>

    <p>
      Một URL chỉ nên được dùng trong thuộc tính HTML
      khi nó thuộc chính sách của tính năng.
    </p>

    <section aria-labelledby="references-title">
      <h2 id="references-title">Đường dẫn đã biết</h2>

      <ul>
        <li>
          <a href="/bai-hoc/html">
            Bài học HTML trong website
          </a>
        </li>
        <li>
          <a href="https://docs.example.test/guide"
             rel="noopener noreferrer"
             target="_blank">
            Hướng dẫn từ đối tác (mở tab mới)
          </a>
        </li>
      </ul>

      <p class="note">
        Các URL ví dụ cần được thay bằng đường dẫn
        đã triển khai và đối tác thực tế.
      </p>
    </section>

    <section aria-labelledby="search-title">
      <h2 id="search-title">Tìm bài học</h2>

      <form action="/tim-kiem" method="get">
        <label for="q">Từ khóa bài học</label>
        <input id="q"
               name="q"
               type="search"
               required>
        <button type="submit">Tìm kiếm</button>
      </form>

      <p>
        Biểu mẫu HTML vẫn có cơ chế submit khi
        JavaScript không chạy, nếu máy chủ có endpoint.
      </p>
    </section>

    <section id="url-preview-section"
             aria-labelledby="preview-title"
             hidden>
      <h2 id="preview-title">Thử chính sách URL</h2>

      <label for="candidate-url">URL muốn kiểm tra</label>
      <input
        id="candidate-url"
        type="url"
        placeholder="https://docs.example.test/guide"
        autocomplete="url">

      <button id="check-url" type="button">
        Kiểm tra URL
      </button>

      <p id="check-result" role="status"></p>

      <p>
        <a id="approved-link"
           href="/bai-hoc/html"
           target="_blank"
           rel="noopener noreferrer"
           hidden>
          Mở URL đã được chấp nhận (tab mới)
        </a>
      </p>
    </section>
  </main>

  <footer>
    <p>Ví dụ học về bảo mật URL trong HTML.</p>
  </footer>

  <script>
    function parseAllowedLink(raw) {
      if (typeof raw !== "string" || raw.trim() === "") {
        return null;
      }

      let url;

      try {
        url = new URL(raw, document.baseURI);
      } catch {
        return null;
      }

      const approvedOrigins = new Set([
        window.location.origin,
        "https://docs.example.test"
      ]);

      if (url.protocol !== "https:") return null;
      if (url.username || url.password) return null;
      if (!approvedOrigins.has(url.origin)) return null;

      return url;
    }

    const previewSection =
      document.getElementById("url-preview-section");
    const input = document.getElementById("candidate-url");
    const button = document.getElementById("check-url");
    const result = document.getElementById("check-result");
    const link = document.getElementById("approved-link");

    if (previewSection && input && button &&
        result && link) {
      button.addEventListener("click", () => {
        const url = parseAllowedLink(input.value);

        if (!url) {
          link.hidden = true;
          result.textContent =
            "URL không thuộc chính sách HTTPS/origin đã cho phép.";
          return;
        }

        link.href = url.href;
        link.hidden = false;
        result.textContent =
          "URL được chấp nhận theo chính sách ví dụ.";
      });

      previewSection.hidden = false;
    }
  </script>
</body>
</html>
```

### 16.1. Những điều đúng trong ví dụ

1. Trang có `lang="vi"`, `<title>`, `<main>`, `<h1>`, danh sách và form HTML có `<label>`.
2. Đường dẫn điều hướng nền tảng hiện diện **không cần JavaScript**.
3. Vùng kiểm tra URL được **ẩn cho đến khi script gắn handler**, nên khi script không chạy người dùng không gặp nút kiểm tra vô dụng.
4. Hàm kiểm tra chỉ chấp nhận **`https:` và origin đã khai báo**, không tự coi mọi HTTPS là nguồn phù hợp.
5. URL có userinfo bị từ chối theo chính sách minh họa.
6. URL được kiểm tra **trước khi gán vào `href`** của liên kết preview.
7. Thông báo kết quả được đặt bằng `textContent`, không dùng `innerHTML`.
8. Liên kết preview chỉ xuất hiện khi có URL được chấp nhận, và có tên rõ để dùng bằng bàn phím.
9. Script **không tự mở trang**. Người dùng quyết định có nhấn liên kết preview hay không.
10. Ví dụ **không xử lý redirect cuối** và không chứng minh đích HTTPS không có nội dung nguy hiểm; đó là ràng buộc ngoài phạm vi kiểm tra scheme/origin đơn giản.

### 16.2. Điều kiện để chạy ví dụ thực tế

- Phục vụ trang qua **HTTPS** để chính sách `url.protocol === "https:"` chấp nhận các URL cùng origin.
- Triển khai đường dẫn `/bai-hoc/html`, `/tim-kiem` và URL đối tác hợp lệ; các địa chỉ `example.test` trong bài chỉ là ví dụ.
- Nếu endpoint tìm kiếm nhận dữ liệu người dùng, **kiểm tra và mã hóa đầu ra phía server**.
- Nếu dự án áp CSP ngăn inline scripts hoặc styles, chuyển CSS và script ví dụ sang file cùng origin hoặc thiết kế CSP phù hợp.
- Không đưa bản demo thành cơ chế duy nhất bảo vệ URL ở server; client-side code có thể bị bỏ qua.

### 16.3. Khi JavaScript, mạng hoặc tài nguyên gặp lỗi

- Nếu script không chạy, vùng URL preview không xuất hiện; **nội dung bài, liên kết và form cơ sở vẫn còn**.
- Nếu website không có HTTPS, hàm kiểm tra theo chính sách ví dụ từ chối cả URL cùng origin HTTP; đây là hành vi chủ định và cần môi trường HTTPS khi dùng thực.
- Nếu URL đối tác không tải được hoặc trả lỗi, HTML không tự bảo đảm nội dung bên đích; người dùng vẫn có thể đọc phần giải thích trong trang.
- Khi CSS không tải, nhãn, heading, link và nút vẫn có ngữ nghĩa HTML.
- Khi màn hình hẹp hoặc công nghệ hỗ trợ được sử dụng, thứ tự DOM và tên điều khiển vẫn rõ; không phụ thuộc chỉ vào màu sắc để thông báo hợp lệ/không hợp lệ.

## 17. Kiểm thử bằng DevTools và bộ URL giả định

Trước khi dùng chính sách URL ở một tính năng thật, hãy thử **nhiều lớp dữ liệu khác nhau**, không chỉ một URL HTTPS đúng.

### 17.1. Bộ dữ liệu thử cho chính sách mẫu

Giả định website đang ở `https://school.example.test/bai-hoc/`; danh sách origin được phép gồm `https://school.example.test` và `https://docs.example.test`.

| Chuỗi đầu vào | Kỳ vọng theo chính sách ví dụ | Giải thích |
| --- | --- | --- |
| `/bai-hoc/html` | Chấp nhận | URL tương đối giải ra HTTPS cùng origin. |
| `https://docs.example.test/guide` | Chấp nhận | Đúng scheme và origin đối tác. |
| `https://docs.example.test:443/guide` | Chấp nhận | HTTPS port mặc định được chuẩn hóa. |
| `https://docs.example.test:8443/guide` | Từ chối | Origin khác do port. |
| `http://docs.example.test/guide` | Từ chối | Scheme HTTP không được phép. |
| `https://docs.example.test.evil.test/guide` | Từ chối | Hostname/origin khác. |
| `https://docs.example.test@other.example.test/guide` | Từ chối | Phần trước @ là userinfo, origin thực khác. |
| `javascript:void(0)` | Từ chối | Scheme không được phép. |
| `data:text/html,Demo` | Từ chối | Scheme data không được phép. |
| `blob:https://school.example.test/id` | Từ chối | Scheme blob không được phép, dù chuỗi có HTTPS bên trong. |
| `file:///tmp/example.html` | Từ chối | Scheme file không được phép. |
| `mailto:support@example.test` | Từ chối | Không thuộc chính sách liên kết tài liệu HTTPS; mailto cần chính sách riêng. |
| `//docs.example.test/guide` | Chấp nhận nếu base HTTPS | Scheme-relative URL giải ra origin đối tác cho phép. |
| `//other.example.test/guide` | Từ chối | Scheme-relative URL dẫn sang origin khác. |
| Chuỗi rỗng | Từ chối | Không có URL để xử lý. |
| Chuỗi URL sai cú pháp | Từ chối | `new URL()` ném lỗi và được bắt. |

**Đừng dùng tên hostname có tiền tố trông giống nhau làm bằng chứng chỉ qua mắt nhìn.** Hãy xem `url.hostname` và `url.origin` sau parse.

### 17.2. Thử các tình huống browser không giống một bộ lọc chuỗi

1. Mở DevTools, theo dõi `Network` trong khi chọn liên kết hoặc tải tài nguyên **tại môi trường thử nghiệm an toàn**.
2. Kiểm tra response, redirect, origin và URL cuối cùng; phân biệt URL ban đầu với URL đích.
3. Thử `<img>` với `src` và các ứng viên `srcset` từ danh sách có kiểm soát.
4. Với form, kiểm tra `action` và mọi `formaction` ở nút gửi; xem request thực gửi tới đâu.
5. Với iframe, kiểm tra `sandbox`, `title`, CSP `frame-src` và header `frame-ancestors` của tài liệu đích nếu có.
6. Xem tab Console để nhận biết CSP, CORS, mixed content và lỗi MIME; tránh kết luận tất cả đều là “URL sai”.
7. Tắt JavaScript và xác minh nội dung, đường điều hướng và chức năng nền tảng còn dùng được.
8. Dùng Tab/Shift+Tab và trình đọc màn hình nếu có, kiểm tra tên liên kết, nhãn trường và thông báo lỗi.
9. Thử mạng chậm/ngoại tuyến để xác minh UI không báo đã hoàn tất khi request thật đã thất bại.
10. Ghi trình duyệt, phiên bản, trạng thái cache và trường hợp thử; không chỉ ghi “đã kiểm thử URL”.

### 17.3. Quan sát URL thực bằng thuộc tính DOM

```javascript
const link = document.querySelector("a[href]");

if (link) {
  console.log({
    rawAttribute: link.getAttribute("href"),
    resolvedHref: link.href
  });
}
```

`getAttribute("href")` phản ánh **giá trị thuộc tính** (có thể là URL tương đối); `link.href` thường cung cấp URL được trình duyệt phân giải theo base. Hai chuỗi có thể khác nhau dù cùng biểu diễn một đích.

**Không ghi URL thật có token, thông tin cá nhân hay query nhạy cảm vào console/analytics.** Dùng dữ liệu giả khi làm bài thực hành.

## 18. Những lỗi thường gặp

| Sai lầm | Vì sao nguy hiểm hoặc không đúng | Cách sửa |
| --- | --- | --- |
| Chỉ kiểm tra URL bắt đầu bằng `https` | Có thể nhận chuỗi sai, không kiểm tra origin. | Parse bằng URL API rồi so scheme. |
| Dùng `startsWith("https://trusted.example")` | Hostname giả có cùng tiền tố có thể vượt qua phép thử chuỗi. | So `url.origin` chính xác. |
| Coi HTTPS nào cũng đáng tin | HTTPS không đảm bảo nội dung/đích được phê duyệt. | Thêm allowlist origin và quy tắc nghiệp vụ. |
| Tin rằng URL hợp lệ theo `type="url"` là URL an toàn | Kiểm tra cú pháp khác kiểm tra scheme/đích. | Validate ở client và bắt buộc ở server. |
| Đưa URL người dùng vào `href` không kiểm tra | Scheme/hành vi không mong muốn có thể được kích hoạt. | Parse và allowlist trước khi gán. |
| Cho rằng `textContent` đã bảo vệ cả href | Text escaping không kiểm tra URL của một thuộc tính khác. | Xử lý text và URL theo hai chính sách độc lập. |
| Chỉ lọc `javascript:` bằng regex chữ thường | Cách chuẩn hóa/biểu diễn URL có thể phức tạp. | Parse URL và chỉ cho phép scheme cụ thể. |
| Cho phép mọi `data:` vì dùng được với ảnh | Data URL có thể chứa các loại nội dung khác. | Từ chối mặc định; ngoại lệ theo MIME/bối cảnh đã kiểm tra. |
| Nhận `blob:` từ mọi nguồn như HTTPS public | Blob URL gắn với môi trường/vòng đời và không chứng minh nội dung an toàn. | Chỉ dùng object URL do ứng dụng quản lý. |
| Dùng `file:` để lấy file người dùng | Browser hạn chế truy cập file hệ thống; không phải cách upload. | Dùng input file và luồng upload. |
| Kiểm tra `img[src]` nhưng bỏ qua `srcset` | Trình duyệt có thể chọn URL khác từ srcset. | Xác thực mọi ứng viên. |
| Dùng `split(",")` để parse srcset của người dùng | Cú pháp có những trường hợp không đơn giản. | Sinh từ dữ liệu được kiểm soát hoặc dùng parser đúng. |
| Kiểm tra form[action] nhưng bỏ `formaction` | Nút submit có thể ghi đè URL đích. | Kiểm tra cả action và formaction. |
| Nghĩ POST tự mã hóa dữ liệu | POST không thay TLS/kiểm soát server. | Dùng HTTPS và bảo vệ xác thực/quyền phù hợp. |
| Nhúng iframe ngoài không có chính sách | Tạo bề mặt tương tác và phụ thuộc bên thứ ba. | Kiểm soát src, sandbox, CSP và quyền. |
| Dùng `allow-scripts allow-same-origin` mặc định cho iframe không đáng tin cùng origin | Có thể làm suy yếu cô lập. | Dùng sandbox chặt và origin tách biệt khi cần. |
| Cho HTML người dùng vào `srcdoc` không xử lý | HTML vẫn được parse thành tài liệu. | Sanitization/sandbox hoặc hiển thị text. |
| Nhầm `frame-src` với `frame-ancestors` | Một cái kiểm soát nhúng đi, một cái kiểm soát bị nhúng. | Cấu hình đúng bên phản hồi. |
| Dựa vào `default-src` để hạn chế mọi form/base | Các directive không tự kế thừa giống nhau. | Khai báo `form-action`, `base-uri` riêng. |
| Nghĩ CORS chặn mọi form gửi hoặc link ngoài | CORS chủ yếu liên quan quyền truy cập response trong các ngữ cảnh áp dụng. | Dùng allowlist đích, CSP form-action và chính sách ứng dụng. |
| Cho script HTTP vào trang HTTPS | Mixed content có thể bị chặn và không bảo vệ đường truyền. | Dùng HTTPS thực cho tài nguyên. |
| Tin origin ban đầu, bỏ qua redirect | Đích cuối có thể khác. | Kiểm soát redirect theo từng luồng nghiệp vụ. |
| Server tải URL người dùng chỉ dựa vào kiểm tra JS | Server có thể bị gọi trực tiếp và gặp SSRF. | Server-side URL/IP/redirect policy, giới hạn request. |
| Đưa bí mật vào query rồi trông cậy noreferrer | Bí mật có thể lộ qua nhiều kênh khác. | Không đưa secret vào URL nếu có thể. |
| Chỉ xem trang đúng bằng mắt | Link, nguồn tải hoặc tab mới có thể gây vấn đề khác. | Kiểm tra Network, bàn phím, screen reader và lỗi. |

## 19. Bài thực hành: đánh giá URL cho một cổng học HTML

**Bối cảnh giả định:** Một nền tảng học HTML có trang bài học ở `https://school.example.test`. Trang hiển thị liên kết tài liệu, hình ảnh minh họa, biểu mẫu phản hồi và một khung nội dung đối tác được phê duyệt. Dữ liệu đến từ nhiều nguồn, nên cần chính sách **khác nhau theo thuộc tính**.

Đề bài sử dụng các dữ kiện giả, không phải URL/tài khoản thật:

| Thành phần | Dữ liệu/giới hạn |
| --- | --- |
| Website chính | `https://school.example.test` |
| Đối tác tài liệu | `https://docs.example.test` |
| CDN hình ảnh | `https://images.example.test` |
| Trang tìm kiếm | `/tim-kiem` (GET) |
| Endpoint nhận phản hồi | `/phan-hoi` (POST) |
| Hình minh họa | `/images/dom.webp` hoặc nguồn ảnh CDN đã kiểm soát |
| Tài liệu ngoài được phép | Link HTTPS đến đúng `docs.example.test` |
| Nguồn iframe | Chỉ đối tác đã phê duyệt nếu sản phẩm thật có nhu cầu nhúng |
| Điều kiện lỗi | JS, ảnh hoặc máy chủ đối tác có thể không tải |
| Chính sách bí mật | Không đưa mật khẩu/token vào URL hoặc HTML không cần thiết |

### Phần A — Viết chính sách cho từng thuộc tính

1. Với `a[href]` của tài liệu học, cho phép HTTPS cùng origin và HTTPS từ đối tác tài liệu; không chấp nhận `javascript:` hoặc `data:`.
2. Với `img[src]`, cho phép path nội bộ hoặc URL ảnh HTTPS từ CDN đúng origin; từ chối `mailto:`, `tel:` và `file:`.
3. Với `img[srcset]`, sinh danh sách ứng viên từ **các URL ảnh đã được kiểm tra**, không cho nhập raw srcset từ người dùng nếu chưa có parser đúng.
4. Với `form[action]`, dùng endpoint chính xác `/phan-hoi` trên website; không cho dữ liệu ngoài thay endpoint.
5. Với các nút submit, rà soát `formaction` để không ghi đè endpoint sang origin ngoài.
6. Với `iframe[src]`, chỉ chấp nhận nguồn đã thỏa thuận, thêm `title`, sandbox và CSP phù hợp; có liên kết mở tài liệu ở ngoài iframe khi cần.
7. Đặt `rel="noopener"` khi chủ ý mở tab mới; cân nhắc `noreferrer` theo yêu cầu quyền riêng tư.
8. Thiết kế liên kết và nội dung cơ bản vẫn dùng được khi JS không chạy.

### Phần B — Viết hàm kiểm tra URL

Tạo hàm `checkSourceUrl(raw, allowedOrigins, base)` với các yêu cầu:

1. Kiểm tra raw là chuỗi không rỗng.
2. Dùng `new URL(raw, base)` và xử lý trường hợp lỗi.
3. Chỉ chấp nhận `https:` cho tài nguyên ngoài.
4. Từ chối URL có `username` hoặc `password`.
5. So `URL.origin` chính xác với danh sách cho phép.
6. Trả về URL đã parse hoặc null, **không trả về URL gốc chưa kiểm tra**.
7. Không để hàm này tự fetch URL hoặc chuyển trang.
8. Nêu vì sao server vẫn phải kiểm tra lại trước khi sử dụng dữ liệu trong một request server.

### Phần C — Kiểm tra các giá trị thử

Với chính sách link chỉ chấp nhận HTTPS từ `school.example.test` và `docs.example.test`, hãy dự đoán:

```text
/bai-hoc/html
https://docs.example.test/guide
https://docs.example.test:8443/guide
http://docs.example.test/guide
https://docs.example.test.evil.test/guide
//docs.example.test/guide
javascript:void(0)
data:text/html,Example
mailto:contact@example.test
file:///tmp/test.html
```

Giải thích từng trường hợp dựa trên **scheme + origin sau parse**, không chỉ nhìn chuỗi.

### Phần D — Biểu mẫu và iframe

1. Tạo form HTML có `<label>`, `name`, `method="post"` và `action="/phan-hoi"`.
2. Giải thích vì sao không đặt email nhạy cảm trong query URL nếu có thể tránh.
3. Nếu có nút “Gửi bản nháp”, chỉ định endpoint nội bộ phù hợp và xác minh `formaction`.
4. Tạo một khung iframe đối tác minh họa với `title` rõ, `sandbox` hợp lý và liên kết dự phòng ra ngoài khung.
5. Giải thích vì sao `allow-scripts` và `allow-same-origin` phải được cân nhắc riêng.
6. Đề xuất `Content-Security-Policy` có `form-action`, `base-uri`, `object-src`, `frame-src` phù hợp.
7. Nêu giới hạn của CSP đối với việc kiểm tra một liên kết `a[href]` do dữ liệu ngoài sinh ra.

### Phần E — Thử lỗi và khả năng tiếp cận

1. Tắt JavaScript, xem các liên kết nội bộ và form HTML có còn dùng được không.
2. Chặn ảnh CDN, xác nhận `alt` mô tả đủ nội dung.
3. Chặn iframe đối tác, bảo đảm vẫn có **liên kết hoặc nội dung thay thế bằng chữ**.
4. Thử `target="_blank"` bằng bàn phím, ghi rõ đích mở tab mới khi phù hợp.
5. Dùng DevTools Network/Console để phân biệt 404, CSP, CORS và mixed content.
6. Ghi lại bước tái hiện, trình duyệt, URL thử và trạng thái; không ghi dữ liệu bí mật thật.
7. Kiểm tra thông báo kết quả URL bằng trình đọc màn hình ở vùng `role="status"`.

### Gợi ý tự đối chiếu

Một chính sách thử nghiệm cho link có thể như sau:

```javascript
function checkSourceUrl(raw, allowedOrigins, base) {
  if (typeof raw !== "string" || !raw.trim()) {
    return null;
  }

  let url;
  try {
    url = new URL(raw, base);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (url.username || url.password) return null;
  if (!allowedOrigins.includes(url.origin)) return null;

  return url;
}

const allowedLinkOrigins = [
  "https://school.example.test",
  "https://docs.example.test"
];

const tested = checkSourceUrl(
  "https://docs.example.test/guide",
  allowedLinkOrigins,
  "https://school.example.test/bai-hoc/"
);

console.log(tested?.href ?? "REJECTED");
```

**Phạm vi:** hàm này chỉ kiểm tra link HTTPS theo danh sách origin chính xác; **không tự ngăn redirect sau đó, không kiểm tra nội dung tài liệu bên đích và không thay validation phía server**. Với ảnh hoặc iframe, tạo chính sách riêng chứ không dùng chung mọi origin một cách tùy tiện.

### Câu hỏi tự kiểm tra

1. `href`, `src` và `action` có cùng một hành vi mạng không?
2. Scheme/protocol khác origin thế nào?
3. Vì sao `https://docs.example.test.evil.test` không phải origin `https://docs.example.test`?
4. URL bắt đầu bằng `//` là path nội bộ hay scheme-relative URL?
5. `type="url"` có tự loại URL không được doanh nghiệp cho phép không?
6. Vì sao `javascript:` nên bị từ chối trong link do người dùng tạo?
7. `data:` và `blob:` khác URL HTTPS từ server thế nào?
8. Vì sao không thể tin `file:` để website đọc file trên máy người dùng?
9. `srcset` khác `src` về số lượng ứng viên URL ra sao?
10. `formaction` có thể tác động lên `form[action]` thế nào?
11. `method="post"` có thay thế HTTPS không?
12. `sandbox` trên iframe nhằm mục đích gì?
13. `srcdoc` có phải một URL HTTPS không, và có an toàn mặc định không?
14. CSP `form-action` khác `default-src` ở điểm nào?
15. CSP `frame-src` khác `frame-ancestors` thế nào?
16. CORS có ngăn mọi điều hướng link hoặc form HTML tới origin ngoài không?
17. Khi `new URL()` không ném lỗi, đã đủ cơ sở gán vào href chưa?
18. Vì sao `textContent` không đủ để bảo vệ một href chưa được kiểm tra?
19. Nếu máy chủ tải URL người dùng gửi, cần xem xét nguy cơ nào?
20. Khi mạng và JavaScript lỗi, nội dung nào trên trang vẫn phải dùng được?

**Đối chiếu nhanh:** (1) Không, mỗi thuộc tính có hành vi riêng. (2) Scheme là loại cơ chế, origin là bộ ba scheme/host/port. (3) Hostname khác. (4) Scheme-relative URL. (5) Không. (6) Có thể gắn với thực thi script trong ngữ cảnh điều hướng. (7) Dữ liệu inline và object URL có vòng đời/ngữ nghĩa khác nguồn server HTTPS. (8) Ranh giới file và quyền của trình duyệt. (9) Srcset có nhiều URL ứng viên. (10) Nút submit có thể ghi đè endpoint. (11) Không. (12) Áp hạn chế lên tài liệu nhúng. (13) Không; đó là chuỗi HTML được parse, cần sandbox và xử lý tin cậy. (14) Form-action phải khai báo rõ, không lấy default-src làm fallback tự động. (15) Frame-src giới hạn nguồn trang được nhúng; frame-ancestors giới hạn trang nào được nhúng tài liệu đích. (16) Không. (17) Chưa, còn scheme/origin và nghiệp vụ. (18) Text và URL là hai ngữ cảnh độc lập. (19) SSRF, redirect/IP/timeout và kiểm tra server. (20) Heading, nội dung thiết yếu, liên kết và form native phù hợp.

## 20. Ghi nhớ và vận dụng

- **Thuộc tính HTML nhận URL là những điểm ranh giới khác nhau**: `href` điều hướng, `src` tải tài nguyên, `action__/`formaction` gửi form, `iframe[src]` nhúng tài liệu và `base[href]` ảnh hưởng cách phân giải URL tương đối.
- Không mặc nhiên chấp nhận mọi scheme. **`https:` thường là lựa chọn mặc định cho tài nguyên web**, nhưng vẫn cần xét **origin, đích cuối và mục đích nghiệp vụ**. `javascript:`, `data:`, `blob:` và `file:` cần chính sách riêng và thường bị từ chối trong URL ngoài thông thường.
- **Dùng `new URL()` để parse và chuẩn hóa**, rồi so `protocol`, `origin` và điều kiện liên quan. Không tin phép kiểm tra `startsWith()` hoặc giá trị đã vượt `type="url"`.
- **Dữ liệu ngoài phải được xử lý theo đúng ngữ cảnh**: `textContent` cho văn bản, URL allowlist cho thuộc tính URL, output encoding khi tạo HTML trên server. Tránh chèn HTML không tin cậy vào `innerHTML` hoặc `srcdoc`.
- Dùng `rel="noopener"`, `referrerpolicy`, **CSP** và `sandbox` để giảm rủi ro cụ thể, nhưng **không thay thế validation hoặc phân quyền phía máy chủ**.
- Phân biệt **CSP, CORS, Same-Origin Policy, mixed content và SSRF**; mỗi cơ chế bảo vệ một phạm vi khác nhau. Đặc biệt, nếu server tự tải URL do người dùng nhập, cần kiểm soát server-side và redirect.
- Kiểm tra **mọi URL có thể được trình duyệt dùng**, gồm các ứng viên `srcset`, nút `formaction`, tài nguyên trong CSS và nội dung được script thêm.
- Khi URL đối tác lỗi, font/ảnh không tải hoặc JavaScript bị tắt, **HTML cơ bản vẫn cần có nội dung đúng ngữ nghĩa, liên kết rõ ràng, biểu mẫu có nhãn và phương án dự phòng**.

### Tài liệu tham khảo kỹ thuật

- [HTML Standard – Links và thuộc tính liên quan](https://html.spec.whatwg.org/multipage/links.html).
- [URL Standard – Parsing, serialization và origin](https://url.spec.whatwg.org/).
- [MDN – URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL).
- [MDN – Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy).
- [MDN – Mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content).
- [MDN – Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP).
- [MDN – iframe](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe).
- [OWASP – Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html).
- [OWASP – Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

Khi nhận một URL ngoài, hãy xác định **thuộc tính nào sử dụng nó, trình duyệt sẽ làm gì, chính sách nguồn nào cho phép và người dùng còn đường dự phòng nào nếu tải thất bại**. Một URL có cú pháp hợp lệ chưa phải URL phù hợp; ranh giới bảo mật đúng bắt đầu từ **hành vi và ngữ cảnh**, rồi được thực thi bằng HTML, JavaScript và kiểm soát server nhất quán.

