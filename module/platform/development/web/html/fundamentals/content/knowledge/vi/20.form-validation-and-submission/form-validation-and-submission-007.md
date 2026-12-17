# Phím Enter, implicit submission và kiểm tra hành vi thực tế

Khi tìm bài học, nhiều người nhập từ khóa rồi nhấn **Enter** thay vì di chuyển tới nút “Tìm kiếm”. Trong một số biểu mẫu khác, nhấn Enter quá sớm có thể khiến người dùng gửi dữ liệu khi chưa chủ định. Điều gì khiến trình duyệt chọn một nút, kiểm tra dữ liệu rồi gửi form?

HTML có một cơ chế gọi là **implicit submission** (*gửi biểu mẫu ngầm*): tùy trình duyệt, hệ điều hành và kiểu điều khiển đang nhận tiêu điểm, một cử chỉ như nhấn Enter trong ô nhập văn bản có thể yêu cầu gửi form **mà không cần nhấp trực tiếp nút submit**.

Ví dụ:

```html
<form action="/tai-lieu" method="get" role="search">
  <label for="tu-khoa">Tìm tài liệu HTML</label>
  <input id="tu-khoa" name="q" type="search" required>

  <button type="submit">Tìm kiếm</button>
</form>
```

Trong nhiều trình duyệt desktop, người dùng có thể đặt con trỏ trong ô tìm kiếm, gõ `html` rồi nhấn **Enter**. Hành vi thường tương đương với việc kích hoạt nút “Tìm kiếm”; nếu dữ liệu hợp lệ, trình duyệt điều hướng đến URL có query, chẳng hạn `/tai-lieu?q=html`.

Tuy nhiên, **không có quy tắc chung rằng mọi phím Enter trong mọi phần tử đều phải gửi biểu mẫu**. Enter trong `textarea` thường tạo dòng mới; bàn phím ảo có thể hiển thị “Search”, “Go” hoặc “Done”; bộ gõ tiếng Việt có thể dùng Enter để xác nhận một chuỗi đang nhập. Cách đúng là hiểu **thuật toán biểu mẫu** và **kiểm thử trên môi trường mục tiêu**.

Bài thuộc chương **Xác thực và gửi biểu mẫu**, mô-đun **WEB_HTML**. Nội dung kết nối cấu trúc HTML, DOM, khả năng tiếp cận, kiểm tra hợp lệ và cách trang vẫn sử dụng được khi JavaScript hoặc tài nguyên mạng tải chậm hay gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nhấn Enter**, **kích hoạt nút submit**, **sự kiện `click`** và **sự kiện `submit`**.
2. Giải thích `implicit submission` cùng vai trò của **default button** trong một form.
3. Dự đoán nút nào được chọn khi form có nhiều nút submit hoặc nút đầu bị `disabled`.
4. Hiểu tình huống **không có nút submit** và vì sao số lượng/loại input có thể quyết định khả năng gửi ngầm.
5. Phân biệt Enter trong `input` với Enter trong `textarea`, và biết giới hạn của việc dự đoán trên bàn phím ảo.
6. Giải thích vì sao kiểm tra ràng buộc `required`, `type="email"` hoặc `pattern` có thể ngăn `submit`.
7. Dùng `SubmitEvent.submitter` và `FormData(form, submitter)` để xem nút gửi và dữ liệu dự kiến.
8. Phân biệt `form.requestSubmit()`, `form.submit()` và `button.click()`.
9. Viết đoạn kiểm thử JavaScript **không gửi request thật**, đồng thời vẫn giữ HTML hoạt động khi script bị tắt.
10. Sửa lỗi gửi form ngoài ý muốn và kiểm tra bằng bàn phím, DevTools, trình đọc màn hình khi có điều kiện.

## 2. Ba khái niệm không nên nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Enter** | Cử chỉ bàn phím; ý nghĩa tùy nơi nhận tiêu điểm và nền tảng | Nhấn Enter trong ô `input type="search"` |
| **Implicit submission** | Cơ chế trình duyệt có thể dùng để bắt đầu gửi form từ cử chỉ ngầm | Enter khiến trình duyệt kích hoạt nút submit mặc định |
| **Explicit submission** | Người dùng kích hoạt rõ ràng nút gửi hoặc ứng dụng yêu cầu gửi theo API phù hợp | Nhấp “Tìm kiếm”, dùng Enter khi nút đang được focus |

Ví dụ:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search">

  <button type="submit">Tìm kiếm</button>
</form>
```

Có ít nhất hai cách người dùng thường gửi được form:

1. Đặt tiêu điểm vào **nút Tìm kiếm** rồi kích hoạt nút bằng bàn phím hoặc chuột.
2. Đặt tiêu điểm vào **ô tìm kiếm** rồi dùng một cử chỉ gửi ngầm được trình duyệt hỗ trợ, thường là Enter.

Hai thao tác có thể dẫn tới **cùng kết quả**, nhưng đường tạo sự kiện cần được hiểu đúng. Với nhánh có nút submit mặc định, trình duyệt có thể **phát `click` trên nút đó** trước khi tiến tới kiểm tra và gửi form.

### “Gửi form” không đồng nghĩa “máy chủ đã xử lý thành công”

Quá trình gửi có thể bị dừng vì:

- Dữ liệu không hợp lệ theo constraint validation.
- JavaScript hủy sự kiện bằng `preventDefault()`.
- Nút mặc định bị `disabled`.
- URL đích hoặc kết nối mạng gặp lỗi.
- Máy chủ từ chối dữ liệu hoặc người dùng không có quyền thực hiện thao tác.

Vì vậy, chỉ thấy Enter được nhấn hoặc `click` được phát **không đủ** để kết luận dữ liệu đã được máy chủ nhận và lưu thành công.

## 3. Form HTML gốc: mẫu tìm kiếm với Enter

Mẫu đầu tiên chỉ dùng HTML:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tìm tài liệu HTML</title>
</head>
<body>
  <main>
    <h1>Tra cứu tài liệu</h1>

    <form action="/tai-lieu" method="get" role="search">
      <label for="tim">Từ khóa</label>
      <input id="tim"
             name="q"
             type="search"
             autocomplete="off"
             required>

      <button type="submit">Tìm tài liệu</button>
    </form>
  </main>
</body>
</html>
```

Khi người dùng nhập `html` và kích hoạt việc gửi:

- `form` xác định nhóm điều khiển và URL `action`.
- `method="get"` yêu cầu truy vấn bằng GET.
- `name="q"` định nghĩa tên dữ liệu được gửi.
- `required` khiến trường rỗng không hợp lệ theo cơ chế trình duyệt.
- `button type="submit"` tạo một nút gửi **rõ ràng**, dễ khám phá bằng chuột và bàn phím.

URL sau khi gửi hợp lệ có thể là:

```text
/tai-lieu?q=html
```

Đường dẫn `/tai-lieu` chỉ minh họa. Để chức năng tìm kiếm hoạt động thật, ứng dụng phải có endpoint nhận GET, đọc tham số `q` và trả kết quả phù hợp.

**Khuyến nghị:** dù người dùng nhiều nền tảng có thể gửi bằng Enter, vẫn nên **có nút submit hiển thị rõ**. Không dùng khả năng gửi ngầm làm cách tương tác duy nhất.

## 4. Default button: trình duyệt chọn nút nào khi gửi ngầm?

Theo HTML Standard, **default button của form là nút submit đầu tiên theo thứ tự cây DOM (*tree order*) có form owner là form đó**.

Ví dụ:

```html
<form action="/bai-viet" method="post">
  <label for="tieu-de">Tiêu đề</label>
  <input id="tieu-de" name="title" required>

  <button type="submit" name="intent" value="draft">
    Lưu nháp
  </button>

  <button type="submit" name="intent" value="publish">
    Gửi duyệt
  </button>
</form>
```

Trong cấu trúc này, **Lưu nháp** là default button vì nó là nút submit đầu tiên của form theo thứ tự DOM.

Khi người dùng nhấn Enter trong ô tiêu đề và trình duyệt kích hoạt implicit submission, nút “Lưu nháp” có thể nhận một sự kiện `click` như thể người dùng đã kích hoạt nút đó. Vì thế dữ liệu được gửi có thể gồm:

```text
title=...&intent=draft
```

Nếu người dùng **nhấp trực tiếp** “Gửi duyệt”, thao tác sử dụng nút khác, và giá trị nút gửi có thể là:

```text
title=...&intent=publish
```

### Thứ tự DOM quan trọng hơn thứ tự nhìn bằng CSS

Nếu dùng Flexbox `order` hoặc một kỹ thuật khác để **đảo vị trí hiển thị**, default button vẫn được xác định theo **thứ tự cây DOM**, không theo vị trí nhìn thấy trên màn hình.

Một nút submit bị ẩn bằng CSS nhưng vẫn tồn tại trong cây cũng không trở thành “nút không liên quan” chỉ vì mắt người không thấy nó. Đừng dùng nút submit vô hình làm mẹo để điều khiển Enter; cách đó có thể gây kết quả bất ngờ và khó tiếp cận.

### Default button không nhất thiết nằm bên trong form theo cấu trúc cha–con

HTML có thuộc tính `form` cho phép gắn một nút ở ngoài phần tử `form` vào form có `id` phù hợp:

```html
<form id="tim-kiem" action="/tai-lieu" method="get">
  <label for="q-tai-lieu">Từ khóa</label>
  <input id="q-tai-lieu" name="q" type="search">
</form>

<button type="submit" form="tim-kiem" name="from" value="external">
  Tìm tài liệu
</button>
```

Nút ngoài form vẫn có **form owner** là `form#tim-kiem`. Khi xét default button, không chỉ nhìn các nút là con trực tiếp hoặc hậu duệ của form; phải xét **quan hệ form owner** và thứ tự cây.

Đây là tình huống hiếm hơn trong bài học cơ bản, nhưng hữu ích khi kiểm tra lỗi một form có nhiều nút nằm ở các vùng giao diện khác nhau.

## 5. Vì sao nút đầu bị `disabled` có thể khiến Enter không gửi?

Hãy xem:

```html
<form action="/bai-viet" method="post">
  <label for="ten-bai">Tên bài viết</label>
  <input id="ten-bai" name="title" required>

  <button type="submit" disabled>
    Gửi duyệt – chưa khả dụng
  </button>

  <button type="submit">
    Lưu nháp
  </button>
</form>
```

Nút “Gửi duyệt” vẫn là **default button theo thứ tự DOM**, dù nó đang `disabled`. Theo thuật toán implicit submission, trình duyệt **không tự bỏ qua nút đầu rồi chuyển sang nút submit thứ hai**; nhánh gửi ngầm quay về mà không kích hoạt nút disabled.

Kết quả tham khảo:

| Thao tác | Điều có thể xảy ra |
| --- | --- |
| Nhấn Enter trong `input`, UA hỗ trợ gửi ngầm | Không gửi, vì default button đang disabled |
| Nhấp trực tiếp “Gửi duyệt” | Không kích hoạt như một nút submit đang bật |
| Nhấp trực tiếp “Lưu nháp” | Có thể gửi form qua nút này nếu dữ liệu hợp lệ |
| Bỏ `disabled` ở nút đầu rồi nhấn Enter | Nút đầu có thể được kích hoạt ngầm |

**Cách sửa:** xác định nút nào thật sự phải là hành động mặc định, đặt và khai báo loại nút có chủ đích. Nếu một hành động chỉ là phụ hoặc thao tác tại chỗ, dùng `type="button"` thay vì `type="submit"`.

Không xây một form phụ thuộc vào việc “trình duyệt sẽ tự chọn nút submit khả dụng tiếp theo” khi nút đầu disabled.

## 6. `<button>` không ghi `type` thường là nút submit

Một lỗi dễ gặp là dùng nút để mở bảng trợ giúp nhưng không ghi `type`:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <!-- Sai mục đích: trong form, button này có thể mặc định là submit -->
  <button id="mo-huong-dan">Xem hướng dẫn</button>

  <button type="submit">Đăng ký</button>
</form>
```

Trong trường hợp thông thường, `<button>` không chỉ định `type` trong form có hành vi mặc định là **Submit Button**. Vì vậy nó có thể trở thành default button; nhấn Enter trong trường email có thể kích hoạt **Xem hướng dẫn** như một nút submit.

Cách đúng:

```html
<form action="/dang-ky" method="post">
  <label for="email-dk">Email</label>
  <input id="email-dk" name="email"
         type="email" required>

  <button id="mo-huong-dan" type="button">
    Xem hướng dẫn
  </button>

  <button type="submit">
    Đăng ký
  </button>
</form>
```

Quy tắc dễ nhớ:

- `type="button"`: hành động giao diện không tự gửi form.
- `type="submit"`: yêu cầu gửi form.
- `type="reset"`: khôi phục các giá trị về mặc định, cần cân nhắc vì có thể làm mất công nhập.
- Không để loại nút phụ thuộc mặc định khi ý nghĩa thao tác quan trọng.

## 7. Không có nút submit: implicit submission có còn xảy ra không?

Một số form có **không có nút submit**:

```html
<form action="/tim-kiem" method="get">
  <label for="q-don">Từ khóa</label>
  <input id="q-don" name="q" type="search">
</form>
```

Theo HTML Living Standard hiện hành, nếu form **không có default button**, nhánh implicit submission chỉ tiếp tục khi form có **đúng một trường `input` thuộc nhóm được tiêu chuẩn xét đến** và cử chỉ gửi ngầm bắt đầu từ chính trường đó.

Các loại input được xét đến trong nhánh này gồm:

`text`, `search`, `tel`, `url`, `email`, `password` và `number`.

Ví dụ:

```html
<!-- Trường hợp A: đúng một input text-like, không có nút submit -->
<form action="/tim-kiem" method="get">
  <label for="q-a">Từ khóa</label>
  <input id="q-a" name="q" type="search">
</form>
```

Nếu trình duyệt hỗ trợ cử chỉ implicit submission từ ô này, thao tác có thể gửi form **từ chính form** chứ không kích hoạt một nút submit không tồn tại.

Ngược lại:

```html
<!-- Trường hợp B: hai input text-like, không có nút submit -->
<form action="/dang-ky" method="post">
  <label for="ten-b">Họ tên</label>
  <input id="ten-b" name="name">

  <label for="email-b">Email</label>
  <input id="email-b" name="email" type="email">
</form>
```

Form này không thỏa điều kiện **đúng một trường** cho nhánh không có nút submit. Không nên kỳ vọng nhấn Enter trong một ô sẽ gửi form theo thuật toán đó.

### Bảng tình huống

| Nội dung form, không có submit button | Nhánh trong HTML Standard hiện hành | Khuyến nghị |
| --- | --- | --- |
| Một `input type="search"` | Có thể gửi ngầm từ trường này khi UA hỗ trợ cử chỉ | Vẫn nên thêm nút tìm kiếm |
| Một `input type="email"` | Có thể gửi ngầm từ trường này khi UA hỗ trợ | Thêm nút có tên rõ ràng |
| Hai `input type="text"` | Không thỏa điều kiện một trường | Dùng nút submit thật |
| Một `input type="text"` và một `textarea` | Về số trường thuộc nhóm: vẫn là một | Đừng coi Enter trong textarea là gửi |
| Chỉ có một `textarea` | Không thỏa nhóm `input` cần thiết cho nhánh này | Cần nút submit để gửi rõ ràng |
| Một `input type="date"` và không có nút | Không thuộc danh sách input của nhánh này trong bản chuẩn được tham chiếu | Thêm nút submit |

**Ghi chú về phiên bản tài liệu:** một số bài hướng dẫn cũ mô tả quy tắc “không quá một trường cản trở implicit submission” và liệt kê thêm các loại input ngày/giờ. Bản **HTML Living Standard cập nhật ngày 15/12/2026** mô tả nhánh này theo điều kiện **đúng một `input` thuộc nhóm vừa nêu**, và cử chỉ phải xuất phát từ trường đó. Hãy đối chiếu [mục Implicit submission của HTML Standard](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#implicit-submission) khi cần triển khai chính xác và **thử trên các trình duyệt thực tế**, vì hành vi triển khai và tài liệu thứ cấp có thể chưa đồng bộ.

Trong thiết kế sản phẩm, có một nút submit rõ ràng vẫn là giải pháp bền vững nhất, thay vì để người dùng đoán xem Enter có gửi form hay không.

## 8. Enter trong `input`, `textarea`, `select` và các điều khiển khác

Không nên viết một câu chung “Enter luôn gửi form” cho tất cả các điều khiển.

| Vị trí đang nhận tiêu điểm | Hành vi thường gặp | Điều cần nhớ |
| --- | --- | --- |
| `input type="text"` | Enter có thể kích hoạt implicit submission | Phụ thuộc UA, default button và trạng thái form |
| `input type="search"` | Enter thường được dùng để tìm kiếm/gửi | Vẫn cần nút submit cho khả năng khám phá |
| `input type="email"` | Enter có thể yêu cầu gửi form | Kiểm tra định dạng có thể chặn submit |
| `input type="number"` | Có thể có cử chỉ gửi ngầm trên nền tảng hỗ trợ | Widget chỉnh số có hành vi nền tảng riêng |
| `textarea` | Enter thông thường chèn **xuống dòng** | Không ép Enter thành gửi nếu người dùng cần nhập nhiều dòng |
| `select` | Enter có thể mở hoặc chốt lựa chọn theo giao diện | Không coi Enter luôn là gửi form |
| Nút `type="submit"` đang focus | Kích hoạt nút theo quy tắc bàn phím | Đây là kích hoạt **nút**, không phải Enter từ ô văn bản |
| Nút `type="button"` đang focus | Kích hoạt hành động của nút | Không mặc định gửi form |
| Checkbox/radio | Chủ yếu dùng Space hoặc điều khiển theo nền tảng | Không tự định nghĩa lại hành vi cho Enter |

### `textarea` phải giữ khả năng nhập nhiều dòng

```html
<form action="/lien-he" method="post">
  <label for="tin-nhan">Nội dung tin nhắn</label>
  <textarea id="tin-nhan" name="message"
            rows="5" required></textarea>

  <button type="submit">Gửi tin nhắn</button>
</form>
```

Người dùng cần gõ nhiều câu và xuống dòng. Nếu một script bắt toàn bộ Enter trong form rồi gọi gửi, họ có thể vô tình nộp nội dung khi chỉ muốn thêm đoạn văn.

### Bàn phím ảo và bộ gõ tiếng Việt

Trên điện thoại, phím hành động có thể hiện nhãn “Go”, “Search”, “Next”, “Done” tùy loại input và nền tảng. Trong bộ gõ tiếng Việt hoặc bộ gõ khác, Enter đôi khi dùng để **xác nhận thành phần văn bản đang soạn** (*composition*).

Không chặn mặc định mọi `keydown` của Enter ở phạm vi tài liệu để cưỡng ép gửi form. Khi thiết kế phím tắt riêng, cần quan tâm `event.isComposing` và kiểm tra thực tế với IME, bàn phím ảo và các công nghệ hỗ trợ.

## 9. Sơ đồ luồng: từ cử chỉ tới gửi biểu mẫu

Đối với form có nút submit mặc định và trình duyệt hỗ trợ cử chỉ gửi ngầm, có thể hình dung:

```text
Người dùng nhấn Enter trong ô nhập phù hợp
                     |
                     v
Trình duyệt nhận đây là cử chỉ implicit submission?
         | Có                            | Không
         v                                v
Tìm default submit button             Giữ hành vi bình thường
         |
         +-- Có nút
         |      |
         |      +-- Nút disabled? --> Không kích hoạt gửi ngầm
         |      |
         |      +-- Nút bật --> phát click trên nút
         |                         |
         |                         +-- click bị hủy? --> Dừng
         |                         |
         |                         v
         |                 Chạy quy trình gửi form
         |
         +-- Không có nút
                |
                +-- Đúng điều kiện gửi ngầm từ một input? --> Có thể tiếp tục
                |
                +-- Không phù hợp --> Dừng
                         |
                         v
                 Kiểm tra ràng buộc nếu được áp dụng
                         |
                         +-- Không hợp lệ --> invalid, không có submit
                         |
                         +-- Hợp lệ
                               |
                               v
                    Sự kiện submit trên form
                               |
                               +-- preventDefault()? --> Không điều hướng/gửi mặc định
                               |
                               v
                    Tạo dữ liệu và gửi tới action
```

Sơ đồ nhấn mạnh các quyết định chính, không mô phỏng từng bước chi tiết của tất cả thuật toán trình duyệt. Nhiều yếu tố khác như `novalidate`, `formnovalidate`, thuộc tính trên submitter và trạng thái mạng ảnh hưởng đến kết quả cuối.

## 10. Kiểm tra ràng buộc trước `submit`

Trình duyệt hỗ trợ *constraint validation* cho nhiều trường, ví dụ:

```html
<form action="/dang-ky" method="post">
  <label for="email-dang-ky">Email</label>
  <input id="email-dang-ky"
         name="email"
         type="email"
         required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Nếu người dùng nhấn Enter từ trường email trong môi trường hỗ trợ implicit submission:

- Khi email **rỗng**: trường không đáp ứng `required`.
- Khi email có định dạng **không phù hợp**: trường không đáp ứng kiểm tra `type="email"`.
- Trình duyệt có thể thông báo lỗi và ngăn quy trình gửi.
- Trong trường hợp bị chặn do ràng buộc, **sự kiện `submit` không được phát**.

Điều này giải thích lỗi thường gặp: “Tôi đã nhấn Enter nhưng listener `submit` không chạy.” Có thể trình duyệt đã phát hiện trường không hợp lệ **trước khi gửi sự kiện `submit`**.

### `invalid` không phải sự kiện `submit`

Có thể theo dõi trường không hợp lệ bằng `invalid`:

```js
const form = document.querySelector("form");

form.addEventListener("invalid", (event) => {
  console.log("Trường không hợp lệ:", event.target.name);
}, true);
```

`invalid` **không bubble** theo cách sự kiện thông thường, vì vậy ví dụ dùng tham số `true` để nghe ở giai đoạn capture trên form. Việc xử lý cần giúp người dùng hiểu và sửa lỗi, không chỉ ghi Console.

### `novalidate` và `formnovalidate`

```html
<form action="/bai-viet/luu" method="post">
  <label for="tieu-de-bv">Tiêu đề</label>
  <input id="tieu-de-bv" name="title" required>

  <button type="submit"
          formnovalidate
          name="intent"
          value="draft">
    Lưu nháp
  </button>

  <button type="submit"
          name="intent"
          value="publish">
    Gửi duyệt
  </button>
</form>
```

- `formnovalidate` trên nút “Lưu nháp” yêu cầu bỏ qua constraint validation khi gửi qua nút đó.
- Nút “Gửi duyệt” vẫn dùng kiểm tra ràng buộc bình thường.
- Nếu nút “Lưu nháp” là default button, **Enter từ trường tiêu đề có thể chọn nhánh lưu nháp và bỏ qua ràng buộc**, dù người dùng có thể kỳ vọng gửi duyệt.

Dùng `novalidate` trên `form` sẽ bỏ qua kiểm tra ràng buộc tương tác cho form nói chung. **Bỏ qua kiểm tra ở trình duyệt không bao giờ có nghĩa máy chủ được phép bỏ kiểm tra dữ liệu**.

## 11. `click`, `submit` và `invalid`: sự kiện nào xảy ra?

Xem form:

```html
<form id="form-events" action="/tim-kiem" method="get">
  <label for="q-events">Từ khóa</label>
  <input id="q-events" name="q" required>

  <button id="btn-search" type="submit">
    Tìm kiếm
  </button>
</form>
```

Có thể gắn listener:

```js
const form = document.querySelector("#form-events");
const button = document.querySelector("#btn-search");

button.addEventListener("click", () => {
  console.log("click trên nút Tìm kiếm");
});

form.addEventListener("invalid", (event) => {
  console.log("invalid:", event.target.name);
}, true);

form.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ để thử nghiệm, tránh điều hướng thật.
  console.log("submit trên form");
  console.log("submitter:", event.submitter);
});
```

Một số tình huống:

| Tình huống | `click` trên nút | `invalid` | `submit` |
| --- | --- | --- | --- |
| Nhấp nút, trường hợp lệ | Có | Không vì dữ liệu hợp lệ | Có, nếu không bị chặn trước đó |
| Enter ngầm, nút default đang bật, dữ liệu hợp lệ | Thường có theo nhánh mặc định | Không | Có |
| Enter ngầm, nút default đang bật, trường `required` rỗng | Có thể có | Có trên trường không hợp lệ | Không |
| Enter ngầm, nút default bị `disabled` | Không có `click` kích hoạt từ nhánh này | Không bởi thao tác đó | Không |
| `button type="button"` được nhấp | Có trên nút thường | Không do hành vi gửi | Không do nút đó |
| `form.submit()` được gọi trực tiếp | Không | Không do quy trình tương tác này | Không |

Đây là bảng cho các trường hợp đơn giản, giả định không có listener khác hủy hoặc chủ động phát sự kiện. **Không dựa vào số lượng sự kiện `keydown` để kết luận số request HTTP đã hoàn thành.**

### Hủy `click` cũng có thể ảnh hưởng đến gửi ngầm

Khi implicit submission đi qua nút mặc định, nút nhận `click`. Nếu một listener gọi `event.preventDefault()` trên `click` của nút, hành vi submit mặc định của nút có thể bị hủy:

```js
button.addEventListener("click", (event) => {
  if (someConditionIsNotMet()) {
    event.preventDefault();
  }
});
```

Đoạn trên chỉ minh họa ý tưởng; `someConditionIsNotMet()` phải được ứng dụng định nghĩa. Trong sản phẩm, ưu tiên đặt kiểm tra dữ liệu tại **form/constraint validation và máy chủ**, không phân tán logic ngăn gửi chỉ giữa các nút hoặc sự kiện phím.

## 12. `SubmitEvent.submitter` cho biết nút nào yêu cầu gửi

Khi form có nhiều nút, `event.submitter` đặc biệt hữu ích.

```html
<form id="bai-viet" action="/bai-viet" method="post">
  <label for="noi-dung">Nội dung</label>
  <textarea id="noi-dung" name="body" required></textarea>

  <button type="submit" name="intent" value="draft">
    Lưu nháp
  </button>

  <button type="submit" name="intent" value="publish">
    Gửi duyệt
  </button>
</form>
```

```js
const form = document.querySelector("#bai-viet");

form.addEventListener("submit", (event) => {
  event.preventDefault();

  const submitter = event.submitter;

  console.log("Nút gửi:", submitter?.textContent.trim());
  console.log("Tên nút:", submitter?.name);
  console.log("Giá trị nút:", submitter?.value);
});
```

Kết quả tham khảo:

- Nhấp **Lưu nháp** → `submitter.value` là `"draft"`.
- Nhấp **Gửi duyệt** → `submitter.value` là `"publish"`.
- Dùng implicit submission qua default button **Lưu nháp** → `submitter.value` cũng thường là `"draft"`.
- Khi gửi không qua nút cụ thể, `submitter` có thể không là một nút; đừng giả định nó luôn có thuộc tính `name` hoặc `value`.

`SubmitEvent.submitter` cho biết **điểm khởi phát quy trình gửi**, không phải xác nhận rằng máy chủ đã xử lý thành công.

### Hành vi không có nút submit

Với nhánh form không có submit button, thuật toán có thể gửi từ **chính phần tử form**. Do đó, trong một số tình huống, `event.submitter` có thể là form hoặc không đại diện một nút submit cụ thể, tùy cách API được kích hoạt. Mã xử lý nên kiểm tra loại phần tử trước khi truy cập thuộc tính dành cho nút.

## 13. Khi nhiều nút có `name`: dữ liệu nào được gửi?

Trong cơ chế gửi biểu mẫu, nút submit được dùng để gửi có thể đóng góp một cặp tên–giá trị vào dữ liệu. Các nút submit khác **không tự được gửi cùng lúc**.

```html
<form id="form-intent" action="/noi-dung" method="post">
  <label for="tieu-de-intent">Tiêu đề</label>
  <input id="tieu-de-intent"
         name="title"
         value="Bài HTML đầu tiên">

  <button type="submit"
          name="intent"
          value="save">
    Lưu
  </button>

  <button type="submit"
          name="intent"
          value="publish">
    Xuất bản
  </button>
</form>
```

Nếu người dùng gửi bằng nút **Lưu**, dữ liệu dự kiến:

```text
title=Bài HTML đầu tiên
intent=save
```

Nếu gửi bằng nút **Xuất bản**:

```text
title=Bài HTML đầu tiên
intent=publish
```

Đừng đọc `new FormData(form)` rồi kết luận “nút nào cũng không được gửi”. Khi tạo dữ liệu bằng API, bạn cần cho biết **submitter** nếu muốn mô phỏng hành vi của một nút cụ thể.

```js
const form = document.querySelector("#form-intent");
const saveButton = form.querySelector('button[value="save"]');

const withoutButton = new FormData(form);
const withButton = new FormData(form, saveButton);

console.log([...withoutButton.entries()]);
// Thường có title, không có intent của nút submit.

console.log([...withButton.entries()]);
// Có title và intent=save.
```

Cú pháp `FormData(form, submitter)` dùng tham số nút gửi để thu thập dữ liệu tương ứng; hãy kiểm tra mức hỗ trợ trình duyệt mục tiêu nếu ứng dụng phải chạy trên môi trường cũ.

### Quan sát dữ liệu trong sự kiện `submit`

```js
form.addEventListener("submit", (event) => {
  event.preventDefault();

  const submitter = event.submitter;
  const data = submitter instanceof HTMLElement &&
               submitter.matches('button[type="submit"], input[type="submit"]')
    ? new FormData(form, submitter)
    : new FormData(form);

  console.log([...data.entries()]);
});
```

Ví dụ này minh họa nút submit thông thường; nếu form dùng `input type="image"` hoặc submitter gắn qua thuộc tính `form`, cần xem xét kiểu phần tử/logic tương ứng. Mục tiêu cốt lõi là không nhầm **nội dung hiện ra trên nút** với **cặp dữ liệu được gửi**.

## 14. Các thuộc tính trên nút có thể thay `action` và `method`

Một nút submit có thể ghi đè cách gửi form bằng:

- `formaction`: URL đích khác.
- `formmethod`: phương thức khác.
- `formenctype`: kiểu mã hóa khác.
- `formtarget`: đích trình duyệt khác.
- `formnovalidate`: bỏ qua kiểm tra ràng buộc ở trình duyệt cho lần gửi đó.

Ví dụ:

```html
<form action="/bai-viet/luu" method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title" required>

  <button type="submit"
          formaction="/bai-viet/luu"
          formnovalidate>
    Lưu nháp
  </button>

  <button type="submit"
          formaction="/bai-viet/gui-duyet">
    Gửi duyệt
  </button>
</form>
```

Nếu nút “Lưu nháp” là default button, gửi ngầm bằng Enter có thể đi qua **`formaction` và `formnovalidate` của nút đó**. Không được giả định Enter luôn gửi tới `action` ghi trên form khi nút mặc định có thuộc tính ghi đè.

### Thiết kế nút mặc định theo tác vụ người dùng

Nếu người dùng đang viết nội dung dở, việc Enter vô tình chọn “Xuất bản” có thể gây hậu quả đáng kể. Nên:

1. Xác định hành động nào nên là **mặc định thực sự**.
2. Đặt thứ tự các nút submit có chủ ý theo DOM.
3. Không để hành động phá hủy hoặc không thể hoàn tác trở thành đường gửi ngầm bất ngờ.
4. Dùng các bước xác nhận và cơ chế bảo vệ phía máy chủ khi cần.
5. Không dựa hoàn toàn vào JS để đảo hành vi của một cấu trúc HTML thiết kế sai.

## 15. `requestSubmit()` khác `submit()` như thế nào?

JavaScript có hai API dễ gây nhầm:

```js
form.requestSubmit();
form.submit();
```

Chúng **không tương đương**.

| API | Kiểm tra ràng buộc tương tác | Phát sự kiện `submit` | Có thể dùng submitter cụ thể |
| --- | --- | --- | --- |
| Người dùng kích hoạt nút submit | Có, trừ khi bỏ qua theo quy tắc | Có nếu kiểm tra cho phép | Có, nút được kích hoạt |
| `form.requestSubmit(button)` | Có, trừ khi cấu hình bỏ qua | Có nếu hợp lệ | Có |
| `form.requestSubmit()` | Có, trừ khi cấu hình bỏ qua | Có nếu hợp lệ | Không chỉ định nút |
| `form.submit()` | **Không chạy kiểm tra ràng buộc tương tác** | **Không** | Không theo cơ chế nút |
| `button.click()` trên nút submit đang bật | Đi qua hành vi của nút, thường có kiểm tra | Có nếu không bị chặn | Nút được click |

### Khi muốn gửi bằng JavaScript, ưu tiên `requestSubmit()`

```html
<form id="form-luu" action="/luu" method="post">
  <label for="ten-tai-lieu">Tên tài liệu</label>
  <input id="ten-tai-lieu" name="title" required>

  <button id="nut-luu" type="submit"
          name="intent" value="save">
    Lưu tài liệu
  </button>
</form>
```

```js
const form = document.querySelector("#form-luu");
const button = document.querySelector("#nut-luu");

// Khi thực sự có lý do yêu cầu submit từ mã ứng dụng:
form.requestSubmit(button);
```

`requestSubmit(button)` yêu cầu trình duyệt xử lý gần giống như kích hoạt nút: ràng buộc biểu mẫu, thuộc tính ghi đè của nút và sự kiện `submit` được xét theo thuật toán bình thường.

### Vì sao `form.submit()` dễ gây lỗi?

```js
form.submit();
```

Lời gọi trực tiếp này bỏ qua cả kiểm tra ràng buộc tương tác và sự kiện `submit`. Nếu hệ thống dựa vào listener `submit` để kiểm tra hoặc gửi dữ liệu theo quy trình, `submit()` có thể **bỏ qua logic đó**.

Vì lý do này, không dùng `form.submit()` như biện pháp “sửa” lỗi Enter không gửi được. Hãy xác định nguyên nhân tại nút, các ràng buộc hoặc cấu trúc form.

**Chi tiết DOM cần biết:** nếu form có điều khiển `name="submit"` hoặc `id="submit"`, nó có thể che khuất method `form.submit` trên đối tượng form, khiến gọi `form.submit()` phát sinh lỗi. Tránh dùng tên điều khiển gây đụng API DOM.

## 16. Form không dùng JavaScript vẫn có hành vi gửi đầy đủ

Một form được viết đúng:

```html
<form action="/phan-hoi" method="post">
  <label for="email-phan-hoi">Email</label>
  <input id="email-phan-hoi"
         name="email"
         type="email"
         required>

  <label for="noi-dung-phan-hoi">Nội dung</label>
  <textarea id="noi-dung-phan-hoi"
            name="message"
            rows="5"
            required></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

đã có:

- Nhãn cho trường nhập.
- Nút gửi hiển thị, có thể kích hoạt bằng bàn phím.
- Kiểm tra ràng buộc cơ bản.
- Hành vi gửi đến `action`.
- Phương thức HTTP phù hợp khi endpoint được triển khai.

JavaScript có thể nâng cấp giao diện, nhưng **không phải điều kiện bắt buộc** để form được gửi. Khi script tải lỗi, người dùng vẫn có thể nhập email, viết nhiều dòng và kích hoạt nút “Gửi phản hồi”.

**Máy chủ vẫn phải** kiểm tra dữ liệu, quyền, CSRF khi phù hợp, và trả thông báo thành công/lỗi thực tế. Constraint validation trên trình duyệt chỉ hỗ trợ trải nghiệm, không phải bảo mật.

## 17. Thực nghiệm A: quan sát sự kiện mà không gửi request

Đây là trang HTML tự chứa để quan sát Enter, `click`, `invalid` và `submit`.

**Chú ý:** đoạn script cố ý gọi `preventDefault()` trong `submit`, nên thí nghiệm **không gửi dữ liệu đến máy chủ**. Để thử request thật, cần bỏ phần ngăn gửi và dùng endpoint kiểm thử.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử implicit submission</title>
  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      max-width: 40rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    input, button {
      font: inherit;
      padding: 0.5rem;
    }

    input:focus-visible,
    button:focus-visible {
      outline: 3px solid #2459a4;
      outline-offset: 2px;
    }

    #nhat-ky {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      border: 1px solid #687586;
      padding: 1rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Kiểm tra gửi biểu mẫu bằng Enter</h1>

    <form id="thu-enter" action="/tai-lieu" method="get">
      <label for="tu-khoa">Từ khóa bắt buộc</label>
      <input id="tu-khoa"
             name="q"
             type="search"
             required>

      <button id="nut-tim"
              type="submit"
              name="intent"
              value="search">
        Tìm kiếm
      </button>
    </form>

    <h2>Nhật ký thử nghiệm</h2>
    <pre id="nhat-ky" aria-live="polite">Chưa có thao tác.</pre>
  </main>

  <script>
    const form = document.querySelector("#thu-enter");
    const button = document.querySelector("#nut-tim");
    const log = document.querySelector("#nhat-ky");

    function addLog(message) {
      const previous = log.textContent === "Chưa có thao tác."
        ? ""
        : log.textContent + "\n";
      log.textContent = previous + message;
    }

    button.addEventListener("click", () => {
      addLog("click: nút Tìm kiếm");
    });

    // invalid không bubble; dùng capture.
    form.addEventListener("invalid", (event) => {
      addLog("invalid: " + event.target.name);
    }, true);

    form.addEventListener("submit", (event) => {
      event.preventDefault(); // Chỉ phục vụ thử nghiệm.

      const submitter = event.submitter;

      const data = submitter instanceof HTMLElement
        && submitter.matches('button[type="submit"]')
        ? new FormData(form, submitter)
        : new FormData(form);

      addLog("submit: form thu-enter");
      addLog("submitter: " + (submitter?.value || "(không có nút)"));
      addLog("FormData: " + new URLSearchParams(data).toString());
    });
  </script>
</body>
</html>
```

### Thử 1: nhập `html` rồi nhấn Enter trong ô tìm kiếm

Trong trình duyệt desktop có cử chỉ gửi ngầm phù hợp, nhật ký có thể giống:

```text
click: nút Tìm kiếm
submit: form thu-enter
submitter: search
FormData: q=html&intent=search
```

Cùng kết quả có thể xuất hiện khi người dùng nhấp nút trực tiếp. Việc nhật ký có dòng `click` trước `submit` cho thấy nhánh gửi ngầm thông qua default button.

### Thử 2: để trống rồi nhấn Enter

Đối với `required`:

```text
click: nút Tìm kiếm
invalid: q
```

Không có dòng `submit` vì trình duyệt chặn việc gửi khi trường rỗng. Nếu không thấy `click`, hãy kiểm tra cách trình duyệt và bàn phím đang xử lý Enter; không vội kết luận toàn bộ thuật toán giống hệt một môi trường khác.

### Thử 3: nhấp nút thay vì nhấn Enter

Nhấp nút “Tìm kiếm” khi ô hợp lệ. So sánh thứ tự sự kiện và `submitter` với trường hợp Enter. Trên nhiều trình duyệt, hai đường cùng dẫn tới việc nút đó được sử dụng làm submitter.

### Vì sao nhật ký không chứng minh request HTTP đã tới server?

Vì listener `submit` gọi `event.preventDefault()`, **trình duyệt không thực hiện điều hướng/gửi mặc định**. Ví dụ này chỉ kiểm tra hành vi cục bộ của form. Khi cần kiểm thử end-to-end, bỏ listener chặn hoặc dùng endpoint thử nghiệm và xem Network.

## 18. Thực nghiệm B: so sánh hai nút và nút bị `disabled`

Dùng ví dụ:

```html
<form id="form-hai-nut" action="/bai-viet" method="post">
  <label for="title-2">Tiêu đề</label>
  <input id="title-2" name="title" required>

  <button id="nut-nhap" type="submit"
          name="intent" value="draft">
    Lưu nháp
  </button>

  <button id="nut-duyet" type="submit"
          name="intent" value="review">
    Gửi duyệt
  </button>
</form>
```

Các bước:

1. Nhập tiêu đề hợp lệ, nhấn Enter trong ô: kiểm tra default button là **Lưu nháp**.
2. Nhấp trực tiếp “Gửi duyệt”: kiểm tra submitter là nút **Gửi duyệt**.
3. Đặt `disabled` lên nút “Lưu nháp”.
4. Quay về ô tiêu đề và nhấn Enter: kiểm tra trình duyệt **không tự chọn nút thứ hai**.
5. Vẫn nhấp trực tiếp “Gửi duyệt”: nút đó có thể hoạt động.
6. Bỏ `disabled` khỏi nút đầu, sau đó đổi nút “Lưu nháp” thành `type="button"`; quan sát default button có chuyển sang nút “Gửi duyệt” không.

Có thể thao tác trạng thái trong Console:

```js
const draft = document.querySelector("#nut-nhap");

draft.disabled = true;   // Thử nút default bị khóa.
draft.disabled = false;  // Khôi phục nút.
draft.type = "button";   // Chuyển thành nút hành động thường.
```

Đừng dùng thí nghiệm này để gửi yêu cầu POST thật tới hệ thống sản xuất. Khi kiểm tra nút “Gửi duyệt”, nên có listener `submit` chặn điều hướng hoặc endpoint thử nghiệm không tạo dữ liệu ngoài ý muốn.

## 19. Thực nghiệm C: không có nút submit

Đặt ba đoạn sau trong những trang hoặc ví dụ độc lập, tránh lồng form.

### Trường hợp A: một input text-like

```html
<form action="/search" method="get">
  <label for="one-q">Từ khóa</label>
  <input id="one-q" name="q" type="search">
</form>
```

Nếu cử chỉ gửi ngầm được hỗ trợ, Enter từ ô tìm kiếm có thể gửi form theo nhánh không có nút.

### Trường hợp B: hai input text-like

```html
<form action="/search" method="get">
  <label for="two-q">Từ khóa</label>
  <input id="two-q" name="q">

  <label for="two-tag">Nhãn</label>
  <input id="two-tag" name="tag">
</form>
```

Không có default button và form không thỏa điều kiện một input text-like. Nhấn Enter không phải đường gửi ngầm được bảo đảm theo nhánh đó.

### Trường hợp C: thêm nút submit rõ ràng

```html
<form action="/search" method="get">
  <label for="three-q">Từ khóa</label>
  <input id="three-q" name="q">

  <label for="three-tag">Nhãn</label>
  <input id="three-tag" name="tag">

  <button type="submit">Tìm kiếm</button>
</form>
```

Khi có default button, nhánh gửi ngầm qua nút có thể hoạt động, và quan trọng hơn, người dùng luôn có **một hành động gửi hiển thị**.

Thử ba mẫu ở trình duyệt desktop và trên thiết bị di động nếu có thể. Ghi rõ **phiên bản trình duyệt, thiết bị, loại bàn phím, loại input và kết quả** thay vì ghi chung “Enter có/không hoạt động”.

## 20. Phím tắt riêng: đừng biến mọi Enter thành gửi form

Một số ứng dụng muốn người dùng gửi nội dung nhiều dòng bằng `Ctrl+Enter` hoặc `Cmd+Enter`. Nếu bổ sung phím tắt, hãy giữ cơ chế gửi gốc.

```html
<form id="phan-hoi" action="/phan-hoi" method="post">
  <label for="noi-dung-phan-hoi">Ý kiến</label>
  <textarea id="noi-dung-phan-hoi"
            name="message"
            rows="5"
            required></textarea>

  <p>Bạn có thể gửi bằng nút bên dưới.</p>
  <button id="gui-phan-hoi" type="submit">Gửi phản hồi</button>
</form>
```

```js
const textarea = document.querySelector("#noi-dung-phan-hoi");
const form = document.querySelector("#phan-hoi");
const submitButton = document.querySelector("#gui-phan-hoi");

textarea.addEventListener("keydown", (event) => {
  const shortcut = (event.ctrlKey || event.metaKey)
    && event.key === "Enter";

  if (!shortcut || event.isComposing) {
    return;
  }

  event.preventDefault();
  form.requestSubmit(submitButton);
});
```

Trong ví dụ:

- Enter **không có Ctrl/Cmd** vẫn được dùng để xuống dòng.
- Phím tắt tùy chọn dùng `requestSubmit()` nên vẫn đi qua kiểm tra ràng buộc và sự kiện `submit`.
- `event.isComposing` giảm rủi ro chen vào khi người dùng đang dùng bộ gõ.
- Nút submit thật vẫn tồn tại để người dùng bàn phím hoặc công nghệ hỗ trợ kích hoạt mà không phải nhớ phím tắt.
- Nếu script lỗi, người dùng vẫn gửi được bằng nút.

Không dùng một listener `document.addEventListener("keydown", ...)` bắt mọi Enter trên toàn trang rồi gửi form. Điều đó có thể phá tương tác trong `textarea`, menu, hộp thoại và các điều khiển khác.

## 21. Kiểm thử bằng DevTools: từ DOM tới request thật

Khi kiểm tra một form có Enter, nên đi theo bốn lớp:

### Lớp 1 — Cấu trúc HTML và DOM

Trong Elements:

- `form` có `action` và `method` đúng không?
- Có nút submit thật với `type="submit"` không?
- Có nút `<button>` thiếu `type` và vô tình trở thành submit không?
- Thứ tự nút submit trong DOM có đúng với ý định không?
- Nút default có đang `disabled` không?
- Input đang focus có thuộc đúng form không?
- Trường có `name` phù hợp để gửi dữ liệu không?
- Có nút ngoài form dùng `form="id"` liên kết vào form không?

### Lớp 2 — Kiểm tra ràng buộc

Trong Console, với một form xác định:

```js
const form = document.querySelector("#form-events");

console.log("Form hợp lệ?", form.checkValidity());

for (const control of form.elements) {
  if ("willValidate" in control && control.willValidate) {
    console.log(control.name, control.validity.valid);
  }
}
```

`checkValidity()` kiểm tra tính hợp lệ theo ràng buộc phía trình duyệt. Nó **không gửi request** và **không chứng minh dữ liệu an toàn hoặc hợp lệ theo nghiệp vụ**.

Nếu form không hợp lệ, hãy xác định trường nào có lỗi và vì sao: `required`, `pattern`, `typeMismatch`, `rangeUnderflow`, v.v.

### Lớp 3 — Sự kiện

Dùng listener `click`, `invalid` (capture) và `submit` để phân biệt:

- Cử chỉ Enter có kích hoạt nút mặc định không?
- Sự kiện `submit` có được phát không?
- `event.submitter` trỏ tới nút nào?
- Có script gọi `preventDefault()` ở sự kiện `click` hoặc `submit` không?

Khi test, hãy ghi rõ **mã thử nghiệm nào đang ngăn gửi** để không nhầm một hành vi có chủ đích với lỗi của trình duyệt.

### Lớp 4 — Network và phản hồi máy chủ

Nếu đã có endpoint thử nghiệm:

1. Mở Network.
2. Nhập dữ liệu hợp lệ.
3. Gửi bằng Enter, xem request nào được tạo.
4. Gửi bằng cách nhấp nút, so sánh URL/payload.
5. Kiểm tra `GET` đưa các trường vào query như dự kiến hay `POST` vào body.
6. Kiểm tra nút có `name/value` nào tham gia gửi.
7. Kiểm tra mã phản hồi, chuyển hướng và thông báo kết quả.
8. Lặp lại với dữ liệu sai: form có bị chặn trước khi gửi hay máy chủ trả lỗi?
9. Khi mất mạng, trang có thông báo tình trạng và cách thử lại rõ ràng không?

Không thử một thao tác có tác động cao như xóa dữ liệu, gửi tiền hoặc tạo đơn hàng thật chỉ để kiểm tra phím Enter.

## 22. Các lỗi thường gặp và cách sửa

### Lỗi 1: Nghĩ Enter luôn gửi mọi form

```html
<form action="/noi-dung" method="post">
  <textarea name="message"></textarea>
</form>
```

Không nên kỳ vọng Enter trong `textarea` gửi form. Nó thường thêm dòng mới. **Sửa:** bổ sung nút submit rõ ràng.

### Lỗi 2: Nút trợ giúp thiếu `type="button"`

```html
<form action="/dang-ky" method="post">
  <input name="email" type="email">
  <button>Mở trợ giúp</button>
  <button type="submit">Đăng ký</button>
</form>
```

Nút trợ giúp có thể trở thành default submit button. **Sửa:** khai báo `type="button"`.

### Lỗi 3: Nút đầu bị disabled nhưng mong Enter kích hoạt nút thứ hai

```html
<form action="/luu" method="post">
  <input name="title">
  <button type="submit" disabled>Lưu nháp</button>
  <button type="submit">Gửi duyệt</button>
</form>
```

**Sửa:** xem lại thứ tự DOM, mục đích của từng nút, trạng thái disabled và hành động mặc định. Không mong thuật toán tự chọn nút khác.

### Lỗi 4: Dùng CSS để đảo nút rồi nghĩ thứ tự mặc định đổi theo

```css
.nut-luu {
  order: 2;
}

.nut-duyet {
  order: 1;
}
```

`order` ảnh hưởng trình bày Flex/Grid, không thay đổi thứ tự cây DOM. **Sửa:** chọn thứ tự DOM theo thứ tự đọc và hành động mặc định có ý nghĩa.

### Lỗi 5: Đăng ký `submit` nhưng không thấy sự kiện khi input sai

```html
<input type="email" name="email" required>
```

Một email rỗng hoặc sai định dạng có thể bị constraint validation ngăn gửi trước sự kiện `submit`. **Sửa:** kiểm tra `form.checkValidity()`, lắng nghe `invalid` ở capture khi cần, và cung cấp thông báo lỗi.

### Lỗi 6: Dùng `form.submit()` để “ép” bỏ lỗi validation

```js
form.submit(); // Bỏ qua constraint validation và submit event.
```

**Sửa:** nếu thực sự cần yêu cầu gửi từ script, dùng `form.requestSubmit(button)` và để quy trình kiểm tra chạy; sửa dữ liệu hoặc quy tắc thay vì lách validation.

### Lỗi 7: Gọi `new FormData(form)` rồi tưởng nút submit không có giá trị

```html
<button type="submit" name="intent" value="save">Lưu</button>
```

`new FormData(form)` không tự biết nút nào được kích hoạt. **Sửa:** nếu cần mô phỏng một nút, dùng `new FormData(form, button)` trong môi trường hỗ trợ.

### Lỗi 8: Chặn toàn bộ phím Enter bằng JavaScript

```js
document.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
  }
});
```

Cách làm này dễ phá thao tác xuống dòng, kích hoạt nút, tương tác menu và hành vi bộ gõ. **Sửa:** dùng HTML gốc trước, chỉ xử lý phím tắt riêng tại phần tử phù hợp.

### Lỗi 9: Nhầm `formnovalidate` với việc máy chủ không cần kiểm tra

`formnovalidate` chỉ thay đổi bước kiểm tra ràng buộc **trong trình duyệt** cho lần gửi tương ứng. Máy chủ vẫn phải kiểm tra dữ liệu và quyền.

### Lỗi 10: Tắt JavaScript thì form không thể gửi

```html
<form>
  <input name="q">
  <button type="button" id="search">Tìm kiếm</button>
</form>
```

Nếu mọi logic gửi chỉ nằm ở listener JavaScript, chức năng tìm kiếm có thể mất khi script lỗi. **Sửa:** dùng `action`, `method="get"` và `button type="submit"` cùng endpoint GET thật, rồi nâng cấp sau.

### Lỗi 11: Dùng Enter làm nút “Xóa” hoặc “Thanh toán” ngoài dự định

Một default submit button gửi tác vụ có tác động cao có thể tạo thao tác ngoài ý muốn. **Sửa:** bố trí hành động mặc định phù hợp, yêu cầu xác nhận khi cần, áp dụng xác thực/CSRF, chống gửi trùng và kiểm tra phía máy chủ.

### Lỗi 12: Không phân biệt thử nghiệm sự kiện với request thật

Khi listener `submit` có `preventDefault()`, log có thể đầy đủ nhưng Network không có request. Đây là **kết quả đúng của mã kiểm thử**, không phải lỗi gửi ngầm.

## 23. Bài thực hành: sửa form tìm kiếm và form biên tập

**Bối cảnh:** Một hệ thống học tập có hai form độc lập.

**Form A — Tìm kiếm:** người học nhập từ khóa, dùng Enter hoặc nút “Tìm” để gửi GET tới `/tai-lieu`. Từ khóa bắt buộc, mã tham số là `q`.

**Form B — Biên tập:** người hướng dẫn nhập tiêu đề và mô tả. Họ có thể mở trợ giúp, lưu nháp hoặc gửi duyệt. Yêu cầu:

- “Mở trợ giúp” **không được gửi form**.
- “Lưu nháp” có thể bỏ qua constraint validation ở trình duyệt.
- “Gửi duyệt” phải kiểm tra tiêu đề bắt buộc.
- Với Enter từ ô tiêu đề khi trình duyệt hỗ trợ gửi ngầm, **hành động mặc định mong muốn là Gửi duyệt**, không phải lưu nháp.
- Enter trong ô mô tả `textarea` phải vẫn cho phép xuống dòng.

Mã ban đầu có lỗi:

```html
<form action="/tai-lieu" method="get">
  <input id="q" name="q">
</form>

<form action="/bai-viet" method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title" required>

  <label for="description">Mô tả</label>
  <textarea id="description" name="description"></textarea>

  <button>Mở trợ giúp</button>
  <button type="submit" name="intent" value="draft"
          formnovalidate>Lưu nháp</button>
  <button type="submit" name="intent" value="review">Gửi duyệt</button>
</form>
```

**Yêu cầu:**

1. Thêm `label`, `required` và nút submit cho Form A.
2. Giải thích nút nào đang là default button của Form B và vì sao.
3. Sửa nút trợ giúp thành `type="button"`.
4. Sắp xếp nút submit trong **thứ tự DOM** để “Gửi duyệt” trở thành default submit button.
5. Giữ `formnovalidate` cho “Lưu nháp”; cho biết điều gì xảy ra nếu tiêu đề rỗng và người dùng nhấp từng nút.
6. Dự đoán `event.submitter.value` khi Enter trong ô tiêu đề với dữ liệu hợp lệ.
7. Dự đoán Enter trong `textarea` thường làm gì.
8. Viết listener `submit` ghi dữ liệu bằng `FormData(form, submitter)` nhưng không gửi thật khi thử nghiệm.
9. Nêu cách kiểm tra khi JavaScript không chạy và khi mạng gặp lỗi.
10. Nêu những việc máy chủ vẫn phải xác minh dù trình duyệt đã kiểm tra `required`.

<details>
<summary>Đáp án gợi ý</summary>

**Form A — Tìm kiếm:**

```html
<form action="/tai-lieu" method="get" role="search">
  <label for="q-search">Từ khóa</label>
  <input id="q-search"
         name="q"
         type="search"
         required>

  <button type="submit">Tìm kiếm</button>
</form>
```

**Form B — Biên tập:**

```html
<form id="form-editor" action="/bai-viet" method="post">
  <label for="title-editor">Tiêu đề</label>
  <input id="title-editor"
         name="title"
         required>

  <label for="description-editor">Mô tả</label>
  <textarea id="description-editor"
            name="description"
            rows="5"></textarea>

  <button type="button" id="help">
    Mở trợ giúp
  </button>

  <!-- Submit button đầu tiên theo DOM là Gửi duyệt. -->
  <button id="review"
          type="submit"
          name="intent"
          value="review">
    Gửi duyệt
  </button>

  <button id="draft"
          type="submit"
          name="intent"
          value="draft"
          formnovalidate>
    Lưu nháp
  </button>
</form>
```

**Kiểm thử sự kiện, không gửi request:**

```js
const form = document.querySelector("#form-editor");

form.addEventListener("submit", (event) => {
  event.preventDefault();

  const submitter = event.submitter;
  const data = submitter instanceof HTMLElement
    && submitter.matches('button[type="submit"]')
    ? new FormData(form, submitter)
    : new FormData(form);

  console.log("Submitter:", submitter?.value);
  console.log("Payload:", [...data.entries()]);
});
```

**Phân tích:**

- Trong mã **ban đầu**, nút “Mở trợ giúp” không có `type` nên có thể trở thành submit button mặc định. Đây là lỗi.
- Trong mã sửa, nút trợ giúp là `type="button"`; nút submit đầu tiên là **Gửi duyệt**.
- Nếu tiêu đề hợp lệ và UA hỗ trợ implicit submission, Enter trong ô tiêu đề có thể dùng submitter `value="review"`.
- Nếu tiêu đề rỗng, gửi qua “Gửi duyệt” bị ràng buộc `required` chặn trước `submit`.
- Nhấp “Lưu nháp” có `formnovalidate`, nên có thể phát `submit` ngay cả khi tiêu đề rỗng; **máy chủ vẫn phải áp dụng quy tắc lưu nháp**.
- Enter trong `textarea` thông thường thêm dòng mới, không phải gửi form.
- Khi tắt JavaScript, cả hai form vẫn có thể gửi tới endpoint tương ứng nếu máy chủ được triển khai.
- Không gửi POST thử nghiệm tới môi trường sản xuất; dùng listener chặn hoặc endpoint thử nghiệm.

**Kiểm tra phục hồi:** nếu mạng lỗi, máy chủ không nhận được request hoặc trả lỗi, giao diện không được nói “Đã lưu thành công”. Với dữ liệu quan trọng, cần cơ chế phát hiện gửi trùng và lưu nháp phù hợp khi cần.

</details>

## 24. Câu hỏi tự kiểm tra

Hãy tự trả lời trước khi mở lại các phần trước:

1. Vì sao việc nhấn Enter trong một `input` không được xem là bảo đảm gửi ở mọi nền tảng?
2. Default button của một form được chọn theo **thứ tự DOM** hay thứ tự CSS?
3. Nếu default button bị `disabled`, Enter có tự chuyển sang nút submit kế tiếp không?
4. Nút `<button>` không ghi `type` nằm trong form thường có hành vi mặc định gì?
5. Form không có nút submit, chứa hai `input type="text"`: vì sao không nên dựa vào implicit submission?
6. Enter trong `textarea` thường làm gì?
7. Vì sao `invalid` có thể xảy ra nhưng `submit` không xảy ra?
8. `formnovalidate` trên một nút tác động gì tới lần gửi bằng nút đó?
9. `SubmitEvent.submitter` giúp phân biệt điều gì trong form nhiều nút?
10. Vì sao `new FormData(form)` không nhất thiết có cặp `intent=save` của nút submit?
11. `requestSubmit()` khác `submit()` ở hai bước quan trọng nào?
12. Làm thế nào thử Enter mà không gửi request POST thật?
13. Vì sao không nên bắt toàn bộ `keydown Enter` trên document để gọi submit?
14. Máy chủ cần kiểm tra những gì khi form được gửi bằng Enter thay vì nhấp nút?

**Gợi ý ngắn:** 2 theo DOM; 3 không; 4 thường là submit; 6 xuống dòng; 9 nút yêu cầu gửi; 11 validation và sự kiện submit. Các câu còn lại hãy đối chiếu mã thử nghiệm và bảng tình huống.

## 25. Danh sách kiểm tra trước khi xuất bản

- [ ] Form có `action`, `method` và các trường `name` chính xác?
- [ ] Mỗi trường nhập có `label` liên kết đúng?
- [ ] Có nút `type="submit"` hiển thị rõ cho hành động chính?
- [ ] Các nút mở trợ giúp, bật bộ lọc, xem trước chỉ làm việc tại chỗ có `type="button"`?
- [ ] Default submit button theo **thứ tự DOM** đúng với hành động người dùng kỳ vọng?
- [ ] Không có nút submit ẩn/disabled vô tình trở thành default button?
- [ ] Nếu có nhiều nút submit, đã kiểm tra `event.submitter` và giá trị `name/value`?
- [ ] `formaction`, `formmethod`, `formnovalidate` trên nút không làm Enter chọn endpoint hoặc quy trình ngoài ý muốn?
- [ ] Khi không có nút submit, ứng dụng không dựa vào hành vi Enter thiếu ổn định giữa các nền tảng?
- [ ] `textarea` cho phép nhập nhiều dòng bằng Enter?
- [ ] Đã kiểm tra các trạng thái rỗng, sai email, sai pattern và form hợp lệ?
- [ ] Đã phân biệt `click`, `invalid`, `submit` và request HTTP thật?
- [ ] Có sử dụng `invalid` ở capture nếu cần quan sát trên form?
- [ ] Các listener `preventDefault()` trong code thử nghiệm đã được xử lý đúng khi triển khai thật?
- [ ] Nếu dùng JavaScript gửi form, có ưu tiên `requestSubmit()` thay vì `submit()` khi cần validation và sự kiện?
- [ ] Phím tắt tùy chọn không xung đột với IME, bàn phím ảo hoặc việc xuống dòng?
- [ ] Thử dùng Tab, Enter và Space để điều khiển form, kiểm tra focus rõ ràng?
- [ ] Đã thử bằng trình duyệt/thiết bị mục tiêu thay vì chỉ suy luận từ một trình duyệt desktop?
- [ ] Form vẫn có hành vi cốt lõi khi JavaScript và CSS không tải?
- [ ] Phía máy chủ kiểm tra dữ liệu, quyền và xử lý lỗi/gửi trùng theo mục đích thao tác?
- [ ] Có phản hồi rõ ràng khi kết nối mạng lỗi hoặc trạng thái lưu không chắc chắn?

## 26. Ghi nhớ

- **Implicit submission** là cơ chế trình duyệt có thể gửi form từ một cử chỉ như Enter trong trường văn bản; cử chỉ cụ thể phụ thuộc nền tảng.
- Khi form có **default submit button**, đó là **nút submit đầu tiên theo thứ tự cây có form owner tương ứng**. Gửi ngầm thường kích hoạt nút đó bằng sự kiện `click`.
- Nếu default button bị `disabled`, thuật toán **không tự chọn nút submit thứ hai**.
- Khi **không có nút submit**, HTML Living Standard hiện hành có điều kiện riêng đối với đúng một input text-like được phép khởi phát implicit submission; **đừng dựa vào việc không có nút** để xây giao diện.
- Enter trong `textarea` thường **xuống dòng**, không phải gửi; không bắt Enter toàn trang bằng JavaScript để cưỡng ép submit.
- Trình duyệt có thể kiểm tra `required`, `type="email"`, `pattern` trước khi phát `submit`; nếu không hợp lệ, có thể có `invalid` nhưng **không có `submit`**.
- `SubmitEvent.submitter` chỉ ra nút dùng để gửi; với API tạo dữ liệu, có thể truyền submitter vào `new FormData(form, submitter)` để kiểm tra cặp tên–giá trị của nút.
- `form.requestSubmit()` tôn trọng kiểm tra và phát `submit` theo quy trình; `form.submit()` trực tiếp **bỏ qua** các bước đó.
- Một form có ngữ nghĩa, có **nút submit thật** và endpoint hoạt động sẽ bền vững hơn khi CSS/JavaScript tải chậm, mạng gặp lỗi hoặc người dùng thao tác bằng công nghệ hỗ trợ.
- **Kiểm thử thực tế** cần bao gồm DOM, loại nút, trạng thái disabled, dữ liệu hợp lệ/không hợp lệ, sự kiện và request HTTP ở nhiều môi trường.

**Tài liệu tham khảo:** [HTML Living Standard – Implicit submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#implicit-submission), [HTML Living Standard – Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm), [MDN – submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event), [MDN – SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter), [MDN – HTMLFormElement.requestSubmit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit), [MDN – HTMLFormElement.submit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit), [MDN – FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData).
