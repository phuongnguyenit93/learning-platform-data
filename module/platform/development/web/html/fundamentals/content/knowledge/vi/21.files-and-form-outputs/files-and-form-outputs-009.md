# output cho kết quả tính toán và quan hệ với các trường đầu vào

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích phần tử `<output>` biểu diễn **kết quả tính toán hoặc kết quả của một hành động người dùng**, không phải một ô nhập thông thường.
- Dùng thuộc tính `for` của `output` để khai báo các điều khiển đầu vào đã góp phần tạo ra kết quả; phân biệt nó với `for` trên `label`.
- Hiểu vai trò của `id`, `name` và `form` trên `output`; biết rằng `for` **không tự chạy phép tính** và giá trị `output` **không tự trở thành dữ liệu gửi biểu mẫu**.
- Cập nhật kết quả từ các trường `input`, `select` bằng JavaScript, kiểm tra trường hợp rỗng, không hợp lệ và dữ liệu ngoài phạm vi.
- Chọn đúng giữa `output`, `input readonly`, `progress`, `meter` và một đoạn văn thông thường theo ý nghĩa dữ liệu.
- Cung cấp nhãn, hướng dẫn, trạng thái và phương án đọc được khi JavaScript hoặc kết nối mạng gặp lỗi.
- Giải thích vì sao một tổng tiền hiển thị trên trình duyệt chỉ là **ước tính**; máy chủ phải tính và kiểm tra lại trước khi ghi nhận hoặc thanh toán.
- Tự kiểm thử mối liên hệ đầu vào–đầu ra, reset biểu mẫu, focus, công nghệ hỗ trợ và các tình huống lỗi.

## 1. Bài toán: kết quả được tính từ những gì?

Một trang tìm phòng có thể giúp người dùng ước tính tổng ngân sách thuê theo số tháng dự kiến:

```text
Ngân sách dự kiến mỗi tháng: 5.000.000 đồng
Số tháng dự kiến:            3

                 5.000.000 × 3
                        │
                        ▼
Tổng ngân sách dự kiến: 15.000.000 đồng
```

Hai ô **ngân sách mỗi tháng** và **số tháng** là dữ liệu người dùng nhập. Dòng **tổng ngân sách dự kiến** là một kết quả được tính từ các ô đó. Nó không phải một câu hỏi yêu cầu người dùng tự nhập thêm.

HTML có phần tử chuyên biệt để trình bày loại kết quả này: `<output>`.

```html
<form>
  <label for="ngan-sach">Ngân sách mỗi tháng (đồng)</label>
  <input id="ngan-sach" name="ngan_sach"
         type="number" min="0" step="100000" value="5000000">

  <label for="so-thang">Số tháng dự kiến</label>
  <input id="so-thang" name="so_thang"
         type="number" min="1" max="12" step="1" value="3">

  <p>
    <label for="tong-du-kien">Tổng ngân sách dự kiến:</label>
    <output id="tong-du-kien" for="ngan-sach so-thang">
      15.000.000 đồng
    </output>
  </p>
</form>
```

Đây là một **mẫu cấu trúc**. Kết quả ở trong `output` hiện đang là văn bản có sẵn; chỉ thêm `for="ngan-sach so-thang"` **không khiến trình duyệt tự nhân hai số**. Để kết quả thay đổi khi người dùng sửa đầu vào, ứng dụng cần JavaScript hoặc phải gửi dữ liệu tới máy chủ để tính và trả lại.

**Mấu chốt:** chọn `output` vì **ý nghĩa của nội dung là kết quả**, không phải vì nó trông giống một ô văn bản đẹp hơn.

## 2. `output` có vai trò ngữ nghĩa gì?

Phần tử `output` đại diện cho kết quả của một phép tính do ứng dụng thực hiện hoặc kết quả phát sinh từ hành động của người dùng.

Ví dụ phù hợp:

- Tổng ngân sách được tính từ **đơn giá** và **số lượng/thời gian**.
- Diện tích được tính từ chiều dài và chiều rộng đã nhập.
- Số kết quả tìm phòng được tính sau khi người dùng thay bộ lọc.
- Số mục đã chọn được tính từ một nhóm lựa chọn.
- Kết quả chuyển đổi đơn vị, miễn là công thức và đơn vị rõ ràng.

Ví dụ không nên coi là kết quả tính toán:

- Ô yêu cầu người dùng nhập số điện thoại hoặc mật khẩu.
- Dòng thông báo lỗi dài của toàn biểu mẫu.
- Thanh biểu thị % hoàn thành tác vụ đang xử lý.
- Chỉ số đo một giá trị nằm trong khoảng chuẩn, ví dụ mức tín hiệu hoặc dung lượng sử dụng.

`output` là một phần tử có thể chứa nội dung văn bản và các phần tử nội tuyến phù hợp:

```html
<p>
  <label for="dien-tich">Diện tích dự kiến:</label>
  <output id="dien-tich" for="chieu-dai chieu-rong">
    Chưa tính
  </output>
</p>
```

Không cần đặt `type="number"` lên `output`: nó **không phải `input`**. Nó không có vai trò nhận người dùng gõ dữ liệu để thay đổi giá trị. Nếu cần cho phép người dùng sửa trực tiếp kết quả, hãy xem lại mô hình dữ liệu: có thể cần một ô `input` thật với nhãn rõ ràng.

### `output` khác đoạn `span` ra sao?

Một `span` chỉ là vùng nội tuyến chung, không tự diễn đạt kết quả phép tính.

```html
<!-- Vẫn hiển thị được, nhưng không nêu rõ vai trò kết quả -->
<span id="tong-1">15.000.000 đồng</span>

<!-- Phần tử chuyên biệt dành cho kết quả -->
<output id="tong-2" for="ngan-sach so-thang">
  15.000.000 đồng
</output>
```

Cả hai có thể được cập nhật bằng JavaScript. `output` cung cấp **ý nghĩa ngữ nghĩa** cho kết quả và khả năng kết hợp với biểu mẫu. Tuy vậy, ý nghĩa ngữ nghĩa không tự bảo đảm trình đọc màn hình công bố mọi thay đổi đúng như mong đợi; vẫn cần kiểm tra trên môi trường mục tiêu.

## 3. Các thuộc tính quan trọng của `output`

| Thuộc tính | Ý nghĩa | Điểm dễ nhầm |
| --- | --- | --- |
| `id` | Xác định chính phần tử kết quả, để CSS, JS hoặc `label` tham chiếu. | ID của kết quả khác ID của đầu vào. |
| `for` | Danh sách ID của các điều khiển tham gia tạo ra kết quả, cách nhau bởi **khoảng trắng**. | Không phải tên `name`; không làm phép tính tự động. |
| `form` | ID của `form` được liên kết với `output`, hữu ích khi `output` nằm ngoài form. | Không phải URL gửi dữ liệu; không khiến kết quả tự được gửi đi. |
| `name` | Đặt tên cho `output` khi tham chiếu trong tập phần tử biểu mẫu/API liên quan. | Không nên dựa vào `name` để coi kết quả là trường được gửi. |
| Thuộc tính toàn cục | Ví dụ `class`, `aria-describedby` hoặc `hidden` theo nhu cầu. | Không lạm dụng ARIA để bù cho việc thiếu nhãn/văn bản. |

### `for` là danh sách ID, không phải chuỗi phép tính

```html
<label for="chieu-dai">Chiều dài (m)</label>
<input id="chieu-dai" name="chieu_dai"
       type="number" min="0" step="0.1">

<label for="chieu-rong">Chiều rộng (m)</label>
<input id="chieu-rong" name="chieu_rong"
       type="number" min="0" step="0.1">

<label for="dien-tich-phong">Diện tích (m²)</label>
<output
  id="dien-tich-phong"
  for="chieu-dai chieu-rong"
>
  Chưa tính
</output>
```

Trong `for="chieu-dai chieu-rong"`:

1. `chieu-dai` và `chieu-rong` phải khớp **`id`** của hai điều khiển.
2. Các ID cách nhau bằng khoảng trắng, **không** phải dấu phẩy.
3. `for` diễn đạt quan hệ “đầu ra này dựa trên hai đầu vào kia”.
4. Trình duyệt **không** hiểu công thức diện tích là chiều dài nhân chiều rộng chỉ nhờ thuộc tính này.
5. Nếu ID bị đổi trong HTML mà `for` không đổi theo, quan hệ khai báo trở nên sai.

Sai:

```html
<!-- Sai ý nghĩa: name không phải ID và dấu phẩy không phân tách ID đúng -->
<output for="chieu_dai,chieu_rong">Chưa tính</output>

<!-- Sai mục đích: for không chứa biểu thức JavaScript -->
<output for="chieu-dai * chieu-rong">Chưa tính</output>
```

Đúng:

```html
<output for="chieu-dai chieu-rong">Chưa tính</output>
```

`for` không tự kiểm tra các đầu vào có hợp lệ hay không. Nếu `chieu-dai` rỗng, ứng dụng phải tự xác định cách hiển thị kết quả, thay vì biến chuỗi rỗng thành số 0 rồi đưa ra diện tích gây hiểu lầm.

### Phân biệt `label for` với `output for`

Cả hai dùng tên thuộc tính `for` nhưng **quan hệ khác nhau**:

```html
<label for="ket-qua">Tổng ngân sách dự kiến</label>
<output id="ket-qua" for="so-thang ngan-sach">
  Chưa tính
</output>
```

- `label for="ket-qua"`: gắn nhãn **“Tổng ngân sách dự kiến”** với phần tử `output` có `id="ket-qua"`.
- `output for="so-thang ngan-sach"`: chỉ ra kết quả được tính từ các điều khiển có hai ID đó.

`output` là một phần tử **có thể được gắn nhãn**; dùng `label` giúp người dùng biết con số đang đại diện cho điều gì. Ngoài ra, đặt tên dưới dạng văn bản ngay trước `output` cũng có thể giúp người nhìn hiểu ngữ cảnh.

**Không viết `<label for="so-thang ngan-sach">` để đặt nhãn cho một kết quả.** `label for` chỉ tham chiếu một ID của điều khiển được gắn nhãn, không phải danh sách các nguồn tính toán.

## 4. `form` và `name`: liên kết biểu mẫu không đồng nghĩa gửi giá trị

Phần tử `output` là phần tử **liên kết với biểu mẫu** (*form-associated*). Nếu nằm trong `form`, nó thường thuộc về form chứa nó. Trong trường hợp cần đặt kết quả ở ngoài cấu trúc form vì bố cục, có thể tham chiếu rõ bằng thuộc tính `form`:

```html
<form id="form-du-toan" action="/du-toan" method="get">
  <label for="so-thang-ngoai">Số tháng</label>
  <input id="so-thang-ngoai" name="so_thang"
         type="number" min="1" max="12" value="3">

  <button type="submit">Xem dự toán</button>
</form>

<section aria-labelledby="tieu-de-ket-qua">
  <h2 id="tieu-de-ket-qua">Kết quả dự kiến</h2>
  <output
    id="ket-qua-ngoai"
    form="form-du-toan"
    for="so-thang-ngoai"
    name="tong_tinh_toan"
  >
    Chưa tính
  </output>
</section>
```

Trong ví dụ:

- `form="form-du-toan"` tham chiếu tới **ID form**; không phải thuộc tính `action`.
- `for="so-thang-ngoai"` tham chiếu **ID điều khiển đã tạo ra kết quả**.
- `name="tong_tinh_toan"` có thể dùng trong các API liên quan đến tập phần tử của form, nhưng **không biến kết quả thành một trường đầu vào được gửi như `input`**.
- Khi bấm Xem dự toán, trình duyệt gửi `so_thang` vì `input` có `name="so_thang"`; ứng dụng/máy chủ phải quyết định cách tính.

### Kiểm tra dữ liệu thực sự được gửi

Đoạn JavaScript có thể chạy trong DevTools trên form có ID tương ứng:

```js
const form = document.getElementById('form-du-toan');
const duLieu = new FormData(form);

console.log([...duLieu.entries()]);
// Ví dụ thông thường: [["so_thang", "3"]]
// Không có cặp ["tong_tinh_toan", ...] chỉ vì output có name.
```

**`output` không phải một điều khiển gửi giá trị.** Nó có thể có `name` và có quan hệ với form, nhưng kết quả hiển thị không tự động đi vào payload khi submit.

Nếu máy chủ cần lưu hoặc quyết định dựa trên kết quả, **ưu tiên gửi các đầu vào và tính lại trên máy chủ**. Việc thêm một `input type="hidden"` chứa “tổng tiền đã tính” không làm giá trị đó đáng tin; người gửi có thể sửa giá trị hidden hoặc gửi request khác hoàn toàn.

## 5. Trình duyệt có tự tính toán khi thấy `output` không?

**Không.** HTML khai báo *loại nội dung* và *mối quan hệ đầu vào*, không khai báo một công thức tính bằng thuộc tính `for`. Để có kết quả sống (*live result*), cần một bước xử lý.

Luồng điển hình:

```text
Người dùng sửa số tháng / ngân sách
                │
                ▼
Trình duyệt cập nhật giá trị của input
                │
                ▼
JavaScript nhận sự kiện input hoặc change
                │
                ▼
Đọc giá trị hiện tại + kiểm tra điều kiện
                │
                ▼
Tính kết quả theo quy tắc của ứng dụng
                │
                ▼
Cập nhật output.value / output.textContent
                │
                ▼
Người dùng thấy kết quả mới

Gửi form (nếu có) ──► Máy chủ kiểm tra và tính lại
```

Có hai cách phổ biến:

- **Tính trên client:** hiển thị kết quả tức thì bằng JavaScript, phù hợp bài toán dự toán đơn giản.
- **Tính trên server:** gửi những đầu vào cần thiết, máy chủ kiểm tra và trả lại kết quả chính thức. Cách này có thể hoạt động với HTML form ngay cả khi JavaScript tắt.

Trong sản phẩm, hai cách có thể kết hợp: client cho **ước tính tức thì** còn server xác định **giá trị áp dụng cuối cùng**.

## 6. Ví dụ đầu tiên: tính diện tích từ hai ô số

Đây là phiên bản ngắn tập trung vào `for` và việc cập nhật `output`.

```html
<form id="form-dien-tich">
  <label for="dai">Chiều dài (m)</label>
  <input id="dai" name="dai"
         type="number" min="0" step="0.1"
         value="5" required>

  <label for="rong">Chiều rộng (m)</label>
  <input id="rong" name="rong"
         type="number" min="0" step="0.1"
         value="4" required>

  <p>
    <label for="dien-tich">Diện tích:</label>
    <output id="dien-tich" for="dai rong">Chưa tính</output>
  </p>
</form>

<script>
  const dai = document.getElementById('dai');
  const rong = document.getElementById('rong');
  const ketQua = document.getElementById('dien-tich');

  function tinhDienTich() {
    if (!dai.checkValidity() || !rong.checkValidity()) {
      ketQua.value = 'Nhập chiều dài và chiều rộng hợp lệ';
      return;
    }

    const d = dai.valueAsNumber;
    const r = rong.valueAsNumber;

    if (!Number.isFinite(d) || !Number.isFinite(r)) {
      ketQua.value = 'Chưa tính được';
      return;
    }

    const dienTich = d * r;
    ketQua.value = dienTich.toLocaleString('vi-VN') + ' m²';
  }

  dai.addEventListener('input', tinhDienTich);
  rong.addEventListener('input', tinhDienTich);
  tinhDienTich();
</script>
```

Trong ví dụ:

1. `for="dai rong"` khai báo hai nguồn đầu vào.
2. Sự kiện `input` khiến kết quả được tính lại khi người dùng chỉnh sửa giá trị bằng các thao tác được trình duyệt hỗ trợ.
3. `checkValidity()` kiểm tra ràng buộc client như `required`, `min` và `step`.
4. `valueAsNumber` đọc giá trị số từ `input type="number"`; khi giá trị không thể chuyển thành số, nó có thể là `NaN`. Không tự động coi một trường trống là số 0.
5. `Number.isFinite()` tránh dùng `NaN` hay giá trị vô hạn trong phép tính.
6. `ketQua.value` cập nhật văn bản hiện tại của `output` một cách phù hợp, không cần dựng HTML từ chuỗi người dùng.
7. `toLocaleString('vi-VN')` định dạng số dễ đọc theo ngữ cảnh ngôn ngữ; đơn vị `m²` vẫn được ghi rõ.

Đây là ví dụ phép đo hình chữ nhật. Không nên dùng diện tích được tính trên client làm chứng nhận diện tích pháp lý của một căn phòng; đó là con số dựa trên đầu vào và công thức đã nêu.

### Tại sao không chỉ viết `Number(dai.value)`?

`Number('')` trả về 0. Nếu người dùng xóa chiều dài để nhập giá trị mới, ứng dụng có thể ngay lập tức hiển thị diện tích 0 m² dù đầu vào đang **thiếu**. Dùng `required`, `checkValidity()`, `valueAsNumber` và kiểm tra `Number.isFinite()` giúp phân biệt “chưa có dữ liệu hợp lệ” với “giá trị 0 có ý nghĩa”.

### Không tự tin vào dữ liệu ngoài phạm vi

Nếu ứng dụng quy định chiều dài lớn nhất 100 m, hãy khai báo `max="100"` và **kiểm tra lại ở máy chủ khi dữ liệu cần lưu**. Một request được tự tạo có thể gửi `dai=999999` dù trình duyệt đang kiểm tra hợp lệ.

## 7. Ví dụ hoàn chỉnh: tính tổng ngân sách dự kiến thuê phòng

Mẫu sau minh họa một tính toán có ích trong module HTML dành cho trang thuê phòng:

- Người dùng nhập **ngân sách dự kiến mỗi tháng** bằng số nguyên đồng Việt Nam.
- Người dùng nhập **số tháng** từ 1 đến 12.
- Trang hiển thị **tổng ngân sách dự kiến = ngân sách/tháng × số tháng**.
- Không có dữ liệu về tiền cọc, phí điện/nước hoặc dịch vụ, vì vậy **không được gọi đây là “tổng tiền phải trả”**.
- Khi JavaScript không chạy, người dùng vẫn có thể gửi hai giá trị tới một endpoint tính dự toán do máy chủ cung cấp.

### Tài liệu HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Dự tính ngân sách thuê phòng | Ví dụ</title>
    <style>
      body {
        font: 1rem/1.5 system-ui, sans-serif;
        max-width: 42rem;
        margin: 0 auto;
        padding: 1rem;
      }

      .truong {
        margin-block: 1rem;
      }

      .truong label,
      .truong input {
        display: block;
      }

      input,
      button {
        font: inherit;
        max-width: 100%;
      }

      input {
        padding: 0.5rem;
      }

      .ket-qua {
        border: 1px solid #9ca9b2;
        padding: 1rem;
        margin-block: 1rem;
      }

      .ket-qua label,
      .ket-qua output {
        display: block;
      }

      .ket-qua output {
        font-weight: 700;
        font-size: 1.25rem;
        overflow-wrap: anywhere;
      }

      :focus-visible {
        outline: 3px solid #1e5e86;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Dự tính ngân sách thuê phòng</h1>
      <p>
        Nhập ngân sách dự kiến mỗi tháng và thời gian thuê.
        Kết quả là số tiền dự trù theo công thức đơn giản,
        chưa tính tiền cọc và các khoản phí phát sinh.
      </p>

      <form id="form-ngan-sach" action="/du-toan" method="get">
        <div class="truong">
          <label for="ngan-sach-thang">
            Ngân sách dự kiến mỗi tháng (đồng)
          </label>
          <input
            id="ngan-sach-thang"
            name="ngan_sach_thang"
            type="number"
            min="1000000"
            max="100000000"
            step="100000"
            value="5000000"
            required
          >
        </div>

        <div class="truong">
          <label for="so-thang-thue">
            Số tháng dự kiến thuê (1–12)
          </label>
          <input
            id="so-thang-thue"
            name="so_thang"
            type="number"
            min="1"
            max="12"
            step="1"
            value="3"
            required
          >
        </div>

        <div class="ket-qua">
          <label for="tong-ngan-sach">
            Tổng ngân sách dự kiến:
          </label>
          <output
            id="tong-ngan-sach"
            for="ngan-sach-thang so-thang-thue"
            aria-describedby="goi-y-ket-qua"
          >
            Chưa tính trực tiếp
          </output>
          <p id="goi-y-ket-qua">
            Tổng = ngân sách mỗi tháng × số tháng.
            Đây là ước tính, không phải báo giá thuê chính thức.
          </p>
        </div>

        <button type="submit">Xem dự toán từ máy chủ</button>
        <button type="reset">Khôi phục giá trị ban đầu</button>
      </form>

      <noscript>
        <p>
          JavaScript đang tắt: kết quả trên trang sẽ không
          tự thay đổi khi bạn nhập. Hãy dùng nút
          “Xem dự toán từ máy chủ” nếu website cung cấp
          trang xử lý tại /du-toan.
        </p>
      </noscript>
    </main>

    <script>
      const form = document.getElementById('form-ngan-sach');
      const budget = document.getElementById('ngan-sach-thang');
      const months = document.getElementById('so-thang-thue');
      const totalOutput = document.getElementById('tong-ngan-sach');

      const formatVnd = new Intl.NumberFormat('vi-VN', {
        style: 'currency',
        currency: 'VND',
        maximumFractionDigits: 0
      });

      function updateEstimate() {
        if (!budget.checkValidity() || !months.checkValidity()) {
          totalOutput.value = 'Vui lòng nhập hai giá trị hợp lệ';
          return;
        }

        const monthlyAmount = budget.valueAsNumber;
        const numberOfMonths = months.valueAsNumber;

        if (!Number.isSafeInteger(monthlyAmount) ||
            !Number.isSafeInteger(numberOfMonths) ||
            numberOfMonths < 1 || numberOfMonths > 12) {
          totalOutput.value = 'Chưa tính được';
          return;
        }

        const estimatedTotal = monthlyAmount * numberOfMonths;
        if (!Number.isSafeInteger(estimatedTotal)) {
          totalOutput.value = 'Kết quả vượt phạm vi tính an toàn';
          return;
        }

        totalOutput.value = formatVnd.format(estimatedTotal);
      }

      form.addEventListener('input', updateEstimate);
      form.addEventListener('change', updateEstimate);

      // Sự kiện reset được phát trước khi các điều khiển
      // được đưa về giá trị ban đầu. Tính lại ở lượt sau.
      form.addEventListener('reset', () => {
        window.setTimeout(updateEstimate, 0);
      });

      updateEstimate();
    </script>
  </body>
</html>
```

### Phân tích các quyết định

1. **Nhãn và ý nghĩa:** hai trường `input` là số có thể tính toán; `output` biểu diễn kết quả, với nhãn “Tổng ngân sách dự kiến”.
2. **Mối quan hệ:** `output for="ngan-sach-thang so-thang-thue"` tham chiếu đúng hai ID nguồn, không phải hai `name`.
3. **Kết quả không phải đầu vào:** không cần cho người dùng gõ “tổng ngân sách”; ứng dụng suy ra từ hai dữ liệu khác.
4. **Số và đơn vị:** `type="number"`, `min`, `max`, `step` mô tả phạm vi đầu vào. Kết quả có định dạng tiền đồng để đọc dễ hơn.
5. **Không đoán dữ liệu:** nếu người dùng xóa một ô trong lúc sửa, kết quả chuyển sang thông báo “Vui lòng nhập hai giá trị hợp lệ”, không tự ghi 0 đồng.
6. **Giới hạn an toàn:** ví dụ kiểm tra `Number.isSafeInteger()` để không hiển thị tổng vượt phạm vi số nguyên an toàn của JavaScript. Với tiền tệ có phần lẻ hoặc nghiệp vụ phức tạp, nên dùng kiểu số chính xác/phép toán phù hợp, không dùng số dấu phẩy động thiếu kiểm soát.
7. **Nút reset:** `type="reset"` khôi phục giá trị các điều khiển trong form. Mã đợi thao tác reset gốc hoàn tất rồi cập nhật kết quả theo dữ liệu mới, tránh giữ tổng cũ.
8. **Không phụ thuộc JS để gửi:** `action="/du-toan" method="get"` cùng nút `submit` cho phép gửi hai giá trị tới server. Đường dẫn đó chỉ hoạt động nếu website **thật sự có endpoint**.
9. **Thông tin khi không có JS:** kết quả mặc định là “Chưa tính trực tiếp”, không giả vờ là con số đã được tính theo giá trị người dùng mới nhập.
10. **Không nhầm ước tính với nghĩa vụ thanh toán:** công thức chỉ cho ngân sách dự trù; không bao gồm cọc, điện, nước, phí dịch vụ hay các ưu đãi.

### Request thực sự chứa gì?

Với các giá trị mặc định, thao tác GET có thể tạo URL:

```text
/du-toan?ngan_sach_thang=5000000&so_thang=3
```

URL đó **không tự chứa** `tong-ngan-sach=15000000`, vì `output` không phải một trường được gửi bằng form data. Nếu máy chủ muốn hiển thị kết quả, nó phải đọc hai giá trị, kiểm tra phạm vi, thực hiện phép tính và tạo trang đáp ứng. Không dùng GET cho dữ liệu nhạy cảm hoặc thao tác làm thay đổi trạng thái; ở đây GET chỉ minh họa **tra cứu/tính toán không ghi nhận giao dịch**.

### Tại sao không dùng phép tính trong một thuộc tính `oninput` dài?

Có thể gặp ví dụ rút gọn:

```html
<form oninput="result.value = Number(a.value) * Number(b.value)">
  <input name="a" type="number" value="5">
  <input name="b" type="number" value="3">
  <output name="result" for="a b">15</output>
</form>
```

Ví dụ kiểu này chỉ hữu ích để hiểu ý tưởng; trong ứng dụng thực tế nó có giới hạn:

- Phép tính trực tiếp có thể **biến trường rỗng thành 0** mà không báo lỗi.
- Không kiểm tra `min`, `max`, `step` hoặc phạm vi nghiệp vụ.
- Dùng tên trường như biến JavaScript dễ phụ thuộc vào cách trình duyệt ánh xạ tên/id lên đối tượng.
- Chèn logic vào thuộc tính HTML khiến mã khó mở rộng, kiểm thử và kiểm soát theo chính sách bảo mật script.
- Không giải thích đơn vị hoặc định dạng kết quả.

Vì vậy, một script tách biệt đọc các phần tử bằng `getElementById()`, kiểm tra và cập nhật bằng `output.value` thường rõ ràng hơn.

## 8. Thao tác cập nhật: `value`, `textContent` và reset

Trong JavaScript, một `output` có thể được cập nhật qua thuộc tính `value`:

```js
const output = document.getElementById('ket-qua');
output.value = '15.000.000 đồng';
```

`output` cũng có nội dung văn bản; cách cập nhật nội dung đơn giản bằng `textContent` là một lựa chọn an toàn khi cần trình bày chuỗi:

```js
const output = document.getElementById('ket-qua');
output.textContent = '15.000.000 đồng';
```

**Không dùng `innerHTML` để ghép dữ liệu không đáng tin** vào kết quả:

```js
// Không nên nếu data là chuỗi có thể đến từ người dùng.
output.innerHTML = data;

// Nếu kết quả chỉ là văn bản:
output.textContent = data;
```

Nếu muốn hiển thị ký hiệu và chú thích theo nhiều phần tử HTML, hãy tạo cấu trúc tĩnh có ý nghĩa hoặc dùng API DOM tạo nút an toàn; không cần diễn giải chuỗi người dùng thành HTML tùy ý.

### Hành vi khi reset biểu mẫu

`output` có cơ chế giá trị mặc định và hành vi reset gắn với form. Khi biểu mẫu được reset, các điều khiển nguồn có thể quay về `value` ban đầu, còn kết quả do script vừa tính cần được đồng bộ để không gây hiểu lầm.

```html
<form id="vi-du-reset">
  <label for="so-luong">Số lượng</label>
  <input id="so-luong" name="so_luong"
         type="number" value="2" min="1">

  <output id="ket-qua-reset" for="so-luong">Chưa tính</output>

  <button type="reset">Khôi phục</button>
</form>
```

Nếu ứng dụng tính toán bằng JavaScript, hãy chạy lại hàm tính **sau khi thao tác reset gốc hoàn tất**, chẳng hạn bằng một lịch cập nhật sau sự kiện `reset` như ví dụ hoàn chỉnh. Đừng tự đặt kết quả về số cũ mà không kiểm tra các đầu vào đã khôi phục.

Không gọi `form.reset()` trên mỗi lần người dùng sửa ô: nó sẽ xóa những thay đổi đang nhập và phá trải nghiệm tính toán. Chỉ reset khi có chủ đích và có điều khiển mang tên rõ.

## 9. `output` khác `progress`, `meter` và `input readonly` như thế nào?

Bốn cách biểu diễn này có thể cùng hiển thị con số nhưng mang **ý nghĩa khác nhau**.

| Nhu cầu | Phần tử phù hợp | Giải thích |
| --- | --- | --- |
| Kết quả phép tính từ các trường | `output` | Diễn đạt kết quả được tính/đưa ra sau tương tác. |
| Tiến độ một tác vụ đang diễn ra | `progress` | Biểu diễn mức độ hoàn thành của tác vụ trong khoảng có thể xác định. |
| Giá trị đo trong một khoảng xác định | `meter` | Biểu diễn phép đo, ví dụ tỷ lệ sử dụng dung lượng. |
| Một giá trị vốn là điều khiển nhập liệu nhưng người dùng hiện không được sửa | `input readonly` nếu loại input hỗ trợ | Vẫn là điều khiển biểu mẫu; có hành vi gửi dữ liệu khác với output. |
| Thông tin giải thích hoặc kết quả tĩnh không cần ngữ nghĩa tính toán | `p` hoặc phần tử văn bản tương ứng | Trình bày nội dung thông thường. |

### Kết quả tính toán: `output`

```html
<p>
  <label for="tong">Tổng dự kiến:</label>
  <output id="tong" for="so-thang ngan-sach">
    15.000.000 đồng
  </output>
</p>
```

### Tiến độ tải tài liệu: `progress`

```html
<label for="tien-do-tai">Tiến độ tải tài liệu</label>
<progress id="tien-do-tai" value="40" max="100">
  40%
</progress>
```

Ở đây, 40/100 là tiến độ một **tác vụ chưa hoàn thành**; nó không phải một kết quả phép nhân. Không dùng `output` để thay thanh tiến độ chỉ vì cả hai đều có thể chứa “40%”.

### Mức đo trong một khoảng: `meter`

```html
<label for="muc-su-dung">Dung lượng bộ nhớ đã sử dụng</label>
<meter id="muc-su-dung" min="0" max="100" value="65">
  65%
</meter>
```

`meter` diễn đạt một **giá trị đo** trong một khoảng đã biết. Nó không phải thanh tiến độ của một công việc có thời điểm kết thúc.

### Giá trị chỉ đọc: `input readonly`

```html
<label for="ma-tham-chieu">Mã tham chiếu</label>
<input id="ma-tham-chieu" name="ma_tham_chieu"
       value="P-0012" readonly>
```

Một `input readonly` vẫn là điều khiển biểu mẫu: tùy loại, nó có thể nhận focus và **giá trị có thể được gửi qua form data**. Điều đó khác với `output`, vốn không dùng để gửi kết quả tính toán.

**Cảnh báo:** `readonly` không chứng minh giá trị đáng tin. Người gửi vẫn có thể tự tạo request khác. Máy chủ không được tin một mã, giá hoặc quyền chỉ vì nó được hiển thị trong ô không cho sửa trên giao diện.

## 10. Khả năng tiếp cận: kết quả phải có tên và có ngữ cảnh

Một con số đơn độc như “15.000.000” không cho người đọc biết:

- Đây là giá thuê một tháng, tổng ba tháng hay tiền đặt cọc?
- Đơn vị là đồng, USD hay một đơn vị khác?
- Kết quả đã bao gồm phí phát sinh chưa?
- Dựa trên những đầu vào nào?
- Kết quả chỉ dự kiến hay đã được máy chủ xác nhận?

Vì vậy, `output` cần **nhãn, đơn vị và giải thích công thức hoặc phạm vi** khi cần.

```html
<label for="tong-tien">Tổng ngân sách dự kiến</label>
<output
  id="tong-tien"
  for="ngan-sach so-thang"
  aria-describedby="ghi-chu-tong-tien"
>
  15.000.000 đồng
</output>

<p id="ghi-chu-tong-tien">
  Kết quả bằng ngân sách mỗi tháng nhân số tháng,
  chưa bao gồm tiền cọc và chi phí dịch vụ.
</p>
```

### Quan hệ `for` không thay thế việc đặt tên

`for="ngan-sach so-thang"` khai báo nguồn tính toán, nhưng không thay cho một nhãn đọc được. Hãy đặt `label` hoặc văn bản ngữ cảnh rõ ràng để người nhìn, người sử dụng công nghệ hỗ trợ và người mới đọc đều hiểu kết quả.

Không chỉ dùng màu xanh để nói “hợp lệ” hay màu đỏ để nói “không hợp lệ”. Nếu đầu vào sai, hiển thị lời nhắn bằng chữ và gắn thông báo với **trường sai**.

### Kết quả thay đổi và vùng thông báo

`output` có ngữ nghĩa kết quả và thường được ánh xạ tới **vai trò trạng thái** trong cây trợ năng. Khi nội dung của nó thay đổi, một số tổ hợp trình duyệt/trình đọc màn hình có thể thông báo sự thay đổi theo cơ chế vùng sống (*live region*).

Tuy nhiên:

- Không có bảo đảm mọi công nghệ hỗ trợ đều đọc ngay mỗi thay đổi.
- Nếu cập nhật trên từng ký tự gõ, thông báo liên tục có thể gây phiền.
- Không mặc định thêm `role="alert"` hoặc `aria-live="assertive"` lên mọi `output`; chúng có thể làm gián đoạn người dùng.
- Khi cần phản hồi ít hơn, có thể tính khi người dùng rời trường (`change`) hoặc nhấn một nút “Tính”, tùy bài toán.
- Thử thực tế bằng bàn phím và trình đọc màn hình mục tiêu, thay vì suy luận hoàn toàn từ thuộc tính trong HTML.

### Lỗi nhập nên nằm cạnh trường

Nếu số tháng không hợp lệ, vấn đề thuộc **trường số tháng**, không phải chỉ thuộc đầu ra.

```html
<label for="so-thang-loi">Số tháng (1–12)</label>
<input
  id="so-thang-loi"
  name="so_thang"
  type="number"
  min="1"
  max="12"
  step="1"
  aria-invalid="true"
  aria-describedby="loi-so-thang"
>
<p id="loi-so-thang">
  Số tháng phải là số nguyên từ 1 đến 12.
</p>

<label for="tong-sai">Tổng dự kiến</label>
<output id="tong-sai" for="so-thang-loi">
  Chưa tính được vì số tháng không hợp lệ
</output>
```

`aria-invalid="true"` ở đây minh họa trạng thái **đã phát hiện lỗi**. Khi giá trị được sửa hợp lệ, ứng dụng phải cập nhật hoặc bỏ trạng thái đó. Không đặt `aria-invalid` trên một trường bình thường khi chưa có căn cứ báo lỗi.

## 11. Đừng coi tính toán ở client là nguồn sự thật

Đây là rủi ro đặc biệt quan trọng khi `output` hiển thị **giá thuê, tiền cọc hoặc phí dịch vụ**. Một người dùng có thể sửa giá trị trong DevTools hoặc gửi request ngoài trình duyệt.

Giả sử ứng dụng hiển thị:

```html
<input type="hidden" name="gia_thue" value="5000000">
<input type="hidden" name="so_thang" value="3">

<output for="gia-thue so-thang">
  15.000.000 đồng
</output>
```

Ví dụ này còn **sai quan hệ `for`** nếu không có các phần tử mang `id="gia-thue"` và `id="so-thang"`: `name` không tự trở thành ID. Nhưng ngay cả khi sửa các ID, kết quả cũng vẫn chỉ là một con số hiển thị hoặc do client tính.

Máy chủ **không được**:

- Tin giá thuê gửi trong `hidden` là giá áp dụng.
- Tin tổng giá trị hiển thị từ `output`.
- Coi dữ liệu do JavaScript tính là đã được kiểm tra quyền hoặc điều kiện kinh doanh.
- Chấp nhận phép tính vượt giới hạn, số không hợp lệ hoặc đơn vị tiền tệ sai.
- Lưu “đã thanh toán” chỉ vì người dùng gửi một trường có tên như vậy.

Máy chủ **cần**:

1. Xác thực đúng người gửi và kiểm tra quyền thực hiện thao tác khi cần.
2. Kiểm tra số lượng, kiểu, định dạng, phạm vi và số giá trị mỗi trường.
3. Tra cứu giá, khuyến mại, phí và trạng thái phòng từ dữ liệu do hệ thống quản lý.
4. Tính toán bằng kiểu số và quy tắc làm tròn phù hợp với tiền tệ.
5. Kiểm tra điều kiện nghiệp vụ **ngay lúc xác nhận**, không chỉ lúc hiển thị form.
6. Trả kết quả chính thức hoặc lỗi rõ ràng; sử dụng giao dịch/chống gửi trùng khi nghiệp vụ cần.

`output` rất hữu ích cho **phản hồi nhanh và minh bạch công thức**. Nhưng nó không phải biện pháp bảo mật và không thay thế kiểm tra máy chủ.

## 12. Nếu JavaScript hoặc mạng không hoạt động

Một phần tử `output` có thể có văn bản ban đầu ngay trong HTML, nhưng **kết quả động** chỉ xuất hiện nếu có mã hoặc hệ thống xử lý.

### JavaScript không tải

Nếu một phép tính cần JavaScript, hai cách dự phòng:

- Đặt nội dung ban đầu “Chưa tính trực tiếp” và giải thích rõ giá trị cần nhập, công thức và cách tính bằng tay nếu đơn giản.
- Cung cấp một `form` có `action` thật để gửi dữ liệu tới endpoint máy chủ tính và hiển thị kết quả.

```html
<form action="/du-toan" method="get">
  <label for="so-thang-khong-js">Số tháng dự kiến</label>
  <input id="so-thang-khong-js"
         name="so_thang" type="number" min="1" max="12" required>

  <p>
    <label for="ket-qua-khong-js">Kết quả trên trang:</label>
    <output id="ket-qua-khong-js" for="so-thang-khong-js">
      Chưa tính trực tiếp
    </output>
  </p>

  <button type="submit">Xem kết quả</button>
</form>

<noscript>
  <p>
    Kết quả sẽ được tính tại trang xử lý sau khi bạn gửi biểu mẫu,
    nếu máy chủ có cung cấp chức năng này.
  </p>
</noscript>
```

Đường dẫn `/du-toan` phải thực sự tồn tại; HTML không tự sinh backend. Nếu chỉ mở tệp HTML từ máy tính, bạn có thể kiểm tra bố cục/form mà không thể xác minh endpoint đã tính đúng.

### Mạng chậm hoặc yêu cầu thất bại

Nếu tính toán cần tra cứu dữ liệu máy chủ như giá phòng hiện hành, giao diện nên phân biệt:

| Trạng thái | Cách hiển thị phù hợp |
| --- | --- |
| Chưa nhập đủ | “Chưa tính: vui lòng nhập đủ thông tin.” |
| Giá trị đầu vào sai | Thông báo lỗi ở trường tương ứng; không hiện tổng giả định. |
| Đang lấy dữ liệu | “Đang kiểm tra giá áp dụng…” nếu thực sự có request. |
| Máy chủ không phản hồi | “Chưa xác nhận được dự toán. Vui lòng thử lại.” |
| Kết quả server thành công | Hiển thị giá trị và phạm vi áp dụng, thời điểm/các điều kiện cần biết. |
| Dữ liệu thay đổi | Thông báo rõ giá/điều kiện đã cập nhật và cho người dùng xem lại. |

Không nên hiện tổng ước tính client như một **xác nhận thanh toán đã thành công**. Nếu response lỗi, trình duyệt không được tự suy luận rằng máy chủ chắc chắn chưa xử lý thao tác thay đổi trạng thái; cần cơ chế tra cứu/chống gửi trùng nếu nghiệp vụ có giao dịch.

### CSS không tải

HTML vẫn có `label`, `input`, `output` và hướng dẫn, nên người dùng đọc được mối quan hệ thông tin. Nếu CSS chỉ được dùng để căn cột, mất CSS không nên làm mất kết quả hoặc đổi ý nghĩa các trường.

## 13. Những sai lầm dễ gặp

| Cách làm sai | Vì sao không phù hợp? | Cách xử lý |
| --- | --- | --- |
| Dùng `input readonly` cho mọi kết quả chỉ để trông giống ô dữ liệu | Kết quả có thể bị đối xử như điều khiển được gửi. | Dùng `output` khi đây thực sự là kết quả tính toán/hành động. |
| Dùng `output` làm ô nhập số điện thoại | `output` không phải điều khiển nhập. | Dùng `input type="tel"`. |
| Đặt `for="a,b"` | `for` yêu cầu danh sách ID cách nhau bằng khoảng trắng. | Viết `for="a b"`. |
| Dùng tên `name` trong `for` mà không có ID tương ứng | Quan hệ khai báo không tìm được nguồn. | Dùng đúng `id` của điều khiển. |
| Nghĩ `for` tự nhân/chia số | HTML chỉ mô tả quan hệ, không tính toán. | Viết JS hoặc tính tại máy chủ. |
| Nghĩ `output name="tong"` tự xuất hiện trong FormData | `output` không phải trường gửi dữ liệu. | Gửi đầu vào, máy chủ tính lại. |
| Đọc `Number(input.value)` mà không xét chuỗi rỗng | Chuỗi rỗng dễ bị coi là 0. | Kiểm tra `required`/`checkValidity()` và `valueAsNumber`. |
| Dùng chuỗi `innerHTML` ghép dữ liệu người dùng | Có thể diễn giải nội dung thành HTML không an toàn. | Dùng `value` hoặc `textContent` cho văn bản. |
| Hiển thị `NaN` hoặc `Infinity` cho người dùng | Kết quả không có ý nghĩa. | Kiểm tra giá trị hữu hạn, phạm vi và điều kiện đầu vào. |
| Không ghi đơn vị cho số tiền/diện tích | Người dùng khó biết ý nghĩa con số. | Dùng label và đơn vị rõ. |
| Coi `output` là thanh tiến độ tải | Ý nghĩa khác với tiến độ tác vụ. | Dùng `progress`. |
| Coi `output` là mức đo trong khoảng cố định | Không mô tả đúng giá trị đo. | Dùng `meter`. |
| Cập nhật kết quả quá dày và bắt trình đọc màn hình báo liên tục | Có thể gây nhiễu, mất tập trung. | Cân nhắc `change` hoặc nút Tính khi thích hợp. |
| Để kết quả cũ sau khi người dùng reset form | Không còn khớp đầu vào. | Đồng bộ kết quả sau reset. |
| Không có phương án nếu JS tắt | Người dùng không tính được kết quả. | Có văn bản hướng dẫn/endpoint tính phía server. |
| Tin tổng giá client trong giao dịch thuê | Người gửi có thể sửa request hoặc công thức. | Máy chủ kiểm tra giá và tính lại. |

## 14. Bài thực hành: sửa công cụ dự toán tiền thuê

Một trang có hai trường:

- `gia_thang`: **ngân sách dự kiến mỗi tháng**, số nguyên từ **2.000.000** đến **20.000.000 đồng**, tăng theo bước **100.000 đồng**.
- `so_thang`: số tháng từ **1 đến 12**, phải là số nguyên.
- Tổng dự toán tính theo công thức **`gia_thang × so_thang`**, chưa tính tiền cọc và phí khác.
- Giá trị mặc định: **4.000.000 đồng/tháng** và **3 tháng**, nên tổng ban đầu phải bằng **12.000.000 đồng**.
- Form gửi hai dữ liệu đầu vào bằng **GET** tới endpoint minh họa `/du-toan`, chỉ để xem kết quả, không ghi giao dịch.

### Mã ban đầu có vấn đề

```html
<form action="/du-toan" method="get">
  <input type="number" name="gia_thang" value="4000000">
  <input type="number" name="so_thang" value="3">

  <input id="tong" name="tong" readonly value="12000000">

  <script>
    const inputs = document.querySelectorAll('input');
    inputs[0].addEventListener('keyup', () => {
      inputs[2].value = Number(inputs[0].value) * Number(inputs[1].value);
    });
  </script>

  <button type="submit">Gửi</button>
</form>
```

**Yêu cầu:**

1. Chỉ ra ít nhất **sáu vấn đề** về nhãn, ràng buộc, ngữ nghĩa đầu ra và cách cập nhật.
2. Dùng `label` và `id` cho từng trường; dùng `output` thay cho `input readonly` kết quả.
3. Khai báo `output for` đúng hai ID; giải thích vì sao `for` không tự tính.
4. Cập nhật khi **bất kỳ đầu vào nào** thay đổi, không chỉ khi gõ phím ở ô thứ nhất.
5. Kiểm tra rỗng, phạm vi `min`/`max`, `step` và giá trị hữu hạn/nguyên an toàn.
6. Hiển thị đơn vị “đồng” và nêu đây là **ước tính**, không phải tiền phải trả chính thức.
7. Giữ nút gửi form HTML và phương án có ích khi JavaScript tắt.
8. Giải thích vì sao backend phải tính lại thay vì tin tổng từ trình duyệt.

### Đáp án gợi ý: HTML

```html
<form id="du-toan-bai-tap" action="/du-toan" method="get">
  <label for="gia-thang">Ngân sách mỗi tháng (đồng)</label>
  <input
    id="gia-thang"
    name="gia_thang"
    type="number"
    min="2000000"
    max="20000000"
    step="100000"
    value="4000000"
    required
  >

  <label for="so-thang">Số tháng</label>
  <input
    id="so-thang"
    name="so_thang"
    type="number"
    min="1"
    max="12"
    step="1"
    value="3"
    required
  >

  <p>
    <label for="tong-bai-tap">Tổng ngân sách dự kiến</label>
    <output
      id="tong-bai-tap"
      for="gia-thang so-thang"
    >
      Chưa tính trực tiếp
    </output>
  </p>

  <p>
    Tổng = ngân sách/tháng × số tháng,
    chưa bao gồm tiền cọc và phí khác.
  </p>

  <button type="submit">Xem dự toán</button>
  <button type="reset">Khôi phục</button>
</form>

<noscript>
  <p>
    JavaScript không hoạt động: hãy dùng nút Xem dự toán
    để nhận kết quả từ máy chủ nếu có endpoint /du-toan.
  </p>
</noscript>
```

### Đáp án gợi ý: JavaScript

Đặt đoạn mã này **sau HTML** của biểu mẫu:

```js
const form = document.getElementById('du-toan-bai-tap');
const gia = document.getElementById('gia-thang');
const thang = document.getElementById('so-thang');
const ketQua = document.getElementById('tong-bai-tap');

function tinhTong() {
  if (!gia.checkValidity() || !thang.checkValidity()) {
    ketQua.value = 'Vui lòng nhập dữ liệu hợp lệ';
    return;
  }

  const giaMoiThang = gia.valueAsNumber;
  const soThang = thang.valueAsNumber;

  if (!Number.isSafeInteger(giaMoiThang) ||
      !Number.isSafeInteger(soThang)) {
    ketQua.value = 'Chưa tính được';
    return;
  }

  const tong = giaMoiThang * soThang;
  if (!Number.isSafeInteger(tong)) {
    ketQua.value = 'Kết quả vượt phạm vi';
    return;
  }

  ketQua.value = new Intl.NumberFormat('vi-VN').format(tong) + ' đồng';
}

form.addEventListener('input', tinhTong);
form.addEventListener('change', tinhTong);

form.addEventListener('reset', () => {
  window.setTimeout(tinhTong, 0);
});

tinhTong();
```

Với dữ liệu mặc định, phép tính: **4.000.000 × 3 = 12.000.000 đồng**. Khi sửa `so_thang` thành 5, kết quả hợp lệ là **20.000.000 đồng**. Khi sửa `gia_thang` thành `1.000.000`, trường vi phạm `min="2000000"`, nên kết quả chuyển sang thông báo chưa hợp lệ thay vì hiển thị một tổng mới.

Nếu chỉ dùng form HTML mà không có JavaScript, người dùng vẫn nhập và gửi các trường tới endpoint nếu website triển khai. `output` giữ nội dung “Chưa tính trực tiếp”, tránh gây hiểu lầm rằng kết quả cũ vẫn chính xác.

### Những vấn đề của mã ban đầu

- Không có `label` nên người dùng thiếu tên trường.
- Không có `id` để tạo liên kết `label` và `output for`.
- Không có `min`, `max`, `step`, `required`.
- Dùng `input readonly` cho kết quả có thể khiến tổng được gửi như đầu vào.
- Không khai báo mối quan hệ đầu vào–kết quả.
- Chỉ lắng nghe `keyup` ở ô đầu tiên nên thay số tháng không cập nhật.
- `Number('')` có thể bị hiểu là 0.
- Không có thông báo khi dữ liệu sai hoặc phép tính vượt phạm vi.
- Không ghi đơn vị và phạm vi ước tính.
- Không có cách đồng bộ kết quả sau khi reset.

### Tự kiểm chứng

1. Lưu hai đoạn HTML và JavaScript trong cùng một tệp HTML hoàn chỉnh có `<!doctype html>`, `html lang="vi"`, `meta charset="utf-8"` và thẻ viewport.
2. Mở trang: tổng ban đầu phải là **12.000.000 đồng** nếu JavaScript chạy.
3. Thay số tháng từ 3 thành 5: tổng chuyển sang **20.000.000 đồng**; không cần nhấn phím trong ô giá.
4. Xóa số tháng: kết quả không được hiện `NaN` hoặc âm thầm cho bằng 0.
5. Nhập 13 tháng hoặc 1.000.000 đồng/tháng: trình duyệt báo dữ liệu không hợp lệ, không có tổng được tính như thể hợp lệ.
6. Nhấn Khôi phục: hai giá trị quay lại mặc định và kết quả cũng khớp.
7. Tắt JavaScript rồi tải lại: nhãn, hai ô số, hướng dẫn, output và nút Gửi vẫn hiện.
8. Trong DevTools → Network khi gửi tới endpoint thử nghiệm, xác nhận request có **`gia_thang`** và **`so_thang`**, không phụ thuộc việc `output` được gửi.
9. Thử Tab qua các trường, điều chỉnh giá trị bằng bàn phím và đọc nhãn/kết quả bằng công nghệ hỗ trợ nếu có.
10. Nếu có backend, gửi giá trị sai bằng request được phép trong môi trường kiểm thử; máy chủ phải từ chối hoặc tính lại theo quy tắc thay vì tin con số trong UI.

## Ghi nhớ

- `output` là phần tử HTML dành cho **kết quả tính toán hoặc kết quả hành động**, không phải ô nhập dữ liệu.
- `output for="id-1 id-2"` khai báo các **ID của điều khiển nguồn**, ngăn cách bằng khoảng trắng. Nó **không chứa công thức và không tự cập nhật**.
- `label for="id-output"` đặt tên cho kết quả, còn `output for="id-input..."` chỉ các đầu vào đóng góp kết quả. Đây là **hai quan hệ khác nhau**.
- `output` có thể liên kết với form qua `form` và có `name`, nhưng **giá trị kết quả không tự được gửi bằng form data**. Hãy gửi các đầu vào và tính lại ở máy chủ.
- Kiểm tra giá trị rỗng, tính hợp lệ và phạm vi trước khi cập nhật; dùng `output.value` hoặc `textContent` để hiển thị văn bản an toàn, kèm đơn vị và giải thích rõ ràng.
- Phân biệt `output` với `progress` (tiến độ tác vụ), `meter` (giá trị đo trong khoảng) và `input readonly` (điều khiển đầu vào không cho sửa trực tiếp).
- Kết quả tính phía trình duyệt là **ước tính tiện lợi**, không phải số liệu có thẩm quyền cho giao dịch. Giữ phương án HTML có thể gửi tới máy chủ và kiểm tra trải nghiệm khi JavaScript, CSS hoặc mạng gặp lỗi.
