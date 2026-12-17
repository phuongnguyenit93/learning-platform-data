# So sánh `requestSubmit()` và `submit()` về xác thực dữ liệu và sự kiện `submit`

> **Chương:** Xác thực và gửi biểu mẫu  
> **Trọng tâm:** Phân biệt hai phương thức JavaScript của `HTMLFormElement` khi yêu cầu gửi biểu mẫu. Hiểu điều gì xảy ra với **kiểm tra ràng buộc HTML**, sự kiện `submit`, nút gửi được chọn (*submitter*) và dữ liệu cuối cùng chuyển tới máy chủ. Thiết kế biểu mẫu vẫn dùng được khi JavaScript chưa tải hoặc gặp lỗi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa `form.requestSubmit()` và `form.submit()` bằng bảng và ví dụ thực tế.
2. Dự đoán khi nào `required`, `type="email"`, `pattern` hoặc `min`/`max` được trình duyệt kiểm tra trước khi gửi.
3. Phân biệt sự kiện `invalid` trên điều khiển, sự kiện `submit` trên biểu mẫu và sự kiện `formdata` khi tạo danh sách dữ liệu.
4. Dùng `requestSubmit(submitter)` để tôn trọng nút gửi cụ thể, bao gồm `name`/`value` và các thuộc tính ghi đè `formaction`, `formmethod`, `formenctype`, `formtarget`, `formnovalidate`.
5. Giải thích vì sao `submit()` bỏ qua kiểm tra ràng buộc và không phát sự kiện `submit` thông thường, nhưng vẫn có thể gửi yêu cầu mạng.
6. Nhận biết các lỗi triển khai: `name="submit"` che mất API, gọi `requestSubmit()` lặp trong handler, dựa vào `click` handler không phù hợp hoặc dùng `preventDefault()` rồi không thực sự gửi dữ liệu.
7. Viết JavaScript tăng cường dần (*progressive enhancement*) trên một biểu mẫu HTML có nhãn, hướng dẫn và đường gửi máy chủ sẵn có.
8. Kiểm thử hành vi bằng trình duyệt, DevTools và ma trận tình huống; giữ trách nhiệm xác minh dữ liệu ở máy chủ.

## 1. Bài toán: cùng là “gửi biểu mẫu” nhưng không cùng một hành vi

Một nền tảng học HTML có biểu mẫu đăng ký buổi thực hành. Người học cần nhập mã học viên và email:

~~~html
<form id="dang-ky" action="/dang-ky-thuc-hanh" method="post">
  <label for="ma-hv">Mã học viên</label>
  <input
    id="ma-hv"
    name="maHocVien"
    type="text"
    pattern="[A-Z]{2}-[0-9]{4}"
    required>

  <label for="email-hv">Email</label>
  <input
    id="email-hv"
    name="email"
    type="email"
    required>

  <button type="submit">Đăng ký</button>
</form>
~~~

Nếu nhấn nút “Đăng ký” với ô email trống, trình duyệt thường chặn quá trình gửi thông thường và yêu cầu nhập giá trị. Nhưng người lập trình đôi khi muốn tự kích hoạt gửi bằng JavaScript, ví dụ sau khi người dùng xác nhận lựa chọn hoặc hoàn thành một bước tương tác:

~~~js
const form = document.getElementById("dang-ky");

form.requestSubmit();
// Khác với:
form.submit();
~~~

**Hai lời gọi không tương đương.** Chúng có thể cùng dẫn tới một yêu cầu HTTP trong điều kiện nhất định, nhưng quá trình **kiểm tra dữ liệu, phát sự kiện và xác định nút gửi** khác nhau đáng kể.

### 1.1. Tóm tắt cần nhớ ngay

| Hành vi | `form.requestSubmit()` | `form.submit()` |
| --- | --- | --- |
| Dùng cơ chế gửi biểu mẫu HTML thông thường | **Có** | Gửi trực tiếp theo nhánh API cũ |
| Thực hiện kiểm tra ràng buộc trước khi gửi khi áp dụng | **Có** | **Không** |
| Phát sự kiện `invalid` cho các điều khiển không hợp lệ trong quá trình kiểm tra | **Có thể** | **Không do bước kiểm tra bị bỏ qua** |
| Phát sự kiện `submit` trên `<form>` nếu vượt qua kiểm tra | **Có** | **Không** |
| `event.preventDefault()` trong handler `submit` có thể hủy gửi mặc định | **Có** | **Không**, vì handler `submit` không được gọi |
| Có thể truyền một nút submit cụ thể | **Có: `requestSubmit(button)`** | **Không nhận tham số submitter** |
| Tôn trọng `formaction`/`formmethod` trên nút gửi đã chọn | **Có**, nếu truyền nút phù hợp | Không có nút được chọn theo API |
| Có thể gửi dữ liệu không hợp lệ nếu gọi từ JavaScript | Chỉ khi kiểm tra được bỏ qua hoặc dữ liệu hợp lệ | **Có**, vì bỏ qua kiểm tra ràng buộc |
| Có thể tạo request HTTP nếu máy chủ/đường dẫn cho phép | Có | Có |

**Không nên diễn giải:** “`submit()` không phát sự kiện `submit` nên không gửi dữ liệu.” Cách hiểu đó là **sai**. Nó có thể vẫn gửi biểu mẫu, chỉ là **bỏ qua các bước kiểm tra và sự kiện mà ứng dụng thường dựa vào**.

## 2. Hai API là phương thức của `HTMLFormElement`

Trong DOM, phần tử `<form>` tương ứng với đối tượng `HTMLFormElement`. Đối tượng này có các phương thức:

~~~js
const form = document.querySelector("form");

form.requestSubmit();
form.submit();
~~~

Không cần khai báo thư viện ngoài để sử dụng chúng trên trình duyệt hỗ trợ.

### 2.1. `requestSubmit()` gần với hành vi nhấn nút gửi

Khi gọi `requestSubmit()`, trình duyệt thực hiện luồng gửi theo cơ chế chuẩn: xác định biểu mẫu, áp dụng kiểm tra ràng buộc khi cần, phát sự kiện `submit` nếu qua kiểm tra, cho handler có cơ hội hủy mặc định, rồi tiếp tục tạo/gửi dữ liệu nếu không bị hủy.

Ví dụ:

~~~js
const form = document.getElementById("dang-ky");
form.requestSubmit();
~~~

Nếu mã học viên rỗng và ô có `required`, việc gửi bình thường có thể bị chặn trước sự kiện `submit`.

**Chú ý:** `requestSubmit()` không yêu cầu bắt buộc có một nút gửi trong DOM để được gọi. Tuy nhiên, nếu ứng dụng cần biết **nút nào** đã được chọn hoặc cần áp dụng thuộc tính ghi đè của nút, hãy truyền đúng nút đó làm đối số.

### 2.2. `submit()` là nhánh gửi trực tiếp không qua kiểm tra/submit event

Ví dụ:

~~~js
const form = document.getElementById("dang-ky");
form.submit();
~~~

Lời gọi `submit()` **bỏ qua kiểm tra ràng buộc** HTML và **không phát** sự kiện `submit` như việc nhấn nút gửi.

Điều này có thể gây hậu quả:

- Dữ liệu bắt buộc đang rỗng vẫn được chuyển cho máy chủ.
- Listener `form.addEventListener("submit", ...)` không chạy.
- Một bước bổ sung như hiển thị xác nhận, ghi log, thay đổi dữ liệu hoặc hủy hành vi trong submit handler không diễn ra.
- Không có nút submit cụ thể để áp dụng các thuộc tính ghi đè và cặp tên–giá trị của nút.

**Khuyến nghị cho tương tác thông thường:** nếu muốn kích hoạt gửi như người dùng nhấn nút, hãy dùng `requestSubmit()` hoặc kích hoạt nút gửi phù hợp. Chỉ dùng `submit()` khi bạn **có chủ đích** cần gửi trực tiếp, hiểu rõ vì sao không dùng các bước kiểm tra và xử lý sự kiện, và vẫn bảo đảm kiểm tra trên máy chủ.

## 3. Một vòng đời gửi biểu mẫu tiêu chuẩn

Trước khi so sánh sâu, cần phân biệt các bước của một lần gửi thông thường.

~~~text
Người dùng kích hoạt nút submit
hoặc mã gọi form.requestSubmit(...)
                 |
                 v
     Xác định form và submitter
                 |
                 v
  Kiểm tra ràng buộc HTML khi áp dụng
                 |
       +---------+---------+
       |                   |
   Không hợp lệ          Hợp lệ
       |                   |
       v                   v
  Phát invalid        Phát submit trên form
  trên điều khiển          |
       |             +-----+-----+
       v             |           |
   Không gửi      preventDefault  Không bị hủy
    bình thường      |           |
                     v           v
                 Không gửi    Tạo dữ liệu biểu mẫu,
                             áp dụng cấu hình gửi
                                 |
                                 v
                           Gửi/điều hướng hoặc
                           xử lý theo method="dialog"
~~~

Đây là **sơ đồ tư duy cho các trường hợp phổ biến**, không thay thế toàn bộ thuật toán trong HTML Living Standard. Việc gửi cũng có thể bị ảnh hưởng bởi những trạng thái như `novalidate`, `formnovalidate`, trình duyệt đang điều hướng, chính sách bảo mật hoặc JavaScript.

### 3.1. Những thành phần tham gia

| Thành phần | Khi nào có vai trò |
| --- | --- |
| `required`, `type`, `pattern`, `min`/`max`, `step` | Kiểm tra đầu vào ở phía trình duyệt. |
| `validity`, `checkValidity()`, `reportValidity()` | Quan sát hoặc yêu cầu hiển thị phản hồi về ràng buộc. |
| Sự kiện `invalid` | Gắn với điều khiển không hợp lệ trong quá trình kiểm tra. |
| Sự kiện `submit` | Phát trên form nếu luồng gửi thông thường vượt qua kiểm tra áp dụng. |
| `SubmitEvent.submitter` | Cho biết điều khiển nào đóng vai trò nút gửi khi có. |
| `preventDefault()` | Cho phép hủy hành vi gửi mặc định khi sự kiện `submit` có thể hủy. |
| `FormData` và sự kiện `formdata` | Liên quan đến việc tạo danh sách các cặp dữ liệu biểu mẫu. |
| `action`, `method`, `enctype` | Quyết định URL và cách truyền dữ liệu sau khi quá trình gửi tiếp tục. |

**Phân biệt:** `invalid` và `submit` không phải cùng một sự kiện. `invalid` phát ở **điều khiển không hợp lệ**; `submit` phát ở **biểu mẫu** sau khi kiểm tra ràng buộc áp dụng đã cho phép tiếp tục.

## 4. Trường hợp A: dữ liệu không hợp lệ

Xét biểu mẫu:

~~~html
<form id="form-a" action="/dang-ky" method="post">
  <label for="email-a">Email (bắt buộc)</label>
  <input id="email-a" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
~~~

Giả sử ô `email` đang **rỗng**.

### 4.1. Gọi `requestSubmit()`

~~~js
const form = document.getElementById("form-a");
form.requestSubmit();
~~~

Khi kiểm tra ràng buộc được áp dụng:

1. Trình duyệt thấy điều khiển `required` không có giá trị.
2. Điều khiển có thể phát sự kiện `invalid`.
3. Trình duyệt có thể báo người dùng cần nhập email và đưa focus tới trường.
4. **Không có sự kiện `submit` thông thường** trong lần gửi không hợp lệ đó.
5. Yêu cầu HTTP không được tạo từ lần gửi thông thường đã bị chặn.

### 4.2. Gọi `submit()`

~~~js
const form = document.getElementById("form-a");
form.submit();
~~~

Khác biệt:

1. Trình duyệt **không chạy kiểm tra ràng buộc trước gửi** do lời gọi này.
2. Không có bước phát `invalid` do quá trình kiểm tra bị bỏ qua.
3. Không phát sự kiện `submit`.
4. Trình duyệt vẫn có thể thực hiện gửi biểu mẫu và chuyển tới URL `/dang-ky`.
5. Máy chủ có thể nhận `email=` nếu trường có `name` nhưng rỗng, và **phải tự từ chối hoặc xử lý theo nghiệp vụ**.

**Lưu ý:** một sự kiện `invalid` có thể được phát bởi thao tác kiểm tra khác do JavaScript gọi trước đó, nhưng bản thân `form.submit()` không tạo ra bước kiểm tra và sự kiện `submit` theo luồng thông thường.

### 4.3. Bảng dự đoán

| Thao tác với `email=""` và `required` | Kiểm tra trước gửi? | `invalid` | `submit` | Yêu cầu gửi thông thường |
| --- | --- | --- | --- | --- |
| Nhấn nút submit | Có | Có thể phát | Không | Bị chặn |
| `form.requestSubmit()` | Có | Có thể phát | Không | Bị chặn |
| `form.submit()` | Không | Không do lần gọi này | Không | Có thể tiếp tục |

“Có thể tiếp tục” không phải cam kết máy chủ sẽ xử lý thành công; URL có thể sai, mạng có thể lỗi hoặc máy chủ có thể từ chối.

## 5. Trường hợp B: dữ liệu hợp lệ

Vẫn biểu mẫu ở trên, nhưng ô `email` có giá trị `hocvien@example.org`.

### 5.1. `requestSubmit()` cho phép listener `submit` chạy

~~~js
const form = document.getElementById("form-a");

form.addEventListener("submit", (event) => {
  console.log("Sự kiện submit đã phát");
  // Chưa gọi preventDefault(): để trình duyệt gửi bình thường.
});

form.requestSubmit();
~~~

Khi dữ liệu hợp lệ và không có xử lý nào hủy, listener có thể nhận sự kiện `submit`, sau đó trình duyệt tiếp tục gửi. Đây là điểm tích hợp tự nhiên cho xác nhận, thông báo hoặc logic tăng cường.

### 5.2. `submit()` không chạy listener đó

~~~js
const form = document.getElementById("form-a");

form.addEventListener("submit", () => {
  console.log("Dòng này không chạy do form.submit()");
});

form.submit();
~~~

Biểu mẫu vẫn có thể điều hướng/gửi request, nhưng **không có log từ listener `submit`** của lời gọi trực tiếp này.

### 5.3. Nếu listener gọi `preventDefault()` thì sao?

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault();
  console.log("Đã hủy hành vi gửi mặc định để hiển thị demo");
});

form.requestSubmit();
~~~

Với `requestSubmit()`, listener chạy và `preventDefault()` có thể hủy việc gửi mặc định. Với `submit()`, listener này **không được gọi** nên không thể hủy lần gửi đó bằng chính handler trên.

**Sai lầm thường gặp:** viết handler để kiểm tra bước cuối hoặc thông báo dữ liệu nhưng lại gửi bằng `form.submit()` ở chỗ khác. Handler bị bỏ qua khiến luồng ứng dụng không đồng nhất.

## 6. Sự kiện `invalid` khác `submit` như thế nào?

Một ví dụ có nhiều trường:

~~~html
<form id="form-event" action="/kiem-tra" method="post">
  <label for="ma-event">Mã học viên</label>
  <input
    id="ma-event"
    name="maHocVien"
    type="text"
    pattern="[A-Z]{2}-[0-9]{4}"
    required>

  <label for="email-event">Email</label>
  <input
    id="email-event"
    name="email"
    type="email"
    required>

  <button type="submit">Gửi thông tin</button>
</form>
~~~

Đăng ký theo dõi:

~~~js
const form = document.getElementById("form-event");

// invalid không nổi bọt (does not bubble) như nhiều sự kiện khác.
// Dùng giai đoạn capture để nghe các điều khiển bên trong form.
form.addEventListener("invalid", (event) => {
  console.log("Không hợp lệ:", event.target.name);
}, true);

form.addEventListener("submit", (event) => {
  console.log("Đã đến bước submit");
  event.preventDefault(); // Chỉ phục vụ demo, không gửi mạng.
});
~~~

### 6.1. Thử hai trường trống

Khi người dùng nhấn nút hoặc gọi `requestSubmit()`, các điều khiển có thể phát `invalid` trong quá trình kiểm tra. Listener `submit` **không** chạy vì chưa vượt qua ràng buộc.

### 6.2. Thử hai trường hợp lệ

Khi mã là `HT-2048` và email là `hocvien@example.org`, biểu mẫu có thể vượt qua kiểm tra và phát `submit`. Listener demo gọi `preventDefault()` nên **không** tạo yêu cầu gửi mặc định.

### 6.3. Thử `form.submit()`

Nếu gọi `form.submit()` thay cho `requestSubmit()`, cả listener `invalid` do kiểm tra trước gửi lẫn listener `submit` đều **không được kích hoạt bởi lần gọi này**. Dù vậy, dữ liệu vẫn có thể được gửi trực tiếp. Chỉ thử trên một endpoint phát triển an toàn, không thực hiện thao tác ghi dữ liệu thật.

**Điểm kỹ thuật:** `invalid` **không bubble** theo cách sự kiện `submit` có thể bubble. Nếu muốn lắng nghe tại biểu mẫu, dùng capture như ví dụ hoặc đăng ký trực tiếp trên từng điều khiển.

## 7. Submitter: vì sao `requestSubmit(button)` quan trọng?

Một biểu mẫu có thể có nhiều nút submit để đại diện các nghiệp vụ khác nhau, ví dụ **lưu nháp** và **công bố**. Nút đã kích hoạt gửi gọi là *submitter*.

~~~html
<form id="bai-viet" action="/cong-bo" method="post">
  <label for="tieu-de">Tiêu đề bài viết</label>
  <input id="tieu-de" name="tieuDe" type="text" required>

  <label for="noi-dung">Nội dung</label>
  <textarea id="noi-dung" name="noiDung" required></textarea>

  <button
    id="luu-nhap"
    type="submit"
    name="hanhDong"
    value="luu-nhap"
    formaction="/luu-nhap"
    formnovalidate>
    Lưu nháp
  </button>

  <button
    id="cong-bo"
    type="submit"
    name="hanhDong"
    value="cong-bo">
    Công bố
  </button>
</form>
~~~

Nút lưu nháp ghi đè URL `action` thành `/luu-nhap` và có `formnovalidate` cho phép lưu dữ liệu chưa hoàn chỉnh. Nút công bố dùng `/cong-bo` và phải vượt qua kiểm tra ràng buộc bình thường.

### 7.1. Chọn nút bằng `requestSubmit(submitter)`

~~~js
const form = document.getElementById("bai-viet");
const nutLuu = document.getElementById("luu-nhap");
const nutCongBo = document.getElementById("cong-bo");

form.requestSubmit(nutLuu);    // Hành vi gửi như chọn Lưu nháp.
// Hoặc:
// form.requestSubmit(nutCongBo); // Hành vi gửi như chọn Công bố.
~~~

Khi truyền nút:

- Trình duyệt biết **submitter nào** được dùng.
- Các ghi đè như `formaction`, `formmethod`, `formenctype`, `formtarget`, `formnovalidate` của nút đó được xét.
- Giá trị `name`/`value` của nút gửi được chọn có thể được đưa vào tập dữ liệu biểu mẫu theo quy tắc điều khiển thành công.
- `SubmitEvent.submitter` trong listener `submit` có thể trỏ tới chính nút đó.

Ví dụ đăng ký event:

~~~js
form.addEventListener("submit", (event) => {
  console.log("Nút gửi:", event.submitter?.id ?? "(không xác định)");
  // Không preventDefault nếu muốn máy chủ tiếp nhận theo mặc định.
});
~~~

Nếu gọi:

~~~js
form.requestSubmit(nutLuu);
~~~

thì sự kiện `submit` có thể xảy ra ngay cả khi tiêu đề trống, **vì `formnovalidate` có chủ đích bỏ qua kiểm tra ràng buộc trong lần gửi từ nút này**. Đó là hành vi được HTML thiết kế, **không phải lỗi của `requestSubmit()`**.

### 7.2. `requestSubmit()` không truyền nút khác `requestSubmit(button)`

~~~js
form.requestSubmit();
form.requestSubmit(nutCongBo);
~~~

Hai lời gọi **không nên được xem là tương đương** trong biểu mẫu nhiều nút. Khi không truyền đối số, bạn **không chỉ định** nút có `name`/`value` và các thuộc tính ghi đè đặc biệt để áp dụng.

Nếu ứng dụng cần ý nghĩa nghiệp vụ “Lưu nháp” hay “Công bố”, hãy **truyền đúng submitter** và để máy chủ kiểm tra nghiệp vụ dựa trên endpoint/dữ liệu nhận. Không tự suy đoán rằng `requestSubmit()` sẽ chọn nút đầu tiên trong DOM.

### 7.3. So sánh với `submit()`

~~~js
form.submit();
~~~

Lời gọi này **không nhận đối số nút gửi**, không áp dụng `formaction="/luu-nhap"` từ nút lưu nháp và không tạo sự kiện `submit` để ứng dụng đọc `event.submitter`.

Đối với biểu mẫu trên, việc gọi trực tiếp thường gửi theo cấu hình của `<form>`: `action="/cong-bo" method="post"`, **dù các trường đang rỗng**. Đó là một lỗi nghiêm trọng nếu người viết tưởng rằng “lưu nháp” đã xảy ra.

### 7.4. Các thuộc tính ghi đè trên submitter

| Thuộc tính trên nút submit | Ghi đè của biểu mẫu | Ví dụ sử dụng |
| --- | --- | --- |
| `formaction` | `action` | Lưu nháp tới URL khác với công bố |
| `formmethod` | `method` | Một nút GET xem trước trong ngữ cảnh phù hợp |
| `formenctype` | `enctype` | Thay kiểu mã hóa khi endpoint yêu cầu |
| `formtarget` | `target` | Mở phản hồi trong ngữ cảnh duyệt khác khi thực sự cần |
| `formnovalidate` | Trạng thái kiểm tra trước gửi | Lưu nháp chưa đủ trường bắt buộc |

Các thuộc tính ghi đè có ý nghĩa khi nút phù hợp thực sự làm **submitter**. Đừng kỳ vọng `submit()` tự chọn một nút có đủ các thiết lập này.

### 7.5. Nút đặt ngoài `<form>` vẫn có thể là submitter

~~~html
<form id="form-lien-he" action="/lien-he" method="post">
  <label for="noi-dung-lh">Nội dung</label>
  <textarea id="noi-dung-lh" name="noiDung" required></textarea>
</form>

<button
  id="gui-lien-he"
  type="submit"
  form="form-lien-he">
  Gửi liên hệ
</button>
~~~

Nút được liên kết với biểu mẫu nhờ `form="form-lien-he"`. Khi gọi `form.requestSubmit(nutGuiLienHe)`, nút có thể làm submitter mặc dù không nằm bên trong phần tử form trong DOM. Điều quan trọng là **nó thuộc biểu mẫu theo quy tắc form owner của HTML**.

## 8. Những lỗi khi đối số `submitter` không hợp lệ

`requestSubmit(submitter)` không nhận một phần tử bất kỳ.

~~~html
<form id="form-1" action="/xu-ly" method="post">
  <input id="ten" name="hoTen" required>
  <button id="nut-gui" type="submit">Gửi</button>
  <button id="nut-thuong" type="button">Xem trợ giúp</button>
</form>
~~~

~~~js
const form = document.getElementById("form-1");
const nutGui = document.getElementById("nut-gui");
const nutThuong = document.getElementById("nut-thuong");

form.requestSubmit(nutGui);   // Hợp lệ: nút submit thuộc form.

// Những lời gọi sau sẽ ném lỗi:
// form.requestSubmit(nutThuong); // TypeError.
// form.requestSubmit(document.getElementById("ten")); // TypeError.
~~~

Quy tắc:

1. Đối số phải là **điều khiển có thể làm nút submit**, như `<button type="submit">` hoặc `<input type="submit">`; `<input type="image">` cũng có ngữ nghĩa submit.
2. Nó phải **thuộc về** biểu mẫu đang được gọi, kể cả thông qua thuộc tính `form`.
3. Nếu truyền một phần tử không phải nút submit, API có thể ném **`TypeError`**.
4. Nếu là nút submit nhưng thuộc một biểu mẫu khác, API ném **`NotFoundError`** (một loại `DOMException`).

Đừng giải quyết lỗi bằng cách đổi mọi nút phụ thành `type="submit"`; nút chỉ dùng mở hướng dẫn hoặc đổi tab giao diện nên giữ `type="button"` khi thích hợp.

## 9. `checkValidity()` và `reportValidity()` không phải thao tác gửi

Khi cần **kiểm tra trước** mà chưa muốn gửi, `HTMLFormElement` có:

~~~js
const form = document.getElementById("form-1");

const hopLe = form.checkValidity();
console.log(hopLe);

// Khi phù hợp với luồng UI, có thể yêu cầu trình duyệt
// hiển thị lỗi và đưa chú ý tới điều khiển không hợp lệ.
// form.reportValidity();
~~~

| API | Chức năng | Có gửi biểu mẫu? |
| --- | --- | --- |
| `form.checkValidity()` | Kiểm tra ràng buộc, trả về boolean; có thể phát `invalid` | **Không** |
| `form.reportValidity()` | Kiểm tra và yêu cầu trình duyệt hiển thị phản hồi nếu không hợp lệ | **Không** |
| `form.requestSubmit()` | Yêu cầu gửi theo luồng chuẩn, gồm kiểm tra khi áp dụng | **Có thể**, nếu hợp lệ/được bỏ qua và không bị hủy |
| `form.submit()` | Gửi trực tiếp theo API cũ | **Có thể**, không chạy kiểm tra trước gửi hoặc sự kiện `submit` |

Điều này quan trọng khi thiết kế một bước “Tiếp theo” trong biểu mẫu nhiều bước: nút chuyển bước có thể gọi `checkValidity()` hoặc `reportValidity()` cho những điều khiển liên quan, nhưng **không nên tự gửi HTTP** nếu người dùng chưa hoàn tất toàn bộ quy trình.

### 9.1. `novalidate` và `formnovalidate` là ngoại lệ có chủ đích

Trong HTML:

~~~html
<form action="/nhap" method="post" novalidate>
  <input name="tieuDe" required>
  <button type="submit">Lưu dữ liệu</button>
</form>
~~~

`novalidate` làm bỏ qua kiểm tra ràng buộc tự động trong quá trình gửi. `requestSubmit()` **vẫn có thể phát sự kiện `submit`** và tiếp tục gửi dữ liệu không đầy đủ, vì chính biểu mẫu đã yêu cầu bỏ qua kiểm tra trước gửi.

Tương tự, nút có `formnovalidate` có thể bỏ qua ràng buộc cho **lần gửi từ nút đó**, trong khi nút khác vẫn phải kiểm tra.

Đừng ghi quy tắc sai rằng “`requestSubmit()` luôn luôn kiểm tra tất cả các trường và không bao giờ gửi nếu rỗng”. Quy tắc chính xác là: **nó đi theo thuật toán gửi HTML, trong đó kiểm tra có thể bị bỏ qua bởi cấu hình hợp lệ như `novalidate` hoặc `formnovalidate`**.

### 9.2. Kiểm tra ràng buộc không thay thế kiểm tra nghiệp vụ

Ngay cả khi `requestSubmit()` kiểm tra thành công, máy chủ vẫn phải xác minh:

- Mã học viên có thật không?
- Địa chỉ email được phép sử dụng cho nghiệp vụ không?
- Người dùng có quyền đăng ký khóa học hay không?
- Buổi học có còn chỗ và thời hạn đăng ký chưa kết thúc không?
- Yêu cầu có hợp lệ về bảo mật, CSRF, giới hạn tốc độ hoặc dữ liệu trùng lặp không?

Một lần gửi có dữ liệu **hợp lệ theo HTML** không chứng minh dữ liệu đã được máy chủ **chấp nhận hoặc lưu**.

## 10. `SubmitEvent.submitter`, dữ liệu của nút và `FormData`

Khi có nhiều nút submit, biết nút nào được kích hoạt là thiết yếu để hiểu yêu cầu.

### 10.1. Đọc submitter trong handler

~~~js
const form = document.getElementById("bai-viet");

form.addEventListener("submit", (event) => {
  const nut = event.submitter;
  console.log("Submitter:", nut?.name, nut?.value);
});
~~~

Trong lần gửi bằng `form.requestSubmit(nutLuu)`, `event.submitter` nhận thông tin về nút lưu nháp phù hợp. Nếu không có submitter cụ thể, đừng giả định giá trị của `event.submitter` luôn là nút đầu tiên.

### 10.2. Dữ liệu của nút gửi có thể khác nhau

Biểu mẫu:

~~~html
<form id="form-hanh-dong" action="/xu-ly" method="post">
  <label for="ghi-chu">Ghi chú</label>
  <input id="ghi-chu" name="ghiChu" value="Bài thực hành">

  <button
    id="nut-nhap"
    type="submit"
    name="hanhDong"
    value="luu-nhap">
    Lưu nháp
  </button>

  <button
    id="nut-dang"
    type="submit"
    name="hanhDong"
    value="dang">
    Đăng
  </button>
</form>
~~~

Nếu gửi bằng nút `nut-nhap`, tập dữ liệu thường có:

~~~text
ghiChu=Bài thực hành
hanhDong=luu-nhap
~~~

Nếu gửi bằng nút `nut-dang`, giá trị `hanhDong` tương ứng là `dang`. Chỉ nút được dùng làm submitter mới đóng góp cặp tên–giá trị của nó theo quy tắc.

**Không gán cả hai giá trị nút vào yêu cầu rồi để máy chủ tự đoán ý định.**

### 10.3. Cẩn thận với `new FormData(form)`

~~~js
const form = document.getElementById("form-hanh-dong");
const nutDang = document.getElementById("nut-dang");

const khongChonNut = new FormData(form);
const coNutDang = new FormData(form, nutDang);
~~~

Với những trình duyệt hỗ trợ đối số thứ hai, `new FormData(form, submitter)` có thể đưa dữ liệu của **nút submitter đó** vào tập dữ liệu. `new FormData(form)` thông thường không tự suy ra nút đã được người dùng nhấn ở một sự kiện gửi khác.

Trong handler `submit`:

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault(); // Ví dụ chỉ quan sát, không gửi mặc định.

  const entries = new FormData(form, event.submitter ?? undefined);
  for (const [ten, giaTri] of entries) {
    console.log(ten, giaTri);
  }
});
~~~

**Lưu ý:** phiên bản hỗ trợ `FormData(form, submitter)` cần được kiểm tra trên trình duyệt mục tiêu. Khi không có submitter cụ thể, đừng tạo một giá trị tên–giá trị của nút theo suy đoán. Các điều khiển khác vẫn chịu quy tắc gửi của HTML: phải có `name` thích hợp, không bị `disabled`, checkbox/radio cần ở trạng thái được chọn, v.v.

### 10.4. Sự kiện `formdata` **không phải** sự kiện `submit`

Trình duyệt có thể phát sự kiện `formdata` khi **danh sách dữ liệu biểu mẫu được xây dựng**, kể cả khi đối tượng `FormData` được tạo theo API. Vì vậy:

- `submit` liên quan tới **quyết định gửi** biểu mẫu trong luồng chuẩn.
- `formdata` liên quan tới **dữ liệu được xây dựng** để gửi hoặc đọc.
- Không được coi `formdata` là bằng chứng rằng kiểm tra ràng buộc đã chạy.
- Một lời gọi `new FormData(form)` có thể kích hoạt `formdata` mà **không gửi request**.

Ví dụ:

~~~js
form.addEventListener("formdata", (event) => {
  console.log("Đã xây dựng dữ liệu biểu mẫu");
  console.log([...event.formData.entries()]);
});
~~~

`submit()` không phát sự kiện `submit`, nhưng việc dựng tập dữ liệu để gửi **không đồng nghĩa với không thể có `formdata`**. Tránh viết logic ứng dụng chỉ dựa vào tên sự kiện mà không hiểu giai đoạn nó đại diện.

## 11. Ba lỗi khó phát hiện khi gọi API gửi form

### 11.1. Trường `name="submit"` có thể che phương thức `form.submit`

Ví dụ:

~~~html
<form id="form-che-api" action="/xu-ly" method="post">
  <label for="ten-che">Tên</label>
  <input id="ten-che" name="hoTen">

  <!-- Tên điều khiển là submit: có thể che thuộc tính form.submit. -->
  <button type="submit" name="submit">Gửi</button>
</form>
~~~

Trong DOM, các điều khiển có `name` hoặc `id` nhất định có thể truy cập như thuộc tính có tên của form, dẫn đến trường hợp:

~~~js
const form = document.getElementById("form-che-api");

// Có thể không phải hàm nữa!
console.log(typeof form.submit);
// form.submit(); // Có thể gây TypeError: form.submit is not a function.
~~~

**Cách sửa tốt:** không đặt `name="submit"` hoặc `id="submit"` cho điều khiển nếu mã cần dùng phương thức đó; chọn tên mô tả nghiệp vụ như `hanhDong`.

Không nên sửa bằng cách dùng lời gọi API cũ một cách vòng vèo rồi mặc định an toàn. Nếu cần hành vi gửi theo chuẩn, vẫn ưu tiên `requestSubmit()` và xác minh tên thuộc tính không xung đột.

### 11.2. Gọi `requestSubmit()` trong chính handler `submit` không có điều kiện

~~~js
// Sai: dễ tạo quá trình gửi lặp hoặc đệ quy sự kiện.
form.addEventListener("submit", (event) => {
  event.preventDefault();
  form.requestSubmit();
});
~~~

Ý tưởng “chặn gửi rồi gọi gửi lại” khiến handler kích hoạt chính nó liên tục trong những tình huống nhất định.

Nếu cần kiểm tra hoặc hỏi xác nhận trước khi gửi, hãy thiết kế **một trạng thái rõ ràng**: hoặc không chặn gửi khi đã xác nhận, hoặc thực hiện luồng gửi riêng và quản lý trạng thái để không gọi lặp vô hạn.

**Không dùng `form.submit()` chỉ để tránh đệ quy** nếu điều đó vô tình bỏ qua kiểm tra ràng buộc và các listener cần thiết.

### 11.3. Dựa vào `click` handler thay vì `submit` handler

~~~html
<form id="form-click" action="/dang-ky" method="post">
  <label for="email-click">Email</label>
  <input id="email-click" name="email" type="email" required>
  <button id="nut-click" type="submit">Đăng ký</button>
</form>
~~~

~~~js
const form = document.getElementById("form-click");
const button = document.getElementById("nut-click");

button.addEventListener("click", () => {
  console.log("Người dùng hoặc mã đã click nút");
});

form.addEventListener("submit", (event) => {
  console.log("Biểu mẫu đã tới bước submit");
});
~~~

Một lần gửi có thể bắt đầu từ nhiều cách: nhấn Enter theo hành vi mặc định, nhấn nút submit hoặc gọi `requestSubmit()`. **Không nên dựa vào listener `click` trên một nút cụ thể** để chạy logic bắt buộc cho mọi lần gửi.

`requestSubmit(button)` xác định **submitter**, nhưng không nên coi lời gọi này là cam kết tạo ra một sự kiện `click` giống thao tác con trỏ. Logic chung liên quan tới việc gửi phải đặt ở **form `submit` handler** hoặc xử lý ở phía máy chủ.

## 12. Một ví dụ quan sát có thể chạy tại trình duyệt

Ví dụ sau giúp quan sát **kiểm tra ràng buộc** và **sự kiện `submit`** mà không cần một API máy chủ. Nút “Thử requestSubmit” được đặt `type="button"`; nó gọi `requestSubmit(nutDangKy)`. Listener `submit` cố ý gọi `preventDefault()` để **không điều hướng**, thuận tiện xem kết quả.

**Không gọi `form.submit()` trong demo này để kiểm thử trực tiếp:** vì nó bỏ qua listener `submit` và có thể điều hướng đến endpoint ví dụ. Cách quan sát hành vi `submit()` được trình bày ở mục kiểm thử, chỉ thực hiện với máy chủ thử nghiệm an toàn.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Quan sát requestSubmit và kiểm tra biểu mẫu</title>
    <style>
      body {
        max-width: 44rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }
      label {
        display: block;
        margin-block-start: 1rem;
      }
      input,
      button {
        font: inherit;
      }
      button {
        margin-block: 0.5rem;
      }
      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 2px;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Quan sát việc gửi biểu mẫu</h1>
      <p>
        Nhập mã học viên dạng HT-2048 và email hợp lệ;
        sau đó thử các nút và xem bảng trạng thái.
      </p>

      <form id="dang-ky-demo" action="/dang-ky-thuc-hanh" method="post">
        <label for="ma-demo">Mã học viên (bắt buộc)</label>
        <p id="goi-y-demo">
          Hai chữ cái in hoa, dấu gạch ngang, bốn chữ số.
          Ví dụ: HT-2048.
        </p>
        <input
          id="ma-demo"
          name="maHocVien"
          type="text"
          pattern="[A-Z]{2}-[0-9]{4}"
          aria-describedby="goi-y-demo"
          required>

        <label for="email-demo">Email (bắt buộc)</label>
        <input
          id="email-demo"
          name="email"
          type="email"
          autocomplete="email"
          required>

        <p>
          <button
            id="nut-dang-ky"
            type="submit"
            name="hanhDong"
            value="dang-ky">
            Gửi đăng ký theo HTML
          </button>
        </p>
      </form>

      <button id="nut-goi-api" type="button">
        Thử requestSubmit(nút đăng ký)
      </button>
      <button id="nut-kiem-tra" type="button">
        Thử checkValidity()
      </button>

      <h2>Kết quả quan sát</h2>
      <pre id="ket-qua" aria-live="polite">
Hãy thử nhập dữ liệu và kích hoạt một nút.
      </pre>
    </main>

    <script>
      const form = document.getElementById("dang-ky-demo");
      const nutDangKy = document.getElementById("nut-dang-ky");
      const nutGoiApi = document.getElementById("nut-goi-api");
      const nutKiemTra = document.getElementById("nut-kiem-tra");
      const ketQua = document.getElementById("ket-qua");

      function ghi(thongBao) {
        ketQua.textContent += "\n" + thongBao;
      }

      form.addEventListener("invalid", (event) => {
        ghi("invalid: " + event.target.name);
      }, true);

      form.addEventListener("submit", (event) => {
        event.preventDefault(); // Chỉ để quan sát, không gửi thật.
        ghi("submit: " + (event.submitter?.value ?? "không có nút"));

        const duLieu = new FormData(form, event.submitter ?? undefined);
        for (const [ten, giaTri] of duLieu.entries()) {
          ghi(ten + " = " + giaTri);
        }
      });

      nutGoiApi.addEventListener("click", () => {
        ghi("Gọi form.requestSubmit(nutDangKy)");
        form.requestSubmit(nutDangKy);
      });

      nutKiemTra.addEventListener("click", () => {
        ghi("checkValidity() = " + form.checkValidity());
      });
    </script>
  </body>
</html>
~~~

### 12.1. Thử với dữ liệu không hợp lệ

1. Để mã học viên và email trống.
2. Chọn “Thử requestSubmit(nút đăng ký)”.
3. Quan sát dòng `invalid` trong vùng kết quả (và phản hồi mặc định của trình duyệt nếu có).
4. **Không** thấy một lần `submit` hợp lệ trong đoạn log cho lần thử đó.
5. Chọn “Thử checkValidity()” và quan sát kết quả `false`; cũng không có request mạng.

### 12.2. Thử với dữ liệu hợp lệ

1. Nhập `HT-2048` và `hocvien@example.org`.
2. Chọn “Thử requestSubmit(nút đăng ký)”.
3. Quan sát `submit: dang-ky` và các cặp dữ liệu như `maHocVien`, `email`, `hanhDong`.
4. Không có điều hướng do handler gọi `event.preventDefault()` theo chủ đích.

### 12.3. Điều gì nếu JavaScript không chạy?

Form, nhãn, hướng dẫn và nút **“Gửi đăng ký theo HTML”** đều có trong mã HTML. Nếu JavaScript tắt, người dùng vẫn có thể điền và nhấn nút gửi theo hành vi biểu mẫu chuẩn. Tuy nhiên, endpoint `/dang-ky-thuc-hanh` ở đây chỉ là **đường dẫn minh họa**; phải được máy chủ thực sự triển khai để có phản hồi thành công.

Hai nút thử API dùng `type="button"` chỉ có chức năng khi JavaScript hoạt động. Chúng là công cụ bổ sung chẩn đoán, không phải con đường duy nhất để đăng ký.

**Lưu ý về độ dài thông báo:** ví dụ nối thêm log vào vùng `aria-live="polite"` để dễ quan sát. Trong giao diện sản phẩm, tránh để thông báo trực tiếp tăng không giới hạn hoặc phát lời đọc quá nhiều lần; thường cần thông báo ngắn, dễ quản lý và có chính sách dọn log khi phù hợp.

## 13. `submit()` bỏ qua kiểm tra có thể là lỗi bảo mật, nhưng không phải lỗ hổng tự thân

Giả sử máy chủ chỉ dựa vào thuộc tính:

~~~html
<input name="maHocVien" required pattern="[A-Z]{2}-[0-9]{4}">
~~~

Nếu có mã JavaScript:

~~~js
form.submit();
~~~

thì dữ liệu không đúng định dạng có thể được gửi. Điều này **không nên tự động gây nguy hiểm**, **nếu máy chủ đã được thiết kế đúng** và luôn kiểm tra mọi dữ liệu không tin cậy.

Nguyên tắc phân quyền và bảo vệ dữ liệu:

- `required`, `type`, `pattern` ở trình duyệt **cải thiện trải nghiệm nhập liệu**, không phải ranh giới an ninh.
- Máy chủ phải kiểm tra cấu trúc, giới hạn độ dài, kiểu dữ liệu, quyền truy cập và trạng thái nghiệp vụ.
- `submit()` không làm dữ liệu “đáng tin” hoặc “không tin” hơn; nó chỉ thay đổi các bước ở phía trình duyệt.
- Không gửi bí mật trong GET/query vì URL có thể bị ghi lại; dùng POST qua HTTPS khi thích hợp.
- Với thao tác thay đổi trạng thái, cần cân nhắc CSRF, ngăn thao tác trùng lặp, kiểm soát quyền và phản hồi chính xác.

**Không kết luận:** “Dùng `requestSubmit()` thì không cần xác thực máy chủ.” Người dùng hoặc công cụ có thể gửi HTTP request trực tiếp mà không thực thi HTML của bạn.

### 13.1. Khi phản hồi mạng bị mất

Nếu biểu mẫu được gửi hợp lệ nhưng kết nối đứt trước khi nhận phản hồi, giao diện **không thể khẳng định chắc chắn máy chủ chưa xử lý**. Điều này xảy ra bất kể luồng gửi bắt đầu từ nút HTML, `requestSubmit()` hay `submit()`.

Đối với đăng ký, đơn hàng hoặc giao dịch có hậu quả, hệ thống cần cách xác nhận kết quả và xử lý trùng lặp an toàn. Chỉ đổi API gửi form không tự giải quyết tính nhất quán của trạng thái trên máy chủ.

## 14. Tăng cường dần mà không phá hỏng hành vi HTML

### 14.1. Bắt đầu từ `<form>` thật

Một biểu mẫu có:

~~~html
<form action="/dang-ky" method="post">
  <label for="email-nen-tang">Email</label>
  <input
    id="email-nen-tang"
    name="email"
    type="email"
    required>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

có thể được trình duyệt gửi mà không cần JavaScript. CSS chỉ hỗ trợ bố cục và phong cách; JavaScript có thể bổ sung trạng thái đang xử lý hoặc trải nghiệm không tải lại trang.

Nếu ứng dụng dùng JS để **tự gửi bằng `fetch()`**, việc can thiệp phải có mục đích:

~~~js
form.addEventListener("submit", async (event) => {
  event.preventDefault();

  // Từ đây ứng dụng đã nhận trách nhiệm gửi request
  // và phản hồi lại cho người dùng.
});
~~~

Khi gọi `preventDefault()`, trình duyệt **không tự gửi theo hành vi mặc định** nữa. Nếu handler không gửi gì hoặc lỗi trước khi gọi API, người dùng có thể thấy nút đã nhấn nhưng không có kết quả. Cần:

1. Xây dựng dữ liệu đúng cách (bao gồm submitter nếu nghiệp vụ yêu cầu).
2. Gửi request theo đúng URL, phương thức và kiểu mã hóa dự kiến.
3. Hiển thị trạng thái đang gửi và tránh thao tác lặp phù hợp.
4. Xử lý phản hồi hợp lệ, lỗi HTTP và lỗi mạng.
5. Thông báo kết quả dễ hiểu cho người dùng công nghệ hỗ trợ.
6. Không chỉ dựa vào frontend để xác thực, phân quyền hoặc chống CSRF.

Nếu chưa cần một luồng AJAX hoàn chỉnh, **đừng gọi `preventDefault()` chỉ để giữ lại giao diện**. Giữ hành vi gửi HTML thông thường thường đơn giản và chịu lỗi tốt hơn.

### 14.2. Không dùng `requestSubmit()` để “bổ sung gửi” bên trong handler `submit`

Một form đã ở trong quá trình gửi; gọi lại `requestSubmit()` từ handler mà không có trạng thái bảo vệ rất dễ lặp vô hạn. Nếu chỉ muốn bổ sung dữ liệu, có thể cân nhắc các điều khiển ẩn có tên được quản lý rõ ràng hoặc cơ chế `formdata` khi thích hợp, nhưng phải bảo đảm tương thích và an toàn. Nếu muốn lưu bằng AJAX, cần hoàn thiện luồng AJAX riêng chứ không gọi “gửi lại” ngẫu nhiên.

### 14.3. Hạn chế tự vô hiệu hóa nút gửi trước lúc tạo dữ liệu

Khi một nút submit có `name`/`value` được chọn, trạng thái `disabled` có thể ảnh hưởng việc nút đó đóng góp cặp dữ liệu. Nếu JavaScript vô hiệu hóa nút **quá sớm** trong luồng gửi, tập dữ liệu cuối cùng có thể khác dự kiến.

Nếu cần chống nhấp lặp trong giao diện tăng cường, hãy kiểm thử **thời điểm thay đổi trạng thái nút**, cách xây dựng `FormData` và cách máy chủ xác định hành động. Với hành động quan trọng, nên có cơ chế chống trùng lặp phía máy chủ, không chỉ khóa nút trong giao diện.

## 15. `requestSubmit()` và `button.click()` có giống nhau hoàn toàn không?

Giả sử có nút:

~~~html
<button id="nut-gui-api" type="submit">Gửi</button>
~~~

Bạn có thể gặp hai cách lập trình:

~~~js
form.requestSubmit(nutGui);
nutGui.click();
~~~

Chúng đều có thể dẫn tới **luồng gửi HTML thông thường**, nhưng **không nên coi chúng giống hệt về mọi sự kiện**:

- `nutGui.click()` kích hoạt cơ chế click của phần tử, vì vậy các listener `click` gắn trên nút có thể chạy.
- `form.requestSubmit(nutGui)` yêu cầu gửi biểu mẫu với nút làm submitter; không nên dựa vào nó để kích hoạt các hiệu ứng riêng chỉ viết trong listener `click`.
- Cả hai đều chịu các điều kiện của form/submitter, ràng buộc và trình duyệt.
- Nút có thể đang `disabled` hoặc thuộc form khác; những trường hợp đó cần được kiểm tra theo đúng API, không dựa vào giả định “nó là một button”.

Nếu muốn xử lý nghiệp vụ chung của thao tác gửi, chọn **sự kiện `submit` trên form** thay vì rải logic vào các sự kiện `click` của nhiều nút.

### 15.1. Khi thiếu `requestSubmit()`

Phần lớn trình duyệt hiện đại hỗ trợ `requestSubmit()`, nhưng ứng dụng phục vụ môi trường cũ cần cân nhắc khả năng hỗ trợ.

~~~js
if (typeof form.requestSubmit === "function") {
  form.requestSubmit(nutGui);
} else {
  // Có thể kích hoạt một nút submit thực sự
  // nếu hành vi click là chấp nhận được trong ứng dụng.
  nutGui.click();
}
~~~

Đây chỉ là **một hướng dự phòng**, không phải polyfill hoàn toàn tương đương: `click` có thể kích hoạt handler riêng; nút và form cần tồn tại, có quan hệ hợp lệ, không bị vô hiệu hóa theo ý định và không gây hành vi ngoài mong muốn.

**Không** thay ngay bằng `form.submit()` rồi tuyên bố đã mô phỏng `requestSubmit()`, vì cách đó mất kiểm tra ràng buộc và sự kiện `submit`.

### 15.2. Tên thuộc tính cần tránh xung đột

Giống `name="submit"`, tên các phương thức form khác cũng có thể bị các điều khiển có tên che khuất trong một số tình huống. Ưu tiên tên trường theo nghiệp vụ như `maHocVien`, `email`, `hanhDong`; tránh tên trùng API như `submit` hoặc `requestSubmit`.

## 16. Kiểm thử bằng DevTools: nhìn sự kiện và request thật

Một phép thử chỉ nhìn “trang có đổi hay không” chưa đủ. Hãy tách **hành vi trình duyệt**, **sự kiện** và **kết quả từ máy chủ**.

### 16.1. Quy trình đề xuất

1. Chuẩn bị một form có `required`, `type="email"`, `pattern` và hai nút submit khác nhau.
2. Mở DevTools **Console** và **Network**; nếu thử điều hướng, bật giữ log khi cần.
3. Thử ô trống bằng nhấn nút, `requestSubmit()` và `requestSubmit(button)`; quan sát `invalid`, `submit` và request.
4. Thử dữ liệu hợp lệ, kiểm tra listener `submit` được gọi và `event.submitter` tương ứng.
5. Thử `preventDefault()` để xác nhận event có thể hủy gửi mặc định.
6. Trên **máy chủ thử nghiệm không chứa dữ liệu thật**, thử riêng `form.submit()`, theo dõi việc không có submit event và request vẫn có thể xảy ra.
7. Thử nút `formnovalidate` với dữ liệu chưa đủ; phân biệt hành vi hợp lệ của lưu nháp với nút công bố.
8. Thử một nút submit có `formaction`; kiểm tra **Request URL** thực tế.
9. Thử trường không có `name`, checkbox chưa chọn và trường `disabled`; kiểm tra payload.
10. Tắt JavaScript, tải lại, nhấn nút submit HTML; xác nhận đường gửi cơ bản có tồn tại.
11. Chặn CSS và thử Tab/Enter để xác minh nhãn, hướng dẫn và focus vẫn sử dụng được.
12. Kiểm tra phản hồi máy chủ khi dữ liệu hợp lệ theo HTML nhưng không hợp lệ theo nghiệp vụ.

### 16.2. Ma trận kết quả quan sát

| Mã | Cấu hình/thao tác | `invalid` do kiểm tra trước gửi? | `submit`? | Kết luận |
| --- | --- | --- | --- | --- |
| SUB-01 | `requestSubmit()`, required rỗng | Có thể phát | Không | Bị chặn do ràng buộc. |
| SUB-02 | `submit()`, required rỗng | Không | Không | Có thể gửi dữ liệu chưa hợp lệ. |
| SUB-03 | `requestSubmit()`, dữ liệu hợp lệ | Không vì không lỗi | Có | Có thể gửi nếu không bị hủy. |
| SUB-04 | `submit()`, dữ liệu hợp lệ | Không | Không | Vẫn có thể gửi trực tiếp. |
| SUB-05 | `requestSubmit(button)` với handler gọi `preventDefault()` | Theo dữ liệu | Có nếu qua kiểm tra | Không gửi mặc định. |
| SUB-06 | `submit()` với handler `submit` gọi `preventDefault()` | Không | Không | Handler không chặn được lần gọi này. |
| SUB-07 | `requestSubmit(nutLuu)` với `formnovalidate` | Bỏ qua kiểm tra khi gửi | Có | Có thể gửi nháp dù thiếu trường. |
| SUB-08 | `requestSubmit(nutDang)`, required rỗng | Có thể phát | Không | Không công bố vì không hợp lệ. |
| SUB-09 | `requestSubmit(nutLuu)` và `formaction` | Theo cấu hình | Có nếu không bị chặn | URL đích theo nút lưu nháp. |
| SUB-10 | `submit()` với nút có `formaction` | Không | Không | Không dùng override của nút. |
| SUB-11 | `requestSubmit(type="button")` | Không liên quan | Không | Lỗi đối số không phải nút submit. |
| SUB-12 | `requestSubmit(submitButtonOtherForm)` | Không liên quan | Không | `NotFoundError`. |
| SUB-13 | `checkValidity()` khi sai | Có thể phát | Không | Chỉ kiểm tra, không gửi. |
| SUB-14 | `reportValidity()` khi sai | Có thể phát | Không | Báo lỗi, không gửi. |
| SUB-15 | Form có `novalidate`, gọi `requestSubmit()` | Bỏ qua kiểm tra trước gửi | Có | Có thể gửi dù giá trị sai. |
| SUB-16 | Gọi `new FormData(form)` | Không vì hành động này không phải gửi/kiểm tra ràng buộc | Không | Chỉ tạo dữ liệu; có thể phát `formdata`. |
| SUB-17 | Tắt JavaScript, nhấn nút submit HTML | Theo ràng buộc | Có thể theo cơ chế trình duyệt | Form vẫn có đường gửi nền tảng. |
| SUB-18 | Mạng lỗi sau khi gửi thành công ở trình duyệt | Không xác định từ mạng | Có thể đã xảy ra | Không suy đoán trạng thái máy chủ. |

Các dòng có chữ “có thể” phản ánh điều kiện thực tế: kiểm tra áp dụng hay bị bỏ qua, nút có đúng quan hệ form không, handler có hủy không, và tài nguyên máy chủ có hoạt động không. Đừng ép một bài test đơn giản thành dự báo cho mọi kết hợp có thể.

### 16.3. Đặt listener quan sát trong DevTools

Nếu trang thử có `<form id="form-test">`:

~~~js
const form = document.getElementById("form-test");

form.addEventListener("invalid", (event) => {
  console.log("INVALID:", event.target.name);
}, true);

form.addEventListener("submit", (event) => {
  console.log("SUBMIT:", event.submitter?.name, event.submitter?.value);
  // Dòng dưới chỉ dùng trên trang thử để tránh tạo request thật:
  event.preventDefault();
});

form.addEventListener("formdata", () => {
  console.log("FORMDATA: danh sách dữ liệu vừa được xây dựng");
});
~~~

**Lưu ý:** vì `form.submit()` không phát submit event, dòng `event.preventDefault()` trên **không** ngăn lần gửi trực tiếp. Không thử `form.submit()` trên form thật đang thay đổi dữ liệu quan trọng. Nếu cần quan sát request của nó, dùng endpoint phát triển an toàn và theo dõi Network.

## 17. Bài tập thực hành

### Bài A — Dự đoán sự kiện với `required`

Cho HTML:

~~~html
<form id="form-a-bai-tap" action="/dang-ky" method="post">
  <label for="email-a-bai-tap">Email</label>
  <input id="email-a-bai-tap" name="email" type="email" required>
  <button type="submit">Gửi</button>
</form>
~~~

Giả sử ô `email` đang rỗng. Với mỗi thao tác:

1. Người dùng nhấn nút gửi.
2. JavaScript gọi `form.requestSubmit()`.
3. JavaScript gọi `form.submit()`.
4. JavaScript gọi `form.checkValidity()`.

Hãy dự đoán: trình duyệt có kiểm tra ràng buộc không, `invalid` có thể phát không, `submit` có phát không và request có thể được tạo không.

### Bài B — Tìm lỗi khi dùng `submit()`

Mã:

~~~js
const form = document.querySelector("form");

form.addEventListener("submit", (event) => {
  if (!window.confirm("Bạn có muốn đăng ký?")) {
    event.preventDefault();
  }
});

document.getElementById("nut-xac-nhan").addEventListener("click", () => {
  form.submit();
});
~~~

Hãy giải thích vì sao thông báo xác nhận trong handler `submit` không chặn được lần gọi `form.submit()`. Sửa theo hướng dùng `requestSubmit()` và tránh thiết kế vòng lặp xác nhận.

### Bài C — Nút lưu nháp và công bố

Cho:

~~~html
<form id="bai-tap-c" action="/cong-bo" method="post">
  <label for="tieu-de-c">Tiêu đề</label>
  <input id="tieu-de-c" name="tieuDe" required>

  <button
    id="nhap-c"
    type="submit"
    name="hanhDong"
    value="nhap"
    formaction="/luu-nhap"
    formnovalidate>
    Lưu nháp
  </button>

  <button
    id="dang-c"
    type="submit"
    name="hanhDong"
    value="dang">
    Công bố
  </button>
</form>
~~~

Giả sử tiêu đề trống. Dự đoán hành vi của:

~~~js
form.requestSubmit(document.getElementById("nhap-c"));
form.requestSubmit(document.getElementById("dang-c"));
form.submit();
~~~

Nêu URL đích, kiểm tra ràng buộc, sự kiện `submit` và dữ liệu `hanhDong` của từng trường hợp.

### Bài D — Kiểm tra đối số submitter

Một form có nút `<button type="button" id="tro-giup">` và nút `<button type="submit" id="gui">`. Có thêm một nút submit thuộc form khác.

Hãy giải thích sự khác nhau khi truyền từng nút vào `requestSubmit()` và loại lỗi có thể xảy ra.

### Bài E — Xử lý `submit` an toàn

Một người lập trình viết:

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault();
  form.requestSubmit();
});
~~~

Hãy nêu vì sao đoạn trên có thể gây sự kiện lặp và đề xuất **hai hướng thiết kế**: giữ điều hướng HTML bình thường, hoặc xây dựng một luồng JavaScript thực sự có xử lý request, phản hồi và trạng thái.

### Bài F — So sánh `FormData` và submitter

Một form có hai nút:

~~~html
<button type="submit" name="hanhDong" value="nhap">Lưu nháp</button>
<button type="submit" name="hanhDong" value="dang">Công bố</button>
~~~

Hãy giải thích vì sao `new FormData(form)` thông thường không tự biết nút nào đã được chọn, trong khi `new FormData(form, submitter)` có thể bao gồm giá trị nút được truyền. Tại sao việc biết giá trị này lại quan trọng khi máy chủ xử lý?

### Bài G — Progressive enhancement

Bạn có một biểu mẫu đăng ký cần hoạt động cả khi script lỗi. Hãy nêu:

1. Những phần nào **phải có trong HTML** trước khi tải JavaScript?
2. Nơi phù hợp để đăng ký listener `submit` là đâu?
3. Điều gì xảy ra nếu JavaScript gọi `preventDefault()` nhưng không gửi bằng phương án khác?
4. Máy chủ phải xác minh gì dù trình duyệt đã gọi `requestSubmit()`?

### Bài H — Lập bảng kiểm thử

Viết ít nhất sáu test case cho một form có mã học viên `pattern="[A-Z]{2}-[0-9]{4}"`, email `required`, nút lưu nháp `formnovalidate` và nút công bố:

- Hai trường rỗng.
- Dữ liệu đúng định dạng.
- Mã đúng regex nhưng không tồn tại trong hệ thống.
- Gửi bằng `submit()`.
- Gửi bằng `requestSubmit(nutLuu)`.
- JavaScript bị chặn.

Với mỗi ca, ghi thao tác, kết quả ở trình duyệt và trách nhiệm phía máy chủ.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý sau khi bạn tự làm bài</summary>

**Bài A:** Nhấn nút và `requestSubmit()` đều kiểm tra ràng buộc khi được áp dụng; ô trống có thể phát `invalid`, không có `submit` thông thường, không gửi yêu cầu từ lần đó. `submit()` bỏ qua kiểm tra và `submit`, vẫn có thể gửi dữ liệu trống. `checkValidity()` trả `false`, có thể phát `invalid` nhưng không gửi biểu mẫu.

**Bài B:** `form.submit()` không phát sự kiện `submit`, nên handler `confirm()` không chạy để ngăn gửi. Khi thật sự muốn yêu cầu gửi theo hành vi chuẩn, đổi sang `form.requestSubmit()` hoặc gọi với nút phù hợp. Phần hỏi xác nhận chỉ nên nằm ở một luồng rõ ràng, không gọi `requestSubmit()` lặp vô điều kiện từ handler `submit`. Nếu dùng hộp thoại xác nhận, cần bảo đảm cách tương tác và khả năng tiếp cận phù hợp trong sản phẩm thật.

**Bài C:**

| Thao tác | Đích | Kiểm tra? | `submit`? | `hanhDong` |
| --- | --- | --- | --- | --- |
| `requestSubmit(nhap-c)` | `/luu-nhap` | Bỏ qua nhờ `formnovalidate` | Có, nếu không có yếu tố hủy khác | `nhap` |
| `requestSubmit(dang-c)` | `/cong-bo` | Có, tiêu đề rỗng nên bị chặn | Không | Không có request từ lần đó |
| `submit()` | `/cong-bo` | Bỏ qua | Không | Không có giá trị submitter của nút |

**Bài D:** Nút submit thuộc form hiện tại hợp lệ. Nút `type="button"` không có vai trò submitter, có thể gây `TypeError`. Nút submit thuộc form khác gây `NotFoundError`. Muốn dùng nút ngoài form, liên kết đúng qua `form="id-cua-form"`.

**Bài E:** Handler `submit` gọi `preventDefault()` rồi lại gọi `requestSubmit()`, khiến handler có thể chạy lại vô hạn. Hướng 1: không ngăn mặc định, giữ form HTML gửi. Hướng 2: ngăn mặc định một lần và gửi bằng cơ chế riêng có trạng thái, xử lý lỗi, phản hồi; **không** gọi lại `requestSubmit()` vô điều kiện.

**Bài F:** `new FormData(form)` không mang theo một submitter được chọn từ sự kiện khác; truyền nút cụ thể cho `new FormData(form, submitter)` cho phép bổ sung cặp `hanhDong=...` theo quy tắc. Máy chủ cần biết người dùng yêu cầu lưu nháp hay công bố, nhưng vẫn phải kiểm tra quyền và dữ liệu độc lập.

**Bài G:** HTML cần có `<form action method>`, `<label>`, input có `name`/ràng buộc phù hợp và nút `type="submit"`. Listener tổng quát đặt trên `<form>`. `preventDefault()` hủy gửi mặc định nên ứng dụng phải tự gửi/khôi phục bằng luồng khác. Máy chủ vẫn kiểm tra định dạng, quyền, trạng thái nghiệp vụ, CSRF và trùng lặp.

**Bài H:** Có thể dùng SUB-01, SUB-02, SUB-03, SUB-07, SUB-08, SUB-17 và một ca máy chủ trả mã không tồn tại. Với mỗi ca, phân biệt kiểm tra **định dạng HTML** với kiểm tra **dữ liệu thật/được phép**; không viết “thành công” chỉ vì sự kiện `submit` phát.

</details>

## 18. Câu hỏi tự kiểm tra

1. Hai khác biệt cốt lõi nhất giữa `requestSubmit()` và `submit()` là gì?
2. Với ô `required` rỗng, `requestSubmit()` có phát sự kiện `submit` thông thường không?
3. `submit()` có tạo request HTTP được không dù không phát sự kiện `submit`?
4. `invalid` phát trên phần tử nào và có bubble giống `submit` không?
5. `event.preventDefault()` trong submit handler có thể hủy lần gửi bởi API nào?
6. Vì sao `requestSubmit()` vẫn có thể gửi dữ liệu chưa đầy đủ nếu form có `novalidate`?
7. `formnovalidate` trên nút lưu nháp có tác động thế nào?
8. Khi nào cần truyền nút cụ thể vào `requestSubmit(button)`?
9. Có thể mong `requestSubmit()` không đối số tự chọn nút đầu tiên không?
10. Nếu nút lưu nháp có `formaction="/luu-nhap"`, `form.submit()` có tự dùng URL đó không?
11. Những tình huống nào làm `requestSubmit(submitter)` ném `TypeError` hoặc `NotFoundError`?
12. `SubmitEvent.submitter` giúp xử lý biểu mẫu nhiều nút ra sao?
13. Vì sao `new FormData(form)` khác `new FormData(form, submitter)`?
14. Sự kiện `formdata` có chứng minh `submit` đã diễn ra không?
15. Vì sao `name="submit"` có thể gây `form.submit is not a function`?
16. Gọi `requestSubmit()` trong handler `submit` không điều kiện gây rủi ro gì?
17. `requestSubmit(button)` có bảo đảm chạy listener `click` trên nút đó không?
18. `checkValidity()` và `reportValidity()` có tự gửi dữ liệu không?
19. Nếu CSS/JavaScript tải lỗi, biểu mẫu cần những thành phần HTML nào để vẫn dùng được?
20. Vì sao ngay cả khi `requestSubmit()` xác thực thành công, máy chủ vẫn phải kiểm tra dữ liệu và quyền?

## 19. Ghi nhớ và checklist

**`requestSubmit()` yêu cầu gửi theo luồng HTML thông thường**: kiểm tra ràng buộc khi áp dụng, phát `submit` khi vượt qua kiểm tra, cho phép `preventDefault()` hủy gửi và có thể nhận submitter cụ thể. **`submit()` gửi trực tiếp theo API cũ**: bỏ qua kiểm tra ràng buộc trước gửi và không phát sự kiện `submit`.

Checklist trước khi dùng API gửi biểu mẫu:

- Có đúng phần tử `<form>` và URL `action` thật mà máy chủ phục vụ không?
- Trường cần gửi có `name`, `<label>` và ràng buộc phù hợp không?
- Nếu muốn hành vi giống người dùng gửi form, đã cân nhắc `requestSubmit()` chưa?
- Có thật sự cần dùng `submit()` và hiểu các bước kiểm tra/sự kiện bị bỏ qua không?
- Nếu form có nhiều nút, đã truyền đúng submitter để áp dụng `formaction`, `formnovalidate` và `name`/`value` chưa?
- Nếu dùng `formnovalidate` hoặc `novalidate`, đó có phải lựa chọn nghiệp vụ có chủ đích không?
- Listener `submit` có chạy đúng khi dữ liệu hợp lệ và không chạy khi kiểm tra ràng buộc chặn gửi không?
- `invalid` có được theo dõi đúng trên điều khiển hoặc ở capture phase khi cần không?
- Có phân biệt `submit` với `formdata` và việc chỉ tạo `FormData` không?
- Có tránh đặt tên điều khiển trùng `submit`/`requestSubmit` không?
- Có tránh gọi `requestSubmit()` lặp vô điều kiện bên trong handler `submit` không?
- Có tránh chặn gửi bằng `preventDefault()` trước khi có luồng xử lý thay thế hoàn chỉnh không?
- Khi JS không tải, nút submit HTML vẫn đưa dữ liệu tới endpoint đúng không?
- Với dữ liệu không hợp lệ và lỗi máy chủ, có thông báo cụ thể giúp người dùng sửa không?
- Máy chủ có kiểm tra lại dữ liệu, phân quyền và xử lý lỗi mạng/trùng lặp một cách độc lập không?

**Kết luận:** hãy chọn API theo **vòng đời gửi biểu mẫu mong muốn**, không chỉ theo tên hàm. Trong đa số trường hợp kích hoạt gửi từ JavaScript, `requestSubmit()` phù hợp với trải nghiệm và ngữ nghĩa HTML hơn. `submit()` không sai trong mọi trường hợp, nhưng phải được dùng có chủ đích, vì nó **bỏ qua hai điểm bảo vệ trải nghiệm quan trọng: kiểm tra ràng buộc và sự kiện `submit`**.

### Tài liệu tham khảo

- [HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission)
- [HTML Living Standard — The form element](https://html.spec.whatwg.org/multipage/forms.html#the-form-element)
- [MDN — HTMLFormElement.requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit)
- [MDN — HTMLFormElement.submit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit)
- [MDN — HTMLFormElement.checkValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/checkValidity)
- [MDN — HTMLFormElement.reportValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/reportValidity)
- [MDN — SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter)
- [MDN — HTMLFormElement: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event)
- [MDN — FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData)
- [MDN — Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
