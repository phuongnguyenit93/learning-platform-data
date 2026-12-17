# Canvas và cách cung cấp thông tin thay thế cho hình vẽ

Một trang học HTML có thể cần vẽ biểu đồ, sơ đồ cây DOM, đường nối giữa các nút hoặc một vùng tương tác giống bảng vẽ. Phần tử `<canvas>` cho phép JavaScript vẽ những hình ảnh này trực tiếp trên một bề mặt đồ họa. Tuy nhiên, **một hình được vẽ không tự trở thành văn bản, bảng, nút bấm hay liên kết có ngữ nghĩa trong HTML**.

Giả sử ứng dụng vẽ ba cột: HTML — 28 lượt hoàn thành, CSS — 20 lượt và JavaScript — 14 lượt. Người nhìn thấy biểu đồ có thể so sánh nhanh; nhưng người dùng trình đọc màn hình, người tắt hình ảnh hoặc người đang dùng thiết bị có kết nối yếu cần một cách khác để tiếp cận **chính dữ liệu và kết luận** đó.

Một cách tổ chức bền vững:

```html
<figure>
  <canvas width="600" height="300"
          role="img"
          aria-label="Biểu đồ cột số lượt hoàn thành theo chủ đề"
          aria-describedby="tom-tat-bieu-do">
    Trình duyệt không hỗ trợ canvas.
  </canvas>
  <figcaption>Số lượt hoàn thành theo chủ đề</figcaption>
</figure>

<p id="tom-tat-bieu-do">
  HTML có 28 lượt, CSS có 20 lượt và JavaScript có 14 lượt.
  Chủ đề HTML có nhiều lượt hoàn thành nhất.
</p>

<table>
  <caption>Số liệu được dùng để vẽ biểu đồ</caption>
  <thead>
    <tr><th scope="col">Chủ đề</th><th scope="col">Số lượt</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>28</td></tr>
    <tr><th scope="row">CSS</th><td>20</td></tr>
    <tr><th scope="row">JavaScript</th><td>14</td></tr>
  </tbody>
</table>
```

Đoạn trên **chưa vẽ biểu đồ**: nó minh họa cách cấu trúc thông tin thay thế. JavaScript sẽ được thêm ở các phần sau. Ngay cả khi hình vẽ không xuất hiện, người đọc vẫn có thể hiểu dữ liệu từ đoạn mô tả và bảng.

Bài học thuộc chương **Nội dung nhúng** của mô-đun **WEB_HTML**. Ta sẽ tập trung vào tính ngữ nghĩa, khả năng tiếp cận, cây DOM và cách duy trì thông tin khi JavaScript, trình dựng hình hoặc tài nguyên tải thất bại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `<canvas>` là bề mặt vẽ bằng script và vì sao các nét vẽ không tự tạo phần tử DOM có ngữ nghĩa.
2. Phân biệt **fallback content bên trong canvas**, **tên và mô tả trợ năng** và **nội dung HTML tương đương hiển thị bên ngoài**.
3. Sử dụng `width` và `height` của `canvas` đúng mục đích, tránh nhầm kích thước bitmap với kích thước CSS.
4. Cung cấp văn bản ngắn cho hình đơn giản, bảng dữ liệu cho biểu đồ và phương án thao tác bằng bàn phím cho nội dung tương tác.
5. Chọn khi nào nên dùng `img`, SVG, HTML thuần hoặc `canvas`.
6. Xây dựng biểu đồ Canvas 2D dựa trên dữ liệu có sẵn trong bảng HTML mà **không làm mất bảng khi script thất bại**.
7. Nhận biết những giới hạn của `aria-label`, `role="img"`, `aria-describedby` và vùng thông báo động.
8. Kiểm tra trang bằng bàn phím, công nghệ hỗ trợ, khi tắt JavaScript và trong điều kiện tải tài nguyên lỗi.

## 2. `<canvas>` là gì?

`<canvas>` là phần tử HTML cung cấp một vùng đồ họa để mã lệnh vẽ lên. API phổ biến nhất cho hình hai chiều là `CanvasRenderingContext2D`, lấy qua `getContext("2d")`.

```html
<canvas id="ban-ve" width="400" height="200">
  Hình minh họa gồm một hình chữ nhật màu xanh.
</canvas>

<script>
  const canvas = document.querySelector("#ban-ve");
  const context = canvas.getContext("2d");

  if (context) {
    context.fillStyle = "#2459a4";
    context.fillRect(40, 40, 160, 80);
  }
</script>
```

Trong ví dụ:

- `<canvas>` tạo vùng vẽ có bitmap ban đầu rộng 400 và cao 200 pixel.
- `getContext("2d")` trả đối tượng vẽ 2D nếu môi trường hỗ trợ và khởi tạo thành công.
- `fillStyle` chọn màu; `fillRect(x, y, width, height)` tô một hình chữ nhật.
- Nội dung văn bản bên trong `<canvas>` là **fallback content**, được bàn kỹ ở phần sau.

Một canvas có thể dùng với các API đồ họa khác, chẳng hạn WebGL trong môi trường hỗ trợ. Nhưng dù dùng API nào, **các điểm ảnh không tự mang ngữ nghĩa HTML tương ứng**.

### Canvas được đưa vào DOM, nhưng nét vẽ không trở thành các phần tử DOM

Trình duyệt phân tích đoạn HTML thành một nút `canvas` trong cây DOM. Sau đó JavaScript vẽ hình bằng cách sửa nội dung bitmap của nó.

```text
DOM:
main
└── figure
    ├── canvas  ← phần tử DOM thật
    └── figcaption

Bitmap bên trong canvas:
    ▉   ▉   ▉   ← các cột vẽ bằng điểm ảnh
    H   C   J

Không xuất hiện thêm:
    div, button, table, text node... cho từng cột đã vẽ
```

Khi vẽ chữ “HTML” bằng `fillText()`, chữ ấy là **hình ảnh của ký tự**, không phải một đoạn văn bản HTML có thể chọn bằng chuột, tìm bằng chức năng tìm trong trang hoặc đọc như một nút văn bản thông thường.

Vì vậy, nếu số liệu, hành động hoặc thông báo chỉ được vẽ trên canvas, nhiều người dùng có thể **không truy cập được nội dung cốt lõi**.

## 3. Ba lớp thông tin thay thế cần phân biệt

Để thiết kế canvas dễ tiếp cận, hãy tách rõ ba lớp:

| Lớp | Cách viết | Mục đích | Giới hạn |
| --- | --- | --- | --- |
| **Fallback content** | HTML giữa `<canvas>` và `</canvas>` | Nội dung thay thế khi môi trường không hỗ trợ canvas; cũng có vai trò trong mô hình truy cập tùy nền tảng | Không tự hiện ra khi môi trường hỗ trợ canvas nhưng script không vẽ được |
| **Tên/mô tả trợ năng** | `aria-label`, `aria-labelledby`, `aria-describedby` | Giúp nhận diện và mô tả vùng đồ họa trong cây trợ năng | Không tự cung cấp dữ liệu bảng hoặc thao tác tương đương |
| **Nội dung HTML tương đương ngoài canvas** | `p`, `table`, `ul`, `a`, `button`, `form` | Cung cấp thông tin hoặc chức năng có ngữ nghĩa, có thể đọc và thao tác | Phải đồng bộ với nội dung thực tế của hình vẽ |

Không nên đánh đồng ba lớp này. Một canvas có `aria-label="Biểu đồ"` vẫn không đủ để người dùng biết các cột có giá trị bao nhiêu. Ngược lại, một bảng HTML đầy đủ có thể cung cấp mọi giá trị cần thiết ngay cả khi đồ họa hoàn toàn không tải được.

### Tình huống chọn phương án

- **Hình trang trí:** thường không cần diễn giải chi tiết; có thể ẩn khỏi cây trợ năng đúng cách nếu không truyền tải thông tin.
- **Hình đơn giản:** một tên và mô tả ngắn có thể truyền đạt đủ ý nghĩa.
- **Biểu đồ dữ liệu:** nên có tóm tắt xu hướng và bảng dữ liệu có tiêu đề.
- **Sơ đồ có quan hệ phức tạp:** cần văn bản giải thích các thực thể và quan hệ, hoặc một cấu trúc HTML/SVG có ngữ nghĩa.
- **Vùng tương tác:** cần cả **cơ chế tương tác tương đương** bằng bàn phím/công nghệ hỗ trợ; một đoạn mô tả tĩnh không thay thế được hành động.

## 4. Fallback content bên trong `<canvas>` hoạt động thế nào?

Một phần tử `canvas` có thể chứa HTML làm nội dung dự phòng:

```html
<canvas width="600" height="300">
  <p>Biểu đồ số lượt hoàn thành:</p>
  <ul>
    <li>HTML: 28 lượt</li>
    <li>CSS: 20 lượt</li>
    <li>JavaScript: 14 lượt</li>
  </ul>
</canvas>
```

Điểm cần hiểu:

1. Phần tử canvas vẫn có một cây con chứa `p` và `ul` trong DOM.
2. Trong trình duyệt **không hỗ trợ cách thể hiện canvas**, fallback content có thể được trình bày thay cho bề mặt vẽ.
3. Trong trình duyệt **có hỗ trợ canvas**, fallback content thường **không hiện trong bố cục nhìn thấy**, kể cả khi JavaScript chưa chạy hoặc `getContext()` thất bại.
4. Việc cây con fallback được trình bày thế nào trong **cây trợ năng** còn phụ thuộc ánh xạ nền tảng và cách xây dựng thành phần. Không được giả định rằng mọi trình đọc màn hình luôn đọc được phần này.

Đặc biệt, hai điều kiện sau **khác nhau**:

```text
Trình duyệt không hỗ trợ canvas:
  Có thể trình bày nội dung fallback bên trong canvas.

Trình duyệt hỗ trợ canvas, nhưng JavaScript bị tắt hoặc lỗi:
  Canvas có thể vẫn là vùng đồ họa trống.
  Nội dung fallback bên trong không tự hiện ra để thay thế.
```

**Kết luận thực tế:** nếu thông tin quan trọng phải dùng được khi script thất bại, hãy đặt **một bản HTML tương đương bên ngoài canvas**, hoặc bắt đầu từ HTML có ngữ nghĩa rồi thêm canvas như một nâng cấp tùy chọn.

### Ví dụ fallback cùng một bản HTML luôn đọc được

```html
<figure>
  <canvas width="600" height="300" aria-label="Biểu đồ tiến độ">
    <p>Trình duyệt không thể hiện được canvas.</p>
    <p>HTML: 28 lượt; CSS: 20 lượt; JavaScript: 14 lượt.</p>
  </canvas>
  <figcaption>Tiến độ học theo chủ đề</figcaption>
</figure>

<p>
  Dữ liệu: HTML 28 lượt, CSS 20 lượt, JavaScript 14 lượt.
</p>
```

Đoạn `p` **ngoài canvas** vẫn có mặt khi trình duyệt hỗ trợ canvas nhưng JavaScript không hoạt động. Đó là lớp dự phòng cần thiết cho trường hợp tải chậm hoặc lỗi.

## 5. Tên và mô tả dễ tiếp cận cho canvas

Các thuộc tính ARIA có thể giúp trình bày một **vùng đồ họa đơn giản** cho công nghệ hỗ trợ.

### `aria-label` và `role="img"` cho hình tĩnh

```html
<canvas
  width="420"
  height="180"
  role="img"
  aria-label="Biểu tượng hình tròn với dấu kiểm, biểu thị hoàn tất">
  Trạng thái: Hoàn tất.
</canvas>
```

Trong ví dụ, `role="img"` cho biết toàn bộ canvas được dùng như **một hình tĩnh**; `aria-label` đặt tên cho hình.

Chỉ dùng vai trò này khi nó đúng với chức năng thực. Nếu canvas chứa một **giao diện tương tác** hoặc cần người dùng thao tác với các thành phần con, `role="img"` không phải giải pháp cho toàn bộ tương tác. Một vai trò hình ảnh cũng có thể làm các cấu trúc con không được phơi bày theo cách bạn mong muốn trong cây trợ năng.

Không cần lặp lại `role="img"` một cách máy móc trên mọi canvas. Trước hết hãy xác định loại nội dung và khả năng tương tác thực tế.

### `aria-labelledby` lấy tên từ tiêu đề đã có

```html
<section aria-labelledby="tieu-de-so-do">
  <h2 id="tieu-de-so-do">Sơ đồ cấu trúc tài liệu HTML</h2>

  <canvas
    width="600"
    height="300"
    role="img"
    aria-labelledby="tieu-de-so-do"
    aria-describedby="mo-ta-so-do">
    Sơ đồ gồm html, head và body.
  </canvas>

  <p id="mo-ta-so-do">
    Phần tử html chứa head và body. Phần tử head chứa
    siêu dữ liệu; body chứa nội dung hiển thị của trang.
  </p>
</section>
```

Ở đây:

- `aria-labelledby` tham chiếu đến `id` của tiêu đề có sẵn.
- `aria-describedby` liên kết canvas với một lời mô tả **hiển thị bình thường**.
- Câu mô tả ngoài canvas không cần script để xuất hiện.
- Không dùng `aria-describedby` để tham chiếu tới phần tử chưa tồn tại hoặc mã `id` bị trùng trong tài liệu.

### Khi nào chỉ cần mô tả ngắn?

Nếu một biểu tượng thể hiện ý “đã hoàn tất”, văn bản “Hoàn tất” có thể đủ. Nhưng nếu hình hiển thị **số liệu hoặc cấu trúc nhiều thành phần**, một tên ngắn không thể thay cho danh sách hoặc bảng chứa chi tiết.

## 6. Hình vẽ có cần một bản dữ liệu dạng bảng không?

Đối với biểu đồ cột hoặc biểu đồ đường, rất nhiều thông tin có thể biểu diễn bằng bảng HTML chuẩn.

Giả sử biểu đồ cho biết số lượt hoàn thành bài:

| Chủ đề | Số lượt hoàn thành |
| --- | ---: |
| HTML | 28 |
| CSS | 20 |
| JavaScript | 14 |

Một bảng có `caption`, tiêu đề cột và tiêu đề hàng giúp người dùng đọc được từng giá trị chính xác:

```html
<table>
  <caption>Số lượt hoàn thành bài theo chủ đề</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Số lượt hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>28</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>20</td>
    </tr>
    <tr>
      <th scope="row">JavaScript</th>
      <td>14</td>
    </tr>
  </tbody>
</table>
```

Bảng này cung cấp **dữ liệu**, còn một câu tóm tắt giúp hiểu **ý nghĩa** của biểu đồ:

```html
<p>
  Chủ đề HTML có 28 lượt hoàn thành, cao nhất trong ba chủ đề;
  JavaScript có 14 lượt, thấp nhất.
</p>
```

Hai loại thông tin bổ sung cho nhau:

- **Bảng:** giá trị cụ thể để tra cứu hoặc so sánh.
- **Tóm tắt:** kết luận đáng chú ý, xu hướng, sự chênh lệch.

Đừng chỉ ghi `aria-label="Biểu đồ cột"` rồi cho rằng người dùng đã tiếp cận toàn bộ dữ liệu. Nếu biểu đồ có nhiều điểm dữ liệu, cần một cách truyền đạt giá trị và quan hệ đủ chi tiết.

## 7. Ví dụ hoàn chỉnh: HTML có dữ liệu trước, canvas được vẽ sau

Đây là mẫu **progressive enhancement**: trang cung cấp bảng HTML và lời giải thích ngay từ đầu. JavaScript chỉ thêm biểu đồ như một cách nhìn trực quan; nếu không có JavaScript hoặc Canvas 2D không khả dụng, dữ liệu vẫn được đọc bình thường.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Số lượt hoàn thành theo chủ đề</title>
  <style>
    .bieu-do:not([hidden]) {
      display: block;
    }

    .bieu-do {
      max-width: 100%;
      height: auto;
    }
  </style>
</head>
<body>
  <main>
    <h1>Tiến độ khóa học</h1>

    <p id="tom-tat">
      HTML có 28 lượt hoàn thành, CSS có 20 lượt,
      JavaScript có 14 lượt. HTML cao nhất, JavaScript thấp nhất.
    </p>

    <figure>
      <canvas
        id="bieu-do"
        class="bieu-do"
        width="600"
        height="300"
        role="img"
        aria-label="Biểu đồ cột số lượt hoàn thành theo chủ đề"
        aria-describedby="tom-tat"
        hidden>
        Trình duyệt không hỗ trợ vùng vẽ canvas.
        Xem số liệu trong bảng bên dưới.
      </canvas>
      <figcaption>Biểu đồ so sánh số lượt hoàn thành</figcaption>
    </figure>

    <table id="bang-so-lieu">
      <caption>Số lượt hoàn thành bài theo chủ đề</caption>
      <thead>
        <tr>
          <th scope="col">Chủ đề</th>
          <th scope="col">Số lượt hoàn thành</th>
        </tr>
      </thead>
      <tbody>
        <tr><th scope="row">HTML</th><td>28</td></tr>
        <tr><th scope="row">CSS</th><td>20</td></tr>
        <tr><th scope="row">JavaScript</th><td>14</td></tr>
      </tbody>
    </table>
  </main>

  <script>
    const canvas = document.querySelector("#bieu-do");
    const context = canvas.getContext("2d");

    if (context) {
      // Lấy số liệu từ bảng HTML: không duy trì hai bộ số khác nhau.
      const rows = document.querySelectorAll("#bang-so-lieu tbody tr");
      const data = Array.from(rows, (row) => ({
        label: row.cells[0].textContent.trim(),
        value: Number(row.cells[1].textContent.trim())
      }));

      // Giữ bảng và lời mô tả dù quá trình vẽ xảy ra lỗi.
      if (data.every((item) =>
        Number.isFinite(item.value) && item.value >= 0
      )) {
        const baseline = 230;
        const scale = 6; // 6 pixel trên canvas cho mỗi lượt.

        context.clearRect(0, 0, canvas.width, canvas.height);
        context.fillStyle = "#2459a4";
        context.font = "16px sans-serif";

        data.forEach((item, index) => {
          const x = 80 + index * 160;
          const height = item.value * scale;

          context.fillStyle = "#2459a4";
          context.fillRect(x, baseline - height, 100, height);

          context.fillStyle = "#17212b";
          context.fillText(item.label, x, baseline + 26);
          context.fillText(
            item.value + " lượt",
            x,
            baseline - height - 12
          );
        });

        // Chỉ hiện canvas sau khi có đủ dữ liệu để vẽ.
        canvas.hidden = false;
      }
    }
  </script>
</body>
</html>
```

**Quan sát quan trọng:**

1. Người dùng nhìn thấy `h1`, phần tóm tắt và bảng **trước khi JavaScript chạy**.
2. Canvas ban đầu có thuộc tính boolean `hidden`, nên không có một vùng trống gây nhầm lẫn nếu script tắt.
3. Nếu `getContext("2d")` trả về `null`, script bỏ qua việc vẽ; bảng vẫn sử dụng được.
4. Dữ liệu để vẽ được đọc từ **chính các ô trong bảng**. Không tạo một bộ dữ liệu HTML khác dễ bị lệch.
5. Khi vẽ thành công, script gỡ `hidden` để biểu đồ xuất hiện.
6. `role="img"` phù hợp ở đây vì canvas **chỉ là hình tĩnh**, không có nút bấm hay đối tượng nhập liệu bên trong.
7. `aria-describedby="tom-tat"` tham chiếu tới đoạn tóm tắt được nhìn thấy và đọc được.
8. Bảng vẫn có mặt sau khi canvas xuất hiện, giúp truy cập giá trị cụ thể và làm phương án đối chiếu.

**Giới hạn của ví dụ:** phép nhân `value * 6` giả định các giá trị nhỏ để các cột vừa trong canvas 600 × 300. Với dữ liệu thực tế, cần tính thang đo từ giá trị lớn nhất và xử lý số 0, số rất lớn, dữ liệu thiếu, nhãn dài. Bản minh họa này tập trung vào **sự tương đương thông tin**, không phải thư viện vẽ biểu đồ tổng quát.

### Khi JavaScript bị lỗi giữa quá trình vẽ

HTML nền tảng vẫn giữ nguyên bảng và câu tóm tắt. Trong ứng dụng quan trọng, có thể bọc logic vẽ bằng xử lý lỗi thích hợp và chỉ hiển thị canvas sau khi đã hoàn tất. Tránh xóa bảng trước khi vẽ; nếu script lỗi, trang có thể mất cả hai phương án.

## 8. Kích thước canvas: bitmap khác CSS

`canvas` có hai khái niệm kích thước khác nhau:

1. **Kích thước vùng bitmap/toạ độ vẽ**: thường xác định bằng thuộc tính `width` và `height` của phần tử canvas.
2. **Kích thước hiển thị trong bố cục CSS**: có thể xác định bằng `width: 100%`, `max-width`, v.v.

```html
<style>
  canvas {
    width: 100%;
    max-width: 600px;
    height: auto;
  }
</style>

<canvas width="600" height="300">
  Vùng vẽ tỷ lệ 2:1.
</canvas>
```

Ở đây, bitmap ban đầu có kích thước 600 × 300, còn chiều rộng hiển thị có thể nhỏ hơn 600 CSS px trên màn hình hẹp. CSS có thể co giãn hình đã vẽ; **nó không tự tăng độ phân giải bitmap**.

Nếu chỉ viết:

```html
<canvas style="width: 600px; height: 300px">
  Hình minh họa.
</canvas>
```

mà không đặt thuộc tính `width`, `height`, vùng bitmap mặc định của canvas thường là **300 × 150**; CSS có thể kéo dãn bitmap đó lên 600 × 300, khiến hình bị nhòe.

### Khi thay đổi `canvas.width` hoặc `canvas.height`

Việc gán lại các thuộc tính kích thước bitmap có thể **xóa nội dung đã vẽ và đặt lại trạng thái context**. Nếu ứng dụng thay đổi kích thước lúc viewport đổi, cần vẽ lại sau khi cập nhật bitmap.

```js
const canvas = document.querySelector("#ban-ve");
const context = canvas.getContext("2d");

if (context) {
  canvas.width = 600;
  canvas.height = 300;

  // Sau khi thay kích thước, vẽ lại từ dữ liệu.
  context.fillRect(20, 20, 80, 40);
}
```

Không chỉ dựa vào một phép kéo dãn bằng CSS nếu cần đường nét sắc trên màn hình có DPR cao. Những ứng dụng đồ họa chuyên sâu có thể điều chỉnh bitmap theo `devicePixelRatio`, nhưng luôn cần quản lý tỷ lệ và vẽ lại nhất quán. Những phép điều chỉnh này không thay thế việc cung cấp thông tin thay thế.

## 9. Khi nào nên dùng ảnh, SVG, HTML hay canvas?

Không phải hình nào cũng cần Canvas 2D.

| Nội dung cần trình bày | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Ảnh minh họa tĩnh đã có tệp | `<img>` | Hỗ trợ `alt`, `srcset` và tải ảnh theo cơ chế gốc |
| Biểu tượng hoặc sơ đồ vector tĩnh | SVG (kèm tên/mô tả phù hợp) | Giữ nét sắc; SVG inline có cấu trúc phần tử riêng |
| Danh sách thông số, tiến độ dạng chữ | `p`, `ul`, `dl`, `meter`, `progress` theo ngữ nghĩa | Nội dung vốn đã có mô hình HTML phù hợp |
| Bảng số liệu cần so sánh chính xác | `<table>` | Có quan hệ hàng – cột và tiêu đề ô |
| Đồ họa được vẽ lại rất thường xuyên hoặc xử lý nhiều điểm ảnh | `<canvas>` | Cung cấp bề mặt vẽ hiệu quả cho những tình huống đồ họa |
| Biểu đồ có hình vẽ và dữ liệu quan trọng | Canvas hoặc SVG **kết hợp** bảng/mô tả phù hợp | Vẫn phải truyền đạt dữ liệu mà hình đại diện |
| Công cụ vẽ tương tác | Canvas cùng các điều khiển HTML hoặc phương án tương tác thay thế | Canvas không tự tạo nút, nhãn, tiêu điểm và thao tác bàn phím |

### Nếu chỉ cần ảnh tĩnh, dùng `img` có thể đơn giản hơn

```html
<figure>
  <img
    src="/images/so-do-dom.png"
    width="800"
    height="450"
    alt="Cây HTML gồm phần tử html, bên trong là head và body">
  <figcaption>Sơ đồ cấu trúc cơ bản của tài liệu HTML</figcaption>
</figure>
```

Ảnh có `alt` và kích thước giúp bố cục ổn định. Nếu sơ đồ cần giải thích chi tiết nhiều tầng, vẫn có thể thêm đoạn mô tả ngoài ảnh.

### SVG là lựa chọn khác cho hình vector có cấu trúc

SVG inline tạo các phần tử như `rect`, `circle` hoặc `text` trong DOM SVG, khác với việc vẽ điểm ảnh vào canvas. Tuy nhiên, **SVG không tự bảo đảm dễ tiếp cận**: vẫn cần đặt tên, mô tả và xử lý tương tác đúng nếu nó mang thông tin quan trọng.

Chọn công nghệ dựa trên bản chất nội dung, không dựa vào việc API nào trông hiện đại hơn.

## 10. Canvas không biến hình vẽ thành nút hoặc liên kết

Giả sử ứng dụng vẽ ba thanh màu và muốn người dùng nhấp vào thanh HTML để mở bài tương ứng. Dù có vẽ chữ “HTML” và một hình chữ nhật, trình duyệt **không tự biết đó là một liên kết**.

```js
context.fillRect(30, 30, 120, 60);
context.fillText("HTML", 60, 65);
```

Kết quả chỉ là các điểm ảnh. Người dùng không thể tự di chuyển bằng phím `Tab` qua “hình chữ nhật HTML” như một `a` thật.

Để tạo hành động đúng ngữ nghĩa, cách đơn giản nhất là đặt một **liên kết HTML thật**:

```html
<nav aria-label="Bài học theo chủ đề">
  <ul>
    <li><a href="/khoa-hoc/html">Mở chủ đề HTML</a></li>
    <li><a href="/khoa-hoc/css">Mở chủ đề CSS</a></li>
    <li><a href="/khoa-hoc/javascript">Mở chủ đề JavaScript</a></li>
  </ul>
</nav>
```

Nếu vẫn muốn cho phép người dùng chuột nhấp trực tiếp vào thanh trong canvas, có thể tự lập trình **hit testing** (xác định hình nào chứa tọa độ nhấp). Nhưng điều đó chỉ thêm một đường tương tác con trỏ; vẫn cần phương án bàn phím, tên truy cập và ngữ nghĩa tương đương.

**Nguyên tắc:** không cho phép người dùng chuột thực hiện một hành động cốt lõi chỉ qua pixel mà người dùng bàn phím hoặc công nghệ hỗ trợ không thể thực hiện theo cách nào khác.

## 11. Tương tác có ý nghĩa: để HTML làm điều khiển, canvas làm hình minh họa

Một biểu đồ có thể hiển thị mức tiến độ; người dùng chọn chủ đề qua `select` hoặc nút HTML, còn canvas vẽ lại để minh họa. Phần **trạng thái quan trọng** cần tồn tại trong DOM.

Ví dụ điều khiển chọn chủ đề bằng biểu mẫu GET:

```html
<form action="/tien-do" method="get">
  <label for="chu-de">Chọn chủ đề để xem tiến độ</label>
  <select id="chu-de" name="chu-de">
    <option value="html" selected>HTML</option>
    <option value="css">CSS</option>
    <option value="javascript">JavaScript</option>
  </select>

  <button type="submit">Xem tiến độ</button>
</form>

<section aria-labelledby="ket-qua">
  <h2 id="ket-qua">Kết quả chủ đề HTML</h2>
  <p>Đã hoàn thành 28 bài học.</p>
</section>
```

Nếu máy chủ hỗ trợ tuyến `/tien-do` và trả nội dung theo tham số `chu-de`, người dùng vẫn thực hiện được tác vụ khi JavaScript không chạy. Canvas có thể được vẽ dựa trên kết quả trả về, nhưng **không phải đường truy cập duy nhất** tới dữ liệu.

### Nếu tạo điều khiển chỉ bằng JavaScript?

Khi ứng dụng thêm các nút HTML động, phải kiểm tra:

- Có thể dùng phím `Tab` và kích hoạt bằng `Enter` hoặc `Space` theo quy tắc phần tử.
- Nút có tên rõ ràng, trạng thái được thông báo khi cần.
- Sau thao tác, văn bản kết quả được cập nhật trong DOM.
- Khi danh sách kết quả thay đổi, tiêu điểm không bị mất vô cớ.
- Có xử lý lỗi và phương án phục hồi nếu vẽ thất bại.

Một đoạn `aria-label` duy nhất trên canvas không đáp ứng được toàn bộ các yêu cầu của một công cụ tương tác.

## 12. Thông báo thay đổi dữ liệu: không chỉ đổi pixel

Giả sử biểu đồ được vẽ lại khi người dùng bấm “Tải dữ liệu mới”. Nếu chỉ thay hình ảnh trên canvas, người không quan sát trực quan có thể không nhận biết sự thay đổi.

Bạn có thể đặt vùng `role="status"` bên ngoài canvas để thông báo một kết quả ngắn:

```html
<button id="tai-lai" type="button">Tải lại số liệu</button>
<p id="trang-thai" role="status"></p>

<canvas id="bieu-do-cap-nhat" width="600" height="300"
        aria-label="Biểu đồ số lượt hoàn thành">
  Xem bảng dữ liệu ở phần tiếp theo.
</canvas>

<table id="bang-cap-nhat">
  <caption>Số lượt hoàn thành mới nhất</caption>
  <thead>
    <tr><th scope="col">Chủ đề</th><th scope="col">Lượt</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>28</td></tr>
  </tbody>
</table>
```

```js
const nutTai = document.querySelector("#tai-lai");
const trangThai = document.querySelector("#trang-thai");

nutTai.addEventListener("click", () => {
  // Ví dụ minh họa: ứng dụng thật cần cập nhật bảng và
  // vẽ lại biểu đồ từ cùng nguồn dữ liệu đã xác thực.
  trangThai.textContent = "Đã yêu cầu cập nhật số liệu.";
});
```

Đoạn JavaScript trên chỉ minh họa **cách thông báo một thao tác**; nó **không thực hiện tải dữ liệu hoặc vẽ biểu đồ**. Không báo “Cập nhật thành công” nếu chưa có kết quả từ tác vụ thực.

Với ứng dụng thật, hãy cập nhật bảng và thông báo dựa trên dữ liệu mới, rồi vẽ lại canvas. Không đưa hàng trăm giá trị thay đổi vào vùng live region mỗi lần render; tóm tắt điều thay đổi và cung cấp bảng để tra cứu chi tiết.

## 13. Thông tin thay thế khi hình có nhiều lớp ý nghĩa

Không phải mọi biểu đồ đều chỉ có vài giá trị.

### Biểu đồ cột

Cần truyền đạt:

- Tên từng nhóm.
- Giá trị từng nhóm.
- Đơn vị.
- Điểm so sánh hoặc xu hướng quan trọng.

Đối với số liệu nhiều nhóm, cung cấp bảng tương ứng và câu tóm tắt.

### Biểu đồ đường

Ngoài số liệu tại các mốc, người đọc có thể cần biết xu hướng tăng/giảm hoặc điểm thay đổi đột ngột. Một câu như “Số lượt tăng từ 10 vào tháng 1 lên 30 vào tháng 4, giảm nhẹ ở tháng 3” nên **phản ánh đúng dữ liệu thực**; không bịa xu hướng chỉ để bổ sung văn bản.

### Sơ đồ cây hoặc luồng

Đối với sơ đồ cây DOM, hãy diễn đạt **quan hệ cha – con** bằng danh sách lồng nhau hoặc văn bản:

```html
<section aria-labelledby="cau-truc-dom">
  <h2 id="cau-truc-dom">Cấu trúc trong sơ đồ DOM</h2>
  <ul>
    <li>
      html
      <ul>
        <li>head: chứa siêu dữ liệu</li>
        <li>
          body: chứa nội dung trang
          <ul>
            <li>main</li>
            <li>footer</li>
          </ul>
        </li>
      </ul>
    </li>
  </ul>
</section>
```

Cấu trúc danh sách lồng nhau này truyền đạt mối quan hệ mà các đường nối trong hình đang biểu diễn. Không chỉ mô tả “có các khối và mũi tên” nếu điều cần hiểu là **khối nào dẫn đến hoặc nằm trong khối nào**.

### Hình thể hiện trạng thái bằng màu

Đừng chỉ dùng màu để phân biệt “đạt” và “chưa đạt”. Kèm theo nhãn, ký hiệu hoặc văn bản có ý nghĩa:

```html
<ul>
  <li>HTML: Đạt yêu cầu</li>
  <li>CSS: Cần ôn tập</li>
  <li>JavaScript: Chưa hoàn thành</li>
</ul>
```

Nếu hình vẽ dùng màu đỏ hoặc xanh, danh sách văn bản vẫn cung cấp ý nghĩa tương đương cho người không phân biệt được màu hoặc không thấy canvas.

## 14. Hình tương tác: mô tả thôi chưa đủ

Một công cụ vẽ sơ đồ có thể cho phép kéo nút, nối đường, xóa nút và lưu kết quả. Cung cấp câu “Đây là công cụ vẽ sơ đồ” chưa phải phương án thay thế cho người không thể kéo chuột.

Để có chức năng tương đương, hãy xác định **những tác vụ người dùng cần thực hiện**:

| Tác vụ trong canvas | Phương án tương tác có thể triển khai bằng HTML |
| --- | --- |
| Thêm nút vào sơ đồ | Nút “Thêm nút” và biểu mẫu nhập tên |
| Chọn một nút trong hình | Danh sách hoặc `select` để chọn theo tên |
| Đổi tên nút | Trường `input` có `label` rõ ràng |
| Nối hai nút | Hai danh sách chọn nguồn/đích và nút “Tạo liên kết” |
| Xóa một nút | Nút xóa có xác nhận khi phù hợp |
| Xem cấu trúc hiện tại | Danh sách lồng nhau hoặc bảng cạnh/quan hệ |
| Lưu sơ đồ | Biểu mẫu hoặc nút lưu có thông báo kết quả |

Điều khiển nên đồng bộ với cấu trúc dữ liệu đang được vẽ. Trạng thái và kết quả quan trọng phải xuất hiện dưới dạng văn bản hoặc DOM có ngữ nghĩa. Với ứng dụng phức tạp, cần thiết kế cụ thể mô hình bàn phím, quản lý tiêu điểm, hướng dẫn sử dụng và đánh giá với người dùng công nghệ hỗ trợ.

**Không có một thuộc tính `aria-*` nào có thể tự động biến mọi nét vẽ thành một giao diện bàn phím đầy đủ.**

### Ví dụ thao tác chọn nút bằng biểu mẫu

```html
<form action="/so-do/doi-ten" method="post">
  <label for="nut-so-do">Nút cần đổi tên</label>
  <select id="nut-so-do" name="nodeId">
    <option value="head">head</option>
    <option value="body">body</option>
    <option value="main">main</option>
  </select>

  <label for="ten-moi">Tên mới</label>
  <input id="ten-moi" name="newName" required>

  <button type="submit">Lưu tên nút</button>
</form>
```

Đoạn này minh họa một **phương án điều khiển có ngữ nghĩa**. Nó chỉ hoạt động thật nếu máy chủ có tuyến `/so-do/doi-ten`, xác thực dữ liệu và trả về trạng thái cập nhật. Khi đó canvas có thể là cách xem bổ sung, không phải cách duy nhất để thao tác.

## 15. Fallback content và hỗ trợ trợ năng không phải cùng một bảo đảm

Đây là những nhận định nên tránh:

- “Đã viết chữ trong `<canvas>` thì người dùng luôn thấy nó khi JavaScript bị tắt.” **Sai** với trình duyệt hỗ trợ canvas.
- “Có `aria-label` là đủ cho một biểu đồ nhiều giá trị.” **Không đủ** nếu cần dữ liệu chi tiết.
- “Gắn `role="img"` là biến các vùng nhấp thành nút có thể dùng bằng bàn phím.” **Sai**.
- “`fillText()` tạo ra văn bản thật để trình đọc màn hình đọc theo từng chữ.” **Sai**; đó là vẽ điểm ảnh.
- “Đã có bảng dưới canvas nên không cần kiểm tra việc đồng bộ dữ liệu.” **Sai**; bảng và hình có thể khác nhau nếu ứng dụng cập nhật riêng.
- “Canvas vẽ được tức là API đầy đủ và tài nguyên đã tải.” **Không chắc**; script, font, ảnh nền hoặc các dữ liệu phục vụ vẽ có thể còn lỗi.

Nếu không chắc fallback được ánh xạ ra sao trong một trình duyệt, phương án bền vững là **cung cấp HTML tương đương thực sự ở ngoài canvas và kiểm thử trên các môi trường mục tiêu**.

## 16. Lỗi thường gặp và cách sửa

### Lỗi 1: Chỉ có canvas trống khi tắt JavaScript

```html
<!-- Người dùng không nhận được dữ liệu nếu script không chạy -->
<canvas id="bieu-do" width="600" height="300"></canvas>
```

**Sửa:** đặt dữ liệu thành bảng hoặc đoạn mô tả hiển thị trong HTML, chỉ hiện biểu đồ sau khi vẽ thành công.

```html
<p>HTML: 28 lượt; CSS: 20 lượt; JavaScript: 14 lượt.</p>
<canvas id="bieu-do" width="600" height="300" hidden>
  Xem số liệu trong đoạn văn phía trên.
</canvas>
```

### Lỗi 2: Tưởng văn bản trong canvas tự hiện khi script lỗi

```html
<!-- Không đủ làm phương án dự phòng khi JS lỗi ở trình duyệt hỗ trợ canvas -->
<canvas width="600" height="300">
  <p>Đây là số liệu quan trọng.</p>
</canvas>
```

**Sửa:** đưa nội dung quan trọng ra **ngoài** canvas, ví dụ:

```html
<canvas width="600" height="300">
  Biểu đồ không khả dụng khi canvas không được hỗ trợ.
</canvas>
<p>HTML có 28 lượt, CSS có 20 lượt, JavaScript có 14 lượt.</p>
```

### Lỗi 3: Gắn `alt` lên `canvas` như lên `img`

```html
<!-- Không dùng alt như phương án thay thế chuẩn cho canvas -->
<canvas alt="Biểu đồ tiến độ" width="600" height="300"></canvas>
```

**Sửa:** cân nhắc `aria-label` hoặc `aria-labelledby` cho đồ họa, mô tả hoặc bảng dữ liệu bên ngoài và fallback bên trong theo mục đích. `alt` là thuộc tính quen thuộc của `img`, không phải cơ chế văn bản thay thế của `canvas`.

### Lỗi 4: Chỉ phân biệt trạng thái bằng màu

```js
// Người xem chỉ được biết màu xanh/đỏ, thiếu tên trạng thái.
context.fillStyle = "#008000";
context.fillRect(0, 0, 100, 40);
```

**Sửa:** ghi rõ trạng thái bên ngoài vùng vẽ, chẳng hạn `<p>Trạng thái: Đạt yêu cầu.</p>`. Nếu cần, vẽ cả nhãn trong hình và bảo đảm tương phản phù hợp; không chỉ dựa vào màu.

### Lỗi 5: Nhầm kích thước CSS với bitmap

```html
<!-- Bitmap mặc định có thể chỉ 300×150 dù CSS là 900×450 -->
<canvas style="width:900px;height:450px"></canvas>
```

**Sửa:** khai báo kích thước bitmap theo nhu cầu thực, ví dụ `width="900" height="450"`, rồi dùng CSS cho bố cục và cơ chế redraw khi kích thước thay đổi.

### Lỗi 6: Tạo nút bằng nét vẽ nhưng không có thao tác bằng bàn phím

Một hình chữ nhật được vẽ và xử lý click không tự có tên, tiêu điểm, ngữ nghĩa nút hoặc thao tác Enter/Space. **Sửa:** dùng `button` hoặc `a` HTML thật, hoặc triển khai phương án bàn phím và trợ năng được kiểm thử đầy đủ cho tương tác phức tạp.

### Lỗi 7: Xóa bảng ngay khi canvas xuất hiện

```js
// Không nên làm nếu biểu đồ không truyền đạt dữ liệu tương đương cho tất cả.
document.querySelector("#bang-so-lieu").remove();
```

**Sửa:** giữ bảng hoặc một phương án tra cứu dữ liệu có ngữ nghĩa phù hợp. Canvas có thể là biểu diễn bổ sung, không nên tự động làm mất nguồn thông tin truy cập được.

### Lỗi 8: Bảng và canvas được cập nhật từ hai nguồn khác nhau

Một script vẽ HTML 28 lượt còn bảng viết CSS 28 lượt dễ khiến người đọc nhận thông tin mâu thuẫn. **Sửa:** tạo dữ liệu chuẩn, render bảng và biểu đồ từ cùng nguồn; kiểm tra cả hai sau khi dữ liệu thay đổi.

### Lỗi 9: Chỉ kiểm tra bằng mắt trên máy của người phát triển

Trang có thể trông đúng khi script hoạt động và mạng nhanh, nhưng vẫn không dùng được bằng bàn phím, trình đọc màn hình hoặc khi script lỗi. **Sửa:** kiểm tra nhiều phương án sử dụng và tình huống tải thất bại theo quy trình ở phần tiếp theo.

## 17. Kiểm thử khả năng tiếp cận và phục hồi

Hãy kiểm tra tối thiểu:

1. **Tắt JavaScript:** dữ liệu chính có còn được trình bày bằng HTML? Canvas có để lại một khoảng trống khó hiểu không?
2. **Thử `getContext("2d")` không khả dụng:** ứng dụng có che mất bảng hay không?
3. **Dùng bàn phím:** mọi tác vụ quan trọng có thể thực hiện qua phần tử HTML đúng ngữ nghĩa hoặc cơ chế thay thế phù hợp không?
4. **Dùng công nghệ hỗ trợ:** canvas có tên và mô tả đúng vai trò; bảng có `caption`, `th` và quan hệ hàng/cột rõ không?
5. **Ẩn hoặc làm lỗi tài nguyên ảnh/font:** nội dung cốt lõi có còn đọc được mà không cần hình nền hay chữ vẽ bằng canvas không?
6. **Kiểm tra chiều rộng màn hình nhỏ:** canvas có tràn bố cục không? Nếu co giãn, chữ vẽ trên canvas có quá nhỏ không?
7. **Kiểm tra màu và tương phản:** thông tin có bị phụ thuộc hoàn toàn vào một sắc màu không?
8. **Kiểm tra cập nhật dữ liệu:** đoạn tóm tắt, bảng và hình có còn nhất quán sau thao tác không?
9. **Kiểm tra nhiều mức zoom:** nội dung HTML có thể phóng to; chữ trong canvas có còn đọc được hay cần thiết kế biểu diễn khác?
10. **Kiểm tra tiêu điểm:** không đặt tiêu điểm vào canvas một cách vô nghĩa nếu nó không tương tác; các nút thật cần dấu hiệu focus rõ.
11. **Kiểm tra tính đúng của mô tả:** một câu `aria-label` cũ không được tiếp tục mô tả số liệu đã thay đổi.
12. **Kiểm tra cấu trúc trang:** canvas nên có bối cảnh trong `figure` hoặc `section` khi phù hợp, không thay thế các heading thiết yếu.

### Những tiêu chí khả năng tiếp cận liên quan

Tùy loại nội dung, các tiêu chí trong WCAG 2.2 có thể đặc biệt quan trọng:

| Tiêu chí | Liên hệ với Canvas |
| --- | --- |
| **1.1.1 Non-text Content** | Nội dung phi văn bản cần phương án thay thế phù hợp với mục đích. |
| **1.3.1 Info and Relationships** | Quan hệ giữa các phần tử và dữ liệu không nên chỉ tồn tại dưới dạng điểm ảnh. |
| **1.4.1 Use of Color** | Không dùng màu làm phương tiện duy nhất truyền đạt thông tin. |
| **2.1.1 Keyboard** | Chức năng tương tác cần vận hành bằng bàn phím, theo các ngoại lệ của tiêu chí. |
| **2.4.7 Focus Visible** | Điều khiển có tiêu điểm cần dấu hiệu nhận biết phù hợp. |
| **4.1.2 Name, Role, Value** | Giao diện tương tác cần tên, vai trò và trạng thái có thể xác định bằng chương trình. |

Không nên đánh đồng việc có một `aria-label` với việc “đạt WCAG”. Mức đáp ứng phụ thuộc **nội dung, chức năng, phương án thay thế và kết quả kiểm thử thực tế**.

## 18. Thực hành: sửa biểu đồ tiến độ chỉ có hình vẽ

**Bối cảnh:** Một trang quản lý khóa học chỉ vẽ biểu đồ trên `canvas`. Dữ liệu thực là:

| Chủ đề | Số lượt hoàn thành |
| --- | ---: |
| HTML | 28 |
| CSS | 20 |
| JavaScript | 14 |

Mã ban đầu:

```html
<main>
  <h1>Tiến độ khóa học</h1>
  <canvas id="chart"></canvas>
</main>

<script>
  const chart = document.querySelector("#chart");
  const ctx = chart.getContext("2d");

  ctx.fillStyle = "blue";
  ctx.fillRect(20, 20, 60, 84);
  ctx.fillRect(110, 44, 60, 60);
  ctx.fillRect(200, 62, 60, 42);
</script>
```

Các cột được vẽ nhưng không có nhãn, đơn vị và nội dung thay thế; script còn có thể lỗi khi `ctx` không tồn tại.

**Yêu cầu:**

1. Giữ tiêu đề trang và bổ sung **tóm tắt bằng văn bản** về số liệu.
2. Tạo `table` có `caption`, tiêu đề hàng/cột và ba giá trị như đề.
3. Đặt tên cho canvas và liên kết tới phần mô tả.
4. Khai báo `width` và `height` có giá trị, không chỉ dựa vào kích thước CSS.
5. Ẩn canvas ban đầu, chỉ hiện khi context và dữ liệu sẵn sàng.
6. Dùng các giá trị bảng để vẽ cột, tránh duy trì hai bộ số khác nhau.
7. Nêu một phương án điều hướng bằng HTML thật nếu muốn người học mở trang chủ đề khi chọn một cột.

<details>
<summary>Đáp án gợi ý</summary>

```html
<main>
  <h1>Tiến độ khóa học</h1>

  <p id="mo-ta">
    HTML có 28 lượt hoàn thành, CSS có 20 lượt,
    JavaScript có 14 lượt. HTML có nhiều lượt nhất.
  </p>

  <figure>
    <canvas id="chart"
            width="600"
            height="300"
            role="img"
            aria-label="Biểu đồ cột lượt hoàn thành theo chủ đề"
            aria-describedby="mo-ta"
            hidden>
      Trình duyệt không hỗ trợ biểu đồ canvas.
      Xem dữ liệu trong bảng.
    </canvas>
    <figcaption>Số lượt hoàn thành theo chủ đề</figcaption>
  </figure>

  <table id="data-table">
    <caption>Dữ liệu lượt hoàn thành</caption>
    <thead>
      <tr>
        <th scope="col">Chủ đề</th>
        <th scope="col">Số lượt</th>
      </tr>
    </thead>
    <tbody>
      <tr><th scope="row">HTML</th><td>28</td></tr>
      <tr><th scope="row">CSS</th><td>20</td></tr>
      <tr><th scope="row">JavaScript</th><td>14</td></tr>
    </tbody>
  </table>

  <nav aria-label="Chủ đề học tập">
    <ul>
      <li><a href="/khoa-hoc/html">Học HTML</a></li>
      <li><a href="/khoa-hoc/css">Học CSS</a></li>
      <li><a href="/khoa-hoc/javascript">Học JavaScript</a></li>
    </ul>
  </nav>
</main>

<script>
  const chart = document.querySelector("#chart");
  const ctx = chart.getContext("2d");

  if (ctx) {
    const rows = document.querySelectorAll("#data-table tbody tr");

    const items = Array.from(rows, (row) => ({
      label: row.cells[0].textContent.trim(),
      value: Number(row.cells[1].textContent.trim())
    }));

    if (items.length === 3 && items.every((item) =>
      Number.isFinite(item.value) && item.value >= 0
    )) {
      ctx.font = "16px sans-serif";

      items.forEach((item, index) => {
        const x = 80 + index * 160;
        const h = item.value * 6;

        ctx.fillStyle = "#2459a4";
        ctx.fillRect(x, 230 - h, 100, h);

        ctx.fillStyle = "#17212b";
        ctx.fillText(item.label, x, 255);
        ctx.fillText(item.value + " lượt", x, 230 - h - 10);
      });

      chart.hidden = false;
    }
  }
</script>
```

**Giải thích:**

- Bảng và đoạn tóm tắt là HTML thực, có mặt ngay cả khi JavaScript không hoạt động.
- Canvas đóng vai trò **hình minh họa**, không phải nguồn duy nhất của thông tin.
- Các cột được tạo từ giá trị bảng; số liệu không bị sao chép cứng vào nhiều nơi.
- `hidden` giữ vùng vẽ trống khỏi bố cục cho tới khi vẽ thành công.
- `role="img"` phù hợp vì canvas này chỉ là hình tĩnh, còn các liên kết chủ đề thật nằm trong `nav`.
- Liên kết `href` là phương án truy cập chủ đề bằng bàn phím và không cần script.
- Giới hạn `value * 6` chỉ phục vụ bộ số nhỏ của bài thực hành; ứng dụng thật cần thang đo tổng quát và xử lý lỗi dữ liệu.

Các URL chủ đề là đường dẫn minh họa: khi triển khai phải tạo trang tương ứng.

</details>

## 19. Câu hỏi tự kiểm tra

1. Vì sao `fillText("HTML", x, y)` không tạo ra một heading, một đoạn văn hay một liên kết HTML?
2. Tại sao fallback content ở trong `canvas` **không đủ** để xử lý tình huống JavaScript bị tắt trong trình duyệt hiện đại?
3. Biểu đồ có năm cột số liệu nên dùng `aria-label` một dòng hay thêm bảng HTML? Vì sao?
4. Khi nào `role="img"` phù hợp, và tại sao nó không phải giải pháp cho một canvas có nhiều nút được vẽ?
5. Điều gì có thể xảy ra nếu CSS đặt canvas rộng 900px nhưng thuộc tính bitmap để mặc định 300 × 150?
6. Vì sao một biểu đồ chỉ dùng đỏ và xanh để thông báo trạng thái chưa đủ?
7. Nếu người dùng bấm nút “Cập nhật”, làm thế nào để dữ liệu HTML, hình vẽ và thông báo trạng thái không mâu thuẫn?
8. Với một sơ đồ cây DOM, bạn có thể dùng HTML gì để truyền đạt quan hệ cha – con mà không cần nhìn hình?
9. Canvas có nên là lựa chọn mặc định để tạo mọi biểu tượng tĩnh không? Vì sao?
10. Khi JavaScript lỗi, người dùng còn cần thực hiện được tác vụ cốt lõi nào trong bài thực hành?

**Gợi ý:** Câu trả lời tốt không chỉ nhắc tên một thuộc tính ARIA, mà giải thích rõ **thông tin nào phải hiện diện trong HTML** và **ai cần sử dụng nó**.

## 20. Ghi nhớ

- `<canvas>` là bề mặt vẽ: **nét, chữ và hình tạo bằng API Canvas không tự trở thành các nút DOM mang ngữ nghĩa**.
- Fallback content đặt trong `canvas` hữu ích trong một số trường hợp, nhưng **không tự hiện lên khi trình duyệt hỗ trợ canvas mà JavaScript bị lỗi**.
- Với hình tĩnh đơn giản, đặt tên và mô tả dễ tiếp cận phù hợp. Với dữ liệu phức tạp, cung cấp **bảng, danh sách hoặc văn bản tương đương** bên ngoài canvas.
- Với nội dung tương tác, không chỉ cung cấp mô tả: phải có **chức năng tương đương**, thường qua `a`, `button`, `form` và điều khiển HTML có ngữ nghĩa.
- `width`/`height` trên canvas xác định bitmap và tọa độ vẽ; kích thước hiển thị CSS là khái niệm khác.
- Giữ nội dung chính trong HTML trước, sau đó thêm canvas như một **nâng cấp tùy chọn**. Nếu script hoặc tài nguyên tải thất bại, người dùng vẫn có dữ liệu và hành động thiết yếu.
- Kiểm tra bằng bàn phím, công nghệ hỗ trợ, viewport nhỏ và tình huống lỗi; **một thuộc tính ARIA không tự bảo đảm toàn bộ khả năng tiếp cận**.

**Tài liệu tham khảo:** [HTML Living Standard – The canvas element](https://html.spec.whatwg.org/multipage/canvas.html#the-canvas-element), [MDN – Canvas element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/canvas), [MDN – Canvas accessibility](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API/Tutorial/Basic_usage#fallback_content), [W3C WAI – Images Tutorial](https://www.w3.org/WAI/tutorials/images/), [WCAG 2.2](https://www.w3.org/TR/WCAG22/).
