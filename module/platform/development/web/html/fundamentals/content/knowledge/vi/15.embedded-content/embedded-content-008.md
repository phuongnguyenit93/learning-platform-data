# SVG và MathML trong HTML ở mức cấu trúc tài liệu

Một trang học kỹ thuật có thể cần hiển thị **sơ đồ bằng hình vector** hoặc **biểu thức toán học**. Nếu chuyển mọi nội dung thành ảnh chụp, người dùng có thể gặp khó khăn khi phóng to, tìm kiếm, sao chép, đọc bằng công nghệ hỗ trợ hoặc truy cập khi ảnh không tải được.

HTML cho phép tích hợp trực tiếp hai ngôn ngữ đánh dấu chuyên biệt vào cây tài liệu:

- **SVG** (*Scalable Vector Graphics*): mô tả hình vẽ vector như đường, hình chữ nhật, chữ và nhóm phần tử.
- **MathML** (*Mathematical Markup Language*): mô tả **cấu trúc biểu thức toán học** như phân số, số mũ, căn thức và quan hệ giữa các toán hạng.

Trong chương **Nội dung nhúng** của học phần **WEB_HTML**, bài này tập trung vào cách đặt SVG và MathML **trực tiếp trong tài liệu HTML**, cách trình duyệt phân tích chúng thành các nút DOM thuộc không gian tên khác nhau, cách bảo toàn ngữ nghĩa và khả năng tiếp cận, cũng như những phương án dự phòng khi CSS, JavaScript hoặc tài nguyên bên ngoài tải chậm hoặc gặp lỗi.

Đây là bài học về **cấu trúc tài liệu**, không phải khóa vẽ SVG nâng cao hay hệ thống sắp chữ toán học chuyên sâu.

## 1. Khi nào chọn SVG, MathML hoặc HTML thông thường?

| Nhu cầu | Cấu trúc phù hợp | Vì sao |
| --- | --- | --- |
| Đoạn văn, tiêu đề, liên kết, biểu mẫu | Phần tử HTML như `p`, `h1`, `a`, `form` | Diễn đạt ngữ nghĩa và tương tác web thông thường |
| Biểu tượng, sơ đồ, hình vector cần phóng to | `svg` với các hình và đường vector | Đồ họa theo tọa độ, có thể co giãn mà không phụ thuộc một ảnh bitmap cố định |
| Công thức như phân số hoặc lũy thừa | `math` với các phần tử MathML | Giữ cấu trúc toán học thay vì chỉ mô phỏng bằng ký tự hay CSS |
| Số liệu cần so sánh chính xác | Bảng HTML `table`, có thể kèm SVG biểu đồ | Bảng giữ dữ liệu trực tiếp; biểu đồ hỗ trợ nhìn xu hướng |
| Một ảnh chụp hoặc hình minh họa đã có sẵn | `img` với `alt` phù hợp | Đúng mục đích hơn khi không cần chỉnh sửa hay tương tác từng thành phần vector |

**Nguyên tắc:** chọn phần tử theo **ý nghĩa nội dung**. Một dấu cộng giữa hai số trong công thức có thể nằm trong MathML, nhưng câu “Nhấn nút cộng” vẫn là văn bản HTML bình thường. Một sơ đồ vector có thể dùng SVG, nhưng menu điều hướng của trang vẫn nên dùng `nav` và các liên kết HTML thực sự.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đặt SVG và MathML inline bên trong `body` của tài liệu `text/html`.
2. Giải thích vì sao `svg` và `math` tạo **những không gian tên DOM khác nhau** mặc dù được viết chung trong một tệp HTML.
3. Dùng các phần tử SVG cơ bản như `title`, `desc`, `rect`, `circle`, `path`, `text` và `g` đúng cấu trúc.
4. Dùng MathML cơ bản như `mi`, `mn`, `mo`, `mrow`, `mfrac`, `msup` và `msqrt` để thể hiện công thức có quan hệ rõ ràng.
5. Thiết kế tên, mô tả và nội dung tương đương để người dùng công nghệ hỗ trợ vẫn hiểu hình/công thức.
6. Phân biệt SVG inline với SVG tải qua `img` hoặc `object`; kiểm tra khả năng chịu lỗi và an toàn khi dữ liệu được sinh động.

## 2. HTML chứa SVG và MathML như thế nào?

Một trang đơn giản có thể chứa cả ba kiểu nội dung:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ví dụ SVG và MathML</title>
</head>
<body>
  <main>
    <h1>Hình và công thức</h1>

    <h2>Biểu tượng vector</h2>
    <svg viewBox="0 0 100 100" width="100" height="100"
         role="img" aria-labelledby="symbol-title">
      <title id="symbol-title">Một hình tròn</title>
      <circle cx="50" cy="50" r="35" fill="#3567a8"></circle>
    </svg>

    <h2>Biểu thức toán học</h2>
    <p>
      Diện tích hình vuông có cạnh a là
      <math>
        <mrow>
          <mi>S</mi>
          <mo>=</mo>
          <msup>
            <mi>a</mi>
            <mn>2</mn>
          </msup>
        </mrow>
      </math>.
    </p>
  </main>
</body>
</html>
```

Tài liệu trên vẫn có cấu trúc HTML quen thuộc: `html` → `head`, `body` → `main`. SVG và MathML chỉ chiếm các vị trí cần đồ họa hoặc toán học trong nội dung.

Khi trình duyệt đọc tài liệu dưới dạng **HTML** (thường được máy chủ gửi với `Content-Type: text/html`), trình phân tích HTML nhận biết thẻ `<svg>` và `<math>` để chuyển sang quy tắc xử lý **nội dung thuộc ngôn ngữ khác** (*foreign content*). Kết quả không phải là các `div` giả dạng hình hoặc công thức, mà là các phần tử SVG/MathML thực sự trong DOM.

### 2.1. Không gian tên (*namespace*) là gì?

Trong DOM, mỗi phần tử có thể có `namespaceURI` xác định nó thuộc hệ phần tử nào:

| Loại phần tử | Namespace URI |
| --- | --- |
| HTML như `main`, `p` | `http://www.w3.org/1999/xhtml` |
| SVG như `svg`, `circle` | `http://www.w3.org/2000/svg` |
| MathML như `math`, `mfrac` | `http://www.w3.org/1998/Math/MathML` |

Bạn có thể kiểm tra ngay trong Console:

```js
const main = document.querySelector("main");
const svg = document.querySelector("svg");
const circle = document.querySelector("svg circle");
const math = document.querySelector("math");
const fraction = document.querySelector("math mfrac");

console.log(main?.namespaceURI);     // HTML namespace
console.log(svg?.namespaceURI);      // SVG namespace
console.log(circle?.namespaceURI);   // SVG namespace
console.log(math?.namespaceURI);     // MathML namespace
console.log(fraction?.namespaceURI); // MathML namespace nếu có mfrac
```

Ở ví dụ HTML trên chưa có `mfrac` nên dòng cuối cho `undefined`; hãy thay công thức bằng một phân số để kiểm tra giá trị MathML thực tế. Điều này minh họa hai việc khác nhau: **sự tồn tại của phần tử** và **namespace của phần tử đó**.

### 2.2. Có cần khai báo `xmlns` khi nhúng inline?

Với tài liệu được phân tích theo **HTML syntax**, bạn thường viết trực tiếp:

```html
<svg viewBox="0 0 100 100">...</svg>
<math><mi>x</mi></math>
```

Trình phân tích HTML nhận biết `svg` và `math` để tạo phần tử trong namespace tương ứng; bạn **không bắt buộc phải viết `xmlns`** cho hai phần tử này trong tình huống đó.

Nếu tài liệu được xử lý theo **XML syntax** (ví dụ SVG độc lập dưới dạng XML hoặc XHTML được phục vụ như XML), các quy tắc namespace và cú pháp XML được áp dụng: khi ấy cần khai báo namespace đúng nơi và viết cú pháp XML hợp lệ. Không nên suy luận rằng mọi quy tắc rút gọn quen thuộc của HTML đều hợp lệ nguyên xi trong XML.

### 2.3. Dùng tên thuộc tính đúng chữ hoa/chữ thường

Trong SVG, tên `viewBox` có chữ **B** viết hoa:

```html
<svg viewBox="0 0 200 100">
  <rect x="0" y="0" width="200" height="100" fill="#bfdcff"></rect>
</svg>
```

Không nên tự đổi thành `viewbox` trong mã nguồn sinh ra qua API DOM rồi mặc định nó tương đương ở mọi ngữ cảnh. Trình phân tích HTML có những cơ chế điều chỉnh tên thuộc tính SVG, nhưng khi tạo/chỉnh sửa bằng JavaScript và khi dùng XML, **cách viết đúng là `viewBox`**.

Đây là một khác biệt quan trọng giữa “trông giống mã HTML” và “đúng cấu trúc của ngôn ngữ được nhúng”.

## 3. Cấu trúc cơ bản của SVG inline

SVG được mô tả bằng các phần tử theo hệ tọa độ.

```html
<svg viewBox="0 0 320 160" width="320" height="160"
     role="img" aria-labelledby="diagram-title"
     aria-describedby="diagram-desc">
  <title id="diagram-title">Hai bước trong quy trình</title>
  <desc id="diagram-desc">
    Bước đọc HTML ở bên trái dẫn tới bước tạo DOM ở bên phải.
  </desc>

  <rect x="10" y="45" width="110" height="60"
        rx="8" fill="#dceafa" stroke="#163b66"></rect>
  <text x="65" y="81" text-anchor="middle">Đọc HTML</text>

  <path d="M 130 75 H 190" stroke="#163b66"
        stroke-width="3" fill="none"></path>
  <path d="M 180 66 L 194 75 L 180 84"
        stroke="#163b66" stroke-width="3" fill="none"></path>

  <rect x="200" y="45" width="110" height="60"
        rx="8" fill="#dceafa" stroke="#163b66"></rect>
  <text x="255" y="81" text-anchor="middle">Tạo DOM</text>
</svg>
```

Phần tử và thuộc tính chính:

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| `svg` | Phần tử gốc của hình vector nhúng | `<svg viewBox="...">` |
| `viewBox` | Xác định vùng tọa độ logic, theo thứ tự x, y, rộng, cao | `viewBox="0 0 320 160"` |
| `rect` | Hình chữ nhật | `x`, `y`, `width`, `height`, `rx` |
| `circle` | Hình tròn | `cx`, `cy`, `r` |
| `path` | Đường vẽ dựa trên các lệnh trong `d` | `M`, `L`, `H` ... |
| `text` | Văn bản được vẽ trong SVG | `x`, `y`, `text-anchor` |
| `g` | Gom nhiều phần tử đồ họa thành nhóm | `<g> ... </g>` |
| `title`, `desc` bên trong SVG | Tên và mô tả cho nội dung SVG | Kết hợp với ARIA khi cần |
| `fill`, `stroke` | Màu nền hình và đường viền | `fill="#dceafa"`, `stroke="#163b66"` |

Cặp `<title>` và `<desc>` trong SVG **không phải** `<title>` trong `head` của HTML. Một phần tử đặt tên **hình vector**, phần tử kia đặt tên **toàn tài liệu** ở tab trình duyệt.

### 3.1. SVG có thể nhóm phần tử

```html
<svg viewBox="0 0 180 90" width="180" height="90"
     role="img" aria-label="Biểu tượng một thư mục">
  <g fill="#e8d17a" stroke="#6d5500">
    <rect x="20" y="25" width="140" height="50" rx="6"></rect>
    <rect x="20" y="15" width="60" height="18" rx="3"></rect>
  </g>
</svg>
```

`g` tạo nhóm đồ họa để có thể chia sẻ thuộc tính hoặc biến đổi. Nhưng việc nhóm hình trong SVG **không tương đương** tạo `section`, `article` hay landmark `main` trong HTML. Nếu hình nằm trong một bài viết, cấu trúc bài vẫn nên được diễn đạt bằng heading và phần tử HTML phù hợp.

### 3.2. `viewBox` và kích thước hiển thị

`viewBox="0 0 320 160"` đặt hệ tọa độ logic rộng 320, cao 160. Còn `width="320" height="160"` trên phần tử `svg` mô tả kích thước hiển thị mặc định.

Nếu SVG được hiển thị nhỏ hơn nhưng vẫn giữ tỷ lệ khung nhìn, các hình bên trong có thể co theo hệ tọa độ vector. Đây là ưu điểm lớn so với việc phải tự tính lại từng pixel của ảnh bitmap.

Một cách viết responsive:

```html
<svg class="diagram" viewBox="0 0 320 160"
     width="320" height="160"
     role="img" aria-label="Sơ đồ hai bước">
  <rect x="10" y="20" width="140" height="120" fill="#dceafa"></rect>
  <rect x="170" y="20" width="140" height="120" fill="#bfe1c7"></rect>
</svg>
```

```css
.diagram {
  display: block;
  max-width: 100%;
  height: auto;
}
```

Đối với SVG có tỷ lệ xác định, cách này thường giúp hình thu nhỏ theo vùng chứa. Tuy nhiên, **co giãn hình không bảo đảm chữ bên trong vẫn đủ lớn để đọc**. Nếu một sơ đồ có hàng chục nhãn dài, cần thiết kế lại cho màn hình hẹp hoặc cung cấp dạng văn bản tương đương.

## 4. Khả năng tiếp cận của SVG: hiểu hình trước khi tô màu

### 4.1. Hình mang thông tin cần tên và mô tả

SVG biểu diễn sơ đồ có nội dung nên được đặt tên:

```html
<svg
  viewBox="0 0 300 120"
  width="300" height="120"
  role="img"
  aria-labelledby="svg-process-title"
  aria-describedby="svg-process-desc">

  <title id="svg-process-title">
    Quy trình xử lý tài liệu
  </title>
  <desc id="svg-process-desc">
    Mã HTML được trình duyệt phân tích để tạo cây DOM.
  </desc>

  <rect x="10" y="25" width="115" height="70"
        fill="#dceafa" stroke="#163b66"></rect>
  <text x="67" y="65" text-anchor="middle">HTML</text>

  <path d="M 135 60 H 170" stroke="#163b66"
        stroke-width="3"></path>

  <rect x="180" y="25" width="110" height="70"
        fill="#dceafa" stroke="#163b66"></rect>
  <text x="235" y="65" text-anchor="middle">DOM</text>
</svg>
```

- `role="img"` giúp biểu diễn sơ đồ như một hình có tên, thay vì buộc người dùng đi qua mọi nét vẽ trang trí.
- `aria-labelledby` tham chiếu phần tử `title` trong SVG để cung cấp **tên có thể truy cập**.
- `aria-describedby` tham chiếu phần tử `desc` để cung cấp **mô tả bổ sung**.
- ID phải tồn tại và không trùng với ID khác trong tài liệu.

Cách một công nghệ hỗ trợ công bố `title` và `desc` còn phụ thuộc trình duyệt/trình đọc màn hình; không nên chỉ nhìn mã rồi khẳng định mọi người sẽ nghe đúng một câu cố định. Hãy kiểm tra trong accessibility tree và bằng công nghệ hỗ trợ mục tiêu.

### 4.2. SVG chỉ để trang trí thì sao?

Một đường lượn sóng hoặc biểu tượng trang trí đặt cạnh tiêu đề có thể không bổ sung thông tin. Khi đó, không nên tạo một thông báo hình ảnh vô ích:

```html
<h2>
  <svg viewBox="0 0 24 24" width="20" height="20"
       aria-hidden="true" focusable="false">
    <circle cx="12" cy="12" r="8" fill="#3567a8"></circle>
  </svg>
  Bài học mới
</h2>
```

`aria-hidden="true"` loại phần đồ họa trang trí khỏi cách công bố của công nghệ hỗ trợ; văn bản **“Bài học mới”** vẫn truyền đạt thông tin. Thuộc tính `focusable="false"` có thể giúp xử lý một số môi trường triển khai SVG, nhưng không thay thế việc kiểm tra focus.

**Không dùng `aria-hidden="true"` trên SVG có chứa liên kết/nút thực sự cần thao tác**, hoặc trên hình là nguồn thông tin duy nhất, vì như vậy có thể làm người dùng công nghệ hỗ trợ mất nội dung.

### 4.3. Biểu tượng trong nút: hành động thuộc về HTML

Nếu một hình SVG biểu thị hành động “Tìm kiếm”, nút thao tác nên là phần tử HTML:

```html
<button type="submit">
  <svg viewBox="0 0 24 24" width="20" height="20"
       aria-hidden="true" focusable="false">
    <circle cx="10" cy="10" r="6"
            fill="none" stroke="currentColor" stroke-width="2"></circle>
    <path d="M 14 14 L 21 21" fill="none"
          stroke="currentColor" stroke-width="2"></path>
  </svg>
  Tìm kiếm
</button>
```

Văn bản của nút là tên hành động; SVG chỉ minh họa và được ẩn khỏi công nghệ hỗ trợ để tránh đọc trùng. Nếu thiết kế chỉ dùng biểu tượng mà không có chữ nhìn thấy, hãy cung cấp tên có thể truy cập rõ ràng cho **nút**, chẳng hạn `aria-label="Tìm kiếm"` trên `button`, đồng thời kiểm tra yêu cầu về nhãn và biểu tượng trong giao diện thực.

Đừng dùng một `<svg onclick="...">` thay cho `button` chỉ vì dễ gắn sự kiện. Khi cần hành động, hãy dùng phần tử HTML có hành vi bàn phím, focus và trạng thái phù hợp.

### 4.4. Sơ đồ dữ liệu nên có dạng dữ liệu tương đương

SVG có thể hiển thị biểu đồ cột rất đẹp, nhưng việc công nghệ hỗ trợ hiểu **giá trị số và mối quan hệ giữa các cột** không tự xảy ra từ các hình `rect`.

Ví dụ, nếu hình thể hiện số bài hoàn thành theo ba tuần:

| Tuần | Bài hoàn thành |
| --- | ---: |
| 1 | 3 |
| 2 | 5 |
| 3 | 4 |

Bạn có thể dùng SVG để thể hiện xu hướng tăng rồi giảm, nhưng vẫn nên cung cấp bảng HTML hoặc văn bản tóm tắt khi số liệu quan trọng. `title` và `desc` có thể nói “Tuần 2 nhiều nhất, đạt 5 bài” trong khi bảng giữ các số để đọc hoặc sao chép chính xác.

Đừng dùng màu xanh/đỏ là dấu hiệu duy nhất của trạng thái. Cần nhãn, chú giải và độ tương phản phù hợp.

## 5. MathML: cấu trúc của biểu thức, không chỉ ký tự đẹp

MathML mô tả quan hệ toán học trong cây phần tử. Một công thức có thể dùng ký tự Unicode và CSS để trông gần giống bản in, nhưng cấu trúc phân số, chỉ số hoặc căn thức sẽ khó được biểu diễn chính xác nếu chỉ xếp văn bản bằng `span`.

Ví dụ công thức \(x^2 + 1\):

```html
<math>
  <mrow>
    <msup>
      <mi>x</mi>
      <mn>2</mn>
    </msup>
    <mo>+</mo>
    <mn>1</mn>
  </mrow>
</math>
```

Các phần tử cơ bản:

| MathML | Vai trò | Ví dụ |
| --- | --- | --- |
| `math` | Phần tử gốc của biểu thức | `<math>...</math>` |
| `mi` | Định danh, biến hoặc tên ký hiệu | `x`, `a` |
| `mn` | Số | `2`, `10` |
| `mo` | Toán tử/ký hiệu quan hệ | `+`, `−`, `=` |
| `mrow` | Nhóm các thành phần thành một hàng/biểu thức con | Tập hợp các toán hạng |
| `mfrac` | Phân số với tử số và mẫu số | `1/2` |
| `msup` | Biểu thức có số mũ | `x²` |
| `msub` | Biểu thức có chỉ số dưới | `x₁` |
| `msqrt` | Căn bậc hai | `√(x + 1)` |
| `mtext` | Văn bản thông thường trong ngữ cảnh toán | Đơn vị hoặc chú thích ngắn |

**Điểm quan trọng:** `mfrac` không chỉ làm một dấu gạch ngang xuất hiện. Nó xác định **hai phần con: tử số và mẫu số**. `msup` thể hiện **cơ số và số mũ**. Đó là thông tin cấu trúc mà một ảnh chụp công thức không tự cung cấp cho DOM.

### 5.1. MathML inline trong đoạn văn

```html
<p>
  Với hình vuông cạnh a, diện tích là
  <math>
    <mrow>
      <mi>S</mi>
      <mo>=</mo>
      <msup>
        <mi>a</mi>
        <mn>2</mn>
      </msup>
    </mrow>
  </math>.
</p>
```

Nội dung `math` là một phần của câu văn. Dấu chấm câu có thể đặt ngoài `math` nếu nó chỉ kết thúc câu.

### 5.2. MathML dạng khối

Với biểu thức muốn hiển thị thành dòng riêng, dùng `display="block"`:

```html
<p>Công thức tính trung bình cộng hai số a và b:</p>

<math display="block">
  <mrow>
    <mi>M</mi>
    <mo>=</mo>
    <mfrac>
      <mrow>
        <mi>a</mi>
        <mo>+</mo>
        <mi>b</mi>
      </mrow>
      <mn>2</mn>
    </mfrac>
  </mrow>
</math>
```

Ở đây:

- `math display="block"` yêu cầu trình bày biểu thức ở dạng khối.
- `mfrac` gồm đúng hai phần tử con chính: tử số là `mrow` chứa `a + b`, mẫu số là `mn` chứa `2`.
- `mrow` gom phép cộng trong tử, tránh mơ hồ rằng chỉ `b` nằm trên mẫu.
- Nội dung giải thích bằng `p` vẫn hữu ích nếu thiết bị không trình bày công thức như dự tính.

## 6. Một số cấu trúc MathML thường gặp

### 6.1. Phân số

Phân số một phần hai:

```html
<math>
  <mfrac>
    <mn>1</mn>
    <mn>2</mn>
  </mfrac>
</math>
```

Tử số và mẫu số được biểu diễn trực tiếp bằng hai nhánh con. Đừng viết nguyên chuỗi `1/2` trong `mfrac` rồi mong trình duyệt tự suy ra cấu trúc: cần các phần tử con phù hợp.

### 6.2. Số mũ và chỉ số dưới

```html
<math>
  <mrow>
    <msub>
      <mi>a</mi>
      <mn>1</mn>
    </msub>
    <mo>+</mo>
    <msup>
      <mi>x</mi>
      <mn>2</mn>
    </msup>
  </mrow>
</math>
```

`msub` biểu diễn `a` với chỉ số dưới `1`, còn `msup` biểu diễn `x` mũ `2`. Sự khác biệt không nằm ở việc dùng font nhỏ hay thay đổi `vertical-align`, mà ở **vai trò toán học của nhánh con**.

### 6.3. Căn bậc hai

```html
<math display="block">
  <msqrt>
    <mrow>
      <mi>x</mi>
      <mo>+</mo>
      <mn>1</mn>
    </mrow>
  </msqrt>
</math>
```

Cấu trúc này biểu diễn căn bậc hai của **cả biểu thức `x + 1`**, không chỉ của `x`.

### 6.4. Phương trình Pythagore

```html
<math display="block">
  <mrow>
    <msup><mi>a</mi><mn>2</mn></msup>
    <mo>+</mo>
    <msup><mi>b</mi><mn>2</mn></msup>
    <mo>=</mo>
    <msup><mi>c</mi><mn>2</mn></msup>
  </mrow>
</math>
```

Trong bài học, nên có câu diễn giải: **“Tổng bình phương hai cạnh góc vuông bằng bình phương cạnh huyền.”** Câu này truyền đạt quan hệ ngay cả khi người đọc không thể quan sát cách biểu thức được sắp chữ.

### 6.5. Đặt ngoặc và nhóm biểu thức

Nếu biểu thức là \( (a + b)^2 \), phần trong ngoặc phải được nhóm làm cơ số của `msup`:

```html
<math>
  <msup>
    <mrow>
      <mo>(</mo>
      <mi>a</mi>
      <mo>+</mo>
      <mi>b</mi>
      <mo>)</mo>
    </mrow>
    <mn>2</mn>
  </msup>
</math>
```

Đây là ví dụ điển hình cho việc **lồng phần tử có ý nghĩa**. Chỉ thay đổi vị trí hiển thị bằng CSS sẽ không tạo quan hệ cơ số–số mũ tương ứng trong DOM.

## 7. Khả năng tiếp cận của MathML

### 7.1. Tại sao MathML hữu ích hơn ảnh công thức?

Ảnh công thức có thể đọc bằng mắt nhưng không tự cung cấp cho công nghệ hỗ trợ biết đâu là **tử số**, **mẫu số**, **cơ số**, **số mũ** hoặc dấu bằng. Một chuỗi văn bản như `a^2+b^2=c^2` có thể hữu ích trong ngữ cảnh đơn giản, nhưng khi công thức phức tạp hơn, việc diễn đạt quan hệ toán học bằng cấu trúc MathML rõ ràng có lợi.

Tuy nhiên, **khả năng hỗ trợ MathML và cách đọc thành lời** có thể khác nhau giữa trình duyệt, hệ điều hành và trình đọc màn hình. MathML có ngữ nghĩa tốt **không đồng nghĩa** tất cả người dùng sẽ nghe hoặc điều hướng cùng một cách.

### 7.2. Đừng thay thế ngữ nghĩa toán học bằng một nhãn quá ngắn

Một cách làm thiếu thông tin:

```html
<math aria-label="Công thức">
  <mfrac><mn>1</mn><mn>2</mn></mfrac>
</math>
```

Nếu công nghệ hỗ trợ ưu tiên tên `aria-label`, người dùng có thể chỉ nghe “Công thức” thay vì nghe cấu trúc phân số như mong muốn. Đừng mặc định dùng `aria-label` để ghi đè mọi biểu thức MathML.

Ưu tiên MathML đúng cấu trúc, rồi **bổ sung văn bản giải thích** khi biểu thức cần đặt vào ngữ cảnh:

```html
<p>Phân số sau có tử số là 1 và mẫu số là 2:</p>
<math>
  <mfrac><mn>1</mn><mn>2</mn></mfrac>
</math>
```

Với tài liệu chuyên môn, người đọc còn có thể cần cách đọc công thức, định nghĩa biến và đơn vị. Những phần này nên được đưa vào nội dung HTML, thay vì chỉ nằm trong hình hoặc một nhãn trợ năng khó truy cập.

### 7.3. Kiểm tra biểu thức trên môi trường thật

Khi triển khai:

1. Xem công thức ở trình duyệt có hỗ trợ MathML của sản phẩm.
2. Thử phóng to hoặc đổi kích thước cửa sổ: công thức có bị cắt không?
3. Dùng accessibility tree và trình đọc màn hình, nếu có, để kiểm tra vai trò và nội dung toán học.
4. So sánh cách đọc với ý nghĩa mong muốn: ví dụ “a cộng b, tất cả bình phương” khác “a cộng b bình phương”.
5. Nếu mức hỗ trợ chưa đáp ứng được đối tượng người dùng, cung cấp **giải thích bằng văn bản, công thức dạng chữ thích hợp hoặc giải pháp trình bày toán học khác đã được kiểm tra**.

Không ẩn phần giải thích chỉ vì biểu thức trông đẹp trên máy tính của người viết.

## 8. SVG inline, SVG ngoài và các cách nhúng khác

Cùng một hình SVG có thể được đưa vào trang bằng nhiều cách, nhưng cấu trúc DOM và cách tương tác không giống nhau.

| Cách đưa vào trang | Ví dụ | Đặc điểm |
| --- | --- | --- |
| SVG inline | `<svg> ... </svg>` | Các phần tử hình nằm trực tiếp trong DOM của tài liệu HTML |
| SVG như tệp ảnh | `<img src="/images/icon.svg" alt="...">` | Được dùng như ảnh; các nút `path` bên trong không nằm trong DOM của tài liệu cha |
| SVG như tài liệu nhúng | `<object data="/images/diagram.svg" type="image/svg+xml">` | Có thể tạo tài liệu nhúng riêng, khả năng tương tác/điều hướng phụ thuộc trình duyệt và nội dung |
| SVG qua `iframe` | `<iframe src="/diagram.svg" title="...">` | Một ngữ cảnh duyệt riêng, cần tiêu đề iframe và cân nhắc bảo mật |
| MathML inline | `<math> ... </math>` | Biểu thức là các nút MathML trong DOM HTML |

### 8.1. Khi nào chọn SVG inline?

SVG inline hữu ích nếu bạn cần:

- Ghi hình trực tiếp trong HTML để không phải tải thêm một tệp riêng.
- Dùng CSS để chỉnh một số thuộc tính hình theo trạng thái hoặc giao diện.
- Truy vấn/chỉnh các phần tử SVG bằng DOM API.
- Tạo sơ đồ cùng trang có tên và mô tả riêng, phù hợp cấu trúc bài học.

Nhược điểm là mã SVG phức tạp có thể làm HTML dài, khó bảo trì nếu lặp lại ở nhiều trang. Không nên nhúng hàng nghìn phần tử đồ họa vào HTML chỉ để tránh một tệp ảnh nếu việc đó khiến trang nặng và khó đọc.

### 8.2. Khi nào chọn `img` trỏ đến SVG?

Nếu chỉ cần một biểu tượng hoặc hình minh họa tĩnh, dùng:

```html
<img
  src="/images/cau-truc-trang.svg"
  alt="Sơ đồ gồm phần đầu trang, nội dung chính và phần cuối"
  width="600"
  height="300">
```

Cách này ngắn, thuận lợi cho việc tái sử dụng một tài nguyên. Người dùng công nghệ hỗ trợ nhận thông tin thay thế chủ yếu qua `alt` của ảnh và nội dung xung quanh. Bạn không thể truy vấn `circle`, `path` của tệp SVG này bằng `document.querySelector("img path")` vì chúng **không phải phần tử con trong DOM tài liệu cha**.

Tệp có thể không tải được. Nếu sơ đồ truyền đạt nhiều thông tin quan trọng, cần đoạn giải thích hoặc bảng dữ liệu tương đương trong HTML, không chỉ dựa vào ảnh.

### 8.3. Dự phòng khi dùng `object`

```html
<object data="/images/so-do.svg" type="image/svg+xml"
        aria-label="Sơ đồ các bước xử lý HTML">
  <p>
    Không hiển thị được sơ đồ.
    <a href="/huong-dan/quy-trinh">Đọc quy trình bằng văn bản</a>.
  </p>
</object>
```

Nội dung con của `object` có thể được dùng khi loại dữ liệu không được hỗ trợ hoặc không thể hiển thị trong các tình huống tương ứng. Tuy nhiên, khả năng và thời điểm fallback hoạt động có thể khác nhau; không nên coi nó là cơ chế duy nhất bảo đảm thông tin vẫn đến được với người dùng. Với sơ đồ quan trọng, một đoạn giải thích hoặc liên kết đọc được **bên ngoài `object`** là phương án chắc chắn hơn.

## 9. Lồng HTML, SVG và MathML: những ranh giới cần hiểu

### 9.1. Khi viết trực tiếp trong `body`

Các phần tử sau thuộc cùng **một tài liệu HTML**, nhưng ở các namespace tương ứng:

```html
<main>
  <h1>Phép tính và sơ đồ</h1>

  <svg viewBox="0 0 100 50">
    <rect x="0" y="0" width="100" height="50"></rect>
  </svg>

  <p>
    Kết quả:
    <math><mi>x</mi><mo>=</mo><mn>3</mn></math>
  </p>
</main>
```

Không cần bọc `math` trong `iframe` để nó trở thành công thức; cũng không cần chuyển `svg` thành ảnh bitmap. Trình phân tích HTML chịu trách nhiệm xây đúng kiểu nút khi markup hợp lệ.

### 9.2. `foreignObject` trong SVG

SVG có phần tử `foreignObject` cho phép chèn nội dung thuộc hệ khác, thường là HTML, vào vùng hình vẽ. Ví dụ về mặt cấu trúc:

```html
<svg viewBox="0 0 300 120" width="300" height="120"
     role="img" aria-label="Sơ đồ có một ghi chú">
  <rect x="5" y="5" width="290" height="110"
        fill="#eef4fb" stroke="#446"></rect>
  <foreignObject x="20" y="20" width="260" height="80">
    <div>
      <p>Ghi chú được viết bằng phần tử HTML.</p>
    </div>
  </foreignObject>
</svg>
```

Trong tài liệu được phân tích theo **HTML syntax**, `foreignObject` là một điểm tích hợp nơi trình phân tích có thể tạo các phần tử HTML lồng bên trong. Nếu viết SVG dạng XML độc lập, quy tắc namespace phải được khai báo và xử lý theo XML.

Đây là khả năng chuyên biệt, **không phải lý do để xây cả giao diện HTML bằng `foreignObject`**. Nội dung bên trong có thể có giới hạn khác nhau khi SVG được đưa vào qua `img`, khi in, khi xuất hình hoặc trong một số trình duyệt. Với một đoạn mô tả cần người dùng đọc và tương tác bình thường, đặt nó trong `p` hoặc `section` của HTML thường đơn giản và bền vững hơn.

### 9.3. Không trộn tên phần tử tùy tiện

Ví dụ sai ý định:

```html
<!-- Chỉ đổi CSS không biến span thành phân số MathML. -->
<span class="fraction">
  <span>1</span>
  <span>2</span>
</span>
```

Đoạn này có thể được dàn hình thành phân số, nhưng không có cấu trúc `mfrac` cho toán học.

Ví dụ cũng sai mục đích:

```html
<!-- Không dùng svg để biểu diễn đoạn văn thông thường. -->
<svg>
  <text>Quy định bảo mật và liên hệ</text>
</svg>
```

`text` bên trong SVG là văn bản đồ họa, không thay `p` hoặc liên kết HTML trong nội dung trang. Hãy dùng SVG cho hình và HTML cho nội dung/điều hướng.

## 10. Tạo SVG và MathML đúng namespace bằng JavaScript

Nếu cần tạo phần tử HTML động, chúng ta thường viết:

```js
const paragraph = document.createElement("p");
paragraph.textContent = "Ví dụ";
```

Nhưng khi tạo phần tử SVG hoặc MathML bằng DOM API, hãy sử dụng `createElementNS` với namespace tương ứng.

### 10.1. Tạo hình tròn SVG

Giả sử HTML đã có:

```html
<svg id="canvas" viewBox="0 0 200 120"
     width="200" height="120"
     role="img" aria-label="Hình tròn xanh"></svg>
```

JavaScript:

```js
const SVG_NS = "http://www.w3.org/2000/svg";
const svg = document.querySelector("#canvas");

if (svg) {
  const circle = document.createElementNS(SVG_NS, "circle");
  circle.setAttribute("cx", "100");
  circle.setAttribute("cy", "60");
  circle.setAttribute("r", "35");
  circle.setAttribute("fill", "#3567a8");
  svg.append(circle);
}
```

Dùng `document.createElement("circle")` sẽ tạo phần tử thuộc **HTML namespace** chứ không phải một nút `SVGCircleElement` đúng nghĩa. Hình có thể không hoạt động như mong đợi dù tên thẻ nhìn giống nhau.

### 10.2. Tạo một biến MathML

Giả sử HTML có:

```html
<p>Biến số: <math id="formula"></math></p>
```

JavaScript:

```js
const MATH_NS = "http://www.w3.org/1998/Math/MathML";
const math = document.querySelector("#formula");

if (math) {
  const variable = document.createElementNS(MATH_NS, "mi");
  variable.textContent = "x";
  math.append(variable);
}
```

Cách này tạo phần tử MathML có namespace phù hợp. Với nội dung biến đổi nhiều, bạn cần tạo cả cây `mrow`, `mfrac` hoặc `msup` đúng cấu trúc; **chỉ nối chuỗi ký tự không tạo quan hệ toán học**.

### 10.3. Hiển thị văn bản không tin cậy một cách an toàn

Nếu dữ liệu đến từ người dùng, tránh chèn nguyên chuỗi không kiểm soát vào `innerHTML`. Dữ liệu có thể bị phân tích thành phần tử/thuộc tính HTML hoặc SVG không mong muốn và gây rủi ro bảo mật.

Để đặt một nhãn văn bản trong SVG:

```js
const SVG_NS = "http://www.w3.org/2000/svg";
const svg = document.querySelector("#canvas");

if (svg) {
  const textNode = document.createElementNS(SVG_NS, "text");
  textNode.setAttribute("x", "10");
  textNode.setAttribute("y", "20");
  textNode.textContent = "Nhãn dữ liệu được hiển thị như văn bản";
  svg.append(textNode);
}
```

`textContent` đặt dữ liệu ở dạng văn bản, không coi nó là một mảnh markup phải phân tích. Với tài nguyên SVG/MathML do bên ngoài cung cấp, cần có quy trình kiểm tra và làm sạch phù hợp; không giả định nội dung vector luôn an toàn chỉ vì không phải HTML thông thường.

## 11. Ví dụ trang hoàn chỉnh: sơ đồ và công thức có giải thích

Tình huống: người học xem một công thức diện tích hình vuông và sơ đồ minh họa cạnh `a`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Diện tích hình vuông | WEB_HTML</title>
  <meta
    name="description"
    content="Ví dụ SVG minh họa hình vuông và MathML biểu diễn công thức diện tích.">
  <style>
    .square-diagram {
      display: block;
      max-width: 100%;
      height: auto;
    }
  </style>
</head>
<body>
  <main>
    <article>
      <h1>Tính diện tích hình vuông</h1>
      <p>
        Nếu một hình vuông có độ dài cạnh là a, diện tích
        bằng a nhân với a.
      </p>

      <figure>
        <svg
          class="square-diagram"
          viewBox="0 0 280 220"
          width="280" height="220"
          role="img"
          aria-labelledby="square-title"
          aria-describedby="square-desc">

          <title id="square-title">Hình vuông có cạnh a</title>
          <desc id="square-desc">
            Hình vuông được vẽ với bốn cạnh bằng nhau;
            cạnh phía dưới được ghi nhãn a.
          </desc>

          <rect x="55" y="15" width="170" height="170"
                fill="#dceafa" stroke="#163b66"
                stroke-width="3"></rect>
          <text x="140" y="207" text-anchor="middle">a</text>
        </svg>
        <figcaption>
          Minh họa một hình vuông; mọi cạnh đều có độ dài a.
        </figcaption>
      </figure>

      <h2>Công thức</h2>
      <math display="block">
        <mrow>
          <mi>S</mi>
          <mo>=</mo>
          <msup><mi>a</mi><mn>2</mn></msup>
        </mrow>
      </math>

      <p>
        S là diện tích; a là độ dài cạnh. Công thức đọc là
        “S bằng a bình phương”.
      </p>

      <h2>Ví dụ tính</h2>
      <p>
        Nếu a bằng 4 cm thì diện tích S bằng 16 cm vuông.
      </p>

      <p><a href="/bai-tap/dien-tich">Xem bài tập</a></p>
    </article>
  </main>
</body>
</html>
```

**Phân tích cấu trúc:**

1. `main` và `article` xác định nội dung chính và bài học, còn `h1`, `h2` tạo hệ thống tiêu đề.
2. SVG biểu diễn hình vuông theo tọa độ; `title`/`desc` và `figcaption` giúp diễn đạt ý nghĩa của hình.
3. MathML diễn đạt công thức `S = a²` bằng `msup`, không dùng một ảnh chụp công thức.
4. Câu “S bằng a bình phương” cung cấp một lời giải thích có thể đọc trong HTML.
5. Ví dụ tính có **đơn vị** và kết quả bằng văn bản, giúp người đọc kiểm tra khi không xem được hình.
6. Liên kết đến bài tập là phần tử `a` với `href` thật, hoạt động độc lập với SVG/MathML.
7. Khi CSS không tải, HTML vẫn chứa heading, đoạn văn, cấu trúc MathML và phần tử SVG. Nếu một môi trường trình bày MathML/SVG hạn chế, phần văn bản giải thích vẫn truyền đạt kiến thức cơ bản.

Đường dẫn bài tập là địa chỉ minh họa; website thực tế cần cung cấp trang đích hợp lệ. Ví dụ hình không đòi hỏi tệp ảnh tải riêng vì vector đã được khai báo inline trong HTML.

## 12. Khả năng chịu lỗi khi tải tài nguyên

Tích hợp trực tiếp SVG và MathML không có nghĩa trang miễn nhiễm với mọi vấn đề tải hoặc hỗ trợ. Phân biệt các tình huống:

| Tình huống | Điều gì có thể xảy ra | Thiết kế bền vững hơn |
| --- | --- | --- |
| CSS tải chậm | Hình và công thức có thể hiện với kiểu mặc định | Giữ nội dung HTML, nhãn và cấu trúc có nghĩa từ đầu |
| JavaScript lỗi | Các hình/công thức được tạo hoàn toàn bằng script không xuất hiện | Đưa nội dung quan trọng inline trong HTML; script chỉ tăng cường khi cần |
| SVG qua `img` lỗi mạng | Ảnh không hiện | `alt` và mô tả bằng HTML cung cấp thông tin cần thiết |
| SVG qua `object` không dùng được | Tài liệu nhúng có thể không xuất hiện | Có văn bản và liên kết thay thế độc lập với object |
| Trình duyệt/trình đọc màn hình hỗ trợ MathML hạn chế | Công thức có thể khó đọc hoặc không được công bố như mong đợi | Đoạn giải thích, cách đọc công thức và kiểm thử môi trường thực tế |
| Hình chứa chữ quá nhỏ trên điện thoại | SVG vẫn co giãn nhưng nhãn không dễ đọc | Đơn giản hóa hình, đổi bố cục hoặc đưa dữ liệu vào bảng HTML |
| Nội dung vector chỉ dùng màu để phân biệt | Người không phân biệt được màu khó hiểu sơ đồ | Nhãn, chú giải, hình dạng và tương phản thích hợp |

**Không nên** dựng mọi sơ đồ/công thức quan trọng sau khi `window.onload` rồi để HTML ban đầu chỉ còn khung rỗng. Nếu mạng chậm, người dùng có thể không biết bài viết đang nói về điều gì. Đây là lý do cấu trúc ngữ nghĩa và văn bản giải thích nên có trong HTML trước các hiệu ứng nâng cao.

### Nội dung có ý nghĩa ở mức DOM không đồng nghĩa hiển thị hoàn hảo

Một `math` có các nút `mfrac` trong DOM vẫn có thể bị thiếu font hoặc có hỗ trợ trợ năng chưa phù hợp. Một `svg` có `title` cũng có thể hiển thị chữ nhỏ hoặc thứ tự focus không hợp lý nếu bên trong chứa liên kết.

Vì vậy cần kiểm tra hai tầng: **HTML/DOM được tạo đúng** và **người dùng thực sự đọc, nhìn, điều hướng và thao tác được**.

## 13. Cách kiểm tra trong trình duyệt

### 13.1. Kiểm tra bằng DevTools

1. Mở **View Page Source**: xác nhận SVG/MathML quan trọng có sẵn trong phản hồi HTML hay chỉ được JavaScript thêm sau.
2. Mở **Elements/Inspector**: xem vị trí của `svg`, `math` trong `body`, các con của chúng và thuộc tính đã được phân tích.
3. Mở **Accessibility tree**: kiểm tra tên và mô tả của SVG; xem biểu thức toán học có được công bố theo ý định không.
4. Thử **Responsive Design Mode** và mức phóng to lớn: có chữ nhỏ, đường vẽ bị cắt, biểu thức tràn ngang không?
5. Tắt CSS/JavaScript theo điều kiện kiểm thử: nội dung chính và phần văn bản tương đương còn sử dụng được không?

### 13.2. Kiểm tra namespace và tên thuộc tính

Trong Console:

```js
const svg = document.querySelector("svg");
const math = document.querySelector("math");

console.log(svg?.namespaceURI);
console.log(math?.namespaceURI);
console.log(svg?.getAttribute("viewBox"));
console.log(svg?.querySelector("title")?.textContent?.trim());
```

Nếu thấy namespace SVG và MathML đúng, đó là dấu hiệu **trình phân tích đã tạo đúng loại nút**. Nhưng kết quả này không chứng minh hình có mô tả đủ tốt hoặc công thức được trình đọc màn hình đọc đúng; cần kiểm tra thêm tầng sử dụng.

### 13.3. Thử với bàn phím và trình đọc màn hình

- Với SVG chỉ là hình minh họa, người dùng không cần phải Tab qua từng `rect` hay `path`. Nếu SVG có nút/liên kết tương tác, cần kiểm tra **tên, thứ tự focus và kích hoạt bằng bàn phím**.
- Với một biểu tượng trong `button`, hãy thử Tab và Enter/Space trên **button**, không chỉ bấm chuột lên hình.
- Với MathML, thử cách đọc phân số, dấu ngoặc và số mũ, đặc biệt khi biểu thức có thể hiểu nhầm nếu chỉ đọc ký tự.
- Đối chiếu với đoạn giải thích HTML để xác nhận ý nghĩa không bị mất.

## 14. Những lỗi thường gặp và cách sửa

| Lỗi hoặc ngộ nhận | Vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng ảnh chụp thay mọi công thức | Mất cấu trúc toán học trong DOM | Cân nhắc MathML và giải thích văn bản |
| Đặt `<title>` SVG trong `head` rồi cho rằng nó đặt tên hình | Nhầm phạm vi phần tử | `title` SVG đặt trong `svg`; `title` HTML trong `head` |
| Dùng `div` giả SVG để tạo icon bằng CSS | Không phản ánh vai trò đồ họa hoặc hành động rõ | Dùng SVG phù hợp hoặc HTML có ngữ nghĩa |
| Thiếu `viewBox` cho hình cần co giãn | Dễ khó kiểm soát nội dung khi thu phóng | Xác định hệ tọa độ hợp lý và kiểm tra kích thước |
| Dùng chữ rất nhỏ trong SVG responsive | Chữ co nhỏ dù đường vector vẫn sắc nét | Thiết kế lại nhãn, thêm chú thích và dạng văn bản |
| Ẩn SVG quan trọng bằng `aria-hidden="true"` | Công nghệ hỗ trợ có thể mất thông tin | Chỉ ẩn khi thực sự trang trí, cung cấp nội dung tương đương |
| Gắn `aria-label="Công thức"` lên MathML | Có thể che mất ngữ nghĩa sâu hơn | Giữ cấu trúc MathML, giải thích bằng văn bản |
| Gọi `document.createElement("circle")` để tạo SVG | Sai namespace | Dùng `createElementNS(SVG_NS, "circle")` |
| Tạo công thức chỉ bằng CSS `sup`/`span` khi cấu trúc phức tạp | Dễ mất quan hệ toán học | Dùng MathML thích hợp |
| Đưa SVG không tin cậy vào `innerHTML` | Rủi ro diễn giải markup ngoài ý muốn | Làm sạch dữ liệu, dùng DOM API và `textContent` phù hợp |
| Chỉ có sơ đồ/công thức do script tạo | Tải lỗi sẽ không còn nội dung chính | Giữ nội dung/ngữ nghĩa nền tảng trong HTML |
| SVG có dữ liệu nhưng không có bảng/chú giải | Một số người không đọc được số liệu | Bổ sung bảng hoặc tóm tắt bằng văn bản |

## 15. Bài tập thực hành

### Bài 1: Chọn công nghệ đúng

Cho ba tình huống:

1. Hiển thị một biểu tượng kính lúp bên cạnh chữ “Tìm kiếm” trong nút.
2. Biểu diễn công thức một phần hai cộng một phần tư bằng ba phần tư.
3. Minh họa biểu đồ ba cột, đồng thời cần cho người học đọc chính xác số liệu.

Hãy chọn HTML, SVG, MathML hoặc sự kết hợp phù hợp và giải thích vai trò của từng phần.

### Bài 2: Phân biệt namespace

Cho đoạn:

```html
<main>
  <svg viewBox="0 0 100 50">
    <circle cx="50" cy="25" r="20"></circle>
  </svg>

  <math>
    <mfrac>
      <mn>1</mn>
      <mn>3</mn>
    </mfrac>
  </math>
</main>
```

Hãy xác định namespace của `main`, `svg`, `circle`, `math` và `mfrac` khi tài liệu được phân tích theo HTML syntax. Vì sao không nên tạo `circle` mới bằng `document.createElement("circle")`?

### Bài 3: Viết SVG có tên

Viết SVG inline với `viewBox="0 0 120 120"`, có một hình tròn màu xanh, kèm tên có thể truy cập **“Hình tròn minh họa”**. Không dùng SVG này làm điều khiển tương tác. Giải thích khi nào bạn có thể dùng `aria-hidden="true"` thay cho tên.

### Bài 4: Viết MathML có cấu trúc

Biểu diễn phương trình \(y = (x + 1)^2\) bằng MathML. Dùng `msup` để thể hiện số mũ và `mrow` để nhóm toàn bộ biểu thức trong ngoặc. Viết thêm một câu giải thích bằng HTML để người đọc hiểu ý nghĩa.

### Bài 5: Chọn cách nhúng SVG

Một sơ đồ tĩnh được dùng ở nhiều trang, không cần chỉnh từng nét bằng JavaScript. Nhóm phát triển muốn HTML gọn và dùng được bộ nhớ đệm của trình duyệt. Bạn chọn `img src` hay SVG inline? Nếu sơ đồ quan trọng mà ảnh bị lỗi mạng, cần thêm nội dung gì?

### Bài 6: Sửa đoạn tạo DOM sai

Một lập trình viên viết:

```js
const svg = document.querySelector("svg");
const circle = document.createElement("circle");
circle.setAttribute("r", "20");
svg?.append(circle);
```

Hãy sửa để tạo hình tròn SVG đúng namespace, đặt tâm ở `(50,50)` và có bán kính `20`.

### Bài 7: Kiểm tra khả năng tiếp cận

Một bài học chứa sơ đồ SVG không có tên, một công thức MathML chỉ được dựng sau khi JavaScript tải và một nút biểu tượng được tạo bằng `<svg onclick>`. Hãy nêu ít nhất **ba** rủi ro và các cải tiến phù hợp.

## 16. Đáp án tham khảo

### Đáp án bài 1

1. Dùng `button` HTML làm điều khiển và SVG trang trí bên trong; nút có tên văn bản “Tìm kiếm”.
2. Dùng MathML với các `mfrac` và toán tử `mo`; kèm lời giải thích nếu cần.
3. Dùng SVG để thể hiện biểu đồ, đồng thời có bảng HTML với các giá trị chính xác và mô tả xu hướng. Không để SVG là con đường duy nhất đến dữ liệu.

### Đáp án bài 2

- `main`: namespace HTML (`http://www.w3.org/1999/xhtml`).
- `svg` và `circle`: namespace SVG (`http://www.w3.org/2000/svg`).
- `math` và `mfrac`: namespace MathML (`http://www.w3.org/1998/Math/MathML`).

`document.createElement("circle")` tạo phần tử trong HTML namespace khi dùng trên tài liệu HTML; cần `document.createElementNS("http://www.w3.org/2000/svg", "circle")`.

### Đáp án bài 3

```html
<svg viewBox="0 0 120 120" width="120" height="120"
     role="img" aria-labelledby="circle-title">
  <title id="circle-title">Hình tròn minh họa</title>
  <circle cx="60" cy="60" r="40" fill="#3567a8"></circle>
</svg>
```

Nếu hình **chỉ trang trí** và toàn bộ nội dung cần thiết đã nằm trong văn bản xung quanh, có thể cân nhắc `aria-hidden="true"` cho SVG; không ẩn nếu hình là nguồn thông tin duy nhất.

### Đáp án bài 4

```html
<p>Bình phương của tổng x và 1 bằng y:</p>

<math display="block">
  <mrow>
    <mi>y</mi>
    <mo>=</mo>
    <msup>
      <mrow>
        <mo>(</mo>
        <mi>x</mi>
        <mo>+</mo>
        <mn>1</mn>
        <mo>)</mo>
      </mrow>
      <mn>2</mn>
    </msup>
  </mrow>
</math>
```

`mrow` trong `msup` giúp toàn bộ biểu thức `(x + 1)` là cơ số; số `2` là số mũ.

### Đáp án bài 5

Có thể ưu tiên `<img src="/images/so-do.svg" alt="...">` để dùng lại một tệp hình, giữ HTML gọn và tận dụng cache. Nếu sơ đồ chứa thông tin quan trọng, bổ sung mô tả bằng đoạn văn hoặc bảng/liên kết HTML; `alt` ngắn không luôn đủ cho sơ đồ phức tạp. Nếu có nhu cầu thay đổi từng nét trong DOM cha, SVG inline phù hợp hơn.

### Đáp án bài 6

```js
const SVG_NS = "http://www.w3.org/2000/svg";
const svg = document.querySelector("svg");

if (svg) {
  const circle = document.createElementNS(SVG_NS, "circle");
  circle.setAttribute("cx", "50");
  circle.setAttribute("cy", "50");
  circle.setAttribute("r", "20");
  svg.append(circle);
}
```

Việc `createElementNS` xác định đúng loại phần tử trong DOM; tọa độ và bán kính xác định hình cần vẽ.

### Đáp án bài 7

- SVG không có tên/mô tả: thêm `title`, `desc` và liên kết ARIA khi hình mang thông tin; nếu chỉ trang trí thì ẩn đúng cách.
- MathML chỉ có sau script: khi JavaScript lỗi, công thức biến mất; đưa MathML và lời giải thích nền tảng vào HTML ban đầu khi khả thi.
- SVG tự gắn `onclick` giả nút: có thể thiếu hành vi bàn phím, focus và tên hành động; dùng `button` HTML phù hợp, SVG làm biểu tượng bên trong.
- Kiểm tra thêm ở kích thước nhỏ, mức phóng to cao và với công nghệ hỗ trợ mục tiêu.

## 17. Checklist trước khi xuất bản

1. **Chọn đúng ngôn ngữ đánh dấu:** HTML cho nội dung/trang, SVG cho đồ họa vector, MathML cho cấu trúc toán học?
2. **Đúng vị trí:** `svg` và `math` nằm trong ngữ cảnh HTML phù hợp, không thay các landmark và heading?
3. **Namespace:** phần tử tạo động bằng `createElementNS` khi là SVG/MathML?
4. **Cú pháp:** tên thuộc tính SVG như `viewBox` và quan hệ con của `mfrac`, `msup` đúng?
5. **Tên hình:** SVG mang thông tin có tên/mô tả có thể truy cập và văn bản giải thích khi cần?
6. **Trang trí:** SVG chỉ trang trí có được ẩn khỏi công nghệ hỗ trợ mà không ẩn nội dung cần thiết?
7. **Toán học:** công thức dùng cấu trúc MathML, có giải thích biến, đơn vị và ý nghĩa khi cần?
8. **Dữ liệu:** biểu đồ có bảng/tóm tắt để đọc được giá trị mà không cần giải mã nét vẽ?
9. **Responsive:** SVG có `viewBox` phù hợp; chữ trong hình và biểu thức vẫn dễ đọc khi zoom?
10. **Tương tác:** nếu có nút/liên kết, chức năng bàn phím, focus và tên hành động có được cung cấp bằng phần tử phù hợp?
11. **Chịu lỗi:** khi CSS, JavaScript hoặc tệp SVG ngoài tải lỗi, nội dung cơ bản vẫn được truyền đạt?
12. **Bảo mật:** không chèn markup SVG/MathML không tin cậy một cách tùy tiện vào `innerHTML`?
13. **Kiểm thử:** đã xem DOM, namespace, accessibility tree, màn hình nhỏ và thiết bị trợ năng mục tiêu?

**Ghi nhớ:** SVG và MathML không chỉ làm nội dung **trông đẹp hơn**. Khi đặt đúng trong HTML, chúng tạo các phần tử có cấu trúc riêng trong DOM: SVG mô tả hình vector, MathML mô tả quan hệ toán học. Kết hợp chúng với heading, đoạn văn, bảng dữ liệu và điều khiển HTML đúng ngữ nghĩa giúp trang dễ hiểu, dễ tiếp cận và vẫn có giá trị khi một phần tài nguyên hoặc tính năng nâng cao không hoạt động.
