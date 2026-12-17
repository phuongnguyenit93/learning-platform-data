# Khai báo nguồn tin RSS, Atom và phiên bản tài liệu thay thế bằng `link`

Trong chương **Metadata** của **WEB_HTML**, phần tử `<link>` giúp tài liệu HTML mô tả mối quan hệ với những tài nguyên khác mà không phải hiển thị chúng ngay trong trang. Một ứng dụng thực tế là **công bố nguồn tin RSS/Atom để trình đọc tin tìm thấy** (*feed autodiscovery*). Một ứng dụng khác là chỉ ra **bản dịch, bản PDF hoặc định dạng thay thế** của nội dung hiện tại. Cả hai đều dùng `rel="alternate"`, nhưng ý nghĩa cụ thể còn phụ thuộc vào các thuộc tính khác.

Khai báo metadata đúng góp phần tạo tài liệu có cấu trúc rõ ràng và giúp công cụ bên ngoài khám phá nội dung. Tuy nhiên, trang vẫn cần các liên kết hiển thị, nội dung ngữ nghĩa và phương án dự phòng để người dùng có thể truy cập khi công cụ đọc tin không hỗ trợ tự phát hiện, JavaScript không chạy hoặc tài nguyên tải chậm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `<link>` trong `<head>` và ý nghĩa của quan hệ `alternate`.
- Khai báo RSS và Atom với đúng `rel`, `type`, `href` và `title`.
- Phân biệt liên kết nguồn tin với liên kết đến bản dịch, PDF hoặc phiên bản in của một tài liệu.
- Kiểm tra URL đích, MIME type phản hồi và khả năng khám phá nguồn tin; tránh các lỗi phổ biến.
- Bổ sung liên kết HTML nhìn thấy được để người đọc vẫn tiếp cận tài nguyên khi không có tính năng tự phát hiện.

## 2. `<link>` trong metadata hoạt động thế nào?

Trong HTML, `<link>` là **phần tử rỗng** (không có thẻ đóng), thường được đặt trong `<head>` để chỉ ra quan hệ giữa tài liệu hiện tại với một tài nguyên khác. Ví dụ:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tin tức kỹ thuật web</title>
  <link rel="alternate"
        type="application/rss+xml"
        title="Tin tức kỹ thuật web - RSS"
        href="/feeds/tin-tuc.xml">
</head>
<body>
  <main>
    <h1>Tin tức kỹ thuật web</h1>
    <p>Các bài viết mới nhất về HTML.</p>
  </main>
</body>
</html>
```

Các thuộc tính chính:

| Thuộc tính | Vai trò | Ví dụ |
|---|---|---|
| `rel` | Mô tả **quan hệ** của tài nguyên đích với tài liệu hiện tại. | `alternate` |
| `href` | Địa chỉ URL của tài nguyên đích; có thể tuyệt đối hoặc tương đối. | `/feeds/tin-tuc.xml` |
| `type` | Gợi ý kiểu nội dung (MIME type) của tài nguyên đích. | `application/rss+xml` |
| `title` | Tên mô tả tài nguyên, hữu ích khi có nhiều nguồn tin hoặc phiên bản. | `Tin kỹ thuật - RSS` |
| `hreflang` | Ngôn ngữ của **tài nguyên đích**, khi khai báo phiên bản ngôn ngữ thay thế. | `en` |
| `media` | Phương tiện/bối cảnh phù hợp cho phiên bản thay thế, nếu có. | `print` |

`<link rel="alternate">` mô tả tài nguyên liên quan; bản thân nó **không nhúng nội dung nguồn tin vào DOM**, không tự chuyển hướng người xem và không tạo một liên kết có thể nhấn trên giao diện. Khác với `<a href="...">`, phần tử `<link>` ở `<head>` không phải nút hoặc đường dẫn hiển thị trong nội dung trang.

Một `rel` có thể chứa nhiều từ khóa cách nhau bằng khoảng trắng. Riêng `rel="alternate stylesheet"` mô tả **stylesheet thay thế**, thuộc trường hợp khác; không dùng cú pháp đó để khai báo nguồn tin RSS/Atom hay bản PDF của bài viết.

## 3. Khai báo nguồn tin RSS và Atom

**RSS** (*Really Simple Syndication*, thường gặp phiên bản RSS 2.0) và **Atom** là những định dạng nguồn tin dựa trên XML. Chúng cho phép ứng dụng tổng hợp tin bài theo dõi các mục mới mà không cần người dùng mở từng trang thủ công. RSS và Atom có cấu trúc XML khác nhau; cả hai đều có thể mô tả tiêu đề, địa chỉ bài viết và thời điểm cập nhật.

Trang HTML có thể thông báo về các nguồn tin của mình bằng:

```html
<!-- Đặt trong <head> của trang HTML -->
<link rel="alternate"
      type="application/rss+xml"
      title="Bài viết mới - RSS"
      href="https://example.org/feeds/bai-viet.rss">

<link rel="alternate"
      type="application/atom+xml"
      title="Bài viết mới - Atom"
      href="https://example.org/feeds/bai-viet.atom">
```

Hai giá trị `type` ở đây rất quan trọng:

| Định dạng | `type` nên khai báo trên `<link>` | Nội dung đích |
|---|---|---|
| RSS | `application/rss+xml` | Tài liệu XML theo định dạng RSS. |
| Atom | `application/atom+xml` | Tài liệu XML theo chuẩn Atom. |

Theo quy tắc *feed autodiscovery* trong HTML Standard, công cụ đọc tin có thể xét các phần tử `<link>` với `rel="alternate"` và `type` tương ứng để khám phá nguồn tin. Nếu công cụ có khái niệm **nguồn tin mặc định**, phần tử phù hợp **đầu tiên theo thứ tự tài liệu** được ưu tiên làm mặc định. Thứ tự vì vậy có ý nghĩa khi bạn công bố nhiều nguồn tin. Khả năng hiển thị nút theo dõi hoặc tự phát hiện thực tế phụ thuộc trình duyệt, tiện ích mở rộng và ứng dụng đọc tin; không nên mặc định rằng mọi trình duyệt đều có giao diện đăng ký RSS.

### Chọn URL và tên nguồn tin

- `href` cần trỏ đến **nguồn tin thực sự hoạt động**, không trỏ nhầm tới trang HTML hay URL trả lỗi 404.
- Đường dẫn bắt đầu bằng `/` được phân giải từ gốc website; URL đầy đủ như `https://example.org/feeds/bai-viet.rss` thuận tiện khi kiểm tra hoặc gửi sang công cụ khác.
- `title` nên cho biết nội dung và phạm vi nguồn tin; ví dụ `Toàn bộ bài viết - RSS` khác với `Bài viết về HTML - RSS`.
- Nếu có nhiều nguồn tin RSS/Atom hoặc nhiều chủ đề, khai báo chúng thành **các `<link>` riêng** và xác định rõ nguồn tin nào muốn đặt trước.
- Ưu tiên URL HTTPS ổn định, không yêu cầu đăng nhập nếu mục tiêu là một nguồn tin công khai.

Ví dụ về trang có hai luồng Atom khác nhau:

```html
<link rel="alternate" type="application/atom+xml"
      title="Tất cả bài viết" href="/feeds/all.atom">
<link rel="alternate" type="application/atom+xml"
      title="Chỉ bài viết HTML" href="/feeds/html.atom">
```

Nguồn tin không nhất thiết phải chứa đúng từng mục đang hiển thị trên trang hiện tại; chẳng hạn trang chủ có thể khai báo luồng tin cho toàn bộ website. Điều quan trọng là tên và mô tả giúp người đọc hiểu họ đang theo dõi nội dung gì.

### Một `<link>` chỉ khai báo, không tạo feed

Nếu server chưa cung cấp tài liệu XML ở URL được khai báo, chỉ thêm thẻ `<link>` sẽ **không sinh ra RSS hoặc Atom**. Chẳng hạn, đích RSS 2.0 có thể chứa cấu trúc rút gọn sau:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Bài viết WEB_HTML</title>
    <link>https://example.org/bai-viet</link>
    <description>Các bài viết mới về HTML.</description>
    <item>
      <title>Khám phá phần tử link</title>
      <link>https://example.org/bai-viet/phan-tu-link</link>
      <guid>https://example.org/bai-viet/phan-tu-link</guid>
      <description>Giới thiệu metadata trong HTML.</description>
    </item>
  </channel>
</rss>
```

Trong Atom, phần tử gốc là `<feed>` với namespace Atom và từng bài viết dùng `<entry>`. Ví dụ tối giản:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Bài viết WEB_HTML</title>
  <id>https://example.org/feeds/bai-viet.atom</id>
  <updated>2026-12-16T04:00:00Z</updated>
  <author><name>Nhóm biên soạn</name></author>
  <link rel="self" type="application/atom+xml"
        href="https://example.org/feeds/bai-viet.atom"/>
  <entry>
    <title>Khám phá phần tử link</title>
    <id>https://example.org/bai-viet/phan-tu-link</id>
    <updated>2026-12-16T04:00:00Z</updated>
    <link href="https://example.org/bai-viet/phan-tu-link"/>
    <summary>Giới thiệu metadata trong HTML.</summary>
  </entry>
</feed>
```

Hai đoạn XML chỉ minh họa loại nội dung ở URL đích, không phải các phần tử được đặt trực tiếp trong `<head>` của trang HTML. Một hệ thống xuất bản thực tế cần sinh feed từ dữ liệu bài viết, cập nhật các mục và kiểm tra XML hợp lệ. Server nên trả đúng HTTP `Content-Type` tương ứng, ví dụ `application/rss+xml` hoặc `application/atom+xml`; thuộc tính `type` trong HTML chỉ là **gợi ý metadata**, không thể sửa một phản hồi sai định dạng hay sai MIME type.

## 4. Khai báo phiên bản tài liệu thay thế

`rel="alternate"` không chỉ dành cho RSS và Atom. Khi không dùng các MIME type nguồn tin nói trên, nó có thể mô tả **bản thể hiện khác của tài liệu hiện tại**: bản dịch, bản PDF hoặc phiên bản phục vụ mục đích in.

### Bản dịch sang ngôn ngữ khác

Ví dụ một bài viết tiếng Việt có bản tiếng Anh:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Cấu trúc tài liệu HTML</title>
  <link rel="alternate"
        hreflang="en"
        type="text/html"
        title="HTML document structure (English)"
        href="https://example.org/en/articles/document-structure">
</head>
<body>
  <main>
    <h1>Cấu trúc tài liệu HTML</h1>
    <p>Phiên bản tiếng Việt của bài hướng dẫn.</p>
    <p><a lang="en" hreflang="en"
          href="/en/articles/document-structure">Read in English</a></p>
  </main>
</body>
</html>
```

`lang="vi"` khai báo ngôn ngữ trang hiện tại, còn `hreflang="en"` trên `<link>` mô tả ngôn ngữ **trang đích**. Trình duyệt không tự dịch hay chuyển trang chỉ vì có metadata này. Đường dẫn `<a>` trong nội dung cho phép người dùng tự chọn phiên bản tiếng Anh, kể cả khi không có JavaScript. Nếu website có nhiều ngôn ngữ, các trang tương ứng nên được liên kết rõ ràng và URL phải trỏ đến bản dịch thực sự.

### Định dạng PDF hoặc phiên bản in

Một trang hướng dẫn có thể cung cấp bản PDF và bản HTML chuyên để in:

```html
<link rel="alternate"
      type="application/pdf"
      title="Cẩm nang HTML (PDF)"
      href="/tai-lieu/cam-nang-html.pdf">

<link rel="alternate"
      type="text/html"
      media="print"
      title="Cẩm nang HTML - bản in"
      href="/tai-lieu/cam-nang-html-in">
```

Trong ví dụ này, `type` nói rõ định dạng tài liệu đích, còn `media="print"` mô tả phiên bản dành cho việc in. Đây là **tài liệu thay thế**: URL PDF phải dẫn tới PDF thật và URL bản in phải dẫn tới trang in thật. Nếu chỉ muốn áp dụng CSS khi in cùng một trang, hãy dùng `@media print` hoặc stylesheet thích hợp; không cần tạo một phiên bản HTML khác chỉ để thay đổi vài quy tắc CSS.

Trong nội dung trang, vẫn nên có một liên kết đọc được:

```html
<p>
  <a href="/tai-lieu/cam-nang-html.pdf" type="application/pdf">
    Tải cẩm nang HTML (PDF)
  </a>
</p>
```

Văn bản liên kết nêu rõ mục đích và định dạng giúp người dùng, kể cả người dùng công nghệ hỗ trợ, quyết định có muốn mở tệp hay không. Thuộc tính `type` trên `<a>` cũng chỉ là gợi ý về định dạng đích, không thay thế phản hồi đúng từ server.

### Phân biệt với những quan hệ khác

| Khai báo | Mục đích | Có thay cho `alternate` không? |
|---|---|---|
| `<link rel="canonical" href="...">` | Gợi ý URL được ưu tiên đại diện cho nội dung. | **Không**: không dùng để công bố feed hoặc tất cả bản dịch. |
| `<link rel="stylesheet" href="...">` | Liên kết CSS áp dụng cho tài liệu. | **Không**: đây là quan hệ tới stylesheet. |
| `<link rel="alternate" type="application/rss+xml" href="...">` | Công bố nguồn tin RSS. | Đây là trường hợp feed autodiscovery. |
| `<link rel="alternate" hreflang="en" href="...">` | Chỉ ra bản ngôn ngữ tiếng Anh của trang. | Đây là trường hợp bản dịch. |

## 5. Ví dụ kết hợp: trang tin có nguồn tin và bản thay thế

Ví dụ dưới đây kết hợp **metadata để công cụ khám phá tài nguyên** với **liên kết hiển thị để con người truy cập**. Các URL trên `example.org` chỉ dùng để minh họa; khi triển khai cần thay bằng những URL đang hoạt động.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kiến thức HTML - Tin mới</title>

  <!-- Nguồn tin cho ứng dụng đọc RSS/Atom -->
  <link rel="alternate" type="application/rss+xml"
        title="Kiến thức HTML - RSS" href="/feeds/html.rss">
  <link rel="alternate" type="application/atom+xml"
        title="Kiến thức HTML - Atom" href="/feeds/html.atom">

  <!-- Các bản thay thế của trang hiện tại -->
  <link rel="alternate" hreflang="en" type="text/html"
        title="HTML knowledge - English" href="/en/html-news">
  <link rel="alternate" type="application/pdf"
        title="Tin HTML - PDF" href="/downloads/html-news.pdf">
</head>
<body>
  <header><h1>Kiến thức HTML - Tin mới</h1></header>
  <main>
    <p>Đọc các cập nhật và chọn cách theo dõi phù hợp.</p>
    <nav aria-label="Nguồn tin và phiên bản khác">
      <ul>
        <li><a href="/feeds/html.rss">Theo dõi bằng RSS</a></li>
        <li><a href="/feeds/html.atom">Theo dõi bằng Atom</a></li>
        <li><a href="/en/html-news" lang="en" hreflang="en">English version</a></li>
        <li><a href="/downloads/html-news.pdf">Tải bản PDF</a></li>
      </ul>
    </nav>
    <article>
      <h2>Bài mới: Giới thiệu metadata</h2>
      <p>Metadata giúp các ứng dụng hiểu mối quan hệ giữa các tài nguyên.</p>
    </article>
  </main>
</body>
</html>
```

Trong một website thực, cần bảo đảm cả bốn tài nguyên đích đều tồn tại và cung cấp nội dung tương ứng. Khi RSS/Atom hoặc PDF gặp lỗi mạng, nội dung tin trong `<article>` của trang vẫn đọc được. JavaScript không phải điều kiện để những liên kết HTML này hoạt động. Các phần tử `<header>`, `<main>`, `<nav>`, `<article>` và nhãn điều hướng cũng giúp nội dung rõ ràng hơn với công nghệ hỗ trợ.

## 6. Cách kiểm tra và gỡ lỗi

### Kiểm tra metadata bằng Developer Tools

Mở trang trong trình duyệt, dùng **Inspect** hoặc **F12**, chọn **Elements** và tìm các thẻ `<link>` trong `<head>`. Tại **Console**, có thể liệt kê những khai báo `alternate`:

```js
const alternatives = [...document.querySelectorAll('head link[rel~="alternate"]')]
  .map(link => ({
    title: link.title,
    type: link.type,
    hreflang: link.hreflang,
    href: link.href
  }));

console.table(alternatives);
```

Ở đây `link.href` trả địa chỉ URL đã được trình duyệt phân giải, hữu ích khi mã nguồn dùng đường dẫn tương đối. Kết quả chỉ cho biết **trang có khai báo gì**, chưa xác nhận URL đích tồn tại hay nội dung hợp lệ.

### Kiểm tra tài nguyên đích

1. Mở từng URL từ `href` để xác nhận truy cập được. Nếu là feed, nội dung đích phải là XML nguồn tin, không phải trang 404 hoặc một trang HTML thông thường.
2. Trong **Network**, xem mã trạng thái HTTP và header `Content-Type` của phản hồi. RSS nên được phục vụ dưới `application/rss+xml`, Atom dưới `application/atom+xml`, PDF dưới `application/pdf`.
3. Kiểm tra cú pháp XML và cấu trúc feed bằng công cụ xác thực phù hợp; XML hiển thị được trong trình duyệt chưa đồng nghĩa feed hợp lệ.
4. Dùng một ứng dụng hoặc tiện ích hỗ trợ RSS/Atom để xác nhận feed được khám phá hoặc đăng ký. Không coi việc thiếu biểu tượng RSS trên trình duyệt là bằng chứng thẻ `<link>` sai.
5. Nhấn thử các liên kết `<a>` trong trang và xác nhận văn bản liên kết đủ rõ ràng khi không có biểu tượng, JavaScript hoặc CSS.

### Một số lỗi thường gặp

| Lỗi | Tại sao gây vấn đề | Cách sửa |
|---|---|---|
| Dùng `rel="rss"` hoặc `rel="feed"` thay cho `rel="alternate"` | Không đúng mẫu feed autodiscovery được mô tả trong HTML Standard. | Dùng `rel="alternate"` với `type` RSS/Atom tương ứng. |
| Khai báo Atom nhưng `type="application/rss+xml"` | Mô tả sai định dạng đích. | Đổi thành `application/atom+xml` nếu đích là Atom. |
| `href` trỏ đến trang HTML hoặc đường dẫn lỗi | Công cụ không thể đọc nguồn tin dù metadata có mặt. | Tạo hoặc sửa tài nguyên đích và kiểm tra phản hồi HTTP. |
| Chỉ thêm `<a>` vào `<body>` rồi mong có tự phát hiện feed | Liên kết có thể nhấn được, nhưng không tương đương các `<link>` metadata dùng cho feed autodiscovery. | Thêm `<link>` trong `<head>` và giữ `<a>` hiển thị cho người dùng. |
| Dùng `hreflang="en"` cho tài liệu tiếng Việt ở đích | Cung cấp metadata sai ngôn ngữ. | Gán `hreflang` theo ngôn ngữ thật của phiên bản đích. |
| Chỉ thêm `<link>` mà không cung cấp liên kết nhìn thấy được | Người đọc có thể không tìm ra cách đăng ký khi ứng dụng không tự phát hiện feed. | Bổ sung `<a>` với nhãn như “Theo dõi bằng RSS”. |
| Nhầm `alternate` với `canonical` | Công cụ nhận được quan hệ không đúng ý nghĩa. | Dùng `alternate` cho phiên bản thay thế, `canonical` cho URL ưu tiên khi thích hợp. |

## 7. Bài tập thực hành

**Bài 1 — Khai báo feed.** Một website học HTML có hai nguồn tin công khai: RSS tại `/feeds/lessons.rss` và Atom tại `/feeds/lessons.atom`. Hãy viết hai phần tử `<link>` trong `<head>`, đặt tên riêng cho từng feed và đặt RSS trước Atom.

**Bài 2 — Tài liệu thay thế.** Một bài viết tiếng Việt tại `/vi/bai-viet/html-link` có bản dịch tiếng Anh ở `/en/articles/html-link` và một bản PDF ở `/files/html-link.pdf`. Hãy viết metadata `alternate` phù hợp và hai liên kết `<a>` nhìn thấy được trên trang tiếng Việt. Nêu thuộc tính nào dùng để chỉ ngôn ngữ đích.

**Bài 3 — Chẩn đoán.** Xem đoạn sau và tìm ít nhất ba điểm cần sửa:

```html
<head>
  <link rel="rss" type="text/html" href="/feeds/newest.rss">
  <link rel="alternate" hreflang="en" href="/vi/bai-viet">
</head>
```

Giả sử `/feeds/newest.rss` là một file RSS 2.0 thực sự và `/vi/bai-viet` chứa nội dung tiếng Việt. Sau khi sửa metadata, bạn cần kiểm tra điều gì ở phản hồi từ máy chủ?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Dùng `rel="alternate"`; RSS dùng `type="application/rss+xml"`, Atom dùng `type="application/atom+xml"`; `href` trỏ đúng từng feed; `title` mô tả rõ từng nguồn tin.
- **Bài 2:** Bản tiếng Anh dùng `rel="alternate"`, `hreflang="en"`, có thể thêm `type="text/html"`; PDF dùng `type="application/pdf"`. Hai liên kết `<a>` nên nêu rõ “Đọc bằng tiếng Anh” và “Tải PDF”. Thuộc tính ngôn ngữ đích là `hreflang`.
- **Bài 3:** Đổi `rel="rss"` thành `rel="alternate"`; đổi `type="text/html"` của feed thành `application/rss+xml`; sửa `hreflang="en"` thành `vi` **hoặc** trỏ `href` đến một bản dịch tiếng Anh thật. Kiểm tra trạng thái HTTP, đúng URL, header `Content-Type` và nội dung XML hợp lệ của feed.

</details>

## 8. Ghi nhớ và tài liệu tham khảo

- Đặt `<link rel="alternate" ...>` trong `<head>` để công cụ có thể khám phá nguồn tin và các phiên bản tài liệu thay thế.
- Feed RSS dùng `type="application/rss+xml"`; Atom dùng `type="application/atom+xml"`. Khi có nhiều feed, thứ tự các khai báo có thể quyết định feed mặc định đối với ứng dụng có hỗ trợ cơ chế này.
- Dùng `hreflang` cho ngôn ngữ đích; dùng `type` để mô tả định dạng như `text/html` hoặc `application/pdf`; dùng `media` khi cần mô tả đối tượng sử dụng như `print`.
- `<link>` chỉ khai báo mối quan hệ. Tài nguyên ở `href` phải tồn tại và trả đúng nội dung; `<a>` có nhãn rõ ràng giúp người dùng mở tài nguyên ngay cả khi trình duyệt không hỗ trợ tự phát hiện.

Tìm hiểu thêm từ [HTML Standard — Link type `alternate`](https://html.spec.whatwg.org/multipage/links.html#link-type-alternate) và [MDN — Thuộc tính `rel`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel).
