# data-* để gắn dữ liệu riêng với phần tử

Trong HTML, thuộc tính toàn cục **`data-*`** cho phép tác giả gắn **dữ liệu tùy chỉnh** vào một phần tử, chẳng hạn mã sản phẩm, trạng thái dùng để định dạng giao diện hoặc mã định danh phục vụ JavaScript. Dấu `*` là chỗ dành cho phần tên do tác giả đặt; không có thuộc tính cụ thể nào tên là `data-*`.

Ví dụ:

~~~html
<article data-product-id="sp-42" data-category="sach">
  <h2><a href="/san-pham/sp-42">Sổ tay HTML</a></h2>
  <p>Tài liệu học HTML căn bản.</p>
</article>
~~~

Phần tử `article` có hai thuộc tính tùy chỉnh: `data-product-id` và `data-category`. Chúng giúp script biết mã sản phẩm và nhóm nội dung, trong khi người đọc vẫn nhìn thấy tên, mô tả và liên kết của sản phẩm.

Đây là một phần của nhóm kiến thức **Thuộc tính toàn cục** trong module **WEB_HTML**. Mục tiêu chung là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu quá trình trình duyệt tạo DOM và bảo đảm nội dung cốt lõi vẫn sử dụng được khi CSS, JavaScript hoặc tài nguyên ngoài tải chậm hay gặp lỗi. `data-*` hỗ trợ các lớp xử lý đó, nhưng không thay thế vai trò của những phần tử và thuộc tính HTML đã có ý nghĩa chuẩn.

Sau bài này, bạn có thể:

- Viết thuộc tính `data-*` đúng cú pháp và đặt tên nhất quán.
- Đọc, cập nhật và xóa dữ liệu qua `element.dataset` và các API thuộc tính DOM.
- Hiểu quy tắc chuyển `data-product-id` thành `dataset.productId`, và các giá trị luôn được đọc dưới dạng chuỗi.
- Dùng `data-*` để lựa chọn phần tử hoặc thể hiện trạng thái định dạng trong CSS.
- Nhận ra giới hạn về ngữ nghĩa, khả năng tiếp cận, dữ liệu nhạy cảm, tính tin cậy và hiệu năng.
- Tạo một ví dụ vẫn đọc và điều hướng được khi JavaScript không chạy.

## 1. `data-*` là gì và khi nào nên dùng?

`data-*` là họ **thuộc tính dữ liệu tùy chỉnh** (*custom data attributes*) được phép dùng trên các phần tử HTML phù hợp. Tên bắt đầu bằng `data-`, theo sau là tên riêng do tác giả định nghĩa. Giá trị thuộc tính là **văn bản**:

~~~html
<li data-item-id="item-001" data-position="3" data-selected="false">
  Bài học đầu tiên
</li>
~~~

Trong ví dụ, `item-001` là mã một mục, `3` có thể được dùng làm thứ tự cho script, còn `false` là chuỗi biểu diễn trạng thái. Các thuộc tính này **không tự tạo hành vi**: một phần tử có `data-selected="true"` không tự động trở thành mục được chọn theo ngữ nghĩa, không được trình đọc màn hình thông báo là “được chọn” và cũng không tự thay đổi giao diện nếu không có CSS hoặc JavaScript sử dụng giá trị.

Các trường hợp sử dụng hợp lý:

| Nhu cầu | Ví dụ | Lý do phù hợp |
| --- | --- | --- |
| Liên kết phần tử với dữ liệu trong ứng dụng | `data-product-id="sp-42"` | Script có thể tra cứu sản phẩm được gắn với phần tử. |
| Gắn thông tin phục vụ một tương tác bổ sung | `data-action="save"` | Script biết hành động nào cần xử lý theo quy ước của ứng dụng. |
| Gắn trạng thái để CSS chọn phần tử | `data-state="loading"` | Có thể dùng bộ chọn thuộc tính để định dạng. |
| Gắn nhãn cho công cụ kiểm thử | `data-testid="checkout-button"` | Bộ kiểm thử có một mốc chọn phần tử ổn định nếu nhóm phát triển thống nhất cách dùng. |
| Gắn thông số hiển thị bổ sung | `data-layout="compact"` | Giúp mã giao diện chọn kiểu trình bày. |

**Không nên dùng `data-*` chỉ vì mọi thông tin đều có thể chuyển thành chuỗi.** Nếu HTML đã có thuộc tính hoặc phần tử chuẩn đúng chức năng, ưu tiên dùng chức năng chuẩn đó. Ví dụ, địa chỉ điều hướng thuộc `href` của `a`, văn bản thay thế cho hình thuộc `alt` của `img`, ngôn ngữ thuộc `lang` và trạng thái vô hiệu hóa của nút dùng `disabled`.

## 2. Cú pháp và quy ước đặt tên

Mẫu chung:

~~~html
<ten-phan-tu data-ten-rieng="gia-tri">Nội dung</ten-phan-tu>
~~~

Các quy tắc nên nắm:

1. Tên thuộc tính phải bắt đầu bằng `data-` và **có phần tên riêng không rỗng** phía sau.
2. Trong tài liệu HTML thông thường, nên dùng **chữ thường, chữ số và dấu gạch nối** cho phần tên, ví dụ `data-user-id`, `data-step-2`, `data-filter-state`.
3. Tên custom data attribute hợp lệ không chứa **chữ hoa ASCII**; khi phân tích mã HTML dạng `text/html`, trình duyệt thường chuẩn hóa tên thuộc tính chữ hoa ASCII thành chữ thường. Viết tên chữ thường ngay từ đầu để tránh nhầm lẫn khi truy cập bằng JavaScript.
4. Giá trị nên đặt trong dấu ngoặc kép; dấu cách và ký tự đặc biệt trong giá trị cần được mã hóa/escape đúng cú pháp HTML khi đưa từ dữ liệu bên ngoài vào trang.
5. Không đặt cùng một tên thuộc tính hai lần trên một thẻ: giá trị được giữ lại sau phân tích có thể không như ý định của tác giả.

Ví dụ nên dùng:

~~~html
<button type="button"
        data-action="add-to-cart"
        data-product-id="p-202"
        data-source="product-detail">
  Thêm vào giỏ
</button>
~~~

Ví dụ nên tránh:

~~~html
<!-- data- thiếu tên riêng; tên tùy chỉnh khó dùng nhất quán -->
<div data-="x"></div>

<!-- Không nên viết tên thuộc tính custom bằng chữ hoa -->
<div data-Product-ID="p-202"></div>

<!-- data-action xuất hiện hai lần trên cùng phần tử -->
<button data-action="save" data-action="delete">Thực hiện</button>
~~~

Một quy ước hữu ích là **`data-` + các từ ngăn bằng dấu gạch nối** (*kebab-case*) và đặt tên theo ý nghĩa dữ liệu: `data-order-id`, `data-validation-state`, `data-panel-target`. Tránh tên mơ hồ như `data-x`, `data-temp1` hoặc tên ngầm phụ thuộc vào vị trí phần tử trong trang.

### Thuộc tính toàn cục không có nghĩa mọi giá trị đều có ngữ nghĩa chuẩn

`data-*` thuộc nhóm thuộc tính có thể được tác giả sử dụng trên rất nhiều phần tử HTML. Tuy nhiên, trình duyệt **không quy định sẵn ý nghĩa** cho `data-action="save"` hay `data-state="active"`. Chúng chỉ có tác dụng nếu CSS, JavaScript hoặc công cụ liên quan được viết để hiểu các giá trị đó.

Ví dụ, một nút không trở nên vô hiệu hóa khi có `data-disabled="true"`:

~~~html
<!-- data-disabled chỉ là dữ liệu tùy chỉnh -->
<button type="button" data-disabled="true">Gửi</button>

<!-- disabled là thuộc tính HTML chuẩn với hành vi vô hiệu hóa -->
<button type="button" disabled>Gửi</button>
~~~

Ở mẫu đầu, nút vẫn có thể bấm. Ở mẫu thứ hai, trình duyệt áp dụng hành vi của `disabled`. Hai thuộc tính không thể hoán đổi cho nhau.

## 3. Đọc `data-*` bằng JavaScript: `dataset`

Mỗi phần tử HTML thông thường cung cấp thuộc tính DOM `dataset`, là một đối tượng kiểu **`DOMStringMap`** biểu diễn các thuộc tính `data-*` dưới dạng cặp khóa–giá trị chuỗi.

~~~html
<article id="course-card"
         data-course-id="html-basic"
         data-lesson-count="12"
         data-published="false">
  <h2>HTML căn bản</h2>
</article>
~~~

~~~javascript
const card = document.querySelector("#course-card");

console.log(card.dataset.courseId);    // "html-basic"
console.log(card.dataset.lessonCount);  // "12"
console.log(card.dataset.published);    // "false"
~~~

Trình duyệt ánh xạ tên từ dạng **`data-kebab-case`** sang **`dataset.camelCase`**. Quy tắc thường gặp: bỏ tiền tố `data-`, rồi với mỗi dấu gạch nối `-` đứng ngay trước một chữ thường ASCII, bỏ dấu gạch nối và viết hoa chữ đó.

| Trong HTML | Trong JavaScript |
| --- | --- |
| `data-id="42"` | `element.dataset.id` |
| `data-user-id="u-42"` | `element.dataset.userId` |
| `data-stock-count="0"` | `element.dataset.stockCount` |
| `data-form-step="2"` | `element.dataset.formStep` |
| `data-api-version="v2"` | `element.dataset.apiVersion` |

Với những tên lạ có dấu gạch nối không nằm trước chữ thường, dấu gạch nối có thể vẫn tồn tại trong tên khóa. Khi đó, dùng cú pháp dấu ngoặc vuông. Để mã dễ hiểu, nên thống nhất cách đặt tên đơn giản như các ví dụ trên.

### Mọi giá trị đều là chuỗi

`dataset` **không tự chuyển kiểu** số hoặc Boolean:

~~~html
<div id="inventory"
     data-stock="0"
     data-enabled="false"
     data-price="129000"></div>
~~~

~~~javascript
const inventory = document.querySelector("#inventory");

console.log(typeof inventory.dataset.stock);   // "string"
console.log(inventory.dataset.stock === 0);     // false
console.log(Boolean(inventory.dataset.enabled)); // true!

const stock = Number(inventory.dataset.stock);
const enabled = inventory.dataset.enabled === "true";
const price = Number(inventory.dataset.price);

console.log(stock);   // 0
console.log(enabled); // false
console.log(price);   // 129000
~~~

`Boolean("false")` trả về `true` vì mọi chuỗi không rỗng đều có giá trị truthy trong JavaScript. Nếu cần số, phải chuyển đổi và **kiểm tra dữ liệu trước khi sử dụng**:

~~~javascript
const rawStock = inventory.dataset.stock;
const parsedStock = Number(rawStock);

if (
  rawStock !== undefined &&
  rawStock.trim() !== "" &&
  Number.isInteger(parsedStock) &&
  parsedStock >= 0
) {
  console.log("Tồn kho hợp lệ:", parsedStock);
} else {
  console.error("Giá trị tồn kho không hợp lệ");
}
~~~

Thao tác này kiểm tra giá trị phía giao diện; hệ thống phía máy chủ vẫn phải xác nhận tồn kho thực tế trước khi xử lý đặt hàng.

### Phân biệt giá trị rỗng với thuộc tính không tồn tại

~~~html
<div id="sample" data-note=""></div>
~~~

~~~javascript
const sample = document.querySelector("#sample");

console.log(sample.dataset.note);      // ""
console.log(sample.dataset.missing);   // undefined
console.log(sample.hasAttribute("data-note")); // true
console.log(Object.hasOwn(sample.dataset, "note")); // true
~~~

Không nên kiểm tra `if (sample.dataset.note)` khi ứng dụng cần phân biệt **chuỗi rỗng** và **thuộc tính chưa tồn tại**, vì cả `""` và `undefined` đều falsy. Có thể dùng `hasAttribute` hoặc `Object.hasOwn` tùy nhu cầu.

## 4. Ghi, cập nhật và xóa giá trị

`dataset` là một giao diện **hai chiều**: thay đổi trên DOM được phản ánh thành thuộc tính HTML và ngược lại.

~~~html
<div id="progress" data-step="1">Bắt đầu</div>
~~~

~~~javascript
const progress = document.querySelector("#progress");

// data-step="2"
progress.dataset.step = "2";

// Tạo data-state="active"
progress.dataset.state = "active";

// Đọc qua API thuộc tính thông thường
console.log(progress.getAttribute("data-state")); // "active"

// Cập nhật theo tên thuộc tính HTML
progress.setAttribute("data-step", "3");
console.log(progress.dataset.step); // "3"

// Xóa hoàn toàn thuộc tính
delete progress.dataset.state;
progress.removeAttribute("data-step");
~~~

**Gán giá trị không phải chuỗi sẽ được chuyển thành chuỗi**:

~~~javascript
progress.dataset.count = 5;
console.log(progress.dataset.count); // "5"

progress.dataset.ready = false;
console.log(progress.dataset.ready); // "false"

progress.dataset.optional = null;
console.log(progress.dataset.optional); // "null"
~~~

Do đó, gán `null` **không tương đương** xóa thuộc tính. Muốn xóa, dùng `delete element.dataset.key` hoặc `removeAttribute("data-key")`.

Nên ưu tiên `element.dataset.someKey` cho tên khóa camelCase đơn giản. Có thể dùng `getAttribute`, `setAttribute`, `hasAttribute` và `removeAttribute` khi cần thao tác bằng đúng tên thuộc tính HTML hoặc cần phân biệt thuộc tính tồn tại hay không.

## 5. Dùng `data-*` trong CSS

CSS có thể chọn phần tử dựa trên việc một thuộc tính tồn tại hoặc có giá trị cụ thể:

~~~html
<div class="notice" data-state="success">
  Tệp đã được lưu.
</div>
<div class="notice" data-state="error">
  Không thể kết nối đến máy chủ.
</div>
~~~

~~~css
/* Chọn mọi phần tử có thuộc tính data-state */
[data-state] {
  border: 1px solid currentColor;
  padding: 0.75rem;
}

/* Chọn phần tử có giá trị cụ thể */
.notice[data-state="success"] {
  border-style: solid;
}

.notice[data-state="error"] {
  border-style: dashed;
}
~~~

CSS chỉ thay đổi **cách trình bày**. Chọn một phần tử bằng `[data-state="error"]` không tự tạo ngữ nghĩa “lỗi” cho công nghệ hỗ trợ. Nếu người dùng cần nhận biết thông báo lỗi được cập nhật động, cần xem xét thông báo văn bản và cơ chế thích hợp như `role="alert"` hoặc vùng thông báo sống `aria-live` tùy ngữ cảnh.

Có thể dùng hàm CSS `attr()` trong những ngữ cảnh được hỗ trợ để tạo nội dung trình bày bằng giá trị thuộc tính, chẳng hạn:

~~~html
<span class="badge" data-label="Mới">Sản phẩm mới</span>
~~~

~~~css
.badge::after {
  content: " (" attr(data-label) ")";
}
~~~

Văn bản sinh ra bằng pseudo-element có thể được công nghệ hỗ trợ xử lý khác nhau giữa các môi trường. **Không đặt thông tin quan trọng duy nhất ở `data-label` rồi chỉ hiển thị bằng `::before`/`::after`.** Trong ví dụ, nội dung chính “Sản phẩm mới” đã hiện hữu trong HTML.

## 6. `data-*` khác gì `id`, `class`, `name`, `aria-*` và thuộc tính chuẩn?

Các thuộc tính này cùng xuất hiện trong thẻ mở nhưng đảm nhận những nhiệm vụ khác nhau:

| Cơ chế | Vai trò chính | Ví dụ |
| --- | --- | --- |
| `id` | Định danh duy nhất một phần tử trong tài liệu; dùng với liên kết mảnh, nhãn và truy cập DOM. | `id="checkout"` |
| `class` | Gắn nhóm tên phục vụ CSS, script và quy ước giao diện. | `class="card featured"` |
| `name` | Đặt tên điều khiển để tham gia dữ liệu gửi từ biểu mẫu và một số cơ chế HTML khác. | `name="email"` |
| `data-*` | Lưu dữ liệu tùy chỉnh theo quy ước ứng dụng. | `data-product-id="p-42"` |
| `aria-*` | Cung cấp thông tin về trạng thái, thuộc tính hoặc quan hệ tiếp cận theo các quy tắc ARIA. | `aria-expanded="false"` |
| Thuộc tính HTML chuẩn | Tạo ý nghĩa/hành vi mà trình duyệt đã định nghĩa. | `href`, `disabled`, `checked`, `required`, `alt` |

Ví dụ với nút điều khiển:

~~~html
<button id="faq-toggle"
        type="button"
        aria-controls="faq-answer"
        aria-expanded="false"
        data-animation="fade">
  Hiển thị câu trả lời
</button>
<div id="faq-answer" hidden>
  HTML mô tả cấu trúc và ý nghĩa nội dung.
</div>
~~~

`data-animation="fade"` chỉ là gợi ý cho code giao diện. Trạng thái mở/đóng có ý nghĩa tiếp cận được biểu diễn bằng `aria-expanded`, còn `hidden` xác định vùng nội dung hiện đang ẩn. Nếu JavaScript tạo tương tác, nó phải cập nhật **cả trạng thái ARIA và trạng thái hiển thị thực tế**; đổi `data-animation` một mình là chưa đủ. Trong một trang cần vùng mở rộng hoạt động ngay cả khi JavaScript thất bại, có thể dùng phần tử HTML chuẩn `<details>` và `<summary>` thay cho cơ chế tùy chỉnh:

~~~html
<details data-display-style="compact">
  <summary>Câu hỏi thường gặp</summary>
  <p>Phần giải thích vẫn có thể mở và đóng mà không cần JavaScript.</p>
</details>
~~~

Ở đây, `data-display-style` chỉ là thông số bổ sung cho cách trình bày; `details` và `summary` tự cung cấp tương tác cơ bản cùng ngữ nghĩa phù hợp.

### Phần tử `<data>` không phải họ thuộc tính `data-*`

HTML còn có một **phần tử** tên là `data`, dùng để gắn một giá trị có thể đọc bằng máy với nội dung:

~~~html
<p>Giá bán: <data value="129000">129.000 đồng</data></p>
~~~

`<data value="...">` là phần tử mang ngữ nghĩa riêng; `data-price="129000"` là thuộc tính tùy chỉnh, chỉ có ý nghĩa theo quy ước của ứng dụng. Khi thể hiện thời điểm/ngày tháng có nghĩa máy đọc được, hãy xem xét phần tử `time` cùng thuộc tính `datetime` phù hợp.

## 7. Ví dụ thực tế: danh sách sản phẩm vẫn dùng được khi JavaScript lỗi

Mục tiêu: gắn mã sản phẩm để JavaScript có thể ghi nhận thao tác của người dùng, trong khi tên, giá và liên kết sản phẩm vẫn là HTML có ý nghĩa.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Danh sách sản phẩm</title>
    <link rel="stylesheet" href="/assets/products.css">
    <script src="/assets/products.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Danh sách sản phẩm</h1>
      <ul id="products">
        <li data-product-id="p-101" data-category="hoc-tap">
          <h2><a href="/san-pham/p-101">Sổ tay HTML</a></h2>
          <p>Giá: <data value="129000">129.000 đồng</data></p>
        </li>
        <li data-product-id="p-102" data-category="hoc-tap">
          <h2><a href="/san-pham/p-102">Thẻ ghi nhớ HTML</a></h2>
          <p>Giá: <data value="59000">59.000 đồng</data></p>
        </li>
      </ul>
    </main>
  </body>
</html>
~~~

Mã script minh họa đọc `data-product-id` khi người dùng chọn một liên kết, không cản trở hành vi điều hướng của trình duyệt:

~~~javascript
const products = document.querySelector("#products");

if (products) {
  products.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;

    const link = target.closest("a[href]");
    if (!link || !products.contains(link)) return;

    const item = link.closest("li[data-product-id]");
    if (!item || !products.contains(item)) return;

    const productId = item.dataset.productId;
    console.log("Người dùng chọn sản phẩm:", productId);
    // Có thể bổ sung logic phân tích tương tác phù hợp với ứng dụng.
  });
}
~~~

Mã này sử dụng **ủy quyền sự kiện** (*event delegation*): thay vì gắn listener cho từng liên kết, ta lắng nghe sự kiện trên danh sách `ul` rồi dùng `closest()` tìm phần tử liên quan. Kiểm tra `contains()` giúp bảo đảm liên kết và mục được tìm thấy nằm trong danh sách đang xử lý.

Nếu JavaScript không tải được, sự kiện tùy chọn sẽ không được ghi nhận, nhưng **liên kết `href` vẫn hoạt động**. Nếu CSS không tải được, tiêu đề, danh sách và giá vẫn có thể đọc. Nếu người dùng dùng trình đọc màn hình, các phần tử `h1`, `h2`, `ul`, `li`, `a` cung cấp cấu trúc và liên kết rõ ràng. Đó là cách sử dụng `data-*` để **bổ sung khả năng** mà không bắt nội dung quan trọng phụ thuộc vào script.

Trong ứng dụng thật, đường dẫn `/san-pham/p-101` cần được máy chủ xử lý và dữ liệu giá cần được kiểm tra ở nguồn có thẩm quyền; thuộc tính HTML chỉ chứa bản sao phục vụ hiển thị hoặc tương tác phía khách.

## 8. Dữ liệu `data-*` có thể đọc và sửa: các giới hạn quan trọng

### 8.1. Không lưu bí mật, thông tin riêng tư hoặc quyền truy cập

Mọi thuộc tính `data-*` được gửi xuống trình duyệt đều có thể bị xem trong **View Source**, **Developer Tools** và thông qua JavaScript. Người dùng cũng có thể sửa giá trị trong DOM cục bộ.

Không đặt vào thuộc tính:

- Token đăng nhập, khóa API riêng, mật khẩu hoặc mã bí mật.
- Thông tin cá nhân không cần thiết cho giao diện.
- Quyết định phân quyền, số tiền thanh toán hoặc mức giảm giá được tin tưởng trực tiếp tại máy chủ.

Ví dụ, `data-role="admin"` **không chứng minh** người dùng có quyền quản trị; `data-price="1000"` **không phải** giá thanh toán có thể tin cậy. Máy chủ phải kiểm tra quyền truy cập, tồn kho và các giá trị nghiệp vụ quan trọng bằng nguồn dữ liệu đáng tin.

### 8.2. Tránh đưa dữ liệu tùy chỉnh vào `innerHTML` không kiểm soát

Một cách cập nhật an toàn hơn khi cần hiển thị chuỗi nhập từ người dùng:

~~~javascript
const message = document.querySelector("#message");
const userInput = '<img src=x onerror=alert(1)>';

if (message) {
  message.textContent = userInput;
  message.dataset.lastInput = userInput;
}
~~~

`textContent` hiển thị chuỗi như văn bản; phép gán `dataset.lastInput` lưu chuỗi dưới dạng giá trị thuộc tính DOM. Không ghép dữ liệu không tin cậy trực tiếp vào chuỗi `innerHTML`, vì dữ liệu có thể bị phân tích thành thẻ hoặc mã chạy trong trang. Khi tạo HTML phía máy chủ, cũng phải escape đúng dữ liệu được đặt trong giá trị thuộc tính.

### 8.3. Không dùng `data-*` làm kho dữ liệu lớn hoặc nguồn sự thật

`data-*` thích hợp cho **dữ liệu nhỏ, gắn trực tiếp với một phần tử**. Nếu cần danh sách hàng nghìn mục, trạng thái ứng dụng phức tạp hoặc đối tượng lồng nhau, hãy cân nhắc state JavaScript, dữ liệu trả từ API hoặc nguồn lưu trữ phù hợp.

Có thể đặt JSON đã được escape đúng vào thuộc tính, nhưng điều đó khiến HTML dài, khó đọc và dễ xảy ra lỗi dấu nháy hoặc đồng bộ trạng thái:

~~~html
<!-- Có thể đọc, nhưng không nên lạm dụng khi dữ liệu phức tạp -->
<div data-filters='{"category":"books","page":2}'></div>
~~~

~~~javascript
const el = document.querySelector("[data-filters]");

if (el) {
  try {
    const filters = JSON.parse(el.dataset.filters);
    console.log(filters.category, filters.page);
  } catch (error) {
    console.error("Dữ liệu bộ lọc không đúng JSON", error);
  }
}
~~~

`JSON.parse()` chỉ chuyển chuỗi sang cấu trúc JavaScript; dữ liệu sau khi parse vẫn cần kiểm tra kiểu, miền giá trị và quyền sử dụng theo nhu cầu của ứng dụng.

### 8.4. Cân nhắc chi phí cập nhật DOM

Thay đổi `dataset` làm thay đổi thuộc tính DOM tương ứng, có thể kích hoạt quy tắc CSS dựa trên thuộc tính hoặc các bộ quan sát thuộc tính (*MutationObserver*) đang theo dõi. Với cập nhật liên tục và quy mô lớn, nên tránh viết đi viết lại nhiều thuộc tính không cần thiết. `data-*` rất hữu ích cho trạng thái hiển thị có phạm vi nhỏ, nhưng không phải lựa chọn mặc định cho mọi thay đổi trong bộ nhớ.

## 9. Các lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Dùng `data-selected="true"` và nghĩ rằng trình đọc màn hình nhận biết trạng thái chọn. | Thiếu ngữ nghĩa tiếp cận. | Dùng phần tử/thuộc tính chuẩn phù hợp và cập nhật ARIA khi cần; chỉ dùng `data-*` cho metadata bổ sung. |
| Kiểm tra `if (el.dataset.enabled)` khi giá trị là `"false"`. | Chuỗi `"false"` vẫn truthy. | So sánh `el.dataset.enabled === "true"`. |
| So sánh `el.dataset.count === 5`. | Một bên là chuỗi, bên kia là số. | Chuyển `Number(...)` rồi kiểm tra tính hợp lệ. |
| Dùng `el.dataset.product-id`. | JavaScript hiểu dấu gạch nối là toán tử trừ. | Dùng `el.dataset.productId` hoặc truy cập khóa qua ngoặc vuông khi cần. |
| Gán `el.dataset.note = null` rồi tưởng thuộc tính biến mất. | Giá trị được chuyển thành chuỗi `"null"`. | Dùng `delete el.dataset.note` hoặc `removeAttribute("data-note")`. |
| Chỉ đặt URL trong `data-href` trên một `div`. | Không có liên kết HTML gốc; người dùng khó điều hướng khi script lỗi. | Dùng `<a href="...">` cho điều hướng thật. |
| Đặt giá bán hoặc phân quyền trong `data-*` rồi tin tuyệt đối. | Người dùng có thể sửa dữ liệu ở trình duyệt. | Kiểm tra dữ liệu nghiệp vụ và quyền ở máy chủ. |
| Dùng bộ chọn CSS `[data-state="error"]` nhưng không có thông báo bằng văn bản. | Người dùng có thể không hiểu sự cố khi CSS lỗi hoặc sử dụng công nghệ hỗ trợ. | Cung cấp thông báo văn bản và cơ chế thông báo tiếp cận phù hợp. |

## 10. Thực hành

### Bài 1 — Đọc và chuyển kiểu

Cho HTML:

~~~html
<section id="lesson"
         data-lesson-id="html-05"
         data-duration-minutes="30"
         data-completed="false">
  <h2>Thuộc tính toàn cục</h2>
</section>
~~~

Hãy viết JavaScript đọc ba giá trị bằng `dataset`, chuyển số phút thành số, chuyển trạng thái hoàn thành thành Boolean và nêu kết quả `Boolean(section.dataset.completed)`.

### Bài 2 — Sửa cú pháp và hành vi

Cho:

~~~html
<button id="confirm" type="button" data-ready="false">Xác nhận</button>
~~~

~~~javascript
const button = document.querySelector("#confirm");

if (button.dataset.ready) {
  console.log("Có thể xác nhận");
}
~~~

Vì sao điều kiện đang cho kết quả sai? Hãy sửa điều kiện. Nếu nút thật sự chưa được phép sử dụng, nên bổ sung thuộc tính HTML chuẩn nào để trình duyệt vô hiệu hóa nút?

### Bài 3 — Cập nhật thuộc tính

Cho:

~~~html
<div id="task" data-task-id="t-18" data-state="pending">Đang chờ xử lý</div>
~~~

Hãy dùng `dataset` để đổi `data-state` thành `done`, tạo `data-priority="high"`, rồi xóa hoàn toàn `data-priority`. Kiểm tra rằng `data-task-id` không thay đổi.

### Bài 4 — Giữ trang hoạt động khi tải lỗi

Viết một khối sản phẩm chứa:

- Mã sản phẩm `sku-07` dưới dạng `data-product-id`.
- Tên sản phẩm “Sổ tay học HTML” dưới dạng tiêu đề.
- Liên kết thật đến `/san-pham/sku-07`.
- Giá bán hiển thị “79.000 đồng”.

Giải thích phần nào là dữ liệu tùy chỉnh dành cho script, và phần nào vẫn đọc/điều hướng được khi JavaScript và CSS không hoạt động.

### Đáp án tự đối chiếu

**Bài 1:**

~~~javascript
const section = document.querySelector("#lesson");
const lessonId = section.dataset.lessonId;             // "html-05"
const duration = Number(section.dataset.durationMinutes); // 30
const completed = section.dataset.completed === "true";   // false

console.log(Boolean(section.dataset.completed)); // true
~~~

Giá trị `Boolean("false")` là `true` vì `"false"` là chuỗi không rỗng. `lessonId` là chuỗi, `duration` là số, `completed` là Boolean.

**Bài 2:**

~~~javascript
const button = document.querySelector("#confirm");

if (button.dataset.ready === "true") {
  console.log("Có thể xác nhận");
}
~~~

Nếu nút không được phép bấm, hãy dùng `disabled` để có hành vi vô hiệu hóa gốc của HTML:

~~~html
<button id="confirm" type="button" disabled data-ready="false">
  Xác nhận
</button>
~~~

Trạng thái `data-ready` chỉ là dữ liệu bổ sung; khi thay đổi tính khả dụng của nút bằng JavaScript, trạng thái `disabled` thực tế cũng phải được cập nhật.

**Bài 3:**

~~~javascript
const task = document.querySelector("#task");
task.dataset.state = "done";
task.dataset.priority = "high";
delete task.dataset.priority;

console.log(task.dataset.state); // "done"
console.log(task.hasAttribute("data-priority")); // false
console.log(task.dataset.taskId); // "t-18"
~~~

**Bài 4:** Một lời giải phù hợp:

~~~html
<article data-product-id="sku-07">
  <h2><a href="/san-pham/sku-07">Sổ tay học HTML</a></h2>
  <p>Giá: <data value="79000">79.000 đồng</data></p>
</article>
~~~

`data-product-id` lưu mã riêng để script hoặc công cụ khác xử lý. Tên trong `h2`, liên kết `a href` và giá hiển thị trong `p` vẫn có ý nghĩa và có thể dùng khi script không chạy. Phần tử `data` với `value="79000"` cung cấp giá trị máy đọc được, khác với thuộc tính tùy chỉnh `data-product-id`.

## Ghi nhớ

- **`data-*` là thuộc tính toàn cục chứa dữ liệu tùy chỉnh**: tên bắt đầu bằng `data-` và có phần tên riêng, giá trị được biểu diễn dưới dạng chuỗi.
- `element.dataset` ánh xạ `data-user-id` thành `dataset.userId`; đọc, ghi và xóa dữ liệu sẽ thao tác trên thuộc tính DOM tương ứng.
- `dataset` **không tự chuyển kiểu** số hoặc Boolean. Chuỗi `"false"` vẫn truthy, gán `null` tạo chuỗi `"null"` và xóa thuộc tính phải dùng `delete` hoặc `removeAttribute`.
- CSS có thể dùng bộ chọn `[data-state="..."]`, nhưng metadata tùy chỉnh **không thay thế** `href`, `disabled`, `alt`, `aria-*` hay các phần tử mang ngữ nghĩa.
- Giá trị `data-*` **công khai và có thể bị chỉnh sửa phía trình duyệt**. Không lưu bí mật hoặc dùng chúng làm căn cứ tin cậy cho phân quyền, thanh toán và các quyết định nghiệp vụ.
- Đặt thông tin và hành động chính trong HTML có ngữ nghĩa; sử dụng `data-*` để bổ sung cách xử lý. Khi CSS, script hoặc hình ảnh gặp lỗi, trang vẫn nên có văn bản đọc được và liên kết hoạt động.
