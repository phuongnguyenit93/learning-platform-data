# Tải HTML theo luồng và cách parser xử lý dữ liệu nhận dần

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **HTML streaming**: trình duyệt có thể bắt đầu giải mã, phân tích và xây dựng DOM từ dữ liệu HTML **trước khi toàn bộ phản hồi tải xong**.
- Phân biệt rõ **byte nhận qua mạng**, **đoạn dữ liệu được giao cho bộ giải mã**, **ký tự**, **token HTML**, **cây DOM** và **khung hình được vẽ**; hiểu vì sao chúng không có ranh giới giống nhau.
- Mô tả hai giai đoạn chính của HTML parser: **tokenization** (phân tích token theo máy trạng thái) và **tree construction** (dựng cây theo quy tắc chèn và ngăn xếp phần tử).
- Giải thích điều gì xảy ra khi mạng dừng ở **giữa thẻ mở**, **giữa thuộc tính**, **giữa ký tự Unicode UTF-8**, **giữa character reference** hoặc **giữa nội dung `<script>`**.
- Phân biệt việc **parser tạm dừng** vì script cổ điển, việc trình duyệt **tải tài nguyên song song**, và việc **render/paint** có thể bị trì hoãn bởi CSS, font hoặc điều kiện tối ưu hóa.
- So sánh `<script>` mặc định, `defer`, `async` và `type="module"`; liên hệ với `document.readyState`, `DOMContentLoaded` và `load`.
- Viết HTML mang ngữ nghĩa rõ ràng, có nội dung chính xuất hiện sớm, hoạt động khi CSS/JavaScript không tải và không phụ thuộc một hiệu ứng “vẽ từng chunk” chắc chắn.
- Đọc DevTools **Network**, **Performance**, **Elements** và **Console** để kiểm tra tải theo luồng, phát hiện chặn parser hoặc buffering.
- Phân biệt streaming của **điều hướng tài liệu HTML** với streaming qua `fetch()`/`ReadableStream` và những rủi ro bảo mật khi xuất HTML không tin cậy.
- Giải thích, thử nghiệm và tự kiểm tra các tình huống mạng chậm, phản hồi bị cắt, HTML sai lồng nhau, tài nguyên lỗi và server flush dữ liệu.

Bài thuộc chương **Phân tích tài liệu** của module **WEB_HTML**. Module hướng tới xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang **vẫn dùng được khi tải chậm hoặc gặp lỗi**. Ở bài này, chúng ta tập trung vào vòng đời **HTML từ mạng tới DOM** và thiết kế nội dung bền vững trong quá trình đó.

> **Ý chính:** Trình duyệt thường **không phải đợi tải đủ một file HTML mới phân tích**. Tuy nhiên, **nhận được một chunk không có nghĩa đã có một thẻ hoàn chỉnh**, **có DOM không có nghĩa đã vẽ**, và **đã vẽ một phần không có nghĩa tài liệu đã tải xong**.

## 1. HTML streaming là gì?

Khi điều hướng đến một trang, trình duyệt gửi HTTP request và nhận HTTP response. Phần thân của phản hồi có thể đến dần qua kết nối mạng, trong nhiều lần dữ liệu được chuyển đến hệ thống xử lý của trình duyệt. Trong trường hợp thường gặp, browser bắt đầu đọc và phân tích HTML **trong lúc vẫn chờ những byte phía sau**.

Sơ đồ khái niệm:

~~~text
Máy chủ / CDN / proxy
  │
  │ Gửi phản hồi text/html theo thời gian
  ▼
Mạng + HTTP + giải nén (nếu có)
  │
  │ Dòng byte đã giải nén
  ▼
Bộ xác định mã hóa và giải mã ký tự
  │
  │ Ký tự Unicode
  ▼
HTML tokenizer (máy trạng thái)
  │
  │ Token: start tag, end tag, text, comment, DOCTYPE...
  ▼
HTML tree builder
  │
  │ Tạo/sửa các nút trong Document
  ▼
DOM đang tăng dần
  │
  ├─ Phát hiện tài nguyên: CSS, JS, ảnh, font...
  └─ Style + layout + paint khi trình duyệt thấy thích hợp
                │
                ▼
            Người dùng
~~~

Đây là **mô hình học tập**. Trên thực tế, trình duyệt có buffer, thread, scheduler và nhiều bước tối ưu hóa; các giai đoạn có thể chồng lấp và không nhất thiết tuần tự một-một theo từng byte.

### 1.1. Bốn sự kiện không nên đánh đồng

| Hiện tượng | Ý nghĩa | Có bắt buộc kéo theo hiện tượng tiếp theo ngay không? |
| --- | --- | --- |
| **Có byte mới từ mạng** | Một phần response body đến trình duyệt. | **Không**; có thể còn đang giải nén, xác định encoding hoặc chờ token hoàn chỉnh. |
| **Có token HTML mới** | Tokenizer nhận đủ dữ liệu để phát ra một đơn vị cú pháp. | **Không**; tree builder có thể xử lý token theo các quy tắc phức tạp. |
| **Có node DOM mới** | Tree builder thêm hoặc điều chỉnh một phần tài liệu. | **Không**; style, font, CSS hoặc scheduler có thể trì hoãn vẽ. |
| **Người dùng thấy nội dung** | Trình duyệt thực hiện layout/paint/compositing và khung hình hiển thị. | **Không**; phần còn lại của HTML, ảnh hoặc JS vẫn có thể đang tải. |

Ví dụ một trang có thể hiện tiêu đề **“Thông tin chuyến đi”** khi phần thân HTML phía sau chưa tới. Ngược lại, browser đã có DOM của tiêu đề nhưng chưa vẽ vì đang chờ stylesheet có ảnh hưởng tới lần hiển thị đầu, hoặc vì trình duyệt quyết định đợi thêm dữ liệu. **Streaming tạo cơ hội tiến triển sớm, không cam kết một lần paint cho mỗi chunk.**

### 1.2. “Streaming HTML” có nhất thiết dùng HTTP chunked không?

**Không.** Cần phân biệt:

- **Streaming ở cấp ứng dụng**: máy chủ đưa dữ liệu HTML ra từng phần thay vì kết xuất toàn bộ rồi mới gửi.
- **Streaming ở cấp kết nối**: browser nhận dữ liệu tăng dần trong quá trình response diễn ra.
- **HTTP/1.1 Transfer-Encoding: chunked**: một phương án đóng khung nội dung khi độ dài chưa biết trước trong HTTP/1.1.
- **HTTP/2 và HTTP/3**: có cơ chế frame/stream riêng; không sử dụng header `Transfer-Encoding: chunked` kiểu HTTP/1.1.

HTML parser **không phụ thuộc vào việc response phải có `Transfer-Encoding: chunked`**. Một response có `Content-Length` vẫn có thể đến tăng dần theo thời gian; các protocol mới vẫn có khả năng stream. Ranh giới chunk từ server, HTTP frame, TLS record và TCP segment **không được bảo đảm tương ứng** với ranh giới token hoặc node DOM.

### 1.3. Streaming không đồng nghĩa SSR hoặc hydration

- **SSR (server-side rendering)**: máy chủ tạo HTML; có thể tạo **toàn bộ trước**, hoặc **xuất từng phần theo luồng**.
- **Streaming SSR**: một phương án SSR phát nội dung HTML khi các phần đã sẵn sàng, có thể giúp shell xuất hiện trước những phần cần dữ liệu chậm.
- **Hydration**: JavaScript gắn hành vi tương tác vào markup đã được render; thường đến sau hoặc song song với HTML, **không phải điều kiện để HTML parser tạo DOM**.
- **Client-side rendering**: tải script rồi script tạo nhiều phần DOM; người dùng có thể thấy trang rỗng hoặc skeleton đến khi JS chạy nếu không có nội dung nền.

Bài học này nói về **HTML parser của browser**. Nó áp dụng cả khi nguồn HTML là server-rendered, static HTML hay dữ liệu đến chậm qua mạng.

## 2. Dữ liệu tới browser: byte, giải nén, encoding và ký tự

### 2.1. Từ phản hồi HTTP tới dòng ký tự

Một phản hồi điển hình:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Transfer-Encoding: chunked

...phần thân HTML được truyền tăng dần...
~~~

Đây là **ví dụ cú pháp HTTP/1.1**, không phải phản hồi đầy đủ ở mức byte của thuật toán mã hóa chunked. Trong HTTP/2 hoặc HTTP/3 không cần `Transfer-Encoding: chunked` để truyền tăng dần.

Browser phải xử lý nhiều vấn đề trước khi HTML tokenizer nhận ký tự:

1. Nhận các byte qua kết nối; dữ liệu có thể nằm trong buffer.
2. Giải nén **gzip/Brotli/Zstandard** nếu response dùng `Content-Encoding` tương ứng.
3. Xác định **character encoding** (ưu tiên tín hiệu thích hợp như header HTTP và BOM, có thể xem khai báo trong HTML theo thuật toán chuẩn).
4. Giải mã bytes thành ký tự Unicode.
5. Đưa các ký tự cho HTML tokenizer.

Thứ tự nội bộ có thể được tối ưu hóa; bảng trên giải thích khái niệm chứ không mô tả pipeline cố định của mọi trình duyệt.

### 2.2. Tại sao có thể chia chunk giữa một ký tự Unicode?

Văn bản tiếng Việt ở UTF-8 có nhiều ký tự được biểu diễn bằng **nhiều byte**. Ví dụ:

~~~text
Chuỗi: "Việt"
Ký tự "ệ" trong UTF-8 dùng nhiều byte.

Chunk A: ...byte đầu của một ký tự...
Chunk B: ...những byte tiếp theo...
~~~

Khi mạng giao dữ liệu đúng chỗ giữa một ký tự, một bộ giải mã **có trạng thái** phải giữ byte chưa đủ cho đến khi có byte tiếp theo. Browser **không được coi mỗi chunk là một chuỗi UTF-8 hoàn toàn độc lập** theo cách làm hỏng ký tự.

Điều này quan trọng khi bạn **tự xử lý streaming trong JavaScript** bằng `fetch()`: nên dùng `TextDecoderStream` hoặc `TextDecoder.decode(value, {stream: true})`, không tự chuyển mỗi `Uint8Array` thành text theo cách mất trạng thái.

Ví dụ minh họa ý tưởng JavaScript (phần này đọc một response được fetch bằng JS, **khác** với parser điều hướng trang):

~~~js
async function readTextStream(url) {
  const response = await fetch(url);

  if (!response.ok || !response.body) {
    throw new Error("Không có response stream hợp lệ");
  }

  const reader = response.body
    .pipeThrough(new TextDecoderStream("utf-8"))
    .getReader();

  while (true) {
    const result = await reader.read();
    if (result.done) break;

    console.log("Đã giải mã thêm:", result.value);
  }
}
~~~

Code này **chỉ log chuỗi đã giải mã**, không tự tạo DOM của response hay thay cơ chế HTML parser cho một navigation. `TextDecoderStream` sẽ giữ trạng thái khi một ký tự UTF-8 bị chia giữa các chunk byte. Một số môi trường không hỗ trợ streaming API tương ứng cần cách xử lý khác.

### 2.3. Encoding phải được khai báo rõ và sớm

Trong HTML, sử dụng:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Trang tiếng Việt</title>
  </head>
  <body>
    <h1>Học HTML theo luồng</h1>
  </body>
</html>
~~~

Và cấu hình server xuất header thích hợp:

~~~http
Content-Type: text/html; charset=utf-8
~~~

Khi khai báo `<meta charset>` được dùng để xác định encoding, HTML Standard quy định vị trí khai báo phải nằm **trong 1024 byte đầu của tài liệu**. Đưa nó sớm trong `<head>` để giảm nguy cơ browser phải suy đoán/mã hóa lại nội dung nhận trước đó.

Nếu khai báo encoding mâu thuẫn hoặc xuất hiện quá muộn, browser có thể cần thay đổi cách giải mã/tái phân tích tùy thuật toán phát hiện, dẫn đến trải nghiệm không ổn định. **Đừng dựa vào việc trình duyệt “sẽ đoán đúng” ký tự tiếng Việt.**

### 2.4. Byte stream không có ranh giới thẻ

Một chuỗi HTML:

~~~html
<p class="message">Xin chào &amp; chúc học tốt!</p>
~~~

Có thể đến theo những đoạn **minh họa** sau:

~~~text
Đoạn 1: <p cl
Đoạn 2: ass="message">Xin chào &am
Đoạn 3: p; chúc học tốt!</
Đoạn 4: p>
~~~

Không đoạn nào tương ứng trọn một “đơn vị cú pháp”, nhưng parser phải tạo DOM cuối giống với khi nhận chuỗi liên tục, miễn dữ liệu cuối cùng giống nhau và không có tác động phụ bất thường như script/document.write.

- `<p cl` chưa đủ thành một start-tag token.
- `&am` có thể là đầu của character reference `&amp;`, cần thêm ký tự để xác định.
- `</` chưa đủ thành end-tag token.
- Text nằm giữa có thể đã được xử lý từng phần, nhưng nội dung cuối phải đúng theo thuật toán.

**Đừng lập trình giả định** “một server `res.write()` = một thẻ HTML” hoặc “mỗi chunk = một DOM node”.

## 3. Hai giai đoạn của HTML parser: tokenizer và tree builder

HTML Standard mô tả **HTML parsing algorithm** bằng hai giai đoạn liên kết chặt:

1. **Tokenization:** duyệt các ký tự qua một **máy trạng thái** và phát ra token: DOCTYPE, thẻ mở, thẻ đóng, comment, character, EOF...
2. **Tree construction:** xử lý các token theo **insertion mode**, **stack of open elements** và các quy tắc sửa lỗi để tạo/sửa nút trong `Document`.

Điểm quan trọng: tree builder **có thể ảnh hưởng trạng thái của tokenizer** (ví dụ khi xử lý `<script>`, `<style>`, `<textarea>` hoặc một số nội dung đặc biệt). Vì vậy không nên tưởng tượng đây là hai chương trình hoàn toàn độc lập đọc hai bản sao HTML.

### 3.1. Tokenizer là máy trạng thái, không phải regex đơn giản

Ví dụ:

~~~html
<h1 class="title">Bài học</h1>
~~~

Có thể hình dung tokenizer tạo:

~~~text
StartTag: h1; attribute class="title"
Character: "Bài học"
EndTag: h1
~~~

Nhưng trong thực tế, xử lý ký tự và lỗi có nhiều trạng thái:

- **Data state** cho nội dung thông thường.
- **Tag open / tag name state** để đọc tên phần tử.
- **Attribute name/value states** để đọc thuộc tính.
- **Character reference states** khi gặp `&`.
- **RCDATA/RAWTEXT/script data states** ở các phần tử có quy tắc riêng.
- **Comment / DOCTYPE states** và những trường hợp phục hồi lỗi.

Một thẻ mở có thể bị chia giữa nhiều lần nhận dữ liệu; parser **giữ trạng thái hiện tại** rồi tiếp tục khi có ký tự tiếp theo, không tự đóng mọi thẻ chỉ vì tạm thời hết byte mạng.

### 3.2. Tree builder tạo cấu trúc, không sao chép văn bản y nguyên

Ví dụ:

~~~html
<p>Đoạn thứ nhất
<p>Đoạn thứ hai
~~~

Dù không có `</p>` được viết tường minh, HTML parser có thể tự đóng đoạn trước khi gặp thẻ `<p>` kế tiếp theo quy tắc. DOM kỳ vọng:

~~~text
body
├─ p → "Đoạn thứ nhất"
└─ p → "Đoạn thứ hai"
~~~

Ví dụ khác:

~~~html
<table>
  <tr><td>Giá trị</td></tr>
</table>
~~~

Khi dùng HTML parser chuẩn, DOM có thể chứa `<tbody>` được parser tạo **ngầm** dù HTML nguồn không viết ra. Do đó “View Source” và “Elements” có thể khác nhau mà **không chứng minh JavaScript đã chỉnh sửa DOM**.

### 3.3. Parser có quy tắc phục hồi HTML sai

~~~html
<p>Giới thiệu <strong>HTML</p>
<p>Đoạn tiếp theo</p>
~~~

Cấu trúc không cân bằng; parser dùng các quy tắc lỗi HTML để tạo cây DOM. Kết quả có thể không đúng với dự đoán bằng cách “nối thẻ” đơn giản. **Không viết HTML lỗi rồi trông chờ parser tự cứu mọi trường hợp**: khả năng phục hồi giúp browser hiển thị, nhưng kết quả ngữ nghĩa, vùng nhấn và thứ tự đọc có thể sai.

### 3.4. Ký tự chưa đủ trong một token

Tại thời điểm tạm dừng:

~~~text
Đã nhận:   <a href="/tai-
Chưa nhận: lieu">Đọc tài liệu</a>
~~~

Không nên dự đoán “trình duyệt đã tạo một liên kết `<a>` với URL chưa đủ”. Tokenizer có thể đang xử lý **attribute value state**, và start-tag token **chưa được phát ra** cho tree builder. Khi dữ liệu tiếp tục, token mới đủ để tạo node liên kết.

Tương tự:

~~~text
Đã nhận: <p>AT&
Chưa nhận: amp;T</p>
~~~

Tokenizer phải giải quyết character reference theo quy tắc. Người quan sát không nên dựa vào “chữ cuối cùng đang hiện” khi response chưa hoàn tất; có thể phải đợi ký tự sau để xác định cách giải mã.

### 3.5. Kết thúc mạng khác với tạm chưa có dữ liệu

| Tình huống | Cách hiểu |
| --- | --- |
| **Chưa nhận thêm byte, kết nối còn mở** | Parser có thể **chờ thêm ký tự**; đây không phải EOF. |
| **Response kết thúc bình thường** | Parser nhận **EOF token**, hoàn tất các bước kết thúc theo thuật toán. |
| **Kết nối bị cắt/mạng lỗi** | Tài liệu có thể không hoàn chỉnh; browser có thể đã tạo một phần DOM và báo lỗi tải, cần kiểm tra thực tế. |
| **Có khoảng trắng/nội dung phía sau** | Parser tiếp tục xử lý nếu response còn ký tự; không phải mọi byte cuối đều tạo node mới. |

Điểm này đặc biệt quan trọng với **server streaming**: nếu server giữ kết nối mở nhưng chưa kết thúc response, `DOMContentLoaded` của document thường **chưa thể bắn** cho đến khi parsing thực sự hoàn thành, dù phần đầu trang đã hiển thị.

## 4. Bài mô phỏng: parser nhận HTML theo từng đoạn

Giả sử máy chủ tạo **một response duy nhất**, nhưng phát nội dung ở ba thời điểm. Các đoạn chỉ nhằm minh họa sự tiến triển; ranh giới do mạng giao cho browser có thể khác.

### 4.1. Đoạn A: shell và nội dung cốt lõi

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tra cứu tài liệu</title>
</head>
<body>
  <main>
    <h1>Tra cứu tài liệu</h1>
    <p>
      Nếu kết quả chưa đến, bạn vẫn có thể dùng
      <a href="/tai-lieu">danh sách tài liệu</a>.
    </p>
~~~

Sau khi parser nhận đủ các token tương ứng và chưa gặp trở ngại, nó **có thể** tạo:

~~~text
html
├─ head
│  ├─ meta charset
│  ├─ meta viewport
│  └─ title
└─ body
   └─ main
      ├─ h1 → "Tra cứu tài liệu"
      └─ p  → đoạn văn + liên kết /tai-lieu
~~~

Để `<main>` chưa đóng cuối đoạn A **không phải lỗi**, vì response đang được truyền tiếp. Parser giữ stack các phần tử mở và tiếp tục khi có ký tự mới.

Browser **có thể hiển thị** `h1` và đoạn văn trước khi có đoạn B, nhưng không có quy tắc “hễ server `write` xong đoạn A thì nhất định paint ngay”. Buffer, style và scheduler vẫn ảnh hưởng.

### 4.2. Đoạn B: nội dung đến sau

~~~html
    <section aria-labelledby="result-title">
      <h2 id="result-title">Kết quả tra cứu</h2>
      <ul>
        <li><a href="/tai-lieu/html">HTML cơ bản</a></li>
        <li><a href="/tai-lieu/bieu-mau">Biểu mẫu dễ tiếp cận</a></li>
      </ul>
    </section>
~~~

Khi B đến, tree builder tạo thêm `<section>`, `<h2>`, `<ul>` và các node liên kết bên trong `<main>` đã có. Nó **không xây dựng lại toàn bộ DOM từ đầu chỉ vì nhận thêm một đoạn**, mặc dù trình duyệt có thể tính lại style/layout và một số điều kiện hiếm liên quan encoding/script có thể khiến xử lý phức tạp hơn.

### 4.3. Đoạn C: đóng tài liệu

~~~html
  </main>
</body>
</html>
~~~

Cộng A + B + C thành một chuỗi sẽ tạo một tài liệu HTML hợp lệ. Khi toàn bộ response kết thúc và những điều kiện liên quan tới parser được xử lý, tài liệu tiến tới trạng thái đã parse xong.

**Lưu ý phương pháp:** Browser không xem “A”, “B”, “C” là ba tài liệu HTML riêng. Đây là **các phần của một response text/html**, được tokenizer tiêu thụ theo thứ tự.

### 4.4. Tình huống không may: lỗi khi chỉ có A

Nếu máy chủ gửi A rồi kết nối hỏng trước khi gửi B/C:

- Browser có thể đã có `h1`, `p` và liên kết.
- Nội dung quan trọng trong đoạn A nên vẫn **có nghĩa và có đường thao tác dự phòng**.
- Không được khẳng định người dùng chắc chắn nhận được một trang “thành công” vì phần dữ liệu kết quả B chưa đến.
- Với form thực, backend phải cung cấp đường xử lý và thông báo riêng; không dựa vào sự tồn tại của các nút HTML để kết luận nghiệp vụ hoàn tất.

Đây là lý do trong giao diện bền vững, phần đầu trang nên chứa **tên trang, trạng thái phù hợp, điều hướng chính và cách tiếp tục** ngay cả khi phần sau bị trì hoãn.

## 5. Script có thể làm parser tạm dừng khi HTML vẫn đang tới

### 5.1. Script cổ điển đồng bộ thường chặn HTML parser

~~~html
<h1>Phần đầu đã có</h1>

<script src="/assets/legacy.js"></script>

<p>Phần tiếp theo trong tài liệu.</p>
~~~

Với **classic script** thông thường không có `async`/`defer`, browser cần tải (nếu từ file) và thực thi script **trước khi parser tiếp tục xử lý phần HTML phía sau**. Đây là **parser-blocking script**.

Hệ quả:

- DOM có thể đã chứa `<h1>`.
- Parser có thể tạm dừng trước `<p>` trong lúc chờ `legacy.js`.
- Mạng **có thể vẫn nhận thêm byte HTML vào buffer**; “parser bị chặn” **không đồng nghĩa** “TCP ngừng truyền dữ liệu”.
- Thời gian chờ script làm thời điểm parse xong và `DOMContentLoaded` đến muộn.
- Không nên đặt một script đồng bộ nặng ngay trước phần nội dung cốt lõi mà người dùng cần.

### 5.2. Script chạy trong lúc parse chỉ thấy phần DOM đã tạo trước đó

~~~html
<h1 id="before-script">Nội dung phía trước</h1>

<script>
  console.log(Boolean(
    document.getElementById("before-script")
  )); // true

  console.log(Boolean(
    document.getElementById("after-script")
  )); // thường false tại thời điểm script này chạy
</script>

<p id="after-script">Nội dung phía sau</p>
~~~

Khi parser gặp script inline đồng bộ và chạy nó, phần tử phía sau **chưa được parser thêm vào DOM**. Dù byte cho phần đó **có thể đã tới network buffer**, kết quả `getElementById("after-script")` lúc ấy vẫn thường là `null`.

**Không nhầm byte đã tải với DOM đã được tạo.** Nếu JS cần tất cả phần tử, dùng `defer`, module theo quy tắc phù hợp, đặt script ở cuối body hoặc kiểm tra `DOMContentLoaded`.

### 5.3. `async`, `defer` và module khác nhau

~~~html
<head>
  <!-- Classic script; chạy sau khi parse xong, trước DOMContentLoaded -->
  <script defer src="/assets/interface.js"></script>

  <!-- Classic script độc lập; thực thi khi sẵn sàng -->
  <script async src="/assets/analytics.js"></script>

  <!-- Module mặc định có hành vi gần defer -->
  <script type="module" src="/assets/app.js"></script>
</head>
~~~

| Loại script | Có chặn parser trong lúc tải như classic script đồng bộ không? | Thời điểm thực thi điển hình | Liên hệ `DOMContentLoaded` |
| --- | --- | --- | --- |
| `<script src="x.js">` | **Có** với parser-inserted classic script thông thường. | Khi parser gặp, sau khi tải/điều kiện phụ thuộc cho phép. | Parser chưa thể hoàn tất trước khi script chạy. |
| `<script>...inline...</script>` | **Có** trong lúc chạy. | Ngay khi parser xử lý phần tử script. | Có thể trì hoãn parse và DCL. |
| `<script defer src="x.js">` | Không chặn parser như classic script thường. | Sau khi HTML được parse, theo thứ tự script `defer` thích hợp. | **DCL đợi** deferred scripts tải và chạy. |
| `<script async src="x.js">` | Không giữ parser chờ tải; khi thực thi vẫn dùng main thread và có thể gây gián đoạn. | Khi script sẵn sàng; không bảo đảm thứ tự tương đối. | **DCL không chờ** async script theo quy tắc thông thường. |
| `<script type="module" src="x.js">` | Mặc định không parser-blocking theo cách classic script thường. | Sau parse theo hành vi module mặc định, xét các dependency. | DCL chờ module script phù hợp thực thi. |
| `<script type="module" async src="x.js">` | Không chặn parser trong lúc tải. | Khi module và dependency sẵn sàng, có thể chạy khi parser chưa xong. | Không dùng giả định thứ tự như module mặc định. |

Chú ý:

- `defer` **không có tác dụng hữu ích cho inline classic script không có `src`**.
- Module script **đã defer theo mặc định**; thêm `defer` không biến nó thành loại script khác.
- `async` và `defer` không phải hai cách viết tương đương.
- Một script `async` có thể chạy ở những thời điểm khó dự đoán; **đừng dựa vào thứ tự thực thi** giữa nhiều script async độc lập.
- `type="module"` còn chịu các quy tắc load dependency và thực thi module; các tình huống như top-level await có thể làm thời điểm hoàn tất phức tạp hơn.

### 5.4. CSS có chặn HTML parser không?

Một stylesheet bình thường:

~~~html
<link rel="stylesheet" href="/assets/site.css">
<h1>Chào bạn</h1>
~~~

Thông thường, việc tải CSS **không trực tiếp tạm dừng HTML tokenizer/tree builder** như một classic script parser-blocking. Tuy vậy CSS có thể:

- Chặn hoặc trì hoãn **render** để tránh trình bày nội dung sai kiểu.
- Khiến **script parser-blocking phía sau phải đợi** các stylesheet đã parse mà đang chặn script.
- Khiến **deferred/module scripts đợi** theo quy tắc liên quan; do đó có thể **gián tiếp trì hoãn `DOMContentLoaded`**.

Mẫu có tương tác CSS/script:

~~~html
<link rel="stylesheet" href="/assets/slow.css">

<script src="/assets/classic.js"></script>

<h1>Nội dung sau script</h1>
~~~

Classic script cần thấy styles tương ứng trước khi đọc thông tin style/layout một cách nhất quán, nên browser có thể **đợi stylesheet trước khi thực thi script**; vì script đang chặn parser, nội dung `<h1>` phía sau cũng bị hoãn. Không kết luận “stylesheet luôn chặn parser” — quan hệ chính ở đây là **CSS → script chờ → parser chờ**.

### 5.5. Preload scanner có thể nhìn trước nhưng không phải DOM parser thứ hai

Các browser hiện đại thường có cơ chế **speculative/preload scanner** để phát hiện tham chiếu tài nguyên phía trước, kể cả khi parser chính đang bị script chặn.

Ví dụ:

~~~html
<script src="/assets/slow.js"></script>
<link rel="stylesheet" href="/assets/next.css">
<img src="/images/banner.webp" alt="Tài liệu học">
~~~

Một scanner có thể nhận ra URL CSS/ảnh và bắt đầu **fetch sớm**, dù parser chính chưa xử lý những phần tử này thành DOM. Vì vậy trong Network có thể thấy request tài nguyên bắt đầu **trước khi bạn thấy node tương ứng xuất hiện trong Elements**.

Không nên coi đây là cam kết của HTML Standard rằng **mọi tài nguyên luôn được phát hiện trước**, hoặc rằng scanner sẽ chính xác trong mọi trường hợp JavaScript có thể sửa nội dung. Nó là một chiến lược tối ưu hóa của browser, chịu giới hạn và khác biệt giữa các engine.

### 5.6. `document.write()` làm trường hợp parser phức tạp hơn

~~~html
<script>
  document.write("<p>Đoạn do script tạo trong lúc parse.</p>");
</script>
~~~

`document.write()` có thể đưa ký tự vào dòng dữ liệu đang được parser xử lý và tạo tình huống **reentrant parsing**; HTML Standard mô tả các quy tắc quản lý độ sâu script và tạm dừng parser. Với các luồng tải đặc biệt, `document.write()` còn có thể bị bỏ qua hoặc gây hành vi khó đoán.

**Đừng dùng `document.write()` như một kỹ thuật streaming SSR hoặc dựng UI hiện đại.** Khi cần tạo nội dung từ JS sau khi trang chạy, dùng DOM API phù hợp, hoặc tốt hơn xuất nội dung HTML thật từ server để người dùng vẫn có nội dung nền.

## 6. `readyState`, `DOMContentLoaded` và `load` trong một trang nhận HTML chậm

### 6.1. Ba trạng thái của `document.readyState`

| Giá trị | Ý nghĩa |
| --- | --- |
| `"loading"` | Parser còn đang xử lý HTML document. |
| `"interactive"` | HTML đã được parse; các công việc như deferred/module scripts và resource loading có thể còn đang diễn ra. |
| `"complete"` | Document và các subresource liên quan đến sự kiện load đã hoàn tất theo quy tắc của browser. |

Lưu ý: `interactive` có thể xuất hiện **trước khi deferred/module scripts chạy xong**. Vì vậy `readyState !== "loading"` nghĩa là DOM đã được parse, nhưng không hứa rằng mọi script khởi tạo của ứng dụng đã hoàn tất.

### 6.2. Thứ tự sự kiện điển hình

~~~text
Bắt đầu điều hướng, nhận HTML
              │
              ▼
readyState = loading
              │  Parser nhận/tiêu thụ HTML tăng dần
              │  Có thể có node DOM và paint sớm
              │  Script đồng bộ có thể tạm chặn parser
              ▼
Parser hoàn thành tài liệu
              │
              ▼
readyState = interactive
              │  Deferred scripts/module mặc định
              │  được xử lý theo điều kiện phù hợp
              ▼
DOMContentLoaded
              │  Không đợi mọi ảnh/iframe/async script
              │  nhưng có thể bị gián tiếp chậm bởi CSS
              ▼
Tài nguyên cần chờ cho load hoàn tất
              │
              ▼
readyState = complete
              │
              ▼
window load
~~~

Sơ đồ giản lược: `readyState="complete"` xảy ra khi điều kiện hoàn thành phù hợp được đáp ứng, gắn với thời điểm phát `load`; tài nguyên lazy-loaded có thể tải **sau load**. Một số script/tác vụ theo lịch và request ứng dụng có thể kéo dài sau cả `load` — đó không có nghĩa HTML parser vẫn đang chạy.

### 6.3. `DOMContentLoaded` không phải “nội dung đầu tiên xuất hiện”

Nó xảy ra khi document đã được parse xong và các deferred/module scripts theo quy tắc đã chạy. Nếu server còn giữ response mở để gửi thêm HTML, `DOMContentLoaded` thường **chưa bắn**, kể cả khi người dùng đã đọc được `<h1>` và một phần bài viết.

Ngược lại, DCL có thể bắn **trước khi ảnh hoặc iframe tải xong**. Không dùng DCL để suy ra “mọi tài nguyên đã sẵn sàng”.

### 6.4. `load` không phải “người dùng thấy trang lần đầu”

`window.load` xảy ra khi trang và các tài nguyên liên quan hoàn tất, **không kể những tài nguyên được tải lười theo điều kiện liên quan**. Trong nhiều trang, người dùng đã thấy nội dung chính **rất lâu trước load**.

Nếu chỉ muốn bắt đầu một hành vi cần DOM, đừng mặc định đợi `load` rồi mới cho phép tương tác, vì ảnh lớn có thể khiến trải nghiệm chậm không cần thiết.

### 6.5. Đăng ký lắng nghe DCL đúng khi script có thể chạy muộn

~~~js
function enhancePage() {
  const heading = document.querySelector("h1");
  if (heading) {
    console.log("Trang đã có:", heading.textContent);
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", enhancePage, {
    once: true
  });
} else {
  enhancePage();
}
~~~

Mẫu này tránh trường hợp script `async` hoặc một module được import muộn chạy **sau khi DCL đã phát**, khiến listener thêm quá trễ không bao giờ chạy. Đây là JS tăng cường; nội dung HTML và khả năng đọc trang **không nên phụ thuộc vào `enhancePage()`**.

## 7. Khi nào DOM được tạo nhưng trang vẫn chưa vẽ?

Parser xây DOM là **một phần của pipeline**, không phải đồng nghĩa trình duyệt đã tạo pixel.

Một mô hình trình bày đơn giản:

~~~text
HTML → DOM ────────────────────┐
                              ├→ style calculation
CSS → CSSOM / quy tắc style ───┘        │
                                       ▼
                                    layout
                                       │
                                       ▼
                                   paint/composite
                                       │
                                       ▼
                                   màn hình
~~~

Các tình huống:

1. **CSS quan trọng chưa đến:** browser có thể chờ stylesheet chặn render, dù DOM phía đầu đã có.
2. **Font còn tải:** chữ có thể dùng font dự phòng, chờ hoặc đổi kiểu tùy `font-display` và chính sách browser.
3. **Script đồng bộ bận xử lý:** main thread bị chiếm, khiến paint không có cơ hội thực hiện ngay.
4. **HTML tới quá ít hoặc quá nhanh:** browser có thể gom việc lại để tối ưu, không vẽ sau từng byte.
5. **Nội dung ở ngoài viewport:** có DOM nhưng chưa có pixel hiển thị trong vùng nhìn.
6. **Phần tử bị CSS ẩn hoặc không được kết xuất:** DOM có thể tồn tại mà không hiển thị.
7. **Trình duyệt chưa quyết định thời điểm paint:** scheduler tối ưu hóa, thiết bị tiết kiệm năng lượng hoặc tab nền có hành vi khác.

### 7.1. Progressive rendering không phải một lời hứa tuyệt đối

“Progressive rendering” là khả năng người dùng thấy **một phần nội dung hữu ích** trước khi toàn bộ tài liệu/tài nguyên hoàn tất. Nó có thể cải thiện cảm nhận tốc độ, nhưng **không có thuộc tính HTML** kiểu `render-on-every-chunk` để bắt browser vẽ sau từng đợt nhận byte.

**Không đánh giá streaming chỉ bằng nhìn thấy màn hình có nhấp nháy**. Dùng Network/Performance và quan sát thời điểm DOM nhận nội dung, style/layout/paint, đồng thời thử trên kết nối chậm.

### 7.2. Ảnh không nhất thiết chặn HTML parser

~~~html
<h1>Thư viện ảnh</h1>
<img
  src="/images/large-photo.webp"
  alt="Minh họa thẻ ảnh trong HTML"
  width="800"
  height="450">
<p>Bài học về ảnh.</p>
~~~

Parser có thể tạo `<img>` và tiếp tục đọc `<p>` mà **không cần đợi byte ảnh tải xong**. Ảnh có thể tải riêng và ảnh hưởng thời điểm `load` theo quy tắc. Khai báo `width`/`height` giúp trình duyệt dự trữ tỷ lệ/không gian, giảm thay đổi bố cục khi ảnh đến.

Lưu ý: ảnh `loading="lazy"` có điều kiện tải khác; không suy ra mọi ảnh đều chờ đến trước `load`.

### 7.3. Đừng đặt nội dung chính sau một tài nguyên gây nghẽn không cần thiết

Chưa tốt:

~~~html
<body>
  <script src="/assets/very-large-blocking-library.js"></script>
  <main>
    <h1>Hướng dẫn đăng ký</h1>
    <p>Bạn có thể đọc nội dung này mà không cần JavaScript.</p>
  </main>
</body>
~~~

Nếu script tải chậm, **HTML phía sau chưa được parser xử lý** và người dùng có thể chưa thấy tiêu đề. Nếu script chỉ tăng cường UI, chọn tải sau hoặc dùng `defer`/module phù hợp để không chặn parser:

~~~html
<head>
  <meta charset="utf-8">
  <script defer src="/assets/enhancements.js"></script>
</head>
<body>
  <main>
    <h1>Hướng dẫn đăng ký</h1>
    <p>Nội dung hướng dẫn có sẵn trong HTML.</p>
  </main>
</body>
~~~

Mẫu này không tự giải quyết mọi vấn đề hiệu năng, nhưng **tránh parser phải đợi classic script như trường hợp đầu**. JS vẫn có thể tốn CPU hoặc tác động lúc chạy; hãy đo trên thiết bị thật.

## 8. Thiết kế HTML để phần nội dung đầu vẫn có ích

### 8.1. Đưa ngữ nghĩa và đường đi cơ bản lên trước

Một trang xử lý đúng khi tải chậm không chỉ là trang có “skeleton”. Nó nên có:

- `<!doctype html>` và `<html lang="vi">` đúng.
- `<meta charset="utf-8">` và `<meta name="viewport"...>` ở đầu.
- `<title>` phản ánh tên tài liệu.
- `<header>`, `<nav>`, `<main>`, `<h1>` rõ.
- Một đoạn mô tả **trạng thái thật** của nội dung và liên kết dùng được.
- Form native có `action`, `method`, `<label>` và `<button type="submit">` nếu có thao tác.
- Nội dung bổ sung có thể tới sau mà **không làm mất ý nghĩa phần trước**.

### 8.2. Ví dụ HTML bền vững với JS/CSS lỗi

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tra cứu tài liệu HTML</title>
    <link rel="stylesheet" href="/assets/site.css">
    <script defer src="/assets/enhance-search.js"></script>
  </head>

  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Thư viện Web</a></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/html">HTML</a></li>
          <li><a href="/ho-tro">Hỗ trợ</a></li>
        </ul>
      </nav>
    </header>

    <main id="main-content">
      <h1>Tra cứu tài liệu</h1>

      <p>
        Bạn có thể tìm tài liệu theo tên bài học.
        Nếu chưa có kết quả, hãy dùng
        <a href="/tai-lieu">danh sách tài liệu</a>.
      </p>

      <form action="/tai-lieu/tim-kiem" method="get" role="search">
        <label for="search-query">Từ khóa</label>
        <input
          id="search-query"
          name="q"
          type="search"
          required>

        <button type="submit">Tìm tài liệu</button>
      </form>

      <section aria-labelledby="result-heading">
        <h2 id="result-heading">Kết quả</h2>
        <p>
          Dữ liệu kết quả có thể đến chậm;
          phần hướng dẫn và ô tìm kiếm vẫn dùng được.
        </p>

        <!-- Server có thể xuất danh sách kết quả về sau. -->
      </section>
    </main>

    <footer>
      <p>Ví dụ HTML phát triển tăng cường lũy tiến.</p>
    </footer>
  </body>
</html>
~~~

**Giả định:** `/tai-lieu/tim-kiem` và các liên kết là URL ví dụ; backend phải có route thật. Dù `enhance-search.js` không tải, form GET vẫn có thể gửi request. Dù `site.css` không tải, các tiêu đề, nhãn và liên kết vẫn được đọc bằng cấu trúc HTML.

### 8.3. Nội dung kết quả đến muộn cần có ngữ cảnh

Một máy chủ streaming có thể gửi:

~~~html
<section aria-labelledby="result-heading">
  <h2 id="result-heading">Kết quả tra cứu</h2>
  <p>Kết quả sẽ xuất hiện trong phần này khi sẵn sàng.</p>
~~~

sau đó gửi:

~~~html
  <ul>
    <li><a href="/tai-lieu/html-01">HTML cơ bản</a></li>
    <li><a href="/tai-lieu/html-02">Biểu mẫu HTML</a></li>
  </ul>
</section>
~~~

Khi toàn bộ HTML đến, nếu câu “Kết quả sẽ xuất hiện…” vẫn tồn tại nhưng đã có danh sách, nó có thể trở thành **lời thông báo lỗi thời**. Cần quyết định một cách rõ:

- Xuất lời mở đầu trung tính như “Danh sách kết quả” thay vì một lời hứa phải xóa.
- Hoặc có cơ chế hợp lệ để cập nhật trạng thái **khi dữ liệu thật sự đến**, với JavaScript tùy chọn và fallback HTML đúng.
- Nếu chưa có dữ liệu, đừng tuyên bố “Đã tìm thấy 12 kết quả” khi backend chưa trả đủ.

**Không yêu cầu người dùng trông chờ vào việc một placeholder tự biến mất do DOM parser**. Parser chỉ chèn token HTML theo nguồn; nó **không tự biết** đoạn trạng thái cũ phải bị xóa khi phần kết quả đến.

## 9. Thử nghiệm streaming với máy chủ HTTP tối giản

Để quan sát chính xác sự khác biệt giữa **HTML tới dần** và **DOM đã hoàn tất**, ta cần một server có thể gửi phần đầu trước, rồi mới gửi phần sau.

Ví dụ sau dùng Node.js với module chuẩn `node:http` và **không phụ thuộc thư viện bên ngoài**. Đây là **mã minh họa để người học tự chạy trong một môi trường thử nghiệm**, không phải API production.

### 9.1. Máy chủ xuất ba phần HTML theo thời gian

Lưu đoạn sau thành `stream-demo.mjs` trong thư mục bài thực hành của bạn:

~~~js
import { createServer } from "node:http";

const server = createServer((request, response) => {
  if (request.url !== "/demo") {
    response.writeHead(404, {
      "Content-Type": "text/plain; charset=utf-8"
    });
    response.end("Không tìm thấy tài nguyên.");
    return;
  }

  response.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff"
  });

  // Phần 1: HTML nền tảng có thể được parser xử lý sớm.
  response.write(
    '<!doctype html>' +
    '<html lang="vi"><head>' +
    '<meta charset="utf-8">' +
    '<meta name="viewport" content="width=device-width, initial-scale=1">' +
    '<title>Thử nghiệm HTML streaming</title>' +
    '</head><body><main>' +
    '<h1>Thử nghiệm HTML streaming</h1>' +
    '<p>Đây là phần đầu. Bạn vẫn có thể ' +
    '<a href="/demo">tải lại trang</a>.</p>' +
    '<section aria-labelledby="list-title">' +
    '<h2 id="list-title">Tài liệu</h2>'
  );

  // Phần 2: giả lập truy vấn dữ liệu chậm.
  setTimeout(() => {
    if (response.destroyed) return;

    response.write(
      '<ul>' +
      '<li>HTML cơ bản</li>' +
      '<li>Biểu mẫu dễ tiếp cận</li>'
    );

    // Phần 3: kết thúc danh sách và tài liệu.
    setTimeout(() => {
      if (response.destroyed) return;

      response.end(
        '</ul></section>' +
        '</main></body></html>'
      );
    }, 1200);
  }, 1200);
});

server.listen(3000, () => {
  console.log("Mở http://localhost:3000/demo");
});
~~~

Cách thử trong một máy có Node.js:

~~~bash
node stream-demo.mjs
~~~

Sau đó mở `http://localhost:3000/demo` bằng một trình duyệt hiện đại. Nếu muốn xem dữ liệu qua terminal, có thể dùng công cụ HTTP phù hợp như:

~~~bash
curl -N -i http://localhost:3000/demo
~~~

`curl -N` yêu cầu curl giảm buffering ở phía output của chính nó; nó **không ra lệnh cho trình duyệt render**. Với ví dụ này, máy chủ viết ba lần, nhưng **không có bảo đảm browser nhận đúng ba chunk** hoặc paint đúng ba lần.

### 9.2. Kết quả dự kiến và giới hạn quan sát

| Thời điểm minh họa | Máy chủ làm gì? | Browser có thể làm gì? |
| --- | --- | --- |
| T0 | Gửi headers và HTML đầu. | Bắt đầu giải mã, parse, có thể hiển thị tiêu đề. |
| T0 + khoảng 1,2 giây | Gửi `<ul>` và hai `<li>`. | Thêm danh sách vào `<section>` đã có. |
| T0 + khoảng 2,4 giây | Gửi thẻ đóng, kết thúc response. | Xử lý EOF, hoàn tất parse và tiến tới DCL khi các điều kiện khác đáp ứng. |

Thời gian là **giá trị thử nghiệm**, không phải cam kết hiệu năng: event loop, môi trường mạng, proxy, browser và tải hệ thống có thể thay đổi.

Nếu bạn thấy **trang không vẽ từng đoạn** nhưng Network cho thấy response đang tăng dần, điều đó **không nhất thiết là sai**. Streaming đến browser và vẽ progressive là hai kết quả khác nhau. Có thể thử thay đổi kích thước HTML, vô hiệu hóa cache và quan sát Performance, nhưng không được rút ra kết luận phổ quát từ một thử nghiệm.

### 9.3. Vấn đề production: buffering ở server và proxy

Đoạn `response.write()` không bảo đảm dữ liệu tới ngay màn hình người dùng. Dữ liệu có thể được:

- Web framework hoặc template engine gom thành buffer.
- Middleware nén nội dung giữ dữ liệu đến khi có đủ block để tạo luồng nén hiệu quả.
- Reverse proxy/CDN buffer phản hồi trước khi chuyển cho client.
- HTTP/TLS stack gom thành frame/record hoặc TCP segment theo tối ưu hóa.
- Browser giữ trong buffer trước khi giải mã/tokenize/paint.

Với streaming production cần xem cấu hình **của cả đường đi**: application server, middleware, reverse proxy, CDN, compression, HTTP protocol và browser. Một số proxy có cơ chế tắt buffering theo cấu hình chuyên biệt, nhưng **không có một HTTP header chung duy nhất buộc mọi trung gian và mọi browser lập tức vẽ nội dung**.

**Tránh tối ưu bằng cách nhồi ký tự rác chỉ để “ép” paint.** Điều đó có thể gây tốn băng thông, bất ổn ngữ nghĩa và vẫn không bảo đảm kết quả trên mọi engine.

### 9.4. Headers và trạng thái phải được quyết định đủ sớm

Streaming có một giới hạn HTTP quan trọng: **khi headers và một phần body đã được gửi**, server thông thường **không thể đổi ngược status code `200 OK` thành `500`** nếu một bước nghiệp vụ phía sau thất bại.

Do đó:

- Không xuất sớm lời khẳng định “Đăng ký thành công” khi nghiệp vụ chưa hoàn thành.
- Phân biệt “Đang xử lý” với “Đã xử lý thành công”.
- Nếu phần kết quả tới muộn thất bại, cần cách mô tả lỗi rõ, không để trang nửa đúng nửa sai.
- Cân nhắc xử lý những điều kiện quyết định status/redirect **trước khi flush headers**.
- Nếu dùng framework chèn fallback hoặc error boundary vào stream, kiểm tra chính xác HTML được trả trong cả trường hợp lỗi.

Với response bị ngắt trước các thẻ đóng, browser có thể phục hồi một phần cấu trúc HTML, nhưng **đó không phải bằng chứng** phản hồi nghiệp vụ đã hoàn tất.

## 10. Streaming HTML khác với streaming nội dung qua `fetch()`

Đây là hai cơ chế thường bị nhập nhằng.

### 10.1. Điều hướng tài liệu thông thường

Người dùng truy cập:

~~~text
https://example.org/bai-hoc
~~~

Response có dạng:

~~~http
Content-Type: text/html; charset=utf-8
~~~

Browser dùng **document HTML parser** để giải mã, tokenize và dựng DOM của document trong lúc body tới dần, theo thuật toán HTML. Bạn **không cần gọi `fetch()` bằng JavaScript** để browser làm việc này.

### 10.2. Fetch một tài nguyên bằng JavaScript

~~~js
const response = await fetch("/du-lieu/ket-qua");
const text = await response.text();

console.log(text);
~~~

`Response.text()` thông thường phải đọc toàn bộ response body trước khi có một chuỗi text hoàn chỉnh. Điều đó **không nói gì về khả năng document parser của một navigation**.

Nếu cần đọc response tăng dần:

~~~js
const response = await fetch("/du-lieu/ket-qua");

if (!response.ok || !response.body) {
  throw new Error("Không thể đọc luồng phản hồi");
}

const reader = response.body
  .pipeThrough(new TextDecoderStream("utf-8"))
  .getReader();

while (true) {
  const { value, done } = await reader.read();
  if (done) break;

  console.log("Nhận thêm:", value);
}
~~~

Đoạn JS trên đọc một luồng response và **in ra text**; không tự khiến browser nhập đoạn text đó vào HTML parser của document hiện tại. Nếu muốn cập nhật DOM, ứng dụng phải có logic DOM riêng.

### 10.3. Không tự nối `innerHTML += chunk`

Ví dụ **không nên dùng**:

~~~js
// Chỉ là ví dụ sai về kiến trúc; đừng sao chép vào sản phẩm.
let html = "";

for (const chunk of chunks) {
  html += chunk;
  container.innerHTML = html;
}
~~~

Vấn đề:

- Mỗi lần gán lại `innerHTML` có thể parse **toàn bộ chuỗi** mới và thay thế subtree cũ.
- Các chunk có thể cắt giữa thẻ, thuộc tính, entity hoặc phần `<script>`; việc parse từng prefix như tài liệu hoàn chỉnh **không tương đương** HTML parser đang chờ dữ liệu trong navigation.
- Gán `innerHTML` với dữ liệu không tin cậy có nguy cơ **DOM XSS**.
- Có thể mất focus, giá trị input người dùng đang nhập, selection và event listener gắn vào node bị thay thế.
- Hiệu năng có thể giảm khi nội dung ngày càng lớn.

Nếu dữ liệu là **text thường**, dùng `textContent` hoặc `document.createTextNode()`. Nếu cần truyền cấu trúc phức tạp, hãy dùng **giao thức dữ liệu có ranh giới rõ** (ví dụ JSON Lines/SSE có parser riêng) và DOM API an toàn, hoặc để server trả HTML như một navigation thực thay vì giả lập parser bằng `innerHTML`.

### 10.4. Dữ liệu nhiều phần cần giao thức riêng

Nếu ứng dụng chủ động stream các bản ghi:

~~~text
{"type":"item","name":"HTML cơ bản"}
{"type":"item","name":"Biểu mẫu"}
~~~

Đây có thể là mô hình **NDJSON** hoặc giao thức ứng dụng khác. Vì một chunk mạng có thể cắt giữa một dòng JSON, client cần **buffer tới ranh giới bản ghi** rồi mới parse. Đó là kiến thức hữu ích nhưng **khác** thuật toán tokenization HTML.

**Không suy rằng browser sẽ “tự ghép JSON thành DOM”** chỉ vì `fetch()` có `ReadableStream`. Browser chỉ tự chạy **document HTML parser** trong những ngữ cảnh phù hợp với HTML document.

## 11. Tối ưu cấu trúc HTML và tài nguyên theo trình tự hữu ích

Mục tiêu của streaming là giảm khoảng thời gian người dùng thấy một trang trống hoặc không thể thao tác. Nhưng hiệu quả thường đến từ **cấu trúc nội dung** và **tổ chức tài nguyên**, không chỉ gọi `response.write()` nhiều lần.

### 11.1. Những thành phần nên có sớm

Trong `<head>`:

- `<meta charset="utf-8">` được khai báo sớm.
- `<meta name="viewport" content="width=device-width, initial-scale=1">` cho thiết bị di động.
- `<title>` có nghĩa.
- Stylesheet thiết yếu được tổ chức hợp lý; tránh chuỗi phụ thuộc không cần thiết.
- Script không thiết yếu **không chặn parser** khi có thể dùng `defer` hoặc `type="module"` phù hợp.

Trong `<body>`:

- Link bỏ qua điều hướng khi cần.
- `<h1>` và mô tả nhiệm vụ.
- Nội dung, liên kết hoặc form **hoạt động với HTML gốc**.
- Vị trí kết quả có tiêu đề, nội dung ban đầu có nghĩa.
- Nội dung bổ sung tùy thuộc dữ liệu chậm đặt sau nếu không phá ngữ nghĩa.

### 11.2. Không dùng script đồng bộ để tạo phần quan trọng duy nhất

Chưa tốt:

~~~html
<div id="main"></div>

<script src="/assets/render-entire-page.js"></script>
~~~

Nếu JS tải chậm, lỗi hoặc bị chặn, người dùng có thể chỉ thấy một vùng rỗng. Với một bài viết, hướng dẫn hoặc form đơn giản, nên có markup HTML chính ngay trong response.

Tốt hơn về **progressive enhancement**:

~~~html
<main id="main">
  <h1>Học HTML</h1>

  <p>
    Bạn có thể đọc bài học ngay cả khi script tăng cường
    không tải được.
  </p>

  <form action="/tim-kiem" method="get" role="search">
    <label for="query">Từ khóa</label>
    <input id="query" name="q" type="search" required>
    <button type="submit">Tìm bài học</button>
  </form>
</main>

<script defer src="/assets/enhance.js"></script>
~~~

Script chỉ nên cải thiện trải nghiệm; form gốc có route và server xử lý khi người dùng gửi.

### 11.3. Khi dữ liệu chậm, hãy có hành động thay thế

Ví dụ danh sách khóa học tải chậm:

~~~html
<section aria-labelledby="catalog-title">
  <h2 id="catalog-title">Danh sách khóa học</h2>

  <p>
    Nếu danh sách chưa có, bạn có thể
    <a href="/danh-muc">xem danh mục tổng quan</a>
    hoặc dùng chức năng tìm kiếm ở trên.
  </p>

  <!-- Danh sách chi tiết sẽ được server xuất ở phần sau. -->
</section>
~~~

Tài liệu vẫn có một đường thao tác. Nhưng nếu server không gửi kết quả cuối, **đừng gọi dữ liệu chưa có là lỗi hợp lệ tự động được khắc phục**; cần kết quả/khôi phục rõ ràng.

### 11.4. Nội dung tải muộn và tính tiếp cận

Khi server thêm node vào DOM trong khi người dùng đang đọc:

- **Không tự dịch chuyển focus** đến một thành phần vừa xuất hiện nếu người dùng không yêu cầu.
- Giữ thứ tự heading/landmark có nghĩa trong DOM cuối.
- Các vùng cập nhật động không nhất thiết được screen reader **tự thông báo** chỉ vì HTML parser chèn node; cần kiểm thử.
- Không đặt `aria-live` tràn lan trên một vùng có hàng trăm mục, dễ tạo công bố quá mức.
- Nếu có JS hỗ trợ thông báo kết quả đến muộn, dùng `role="status"` hoặc một mẫu live region **được kiểm thử** với nội dung ngắn, đúng lúc.
- Với nội dung quan trọng, cung cấp tiêu đề, nhãn và liên kết bình thường để người dùng chủ động tìm lại.
- Không phá DOM đang được focus bằng hydration hoặc thay node bất ngờ khi người dùng đang nhập.

**Streaming tăng khả năng hiển thị sớm**, nhưng không tự bảo đảm trải nghiệm công nghệ hỗ trợ. Tiêu chí WCAG vẫn phụ thuộc ngữ nghĩa, thứ tự đọc và hành vi thực.

### 11.5. Tài nguyên có thể tải sớm nhưng dữ liệu không được “sẵn” sớm

Một trang có `<link rel="preload">` có thể gợi ý browser tải một tài nguyên sớm, nhưng **preload không tự đưa tài nguyên đó vào DOM** và **không sửa thứ tự parser**.

~~~html
<link
  rel="preload"
  href="/fonts/site.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
~~~

Ví dụ này chỉ hướng dẫn browser tải font nếu phù hợp. `rel="preload"` có thể giúp hoặc gây lãng phí nếu dùng sai tài nguyên, thứ tự ưu tiên, CORS hoặc định dạng. Không thêm hàng loạt preload để “chữa” một server streaming bị buffering.

## 12. DevTools: quan sát dữ liệu tới dần và DOM được dựng khi nào

### 12.1. Thử bằng Network

Trong browser:

1. Mở Developer Tools → **Network**.
2. Bật **Disable cache** trong lúc DevTools đang mở.
3. Chọn cấu hình throttling phù hợp (ví dụ “Slow 3G” hoặc custom), nếu muốn mô phỏng mạng chậm.
4. Điều hướng đến route streaming hoặc tải lại.
5. Chọn request **document** chính (`text/html`), không nhầm với file JS/CSS.
6. Quan sát **Timing**, response headers, trạng thái, tài nguyên bắt đầu tải và thời điểm response hoàn tất.
7. So sánh với các request CSS, script, ảnh: có request nào bị đợi hoặc chặn không?
8. Xem mã phản hồi và nội dung đã nhận nếu DevTools hiển thị; **một số DevTools chỉ hiện response text sau khi request hoàn tất**.

**Không kết luận từ việc tab “Response” chưa có chữ** rằng browser chưa có DOM. Cách DevTools hiển thị text không phải mô hình chính xác của tokenizer.

### 12.2. Phân biệt TTFB và thời gian nhận hết response

- **TTFB (Time to First Byte)**: khoảng thời gian trước khi browser bắt đầu nhận byte đầu tiên từ response theo chỉ số tương ứng.
- **Response download duration**: thời gian nhận phần còn lại.
- **DOMContentLoaded**: mốc hoàn tất parse và script liên quan, **không phải byte đầu**.
- **Load**: mốc tài nguyên liên quan đến load hoàn tất, **không phải lần đầu có text**.
- **FCP (First Contentful Paint)**: đo lần đầu browser vẽ một nội dung thuộc loại tính là contentful; không nhất thiết bằng thời điểm token đầu tiên tới.

Ví dụ minh họa:

~~~text
0 ms       Bắt đầu navigation
120 ms     Response bắt đầu tới
200 ms     Parser đã có h1 trong DOM
350 ms     Browser có thể thực hiện FCP
1500 ms    HTML phần danh sách tới
2500 ms    Response kết thúc
2530 ms    DOMContentLoaded sau khi các điều kiện đáp ứng
3100 ms    Window load sau khi tài nguyên cần chờ hoàn tất
~~~

Các con số **chỉ là ví dụ giáo dục**, không phải dự đoán hay kết quả đo của máy bạn. Đặc biệt không có quan hệ bắt buộc “FCP phải luôn là 350 ms” hoặc “DCL luôn ngay sau responseEnd”.

### 12.3. Dùng Performance panel

Trong **Performance**:

- Ghi lại một lần tải trang.
- Tìm các phần **Network**, **Main**, **Parse HTML**, **Evaluate Script**, **Recalculate Style**, **Layout**, **Paint** khi browser có hiển thị các nhãn đó.
- Quan sát khoảng dừng của parser có trùng thời điểm script cổ điển tải/chạy không.
- So thời điểm DOM được thêm và paint; có khoảng cách đáng kể do style/JS không?
- Kiểm tra các long task hoặc layout shift khi phần kết quả tải sau xuất hiện.

Không phải mọi engine/phiên bản DevTools đặt tên sự kiện giống nhau. Đây là **phương pháp tìm bằng chứng**, không phải cam kết UI công cụ không thay đổi.

### 12.4. Mốc điều hướng bằng Navigation Timing API

Trong Console, sau khi trang tải đủ, có thể đọc:

~~~js
const navigation = performance.getEntriesByType("navigation")[0];

if (navigation) {
  console.table({
    responseStart: navigation.responseStart,
    responseEnd: navigation.responseEnd,
    domInteractive: navigation.domInteractive,
    domContentLoadedEventEnd:
      navigation.domContentLoadedEventEnd,
    loadEventEnd: navigation.loadEventEnd
  });
}
~~~

Các giá trị là thời gian tính từ time origin của navigation, thường theo mili giây. `responseStart` và `responseEnd` giúp đánh giá khoảng phản hồi HTML tới, nhưng **không cung cấp trực tiếp ranh giới mọi byte/chunk mà tokenizer đã đọc**.

Nếu `domInteractive` xảy ra gần `responseEnd`, đó là bình thường: parser chỉ hoàn thành sau khi xử lý toàn bộ tài liệu. Nhưng nội dung có thể đã được dựng/vẽ trước đó. Đừng coi `domInteractive` là thời điểm bắt đầu có DOM.

### 12.5. Quan sát `readyState` ngay trong trang

Một trang thử nghiệm có thể đặt script rất nhỏ trong `<head>`:

~~~html
<script>
  const trace = (label) => {
    console.log(label, document.readyState, performance.now());
  };

  trace("Script đầu head");

  document.addEventListener("readystatechange", () => {
    trace("readystatechange");
  });

  document.addEventListener("DOMContentLoaded", () => {
    trace("DOMContentLoaded");
  }, { once: true });

  window.addEventListener("load", () => {
    trace("load");
  }, { once: true });
</script>
~~~

Đây là script chẩn đoán **được thực thi trong lúc parse**, có thể làm parser tạm dừng trong thời gian ngắn. Đừng để logging nặng trong sản phẩm. Một listener đăng ký quá muộn có thể bỏ lỡ sự kiện; vì vậy đặt đoạn chẩn đoán sớm khi mục tiêu là quan sát toàn vòng đời.

**Điều phải tránh:** vì muốn thử streaming, thêm một script đồng bộ rất nặng làm mất chính lợi ích mà bạn đang kiểm tra.

### 12.6. `document.querySelector` giữa lúc parse

Đặt ngay sau phần tử đầu trong HTML thử:

~~~html
<h1 id="early-title">Nội dung đầu</h1>

<script>
  console.log("Có title:",
    Boolean(document.querySelector("#early-title")));

  console.log("Có footer:",
    Boolean(document.querySelector("#later-footer")));
</script>

<footer id="later-footer">Phần cuối trang</footer>
~~~

Khi script inline được parser thực thi, `#early-title` đã có, còn `#later-footer` thường chưa tồn tại. Đây là cách trực tiếp thể hiện **DOM phát triển theo thứ tự parser**. Nó không xác định được byte network đã tới đoạn footer hay chưa.

## 13. Tại sao server đã `write()` mà trình duyệt vẫn hiện trang trống?

Đừng vội quy kết “browser không biết streaming”. Có thể phân loại thành nhiều nguyên nhân.

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Headers/byte đầu tới muộn | Server còn chờ dữ liệu trước khi flush, TTFB lớn. | Network Timing, log thời điểm server bắt đầu write/flush. |
| Body chỉ tới đủ một lần ở cuối | Framework, nén, proxy/CDN hoặc HTTP layer buffer. | Thử trực tiếp origin, cấu hình proxy, xem thời điểm bytes đến. |
| Browser nhận byte, chưa có tag | Chunk dừng giữa tag/attribute/entity/UTF-8. | Kiểm tra HTML nối hoàn chỉnh và ranh giới thử nghiệm. |
| Có DOM nhưng chưa paint | Render-blocking CSS, main thread bận, browser gom paint. | Performance, disable/điều chỉnh stylesheet để kiểm chứng. |
| Node sau script không xuất hiện | Parser chờ classic script. | Network script, Performance Evaluate Script, thử `defer` phù hợp. |
| Tiêu đề có nhưng không có nội dung chính | Server chưa gửi phần chính hoặc dữ liệu thật chậm. | Log server và thời điểm response chunk. |
| Chờ `DOMContentLoaded` quá lâu | Response chưa kết thúc, parser bị chặn, deferred/module scripts chờ. | ReadyState + Network + tài nguyên liên quan. |
| Hình vẫn trắng dù HTML đã parse | CSS ẩn nội dung, chữ/ảnh bị che, JS thay DOM. | Elements computed styles, Accessibility Tree, thử tắt CSS/JS. |
| Chỉ còn nửa trang sau lỗi mạng | Response bị cắt hoặc server exception sau khi flush. | Network failed/aborted, log server; thiết kế lỗi rõ. |
| HTML có cấu trúc khác source | Parser tự sửa lỗi/lồng thẻ, `<tbody>` ngầm, hoặc JS đã sửa DOM. | So View Source, Elements, tắt JS, validator. |
| Tệp ảnh/JS hiện trong Network trước DOM node | Preload scanner/speculative discovery. | So Initiator/Timing, nhận biết fetch trước parse node. |
| UI chớp/nhảy khi dữ liệu tới | Chưa dự trữ kích thước, hydration thay node, CSS đổi. | Layout Shift trong Performance, DOM/CSS kiểm tra. |

### 13.1. Điều chỉnh đúng nút thắt

- **TTFB lớn** → xem truy vấn backend, cache, kết xuất shell, phân phối mạng.
- **Response bị buffer** → kiểm tra application/framework, compression, reverse proxy và CDN.
- **Parser bị script đồng bộ chặn** → cân nhắc `defer`/module/`async` đúng phụ thuộc.
- **DOM có nhưng paint chậm** → đo CSS, font, long tasks, layout.
- **Trang quá phụ thuộc JS** → đưa ngữ nghĩa và nội dung cơ bản vào HTML.
- **Lỗi khi stream phần sau** → thiết kế trạng thái lỗi và phản hồi có thể kiểm soát.
- **Bất đồng giữa source và DOM** → kiểm tra cú pháp, insertion mode, cấu trúc lồng và script.

**Không có một giải pháp duy nhất kiểu “bật streaming” chữa được tất cả vấn đề.** Cần xác định đang chậm ở khâu nào.

## 14. Bảo mật và tính đúng đắn khi xuất HTML thành nhiều phần

### 14.1. Mỗi chunk không phải một miền tin cậy riêng

Giả sử backend muốn chèn tên người dùng:

~~~js
// Ví dụ KHÔNG AN TOÀN.
response.write("<p>Xin chào, ");
response.write(untrustedName);
response.write("</p>");
~~~

Nếu `untrustedName` chứa cú pháp HTML, trình duyệt sẽ phân tích nó trong cùng luồng ký tự như phần còn lại. **Ranh giới `response.write` không làm dữ liệu không tin cậy trở nên an toàn.**

Ví dụ nguy hiểm về nguyên tắc: người dùng nhập một chuỗi có `<script>` hoặc một thẻ/attribute không mong muốn. Browser không coi dữ liệu do một chunk khác là văn bản thuần chỉ vì nó đến sau.

### 14.2. Escape theo ngữ cảnh trước khi xuất

Với văn bản đặt trong text node HTML, có thể minh họa:

~~~js
function escapeHtmlText(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

response.write("<p>Xin chào, ");
response.write(escapeHtmlText(untrustedName));
response.write("</p>");
~~~

Đây là hàm minh họa cho **ngữ cảnh nội dung văn bản**, không phải bộ mã hóa an toàn cho **mọi** nơi có thể chèn dữ liệu. Với thuộc tính HTML, URL, JavaScript, CSS, JSON trong script hoặc các ngữ cảnh khác, cần cơ chế escape/validation **phù hợp từng ngữ cảnh** và sử dụng templating framework đáng tin.

Khi xuất HTML trong nhiều lần write, server cần giữ cú pháp đúng và nhất quán:

- Không chèn dữ liệu người dùng thành tên thẻ/thuộc tính tùy ý.
- Không để phần HTML mở chưa đóng trộn lẫn các nhánh template vô tình.
- Không đặt dữ liệu riêng tư vào cache/proxy công khai.
- Không gửi sai Content-Type hoặc charset.
- Cấu hình CSP thích hợp nếu ứng dụng có JS, nhưng CSP **không thay thế escape đúng cách**.

### 14.3. Chạy script giữa luồng có rủi ro khi chưa hiểu parser

Một số framework streaming SSR sử dụng script nội tuyến để thay placeholder, kết nối hydration hoặc cập nhật nội dung bất đồng bộ. Đó là **giao thức cụ thể của framework**, không phải phần tử HTML tự có hành vi “thay nội dung về sau”.

Khi script bị chặn:

- Nội dung HTML đầu tiên vẫn cần thể hiện điều quan trọng.
- Không để dữ liệu duy nhất nằm trong một blob script không có phương án đọc.
- Không giả định script tự hoàn tất tác vụ hoặc công bố thành công nếu chưa thực hiện.
- Tránh chèn code không tin cậy thành nội dung `<script>`.

Nếu cần dữ liệu tải từng phần mà không phụ thuộc JS, hãy thiết kế HTML tự chứa có nội dung có nghĩa ở từng giai đoạn và xác định rõ giới hạn fallback khi mạng hỏng.

### 14.4. Tránh biến lỗi streaming thành lỗi dữ liệu

Nếu kết quả truy vấn cần kiểm tra quyền, **kiểm tra quyền trước khi xuất nội dung nhạy cảm**. Một khi byte riêng tư đã rời server, bạn không thể “thu hồi” chúng bằng cách trả một dòng HTML báo lỗi về sau.

Với form POST hoặc thao tác thay đổi dữ liệu:

- Không phát trang xác nhận thành công trước khi nghiệp vụ commit.
- Trả redirect/status hợp lệ trước khi body bắt đầu nếu route yêu cầu.
- Nếu streaming một trang kết quả dài, phân biệt phần dữ liệu đã xác nhận và phần còn đang xử lý.
- Xử lý idempotency/submit lặp theo nhu cầu nghiệp vụ, không coi progressive display là bằng chứng giao dịch thành công.

## 15. Những hiểu nhầm thường gặp

**Lỗi 1 — “Browser phải tải đủ HTML rồi mới tạo DOM”.** Thực tế parser thường làm việc **tăng dần** khi response tới.

**Lỗi 2 — “Mỗi HTTP chunk tương ứng một thẻ HTML”.** Ranh giới byte không phụ thuộc token; chunk có thể dừng giữa thẻ, thuộc tính, entity hoặc một ký tự UTF-8.

**Lỗi 3 — “Server `response.write()` nghĩa là browser paint ngay”.** Buffer, CSS, main thread và lịch vẽ có thể trì hoãn.

**Lỗi 4 — “Chưa thấy nội dung thì parser chắc chưa có DOM”.** Có thể DOM đã tạo nhưng render chưa diễn ra hoặc CSS đang ẩn.

**Lỗi 5 — “CSS luôn làm HTML parser ngừng”.** Stylesheet thường ảnh hưởng render, đồng thời có thể **gián tiếp** chặn parser qua classic script phải đợi CSS; cần phân biệt.

**Lỗi 6 — “Script `async` luôn chạy sau `DOMContentLoaded`”.** Async chạy khi sẵn sàng và có thể thực thi trước hoặc sau DCL; DCL không đợi nó theo quy tắc thông thường.

**Lỗi 7 — “`defer` làm script chạy lúc gặp thẻ”.** Nó dành cho classic external script, thường chạy sau parse, trước DCL.

**Lỗi 8 — “Module script mặc định giống classic script parser-blocking”.** Module mặc định có hành vi defer; kiểm tra dependency và các tình huống async.

**Lỗi 9 — “`DOMContentLoaded` nghĩa là tất cả ảnh đã tải”.** DCL liên quan parse và deferred/module scripts; ảnh thường có thể chưa xong.

**Lỗi 10 — “`load` là lần đầu trang hiển thị”.** Browser có thể paint trước load từ lâu.

**Lỗi 11 — “Parser chưa thấy dấu đóng `</main>` thì DOM `<main>` chưa tồn tại”.** Node có thể đã được tạo khi thẻ mở được xử lý; parser giữ stack tới khi đóng hoặc EOF.

**Lỗi 12 — “Trang HTML thiếu đóng thẻ sẽ giữ nguyên cấu trúc văn bản”.** Tree builder có quy tắc đóng ngầm/sửa lỗi; DOM có thể khác source.

**Lỗi 13 — “Preload scanner tạo DOM trước parser”.** Scanner tối ưu phát hiện tài nguyên, không thay tree builder.

**Lỗi 14 — “Chỉ cần `Transfer-Encoding: chunked` là streaming SSR”.** HTTP framing khác cơ chế tạo HTML từng phần và khác paint của browser.

**Lỗi 15 — “`fetch().text()` hoạt động tăng dần từng chunk”.** Thông thường nó trả chuỗi sau khi toàn bộ body được đọc; muốn xử lý dần phải dùng stream reader.

**Lỗi 16 — “`innerHTML += chunk` tái hiện đúng parser HTML”.** Nó parse lại prefix và thay DOM, có thể mất dữ liệu/focus và gây XSS.

**Lỗi 17 — “Dữ liệu người dùng ở chunk riêng thì không thể tạo thẻ”.** Browser nối dữ liệu thành dòng ký tự; phải escape theo ngữ cảnh.

**Lỗi 18 — “Ứng dụng có skeleton nên chắc là progressive rendering tốt”.** Skeleton có thể che nội dung thật; cần đo khả năng đọc và thao tác khi tài nguyên lỗi.

**Lỗi 19 — “Đã trả HTTP 200 là kết quả phía sau chắc thành công”.** Khi đã flush headers, lỗi backend sau đó không tự đổi status; phải xử lý trạng thái rõ ràng.

**Lỗi 20 — “Node mới được parser chèn sẽ luôn được screen reader đọc thành tiếng ngay”.** Khả năng công bố thay đổi phụ thuộc công nghệ hỗ trợ và thiết kế; cần kiểm thử ngữ nghĩa/announcement.

## 16. Bài thực hành

### Bài 1 — Xác định các tầng của pipeline

Một browser nhận dữ liệu:

~~~text
Chunk 1: <h1>Bài học</h
Chunk 2: 1><p>Xin chào &a
Chunk 3: mp; các bạn.</p>
~~~

Hãy trả lời:

1. Ở cuối chunk 1, parser có nhất thiết phát ra end-tag token `</h1>` chưa?
2. Ở cuối chunk 2, ký tự `&a` có nhất thiết đã trở thành dấu `&` trong DOM chưa?
3. Sau khi cả ba chunk đến, văn bản cuối của `<p>` nên là gì?
4. Chunk 1/2/3 có phải ranh giới của các node DOM không?

### Bài 2 — Có DOM trước, nhưng script chưa nhìn thấy phần sau

~~~html
<h1 id="first-heading">Trang học</h1>

<script>
  console.log(Boolean(document.getElementById("first-heading")));
  console.log(Boolean(document.getElementById("last-paragraph")));
</script>

<p id="last-paragraph">Đoạn sau script.</p>
~~~

Dự đoán hai kết quả console tại thời điểm script chạy. Giải thích vì sao **byte của đoạn cuối có thể đã tới nhưng node vẫn chưa tồn tại**.

### Bài 3 — Chọn script phù hợp

Bạn có ba file:

- `ui.js` cần toàn bộ DOM và chạy theo thứ tự với thư viện khác.
- `analytics.js` độc lập với DOM và các script khác.
- `main.js` là module nhập các module con, cần DOM hoàn chỉnh.

Hãy chọn cách dùng `defer`, `async` hoặc `type="module"` phù hợp, nêu ảnh hưởng lên parser và DCL. Vì sao không nên dùng `async` cho mã cần thứ tự phụ thuộc?

### Bài 4 — Lý giải các mốc tải

Một navigation thử nghiệm có mốc minh họa:

~~~text
responseStart = 110 ms
responseEnd   = 2.200 ms
domInteractive = 2.240 ms
DOMContentLoaded = 2.600 ms
load = 3.100 ms
FCP = 460 ms
~~~

Hỏi:

1. Người dùng **có thể** thấy nội dung trước `DOMContentLoaded` không? Bằng chứng?
2. Có thể nói browser chỉ tạo DOM ở 2.240 ms không?
3. Tại sao DCL có thể sau `responseEnd`?
4. Có được suy ra ảnh đã tải hết ở 460 ms không?
5. Các mốc này có chứng minh chính xác server phát bao nhiêu chunk không?

### Bài 5 — Viết shell HTML vẫn dùng được khi dữ liệu tới chậm

Thiết kế một trang “Tra cứu tài liệu” gồm:

1. `<!doctype html>`, `lang="vi"`, `meta charset` và viewport.
2. Tiêu đề `<h1>`, đoạn giải thích và link tới trang danh mục.
3. Một `<form action="/tai-lieu/tim" method="get">` có label, input tên `q` và nút submit.
4. `<section>` có heading cho danh sách kết quả.
5. Không cần JavaScript để gửi form.
6. Nếu kết quả được server phát sau, nội dung đầu **vẫn đúng và có nghĩa**.

Chỉ giả định route backend tồn tại trong môi trường kiểm thử; không tuyên bố trang tìm kiếm thực sự làm việc nếu chưa có route.

### Bài 6 — Quan sát một response chậm

Dùng ví dụ Node mục 9, hoặc một server thử nghiệm do bạn kiểm soát:

1. Mở trang trong DevTools Network với Disable cache.
2. Thử mạng nhanh rồi slow throttling.
3. Quan sát thời điểm HTML bắt đầu và kết thúc tải.
4. Ghi lại thời điểm `<h1>`, `<ul>` xuất hiện trong Elements.
5. Ghi lại FCP nếu có công cụ Performance.
6. So sánh `responseEnd`, `domInteractive` và DCL.
7. Thử tắt JavaScript/CSS: nội dung chính còn đọc được không?
8. Viết nhận xét về **điều quan sát được** và các yếu tố có thể gây buffering.

### Bài 7 — Phân biệt bốn sự cố

Cho bốn tình huống:

A. Server gửi byte ngay, nhưng proxy buffer cả body tới khi kết thúc.

B. Browser có HTML `<h1>`, nhưng trước nó có một classic script đồng bộ đang tải chậm.

C. Browser đã có DOM đầy đủ, nhưng CSS ẩn `main`.

D. Máy chủ trả phần đầu của một biểu mẫu rồi bị ngắt kết nối trước khi trả kết quả.

Hãy nêu: cần kiểm tra công cụ nào, điểm nghẽn ở đâu, tác động tới người dùng và cách sửa nguyên tắc.

### Bài 8 — Tìm lỗi an toàn khi stream HTML

Một backend viết:

~~~js
response.write('<p>Xin chào ');
response.write(userSuppliedName);
response.end('</p>');
~~~

Trả lời:

1. Vì sao việc tách thành ba lần `write` không bảo vệ khỏi XSS?
2. Cần xử lý `userSuppliedName` theo ngữ cảnh nào?
3. Nếu chèn dữ liệu vào `href="..."` thay vì text node, chỉ dùng hàm escape text có đủ không?
4. Nếu server đã gửi `200 OK` rồi mới phát hiện lỗi nghiệp vụ, có thể đổi status thành 500 bình thường không?

### Bài 9 — Nguồn HTML khác DOM

Dự đoán DOM cho:

~~~html
<body>
  <p>Một
  <p>Hai

  <table>
    <tr><td>Ba</td></tr>
  </table>
</body>
~~~

Hãy chỉ ra hai thay đổi mà HTML parser có thể thực hiện so với cách đếm thẻ viết tường minh. Vì sao không được kết luận chắc chắn có JavaScript sửa DOM chỉ vì Elements có `<tbody>`?

### Bài 10 — Bài phân tích tổng hợp

Một trang có cấu trúc:

~~~html
<head>
  <link rel="stylesheet" href="/slow.css">
  <script src="/slow.js"></script>
  <script defer src="/ui.js"></script>
</head>
<body>
  <h1>Hướng dẫn</h1>
  <img src="/large.jpg" alt="Ảnh minh họa" width="800" height="450">
  <form action="/gui" method="post">
    <label for="email">Email</label>
    <input id="email" name="email" type="email" required>
    <button type="submit">Gửi</button>
  </form>
</body>
~~~

1. Tài nguyên nào có thể làm parser chưa tới `<h1>`?
2. CSS tác động trực tiếp hay gián tiếp tới tiến trình đó?
3. Vì sao ảnh lớn không nhất thiết chặn parser tạo form?
4. DCL đợi gì trong cấu trúc này?
5. Khi script lỗi, làm sao giữ form vẫn dùng được?
6. Nếu mạng rất chậm, nên thay đổi gì để nội dung chính có cơ hội xuất hiện sớm hơn?

## 17. Gợi ý tự đối chiếu và đáp án

<details>
<summary>Mở gợi ý cho 10 bài thực hành</summary>

**Bài 1:**

1. Chưa: `</h` là một phần của end-tag token chưa hoàn chỉnh.
2. Chưa chắc: `&a` có thể là đầu character reference; parser cần ký tự tiếp theo để quyết định.
3. Văn bản cuối của `<p>`: **“Xin chào & các bạn.”** vì `&amp;` là dấu `&`.
4. Không: ranh giới chunk không tương ứng token hay DOM node.

**Bài 2:** Kết quả điển hình là `true` rồi `false`. Parser đã tạo `h1` nhưng dừng ở inline classic script trước khi tạo `p` sau nó. Byte có thể đã nằm trong network buffer nhưng chưa được parser tiêu thụ thành node.

**Bài 3 — Một phương án:**

~~~html
<script defer src="/lib.js"></script>
<script defer src="/ui.js"></script>
<script async src="/analytics.js"></script>
<script type="module" src="/main.js"></script>
~~~

`lib.js` và `ui.js` là external classic scripts và có thứ tự `defer` khi parser đã hoàn tất; `analytics.js` độc lập dùng `async`; module mặc định defer, chờ dependency theo quy tắc. DCL đợi các script defer/module phù hợp, không đợi async thông thường. Không dùng async cho script cần thứ tự vì thời điểm chạy phụ thuộc tải.

**Bài 4:** FCP ở 460 ms cho biết browser có thể đã vẽ nội dung trước DCL 2.600 ms; không chứng minh DOM chỉ được tạo ở 2.240 ms. DCL có thể chờ `defer`/module hoặc CSS ảnh hưởng gián tiếp. FCP không chứng minh ảnh lớn đã tải xong. Các mốc không tiết lộ số chunk.

**Bài 5 — Khung lời giải:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tra cứu tài liệu</title>
  </head>
  <body>
    <main>
      <h1>Tra cứu tài liệu</h1>

      <p>
        Nếu chưa thấy kết quả,
        <a href="/tai-lieu">xem danh mục tài liệu</a>.
      </p>

      <form action="/tai-lieu/tim" method="get">
        <label for="q">Từ khóa</label>
        <input id="q" name="q" type="search" required>
        <button type="submit">Tìm kiếm</button>
      </form>

      <section aria-labelledby="results-heading">
        <h2 id="results-heading">Kết quả tra cứu</h2>
        <p>Danh sách được cung cấp bên dưới khi có dữ liệu.</p>
      </section>
    </main>
  </body>
</html>
~~~

Để thực sự stream kết quả, server cần xuất nội dung theo thứ tự và quản lý trạng thái. Trong mã minh họa trên, `</section>` và phần đóng trang xuất ngay để dễ đọc cấu trúc; bạn có thể tách luồng tại điểm thích hợp khi có backend.

**Bài 6:** Phải ghi **mốc và quan sát thật** chứ không khẳng định browser luôn paint ba lần. DCL có thể muộn đến khi response kết thúc. Tắt JS/CSS mà nội dung/links vẫn đọc được là bằng chứng progressive enhancement, không phải bằng chứng server buffering đã được loại bỏ.

**Bài 7:**

- **A:** Nút thắt proxy buffering; kiểm tra origin và proxy/CDN, đo TTFB/đoạn nhận body.
- **B:** Parser-blocking classic script; kiểm tra Network/Performance, cân nhắc defer/module nếu phụ thuộc cho phép.
- **C:** DOM đã có nhưng CSS ẩn; kiểm tra Computed Styles và Elements, loại bỏ ẩn không cần thiết.
- **D:** Response bị ngắt; cần thông báo/trạng thái rõ và giải pháp tải lại/khôi phục, không coi phần form đã có là kết quả thành công.

**Bài 8:** Chunk chỉ là ranh giới truyền dữ liệu, browser vẫn xử lý cùng HTML stream. Escape theo **ngữ cảnh text node**. Chèn vào URL/attribute đòi hỏi validation và encoding phù hợp theo ngữ cảnh; escape text đơn giản không đủ. Sau khi headers/status đã flush, không thể đổi status sang 500 theo cách trả response mới thông thường.

**Bài 9:** Parser có thể **đóng ngầm hai đoạn `<p>`** và **thêm `<tbody>`** trong bảng. Các phần tử này được tạo bởi tree builder; không nhất thiết là dấu vết JavaScript.

**Bài 10:** Classic `/slow.js` có thể chặn parser trước `<h1>`. Stylesheet `/slow.css` có thể chậm trực tiếp về render và **gián tiếp làm script phải chờ**, kéo dài parser block. Ảnh tải tách biệt nên không nhất thiết ngăn parser tạo form. DCL đợi parser kết thúc và deferred `ui.js` phù hợp; async nếu có không được DCL chờ theo quy tắc thông thường. Để nội dung hiện sớm, cân nhắc chuyển script không thiết yếu sang `defer` và bảo đảm form native không lệ thuộc JS; đo tác động CSS, không hứa kết quả paint tức thời.

</details>

## 18. Ghi nhớ

- HTML parser **thường xử lý tăng dần** dòng ký tự nhận được khi response chưa hoàn tất; DOM có thể hình thành trước `DOMContentLoaded` và `load`.
- Dòng dữ liệu đi qua **HTTP/giải nén → xác định encoding/giải mã → tokenizer → tree builder → DOM**; việc hiển thị còn phụ thuộc style/layout/paint.
- **Chunk mạng, byte UTF-8, token HTML và DOM node có ranh giới khác nhau**. Một chunk có thể kết thúc giữa thẻ, thuộc tính, `&amp;` hoặc một ký tự Unicode.
- Tokenizer có **máy trạng thái**; tree builder có **insertion mode** và **stack of open elements**; parser có thể tự đóng `<p>` hoặc tạo `<tbody>` ngầm.
- Parser **tạm chờ byte tiếp theo** không phải xử lý EOF; khi response kết thúc bình thường mới hoàn tất parsing theo quy tắc.
- Classic script đồng bộ có thể **chặn parser**; `defer` và module mặc định thường chạy sau parse, trong khi `async` chạy khi sẵn sàng và không bảo đảm thứ tự. CSS có thể chặn render và chặn script gián tiếp.
- `document.readyState="interactive"` nghĩa là parser đã hoàn tất, **không phải tất cả tài nguyên đã tải**. `DOMContentLoaded` đợi parser và deferred/module scripts liên quan; `load` muộn hơn khi tài nguyên cần chờ hoàn tất.
- Browser có thể dùng **preload scanner** để bắt đầu fetch tài nguyên sớm mà chưa có node DOM tương ứng; đây không phải một parser DOM thứ hai.
- **Streaming không bảo đảm paint theo từng `res.write()`**: framework/proxy/compression/browser có thể buffer, và render còn phụ thuộc CSS/JS.
- `fetch().body`/`ReadableStream` trong JS **khác** HTML parser của navigation; `response.text()` thường đợi toàn bộ body, còn `innerHTML += chunk` không phải cách giả lập parser an toàn.
- Đưa **nội dung và đường thao tác quan trọng vào HTML sớm**, dùng HTML ngữ nghĩa, form/links native, không phụ thuộc JS/CSS để người dùng tiếp tục khi tài nguyên chậm hoặc lỗi.
- Khi stream HTML, **escape dữ liệu không tin cậy theo ngữ cảnh**, xử lý status/headers trước khi flush, không công bố thành công trước khi hoàn thành nghiệp vụ.
- Dùng **Network + Performance + Elements + Accessibility** để phân biệt byte nhận chậm, parser bị chặn, DOM đã có nhưng chưa paint và phản hồi bị cắt.

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html)
- [WHATWG HTML Living Standard — The end / stopping the parser](https://html.spec.whatwg.org/multipage/parsing.html#the-end)
- [WHATWG HTML Living Standard — Scripts and parser interaction](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element)
- [WHATWG HTML Living Standard — Encoding declarations](https://html.spec.whatwg.org/multipage/semantics.html#charset)
- [MDN — Document: DOMContentLoaded event](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event)
- [MDN — Document.readyState](https://developer.mozilla.org/en-US/docs/Web/API/Document/readyState)
- [MDN — Window: load event](https://developer.mozilla.org/en-US/docs/Web/API/Window/load_event)
- [MDN — script HTML element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script)
- [MDN — Using the Fetch API: Streaming the response body](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch#streaming_the_response_body)
- [MDN — TextDecoderStream](https://developer.mozilla.org/en-US/docs/Web/API/TextDecoderStream)
- [MDN — Navigation Timing API](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming)
- [MDN — First Contentful Paint (FCP)](https://developer.mozilla.org/en-US/docs/Glossary/First_contentful_paint)
- [MDN — HTML input/form basics](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms)
- [MDN — HTTP Transfer-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Transfer-Encoding)
- [MDN — Resource loading and rendering performance](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/How_browsers_work)
- [W3C WAI — Page Structure](https://www.w3.org/WAI/tutorials/page-structure/)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)


