# Thông báo trạng thái gửi, thành công và lỗi máy chủ

Một biểu mẫu có thể nhập đúng, vượt qua kiểm tra của trình duyệt và gửi yêu cầu tới máy chủ nhưng **vẫn chưa hoàn thành tác vụ**. Khi người dùng bấm “Gửi đăng ký”, họ cần biết điều gì đang xảy ra: yêu cầu đang được xử lý, đã được xác nhận, có trường nào cần sửa, hay máy chủ không thể phản hồi.

Hai lỗi thiết kế trái ngược thường xuất hiện:

- **Im lặng:** bấm nút xong không có thông báo; người dùng không biết có cần bấm lại hay không.
- **Khẳng định quá sớm:** giao diện báo “Đăng ký thành công” ngay khi sự kiện click xảy ra, mặc dù mạng có thể ngắt hoặc máy chủ từ chối.

Điều cần xây dựng là một **luồng phản hồi có thật, đúng thời điểm và dễ tiếp cận**. Bài thuộc chương **Xác thực và gửi biểu mẫu** trong module **WEB_HTML**: sử dụng HTML ngữ nghĩa, nhãn và thông báo rõ, hiểu cách trình duyệt tạo DOM, thực hiện kiểm tra dữ liệu và gửi HTTP request. Nội dung quan trọng phải còn sử dụng được khi JavaScript, CSS hoặc tài nguyên tải chậm hay gặp lỗi.

Sau bài học, bạn có thể:

1. Phân biệt **kiểm tra ở trình duyệt**, **đang gửi**, **thành công được máy chủ xác nhận**, **lỗi trường nhập**, **lỗi máy chủ** và **không xác định được kết quả**.
2. Dùng biểu mẫu HTML gốc với `action`, `method`, `name`, `label` và ràng buộc thích hợp.
3. Viết thông báo ngắn, cụ thể cho từng trạng thái và đặt nó ở vị trí người dùng dễ nhận ra.
4. Dùng `role="status"`, `aria-live`, `aria-invalid`, `aria-describedby` và quản lý focus có chủ đích, không đọc lặp vô ích.
5. Hiểu cách máy chủ trả trang lỗi, trang xác nhận hoặc redirect theo mô hình **POST/Redirect/GET**.
6. Bổ sung `fetch()` bằng progressive enhancement, xử lý HTTP status và lỗi mạng mà không thông báo sai.
7. Giảm nguy cơ gửi trùng, bảo vệ dữ liệu người dùng và kiểm thử các trạng thái thất bại.

## 1. Mô hình trạng thái: “đã bấm Gửi” chưa phải “thành công”

Hãy xem biểu mẫu đăng ký một buổi học:

~~~text
Người dùng nhập thông tin
          |
          v
Kiểm tra điều kiện ở trình duyệt
          |
      +---+---+
      |       |
   Không đạt  Đạt
      |       |
      v       v
  Sửa dữ   Đang gửi yêu cầu
  liệu        |
          +---+---------------+------------------+
          |                   |                  |
          v                   v                  v
     Máy chủ xác nhận    Máy chủ trả lỗi   Không nhận được
       thành công         có phản hồi      phản hồi đáng tin
          |                   |                  |
          v                   v                  v
    Hiện xác nhận       Giải thích lỗi      Chưa rõ kết quả,
    từ máy chủ          và cách sửa         cần kiểm tra lại
~~~

Các trạng thái cần phân biệt:

| Trạng thái | Điều thực sự biết được | Thông báo phù hợp |
| --- | --- | --- |
| **Chưa gửi** | Người dùng đang điền biểu mẫu. | Hướng dẫn trường bắt buộc, định dạng, giới hạn ngay cạnh trường. |
| **Không hợp lệ ở trình duyệt** | Dữ liệu vi phạm `required`, `type`, `min`, `pattern`… | “Hãy nhập địa chỉ email hợp lệ.” |
| **Đang gửi** | Trình duyệt đang chờ kết quả của yêu cầu. | “Đang gửi đăng ký…” |
| **Đã xác nhận thành công** | Máy chủ báo đã chấp nhận/xử lý tác vụ theo hợp đồng API. | “Đăng ký đã được ghi nhận. Mã xác nhận: …” nếu mã thật được cung cấp. |
| **Lỗi dữ liệu từ máy chủ** | Máy chủ nhận yêu cầu nhưng không chấp nhận một hoặc nhiều giá trị. | “Email này đã được sử dụng. Vui lòng chọn email khác.” khi đúng lý do thực tế. |
| **Lỗi quyền hoặc nghiệp vụ** | Cần đăng nhập, thiếu quyền, hết chỗ hoặc trạng thái dữ liệu xung đột. | Nêu hành động tiếp theo: đăng nhập, chọn buổi khác hoặc liên hệ hỗ trợ. |
| **Lỗi máy chủ có phản hồi** | Máy chủ báo không xử lý được ở thời điểm đó. | “Dịch vụ đang gặp sự cố. Hãy kiểm tra trạng thái trước khi gửi lại.” |
| **Lỗi mạng/không nhận được xác nhận** | Không biết chắc yêu cầu có tới máy chủ và được xử lý hay không. | “Chưa nhận được xác nhận. Kiểm tra tình trạng đăng ký trước khi thử lại.” |

**Nguyên tắc cốt lõi:** chỉ nói **“Thành công”** sau khi có bằng chứng hợp lệ từ máy chủ hoặc trang xác nhận đáng tin cậy, không nói ngay khi JavaScript gọi `fetch()`, khi thanh tải xuất hiện hoặc khi người dùng nhấn nút.

## 2. Một biểu mẫu HTML gốc có thể hoạt động mà không cần JavaScript

Ví dụ biểu mẫu đăng ký đơn giản:

~~~html
<form action="/dang-ky" method="post">
  <div>
    <label for="full-name">Họ và tên</label>
    <input id="full-name"
           name="full_name"
           type="text"
           autocomplete="name"
           required>
  </div>

  <div>
    <label for="email">Địa chỉ email</label>
    <input id="email"
           name="email"
           type="email"
           autocomplete="email"
           required>
  </div>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Ở đây:

- `action="/dang-ky"` là **địa chỉ nhận dữ liệu**. Tuyến này phải được máy chủ thực sự triển khai.
- `method="post"` gửi yêu cầu HTTP POST; phù hợp với tác vụ thay đổi trạng thái như tạo đăng ký.
- `name="full_name"` và `name="email"` xác định **tên các trường gửi tới máy chủ**. `id` chủ yếu dùng trong tài liệu và liên kết nhãn.
- `label` cung cấp tên dễ tiếp cận cho điều khiển; `required`, `type="email"` hỗ trợ kiểm tra ban đầu.
- Nút `type="submit"` dùng hành vi gửi biểu mẫu gốc, điều khiển được bằng bàn phím.

**Trình duyệt đã biết cách gửi form mà không cần JavaScript.** Máy chủ có thể trả trang HTML thông báo thành công hoặc trả lại biểu mẫu kèm lỗi. Đây là nền tảng mà mọi tính năng nâng cao nên giữ lại.

### `POST` không phải đồng nghĩa với mã hóa hay bảo mật

`POST` thường đặt dữ liệu trong phần thân request thay vì chuỗi truy vấn URL. Tuy nhiên, bản thân POST **không mã hóa** thông tin; cần **HTTPS** để bảo vệ dữ liệu trong quá trình truyền. Máy chủ còn cần xác thực, phân quyền, chống CSRF khi áp dụng, kiểm tra dữ liệu, giới hạn tốc độ và các bảo vệ nghiệp vụ phù hợp.

Với biểu mẫu **tìm kiếm hoặc lọc chỉ đọc**, `GET` có thể thích hợp vì URL kết quả dễ lưu/chia sẻ. Với đăng ký, thanh toán, gửi tin nhắn hoặc hành động ghi dữ liệu, hãy thiết kế phương thức và bảo vệ tương ứng; không dùng GET chỉ vì dễ quan sát query string.

## 3. Lỗi trước khi gửi: constraint validation của trình duyệt

Các thuộc tính HTML giúp người dùng phát hiện một số lỗi **trước khi tạo yêu cầu mạng**:

~~~html
<form action="/dang-ky" method="post">
  <label for="attendees">Số người tham gia (1–10)</label>
  <input id="attendees"
         name="attendees"
         type="number"
         min="1"
         max="10"
         step="1"
         required>

  <label for="contact-email">Email liên hệ</label>
  <input id="contact-email"
         name="email"
         type="email"
         required>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Nếu không có số người, nhập `12` hoặc email sai cú pháp, trình duyệt có thể chặn gửi và hiển thị thông báo. Nhưng:

- `type="email"` chỉ kiểm tra **cú pháp email theo quy tắc áp dụng**, không chứng minh hộp thư tồn tại hoặc người dùng sở hữu nó.
- `min`, `max` và `step` kiểm tra giá trị hợp lệ, không bảo đảm ngăn người dùng gõ mọi ký tự không mong muốn.
- Giao diện và ngôn ngữ thông báo mặc định khác nhau giữa các trình duyệt.
- Khi form không vượt qua kiểm tra mặc định, **sự kiện `submit` thường không được phát ra**; mã lắng nghe `submit` không thể mặc định tự nhận mọi lỗi đầu vào.

### Các trạng thái kiểm tra thường gặp

| Trạng thái `input.validity` | Ý nghĩa |
| --- | --- |
| `valueMissing` | Trường bắt buộc nhưng không có giá trị. |
| `typeMismatch` | Giá trị sai cú pháp loại input thích hợp, ví dụ email. |
| `patternMismatch` | Giá trị không khớp `pattern` khi áp dụng. |
| `rangeUnderflow`, `rangeOverflow` | Giá trị nhỏ hơn `min` hoặc lớn hơn `max`. |
| `stepMismatch` | Giá trị không phù hợp bước và mốc bước. |
| `tooShort`, `tooLong` | Vi phạm ràng buộc độ dài khi áp dụng. |
| `customError` | Có lỗi tùy chỉnh từ `setCustomValidity()`. |
| `valid` | Không có lỗi ràng buộc đang áp dụng. |

~~~javascript
const email = document.querySelector("#contact-email");

if (email) {
  console.log("Thiếu giá trị:", email.validity.valueMissing);
  console.log("Sai dạng email:", email.validity.typeMismatch);
  console.log("Hợp lệ:", email.checkValidity());
}
~~~

`checkValidity()` kiểm tra và trả về Boolean; `reportValidity()` có thể yêu cầu trình duyệt hiển thị phản hồi kiểm tra. Đây chỉ là **lớp hỗ trợ nhập liệu ở client**; request có thể được gửi bởi công cụ khác hoặc bị sửa qua DOM, nên máy chủ vẫn phải kiểm tra lại.

## 4. Giao diện cần phân biệt “Đang gửi” với “Đã gửi thành công”

Trong luồng dùng JavaScript, có thể hiển thị trạng thái ngắn khi chờ:

~~~html
<form id="sample-form" action="/dang-ky" method="post">
  <!-- Các trường và nút gửi thật nằm ở đây. -->
</form>

<p id="submission-status" role="status"></p>
~~~

Khi bắt đầu xử lý:

~~~javascript
const status = document.querySelector("#submission-status");

if (status) {
  status.textContent = "Đang gửi đăng ký…";
}
~~~

**Lưu ý:** đây mới là ví dụ hiển thị thông báo; bản thân đoạn JavaScript này **không thực hiện yêu cầu mạng** và **không được dùng để báo thành công**.

### Thông báo đang gửi tốt cần có gì?

- **Nói rõ tác vụ:** “Đang gửi đăng ký…” tốt hơn chỉ “Đang tải…”.
- **Không tự khẳng định kết quả:** chờ phản hồi trước khi viết “Thành công”.
- **Có chữ thật trong DOM:** không chỉ một vòng xoay CSS hoặc đổi màu nút.
- **Có dấu hiệu về trạng thái khi mất kết nối:** cho phép người dùng biết hệ thống không nhận được xác nhận.
- **Tránh thay đổi trạng thái liên tục:** thông báo mới liên tiếp có thể làm người dùng trình đọc màn hình khó theo dõi.

Ví dụ CSS có thể thêm hiệu ứng vòng xoay, nhưng trạng thái quan trọng phải có văn bản trong HTML hoặc được cập nhật vào DOM:

~~~html
<p id="submission-status" role="status">Đang gửi đăng ký…</p>
~~~

Khi CSS không tải, câu này vẫn đọc được. Khi JavaScript không chạy, nên để **máy chủ trả một trang xác nhận** thay vì phụ thuộc vào một status element chỉ được cập nhật bằng script.

## 5. `role="status"`, `aria-live` và cập nhật dễ tiếp cận

Người dùng nhìn thấy thay đổi trên màn hình không đồng nghĩa người dùng trình đọc màn hình sẽ được thông báo. **Live region** hỗ trợ thông báo những thay đổi xảy ra sau khi tải trang.

~~~html
<!-- Vùng trạng thái hiện diện sẵn trong DOM -->
<p id="form-status" role="status"></p>
~~~

Sau đó mã có thể cập nhật:

~~~javascript
const formStatus = document.querySelector("#form-status");

if (formStatus) {
  formStatus.textContent = "Đang gửi dữ liệu…";
  // Sau phản hồi được máy chủ xác nhận:
  // formStatus.textContent = "Đăng ký đã được ghi nhận.";
}
~~~

`role="status"` có ngữ nghĩa vùng cập nhật **ít khẩn cấp**; thường bao hàm cơ chế `aria-live="polite"`, giúp công nghệ hỗ trợ thông báo khi thích hợp. Không cần vừa đặt `role="status"` vừa lặp lại nhiều thuộc tính ARIA chỉ để “cho chắc”.

**Live region nên tồn tại trong DOM trước khi cập nhật.** Nếu tạo phần tử mới rồi gắn role và chuỗi thông báo cùng lúc, hành vi thông báo có thể không ổn định ở một số cặp trình duyệt/trình đọc màn hình.

### Khi nào dùng `role="alert"`?

`role="alert"` là cơ chế có mức ưu tiên cao hơn, hữu ích cho một số thông báo cần chú ý ngay. Nhưng dùng alert cho mọi thay đổi như “Đang gửi…”, “Đã nhập ký tự”, “Đang kiểm tra…” có thể gây gián đoạn liên tục.

| Tình huống | Cách phản hồi thường phù hợp |
| --- | --- |
| Đang gửi trong nền | `role="status"` hoặc `aria-live="polite"`. |
| Thành công không điều hướng | Vùng status với thông điệp được xác nhận. |
| Lỗi nhập ở nhiều trường | Tổng hợp lỗi được **đưa focus** tới vị trí dễ nhận, kèm lỗi cụ thể tại trường. |
| Lỗi cần chú ý ngay mà không di chuyển focus | Có thể cân nhắc `role="alert"` sau khi kiểm thử. |
| Trang mới sau gửi hoặc redirect | Heading, nội dung trang và focus/điều hướng thông thường; không bắt buộc live region. |

Không nên đồng thời đưa focus vào một thông báo và bật `role="alert"` cho cùng nội dung nếu làm trình đọc màn hình **đọc lặp**. Chọn chiến lược thông báo dựa trên luồng tương tác thực tế, rồi kiểm thử trên công nghệ hỗ trợ mục tiêu.

### `aria-busy` không tự hiển thị tiến trình

Có thể đặt `aria-busy="true"` trong lúc vùng biểu mẫu đang cập nhật:

~~~html
<form id="busy-form" aria-busy="true">
  <!-- Đây là minh họa trạng thái, chưa phải biểu mẫu hoàn chỉnh. -->
</form>
~~~

`aria-busy` báo rằng một vùng đang được cập nhật; **không tự tạo chữ “Đang gửi” hoặc spinner**, và không thay thế thông báo có thể nhìn thấy. Nếu dùng nó, nhớ đưa về `false` hoặc xóa sau khi hoàn tất; giữ vùng status **ngoài phần đang bị đánh dấu busy** để công nghệ hỗ trợ có thể nhận thông báo kịp thời.

## 6. Chỉ báo thành công khi máy chủ đã xác nhận

Sau khi gửi thành công, thông báo nên trả lời:

1. **Tác vụ nào đã hoàn tất?** “Đăng ký buổi học đã được ghi nhận.”
2. **Có mã xác nhận hoặc trang chi tiết nào không?** Nếu máy chủ thực sự cấp mã, có thể hiển thị mã đó.
3. **Bước tiếp theo là gì?** “Kiểm tra lịch học trong tài khoản” hoặc “Email xác nhận sẽ được gửi” **chỉ khi hệ thống thật sự có tính năng đó**.

Một trang xác nhận HTML do máy chủ trả:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đã ghi nhận đăng ký</title>
  </head>
  <body>
    <main>
      <h1>Đăng ký đã được ghi nhận</h1>
      <p>Yêu cầu đăng ký của bạn đã được hệ thống tiếp nhận.</p>
      <p>
        <a href="/tai-khoan/dang-ky">
          Xem danh sách đăng ký trong tài khoản
        </a>
      </p>
    </main>
  </body>
</html>
~~~

Trong ví dụ, các đường dẫn là **minh họa**; máy chủ phải triển khai thật. Không viết “Đã thanh toán” nếu hệ thống mới chỉ **tiếp nhận yêu cầu thanh toán**, chưa xác nhận giao dịch hoàn tất. Hãy dùng đúng ngôn ngữ phản ánh trạng thái nghiệp vụ mà máy chủ có thể chứng minh.

### Xử lý nhiều bước không thể đánh đồng

| Hành động máy chủ | Thông điệp chính xác hơn |
| --- | --- |
| Chỉ tiếp nhận yêu cầu để xử lý sau | “Đã tiếp nhận yêu cầu. Kết quả sẽ được cập nhật sau.” |
| Tạo bản ghi đăng ký thành công | “Đăng ký đã được ghi nhận.” |
| Gửi email vào hàng đợi | “Yêu cầu gửi email đã được tiếp nhận.” — không hứa “Email đã đến hộp thư”. |
| Xác nhận thanh toán từ nguồn đáng tin cậy | “Thanh toán đã được xác nhận.” |
| Request được gửi nhưng chưa nhận response | “Chưa nhận được xác nhận.” — không nói thành công hoặc thất bại chắc chắn. |

Điều này rất quan trọng với các thao tác có hậu quả thực như mua hàng, đặt chỗ hoặc chuyển tiền: **trạng thái trình duyệt và trạng thái nghiệp vụ không phải lúc nào cũng đồng thời**.

## 7. Lỗi máy chủ không giống lỗi của từng trường nhập

Một trường `type="email"` có thể hợp lệ về cú pháp nhưng máy chủ vẫn từ chối do email đã được dùng, tài khoản thiếu quyền hoặc chỗ học đã hết.

| Nhóm lỗi | Ví dụ | Thông báo nên hướng tới |
| --- | --- | --- |
| **Dữ liệu một trường** | Email đã có trong hệ thống. | “Email này đã được sử dụng. Hãy dùng email khác hoặc đăng nhập.” nếu hệ thống thật cho phép. |
| **Dữ liệu liên trường** | Ngày kết thúc trước ngày bắt đầu. | “Ngày kết thúc phải sau hoặc bằng ngày bắt đầu.” |
| **Xung đột nghiệp vụ** | Buổi học vừa hết chỗ. | “Buổi học đã đủ chỗ. Hãy chọn lịch khác.” |
| **Chưa đăng nhập/thiếu quyền** | Phiên đăng nhập hết hạn hoặc không được phép đăng ký. | “Bạn cần đăng nhập lại” hoặc “Tài khoản không có quyền thực hiện thao tác.” |
| **Giới hạn yêu cầu** | Gửi quá nhiều lần. | “Bạn đã gửi quá nhiều yêu cầu. Hãy thử lại sau.” |
| **Sự cố phía máy chủ** | Dịch vụ tạm thời không xử lý được. | “Dịch vụ đang gặp sự cố. Hãy kiểm tra trạng thái trước khi thử lại.” |
| **Mất kết nối** | Trình duyệt không nhận được phản hồi. | “Không nhận được xác nhận. Kết quả có thể chưa rõ.” |

### HTTP status giúp phân loại nhưng không phải toàn bộ thông điệp

Một số mã HTTP thường gặp:

| Status | Ý nghĩa khái quát trong biểu mẫu | Phản hồi UI hợp lý |
| --- | --- | --- |
| `200 OK` | Server trả kết quả thành công theo hợp đồng. | Chỉ báo thành công nếu payload/trang thật sự xác nhận tác vụ. |
| `201 Created` | Tài nguyên đã được tạo. | Hiển thị xác nhận và cách xem tài nguyên nếu có. |
| `303 See Other` | Sau POST, hướng trình duyệt tới URL khác bằng GET. | Dùng trang xác nhận theo mô hình PRG. |
| `400 Bad Request` | Yêu cầu không hợp lệ. | Thông báo lỗi cụ thể nếu server cung cấp; không đổ lỗi chung chung. |
| `401 Unauthorized` | Chưa có thông tin xác thực hợp lệ. | Gợi ý đăng nhập lại theo luồng an toàn. |
| `403 Forbidden` | Máy chủ không cho phép thao tác. | Giải thích thiếu quyền nếu phù hợp, không tiết lộ chi tiết nhạy cảm. |
| `409 Conflict` | Xung đột với trạng thái hiện tại. | Thông báo lịch hết chỗ hoặc dữ liệu trùng nếu server xác nhận lý do. |
| `422 Unprocessable Content` | Cú pháp request đúng nhưng nội dung không được chấp nhận, thường dùng cho lỗi validation. | Liệt kê các trường cần sửa. |
| `429 Too Many Requests` | Quá giới hạn tần suất. | Hướng dẫn chờ và tôn trọng `Retry-After` khi được cung cấp. |
| `500 Internal Server Error` | Lỗi xử lý chung ở server. | Trạng thái không thành công hoặc chưa xác định theo hợp đồng; không lộ stack trace. |
| `503 Service Unavailable` | Dịch vụ tạm thời không khả dụng. | Giải thích bảo trì/quá tải nếu biết, cung cấp đường xử lý tiếp. |

**Đừng chỉ dựa vào số status để đoán chính xác lỗi trường nào.** Hợp đồng của ứng dụng phải nêu cấu trúc phản hồi, thông điệp an toàn được phép hiển thị và cách xử lý khi response không như dự kiến.

HTTP `200` cũng không đủ để tuyên bố “đã đăng ký” nếu API trả `{"ok":false}` hoặc chỉ xác nhận request đã được tiếp nhận để xử lý sau.

## 8. Thông báo lỗi có hai cấp: tổng quan và chi tiết tại trường

Khi biểu mẫu có nhiều trường sai, người dùng cần **biết có lỗi** và **biết sửa ở đâu**.

Một phản hồi HTML từ máy chủ có thể:

~~~html
<main>
  <h1>Đăng ký buổi học</h1>

  <section
    aria-labelledby="form-errors-heading"
    aria-describedby="form-errors-detail"
    tabindex="-1">
    <h2 id="form-errors-heading">Chưa thể gửi đăng ký</h2>
    <p id="form-errors-detail">
      Có 2 trường cần sửa. Hãy kiểm tra các thông báo bên dưới.
    </p>
    <ul>
      <li><a href="#full-name">Họ và tên không được để trống.</a></li>
      <li><a href="#email">Email này không được chấp nhận.</a></li>
    </ul>
  </section>

  <form action="/dang-ky" method="post">
    <div>
      <label for="full-name">Họ và tên</label>
      <input id="full-name"
             name="full_name"
             type="text"
             required
             aria-invalid="true"
             aria-describedby="name-error">
      <p id="name-error">Hãy nhập họ và tên.</p>
    </div>

    <div>
      <label for="email">Địa chỉ email</label>
      <input id="email"
             name="email"
             type="email"
             value="nguoi-dung@example.org"
             required
             aria-invalid="true"
             aria-describedby="email-error">
      <p id="email-error">
        Email này không được chấp nhận. Hãy kiểm tra lại hoặc dùng email khác.
      </p>
    </div>

    <button type="submit">Gửi lại đăng ký</button>
  </form>
</main>
~~~

Trong tình huống thực tế, máy chủ phải **escape dữ liệu người dùng** khi đưa trở lại thuộc tính `value` hoặc nội dung HTML; chuỗi email trên là dữ liệu minh họa. Nếu không thể tiết lộ lý do email bị từ chối vì bảo mật, hãy dùng lời giải thích đủ để người dùng xử lý nhưng không làm lộ thông tin tài khoản của người khác.

Vai trò các thành phần:

- **Tổng quan lỗi** nói có vấn đề gì và có thể chứa liên kết tới từng trường.
- **Lỗi cạnh trường** nói chính xác cách sửa.
- `aria-invalid="true"` đánh dấu trường hiện đã được xác nhận sai.
- `aria-describedby="email-error"` gắn thông báo với trường để công nghệ hỗ trợ có thể đọc.
- `tabindex="-1"` cho phép script **đưa focus tới phần tổng quan** khi cần, nhưng không tự thêm một điểm dừng Tab thường xuyên.
- Tên trường và lỗi nằm trong **HTML thật**, không chỉ là chữ do CSS tạo.

### Không đặt mọi trường vào trạng thái lỗi ngay khi tải

Nếu chưa gửi hoặc chưa kiểm tra, không nên gắn `aria-invalid="true"` một cách thường trực. Khi người dùng sửa xong, trạng thái ARIA và thông báo phải được cập nhật cùng với giá trị thực tế; đừng để trường đã hợp lệ nhưng vẫn thông báo “Sai”.

### Lỗi có thể cần giữ thông tin đã nhập

Khi một trường sai, đừng xóa toàn bộ biểu mẫu, buộc người dùng nhập lại từ đầu. Giữ các giá trị không nhạy cảm và hợp lệ khi phù hợp, nhưng **không tự đổ lại mật khẩu, mã OTP, thông tin thẻ hoặc bí mật** vào HTML trả về.

## 9. Luồng không JavaScript: máy chủ trả trang lỗi hoặc trang xác nhận

Với form HTML gốc:

~~~html
<form action="/dang-ky" method="post">
  <!-- label, input có name, các thông báo và button -->
</form>
~~~

Trình duyệt thực hiện gửi POST theo quy tắc biểu mẫu. Máy chủ có thể:

1. **Kiểm tra dữ liệu** và trả trang HTML hiển thị lỗi, ví dụ HTTP `422`, với nội dung đã nhập được giữ an toàn.
2. **Xử lý thành công** và trả trang xác nhận hoặc chuyển hướng đến trang xác nhận.
3. **Thông báo sự cố** qua một trang lỗi HTML phù hợp, không để trình duyệt chỉ hiện trang trống.

Không cần JavaScript để máy chủ trả trạng thái đúng và người dùng đọc được bằng trình duyệt.

### POST/Redirect/GET (PRG) giúp giảm gửi lại khi tải lại trang

Một luồng phổ biến sau khi POST thành công:

~~~text
Người dùng gửi biểu mẫu
    POST /dang-ky
        |
        v
Máy chủ kiểm tra và ghi nhận đăng ký
        |
        v
HTTP 303 See Other
Location: /dang-ky/thanh-cong
        |
        v
Trình duyệt GET /dang-ky/thanh-cong
        |
        v
Trang HTML "Đăng ký đã được ghi nhận"
~~~

Phản hồi HTTP minh họa:

~~~http
HTTP/1.1 303 See Other
Location: /dang-ky/thanh-cong
~~~

`303` sau POST hướng trình duyệt **dùng GET** đến trang xác nhận. Nhờ đó, tải lại trang xác nhận thông thường không yêu cầu gửi lại chính request POST. **PRG không bảo đảm ngăn mọi bản ghi trùng**: người dùng vẫn có thể bấm gửi nhiều lần hoặc hai request tới máy chủ trước khi redirect hoàn tất.

Với tác vụ có hậu quả lớn, máy chủ cần cơ chế chống trùng/đảm bảo tính lặp an toàn phù hợp, ví dụ **khóa idempotency**, ràng buộc duy nhất hoặc kiểm tra trạng thái giao dịch.

### Lỗi dữ liệu không nhất thiết redirect

Khi trường sai, máy chủ có thể trả lại **trang HTML có form và lỗi**, giữ những giá trị cần thiết để sửa. Không bắt buộc redirect qua trang lỗi chung khiến người dùng mất toàn bộ dữ liệu.

Khi ứng dụng có nhiều người dùng hoặc có dữ liệu cá nhân, đường dẫn xác nhận và thông tin hiện trên trang xác nhận phải được bảo vệ truy cập đúng cách; **không đưa bí mật vào URL xác nhận**.

## 10. Luồng có JavaScript: nâng cao trải nghiệm nhưng giữ form gốc

JavaScript có thể làm cho biểu mẫu **không chuyển trang** sau mỗi lần gửi, cho phép thông báo “Đang gửi” và lỗi cạnh trường ngay tại chỗ. Đây là *progressive enhancement* nếu:

- HTML vẫn có `action`, `method`, các trường `name` và nút `submit` thật.
- Máy chủ vẫn xử lý được form khi JavaScript không chạy.
- Script chỉ **chặn hành vi gửi mặc định khi nó thật sự đảm nhận luồng gửi thay thế**.
- Phản hồi từ máy chủ có hợp đồng rõ ràng: thành công, lỗi dữ liệu, xung đột và lỗi hệ thống.

### Hợp đồng phản hồi minh họa

Giả sử máy chủ `POST /dang-ky` hỗ trợ:

- **Trình duyệt gửi HTML thường:** phản hồi trang lỗi hoặc dùng PRG đến trang thành công.
- **JavaScript gửi với `Accept: application/json`:** phản hồi JSON, không trả HTML bất ngờ.

Thành công (ví dụ HTTP `201 Created`):

~~~json
{
  "ok": true,
  "message": "Đăng ký đã được ghi nhận."
}
~~~

Sai dữ liệu (ví dụ HTTP `422 Unprocessable Content`):

~~~json
{
  "ok": false,
  "message": "Vui lòng sửa các trường được đánh dấu.",
  "fieldErrors": {
    "email": "Địa chỉ email không được chấp nhận."
  }
}
~~~

Xung đột nghiệp vụ (ví dụ HTTP `409 Conflict`):

~~~json
{
  "ok": false,
  "message": "Buổi học đã đủ chỗ. Hãy chọn lịch khác."
}
~~~

Đây chỉ là **hợp đồng ví dụ do chúng ta đặt ra**, không phải định dạng JSON mặc định của HTML hoặc mọi API. Muốn mã minh họa sau đây hoạt động, máy chủ phải **triển khai đúng các trường và status** theo hợp đồng. Nếu máy chủ chỉ biết trả HTML, đừng mặc định `response.json()` sẽ thành công.

## 11. Ví dụ đầy đủ: HTML có status, lỗi tổng quan và lỗi từng trường

Phần HTML sau là cấu trúc của trang đăng ký:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký buổi học HTML</title>
    <script src="/assets/registration.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Đăng ký buổi học HTML</h1>
      <p>Điền họ và tên cùng email để gửi yêu cầu đăng ký.</p>

      <section
        id="form-error-summary"
        aria-labelledby="form-errors-title"
        aria-describedby="form-errors-text"
        tabindex="-1"
        hidden>
        <h2 id="form-errors-title">Chưa thể gửi đăng ký</h2>
        <p id="form-errors-text"></p>
      </section>

      <form id="registration-form" action="/dang-ky" method="post">
        <div>
          <label for="registration-name">Họ và tên</label>
          <input id="registration-name"
                 name="full_name"
                 type="text"
                 autocomplete="name"
                 aria-describedby="name-error"
                 required>
          <p id="name-error"></p>
        </div>

        <div>
          <label for="registration-email">Địa chỉ email</label>
          <input id="registration-email"
                 name="email"
                 type="email"
                 autocomplete="email"
                 aria-describedby="email-error"
                 required>
          <p id="email-error"></p>
        </div>

        <!-- Khi máy chủ cần CSRF token, nó phải chèn và kiểm tra
             một token thật trong form; không dùng token cố định. -->
        <button id="registration-submit" type="submit">
          Gửi đăng ký
        </button>
      </form>

      <!-- Vùng này nằm ngoài form để còn thông báo khi form aria-busy. -->
      <p id="registration-status" role="status"></p>
    </main>
  </body>
</html>
~~~

**Khi JavaScript không chạy:** các trường và nút vẫn gửi POST đến `/dang-ky`, máy chủ phải trả HTML hoặc redirect phù hợp. `registration-status` đang rỗng và không làm ảnh hưởng việc gửi form gốc.

**Khi JavaScript chạy:** script có thể chặn submit, gọi `fetch()` rồi cập nhật hai vùng `status` và `form-error-summary`. Vùng tổng quan lỗi có `hidden` ban đầu; mã phải bỏ `hidden` trước khi đưa focus vào đó.

### Mã JavaScript minh họa: nhận biết trạng thái thật

Tệp `/assets/registration.js` có thể chứa logic sau:

~~~javascript
const form = document.querySelector("#registration-form");
const submitButton = document.querySelector("#registration-submit");
const status = document.querySelector("#registration-status");
const summary = document.querySelector("#form-error-summary");
const summaryText = document.querySelector("#form-errors-text");

const knownFields = {
  full_name: {
    input: document.querySelector("#registration-name"),
    error: document.querySelector("#name-error")
  },
  email: {
    input: document.querySelector("#registration-email"),
    error: document.querySelector("#email-error")
  }
};

if (
  form && submitButton && status && summary && summaryText &&
  knownFields.full_name.input && knownFields.full_name.error &&
  knownFields.email.input && knownFields.email.error &&
  typeof fetch === "function"
) {
  let inFlight = false;

  function clearErrors() {
    summary.hidden = true;
    summaryText.textContent = "";

    for (const field of Object.values(knownFields)) {
      field.input.removeAttribute("aria-invalid");
      field.error.textContent = "";
    }
  }

  function showError(message, fieldErrors = {}) {
    status.textContent = "";

    for (const [name, field] of Object.entries(knownFields)) {
      const fieldMessage = fieldErrors?.[name];
      if (typeof fieldMessage === "string" && fieldMessage !== "") {
        field.input.setAttribute("aria-invalid", "true");
        field.error.textContent = fieldMessage;
      }
    }

    summaryText.textContent = message;
    summary.hidden = false;
    summary.focus();
  }

  form.addEventListener("submit", async (event) => {
    // Submit chỉ đến đây sau bước constraint validation gốc,
    // trừ khi cơ chế validation mặc định đã bị tắt.
    event.preventDefault();
    if (inFlight) return;

    inFlight = true;
    clearErrors();

    // Giữ nút nhận focus; aria-disabled không tự chặn click.
    // Biến inFlight phía trên mới ngăn yêu cầu lặp ở client.
    submitButton.setAttribute("aria-disabled", "true");
    form.setAttribute("aria-busy", "true");
    status.textContent = "Đang gửi đăng ký…";

    // Lấy dữ liệu trước khi vô hiệu hóa điều khiển nếu sau này
    // giao diện đổi sang disabled thật.
    const body = new FormData(form);

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body,
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });

      const contentType = response.headers.get("content-type") || "";
      if (!contentType.includes("application/json")) {
        throw new Error("Unexpected response format");
      }

      const data = await response.json();
      if (!data || typeof data !== "object") {
        throw new Error("Invalid response");
      }

      if (response.ok && data.ok === true) {
        status.textContent =
          typeof data.message === "string" && data.message
            ? data.message
            : "Đăng ký đã được ghi nhận.";
        // Chỉ hiển thị thành công sau phản hồi hợp lệ của máy chủ.
        return;
      }

      const fallbackMessage =
        response.status === 422
          ? "Dữ liệu chưa hợp lệ. Hãy sửa các trường được đánh dấu."
          : response.status === 409
          ? "Yêu cầu xung đột với trạng thái hiện tại. Hãy kiểm tra lại."
          : response.status === 429
          ? "Bạn đã gửi quá nhiều yêu cầu. Hãy thử lại sau."
          : "Chưa thể hoàn tất yêu cầu. Hãy kiểm tra trạng thái.";

      const message =
        typeof data.message === "string" && data.message
          ? data.message
          : fallbackMessage;

      showError(
        message,
        response.status === 422 &&
        data.fieldErrors &&
        typeof data.fieldErrors === "object"
          ? data.fieldErrors
          : {}
      );
    } catch (error) {
      console.error("Không nhận được phản hồi mong đợi:", error);
      showError(
        "Không nhận được xác nhận đáng tin cậy. " +
        "Hãy kiểm tra tình trạng đăng ký trước khi gửi lại."
      );
    } finally {
      inFlight = false;
      submitButton.removeAttribute("aria-disabled");
      form.removeAttribute("aria-busy");
    }
  });
}
~~~

Các điểm cần hiểu trong ví dụ:

1. **HTML vẫn có tuyến gửi POST.** Nếu tệp JavaScript không tải, trình duyệt gửi form như bình thường.
2. **`event.preventDefault()` chỉ xảy ra trong listener thực sự được cài đặt.** Nếu script lỗi trước khi đăng ký listener, form vẫn giữ hành vi native.
3. **`inFlight`** giảm nguy cơ gửi hai request đồng thời từ cùng một trang; **không thay thế bảo vệ trùng ở máy chủ**.
4. **`aria-disabled="true"` không tự vô hiệu hóa nút.** Nó thông báo trạng thái cho công nghệ hỗ trợ và giữ focus; mã `inFlight` quyết định có bỏ qua yêu cầu lặp hay không.
5. **`FormData(form)`** lấy các trường thành công theo quy tắc biểu mẫu. Không tự đặt header `Content-Type: multipart/form-data`: trình duyệt cần tự thêm boundary khi gửi `FormData`.
6. **`response.ok`** phản ánh status HTTP thuộc nhóm thành công; payload `data.ok` còn xác nhận trạng thái nghiệp vụ theo **hợp đồng ví dụ**.
7. **`fetch()` không tự reject đối với HTTP 422/500.** Mã phải kiểm tra `response.ok` hoặc `response.status`; `catch` dành cho lỗi mạng, lỗi phân tích JSON hoặc tình huống bất ngờ khác.
8. **`textContent`** hiển thị thông điệp dạng chữ, không diễn giải chuỗi trả về từ máy chủ thành HTML. Nếu muốn đưa liên kết trong thông báo, tạo phần tử DOM an toàn và kiểm tra URL.
9. **Focus tới tổng quan lỗi** giúp người dùng bàn phím nhận ra có vấn đề; lỗi cạnh trường được gắn với `aria-describedby`.
10. **Vùng `role="status"` đã tồn tại trước khi cập nhật** để tăng khả năng thông báo các trạng thái chờ/thành công.

### Giới hạn của ví dụ

- Đây là **mẫu nâng cao giả định cùng origin**, một nút submit và máy chủ có hợp đồng JSON đúng như trên; không phải thư viện gửi form dùng được với mọi API.
- Nếu request đã được máy chủ xử lý nhưng response bị mất, `catch` **không biết chắc yêu cầu thành công hay thất bại**. Vì thế mã thông báo **“chưa nhận được xác nhận”**, không nói “server không nhận được request”.
- Nếu server trả HTML sau khi xử lý thành công dù phía JS yêu cầu JSON, mã có thể báo không nhận được xác nhận; cần sửa **hợp đồng phản hồi**, không xóa kiểm tra và giả định đã thành công.
- Với nhiều nút submit, file upload, redirect đăng nhập hoặc workflow nhiều bước, mã cần xử lý thêm `event.submitter`, enctype, phân quyền, token CSRF và các quy tắc nghiệp vụ.
- Mã không tự đưa focus tới trường sai đầu tiên; các liên kết trong tổng quan lỗi hoặc nút “Đến trường lỗi” có thể giúp người dùng di chuyển nhanh nếu biểu mẫu dài.
- Với tác vụ có ảnh hưởng cao, **không khuyến khích bấm lại ngay khi kết quả chưa rõ**; cần trang kiểm tra trạng thái hoặc cơ chế idempotency ở máy chủ.

## 12. Tránh gửi trùng: giao diện chỉ là một lớp bảo vệ

Người dùng có thể bấm nút hai lần vì không thấy phản hồi, mạng chậm hoặc nghĩ lần trước chưa gửi. Hai request có thể tới máy chủ gần như cùng lúc.

### Làm gì ở giao diện?

- Hiển thị **“Đang gửi…”** ngay sau khi bắt đầu yêu cầu.
- Tránh tạo nhiều request đồng thời trong cùng một luồng bằng cờ `inFlight`.
- Có thể tạm vô hiệu hóa nút gửi hoặc dùng `aria-disabled` cùng logic chặn click và bàn phím.
- Không xóa dữ liệu ngay trước khi biết kết quả; nếu lỗi, người dùng còn nội dung để sửa.
- Khi kết quả chưa rõ, hướng dẫn **kiểm tra tình trạng** thay vì tự động gửi lại vô hạn.

Nếu dùng thuộc tính `disabled` trên nút:

~~~javascript
const submitButton = document.querySelector("#registration-submit");

if (submitButton) {
  submitButton.disabled = true;
  // Khi xử lý xong:
  // submitButton.disabled = false;
}
~~~

Nút bị disable thật **không còn kích hoạt và có thể không giữ focus như trước**, nên cần kiểm thử trải nghiệm bàn phím. Hơn nữa, **điều khiển disabled không được gửi trong form**; nếu disable trường dữ liệu trước khi tạo `FormData`, bạn có thể vô tình làm mất giá trị cần gửi. Ví dụ chính dùng `aria-disabled` kết hợp `inFlight` để giữ nút có thể nhận focus và chỉ vô hiệu hóa logic gửi lặp.

### Máy chủ mới là nơi quyết định không tạo trùng

Với đăng ký, thanh toán, đặt hàng hoặc đặt chỗ:

1. Xác định hành động nào cần **idempotency** hoặc ràng buộc duy nhất.
2. Cấp một **khóa yêu cầu duy nhất** phù hợp với luồng và kiểm tra nó phía máy chủ.
3. Nếu cùng yêu cầu được gửi lại với cùng khóa, máy chủ cần xử lý theo hợp đồng đã thiết kế, không tạo nhiều kết quả độc lập.
4. Ghi nhận kết quả giao dịch theo cơ chế đáng tin cậy và cung cấp cách tra cứu trạng thái.

Một nút JS bị khóa trong một tab **không ngăn được** request từ tab khác, reload hoặc công cụ ngoài. PRG giúp giảm gửi lại khi refresh, nhưng cũng **không thay thế idempotency** ở máy chủ.

## 13. Lỗi mạng khác lỗi máy chủ: đừng đoán kết quả

Giả sử người dùng bấm “Đặt chỗ”. Máy chủ đã ghi nhận chỗ nhưng response bị mất khi mạng ngắt. Trình duyệt chỉ thấy một lỗi kết nối.

**Thông báo sai:**

> Đặt chỗ thất bại. Bấm lại để thử.

**Thông báo an toàn hơn:**

> Chưa nhận được xác nhận đặt chỗ. Hãy kiểm tra danh sách đặt chỗ trước khi gửi lại.

Vấn đề là client **không biết yêu cầu đã được thực hiện hay chưa**. Với các tác vụ nhạy cảm, tự động retry không có cơ chế chống trùng có thể gây giao dịch kép.

### Các trường hợp cần kiểm thử riêng

| Trường hợp | Điều client biết | Cách phản hồi |
| --- | --- | --- |
| HTTP 422 + JSON hợp lệ | Server từ chối dữ liệu theo hợp đồng. | Hiển thị lỗi cụ thể và cho sửa trường. |
| HTTP 409 + JSON hợp lệ | Có xung đột nghiệp vụ được thông báo. | Giải thích cách chọn phương án khác. |
| HTTP 500 + trang HTML lỗi | Server có phản hồi nhưng không đúng định dạng JSON mong đợi. | Không báo thành công; cung cấp lỗi chung và cách kiểm tra trạng thái. |
| `fetch()` reject vì mất kết nối | Không nhận được phản hồi đáng tin. | Nói kết quả **chưa rõ**, không khẳng định request chưa tới máy chủ. |
| Người dùng chuyển trang khi đang gửi | Yêu cầu có thể bị gián đoạn hoặc vẫn được xử lý. | Không dựa vào tab hiện tại như nguồn xác nhận duy nhất. |
| Server trả 202 Accepted | Server đã tiếp nhận để xử lý tiếp, chưa nhất thiết hoàn tất. | “Đã tiếp nhận, đang xử lý”; cung cấp cơ chế theo dõi kết quả. |

### Thời gian chờ và hủy yêu cầu

Một ứng dụng có thể dùng `AbortController` hoặc cơ chế timeout để dừng **việc chờ** phía client, nhưng hủy `fetch()` **không chứng minh** máy chủ chưa xử lý request. Với các thao tác ghi dữ liệu, việc retry phải dựa trên cơ chế định danh/idempotency và kiểm tra trạng thái.

Không tự hứa một mốc thời gian như “Hệ thống chắc chắn sẽ hoàn tất sau 5 giây” nếu sản phẩm không có bảo đảm đó. Thay vào đó, dùng câu có thể kiểm chứng: “Đang chờ xác nhận từ máy chủ…” hoặc “Chưa nhận được xác nhận, vui lòng kiểm tra trạng thái”.

## 14. Khi nào chuyển trang, khi nào giữ người dùng ở form?

Hai thiết kế có thể đều đúng tùy nhu cầu:

| Tiêu chí | HTML POST + trang xác nhận/redirect | Fetch + thông báo tại chỗ |
| --- | --- | --- |
| **JavaScript bắt buộc** | Không. | Có, nhưng có thể nâng cao trên form gốc. |
| **Xử lý nhiều trạng thái** | Máy chủ trả HTML cho mỗi trạng thái. | JS đọc response và cập nhật DOM. |
| **Focus sau kết quả** | Người dùng đến tài liệu/trang mới với heading rõ. | Cần tự quản lý thông báo live region hoặc focus. |
| **Giữ dữ liệu khi lỗi** | Máy chủ phải render lại an toàn. | Có thể giữ các ô hiện tại và hiển thị lỗi động. |
| **Tránh refresh POST** | Dùng PRG 303 sau thành công. | Thường không có POST navigation, nhưng vẫn cần chống request trùng. |
| **Khi script lỗi** | Vẫn gửi được. | Chỉ ổn nếu form có action/method và script không vô hiệu hóa nền tảng. |

Không có yêu cầu rằng mọi biểu mẫu đều phải dùng AJAX/fetch. Một biểu mẫu HTML gốc, phản hồi HTML rõ và PRG đúng thường là phương án đơn giản, ổn định và dễ tiếp cận.

### Tránh cách xây form chỉ hoạt động khi click

~~~html
<!-- Không phải form có hành vi submit gốc -->
<div class="send-button" onclick="sendRegistration()">
  Gửi đăng ký
</div>
~~~

Mẫu này thiếu ngữ nghĩa button/submit, không có đường dẫn gửi HTML gốc và dễ hỏng khi JS không tải. Thay bằng:

~~~html
<form action="/dang-ky" method="post">
  <!-- Các label và input có name -->
  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Nếu muốn script tăng cường, gắn listener vào sự kiện `submit` của form để bao quát cả thao tác bằng bàn phím hoặc người dùng gửi từ điều khiển, không chỉ `click` trên một nút cụ thể.

## 15. Nội dung thông báo: rõ ràng, chính xác và tôn trọng quyền riêng tư

Thông báo tốt phải hữu ích **mà không tiết lộ dữ liệu nhạy cảm hoặc chi tiết nội bộ không cần thiết**.

| Thông báo kém | Vấn đề | Thông báo nên cân nhắc |
| --- | --- | --- |
| “Lỗi!” | Không biết lỗi gì, phải làm gì. | “Chưa thể gửi đăng ký. Hãy kiểm tra trường email.” |
| “Đã gửi thành công” ngay khi click | Chưa có phản hồi từ server. | “Đang gửi…” → chỉ báo thành công sau xác nhận. |
| “Lỗi 500 ở UserService.java:82” | Lộ chi tiết nội bộ, không hữu ích. | “Dịch vụ đang gặp sự cố. Hãy kiểm tra trạng thái yêu cầu.” |
| “Email sai” | Không nói vì sao hoặc cách sửa. | “Hãy nhập địa chỉ email theo định dạng tên@miền.” khi đúng lỗi cú pháp. |
| “Bạn bị chặn” | Có thể gây hiểu sai với lỗi 429 tạm thời. | “Bạn đã gửi quá nhiều yêu cầu. Hãy thử lại sau.” |
| “Giao dịch thất bại chắc chắn” khi mất mạng | Không có bằng chứng. | “Chưa nhận được xác nhận. Kiểm tra lịch sử giao dịch.” |
| Đổi viền input sang đỏ, không có chữ | Người dùng có thể không nhận ra. | Thêm lời lỗi và liên kết với trường bằng `aria-describedby`. |

### Không phản chiếu lỗi kỹ thuật từ máy chủ nguyên dạng

Phản hồi lỗi nên cung cấp **mã lỗi nội bộ cho log** và **thông điệp công khai được phép hiển thị** theo hợp đồng, thay vì trực tiếp đẩy stack trace, SQL query, token, đường dẫn bí mật hoặc dữ liệu của tài khoản khác ra giao diện.

Trong JavaScript, dùng `textContent` để đưa thông điệp dạng văn bản vào DOM, không ghép trực tiếp chuỗi từ server vào `innerHTML` nếu không có quy trình xử lý an toàn. Trong HTML do server render, **escape dữ liệu** khi đưa lại tên, email hoặc nội dung người dùng đã nhập.

### Thông báo thành công có thể cần một điểm xác minh

Nếu máy chủ có trang “Danh sách đăng ký”, hãy liên kết:

~~~html
<p>Đăng ký đã được ghi nhận.</p>
<a href="/tai-khoan/dang-ky">
  Xem đăng ký của tôi
</a>
~~~

Không đưa link này nếu sản phẩm không có trang tương ứng. Với gửi email hoặc các tác vụ bất đồng bộ, chỉ hứa những bước tiếp theo mà hệ thống thật sự hỗ trợ.

## 16. Khả năng tiếp cận: chữ hiển thị, focus và các trường lỗi

Để kiểm tra một luồng gửi biểu mẫu với công nghệ hỗ trợ, hãy xem từng lớp:

1. **Tên điều khiển:** nhãn gắn với ô nhập bằng `for`/`id`; nút có chữ rõ.
2. **Gợi ý:** định dạng, trường bắt buộc, giới hạn được giải thích trước khi gửi; không chỉ một dấu `*` không chú giải.
3. **Lỗi cụ thể:** `aria-invalid="true"` khi trường thực sự sai; `aria-describedby` trỏ đến thông báo lỗi có chữ.
4. **Lỗi tổng quan:** đặt ở gần đầu form, có tiêu đề và có thể đưa focus tới khi phát sinh lỗi sau submit.
5. **Đang gửi:** thông báo chữ trong một vùng `role="status"` hiện diện sẵn.
6. **Thành công:** công bố xác nhận khi server thực sự xác nhận; có thể dùng live region hoặc trang heading xác nhận.
7. **Không gửi trùng:** nút còn nhận biết được đang bận; không âm thầm bỏ qua click mà không có phản hồi.

### Focus sau khi có lỗi

Với form dài, khi submit trả nhiều lỗi:

- Bỏ `hidden` của vùng tổng quan.
- Điền nội dung “Có 3 trường cần sửa”.
- Đưa focus đến tổng quan `tabindex="-1"`, hoặc thiết kế danh sách lỗi liên kết tới các trường.
- Bảo đảm người dùng có thể Tab/Shift+Tab tiếp tục tới đúng trường để sửa.
- Không đồng thời dùng alert có mức ưu tiên cao và focus tới cùng một đoạn nếu gây đọc lặp.

Nếu server trả **toàn trang HTML mới**, không nhất thiết cần JavaScript để quản lý focus theo kiểu ứng dụng một trang. Hãy đặt heading/tổng quan rõ ở vị trí dễ gặp và kiểm tra hành vi của trình duyệt, trình đọc màn hình.

### Live region không phải thay thế thông điệp hiển thị

Một số thiết kế đặt `aria-live` trên vùng rỗng nhưng chỉ vẽ spinner bằng CSS. Người dùng không thấy và không nghe thông tin có nghĩa. Hãy dùng **văn bản thật**, ví dụ:

~~~html
<p role="status" id="save-status">Đang lưu thông tin…</p>
~~~

Không cần nhồi mọi trạng thái vào `aria-label` của nút thay vì cập nhật văn bản nhìn thấy, vì người dùng bằng mắt cũng cần hiểu trạng thái.

## 17. Máy chủ: xác thực, giao dịch và phản hồi có thể tin cậy

Một kết quả “thành công” đáng tin phụ thuộc nhiều hơn phần giao diện:

- **Kiểm tra đầu vào:** bắt buộc, kiểu dữ liệu, giới hạn, quy tắc liên trường, quyền thực hiện.
- **Xử lý nghiệp vụ:** kiểm tra còn chỗ, trạng thái đơn hàng, tài nguyên đã tồn tại hoặc token hợp lệ.
- **Bảo đảm giao dịch:** khi cần, dùng transaction/ràng buộc duy nhất/idempotency để tránh một thao tác tạo nhiều bản ghi.
- **Phản hồi có hợp đồng:** status HTTP, mã lỗi công khai, thông điệp an toàn, tên trường tương ứng.
- **Giữ thông tin khi lỗi:** trả các giá trị không nhạy cảm đã nhập, không trả lại mật khẩu hoặc bí mật.
- **Ghi log an toàn:** liên kết request với chẩn đoán phía server mà không tiết lộ dữ liệu nhạy cảm cho người dùng.
- **Bảo vệ CSRF khi áp dụng:** token hoặc biện pháp phù hợp theo mô hình xác thực; đừng tắt bảo vệ chỉ vì `fetch()` gửi cùng origin.
- **HTTPS và phân quyền:** POST không thay thế bảo mật truyền tải hoặc kiểm tra người được phép gửi.

### Hợp đồng giữa client và server phải thống nhất

Một lỗi phổ biến là frontend nghĩ server luôn trả JSON, còn server trả một trang HTML login vì phiên đăng nhập hết hạn. Khi đó `response.json()` thất bại. Thay vì mặc định dữ liệu đã lưu:

1. Kiểm tra `Content-Type` và status.
2. Nếu nhận HTML không mong đợi, không tự kết luận tác vụ thành công.
3. Thiết kế response dành cho API rõ ràng (ví dụ JSON `401`) và luồng đăng nhập lại phù hợp.
4. Khi nhận HTTP `202`, hiển thị **đã tiếp nhận/đang xử lý** và đường theo dõi, không tự biến thành “đã hoàn tất”.

Mã ví dụ trên chủ động từ chối phản hồi không phải JSON để tránh **khẳng định sai**, nhưng ứng dụng thật cần một luồng phục hồi rõ khi session hết hạn hoặc server gửi nội dung khác hợp đồng.

## 18. Kiểm thử các trạng thái bằng DevTools và trình đọc màn hình

Chỉ thử luồng thành công là chưa đủ. Hãy kiểm tra toàn bộ đường đi:

| Ca kiểm thử | Cách tạo tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Trường bắt buộc trống** | Để trống rồi submit. | Trình duyệt/ứng dụng chỉ rõ trường cần nhập; không gửi request nghiệp vụ sai. |
| **Email sai cú pháp** | Nhập chuỗi không phải email hợp lệ. | Thông báo rõ và có thể sửa. |
| **Sai quy tắc máy chủ** | Dùng email/giá trị mà nghiệp vụ từ chối trong môi trường thử. | Lỗi server được gắn đúng trường, không báo thành công. |
| **HTTP 409** | Giả lập xung đột (hết chỗ/trùng bản ghi). | Thông báo chính xác và hành động tiếp. |
| **HTTP 429** | Thử giới hạn trong môi trường được phép. | Báo cần chờ, không gửi lặp liên tục. |
| **HTTP 500/503** | Dùng môi trường thử với lỗi giả lập. | Không khẳng định thành công; giữ dữ liệu và đưa hướng xử lý. |
| **Mạng chậm** | DevTools Network throttling. | “Đang gửi…” xuất hiện, giao diện không im lặng. |
| **Mất kết nối giữa chừng** | Offline/chặn request khi đang gửi. | “Chưa nhận được xác nhận”, không mặc định server chưa xử lý. |
| **Bấm gửi liên tiếp** | Bấm nhanh hai lần. | Client tránh request lặp trong cùng luồng; server cũng chống trùng khi cần. |
| **JavaScript bị tắt** | Disable JS rồi gửi form. | Form native POST và server trả HTML/redirect đúng. |
| **CSS không tải** | Chặn stylesheet. | Nhãn, lỗi, thông báo và nút vẫn đọc được. |
| **Trình đọc màn hình** | Điều hướng qua form, gây lỗi/thành công. | Nhãn, trạng thái, lỗi tổng quan và lỗi từng trường được thông báo hợp lý, không lặp quá mức. |
| **Tải lại sau thành công** | Reload trang xác nhận. | PRG tránh gửi lại POST vì refresh; server vẫn có bảo vệ nghiệp vụ. |

### Xem request và response bằng Developer Tools

Mở **Network**, gửi thử và quan sát:

- Request sử dụng `POST` hay `GET`? URL có lộ dữ liệu không nên xuất hiện trên URL không?
- Server trả status bao nhiêu? `Content-Type` là HTML hay JSON?
- Khi dữ liệu sai, server có trả thông điệp/fieldErrors đúng cấu trúc hợp đồng không?
- Khi server thành công, có redirect `303` hoặc JSON xác nhận thật không?
- Nếu mất mạng, browser có phân biệt được response lỗi và kết quả chưa rõ không?
- Với tác vụ ghi dữ liệu, khi hai request trùng xuất hiện, server có tạo trùng bản ghi không?

**Cẩn trọng quyền riêng tư:** DevTools có thể hiển thị email, token, cookie và dữ liệu POST. Khi chụp màn hình log hoặc chia sẻ lỗi, cần che thông tin nhạy cảm và tránh sao chép request thực của người dùng vào tài liệu công khai.

### Xác minh DOM và vùng trạng thái

Với giao diện có fetch:

1. Tìm `registration-status` trong **Elements**. Xác nhận nó tồn tại trước khi submit.
2. Khi đang gửi, quan sát `textContent` cập nhật thành “Đang gửi…”.
3. Khi 422, tổng quan lỗi hết `hidden`, trường sai có `aria-invalid="true"` và `aria-describedby` trỏ đúng ID của đoạn lỗi.
4. Khi sửa/gửi lại, xác nhận lỗi cũ được dọn dẹp hợp lý.
5. Khi thành công, xác nhận thông báo chỉ xuất hiện sau response theo hợp đồng.
6. Khi xảy ra lỗi, focus đến nơi người dùng cần chú ý, đồng thời còn khả năng quay lại trường nhập.

Nếu lỗi chỉ xuất hiện bằng CSS `::after` hoặc chỉ màu đỏ, khi CSS không tải **không còn thông báo thật**; hãy đưa nội dung lỗi vào HTML/DOM.

## 19. Những lỗi thiết kế thường gặp

| Sai lầm | Tác động | Cách sửa |
| --- | --- | --- |
| Báo “Thành công” ngay trong sự kiện `click`. | Có thể lừa người dùng khi server chưa xử lý. | Chờ xác nhận thật từ phản hồi hoặc trang server. |
| Không có trạng thái “Đang gửi”. | Người dùng tưởng không có phản hồi và bấm lại. | Hiển thị trạng thái bằng chữ; thông báo qua live region khi cần. |
| `fetch()` chỉ có `catch` mà không kiểm tra `response.ok`. | HTTP 422/500 vẫn được xử lý như thành công. | Kiểm tra status và payload theo hợp đồng. |
| Tự gọi `response.json()` cho mọi response. | Response HTML/redirect có thể gây lỗi phân tích. | Thỏa thuận format, kiểm tra Content-Type và xử lý ngoại lệ. |
| Dùng `role="alert"` cho mọi trạng thái. | Trình đọc màn hình bị gián đoạn. | Dùng status lịch sự cho trạng thái thường, tập trung lỗi có chủ đích. |
| Chỉ đổi màu viền khi có lỗi. | Người dùng có thể không hiểu lý do sai. | Có văn bản lỗi và quan hệ `aria-describedby`. |
| Gắn `aria-invalid="true"` cho mọi trường từ đầu. | Công nghệ hỗ trợ nhận cảnh báo sai. | Chỉ gắn khi có lỗi xác định; dọn trạng thái khi sửa. |
| Lỗi tổng quan không có cách tìm trường sai. | Người dùng phải dò từng ô. | Thêm liên kết đến trường hoặc focus/định hướng rõ. |
| Xóa mọi dữ liệu sau khi server từ chối một trường. | Người dùng phải nhập lại, tăng nguy cơ bỏ cuộc. | Giữ giá trị an toàn, không phản chiếu bí mật. |
| Disable các input trước khi tạo `FormData`. | Trường disabled không được gửi. | Tạo FormData trước hoặc chỉ chặn gửi lặp mà không disable trường. |
| Dùng `aria-disabled` mà nghĩ nó tự chặn click. | Vẫn có thể gửi nhiều request. | Dùng cờ chặn trong logic hoặc `disabled` phù hợp. |
| Tự động retry POST ngay khi mất mạng. | Có thể tạo bản ghi/giao dịch trùng. | Dùng idempotency và kiểm tra trạng thái trước khi retry. |
| Nghĩ PRG ngăn được mọi request trùng. | Người dùng có thể gửi hai POST độc lập. | Kiểm soát trùng phía server. |
| Chỉ gửi dữ liệu bằng JavaScript, không có `action`. | Form hỏng hoàn toàn khi script lỗi. | Giữ HTML action/method và xử lý server dự phòng. |
| Trả stack trace SQL hoặc lỗi nội bộ cho người dùng. | Gây khó hiểu và có nguy cơ lộ thông tin. | Trả lỗi công khai có kiểm soát; log chi tiết ở server. |
| Dùng POST qua HTTP rồi nghĩ nội dung đã bảo mật. | POST không mã hóa đường truyền. | Dùng HTTPS và bảo vệ dữ liệu/CSRF phù hợp. |

## 20. Bài tập thực hành

### Bài 1 — Gọi tên trạng thái cho đúng

Với năm tình huống sau, hãy chọn câu thông báo:

1. Người dùng bấm Gửi, `fetch()` đang chờ response.
2. Máy chủ trả JSON `{"ok":true}` và HTTP 201, xác nhận đã tạo đăng ký.
3. Máy chủ trả 422 cùng lỗi trường `email`.
4. Trình duyệt mất kết nối, không nhận được response.
5. Máy chủ trả 202, chỉ chấp nhận để xử lý sau.

Giải thích tại sao không thể dùng một câu “Đã gửi thành công” cho cả năm tình huống.

### Bài 2 — Form HTML không cần JavaScript

Viết biểu mẫu có `action="/dang-ky"`, `method="post"`, một trường họ tên `name="full_name"` bắt buộc và một trường email `name="email"` bắt buộc. Dùng `label`/`id` phù hợp và nút gửi có tên rõ. Giải thích điều gì cần có ở server để người dùng biết kết quả ngay cả khi JS không chạy.

### Bài 3 — Xử lý lỗi trường từ máy chủ

Giả sử máy chủ trả HTTP 422 với:

~~~json
{
  "ok": false,
  "message": "Có 1 trường cần sửa.",
  "fieldErrors": {
    "email": "Địa chỉ email không được chấp nhận."
  }
}
~~~

Hãy viết HTML tối thiểu cho trường email có `label`, `aria-invalid`, `aria-describedby` và một đoạn chứa thông báo lỗi. Nêu thêm nội dung nên xuất hiện trong phần tổng quan lỗi và việc focus nên hướng tới đâu khi submit không thành công.

### Bài 4 — Phân biệt Promise bị reject với HTTP lỗi

Cho:

~~~javascript
fetch("/dang-ky", { method: "POST" })
  .then(() => {
    alert("Đăng ký thành công!");
  })
  .catch(() => {
    alert("Đăng ký thất bại!");
  });
~~~

Chỉ ra tối thiểu ba vấn đề. Viết lại ý chính bằng `async`/`await`, kiểm tra `response.ok`, không báo thành công trước xác nhận và dùng văn bản trong DOM thay cho `alert()` khi phù hợp. Giả định API trả JSON `{"ok": true}` hoặc `{"ok": false}`.

### Bài 5 — Trang xác nhận và PRG

Một máy chủ nhận POST `/dang-ky` và tạo đăng ký thành công. Hãy mô tả:

1. Phản hồi `303 See Other` có header `Location` thế nào.
2. Trình duyệt gửi request tiếp theo bằng phương thức gì.
3. Tại sao refresh trang xác nhận ít có nguy cơ gửi lại POST hơn.
4. Vì sao PRG vẫn không đủ để bảo đảm không tạo đăng ký trùng khi hai POST tới cùng lúc.

### Bài 6 — Chọn thông báo lỗi an toàn

Sửa các thông báo sau:

- “Error 500: database connection refused at internal-server-3.”
- “Không gửi được, bạn chưa có đơn nào cả!” khi kết nối bị mất và chưa biết request có được xử lý không.
- “Email sai” khi server xác nhận email đã được dùng, nhưng hệ thống còn lựa chọn đăng nhập.
- Một vòng xoay CSS không có chữ khi đang gửi.

Giải thích điều gì nên log phía server và điều gì nên hiện cho người dùng.

### Bài 7 — Chặn gửi trùng mà không mất giá trị

Một biểu mẫu có trường `name="email"` và nút submit. Người phát triển viết:

~~~javascript
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  form.querySelectorAll("input").forEach((input) => {
    input.disabled = true;
  });
  await fetch(form.action, {
    method: "POST",
    body: new FormData(form)
  });
});
~~~

Hãy giải thích ít nhất bốn rủi ro, và đề xuất một thuật toán có `inFlight`, `FormData` đúng thời điểm, status chờ và mở lại điều khiển trong `finally`. Nêu vì sao máy chủ vẫn cần phòng trùng.

### Bài 8 — Kiểm thử khả năng tiếp cận

Hãy lập checklist cho biểu mẫu có ba trạng thái: đang gửi, lỗi 422 và thành công. Checklist phải có ít nhất:

- Trình đọc màn hình nhận tên trường và thông báo thay đổi.
- Focus đi đến phần tổng quan lỗi khi cần và người dùng có thể quay lại sửa.
- Màu sắc không phải cách duy nhất để phân biệt lỗi.
- JavaScript/CSS bị tắt nhưng vẫn gửi và đọc kết quả từ máy chủ được.
- Nút gửi không gây request trùng và không bị mất focus khó hiểu.

### Bài 9 — Luồng mất kết nối giữa chừng

Người dùng gửi yêu cầu đặt chỗ. Máy chủ có thể đã tạo bản ghi, nhưng kết nối bị ngắt trước khi response về trình duyệt. Viết một thông báo chính xác cho người dùng, nêu hai cơ chế phía máy chủ giúp hạn chế tác vụ trùng và giải thích tại sao không nên tự động gửi lại vô hạn.

### Đáp án tự đối chiếu

**Bài 1:**

1. “Đang gửi đăng ký…” — chưa biết kết quả.
2. “Đăng ký đã được ghi nhận.” — nếu hợp đồng server xác nhận đã tạo bản ghi.
3. “Chưa thể gửi đăng ký. Hãy sửa trường email.” kèm lỗi cạnh email.
4. “Chưa nhận được xác nhận. Hãy kiểm tra tình trạng trước khi gửi lại.”
5. “Yêu cầu đã được tiếp nhận và đang chờ xử lý.” — chưa đồng nghĩa hoàn tất.

Sự khác biệt nằm ở **bằng chứng hiện có**: yêu cầu đang gửi, server từ chối, server xác nhận hoàn tất hoặc chưa thể xác nhận.

**Bài 2:**

~~~html
<form action="/dang-ky" method="post">
  <label for="name-answer">Họ và tên</label>
  <input id="name-answer"
         type="text"
         name="full_name"
         required
         autocomplete="name">

  <label for="email-answer">Email</label>
  <input id="email-answer"
         type="email"
         name="email"
         required
         autocomplete="email">

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Máy chủ cần nhận POST tại `/dang-ky`, xác thực dữ liệu, trả trang HTML có lỗi khi cần hoặc xác nhận thành công (có thể PRG 303), đồng thời bảo vệ quyền/CSRF theo hệ thống. HTML gốc đủ để trình duyệt gửi mà không cần JS.

**Bài 3:**

~~~html
<section aria-labelledby="error-heading">
  <h2 id="error-heading">Chưa thể gửi đăng ký</h2>
  <p>Có 1 trường cần sửa: email.</p>
</section>

<label for="email-error-answer">Email</label>
<input id="email-error-answer"
       type="email"
       name="email"
       required
       aria-invalid="true"
       aria-describedby="email-error-description">
<p id="email-error-description">
  Địa chỉ email không được chấp nhận.
</p>
~~~

Với cập nhật động, vùng tổng quan nên có thể nhận focus tạm thời bằng `tabindex="-1"` hoặc có liên kết tới trường lỗi để người dùng biết nơi sửa. Không cần dùng `role="alert"` đồng thời nếu sẽ làm thông báo bị đọc lặp.

**Bài 4:** Vấn đề: `fetch()` resolve ngay cả khi HTTP 422/500; không kiểm tra payload nghiệp vụ; báo thành công dù server không xác nhận; không gửi dữ liệu form; dùng popup `alert()` thay cho phản hồi tích hợp trên trang; không xử lý trường hợp kết quả chưa rõ. Một hướng viết tối thiểu:

~~~javascript
const form = document.querySelector("#registration-form");
const status = document.querySelector("#registration-status");

if (form && status) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    status.textContent = "Đang gửi…";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" }
      });
      const data = await response.json();

      if (response.ok && data.ok === true) {
        status.textContent = "Đăng ký đã được ghi nhận.";
      } else {
        status.textContent = "Chưa thể hoàn tất. Hãy kiểm tra dữ liệu.";
      }
    } catch (error) {
      status.textContent =
        "Chưa nhận được xác nhận. Hãy kiểm tra trạng thái trước khi thử lại.";
    }
  });
}
~~~

Mã rút gọn giả định API luôn trả JSON. Trong sản phẩm thật cần kiểm tra Content-Type, loại lỗi, chặn gửi trùng và CSRF khi áp dụng như ví dụ đầy đủ.

**Bài 5:** Server trả:

~~~http
HTTP/1.1 303 See Other
Location: /dang-ky/thanh-cong
~~~

Trình duyệt tiếp tục **GET `/dang-ky/thanh-cong`**. Refresh trang GET không tự gửi lại chính POST trước đó, nhưng người dùng hoặc client khác vẫn có thể tạo nhiều POST. Máy chủ cần ràng buộc nghiệp vụ/idempotency nếu một đăng ký không được xuất hiện hai lần.

**Bài 6:** Một số cách sửa:

- “Dịch vụ đang gặp sự cố. Vui lòng kiểm tra lại trạng thái yêu cầu.”
- “Chưa nhận được xác nhận đặt chỗ. Hãy xem danh sách đặt chỗ trước khi gửi lại.”
- “Email này đã được sử dụng. Hãy đăng nhập hoặc dùng email khác.” **Chỉ dùng nếu hệ thống thật cho phép**.
- Thêm `<p role="status">Đang gửi yêu cầu…</p>` thay vì chỉ vòng xoay không có chữ.

Chi tiết kết nối database, stack trace và mã lỗi kỹ thuật nên nằm trong **log server có kiểm soát**, không đưa nguyên văn cho người dùng. Log cũng cần tránh lưu hoặc phát tán bí mật/dữ liệu cá nhân không cần thiết.

**Bài 7:** Các vấn đề: disable input trước `new FormData(form)` khiến giá trị không còn được gửi; không có cờ ngăn submit lặp; không có thông báo trạng thái; không kiểm tra HTTP lỗi hoặc Promise từ chối; không mở lại input nếu request thất bại; disable có thể làm thay đổi điều khiển/focus. Thuật toán tốt hơn:

~~~javascript
let inFlight = false;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (inFlight) return;

  const body = new FormData(form); // Trước khi disable input
  const button = form.querySelector('button[type="submit"]');
  inFlight = true;
  if (button) button.setAttribute("aria-disabled", "true");
  status.textContent = "Đang gửi…";

  try {
    const response = await fetch(form.action, {
      method: "POST",
      body,
      headers: { Accept: "application/json" }
    });
    const data = await response.json();
    status.textContent =
      response.ok && data.ok === true
        ? "Đăng ký đã được ghi nhận."
        : "Chưa thể hoàn tất. Hãy kiểm tra dữ liệu.";
  } catch {
    status.textContent =
      "Chưa nhận được xác nhận. Hãy kiểm tra trạng thái trước khi thử lại.";
  } finally {
    inFlight = false;
    if (button) button.removeAttribute("aria-disabled");
  }
});
~~~

Đây là thuật toán rút gọn, cần đặt trong ngữ cảnh có form/status thực, bảo vệ CSRF và kiểm tra response như ví dụ đầy đủ. Máy chủ phải bảo vệ trùng vì hai request khác tab hoặc request gửi thủ công không chịu cờ `inFlight`.

**Bài 8:** Checklist hợp lý: điều khiển có nhãn; status vùng polite hiện diện sẵn; khi bắt đầu có chữ “Đang gửi…”; khi 422 có tổng quan lỗi và lỗi cạnh trường cùng `aria-invalid`/`aria-describedby`; vùng tổng quan được đưa focus có chủ đích; có thể quay lại sửa bằng bàn phím; không chỉ dựa màu; khi thành công chỉ báo sau server xác nhận; nút không tạo request lặp; không có thông báo đọc trùng; tắt JS vẫn gửi form và server có trang lỗi/xác nhận; tắt CSS vẫn thấy chữ và điều khiển.

**Bài 9:** Thông báo:

> Chưa nhận được xác nhận đặt chỗ. Yêu cầu có thể đã được xử lý. Hãy kiểm tra danh sách đặt chỗ hoặc liên hệ hỗ trợ trước khi gửi lại.

Hai cơ chế máy chủ: **idempotency key** cho cùng thao tác và **ràng buộc duy nhất/kiểm tra trạng thái giao dịch** trước khi tạo bản ghi mới. Tự động retry vô hạn có thể tạo chỗ trùng, tăng tải và làm người dùng nhận nhiều xác nhận mâu thuẫn.

## Ghi nhớ

- **Bấm nút Gửi không đồng nghĩa thành công.** Phân biệt dữ liệu sai ở client, đang gửi, phản hồi xác nhận, lỗi máy chủ và kết quả chưa rõ khi mất kết nối.
- **HTML form gốc với `action`, `method`, `name`, `label` và nút `submit`** giúp trang còn gửi được khi JavaScript không chạy. Máy chủ phải trả trang HTML lỗi/xác nhận hoặc redirect phù hợp.
- Dùng **văn bản trạng thái có ý nghĩa** và `role="status"` cho cập nhật chờ/thành công; dùng tổng quan lỗi, lỗi cạnh trường, `aria-invalid`, `aria-describedby` và focus khi cần.
- Với `fetch()`, **kiểm tra `response.ok`, status, định dạng phản hồi và kết quả nghiệp vụ**; HTTP 422/500 không tự khiến Promise reject. Không báo thành công trước xác nhận.
- **Mất mạng không chứng minh yêu cầu thất bại.** Tránh khuyên gửi lại ngay với tác vụ có hậu quả; cân nhắc kiểm tra trạng thái, idempotency và bảo vệ trùng ở máy chủ.
- **PRG 303** giúp giảm gửi lại POST khi refresh, nhưng không thay thế xác thực dữ liệu, bảo vệ CSRF, giao dịch/idempotency và HTTPS.
- Thông báo phải **rõ, không chỉ dựa màu hay spinner**, và không lộ bí mật hoặc chi tiết máy chủ. Kiểm thử cả luồng lỗi, mạng chậm, bàn phím/trình đọc màn hình và tình huống CSS/JS không tải.
