# Phân biệt mã nguồn tài liệu với DOM sau khi trình duyệt xử lý

Khi mở một trang web, bạn có thể thấy mã HTML trong **View Page Source** khác với cấu trúc hiển thị ở tab **Elements** của công cụ dành cho nhà phát triển (DevTools). Đây là hiện tượng bình thường: trình duyệt không sử dụng trực tiếp chuỗi HTML để tương tác với trang, mà phân tích chuỗi đó thành một **cây đối tượng** gọi là **Document Object Model (DOM)**. Cây này còn có thể thay đổi sau khi trang đã tải.

Bài học thuộc chương **Nền tảng HTML** của học phần **WEB_HTML**. Mục tiêu là hiểu sự khác nhau giữa mã nguồn, cây DOM và kết quả hiển thị; từ đó viết HTML có ngữ nghĩa, dễ tiếp cận và kiểm tra đúng lỗi khi trình duyệt tự sửa cấu trúc hoặc JavaScript cập nhật nội dung.

## 1. Hai khái niệm cần tách bạch

**Mã nguồn tài liệu HTML (HTML source)** là chuỗi văn bản HTML được truyền đến trình duyệt (chẳng hạn trong phản hồi HTTP) hoặc được đọc từ một tệp `.html`. Chuỗi này chứa khai báo, thẻ, thuộc tính, văn bản, ký tự tham chiếu, khoảng trắng và các đoạn chú thích đúng như nội dung đầu vào. Ở góc độ lập trình, đó là **đầu vào của quá trình phân tích HTML**.

**DOM (Document Object Model)** là mô hình đối tượng dạng cây mà trình duyệt xây dựng khi phân tích tài liệu. Mỗi phần tử HTML tạo ra một đối tượng thuộc loại **Element**; văn bản nằm trong các đối tượng **Text**; chú thích là **Comment**; toàn bộ cây thuộc về một đối tượng **Document**. JavaScript có thể truy vấn, thêm, xóa hoặc sửa các nút (node) này trong lúc trang hoạt động.

| Góc nhìn | Mã nguồn HTML | DOM tại một thời điểm |
| --- | --- | --- |
| Bản chất | Chuỗi ký tự/byte được giải mã thành văn bản | Cây các đối tượng có quan hệ cha, con, anh em |
| Có thể xem bằng | View Page Source, tệp `.html`, phản hồi ở Network | Tab Elements, JavaScript DOM API |
| Phản ánh | Nội dung HTML đầu vào của lần tải/tệp đang xét | Kết quả phân tích HTML cộng với những thay đổi đã xảy ra |
| Thẻ đóng hoặc phần tử ngầm định | Có thể bị lược bỏ trong nguồn | Trình phân tích có thể tự đóng thẻ, tạo phần tử cần thiết |
| Khi JavaScript sửa trang | Chuỗi HTML ban đầu không tự đổi | Cây DOM có thể thay đổi ngay |
| Mục đích kiểm tra | Tác giả/máy chủ đã gửi gì? | Trình duyệt và script đang làm việc với cấu trúc nào? |

Không nên đồng nhất **DOM** với **giao diện nhìn thấy**. Trình duyệt còn áp dụng CSS, tính toán bố cục, tải ảnh, phông chữ và vẽ điểm ảnh. Một phần tử có thể tồn tại trong DOM nhưng bị ẩn bằng CSS; ngược lại, nội dung trang trí tạo bởi `::before` hoặc `::after` không phải là phần tử HTML thông thường trong cây DOM.

## 2. Từ mã HTML đến cây DOM

Xét một tài liệu HTML hợp lệ:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ví dụ DOM</title>
  </head>
  <body>
    <main>
      <h1>Học HTML</h1>
      <p>Xin <strong>chào</strong> &amp; hẹn gặp!</p>
    </main>
  </body>
</html>
```

Sơ đồ rút gọn của cây DOM sau khi phân tích:

```text
Document
├── DocumentType (html)
└── html [lang="vi"]
    ├── head
    │   ├── meta [charset="utf-8"]
    │   └── title
    │       └── Text ("Ví dụ DOM")
    └── body
        └── main
            ├── h1
            │   └── Text ("Học HTML")
            └── p
                ├── Text ("Xin ")
                ├── strong
                │   └── Text ("chào")
                └── Text (" & hẹn gặp!")
```

Sơ đồ đã bỏ qua các nút văn bản chỉ chứa khoảng trắng hoặc xuống dòng để dễ theo dõi. Trong DOM thực tế, **khoảng trắng giữa các thẻ cũng có thể tạo thành nút Text**. Ngoài ra:

- `<!doctype html>` đại diện cho một nút **DocumentType**, không phải phần tử `html`.
- `<meta>` là phần tử không có nội dung con theo cú pháp HTML; nó không cần thẻ đóng `</meta>`.
- `&amp;` là cách viết ký tự `&` trong nguồn. Giá trị văn bản của nút Text tương ứng trong DOM chứa ký tự `&`, không chứa nguyên chuỗi `&amp;`.
- `lang="vi"` là thuộc tính của nút `html`. Nó cung cấp thông tin ngôn ngữ cho trình duyệt và công nghệ hỗ trợ.

Bạn có thể kiểm tra một vài giá trị trên bằng Console:

```js
document.documentElement.tagName; // "HTML"
document.querySelector("h1").textContent; // "Học HTML"
document.querySelector("p").textContent; // "Xin chào & hẹn gặp!"
document.querySelector("p strong").textContent; // "chào"
```

`textContent` lấy nội dung văn bản của các nút con, còn `innerHTML` và `outerHTML` trả về **chuỗi HTML được tuần tự hóa từ DOM hiện tại**. Các chuỗi này không bảo đảm giống từng ký tự với mã nguồn: trình duyệt có thể thêm thẻ đóng, thay đổi cách viết ký tự đặc biệt hoặc phản ánh các sửa đổi diễn ra sau khi tải.

### Trình duyệt phân tích HTML như thế nào?

Có thể hình dung đường đi như sau:

```text
Tệp/HTTP response (byte)
       │ Giải mã ký tự
       ▼
Chuỗi ký tự HTML
       │ Tokenizer: nhận diện thẻ, thuộc tính, văn bản, comment...
       ▼
Các token HTML
       │ Tree construction: xây nút, gắn nút, xử lý quy tắc ngữ cảnh
       ▼
DOM
       │ JavaScript có thể đọc và thay đổi nút
       ▼
DOM tại thời điểm đang quan sát
       │ Kết hợp CSS, tài nguyên và bố cục
       ▼
Nội dung người dùng nhìn thấy/tương tác
```

Đây là mô hình khái quát: trình duyệt thường **phân tích từng phần khi dữ liệu đến**, đồng thời tải tài nguyên và có thể thực thi script trong quá trình phân tích. Vì vậy DOM không nhất thiết chỉ được tạo xong một lần rồi đứng yên. Khi bạn kiểm tra một trang trong lúc nó vẫn đang tải, cây DOM có thể chưa đầy đủ.

## 3. Vì sao mã nguồn và DOM có thể khác nhau?

### 3.1. Trình duyệt tự hoàn thiện những phần tử bị lược bỏ

Trong HTML, một số thẻ có thể được lược bỏ theo những điều kiện nhất định. Nếu thiếu các phần tử cấu trúc như `html`, `head` hoặc `body`, trình phân tích HTML vẫn có thể tạo những nút tương ứng.

Ví dụ, mã nguồn tối giản:

```html
<!doctype html>
<title>Trang ngắn</title>
<h1>Xin chào</h1>
```

DOM vẫn có phần tử `html`, `head` chứa `title` và `body` chứa `h1`. Việc trình duyệt tự tạo các phần tử không có nghĩa là mọi mã HTML thiếu thẻ đều rõ ràng, dễ bảo trì. Trong tài liệu thực tế, nên viết đầy đủ khung cơ bản, khai báo `lang`, `charset` và `title` để người đọc lẫn công cụ dễ kiểm tra.

### 3.2. Trình phân tích đóng thẻ theo quy tắc HTML

Đoạn nguồn sau có hai thẻ mở `<p>` nhưng không ghi thẻ đóng:

```html
<body><p>Một<p>Hai</body>
```

Theo quy tắc phân tích HTML, khi gặp `<p>` thứ hai, trình duyệt đóng phần tử `p` đang mở. Kết quả có hai đoạn văn **cùng cấp** trong DOM:

```html
<body><p>Một</p><p>Hai</p></body>
```

Ví dụ này minh họa cơ chế phục hồi của trình phân tích HTML, không phải cách viết nên dùng. Nếu viết thiếu thẻ hoặc lồng phần tử sai ngữ nghĩa, cấu trúc thực tế có thể gây bất ngờ cho bộ chọn CSS, JavaScript và công nghệ hỗ trợ. Hãy đóng thẻ rõ ràng và kiểm tra tính hợp lệ của tài liệu.

### 3.3. Trình duyệt chèn `tbody` vào bảng khi cần

Nguồn:

```html
<table id="prices">
  <tr><th>Món</th><th>Giá</th></tr>
  <tr><td>Trà</td><td>20.000 đ</td></tr>
</table>
```

Trong trường hợp này, các hàng `tr` được đặt trong phần tử `tbody` ngầm định. Cây DOM về cơ bản là:

```html
<table id="prices">
  <tbody>
    <tr><th>Món</th><th>Giá</th></tr>
    <tr><td>Trà</td><td>20.000 đ</td></tr>
  </tbody>
</table>
```

Hệ quả có thể kiểm chứng:

```js
document.querySelector("#prices > tr");        // null
document.querySelector("#prices > tbody > tr"); // phần tử <tr> đầu tiên
```

Do đó, nếu CSS hoặc JavaScript cần chọn hàng trực tiếp bên trong bảng, **hãy xét cấu trúc DOM thật**. Cách viết tài liệu rõ ràng hơn là khai báo `<thead>` và `<tbody>` một cách tường minh khi phù hợp; dùng `<th scope="col">` cho ô tiêu đề cột để cải thiện khả năng truy cập.

### 3.4. Tham chiếu ký tự được giải mã thành văn bản

Nguồn:

```html
<p id="notice">A &amp; B</p>
```

Trong DOM:

```js
document.querySelector("#notice").textContent === "A & B"; // true
```

`&amp;` là cách mã hóa an toàn dấu `&` trong HTML; văn bản nhận được là `A & B`. Khi lấy `outerHTML`, trình duyệt có thể mã hóa dấu `&` thành `&amp;` trở lại để tạo chuỗi HTML hợp lệ. **Chuỗi HTML được tuần tự hóa** và **giá trị nút Text** là hai cách biểu diễn khác nhau.

### 3.5. JavaScript thay đổi DOM sau khi phân tích

Giả sử `index.html` chứa:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Thông báo</title>
    <script src="app.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Trạng thái</h1>
      <p id="message">Nội dung mặc định vẫn đọc được.</p>
    </main>
  </body>
</html>
```

Và `app.js` có nội dung:

```js
const message = document.querySelector("#message");

if (message) {
  message.textContent = "Dữ liệu đã sẵn sàng.";
  message.setAttribute("data-state", "ready");
}
```

Do script có thuộc tính `defer`, trình duyệt thực thi nó sau khi hoàn tất phân tích tài liệu. Khi script đã chạy:

- **Nguồn HTML ban đầu** vẫn chứa câu “Nội dung mặc định vẫn đọc được.” và không có `data-state`.
- **DOM hiện tại** chứa văn bản “Dữ liệu đã sẵn sàng.” và thuộc tính `data-state="ready"` trên phần tử `p`.
- **Giao diện** thường hiển thị câu mới, trừ khi CSS hoặc điều kiện hiển thị khác tác động.

Có thể kiểm tra:

```js
document.querySelector("#message").outerHTML;
// '<p id="message" data-state="ready">Dữ liệu đã sẵn sàng.</p>'
```

Dấu nháy trong chuỗi trả về do Console trình bày có thể khác nhau giữa công cụ, nhưng cấu trúc phần tử là tương đương. Nếu `app.js` tải lỗi hoặc JavaScript bị tắt, câu mặc định trong HTML vẫn có ý nghĩa. Đây là một ứng dụng của **progressive enhancement**: chuẩn bị nội dung và hành vi nền tảng bằng HTML trước, rồi tăng cường bằng script khi khả dụng.

Trong trang thực tế, DOM còn có thể thay đổi vì tương tác của người dùng, phản hồi mạng, thư viện giao diện, việc chèn quảng cáo hoặc tiện ích mở rộng trình duyệt. Để giải thích một khác biệt, hãy kiểm tra **thời điểm** bạn quan sát DOM.

## 4. DOM gồm những gì, và không gồm những gì?

DOM không đơn thuần là bản sao của các thẻ in trên màn hình.

| Khái niệm | Ví dụ | Điều cần nhớ |
| --- | --- | --- |
| `Document` | `document` | Nút gốc đại diện cho tài liệu |
| `DocumentType` | `<!doctype html>` | Khai báo kiểu tài liệu; không phải Element |
| `Element` | `<h1>`, `<a>`, `<table>` | Có thuộc tính và các quan hệ trong cây |
| `Text` | “Xin chào”, dấu xuống dòng | Văn bản có thể tạo nút, kể cả khoảng trắng |
| `Comment` | `<!-- ghi chú -->` | Có thể tồn tại trong DOM nhưng không hiển thị thành chữ trên trang |
| CSS | `display: none` | Có thể ẩn phần tử mà không xóa nó khỏi DOM |
| Dữ liệu JavaScript | `const count = 3` | Biến không tự trở thành nút DOM |
| Tài nguyên ngoài | Nội dung tệp ảnh, phông chữ | Có thể được tải để hiển thị; byte của ảnh/phông không phải nút Text trong DOM |

Phân biệt hai API dễ nhầm:

```html
<ul id="topics">
  <li>HTML</li>
  <li>DOM</li>
</ul>
```

```js
const list = document.querySelector("#topics");

list.children;   // tập hợp các phần tử con trực tiếp: hai <li>
list.childNodes;  // các nút con trực tiếp: có thể gồm cả Text chứa xuống dòng/khoảng trắng
```

`children` chỉ lấy các **Element** con; `childNodes` gồm mọi loại nút con. Vì thế, không nên dựa vào số lượng `childNodes` để đếm các phần tử trong tài liệu có khoảng trắng định dạng.

Một chi tiết khác là **thuộc tính HTML** và **thuộc tính đối tượng DOM** có thể biểu diễn khác nhau:

```html
<a id="docs" href="./guide.html">Đọc hướng dẫn</a>
```

```js
const link = document.querySelector("#docs");

link.getAttribute("href"); // "./guide.html"
link.href;                 // URL tuyệt đối sau khi trình duyệt phân giải đường dẫn
```

Khi so sánh nguồn với giá trị JavaScript, hãy xác định bạn đang đọc thuộc tính HTML bằng `getAttribute()` hay thuộc tính đối tượng như `link.href`. Kết quả có thể khác cách viết nhưng cùng chỉ một liên kết.

## 5. Xem mã nguồn và kiểm tra DOM bằng DevTools

Thực hiện trên một trang HTML do bạn kiểm soát hoặc trang bất kỳ có thể truy cập:

1. **Xem nguồn:** chọn *View Page Source* bằng menu ngữ cảnh hoặc phím tắt tương ứng trong trình duyệt. Bạn sẽ xem biểu diễn nguồn HTML, hữu ích để kiểm tra cấu trúc đầu vào.
2. **Xem DOM:** mở DevTools (thường bằng `F12`) rồi chọn tab *Elements* hoặc *Inspector*. Mở rộng các nút để quan sát phần tử được trình phân tích tạo và các thuộc tính do script thêm.
3. **Thử một thay đổi:** ở Console, chạy `document.body.append(document.createElement("hr"))`. Tab Elements sẽ xuất hiện thêm một phần tử `hr`. Mã nguồn đã tải từ máy chủ không tự phát sinh thêm dòng `<hr>`.
4. **So sánh bằng API:** chạy `document.documentElement.outerHTML` để xem chuỗi tuần tự hóa từ nút `html` hiện tại. Chuỗi này phản ánh DOM, **không phải** bản chụp nguyên vẹn từng ký tự của phản hồi gốc. Nó cũng không bao gồm nút `DocumentType` ở ngoài `html`.
5. **Kiểm tra đầu vào nếu cần:** trong tab *Network*, chọn yêu cầu tài liệu chính và xem phần *Response*. Đây là cách hữu ích để kiểm tra nội dung phản hồi của yêu cầu đó. Một thao tác View Source có thể dùng lần truy xuất khác tùy trình duyệt, cache và trạng thái trang, nên với lỗi khó tái hiện cần phân biệt rõ các lần tải.

Để kiểm chứng việc trình duyệt tự thêm `tbody`, lưu ví dụ bảng ở mục 3.3 vào một tệp HTML, mở tệp trong trình duyệt, so sánh phần tử `table` ở View Source và Elements, sau đó chạy hai lệnh `querySelector` trong Console.

**Lưu ý về chỉnh sửa trong DevTools:** sửa văn bản hoặc thuộc tính ở tab Elements thường thay đổi bản DOM đang chạy trong tab hiện tại. Thao tác đó không tự lưu ngược vào tệp nguồn hoặc mã trên máy chủ; tải lại trang có thể làm mất thay đổi.

## 6. Ảnh hưởng đến HTML ngữ nghĩa, khả năng truy cập và tải tài nguyên

Việc phân biệt nguồn và DOM có tác động thực tế đến chất lượng một trang HTML:

**Giữ cấu trúc ngữ nghĩa rõ ngay từ nguồn.** Viết các phần tử `header`, `nav`, `main`, `section`, `h1`–`h6`, `p`, `ul`, `table` và `form` đúng vai trò. Trình duyệt có thể xử lý một số lỗi cú pháp, nhưng không thể bảo đảm suy ra đúng ý định của tác giả. Nếu nguồn lồng phần tử sai, cây DOM sau khi sửa có thể khiến bộ chọn CSS, nhãn biểu mẫu hoặc thứ tự đọc hoạt động khác dự kiến.

**Đặt nội dung nền tảng trong HTML.** Ví dụ, liên kết điều hướng nên là `<a href="/help">Trợ giúp</a>` thay vì một `<span>` chỉ có sự kiện nhấp. Biểu mẫu nên có `<label for="email">Email</label>` liên kết với `<input id="email" name="email" type="email">`. Các thành phần HTML chuẩn cung cấp hành vi bàn phím và ngữ nghĩa hữu ích ngay cả khi script chưa tải.

**Phân biệt sự tồn tại của nút với sự sẵn sàng của tài nguyên.** Trình phân tích có thể tạo phần tử `<img>` trong DOM trước khi tệp ảnh tải xong. Nếu ảnh lỗi, phần tử vẫn có thể tồn tại; thuộc tính `alt` phù hợp giúp truyền đạt nội dung ảnh. Tương tự, liên kết `<link rel="stylesheet">` có thể có mặt trong DOM trong khi CSS đang tải. DOM có nút không đồng nghĩa tài nguyên liên quan đã tải thành công.

Ví dụ:

```html
<main>
  <h1>Sản phẩm mới</h1>
  <img src="/images/product.jpg" alt="Bình giữ nhiệt màu xanh">
  <p>Thông tin cơ bản có thể đọc ngay cả khi ảnh chưa tải.</p>
  <a href="/products">Xem danh sách sản phẩm</a>
</main>
```

Khi đường dẫn ảnh lỗi hoặc mạng chậm, ý nghĩa trang vẫn được giữ lại bởi văn bản, mô tả ảnh và liên kết thật. Script có thể bổ sung tương tác sau đó mà không cần thay thế toàn bộ nội dung nền tảng.

**Kiểm tra DOM sau khi script chạy.** Nếu nội dung được tạo động, các nhãn, tiêu đề, thuộc tính `alt` và quan hệ biểu mẫu cần tồn tại chính xác trong DOM ở thời điểm người dùng tương tác. Chỉ nhìn nguồn ban đầu không đủ để phát hiện lỗi do script tạo ra.

## 7. Những nhầm lẫn thường gặp

- **“Elements hiển thị giống View Source.”** Không luôn đúng. Elements trình bày cây DOM đã được phân tích và có thể đã bị script sửa; View Source cho biết chuỗi nguồn của một lần tải.
- **“Có thể lấy lại nguyên nguồn bằng `outerHTML`.”** Không. `outerHTML` là kết quả tuần tự hóa từ một nút DOM, có thể có thẻ ngầm định, thẻ đóng đã bổ sung và thay đổi về ký tự hoặc thuộc tính.
- **“Bị ẩn trên màn hình nghĩa là không có trong DOM.”** Không. CSS như `display: none` có thể ẩn phần tử mà vẫn giữ nó trong DOM. Điều này còn liên quan đến cây truy cập (accessibility tree), vốn là một biểu diễn khác và không đồng nhất với DOM.
- **“Mã nguồn không có `tbody` thì có thể chọn `table > tr`.”** Không nhất thiết. Với các hàng `tr` trực tiếp trong nguồn, HTML parser thường tạo `tbody` ngầm định trong DOM.
- **“JavaScript luôn chạy sau khi toàn bộ trang hoàn tất.”** Không. Script có thể chạy trong lúc phân tích, sau phân tích hoặc ở những thời điểm muộn hơn. `DOMContentLoaded` báo rằng tài liệu đã được phân tích (và các script `defer`/module liên quan đã được thực thi), nhưng không có nghĩa mọi ảnh hoặc tài nguyên đã tải xong.
- **“Thẻ không hợp lệ sẽ được giữ nguyên như viết.”** Không. HTML parser có quy tắc xử lý lỗi; thay đổi cấu trúc để khôi phục có thể làm cây DOM khác ý định người viết.
- **“Chỉ dùng `innerHTML` để chèn nội dung là thuận tiện.”** Khi chèn dữ liệu do người dùng hoặc nguồn không đáng tin cậy cung cấp, gán trực tiếp vào `innerHTML` có thể tạo lỗ hổng chèn HTML/script. Để chèn văn bản thông thường, ưu tiên `textContent`; để tạo phần tử, dùng `createElement()` và các API DOM thích hợp.

## 8. Tự kiểm tra

### Bài 1: Dự đoán cây DOM

Cho nội dung sau (giả sử không có JavaScript thay đổi trang):

```html
<!doctype html>
<title>Danh sách</title>
<body><p>Đầu<p>Cuối</body>
```

Hãy trả lời:

1. DOM có phần tử `html` và `head` không?
2. Hai phần tử `p` quan hệ cha–con hay cùng là con của `body`?
3. Vì sao không nên chỉ nhìn vào nguồn để suy ra quan hệ giữa hai phần tử `p`?

### Bài 2: Chọn phần tử trong bảng

Cho nguồn:

```html
<table id="scores"><tr><td>10 &amp; 20</td></tr></table>
```

Hãy dự đoán kết quả của:

```js
document.querySelector("#scores > tr");
document.querySelector("#scores > tbody > tr");
document.querySelector("#scores td").textContent;
```

### Bài 3: Thay đổi khi chạy JavaScript

Nguồn HTML:

```html
<p id="state">Đang chờ.</p>
```

Sau khi trang được phân tích, mã sau chạy:

```js
document.querySelector("#state").textContent = "Hoàn tất.";
```

Hãy giải thích chuỗi văn bản trong nguồn, nội dung hiện tại của nút Text trong DOM và giao diện người dùng khác nhau ra sao. Tải lại trang khi script không chạy sẽ hiển thị nội dung nào?

### Đối chiếu đáp án

1. **Có**: parser tạo `html` và `head`, đặt `title` trong `head`. Hai nút `p` là **anh em cùng cấp** trong `body` vì thẻ mở `<p>` thứ hai làm đóng đoạn đầu tiên. Cần kiểm tra DOM để biết quan hệ thật.
2. Lệnh đầu trả về **`null`**; lệnh thứ hai lấy được nút `tr`; lệnh thứ ba trả về chuỗi **`"10 & 20"`**. Parser thêm `tbody` và giải mã `&amp;` thành `&` trong văn bản.
3. Nguồn vẫn là **“Đang chờ.”**, nhưng sau khi script thực thi, nút Text trong DOM có nội dung **“Hoàn tất.”** và giao diện thông thường cũng hiển thị câu đó. Nếu tải lại mà script không chạy, nội dung HTML mặc định **“Đang chờ.”** xuất hiện.

## 9. Ghi nhớ để áp dụng

Khi cần biết **máy chủ hoặc tệp đã cung cấp HTML nào**, kiểm tra mã nguồn và phản hồi tài liệu. Khi cần biết **JavaScript, CSS selector hay công nghệ hỗ trợ đang gặp cấu trúc phần tử nào**, kiểm tra DOM hiện tại và ngữ nghĩa của các phần tử. Khi cần biết **vì sao nội dung trông khác hoặc không xuất hiện**, kiểm tra thêm CSS, tài nguyên, thời điểm tải và trạng thái tương tác.

Viết HTML đúng ngữ nghĩa từ đầu giúp giảm những thay đổi bất ngờ do parser, bảo đảm nội dung có ích ngay khi tải chậm và tạo nền tảng vững cho JavaScript cập nhật DOM về sau.
