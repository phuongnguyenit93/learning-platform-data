# Thứ tự khai báo import map và cách phân giải tên module bằng imports và scopes

Trong một ứng dụng web, bạn muốn viết:

```js
import { createCard } from "app/cards";
import { formatDate } from "shared/dates";
```

Các chuỗi `"app/cards"` và `"shared/dates"` dễ đọc và không phụ thuộc vào độ sâu thư mục của tệp đang import. Tuy nhiên, trình duyệt không tự hiểu những tên này như một trình quản lý gói Node.js. Khi tải JavaScript module trên web, trình duyệt cần **phân giải module specifier thành URL** trước khi có thể tải mô-đun.

**Import map** cho phép khai báo mối liên hệ giữa tên module và địa chỉ URL ngay trong HTML:

```html
<script type="importmap">
{
  "imports": {
    "app/cards": "/modules/cards.mjs",
    "shared/dates": "/modules/shared/dates.mjs"
  }
}
</script>

<script type="module">
  import { createCard } from "app/cards";
  import { formatDate } from "shared/dates";

  console.log(formatDate(new Date()));
</script>
```

Nếu các URL đó trỏ tới module tồn tại, được máy chủ phục vụ đúng loại nội dung và có các export tương ứng, import có thể được phân giải và tải. Nhưng **vị trí khai báo import map rất quan trọng**: khi tên đã được phân giải cho một module trước đó, một import map thêm sau không thể tùy ý thay đổi quyết định đã xảy ra.

Bài thuộc chương **CSS và JavaScript trong HTML** của học phần **WEB_HTML**. Trọng tâm là cách dùng `<script type="importmap">`, thứ tự khai báo so với module, quy tắc **`imports`**, **`scopes`**, mức ưu tiên của các ánh xạ, cách xử lý nhiều import map và phương án dự phòng khi module không tải được. Mục tiêu rộng hơn vẫn là xây dựng trang HTML có cấu trúc đúng ngữ nghĩa, dễ tiếp cận và giữ được nội dung/chức năng cốt lõi khi mạng hoặc JavaScript gặp lỗi.

> **Ý chính:** `imports` cung cấp ánh xạ chung; `scopes` thay đổi ánh xạ dựa trên **URL của module đang import**; và một ánh xạ phải có hiệu lực **trước thời điểm specifier tương ứng được phân giải**. Cách tổ chức đơn giản, dễ bảo trì nhất vẫn là khai báo import map cần thiết **trước** các module sử dụng nó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **module specifier**, **URL của module**, **referrer URL** và import map.
2. Viết import map hợp lệ trong `<script type="importmap">` với JSON thực sự.
3. Sử dụng `imports` cho tên module chính xác và cho nhóm đường dẫn có tiền tố.
4. Phân biệt quy tắc **khớp toàn bộ tên** với quy tắc **khớp tiền tố kết thúc bằng `/`**.
5. Giải thích vì sao quy tắc dài/cụ thể hơn được xét trước quy tắc rộng hơn.
6. Dùng `scopes` để chọn những bản triển khai module khác nhau theo **vị trí URL của module nhập**, không phải theo URL người dùng đang xem một cách tùy tiện.
7. Phân tích quá trình tìm ánh xạ qua **scope cụ thể nhất → scope cha phù hợp → `imports` chung**.
8. Giải thích thứ tự xử lý import map và module, bao gồm trường hợp **nhiều import map** và những quy tắc không thể thay thế ánh xạ cũ hoặc module đã phân giải.
9. Nhận biết giới hạn: import map không đổi `src` của thẻ script, không mặc định áp dụng cho worker/worklet, không phải package manager, và không thay thế cơ chế tải qua HTTP/CORS.
10. Chẩn đoán lỗi bare specifier, JSON, URL, MIME, CORS, tải tài nguyên và các trường hợp tên bị ánh xạ khác mong đợi.
11. Xây dựng ví dụ HTML và module có thể kiểm thử, với nội dung nền tảng vẫn dùng được khi JavaScript không tải.
12. Giải các bài tập tính URL đích, độ ưu tiên, thời điểm khai báo và thiết kế fallback.

## 2. Import map giải quyết vấn đề gì?

Không có import map, một module JavaScript chạy trực tiếp trong trình duyệt thường dùng các specifier dạng URL:

```js
import { createCard } from "./cards.mjs";
import { parseDate } from "../shared/dates.mjs";
import { createButton } from "/ui/button.mjs";
```

Các địa chỉ có nghĩa khi đặt cạnh **URL của module đang import**.

Nhưng trong dự án có nhiều thư mục và nhiều gói, bạn có thể muốn viết tên ngắn hơn:

```js
import { createCard } from "cards";
import { parseDate } from "dates";
import { createButton } from "ui/button";
```

Các tên `"cards"`, `"dates"` và `"ui/button"` là **bare module specifiers**: không bắt đầu bằng `/`, `./`, `../` hoặc một URL scheme rõ ràng. Trình duyệt cần biết chúng trỏ đến đâu.

Khai báo:

```html
<script type="importmap">
{
  "imports": {
    "cards": "/app/cards.mjs",
    "dates": "/shared/dates.mjs",
    "ui/": "/ui/"
  }
}
</script>
```

Khi đó:

| Specifier trong mã | Đường dẫn đích dự kiến |
| --- | --- |
| `"cards"` | `/app/cards.mjs` |
| `"dates"` | `/shared/dates.mjs` |
| `"ui/button.mjs"` | `/ui/button.mjs` |

Import map **không tải module ngay khi đọc JSON**. Nó cung cấp quy tắc cho bước **phân giải**. Việc thực sự tải, xác thực kiểu nội dung và thực thi module diễn ra theo quy trình module của trình duyệt.

### 2.1. Import map không phải trình quản lý gói

Khai báo:

```json
{
  "imports": {
    "charts": "/vendor/charts/index.mjs"
  }
}
```

không tự cài thư viện tên `charts` vào máy chủ. URL `/vendor/charts/index.mjs` phải **thực sự tồn tại**, trả về mã phù hợp và đáp ứng chính sách tải module.

Import map không:

- Chạy lệnh `npm install`.
- Sinh ra tệp JavaScript ở đường dẫn đích.
- Giải quyết mọi phụ thuộc của gói theo thuật toán Node.js.
- Tự tải và chuyển đổi CommonJS thành ES module chạy được trong trình duyệt.
- Tự polyfill các tính năng JavaScript không được hỗ trợ.
- Thay thế kiểm tra bảo mật, phân quyền hoặc chính sách máy chủ.

### 2.2. Điều gì được thay đổi, điều gì không?

Import map thay đổi **bước chọn URL từ module specifier**, không viết lại nội dung tệp nguồn.

```js
import { sum } from "math";
```

Chuỗi `"math"` trong tệp không bị thay về mặt văn bản. Trong môi trường tài liệu có import map phù hợp, thuật toán giải quyết nó tới một URL cụ thể, rồi trình duyệt mới có thể tải module đó.

## 3. Ba loại module specifier cần nhận diện

Một module specifier là chuỗi chỉ định mô-đun cần nhập:

```js
import "utils";
import "./local.mjs";
import "/shared/api.mjs";
import "https://cdn.example.org/lib/core.mjs";
```

| Loại | Ví dụ | Không có import map thì sao? |
| --- | --- | --- |
| **Bare specifier** | `"utils"`, `"@company/ui"` | Thường không phân giải được thành URL trên web |
| **Relative URL-like** | `"./local.mjs"`, `"../shared.mjs"` | Giải quyết tương đối với URL module đang import |
| **Absolute-path/absolute-URL-like** | `"/shared/api.mjs"`, `"https://example.org/a.mjs"` | Có thể giải quyết thành URL theo quy tắc URL |

Import map có thể remap **cả các tên bare lẫn những specifier URL-like phù hợp**. Vì vậy, “import map chỉ dùng cho bare import” là cách diễn giải quá hẹp.

### 3.1. Bare specifier không phải đường dẫn tương đối

Hai dòng khác nhau:

```js
import "lib/format.mjs";
import "./lib/format.mjs";
```

- `"lib/format.mjs"` là tên bare; nếu không có map phù hợp, trình duyệt không tự thêm `./`.
- `"./lib/format.mjs"` là địa chỉ tương đối với **URL của module chứa dòng import**.

Dấu `./` có ý nghĩa cú pháp, không phải trang trí.

### 3.2. Trong một module, `import.meta.url` cho biết điều gì?

```js
console.log(import.meta.url);
```

Trong module được phục vụ qua HTTP, `import.meta.url` thường là URL thực tế của module ấy. URL này rất quan trọng khi phân giải import tương đối và khi xác định **scope phù hợp**.

Đừng nhầm URL của module nhập với `window.location.href` của trang HTML. Hai URL có thể khác nhau hoàn toàn.

## 4. Cú pháp `<script type="importmap">`

Một import map được biểu diễn bằng **JSON object** đặt trực tiếp trong nội dung của phần tử `script` có `type="importmap"`:

```html
<head>
  <meta charset="utf-8">
  <title>Ví dụ import map</title>

  <script type="importmap">
  {
    "imports": {
      "app/": "/modules/app/",
      "shared/": "/modules/shared/"
    }
  }
  </script>

  <script type="module" src="/modules/app/main.mjs"></script>
</head>
```

Các điểm quan trọng:

1. Đây là **dữ liệu JSON**, không phải JavaScript chạy trực tiếp.
2. Import map thông thường nằm **inline**, không tham chiếu một URL JSON bằng thuộc tính `src`.
3. Nó phải được **xử lý trước** những lần phân giải module cần dùng các quy tắc của nó.
4. Mục `imports` và `scopes` có tên cụ thể; không thể tùy ý đặt tên trường khác rồi mong trình duyệt hiểu.
5. Import map có phạm vi gắn với môi trường tài liệu, không phải một biến JavaScript toàn cục có thể tự do thay thế bất kỳ lúc nào.
6. Mã JavaScript thực thi bằng `<script type="module">`, không phải bằng script `type="importmap"`.

### 4.1. JSON khác JavaScript object literal

Không hợp lệ vì khóa không trích dẫn:

```html
<script type="importmap">
{
  imports: {
    "app": "/app.mjs"
  }
}
</script>
```

Không hợp lệ vì có comment JSON và dấu phẩy dư:

```html
<script type="importmap">
{
  "imports": {
    "app": "/app.mjs", // Chú thích không thuộc JSON chuẩn
  }
}
</script>
```

Nên viết:

```html
<script type="importmap">
{
  "imports": {
    "app": "/app.mjs"
  }
}
</script>
```

Nếu import map bị lỗi parse hoặc cấu trúc, trình duyệt có thể báo lỗi trong Console và module dùng tên bare sẽ không phân giải như dự kiến.

### 4.2. Import map không cần thẻ đóng kiểu JavaScript module riêng

Trong HTML, `<script type="importmap">` vẫn cần `</script>`. Nội dung của nó được xử lý theo quy tắc script element, nhưng **không được thực thi như JS**.

Tránh đưa dữ liệu không tin cậy vào JSON bằng nối chuỗi thô. Trong nội dung một `script` của HTML, chuỗi `</script>` còn có thể kết thúc phần tử ở mức HTML tokenizer dù xuất hiện trong chuỗi JSON. Tạo HTML và escape an toàn theo ngữ cảnh là yêu cầu riêng với việc JSON hợp lệ.

### 4.3. Các thuộc tính không dùng cho import map inline

Không dùng `src`, `defer`, `async`, `nomodule`, `integrity`, `crossorigin` hoặc `referrerpolicy` trên chính thẻ import map như thể đây là script JavaScript tải từ mạng. Chúng không phải cách cấu hình import map theo mô hình HTML của tính năng.

Nếu muốn cung cấp metadata integrity cho module dependency, import map có **trường JSON `integrity`** riêng ở những môi trường hỗ trợ, khác với việc gắn attribute `integrity` vào `<script type="importmap">`.

## 5. Thứ tự khai báo: map trước module cần sử dụng

Đây là phần đặc biệt quan trọng của bài.

**Cách viết đáng tin nhất:**

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Đúng thứ tự</title>

  <script type="importmap">
  {
    "imports": {
      "app": "/modules/app.mjs"
    }
  }
  </script>

  <script type="module">
    import "app";
  </script>
</head>
<body>
  <h1>Trang dùng module</h1>
</body>
</html>
```

Trình duyệt xử lý import map trước khi phân giải specifier `"app"` cho module nằm sau nó.

### 5.1. Sơ đồ thời điểm

```text
Parser đọc HTML
      │
      ▼
Gặp <script type="importmap">
      │
      ▼
Parse JSON + cập nhật import map có hiệu lực
      │
      ▼
Gặp <script type="module">
      │
      ▼
Phân giải các specifier và tạo đồ thị module
      │
      ▼
Tải tài nguyên module, liên kết, thực thi
```

Sơ đồ chỉ mô tả **quan hệ cần giữ**. Trình duyệt có thể phát hiện tài nguyên sớm và có nhiều công việc xen kẽ; đừng dùng sơ đồ để suy tất cả request bắt đầu tuần tự tuyệt đối.

### 5.2. Sai lầm: đặt map sau module và hy vọng nó sửa được lỗi trước đó

```html
<script type="module">
  import "app";
</script>

<script type="importmap">
{
  "imports": {
    "app": "/modules/app.mjs"
  }
}
</script>
```

Đây là cấu trúc **không nên dùng**. Một lần phân giải `"app"` có thể xảy ra trước khi import map sau được xử lý; nếu đã thất bại hoặc đã được ghi nhận trong tập kết quả phân giải, không thể coi map khai báo sau là cách “làm lại” module đã lỗi.

**Không được suy từ việc module code thường được thực thi sau parsing rằng map đặt phía dưới luôn kịp có hiệu lực.** Phân giải và tải module có thể xảy ra sớm hơn thời điểm thực thi.

### 5.3. Quy tắc thực hành

- Đặt import map trong `head` trước các `<script type="module">` cần dùng.
- Nếu dùng `<link rel="modulepreload">` cho module có bare import phụ thuộc map, đặt import map cần thiết **trước những thao tác phân giải liên quan đến preload**.
- Đừng gọi `import()` dùng bare specifier trong classic script trước khi map cần thiết được xử lý.
- Khi có nhiều map, đừng thiết kế dựa trên khả năng **ghi đè** một tên đã được map trước đó.

### 5.4. `type="module"` không đồng nghĩa `type="importmap"`

| Thẻ | Vai trò |
| --- | --- |
| `<script type="importmap">` | Cung cấp quy tắc phân giải, **không chạy mã JS trong JSON** |
| `<script type="module" src="/app/main.mjs">` | Nạp một entry module thực thi |
| `<script type="module">import "app";</script>` | Thực thi module inline có dependency |
| `<script>...</script>` | Classic script, có hành vi parser/execution khác |

Import map có thể tồn tại trước khi module chạy. Đây là dữ liệu để giải quyết dependency, không phải một module JavaScript.

## 6. `imports`: ánh xạ chung cho toàn tài liệu

Cấu trúc đơn giản nhất:

```html
<script type="importmap">
{
  "imports": {
    "logger": "/modules/logger.mjs",
    "validator": "/modules/validator.mjs",
    "ui/button": "/ui/button.mjs"
  }
}
</script>
```

Khi các module trong tài liệu viết:

```js
import { log } from "logger";
import { validate } from "validator";
import { makeButton } from "ui/button";
```

trình duyệt có thể giải quyết từng tên theo ánh xạ `imports`.

### 6.1. Khớp chính xác

Quy tắc:

```json
{
  "imports": {
    "ui": "/ui/index.mjs"
  }
}
```

khớp `"ui"`, nhưng **không tự khớp** `"ui/button.mjs"`.

Muốn ánh xạ nhóm con, hãy dùng quy tắc kết thúc bằng dấu `/`.

### 6.2. Ánh xạ tiền tố

```json
{
  "imports": {
    "ui/": "/modules/ui/"
  }
}
```

Kết quả khái niệm:

```text
"ui/button.mjs"
   khớp tiền tố "ui/"
   phần còn lại: "button.mjs"
             │
             ▼
"/modules/ui/" + "button.mjs"
             │
             ▼
"/modules/ui/button.mjs"
```

Tên `"ui"` **không khớp** `"ui/"` vì thiếu dấu `/`. Nếu cần cả tên gốc và nhóm con, khai báo hai quy tắc:

```json
{
  "imports": {
    "ui": "/modules/ui/index.mjs",
    "ui/": "/modules/ui/"
  }
}
```

### 6.3. Cả key và đích phải kết thúc bằng `/` khi dùng prefix mapping

Không hợp lệ cho mục đích remap prefix:

```json
{
  "imports": {
    "ui/": "/modules/ui"
  }
}
```

Key kết thúc bằng `/` nhưng value không có dấu `/` cuối. Quy tắc này không được dùng như một ánh xạ tiền tố thành công; có thể dẫn tới lỗi phân giải.

Đúng:

```json
{
  "imports": {
    "ui/": "/modules/ui/"
  }
}
```

### 6.4. Vì sao không nối chuỗi tùy ý?

Import map phân giải URL theo quy tắc chuẩn, có kiểm tra việc một phần đường dẫn được nối có làm **thoát ra ngoài tiền tố URL đích** hay không.

Đừng dùng cấu trúc như `"ui/../private.mjs"` và kỳ vọng nó tự động truy cập ngoài `/modules/ui/`. Nếu phép phân giải phần dư đi ra ngoài tiền tố được ánh xạ, nó có thể thất bại.

Đây không phải hệ thống phân quyền cho tệp; ngay cả khi map giới hạn một đường phân giải, server vẫn cần kiểm soát tài nguyên có thể truy cập.

## 7. Quy tắc cụ thể nhất thắng: exact và longest prefix

Xét:

```html
<script type="importmap">
{
  "imports": {
    "lib/": "/vendor/lib/",
    "lib/widgets/": "/app/widgets/",
    "lib/widgets/button.mjs": "/custom/button-v2.mjs"
  }
}
</script>
```

Kết quả:

| Import specifier | Quy tắc được chọn | URL đích |
| --- | --- | --- |
| `"lib/math.mjs"` | `"lib/"` | `/vendor/lib/math.mjs` |
| `"lib/widgets/grid.mjs"` | `"lib/widgets/"` | `/app/widgets/grid.mjs` |
| `"lib/widgets/button.mjs"` | Khớp exact dài hơn | `/custom/button-v2.mjs` |
| `"lib"` | Không có quy tắc khớp | Thường lỗi bare specifier |

### 7.1. Không phụ thuộc thứ tự dòng JSON

Bạn có thể viết `"lib/widgets/"` trước hoặc sau `"lib/"` trong object; **độ cụ thể của key**, không phải thứ tự dòng trong file JSON, quyết định ưu tiên khớp.

Đó là lý do câu “quy tắc nào xuất hiện trước trong `imports` được xét trước” là **sai** nếu nói về thứ tự thuộc tính trong cùng một object.

### 7.2. Độ dài có ý nghĩa khi các key phù hợp

Một key dài nhưng **không khớp** specifier không tham gia cạnh tranh. Trình duyệt xét các ứng viên có thể khớp và ưu tiên khớp cụ thể theo thuật toán.

### 7.3. Đừng nhầm ưu tiên prefix với thứ tự nhiều import map

Hai vấn đề khác nhau:

1. **Trong một map:** quy tắc khớp cụ thể hơn được ưu tiên.
2. **Giữa các map được xử lý tuần tự:** quy tắc mới không tùy ý ghi đè quy tắc cũ có cùng khóa và scope.

Cần nắm cả hai để đọc được ứng dụng lớn.

## 8. URL đích được giải quyết tương đối với đâu?

Các value trong import map như `"./modules/a.mjs"` được giải quyết **theo base URL của tài liệu chứa import map** tại thời điểm xử lý, không theo thư mục chứa module đang thực hiện import.

Giả sử trang được phục vụ ở:

```text
https://learn.example.org/courses/html/index.html
```

và map:

```html
<script type="importmap">
{
  "imports": {
    "math": "./modules/math.mjs",
    "ui/": "/assets/ui/"
  }
}
</script>
```

Khi không có phần tử `base` can thiệp:

- `"math"` trỏ tới `https://learn.example.org/courses/html/modules/math.mjs`.
- `"ui/button.mjs"` trỏ tới `https://learn.example.org/assets/ui/button.mjs`.

Bây giờ giả sử module thực hiện import nằm tại:

```text
https://learn.example.org/courses/html/features/main.mjs
```

Trong module ấy:

```js
import "math";
import "./helper.mjs";
```

- `"math"` được ánh xạ qua import map của tài liệu.
- `"./helper.mjs"` không có remap riêng sẽ được giải quyết tương đối với **URL module đang nhập**, thành `/courses/html/features/helper.mjs`.

### 8.1. Có `<base href>` thì sao?

Phần tử `base` có thể thay đổi **document base URL**. Điều đó ảnh hưởng cách các địa chỉ tương đối trong import map được giải quyết khi map được xử lý.

```html
<head>
  <base href="/web-app/">

  <script type="importmap">
  {
    "imports": {
      "utils": "./modules/utils.mjs"
    }
  }
  </script>
</head>
```

Trong trường hợp tương ứng, `"utils"` trỏ tới `/web-app/modules/utils.mjs`, không nhất thiết thư mục của URL hiển thị trên thanh địa chỉ.

Đừng thay `<base>` một cách tùy tiện trong dự án vì nó còn ảnh hưởng nhiều URL tương đối khác như liên kết. Hãy đặt import map và base URL nhất quán và kiểm thử.

### 8.2. `scopes` cũng dùng base URL tài liệu để chuẩn hóa key

Một scope key như `"/features/"` được hiểu là URL prefix tương ứng theo base URL, **không phải** chỉ một chuỗi tên thư mục được so với document path tùy hứng.

Các value bên trong scope cũng được giải quyết theo **document base URL của import map**, chứ không tự trở thành đường dẫn tương đối với thư mục scope.

## 9. `scopes`: điều kiện theo URL của module đang import

`imports` là ánh xạ chung. `scopes` cho phép khai báo các quy tắc ưu tiên khi **module thực hiện import** nằm ở một URL hoặc vùng URL cụ thể.

Ví dụ:

```html
<script type="importmap">
{
  "imports": {
    "logger": "/shared/logger-stable.mjs"
  },
  "scopes": {
    "/features/reports/": {
      "logger": "/features/reports/logger-debug.mjs"
    }
  }
}
</script>
```

Hai module khác nhau:

```js
// /features/reports/main.mjs
import { log } from "logger";
```

```js
// /features/profile/main.mjs
import { log } from "logger";
```

Kết quả:

| Referrer module | Specifier | URL được chọn |
| --- | --- | --- |
| `/features/reports/main.mjs` | `"logger"` | `/features/reports/logger-debug.mjs` |
| `/features/profile/main.mjs` | `"logger"` | `/shared/logger-stable.mjs` |

### 9.1. Scope là URL của referrer, không phải điều kiện theo địa chỉ trang

Giả sử người dùng đang xem:

```text
https://learn.example.org/dashboard
```

Trang đó tải:

```text
/modules/reports/main.mjs
/modules/profile/main.mjs
```

Scope `"/modules/reports/"` áp dụng khi **module dưới URL ấy** thực hiện import, dù trang HTML hiện có URL `/dashboard`.

Đừng nói “scope áp dụng khi trang đang ở URL `/modules/reports/`” nếu điều thực sự phân giải là import từ module có referrer ở đó.

### 9.2. Scope không phải phạm vi CSS hoặc DOM

Không có chuyện:

```html
<section id="reports">
  <!-- Những phần tử con tự dùng import map scope reports -->
</section>
```

Phạm vi import map **không dựa trên vị trí DOM, id của container hoặc tên CSS class**. Nó dựa vào **URL của module tham chiếu** khi giải quyết specifier.

### 9.3. Module con có referrer riêng

Nếu module `/features/reports/main.mjs` nhập `"logger"`, nó dùng scope reports. Nhưng nếu nó nhập `/shared/adapter.mjs` và chính adapter tiếp tục nhập `"logger"`, lần phân giải thứ hai xét **URL của adapter**, không kế thừa scope của module gốc một cách máy móc.

Đây là lý do người học phải vẽ **đồ thị module và URL từng nút** khi phân tích nhiều scopes.

## 10. Scope cụ thể nhất → scope ít cụ thể hơn → `imports`

Một bản đồ có nhiều scope lồng nhau:

```html
<script type="importmap">
{
  "imports": {
    "theme": "/themes/default.mjs",
    "logger": "/shared/logger.mjs",
    "dates": "/shared/dates.mjs"
  },
  "scopes": {
    "/features/": {
      "theme": "/themes/feature.mjs"
    },
    "/features/reports/": {
      "logger": "/features/reports/logger.mjs"
    }
  }
}
</script>
```

Kết quả:

| Module đang import từ | `"theme"` | `"logger"` | `"dates"` |
| --- | --- | --- | --- |
| `/main.mjs` | `/themes/default.mjs` | `/shared/logger.mjs` | `/shared/dates.mjs` |
| `/features/profile.mjs` | `/themes/feature.mjs` | `/shared/logger.mjs` | `/shared/dates.mjs` |
| `/features/reports/main.mjs` | `/themes/feature.mjs` | `/features/reports/logger.mjs` | `/shared/dates.mjs` |

### 10.1. Cách tìm bằng bốn bước

Khi module `/features/reports/main.mjs` muốn nhập `"theme"`:

1. URL referrer thuộc scope `"/features/reports/"` cụ thể nhất.
2. Scope đó **không có `"theme"`**.
3. Xét scope `"/features/"` ít cụ thể hơn và tìm thấy `"theme"`.
4. Chọn `/themes/feature.mjs`; không dùng ánh xạ chung.

Khi module đó muốn nhập `"dates"`:

1. Scope reports không có `"dates"`.
2. Scope features không có `"dates"`.
3. `imports` chung có `"dates"`.
4. Chọn `/shared/dates.mjs`.

### 10.2. Scope có tính ghi đè theo khóa, không thay thế toàn bộ imports

Một scope chỉ định một khóa `"logger"` không làm biến mất mọi ánh xạ chung như `"dates"`. Thuật toán có thể **fallback** xuống scope ít cụ thể hơn rồi `imports` nếu không có quy tắc phù hợp ở tầng cụ thể.

### 10.3. Nếu một scope chặn rõ ràng thì sao?

Trong quá trình chuẩn hóa, một số rule không hợp lệ có thể có kết quả ánh xạ dạng `null`. Một quy tắc đã khớp nhưng kết quả là `null` có thể gây **lỗi phân giải**, không phải lúc nào cũng tiếp tục fallback.

Đừng coi `null` là value URL có thể tải; các value import map hợp lệ thông thường là chuỗi URL phù hợp. Khi import map cảnh báo quy tắc không hợp lệ, hãy **sửa map** thay vì dựa vào fallback mơ hồ.

## 11. Phân biệt URL scope và specifier prefix

Cùng có dấu `/` ở cuối nhưng chúng dùng cho **hai phép khớp khác nhau**:

| Vị trí | Ví dụ | Dùng để khớp |
| --- | --- | --- |
| `imports` key | `"ui/"` | Chuỗi **module specifier** muốn nhập |
| `scopes` key | `"/modules/reports/"` | **URL referrer** của module đang thực hiện import |
| Key bên trong scope | `"ui/"` | Chuỗi **module specifier**, sau khi scope đã phù hợp |

Ví dụ:

```json
{
  "imports": {
    "ui/": "/shared/ui/"
  },
  "scopes": {
    "/modules/reports/": {
      "ui/": "/reports/ui/"
    }
  }
}
```

Nếu `/modules/reports/chart.mjs` nhập `"ui/button.mjs"`, chọn `/reports/ui/button.mjs`.

Nếu `/modules/profile.mjs` nhập `"ui/button.mjs"`, chọn `/shared/ui/button.mjs`.

### 11.1. Cẩn thận với scope key không có `/` cuối

Một scope key có thể chỉ một URL cụ thể hoặc chỉ ảnh hưởng những URL khớp theo quy tắc scope; để biểu diễn **cả một thư mục**, nên dùng đuôi `/`:

```json
{
  "scopes": {
    "/modules/reports/": {
      "logger": "/reports/logger.mjs"
    }
  }
}
```

Đừng tự suy rằng khóa `"/modules/reports"` sẽ khớp mọi đường con chỉ vì tên thư mục nhìn có vẻ giống. Hãy dùng dạng đúng mục đích và kiểm tra.

### 11.2. Đừng lấy URL trang thay URL module

Với trang `/dashboard` tải module `/modules/reports/main.mjs`, việc xét scope bắt đầu từ `/modules/reports/main.mjs` khi chính module đó nhập, **không phải từ `/dashboard`**.

Nếu importer là một **module inline trong trang**, ngữ cảnh URL tham chiếu sẽ khác module nằm trong tệp. Khi cần scope chính xác và ổn định, nên dùng module entry từ tệp có URL rõ ràng và kiểm tra kết quả trong browser.

## 12. Nhiều import map: đã được hỗ trợ trong mô hình chuẩn, nhưng không thể tùy ý ghi đè

Một số tài liệu cũ mô tả giới hạn “mỗi document chỉ có một import map, và phải có trước mọi import module”. **Mô hình HTML hiện hành cho phép xử lý nhiều import map trong cùng document**, có thuật toán merge nhằm giữ các kết quả phân giải đã xác lập.

Điểm cần hiểu:

1. Một import map **mới** có thể bổ sung quy tắc chưa tồn tại và chưa ảnh hưởng tới module/specifier đã phân giải.
2. Nếu map mới định nghĩa **cùng scope và cùng specifier key** với quy tắc cũ, quy tắc cũ được giữ; quy tắc trùng từ map mới không ghi đè.
3. Nếu quy tắc mới có thể thay đổi kết quả của **module đã được phân giải trước**, quy tắc ấy có thể bị loại khi merge.
4. Các quy tắc không xung đột vẫn có thể được bổ sung.
5. Mức triển khai thực tế cần được kiểm tra trên các trình duyệt mục tiêu; đừng thiết kế đường khởi động quan trọng dựa vào thứ tự rối rắm.

### 12.1. Ví dụ hai map không trùng khóa

```html
<script type="importmap">
{
  "imports": {
    "core": "/modules/core.mjs"
  }
}
</script>

<script type="importmap">
{
  "imports": {
    "charts": "/modules/charts.mjs"
  }
}
</script>

<script type="module">
  import "core";
  import "charts";
</script>
```

Nếu cả hai map đã được xử lý và môi trường hỗ trợ mô hình merge tương ứng, các tên `"core"` và `"charts"` có thể đều được phân giải.

### 12.2. Ví dụ map mới không ghi đè khóa đã có

```html
<script type="importmap">
{
  "imports": {
    "core": "/modules/core-v1.mjs"
  }
}
</script>

<script type="importmap">
{
  "imports": {
    "core": "/modules/core-v2.mjs"
  }
}
</script>

<script type="module">
  import "core";
</script>
```

Trong mô hình merge của HTML, quy tắc trùng khóa/scope được định nghĩa trước **tiếp tục có hiệu lực**. Không nên kỳ vọng map thứ hai thay `core` thành v2.

### 12.3. Quy tắc khác khóa cũng có thể bị loại nếu ảnh hưởng resolution đã xảy ra

Giả sử trước đó có quy tắc rộng:

```json
{
  "imports": {
    "ui/": "/modules/ui-v1/"
  }
}
```

Một module đã phân giải `"ui/button.mjs"` thành `/modules/ui-v1/button.mjs`.

Sau đó map mới cố thêm:

```json
{
  "imports": {
    "ui/button.mjs": "/modules/ui-v2/button.mjs"
  }
}
```

Mặc dù **key exact mới khác** key prefix cũ, nó có thể làm thay đổi kết quả của một specifier **đã phân giải**. Thuật toán merge có thể bỏ quy tắc mới để không tạo ra hai quyết định trái nhau cho cùng trường hợp.

**Kết luận:** không thể chỉ kiểm tra “key của map mới có trùng key cũ không”. Còn phải xét **những lần phân giải đã diễn ra**.

### 12.4. Không dùng import map như bộ chuyển phiên bản động tùy ý

Không nên xây giao diện kiểu:

```text
Ứng dụng đang dùng "ui" → phiên bản A
Người dùng bấm nút
Thêm import map thứ hai đổi "ui" → phiên bản B
Mong tất cả import "ui" chuyển sang B
```

Cơ chế module không làm như vậy. Import map không phải API hot-reload toàn bộ đồ thị module đã tải.

Nếu cần đổi phiên bản ứng dụng, dùng kiến trúc phát hành và tải module có phiên bản rõ, hoặc cơ chế định tuyến/dependency phù hợp được triển khai có chủ đích.

## 13. Vì sao thứ tự quan trọng ngay cả khi module có tính “defer”?

ES module script trong HTML thông thường không chạy theo cùng cơ chế chặn parser tức thời của một classic script đồng bộ. Tuy nhiên, **thời điểm thực thi** không đồng nhất với **thời điểm phát hiện/phân giải dependency**.

```html
<script type="module" src="/modules/main.mjs"></script>

<script type="importmap">
{
  "imports": {
    "shared": "/modules/shared.mjs"
  }
}
</script>
```

Nếu `/modules/main.mjs` có:

```js
import "shared";
```

thì đặt map dưới entry module là **rủi ro/không đáng tin**, vì quá trình tạo đồ thị module có thể đã yêu cầu phân giải `"shared"`. Đừng dựa vào thực tế mã entry chỉ thực thi sau parsing để khẳng định ánh xạ đến sau còn đủ sớm.

### 13.1. `modulepreload` cũng liên quan resolution

```html
<link rel="modulepreload" href="/modules/main.mjs">
```

Module preload có thể bắt đầu tải và xử lý dependency sớm. Nếu bạn dùng import map cho các dependency trong graph, hãy bố trí map **trước** các chỗ mà môi trường có thể phân giải chúng, kể cả preload khi phù hợp.

### 13.2. Import động sau khi map được xử lý

```js
async function openFeature() {
  const module = await import("feature");
  module.start();
}
```

Nếu `"feature"` chưa từng được phân giải theo ngữ cảnh liên quan và import map phù hợp đã được xử lý trước khi `import()` chạy, nó có thể dùng quy tắc mới.

Nhưng đừng kết luận mọi tên đều có thể đổi vì `import()` là động: **những lần phân giải đã có** và quy tắc trùng vẫn giới hạn các map được thêm sau.

### 13.3. Lời khuyên triển khai

Đối với đa số ứng dụng và tài liệu học:

```text
DOCTYPE + charset
        ↓
import map đầy đủ, ổn định
        ↓
modulepreload khi cần
        ↓
module entry
        ↓
DOM có nội dung và đường sử dụng gốc
```

Một import map đầy đủ, nhất quán trước module thường dễ kiểm tra hơn nhiều map bổ sung theo thời gian.

## 14. Ánh xạ specifier URL-like: không chỉ bare names

Giả sử module ở `/app/main.mjs` viết:

```js
import { helper } from "./helper.mjs";
```

Một import map có thể remap địa chỉ được chuẩn hóa của specifier URL-like:

```html
<script type="importmap">
{
  "imports": {
    "/app/helper.mjs": "/app/helper-v2.mjs"
  }
}
</script>
```

Khi module ở `/app/main.mjs` thực hiện `import "./helper.mjs"`, URL thông thường sẽ là `/app/helper.mjs`. Nếu map có quy tắc phù hợp, nó có thể remap sang `/app/helper-v2.mjs`.

### 14.1. Cần hiểu chuẩn hóa URL

Với URL-like specifier, browser có thể chuẩn hóa key URL theo base URL trước khi so khớp. Vì vậy, key tương tự `"/app/helper.mjs"` không phải lúc nào được so sánh theo từng ký tự nguyên thủy với chuỗi `"./helper.mjs"` trong source.

Đây là một khác biệt so với tên bare.

### 14.2. Vì sao remap URL-like cần thận trọng?

- Dễ tạo kết quả khác dự đoán nếu nhiều module ở thư mục khác nhau dùng `"./helper.mjs"`.
- Dễ nhầm giữa base URL của document, URL của referrer và URL key đã chuẩn hóa.
- Có thể khó xem ý định khi mã nguồn chỉ có relative imports.

Nếu mục tiêu là một dependency dùng nhiều nơi, đặt một bare name rõ như `"shared/helper"` và khai báo `imports` tường minh thường dễ bảo trì.

## 15. Một bài toán phân giải hoàn chỉnh: nhiều tầng scopes và prefixes

Giả sử tài liệu ở `https://learn.example.org/app/index.html` dùng import map:

```html
<script type="importmap">
{
  "imports": {
    "ui/": "/lib/ui/",
    "utils": "/lib/utils.mjs",
    "chart": "/lib/chart-stable.mjs"
  },
  "scopes": {
    "/features/": {
      "ui/": "/features/ui/"
    },
    "/features/analytics/": {
      "chart": "/features/analytics/chart-v2.mjs",
      "ui/button.mjs": "/features/analytics/button-special.mjs"
    }
  }
}
</script>
```

Các module:

```text
/features/analytics/main.mjs
/features/profile/main.mjs
/app/main.mjs
```

Đáp án:

| Referrer | Specifier | Quy tắc ưu tiên | URL đích |
| --- | --- | --- | --- |
| `/features/analytics/main.mjs` | `"ui/button.mjs"` | Scope analytics, key exact | `/features/analytics/button-special.mjs` |
| `/features/analytics/main.mjs` | `"ui/modal.mjs"` | Scope features, prefix `ui/` | `/features/ui/modal.mjs` |
| `/features/analytics/main.mjs` | `"chart"` | Scope analytics | `/features/analytics/chart-v2.mjs` |
| `/features/analytics/main.mjs` | `"utils"` | `imports` | `/lib/utils.mjs` |
| `/features/profile/main.mjs` | `"ui/button.mjs"` | Scope features | `/features/ui/button.mjs` |
| `/features/profile/main.mjs` | `"chart"` | `imports` | `/lib/chart-stable.mjs` |
| `/app/main.mjs` | `"ui/button.mjs"` | `imports` | `/lib/ui/button.mjs` |

### 15.1. Giải từng bước cho `"ui/modal.mjs"`

Từ `/features/analytics/main.mjs`:

1. Scope analytics phù hợp nhưng chỉ có `"chart"` và `"ui/button.mjs"`, **không khớp** `"ui/modal.mjs"`.
2. Scope `/features/` cũng phù hợp, có key prefix `"ui/"`.
3. Lấy phần dư `"modal.mjs"`.
4. Ghép theo URL prefix `/features/ui/`.
5. Chọn `/features/ui/modal.mjs`.

### 15.2. Giải cho module ngoài các scope

Từ `/app/main.mjs`, không scope nào trong ví dụ phù hợp; dùng `imports` chung. `"ui/button.mjs"` đi tới `/lib/ui/button.mjs`.

### 15.3. Cách tự kiểm tra kết quả

Với mỗi dòng import, hãy luôn viết ra:

```text
(1) URL đầy đủ của module đang import
(2) Chuỗi specifier
(3) Các scope phù hợp, theo độ cụ thể giảm dần
(4) Quy tắc khớp specifier cụ thể nhất ở mỗi scope
(5) Nếu không có, fallback về imports
(6) URL đích sau khi chuẩn hóa
(7) Tệp/module thực sự có thể tải hay không
```

Không bỏ bước (1); đây là điểm dễ gây sai nhất khi đọc `scopes`.

## 16. Import map có áp dụng cho `<script src>`, classic script và worker không?

Một import map là cơ chế dành cho **module specifier resolution** trong phạm vi phù hợp của tài liệu.

### 16.1. `src` của module entry

```html
<script type="importmap">
{
  "imports": {
    "entry": "/modules/main.mjs"
  }
}
</script>

<script type="module" src="entry"></script>
```

Đoạn thứ hai **không nên dùng** với ý định `src="entry"` được import map chuyển thành `/modules/main.mjs`. Thuộc tính `src` của script dùng quy tắc URL riêng; import map không thay thế nó.

Đúng:

```html
<script type="module" src="/modules/main.mjs"></script>
```

Trong `/modules/main.mjs` có thể viết:

```js
import { helper } from "shared/helper";
```

nếu map đã khai báo `"shared/helper"`.

### 16.2. Classic script

Trong classic script:

```html
<script>
  // Đây là classic script, không phải ES module.
  // import { x } from "pkg";  // Không phải cú pháp static import hợp lệ ở đây.
</script>
```

Cú pháp static `import ... from ...` không được viết trực tiếp trong classic script theo cách của module. Tuy nhiên, biểu thức **dynamic `import()`** có thể được dùng trong ngữ cảnh hỗ trợ và khi phân giải module theo quy tắc liên quan.

### 16.3. Worker và worklet

Import map gắn với document **không mặc định được áp dụng cho module trong worker hoặc worklet**. Khi tạo module worker, cần sử dụng các URL/module specifier theo khả năng được hỗ trợ của môi trường riêng, hoặc công cụ build/giải pháp được thiết kế cho môi trường đó.

Đừng cho rằng import `"ui/button"` trong trang hoạt động thì cùng một specifier bare trong worker cũng hoạt động tự động.

### 16.4. CSS `@import` không dùng import map JavaScript

```css
@import url("./theme.css");
```

Đây là cú pháp tải stylesheet; không nằm trong cơ chế phân giải JavaScript module specifier của import map. Tên `imports` có thể khiến người học nghĩ nó điều khiển mọi loại import, nhưng thực tế **không phải**.

## 17. Lỗi phổ biến: specifier được ánh xạ nhưng module vẫn không tải

Một import map hợp lệ chỉ giải quyết bước chọn URL. Các điều kiện sau vẫn có thể làm module thất bại:

| Hiện tượng | Nguyên nhân thường gặp | Nơi kiểm tra |
| --- | --- | --- |
| “Failed to resolve module specifier” | Bare specifier chưa được map hoặc map chưa có hiệu lực | Console, import map, thứ tự script |
| HTTP 404 cho module | URL đích sai hoặc tệp chưa triển khai | Network, đường dẫn máy chủ |
| MIME type không phù hợp | Server trả HTML fallback hoặc sai Content-Type thay cho JS | Network Response Headers |
| CORS error | Module đến từ origin khác không có chính sách CORS cho phép | Console, headers |
| Lỗi export không tồn tại | Module URL đúng nhưng không export tên được import | Console, mã module |
| Lỗi cú pháp JS trong module | Module tải được nhưng parse thất bại | Console, Sources |
| CSP chặn script/map | Chính sách bảo mật không cho phép tài nguyên hoặc inline block cần thiết | Console, response headers |
| Chữ ký integrity thất bại | Metadata integrity không khớp tài nguyên | Network, Console |
| Map mới không đổi URL | Key xung đột hoặc ảnh hưởng resolution đã có | Console warning, thứ tự map |

### 17.1. Một lỗi thường gặp khi dùng máy chủ phát triển

Khi request tới `/modules/app.mjs` không tồn tại, một số cấu hình ứng dụng trả về **trang HTML index** để hỗ trợ client-side routing. Nhưng trình duyệt đang mong nhận **JavaScript module**.

Kết quả là lỗi MIME hoặc parse, không phải dấu hiệu import map không biết phân giải.

Hãy mở Network và kiểm tra:

- URL thực tế được request.
- Status code.
- `Content-Type`.
- Response body có phải JS module đúng không.
- Có redirect hoặc fallback lạ không.

### 17.2. Module ở origin khác cần CORS phù hợp

```json
{
  "imports": {
    "charts": "https://cdn.example.org/charts/index.mjs"
  }
}
```

Khai báo URL hợp lệ không tự vượt qua CORS. Tài nguyên module cross-origin phải được phục vụ theo các chính sách liên quan. Với ứng dụng có dữ liệu nhạy cảm hoặc yêu cầu chuỗi cung ứng, cần quản lý origin, integrity, cập nhật và các chính sách bảo mật phù hợp.

## 18. `integrity` trong import map: liên quan, nhưng không thay thứ tự phân giải

Ngoài `imports` và `scopes`, mô hình import map hiện hành có thể chứa một trường JSON **`integrity`** để gắn metadata xác minh tính toàn vẹn cho URL module ở những điều kiện phù hợp.

Ví dụ hình thức (giá trị hash dưới đây chỉ là vị trí minh họa, **không phải digest hợp lệ của tệp thật**):

```json
{
  "imports": {
    "lib": "https://cdn.example.org/lib/index.mjs"
  },
  "integrity": {
    "https://cdn.example.org/lib/index.mjs": "sha384-THAY_BANG_DIGEST_THAT"
  }
}
```

Lưu ý:

- `integrity` **không chọn module specifier**; `imports`/`scopes` đảm nhiệm việc ấy.
- Metadata integrity có ý nghĩa khi trình duyệt dùng nó trong yêu cầu tải module theo quy tắc tương ứng.
- Hash phải được tạo từ nội dung thực và có thuật toán/định dạng đúng; chuỗi placeholder không chạy được.
- Integrity không thay thế CORS, HTTPS, cập nhật phụ thuộc có kiểm soát hoặc kiểm tra nội dung.
- Không gắn nhầm attribute `integrity` lên thẻ import map rồi tưởng đó là cấu hình cho mọi dependency.

Với người học mới, hãy **nắm chắc độ ưu tiên và thứ tự import map trước**; metadata integrity là bước bổ sung khi dự án triển khai phân phối dependency nghiêm túc.

## 19. Bảo mật và dữ liệu không tin cậy

Import map là một phần của quyết định **mã nào được trình duyệt tải và chạy**. Vì vậy, nó có ý nghĩa bảo mật:

- Nếu kẻ tấn công có thể thay URL trong map, các import trong ứng dụng có thể bị trỏ tới mã không mong muốn.
- Nếu nhập URL module từ dữ liệu người dùng, cần kiểm soát nguồn và chính sách.
- Module tải từ bên ngoài cần được đánh giá như một phần của chuỗi cung ứng.
- Import map không phải sandbox cho mã lạ.
- Module trong trang có quyền JavaScript theo ngữ cảnh trang và bị giới hạn bởi những cơ chế bảo mật liên quan của web.
- `scopes` không phải cơ chế cấp quyền cho từng thư mục hoặc nhóm người dùng.

### 19.1. Không chèn JSON từ chuỗi chưa escape

Mẫu nguy hiểm:

```text
HTML template:
<script type="importmap">
{"imports":{"lib":"DỮ LIỆU_URL_TỪ_NGUỒN_KHÔNG_TIN_CẬY"}}
</script>
```

Nếu ghép chuỗi không được encode đúng cho ngữ cảnh JSON **và** HTML `script`, dữ liệu ngoài có thể phá cấu trúc hoặc đổi ánh xạ.

Nên dùng cấu hình module được kiểm soát tại build/server, serialize JSON đúng và bảo vệ ngữ cảnh HTML. Không xây bộ xử lý import map riêng từ `innerHTML` rồi giả định giá trị đã an toàn.

### 19.2. Không dùng scopes làm kiểm tra quyền

```json
{
  "scopes": {
    "/admin/": {
      "api": "/admin/api-client.mjs"
    }
  }
}
```

Đây chỉ là lựa chọn URL module dựa vào **referrer**, không phải bằng chứng người dùng là quản trị viên. Máy chủ phải kiểm tra xác thực và phân quyền với mọi API hay hành động quan trọng.

## 20. Tạo trang dùng import map nhưng không phụ thuộc JavaScript để đọc nội dung

Một trang học tập cần hiển thị:

- Tiêu đề và giải thích chính.
- Đường tới tài liệu đầy đủ.
- Một khối mẹo bổ sung mà JS có thể mở/đóng.
- Không có nút chết khi module không tải.

Thiết kế: HTML cơ bản chứa thông tin và liên kết **luôn có sẵn**; module chỉ bật tính năng xem mẹo nhanh.

### 20.1. Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành import map | WEB_HTML</title>
  <meta
    name="description"
    content="Ví dụ phân giải module bằng imports và scopes.">

  <style>
    body {
      max-width: 48rem;
      margin-inline: auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }

    :focus-visible {
      outline: 3px solid #0658b5;
      outline-offset: 3px;
    }

    /* Không ghi đè hành vi của thuộc tính hidden. */
    #quick-tip:not([hidden]) {
      border: 1px solid #777;
      padding: 0.75rem;
      margin-block: 1rem;
    }
  </style>

  <script type="importmap">
  {
    "imports": {
      "app/tips": "/modules/tips.mjs"
    }
  }
  </script>

  <script type="module">
    import { enhanceTip } from "app/tips";
    enhanceTip();
  </script>
</head>

<body>
  <main>
    <h1>Thứ tự khai báo import map</h1>

    <p>
      Import map phải được xử lý trước khi phân giải
      những tên module cần ánh xạ.
    </p>

    <p>
      <a href="/huong-dan/import-map">
        Đọc hướng dẫn import map đầy đủ
      </a>.
    </p>

    <section aria-labelledby="tips-title">
      <h2 id="tips-title">Mẹo thực hành</h2>

      <p>
        Luôn ghi rõ URL của module nhập và URL đích
        trước khi phân tích một quy tắc scopes.
      </p>

      <button
        id="toggle-tip"
        type="button"
        aria-controls="quick-tip"
        aria-expanded="false"
        hidden>
        Xem mẹo bổ sung
      </button>

      <div id="quick-tip" hidden>
        <p>
          Scope dùng URL module đang import, không
          dựa trực tiếp vào địa chỉ trang đang xem.
        </p>
      </div>
    </section>
  </main>
</body>
</html>
```

### 20.2. Tệp `/modules/tips.mjs`

```js
export function enhanceTip() {
  const button = document.querySelector("#toggle-tip");
  const tip = document.querySelector("#quick-tip");

  if (!button || !tip) return;

  button.addEventListener("click", () => {
    const willOpen = tip.hidden;

    tip.hidden = !willOpen;
    button.setAttribute("aria-expanded", String(willOpen));
    button.textContent =
      willOpen ? "Ẩn mẹo bổ sung" : "Xem mẹo bổ sung";
  });

  // Chỉ hiện nút khi module và handler đã sẵn sàng.
  button.hidden = false;
}
```

### 20.3. Khi mọi thứ hoạt động

- Import map quy định `"app/tips"` → `/modules/tips.mjs`.
- Module inline được xử lý và import dependency qua quy tắc đã có.
- `enhanceTip()` gắn handler.
- Nút được hiện sau khi handler đã gắn.
- Khi mở, `aria-expanded` và `hidden` cùng đổi.

### 20.4. Khi tệp module 404 hoặc JavaScript bị tắt

- Nút `#toggle-tip` vẫn có `hidden`.
- Giải thích chính và liên kết hướng dẫn luôn hiển thị.
- Người dùng không bị buộc phải bấm một nút không hoạt động để đọc nội dung cơ bản.
- Đoạn mẹo bổ sung bị ẩn nhưng không phải nguồn thông tin bắt buộc duy nhất.

**Lưu ý:** website thật phải cung cấp `/modules/tips.mjs` và trang `/huong-dan/import-map`. Các URL chỉ là đường minh họa; nếu không triển khai, chúng vẫn thất bại dù cấu trúc HTML đúng.

### 20.5. Vì sao không chỉ viết script để render toàn bộ bài học?

Nếu toàn bộ nội dung nằm trong một module có thể 404, HTML nền có thể trống. Với học phần HTML, nội dung chính nên xuất hiện từ markup khi có thể; JS chỉ bổ sung trải nghiệm.

Điều này giúp trang chịu lỗi mạng tốt hơn và giữ các heading, đoạn văn, liên kết có ý nghĩa trong DOM, ngay cả khi không có CSS/JS.

## 21. Ví dụ scopes với hai phiên bản của cùng module

Giả sử ứng dụng có hai tính năng:

- Trang báo cáo sử dụng một trình định dạng chuyên biệt.
- Trang hồ sơ sử dụng trình định dạng mặc định.

Import map:

```html
<script type="importmap">
{
  "imports": {
    "format": "/modules/shared/format.mjs"
  },
  "scopes": {
    "/modules/reports/": {
      "format": "/modules/reports/format.mjs"
    }
  }
}
</script>
```

Module `/modules/reports/main.mjs`:

```js
import { format } from "format";

console.log(format("Báo cáo"));
```

Module `/modules/profile/main.mjs`:

```js
import { format } from "format";

console.log(format("Hồ sơ"));
```

### 21.1. Phân giải từng module

- Reports main nằm trong scope `/modules/reports/` → dùng `/modules/reports/format.mjs`.
- Profile main nằm ngoài scope → dùng `/modules/shared/format.mjs`.

### 21.2. Một module dùng chung nhập từ referrer khác

Nếu `/modules/reports/main.mjs` import:

```js
import { prepare } from "../shared/prepare.mjs";
```

và `/modules/shared/prepare.mjs` lại import `"format"`, lần phân giải trong `prepare.mjs` dựa trên **URL của prepare**, nên không tự chọn formatter riêng của reports.

Mỗi nút trong đồ thị module có URL/referrer riêng. Không có cơ chế “thừa kế scope của module cha” theo đường gọi.

### 21.3. Khi nào scopes đáng dùng?

Scopes hữu ích khi nhiều nhóm module cần những phiên bản khác nhau của một dependency, nhất là trong quá trình chuyển đổi/phát hành dần. Nhưng chúng làm tăng độ khó kiểm tra:

- Một tên có thể có nhiều URL đích.
- Một module dùng chung có thể dùng mapping khác module gọi nó.
- Một thay đổi đường dẫn tệp có thể thay scope được áp dụng.

Đối với dự án nhỏ, **imports chung đơn giản** thường dễ bảo trì hơn.

## 22. DevTools: kiểm tra import map có thực sự được dùng không?

### 22.1. Elements: kiểm tra cấu trúc và thứ tự

Trong DevTools, xem:

- `<script type="importmap">` có trước module cần dùng?
- JSON có đúng kiểu object, có dấu nháy kép?
- Key `imports` và `scopes` có viết chính xác?
- Những path prefix có dấu `/` ở cả key và value?
- Có nhiều map định nghĩa cùng key/scope?
- Có `<base>` ảnh hưởng document base URL?

### 22.2. Console: đọc lỗi phân giải

Các lỗi cần tìm:

- Bare specifier không được resolve.
- Import map JSON bị parse lỗi.
- Mapping không hợp lệ hoặc bị bỏ qua.
- Module export thiếu tên.
- Lỗi CORS/CSP.
- Lỗi MIME do endpoint trả HTML thay JS.

Không xem mọi lỗi module là “lỗi import map”: đôi khi map đã chọn đúng URL, còn lỗi nằm ở phản hồi mạng hoặc mã module.

### 22.3. Network: URL module nào đã được yêu cầu?

Nếu code viết:

```js
import "ui/button.mjs";
```

và map:

```json
{
  "imports": {
    "ui/": "/modules/ui/"
  }
}
```

hãy tìm request tới `/modules/ui/button.mjs`.

Nếu Network hiện URL khác, kiểm tra:

1. URL của module referrer.
2. Scope cụ thể hơn có ghi đè `ui/` không.
3. Có exact key phù hợp hơn không.
4. Map nào được xử lý trước.
5. URL base của document.
6. Một request khác có phải đến từ modulepreload hay import khác không.

### 22.4. Sources: module nào đang import?

Mở file module trong Sources để xác định:

- Đường dẫn tuyệt đối của module.
- Các dòng `import` và `import()`.
- Phần dependency đang dùng.
- Đường liên hệ giữa các module.

Việc biết **tệp nào đang import** là bắt buộc khi phân tích `scopes`.

### 22.5. Kiểm tra bằng bảng dự đoán trước khi chạy

Ghi:

| Referrer URL | Specifier | Map/scope dự kiến | URL dự kiến | URL trong Network |
| --- | --- | --- | --- | --- |
| `/features/reports/main.mjs` | `"logger"` | reports scope | `/features/reports/logger.mjs` | Điền sau khi chạy |
| `/profile/main.mjs` | `"logger"` | `imports` | `/shared/logger.mjs` | Điền sau khi chạy |

Nếu khác, đây là thông tin để điều tra, không phải lý do đoán ngay rằng trình duyệt “bỏ qua scopes”.

## 23. Thử nghiệm support và môi trường thực

Import map được hỗ trợ rộng rãi trong nhiều trình duyệt hiện đại, nhưng **mức triển khai từng phần và phiên bản có thể khác nhau**, đặc biệt với những hành vi mới như xử lý nhiều map, bổ sung map sau module và tính năng phụ.

### 23.1. Kiểm tra hỗ trợ cú pháp

Một số môi trường cung cấp API kiểm tra:

```js
const hasImportMapSupport =
  typeof HTMLScriptElement !== "undefined" &&
  typeof HTMLScriptElement.supports === "function" &&
  HTMLScriptElement.supports("importmap");

console.log(hasImportMapSupport);
```

Đây là phép kiểm tra **khả năng nhận loại script**, chưa chứng minh:

- Map JSON đang khai báo đúng.
- Các URL đích tồn tại.
- Scopes được triển khai theo mẫu cụ thể bạn dùng.
- Nhiều map được merge theo hành vi kỳ vọng.
- Mọi module tải thành công.

### 23.2. Có hỗ trợ cú pháp không đồng nghĩa nguồn đã tải được

Để xác nhận hoàn chỉnh, cần chạy một trang thử đơn giản trên chính trình duyệt mục tiêu, quan sát URL thực tế trong Network và trạng thái ứng dụng.

### 23.3. Không nên tự động áp dụng polyfill không kiểm soát

Nếu sản phẩm phải hỗ trợ môi trường cũ, có thể cân nhắc dùng bundler, xây file module có URL rõ ràng hoặc một giải pháp tương thích được đánh giá. Việc thêm polyfill cho một tính năng module phức tạp có thể ảnh hưởng thứ tự, chính sách tải và bảo mật; không coi “có polyfill” là bằng chứng tất cả hành vi đều giống trình duyệt hỗ trợ gốc.

## 24. Bài kiểm thử theo điều kiện mạng và khả năng tiếp cận

| Tình huống | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| Import map hợp lệ | Dùng module entry có bare import | URL đích được giải quyết đúng |
| Map sai thứ tự | Đặt map sau module trong trang thử riêng | Nhận thấy lỗi/giới hạn, không dựa vào map đến muộn |
| Prefix thiếu `/` ở value | Thử trong môi trường sandbox | Lỗi quy tắc và thông báo rõ |
| Scope sâu hơn | Import từ URL ở scope lồng | Chọn mapping phù hợp |
| Scope không có key | Import từ URL ở scope phù hợp nhưng thiếu rule | Fallback về scope ít cụ thể hơn hoặc imports |
| Multiple import map trùng key | Khai báo hai rule cùng key/scope | Không kỳ vọng map sau ghi đè |
| Module 404 | Chặn file module hoặc đổi URL thử | HTML nền vẫn đọc được; có lỗi mạng rõ |
| Trả HTML thay JS | Giả lập endpoint fallback | DevTools phát hiện MIME type không đúng |
| Tắt JavaScript | Tắt JS rồi reload | Nội dung chính, liên kết và form gốc vẫn có ích |
| Tắt CSS | Chặn stylesheet | Nội dung theo DOM đọc được; focus và nút không mất |
| Chỉ bàn phím | Tab/Enter/Space tới các điều khiển | Không có nút nâng cao vô hiệu; focus nhìn thấy |
| Trình đọc màn hình | Duyệt heading, link, thông báo | Tên, vai trò, thứ tự nội dung rõ |
| Màn hình hẹp | Giảm viewport/zoom | Không che nội dung cốt lõi hoặc nút đóng |
| Máy chủ phản hồi lỗi | Gửi form thử | Có thông báo lỗi, không báo thành công giả |

### 24.1. Test với HTTP server, không chỉ mở tệp bằng `file://`

Module script thường bị ảnh hưởng bởi chính sách origin, CORS và MIME. Mở trực tiếp `index.html` bằng `file://` có thể gây lỗi khác với website phục vụ qua HTTP.

Nên dùng một **máy chủ phát triển cục bộ** đã cấu hình, ví dụ tại `http://localhost:...`, và kiểm tra các đường dẫn thực của demo.

### 24.2. Ghi lại phiên bản môi trường

Đối với dự án cần hỗ trợ nhiều thiết bị, ghi:

- Tên và phiên bản browser/engine.
- Hệ điều hành.
- Kiểu tải tài liệu HTTP/HTTPS.
- URL của trang, base URL và module.
- Kết quả Console/Network.
- Hành vi bàn phím/trợ năng cơ bản.

Không viết “đã được hỗ trợ trên mọi trình duyệt” chỉ vì một demo chạy trên một máy.

## 25. Những lỗi tư duy thường gặp

**“Trình duyệt tự tìm `node_modules` khi import bare specifier.”** Không. Cần map, bundler hoặc đường URL phù hợp; browser không tự làm package resolution như Node.js.

**“`import "pkg"` giống `import "./pkg"`.”** Không. Một bên là tên bare, một bên là relative URL-like.

**“Một import map tự tải mọi module đã liệt kê.”** Không. Map chỉ tham gia phân giải tên khi có import liên quan.

**“Dùng `src="pkg"` trên module script thì browser tra `imports.pkg`.”** Không. `src` được hiểu theo cơ chế URL của script element.

**“`imports` luôn có ưu tiên hơn `scopes`.”** Sai. Scope phù hợp và cụ thể được xét trước.

**“Scope dựa vào URL trang hoặc một phần tử DOM.”** Sai. Nó dựa vào URL của **module đang nhập**.

**“Scope sâu không có key là import thất bại ngay.”** Không nhất thiết; thuật toán có thể đi sang scope ít cụ thể hơn và `imports`.

**“Module con tự kế thừa scope của module cha.”** Sai. Từng import xét referrer của module chứa nó.

**“Key `ui/` luôn khớp tên `ui`.”** Sai. Dấu `/` là một phần quan trọng của prefix.

**“Key prefix có `/`, value không cần `/`.”** Sai. Value cho prefix phải phù hợp và kết thúc bằng `/`.

**“Thứ tự key trong object `imports` quyết định ưu tiên.”** Sai. Quy tắc cụ thể hơn quyết định khớp.

**“Scope có đường dẫn tương đối sẽ giải thích value tương đối theo thư mục scope.”** Sai. Value trong map dùng document base URL.

**“Map đặt dưới module chắc vẫn hoạt động vì module script thực thi muộn.”** Không nên dựa vào giả định ấy; phân giải dependency có thể đã diễn ra.

**“Thêm map thứ hai có cùng key sẽ ghi đè map đầu.”** Sai theo mô hình merge HTML hiện hành.

**“Nếu key không trùng thì map mới luôn được chấp nhận.”** Chưa chắc; một rule mới có thể ảnh hưởng specifier đã được phân giải.

**“Import map thay đổi module đã tải.”** Không. Nó không hot-swap đồ thị module đang chạy.

**“`scopes` là quyền truy cập theo vai trò người dùng.”** Không. Server vẫn phải kiểm tra quyền.

**“Module lỗi thì chắc import map sai.”** Không. Kiểm tra 404, MIME, CORS, CSP, export và mã thực thi.

**“JSON trong `type=importmap` là JavaScript object, có thể để comment/trailing comma.”** Không. Phải là JSON hợp lệ.

**“Import map trong document cũng tự áp dụng cho Worker và CSS `@import`.”** Không theo mô hình này.

**“Có import map thì không cần nội dung HTML trước khi JS tải.”** Sai. Nội dung và liên kết cốt lõi nên có sẵn khi có thể.

## 26. Bài tập thực hành

### Bài 1: Tạo map tối thiểu

Viết một tài liệu HTML ngắn có:

- `<!doctype html>`, `html lang="vi"`, `head`, `body`.
- Import map ánh xạ `"math"` đến `/modules/math.mjs`.
- Module inline nhập `{ add }` từ `"math"`.
- Một `h1` luôn hiển thị kể cả khi module lỗi.

Giải thích thứ tự hai thẻ `script`.

### Bài 2: Bare và relative

Cho module `/app/features/main.mjs` có:

```js
import "utils";
import "./utils.mjs";
```

Map:

```json
{
  "imports": {
    "utils": "/shared/utils.mjs"
  }
}
```

Hãy tính URL tương ứng của từng dòng, giả sử không có quy tắc remap URL-like khác.

### Bài 3: Prefix mapping

Cho:

```json
{
  "imports": {
    "ui/": "/components/"
  }
}
```

Hãy tính kết quả cho `"ui/button.mjs"`, `"ui/dialog.mjs"` và `"ui"`. Vì sao kết quả của tên cuối khác hai tên đầu?

### Bài 4: Key cụ thể nhất

Cho:

```json
{
  "imports": {
    "lib/": "/vendor/lib/",
    "lib/chart/": "/vendor/chart/",
    "lib/chart/axis.mjs": "/custom/axis.mjs"
  }
}
```

Tính URL cho `"lib/chart/axis.mjs"`, `"lib/chart/grid.mjs"` và `"lib/format.mjs"`. Nếu đảo vị trí ba key trong JSON, kết quả có đổi không?

### Bài 5: Phạm vi scope

Map:

```json
{
  "imports": {
    "logger": "/shared/logger.mjs"
  },
  "scopes": {
    "/reports/": {
      "logger": "/reports/logger.mjs"
    }
  }
}
```

Giải thích URL đích khi:

1. `/reports/main.mjs` nhập `"logger"`.
2. `/profile/main.mjs` nhập `"logger"`.
3. Trang HTML ở `/reports/index.html` tải `/profile/main.mjs`, và module profile nhập `"logger"`.

### Bài 6: Scope lồng nhau và fallback

Map:

```json
{
  "imports": {
    "a": "/global/a.mjs",
    "b": "/global/b.mjs"
  },
  "scopes": {
    "/features/": {
      "a": "/features/a.mjs"
    },
    "/features/reports/": {
      "b": "/features/reports/b.mjs"
    }
  }
}
```

Tính URL `"a"` và `"b"` từ `/features/reports/main.mjs`, giải thích thứ tự tìm.

### Bài 7: Value tương đối và base URL

Trang ở `https://learn.example.org/app/index.html` có:

```html
<script type="importmap">
{
  "imports": {
    "date": "./shared/date.mjs",
    "ui/": "/assets/ui/"
  }
}
</script>
```

Module `/app/features/main.mjs` nhập `"date"`, `"ui/button.mjs"` và `"./local.mjs"`. Hãy tính URL đầy đủ cho cả ba.

### Bài 8: Sai thứ tự

Phân tích:

```html
<script type="module">
  import "app";
</script>

<script type="importmap">
{
  "imports": {
    "app": "/modules/app.mjs"
  }
}
</script>
```

Vì sao không an toàn? Viết lại theo thứ tự khuyến nghị và giải thích vì sao “module thực thi muộn” không đảm bảo map đến muộn có tác dụng.

### Bài 9: Hai import map trùng key

Map 1:

```json
{
  "imports": {
    "core": "/core-v1.mjs"
  }
}
```

Map 2 sau đó:

```json
{
  "imports": {
    "core": "/core-v2.mjs",
    "charts": "/charts.mjs"
  }
}
```

Trình bày những rule nào được giữ/không được ghi đè theo mô hình merge hiện hành, giả sử chưa có resolution khiến `charts` bị ảnh hưởng.

### Bài 10: Quy tắc mới ảnh hưởng resolution cũ

Map cũ có `"ui/"` → `/ui-v1/`. Module đã phân giải `"ui/button.mjs"`. Map mới muốn thêm `"ui/button.mjs"` → `/ui-v2/button.mjs`.

Giải thích vì sao không thể coi key mới là ghi đè hợp lệ dù không trùng nguyên văn với key cũ.

### Bài 11: Xác định referrer

`/reports/main.mjs` import `/shared/worker.mjs`; trong `/shared/worker.mjs` có `import "logger"`.

Map có `imports.logger` chung và scope `"/reports/"` override logger.

Đoạn `import "logger"` trong worker.mjs dùng mapping nào, vì sao?

### Bài 12: JSON sai

Sửa:

```html
<script type="importmap">
{
  imports: {
    "app/": "/modules/app",
  }
}
</script>
```

Hãy chỉ ra tối thiểu ba lỗi về JSON/ánh xạ.

### Bài 13: Module 404 và MIME

Map ánh xạ `"app"` tới `/modules/app.mjs`. Network trả HTTP 200 nhưng `Content-Type: text/html` với nội dung là trang index.

Lỗi thuộc bước nào? Nêu tối thiểu ba điều cần kiểm tra/sửa.

### Bài 14: Import map không làm gì?

Một người viết:

```html
<script type="importmap">
{
  "imports": {
    "main": "/modules/main.mjs"
  }
}
</script>

<script type="module" src="main"></script>
```

Giải thích vì sao `src="main"` không tự tra map. Sửa ví dụ.

### Bài 15: Progressive enhancement

Một trang sinh toàn bộ hướng dẫn qua module `"app/help"`. Khi module 404, `main` trống và có nút “Mở hướng dẫn” không làm gì.

Hãy đề xuất ít nhất năm cải tiến về HTML, import map, nút điều khiển và fallback để trang vẫn dùng được khi JavaScript không chạy.

### Bài 16: Lập bảng kiểm thử

Thiết kế bảng có tối thiểu sáu ca:

- Map đúng thứ tự.
- Prefix có dấu `/`.
- Scope cụ thể.
- Một map trùng key.
- Module 404 hoặc sai MIME.
- JavaScript tắt hoặc mạng chậm.

Mỗi ca cần ghi **đầu vào**, **kết quả URL/trạng thái mong đợi**, và **công cụ kiểm tra**.

## 27. Đáp án tham khảo

### Đáp án bài 1

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Module có import map</title>

  <script type="importmap">
  {
    "imports": {
      "math": "/modules/math.mjs"
    }
  }
  </script>

  <script type="module">
    import { add } from "math";
    console.log(add(2, 3));
  </script>
</head>

<body>
  <main>
    <h1>Thực hành import map</h1>
    <p>Nội dung này luôn có trong HTML.</p>
  </main>
</body>
</html>
```

Map được khai báo trước module để tên `"math"` có quy tắc khi cần phân giải. Tệp `/modules/math.mjs` phải tồn tại và export `add` tương ứng; nếu không, script có thể lỗi nhưng phần HTML vẫn đọc được.

### Đáp án bài 2

Từ referrer `/app/features/main.mjs`:

1. `"utils"` → `/shared/utils.mjs` nhờ import map.
2. `"./utils.mjs"` → `/app/features/utils.mjs` theo URL tương đối của referrer.

Hai dòng trông giống tên nhưng cơ chế phân giải khác nhau.

### Đáp án bài 3

- `"ui/button.mjs"` → `/components/button.mjs`.
- `"ui/dialog.mjs"` → `/components/dialog.mjs`.
- `"ui"` không khớp key `"ui/"` và thường không phân giải được nếu không có ánh xạ khác.

Nếu cần tên `"ui"`, thêm exact key riêng.

### Đáp án bài 4

- `"lib/chart/axis.mjs"` → `/custom/axis.mjs`.
- `"lib/chart/grid.mjs"` → `/vendor/chart/grid.mjs`.
- `"lib/format.mjs"` → `/vendor/lib/format.mjs`.

Thứ tự thuộc tính trong cùng `imports` không thay đổi kết quả; các key khớp cụ thể hơn được ưu tiên.

### Đáp án bài 5

1. Referrer `/reports/main.mjs` phù hợp scope reports → `/reports/logger.mjs`.
2. Referrer `/profile/main.mjs` không thuộc reports → `/shared/logger.mjs`.
3. Dù **trang HTML** có URL ở `/reports/`, importer vẫn là `/profile/main.mjs` → `/shared/logger.mjs`.

Scope dựa vào **URL module đang import**, không phải URL thanh địa chỉ.

### Đáp án bài 6

Từ `/features/reports/main.mjs`:

- `"a"`: reports scope không có, features scope có → `/features/a.mjs`.
- `"b"`: reports scope có → `/features/reports/b.mjs`.

Không cần dùng `imports` chung khi scope phù hợp đã giải quyết được specifier.

### Đáp án bài 7

Giả sử không có `<base>` khác:

- `"date"` → `https://learn.example.org/app/shared/date.mjs`.
- `"ui/button.mjs"` → `https://learn.example.org/assets/ui/button.mjs`.
- `"./local.mjs"` từ `/app/features/main.mjs` → `https://learn.example.org/app/features/local.mjs`.

URL trong map dùng document base URL; relative import bình thường dùng module referrer.

### Đáp án bài 8

Map đặt dưới module có thể đến sau khi `"app"` đã cần phân giải. Chỉ vì module thực thi sau parsing không bảo đảm dependency chưa được phân giải.

Đúng:

```html
<script type="importmap">
{
  "imports": {
    "app": "/modules/app.mjs"
  }
}
</script>

<script type="module">
  import "app";
</script>
```

### Đáp án bài 9

Map 1 giữ rule `core → /core-v1.mjs`. Rule `core → /core-v2.mjs` từ map 2 xung đột cùng key/scope và **không ghi đè**.

Rule mới `charts → /charts.mjs` có thể được merge nếu chưa bị những ràng buộc khác như resolved module set loại bỏ và môi trường hỗ trợ xử lý nhiều map theo chuẩn hiện hành.

### Đáp án bài 10

Mặc dù key `"ui/button.mjs"` khác `"ui/"`, tên `"ui/button.mjs"` **đã có kết quả phân giải** theo tiền tố cũ. Rule mới làm thay đổi kết quả ấy nên có thể bị loại khi merge. Không nên dùng map mới như cơ chế thay nóng phiên bản.

### Đáp án bài 11

`/shared/worker.mjs` là **module JavaScript thông thường theo tên bài**, không phải Web Worker API. Nó chứa câu lệnh import `"logger"`, nên referrer là `/shared/worker.mjs`.

Đường này không thuộc scope `/reports/`, vì thế dùng `imports.logger` chung. Nó không kế thừa mapping reports chỉ vì được `/reports/main.mjs` nhập.

### Đáp án bài 12

Lỗi:

1. `imports` thiếu dấu nháy kép, JSON không hợp lệ.
2. Có dấu phẩy dư sau entry.
3. Key `"app/"` dùng prefix nhưng value `"/modules/app"` không kết thúc bằng `/`.

Sửa:

```html
<script type="importmap">
{
  "imports": {
    "app/": "/modules/app/"
  }
}
</script>
```

### Đáp án bài 13

Map có thể đã phân giải đúng URL. Lỗi nằm ở **HTTP response cho module**: trình duyệt cần nội dung JavaScript module với MIME phù hợp, nhưng máy chủ trả HTML.

Cần:

- Kiểm tra server route có trả đúng tệp `app.mjs`.
- Đảm bảo `Content-Type` là loại JavaScript phù hợp.
- Kiểm tra CDN/proxy/SPA fallback không trả `index.html` cho đường module.
- Xem Console/Network để phân biệt lỗi MIME, CORS hoặc script.
- Đảm bảo module export đúng tên được import.

### Đáp án bài 14

`src` của thẻ script không dùng import map để chuyển bare specifier. Sửa:

```html
<script type="importmap">
{
  "imports": {
    "main": "/modules/main.mjs"
  }
}
</script>

<script type="module">
  import "main";
</script>
```

Hoặc bỏ map nếu chỉ cần một entry script:

```html
<script type="module" src="/modules/main.mjs"></script>
```

### Đáp án bài 15

Các cải tiến:

1. Render `h1` và phần hướng dẫn chính ngay trong HTML.
2. Có `a href` tới trang hướng dẫn đầy đủ đã triển khai.
3. Đặt import map trước module sử dụng tên `"app/help"`.
4. Không hiển thị nút phụ thuộc JS trước khi handler được gắn.
5. Dùng `details` cho giải thích phụ có thể mở/đóng bằng HTML gốc khi phù hợp.
6. Nếu module lỗi, giữ nội dung nền tảng và không báo tác vụ thành công giả.
7. Kiểm tra 404, MIME, CORS và log Console.
8. Thử với bàn phím, trình đọc màn hình và CSS bị chặn.
9. Nếu có form, dùng `action`/`method` thật và kiểm tra ở server.

### Đáp án bài 16

| Ca | Đầu vào | Kỳ vọng | Kiểm tra |
| --- | --- | --- | --- |
| Map trước module | `"app"` có rule hợp lệ | Module được phân giải tới URL trong map | Elements, Network |
| Prefix hợp lệ | `"ui/"` → `/ui/`, import `"ui/a.mjs"` | URL `/ui/a.mjs` | Network |
| Scope cụ thể | Referrer trong `/reports/` nhập `"log"` | Mapping trong reports scope | Sources, Network |
| Map trùng key | Hai rule cùng scope/key khác URL | Rule cũ tiếp tục có hiệu lực | Console, Network |
| Module 404/MIME sai | URL tồn tại sai response | Import lỗi; HTML chính không biến mất | Network, Console |
| JS tắt/mạng chậm | Chặn module, tắt JS | Nội dung/đường đi gốc còn đọc và sử dụng | DevTools, bàn phím |
| Prefix sai | Key có `/`, value không có `/` | Không được phân giải như prefix hợp lệ | Console |
| Scope thiếu key | Scope sâu không có rule, scope cha có | Fallback về scope cha | Sources, Network |

## 28. Checklist trước khi xuất bản

1. **Cấu trúc:** tài liệu có `<!doctype html>`, `html lang`, `head`, `body` và metadata cần thiết?
2. **Loại script:** import map dùng `type="importmap"`, module dùng `type="module"`?
3. **JSON:** nội dung import map là JSON hợp lệ, không có comment/dấu phẩy thừa?
4. **Thứ tự:** import map đã được xử lý trước mọi module/preload/dynamic import cần dùng quy tắc?
5. **Bare names:** mọi tên bare được dùng có mapping hoặc cơ chế phân giải phù hợp?
6. **Exact:** key không kết thúc `/` có được dùng đúng cho tên khớp toàn bộ?
7. **Prefix:** key và value cho prefix mapping cùng kết thúc bằng `/`?
8. **Ưu tiên:** có xác định key khớp cụ thể nhất, không dựa vào thứ tự dòng JSON?
9. **Scopes:** đã xác định URL của **module referrer**, không nhầm với URL trang?
10. **Scope fallback:** đã thử scope cụ thể nhất, scope cha, rồi `imports` chung?
11. **Document base:** có kiểm tra ảnh hưởng của URL trang và `<base href>`?
12. **Relative import:** có phân biệt URL relative trong module với value relative trong import map?
13. **URL-like remap:** nếu dùng, có hiểu bước chuẩn hóa URL?
14. **Nhiều map:** có tránh tin rằng map mới ghi đè cùng key/scope đã có?
15. **Đã phân giải:** có tránh thêm rule mới làm thay đổi module đã resolved?
16. **Entry script:** có dùng URL thật trong `src` thay vì tưởng nó tra import map?
17. **Worker/worklet:** có tránh giả định import map document áp dụng ở môi trường khác?
18. **CSS:** không nhầm JavaScript import map với CSS `@import`?
19. **Module tồn tại:** URL đích có tệp JS đúng, không phải trang fallback 404?
20. **HTTP:** MIME, CORS, redirect và response body có đúng?
21. **Bảo mật:** CSP và nguồn dependency có được kiểm soát?
22. **Integrity:** nếu có, digest và URL tương ứng có đúng; không dùng placeholder?
23. **DevTools:** đã đối chiếu Elements, Sources, Network và Console?
24. **Kiểm thử:** đã thử referrer ở nhiều scope và URL được chọn?
25. **No JS:** nội dung và đường thao tác thiết yếu vẫn có trong HTML?
26. **Nút nâng cao:** chỉ xuất hiện khi hành vi đã sẵn sàng, không có nút chết?
27. **Accessibility:** có heading, link, tên nút, focus và thông báo lỗi phù hợp?
28. **Tài nguyên lỗi:** khi module tải thất bại, trang có giữ được thông tin cốt lõi?
29. **Máy chủ:** form/endpoint quan trọng vẫn được xác thực và kiểm tra quyền?
30. **Tương thích:** đã kiểm thử các tính năng import map sử dụng trên trình duyệt mục tiêu?
31. **Phát hành:** có kế hoạch kiểm soát phiên bản URL/module thay vì ghi đè map muộn?
32. **Tài liệu:** có sơ đồ rõ ràng cho URL referrer, specifier và URL đích của những ca phức tạp?

## 29. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Module specifier resolution, import maps và merging:** https://html.spec.whatwg.org/multipage/webappapis.html#module-specifier-resolution
- **WHATWG HTML Living Standard — Import maps:** https://html.spec.whatwg.org/multipage/webappapis.html#import-maps
- **MDN — `<script type="importmap">`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script/type/importmap
- **MDN — Using modules on the web:** https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules/Modules_on_the_web
- **MDN — JavaScript `import`:** https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/import
- **MDN — Dynamic `import()`:** https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/import
- **MDN — HTMLScriptElement.supports():** https://developer.mozilla.org/en-US/docs/Web/API/HTMLScriptElement/supports_static
- **MDN — `modulepreload`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/modulepreload

Những tài liệu này giúp đối chiếu thuật toán phân giải, biểu diễn JSON và sự khác nhau giữa môi trường trình duyệt. **Đặc tả HTML là tài liệu sống**: một số bài viết cũ vẫn mô tả giới hạn chỉ dùng một import map. Khi thiết kế ứng dụng thực tế, cần đối chiếu quy tắc hiện hành và kiểm thử môi trường mục tiêu, đặc biệt với nhiều map, merge sau resolution và các tính năng bổ sung.

**Ghi nhớ:** Import map giúp JavaScript module trên web chuyển từ **specifier** sang **URL** bằng các quy tắc của `imports` và `scopes`. Khi phân giải, trình duyệt xét URL của **module đang import**, thử scope cụ thể nhất trước, rồi scope ít cụ thể hơn và ánh xạ chung; trong mỗi bản đồ specifier, quy tắc khớp cụ thể hơn có ưu tiên. Một import map mới không được tùy tiện ghi đè quy tắc cũ hoặc thay đổi những lần phân giải đã diễn ra. Vì vậy, hãy đặt map cần thiết trước module, giữ các URL và key rõ ràng, kiểm tra kết quả bằng DevTools, và duy trì nội dung/đường thao tác HTML cơ bản để trang vẫn hữu ích ngay cả khi CSS, JavaScript hoặc mạng gặp lỗi.
