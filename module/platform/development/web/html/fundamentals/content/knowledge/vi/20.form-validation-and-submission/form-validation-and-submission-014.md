# Ngăn tác dụng phụ trùng bằng thiết kế phía máy chủ phù hợp

Người học nhấn **“Đăng ký khóa HTML”**. Mạng chậm, nút vẫn hiện, người học nhấn lần nữa. Trong một tình huống khác, máy chủ đã ghi nhận đăng ký thành công nhưng phản hồi bị mất, khiến trình duyệt gửi lại yêu cầu. Nếu máy chủ xử lý mỗi lần nhận POST như một lần đăng ký mới, hệ thống có thể tạo **hai bản ghi**, gửi **hai email**, hoặc nguy hiểm hơn là **thu tiền hai lần**.

Vấn đề không thể giải quyết triệt để chỉ bằng thuộc tính HTML hay một đoạn JavaScript vô hiệu hóa nút. Trong chương **Xác thực và gửi biểu mẫu** của module **WEB_HTML**, bạn sẽ tìm hiểu cách giữ trải nghiệm nhập/gửi biểu mẫu đúng ngữ nghĩa và dễ tiếp cận, đồng thời đặt **quy tắc chống tác dụng phụ trùng ở nơi có thể kiểm soát dữ liệu và cạnh tranh đồng thời: máy chủ**.

Bài này nối kiến thức trình duyệt phân tích HTML, tạo DOM, gửi dữ liệu form và tải tài nguyên trong điều kiện chậm hoặc lỗi với các nguyên tắc thiết kế backend thực tế. Nội dung minh họa dùng tình huống **một học viên chỉ được đăng ký một lần cho cùng một khóa học**. Khi thiết kế sản phẩm khác, phải xác định quy tắc nghiệp vụ trước khi áp dụng khóa duy nhất.

Sau bài học, bạn có thể:

1. Phân biệt yêu cầu HTTP lặp với **tác dụng phụ nghiệp vụ** bị lặp.
2. Hiểu vai trò của `GET`, `POST` và mẫu **Post/Redirect/Get (PRG)** với mã `303 See Other`.
3. Nhận diện giới hạn của nút bị vô hiệu hóa, chống nhấp đúp bằng JavaScript và token ẩn trong form.
4. Thiết kế khóa idempotency và ràng buộc duy nhất phù hợp cho một thao tác nghiệp vụ.
5. Hiểu vì sao **giao dịch cơ sở dữ liệu** và xử lý tranh chấp đồng thời là nền tảng chống ghi dữ liệu hai lần.
6. Phân biệt ghi dữ liệu trong transaction với gửi email, gọi cổng thanh toán và những hệ thống bên ngoài.
7. Kiểm tra tình huống gửi đôi, retry, mất phản hồi, hai tab, tải chậm và lỗi máy chủ.

## 1. “Tác dụng phụ trùng” là gì?

Trong ngữ cảnh biểu mẫu, **tác dụng phụ** (*side effect*) là thay đổi xảy ra bên ngoài việc chỉ hiển thị trang: tạo đăng ký, ghi đơn hàng, trừ số dư, gửi email, tạo lịch hẹn hoặc gửi lệnh thanh toán.

Nếu người dùng chỉ muốn tạo **một đăng ký**, các kết quả sau khác nhau:

| Tình huống | Yêu cầu nhận tại máy chủ | Kết quả nghiệp vụ mong muốn |
| --- | ---: | --- |
| Gửi một lần, phản hồi bình thường | 1 | Tạo 1 đăng ký. |
| Nhấn nút Gửi hai lần rất nhanh | 2 | Vẫn chỉ có 1 đăng ký cho ý định đó. |
| Máy chủ ghi thành công, phản hồi bị mất, client thử lại | 2 hoặc hơn | Trả lại kết quả đã ghi, không tạo bản ghi thứ hai. |
| Người dùng mở hai tab và gửi cùng yêu cầu | 2 | Tuân theo quy tắc chỉ một đăng ký mỗi học viên/khóa học. |
| Người dùng chủ động đăng ký **hai khóa khác nhau** | 2 | Tạo hai đăng ký hợp lệ, không gộp nhầm. |

**Yêu cầu lặp không nhất thiết là lỗi.** HTTP, bộ cân bằng tải, ứng dụng và người dùng có thể thử lại hợp lý khi phản hồi không đến. Điều quan trọng là **một ý định nghiệp vụ không gây tác dụng phụ ngoài ý muốn nhiều lần**.

Cần phân biệt:

- **Yêu cầu lặp**: cùng thao tác hoặc dữ liệu được gửi lại qua mạng.
- **Bản ghi trùng**: hai dữ liệu có ý nghĩa tương đương được lưu ngoài quy tắc.
- **Tác dụng phụ trùng**: hai hành động có hậu quả, ví dụ hai email hoặc hai khoản thu.
- **Thao tác thực sự mới**: người dùng cố ý tạo một hành động mới, dù dữ liệu nhìn giống lần trước.

Không nên thiết kế bộ lọc “mọi dữ liệu giống nhau đều là trùng” nếu sản phẩm cho phép nhiều đơn hàng, nhiều lượt mua hoặc nhiều lần đặt lịch giống nhau.

## 2. Vì sao trình duyệt và mạng có thể tạo yêu cầu lặp?

Một hành trình thực tế:

```text
Người dùng nhấn Gửi
        |
        v
Trình duyệt gửi POST #1 ------> Máy chủ bắt đầu xử lý
        |                                 |
        |                                 v
        |                         Ghi đăng ký thành công
        |                                 |
        x <------- Phản hồi bị mất --------+
        |
        v
Người dùng chưa thấy kết quả, nhấn Gửi/Thử lại
        |
        v
Trình duyệt gửi POST #2 ------> Máy chủ nhận cùng ý định
```

Máy chủ không thể kết luận “POST #2 là thao tác mới” chỉ vì nó đến trong một kết nối khác. Ở phía người dùng, họ cũng không thể biết chắc POST #1 đã được ghi hay chưa khi mạng bị ngắt đúng lúc.

Những nguyên nhân khác:

- Người dùng nhấp đúp, chạm hai lần hoặc dùng bàn phím kích hoạt nút hai lần.
- Trình duyệt hỏi gửi lại dữ liệu khi tải lại trang được tạo trực tiếp từ POST.
- JavaScript gửi `fetch()` rồi thư viện ứng dụng tự retry sau timeout.
- Hai thiết bị hoặc hai tab cùng gửi thao tác.
- Reverse proxy, hàng đợi hoặc một thành phần ứng dụng thực hiện retry tùy cấu hình.
- Máy chủ xử lý đồng thời hai request trước khi lần xử lý đầu kịp ghi trạng thái.

**Không giả định “người dùng chỉ nhấn một lần”** hoặc “client tự biết đã thành công” là bảo đảm về dữ liệu.

## 3. Phân biệt phương thức HTTP và ý nghĩa nghiệp vụ

HTML forms hỗ trợ `method="get"` và `method="post"` trong những trường hợp thông dụng.

`GET` được dùng cho việc **lấy/hiển thị tài nguyên**; theo ngữ nghĩa HTTP, nó phải được thiết kế **an toàn** (*safe*): chỉ yêu cầu xem thông tin, không tạo một tác dụng phụ nghiệp vụ chủ ý như thu tiền hoặc ghi đăng ký.

Ví dụ tìm kiếm:

```html
<form action="/khoa-hoc/tim-kiem" method="get" role="search">
  <label for="q">Tìm khóa học</label>
  <input id="q" name="q" type="search">
  <button type="submit">Tìm kiếm</button>
</form>
```

Truy vấn có thể tạo URL `/khoa-hoc/tim-kiem?q=html`. Người dùng tải lại, chia sẻ hoặc bookmark URL này không nên vô tình tạo đơn hàng.

`POST` dùng cho thao tác gửi dữ liệu để **máy chủ xử lý**, có thể làm thay đổi trạng thái:

```html
<form action="/dang-ky" method="post">
  <input type="hidden" name="course_id" value="html-basic">
  <button type="submit">Đăng ký khóa HTML cơ bản</button>
</form>
```

**POST không mặc nhiên idempotent.** Nếu gửi hai POST, máy chủ có thể nhận và xử lý cả hai; chính ứng dụng phải quyết định cách chống tác dụng phụ trùng.

### Phân biệt “safe” và “idempotent”

- **Safe**: yêu cầu không chủ định thay đổi trạng thái nghiệp vụ (ví dụ GET để xem trang).
- **Idempotent**: một hoặc nhiều lần thực hiện cùng thao tác có **tác dụng dự định lên trạng thái máy chủ giống nhau**.
- GET thường vừa safe vừa idempotent theo ngữ nghĩa HTTP; POST không có bảo đảm idempotency chỉ từ tên phương thức.
- Một endpoint POST **có thể được thiết kế mang kết quả nghiệp vụ idempotent**, nhưng đó là cam kết của ứng dụng.

Ví dụ, hai yêu cầu “đăng ký học viên A vào khóa B” có thể được thiết kế cùng dẫn đến trạng thái **A đã đăng ký B đúng một lần**.

## 4. Post/Redirect/Get (PRG) giải quyết vấn đề nào?

**PRG** là mẫu điều hướng phổ biến:

1. Trình duyệt gửi POST để tạo/cập nhật dữ liệu.
2. Máy chủ xử lý rồi trả về **`303 See Other`** cùng header `Location`.
3. Trình duyệt thực hiện **GET** tới trang kết quả.
4. Người dùng tải lại trang kết quả sẽ tải lại **GET**, không gửi lại POST từ trang phản hồi ban đầu.

Luồng:

```text
GET /dang-ky                    -> hiển thị form
POST /dang-ky                   -> kiểm tra và ghi dữ liệu
HTTP/1.1 303 See Other
Location: /dang-ky/ket-qua/784
        |
        v
GET /dang-ky/ket-qua/784        -> hiển thị kết quả
Người dùng bấm Reload          -> GET /dang-ky/ket-qua/784
```

Ví dụ phản hồi sau POST thành công:

```http
HTTP/1.1 303 See Other
Location: /dang-ky/ket-qua/784
Cache-Control: no-store
```

`303 See Other` hướng user agent đến URL khác bằng phương thức truy xuất, thông thường là **GET** đối với phản hồi sau POST. Đây là lựa chọn rõ nghĩa hơn một `302` có lịch sử xử lý thay đổi phương thức không đồng nhất ở các client. `307` và `308` thường **giữ nguyên phương thức**, nên không được dùng khi mục đích là chuyển POST thành GET.

**PRG cải thiện trải nghiệm Reload/Back, nhưng không đủ để ngăn hai POST đến đồng thời.** Máy chủ phải chống trùng ngay trong lúc ghi dữ liệu; PRG chỉ chuyển hướng sau bước xử lý.

## 5. Form HTML không cần JavaScript mới có PRG

Một form có nhãn, nút Gửi và action rõ ràng có thể hoạt động khi JavaScript tắt:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký khóa HTML</title>
</head>
<body>
  <main>
    <h1>Đăng ký khóa HTML cơ bản</h1>
    <p>Vui lòng chọn lớp học phù hợp.</p>

    <form action="/dang-ky" method="post">
      <label for="course-id">Khóa học</label>
      <select id="course-id" name="course_id" required>
        <option value="">-- Chọn khóa học --</option>
        <option value="html-basic">HTML cơ bản</option>
        <option value="html-forms">Biểu mẫu HTML</option>
      </select>

      <button type="submit">Xác nhận đăng ký</button>
    </form>
  </main>
</body>
</html>
```

Khi gửi:

- Trình duyệt thu thập các trường thành công, kiểm tra ràng buộc native nếu áp dụng, rồi gửi POST.
- Máy chủ xác thực người dùng, dữ liệu, quyền đăng ký và **quy tắc chống trùng**.
- Sau khi ghi thành công, máy chủ trả `303` đến trang kết quả GET.
- Nếu lỗi dữ liệu, máy chủ trả lại form có thông báo rõ ràng; nếu lỗi hệ thống, cung cấp kết quả hoặc cách thử lại không dẫn tới tác dụng phụ trùng.

Đây là kiến trúc **progressive enhancement**: HTML mang chức năng cốt lõi, JavaScript có thể thêm trạng thái gửi mà không thay thế bảo đảm từ backend.

`<form>` **không có thuộc tính “idempotent”** làm máy chủ tự chống trùng. Mọi bảo vệ ở phần sau là logic máy chủ và cơ sở dữ liệu.

## 6. Vì sao vô hiệu hóa nút Gửi không đủ?

Đoạn JavaScript kiểu sau thường xuất hiện để chống nhấp đúp:

```html
<form id="form-dang-ky" action="/dang-ky" method="post">
  <label for="course">Mã khóa học</label>
  <input id="course" name="course_id" value="html-basic" required>
  <button id="nut-gui" type="submit">Đăng ký</button>
</form>

<script>
  const form = document.querySelector("#form-dang-ky");
  const button = document.querySelector("#nut-gui");

  form.addEventListener("submit", () => {
    button.disabled = true;
    button.textContent = "Đang gửi…";
  });
</script>
```

Điều này có thể hạn chế nhấn lặp trong một tab, nhưng **không bảo đảm máy chủ chỉ nhận một request**:

- Người dùng có thể mở hai tab hoặc hai thiết bị.
- JavaScript có thể chưa tải, bị lỗi hoặc bị chặn.
- Request thứ nhất có thể đã rời trình duyệt trước khi nút bị tắt.
- Người dùng có thể gửi lại qua reload, ứng dụng khác hoặc API client.
- Nếu mạng lỗi, nút có thể bị khóa vĩnh viễn khiến người dùng không thể thử lại.
- **Quan trọng:** điều khiển HTML bị `disabled` không phải một điều khiển thành công khi submit; nếu nút submit mang `name`/`value` quan trọng hoặc script can thiệp không đúng thời điểm, dữ liệu submit có thể thay đổi.

Nút “Đang gửi…” có thể là **cải tiến giao diện**, nhưng không được xem là lớp chống trùng chính.

Một giao diện tốt cần trạng thái “Đang xử lý”, không phát tán nhiều request không cần thiết, có khả năng phục hồi sau lỗi và luôn **dựa vào backend** để quyết định một thao tác đã được xử lý hay chưa.

## 7. Hai lớp bảo đảm khác nhau: quy tắc nghiệp vụ và khóa yêu cầu

Có hai kiểu “trùng” nên xử lý tách biệt.

### A. Trùng theo quy tắc nghiệp vụ

Giả định hệ thống chỉ cho phép mỗi học viên đăng ký **một lần cho một khóa học**. Khi đó, cặp:

```text
(user_id, course_id)
```

là **khóa nghiệp vụ**. Nếu học viên A gửi lại để đăng ký khóa B, máy chủ không được tạo thêm một dòng `registration` thứ hai cho cặp đó.

Giải pháp nền tảng: **ràng buộc duy nhất trong cơ sở dữ liệu**, chẳng hạn `UNIQUE (user_id, course_id)`.

### B. Trùng do lặp lại **một yêu cầu có ý định duy nhất**

Với nghiệp vụ cho phép hai đơn hàng cùng sản phẩm và số lượng, chỉ kiểm tra dữ liệu giống nhau sẽ **chặn nhầm đơn hàng hợp lệ**. Ở đây, client cần một **idempotency key** cho **một ý định tạo đơn**:

```text
Ý định mua hàng #1 -> idempotency key K1
Retry của ý định #1 -> vẫn dùng K1
Ý định mua hàng #2 -> dùng idempotency key K2
```

Máy chủ ghi nhận mỗi khóa theo phạm vi người dùng và thao tác. Yêu cầu lặp với **cùng khóa, cùng dữ liệu** phải nhận kết quả nhất quán, không tạo tác dụng phụ lần nữa.

Hai lớp bảo vệ có thể cùng tồn tại:

| Lớp | Chống việc gì? | Bảo vệ ở đâu? |
| --- | --- | --- |
| Khóa nghiệp vụ | Một người đăng ký cùng khóa học hai lần ngoài quy tắc. | Unique constraint trên bảng đăng ký. |
| Idempotency key | Cùng **ý định gửi** bị thực hiện lại do retry. | Kho tiếp nhận yêu cầu và giao dịch máy chủ. |
| PRG | Reload trang kết quả làm gửi lại form POST. | Phản hồi HTTP/điều hướng. |
| Vô hiệu hóa nút/hiển thị spinner | Nhấn lặp vô tình trong một lần thao tác UI. | Giao diện, không phải bảo đảm cuối. |

## 8. Ràng buộc duy nhất phải được bảo đảm tại cơ sở dữ liệu

Một cách xử lý **chưa đủ** là:

```text
Nếu chưa thấy học viên A đăng ký khóa B:
    INSERT đăng ký(A, B)
```

Với hai request chạy song song:

```text
Request A                         Request B
---------                         ---------
SELECT: chưa có                   SELECT: chưa có
                                  INSERT (A, B)
INSERT (A, B)
```

Nếu database không có bảo vệ phù hợp, **cả hai có thể ghi được**. Đây là lỗi *race condition* hay kiểm tra trước rồi mới thao tác (*check-then-act*).

Ví dụ schema minh họa theo cú pháp PostgreSQL:

```sql
CREATE TABLE registrations (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id BIGINT NOT NULL,
  course_id TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

  CONSTRAINT one_registration_per_course
    UNIQUE (user_id, course_id)
);
```

Khi có hai lệnh INSERT trùng cặp `(user_id, course_id)`, ràng buộc `UNIQUE` giúp database không cho lưu hai bản ghi hợp lệ cùng khóa.

Ví dụ PostgreSQL tránh biến trùng thành lỗi không cần thiết:

```sql
INSERT INTO registrations (user_id, course_id)
VALUES (42, 'html-basic')
ON CONFLICT (user_id, course_id) DO NOTHING;
```

Sau đó ứng dụng có thể truy vấn **bản ghi đã tồn tại** để trả kết quả “Bạn đã đăng ký khóa học này”.

Lưu ý:

- Câu lệnh `ON CONFLICT` là cú pháp PostgreSQL; hệ quản trị khác có cách triển khai khác.
- Chỉ dùng `DO NOTHING` khi “đã có đăng ký” là một kết quả hợp lệ theo quy tắc nghiệp vụ; không âm thầm bỏ qua mọi loại xung đột.
- Khóa duy nhất phải phản ánh **đúng phạm vi**: nếu đăng ký theo kỳ học, có thể cần cả `term_id`; nếu cùng một học viên được phép đăng ký lại sau khi hủy, mô hình dữ liệu phải thể hiện vòng đời phù hợp.
- Không lấy `user_id` trực tiếp từ hidden input rồi tin là đã xác thực; phải suy ra danh tính qua cơ chế đăng nhập/ủy quyền đáng tin.

## 9. Idempotency key phải gắn với **một ý định**

Một **idempotency key** là định danh cho một thao tác logic cụ thể. Với HTML form, máy chủ có thể tạo token ngẫu nhiên đủ khó đoán khi render biểu mẫu và đưa vào trường ẩn:

```html
<form action="/dang-ky" method="post">
  <input
    type="hidden"
    name="request_token"
    value="d7b417f2-1d88-4eea-b224-018fc5159b96"
  >

  <label for="ma-khoa">Khóa học</label>
  <select id="ma-khoa" name="course_id" required>
    <option value="html-basic">HTML cơ bản</option>
    <option value="html-forms">Biểu mẫu HTML</option>
  </select>

  <button type="submit">Đăng ký</button>
</form>
```

Token trong ví dụ **chỉ để minh họa**, không phải giá trị nên sao chép cho nhiều người dùng. Hệ thống thật phải sinh token mới cho **ý định mới** theo thiết kế ứng dụng, thường bằng bộ sinh ngẫu nhiên mật mã hoặc UUID ngẫu nhiên phù hợp.

Máy chủ cần gắn khóa với ít nhất:

- **Danh tính/phạm vi người dùng** được xác thực hoặc phiên làm việc phù hợp.
- **Thao tác**: ví dụ `register-course`, không dùng lẫn với `create-payment`.
- **Ý định**: một lần đăng ký hoặc một lần tạo đơn.
- **Dấu vân tay payload** (*payload fingerprint*) để phát hiện cùng khóa nhưng dữ liệu khác nhau.
- **Kết quả đã được ghi** hoặc tham chiếu đến kết quả, để xử lý retry.

Ví dụ phạm vi khóa:

```text
(user_id = 42,
 operation = "register-course",
 request_token = "d7b417f2-...",
 payload_fingerprint = hash("course_id=html-basic"))
```

`hash(...)` trong ví dụ tượng trưng cho cách máy chủ chuẩn hóa và tạo dấu vân tay payload. Đừng lấy chuỗi thô tùy ý rồi bỏ qua khác biệt về thứ tự trường, kiểu dữ liệu và ý nghĩa; nên có quy tắc canonicalization nhất quán.

**Trường ẩn không phải cơ chế bảo mật tuyệt đối.** Người dùng có thể xem và sửa token, nên backend phải kiểm tra phạm vi, chống lạm dụng, xác thực/ủy quyền và điều kiện nghiệp vụ. Khóa idempotency không tự thay thế CSRF token.

## 10. Luật xử lý khi gặp cùng một khóa

Một thiết kế dễ kiểm tra cần nói rõ các trường hợp:

| Trạng thái phía máy chủ | Cùng key? | Cùng payload hợp lệ? | Kết quả nên làm |
| --- | --- | --- | --- |
| Chưa có request nào | Chưa từng gặp | — | Tiếp nhận và xử lý. |
| Request đã hoàn tất | Có | Có | **Trả lại kết quả cũ**, không tạo tác dụng phụ lần nữa. |
| Request đang xử lý | Có | Có | Chờ có kiểm soát hoặc trả trạng thái đang xử lý để client thử lại; **không chạy song song tác dụng phụ**. |
| Key đã dùng với dữ liệu khác | Có | Không | Từ chối rõ ràng, ví dụ `409 Conflict`, không tùy tiện coi là yêu cầu mới. |
| Người dùng cố ý thực hiện giao dịch mới | Khóa mới | Có thể cùng nội dung | Xử lý theo quy tắc nghiệp vụ; không gộp chỉ do payload giống. |
| Khóa hết thời hạn lưu | Tùy chính sách | — | Không được mặc định có bảo đảm chống trùng vĩnh viễn; cần quy tắc lưu/khóa nghiệp vụ bổ sung. |

Đối với API, ứng dụng có thể trả lại cùng `201`/`200` và tham chiếu tài nguyên; với form điều hướng, có thể trả lại cùng đích `303 See Other`. Quan trọng nhất là **không thực hiện lại tác dụng phụ**.

Nếu xử lý lâu, có thể dùng `202 Accepted` hoặc thông báo “Đang xử lý” cùng URL kiểm tra trạng thái được bảo vệ phù hợp. Không dùng `202` để hứa rằng kết quả đã thành công khi thực tế mới được tiếp nhận.

## 11. Mô hình cơ sở dữ liệu cho khóa idempotency

Ví dụ sơ đồ tối giản theo cú pháp PostgreSQL (minh họa, không phải schema production hoàn chỉnh):

```sql
CREATE TABLE registrations (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id BIGINT NOT NULL,
  course_id TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (user_id, course_id)
);

CREATE TABLE request_receipts (
  user_id BIGINT NOT NULL,
  operation TEXT NOT NULL,
  request_token TEXT NOT NULL,
  payload_fingerprint TEXT NOT NULL,
  state TEXT NOT NULL,
  registration_id BIGINT REFERENCES registrations(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

  PRIMARY KEY (user_id, operation, request_token),
  CHECK (state IN ('processing', 'completed'))
);
```

Ý nghĩa:

- `request_receipts` lưu **dấu vết tiếp nhận** một ý định thao tác.
- Khóa chính tổng hợp ngăn hai request của cùng user, thao tác và token tạo hai receipt riêng.
- `payload_fingerprint` giúp phát hiện việc dùng lại token để gửi **dữ liệu khác**.
- `registration_id` chỉ đến kết quả nghiệp vụ.
- `state` dùng để phân biệt đang xử lý với đã hoàn tất nếu kiến trúc cần.

**Một schema không tự bảo đảm idempotency.** Cần giao thức xử lý receipt và tác dụng phụ đúng thứ tự, bảo đảm atomicity hoặc cơ chế khôi phục. Nếu lưu trạng thái “processing” đã commit rồi crash trước khi ghi kết quả, hệ thống phải biết cách xác định trạng thái kẹt và khôi phục an toàn.

Trong mô hình một database, cách đơn giản và mạnh là **tạo receipt, ghi đăng ký và chuyển receipt thành completed trong cùng một transaction**. Khi transaction chưa commit, receipt ở trạng thái processing chưa được coi là kết quả đã hoàn tất; nếu crash, toàn bộ ghi chưa commit được rollback.

## 12. Thuật toán xử lý một POST trong transaction

Sau đây là **giả mã** mô tả cơ chế cho một thao tác ghi cùng database. Nó không phải mã chạy nguyên xi cho mọi hệ quản trị:

```text
POST /dang-ky
  1. Xác thực phiên và quyền của người dùng.
  2. Kiểm tra CSRF theo cơ chế ứng dụng.
  3. Chuẩn hóa và kiểm tra course_id, request_token.
  4. Tính fingerprint của payload nghiệp vụ.

  BEGIN TRANSACTION

  5. Thử tạo receipt cho (user_id, operation, request_token)
     bằng INSERT ... ON CONFLICT DO NOTHING RETURNING ...

  6. Nếu khóa đã tồn tại:
       - đọc receipt đã commit sau khi xử lý tranh chấp;
       - nếu fingerprint khác: ROLLBACK, từ chối dùng lại key;
       - nếu đã completed: ROLLBACK, trả lại kết quả cũ;
       - nếu vẫn processing: xử lý theo chính sách chờ/khôi phục;
       - KHÔNG ghi đăng ký mới cho cùng ý định.

  7. Nếu đã nhận quyền xử lý key:
       - INSERT registration với UNIQUE(user_id, course_id);
       - nếu registration đã tồn tại, lấy ID bản ghi hợp lệ
         thay vì tạo bản ghi thứ hai;
       - UPDATE receipt thành completed, lưu registration_id;
       - COMMIT.

  8. Trả HTTP 303 tới trang GET hiển thị registration_id.
```

Điểm cốt lõi là bước **claim key phải có bảo vệ unique trong database**. Chỉ đọc “key này chưa tồn tại” rồi mới ghi không đủ để chống đua tranh. Với PostgreSQL, hai transaction cùng chèn một khóa unique có thể phải chờ nhau; transaction thắng mới được ghi tác dụng phụ, transaction còn lại phải lấy kết quả sau khi transaction đầu hoàn tất.

Đối với nhánh xung đột, cần thiết kế đúng mức cô lập (*isolation level*) và thời điểm đọc dữ liệu. Có thể cần đọc lại trong transaction mới khi kết quả của transaction cạnh tranh vừa được commit. Không tự giả định mọi câu lệnh SELECT trong mọi cấu hình isolation sẽ nhìn thấy ngay kết quả mới.

Nếu một thao tác dùng **nhiều database hoặc dịch vụ ngoài**, giao dịch trong một database **không thể tự làm mọi tác dụng phụ trở thành nguyên tử**; phần sau sẽ xử lý giới hạn này.

## 13. Hai request đến cùng thời điểm: điều gì bảo vệ hệ thống?

Dưới đây là diễn biến mong muốn với **cùng user, operation và idempotency key**:

```text
Thời điểm       Request A                   Request B
---------       ---------                   ---------
T1              BEGIN
T2              INSERT receipt K            BEGIN
T3                                           INSERT receipt K
T4                                           (đụng khóa unique,
                                              chờ hoặc xung đột)
T5              INSERT registration
T6              UPDATE receipt completed
T7              COMMIT
T8                                           Đọc receipt K đã hoàn tất
T9              303 -> kết quả #784         303 -> cùng kết quả #784
```

Nếu A bị crash **trước commit**, các ghi nằm trong transaction bị rollback; B có thể tiếp tục xử lý theo cơ chế tranh chấp và thử lại. Không vì A từng bắt đầu ghi mà kết luận kết quả đã tồn tại vĩnh viễn.

Nếu A commit rồi phản hồi biến mất, B thấy receipt đã hoàn tất và trả lại kết quả đó.

**Ràng buộc unique ở database là điểm trọng yếu.** Một biến Boolean trong bộ nhớ tiến trình, một mutex chỉ tồn tại trên một máy ứng dụng hoặc một phép SELECT trước INSERT không đủ nếu hệ thống có nhiều request đồng thời/multiple server.

Đối với hệ thống có cache phân tán hoặc khóa phân tán, khóa có thể hỗ trợ điều phối, nhưng vẫn cần định nghĩa đúng tính nguyên tử, thời hạn lease, khôi phục sau crash và nơi lưu kết quả nghiệp vụ. Không nên thay unique constraint bền vững bằng một khóa hết hạn quá sớm mà không phân tích rủi ro.

## 14. Phản hồi bị mất: retry phải giữ **cùng ý định**

Tình huống quan trọng nhất của idempotency là **không biết kết quả**:

```text
Client gửi K1 + payload P
Máy chủ COMMIT thao tác #784
Phản hồi bị rớt trên mạng
Client timeout (không biết thành công hay thất bại)
Client gửi lại K1 + payload P
Máy chủ trả lại #784, không ghi mới
```

Nếu client **tạo key K2 mỗi lần retry**, backend có thể coi đó là ý định mới và tạo một thao tác thứ hai trong những nghiệp vụ cho phép các lần mua giống nhau. Vì vậy:

- Key mới khi người dùng **cố ý bắt đầu thao tác mới**.
- Giữ key cũ khi **thử lại cùng thao tác chưa rõ kết quả**.
- Nếu kết quả đã rõ, hiển thị kết quả hoặc truy vấn trạng thái thay vì gửi lại POST vô hạn.
- Nếu POST trả lỗi xác thực hoặc payload bị sửa, không gửi lại tự động một cách mù quáng.

Với HTML form, token có thể nằm trong hidden input được render ở lần mở trang. Nếu trang phản hồi lỗi và render lại form, ứng dụng cần quyết định **giữ token hay cấp token mới** dựa trên việc thao tác đã được tiếp nhận/chưa và có thay đổi ý định hay không. Không có một quy tắc “mọi lỗi đều tạo token mới” an toàn cho mọi hệ thống.

## 15. Khóa cũ, thời hạn lưu và thay đổi payload

Kho idempotency có thể cần cơ chế dọn dữ liệu để không tăng vô hạn. Tuy nhiên, **xóa khóa quá sớm mở lại nguy cơ thao tác trùng** nếu một retry cũ đến sau thời hạn lưu.

Thiết kế cần nói rõ:

1. Giới hạn thời gian mà client có thể gửi lại cùng ý định.
2. Thời gian giữ receipt/result của máy chủ phải tương thích với chính sách retry đó.
3. Sau khi hết hạn, hệ thống có chấp nhận cùng token như thao tác mới không? Nếu có, hậu quả nào có thể lặp?
4. Có ràng buộc nghiệp vụ bền vững nào phòng vệ bổ sung không?
5. Có cần lưu kết quả cuối cùng hoặc ID đối tượng dù dữ liệu receipt tạm thời đã dọn không?

**Cùng key nhưng payload khác** là tình huống phải xử lý minh bạch:

```text
K1 + course_id=html-basic  -> đã tạo đăng ký #784
K1 + course_id=html-forms  -> không được im lặng trả #784
                               hoặc tạo thêm đăng ký mới dưới cùng K1
```

Máy chủ có thể trả `409 Conflict` và hướng dẫn client tạo thao tác mới đúng quy trình. Cần so sánh payload theo **ý nghĩa đã chuẩn hóa**, không chỉ dựa vào việc hai chuỗi JSON được sắp thứ tự trường khác nhau.

Không dùng cùng một token cho mọi lần người dùng quay lại biểu mẫu; nếu vậy thao tác mới có thể bị từ chối hoặc nhận lại kết quả cũ.

## 16. Gửi email hoặc gọi dịch vụ ngoài **không nằm trong DB transaction**

Giả sử thao tác đăng ký gồm:

1. INSERT đăng ký vào database.
2. Gửi email xác nhận qua dịch vụ khác.

Nếu làm theo cách đơn giản:

```text
BEGIN TRANSACTION
INSERT registration
Gọi dịch vụ email
COMMIT
```

sẽ có những rủi ro:

- Email đã được gửi nhưng database rollback → **người dùng nhận email cho đăng ký không tồn tại**.
- Database commit thành công nhưng server crash trước khi gửi email → **đăng ký có nhưng thiếu email**.
- Retry gọi dịch vụ email khi không biết kết quả lần trước → **có thể gửi hai email**.

Một transaction SQL thông thường **không bao trùm hệ thống email bên ngoài**. Không thể chỉ bọc mọi thứ trong `BEGIN ... COMMIT` rồi tuyên bố không có tác dụng phụ trùng ở tất cả hệ thống.

### Transactional outbox

Một mẫu phổ biến để kết nối ghi dữ liệu và xử lý hậu kỳ là **transactional outbox**:

```text
Trong cùng DB transaction:
  - INSERT/UPSERT đăng ký
  - INSERT thông điệp outbox "Gửi email xác nhận cho đăng ký #784"
  - COMMIT

Worker:
  - Đọc thông điệp outbox chưa xử lý
  - Gửi email qua nhà cung cấp
  - Ghi nhận trạng thái xử lý
```

Ưu điểm: bản ghi đăng ký và **ý định gửi email** có thể được ghi atomically cùng một database transaction.

Nhưng outbox không tự bảo đảm email chỉ được giao đúng một lần. Nếu worker gửi email xong rồi crash trước khi đánh dấu outbox đã xử lý, worker khác có thể gửi lại. Vì thế phải:

- Gắn **event ID** hoặc khóa nghiệp vụ duy nhất cho thông điệp.
- Bảo vệ việc tạo outbox khỏi trùng (ví dụ `UNIQUE(registration_id, event_type)` nếu nghiệp vụ chỉ cần một email xác nhận cho một đăng ký).
- Áp dụng cơ chế **deduplication ở consumer** hoặc idempotency của nhà cung cấp nếu có.
- Đặt giới hạn retry, quan sát lỗi và xử lý các nhiệm vụ không xác định trạng thái.

Nên diễn đạt bảo đảm thực tế là **kết quả nghiệp vụ chống lặp theo quy tắc rõ ràng**, không hứa “một thông điệp chắc chắn chỉ được giao đúng một lần” khi hệ thống bên ngoài không có cơ chế hỗ trợ tương ứng.

## 17. Thanh toán, đơn hàng và những tác dụng phụ có chi phí

Với thanh toán, việc gửi lệnh hai lần có thể làm phát sinh hai khoản thu — hậu quả nghiêm trọng hơn gửi hai email.

Một số nguyên tắc:

- Tạo **định danh đơn hàng/ý định thanh toán** ổn định phía máy chủ.
- Dùng **idempotency key** với API nhà cung cấp thanh toán nếu API đó hỗ trợ, theo đúng tài liệu và phạm vi của họ.
- Lưu liên kết giữa đơn hàng của hệ thống và giao dịch bên ngoài, để truy vấn lại khi phản hồi bị mất.
- Không coi timeout là bằng chứng “chưa trừ tiền”, cũng không tự tạo lệnh thanh toán mới ngay lập tức.
- Xử lý callback/webhook lặp bằng cách đối chiếu **event ID**, trạng thái hiện tại và quy tắc chuyển trạng thái.
- Xây dựng quy trình đối soát và hoàn tiền cho các sai lệch không thể ngăn bằng kỹ thuật ở một lớp.

Ví dụ bảng quyết định:

| Tình huống | Hành vi không nên làm | Hành vi cần thiết kế |
| --- | --- | --- |
| Lệnh thu tiền timeout | Gửi ngay lệnh thu mới với key mới. | Kiểm tra trạng thái giao dịch/thử lại cùng ý định theo hợp đồng API. |
| Nhận cùng webhook hai lần | Trừ kho hoặc tăng số dư hai lần. | Dedup theo event ID và kiểm tra state transition. |
| Khách nhấn thanh toán hai lần | Tạo hai đơn vì hai POST đến. | Gắn mỗi lần thanh toán với ý định ổn định và backend chống trùng. |
| Nhà cung cấp báo thành công nhưng UI không nhận | Tuyên bố thất bại chắc chắn. | Truy vấn trạng thái từ nguồn đáng tin, trả kết quả chính xác. |

Không dùng hidden input `paid=true` hoặc một giá trị do client gửi làm bằng chứng đã thanh toán. Backend phải xác minh trạng thái qua nguồn dữ liệu/đối tác tin cậy.

## 18. Idempotency không thay thế xác thực, CSRF và kiểm tra dữ liệu

Một khóa idempotency xử lý vấn đề **cùng ý định bị thực hiện lại**. Nó không tự bảo vệ form khỏi mọi rủi ro.

| Mục tiêu | Cơ chế phù hợp | Điều không nên nhầm |
| --- | --- | --- |
| Xác định ai gửi | Authentication/session đáng tin. | Không tin `user_id` trong hidden input. |
| Kiểm tra người dùng được phép thực hiện | Authorization cho thao tác và tài nguyên. | Có token không đồng nghĩa có quyền. |
| Ngăn tấn công giả mạo yêu cầu từ website khác | CSRF defense theo kiến trúc ứng dụng, cookie policies và xác minh origin khi phù hợp. | Idempotency token **không tự là** CSRF token. |
| Phòng dữ liệu sai | Validation và business rules trên server. | `required` hoặc `pattern` không phải ranh giới bảo mật. |
| Ngăn ghi/tác dụng phụ trùng | Unique constraint, idempotency protocol, atomic transaction và xử lý ngoại hệ thống. | Tắt nút Gửi không đủ. |

Với form dùng cookie/session, máy chủ phải triển khai biện pháp chống CSRF phù hợp. Idempotency token có thể là giá trị khó đoán nhưng **mục đích và phạm vi kiểm tra khác CSRF**; không tự kết luận một token làm đủ cả hai nhiệm vụ.

Nếu yêu cầu đăng ký do client gửi `course_id`:

- Máy chủ kiểm tra khóa học có tồn tại và còn cho đăng ký.
- Máy chủ xác định `user_id` từ xác thực, không lấy tin cậy từ form.
- Máy chủ kiểm tra người dùng có quyền đăng ký.
- Máy chủ kiểm tra quy tắc “một lần mỗi người/khóa học” khi ghi.
- Máy chủ kiểm tra token chống lặp và lưu kết quả có thể trả lại.

Bảo vệ chống trùng không được trở thành lý do bỏ qua những kiểm tra này.

## 19. Kịch bản JavaScript gửi API với cùng khóa khi retry

Trong ứng dụng tăng cường bằng JavaScript, một API có thể nhận idempotency key qua header. Đây là **hợp đồng của ứng dụng/API**, không phải header mà mọi server đều tự hiểu.

Ví dụ minh họa:

```javascript
// Key này được tạo một lần cho ý định đăng ký đang diễn ra.
// Dùng lại đúng key cho retry của cùng ý định.
const requestKey = crypto.randomUUID();

async function guiDangKy(courseId) {
  const response = await fetch("/api/registrations", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Idempotency-Key": requestKey
    },
    body: JSON.stringify({ course_id: courseId }),
    credentials: "same-origin"
  });

  if (!response.ok) {
    throw new Error("Không thể xác nhận kết quả đăng ký.");
  }

  return response.json();
}
```

Giới hạn của ví dụ:

1. Nó **chỉ minh họa cách gửi cùng key**, không cài đặt retry, kiểm tra trạng thái hay thông báo cho người dùng.
2. Nếu tạo lại `requestKey` **bên trong hàm** mỗi lần gọi, các lần retry sẽ có key khác và có thể mất ý nghĩa idempotency.
3. `crypto.randomUUID()` phụ thuộc môi trường hỗ trợ và ngữ cảnh bảo mật phù hợp; server vẫn phải kiểm tra key và chống trùng.
4. Nếu tab bị tải lại và ứng dụng mất key trong khi yêu cầu cũ đã commit, retry có thể mang key mới; cần thiết kế lưu/khôi phục ý định phù hợp với rủi ro nghiệp vụ.
5. Nếu API khác origin, việc sử dụng header không thuộc nhóm header đơn giản có thể dẫn tới yêu cầu CORS preflight; server phải cấu hình chính xác khi cần.
6. `fetch()` bị timeout hoặc lỗi mạng không cho biết chắc server đã commit hay chưa. Giao diện nên cung cấp **kiểm tra trạng thái** hoặc retry cùng ý định.

### `form.submit()` và `requestSubmit()`

Nếu JavaScript muốn kích hoạt hành vi gửi form, cần phân biệt:

- `form.requestSubmit()` thực hiện luồng gửi gần với việc kích hoạt một nút submit, có kiểm tra ràng buộc và sự kiện `submit` theo quy tắc.
- `form.submit()` gọi phương thức submit trực tiếp, **không kích hoạt sự kiện `submit` và không chạy constraint validation như thao tác gửi thông thường**.

Không dùng `form.submit()` để “ép gửi lại” một cách mù quáng khi đang xử lý lỗi; nó có thể bỏ qua những lớp kiểm tra/giao diện mà ứng dụng dựa vào. Dù dùng phương thức nào, **máy chủ vẫn là nơi quyết định idempotency**.

## 20. Trải nghiệm người dùng khi thao tác đang xử lý

Trong điều kiện mạng yếu, người dùng cần được biết có chuyện gì đang xảy ra:

- Nút Gửi phải có tên rõ ràng; khi đang xử lý có thể cập nhật thành “Đang xử lý…” một cách nhất quán.
- Có thông báo trạng thái không chỉ dựa vào icon spinner; người dùng công nghệ hỗ trợ cần biết hệ thống đã nhận yêu cầu hay chưa.
- Không hiển thị “Thành công” khi mới **bắt đầu gửi**, trước khi server xác nhận kết quả.
- Sau timeout, không thông báo “Thất bại chắc chắn” nếu tác dụng phụ có thể đã commit.
- Khi được phép thử lại, **giữ cùng key của ý định** và không xóa dữ liệu người dùng nhập một cách không cần thiết.
- Nếu server đã hoàn tất, điều hướng đến một **trang kết quả GET** có trạng thái thực, có phân quyền nếu chứa dữ liệu riêng.
- Nút đang bị disabled cần có cơ chế **khôi phục** khi có lỗi, tránh bẫy người dùng trên form không gửi lại được.

Ví dụ nội dung thông báo phù hợp cho tình huống kết quả chưa rõ:

> Đăng ký đang được kiểm tra. Nếu kết nối bị ngắt, hãy dùng “Kiểm tra trạng thái” trước khi tạo yêu cầu mới.

Trạng thái có thể được cung cấp bằng một trang HTML trên server. Việc dùng `role="status"`/`aria-live="polite"` chỉ cần khi nội dung trạng thái **thực sự cập nhật động**; không nhất thiết có JavaScript mới khiến trang dùng được.

Không cần thiết kế nút “Thử lại” gửi một **key mới** chỉ vì giao diện đang lỗi. Ý định gửi cũ và một ý định gửi mới cần được phân biệt rõ.

## 21. Thử nghiệm chống trùng cần bao phủ đồng thời và sự cố

Không đủ để kiểm thử một thao tác thành công trên mạng tốt. Một kế hoạch thử nghiệm nên chứa ít nhất các trường hợp:

| Ca thử | Thao tác | Kỳ vọng |
| --- | --- | --- |
| Một lần gửi | POST hợp lệ một lần. | Một bản ghi và một kết quả phù hợp. |
| Nhấp đôi rất nhanh | Hai POST cùng key gần như đồng thời. | Một tác dụng phụ, hai phản hồi cùng tham chiếu kết quả. |
| Hai request thực sự song song | Chạy hai request cùng key trên hai kết nối/worker. | Unique/transaction bảo vệ, không phải chỉ kiểm tra trước INSERT. |
| Mất phản hồi sau commit | Máy chủ commit nhưng client không nhận response; client retry cùng key. | Trả kết quả cũ, không tạo thêm bản ghi. |
| Crash trước commit | Dừng tiến trình xử lý trước commit trong môi trường thử. | Rollback hoặc khôi phục theo giao thức, không để trạng thái sai vĩnh viễn. |
| Trùng khóa, payload khác | Gửi cùng key với `course_id` khác. | Từ chối có kiểm soát, không đổi nghĩa thao tác cũ. |
| Key khác nhưng trùng khóa nghiệp vụ | Đăng ký cùng user/course bằng hai key. | Unique nghiệp vụ bảo vệ một đăng ký. |
| Hai ý định hợp lệ khác nhau | Đăng ký hai khóa khác hoặc hai đơn được phép. | Không gộp nhầm hai tác vụ khác. |
| Reload sau thành công | POST xong được `303` đến GET, bấm Reload. | GET kết quả, không POST lại. |
| Mất JavaScript | Tắt JS, gửi form HTML. | Luồng đăng ký và PRG hoạt động nhờ server. |
| Email worker chạy lại | Worker gửi xong nhưng crash trước khi đánh dấu đã xử lý. | Có chiến lược dedup/quan sát, không hứa tuyệt đối nếu nhà cung cấp không hỗ trợ. |
| Mạng chậm, bàn phím | Gửi bằng bàn phím/điện thoại khi kết nối bị giới hạn. | Thông báo rõ, không tạo tác dụng phụ trùng. |

**Cần xác minh bằng dữ liệu tại backend**, ví dụ đếm số registration thật, số receipt đã hoàn tất và số lệnh gửi email/thanh toán. Một giao diện chỉ hiển thị một thẻ kết quả không chứng minh cơ sở dữ liệu không có hai dòng.

Ở môi trường có nhiều server hoặc worker, phải chạy thử cạnh tranh thực tế, bởi lỗi chỉ xuất hiện khi hai xử lý **giao nhau đúng thời điểm**.

## 22. Những lỗi thiết kế dễ gặp

| Lỗi | Vì sao không đủ hoặc nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Tắt nút Gửi bằng JavaScript và coi đó là bảo đảm chống trùng. | Không bảo vệ hai tab, API hay retry sau mất phản hồi. | Backend idempotency + unique/transaction; UI chỉ bổ sung. |
| Kiểm tra `SELECT` xem dữ liệu đã tồn tại rồi `INSERT` không có unique. | Hai request có thể cùng thấy “chưa tồn tại”. | Unique constraint và thao tác atomic. |
| Sinh key mới cho **mỗi lần retry**. | Retry bị coi là thao tác mới. | Giữ key cho cùng ý định. |
| Dùng cùng key cho **mọi thao tác mới**. | Thao tác mới bị gộp với thao tác trước. | Cấp key mới khi người dùng thực sự bắt đầu ý định khác. |
| So sánh payload chỉ bằng chuỗi thô không ổn định. | Thứ tự trường hoặc biểu diễn khác có thể bị coi là khác thao tác. | Chuẩn hóa payload theo hợp đồng nghiệp vụ. |
| Trả kết quả cũ dù cùng key nhưng payload khác. | Người dùng có thể thấy kết quả sai với dữ liệu hiện tại. | Từ chối xung đột hoặc quy trình sửa riêng. |
| Dùng `302` mơ hồ hoặc `307` để cố chuyển POST sang GET. | `307` giữ phương thức; ý nghĩa PRG không như mong đợi. | Dùng `303 See Other` rõ ràng sau POST. |
| Xóa receipt ngay sau khi xử lý xong. | Retry muộn có thể thực hiện lại. | Chính sách lưu phù hợp và bảo vệ nghiệp vụ lâu dài. |
| Chỉ dựa vào khóa RAM hoặc mutex trên một tiến trình. | Không bảo vệ khi nhiều máy/process hoặc crash. | Dùng cơ chế bền vững và atomic. |
| Gửi email trước commit rồi rollback dữ liệu. | Email có thể được gửi cho thao tác chưa tồn tại. | Dùng outbox và consumer có dedup phù hợp. |
| Coi outbox tự bảo đảm email “exactly once”. | Worker có thể gửi xong rồi crash trước khi ghi nhận. | Dedup phía consumer/nhà cung cấp và đối soát. |
| Retry thu tiền bằng key mới sau timeout. | Có thể tạo thêm khoản thu. | Tra cứu kết quả và retry cùng ý định theo hợp đồng đối tác. |
| Coi hidden token là xác thực/ủy quyền/CSRF đầy đủ. | Client có thể sửa token; mục tiêu bảo vệ khác nhau. | Xác thực, phân quyền, CSRF riêng. |
| Ghi “Đăng ký thành công” trước khi server phản hồi. | Gây hiểu nhầm khi request bị từ chối. | Chỉ công bố thành công khi có kết quả xác nhận. |
| Retry vô hạn, không giải thích trạng thái không rõ. | Có thể tăng tải và tạo trải nghiệm không thể kiểm soát. | Giới hạn retry, backoff, trạng thái và lựa chọn hỗ trợ. |

## 23. Case study: đăng ký khóa học chỉ một lần

Giả định hệ thống có quy tắc:

> Mỗi học viên chỉ được đăng ký **một lần cho mỗi mã khóa học**, bất kể gửi bằng bao nhiêu tab. Mỗi đăng ký cần một email xác nhận, nhưng hệ thống không được tạo hai bản ghi đăng ký chỉ vì retry.

Ví dụ:

- Người dùng đã xác thực có `user_id = 42`.
- Khóa học có `course_id = html-basic`.
- Form được render kèm token `K1` dành cho ý định đăng ký.
- Database có unique `(user_id, course_id)` và kho request receipts unique theo `(user_id, operation, key)`.

Quy trình đề xuất:

1. **GET `/khoa-hoc/html-basic/dang-ky`**: server trả form HTML, nhãn, nút, token và các thông tin cần thiết.
2. **POST `/dang-ky`**: server kiểm tra session, CSRF, quyền và giá trị `course_id`.
3. Server nhận **`K1`** và fingerprint của yêu cầu; bắt đầu transaction.
4. Server claim receipt bằng cơ chế unique, tạo hoặc lấy registration theo khóa nghiệp vụ, ghi một outbox event nếu cần và commit.
5. Server trả **`303`** tới `/dang-ky/ket-qua/784`.
6. Nếu POST `K1` đến lần thứ hai, server nhận biết cùng ý định đã hoàn tất và trả **cùng kết quả**, không tạo bản ghi hay outbox event thứ hai.
7. Worker xử lý outbox gửi email, có chiến lược retry/dedup độc lập.
8. Trang GET kết quả hiển thị “Bạn đã đăng ký khóa HTML cơ bản” và có thể được reload an toàn.

Giả sử user 42 cố ý đăng ký khóa `html-forms` ở bước khác: token và payload mới tương ứng với ý định mới, unique nghiệp vụ không cản việc đăng ký một **khóa học khác**.

Nếu user 42 đã đăng ký `html-basic` nhưng gửi lại bằng **key mới** vì mở tab khác, unique `(user_id, course_id)` vẫn bảo vệ một bản ghi. Đây là lý do **khóa nghiệp vụ và idempotency key bổ sung cho nhau**.

### Nếu sau này cho phép đăng ký lại?

Quy tắc “một người/khóa” có thể thay đổi, ví dụ cho phép đăng ký lại sau khi hủy, tham gia kỳ học mới hoặc mua nhiều suất. Khi đó phải thay thiết kế khóa nghiệp vụ: có thể thêm `term_id`, `enrollment_attempt_id`, trạng thái đăng ký hay cấu trúc đơn hàng phù hợp.

Không giữ một unique constraint cũ chỉ vì nó chống trùng tốt về mặt kỹ thuật nhưng lại **chặn nghiệp vụ hợp lệ**.

## 24. Bài thực hành: phân biệt retry và thao tác mới

Dữ liệu của bài là **giả định độc lập**. Không cần truy cập máy chủ thật.

**Bài A — PRG:** Trang gửi `POST /dang-ky` thành công, máy chủ trả trực tiếp HTML “Đã đăng ký” với `200 OK`. Người dùng bấm Reload. Nêu một rủi ro và mô tả luồng PRG thích hợp, bao gồm mã HTTP chuyển hướng.

**Bài B — Race condition:** Hai request cùng `user_id = 42`, `course_id = html-basic` thực hiện `SELECT` thấy chưa có rồi cùng `INSERT`. Chỉ kiểm tra trong mã ứng dụng có đủ không? Đề xuất bảo vệ tại database.

**Bài C — Idempotency key:** Người dùng gửi `K1 + course_id=html-basic`. Server đã commit, nhưng phản hồi bị mất. Client nên retry bằng `K1` hay `K2`? Vì sao?

**Bài D — Key và payload:** `K1` đã dùng để đăng ký `html-basic`. Request khác gửi `K1 + course_id=html-forms`. Server nên âm thầm đăng ký khóa mới hay trả lại kết quả cũ của `html-basic`?

**Bài E — Hai ý định mua giống nhau:** Một sản phẩm cho phép người dùng mua hai lần cùng loại vé. Có nên đặt `UNIQUE(user_id, product_id)` để chống trùng không? Đề xuất cách phân biệt ý định mới và retry.

**Bài F — Email ngoài transaction:** Đăng ký đã commit và worker gửi email xong, nhưng worker crash trước khi đánh dấu outbox hoàn tất. Khi worker chạy lại có thể xảy ra điều gì? Outbox đã bảo đảm giao email đúng một lần chưa?

**Bài G — Giao diện không có JavaScript:** Giả sử JavaScript tắt, người dùng vẫn nhấn nút Gửi trên form HTML. Những lớp nào vẫn có thể chống tác dụng phụ trùng, và điều gì chỉ là cải tiến UX?

**Bài H — Phân tích hệ thống:** Một hệ thống có `UNIQUE(user_id, course_id)` nhưng sau mỗi request POST đến đăng ký đó đều gửi email trực tiếp bất kể INSERT thành công hay xung đột. Hệ thống đã chống được những loại trùng nào, còn tác dụng phụ nào bị lặp?

### Đáp án tự đối chiếu

**Bài A:** Nếu HTML kết quả được trả trực tiếp cho POST, tải lại có thể dẫn đến cảnh báo gửi lại và một POST nữa tùy trình duyệt. Mẫu PRG phù hợp: sau khi ghi thành công, trả `303 See Other` kèm `Location: /dang-ky/ket-qua/784`; trình duyệt GET trang kết quả. Reload trang đó chỉ GET. Tuy nhiên, server vẫn phải chống trùng nếu hai POST cùng đến trước khi có redirect.

**Bài B:** Không đủ. Hai SELECT có thể cùng thấy dữ liệu chưa tồn tại. Thêm unique constraint trên `(user_id, course_id)` và dùng INSERT/upsert có kiểm soát trong transaction. Nếu đã có bản ghi, trả lại kết quả hợp lệ thay vì tạo bản ghi thứ hai.

**Bài C:** Retry cùng **`K1`** và cùng payload/ý định. Nếu đổi thành `K2`, backend có thể coi đó là thao tác mới; với nghiệp vụ cho phép nhiều đơn giống nhau, điều này có thể tạo tác dụng phụ trùng.

**Bài D:** Không làm cả hai việc đó một cách âm thầm. Cùng key nhưng payload khác là xung đột về ý nghĩa. Server nên từ chối rõ ràng, ví dụ `409 Conflict`, và yêu cầu client bắt đầu một thao tác mới với key mới nếu người dùng thực sự muốn đăng ký `html-forms`.

**Bài E:** `UNIQUE(user_id, product_id)` sẽ chặn **hai lần mua hợp lệ**, nên không phù hợp với yêu cầu này. Mỗi lần đặt mua thực sự cần `order_id`/intent ID hoặc idempotency key riêng; retry của cùng đơn dùng lại key của đơn đó. Các ràng buộc khác (tồn kho, giới hạn số vé) do nghiệp vụ quyết định.

**Bài F:** Worker có thể **gửi lại email** vì không biết lần trước đã hoàn thành. Outbox giúp lưu ý định gửi một cách đáng tin cậy cùng bản ghi đăng ký, nhưng không tự bảo đảm email chỉ được giao đúng một lần. Cần event ID, dedup phía consumer/nhà cung cấp nếu có, theo dõi và xử lý lặp.

**Bài G:** Vẫn có thể dùng HTML form với POST, server-side validation, unique constraint, idempotency key lưu trên server và `303` PRG. Vô hiệu hóa nút bằng JavaScript hoặc spinner chỉ là cải tiến UX, không phải lớp bảo vệ chính. Người dùng cần nhận kết quả và thông báo có nghĩa khi mạng lỗi.

**Bài H:** Unique constraint đã bảo vệ **bản ghi đăng ký** khỏi trùng theo cặp user/course. Nhưng logic gửi email trực tiếp sau **mọi POST** vẫn có thể gửi nhiều email xác nhận. Nên gắn ý định email với **sự kiện tạo đăng ký mới thực sự** (ví dụ outbox event unique cho registration) và xử lý worker có dedup.

## 25. Checklist trước khi xuất bản biểu mẫu có tác dụng phụ

- Form tạo/cập nhật dữ liệu có dùng phương thức `POST` phù hợp, còn trang chỉ xem/tìm kiếm dùng `GET` an toàn?
- Sau POST thành công có dùng **`303 See Other`** đến trang kết quả GET để tránh resubmit khi Reload?
- Backend có quy tắc rõ ràng thế nào là **một ý định**, thế nào là thao tác mới?
- Nếu nghiệp vụ cấm dữ liệu trùng, có **unique constraint** đúng khóa nghiệp vụ ngay trong database?
- Có xử lý cạnh tranh hai request đồng thời thay vì chỉ SELECT rồi INSERT?
- Với ý định có thể retry, có idempotency key được tạo đúng thời điểm và **giữ nguyên khi retry cùng ý định**?
- Máy chủ có gắn key với actor, operation và payload fingerprint để không trộn lẫn các yêu cầu?
- Khi cùng key đã completed, có **trả kết quả cũ** mà không chạy lại tác dụng phụ?
- Khi key đang processing hoặc có xung đột, có chính sách chờ/khôi phục/từ chối nhất quán?
- Transaction có gom những ghi **cùng database** cần atomically hoàn tất hay không?
- Với email, webhook, thanh toán hoặc hệ thống ngoài, có outbox, dedup, khóa đối tác và/hoặc cơ chế đối soát phù hợp?
- Chính sách lưu/expire receipt có tương thích thời gian retry và rủi ro trùng?
- Xác thực, phân quyền, CSRF defense và validation trên server có được triển khai riêng, không dựa vào token ẩn như bằng chứng đủ?
- Giao diện có thông báo đang gửi, lỗi không rõ kết quả và cách kiểm tra trạng thái mà **không tự tạo key mới** khi thử lại?
- Nếu CSS/JavaScript không tải, form HTML, nhãn, nút Gửi và luồng backend vẫn hoạt động?
- Đã thử nhấp đôi, hai tab, request đồng thời, timeout sau commit, crash trước commit, payload khác, reload sau PRG và retry của hệ thống ngoài?
- Kết quả kiểm thử có xác nhận **trạng thái database và tác dụng phụ thật**, không chỉ nhìn giao diện?

**Ghi nhớ:** Không thể ngăn tác dụng phụ trùng chỉ bằng `<button disabled>` hoặc một đoạn JavaScript. **PRG với `303`** tránh gửi lại POST khi tải lại trang kết quả; **unique constraint và transaction** ngăn hai request đồng thời tạo dữ liệu trùng theo quy tắc nghiệp vụ; **idempotency key** giúp cùng một ý định được retry mà không thực hiện lại tác dụng phụ. Với email, thanh toán và hệ thống ngoài, cần thêm cơ chế outbox/dedup/đối soát vì transaction trong một database không bao trùm mọi dịch vụ. HTML gốc phải luôn có nhãn, nút gửi và kết quả rõ ràng để người dùng vẫn thao tác được khi tải chậm hoặc gặp lỗi.
