# Phân biệt phần tử bắt buộc về ý nghĩa với các thẻ được phép lược bỏ trong cú pháp

Khi học **cấu trúc tài liệu HTML**, có một điểm dễ nhầm: **một phần tử hiện diện trong cấu trúc tài liệu không đồng nghĩa với việc mọi thẻ biểu diễn phần tử đó đều phải được viết ra trong mã nguồn**. HTML có các quy tắc cho phép lược bỏ một số *thẻ mở* hoặc *thẻ đóng* trong những điều kiện xác định. Trình duyệt vẫn có thể tạo phần tử tương ứng trong DOM (*Document Object Model*).

Điều này quan trọng đối với mục tiêu của module **WEB_HTML**: xây dựng tài liệu đúng ngữ nghĩa và dễ tiếp cận, đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tiếp tục hiển thị nội dung khi tài nguyên tải chậm hoặc gặp lỗi. Một tài liệu ngắn gọn có thể hợp lệ, nhưng **lược bỏ thẻ đúng quy tắc** hoàn toàn khác với **lược bỏ nội dung hoặc phần tử làm nên ý nghĩa của trang**.

Sau bài này, bạn có thể:

- Phân biệt tài liệu HTML, phần tử trong DOM, thẻ mở, thẻ đóng và nội dung.
- Giải thích vì sao DOM vẫn có `html`, `head`, `body` khi mã nguồn có thể không ghi tường minh một số thẻ tương ứng.
- Nhận diện các trường hợp thẻ được phép lược bỏ như `</li>`, `</p>` và các thẻ của bảng, đồng thời phân biệt với phần tử rỗng.
- Phân biệt **tính hợp lệ cú pháp**, **cấu trúc DOM thực tế** và **ngữ nghĩa/tính dễ tiếp cận** của nội dung.
- Chọn cách viết tường minh, dễ kiểm tra khi xây dựng trang hoạt động ổn định.

## 1. Ba lớp cần phân biệt: mã nguồn, DOM và ý nghĩa

Xét đoạn mã:

~~~html
<p>Đọc <strong>hướng dẫn</strong>.</p>
~~~

Có ba lớp thông tin:

| Lớp | Nội dung trong ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Cú pháp nguồn** | Các thẻ `<p>`, `<strong>`, `</strong>`, `</p>` và văn bản. | Tác giả đã gõ những ký hiệu nào? |
| **Cấu trúc DOM** | Phần tử `p` chứa nút văn bản, phần tử `strong` và nút văn bản tiếp theo. | Trình duyệt đã tạo những nút nào và lồng chúng ra sao? |
| **Ngữ nghĩa** | Một đoạn văn có cụm từ được nhấn mạnh là quan trọng. | Con người, trình duyệt và công nghệ hỗ trợ nên hiểu nội dung thế nào? |

Thẻ là ký hiệu để trình phân tích HTML nhận biết ranh giới của phần tử. Phần tử là một đơn vị trong cây DOM; ngữ nghĩa của phần tử thể hiện vai trò của nội dung. Có thể có **phần tử hiện diện dù một thẻ tương ứng không xuất hiện tường minh trong nguồn**, vì tiêu chuẩn HTML quy định cách trình duyệt suy ra ranh giới.

Ngược lại, không phải cứ bỏ phần tử quan trọng khỏi nội dung là trình duyệt sẽ tự tạo lại **ý nghĩa** ấy. Trình duyệt có thể tự tạo phần tử `body`, nhưng không thể tự quyết định đoạn chữ nào nên trở thành một tiêu đề `h1`, một liên kết `a href="..."` hay một nhãn biểu mẫu `label`.

## 2. Bộ khung tài liệu: phần tử có vai trò, thẻ có thể lược bỏ

Ví dụ tài liệu đầy đủ, dễ đọc:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Sổ tay HTML</title>
  </head>
  <body>
    <main>
      <h1>Sổ tay HTML</h1>
      <p>Chào mừng bạn đến với bài học.</p>
    </main>
  </body>
</html>
~~~

Trong tài liệu này:

- `<!doctype html>` là **khai báo loại tài liệu**, không phải phần tử HTML. Với trang HTML hiện đại, nên luôn có khai báo này để trình duyệt sử dụng chế độ chuẩn (*standards mode*).
- `html` là **phần tử gốc** của nội dung HTML; `lang="vi"` cho biết ngôn ngữ chính của tài liệu, hữu ích cho trình đọc màn hình và các công cụ xử lý ngôn ngữ.
- `head` là nơi chứa **siêu dữ liệu**: mã hóa ký tự, tiêu đề tài liệu, thông tin thiết bị hiển thị và các tham chiếu tài nguyên.
- `body` là nơi chứa **nội dung của trang**.
- `main`, `h1` và `p` lần lượt diễn đạt vùng nội dung chính, tiêu đề cấp một và đoạn văn. Các phần tử này có vai trò nội dung thực sự; trình duyệt không tự suy ra chúng từ những chữ nằm rời rạc trong nguồn.

Trong ngữ cảnh phân tích một tài liệu `text/html`, nếu một số thẻ bao quanh `html`, `head` hay `body` không được ghi, trình duyệt vẫn tạo các phần tử cần thiết cho cây tài liệu. **Không vì thế mà có thể tùy tiện bỏ siêu dữ liệu, bỏ tiêu đề hoặc bỏ cấu trúc ngữ nghĩa bên trong `body`.**

### Thử một tài liệu rút gọn

Ví dụ dưới đây chủ động viết sát các thẻ liền kề để thỏa điều kiện lược bỏ của cú pháp HTML:

~~~html
<!doctype html>
<html lang="vi"><meta charset="utf-8"><title>Sổ tay HTML</title><main><h1>Sổ tay HTML</h1><p>Chào mừng bạn.</p></main></html>
~~~

Trong phiên bản rút gọn:

- Không ghi `<head>`, `</head>`, `<body>` và `</body>`.
- Trình phân tích HTML vẫn tạo phần tử `head` chứa `meta` và `title`, rồi tạo `body` chứa `main`.
- Vẫn giữ `<html lang="vi">` vì **thuộc tính `lang` cần có thẻ mở để được khai báo**. Việc lược bỏ `<html>` cũng khiến ta không thể ghi `lang="vi"` trên chính thẻ mở đó.
- `<title>`, `<main>`, `<h1>` và `<p>` không bị lược bỏ: chúng mang thông tin hoặc vai trò mà trang cần.

Cấu trúc phần tử chính của DOM tương ứng là:

~~~text
Document
├── doctype: html
└── html (lang="vi")
    ├── head
    │   ├── meta (charset="utf-8")
    │   └── title
    │       └── #text "Sổ tay HTML"
    └── body
        └── main
            ├── h1
            │   └── #text "Sổ tay HTML"
            └── p
                └── #text "Chào mừng bạn."
~~~

Sơ đồ chỉ biểu diễn các nút chính; khoảng trắng trong mã nguồn có thể tạo thêm nút văn bản. Hai phiên bản có **cùng bộ khung phần tử mang ý nghĩa chính**, nhưng không nhất thiết có mọi nút khoảng trắng giống hệt nhau.

**Lưu ý:** điều kiện cho phép lược bỏ một thẻ có thể phụ thuộc vào **ký tự, chú thích hoặc phần tử đứng ngay trước/sau**. Ví dụ, việc lược bỏ `</head>` không hợp lệ trong mọi cách xuống dòng hoặc chèn chú thích. Không nên hiểu rằng có thể xóa tùy ý những chuỗi `<head>`, `</head>`, `<body>`, `</body>` khỏi mọi tài liệu.

## 3. Phần tử phải tồn tại khác với thẻ bắt buộc phải gõ

Trong một tài liệu HTML thông thường, các phần tử `html`, `head` và `body` đảm nhiệm vai trò cấu trúc mà trình phân tích chuẩn sẽ thiết lập, kể cả khi một số thẻ của chúng được lược bỏ. Vì vậy, phải tách hai câu hỏi:

1. **DOM có phần tử này không?** Ví dụ, `document.head` hoặc `document.body` cho phép truy cập chúng.
2. **Mã nguồn có phải chứa thẻ tương ứng không?** Đáp án là **không phải lúc nào cũng có**, vì HTML có quy tắc lược bỏ thẻ.

Nhưng đối với **ý nghĩa do người viết chủ định**, cần phân biệt thêm:

| Thành phần | Trình duyệt có tự suy ra khi không viết tường minh? | Điều cần giữ lại |
| --- | --- | --- |
| Phần tử gốc `html`, vùng `head`, vùng `body` | Có thể được tạo khi phân tích một tài liệu `text/html`. | Đúng vị trí siêu dữ liệu và nội dung; ghi thẻ mở nếu cần thuộc tính như `lang`. |
| `title` | Không tự tạo một tiêu đề nội dung có ý nghĩa tương đương chỉ từ URL hay tên tệp. | Nội dung tiêu đề phù hợp, thường cần có trong một tài liệu hoàn chỉnh. |
| `h1`–`h6` | Không tự biến dòng chữ lớn thành tiêu đề ngữ nghĩa. | Cấu trúc đề mục có thứ bậc hợp lý. |
| `main`, `nav`, `article` | Không tự đoán các vùng nội dung này từ bố cục CSS. | Chọn phần tử theo chức năng thật của vùng nội dung khi phù hợp. |
| `a href="..."` | Không tự biến một chuỗi URL hoặc chữ gạch chân thành liên kết. | Thẻ `a` có `href` khi nội dung là đường dẫn điều hướng. |
| `label` gắn với `input` | Không tự suy ra nhãn rõ ràng chỉ vì hai đoạn chữ nằm gần nhau. | Liên kết nhãn–điều khiển để hỗ trợ bàn phím và trình đọc màn hình. |
| `img` cùng thuộc tính `alt` | Không tự viết mô tả ý nghĩa ảnh khi ảnh tải lỗi. | Mô tả thay thế thích hợp với ngữ cảnh, hoặc `alt=""` cho ảnh trang trí. |

Những phần tử như `main`, `nav` hay `article` **không bắt buộc xuất hiện trong mọi tài liệu theo cú pháp**. Chúng có giá trị khi nội dung thực sự cần vai trò tương ứng. “Bắt buộc về ý nghĩa” ở đây có nghĩa: **nếu trang cần truyền đạt một vai trò hay thông tin cụ thể, phải chọn cách đánh dấu thể hiện được vai trò ấy**; không phải mọi trang đều phải có cùng một bộ phần tử ngữ nghĩa.

## 4. Những trường hợp thẻ được phép lược bỏ

Tiêu chuẩn HTML có quy tắc riêng cho **thẻ mở** và **thẻ đóng** của từng loại phần tử. Bảng sau chỉ nêu các tình huống thông dụng; đây **không phải** giấy phép lược bỏ trong mọi ngữ cảnh.

| Phần tử | Thẻ có thể lược bỏ | Điều kiện điển hình, diễn giải đơn giản |
| --- | --- | --- |
| `html` | Thẻ mở và thẻ đóng | Có những điều kiện liên quan đến chú thích hoặc nội dung ở đầu/cuối. Giữ thẻ mở nếu cần `lang`. |
| `head` | Thẻ mở và thẻ đóng | Có thể lược bỏ trong những trường hợp cấu trúc phần tử đầu tiên và nội dung theo sau cho phép; ký tự khoảng trắng và chú thích có thể ảnh hưởng tính hợp lệ. |
| `body` | Thẻ mở và thẻ đóng | Có thể lược bỏ trong các hoàn cảnh được quy định; nội dung đầu tiên và chú thích là những điểm cần lưu ý. |
| `li` | Thẻ đóng `</li>` | Khi ngay sau đó là một `<li>` khác, hoặc phần tử `li` đã hết nội dung và được kết thúc theo quy tắc. |
| `dt`, `dd` | Thẻ đóng | Trong các tình huống kết thúc một mục và bắt đầu mục `dt`/`dd` khác, hoặc hết nội dung thích hợp trong `dl`. |
| `p` | Thẻ đóng `</p>` | Khi gặp một số phần tử như `<p>`, `<div>`, `<section>`, `<h2>`, `<ul>`…, hoặc kết thúc vùng cha trong những điều kiện nhất định. |
| `option`, `optgroup` | Một số thẻ đóng | Theo quy tắc khi bắt đầu lựa chọn/nhóm tiếp theo hoặc kết thúc ngữ cảnh liên quan. |
| `thead`, `tbody`, `tfoot`, `tr`, `td`, `th` | Một số thẻ mở/đóng | Theo ngữ cảnh bảng; một số nhóm hàng và ô có thể được suy ra khi phân tích HTML. |

### Ví dụ 1: lược bỏ thẻ đóng của `li`

Đầy đủ:

~~~html
<ul>
  <li>Giới thiệu</li>
  <li>Bài tập</li>
</ul>
~~~

Có thể viết ngắn hơn:

~~~html
<ul>
  <li>Giới thiệu
  <li>Bài tập
</ul>
~~~

Khi bộ phân tích gặp `<li>` thứ hai, nó kết thúc `li` trước đó theo quy tắc HTML. Kết quả là hai phần tử `li` **anh em** trong `ul`, không phải phần tử thứ hai lồng vào phần tử đầu tiên.

### Ví dụ 2: lược bỏ thẻ đóng của `p`

Đầy đủ:

~~~html
<p>Đoạn thứ nhất.</p>
<p>Đoạn thứ hai.</p>
~~~

Trường hợp hợp lệ để lược bỏ:

~~~html
<p>Đoạn thứ nhất.
<p>Đoạn thứ hai.</p>
~~~

Thẻ mở `<p>` thứ hai làm đoạn trước đó kết thúc. Nhưng điều đó **không có nghĩa** mọi thẻ đóng `</p>` đều có thể xóa bất kỳ lúc nào. Cần nhìn vào **phần tử kế tiếp và ngữ cảnh chứa đoạn**.

Ví dụ:

~~~html
<!-- Sai ý định: span bị lồng vào p, không tự đóng p -->
<p>Thông báo
<span>Nội dung bổ sung</span>
~~~

`span` là phần tử nội tuyến phù hợp bên trong `p`; nó không có tác dụng tự kết thúc đoạn văn. Muốn `span` nằm ngoài đoạn, hãy viết `</p>` rõ ràng trước nó.

### Ví dụ 3: bảng và `tbody` được chèn khi phân tích

~~~html
<table>
  <tr>
    <th scope="col">Tên</th>
    <th scope="col">Điểm</th>
  </tr>
  <tr>
    <td>Lan</td>
    <td>9</td>
  </tr>
</table>
~~~

Khi **phân tích chuỗi HTML** này, trình duyệt thường tạo cây phần tử:

~~~text
table
└── tbody                 ← được trình phân tích HTML tạo
    ├── tr
    │   ├── th (scope="col")
    │   └── th (scope="col")
    └── tr
        ├── td
        └── td
~~~

Mã nguồn không có thẻ `<tbody>` nhưng DOM của bảng có phần tử `tbody`. Hệ quả thực tế: bộ chọn CSS `table > tr` **không** khớp với các hàng này; bộ chọn `table > tbody > tr` hoặc `table tr` mới phù hợp. Cần phân biệt hành vi của **bộ phân tích HTML** với thao tác tạo nút bằng API DOM: nếu JavaScript tự tạo và gắn trực tiếp một `tr` vào `table`, API DOM không nhất thiết chèn thêm `tbody`.

Nếu bảng có nhóm tiêu đề hay nhóm chân rõ ràng, hãy dùng `thead` hoặc `tfoot` đúng chức năng; đừng suy rằng chỉ cần bỏ thẻ là trình duyệt sẽ tự hiểu được ý nghĩa phân nhóm dữ liệu.

## 5. Không nhầm “có thể lược bỏ thẻ đóng” với “phần tử rỗng”

Hai trường hợp này khác nhau về bản chất:

| Kiểu | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Phần tử thông thường, có thẻ đóng tường minh | `<strong>Quan trọng</strong>` | Nội dung nằm giữa thẻ mở và thẻ đóng. |
| Phần tử thông thường, có thể lược bỏ thẻ đóng theo điều kiện | `<li>Một mục` trước một `<li>` khác | **Vẫn là phần tử có nội dung**; ranh giới kết thúc do quy tắc HTML xác định. |
| Phần tử rỗng (*void element*) | `<img src="anh.png" alt="...">`, `<meta charset="utf-8">`, `<br>` | **Không có nội dung con và không có thẻ đóng** theo cú pháp HTML. |

Ví dụ:

~~~html
<p>Ảnh minh họa:</p>
<img src="/images/cay-dom.svg" alt="Cây DOM của một tài liệu HTML">
<hr>
~~~

Không viết `</img>` hay `</hr>`. Đồng thời **không dùng `<div />` thay cho `<div></div>`** trong tài liệu gửi dưới dạng `text/html`: dấu gạch chéo ở cuối thẻ mở của phần tử thông thường không biến nó thành phần tử tự đóng. Những phần tử như `div`, `script`, `textarea` phải có cách kết thúc phù hợp theo quy tắc của chúng; không thể giả định viết `/>` là đủ.

Trong **XHTML được xử lý như XML** (ví dụ kiểu nội dung `application/xhtml+xml`), quy tắc đóng thẻ khác: phải bảo đảm cú pháp XML đúng cấu trúc. Bài này tập trung vào cú pháp và bộ phân tích của **HTML khi được xử lý dưới dạng `text/html`**.

## 6. Trình duyệt “sửa” cú pháp khác với mã nguồn hợp lệ

Trình duyệt hiện đại được thiết kế để xử lý nhiều mã HTML không hoàn hảo. Nhưng **khả năng phục hồi lỗi của bộ phân tích** không có nghĩa là mã đó hợp chuẩn hoặc sẽ tạo ra DOM theo ý định của tác giả.

Ví dụ sai:

~~~html
<p>Thông báo trước danh sách:
  <ul>
    <li>Mục A</li>
  </ul>
</p>
~~~

`ul` không phải nội dung phù hợp bên trong `p`. Khi bộ phân tích gặp `<ul>`, nó kết thúc `p` trước đó; thẻ `</p>` xuất hiện muộn có thể gây ra một phần tử `p` rỗng ngoài dự kiến. Cách sửa là **đặt danh sách ngoài đoạn văn**:

~~~html
<p>Thông báo trước danh sách:</p>
<ul>
  <li>Mục A</li>
</ul>
~~~

Một lỗi khác:

~~~html
<!-- Sai: div không thể tự đóng bằng dấu / trong HTML -->
<div class="khung" />
<p>Đoạn văn tiếp theo</p>
~~~

Trong cú pháp `text/html`, `div` vẫn còn mở; vì vậy `p` có thể trở thành con của `div`, trái với ý định tạo hai phần tử ngang hàng. Bản sửa:

~~~html
<div class="khung"></div>
<p>Đoạn văn tiếp theo</p>
~~~

Ngoài ra, việc trình duyệt tự kết thúc một số phần tử khi gặp **cuối tài liệu** không đồng nghĩa bạn được phép lược bỏ mọi thẻ đóng trong một tài liệu **hợp chuẩn**. Hãy dựa vào quy tắc chính thức của từng phần tử; cách an toàn khi học và khi cùng người khác bảo trì mã là viết thẻ đóng tường minh cho những phần tử có thể có thẻ đóng.

## 7. Ý nghĩa thực tế đối với khả năng tiếp cận và tải trang

Một trang HTML tốt có thể ngắn gọn về cú pháp, nhưng vẫn phải duy trì thông tin nền tảng để người dùng hiểu được nội dung khi CSS, JavaScript hay hình ảnh bị trì hoãn.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Lịch học HTML</title>
  </head>
  <body>
    <main>
      <h1>Lịch học HTML</h1>
      <p>Xem các buổi học trong tuần.</p>
      <a href="/lich-hoc">Mở lịch học chi tiết</a>
      <img
        src="/images/lich-hoc.png"
        alt="Sơ đồ các buổi học từ thứ hai đến thứ sáu"
        width="640"
        height="360">
    </main>
    <script src="/scripts/nang-cao.js" defer></script>
  </body>
</html>
~~~

Ở đây:

- **Không có CSS**, tiêu đề `h1` vẫn là tiêu đề, đoạn `p` vẫn là đoạn, và liên kết `a` vẫn hoạt động bằng HTML.
- **Script tải lỗi**, đường dẫn trong `href` vẫn có thể dùng mà không phụ thuộc vào hàm JavaScript tạo liên kết. Thuộc tính `defer` cho script ngoài giúp tránh chặn trình phân tích HTML trong lúc tải script.
- **Ảnh tải chậm hoặc lỗi**, `alt` cung cấp phương án mô tả ý nghĩa ảnh; `width` và `height` giúp trình duyệt dành trước vùng hiển thị. Nếu ảnh chứa dữ liệu cần đọc chính xác, hãy trình bày dữ kiện đó cả bằng văn bản hoặc cấu trúc HTML thích hợp.
- **Trình đọc màn hình** có thể tận dụng `lang="vi"`, cấu trúc tiêu đề và văn bản liên kết mô tả rõ hành động. Bỏ những phần tử hay thuộc tính này sẽ làm mất thông tin có ý nghĩa; việc trình duyệt tự thêm `body` không bù lại được.

Khi tải trang, trình duyệt phân tích luồng HTML và xây dựng DOM dần dần; nó đồng thời có thể tải các tài nguyên được tham chiếu. Thẻ bị lược bỏ hợp lệ vẫn được xử lý theo quy tắc phân tích. Khả năng hiển thị thực tế còn chịu ảnh hưởng của CSS và script; ví dụ, stylesheet có thể ảnh hưởng thời điểm vẽ trang và script đồng bộ có thể tạm dừng phân tích. Thiết kế nội dung HTML có ngữ nghĩa giúp giảm mức phụ thuộc vào các tài nguyên đó.

## 8. Khi nào nên viết tường minh dù HTML cho phép lược bỏ?

**Khuyến nghị khi học, làm nhóm và bảo trì dự án:** viết đầy đủ `<html>`, `<head>`, `<body>` và các thẻ đóng có thể đóng của phần tử như `</p>`, `</li>`, `</td>`. Việc lược bỏ thẻ là tính năng của cú pháp, **không phải mục tiêu chất lượng**.

Viết tường minh mang lại ba lợi ích:

1. **Dễ kiểm tra ranh giới phần tử:** khi đọc một danh sách lồng nhau hoặc bảng dài, người viết nhìn thấy rõ nơi từng phần tử kết thúc.
2. **Dễ đối chiếu DOM:** giảm nguy cơ hiểu sai khi trình phân tích đóng phần tử sớm hoặc chèn nhóm bảng vào giữa.
3. **Dễ phối hợp:** người khác không phải ghi nhớ nhiều ngoại lệ lược bỏ thẻ để chỉnh sửa nội dung.

Có thể chọn cú pháp rút gọn trong một hệ thống tạo HTML có quy ước chặt chẽ, đã kiểm tra bằng trình phân tích/validator và có mục tiêu giảm kích thước tệp. Nhưng với nội dung giáo dục, giao diện cần tiếp cận tốt và HTML tự viết, cú pháp rõ ràng thường có giá trị hơn số ký tự tiết kiệm.

Checklist khi tạo tài liệu:

- Giữ `<!doctype html>` để dùng chế độ chuẩn.
- Ghi `<html lang="vi">` khi nội dung chính là tiếng Việt.
- Đặt siêu dữ liệu và `title` đúng trong `head`; đặt nội dung hiển thị trong `body`.
- Dùng `h1`–`h6`, `p`, `nav`, `main`, `a`, `table`, `label`… theo **vai trò thực** của chúng.
- Với thẻ có thể lược bỏ, chỉ thực hiện khi chắc chắn thỏa **điều kiện riêng của phần tử**; nếu nghi ngờ, viết tường minh.
- Với phần tử rỗng như `img`, `meta`, `input`, không tự thêm thẻ đóng; dùng thuộc tính cần thiết để giữ ý nghĩa và khả năng sử dụng.

## 9. Cách quan sát nguồn HTML và DOM thực tế

Để tự kiểm chứng, tạo một tệp HTML có nội dung:

~~~html
<!doctype html>
<title>Kiểm tra DOM</title>
<h1>Ví dụ cấu trúc</h1>
<ul><li>Một<li>Hai</ul>
<table><tr><td>Dữ liệu</td></tr></table>
~~~

Tệp này minh họa cách trình phân tích có thể thêm `html`, `head`, `body`, kết thúc `li` và thêm `tbody` khi đọc mã nguồn. Ví dụ cố ý không khai báo `lang` để tập trung vào phần tử phát sinh; **khi xây dựng trang thật bằng tiếng Việt vẫn nên dùng `<html lang="vi">`**.

Mở tệp trong trình duyệt và thực hiện:

1. Dùng **View Page Source** (xem nguồn trang) để ghi lại những thẻ thực sự có trong tệp.
2. Dùng **Developer Tools → Elements** (hoặc bảng kiểm tra DOM tương đương) để tìm các phần tử `html`, `head`, `body` và `tbody`.
3. Mở Console và chạy:

~~~javascript
console.log(document.documentElement.tagName); // "HTML"
console.log(document.head.tagName);            // "HEAD"
console.log(document.body.tagName);            // "BODY"
console.log(document.querySelectorAll("li").length); // 2
console.log(document.querySelector("table > tbody > tr") !== null); // true
~~~

**Đọc kết quả đúng cách:** panel Elements biểu diễn DOM đã được phân tích (và có thể đã bị JavaScript thay đổi); View Source biểu diễn HTML nguồn. Nếu hai bên khác nhau, cần xác định khác biệt đến từ **quy tắc phân tích**, **lỗi cú pháp**, hay **JavaScript sửa DOM**. Trong ví dụ không có JavaScript thao tác DOM, các khác biệt nêu trên đến từ trình phân tích.

## 10. Thực hành và tự đối chiếu

### Bài 1 — Chọn phát biểu đúng

Xét các phát biểu sau:

1. Không ghi thẻ `<body>` trong nguồn thì tài liệu chắc chắn không có phần tử `body` trong DOM.
2. Bỏ `</li>` trước một `<li>` khác có thể hợp lệ theo cú pháp HTML.
3. Có thể dùng `<div />` để đóng ngay mọi `div` trong `text/html`.
4. Trình duyệt có thể tạo `tbody` khi phân tích `tr` được viết trực tiếp trong `table`.
5. Một đoạn văn có kiểu chữ to sẽ tự trở thành `h1` về mặt ngữ nghĩa.

Hãy đánh dấu đúng/sai và giải thích ngắn gọn.

### Bài 2 — So sánh nguồn và DOM

Cho:

~~~html
<!doctype html>
<title>Danh mục</title>
<ul>
  <li>HTML
  <li>CSS
</ul>
~~~

Hãy cho biết những phần tử cấu trúc có thể không xuất hiện dưới dạng **thẻ tường minh** nhưng vẫn có trong DOM, `ul` có mấy con `li`, và thiếu thuộc tính nào nên bổ sung để khai báo ngôn ngữ chính của trang tiếng Việt.

### Bài 3 — Sửa trang để rõ ràng và đúng ngữ nghĩa

Đoạn mã:

~~~html
<!doctype html>
<title>Khóa học</title>
<div style="font-size: 2em">Khóa học HTML</div>
<div>Nhấn vào chữ này để đọc tài liệu</div>
<img src="/anh/so-do.png">
~~~

Yêu cầu: viết lại thành một tài liệu với thẻ cấu trúc tường minh, tiêu đề nội dung phù hợp, liên kết đến `/tai-lieu`, và ảnh có văn bản thay thế `"Sơ đồ các chương trong khóa học"`. Nêu vì sao việc trình duyệt tự tạo `body` không giải quyết được các vấn đề ngữ nghĩa của mã ban đầu.

### Đáp án tự đối chiếu

**Bài 1:** (1) **Sai** — bộ phân tích HTML có thể tự tạo `body`; (2) **Đúng** — trong điều kiện được quy định; (3) **Sai** — `div` không phải phần tử rỗng, dấu `/` không tự đóng nó trong `text/html`; (4) **Đúng** — khi phân tích chuỗi HTML có bảng thông thường; (5) **Sai** — kiểu chữ không thay đổi ngữ nghĩa của `div` hay `p` thành `h1`.

**Bài 2:** DOM có các phần tử `html`, `head` và `body` dù các thẻ của chúng không được ghi tường minh. `ul` có hai phần tử `li` con. Với tài liệu tiếng Việt, nên thêm `lang="vi"` trên **thẻ mở `<html>` được viết rõ ràng**; đồng thời nên khai báo mã hóa `<meta charset="utf-8">` trong `head`.

**Bài 3:** Một cách sửa:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Khóa học</title>
  </head>
  <body>
    <main>
      <h1>Khóa học HTML</h1>
      <p><a href="/tai-lieu">Đọc tài liệu</a></p>
      <img
        src="/anh/so-do.png"
        alt="Sơ đồ các chương trong khóa học">
    </main>
  </body>
</html>
~~~

Việc tự chèn `body` chỉ tạo **vùng chứa nội dung**, không biến một `div` thành tiêu đề, không tự biến một câu mời đọc thành liên kết và không tạo mô tả thay thế cho ảnh. Những quyết định ngữ nghĩa phải đến từ người viết trang.

## Ghi nhớ

- **Phần tử** là cấu trúc mà trình duyệt nhận biết; **thẻ** là cú pháp trong mã nguồn. DOM có thể chứa phần tử dù một số thẻ của nó được phép lược bỏ.
- `html`, `head`, `body` là các phần tử cấu trúc của tài liệu HTML thông thường; thẻ tương ứng chỉ được lược bỏ **theo điều kiện cụ thể**. `<!doctype html>` là khai báo, không phải phần tử.
- `</p>`, `</li>` và một số thẻ bảng có thể được lược bỏ trong trường hợp cho phép. Điều đó khác với **phần tử rỗng** như `img`, vốn không có thẻ đóng.
- Trình duyệt có thể **phục hồi mã sai**, nhưng kết quả DOM không nhất thiết đúng ý định. Tính hợp lệ cú pháp, cấu trúc DOM và ngữ nghĩa nội dung là ba khía cạnh cần kiểm tra riêng.
- Khi tạo trang học tập, biểu mẫu, liên kết hoặc nội dung cần tiếp cận tốt, hãy ưu tiên **cấu trúc tường minh, phần tử đúng vai trò và văn bản thay thế phù hợp** để trang vẫn hữu ích khi tài nguyên ngoài tải chậm hay bị lỗi.
