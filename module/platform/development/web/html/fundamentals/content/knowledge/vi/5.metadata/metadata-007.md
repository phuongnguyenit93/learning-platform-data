# Khai báo JSON-LD bằng `script type="application/ld+json"` và đối chiếu với nội dung hiển thị

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích JSON-LD là gì, vì sao nó được đặt trong phần tử `script` có `type="application/ld+json"` và khác thế nào với nội dung HTML hiển thị.
- Viết một khối JSON-LD hợp lệ để mô tả trang nội dung bằng từ vựng Schema.org.
- Phân biệt các khóa `@context`, `@type`, `@id` và các thuộc tính mô tả thực thể như `headline`, `datePublished`, `author`.
- Đối chiếu dữ liệu có cấu trúc với tiêu đề, tác giả, ngày xuất bản và thông tin thực sự được người dùng nhìn thấy.
- Nhận ra các lỗi cú pháp JSON, khai báo sai loại thực thể, thông tin mâu thuẫn hoặc dữ liệu không có trên trang.
- Kiểm tra JSON-LD và duy trì nội dung có ích khi JavaScript, CSS hay tài nguyên mạng tải chậm hoặc gặp lỗi.

## 1. JSON-LD có vai trò gì trong metadata của trang HTML?

HTML có ngữ nghĩa cho phép người dùng, trình đọc màn hình và trình duyệt hiểu một trang gồm những thành phần nào: `h1` là tiêu đề chính, `article` chứa bài viết, `time` biểu diễn thời điểm, `a` tạo liên kết. Tuy nhiên, riêng những thẻ đó không luôn nói rõ một nhóm dữ liệu là một **bài báo**, **tác giả**, **đơn vị phát hành** hay **đường dẫn phân cấp**.

**JSON-LD** là viết tắt của *JavaScript Object Notation for Linked Data*. Đây là một cách biểu diễn **dữ liệu có cấu trúc** bằng JSON, có thêm ngữ cảnh và định danh để gắn ý nghĩa cho các thuộc tính. Trên website, JSON-LD thường mô tả thông tin mà trang đã thể hiện, giúp các hệ thống xử lý dữ liệu, bao gồm một số công cụ tìm kiếm, nhận biết thực thể và mối quan hệ.

Ví dụ tối giản:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "5 điều cần kiểm tra trước khi thuê phòng"
}
</script>
```

Trong ví dụ:

- `script` là phần tử HTML chứa một khối dữ liệu.
- `type="application/ld+json"` thông báo rằng phần nội dung là JSON-LD, **không phải chương trình JavaScript để thực thi**.
- `@context` chọn ngữ cảnh/từ vựng để giải thích tên thuộc tính, ở đây là Schema.org.
- `@type` xác định loại thực thể đang mô tả: `Article`.
- `headline` là tên tiêu đề của bài viết theo từ vựng đó.

JSON-LD **không tự vẽ nội dung ra màn hình**. Người dùng không nhìn thấy `headline` chỉ vì JSON-LD khai báo nó. Bản thân trang vẫn cần `h1`, văn bản, ảnh, liên kết và các phần tử HTML có ngữ nghĩa tương ứng.

> Nguyên tắc xuyên suốt: **JSON-LD mô tả trung thực nội dung của trang; nó không thay thế nội dung người dùng đọc được.**

## 2. Vì sao dùng `script type="application/ld+json"`?

`<script>` không chỉ dùng để chạy JavaScript. Theo cơ chế phân tích HTML, khi giá trị `type` không phải loại mã JavaScript được thực thi, nội dung có thể được trình duyệt xử lý như **khối dữ liệu** (*data block*). Với `application/ld+json`, trình duyệt giữ nội dung trong DOM để các hệ thống quan tâm có thể đọc nó nhưng không chạy những dòng JSON như mã JavaScript.

Một tài liệu hoàn chỉnh có thể đặt khối JSON-LD trong `head`:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>5 điều cần kiểm tra trước khi thuê phòng</title>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "Article",
      "headline": "5 điều cần kiểm tra trước khi thuê phòng"
    }
    </script>
  </head>
  <body>
    <main>
      <article>
        <h1>5 điều cần kiểm tra trước khi thuê phòng</h1>
        <p>Danh sách những việc nên hỏi và kiểm tra trước khi ký hợp đồng.</p>
      </article>
    </main>
  </body>
</html>
```

Đặt trong `head` thường tiện cho việc quản lý metadata, nhưng JSON-LD cũng có thể xuất hiện trong `body` của tài liệu HTML. Vị trí không làm JSON-LD trở thành nội dung hiển thị. Khối JSON-LD nhúng trực tiếp không cần `src`, `async` hay `defer` để chạy, bởi mục tiêu của nó là chứa dữ liệu, không phải thực thi chương trình.

Trình duyệt vẫn xây dựng DOM từ HTML. Nó không có nghĩa vụ tự diễn giải `Article` hay chuyển JSON-LD thành giao diện. Các bộ xử lý JSON-LD và công cụ tìm kiếm có quy tắc riêng về dữ liệu nào chúng đọc và sử dụng.

### Phân biệt các lớp thông tin

| Thành phần trong HTML | Công dụng | Ví dụ |
| --- | --- | --- |
| `<title>` | Tên tài liệu, thường xuất hiện ở tab trình duyệt. | `<title>5 điều cần kiểm tra trước khi thuê phòng</title>` |
| `<meta name="description">` | Mô tả ngắn về tài liệu. | `<meta name="description" content="Hướng dẫn kiểm tra phòng trước khi thuê.">` |
| `<h1>`, `<p>`, `<time>` | Nội dung có ngữ nghĩa để người dùng đọc và tương tác. | `<h1>5 điều cần kiểm tra...</h1>` |
| `<script type="application/ld+json">` | Dữ liệu có cấu trúc dành cho bộ xử lý thích hợp. | `{"@type":"Article"}` |
| `<script src="/app.js" defer>` | Tải và chạy mã JavaScript, nếu được phép và tải thành công. | Mã thêm tương tác vào giao diện. |

Một trang có thể dùng đồng thời tất cả thành phần trên. Chúng có vai trò khác nhau và không thay thế lẫn nhau.

## 3. Cấu trúc một khối JSON-LD hợp lệ

JSON-LD dựa trên cú pháp JSON. Đối với cách nhúng phổ biến trong HTML, nội dung phải là dữ liệu JSON hợp lệ:

- Tên thuộc tính và chuỗi dùng **dấu ngoặc kép** `"..."`, không dùng dấu nháy đơn cho cú pháp JSON.
- Dùng dấu phẩy giữa các cặp khóa–giá trị, nhưng **không** đặt dấu phẩy sau phần tử cuối.
- JSON không có chú thích kiểu `// ...` hay `/* ... */`.
- Các giá trị có thể là chuỗi, số, boolean, `null`, đối tượng hoặc mảng; kiểu dữ liệu còn phải phù hợp với từ vựng đang dùng.
- Nếu chuỗi chứa dấu `"` hoặc ký tự điều khiển, phải escape đúng cú pháp JSON.

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "5 điều cần kiểm tra trước khi thuê phòng",
  "inLanguage": "vi",
  "datePublished": "2026-12-01",
  "author": {
    "@type": "Organization",
    "name": "Ban biên tập Nhà Trọ Ví dụ"
  }
}
```

Giải thích các trường quan trọng:

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `@context` | Chỉ ra ngữ cảnh để hiểu thuật ngữ JSON-LD. | Với ví dụ Schema.org thường dùng `https://schema.org`. |
| `@type` | Loại thực thể được mô tả. | Chọn loại phù hợp nội dung thực, ví dụ `Article` hoặc `BreadcrumbList`. |
| `@id` | Định danh thực thể dưới dạng IRI/URL trong đồ thị dữ liệu liên kết. | **Không phải** thuộc tính HTML `id`; nếu dùng nên chọn định danh ổn định. |
| `headline` | Tiêu đề bài viết. | Phải phản ánh tiêu đề bài hiển thị. |
| `datePublished` | Thời điểm phát hành bài viết. | Dùng định dạng ngày/giờ chuẩn phù hợp, ví dụ `2026-12-01`. |
| `author` | Người hoặc tổ chức viết bài. | Có thể là một đối tượng lồng với `@type` và `name`. |
| `url` | URL của thực thể được mô tả. | Ưu tiên URL tuyệt đối, chính xác. |

Trong JSON-LD, `@id` như `https://example.org/bai-viet/101#article` giúp nhận diện một thực thể dữ liệu. Nó **không** yêu cầu phải có phần tử HTML mang `id="article"`. Đây là hai cơ chế định danh khác nhau; tránh nhầm với liên kết vị trí kiểu `href="#muc-noi-dung"`.

Một tài liệu có thể chứa nhiều thực thể liên quan bằng `@graph` hoặc nhiều khối JSON-LD riêng, nhưng mỗi thực thể vẫn phải được khai báo đúng và tránh những phiên bản thông tin mâu thuẫn.

## 4. Ví dụ đầy đủ: bài hướng dẫn thuê phòng

Giả sử trang `https://example.org/cam-nang/kiem-tra-phong` xuất bản một bài hướng dẫn với các dữ kiện **giả định**:

- Tiêu đề: “5 điều cần kiểm tra trước khi thuê phòng”.
- Tóm tắt: “Các bước kiểm tra chi phí, hiện trạng phòng và điều khoản hợp đồng trước khi thuê.”
- Tác giả: “Ban biên tập Nhà Trọ Ví dụ”.
- Ngày xuất bản: 01/12/2026.

Một cách viết nhất quán là:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>5 điều cần kiểm tra trước khi thuê phòng | Nhà Trọ Ví dụ</title>
    <meta name="description"
          content="Các bước kiểm tra chi phí, hiện trạng phòng và điều khoản hợp đồng trước khi thuê.">
    <link rel="canonical"
          href="https://example.org/cam-nang/kiem-tra-phong">

    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "Article",
      "url": "https://example.org/cam-nang/kiem-tra-phong",
      "mainEntityOfPage": "https://example.org/cam-nang/kiem-tra-phong",
      "headline": "5 điều cần kiểm tra trước khi thuê phòng",
      "description": "Các bước kiểm tra chi phí, hiện trạng phòng và điều khoản hợp đồng trước khi thuê.",
      "inLanguage": "vi",
      "datePublished": "2026-12-01",
      "author": {
        "@type": "Organization",
        "name": "Ban biên tập Nhà Trọ Ví dụ"
      },
      "publisher": {
        "@type": "Organization",
        "name": "Nhà Trọ Ví dụ"
      }
    }
    </script>
  </head>

  <body>
    <header>
      <a href="/">Trang chủ</a>
      <nav aria-label="Điều hướng chính">
        <a href="/cam-nang">Cẩm nang thuê phòng</a>
      </nav>
    </header>

    <main>
      <article>
        <h1>5 điều cần kiểm tra trước khi thuê phòng</h1>
        <p>
          Các bước kiểm tra chi phí, hiện trạng phòng và điều khoản
          hợp đồng trước khi thuê.
        </p>
        <p>
          Tác giả: Ban biên tập Nhà Trọ Ví dụ.
          Xuất bản: <time datetime="2026-12-01">01/12/2026</time>.
        </p>

        <h2>Những điều nên kiểm tra</h2>
        <ol>
          <li>Hỏi rõ giá thuê và tổng chi phí hàng tháng.</li>
          <li>Kiểm tra các thiết bị, điện và nước.</li>
          <li>Ghi nhận hiện trạng tường, cửa và khóa.</li>
          <li>Đọc điều khoản hợp đồng và tiền cọc.</li>
          <li>Kiểm tra lối thoát hiểm và an toàn cơ bản.</li>
        </ol>
      </article>
    </main>
  </body>
</html>
```

Đây là dữ liệu minh họa, không phải thông tin về phòng cho thuê thật. Khi áp dụng vào một website, cần thay tên, URL, ngày tháng, tác giả và nội dung bằng dữ kiện đúng của **trang đang xuất bản**.

### Đối chiếu hai lớp nội dung

| Thông tin | Trong HTML hiển thị | Trong JSON-LD | Kết quả |
| --- | --- | --- | --- |
| Loại nội dung | Bài viết trong `article` với tiêu đề và các mục hướng dẫn. | `"@type": "Article"` | Phù hợp ngữ nghĩa. |
| Tiêu đề | `<h1>5 điều cần kiểm tra trước khi thuê phòng</h1>` | `"headline": "5 điều cần kiểm tra trước khi thuê phòng"` | Trùng nội dung. |
| Tóm tắt | Đoạn văn đầu của bài. | `description` cùng nội dung. | Nhất quán. |
| Tác giả | “Ban biên tập Nhà Trọ Ví dụ”. | `author.name` cùng tên. | Nhất quán. |
| Ngày xuất bản | `<time datetime="2026-12-01">01/12/2026</time>` | `"datePublished": "2026-12-01"` | Cùng ngày, khác cách trình bày. |
| URL | Đường dẫn chính tắc (canonical) trong `head`. | `url` và `mainEntityOfPage` cùng URL. | Cùng trang đích. |

**Nhất quán về ý nghĩa** là yêu cầu quan trọng hơn việc biểu diễn hoàn toàn giống nhau. Ví dụ, người dùng thấy `01/12/2026` còn JSON-LD dùng `2026-12-01` là hợp lý vì hai chuỗi cùng biểu diễn một ngày. Ngược lại, nếu HTML cho biết ngày 01/12 mà JSON-LD khai báo ngày 03/12, cần xác định và sửa nguồn dữ liệu bị sai.

## 5. Đối chiếu JSON-LD với nội dung hiển thị: làm như thế nào?

Dữ liệu có cấu trúc thường được dùng để mô tả thực thể **trên trang hiện tại**, nên cần gắn với thông tin có thật và có thể kiểm tra từ trang. Điều này đặc biệt quan trọng khi trang giới thiệu bất động sản, phòng thuê hoặc nội dung có giá, địa điểm, trạng thái sẵn có: thông tin sai lệch có thể gây hiểu nhầm cho người dùng.

### Quy trình đối chiếu

1. **Xác định thực thể chính**: trang là bài hướng dẫn (`Article`), trang giới thiệu tổ chức, hay một kiểu nội dung khác? Chỉ chọn `@type` có ý nghĩa phù hợp.
2. **Đọc nội dung người dùng thấy**: ghi nhận tiêu đề, mô tả, tác giả, thời điểm, hình ảnh và những thuộc tính khác đang hiển thị.
3. **Đọc JSON-LD**: so `headline`, `description`, `author`, `datePublished`, `url`, ... với nội dung trang và nguồn dữ liệu chính.
4. **Kiểm tra tính đúng của dữ kiện**: tránh thêm nhận xét, điểm đánh giá, ưu đãi, giá hoặc tác giả không có thật chỉ nhằm làm metadata trông phong phú hơn.
5. **Kiểm tra thay đổi theo thời gian**: nếu bài viết chỉnh sửa, giá/khả dụng thay đổi hoặc URL chuyển địa chỉ, cập nhật đồng bộ nội dung liên quan và metadata.
6. **Kiểm thử trên trang đã phát hành**: mã nguồn được sinh trên máy chủ, HTML mà trình duyệt nhận được và DOM sau khi chạy JavaScript có thể khác nhau.

### Ví dụ thông tin mâu thuẫn

```html
<h1>5 điều cần kiểm tra trước khi thuê phòng</h1>
<p>Xuất bản: <time datetime="2026-12-01">01/12/2026</time></p>

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "10 mẹo săn căn hộ giá rẻ",
  "datePublished": "2026-11-25"
}
</script>
```

JSON ở đây **hợp lệ về cú pháp**, nhưng `headline` và `datePublished` không phản ánh bài viết hiển thị. Cần sửa JSON-LD theo dữ liệu thực tế hoặc sửa nội dung HTML nếu chính nội dung hiển thị đang sai. Không thể giải quyết bằng cách chỉ kiểm tra JSON parser.

### Dùng cùng nguồn dữ liệu khi dựng trang

Nếu ứng dụng lưu bài viết dưới dạng một bản ghi chứa `title`, `summary`, `publishedAt` và `author`, phần giao diện và JSON-LD nên cùng lấy từ bản ghi đó. Điều này hạn chế lỗi do người phát triển sửa nội dung hiển thị nhưng quên cập nhật dữ liệu có cấu trúc.

Ví dụ về luồng dữ liệu:

```text
Bản ghi bài viết
  ├─ title        → <h1>...</h1>            → headline
  ├─ summary      → <p>...</p>              → description
  ├─ publishedAt  → <time datetime="...">   → datePublished
  └─ author       → dòng tác giả hiển thị   → author.name
```

Nếu trang được dựng bằng JavaScript phía trình duyệt, cần lưu ý trình thu thập dữ liệu có thể không xử lý mọi nội dung động giống trình duyệt của người dùng. Đối với thông tin cốt lõi, sinh HTML và JSON-LD đồng bộ ở phía máy chủ hoặc trong bản HTML được dựng sẵn thường giúp kiểm tra và truy cập dễ hơn. Cách này cũng giữ nội dung đọc được khi JavaScript chưa chạy.

## 6. Chọn loại dữ liệu phù hợp và không suy diễn tính năng tìm kiếm

Schema.org cung cấp nhiều loại thực thể và thuộc tính. Một vài ví dụ thường gặp:

| Nội dung trang | Loại dữ liệu có thể cân nhắc | Điều phải kiểm tra |
| --- | --- | --- |
| Bài viết hướng dẫn | `Article` | Tiêu đề, ngày, tác giả và nội dung bài. |
| Cấu trúc đường dẫn phân cấp | `BreadcrumbList` | Các cấp đường dẫn đúng và nhất quán với điều hướng thật. |
| Trang giới thiệu một tổ chức | `Organization` | Tên, website và những thông tin tổ chức thực tế. |
| Trang mô tả một địa điểm lưu trú | Một loại phù hợp trong hệ phân loại địa điểm/lưu trú | Mô hình hóa đúng thực thể; không tự giả định được hỗ trợ một tính năng hiển thị đặc biệt. |

**Schema.org có định nghĩa một loại dữ liệu không có nghĩa công cụ tìm kiếm bắt buộc hỗ trợ kiểu hiển thị đặc biệt cho loại đó.** Mỗi hệ thống có phạm vi hỗ trợ, điều kiện và chính sách riêng. Dữ liệu có cấu trúc hợp lệ cũng không bảo đảm trang sẽ xuất hiện với kết quả tìm kiếm phong phú (*rich result*).

### Ví dụ bổ sung: `BreadcrumbList`

Giả sử trang có đường dẫn phân cấp hiển thị:

```html
<nav aria-label="Đường dẫn">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/cam-nang">Cẩm nang</a></li>
    <li aria-current="page">Kiểm tra phòng</li>
  </ol>
</nav>
```

Ta có thể mô tả cùng thứ tự bằng JSON-LD:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {
      "@type": "ListItem",
      "position": 1,
      "name": "Trang chủ",
      "item": "https://example.org/"
    },
    {
      "@type": "ListItem",
      "position": 2,
      "name": "Cẩm nang",
      "item": "https://example.org/cam-nang"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "name": "Kiểm tra phòng",
      "item": "https://example.org/cam-nang/kiem-tra-phong"
    }
  ]
}
</script>
```

Danh sách hiển thị và JSON-LD cùng có ba cấp theo đúng thứ tự. Phần tử `nav` và các liên kết giúp **người dùng** điều hướng; JSON-LD giúp **bộ xử lý dữ liệu có cấu trúc** nhận biết thứ tự các cấp. Nếu đường dẫn thật thay đổi, hai phần này cần được cập nhật cùng nhau.

## 7. Những lỗi thường gặp khi nhúng JSON-LD

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `type="text/javascript"` để chứa JSON-LD. | Trình duyệt coi nội dung là JavaScript; dữ liệu JSON thuần có thể gây lỗi thực thi. | Dùng đúng `type="application/ld+json"`. |
| Dùng dấu nháy đơn, chú thích hoặc dấu phẩy thừa. | Nội dung không phải JSON hợp lệ; parser JSON có thể báo lỗi. | Tạo JSON hợp lệ và kiểm tra bằng JSON parser. |
| Chỉ chèn JSON-LD mà không có bài viết thật trong `body`. | Người dùng không tiếp cận được nội dung được khai báo; dữ liệu không phản ánh trang. | Viết HTML có ngữ nghĩa và nội dung thực trước. |
| Chọn `@type` không đúng thực thể. | Mô hình dữ liệu không đúng ngữ nghĩa, có thể bị bộ xử lý bỏ qua hoặc hiểu sai. | Chọn loại theo nội dung thực và thuộc tính được định nghĩa cho loại đó. |
| Ghi khác giá, ngày, tên hoặc tác giả so với trang. | Dữ liệu mâu thuẫn, làm giảm độ tin cậy và có thể vi phạm quy định của nền tảng tiêu thụ dữ liệu. | Dùng nguồn dữ liệu chung, đối chiếu mỗi lần cập nhật. |
| Sao chép mã JSON-LD của trang khác nhưng giữ nguyên URL. | Định danh trỏ nhầm thực thể hoặc tài liệu. | Điền URL chính xác của trang hiện tại. |
| Tạo toàn bộ metadata sau khi người dùng nhấp nút. | Bộ thu thập dữ liệu có thể không nhìn thấy hoặc không kích hoạt hành động đó. | Đặt dữ liệu cốt lõi trong HTML ban đầu khi có thể. |
| Cho rằng có JSON-LD là chắc chắn có rich result. | Đặt kỳ vọng sai về khả năng hiển thị. | Kiểm tra điều kiện của từng công cụ tìm kiếm; không hứa hẹn kết quả. |

### Cẩn trọng với chuỗi chứa `</script>`

Nội dung JSON-LD nằm trong phần tử `script` của HTML. Khi dữ liệu được sinh từ chuỗi động, chuỗi chứa chính xác đoạn kết thúc `</script>` có thể khiến **trình phân tích HTML đóng phần tử script sớm**, dù các ký tự đó chỉ nằm bên trong một chuỗi JSON.

Ví dụ minh họa cách chuẩn bị văn bản JSON-LD trước khi đưa vào HTML:

```js
const structuredData = {
  "@context": "https://schema.org",
  "@type": "Article",
  headline: article.title
};

// Escape dấu < để tránh tạo chuỗi đóng thẻ script trong HTML.
const jsonLdText = JSON.stringify(structuredData)
  .replace(/</g, '\\u003c');
```

`jsonLdText` ở đây là **văn bản** JSON dùng để nhúng vào khối dữ liệu, không phải lệnh cần chạy trong trình duyệt. Khi kết xuất trang thực tế, hãy dùng cơ chế nhúng an toàn của framework hoặc bộ dựng HTML và kiểm tra kết quả đầu ra. Chỉ gọi `JSON.stringify` mà không xử lý bối cảnh HTML có thể chưa đủ để nhúng an toàn.

JSON-LD được gửi trong HTML là dữ liệu công khai. Không đưa mật khẩu, token, số điện thoại riêng tư hoặc thông tin nhạy cảm vào đó dù người dùng không nhìn thấy trực tiếp trên trang.

## 8. Kiểm tra JSON-LD và kiểm thử khi tải chậm

Một quy trình kiểm tra gọn và có thể lặp lại:

1. **Kiểm tra HTML nguồn**: mở *View Page Source*, tìm `application/ld+json` và xác nhận đúng nội dung muốn xuất bản. Nếu dữ liệu chỉ được thêm sau khi script chạy, kiểm tra thêm tab *Elements* để xem DOM hiện tại.
2. **Kiểm tra cú pháp JSON**: lấy phần văn bản trong các khối JSON-LD rồi phân tích bằng `JSON.parse`. Trình duyệt không tự báo lỗi JSON-LD ở giao diện chỉ vì JSON bên trong sai.
3. **Kiểm tra từ vựng và loại thực thể**: dùng công cụ kiểm tra dữ liệu có cấu trúc như Schema Markup Validator để phát hiện loại hoặc thuộc tính không phù hợp.
4. **Kiểm tra mục tiêu sử dụng**: nếu muốn hỗ trợ tính năng kết quả tìm kiếm cụ thể của Google, có thể dùng Rich Results Test và đối chiếu tài liệu chính thức của tính năng. Bài kiểm tra đạt không bảo đảm được hiển thị rich result.
5. **So sánh bằng mắt và bằng DOM**: mở trang như người dùng thật, kiểm tra tiêu đề, ngày, tác giả, mô tả, URL và các mục chỉ ra trong JSON-LD.
6. **Thử tải chậm hoặc tắt JavaScript**: nội dung chính và liên kết HTML vẫn phải có thể đọc được. JSON-LD không nên là nơi duy nhất chứa thông tin quan trọng.

Để kiểm tra cú pháp các khối trong trang đang mở, có thể chạy đoạn sau tại **DevTools → Console**:

```js
const blocks = document.querySelectorAll(
  'script[type="application/ld+json"]'
);

for (const [index, block] of [...blocks].entries()) {
  try {
    const data = JSON.parse(block.textContent);
    console.log('Khối JSON-LD hợp lệ:', index + 1, data);
  } catch (error) {
    console.error('Khối JSON-LD sai cú pháp:', index + 1, error);
  }
}
```

Đoạn mã chỉ kiểm tra **cú pháp JSON**. Nó không chứng minh rằng `@type` đúng, thuộc tính tuân theo Schema.org, dữ liệu khớp trang hoặc công cụ tìm kiếm chấp nhận nội dung. Đó là các bước kiểm tra riêng.

### Khi CSS hoặc JavaScript bị lỗi

Tài liệu HTML tốt vẫn có thể chứa `h1`, `article`, `time`, liên kết `a href` và thông tin cốt lõi mà không cần JavaScript. Nếu CSS không tải, nội dung cơ bản vẫn có thể đọc được. Nếu JavaScript không chạy, liên kết và nội dung HTML từ máy chủ vẫn hoạt động theo cơ chế trình duyệt. Khối JSON-LD chỉ cung cấp một lớp dữ liệu bổ sung; nó không sửa được một trang rỗng hoặc thiếu thông tin quan trọng.

Nếu website cần dựng thông tin động, hãy ưu tiên quy trình tạo HTML hiển thị và JSON-LD từ cùng dữ liệu, cân nhắc dựng sẵn những nội dung quan trọng, rồi kiểm tra phiên bản thực tế mà người dùng và công cụ đọc được.

## 9. Thực hành: phát hiện sai lệch và sửa khai báo

Một trang có nội dung hiển thị sau:

```html
<main>
  <article>
    <h1>Chi phí cần biết khi thuê phòng</h1>
    <p>Ngày xuất bản:
      <time datetime="2026-12-01">01/12/2026</time>
    </p>
    <p>Bài viết hướng dẫn kiểm tra tiền cọc, điện và nước.</p>
  </article>
</main>
```

Người phát triển đã chèn metadata:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Mẹo săn nhà giá rẻ",
  "datePublished": "2026-12-02",
  "author": {
    "@type": "Person",
    "name": "Tác giả không được công bố"
  },
}
</script>
```

**Yêu cầu:**

1. Chỉ ra lỗi cú pháp JSON.
2. Chỉ ra hai trường dữ liệu đang mâu thuẫn với nội dung hiển thị.
3. Xác định trường `author` có nên giữ hay không khi trang không công bố tác giả.
4. Viết lại khối JSON-LD hợp lệ, trung thực với phần HTML đang có.
5. Giải thích người dùng có còn đọc được bài viết khi JavaScript bị tắt hay không.

### Đáp án gợi ý để tự đối chiếu

Khối ban đầu có dấu phẩy thừa sau đối tượng `author`. Tiêu đề `headline` và ngày `datePublished` không khớp `h1` và `time`. Khi trang không công bố tác giả và không có thông tin tác giả đáng tin cậy để xác nhận, không nên tự thêm một tác giả tưởng tượng.

Khối sửa phù hợp:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Chi phí cần biết khi thuê phòng",
  "description": "Bài viết hướng dẫn kiểm tra tiền cọc, điện và nước.",
  "inLanguage": "vi",
  "datePublished": "2026-12-01"
}
</script>
```

Không có dữ kiện URL hay tác giả trong đề nên lời giải không tự tạo thêm các trường này. Trong sản phẩm thật, chỉ khai báo các trường có cơ sở thực tế và đáp ứng điều kiện của mục đích sử dụng dữ liệu. Nội dung bài vẫn đọc được khi JavaScript tắt vì nó đã nằm sẵn trong `main` và `article`.

**Tự kiểm chứng:** lưu đoạn HTML trong một tài liệu hoàn chỉnh có `<!doctype html>`, `html lang="vi"` và `head` chứa khối JSON-LD đã sửa; dùng DevTools để parse khối JSON, đọc lại tiêu đề và ngày trên giao diện, thử tắt JavaScript rồi tải lại trang.

## Ghi nhớ

- JSON-LD mô tả thực thể dưới dạng dữ liệu JSON có ngữ cảnh; trong HTML thường nhúng bằng `<script type="application/ld+json">`.
- Khối dữ liệu đó không thực thi như JavaScript và không tự hiện nội dung ra màn hình. Trang cần HTML có ngữ nghĩa, văn bản đọc được và liên kết hoạt động.
- `@context`, `@type` và những thuộc tính Schema.org phải diễn đạt đúng loại thực thể và dữ kiện của trang.
- Luôn đối chiếu metadata với tiêu đề, mô tả, tác giả, ngày tháng, đường dẫn và các dữ liệu hiển thị liên quan; đừng bịa hoặc làm sai thông tin để thêm thuộc tính.
- Kiểm tra **cú pháp JSON**, **ý nghĩa dữ liệu**, **sự nhất quán với nội dung** và **điều kiện hỗ trợ của nền tảng sử dụng** là các công việc khác nhau.
- Dùng cùng nguồn dữ liệu cho HTML và JSON-LD, đồng thời giữ nội dung quan trọng truy cập được khi mạng chậm hoặc script gặp lỗi.
