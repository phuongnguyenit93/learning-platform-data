# script type module, phạm vi mô-đun và tải các phụ thuộc

Trong chương **CSS và JavaScript trong HTML** của học phần **WEB_HTML**, chúng ta tìm hiểu cách đưa JavaScript vào trang bằng `<script type="module">`, phạm vi riêng của mỗi mô-đun và cách trình duyệt tải một **đồ thị phụ thuộc** thông qua `import` / `export`. Đây không chỉ là việc thay một thuộc tính trên thẻ `script`: nó ảnh hưởng đến thứ tự thực thi, thời điểm DOM sẵn sàng, cách giải quyết URL, chính sách tải từ nguồn khác, xử lý lỗi và thiết kế trang khi một tài nguyên không đến được.

Giả sử một trang bài học có biểu mẫu phản hồi. Phần HTML cung cấp `label`, `textarea` và nút Gửi; một mô-đun JavaScript bổ sung bộ đếm ký tự và thông báo trạng thái. Nếu mô-đun tải chậm, người dùng vẫn nên đọc và nhập được nội dung. Nếu một tệp phụ thuộc trả về lỗi 404, **biểu mẫu cơ bản vẫn có thể sử dụng**, thay vì biến thành một trang trống.

Bài học gắn với mục tiêu **WEB_HTML**: xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận với cấu trúc, biểu mẫu và liên kết rõ ràng; hiểu trình duyệt phân tích HTML, tạo DOM và tải tài nguyên; thiết kế nội dung bền vững khi mạng chậm hoặc gặp lỗi.

Sau bài học, bạn có thể:

- Phân biệt **classic script** và **module script**, cũng như tác động của `defer` và `async`.
- Viết `<script type="module" src="...">` và mô-đun inline đúng cú pháp.
- Giải thích **phạm vi mô-đun**, strict mode, khác biệt với biến toàn cục và cách `export` / `import` chia sẻ chức năng.
- Đọc **đồ thị phụ thuộc tĩnh**, hiểu việc giải quyết URL tương đối theo **URL của mô-đun nhập**, không luôn theo URL của trang HTML.
- Sử dụng `import()` động và **import map** cho trường hợp phù hợp.
- Mô tả điều kiện tải qua HTTP(S), **CORS**, **MIME type**, cách chạy với máy chủ local thay vì trông đợi mọi mô-đun hoạt động trên `file://`.
- Giải thích `DOMContentLoaded`, tác động của mô-đun đồng bộ theo cơ chế trì hoãn mặc định và ngoại lệ `async`.
- Thêm `modulepreload` có cân nhắc; phân biệt **tải trước** với **thực thi**.
- Kiểm thử lỗi phụ thuộc, đường dẫn sai, thứ tự đánh giá và khả năng dùng trang khi JS không chạy.

## 1. Từ script cổ điển đến JavaScript module

Một **classic script** được khai báo bằng `<script>` (hoặc `type` phù hợp kiểu JavaScript cổ điển):

```html
<script src="/js/legacy.js"></script>
```

Một **module script** được đánh dấu:

```html
<script type="module" src="/js/main.js"></script>
```

Hoặc viết inline:

```html
<script type="module">
  const message = "Xin chào từ mô-đun";
  console.log(message);
</script>
```

Điểm cốt lõi là `type="module"` khiến trình duyệt xử lý mã theo **ngữ nghĩa ECMAScript module**. Mã có thể dùng các khai báo `import` và `export` theo quy tắc mô-đun. Trình duyệt có thể tải cả những mô-đun phụ thuộc mà không cần thêm một thẻ `script` cho từng tệp.

### Bảng so sánh nhanh

| Đặc điểm | Classic script | Module script |
| --- | --- | --- |
| Khai báo trong HTML | `<script src="...">` | `<script type="module" src="...">` |
| Khả năng dùng `import` / `export` tĩnh | Không theo cú pháp của classic script | Có |
| Phạm vi ở mức tệp | Script cổ điển có những khai báo top-level có thể tương tác với global scope theo quy tắc JS | Có **module scope** riêng; khai báo top-level không tự trở thành thuộc tính `window` |
| Strict mode | Không mặc định cho toàn bộ mã cổ điển | **Mặc định** |
| Thời điểm thực thi mặc định khi gặp trong HTML | Thường thực thi tại vị trí parser gặp, có thể chặn quá trình phân tích | Theo cơ chế **trì hoãn** cho tới khi tài liệu được phân tích, đồng thời tải đồ thị phụ thuộc |
| `defer` | Có ý nghĩa cho classic script ngoài khi được dùng đúng | Không cần; module script đã có hành vi trì hoãn mặc định |
| `async` | Tải/thực thi bất đồng bộ theo điều kiện | Có thể khiến module và các phụ thuộc được đánh giá khi sẵn sàng, không chờ thứ tự trì hoãn thông thường |
| Tải mô-đun phụ thuộc | Phải dùng cơ chế khác hoặc loader riêng | Trình duyệt hỗ trợ đồ thị `import` trực tiếp |
| CORS đối với tải script ngoài | Classic script thông thường có thể dùng kiểu tải không đòi tài nguyên cung cấp CORS, tùy tình huống | Module script sử dụng cơ chế tải mô-đun chịu quy tắc **CORS** |

**Không hiểu nhầm:** classic script không đồng nghĩa “luôn đồng bộ”. Script cổ điển cũng có `defer` và `async`; module script cũng có những cách thực thi động. Bài học tập trung vào **mặc định và cách lựa chọn đúng**.

## 2. Khai báo module trong HTML: inline và external

### Module inline

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Module inline</title>
</head>
<body>
  <main>
    <h1>Giới thiệu mô-đun</h1>
    <p id="thong-bao">Nội dung ban đầu vẫn đọc được.</p>
  </main>

  <script type="module">
    const output = document.querySelector("#thong-bao");
    output.textContent = "JavaScript module đã chạy.";
  </script>
</body>
</html>
```

Ở ví dụ này, nội dung ban đầu là một đoạn văn có nghĩa. Nếu script không thực thi, người dùng vẫn đọc được câu ban đầu. Nếu script hoạt động, mô-đun thay đổi văn bản để minh họa việc nâng cấp.

### Module đặt trong tệp riêng

HTML:

```html
<script type="module" src="/js/main.js"></script>
```

Nội dung tệp `/js/main.js`:

```js
const output = document.querySelector("#thong-bao");
if (output) {
  output.textContent = "Đã chạy mô-đun từ tệp bên ngoài.";
}
```

**Tệp đường dẫn `/js/main.js` chỉ là ví dụ.** Khi chạy thực tế, máy chủ phải cung cấp đúng tệp và trả về nội dung JavaScript với kiểu MIME hợp lệ. Nếu không, module sẽ không chạy.

### Một số lưu ý về cú pháp

- `type="module"` là chuỗi định danh chế độ module của thẻ script; không viết `type="text/module"`.
- Một script module inline **có thể** sử dụng `import` tĩnh, nhưng những đường dẫn import vẫn phải được trình duyệt giải quyết và tải thành công.
- Một script module ngoài dùng `src` không được hiểu là nơi để đặt thêm nội dung JavaScript inline tùy ý; hãy đặt mã ở tệp được tham chiếu hoặc dùng một script inline riêng.
- Mô-đun trong ví dụ **không cần** thêm `defer`.
- Nếu script chỉ bổ sung hành vi, đừng dùng `document.write()` để tạo toàn bộ trang dựa vào thứ tự parser.

## 3. Phạm vi mô-đun: tên ở top-level không tự nằm trên `window`

Xét một module inline:

```html
<script type="module">
  const moduleMessage = "Xin chào";
  let count = 0;

  function increase() {
    count += 1;
    return count;
  }

  console.log(increase());             // 1
  console.log(window.moduleMessage);   // undefined
  console.log(window.increase);        // undefined
</script>
```

Các khai báo top-level thuộc **phạm vi mô-đun** và không tự được đặt thành property trên `window`. Điều này hạn chế xung đột tên giữa các tệp.

### Đối chiếu với classic script

Trong classic script được chạy như mã script toàn cục, một khai báo top-level như:

```html
<script>
  var classicNumber = 7;
  function classicHello() {
    return "Xin chào";
  }

  console.log(window.classicNumber);  // 7 trong môi trường này
  console.log(window.classicHello()); // "Xin chào"
</script>
```

có thể tạo các binding có property tương ứng trên đối tượng global. **Không suy rộng** rằng *mọi* khai báo trong classic script đều thành `window` property: `let`, `const`, cú pháp block và các môi trường thực thi có quy tắc khác.

### Cách chia sẻ biến đúng: export và import

Thay vì cố tìm mọi thứ trên `window`:

```js
// counter.js
let count = 0;

export function increment() {
  count += 1;
  return count;
}

export function currentCount() {
  return count;
}
```

```js
// main.js
import { increment, currentCount } from "./counter.js";

console.log(increment());    // 1
console.log(currentCount()); // 1
```

Mô-đun `main.js` nhận những chức năng **được xuất tường minh**. Nó không phải đoán một tên toàn cục được tạo bởi thẻ `script` nào chạy trước.

**Lưu ý:** các ví dụ nhiều tệp trong bài là **đoạn mã minh họa**. Khi triển khai, bạn đặt chúng vào các tệp thực đúng đường dẫn trên máy chủ; bài học không tạo thêm tệp trong dự án.

## 4. Module chạy ở strict mode mặc định

ECMAScript modules được đánh giá dưới **strict mode**, không cần thêm chuỗi `"use strict"`.

Ví dụ:

```js
// Đây là nội dung một module:
const total = 10;
console.log(total);

// Ở top-level của module:
console.log(this); // undefined
```

Trong module, giá trị `this` ở top-level là `undefined`; không nên dựa vào `this === window` như một số ví dụ classic script cũ.

Nếu viết:

```js
// Dòng sau gây ReferenceError khi chạy trong module:
unDeclaredName = 123;
```

việc gán một tên chưa khai báo không tự tạo biến toàn cục như hành vi lỏng lẻo của một số classic script cũ. Đây là một lợi ích: lỗi tên biến dễ được phát hiện hơn.

### Module vẫn có thể truy cập API toàn cục có chủ đích

Module vẫn truy cập được những API được cung cấp trong môi trường trình duyệt:

```js
console.log(document.title);
console.log(window.location.pathname);
```

Nhưng **không nhét trạng thái ứng dụng vào `window`** chỉ để chia sẻ giữa các tệp nếu có thể dùng `export` / `import`. Việc thêm property lên `window` nên là quyết định có lý do rõ ràng, chẳng hạn tích hợp với một API legacy có hợp đồng cụ thể.

## 5. `export` và `import`: chia sẻ API giữa các tệp

Một module có thể xuất các khai báo **named exports**:

```js
// math.js
export const MAX_SCORE = 10;

export function normalizeScore(value) {
  const number = Number(value);
  return Math.max(0, Math.min(MAX_SCORE, number));
}
```

Module khác nhập bằng tên:

```js
// main.js
import { MAX_SCORE, normalizeScore } from "./math.js";

console.log(MAX_SCORE);          // 10
console.log(normalizeScore(12)); // 10
```

### Đổi tên khi import

```js
import { normalizeScore as clampScore } from "./math.js";

console.log(clampScore(-4)); // 0
```

### Default export

```js
// format.js
export default function formatMessage(message) {
  return "Thông báo: " + message;
}
```

```js
// main.js
import formatMessage from "./format.js";
console.log(formatMessage("Đã sẵn sàng"));
```

Default export có thể được nhập dưới tên do module nhập chọn. Một module **chỉ có một default export** theo quy tắc cú pháp.

### Namespace import

```js
import * as math from "./math.js";

console.log(math.MAX_SCORE);
console.log(math.normalizeScore(8));
```

Cách này hữu ích khi cần nhìn rõ nguồn của nhiều hàm, nhưng không nhất thiết phải dùng với những module có rất ít export.

### Export không tự làm biến toàn cục

```js
export const lessonTitle = "HTML đúng ngữ nghĩa";
```

Không có nghĩa `window.lessonTitle` sẽ tồn tại. `export` chỉ làm binding có thể được nhập theo cơ chế module.

## 6. Imported binding là liên kết sống, nhưng bên nhập không tự gán lại được

Một điểm khác biệt quan trọng của ES modules là **live bindings**. Module nhập có thể quan sát giá trị cập nhật từ module xuất, nhưng không được tùy tiện gán lại binding được nhập.

Tệp `state.js`:

```js
export let attempts = 0;

export function recordAttempt() {
  attempts += 1;
}
```

Tệp `main.js`:

```js
import { attempts, recordAttempt } from "./state.js";

console.log(attempts); // 0
recordAttempt();
console.log(attempts); // 1

// Không được gán lại imported binding:
// attempts = 99; // Lỗi.
```

Giải thích:

- `attempts` trong module nhập không phải một bản sao tĩnh luôn giữ giá trị 0.
- Module `state.js` là nơi sở hữu binding và thay đổi nó qua `recordAttempt()`.
- Module nhập quan sát giá trị mới, nhưng việc gán trực tiếp vào tên được nhập bị cấm theo ngữ nghĩa module.

**Không dùng đặc điểm này làm cơ chế bảo mật.** API được xuất vẫn có thể được gọi và trạng thái client vẫn nằm trong môi trường người dùng kiểm soát. Dữ liệu quan trọng phải được xác minh tại máy chủ.

## 7. Module graph: một script có thể dẫn tới nhiều tài nguyên

Khi HTML có:

```html
<script type="module" src="/js/main.js"></script>
```

và `main.js` chứa các import tĩnh, trình duyệt cần xây dựng và tải **đồ thị mô-đun**.

Ví dụ:

```text
/index.html
    |
    +-- <script type="module" src="/js/main.js">
                               |
                               v
                         /js/main.js
                          /        \
                         v          v
                  /js/form.js    /js/ui.js
                       |              |
                       v              v
                  /js/text.js    /js/text.js
```

Tệp `text.js` được cả `form.js` và `ui.js` nhập, nhưng trình duyệt quản lý chúng theo cơ chế module map/cache liên quan: cùng một module được nhận diện theo URL và ngữ cảnh nạp phù hợp **không phải được đánh giá lại riêng cho mỗi đường import**.

Các đoạn mã minh họa:

```js
// main.js
import { validateForm } from "./form.js";
import { renderStatus } from "./ui.js";

renderStatus(validateForm());
```

```js
// form.js
import { isNonEmpty } from "./text.js";

export function validateForm() {
  return isNonEmpty("HTML");
}
```

```js
// ui.js
import { normalizeText } from "./text.js";

export function renderStatus(value) {
  console.log(normalizeText(String(value)));
}
```

```js
// text.js
export function normalizeText(value) {
  return value.trim();
}

export function isNonEmpty(value) {
  return normalizeText(value).length > 0;
}
```

### Điều gì xảy ra khi tải?

Ở mức tư duy thực hành:

1. Trình duyệt gặp thẻ `script type="module"`.
2. Nó bắt đầu tải entry module `main.js` theo chính sách tải mô-đun.
3. Từ khai báo `import` tĩnh, nó khám phá những module phụ thuộc và tải chúng, kể cả phụ thuộc gián tiếp.
4. Trình duyệt phân tích, liên kết (*link/instantiate*) các module để các import trỏ tới export phù hợp.
5. Đồ thị được đánh giá theo quy tắc phụ thuộc và các điều kiện bất đồng bộ có liên quan.
6. Mã ở entry module chỉ có thể sử dụng những binding đã được liên kết và đánh giá theo quy tắc ES modules.

**Lưu ý:** đây là sơ đồ khái quát, không phải cam kết thứ tự từng HTTP request. Trình duyệt có thể tải các tài nguyên song song và ưu tiên theo chiến lược riêng; nhìn sơ đồ không có nghĩa mọi tệp phải chờ tệp trước tải xong mới bắt đầu.

### Khác nhau giữa tải và thực thi

Một module **đã có trong cache hoặc đã tải** không đồng nghĩa nó **đã được đánh giá xong**. Tương tự, một module có thể được tải trước vì là dependency nhưng chỉ được thực thi khi đồ thị liên quan được đánh giá.

Vì vậy khi tối ưu hiệu năng, cần quan sát cả:

- Thời gian mạng và chính sách cache.
- Số lượng, kích thước và độ sâu phụ thuộc.
- Thời gian parse/link/evaluate JavaScript.
- Công việc DOM và layout mà mã thực hiện.

Không được kết luận “chỉ có một thẻ script thì chỉ có một yêu cầu mạng”.

## 8. Đường dẫn import được giải quyết từ URL của module nhập

Ví dụ có cấu trúc URL:

```text
https://example.test/
  index.html
  js/
    main.js
    helpers/
      format.js
  shared/
    api.js
```

Trong `https://example.test/js/main.js`:

```js
import { formatMessage } from "./helpers/format.js";
import { fetchData } from "../shared/api.js";
```

Cách giải quyết:

| Specifier | URL được nhắm tới |
| --- | --- |
| `"./helpers/format.js"` | `https://example.test/js/helpers/format.js` |
| `"../shared/api.js"` | `https://example.test/shared/api.js` |
| `"/shared/api.js"` | `https://example.test/shared/api.js` |
| `"https://cdn.example.test/lib.js"` | URL tuyệt đối ở nguồn được chỉ định; cần đáp ứng chính sách tải liên quan. |

**Quy tắc quan trọng:** đường dẫn tương đối trong một mô-đun ngoài được giải quyết theo **URL của mô-đun đang viết import**, không đơn thuần theo thư mục chứa trang HTML.

Nếu `format.js` tiếp tục nhập:

```js
// Đang ở /js/helpers/format.js:
import { normalize } from "./normalize.js";
```

thì `./normalize.js` nhắm tới `/js/helpers/normalize.js`, **không phải** `/js/normalize.js` hoặc `/normalize.js`.

### Dấu `./` và `../` quan trọng

Trong trình duyệt, một specifier như:

```js
// Không hoạt động như package name của Node/npm nếu chưa có cơ chế ánh xạ:
import { helper } from "my-helper";
```

là **bare specifier**; browser thường cần **import map** hoặc công cụ build biến đổi nó thành URL hợp lệ. Đừng cho rằng trình duyệt tự tìm thư mục `node_modules` giống một công cụ Node.js.

Với tệp địa phương:

```js
import { helper } from "./my-helper.js";
```

là cách viết có URL tương đối rõ ràng. Đối với native browser modules, **hãy viết phần mở rộng và đường dẫn thực** trừ khi máy chủ được cấu hình để ánh xạ đặc biệt.

## 9. Import map: ánh xạ tên mô-đun sang URL

**Import map** là cơ chế HTML giúp trình duyệt giải quyết một số module specifier bằng ánh xạ được khai báo trong trang. Nó hữu ích khi muốn dùng tên gọn hoặc đổi URL phụ thuộc từ một vị trí trung tâm.

Ví dụ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Import map</title>

  <script type="importmap">
  {
    "imports": {
      "learning-utils": "/js/utils-v1.js",
      "components/": "/js/components/"
    }
  }
  </script>
</head>
<body>
  <h1>Trang ví dụ import map</h1>

  <script type="module">
    import { normalizeText } from "learning-utils";
    import { initCard } from "components/card.js";

    console.log(normalizeText("  HTML  "));
    initCard();
  </script>
</body>
</html>
```

Nếu các tệp tồn tại trên máy chủ:

- `"learning-utils"` được giải quyết thành `/js/utils-v1.js`.
- `"components/card.js"` được giải quyết thành `/js/components/card.js`.

### Những điểm quan trọng của import map

- `type="importmap"` **không phải script module được thực thi**; nội dung là cấu hình ở định dạng JSON cho cách phân giải specifier.
- Đặt import map **trước các module cần sử dụng nó** để tránh rắc rối do thứ tự xử lý và phân giải.
- Bản thân import map **không tải và không thực thi** mã ở những URL được khai báo. Tài nguyên được tải khi có module thực sự import phù hợp.
- Ánh xạ tiền tố thường dùng khóa và đích kết thúc bằng dấu `/` tương ứng.
- Import map không tự cài package, không thay npm, không thay mọi công việc của bundler và không loại bỏ yêu cầu MIME/CORS.
- Khi môi trường mục tiêu có giới hạn hỗ trợ, kiểm thử hoặc dùng hệ thống build phù hợp. Không tự cho rằng mọi browser cũ đều có import map.

**Chú ý:** hai tên `utils-v1.js` và `card.js` trong ví dụ là tài nguyên giả định cho bài học. Trang không thể chạy đầy đủ nếu bạn chưa triển khai chúng.

## 10. Module script mặc định trì hoãn đến khi tài liệu được phân tích

Với classic script thông thường:

```html
<head>
  <script src="/js/classic.js"></script>
</head>
```

trình duyệt có thể phải tạm dừng HTML parser trong khi tải/chạy script theo cơ chế tương ứng. Nếu script chạy lúc parser chưa gặp nút `#noi-dung` ở phía dưới, `document.querySelector("#noi-dung")` có thể trả `null`.

Với module script mặc định:

```html
<head>
  <script type="module" src="/js/main.js"></script>
</head>
<body>
  <main id="noi-dung">
    <h1>Bài học</h1>
  </main>
</body>
```

module script không gắn `async` được thực thi theo cơ chế **trì hoãn**, sau khi quá trình phân tích tài liệu hoàn thành ở thời điểm thích hợp. Vì vậy trong trường hợp thông thường, mã ở entry module có thể tìm các phần tử mà parser đã tạo.

```js
// /js/main.js
const main = document.querySelector("#noi-dung");
console.log(main?.tagName); // "MAIN" khi trang được phân tích đầy đủ.
```

**Không cần thêm `defer` vào module script** để đạt hành vi này. Việc đặt `defer` không làm module “trì hoãn gấp đôi”.

### Sự kiện `DOMContentLoaded`

Sự kiện `DOMContentLoaded` báo tài liệu đã được phân tích và những script trì hoãn liên quan đã được xử lý theo cơ chế HTML. Module scripts mặc định thuộc nhóm cần cân nhắc khi dự đoán sự kiện này.

Trong một module thông thường, vì tài liệu thường đã được parser dựng xong khi module chạy, bạn **không cần** bọc mọi lệnh DOM trong một listener `DOMContentLoaded`:

```js
// main.js là module bình thường, không async.
const heading = document.querySelector("h1");
if (heading) {
  console.log(heading.textContent);
}
```

Tuy nhiên, nếu mã có thể được import **động sau khi trang đã tải**, chạy bởi một cơ chế ngoài hoặc có logic đánh giá bất đồng bộ, đừng giả định `DOMContentLoaded` sẽ còn là sự kiện trong tương lai. Có thể kiểm tra `document.readyState` khi cần khởi tạo theo thời điểm.

### Bảng thời điểm thường gặp

| Cách chèn mã | Thời điểm điển hình | Lưu ý |
| --- | --- | --- |
| `<script src="classic.js">` | Khi parser gặp thẻ; có thể chặn phân tích | Nếu muốn DOM phía sau tồn tại, cần cân nhắc vị trí hoặc `defer`. |
| `<script defer src="classic.js">` | Sau khi HTML đã phân tích, trước `DOMContentLoaded` theo cơ chế thông thường | `defer` dành cho classic script ngoài. |
| `<script async src="classic.js">` | Khi script tải và sẵn sàng thực thi | Không bảo đảm thứ tự so với các thẻ async khác; có thể chạy trước khi DOM hoàn chỉnh. |
| `<script type="module" src="main.js">` | Trì hoãn mặc định, có tính đến đồ thị phụ thuộc | Không cần `defer`; có thể ảnh hưởng thời điểm `DOMContentLoaded`. |
| `<script type="module" async src="main.js">` | Đánh giá khi đồ thị module sẵn sàng theo quy tắc async | Không dựa vào việc parser đã hoàn tất hoặc thứ tự script bình thường. |
| `import("./feature.js")` | Khi lời gọi động diễn ra | Trả Promise; có thể xảy ra rất lâu sau lần tải trang đầu. |

## 11. `async` thay đổi điều gì với module?

Một số người nhầm rằng `type="module"` luôn bảo đảm DOM đã phân tích hoàn chỉnh trong mọi cách tải. **Không đúng khi chọn `async` hoặc áp dụng các kỹ thuật chạy khác.**

Ví dụ:

```html
<head>
  <script type="module" async src="/js/analytics.js"></script>
</head>
```

Khi thêm `async`, trình duyệt có thể đánh giá module và các phụ thuộc **ngay khi đồ thị liên quan đã sẵn sàng**, không bắt buộc đợi trình tự trì hoãn mặc định. Vì vậy code đọc một phần tử nằm sau script có nguy cơ chạy quá sớm.

Nếu module cần truy vấn toàn bộ DOM, thường **không dùng `async` một cách vô cớ**. Với analytics độc lập, không đọc nội dung chưa được phân tích và không cần tuân thứ tự script khác, `async` có thể phù hợp.

### Đừng suy từ thứ tự thẻ sang thứ tự của các async module

```html
<script type="module" async src="/js/a.js"></script>
<script type="module" async src="/js/b.js"></script>
```

Không thể kết luận `a.js` luôn chạy trước `b.js`: tốc độ mạng, cache và đồ thị phụ thuộc có thể khác nhau. Nếu có quan hệ phụ thuộc, hãy biểu diễn **qua import** hoặc một cơ chế điều phối tường minh, thay vì dựa vào vị trí hai thẻ async.

### Top-level await không biến module thành script cổ điển

ES modules hỗ trợ `await` ở top-level trong những môi trường hỗ trợ tương ứng:

```js
// config.js — minh họa.
const response = await fetch("/api/cau-hinh");
if (!response.ok) {
  throw new Error("Không tải được cấu hình");
}

export const config = await response.json();
```

Module nhập `config.js` phải xét quá trình **đánh giá bất đồng bộ** của đồ thị. Nếu yêu cầu mạng chậm hoặc thất bại, phần phụ thuộc có thể chậm hoặc không hoạt động.

**Không gắn việc đọc nội dung HTML cốt lõi vào một top-level await mạng**: trang nên có tiêu đề, hướng dẫn, form hoặc liên kết dự phòng ngay trong HTML. Với một cấu hình chỉ dùng để tăng cường tính năng, hãy xử lý lỗi và hiển thị thông báo phù hợp.

## 12. Dynamic import: tải chức năng khi thực sự cần

`import()` là cú pháp **dynamic import**, khác với khai báo `import ... from ...` tĩnh. Nó có thể xuất hiện trong biểu thức và trả về **Promise**.

Ví dụ có một nút bật bảng xem trước:

```html
<button type="button" id="mo-xem-truoc">
  Mở chế độ xem trước
</button>
<p id="trang-thai-xem-truoc">
  Chế độ xem trước chưa được bật.
</p>
```

```js
// main.js
const button = document.querySelector("#mo-xem-truoc");
const status = document.querySelector("#trang-thai-xem-truoc");

button.addEventListener("click", async () => {
  button.disabled = true;
  status.textContent = "Đang tải tính năng xem trước...";

  try {
    const module = await import("./preview.js");
    module.openPreview();
    status.textContent = "Đã mở chế độ xem trước.";
  } catch (error) {
    console.error(error);
    status.textContent =
      "Không tải được chế độ xem trước. Bạn vẫn có thể dùng nội dung cơ bản.";
  } finally {
    button.disabled = false;
  }
});
```

```js
// preview.js
export function openPreview() {
  console.log("Tính năng xem trước đã được bật.");
}
```

Mã trên minh họa cách tải mô-đun **khi người dùng bấm nút**, thay vì buộc tất cả người dùng tải tính năng phụ ngay lúc vào trang.

**Chú ý:** `openPreview()` chỉ ghi log để giải thích cơ chế, chưa tạo giao diện xem trước thật. Trước khi dùng trong sản phẩm, cần triển khai hành động, quản lý focus, trạng thái và xử lý lỗi.

### Vì sao cần `try/catch`?

Promise từ `import()` có thể bị **reject** nếu:

- URL không được giải quyết hoặc tệp không tồn tại.
- Máy chủ trả lỗi HTTP hoặc sai MIME.
- CORS không cho phép tải module.
- Mã có lỗi cú pháp hoặc lỗi trong quá trình đánh giá phụ thuộc.

Không chỉ cần bắt lỗi mạng ở `fetch()`; lỗi tải/đánh giá một module phụ thuộc cũng có thể làm `import()` thất bại.

### Static import và dynamic import khác nhau thế nào?

| Câu hỏi | Static import | Dynamic import |
| --- | --- | --- |
| Cú pháp | `import { x } from "./x.js";` | `const m = await import("./x.js");` |
| Có thể đặt trong nhánh điều kiện/callback? | Khai báo tĩnh phải ở top-level của module | Có thể gọi khi điều kiện phù hợp |
| Thời điểm tải | Được khám phá khi tải/liên kết đồ thị tĩnh | Khi biểu thức `import()` được đánh giá, tùy cache |
| Kết quả | Binding được liên kết tĩnh | Promise hoàn thành với module namespace object |
| Thích hợp | Chức năng nền tảng luôn cần | Chức năng bổ sung, tải theo hành động hoặc điều kiện |

Đừng coi `import()` là phương án thay thế cho mọi import tĩnh: tải động có thêm độ trễ ở lần sử dụng đầu và cần xử lý trạng thái tải/lỗi.

## 13. Tải module qua HTTP(S): CORS, MIME và `file://`

Một module chạy đúng trên máy chủ có thể **không chạy khi bạn bấm đúp tệp HTML mở bằng `file://`**. Đây là một lỗi rất phổ biến khi mới học ES modules.

### Vì sao `file://` dễ gặp lỗi?

Module scripts và phụ thuộc được tải theo các quy tắc URL và chính sách bảo mật của trình duyệt. Nguồn `file://` có cách xác định origin và kiểm soát truy cập không giống một website HTTP(S); nhiều trình duyệt hạn chế tải module qua đường dẫn tệp cục bộ.

**Giải pháp học tập:** dùng một máy chủ HTTP local do môi trường phát triển cung cấp, truy cập bằng địa chỉ như:

```text
http://localhost:8000/
```

Ví dụ nếu công cụ phát triển đã có lệnh phục vụ tệp tĩnh:

```text
localhost:8000/index.html
localhost:8000/js/main.js
localhost:8000/js/helpers.js
```

Đây là địa chỉ minh họa. Cấu hình cách chạy phụ thuộc công cụ và máy của người học; không cần một package JavaScript lớn chỉ để hiểu cơ chế module.

### MIME type phải phù hợp

Trình duyệt áp dụng **kiểm tra MIME nghiêm ngặt** đối với JavaScript modules. Một phản hồi tệp `main.js` có nội dung JavaScript nhưng header:

```http
Content-Type: text/html
```

có thể bị từ chối như module. Điều này thường xảy ra khi:

- Máy chủ trả **trang HTML báo lỗi** thay vì tệp JS ở đường dẫn yêu cầu.
- Cấu hình rewrite của ứng dụng trả `index.html` cho cả URL `/js/main.js` bị thiếu.
- Máy chủ gửi một kiểu MIME không được chấp nhận là JavaScript.

Kiểu được dùng phổ biến:

```http
Content-Type: text/javascript
```

Khi thấy Console báo *Failed to load module script* hoặc *Expected a JavaScript module script but the server responded with a MIME type...*, đừng chỉ sửa mã import: **kiểm tra response thực trong tab Network**.

### CORS khi module được tải từ nguồn khác

Giả sử trang có origin `https://hoc.example.test` và nhập module từ `https://cdn.example.test`. Trình duyệt dùng cơ chế tải modules có kiểm tra CORS; máy chủ cung cấp module cần trả header phù hợp với yêu cầu.

Một cấu hình minh họa với tài nguyên công khai:

```http
Access-Control-Allow-Origin: https://hoc.example.test
Content-Type: text/javascript
```

Đây là **ví dụ về phản hồi hợp lệ trong một tình huống cụ thể**, không phải mẫu CORS áp dụng cho mọi hệ thống. Khi tài nguyên đi kèm thông tin xác thực, cấu hình nguồn, credentials và header có thêm yêu cầu; không được mở CORS rộng tùy tiện để “chữa lỗi”.

Nếu không có nhu cầu nạp mô-đun từ origin khác, phục vụ các tệp JavaScript từ **cùng origin** thường đơn giản hơn.

## 14. `crossorigin`, `integrity` và những thuộc tính liên quan

Module script còn có thể được cấu hình theo chính sách tải và bảo mật:

```html
<script type="module"
        src="https://cdn.example.test/app.js"
        crossorigin="anonymous"></script>
```

Khi dùng tài nguyên từ origin khác, `crossorigin` ảnh hưởng cấu hình CORS/credentials theo quy tắc của loại tài nguyên. Nó **không tự làm máy chủ bên kia chấp nhận CORS**.

Một số thuộc tính có ích trong tình huống phù hợp:

| Thuộc tính | Mục đích khái quát | Điều cần nhớ |
| --- | --- | --- |
| `crossorigin` | Điều khiển chế độ credentials cho một số yêu cầu tải cross-origin. | Phải phối hợp với phản hồi CORS của máy chủ. |
| `integrity` | Subresource Integrity cho tài nguyên được khai báo, nhằm đối chiếu nội dung với digest tin cậy. | Giá trị phải được tính đúng cho phiên bản tệp; thay tệp cần cập nhật digest. |
| `referrerpolicy` | Kiểm soát thông tin referrer trong phạm vi tài nguyên tương ứng. | Không làm bỏ qua CORS hay MIME. |
| `nonce` | Có thể tham gia chính sách Content Security Policy đối với inline script theo cấu hình. | Cần CSP được thiết kế đúng; không dùng nonce cố định công khai cho mọi phản hồi. |
| `fetchpriority` | Gợi ý mức ưu tiên tải trong môi trường hỗ trợ. | Không phải cam kết trình duyệt luôn tải trước một tài nguyên khác. |

**Tránh chép một URL CDN và `integrity` giả vào ứng dụng thật.** Hash sai khiến tài nguyên bị chặn; URL không rõ nguồn có thể tạo rủi ro chuỗi cung ứng. Quản lý phiên bản và nguồn mã là một phần quan trọng của vận hành.

## 15. `modulepreload`: tải trước không phải thực thi trước

Nếu một mô-đun quan trọng được dự kiến dùng sớm, có thể cung cấp gợi ý:

```html
<head>
  <link rel="modulepreload" href="/js/form.js">
  <script type="module" src="/js/main.js"></script>
</head>
```

Trong `main.js`:

```js
import { validateForm } from "./form.js";
```

`modulepreload` giúp trình duyệt **bắt đầu tải/tổ chức việc tải một module trước khi import được khám phá trong những điều kiện phù hợp**. Nó **không tự chạy** `form.js` tại vị trí thẻ `link`.

### Phân biệt với `preload` thường

```html
<link rel="preload"
      as="script"
      href="/js/form.js">
```

`preload` thông thường và `modulepreload` không hoàn toàn tương đương: modulepreload được thiết kế cho **hành vi nạp module** (chính sách tải, module map và các công đoạn chuẩn bị liên quan). Không nên giả định thay một chuỗi trong `rel` là luôn có tác dụng giống nhau.

### Khi nào không nên preload?

- Khi tính năng chỉ được người dùng mở ở cuối phiên.
- Khi dữ liệu truy cập mạng có chi phí cao và module chưa chắc được sử dụng.
- Khi đã có chiến lược preload tự động/đủ tốt từ công cụ build hoặc trình duyệt.
- Khi preload nhiều tệp không thiết yếu khiến tài nguyên quan trọng khác bị cạnh tranh băng thông.

**Preload là tối ưu hóa, không phải yêu cầu ngữ nghĩa HTML.** Hãy đo bằng Network/Performance thay vì thêm hàng loạt `modulepreload` theo cảm tính.

## 16. Một module phụ thuộc có thể bị lỗi: điều gì xảy ra với ứng dụng?

Giả sử:

```js
// main.js
import { initForm } from "./form.js";
import { showTips } from "./tips.js";

initForm();
showTips();
```

Nếu `tips.js` trả 404 hoặc có lỗi cú pháp nghiêm trọng, quá trình liên kết/đánh giá đồ thị có thể thất bại, dẫn tới **entry module không hoàn thành khởi tạo**. Một module sai trong đường phụ thuộc cần thiết có thể ảnh hưởng các phần khác của đồ thị.

Nhưng HTML ban đầu:

```html
<form action="/gui-phan-hoi" method="post">
  <label for="noi-dung">Phản hồi (bắt buộc)</label>
  <textarea id="noi-dung"
            name="noi-dung"
            required></textarea>
  <button type="submit">Gửi phản hồi</button>
</form>
```

**vẫn có thể dùng được** nếu biểu mẫu không phụ thuộc script để hiện nhãn hoặc gửi dữ liệu. Đây là lý do nên phân biệt **chức năng cốt lõi** và **nâng cấp tiện ích**.

### Giảm tác động của một dependency ít quan trọng

Nếu `tips.js` chỉ phục vụ tính năng phụ, có thể tải động để giảm việc nó trở thành phụ thuộc bắt buộc của entry:

```js
// main.js
import { initForm } from "./form.js";

initForm();

import("./tips.js")
  .then((module) => {
    module.showTips();
  })
  .catch((error) => {
    console.warn("Không thể tải gợi ý bổ sung.", error);
  });
```

Nhưng bản thân `initForm()` cũng phải xử lý lỗi, kiểm tra phần tử và tôn trọng trạng thái người dùng; không nên làm hỏng toàn bộ DOM chỉ vì một tính năng phụ.

## 17. Ví dụ hoàn chỉnh theo nhiều tệp: biểu mẫu vẫn dùng khi module lỗi

Ta thiết kế một biểu mẫu phản hồi với **HTML là nền tảng** và **JavaScript module chỉ bổ sung bộ đếm độ dài**. Ví dụ này có ba phần mã tương ứng ba tệp theo cấu trúc:

```text
/
  index.html
  js/
    main.js
    counter.js
```

**Đây là sơ đồ học tập.** Muốn chạy, người học cần đặt những đoạn mã vào đúng tệp và phục vụ bằng máy chủ HTTP local. Đường dẫn `/gui-phan-hoi` phải được backend triển khai nếu muốn nhận dữ liệu thật.

### Tệp 1 — `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Biểu mẫu dùng JavaScript module</title>
  <style>
    * { box-sizing: border-box; }
    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }
    label { display: block; font-weight: 700; }
    textarea {
      display: block;
      width: 100%;
      min-height: 9rem;
      margin-top: 0.6rem;
      font: inherit;
    }
    button { font: inherit; padding: 0.6rem 1rem; }
    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
  <script type="module" src="/js/main.js"></script>
</head>
<body>
  <header>
    <h1>Gửi phản hồi về bài học</h1>
    <p>
      Bạn có thể nhập và gửi phản hồi dù bộ đếm JavaScript
      chưa tải. Giới hạn tối đa là 200 đơn vị độ dài.
    </p>
  </header>

  <main>
    <form action="/gui-phan-hoi" method="post">
      <label for="phan-hoi">Phản hồi (bắt buộc)</label>
      <p id="huong-dan">
        Tối đa 200 đơn vị độ dài; không nhập mật khẩu.
      </p>
      <textarea id="phan-hoi"
                name="phan-hoi"
                rows="6"
                required
                maxlength="200"
                aria-describedby="huong-dan"></textarea>
      <output id="bo-dem" hidden></output>
      <p>
        <button type="submit">Gửi phản hồi</button>
      </p>
    </form>
    <p>
      Nếu bộ đếm không xuất hiện, bạn vẫn có thể dùng
      ô nhập và nút gửi của HTML.
    </p>
  </main>
</body>
</html>
```

Điểm chú ý:

- `script type="module"` nằm trong `head` nhưng không gắn `async`, nên được xử lý theo cơ chế trì hoãn mặc định; lúc module chạy, các phần tử form thường đã được parser tạo.
- `textarea` có `label`, `name`, `required`, `maxlength` và hướng dẫn bằng chữ. Chức năng nhập cơ bản **không cần JS**.
- `output hidden` chỉ là vùng hiển thị tiện ích bổ sung; nếu script thất bại, không có một thông báo sai hoặc không cập nhật.
- `action="/gui-phan-hoi" method="post"` đưa ra hợp đồng HTML với máy chủ; **không có backend thật trong đoạn mã này**.

### Tệp 2 — `/js/counter.js`

```js
export function remainingUnits(text, maximum) {
  return Math.max(0, maximum - text.length);
}

export function counterMessage(text, maximum) {
  return "Còn " + remainingUnits(text, maximum) +
    " / " + maximum + " đơn vị độ dài.";
}
```

Tệp này là **module chức năng thuần**: nhận chuỗi, trả về kết quả, không cần biết DOM. Nó xuất hai hàm named exports để module khác dùng.

`text.length` đếm **UTF-16 code units**, không phải luôn là số ký tự trực quan. Với emoji, nhiều ký tự được người dùng nhìn thành một hình nhưng chiếm nhiều hơn một đơn vị. Bởi vậy trong ví dụ dùng chữ **“đơn vị độ dài”**, không gọi chắc chắn là số “chữ”.

### Tệp 3 — `/js/main.js`

```js
import { counterMessage } from "./counter.js";

const textarea = document.querySelector("#phan-hoi");
const output = document.querySelector("#bo-dem");

if (textarea && output) {
  function renderCounter() {
    const maximum = textarea.maxLength;
    output.textContent = counterMessage(textarea.value, maximum);
  }

  textarea.addEventListener("input", renderCounter);
  renderCounter();
  output.hidden = false;
}
```

Module `main.js` là **entry point**. Import `./counter.js` được giải quyết từ `/js/main.js`, nên nhắm tới `/js/counter.js`. Khi dependency tải và đánh giá thành công, entry module tìm textarea/output rồi thêm tiện ích.

### Quy trình thử

1. Mở `index.html` qua HTTP local; nhập vài chữ và quan sát bộ đếm.
2. Trong DevTools Network, tìm `/js/main.js` và `/js/counter.js`. Dù HTML chỉ có một thẻ script, dependency vẫn được tải.
3. Chặn `/js/counter.js` hoặc đổi URL import thành một đường dẫn không tồn tại trong bản thử. Bộ đếm sẽ không được nâng cấp, **nhưng nhãn, textarea và submit vẫn hiện**.
4. Chặn toàn bộ JavaScript và tải lại. Form vẫn có cấu trúc và native validation.
5. Bỏ CSS hoặc giảm tốc độ mạng. Người dùng vẫn đọc được hướng dẫn bằng chữ.
6. Thử Tab tới textarea và nút Gửi. Dùng bàn phím để nhập và tương tác.
7. Nếu gửi form tới một máy chủ không có endpoint `/gui-phan-hoi`, yêu cầu có thể báo lỗi HTTP. Đây là **giới hạn backend chưa được triển khai**, không có nghĩa native form không thể tạo yêu cầu.

### Vì sao `output` không cần `aria-live="assertive"`?

Bộ đếm thay đổi sau **mỗi lần gõ**. Nếu ép trình đọc màn hình phát thông báo khẩn cấp liên tục, người dùng có thể bị ngắt lời. Trước khi dùng live region, nên thiết kế ngưỡng thông báo hợp lý và kiểm thử với công nghệ hỗ trợ; bản ví dụ dùng thông báo chữ nhìn thấy và giới hạn native của textarea.

## 18. Ví dụ HTML một tệp: trải nghiệm module inline không cần tải dependency

Để quan sát riêng **phạm vi mô-đun** và hành vi HTML trước/sau khi JS chạy mà chưa cần tạo nhiều tệp, dùng trang tự chứa:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Thử phạm vi module inline</title>
  <style>
    body {
      max-width: 40rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    button { padding: 0.5rem 1rem; font: inherit; }
    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Kiểm tra JavaScript module</h1>
    <p>
      Nội dung HTML này đọc được ngay cả khi JavaScript
      không chạy.
    </p>
    <details>
      <summary>Vì sao module có phạm vi riêng?</summary>
      <p>
        Khai báo ở top-level của module không tự gắn
        thành thuộc tính của window.
      </p>
    </details>

    <button type="button" id="tang" disabled>
      Bộ đếm tăng (cần JavaScript)
    </button>
    <p id="ket-qua">Bộ đếm chưa được bật.</p>
  </main>

  <script type="module">
    let count = 0;

    function increase() {
      count += 1;
      return count;
    }

    const button = document.querySelector("#tang");
    const output = document.querySelector("#ket-qua");

    button.disabled = false;
    button.addEventListener("click", () => {
      output.textContent = "Số lần bấm: " + increase();
    });

    console.log("top-level this:", this);        // undefined
    console.log("window.count:", window.count);  // undefined
    console.log("module đã chạy");
  </script>
</body>
</html>
```

Trong ví dụ:

- `details/summary` **không cần JavaScript** để mở nội dung giải thích.
- Nút bộ đếm được đánh dấu `disabled` ban đầu, bởi vì chức năng tăng số lần bấm **thật sự cần JS**. Chỉ khi module chạy và gắn listener, nút mới được bật.
- Biến `count` nằm trong phạm vi module; `window.count` không tự có.
- Mã chạy trong module inline có thể truy cập `document.querySelector()` để bổ sung hành vi sau khi parser đã tạo DOM theo cơ chế module thông thường.
- Nếu người dùng tắt JS, nút tăng không hoạt động **nhưng không giả vờ rằng nó có thể bấm**; toàn bộ nội dung hướng dẫn vẫn đọc được.

**Khác với ví dụ nhiều tệp:** trang một tệp không có `import`, nên chưa thử được tải phụ thuộc, CORS, MIME hay lỗi 404. Hãy dùng ví dụ nhiều tệp để khảo sát các khía cạnh đó.

## 19. `nomodule` và fallback: tránh nhầm ba trường hợp

HTML hỗ trợ thuộc tính `nomodule` cho script cổ điển được dùng làm phương án dự phòng cho môi trường **không hỗ trợ JavaScript modules**:

```html
<script type="module" src="/js/main.js"></script>
<script nomodule src="/js/legacy.js"></script>
```

Về ý tưởng:

- Trình duyệt hỗ trợ modules dùng đường module.
- Trình duyệt không hỗ trợ modules có thể dùng đường classic script `nomodule`, theo điều kiện và mức hỗ trợ của môi trường.

Tuy nhiên, cần phân biệt:

1. **Không hỗ trợ modules:** `nomodule` có thể cung cấp JavaScript legacy nếu được thiết kế/kiểm thử.
2. **JavaScript bị tắt:** cả module và classic script đều không chạy; `nomodule` **không phải** phép thay thế cho HTML chức năng.
3. **Trình duyệt hỗ trợ modules nhưng một dependency 404:** không nên giả định browser sẽ tự chạy `nomodule` vì module lỗi; `nomodule` là cơ chế dựa trên **khả năng hỗ trợ module**, không phải bộ phát hiện mọi lỗi tải module.

### `noscript` có giải quyết hết lỗi JavaScript không?

```html
<noscript>
  <p>
    JavaScript đang tắt. Bạn vẫn có thể đọc bài học
    và gửi biểu mẫu HTML cơ bản.
  </p>
</noscript>
```

`noscript` giúp hiển thị nội dung khi **scripting không hoạt động theo điều kiện của trình duyệt**. Nó **không nhất thiết xuất hiện** khi scripting vẫn được bật nhưng module tải thất bại do 404, MIME hoặc CORS.

Vì thế **nội dung cốt lõi phải có sẵn trong HTML bình thường**. `nomodule` và `noscript` có ích ở đúng trường hợp của chúng, nhưng không thay được thiết kế chịu lỗi.

## 20. CSS trong trang vẫn nên độc lập với việc module có chạy hay không

Một module có thể thay class CSS hoặc thuộc tính `hidden` để nâng cấp giao diện. Nhưng khi JS tải chậm, **cấu trúc và nội dung cốt lõi** vẫn cần hiển thị dễ hiểu.

Ví dụ nên ưu tiên:

```html
<main>
  <h1>Bài học HTML</h1>
  <p>
    Đọc hướng dẫn và chọn một nội dung bên dưới.
  </p>
  <nav aria-label="Các phần bài học">
    <a href="#tong-quan">Tổng quan</a>
    <a href="#vi-du">Ví dụ</a>
  </nav>
  <section id="tong-quan">
    <h2>Tổng quan</h2>
    <p>Nội dung cơ bản.</p>
  </section>
  <section id="vi-du">
    <h2>Ví dụ</h2>
    <p>Nội dung minh họa.</p>
  </section>
</main>
```

Nếu sau này nâng cấp thành tabs có điều khiển bằng mũi tên, JavaScript mới thêm trạng thái và ẩn panel không được chọn. **Trước nâng cấp, các section đều đọc được và liên kết nội trang đều hoạt động**.

Không nên:

```css
/* Có thể giấu vĩnh viễn nội dung khi module không chạy */
body:not(.js-ready) main {
  display: none;
}
```

rồi cho rằng script luôn thêm `js-ready` kịp thời. Nếu tệp phụ thuộc lỗi, người dùng có thể chỉ thấy trang trống.

### CSS có thể ảnh hưởng tiến trình hiển thị, nhưng không định nghĩa module scope

Các stylesheet và module scripts là **hai loại tài nguyên khác nhau**, có quy tắc tải và tác động lên quá trình render/đánh giá riêng. Một module có thể đợi điều kiện tải stylesheet theo quy tắc trình duyệt trong những tình huống nhất định; không nên dùng một sơ đồ quá đơn giản “CSS xong rồi toàn bộ JS mới chạy” cho mọi trường hợp.

Điểm thiết kế quan trọng hơn đối với tác giả HTML:

- Có cấu trúc ngữ nghĩa và nội dung đọc được ngay trong HTML.
- Đặt CSS trong `<link rel="stylesheet">` hoặc `<style>` phù hợp, tránh phụ thuộc vào JS để tạo tất cả quy tắc thiết yếu.
- Sử dụng module để **nâng cấp hành vi**, tránh tự che phần quan trọng cho đến khi JS báo sẵn sàng.

## 21. Debug lỗi module bằng DevTools theo từng lớp

Khi thấy “mô-đun không chạy”, đừng lập tức thêm `setTimeout()` hoặc chuyển hết sang script cổ điển. Hãy kiểm tra:

### Bước 1: Thẻ script có đúng cú pháp?

```html
<script type="module" src="/js/main.js"></script>
```

Đảm bảo `type` là `module` và URL phù hợp. Nếu đường dẫn thực không nằm ở root, dấu `/` đầu URL có thể khiến trình duyệt tìm sai vị trí.

### Bước 2: Console có lỗi gì?

Một số nhóm lỗi thường gặp:

- Không tìm thấy tệp hoặc HTTP status thất bại.
- MIME type không phù hợp.
- CORS bị từ chối.
- Không giải quyết được bare module specifier.
- Module nhập một tên **không được export** bởi module phụ thuộc.
- Lỗi cú pháp hoặc lỗi đánh giá trong một mô-đun của đồ thị.
- Module thực thi nhưng truy vấn DOM trả `null` do cách tải hoặc cấu trúc trang.

### Bước 3: Network trả về tài nguyên nào?

Trong tab Network:

1. Lọc các yêu cầu JS.
2. Mở request `main.js` và dependency.
3. Kiểm tra **Request URL**, **Status**, **Response headers** và **Response body**.
4. Đảm bảo response chứa mã JavaScript chứ không phải trang HTML lỗi 404.
5. Xem việc lấy tài nguyên từ origin khác có cần CORS không.
6. Khi kiểm thử cache, thử các chế độ vô hiệu cache chỉ trong môi trường phát triển.

### Bước 4: Xác minh URL tương đối

Nếu `main.js` ở `/assets/js/main.js`:

```js
import { helper } from "./helper.js";
```

thì trình duyệt tìm `/assets/js/helper.js`, không phải `/helper.js`.

Trong mã mô-đun, `import.meta.url` giúp quan sát URL của module hiện tại:

```js
console.log(import.meta.url);
```

Từ một module ngoài, nó thường là URL của tệp module đang chạy. Đây là cách hữu ích để chẩn đoán đường dẫn; **không dựa vào `window.location` để đoán thư mục của mọi module phụ thuộc**.

### Bước 5: Xác minh DOM và thứ tự thực thi

Nếu mã làm:

```js
const target = document.querySelector("#thong-bao");
target.textContent = "Đã chạy";
```

và `target` là `null`, kiểm tra:

- ID có trong HTML không? Có trùng ID không?
- Đoạn code có thật sự chạy theo module mặc định, hay đang được gọi từ module `async` hoặc import động?
- Phần tử có nằm trong `template.content` hoặc Shadow DOM khác phạm vi truy vấn không?
- Script khác có xóa/thay phần tử trước đó không?

Sửa cấu trúc hoặc điều kiện chạy đúng thay vì chỉ thêm chờ thời gian cố định.

## 22. Lỗi thường gặp và cách sửa

| Lỗi | Triệu chứng hoặc nguyên nhân | Cách sửa |
| --- | --- | --- |
| Viết `<script type="text/module">` | Browser không hiểu đó là module theo cú pháp mong muốn. | Dùng `type="module"`. |
| Dùng `import` tĩnh trong classic script | Lỗi cú pháp với khai báo module. | Đặt mã trong module và khai báo `type="module"`. |
| Nghĩ khai báo top-level của module nằm trong `window` | Script cũ gọi `window.initApp()` bị undefined. | Dùng `export/import` hoặc API tích hợp tường minh. |
| Gán biến chưa khai báo trong module | Strict mode báo lỗi. | Khai báo `const`/`let`; sửa lỗi tên. |
| Import `"./helper"` khi server chỉ có `helper.js` | Request có thể nhắm sai URL. | Viết đúng URL `"./helper.js"` hoặc cấu hình server. |
| Import bare specifier mà không có import map/build | Browser không giải quyết được tên package. | Dùng URL hoặc import map phù hợp. |
| Giải quyết import từ vị trí trang HTML | Đường dẫn phụ thuộc sai. | Tính từ URL module đang import. |
| Mở `index.html` trực tiếp bằng `file://` | Module có thể bị chặn do chính sách origin. | Chạy HTTP local server. |
| Máy chủ trả HTML cho `main.js` | Lỗi MIME type. | Sửa URL/rewrite và trả JavaScript MIME hợp lệ. |
| Module từ CDN không có CORS phù hợp | Bị từ chối tải. | Cấu hình máy chủ/CORS đúng hoặc dùng cùng origin. |
| Nhầm `defer` bắt buộc trên module | Thừa thuộc tính hoặc hiểu sai hành vi. | Module mặc định đã trì hoãn. |
| Thêm `async` vào module cần DOM hoàn chỉnh | Có thể chạy trước parser kết thúc. | Bỏ `async`, kiểm tra DOM hoặc dùng cơ chế khởi tạo thích hợp. |
| Nghĩ thứ tự hai script `async` được bảo đảm | Thứ tự thực thi bất định. | Dùng phụ thuộc/import hoặc điều phối rõ ràng. |
| Nghĩ `modulepreload` tự chạy module | Chỉ có tải/chuẩn bị, không thực thi ngay. | Cần module entry hoặc import thực sự. |
| Tính năng phụ là static import bắt buộc | Một dependency lỗi làm entry không chạy. | Xem xét dynamic import có `catch`. |
| Không bắt lỗi `import()` | Promise reject, giao diện không phản hồi hữu ích. | Dùng `try/catch` hoặc `.catch()`. |
| Nghĩ `nomodule` tự chạy khi module 404 | Không phải fallback cho lỗi mạng của browser hỗ trợ module. | Giữ HTML cốt lõi và xử lý lỗi tải riêng. |
| Chỉ dựa vào `noscript` khi module thất bại | Scripting vẫn bật thì `noscript` không nhất thiết hiện. | Có nội dung HTML hiển thị mặc định. |
| Mọi nội dung nằm trong JS chờ khởi tạo | Trang có thể trống khi JS lỗi. | Render tiêu đề, liên kết, form native trước. |
| Dùng `innerHTML` với dữ liệu không tin cậy | Nguy cơ diễn giải dữ liệu thành HTML nguy hiểm. | Dùng `textContent` hoặc xử lý an toàn theo ngữ cảnh. |
| Đưa khóa API bí mật vào module client | Người dùng có thể xem mã tải về. | Giữ bí mật ở server; thiết kế API xác thực phù hợp. |

## 23. Bài tập thực hành

### Bài 1: Phân biệt classic và module

Cho:

```html
<script>
  var titleClassic = "Cũ";
</script>
<script type="module">
  const titleModule = "Mới";
</script>
```

Hãy giải thích `window.titleClassic` và `window.titleModule` thường cho kết quả gì trong ngữ cảnh minh họa. Vì sao điều này không có nghĩa mọi `let`/`const` trong classic script đều thành property của `window`?

### Bài 2: Đọc đường dẫn phụ thuộc

Một trang ở `https://hoc.example.test/khoa/index.html` dùng:

```html
<script type="module" src="/assets/js/main.js"></script>
```

Tệp `main.js` nhập:

```js
import { a } from "./utils/a.js";
import { b } from "../shared/b.js";
```

Hãy viết URL đầy đủ của hai tệp cần tải. Thư mục `/khoa/` của trang HTML có ảnh hưởng trực tiếp đến hai URL này không?

### Bài 3: Vẽ đồ thị module

Cho:

```text
main.js nhập form.js và ui.js
form.js nhập text.js
ui.js cũng nhập text.js
```

Hãy vẽ đồ thị phụ thuộc. Trong trường hợp bình thường, `text.js` có bị đánh giá hai lần chỉ vì có hai module nhập nó không? Phân biệt **tải** với **đánh giá**.

### Bài 4: Cú pháp export/import

Tạo module `scores.js` xuất hằng `MAX_SCORE = 10` và hàm `limitScore(number)` trả về số trong khoảng 0–10. Trong `main.js`, nhập hai tên bằng named import và in kết quả `limitScore(15)`. Hãy nêu cách nhập với tên khác bằng `as`.

### Bài 5: Live binding

Module `state.js` có `export let total = 0` và `export function add() { total += 1; }`. Module `main.js` nhập cả hai, đọc `total`, gọi `add()` và đọc lại. Kết quả là gì? Có nên gán `total = 100` từ module nhập không?

### Bài 6: `defer`, `async` và thời điểm DOM

Trang đặt:

```html
<head>
  <script type="module" async src="/js/main.js"></script>
</head>
<body>
  <p id="noi-dung">Nội dung.</p>
</body>
```

Tệp `main.js` lập tức tìm `#noi-dung`. Có thể luôn giả định kết quả không null không? Sửa cú pháp thẻ script theo hướng đơn giản nhất nếu module cần DOM đã phân tích.

### Bài 7: Import map

Tạo một import map ánh xạ tên `"study-utils"` đến `"/js/study-utils.js"`. Viết một module inline nhập hàm `format()` từ tên đó. Giải thích import map có tự tải hoặc tự chạy tệp được ánh xạ khi không có module nào import không.

### Bài 8: `import()` động và lỗi

Một tính năng xem trước chỉ cần khi người dùng nhấn nút. Hãy viết đoạn `import("./preview.js")` khi click và xử lý lỗi bằng thông báo chữ. Tại sao `try/catch` hoặc `.catch()` cần thiết?

### Bài 9: Chẩn đoán MIME và CORS

Bạn thấy Console báo browser từ chối tải `/js/main.js` do MIME là `text/html`. Hãy nêu cách kiểm tra trong Network. Nếu module nằm ở một origin khác và bị CORS chặn, bạn nên kiểm tra điều gì phía máy chủ? Có nên thêm `crossorigin="anonymous"` rồi coi như đã sửa mọi lỗi CORS không?

### Bài 10: Progressive enhancement

Một trang có phần thân chỉ chứa:

```html
<main id="app"></main>
<script type="module" src="/js/render-all.js"></script>
```

Khi một dependency của `render-all.js` trả 404, trang không có tiêu đề, hướng dẫn hoặc liên kết. Hãy đề xuất HTML có **nội dung bài học, liên kết và biểu mẫu native** trước, rồi nêu tính năng nào nên để module nâng cấp.

### Bài 11: `nomodule` và `noscript`

Hãy phân biệt ba trạng thái: (1) trình duyệt không hỗ trợ ES modules nhưng JavaScript còn được bật, (2) JavaScript tắt, (3) browser hỗ trợ modules nhưng `counter.js` trả 404. `nomodule` và `noscript` có giải quyết cả ba trường hợp không?

### Bài 12: Kế hoạch kiểm thử

Với ví dụ biểu mẫu nhiều tệp ở phần 17, hãy lập ít nhất tám bước thử bao gồm Network, Console, đường dẫn phụ thuộc, nhập liệu bằng bàn phím, CSS tắt, JS tắt, một dependency bị lỗi và thời điểm hiển thị bộ đếm. Hãy chỉ ra phần nào **không thể hoàn thành** nếu chưa có backend `/gui-phan-hoi`.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** `window.titleClassic` thường là `"Cũ"` trong classic script toàn cục; `window.titleModule` là `undefined` vì top-level `const` thuộc module scope. Classic script cũng có quy tắc riêng cho `let`/`const` nên không mặc định gắn mọi binding lên `window`.

**Bài 2:** `https://hoc.example.test/assets/js/utils/a.js` và `https://hoc.example.test/assets/shared/b.js`. URL tương đối trong tệp nhập được giải quyết từ URL `/assets/js/main.js`, không phải `/khoa/index.html`.

**Bài 3:** `main → {form, ui}`; `form → text`; `ui → text`. Trong cùng module graph/URL và ngữ cảnh thông thường, `text.js` không bị đánh giá lại hai lần chỉ vì hai nhánh nhập. Tải và đánh giá là hai giai đoạn khác nhau; cache có thể ảnh hưởng các yêu cầu thực.

**Bài 4:** Ví dụ:

```js
// scores.js
export const MAX_SCORE = 10;
export function limitScore(value) {
  return Math.max(0, Math.min(MAX_SCORE, Number(value)));
}
```

```js
// main.js
import { MAX_SCORE, limitScore } from "./scores.js";
console.log(MAX_SCORE, limitScore(15)); // 10, 10

import { limitScore as clamp } from "./scores.js";
console.log(clamp(-2)); // 0
```

**Bài 5:** Lần đầu là 0, sau `add()` là 1. Imported binding được cập nhật theo module xuất nhưng không được bên nhập gán lại trực tiếp bằng `total = 100`.

**Bài 6:** Không. Module `async` có thể chạy khi đồ thị đã sẵn trước lúc parser tạo `#noi-dung`. Bỏ `async`:

```html
<script type="module" src="/js/main.js"></script>
```

Module bình thường được trì hoãn theo cơ chế mặc định.

**Bài 7:**

```html
<script type="importmap">
{
  "imports": {
    "study-utils": "/js/study-utils.js"
  }
}
</script>

<script type="module">
  import { format } from "study-utils";
  console.log(format("HTML"));
</script>
```

Import map chỉ cấu hình phân giải specifier; nó không tự chạy tệp chỉ vì URL có trong map.

**Bài 8:** Ví dụ:

```js
document.querySelector("#xem-truoc")
  .addEventListener("click", async () => {
    const status = document.querySelector("#trang-thai");
    try {
      const module = await import("./preview.js");
      module.openPreview();
      status.textContent = "Đã mở xem trước.";
    } catch (error) {
      console.error(error);
      status.textContent = "Không thể tải xem trước.";
    }
  });
```

Dynamic import có thể reject vì mạng, CORS, MIME, lỗi cú pháp hoặc lỗi đánh giá; không bắt lỗi sẽ khiến giao diện thiếu phản hồi.

**Bài 9:** Xem Network → request URL, status, response headers và body của `main.js`; nhiều trường hợp máy chủ trả `index.html` hoặc HTML lỗi thay vì JS. Với CORS, kiểm tra `Access-Control-Allow-Origin`, chính sách credentials và origin thực; `crossorigin` trên thẻ script **không tự sửa phản hồi máy chủ**.

**Bài 10:** Một hướng:

```html
<main>
  <h1>Bài học HTML</h1>
  <p>Tìm hiểu cấu trúc trang và cách trình duyệt tải tài nguyên.</p>
  <a href="/bai-hoc/markup">Đọc bài tiếp theo</a>

  <form action="/gui-phan-hoi" method="post">
    <label for="phan-hoi">Phản hồi</label>
    <textarea id="phan-hoi" name="phan-hoi"></textarea>
    <button type="submit">Gửi phản hồi</button>
  </form>
</main>

<script type="module" src="/js/enhance.js"></script>
```

Module có thể bổ sung bộ đếm, kiểm tra tức thì, hộp gợi ý, chế độ xem trước; nội dung và form cơ bản không mất khi dependency 404. Server vẫn phải có endpoint.

**Bài 11:** `nomodule` hỗ trợ đường classic script cho browser không hỗ trợ modules theo điều kiện; `noscript` hỗ trợ trường hợp scripting bị tắt. Khi browser hỗ trợ modules nhưng `counter.js` trả 404, cả hai **không tự động là bộ xử lý thay thế đảm bảo**. Nội dung HTML gốc và xử lý lỗi là cách chịu lỗi bền vững.

**Bài 12:** Mở trang bằng HTTP local; xem entry `main.js` và import `counter.js` trong Network; kiểm tra MIME; thử nhập và bộ đếm; kiểm tra Console; chặn dependency; tắt JS; tắt CSS; thử Tab và submit; giảm tốc độ mạng; quan sát nội dung gốc vẫn hiện trước khi script. Không có backend `/gui-phan-hoi` thì không thể hoàn tất việc lưu/tiếp nhận phản hồi thật tại máy chủ.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element): classic scripts, module scripts và quy tắc chuẩn bị/thực thi.
- [WHATWG HTML Living Standard — Scripting](https://html.spec.whatwg.org/multipage/scripting.html): các cơ chế liên quan đến script và tải mô-đun.
- [WHATWG HTML Living Standard — Import maps](https://html.spec.whatwg.org/multipage/webappapis.html#import-maps): phân giải module specifier bằng import map.
- [MDN — JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules): cú pháp `import`/`export`, module scope và dependency.
- [MDN — `<script>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script): `type="module"`, `async`, `defer`, `nomodule`.
- [MDN — `import()`](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/import): dynamic import và Promise.
- [MDN — `import.meta`](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/import.meta): metadata về module hiện tại.
- [MDN — `<link rel="modulepreload">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/modulepreload): tải trước module.
- [MDN — JavaScript MIME type](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/MIME_types#textjavascript): kiểu nội dung JavaScript và lỗi MIME.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): chính sách tải tài nguyên cross-origin.
- [MDN — DOMContentLoaded](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): thời điểm DOM và script trì hoãn.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn và biểu mẫu có thể sử dụng khi tính năng phụ lỗi.

## Ghi nhớ

- **`<script type="module">` chạy theo ngữ nghĩa ES modules:** strict mode mặc định, phạm vi riêng và hỗ trợ `import`/`export`.
- **Top-level module không tự nằm trên `window`.** Chia sẻ API qua export/import thay vì phụ thuộc vào biến toàn cục.
- **Một thẻ module có thể kéo theo cả đồ thị phụ thuộc.** URL tương đối được giải quyết từ module nhập; bare specifier cần import map hoặc cơ chế build phù hợp.
- **Module scripts mặc định được trì hoãn**, không cần `defer`. `async` thay đổi hành vi thời điểm và có thể làm mã chạy trước khi DOM hoàn chỉnh.
- **Static import** phù hợp cho chức năng luôn cần; **dynamic `import()`** phù hợp cho tính năng tải khi cần và đòi xử lý Promise/lỗi.
- **Module ngoài chịu kiểm tra MIME và quy tắc CORS.** Dùng HTTP local thay vì mặc định `file://` hoạt động; kiểm tra URL, status, headers và body trong Network.
- **`modulepreload` giúp chuẩn bị tải tài nguyên, không tự chạy module.** Chỉ dùng khi có mục đích và đo lường hiệu năng.
- **`nomodule` không phải fallback cho mọi lỗi module**, còn `noscript` không báo được mọi trường hợp script tải thất bại khi scripting vẫn bật.
- **HTML là nền tảng:** nội dung, liên kết, nhãn, điều khiển form native và thông báo thiết yếu phải có thể sử dụng ngay, dù một dependency JavaScript lỗi.

Trong **WEB_HTML**, giá trị của JavaScript module không chỉ là chia nhỏ mã sạch hơn. Hiểu **module scope, đồ thị phụ thuộc và hành vi tải/thực thi** giúp bạn chọn đúng cách đưa script vào tài liệu, chẩn đoán lỗi có căn cứ và nâng cấp giao diện mà không đánh đổi khả năng truy cập. Một trang vững vàng không đợi toàn bộ JavaScript thành công mới cho phép người dùng đọc bài, đi theo liên kết hoặc gửi một biểu mẫu hợp lệ.
