# Khai báo `lang` cho tài liệu và đoạn nội dung khác ngôn ngữ

> **Chương:** Ngôn ngữ và quốc tế hóa  
> **Trọng tâm:** Khai báo **ngôn ngữ chính** của tài liệu HTML bằng `<html lang="vi">`; chỉ định ngôn ngữ riêng cho **đoạn, câu hoặc cụm từ** khác ngôn ngữ bằng `lang` trên phần tử phù hợp; hiểu cách ngôn ngữ được kế thừa trong DOM, mã ngôn ngữ theo BCP 47 và vai trò của khai báo đối với trình đọc màn hình, khả năng tiếp cận, trình duyệt và ứng dụng đa ngôn ngữ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao trang tiếng Việt nên khai báo `<html lang="vi">` ngay ở phần tử gốc.
2. Biết `lang` biểu diễn **ngôn ngữ của nội dung**, không phải nơi người dùng đang ở, bảng mã ký tự hoặc ngôn ngữ giao diện của trình duyệt.
3. Dùng thẻ `<span lang="en">` cho cụm tiếng Anh, `<blockquote lang="en">` cho trích dẫn tiếng Anh và khai báo lại `lang="vi"` cho phần tiếng Việt nằm bên trong một vùng ngoại ngữ.
4. Hiểu cơ chế **kế thừa ngôn ngữ từ phần tử tổ tiên**, vai trò của BCP 47 và một số mã như `vi`, `en`, `en-US`, `fr`, `ja`, `zh-Hans`, `ar`.
5. Phân biệt `lang` với `charset`, `hreflang`, `dir`, `Content-Language` và `navigator.language`.
6. Chỉ ra tác động có thể có lên phát âm của trình đọc màn hình, kiểm tra chính tả, quy tắc ngôn ngữ trong CSS và một số hành vi trình duyệt.
7. Thiết kế một trang nhiều ngôn ngữ vẫn có nội dung hữu dụng khi CSS hoặc JavaScript không tải.
8. Kiểm thử `lang` trong DOM, DevTools, bằng công nghệ hỗ trợ và với những đoạn tiếng nước ngoài lồng nhau.
9. Liên hệ với WCAG **3.1.1 Language of Page** và **3.1.2 Language of Parts**; nhận diện những trường hợp không nhất thiết phải đánh dấu ngôn ngữ cho từng từ.

## 1. Vấn đề thực tế: một trang tiếng Việt có một câu tiếng Anh

Xét trang hướng dẫn học HTML bằng tiếng Việt:

~~~html
<!doctype html>
<html>
  <head>
    <meta charset="utf-8">
    <title>Bài học HTML</title>
  </head>
  <body>
    <h1>Học HTML đúng ngữ nghĩa</h1>
    <p>Trong tài liệu có câu tiếng Anh: Read the instructions carefully.</p>
  </body>
</html>
~~~

Người dùng nhìn bằng mắt có thể tự nhận ra phần nào là tiếng Việt, phần nào là tiếng Anh. Nhưng **máy và công nghệ hỗ trợ cần thông tin về ngôn ngữ** để diễn giải nội dung chính xác hơn. Khi trang không khai báo ngôn ngữ, trình duyệt hoặc trình đọc màn hình có thể phải suy đoán, dựa vào cài đặt của người dùng hoặc xử lý không như mong đợi.

Phiên bản tốt hơn:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Bài học HTML</title>
  </head>
  <body>
    <main>
      <h1>Học HTML đúng ngữ nghĩa</h1>
      <p>
        Trong tài liệu có câu tiếng Anh:
        <span lang="en">Read the instructions carefully.</span>
      </p>
    </main>
  </body>
</html>
~~~

**Có hai mức khai báo:**

- `<html lang="vi">`: ngôn ngữ mặc định của tài liệu là **tiếng Việt**.
- `<span lang="en">…</span>`: chỉ riêng câu tiếng Anh được khai báo là **tiếng Anh**.

Phần `span` **không tự tạo dòng mới** và không làm thay đổi cấu trúc đoạn văn. Nó cung cấp phạm vi đánh dấu một cụm từ trong dòng (*phrasing content*) để phần đó có thông tin ngôn ngữ khác tổ tiên.

### 1.1. Vì sao việc này liên quan đến khả năng tiếp cận?

Khi trình đọc màn hình có hỗ trợ chuyển ngôn ngữ và giọng nói thích hợp, khai báo `lang` giúp nó có cơ sở đọc câu tiếng Anh bằng quy tắc phát âm tiếng Anh, thay vì cố đọc bằng quy tắc tiếng Việt. Khả năng chuyển giọng thực tế phụ thuộc vào trình duyệt, trình đọc màn hình, cấu hình giọng và thiết bị; **không phải mọi môi trường đều tự chuyển giọng hoàn hảo**.

Ngoài phát âm, thông tin ngôn ngữ còn có thể ảnh hưởng các tính năng như:

- Chia từ, ngắt dòng hoặc xử lý dấu câu theo ngôn ngữ.
- Kiểm tra chính tả trong các điều khiển cho phép nhập văn bản.
- Một số quy tắc lựa chọn font chữ hoặc biến thể ký tự trong hệ thống hiển thị.
- CSS selector `:lang()` khi thiết kế kiểu chữ hoặc chú thích theo ngôn ngữ.
- Các công cụ phân tích nội dung và dịch thuật có hỗ trợ metadata ngôn ngữ.

**Không suy ra:** chỉ thêm `lang` sẽ tự động **dịch nội dung** hoặc cài đặt giọng đọc chưa có trên thiết bị. `lang` là khai báo ngữ nghĩa, không phải phần mềm dịch hay công cụ phát âm.

## 2. `lang` là thuộc tính toàn cục của HTML

`lang` là **global attribute**, có thể khai báo trên nhiều phần tử HTML để chỉ định ngôn ngữ của nội dung bên trong và một số giá trị văn bản gắn với phần tử.

Ví dụ:

~~~html
<html lang="vi">
~~~

~~~html
<p lang="en">This sentence is in English.</p>
~~~

~~~html
<blockquote lang="fr">
  La simplicité est importante.
</blockquote>
~~~

~~~html
<span lang="ja">こんにちは</span>
~~~

Không cần thêm JavaScript để trình duyệt có thông tin `lang`. Nó đã nằm trong **HTML gốc**, được parser đọc và được phản ánh trong DOM.

### 2.1. Gắn `lang` lên phần tử gốc của trang

Với tài liệu mà nội dung chính là tiếng Việt, cấu trúc cơ bản:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Giới thiệu HTML</title>
  </head>
  <body>
    <h1>HTML và ý nghĩa nội dung</h1>
    <p>HTML cung cấp cấu trúc và ngữ nghĩa cho trang web.</p>
  </body>
</html>
~~~

Đặt `lang` trên `<html>` có lợi vì nó là phần tử gốc, nên **hầu hết các nội dung hậu duệ** sẽ kế thừa ngôn ngữ đó nếu không có khai báo khác gần hơn.

**Không chỉ đặt `lang="vi"` trên `<body>`** khi bạn có thể khai báo ở `<html>`: làm vậy có thể để metadata như tiêu đề tài liệu ngoài phạm vi được khai báo theo cách bạn mong muốn.

### 2.2. Trang tiếng Anh cũng cần khai báo

Nếu phiên bản đầy đủ của trang viết bằng tiếng Anh:

~~~html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>Introduction to HTML</title>
  </head>
  <body>
    <h1>Introduction to HTML</h1>
    <p>HTML provides structure and meaning for web content.</p>
  </body>
</html>
~~~

**Khai báo theo ngôn ngữ thực tế của nội dung**, không dựa vào quốc gia lưu trữ máy chủ hoặc ngôn ngữ giao diện quản trị của nhà phát triển.

### 2.3. Trang có nhiều ngôn ngữ không nhất thiết mang nhiều `lang` ở root

Một phần tử `<html>` thường có **một** giá trị `lang` làm ngôn ngữ mặc định. Các phần khác ngôn ngữ được khai báo ở **phần tử bao quanh đoạn đó**.

~~~html
<html lang="vi">
  ...
  <p>Hướng dẫn tiếng Việt.</p>
  <p lang="en">English instructions.</p>
  <p>Tiếp tục hướng dẫn tiếng Việt.</p>
~~~

Nếu một website có các phiên bản ngôn ngữ độc lập, mỗi **tài liệu phiên bản** nên có giá trị `lang` phản ánh nội dung chính của chính trang đó.

## 3. Quy tắc kế thừa ngôn ngữ trong DOM

Đây là cơ chế quan trọng nhất để hiểu cách khai báo cho nhiều đoạn.

### 3.1. Phần tử không có `lang` thường kế thừa từ tổ tiên

~~~html
<html lang="vi">
  <body>
    <main>
      <h1>Khóa học HTML</h1>
      <section>
        <h2>Tổng quan</h2>
        <p>Nội dung của bài học.</p>
      </section>
    </main>
  </body>
</html>
~~~

Không có `lang` riêng trên `<main>`, `<h1>`, `<h2>` hoặc `<p>`, nên chúng thường có **ngôn ngữ xác định từ tổ tiên gần nhất**, ở đây là `<html lang="vi">`.

Không cần lặp lại:

~~~html
<!-- Dư thừa khi đã có html lang="vi". -->
<h1 lang="vi">Khóa học HTML</h1>
<p lang="vi">Nội dung bài học.</p>
~~~

Trừ khi có lý do thay đổi cục bộ, chỉ khai báo **một lần ở phạm vi bao phù hợp** giúp mã dễ đọc, dễ bảo trì.

### 3.2. Khai báo gần nhất ghi đè cho phần tử và con cháu

~~~html
<main lang="vi">
  <h1>Giải thích một cụm tiếng Anh</h1>

  <section lang="en">
    <h2>Useful terms</h2>
    <p>Learn how to build accessible web pages.</p>
  </section>

  <p>Phần cuối quay lại tiếng Việt.</p>
</main>
~~~

Trong ví dụ:

~~~text
main lang="vi"
│
├── h1              → vi
│
├── section lang=en → en
│   ├── h2          → en
│   └── p           → en
│
└── p               → vi
~~~

Sau khi đóng `</section>`, khai báo tiếng Anh **không “lan” sang** các phần tử anh em. Đoạn cuối tiếp tục kế thừa tiếng Việt từ `<main lang="vi">`.

### 3.3. Đổi ngược một phần nhỏ nằm trong đoạn ngoại ngữ

~~~html
<section lang="en">
  <h2>Vietnamese examples</h2>
  <p>
    The expression
    <span lang="vi">Xin chào</span>
    is a greeting in Vietnamese.
  </p>
</section>
~~~

Ngôn ngữ của `section` là tiếng Anh. Riêng `<span lang="vi">Xin chào</span>` là tiếng Việt. Đây là **phạm vi lồng nhau**: phần tử con có giá trị `lang` riêng xác định ngôn ngữ cho nó, không làm thay đổi ngôn ngữ của nội dung nằm trước/sau.

### 3.4. Đừng chỉ gắn `lang` vào một phần tử không bao đúng văn bản

Ví dụ sai ý định:

~~~html
<p>
  <span lang="en"></span>
  Read the instructions carefully.
</p>
~~~

`span` rỗng không bao quanh văn bản tiếng Anh, nên câu tiếng Anh vẫn kế thừa ngôn ngữ của `p` hoặc tổ tiên. Cách đúng:

~~~html
<p>
  <span lang="en">Read the instructions carefully.</span>
</p>
~~~

**Quy tắc:** thuộc tính phải nằm trên **phần tử chứa đúng phạm vi nội dung** cần khai báo.

### 3.5. `lang=""` không có nghĩa “quay về ngôn ngữ cha”

~~~html
<div lang="en">
  <p>English description.</p>
  <p lang="">Unknown language.</p>
</div>
~~~

Theo mô hình ngôn ngữ của HTML, một giá trị `lang` **rỗng** biểu thị ngôn ngữ **không xác định** trong phạm vi đó, không phải “dùng lại tiếng Anh từ cha”. Nếu muốn tiếng Anh, thường chỉ cần **bỏ thuộc tính** trên `p` để kế thừa; nếu thật sự là tiếng Việt, ghi `lang="vi"`.

Đừng dùng `lang=""` như một “công tắc reset” chung trong ứng dụng. Tình huống ngôn ngữ không xác định có thể có thật nhưng không phải lựa chọn thích hợp cho hầu hết nội dung học tập.

## 4. Mã ngôn ngữ theo BCP 47: viết đúng hơn là viết dài

Giá trị `lang` nên là **mã ngôn ngữ hợp lệ theo BCP 47** (Best Current Practice 47, dựa trên RFC 5646 và các đăng ký mã liên quan). BCP 47 hỗ trợ ngôn ngữ, đôi khi có thêm chữ viết (*script*) và vùng (*region*).

### 4.1. Một số mã thực tế

| Giá trị `lang` | Ý nghĩa | Khi nào phù hợp |
| --- | --- | --- |
| `vi` | Tiếng Việt | Trang hoặc đoạn tiếng Việt. |
| `en` | Tiếng Anh | Đoạn tiếng Anh không cần phân biệt vùng. |
| `en-US` | Tiếng Anh theo quy ước Hoa Kỳ | Khi nội dung thật sự cần nhấn mạnh biến thể này. |
| `en-GB` | Tiếng Anh theo quy ước Vương quốc Anh | Khi khác biệt ngôn ngữ/vùng có ý nghĩa. |
| `fr` | Tiếng Pháp | Đoạn tiếng Pháp. |
| `ja` | Tiếng Nhật | Đoạn tiếng Nhật. |
| `ko` | Tiếng Hàn | Đoạn tiếng Hàn. |
| `zh-Hans` | Tiếng Trung dùng chữ giản thể | Khi cần chỉ rõ hệ chữ. |
| `zh-Hant` | Tiếng Trung dùng chữ phồn thể | Khi cần chỉ rõ hệ chữ. |
| `pt-BR` | Tiếng Bồ Đào Nha theo quy ước Brazil | Khi biến thể Brazil có ý nghĩa. |
| `ar` | Tiếng Ả Rập | Cần cân nhắc thêm `dir="rtl"` để đúng hướng hiển thị. |
| `he` | Tiếng Hebrew | Cần cân nhắc thêm `dir="rtl"`. |
| `sr-Latn` | Tiếng Serbia viết bằng chữ Latin | Khi hệ chữ cần được nêu rõ. |

Với khóa học bằng tiếng Việt, khai báo `lang="vi"` thường **đủ**. `lang="vi-VN"` là một mã có thể hợp lệ nhưng không phải điều kiện bắt buộc để nội dung tiếng Việt được hiểu là tiếng Việt.

### 4.2. Cấu trúc mã ngôn ngữ thường gặp

~~~text
en       → ngôn ngữ
en-GB    → ngôn ngữ + vùng
zh-Hant  → ngôn ngữ + hệ chữ
~~~

Không phải mọi tổ hợp ký tự nối bằng dấu gạch ngang đều là mã BCP 47 hợp lệ. Nên dùng mã đã được đăng ký và phù hợp với nội dung thay vì tự tạo tên gọi riêng.

### 4.3. Những mã dễ viết sai

| Cách ghi | Vấn đề | Nên dùng |
| --- | --- | --- |
| `lang="vn"` | `VN` thường là mã quốc gia; không phải mã ngôn ngữ tiếng Việt | `lang="vi"` |
| `lang="eng"` | BCP 47 ưu tiên mã ngôn ngữ ngắn đã được đăng ký khi có mã tương ứng | `lang="en"` |
| `lang="english"` | Tên ngôn ngữ tự viết, không phải tag BCP 47 chuẩn | `lang="en"` |
| `lang="en_US"` | Dùng dấu gạch dưới theo kiểu locale của một số thư viện, không phải cấu trúc BCP 47 thông thường | `lang="en-US"` |
| `lang="vi_VN"` | Dấu gạch dưới không phù hợp cú pháp tag này | `lang="vi-VN"` hoặc `vi` |
| `lang="zh-CN"` cho mọi văn bản chữ Hán | Vùng không luôn nói đủ về hệ chữ của từng nội dung | Cân nhắc `zh-Hans` hoặc `zh-Hant` nếu cần phân biệt chữ viết |

**Quan trọng:** không phải cứ thêm vùng là “chính xác hơn”. Một đoạn tiếng Anh chung có thể dùng `en`. Chỉ thêm `-US` hoặc `-GB` khi nội dung hoặc nhiệm vụ có khác biệt đáng kể và bạn biết điều đó.

### 4.4. Chữ hoa/chữ thường trong tag

Mã ngôn ngữ BCP 47 được xử lý không phân biệt hoa/thường về ý nghĩa, nhưng có **quy ước trình bày**:

- Ngôn ngữ chữ thường: `en`, `vi`.
- Hệ chữ chữ đầu hoa: `Hans`, `Hant`, `Latn`.
- Vùng chữ hoa: `US`, `GB`, `BR`.

Ví dụ nên viết `en-US` thay vì `EN-us` để dễ đọc, dù hai dạng có thể được hiểu như cùng một tag theo quy tắc đối sánh phù hợp.

### 4.5. `und` và `zxx` chỉ dành cho tình huống đặc biệt

Trong BCP 47:

- `und` dùng khi ngôn ngữ **không xác định**.
- `zxx` dùng cho nội dung **không có nội dung ngôn ngữ học** (*no linguistic content*).

Đây **không** phải lựa chọn thay thế hàng ngày cho `vi` hoặc `en`. Đừng gắn `lang="zxx"` cho toàn bộ đoạn code, tên thương hiệu hoặc mọi câu có số chỉ vì muốn trình đọc màn hình “đọc đúng hơn”; kết quả cần dựa vào loại nội dung thật và kiểm thử công nghệ hỗ trợ.

## 5. Đánh dấu đoạn nội dung **khác ngôn ngữ**

### 5.1. Một cụm nằm giữa câu: dùng `<span>`

~~~html
<p>
  Thuật ngữ
  <span lang="en">progressive enhancement</span>
  thường được dùng khi nói về khả năng hoạt động khi
  JavaScript hoặc CSS gặp lỗi.
</p>
~~~

`span` là phần tử dùng để nhóm **một phần nội dung trong dòng** khi cần thuộc tính hoặc xử lý đặc biệt mà không có một phần tử ngữ nghĩa riêng phù hợp hơn.

### 5.2. Cả đoạn bằng ngôn ngữ khác: đặt `lang` trên `<p>`

~~~html
<p lang="en">
  The page should still be useful when scripts are unavailable.
</p>
~~~

Không cần bọc một `span lang="en"` bên trong nếu **toàn bộ đoạn** đều là tiếng Anh. Chọn **phạm vi nhỏ nhất mà vẫn đúng về ngữ nghĩa và dễ bảo trì**.

### 5.3. Nhiều đoạn cùng ngôn ngữ: đặt trên phần tử bao

~~~html
<section lang="en" aria-labelledby="english-section-title">
  <h2 id="english-section-title">English practice</h2>
  <p>Read the instructions.</p>
  <ol>
    <li>Open the HTML file.</li>
    <li>Inspect the document structure.</li>
    <li>Test with a keyboard.</li>
  </ol>
</section>
~~~

Vì `section` có `lang="en"`, tất cả tiêu đề, đoạn và danh sách bên trong sẽ dùng ngôn ngữ đó **trừ những phần tử khai báo khác**. Cách này tránh lặp `lang` cho từng `li`.

### 5.4. Một trích dẫn dài: `<blockquote lang="…">`

~~~html
<figure>
  <blockquote lang="en">
    <p>Make the content understandable before adding decoration.</p>
  </blockquote>
  <figcaption>
    Câu tiếng Anh dùng trong bài tập minh họa.
  </figcaption>
</figure>
~~~

Ở đây văn bản trong `blockquote` là tiếng Anh, còn `figcaption` là tiếng Việt và tiếp tục kế thừa ngôn ngữ tài liệu. Sử dụng `blockquote` khi đó **thật sự là trích dẫn khối**, không chỉ để thụt lề một văn bản ngoại ngữ.

### 5.5. Một tiêu đề phụ hoặc mục menu có ngôn ngữ riêng

~~~html
<nav aria-label="Chọn tài liệu tham khảo">
  <ul>
    <li>
      <a href="/vi/tai-lieu">Tài liệu tiếng Việt</a>
    </li>
    <li>
      <a href="/en/docs" lang="en" hreflang="en">
        English documentation
      </a>
    </li>
  </ul>
</nav>
~~~

Hai thuộc tính trên liên kết có **hai ý nghĩa khác nhau**:

- `lang="en"`: văn bản **“English documentation”** của liên kết là tiếng Anh.
- `hreflang="en"`: tài nguyên mà `href` trỏ tới được khai báo là **tiếng Anh**.

Nếu bạn viết nhãn liên kết **bằng tiếng Việt** “Đọc tài liệu tiếng Anh”, đừng gắn `lang="en"` lên toàn bộ nhãn đó chỉ vì đích liên kết là tiếng Anh:

~~~html
<a href="/en/docs" hreflang="en">Đọc tài liệu tiếng Anh</a>
~~~

### 5.6. Ngôn ngữ của ảnh có văn bản thay thế

Với ảnh là tài nguyên không có ngôn ngữ như một đoạn văn, thông tin ngôn ngữ vẫn quan trọng đối với **văn bản thay thế** trong thuộc tính `alt`:

~~~html
<!-- Alt bằng tiếng Việt, kế thừa vi từ trang. -->
<img src="/images/html-structure.png"
     alt="Sơ đồ cấu trúc một tài liệu HTML">
~~~

Nếu một ảnh trong tài liệu tiếng Việt cần **alt bằng tiếng Anh** vì ngữ cảnh đặc biệt, có thể đặt `lang="en"` trên `img`:

~~~html
<img src="/images/english-diagram.png"
     lang="en"
     alt="Diagram of the HTML document structure">
~~~

**Thiết kế thường tốt hơn:** khi mục đích phục vụ người đọc tiếng Việt, dùng `alt` tiếng Việt dễ hiểu thay vì chuyển giọng không cần thiết. Thuộc tính `alt` là **văn bản**, không thể đặt các thẻ `<span>` bên trong giá trị `alt`.

### 5.7. Trường nhập và nhãn

~~~html
<form action="/lien-he" method="post">
  <label for="email">Email liên hệ</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required>
  <button type="submit">Gửi liên hệ</button>
</form>
~~~

Với giao diện tiếng Việt, nhãn và thông báo thường kế thừa `lang="vi"` từ `<html>`. **Không** cần gắn `lang="en"` chỉ vì từ “email” có nguồn gốc tiếng Anh; đó là từ được sử dụng phổ biến trong tiếng Việt.

Nếu một biểu mẫu riêng hoàn toàn bằng tiếng Anh:

~~~html
<fieldset lang="en">
  <legend>Contact information</legend>
  <label for="contact-name">Name</label>
  <input id="contact-name" name="contactName">
</fieldset>
~~~

ngôn ngữ tiếng Anh có thể đặt ở phần tử bao. Tuy nhiên, **dữ liệu người dùng nhập** có thể sử dụng ngôn ngữ khác với giao diện; khai báo ngôn ngữ của nhãn không thể đảm bảo hay xác thực ngôn ngữ mà người dùng sẽ nhập.

### 5.8. Khi không nên đánh dấu từng từ

Các trường hợp **không nhất thiết** phải gắn `lang` riêng:

- **Tên riêng**: tên người, địa danh, thương hiệu ở ngữ cảnh thông thường.
- **Thuật ngữ kỹ thuật** đã được dùng như một phần tiếng Việt trong cộng đồng học tập.
- **Từ vay mượn** đã trở thành một phần của cách diễn đạt tiếng Việt như “email”, “web”, “blog”.
- **Từ/cụm từ không xác định được ngôn ngữ** một cách đáng tin.
- Một đoạn mã nguồn có cú pháp máy tính chứ không phải câu văn tự nhiên.

Ví dụ:

~~~html
<p>Bạn có thể gửi email và kiểm tra trang bằng trình duyệt.</p>
~~~

Không cần:

~~~html
<!-- Thường quá mức và khó bảo trì trong câu tiếng Việt thông thường. -->
<p>
  Bạn có thể gửi <span lang="en">email</span>
  và kiểm tra trang bằng trình duyệt.
</p>
~~~

Điều quan trọng là **đoạn ngôn ngữ thực sự khác** có thể được xác định, không phải đánh dấu mọi từ có nguồn gốc từ ngôn ngữ nước ngoài.

## 6. `lang` không phải `charset`, `hreflang`, `dir` hay ngôn ngữ trình duyệt

Những thuộc tính và thông tin sau thường xuất hiện gần nhau nhưng giải quyết **bài toán khác nhau**:

| Khái niệm | Ví dụ | Chức năng |
| --- | --- | --- |
| Ngôn ngữ của nội dung | `<html lang="vi">` | Xác định ngôn ngữ mặc định cho nội dung tài liệu. |
| Ngôn ngữ một đoạn | `<span lang="en">Hello</span>` | Ghi đè ngôn ngữ cho đoạn cụ thể. |
| Bảng mã ký tự | `<meta charset="utf-8">` | Cho trình duyệt biết cách diễn giải byte thành ký tự. |
| Ngôn ngữ dự kiến của trang đích | `<a hreflang="en" href="/en">` | Gợi ý ngôn ngữ tài nguyên được liên kết. |
| Hướng văn bản | `dir="rtl"` | Điều khiển hướng cơ sở hiển thị văn bản hai chiều. |
| Ngôn ngữ ưu tiên từ trình duyệt | `navigator.language` / HTTP `Accept-Language` | Thể hiện ưu tiên người dùng/trình duyệt, không phải ngôn ngữ nội dung của trang hiện tại. |
| Thông tin HTTP về ngôn ngữ phản hồi | `Content-Language: vi` | Metadata HTTP về đối tượng phản hồi/người đọc dự kiến; không thay thế ngôn ngữ cụ thể ở từng đoạn HTML. |
| Chọn phiên bản ngôn ngữ | Liên kết tới `/en/` hoặc `/vi/` | Cơ chế điều hướng tới tài liệu được biên soạn/địa phương hóa tương ứng. |

### 6.1. `charset="utf-8"` và `lang="vi"` là hai khai báo khác nhau

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Tiếng Việt có dấu</title>
  </head>
  <body>
    <p>Đây là nội dung tiếng Việt.</p>
  </body>
</html>
~~~

`charset="utf-8"` giúp giải mã chính xác các ký tự như **ă, â, đ, ê, ô, ơ, ư** khi dữ liệu byte được mã hóa UTF-8. `lang="vi"` xác định **ngôn ngữ** của nội dung. Cả hai quan trọng nhưng **không thay thế nhau**.

Một trang có `<html lang="vi">` mà gửi byte theo mã hóa sai vẫn có thể hiển thị chữ lỗi; ngược lại, một trang UTF-8 hoàn hảo nhưng thiếu `lang` vẫn thiếu metadata ngôn ngữ.

### 6.2. `hreflang` không đổi ngôn ngữ văn bản liên kết

~~~html
<a href="/en/start" hreflang="en">
  Mở hướng dẫn bằng tiếng Anh
</a>
~~~

Văn bản của liên kết là tiếng Việt, nên kế thừa `lang="vi"` của trang. `hreflang="en"` mô tả **trang đích**, không đổi cách đọc chính liên kết.

Nếu nhãn là tiếng Anh:

~~~html
<a href="/en/start" hreflang="en" lang="en">Start learning</a>
~~~

Khi đó cả hai thuộc tính có thể cùng xuất hiện, nhưng phục vụ **hai vai trò độc lập**.

### 6.3. `navigator.language` không cho biết ngôn ngữ của trang

~~~js
console.log(navigator.language);
console.log(document.documentElement.lang);
~~~

Người dùng có thể đặt trình duyệt ưu tiên tiếng Anh, trong khi họ đang đọc một trang tiếng Việt. Khi đó:

~~~text
navigator.language       → có thể là "en-US"
document.documentElement.lang → "vi"
~~~

Không có gì mâu thuẫn: một giá trị là **thiết lập/ưu tiên phía người dùng**, giá trị kia là **khai báo ngôn ngữ của tài liệu hiện tại**.

Đừng thay `lang` của trang thành `navigator.language` chỉ để “khớp trình duyệt”, nếu nội dung thật chưa được dịch.

### 6.4. `Content-Language` HTTP không thay khai báo từng phần tử

Một máy chủ có thể gửi header dạng:

~~~http
Content-Language: vi
~~~

Đây là thông tin ở **mức phản hồi HTTP**, khác với:

~~~html
<html lang="vi">
  ...
  <blockquote lang="en">English quotation.</blockquote>
</html>
~~~

Tài liệu vẫn cần khai báo ngôn ngữ ở cấp phần tử để xử lý những **đoạn khác ngôn ngữ**. Trong ứng dụng HTML, nên dùng `lang` trực tiếp trên phần tử `html` và các đoạn cần thiết, thay vì trông đợi HTTP header tự sửa cây nội dung.

### 6.5. Hướng viết `dir` khác ngôn ngữ `lang`

Trang tiếng Việt hoặc tiếng Anh thường sử dụng hướng trái sang phải (*LTR*); tiếng Ả Rập và tiếng Hebrew thường viết phải sang trái (*RTL*). Nhưng `lang` **không tự thay thế** cơ chế khai báo hướng văn bản:

~~~html
<p>
  Lời chào bằng tiếng Ả Rập:
  <span lang="ar" dir="rtl">مرحبًا</span>.
</p>
~~~

- `lang="ar"`: nội dung là tiếng Ả Rập.
- `dir="rtl"`: hướng cơ sở của đoạn trong phần tử là phải sang trái.

Với một khối tiếng Ả Rập:

~~~html
<section lang="ar" dir="rtl">
  <h2>مرحبا</h2>
  <p>هذا نص عربي قصير.</p>
</section>
~~~

Nếu lồng số, mã hoặc tên tài khoản có hướng chưa rõ vào giao diện RTL, có thể cần cô lập hướng bằng `<bdi>` hoặc dùng `dir="auto"` theo ngữ cảnh. Đây là bài toán **bidi (bidirectional text)**, liên quan nhưng **không đồng nhất** với khai báo ngôn ngữ.

### 6.6. `translate="no"` không phải `lang`

~~~html
<p>
  Tên sản phẩm:
  <span translate="no">Learning Hub</span>.
</p>
~~~

`translate="no"` đưa ra gợi ý rằng nội dung không nên được dịch tự động trong những môi trường có tính năng dịch tôn trọng thuộc tính đó. Nó **không chỉ định ngôn ngữ**. Nếu một câu trọn vẹn là tiếng Anh, vẫn cần `lang="en"` khi phù hợp, độc lập với chính sách có/không dịch.

## 7. Trình đọc màn hình, phát âm và kiểm tra thực tế

### 7.1. Tại sao ngôn ngữ hỗ trợ phát âm?

Hãy so sánh hai phiên bản:

~~~html
<!-- Trang đã có lang="vi", nhưng câu tiếng Anh chưa có lang riêng. -->
<p>Thông báo: Thank you for your submission.</p>
~~~

~~~html
<p>
  Thông báo:
  <span lang="en">Thank you for your submission.</span>
</p>
~~~

Trình đọc màn hình có hỗ trợ đổi ngôn ngữ có cơ sở để chọn quy tắc phát âm tiếng Anh cho câu trong `span`. Nếu không khai báo, nó có thể tiếp tục dùng giọng tiếng Việt hoặc dùng cơ chế phát hiện riêng.

**Không khẳng định máy nào cũng phát âm đúng tuyệt đối.** Kết quả phụ thuộc:

- Trình đọc màn hình và phiên bản.
- Trình duyệt/hệ điều hành.
- Các giọng đọc đã cài.
- Cấu hình tự đổi ngôn ngữ.
- Nội dung thực tế, viết tắt, từ riêng và quy tắc phát âm.

Kiểm thử đúng là **nghe bằng thiết bị mục tiêu**, đồng thời xác minh DOM có khai báo rõ ràng.

### 7.2. Khi nào không cần cố gắng “sửa phát âm” bằng đánh dấu quá mức?

Một từ kỹ thuật như “HTML” hoặc “CSS” có thể được trình đọc màn hình phát âm theo chữ cái hoặc theo giọng cài sẵn. Đừng tự động bọc:

~~~html
<span lang="en">HTML</span>
~~~

ở **mọi lần xuất hiện** chỉ vì tên viết tắt có nguồn gốc tiếng Anh. Hãy cân nhắc ngữ cảnh, cách từ đó được dùng trong tiếng Việt, khả năng đọc hiểu và hỗ trợ công nghệ thực tế.

Một nguyên tắc có ích: đánh dấu **những đoạn/câu thật sự dùng một ngôn ngữ khác**, không đánh dấu theo nguồn gốc từ nguyên của từng ký tự.

### 7.3. WCAG 3.1.1 — Language of Page

Tiêu chí WCAG **3.1.1** (mức A) yêu cầu **ngôn ngữ tự nhiên mặc định của mỗi trang web có thể được xác định bằng chương trình**.

Với trang chủ yếu bằng tiếng Việt, cách đơn giản, ổn định:

~~~html
<html lang="vi">
~~~

**Không nên** để ngôn ngữ mặc định thiếu hoặc sai rồi kỳ vọng công nghệ hỗ trợ tự phát hiện chính xác.

### 7.4. WCAG 3.1.2 — Language of Parts

Tiêu chí WCAG **3.1.2** (mức AA) yêu cầu **ngôn ngữ tự nhiên của mỗi đoạn/cụm từ trong nội dung có thể được xác định bằng chương trình**, có ngoại lệ đối với:

- Tên riêng.
- Thuật ngữ kỹ thuật.
- Từ/cụm từ không xác định được ngôn ngữ.
- Từ/cụm từ đã trở thành một phần của ngôn ngữ đời thường bao quanh chúng.

Ví dụ câu tiếng Anh trọn vẹn trong trang tiếng Việt phù hợp để đánh dấu:

~~~html
<p>
  Hãy đọc câu:
  <span lang="en">Check your work before you submit it.</span>
</p>
~~~

Nhưng một từ “web” trong câu tiếng Việt thông thường **không nhất thiết** phải được bọc trong `span lang="en"`.

### 7.5. WCAG không bắt buộc tự dịch mọi trang

Khai báo `lang` đáp ứng bài toán **máy hiểu ngôn ngữ hiện có**. Muốn có một phiên bản tiếng Anh hoặc tiếng Nhật, bạn cần nội dung đã được biên soạn/dịch phù hợp và một cơ chế điều hướng. `lang` không biến tiếng Việt thành tiếng Anh.

## 8. CSS `:lang()` và cú pháp chọn theo ngôn ngữ

CSS có thể dựa vào thông tin ngôn ngữ để bổ sung cách trình bày. Nhưng **CSS không được là nơi duy nhất cung cấp ý nghĩa ngôn ngữ**.

### 8.1. Ví dụ `:lang(en)`

~~~html
<p>
  Câu mẫu:
  <span lang="en" class="cau-mau">
    Practice makes progress.
  </span>
</p>
~~~

~~~css
.cau-mau:lang(en) {
  font-style: italic;
}
~~~

`:lang(en)` khớp phần tử được xác định là dùng tiếng Anh theo quy tắc matching ngôn ngữ; trong các tình huống phù hợp, nó có thể bao gồm biến thể như `en-US`.

Đây là lớp **trình bày**; khai báo `lang="en"` trong HTML vẫn có ý nghĩa kể cả khi CSS lỗi.

### 8.2. `:lang(en)` khác `[lang="en"]`

~~~html
<section lang="en">
  <h2>English resources</h2>
  <p>Read the accessible instructions.</p>
</section>
~~~

~~~css
/* Có thể khớp các phần tử mang ngôn ngữ en do kế thừa. */
:lang(en) {
  /* Chỉ là ví dụ selector; không cần định dạng toàn trang. */
}

/* Chỉ khớp phần tử có thuộc tính lang ghi trực tiếp đúng "en". */
[lang="en"] {
  /* Không tự khớp h2 và p chỉ vì chúng kế thừa en. */
}
~~~

Điểm cốt lõi:

- `[lang="en"]` là **attribute selector** kiểm tra trực tiếp thuộc tính trên chính phần tử.
- `:lang(en)` là **pseudo-class nhận diện ngôn ngữ được xác định** cho phần tử, có thể dựa vào kế thừa và quy tắc matching tag.

Đừng dùng kết quả của `[lang]` để tự suy ra rằng mọi phần tử không có thuộc tính riêng đều **không có ngôn ngữ**.

### 8.3. Khi có ảnh hưởng về kiểu chữ

CSS có thể chọn font phù hợp hơn cho đoạn tiếng Nhật hoặc tiếng Ả Rập, nhưng đó là **tùy biến hiển thị**, không thay thế metadata:

~~~css
:lang(ja) {
  font-family: system-ui, sans-serif;
}
~~~

Ví dụ chỉ cho thấy cú pháp; việc lựa chọn font cụ thể tùy vào font có sẵn, nhu cầu ký tự và môi trường. Đừng hứa rằng một cấu hình `font-family` ngắn sẽ hiển thị đúng mọi chữ viết trong mọi thiết bị.

### 8.4. CSS gặp lỗi không làm mất ngôn ngữ HTML

Nếu stylesheet tải chậm hoặc bị chặn, phần tử:

~~~html
<span lang="en">Accessible web content</span>
~~~

vẫn có khai báo ngôn ngữ trong DOM. Đó là lý do thông tin cốt lõi cần nằm **trong HTML** thay vì phụ thuộc lớp CSS.

## 9. JavaScript: đọc và thay đổi `lang` có chủ đích

### 9.1. Đọc ngôn ngữ mặc định của trang

~~~js
console.log(document.documentElement.lang);
// Ví dụ: "vi".
~~~

Đây là thuộc tính DOM phản ánh giá trị `lang` **trên phần tử html**.

### 9.2. Đọc `element.lang` không luôn cho biết ngôn ngữ **đã kế thừa**

~~~html
<html lang="vi">
  <body>
    <p id="loi-chao">Xin chào!</p>
  </body>
</html>
~~~

~~~js
const p = document.getElementById("loi-chao");

console.log(p.lang);                          // "" nếu p không có lang riêng.
console.log(document.documentElement.lang); // "vi".
~~~

Mặc dù `p.lang` trả chuỗi rỗng khi phần tử không tự khai báo, đoạn văn **vẫn kế thừa ngôn ngữ từ `html`**.

**Không kết luận:** “`p.lang === ""` nghĩa là đoạn văn không có ngôn ngữ”. Thuộc tính DOM phản ánh **thuộc tính ghi trực tiếp**, còn ngôn ngữ được xác định của phần tử có thể đến từ tổ tiên.

Để kiểm tra **khớp ngôn ngữ được xác định** khi có hỗ trợ selector:

~~~js
console.log(p.matches(":lang(vi)")); // true trong ví dụ.
~~~

Khi cần nghiên cứu trường hợp phức tạp như Shadow DOM hoặc ngôn ngữ không xác định, hãy đọc đặc tả và kiểm thử thực tế, không viết một hàm tự suy đoán bằng cách tìm một `[lang]` bất kỳ rồi coi là chuẩn cho mọi cây DOM.

### 9.3. Đổi `lang` của một đoạn được tạo động

~~~html
<div id="thong-bao"></div>
~~~

~~~js
const container = document.getElementById("thong-bao");

const p = document.createElement("p");
p.lang = "en";
p.textContent = "Your work has been saved.";

container.append(p);
~~~

Trong trang tiếng Việt, đoạn mới được tạo sẽ có `lang="en"` ngay trên phần tử đó. Không cần đợi CSS hoặc máy chủ gọi lại để **biết ngôn ngữ** của đoạn đang được chèn.

### 9.4. Đổi cả ngôn ngữ trang: phải đổi **nội dung thật**

Không nên:

~~~js
// Sai ý định nếu toàn bộ văn bản trên trang vẫn là tiếng Việt.
document.documentElement.lang = "en";
~~~

rồi tuyên bố trang đã có phiên bản tiếng Anh.

Nếu ứng dụng nhiều ngôn ngữ có cơ chế đổi giao diện bằng JavaScript, cần đồng bộ:

1. Nội dung văn bản thực tế của heading, đoạn, nhãn, lỗi và nút.
2. Ngôn ngữ mặc định trên `<html lang="…">`.
3. Ngôn ngữ cục bộ của những đoạn không giống ngôn ngữ mặc định.
4. `document.title` và metadata phù hợp.
5. Cách định dạng ngày, số, tiền tệ, giờ và số đo theo locale.
6. Hướng văn bản `dir` khi đổi sang ngôn ngữ RTL.
7. Khả năng khôi phục focus và thông báo thay đổi cho người dùng.

Nếu ứng dụng điều hướng tới trang `/en/…` riêng, trang mới phải **tự khai báo `lang="en"`** trong HTML mà máy chủ trả về.

### 9.5. `lang` không tự định dạng ngày tháng hoặc tiền tệ

Ví dụ:

~~~html
<html lang="vi">
  ...
  <p>Học phí: 250000 VND.</p>
~~~

`lang="vi"` không tự đổi nội dung thành “250.000 ₫” hoặc chọn cách biểu diễn ngày. Các tác vụ địa phương hóa dữ liệu có API khác, chẳng hạn:

~~~js
const soTien = new Intl.NumberFormat("vi-VN", {
  style: "currency",
  currency: "VND"
}).format(250000);

console.log(soTien);
~~~

Kết quả biểu diễn cụ thể phụ thuộc vào môi trường và dữ liệu locale. Đây là **bước định dạng**, khác với việc khai báo ngôn ngữ cho nội dung HTML đang được đọc.

## 10. Trang nhiều ngôn ngữ: chọn ngôn ngữ đúng từ phía máy chủ

### 10.1. Các URL khác nhau có thể trả hai tài liệu khác nhau

Ví dụ website có:

~~~text
/vi/nhap-mon
/en/introduction
~~~

Trang thứ nhất:

~~~html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Nhập môn HTML</title></head>
  <body>
    <h1>Nhập môn HTML</h1>
    <a href="/en/introduction" hreflang="en">
      Đọc phiên bản tiếng Anh
    </a>
  </body>
</html>
~~~

Trang thứ hai:

~~~html
<!doctype html>
<html lang="en">
  <head><meta charset="utf-8"><title>Introduction to HTML</title></head>
  <body>
    <h1>Introduction to HTML</h1>
    <a href="/vi/nhap-mon" hreflang="vi">
      Read the Vietnamese version
    </a>
  </body>
</html>
~~~

Mỗi URL cần endpoint/thư mục trang tương ứng được triển khai thật. Việc viết `href="/en/introduction"` **không tạo ra bản dịch** nếu máy chủ không có tài nguyên đó.

### 10.2. Lựa chọn ngôn ngữ không nên dựa hoàn toàn vào suy đoán

Máy chủ có thể tham khảo header `Accept-Language` để chọn trang ban đầu, nhưng nên cân nhắc:

- Người dùng có thể thích ngôn ngữ khác với ngôn ngữ thiết bị/trình duyệt.
- Các thiết lập trình duyệt không luôn phản ánh khả năng đọc thực tế của người dùng.
- Không tự suy ra ngôn ngữ từ vị trí địa lý hoặc địa chỉ IP.
- Nên cung cấp **liên kết chọn ngôn ngữ rõ ràng** để người dùng tự đổi.
- Nếu URL thể hiện ngôn ngữ rõ (`/vi/`, `/en/`), phải tôn trọng lựa chọn đó thay vì tự chuyển hướng bất ngờ trong mọi lần truy cập.
- Máy chủ cần cấu hình cache, điều hướng, phiên bản nội dung và quyền truy cập nhất quán theo thiết kế.

### 10.3. Không tự thêm `lang="en"` cho toàn bộ menu chọn tiếng Anh

Ví dụ giao diện chọn ngôn ngữ:

~~~html
<nav aria-label="Chọn ngôn ngữ">
  <ul>
    <li>
      <a href="/vi/" hreflang="vi" lang="vi">Tiếng Việt</a>
    </li>
    <li>
      <a href="/en/" hreflang="en" lang="en">English</a>
    </li>
    <li>
      <a href="/fr/" hreflang="fr" lang="fr">Français</a>
    </li>
  </ul>
</nav>
~~~

Ở đây mỗi nhãn được **viết bằng chính ngôn ngữ mà nó biểu thị**, nên `lang` trên từng liên kết có ý nghĩa. `hreflang` mô tả trang đích. Tên vùng điều hướng **“Chọn ngôn ngữ”** là tiếng Việt, kế thừa `lang="vi"` của trang.

### 10.4. Không nhầm bản dịch giao diện với dữ liệu do người dùng tạo

Một ứng dụng có giao diện tiếng Việt vẫn có thể hiển thị nội dung do học viên gửi bằng tiếng Anh. Nếu dữ liệu có thông tin ngôn ngữ đáng tin, phần tử hiển thị nội dung đó có thể dùng `lang="en"`. Nếu không rõ, đừng tự động gắn bừa `lang="vi"` lên dữ liệu ngoại ngữ chỉ vì giao diện xung quanh tiếng Việt.

Khi xử lý dữ liệu đầu vào từ người dùng:

- Escape hoặc dùng `textContent` đúng ngữ cảnh.
- Xác minh mã ngôn ngữ theo quy tắc được hỗ trợ nếu nó đến từ dữ liệu bên ngoài.
- Tránh thêm markup không tin cậy vào trang.
- Không dùng `lang` như cơ chế lọc an toàn, xác thực người dùng hay cấp quyền.

## 11. Ví dụ hoàn chỉnh: trang học HTML có đoạn đa ngôn ngữ và liên kết chọn phiên bản

Ví dụ sau có thể lưu thành một tệp `.html` rồi mở trong trình duyệt. Các URL `/vi/…`, `/en/…`, `/fr/…` **chỉ minh họa**; để liên kết hoạt động phải triển khai tài nguyên đích.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Học cách khai báo ngôn ngữ của trang và đoạn văn HTML.">
    <title>Ngôn ngữ trong HTML</title>
    <style>
      body {
        max-width: 48rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
        font-family: system-ui, sans-serif;
      }
      nav ul {
        display: flex;
        flex-wrap: wrap;
        gap: 1.5rem;
        list-style: none;
        padding: 0;
      }
      blockquote {
        margin-inline: 1rem;
        border-inline-start: 3px solid currentColor;
        padding-inline-start: 1rem;
      }
      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 2px;
      }
      .vi-du:lang(en) {
        font-style: italic;
      }
    </style>
  </head>
  <body>
    <header>
      <p>Nền tảng học HTML</p>
      <nav aria-label="Chọn phiên bản ngôn ngữ">
        <ul>
          <li><a href="/vi/" hreflang="vi" lang="vi">Tiếng Việt</a></li>
          <li><a href="/en/" hreflang="en" lang="en">English</a></li>
          <li><a href="/fr/" hreflang="fr" lang="fr">Français</a></li>
        </ul>
      </nav>
    </header>

    <main>
      <h1>Khai báo ngôn ngữ trong HTML</h1>
      <p>
        Toàn trang dùng tiếng Việt, vì phần tử gốc
        khai báo <code>lang="vi"</code>.
      </p>

      <section aria-labelledby="cau-mau-heading">
        <h2 id="cau-mau-heading">Câu mẫu bằng ngôn ngữ khác</h2>
        <p>
          Câu tiếng Anh:
          <span class="vi-du" lang="en">
            Read the instructions carefully.
          </span>
        </p>
        <p>
          Lời chào tiếng Nhật:
          <span lang="ja">こんにちは</span>.
        </p>
        <p>
          Lời chào tiếng Ả Rập:
          <span lang="ar" dir="rtl">مرحبًا</span>.
        </p>
      </section>

      <section aria-labelledby="trich-dan-heading">
        <h2 id="trich-dan-heading">Trích dẫn và giải thích</h2>
        <figure>
          <blockquote lang="en">
            <p>Make your content understandable.</p>
          </blockquote>
          <figcaption>
            Một câu minh họa bằng tiếng Anh.
          </figcaption>
        </figure>
        <p>
          Trong phần tiếng Việt, thuật ngữ
          <span lang="en">accessibility</span>
          đề cập đến khả năng tiếp cận.
        </p>
      </section>

      <section aria-labelledby="thuc-hanh-heading">
        <h2 id="thuc-hanh-heading">Thực hành chọn ngôn ngữ</h2>
        <p>
          Nếu muốn đọc một tài liệu bằng tiếng Anh,
          hãy mở liên kết bên dưới:
        </p>
        <p>
          <a href="/en/html-basics" hreflang="en">
            Đọc bản hướng dẫn HTML bằng tiếng Anh
          </a>
        </p>
        <p>
          Liên kết chỉ dẫn tới trang đích;
          nó không tự dịch nội dung của trang hiện tại.
        </p>
      </section>
    </main>

    <footer>
      <p>
        Tài liệu được viết chủ yếu bằng tiếng Việt
        và có một số câu ngoại ngữ để minh họa.
      </p>
    </footer>
  </body>
</html>
~~~

### 11.1. Vì sao đặt `lang="vi"` trên `html`?

Heading, phần giải thích, tên vùng điều hướng, chú thích và footer đều là tiếng Việt. Nếu không khai báo riêng, chúng kế thừa ngôn ngữ từ root.

### 11.2. Vì sao dùng `span` cho câu ngắn?

Câu tiếng Anh, tiếng Nhật và tiếng Ả Rập nằm **bên trong đoạn văn tiếng Việt**. `span` cho phép đánh dấu đúng phạm vi mà không tự ngắt dòng hoặc thay đổi ngữ nghĩa của đoạn.

### 11.3. Vì sao dùng `blockquote lang="en"`?

Toàn bộ phần trích dẫn là câu tiếng Anh nên gắn `lang` lên chính phần tử chứa văn bản trích dẫn. `figcaption` bằng tiếng Việt nằm **ngoài** `blockquote` và không bị khai báo tiếng Anh chi phối.

### 11.4. Vì sao kết hợp `lang="ar"` và `dir="rtl"`?

Ngôn ngữ và hướng chữ viết là hai mối quan tâm khác nhau. Khai báo cả hai giúp đoạn ví dụ rõ ý định; nếu ứng dụng có dữ liệu bidi phức tạp, cần kiểm thử việc hiển thị dấu câu, số và chuỗi lồng nhau.

### 11.5. Vì sao liên kết dùng `hreflang`?

Liên kết “Đọc bản hướng dẫn HTML bằng tiếng Anh” **có nhãn tiếng Việt**, nhưng trang đích được dự kiến là tiếng Anh. `hreflang="en"` diễn tả ngôn ngữ của **tài nguyên liên kết**, khác `lang` của đoạn hiện tại.

### 11.6. Nếu CSS không tải

Các tiêu đề, đoạn, liên kết và khai báo ngôn ngữ vẫn có mặt trong HTML. Mất style chữ nghiêng hoặc bố cục nav **không xóa thông tin ngôn ngữ** của các phần tử.

### 11.7. Nếu JavaScript không tải

Trang không cần script để sinh ra nội dung thiết yếu, phân biệt ngoại ngữ hoặc tạo liên kết. Người dùng vẫn đọc được và điều hướng tới các URL có tồn tại trên máy chủ.

### 11.8. Nếu không có trang tiếng Anh ở đích

Đây là thiếu sót của **triển khai website**, không phải lỗi `lang`. Một trang có `hreflang="en"` không tự tạo bản dịch; hệ thống cần cung cấp URL thật, trả phản hồi rõ khi không có nội dung và tránh vòng lặp chuyển hướng.

## 12. Chọn phạm vi `lang` vừa đủ: câu, đoạn, nhóm đoạn và nội dung lồng nhau

Không có quy tắc rằng mọi câu ngoại ngữ đều phải được bọc bằng `span`. Quan trọng là **phần tử được khai báo bao đúng văn bản**, không bao cả nội dung thuộc ngôn ngữ khác.

### 12.1. Một bảng so sánh phạm vi khai báo

| Nội dung cần khai báo | Phần tử phù hợp | Vì sao |
| --- | --- | --- |
| Câu tiếng Anh nằm giữa một câu tiếng Việt | `<span lang="en">…</span>` | Chỉ đổi ngôn ngữ của cụm trong dòng. |
| Một đoạn tiếng Pháp độc lập | `<p lang="fr">…</p>` | Cả đoạn chung một ngôn ngữ. |
| Nhiều đoạn tiếng Nhật liên tiếp | `<section lang="ja">…</section>` khi có chủ đề/nhóm phù hợp | Con cháu được kế thừa, không lặp thuộc tính. |
| Một lời trích dẫn dài bằng tiếng Anh | `<blockquote lang="en">…</blockquote>` | Kết hợp ý nghĩa trích dẫn và ngôn ngữ. |
| Nhãn nút bằng tiếng Anh trong trang Việt | `<button lang="en">Continue</button>` | Tên truy cập của nút thuộc ngôn ngữ khác. |
| Một nhãn liên kết tiếng Việt trỏ tới tài liệu tiếng Anh | `<a hreflang="en">Đọc bản tiếng Anh</a>` | Nhãn vẫn tiếng Việt; `hreflang` là thông tin trang đích. |
| Một chuỗi code HTML, không phải câu văn tự nhiên | `<code>…</code>` | Không cần tự đánh dấu là tiếng Anh chỉ vì mã có tên thẻ tiếng Anh. |

### 12.2. Phân biệt câu mẫu ngoại ngữ và câu giới thiệu bằng tiếng Việt

~~~html
<p>
  Trong tiếng Anh, câu
  <span lang="en">The form is ready.</span>
  có nghĩa là biểu mẫu đã sẵn sàng.
</p>
~~~

Không nên đặt `lang="en"` trên **toàn bộ** `p`, vì phần mở đầu và phần giải nghĩa là tiếng Việt.

Ví dụ sai ý định:

~~~html
<!-- Cả đoạn được khai báo tiếng Anh, nhưng phần lớn là tiếng Việt. -->
<p lang="en">
  Trong tiếng Anh, câu The form is ready.
  có nghĩa là biểu mẫu đã sẵn sàng.
</p>
~~~

Nếu người dùng trình đọc màn hình đang ở chế độ có thể đổi giọng, đoạn bị khai báo quá rộng có thể khiến phần tiếng Việt bị phát âm theo tiếng Anh.

### 12.3. Câu tiếng Việt trong một phần hướng dẫn tiếng Anh

~~~html
<section lang="en">
  <h2>Language practice</h2>
  <p>
    Say <span lang="vi">Cảm ơn</span>
    when you want to express thanks in Vietnamese.
  </p>
</section>
~~~

Đây không phải trường hợp hiếm; nội dung dạy ngôn ngữ hoặc tài liệu kỹ thuật song ngữ thường cần nhiều lớp `lang`.

### 12.4. Nội dung là danh sách các câu ngoại ngữ

~~~html
<section aria-labelledby="cau-chao-heading">
  <h2 id="cau-chao-heading">Lời chào trong một số ngôn ngữ</h2>
  <ul>
    <li><span lang="vi">Xin chào</span> — tiếng Việt.</li>
    <li><span lang="en">Hello</span> — tiếng Anh.</li>
    <li><span lang="fr">Bonjour</span> — tiếng Pháp.</li>
    <li><span lang="ja">こんにちは</span> — tiếng Nhật.</li>
  </ul>
</section>
~~~

Mỗi mục có câu ngoại ngữ được đặt trong một `span` riêng, còn phần mô tả sau dấu gạch ngang là **tiếng Việt**. Không cần đặt `lang` ngoại ngữ lên toàn bộ `li` khi nó còn chứa chú thích tiếng Việt.

### 12.5. Ngôn ngữ của một phần tử trống không có tác dụng cho văn bản ở ngoài

~~~html
<!-- Không đúng: span không chứa chữ cần khai báo. -->
<p><span lang="en"></span>Hello, everyone!</p>
~~~

Đúng:

~~~html
<p><span lang="en">Hello, everyone!</span></p>
~~~

Kiểm thử kiểu lỗi này bằng DevTools rất hữu ích: mở cây DOM và xác nhận **text node nằm bên trong element có `lang`**.

### 12.6. Lưu ý khi dùng thẻ `<q>`

~~~html
<p>
  Người hướng dẫn nói
  <q lang="en">Learn by doing.</q>
  để khuyến khích thực hành.
</p>
~~~

`<q>` phù hợp với **trích dẫn ngắn nằm trong dòng**. Một số trình duyệt/CSS có thể hiển thị dấu ngoặc kép theo ngữ cảnh ngôn ngữ. Đừng dùng `<q>` chỉ để gắn `lang` nếu văn bản không phải một lời trích dẫn; khi đó `span` thường phù hợp hơn.

## 13. Nội dung trong thuộc tính HTML: không thể bọc mọi chuỗi bằng `span`

Khi tài liệu có thuộc tính chứa văn bản, cần nhớ cấu trúc HTML của thuộc tính khác nội dung nằm giữa thẻ mở/đóng.

### 13.1. `title` và `alt` là giá trị thuộc tính, không phải markup lồng

Bạn không thể làm:

~~~html
<!-- Sai ý tưởng: span ở trong chuỗi alt không được parse thành một element. -->
<img src="/images/chart.svg"
     alt="<span lang='en'>Revenue chart</span>">
~~~

Trình duyệt coi giá trị `alt` là **văn bản thay thế**; chuỗi dấu ngoặc nhọn trong thuộc tính không biến thành phần tử `span`.

Nếu toàn bộ văn bản thay thế là tiếng Anh, có thể gắn `lang="en"` lên ảnh như một lựa chọn phù hợp với ngữ cảnh:

~~~html
<img
  src="/images/chart.svg"
  lang="en"
  alt="Revenue chart for the first quarter">
~~~

Nếu mục đích là trang tiếng Việt, một `alt` tiếng Việt đúng nội dung thường sẽ dễ hiểu hơn:

~~~html
<img
  src="/images/chart.svg"
  alt="Biểu đồ doanh thu trong quý đầu tiên">
~~~

### 13.2. Văn bản `placeholder` cũng cần nhất quán

~~~html
<label for="ho-ten">Họ và tên</label>
<input
  id="ho-ten"
  name="hoTen"
  type="text"
  placeholder="Ví dụ: Nguyễn An"
  autocomplete="name">
~~~

Đặt toàn bộ `lang` của ô nhập thành tiếng Anh chỉ vì bạn viết placeholder “Enter your name” trong trang tiếng Việt sẽ tạo sự không nhất quán. Nên **dịch placeholder** phù hợp với giao diện và giữ nhãn thật. Placeholder không thay nhãn.

Nếu một điều khiển ở khu vực tiếng Anh, hãy bao cả vùng giao diện bằng `lang="en"` hoặc khai báo trên phần tử phù hợp. Việc khai báo này không tự xác minh người dùng sẽ nhập đúng ngôn ngữ được mong đợi.

### 13.3. `<title>` không chứa phần tử `<span>`

~~~html
<head>
  <title>Học HTML và ngôn ngữ</title>
</head>
~~~

Nội dung `<title>` là văn bản, không phải nơi để lồng markup tùy ý. Khi trang chính là tiếng Việt, hãy viết tiêu đề bằng tiếng Việt dễ hiểu và đặt `lang="vi"` ở root.

Nếu giao diện đổi hoàn toàn sang tiếng Anh, cập nhật nội dung tiêu đề thực sự trong phiên bản tiếng Anh; không chỉ đổi `document.documentElement.lang` mà để nguyên tiêu đề và phần lớn nội dung tiếng Việt.

### 13.4. Ngôn ngữ của tên riêng trong thuộc tính

Không phải tên người hoặc nhãn thương hiệu nào cũng có một “ngôn ngữ đúng duy nhất” cho mọi trường hợp. Chọn văn bản có thể hiểu trong ngôn ngữ ngữ cảnh; đừng tự động ghi `lang="en"` lên toàn bộ điều khiển vì một tên riêng bằng chữ Latin.

## 14. Trang có ngôn ngữ viết từ phải sang trái: `lang` và `dir` cùng tồn tại

Khi nội dung là tiếng Ả Rập hoặc Hebrew, việc **đọc đúng ngôn ngữ** và **bố trí đúng hướng văn bản** là hai yêu cầu riêng.

### 14.1. Một vùng RTL trong trang tiếng Việt

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ví dụ về hướng chữ viết</title>
  </head>
  <body>
    <h1>Đọc câu đa ngôn ngữ</h1>

    <p>Ví dụ tiếng Ả Rập:</p>
    <blockquote lang="ar" dir="rtl">
      <p>هذا مثال على نص باللغة العربية.</p>
    </blockquote>

    <p>Phần giải thích này vẫn là tiếng Việt.</p>
  </body>
</html>
~~~

`blockquote` mang `lang="ar"` để khai báo ngôn ngữ và `dir="rtl"` để chỉ định hướng cơ sở. Phần giải thích ở ngoài tiếp tục kế thừa tiếng Việt.

### 14.2. Dữ liệu tên người dùng có hướng không biết trước

Trong một giao diện RTL, một tên người dùng có thể là tiếng Anh hoặc tiếng Ả Rập. Khi phải **cô lập hướng của một đoạn dữ liệu động**, HTML có phần tử `<bdi>`:

~~~html
<p lang="ar" dir="rtl">
  اسم المستخدم:
  <bdi>Alex-2048</bdi>
</p>
~~~

`bdi` giúp cách ly hướng của chuỗi khỏi văn bản xung quanh; nó **không tự xác định hay khai báo ngôn ngữ BCP 47** của nội dung. Nếu biết ngôn ngữ của tên người dùng và thực sự có ý nghĩa, vẫn có thể đặt `lang` trên một phần tử phù hợp.

### 14.3. Đừng dùng CSS `direction` để giả vờ `lang` đúng

~~~css
.tieng-ar {
  direction: rtl;
}
~~~

CSS này có thể thay hướng trình bày, nhưng không xác định ngôn ngữ cho công nghệ hỗ trợ như `lang="ar"`. Ưu tiên khai báo ngữ nghĩa và hướng trong HTML khi nội dung yêu cầu, rồi dùng CSS cho bố cục.

### 14.4. Không tự giả định mọi ngôn ngữ viết RTL

Phần lớn nội dung tiếng Việt, tiếng Anh, tiếng Pháp dùng LTR. Một số ngôn ngữ có nhiều hệ chữ hoặc cách dùng khác nhau. Khi xử lý quốc tế hóa thực tế, nên dựa trên quy ước của **bản dịch và văn bản cụ thể**, không dựa trên tên quốc gia hay địa chỉ IP.

## 15. Progressive enhancement: khai báo đúng ngôn ngữ ngay trong HTML gốc

Trong một website đáng tin cậy, văn bản và metadata quan trọng không nên chỉ xuất hiện khi một bundle JavaScript chạy thành công.

### 15.1. Khi CSS tải chậm hoặc bị chặn

Nếu HTML ban đầu:

~~~html
<html lang="vi">
  ...
  <p>
    Câu tiếng Anh:
    <span lang="en">This page works without CSS.</span>
  </p>
~~~

thì ngôn ngữ của tài liệu và đoạn ngoại ngữ **đã xác định** trước cả khi CSS tạo font, màu hoặc kiểu chữ. Người dùng vẫn có thể đọc nội dung theo trình tự DOM.

Không dựa vào một class CSS kiểu `.english` **duy nhất** để truyền ngôn ngữ:

~~~html
<!-- Class chỉ là tên do tác giả đặt, không phải metadata ngôn ngữ chuẩn. -->
<span class="english">This is a sentence.</span>
~~~

Cách đúng là dùng `lang="en"`; có thể giữ class cho mục đích trình bày riêng nếu thật sự cần.

### 15.2. Khi JavaScript chưa tải hoặc lỗi

Ví dụ không tốt:

~~~html
<html>
  <body>
    <div id="app"></div>
    <script src="/assets/language-app.js"></script>
  </body>
</html>
~~~

Nếu script thất bại:

- Không có `lang` mặc định.
- Nội dung chính có thể hoàn toàn trống.
- Không có liên kết chuyển ngôn ngữ nền tảng.

Hướng tốt hơn:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Tài liệu HTML</title>
  </head>
  <body>
    <main>
      <h1>Hướng dẫn HTML</h1>
      <p>Nội dung cơ bản có sẵn ngay từ máy chủ.</p>
      <a href="/en/guide" hreflang="en">
        Đọc phiên bản tiếng Anh
      </a>
    </main>
  </body>
</html>
~~~

JavaScript có thể tăng cường bộ chọn ngôn ngữ, nhưng **người dùng không cần script để nhận biết nội dung đang đọc bằng tiếng gì**.

### 15.3. Khi người dùng chọn một phiên bản khác

Thiết kế URL thật và cung cấp HTML tương ứng thường là một cách chịu lỗi tốt. Nếu ứng dụng dùng router phía client:

1. Đổi ngôn ngữ của nội dung thật.
2. Cập nhật `document.documentElement.lang`.
3. Cập nhật `document.title`, liên kết điều hướng và thông báo lỗi.
4. Sửa các `lang` cục bộ nếu có thay đổi.
5. Xử lý `dir` khi cần.
6. Khôi phục focus/ngữ cảnh điều hướng một cách hợp lý.
7. Đảm bảo URL có thể tải lại trực tiếp từ máy chủ mà không bị trang trống.

**Không** đổi thuộc tính `lang` để báo rằng người dùng đã chọn tiếng Anh **trước khi nội dung thực sự chuyển sang tiếng Anh**, vì điều đó khiến metadata và thực tế mâu thuẫn.

### 15.4. Khi bản dịch thiếu hoặc mạng không hoạt động

Một liên kết `/en/guide` có thể không tải được vì mạng lỗi, URL không tồn tại hoặc nội dung chưa được dịch. Giao diện nên cung cấp phản hồi rõ:

- “Không thể mở phiên bản tiếng Anh lúc này.”
- “Bạn có thể tiếp tục đọc bản tiếng Việt.”
- “Thử lại” khi mạng sẵn sàng.

Không hiển thị “Đã chuyển sang tiếng Anh” chỉ vì người dùng vừa nhấn liên kết. Việc chuyển thành công phải được phản ánh bởi **nội dung thực tế được tải và hiển thị**.

### 15.5. Ngôn ngữ trong thông báo lỗi

Trên một trang tiếng Việt, thông báo như “Dữ liệu gửi chưa hợp lệ” nên viết bằng tiếng Việt; nếu sản phẩm hiển thị nguyên văn thông báo kỹ thuật tiếng Anh, nó có thể cần `lang="en"` ở phạm vi đoạn đó, nhưng thiết kế tốt hơn là cung cấp **thông báo lỗi đã địa phương hóa**, dễ sửa, không chỉ một thông điệp kỹ thuật khó hiểu.

## 16. Những lỗi thường gặp và cách sửa

### Lỗi A — Quên `lang` ở phần tử `<html>`

~~~html
<!-- Thiếu metadata ngôn ngữ mặc định. -->
<html>
  <head><title>Bài học HTML</title></head>
  <body><h1>Học HTML</h1></body>
</html>
~~~

Sửa:

~~~html
<html lang="vi">
~~~

### Lỗi B — Dùng `lang="vn"` cho tiếng Việt

~~~html
<!-- Sai ý định: vn không phải mã ngôn ngữ tiếng Việt. -->
<html lang="vn">
~~~

Sửa:

~~~html
<html lang="vi">
~~~

### Lỗi C — Dùng `lang="en"` trên cả đoạn tiếng Việt có một câu tiếng Anh

~~~html
<p lang="en">
  Hãy đọc câu Thank you for your feedback.
  rồi tiếp tục bài học.
</p>
~~~

Sửa:

~~~html
<p>
  Hãy đọc câu
  <span lang="en">Thank you for your feedback.</span>
  rồi tiếp tục bài học.
</p>
~~~

### Lỗi D — Đặt `lang` trên `span` rỗng

~~~html
<!-- Sai: phần tiếng Anh nằm ngoài span. -->
<p><span lang="en"></span>Read the instructions.</p>
~~~

Sửa:

~~~html
<p><span lang="en">Read the instructions.</span></p>
~~~

### Lỗi E — Nhầm `lang` với UTF-8

~~~html
<html lang="vi">
  <head>
    <!-- Không có nghĩa trang đã được giải mã UTF-8 chính xác. -->
  </head>
</html>
~~~

Sửa bằng cách cung cấp thông tin mã hóa chính xác trong tài liệu và cấu hình HTTP:

~~~html
<head>
  <meta charset="utf-8">
</head>
~~~

Và lưu tệp bằng UTF-8 thực sự. `lang` có ý nghĩa **ngôn ngữ**, không phải encoding.

### Lỗi F — Dùng `hreflang` thay `lang`

~~~html
<!-- hreflang không chỉ định ngôn ngữ văn bản của span. -->
<span hreflang="en">Read more</span>
~~~

Sửa:

~~~html
<span lang="en">Read more</span>
~~~

`hreflang` thích hợp trên một số phần tử liên kết, khi mô tả ngôn ngữ tài nguyên đích.

### Lỗi G — Gắn `lang="en"` lên nhãn tiếng Việt của liên kết

~~~html
<!-- Sai ý định: nhãn vẫn là tiếng Việt. -->
<a href="/en/" lang="en">Đọc bản tiếng Anh</a>
~~~

Sửa:

~~~html
<a href="/en/" hreflang="en">Đọc bản tiếng Anh</a>
~~~

Nếu chính nhãn là tiếng Anh, có thể dùng cả hai thuộc tính đúng mục đích.

### Lỗi H — Tự động lấy `navigator.language` để ghi đè `lang` trang

~~~js
// Sai nếu trang chưa có bản dịch tương ứng.
document.documentElement.lang = navigator.language;
~~~

Sửa: `lang` phải thể hiện **nội dung thật** đang được hiển thị. Dùng `navigator.language` hoặc `Accept-Language` như thông tin gợi ý lựa chọn phiên bản khi thích hợp, không như bộ xác định ngôn ngữ của văn bản chưa dịch.

### Lỗi I — Gắn `lang="en"` cho mọi từ kỹ thuật

~~~html
<p>
  Học <span lang="en">HTML</span>,
  dùng <span lang="en">web</span> và gửi
  <span lang="en">email</span>.
</p>
~~~

Đoạn này thường không cần đánh dấu ngoại ngữ từng từ theo nguồn gốc. Hãy xác định **câu hoặc đoạn thật sự bằng ngôn ngữ khác**, đồng thời tôn trọng các ngoại lệ WCAG về thuật ngữ, tên riêng và từ đã nhập vào ngôn ngữ xung quanh.

### Lỗi J — Đổi `lang` nhưng không đổi nội dung

~~~js
document.documentElement.lang = "ja";
// Nhưng giao diện vẫn toàn tiếng Việt.
~~~

Metadata không còn phản ánh thực tế. Khi có bản dịch tiếng Nhật, cần hiển thị nội dung tiếng Nhật tương ứng rồi đồng bộ `lang`/`dir` theo thiết kế.

### Lỗi K — Chỉ khai báo hướng RTL mà bỏ ngôn ngữ

~~~html
<p dir="rtl">مرحبًا</p>
~~~

Nếu đây là một câu tiếng Ả Rập nằm trong trang tiếng Việt, cân nhắc:

~~~html
<p lang="ar" dir="rtl">مرحبًا</p>
~~~

`dir` mô tả hướng; `lang` mô tả ngôn ngữ.

### Lỗi L — Dùng `lang=""` để “kế thừa”

~~~html
<section lang="en">
  <p lang="">English text.</p>
</section>
~~~

Nếu muốn thừa hưởng tiếng Anh, hãy bỏ thuộc tính rỗng:

~~~html
<section lang="en">
  <p>English text.</p>
</section>
~~~

### Lỗi M — Nghĩ CSS class đủ thay metadata

~~~html
<p class="english">Hello, learners.</p>
~~~

Class `english` chỉ là tên do tác giả đặt. Sửa:

~~~html
<p lang="en" class="english">Hello, learners.</p>
~~~

Giữ class chỉ khi cần kiểu trình bày.

### Lỗi N — Trang dịch nhưng metadata ngôn ngữ vẫn là tiếng Việt

~~~html
<!-- Trên một URL thật sự phục vụ nội dung tiếng Anh. -->
<html lang="vi">
  <body>
    <h1>Introduction to HTML</h1>
  </body>
</html>
~~~

Sửa ngôn ngữ mặc định cho phiên bản đó thành `lang="en"`; đồng thời đảm bảo title, nhãn, hướng dẫn, lỗi và nội dung còn lại được địa phương hóa phù hợp.

### Lỗi O — Cho rằng gắn `lang` là đủ làm website đa ngôn ngữ

~~~html
<html lang="fr">
  <body>
    <h1>Học HTML</h1>
  </body>
</html>
~~~

Không có bản dịch tiếng Pháp ở đây. Cần chuẩn bị nội dung đúng ngôn ngữ, điều hướng, định dạng địa phương và triển khai máy chủ nếu website có nhiều phiên bản.

## 17. Ma trận kiểm thử ngôn ngữ và khả năng tiếp cận

| Mã | Điều kiện/thao tác | Kết quả mong đợi |
| --- | --- | --- |
| LNG-01 | Trang tiếng Việt có `<html lang="vi">` | Ngôn ngữ mặc định xác định là tiếng Việt. |
| LNG-02 | Trang tiếng Anh có `<html lang="en">` | Ngôn ngữ mặc định xác định là tiếng Anh. |
| LNG-03 | Trang Việt không có `lang` root | Cần bổ sung metadata; không dựa vào tự phát hiện. |
| LNG-04 | Dùng `lang="vn"` | Phát hiện nhầm mã vùng/quốc gia với mã ngôn ngữ. |
| LNG-05 | Một câu Anh trong `span lang="en"` | Câu có ngôn ngữ riêng, phần Việt bao quanh không bị ghi đè. |
| LNG-06 | `section lang="en"` chứa heading/p | Các phần tử con kế thừa tiếng Anh khi không có khai báo riêng. |
| LNG-07 | `section lang="en"` chứa `span lang="vi"` | Phần tiếng Việt cục bộ được ghi đè đúng phạm vi. |
| LNG-08 | `span lang="en"` rỗng nằm trước câu Anh | Ngôn ngữ câu ngoài span không được sửa; cần bao đúng text. |
| LNG-09 | `p.lang` không có khai báo riêng | Getter có thể trả chuỗi rỗng dù phần tử kế thừa ngôn ngữ. |
| LNG-10 | `p.matches(":lang(vi)")` trên trang Việt | Có thể khớp khi ngôn ngữ được xác định của p là vi. |
| LNG-11 | `:lang(en)` so với `[lang="en"]` | Nhận biết khác biệt giữa ngôn ngữ kế thừa và thuộc tính trực tiếp. |
| LNG-12 | Liên kết có nhãn Việt + `hreflang="en"` | Nhãn là tiếng Việt, trang đích được gợi ý tiếng Anh. |
| LNG-13 | Liên kết tiếng Anh có `lang="en" hreflang="en"` | Có cả ngôn ngữ nhãn và đích, dùng đúng vai trò. |
| LNG-14 | Đoạn Ả Rập với `lang="ar" dir="rtl"` | Định nghĩa cả ngôn ngữ và hướng trình bày. |
| LNG-15 | Nội dung hai chiều với tên tài khoản khác hướng | Cần kiểm tra `bdi`, `dir` và dấu câu thực tế. |
| LNG-16 | Trang lưu UTF-8 nhưng thiếu `lang` | Chữ có thể hiện đúng, metadata ngôn ngữ vẫn thiếu. |
| LNG-17 | Trang có `lang="vi"` nhưng byte mã hóa lỗi | Metadata ngôn ngữ không tự sửa lỗi chữ hiển thị. |
| LNG-18 | `navigator.language` khác `html.lang` | Không có mâu thuẫn; hai giá trị mô tả hai đối tượng khác. |
| LNG-19 | CSS tải lỗi | Nội dung và metadata `lang` vẫn có từ HTML. |
| LNG-20 | JavaScript tải lỗi | Trang nền tảng vẫn có ngôn ngữ, nội dung và liên kết thật. |
| LNG-21 | Đổi ngôn ngữ SPA | Nội dung, root `lang`, title, nhãn và thông báo được cập nhật nhất quán. |
| LNG-22 | Người dùng chọn ngôn ngữ nhưng URL không tồn tại | Giao diện không báo đã chuyển thành công; có lỗi/fallback rõ. |
| LNG-23 | Trình đọc màn hình gặp đoạn tiếng Anh | Kiểm tra khả năng phát âm/chuyển giọng theo hỗ trợ thực tế, không chỉ suy đoán. |
| LNG-24 | Tên thương hiệu hoặc từ vay mượn trong câu Việt | Không nhất thiết phải bọc `lang="en"` từng từ. |
| LNG-25 | `lang=""` trên đoạn trong section tiếng Anh | Xác định ngôn ngữ là không rõ, không coi là kế thừa tiếng Anh. |
| LNG-26 | Một `img` có `alt` tiếng Anh trong vùng Việt | Cân nhắc ngôn ngữ `alt` và mô tả bằng tiếng Việt khi phù hợp. |

### 17.1. Kiểm thử bằng trình duyệt, không cần công cụ phức tạp

1. Mở một trang HTML có `lang="vi"` ở root.
2. Kiểm tra nguyên bản mã HTML và DOM đã parse trong DevTools **Elements**.
3. Tìm câu tiếng Anh và xác minh phần tử `span` **bao đúng text node**.
4. Kiểm tra một `section lang="en"` và các phần tử con kế thừa.
5. Tại Console, thử `document.documentElement.lang`.
6. Thử `element.lang` và `element.matches(":lang(en)")` để nhận biết khác biệt trực tiếp/kế thừa.
7. Tắt stylesheet hoặc chặn CSS, xác nhận nội dung vẫn đọc đúng.
8. Chặn JavaScript hoặc dùng chế độ không script, xác nhận nội dung vẫn có mặt.
9. Với liên kết chọn ngôn ngữ, kiểm tra đích HTTP thật và nội dung phiên bản đích.
10. Nếu có đoạn RTL, kiểm tra dấu câu, dấu ngoặc và chuỗi trộn chữ Latin–Ả Rập trên màn hình hẹp.

### 17.2. Kiểm thử với trình đọc màn hình

Khi có môi trường phù hợp:

- Windows: NVDA kết hợp Firefox hoặc Chrome/Edge.
- macOS/iOS: VoiceOver với Safari.
- Android: TalkBack trên trình duyệt được hỗ trợ.

Thử:

1. Đọc nội dung trang tiếng Việt ở chế độ duyệt liên tục.
2. Đọc câu tiếng Anh trong `span lang="en"`, quan sát phát âm và khả năng chuyển giọng.
3. Đọc câu tiếng Nhật hoặc tiếng Ả Rập khi thiết bị có các giọng tương ứng.
4. Đọc một menu chọn ngôn ngữ có nhãn `English` và `Français`.
5. Thử nội dung kế thừa từ `section lang="en"`.
6. So sánh với phiên bản cố tình thiếu `lang` trên đoạn tiếng Anh trong môi trường thử nghiệm.

Nếu không nghe thấy khác biệt, đừng ngay lập tức kết luận HTML sai: kiểm tra thiết lập **tự đổi ngôn ngữ**, giọng đọc đã cài và khả năng của bộ công cụ. Đồng thời, một đoạn được phát âm nghe “ổn” **không chứng minh markup đã đúng**; vẫn cần kiểm tra DOM.

### 17.3. Kiểm tra tự động không thay thế kiểm tra con người

Một công cụ có thể kiểm tra trang có `<html lang>` và mã lang có cấu trúc hợp lệ, nhưng khó đảm bảo **nội dung của mỗi câu ngoại ngữ đã được đánh dấu đúng phạm vi**. Cần người hiểu ngôn ngữ hoặc kiểm thử nội dung để phân biệt tên riêng, thuật ngữ, câu ngoại ngữ và bản dịch.

**Ví dụ:** công cụ không dễ biết chuỗi “Read the instructions carefully.” là tiếng Anh nếu nó được sinh động từ API sau khi trang tải. Người viết vẫn cần thiết kế metadata phù hợp khi tạo DOM.

## 18. Bài tập thực hành

### Bài A — Khai báo ngôn ngữ cho trang tiếng Việt

Trang dưới đây thiếu hai khai báo nền tảng:

~~~html
<!doctype html>
<html>
  <head>
    <title>Giới thiệu HTML</title>
  </head>
  <body>
    <h1>Giới thiệu HTML</h1>
    <p>HTML mô tả cấu trúc và ý nghĩa nội dung.</p>
  </body>
</html>
~~~

Hãy:

1. Thêm ngôn ngữ mặc định đúng.
2. Thêm khai báo mã hóa ký tự phù hợp khi tệp được lưu bằng UTF-8.
3. Giải thích hai khai báo đó giải quyết hai vấn đề khác nhau.
4. Cho biết có cần gắn `lang="vi"` riêng trên `h1` và `p` không.

### Bài B — Một câu tiếng Anh trong đoạn tiếng Việt

Cho:

~~~html
<p>
  Bài học yêu cầu đọc câu: Check your work before submitting.
  Sau đó, hãy kiểm tra mã HTML của bạn.
</p>
~~~

Hãy chỉ khai báo `lang="en"` cho **câu tiếng Anh** bằng phần tử phù hợp, giữ phần giải thích tiếng Việt ở ngôn ngữ của tài liệu.

### Bài C — Kế thừa và ghi đè

Cho:

~~~html
<section lang="en">
  <h2>Useful expressions</h2>
  <p>
    The phrase Xin chào means Hello in Vietnamese.
  </p>
</section>
~~~

Yêu cầu:

1. Giải thích ngôn ngữ của `h2` và `p` khi chưa có khai báo riêng.
2. Chỉ gắn `lang="vi"` cho cụm `Xin chào`.
3. Cho biết phần `means Hello in Vietnamese` vẫn có ngôn ngữ nào.
4. Có cần gắn `lang="en"` cho từng từ tiếng Anh khác không?

### Bài D — Chọn mã ngôn ngữ phù hợp

Với các nội dung:

1. Trang tiếng Việt phổ thông.
2. Một lời chào tiếng Pháp.
3. Một câu tiếng Nhật.
4. Bản tiếng Anh cần phân biệt cách dùng vùng Hoa Kỳ.
5. Đoạn tiếng Trung viết chữ phồn thể.
6. Đoạn tiếng Ả Rập.

Hãy chọn những mã BCP 47 phù hợp từ: `vi`, `fr`, `ja`, `en-US`, `zh-Hant`, `ar`. Giải thích vì sao `vn` không dùng làm mã ngôn ngữ tiếng Việt.

### Bài E — `lang` và `hreflang`

Một trang tiếng Việt có hai liên kết:

1. Nhãn **“Đọc tài liệu tiếng Anh”**, đích `/en/docs`.
2. Nhãn **“English version”**, đích `/en/`.

Hãy viết HTML với `lang` và `hreflang` **đúng vai trò** cho từng liên kết; giải thích vì sao liên kết thứ nhất không nên dùng `lang="en"` trên toàn nhãn.

### Bài F — Ngôn ngữ và hướng văn bản

Cho câu tiếng Ả Rập nằm trong trang tiếng Việt:

~~~html
<p>Tiếng Ả Rập: مرحبًا.</p>
~~~

Hãy:

1. Đánh dấu đúng phạm vi tiếng Ả Rập.
2. Thêm hướng văn bản phù hợp.
3. Giải thích `lang` và `dir` làm hai việc khác nhau.
4. Nêu một tình huống cần cân nhắc `<bdi>`.

### Bài G — Phát hiện sai từ DevTools

Giả sử root có `lang="vi"` và một `<p id="greeting">` không có `lang` riêng.

Bạn chạy:

~~~js
const p = document.getElementById("greeting");
console.log(p.lang);
console.log(p.matches(":lang(vi)"));
~~~

Hãy dự đoán hai kết quả trong trường hợp thông thường và giải thích vì sao không mâu thuẫn.

### Bài H — Progressive enhancement

Website đang có:

~~~html
<html>
  <body>
    <div id="app"></div>
    <script src="/assets/init.js"></script>
  </body>
</html>
~~~

Script sau đó sẽ tạo toàn bộ trang tiếng Việt, một câu tiếng Anh và nút đổi sang tiếng Anh. Hãy đề xuất HTML nền tảng có:

- `<html lang="vi">`.
- Tiêu đề, lời giới thiệu và một liên kết thật.
- Câu tiếng Anh trong một `span lang="en"`.
- Một đường tới phiên bản tiếng Anh có `hreflang="en"`.
- Khả năng đọc được nội dung khi JavaScript không chạy.

### Bài I — Sửa lỗi khai báo quá rộng

Cho:

~~~html
<p lang="en">
  Câu mẫu là Thank you for your help.
  Chúng ta sẽ giải thích ý nghĩa bên dưới.
</p>
~~~

Hãy:

1. Tìm lỗi phạm vi ngôn ngữ.
2. Sửa để đoạn Việt là mặc định và câu tiếng Anh có `lang` riêng.
3. Giải thích ảnh hưởng có thể xảy ra khi trình đọc màn hình phát âm cả đoạn theo giọng tiếng Anh.

### Bài J — Thiết kế kiểm thử thực tế

Viết ít nhất **tám** test case cho một trang học HTML có:

- Ngôn ngữ mặc định tiếng Việt.
- Một đoạn tiếng Anh.
- Một danh sách các cụm tiếng Nhật và tiếng Pháp.
- Một liên kết tới phiên bản tiếng Anh.
- Một trích dẫn RTL.
- Nội dung được thêm bằng JavaScript.

Mỗi test case cần nói **mở/kiểm tra phần nào**, **kết quả DOM hoặc giao diện dự kiến** và **điều gì sẽ xảy ra khi CSS/JavaScript không tải**.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý và đáp án sau khi tự thực hành</summary>

**Bài A — Một phiên bản:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Giới thiệu HTML</title>
  </head>
  <body>
    <h1>Giới thiệu HTML</h1>
    <p>HTML mô tả cấu trúc và ý nghĩa nội dung.</p>
  </body>
</html>
~~~

`lang="vi"` cho biết **ngôn ngữ**; `charset="utf-8"` cho biết cách **giải mã ký tự**. Heading/đoạn kế thừa tiếng Việt, không cần lặp thuộc tính.

**Bài B:**

~~~html
<p>
  Bài học yêu cầu đọc câu:
  <span lang="en">Check your work before submitting.</span>
  Sau đó, hãy kiểm tra mã HTML của bạn.
</p>
~~~

**Bài C:**

~~~html
<section lang="en">
  <h2>Useful expressions</h2>
  <p>
    The phrase <span lang="vi">Xin chào</span>
    means Hello in Vietnamese.
  </p>
</section>
~~~

`h2` và `p` kế thừa tiếng Anh từ `section`. `Xin chào` ghi đè thành tiếng Việt. Phần “means Hello in Vietnamese” tiếp tục tiếng Anh; không cần khai báo lại `en` cho từng từ.

**Bài D:** (1) `vi`, (2) `fr`, (3) `ja`, (4) `en-US`, (5) `zh-Hant`, (6) `ar`. `VN` là mã quốc gia trong nhiều ngữ cảnh; mã ngôn ngữ tiếng Việt theo BCP 47 là `vi`.

**Bài E:**

~~~html
<a href="/en/docs" hreflang="en">
  Đọc tài liệu tiếng Anh
</a>

<a href="/en/" hreflang="en" lang="en">
  English version
</a>
~~~

Nhãn thứ nhất là tiếng Việt, chỉ tài nguyên đích dự kiến là tiếng Anh. Nhãn thứ hai là tiếng Anh nên dùng thêm `lang="en"`.

**Bài F:**

~~~html
<p>
  Tiếng Ả Rập:
  <span lang="ar" dir="rtl">مرحبًا</span>.
</p>
~~~

`lang="ar"` ghi ngôn ngữ; `dir="rtl"` ghi hướng cơ sở. `bdi` có thể hữu ích cho tên người dùng/chuỗi ngoài không biết hướng khi lồng vào đoạn RTL.

**Bài G:** `p.lang` có thể là `""` vì phần tử không khai báo `lang` trực tiếp. `p.matches(":lang(vi)")` là `true` vì ngôn ngữ đã được xác định của phần tử đến từ tổ tiên `html`. Hai giá trị đo hai khía cạnh khác nhau.

**Bài H — Một cấu trúc nền tảng:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Khóa học HTML</title>
  </head>
  <body>
    <main>
      <h1>Khóa học HTML</h1>
      <p>Trang hướng dẫn bằng tiếng Việt.</p>
      <p>
        Câu mẫu:
        <span lang="en">Build accessible pages.</span>
      </p>
      <a href="/vi/bai-hoc">Mở danh sách bài học</a>
      <a href="/en/" hreflang="en">Đọc bản tiếng Anh</a>
    </main>
  </body>
</html>
~~~

Các URL cần được máy chủ cung cấp thật. Nếu script lỗi, trang vẫn có nội dung và liên kết.

**Bài I:**

~~~html
<p>
  Câu mẫu là
  <span lang="en">Thank you for your help.</span>
  Chúng ta sẽ giải thích ý nghĩa bên dưới.
</p>
~~~

Đặt `lang="en"` lên cả đoạn có thể khiến phần Việt bị đọc với quy tắc tiếng Anh trong một số môi trường có chuyển giọng, tạo khó hiểu.

**Bài J — Gợi ý:** dùng các ca LNG-01, LNG-05, LNG-06, LNG-12, LNG-14, LNG-19, LNG-20, LNG-21, LNG-23 hoặc LNG-25. Đừng chỉ ghi “có chữ ngoại ngữ”; cần xác minh **đúng phạm vi phần tử và ngôn ngữ được kế thừa**. Kiểm thử thêm CSS/JS-disabled view để bảo đảm nội dung nền tảng vẫn có mặt.

</details>

## 19. Câu hỏi tự kiểm tra

1. Vì sao trang HTML tiếng Việt nên có `<html lang="vi">`?
2. `lang` có phải thuộc tính chỉ dùng được trên `html` không?
3. Nếu `<p>` không có `lang` riêng, ngôn ngữ của nó thường được xác định như thế nào?
4. Khi toàn bộ một `section` là tiếng Anh, có cần thêm `lang="en"` lên từng `li` không?
5. Một cụm tiếng Việt trong đoạn tiếng Anh nên khai báo ra sao?
6. Vì sao `span lang="en"` rỗng không làm câu phía sau trở thành tiếng Anh?
7. Khác biệt giữa `lang="vi"` và `meta charset="utf-8"` là gì?
8. `lang="vn"` có phải cách ghi thích hợp cho tiếng Việt không?
9. Vì sao không nhất thiết viết `lang="vi-VN"` thay cho `vi`?
10. BCP 47 được dùng để mô tả loại mã nào?
11. Trong `en-US`, thành phần `US` biểu thị gì?
12. `zh-Hans` và `zh-Hant` giúp phân biệt điều gì?
13. `lang=""` trên phần tử có nghĩa là “kế thừa ngôn ngữ cha” hay “ngôn ngữ không xác định”?
14. Tại sao không dùng `hreflang` để chỉ ngôn ngữ của nhãn liên kết?
15. Nếu nhãn liên kết bằng tiếng Việt nhưng đích bằng tiếng Anh, nên khai báo như thế nào?
16. `navigator.language` và `document.documentElement.lang` có thể khác nhau không?
17. `dir="rtl"` có thay thế `lang="ar"` trong câu tiếng Ả Rập không?
18. `<bdi>` giải quyết loại vấn đề nào và có tự chọn ngôn ngữ không?
19. `:lang(en)` khác `[lang="en"]` như thế nào?
20. Vì sao `p.lang === ""` không tự chứng minh đoạn p thiếu ngôn ngữ?
21. Trong WCAG, 3.1.1 và 3.1.2 giải quyết hai phạm vi nào?
22. Có cần đánh dấu `lang="en"` cho mọi tên riêng, thuật ngữ và từ vay mượn trong tiếng Việt không?
23. Vì sao gắn `lang="en"` không tự biến một trang tiếng Việt thành bản dịch tiếng Anh?
24. Khi ứng dụng một trang đổi ngôn ngữ, ngoài `html.lang` cần cập nhật những gì?
25. Có thể lồng thẻ `span lang="en"` trong thuộc tính `alt` của ảnh không?
26. CSS và JavaScript bị chặn có nên làm mất `lang` của HTML đã có sẵn không?
27. Nếu một công cụ screen reader không tự đổi giọng, có thể lập tức kết luận thuộc tính `lang` sai không?
28. Một liên kết có `hreflang="en"` có bảo đảm nội dung tiếng Anh ở đích đã tồn tại không?

## 20. Ghi nhớ và checklist

**Quy tắc ngắn nhất:**

> Khai báo **ngôn ngữ chính ở `<html lang="…">`**, sau đó dùng `lang` ở **đúng phần tử bao quanh từng đoạn thực sự khác ngôn ngữ**. Ngôn ngữ được kế thừa từ tổ tiên gần nhất; chỉ khai báo lại khi cần ghi đè.

Trước khi hoàn thành một trang HTML có nhiều ngôn ngữ, hãy kiểm tra:

- Root `<html>` đã có `lang` phản ánh **nội dung thực tế** chưa?
- Giá trị `lang` có phải mã BCP 47 phù hợp không (ví dụ `vi`, `en`, `fr`, `ja`), tránh mã tự đặt hoặc nhầm `vn` với `vi`?
- Tài liệu đã sử dụng mã hóa ký tự đúng, chẳng hạn UTF-8, độc lập với `lang` chưa?
- Các câu/đoạn ngoại ngữ có phần tử bao đúng **text node** không?
- Khi cả section cùng ngôn ngữ, có khai báo trên container và tận dụng kế thừa thay vì lặp ở mọi phần tử không?
- Khi đoạn con quay về tiếng Việt trong section tiếng Anh, có khai báo `lang="vi"` đúng phạm vi không?
- Có tránh `lang=""` nếu không thật sự muốn biểu thị ngôn ngữ không xác định không?
- Có tách bạch `lang` (ngôn ngữ văn bản) và `hreflang` (ngôn ngữ dự kiến của đích liên kết) không?
- Nhãn liên kết tiếng Việt có giữ ngôn ngữ tiếng Việt ngay cả khi trỏ tới phiên bản tiếng Anh không?
- Khi cần hiển thị RTL, có xem xét `dir` và bidi riêng thay vì mong `lang` tự đổi hướng không?
- Có tránh tự động ép ngôn ngữ của trang theo `navigator.language` nếu nội dung chưa được dịch không?
- Có tránh gắn lang ngoại ngữ không cần thiết cho tên riêng hoặc từ vay mượn phổ biến không?
- Các văn bản phụ như `alt`, nhãn biểu mẫu, heading và thông báo lỗi có nhất quán với ngôn ngữ của giao diện không?
- Khi đổi ngôn ngữ trong SPA, đã đồng bộ nội dung, root lang, title, hướng chữ viết và trạng thái tương tác không?
- CSS `:lang()` chỉ phục vụ trình bày, không phải nơi duy nhất đưa metadata ngôn ngữ không?
- Khi CSS và JavaScript lỗi, **nội dung và thông tin ngôn ngữ** vẫn tồn tại trong HTML không?
- Trang phiên bản ngoại ngữ có endpoint/URL thật và cơ chế xử lý khi không tải được không?
- Đã thử kế thừa ngôn ngữ trong DevTools, xem `:lang()` và kiểm thử với công nghệ hỗ trợ phù hợp chưa?
- Đã xem xét WCAG 3.1.1 cho trang và 3.1.2 cho các đoạn ngoại ngữ có ý nghĩa chưa?

**Kết luận:** `lang` là một phần nhỏ trong cú pháp HTML nhưng có ảnh hưởng lớn tới **khả năng tiếp cận và quốc tế hóa**. Khai báo đúng ngôn ngữ của tài liệu và các đoạn ngoại ngữ giúp hệ thống có thông tin để đọc, trình bày và xử lý nội dung phù hợp. Cùng với DOM có ngữ nghĩa, mã hóa UTF-8, hướng văn bản đúng, phiên bản ngôn ngữ được triển khai thực sự và HTML nền tảng không phụ thuộc script, trang web sẽ dễ hiểu và bền vững hơn trên nhiều thiết bị.

### Tài liệu tham khảo

- [HTML Living Standard — The `lang` and `xml:lang` attributes](https://html.spec.whatwg.org/multipage/dom.html#the-lang-and-xml:lang-attributes)
- [IETF — RFC 5646: Tags for Identifying Languages (BCP 47)](https://www.rfc-editor.org/rfc/rfc5646)
- [W3C Internationalization — Declaring language in HTML](https://www.w3.org/International/questions/qa-html-language-declarations)
- [W3C Internationalization — Language tags in HTML and XML](https://www.w3.org/International/articles/language-tags/)
- [W3C WAI — WCAG 2.2 Understanding 3.1.1 Language of Page](https://www.w3.org/WAI/WCAG22/Understanding/language-of-page)
- [W3C WAI — WCAG 2.2 Understanding 3.1.2 Language of Parts](https://www.w3.org/WAI/WCAG22/Understanding/language-of-parts)
- [MDN — HTML `lang` global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/lang)
- [MDN — HTML `dir` global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/dir)
- [MDN — CSS `:lang()` pseudo-class](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:lang)
- [MDN — HTML `hreflang` attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a#hreflang)
- [MDN — Navigator.language](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/language)
- [W3C WAI — Page Structure](https://www.w3.org/WAI/tutorials/page-structure/)
