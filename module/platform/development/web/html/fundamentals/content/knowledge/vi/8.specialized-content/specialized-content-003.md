# `code`, `pre`, `kbd`, `samp` và biểu diễn mã hoặc thao tác máy tính

Trong tài liệu kỹ thuật, có những đoạn trông giống nhau vì cùng dùng phông chữ đơn cách, nhưng thực chất mang các ý nghĩa khác nhau: **tên hàm**, **đoạn mã để đọc hoặc sao chép**, **phím người dùng cần nhấn** và **kết quả chương trình trả về**. Nếu chỉ dùng `span` hoặc CSS để đổi phông chữ, người đọc có thể phân biệt bằng mắt, nhưng cấu trúc HTML không diễn đạt rõ loại thông tin.

Trong chương **Nội dung chuyên biệt** của học phần **WEB_HTML**, bài này hướng dẫn chọn đúng các phần tử `<code>`, `<pre>`, `<kbd>` và `<samp>`; phối hợp chúng trong hướng dẫn sử dụng phần mềm và tài liệu lập trình; biểu diễn ký tự HTML an toàn; và giữ cho ví dụ vẫn đọc được khi CSS hoặc JavaScript tải chậm. Nội dung phục vụ mục tiêu xây dựng HTML **đúng ngữ nghĩa, dễ tiếp cận**, đồng thời hiểu trình duyệt tạo DOM và hiển thị tài nguyên như thế nào.

## 1. Bốn phần tử, bốn nhiệm vụ

| Phần tử | Ý nghĩa chính | Ví dụ sử dụng |
| --- | --- | --- |
| `<code>` | Một đoạn mã máy tính: tên hàm, biểu thức, từ khóa, tên tệp trong ngữ cảnh mã hoặc câu lệnh | `document.querySelector()`, `<main>`, `git status` |
| `<pre>` | Nội dung được định dạng trước: giữ khoảng trắng và xuống dòng có ý nghĩa | Đoạn mã nhiều dòng, bản vẽ ký tự, đầu ra căn cột |
| `<kbd>` | Dữ liệu/chuỗi thao tác người dùng nhập vào máy tính, thường là phím hoặc tổ hợp phím | **Ctrl + S**, gõ `help`, câu lệnh nhập vào terminal |
| `<samp>` | Dữ liệu hoặc văn bản **mẫu do chương trình trả về** | `Hoàn tất.`, thông báo lỗi, đầu ra Console/terminal |

Chúng không thay thế lẫn nhau:

- `code` nói rằng nội dung là **mã**; không tự giữ mọi khoảng trắng hay tự tô màu cú pháp.
- `pre` nói rằng **cách đặt dấu cách và xuống dòng** cần được giữ lại; bản thân nó không xác định nội dung là mã.
- `kbd` nói rằng đây là **đầu vào/thao tác của người dùng**.
- `samp` nói rằng đây là **đầu ra của chương trình**, không phải lời hướng dẫn cần gõ lại.

Một tài liệu có thể dùng các phần tử này riêng lẻ hoặc kết hợp đúng ngữ cảnh. Ví dụ, một đoạn mã nhiều dòng thường dùng `<pre><code>...</code></pre>`, còn đầu ra terminal nhiều dòng có thể dùng `<pre><samp>...</samp></pre>`.

## 2. `<code>`: biểu diễn mã trong dòng văn bản

Khi viết bài hướng dẫn, những tên phần tử, thuộc tính, API hoặc lệnh mang tính kỹ thuật có thể được đánh dấu bằng `code`:

```html
<p>
  Dùng <code>document.querySelector()</code> để lấy phần tử
  đầu tiên khớp với bộ chọn CSS.
</p>
```

Trong trình duyệt, `document.querySelector()` được trình bày như một đoạn mã giữa câu văn. Trình duyệt thường hiển thị `code` bằng phông đơn cách mặc định, nhưng **kiểu chữ là cách hiển thị**; ý nghĩa HTML của nó là *code fragment*.

### Khi mã chứa ký tự đặc biệt của HTML

Bạn muốn hướng dẫn người đọc nhập thẻ `<button>`. Không thể viết trực tiếp:

```html
<!-- Không đúng mục đích: browser sẽ phân tích button là phần tử thật. -->
<p>Dùng <code><button></code> để tạo nút.</p>
```

Khi trình duyệt xử lý, `<button>` bị hiểu thành **thẻ HTML**, dẫn đến cây DOM khác dự định. Cần biểu diễn dấu nhỏ hơn/lớn hơn bằng tham chiếu ký tự:

```html
<p>Dùng <code>&lt;button&gt;</code> để tạo nút.</p>
```

Nội dung nhìn thấy là “Dùng `<button>` để tạo nút.”; trong DOM, phần tử `code` chứa một nút văn bản có giá trị `<button>`.

Một vài ký tự cần nhớ:

| Ký tự muốn người đọc thấy | Cách viết trong văn bản nguồn HTML | Vì sao |
| --- | --- | --- |
| `<` | `&lt;` | Tránh mở đầu một thẻ khi muốn hiển thị mã |
| `>` | `&gt;` | Biểu diễn dấu lớn hơn rõ ràng trong ví dụ HTML |
| `&` | `&amp;` | Tránh bị hiểu nhầm là đầu của tham chiếu ký tự |
| `"` trong **giá trị thuộc tính HTML có dấu nháy kép** | `&quot;` | Không kết thúc giá trị thuộc tính sớm |

Trong các nút văn bản, dấu nháy kép thông thường không cần thoát. Nhưng trong ví dụ hiển thị **mã HTML nguồn**, viết `&quot;` ở vị trí cần thiết là hữu ích; quan trọng nhất là giữ `<` và `&` không bị parser hiểu thành cú pháp ngoài ý muốn.

### `code` không phải thành phần tương tác

`code` mô tả mã nhưng không biến nó thành nút sao chép, liên kết, ô nhập hay vùng chạy thử. Nếu người học cần tương tác, hãy cung cấp các phần tử thật như `button`, `a` hoặc `form` cho nhiệm vụ đó.

Ví dụ, một đường dẫn điều hướng cần là liên kết:

```html
<p>
  Xem <a href="/tai-lieu/api">tài liệu API</a> để biết thêm
  về <code>fetch()</code>.
</p>
```

Ở đây `fetch()` được đánh dấu là mã, trong khi `a href` vẫn là liên kết có thể dùng bằng bàn phím ngay cả khi JavaScript chưa tải.

## 3. `<pre>`: giữ khoảng trắng và xuống dòng

Bình thường, trong nhiều phần tử HTML, chuỗi dấu cách liên tiếp và xuống dòng trong văn bản sẽ được trình duyệt xử lý theo quy tắc khoảng trắng của CSS; nhiều khoảng trắng có thể gộp lại khi hiển thị.

`pre` dành cho nội dung cần giữ cách bố trí ban đầu:

```html
<pre>Hàng 1
  Hàng 2 thụt vào hai dấu cách
    Hàng 3 thụt vào bốn dấu cách</pre>
```

Các dấu cách thụt đầu dòng và xuống dòng trong văn bản của `pre` được bảo tồn theo cách hiển thị mặc định (CSS `white-space: pre`). Điều này giúp thể hiện khối mã có thụt lề, sơ đồ bằng ký tự, hoặc đầu ra văn bản đã căn cột.

**`pre` không có nghĩa là mã nguồn.** Ví dụ, bản vẽ ký tự sau cần giữ khoảng trắng nhưng không phải mã lập trình:

```html
<pre>
  +-------+
  | Trang |
  +-------+
</pre>
```

Một chi tiết của HTML parser: **một ký tự xuống dòng ngay sau thẻ mở `<pre>` được bỏ qua khi phân tích HTML**. Nếu bạn muốn kiểm soát chính xác số dòng trống ở đầu, hãy thử xem trong trình duyệt và tránh dựa vào dòng trống đầu tiên sau thẻ mở.

### 3.1. Vì sao khối mã thường dùng `pre` kết hợp `code`?

Mã JavaScript nhiều dòng cần **cả ngữ nghĩa là mã** lẫn **cấu trúc khoảng trắng**:

```html
<pre><code>function sum(a, b) {
  return a + b;
}

console.log(sum(2, 3));</code></pre>
```

- `code`: đoạn này là mã lập trình.
- `pre`: xuống dòng và thụt lề cần được giữ.
- Khi CSS tải lỗi, trình duyệt vẫn có thể hiển thị văn bản và cấu trúc cơ bản của khối mã.

Để tránh vô tình có một dòng trống ở đầu, có thể viết ký tự mã đầu tiên ngay sau `<code>` như ví dụ trên. Dấu cách bên trong khối là một phần của ví dụ; đừng thêm lề thụt vào nguồn theo kiểu khiến người học sao chép thừa khoảng trắng không mong muốn.

### 3.2. Khối mã HTML phải được thoát ký tự

Muốn hiển thị **mã HTML**, không được đặt thẻ HTML nguyên dạng trong `code` rồi mong trình duyệt giữ nguyên:

```html
<!-- Sai về hiển thị mã nguồn: <a> được phân tích thành Element. -->
<pre><code><a href="/help">Trợ giúp</a></code></pre>
```

Kết quả là một liên kết thật bên trong DOM, không phải chuỗi mã mà bạn muốn minh họa. Viết đúng:

```html
<pre><code>&lt;a href="/help"&gt;Trợ giúp&lt;/a&gt;</code></pre>
```

Người đọc sẽ nhìn thấy đoạn mã:

```html
<a href="/help">Trợ giúp</a>
```

Tương tự, nếu đoạn mã chứa một điều kiện như `x < 5`, cần viết `x &lt; 5` trong văn bản HTML để bảo đảm nó được hiển thị là ký tự mã. Nếu có ký tự `&`, dùng `&amp;`.

### 3.3. Dùng `figure` và `figcaption` để đặt tên khối mã

Với tài liệu kỹ thuật dài, một chú thích mô tả mục đích của ví dụ giúp người đọc nhận biết khối mã:

```html
<figure>
  <figcaption>Ví dụ liên kết HTML dẫn đến trang trợ giúp</figcaption>
  <pre><code>&lt;a href="/help"&gt;Trợ giúp&lt;/a&gt;</code></pre>
</figure>
```

`figcaption` giải thích nội dung minh họa; `pre` và `code` tiếp tục giữ đúng ý nghĩa của phần mã. Không nhất thiết mọi đoạn mã đều cần `figure`: một câu có tên hàm đơn giản chỉ cần `code`.

## 4. `<kbd>`: phím bấm và đầu vào do người dùng thực hiện

`kbd` thể hiện **đầu vào của người dùng**, bao gồm phím bấm, tổ hợp phím, lựa chọn nhập bằng thiết bị khác hoặc lệnh gõ vào một chương trình.

Ví dụ tổ hợp phím:

```html
<p>
  Nhấn <kbd>Ctrl</kbd> + <kbd>S</kbd> để lưu trên
  nhiều ứng dụng Windows/Linux.
</p>
```

Các phần tử `kbd` đánh dấu hai phím là đầu vào của người dùng; dấu cộng là văn bản thể hiện **nhấn cùng lúc**, không phải một phím cần gõ thêm. Trên macOS, nhiều ứng dụng dùng `Cmd` + `S`. Khi viết hướng dẫn, hãy xác định hệ điều hành và ứng dụng mục tiêu; phím tắt không phải lúc nào cũng giống nhau.

Một phím đơn:

```html
<p>Nhấn <kbd>Enter</kbd> để xác nhận.</p>
```

Một lệnh người dùng cần nhập vào terminal:

```html
<p>
  Mở terminal và nhập <kbd>node --version</kbd>,
  sau đó nhấn <kbd>Enter</kbd>.
</p>
```

Lệnh `node --version` cũng là một dòng mã/lệnh máy tính, nhưng khi đặt trong lời hướng dẫn **người dùng phải gõ nó**, `kbd` làm rõ vai trò thao tác. Trong bối cảnh giải thích cấu trúc cú pháp của lệnh thay vì yêu cầu nhập, `code` cũng có thể phù hợp; hãy chọn theo **ý định câu văn**.

### Phân biệt phím bấm thật và kiểu trang trí

```html
<!-- Không nên chọn chỉ vì muốn giao diện như hình phím: -->
<kbd>Đăng ký ngay</kbd>
```

Nếu “Đăng ký ngay” là hành động người dùng phải kích hoạt trên trang, hãy cung cấp `<button>` hoặc `<a href>` đúng vai trò. `kbd` **không tạo điều khiển tương tác**, không tự nhận focus, không tự nhận phím Enter và không gửi biểu mẫu.

Nên viết:

```html
<button type="submit">Đăng ký ngay</button>
```

### Chỉ dẫn bàn phím cần dễ dùng

- Dùng tên phím phổ biến, giải thích khi là phím/thiết bị đặc biệt.
- Nêu rõ khi phải giữ đồng thời phím `Ctrl` + `Shift` + `P`, hoặc khi phải nhấn lần lượt.
- Đừng đặt mọi thao tác quan trọng chỉ vào phím tắt tùy biến có thể xung đột với trình duyệt hay công nghệ hỗ trợ.
- Các hướng dẫn liên quan tới form, menu và hộp thoại phải đi kèm **điều khiển HTML thực sự hoạt động**; `kbd` chỉ giúp mô tả thao tác.

## 5. `<samp>`: kết quả chương trình trả về

`samp` là phần tử dành cho **đầu ra mẫu** của một chương trình hay hệ thống.

Ví dụ:

```html
<p>
  Nếu kết nối thành công, chương trình hiển thị
  <samp>Đã kết nối.</samp>
</p>
```

Hoặc thông báo lỗi:

```html
<p>
  Nếu không tìm thấy tệp, bạn có thể thấy
  <samp>Không tìm thấy tệp yêu cầu.</samp>
</p>
```

Nội dung trong `samp` là văn bản mẫu; nó **không tự chạy lệnh**, không lấy dữ liệu hệ thống và không cập nhật theo đầu ra thực. Cần chỉ rõ giá trị nào là ví dụ, giá trị nào phụ thuộc thiết bị, hệ điều hành hoặc phiên bản phần mềm.

### 5.1. Khối đầu ra nhiều dòng: `pre` kết hợp `samp`

```html
<p>Ví dụ kết quả khi chương trình xử lý ba bản ghi:</p>
<pre><samp>Đã đọc: 3
Hợp lệ: 2
Không hợp lệ: 1</samp></pre>
```

Ở đây, `samp` biểu thị dữ liệu do chương trình xuất ra; `pre` giữ xuống dòng. Nếu kết quả có căn cột, khoảng trắng cũng được bảo tồn.

### 5.2. Không nhầm `samp` với `output`

`output` là một phần tử HTML dành cho **kết quả của phép tính hoặc hành động của người dùng trong ngữ cảnh biểu mẫu/ứng dụng** và có thể liên quan đến các điều khiển nhập. `samp` dùng cho **văn bản mẫu của chương trình** trong tài liệu, hướng dẫn hoặc báo cáo.

Ví dụ kết quả tính toán từ biểu mẫu:

```html
<form oninput="result.value = Number(a.value) + Number(b.value)">
  <label for="a">Số A</label>
  <input id="a" name="a" type="number" value="2">

  <label for="b">Số B</label>
  <input id="b" name="b" type="number" value="3">

  <p>
    Tổng: <output name="result" for="a b">5</output>
  </p>
</form>
```

Ví dụ trên minh họa vai trò `output`; khi JavaScript không chạy, số **5** chỉ là giá trị mặc định trong HTML và không tự cập nhật nếu người dùng sửa các ô nhập. Với chức năng thiết yếu, cần thiết kế cách tính toán/dự phòng thích hợp ở máy chủ hoặc cung cấp hướng dẫn rõ. Ngược lại, trong bài viết mô tả “khi chạy lệnh, chương trình từng trả về `5`”, `<samp>5</samp>` phù hợp hơn.

## 6. Phối hợp trong hướng dẫn thao tác máy tính

Hãy hình dung một bài hướng dẫn kiểm tra phép cộng bằng Console trình duyệt.

### 6.1. Đầu vào và đầu ra trong một đoạn văn

```html
<p>
  Mở Console, nhập <kbd>2 + 3</kbd> và nhấn
  <kbd>Enter</kbd>. Kết quả minh họa là
  <samp>5</samp>.
</p>
```

Ở đây:

- `<kbd>2 + 3</kbd>`: biểu thức **người dùng cần nhập**.
- `<kbd>Enter</kbd>`: phím **người dùng cần nhấn**.
- `<samp>5</samp>`: **đầu ra minh họa**.
- Nếu bạn giải thích bản thân biểu thức JavaScript, có thể viết “Biểu thức `<code>2 + 3</code>` trả về giá trị số 5” để nhấn mạnh mã thay vì thao tác nhập.

### 6.2. Đầu ra có định dạng

```html
<section aria-labelledby="run-example">
  <h2 id="run-example">Thử một đoạn JavaScript</h2>

  <p>Chạy đoạn mã sau trong Console:</p>
  <pre><code>const course = "WEB_HTML";
console.log("Khóa học: " + course);</code></pre>

  <p>Đầu ra dự kiến:</p>
  <pre><samp>Khóa học: WEB_HTML</samp></pre>
</section>
```

Cách tách **mã**, **hướng dẫn thao tác** và **đầu ra mẫu** giúp người mới không sao chép nhầm phần kết quả vào chương trình. `h2` đặt tên mục trong tài liệu; `section` nhóm nội dung liên quan mà không cần thêm `role` tùy tiện.

### 6.3. Một ví dụ theo luồng ba bước

```text
Người đọc thấy hướng dẫn
        │
        ▼
kbd → đầu vào người dùng gõ hoặc nhấn
        │
        ▼
Chương trình thực thi mã (được giải thích bằng code)
        │
        ▼
samp → văn bản đầu ra minh họa
```

Sơ đồ trên nói về **vai trò trình bày nội dung**. Dùng `kbd` và `samp` trong HTML không khiến trình duyệt tự chạy chương trình; hành động thực tế còn phụ thuộc ứng dụng hoặc script.

## 7. Nâng cao: các cách lồng phần tử hợp nghĩa

HTML cho phép một số cách lồng để diễn đạt rõ hơn quan hệ giữa đầu vào và đầu ra.

### 7.1. Phím cụ thể trong một lệnh thao tác

```html
<p>
  Nhấn tổ hợp <kbd><kbd>Ctrl</kbd> + <kbd>C</kbd></kbd>
  để sao chép trong ứng dụng hỗ trợ.
</p>
```

`kbd` ngoài biểu thị một đơn vị thao tác, các `kbd` bên trong biểu thị **từng phím**. Mẫu đơn giản chỉ dùng hai `kbd` riêng cũng có thể đủ; không cần lồng khi không đem lại thông tin rõ hơn.

### 7.2. Máy tính hiển thị lại điều người dùng đã gõ

Một ứng dụng terminal có thể **echo** lại đầu vào. Khi muốn nói chính xác “đây là văn bản người dùng gõ, được hệ thống hiển thị lại”, có thể đặt `kbd` trong `samp`:

```html
<p>
  Dòng chương trình hiển thị lại:
  <samp><kbd>help</kbd></samp>
</p>
```

Ở ví dụ này, `samp` ngoài xác định văn bản đang **xuất hiện trong đầu ra hệ thống**, còn `kbd` bên trong chỉ rõ nguồn gốc của chuỗi là **đầu vào người dùng**.

### 7.3. Khi người dùng chọn một mục do hệ thống đưa ra

Ngược lại, một phần văn bản do chương trình cung cấp có thể là lựa chọn mà người dùng phải nhập hoặc kích hoạt. `samp` lồng trong `kbd` có thể diễn đạt một **đầu vào được chọn từ đầu ra của hệ thống**:

```html
<p>
  Ở menu lệnh, chọn mục
  <kbd><samp>Thêm bản ghi</samp></kbd>.
</p>
```

Không cần bắt buộc lồng các phần tử này cho mọi menu: một hướng dẫn ngắn như “Chọn **Thêm bản ghi**” cũng có thể rõ ràng. Chỉ dùng cách lồng khi phân biệt nguồn gốc đầu vào/đầu ra thực sự giúp người đọc.

## 8. Làm khối mã dễ đọc và dễ tiếp cận

Một khối mã tốt cần rõ ý nghĩa, dễ điều hướng và không làm người đọc mất nội dung trên màn hình nhỏ.

### 8.1. Xử lý dòng dài

Mặc định, `pre` bảo tồn khoảng trắng và có thể tạo dòng rất dài. Nếu không kiểm soát, dòng mã làm bố cục tràn ngang. Một cách phổ biến:

```css
pre {
  max-width: 100%;
  overflow-x: auto;
  padding: 1rem;
  border: 1px solid #999;
  border-radius: 0.25rem;
}

pre code,
pre samp {
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
}
```

`overflow-x: auto` cho phép cuộn ngang khi cần thay vì cắt mất văn bản. Nếu vùng cuộn khó truy cập bằng bàn phím trên các trình duyệt mục tiêu, hãy kiểm tra và cân nhắc cung cấp `tabindex="0"` cho chính `pre` có thể cuộn, cùng trạng thái focus dễ thấy. Không nên biến mọi khối mã ngắn thành điểm Tab không cần thiết.

Với tài liệu thiên về nội dung đọc hơn là sao chép chính xác, có thể chọn quấn dòng:

```css
pre.wrap {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
```

Quấn dòng tránh phải cuộn ngang nhưng có thể làm khó nhận biết dòng mã thật sự kết thúc ở đâu, nhất là ví dụ về cú pháp hoặc lệnh terminal. Chọn hành vi phù hợp và thử trên màn hình nhỏ, ở mức phóng to cao.

### 8.2. Không dùng màu để truyền đạt khác biệt duy nhất

Tô màu cú pháp bằng CSS hoặc JavaScript có thể giúp người đọc nhận diện từ khóa, chuỗi và chú thích, nhưng:

- Mã phải **đọc và sao chép được** khi script tô màu không tải.
- Văn bản cần độ tương phản đủ tốt; không chỉ dùng màu đỏ/xanh để phân biệt “đúng/sai”.
- Nếu có mã nhiều dòng, đặt tiêu đề/caption hoặc đoạn giới thiệu nói rõ đây là **đoạn mã cần chạy**, **đầu ra dự kiến** hay **mã minh họa không chạy trực tiếp**.
- Không chèn số dòng thành một phần chuỗi mã mà người học dễ sao chép nhầm. Nếu hiển thị số dòng, cần chú ý cách sao chép và cách đọc bằng công nghệ hỗ trợ.

Một số thư viện tô màu cú pháp dùng tên lớp như `language-js` hoặc `language-html` trên `code`:

```html
<pre><code class="language-js">console.log("Xin chào");</code></pre>
```

Đây là **quy ước của công cụ tô màu**, không phải thuộc tính ngôn ngữ chuẩn bắt buộc của phần tử `code`. Nếu không tải thư viện, mã vẫn cần có nội dung và định dạng đọc được.

### 8.3. Đặt ví dụ vào đúng mạch học

Không nên đưa ra một khối mã dài mà không nói đầu vào, kết quả hay điều kiện chạy. Một hướng dẫn hiệu quả thường có nhịp:

1. Mục tiêu của ví dụ, chẳng hạn “thêm liên kết để mở trang trợ giúp”.
2. Khối mã có ngữ nghĩa `pre` + `code`.
3. Giải thích từng phần khó hoặc thao tác cần làm bằng `kbd` nếu có.
4. Đầu ra hoặc thông báo dự kiến bằng `samp` khi phù hợp.
5. Cách kiểm tra và giới hạn của ví dụ.

Cách tổ chức này giúp người đọc hiểu được thông tin cả khi trình duyệt không tô màu cú pháp.

## 9. Hiển thị mã an toàn khi dữ liệu đến từ bên ngoài

Giả sử bạn tạo một trang cho phép nhập đoạn mã, rồi hiển thị lại như một ví dụ. Nếu đặt chuỗi tùy ý vào `innerHTML`, trình duyệt có thể **diễn giải nội dung thành phần tử HTML** thay vì hiển thị văn bản. Điều này làm sai ý định và có thể dẫn đến lỗ hổng chèn HTML/script.

Với dữ liệu cần được trình bày **như văn bản mã**, dùng `textContent`:

```html
<pre><code id="example-code"></code></pre>

<script>
  const codeElement = document.querySelector("#example-code");
  const sampleText = '<button type="button">Mở</button>';

  codeElement.textContent = sampleText;
</script>
```

Kết quả là người đọc thấy nguyên đoạn `<button type="button">Mở</button>` dưới dạng văn bản, vì `textContent` tạo/cập nhật nút văn bản. Trình duyệt **không tạo nút bấm thật** bên trong `code` từ chuỗi đó.

Đây là hành vi khác với việc viết nguyên thẻ `<button>` trực tiếp trong mã HTML nguồn bên trong `code`: khi parser đọc nguồn, nó tạo phần tử thật nếu không được thoát ký tự.

Nếu buộc phải tạo cú pháp HTML từ dữ liệu nguồn không đáng tin cậy, cần thiết kế cơ chế mã hóa/khử nguy hiểm theo ngữ cảnh một cách đúng đắn. Với nhiệm vụ chỉ hiển thị đoạn mã, `textContent` là giải pháp đơn giản và rõ mục đích.

### Một lưu ý về khả năng chịu lỗi

Nếu đoạn mã quan trọng chỉ xuất hiện sau khi JavaScript chạy, người đọc sẽ không thấy nó khi script lỗi:

```html
<!-- Không đủ để hiển thị ví dụ khi script không chạy. -->
<pre><code id="only-after-script"></code></pre>
```

Với bài học có ví dụ cố định, hãy **ghi nội dung ví dụ ngay trong HTML** và chỉ dùng JavaScript để thêm tô màu, nút sao chép hoặc chạy thử nếu cần:

```html
<pre><code>const answer = 2 + 3;
console.log(answer);</code></pre>
```

Khi mạng chậm, HTML có sẵn mã để đọc và sao chép; tính năng nâng cao có thể đến sau.

## 10. Ví dụ hoàn chỉnh: một phần hướng dẫn thao tác

Mẫu sau kết hợp tiêu đề, mã, phím nhập, kết quả chương trình và cấu trúc điều hướng rõ ràng:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử JavaScript trong Console | WEB_HTML</title>
  <meta
    name="description"
    content="Hướng dẫn nhập phép cộng trong Console và đọc kết quả minh họa.">
  <style>
    pre {
      max-width: 100%;
      overflow-x: auto;
      padding: 1rem;
      border: 1px solid #999;
    }
    kbd {
      border: 1px solid #777;
      border-radius: 0.2rem;
      padding: 0.05rem 0.3rem;
    }
  </style>
</head>
<body>
  <main>
    <article>
      <h1>Thử JavaScript trong Console</h1>
      <p>
        Trong Console của trình duyệt, nhập biểu thức
        <kbd>2 + 3</kbd> và nhấn <kbd>Enter</kbd>.
      </p>

      <section aria-labelledby="code-heading">
        <h2 id="code-heading">Mã minh họa</h2>
        <figure>
          <figcaption>Đoạn JavaScript tương đương</figcaption>
          <pre><code>const result = 2 + 3;
console.log(result);</code></pre>
        </figure>
      </section>

      <section aria-labelledby="output-heading">
        <h2 id="output-heading">Kết quả dự kiến</h2>
        <pre><samp>5</samp></pre>
        <p>
          Kết quả là số <code>5</code> từ phép cộng;
          nếu thay hai toán hạng, giá trị đầu ra sẽ thay đổi.
        </p>
      </section>

      <p>
        <a href="/huong-dan/console">Xem thêm hướng dẫn Console</a>
      </p>
    </article>
  </main>
</body>
</html>
```

**Vì sao cấu trúc này hữu ích?** `main` và `article` cung cấp ngữ nghĩa trang; heading chỉ rõ các bước nội dung; `kbd` là đầu vào cần thực hiện; `code` là mã; `samp` là đầu ra; `pre` giữ xuống dòng. CSS làm đẹp nhưng không tạo ra ý nghĩa. Nếu CSS không tải, các phần tử và văn bản vẫn hiện; nếu JavaScript bị tắt, bài học vẫn chứa mã, hướng dẫn và kết quả minh họa.

Đường dẫn `/huong-dan/console` chỉ là ví dụ; trang thực tế phải có liên kết đích hợp lệ. Kết quả `5` của phép cộng cụ thể là xác định, còn các lệnh khác như kiểm tra phiên bản chương trình có thể cho đầu ra khác tùy máy và thời điểm.

## 11. Những nhầm lẫn thường gặp

**“`pre` và `code` là cùng một phần tử.”** Không. `pre` nói về cách giữ khoảng trắng; `code` nói về bản chất đoạn mã. Dùng cả hai cho khối mã nhiều dòng.

**“Đặt HTML thô trong `code` thì trình duyệt sẽ in nguyên thẻ.”** Không. HTML parser vẫn nhận diện thẻ và ký tự tham chiếu. Muốn hiển thị dấu `<` và `&` của mã, phải thoát ký tự đúng ngữ cảnh hoặc dùng DOM API `textContent`.

**“`kbd` làm bàn phím tự kích hoạt hành động.”** Không. `kbd` chỉ đánh dấu văn bản là đầu vào của người dùng, khác hoàn toàn với điều khiển `button` hay hành vi JavaScript.

**“`samp` là chỗ hiển thị kết quả tính toán động.”** `samp` phù hợp để trình bày **đầu ra mẫu**. Kết quả hiện tại của một phép tính trong biểu mẫu thường dùng `output`; nội dung đó chỉ thực sự cập nhật khi có cơ chế xử lý tương ứng.

**“Tô màu cú pháp làm mã có ý nghĩa HTML hơn.”** Không. Đó là cách hiển thị, có thể là thư viện ngoài. `code` vẫn cần thiết để thể hiện mã ở tầng HTML; ví dụ phải dễ hiểu khi trình tô màu lỗi.

**“Dòng dài có thể cắt bớt bằng `overflow: hidden`.”** Cách này có thể làm người đọc không thấy đủ mã. Hãy cho phép cuộn ngang hoặc quấn dòng thích hợp và kiểm tra trải nghiệm bàn phím.

**“Văn bản bên trong `code` luôn được bảo đảm an toàn.”** Không. Khi nhận nội dung từ bên ngoài, cách đưa dữ liệu vào DOM vẫn quan trọng; gán chuỗi không tin cậy vào `innerHTML` có thể gây chèn mã.

**“Nội dung trong `pre` luôn có đúng số dòng trống như nguồn.”** Cần chú ý quy tắc parser bỏ qua một ký tự xuống dòng đầu tiên ngay sau `<pre>` và mọi CSS thay đổi `white-space`.

## 12. Tự luyện tập

### Bài 1: Chọn phần tử

Với mỗi tình huống, chọn phần tử hoặc cặp phần tử hợp lý nhất:

1. Nêu tên API `fetch()` giữa câu giải thích.
2. Hiển thị đoạn mã JavaScript năm dòng, giữ thụt lề.
3. Hướng dẫn người dùng nhấn `Ctrl` và `R` cùng lúc.
4. Trình bày dòng lỗi mẫu “Không tìm thấy tệp.” do chương trình xuất ra.
5. Trình bày một sơ đồ ký tự nhiều dòng, không phải mã lập trình.
6. Hiển thị ba dòng kết quả terminal cần giữ xuống dòng.

### Bài 2: Sửa lỗi hiển thị mã HTML

Đoạn sau định in nguyên mã liên kết nhưng kết quả lại tạo ra liên kết thật:

```html
<pre><code><a href="/help">Trợ giúp</a></code></pre>
```

Hãy sửa để người dùng **nhìn thấy chuỗi mã HTML** `<a href="/help">Trợ giúp</a>`, đồng thời giữ đúng ngữ nghĩa của khối mã.

### Bài 3: Phân biệt đầu vào và đầu ra

Bạn viết hướng dẫn chạy phép toán: người dùng nhập `4 * 2` trong Console, nhấn `Enter` và đọc kết quả `8`. Hãy viết một đoạn HTML ngắn dùng `kbd` và `samp`, và giải thích tại sao không đặt kết quả đầu ra trong `kbd`.

### Bài 4: Tài liệu cần dùng khi script bị lỗi

Một trang chỉ có:

```html
<pre><code id="code-demo"></code></pre>
<script src="/syntax-highlight-and-content.js" defer></script>
```

Mã nguồn ví dụ nằm hoàn toàn bên trong tệp JavaScript. Nếu tệp script tải lỗi, người dùng gặp vấn đề gì? Hãy viết phương án có thể đọc được mã mẫu `console.log("Xin chào");` trước khi script chạy.

### Bài 5: Đánh giá khả năng tiếp cận

Một khối mã rất dài dùng `white-space: pre`, đặt trong vùng có chiều rộng cố định và `overflow: hidden`; thư viện tô màu làm toàn bộ từ khóa thành xanh nhạt trên nền trắng. Hãy nêu ít nhất **hai** cải tiến để không làm mất nội dung và dễ đọc hơn.

### Đáp án tham khảo

**Bài 1:** (1) `code`; (2) `pre` + `code`; (3) `kbd` cho phím/tổ hợp phím; (4) `samp`; (5) `pre`; (6) `pre` + `samp`. Lựa chọn theo **vai trò thông tin**, không chỉ theo phông chữ.

**Bài 2:**

```html
<pre><code>&lt;a href="/help"&gt;Trợ giúp&lt;/a&gt;</code></pre>
```

`&lt;` và `&gt;` giúp trình duyệt hiển thị dấu ngoặc nhọn của mã thay vì tạo phần tử liên kết thật.

**Bài 3:**

```html
<p>
  Nhập <kbd>4 * 2</kbd>, nhấn <kbd>Enter</kbd>.
  Kết quả dự kiến là <samp>8</samp>.
</p>
```

`kbd` chỉ đầu vào do người dùng tạo; `samp` chỉ đầu ra của hệ thống. Đặt `8` trong `kbd` sẽ khiến người đọc hiểu nhầm đó là một giá trị cần nhập.

**Bài 4:** Nếu script tải lỗi, `code` rỗng, khiến tài liệu thiếu ví dụ. Đưa nội dung quan trọng vào nguồn:

```html
<pre><code>console.log("Xin chào");</code></pre>
```

Có thể dùng JavaScript bổ sung tô màu hoặc nút sao chép, nhưng mã cần hiển thị được ngay cả khi phần nâng cao không hoạt động.

**Bài 5:** Thay `overflow: hidden` bằng `overflow-x: auto` hoặc quấn dòng thích hợp; cho phép khối mã thích ứng chiều rộng màn hình. Tăng độ tương phản của chữ, không dùng chỉ màu để truyền đạt trạng thái, thử ở mức phóng to cao và kiểm tra cách cuộn bằng bàn phím.

## 13. Tự kiểm tra trước khi xuất bản

1. Những tên hàm, biểu thức và ví dụ mã có được đánh dấu bằng `code` đúng mục đích không?
2. Khối mã nhiều dòng có `pre` để giữ xuống dòng và thụt lề không?
3. Các ký tự `<` và `&` trong đoạn mã HTML đã được biểu diễn an toàn chưa?
4. Hướng dẫn nhập liệu dùng `kbd` và thông báo đầu ra mẫu dùng `samp` phù hợp chưa?
5. Đầu vào của người dùng và đầu ra của hệ thống có được giải thích tách bạch không?
6. Ví dụ có caption hoặc lời giới thiệu đủ rõ khi không tô màu cú pháp không?
7. Khối mã dài có xem và sao chép được trên điện thoại hoặc khi phóng to không?
8. Phông chữ, độ tương phản, dấu focus và cách cuộn có được kiểm tra với bàn phím không?
9. Nội dung mã quan trọng có sẵn trong HTML để vẫn đọc được khi JavaScript tải lỗi không?
10. Nếu mã được lấy từ nguồn ngoài, quá trình đưa vào DOM có dùng `textContent` hoặc cơ chế an toàn tương đương không?

Chọn `code`, `pre`, `kbd` và `samp` theo **ý nghĩa thực tế của nội dung** giúp bài học kỹ thuật rõ hơn cho cả người đọc lẫn công nghệ hỗ trợ. Khi kết hợp với cấu trúc trang đúng ngữ nghĩa, thao tác bàn phím hữu ích, mã được thoát ký tự an toàn và nội dung không phụ thuộc vào trình tô màu, tài liệu vẫn dùng tốt trong điều kiện tải chậm hoặc gặp lỗi.
