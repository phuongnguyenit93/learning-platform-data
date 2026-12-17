# Liên kết giữa các phiên bản ngôn ngữ của cùng nội dung

**Chương:** Ngôn ngữ và quốc tế hóa  
**Học phần:** WEB_HTML

Một website học HTML có bài **“Cấu trúc tài liệu HTML”** bằng tiếng Việt và bài **“HTML document structure”** bằng tiếng Anh. Đây là hai trang khác URL, nhưng cùng giải thích một chủ đề. Người học đọc bản tiếng Việt muốn chuyển sang tiếng Anh để đối chiếu thuật ngữ; người học khác mở đường dẫn tiếng Anh từ máy tìm kiếm muốn biết có phiên bản tiếng Việt hay không.

Có hai bài toán liên quan nhưng không trùng nhau:

1. **Khai báo quan hệ phiên bản ngôn ngữ trong metadata:** cho hệ thống xử lý tài liệu và những máy tìm kiếm có hỗ trợ biết rằng các URL là những biến thể ngôn ngữ/khu vực của **cùng nội dung**. Cách quen thuộc là `<link rel="alternate" hreflang="..." href="...">` trong `<head>`.
2. **Cung cấp điều hướng thực cho con người:** đặt các liên kết `<a href="...">` có tên rõ ràng, có thể sử dụng bằng bàn phím, để người đọc chủ động chuyển sang bài tương ứng.

Ví dụ ở phần `<head>` của bản tiếng Việt:

```html
<link
  rel="alternate"
  hreflang="vi"
  href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
>
<link
  rel="alternate"
  hreflang="en"
  href="https://hoc.example.org/en/lessons/html-structure"
>
```

Và trong nội dung trang:

```html
<nav aria-label="Ngôn ngữ của bài học">
  <a
    href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
    lang="vi"
    aria-current="page"
  >Tiếng Việt</a>

  <a
    href="https://hoc.example.org/en/lessons/html-structure"
    lang="en"
    hreflang="en"
  >English</a>
</nav>
```

Các URL `hoc.example.org` trong bài là **giả định để học cú pháp**, không đại diện website đã triển khai. Nếu thử bằng tệp trên máy, hãy thay chúng bằng đường dẫn thực có thể truy cập ở môi trường thử.

Bài học tập trung vào **HTML**: `<html lang>`, `<head>`, `<link>`, `<a>`, tên truy cập, cấu trúc tài liệu, quan hệ giữa các URL và cách trình duyệt phân tích thành DOM. Nó cũng nêu những yêu cầu vận hành giúp trang vẫn sử dụng được khi CSS, JavaScript, mạng hoặc tài nguyên khác tải chậm hay lỗi. Phần liên quan đến máy tìm kiếm chỉ nhằm giải thích ý nghĩa của khai báo liên kết, không phải một khóa SEO toàn diện.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phiên bản ngôn ngữ của cùng nội dung** với những trang khác chủ đề chỉ tình cờ dùng cùng hai ngôn ngữ.
2. Giải thích mục đích của `rel="alternate"` kết hợp `hreflang` và `href`.
3. Viết nhóm `<link>` trong `<head>` cho hai hoặc nhiều bản dịch của **cùng một bài**.
4. Hiểu quy tắc **tự tham chiếu**, **liên kết hai chiều** và **nhất quán tập URL**.
5. Dùng đúng **mã ngôn ngữ/khu vực**; phân biệt `vi`, `en`, `en-GB`, `pt-BR`, `zh-Hant` và giá trị đặc biệt `x-default`.
6. Phân biệt `html[lang]`, `a[hreflang]`, `link[hreflang]`, `rel="canonical"` và các liên kết chuyển ngôn ngữ hiển thị.
7. Thiết kế bộ chuyển ngôn ngữ có thể dùng bằng `Tab`/`Enter`, không phụ thuộc JavaScript hoặc cờ quốc gia.
8. Xử lý trường hợp **bản dịch chưa tồn tại**, URL đổi, trang bị redirect, hoặc nội dung chỉ được dịch một phần.
9. Kiểm tra khai báo trong DOM, nguồn HTML trả về, đường đi của URL và trải nghiệm người dùng.
10. Triển khai hai trang HTML hoàn chỉnh minh họa quan hệ Việt–Anh, có nội dung cơ bản vẫn đọc được khi tài nguyên bổ sung gặp lỗi.

---

## 1. “Cùng nội dung” nghĩa là gì?

Một nhóm `hreflang` phải biểu diễn các **biến thể địa phương hóa có quan hệ thực sự** với nhau. Ta có thể gọi nhóm đó là **cụm phiên bản ngôn ngữ**.

Ví dụ hợp lý:

| Mã | URL giả định | Nội dung |
| --- | --- | --- |
| `vi` | `/vi/bai-hoc/cau-truc-html` | Giải thích cấu trúc HTML bằng tiếng Việt. |
| `en` | `/en/lessons/html-structure` | Giải thích **cùng bài** bằng tiếng Anh. |
| `fr` | `/fr/lecons/structure-html` | Giải thích **cùng bài** bằng tiếng Pháp. |

Các trang có thể khác tiêu đề, cách dùng từ, ví dụ địa phương và định dạng hiển thị. Điểm chung là chúng phục vụ **cùng ý định nội dung** và người đọc có thể chuyển phiên bản mà không lạc sang một chủ đề khác.

### 1.1. Không phải trang nào có ngôn ngữ khác cũng là phiên bản tương ứng

Ví dụ sai:

```text
Bản tiếng Việt:
  /vi/bai-hoc/cau-truc-html
  → Bài cấu trúc HTML

Bản tiếng Anh được gắn hreflang:
  /en/lessons/css-grid
  → Bài về CSS Grid
```

Hai bài khác chủ đề không trở thành bản dịch của nhau chỉ nhờ một `<link rel="alternate">`.

Một ví dụ khác:

```text
/vi/bai-hoc/cau-truc-html
/en/
```

Nếu `/en/` là **trang chủ tiếng Anh**, đó không phải bản tương ứng của bài cấu trúc HTML. Không nên trỏ một bài cụ thể sang homepage chỉ để “có link tiếng Anh”.

### 1.2. Cùng nội dung không bắt buộc cùng đường dẫn

```text
/vi/bai-hoc/cau-truc-html
/en/lessons/html-structure
```

Hai URL có slug khác nhau vẫn có thể là một cặp bản dịch. Việc gắn quan hệ phải dựa trên **danh tính nội dung**, không dựa vào phép thay chuỗi `/vi/` thành `/en/`.

Không nên giả định:

```js
url.replace("/vi/", "/en/");
```

luôn trả về URL bản dịch thực tế. Một số bài không có bản dịch; các slug có thể được biên tập khác nhau; cấu trúc website có thể thay đổi giữa ngôn ngữ.

### 1.3. Sơ đồ quan hệ

```text
             Nội dung: Cấu trúc HTML
                       |
          +------------+-------------+
          |                          |
          v                          v
  Trang tiếng Việt            Trang tiếng Anh
  /vi/bai-hoc/...             /en/lessons/...
          |                          |
          |    alternate/hreflang     |
          +<------------------------>+
          |
          +-- Người dùng chuyển qua
              một liên kết <a href> thật
```

**Hãy tạo quan hệ giữa các bài tương ứng, không tạo một bảng “ngôn ngữ nào cũng dẫn tới trang chủ của ngôn ngữ đó”.**

---

## 2. Phân biệt năm cơ chế dễ bị nhầm

Các cơ chế sau xuất hiện gần nhau trong HTML, nhưng trả lời **những câu hỏi khác nhau**.

| Cơ chế | Ví dụ | Nó trả lời câu hỏi gì? |
| --- | --- | --- |
| `html[lang]` | `<html lang="vi">` | Ngôn ngữ mặc định của văn bản **trong tài liệu hiện tại** là gì? |
| `<link rel="alternate" hreflang>` | `<link rel="alternate" hreflang="en" href="...">` | URL nào là phiên bản ngôn ngữ khác của **tài liệu hiện tại**? |
| `<a href>` | `<a href="/en/...">English</a>` | Người dùng có thể **nhấp/Enter để chuyển** tới đâu? |
| `a[hreflang]` | `<a href="/en/..." hreflang="en">English</a>` | Ngôn ngữ **dự kiến** của tài nguyên mà liên kết này dẫn đến là gì? |
| `<link rel="canonical">` | `<link rel="canonical" href="...">` | URL nào được đề xuất là bản đại diện khi có **URL trùng/lặp**? |

### 2.1. `lang` không tạo ra quan hệ giữa hai URL

Trang Việt:

```html
<html lang="vi">
```

Trang Anh:

```html
<html lang="en">
```

Hai giá trị này giúp trình duyệt và công nghệ hỗ trợ xử lý ngôn ngữ của văn bản, chẳng hạn cách phát âm, lựa chọn quy tắc ngôn ngữ và một số hoạt động xử lý văn bản.

Chúng **không tự khai báo** rằng hai URL là bản dịch của cùng bài. Quan hệ đó cần được mô tả riêng.

### 2.2. `<link>` trong `<head>` không phải nút chuyển ngôn ngữ

```html
<link rel="alternate" hreflang="en" href="https://hoc.example.org/en/lessons/html-structure">
```

Đây là **metadata liên kết tài nguyên**. Nó không tự vẽ một nút “English” để người dùng nhấp trong nội dung trang.

Nếu sản phẩm cần bộ chọn ngôn ngữ hiển thị, phải viết **liên kết `<a>`** trong `<body>`.

### 2.3. `a[hreflang]` chỉ là lời gợi ý về tài nguyên đích

```html
<a
  href="/en/lessons/html-structure"
  hreflang="en"
  lang="en"
>
  English
</a>
```

Ở đây:

- `href` là **đường chuyển trang thực tế**.
- `hreflang="en"` là **gợi ý** rằng nội dung URL đích dùng tiếng Anh.
- `lang="en"` nói rằng chính chữ **“English”** trong nút liên kết đang dùng tiếng Anh.

Hai thuộc tính này tình cờ cùng là `en` ở ví dụ, nhưng chúng mô tả **hai đối tượng khác nhau**.

Nếu nhãn liên kết bằng tiếng Việt:

```html
<a href="/en/lessons/html-structure" hreflang="en">
  Đọc bản tiếng Anh
</a>
```

thì không nhất thiết đặt `lang="en"` lên **cụm từ tiếng Việt** đó.

### 2.4. `canonical` không thay thế `hreflang`

`canonical` liên quan việc chọn một URL đại diện cho nội dung trùng/lặp. `hreflang` diễn tả những **biến thể ngôn ngữ/khu vực**.

Hai khai báo có thể cùng xuất hiện trong `<head>`, nhưng cần tránh chỉ dẫn mâu thuẫn. Phần 10 sẽ đi sâu cách kết hợp.

---

## 3. Cú pháp `<link rel="alternate" hreflang>`

Dạng thông dụng:

```html
<link
  rel="alternate"
  hreflang="en"
  href="https://hoc.example.org/en/lessons/html-structure"
>
```

### 3.1. Ý nghĩa của từng phần

| Thành phần | Vai trò |
| --- | --- |
| `<link>` | Khai báo quan hệ giữa tài liệu hiện tại và tài nguyên khác. |
| `rel="alternate"` | Nói tài nguyên đích là một biểu diễn/biến thể thay thế có quan hệ. |
| `hreflang="en"` | Cho biết ngôn ngữ/khu vực của phiên bản đích. |
| `href="https://..."` | URL tài nguyên đích. |

Giá trị `hreflang` thường là mã ngôn ngữ, có thể có thêm khu vực hoặc chữ viết tùy tiêu chuẩn và công cụ tiêu thụ.

### 3.2. Đặt trong `<head>`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">

  <title>Cấu trúc HTML – Bản tiếng Việt</title>

  <link
    rel="alternate"
    hreflang="vi"
    href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
  >
  <link
    rel="alternate"
    hreflang="en"
    href="https://hoc.example.org/en/lessons/html-structure"
  >
</head>
<body>
  <h1>Cấu trúc HTML</h1>
</body>
</html>
```

Đối với khai báo `hreflang` trong **HTML dành cho Google Search**, đặt `<link>` trong **`<head>` hợp lệ** là yêu cầu quan trọng. Không đưa nhóm khai báo vào giữa đoạn văn trong `<body>` và cho rằng máy tìm kiếm chắc chắn diễn giải nó như metadata.

### 3.3. URL tuyệt đối và URL tương đối

Theo HTML nói chung, thuộc tính `href` của `<link>` có thể sử dụng URL tương đối. Tuy nhiên, **hướng dẫn Google Search về các phiên bản địa phương hóa yêu cầu URL đầy đủ**, gồm giao thức:

```html
<!-- Nên dùng cho khai báo hreflang phục vụ Google Search -->
<link
  rel="alternate"
  hreflang="en"
  href="https://hoc.example.org/en/lessons/html-structure"
>
```

Tránh dựa vào:

```html
<link rel="alternate" hreflang="en" href="/en/lessons/html-structure">
```

hoặc:

```html
<link rel="alternate" hreflang="en" href="//hoc.example.org/en/lessons/html-structure">
```

trong cấu hình SEO cần tuân thủ hướng dẫn đó.

**Lưu ý:** Đây là phân biệt giữa **cú pháp URL HTML** và **quy ước của hệ thống tiêu thụ metadata**. Không nói rằng mọi URL tương đối trong mọi `<link>` HTML đều sai.

### 3.4. Không ghép nhiều mục đích alternate vào một thẻ

Các quan hệ `rel="alternate"` có nhiều công dụng, chẳng hạn biến thể ngôn ngữ, nguồn feed hoặc định dạng khác. Khi thiết kế các annotation `hreflang` cho Google Search, nên dùng **một thẻ cho mỗi biến thể ngôn ngữ**, không cố gộp thêm các điều kiện `media`/định dạng khác vào đúng thẻ đó.

```html
<link
  rel="alternate"
  hreflang="en"
  href="https://hoc.example.org/en/lessons/html-structure"
>
```

Nếu có bản PDF hoặc bản in, xác định quan hệ khác bằng metadata riêng theo nhu cầu thay vì biến một annotation `hreflang` thành nhiều nhiệm vụ khó diễn giải.

---

## 4. Quy tắc tự tham chiếu và liên kết hai chiều

Đây là phần dễ sai nhất khi triển khai nhiều bản dịch.

Giả sử có **hai phiên bản thực sự tồn tại**:

```text
vi → https://hoc.example.org/vi/bai-hoc/cau-truc-html
en → https://hoc.example.org/en/lessons/html-structure
```

### 4.1. Cả hai trang khai báo **cùng một tập alternate**

Trong `<head>` của **bản Việt**:

```html
<link
  rel="alternate"
  hreflang="vi"
  href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
>
<link
  rel="alternate"
  hreflang="en"
  href="https://hoc.example.org/en/lessons/html-structure"
>
```

Trong `<head>` của **bản Anh**:

```html
<link
  rel="alternate"
  hreflang="vi"
  href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
>
<link
  rel="alternate"
  hreflang="en"
  href="https://hoc.example.org/en/lessons/html-structure"
>
```

Hai khối **giống nhau** là chủ ý.

### 4.2. Tại sao phải khai báo cả chính trang hiện tại?

Trang Việt cũng khai báo:

```html
<link
  rel="alternate"
  hreflang="vi"
  href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
>
```

Đó là **self-referencing hreflang**: trang tham gia vào tập biến thể với đúng mã ngôn ngữ của mình.

Không nhầm điều này với thẻ `canonical` tự tham chiếu. Một trang có thể có **cả hai**, vì hai thuộc tính mô tả hai quan hệ khác nhau.

### 4.3. Tại sao cần hai chiều?

Nếu trang Việt nói trang Anh là bản dịch:

```text
VI ──hreflang=en──> EN
```

thì trang Anh cũng cần khai báo trang Việt:

```text
EN ──hreflang=vi──> VI
```

Theo hướng dẫn Google Search, annotation thiếu quan hệ hai chiều có thể bị bỏ qua. Quy tắc này tránh việc một website tự ý tuyên bố một website khác là bản dịch mà phía kia không xác nhận.

### 4.4. Bảng kiểm hai chiều

| Trang đang mở | Có alternate `vi`? | Có alternate `en`? | Đạt? |
| --- | --- | --- | --- |
| `/vi/bai-hoc/cau-truc-html` | Trỏ lại trang Việt | Trỏ sang trang Anh | Có |
| `/en/lessons/html-structure` | Trỏ sang trang Việt | Trỏ lại trang Anh | Có |

Nếu chỉ có link từ Việt sang Anh mà không có chiều về, cần sửa metadata ở trang Anh.

### 4.5. Khi có ba phiên bản

Giả sử thêm tiếng Pháp:

```text
vi → /vi/bai-hoc/cau-truc-html
en → /en/lessons/html-structure
fr → /fr/lecons/structure-html
```

Mỗi trang trong bộ ba nên khai báo:

```html
<link rel="alternate" hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
<link rel="alternate" hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure">
<link rel="alternate" hreflang="fr"
      href="https://hoc.example.org/fr/lecons/structure-html">
```

Các trang nên nhất quán về danh sách. Nếu số lượng lớn và không thể duy trì đầy đủ mọi chiều, công cụ tìm kiếm có thể vẫn xử lý những **cặp có quan hệ qua lại**, nhưng đây không phải lý do để chủ động bỏ sót annotation trong thiết kế mới.

### 4.6. Đường dẫn cụ thể phải tương ứng với **cùng bài**

Không dùng một nhóm alternate duy nhất cho mọi trang trên website. Mỗi bài, chuyên mục hoặc trang sản phẩm có tập các URL tương ứng **riêng**.

Ví dụ:

```text
Cụm bài "Cấu trúc HTML":
  /vi/bai-hoc/cau-truc-html
  /en/lessons/html-structure

Cụm bài "Biểu mẫu HTML":
  /vi/bai-hoc/bieu-mau-html
  /en/lessons/html-forms
```

Tuy cùng hai mã `vi`, `en`, đây là **hai cụm nội dung khác nhau**. Không trộn URL của chúng.

---

## 5. Mã ngôn ngữ và khu vực: BCP 47

HTML dùng **language tags** theo BCP 47 cho các thuộc tính như `lang` và `hreflang`. Các thẻ ngôn ngữ có thể mô tả ngôn ngữ, chữ viết và khu vực khi cần.

### 5.1. Những giá trị thường gặp

| Giá trị | Ý nghĩa |
| --- | --- |
| `vi` | Tiếng Việt, không chỉ định khu vực riêng. |
| `en` | Tiếng Anh nói chung. |
| `en-US` | Tiếng Anh hướng tới Hoa Kỳ. |
| `en-GB` | Tiếng Anh hướng tới Vương quốc Anh. |
| `fr` | Tiếng Pháp. |
| `fr-CA` | Tiếng Pháp tại Canada. |
| `pt-BR` | Tiếng Bồ Đào Nha tại Brazil. |
| `zh-Hans` | Tiếng Trung dùng chữ giản thể. |
| `zh-Hant` | Tiếng Trung dùng chữ phồn thể. |

Tùy ngữ cảnh, một mã chi tiết như `vi-VN` là có nghĩa khi muốn diễn tả tiếng Việt được dùng ở Việt Nam; nhưng nếu website chỉ có **một** bản tiếng Việt nói chung, `vi` thường đơn giản và đủ rõ.

### 5.2. Dấu gạch nối chứ không phải dấu gạch dưới

```html
<!-- Nên dùng -->
<html lang="en-GB">

<!-- Không theo dạng thẻ ngôn ngữ BCP 47 thông dụng -->
<html lang="en_GB">
```

Mã ngôn ngữ/khu vực được phân tách bằng **dấu gạch nối** `-`, không phải `_`.

### 5.3. Mã khu vực không đứng một mình

```html
<!-- Sai ý định: chỉ "VN" không phải ngôn ngữ -->
<link rel="alternate" hreflang="VN" href="https://hoc.example.org/vi/...">
```

Thay bằng:

```html
<link rel="alternate" hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
```

hoặc khi thực sự cần khu vực:

```html
<link rel="alternate" hreflang="vi-VN"
      href="https://hoc.example.org/vi-vn/bai-hoc/cau-truc-html">
```

Không dùng `en-UK` để chỉ tiếng Anh ở Vương quốc Anh; mã khu vực đúng trong ví dụ này là `GB`, nên dùng `en-GB`.

### 5.4. Ngôn ngữ không đồng nghĩa quốc gia

**Tiếng Anh** được dùng ở nhiều quốc gia; **Canada** có thể có nội dung tiếng Anh và tiếng Pháp. Không thể lấy một lá cờ quốc gia làm bằng chứng rằng đó là một ngôn ngữ duy nhất.

Ví dụ website có thể cung cấp:

```text
en-CA → English for Canada
fr-CA → Français pour le Canada
```

Đây là hai ngôn ngữ có cùng chỉ định khu vực. Người dùng không nên phải đoán một lá cờ Canada sẽ mở ngôn ngữ nào.

### 5.5. BCP 47 và quy tắc một máy tìm kiếm không hoàn toàn đồng nhất

BCP 47 cho phép những dạng có script hoặc vùng số, chẳng hạn `zh-Hant` và `es-419`. Nhưng **mỗi dịch vụ tiêu thụ metadata có thể chỉ hỗ trợ một tập con hoặc có quy tắc riêng**.

Ví dụ, hướng dẫn Google Search về `hreflang` có giới hạn đối với một số mã khu vực dạng số, dù chúng hợp lệ trong BCP 47. Khi cần nhắm một thị trường cụ thể qua máy tìm kiếm, phải kiểm tra **cả đặc tả ngôn ngữ lẫn hướng dẫn cập nhật của dịch vụ đó**, thay vì suy “BCP 47 hợp lệ thì mọi crawler đều hỗ trợ giống nhau”.

### 5.6. Không dùng mã ngôn ngữ quá chi tiết khi không có biến thể thật

Nếu website chỉ có một bài tiếng Anh, không cần tạo bốn annotation `en-US`, `en-GB`, `en-AU`, `en-CA` cùng trỏ bừa bãi về nhiều URL không tồn tại.

Hãy khai báo **những bản thực sự được cung cấp**. Có thể sử dụng một mã chung `en` cho bản tiếng Anh dùng chung nhiều thị trường.

---

## 6. `x-default`: trang dự phòng cho ngôn ngữ chưa khớp

Một trang chủ hoặc hệ thống chọn ngôn ngữ có thể phục vụ người dùng chưa khớp bất kỳ biến thể được khai báo.

Ví dụ giả định:

```text
https://hoc.example.org/chon-ngon-ngu
```

là một trang thực sự cho người dùng **chọn ngôn ngữ**. Khi đó một cụm phù hợp có thể khai báo:

```html
<link rel="alternate" hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
<link rel="alternate" hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure">
<link rel="alternate" hreflang="x-default"
      href="https://hoc.example.org/chon-ngon-ngu">
```

`x-default` là một **giá trị đặc biệt của annotation** được Google Search sử dụng cho trang dự phòng khi không có ngôn ngữ/khu vực nào khớp. Nó **không phải mã ngôn ngữ BCP 47 thông thường**.

### 6.1. Không viết `<html lang="x-default">`

```html
<!-- Không phù hợp: x-default không phải ngôn ngữ của văn bản -->
<html lang="x-default">
```

Trang chọn ngôn ngữ vẫn có ngôn ngữ thực tế cho văn bản mặc định, ví dụ:

```html
<html lang="vi">
```

Nếu các nhãn trong trang viết bằng nhiều ngôn ngữ, dùng `lang` trên từng nhãn khi cần:

```html
<a href="/vi/bai-hoc/cau-truc-html" lang="vi">
  Tiếng Việt
</a>

<a href="/en/lessons/html-structure" lang="en">
  English
</a>
```

### 6.2. `x-default` không bắt buộc cho mọi site

Nếu một bài chỉ có phiên bản Việt và Anh, không có trang chọn ngôn ngữ hoặc trang fallback thích hợp, có thể chỉ khai báo `vi` và `en`.

Không phát minh URL `/chon-ngon-ngu` chỉ để được thêm `x-default` vào code, trong khi trang đó không tồn tại.

### 6.3. Trang fallback phải hữu dụng

Một trang chọn ngôn ngữ tốt cần:

- Hiển thị các lựa chọn có tên ngôn ngữ rõ ràng.
- Có liên kết thật tới nội dung phù hợp hoặc cách tìm nội dung tương ứng.
- Không bắt người dùng phải bật JavaScript để bấm các liên kết căn bản.
- Không khóa người dùng trong vòng redirect dựa trên vị trí địa lý.
- Có `lang` thích hợp và cấu trúc heading dễ hiểu.
- Nếu tham gia cụm alternate, cung cấp metadata/quan hệ tương ứng một cách nhất quán.

Một trang fallback dẫn tới lỗi 404 hoặc tự chuyển vô điều kiện tới một ngôn ngữ sai **không phải** một fallback có ích.

---

## 7. Bộ chuyển ngôn ngữ là điều hướng HTML thực sự

Khai báo trong `<head>` chỉ là metadata. Để người đọc chuyển từ bản Việt sang bản Anh, cần một **bộ liên kết nhìn thấy**.

### 7.1. Dùng `<nav>` và `<a>`

```html
<nav aria-label="Ngôn ngữ của bài học">
  <ul>
    <li>
      <a
        href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
        lang="vi"
        aria-current="page"
      >Tiếng Việt</a>
    </li>

    <li>
      <a
        href="https://hoc.example.org/en/lessons/html-structure"
        lang="en"
        hreflang="en"
      >English</a>
    </li>
  </ul>
</nav>
```

Cấu trúc này có những điểm tốt:

- `<nav>` đặt vùng điều hướng có chủ đích; `aria-label` phân biệt với những nav khác.
- `<ul>/<li>` mô tả các lựa chọn như một danh sách.
- `<a href>` có hành vi liên kết gốc bằng chuột và bàn phím.
- `lang="en"` giúp chữ **English** có ngôn ngữ phù hợp trong nội dung trang Việt.
- `aria-current="page"` chỉ ra lựa chọn đang xem, không chỉ thay màu.
- Nếu JavaScript không chạy, liên kết vẫn hoạt động.

### 7.2. Vì sao không dùng `<button>` chỉ để điều hướng URL?

```html
<!-- Không cần thiết nếu đơn thuần chuyển trang -->
<button onclick="location.href='/en/lessons/html-structure'">
  English
</button>
```

Đây là một hành động phụ thuộc script và không cung cấp cùng ngữ nghĩa/link destination như `<a href>`.

Nếu nhiệm vụ là **đi tới một URL khác**, liên kết native thường phù hợp hơn:

```html
<a href="/en/lessons/html-structure" lang="en">English</a>
```

### 7.3. Không chỉ dùng biểu tượng cờ

Một mẫu yếu:

```html
<a href="/en/lessons/html-structure">🇬🇧</a>
```

Quốc kỳ biểu diễn **quốc gia**, không biểu diễn toàn bộ người dùng của một ngôn ngữ. Người đọc có thể không biết đây là bản tiếng Anh hay nội dung vùng Vương quốc Anh.

Ưu tiên tên ngôn ngữ bằng **chữ**:

```html
<a href="/en/lessons/html-structure" lang="en">
  English
</a>
```

Có thể thêm biểu tượng trang trí nếu thiết kế cần, nhưng không để nó là tín hiệu duy nhất.

### 7.4. Có cần `aria-label` trên từng link?

Thông thường **không**, khi văn bản “Tiếng Việt”, “English”, “Français” đã đủ rõ.

Nếu một liên kết chỉ có biểu tượng hoặc chữ viết tắt không rõ, cần cung cấp tên truy cập. Tuy nhiên, trong bộ chuyển ngôn ngữ, **tên ngôn ngữ nhìn thấy** thường giúp cả người dùng mắt thường và người dùng công nghệ hỗ trợ, đơn giản hơn việc ẩn tên trong ARIA.

### 7.5. Không nên tắt liên kết phiên bản hiện tại bằng `disabled`

`disabled` không phải thuộc tính hoạt động trên `<a>` như trên button/input. Nếu muốn cho biết đang xem bản Việt, có thể để:

```html
<a
  href="/vi/bai-hoc/cau-truc-html"
  aria-current="page"
>
  Tiếng Việt
</a>
```

Hoặc dùng văn bản không có liên kết cho lựa chọn hiện tại và các link cho những phiên bản còn lại, miễn là danh sách rõ ràng và người dùng xác định được trạng thái. `aria-current` thường hữu ích khi vẫn giữ link hiện tại.

### 7.6. Không biến language switcher thành widget `role="menu"` một cách tùy ý

Một danh sách link thông thường không cần `role="menu"`. ARIA menu là một mẫu widget có yêu cầu focus và bàn phím khác. Gắn `role="menu"` chỉ để tạo thanh ngang có thể khiến kỳ vọng của trình đọc màn hình không phù hợp với hành vi thực.

Dùng CSS để trình bày nav ngang/dọc, giữ ngữ nghĩa HTML của liên kết.

---

## 8. `lang` của trang và các đoạn ngôn ngữ lồng nhau

### 8.1. Khai báo ngôn ngữ chính ở `<html>`

Bản Việt:

```html
<!doctype html>
<html lang="vi">
```

Bản Anh:

```html
<!doctype html>
<html lang="en">
```

Điều này quan trọng cho việc xử lý văn bản và cách công nghệ hỗ trợ phát âm.

Không dùng:

```html
<meta http-equiv="content-language" content="vi">
```

như cách chính thay thế cho thuộc tính `lang` của tài liệu HTML. Hướng dẫn quốc tế hóa W3C ưu tiên khai báo **trực tiếp trên `<html>`**.

### 8.2. Nhãn bằng ngôn ngữ khác trong một trang

Trong trang Việt:

```html
<p>
  Tham khảo bản <a
    href="/en/lessons/html-structure"
    hreflang="en"
  ><span lang="en">English version</span></a>.
</p>
```

Phần `lang="en"` mô tả ngôn ngữ của **văn bản nhãn**, không liên quan bắt buộc đến thuộc tính `hreflang` của URL đích.

Nếu nhãn đang viết tiếng Việt:

```html
<a href="/en/lessons/html-structure" hreflang="en">
  Đọc bản tiếng Anh
</a>
```

không nên đặt `lang="en"` lên cụm tiếng Việt này.

### 8.3. Ngôn ngữ khác hướng viết cần thêm `dir`

Một biến thể dùng chữ Ả Rập có thể cần:

```html
<html lang="ar" dir="rtl">
```

`lang` xác định ngôn ngữ văn bản; `dir` xác định **hướng viết cơ sở**. Hai thuộc tính giải quyết hai câu hỏi khác nhau.

Nếu một đoạn tiếng Ả Rập nằm trong trang tiếng Việt:

```html
<p>
  Bản tiếng Ả Rập:
  <span lang="ar" dir="rtl">العربية</span>
</p>
```

Hãy kiểm tra thực tế cách hiển thị dấu câu, văn bản trộn số và link. `hreflang="ar"` trên metadata **không tự đổi** hướng viết của trang.

### 8.4. Mã ngôn ngữ không phải cơ chế dịch tự động

`<html lang="en">` không dịch đoạn tiếng Việt thành tiếng Anh. Tương tự, `<link hreflang="en">` không tạo ra một bản dịch chưa có.

Bản ngôn ngữ cần **nội dung được dịch/địa phương hóa thật**; HTML chỉ mô tả ngôn ngữ và quan hệ giữa các URL.

---

## 9. Thiết kế URL bền vững cho nhiều ngôn ngữ

Có nhiều mô hình tổ chức URL hợp lệ, chẳng hạn:

| Mô hình | Bản Việt | Bản Anh |
| --- | --- | --- |
| Đường dẫn theo ngôn ngữ | `https://hoc.example.org/vi/...` | `https://hoc.example.org/en/...` |
| Subdomain | `https://vi.hoc.example.org/...` | `https://en.hoc.example.org/...` |
| Domain riêng | `https://hoc-vi.example.org/...` | `https://hoc-en.example.org/...` |

Không có yêu cầu HTML bắt buộc rằng tất cả phiên bản phải nằm trên **cùng domain**. Google Search cũng cho phép các URL alternate ở những domain khác nhau, miễn là quan hệ được khai báo theo quy tắc tương ứng.

### 9.1. URL độc lập có lợi gì?

Một URL xác định rõ bản ngôn ngữ giúp:

- Người dùng chia sẻ đúng bản mình đang đọc.
- Người dùng truy cập trực tiếp mà không cần chạy script chuyển ngôn ngữ.
- Máy chủ cache và cung cấp HTML tương ứng dễ dự đoán.
- Crawler truy cập các phiên bản bằng link cụ thể.
- Hệ thống kiểm thử xác minh được từng bản.
- Người dùng quay lại URL đã lưu mà không phải chọn ngôn ngữ từ đầu.

### 9.2. Đường dẫn không nhất thiết giống nhau

Bản Việt:

```text
/vi/bai-hoc/cau-truc-html
```

Bản Anh:

```text
/en/lessons/html-structure
```

Đây là lựa chọn có thể hợp lý vì slug cũng được địa phương hóa. Cơ sở quản lý nội dung nên có **danh tính bài học dùng chung** và bảng ánh xạ URL, ví dụ:

| ID nội dung nội bộ | Ngôn ngữ | Đường dẫn |
| --- | --- | --- |
| `html-structure` | `vi` | `/vi/bai-hoc/cau-truc-html` |
| `html-structure` | `en` | `/en/lessons/html-structure` |
| `html-structure` | `fr` | Chưa có bản dịch |

Đây chỉ là **mô hình dữ liệu minh họa**, không phải yêu cầu phải tạo file JSON hay một hệ CMS cụ thể trong bài học.

### 9.3. Không tạo URL bằng phép thay chuỗi thiếu kiểm soát

```js
const urlEn = window.location.pathname.replace("/vi/", "/en/");
```

Cách trên có thể sai vì:

- Slug hai ngôn ngữ khác nhau.
- Bản Anh chưa được xuất bản.
- Trang thuộc loại đường dẫn khác.
- Có trường hợp ẩn danh, redirect hoặc URL cũ.
- Trang đang ở bản tiếng Pháp chứ không phải tiếng Việt.

Thay vì đoán, hãy lấy **URL của bản dịch thực sự** từ dữ liệu xuất bản và đưa trực tiếp vào `<link>`/`<a>`.

### 9.4. URL đổi cần sửa toàn bộ quan hệ

Nếu bài Anh đổi từ:

```text
/en/lessons/html-structure
```

sang:

```text
/en/lessons/document-structure
```

cần kiểm tra:

1. Metadata `hreflang` của **mọi trang trong cụm**.
2. Link chuyển ngôn ngữ của người dùng.
3. Canonical của bản Anh.
4. Redirect từ URL cũ nếu có nhu cầu giữ đường dẫn đã chia sẻ.
5. Sitemap/HTTP Link header nếu hệ thống cũng dùng.
6. Link nội bộ tới bản Anh.
7. Tính sẵn có của trang mới và sự nhất quán sau redirect.

Không để một bộ chuyển ngôn ngữ vẫn dẫn tới URL cũ 404 trong khi metadata đã cập nhật.

---

## 10. `hreflang` và canonical: hai tín hiệu phải nhất quán

Một sai lầm thường gặp là đặt canonical của **mọi trang ngôn ngữ** về bản tiếng Anh.

Giả sử có hai bản dịch thực sự:

```text
VI: https://hoc.example.org/vi/bai-hoc/cau-truc-html
EN: https://hoc.example.org/en/lessons/html-structure
```

### 10.1. Cấu hình thông dụng khi mỗi bản là một trang hợp lệ độc lập

Trong bản Việt:

```html
<link
  rel="canonical"
  href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
>

<link rel="alternate" hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
<link rel="alternate" hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure">
```

Trong bản Anh:

```html
<link
  rel="canonical"
  href="https://hoc.example.org/en/lessons/html-structure"
>

<link rel="alternate" hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
<link rel="alternate" hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure">
```

Đây là mô hình **self-canonical theo từng bản ngôn ngữ** khi cả hai URL là trang đích chính thức, có nội dung riêng theo ngôn ngữ, có thể lập chỉ mục và không có bản sao kỹ thuật khác cần hợp nhất.

### 10.2. Vì sao không tự canonical tất cả về một ngôn ngữ?

Nếu bản Việt lại viết:

```html
<link
  rel="canonical"
  href="https://hoc.example.org/en/lessons/html-structure"
>
```

thì nó đưa tín hiệu rằng bản Anh là URL đại diện thay cho bản Việt. Điều này có thể **mâu thuẫn** với mục tiêu giữ bản Việt là một phiên bản riêng cho người đọc tiếng Việt.

Google khuyến nghị khi dùng `hreflang`, URL canonical nên thuộc **cùng ngôn ngữ**, hoặc một phương án gần nhất trong trường hợp không có canonical cùng ngôn ngữ. Không tùy tiện chọn cross-language canonical chỉ để “gom SEO”.

### 10.3. Những biến thể cùng ngôn ngữ có thể phức tạp hơn

Nếu có nhiều trang cùng tiếng Anh nhưng khác khu vực (`en-US`, `en-GB`), nội dung chính có thể gần giống hoặc giống nhau nhiều. Khi đó chiến lược canonical và `hreflang` cần phân tích riêng theo mức độ trùng lặp.

Không áp dụng máy móc một quy tắc “mỗi URL luôn phải self-canonical trong mọi trường hợp”. Mục tiêu là **không có tín hiệu mâu thuẫn**, và những URL thực sự được chọn làm bản địa phương hóa vẫn được máy tìm kiếm nhận diện hợp lý.

### 10.4. Canonical cũng là một tín hiệu, không phải mệnh lệnh tuyệt đối

Máy tìm kiếm có thể chọn canonical khác với gợi ý của tác giả, tùy nội dung và các tín hiệu khác. Vì vậy, cần kiểm tra **trạng thái được lập chỉ mục thực tế** khi làm SEO, thay vì xem một thẻ HTML là cam kết chắc chắn.

---

## 11. Khi một bản dịch chưa tồn tại hoặc đã bị gỡ

Một hệ thống xuất bản đa ngôn ngữ thường không hoàn toàn đồng bộ.

Ví dụ bài học có:

```text
VI: Đã xuất bản
EN: Đã xuất bản
FR: Chưa dịch
```

### 11.1. Không khai báo URL chưa tồn tại

Tránh:

```html
<link rel="alternate" hreflang="fr"
      href="https://hoc.example.org/fr/lecons/structure-html">
```

nếu URL đó trả về 404 hoặc dẫn tới trang khác chủ đề.

Hãy chỉ khai báo những phiên bản **được công bố và truy cập được**:

```html
<link rel="alternate" hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
<link rel="alternate" hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure">
```

### 11.2. Bộ chuyển ngôn ngữ cũng phải phản ánh thực tế

Ví dụ:

```html
<nav aria-label="Ngôn ngữ bài học">
  <a href="/vi/bai-hoc/cau-truc-html" lang="vi">
    Tiếng Việt
  </a>

  <a href="/en/lessons/html-structure" lang="en">
    English
  </a>

  <p>Phiên bản tiếng Pháp chưa được xuất bản.</p>
</nav>
```

Nếu văn bản “chưa có” chỉ là thông báo, **đừng tạo một `<a href>` trỏ tới trang lỗi** rồi hy vọng người dùng tự hiểu.

### 11.3. Dịch một phần có nên khai báo alternate?

Có thể có nhiều tình huống:

- Tiêu đề, menu và footer được dịch, nhưng **nội dung bài chính vẫn tiếng Anh**.
- Bản Việt chỉ là bản tóm tắt, thiếu các phần quan trọng.
- Nội dung tiếng Việt và Anh khác ngày cập nhật.
- Cùng một trang đã được điều chỉnh ví dụ hoặc yêu cầu pháp lý theo khu vực.

Hãy kiểm tra **ý định và mức tương đương của nội dung chính**. Google có những hướng dẫn về trang giao diện được dịch nhưng nội dung chính chưa dịch; điều đó không có nghĩa cứ thấy hai URL ngôn ngữ là nên gộp thành một cặp.

### 11.4. Khi bản dịch bị gỡ

Nếu một phiên bản bị xóa:

1. Sửa metadata alternate ở các trang còn lại.
2. Sửa bộ chuyển ngôn ngữ.
3. Chọn xử lý URL cũ đúng mục đích: trang giải thích, 404/410 hoặc redirect tới nội dung **thực sự tương đương**.
4. Không tự redirect sang homepage một ngôn ngữ như thể đó là cùng bài.
5. Nếu cần, hiển thị thông báo “Chưa có bản tiếng Anh” và cho người dùng tiếp tục bản hiện có.

**Mục tiêu:** Không tạo mối liên hệ giả và không làm mất đường đọc nội dung gốc.

---

## 12. Chuyển ngôn ngữ tự động có thể gây hại

Có những website tự chuyển URL dựa trên vị trí IP, `Accept-Language` hoặc ngôn ngữ trình duyệt. Điều này có thể hữu ích như **gợi ý lần đầu**, nhưng không nên cướp quyền lựa chọn của người dùng.

### 12.1. Không redirect cưỡng bức khi người dùng chọn URL rõ ràng

Tình huống xấu:

```text
Người dùng mở link /en/lessons/html-structure
  → Server thấy IP ở Việt Nam
  → Tự 302 sang /vi/bai-hoc/cau-truc-html
```

Người dùng có thể là giáo viên muốn kiểm tra bản Anh hoặc người đọc ở Việt Nam nhưng muốn học bằng tiếng Anh. Redirect vô điều kiện phá trải nghiệm và có thể làm công cụ thu thập dữ liệu không truy cập được một số bản.

### 12.2. Giữ liên kết cố định cho từng ngôn ngữ

Nếu người dùng chủ động mở URL `/en/...`, nên cho họ **đọc trang Anh** trừ khi có lý do nghiệp vụ rõ và được giải thích. Bộ chọn ngôn ngữ cần đủ dễ tìm để đổi ý.

Có thể ghi nhớ sở thích ngôn ngữ cho lần sau, nhưng không nên để sở thích đó làm các URL dành riêng cho một ngôn ngữ trở nên không ổn định.

### 12.3. `Accept-Language` không thay `hreflang` và `lang`

`Accept-Language` là một **HTTP request header** biểu thị các ngôn ngữ người dùng ưu tiên. Máy chủ có thể dùng nó cho nội dung mặc định hoặc trang chọn ngôn ngữ.

Nó không tự xác định quan hệ giữa từng cặp bài học; cũng không thay việc khai báo `<html lang>` cho văn bản đã trả về.

Nếu một URL trả nhiều ngôn ngữ phụ thuộc header, vấn đề caching và header `Vary: Accept-Language` có thể trở nên quan trọng. Tuy nhiên, trong thiết kế giáo trình nhập môn, **URL riêng cho từng phiên bản** thường dễ chia sẻ, kiểm tra và điều hướng hơn.

### 12.4. Không giấu đường chuyển ngôn ngữ sau JavaScript

```html
<!-- Không nên nếu đây là cách duy nhất để đổi ngôn ngữ -->
<select id="ngon-ngu">
  <option value="vi">Tiếng Việt</option>
  <option value="en">English</option>
</select>
```

Một `<select>` đơn thuần không tự điều hướng sang URL khác. Nếu site chỉ có widget này cùng một script lỗi tải, người dùng không đổi ngôn ngữ được.

Có thể dùng select trong một form có backend hoặc JS nâng cấp, nhưng hãy giữ **liên kết HTML thật** làm phương án thay thế khi nhu cầu cốt lõi là chuyển trang.

---

## 13. `hreflang` không bảo đảm máy tìm kiếm làm đúng mọi điều

`hreflang` là một **khai báo gợi ý quan hệ**, không phải lệnh bắt crawler phải hiển thị đúng một kết quả hoặc bắt trình duyệt tự dịch/trả về phiên bản tương ứng.

Máy tìm kiếm cần có khả năng:

- Truy cập và thu thập dữ liệu các URL.
- Nhận biết nội dung chính của từng trang.
- Hiểu annotation `hreflang` hợp lệ.
- Xác minh các liên kết qua lại.
- Giải quyết các vấn đề canonical, redirect và URL trùng.
- Quyết định kết quả hiển thị cho truy vấn/người dùng.

### 13.1. URL alternate phải thực sự sử dụng được

Một URL có thể xuất hiện trong `href` nhưng lại:

- Trả 404 hoặc 500.
- Redirect đến một trang không tương đương.
- Bị chặn với crawler.
- Có chỉ dẫn không lập chỉ mục trái với mục đích SEO.
- Dùng canonical trỏ sang URL khác mâu thuẫn.
- Chỉ render nội dung sau một script mà hệ thống kiểm thử không chạy được.
- Trả sai ngôn ngữ nội dung so với annotation.

Cần kiểm tra **đường đi và phản hồi thực tế**, không chỉ xem thẻ `link` xuất hiện trong DOM.

### 13.2. Không dùng `hreflang` để phát hiện ngôn ngữ văn bản

Google Search công bố rằng họ dùng thuật toán để nhận diện ngôn ngữ trang, không dựa duy nhất vào `hreflang` hoặc `html[lang]` để **phát hiện ngôn ngữ thực tế**.

Vì vậy, một trang ghi:

```html
<html lang="fr">
<link rel="alternate" hreflang="fr" href="...">
```

nhưng nội dung chính vẫn tiếng Việt không tự biến thành một trang tiếng Pháp đáng tin cậy.

### 13.3. Không dùng `hreflang` như một bộ tự động dịch

Nếu hệ thống cần dịch văn bản, đó là một tác vụ nội dung/ứng dụng riêng. HTML không tự tạo ra bản dịch chỉ bằng cách khai báo mã ngôn ngữ.

---

## 14. Ngoài HTML: HTTP `Link` header và XML sitemap

Trong phạm vi WEB_HTML, phương pháp chính là các thẻ `<link>` trong `<head>`. Nhưng để hiểu hệ thống xuất bản, bạn cũng nên biết hai cách khai báo alternate khác.

### 14.1. HTTP `Link` header

Một tài nguyên như PDF không có `<head>` HTML để đặt `link`. Máy chủ có thể trả header:

```http
Link: <https://hoc.example.org/vi/tai-lieu/html.pdf>; rel="alternate"; hreflang="vi",
      <https://hoc.example.org/en/docs/html.pdf>; rel="alternate"; hreflang="en"
```

Đây là một **ví dụ định dạng header**, không phải đoạn mã đặt trong HTML body. Các URL PDF chỉ mang tính minh họa.

Nếu có hai bản PDF tương ứng, header nên được cấu hình cho cả hai tài nguyên theo yêu cầu của hệ thống tiêu thụ.

### 14.2. XML sitemap với `xhtml:link`

Một hệ thống cũng có thể ghi quan hệ ngôn ngữ vào sitemap:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<urlset
  xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
  xmlns:xhtml="http://www.w3.org/1999/xhtml"
>
  <url>
    <loc>https://hoc.example.org/vi/bai-hoc/cau-truc-html</loc>
    <xhtml:link
      rel="alternate"
      hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
    />
    <xhtml:link
      rel="alternate"
      hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure"
    />
  </url>

  <url>
    <loc>https://hoc.example.org/en/lessons/html-structure</loc>
    <xhtml:link
      rel="alternate"
      hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
    />
    <xhtml:link
      rel="alternate"
      hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure"
    />
  </url>
</urlset>
```

Cần khai báo namespace phù hợp và lặp tập alternate cho mỗi URL. Đây là **XML**, không phải một cách viết trực tiếp vào HTML body.

### 14.3. Không nhất thiết dùng cả ba cách

Hướng dẫn Google Search cho biết ba phương pháp **HTML, HTTP header và sitemap** tương đương cho mục đích thông báo phiên bản địa phương hóa. Dùng nhiều cách cùng lúc không tự đem lại lợi ích tìm kiếm; nó còn tăng rủi ro **mâu thuẫn giữa các nguồn dữ liệu**.

Với các bài HTML bình thường, chọn một cơ chế dễ kiểm soát, chẳng hạn `<link>` trong `<head>`, rồi bảo đảm dữ liệu chính xác.

---

## 15. Hai trang HTML hoàn chỉnh: tiếng Việt và tiếng Anh

Phần này dùng **cặp nội dung tương ứng**, không chỉ là hai trang có cùng menu.

Giả định đã triển khai hai URL:

```text
Tiếng Việt:
  https://hoc.example.org/vi/bai-hoc/cau-truc-html

English:
  https://hoc.example.org/en/lessons/html-structure
```

Hai trang có:

- `<!doctype html>` và `meta charset`.
- `<html lang>` đúng ngôn ngữ hiện tại.
- `<title>` địa phương hóa.
- `canonical` tự tham chiếu theo từng bản.
- **Cùng hai** `link rel="alternate" hreflang`.
- Bộ chuyển ngôn ngữ bằng `<nav>` và liên kết thật.
- `aria-current="page"` ở lựa chọn hiện tại.
- Heading, văn bản và liên kết có thể dùng **không cần JS**.

Đây là mã tài liệu minh họa. Để sử dụng trong dự án thật, thay domain và đường dẫn bằng các URL **đã tồn tại, có thể truy cập và chứa đúng nội dung tương ứng**.

### 15.1. Tài liệu tiếng Việt

Đường dẫn giả định: `/vi/bai-hoc/cau-truc-html`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1"
  >

  <title>Cấu trúc tài liệu HTML – Học HTML</title>
  <meta
    name="description"
    content="Tìm hiểu cấu trúc tài liệu HTML với các phần tử head và body."
  >

  <link
    rel="canonical"
    href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
  >

  <link
    rel="alternate"
    hreflang="vi"
    href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
  >
  <link
    rel="alternate"
    hreflang="en"
    href="https://hoc.example.org/en/lessons/html-structure"
  >

  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
      line-height: 1.6;
    }

    nav ul {
      display: flex;
      gap: 1rem;
      padding-inline-start: 1.4rem;
      flex-wrap: wrap;
    }

    a:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    [aria-current="page"] {
      font-weight: 700;
      text-decoration-thickness: 0.2em;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung</a>

  <header>
    <p>Học HTML</p>

    <nav aria-label="Ngôn ngữ của bài học">
      <ul>
        <li>
          <a
            href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
            lang="vi"
            aria-current="page"
          >Tiếng Việt</a>
        </li>

        <li>
          <a
            href="https://hoc.example.org/en/lessons/html-structure"
            lang="en"
            hreflang="en"
          >English</a>
        </li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung">
    <article>
      <h1>Cấu trúc tài liệu HTML</h1>

      <p>
        Một tài liệu HTML bắt đầu bằng doctype
        và có phần tử html làm gốc.
      </p>

      <section aria-labelledby="phan-head">
        <h2 id="phan-head">Phần head</h2>
        <p>
          Phần head chứa siêu dữ liệu như charset,
          tiêu đề trang và các liên kết tài nguyên.
        </p>
      </section>

      <section aria-labelledby="phan-body">
        <h2 id="phan-body">Phần body</h2>
        <p>
          Phần body chứa nội dung chính mà người đọc
          có thể xem và tương tác.
        </p>
      </section>

      <p>
        <a href="https://hoc.example.org/en/lessons/html-structure"
           lang="en"
           hreflang="en">
          Read this lesson in English
        </a>
      </p>
    </article>
  </main>

  <footer>
    <p>Trang ví dụ minh họa HTML đa ngôn ngữ.</p>
  </footer>
</body>
</html>
```

### 15.2. Tài liệu tiếng Anh

Đường dẫn giả định: `/en/lessons/html-structure`.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1"
  >

  <title>HTML Document Structure – Learn HTML</title>
  <meta
    name="description"
    content="Learn the structure of an HTML document, including head and body."
  >

  <link
    rel="canonical"
    href="https://hoc.example.org/en/lessons/html-structure"
  >

  <link
    rel="alternate"
    hreflang="vi"
    href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
  >
  <link
    rel="alternate"
    hreflang="en"
    href="https://hoc.example.org/en/lessons/html-structure"
  >

  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
      line-height: 1.6;
    }

    nav ul {
      display: flex;
      gap: 1rem;
      padding-inline-start: 1.4rem;
      flex-wrap: wrap;
    }

    a:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    [aria-current="page"] {
      font-weight: 700;
      text-decoration-thickness: 0.2em;
    }
  </style>
</head>
<body>
  <a href="#content">Skip navigation and go to content</a>

  <header>
    <p>Learn HTML</p>

    <nav aria-label="Lesson language">
      <ul>
        <li>
          <a
            href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
            lang="vi"
            hreflang="vi"
          >Tiếng Việt</a>
        </li>

        <li>
          <a
            href="https://hoc.example.org/en/lessons/html-structure"
            lang="en"
            aria-current="page"
          >English</a>
        </li>
      </ul>
    </nav>
  </header>

  <main id="content">
    <article>
      <h1>HTML Document Structure</h1>

      <p>
        An HTML document starts with a doctype
        and has the html element as its root.
      </p>

      <section aria-labelledby="head-section">
        <h2 id="head-section">The head section</h2>
        <p>
          The head contains metadata such as charset,
          the page title, and resource links.
        </p>
      </section>

      <section aria-labelledby="body-section">
        <h2 id="body-section">The body section</h2>
        <p>
          The body contains the main content that
          readers can view and interact with.
        </p>
      </section>

      <p>
        <a
          href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
          lang="vi"
          hreflang="vi"
        >
          Đọc bài học bằng tiếng Việt
        </a>
      </p>
    </article>
  </main>

  <footer>
    <p>Example page for multilingual HTML.</p>
  </footer>
</body>
</html>
```

### 15.3. Đối chiếu cặp HTML

| Kiểm tra | Bản Việt | Bản Anh |
| --- | --- | --- |
| `<html lang>` | `vi` | `en` |
| `<title>` | Tiếng Việt | Tiếng Anh |
| `canonical` | Tự trỏ về URL Việt | Tự trỏ về URL Anh |
| Alternate `vi` | URL Việt | URL Việt |
| Alternate `en` | URL Anh | URL Anh |
| Nav đang chọn | Tiếng Việt | English |
| Link đến bản kia | URL Anh thật | URL Việt thật |
| JavaScript bắt buộc? | Không | Không |

Hai trang có **cùng nội dung học thuật theo ngôn ngữ tương ứng** và cùng tập annotation alternate. Đây mới là cơ sở hợp lý để tạo quan hệ hai chiều.

### 15.4. Nếu thử bằng file HTML ở máy cá nhân

Nếu bạn chỉ lưu hai file `.html` rồi mở bằng `file://`, các URL `https://hoc.example.org/...` chỉ là dữ liệu giả định, có thể không tồn tại. Để kiểm thử khả năng chuyển trang tại chỗ, có thể đổi các `<a href>` trong **bản thử riêng** thành đường dẫn tương đối phù hợp với thư mục demo.

Tuy nhiên, trước khi triển khai thật trên web, nhóm `link rel="alternate" hreflang` phục vụ Google nên dùng các **URL tuyệt đối được công bố thật**. Đừng xuất bản website với domain giả của ví dụ.

### 15.5. Vì sao không có `x-default` trong hai tài liệu?

Ta **chưa khai báo một trang fallback có thật**. Vì vậy không thêm `x-default` chỉ để đầy đủ số lượng thẻ. Nếu hệ thống xuất bản bổ sung trang chọn ngôn ngữ phù hợp, có thể cập nhật cả cụm theo phương án phần 6.

### 15.6. Vì sao không cần JavaScript?

Chuyển ngôn ngữ là **đi theo liên kết**. Trình duyệt có thể làm việc đó bằng HTML gốc. Script có thể thêm gợi ý hoặc nhớ sở thích, nhưng không nên là con đường duy nhất để người dùng đến bài tương ứng.

---

## 16. Kiểm thử bằng DevTools: HTML, DOM và URL

Để kiểm thử thật, hãy dùng **một cặp URL tồn tại** trên môi trường thử nghiệm. Đừng chỉ nhìn mã nguồn một phía.

### 16.1. Kiểm tra ngôn ngữ của tài liệu hiện tại

Trong Console:

```js
console.log(document.documentElement.lang);
```

Kỳ vọng:

```text
"vi"
```

ở trang Việt và:

```text
"en"
```

ở trang Anh.

### 16.2. Đọc các annotation alternate từ DOM

```js
const alternates = [
  ...document.querySelectorAll(
    'head link[rel~="alternate"][hreflang][href]'
  )
];

console.table(
  alternates.map((link) => ({
    hreflang: link.hreflang,
    href: link.href
  }))
);
```

Bảng cho biết các thẻ trong `<head>` có giá trị gì sau khi trình duyệt parse.

**Lưu ý:** Thuộc tính `.href` của DOM trả về URL được giải quyết theo base URL của tài liệu. Để xem văn bản `href` tác giả khai báo, dùng:

```js
link.getAttribute("href");
```

Nếu khai báo URL tương đối, hai cách có thể cho chuỗi khác nhau. Điều này hữu ích khi chẩn đoán nhầm đường dẫn.

### 16.3. Kiểm tra self-reference

Trên trang Việt:

```js
const here = new URL(location.href);
here.hash = "";

const hasSelf = alternates.some((link) =>
  link.hreflang === "vi" &&
  link.href === here.href
);

console.log(hasSelf);
```

Đây là cách kiểm tra **minh họa đơn giản** nếu URL hiện tại đã là URL chính thức, không có biến thể query/redirect/canonical cần xử lý.

Trong hệ thống thực, nên so với URL canonical/URL xuất bản đã chuẩn hóa thay vì luôn so trực tiếp `location.href`.

### 16.4. Kiểm tra các mã có bị lặp không

```js
const codes = alternates.map((link) => link.hreflang);

const duplicated = codes.filter(
  (code, index) => codes.indexOf(code) !== index
);

console.log([...new Set(duplicated)]);
```

Một danh sách rỗng có thể là tín hiệu tốt. Nếu có nhiều URL khác nhau cùng `hreflang="en"`, cần kiểm tra cách cấu hình và mục đích: không nên tạo những chỉ dẫn mâu thuẫn cho một mã ngôn ngữ trong cùng một cụm.

### 16.5. So sánh hai trang: phải kiểm tra **cả hai**

Quy trình thực hiện thủ công:

1. Mở trang Việt.
2. Ghi bảng `hreflang → href`.
3. Mở trang Anh.
4. Ghi bảng tương tự.
5. So sánh **tập mã và URL**.
6. Kiểm tra URL đích có trả đúng nội dung tương ứng.
7. Thử liên kết chuyển ngôn ngữ trong body theo cả hai chiều.
8. Kiểm tra rằng canonical không tự trỏ tất cả về một bản ngôn ngữ khác.

Không cần viết ngay crawler lớn; đối với một cặp bài mẫu, một bảng hai chiều đã phát hiện nhiều lỗi.

### 16.6. `view-source` có thể khác DOM sau JavaScript

Nếu website dùng JS để thêm `<link>` vào head sau khi tải, **HTML máy chủ trả về** có thể thiếu annotation dù DOM sau khi script chạy có nó.

Vì các hệ thống tiêu thụ HTML có khả năng chạy JS khác nhau và thời điểm khác nhau, cách đáng tin cậy cho trang server-rendered là **đặt annotation chính xác trong HTML được trả về ban đầu**, không đợi một bundle tùy chọn.

Kiểm tra cả:

- **View Source** hoặc phản hồi HTML trong Network.
- **Elements/Console** sau khi DOM được parse.
- Trạng thái kết quả ở hệ thống thu thập dữ liệu mục tiêu nếu đó là một yêu cầu sản phẩm.

### 16.7. Kiểm tra URL thực trong Network

Khi nhấn link “English”:

- URL đích có đúng bài tương ứng không?
- Có redirect nhiều bước ngoài ý muốn không?
- Server có trả HTTP thành công không?
- Nội dung chính có đúng ngôn ngữ không?
- Có metadata `hreflang` trỏ ngược không?
- Khi JS bị tắt, link có còn hoạt động không?

Không nhầm một thẻ `link` hợp lệ với việc hệ thống thực sự phục vụ thành công tài nguyên đích.

---

## 17. Kiểm thử bàn phím và công nghệ hỗ trợ

Việc khai báo alternate tốt không được đánh đổi khả năng sử dụng.

### 17.1. Kịch bản bằng bàn phím

1. Mở bản tiếng Việt.
2. Nhấn `Tab` đến vùng chuyển ngôn ngữ.
3. Đọc tên từng liên kết; xác định phiên bản đang xem.
4. Nhấn `Enter` tại **English**.
5. Xác nhận URL chuyển đến bản Anh tương ứng.
6. Dùng `Tab` đến **Tiếng Việt** trong trang Anh.
7. Nhấn `Enter` và xác nhận quay lại **đúng bài Việt**.
8. Tắt JavaScript và lặp lại.
9. Phóng to trình duyệt, kiểm tra liên kết không bị che/cắt.
10. Dùng trình đọc màn hình, kiểm tra tên nav và tên từng liên kết.

### 17.2. Kịch bản cho ngôn ngữ của nhãn

Trong trang Việt, liên kết “English” có thể có:

```html
<a href="/en/lessons/html-structure" lang="en">
  English
</a>
```

Điều này cho phép công nghệ hỗ trợ xử lý cụm văn bản tiếng Anh đúng ngôn ngữ, tùy giọng đọc và môi trường.

Không nên viết `lang="en"` lên cả một câu tiếng Việt chỉ vì nó dẫn tới trang Anh.

### 17.3. Trạng thái ngôn ngữ hiện tại không chỉ thể hiện bằng màu

```html
<a href="/vi/bai-hoc/cau-truc-html"
   aria-current="page">
  Tiếng Việt
</a>
```

`aria-current="page"` là một cách giúp truyền đạt trạng thái tới công nghệ hỗ trợ. CSS có thể bổ sung gạch chân hoặc font đậm, nhưng không nên chỉ đổi màu một ô rồi để người dùng tự suy.

### 17.4. Không chỉ kiểm thử với người dùng có ngôn ngữ trình duyệt giống trang

Hãy thử:

- Giao diện trình duyệt tiếng Việt nhưng mở trang Anh.
- Giao diện trình duyệt tiếng Anh nhưng mở trang Việt.
- Trình đọc màn hình có giọng mặc định khác ngôn ngữ trang.
- Một người ở Việt Nam muốn đọc bản Anh.
- Một người ở nước khác muốn đọc bản Việt.

Không có lý do HTML nào buộc `html[lang]` phải trùng ngôn ngữ giao diện hệ điều hành hoặc quốc gia hiện tại của người dùng.

---

## 18. Ma trận kiểm thử và tiêu chí chấp nhận

| Mã | Điều kiện/Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| I18N-01 | Xem source trang Việt | Có `html lang="vi"` và alternate `vi`, `en`. |
| I18N-02 | Xem source trang Anh | Có `html lang="en"` và cùng tập alternate. |
| I18N-03 | So sánh cặp URL | `vi`/`en` trỏ đúng hai bản cùng bài ở cả hai trang. |
| I18N-04 | Kiểm tra self-reference | Mỗi trang có alternate cho chính URL/ngôn ngữ của nó. |
| I18N-05 | Kiểm tra canonical | Mỗi bản ngôn ngữ có canonical phù hợp với bản chính thức của nó. |
| I18N-06 | Nhấn “English” từ trang Việt | Đi đúng bản Anh cùng bài. |
| I18N-07 | Nhấn “Tiếng Việt” từ trang Anh | Đi đúng bản Việt cùng bài. |
| I18N-08 | Tắt JavaScript | Các liên kết chuyển ngôn ngữ vẫn dùng được. |
| I18N-09 | Bản tiếng Pháp chưa xuất bản | Không tạo alternate/link tới URL 404. |
| I18N-10 | URL tiếng Anh đã đổi | Metadata, nav và canonical được cập nhật, không dẫn tới đường sai. |
| I18N-11 | Người dùng mở URL Anh từ Việt Nam | Không bị chuyển vô điều kiện về bản Việt. |
| I18N-12 | Xem trong trình đọc màn hình | Tên nav, tên link và ngôn ngữ văn bản phù hợp. |
| I18N-13 | CSS lỗi hoặc zoom lớn | Heading và link vẫn đọc, focus vẫn thấy rõ. |
| I18N-14 | Có `x-default` | URL fallback tồn tại, có nội dung/hành vi chọn ngôn ngữ hữu dụng. |

### 18.1. Kiểm thử metadata là kiểm thử **quan hệ**, không chỉ từng trang

Một trang có đủ cú pháp:

```html
<link rel="alternate" hreflang="en" href="...">
```

vẫn có thể sai vì `href` dẫn tới bài khác. Vì vậy, cần có bước **đối chiếu ý nghĩa** giữa hai URL.

### 18.2. Kiểm thử khả năng sử dụng là kiểm thử **hành động**

Bộ chuyển ngôn ngữ không đạt chỉ vì có dòng “English” trên màn hình. Người dùng phải có thể:

- Focus vào link.
- Kích hoạt bằng bàn phím.
- Đến đúng bản tương ứng.
- Biết mình đang ở ngôn ngữ nào.
- Quay lại theo đường rõ ràng.
- Thực hiện điều đó ngay khi JavaScript không hoạt động.

---

## 19. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ có `<html lang>` và tưởng đã liên kết bản dịch | `lang` chỉ mô tả ngôn ngữ trang hiện tại. | Thêm quan hệ `alternate/hreflang` khi có phiên bản tương ứng. |
| Chỉ có `<link hreflang>` và tưởng người dùng có nút đổi ngôn ngữ | Metadata không tự tạo điều hướng hiển thị. | Dùng `<a href>` trong body. |
| Khai báo chỉ từ trang Việt sang Anh | Thiếu quan hệ hai chiều. | Cho trang Anh khai báo ngược. |
| Không có self-reference | Tập alternate thiếu chính URL hiện tại. | Mỗi bản liệt kê cả chính mình. |
| Trỏ bài Việt sang homepage Anh | Không phải cùng nội dung. | Trỏ đúng bài Anh hoặc không có link nếu chưa dịch. |
| Trộn URL của hai bài khác nhau | Cụm phiên bản mất tính tương đương. | Quản lý ánh xạ theo ID nội dung. |
| URL alternate không tồn tại | Link 404 hoặc sai bài. | Chỉ khai báo bản đã xuất bản. |
| Dùng `hreflang="VN"` | Khu vực không phải ngôn ngữ. | Dùng `vi` hoặc `vi-VN` khi phù hợp. |
| Dùng `en-UK` | Mã khu vực không đúng ý định. | Dùng `en-GB`. |
| Dùng dấu `_` | Không theo cách viết thẻ ngôn ngữ BCP 47 thông dụng. | Dùng dấu `-`. |
| Coi mọi mã BCP 47 đều được mọi crawler hỗ trợ như nhau | Mỗi dịch vụ có giới hạn riêng. | Kiểm tra hướng dẫn hệ thống tiêu thụ. |
| Đặt `hreflang="x-default"` lên `<html>` | Không phải mã ngôn ngữ văn bản. | Dùng giá trị đặc biệt trên annotation `link`. |
| Tạo `x-default` trỏ tới URL giả | Không có trang fallback hữu dụng. | Chỉ dùng khi có trang thật. |
| Đưa link alternate SEO vào `<body>` | Có thể không được diễn giải theo hướng dẫn search. | Đặt trong `<head>` hợp lệ. |
| Dùng URL tương đối trong annotation phục vụ Google | Không theo khuyến nghị URL fully-qualified. | Dùng URL tuyệt đối có giao thức. |
| Chuyển tất cả trang dịch sang canonical bản Anh | Có thể mâu thuẫn với mục tiêu giữ các bản ngôn ngữ riêng. | Canonical theo bản chính thức cùng ngôn ngữ khi phù hợp. |
| Redirect theo IP dù người dùng chọn URL rõ | Mất quyền chọn, có thể cản crawler. | Tôn trọng URL và cung cấp bộ chuyển ngôn ngữ. |
| Chỉ dùng một `<select>` phụ thuộc JS | Không chuyển được khi script lỗi. | Có `<a href>` thật hoặc fallback form/server. |
| Chỉ dùng cờ để chọn ngôn ngữ | Quốc gia không đồng nghĩa ngôn ngữ. | Hiển thị tên ngôn ngữ. |
| Nhãn “English” nhưng đặt `lang="vi"` không cần thiết | Không mô tả đúng ngôn ngữ của văn bản nhãn. | Đặt `lang="en"` cho nhãn tiếng Anh khi phù hợp. |
| Không có trạng thái ngôn ngữ hiện tại | Người dùng khó biết đang ở bản nào. | Có văn bản/trạng thái như `aria-current="page"`. |
| Gán `hreflang` cho URL sai mà không kiểm tra nội dung | Metadata có cú pháp đúng nhưng ngữ nghĩa sai. | Đối chiếu bài tương ứng thực sự. |
| Chỉ kiểm tra DOM sau JS | HTML server có thể thiếu metadata. | Kiểm tra source/response và DOM. |
| Quên sửa annotation sau đổi slug | Trang còn lại trỏ URL cũ. | Cập nhật toàn bộ cụm, nav và canonical. |
| Tưởng `hreflang` tự dịch văn bản | Không tạo bản dịch. | Xuất bản nội dung được địa phương hóa thật. |
| Tin rằng `hreflang` bảo đảm thứ hạng/kết quả | Đây chỉ là tín hiệu. | Kiểm tra URL, crawl, canonical và thực tế tìm kiếm. |

---

## 20. Bài thực hành

Hãy làm trước khi đọc phần đáp án. Các URL `hoc.example.org` là ví dụ giả định; đề bài chỉ cần phân tích cú pháp và quan hệ.

### Bài 1 — Viết cặp alternate

Có hai bài:

```text
VI: https://hoc.example.org/vi/bai-hoc/anh-dap-ung
EN: https://hoc.example.org/en/lessons/responsive-images
```

Hãy viết `<link rel="alternate" hreflang>` cần có trong `<head>` của **cả hai trang**, bao gồm self-reference.

### Bài 2 — Sửa sai hai chiều

Trang Việt khai báo:

```html
<link rel="alternate" hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
<link rel="alternate" hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure">
```

Trang Anh chỉ khai báo:

```html
<link rel="alternate" hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure">
```

Hãy xác định thiếu gì, sửa thế nào và giải thích tại sao điều đó quan trọng.

### Bài 3 — Phân biệt `lang` với `hreflang`

Xét:

```html
<html lang="vi">
```

và:

```html
<a href="/en/lessons/html-structure" hreflang="en">
  Đọc bản tiếng Anh
</a>
```

Hai giá trị mô tả những đối tượng nào? Có nên đổi cả trang thành `lang="en"` chỉ vì chứa một link tới bản Anh không?

### Bài 4 — Mã ngôn ngữ

Chọn giá trị hợp lý trong các cặp:

1. `en_GB` hay `en-GB`?
2. `en-UK` hay `en-GB`?
3. `VN` hay `vi` cho bản tiếng Việt chung?
4. `pt-BR` hay `BR` cho bản tiếng Bồ Đào Nha ở Brazil?
5. `x-default` có thể dùng làm `<html lang>` không?

Nêu ngắn gọn lý do.

### Bài 5 — Bộ chuyển ngôn ngữ không JS

Viết một `<nav>` có hai link tương ứng cho bài trong Bài 1:

- “Tiếng Việt” đặt `lang="vi"`.
- “English” đặt `lang="en"`.
- Trạng thái hiện tại là bản Việt.
- Người dùng dùng `Tab`/`Enter` để đổi ngôn ngữ.
- Không dùng `onclick` hoặc tự redirect.

### Bài 6 — Canonical đúng

Có hai URL:

```text
https://hoc.example.org/vi/bai-hoc/cau-truc-html
https://hoc.example.org/en/lessons/html-structure
```

Hai bài là bản dịch thực sự của nhau. Một lập trình viên đặt **cả hai canonical** tới URL tiếng Anh. Hãy giải thích rủi ro và đề xuất cấu hình thông dụng thích hợp khi cả hai bản đều là trang chính thức độc lập.

### Bài 7 — Trang chưa dịch

Một bài đã có bản Việt và Anh, nhưng **chưa có bản Pháp**. Hệ thống vẫn tự tạo:

```html
<link rel="alternate" hreflang="fr"
      href="https://hoc.example.org/fr/lecons/structure-html">
```

URL này trả 404. Hãy đề xuất cách sửa trong `<head>` và trong bộ chuyển ngôn ngữ hiển thị.

### Bài 8 — `x-default`

Giả sử website có trang chọn ngôn ngữ thực sự:

```text
https://hoc.example.org/chon-ngon-ngu
```

Hãy bổ sung một annotation `x-default` phù hợp vào một cụm `vi`/`en`. Giải thích tại sao không viết `<html lang="x-default">`.

### Bài 9 — Đọc DOM

Viết JavaScript để đọc tất cả `<link>` trong `<head>` có `rel="alternate"` và `hreflang`, rồi in ra bảng gồm `hreflang` và `href`. Không dùng thư viện ngoài.

Hãy nói tại sao kết quả `link.href` có thể khác `link.getAttribute("href")`.

### Bài 10 — Xác định hai trang có cùng nội dung không

Một trang Việt có bài **“Biểu mẫu HTML cơ bản”**, nhưng link English trong menu dẫn tới trang **“JavaScript Promises”**. Metadata cũng khai báo chúng là alternate.

Nêu **hai lỗi** cần sửa và quy tắc ánh xạ URL đúng nên dựa vào điều gì.

### Bài 11 — Kiểm thử chỉ dùng bàn phím

Viết sáu bước kiểm thử một bộ chuyển ngôn ngữ, gồm ít nhất:

- Tab đến link.
- Xác định tên/ngôn ngữ link.
- Enter chuyển sang bản tương ứng.
- Xác định lựa chọn hiện tại.
- Chuyển ngược về bản trước.
- Tắt JavaScript để thử lại.

### Bài 12 — Thiết kế khi tài nguyên bổ sung bị lỗi

Giả sử trang có hai bản Việt/Anh, phần chọn ngôn ngữ được tạo chỉ bằng JavaScript ở cuối trang. Khi JS không tải, người dùng không biết có bản dịch.

Hãy sửa chiến lược HTML để người đọc vẫn chuyển được ngôn ngữ. Nêu cách kiểm tra thêm khi CSS tải lỗi, URL bị redirect hoặc bản dịch bị gỡ.

---

## 21. Đáp án tự đối chiếu

### Đáp án bài 1

**Cùng một bộ** trong `<head>` của **cả hai** tài liệu:

```html
<link
  rel="alternate"
  hreflang="vi"
  href="https://hoc.example.org/vi/bai-hoc/anh-dap-ung"
>
<link
  rel="alternate"
  hreflang="en"
  href="https://hoc.example.org/en/lessons/responsive-images"
>
```

Trang Việt tự tham chiếu qua `vi`, trang Anh tự tham chiếu qua `en`. Hai phiên bản phải có **cặp link hai chiều**.

### Đáp án bài 2

Trang Anh thiếu annotation:

```html
<link
  rel="alternate"
  hreflang="vi"
  href="https://hoc.example.org/vi/bai-hoc/cau-truc-html"
>
```

Nên có cùng hai thẻ `vi` và `en` trong cả hai trang. Nếu không có link trở về, hệ thống tiêu thụ như Google Search có thể bỏ qua quan hệ thiếu hai chiều.

### Đáp án bài 3

- `<html lang="vi">` mô tả ngôn ngữ mặc định **của văn bản trong trang hiện tại**.
- `a[hreflang="en"]` mô tả ngôn ngữ dự kiến **của tài nguyên đích**.
- Vì nhãn “Đọc bản tiếng Anh” là tiếng Việt, không bắt buộc đặt `lang="en"` lên nhãn đó.
- Không đổi cả trang thành `lang="en"` chỉ vì nó có một liên kết đến bản tiếng Anh.

### Đáp án bài 4

1. **`en-GB`** — dùng dấu gạch nối.
2. **`en-GB`** — mã khu vực của Vương quốc Anh trong ví dụ là `GB`.
3. **`vi`** — mã ngôn ngữ tiếng Việt; `VN` một mình không mô tả ngôn ngữ.
4. **`pt-BR`** — gồm mã ngôn ngữ và mã khu vực; `BR` chỉ là mã khu vực.
5. **Không** — `x-default` là giá trị annotation đặc biệt, không phải ngôn ngữ của văn bản.

### Đáp án bài 5

```html
<nav aria-label="Ngôn ngữ bài học">
  <ul>
    <li>
      <a
        href="https://hoc.example.org/vi/bai-hoc/anh-dap-ung"
        lang="vi"
        aria-current="page"
      >Tiếng Việt</a>
    </li>
    <li>
      <a
        href="https://hoc.example.org/en/lessons/responsive-images"
        lang="en"
        hreflang="en"
      >English</a>
    </li>
  </ul>
</nav>
```

Các link có `href` thật nên trình duyệt tự hỗ trợ Tab/Enter. `aria-current="page"` mô tả bản đang xem.

### Đáp án bài 6

Đặt canonical của cả hai trang về bản Anh có thể mâu thuẫn với mục tiêu mỗi bản ngôn ngữ là một trang đích chính thức. Trong tình huống mỗi bản được xuất bản độc lập, một cấu hình thông dụng là:

Trang Việt:

```html
<link rel="canonical"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
```

Trang Anh:

```html
<link rel="canonical"
      href="https://hoc.example.org/en/lessons/html-structure">
```

Cả hai giữ cùng tập alternate `vi`/`en`. Với biến thể khu vực có nội dung gần trùng, cần phân tích canonical cụ thể hơn, không áp dụng máy móc.

### Đáp án bài 7

Gỡ annotation `fr` khỏi nhóm nếu bản dịch chưa xuất bản. Trong bộ chuyển ngôn ngữ, chỉ cung cấp link Việt và Anh hoạt động; có thể ghi “Bản tiếng Pháp chưa có” như **văn bản**, không tạo một link dẫn tới 404 hoặc homepage không tương đương.

### Đáp án bài 8

```html
<link rel="alternate" hreflang="vi"
      href="https://hoc.example.org/vi/bai-hoc/cau-truc-html">
<link rel="alternate" hreflang="en"
      href="https://hoc.example.org/en/lessons/html-structure">
<link rel="alternate" hreflang="x-default"
      href="https://hoc.example.org/chon-ngon-ngu">
```

Các phiên bản trong cụm cần giữ metadata nhất quán, và trang chọn ngôn ngữ phải thật sự tồn tại, hữu ích. `x-default` là tín hiệu trang fallback khi không khớp ngôn ngữ/khu vực theo cách tiêu thụ của Google, **không mô tả ngôn ngữ văn bản** của tài liệu.

### Đáp án bài 9

```js
const links = [
  ...document.querySelectorAll(
    'head link[rel~="alternate"][hreflang][href]'
  )
];

console.table(
  links.map((link) => ({
    hreflang: link.hreflang,
    href: link.href
  }))
);
```

`.href` là URL đã được trình duyệt giải quyết thành giá trị tuyệt đối trong nhiều trường hợp; `getAttribute("href")` giữ văn bản thuộc tính gốc, có thể là đường dẫn tương đối.

### Đáp án bài 10

Hai lỗi:

1. **Metadata sai**: gắn alternate giữa hai trang **khác chủ đề**.
2. **Điều hướng sai**: người dùng chọn English nhưng bị đưa sang bài JavaScript Promises.

Cách sửa là ánh xạ URL theo **cùng ID bài học/nội dung**, chỉ đưa link khi phiên bản ngôn ngữ thực sự tồn tại và tương đương.

### Đáp án bài 11

Một kịch bản sáu bước:

1. Dùng **Tab** tới nav chuyển ngôn ngữ; link có focus rõ.
2. Kiểm tra tên “Tiếng Việt” và “English”; nhãn không chỉ dựa vào lá cờ.
3. Nhấn **Enter** ở English; tới đúng bản Anh của **cùng bài**.
4. Kiểm tra nav bản Anh: lựa chọn English có trạng thái hiện tại.
5. Nhấn Enter ở Tiếng Việt; quay lại bản Việt cùng chủ đề.
6. Tắt JavaScript và lặp lại: liên kết vẫn hoạt động vì sử dụng HTML native.

Bổ sung thử `Shift+Tab`, zoom và trình đọc màn hình nếu sản phẩm yêu cầu.

### Đáp án bài 12

Nên đặt một bộ nav link **ngay trong HTML do máy chủ gửi**, chẳng hạn:

```html
<nav aria-label="Ngôn ngữ bài học">
  <a href="/vi/bai-hoc/cau-truc-html" lang="vi">
    Tiếng Việt
  </a>
  <a href="/en/lessons/html-structure" lang="en">
    English
  </a>
</nav>
```

Script có thể bổ sung giao diện nâng cao nhưng không là điều kiện để đổi ngôn ngữ. Khi CSS lỗi, link vẫn có văn bản dễ hiểu; khi URL redirect, kiểm tra nó vẫn tới đúng bản tương ứng; khi bản dịch bị gỡ, cập nhật cả nav lẫn metadata `hreflang`, tránh URL 404.

---

## 22. Checklist trước khi triển khai

1. **Các URL có thực sự là cùng nội dung theo các ngôn ngữ khác nhau không?** Không ghép trang sai chủ đề.
2. **Mỗi bản đã xuất bản có URL ổn định không?** Người dùng có thể chia sẻ và mở trực tiếp.
3. **Có `<html lang>` đúng không?** Ngôn ngữ chính của văn bản hiện tại.
4. **Có `<link rel="alternate" hreflang>` trong `<head>` hợp lệ không?** Không nhầm với link hiển thị trong body.
5. **Mỗi bản có tự tham chiếu không?** Có annotation cho chính ngôn ngữ/URL hiện tại.
6. **Các bản có trỏ ngược hai chiều không?** Tập URL/codes nhất quán.
7. **Mã ngôn ngữ/khu vực hợp lệ không?** Dùng dạng BCP 47; xét thêm giới hạn của công cụ tìm kiếm nếu có.
8. **URL trong annotation có đầy đủ giao thức không?** Đặc biệt khi phục vụ Google Search.
9. **Có bản dịch nào chưa xuất bản không?** Không khai báo URL giả, 404 hoặc bài khác chủ đề.
10. **Có bộ chọn ngôn ngữ bằng `<a href>` thật không?** Không chỉ dựa vào metadata.
11. **Nhãn ngôn ngữ có rõ không?** Không chỉ dùng cờ, viết ngôn ngữ của nhãn bằng `lang` khi cần.
12. **Có biểu thị ngôn ngữ hiện tại không?** Ví dụ `aria-current="page"`.
13. **Canonical có phù hợp từng bản ngôn ngữ không?** Không chuyển mọi bản về bản Anh một cách vô điều kiện.
14. **Có `x-default` thì URL fallback thật sự hữu ích không?** Không dùng như mã ngôn ngữ HTML.
15. **Có chuyển hướng tự động vô điều kiện không?** Tôn trọng URL và lựa chọn chủ động của người dùng.
16. **Đã kiểm thử hai chiều và Network chưa?** URL phải trả đúng bài/ngôn ngữ.
17. **Đã kiểm tra source HTML và DOM chưa?** Không chỉ nhìn metadata được JS bổ sung sau tải.
18. **Đã thử không JS, CSS lỗi, zoom và bàn phím chưa?** Nội dung và link chính vẫn đọc/dùng được.
19. **Nếu URL đổi, đã cập nhật cả cụm chưa?** Metadata, nav, canonical và redirect.
20. **Nếu có PDF/sitemap/header, thông tin có nhất quán không?** Tránh nhiều nguồn khai báo mâu thuẫn.
21. **Máy chủ có trả nội dung đúng ngôn ngữ theo URL không?** Không chỉ dựa vào thuộc tính HTML mà nội dung thực khác.
22. **Có kiểm thử với công nghệ hỗ trợ không?** Tên nav, tên link, cách phát âm và thứ tự Tab cần hợp lý.

## 23. Tài liệu đọc thêm

- [Google Search Central – Tell Google about localized versions of your page](https://developers.google.com/search/docs/specialty/international/localized-versions): hướng dẫn HTML `hreflang`, quan hệ hai chiều, self-reference, URL đầy đủ, `x-default`, HTTP Link header và sitemap.
- [Google Search Central – How to specify a canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): phối hợp canonical với các phiên bản ngôn ngữ.
- [MDN – The `<link>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/link): cú pháp, ý nghĩa và thuộc tính `hreflang`.
- [MDN – The `rel` attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel): các quan hệ tài nguyên, gồm `alternate` và `canonical`.
- [W3C Internationalization – Authoring HTML: Language declarations](https://www.w3.org/International/docs/bp-html-lang/): cách đặt `lang` trên tài liệu và những đoạn văn bản đổi ngôn ngữ.
- [W3C Internationalization – Language tags in HTML and XML](https://www.w3.org/International/articles/language-tags/): ngôn ngữ, chữ viết, khu vực và cách chọn thẻ ngôn ngữ theo BCP 47.
- [WHATWG HTML – The `link` element](https://html.spec.whatwg.org/multipage/semantics.html#the-link-element): phần tử metadata link trong HTML.
- [WHATWG HTML – The `a` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element): liên kết thật trong tài liệu và hành vi điều hướng.

**Ghi nhớ cốt lõi:** **`<link rel="alternate" hreflang>` mô tả quan hệ giữa các URL bản dịch; `<a href>` đưa người dùng đến bản dịch; `<html lang>` mô tả ngôn ngữ của chính trang đang đọc.** Khi xây dựng website nhiều ngôn ngữ, hãy liên kết **đúng các trang cùng nội dung**, khai báo **đầy đủ hai chiều và tự tham chiếu**, dùng mã ngôn ngữ phù hợp, giữ canonical nhất quán và cung cấp **bộ chuyển ngôn ngữ bằng HTML gốc** để người dùng vẫn đổi bản được khi JavaScript hoặc các tài nguyên bổ sung không hoạt động.
