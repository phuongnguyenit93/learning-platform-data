# Tokenizer, tree builder và việc tạo cây DOM

Khi trình duyệt nhận một tài liệu HTML, nó **không chỉ đọc từng cặp thẻ rồi vẽ nguyên xi những gì có trong tệp**. Trình duyệt cần giải mã dữ liệu thành ký tự, phân tích chuỗi ký tự thành **token**, dùng các token đó để **xây dựng cây DOM**, và sau đó phối hợp với CSS, JavaScript, tài nguyên ngoài để tạo trải nghiệm trang web.

Quá trình này giải thích nhiều hiện tượng thường gây bất ngờ:

- Tệp HTML không viết `<html>`, `<head>` hay `<body>` nhưng DevTools vẫn thấy các phần tử ấy.
- Không viết `<tbody>` trong bảng nhưng nó vẫn xuất hiện trong DOM.
- Một thẻ `<div>` đặt trong `<p>` làm cấu trúc DOM khác cách tác giả tưởng tượng.
- JavaScript đặt trong tài liệu có thể đọc hoặc thay đổi DOM ngay khi trình duyệt **chưa phân tích hết trang**.
- Một đoạn mã có lỗi lồng thẻ vẫn hiển thị, nhưng thứ tự và quan hệ cha–con không giống mã nguồn.
- Khi mạng chậm, người dùng có thể đọc phần HTML đầu trang trước khi toàn bộ tài nguyên tải xong.

Bài thuộc chương **Phân tích tài liệu** trong học phần **WEB_HTML**. Trọng tâm là hai thành phần của trình phân tích cú pháp HTML: **tokenizer** (bộ tạo token) và **tree builder/tree construction** (bộ xây cây). Hiểu hai thành phần này giúp bạn viết HTML đúng ngữ nghĩa, truy vấn DOM chính xác, tránh lỗi cấu trúc ảnh hưởng đến khả năng tiếp cận, và xây dựng trang có khả năng sử dụng ngay cả khi tải chậm hoặc gặp sự cố.

> **Ý chính:** Tokenizer xác định những đơn vị cú pháp xuất hiện trong luồng ký tự; tree builder quyết định **những nút DOM nào được tạo, đặt ở đâu và đóng khi nào**. Cây DOM là kết quả của **thuật toán phân tích cú pháp**, không phải bản sao từng dòng của mã nguồn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả luồng từ **byte → ký tự → token → cây DOM**.
2. Phân biệt trách nhiệm của **tokenizer** với **tree builder**.
3. Nhận diện token thẻ mở, thẻ đóng, ký tự, comment, DOCTYPE và EOF.
4. Giải thích khái quát **trạng thái tokenizer**, **insertion mode** của tree builder và cách chúng phối hợp.
5. Dự đoán những biến đổi DOM thường gặp: tự tạo `html`/`head`/`body`, đóng `p`, tạo `tbody`, đóng `li`.
6. Giải thích vì sao HTML xử lý lỗi lồng thẻ theo quy tắc xác định, không đơn giản “bỏ qua thẻ sai”.
7. Phân tích tương tác giữa trình phân tích HTML, script, CSS và các tài nguyên tải từ mạng.
8. Phân biệt **View Source** với **Elements/DOM** và kiểm tra kết quả bằng DevTools.
9. Nêu các hệ quả về ngữ nghĩa, form, bảng, liên kết, DOM API và khả năng tiếp cận.
10. Thiết kế HTML đủ rõ ràng để trang vẫn đọc và thao tác được khi JavaScript bị chặn hoặc tài nguyên tải chậm.

## 2. Nhìn toàn cảnh: từ tệp HTML đến cây DOM

Một sơ đồ giản lược:

```text
Phản hồi tài liệu HTML từ mạng hoặc nguồn cục bộ
                    │
                    ▼
        Các byte + thông tin mã hóa
                    │
                    ▼
     Giải mã thành luồng ký tự Unicode
                    │
                    ▼
      TOKENIZER — nhận diện cú pháp
   thẻ mở, thẻ đóng, văn bản, comment...
                    │
                  token
                    ▼
     TREE BUILDER — xây cấu trúc cây
   insertion mode, stack phần tử đang mở,
   các quy tắc lồng ghép và sửa lỗi
                    │
                    ▼
     DOM — Document và các nút con
                    │
         ┌──────────┴──────────┐
         ▼                     ▼
  CSS/CSSOM, layout       JavaScript, DOM API
         │                     │
         └──────────┬──────────┘
                    ▼
      Rendering và cây khả năng tiếp cận
                    │
                    ▼
          Trang người dùng trải nghiệm
```

Sơ đồ này mô tả **quan hệ khái niệm**, không phải toàn bộ trình tự thực thi thật của trình duyệt. Nhiều công việc có thể **đan xen**: trình phân tích tiếp tục xây DOM, trình duyệt tải CSS/ảnh, script chạy, giao diện được cập nhật.

### 2.1. Ba khái niệm rất dễ bị trộn lẫn

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **HTML source** | Chuỗi ký tự HTML được nhận hoặc lưu trong tệp | `<p>Xin chào` |
| **Token** | Đơn vị cú pháp do tokenizer phát ra | Start tag token tên `p`; các character token |
| **DOM** | Cây các đối tượng/nút của tài liệu | Một `HTMLParagraphElement` chứa nút văn bản |

Một token **không phải** một nút DOM. Token thẻ đóng `</p>`, chẳng hạn, thường khiến tree builder cập nhật cấu trúc đang mở; nó không được chuyển thành một “nút thẻ đóng”.

### 2.2. DOM không phải bức ảnh của trang

DOM là mô hình tài liệu. Trình duyệt còn tạo thông tin trình bày, bố cục, vẽ và công bố khả năng tiếp cận.

Ví dụ:

```html
<p hidden>Thông tin chưa công bố</p>
```

Phần tử `p` vẫn có trong DOM nhưng thường không hiển thị và không được công bố như nội dung hiện hành trong cây khả năng tiếp cận.

**Có trong DOM**, **được vẽ** và **có trong accessibility tree** là những câu hỏi khác nhau.

## 3. Bước đầu: giải mã byte thành ký tự

Trước khi tokenizer hiểu các dấu `<`, `>` và tên thẻ, trình duyệt cần biết **cách chuyển byte thành ký tự**.

Một tài liệu hiện đại thường khai báo UTF-8:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trang tiếng Việt</title>
</head>
<body>
  <p>Xin chào, thế giới!</p>
</body>
</html>
```

### 3.1. Vì sao khai báo mã hóa quan trọng?

Nếu dữ liệu tiếng Việt được giải mã sai, người dùng có thể thấy chữ bị hỏng. Trình phân tích cú pháp cũng có thể bị ảnh hưởng nếu ký tự không được hiểu theo ý định.

Trình duyệt xác định mã hóa thông qua các quy tắc của HTML và thông tin liên quan như HTTP headers, BOM hoặc khai báo trong tài liệu. Đối với trang do bạn kiểm soát:

- Ưu tiên **UTF-8** nhất quán.
- Đặt `<meta charset="utf-8">` ở phần đầu `head`.
- Bảo đảm dữ liệu thực sự được lưu và gửi ở mã hóa phù hợp.
- Tránh cung cấp khai báo mâu thuẫn giữa các nguồn.

### 3.2. Bộ phân tích còn xử lý các quy tắc ký tự

Trong quá trình tiền xử lý đầu vào, HTML áp dụng các quy tắc đối với một số ký tự như xuống dòng. Vì vậy, không nên dùng HTML source như một định dạng bảo toàn tuyệt đối từng byte.

Tệp gốc và chuỗi văn bản của nút DOM có thể khác nhau về:

- Cách biểu diễn xuống dòng.
- Character references, ví dụ `&amp;` được hiểu thành ký tự `&`.
- Những thành phần cú pháp không tạo nút văn bản, ví dụ dấu thẻ.

Nếu cần giữ nguyên nội dung của một tệp mã nguồn, hãy lưu nó như **dữ liệu**, đừng giả định chuyển HTML thành DOM rồi serialize ngược sẽ cho tệp giống hệt về byte.

## 4. Tokenizer là gì?

**Tokenizer** là bộ phân tích luồng ký tự theo một **máy trạng thái** (*state machine*) để tạo token HTML.

Ví dụ mã nguồn:

```html
<p class="intro">Xin <strong>chào</strong>!</p>
```

Theo cách nhìn khái niệm, tokenizer phát ra một luồng như:

```text
Start tag token: p, attribute class="intro"
Character tokens: X i n [khoảng trắng]
Start tag token: strong
Character tokens: c h à o
End tag token: strong
Character token: !
End tag token: p
EOF token
```

Dòng trên nhóm các ký tự để dễ đọc; tokenizer thật có các quy tắc phát **character token** theo trạng thái, không nhất thiết tồn tại một token văn bản lớn có đúng ranh giới như sơ đồ.

Tokenizer **chưa quyết định** `strong` có là con của `p` hay liệu `p` có phải đóng sớm. Những quyết định cấu trúc ấy thuộc về tree builder.

### 4.1. Những loại token chính

| Loại token | Ví dụ nguồn | Vai trò |
| --- | --- | --- |
| **DOCTYPE** | `<!doctype html>` | Thông tin kiểu tài liệu, liên quan chế độ tương thích |
| **Start tag** | `<p class="intro">` | Yêu cầu mở một phần tử với tên và thuộc tính |
| **End tag** | `</p>` | Yêu cầu đóng theo luật xây cây |
| **Character** | `A`, `&` đã giải mã | Dữ liệu văn bản |
| **Comment** | `<!-- Ghi chú -->` | Nội dung comment |
| **EOF** | Kết thúc đầu vào | Báo hết luồng cho quá trình phân tích |

**Lưu ý:** Một comment HTML có thể tạo `Comment` node trong DOM, còn token `DOCTYPE` có thể tạo `DocumentType` node. Nhưng token `EOF` không tạo “nút EOF”.

### 4.2. Thẻ mở mang thuộc tính

Với:

```html
<a href="/huong-dan" lang="vi">Xem hướng dẫn</a>
```

Tokenizer nhận diện tên thẻ `a` và các thuộc tính:

```text
name: a
attributes:
  href = /huong-dan
  lang = vi
```

Tree builder dùng token này để tạo phần tử và gắn thuộc tính ở vị trí phù hợp trong DOM.

Thuộc tính không trở thành phần tử con. `href` là **attribute** trên nút `a`, còn “Xem hướng dẫn” là **text node** nằm trong phần tử liên kết.

### 4.3. Token thẻ đóng không phải “một đối tượng HTML” riêng

```html
<p>Văn bản</p>
```

Cây DOM khái niệm:

```text
p
└── #text "Văn bản"
```

Không có nút tên `/p`. Thẻ đóng tác động đến **ngữ cảnh đang mở** trong tree builder.

## 5. Tokenizer hoạt động theo trạng thái, không chỉ theo biểu thức chính quy

HTML có các vùng mang cú pháp khác nhau. Cùng một chuỗi ký tự `<` có thể bắt đầu một thẻ hoặc chỉ là văn bản tùy ngữ cảnh.

### 5.1. Data state: trạng thái văn bản thông thường

Ví dụ:

```html
<p>Giá trị: 5 &lt; 10</p>
```

Ở vùng văn bản thông thường:

- Dấu `<` có thể mở đầu một cấu trúc markup.
- Dấu `&` có thể mở đầu một **character reference**.
- Những ký tự bình thường được phát thành character token.

`&lt;` được giải mã thành ký tự `<` trong nút văn bản.

Kết quả:

```text
p
└── #text "Giá trị: 5 < 10"
```

Trình duyệt hiển thị dấu nhỏ hơn như một ký tự văn bản, không coi nó là đầu thẻ mới sau khi tham chiếu đã được phân giải.

### 5.2. Attribute value: dấu nháy và ký tự đặc biệt

```html
<a href="/tim?q=html&amp;lang=vi">Tìm tài liệu</a>
```

Trong DOM, thuộc tính `href` có giá trị chứa `&` thông thường. Khi serialize thành HTML, ký tự ấy có thể được escape trở lại thành `&amp;`.

Việc escape trong attribute giúp phân biệt **dữ liệu** với **cú pháp**. Đặc biệt, dữ liệu người dùng gắn vào thuộc tính HTML phải được encode theo đúng ngữ cảnh; không dùng nối chuỗi thô để tạo thuộc tính.

### 5.3. RCDATA: một số phần tử xử lý nội dung đặc biệt

Trong các phần tử như `textarea` và `title`, HTML dùng cách token hóa đặc biệt, thường được gọi là **RCDATA**.

Ví dụ:

```html
<textarea name="note">Gõ &lt;strong&gt; để nhắc đến thẻ.</textarea>
```

Nội dung có thể giải mã character references, nhưng không phân tích `<strong>` ở đây như một phần tử HTML con thông thường.

`textarea` chứa **giá trị văn bản**, không phải một cây `strong` phía trong.

Ví dụ khác:

```html
<title>HTML &amp; DOM</title>
```

Dấu `&amp;` trở thành `&` trong văn bản title.

### 5.4. RAWTEXT và Script data

Một số phần tử có quy tắc token hóa đặc biệt:

```html
<style>
  p::before { content: "<>"; }
</style>
```

Trong `style`, chuỗi `<>` không được hiểu như cặp thẻ HTML mới theo cách của vùng văn bản thông thường.

Trong `script`, HTML dùng các **trạng thái script data** chuyên biệt. Điều này giải thích vì sao phải cẩn thận khi một chuỗi JavaScript chứa dãy ký tự có thể giống thẻ kết thúc `</script>`.

Ví dụ rủi ro:

```html
<script>
  const sample = "</script>";
</script>
```

Đây là ví dụ **không nên sao chép như mã chạy**: tokenizer HTML có thể kết thúc phần tử script sớm tại chuỗi `</script>` bên trong chuỗi JavaScript. Trình phân tích HTML **không hiểu cú pháp chuỗi JavaScript** đủ để biết dấu kết thúc ấy “chỉ là dữ liệu của JS”.

Nếu cần đưa dữ liệu vào JavaScript, hãy dùng cách xây dựng an toàn theo ngữ cảnh hoặc tách dữ liệu sang JSON được mã hóa phù hợp. Tránh trộn dữ liệu tùy ý trực tiếp vào `<script>`.

### 5.5. Không nên phân tích HTML bằng một regex đơn giản

Ví dụ regex kiểu “bắt mọi thứ giữa `<` và `>`” sẽ sai với:

- Thuộc tính có dấu `>` trong giá trị được trích dẫn.
- Comment HTML.
- Nội dung `textarea`, `title`, `script` hoặc `style`.
- Character references.
- Thẻ sai cấu trúc và quy tắc sửa lỗi.
- Các ngữ cảnh SVG, MathML và template.

Để làm việc với cấu trúc HTML, hãy dùng **HTML parser/DOM API chuẩn của nền tảng** thay vì tự viết parser bằng regex nếu không có lý do chuyên biệt.

## 6. Ví dụ chi tiết: từ token tới DOM

Xét tài liệu:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ tokenizer</title>
</head>
<body>
  <h1>Xin chào</h1>
  <p>Học <em>HTML</em> từng bước.</p>
</body>
</html>
```

### 6.1. Một số token quan trọng

```text
DOCTYPE token: html
Start tag: html, lang="vi"
Start tag: head
Start tag: meta, charset="utf-8"
Start tag: title
Character tokens: "Ví dụ tokenizer"
End tag: title
End tag: head
Start tag: body
Start tag: h1
Character tokens: "Xin chào"
End tag: h1
Start tag: p
Character tokens: "Học "
Start tag: em
Character tokens: "HTML"
End tag: em
Character tokens: " từng bước."
End tag: p
End tag: body
End tag: html
EOF token
```

Bản liệt kê bỏ qua các token khoảng trắng/xuống dòng để tập trung vào các đơn vị quan trọng. Trong quá trình thực tế, khoảng trắng cũng có thể tạo nút văn bản trong DOM.

### 6.2. Cây DOM khái niệm

```text
#document
├── <!doctype html>
└── html lang="vi"
    ├── head
    │   ├── meta charset="utf-8"
    │   └── title
    │       └── #text "Ví dụ tokenizer"
    └── body
        ├── h1
        │   └── #text "Xin chào"
        └── p
            ├── #text "Học "
            ├── em
            │   └── #text "HTML"
            └── #text " từng bước."
```

Đây là **sơ đồ giản lược**: cây DOM của mã nguồn có thể còn có các nút văn bản xuống dòng/khoảng trắng giữa những thẻ, tùy cách viết.

### 6.3. Vì sao cần phân biệt tree builder?

Tokenizer chỉ có thể nói:

> “Tôi gặp một thẻ mở `em`, các ký tự `HTML`, rồi thẻ đóng `em`.”

Tree builder cần biết:

> “`em` đang ở trong `p`, nên tôi đặt phần tử `em` làm con của `p` và gắn văn bản `HTML` vào `em`.”

Tách hai công việc này giúp HTML xử lý các tình huống phức tạp như bảng, danh sách và lỗi lồng thẻ theo quy tắc nhất quán.

## 7. Tree builder: các token được biến thành cây như thế nào?

**Tree builder**, hay thuật toán **tree construction**, nhận token từ tokenizer rồi thực hiện các thao tác như:

- Tạo phần tử DOM.
- Chèn text node hoặc comment node.
- Chèn phần tử vào vị trí phù hợp trong cây.
- Đưa phần tử vào hoặc lấy ra khỏi **stack of open elements**.
- Chuyển **insertion mode**.
- Đóng ngầm các phần tử khi quy tắc HTML yêu cầu.
- Xử lý các trường hợp HTML sai cấu trúc bằng thuật toán phục hồi cụ thể.

### 7.1. Stack of open elements

Một mô hình tư duy hữu ích là **ngăn xếp các phần tử đang mở**.

Khi parser đang xử lý:

```html
<body>
  <main>
    <section>
      <p>Chào
```

Có thể hình dung stack theo thứ tự:

```text
html
  body
    main
      section
        p   ← phần tử hiện hành
```

Khi gặp thẻ `</p>` hợp lệ theo ngữ cảnh, tree builder đưa `p` ra khỏi stack. Văn bản sau đó sẽ được gắn vào phần tử hiện hành mới.

**Lưu ý:** HTML tree builder phức tạp hơn một stack đơn giản. Có các quy tắc đặc biệt cho formatting elements, table, template, foreign content và những chế độ chèn khác. Sơ đồ chỉ giúp hình dung thao tác cơ bản.

### 7.2. Insertion mode là gì?

**Insertion mode** là trạng thái của tree builder, cho biết token đang đến phải được xử lý thế nào trong **ngữ cảnh cấu trúc hiện tại**.

Một số mode có tên trong tiêu chuẩn gồm:

- `initial`.
- `before html`.
- `before head`.
- `in head`.
- `after head`.
- `in body`.
- `text`.
- `in table`.
- `in table body`.
- `in row`.
- `in cell`.
- `in select`.
- `in template`.
- `after body`.

Các mode này thuộc về **tree builder**, không phải những trạng thái tokenizer như Data, RCDATA hay Script data.

### 7.3. Hai loại trạng thái cần nhớ

| Khái niệm | Thành phần quản lý | Câu hỏi |
| --- | --- | --- |
| **Tokenizer state** | Tokenizer | Dấu `<` hoặc `&` ở đây tạo token gì? |
| **Insertion mode** | Tree builder | Token thẻ vừa nhận được sẽ tạo nút ở đâu hoặc làm thay đổi stack thế nào? |

Chúng liên hệ với nhau. Ví dụ khi tree builder xử lý một thẻ `<textarea>` trong ngữ cảnh phù hợp, nó có thể yêu cầu tokenizer chuyển sang trạng thái RCDATA. Sau khi gặp thẻ đóng tương ứng, cả quá trình quay về ngữ cảnh phù hợp.

**Điểm quan trọng:** Hai thành phần là hai phần của **cùng một quá trình phân tích cú pháp**, không phải hai chương trình độc lập luôn chạy tuần tự trọn vẹn từ đầu đến cuối.

## 8. Trình duyệt có thể tự tạo `html`, `head` và `body`

HTML cho phép bỏ qua một số thẻ mở/đóng trong những điều kiện nhất định. Khi tree builder gặp tài liệu tối giản:

```html
<!doctype html>
<title>Tài liệu tối giản</title>
<h1>Xin chào</h1>
<p>Nội dung chính.</p>
```

DOM vẫn có cấu trúc giống:

```text
#document
├── <!doctype html>
└── html
    ├── head
    │   └── title
    │       └── #text "Tài liệu tối giản"
    └── body
        ├── h1
        │   └── #text "Xin chào"
        └── p
            └── #text "Nội dung chính."
```

Tree builder sử dụng insertion mode để tạo các phần tử cấu trúc cần thiết khi không có token thẻ tường minh.

### 8.1. Vì sao nên viết đầy đủ trong tài liệu học tập?

Đối với tài liệu và ví dụ dạy HTML, nên viết:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bài học HTML</title>
</head>
<body>
  <main>
    <h1>Bài học HTML</h1>
    <p>Nội dung có cấu trúc rõ ràng.</p>
  </main>
</body>
</html>
```

Viết rõ có lợi vì:

- Người mới học thấy vị trí metadata và nội dung.
- Dễ gắn `lang` cho tài liệu.
- Dễ phân biệt `head` với `header`.
- Dễ đọc và kiểm tra mã nguồn.
- Giảm các tình huống phụ thuộc vào quy tắc suy luận vị trí phần tử.

**DOM có cấu trúc đúng sau khi sửa lỗi không làm mã nguồn sai tự trở thành mã nguồn rõ ràng.**

### 8.2. Không phải thẻ nào cũng có thể bỏ

Một số thẻ được phép bỏ theo điều kiện rất cụ thể; nhiều thẻ khác không thể bỏ tùy ý. Hãy ưu tiên viết thẻ đóng rõ ràng, nhất là khi giảng dạy hoặc xây form/bảng có nhiều lớp lồng nhau.

Đừng suy từ ví dụ thiếu `<body>` nhưng vẫn hiện rằng “mọi thẻ đóng đều không cần thiết”.

## 9. Đóng ngầm `p` khi gặp phần tử khối phù hợp

Xét:

```html
<p>Mở đầu
<div>Khối nội dung</div>
Kết thúc
```

Người mới có thể tưởng `div` là con của `p`. Nhưng trong HTML, `p` không thể chứa một `div` theo mô hình nội dung của nó. Khi tree builder gặp `<div>` trong tình huống này, nó sẽ **đóng `p` ngầm** trước khi tạo `div`.

Sơ đồ DOM của phần nội dung:

```text
body
├── p
│   └── #text "Mở đầu "
├── div
│   └── #text "Khối nội dung"
└── #text " Kết thúc"
```

Khoảng trắng và xuống dòng thực tế có thể được phân chia khác trong các text node; sơ đồ chỉ tập trung vào quan hệ cha–con.

### 9.1. Hậu quả cho CSS và JavaScript

Nếu tác giả tưởng `div` ở trong `p`:

```css
p > div {
  border: 1px solid red;
}
```

Selector trên sẽ **không chọn `div` trong DOM vừa tạo**, vì `div` không phải con của `p`.

Tương tự:

```js
const nestedDiv = document.querySelector("p > div");
console.log(nestedDiv); // null trong ví dụ này
```

Đây là khác biệt quan trọng giữa **ý định của người viết nguồn** và **cấu trúc DOM do parser tạo ra**.

### 9.2. Cách viết đúng

```html
<section>
  <p>Mở đầu.</p>
  <div>Khối nội dung.</div>
  <p>Kết thúc.</p>
</section>
```

Bây giờ quan hệ cha–con rõ ràng, mỗi đoạn văn có phần tử `p` phù hợp.

### 9.3. Đừng dựa vào việc trình duyệt tự sửa để xây layout

HTML parser được thiết kế để xử lý nhiều cấu trúc lỗi nhất quán, nhưng mã nguồn khó đọc vẫn có thể gây:

- CSS selector không khớp.
- Script tìm sai phần tử.
- Cấu trúc heading và landmark sai ý định.
- Các thành phần form/bảng có thứ tự đọc khó hiểu.
- Lỗi khó tái hiện khi hệ thống tạo HTML động.

Hãy xem sửa lỗi của parser là **cơ chế phục hồi**, không phải phong cách viết mã.

## 10. Các thẻ `li` có thể được đóng ngầm

Ví dụ:

```html
<ul>
  <li>Mục một
  <li>Mục hai
  <li>Mục ba
</ul>
```

Theo quy tắc HTML, tree builder có thể đóng phần tử `li` trước đó khi gặp thẻ `<li>` tiếp theo phù hợp.

DOM tương đương về cấu trúc:

```html
<ul>
  <li>Mục một</li>
  <li>Mục hai</li>
  <li>Mục ba</li>
</ul>
```

### 10.1. Vì sao không nên lạm dụng?

Bỏ một số thẻ kết thúc `li` có thể hợp lệ theo điều kiện của HTML, nhưng trong tài liệu học tập nên viết đầy đủ để:

- Đọc được chỗ bắt đầu và kết thúc từng mục.
- Giảm nhầm lẫn khi thêm `a`, `p` hoặc danh sách lồng nhau.
- Giữ mã dễ sửa khi phát triển.
- Tránh nhầm quy tắc “thẻ có thể bỏ” với quy tắc “thẻ đóng không quan trọng”.

### 10.2. Không phải lỗi nào cũng được “đóng cho đẹp”

Nếu lồng phần tử sai phức tạp, tree builder có thể dùng những cơ chế đặc biệt khác chứ không chỉ “tự thêm thẻ đóng”. Vì vậy, đừng dự đoán DOM của mã phức tạp chỉ bằng cách đếm dấu `<` và `>`.

## 11. Bảng HTML và phần tử `tbody` được tạo ngầm

Đây là ví dụ kinh điển về khác biệt giữa source và DOM:

```html
<table>
  <tr>
    <td>Mã</td>
    <td>Giá trị</td>
  </tr>
  <tr>
    <td>A</td>
    <td>10</td>
  </tr>
</table>
```

Trong nhiều trường hợp thông thường của HTML document parsing, DOM sẽ có `tbody` **dù source không viết**:

```text
table
└── tbody
    ├── tr
    │   ├── td
    │   │   └── #text "Mã"
    │   └── td
    │       └── #text "Giá trị"
    └── tr
        ├── td
        │   └── #text "A"
        └── td
            └── #text "10"
```

Tree builder ở các mode xử lý bảng như `in table`, `in table body`, `in row`, `in cell` để đưa nút vào cấu trúc hợp lý.

### 11.1. Hệ quả với CSS

Selector:

```css
table > tr {
  background: #eee;
}
```

có thể không chọn hàng như mong đợi vì trong DOM, `tr` là con của `tbody`, không phải con trực tiếp của `table`.

Nên viết:

```css
table > tbody > tr {
  background: #eee;
}
```

hoặc selector phù hợp hơn với ý định thực tế:

```css
table tr {
  border-bottom: 1px solid #bbb;
}
```

### 11.2. Hệ quả với JavaScript

```js
const table = document.querySelector("table");

if (table) {
  console.log(table.tBodies.length);
  console.log(table.querySelectorAll("tbody > tr").length);
}
```

Với ví dụ bảng trên, một `tbody` đã được tạo trong DOM nên các truy vấn có thể tìm thấy nó.

### 11.3. Viết rõ `tbody` giúp dễ học và dễ bảo trì

```html
<table>
  <caption>Bảng mã và giá trị</caption>
  <thead>
    <tr>
      <th scope="col">Mã</th>
      <th scope="col">Giá trị</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">A</th>
      <td>10</td>
    </tr>
  </tbody>
</table>
```

Ví dụ này còn bổ sung `caption` và `th` với `scope` để bảng dữ liệu có ngữ nghĩa dễ hiểu hơn.

**Lưu ý:** quy tắc parser HTML document và việc tạo nút bằng DOM API không nhất thiết giống nhau. Ví dụ `document.createElement("tr")` rồi chèn trực tiếp vào một table có thể tạo một cấu trúc DOM khác với cùng chuỗi được parser HTML phân tích. Đừng suy rằng browser luôn tự thêm `tbody` cho **mọi thao tác DOM API**.

## 12. Foster parenting: khi văn bản không hợp lệ xuất hiện trong `table`

Bảng có quy tắc xây cây đặc biệt. Nếu một đoạn văn bản không thuộc cấu trúc bảng được đặt sai vị trí, parser có thể dùng cơ chế được gọi là **foster parenting**, đưa nội dung đến vị trí khác trong cây DOM.

Ví dụ cố ý viết sai:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ lỗi bảng</title>
</head>
<body>
  <table>Ghi chú
    <tr><td>A</td></tr>
  </table>
</body>
</html>
```

Một người đọc source có thể tưởng “Ghi chú” nằm trong `table`. Nhưng trong quá trình phân tích HTML document, văn bản không phải khoảng trắng ở vị trí đó có thể được **đưa ra phía trước bảng**.

Sơ đồ quan hệ khái niệm:

```text
body
├── #text "Ghi chú..."
└── table
    └── tbody
        └── tr
            └── td
                └── #text "A"
```

Các nút khoảng trắng khác có thể có mặt; mục tiêu là thấy văn bản **không nhất thiết ở trong table như source gợi ý**.

### 12.1. Đây không phải tính năng bố cục để tận dụng

Không nên đặt văn bản sai trong bảng rồi trông chờ foster parenting “đẩy ra ngoài đúng chỗ” để tạo caption hoặc ghi chú.

Viết đúng:

```html
<p>Ghi chú về bảng:</p>

<table>
  <caption>Ví dụ dữ liệu</caption>
  <tbody>
    <tr>
      <td>A</td>
    </tr>
  </tbody>
</table>
```

### 12.2. Vì sao lỗi này liên quan khả năng tiếp cận?

Người dùng công nghệ hỗ trợ thường duyệt bảng theo hàng và cột, đọc heading, caption và các ô. Nếu nguồn HTML sai vị trí dẫn đến DOM khác ý định, thứ tự đọc hoặc cách liên kết nội dung với bảng có thể không rõ ràng.

Dùng `caption`, `th`, `scope` và cấu trúc bảng chuẩn thay vì để parser tự sửa một đoạn ghi chú sai vị trí.

## 13. Active formatting elements và lỗi lồng thẻ định dạng

HTML có các phần tử định dạng văn bản như `b`, `i`, `em`, `strong` và một số loại khác. Khi các phần tử này bị lồng sai, tree builder có những quy tắc phục hồi riêng, bao gồm **active formatting elements** và thuật toán thường được gọi là **adoption agency algorithm**.

Ví dụ cố ý sai:

```html
<p><b>Chữ đậm <i>và nghiêng</b> chỉ nghiêng</i>.</p>
```

Các thẻ `b` và `i` được đóng **không đúng thứ tự lồng nhau**. Nếu áp dụng cách xử lý XML đơn giản hoặc chỉ dùng một stack rất ngây thơ, kết quả có thể khác kỳ vọng.

HTML tree builder có quy tắc để sửa cấu trúc định dạng sai lồng, nhưng kết quả nên được **kiểm tra trong DOM**, không suy đoán từ cách thụt dòng.

### 13.1. Cách viết đúng ngay từ đầu

```html
<p>
  <b>Chữ đậm <i>và nghiêng</i></b>
  <i>chỉ nghiêng</i>.
</p>
```

Cách viết rõ ràng:

- Các thẻ đóng theo đúng thứ tự ngược với thẻ mở.
- Mỗi đoạn mang ý nghĩa định dạng dễ xác định.
- CSS và DOM API nhìn thấy quan hệ cha–con dự đoán được.

### 13.2. `b`/`i` và `strong`/`em` khác nhau về ý nghĩa

Nếu cần nhấn mạnh ý nghĩa, `strong` hoặc `em` có thể phù hợp hơn tùy ngữ cảnh. Việc parser sửa lỗi cấu trúc **không tự biến ngữ nghĩa sai thành ngữ nghĩa đúng**.

Khi phân tích kết quả, hãy kiểm tra cả **hình thức lồng thẻ** và **lựa chọn phần tử mang ngữ nghĩa**.

## 14. Parse error: HTML có quy tắc phục hồi, không đơn giản dừng chạy

Trong nhiều ngôn ngữ hoặc định dạng XML, lỗi cấu trúc có thể khiến quá trình phân tích dừng với lỗi. HTML được thiết kế để xử lý nhiều trường hợp sai cú pháp bằng **các thuật toán phục hồi xác định**.

Ví dụ:

```html
<p>Đoạn đầu
<div>Khối mới</div>
```

Parser có thể đóng `p` ngầm.

Ví dụ:

```html
<table>
  <tr><td>1</td></tr>
</table>
```

Parser có thể thêm `tbody`.

Nhưng không nên kết luận:

> “HTML cho phép mọi lỗi; trình duyệt sẽ hiểu đúng ý tôi.”

Trình duyệt cố gắng tạo **một cây DOM hợp lệ theo thuật toán**, không đọc được ý định của tác giả.

### 14.1. Cùng một source có thể khác ý định

Giả sử một hệ thống kiểm thử dùng:

```js
const cards = document.querySelectorAll("p > div.card");
```

Nếu source tạo `div` bên trong `p`, DOM lại tách chúng thành anh em, selector không khớp. JavaScript không lỗi cú pháp nhưng chức năng hiển thị dữ liệu có thể sai.

### 14.2. Validator và DevTools giải quyết hai câu hỏi khác nhau

- **HTML validator**: source có tuân theo các quy tắc HTML và sử dụng phần tử/thuộc tính hợp lệ không?
- **DevTools Elements/DOM**: trình duyệt thực sự đã tạo cây gì?
- **Kiểm thử tương tác**: cây ấy có giúp người dùng hoàn thành nhiệm vụ không?

Nên phối hợp cả ba, đặc biệt với bảng, form, tương tác và nội dung lồng nhau phức tạp.

## 15. DOCTYPE và chế độ hiển thị tương thích

Token `<!doctype html>` có vai trò quan trọng trong việc kích hoạt **no-quirks mode** (thường gọi là standards mode) cho tài liệu HTML thông thường.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Standards mode</title>
</head>
<body>
  <p>Trang có DOCTYPE HTML hiện đại.</p>
</body>
</html>
```

Trong Console:

```js
console.log(document.compatMode);
```

Giá trị thường gặp:

- `"CSS1Compat"`: standards/no-quirks mode.
- `"BackCompat"`: quirks mode.

### 15.1. Quirks mode có phải tokenizer khác hoàn toàn không?

Không nên hiểu như vậy. DOCTYPE có thể khiến trình duyệt lựa chọn chế độ tương thích ảnh hưởng đến các quy tắc render và một số hành vi liên quan. Điều đó **không có nghĩa** trình duyệt bỏ HTML parser hiện đại và dùng một parser XML hoàn toàn khác.

### 15.2. Vì sao nên luôn viết DOCTYPE?

- Giảm rủi ro bố cục khác do quirks mode.
- Tạo kỳ vọng nhất quán cho tài liệu.
- Giúp ví dụ học tập và kiểm thử dễ dự đoán.

`<!doctype html>` không phải thẻ mở `html`, không có thẻ đóng và không phải metadata thay thế `<meta charset>`.

## 16. HTML parsing và XML parsing không giống nhau

HTML thường được gửi với kiểu nội dung `text/html` và phân tích theo **HTML parsing algorithm**.

XML/XHTML có cơ chế phân tích khác. Chỉ vì hai tài liệu đều dùng dấu `<` và `>` không có nghĩa luật xử lý sai lồng giống nhau.

### 16.1. Ví dụ một thẻ tự đóng

HTML:

```html
<br>
<img src="/images/diagram.png" alt="Sơ đồ luồng tài liệu">
```

`br` và `img` là **void elements** trong HTML; chúng không có thẻ đóng và không chứa nội dung con theo HTML.

Không nên viết:

```html
<div />
<p>Nội dung tiếp theo</p>
```

Trong HTML `text/html`, dấu gạch chéo tự đóng trên phần tử **không phải void** như `div` không có nghĩa `div` đã đóng theo kiểu XML. Nó có thể dẫn đến DOM lồng ghép khác ý định.

Viết rõ:

```html
<div></div>
<p>Nội dung tiếp theo</p>
```

### 16.2. `<br />` có dùng được trong HTML không?

`<br />` thường được HTML parser chấp nhận trên phần tử void `br`. Tuy nhiên, cách viết đó không làm toàn bộ tài liệu trở thành XHTML/XML.

Đối với bài học HTML, dùng `<br>` hoặc `<br />` một cách nhất quán theo quy ước dự án; quan trọng là hiểu sự khác nhau giữa **void elements** và phần tử có thẻ đóng.

### 16.3. Cần chú ý SVG/MathML

HTML có cơ chế xử lý **foreign content** khi gặp SVG hoặc MathML nhúng. Cách xử lý tên phần tử, namespace và cú pháp tự đóng có thể khác một phần so với phần tử HTML thông thường.

Ví dụ:

```html
<svg viewBox="0 0 100 100" aria-label="Hình tròn minh họa">
  <circle cx="50" cy="50" r="30" fill="none"></circle>
</svg>
```

Đây là nội dung SVG trong tài liệu HTML, không phải lý do để áp dụng cú pháp tự đóng kiểu XML cho mọi `div` hoặc `section`.

## 17. `template`: một vùng được phân tích nhưng chưa hiển thị như nội dung thường

`template` là ví dụ quan trọng để hiểu rằng **đã phân tích HTML không đồng nghĩa đã chèn mọi nút vào vùng tài liệu đang hiển thị**.

```html
<template id="card-template">
  <article class="card">
    <h2>Tên mẫu</h2>
    <p>Nội dung mẫu.</p>
  </article>
</template>
```

Nội dung trong `template` được phân tích vào một **DocumentFragment** chuyên biệt, có thể truy cập qua thuộc tính `content` của phần tử template.

### 17.1. Quan sát DOM

```js
const template = document.querySelector("#card-template");

if (template instanceof HTMLTemplateElement) {
  const article = template.content.querySelector("article");
  console.log(article?.tagName); // "ARTICLE"
}
```

Các phần tử trong `template.content` **không hiển thị như nội dung thường của trang** chỉ vì template có mặt trong source.

### 17.2. Dùng template để tạo nội dung khi cần

```html
<main id="cards">
  <h1>Danh sách thẻ</h1>
</main>

<template id="card-template">
  <article>
    <h2>Tên bài học</h2>
    <p>Mô tả bài học.</p>
  </article>
</template>
```

```js
const host = document.querySelector("#cards");
const template = document.querySelector("#card-template");

if (host && template instanceof HTMLTemplateElement) {
  const copy = template.content.cloneNode(true);
  host.append(copy);
}
```

Khi script chạy, nội dung được sao chép vào cây DOM đang hiển thị theo vị trí chèn.

**Giới hạn:** nếu JavaScript lỗi, nội dung chỉ tồn tại trong template **không phải đường dự phòng cho nội dung bắt buộc**. Hãy render thông tin cốt lõi trong HTML thường hoặc cung cấp liên kết/form máy chủ.

### 17.3. Một số mode và stack liên quan tới template

Tree builder có những quy tắc riêng cho `template` và **template insertion modes**. Chúng giúp trình duyệt xử lý các thẻ bên trong template đúng ngữ cảnh, thay vì chỉ thêm mọi thứ vào body đang hiển thị.

Bạn không cần học thuộc toàn bộ thuật toán để viết trang thông thường, nhưng nên nhớ **template.content là một vùng đặc biệt** khi truy vấn DOM.

## 18. Parser còn hoạt động khi JavaScript chạy

HTML parser có thể tạo DOM **từng phần** khi dữ liệu tài liệu đến. Script trong luồng HTML có thể chạy khi việc phân tích tài liệu chưa hoàn tất.

Ví dụ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>DOM đang được xây</title>
</head>
<body>
  <h1 id="first">Phần đầu</h1>

  <script>
    console.log(document.querySelector("#first") !== null);
    console.log(document.querySelector("#later") !== null);
  </script>

  <p id="later">Phần phía sau script.</p>
</body>
</html>
```

Với script nội tuyến cổ điển chạy đồng bộ theo luồng parser trong ví dụ này:

- `#first` **đã được parser tạo**, nên có thể tìm thấy.
- `#later` **chưa được phân tích tới**, nên chưa có tại thời điểm script chạy.

Kết quả minh họa:

```text
true
false
```

### 18.1. Vì sao cùng một selector có lúc tìm thấy, lúc không?

Selector không sai. **Thời điểm truy vấn** khác nhau.

Nếu truy vấn `#later` sau khi DOM đã được tạo đến đoạn đó, phần tử sẽ tồn tại.

### 18.2. Không cần cho mọi script chạy trong `head`

Một cách tổ chức khi có script cần DOM là đặt script cuối `body`, hoặc dùng `defer`/module phù hợp và sự kiện DOM readiness.

Ví dụ:

```html
<head>
  <meta charset="utf-8">
  <script src="/scripts/page.js" defer></script>
</head>
```

Script cổ điển từ tệp có `defer` được tải mà không chặn parser theo cách của script đồng bộ cổ điển, rồi thực thi sau khi tài liệu đã được phân tích, trước `DOMContentLoaded` theo quy tắc tương ứng.

### 18.3. Script chạy có thể thay đổi DOM mà parser đang xây

Ví dụ:

```html
<main>
  <p id="status">Đang khởi tạo.</p>

  <script>
    const status = document.querySelector("#status");
    if (status) status.textContent = "Đã đọc phần đầu DOM.";
  </script>
</main>
```

Script thay đổi nút đã có. Parser có thể tiếp tục tạo các phần sau của tài liệu.

DOM cuối cùng là kết quả của **cả parser lẫn thao tác JavaScript**, không nhất thiết phản ánh trực tiếp mọi chuỗi trong source.

## 19. Script cổ điển, `defer`, `async` và module ảnh hưởng thời điểm như thế nào?

| Kiểu script | Liên hệ tới việc phân tích HTML | Điều cần nhớ |
| --- | --- | --- |
| `<script src="app.js"></script>` cổ điển, không async/defer | Có thể **tạm dừng parser** tại vị trí script để tải/thực thi | Có thể chặn việc tạo DOM phía sau |
| `<script src="app.js" defer></script>` | Tải song song và chạy sau khi tài liệu đã phân tích, theo thứ tự phù hợp | Thích hợp cho mã cần DOM đã được tạo |
| `<script src="app.js" async></script>` | Tải song song; chạy khi sẵn sàng, thời điểm không bảo đảm theo thứ tự nguồn | Không dựa vào thứ tự so với DOM phía sau |
| `<script type="module" src="app.js"></script>` | Module thông thường có hành vi trì hoãn liên quan đến parsing | Có thể dùng DOM sau parsing theo cơ chế module; lưu ý dependency |
| `<script type="module" async src="app.js"></script>` | Module async có quy tắc riêng | Không trông chờ thứ tự theo source |

### 19.1. Cần nói đúng về “parser-blocking”

Một script cổ điển chạy đồng bộ khi parser gặp nó có thể **chặn tiến trình phân tích HTML**, vì parser cần đợi script hoàn tất trước khi tiếp tục.

Ngoài mạng tải script, **stylesheet có thể làm một số script phải chờ** trong những tình huống nhất định; vì vậy CSS gián tiếp ảnh hưởng thời điểm script và việc tiếp tục phân tích. Không nên nói đơn giản “mọi CSS luôn chặn parser” hoặc “CSS không bao giờ ảnh hưởng parser”.

### 19.2. `async` không bảo đảm DOM đã sẵn sàng

Nếu script async tải quá nhanh, nó có thể chạy khi phần sau tài liệu chưa được phân tích.

Đối với script cần các phần tử cụ thể, phải thiết kế theo sự kiện và thời điểm phù hợp. Không coi `async` là biến thể thay thế trực tiếp của `defer`.

### 19.3. JavaScript lỗi không nên phá nội dung nền tảng

Một bài học, biểu mẫu hoặc liên kết quan trọng nên có sẵn trong HTML khi khả thi. JavaScript chỉ bổ sung:

- Tương tác nâng cao.
- Xác thực và thông báo sớm ở phía client.
- Cập nhật dữ liệu động.
- Mở/đóng panel mà không mất ngữ nghĩa.

Nếu một script chặn parser bị lỗi mạng, trình duyệt vẫn có cơ chế xử lý lỗi để tiếp tục theo những quy tắc liên quan. Nhưng thời gian chờ và trải nghiệm người dùng có thể bị ảnh hưởng. Hãy tránh đặt quá nhiều tài nguyên đồng bộ cần thiết chỉ để hiển thị phần nội dung cốt lõi.

## 20. `DOMContentLoaded`, `load` và `readyState`

Khi kiểm tra quá trình xây DOM, ba khái niệm thường bị nhầm:

- **DOM đã phân tích xong**.
- **Tài nguyên hiển thị đã tải xong**.
- **Ứng dụng đã khởi tạo xong theo logic riêng**.

Chúng không nhất thiết xảy ra cùng lúc.

### 20.1. `DOMContentLoaded`

Sự kiện `DOMContentLoaded` được phát khi tài liệu HTML đã được phân tích và các script có cơ chế trì hoãn liên quan như script `defer` và module đã chạy theo quy tắc áp dụng.

Sự kiện này **không mặc định đợi mọi ảnh**, và cũng không được thiết kế để đợi toàn bộ script `async` trước khi xảy ra.

```js
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOM đã được phân tích theo mốc DOMContentLoaded.");
});
```

### 20.2. `load`

Sự kiện `load` trên window liên quan đến việc tài liệu và các tài nguyên phụ thuộc cần đợi đã tải xong theo quy tắc của trình duyệt. Với trang có nhiều ảnh, nó có thể đến **sau** `DOMContentLoaded`.

```js
window.addEventListener("load", () => {
  console.log("Mốc load của trang.");
});
```

Không nên dùng `load` chỉ để thêm listener cho một nút đã có trong DOM nếu không cần chờ ảnh hoặc tài nguyên khác; chờ quá lâu có thể làm mất khả năng tương tác sớm.

### 20.3. `document.readyState`

```js
console.log(document.readyState);
```

Các giá trị thông thường:

- `"loading"`: tài liệu còn đang trong giai đoạn tải/phân tích.
- `"interactive"`: tài liệu đã được phân tích nhưng một số công việc liên quan vẫn có thể chưa hoàn tất.
- `"complete"`: mốc tải hoàn chỉnh theo quy tắc tương ứng.

**Lưu ý tinh tế:** `interactive` có thể được thiết lập trước khi các script `defer`/module hoàn tất. Do đó, “readyState interactive” không đồng nghĩa với “mọi script khởi tạo ứng dụng đều đã xong”.

### 20.4. Khởi tạo khi DOM đã sẵn sàng, kể cả script tải muộn

Một mẫu an toàn khi chỉ cần DOM:

```js
function initializePage() {
  const button = document.querySelector("#show-help");
  if (!button) return;

  button.addEventListener("click", () => {
    console.log("Người dùng yêu cầu xem trợ giúp.");
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initializePage, {
    once: true
  });
} else {
  initializePage();
}
```

Mẫu này xử lý cả hai tình huống:

1. Script chạy **trước** khi parsing hoàn tất.
2. Script được chạy **sau** khi `DOMContentLoaded` đã xảy ra.

Cần tránh chỉ đăng ký listener `DOMContentLoaded` trong một script được tải muộn rồi giả định sự kiện sẽ xảy ra lần nữa.

## 21. Trình duyệt phân tích dần khi mạng chậm

HTML không cần đợi toàn bộ tệp tải xong mới bắt đầu được phân tích. Trong những điều kiện thông thường, trình duyệt có thể nhận một phần tài liệu, tạo token, xây DOM và hiển thị nội dung sớm.

```text
Thời điểm A:
  Nhận <!doctype>, <head>, <body>, <h1>
  → Có thể tạo DOM cho tiêu đề

Thời điểm B:
  Nhận <p> và vài đoạn nội dung
  → Cây DOM tiếp tục lớn lên

Thời điểm C:
  Nhận bảng, ảnh, cuối tài liệu
  → Tiếp tục xây cây và cập nhật hiển thị

Thời điểm D:
  Các tài nguyên liên quan hoàn tất
  → Các mốc load và trạng thái ứng dụng tiếp tục
```

Tốc độ vẽ thực tế còn phụ thuộc stylesheet, script, buffering, quy tắc trình duyệt và nhiều yếu tố khác; sơ đồ không bảo đảm mỗi phần HTML đều hiện lập tức.

### 21.1. Thiết kế giúp nội dung cốt lõi có sớm

- Đưa `h1`, mô tả chính và liên kết quan trọng vào HTML.
- Dùng `main`, `nav`, `header`, `footer` theo ý nghĩa.
- Có `form action method` thật khi biểu mẫu cần hoạt động bằng đường máy chủ.
- Đừng bắt người dùng chờ một bundle JavaScript lớn mới thấy được nội dung có thể viết trực tiếp trong HTML.
- Cung cấp `alt` có nghĩa cho ảnh mang thông tin và chữ thay thế khi tài nguyên không tải.
- Tránh chặn parsing bằng script đồng bộ không cần thiết.

### 21.2. DOM tiến dần không đồng nghĩa người dùng đã có toàn bộ dữ liệu

Nếu một thẻ `<table>` mới đến một nửa, việc script truy vấn số hàng tại thời điểm đó có thể cho kết quả chưa đầy đủ.

Nếu ứng dụng cần dữ liệu sau khi toàn bộ tài liệu được phân tích, hãy dùng mốc phù hợp thay vì chạy kiểm tra quá sớm.

## 22. Tải tài nguyên trước không đồng nghĩa đã tạo nút DOM

Trình duyệt có thể phát hiện và tải trước một số tài nguyên từ HTML nhờ cơ chế quét trước (*speculative/preload scanner*), trong khi parser chính chưa đến bước hoàn tất tạo DOM cho mọi phần tử.

Ví dụ:

```html
<link rel="stylesheet" href="/styles/site.css">
<script src="/scripts/app.js" defer></script>
<img src="/images/banner.jpg" alt="Ảnh minh họa bài học">
```

Trình duyệt có thể bắt đầu tải tài nguyên sớm theo các quy tắc và tối ưu của nó.

Đừng suy rằng:

> “Trong Network đã có request tới ảnh, nên `document.querySelector("img")` chắc chắn đã tìm được nút ấy ở cùng thời điểm.”

**Phát hiện URL để tải** và **tạo nút DOM hoàn chỉnh** là hai công việc liên quan nhưng khác nhau.

### 22.1. Kiểm thử thực tế

Mở DevTools:

- **Network**: xem thời gian bắt đầu request và kết thúc tải.
- **Elements**: xem cây DOM hiện tại.
- **Performance**: quan sát những mốc phân tích, script và rendering khi cần.
- **Console**: kiểm tra DOM ở những điểm thời gian có chủ đích.

Không kết luận toàn bộ thuật toán parser chỉ bằng thứ tự các dòng request xuất hiện trong Network.

## 23. `document.write()`: vì sao không nên dựa vào để tạo tài liệu hiện đại?

Trong một số trường hợp gắn với parsing HTML, `document.write()` có thể chèn văn bản vào luồng mà parser xử lý. Điều này khiến script và tokenizer/tree builder ảnh hưởng qua lại rất mạnh.

Ví dụ khái niệm:

```html
<script>
  document.write("<p>Nội dung được chèn vào luồng tài liệu.</p>");
</script>
```

Tuy vậy, `document.write()` có nhiều rủi ro:

- Có thể chặn hoặc làm thay đổi parsing.
- Hành vi phụ thuộc thời điểm gọi.
- Có thể gây mất nội dung tài liệu nếu dùng sai sau khi tải.
- Có thể bị trình duyệt xử lý đặc biệt hoặc bỏ qua trong một số tình huống.
- Tạo nguy cơ chèn HTML không tin cậy/XSS nếu dữ liệu đầu vào không được bảo vệ.
- Gây khó khăn khi muốn trang hoạt động ổn định dưới mạng chậm.

### 23.1. Thay thế bằng DOM API

Nếu cần thêm **văn bản**:

```js
const container = document.querySelector("#messages");

if (container) {
  const paragraph = document.createElement("p");
  paragraph.textContent = "Nội dung bổ sung.";
  container.append(paragraph);
}
```

Nếu cần hiển thị dữ liệu người dùng, ưu tiên `textContent` thay vì tự nối HTML thô.

Nếu cần tạo một cấu trúc, dùng `createElement`, `append`, template an toàn hoặc cơ chế render đáng tin cậy của ứng dụng. Nhưng khi thông tin là **thiết yếu**, hãy cân nhắc render từ máy chủ trong HTML ban đầu để giảm phụ thuộc script.

## 24. `innerHTML` và fragment parsing: có khác document parsing không?

Khi chạy:

```js
const host = document.querySelector("#host");

if (host) {
  host.innerHTML = "<p>Được tạo từ chuỗi HTML.</p>";
}
```

Trình duyệt dùng một cơ chế **HTML fragment parsing** phù hợp với ngữ cảnh của phần tử chứa, thay vì luôn phân tích chuỗi như một tài liệu độc lập bắt đầu từ `<!doctype html>`.

### 24.1. Ngữ cảnh ảnh hưởng kết quả

Một chuỗi chứa `<tr><td>...` không thể được hiểu như một bảng hoàn chỉnh trong mọi context giống hệt nhau. Parsing fragment có quy tắc gắn với **context element** như `table`, `tbody` hoặc `div`.

Đó là lý do không nên nghĩ rằng:

> “Cứ có cùng chuỗi thẻ là sẽ ra cùng cấu trúc DOM, bất kể nó được chèn vào đâu.”

### 24.2. DOMParser và kiểu nội dung

JavaScript có thể tạo một tài liệu tách biệt bằng `DOMParser`:

```js
const parser = new DOMParser();

const doc = parser.parseFromString(
  "<!doctype html><title>Ví dụ</title><p>Xin chào</p>",
  "text/html"
);

console.log(doc.body.querySelector("p")?.textContent);
```

Đối với `"text/html"`, trình duyệt áp dụng parsing HTML. Với các kiểu XML phù hợp, có quy tắc parsing khác; lỗi cú pháp XML có thể được biểu diễn khác và không tuân theo cơ chế phục hồi của HTML.

### 24.3. Vì sao cần cảnh giác với `innerHTML`?

Ví dụ không an toàn:

```js
const message = userProvidedText;

// Không nên thực hiện với dữ liệu không tin cậy.
host.innerHTML = "<p>" + message + "</p>";
```

Dữ liệu người dùng có thể bị parser hiểu như **markup** và tạo phần tử/thuộc tính ngoài ý định, dẫn đến XSS.

Nếu mục tiêu là hiển thị **văn bản**, dùng:

```js
const paragraph = document.createElement("p");
paragraph.textContent = userProvidedText;
host.replaceChildren(paragraph);
```

Nếu ứng dụng thực sự cần nhập HTML phong phú từ một nguồn không tin cậy, cần quy trình làm sạch/kiểm soát phù hợp với chính sách bảo mật; không thể coi một chuỗi đã qua tokenizer là an toàn.

## 25. View Source và Elements cho bạn hai góc nhìn khác nhau

Khi kiểm tra HTML, hãy phân biệt:

| Công cụ | Thường cho thấy | Dùng để làm gì? |
| --- | --- | --- |
| **View Page Source** | Chuỗi nguồn của tài liệu được trả về | Xem tác giả/máy chủ đã gửi gì |
| **DevTools Elements** | DOM hiện tại sau parsing và các thay đổi của script | Xem trình duyệt đang có cấu trúc nào |
| **Console DOM API** | Các nút, thuộc tính, quan hệ ở thời điểm truy vấn | Kiểm tra selector, children, text |
| **Accessibility panel** | Role/name/state và quan hệ trợ năng được phơi bày | Kiểm tra ngữ nghĩa với công nghệ hỗ trợ |
| **Network** | Các request, phản hồi, thời điểm tài nguyên | Kiểm tra tải chậm/lỗi tài nguyên |

### 25.1. Một bài thử nhanh

Tạo trang:

```html
<!doctype html>
<title>Kiểm tra DOM</title>
<table>
  <tr>
    <td>Một</td>
  </tr>
</table>
```

Mở **View Source**: không thấy `tbody` trong HTML đã viết.

Mở **Elements**: có thể thấy `html`, `head`, `body` và `tbody` do parser tạo.

Trong Console:

```js
console.log(document.querySelector("tbody") !== null);
console.log(document.querySelectorAll("table > tr").length);
console.log(document.querySelectorAll("table > tbody > tr").length);
```

Kết quả điển hình:

```text
true
0
1
```

Nếu kết quả khác, kiểm tra tệp đã lưu, môi trường đang chạy, script có sửa DOM hay không và cấu trúc thực tế trong Elements.

### 25.2. Serialize DOM không đồng nghĩa lấy lại đúng source

```js
console.log(document.documentElement.outerHTML);
```

Đoạn này trả về một **chuỗi HTML được serialize từ DOM**, không phải bản sao byte-for-byte của phản hồi gốc. Nó có thể bao gồm các phần tử do parser tạo, loại bỏ cách viết thuộc tính ban đầu hoặc phản ánh những thay đổi từ JavaScript.

Nếu cần so sánh nguồn và kết quả, hãy lưu chúng như **hai loại dữ liệu khác nhau**.

## 26. Hệ quả đối với ngữ nghĩa và khả năng tiếp cận

HTML parser phục hồi được nhiều lỗi **không bảo đảm trải nghiệm đã đúng**.

### 26.1. Cây DOM là nền cho quan hệ heading và landmark

Ví dụ trang đúng:

```html
<main>
  <h1>Hướng dẫn biểu mẫu</h1>
  <section aria-labelledby="fields-heading">
    <h2 id="fields-heading">Các trường cần điền</h2>
    <p>Họ tên và email là thông tin bắt buộc.</p>
  </section>
</main>
```

Cấu trúc DOM có ý nghĩa giúp công nghệ hỗ trợ xác định vùng chính, tiêu đề và quan hệ nội dung.

Nếu phần tử bị đóng ngầm hoặc lồng sai khiến nội dung ra ngoài vùng mong muốn, kết quả có thể khác kỳ vọng của người viết. Dù parser vẫn tạo được DOM, hãy kiểm tra cấu trúc cuối cùng.

### 26.2. Bảng có cấu trúc đúng giúp hiểu dữ liệu

```html
<table>
  <caption>Tình trạng tài nguyên</caption>
  <thead>
    <tr>
      <th scope="col">Tài nguyên</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Tài liệu học</th>
      <td>Đã cập nhật</td>
    </tr>
  </tbody>
</table>
```

Không dùng bảng như một công cụ bố cục rồi đặt văn bản sai vị trí để chờ foster parenting. Cấu trúc rõ giúp screen reader duyệt theo hàng/cột.

### 26.3. Form cần nhãn và quan hệ đúng

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Đăng ký</button>
</form>
```

Ngay cả khi mạng chậm hoặc JavaScript lỗi, HTML vẫn thể hiện **nhãn, trường, hành động gửi**. Máy chủ cần triển khai endpoint thật, kiểm tra dữ liệu và trả thông báo lỗi phù hợp.

### 26.4. Không dùng việc “trình duyệt vẫn hiển thị” làm tiêu chí QA duy nhất

Một trang có thể trông đúng bằng mắt nhưng:

- `label for` trỏ sai `id`.
- `main` bị lồng sai vị trí.
- Bảng không có header/caption.
- Menu có phần tử focusable nằm trong vùng ẩn.
- DOM bị thay đổi ngoài ý định bởi script.
- Nội dung quan trọng chỉ tồn tại trong `template` hoặc được script sinh ra sau khi tải.

Cần thử cả **source, DOM, accessibility tree và đường sử dụng thực tế**.

## 27. Ví dụ tổng hợp: trang kiến thức vẫn đọc được khi tài nguyên lỗi

Trang này chủ ý dùng HTML đủ rõ ràng để:

1. Tokenizer/tree builder tạo quan hệ phần tử dễ đoán.
2. Có heading, landmark, bảng và form mang ngữ nghĩa.
3. Không cần script chỉ để hiển thị nội dung chính.
4. Khi ảnh lỗi, người dùng vẫn có `alt` và mô tả bằng chữ.
5. Nếu CSS lỗi, nội dung theo thứ tự DOM vẫn đọc được.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trình phân tích HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Ví dụ tokenizer, tree builder và DOM.">
  <link rel="stylesheet" href="/styles/lesson.css">
</head>

<body>
  <a href="#lesson">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main id="lesson">
    <h1>Tokenizer và tree builder</h1>

    <p>
      Tokenizer nhận diện cú pháp; tree builder xây cây DOM.
      Hai bước cùng tạo cấu trúc tài liệu mà script và
      công nghệ hỗ trợ có thể sử dụng.
    </p>

    <figure>
      <img
        src="/images/html-parse-diagram.svg"
        alt="Luồng từ ký tự qua tokenizer, tree builder tới DOM"
        width="640"
        height="240">

      <figcaption>
        Luồng cơ bản: ký tự → token → nút và quan hệ DOM.
      </figcaption>
    </figure>

    <section aria-labelledby="compare-heading">
      <h2 id="compare-heading">So sánh nhiệm vụ</h2>

      <table>
        <caption>Hai thành phần của trình phân tích HTML</caption>
        <thead>
          <tr>
            <th scope="col">Thành phần</th>
            <th scope="col">Công việc chính</th>
          </tr>
        </thead>

        <tbody>
          <tr>
            <th scope="row">Tokenizer</th>
            <td>Nhận diện token từ luồng ký tự.</td>
          </tr>
          <tr>
            <th scope="row">Tree builder</th>
            <td>Chèn nút vào cây DOM theo ngữ cảnh.</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section aria-labelledby="quiz-heading">
      <h2 id="quiz-heading">Tự kiểm tra</h2>

      <form action="/bai-tap/kiem-tra" method="post">
        <fieldset>
          <legend>
            Thành phần nào quyết định vị trí của nút trong DOM?
          </legend>

          <label>
            <input
              type="radio"
              name="answer"
              value="tokenizer"
              required>
            Tokenizer
          </label>

          <label>
            <input
              type="radio"
              name="answer"
              value="tree-builder">
            Tree builder
          </label>
        </fieldset>

        <button type="submit">Gửi câu trả lời</button>
      </form>

      <p>
        Khi không gửi được, hãy đọc lại
        <a href="/bai-hoc/html-parsing">hướng dẫn phân tích HTML</a>.
      </p>
    </section>
  </main>

  <footer>
    <p>Tài liệu minh họa cho học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 27.1. Điều ví dụ đảm bảo bằng HTML

- Có `<!doctype html>`, `html lang`, `head` và `body` rõ ràng.
- Có `main`, heading, `section`, `nav`, `footer` theo vai trò.
- Bảng dùng `caption`, `thead`, `tbody` và `th scope`.
- Form có `fieldset`/`legend`, radio và nút submit thực.
- Ảnh có `alt` và `figcaption`.
- Không phụ thuộc JavaScript để sinh nội dung chính.

### 27.2. Điều ví dụ **không tự thực hiện**

- Đường dẫn `/styles/lesson.css` và `/images/html-parse-diagram.svg` là tài nguyên minh họa; website thật phải triển khai.
- `/bai-tap/kiem-tra` cần xử lý ở máy chủ, kiểm tra câu trả lời và phản hồi đúng.
- HTML không tự tạo endpoint hay chấm điểm.
- Nếu hình không tải, mô tả alt ngắn không thay thế một sơ đồ phức tạp; khi thông tin của hình là thiết yếu, cần mô tả chi tiết bằng văn bản tương đương.
- Ví dụ không cam kết rằng CSS luôn tải trước khi người dùng thấy nội dung; tốc độ thực tế còn phụ thuộc trình duyệt và mạng.

### 27.3. Kiểm thử khi CSS/ảnh bị chặn

1. Mở DevTools → Network và chặn tệp CSS/ảnh.
2. Tải lại trang.
3. Kiểm tra nội dung `h1`, bảng và form vẫn có thể đọc và thao tác.
4. Kiểm tra ảnh lỗi không làm mất toàn bộ thông tin cốt lõi.
5. Dùng Tab tới liên kết và radio/nút gửi.
6. Xem Elements: cấu trúc DOM vẫn đúng, bất kể lớp trình bày chưa có.

## 28. Những nhầm lẫn phổ biến

**“Tokenizer tạo trực tiếp các thẻ DOM.”** Không đầy đủ. Tokenizer tạo token; tree builder sử dụng chúng để xây cây.

**“Tree builder chỉ cần thêm thẻ theo thứ tự xuất hiện.”** Không. Nó dùng insertion mode, stack phần tử đang mở, quy tắc đóng ngầm và xử lý lỗi theo ngữ cảnh.

**“Thẻ đóng cũng có một DOM node.”** Không. Thẻ đóng là token yêu cầu thay đổi trạng thái xây cây.

**“Source không có `tbody` nên DOM không thể có `tbody`.”** Sai. Tree builder có thể tạo `tbody` ngầm khi phân tích tài liệu HTML.

**“Nếu mã source có `div` trong `p`, DOM chắc cũng thế.”** Sai. `p` có thể bị đóng ngầm trước `div`.

**“Mọi cặp thẻ thiếu đóng đều tự động được sửa giống nhau.”** Sai. Các loại phần tử và ngữ cảnh có quy tắc riêng.

**“HTML parser chỉ chạy sau khi toàn bộ tài liệu tải xong.”** Sai. Parsing có thể tiến dần khi dữ liệu đến.

**“Một request ảnh đã xuất hiện trong Network nghĩa là nút `img` chắc chắn đã có trong DOM.”** Không nhất thiết; phát hiện tài nguyên và xây nút là hai hoạt động khác nhau.

**“`async` script được bảo đảm chạy sau khi body đã phân tích.”** Không. Thời điểm thực thi script async phụ thuộc việc tải và điều kiện liên quan.

**“`DOMContentLoaded` là lúc mọi ảnh và API đều đã tải xong.”** Không. Nó là mốc liên quan parsing và các script có quy tắc trì hoãn tương ứng.

**“`document.readyState="interactive"` nghĩa là mọi module và script defer đã chạy xong.”** Không nhất thiết.

**“DOCTYPE là phần tử đầu tiên của `html`.”** Không. Nó được biểu diễn dưới dạng `DocumentType` thuộc tài liệu, không phải thẻ con HTML thông thường.

**“`<div />` giống thẻ tự đóng XML trong HTML.”** Không. Với phần tử HTML không phải void, cách viết này không đóng như dự đoán.

**“`innerHTML` tạo cây giống parser document trong mọi ngữ cảnh.”** Không. Nó liên quan đến fragment parsing theo context.

**“`innerHTML` an toàn vì trình duyệt đã parse chuỗi.”** Không. HTML parser có thể tạo markup nguy hiểm từ dữ liệu không tin cậy.

**“DevTools Elements hiển thị y nguyên HTML do máy chủ gửi.”** Không. Nó hiển thị DOM, có thể đã được parser sửa và script thay đổi.

**“Parser sửa lỗi thì source vẫn đạt chuẩn.”** Không. Phục hồi để hiển thị không đồng nghĩa source hợp lệ hoặc có ngữ nghĩa đúng.

**“Nếu màn hình nhìn đúng, accessibility tree cũng đúng.”** Không. Quan hệ heading, bảng, nhãn và các trạng thái có thể vẫn sai.

**“`template` là cách an toàn để cung cấp nội dung khi JavaScript lỗi.”** Không nếu nội dung thiết yếu chỉ nằm trong template và không có đường dự phòng.

## 29. Bài tập thực hành

### Bài 1: Nhận diện vai trò của tokenizer và tree builder

Cho:

```html
<p class="intro">Học <strong>HTML</strong>.</p>
```

Hãy liệt kê các **loại token chính** xuất hiện và giải thích thành phần nào quyết định `strong` trở thành con của `p`.

### Bài 2: Dự đoán DOM khi bỏ phần tử khung

Cho:

```html
<!doctype html>
<title>Trang ngắn</title>
<h1>Bài học</h1>
<p>Xin chào</p>
```

Hãy phác thảo cấu trúc `html`, `head`, `body` mà trình duyệt tạo ra. Có nên viết đầy đủ các thẻ cấu trúc trong tài liệu học tập không? Vì sao?

### Bài 3: Thẻ `p` bị đóng ngầm

Cho:

```html
<p>Phần một<div>Phần hai</div>Phần ba
```

Hãy dự đoán quan hệ của `p` và `div` trong DOM, rồi viết lại thành HTML có cấu trúc đúng và dễ đọc.

### Bài 4: `tbody` không có trong source

Cho:

```html
<table>
  <tr><td>A</td></tr>
  <tr><td>B</td></tr>
</table>
```

1. Một phần tử trung gian nào có thể xuất hiện trong DOM?
2. Selector `table > tr` có khớp các hàng không?
3. Viết hai selector tìm các hàng theo cấu trúc thực.
4. Vì sao nên viết rõ `tbody` trong ví dụ giảng dạy?

### Bài 5: Phân biệt tokenizer state và insertion mode

Hãy ghép:

- `Data state`.
- `RCDATA state`.
- `in body`.
- `in table`.

với **tokenizer** hoặc **tree builder**. Nêu một nhiệm vụ của mỗi nhóm.

### Bài 6: Dấu nhỏ hơn và character reference

Cho:

```html
<p>5 &lt; 10 và A &amp; B.</p>
```

Trong DOM, `textContent` của `p` là chuỗi nào? Vì sao `&lt;` không tạo thẻ mới?

### Bài 7: Kịch bản script chạy giữa tài liệu

Cho:

```html
<h1 id="first">Đầu</h1>
<script>
  console.log(document.querySelector("#last"));
</script>
<p id="last">Cuối</p>
```

Trong trường hợp script nội tuyến cổ điển chạy đồng bộ theo parser, kết quả truy vấn thường là gì? Đề xuất hai cách tổ chức script để truy cập `#last` sau khi parsing.

### Bài 8: So sánh `defer` và `async`

Một script cần đọc toàn bộ danh sách `li` có trong source. Giải thích:

1. Vì sao dùng `async` mà truy vấn ngay có thể cho kết quả không ổn định?
2. Khi nào `defer` trên script cổ điển từ tệp phù hợp?
3. Khi nào cần lắng nghe `DOMContentLoaded` hoặc kiểm tra `readyState`?

### Bài 9: Đọc View Source và Elements

Source chỉ có:

```html
<!doctype html>
<title>Ví dụ</title>
<table><tr><td>10</td></tr></table>
```

Trong Elements xuất hiện `html`, `head`, `body`, `tbody`. Hãy giải thích vì sao không có mâu thuẫn và nêu phương pháp kiểm tra DOM bằng Console.

### Bài 10: Sửa mã tự đóng sai

Cho:

```html
<section />
<p>Giới thiệu</p>
```

Tại sao `<section />` có thể gây DOM khác ý định trong HTML? Viết lại một phiên bản đóng đúng.

### Bài 11: Dữ liệu không tin cậy và `innerHTML`

Một ứng dụng nhận bình luận từ form rồi chạy:

```js
const comment = requestComment;
host.innerHTML = "<p>" + comment + "</p>";
```

Hãy giải thích rủi ro khi browser parse chuỗi, và viết cách hiển thị bình luận như **văn bản** an toàn hơn.

### Bài 12: Parser và bảng có ghi chú sai chỗ

Cho:

```html
<table>Ghi chú<tr><td>A</td></tr></table>
```

Giải thích vì sao văn bản “Ghi chú” có thể xuất hiện **bên ngoài `table`** trong DOM, rồi viết lại HTML có ghi chú và caption đúng nghĩa.

### Bài 13: `template` và progressive enhancement

Một trang đặt **toàn bộ hướng dẫn bắt buộc** chỉ trong `<template>` rồi chờ JavaScript clone nội dung. Nếu script tải lỗi, điều gì xảy ra? Hãy đề xuất cách thiết kế vẫn đọc được nội dung chính.

### Bài 14: Kiểm tra thời điểm tải

Lập bảng ngắn phân biệt ba mốc:

- Parser đang chạy.
- `DOMContentLoaded`.
- `load`.

Nêu một việc phù hợp với mỗi mốc và ít nhất một việc không nên mặc định chờ tới `load`.

### Bài 15: Khả năng tiếp cận và DOM cuối cùng

Một form có `label` nhưng `for` trỏ sai ID, bảng không có `th`, và phần tử `p` chứa `div` bị parser tách ra. Những vấn đề nào là lỗi ngữ nghĩa hoặc cấu trúc dù trang vẫn hiển thị? Nêu các bước kiểm tra.

## 30. Đáp án tham khảo

### Đáp án bài 1

Các token khái niệm gồm:

```text
Start tag p (class="intro")
Character tokens "Học "
Start tag strong
Character tokens "HTML"
End tag strong
Character token "."
End tag p
EOF
```

Tokenizer tạo token; **tree builder** quyết định `strong` là con của `p` và gắn nút văn bản vào đúng phần tử.

### Đáp án bài 2

Cây giản lược:

```text
#document
├── doctype html
└── html
    ├── head
    │   └── title → "Trang ngắn"
    └── body
        ├── h1 → "Bài học"
        └── p → "Xin chào"
```

Nên viết rõ `html lang`, `head`, `body` trong tài liệu học tập để dễ nhìn cấu trúc và gắn metadata phù hợp. DOM có thể có những phần tử do parser tự tạo dù source không viết.

### Đáp án bài 3

`p` thường được đóng trước `div`. Hai phần tử không có quan hệ cha–con như source gợi ý.

Viết lại:

```html
<p>Phần một</p>
<div>Phần hai</div>
<p>Phần ba</p>
```

Nếu đây đều là đoạn văn, có thể thay `div` bằng `p` thứ hai cho đúng ngữ nghĩa.

### Đáp án bài 4

1. `tbody` có thể được tree builder tạo ngầm.
2. `table > tr` thường không khớp vì `tr` nằm trong `tbody`.
3. Có thể dùng `table > tbody > tr` hoặc `table tr` theo mức độ cụ thể cần thiết.
4. Viết `tbody` giúp mã dễ đọc, cấu trúc bảng rõ và tránh hiểu nhầm khi chọn phần tử.

### Đáp án bài 5

- **Tokenizer:** `Data state` và `RCDATA state`. Chúng quyết định cách nhận diện ký tự thành token, ví dụ `&amp;` trong ngữ cảnh phù hợp.
- **Tree builder:** `in body` và `in table`. Chúng quyết định tạo nút và chèn ở đâu theo cấu trúc hiện hành.

Hai bộ trạng thái có liên hệ nhưng không đồng nhất.

### Đáp án bài 6

```text
5 < 10 và A & B.
```

Tokenizer phân giải các character references thành ký tự văn bản. Ký tự `<` sinh từ `&lt;` không bị đem đi phân tích lại như một dấu mở thẻ HTML.

### Đáp án bài 7

Kết quả thường là `null` vì `#last` chưa được tree builder tạo khi script đồng bộ ở giữa tài liệu chạy.

Hai cách:

1. Đưa script tới cuối `body` sau `#last`.
2. Dùng script ngoài với `defer` hoặc chờ mốc DOM thích hợp như `DOMContentLoaded`.

### Đáp án bài 8

- `async` có thể chạy khi tệp tải xong trước lúc parser tới cuối trang, nên các `li` phía sau chưa chắc đã có.
- `defer` phù hợp với script cổ điển từ tệp cần DOM sau parsing nhưng không muốn chặn parser như script đồng bộ.
- Dùng `DOMContentLoaded` hoặc mẫu kiểm tra `readyState` khi script có thể được tải/thực thi ở thời điểm không chắc và cần truy cập DOM đã hoàn tất.

### Đáp án bài 9

View Source phản ánh source; Elements phản ánh DOM. Parser HTML có thể tạo `html`, `head`, `body` và `tbody`.

Kiểm tra:

```js
console.log(document.querySelector("tbody") !== null);
console.log(document.querySelectorAll("table > tbody > tr").length);
console.log(document.documentElement.outerHTML);
```

Hai dòng đầu cho biết cấu trúc DOM; dòng cuối serialize `html` hiện tại, không phải bản sao source gốc.

### Đáp án bài 10

`section` không phải void element. Dấu gạch chéo tự đóng không tự đóng `section` theo kiểu XML khi xử lý `text/html`.

Viết:

```html
<section></section>
<p>Giới thiệu</p>
```

Hoặc đặt nội dung vào trong section bằng thẻ đóng tường minh:

```html
<section>
  <p>Giới thiệu</p>
</section>
```

### Đáp án bài 11

`innerHTML` khiến browser parse chuỗi thành markup. Nếu bình luận chứa thẻ hoặc thuộc tính nguy hiểm, ứng dụng có thể tạo DOM trái ý định và gặp XSS.

Cách an toàn khi chỉ cần văn bản:

```js
const paragraph = document.createElement("p");
paragraph.textContent = comment;
host.replaceChildren(paragraph);
```

Không dùng parser HTML cho dữ liệu thuần văn bản nếu không cần.

### Đáp án bài 12

HTML table có insertion mode và quy tắc **foster parenting**; văn bản không hợp lệ ở một số vị trí trong table có thể được đưa tới vị trí trước table trong DOM.

Viết đúng:

```html
<p>Ghi chú về dữ liệu bên dưới.</p>

<table>
  <caption>Bảng minh họa</caption>
  <tbody>
    <tr>
      <td>A</td>
    </tr>
  </tbody>
</table>
```

Nếu chú thích mô tả chính bảng, `caption` là vị trí phù hợp hơn việc đặt text trần trực tiếp trong `table`.

### Đáp án bài 13

Nội dung trong `template.content` không được hiển thị như phần tài liệu thường. Nếu script lỗi, người dùng có thể không đọc được hướng dẫn bắt buộc.

Nên render nội dung cốt lõi trực tiếp trong HTML bằng heading và đoạn văn, rồi dùng template/JavaScript cho những bản sao hoặc chức năng bổ sung. Nếu cần dữ liệu máy chủ, trang nền phải có liên kết hoặc form hoạt động để lấy nội dung thiết yếu.

### Đáp án bài 14

| Mốc | Ý nghĩa | Việc phù hợp |
| --- | --- | --- |
| Parser đang chạy | DOM có thể mới xây một phần | Hiển thị nội dung đầu trang, phát hiện tài nguyên |
| `DOMContentLoaded` | Tài liệu đã phân tích; các script có cơ chế trì hoãn tương ứng đã chạy | Khởi tạo tương tác dựa trên DOM |
| `load` | Các tài nguyên liên quan cần đợi cho mốc load đã hoàn tất | Công việc thực sự phụ thuộc vào ảnh/tài nguyên tải đầy đủ |

Không nên chờ `load` chỉ để gắn listener cho nút sẵn có vì ảnh chậm có thể trì hoãn không cần thiết.

### Đáp án bài 15

- `label for` sai làm trường thiếu tên liên kết đúng.
- Bảng thiếu `th` khiến quan hệ header và ô dữ liệu khó hiểu.
- `p` chứa `div` sẽ bị parser sửa quan hệ DOM; CSS/script có thể không chọn được phần tử như ý định.

Cần:

1. Kiểm tra HTML validator.
2. So sánh View Source và Elements.
3. Dùng Console kiểm tra quan hệ `parentElement`/`querySelector`.
4. Dùng Accessibility panel kiểm tra label, role, cấu trúc bảng và heading.
5. Thử bàn phím, zoom, trình đọc màn hình nếu có.

## 31. Checklist trước khi xuất bản bài HTML

1. **Mã hóa:** tài liệu dùng UTF-8 nhất quán và có `meta charset` phù hợp?
2. **DOCTYPE:** có `<!doctype html>` để tránh quirks mode không mong muốn?
3. **Cấu trúc:** `html lang`, `head`, `body`, `main` được đặt rõ ràng?
4. **Thẻ:** các phần tử không phải void có thẻ đóng đúng?
5. **Lồng ghép:** có `div`, `section` hoặc phần tử không phù hợp nằm trong `p` không?
6. **Danh sách:** `ul`/`ol` chứa các `li` hợp lệ và rõ ràng?
7. **Bảng:** có `caption`, `thead`/`tbody` khi phù hợp, `th` và `scope` cần thiết?
8. **Tokenizer:** dữ liệu văn bản/attribute có được escape đúng ngữ cảnh?
9. **Script/style:** nội dung nhúng có được xử lý an toàn để không bị chuỗi thẻ kết thúc phá vỡ?
10. **DOM:** đã so sánh Elements với source ở các vùng có lỗi parser?
11. **Parser repair:** có dựa vào trình duyệt tự đóng `p` hoặc tự thêm `tbody` mà quên ý định source không?
12. **CSS selectors:** selector có khớp quan hệ cha–con trong DOM thực tế không?
13. **JavaScript:** script có chạy trước khi phần tử cần truy vấn được tạo không?
14. **Async/defer:** lựa chọn thuộc tính script có phù hợp với phụ thuộc DOM và thứ tự chạy không?
15. **DOMContentLoaded:** có dùng mốc khởi tạo phù hợp, tránh chờ `load` vô lý?
16. **Template:** nội dung thiết yếu có bị cất duy nhất trong `template` không?
17. **Fragment parsing:** có hiểu `innerHTML` phụ thuộc ngữ cảnh và không an toàn với dữ liệu không tin cậy?
18. **Nguồn dữ liệu:** ứng dụng có dùng `textContent` khi cần hiển thị văn bản không?
19. **Accessibility:** heading, landmark, bảng, nhãn form và tên nút có đúng trong DOM cuối cùng?
20. **Ảnh:** có `alt` phù hợp và thông tin quan trọng không chỉ nằm trong ảnh?
21. **Mạng chậm:** nội dung và đường thao tác cốt lõi có sẵn trước script nặng?
22. **Tài nguyên lỗi:** CSS, ảnh, JavaScript không tải thì trang còn hữu ích?
23. **Form:** `action`/`method` và endpoint máy chủ có thực sự xử lý, kiểm tra và phản hồi?
24. **Network/Elements:** đã xem cả thời điểm request và DOM thay vì đồng nhất hai thứ?
25. **Validation:** đã kiểm tra cấu trúc HTML, không chỉ thấy trang “có hiển thị”?
26. **Điều kiện thực tế:** đã thử màn hình nhỏ, bàn phím, zoom và một tổ hợp trợ năng phù hợp?
27. **Trạng thái sau lỗi:** có phân biệt HTML source, DOM sau parser và DOM sau khi JavaScript thay đổi?

## 32. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Parsing HTML documents:** https://html.spec.whatwg.org/multipage/parsing.html
- **WHATWG HTML Living Standard — The HTML syntax:** https://html.spec.whatwg.org/multipage/syntax.html
- **MDN — How browsers work:** https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/How_browsers_work
- **MDN — Document Object Model (DOM):** https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model
- **MDN — `DOMContentLoaded`:** https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event
- **MDN — HTML `<template>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template
- **MDN — `DOMParser.parseFromString()`:** https://developer.mozilla.org/en-US/docs/Web/API/DOMParser/parseFromString

Các nguồn này giúp tra cứu thuật toán chuẩn và giải thích các quy tắc thường gặp. Không cần học thuộc mọi trạng thái tokenizer hoặc insertion mode khi mới bắt đầu; quan trọng là hiểu cách chúng phối hợp và **kiểm tra cây DOM thật thay vì suy đoán từ source**.

**Ghi nhớ:** Tokenizer biến luồng ký tự HTML thành các token cú pháp; tree builder dùng token, trạng thái chèn và ngữ cảnh phần tử đang mở để **tạo cây DOM**. Parser có thể thêm phần tử ngầm, đóng thẻ sớm hoặc di chuyển nội dung sai vị trí theo quy tắc phục hồi. JavaScript và quá trình tải tài nguyên có thể đan xen với parsing, nên DOM là cấu trúc **được xây theo thời gian**, không phải ảnh tĩnh của source. Hãy viết HTML rõ ràng, kiểm tra nguồn và DOM cuối cùng, và giữ nội dung cốt lõi có ngữ nghĩa ngay trong HTML để người dùng vẫn đọc và thao tác được khi mạng chậm hoặc tài nguyên gặp lỗi.
