# Tạo trang nhiều ngôn ngữ có khai báo lang, dir phù hợp

Trong chương **Mẫu trang và thực hành** của **WEB_HTML**, bạn sẽ xây dựng một website nhỏ có hai phiên bản nội dung: **tiếng Việt** (đọc từ trái sang phải, *left-to-right*, LTR) và **tiếng Ả Rập** (thường đọc từ phải sang trái, *right-to-left*, RTL). Mục tiêu không chỉ là hiển thị hai ngôn ngữ trên màn hình. Tài liệu phải khai báo ngôn ngữ chính xác, đặt hướng viết phù hợp, giữ những cụm chữ khác hướng dễ đọc, cung cấp liên kết chuyển ngôn ngữ và cho phép người dùng bàn phím hoặc trình đọc màn hình sử dụng trang.

Một website đa ngôn ngữ tốt cần giải quyết đồng thời ba khía cạnh:

1. **Nội dung được bản địa hóa:** mỗi phiên bản có câu chữ, nhãn điều hướng, tiêu đề và văn bản thay thế tương ứng với ngôn ngữ người đọc.
2. **Ngữ nghĩa HTML chính xác:** `lang` đánh dấu ngôn ngữ; `dir` giúp trình duyệt xử lý hướng hiển thị; `<a>`, `<nav>`, `<main>`, heading và bảng giữ đúng vai trò.
3. **Khả năng phục hồi và tiếp cận:** liên kết chuyển phiên bản không phụ thuộc vào JavaScript; bố cục dùng CSS logical properties; tên riêng, mã, đường dẫn và chuỗi do người dùng nhập không gây đảo dấu câu khi xen vào văn bản RTL.

Bạn sẽ có một bộ ví dụ **hai tệp HTML + một tệp CSS**. Đây là website tĩnh, không cần backend, framework hay CDN. Hướng dẫn còn mở rộng sang trường hợp trang có form, dữ liệu động, SEO quốc tế và kiểm thử thực tế.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **internationalization (i18n)**, **localization (l10n)** và **translation** trong dự án HTML.
2. Chọn mã ngôn ngữ phù hợp theo chuẩn **BCP 47** cho `lang`: `vi`, `en`, `en-US`, `ar`, `he`, `zh-Hans`, `zh-Hant`; hiểu khi nào vùng hoặc hệ chữ có ý nghĩa.
3. Đặt `<html lang="vi" dir="ltr">` hoặc `<html lang="ar" dir="rtl">` theo **ngôn ngữ và hướng viết thực tế** của tài liệu.
4. Đánh dấu đoạn ngắn khác ngôn ngữ bằng `lang` và quản lý những cụm LTR/RTL xen kẽ bằng `dir`, `<bdi>`, `<bdo>` khi cần.
5. Giải thích sự khác biệt giữa `lang`, `dir`, `hreflang`, `translate` và thuộc tính `xml:lang` trong ngữ cảnh riêng.
6. Tạo ít nhất hai trang HTML tương ứng với **cùng một nội dung**, có liên kết chuyển ngôn ngữ rõ ràng, tên ngôn ngữ viết bằng chính ngôn ngữ đó và trạng thái trang hiện tại.
7. Dùng CSS **logical properties** như `margin-inline`, `padding-inline`, `border-inline-start`, `text-align: start` để bố cục thích nghi LTR/RTL.
8. Bản địa hóa title, heading, nhãn form, thông báo lỗi, alt, bảng, ngày/giờ/số liệu khi cần thay vì chỉ sửa hai thuộc tính trên `html`.
9. Kiểm tra liên kết `rel="alternate" hreflang="..."` và hiểu chúng mô tả **phiên bản đích**, không tự tạo bản dịch hoặc chuyển hướng.
10. Kiểm thử keyboard-only, trình đọc màn hình, HTML validator, thiếu CSS/JS và tình huống dữ liệu pha trộn hai hướng.
11. Phân biệt điều đã chạy được trong website tĩnh với những chức năng cần server như xử lý đăng ký, chọn ngôn ngữ theo phiên đăng nhập hoặc tạo bản dịch.

## 2. i18n, l10n và trang nhiều ngôn ngữ

Ba thuật ngữ dễ bị dùng lẫn nhau:

| Thuật ngữ | Ý nghĩa | Ví dụ trong dự án |
|---|---|---|
| **Internationalization (i18n)** | Thiết kế cấu trúc và code để **hỗ trợ nhiều ngôn ngữ/vùng** mà không phải viết lại toàn bộ hệ thống. | Bố cục dùng logical CSS, có đường dẫn riêng cho từng locale, chuỗi UI không hardcode trong logic. |
| **Localization (l10n)** | Điều chỉnh nội dung và trải nghiệm cho một **ngôn ngữ/vùng người dùng**. | Tiêu đề tiếng Ả Rập, nhãn form tiếng Ả Rập, định dạng ngày và tiền tệ phù hợp. |
| **Translation (dịch)** | Chuyển nghĩa văn bản từ ngôn ngữ này sang ngôn ngữ khác. | Dịch “Học HTML” thành “تعلّم HTML”. |

Dịch câu chữ là **một phần** của bản địa hóa. Một bản dịch đúng vẫn có thể khó sử dụng nếu trang tiếng Ả Rập giữ thanh điều hướng căn trái không phù hợp, có dấu câu bị đảo, label form vẫn là tiếng Việt hoặc link chuyển ngôn ngữ không rõ.

### 2.1. Một trang đa ngôn ngữ không nhất thiết chứa nhiều ngôn ngữ trong một URL

Có hai mô hình phổ biến:

- **Mỗi phiên bản có URL riêng** như `/vi/index.html` và `/ar/index.html`. Dễ chia sẻ, bookmark và kiểm tra bằng trình duyệt.
- **Một URL thay nội dung động** theo lựa chọn người dùng hoặc server. Mô hình này cần quản lý trạng thái, metadata, cache, accessibility và hành vi khi JavaScript không tải.

Bài thực hành chọn **mỗi ngôn ngữ một URL**. Cách này giảm phụ thuộc JS và giúp người học nhìn rõ `lang`, `dir` và toàn bộ nội dung đã dịch trên từng trang.

### 2.2. Những gì phải thay khi bản địa hóa

| Thành phần | Tiếng Việt | Tiếng Ả Rập |
|---|---|---|
| Ngôn ngữ chính | `lang="vi"` | `lang="ar"` |
| Hướng viết | `dir="ltr"` | `dir="rtl"` |
| Tiêu đề `title` | “Học HTML bằng tiếng Việt” | “تعلّم HTML باللغة العربية” |
| Heading chính | “Học HTML theo từng bước” | “تعلّم HTML خطوة بخطوة” |
| Điều hướng | “Giới thiệu”, “Bài học”, “Câu hỏi” | “مقدمة”, “الدروس”, “الأسئلة” |
| Tên trang trong link đổi ngôn ngữ | “Tiếng Việt”, “العربية” | Giữ cả hai tên **bằng ngôn ngữ của chính chúng** |
| Thuộc tính ngữ nghĩa | `lang`, `dir`, `aria-label` phù hợp | Tương tự nhưng ngôn ngữ/hướng khác |
| Hiển thị chuỗi pha trộn | Cần để ý đoạn chữ RTL trong văn bản LTR | Cần để ý mã HTML/URL/tên Latin trong văn bản RTL |

Không chọn hướng đọc chỉ theo cờ quốc gia. **Ngôn ngữ, vùng, hệ chữ và hướng viết** là những khái niệm khác nhau.

## 3. Thuộc tính `lang`: khai báo ngôn ngữ của nội dung

`lang` là thuộc tính toàn cục của HTML, dùng để xác định **ngôn ngữ tự nhiên của phần tử và nội dung bên trong**. Nếu phần tử con không đặt `lang` riêng, nó thường kế thừa ngôn ngữ từ phần tử tổ tiên gần nhất có giá trị phù hợp.

### 3.1. Ngôn ngữ chính trên `html`

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Hướng dẫn HTML</title>
</head>
<body>
  <main>
    <h1>Học HTML bằng tiếng Việt</h1>
    <p>Nội dung chính của tài liệu bằng tiếng Việt.</p>
  </main>
</body>
</html>
```

Khai báo `lang="vi"` giúp trình duyệt và công nghệ hỗ trợ có **thông tin ngôn ngữ** để xử lý, ví dụ lựa chọn giọng đọc, ngắt từ, spellcheck hoặc quy tắc trình bày khi tính năng và môi trường hỗ trợ.

**Không nên hứa** rằng chỉ cần `lang` là trình đọc màn hình luôn đổi giọng hoàn hảo: hiệu quả còn phụ thuộc browser, hệ điều hành, trình đọc màn hình và bộ giọng đã cài đặt.

### 3.2. Mã ngôn ngữ BCP 47

`lang` nhận **language tag** theo BCP 47, không phải tên ngôn ngữ tùy ý:

| Tag | Ý nghĩa thường gặp | Ghi chú |
|---|---|---|
| `vi` | Tiếng Việt | Phù hợp tài liệu tiếng Việt nói chung. |
| `en` | Tiếng Anh | Không yêu cầu chỉ rõ vùng nếu không có khác biệt. |
| `en-US` | Tiếng Anh dùng theo quy ước Hoa Kỳ | Chỉ thêm vùng khi thực sự cần phân biệt nội dung. |
| `en-GB` | Tiếng Anh theo quy ước Anh | Không phải thay đổi chỉ để trang trông quốc tế. |
| `ar` | Tiếng Ả Rập | Hướng viết thường RTL, nhưng **`lang` không tự đặt `dir`**. |
| `he` | Tiếng Hebrew | Thường RTL. |
| `fa` | Tiếng Ba Tư | Thường RTL. |
| `zh-Hans` | Tiếng Trung, hệ chữ giản thể | Subtag script giúp phân biệt chữ viết. |
| `zh-Hant` | Tiếng Trung, hệ chữ phồn thể | Không đồng nghĩa duy nhất với một quốc gia. |
| `sr-Latn` | Tiếng Serbia dùng chữ Latin | Ví dụ khác biệt script có ý nghĩa. |
| `sr-Cyrl` | Tiếng Serbia dùng Cyrillic | Thường không cần chỉ vùng nếu nội dung không phụ thuộc vùng. |

Các tag thường không phân biệt chữ hoa/thường khi so khớp, nhưng nên dùng dạng **viết chuẩn dễ đọc** như `zh-Hant`, `en-US`.

**Không viết** `lang="Vietnamese"`, `lang="Arabic"`, `lang="VN"` hoặc `lang="ARABIC"` để thay cho language tag hợp lệ.

### 3.3. Đoạn ngoại ngữ bên trong tài liệu chính

```html
<p>
  Cụm tiếng Anh <span lang="en">progressive enhancement</span>
  chỉ cách bổ sung chức năng mà vẫn giữ nội dung nền hữu ích.
</p>
```

Ở đây trang giữ `lang="vi"`, còn đoạn `span` dùng `lang="en"`. Người dùng không phải chuyển cả website sang tiếng Anh chỉ vì một thuật ngữ.

Khi một đoạn *thật sự bằng ngôn ngữ khác*, có thể dùng:

```html
<blockquote lang="ar" dir="rtl">
  <p>مرحبًا بكم في درس HTML.</p>
</blockquote>
```

Thẻ `blockquote` chỉ ngữ nghĩa trích dẫn khối; `lang` chỉ ngôn ngữ; `dir` chỉ hướng. Chúng giải quyết những mục đích riêng.

### 3.4. Khi nào **không cần** đánh dấu từng từ bằng `lang`?

- Tên công ty, tên người, URL, một từ mượn phổ biến hoặc ký hiệu kỹ thuật **không nhất thiết** là một đoạn ngôn ngữ khác cần đánh dấu riêng.
- Không bọc từng chữ cái Latin trong trang tiếng Ả Rập bằng `lang="en"` nếu đó chỉ là mã hoặc ký hiệu, không phải văn bản tiếng Anh tự nhiên.
- Với **mã nguồn**, dùng `code`/`pre` và khai báo hướng hiển thị phù hợp; `lang` không phải thuộc tính xác định ngôn ngữ lập trình.

Quy tắc thực dụng: dùng `lang` khi người nghe/đọc được lợi từ **ngôn ngữ tự nhiên chính xác**, chứ không phải để “sửa chiều” của một cụm ký tự. Sửa chiều bằng `dir`/isolation.

### 3.5. `xml:lang` và `translate` không thay `lang`

Trong tài liệu **HTML được phục vụ dưới `text/html`**, `lang` là khai báo ngôn ngữ thông thường. `xml:lang` có ý nghĩa ở ngữ cảnh XML/XHTML/namespace và không nên dùng thay `lang` cho bài thực hành HTML này.

`translate="no"` là gợi ý rằng nội dung không nên bị dịch tự động trong một số xử lý:

```html
<p>
  Tên thư viện: <span translate="no">HTML Living Standard</span>.
</p>
```

Nó **không nói** ngôn ngữ là gì và **không kiểm soát** hướng văn bản. Đừng đặt `translate="no"` lên toàn trang nếu thực ra bạn muốn người đọc có thể dịch nội dung.

## 4. Thuộc tính `dir`: hướng hiển thị văn bản

`dir` là thuộc tính toàn cục giúp xác định **hướng cơ sở** (*base direction*) cho nội dung theo thuật toán Unicode Bidirectional, hoặc cho trình duyệt tự suy luận trong một số trường hợp.

Các giá trị chính:

| Giá trị | Ý nghĩa | Khi nên dùng |
|---|---|---|
| `dir="ltr"` | Hướng cơ sở trái → phải. | Trang tiếng Việt/Anh, chuỗi mã/URL ở vị trí cần cố định LTR. |
| `dir="rtl"` | Hướng cơ sở phải → trái. | Trang/đoạn Ả Rập, Hebrew, Ba Tư theo quy ước thông thường. |
| `dir="auto"` | Browser suy ra hướng từ nội dung theo quy tắc chữ có hướng mạnh. | Tên, bình luận hoặc chuỗi do người dùng nhập mà chưa biết hướng. |

### 4.1. Đặt hướng cơ sở ở `html`

```html
<html lang="vi" dir="ltr">
```

```html
<html lang="ar" dir="rtl">
```

**`lang` và `dir` không thay nhau.**

- `lang="ar"` không đảm bảo browser tự đặt toàn trang `dir="rtl"`.
- `dir="rtl"` không có nghĩa nội dung đã được dịch sang tiếng Ả Rập.
- Một tài liệu có thể trộn nội dung tiếng Việt và Ả Rập; cần khai báo **ngôn ngữ và hướng** tại từng vùng thực sự khác.

### 4.2. Hướng cơ sở khác thứ tự chữ trong một chuỗi pha trộn

Unicode Bidirectional Algorithm giúp hiển thị văn bản chứa các ký tự LTR và RTL. Một chuỗi Ả Rập có chữ Latin, chữ số và dấu câu có thể khiến vị trí hiển thị **khác thứ tự mã ký tự**.

Ví dụ một câu Ả Rập có mã HTML:

```html
<p lang="ar" dir="rtl">
  استخدم الوسم <code dir="ltr">&lt;html lang="ar"&gt;</code>
  لتحديد لغة الصفحة.
</p>
```

`code` giữ ngữ nghĩa đoạn mã; `dir="ltr"` làm rõ hướng của đoạn mã có dấu ngoặc/thuộc tính. Không cố đảo thủ công các ký tự `<` và `>` trong mã nguồn.

### 4.3. `dir="auto"` và giới hạn của nó

```html
<p>
  Tên hiển thị:
  <bdi dir="auto">محمد Ali</bdi>
</p>
```

Với một nội dung mà ký tự có hướng mạnh đầu tiên là chữ Ả Rập, trình duyệt có thể chọn hướng RTL. Nếu chuỗi bắt đầu bằng chữ Latin có hướng mạnh, hướng cơ sở có thể là LTR.

**Đừng hiểu `auto` là “phát hiện ngôn ngữ”.** Thuật toán chọn hướng, không xác định người dùng đang viết tiếng nào. Với chuỗi chỉ gồm số hoặc ký hiệu trung tính, hướng có thể dựa vào quy tắc dự phòng/ngữ cảnh và **không nhất thiết đúng ý người dùng**.

### 4.4. `lang`/ `dir` trên một vùng thay vì chỉ `html`

```html
<article lang="vi" dir="ltr">
  <h2>Ví dụ song ngữ</h2>
  <p>Chào mừng bạn đến với bài học.</p>

  <section lang="ar" dir="rtl" aria-labelledby="ar-heading">
    <h3 id="ar-heading">النسخة العربية</h3>
    <p>مرحبًا بكم في درس HTML.</p>
  </section>
</article>
```

Thẻ `section` cần tên có ý nghĩa nếu được dùng như một vùng được đặt tên; trong ví dụ này `aria-labelledby` tham chiếu heading nằm trong vùng, tên heading và nội dung đã là tiếng Ả Rập qua `lang="ar"`.

## 5. `bdi` và `bdo`: khi văn bản hai chiều cần cô lập/ép hướng

Hai phần tử chuyên biệt dễ nhầm nhau:

| Phần tử | Chức năng | Sử dụng |
|---|---|---|
| `<bdi>` | *Bidirectional isolation*: cô lập một đoạn để hướng của nó không gây ảnh hưởng ngoài dự kiến lên văn bản xung quanh. | Tên người, tên tài khoản, nội dung động chưa biết ngôn ngữ/hướng. |
| `<bdo>` | *Bidirectional override*: ép thứ tự hiển thị theo hướng chỉ định. | Trường hợp chuyên biệt thực sự cần **ghi đè** thuật toán BiDi; không dùng cho văn bản RTL thông thường. |

### 5.1. Tên tài khoản trong câu có dấu câu

Ví dụ trong một trang RTL:

```html
<p lang="ar" dir="rtl">
  اسم الطالب:
  <bdi dir="auto">Nguyễn An</bdi>.
</p>
```

Vùng `bdi` giúp tên Latin được xử lý như một cụm độc lập khi nằm cạnh dấu hai chấm/dấu chấm và văn bản Ả Rập. Đây là một cách hữu ích khi tên được server chèn từ dữ liệu bên ngoài.

Ví dụ với chuỗi khác hướng trong tài liệu tiếng Việt:

```html
<p>
  Tên hiển thị:
  <bdi dir="auto">ليلى</bdi>.
</p>
```

Nếu bạn biết sẵn ngôn ngữ tự nhiên của đoạn đó, có thể thêm `lang="ar"`. Nhưng đừng đoán `lang` của tên người chỉ bằng ký tự; tên riêng không luôn xác định được một ngôn ngữ duy nhất.

### 5.2. Dữ liệu động cần được chèn an toàn

Với mã JavaScript (chỉ là phần mở rộng, không bắt buộc cho dự án tĩnh):

```html
<p id="greeting">
  Người tham gia: <bdi id="display-name" dir="auto"></bdi>
</p>
```

```js
const name = "مريم Example"; // Giá trị minh họa
document.getElementById("display-name").textContent = name;
```

`textContent` bảo đảm tên được hiển thị như **text**, không parse thành HTML. `bdi` xử lý **hướng của cụm text**. Hai cơ chế cùng hữu ích nhưng **không thay thế nhau**: `bdi` không phải sanitizer/XSS protection.

### 5.3. Vì sao hiếm khi cần `bdo`?

```html
<p>
  Minh họa ghi đè hướng:
  <bdo dir="rtl">ABC</bdo>
</p>
```

`bdo` ép hướng hiển thị của chuỗi, khác với việc đặt **hướng cơ sở** phù hợp cho câu. Nếu dùng `bdo` rộng rãi trên nội dung Ả Rập thông thường, bạn có thể tạo trật tự hiển thị khó đọc. Trong phần lớn trường hợp:

- Trang Ả Rập → `dir="rtl"` ở container chính.
- Tên/mã chen vào → `bdi` hoặc đoạn con `dir="ltr"` khi đã biết hướng.
- Không dùng `bdo` để “sửa nhanh” vì dấu câu đang nằm sai chỗ. Tìm **ranh giới đoạn hai chiều** trước.

## 6. Hướng viết trong biểu mẫu và nội dung người dùng nhập

Trang nhiều ngôn ngữ thường có những ô nhận **tên, lời nhắn, mã đặt chỗ hoặc URL** với hướng chưa biết trước.

### 6.1. Ô nhập tên chưa biết hướng

```html
<form action="/phan-hoi" method="post">
  <label for="name">Tên hiển thị</label>
  <input id="name"
         name="name"
         type="text"
         autocomplete="name"
         dir="auto">

  <label for="message">Lời nhắn</label>
  <textarea id="message"
            name="message"
            rows="4"
            dir="auto"></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

`dir="auto"` trên một số điều khiển văn bản giúp trình duyệt chọn hướng theo văn bản đang nhập. Nhưng:

- Nó **không tự đổi ngôn ngữ**; đặt `lang` theo nhãn và nội dung biết trước.
- Với giá trị bắt đầu bằng số hoặc dấu trung tính, hướng được suy luận có giới hạn.
- Nếu nhập một loại dữ liệu luôn LTR, ví dụ mã tham chiếu Latin hoặc URL, có thể đặt `dir="ltr"` trên chính input phù hợp.
- Một form ở trang RTL vẫn có thể chứa input LTR cục bộ và đó **không phải lỗi**.

**Lưu ý vận hành:** action `/phan-hoi` chỉ là URL minh họa. Đoạn HTML không tạo server để xử lý submit; khi làm website thực, cần backend xử lý, validation phía server và thông báo kết quả thích hợp.

### 6.2. Nhãn và thông báo lỗi cần được bản địa hóa

Phiên bản RTL:

```html
<form action="/ar/contact" method="post" lang="ar" dir="rtl">
  <label for="arabic-email">البريد الإلكتروني</label>
  <input id="arabic-email"
         name="email"
         type="email"
         dir="ltr"
         autocomplete="email"
         required
         aria-describedby="email-hint">

  <p id="email-hint">
    أدخل عنوان بريد إلكتروني صالحًا.
  </p>

  <button type="submit">إرسال</button>
</form>
```

Điểm cần chú ý:

- Nhãn tiếng Ả Rập trỏ đúng input qua `for`/`id`.
- Email là dữ liệu có cấu trúc chủ yếu LTR; đặt `dir="ltr"` trên ô không làm cả form đổi hướng.
- `aria-describedby` nối input với hướng dẫn ở đúng ngôn ngữ.
- Khi có lỗi thật, phải thông báo bằng chữ, cập nhật `aria-invalid` theo trạng thái và giữ dữ liệu người dùng; không chỉ đổi màu.
- Server vẫn phải kiểm tra dữ liệu, CSRF/xác thực/quyền tùy nghiệp vụ.

### 6.3. Tránh thay toàn bộ form khi đổi ngôn ngữ bằng JavaScript

Nếu ứng dụng cho đổi ngôn ngữ **trên cùng trang** bằng JS, việc thay `main.innerHTML` khi người dùng đang gõ có thể làm mất focus, caret và dữ liệu. Cần quyết định rõ:

- Chuyển **URL** đến bản dịch riêng (mô hình của bài thực hành) và cảnh báo hợp lý nếu có dữ liệu chưa lưu.
- Hoặc dịch các label/status có kiểm soát, giữ Node nhập liệu ổn định, cập nhật `document.documentElement.lang`, `dir`, title và những quan hệ ARIA liên quan.

Đừng biến công tắc ngôn ngữ thành nút giả không làm gì khi JS lỗi. Mô hình link đến URL dịch thực tế thường vững hơn cho website nội dung tĩnh.

## 7. `hreflang` không giống `lang`

Cùng là language tag nhưng vai trò khác nhau:

| Thuộc tính | Nằm ở đâu | Đang mô tả điều gì? |
|---|---|---|
| `lang` | Bất kỳ phần tử HTML phù hợp, đặc biệt `html` | Ngôn ngữ **của nội dung phần tử này**. |
| `dir` | Phần tử HTML phù hợp | Hướng hiển thị cơ sở **của nội dung phần tử này**. |
| `hreflang` | Link `a` hoặc `link` trong ngữ cảnh hỗ trợ | Ngôn ngữ **của tài nguyên ở `href`**, không phải ngôn ngữ của text link. |

### 7.1. Link chuyển phiên bản trong nội dung

```html
<nav aria-label="Chọn ngôn ngữ">
  <a href="../vi/index.html"
     hreflang="vi"
     lang="vi"
     dir="ltr">Tiếng Việt</a>

  <a href="../ar/index.html"
     hreflang="ar"
     lang="ar"
     dir="rtl">العربية</a>
</nav>
```

Ở mỗi link:

- `href` là **đường dẫn thật** của phiên bản khác.
- `hreflang` mô tả ngôn ngữ của **trang đích**.
- `lang` mô tả ngôn ngữ của **nhãn link đang hiển thị**.
- `dir` giúp nhãn LTR/RTL hiển thị đúng giữa các link.

Chỉ dùng `hreflang="ar"` không làm trình đọc màn hình hiểu nhãn `"العربية"` là tiếng Ả Rập nếu text nhãn chưa có `lang="ar"` phù hợp theo cấu trúc.

### 7.2. `rel="alternate" hreflang` trong `head`

Nếu website có các URL đại diện **cùng một nội dung ở nhiều ngôn ngữ**, có thể khai báo alternate links:

```html
<link rel="alternate"
      hreflang="vi"
      href="https://learn.example.org/vi/">

<link rel="alternate"
      hreflang="ar"
      href="https://learn.example.org/ar/">
```

Đây là metadata hỗ trợ công cụ tìm kiếm/khám phá phiên bản. Nó **không tự dịch nội dung**, **không tạo menu chuyển ngôn ngữ** và **không tự chuyển hướng người dùng**. Khi triển khai trên tên miền thật:

- Dùng URL tồn tại, có thể truy cập và đại diện phiên bản tương ứng.
- Duy trì khai báo alternate **nhất quán trên các phiên bản**, với liên kết hai chiều phù hợp khi SEO cần.
- Tránh gắn `hreflang` giữa hai trang **khác chủ đề** chỉ vì cùng website.
- Có thể cân nhắc `x-default` cho một trang chọn ngôn ngữ/trang mặc định **thực sự tồn tại**, không đặt tùy tiện.
- Chính sách `canonical`, indexability và SEO quốc tế cần xem theo cấu trúc site thực; không tự gom tất cả bản dịch về một canonical ngôn ngữ khác rồi coi như đã xử lý xong.

Trong dự án local ở mục 11, dùng đường dẫn tương đối giúp **bấm được khi mở file tĩnh**. Khi xuất bản, nên kiểm tra URL tuyệt đối được dùng cho SEO theo hướng dẫn công cụ tìm kiếm mục tiêu.

## 8. Thiết kế bộ chuyển ngôn ngữ dễ hiểu

### 8.1. Link hay button?

Chuyển từ `/vi/index.html` sang `/ar/index.html` là **điều hướng đến một tài nguyên khác**, nên dùng **`a[href]`**. Button dành cho hành động bên trong giao diện, ví dụ mở một menu, lưu bản nháp hoặc gửi form.

```html
<nav aria-label="Ngôn ngữ">
  <ul>
    <li>
      <a href="../vi/index.html"
         lang="vi" dir="ltr" hreflang="vi"
         aria-current="page">Tiếng Việt</a>
    </li>
    <li>
      <a href="../ar/index.html"
         lang="ar" dir="rtl" hreflang="ar">العربية</a>
    </li>
  </ul>
</nav>
```

`aria-current="page"` đặt trên **link dẫn tới phiên bản trang hiện tại**. Khi ở trang `/ar/`, chuyển `aria-current` sang link Ả Rập. Không đặt trên cả hai.

### 8.2. Không dựa vào quốc kỳ

Quốc kỳ biểu thị một quốc gia/lãnh thổ, không phải luôn biểu thị một ngôn ngữ duy nhất. Một ngôn ngữ có thể dùng ở nhiều nước, và một nước có thể dùng nhiều ngôn ngữ. Nhãn **“Tiếng Việt”**, **“العربية”** cụ thể và rõ nghĩa hơn hình cờ đơn độc.

### 8.3. Nên dùng tên ngôn ngữ bằng chính ngôn ngữ đó

Người tìm tiếng Ả Rập thường nhận ra `العربية`. Nếu cần bổ sung lời giải thích cho người đọc tiếng Việt, có thể viết rõ hơn, nhưng **không đổi hết các tên sang ngôn ngữ hiện tại khiến người tìm bản dịch không nhận ra lựa chọn**.

Một cách diễn đạt có hỗ trợ:

```html
<a href="../ar/index.html" hreflang="ar">
  <span lang="ar" dir="rtl">العربية</span>
  <span>(tiếng Ả Rập)</span>
</a>
```

Với menu nhỏ chỉ gồm hai ngôn ngữ, dùng tên ngôn ngữ ngắn thường đủ. Nếu có mô tả trong ngoặc, giữ đúng `lang`/hướng của mỗi phần.

### 8.4. Không tự bắt chuyển ngôn ngữ và không quên lựa chọn người dùng

Tự chuyển hướng dựa duy nhất trên IP, vị trí hoặc `Accept-Language` có thể khiến người dùng không đọc được nội dung họ cố mở, hoặc khó quay lại URL đã chia sẻ.

Tốt hơn:

- Giữ URL ổn định cho mỗi phiên bản.
- Cho người dùng **chủ động chọn**.
- Khi có server, có thể dùng `Accept-Language` như **gợi ý ban đầu**, không cấm người dùng truy cập bản khác.
- Nếu lưu lựa chọn, làm rõ cách cookie/session hoạt động theo chính sách riêng tư.
- Khi dịch một bài sâu, link chuyển ngôn ngữ lý tưởng nên dẫn đến **bản dịch cùng bài**, không đưa người dùng về homepage ngôn ngữ khác nếu bản tương ứng tồn tại.

## 9. CSS thích nghi hai chiều bằng logical properties

Một stylesheet viết cho LTR thường dùng `margin-left`, `padding-right`, `border-left` và `text-align:left`. Khi đưa sang trang RTL, những giá trị vật lý có thể khiến khoảng cách, đường viền và hướng canh không còn phù hợp.

### 9.1. Physical khác logical

| CSS theo phía vật lý | CSS logic thường thay thế | Ý nghĩa |
|---|---|---|
| `margin-left` | `margin-inline-start` | Lề **đầu dòng theo hướng inline**. |
| `margin-right` | `margin-inline-end` | Lề **cuối dòng**. |
| `padding-left` | `padding-inline-start` | Khoảng đệm đầu dòng. |
| `padding-right` | `padding-inline-end` | Khoảng đệm cuối dòng. |
| `border-left` | `border-inline-start` | Viền ở phía đầu dòng. |
| `left: 0` | `inset-inline-start: 0` | Định vị theo đầu dòng. |
| `text-align: left` | `text-align: start` | Canh về phía đầu dòng. |
| `width` | `inline-size` khi phù hợp | Kích thước theo trục inline (chú ý writing-mode). |

**Logical properties** phụ thuộc hướng viết và writing mode. Chúng không chỉ “đổi left sang right” cho mọi loại bố cục; phải kiểm tra đúng trục và trường hợp thiết kế thực tế.

### 9.2. Ví dụ thẻ ghi chú thích nghi LTR/RTL

```css
.note {
  border-inline-start: 0.25rem solid #30598a;
  padding-inline-start: 1rem;
  margin-block: 1rem;
  text-align: start;
}
```

Trong trang `dir="ltr"`, viền nằm ở đầu dòng phía trái. Trong trang `dir="rtl"`, viền chuyển về phía phải theo hướng dòng — **không cần hai file CSS riêng**.

### 9.3. Mã, URL và dữ liệu có cấu trúc thường cần hướng riêng

Một trang RTL vẫn có các chuỗi Latin không nên bị đảo thứ tự tùy tiện:

```html
<p lang="ar" dir="rtl">
  افتح الرابط
  <bdi dir="ltr"><code>https://example.org/docs?a=1&amp;b=2</code></bdi>
  لقراءة الإرشادات.
</p>
```

```css
code,
pre {
  direction: ltr;
  unicode-bidi: isolate;
  text-align: start;
}
```

`unicode-bidi: isolate` trong CSS giúp đoạn được coi như một vùng độc lập với văn bản quanh nó trong những ngữ cảnh phù hợp. Đây là **bổ sung trình bày**; với nội dung thực sự cần ngữ nghĩa hướng mà CSS có thể bị thiếu, `dir`/`bdi` vẫn là cách khai báo trong HTML.

Không áp `direction:ltr` lên **toàn trang tiếng Ả Rập** chỉ vì một URL/đoạn code hiển thị sai.

### 9.4. `:dir()` và selector theo thuộc tính

Nếu thật sự cần kiểu khác nhau theo hướng:

```css
:dir(rtl) .language-note {
  font-weight: 600;
}
```

Pseudo-class `:dir(rtl)` xét hướng tính được theo ngữ cảnh; selector `[dir="rtl"]` chỉ khớp **phần tử có thuộc tính `dir="rtl"` được viết trực tiếp**. Hai cách không tương đương hoàn toàn với các hậu duệ kế thừa hướng.

Ưu tiên **logical properties** cho khoảng cách/viền/căn lề thông thường, chỉ thêm style theo ngôn ngữ/hướng khi thật cần.

## 10. Thiết kế dự án thực hành

Bạn sẽ tạo cấu trúc sau trong một thư mục dự án **`multilingual-html/`**:

```text
multilingual-html/
├── vi/
│   └── index.html
├── ar/
│   └── index.html
└── assets/
    └── site.css
```

**Phạm vi chạy được:**

- Link ở hai trang dẫn tới nhau bằng đường dẫn tương đối.
- Cả hai trang có nội dung độc lập, đúng ngôn ngữ/hướng.
- CSS dùng lại được cho cả LTR/RTL.
- Danh sách, bảng nhỏ và disclosure `details` dùng được **không cần JavaScript**.
- Không dùng CDN hay API, nên có thể kiểm tra trong trình duyệt ngay từ file tĩnh.

**Phạm vi chưa triển khai:** backend đăng ký, hệ thống quản lý bản dịch, định dạng ngày/tiền theo dữ liệu người dùng, SEO trên tên miền production. Bài có hướng dẫn mở rộng nhưng không khẳng định các tính năng ấy đã hoạt động.

### 10.1. Tiêu chí nghiệm thu

| Hạng mục | Bằng chứng đạt |
|---|---|
| Đúng ngôn ngữ chính | `html` của bản Việt là `lang="vi"`, bản Ả Rập là `lang="ar"`. |
| Đúng hướng chính | Bản Việt `dir="ltr"`, bản Ả Rập `dir="rtl"`. |
| Chuyển ngôn ngữ | Link Việt ↔ Ả Rập đúng tệp, có `hreflang` và tên link ở ngôn ngữ tương ứng. |
| Trạng thái hiện tại | `aria-current="page"` chỉ xuất hiện trên lựa chọn hiện tại ở mỗi trang. |
| Nội dung tương đương | Heading, đoạn văn, bảng, FAQ được bản địa hóa; không chỉ đổi `lang` trên cùng một câu. |
| Văn bản pha hướng | Tên Latin trong trang RTL và lời chào Ả Rập trong trang LTR có phạm vi phù hợp. |
| HTML ngữ nghĩa | Header, nav, main, section, heading, table caption, details/summary đúng vai trò. |
| CSS | Viền/lề dùng logical properties và hợp lý ở cả hai hướng. |
| Khả năng tiếp cận | Tab/Enter hoạt động, focus nhìn thấy; các label/landmark có tên. |
| Không JS/CSS | Nội dung và link vẫn đọc được, không có nút giả phụ thuộc script. |

## 11. Dựng bộ ba file HTML/CSS

Phần dưới là **nội dung để người học chép vào ba tệp trong dự án riêng**, không phải yêu cầu tạo thêm file ngoài tệp Markdown bài học được giao.

### 11.1. `assets/site.css` — stylesheet dùng chung

```css
:root {
  font-family: system-ui, "Noto Sans", sans-serif;
  color: #1d2d41;
  background: #ffffff;
  line-height: 1.65;
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
}

.page {
  inline-size: min(100% - 2rem, 70ch);
  margin-inline: auto;
}

.site-header {
  padding-block: 1rem;
  border-block-end: 1px solid #c7d1dd;
}

.site-header nav ul {
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 1rem;
  padding: 0;
  margin: 0;
}

.site-header nav + nav {
  margin-block-start: 1rem;
}

.brand {
  font-size: 1.15rem;
  font-weight: 700;
}

a {
  color: #124a83;
}

a[aria-current="page"] {
  font-weight: 700;
  text-decoration-thickness: 0.16em;
}

a:focus-visible,
summary:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

.skip-link {
  position: absolute;
  inset-inline-start: 0.75rem;
  inset-block-start: -100rem;
  padding: 0.65rem;
  background: #ffffff;
  border: 2px solid currentColor;
  z-index: 10;
}

.skip-link:focus {
  inset-block-start: 0.5rem;
}

main {
  padding-block: 1.5rem 2rem;
}

.note {
  border-inline-start: 0.25rem solid #30598a;
  padding-inline-start: 1rem;
  margin-block: 1rem;
}

table {
  border-collapse: collapse;
  inline-size: 100%;
}

th,
td {
  border-block-end: 1px solid #c7d1dd;
  padding: 0.6rem;
  text-align: start;
  vertical-align: top;
}

code,
pre {
  direction: ltr;
  unicode-bidi: isolate;
  text-align: start;
}

code {
  overflow-wrap: anywhere;
}

.site-footer {
  border-block-start: 1px solid #c7d1dd;
  padding-block: 1rem 2rem;
}

@media (max-width: 35rem) {
  .page {
    inline-size: min(100% - 1.25rem, 70ch);
  }
}
```

**Giải thích CSS:**

- `inline-size`, `margin-inline`, `padding-inline-start`, `border-inline-start` và `text-align:start` thích nghi với hướng trang.
- `display:flex` trong menu tạo hàng linh hoạt; thứ tự DOM/link **không bị thay bằng CSS `row-reverse` một cách tùy tiện**, nên thứ tự bàn phím và thứ tự đọc vẫn được kiểm soát từ HTML.
- `code`/ `pre` được xử lý LTR vì ví dụ mã và URL chứa ký tự Latin.
- Skip link chỉ xuất hiện khi có focus; không ẩn bằng `display:none` khiến nó không thể nhận focus.
- Bảng dùng `th` và `scope` trong HTML để diễn đạt quan hệ; CSS chỉ là trình bày.

**Font:** tên font trong ví dụ là ưu tiên, không phải font được tải từ mạng. Nếu máy không có font hỗ trợ Arabic glyph đầy đủ, browser sẽ dùng font fallback; cần kiểm tra font thực tế trên thiết bị và có thể tự host một font được cấp phép nếu dự án yêu cầu. Việc dịch nội dung **không tự giải quyết khả năng hiển thị glyph**.


### 11.2. `vi/index.html` — trang tiếng Việt LTR

```html
<!DOCTYPE html>
<html lang="vi" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">

  <title>Học HTML bằng tiếng Việt | Cổng học HTML</title>
  <meta
    name="description"
    content="Bài thực hành HTML đa ngôn ngữ với điều hướng, bảng và nội dung dễ tiếp cận.">

  <link rel="stylesheet" href="../assets/site.css">
  <link rel="alternate" hreflang="vi"
        href="../vi/index.html">
  <link rel="alternate" hreflang="ar"
        href="../ar/index.html">
</head>
<body>
  <a class="skip-link" href="#main">
    Bỏ qua điều hướng, đến nội dung chính
  </a>

  <header class="site-header">
    <div class="page">
      <p class="brand">
        <a href="index.html">Cổng học HTML</a>
      </p>

      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="#intro">Giới thiệu</a></li>
          <li><a href="#lessons">Bài học</a></li>
          <li><a href="#faq">Câu hỏi thường gặp</a></li>
        </ul>
      </nav>

      <nav aria-label="Chọn ngôn ngữ">
        <ul>
          <li>
            <a href="../vi/index.html"
               hreflang="vi"
               lang="vi"
               dir="ltr"
               aria-current="page">Tiếng Việt</a>
          </li>
          <li>
            <a href="../ar/index.html"
               hreflang="ar"
               lang="ar"
               dir="rtl">العربية</a>
          </li>
        </ul>
      </nav>
    </div>
  </header>

  <main id="main" class="page" tabindex="-1">
    <h1>Học HTML theo từng bước</h1>

    <section id="intro" aria-labelledby="intro-heading">
      <h2 id="intro-heading">Giới thiệu</h2>
      <p>
        Đây là trang học HTML viết bằng tiếng Việt.
        Bố cục dùng hướng trái sang phải, nhưng vẫn
        có thể hiển thị nội dung từ ngôn ngữ khác.
      </p>

      <p class="note">
        Lời chào tiếng Ả Rập:
        <span lang="ar" dir="rtl">أهلًا وسهلًا</span>.
      </p>

      <p>
        Người hướng dẫn:
        <bdi dir="auto">محمد Ali</bdi>.
      </p>

      <p>
        Đường dẫn trong dự án:
        <code dir="ltr">/vi/index.html</code>.
      </p>
    </section>

    <section id="lessons" aria-labelledby="lessons-heading">
      <h2 id="lessons-heading">Các phần học</h2>

      <table>
        <caption>Chủ đề và nội dung chính</caption>
        <thead>
          <tr>
            <th scope="col">Chủ đề</th>
            <th scope="col">Nội dung</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">HTML ngữ nghĩa</th>
            <td>Heading, vùng chính và liên kết.</td>
          </tr>
          <tr>
            <th scope="row">Văn bản đa ngôn ngữ</th>
            <td>Khai báo lang, dir và hướng của tên riêng.</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section id="faq" aria-labelledby="faq-heading">
      <h2 id="faq-heading">Câu hỏi thường gặp</h2>

      <details>
        <summary>Có cần JavaScript để đổi ngôn ngữ không?</summary>
        <p>
          Không. Liên kết Tiếng Việt và العربية
          dẫn đến hai trang HTML riêng.
        </p>
      </details>
    </section>
  </main>

  <footer class="site-footer">
    <div class="page">
      <p>
        Đây là dự án học tập tĩnh, không thu thập
        hay gửi dữ liệu người dùng.
      </p>
    </div>
  </footer>
</body>
</html>
```

**Điểm cần đối chiếu:**

- `html` khai báo `lang="vi" dir="ltr"`.
- Title, description, các heading, điều hướng và caption đều bằng tiếng Việt.
- Link tới trang Ả Rập có **`hreflang="ar"`**, còn chữ `العربية` được đánh dấu **`lang="ar" dir="rtl"`**.
- Link tới chính trang Việt có `aria-current="page"`; link tới bản Ả Rập không có thuộc tính ấy.
- Lời chào tiếng Ả Rập là nội dung khác ngôn ngữ ngắn, được đánh dấu trực tiếp.
- Tên người có hướng chưa chắc chắn nằm trong `bdi`.
- Bảng có `caption`, `thead`, `tbody`, `th[scope]` để giữ ngữ nghĩa.
- `details`/`summary` mở/đóng được bằng tương tác native mà không cần script.
- Link skip tới `main#main`; `tabindex="-1"` cho phép main có thể nhận focus theo chương trình nhưng không thêm nó vào thứ tự Tab thông thường.

### 11.3. `ar/index.html` — trang tiếng Ả Rập RTL

```html
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">

  <title>تعلّم HTML باللغة العربية | بوابة HTML</title>
  <meta
    name="description"
    content="صفحة تعليمية باللغة العربية تعرض التنقل والجدول والمحتوى بطريقة واضحة.">

  <link rel="stylesheet" href="../assets/site.css">
  <link rel="alternate" hreflang="vi"
        href="../vi/index.html">
  <link rel="alternate" hreflang="ar"
        href="../ar/index.html">
</head>
<body>
  <a class="skip-link" href="#main">
    انتقل إلى المحتوى الرئيسي
  </a>

  <header class="site-header">
    <div class="page">
      <p class="brand">
        <a href="index.html">بوابة تعلّم HTML</a>
      </p>

      <nav aria-label="التنقل الرئيسي">
        <ul>
          <li><a href="#intro">مقدمة</a></li>
          <li><a href="#lessons">الدروس</a></li>
          <li><a href="#faq">الأسئلة الشائعة</a></li>
        </ul>
      </nav>

      <nav aria-label="اختر اللغة">
        <ul>
          <li>
            <a href="../vi/index.html"
               hreflang="vi"
               lang="vi"
               dir="ltr">Tiếng Việt</a>
          </li>
          <li>
            <a href="../ar/index.html"
               hreflang="ar"
               lang="ar"
               dir="rtl"
               aria-current="page">العربية</a>
          </li>
        </ul>
      </nav>
    </div>
  </header>

  <main id="main" class="page" tabindex="-1">
    <h1>تعلّم HTML خطوة بخطوة</h1>

    <section id="intro" aria-labelledby="intro-heading">
      <h2 id="intro-heading">مقدمة</h2>
      <p>
        هذه صفحة لتعلّم HTML باللغة العربية.
        يبدأ اتجاه النص من اليمين إلى اليسار،
        مع عرض الرموز اللاتينية داخل النص عند الحاجة.
      </p>

      <p class="note">
        استخدم السمة
        <code dir="ltr">lang="ar"</code>
        لتحديد لغة الصفحة، والسمة
        <code dir="ltr">dir="rtl"</code>
        لتحديد اتجاهها.
      </p>

      <p>
        اسم المدرّس:
        <bdi dir="auto">Nguyễn An</bdi>.
      </p>

      <p>
        مسار الصفحة:
        <code dir="ltr">/ar/index.html</code>.
      </p>
    </section>

    <section id="lessons" aria-labelledby="lessons-heading">
      <h2 id="lessons-heading">الدروس</h2>

      <table>
        <caption>الموضوعات والمحتوى الرئيسي</caption>
        <thead>
          <tr>
            <th scope="col">الموضوع</th>
            <th scope="col">المحتوى</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">عناصر HTML الدلالية</th>
            <td>العناوين والمحتوى الرئيسي والروابط.</td>
          </tr>
          <tr>
            <th scope="row">النص متعدد اللغات</th>
            <td>
              سمات اللغة والاتجاه وعرض الأسماء.
            </td>
          </tr>
        </tbody>
      </table>
    </section>

    <section id="faq" aria-labelledby="faq-heading">
      <h2 id="faq-heading">الأسئلة الشائعة</h2>

      <details>
        <summary>
          هل أحتاج إلى JavaScript لتغيير اللغة؟
        </summary>
        <p>
          لا. تؤدي روابط اللغات إلى صفحتين
          مستقلتين تعملان دون JavaScript.
        </p>
      </details>
    </section>
  </main>

  <footer class="site-footer">
    <div class="page">
      <p>
        هذا مشروع تعليمي ثابت لا يجمع بيانات المستخدمين
        ولا يرسلها إلى أي خادم.
      </p>
    </div>
  </footer>
</body>
</html>
```

**Điểm cần đối chiếu:**

- Tài liệu đặt `lang="ar" dir="rtl"` ở `html`. Không dựa vào CSS `direction:rtl` như phương án thay cho thuộc tính HTML.
- Menu tiếng Ả Rập có nhãn điều hướng, tiêu đề, table caption, summary và footer đã được bản địa hóa.
- Link tiếng Việt viết `Tiếng Việt` và đặt `lang="vi" dir="ltr"`, dù đang nằm trong trang RTL.
- `aria-current="page"` giờ thuộc link `العربية`, không còn trên link Tiếng Việt.
- Đoạn mã `lang="ar"`, `dir="rtl"` và đường dẫn được đặt trong `code dir="ltr"`.
- Tên người dùng chữ Latin đặt trong `bdi dir="auto"`.
- Toàn bộ site vẫn dùng **cùng stylesheet** nhờ CSS logical properties. Nếu bảng hoặc đường viền sai hướng, cần kiểm tra CSS và `dir`, không đảo thứ tự các thẻ `tr`/`td` trong source một cách tùy tiện.

### 11.4. Vì sao dùng cùng ID fragment trên cả hai trang?

Trong hai file, các section cùng dùng:

```text
#intro
#lessons
#faq
```

Điều đó không gây trùng ID vì **mỗi file là một tài liệu riêng**. Trên mỗi trang, ID chỉ xuất hiện một lần. Cùng ID giữa các bản dịch có thể giúp liên kết tới vị trí tương ứng dễ quản lý hơn.

Ngược lại, nếu bạn chèn cả hai bản dịch vào **cùng một tài liệu**, không được tạo hai phần tử cùng `id="intro"`. Lúc đó cần thiết kế ID duy nhất và trạng thái hiển thị của từng phiên bản, hoặc ưu tiên trang tách riêng như ví dụ.

### 11.5. Khác biệt về nội dung là chủ đích, không phải lỗi

Hai trang không cần giống nhau **từng ký tự hoặc từng độ dài dòng**. Bản dịch Ả Rập có thể dài/ngắn hơn, vị trí dấu câu khác, lựa chọn từ khác. Điều quan trọng là **nội dung và chức năng tương đương**:

- Có cùng loại mục và thứ tự ý nghĩa.
- Điều hướng đến đúng nội dung tương ứng.
- Có thông tin cơ bản cho người dùng nếu không có script.
- Thông báo, nhãn, tiêu đề và câu hỏi được viết tự nhiên bằng ngôn ngữ đích.

Dịch từng từ máy móc hoặc hoán đổi `dir` không đủ tạo ra một bản địa hóa chất lượng.

## 12. Chạy dự án và xác minh đường dẫn

### 12.1. Chạy trực tiếp từ file

Mở:

```text
multilingual-html/vi/index.html
```

và:

```text
multilingual-html/ar/index.html
```

bằng trình duyệt. Vì mọi tài nguyên của dự án nằm trong các file tĩnh đã chỉ định:

- Các link `../ar/index.html` và `../vi/index.html` trỏ đúng khi thư mục giữ cấu trúc trên.
- `../assets/site.css` được tìm tương đối từ cả hai thư mục.
- Link fragment `#intro`, `#lessons`, `#faq` trỏ tới section trong chính trang.
- Disclosure `details` hoạt động mà không có JavaScript.

Nếu bạn đổi tên tệp/thư mục, phải cập nhật đường dẫn. Đừng dùng liên kết `href="#"` chỉ làm “placeholder”, vì người dùng có thể bị nhảy về đầu trang thay vì chuyển ngôn ngữ.

### 12.2. Dùng local HTTP server khi cần kiểm tra Network

Nếu môi trường có Python, người học có thể mở terminal **trong thư mục `multilingual-html`** và chạy:

```bash
python -m http.server 8000
```

Sau đó mở:

```text
http://localhost:8000/vi/index.html
http://localhost:8000/ar/index.html
```

Các URL localhost này chỉ đúng khi server thật sự được khởi chạy từ đúng thư mục. Ví dụ không yêu cầu backend xử lý form vì bộ ba file chỉ trình bày **website tĩnh**.

### 12.3. Kiểm tra Network và Elements

Trên từng trang:

1. Vào Network, chọn Document request, xác định URL và HTML body.
2. Sang Elements, chọn `html` và đọc `lang`/`dir`.
3. Kiểm tra `head > title` và `meta[name=description]` đã được dịch.
4. Chọn một link chuyển ngôn ngữ, kiểm tra `href`, `hreflang`, `lang`, `dir` và `aria-current`.
5. Chọn `.note`, xem CSS logical border được đặt ở **inline-start**.
6. Kiểm tra `main`, `nav`, heading, table và các quan hệ `aria-labelledby` trong Accessibility Tree nếu DevTools hỗ trợ.
7. Tắt CSS hoặc chặn stylesheet để xác minh HTML vẫn có đúng nội dung, thứ tự đọc và link.

### 12.4. Dùng Console để tự kiểm tra các thuộc tính

Các dòng sau **chỉ đọc**, không sửa DOM:

```js
console.log(document.documentElement.lang);
console.log(document.documentElement.dir);
console.log(document.documentElement.getAttribute("lang"));
console.log(getComputedStyle(document.documentElement).direction);
console.log(document.title);
```

Bản Việt dự kiến có:

```text
vi
ltr
vi
ltr
Học HTML bằng tiếng Việt | Cổng học HTML
```

Bản Ả Rập dự kiến có:

```text
ar
rtl
ar
rtl
تعلّم HTML باللغة العربية | بوابة HTML
```

**Đừng kết luận chỉ từ `getComputedStyle().direction`** rằng ngôn ngữ đã khai báo đúng. CSS `direction` ảnh hưởng trình bày, còn ngôn ngữ tự nhiên phải được kiểm tra ở `lang` của phần tử.

Kiểm tra link hiện tại:

```js
const currentLanguageLink =
  document.querySelector('nav a[aria-current="page"]');

console.log(currentLanguageLink?.textContent.trim());
console.log(currentLanguageLink?.getAttribute("hreflang"));
```

Trên `/vi/` là Tiếng Việt / `vi`, trên `/ar/` là العربية / `ar`. Nếu có **hai** link cùng `aria-current="page"`, cần sửa.

### 12.5. Phát hiện ID trùng trong cùng một tài liệu

Bạn có thể kiểm tra bằng Console:

```js
const ids = [...document.querySelectorAll("[id]")]
  .map(element => element.id);

const duplicates = [...new Set(
  ids.filter((id, index) => ids.indexOf(id) !== index)
)];

console.log("ID trùng:", duplicates);
```

Trong hai file mẫu độc lập, mong đợi mảng rỗng. Bài kiểm tra ID trùng không tự xác minh mọi quan hệ ARIA; vẫn cần xem các đích `aria-labelledby` và `aria-describedby` có tồn tại và đúng ý nghĩa.

## 13. Kiểm tra bằng bàn phím và trình đọc màn hình

### 13.1. Kịch bản keyboard-only

Lặp lại **trên cả hai phiên bản**:

1. Tải lại trang và **không dùng chuột**.
2. Nhấn `Tab`: focus đầu tiên phải có thể đến skip link “Bỏ qua điều hướng…”/“انتقل إلى المحتوى الرئيسي”.
3. Nhấn Enter để tới vùng chính; kiểm tra trang cuộn/focus phù hợp trên trình duyệt mục tiêu.
4. Dùng `Tab` và `Shift+Tab` qua điều hướng và link ngôn ngữ.
5. Trên bản Việt, Enter tại `العربية` mở trang `/ar/`. Trên bản Ả Rập, Enter tại `Tiếng Việt` trở lại bản Việt.
6. Kiểm tra focus vòng quanh các link/summary **nhìn thấy**, không mất outline.
7. Nhấn Enter hoặc Space ở `summary` để mở/đóng nội dung `details` theo khả năng native của trình duyệt.
8. Dùng link trong menu tới `#lessons` và kiểm tra section tương ứng; Tab để đi tiếp.
9. Ở mức zoom 200% hoặc hơn, xác minh văn bản không bị cắt và vẫn cuộn/đọc được.

Lưu ý: hành vi focus sau fragment navigation có thể khác nhau giữa browser. Kiểm tra **thao tác thực tế**, không chỉ xem URL đã thêm `#main`.

### 13.2. Kiểm tra Accessible Name và ngôn ngữ

Trong Accessibility Tree hoặc trình đọc màn hình khi có:

- Trang Việt được nhận diện ngôn ngữ chính là tiếng Việt; trang Ả Rập là tiếng Ả Rập.
- Hai `nav` có tên phân biệt: điều hướng chính và chọn ngôn ngữ, được dịch đúng.
- Link ngôn ngữ được công bố với tên **Tiếng Việt** và **العربية**; lựa chọn hiện tại có `aria-current="page"`.
- `h1` và các `h2` giúp điều hướng theo heading.
- Bảng có caption và cột/hàng có header.
- Tên/ngữ cảnh khác ngôn ngữ có đánh dấu `lang`/`dir` phù hợp.
- `details`/`summary` được nhận diện là disclosure có trạng thái mở/đóng, theo khả năng hỗ trợ của trình đọc màn hình.

**Giới hạn:** giọng đọc thực tế phụ thuộc bộ giọng cài đặt, công cụ và browser. Nếu không có giọng Arabic, một screen reader có thể đọc sai dù HTML đã khai báo đúng; hãy ghi rõ môi trường thay vì khẳng định markup chắc chắn sai.

### 13.3. Kiểm tra văn bản hai chiều trực quan

Trong bản Ả Rập:

- Heading và đoạn văn có hướng cơ sở RTL.
- Chữ Latin `HTML` không bị đảo từng ký tự.
- Mã `lang="ar"`, đường dẫn `/ar/index.html` giữ thứ tự có nghĩa.
- Tên Latin `Nguyễn An` không làm dấu chấm/dấu hai chấm chạy vào vị trí khó đọc.
- Thanh điều hướng, viền ghi chú và table alignment hợp với RTL.
- Thứ tự Tab vẫn theo DOM, không bị thay đổi **chỉ để tạo hiệu ứng đảo bằng CSS**.

Trong bản Việt, thử lời chào tiếng Ả Rập và tên `محمد Ali` để tìm lỗi tương tự ở chiều ngược.

### 13.4. Tắt JavaScript hoặc CSS

Bộ ba file mẫu **không có JS**, nên link/heading/table/FAQ không phụ thuộc script. Đây là phương án tránh một lớp lỗi tải tài nguyên.

Khi bỏ CSS, nội dung vẫn phải đúng thứ tự và sử dụng được. Chỉ báo focus dựa vào CSS có thể đổi kiểu hoặc trở về mặc định browser; điều quan trọng là **không dùng CSS để tạo ngữ nghĩa không tồn tại trong HTML**.

## 14. Mở rộng bản địa hóa ngoài `lang` và `dir`

### 14.1. Tiêu đề, description và văn bản thay thế ảnh

Không chỉ dịch `body`. Trong mỗi phiên bản cần chú ý:

```html
<title>Học HTML bằng tiếng Việt</title>
<meta name="description"
      content="Hướng dẫn HTML với ví dụ tiếng Việt.">

<img src="../assets/html-diagram.png"
     alt="Sơ đồ tài liệu HTML gồm head và body.">
```

Phiên bản Ả Rập cần title, description và `alt` **bằng tiếng Ả Rập** nếu ảnh thể hiện cùng thông tin. Tên file ảnh có thể giữ nguyên; nội dung thay thế và caption phải phục vụ ngôn ngữ người đọc.

Không dùng `alt="image"` cho mọi ảnh, và đừng dùng ảnh có chữ không thể bản địa hóa làm cách duy nhất cung cấp thông tin.

### 14.2. Ngày, giờ và số liệu có thể cần định dạng theo locale

HTML có thể giữ giá trị máy đọc được và hiển thị chuỗi theo ngôn ngữ:

```html
<!-- Bản Việt -->
<time datetime="2026-12-16">16/12/2026</time>

<!-- Bản Ả Rập, chỉ là một lựa chọn trình bày -->
<time datetime="2026-12-16" lang="ar" dir="rtl">
  ١٦ ديسمبر ٢٠٢٦
</time>
```

`datetime` lưu thời điểm/ngày có định dạng máy đọc được; text hiển thị được chọn cho người đọc. Các quy ước ngày/giờ/số có thể khác giữa vùng và yêu cầu sản phẩm. Đừng giả định mọi người đọc tiếng Ả Rập dùng cùng một bộ chữ số hoặc cùng dạng ngày.

Nếu sau này dùng JS để định dạng ngày/số:

```js
const date = new Date(Date.UTC(2026, 11, 16, 12));

console.log(new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "long",
  timeZone: "UTC"
}).format(date));

console.log(new Intl.DateTimeFormat("ar", {
  dateStyle: "long",
  timeZone: "UTC"
}).format(date));
```

Kết quả hiển thị **phụ thuộc locale data của runtime**, có thể khác dấu câu/chữ số. `Intl` là cơ chế định dạng, không thay ngôn ngữ tự nhiên trong `html[lang]` và không tự dịch title/heading.

**Đừng tự biến mọi ngày sang kiểu RTL bằng cách đảo ký tự**. Chọn locale thích hợp, định dạng theo yêu cầu và thử bằng mắt lẫn công nghệ hỗ trợ.

### 14.3. Ngôn ngữ của thông báo động

Nếu một sản phẩm thực thêm JS, thông báo phải phù hợp ngôn ngữ trang:

```js
const messages = {
  vi: "Đã cập nhật kết quả.",
  ar: "تم تحديث النتائج."
};

const locale = document.documentElement.lang;
const status = document.getElementById("status");

if (status) {
  status.textContent = messages[locale] ?? messages.vi;
}
```

Đây là **mẫu nguyên lý**, giả sử bạn có vùng `#status` và chỉ dùng `vi`/`ar`. Sản phẩm thật cần chiến lược fallback khi locale có subtag như `vi-VN`, không nên dựa vào truy vấn string equality sơ sài cho mọi locale.

Với nội dung status có cả tên riêng của người dùng, tạo DOM bằng `textContent` và `bdi` phù hợp; không lắp ghép chuỗi HTML không tin cậy.

### 14.4. Bản dịch không nên tạo URL hoặc điều khiển giả

Không dịch `href="../ar/index.html"` thành một chuỗi ngôn ngữ tự nhiên gây vỡ đường dẫn, trừ khi bạn **có thiết kế route đã triển khai** tương ứng. Những thứ cần quản lý riêng:

- **Chuỗi UI:** được dịch.
- **URL và route:** phải khớp file/server thật.
- **ID fragment:** giữ nhất quán hoặc tạo mapping.
- **Dữ liệu kỹ thuật:** mã, email, token và định dạng máy có quy tắc riêng.
- **Tên thương hiệu:** kiểm tra quy tắc thương hiệu, không tự dịch vô điều kiện.

Người dùng không nên bị đưa tới một URL 404 chỉ vì ứng dụng “dịch tên tệp” mà chưa tạo trang đích.

## 15. Ma trận kiểm thử dự án hai ngôn ngữ

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
|---|---|---|
| L01 | Mở `/vi/index.html` | `html[lang=vi][dir=ltr]` và nội dung tiếng Việt. |
| L02 | Mở `/ar/index.html` | `html[lang=ar][dir=rtl]` và nội dung tiếng Ả Rập. |
| L03 | Chọn العربية ở bản Việt | Điều hướng đúng trang Ả Rập, không cần JS. |
| L04 | Chọn Tiếng Việt ở bản Ả Rập | Điều hướng đúng trang Việt, không cần JS. |
| L05 | Kiểm tra link hiện tại | Chỉ một link có `aria-current="page"`, đúng ngôn ngữ hiện tại. |
| L06 | Kiểm tra `hreflang` | Link vi → vi, ar → ar; các tài nguyên tồn tại. |
| L07 | Kiểm tra link label | Chữ العربية có `lang=ar`, Tiếng Việt có `lang=vi`. |
| L08 | Nội dung tiếng Ả Rập trong bản Việt | Có phạm vi `lang=ar dir=rtl`. |
| L09 | Mã Latin trong bản Ả Rập | Không bị đảo ký tự, hướng LTR hợp lý. |
| L10 | Tên Latin trong đoạn RTL | `bdi` giúp cô lập, dấu câu không gây nhầm. |
| L11 | Tên Arabic trong đoạn LTR | Có cách xử lý hướng pha trộn phù hợp. |
| L12 | Chuyển link menu `#lessons` | Đi tới section tương ứng của cùng trang. |
| L13 | Kiểm tra title/description | Mỗi trang chứa metadata đã bản địa hóa. |
| L14 | Kiểm tra heading/landmark | `h1` đúng và nav có tên phân biệt. |
| L15 | Kiểm tra bảng | Caption/header/cell ngữ nghĩa đúng ở hai trang. |
| L16 | Dùng Tab/Shift+Tab | Focus có thể thấy và thứ tự hợp lý. |
| L17 | Kích hoạt skip link | Tới vùng `main` phù hợp. |
| L18 | Mở FAQ bằng keyboard | `details` hoạt động native. |
| L19 | Tắt JavaScript | Link chuyển ngôn ngữ và nội dung vẫn dùng được. |
| L20 | Tắt CSS | Nội dung và thứ tự đọc không biến mất. |
| L21 | Màn hình nhỏ/zoom 200% | Không mất chữ, có thể cuộn để đọc khi cần. |
| L22 | Kiểm tra text tiếng Ả Rập | Không sai font glyph/ký tự rời hoặc dấu câu bất thường. |
| L23 | Dùng screen reader có voice tương ứng | Ngôn ngữ/tên các vùng/link được đọc phù hợp trong môi trường hỗ trợ. |
| L24 | Chạy HTML validator | Không có lỗi cấu trúc hoặc quan hệ thẻ cần sửa. |
| L25 | Dùng Console kiểm tra ID | Không có ID trùng trong mỗi tài liệu. |
| L26 | Xem meta alternate trên hai trang | Mỗi bản đều liên kết tới cả vi/ar tương ứng. |
| L27 | Kiểm tra CSS `border-inline-start` | Viền theo đầu dòng ở LTR và RTL. |
| L28 | Kiểm tra hỗn hợp số/ký tự kỹ thuật | Không đảo định dạng máy hoặc sai trật tự URL/email. |

Đây là **ma trận kiểm thử dự kiến**, không phải bằng chứng các trình duyệt đã được chạy. Khi thực hành, thêm cột **trình duyệt/phiên bản, kết quả thực tế, đạt/chưa đạt/chưa kiểm chứng**. Các trường hợp screen reader phụ thuộc môi trường đã cài đặt; không nên tự đánh dấu đạt nếu chưa thử.

## 16. Các lỗi thường gặp và hướng sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ đặt `lang=ar` nhưng không đặt `dir` trên trang RTL. | Hướng cơ sở có thể không phù hợp. | Đặt cả `lang="ar" dir="rtl"` khi đúng nội dung. |
| Đổi `dir=rtl` rồi giữ toàn bộ text tiếng Việt. | Không tạo bản dịch; bố cục có thể khó đọc. | Cung cấp nội dung thực sự được bản địa hóa. |
| Dùng `lang="Vietnamese"`. | Không phải BCP 47 language tag hợp lệ. | Dùng `vi`. |
| Dùng `lang` để “sửa” đoạn mã Latin bị đảo. | Hướng và ngôn ngữ là hai khái niệm khác. | Dùng `dir=ltr` cho mã khi cần. |
| Dùng `bdo` cho mọi câu tiếng Ả Rập. | Ghi đè thứ tự hiển thị không cần thiết. | Dùng container `dir=rtl`, `bdi` cho tên động. |
| Tên người dùng xen vào câu RTL không được isolate. | Dấu câu và thứ tự hiển thị có thể gây nhầm. | `bdi dir=auto` hoặc vùng có hướng đã biết. |
| Dùng `innerHTML` để hiển thị tên động. | Có nguy cơ chèn markup nguy hiểm. | `textContent` và phần tử bdi phù hợp. |
| Căn trái mọi thành phần bằng `margin-left`. | RTL không được phản chiếu tự nhiên. | Logical properties. |
| Dùng `flex-direction:row-reverse` bừa để “đổi RTL”. | Trực quan và thứ tự focus/DOM có thể lệch. | Đặt `dir` đúng, giữ thứ tự ngữ nghĩa. |
| Dùng `button` đổi ngôn ngữ nhưng chỉ chạy bằng JS. | Không hoạt động khi JS bị chặn. | Link tới URL bản dịch thật. |
| Link tiếng Ả Rập chỉ có `hreflang=ar`. | Không mô tả rõ ngôn ngữ của nhãn link hiện tại. | Đặt `lang=ar` trên text link. |
| Mọi link ngôn ngữ đều có `aria-current=page`. | Thông báo sai trang hiện tại. | Chỉ đặt trên phiên bản đang mở. |
| Dùng cờ quốc gia thay tên ngôn ngữ. | Nhầm nước và ngôn ngữ, khó nhận diện. | Tên ngôn ngữ viết bằng chính ngôn ngữ ấy. |
| Header/alt/form error vẫn tiếng Việt trên trang Ả Rập. | Trải nghiệm lẫn ngôn ngữ, kém tiếp cận. | Bản địa hóa toàn bộ nội dung người dùng đọc. |
| `hreflang` chỉ tới URL không tồn tại. | Menu/SEO sai, có thể 404. | Kiểm tra URL thật và liên kết hai chiều. |
| Chỉ thay `html.lang` ở runtime. | Nội dung chưa dịch, heading/title vẫn cũ. | Đồng bộ nội dung, direction, title, labels và URL/state. |
| Tắt JavaScript khiến toàn bộ menu biến mất. | Mất điều hướng thiết yếu. | Link native và HTML nền. |
| Ép dịch tên thư viện hoặc URL kỹ thuật. | Dễ làm vỡ route/identifier. | Tách nội dung dịch khỏi dữ liệu kỹ thuật. |

## 17. Bài kiểm tra chất lượng nội dung và bản dịch

Cú pháp hợp lệ chưa bảo đảm bản địa hóa tốt. Trước bàn giao, nên đánh giá:

1. **Độ tương đương nội dung:** cả hai bản có cùng chức năng và thông tin chính không?
2. **Tự nhiên trong tiếng đích:** bản Ả Rập có được người biết tiếng đích rà soát không? Dịch máy chưa được kiểm chứng có thể chứa lỗi nghĩa hoặc ngữ pháp.
3. **Tên và thuật ngữ:** tên thương hiệu, mã HTML, tên file, định danh và dữ liệu người dùng được xử lý đúng quy tắc riêng không?
4. **Số liệu, ngày giờ và đơn vị:** định dạng/ý nghĩa có phù hợp locale và không làm sai dữ liệu không?
5. **Accessibility:** name/role/state, heading, nhãn, status và thứ tự focus được thử trên cả hai bản chưa?
6. **Hướng hai chiều:** dấu câu cạnh Latin/Arabic/số có bị đảo hoặc lẫn vào vùng sai không?
7. **Màn hình nhỏ:** độ dài bản dịch có làm tràn menu, nút hoặc ô nhập không?
8. **Fallback:** khi CSS hoặc JS lỗi, link/HTML native còn dùng được không?
9. **Liên kết sâu:** từ một bài sâu, chuyển sang bản dịch **cùng bài** nếu tồn tại, thay vì mất vị trí học?
10. **Quy trình bảo trì:** khi thêm mục mới ở bản Việt, nhóm có phát hiện bản Ả Rập còn thiếu không?

Đừng hiểu một điểm số Lighthouse/validator hoặc một screenshot đẹp là bằng chứng toàn bộ chất lượng ngôn ngữ đã đạt. **QA ngôn ngữ và QA kỹ thuật** là hai công việc bổ sung cho nhau.


## 18. Bài tập thực hành

Các bài tập dùng chính dự án **`multilingual-html/`** ở mục 10–11. Nếu thêm file trong máy của người học, hãy cập nhật đúng đường dẫn và giữ tệp gốc để đối chiếu. Các câu hỏi dưới đây **không phụ thuộc vào dịch vụ bên ngoài**, trừ những bài nêu rõ trường hợp cần backend.

### Bài 1 — Xác định tag ngôn ngữ và hướng

Xét các yêu cầu:

1. Một trang tài liệu bằng tiếng Việt.
2. Một trang giới thiệu bằng tiếng Ả Rập với hướng RTL.
3. Một đoạn trích tiếng Anh trong trang tiếng Việt.
4. Một trang tiếng Trung chữ phồn thể.
5. Một trang tiếng Serbia chữ Latin.
6. Một tài liệu tiếng Anh đặc trưng cho người dùng Hoa Kỳ.

Hãy viết các khai báo `lang` phù hợp, và `dir` khi có căn cứ xác định hướng. Giải thích vì sao **`lang="Arabic"`** và **`lang="VN"`** không thay cho language tag BCP 47.

### Bài 2 — Phân biệt năm thuộc tính/khái niệm

Điền vào bảng:

| Yêu cầu | Thuộc tính/cơ chế đúng |
|---|---|
| Xác định ngôn ngữ tự nhiên của đoạn `<p>`. | ? |
| Xác định hướng cơ sở của đoạn Ả Rập. | ? |
| Cho biết URL link trỏ đến phiên bản tiếng Việt. | ? |
| Gợi ý tên thư viện không nên dịch tự động. | ? |
| Cô lập tên người chưa biết hướng trong câu RTL. | ? |

Viết một ví dụ ngắn cho mỗi dòng và giải thích vì sao `hreflang` không tự đặt ngôn ngữ của **nhãn link**.

### Bài 3 — Sửa HTML sai

Trang Ả Rập đang có:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>تعلم HTML</title>
</head>
<body>
  <h1>تعلم HTML</h1>
  <p>مرحبًا بكم</p>
</body>
</html>
```

Hãy:

1. Chỉ ra hai thuộc tính sai/thiếu ở `html`.
2. Sửa để hướng cơ sở đúng.
3. Thêm `main` và heading đúng ngữ nghĩa.
4. Giải thích vì sao đặt CSS `direction:rtl` lên một `p` đơn lẻ **không đủ** để hoàn thiện khai báo ngôn ngữ của toàn tài liệu.
5. Nêu một phép kiểm tra bằng Console.

### Bài 4 — Biến link chuyển ngôn ngữ thành điều hướng thật

Một dự án có hai trang `/vi/index.html` và `/ar/index.html`. Nhóm viết:

```html
<button onclick="switchLanguage()">العربية</button>
```

Yêu cầu:

1. Thay bằng link đúng URL từ trang Việt.
2. Đặt `hreflang`, `lang` và `dir` phù hợp trên link.
3. Thêm link tiếng Việt đang là trang hiện tại với `aria-current="page"`.
4. Viết phần menu tương ứng trên trang Ả Rập, đổi trạng thái current.
5. Chứng minh được đổi ngôn ngữ khi tắt JavaScript.

### Bài 5 — Văn bản LTR nằm trong câu RTL

Xét các chuỗi trong một trang tiếng Ả Rập:

- Tên người: `Nguyễn An`.
- Tên người: `مريم`.
- Đường dẫn: `/docs/HTML?v=2`.
- Mã kỹ thuật: `<html lang="ar">`.

Hãy viết HTML để:

1. Dùng `bdi dir="auto"` cho tên người chưa biết hướng.
2. Giữ đường dẫn và code hiển thị từ trái sang phải trong vùng thích hợp.
3. Đặt ngôn ngữ đúng cho đoạn **văn bản tự nhiên** nếu thực sự khác ngôn ngữ.
4. Giải thích vì sao dùng `bdo dir="rtl"` cho mã kỹ thuật có thể gây khó đọc.

### Bài 6 — Viết lại CSS bằng logical properties

CSS ban đầu:

```css
.card {
  margin-left: 16px;
  padding-right: 20px;
  border-left: 4px solid #2c4d7e;
  text-align: left;
}

.skip-link {
  position: absolute;
  left: 8px;
}
```

Yêu cầu:

1. Đổi các thuộc tính cần phụ thuộc hướng sang logical properties.
2. Giải thích ý nghĩa `inline-start` và `inline-end`.
3. Nêu điều gì xảy ra với viền của `.card` khi chuyển từ LTR sang RTL.
4. Vì sao `flex-direction: row-reverse` không phải cách sửa mặc định cho mọi menu RTL?
5. Thử ở hai trang bằng DevTools Computed.

### Bài 7 — Nhãn form và dữ liệu người dùng

Một trang tiếng Ả Rập có form email, tên và lời nhắn.

Hãy thiết kế:

- `label` bằng tiếng Ả Rập, nối đúng input qua `for`/`id`.
- Email đặt `dir="ltr"` khi phù hợp.
- Tên và textarea có `dir="auto"` khi chưa biết hướng nhập.
- `aria-describedby` trỏ đến đoạn hướng dẫn hoặc lỗi có nội dung tiếng Ả Rập.
- Nút submit có tên rõ nghĩa.

Sau đó giải thích:

1. Vì sao `lang="ar"` không đảm bảo email tự được trình bày LTR.
2. `dir="auto"` không phát hiện ngôn ngữ đúng tuyệt đối ra sao?
3. Tại sao HTML form **không có backend** chưa thể được coi là đã gửi dữ liệu thành công?
4. Cách tránh làm mất dữ liệu người dùng khi đổi ngôn ngữ động.

### Bài 8 — Bản địa hóa metadata và liên kết alternate

Cho website `https://learn.example.org/vi/html` và `https://learn.example.org/ar/html` cùng một bài được dịch.

Viết đoạn `head` cho mỗi trang gồm:

1. `title` bằng ngôn ngữ tương ứng.
2. `meta name="description"` đã dịch.
3. Hai `link rel="alternate" hreflang` dẫn tới URL vi và ar.
4. Một giải thích ngắn vì sao `hreflang` không thay menu người dùng.
5. Nêu điều kiện trước khi cân nhắc dùng `x-default`.

### Bài 9 — Bảng và hình ảnh ở cả hai phiên bản

Thêm một bảng về các phần HTML và một ảnh minh họa vào dự án.

Yêu cầu:

1. Bảng có `caption`, `thead`, `tbody` và `th[scope]` phù hợp.
2. Caption, tiêu đề cột và text trong ô được dịch.
3. Ảnh có `alt` mô tả nội dung **bằng ngôn ngữ của trang**.
4. Thử bản RTL ở viewport hẹp, không đảo thủ công thứ tự dữ liệu chỉ để “trông như RTL”.
5. Giải thích khi nào nên dùng `figure`/`figcaption`.

### Bài 10 — Thử tài liệu khi CSS/JS không tải

Trên hai trang mẫu:

1. Tắt JavaScript.
2. Chặn `../assets/site.css` hoặc tắt style trong DevTools.
3. Dùng Tab/Shift+Tab qua các link.
4. Nhấn Enter trên link chuyển phiên bản.
5. Mở `details` bằng bàn phím.
6. Kiểm tra bảng, heading và tên vùng có còn trong DOM không.
7. Nêu chức năng nào trong website tĩnh này **không cần script**, và chức năng nào trong website thực sẽ cần backend.
8. Lập báo cáo kèm môi trường, kết quả mong đợi và kết quả thực tế.

### Bài 11 — Chẩn đoán lỗi pha trộn hai chiều

Giả sử báo cáo người dùng:

> “Ở bản tiếng Ả Rập, dòng ‘اسم المستخدم: Nguyen-123.’ có dấu chấm nằm bất thường và đường dẫn `/ar/account?ref=12` trông đảo lộn.”

Hãy:

1. Xác định vùng đang mang `dir="rtl"`.
2. Bọc tên người bằng phần tử giúp cô lập hướng.
3. Đặt hướng cho đường dẫn kỹ thuật.
4. Tránh chèn Unicode directional controls thủ công bừa bãi để vá một trường hợp.
5. Giải thích sự khác biệt giữa **thứ tự ký tự lưu trữ** và **thứ tự hiển thị**.
6. Đề xuất thử thêm tên Arabic, tên Latin, chuỗi chỉ có số và chuỗi bắt đầu bằng dấu câu.

### Bài 12 — Bản địa hóa thời gian

Một bài học xuất bản ngày 16 tháng 12 năm 2026.

1. Viết `<time datetime="2026-12-16">` cho bản Việt với text phù hợp.
2. Viết bản Ả Rập với text được bản địa hóa.
3. Giải thích vì sao `datetime` không nên được “dịch” thành một chuỗi tùy tiện.
4. Dùng `Intl.DateTimeFormat` để thử định dạng với `vi-VN` và `ar`.
5. Vì sao không có một định dạng số/ngày duy nhất cho mọi người dùng tiếng Ả Rập?

### Bài 13 — Đánh giá công cụ đổi ngôn ngữ viết bằng JavaScript

Một ứng dụng dùng:

```js
document.documentElement.lang = "ar";
document.documentElement.dir = "rtl";
```

nhưng không dịch heading, form label, lỗi và title.

Hãy:

1. Chỉ ra những gì đoạn code thực sự thay.
2. Liệt kê ít nhất sáu thành phần cần đồng bộ nếu chuyển ngôn ngữ tại chỗ.
3. Nêu rủi ro nếu thay `main.innerHTML` khi người dùng đang gõ.
4. So sánh với mô hình URL riêng của dự án tĩnh.
5. Đề xuất trường hợp phù hợp để dùng server-side localization hoặc client-side localization.

### Bài 14 — Viết báo cáo nghiệm thu dự án

Tạo một báo cáo kiểm thử có ít nhất **12 trường hợp** dựa trên mục 15, gồm:

- `lang` và `dir` ở hai trang.
- Đổi ngôn ngữ qua link native.
- Trạng thái `aria-current`.
- Truy cập bằng Tab và skip link.
- Tên nav/heading/bảng.
- Tên riêng RTL/LTR, đường dẫn Latin.
- CSS logical border.
- Tắt JS/CSS.
- Zoom hoặc màn hình hẹp.
- Một phép thử screen reader hoặc ghi rõ **chưa kiểm chứng** nếu không có môi trường.
- HTML validator và link không 404.

Ghi rõ **môi trường, thao tác, mong đợi, thực tế, trạng thái**, không chép mỗi danh sách mong đợi rồi tự đánh dấu đạt.

## 19. Hướng dẫn tự đối chiếu

<details>
<summary>Mở gợi ý đáp án và cách đánh giá</summary>

**Bài 1:** Ví dụ: `vi` + `ltr`; `ar` + `rtl`; `en` trên đoạn tiếng Anh; `zh-Hant` cho hệ chữ phồn thể; `sr-Latn`; `en-US`. Chọn `dir` theo hướng của nội dung thực tế và ngữ cảnh, không tự suy ra rằng mọi trang cùng ngôn ngữ bắt buộc có một hướng trong mọi trường hợp. `Vietnamese`/`VN` không phải language tags tương ứng với tiếng Việt.

**Bài 2:** `lang` mô tả ngôn ngữ phần tử; `dir` mô tả hướng; `hreflang` mô tả ngôn ngữ URL đích; `translate="no"` là gợi ý không dịch tự động; `bdi dir="auto"` cô lập tên chưa biết hướng. Trên link Ả Rập cần `lang=ar` cho nhãn link, không chỉ `hreflang=ar`.

**Bài 3:** Sửa thành:

```html
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8">
  <title>تعلّم HTML</title>
</head>
<body>
  <main>
    <h1>تعلّم HTML</h1>
    <p>مرحبًا بكم</p>
  </main>
</body>
</html>
```

Kiểm tra `document.documentElement.lang` và `document.documentElement.dir`. CSS direction không thay khai báo ngôn ngữ.

**Bài 4:** Ở bản Việt:

```html
<nav aria-label="Chọn ngôn ngữ">
  <a href="../vi/index.html"
     hreflang="vi" lang="vi" dir="ltr"
     aria-current="page">Tiếng Việt</a>
  <a href="../ar/index.html"
     hreflang="ar" lang="ar" dir="rtl">العربية</a>
</nav>
```

Ở bản Ả Rập, dịch `aria-label` thành `اختر اللغة`, đặt `aria-current="page"` trên link العربية. Link hoạt động không cần JS.

**Bài 5:** Ví dụ:

```html
<p lang="ar" dir="rtl">
  اسم الطالب: <bdi dir="auto">Nguyễn An</bdi>.
  المسار: <bdi dir="ltr"><code>/docs/HTML?v=2</code></bdi>.
</p>
```

`bdi` cô lập tên; `code`/ `dir=ltr` diễn đạt đường dẫn. Với đoạn ngôn ngữ tự nhiên khác, thêm `lang` theo ngôn ngữ thật. Tránh `bdo` chỉ để hiển thị một URL.

**Bài 6:** Ví dụ:

```css
.card {
  margin-inline-start: 16px;
  padding-inline-end: 20px;
  border-inline-start: 4px solid #2c4d7e;
  text-align: start;
}
.skip-link {
  position: absolute;
  inset-inline-start: 8px;
}
```

Viền đi theo đầu dòng, nên đổi phía khi chuyển RTL. Dùng `row-reverse` không kiểm soát đúng ngữ nghĩa và có thể làm trật tự trực quan khác thứ tự bàn phím, cần thận trọng.

**Bài 7:** Form có thể bắt đầu:

```html
<form lang="ar" dir="rtl"
      action="/ar/contact" method="post">
  <label for="name">الاسم</label>
  <input id="name" name="name"
         dir="auto" autocomplete="name">

  <label for="email">البريد الإلكتروني</label>
  <input id="email" name="email"
         type="email" dir="ltr"
         aria-describedby="email-help">
  <p id="email-help">أدخل عنوانًا صالحًا.</p>

  <label for="message">الرسالة</label>
  <textarea id="message" name="message"
            dir="auto"></textarea>

  <button type="submit">إرسال</button>
</form>
```

Cần backend thực sự cho URL action; `dir=auto` chỉ chọn hướng, không dịch hoặc kiểm tra nội dung.

**Bài 8:** Mỗi trang cần title/description riêng và cùng bộ alternate URL:

```html
<link rel="alternate" hreflang="vi"
      href="https://learn.example.org/vi/html">
<link rel="alternate" hreflang="ar"
      href="https://learn.example.org/ar/html">
```

`hreflang` không tạo menu hay tự chuyển trang. `x-default` chỉ có ý nghĩa khi tồn tại một URL mặc định/trang chọn ngôn ngữ phù hợp.

**Bài 9:** Bảng bản địa hóa phải có caption/header thật; ảnh truyền tải thông tin cần `alt` phù hợp. Dùng `figure`/`figcaption` khi ảnh hoặc bảng là nội dung độc lập cần chú thích liên kết với nó; đừng dùng figcaption thay `alt` trong mọi trường hợp.

**Bài 10:** Bộ ba file mẫu không cần JS cho chuyển ngôn ngữ, link fragment, bảng và FAQ. Khi CSS lỗi, cấu trúc HTML vẫn tồn tại. Nếu thử thêm form động, phải tách khả năng nhập/constraint validation native khỏi **việc server nhận và xử lý submit**.

**Bài 11:** Bọc tên bằng `bdi dir=auto`, URL bằng đoạn `dir=ltr`. Hướng và phân bố punctuation dựa vào Unicode BiDi; thứ tự bytes/ký tự trong string không nên bị đảo thủ công chỉ để khớp ảnh chụp. Test thêm chuỗi rỗng, số, Latin/Arabic pha trộn.

**Bài 12:** Ví dụ:

```html
<time datetime="2026-12-16">16/12/2026</time>
<time datetime="2026-12-16" lang="ar" dir="rtl">
  ١٦ ديسمبر ٢٠٢٦
</time>
```

`datetime` vẫn ở định dạng máy đọc được. Chuỗi hiển thị phải theo yêu cầu locale/người dùng, không dùng một giả định chung cho mọi quốc gia Ả Rập.

**Bài 13:** Đoạn JS chỉ đổi `html.lang` và `html.dir`. Cần đồng bộ title, heading, label, aria-label, status/error, alt/caption, date/number, menu/current route và những đoạn khác ngôn ngữ; giữ focus và dữ liệu nhập khi thay nội dung. Hai URL tĩnh đơn giản hơn cho bài thực hành chỉ có hai trang.

**Bài 14:** Mỗi hàng báo cáo phải có **bước, mong đợi, thực tế, trạng thái**. Nếu chưa có screen reader/hosting/backend, ghi **chưa kiểm chứng** thay vì kết luận đạt. Báo cáo nên kèm ảnh/chụp DOM không chứa dữ liệu nhạy cảm khi cần.

</details>

## 20. Checklist bàn giao trang nhiều ngôn ngữ

### 20.1. HTML, ngôn ngữ và hướng

- [ ] Mỗi phiên bản có `<!DOCTYPE html>`, `<html lang>`, `<head>`, `<body>` đúng cấu trúc.
- [ ] `lang` là BCP 47 tag phù hợp ngôn ngữ nội dung, không phải tên quốc gia hoặc tên tiếng Anh tùy ý.
- [ ] `dir` ở `html` phù hợp hướng chính; không giả định `lang` tự chuyển hướng.
- [ ] Đoạn ngoại ngữ có `lang` riêng khi thật sự cần.
- [ ] Tên người/chuỗi động xen hướng được isolate bằng `bdi` hoặc vùng `dir` phù hợp.
- [ ] Mã nguồn, URL và ký hiệu kỹ thuật hiển thị theo thứ tự dễ hiểu; không ép đảo bằng `bdo` tùy tiện.
- [ ] Không dùng ký tự điều khiển hướng Unicode ẩn như một cách sửa mọi lỗi nếu có thể giải quyết rõ bằng HTML/CSS.

### 20.2. Nội dung, liên kết và metadata

- [ ] Mỗi trang có title, description, heading, nav, footer và văn bản **được bản địa hóa**.
- [ ] Link chuyển ngôn ngữ là `a[href]` trỏ đến bản dịch tồn tại, không phụ thuộc JS.
- [ ] `hreflang` mô tả đúng **tài nguyên đích**; `lang` mô tả đúng **nhãn link**.
- [ ] Chỉ link trang hiện tại có `aria-current="page"` trong menu lựa chọn.
- [ ] Mỗi bản khai báo các alternate links phù hợp khi dùng SEO đa ngôn ngữ.
- [ ] Không đặt `x-default` hoặc canonical thiếu suy xét khi chưa có URL/chiến lược thật.
- [ ] Các ID trong từng tài liệu là duy nhất, link fragment/ARIA trỏ đúng.
- [ ] Hình ảnh thông tin có `alt` được dịch, bảng có caption/header.
- [ ] Ngày, giờ, số và đơn vị được kiểm tra theo yêu cầu locale, không dịch định dạng máy một cách tùy tiện.

### 20.3. CSS, khả năng tiếp cận và phục hồi

- [ ] CSS dùng `margin-inline`, `padding-inline`, `border-inline-start` và `text-align:start` khi phù hợp.
- [ ] Không đảo CSS flex/grid tùy tiện khiến thứ tự trực quan lệch DOM/focus.
- [ ] Header, nav, main, heading, link, button/form (nếu có), table và details giữ ngữ nghĩa.
- [ ] Tên vùng `aria-label`/`aria-labelledby` được bản địa hóa đúng.
- [ ] Có skip link và focus indicator nhìn thấy bằng bàn phím.
- [ ] Cụm Latin/Arabic gần dấu câu được thử bằng mắt, đặc biệt ở bản RTL.
- [ ] Nội dung vẫn đọc được khi CSS không tải; link chuyển ngôn ngữ hoạt động khi JS tắt.
- [ ] Nếu có form, dữ liệu nhập/focus/lỗi được xử lý đúng khi chuyển ngôn ngữ; server xử lý thật.
- [ ] Đã thử viewport nhỏ, zoom cao, font fallback và công nghệ hỗ trợ khi có.

### 20.4. Quy trình kiểm thử

- [ ] Đã mở cả hai trang với đường dẫn đúng và không gặp 404.
- [ ] Đã kiểm tra DOM `lang`, `dir`, `title` bằng DevTools.
- [ ] Đã kiểm tra `aria-current`, link menu, ID và alternate links.
- [ ] Đã dùng Tab/Shift+Tab/Enter/Space trên cả hai phiên bản.
- [ ] Đã kiểm tra RTL/LTR với tên Latin, tên Arabic, mã, URL, chữ số và dấu câu.
- [ ] Đã xem Accessibility Tree hoặc thử screen reader ở môi trường có sẵn.
- [ ] Đã dùng HTML validator để phát hiện lỗi cấu trúc.
- [ ] Đã ghi kết quả **thực tế**, phân biệt đạt/chưa đạt/chưa kiểm chứng.
- [ ] Đã có người đủ khả năng đọc ngôn ngữ đích đánh giá nội dung nếu dự án phát hành công khai.

## 21. Ghi nhớ và tài liệu tham khảo

- **`lang` cho biết ngôn ngữ tự nhiên của nội dung; `dir` cho biết hướng cơ sở.** Cả hai cần được thiết lập theo nội dung thực tế, không dùng thay nhau.
- **Trang đa ngôn ngữ không chỉ là dịch chữ.** Cần nhãn, title, alt, error, ngày/số, điều hướng, bố cục và kiểm thử.
- **BCP 47** là cách viết tag ngôn ngữ; `vi`, `ar`, `zh-Hant` là ví dụ hợp lệ cho các nhu cầu khác nhau.
- Dùng **`bdi` để cô lập** tên/chuỗi chưa biết hướng; **`bdo` là ghi đè** và hiếm khi cần với văn bản thông thường.
- `dir="auto"` **không tự dịch hoặc phát hiện ngôn ngữ**, chỉ suy hướng theo ký tự có hướng và quy tắc áp dụng.
- **`hreflang` mô tả trang đích**, không xác định ngôn ngữ của chữ trên link. Với chữ العربية cần `lang="ar"` phù hợp.
- **CSS logical properties** giúp cùng stylesheet hoạt động ở LTR/RTL; vẫn phải kiểm tra bố cục, dấu câu, trật tự focus và bảng trên thiết bị thật.
- **Chuyển ngôn ngữ bằng link tới URL dịch** là phương án vững cho website tĩnh, không yêu cầu script.
- Với ứng dụng động, đổi `html.lang`/`dir` chưa đủ: cần đổi nội dung và metadata, bảo toàn dữ liệu nhập/focus và xử lý state/URL đúng.
- **HTML ngữ nghĩa và khả năng phục hồi** là mục tiêu xuyên suốt: nội dung, điều hướng và FAQ vẫn hữu ích khi JS/CSS tải chậm hoặc gặp lỗi.

Tài liệu tham khảo:

- [WHATWG HTML Living Standard — The lang and xml:lang attributes](https://html.spec.whatwg.org/multipage/dom.html#the-lang-and-xml:lang-attributes)
- [WHATWG HTML Living Standard — The dir attribute](https://html.spec.whatwg.org/multipage/dom.html#the-dir-attribute)
- [WHATWG HTML Living Standard — The bdi element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-bdi-element)
- [WHATWG HTML Living Standard — The bdo element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-bdo-element)
- [MDN — HTML lang global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/lang)
- [MDN — HTML dir global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/dir)
- [MDN — The bdi element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/bdi)
- [MDN — The bdo element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/bdo)
- [MDN — CSS logical properties and values](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_logical_properties_and_values)
- [MDN — The :dir() pseudo-class](https://developer.mozilla.org/en-US/docs/Web/CSS/:dir)
- [MDN — Intl.DateTimeFormat](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/DateTimeFormat)
- [W3C Internationalization — Declaring language in HTML](https://www.w3.org/International/questions/qa-html-language-declarations)
- [W3C Internationalization — Structural markup and right-to-left text in HTML](https://www.w3.org/International/questions/qa-html-dir)
- [W3C Internationalization — Inline markup and bidirectional text](https://www.w3.org/International/articles/inline-bidi-markup/)
- [W3C Internationalization — Language tags in HTML and XML](https://www.w3.org/International/articles/language-tags/)
- [RFC 5646 — Tags for Identifying Languages](https://www.rfc-editor.org/rfc/rfc5646)
- [Google Search Central — Localized versions of your pages](https://developers.google.com/search/docs/specialty/international/localized-versions)
- [W3C WAI — Language of Page](https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html)
- [W3C WAI — Language of Parts](https://www.w3.org/WAI/WCAG22/Understanding/language-of-parts.html)
- [Nu HTML Checker](https://validator.w3.org/nu/)



