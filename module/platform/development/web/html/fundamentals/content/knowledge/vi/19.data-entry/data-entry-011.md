# Thiết kế biểu mẫu nhiều bước với nhóm trường, tiến độ và focus giúp người dùng nhận biết bước hiện tại

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân chia một biểu mẫu dài thành các **bước có ý nghĩa**, thay vì chỉ chia đều theo số lượng ô nhập.
- Tổ chức trường bằng `fieldset`, `legend`, `label` và tiêu đề để người dùng hiểu từng câu hỏi đang phục vụ mục đích gì.
- Hiển thị tiến độ như **“Bước 2 trên 3 — Nhu cầu thuê phòng”**, đánh dấu bước hiện tại bằng `aria-current="step"` và không nhầm việc đang xem một bước với việc đã lưu thành công.
- Quản lý focus khi người dùng chọn **Tiếp tục**, **Quay lại** hoặc cần sửa lỗi; hiểu quan hệ giữa focus, cuộn trang và thông báo cho trình đọc màn hình.
- Chọn giữa biểu mẫu nhiều trang do **máy chủ** xử lý và biểu mẫu một trang được **JavaScript tăng cường**, biết cách giữ phương án hoạt động khi JavaScript lỗi.
- Kiểm tra dữ liệu ở từng bước mà không để các trường bị ẩn gây lỗi “invalid form control is not focusable”, đồng thời kiểm tra lại **toàn bộ dữ liệu ở máy chủ** khi gửi.
- Xử lý tình huống người dùng quay lại, làm mới trang, mất mạng, gửi trùng, thay đổi dữ liệu hoặc dùng bàn phím và công nghệ hỗ trợ.
- Xây dựng và kiểm thử một biểu mẫu minh họa có ba bước, tiến độ, focus và lời giải thực hành.

## 1. Biểu mẫu nhiều bước giải quyết vấn đề nào?

Một trang đăng ký xem phòng có thể cần thông tin liên hệ, nhu cầu thuê, ngày hẹn và lời xác nhận trước khi gửi. Nếu đặt tất cả trên một trang, người dùng có thể bị ngợp bởi nhiều nhóm câu hỏi. **Biểu mẫu nhiều bước** (*multi-step form*, thường gọi là *wizard*) cho phép tập trung vào một nhóm tại một thời điểm.

Ví dụ phân chia theo mục đích:

```text
Đăng ký xem phòng
       │
       ▼
Bước 1/3: Thông tin liên hệ
  - Họ tên
  - Email
       │ Tiếp tục
       ▼
Bước 2/3: Nhu cầu xem phòng
  - Khu vực
  - Số người
  - Ngày mong muốn
       │ Tiếp tục
       ▼
Bước 3/3: Ghi chú và xác nhận
  - Ghi chú
  - Xác nhận đã kiểm tra thông tin
       │ Gửi yêu cầu
       ▼
Máy chủ kiểm tra → xác nhận hoặc thông báo lỗi
```

Đây là ba **bước giao diện**, không nhất thiết là ba lần gửi dữ liệu lên máy chủ. Một ứng dụng có thể dùng một request cuối cùng hoặc lưu tiến độ sau mỗi bước. Phải xác định rõ cơ chế đó khi thiết kế.

### Khi nào nên và không nên dùng?

| Tình huống | Hướng cân nhắc | Lý do |
| --- | --- | --- |
| Form có 2–4 trường độc lập | Một trang thường đủ | Nhiều bước có thể làm tăng thao tác không cần thiết. |
| Form dài gồm các nhóm có mục đích rõ | Nhiều bước có thể hữu ích | Người dùng tập trung vào từng nhóm. |
| Bước sau phụ thuộc câu trả lời trước | Nhiều bước có thể giúp điều hướng | Chỉ hiển thị câu hỏi liên quan, nhưng phải cho sửa lại lựa chọn. |
| Cần xem lại toàn bộ thông tin trước thao tác quan trọng | Có thể thêm bước xem lại | Tránh gửi nhầm khi hành động khó hoàn tác. |
| Người dùng cần đối chiếu nhiều trường cùng lúc | Cân nhắc một trang hoặc bản tóm tắt song song | Việc ẩn trường có thể khiến đối chiếu khó hơn. |
| Form có nguy cơ mất dữ liệu khi kết nối yếu | Thiết kế lưu nháp/khôi phục trước khi thêm nhiều bước | Nhiều bước không tự tạo cơ chế lưu dữ liệu. |

**Nhiều bước không đồng nghĩa dễ sử dụng hơn trong mọi trường hợp.** Chia quá nhỏ khiến người dùng phải bấm nhiều nút, khó xem tổng thể và có thể tưởng rằng mỗi lần nhấn “Tiếp tục” là đã gửi yêu cầu. Hãy chia theo **ý nghĩa nghiệp vụ và khả năng nhận biết**, không chia đều năm ô một bước.

## 2. Ba thứ người dùng luôn cần biết

Ở mỗi thời điểm, thiết kế cần trả lời:

1. **Tôi đang ở đâu?** Ví dụ: “Bước 2 trên 3 — Nhu cầu thuê phòng”.
2. **Tôi cần làm gì tại đây?** Có tiêu đề bước, nhãn trường, hướng dẫn và trạng thái bắt buộc rõ ràng.
3. **Tôi có thể đi tiếp hoặc quay lại như thế nào?** Nút “Tiếp tục”, “Quay lại”, cuối cùng là “Gửi yêu cầu”.

Một mẫu trình bày:

```text
Đăng ký xem phòng
Thông tin liên hệ  —  Nhu cầu thuê  —  Xác nhận
                        ▲
                    Bước hiện tại

Bước 2 trên 3 — Nhu cầu thuê phòng
Khu vực muốn xem: [Chọn khu vực     ▾]
Số người đến xem: [2                 ]
Ngày dự kiến:     [Chọn ngày         ]

[Quay lại]                       [Tiếp tục]
```

Tiến độ không nên chỉ là ba vòng tròn được tô màu. Người dùng có thể không nhận ra màu sắc, dùng chế độ tương phản cao hoặc duyệt trang bằng trình đọc màn hình. Vì vậy, **văn bản thể hiện tên bước và vị trí** vẫn cần có trong HTML.

### Đừng nhầm “đang xem” với “đã lưu”

Nhấn “Tiếp tục” có thể chỉ ẩn nhóm trường thứ nhất và mở nhóm thứ hai trên **cùng một trang**, không gửi dữ liệu lên máy chủ. Giao diện không nên ghi “Đã lưu thành công” nếu chưa có phản hồi xác nhận từ nơi lưu.

Ngược lại, nếu máy chủ thực sự lưu nháp sau mỗi bước, nên thông báo rõ kết quả: “Đã lưu bản nháp” hoặc “Không lưu được; vui lòng thử lại”, dựa trên **kết quả thật**.

## 3. Chia nhóm trường bằng HTML ngữ nghĩa

`fieldset` nhóm các điều khiển có cùng một câu hỏi hoặc mục đích; `legend` đặt tên nhóm. `label` gắn tên trường với phần tử nhập qua `for` và `id`.

```html
<section aria-labelledby="buoc-lien-he">
  <h2 id="buoc-lien-he">Bước 1 — Thông tin liên hệ</h2>

  <fieldset>
    <legend>Thông tin người đăng ký</legend>

    <label for="ho-ten">Họ và tên (bắt buộc)</label>
    <input
      id="ho-ten"
      name="ho_ten"
      type="text"
      autocomplete="name"
      required
    >

    <label for="email">Email liên hệ (bắt buộc)</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required
    >
  </fieldset>
</section>
```

Ở đây:

- `section` tạo một khu vực nội dung với tiêu đề `h2` xác định **bước**.
- `fieldset` và `legend` nhóm hai trường liên hệ. Khi người dùng chuyển qua các trường, công nghệ hỗ trợ có thể sử dụng ngữ cảnh nhóm.
- `label for="ho-ten"` trỏ tới `id="ho-ten"`; `name="ho_ten"` là tên trường khi gửi form. `id` không tự thay cho `name`.
- `autocomplete` hỗ trợ điền dữ liệu liên hệ; `required` giúp trình duyệt kiểm tra trước khi gửi, nhưng **không thay kiểm tra máy chủ**.

Nếu bước chỉ có một trường đơn giản, không nhất thiết tạo thêm nhiều tầng `fieldset` không có ý nghĩa. Nếu có các nhóm radio hoặc checkbox, `fieldset`/`legend` đặc biệt hữu ích để nêu câu hỏi chung.

### Nhóm câu trả lời theo bản chất dữ liệu

Ví dụ bước “Nhu cầu thuê”:

```html
<section aria-labelledby="buoc-nhu-cau">
  <h2 id="buoc-nhu-cau">Bước 2 — Nhu cầu thuê</h2>

  <fieldset>
    <legend>Thông tin tìm phòng</legend>

    <label for="khu-vuc">Khu vực muốn xem (bắt buộc)</label>
    <select id="khu-vuc" name="khu_vuc" required>
      <option value="">Chọn khu vực</option>
      <option value="quan-3">Quận 3</option>
      <option value="quan-7">Quận 7</option>
    </select>

    <label for="so-nguoi">Số người đến xem (1–5)</label>
    <input id="so-nguoi" name="so_nguoi"
           type="number" min="1" max="5" step="1" required>
  </fieldset>
</section>
```

`select` phù hợp với tập khu vực hữu hạn; `type="number"` phù hợp với số lượng thực sự dùng để so sánh. Nếu người dùng nhập **mã phòng có số 0 đầu**, lại nên dùng `type="text"` thay vì `number`.

Không nên chọn kiểu ô nhập chỉ để có bàn phím ảo đẹp mắt. Từng bước phải giữ **ý nghĩa dữ liệu chính xác** và có thể được gửi/kiểm tra độc lập khi cần.

## 4. Tiến độ: danh sách bước, `aria-current` và `progress`

Một cách mô tả tiến độ là dùng danh sách có thứ tự:

```html
<p>Bước 2 trên 3: Nhu cầu thuê phòng</p>

<ol aria-label="Các bước đăng ký xem phòng">
  <li>Thông tin liên hệ</li>
  <li aria-current="step">Nhu cầu thuê phòng</li>
  <li>Xác nhận</li>
</ol>
```

`ol` biểu thị các bước có thứ tự. `aria-current="step"` chỉ ra **mục hiện tại** trong tập bước. Chỉ đặt trạng thái này cho **một** bước tại một thời điểm trong cùng trình tự.

### Khi danh sách chỉ để báo tiến độ

Nếu các bước chưa phải liên kết, không cần đưa chúng vào `nav` chỉ vì giao diện trông giống thanh điều hướng. Danh sách trạng thái có thể nằm trong `ol` thông thường.

Nếu người dùng được phép mở lại bước đã qua bằng liên kết, có thể dùng `nav aria-label="Các bước đăng ký"` với những `a href` thực sự dẫn tới URL/bước hợp lệ. **Không biến các bước chưa đủ điều kiện thành liên kết giả** như `href="#"`.

```html
<nav aria-label="Các bước đăng ký">
  <ol>
    <li><a href="/dang-ky/buoc-1">Thông tin liên hệ</a></li>
    <li>
      <a href="/dang-ky/buoc-2" aria-current="step">
        Nhu cầu thuê phòng
      </a>
    </li>
    <li><span>Xác nhận — chưa đến bước này</span></li>
  </ol>
</nav>
```

Đoạn mã này chỉ hợp lý nếu máy chủ cung cấp các URL thực và có quyền truy cập phù hợp. Không để người dùng đoán rằng có thể nhảy thẳng tới bước cuối nếu hệ thống chưa hỗ trợ.

### Khi nào thêm `progress`?

Phần tử `progress` biểu diễn mức độ hoàn thành của một tác vụ trong khoảng xác định:

```html
<label for="tien-do">Tiến độ điền biểu mẫu</label>
<progress id="tien-do" value="2" max="3">2 trên 3</progress>
<p>Bước 2 trên 3 — Nhu cầu thuê phòng</p>
```

Nếu ứng dụng xác định rõ ba bước và đang ở bước 2, có thể dùng `value="2" max="3"` để biểu diễn tiến độ theo bước. Tuy nhiên, người dùng có thể **chưa nhập xong** bước 2; vì vậy, câu “Bước 2 trên 3” thường chính xác hơn “Đã hoàn thành 67% thông tin”.

Không dùng một phần trăm tùy ý không khớp tiến độ thật. Với biểu mẫu một trang không có JavaScript, nếu mọi nhóm đều hiển thị đồng thời, không nên cố báo “Bước hiện tại: 1” như thể đang ở chế độ wizard. Trong ví dụ tăng cường dưới đây, vùng tiến độ được **ẩn mặc định** và chỉ hiện khi chế độ nhiều bước thực sự được kích hoạt.

### Một số việc không nên làm với ARIA

- Không đặt `aria-selected="true"` để thay `aria-current="step"` trên một danh sách bước thông thường. `aria-selected` thuộc những mô hình lựa chọn như tab và có quy tắc khác.
- Không thêm `role="tablist"`/`role="tab"` chỉ vì thanh tiến độ trông giống tab. Một wizard không tự nhiên là bộ tab có thể chuyển đến mọi bước.
- Không gắn `aria-current="step"` lên cả ba mục.
- Không cho rằng CSS đổi màu một mục là đủ để thông báo trạng thái.
- Không dùng `aria-live` trên toàn bộ form; điều đó có thể khiến quá nhiều nội dung bị đọc lại.

## 5. Focus: người dùng phải biết phần mới bắt đầu ở đâu

**Focus** là vị trí tương tác hiện tại của bàn phím và công nghệ hỗ trợ. Khi người dùng nhấn “Tiếp tục”, một phần giao diện bị ẩn và phần khác hiện lên. Nếu focus vẫn nằm trên một nút vừa bị ẩn hoặc ở vị trí không liên quan, họ có thể không biết giao diện đã đổi.

### Quy tắc chuyển bước cơ bản

Khi người dùng kích hoạt “Tiếp tục”:

1. Kiểm tra dữ liệu của bước hiện tại.
2. Nếu có lỗi, **giữ nguyên bước**, hiển thị lỗi rõ và đưa focus đến trường lỗi đầu tiên hoặc tóm tắt lỗi phù hợp.
3. Nếu hợp lệ, hiển thị bước tiếp theo, cập nhật tiến độ và trạng thái bước hiện tại.
4. Đưa focus tới **tiêu đề bước mới** hoặc một phần mở đầu được xác định rõ; người dùng từ đó có thể tiếp tục bằng Tab.

Khi người dùng nhấn “Quay lại”, cho phép sửa dữ liệu trước đó; **không xóa các giá trị đã nhập** chỉ vì chuyển bước. Đưa focus tới tiêu đề bước vừa mở hoặc vị trí hợp lý đã được thiết kế.

### Để tiêu đề có thể nhận focus theo chương trình

```html
<h2 id="buoc-2" tabindex="-1">Bước 2 — Nhu cầu thuê phòng</h2>
```

`tabindex="-1"` cho phép JavaScript gọi `focus()` trên tiêu đề mà **không đưa tiêu đề vào thứ tự Tab thông thường**. Nó không bắt buộc tiêu đề trở thành một nút bấm.

```js
const tieuDe = document.getElementById('buoc-2');
if (tieuDe) tieuDe.focus();
```

Điều kiện quan trọng: tiêu đề phải **đang hiển thị** trước khi nhận focus. Không cố focus một phần tử còn mang `hidden` hoặc nằm trong vùng `display: none`.

### Focus và vùng thông báo trạng thái không giống nhau

Hai cơ chế bổ trợ:

- **Focus:** giúp người dùng biết nơi tiếp tục thao tác sau thay đổi lớn của giao diện.
- **Vùng trạng thái:** có thể báo thay đổi ngắn như “Bước 2 trên 3 — Nhu cầu thuê phòng”.

Ví dụ:

```html
<p id="trang-thai-buoc" role="status">
  Bước 1 trên 3 — Thông tin liên hệ
</p>
```

Khi thay đổi nội dung của phần tử có `role="status"`, nhiều trình đọc màn hình có thể đọc thông điệp mà không cần chuyển focus. `role="status"` thường có tính chất thông báo lịch sự (*polite*). Nhưng hành vi cụ thể khác nhau giữa trình duyệt và công nghệ hỗ trợ; **không dùng thông báo trạng thái như cách thay thế hoàn toàn việc quản lý focus**.

Nếu vừa focus tiêu đề bước vừa phát một thông báo gần giống nhau, có thể xảy ra đọc lặp. Hãy thử trên công nghệ hỗ trợ mục tiêu và giữ thông điệp ngắn.

### Đừng cướp focus khi người dùng đang nhập

Không đưa focus về tiêu đề ở mỗi lần người dùng thay đổi một ký tự, chọn radio hay điền email. Chỉ chuyển focus khi có một **thay đổi điều hướng rõ ràng**, như sang bước khác hoặc xử lý lỗi theo yêu cầu gửi.

Nếu giao diện tự mở câu hỏi bổ sung theo một lựa chọn, cần cân nhắc liệu có thực sự phải chuyển focus hay chỉ cập nhật nội dung kề ngay sau trường lựa chọn; tránh làm người dùng mất vị trí nhập bất ngờ.

## 6. Hai cách triển khai: nhiều trang ở máy chủ và một trang tăng cường JavaScript

Có hai kiến trúc phổ biến. Cả hai đều phải có **kiểm tra ở máy chủ** và phương án quản lý dữ liệu đang nhập.

| Tiêu chí | Mỗi bước là một trang HTML | Một trang có các nhóm được ẩn/hiện bằng JS |
| --- | --- | --- |
| Đường đi | Chuyển tới URL/response mới ở mỗi bước | Ở lại trang, thay vùng bước đang hiện |
| Hoạt động khi JS tắt | Có thể hoạt động hoàn toàn nếu máy chủ xử lý từng bước | Chỉ hoạt động nếu thiết kế HTML dự phòng phù hợp |
| Lưu dữ liệu giữa các bước | Máy chủ cần lưu trạng thái nháp hoặc cách truyền an toàn | Có thể giữ trong bộ nhớ trang; muốn phục hồi khi reload cần giải pháp bổ sung |
| Kiểm tra | Server kiểm tra trước khi sang bước tiếp | Client kiểm tra để phản hồi sớm; server kiểm tra toàn bộ khi gửi |
| Focus | Cần tiêu đề và vị trí đọc rõ ở mỗi response | JS phải chủ động focus sau khi hiện bước |
| Back/refresh | Có thể dùng URL và chức năng lịch sử nếu thiết kế phù hợp | Nút Quay lại trong form phải có logic; reload có thể mất trạng thái |
| Mạng chậm | Chuyển bước có thể chờ request | Chuyển bước nội bộ nhanh, nhưng gửi cuối vẫn phụ thuộc mạng |

**Không có kiến trúc nào tự động an toàn hoặc dễ tiếp cận hơn chỉ vì dùng nhiều hay ít JavaScript.** Quyết định phụ thuộc khối lượng dữ liệu, nhu cầu lưu nháp, khả năng tiếp tục trên thiết bị khác và yêu cầu kết nối.

## 7. Phương án không phụ thuộc JavaScript: từng bước do máy chủ xử lý

Một hướng bền vững là để mỗi bước có URL đọc được và một POST hợp lệ. Máy chủ kiểm tra dữ liệu của bước trước khi chuyển tiếp.

```text
GET  /dang-ky/buoc-1
  → HTML bước 1
POST /dang-ky/buoc-1
  → kiểm tra liên hệ, lưu nháp hợp lệ
  → 303 See Other đến /dang-ky/buoc-2

GET  /dang-ky/buoc-2
  → HTML bước 2 với trạng thái đã lưu
POST /dang-ky/buoc-2
  → kiểm tra nhu cầu thuê, lưu nháp hợp lệ
  → 303 See Other đến /dang-ky/buoc-3

GET  /dang-ky/buoc-3
  → trang xem lại/xác nhận
POST /dang-ky/xac-nhan
  → kiểm tra toàn bộ dữ liệu và quyền, tạo yêu cầu
  → 303 See Other đến trang kết quả
```

Các đường dẫn chỉ minh họa thiết kế, không phải endpoint đang tồn tại. Có thể chọn cấu trúc URL khác, nhưng phải có **quy tắc điều hướng và kiểm soát quyền ở máy chủ**.

### Ví dụ HTML một bước do máy chủ trả về

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Bước 2/3 — Nhu cầu thuê phòng</title>
  </head>
  <body>
    <main>
      <h1>Đăng ký xem phòng</h1>
      <p>Bước 2 trên 3 — Nhu cầu thuê phòng</p>

      <ol aria-label="Các bước đăng ký">
        <li>Thông tin liên hệ</li>
        <li aria-current="step">Nhu cầu thuê phòng</li>
        <li>Xác nhận</li>
      </ol>

      <form action="/dang-ky/buoc-2" method="post">
        <!-- Server phải thay token minh họa bằng giá trị thật. -->
        <input type="hidden" name="_csrf"
               value="SERVER_GENERATED_TOKEN">

        <fieldset>
          <legend>Nhu cầu xem phòng</legend>
          <label for="khu-vuc">Khu vực (bắt buộc)</label>
          <select id="khu-vuc" name="khu_vuc" required>
            <option value="">Chọn khu vực</option>
            <option value="quan-3">Quận 3</option>
            <option value="quan-7">Quận 7</option>
          </select>

          <label for="so-nguoi">Số người (1–5)</label>
          <input id="so-nguoi" name="so_nguoi"
                 type="number" min="1" max="5"
                 step="1" required>
        </fieldset>

        <p>
          <a href="/dang-ky/buoc-1">Quay lại thông tin liên hệ</a>
        </p>
        <button type="submit">Lưu và tiếp tục</button>
      </form>
    </main>
  </body>
</html>
```

Trong ví dụ, nút “Lưu và tiếp tục” chỉ nên dùng nhãn đó nếu máy chủ **thật sự lưu trạng thái hợp lệ**. Nếu POST lỗi, giữ người dùng ở bước 2, trả thông báo dễ hiểu và cho sửa dữ liệu.

### Lưu nháp an toàn giữa các trang

Khi bước 2 cần dữ liệu từ bước 1, máy chủ có thể lưu bản nháp theo phiên hoặc định danh tạm thời được bảo vệ. Cần xem xét:

- Ai được tạo, đọc và sửa bản nháp?
- Bản nháp hết hạn lúc nào? Có thể tiếp tục trên thiết bị khác không?
- Khi quay lại bước cũ, các giá trị được điền lại từ đâu?
- Có thông tin nhạy cảm nào bị đưa vào query URL, log hoặc liên kết chia sẻ không?
- Nếu hai tab cùng mở một bản nháp, cập nhật nào được ưu tiên?
- Khi hoàn thành, bản nháp được đánh dấu ra sao để không tạo yêu cầu trùng?

Không nên chuyển toàn bộ họ tên, email hoặc dữ liệu cá nhân qua URL query chỉ để “mang giá trị sang bước tiếp”. Cũng không tin một trường `hidden` chứa giá hoặc quyền chỉ vì nó đi qua các bước của form.

### Quay lại và tải lại

Nếu mỗi bước có URL thật, nút Back của trình duyệt có thể hỗ trợ điều hướng, nhưng cách hiện lại giá trị phụ thuộc cache, phản hồi và trạng thái nháp. Thiết kế nên bảo đảm **đường Quay lại rõ ràng ngay trong UI** và lấy lại dữ liệu đã lưu khi người dùng mở lại một bước.

Nếu yêu cầu đã được gửi thành công, bước xác nhận lại không được tạo thêm một bản ghi chỉ vì người dùng tải lại trang. Máy chủ cần cơ chế chống xử lý trùng theo nghiệp vụ.

## 8. Phương án tăng cường: toàn bộ trường có sẵn trong HTML, JS chuyển bước

Nếu muốn chuyển bước nhanh mà không tải lại trang, bạn có thể đặt toàn bộ trường trong **một `form` duy nhất**, ban đầu **hiển thị tất cả các nhóm** để vẫn dùng được khi JavaScript bị tắt.

Sau khi JavaScript khởi tạo thành công:

1. Hiển thị vùng tiến độ.
2. Ẩn các nhóm chưa phải bước hiện tại bằng `hidden`.
3. Hiển thị nút “Tiếp tục” và “Quay lại” theo từng bước.
4. Kiểm tra bước hiện tại trước khi cho sang bước tiếp.
5. Quản lý focus và cập nhật `aria-current="step"`.
6. Ở bước cuối, kiểm tra toàn bộ trường trước khi gửi **một POST thật** lên máy chủ.

Thiết kế này gọi là *progressive enhancement*: HTML cơ bản có nhiệm vụ thật, JavaScript chỉ cải thiện cách điều hướng.

### Vì sao không ẩn tất cả bước phía sau ngay trong HTML?

Ví dụ dễ sai:

```html
<form action="/dang-ky" method="post">
  <section id="buoc-1">
    <input name="email" type="email" required>
  </section>
  <section id="buoc-2" hidden>
    <input name="ngay_xem" type="date" required>
  </section>
  <button type="submit">Gửi</button>
</form>
```

Nếu JavaScript lỗi, phần bước 2 sẽ **không bao giờ hiện**, nhưng trường `required` bên trong có thể vẫn tham gia kiểm tra hợp lệ của form. Khi nhấn Gửi, trình duyệt có thể gặp trường không hợp lệ nhưng không thể focus vì vùng đích bị ẩn.

Vấn đề này thường được nhận ra qua thông báo Console kiểu **“An invalid form control is not focusable”**. Thêm `display: none` hoặc `hidden` không tự loại trường khỏi mọi phép kiểm tra.

Mẫu tăng cường bên dưới tránh vấn đề bằng cách:

- Ban đầu **không ẩn các nhóm trường** trong HTML.
- Chỉ ẩn nhóm sau khi JS đã gắn trình xử lý.
- Trong chế độ wizard, dùng `form.noValidate = true` để **tắt bước kiểm tra tự động lúc submit**, sau đó kiểm tra tường minh từng nhóm, **hiện nhóm lỗi trước khi gọi `reportValidity()`**.
- Không dùng `disabled` để “giấu” nhóm, vì điều khiển `disabled` thường **không được gửi** trong dữ liệu form.

Lưu ý: tắt kiểm tra tự động ở chế độ JS đồng nghĩa tác giả **chịu trách nhiệm triển khai đúng việc kiểm tra và báo lỗi**. Mã minh họa là ví dụ để học, không thay thế kiểm tra toàn bộ dữ liệu ở máy chủ.

## 9. Ví dụ hoàn chỉnh: form ba bước với tiến độ và focus

Ví dụ dưới đây gồm ba bước:

1. **Liên hệ:** họ tên, email.
2. **Nhu cầu:** khu vực, số người, ngày dự kiến.
3. **Ghi chú và xác nhận:** ghi chú tự do và ô xác nhận đã kiểm tra thông tin.

**Nếu không có JavaScript**, tất cả trường hiện trên một trang với nút Gửi. **Khi JavaScript chạy**, giao diện chuyển thành wizard có nút Tiếp tục/Quay lại và focus được điều khiển rõ.

Tệp HTML mẫu:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký xem phòng — Biểu mẫu ba bước</title>
    <style>
      body {
        max-width: 46rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.5 system-ui, sans-serif;
      }

      fieldset {
        border: 1px solid #8d959d;
        padding: 1rem;
      }

      label {
        display: block;
        margin-block-start: 0.75rem;
      }

      input,
      select,
      textarea,
      button {
        font: inherit;
        max-width: 100%;
      }

      .hanh-dong {
        display: flex;
        gap: 0.75rem;
        flex-wrap: wrap;
        margin-block-start: 1.5rem;
      }

      [hidden] {
        display: none !important;
      }

      :focus-visible {
        outline: 3px solid #195f97;
        outline-offset: 3px;
      }

      [aria-current="step"] {
        font-weight: 700;
        text-decoration: underline;
      }
    </style>
  </head>

  <body>
    <main>
      <h1>Đăng ký xem phòng</h1>
      <p>
        Điền thông tin liên hệ và nhu cầu; các mục bắt buộc cần
        hoàn thành trước khi gửi.
      </p>

      <!-- Không có JS: vùng tiến độ này không xuất hiện. -->
      <div id="vung-tien-do" hidden>
        <p id="thong-bao-buoc" role="status"></p>
        <ol id="cac-buoc" aria-label="Các bước đăng ký">
          <li>Thông tin liên hệ</li>
          <li>Nhu cầu xem phòng</li>
          <li>Ghi chú và xác nhận</li>
        </ol>
        <label for="tien-do">Vị trí hiện tại trong biểu mẫu</label>
        <progress id="tien-do" max="3" value="1">1 trên 3</progress>
      </div>

      <form id="dang-ky" action="/yeu-cau-xem-phong" method="post">
        <!-- Server cần thêm CSRF token thật nếu kiến trúc cần bảo vệ CSRF. -->

        <section data-step-panel aria-labelledby="tieu-de-buoc-1">
          <h2 id="tieu-de-buoc-1" tabindex="-1">
            Bước 1 — Thông tin liên hệ
          </h2>
          <fieldset>
            <legend>Thông tin người đăng ký</legend>

            <label for="ho-ten">Họ và tên (bắt buộc)</label>
            <input id="ho-ten" name="ho_ten"
                   type="text" autocomplete="name"
                   maxlength="100" required>

            <label for="email">Email (bắt buộc)</label>
            <input id="email" name="email"
                   type="email" autocomplete="email"
                   maxlength="254" required>
          </fieldset>
        </section>

        <section data-step-panel aria-labelledby="tieu-de-buoc-2">
          <h2 id="tieu-de-buoc-2" tabindex="-1">
            Bước 2 — Nhu cầu xem phòng
          </h2>
          <fieldset>
            <legend>Thông tin phòng cần xem</legend>

            <label for="khu-vuc">Khu vực (bắt buộc)</label>
            <select id="khu-vuc" name="khu_vuc" required>
              <option value="">Chọn khu vực</option>
              <option value="quan-3">Quận 3</option>
              <option value="quan-7">Quận 7</option>
            </select>

            <label for="so-nguoi">Số người đến xem (1–5)</label>
            <input id="so-nguoi" name="so_nguoi"
                   type="number" min="1" max="5" step="1" required>

            <label for="ngay-xem">Ngày dự kiến xem phòng</label>
            <input id="ngay-xem" name="ngay_xem"
                   type="date" required>
          </fieldset>
        </section>

        <section data-step-panel aria-labelledby="tieu-de-buoc-3">
          <h2 id="tieu-de-buoc-3" tabindex="-1">
            Bước 3 — Ghi chú và xác nhận
          </h2>
          <fieldset>
            <legend>Thông tin cuối cùng trước khi gửi</legend>

            <label for="ghi-chu">Ghi chú (không bắt buộc)</label>
            <textarea id="ghi-chu" name="ghi_chu"
                      rows="4" maxlength="500"></textarea>

            <label>
              <input type="checkbox" name="da_kiem_tra"
                     value="co" required>
              Tôi đã kiểm tra các thông tin đã nhập.
            </label>
            <p>
              Nếu cần sửa, hãy chọn Quay lại để xem bước trước.
            </p>
          </fieldset>
        </section>

        <div class="hanh-dong">
          <!-- Không có JS: chỉ nút Gửi hiện, toàn bộ trường đều hiện. -->
          <button id="quay-lai" type="button" hidden>Quay lại</button>
          <button id="tiep-tuc" type="button" hidden>Tiếp tục</button>
          <button id="gui" type="submit">Gửi yêu cầu xem phòng</button>
        </div>
      </form>
    </main>

    <script>
      const form = document.getElementById('dang-ky');
      const panels = [...form.querySelectorAll('[data-step-panel]')];
      const titles = panels.map((panel) => panel.querySelector('h2'));
      const items = [...document.querySelectorAll('#cac-buoc li')];
      const progressArea = document.getElementById('vung-tien-do');
      const progress = document.getElementById('tien-do');
      const message = document.getElementById('thong-bao-buoc');
      const back = document.getElementById('quay-lai');
      const next = document.getElementById('tiep-tuc');
      const submit = document.getElementById('gui');
      let current = 0;

      function showStep(index, moveFocus) {
        current = index;

        panels.forEach((panel, i) => {
          panel.hidden = i !== index;
        });

        items.forEach((item, i) => {
          if (i === index) {
            item.setAttribute('aria-current', 'step');
          } else {
            item.removeAttribute('aria-current');
          }
        });

        const stepNames = [
          'Thông tin liên hệ',
          'Nhu cầu xem phòng',
          'Ghi chú và xác nhận'
        ];

        message.textContent =
          'Bước ' + (index + 1) + ' trên ' + panels.length +
          ' — ' + stepNames[index];

        progress.value = index + 1;
        back.hidden = index === 0;
        next.hidden = index === panels.length - 1;
        submit.hidden = index !== panels.length - 1;

        // Đảm bảo bước đã hiện trước khi focus tiêu đề.
        if (moveFocus) titles[index].focus();
      }

      function validateStep(index) {
        const fields = [
          ...panels[index].querySelectorAll('input, select, textarea')
        ].filter((field) => !field.disabled);

        const invalid = fields.find((field) => !field.checkValidity());
        if (!invalid) return true;

        // Nếu lỗi ở bước trước đang bị ẩn, phải mở bước đó trước.
        if (index !== current) showStep(index, true);
        invalid.reportValidity();
        return false;
      }

      next.addEventListener('click', () => {
        if (validateStep(current)) {
          showStep(current + 1, true);
        }
      });

      back.addEventListener('click', () => {
        if (current > 0) showStep(current - 1, true);
      });

      form.addEventListener('submit', (event) => {
        // Kiểm tra tất cả các bước, kể cả bước đang bị ẩn.
        for (let i = 0; i < panels.length; i += 1) {
          if (!validateStep(i)) {
            event.preventDefault();
            return;
          }
        }
        // Khi hợp lệ: để form POST bình thường tới action.
        // Máy chủ vẫn phải kiểm tra lại toàn bộ dữ liệu.
      });

      // Chỉ bật chế độ nhiều bước sau khi đã gắn xử lý.
      // Native validation khi submit được thay bằng việc kiểm tra
      // từng nhóm và mở nhóm có lỗi trước khi reportValidity().
      form.noValidate = true;
      progressArea.hidden = false;
      next.hidden = false;
      showStep(0, false);
    </script>
  </body>
</html>
```

### Đọc ví dụ theo ba trường hợp

**Trường hợp A — JavaScript tắt:** HTML ban đầu có ba `section` đều hiển thị. Nút “Quay lại” và “Tiếp tục” mang `hidden` nên không xuất hiện; nút “Gửi yêu cầu xem phòng” vẫn có mặt. Trình duyệt dùng constraint validation bình thường. Nếu máy chủ triển khai `/yeu-cau-xem-phong`, form vẫn có đường gửi hoạt động.

**Trường hợp B — JavaScript chạy:** mã gắn các listener rồi mới bật chế độ nhiều bước. Vùng tiến độ hiện lên, chỉ bước 1 được hiển thị; nút Tiếp tục dẫn sang bước 2 sau khi các trường ở bước 1 hợp lệ. Mỗi lần chuyển, nội dung `aria-current="step"` và văn bản “Bước x trên 3” được cập nhật; tiêu đề bước mới nhận focus.

**Trường hợp C — Có dữ liệu sai:** khi nhấn Tiếp tục, `validateStep()` tìm điều khiển không hợp lệ trong bước hiện tại và gọi `reportValidity()`. Khi gửi ở bước cuối, trình xử lý đi qua cả ba bước; nếu lỗi nằm ở bước bị ẩn, nó **mở bước có lỗi trước** rồi mới yêu cầu trình duyệt trình bày lỗi. Nhờ đó tránh cố focus một trường vẫn đang ẩn.

### Những giới hạn cố ý của ví dụ

Mã trên nhằm minh họa **cấu trúc, tiến độ, focus và validation theo bước**. Nó chưa phải giải pháp sản xuất hoàn chỉnh:

- Không lưu nháp khi người dùng tải lại hoặc đóng tab. Các giá trị chỉ tồn tại trong DOM của trang đang mở nếu chưa gửi.
- Không có bước tổng hợp tự động tất cả câu trả lời để xem lại. Trong sản phẩm thực, nên cân nhắc một bản tóm tắt an toàn và chính xác trước thao tác quan trọng.
- Không có thông báo lỗi bền vững bằng văn bản cho từng trường ngoài lời báo gốc của trình duyệt. Máy chủ vẫn phải trả trang lỗi dễ hiểu khi dữ liệu không hợp lệ.
- Không đồng bộ URL/lịch sử theo bước. Nút Back của trình duyệt không nhất thiết trở về bước 1; người dùng có nút **Quay lại** riêng trong form.
- Không xử lý gửi trùng, trạng thái đang gửi, CSRF, quyền truy cập hay điều kiện nghiệp vụ của máy chủ.
- Chỉ gửi request tới `/yeu-cau-xem-phong` nếu website có endpoint thật; mở tệp HTML đơn lẻ không tạo ra chức năng lưu dữ liệu.

**Cần thử nghiệm trên trình duyệt và công nghệ hỗ trợ mục tiêu**: thông báo `role="status"` có thể được đọc cùng tiêu đề đã focus. Nếu trùng lặp gây khó chịu, điều chỉnh văn bản/thời điểm thông báo thay vì bỏ dấu hiệu focus.

## 10. Vì sao không dùng `disabled` để ẩn các bước?

Nhiều ví dụ wizard vô hiệu hóa mọi điều khiển ở bước chưa được mở:

```html
<fieldset disabled>
  <legend>Thông tin bước trước</legend>
  <label for="ten-cu">Họ tên</label>
  <input id="ten-cu" name="ho_ten" value="Nguyễn An">
</fieldset>
```

Các điều khiển bị `disabled` **thông thường không được gửi trong form data** và không tham gia constraint validation. Nếu người dùng hoàn thành bước 1, chuyển bước 2 rồi chương trình vẫn để bước 1 `disabled` khi gửi, giá trị `ho_ten` có thể bị thiếu khỏi request.

Phân biệt:

| Cơ chế | Ẩn hình ảnh? | Có thể nhận focus? | Tham gia gửi/validation? |
| --- | --- | --- | --- |
| `hidden` trên container | Có, theo cơ chế HTML/CSS | Các phần tử con thông thường không thể focus khi ẩn | Không tự loại input khỏi form data; một số trường vẫn là ứng viên constraint validation |
| CSS `display: none` | Có | Không thể focus trong vùng đã ẩn | Không tự loại các điều khiển được phép gửi |
| `disabled` trên điều khiển/fieldset | Không nhất thiết; thường làm mờ | Điều khiển bị vô hiệu hóa không thao tác thông thường | Thường không được gửi và không tham gia constraint validation |
| `readonly` trên loại input hỗ trợ | Không | Có thể nhận focus tùy loại | Có thể được gửi; không phải cơ chế ngăn sửa request |

Không có thuộc tính nào trong bảng tự bảo đảm một wizard đầy đủ. Muốn dùng `disabled` để điều phối, lập trình viên phải có quy tắc bật lại đúng lúc, xác minh dữ liệu đầy đủ và kiểm thử hành vi khi gửi. Với ví dụ trước, giữ điều khiển **enabled** và tự điều phối kiểm tra trong chế độ JS là cách dễ giải thích hơn.

### Tại sao không dùng `form.submit()` bừa bãi?

Phương thức JavaScript `form.submit()` có thể gửi form mà **không thực hiện cùng chuỗi sự kiện và constraint validation** như thao tác gửi thông thường. Nếu cần kích hoạt việc gửi như người dùng nhấn nút, hãy cân nhắc `requestSubmit()` trong môi trường hỗ trợ và hiểu rõ các bước validation đang được áp dụng.

Trong ví dụ, chúng ta để **nút submit thật** hoạt động và kiểm tra trong listener `submit`, nên không cần gọi `form.submit()`.

## 11. Kiểm tra theo bước: đừng nhầm với kiểm tra cuối

Một lỗi thường gặp là chỉ kiểm tra các trường đang nhìn thấy rồi coi yêu cầu cuối cùng hợp lệ. Nhưng dữ liệu ở bước trước có thể thay đổi trong lúc người dùng quay lại, hoặc bị sửa ở request.

Hai lớp kiểm tra cần có:

1. **Kiểm tra tức thời ở trình duyệt:** khi nhấn Tiếp tục, kiểm tra trường của bước hiện tại; khi gửi, kiểm tra toàn bộ các bước. Mục tiêu là phản hồi sớm và tránh người dùng đi quá xa mới phát hiện lỗi dễ đoán.
2. **Kiểm tra có thẩm quyền ở máy chủ:** kiểm tra lại toàn bộ request, đối chiếu trạng thái nghiệp vụ và quyền, rồi mới lưu. Người gửi có thể tự tạo request mà không đi qua từng bước giao diện.

| Dữ liệu | Kiểm tra giao diện | Kiểm tra máy chủ |
| --- | --- | --- |
| Họ tên | `required`, giới hạn độ dài | Kiểu chuỗi, giá trị có nghĩa, độ dài, xử lý an toàn khi hiển thị |
| Email | `type="email"`, `required` | Cú pháp theo chính sách hệ thống, giới hạn, xác minh khi cần |
| Khu vực | `select` từ tập lựa chọn | Giá trị thuộc danh sách thực sự được phép |
| Số người | `type="number" min="1" max="5" step="1"` | Số nguyên trong đoạn 1–5; quy tắc sức chứa |
| Ngày xem | `type="date"` | Ngày lịch có thật, nằm trong khoảng cho phép, theo múi giờ nghiệp vụ |
| Xác nhận | Checkbox `required` | Kiểm tra giá trị, ý nghĩa nghiệp vụ, không coi checkbox là bằng chứng quyền |
| Quyền đặt lịch | Không thể quyết định chỉ bằng HTML | Danh tính/phiên, quyền trên phòng và trạng thái lịch hiện hành |

**Quan trọng:** nếu một bước có câu trả lời được sử dụng để quyết định nội dung bước sau, thay đổi bước trước có thể làm những câu trả lời bước sau không còn hợp lệ. Cần xóa/cập nhật có chủ đích những giá trị phụ thuộc và báo rõ cho người dùng; không âm thầm dùng dữ liệu lỗi thời.

### Ngày còn trống có thể thay đổi

Ví dụ người dùng chọn buổi sáng lúc 09:00, nhưng lúc 09:02 người khác đặt chỗ cuối. Dù form đã đi qua bước chọn giờ, máy chủ phải kiểm tra lại khi xác nhận. Nếu không còn chỗ, trả thông báo “Khung giờ đã hết, vui lòng chọn lại” và đưa người dùng tới bước liên quan với dữ liệu khác được giữ lại an toàn.

Kiểm tra trước đó chỉ giúp trải nghiệm, không khóa dữ liệu ở máy chủ nếu ứng dụng chưa thiết kế cơ chế giữ chỗ thật.

## 12. Thông báo lỗi, tóm tắt lỗi và vị trí focus

Khi người dùng nhấn “Tiếp tục” ở bước 2 mà chưa chọn khu vực, **không chuyển sang bước 3**. Cần cho biết lỗi nằm ở trường nào và cách sửa.

### Lỗi cạnh trường

```html
<fieldset>
  <legend>Nhu cầu xem phòng</legend>

  <label for="khu-vuc-loi">Khu vực (bắt buộc)</label>
  <select
    id="khu-vuc-loi"
    name="khu_vuc"
    aria-invalid="true"
    aria-describedby="loi-khu-vuc"
    required
  >
    <option value="">Chọn khu vực</option>
    <option value="quan-3">Quận 3</option>
    <option value="quan-7">Quận 7</option>
  </select>
  <p id="loi-khu-vuc">
    Bạn chưa chọn khu vực. Vui lòng chọn một khu vực trước khi tiếp tục.
  </p>
</fieldset>
```

`aria-invalid="true"` chỉ rõ điều khiển đang có lỗi; `aria-describedby` liên kết thông báo văn bản với trường. Khi lỗi được sửa, ứng dụng phải cập nhật hoặc bỏ `aria-invalid` phù hợp.

Không chỉ dùng viền đỏ, biểu tượng hoặc một câu chung “Có lỗi”. Những tín hiệu đó có thể không đủ với người nhìn kém, người dùng công nghệ hỗ trợ hoặc người không thấy màu.

### Tóm tắt lỗi khi có nhiều trường sai

```html
<section aria-labelledby="tom-tat-loi" tabindex="-1">
  <h2 id="tom-tat-loi">Cần sửa 2 thông tin trước khi tiếp tục</h2>
  <ul>
    <li><a href="#email-loi">Email chưa đúng định dạng.</a></li>
    <li><a href="#so-nguoi-loi">Số người phải từ 1 đến 5.</a></li>
  </ul>
</section>
```

Nếu chuyển đến màn hình hiển thị nhiều lỗi, có thể focus **tiêu đề tóm tắt lỗi** để người dùng hiểu tổng quan, rồi cho họ kích hoạt liên kết đến từng trường. Nếu chỉ một trường sai, focus trường đó có thể là đường ngắn hơn. Lựa chọn phụ thuộc mức độ phức tạp và phải thử bằng bàn phím/trình đọc màn hình.

**Không focus tóm tắt lỗi rồi ngay lập tức tự focus sang trường đầu tiên** trong cùng một nhịp xử lý; người dùng có thể chưa nghe được tóm tắt. Chọn một chiến lược rõ ràng.

### Lỗi từ máy chủ khi quay về một bước cũ

Máy chủ có thể trả lỗi cho trường ở bước 1 ngay cả khi người dùng đã tới bước 3. Khi đó giao diện cần:

1. Hiển thị lại bước chứa trường lỗi hoặc điều hướng về URL tương ứng.
2. Cập nhật “Bước hiện tại” và tiến độ.
3. Trình bày tóm tắt và lỗi của trường.
4. Đưa focus đến vị trí sửa lỗi có ý nghĩa.
5. Giữ các giá trị hợp lệ ở bước khác nếu chính sách bảo mật cho phép.

**Không giữ người dùng ở bước 3 với một thông báo “Bước 1 có lỗi” nhưng không có cách rõ để quay lại sửa.**

## 13. Quay lại, xem lại và giữ dữ liệu đã nhập

Người dùng có thể phát hiện sai email khi đã tới bước cuối. Bút thử của UX không phải chỉ là một nút Back nhìn thấy được, mà là **khả năng quay lại mà không mất những trường đã nhập đúng**.

### Quay lại trong cùng một trang

Với wizard tăng cường bằng JS, chuyển từ bước 3 sang bước 2 nên **ẩn/hiện** các nhóm mà không tạo lại `input` từ đầu. Giá trị đã nhập còn trong DOM nếu script không chủ động xóa. Ví dụ trên thực hiện điều này bằng thuộc tính `hidden` của các `section` có sẵn.

Nếu muốn hiển thị một bước xem lại, các thông tin cần được dựng từ giá trị hiện tại:

```text
Bước 3 trên 3 — Xem lại

Họ tên: Nguyễn An
Email: an@example.org
Khu vực: Quận 3
Số người: 2
Ngày xem: 20/12/2026

[Sửa liên hệ]  [Sửa nhu cầu]  [Gửi yêu cầu]
```

Đây là **dữ liệu giả định**. Đừng dùng một bản tóm tắt cố định không cập nhật sau khi người dùng sửa giá trị. Nếu có nút “Sửa nhu cầu”, nó cần dẫn tới bước thực sự sửa được và quản lý focus.

### Tải lại trang hoặc mất mạng

Biểu mẫu một trang không tự lưu nháp chỉ vì người dùng đã tới bước 3. Nếu họ tải lại, trình duyệt có thể khôi phục một số giá trị theo hành vi riêng, nhưng không nên xem đó là cơ chế lưu đáng tin.

Một ứng dụng cần lưu nháp phải quyết định:

- Lưu ở máy chủ sau bước nào, có yêu cầu đăng nhập không?
- Khi nào báo “Đã lưu”, khi nào báo “Không thể lưu”?
- Có cơ chế tiếp tục khi mở lại sau thời gian dài hoặc đổi thiết bị không?
- Thời hạn nháp và quyền truy cập là gì?
- Có dữ liệu nhạy cảm nào không được lưu lâu hoặc đưa vào bộ nhớ trình duyệt không?
- Nếu một bước thay đổi những điều kiện của bước sau, dữ liệu cũ cần xử lý thế nào?

Không nên tự đưa mật khẩu, mã OTP, thông tin tài chính hoặc thông tin cá nhân nhạy cảm vào `localStorage` như giải pháp mặc định. Chọn cơ chế lưu theo chính sách bảo mật và yêu cầu thực tế.

### Phần cuối không có nghĩa đã gửi

Thông báo “Bước 3/3” là vị trí đang xem. Chỉ khi request được xử lý thành công, giao diện mới hiển thị **trang xác nhận** hoặc thông báo thành công dựa trên phản hồi máy chủ. Nếu lỗi mạng khiến phản hồi không đến, người dùng có thể không biết yêu cầu đã được xử lý hay chưa; cần phương án tra cứu trạng thái hoặc chống gửi trùng phù hợp.

## 14. Bảo mật và xác thực cho biểu mẫu nhiều bước

Việc chia thành nhiều màn hình không làm request đáng tin cậy hơn. **Mọi dữ liệu do trình duyệt gửi đều có thể bị sửa**, kể cả:

- Giá trị của trường `hidden`.
- Số thứ tự bước.
- Mã phòng hoặc mã bản nháp.
- Ngày hẹn và khung giờ đã chọn.
- Giá được trình bày trong UI.
- Trạng thái “đã xác nhận” do JavaScript gửi.

Máy chủ phải:

1. Kiểm tra kiểu, giới hạn, danh sách giá trị và các mối quan hệ giữa trường.
2. Kiểm tra quyền truy cập trên đối tượng liên quan.
3. Kiểm tra trạng thái hiện hành, ví dụ phòng và lịch còn được đặt.
4. Sử dụng cơ chế chống CSRF phù hợp nếu thao tác dựa trên phiên trình duyệt/cookie.
5. Mã hóa/escape đúng ngữ cảnh khi phản chiếu dữ liệu vào HTML, tránh XSS.
6. Dùng truy vấn tham số hóa khi truy cập cơ sở dữ liệu.
7. Giới hạn kích thước và tần suất request nếu cần.
8. Ngăn xử lý lặp theo quy tắc nghiệp vụ, không chỉ vô hiệu hóa nút Gửi ở client.

### Không dùng “đã đến bước cuối” làm bằng chứng quyền

Một client có thể gửi trực tiếp:

```text
POST /dang-ky/xac-nhan
phong_id=P999&buoc=3&da_kiem_tra=co
```

Điều đó không chứng minh đã đi qua các bước hợp lệ hoặc có quyền với phòng P999. Nếu máy chủ cần dữ liệu của các bước trước, hãy lấy từ bản nháp/quá trình đã kiểm tra mà người dùng được phép truy cập, hoặc kiểm tra toàn bộ request ở bước cuối. **Không tin một tham số `buoc=3` do client tự khai**.

### POST/Redirect/GET và gửi trùng

Sau khi POST thành công, máy chủ có thể trả `303 See Other` tới trang xác nhận để việc tải lại trang xác nhận không mặc nhiên lặp lại POST. Nhưng điều này **không** ngăn hai POST đồng thời hoặc hai lần bấm Gửi trên mạng chậm. Khi nghiệp vụ yêu cầu, sử dụng idempotency key, giao dịch/ràng buộc dữ liệu hoặc cách chống trùng tương đương.

Đừng báo “Đã hoàn tất” chỉ vì JS chuyển thanh tiến độ thành 3/3; trạng thái thành công phải dựa trên quyết định của máy chủ.

## 15. Tối ưu trải nghiệm khi mạng hoặc tài nguyên gặp lỗi

Một form nhiều bước có thể cần tải dữ liệu khu vực, khung giờ hoặc cấu hình câu hỏi từ máy chủ. Khả năng dùng được khi mạng chậm phụ thuộc **nội dung ban đầu và phương án dự phòng**.

| Tình huống | Cách thiết kế phù hợp |
| --- | --- |
| JavaScript không tải | Cung cấp form HTML đầy đủ hoặc các trang bước do máy chủ điều hướng. |
| CSS không tải | Tiêu đề, `fieldset`/`legend`, nhãn và nút còn đọc được theo thứ tự DOM. |
| Danh sách khu vực tải chậm | Có trạng thái “Đang tải khu vực” và cách báo lỗi; không trình bày danh sách rỗng như không có khu vực nào. |
| API kiểm tra lịch thất bại | Không tuyên bố đã giữ chỗ; báo chưa kiểm tra được và cho thử lại. |
| Tệp ảnh minh họa lỗi | Nội dung câu hỏi và cách đi tiếp không chỉ nằm trong ảnh. |
| Người dùng nhấn Gửi hai lần | UI có thể hạn chế bấm lặp nhưng backend phải xử lý chống trùng khi cần. |
| Mất mạng sau khi gửi | Có cách kiểm tra kết quả trước khi yêu cầu người dùng gửi lại. |
| Ngắt phiên hoặc bản nháp hết hạn | Thông báo rõ và cung cấp đường bắt đầu/khôi phục phù hợp; không làm lộ nháp của người khác. |

**Progressive enhancement** không có nghĩa mọi hình thức lưu nháp hoặc xác minh tức thời đều phải hoạt động hoàn toàn không có mạng. Nó có nghĩa **nội dung, nhãn, luồng gửi cơ bản và phương án xử lý lỗi** không được biến mất chỉ vì một tệp script hoặc tài nguyên phụ gặp sự cố.

## 16. Những lỗi thường gặp

| Lỗi | Vì sao gây khó khăn? | Cách sửa |
| --- | --- | --- |
| Chia đều mỗi bước hai ô mà không xét mục đích | Người dùng không hiểu logic các bước. | Chia theo nhóm câu hỏi và quyết định nghiệp vụ. |
| Chỉ dùng ba chấm tròn có màu để thể hiện tiến độ | Không rõ với người không thấy màu hoặc dùng trình đọc màn hình. | Dùng văn bản “Bước x trên y” và `aria-current="step"`. |
| Ghi “Đã lưu” khi chỉ ẩn bước trước | Chưa có xác nhận lưu thật. | Dùng “Tiếp tục”; chỉ nói đã lưu khi backend xác nhận. |
| Chỉ hiện bước 1 ngay trong HTML và ẩn các bước còn lại bằng `hidden` | Nếu JS lỗi, các bước khác không thể tiếp cận. | HTML dự phòng hiển thị đầy đủ hoặc triển khai từng trang phía máy chủ. |
| Để `required` trên các trường bị ẩn rồi submit bằng native validation | Trình duyệt có thể không focus được trường sai. | Kiểm tra theo bước, mở bước lỗi trước `reportValidity()`; hoặc thiết kế cấu trúc form khác phù hợp. |
| Dùng `disabled` để ẩn các bước nhưng quên bật lại | Giá trị ở các bước bị vô hiệu hóa có thể không được gửi. | Quản lý trạng thái tường minh và kiểm tra payload cuối. |
| Chuyển bước nhưng không cập nhật `aria-current` | Người dùng công nghệ hỗ trợ không biết bước hiện tại. | Cập nhật đúng một mục hiện tại. |
| Ẩn nút có focus mà không chuyển focus | Bàn phím có thể mất điểm điều hướng dễ hiểu. | Focus tiêu đề bước mới sau khi hiển thị. |
| Tự động focus lại mỗi lần nhập một ký tự | Gây gián đoạn và mất vị trí. | Chỉ chuyển focus khi có điều hướng bước/lỗi được xử lý. |
| Gọi `form.submit()` để bỏ qua bước kiểm tra lỗi | Có thể bỏ qua validation và handler submit. | Dùng luồng gửi gốc và kiểm tra phù hợp. |
| Không có nút Quay lại hoặc làm mất dữ liệu trước đó | Người dùng phải điền lại và khó sửa. | Giữ dữ liệu, cho quay lại hoặc sửa ở trang xem lại. |
| Cho chọn bước cuối bằng `href="#"` nhưng không có đích | Gây cuộn trang hoặc đường điều hướng giả. | Dùng URL thật hoặc trình bày trạng thái không nhấp. |
| Chỉ kiểm tra dữ liệu đang nhìn thấy lúc gửi | Bước trước có thể đã sai hoặc bị sửa. | Kiểm tra mọi bước ở client và toàn bộ request ở server. |
| Để người dùng bấm lại khi mạng lỗi mà không có cơ chế chống trùng | Có thể tạo hai yêu cầu giống nhau. | Cung cấp trạng thái xác nhận và xử lý trùng phía máy chủ. |
| Không kiểm tra quyền với bản nháp của người khác | Rò rỉ hoặc sửa dữ liệu không được phép. | Xác minh danh tính, quyền và thời hạn bản nháp. |
| Đặt `role="alert"` trên toàn bộ form | Có thể gây đọc quá nhiều hoặc lặp. | Chọn vùng thông báo ngắn và quản lý focus. |

## 17. Bài thực hành: sửa một wizard có tiến độ và focus không rõ

Một nhóm phát triển đang làm form đăng ký xem phòng gồm **3 bước**:

- **Bước 1 — Liên hệ:** họ tên và email đều bắt buộc.
- **Bước 2 — Nhu cầu:** khu vực phải chọn trong `quan-3` hoặc `quan-7`, số người nguyên trong khoảng 1–5.
- **Bước 3 — Ghi chú:** ghi chú tùy chọn, sau đó gửi yêu cầu.

Mẫu ban đầu:

```html
<form action="/yeu-cau" method="post">
  <div id="mot">
    <input name="ho_ten" placeholder="Họ tên" required>
    <input name="email" placeholder="Email" required>
  </div>

  <div id="hai" style="display: none">
    <input name="khu_vuc" placeholder="Khu vực" required>
    <input name="so_nguoi" type="text" placeholder="Số người" required>
  </div>

  <div id="ba" style="display: none">
    <input name="ghi_chu" placeholder="Ghi chú">
  </div>

  <span id="tien-do">1 2 3</span>
  <div onclick="buocTiep()">Tiếp tục</div>
  <div onclick="buocTruoc()">Quay lại</div>
  <button type="submit">Gửi</button>
</form>
```

### Yêu cầu

1. Chỉ ra ít nhất **sáu vấn đề** về ngữ nghĩa, nhập liệu, tiến độ, focus hoặc phương án khi JavaScript bị tắt.
2. Chia trường thành ba `section` với tiêu đề `h2`, nhóm `fieldset` và `legend` khi phù hợp; gắn `label` cho từng trường.
3. Dùng `type="email"` cho email, `select` cho khu vực và `type="number" min="1" max="5" step="1"` cho số người.
4. Tạo văn bản tiến độ “Bước x trên 3” và danh sách `ol`, dùng `aria-current="step"` đúng mục.
5. Thay `div onclick` bằng `button type="button"` có tên rõ, và chỉ có `button type="submit"` ở bước cuối khi JS đang tăng cường.
6. Quản lý focus: chuyển tới tiêu đề bước mới sau khi hiện; khi lỗi, không chuyển bước mà cho người dùng sửa trường sai.
7. Giữ các giá trị khi Quay lại, và để form còn dùng được khi JavaScript tắt.
8. Giải thích vì sao máy chủ vẫn phải kiểm tra toàn bộ request và không được tin `aria-current` hoặc trạng thái “bước 3” từ client.

### Gợi ý lời giải

Áp dụng cấu trúc HTML:

```html
<h1>Đăng ký xem phòng</h1>
<div id="tien-do-bai-tap" hidden>
  <p id="trang-thai-bai-tap" role="status"></p>
  <ol aria-label="Các bước đăng ký">
    <li>Liên hệ</li>
    <li>Nhu cầu</li>
    <li>Ghi chú</li>
  </ol>
</div>

<form action="/yeu-cau" method="post">
  <section data-step aria-labelledby="tieu-de-lien-he">
    <h2 id="tieu-de-lien-he" tabindex="-1">Bước 1 — Liên hệ</h2>
    <fieldset>
      <legend>Thông tin người đăng ký</legend>
      <label for="ten-bai-tap">Họ tên</label>
      <input id="ten-bai-tap" name="ho_ten" required>
      <label for="email-bai-tap">Email</label>
      <input id="email-bai-tap" name="email" type="email" required>
    </fieldset>
  </section>

  <section data-step aria-labelledby="tieu-de-nhu-cau">
    <h2 id="tieu-de-nhu-cau" tabindex="-1">Bước 2 — Nhu cầu</h2>
    <fieldset>
      <legend>Yêu cầu xem phòng</legend>
      <label for="khu-vuc-bai-tap">Khu vực</label>
      <select id="khu-vuc-bai-tap" name="khu_vuc" required>
        <option value="">Chọn khu vực</option>
        <option value="quan-3">Quận 3</option>
        <option value="quan-7">Quận 7</option>
      </select>
      <label for="nguoi-bai-tap">Số người</label>
      <input id="nguoi-bai-tap" name="so_nguoi"
             type="number" min="1" max="5" step="1" required>
    </fieldset>
  </section>

  <section data-step aria-labelledby="tieu-de-ghi-chu">
    <h2 id="tieu-de-ghi-chu" tabindex="-1">Bước 3 — Ghi chú</h2>
    <label for="ghi-chu-bai-tap">Ghi chú (không bắt buộc)</label>
    <textarea id="ghi-chu-bai-tap"
              name="ghi_chu" rows="4"></textarea>
  </section>

  <button id="quay-lai-bai-tap" type="button" hidden>
    Quay lại
  </button>
  <button id="tiep-tuc-bai-tap" type="button" hidden>
    Tiếp tục
  </button>
  <button id="gui-bai-tap" type="submit">Gửi yêu cầu</button>
</form>
```

**Phần hành vi JavaScript:** dùng cùng nguyên tắc như ví dụ hoàn chỉnh ở mục 9: sau khi gắn sự kiện, hiển thị vùng tiến độ và chỉ mở bước 1; nút Tiếp tục kiểm tra bước hiện tại; nút Quay lại mở bước trước mà không xóa giá trị; khi mở bước phải cập nhật `aria-current="step"` và focus tiêu đề; nút Gửi chỉ hiện ở bước cuối. Để tránh lỗi `required` trong bước bị ẩn, không được chỉ ẩn nhóm rồi dựa hoàn toàn vào validation lúc submit: phải có chiến lược kiểm tra/mở bước lỗi như `validateStep()` và `showStep()` đã trình bày.

**Sáu vấn đề nổi bật của mẫu ban đầu:** thiếu `label`, email là `text`, số người là `text` không giới hạn, khu vực nhập tự do dù có tập chọn, chỉ có chuỗi “1 2 3” không biết bước hiện tại, nút thao tác là `div` không có ngữ nghĩa bàn phím, các bước bị ẩn ngay trong HTML nên JS lỗi không mở được, thiếu quản lý focus, thiếu xử lý validation của trường bị ẩn và nút Gửi có mặt dù chưa tới bước cuối. Nhiều vấn đề có thể xuất hiện đồng thời.

### Cách kiểm chứng lời giải

1. Tạo HTML hợp lệ với `<!doctype html>`, `html lang="vi"` và `meta name="viewport" content="width=device-width, initial-scale=1"`.
2. Tắt JavaScript: cả ba nhóm phải hiện để người dùng có thể điền và gửi bằng nút Gửi tới endpoint hợp lệ.
3. Bật JavaScript: chỉ bước hiện tại xuất hiện, nút Tiếp tục/Quay lại hoạt động bằng chuột và bàn phím.
4. Nhấn Tiếp tục khi email rỗng hoặc sai: phải ở lại bước 1, thông báo rõ và focus trường lỗi phù hợp.
5. Đi tới bước 2, nhập số người `0` hoặc `6`: không cho qua bước 3; khi sửa thành `2` thì cho tiếp tục.
6. Quay lại bước 1: họ tên và email đã nhập vẫn còn; quay lại bước 2 không tự xóa nhu cầu.
7. Mỗi lần chuyển, kiểm tra trong DevTools **một** `li` có `aria-current="step"`, văn bản bước hiện tại chính xác và focus nằm ở tiêu đề/trường hợp lý.
8. Tới bước cuối rồi gửi: kiểm tra request có đủ `name`/giá trị của **mọi bước**, không chỉ trường đang nhìn thấy.
9. Trong môi trường kiểm thử backend được phép, thử gửi request trực tiếp có khu vực lạ hoặc số người ngoài phạm vi; máy chủ phải từ chối cho dù giao diện đã kiểm tra trước.
10. Giả lập mạng chậm hoặc lỗi POST: không tuyên bố thành công khi chưa có xác nhận; hiển thị cách sửa hoặc kiểm tra trạng thái nếu ứng dụng hỗ trợ.

## Ghi nhớ

- Một wizard tốt luôn cho biết **bước hiện tại, mục tiêu của bước và cách đi tiếp/quay lại**. Chia nhóm theo ý nghĩa nội dung, không chỉ theo số ô.
- Dùng `section`/`h2`, `fieldset`/`legend` và `label` để người dùng hiểu câu hỏi; dùng `ol`, “Bước x trên y” và `aria-current="step"` để thể hiện tiến độ.
- Khi chuyển bước bằng JavaScript, **hiện bước trước khi focus tiêu đề**, và khi lỗi thì focus trường/tóm tắt lỗi thích hợp. Không ẩn trường bắt buộc rồi mặc nhiên mong native validation tự tìm được vị trí.
- Đừng nhầm `hidden` với `disabled`: các điều khiển bị disabled thường **không được gửi**; các điều khiển bị ẩn bằng CSS/HTML vẫn có thể ảnh hưởng validation.
- Thiết kế **HTML-first** hoặc điều hướng từng trang qua máy chủ giúp người dùng còn đường làm tác vụ khi script không tải. Tiến độ trên client không phải bằng chứng đã lưu.
- Máy chủ phải kiểm tra lại tất cả dữ liệu, quyền và trạng thái nghiệp vụ; chống gửi trùng và xử lý lỗi mạng phù hợp để biểu mẫu nhiều bước thực sự tin cậy.
