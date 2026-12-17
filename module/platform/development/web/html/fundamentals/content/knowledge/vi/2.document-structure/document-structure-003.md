# Khai báo ngôn ngữ tài liệu bằng `lang`

Một tài liệu HTML cần cho trình duyệt và công nghệ hỗ trợ biết **nội dung đang được viết bằng ngôn ngữ tự nhiên nào**. Thuộc tính toàn cục `lang` đảm nhiệm việc đó. Với một trang tiếng Việt, khai báo quan trọng nhất thường là:

```html
<html lang="vi">
```

Đây là một phần của **cấu trúc tài liệu HTML có ngữ nghĩa và dễ tiếp cận**. Nó hữu ích ngay cả khi trang chỉ có văn bản, tải chậm, chưa tải CSS hoặc JavaScript gặp lỗi: thông tin ngôn ngữ vẫn có mặt trong HTML để trình duyệt và công nghệ hỗ trợ sử dụng.

## 1. Bạn sẽ học được gì?

Sau bài này, bạn có thể:

- Đặt `lang` đúng vị trí trong một tài liệu HTML hoàn chỉnh.
- Chọn mã ngôn ngữ theo quy ước **BCP 47** và phân biệt mã ngôn ngữ với mã quốc gia.
- Khai báo ngôn ngữ cho cả trang hoặc riêng một đoạn văn bản bằng cơ chế kế thừa.
- Phân biệt `lang` với `charset`, `hreflang`, `dir` và ngôn ngữ ưu tiên của trình duyệt.
- Kiểm tra và sửa các lỗi `lang` thường gặp trong trang tiếng Việt có xen nội dung ngoại ngữ.

## 2. Vì sao tài liệu cần khai báo ngôn ngữ?

Giả sử một trang giới thiệu khóa học viết bằng tiếng Việt. Nếu không khai báo ngôn ngữ, người dùng có thể vẫn đọc được chữ bình thường, nhưng trình đọc màn hình không có đủ thông tin từ tài liệu để chọn quy tắc phát âm phù hợp. Điều này có thể khiến dấu và âm tiết tiếng Việt bị đọc sai, tùy trình đọc màn hình, giọng nói và cấu hình của người dùng.

Khi khai báo đúng, `lang` cung cấp tín hiệu cho một số khả năng sau:

| Nơi sử dụng | Vai trò của `lang` |
| --- | --- |
| Trình đọc màn hình và công nghệ hỗ trợ | Giúp xác định ngôn ngữ để chọn cách phát âm hoặc xử lý tiếng nói phù hợp khi có hỗ trợ. |
| Trình duyệt và công cụ hiển thị | Có thể hỗ trợ chọn quy tắc ngắt từ, gạch nối, định dạng trích dẫn hoặc xử lý văn bản theo ngôn ngữ. |
| CSS | Cho phép chọn phần tử theo ngôn ngữ với pseudo-class `:lang()`. |
| Công cụ kiểm tra khả năng tiếp cận | Giúp kiểm tra trang đã xác định ngôn ngữ chính và những phần khác ngôn ngữ hay chưa. |

`lang` **không tự dịch nội dung** và không bảo đảm mọi phần mềm đều đổi giọng đọc. Nó mô tả ngôn ngữ của nội dung, giúp các công cụ có thông tin chính xác để làm việc.

## 3. Khai báo ngôn ngữ chính trên phần tử `html`

Với trang có nội dung chính bằng tiếng Việt, đặt `lang="vi"` trên phần tử gốc `html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Giới thiệu khóa học HTML</title>
</head>
<body>
  <header>
    <h1>Học HTML từ nền tảng</h1>
  </header>

  <main>
    <p>Khóa học giúp bạn tạo tài liệu web có cấu trúc rõ ràng.</p>
    <a href="/bai-hoc">Xem danh sách bài học</a>
  </main>
</body>
</html>
```

Trong ví dụ:

- `<!doctype html>` báo hiệu tài liệu sử dụng HTML hiện đại.
- `<html lang="vi">` xác định **ngôn ngữ chính là tiếng Việt** cho phần tử gốc và các phần tử con kế thừa nó.
- `<meta charset="utf-8">` quy định cách giải mã ký tự; đây là nhiệm vụ khác với `lang`.
- `<title>`, `<h1>`, đoạn văn và liên kết đều nằm trong phạm vi ngôn ngữ tiếng Việt được kế thừa từ `html`.

Thường chỉ cần khai báo một lần trên `html` khi toàn trang dùng cùng một ngôn ngữ. Không phải thêm `lang="vi"` lặp lại trên từng đoạn văn hay từng thẻ `span`.

### Chọn ngôn ngữ dựa trên nội dung thực tế

Nếu giao diện trang bằng tiếng Anh thì khai báo `<html lang="en">`, ngay cả khi tác giả là người Việt hoặc người truy cập dùng trình duyệt tiếng Việt. Nếu cùng một website có hai bản dịch ở hai URL khác nhau, mỗi trang phải khai báo ngôn ngữ của **bản nội dung đang được trả về**:

```html
<!-- Trang /vi/gioi-thieu có nội dung tiếng Việt -->
<html lang="vi">

<!-- Trang /en/about có nội dung tiếng Anh -->
<html lang="en">
```

Hai dòng trên minh họa **hai tài liệu riêng**, không đặt hai thẻ `html` cùng lúc trong một tài liệu.

## 4. Viết giá trị `lang` đúng quy ước BCP 47

Giá trị của `lang` là một **thẻ ngôn ngữ (language tag)** theo quy ước BCP 47, không phải tên ngôn ngữ tự do. Dạng cơ bản là mã ngôn ngữ, có thể kèm chữ viết và vùng địa lý khi cần.

| Giá trị | Ý nghĩa | Dùng khi nào? |
| --- | --- | --- |
| `vi` | Tiếng Việt | Phù hợp với phần lớn trang tiếng Việt. |
| `vi-VN` | Tiếng Việt gắn với Việt Nam | Khi có lý do cần xác định biến thể theo vùng. |
| `en` | Tiếng Anh | Khi không cần phân biệt vùng. |
| `en-US` | Tiếng Anh theo quy ước Hoa Kỳ | Khi nội dung thực sự dùng biến thể này. |
| `en-GB` | Tiếng Anh theo quy ước Vương quốc Anh | Khi cần chỉ rõ biến thể này. |
| `fr` | Tiếng Pháp | Cho nội dung tiếng Pháp. |
| `zh-Hans` | Tiếng Trung viết bằng chữ giản thể | Khi cần phân biệt hệ chữ viết. |
| `zh-Hant-TW` | Tiếng Trung, chữ phồn thể, vùng Đài Loan | Khi cả chữ viết và vùng đều có ý nghĩa. |

Các quy tắc dễ nhớ:

1. **Mã ngôn ngữ** đứng trước: `vi`, `en`, `fr`.
2. **Mã hệ chữ viết** nếu có thường dùng dạng bốn chữ cái, ví dụ `Hans` hoặc `Hant`.
3. **Mã vùng** nếu có thường là hai chữ cái, ví dụ `VN`, `US`, `GB`.
4. Dùng **dấu gạch nối `-`**, không dùng dấu gạch dưới `_`.
5. Cách viết hoa như `vi-VN`, `en-US`, `zh-Hans` là quy ước dễ đọc; BCP 47 không phân biệt chữ hoa và chữ thường khi đối chiếu thẻ ngôn ngữ.

Những giá trị sau là cách khai báo sai hoặc không phù hợp:

```html
<!-- Sai: "vn" là mã quốc gia, không phải mã tiếng Việt -->
<html lang="vn">

<!-- Sai: dùng dấu gạch dưới thay cho gạch nối -->
<html lang="vi_VN">

<!-- Sai: viết tên ngôn ngữ thay cho thẻ BCP 47 -->
<html lang="Vietnamese">

<!-- Đúng cho trang có nội dung tiếng Việt -->
<html lang="vi">
```

Không cần mặc định thêm vùng cho mọi trang. Với văn bản tiếng Việt thông thường, `vi` là khai báo ngắn gọn và đủ rõ nghĩa.

## 5. Ngôn ngữ được kế thừa qua cây DOM

Trình duyệt phân tích HTML thành **DOM** (cây các nút của tài liệu). Trong cây này, thuộc tính `lang` của phần tử cha xác định ngôn ngữ cho văn bản của các phần tử con, trừ khi phần tử con khai báo `lang` riêng.

Xem ví dụ:

```html
<html lang="vi">
<body>
  <main>
    <h1>Hướng dẫn sử dụng</h1>
    <p>Chọn nút bên dưới để tiếp tục.</p>

    <button type="button" lang="en">Continue</button>

    <p>Nhấn nút để sang bước tiếp theo.</p>
  </main>
</body>
</html>
```

Có thể hình dung phạm vi ngôn ngữ như sau:

```text
html [vi]
└── body [kế thừa vi]
    └── main [kế thừa vi]
        ├── h1 [vi]
        ├── p [vi]
        ├── button [en: khai báo riêng]
        └── p [vi: tiếp tục kế thừa từ main]
```

Đặt `lang="en"` trên nút chỉ đổi ngôn ngữ của nút và nội dung bên trong nó; đoạn văn phía sau không bị đổi thành tiếng Anh.

### Đổi ngôn ngữ cho một cụm từ

Với nội dung chính bằng tiếng Việt nhưng có cụm từ tiếng Anh, bọc cụm từ trong phần tử nội tuyến phù hợp:

```html
<p>
  Khi lưu thành công, hệ thống hiển thị thông báo
  <span lang="en">Saved successfully</span>.
</p>
```

`span` không mang thêm ngữ nghĩa riêng, nhưng là phần tử hữu ích để đánh dấu ranh giới ngôn ngữ của một đoạn ngắn. Nếu từ hoặc cụm từ đã có phần tử mang ý nghĩa riêng, có thể đặt `lang` ngay trên phần tử đó:

```html
<p>
  Tài liệu dùng thuật ngữ
  <em lang="en">progressive enhancement</em>
  để nói về cách xây dựng trải nghiệm hoạt động từ nền tảng.
</p>
```

### Đổi ngôn ngữ cho cả một khối

Khi một câu trích dẫn, đoạn giải thích hoặc mục riêng hoàn toàn bằng tiếng Anh, đặt `lang` trên phần tử bao nội dung đó:

```html
<article lang="vi">
  <h2>Ghi chú về khả năng tiếp cận</h2>
  <p>Trích dẫn từ tài liệu tham khảo:</p>

  <blockquote lang="en">
    <p>Use the language of the content to label the content.</p>
  </blockquote>

  <p>Phần giải thích tiếp tục bằng tiếng Việt.</p>
</article>
```

Phần tử `blockquote` và đoạn `p` bên trong dùng tiếng Anh; những phần tử bên ngoài tiếp tục dùng tiếng Việt theo `article`.

**Lưu ý:** Không nhất thiết đánh dấu từng từ vay mượn, tên riêng, tên thương hiệu hay thuật ngữ kỹ thuật đã trở thành một phần bình thường của câu tiếng Việt. Mục tiêu là xác định những phần thật sự đổi ngôn ngữ và có thể khiến công nghệ hỗ trợ phát âm sai nếu thiếu khai báo.

### Thuộc tính `lang=""` rỗng có ý nghĩa gì?

`lang=""` trên một phần tử thể hiện rằng ngôn ngữ của phần tử ấy **không xác định**, và nó không tiếp tục kế thừa giá trị `lang` của phần tử cha. Vì vậy, đừng dùng `lang=""` để có ý nghĩa “giữ nguyên ngôn ngữ từ cha”. Muốn kế thừa, hãy **bỏ thuộc tính `lang`** trên phần tử con.

## 6. Phân biệt `lang` với các thuộc tính và tín hiệu khác

Những khái niệm dưới đây liên quan đến ngôn ngữ hoặc hiển thị văn bản nhưng giải quyết các vấn đề khác nhau:

| Khái niệm | Nó cho biết điều gì? | Ví dụ |
| --- | --- | --- |
| `lang` | Ngôn ngữ của nội dung trong phần tử hiện tại. | `<html lang="vi">` |
| `charset` | Bộ mã dùng để giải mã ký tự của tài liệu HTML. | `<meta charset="utf-8">` |
| `hreflang` | Ngôn ngữ dự kiến của **tài nguyên đích** được liên kết. | `<a href="/en/help" hreflang="en">...` |
| `dir` | Hướng trình bày văn bản, như trái sang phải hoặc phải sang trái. | `<p dir="rtl">...` |
| `Accept-Language` | Ngôn ngữ người dùng ưu tiên, được trình duyệt có thể gửi khi yêu cầu tài nguyên. | Giá trị tiêu đề HTTP như `vi,en;q=0.8` |
| `navigator.language` | Ngôn ngữ ưu tiên do môi trường trình duyệt cung cấp cho JavaScript. | `vi-VN` |

Ví dụ, một liên kết tiếng Việt trỏ tới tài liệu tiếng Anh:

```html
<html lang="vi">
<body>
  <p>
    Bạn có thể tham khảo
    <a href="/en/help" hreflang="en">hướng dẫn bằng tiếng Anh</a>.
  </p>
</body>
</html>
```

Nội dung hiển thị của liên kết vẫn là **tiếng Việt**, nên nó kế thừa `lang="vi"`. `hreflang="en"` chỉ mô tả ngôn ngữ của trang đích. Nếu chính chữ trên liên kết được viết bằng tiếng Anh, có thể kết hợp cả hai:

```html
<a href="/en/help" lang="en" hreflang="en">English help</a>
```

### Ngôn ngữ và hướng chữ viết là hai việc riêng

Nhiều ngôn ngữ được viết từ phải sang trái. `lang` không thay thế cho `dir`:

```html
<p lang="ar" dir="rtl">مرحبا بكم</p>
```

Ở đây, `lang="ar"` mô tả ngôn ngữ Ả Rập, còn `dir="rtl"` chỉ hướng văn bản phải sang trái. Đối với văn bản do người dùng nhập mà chưa biết hướng, `dir="auto"` có thể phù hợp trong một số giao diện.

### Ngôn ngữ trang không phải lựa chọn ngôn ngữ của người truy cập

Trang có thể dùng `lang="vi"` ngay cả khi người dùng đang sử dụng trình duyệt tiếng Anh. Nếu ứng dụng có chức năng chuyển sang bản dịch tiếng Anh, cần **thay nội dung hiển thị** và đồng thời cập nhật khai báo ngôn ngữ của trang, chẳng hạn:

```js
// Chỉ thực hiện sau khi nội dung của trang đã chuyển sang tiếng Anh.
document.documentElement.lang = "en";
```

Chỉ đổi `lang` mà không đổi văn bản không phải là chức năng dịch và sẽ khiến thông tin ngôn ngữ trở nên sai.

## 7. Dùng `:lang()` trong CSS

CSS có pseudo-class `:lang()` để chọn phần tử theo ngôn ngữ của nó, kể cả khi ngôn ngữ đó được kế thừa từ phần tử cha.

```html
<html lang="vi">
<head>
  <style>
    :lang(en) {
      hyphens: auto;
    }
  </style>
</head>
<body>
  <p>Đây là phần tiếng Việt.</p>
  <p lang="en">A long English paragraph may use language-aware hyphenation.</p>
</body>
</html>
```

Trong ví dụ, quy tắc CSS áp dụng cho phần tử được nhận diện có ngôn ngữ tiếng Anh. Việc ngắt từ tự động thực tế còn phụ thuộc từ điển và mức hỗ trợ của trình duyệt.

Phân biệt:

- `:lang(en)` có thể khớp phần tử có ngôn ngữ kế thừa là tiếng Anh, và cả các thẻ như `en-US`.
- `[lang="en"]` chỉ khớp phần tử **có thuộc tính `lang` được viết trực tiếp** với giá trị đúng bằng `en`.

Vì vậy, dùng `:lang()` khi mục đích là lựa chọn theo **ngôn ngữ của nội dung**.

## 8. Các lỗi thường gặp và cách sửa

### Lỗi 1: Không khai báo ngôn ngữ trên `html`

```html
<html>
  <head><title>Trang chủ</title></head>
  <body><h1>Xin chào</h1></body>
</html>
```

**Cách sửa:** thêm `lang="vi"` vào phần tử `html` khi tài liệu bằng tiếng Việt.

### Lỗi 2: Sao chép mẫu nhưng giữ sai ngôn ngữ

```html
<html lang="en">
  <body>
    <h1>Thông tin khóa học</h1>
    <p>Đăng ký để nhận tài liệu học tập.</p>
  </body>
</html>
```

**Cách sửa:** dùng `lang="vi"` vì nội dung thực tế bằng tiếng Việt. Không dựa vào ngôn ngữ của bộ khung HTML ban đầu.

### Lỗi 3: Đánh dấu toàn bộ đoạn là tiếng Anh khi chỉ có một cụm tiếng Anh

```html
<!-- Sai phạm vi: phần lớn câu vẫn bằng tiếng Việt -->
<p lang="en">Nhấn nút Continue để tiếp tục.</p>

<!-- Đúng phạm vi -->
<p>Nhấn nút <span lang="en">Continue</span> để tiếp tục.</p>
```

### Lỗi 4: Dùng `lang` để khai báo ngôn ngữ lập trình

```html
<!-- Không nên dùng "javascript" để mô tả một ngôn ngữ tự nhiên -->
<code lang="javascript">const ready = true;</code>

<!-- Dùng class hoặc cơ chế của thư viện tô màu cú pháp nếu cần -->
<code class="language-javascript">const ready = true;</code>
```

`lang` dùng cho **ngôn ngữ tự nhiên** của nội dung. Tên ngôn ngữ lập trình không phải giá trị thay thế cho mã BCP 47 dùng để khai báo ngôn ngữ văn bản.

### Lỗi 5: Cố dùng `lang` để giải quyết lỗi dấu tiếng Việt

Nếu văn bản xuất hiện ký tự lỗi như `Tiáº¿ng Viá»‡t`, hãy kiểm tra mã hóa, cách lưu tệp và `<meta charset="utf-8">`. Đổi `lang="vi"` không tự sửa lỗi giải mã ký tự. Cần cấu hình đúng **cả mã hóa lẫn ngôn ngữ** vì chúng phục vụ hai mục đích độc lập.

## 9. Kiểm tra khai báo trong trình duyệt

Một quy trình kiểm tra ngắn cho trang đã triển khai:

1. Mở trang và kiểm tra phần tử `html` trong DevTools: giá trị `lang` có trùng với ngôn ngữ của nội dung chính không?
2. Xem các đoạn đổi ngôn ngữ: phần tử bao đoạn đó có `lang` thích hợp và phạm vi vừa đủ không?
3. Nếu có liên kết đến phiên bản ngôn ngữ khác, kiểm tra riêng `hreflang` cho **trang đích** và `lang` cho **chữ đang hiển thị**.
4. Với trang đổi ngôn ngữ động, kiểm tra cả nội dung và `document.documentElement.lang` sau khi chuyển.
5. Khi có điều kiện, thử trình đọc màn hình với giọng đọc hỗ trợ các ngôn ngữ được dùng để kiểm tra trải nghiệm thực tế.

Có thể nhanh chóng xem ngôn ngữ khai báo trên phần tử gốc trong Console:

```js
document.documentElement.getAttribute("lang");
// Ví dụ mong đợi: "vi"
```

Tổ chức W3C đưa ra các tiêu chí khả năng tiếp cận liên quan: **WCAG 2.2 – 3.1.1 Language of Page** (ngôn ngữ của trang, mức A) và **3.1.2 Language of Parts** (ngôn ngữ của các phần, mức AA). Đây là cơ sở tốt để đánh giá cả ngôn ngữ chính lẫn những đoạn đổi ngôn ngữ.

## 10. Thực hành: sửa khai báo của trang song ngữ

**Đề bài.** Trang giới thiệu ứng dụng có văn bản chính bằng tiếng Việt và một nút tiếng Anh. Đoạn HTML dưới đây có hai vấn đề liên quan đến ngôn ngữ:

```html
<!doctype html>
<html lang="vn">
<head>
  <meta charset="utf-8">
  <title>Giới thiệu ứng dụng</title>
</head>
<body>
  <main>
    <h1>Ứng dụng học tập</h1>
    <p>Chọn nút dưới đây để bắt đầu sử dụng.</p>
    <button type="button">Get started</button>
  </main>
</body>
</html>
```

Hãy xác định mã `lang` đúng cho toàn trang và khai báo riêng cho nút. Tự trả lời thêm: liệu có cần đặt `lang="vi"` trên `h1` và `p` hay không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Giới thiệu ứng dụng</title>
</head>
<body>
  <main>
    <h1>Ứng dụng học tập</h1>
    <p>Chọn nút dưới đây để bắt đầu sử dụng.</p>
    <button type="button" lang="en">Get started</button>
  </main>
</body>
</html>
```

`vi` là mã của tiếng Việt, còn `en` dùng cho nhãn nút tiếng Anh. `h1` và `p` kế thừa `lang="vi"` từ `html`, nên không cần khai báo lại.

</details>

## 11. Ghi nhớ

- Đặt `lang` trên `html` để xác định ngôn ngữ chính của **tài liệu HTML**.
- Dùng thẻ ngôn ngữ BCP 47 như `vi`, `en`, `en-US`; không dùng tên ngôn ngữ hoặc mã quốc gia thay thế.
- Văn bản con kế thừa ngôn ngữ từ phần tử cha. Khai báo `lang` riêng khi một phần thật sự đổi ngôn ngữ.
- `lang` xác định ngôn ngữ; `charset` xác định mã hóa; `hreflang` mô tả ngôn ngữ của liên kết đích; `dir` xác định hướng chữ viết.
- Nội dung HTML đúng ngữ nghĩa, được khai báo ngôn ngữ rõ ràng, giúp trang có nền tảng khả năng tiếp cận tốt ngay trước khi CSS hoặc JavaScript hoạt động.
