# Thuộc tính, giá trị thuộc tính và cách viết cú pháp rõ ràng

**Chương:** Nền tảng HTML  
**Học phần:** WEB_HTML

Trong WEB_HTML, mục tiêu là tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, có cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Muốn làm được điều đó, cần hiểu **thuộc tính (attribute)**: phần thông tin nằm trên thẻ mở, giúp trình duyệt xác định một phần tử là gì, hoạt động ra sao, trỏ tới tài nguyên nào và được mô tả như thế nào. Cách viết thuộc tính còn ảnh hưởng đến việc trình duyệt phân tích tài liệu thành DOM và tải tài nguyên, nhất là khi mạng chậm hoặc tài nguyên gặp lỗi.

Sau bài này, bạn có thể:

- Nhận ra tên thuộc tính, giá trị thuộc tính và vị trí của chúng trong cú pháp HTML.
- Viết giá trị có dấu nháy, phân biệt thuộc tính Boolean với thuộc tính nhận chuỗi hay giá trị liệt kê.
- Chọn các thuộc tính phù hợp cho liên kết, hình ảnh, biểu mẫu, siêu dữ liệu và khả năng tiếp cận.
- Đọc được kết quả phân tích thuộc tính trong DOM, phát hiện những lỗi phổ biến và tự sửa mã.

## 1. Thuộc tính nằm ở đâu?

Xét một liên kết:

```html
<a href="/bai-hoc/html" title="Đọc bài học HTML">Bắt đầu học</a>
```

Trong ví dụ này:

| Thành phần | Ý nghĩa |
| --- | --- |
| `a` | Tên phần tử, có ngữ nghĩa là liên kết. |
| `href` | Tên thuộc tính xác định đích đến. |
| `"/bai-hoc/html"` | Giá trị của thuộc tính `href`. |
| `title="Đọc bài học HTML"` | Một cặp tên–giá trị bổ sung thông tin. |
| `Bắt đầu học` | Nội dung văn bản của phần tử; đây **không phải** giá trị thuộc tính. |
| `</a>` | Thẻ đóng của phần tử `a`. |

Mẫu cú pháp thường gặp:

```html
<ten-the ten-thuoc-tinh="gia-tri" thuoc-tinh-khac="gia-tri-khac">
  Nội dung
</ten-the>
```

Thuộc tính được đặt **trong thẻ mở**, sau tên thẻ và ngăn cách với nhau bằng khoảng trắng. Một phần tử có thể có nhiều thuộc tính; thứ tự thuộc tính thường không thay đổi ý nghĩa. Mỗi tên thuộc tính chỉ nên xuất hiện một lần trong cùng một thẻ mở.

Một số phần tử là **phần tử rỗng (void elements)**, chẳng hạn `img`, `input`, `meta`, `link`, `br`: chúng không có thẻ đóng và không chứa nội dung con.

```html
<img src="/images/ban-do.png" alt="Bản đồ khuôn viên">
<input type="email" name="email">
<meta charset="utf-8">
```

Trong tài liệu `text/html`, không cần viết dấu gạch chéo kết thúc kiểu `<img />`. Để viết nhất quán, các ví dụ trong bài dùng cú pháp HTML thông thường như `<img>`.

## 2. Quy tắc viết tên và giá trị thuộc tính

### 2.1. Giá trị có dấu nháy

HTML hỗ trợ giá trị đặt trong dấu nháy kép (`"..."`), nháy đơn (`'...'`) hoặc không có dấu nháy khi đáp ứng các ràng buộc cú pháp. Trong mã nguồn thực tế, **ưu tiên dấu nháy kép cho mọi giá trị**: dễ đọc và an toàn hơn khi giá trị chứa dấu cách, dấu bằng hoặc được sinh ra từ dữ liệu.

```html
<!-- Cả hai cách dưới đều hợp lệ -->
<p title="Một lời nhắc ngắn">Nội dung</p>
<p title='Một lời nhắc ngắn'>Nội dung</p>

<!-- Có thể phân tích được, nhưng không nên dùng làm quy ước -->
<input type=text value=xinchao>

<!-- Nên viết -->
<input type="text" value="xin chào">
```

Giá trị không có dấu nháy **không được chứa khoảng trắng** và một số ký tự đặc biệt như `"`, `'`, `` ` ``, `=`, `<`, `>`. Chuỗi rỗng cũng không thể biểu diễn theo cách không có dấu nháy. Vì vậy, đừng dựa vào cách viết không nháy khi giá trị có thể thay đổi.

Dấu cách quanh `=` được HTML cho phép, nhưng quy ước rõ ràng, dễ bảo trì là `ten="gia-tri"`:

```html
<!-- Hợp lệ nhưng thiếu nhất quán -->
<a href = "/gioi-thieu">Giới thiệu</a>

<!-- Nên dùng -->
<a href="/gioi-thieu">Giới thiệu</a>
```

Tên thẻ và tên thuộc tính chuẩn trong tài liệu HTML không phân biệt chữ hoa/chữ thường khi trình duyệt phân tích cú pháp; hãy **viết chữ thường** theo quy ước (`class`, `id`, `href`, `aria-label`, `data-state`). Điều này không có nghĩa **giá trị** luôn không phân biệt hoa/thường: `id`, tên lớp CSS, đường dẫn và nhiều giá trị khác có quy tắc so khớp riêng.

### 2.2. Giá trị rỗng khác với không có thuộc tính

```html
<img src="/images/hoa-van.png" alt="">
<input name="ghi-chu" value="">
```

Ở ví dụ đầu, `alt=""` **có mặt** và là chuỗi rỗng: đây là cách phù hợp cho ảnh chỉ mang tính trang trí nếu nội dung đã được truyền đạt ở nơi khác. Với ảnh mang thông tin, cần viết mô tả thay vì để `alt` rỗng.

Ở ví dụ sau, `value=""` thiết lập giá trị ban đầu rỗng. Việc có thuộc tính với chuỗi rỗng và việc không khai báo thuộc tính có thể dẫn tới ý nghĩa hoặc hành vi khác nhau tùy thuộc tính. Không thể tự động xem chúng là tương đương.

### 2.3. Ký tự đặc biệt và tham chiếu ký tự HTML

Khi một giá trị có dấu nháy kép, dấu `"` bên trong giá trị phải được biểu diễn phù hợp để không kết thúc thuộc tính quá sớm. Trong mã nguồn HTML, dùng **tham chiếu ký tự** khi cần:

| Ký tự muốn hiển thị | Cách biểu diễn trong HTML |
| --- | --- |
| `&` | `&amp;` |
| `"` | `&quot;` |
| `<` | `&lt;` |
| `>` | `&gt;` |
| `'` | `&#39;` (hữu ích khi bao giá trị bằng nháy đơn) |

Ví dụ có tham số URL và dấu nháy trong lời chú thích:

```html
<a
  href="/tim-kiem?chu-de=html&amp;ngon-ngu=vi"
  title="Mở mục &quot;HTML cơ bản&quot;"
>
  Xem kết quả
</a>
```

Trong **mã nguồn HTML**, `&amp;` biểu diễn ký tự `&`. Trình duyệt giải mã tham chiếu ký tự khi tạo giá trị thuộc tính trong DOM; đích liên kết tương ứng chứa `?chu-de=html&ngon-ngu=vi`. Đừng nhầm **HTML escaping** với **URL encoding**: chẳng hạn dấu cách trong tham số URL thường được mã hóa thành `%20` hoặc `+` theo cách tạo URL.

Nếu nội dung thuộc tính đến từ dữ liệu người dùng, hãy để thư viện dựng giao diện xử lý escape đúng ngữ cảnh hoặc gán qua các API DOM thích hợp. Riêng các thuộc tính URL như `href`/`src` vẫn cần kiểm tra đích và giao thức phù hợp; escape ký tự không tự làm một URL trở nên an toàn.

## 3. Ba kiểu giá trị cần phân biệt

### 3.1. Thuộc tính nhận chuỗi hoặc giá trị cụ thể

Phần lớn thuộc tính thường gặp dùng một chuỗi làm giá trị:

```html
<a href="/tai-lieu">Tài liệu</a>
<img src="/images/trang-chu.jpg" alt="Ảnh khu vực làm việc">
<input type="email" name="dia-chi-email" autocomplete="email">
<html lang="vi">
```

Mỗi thuộc tính có quy tắc riêng: `href` là URL, `alt` là văn bản thay thế, `type` chọn kiểu điều khiển, `lang` khai báo ngôn ngữ, `autocomplete` mô tả dữ liệu biểu mẫu phù hợp để tự điền. Một chuỗi đúng cú pháp vẫn có thể **sai ý nghĩa**; ví dụ `type="abc"` không tạo ra kiểu ô nhập tùy ý.

### 3.2. Thuộc tính Boolean: có mặt nghĩa là bật

Một số thuộc tính HTML là **Boolean** (ví dụ `disabled`, `required`, `checked`, `readonly`, `multiple`, `autofocus`). Đối với chúng, điều quan trọng là **có thuộc tính hay không**.

```html
<input type="email" name="email" required>
<input type="checkbox" name="dong-y" checked>
<button type="button" disabled>Đang xử lý</button>
```

Ba cách dưới đều khiến nút **bị vô hiệu hóa**:

```html
<button disabled>Gửi</button>
<button disabled="">Gửi</button>
<button disabled="disabled">Gửi</button>
```

Lỗi rất thường gặp:

```html
<!-- SAI VỀ Ý ĐỊNH: nút vẫn bị vô hiệu hóa -->
<button disabled="false">Gửi</button>

<!-- ĐÚNG: không khai báo disabled -->
<button>Gửi</button>
```

`disabled="false"` vẫn có thuộc tính `disabled`, nên trạng thái Boolean vẫn bật. Để tắt nó, cần **bỏ thuộc tính** (hoặc đặt thuộc tính DOM `element.disabled = false` bằng JavaScript).

### 3.3. Thuộc tính có tập giá trị và ARIA

Không phải thuộc tính nào trông giống đúng/sai cũng là Boolean. Một số thuộc tính nhận các **giá trị chuỗi được định nghĩa**, nên `"false"` là giá trị có ý nghĩa:

```html
<p contenteditable="false">Không được chỉnh sửa trực tiếp</p>
<div draggable="false">Không kéo phần tử này</div>
<button type="button" aria-expanded="false">Mở danh mục</button>
```

- `contenteditable` và `draggable` có các trạng thái được định nghĩa, trong đó `"false"` mang nghĩa rõ ràng.
- `aria-expanded="false"` diễn đạt trạng thái thu gọn cho công nghệ hỗ trợ; khi giao diện thực sự mở, trạng thái phải được cập nhật thành `"true"`.
- Những thuộc tính như `hidden` có quy tắc giá trị riêng trong HTML hiện đại; **đừng** suy luận kiểu thuộc tính chỉ từ tên gọi. Hãy tra định nghĩa của từng thuộc tính khi không chắc.

**Quy tắc nhớ:** với thuộc tính Boolean HTML, sự hiện diện quyết định trạng thái; với thuộc tính nhận chuỗi, giá trị văn bản quyết định ý nghĩa.

## 4. Thuộc tính phổ biến theo mục đích

### 4.1. Thuộc tính toàn cục

**Thuộc tính toàn cục (global attributes)** có thể sử dụng trên nhiều loại phần tử HTML:

| Thuộc tính | Vai trò | Ví dụ |
| --- | --- | --- |
| `id` | Định danh duy nhất trong tài liệu, dùng để liên kết nhãn, điều hướng, chọn phần tử. | `id="ho-ten"` |
| `class` | Một hoặc nhiều tên lớp, cách nhau bằng khoảng trắng; thường phục vụ CSS/JS. | `class="the noi-bat"` |
| `lang` | Ngôn ngữ nội dung, hỗ trợ phát âm và xử lý ngôn ngữ. | `lang="vi"` |
| `dir` | Hướng văn bản. | `dir="ltr"` |
| `title` | Thông tin bổ sung; không thay nhãn hoặc văn bản quan trọng. | `title="Xem chi tiết"` |
| `data-*` | Lưu dữ liệu tùy biến cho ứng dụng. | `data-trang-thai="moi"` |
| `tabindex` | Tham gia/thứ tự điều hướng bằng bàn phím. | `tabindex="0"` |

Ví dụ:

```html
<section id="bai-viet" class="noi-dung noi-bat" lang="vi" data-chu-de="html">
  <h2>Cú pháp thuộc tính</h2>
  <p>Đây là nội dung bằng tiếng Việt.</p>
</section>
```

Một `id` nên xuất hiện **một lần** trong toàn bộ tài liệu. Một giá trị `class` có thể chứa nhiều tên lớp và cùng tên lớp có thể lặp lại ở nhiều phần tử. Không đặt văn bản cần thiết chỉ trong `title`, vì tooltip không phải lúc nào cũng hiển thị hoặc có thể truy cập được trên mọi thiết bị. Với `tabindex`, thường ưu tiên phần tử tương tác gốc và tránh số dương vì dễ tạo thứ tự tab khó đoán.

Thuộc tính `data-*` có thể đọc bằng JavaScript; dữ liệu này là chuỗi, không tự biến thành số hoặc Boolean:

```html
<article id="tin-moi" data-state="draft">Bản nháp</article>

<script>
  const baiViet = document.querySelector("#tin-moi");
  console.log(baiViet.dataset.state); // "draft"
</script>
```

Trong JavaScript, `data-user-id` tương ứng với `element.dataset.userId`. Không dùng `data-*` để thay thế thuộc tính HTML chuẩn đã có sẵn ngữ nghĩa.

### 4.2. Thuộc tính đặc thù của phần tử

| Phần tử | Thuộc tính thường gặp | Ý nghĩa sử dụng |
| --- | --- | --- |
| `<a>` | `href`, `target`, `rel` | Đích và mối quan hệ của liên kết. |
| `<img>` | `src`, `alt`, `width`, `height`, `loading` | Nguồn ảnh, văn bản thay thế, kích thước dự kiến, cách tải ảnh. |
| `<label>` | `for` | Liên kết nhãn với `id` của điều khiển biểu mẫu. |
| `<input>` | `type`, `name`, `value`, `required`, `disabled`, `autocomplete` | Kiểu ô nhập, tên dữ liệu khi gửi, giá trị và ràng buộc. |
| `<button>` | `type`, `disabled` | Hành vi của nút và trạng thái tương tác. |
| `<form>` | `action`, `method` | Địa chỉ và phương thức gửi biểu mẫu. |
| `<meta>` | `charset`, `name`, `content` | Siêu dữ liệu của tài liệu. |
| `<link>` | `rel`, `href` | Quan hệ và vị trí tài nguyên liên kết. |

Các thuộc tính này có ý nghĩa trong **ngữ cảnh phần tử phù hợp**. Chẳng hạn `href` có tác dụng với liên kết `<a>`, còn một phần tử `<span href="/...">` không tự trở thành liên kết có thể điều hướng. Thêm `role` hoặc `aria-*` cũng không thay thế được hành vi HTML gốc.

Ví dụ nhãn biểu mẫu liên kết đúng với ô nhập:

```html
<label for="so-dien-thoai">Số điện thoại</label>
<input id="so-dien-thoai" name="soDienThoai" type="tel" autocomplete="tel" required>
```

`for="so-dien-thoai"` phải trùng với `id="so-dien-thoai"`. `name` là tên trường dữ liệu dùng khi gửi biểu mẫu, không có nhiệm vụ thay thế `id` trong liên kết nhãn. Với nút nằm trong `<form>`, nên ghi rõ `type="submit"` hoặc `type="button"` theo mục đích, vì `<button>` mặc định có thể gửi biểu mẫu.

## 5. Giá trị thuộc tính và DOM của trình duyệt

Trình duyệt đọc mã nguồn HTML, nhận diện thẻ và thuộc tính, rồi xây dựng **DOM (Document Object Model)**. Trong HTML DOM, tên thuộc tính chuẩn thường được chuẩn hóa thành chữ thường; những tham chiếu ký tự như `&amp;` được giải mã thành ký tự tương ứng.

JavaScript có thể đọc thuộc tính bằng:

```html
<button id="gui" type="button" disabled>Gửi</button>

<script>
  const nut = document.querySelector("#gui");

  console.log(nut.hasAttribute("disabled")); // true
  console.log(nut.getAttribute("type"));       // "button"

  nut.disabled = false;
  console.log(nut.hasAttribute("disabled")); // false
</script>
```

Cần phân biệt **HTML attribute** (giá trị được viết trong markup hoặc được đặt bằng API thuộc tính) với **DOM property** (trạng thái được biểu diễn trên đối tượng JavaScript). Chúng có liên hệ nhưng không phải lúc nào cũng đồng nhất.

Ví dụ điển hình là giá trị ô nhập:

```html
<input id="email" type="email" value="cu@example.com">

<script>
  const oNhap = document.querySelector("#email");

  oNhap.value = "moi@example.com";

  console.log(oNhap.getAttribute("value")); // "cu@example.com"
  console.log(oNhap.value);                 // "moi@example.com"
</script>
```

`value` viết trong HTML đặt **giá trị ban đầu**. Sau khi người dùng sửa nội dung hoặc JavaScript cập nhật `oNhap.value`, property phản ánh giá trị hiện tại; attribute ban đầu không nhất thiết thay đổi. Khi kiểm tra hành vi, chọn API phù hợp: `hasAttribute()` cho sự hiện diện, `getAttribute()` cho giá trị thuộc tính, property như `.value`/`.checked` cho trạng thái hiện tại của điều khiển.

## 6. Thuộc tính ảnh hưởng đến tải trang và khả năng dùng khi lỗi

Một số thuộc tính khiến trình duyệt bắt đầu tải tài nguyên trong quá trình phân tích tài liệu:

```html
<link rel="stylesheet" href="/css/site.css">
<img src="/images/huong-dan.png" alt="Sơ đồ các vùng nội dung của trang" width="640" height="360">
<script src="/js/site.js" defer></script>
```

- `href` trên `<link rel="stylesheet">` xác định tệp CSS cần tải; `src` trên `<img>` xác định ảnh.
- `src` trên `<script>` xác định tệp JavaScript; `defer` là thuộc tính Boolean, cho phép trình duyệt thực thi script cổ điển bên ngoài sau khi phân tích xong tài liệu mà không chặn quá trình phân tích theo cách thông thường.
- `width` và `height` của ảnh giúp trình duyệt dự trù tỉ lệ/khoảng không trước khi ảnh tải xong, giảm việc nội dung bị dịch chuyển.
- `loading="lazy"` có thể trì hoãn tải ảnh ngoài vùng nhìn ban đầu; không nên mặc định dùng cho ảnh quan trọng cần hiển thị ngay đầu trang.
- `alt` cung cấp văn bản thay thế cho người dùng công nghệ hỗ trợ và khi ảnh không hiển thị. Mô tả **thông tin mà ảnh mang lại**, không chỉ ghi “hình ảnh”.

Sơ đồ quan hệ đơn giản:

```text
HTML nguồn
  ├─ Thẻ + thuộc tính ──> Trình phân tích HTML ──> DOM
  └─ URL trong thuộc tính ──> Yêu cầu tài nguyên (CSS, ảnh, script...)
                                        └─ Chậm/lỗi tải: nội dung HTML gốc
                                           và văn bản thay thế vẫn cần hữu ích
```

HTML rõ nghĩa hỗ trợ cả khi CSS, JavaScript hoặc hình ảnh tải chậm. Vì vậy, dùng liên kết `<a href="...">` để điều hướng thật, dùng `<label>` cho ô nhập và đặt nội dung quan trọng trong văn bản HTML. Chỉ dùng JavaScript để bổ sung hành vi khi cần; không bắt người đọc phải chờ script để thấy toàn bộ nội dung cốt lõi.

## 7. Ví dụ hoàn chỉnh: trang có siêu dữ liệu, liên kết, ảnh và biểu mẫu

Ví dụ này cho thấy thuộc tính kết hợp với cấu trúc tài liệu có ngữ nghĩa:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Góc học HTML</title>
  </head>
  <body>
    <main id="noi-dung">
      <h1>Góc học HTML</h1>
      <p class="mo-ta">Tìm hiểu cách viết tài liệu dễ đọc và dễ sử dụng.</p>

      <a href="/bai-hoc?chu-de=html&amp;cap-do=co-ban">
        Xem bài HTML cơ bản
      </a>

      <figure>
        <img
          src="/images/cau-truc-trang.png"
          alt="Sơ đồ gồm phần đầu trang, nội dung chính và chân trang"
          width="640"
          height="360"
        >
        <figcaption>Ba vùng thường gặp của một trang web.</figcaption>
      </figure>

      <form action="/nhan-tai-lieu" method="post">
        <label for="email">Email nhận tài liệu</label>
        <input
          id="email"
          name="email"
          type="email"
          autocomplete="email"
          required
        >
        <button type="submit">Gửi yêu cầu</button>
      </form>
    </main>
  </body>
</html>
```

Đọc ví dụ theo mục đích:

1. `lang="vi"` khai báo ngôn ngữ chính của tài liệu; `charset="utf-8"` giúp giải mã văn bản; `name="viewport"` cùng `content="..."` điều khiển vùng hiển thị trên thiết bị.
2. `href` tạo liên kết điều hướng ngay cả khi không có JavaScript; `&amp;` giúp mã HTML thể hiện đúng dấu `&` trong URL có nhiều tham số.
3. `src`, `alt`, `width` và `height` khiến ảnh có nguồn tải, thông tin thay thế và kích thước dự kiến.
4. `for` và `id` gắn nhãn với ô nhập; `name="email"` xác định tên dữ liệu sẽ gửi; `type="email"` và `required` hỗ trợ kiểm tra dữ liệu đầu vào phía trình duyệt.
5. `action` và `method` xác định nơi gửi biểu mẫu. Để biểu mẫu thực sự lưu hoặc gửi dữ liệu, máy chủ tại `/nhan-tai-lieu` phải hỗ trợ yêu cầu `POST`; HTML riêng lẻ không tự tạo dịch vụ phía máy chủ.

Nếu cần thêm một ảnh trang trí, hãy quyết định giá trị `alt` theo chức năng của ảnh: `alt=""` khi ảnh không bổ sung thông tin; viết mô tả ngắn, chính xác khi ảnh có nội dung cần truyền đạt. Tránh lặp lại nguyên văn chú thích nếu không cần thiết.

## 8. Những lỗi thường gặp và cách sửa

| Viết dễ gây lỗi | Vì sao sai hoặc khó bảo trì | Cách sửa |
| --- | --- | --- |
| `<button disabled="false">Lưu</button>` | Thuộc tính Boolean vẫn có mặt, nút vẫn bị khóa. | Bỏ `disabled` khi muốn nút hoạt động. |
| `<a href=/tai lieu>Đọc</a>` | Giá trị không nháy bị tách ở dấu cách; URL bị hiểu sai. | `href="/tai%20lieu"` hoặc dùng đường dẫn không chứa khoảng trắng. |
| `<img src="/a.png">` | Ảnh thiếu `alt`; trình đọc màn hình không có thông tin thay thế phù hợp. | Thêm `alt="Mô tả..."` hoặc `alt=""` nếu hoàn toàn trang trí. |
| `<label for="email">Email</label><input id="mail">` | `for` không trùng với `id`; mất liên kết nhãn. | Đổi một bên để cả hai cùng giá trị. |
| `<div id="a" id="b">...</div>` | Lặp tên thuộc tính; trình phân tích HTML không giữ hai `id` độc lập. | Chỉ dùng một `id`. |
| `<p class="chu-do" class="in-dam">...</p>` | Lặp `class`; không cộng dồn hai thuộc tính như mong muốn. | `class="chu-do in-dam"`. |
| `<button aria-expanded="false">...</button>` nhưng bảng đã mở | Trạng thái ARIA không khớp giao diện thực tế. | Cập nhật `aria-expanded` khi trạng thái thay đổi. |
| `<span href="/tin-tuc">Tin tức</span>` | `span` không có hành vi điều hướng của liên kết. | Dùng `<a href="/tin-tuc">Tin tức</a>`. |

Các nguyên tắc trình bày mã nên áp dụng nhất quán:

- Tên thẻ/thuộc tính viết thường, giá trị trong dấu nháy kép, mỗi thuộc tính xuất hiện một lần trên một phần tử.
- Với thẻ dài, xuống dòng từng thuộc tính và thụt lề đều như ví dụ `<img>` ở trên.
- Dùng thuộc tính chuẩn và phần tử có ngữ nghĩa trước khi bổ sung `data-*`, `aria-*` hoặc JavaScript.
- Đặt nhãn văn bản dễ hiểu cho điều khiển và liên kết; không phụ thuộc duy nhất vào `title`, màu sắc, hình ảnh hay trạng thái tải tài nguyên.
- Không tự gắn mã JavaScript trực tiếp trong thuộc tính sự kiện như `onclick` cho các tương tác lớn; tách hành vi sang JavaScript để dễ kiểm soát và bảo trì.

## 9. Tự luyện tập và đối chiếu

### Bài 1 — Dự đoán trạng thái

Đọc ba đoạn mã:

```html
<input type="checkbox" checked="false">
<input type="text" readonly="">
<button type="button" aria-pressed="false">Yêu thích</button>
```

Hãy trả lời: ô kiểm có được đánh dấu không? Ô văn bản có cho phép sửa không? `aria-pressed="false"` có phải là thuộc tính Boolean HTML không?

### Bài 2 — Sửa một liên kết

Đoạn sau có giá trị chưa được viết rõ ràng:

```html
<a href=/tra-cuu?q=html&loai=co ban title=Tài liệu HTML>Đọc thêm</a>
```

Hãy sửa để đường dẫn tìm kiếm có tham số `q=html` và `loai=co ban`, cùng lời chú thích `Tài liệu HTML`.

### Bài 3 — Viết biểu mẫu tối thiểu

Tạo một nhãn “Họ tên”, một ô nhập văn bản bắt buộc và một nút gửi. Yêu cầu: nhãn liên kết đúng với ô nhập qua `for`/`id`; trường có `name="hoTen"`; nút có kiểu rõ ràng.

### Đáp án tự đối chiếu

**Bài 1:** Ô kiểm **được đánh dấu** vì `checked` đã có mặt, dù giá trị ghi `"false"`. Ô văn bản **không cho sửa** vì `readonly` đã có mặt. `aria-pressed` **không phải** thuộc tính Boolean HTML; chuỗi `"false"` biểu diễn trạng thái chưa nhấn của nút chuyển trạng thái, với điều kiện hành vi của nút được triển khai tương ứng.

**Bài 2:** Một cách sửa hợp lệ:

```html
<a
  href="/tra-cuu?q=html&amp;loai=co%20ban"
  title="Tài liệu HTML"
>
  Đọc thêm
</a>
```

`%20` biểu diễn dấu cách bên trong giá trị tham số URL; `&amp;` biểu diễn dấu phân cách `&` trong mã HTML. Dấu nháy bảo vệ toàn bộ giá trị `href` và `title`.

**Bài 3:** Một lời giải:

```html
<form action="/dang-ky" method="post">
  <label for="ho-ten">Họ tên</label>
  <input id="ho-ten" name="hoTen" type="text" required>
  <button type="submit">Gửi</button>
</form>
```

Địa chỉ `/dang-ky` là ví dụ minh họa và cần có máy chủ xử lý nếu muốn biểu mẫu hoạt động thực tế.

Khi tự kiểm tra bài viết HTML, hãy hỏi lần lượt: **Thuộc tính này thuộc phần tử nào? Nó có cần giá trị không? Nếu có, giá trị được trích dẫn và escape đúng chưa? Nó có mô tả đúng ý nghĩa/hành vi không? Khi tài nguyên tải chậm hoặc thất bại, người đọc còn sử dụng được nội dung chính không?** Trả lời được năm câu hỏi này giúp mã HTML rõ ràng, dễ tiếp cận và ổn định hơn.
