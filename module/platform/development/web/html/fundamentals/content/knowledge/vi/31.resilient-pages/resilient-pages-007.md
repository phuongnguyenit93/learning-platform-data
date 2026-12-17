# Không làm mất nội dung biểu mẫu sau khi kết nối gián đoạn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích những tình huống khiến người dùng **mất dữ liệu đã nhập** khi mạng chập chờn, request lỗi, trang điều hướng, biểu mẫu bị dựng lại hoặc ứng dụng gặp sự cố.
- Phân biệt ba vấn đề khác nhau: **giữ lại nội dung đang nhập**, **biết máy chủ đã nhận yêu cầu hay chưa** và **gửi lại mà không tạo thao tác trùng**.
- Thiết kế biểu mẫu HTML có `action`, `method`, `name`, `label`, `required` và nút submit thật để chức năng cơ bản không phụ thuộc vào JavaScript.
- Trả trang lỗi xác thực từ máy chủ mà vẫn giữ những giá trị có thể giữ an toàn, đánh dấu trường sai, cung cấp liên kết sửa lỗi và đường gửi lại.
- Hiểu những giới hạn của nút Back, bộ nhớ biểu mẫu của trình duyệt, *back-forward cache* và tính năng tự khôi phục sau lỗi: **không có cơ chế nào được phép mặc định là luôn giữ bản nháp**.
- Sử dụng `sessionStorage` **tùy chọn, có sự đồng ý và chỉ cho dữ liệu được phép lưu**, với xử lý lỗi storage, thời gian lưu, khôi phục theo yêu cầu và nút xóa.
- Phân biệt `sessionStorage`, `localStorage`, dữ liệu bản nháp được lưu trên máy chủ và trạng thái đã gửi; nhận diện rủi ro trên thiết bị dùng chung hoặc khi có XSS.
- Xử lý trường `type="file"`, mật khẩu, mã xác minh, thông tin thanh toán và những dữ liệu nhạy cảm **mà không cố tự động khôi phục bằng script**.
- Giải thích vì sao **mất phản hồi sau POST không đồng nghĩa chắc chắn chưa gửi**, và vai trò của `303 See Other`, tra cứu trạng thái, khóa chống trùng (*idempotency key*) cùng kiểm tra phía máy chủ.
- Viết thông báo lỗi rõ, có thể truy cập bằng bàn phím/trình đọc màn hình; kiểm thử gián đoạn mạng, tải chậm, timeout, lỗi validation, refresh và gửi lặp.
- Hoàn thành một ví dụ trang yêu cầu xem phòng có đường gửi HTML gốc, thông báo phù hợp và phần lưu tạm ngày/khung giờ không nhạy cảm theo lựa chọn của người dùng.

## 1. Tình huống mở đầu: điền xong nhưng mạng ngắt

Một người đang đăng ký xem **phòng P201 giả định**. Biểu mẫu yêu cầu:

- Họ và tên.
- Email liên hệ.
- Ngày dự kiến xem phòng.
- Khung giờ mong muốn.
- Ghi chú bổ sung (không bắt buộc).

Sau vài phút nhập, người dùng nhấn **“Gửi yêu cầu xem phòng”**. Kết nối di động bị ngắt giữa chừng.

Ba kết quả có thể xảy ra:

1. Request **chưa tới máy chủ**.
2. Máy chủ **đã nhận nhưng từ chối**, chẳng hạn vì khung giờ không còn hợp lệ.
3. Máy chủ **đã ghi nhận thành công**, nhưng phản hồi bị mất trước khi trình duyệt nhận được.

Từ phía trình duyệt, một thông báo “Không kết nối được” **không đủ để phân biệt chắc chắn cả ba trường hợp**. Đồng thời, nếu ứng dụng xóa nội dung form ngay lúc nhấn nút, người dùng có thể phải gõ lại tất cả mà vẫn chưa biết yêu cầu đầu tiên đã được lưu hay chưa.

Điều cần thiết là hai lớp bảo vệ **khác nhau**:

- **Bảo vệ nội dung đang soạn:** không xóa form vô cớ; giữ giá trị khi trả lỗi; có cơ chế bản nháp phù hợp nếu nghiệp vụ cần.
- **Bảo vệ việc gửi yêu cầu:** không thông báo thành công sai; cung cấp cách tra cứu; tránh tạo yêu cầu trùng khi người dùng thử lại.

Một hệ thống chỉ làm tốt lớp đầu nhưng không chống gửi trùng vẫn chưa đủ bền vững.

### Sơ đồ tình huống

```text
Người dùng nhập dữ liệu
          │
          ▼
    Nhấn nút Gửi
          │
          ▼
 Trình duyệt gửi POST
          │
      ┌───┴────────────────────┐
      ▼                        ▼
 Server không nhận      Server đã nhận POST
      │                        │
      │               ┌────────┴────────┐
      │               ▼                 ▼
      │           Từ chối          Lưu thành công
      │               │                 │
      └───────────────┴─────────────────┘
                      │
           Kết nối/response bị lỗi
                      │
                      ▼
       Client có thể không biết chắc kết quả
                      │
           ┌──────────┴───────────┐
           ▼                      ▼
    Giữ/khôi phục input     Tra cứu trạng thái /
    nếu được phép          gửi lại có chống trùng
```

**Ghi nhớ:** “Lưu bản nháp” không phải “Đã gửi”, và “Đã gửi request” không phải “Máy chủ đã chấp nhận”.

## 2. Vì sao dữ liệu biểu mẫu có thể biến mất?

Nội dung người dùng đang nhập thường tồn tại trong **trạng thái hiện tại của điều khiển** như `input.value`, `textarea.value` hoặc lựa chọn `select`. Nhưng trạng thái đó không mặc nhiên là dữ liệu bền vững.

| Tình huống | Điều có thể xảy ra | Không nên giả định |
| --- | --- | --- |
| Mạng ngắt trước khi nhấn Gửi | Trang đang mở có thể vẫn giữ nội dung. | Người dùng luôn giữ trang/tab mở được. |
| POST được gửi nhưng trình duyệt mở trang lỗi mạng | Người dùng rời giao diện form hoặc không có phản hồi. | Nút Back luôn khôi phục toàn bộ giá trị. |
| Server trả lỗi validation bằng trang mới | Nếu server không kết xuất lại giá trị, form có thể trắng. | Trình duyệt tự điền lại mọi trường. |
| JavaScript đặt `form.reset()` khi submit | Các trường được trả về giá trị mặc định quá sớm. | Reset có thể hoàn tác bằng Back. |
| JavaScript thay toàn bộ container form | Những nút cũ và giá trị hiện tại có thể bị mất. | DOM mới tự kế thừa `input.value` cũ. |
| Reload hoặc trình duyệt gặp sự cố | Dữ liệu có thể được khôi phục hoặc không tùy môi trường. | Reload chắc chắn giữ bản nháp. |
| Chuyển tab, đăng xuất, thay tài khoản | Trạng thái có thể còn trong bộ nhớ hoặc storage. | Dữ liệu cũ luôn nên khôi phục cho người dùng mới. |
| Hết phiên, CSRF token hết hạn | Các giá trị form có thể vẫn còn nhưng request không hợp lệ. | Có bản nháp nghĩa là có quyền gửi ngay. |
| Chọn một file rồi xảy ra lỗi | Quyền truy cập đến file không thể được giả định còn. | Script được phép tự đặt lại giá trị file input. |

Với từng trường hợp, cách xử lý có thể khác nhau. Không nên mặc định “lưu mọi thứ vào `localStorage`” là giải pháp chung; đó có thể tạo rủi ro riêng tư và bảo mật lớn hơn vấn đề ban đầu.

## 3. Tách bốn loại trạng thái

Trước khi lập trình, cần phân biệt rõ:

| Trạng thái | Ý nghĩa | Ai có thẩm quyền? |
| --- | --- | --- |
| **Đang nhập** | Người dùng đang soạn, dữ liệu chưa được xác nhận. | Trình duyệt đang giữ dữ liệu tạm. |
| **Bản nháp đã lưu** | Một số giá trị được lưu để hỗ trợ tiếp tục nhập. | Browser/server có bản lưu theo phạm vi, chưa phải gửi yêu cầu. |
| **Đang gửi / kết quả chưa rõ** | Đã bắt đầu request, chưa có kết luận tin cậy. | Không được đoán trạng thái cuối từ việc nhấn nút. |
| **Được máy chủ xác nhận** | Máy chủ đã kiểm tra và ghi nhận kết quả chính thức. | Máy chủ và cơ chế xác nhận của nghiệp vụ. |

Ví dụ những câu thông báo **không tương đương**:

- “Đã lưu lựa chọn ngày/giờ trên tab này” — chỉ nói về **bản nháp cục bộ**.
- “Đang gửi yêu cầu” — chỉ nói về **quá trình đang diễn ra**.
- “Chưa xác định được yêu cầu có được ghi nhận hay không” — phản ánh **mất kết nối hoặc thiếu phản hồi tin cậy**.
- “Yêu cầu #RQ-204 đã được tiếp nhận” — chỉ được dùng **sau xác nhận thật từ server**.

Nếu không tách chúng, ứng dụng có thể báo “Đã lưu” khiến người dùng tưởng rằng đã đặt lịch, hoặc báo “Gửi thất bại” trong khi máy chủ đã lưu thành công.

## 4. Lớp nền: biểu mẫu HTML vẫn gửi được khi JavaScript lỗi

Một trang bền vững bắt đầu từ **biểu mẫu HTML có đường xử lý thật**, không phải một nút chỉ gọi script.

### Mẫu dễ hỏng

```html
<form id="lien-he">
  <input name="email" placeholder="Email">
  <button type="button" onclick="guiBangFetch()">Gửi</button>
</form>
```

Các vấn đề:

- Không có `action`/`method` cho tác vụ POST rõ ràng.
- Nút `type="button"` không thực hiện submit gốc.
- Hàm `guiBangFetch()` không tồn tại hoặc lỗi sẽ làm nút bất động.
- `placeholder` không thay cho nhãn có thể truy cập.
- Không có nơi trả lỗi và giữ dữ liệu nhập.

### Mẫu HTML-first

```html
<form action="/yeu-cau-xem-phong" method="post">
  <div>
    <label for="ho-ten">Họ tên (bắt buộc)</label>
    <input
      id="ho-ten"
      name="ho_ten"
      type="text"
      autocomplete="name"
      required
    >
  </div>

  <div>
    <label for="email">Email liên hệ (bắt buộc)</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required
    >
  </div>

  <button type="submit">Gửi yêu cầu xem phòng</button>
</form>
```

Trong mẫu này:

- `action` là nơi server nhận dữ liệu.
- `method="post"` thể hiện thao tác gửi có thể làm thay đổi trạng thái.
- `name` là tên trường trong dữ liệu request.
- `label` có thể được công nghệ hỗ trợ nhận diện và giúp người dùng hiểu trường.
- `button type="submit"` kích hoạt **cơ chế gửi form của trình duyệt**.
- `required` và `type="email"` hỗ trợ xác thực ở client, nhưng **server bắt buộc kiểm tra lại**.

**Quan trọng:** HTML không tự triển khai endpoint `/yeu-cau-xem-phong`. Đây là URL minh họa. Muốn thực sự gửi và giữ dữ liệu khi lỗi, máy chủ phải tồn tại và được thiết kế tương ứng.

### Đừng tự làm mất đường gửi gốc

Nếu script gọi:

```js
form.addEventListener('submit', (event) => {
  event.preventDefault();
  guiBangFetch();
});
```

thì trình duyệt **không thực hiện submit gốc** sau `preventDefault()`. Nếu hàm AJAX xảy ra lỗi hoặc chưa xử lý đủ nhánh, người dùng có thể bị kẹt với form mà không có đường gửi.

Chỉ chặn submit khi bạn thật sự có **luồng xử lý hoàn chỉnh**, bao gồm HTTP lỗi, lỗi mạng, timeout, bảo vệ gửi trùng, phản hồi tiếp cận được và đường dự phòng phù hợp. Với form cơ bản, để HTML POST và server trả trang thường đơn giản, tin cậy hơn.

## 5. Không xóa form ngay khi người dùng nhấn Gửi

Một lỗi logic thường gặp:

```js
form.addEventListener('submit', () => {
  form.reset(); // Quá sớm: chưa biết server có nhận hay không!
});
```

`form.reset()` trả điều khiển về **giá trị mặc định**, không phải trạng thái vừa nhập. Nếu request thất bại, nội dung có thể mất.

Tương tự:

```js
form.addEventListener('submit', () => {
  form.replaceChildren('Đang gửi...');
});
```

Mã trên xóa các điều khiển đang chứa dữ liệu. Nếu request bị hủy hoặc người dùng cần sửa, việc khôi phục sẽ khó. Nó còn có thể làm mất focus và cấu trúc trợ năng.

Thay vào đó:

- Giữ nguyên form cho tới khi có **kết quả xác nhận đáng tin cậy**.
- Nếu cần hiển thị trạng thái, cập nhật **một vùng thông báo riêng** thay vì xóa form.
- Nếu dùng AJAX, chỉ làm mất/ẩn form sau khi đã nhận và xác minh thành công theo nghiệp vụ; trước đó phải có đường sửa hoặc thử lại an toàn.
- Nếu điều hướng theo POST HTML gốc, để server quyết định trả trang thành công hoặc form lỗi có giữ dữ liệu.

Với các tác vụ ghi quan trọng, **vô hiệu nút gửi trong JavaScript chỉ là hỗ trợ UX**; không thay cơ chế chống trùng trên server. Nếu một nút bị vô hiệu khi mạng lỗi mà không được bật lại, người dùng còn có thể bị khóa thao tác.

## 6. Xác thực phía máy chủ phải trả lại nội dung có thể sửa

Tình huống: người dùng đã nhập:

```text
Họ tên: Nguyễn Văn An
Email: an@example.test
Ngày muốn xem: 2027-06-05
Khung giờ: 09:00
Ghi chú: Vui lòng xác nhận phí gửi xe.
```

Máy chủ nhận POST nhưng ngày đã hết chỗ. Nếu trả về một form **trắng hoàn toàn**, người dùng phải nhập lại cả tên, email và ghi chú vì một trường sai.

Một phản hồi tốt cần:

1. Nêu rõ có lỗi và **yêu cầu chưa được chấp nhận**.
2. Hiển thị trường nào cần sửa và vì sao.
3. Giữ lại các giá trị người dùng đã nhập **khi phù hợp và an toàn**.
4. Đưa focus/điều hướng tới vùng lỗi theo cách có thể sử dụng.
5. Cho phép sửa và gửi lại sau khi máy chủ kiểm tra lại.
6. Không đưa dữ liệu nhạy cảm vào URL hoặc trang lỗi công khai.

### Ví dụ server trả HTML sau lỗi

Đây là **mẫu HTML mà backend cần kết xuất**, với giá trị ví dụ đã được điền. Các giá trị trong hệ thống thật phải được escape theo ngữ cảnh HTML để ngăn XSS.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Cần sửa thông tin — Yêu cầu xem phòng</title>
  </head>
  <body>
    <main>
      <h1>Cần sửa thông tin trước khi gửi</h1>

      <div aria-labelledby="tieu-de-loi">
        <h2 id="tieu-de-loi">Có 1 vấn đề cần sửa</h2>
        <p>
          Yêu cầu chưa được tiếp nhận vì khung giờ
          ngày 05/06/2027 hiện không còn phù hợp.
        </p>
        <ul>
          <li>
            <a href="#ngay-xem">
              Chọn ngày/khung giờ xem phòng khác
            </a>
          </li>
        </ul>
      </div>

      <form action="/yeu-cau-xem-phong" method="post">
        <!-- Server phải đưa token CSRF hợp lệ vào form thực tế. -->

        <p>
          <label for="ho-ten">Họ tên (bắt buộc)</label>
          <input
            id="ho-ten"
            name="ho_ten"
            type="text"
            autocomplete="name"
            value="Nguyễn Văn An"
            required
          >
        </p>

        <p>
          <label for="email">Email liên hệ (bắt buộc)</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            value="an@example.test"
            required
          >
        </p>

        <fieldset>
          <legend>Ngày và khung giờ mong muốn</legend>

          <label for="ngay-xem">Ngày muốn xem (bắt buộc)</label>
          <input
            id="ngay-xem"
            name="ngay_xem"
            type="date"
            value="2027-06-05"
            required
            aria-invalid="true"
            aria-describedby="loi-ngay-xem"
          >
          <p id="loi-ngay-xem">
            Ngày này không còn khung giờ phù hợp.
            Vui lòng chọn ngày khác.
          </p>

          <label for="khung-gio">Khung giờ (giờ Việt Nam)</label>
          <select id="khung-gio" name="khung_gio" required>
            <option value="">Chọn giờ</option>
            <option value="09:00" selected>09:00</option>
            <option value="14:00">14:00</option>
          </select>
        </fieldset>

        <p>
          <label for="ghi-chu">Ghi chú bổ sung</label>
          <textarea
            id="ghi-chu"
            name="ghi_chu"
            rows="4"
          >Vui lòng xác nhận phí gửi xe.</textarea>
        </p>

        <button type="submit">Gửi lại yêu cầu sau khi sửa</button>
      </form>
    </main>
  </body>
</html>
```

**Điểm quan trọng:**

- `value="..."` trên `input` và nội dung bên trong `textarea` giữ lại dữ liệu có thể giữ an toàn.
- Với `select`, server cần đặt `selected` ở lựa chọn người dùng đã chọn khi hợp lệ.
- `aria-invalid="true"` xác định trường hiện có lỗi; `aria-describedby` nối trường với thông báo cụ thể.
- Danh sách lỗi phía trên có **liên kết tới trường**, giúp người dùng bàn phím tới đúng vị trí. Đối với trang phản hồi đầy đủ, tiêu đề chính và bản tóm tắt giúp xác định bối cảnh.
- Trong ví dụ, thời điểm chưa hợp lệ thuộc **ngày/khung giờ kết hợp**, nên thông điệp phải giải thích đúng nguyên nhân, không kết luận email sai.
- Việc giữ nguyên một giá trị không có nghĩa máy chủ sẽ **chấp nhận** giá trị đó ở lần gửi tiếp theo.

### Escape dữ liệu do người dùng cung cấp

Nếu ghi chú có nội dung như:

```text
Tôi muốn hỏi về <b>phí gửi xe</b> & hợp đồng.
```

Máy chủ phải kết xuất **văn bản**, không coi các ký tự người dùng nhập như markup HTML. Trong nội dung `textarea`, dấu `<` và `&` phải được escape phù hợp; trong thuộc tính `value="..."`, dấu ngoặc kép cũng phải được xử lý đúng ngữ cảnh.

Dùng cơ chế escape mặc định của template engine và chính sách bảo mật của backend; **không nối trực tiếp input vào một chuỗi HTML**. Giữ dữ liệu sau lỗi không được mở ra nguy cơ XSS.

### Có nên giữ mật khẩu, OTP và thông tin thẻ?

Không nên tự động hiển thị lại mật khẩu, mã OTP, số thẻ đầy đủ, mã bảo mật thẻ hoặc dữ liệu xác thực nhạy cảm sau lỗi. Tùy tình huống, yêu cầu người dùng nhập lại và giải thích lý do rõ ràng.

Việc giữ lại tên/email cũng cần dựa trên bối cảnh riêng tư. Không đưa thông tin một người dùng sang form của tài khoản khác khi đăng xuất, hết phiên hoặc chuyển người dùng trên máy dùng chung.

## 7. Phân biệt lỗi validation với lỗi kết nối

| Tình huống | Server có trả phản hồi tin cậy không? | Giao diện nên nói gì? |
| --- | --- | --- |
| Người dùng bỏ trống trường bắt buộc; browser chặn submit | Chưa nhất thiết có request. | “Vui lòng điền trường bắt buộc” theo cơ chế trình duyệt. |
| Server trả `422 Unprocessable Content` với lỗi trường | Có phản hồi từ server. | “Yêu cầu chưa được chấp nhận; sửa trường X” và giữ dữ liệu được phép. |
| Server trả `400 Bad Request` vì request sai cấu trúc | Có phản hồi từ server. | “Không thể xử lý yêu cầu theo định dạng hiện tại”, hướng dẫn sửa/trở lại nếu phù hợp. |
| Server trả `409 Conflict` do lịch vừa bị người khác giữ | Có phản hồi từ server. | “Lịch đã thay đổi; chọn phương án khác” theo dữ liệu thật. |
| Server trả `503 Service Unavailable` | Có phản hồi lỗi, thường chưa có kết quả cuối về nghiệp vụ. | Báo dịch vụ chưa sẵn sàng, không khẳng định gửi thành công. |
| Timeout/mạng ngắt **trong khi POST đang diễn ra** | Không có kết luận tin cậy từ client. | “Chưa xác định được trạng thái yêu cầu; hãy kiểm tra trước khi gửi lại.” |
| Server trả trang xác nhận yêu cầu có mã tham chiếu | Có kết quả đã được backend xác nhận. | “Yêu cầu đã được tiếp nhận” kèm mã và bước tiếp theo. |

Các mã trạng thái là **ví dụ thiết kế API/HTTP**, không phải yêu cầu mọi website phải dùng chính xác một mã cho cùng tình huống. Quan trọng là **ý nghĩa thông báo khớp với thực tế đã được xác nhận**.

Nếu server biết chắc request đã bị từ chối trước khi ghi, có thể cho sửa và gửi lại. Nếu không nhận được phản hồi vì ngắt kết nối, **đừng nói chắc “chưa gửi”**.

## 8. Browser có thể giữ dữ liệu khi Back/Reload, nhưng không nên dựa hoàn toàn vào đó

Trình duyệt có các cơ chế như:

- Giữ trạng thái điều khiển trong một số lần điều hướng.
- Khôi phục trang khi người dùng nhấn **Back**.
- *Back-forward cache* (bfcache), cho phép khôi phục một trang với nhiều trạng thái trước đó trong những điều kiện nhất định.
- Phục hồi session/tab hoặc điền tự động tùy thiết lập.

Những cơ chế này hữu ích nhưng **không phải hợp đồng lưu bản nháp**:

1. Một trang có thể không đủ điều kiện vào bfcache.
2. Trình duyệt có thể loại trang khỏi bộ nhớ khi thiếu tài nguyên.
3. Một ứng dụng JavaScript có thể xóa form trước khi người dùng Back.
4. Dữ liệu sau refresh hoặc crash không được bảo đảm trên mọi trình duyệt/thiết bị.
5. Trường file, mật khẩu và các trường nhạy cảm có cơ chế đặc thù.
6. Môi trường riêng tư hoặc chính sách tổ chức có thể giới hạn phục hồi.

### `pageshow` không tự động lưu bản nháp

JavaScript có thể lắng nghe `pageshow` và kiểm tra `event.persisted` trong những trường hợp trang được khôi phục từ bfcache:

```js
window.addEventListener('pageshow', (event) => {
  if (event.persisted) {
    // Trang có thể đã được khôi phục từ bfcache.
    // Kiểm tra lại trạng thái có thể đã cũ nếu cần.
    console.log('Trang được khôi phục từ bộ nhớ điều hướng.');
  }
});
```

Nhưng `event.persisted === false` không đồng nghĩa mọi giá trị đã mất; và `true` không chứng minh server vẫn chấp nhận lịch/giá cũ. API này không thay thế bản nháp hoặc xác thực nghiệp vụ.

### Không làm biến mất dữ liệu bằng cách thay form vô cớ

Một ứng dụng có thể render lại cả `form` sau mỗi thao tác nhỏ. Nếu tạo nút mới thay nút cũ, dữ liệu và focus có thể mất. Nếu chỉ cần cập nhật thông báo:

```html
<form id="yeu-cau" action="/yeu-cau-xem-phong" method="post">
  <!-- Trường nhập ở đây -->
</form>
<p id="trang-thai" role="status"></p>
```

Hãy cập nhật **`p#trang-thai`**, không xóa rồi tạo lại `form` chỉ để đổi dòng chữ “Đang kết nối”.

## 9. Không lưu mọi thứ vào Web Storage một cách mặc định

Trình duyệt cung cấp hai cơ chế thường gặp:

| Cơ chế | Phạm vi và đặc tính khái quát | Điểm cần cân nhắc |
| --- | --- | --- |
| `sessionStorage` | Dữ liệu theo origin và phiên tab/ngữ cảnh duyệt, có thể tồn tại qua reload cùng phiên. | Không bảo đảm xóa ngay trong mọi cách khôi phục phiên; script cùng origin có thể đọc; dung lượng có giới hạn. |
| `localStorage` | Lưu theo origin, thường tồn tại qua các lần mở/đóng trình duyệt cho tới khi bị xóa hoặc chính sách dọn dẹp. | Dễ để bản nháp lưu lâu trên thiết bị chung, cùng-origin scripts đọc được, không có hết hạn tự động theo nghiệp vụ. |

**Cả hai không phải kho lưu bí mật.** Giá trị có thể bị script cùng origin truy cập; nếu ứng dụng có XSS, dữ liệu được lưu có nguy cơ bị đọc. Chúng không tự mã hóa dữ liệu ở cấp ứng dụng hoặc cung cấp xác thực người dùng.

### Phân loại trường trước khi lưu

| Dữ liệu | Lưu tự động trong storage trình duyệt? | Lý do |
| --- | --- | --- |
| Bộ lọc tìm kiếm không nhạy cảm | Có thể, với thông báo và kiểm soát phù hợp. | Thường dễ phục hồi, rủi ro thấp hơn. |
| Lựa chọn ngày/khung giờ xem phòng | **Chỉ cân nhắc khi người dùng đồng ý** và có chính sách rõ. | Vẫn có thể nói lên lịch trình cá nhân. |
| Họ tên, email, địa chỉ, số điện thoại | Không mặc định; phải có cơ sở riêng tư và thiết kế phù hợp. | Là dữ liệu cá nhân, nhất là trên thiết bị dùng chung. |
| Ghi chú tự do | Không mặc định. | Có thể chứa thông tin bất kỳ, kể cả dữ liệu nhạy cảm. |
| Mật khẩu, OTP, khóa phiên, số thẻ | **Không lưu dưới dạng bản nháp bằng Web Storage.** | Hậu quả lộ thông tin nghiêm trọng. |
| Nội dung tệp upload | **Không lưu bằng cách đọc file rồi cất vào storage.** | Có thể rất lớn/nhạy cảm và có giới hạn quyền truy cập. |
| Khóa chống gửi trùng | Tùy thiết kế server, phạm vi và chính sách bảo mật. | Không được xem như token xác thực hoặc thay cho CSRF. |

Trong bài, phần JavaScript ví dụ **chỉ lưu lựa chọn ngày/khung giờ theo yêu cầu của người dùng**. Nó không lưu tên, email, ghi chú hay file.

### Tại sao vẫn cần quyền chọn và nút xóa?

Ngay cả một lịch xem phòng cũng có thể gợi ý thời gian người dùng có mặt ở một địa điểm. Vì vậy, chỉ dùng lưu tạm khi:

- Giá trị cần phục hồi có ích rõ ràng.
- Người dùng **chủ động bật**.
- Giao diện nói rõ lưu ở đâu, loại dữ liệu nào và trong bao lâu theo chính sách.
- Có **nút xóa**, và không âm thầm phục hồi vào form của người khác.
- Dữ liệu có **phạm vi theo form/phiên** và giới hạn thời gian hợp lý.
- Có xử lý khi storage không truy cập được hoặc bị đầy.

Đối với sản phẩm yêu cầu bảo vệ riêng tư cao, phương án đúng có thể là **không lưu client-side** mà dùng bản nháp ở server được xác thực, hạn chế truy cập, lưu giữ theo chính sách và cho phép xóa.

## 10. Lưu tạm không thể thay thế xác thực máy chủ

Giả sử một bản nháp có:

```text
Ngày xem: 2027-06-05
Giờ mong muốn: 09:00
```

Sau khi mất mạng, người dùng quay lại vào ngày khác. Lịch 09:00 có thể không còn trống hoặc ngày đó có thể đã qua.

Vì vậy:

- Khôi phục bản nháp chỉ giúp **điền lại lựa chọn**.
- Server phải kiểm tra lại **ngày, giờ, trạng thái lịch, mã phòng, quyền và điều kiện nghiệp vụ** tại thời điểm gửi.
- Không nên tự đánh dấu “Lịch đã được xác nhận” dựa trên dữ liệu lấy từ `sessionStorage`.
- Khi khôi phục, hãy **cho người dùng xem và xác nhận lại** thông tin trước khi gửi.
- Nếu form/định dạng dữ liệu đã thay đổi, dữ liệu bản nháp cũ có thể không còn phù hợp.

### Phân phiên bản dữ liệu bản nháp

Ví dụ khóa:

```text
xem-phong:P201:lua-chon-thoi-gian:v1
```

- `P201` xác định phạm vi **biểu mẫu phòng P201**.
- `v1` nhắc đây là một cấu trúc dữ liệu bản nháp cụ thể.
- Khi schema thay đổi, có thể đổi version hoặc thực hiện chuyển đổi có kiểm soát; không cố parse dữ liệu cũ với giả định mới.

Khóa này **không phải mã định danh bảo mật**. Người dùng hoặc script khác cùng origin có thể đọc/sửa nếu có quyền truy cập môi trường đó.

## 11. Lưu tạm với `sessionStorage`: một tăng cường tùy chọn

Phần này minh họa kỹ thuật **không thiết yếu** để giữ **chỉ ngày và khung giờ**, khi người dùng tích chọn đồng ý.

Nguyên tắc của ví dụ:

1. Biểu mẫu HTML gốc **gửi được không cần JavaScript**.
2. Nút lưu/khôi phục/xóa chỉ được hiện khi script đã gắn xử lý.
3. Mọi truy cập storage đều có `try/catch`.
4. Người dùng **không bị tự động ghi đè** giá trị form sau khi trở lại; họ phải bấm “Khôi phục lựa chọn”.
5. Bản nháp có dấu thời gian và giới hạn minh họa **24 giờ**; đây là giới hạn do ứng dụng định nghĩa, không phải tính năng hết hạn tự động của `sessionStorage`.
6. Không lưu họ tên, email hoặc ghi chú.
7. Không xóa bản nháp ngay khi sự kiện `submit` xảy ra, vì lúc đó server chưa chắc đã nhận request.

### HTML biểu mẫu chính

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Yêu cầu xem phòng P201</title>
    <style>
      body {
        max-width: 45rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.55 system-ui, sans-serif;
      }

      label,
      input,
      select,
      textarea {
        display: block;
      }

      input,
      select,
      textarea,
      button {
        max-width: 100%;
        font: inherit;
      }

      input,
      select,
      textarea {
        padding: 0.5rem;
      }

      .truong {
        margin-block: 1rem;
      }

      .nhom-nut {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
      }

      :focus-visible {
        outline: 3px solid #175f88;
        outline-offset: 3px;
      }
    </style>
  </head>

  <body>
    <main>
      <h1>Yêu cầu xem phòng P201</h1>

      <p>
        Giá thuê minh họa: 5.000.000 đồng/tháng.
        Tiền cọc minh họa: 5.000.000 đồng.
        Điện, nước tính riêng.
      </p>

      <p>
        Gửi yêu cầu chưa phải đặt lịch thành công.
        Máy chủ cần xác nhận trạng thái trước khi chấp nhận.
      </p>

      <form
        id="form-xem-phong"
        action="/yeu-cau-xem-phong"
        method="post"
      >
        <!-- Server thật phải cấp token CSRF và chống gửi trùng
             phù hợp với cơ chế xác thực/nghiệp vụ. -->
        <input type="hidden" name="phong_id" value="P201">

        <div class="truong">
          <label for="ho-ten">Họ tên (bắt buộc)</label>
          <input
            id="ho-ten"
            name="ho_ten"
            type="text"
            autocomplete="name"
            required
          >
        </div>

        <div class="truong">
          <label for="email">Email liên hệ (bắt buộc)</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            required
          >
        </div>

        <fieldset>
          <legend>Thời gian muốn xem phòng (giờ Việt Nam)</legend>

          <div class="truong">
            <label for="ngay-xem">Ngày dự kiến (bắt buộc)</label>
            <input
              id="ngay-xem"
              name="ngay_xem"
              type="date"
              required
            >
          </div>

          <div class="truong">
            <label for="khung-gio">Khung giờ dự kiến (bắt buộc)</label>
            <select
              id="khung-gio"
              name="khung_gio"
              required
            >
              <option value="">Chọn giờ</option>
              <option value="09:00">09:00</option>
              <option value="14:00">14:00</option>
            </select>
          </div>
        </fieldset>

        <div class="truong">
          <label for="ghi-chu">Ghi chú (không bắt buộc)</label>
          <textarea
            id="ghi-chu"
            name="ghi_chu"
            rows="4"
          ></textarea>
        </div>

        <p>
          Chỉ những trường thời gian có thể được lưu tạm.
          Họ tên, email và ghi chú không lưu trong trình duyệt
          bằng chức năng tùy chọn này.
        </p>

        <div id="tuy-chon-ban-nhap" hidden>
          <p>
            <label>
              <input id="cho-phep-luu" type="checkbox">
              Lưu tạm ngày và khung giờ trên tab này
            </label>
          </p>

          <div class="nhom-nut">
            <button id="khoi-phuc" type="button" hidden>
              Khôi phục lựa chọn đã lưu
            </button>
            <button id="xoa-luu-tam" type="button">
              Xóa lựa chọn đã lưu
            </button>
          </div>

          <p id="thong-bao-ban-nhap" role="status"></p>
        </div>

        <button type="submit">Gửi yêu cầu xem phòng</button>
      </form>
    </main>

    <script>
      // Chỉ tăng cường hai trường ngày và khung giờ.
      // Không lưu ho_ten, email, ghi_chu hoặc thông tin nhạy cảm.
      const form = document.getElementById('form-xem-phong');
      const choice = document.getElementById('cho-phep-luu');
      const dateInput = document.getElementById('ngay-xem');
      const slot = document.getElementById('khung-gio');
      const restoreButton = document.getElementById('khoi-phuc');
      const clearButton = document.getElementById('xoa-luu-tam');
      const info = document.getElementById('thong-bao-ban-nhap');
      const controls = document.getElementById('tuy-chon-ban-nhap');

      const KEY = 'xem-phong:P201:lua-chon-thoi-gian:v1';
      const MAX_AGE = 24 * 60 * 60 * 1000;

      function readDraft() {
        try {
          const raw = sessionStorage.getItem(KEY);
          if (!raw) return null;

          const draft = JSON.parse(raw);
          const age = Date.now() - draft.savedAt;

          if (
            typeof draft.date !== 'string' ||
            typeof draft.slot !== 'string' ||
            typeof draft.savedAt !== 'number' ||
            !Number.isFinite(age) ||
            age < 0 ||
            age > MAX_AGE
          ) {
            sessionStorage.removeItem(KEY);
            return null;
          }

          return draft;
        } catch (error) {
          // Browser có thể cấm storage, bị đầy, hoặc dữ liệu hỏng.
          return null;
        }
      }

      function refreshRestoreButton() {
        restoreButton.hidden = !readDraft();
      }

      function saveChoice() {
        if (!choice.checked) return;

        try {
          sessionStorage.setItem(KEY, JSON.stringify({
            date: dateInput.value,
            slot: slot.value,
            savedAt: Date.now()
          }));

          info.textContent =
            'Đã lưu tạm ngày và giờ trên tab này. ' +
            'Đây chưa phải yêu cầu đã gửi.';
          refreshRestoreButton();
        } catch (error) {
          info.textContent =
            'Không lưu tạm được. Bạn vẫn có thể gửi form ' +
            'bằng nút Gửi yêu cầu xem phòng.';
        }
      }

      function clearDraft() {
        try {
          sessionStorage.removeItem(KEY);
          restoreButton.hidden = true;
          info.textContent = 'Đã xóa lựa chọn được lưu tạm.';
        } catch (error) {
          info.textContent =
            'Không xóa được qua trang này. Bạn có thể ' +
            'xóa dữ liệu website trong cài đặt trình duyệt.';
        }
      }

      if (
        form && choice && dateInput && slot &&
        restoreButton && clearButton && info && controls
      ) {
        choice.addEventListener('change', () => {
          if (choice.checked) {
            saveChoice();
          } else {
            clearDraft();
          }
        });

        dateInput.addEventListener('change', saveChoice);
        slot.addEventListener('change', saveChoice);

        restoreButton.addEventListener('click', () => {
          const draft = readDraft();

          if (!draft) {
            info.textContent =
              'Không còn lựa chọn hợp lệ để khôi phục.';
            refreshRestoreButton();
            return;
          }

          // Không tự điền lại trường cá nhân.
          // Chỉ khôi phục sau khi người dùng chủ động bấm nút.
          if (/^\d{4}-\d{2}-\d{2}$/.test(draft.date)) {
            dateInput.value = draft.date;
          }

          if (['09:00', '14:00'].includes(draft.slot)) {
            slot.value = draft.slot;
          }

          info.textContent =
            'Đã khôi phục lựa chọn thời gian. ' +
            'Hãy kiểm tra lại lịch trước khi gửi.';
        });

        clearButton.addEventListener('click', clearDraft);

        // Chỉ hiện giao diện tăng cường sau khi gắn listener.
        controls.hidden = false;
        refreshRestoreButton();
      }

      // Không xóa bản nháp khi sự kiện submit vừa bắt đầu.
      // Server còn phải xử lý, client chưa biết chắc kết quả.
    </script>
  </body>
</html>
```

### Đọc hành vi khi JavaScript không chạy

- Form vẫn có `action`, `method="post"`, `label`, `input`, `select` và nút submit gốc.
- Phần tùy chọn lưu tạm có `hidden`, không tạo một checkbox hoặc nút khôi phục **vô tác dụng**.
- Người dùng vẫn biết dữ liệu yêu cầu và tình trạng “chưa được xác nhận”.
- Khi muốn xử lý lỗi thực sự, endpoint server phải trả trang phù hợp; HTML tĩnh này **không tự triển khai server**.

### Khi người dùng bật lưu tạm

- Chỉ **ngày/khung giờ** được lưu vào `sessionStorage`.
- Có thông báo bằng chữ “Đã lưu tạm ... chưa phải yêu cầu đã gửi”.
- Khi tải lại trong phiên phù hợp, nút **Khôi phục lựa chọn đã lưu** có thể xuất hiện.
- Người dùng phải chủ động bấm nút khôi phục; giá trị form hiện tại không bị ghi đè âm thầm.
- Nếu storage bị chặn hoặc lỗi, trang nói không lưu được, **không nói thành công giả**.

### Khi người dùng xóa hoặc tắt lưu tạm

Ví dụ gọi `removeItem(KEY)` rồi ẩn nút khôi phục. Nó **không xóa dữ liệu ở máy chủ** (vì ví dụ chưa gửi bản nháp lên máy chủ). Nếu người dùng đã gửi một request, xóa storage **không hoàn tác request** đó.

### Những giới hạn phải hiểu rõ

- `sessionStorage` không đảm bảo bản lưu tồn tại khi tab bị đóng, hệ điều hành dọn bộ nhớ hoặc trình duyệt không cho phép storage; ngược lại, một số tình huống khôi phục phiên có thể khiến dữ liệu còn lại lâu hơn kỳ vọng. **Không hứa lưu hay xóa tuyệt đối chỉ dựa vào tên API.**
- Dữ liệu được lưu không mã hóa ở cấp ứng dụng; script cùng origin có thể đọc được. Phải phòng XSS và cân nhắc riêng tư, nhất là máy dùng chung.
- Lựa chọn ngày/giờ vẫn có thể là thông tin cá nhân tùy ngữ cảnh. Vì vậy chức năng là **opt-in**, có nút xóa và giới hạn thời gian ở tầng ứng dụng.
- Bản nháp có thể lỗi thời; mẫu không có chức năng kiểm tra giờ trống trực tuyến. **Server vẫn phải xác nhận lịch**.
- Mã là ví dụ kỹ thuật; không phải một giải pháp tuân thủ pháp lý/riêng tư hoàn chỉnh cho mọi sản phẩm.
- Không lưu mật khẩu, email, tên, ghi chú, thông tin thanh toán hoặc nội dung tệp bằng đoạn script này.
- Không tự xóa bản nháp khi bắt đầu submit, vì chưa biết request đã được máy chủ chấp nhận hay chưa.

## 12. Xóa bản nháp sau thành công: phải dựa trên xác nhận thật

Nếu server đã lưu yêu cầu và trả **trang xác nhận thành công**, có thể cân nhắc xóa dữ liệu bản nháp ở **chính trang xác nhận đó**:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Yêu cầu đã được tiếp nhận</title>
  </head>
  <body>
    <main>
      <h1>Yêu cầu xem phòng đã được tiếp nhận</h1>
      <p>
        Mã yêu cầu minh họa:
        <strong>RQ-204</strong>.
      </p>
      <p>
        Hãy kiểm tra trạng thái theo hướng dẫn xác nhận
        của hệ thống. Việc tiếp nhận chưa chắc là giữ chỗ.
      </p>
      <a href="/yeu-cau-cua-toi">Xem trạng thái yêu cầu</a>
    </main>

    <script>
      // CHỈ đặt tại trang thành công được backend xác nhận.
      try {
        sessionStorage.removeItem(
          'xem-phong:P201:lua-chon-thoi-gian:v1'
        );
      } catch (error) {
        // Xóa không được không làm sai nội dung xác nhận.
      }
    </script>
  </body>
</html>
```

**Trang này là ví dụ về phản hồi từ server**, không phải trang thành công tự tạo ngay sau click. Mã yêu cầu `RQ-204` chỉ để minh họa.

Nếu JavaScript bị tắt tại trang xác nhận, thao tác dọn bản nháp client có thể không chạy. Cơ chế giữ bản nháp lúc này phải có giới hạn thời gian và nút xóa trong lần truy cập sau; không dựa vào một đoạn script để cam kết xóa dữ liệu cá nhân khỏi mọi nơi.

### Không xóa vào sự kiện `submit`

```js
form.addEventListener('submit', () => {
  // Không nên dọn bản nháp ngay lúc này.
  sessionStorage.removeItem('xem-phong:P201:lua-chon-thoi-gian:v1');
});
```

Nếu request bị lỗi, người dùng đã mất bản lưu đúng lúc cần nhất. Hãy dọn theo **kết quả thành công đáng tin** hoặc theo lựa chọn rõ ràng của người dùng.

## 13. Bản nháp phía máy chủ: khi nào cần?

Với form dài gồm nhiều bước (ví dụ đăng ký hợp đồng, hồ sơ thuê hoặc yêu cầu sửa đổi), lưu tạm **trên máy chủ** có thể phù hợp hơn giữ trong trình duyệt.

Một thiết kế thường có:

```text
Người dùng đang nhập
       │
       ├─ Lưu bản nháp (khi đủ điều kiện)
       │           │
       │           ▼
       │     Server lưu DRAFT
       │           │
       │     Có chủ sở hữu và quyền truy cập
       │           │
       │     Có thời hạn/xóa/theo dõi thay đổi
       │           │
       │           ▼
       │       Tiếp tục nhập
       │
       └─ Gửi hồ sơ chính thức
                   │
                   ▼
             Server kiểm tra
                   │
            ┌──────┴─────┐
            ▼            ▼
          ERROR        SUBMITTED
       có thể sửa     xác nhận thật
```

Những nguyên tắc quan trọng:

1. Bản nháp có **ID riêng**, chủ sở hữu và quyền truy cập; không cho phép người dùng sửa bản nháp của người khác chỉ bằng thay URL.
2. Có chính sách giữ/xóa dữ liệu, giới hạn phiên và bảo vệ dữ liệu cá nhân.
3. Nếu autosave dùng request nền, cần xử lý mất kết nối và **không báo “Đã lưu” trước phản hồi thành công từ server**.
4. Bản nháp lưu thành công **không phải** hồ sơ đã được gửi.
5. Cần quy tắc xử lý nhiều tab/thiết bị sửa cùng bản nháp, chẳng hạn phiên bản bản ghi hoặc dấu thời gian; không tự ghi đè âm thầm.
6. Server phải xác thực lại dữ liệu ở bước gửi chính thức, kể cả dữ liệu đã nằm trong bản nháp.
7. Khi hết phiên đăng nhập, phải cho biết cần đăng nhập lại và **không chuyển dữ liệu nhạy cảm sang tài khoản khác**.

### Tránh lẫn lộn auto-save và submit

Mẫu thông báo cần tách bạch:

| Sự kiện | Thông báo phù hợp |
| --- | --- |
| Bắt đầu lưu bản nháp | “Đang lưu bản nháp...” |
| Server xác nhận lưu bản nháp | “Bản nháp đã lưu lúc ...; chưa gửi hồ sơ.” |
| Lưu bản nháp thất bại | “Chưa lưu được bản nháp. Dữ liệu trong form hiện tại vẫn còn; kiểm tra kết nối.” |
| Bắt đầu submit | “Đang gửi yêu cầu...” |
| Kết quả submit không rõ | “Chưa xác định được yêu cầu đã được nhận chưa; hãy kiểm tra trạng thái.” |
| Server xác nhận tiếp nhận | “Yêu cầu đã được tiếp nhận, mã ...” |

Nếu autosave thất bại, không nên để một dấu tích xanh “Đã lưu” cũ mà không có ngữ cảnh thời gian. Khi dữ liệu mới thay đổi, cần phân biệt **bản đã lưu gần nhất** với **thay đổi chưa lưu**.

## 14. Gửi lại an toàn: vấn đề khác với khôi phục dữ liệu

Bản nháp giúp người dùng không gõ lại. Nhưng nếu request đầu đã tới server, một lần POST tiếp theo có thể tạo **hai yêu cầu xem phòng**.

Ví dụ:

```text
POST #1 ──► Server lưu yêu cầu RQ-204
    │
    └── Response bị mất
               │
               ▼
        User bấm Gửi lại
               │
               ▼
POST #2 ──► Có thể tạo RQ-205 nếu không có chống trùng
```

Cần hai lựa chọn đúng nghiệp vụ:

- **Tra cứu trạng thái** bằng một cơ chế hợp lệ trước khi gửi lại.
- **Gửi lại với cùng khóa chống trùng** nếu hệ thống hỗ trợ idempotency đúng cách.

### Khóa chống trùng (idempotency key)

Một mô hình:

```text
Form yêu cầu xem phòng
    submission_key = khóa ngẫu nhiên do server cấp
             │
             ▼
POST lần 1 với key K ──► Server xử lý và lưu kết quả cho K
             │
             └── Response bị mất
                         │
                         ▼
POST thử lại với cùng K ──► Server nhận ra lần gửi cũ,
                            trả kết quả đã biết/đích tra cứu
                            thay vì tạo yêu cầu thứ hai
```

**Điều kiện để idempotency thực sự có hiệu quả:**

- Khóa phải gắn với **đúng người dùng/phiên và tác vụ** theo chính sách.
- Máy chủ phải xử lý **đồng thời** một cách an toàn (giao dịch, ràng buộc duy nhất hoặc cơ chế tương đương).
- Cùng một khóa với **payload mâu thuẫn** cần được xử lý rõ ràng, không âm thầm áp dụng yêu cầu mới.
- Có thời hạn lưu khóa và quy tắc dùng lại phù hợp nghiệp vụ.
- Khóa **không thay thế CSRF token, xác thực hoặc phân quyền**.
- Một lần người dùng chủ động tạo yêu cầu **mới** cần khóa mới theo thiết kế.

Giả sử server dùng hidden field để gửi khóa:

```html
<form action="/yeu-cau-xem-phong" method="post">
  <!-- Giá trị phải được server phát sinh/điền động.
       Đây chỉ là chỗ minh họa tên trường. -->
  <input
    type="hidden"
    name="submission_key"
    value="SERVER_GENERATED_UNIQUE_KEY"
  >
  <!-- Các trường dữ liệu và nút submit ở đây -->
</form>
```

**Không dùng chuỗi `SERVER_GENERATED_UNIQUE_KEY` làm khóa thật.** Máy chủ phải cấp khóa phù hợp, kiểm tra và duy trì trạng thái để yêu cầu lặp được nhận diện. Một hidden field có thể bị sửa, nên không được tin nó như bằng chứng xác thực.

### Phân biệt chống trùng với chỉ disable nút

```js
submitButton.disabled = true;
```

Cách này có thể giúp tránh hai lần click liên tục trong cùng một giao diện, nhưng:

- Người dùng có thể mở tab khác.
- Trình duyệt có thể reload.
- Mạng có thể gửi request rồi mất phản hồi.
- Client có thể được lập trình lại hoặc gửi HTTP request trực tiếp.

Chỉ máy chủ mới kiểm soát được **tính duy nhất nghiệp vụ** của request đã được ghi nhận.

## 15. PRG (Post/Redirect/Get) và trang xác nhận

Sau khi xử lý POST thành công, máy chủ có thể trả:

```http
HTTP/1.1 303 See Other
Location: /yeu-cau/RQ-204
```

Trình duyệt đi tới URL xác nhận bằng GET. Đây là mẫu **Post/Redirect/Get (PRG)**:

```text
POST /yeu-cau-xem-phong
           │
           ▼
Server validate và ghi nhận
           │
           ▼
303 See Other
Location: /yeu-cau/RQ-204
           │
           ▼
GET /yeu-cau/RQ-204
           │
           ▼
Trang xác nhận với mã yêu cầu và trạng thái
```

Lợi ích:

- Trang xác nhận có URL GET phù hợp để reload.
- Người dùng không bị dẫn tới tình huống refresh trang POST đơn giản theo cách không mong muốn.
- Máy chủ có nơi hiển thị trạng thái chính thức, đường kiểm tra và bước tiếp theo.

**Giới hạn:** PRG **không bảo đảm** request POST lần đầu chỉ đến server đúng một lần. Nếu phản hồi 303 bị mất trước khi trình duyệt nhận, người dùng vẫn có thể không biết kết quả và gửi lại. Vì vậy khi cần, phải kết hợp idempotency/tra cứu trạng thái.

### Lỗi validation không phải trang thành công

Nếu dữ liệu sai, server có thể trả HTML chứa form và lỗi cùng mã `422` hoặc luồng lỗi phù hợp. Quan trọng là **giữ dữ liệu được phép** và không thông báo “đã gửi thành công”.

Nếu đã xác nhận lưu, phản hồi thành công/điều hướng cần phản ánh đúng loại nghiệp vụ: “Đã tiếp nhận yêu cầu” không đồng nghĩa “Đã đặt lịch cố định” nếu còn bước duyệt.

## 16. Trường file và những nội dung không thể khôi phục như text

Form upload cần xử lý đặc biệt:

```html
<form
  action="/nop-giay-to"
  method="post"
  enctype="multipart/form-data"
>
  <label for="tai-lieu">Tài liệu cần tải lên</label>
  <input
    id="tai-lieu"
    name="tai_lieu"
    type="file"
  >

  <button type="submit">Tải tài liệu lên</button>
</form>
```

Nếu mạng ngắt, đừng hứa rằng tệp đã chọn luôn được giữ. Trình duyệt giới hạn việc thiết lập giá trị `input type="file"` theo chương trình vì lý do bảo mật; không thể chỉ gán một đường dẫn nội bộ để tự chọn lại file.

Các hướng xử lý:

- Nếu chưa upload thành công, yêu cầu người dùng **chọn lại file** và giải thích lý do.
- Không lưu bytes tệp vào `localStorage`/`sessionStorage` chỉ để có bản nháp; dữ liệu có thể rất lớn và nhạy cảm.
- Nếu cần upload nhiều phần/resumable upload, server phải có giao thức riêng, mã tham chiếu upload, giới hạn dung lượng, xác thực, chống lặp và thời hạn giữ tệp.
- Khi server đã nhận tệp tạm, bản phản hồi lỗi có thể hiển thị **tên file/kích thước và trạng thái upload thật** theo xác nhận server, nhưng không được giả rằng file còn trên máy hay đã được máy chủ nhận nếu chưa xác minh.
- Không đưa tên tệp gốc hoặc đường dẫn nội bộ vào URL công khai nếu có thể làm lộ dữ liệu.
- Trước khi lưu nội dung, máy chủ cần kiểm tra loại tệp, kích thước, quyền truy cập, chính sách lưu trữ và các rủi ro xử lý file.

### Password, OTP, thông tin thanh toán

Không tự động đưa những dữ liệu này vào storage để tránh người dùng phải nhập lại. Cần ưu tiên bảo mật và quy trình xác thực lại. Nếu form có bước xác thực, bản nháp chỉ nên giữ **những trường được phép** và phải tránh tái sử dụng token/mã hết hạn.

## 17. Trạng thái và thông báo phải có thể tiếp cận

Khi người dùng mất kết nối, họ cần hiểu **điều gì đã xảy ra** và **có thể làm gì tiếp theo**.

### Thông báo trực tiếp, không chỉ màu

Không nên:

```html
<p class="xanh">Đã gửi</p>
```

Nếu chỉ đổi class sang `xanh` khi nút được bấm, thông tin không có cơ sở. Người dùng còn có thể nhầm dấu màu là trạng thái thật.

Tốt hơn, theo kết quả đã biết:

```html
<p id="trang-thai" role="status">
  Chưa gửi yêu cầu.
</p>
```

Khi một request động bắt đầu, có thể cập nhật:

```js
const status = document.getElementById('trang-thai');
status.textContent = 'Đang gửi yêu cầu...';
```

Khi mất phản hồi, nếu **không biết chắc** kết quả:

```js
status.textContent =
  'Chưa xác định được yêu cầu đã được tiếp nhận hay chưa. ' +
  'Vui lòng kiểm tra trạng thái trước khi gửi lại.';
```

Lưu ý: ví dụ này là cách viết thông báo; **nó không tự bổ sung cơ chế tra cứu trạng thái**. Website thật cần đường tra cứu hoặc hỗ trợ theo nghiệp vụ.

### `role="status"`, `role="alert"` và vùng lỗi

- `role="status"` phù hợp cho cập nhật không khẩn cấp, thường được công nghệ hỗ trợ thông báo theo cách lịch sự.
- `role="alert"` có thể phù hợp cho lỗi nghiêm trọng cần chú ý ngay, nhưng dùng bừa bãi khiến người dùng bị làm phiền; không gắn cho cả trang hoặc mọi lần gõ.
- Với trang lỗi HTML được tải mới từ server, tiêu đề `h1`, tóm tắt và liên kết tới trường sai thường quan trọng hơn việc chỉ gắn một role. Thông báo tĩnh mới xuất hiện trong tài liệu không phải lúc nào cũng được công nghệ hỗ trợ đọc như một thay đổi live.

### Thông báo rõ hành động tiếp theo

So sánh:

| Chưa tốt | Tốt hơn |
| --- | --- |
| “Lỗi!” | “Không kết nối được. Nội dung đang nhập vẫn còn trên trang này; hãy kiểm tra mạng.” (Chỉ nói vậy nếu form thực sự còn.) |
| “Gửi thất bại.” | “Chưa xác định được kết quả gửi. Hãy kiểm tra trạng thái yêu cầu trước khi gửi lại.” (Khi POST có thể đã tới server.) |
| “Sai dữ liệu.” | “Email chưa hợp lệ. Vui lòng nhập địa chỉ email đúng định dạng.” |
| “Đã lưu!” | “Đã lưu lựa chọn ngày/giờ trên tab này, chưa gửi yêu cầu.” |
| “Hãy thử lại.” | “Khung giờ vừa chọn không còn phù hợp. Vui lòng chọn khung giờ khác rồi gửi lại.” |
| “Đã đặt lịch!” | “Hệ thống đã tiếp nhận yêu cầu RQ-204; lịch sẽ được xác nhận sau.” (Nếu đúng nghiệp vụ.) |

### Quản lý focus khi báo lỗi

Nếu ứng dụng tự cập nhật form bằng JavaScript:

1. Không xóa phần tử đang có focus chỉ để thay nội dung trạng thái.
2. Khi có lỗi, cập nhật thông báo gắn với trường qua `aria-describedby` và `aria-invalid` theo trạng thái thật.
3. Nếu nhiều lỗi, có thể tạo **tóm tắt lỗi** và đặt focus tới tiêu đề tóm tắt có thể nhận focus theo chương trình, sau hành động submit phù hợp.
4. Đừng nhảy focus khi người dùng vẫn đang gõ hoặc mỗi lần autosave.
5. Khi server trả trang mới, cấu trúc `h1` và nhãn đúng giúp người dùng điều hướng; có thể thêm chiến lược focus nếu ứng dụng quản lý điều hướng riêng.

Mục tiêu là **giúp sửa tiếp**, không khiến người dùng phải bắt đầu từ đầu hoặc mất vị trí đang thao tác.

## 18. Không làm lộ dữ liệu trong thông báo, URL và log

Đôi khi một website muốn “giữ form” bằng cách chuyển mọi giá trị vào query string:

```text
/loi?ho_ten=...&email=...&ghi_chu=...
```

Cách này có thể làm lộ dữ liệu trong:

- Lịch sử trình duyệt.
- Server/proxy logs.
- Địa chỉ được sao chép/chia sẻ.
- Một số ngữ cảnh referrer hoặc phân tích truy cập.
- Ảnh chụp màn hình và báo cáo lỗi.

Không đặt dữ liệu cá nhân hoặc nội dung ghi chú tự do vào URL chỉ để khôi phục form. Với POST lỗi validation, server có thể **trả lại HTML form ngay trong response** để giữ dữ liệu hoặc dùng cơ chế trạng thái tạm có bảo vệ, không cần chuyển mọi giá trị sang GET.

Nếu cần mã tham chiếu bản nháp, nó phải đi kèm **xác thực, phân quyền, hạn lưu và bảo vệ truy cập**. Mã ngẫu nhiên trong URL **không tự tạo an toàn** nếu ai có URL cũng đọc được dữ liệu.

### Tránh ghi log toàn bộ request không cần thiết

Khi điều tra lỗi gửi form, log có thể cần mã request, trạng thái HTTP, thời gian xử lý và loại lỗi. Nhưng không nên mặc định log toàn bộ họ tên, số điện thoại, ghi chú hoặc token bí mật. Cần thiết kế giám sát vừa đủ và tuân thủ chính sách dữ liệu.

## 19. Kiểm thử với mạng chậm và mất phản hồi

Chỉ kiểm tra form khi mạng tốt, mọi request 200 và JavaScript hoạt động không đủ để đánh giá tính bền vững.

### Ma trận kiểm thử

| Thử nghiệm | Cách mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| Không có JavaScript | Tắt scripting và tải lại. | Form có nhãn, `action`, `method` và submit gốc vẫn hiển thị. |
| File JS bị chặn | DevTools chặn URL script, tải lại. | Không có nút lưu tạm bất động; form cơ bản vẫn gửi được. |
| CSS không tải | Chặn stylesheet hoặc tắt CSS. | Giá, nhãn, lỗi, nút và thứ tự đọc vẫn có nghĩa. |
| Mạng chậm trước submit | Throttling, điền form lâu. | Input không tự bị reset vì spinner hay render lại. |
| Bị lỗi validation từ server | Gửi ngày/giờ ngoài phạm vi trong môi trường thử nghiệm. | Server từ chối, trả lại trường được phép và lỗi có thể sửa. |
| Server trả 409 do lịch thay đổi | Hai request cạnh tranh cùng một khung giờ. | Người dùng thấy lịch không còn, không thấy thông báo “đã đặt”. |
| Server trả 503 | Dịch vụ tạm không sẵn sàng. | Thông báo thật, không xóa form vô cớ. |
| Ngắt mạng khi đang POST | Mô phỏng mất phản hồi trên môi trường test. | Không tự kết luận chưa gửi hoặc đã gửi. |
| Gửi lại cùng key | Dùng hệ thống có hỗ trợ idempotency. | Không tạo hai bản ghi cho cùng thao tác theo hợp đồng backend. |
| Refresh trang xác nhận | Sau POST → 303 → GET. | Không tạo lại POST chỉ vì refresh trang kết quả. |
| `sessionStorage` không khả dụng | Chặn storage hoặc thử môi trường hạn chế. | Không crash, báo không lưu tạm được, form chính vẫn còn. |
| Bản nháp bị hỏng | Tạo dữ liệu JSON sai trong môi trường thử nghiệm. | Không ghi đè input, khôi phục an toàn hoặc bỏ qua bản nháp. |
| Bản nháp đã quá hạn | Sửa thời gian bản nháp theo test. | Không tự dùng dữ liệu cũ. |
| Thay tài khoản/người dùng | Đăng xuất/đăng nhập trong test theo chính sách. | Không khôi phục dữ liệu người khác. |
| Form có file | Chọn file, tạo lỗi upload. | Không giả tự chọn lại file; hướng dẫn chọn lại khi cần. |
| Chỉ bàn phím | Tab, Shift+Tab, Enter/Space. | Tới label/input/button, tóm tắt lỗi và liên kết sửa. |
| Trình đọc màn hình | Kiểm tra heading, label, status, lỗi trường. | Có ngữ cảnh, không chỉ màu và spinner. |
| Màn hình hẹp/zoom | Phóng to, thử mobile. | Giá trị đang nhập không bị cắt làm người dùng tưởng đã mất. |

### Quy trình DevTools

1. Mở trang thử nghiệm có backend được phép, điền **dữ liệu giả**, không dùng thông tin riêng tư thật.
2. Bật **Network throttling**, thử nhập và submit trong kết nối chậm.
3. Chặn endpoint hoặc dùng môi trường test trả `503`; xem giao diện còn giữ input nào và câu thông báo có đúng không.
4. Thử server trả lỗi validation; xác nhận tên/email/ghi chú được giữ khi chính sách cho phép và trường lỗi được đánh dấu đúng.
5. Thử tình huống **server lưu thành công nhưng response bị mất** bằng kịch bản test backend có chủ đích; không chỉ tắt Wi-Fi rồi đoán kết quả.
6. Kiểm tra việc gửi lại với cùng idempotency key có tạo trùng không; kiểm tra concurrent requests nếu nghiệp vụ cần.
7. Tắt JavaScript rồi tải lại trang và gửi form. Nếu không có JS thì chức năng lưu tạm không xuất hiện, nhưng đường POST HTML vẫn có.
8. Nếu dùng storage opt-in, bật lưu, thay ngày/giờ, reload cùng tab, bấm khôi phục rồi thử xóa. Đảm bảo **không có họ tên/email/ghi chú** trong giá trị JSON được lưu.
9. Kiểm tra lỗi storage trong môi trường thử nghiệm, xác minh không có exception chưa xử lý khiến form cơ bản ngừng hoạt động.
10. Chỉ dùng bàn phím và công nghệ hỗ trợ (nếu có) để tới thông báo lỗi và trường cần sửa.

### Kiểm tra dữ liệu, không chỉ giao diện

Khi backend xác nhận gửi thành công, hãy kiểm tra **bản ghi đã lưu và số lượng bản ghi** trong môi trường test. Một nhãn “Đã gửi” hiển thị trên trang không chứng minh máy chủ chỉ nhận một yêu cầu.

Khi người dùng gửi trùng do mạng lỗi, kết luận đạt yêu cầu chỉ khi **bản ghi nghiệp vụ** và phản hồi tra cứu cho kết quả phù hợp — không chỉ vì một nút đã bị disable.

## 20. Checklist thiết kế cho biểu mẫu chịu lỗi

Trước khi đưa vào sử dụng, người thiết kế và lập trình viên có thể rà soát:

- [ ] Thông tin cần quyết định và form chính có trong HTML, không chờ JavaScript mới tạo.
- [ ] Form có `action`/`method`/`name`/`label` đúng, nút submit thật.
- [ ] Không gọi `form.reset()` hoặc xóa container form trước khi xác nhận thành công.
- [ ] Lỗi validation trả lại giá trị được phép giữ và thông báo cụ thể, có thể sửa.
- [ ] Không tự điền lại mật khẩu/OTP/thẻ hoặc giả tự chọn lại file.
- [ ] Thông báo “đã lưu bản nháp” khác thông báo “đã gửi”.
- [ ] Nếu mất response POST, giao diện **không khẳng định trạng thái cuối**.
- [ ] Có cơ chế tra cứu và/hoặc idempotency khi gửi trùng là rủi ro đáng kể.
- [ ] Phản hồi thành công có xác nhận thật và có thể dùng PRG phù hợp.
- [ ] Nếu có lưu tạm client-side, dữ liệu được phép, rõ phạm vi, có consent/xóa/hạn lưu.
- [ ] Khi JS hoặc storage lỗi, người dùng vẫn có thể gửi form cơ bản.
- [ ] Form lỗi không làm mất focus hoặc thay nhãn điều khiển thành nội dung vô nghĩa.
- [ ] Máy chủ kiểm tra lại đầu vào, quyền, CSRF và nghiệp vụ ở mỗi lần POST.
- [ ] Có thử nghiệm mạng chậm, lỗi server, ngắt mạng trong lúc POST và gửi lại.
- [ ] Có quy trình bảo vệ dữ liệu cá nhân, hạn lưu và xử lý máy dùng chung phù hợp.

Một checklist được đánh dấu đầy đủ chưa thay thế kiểm thử người dùng. Với form quan trọng, cần quan sát xem người dùng **hiểu trạng thái** và **biết tiếp tục từ đâu**, chứ không chỉ nhìn code.

## 21. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Xóa form ngay khi click Gửi. | Mất dữ liệu trước khi biết kết quả. | Chỉ thay trạng thái riêng; dọn form sau thành công đã được xác nhận. |
| Gọi `form.reset()` trong handler submit. | Trường trở lại giá trị mặc định. | Không reset trước phản hồi thành công đáng tin. |
| Chỉ có `button type="button"` gọi AJAX. | JS lỗi thì không gửi được. | Dùng `button type="submit"` với `action/method` thật. |
| Trả trang lỗi server với form trắng. | Người dùng phải nhập lại mọi trường. | Kết xuất lại giá trị được phép, kèm lỗi cụ thể. |
| Giữ dữ liệu bằng query string chứa email/ghi chú. | Lộ dữ liệu trong URL, lịch sử, log. | Giữ trong HTML response cho POST lỗi hoặc cơ chế state bảo vệ. |
| Tin `required`/`type="email"` là bảo mật. | Request bên ngoài bỏ qua kiểm tra client. | Backend xác thực lại dữ liệu và nghiệp vụ. |
| Tự ghi chú chưa escape vào `textarea`/`value`. | Có thể tạo XSS hoặc hỏng HTML. | Escape theo ngữ cảnh HTML bằng template engine. |
| Nói “Đã gửi” khi mới bắt đầu POST. | Trạng thái sai khi request lỗi/từ chối. | Chờ xác nhận từ server. |
| Nói “Chưa gửi” khi request timeout. | Server có thể đã lưu. | Báo chưa rõ, tra cứu/idempotency. |
| Để người dùng gửi lặp không kiểm soát. | Có thể tạo hai yêu cầu. | Idempotency và ràng buộc nghiệp vụ trên server. |
| Nghĩ PRG ngăn mọi request trùng. | POST có thể tới server trước khi response bị mất. | Kết hợp tra cứu và chống trùng thực sự. |
| Dùng khóa idempotency như CSRF token. | Không giải quyết xác thực nguồn request. | Hai cơ chế riêng, server kiểm tra cả hai khi cần. |
| Chỉ disable nút Gửi bằng JavaScript. | Không ngăn mọi request trùng; có thể khóa nút khi mạng lỗi. | Server chống trùng; UI cho đường phục hồi hợp lý. |
| Tự động lưu mọi input vào `localStorage`. | Rò rỉ dữ liệu cá nhân trên thiết bị chung hoặc qua XSS. | Chỉ lưu dữ liệu được phép với chính sách rõ; cân nhắc server draft. |
| Nghĩ `sessionStorage` chắc chắn bị xóa khi đóng tab mọi lúc. | Khôi phục phiên/chính sách browser có thể khác kỳ vọng. | Không hứa xóa tuyệt đối; có nút xóa, giới hạn thời gian, thử thực tế. |
| Lưu mật khẩu/OTP/file bytes để “hỗ trợ phục hồi”. | Rủi ro bảo mật và riêng tư lớn. | Không lưu các nội dung này bằng Web Storage. |
| Tự điền bản nháp cũ vào form không hỏi. | Ghi đè dữ liệu người dùng mới nhập. | Cho nút khôi phục chủ động, báo ngày/giờ cần kiểm tra lại. |
| Không phân biệt draft và submitted. | Người dùng tưởng đã tạo yêu cầu chính thức. | Đặt trạng thái và thông báo tách bạch. |
| Tin nút Back luôn lấy lại nội dung. | Có browser/điều kiện không giữ. | Thiết kế giữ dữ liệu khi lỗi; draft có kiểm soát nếu cần. |
| Không xử lý storage bị từ chối hoặc đầy. | Script throw làm hỏng tính năng khác. | `try/catch` và không ảnh hưởng submit gốc. |
| Trả lỗi chỉ bằng viền đỏ. | Không rõ trường sai và vì sao. | Văn bản lỗi, `aria-invalid` và `aria-describedby`. |
| Nhồi mọi lỗi vào `role="alert"`. | Trình đọc màn hình có thể bị làm phiền. | Tóm tắt lỗi, nhãn và thông báo trạng thái hợp lý. |
| Bỏ qua trường file sau lỗi. | Người dùng tưởng file đã được upload. | Nói rõ trạng thái, yêu cầu chọn lại nếu cần. |
| Chỉ thử lúc mạng ổn định. | Bỏ sót vấn đề chính của bài. | Giả lập mất response, 409/422/503, timeout và gửi lại. |

## 22. Bài thực hành: cứu bản đăng ký xem phòng khi POST bị gián đoạn

### Đề bài

Một website quản lý phòng **P305 giả định** có biểu mẫu gồm:

- **Họ tên** và **email** bắt buộc.
- **Ngày dự kiến xem phòng** và **khung giờ 09:00 hoặc 14:00** theo giờ Việt Nam.
- **Ghi chú** tự do, không bắt buộc.
- POST đến `/yeu-cau-xem-phong` để máy chủ xác nhận.
- Nếu người dùng chọn, website có thể lưu tạm **ngày và khung giờ trong phiên tab**, nhưng **không lưu** họ tên, email hoặc ghi chú vào Web Storage.
- Khi server báo ngày/giờ không phù hợp, người dùng phải sửa được mà **không phải gõ lại toàn bộ thông tin cho phép giữ**.
- Khi mất response POST, giao diện **không được tự coi request thất bại hoặc thành công**.
- Nếu backend chống gửi trùng, một khóa submit phải được quản lý và kiểm tra ở server; không tự sinh một chuỗi cố định dùng cho mọi người.

Đây là dữ liệu học tập; các URL và mã phòng không biểu thị hệ thống thật.

Mã cũ:

```html
<form id="booking">
  <input id="name" name="name" placeholder="Họ tên">
  <input id="email" name="email" placeholder="Email">

  <input id="date" name="date" type="text">
  <input id="slot" name="slot" type="text">

  <textarea id="note" name="note"></textarea>

  <button type="button" onclick="sendBooking()">Gửi</button>
</form>

<script>
  function sendBooking() {
    const form = document.getElementById('booking');

    localStorage.setItem('allFormData', JSON.stringify({
      name: document.getElementById('name').value,
      email: document.getElementById('email').value,
      note: document.getElementById('note').value
    }));

    form.reset();

    fetch('/yeu-cau-xem-phong', {
      method: 'POST'
    });

    alert('Đã đặt lịch thành công');
  }
</script>
```

### Yêu cầu

1. Chỉ ra ít nhất **tám lỗi/rủi ro** trong mã cũ.
2. Tạo form HTML với `action="/yeu-cau-xem-phong" method="post"` và nút submit thật.
3. Thêm `label`, `name`, `type="email"`, `type="date"`, `select` cho khung giờ và thuộc tính `required` phù hợp.
4. Không tự xóa dữ liệu bằng `form.reset()` khi vừa nhấn Gửi.
5. Không lưu tên, email, ghi chú vào `localStorage`.
6. Mô tả một cơ chế tùy chọn lưu ngày/khung giờ bằng `sessionStorage` có sự đồng ý, nút khôi phục và nút xóa.
7. Viết ví dụ HTML **server trả lại sau lỗi validation**, giữ các trường phù hợp và giải thích khung giờ cần sửa.
8. Trình bày phản hồi nên có khi mất response POST nhưng server có thể đã nhận yêu cầu.
9. Phân biệt PRG và idempotency; nêu vì sao một mình PRG chưa ngăn gửi lặp.
10. Mô tả ít nhất ba ca kiểm thử mạng/server và hai ca kiểm tra khả năng tiếp cận.

### Đáp án gợi ý: biểu mẫu nền

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Yêu cầu xem phòng P305</title>
  </head>
  <body>
    <main>
      <h1>Yêu cầu xem phòng P305</h1>

      <p>
        Lịch chỉ được xác nhận sau khi máy chủ
        tiếp nhận và kiểm tra trạng thái thực tế.
      </p>

      <form action="/yeu-cau-xem-phong" method="post">
        <!-- Server cấp các token bảo vệ phù hợp khi triển khai thật. -->
        <input type="hidden" name="phong_id" value="P305">

        <p>
          <label for="ho-ten">Họ tên (bắt buộc)</label>
          <input
            id="ho-ten"
            name="ho_ten"
            type="text"
            autocomplete="name"
            required
          >
        </p>

        <p>
          <label for="email">Email (bắt buộc)</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            required
          >
        </p>

        <fieldset>
          <legend>Thời gian muốn xem (giờ Việt Nam)</legend>

          <p>
            <label for="ngay-xem">Ngày dự kiến</label>
            <input
              id="ngay-xem"
              name="ngay_xem"
              type="date"
              required
            >
          </p>

          <p>
            <label for="khung-gio">Khung giờ</label>
            <select
              id="khung-gio"
              name="khung_gio"
              required
            >
              <option value="">Chọn giờ</option>
              <option value="09:00">09:00</option>
              <option value="14:00">14:00</option>
            </select>
          </p>
        </fieldset>

        <p>
          <label for="ghi-chu">Ghi chú (không bắt buộc)</label>
          <textarea
            id="ghi-chu"
            name="ghi_chu"
            rows="4"
          ></textarea>
        </p>

        <button type="submit">Gửi yêu cầu xem phòng</button>
      </form>
    </main>
  </body>
</html>
```

Đây là HTML nền có thể gửi POST nếu backend tồn tại. Để tăng cường lưu tạm, áp dụng **mẫu opt-in ở mục 11**, thay khóa bản nháp theo P305 và **chỉ đưa ngày/khung giờ vào dữ liệu lưu**. Đừng copy nguyên khóa P201 sang form P305.

### Đáp án gợi ý: form trả lại sau lỗi

Giả sử server nhận yêu cầu của **Nguyễn Văn An, an@example.test**, ngày `2027-06-05`, khung giờ `09:00` và ghi chú `Vui lòng xác nhận phí gửi xe`. Nếu lịch không còn phù hợp, phản hồi HTML nên:

- Dùng tiêu đề “Cần sửa thông tin trước khi gửi”.
- Nói rõ **chưa tiếp nhận yêu cầu**.
- Giữ tên, email và ghi chú **sau khi escape an toàn**.
- Giữ ngày/giờ đã chọn để người dùng hiểu điều gì gây lỗi.
- Đánh dấu lỗi ở trường ngày/khung giờ bằng `aria-invalid`, liên kết thông báo với trường.
- Cho người dùng sửa và gửi lại bằng POST.
- Có token CSRF/idempotency hợp lệ do server quản lý nếu hệ thống yêu cầu.

Mẫu chi tiết ở **mục 6** có cấu trúc đầy đủ và có thể áp dụng bằng cách thay dữ liệu sang P305, giữ nguyên nguyên tắc không tự ghi đè giá trị của người dùng.

### Những lỗi trong mã cũ

1. Form thiếu `action` và `method` rõ ràng.
2. Nút `type="button"` không gửi theo cơ chế HTML gốc.
3. Trường không có `label` kết nối bằng `for`/`id`.
4. Email không dùng `type="email"` và thiếu `required`.
5. Ngày nhập tự do bằng `text` không có quy tắc rõ; có thể dùng `type="date"`.
6. Khung giờ là chuỗi tự do, không giới hạn các lựa chọn 09:00/14:00.
7. `localStorage` lưu tên, email, ghi chú không cần thiết và có nguy cơ riêng tư.
8. `localStorage.setItem()` có thể throw nếu bị chặn; mã không bắt lỗi.
9. `form.reset()` làm mất nội dung trước khi request được xác nhận.
10. `fetch()` không kèm dữ liệu form, không kiểm tra HTTP response và lỗi mạng.
11. Không chờ server trả kết quả nhưng `alert` đã báo thành công.
12. Không có xử lý lỗi validation hay khôi phục dữ liệu đúng cách.
13. Không có biện pháp đáng tin cậy chống gửi trùng và kiểm tra quyền ở server.
14. Không phân biệt yêu cầu đã tiếp nhận với lịch đã giữ chỗ.
15. Không có đường đi tiếp khi JavaScript không chạy.

### Tự kiểm chứng

1. Tắt JavaScript và tải lại trang P305: vẫn có form và nút submit thật.
2. Điền các giá trị ví dụ; tạo lỗi validation trên backend test và kiểm tra những trường được giữ.
3. Bật chức năng lưu tạm tùy chọn theo mô hình `sessionStorage`; chỉ ngày/khung giờ được ghi, không có tên/email/ghi chú.
4. Reload cùng tab rồi **chủ động** khôi phục lựa chọn; form khác hoặc tài khoản khác không được tự nhận dữ liệu không thuộc về mình.
5. Chặn storage: form vẫn hoạt động và có thông báo lưu tạm không thành công.
6. Giả lập POST đã được server nhận nhưng response bị mất; giao diện không báo chắc “chưa gửi”.
7. Gửi lại với cùng idempotency key trong hệ thống thử nghiệm; kiểm tra chỉ có kết quả nghiệp vụ phù hợp.
8. Kiểm tra POST thành công dùng PRG: reload trang xác nhận không gửi lại POST.
9. Dùng bàn phím tới trường lỗi và nút Gửi; kiểm tra focus, nhãn và thông báo lỗi.
10. Dùng trình đọc màn hình (nếu có) để duyệt `h1`, `label`, `fieldset/legend`, `aria-invalid` và thông báo `role="status"`.
11. Thử zoom và màn hình nhỏ; người dùng vẫn xem được dữ liệu đang nhập và lỗi không bị cắt.
12. Nếu có trường file trong biến thể khác, yêu cầu chọn lại khi cần; không giả tự phục hồi file.

## Ghi nhớ

- **Không xóa hoặc reset nội dung form khi người dùng vừa nhấn Gửi.** Hãy chờ kết quả được xác nhận và giữ dữ liệu cần thiết khi có lỗi.
- Tách rõ **dữ liệu đang nhập**, **bản nháp đã lưu**, **request đang gửi** và **yêu cầu đã được máy chủ tiếp nhận**. Những trạng thái này không thay thế nhau.
- HTML-first giúp form có đường POST gốc với `action`, `method`, `name`, `label` và nút submit; JavaScript lưu tạm chỉ là **tăng cường tùy chọn**.
- Khi validation thất bại, máy chủ nên trả lại các trường có thể giữ an toàn, escape dữ liệu đúng ngữ cảnh, liên kết lỗi với trường và cho phép sửa.
- `sessionStorage`/`localStorage` không phải kho bí mật hay bảo đảm phục hồi tuyệt đối. Không tự động lưu dữ liệu nhạy cảm; với dữ liệu được phép, cần sự đồng ý, giới hạn thời gian và cách xóa.
- **Mất phản hồi POST không chứng minh request chưa tới server.** Phải có cách kiểm tra trạng thái hoặc cơ chế idempotency phù hợp; PRG hữu ích nhưng không thay chống gửi trùng.
- File input, mật khẩu, OTP và dữ liệu thanh toán có giới hạn phục hồi riêng; không cố lưu chúng bằng Web Storage.
- Trạng thái và lỗi phải **rõ bằng chữ, đúng sự thật, có nhãn và điều hướng sửa được**. Kiểm thử mạng chậm, timeout, mất response, trang lỗi server và tình huống JavaScript bị chặn trước khi coi form là chịu lỗi.
