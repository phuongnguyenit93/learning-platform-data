# `hidden`, trạng thái ẩn và khác biệt với nội dung có thể tương tác

> **Chương:** Thuộc tính toàn cục  
> **Trọng tâm:** Dùng thuộc tính `hidden` đúng ngữ nghĩa để điều khiển khả năng hiện diện của nội dung, phân biệt việc ẩn khỏi giao diện với việc vô hiệu hóa tương tác hoặc chỉ thay đổi cách trình bày.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `hidden` là thuộc tính HTML toàn cục và xác định khi nào nên dùng.
2. Phân biệt trạng thái **Hidden** với **Hidden Until Found**, bao gồm cú pháp `hidden="until-found"`.
3. Nhận biết `hidden="false"` **không** làm phần tử hiện trở lại và hiểu cách thao tác với `HTMLElement.hidden` trong JavaScript.
4. Mô tả ảnh hưởng của việc ẩn đến hiển thị, thứ tự bàn phím, công nghệ hỗ trợ và DOM.
5. So sánh `hidden` với `display: none`, `visibility: hidden`, `aria-hidden`, `inert`, `disabled` và `<input type="hidden">`.
6. Tạo vùng nội dung mở rộng bằng HTML/JavaScript có thể dùng được khi JavaScript bị lỗi hoặc tải chậm.
7. Kiểm tra các lỗi thực tế khi nội dung “không nhìn thấy” vẫn nằm trong DOM hoặc vẫn được gửi qua biểu mẫu.

## 1. `hidden` là gì và dùng để giải quyết vấn đề nào?

**`hidden` là thuộc tính toàn cục (global attribute) của HTML**: có thể đặt trên các phần tử HTML để báo rằng nội dung hiện không cần được trình bày cho người dùng. Ví dụ: phần giải thích tạm thời chưa phù hợp với trạng thái trang, thông báo chỉ hiển thị sau một thao tác, hoặc nội dung cần đưa vào DOM để tái sử dụng nhưng chưa nên hiện trên trang.

~~~html
<main>
  <h1>Đăng ký khóa học HTML</h1>
  <p>Điền thông tin để nhận thông báo từ lớp.</p>

  <p id="thong-bao-thanh-cong" hidden>
    Đã gửi đăng ký thành công.
  </p>
</main>
~~~

Nếu chưa có hành động gửi đăng ký thành công, thông báo trên chưa phù hợp để hiển thị, vì vậy `hidden` là lựa chọn hợp lý. Khi ứng dụng xác nhận gửi thành công, có thể bỏ thuộc tính đó.

**Phải phân biệt hai câu hỏi:**

- *Nội dung có nên được trình bày trong trạng thái hiện tại không?* → Cân nhắc `hidden`.
- *Nội dung vẫn cần hiển thị nhưng người dùng chưa được thao tác không?* → Cân nhắc các cơ chế điều khiển khả năng tương tác như `disabled` hoặc `inert` tùy tình huống.

HTML định nghĩa `hidden` theo **trạng thái ngữ nghĩa của nội dung**. CSS có thể quyết định cách phần tử được vẽ; JavaScript có thể thay đổi trạng thái. Sự tách biệt này giúp trang dễ tiếp cận và dễ kiểm soát hơn.

## 2. Cú pháp: `hidden` có những trạng thái nào?

Điểm dễ nhầm: theo HTML hiện đại, `hidden` là **thuộc tính liệt kê (enumerated attribute)** với hai trạng thái ẩn đáng chú ý; nó không đơn giản là một thuộc tính nhận chuỗi `"true"` hoặc `"false"`.

| Cú pháp | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| Không có thuộc tính `hidden` | **Not Hidden** | Nội dung được trình bày theo HTML và CSS bình thường. |
| `hidden` | **Hidden** | Không trình bày nội dung. |
| `hidden=""` | **Hidden** | Tương tự `hidden`. |
| `hidden="hidden"` | **Hidden** | Từ khóa chuẩn của trạng thái ẩn thông thường. |
| `hidden="false"` | **Hidden** | `false` **không phải** từ khóa để tắt ẩn; giá trị không hợp lệ trở về trạng thái Hidden. |
| `hidden="until-found"` | **Hidden Until Found** | Ẩn nội dung nhưng cho phép trình duyệt hỗ trợ tìm kiếm trong trang hoặc điều hướng theo fragment để phát hiện và làm lộ nội dung. |

Ví dụ:

~~~html
<p>Nội dung đang hiện.</p>

<p hidden>Nội dung bị ẩn.</p>
<p hidden="">Nội dung cũng bị ẩn.</p>
<p hidden="hidden">Nội dung vẫn bị ẩn.</p>
<p hidden="false">Nội dung này cũng bị ẩn!</p>

<section id="huong-dan-chi-tiet" hidden="until-found">
  <h2>Hướng dẫn chi tiết</h2>
  <p>Có thể được trình duyệt hỗ trợ làm hiện khi tìm thấy nội dung này.</p>
</section>
~~~

Trong bài này, nếu không ghi rõ, thuật ngữ **“`hidden` thông thường”** nghĩa là trạng thái **Hidden**, còn **“`hidden="until-found"`”** nghĩa là trạng thái **Hidden Until Found**.

### 2.1. Tắt trạng thái ẩn như thế nào?

Muốn hiển thị lại phần tử ở trạng thái Hidden, cách rõ ràng nhất là **xóa thuộc tính `hidden`**:

~~~html
<p id="trang-thai" hidden>Đã hoàn tất thao tác.</p>

<script>
  const thongBao = document.getElementById("trang-thai");
  thongBao.removeAttribute("hidden");
</script>
~~~

Hoặc dùng thuộc tính DOM:

~~~js
const thongBao = document.getElementById("trang-thai");

thongBao.hidden = true;  // Đặt trạng thái Hidden.
thongBao.hidden = false; // Bỏ thuộc tính, hiển thị theo CSS hiện tại.
~~~

`HTMLElement.hidden` phản ánh thuộc tính nội dung `hidden`. Giá trị API hiện đại có thể là `true`, `false` **hoặc chuỗi** `"until-found"` tương ứng trạng thái Hidden Until Found. Nếu cần phân biệt riêng trạng thái này, hãy kiểm tra cụ thể:

~~~js
const laChoTimThay =
  thongBao.getAttribute("hidden") === "until-found";
~~~

Không nên suy từ `element.hidden === true` rằng **mọi** trạng thái ẩn đều đã được phát hiện, vì `"until-found"` là một giá trị phản ánh riêng. Cũng không nên dùng `setAttribute("hidden", "false")` để làm nội dung hiện lại.

## 3. Ẩn khỏi giao diện không có nghĩa là biến mất khỏi tài liệu

Khi một phần tử có `hidden` thông thường, trình duyệt thường không tạo phần hiển thị cho nó và không đưa nội dung đó vào luồng tương tác thông thường của người dùng. Nhưng **nút DOM vẫn tồn tại**.

~~~html
<section id="ket-qua" hidden>
  <h2>Kết quả</h2>
  <p>Bạn đã hoàn thành bài học.</p>
</section>
~~~

~~~js
const ketQua = document.getElementById("ket-qua");

console.log(ketQua !== null);       // true: phần tử vẫn ở trong DOM.
console.log(ketQua.textContent);    // Vẫn đọc được văn bản trong DOM.
console.log(ketQua.hasAttribute("hidden")); // true.
~~~

**Các lớp khái niệm cần tách riêng:**

1. **DOM:** Cấu trúc dữ liệu biểu diễn các phần tử, thuộc tính và nội dung sau khi trình duyệt phân tích HTML. Một phần tử `hidden` thông thường vẫn tồn tại trong DOM.
2. **Trình bày trực quan:** Trạng thái Hidden cho biết phần tử không được trình bày; trình duyệt thường thực hiện bằng cơ chế tương đương `display: none`.
3. **Cây khả năng tiếp cận (accessibility tree):** Các phần tử Hidden thông thường không được trình bày như nội dung độc lập cho công nghệ hỗ trợ. Một số kỹ thuật đặt tên hoặc mô tả truy cập được phép tham chiếu văn bản ẩn theo quy tắc riêng; không nên nhầm điều này với việc nội dung ẩn được đọc như một vùng hiện hữu.
4. **Điều hướng bàn phím và chuột:** Các liên kết, nút, ô nhập nằm trong vùng Hidden thông thường không phải các mục tương tác hiển thị mà người dùng đi tới bằng Tab hoặc nhấp chuột.
5. **Mã nguồn và dữ liệu:** Văn bản, thuộc tính và dữ liệu của phần tử không bị xóa khỏi mã nguồn hoặc DOM chỉ vì có `hidden`.

Sự khác biệt này quan trọng trong cả khả năng tiếp cận và bảo mật. **Không dùng `hidden` để che mật khẩu, khóa truy cập hoặc dữ liệu cần giữ bí mật**: nội dung vẫn có thể xuất hiện trong mã HTML, dữ liệu tải qua mạng hoặc DOM.

### 3.1. `hidden` không tự động ngăn thực thi script hoặc gửi dữ liệu

Một vùng ẩn không làm các script bên trong ngừng chạy chỉ vì nó bị ẩn. Tương tự, một trường biểu mẫu vẫn có thể tham gia việc gửi dữ liệu nếu nó có tên, không bị vô hiệu hóa và đáp ứng các quy tắc gửi biểu mẫu:

~~~html
<form action="/dang-ky" method="get">
  <input name="maKhoaHoc" value="HTML-01" hidden>
  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Khi gửi biểu mẫu, trường `maKhoaHoc` có thể được gửi cùng giá trị `HTML-01` dù trường nhập không hiển thị. `hidden` chỉ phản ánh tình trạng trình bày; **nó không thay thế** quy tắc gửi dữ liệu, `disabled` hoặc xác thực ở máy chủ.

## 4. `hidden="until-found"`: ẩn nhưng vẫn có thể tìm đến

Trạng thái **Hidden Until Found** dành cho nội dung chưa cần mở rộng, nhưng vẫn đáng để người dùng tìm thấy qua tính năng “Find in page” hoặc điều hướng đến một fragment có dấu `#`.

~~~html
<main>
  <h1>Hướng dẫn thực hành HTML</h1>
  <p>
    <a href="#loi-thuong-gap">Đi tới các lỗi thường gặp</a>
  </p>

  <section id="loi-thuong-gap" hidden="until-found">
    <h2>Lỗi thường gặp</h2>
    <p>Quên gắn nhãn cho ô nhập trong biểu mẫu.</p>
  </section>
</main>
~~~

Với trình duyệt **hỗ trợ** tính năng này, quá trình thường diễn ra như sau:

1. Ban đầu nội dung bên trong `section` được giấu.
2. Người dùng tìm cụm “Quên gắn nhãn” hoặc đi theo liên kết `#loi-thuong-gap`.
3. Trước khi làm hiện vùng liên quan, trình duyệt phát sự kiện `beforematch` cho phần tử sẽ được mở.
4. Trình duyệt bỏ thuộc tính `hidden` để hiện nội dung, sau đó điều hướng/cuộn tới vị trí tìm được.

Bạn có thể quan sát sự kiện đó:

~~~html
<section id="vi-du-tim-kiem" hidden="until-found">
  <h2>Gợi ý tối ưu tài liệu</h2>
  <p>Dùng tiêu đề và nhãn HTML có ngữ nghĩa.</p>
</section>

<script>
  const khuVuc = document.getElementById("vi-du-tim-kiem");

  khuVuc.addEventListener("beforematch", () => {
    console.log("Trình duyệt chuẩn bị làm hiện khu vực được tìm thấy.");
  });
</script>
~~~

**Những điểm khác biệt quan trọng:**

- Hidden Until Found được triển khai bằng cơ chế tương ứng `content-visibility: hidden` ở các trình duyệt hỗ trợ, **không tương đương** với `display: none` thông thường.
- Phần tử chứa có thể **vẫn chiếm chỗ trong bố cục** và phần khung, viền hoặc nền bên ngoài có thể vẫn nhìn thấy dù nội dung con đang ẩn. Khi cần kiểu dáng, đặt viền và nền lên phần tử *con bên trong* thay vì lên chính phần tử `hidden="until-found"`.
- Nếu áp dụng `display: none`, `display: contents` hoặc `display: inline` trực tiếp lên phần tử Hidden Until Found, trình duyệt có thể không thể tự làm hiện nó khi tìm kiếm/điều hướng vì không có hộp khối thích hợp. Tránh các quy tắc CSS làm mất hành vi này.
- **Mức hỗ trợ giữa trình duyệt còn khác nhau.** Trình duyệt không hỗ trợ từ khóa `until-found` có thể coi nó như giá trị `hidden` không hợp lệ và giữ nội dung bị ẩn thông thường. Hãy thử trên các trình duyệt cần hỗ trợ và thiết kế đường truy cập dự phòng cho nội dung thiết yếu.
- `hidden="until-found"` **không có nghĩa là bảo mật**: mục tiêu của nó chính là cho phép tìm ra và làm hiện nội dung.

Một quy tắc CSS dễ gây lỗi:

~~~css
/* Không nên áp dụng bao trùm nếu trang có hidden="until-found". */
[hidden] {
  display: none !important;
}
~~~

Quy tắc trên ép **cả hai trạng thái** về `display: none`, khiến trạng thái Hidden Until Found không còn hoạt động đúng mục đích. Với Hidden thông thường, cũng cần cẩn thận: CSS `display: block`, `display: flex` hoặc các khai báo khác có thể ghi đè cách trình duyệt ẩn một phần tử. Luôn kiểm tra **kiểu tính toán thực tế** nếu vùng được gắn `hidden` vẫn xuất hiện.

## 5. So sánh `hidden` với các cách ẩn hoặc khóa tương tác khác

Nhiều cơ chế có tên gần giống nhau nhưng giải quyết **những nhu cầu khác nhau**. Bảng sau mô tả hành vi thông dụng khi không có các quy tắc CSS hoặc script phá vỡ hành vi mặc định:

| Cách áp dụng | Có còn nhìn thấy? | Chiếm chỗ bố cục? | Tab/nhấp với điều khiển bên trong? | Công nghệ hỗ trợ |
| --- | --- | --- | --- | --- |
| `hidden` thông thường | Không | Thường không | Không thể thao tác theo cách thông thường khi vùng không được hiển thị | Thường không hiện như nội dung độc lập |
| `hidden="until-found"` | Nội dung con chưa hiện | Hộp chứa có thể còn | Chưa thao tác với nội dung con cho đến khi được làm hiện | Cần kiểm thử theo trình duyệt và cơ chế làm hiện |
| CSS `display: none` | Không | Không | Không thể thao tác với nội dung bị loại khỏi hiển thị | Thường không hiện trong cây khả năng tiếp cận |
| CSS `visibility: hidden` | Không | Thường có | Thường không thể thao tác | Thường không hiện trong cây khả năng tiếp cận |
| CSS `opacity: 0` | Không thấy bằng mắt | Có | **Vẫn có thể** nhận focus hoặc tương tác nếu không chặn riêng | Có thể vẫn được công nghệ hỗ trợ nhận diện |
| `aria-hidden="true"` | **Có** nếu CSS vẫn cho hiển thị | Có | **Vẫn có thể** nhận focus và nhấp; không tự khóa | Ẩn phần tử và nội dung con khỏi cây khả năng tiếp cận |
| `inert` | **Có**, trừ khi được CSS ẩn riêng | Có | Chặn tương tác, chọn văn bản và focus trong vùng theo cơ chế inert | Loại vùng inert khỏi cây khả năng tiếp cận |
| `disabled` trên điều khiển hỗ trợ | Thường có | Có | Điều khiển bị vô hiệu hóa và thường không nhận focus theo thứ tự Tab | Thường vẫn được nhận biết là điều khiển đang bị vô hiệu hóa |

Không nên chọn kỹ thuật chỉ dựa trên việc “chữ đã biến mất khỏi màn hình chưa”. Cần xác định người dùng có cần **đọc nội dung**, **nhìn thấy trạng thái** hay **thao tác** với nó không.

### 5.1. `aria-hidden` chỉ thay đổi khả năng tiếp cận, không khóa điều khiển

~~~html
<!-- Phù hợp: biểu tượng trang trí, nút vẫn có tên đọc được. -->
<button type="button">
  <span aria-hidden="true">🔍</span>
  Tìm kiếm
</button>
~~~

`aria-hidden="true"` loại nội dung khỏi cây khả năng tiếp cận, nhưng không làm thay đổi trực tiếp việc hiển thị hoặc khả năng nhận focus. Vì thế, đoạn sau **là lỗi thiết kế**:

~~~html
<!-- Không phù hợp: nút vẫn có thể nhận focus nhưng bị giấu khỏi AT. -->
<div aria-hidden="true">
  <button type="button">Tiếp tục</button>
</div>
~~~

Đừng đặt `aria-hidden="true"` trên phần tử có thể nhận focus hoặc tổ tiên của chúng. Nếu nội dung thực sự không còn liên quan và cần ẩn khỏi cả giao diện lẫn cây khả năng tiếp cận, ưu tiên `hidden` thông thường khi phù hợp. **Không cần thêm `aria-hidden="true"` cho phần tử đã bị `hidden` thông thường**, vì hai trạng thái này thường trùng mục tiêu.

### 5.2. `inert`: nội dung còn nhìn thấy nhưng tạm thời không thể tương tác

~~~html
<section inert aria-label="Bản xem trước chưa kích hoạt">
  <p>Đây là bản xem trước của thao tác đăng ký.</p>
  <a href="/thanh-toan">Tiếp tục thanh toán</a>
  <button type="button">Sửa thông tin</button>
</section>
~~~

Vùng trên vẫn có thể được trình bày, nhưng người dùng không thao tác với các điều khiển bên trong như bình thường. `inert` là thuộc tính toàn cục dạng boolean, thường hữu ích cho vùng giao diện phía sau một hộp thoại modal hoặc một khu vực đang tạm khóa tương tác.

**Khác biệt then chốt:** `hidden` thông thường có nghĩa nội dung chưa cần **trình bày**; `inert` có nghĩa vùng không nên **tương tác**, nhưng có thể vẫn nhìn thấy. Vì `inert` cũng ảnh hưởng đến cây khả năng tiếp cận, không dùng nó để khóa một vùng chứa thông tin mà người dùng vẫn cần đọc bằng trình đọc màn hình.

### 5.3. `disabled` và `readonly` dành cho điều khiển biểu mẫu

~~~html
<label for="ma">Mã lớp</label>
<input id="ma" name="ma" value="HTML-01" readonly>

<label for="dang-ky">Đăng ký</label>
<button id="dang-ky" type="submit" disabled>Chưa thể đăng ký</button>
~~~

- `disabled` chỉ có ý nghĩa trên các phần tử biểu mẫu hỗ trợ nó. Nó vô hiệu hóa điều khiển; một điều khiển bị `disabled` thường **không được gửi** cùng dữ liệu biểu mẫu.
- `readonly` trên loại ô nhập hỗ trợ nó giữ giá trị ở chế độ chỉ đọc, nhưng người dùng thường vẫn có thể focus và sao chép nội dung; giá trị thường **vẫn được gửi** khi biểu mẫu được nộp.
- Cả hai cơ chế trên không có nghĩa là ẩn phần tử. Nếu người dùng cần biết tại sao nút chưa bấm được, nên có lời giải thích ở gần thay vì chỉ thay màu.

### 5.4. `<input type="hidden">` là loại trường biểu mẫu, khác `hidden`

~~~html
<form action="/ghi-danh" method="post">
  <input type="hidden" name="maKhoaHoc" value="WEB_HTML">

  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <button type="submit">Ghi danh</button>
</form>
~~~

`type="hidden"` tạo một **điều khiển biểu mẫu chuyên dụng không hiển thị**, thường dùng để kèm dữ liệu phụ khi gửi biểu mẫu. Nó khác với việc gắn thuộc tính toàn cục `hidden` lên một phần tử bất kỳ. Cả hai đều **không phải** cách bảo vệ dữ liệu nhạy cảm; giá trị được gửi từ trình duyệt cần được máy chủ kiểm tra.

## 6. Nội dung ẩn và các điều khiển tương tác: những lỗi thường gặp

### 6.1. Nút hoặc liên kết nằm trong vùng ẩn

~~~html
<section id="buoc-2" hidden>
  <h2>Bước 2</h2>
  <a href="/xac-nhan">Đến trang xác nhận</a>
  <button type="button">Lưu tạm</button>
</section>
~~~

Ở trạng thái Hidden thông thường, liên kết và nút trong vùng này **không phải các thao tác đang được trình bày**. Người dùng không thể dựa vào việc Tab tới chúng để tiếp tục quy trình. Chỉ mở vùng khi người dùng thực sự cần thực hiện bước 2 và bảo đảm các hành động quan trọng có trạng thái truy cập rõ ràng.

Nếu người dùng đã đưa focus vào một vùng rồi ứng dụng bất ngờ ẩn vùng đó, focus có thể rơi vào vị trí gây khó hiểu. Khi thu gọn nội dung đang chứa phần tử được focus, hãy chủ động chuyển focus đến điều khiển hợp lý (ví dụ nút “Hiện chi tiết”) trước khi ẩn, nếu luồng tương tác yêu cầu.

### 6.2. Liên kết tới nội dung có `hidden` thông thường

~~~html
<a href="#chi-tiet">Đọc hướng dẫn chi tiết</a>

<!-- Không phù hợp: đích vẫn bị ẩn thông thường. -->
<section id="chi-tiet" hidden>
  <h2>Hướng dẫn chi tiết</h2>
  <p>Nội dung người dùng cần đọc.</p>
</section>
~~~

Người dùng thấy liên kết nhưng có thể không đến được nội dung được hứa hẹn. Nếu muốn nội dung luôn có thể tiếp cận khi theo liên kết, hãy **hiện nội dung** hoặc dùng cơ chế hỗ trợ mở phù hợp, ví dụ `hidden="until-found"` trong môi trường có hỗ trợ và có dự phòng, hay một vùng `<details>` có `<summary>` để mở trực tiếp.

### 6.3. Ẩn nội dung thiết yếu ngay từ đầu rồi trông chờ JavaScript

~~~html
<!-- Rủi ro: nếu JavaScript lỗi, tài liệu quan trọng không hiện. -->
<div id="huong-dan" hidden>
  <p>Đây là hướng dẫn bắt buộc trước khi nộp biểu mẫu.</p>
</div>
~~~

Nếu script chịu trách nhiệm bỏ `hidden` không tải, người dùng không đọc được hướng dẫn. Trong một tài liệu HTML được thiết kế để vẫn hữu dụng khi CSS/JavaScript tải chậm hoặc gặp lỗi, hãy để **nội dung cốt lõi hiện trong HTML trước**, rồi chỉ thu gọn nó khi tính năng mở/đóng đã được JavaScript khởi tạo thành công.

## 7. Ví dụ hoàn chỉnh: “Xem thêm” có khả năng hoạt động khi JavaScript lỗi

Trường hợp: trang học HTML có phần giải thích mở rộng. Mục tiêu là người dùng **luôn đọc được nội dung** nếu JavaScript không chạy; khi JavaScript chạy, họ có thể thu gọn hoặc mở lại bằng nút thật.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Giải thích thuộc tính hidden</title>
  </head>
  <body>
    <main>
      <h1>Thuộc tính hidden trong HTML</h1>
      <p>Phần giải thích dưới đây luôn có sẵn trong tài liệu HTML.</p>

      <section aria-labelledby="tieu-de-chi-tiet">
        <h2 id="tieu-de-chi-tiet">Giải thích chi tiết</h2>

        <!-- Chỉ hiện nút này khi JavaScript đã khởi tạo. -->
        <button
          id="nut-chi-tiet"
          type="button"
          aria-controls="noi-dung-chi-tiet"
          aria-expanded="true"
          hidden>
          Ẩn chi tiết
        </button>

        <!-- Nội dung quan trọng hiện sẵn, kể cả khi script lỗi. -->
        <div id="noi-dung-chi-tiet">
          <p>hidden cho biết nội dung hiện không cần được trình bày.</p>
          <p>Nội dung được ẩn vẫn tồn tại trong DOM.</p>
        </div>
      </section>
    </main>

    <script>
      const nut = document.getElementById("nut-chi-tiet");
      const noiDung = document.getElementById("noi-dung-chi-tiet");

      if (nut && noiDung) {
        function datMoRong(dangMo) {
          noiDung.hidden = !dangMo;
          nut.setAttribute("aria-expanded", String(dangMo));
          nut.textContent = dangMo ? "Ẩn chi tiết" : "Hiện chi tiết";
        }

        nut.addEventListener("click", () => {
          datMoRong(noiDung.hidden);
        });

        // Chỉ sau khi có bộ xử lý click mới thu gọn và hiện nút.
        datMoRong(false);
        nut.hidden = false;
      }
    </script>
  </body>
</html>
~~~

**Phân tích luồng hoạt động:**

1. Khi trang vừa tải HTML, nút điều khiển đang ẩn; phần giải thích **đang hiển thị**. Người dùng đọc được tài liệu mà không phụ thuộc JavaScript.
2. Khi JavaScript chạy, script gắn sự kiện `click`, sau đó thu gọn nội dung bằng `noiDung.hidden = true` và làm hiện nút. Nội dung lúc này được bổ sung khả năng mở/đóng.
3. Khi bấm “Hiện chi tiết”, script đổi `hidden` thành `false`. Khi bấm “Ẩn chi tiết”, script đổi nó thành `true`.
4. Thuộc tính `aria-expanded` được đồng bộ thành `"true"` hoặc `"false"` để công nghệ hỗ trợ nhận biết trạng thái mở rộng của điều khiển. `aria-controls` trỏ đến `id` của vùng điều khiển.
5. Nếu JavaScript lỗi trước khi khởi tạo, nút vẫn ẩn và phần giải thích vẫn hiện. Không xuất hiện một nút không hoạt động đánh lừa người dùng.

**Giới hạn của ví dụ:** Đây là mẫu tối giản để học thuộc tính `hidden`, không bao gồm lưu trạng thái, hiệu ứng chuyển động hoặc các giao diện phức tạp. Nếu nội dung thu gọn có thể chứa focus do nhiều loại tương tác, cần xử lý thêm việc chuyển focus hợp lý trước khi ẩn vùng.

### 7.1. Khi không cần JavaScript, dùng phần tử `<details>`

Với phần thông tin mở rộng đơn giản, HTML có sẵn mẫu tương tác:

~~~html
<details>
  <summary>Xem ví dụ thuộc tính hidden</summary>
  <p>Phần nội dung này xuất hiện khi người dùng mở mục chi tiết.</p>
</details>
~~~

Trình duyệt cung cấp cơ chế mở/đóng bằng chuột và bàn phím cho `<summary>`. Mẫu này thường là lựa chọn tốt khi chỉ cần một vùng tiết lộ nội dung; không cần tự viết nút, theo dõi `aria-expanded` hoặc quản lý sự kiện click. `<details open>` biểu thị trạng thái mở ban đầu, trong đó `open` là thuộc tính boolean; `open="false"` **vẫn có nghĩa là mở**.

Đừng dùng `hidden` để thay thế một cách máy móc cho mọi mẫu nội dung mở rộng. Một số tình huống nên dùng `<details>`, một số cần hành vi phức tạp hơn với JavaScript, và một số nội dung cần được trình bày liên tục.

## 8. Cách kiểm tra trên trình duyệt

Khi một phần tử “không thấy đâu”, hãy phân tích lần lượt:

1. **Kiểm tra HTML/DOM:** Có thuộc tính `hidden` không? Giá trị là rỗng, `hidden`, `until-found` hay `false`? Thuộc tính có bị script thay đổi không?
2. **Kiểm tra CSS tính toán:** Có quy tắc `display` hoặc `visibility` nào ghi đè không? Có rule `[hidden] { display: none !important; }` làm hỏng trường hợp `until-found` không?
3. **Kiểm tra mục tiêu tương tác:** Vùng ẩn có chứa liên kết, nút hoặc trường nhập mà người dùng buộc phải thao tác không? Có điều khiển nào vẫn focus được dù bị che chỉ bằng `opacity: 0` hoặc `aria-hidden` không?
4. **Kiểm tra công nghệ hỗ trợ:** Nội dung và điều khiển có được trình bày hợp lý qua cây khả năng tiếp cận không? Trạng thái mở/đóng có tên và thông tin nhất quán không?
5. **Thử tình huống lỗi tài nguyên:** Tạm tắt JavaScript, kiểm tra khi CSS chưa tải, tìm kiếm trong trang và truy cập liên kết `#fragment`. Nội dung quan trọng vẫn có đường đọc không?

Để kiểm tra DOM:

~~~js
const phanTu = document.getElementById("noi-dung-chi-tiet");

console.log(phanTu?.hasAttribute("hidden"));
console.log(phanTu?.getAttribute("hidden"));
console.log(phanTu?.hidden);
console.log(phanTu ? getComputedStyle(phanTu).display : "Không tìm thấy");
~~~

Kết quả `getComputedStyle(...).display` chỉ mô tả một phần cách trình bày. Để xác định đầy đủ khả năng thao tác, cần xem cả focus, `inert`, `disabled`, cây khả năng tiếp cận và cấu trúc DOM.

## 9. Bài tập thực hành

### Bài A — Đoán trạng thái

Cho các dòng HTML:

~~~html
<p id="a" hidden>Thông báo A</p>
<p id="b" hidden="false">Thông báo B</p>
<p id="c" hidden="">Thông báo C</p>
<p id="d" hidden="until-found">Thông báo D</p>
<p id="e">Thông báo E</p>
~~~

Hãy xác định:

1. Những phần tử nào ở trạng thái Hidden thông thường?
2. Phần tử nào có thể được làm hiện tự động nhờ “Find in page” trong trình duyệt hỗ trợ?
3. Phần tử nào ở trạng thái không ẩn?
4. Vì sao `hidden="false"` không phải lệnh hiển thị?

### Bài B — Chọn đúng cơ chế

Với mỗi tình huống, chọn phương án phù hợp nhất trong `hidden`, `inert`, `disabled`, `aria-hidden`, `<details>` hoặc để hiện bình thường:

1. Biểu tượng kính lúp đứng trước chữ “Tìm kiếm” trên một nút, chỉ dùng để trang trí.
2. Một bước nhập thông tin chưa đến lượt hiển thị trong quy trình đăng ký.
3. Nút “Gửi” cần được nhìn thấy nhưng đang vô hiệu hóa do dữ liệu chưa hợp lệ.
4. Một vùng giao diện ở phía sau hộp thoại modal đang mở, chưa được phép thao tác.
5. Phần giải thích thêm mà người đọc muốn tự mở hoặc đóng, không cần JavaScript.
6. Cảnh báo bắt buộc phải đọc trước khi gửi đăng ký, trong trang có thể mất JavaScript.

### Bài C — Sửa mã “Xem hướng dẫn”

Mã ban đầu:

~~~html
<button id="nut-huong-dan">Xem hướng dẫn</button>
<div id="huong-dan" hidden="false">
  <p>Điền đúng email để nhận tài liệu khóa HTML.</p>
</div>

<script>
  const nut = document.getElementById("nut-huong-dan");
  const bang = document.getElementById("huong-dan");
  nut.addEventListener("click", () => {
    bang.setAttribute("hidden", "false");
  });
</script>
~~~

Hãy chỉ ra ít nhất ba vấn đề và sửa để khi JavaScript không chạy, hướng dẫn vẫn đọc được. Cập nhật cả thông tin mở/đóng trên nút.

<details>
<summary>Đáp án tự đối chiếu</summary>

**Bài A:** `a`, `b` và `c` đều ở trạng thái Hidden. `d` ở trạng thái Hidden Until Found và **có thể** tự được làm hiện nếu trình duyệt hỗ trợ hành vi đó. `e` là Not Hidden. `false` là giá trị không hợp lệ của thuộc tính `hidden` và được xử lý như Hidden.

**Bài B:**

1. `aria-hidden="true"` trên **biểu tượng**, giữ chữ “Tìm kiếm” làm nhãn truy cập cho nút.
2. `hidden` thông thường cho vùng chưa cần trình bày, với điều kiện có đường mở phù hợp khi đến bước đó.
3. `disabled` trên nút biểu mẫu, đồng thời giải thích lý do nếu cần.
4. `inert` cho vùng không nên tương tác; cần thiết kế modal đúng ngữ nghĩa và quản lý focus phù hợp.
5. `<details>` cùng `<summary>`.
6. Để cảnh báo **hiện sẵn trong HTML**, không yêu cầu JavaScript mới có thể đọc.

**Bài C:** `hidden="false"` vẫn bị ẩn, script đặt lại cùng giá trị nên không làm hiện nội dung, nút không có `type="button"` và không cập nhật `aria-expanded`. Nếu script lỗi, người đọc không thể thấy hướng dẫn. Có thể sửa bằng mẫu tăng cường dần:

~~~html
<button
  id="nut-huong-dan"
  type="button"
  aria-controls="huong-dan"
  aria-expanded="true"
  hidden>
  Ẩn hướng dẫn
</button>

<div id="huong-dan">
  <p>Điền đúng email để nhận tài liệu khóa HTML.</p>
</div>

<script>
  const nut = document.getElementById("nut-huong-dan");
  const bang = document.getElementById("huong-dan");

  function doiTrangThai(dangMo) {
    bang.hidden = !dangMo;
    nut.setAttribute("aria-expanded", String(dangMo));
    nut.textContent = dangMo ? "Ẩn hướng dẫn" : "Xem hướng dẫn";
  }

  nut.addEventListener("click", () => {
    doiTrangThai(bang.hidden);
  });

  doiTrangThai(false);
  nut.hidden = false;
</script>
~~~

Mã này hiển thị sẵn hướng dẫn trong HTML; JavaScript mới thu gọn và cung cấp nút điều khiển. Để tránh lỗi khi tích hợp vào ứng dụng lớn, nên đặt script ở vị trí phần tử đã được phân tích xong hoặc dùng cơ chế tải script phù hợp.

</details>

## 10. Câu hỏi tự kiểm tra

1. Vì sao `hidden="false"` vẫn làm nội dung bị ẩn?
2. Một phần tử có `hidden` có còn ở trong DOM không? Vì sao đây không phải cách bảo vệ bí mật?
3. Khi nào nên dùng `hidden="until-found"` thay cho `hidden` thông thường? Cần kiểm tra giới hạn nào?
4. `aria-hidden="true"` có ngăn một nút nhận focus không?
5. Có điểm gì khác nhau giữa `inert`, `disabled` và `hidden`?
6. Trường `<input name="idLop" hidden>` có thể vẫn được gửi theo biểu mẫu không?
7. Quy tắc CSS nào có thể khiến `hidden="until-found"` không mở được khi “Find in page”?
8. Vì sao mẫu “nội dung hiện trước, chỉ thu gọn sau khi JS khởi tạo thành công” bền vững hơn khi tải tài nguyên chậm?

## 11. Ghi nhớ và thực hành tốt

**`hidden` thông thường** biểu thị nội dung chưa cần được trình bày; **`hidden="until-found"`** dành cho nội dung đang ẩn nhưng vẫn muốn có thể được tìm thấy và làm hiện khi trình duyệt hỗ trợ. Không dùng `hidden="false"` để bỏ trạng thái ẩn; hãy xóa thuộc tính hoặc đặt `element.hidden = false`.

Khi chọn cơ chế ẩn hoặc khóa, hãy đánh giá đồng thời **hiển thị**, **bàn phím**, **cây khả năng tiếp cận**, **khả năng tìm kiếm**, **biểu mẫu** và **DOM**. `aria-hidden` không vô hiệu hóa thao tác; `inert` khóa tương tác của vùng nhưng không tự ẩn giao diện; `disabled` dành cho điều khiển hỗ trợ nó; `<input type="hidden">` là trường dữ liệu biểu mẫu.

Nội dung cốt lõi nên có đường truy cập ngay trong HTML. Nếu JavaScript chỉ để tăng trải nghiệm, hãy khởi tạo tính năng thành công trước khi thu gọn những nội dung mà người dùng vẫn cần đọc. Điều này góp phần làm cho tài liệu HTML có ngữ nghĩa, dễ tiếp cận và hữu ích ngay cả khi tài nguyên tải chậm hoặc lỗi.

### Tài liệu tham khảo

- [HTML Living Standard — The `hidden` attribute](https://html.spec.whatwg.org/multipage/interaction.html#the-hidden-attribute)
- [MDN — `hidden` HTML global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/hidden)
- [MDN — `HTMLElement.hidden`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/hidden)
- [MDN — `inert` HTML global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert)
- [MDN — ARIA `aria-hidden`](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-hidden)
