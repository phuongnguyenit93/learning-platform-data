# Tái sử dụng dữ liệu đã nhập trong cùng quy trình theo WCAG 2.2 bằng điền sẵn hoặc cho chọn lại

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Diễn giải **WCAG 2.2, tiêu chí 3.3.7 Redundant Entry (mức A)** và xác định khi nào người dùng đang bị yêu cầu nhập lại thông tin trong cùng một quy trình.
- Phân biệt ba thiết kế: **không hỏi lại**, **điền sẵn thông tin đã có**, hoặc **cho người dùng chọn lại thông tin trước đó**.
- Nhận biết đúng ba ngoại lệ của tiêu chí: nhập lại thiết yếu; cần thiết để bảo đảm bảo mật nội dung; hoặc thông tin đã nhập trước đó không còn hợp lệ.
- Tạo luồng biểu mẫu nhiều bước với `<form>`, `<label>`, `<fieldset>`, `<legend>`, `value`, `selected`, `checked` và hành vi gửi gốc không phụ thuộc JavaScript.
- Giữ các giá trị hợp lệ sau lỗi xác thực phía máy chủ và cung cấp liên kết sửa thông tin, thay vì bắt điền lại toàn bộ biểu mẫu.
- Hiểu vì sao `autocomplete` hữu ích nhưng **không tự đáp ứng 3.3.7**, và vì sao quy trình có thể vượt nhiều URL hoặc domain.
- Bảo vệ dữ liệu được tái sử dụng bằng kiểm tra quyền, giới hạn lưu giữ, escape đầu ra, quản lý phiên và không tin trường `hidden`.
- Tự kiểm tra khả năng tiếp cận, tính toàn vẹn của giá trị được tái sử dụng và hoạt động khi CSS/JavaScript tải thất bại.

Bài thuộc chương **Thiết kế dữ liệu nhập** của module **WEB_HTML**. Module hướng đến tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời xem xét cách trình duyệt phân tích HTML thành DOM và tải tài nguyên để trang còn dùng được khi tải chậm hoặc gặp lỗi. Bài này tập trung vào **tái sử dụng dữ liệu trong một quy trình thực**; việc HTML trình bày lại giá trị phải được kết nối với cách máy chủ nhận, lưu tạm và kiểm tra dữ liệu.

## 1. Vấn đề của việc yêu cầu nhập lại

Hãy hình dung một quy trình đăng ký nhận tài liệu in:

~~~text
Bước 1: Liên hệ
  Họ tên: Lê An
  Email: an@example.org
  Địa chỉ: 12 Đường Minh Họa, Quận Ví Dụ
               │
               ▼
Bước 2: Địa chỉ nhận tài liệu
  Họ tên: [gõ lại]
  Email:  [gõ lại]
  Địa chỉ: [gõ lại cùng địa chỉ]
               │
               ▼
Bước 3: Xác nhận
  Email: [gõ lại lần nữa]
~~~

Ở bước 1, người dùng đã cung cấp thông tin; các bước sau yêu cầu ghi nhớ rồi nhập lại **chính dữ liệu ấy**. Điều này làm tăng sai sót và gánh nặng thao tác, nhất là với người dùng có khó khăn về trí nhớ, nhận thức hoặc vận động, người dùng điều khiển giọng nói và bàn phím, hoặc người sử dụng màn hình nhỏ.

Một quy trình tốt hơn có thể:

1. **Không yêu cầu lại** tên/email nếu bước sau không cần người dùng chỉnh sửa.
2. **Điền sẵn** tên/email trong biểu mẫu chỉnh sửa.
3. **Cho chọn lại** địa chỉ đã có, chẳng hạn “Dùng địa chỉ đã nhập ở bước trước”.
4. Chỉ yêu cầu nhập mới khi người dùng muốn đổi, hoặc một ngoại lệ có cơ sở của tiêu chí được áp dụng.

**Tái sử dụng không đồng nghĩa khóa dữ liệu vĩnh viễn.** Người dùng vẫn cần khả năng xem lại và sửa các thông tin có thể đã thay đổi.

## 2. WCAG 2.2 SC 3.3.7 Redundant Entry yêu cầu điều gì?

**WCAG 2.2 – Success Criterion 3.3.7 Redundant Entry (Level A)** nói về thông tin đã được người dùng **nhập hoặc được cung cấp cho người dùng** mà phải nhập lại **trong cùng một quy trình**. Khi trường hợp này xảy ra, website phải **tự điền** hoặc **cung cấp cho người dùng khả năng chọn lại** thông tin cũ, trừ các ngoại lệ được quy định.

Đây là phần diễn giải tiếng Việt; văn bản chuẩn có tại [W3C WCAG 2.2, SC 3.3.7](https://www.w3.org/TR/WCAG22/#redundant-entry).

### 2.1. Hai cách chính để đáp ứng

| Cách xử lý | Ví dụ trong quy trình | Người dùng phải làm gì? |
| --- | --- | --- |
| **Auto-populated** – điền sẵn | Trường email ở bước 2 mang `value="an@example.org"` lấy từ bước 1. | Kiểm tra, giữ nguyên hoặc sửa. |
| **Available to select** – có sẵn để chọn | Trang giao hàng cho phép chọn địa chỉ liên hệ vừa nhập. | Chọn địa chỉ đã có thay vì gõ lại. |
| **Không yêu cầu lại** | Bước cuối chỉ hiển thị email để xem lại và nút xác nhận. | Không nhập lặp; có thể chọn “Sửa email” nếu cần. |

Lựa chọn thứ ba là thiết kế để **loại bỏ nhu cầu nhập trùng**, phù hợp với mục tiêu của tiêu chí. Không nhất thiết tạo thêm ô dữ liệu chỉ để chứng minh ứng dụng có cơ chế tự điền.

### 2.2. Ba ngoại lệ, không tự mở rộng

Tiêu chí cho phép ngoại lệ khi:

- **Nhập lại là thiết yếu** đối với nội dung/chức năng, ví dụ bài kiểm tra trí nhớ thực sự đánh giá khả năng nhớ.
- **Nhập lại cần thiết để bảo đảm bảo mật nội dung**, ví dụ trường hợp bảo mật đặc thù khi xác nhận mật khẩu mới bị che.
- **Thông tin đã nhập trước đó không còn hợp lệ**, ví dụ một lựa chọn hết hạn hoặc không còn được chấp nhận.

“Dễ triển khai hơn”, “đội sản phẩm muốn chắc chắn”, “vì ứng dụng chưa có trạng thái”, hoặc “vì đây là thông tin cá nhân” **không phải ngoại lệ mặc định**. Cần đánh giá đúng hoàn cảnh thực tế.

### 2.3. Các tiêu chí liên quan nhưng không đồng nghĩa

| Tiêu chí | Mục tiêu chính |
| --- | --- |
| **3.3.7 Redundant Entry (A)** | Không bắt nhớ và nhập lại cùng thông tin trong cùng quy trình khi không thuộc ngoại lệ. |
| **1.3.5 Identify Input Purpose (AA)** | Xác định mục đích của những trường thu thập thông tin người dùng thuộc phạm vi tiêu chí, có thể dùng `autocomplete` chuẩn. |
| **3.3.1 Error Identification (A)** | Nêu được trường/lỗi đầu vào khi lỗi được phát hiện tự động. |
| **3.3.3 Error Suggestion (AA)** | Đưa gợi ý sửa phù hợp khi có thể. |
| **3.3.8 Accessible Authentication (Minimum) (AA)** | Giảm rào cản xác thực bằng kiểm tra chức năng nhận thức; không giống yêu cầu giữ thông tin biểu mẫu thông thường. |

Khi đánh giá, phân biệt **ngữ nghĩa trường nhập**, **lỗi đầu vào**, **lỗi phải nhập lại** và **quy trình đăng nhập**; không dùng một thuộc tính để tuyên bố đã giải quyết tất cả.

## 3. Xác định phạm vi “cùng quy trình”

Theo định nghĩa trong WCAG, *process* là chuỗi hành động cần thiết để hoàn tất một hoạt động. Nó có thể gồm nhiều trang, nhiều bước hoặc một dịch vụ bên thứ ba tham gia vào cùng luồng.

~~~text
Hoạt động: Đăng ký nhận tài liệu
  ├─ Bước 1: Cung cấp liên hệ
  ├─ Bước 2: Chọn địa chỉ nhận
  ├─ Bước 3: Chọn phương thức thanh toán (nếu cần)
  └─ Bước 4: Xác nhận kết quả
~~~

Như vậy:

- Bước 1 và bước 3 là hai URL khác nhau **không có nghĩa** chúng là hai quy trình độc lập.
- Một luồng checkout đi qua nhà cung cấp thanh toán bên thứ ba **vẫn có thể là cùng quy trình**.
- Trang nhập lại cùng dữ liệu sau lỗi validation cũng nằm trong hoạt động đang tiến hành.
- Nếu người dùng đóng phiên, rời quy trình rồi quay lại thực hiện một hoạt động riêng, **SC 3.3.7 không tự yêu cầu lưu dữ liệu giữa các phiên**.

Với dữ liệu trước đó do hệ thống cung cấp, ví dụ **mã hồ sơ DN-204 được cấp ngay trong bước 1**, bước 3 không nên bắt người dùng nhớ mã rồi gõ lại. Nên điền sẵn hoặc hiển thị mã để chọn/copy.

### Bảng nhận diện

| Tình huống | Có khả năng là nhập lặp trong cùng quy trình? | Cách giải quyết |
| --- | --- | --- |
| Nhập email bước 1, bước 2 đòi email giống hệt. | Có. | Điền sẵn hoặc không hỏi lại. |
| Địa chỉ thanh toán có thể là địa chỉ giao hàng đã nhập. | Có. | Checkbox/radio “Dùng địa chỉ đã nhập”. |
| Server báo một trường lỗi và xóa tất cả các trường hợp lệ. | Có. | Giữ lại các giá trị không sai. |
| Hệ thống cung cấp một mã ở bước 1, cần mã ở bước 3. | Có. | Hiển thị để chọn hoặc tự điền. |
| Người dùng quay lại một thủ tục độc lập sau khi kết thúc phiên. | Không mặc nhiên. | Không bắt buộc lưu liên phiên theo 3.3.7. |
| Trò chơi yêu cầu nhớ chuỗi đáp án. | Ngoại lệ có thể áp dụng. | Đánh giá tính thiết yếu của thao tác nhập lại. |

Giải thích W3C còn lưu ý: trường hợp người dùng **tải một tệp** lên rồi bị hỏi những thông tin chưa từng nhập như một trường không thể tự động đánh giá y hệt trường hợp nhập lặp, vì phương thức cung cấp dữ liệu đã khác. Hãy xem nội dung thực và nguồn dữ liệu đã có, tránh áp dụng kết luận máy móc.

## 4. Ba mẫu HTML nên áp dụng

### 4.1. Không hỏi lại: hiển thị tóm tắt

~~~html
<section aria-labelledby="review-title">
  <h2 id="review-title">Kiểm tra thông tin</h2>

  <dl>
    <dt>Người đăng ký</dt>
    <dd>Lê An</dd>

    <dt>Email</dt>
    <dd>an@example.org</dd>
  </dl>

  <p>
    <a href="/dang-ky/sua-lien-he">Sửa thông tin liên hệ</a>
  </p>

  <form action="/dang-ky/xac-nhan" method="post">
    <button type="submit">Xác nhận đăng ký</button>
  </form>
</section>
~~~

**Dữ liệu trên là ví dụ của HTML do backend render** sau khi xác định phiên đăng ký. Server cần tự giữ thông tin liên quan; không thể suy ra rằng đoạn HTML tĩnh có thể lưu và tái sử dụng dữ liệu cho người dùng thật.

### 4.2. Điền sẵn: giữ quyền sửa

~~~html
<form action="/dang-ky/cap-nhat" method="post">
  <h2>Kiểm tra thông tin liên hệ</h2>

  <label for="edit-name">Họ và tên</label>
  <input
    id="edit-name"
    name="full_name"
    type="text"
    autocomplete="name"
    value="Lê An"
    required>

  <label for="edit-email">Email</label>
  <input
    id="edit-email"
    name="email"
    type="email"
    autocomplete="email"
    value="an@example.org"
    required>

  <button type="submit">Lưu thay đổi</button>
</form>
~~~

Ở ứng dụng thật, server điền giá trị từ **dữ liệu đã nhập trong quy trình**, không dùng cùng một chuỗi viết cứng cho mọi người. Giá trị phải được **escape theo ngữ cảnh thuộc tính HTML** để không tạo XSS.

### 4.3. Chọn lại: lấy dữ liệu theo định danh của phiên

~~~html
<fieldset>
  <legend>Chọn địa chỉ nhận</legend>

  <p id="previous-address">
    Địa chỉ đã nhập ở bước trước:
    12 Đường Minh Họa, Quận Ví Dụ.
  </p>

  <label>
    <input
      type="radio"
      name="address_choice"
      value="reuse"
      aria-describedby="previous-address"
      checked>
    Dùng địa chỉ đã nhập
  </label>

  <label>
    <input
      type="radio"
      name="address_choice"
      value="new">
    Nhập địa chỉ khác
  </label>
</fieldset>
~~~

Đây là **phần nhóm lựa chọn**, cần được đặt trong một `<form>` của bước tương ứng. Khi gửi `address_choice=reuse`, backend phải lấy địa chỉ đã lưu trong đúng quy trình, chứ **không tiếp tục yêu cầu chuỗi địa chỉ đó ở một trường khác**.

### 4.4. Những cách “có sẵn để chọn” khác

W3C không bắt buộc chỉ được dùng radio/checkbox. Trong cùng trang đang yêu cầu thông tin, có thể cung cấp:

- `<select>` với các hồ sơ/dữ liệu vừa tạo.
- Checkbox chọn dùng thông tin đã nhập.
- Một vùng hiển thị rõ nội dung trước đó để người dùng chọn văn bản và sao chép; cách này hợp lệ trong ngữ cảnh được mô tả nhưng có thể tốn thao tác hơn.
- Một phần có thể mở/đóng, ví dụ `<details>`, chứa dữ liệu đã có.

Tài liệu Understanding của W3C nhấn mạnh thông tin **available to select** nên nằm trên **cùng trang** với nơi người dùng cần dùng lại, lý tưởng là hiển thị trực tiếp và gần trường liên quan.

## 5. Ví dụ quy trình hai bước không cần JavaScript

Bài toán: ở **bước 1**, người dùng nhập liên hệ; ở **bước 2**, họ quyết định dùng địa chỉ đó làm địa chỉ giao hàng hoặc nhập địa chỉ mới. Các URL là minh họa; backend cần triển khai các route và lưu trạng thái quy trình một cách an toàn.

### 5.1. Trang bước 1 — Nhập thông tin một lần

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Bước 1 — Thông tin liên hệ</title>
  </head>

  <body>
    <main>
      <h1>Đăng ký nhận tài liệu — Bước 1/3</h1>
      <p>Hãy cung cấp thông tin liên hệ để nhận tài liệu.</p>

      <form action="/dang-ky/buoc-1" method="post">
        <p>
          <label for="step1-name">Họ và tên</label>
          <input
            id="step1-name"
            name="full_name"
            autocomplete="name"
            required>
        </p>

        <p>
          <label for="step1-email">Email</label>
          <input
            id="step1-email"
            name="email"
            type="email"
            autocomplete="email"
            required>
        </p>

        <p>
          <label for="step1-address">Địa chỉ liên hệ</label>
          <input
            id="step1-address"
            name="contact_address"
            autocomplete="street-address"
            required>
        </p>

        <button type="submit">Tiếp tục</button>
      </form>
    </main>
  </body>
</html>
~~~

Khi nhấn **Tiếp tục**, trình duyệt có thể gửi:

~~~text
POST /dang-ky/buoc-1

full_name=Lê An
email=an@example.org
contact_address=12 Đường Minh Họa, Quận Ví Dụ
~~~

Khối trên là **các cặp tên–giá trị đã giải mã cho dễ đọc**, không phải chuỗi byte POST mã hóa thật.

Backend phải kiểm tra giá trị, gắn trạng thái với phiên/hồ sơ đang thực hiện, rồi có thể trả chuyển hướng `303 See Other` sang trang bước 2. **HTML không tự tạo kho dữ liệu giữa các URL**; nếu không có backend phù hợp, luồng nhiều bước không chạy hoàn chỉnh.

### 5.2. Trang bước 2 — Dùng lại hoặc nhập địa chỉ khác

Giả sử backend đã lưu:

~~~text
Người đăng ký: Lê An
Email: an@example.org
Địa chỉ liên hệ: 12 Đường Minh Họa, Quận Ví Dụ
~~~

Backend render HTML:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Bước 2 — Địa chỉ nhận tài liệu</title>
  </head>

  <body>
    <main>
      <h1>Đăng ký nhận tài liệu — Bước 2/3</h1>

      <p>
        Người đăng ký: <strong>Lê An</strong>.
        Email: <strong>an@example.org</strong>.
      </p>

      <form action="/dang-ky/buoc-2" method="post">
        <fieldset>
          <legend>Chọn địa chỉ giao hàng</legend>

          <p id="old-address">
            Địa chỉ đã nhập:
            <strong>12 Đường Minh Họa, Quận Ví Dụ</strong>.
          </p>

          <label>
            <input
              id="reuse-address"
              type="radio"
              name="address_choice"
              value="reuse"
              aria-describedby="old-address"
              checked>
            Dùng địa chỉ đã nhập ở bước 1
          </label>

          <label>
            <input
              type="radio"
              name="address_choice"
              value="new">
            Dùng một địa chỉ khác
          </label>
        </fieldset>

        <fieldset id="new-address-fields">
          <legend>
            Địa chỉ mới (chỉ điền khi đã chọn địa chỉ khác)
          </legend>

          <label for="new-address">Địa chỉ mới</label>
          <input
            id="new-address"
            name="shipping_address"
            autocomplete="shipping street-address">

          <label for="shipping-note">Ghi chú giao hàng</label>
          <textarea
            id="shipping-note"
            name="shipping_note"
            rows="3"></textarea>
        </fieldset>

        <button type="submit">Tiếp tục xác nhận</button>
      </form>

      <p>
        <a href="/dang-ky/sua-lien-he">
          Quay lại sửa thông tin liên hệ
        </a>
      </p>
    </main>
  </body>
</html>
~~~

Điểm cần hiểu:

- Dữ liệu cũ xuất hiện trên **cùng trang** với radio chọn lại, giúp người dùng nhận ra chính xác họ đang dùng dữ liệu gì.
- Nếu `address_choice=reuse`, người dùng **không cần gõ lại địa chỉ**.
- Nếu `address_choice=new`, người dùng nhập `shipping_address`.
- Trường địa chỉ mới **không có `required` cố định**: nếu luôn required thì trình duyệt có thể chặn gửi khi người dùng đang chọn reuse; backend phải kiểm tra **có điều kiện**.
- Khi không có JavaScript, nhóm nhập mới luôn hiện nhưng vẫn có hướng dẫn rõ: chỉ điền nếu dùng địa chỉ khác.
- Liên kết quay lại phải dẫn tới biểu mẫu **đã điền sẵn** từ dữ liệu trong quy trình, không đưa người dùng về form trắng.

### 5.3. Logic xử lý phía máy chủ

~~~text
POST /dang-ky/buoc-2
  1. Tìm trạng thái đăng ký thuộc phiên/người dùng hiện tại.
  2. Kiểm tra address_choice trong request.

  Nếu address_choice = reuse:
      lấy contact_address đã lưu ở bước 1;
      bỏ qua shipping_address nếu request vẫn chứa trường này.

  Nếu address_choice = new:
      yêu cầu shipping_address không rỗng, đúng quy tắc;
      dùng địa chỉ mới sau khi kiểm tra.

  Nếu lựa chọn khác:
      trả thông báo lỗi và yêu cầu chọn lại.

  3. Lưu trạng thái đã xử lý.
  4. Hiển thị bước xác nhận với địa chỉ cuối cùng.
~~~

Server **không được tin** một mã lựa chọn hay ID gửi lên là bằng chứng quyền truy cập. Nó phải xác nhận dữ liệu cũ thực sự thuộc hồ sơ/phiên hiện tại.

### 5.4. Trang bước 3 — Xem lại mà không gõ lại

~~~html
<main>
  <h1>Xem lại đăng ký — Bước 3/3</h1>

  <dl>
    <dt>Người đăng ký</dt>
    <dd>Lê An</dd>

    <dt>Email</dt>
    <dd>an@example.org</dd>

    <dt>Địa chỉ nhận</dt>
    <dd>12 Đường Minh Họa, Quận Ví Dụ</dd>
  </dl>

  <p>
    <a href="/dang-ky/sua-lien-he">
      Sửa thông tin liên hệ
    </a>
    <a href="/dang-ky/sua-dia-chi">
      Sửa địa chỉ nhận
    </a>
  </p>

  <form action="/dang-ky/xac-nhan" method="post">
    <button type="submit">Xác nhận đăng ký</button>
  </form>
</main>
~~~

Đây là trang xem lại, không có lý do phải nhập lần ba. Hành động **Sửa** phải mở ra form có dữ liệu trước đó. Máy chủ phải xác thực thao tác xác nhận và trả kết quả thật thay vì chỉ hiển thị “thành công” khi chưa xử lý.

### 5.5. Luồng HTTP đầy đủ

~~~text
GET  /dang-ky             → Trang bước 1
POST /dang-ky/buoc-1       → Kiểm tra, lưu trạng thái tạm
303  → GET /dang-ky/dia-chi
                          → Trang bước 2 với thông tin cũ
POST /dang-ky/buoc-2       → Xử lý reuse/new
303  → GET /dang-ky/xem-lai
                          → Trang bước 3
POST /dang-ky/xac-nhan     → Xử lý xác nhận
303  → GET /dang-ky/hoan-tat
                          → Trang kết quả
~~~

Đây là **mô hình Post/Redirect/Get minh họa**. Nó không tự xuất hiện khi chỉ viết thẻ `<form>`; backend phải cung cấp các route, quyền truy cập, kiểm tra dữ liệu và phản hồi tương ứng.

## 6. Giữ lại dữ liệu khi server báo lỗi

Một tình huống đặc biệt quan trọng của 3.3.7: người dùng đã nhập **tất cả trường**, nhưng server chỉ từ chối **một trường**. Nếu trang lỗi xóa hết tên/email/ghi chú, người dùng bị buộc nhập lặp một lượng lớn dữ liệu vẫn hợp lệ.

### 6.1. Phản hồi không tốt

~~~html
<h1>Chưa thể gửi</h1>
<p>Mã bưu chính không hợp lệ. Hãy điền lại toàn bộ biểu mẫu.</p>

<form action="/dang-ky/buoc-1" method="post">
  <label for="blank-name">Họ tên</label>
  <input id="blank-name" name="full_name">

  <label for="blank-email">Email</label>
  <input id="blank-email" name="email">

  <label for="blank-postal">Mã bưu chính</label>
  <input id="blank-postal" name="postal_code">

  <button type="submit">Gửi lại</button>
</form>
~~~

**Lỗi** nằm ở mã bưu chính; việc xóa tên/email không giúp sửa lỗi.

### 6.2. Phản hồi tốt hơn: giá trị được giữ và lỗi đúng trường

~~~html
<main>
  <h1>Kiểm tra lại đăng ký</h1>

  <section aria-labelledby="errors-title">
    <h2 id="errors-title">Có một thông tin cần sửa</h2>
    <p>
      <a href="#postal-retry">
        Mã bưu chính chưa thuộc khu vực có thể nhận tài liệu.
      </a>
    </p>
  </section>

  <form action="/dang-ky/buoc-1" method="post">
    <div>
      <label for="name-retry">Họ và tên</label>
      <input
        id="name-retry"
        name="full_name"
        value="Lê An"
        autocomplete="name"
        required>
    </div>

    <div>
      <label for="email-retry">Email</label>
      <input
        id="email-retry"
        name="email"
        type="email"
        value="an@example.org"
        autocomplete="email"
        required>
    </div>

    <div>
      <label for="postal-retry">Mã bưu chính</label>
      <p id="postal-error">
        Hãy nhập mã thuộc khu vực được hỗ trợ.
      </p>
      <input
        id="postal-retry"
        name="postal_code"
        inputmode="numeric"
        value="000000"
        aria-invalid="true"
        aria-describedby="postal-error"
        required>
    </div>

    <button type="submit">Kiểm tra lại</button>
  </form>
</main>
~~~

Đây là **trang lỗi được backend render** với dữ liệu minh họa. Máy chủ phải **escape giá trị** theo ngữ cảnh HTML khi đưa dữ liệu người dùng vào thuộc tính, tránh tạo lỗ hổng XSS.

- Tên và email vẫn còn, người dùng không phải nhập lại.
- Trường sai giữ giá trị để người dùng xem điều đã nhập, đồng thời được mô tả bằng lỗi rõ ràng.
- `aria-invalid="true"` chỉ áp cho trường thực sự sai, không gắn mọi trường.
- `aria-describedby` kết nối thông báo lỗi và điều khiển.
- Link trong tóm tắt dẫn tới đúng trường cần sửa.

Với dữ liệu nhạy cảm như mật khẩu hoặc thông tin thanh toán, **không tự động lưu/điền lại mọi thứ**. Cần xét ngoại lệ bảo mật và quy định xử lý dữ liệu đặc thù, nhưng cũng tránh xóa những trường khác không nhạy cảm và còn hợp lệ.

### 6.3. Mỗi loại điều khiển giữ giá trị theo cách khác nhau

~~~html
<label for="retry-note">Ghi chú</label>
<textarea id="retry-note" name="note" rows="4">Xin nhận tài liệu bản in.</textarea>

<label for="retry-region">Khu vực</label>
<select id="retry-region" name="region">
  <option value="north" selected>Miền Bắc</option>
  <option value="south">Miền Nam</option>
</select>

<label>
  <input
    type="checkbox"
    name="notify_email"
    value="yes"
    checked>
  Nhận thông báo qua email
</label>
~~~

- `<input>`: giá trị thường đặt trong `value`.
- `<textarea>`: nội dung mặc định đặt **giữa thẻ mở và thẻ đóng**, không dùng một thuộc tính `value` trong HTML nguồn.
- `<select>`: dùng `selected` trên option tương ứng.
- Checkbox và radio: dùng `checked` để giữ lựa chọn.

Các giá trị hiển thị trong phản hồi **phải được lấy từ trạng thái đúng của quy trình, xác thực và xuất an toàn**, không viết cứng các lựa chọn minh họa cho mọi người dùng.

## 7. Vì sao `autocomplete` chưa đủ cho 3.3.7?

Ví dụ:

~~~html
<label for="customer-email">Email</label>
<input
  id="customer-email"
  name="email"
  type="email"
  autocomplete="email">

<label for="shipping-line">Địa chỉ giao hàng</label>
<input
  id="shipping-line"
  name="shipping_address"
  autocomplete="shipping address-line1">
~~~

`autocomplete` giúp trình duyệt nhận biết **mục đích trường**, có thể gợi ý dữ liệu đã lưu và hỗ trợ nhiều người dùng. Nhưng theo tài liệu Understanding của W3C, **chỉ dựa vào khả năng tự điền từ trình duyệt không đủ để thỏa 3.3.7** khi website yêu cầu lặp dữ liệu: website phải đưa thông tin trước đó vào luồng hoặc không yêu cầu lại.

| Giải pháp | Cơ chế | Có đáp ứng mục tiêu 3.3.7 trong trường hợp cần dùng lại? |
| --- | --- | --- |
| Chỉ viết `autocomplete="email"` | Browser có thể gợi ý từ lịch sử/profiles. | **Không đủ** nếu không có cơ chế của website. |
| Server render `value` từ bước trước | Website cung cấp lại dữ liệu. | Có thể đáp ứng. |
| Radio “Dùng địa chỉ đã nhập” | Website cung cấp lựa chọn và thực sự dùng dữ liệu đó. | Có thể đáp ứng. |
| Chỉ hiển thị email để xác nhận | Không còn yêu cầu nhập lặp. | Giải quyết bằng cách bỏ yêu cầu thừa. |
| JS lấy dữ liệu trong trạng thái ứng dụng rồi điền | Website điền sẵn, nếu hoạt động đúng. | Có thể đáp ứng, nhưng phải chú ý phương án không JS và lỗi tải tài nguyên. |

Gợi ý tự động điền phụ thuộc cài đặt, trình duyệt, thiết bị và sự đồng ý của người dùng. Đây là lý do **không thể đánh đồng một khả năng tùy chọn của browser với thiết kế giữ dữ liệu của ứng dụng**.

## 8. Trường hợp dữ liệu do website cung cấp ở bước trước

Không chỉ dữ liệu do người dùng gõ mới có thể được tái sử dụng. Ví dụ ở bước 1 website đã cấp mã hồ sơ:

~~~html
<section aria-labelledby="new-profile-title">
  <h2 id="new-profile-title">Đã tạo hồ sơ</h2>
  <p>
    Mã hồ sơ của bạn:
    <strong>DN-204</strong>
  </p>
  <p>Hãy tiếp tục hoàn thiện thông tin đại diện.</p>
  <a href="/ho-so/thong-tin-dai-dien">Tiếp tục</a>
</section>
~~~

Nếu bước sau cần mã `DN-204`, đừng yêu cầu người dùng ghi nhớ và gõ lại. Có thể điền sẵn:

~~~html
<form action="/ho-so/hoan-thanh" method="post">
  <label for="profile-code">Mã hồ sơ</label>
  <input
    id="profile-code"
    name="profile_code"
    value="DN-204"
    readonly>

  <button type="submit">Hoàn thành</button>
</form>
~~~

**Quan trọng:** `readonly` không phải cơ chế bảo mật: người dùng vẫn có thể sửa HTTP request. Nếu mã hồ sơ là định danh quyền truy cập, backend phải xác minh nó thuộc đúng người dùng/quy trình và không tin rằng nó hợp lệ chỉ vì có mặt trong HTML. Tốt hơn, nếu mã không cần người dùng chỉnh, server có thể **hiển thị mã dưới dạng văn bản và tự dùng trạng thái server**, không cần gửi lại mã qua input.

### Chọn từ một bộ dữ liệu đã có

~~~html
<form action="/ho-so/chon" method="post">
  <label for="profile-choice">Chọn hồ sơ cần tiếp tục</label>
  <select id="profile-choice" name="profile_choice" required>
    <option value="">-- Chọn hồ sơ --</option>
    <option value="current-profile" selected>
      Hồ sơ vừa tạo — DN-204
    </option>
    <option value="another-profile">
      Chọn hồ sơ khác
    </option>
  </select>

  <button type="submit">Tiếp tục</button>
</form>
~~~

`current-profile` chỉ là mã lựa chọn. Server cần đối chiếu lựa chọn với dữ liệu hồ sơ thực và quyền của phiên; không dùng giá trị gửi lên làm nguồn duy nhất để xác định người dùng có quyền truy cập hồ sơ nào.

## 9. Checkbox “Dùng địa chỉ trước đó”: không cần JavaScript vẫn hoạt động

Một mẫu thương mại điện tử quen thuộc:

~~~html
<form action="/don-hang/chon-dia-chi" method="post">
  <h2>Địa chỉ giao hàng</h2>

  <p id="saved-address-summary">
    Địa chỉ liên hệ đã nhập:
    12 Đường Minh Họa, Quận Ví Dụ.
  </p>

  <label for="same-as-contact">
    <input
      id="same-as-contact"
      type="checkbox"
      name="same_as_contact"
      value="yes"
      aria-describedby="saved-address-summary"
      checked>
    Dùng địa chỉ liên hệ cho giao hàng
  </label>

  <fieldset id="alternate-fields">
    <legend>Địa chỉ khác (chỉ nhập khi bỏ chọn)</legend>

    <label for="alternate-address">Địa chỉ mới</label>
    <input
      id="alternate-address"
      name="alternate_address"
      autocomplete="shipping street-address">
  </fieldset>

  <button type="submit">Tiếp tục</button>
</form>
~~~

Trong trường hợp không JavaScript:

1. Nếu checkbox được chọn, trình duyệt gửi cặp `same_as_contact=yes`.
2. Backend đọc lựa chọn, **dùng địa chỉ liên hệ đã lưu trong quy trình** làm địa chỉ giao hàng.
3. Nếu checkbox không được chọn, cặp `same_as_contact` thường **không xuất hiện** trong dữ liệu form.
4. Backend phải yêu cầu và xác thực `alternate_address` khi người dùng chọn địa chỉ khác.
5. Các trường của nhánh mới không đặt `required` cố định vì sẽ ngăn gửi khi checkbox đã được chọn; việc kiểm tra có điều kiện phải được thực hiện ở server.

**Chỉ có checkbox chưa đủ.** Nếu người dùng chọn “Dùng địa chỉ cũ” nhưng server vẫn yêu cầu nhập lại đầy đủ thông tin, ứng dụng chưa thực sự tái sử dụng dữ liệu.

### 9.1. Tùy chọn tăng cường bằng JavaScript

Khi JavaScript có sẵn, có thể ẩn nhóm trường địa chỉ khác để giao diện gọn hơn:

~~~html
<script>
  const checkbox = document.getElementById("same-as-contact");
  const alternate = document.getElementById("alternate-fields");

  function updateAddressFields() {
    alternate.hidden = checkbox.checked;
  }

  checkbox.addEventListener("change", updateAddressFields);
  updateAddressFields();
</script>
~~~

Cơ chế này chỉ **ẩn/hiện trường**, không gửi form thay trình duyệt. Khi script không chạy, `<fieldset>` vẫn hiện cùng hướng dẫn, checkbox và nút submit vẫn sử dụng được.

Lưu ý: ẩn trường bằng thuộc tính `hidden` **không đồng nghĩa xóa giá trị hoặc vô hiệu hóa mọi điều khiển** bên trong. Nếu server nhận `same_as_contact=yes`, nó phải **bỏ qua các giá trị địa chỉ mới không cần dùng**, dù request có mang chúng.

Nếu muốn JS còn bật/tắt `required` theo nhánh, vẫn phải đảm bảo backend xử lý mọi trường hợp khi script bị chặn, và không để trạng thái lỗi cũ bị mất khi người dùng quay lại.

## 10. Ba ngoại lệ: dùng đúng trường hợp, không viện dẫn tùy tiện

### 10.1. Nhập lại là thiết yếu

Một trò chơi kiểm tra trí nhớ cho người chơi xem chuỗi biểu tượng, sau đó yêu cầu họ nhớ lại chuỗi ấy. Nếu điền sẵn câu trả lời, hoạt động **không còn đạt mục đích**. Đây là ví dụ ngoại lệ thiết yếu được W3C mô tả.

Ngược lại, nhập email ở bước 1 rồi gõ lại **chỉ để “xác nhận cho chắc”** trong biểu mẫu đăng ký không mặc nhiên thiết yếu. Có thể hiển thị email kèm nút **Sửa** hoặc cho người dùng kiểm tra giá trị đã điền sẵn.

### 10.2. Nhập lại cần thiết để bảo vệ nội dung

Đôi khi việc nhập lại thông tin mật thực sự có vai trò bảo mật, chẳng hạn xác nhận mật khẩu mới đã bị che trong ngữ cảnh nhất định. 3.3.7 có ngoại lệ cho yêu cầu bảo mật nội dung.

Nhưng không thể áp dụng ngoại lệ này cho **mọi email, địa chỉ, số điện thoại, số hồ sơ hoặc ghi chú**. Phải có lý do giải thích vì sao việc nhập lại **chính dữ liệu ấy** cần thiết để bảo đảm an toàn.

Bên cạnh đó, yêu cầu **3.3.8 Accessible Authentication (Minimum)** là tiêu chí khác. Không thể viện dẫn ngoại lệ của 3.3.7 để bỏ các phương án xác thực dễ tiếp cận mà 3.3.8 yêu cầu.

### 10.3. Thông tin trước đó không còn hợp lệ

Ví dụ:

- Một mã ưu đãi do hệ thống cấp đã hết hiệu lực.
- Phương thức giao hàng vừa chọn không còn được cung cấp cho khu vực đó.
- Một giá trị cũ đã vượt giới hạn mới của quy trình.

Khi phải nhập hoặc chọn giá trị mới, ứng dụng nên:

1. Cho biết **thông tin nào** không còn hợp lệ.
2. Giải thích rõ **vì sao** và đưa hướng sửa.
3. Giữ lại **những trường khác vẫn còn hợp lệ**.
4. Không tự xóa toàn bộ biểu mẫu chỉ vì một giá trị bị từ chối.

### 10.4. Không có ngoại lệ riêng cho PII

Thông tin cá nhân (*personally identifiable information*) cần được bảo vệ, nhưng W3C không nêu một ngoại lệ tổng quát “vì đó là dữ liệu cá nhân”. Tái sử dụng có thể được thực hiện an toàn bằng trạng thái server, lựa chọn rõ ràng, hiển thị hạn chế và xác thực quyền.

**Đừng đưa số thẻ, mật khẩu hay mã bí mật vào trang công khai hoặc URL** chỉ để chứng minh đã điền sẵn. Khi dữ liệu nhạy cảm cần cách xử lý đặc biệt, hãy thiết kế bảo mật theo loại dữ liệu và đánh giá ngoại lệ hẹp, chứ không bỏ mục tiêu giảm nhập lặp cho tất cả trường.

## 11. Kiến trúc trạng thái và bảo vệ dữ liệu

### 11.1. Giữ thông tin trong suốt quy trình như thế nào?

Một form HTML có `action` và `method` biết **gửi dữ liệu**, nhưng nó không tự mang trạng thái từ bước trước sang bước sau qua nhiều URL. Ứng dụng phải có một cơ chế hợp lý:

| Cách giữ dữ liệu | Ưu điểm | Lưu ý |
| --- | --- | --- |
| Trạng thái tạm phía server gắn với phiên/hồ sơ | Backend có thể render lại HTML điền sẵn; không cần JS. | Cần bảo vệ phiên, giới hạn thời gian lưu, phân quyền và chống CSRF khi áp dụng. |
| Dữ liệu xác thực trong backend theo tài khoản | Có thể tái sử dụng qua các bước và cho sửa. | Không trả nhầm thông tin của tài khoản khác. |
| Trạng thái client qua JavaScript | Tiện cho wizard một trang. | Phải có đường đi nếu JS lỗi và chính sách bảo vệ dữ liệu thích hợp. |
| Trường `hidden` truyền dữ liệu qua nhiều form | Dễ thử nghiệm với dữ liệu không nhạy cảm. | Có thể bị sửa và lộ trong DOM; không phải nguồn tin cậy. |
| Query string GET | Thích hợp cho bộ lọc công khai. | Không thích hợp cho PII/bí mật do nguy cơ ghi lịch sử, log hoặc chia sẻ. |

Với bài thực hành yêu cầu **hoạt động khi không có JavaScript**, phương án dễ hiểu là **server-rendered HTML + trạng thái phiên có giới hạn**. Không bắt buộc xây ứng dụng SPA để đáp ứng 3.3.7.

### 11.2. Vì sao `hidden` không đủ an toàn?

~~~html
<!-- Không nên coi đây là dữ liệu đã được xác thực -->
<input
  type="hidden"
  name="saved_address"
  value="12 Đường Minh Họa, Quận Ví Dụ">
~~~

Người dùng có thể thay `value` bằng DevTools hoặc gửi một request tùy ý. Đối với dữ liệu quyết định quyền, giá tiền hoặc địa chỉ của người khác, server **không được mặc nhiên tin giá trị hidden**.

Lựa chọn tốt hơn:

~~~html
<input type="hidden" name="intent" value="reuse_saved_address">
~~~

Nhưng ngay cả khi gửi một mã hành động như vậy, backend vẫn phải **xác thực quyền của phiên** và chỉ lấy dữ liệu thuộc đúng người dùng. Với nhiều trường hợp, radio/checkbox có nhãn hiển thị vẫn rõ và dễ tiếp cận hơn một quyết định chỉ nằm trong hidden input.

### 11.3. Escape đầu ra đúng ngữ cảnh

Khi đưa giá trị người dùng vào HTML:

~~~html
<input name="full_name" value="Lê An">
~~~

server phải **escape theo ngữ cảnh thuộc tính HTML**. Ví dụ ký tự dấu nháy trong tên không được khiến trình duyệt hiểu sai điểm kết thúc của `value`; dữ liệu không được bị phân tích như HTML tùy ý. `<textarea>` cũng cần escape theo ngữ cảnh nội dung để dữ liệu không đóng thẻ và chèn markup.

Đừng coi `readonly` hoặc `disabled` là biện pháp xác thực. `readonly` có thể vẫn gửi giá trị; `disabled` thường không gửi giá trị. Cả hai **không bảo đảm dữ liệu trong request đáng tin**.

### 11.4. Bảo vệ vòng đời và quyền truy cập

Một hệ thống thật cần cân nhắc:

- Dùng HTTPS cho thông tin cá nhân.
- Liên kết trạng thái với phiên/người dùng đúng, có thời hạn và giới hạn truy cập.
- Không đưa thông tin nhạy cảm vào URL khi có thể tránh.
- Chống CSRF cho thao tác thay đổi trạng thái dựa trên phiên/cookie.
- Xác thực từng yêu cầu POST/GET phù hợp và xử lý mã lựa chọn ngoài phạm vi cho phép.
- Cân nhắc cách máy chủ/proxy cache các trang chứa dữ liệu cá nhân.
- Không lưu mật khẩu thuần, mã bí mật thanh toán hoặc dữ liệu nhạy cảm trái với quy tắc bảo mật.
- Hiển thị lại giá trị cũ theo nguyên tắc **tối thiểu cần thiết**.

**SC 3.3.7 không bắt buộc website phải lưu dữ liệu giữa các phiên đã kết thúc**. Quyết định lưu lâu dài là vấn đề riêng của nghiệp vụ và quyền riêng tư.

### 11.5. Khi phiên hết hạn hoặc người dùng quay lại

Nếu trạng thái thực sự bị mất, server cần thông báo rõ người dùng có thể làm gì tiếp theo. Nếu một phần dữ liệu có thể được khôi phục hợp lệ và an toàn, hãy giữ lại thay vì bắt nhập từ đầu không cần thiết.

Nếu giá trị trước đó **không còn hợp lệ**, có thể yêu cầu sửa theo ngoại lệ, nhưng không nên dùng từ “phiên hết hạn” như một lời giải thích chung để hợp thức hóa mọi trường hợp mất dữ liệu do thiết kế kém.

## 12. Kiểm thử SC 3.3.7 theo toàn bộ quy trình

Một bài kiểm thử đạt chất lượng cần kiểm tra từ **bước đầu tiên tới bước cuối**, không chỉ xem một ảnh chụp màn hình.

### 12.1. Lập bản đồ dữ liệu

| Dữ liệu | Bước 1 | Bước 2 | Bước 3 | Cách xử lý tốt |
| --- | --- | --- | --- | --- |
| Họ tên | Nhập lần đầu | Cần hiển thị | Xác nhận | Render lại hoặc chỉ hiển thị, có nút Sửa. |
| Email | Nhập lần đầu | Cần nhận thông báo | Xác nhận | Giữ lại, không bắt gõ lần hai. |
| Địa chỉ liên hệ | Nhập lần đầu | Có thể dùng giao hàng | Xác nhận | Cho chọn reuse hoặc nhập địa chỉ khác. |
| Địa chỉ giao hàng mới | Chưa có | Nhập nếu người dùng muốn khác | Xác nhận | Đây là dữ liệu mới, không phải nhập lặp. |
| Mã hồ sơ do hệ thống cấp | Được cấp trong luồng | Cần sử dụng | Xác nhận | Điền sẵn hoặc cho chọn từ dữ liệu đã cấp. |

### 12.2. Các bước kiểm thử

1. **Bắt đầu quy trình mới:** điền tên, email, địa chỉ và gửi bước 1.
2. **Kiểm tra bước 2:** có dữ liệu cũ được điền sẵn hoặc lựa chọn dùng lại không? Thông tin có đúng của phiên này không?
3. **Chọn reuse:** không nhập địa chỉ mới; gửi bước 2. Ở bước 3, địa chỉ được dùng có đúng địa chỉ từ bước 1 không?
4. **Chọn new:** nhập địa chỉ mới; gửi. Ở bước 3, ứng dụng có dùng đúng giá trị mới không?
5. **Quay lại sửa:** trang sửa có điền lại những giá trị đã biết không?
6. **Tạo lỗi validation:** một trường sai nhưng các trường hợp lệ có còn giữ không? Lỗi có được liên kết với trường đúng không?
7. **Tắt JavaScript:** tải lại và thử hoàn tất; biểu mẫu HTML gốc vẫn gửi và trạng thái vẫn được cung cấp bởi backend?
8. **Tắt CSS:** tên trường, nội dung cũ, nhóm radio và nút gửi có trật tự dễ hiểu?
9. **Dùng bàn phím:** Tab, Space và phím mũi tên để kiểm tra lựa chọn, nút gửi và liên kết Sửa.
10. **Dùng công nghệ hỗ trợ nếu có:** kiểm tra tên nhóm `<legend>`, nhãn `<label>`, thông báo lỗi và tóm tắt dữ liệu cũ.
11. **Thử dữ liệu không hợp lệ/ngoài quyền:** mã lựa chọn không thuộc phiên hoặc đã hết hiệu lực phải bị từ chối rõ ràng.
12. **Quan sát Network:** xác nhận `address_choice=reuse` thực sự được gửi và backend dùng dữ liệu đã có, không chỉ cập nhật màn hình cho đẹp.

### 12.3. Bảng kiểm cuối

| Câu hỏi | Kết quả nên đạt |
| --- | --- |
| Dữ liệu đã được hỏi trước đó có bị hỏi lại không? | Không; hoặc đã điền sẵn/cho chọn. |
| Địa chỉ “reuse” có sẵn trên trang và dễ nhận biết? | Có, với nhãn và tóm tắt phù hợp. |
| Chỉ có `autocomplete` là cơ chế tái sử dụng? | Không. |
| Khi lỗi một trường, giá trị khác có còn giữ? | Có, khi an toàn và còn hợp lệ. |
| Form có hoạt động không JS? | Có luồng gửi/nhận HTML với backend thích hợp. |
| Người dùng có thể sửa dữ liệu cũ? | Có đường đi rõ ràng khi nghiệp vụ cho phép. |
| Giá trị được dùng ở server có đúng của phiên này? | Có, được kiểm tra quyền và tính hợp lệ. |
| Có bắt lưu dữ liệu giữa các phiên đã kết thúc? | Không phải yêu cầu mặc định của tiêu chí. |
| Ngoại lệ được viện dẫn có thuộc đúng ba trường hợp? | Có, với lý do cụ thể. |

## 13. Những lỗi thiết kế thường gặp

**Lỗi 1 — Chỉ bật `autocomplete` rồi tuyên bố đạt 3.3.7.** Browser có thể không lưu dữ liệu; website phải tự cung cấp lại thông tin hoặc bỏ yêu cầu nhập lặp.

**Lỗi 2 — Sao chép dữ liệu qua JS là đường duy nhất.** Nếu script lỗi, biểu mẫu bước sau lại trắng; cần phương án nền không JS khi thiết kế yêu cầu duy trì chức năng cốt lõi.

**Lỗi 3 — Có checkbox “Dùng địa chỉ cũ” nhưng server không dùng địa chỉ đã lưu.** Tên lựa chọn đúng không đủ; phải có logic tái sử dụng thật.

**Lỗi 4 — Xóa toàn bộ form khi một trường sai.** Giữ các giá trị còn hợp lệ và chỉ yêu cầu sửa phần lỗi.

**Lỗi 5 — Đặt dữ liệu cũ ở một trang khác mà người dùng phải nhớ.** Nếu cho chọn/copy, dữ liệu phải có sẵn trong ngữ cảnh nhập lại, lý tưởng là cùng trang.

**Lỗi 6 — Điền sẵn nhưng không thể sửa.** Khi cần, cung cấp liên kết Sửa với biểu mẫu đã giữ dữ liệu, không dẫn về form trắng.

**Lỗi 7 — Coi PII là ngoại lệ tổng quát.** Cần bảo vệ dữ liệu, không bỏ qua tiêu chí một cách máy móc.

**Lỗi 8 — Đánh đồng cùng quy trình với cùng URL/domain.** Một hoạt động có thể trải qua nhiều trang hoặc nhà cung cấp.

**Lỗi 9 — Bắt gõ lại email ở màn hình xác nhận đơn giản.** Có thể hiển thị email đã nhập cùng tùy chọn sửa.

**Lỗi 10 — Tin vào `hidden` hoặc mã lựa chọn không kiểm tra quyền.** Server phải xác thực mọi request và liên kết dữ liệu với đúng phiên.

**Lỗi 11 — Không xử lý nhánh địa chỉ mới khi bỏ chọn reuse.** Cần kiểm tra điều kiện ở backend để không giao tài liệu sai nơi.

**Lỗi 12 — Chỉ thử đường đi hoàn hảo.** Phải thử lỗi validation, tải lỗi CSS/JS, mất mạng, phiên hết hạn và thay đổi dữ liệu.

## 14. Thực hành

### Bài 1 — Xác định dữ liệu bị nhập lặp

Quy trình đăng ký có ba bước:

1. Nhập họ tên, email, điện thoại.
2. Nhập lại họ tên và email để nhận hóa đơn.
3. Nhập lại email lần nữa để xác nhận.

Hãy chỉ ra chỗ có nguy cơ vi phạm 3.3.7, đề xuất **hai cách** sửa và cho biết bước nào chỉ cần **hiển thị tóm tắt** thay vì thêm ô nhập.

### Bài 2 — Giữ dữ liệu sau lỗi

Server nhận dữ liệu:

~~~text
full_name = Lê An
email = an@example.org
region = north
note = Xin gửi tài liệu bản in.
~~~

Nhưng phát hiện mã bưu chính không hợp lệ. Hãy viết HTML phản hồi gồm:

- `<input name="full_name">` và `<input type="email" name="email">` có giá trị cũ.
- `<select name="region">` với option `north` được chọn.
- `<textarea name="note">` giữ nội dung cũ.
- Trường mã bưu chính có nhãn, thông báo lỗi và `aria-describedby`.
- Nút gửi lại hoạt động không JS.

Giải thích vì sao chỉ trường sai cần sửa.

### Bài 3 — Checkbox chọn lại địa chỉ

Bước 1 đã nhập: **12 Đường Minh Họa, Quận Ví Dụ**.

Hãy viết bước 2 với form POST, hiển thị địa chỉ cũ trên cùng trang, checkbox “Dùng địa chỉ liên hệ làm địa chỉ nhận” mặc định checked, trường nhập địa chỉ mới tùy chọn và nút submit. Viết mã giả server cho hai nhánh checkbox được chọn và không được chọn.

### Bài 4 — Phân loại ngoại lệ

Phân loại các tình huống:

1. Gõ lại email để nhận hóa đơn trong cùng checkout.
2. Trò chơi trí nhớ yêu cầu lặp chuỗi đã xem.
3. Xác nhận mật khẩu mới bị che trong tình huống bảo mật cần thiết.
4. Mã ưu đãi hệ thống cấp đã hết hạn.
5. Người dùng kết thúc phiên, một tuần sau mở một hoạt động độc lập.
6. Bước thanh toán bên thứ ba yêu cầu nhập lại địa chỉ đã có mà không cho chọn.

Giải thích tình huống nào cần giải pháp tái sử dụng và tình huống nào có thể thuộc ngoại lệ.

### Bài 5 — Đúng hay sai?

Đánh giá:

- A. Chỉ cần `autocomplete="email"` là đủ cho SC 3.3.7.
- B. Điền sẵn `value` từ dữ liệu bước trước và cho sửa là một giải pháp.
- C. Checkbox `reuse=yes` có backend thật sự lấy địa chỉ cũ là một giải pháp.
- D. SC 3.3.7 buộc website lưu dữ liệu vô thời hạn giữa các phiên.
- E. `input type="hidden"` có giá trị đã xác thực không thể bị người dùng sửa.
- F. Thông tin do website vừa cung cấp cũng có thể cần được tái sử dụng.

### Bài 6 — Kiểm thử không JavaScript

Tạo một wizard thử nghiệm trên môi trường bạn kiểm soát, gồm trang nhập liên hệ, trang chọn lại địa chỉ, trang xác nhận. Tắt JavaScript và CSS, đi qua cả luồng bằng bàn phím. Tạo lỗi ở một trường và kiểm tra giá trị cũ. Thử thay mã lựa chọn trong request để xác nhận backend không dùng dữ liệu ngoài quyền.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Không bắt nhập lại họ tên/email; bước 2 có thể tự điền giá trị hoặc dùng dữ liệu bước 1, bước 3 chỉ hiển thị để xác nhận và cho sửa.

**Bài 2 — Khung tham khảo:**

~~~html
<form action="/dang-ky/sua" method="post">
  <label for="fix-name">Họ tên</label>
  <input id="fix-name" name="full_name" value="Lê An" required>

  <label for="fix-email">Email</label>
  <input
    id="fix-email"
    name="email"
    type="email"
    value="an@example.org"
    required>

  <label for="fix-region">Khu vực</label>
  <select id="fix-region" name="region">
    <option value="north" selected>Miền Bắc</option>
    <option value="south">Miền Nam</option>
  </select>

  <label for="fix-note">Ghi chú</label>
  <textarea id="fix-note" name="note">Xin gửi tài liệu bản in.</textarea>

  <label for="fix-postal">Mã bưu chính</label>
  <p id="fix-postal-error">Mã bưu chính không hợp lệ.</p>
  <input
    id="fix-postal"
    name="postal_code"
    aria-invalid="true"
    aria-describedby="fix-postal-error"
    required>

  <button type="submit">Gửi lại</button>
</form>
~~~

Mọi giá trị minh họa khi được server render từ dữ liệu thực đều phải được escape an toàn.

**Bài 3:** Với checkbox checked, request có cặp `reuse=yes`; backend lấy địa chỉ bước 1 sau kiểm tra quyền. Khi checkbox không được chọn, cặp `reuse` thường vắng mặt; backend yêu cầu địa chỉ mới. Không cần JavaScript cho thao tác gửi và chọn lại.

**Bài 4:** (1) tái sử dụng; (2) ngoại lệ thiết yếu; (3) có thể thuộc ngoại lệ bảo mật nếu thực sự cần; (4) ngoại lệ thông tin không còn hợp lệ; (5) không bắt lưu liên phiên; (6) vẫn là cùng hoạt động dù khác domain.

**Bài 5:** A sai; B đúng; C đúng; D sai; E sai; F đúng. Giải pháp phải dùng **dữ liệu thật của quy trình**, không chỉ đưa một nhãn lên màn hình.

**Bài 6:** Cần có bằng chứng các giá trị đã nhập được giữ/cho chọn ở đúng bước, form không JS vẫn hoạt động và backend không tin dữ liệu vượt quyền.

</details>

## Ghi nhớ

- **WCAG 2.2 SC 3.3.7 Redundant Entry (Level A)** hướng tới việc không buộc người dùng nhớ và nhập lại dữ liệu đã nhập hoặc được cung cấp trong **cùng quy trình**.
- Khi một thông tin cần dùng lại, hãy **điền sẵn**, **cho chọn từ dữ liệu đã có**, hoặc **bỏ hẳn việc hỏi lại** nếu không cần.
- Chỉ có ba ngoại lệ cụ thể: **nhập lại thiết yếu**, **cần bảo mật nội dung**, hoặc **dữ liệu cũ không còn hợp lệ**.
- `autocomplete` của trình duyệt hữu ích nhưng **không tự đủ** cho tiêu chí.
- Với HTML không JavaScript, backend có thể giữ trạng thái và render lại `value`, `selected`, `checked`, hoặc cho chọn qua radio/checkbox/select.
- Sau lỗi xác thực, **giữ các trường vẫn hợp lệ**, chỉ yêu cầu sửa dữ liệu sai.
- Luôn xác thực quyền khi tái sử dụng, escape đầu ra, hạn chế dữ liệu nhạy cảm trên URL và không tin `hidden`.
- Kiểm tra **toàn bộ quy trình**, bao gồm bàn phím, công nghệ hỗ trợ, lỗi mạng và trường hợp JS/CSS không tải.

## Tài liệu tham khảo

- [WCAG 2.2 — Success Criterion 3.3.7 Redundant Entry](https://www.w3.org/TR/WCAG22/#redundant-entry)
- [W3C WAI — Understanding SC 3.3.7](https://www.w3.org/WAI/WCAG22/Understanding/redundant-entry.html)
- [W3C WAI — Technique G221: Provide data from a previous step](https://www.w3.org/WAI/WCAG22/Techniques/general/G221)
- [W3C WAI — What's New in WCAG 2.2](https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Form Validation](https://www.w3.org/WAI/tutorials/forms/validation/)
- [WHATWG HTML Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html)
- [MDN — form element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form)
- [MDN — autocomplete attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/autocomplete)


