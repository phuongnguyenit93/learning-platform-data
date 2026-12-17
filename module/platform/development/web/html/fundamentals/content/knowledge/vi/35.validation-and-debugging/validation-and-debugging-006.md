# Kiểm tra biểu mẫu qua dữ liệu request thực tế được gửi

Một biểu mẫu HTML có thể hiển thị đúng trên màn hình nhưng máy chủ vẫn nhận thiếu trường, nhận sai giá trị hoặc không thấy request nào. Ví dụ, người học chọn ca “Buổi chiều” và đánh dấu “Nhắc lịch qua email”, nhưng phía máy chủ chỉ nhận tên và email. Nhìn vào các ô nhập không đủ để kết luận nguyên nhân: cần quan sát **request HTTP mà trình duyệt thực sự gửi**.

Trong mô-đun **WEB_HTML**, chương **Kiểm tra và gỡ lỗi** kết nối kiến thức về cấu trúc trang, biểu mẫu, DOM và quá trình tải tài nguyên với quy trình kiểm chứng thực tế. Bài học này hướng dẫn xác định **phần nào của form được đưa vào request**, kiểm tra phương thức, URL, kiểu mã hóa và dữ liệu gửi trong DevTools, sau đó chẩn đoán sai lệch trước khi sửa HTML hoặc JavaScript.

## 1. Từ điều khiển HTML đến request HTTP

Giả sử trang có biểu mẫu đăng ký sự kiện:

~~~html
<form id="registration" action="/dang-ky" method="post">
  <label for="full-name">Họ tên</label>
  <input
    id="full-name"
    name="fullName"
    type="text"
    value="Lê An"
    required
  >

  <label for="email">Email</label>
  <input
    id="email"
    name="email"
    type="email"
    value="an@example.com"
    required
  >

  <label for="session">Ca học</label>
  <select id="session" name="session">
    <option value="morning" selected>Buổi sáng</option>
    <option value="afternoon">Buổi chiều</option>
  </select>

  <fieldset>
    <legend>Kênh nhắc lịch</legend>
    <label>
      <input
        type="checkbox"
        name="reminder"
        value="email"
        checked
      >
      Email
    </label>
    <label>
      <input type="checkbox" name="reminder" value="sms">
      SMS
    </label>
  </fieldset>

  <label for="note">Ghi chú</label>
  <textarea id="note" name="note">Mang laptop</textarea>

  <input type="hidden" name="source" value="website">
  <button type="submit" name="intent" value="register">
    Đăng ký
  </button>
</form>
~~~

Giả sử người dùng **không chỉnh sửa** bất kỳ trường nào và bấm nút “Đăng ký”. Những cặp tên–giá trị dự kiến sẽ được gửi là:

| Tên trường gửi đi | Giá trị | Lấy từ đâu? |
| --- | --- | --- |
| `fullName` | `Lê An` | Giá trị hiện tại của ô họ tên |
| `email` | `an@example.com` | Giá trị hiện tại của ô email |
| `session` | `morning` | Thuộc tính `value` của lựa chọn đang chọn |
| `reminder` | `email` | Checkbox đang được đánh dấu |
| `note` | `Mang laptop` | Nội dung hiện tại của textarea |
| `source` | `website` | Giá trị trường ẩn |
| `intent` | `register` | Nút submit có tên đã được dùng để gửi |

Checkbox SMS **không được đánh dấu**, nên cặp `reminder=sms` không có trong lần gửi này.

**Điểm quan trọng:** request sử dụng **giá trị hiện tại khi gửi**, không nhất thiết là giá trị được viết ban đầu trong HTML nguồn. Nếu người dùng đổi ca sang “Buổi chiều”, máy chủ sẽ nhận `session=afternoon`; nếu sửa họ tên thành “Bình”, request sẽ chứa giá trị mới, dù `getAttribute("value")` có thể vẫn trả về giá trị mặc định.

### Các thành phần quyết định nơi và cách gửi

- `action`: URL đích. Nếu là `/dang-ky`, đường dẫn này được giải quyết theo origin của trang.
- `method`: với `get`, trình duyệt thường đưa các cặp trường vào query của URL; với `post`, chúng thường nằm trong body.
- `enctype`: định dạng mã hóa dữ liệu. Khi `method="post"`, mặc định thường là `application/x-www-form-urlencoded`; biểu mẫu có tệp thường dùng `multipart/form-data`.
- `name` của từng control: **khóa** mà máy chủ nhận. `id` dùng để xác định phần tử trong DOM, gắn với `<label>` và CSS/JS; `id` **không thay thế `name`**.
- Nút submit được kích hoạt có thể mang `name`/`value` hoặc ghi đè `formaction`, `formmethod`, `formenctype`.

Các thuộc tính `required`, `minlength`, `type="email"` có thể ngăn gửi form khi giá trị không hợp lệ. Chúng không làm cho dữ liệu do máy chủ nhận trở thành đáng tin cậy.

## 2. Quy tắc xác định điều khiển nào thực sự được gửi

Trình duyệt xây dựng tập các **form controls đủ điều kiện đóng góp dữ liệu** khi gửi biểu mẫu. Nói đơn giản, chỉ các control có liên kết với biểu mẫu, có tên thích hợp và không bị loại theo trạng thái/loại điều khiển mới đóng góp cặp tên–giá trị.

| Trường hợp | Có trong dữ liệu gửi? | Ví dụ/giải thích |
| --- | --- | --- |
| Ô nhập có `name` và không bị vô hiệu hóa | Thông thường có | `<input name="city" value="Huế">` → `city=Huế` |
| Ô chỉ có `id`, không có `name` | Không | `id="city"` không phải tên tham số gửi |
| Ô có `disabled` | Không | Bị loại khỏi dữ liệu gửi; cả control trong fieldset disabled thường cũng bị loại, với một số ngoại lệ cấu trúc |
| Ô có `readonly` và `name` | Có, nếu thuộc loại hỗ trợ readonly và đủ điều kiện | Không cho người dùng sửa trực tiếp nhưng vẫn có thể được gửi |
| `<input type="hidden" name="source">` | Có | Ẩn về giao diện nhưng có giá trị gửi |
| Checkbox chưa chọn | Không | Không gửi cặp tên–giá trị của checkbox đó |
| Checkbox đã chọn | Có | Dùng `value`; nếu thiếu `value` thì mặc định thường là `on` |
| Nhóm radio | Chỉ radio được chọn | Nếu không chọn radio nào, nhóm có thể không có tham số |
| `<select>` một lựa chọn | Có giá trị option đang được chọn | Gửi `value` của option, không mặc nhiên là phần chữ hiện trên giao diện |
| `<select multiple>` | Có thể có nhiều cặp cùng tên | Một cặp cho mỗi option đang chọn |
| `<textarea name="note">` | Có | Có thể là chuỗi rỗng nếu người dùng chưa gõ |
| Nút `type="button"` hoặc `type="reset"` | Không gửi dữ liệu như nút submit | Không phải nút kích hoạt gửi |
| Nút `type="submit"` có `name` | Chỉ submitter được kích hoạt đóng góp | Các nút submit khác thường không cùng đóng góp |
| Input có thuộc tính `hidden` hoặc bị CSS ẩn | Có thể có | Không hiển thị **không đồng nghĩa** với `disabled` |

Để tránh nhầm:

- **Thiếu tham số** khác với **tham số có giá trị rỗng**. Ví dụ `note=` có thể biểu thị textarea đang trống; không có `reminder` có thể do checkbox không được chọn.
- Một `name` có thể xuất hiện nhiều lần trong cùng request. Không nên mặc định dữ liệu chỉ là ánh xạ mỗi khóa thành đúng một giá trị.
- Control nằm **bên ngoài** thẻ `<form>` vẫn có thể thuộc biểu mẫu nếu được liên kết bằng thuộc tính `form="id-cua-form"`. Ngược lại, điều khiển trông như nằm trong form nhưng bị vô hiệu hóa hoặc thiếu `name` vẫn không gửi.
- Control vừa được JavaScript thay đổi có thể gửi giá trị khác so với `value` attribute trong HTML nguồn.
- Một form không hợp lệ về HTML, chẳng hạn các thẻ `<form>` lồng nhau, có thể khiến trình duyệt sửa cấu trúc DOM và liên kết control ngoài dự đoán. Hãy kiểm tra DOM thật trong tab **Elements**.

## 3. Quan sát request GET: dữ liệu nằm trong URL

Form tìm kiếm thường dùng GET:

~~~html
<form action="/tim-kiem" method="get">
  <label for="search">Từ khóa</label>
  <input
    id="search"
    type="search"
    name="q"
    value="HTML & CSS"
  >
  <button type="submit">Tìm</button>
</form>
~~~

Khi gửi, URL có thể trông như:

~~~http
GET /tim-kiem?q=HTML+%26+CSS HTTP/1.1
Host: example.org
~~~

Trong kiểu mã hóa form URL-encoded, khoảng trắng thường được biểu diễn bằng `+`, dấu `&` bên trong giá trị được mã hóa thành `%26`. Nếu dùng Unicode, chữ tiếng Việt được chuyển thành byte theo UTF-8 rồi phần byte cần escape được biểu diễn dưới dạng `%HH`; ví dụ `Lê An` có thể xuất hiện là `L%C3%AA+An`.

Ví dụ phản hồi `GET` ở trên là minh họa; trình duyệt thực tế có thể bổ sung các request headers. Với GET chuẩn từ form, dữ liệu form được thể hiện trong **URL query**, không phải dưới dạng body form thông thường.

**Không đưa dữ liệu bí mật vào URL query**, vì URL có thể hiện trong thanh địa chỉ, lịch sử, nhật ký và công cụ phân tích. POST cũng **không tự tạo bảo mật**: cả GET và POST đều cần HTTPS và kiểm soát dữ liệu nhạy cảm đúng cách.

## 4. Quan sát request POST: dữ liệu nằm trong body

Đối với form đăng ký ở phần 1, ví dụ request có thể có:

~~~http
POST /dang-ky HTTP/1.1
Host: example.org
Content-Type: application/x-www-form-urlencoded

fullName=L%C3%AA+An&email=an%40example.com&session=morning&reminder=email&note=Mang+laptop&source=website&intent=register
~~~

Đây là **minh họa các trường chính**, không phải request với mọi header thực tế. Các mục `fullName`, `email`, `session`, `reminder`, `note`, `source` và `intent` nằm trong **request body**. Header `Content-Type` cho máy chủ biết body sử dụng định dạng gì.

Nếu thay `method="post"` bằng `method="get"`, cùng các cặp trường thường được mã hóa vào URL query. Đổi phương thức HTTP làm thay đổi **vị trí gửi dữ liệu** và kỳ vọng xử lý của máy chủ; không tự động sửa lỗi thiếu `name` hoặc checkbox chưa được chọn.

### Ba kiểu encoding cần phân biệt

| `enctype` | Dùng khi nào | Điều sẽ thấy trong request |
| --- | --- | --- |
| `application/x-www-form-urlencoded` | Thông dụng cho POST không tải tệp; cũng là kiểu dùng để tạo query của form GET | Các cặp `key=value` được mã hóa và nối bằng `&` |
| `multipart/form-data` | Tải tệp; cũng dùng được cho dữ liệu thông thường | Body nhiều phần, mỗi phần có tên trường, ranh giới `boundary` |
| `text/plain` | Hiếm dùng cho ứng dụng thực tế | Dạng văn bản thô, không thích hợp thay thế định dạng form an toàn và rõ ràng |

Ví dụ tải tệp:

~~~html
<form
  action="/nop-minh-chung"
  method="post"
  enctype="multipart/form-data"
>
  <label for="description">Mô tả</label>
  <input id="description" name="description" type="text">

  <label for="attachment">Tệp minh chứng</label>
  <input
    id="attachment"
    name="attachment"
    type="file"
    accept=".pdf,image/png,image/jpeg"
  >

  <button type="submit">Gửi tệp</button>
</form>
~~~

Ở DevTools, body sẽ có những phần cho `description` và `attachment`; phần tệp có thể hiển thị tên, loại nội dung hoặc dữ liệu nhị phân tùy công cụ. Header sẽ có dạng `Content-Type: multipart/form-data; boundary=...`, trong đó boundary do trình duyệt lựa chọn. Thuộc tính `accept` chỉ **gợi ý loại tệp cho bộ chọn tệp**, không thay thế kiểm tra loại, dung lượng và nội dung tệp phía máy chủ.

Khi gửi `FormData` bằng `fetch`, đừng tự đặt thủ công header `Content-Type: multipart/form-data`, vì trình duyệt cần thêm boundary phù hợp. Ví dụ:

~~~js
const form = document.querySelector("#upload-form");
const data = new FormData(form);

fetch(form.action, {
  method: "POST",
  body: data
  // Để trình duyệt tự đặt Content-Type kèm boundary.
});
~~~

Đoạn mã giả định trang thật có biểu mẫu với id `upload-form`; nó chỉ minh họa cách truyền `FormData`, không bao gồm xử lý xác thực, quyền truy cập hoặc phản hồi.

## 5. Quy trình kiểm tra bằng DevTools

Khi form gửi request theo cách điều hướng thông thường, trang có thể chuyển sang một URL khác ngay sau submit. Vì vậy cần chuẩn bị DevTools trước khi nhấn nút.

**Quy trình với một trình duyệt hiện đại có DevTools (tên tab có thể khác):**

1. Mở trang có form và nhấn **F12** hoặc mở **Inspect/DevTools**.
2. Chọn **Network**. Nếu có, bật **Preserve log** để giữ lịch sử request qua lần chuyển trang; có thể bật **Disable cache** nếu muốn quan sát tải lại trong lúc kiểm thử.
3. Điền bộ dữ liệu thử **không chứa bí mật**, chọn checkbox/radio, nhấn nút submit.
4. Trong danh sách request, tìm request gửi tới URL `action` hoặc endpoint do JavaScript gọi. Lọc theo **Fetch/XHR** nếu trang dùng `fetch`; với form điều hướng thường, request có thể nằm trong nhóm **Doc/Document/All**.
5. Mở request, xem **Headers** để kiểm tra **Request URL**, **Request Method**, **Status Code** và `Content-Type` của **request** (không nhầm với response `Content-Type`).
6. Mở mục **Payload**, **Form Data**, **Query String Parameters**, **Request** hoặc tên tương đương. Ghi lại tên trường, giá trị và những trường **không xuất hiện**.
7. Đối chiếu với trạng thái form ở thời điểm nhấn. Đọc tiếp **Response** và quá trình redirect nếu muốn biết server trả kết quả gì.
8. Thay đổi **một yếu tố** (chẳng hạn chọn checkbox SMS, bỏ `disabled`, thêm `name`) rồi gửi lại trên môi trường thử để xác nhận giả thuyết.

Không phải công cụ nào cũng hiển thị body đã giải mã theo cùng một cách. Một số DevTools có tùy chọn xem **dữ liệu đã diễn giải** hoặc **View source** để xem byte/chuỗi gửi. Với `multipart/form-data`, có thể không hiển thị đầy đủ nội dung file ngay trong bảng Payload. Khi cần đối chiếu chính xác, phải nhớ dạng hiển thị của DevTools có thể được công cụ trình bày lại cho dễ đọc.

**Lưu ý riêng tư:** không chia sẻ ảnh chụp hoặc “Copy as cURL” của request chứa cookie phiên, token, tên người dùng thật, mật khẩu, thông tin sức khỏe hoặc dữ liệu cá nhân. Khi báo lỗi, dùng tài khoản thử, dữ liệu giả và loại bỏ header nhạy cảm.

### Ví dụ bảng chẩn đoán

| Triệu chứng quan sát | Nên kiểm tra trước | Gợi ý xử lý |
| --- | --- | --- |
| Không có request nào sau khi nhấn | Validation HTML, nút có phải submit, JS `preventDefault()`, lỗi Console | Sửa giá trị không hợp lệ hoặc hành vi JS đang ngăn gửi |
| Request có nhưng thiếu `fullName` | Control có `name` không? Có `disabled` không? | Đặt `name="fullName"`; bỏ `disabled` nếu trường cần gửi |
| `session` có giá trị `morning` nhưng người dùng nhìn “Buổi sáng” | `<option value="morning">` | Máy chủ nên dựa vào mã `morning`, không suy từ nhãn |
| `reminder` biến mất khi bỏ chọn | Checkbox unchecked | Hành vi chuẩn; server xử lý giá trị vắng mặt |
| Body có hai cặp `reminder` | Hai checkbox cùng `name` đã chọn | Server đọc danh sách; không ép thành một chuỗi tùy tiện |
| Nút submit không có trong dữ liệu | Nút thiếu `name`, hoặc submit bằng cách khác | Đặt tên, và kiểm tra submitter thực tế |
| Form gửi đến đường dẫn lạ | `action` hoặc `formaction` của nút | Kiểm tra endpoint, đường dẫn tương đối, base URL |
| Form file gửi như chuỗi thông thường | Thiếu `enctype="multipart/form-data"` | Đặt đúng enctype cho biểu mẫu tải file |
| Response 400/422 dù dữ liệu có mặt | Kiểm tra API contract và validation phía server | Phân biệt thiếu trường với sai kiểu/giá trị |

## 6. Kiểm tra nhanh trên DOM trước khi gửi

DevTools **Elements** cho biết cấu trúc và trạng thái hiện tại của form; tab **Console** có thể dùng để đọc dữ liệu dự kiến trước khi tạo request.

~~~js
const form = document.querySelector("#registration");

// Dữ liệu form dự kiến, không tự gửi request.
const data = new FormData(form);

for (const [name, value] of data.entries()) {
  console.log(name, value);
}

console.log("Tất cả kênh nhắc lịch:", data.getAll("reminder"));
~~~

Kết quả trong ví dụ phần 1 sẽ có `reminder=email` nhưng không có `reminder=sms`. `data.getAll("reminder")` trả về **mảng** vì có thể nhiều checkbox cùng tên.

**Phân biệt quan trọng:** `new FormData(form)` tự tạo danh sách từ các controls đủ điều kiện, nhưng **không biết nút submit cụ thể nào đã kích hoạt việc gửi**. Vì thế, nó có thể không chứa `intent=register`, dù request do người dùng nhấn nút đó sẽ chứa cặp này.

Trong trình duyệt hiện đại hỗ trợ overload có tham số submitter, có thể dùng:

~~~js
form.addEventListener("submit", event => {
  const data = new FormData(form, event.submitter);

  // Chỉ ghi dữ liệu giả trên môi trường phát triển.
  console.log([...data.entries()]);
});
~~~

Đoạn mã trên không gọi `preventDefault`, nên request vẫn được gửi nếu form hợp lệ và không có handler khác chặn. Trang có thể điều hướng rất nhanh, khiến Console log biến mất nếu không bật tính năng lưu log. Với trình duyệt không hỗ trợ tham số submitter của `FormData`, hãy đối chiếu trực tiếp trong Network.

**Không dựa duy nhất vào Console:** JavaScript có thể chỉnh giá trị sau lúc bạn đọc `FormData`, hoặc submit qua code với dữ liệu khác. **Request thực trong Network** mới là bằng chứng về những gì browser gửi ở lần thao tác cụ thể. Máy chủ nhận và chấp nhận dữ liệu hay không là một kiểm tra tiếp theo.

## 7. Nút submit, ràng buộc hợp lệ và JavaScript thay đổi request

### Validation của trình duyệt

Nếu input `required` trống hoặc email sai định dạng, trình duyệt có thể **ngăn gửi form**, tập trung vào trường lỗi và hiển thị thông báo. Trong trường hợp này, thường **không có request POST đăng ký**, nên không nên kết luận máy chủ không hoạt động.

~~~html
<form action="/dang-ky" method="post">
  <label for="contact">Email liên hệ</label>
  <input id="contact" name="email" type="email" required>
  <button type="submit">Gửi</button>
</form>
~~~

Dùng Console để xem trạng thái tại thời điểm kiểm tra:

~~~js
const form = document.querySelector("form");
console.log("Form hợp lệ?", form.checkValidity());
console.log("Email:", form.elements.namedItem("email").value);
~~~

`checkValidity()` đánh giá ràng buộc nhưng không tự gửi request. `reportValidity()` có thể hiển thị thông báo lỗi để người dùng sửa. Thuộc tính `novalidate` trên form hoặc `formnovalidate` trên nút submit có thể bỏ qua kiểm tra ràng buộc của trình duyệt; **máy chủ vẫn phải xác thực mọi giá trị**.

### `submit()` và `requestSubmit()` không giống nhau

~~~js
const form = document.querySelector("#registration");

form.requestSubmit(); // Yêu cầu gửi như một lần submit thông thường.
~~~

`requestSubmit()` kích hoạt cơ chế kiểm tra hợp lệ và sự kiện `submit` phù hợp; có thể truyền nút submit để dùng đúng ghi đè của nút đó. Ngược lại, `form.submit()` là phương thức mức thấp **không kích hoạt sự kiện submit và bỏ qua constraint validation**. Do đó, khi kiểm tra hai cách gửi, request có thể khác nhau.

Nút submit có thể ghi đè phương thức và đích:

~~~html
<form action="/luu" method="post">
  <input name="title" value="Ghi chú của An">
  <button type="submit" name="intent" value="save">Lưu</button>
  <button
    type="submit"
    name="intent"
    value="preview"
    formaction="/xem-truoc"
    formmethod="get"
  >
    Xem trước
  </button>
</form>
~~~

Nhấn **Lưu** sẽ gửi tới `/luu` theo POST. Nhấn **Xem trước** sẽ dùng `/xem-truoc` theo GET, và `intent=preview` là giá trị nút được chọn. Khi thấy request “sai endpoint”, kiểm tra **nút nào thực sự được kích hoạt**, không chỉ thẻ `<form>`.

### JavaScript có thể chặn hoặc thay cách gửi

Một ứng dụng có thể dùng:

~~~js
form.addEventListener("submit", async event => {
  event.preventDefault();

  const data = new FormData(form, event.submitter);
  const response = await fetch("/api/dang-ky", {
    method: "POST",
    body: data
  });

  // Ứng dụng thực tế phải xử lý trường hợp lỗi mạng/server.
  console.log("HTTP status:", response.status);
});
~~~

Đây là minh họa luồng gửi qua `fetch`: **không có điều hướng form mặc định** tới `action`; thay vào đó, request là tới `/api/dang-ky`. Vì body là `FormData`, `fetch` sẽ gửi dạng multipart, dù form ban đầu không khai báo `enctype="multipart/form-data"`. Để xác minh, xem **Fetch/XHR** trong Network và header của request thật.

Nếu script chạy lỗi sau `preventDefault()` nhưng trước `fetch()`, sẽ **không có request nào**, mặc dù người dùng đã nhấn nút. Kết hợp kiểm tra **Console** để phát hiện exception và **Network** để xác nhận thao tác gửi đã diễn ra.

## 8. Đối chiếu tên, kiểu dữ liệu và giá trị trên phía máy chủ

Một request chứa `session=morning` không bảo đảm máy chủ xử lý đúng. Server có thể mong đợi `sessionId`, chỉ chấp nhận các mã trong danh sách, hoặc cần token chống CSRF do ứng dụng thiết lập.

Phân biệt ba lớp kiểm tra:

| Lớp | Câu hỏi cần trả lời | Nơi quan sát |
| --- | --- | --- |
| **HTML/DOM** | Form có `name`, `method`, `action` và trạng thái điều khiển đúng không? | Elements, Console, `FormData` |
| **HTTP request thực** | Browser đã gửi URL, method, header và các cặp dữ liệu nào? | Network → Headers/Payload |
| **Phía máy chủ** | Endpoint đã nhận, parse, xác thực và lưu dữ liệu như thế nào? | Response, log và môi trường thử phía server |

Ví dụ, POST có body đúng nhưng server trả `422 Unprocessable Content` vì `session` chỉ chấp nhận `morning`/`afternoon`, hoặc yêu cầu `participantId`. Khi đó lỗi không nhất thiết nằm ở HTML. Cần đối chiếu **contract của endpoint** và thông báo trả về. Không tự thêm giá trị ẩn tùy ý nếu API có yêu cầu bảo mật hay định danh chưa được xác minh.

Dù browser áp dụng `required`, `pattern`, `min`, `max`, máy chủ **vẫn phải xác thực độc lập**, vì request có thể được tạo ngoài trình duyệt hoặc bị thay đổi. Trường `type="hidden"`, `readonly` hay `disabled` không phải cơ chế phân quyền. Trước khi ghi dữ liệu, máy chủ cần xác định quyền truy cập, kiểu dữ liệu, giá trị cho phép và các điều kiện nghiệp vụ.

**Tránh ghi dữ liệu nhạy cảm vào log khi gỡ lỗi.** Chỉ giữ metadata cần thiết như tên trường, độ dài, loại dữ liệu và mã lỗi; khi cần ví dụ, sử dụng giá trị giả.

## 9. Những tình huống thường gây hiểu nhầm

### Trường bị `disabled` nhưng cần gửi

~~~html
<label for="account">Mã đăng ký</label>
<input
  id="account"
  name="accountCode"
  type="text"
  value="AB-104"
  disabled
>
~~~

Trình duyệt không gửi `accountCode` vì input bị vô hiệu hóa. Nếu trường chỉ cần không cho sửa trực tiếp mà vẫn gửi, có thể dùng `readonly` **với loại input hỗ trợ**, đồng thời nhớ rằng máy chủ không được tin giá trị chỉ vì nó readonly. Nếu đây là một mã gắn với quyền tài khoản, máy chủ nên xác định lại từ phiên/nguồn tin cậy thay vì phụ thuộc vào trường người dùng gửi.

### Checkbox bỏ chọn và giá trị mặc định

~~~html
<label>
  <input type="checkbox" name="agree" value="yes">
  Đồng ý nhận thông báo
</label>
~~~

Nếu không chọn, `agree` vắng mặt. Nếu chọn, có `agree=yes`. Nếu không khai báo `value`, checkbox đã chọn thường gửi `agree=on`. Server phải xử lý hai trạng thái đúng, không coi thiếu trường là lỗi kết nối.

### Nhiều lựa chọn cùng tên

~~~html
<select name="topic" multiple size="3">
  <option value="html" selected>HTML</option>
  <option value="css" selected>CSS</option>
  <option value="js">JavaScript</option>
</select>
~~~

Dữ liệu có thể là `topic=html&topic=css` nếu dùng urlencoded. Một số framework có quy ước `topic[]` cho mảng, nhưng **HTML không tự thêm dấu ngoặc vuông**; cần làm theo contract của server.

### Giá trị trong request khác nhãn đang thấy

~~~html
<option value="B">Buổi chiều</option>
~~~

Nếu chọn mục này, request gửi `B`, không phải `Buổi chiều`. Kiểm tra `option.value` và `selectedOptions`, tránh dùng đoạn chữ hiển thị làm mã xử lý nghiệp vụ khi `value` đã được quy định.

### Không nhấn nút nhưng form vẫn gửi

Người dùng có thể nhấn Enter trong ô văn bản hoặc mã JavaScript gọi `requestSubmit()`. Submitter thực tế có thể tùy thuộc cấu trúc form và cách gửi; dữ liệu của nút submit không phải lúc nào cũng có. Nếu server dùng tham số `intent` để phân biệt hành động, hãy thiết kế và kiểm thử cả nhấp nút lẫn Enter.

## 10. Bài thực hành: phát hiện vì sao request thiếu dữ liệu

Giả sử bạn đang làm trang đăng ký buổi học HTML. Mã nguồn ban đầu:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Đăng ký buổi học</title>
</head>
<body>
  <main>
    <h1>Đăng ký buổi học HTML</h1>

    <form action="/dang-ky" method="post">
      <label for="student">Họ tên</label>
      <input id="student" type="text" value="Lê An">

      <label for="session">Ca học</label>
      <select id="session" name="session">
        <option value="am">Buổi sáng</option>
        <option value="pm" selected>Buổi chiều</option>
      </select>

      <label>
        <input type="checkbox" name="reminder" value="email">
        Nhắc lịch qua email
      </label>

      <label for="student-code">Mã người học</label>
      <input
        id="student-code"
        name="studentCode"
        value="S-102"
        disabled
      >

      <button type="submit" name="intent" value="register">
        Gửi đăng ký
      </button>
    </form>
  </main>
</body>
</html>
~~~

Trong tình huống này, giả sử người dùng giữ nguyên giá trị, **không đánh dấu** checkbox rồi nhấn nút gửi. Máy chủ trông đợi tên người học, ca học, kênh nhắc lịch và mã người học, nhưng dữ liệu request bị thiếu một số mục.

**Nhiệm vụ:**

1. Dự đoán các cặp tên–giá trị thực sự được gửi trước khi mở DevTools. Nêu cụ thể vì sao `student`, `reminder` và `studentCode` có hoặc không có trong request.
2. Mở tab Network, bật Preserve log, gửi form trên **môi trường thực hành có endpoint `/dang-ky` hoạt động**. Ghi method, URL, Content-Type và các mục trong Form Data. Nếu chưa có endpoint, hãy dùng `FormData(form)` trong Console để kiểm tra tập trường và trình bày đó là **dữ liệu dự kiến**, chưa phải request đã gửi.
3. Sửa HTML để họ tên được gửi dưới khóa `fullName`. Giải thích nếu cần gửi mã người học, bạn sẽ chọn giải pháp nào và cần kiểm tra gì ở phía server.
4. Chọn checkbox rồi gửi lại. So sánh sự khác biệt của body và xác định vì sao `reminder=email` xuất hiện.
5. Thử thay `method="post"` bằng `method="get"` trên môi trường thử. Quan sát dữ liệu chuyển từ body sang URL query; giải thích tại sao không nên dùng GET cho thao tác làm thay đổi trạng thái đăng ký.
6. Thêm một `<textarea name="note">` và điền `HTML & CSS`; so sánh biểu diễn đã giải mã của DevTools với chuỗi urlencoded.

### Gợi ý tự đối chiếu

**Trước khi sửa**, dữ liệu dự kiến khi nhấn nút “Gửi đăng ký” là:

~~~text
session=pm
intent=register
~~~

Không có `student` do input họ tên thiếu `name`; không có `reminder` vì checkbox chưa chọn; không có `studentCode` vì input bị `disabled`. Lưu ý `new FormData(form)` trong Console có thể chỉ cho thấy `session=pm` vì không nhận submitter; request thật khi nhấn nút sẽ có thêm `intent=register`.

Sau khi sửa họ tên:

~~~html
<input
  id="student"
  name="fullName"
  type="text"
  value="Lê An"
>
~~~

và đánh dấu nhắc email, các cặp mới có thể gồm `fullName=Lê An`, `session=pm`, `reminder=email`, `intent=register`. Nếu server cần mã người học, `readonly` có thể giữ trường này trong dữ liệu form khi loại input phù hợp, nhưng máy chủ vẫn phải xác thực quyền và nguồn của `studentCode`; tốt hơn là lấy mã tin cậy từ phiên/nguồn quản lý khi cần.

Với ghi chú `HTML & CSS`, chuỗi URL-encoded thường là `note=HTML+%26+CSS`. Trình duyệt và DevTools có thể trình bày bản đã giải mã thành “HTML & CSS” để dễ đọc.

**Kết quả kiểm tra đạt yêu cầu** khi bạn chỉ ra được cặp dữ liệu nào có mặt/vắng mặt dựa trên cấu trúc DOM, xác nhận được URL, method và payload bằng Network khi có endpoint, rồi chỉ sửa đúng nguyên nhân thay vì đổi toàn bộ form theo phỏng đoán.

## 11. Checklist kiểm tra một form trước khi bàn giao

- [ ] Mỗi điều khiển cần gửi có `name` chính xác theo hợp đồng API, kèm `<label>` rõ ràng.
- [ ] Kiểm tra `disabled`, `readonly`, `checked`, `selected` và các control được thêm/bớt bằng JavaScript.
- [ ] Xác minh `action`, `method`, `enctype` và ghi đè trên nút submit.
- [ ] Thử cả dữ liệu đầy đủ, trường tùy chọn bỏ trống, checkbox bỏ chọn, nhiều lựa chọn và giá trị có tiếng Việt/ký tự đặc biệt.
- [ ] Kiểm tra trường hợp validation ngăn gửi và trường hợp JS dùng `preventDefault`/ `fetch`.
- [ ] Dùng Network để ghi nhận **request thực**, không chỉ quan sát giao diện hoặc HTML nguồn.
- [ ] Phân biệt dữ liệu dự kiến của `FormData` với payload thật, và payload thật với dữ liệu server chấp nhận.
- [ ] Ghi nhận response, lỗi validation phía server và việc điều hướng/redirect khi cần.
- [ ] Không ghi hoặc chia sẻ cookie, token, mật khẩu hay dữ liệu cá nhân trong ảnh chụp/log.
- [ ] Kiểm tra form bằng bàn phím, nhãn trường, thông báo lỗi dễ hiểu và trường hợp JavaScript/tài nguyên tải thất bại.

## Ghi nhớ

**Dữ liệu biểu mẫu thực tế không được quyết định bởi giao diện trông như thế nào, mà bởi các điều khiển đủ điều kiện gửi ở thời điểm submit, phương thức, kiểu mã hóa và mã JavaScript can thiệp.** Hãy dùng HTML/DOM để tìm nguyên nhân, `FormData` để dự đoán tập tên–giá trị và **Network để xác nhận request thật**. Sau đó đối chiếu phản hồi và quy tắc xử lý của server. Quy trình này giúp biểu mẫu HTML vừa có ngữ nghĩa, dễ tiếp cận, vừa đáng tin cậy khi ứng dụng phải xử lý dữ liệu không đầy đủ, đường truyền chậm hoặc lỗi mạng.
