# `defer`, thứ tự thực thi và mốc tài liệu được phân tích xong

Một trang HTML có nút “Lọc bài học”, biểu mẫu tìm kiếm và các liên kết tới tài liệu. Lập trình viên đặt JavaScript trong phần `head` để gắn sự kiện cho nút, nhưng đôi khi gặp lỗi:

```text
Cannot read properties of null (reading 'addEventListener')
```

Nguyên nhân có thể không nằm ở selector. Khi JavaScript chạy, **HTML parser chưa tạo phần tử mục tiêu trong DOM**. Một cách giải quyết là dùng `defer` cho tệp JavaScript cổ điển (*classic script*) bên ngoài:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Học HTML</title>

  <script defer src="/assets/js/app.js"></script>
</head>
<body>
  <main>
    <h1>Danh sách bài học</h1>
    <button id="loc-bai" type="button">Lọc bài học</button>
  </main>
</body>
</html>
```

```js
// /assets/js/app.js
const button = document.querySelector("#loc-bai");

button.addEventListener("click", () => {
  console.log("Người dùng chọn lọc bài học");
});
```

Với **classic script có `src` được parser phát hiện trong tài liệu**, `defer` cho phép trình duyệt **tải tệp trong khi tiếp tục phân tích HTML**; script được thực thi **sau khi tài liệu hoàn tất giai đoạn phân tích**, và **trước khi sự kiện `DOMContentLoaded` được phát**. Nếu có nhiều classic scripts `defer`, chúng thực thi **theo thứ tự xuất hiện trong tài liệu**, không phải theo thứ tự tải xong.

Đây là trọng tâm của bài. Cần hiểu chính xác ba điều thường bị đánh đồng:

1. **Phân tích xong HTML**: parser đã đi hết tài liệu và xây dựng cấu trúc DOM ban đầu.
2. **Thực thi xong deferred scripts**: các script phù hợp với cơ chế defer đã tải và chạy theo quy tắc liên quan.
3. **Tải xong toàn bộ trang**: một mốc khác, liên quan tới `load` và các tài nguyên thuộc tập mà sự kiện ấy phải chờ.

**`defer` không có nghĩa “đợi tất cả ảnh, CSS, font, iframe và API hoàn tất”.** Nó cũng không bảo đảm server hoạt động, script không lỗi hay người dùng sẽ thấy giao diện ngay lập tức.

Bài thuộc chương **CSS và JavaScript trong HTML** của mô-đun **WEB_HTML**. Mục tiêu không chỉ là chọn thuộc tính `script`, mà còn hiểu cách trình duyệt phân tích, tạo DOM, tải tài nguyên và giữ trang có ngữ nghĩa, dễ tiếp cận khi tải chậm hoặc gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **parser-blocking script**, **deferred script**, **async script** và **module script**.
2. Viết `<script defer src="..."></script>` đúng và biết `defer` **không có tác dụng với classic script inline**.
3. Dự đoán thứ tự thực thi của **nhiều classic external scripts có `defer`**, kể cả khi tệp tải với tốc độ khác nhau.
4. Phân biệt `defer` với `async`, script thường và `type="module"`.
5. Giải thích mối quan hệ giữa `DOMContentLoaded`, `document.readyState` và `window.load`.
6. Hiểu tại sao stylesheet có thể **gián tiếp trì hoãn `DOMContentLoaded`** thông qua các script đang chờ CSS.
7. Biết xử lý trường hợp script chạy **sau khi `DOMContentLoaded` đã xảy ra**.
8. Không áp dụng máy móc `defer` cho **dynamically inserted script** hoặc giả định script tải động tự tham gia thứ tự parser.
9. Hiểu khác biệt giữa **DOM đã có**, **tài nguyên đã tải**, **giao diện đã được vẽ** và **dữ liệu API đã sẵn sàng**.
10. Xây dựng trang HTML mà nội dung, liên kết, biểu mẫu và nhãn vẫn sử dụng được khi JavaScript không tải.
11. Kiểm tra trình tự bằng DevTools, Network throttling, Event Listener và các log có mốc thời gian.
12. Sửa một trang gặp lỗi về thứ tự chạy và tự giải bài thực hành có đáp án.

## 2. HTML parser dựng DOM theo dòng dữ liệu

Khi nhận tài liệu HTML, trình duyệt giải mã đầu vào, phân tích các token và xây dựng **DOM**. Việc phân tích có thể tiến hành dần trong lúc tài liệu còn đang tải.

Ví dụ:

```html
<body>
  <h1>Học HTML</h1>

  <script>
    console.log(document.querySelector("#bai-hoc"));
  </script>

  <section id="bai-hoc">
    <h2>Bài học mới</h2>
  </section>
</body>
```

Khi script inline được parser gặp và thực thi, phần tử `section#bai-hoc` ở **phía sau** có thể **chưa được tạo**, nên kết quả thường là `null`.

Một trình tự ý niệm:

```text
Parser đọc <h1>            → tạo heading trong DOM
Parser gặp <script>        → tạm dừng để chạy script
Script tìm #bai-hoc        → chưa có: null
Script kết thúc            → parser tiếp tục
Parser đọc <section>       → tạo #bai-hoc trong DOM
Parser tới hết tài liệu    → DOM ban đầu hoàn thành
```

Đây là **vấn đề thời điểm thực thi**, không phải bằng chứng rằng `querySelector` bị lỗi.

### Parser-blocking không đồng nghĩa trang “đơ mãi mãi”

Một script đồng bộ được parser gặp có thể chặn việc đọc tiếp HTML cho tới khi tải/chạy xong. Nếu tệp lớn hoặc phản hồi chậm, người dùng có thể phải chờ thêm để thấy phần nội dung phía sau. Tuy nhiên, trình duyệt vẫn có thể đã tạo một phần DOM và thực hiện những công việc khác; cách sắp lịch render còn phụ thuộc nhiều điều kiện.

## 3. Bốn kiểu nạp script cơ bản

| Cách viết trong tài liệu HTML | Thời điểm tải/thực thi khái quát | Trật tự |
| --- | --- | --- |
| `<script src="a.js"></script>` | Classic external script; thông thường chặn parser tại vị trí gặp thẻ trong lúc tải/chạy. | Theo vị trí parser gặp khi không có cơ chế khác. |
| `<script defer src="a.js"></script>` | Classic external script; tải song song với parsing, **chạy sau khi parse xong**. | Giữ thứ tự xuất hiện **giữa các classic deferred scripts**. |
| `<script async src="a.js"></script>` | Classic external script; tải song song, chạy khi sẵn sàng, **có thể trước khi parse xong**. | **Không bảo đảm thứ tự** giữa các async scripts. |
| `<script type="module" src="a.js"></script>` | Module; tải module graph, **defer mặc định** nếu không có `async`. | Phụ thuộc quy tắc module graph; không suy ra thứ tự chỉ từ tốc độ tải file. |
| `<script type="module" async src="a.js"></script>` | Async module; tải graph và chạy khi sẵn sàng theo cơ chế async. | Không dùng giả định classic defer. |

Bảng chủ yếu nói về **script được khai báo trong nguồn tài liệu và được HTML parser phát hiện**. Script được tạo bằng JavaScript và chèn vào DOM có các quy tắc riêng, xem phần sau.

### Sơ đồ thời gian đơn giản

```text
Classic không async/defer:
HTML parser  ───────┐             ┌─────────────
                    └─ chờ JS ────┘
JS           tải + thực thi

Classic defer:
HTML parser  ────────────────────────── xong
JS tải       ────────── xong
JS thực thi                               ├── chạy ──┐
DOMContentLoaded                                    └─ sau đó

Classic async:
HTML parser  ──────────┐       ┌────────────────
                       └─ JS ──┘
JS tải       ─────── xong
JS thực thi              └───── chạy ngay khi sẵn sàng
```

Sơ đồ **không theo tỷ lệ thời gian**. Script có thể tải nhanh từ cache, có thể bị chính sách bảo mật chặn, hoặc có thể đợi stylesheet. “Song song” ở đây mô tả **khả năng tải trong khi tiếp tục parse**, không cam kết nhiều luồng CPU độc lập cho mọi bước.

## 4. `defer` là boolean attribute, không phải lời gọi hàm

Cú pháp đúng:

```html
<script src="/assets/js/main.js" defer></script>
```

Hai cách đặt thứ tự thuộc tính tương đương về ý nghĩa:

```html
<script defer src="/assets/js/main.js"></script>
```

`defer` là **thuộc tính boolean**. Sự có mặt của nó kích hoạt trạng thái tương ứng khi script đáp ứng điều kiện.

Một lỗi thường gặp:

```html
<!-- Sai cách nghĩ: "false" không tắt boolean attribute -->
<script src="/assets/js/main.js" defer="false"></script>
```

Trong HTML, `defer="false"` vẫn là **thuộc tính hiện diện**, nên không thể dùng để diễn đạt “không defer”. Muốn script không defer, **bỏ thuộc tính**:

```html
<script src="/assets/js/main.js"></script>
```

### Điều kiện quan trọng: classic script phải có `src`

```html
<!-- defer bị bỏ qua vì đây là classic script inline -->
<script defer>
  console.log("Tôi không phải external deferred script");
</script>
```

Trong trường hợp trên, `defer` **không có tác dụng**, và script inline classic sẽ chạy khi parser gặp nó (theo điều kiện thực thi liên quan). Nếu đặt trong `head` và truy vấn element ở `body`, vẫn có thể nhận `null`.

### Không dùng thẻ tự đóng cho `script` trong `text/html`

```html
<!-- Sai: script không phải void element HTML -->
<script defer src="/assets/js/main.js"/>
```

Trong HTML parser, dấu `/>` **không tự đóng `script`** và có thể khiến các phần tiếp theo bị xử lý sai như nội dung của script. Cần viết:

```html
<script defer src="/assets/js/main.js"></script>
```

## 5. `defer` thay đổi những gì và không thay đổi những gì?

Một classic external script gắn `defer`:

- Có thể bắt đầu được tải khi browser phát hiện `src`.
- **Không chặn HTML parser** chỉ vì nó đang tải hoặc sắp chạy như script đồng bộ thông thường.
- **Chạy sau khi HTML document hoàn tất phân tích**, thay vì chạy giữa chừng tại vị trí thẻ.
- **Được xét trước sự kiện `DOMContentLoaded`**; sự kiện này chờ các deferred scripts liên quan.
- Giữ **thứ tự trong hàng classic deferred scripts** theo vị trí trong tài liệu.

Nhưng `defer` **không**:

- Ép tệp JavaScript được tải thành công.
- Bảo đảm một CSS đã đủ để trang render đẹp trong mọi hoàn cảnh.
- Chờ mọi ảnh, font, iframe hoặc request `fetch()` của ứng dụng.
- Tự sửa lỗi JavaScript hoặc lỗi selector.
- Tự làm một nút có `onclick` hoạt động nếu file script không tải.
- Đồng nghĩa với `async` hoặc `type="module"`.
- Tạo khả năng bảo mật/kiểm tra đầu vào cho server.
- Bắt buộc dùng trên mọi `script` trong mọi trường hợp.

**Tư duy đúng:** `defer` là công cụ **điều phối việc parse và thực thi** cho một loại script cụ thể, không phải “lệnh đợi toàn bộ trang”.

## 6. Tại sao `defer` thường phù hợp với script thao tác DOM?

Ví dụ HTML:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ DOM</title>
  <script defer src="/js/toggle.js"></script>
</head>
<body>
  <main>
    <h1>Ví dụ đọc DOM</h1>

    <details id="huong-dan">
      <summary>Xem hướng dẫn</summary>
      <p>HTML vẫn mở và đóng được mà không cần JavaScript.</p>
    </details>
  </main>
</body>
</html>
```

```js
// /js/toggle.js
const details = document.querySelector("#huong-dan");

if (details) {
  console.log("Đã có DOM element:", details.tagName);
}
```

Khi script defer chạy, việc parse tài liệu ban đầu đã xong, nên phần tử có `id` ở cuối body đã được tạo **nếu nó thực sự tồn tại trong markup hợp lệ**.

Nhưng script vẫn nên kiểm tra `null` nếu được tái sử dụng trên nhiều trang hoặc component có thể không xuất hiện. `defer` không đảm bảo mọi selector đều khớp.

### Không cần JavaScript cho những tương tác HTML đã hỗ trợ sẵn

Ví dụ `details` có thể mở/đóng theo hành vi gốc. Thay vì viết JS chỉ để hiển thị một đoạn trợ giúp, hãy dùng:

```html
<details>
  <summary>Điều gì xảy ra khi dùng defer?</summary>
  <p>Script được chạy sau giai đoạn phân tích HTML.</p>
</details>
```

Giải pháp này còn sử dụng được khi JavaScript tải lỗi.

## 7. Nhiều classic `defer`: thứ tự theo tài liệu, không theo mạng

Xem:

```html
<head>
  <script defer src="/js/library.js"></script>
  <script defer src="/js/application.js"></script>
</head>
```

Giả sử `application.js` tải xong trước `library.js`:

```text
Thời điểm tải:
  application.js  xong trước
  library.js      xong sau

Thứ tự thực thi classic defer:
  library.js      chạy trước
  application.js  chạy sau
  DOMContentLoaded sau các script defer liên quan
```

Điều này hữu ích khi một script truyền thống phụ thuộc API mà script trước khai báo.

```js
// /js/library.js
window.lessonUtils = {
  normalizeKeyword(value) {
    return value.trim();
  }
};
```

```js
// /js/application.js
const value = window.lessonUtils.normalizeKeyword("  HTML  ");
console.log(value); // "HTML"
```

**Giới hạn:** sự bảo đảm này là của các **classic parser-inserted scripts có `defer`** trong trường hợp tương ứng. Đừng khái quát thành “mọi script có chữ defer, bất kể tạo động hay module, đều chạy trước/sau theo đúng một hàng”.

### Khi script đầu lỗi

Nếu `library.js` trả 404 hoặc có lỗi cú pháp, `application.js` có thể không tìm thấy `window.lessonUtils`. Thứ tự được bảo đảm **không phải bảo đảm thành công**.

Ứng dụng cần kiểm soát phụ thuộc, log lỗi phù hợp và giữ nội dung cốt lõi không phụ thuộc vào việc script này thành công.

## 8. `async` khác `defer` thế nào?

`async` cho external classic script được tải trong khi parser tiếp tục; script có thể **thực thi ngay khi đã sẵn sàng**, thậm chí **trước khi DOM được xây đủ**.

```html
<script async src="/js/analytics.js"></script>
```

Phù hợp hơn với mã tương đối **độc lập** như đo lường không cần điều khiển trực tiếp phần tử chưa được parse. Tuy vậy, còn phải xét quyền riêng tư, consent và chính sách bảo mật khi dùng script bên thứ ba.

Một trường hợp rủi ro:

```html
<head>
  <script async src="/js/setup-search.js"></script>
</head>
<body>
  <input id="q" type="search">
</body>
```

Nếu `setup-search.js` tải nhanh và chạy trước khi parser đọc `input#q`:

```js
// /js/setup-search.js
const search = document.querySelector("#q");
console.log(search); // Có thể null.
```

Không nên dựa vào cache hoặc mạng chậm để cố “làm cho nó chạy đúng”. Cùng mã có thể hoạt động trên máy người phát triển rồi lỗi trên thiết bị khác.

### Hai `async` không bảo đảm thứ tự

```html
<script async src="/js/config.js"></script>
<script async src="/js/feature.js"></script>
```

`feature.js` có thể chạy trước `config.js` nếu nó sẵn sàng trước. Nếu feature phụ thuộc config, đây là thiết kế thiếu an toàn.

### `async` và `defer` cùng có mặt

```html
<script async defer src="/js/widget.js"></script>
```

Với external classic script trong HTML, khi **cả hai thuộc tính cùng có**, nhánh **`async` được ưu tiên**. Không có bảo đảm thứ tự classic `defer` như khi chỉ dùng `defer`.

Cách tốt nhất là **chọn một cơ chế đúng ý định** thay vì đặt cả hai để “chắc chắn nhanh”.

## 9. Bảng quyết định chọn kiểu script

| Tình huống | Cách phù hợp thường gặp | Lý do |
| --- | --- | --- |
| Script truyền thống cần toàn bộ DOM và phụ thuộc file khác theo thứ tự | `defer` cho các external classic scripts | Chạy sau parse, theo thứ tự markup |
| Script độc lập, không phụ thuộc thứ tự và biết cách xử lý DOM readiness | `async` | Có thể chạy ngay khi sẵn sàng |
| Ứng dụng JavaScript hiện đại có `import`/`export` | `type="module"` | Module có graph phụ thuộc và mặc định defer |
| Script ngắn inline cần chạy tại đúng vị trí trong lúc parse | Classic inline khi có lý do rõ | `defer` không có tác dụng với inline |
| Script kiểm soát UI có thể đặt trước `</body>` | Classic script cuối body hoặc defer trong head | DOM phía trước đã có; chọn theo kiến trúc |
| Chỉ cần mở/đóng đoạn hướng dẫn | `details`/`summary` | Không cần script |
| Điều hướng sang trang | `a href` | HTML native, không cần script |
| Gửi biểu mẫu GET/POST | `form` + `button type="submit"` | Tác vụ cơ bản vẫn dùng khi JS lỗi |

Không nên biến `async` thành mặc định cho **mọi** script chỉ để tăng tốc. Nhanh tải hơn nhưng sai thứ tự có thể gây lỗi khó tái hiện.

## 10. `type="module"` defer mặc định

Khi dùng JavaScript modules:

```html
<script type="module" src="/js/main.js"></script>
```

Đối với module được khai báo trong tài liệu, nếu không có `async`, việc thực thi có cơ chế **trì hoãn cho tới khi HTML document được phân tích xong** theo quy tắc module. **Không cần `defer`**:

```html
<!-- defer không tăng ý nghĩa cho module -->
<script type="module" defer src="/js/main.js"></script>
```

Module có hệ thống phụ thuộc riêng:

```js
// /js/main.js
import { formatLabel } from "./labels.js";

const title = document.querySelector("h1");

if (title) {
  console.log(formatLabel(title.textContent));
}
```

```js
// /js/labels.js
export function formatLabel(value) {
  return value.trim();
}
```

Tải module có thể kéo theo **module graph**, không chỉ một tệp. Đừng dựa vào thứ tự tải xong giữa các tệp module để xác định khi nào các import đã sẵn sàng: ngữ nghĩa module điều phối việc liên kết/phụ thuộc.

### Module không đồng nghĩa classic script

Các khác biệt đáng nhớ:

- Module chạy trong **strict mode**.
- Khai báo top-level trong module không tự trở thành thuộc tính `window` như nhiều mẫu classic script cũ.
- Module có cơ chế import/export rõ ràng.
- Việc tải module qua origin khác chịu quy tắc **CORS**.
- Thử module trực tiếp bằng `file://` có thể gặp hạn chế origin; nên dùng một server phát triển phù hợp.

### `async` trên module

```html
<script type="module" async src="/js/independent-widget.js"></script>
```

Khi thêm `async`, module được xử lý theo cơ chế async: module graph có thể được tải và đánh giá khi sẵn sàng, không còn nên dựa vào mốc “đã parse xong” như module thường.

**Không dùng `async` trên module chỉ vì nghĩ module có thể tải chậm.** Chỉ chọn nó khi module thật sự độc lập và giao diện chịu được việc thực thi trước khi DOM hoàn chỉnh.

## 11. `DOMContentLoaded` nghĩa chính xác là gì?

`DOMContentLoaded` là sự kiện trên `document` thường được phát khi:

1. HTML document đã được phân tích xong.
2. Những **deferred scripts** và **module scripts** thuộc cơ chế chờ trước mốc này đã tải/chạy theo thuật toán.
3. Trình duyệt tới bước phát sự kiện theo quy tắc của tài liệu.

```js
document.addEventListener("DOMContentLoaded", () => {
  console.log("Đã qua mốc DOMContentLoaded");
});
```

**Không đồng nhất `DOMContentLoaded` với:**

- **Tất cả ảnh đã tải xong**.
- **Tất cả iframe đã hoàn tất**.
- **Mọi script `async` đã chạy**.
- **Font đã sẵn sàng**.
- **CSS đã vẽ xong hình ảnh cuối cùng**.
- **Kết quả `fetch()` từ API đã nhận**.
- **Người dùng đã có thể tương tác mọi tính năng**.

Những điều trên cần các mốc hoặc tín hiệu khác nếu ứng dụng thật sự phụ thuộc vào chúng.

### Một so sánh ngắn

```text
HTML parser finished
         |
         v
Chạy các deferred/module scripts liên quan
(đợi các tài nguyên chặn script khi cần)
         |
         v
DOMContentLoaded
         |
         |  Không bắt buộc mọi image/iframe/async đã xong
         v
Các tài nguyên còn lại tiếp tục tải
         |
         v
load (theo quy tắc tải của tài liệu)
```

Sơ đồ thể hiện thứ tự các bước chính, **không phải biểu đồ tuyệt đối cho mọi tập tài nguyên**. Một async script có thể chạy **trước hoặc sau `DOMContentLoaded`**, tùy khi sẵn sàng; nó không phải một nút cố định duy nhất ở cuối sơ đồ.

## 12. Mốc “parser xong” còn khác mốc `DOMContentLoaded`

HTML Standard có thời điểm tài liệu **hoàn tất parsing**. Sau thời điểm ấy, việc thực thi **deferred classic scripts** và xử lý **module scripts** liên quan có thể vẫn chưa xong; `DOMContentLoaded` sẽ được phát sau những bước đó theo quy tắc.

Vì vậy, ở một khoảnh khắc nào đó:

- Cấu trúc DOM ban đầu **đã tồn tại**.
- `document.readyState` đã thành `"interactive"`.
- Một deferred script phía sau **vẫn đang chờ tệp/CSS hoặc chưa chạy**.
- `DOMContentLoaded` **chưa được phát**.

Nói cách khác, “DOM đã có” và “mọi mã khởi tạo dựa trên defer đã hoàn thành” là **hai nhận định khác nhau**.

### Ví dụ phụ thuộc chưa sẵn sàng dù DOM đã có

```js
// Một async script có thể chạy khi readyState là "interactive".
console.log(document.readyState); // Có thể "interactive".

// Nhưng một deferred script khác cần thiết cho ứng dụng
// có thể chưa tạo window.lessonApp:
console.log(window.lessonApp); // Có thể undefined.
```

Đừng sử dụng chỉ `readyState === "interactive"` để suy ra **mọi thư viện ứng dụng đã khởi tạo**.

## 13. `document.readyState`: `loading`, `interactive` và `complete`

Ba trạng thái quan trọng:

| Giá trị | Cách hiểu thực hành |
| --- | --- |
| `"loading"` | Tài liệu vẫn đang được HTML parser phân tích. |
| `"interactive"` | HTML parser đã hoàn tất phần phân tích; deferred/module scripts có thể đang chạy/chờ, `DOMContentLoaded` chưa chắc đã xảy ra. |
| `"complete"` | Tài liệu đã đạt trạng thái tải hoàn tất theo quy tắc của trình duyệt, gần mốc `load`. |

Đọc trạng thái:

```js
console.log(document.readyState);
```

Lắng nghe các thay đổi:

```js
document.addEventListener("readystatechange", () => {
  console.log("readyState:", document.readyState);
});
```

### Đừng dùng `complete` nếu chỉ cần phần tử DOM

Một script thao tác với `#search` thường không cần đợi ảnh, iframe và các tài nguyên mà `load` liên quan. Việc đợi `complete` có thể làm chức năng khởi tạo chậm không cần thiết.

### `interactive` không chắc là “DCL đã phát”

Trong thực thi deferred scripts, `readyState` thường đã là `interactive` nhưng `DOMContentLoaded` vẫn chưa phát. Một listener `DOMContentLoaded` được đăng ký lúc này vẫn có thể nhận sự kiện.

## 14. Khi nào dùng listener `DOMContentLoaded`?

Một classic script inline ở `head` cần đợi DOM:

```html
<head>
  <script>
    document.addEventListener("DOMContentLoaded", () => {
      const button = document.querySelector("#loc-bai");
      if (button) {
        button.addEventListener("click", () => {
          console.log("Đã lọc");
        });
      }
    });
  </script>
</head>
```

Vì script inline này chạy trước khi HTML parser hoàn thành, đăng ký listener phù hợp và không cần `defer`.

Tuy nhiên, khi script đã được khai báo:

```html
<script defer src="/js/init.js"></script>
```

thì trong `init.js`, bạn **thường không cần** đăng ký thêm `DOMContentLoaded` chỉ để truy cập các phần tử DOM ban đầu:

```js
// init.js chạy sau khi parse hoàn tất.
const button = document.querySelector("#loc-bai");

if (button) {
  button.addEventListener("click", handleFilter);
}

function handleFilter() {
  console.log("Lọc bài học");
}
```

### Tránh thêm nhiều lớp đợi vô nghĩa

```js
// Không sai, nhưng thường thừa trong external classic defer.
document.addEventListener("DOMContentLoaded", () => {
  document.querySelector("#loc-bai")?.focus();
});
```

Ngoài việc thêm một bước, đoạn này còn **tự chuyển focus ngay khi trang tải**, có thể làm người dùng bàn phím và trình đọc màn hình bất ngờ. Đừng dùng hành vi focus tự động chỉ vì script chạy sau DOM.

**Chọn mốc theo nhu cầu thật**, không theo thói quen bọc mọi code trong một listener.

## 15. Khi listener có thể được đăng ký quá muộn

Nếu một script được nạp `async`, chèn động hoặc chạy sau một tác vụ bất đồng bộ, nó có thể thực thi **sau khi `DOMContentLoaded` đã phát**.

Mã không vững:

```js
// Nếu sự kiện đã xảy ra, callback không được gọi lần nữa.
document.addEventListener("DOMContentLoaded", initialize);
```

Mẫu vững hơn:

```js
function initialize() {
  const button = document.querySelector("#loc-bai");
  if (!button) return;

  button.addEventListener("click", () => {
    console.log("Đã kích hoạt");
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initialize, {
    once: true
  });
} else {
  initialize();
}
```

Ý tưởng:

- Khi `readyState === "loading"`, tài liệu chưa parse xong; đăng ký listener.
- Khi `readyState` đã là `interactive` hoặc `complete`, DOM ban đầu đã parse; gọi init ngay để không bỏ lỡ.
- JavaScript có tính **run-to-completion** cho đoạn đang chạy, nên không có `DOMContentLoaded` chen ngang giữa thao tác kiểm tra trạng thái và đăng ký listener trong cùng một lượt chạy đồng bộ.

### Cảnh báo về phụ thuộc giữa nhiều script

Mẫu trên chỉ bảo đảm **DOM đủ được parse cho bước tìm node**, không chứng minh thư viện khác đã khởi tạo. Nếu `initialize()` cần API từ một module khác, hãy điều phối phụ thuộc bằng import/export, promise hoặc tín hiệu rõ ràng thay vì suy từ `readyState`.

### Tránh khởi tạo trùng

Nếu một ứng dụng dùng nhiều nguồn gọi init (một listener và một route callback), nên thiết kế khởi tạo **idempotent** hoặc có dấu trạng thái. Gắn hai listener click không chủ ý có thể khiến submit/đổi UI chạy hai lần.

## 16. `window.load` khác `DOMContentLoaded`

Mốc `load` thường được sử dụng khi cần biết trang và tập tài nguyên phải chờ đã hoàn tất theo quy tắc tải. So với `DOMContentLoaded`, nó thường chờ thêm **ảnh, iframe và tài nguyên có liên quan khác**.

```js
window.addEventListener("load", () => {
  console.log("Mốc load của trang");
});
```

Một ví dụ cần ảnh:

```html
<img id="so-do"
     src="/assets/so-do.png"
     alt="Sơ đồ cấu trúc tài liệu HTML"
     width="640"
     height="360">
```

Nếu chỉ muốn gắn listener click cho nút, không cần đợi `window.load`. Nếu tác vụ cần **kích thước tự nhiên của ảnh sau khi tải**, nên xét riêng trạng thái ảnh hoặc sự kiện của ảnh:

```js
const image = document.querySelector("#so-do");

if (image) {
  function inspectImage() {
    if (image.naturalWidth > 0) {
      console.log("Chiều rộng ảnh:", image.naturalWidth);
    } else {
      console.log("Ảnh có thể chưa tải được.");
    }
  }

  if (image.complete) {
    inspectImage();
  } else {
    image.addEventListener("load", inspectImage, { once: true });
    image.addEventListener("error", () => {
      console.log("Không tải được ảnh.");
    }, { once: true });
  }
}
```

Lưu ý: `image.complete` có thể là `true` **kể cả khi ảnh tải lỗi**; vì thế cần xét thêm `naturalWidth`/trạng thái lỗi khi phù hợp.

### `load` cũng có thể bị bỏ lỡ

Một script tải động sau sự kiện `load` không thể đăng ký `window.load` rồi chờ nó phát lại. Chọn cách kiểm tra trạng thái/điều kiện theo đối tượng bạn thực sự quan tâm.

## 17. CSS ảnh hưởng thế nào tới `defer`?

Đây là điểm dễ bị giải thích sai:

> **`DOMContentLoaded` không trực tiếp chờ mọi stylesheet tải xong; nhưng deferred scripts có thể phải chờ stylesheet đang chặn script, nên CSS có thể gián tiếp làm `DOMContentLoaded` đến muộn.**

Ví dụ:

```html
<head>
  <link rel="stylesheet" href="/css/slow.css">
  <script defer src="/js/main.js"></script>
</head>
```

Ngay cả khi HTML parse xong và `main.js` tải xong, nếu stylesheet `slow.css` thuộc tập **chặn thực thi script** và vẫn chưa sẵn sàng, deferred script có thể phải chờ. Vì `DOMContentLoaded` được phát sau deferred script, nó cũng bị trì hoãn **gián tiếp**.

### Sơ đồ

```text
HTML parser        ─────────────────── kết thúc
JS main.js tải     ───── xong
CSS slow.css tải   ─────────────────────── xong
                                                |
Script chờ stylesheet ──────────────────────────┘
                                                 \
Deferred main.js thực thi                           \--- chạy
DOMContentLoaded                                        \--- sau đó
```

Không nên phát biểu quá rộng “DOMContentLoaded luôn chờ tất cả CSS”, vì mối quan hệ phụ thuộc vào **stylesheet nào được coi là chặn script** và các điều kiện của trình duyệt.

### Classic script đồng bộ cũng có thể chờ CSS đã đọc

```html
<head>
  <link rel="stylesheet" href="/css/slow.css">
  <script>
    console.log(getComputedStyle(document.body).color);
  </script>
</head>
```

Script đồng bộ sau stylesheet được parser đọc có thể phải chờ CSS phù hợp để tránh chạy với trạng thái style chưa sẵn sàng. Việc script ở `head` còn có thể gặp trường hợp `document.body` chưa tồn tại; khi ấy cần kiểm tra node trước, không giả định CSS là nguyên nhân duy nhất của lỗi.

### Không có thuộc tính `defer` tương đương cho mọi CSS

`defer` là thuộc tính dành cho `script` trong điều kiện nhất định. Đừng viết `<link defer rel="stylesheet">` rồi kỳ vọng áp dụng cùng thuật toán. Cách ưu tiên CSS, media, preload hoặc critical CSS có cơ chế riêng và cần thiết kế theo nhu cầu render.

## 18. CSS tải chậm không có nghĩa toàn bộ DOM chưa tồn tại

Một trang có thể đã được phân tích thành DOM nhưng chưa có giao diện cuối cùng do stylesheet:

```html
<link rel="stylesheet" href="/css/main.css">
<main>
  <h1>Tài liệu học HTML</h1>
  <p>Nội dung có ngữ nghĩa vẫn ở trong HTML.</p>
</main>
```

Khi CSS chưa tải:

- DOM có thể đã chứa `main`, `h1` và `p`.
- Trình duyệt có thể chưa render trang theo cách cuối cùng.
- Nội dung vẫn có ngữ nghĩa trong nguồn; nếu CSS không tải được, trình duyệt thường vẫn có khả năng trình bày HTML mặc định.
- Một script muốn đọc `offsetWidth` hoặc `getBoundingClientRect()` phụ thuộc vào layout hiện thời, **khác** với chỉ muốn tìm node bằng `querySelector`.

### Không dùng `DOMContentLoaded` làm “ảnh chụp giao diện đã vẽ xong”

Nếu công việc yêu cầu đo layout sau cập nhật style, bạn có thể cần cơ chế layout/render thích hợp (ví dụ `requestAnimationFrame`) và kiểm tra tài nguyên riêng. Nhưng `requestAnimationFrame` không phải lời hứa rằng mọi font/ảnh đã sẵn sàng.

**Phân biệt rõ nhu cầu:** “Tìm nút trong DOM” thường chỉ cần parse xong; “Đo chính xác bề rộng ảnh đã tải” cần điều kiện khác.

## 19. `defer` có thay đổi thứ tự tải tài nguyên không?

Có hai thứ tự cần phân biệt:

1. **Thứ tự bắt đầu/hoàn thành network request**.
2. **Thứ tự JavaScript được phép thực thi**.

Với:

```html
<script defer src="/js/a.js"></script>
<script defer src="/js/b.js"></script>
```

Tệp `b.js` có thể tải xong trước `a.js`. Nhưng với classic deferred scripts phù hợp, **`a.js` thực thi trước `b.js`**.

### `defer` không cam kết thứ tự finish của request

Trình duyệt có thể dùng speculative parser/preload scanner, bộ nhớ cache, HTTP priority và chính sách kết nối khác nhau. **Đừng suy từ biểu đồ waterfall rằng file nhận xong trước sẽ chạy trước.**

```text
Network completion: b.js → a.js
Execution:          a.js → b.js
```

### `preload` và `fetchpriority` không thay thế `defer`

```html
<link rel="preload" href="/js/app.js" as="script">
<script defer src="/js/app.js"></script>
```

`preload` là một tín hiệu yêu cầu trình duyệt **tải tài nguyên sớm**, không tự thực thi nó; chính phần tử `script` và kiểu xử lý quyết định thực thi.

`fetchpriority` là gợi ý về ưu tiên mạng, không thay đổi quy tắc chạy script.

Đừng thêm preload cho mọi tệp như một tối ưu hóa tự động. Hãy đo thực tế vì preload dư có thể cạnh tranh băng thông với CSS, ảnh chính và nội dung cần thiết.

## 20. Script chèn bằng JavaScript không giống script do parser tạo

Ví dụ script được tạo sau khi trang chạy:

```js
const script = document.createElement("script");
script.src = "/js/extra.js";
document.head.append(script);
```

Đây là script **được thêm động**. Nó **không đi theo cùng hàng đợi parser-inserted classic defer** chỉ vì script có `src`.

Trong nhiều môi trường, dynamic classic external script có hành vi tương tự **async** theo mặc định: chạy khi sẵn sàng. Nếu tạo nhiều script cùng lúc, thứ tự thực thi **không nên được giả định** từ thứ tự `append`.

### Khi thật sự cần thứ tự giữa dynamic classic scripts

Có thể đặt `async = false` **trước khi nối vào DOM**:

```js
const first = document.createElement("script");
first.src = "/js/lib.js";
first.async = false;

const second = document.createElement("script");
second.src = "/js/feature.js";
second.async = false;

document.head.append(first, second);
```

Đối với **classic external dynamic scripts**, điều này có thể yêu cầu trình duyệt xử lý theo hàng chờ **theo thứ tự chèn** thay vì async tự do. Nhưng:

- Không coi đây là cách nối vào **hàng classic defer của parser**.
- Không suy ra script đó chạy **trước `DOMContentLoaded`** nếu nó được tạo sau mốc ấy.
- Nếu script đầu lỗi, script sau có thể thiếu API phụ thuộc.
- Với module, dynamic import hoặc code-splitting, hãy sử dụng cơ chế module thay vì mô phỏng thứ tự bằng global.

### Không gắn `defer` cho dynamic script rồi tin đã có lịch như parser

```js
const script = document.createElement("script");
script.src = "/js/extra.js";
script.defer = true;
document.head.append(script);
```

Việc gán `defer` không biến script tạo động thành một phần tử **được parser gặp khi đọc HTML**. Cần kiểm thử hành vi theo loại script và thuật toán chuẩn, không dựa vào cách viết nhìn giống nguồn HTML.

## 21. Có cần đặt script cuối `body` nữa không?

Một kỹ thuật lâu đời:

```html
<body>
  <main>
    <h1>Học HTML</h1>
    <button id="open" type="button">Mở</button>
  </main>

  <script src="/js/main.js"></script>
</body>
```

Vì parser đã đọc những phần tử phía trên, script có thể tìm `#open` dù là classic script không `defer`. Nhưng nó vẫn có thể **chặn việc parser hoàn tất** ở vị trí script.

Một cách khác:

```html
<head>
  <script defer src="/js/main.js"></script>
</head>
```

Lợi ích: trình duyệt có thể **phát hiện và tải script sớm**, trong khi tiếp tục parse HTML; rồi chạy sau khi parsing hoàn tất.

### Không có luật “cuối body luôn tốt hơn” hoặc “defer luôn tốt hơn”

Chọn theo:

- Vị trí cấu trúc tài liệu.
- Script có là classic external, inline hay module?
- Có phụ thuộc vào các script khác không?
- Khi nào cần DOM?
- Chi phí tải/chạy của script.
- Chính sách cache/CDN/CSP.
- Tính sẵn có của chức năng khi JS lỗi.

Trong nhiều trang HTML hiện đại, **external classic `defer` trong `head`** hoặc **module script** là những lựa chọn rõ ràng, nhưng không phải bắt buộc cho mọi ứng dụng.

## 22. Thời điểm script tải xong không phải “chức năng hoàn thành”

Giả sử một deferred script gọi API:

```js
// /js/search.js
const response = await fetch("/api/bai-hoc");
const data = await response.json();

console.log("Đã nhận dữ liệu:", data);
```

**Lưu ý về cú pháp:** `await` ở top-level chỉ dùng được trong module hoặc môi trường hỗ trợ phù hợp; đoạn trên **không phải classic script** hợp lệ nếu đặt nguyên trong `<script defer src="...">`.

Với classic script, có thể dùng hàm bất đồng bộ:

```js
// /js/search.js — classic defer
async function loadLessons() {
  const response = await fetch("/api/bai-hoc");
  if (!response.ok) {
    throw new Error("Không tải được bài học");
  }

  return response.json();
}

loadLessons()
  .then((data) => {
    console.log("Bài học:", data);
  })
  .catch((error) => {
    console.error(error);
  });
```

Điểm rất quan trọng: classic deferred script có thể **kết thúc lượt thực thi đồng bộ** sau khi đăng ký promise, trong khi `fetch` còn đang chạy. **`DOMContentLoaded` không mặc định đợi promise `loadLessons()` hoàn thành.**

Nếu ứng dụng cần biết dữ liệu API đã sẵn sàng, phải sử dụng **promise/event/state riêng**, không suy ra từ `DOMContentLoaded`.

### Đối với module có top-level await

Một module có thể dùng top-level `await` theo quy tắc module evaluation. Điều này làm mốc khởi tạo/phụ thuộc module phức tạp hơn script classic. Không khái quát cơ chế promise của module thành lời khẳng định “mọi fetch từ module sẽ được DCL đợi”. Hãy thiết kế tín hiệu **application-ready** rõ ràng cho nghiệp vụ.

## 23. Một ứng dụng tốt có nhiều mốc sẵn sàng khác nhau

Hãy phân biệt:

```text
Mốc 1 — HTML parse xong
  → Có cấu trúc DOM ban đầu.

Mốc 2 — Deferred/module startup liên quan xong
  → Sắp/đã tới DOMContentLoaded.

Mốc 3 — Window load
  → Các tài nguyên phải chờ cho load đã hoàn tất.

Mốc 4 — Application ready
  → Dữ liệu/phiên người dùng/quyền/chức năng quan trọng
    theo định nghĩa riêng của ứng dụng đã sẵn sàng.

Mốc 5 — User task success
  → Server thực sự xử lý xong form, cập nhật hồ sơ,
    thanh toán, gửi đơn hoặc xác nhận kết quả.
```

Không nên dùng một boolean `documentLoaded` cho cả năm khái niệm.

### Ví dụ ứng dụng thông báo dữ liệu sẵn sàng

```js
async function fetchCourseSummary() {
  const response = await fetch("/api/summary");
  if (!response.ok) throw new Error("Lỗi tải dữ liệu");
  return response.json();
}

async function startApplication() {
  const result = document.querySelector("#result");
  if (!result) return;

  try {
    const summary = await fetchCourseSummary();
    result.textContent = summary.message;
  } catch {
    result.textContent =
      "Chưa tải được thông tin. Hãy thử lại hoặc đọc tài liệu bên dưới.";
  }
}

// Với external classic defer, DOM ban đầu đã được parse:
startApplication();
```

Đoạn trên chỉ là ví dụ frontend: `/api/summary` phải được triển khai; `summary.message` đến từ JSON và được đặt bằng `textContent` để tránh phân tích HTML không tin cậy.

## 24. Phân biệt hoàn tất parsing và hoàn tất render

Một lỗi thiết kế là cho rằng **DOMContentLoaded = giao diện đã vẽ xong**. Trên thực tế, pipeline trình duyệt có thêm style calculation, layout, paint, composite và những công việc khác.

```text
HTML → DOM
CSS  → CSSOM / tính toán style
DOM + style → layout / paint / composite
JS   → có thể cập nhật DOM, style và bắt đầu fetch
```

Sơ đồ là mô tả khái quát, không phải pipeline cứng chạy một lần.

### Dùng `requestAnimationFrame` đúng mục đích

```js
requestAnimationFrame(() => {
  const el = document.querySelector("#content");
  if (el) {
    console.log(el.getBoundingClientRect().width);
  }
});
```

Callback `requestAnimationFrame` được xếp lịch trước một lần cập nhật màn hình thích hợp; nó hữu ích cho nhiều thao tác đồng bộ với render. **Không có nghĩa tất cả ảnh, font hoặc network đã hoàn thành.**

Nếu cần ảnh đã giải mã, dùng API/sự kiện phù hợp như `HTMLImageElement.decode()` và xử lý lỗi. Nếu cần font, xem `document.fonts.ready` ở môi trường hỗ trợ. Không gom mọi nhu cầu vào `DOMContentLoaded`.

## 25. Giao diện tăng cường dần: nội dung trước, JavaScript sau

Một nguyên tắc quan trọng của WEB_HTML: **nội dung cốt lõi, liên kết và biểu mẫu nên hiện diện trong HTML có ngữ nghĩa**.

Ví dụ:

```html
<main>
  <h1>Tra cứu bài học HTML</h1>

  <form action="/tai-lieu" method="get" role="search">
    <label for="keyword">Từ khóa</label>
    <input id="keyword" name="q" type="search" required>

    <button type="submit">Tìm bài học</button>
  </form>

  <section aria-labelledby="list-title">
    <h2 id="list-title">Bài học phổ biến</h2>
    <ul>
      <li><a href="/tai-lieu/cau-truc">Cấu trúc tài liệu</a></li>
      <li><a href="/tai-lieu/form">Biểu mẫu HTML</a></li>
    </ul>
  </section>
</main>
```

Tài liệu vẫn có:

- `main` và heading giúp trình duyệt/công nghệ hỗ trợ hiểu cấu trúc.
- `form` có `action`, `method`, `name` và nút submit thật.
- `label` kết nối với input.
- `a href` hoạt động không cần JavaScript nếu đích tồn tại.
- Danh sách `ul`/`li` có cấu trúc rõ ràng.

Sau đó mới thêm script:

```html
<script defer src="/js/enhance-search.js"></script>
```

Script có thể bổ sung gợi ý tìm kiếm, đếm ký tự, highlight hoặc trải nghiệm giàu hơn. **Không nên thay thế toàn bộ nội dung bằng một `div id="app"` rỗng nếu muốn trang vẫn có tác dụng khi JS không tải.**

### `noscript` không thay thế một trang gốc hữu ích

```html
<noscript>
  <p>Không có JavaScript, bạn vẫn có thể dùng form tìm kiếm trên.</p>
</noscript>
```

`noscript` có thể hữu ích, nhưng một trình duyệt bật JS mà script bị CDN lỗi, CSP chặn hoặc code lỗi **không nhất thiết hiện nội dung `noscript`**. Chức năng cơ bản nên nằm sẵn trong HTML, không chỉ được “cứu” bởi `noscript`.

## 26. JavaScript chậm/hỏng: những gì vẫn phải sử dụng được?

Hãy thử các tình huống:

| Sự cố | Kết quả mong muốn |
| --- | --- |
| `app.js` trả 404 | Nội dung HTML và link vẫn đọc được. |
| JS bị CSP chặn | Form GET/POST có endpoint vẫn gửi theo cơ chế native. |
| Script có lỗi cú pháp | Trang không mất heading, nav, các liên kết thiết yếu. |
| CSS tải chậm | HTML nguồn vẫn có cấu trúc và thứ tự đọc hợp lý. |
| Ảnh chưa tải | `alt` có ý nghĩa và `width`/`height` hỗ trợ bố cục. |
| API gợi ý tìm kiếm lỗi | Người dùng vẫn có nút tìm kiếm dùng form gốc. |
| Mạng ngắt khi gửi POST | Phản hồi lỗi có cách thử lại; không báo lưu thành công giả. |
| Script `async` về sớm | Không truy vấn phần tử chưa có; kiểm tra readiness. |
| Tệp classic `defer` về muộn | DCL có thể bị chậm, nhưng nội dung server-rendered vẫn tồn tại. |

### Tính đúng ngữ nghĩa không phụ thuộc `defer`

`defer` giúp điều phối **thời điểm script**; nó **không tự thêm `alt` cho ảnh, `label` cho input hoặc `scope` cho bảng**. Viết đúng HTML trước rồi mới chọn lịch script.

## 27. Ví dụ hoàn chỉnh: trang học HTML với hai external classic `defer`

Ví dụ gồm ba tệp **mã minh họa**, không phải những tệp đã được tạo trong workspace. Khi tự chạy, người học đặt chúng ở những đường dẫn được chỉ ra và sử dụng một server HTTP cung cấp các tài nguyên đó.

### Tệp 1 — Trang HTML

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thư viện bài học HTML</title>

  <link rel="stylesheet" href="/assets/css/site.css">

  <!-- Các classic defer chạy theo thứ tự markup -->
  <script defer src="/assets/js/helpers.js"></script>
  <script defer src="/assets/js/enhance.js"></script>
</head>
<body>
  <header>
    <p>Thư viện học WEB_HTML</p>
  </header>

  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/tai-lieu">Tài liệu</a>
  </nav>

  <main>
    <h1>Tra cứu bài học HTML</h1>

    <p>
      Tìm kiếm theo từ khóa hoặc chọn bài trong danh sách.
    </p>

    <form action="/tai-lieu" method="get" role="search">
      <label for="q">Từ khóa</label>
      <input id="q" name="q" type="search" required>

      <button type="submit">Tìm bài học</button>
    </form>

    <p id="search-status" role="status"></p>

    <section aria-labelledby="popular-title">
      <h2 id="popular-title">Bài học phổ biến</h2>
      <ul>
        <li><a href="/tai-lieu/semantic">HTML ngữ nghĩa</a></li>
        <li><a href="/tai-lieu/forms">Biểu mẫu</a></li>
        <li><a href="/tai-lieu/parser">Phân tích HTML</a></li>
      </ul>
    </section>

    <details>
      <summary>Giải thích defer</summary>
      <p>
        Script classic có defer được thực thi sau khi
        HTML được phân tích, trước DOMContentLoaded.
      </p>
    </details>
  </main>

  <footer>
    <p>Bài thực hành về script loading.</p>
  </footer>
</body>
</html>
```

### Tệp 2 — `/assets/js/helpers.js`

```js
// Một classic script công bố helper cho script tiếp theo.
window.lessonHelpers = {
  normalizeKeyword(value) {
    return value.trim();
  }
};

console.log(
  "helpers:",
  document.readyState
);
```

### Tệp 3 — `/assets/js/enhance.js`

```js
const input = document.querySelector("#q");
const status = document.querySelector("#search-status");
const helpers = window.lessonHelpers;

console.log(
  "enhance:",
  document.readyState,
  Boolean(helpers)
);

if (input && status && helpers) {
  input.addEventListener("input", () => {
    const keyword = helpers.normalizeKeyword(input.value);

    status.textContent = keyword
      ? "Đang nhập từ khóa: " + keyword
      : "";
  });
}

document.addEventListener("DOMContentLoaded", () => {
  console.log(
    "DOMContentLoaded:",
    document.readyState
  );
});
```

### Điều sẽ xảy ra khi tài nguyên hoạt động

1. HTML parser đọc `link` và hai `script defer` trong `head`.
2. Trình duyệt có thể tải CSS và các tệp JS trong khi parse HTML.
3. Parser tạo `form`, `input#q`, `p#search-status`, link và các nội dung khác.
4. Sau khi parse xong và các điều kiện chặn script liên quan được giải quyết, `helpers.js` thực thi **trước** `enhance.js`.
5. `enhance.js` tìm thấy các phần tử trong HTML ban đầu; helper đã được công bố nếu `helpers.js` thành công.
6. Sau các deferred scripts liên quan, `DOMContentLoaded` được phát, callback log chạy.
7. Khi người dùng nhập từ khóa, đoạn nâng cấp cập nhật thông báo trạng thái.
8. Khi người dùng nhấn **Tìm bài học**, form gửi GET tới `/tai-lieu` nếu endpoint được triển khai.

### Khi một tệp lỗi

Nếu `helpers.js` lỗi, `enhance.js` tránh truy cập helper undefined nhờ kiểm tra `Boolean(helpers)`; phần nâng cấp không chạy nhưng **form, nav, link và `details` vẫn hoạt động**.

Nếu `site.css` lỗi, cấu trúc HTML vẫn đọc được dù trình bày không đẹp như mong muốn.

### Khi dùng công cụ thực

Ví dụ `<link rel="stylesheet" href="/assets/css/site.css">` chỉ là đường dẫn minh họa, cần tạo tệp CSS thật trong bài tập cục bộ. Nếu không tạo CSS, request sẽ lỗi 404, nhưng **không làm sai nguyên tắc về `defer`**.

## 28. Tạo biểu đồ log để tự nhìn thời điểm

Có thể chạy một bài thử đơn giản với **inline classic script**, **deferred external script** và **DOMContentLoaded**:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Timeline</title>

  <script>
    console.log("A - inline head:", document.readyState);
  </script>

  <script defer src="/js/deferred.js"></script>

  <script>
    document.addEventListener("readystatechange", () => {
      console.log("readyState:", document.readyState);
    });

    document.addEventListener("DOMContentLoaded", () => {
      console.log("D - DOMContentLoaded:", document.readyState);
    });

    window.addEventListener("load", () => {
      console.log("E - load:", document.readyState);
    });
  </script>
</head>
<body>
  <h1 id="title">Ví dụ</h1>

  <script>
    console.log(
      "B - inline body:",
      document.readyState,
      Boolean(document.querySelector("#title"))
    );
  </script>
</body>
</html>
```

```js
// /js/deferred.js
console.log(
  "C - deferred:",
  document.readyState,
  Boolean(document.querySelector("#title"))
);
```

Một trình tự log điển hình (các log `readystatechange` có thể xuất hiện xen kẽ):

```text
A - inline head: loading
B - inline body: loading true
readyState: interactive
C - deferred: interactive true
D - DOMContentLoaded: interactive
readyState: complete
E - load: complete
```

**Đây là trình tự minh họa**, không phải một kịch bản bắt buộc từng dòng với mọi engine, nhất là nếu một tệp không tải được hoặc có script/resources bổ sung. Điều quan trọng cần quan sát là **deferred script ở sau parse** và **trước DCL**.

### Không thêm `async` vào `deferred.js` khi đang thử thứ tự này

Nếu đổi thành:

```html
<script async src="/js/deferred.js"></script>
```

log của `deferred.js` có thể xuất hiện **trước B hoặc sau D**, tùy thời điểm tệp sẵn sàng. Vì thế, không dùng một lần thử cache nóng để kết luận `async` có thứ tự ổn định.

## 29. Kiểm thử Network và Performance đúng cách

Một quy trình kiểm thử:

1. Mở DevTools và tab **Network**.
2. Chọn chế độ mạng chậm hoặc cấu hình **throttling** phù hợp.
3. Bật **Disable cache** khi muốn mô phỏng tải từ mạng.
4. Reload trang.
5. Quan sát thời điểm tải `.css`, `.js`, ảnh và nội dung HTML.
6. Mở tab **Console** để so log.
7. Xem tab **Elements** nhằm bảo đảm DOM có các phần tử được script truy vấn.
8. Mở **Performance** khi cần phân tích công việc main thread, parse, script evaluation và layout.
9. Lặp lại khi bỏ `defer` hoặc thay bằng `async` trên **bản thực hành**, không sửa production chỉ để thử.
10. Thử cho script trả 404 hoặc chặn request và quan sát khả năng sử dụng của HTML gốc.

### Điều gì nhìn thấy trong waterfall?

- Request nào bắt đầu và hoàn tất lúc nào.
- Tệp JS/CSS có tải lỗi hay không.
- Kích thước, trạng thái cache và độ trễ.
- Thông tin thời gian sự kiện `DOMContentLoaded`/`load` trong các công cụ có hỗ trợ.

Nhưng waterfall **không đủ để xác định thứ tự callback hoặc trạng thái DOM**. Cần thêm log và kiểm tra thực thi.

### Không tạo “độ trễ giả” bằng vòng lặp CPU

```js
// Không nên dùng trong trang thật để mô phỏng tải chậm.
while (performance.now() < 999999999) {
  // Chặn main thread.
}
```

Một vòng lặp bận sẽ chặn main thread và tạo điều kiện khác hẳn network latency. Dùng throttling/network conditions và Performance tooling thay vì làm trang không phản hồi.

## 30. Các vấn đề về lỗi tải, CSP, integrity và bảo mật

`defer` không bảo đảm script thực thi thành công nếu:

- Đường dẫn `src` sai hoặc server trả 404.
- Response bị CSP chặn.
- Tệp JavaScript không đúng cú pháp.
- SRI `integrity` không khớp.
- Môi trường module/CORS không cho tải graph.
- Script đang phụ thuộc một global hoặc API chưa tồn tại.
- Trình duyệt không hỗ trợ API mà script đang gọi.

Ví dụ một external classic script có SRI:

```html
<!-- Hash minh họa: phải thay bằng hash thật của đúng tài nguyên -->
<script
  defer
  src="https://cdn.example.org/library.js"
  integrity="sha384-REPLACE_WITH_REAL_BASE64_HASH"
  crossorigin="anonymous"></script>
```

Đây chỉ là **minh họa vị trí thuộc tính**, không phải thẻ có thể copy vào production: hash giả sẽ làm tải thất bại.

### Không lấy lỗi tải script làm lý do bỏ HTML ngữ nghĩa

Nếu toàn bộ nội dung nằm trong một container rỗng và chỉ được JS tạo ra, người dùng có thể không có tài liệu gì để đọc khi file bị lỗi.

```html
<!-- Không nên là nội dung duy nhất nếu yêu cầu dùng được không JS -->
<div id="app"></div>
```

Thay vào đó, có thể server-render heading, văn bản, form, link, bảng và nội dung trước; script defer chỉ bổ sung trải nghiệm.

### Sự kiện `error`/`load` trên phần tử script

Các external scripts có thể phát sự kiện tải thành công hoặc thất bại trên chính phần tử `script`. Nhưng sự kiện tải không đồng nghĩa mọi chức năng nghiệp vụ chạy đúng; một lỗi runtime sau đó vẫn có thể xảy ra.

## 31. Những lỗi thường gặp và cách sửa

### Lỗi 1: Viết `defer` cho script inline rồi tưởng nó chờ DOM

```html
<head>
  <script defer>
    document.querySelector("#button").addEventListener(
      "click", () => {}
    );
  </script>
</head>
```

**Sửa:** chuyển code vào external classic `src` có `defer`, hoặc dùng listener `DOMContentLoaded`, hoặc chuyển script tới vị trí sau element.

### Lỗi 2: Viết `defer="false"` để tắt defer

```html
<script src="/js/app.js" defer="false"></script>
```

**Sửa:** bỏ thuộc tính `defer` nếu thật sự không cần; đây là boolean attribute.

### Lỗi 3: Dùng `async` cho script phụ thuộc thứ tự

```html
<script async src="/js/core.js"></script>
<script async src="/js/ui.js"></script>
```

**Sửa:** nếu là classic scripts parser-inserted có phụ thuộc và cần DOM, dùng `defer` theo thứ tự hoặc chuyển sang module import/export.

### Lỗi 4: Đặt đồng thời `async defer` và chờ thứ tự defer

**Sửa:** chỉ dùng `defer` khi thứ tự quan trọng; nếu dùng cả hai, async có ưu tiên ở external classic script.

### Lỗi 5: Thêm `defer` cho module như một điều kiện bắt buộc

```html
<script type="module" defer src="/js/main.js"></script>
```

**Sửa:** `<script type="module" src="/js/main.js"></script>` thường đã có hành vi trì hoãn mặc định; `defer` không làm thay đổi hành vi module.

### Lỗi 6: Chờ DOMContentLoaded bên trong async script mà không kiểm tra trạng thái

```js
document.addEventListener("DOMContentLoaded", init);
```

Nếu sự kiện đã phát, listener sẽ không được gọi. **Sửa:** dùng nhánh `readyState === "loading"` hoặc gọi init ngay khi DOM đã parse.

### Lỗi 7: Coi `interactive` là “mọi script đã sẵn sàng”

**Sửa:** hiểu rằng deferred/module scripts có thể đang chờ/chạy; dùng cơ chế phụ thuộc rõ ràng khi cần app state.

### Lỗi 8: Coi `DOMContentLoaded` là lúc mọi ảnh/font/API hoàn tất

**Sửa:** theo dõi sự kiện/Promise/điều kiện cụ thể của tài nguyên hoặc dữ liệu cần dùng, không chỉ DCL.

### Lỗi 9: Tưởng `DOMContentLoaded` không bao giờ bị CSS chậm ảnh hưởng

Deferred scripts có thể phải chờ stylesheet đang chặn script, rồi DCL chờ deferred scripts. **Sửa:** kiểm tra quan hệ gián tiếp này trong Network/Performance.

### Lỗi 10: Dùng `load` cho mọi tác vụ chỉ cần DOM

**Sửa:** với script chỉ cần tìm node, thường dùng defer hoặc DOM readiness để không chờ thêm tài nguyên không liên quan.

### Lỗi 11: Dùng `<script ... />` trong `text/html`

`script` không phải void element; dấu `/>` không tự đóng. **Sửa:** luôn có `</script>`.

### Lỗi 12: Cho rằng dynamic script có `defer` chạy như parser-inserted script

**Sửa:** hiểu dynamic script có hàng thực thi khác; với classic dynamic scripts có thể điều khiển `async=false` khi thích hợp hoặc dùng module graph.

### Lỗi 13: Dựa vào việc mạng nhanh để tránh race condition

**Sửa:** sử dụng phụ thuộc rõ, mốc readiness phù hợp và thử với throttling/cache khác nhau.

### Lỗi 14: Gọi API bất đồng bộ rồi coi DCL chờ kết quả

```js
// Deferred classic script có thể hoàn tất đồng bộ ngay sau khi gọi:
fetch("/api/data").then(handleData);
```

**Sửa:** thiết kế app-ready state riêng. DCL không tự chờ promise bất đồng bộ này.

### Lỗi 15: Dùng JS để thay link/form hoạt động sẵn

**Sửa:** giữ `a href` và `form action/method` trong HTML; nâng cấp bằng script khi có lý do.

### Lỗi 16: Tạo mã chỉ hoạt động với JS nhưng không có fallback

**Sửa:** khi thông tin hoặc chức năng là cốt lõi, cung cấp nội dung/đường đi HTML. `noscript` có thể bổ sung, nhưng không thay được fallback khi JS bật mà script lỗi.

### Lỗi 17: Tự focus một nút khi DCL chỉ vì “DOM đã xong”

**Sửa:** bảo vệ trải nghiệm bàn phím/trình đọc màn hình; chỉ thay focus khi tác vụ và kỳ vọng của người dùng yêu cầu.

### Lỗi 18: Đặt `src` sai, hash giả hoặc CSP chặn rồi tưởng lỗi `defer`

**Sửa:** xem Network, Console, CSP/SRI diagnostics, response type và đường dẫn thật trước khi đổi thuật toán tải script.

### Lỗi 19: Đọc thứ tự network completion rồi suy ra thứ tự defer execution

**Sửa:** tách timeline tải và timeline chạy; classic deferred scripts được thực thi theo thứ tự trong tài liệu.

### Lỗi 20: Coi HTML đã parse xong là chứng minh accessibility tốt

**Sửa:** kiểm tra heading, landmark, label, link, form và focus. Parser không tự sửa cấu trúc semantic hay bổ sung nhãn còn thiếu.

## 32. Bài thực hành: sửa một trang bị lỗi do script chạy quá sớm

**Bối cảnh:** một trang WEB_HTML hiển thị danh sách bài học và cho phép tìm theo từ khóa. Đội phát triển có hai tệp:

- `/js/helpers.js`: định nghĩa hàm chuẩn hóa từ khóa.
- `/js/search.js`: gắn sự kiện cho nút, đọc `#q` và gọi helper.

Trang hiện có lỗi ngẫu nhiên vì sử dụng `async` và gắn script trước khi DOM có đủ phần tử.

### Mã ban đầu cố tình có lỗi

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tìm bài học</title>

  <script async src="/js/helpers.js"></script>
  <script async src="/js/search.js"></script>

  <script defer>
    // Sai kỳ vọng: defer không có tác dụng ở inline classic.
    document.querySelector("#q").focus();
  </script>
</head>
<body>
  <h1>Tìm bài học</h1>

  <input id="q" placeholder="Nhập từ khóa">

  <div onclick="search()">Tìm kiếm</div>
</body>
</html>
```

Và code:

```js
// /js/helpers.js
window.helpers = {
  trim(value) {
    return value.trim();
  }
};
```

```js
// /js/search.js
const input = document.querySelector("#q");

input.addEventListener("input", () => {
  console.log(window.helpers.trim(input.value));
});
```

### Yêu cầu

1. Giải thích **hai lỗi thời điểm** liên quan đến `async` và `defer` trên inline.
2. Sửa thành **hai classic external scripts có `defer`**, theo thứ tự phù hợp.
3. Thay `div onclick` bằng **form GET thật** có `label`, `name` và nút `submit`.
4. Bỏ tự focus khi tải trang; giữ focus điều khiển theo tương tác người dùng.
5. Làm cho form sử dụng được nếu cả hai tệp JS tải lỗi.
6. Cho biết thứ tự `helpers.js`/`search.js` khi `search.js` tải trước.
7. Nêu điều `DOMContentLoaded` **chờ**, và một loại tài nguyên nó **không chờ trực tiếp**.
8. Giải thích khi nào một stylesheet có thể làm DCL đến muộn.
9. Viết một mẫu bảo vệ listener `DOMContentLoaded` cho script được tải động.
10. Phân biệt `readyState === "interactive"` với `"complete"`.
11. Chỉ ra một phương án dùng `type="module"` thay cho hai script classic global.
12. Nêu ít nhất ba phép kiểm tra bằng DevTools/Network khi tải chậm hoặc script 404.

<details>
<summary>Đáp án gợi ý và giải thích</summary>

### Trang HTML được sửa

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tìm bài học HTML</title>

  <script defer src="/js/helpers.js"></script>
  <script defer src="/js/search.js"></script>
</head>
<body>
  <main>
    <h1>Tìm bài học</h1>

    <form action="/tai-lieu" method="get" role="search">
      <label for="q">Từ khóa</label>
      <input id="q"
             name="q"
             type="search"
             required>

      <button type="submit">Tìm kiếm</button>
    </form>

    <p id="status" role="status"></p>

    <h2>Bài học phổ biến</h2>
    <ul>
      <li><a href="/tai-lieu/html">HTML cơ bản</a></li>
      <li><a href="/tai-lieu/forms">Biểu mẫu HTML</a></li>
    </ul>
  </main>
</body>
</html>
```

### `helpers.js`

```js
window.helpers = {
  trim(value) {
    return value.trim();
  }
};
```

### `search.js`

```js
const input = document.querySelector("#q");
const status = document.querySelector("#status");
const helpers = window.helpers;

if (input && status && helpers) {
  input.addEventListener("input", () => {
    const normalized = helpers.trim(input.value);

    status.textContent = normalized
      ? "Từ khóa đang nhập: " + normalized
      : "";
  });
}
```

**Giải thích các yêu cầu chính:**

- Với hai external classic scripts `defer` do parser gặp trong thứ tự trên, `helpers.js` thực thi trước `search.js` dù `search.js` tải xong trước.
- DOM đã được phân tích xong khi chúng chạy, nên `#q` và `#status` đã tồn tại nếu markup đúng.
- Form GET vẫn có `action` và nút submit; JavaScript chỉ **bổ sung thông báo khi nhập**, không thay việc tìm kiếm gốc.
- Nếu helper tải lỗi, phần kiểm tra giúp `search.js` không cố gọi `undefined.trim`; form vẫn gửi được.
- Không cần tự focus, giúp tránh hành vi bất ngờ khi trang vừa mở.
- `DOMContentLoaded` chờ deferred/module scripts liên quan; không trực tiếp chờ tất cả ảnh hoặc stylesheet, nhưng CSS chặn script có thể trì hoãn chúng.
- `readyState="interactive"` nghĩa parser đã xong, không đảm bảo mọi script app đã chạy. `complete` gắn với mốc tải hoàn tất.
- Endpoint `/tai-lieu` chỉ là minh họa; phải được server triển khai để trả kết quả.

### Script tải động: đăng ký init đúng lúc

```js
function initialize() {
  const search = document.querySelector("#q");
  if (!search) return;
  console.log("DOM sẵn sàng cho tìm kiếm");
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initialize, {
    once: true
  });
} else {
  initialize();
}
```

### Nếu dùng module

Một phương án thay globals:

```html
<script type="module" src="/js/search-module.js"></script>
```

```js
// /js/helpers-module.js
export function normalize(value) {
  return value.trim();
}
```

```js
// /js/search-module.js
import { normalize } from "./helpers-module.js";

const input = document.querySelector("#q");
const status = document.querySelector("#status");

if (input && status) {
  input.addEventListener("input", () => {
    const text = normalize(input.value);
    status.textContent = text ? "Từ khóa: " + text : "";
  });
}
```

Module không cần `defer`; import xác định quan hệ phụ thuộc. Module graph phải được server phục vụ đúng MIME type/CORS và đường dẫn.

### Kiểm tra DevTools

1. Network: xem `helpers.js` và `search.js` có status 200 hay không, có cache hay không.
2. Console: so thứ tự log và tìm lỗi `undefined`/`null`.
3. Elements: chắc chắn `#q`, `#status` đã được parser tạo.
4. Throttle mạng, reload vài lần; tránh kết luận từ một lần tải cache nóng.
5. Thử chặn một file JS; form và link HTML vẫn phải dùng được.
6. Performance: quan sát script evaluation và thời điểm `DOMContentLoaded`.

</details>

## 33. Câu hỏi tự kiểm tra

1. `defer` có tác dụng với classic inline `<script>` không?
2. Tại sao `<script defer src="a.js">` trong `head` thường có thể tìm DOM ở cuối body?
3. Hai classic scripts `defer` thực thi theo thứ tự nào nếu tệp thứ hai tải trước?
4. `defer="false"` có tắt defer không?
5. Khi `async` và `defer` cùng có trên external classic script, cơ chế nào được ưu tiên?
6. Module script có cần ghi `defer` để chờ HTML parser không?
7. `DOMContentLoaded` có chờ mọi ảnh tải không?
8. Nếu `DOMContentLoaded` không trực tiếp chờ stylesheet, CSS có thể làm nó muộn bằng cách nào?
9. `document.readyState === "interactive"` có bảo đảm mọi deferred script đã chạy chưa?
10. `document.readyState === "complete"` gắn với mốc gì?
11. Tại sao `async` có thể khiến `querySelector("#id")` trả `null`?
12. Dùng `window.load` để gắn click listener có phải luôn cần không?
13. Một listener `DOMContentLoaded` đăng ký **sau** sự kiện có tự chạy lại không?
14. Khi nào cần mẫu kiểm tra `readyState` trước khi đăng ký listener?
15. Script chèn động có được coi là parser-inserted defer chỉ vì đặt `script.defer = true` không?
16. `fetch()` được gọi trong deferred script có làm DCL chờ phản hồi API mặc định không?
17. `innerHTML` hoặc JavaScript có thể sửa DOM sau `DOMContentLoaded` không?
18. Tại sao `load` không phải bằng chứng server đã lưu form thành công?
19. Nếu JS tải lỗi, những phần nào của trang nên vẫn sử dụng được?
20. Để quan sát thứ tự script, cần kết hợp những panel nào trong DevTools?

**Gợi ý:** 1 không; 3 theo thứ tự xuất hiện; 4 không; 5 async; 6 không; 7 không; 8 deferred scripts chờ CSS chặn script; 9 không; 13 không; 15 không; 16 không.

## 34. Danh sách kiểm tra trước khi đưa vào sản phẩm

- [ ] Đã xác định `script` là classic external, classic inline hay module?
- [ ] Nếu dùng `defer`, đó là **classic external script có `src`**?
- [ ] Không dùng `defer="false"` để giả định tắt boolean attribute?
- [ ] Không viết `<script ... />` trong `text/html`?
- [ ] Script phụ thuộc thư viện trước đó có cơ chế thứ tự đáng tin cậy?
- [ ] Không đặt `async` cho chuỗi classic scripts cần chạy tuần tự?
- [ ] Không đặt `async defer` rồi kỳ vọng thứ tự defer?
- [ ] Nếu dùng `type="module"`, không cho rằng thêm `defer` sẽ thay đổi behavior?
- [ ] Với module, các đường dẫn import/export và CORS/MIME type phù hợp?
- [ ] Những script cần DOM ở cuối body có cơ chế parse readiness thích hợp?
- [ ] Có dùng `readyState` guard khi script có thể chạy sau DCL?
- [ ] Không nhầm `interactive` với “mọi thư viện/app sẵn sàng”?
- [ ] Không nhầm DCL với ảnh/font/API/layout đã hoàn thành?
- [ ] Chỉ chờ `window.load` khi thực sự cần điều kiện tải của trang?
- [ ] Đã xét stylesheet chặn thực thi script và ảnh hưởng gián tiếp tới DCL?
- [ ] Không dùng CSS `defer` như thuộc tính không được hỗ trợ?
- [ ] Đã phân biệt thứ tự network completion với thứ tự JavaScript execution?
- [ ] Nếu dùng script chèn động, có quản lý async/ordering phù hợp?
- [ ] Nếu dùng `fetch()`, có promise/error UI riêng thay vì coi DCL là app-ready?
- [ ] Không tạo nhiều listener/khởi tạo trùng ngoài ý muốn?
- [ ] Không tự focus điều khiển ngay lúc tải nếu không có lý do trải nghiệm?
- [ ] Đã kiểm tra CSP, SRI, CORS và network khi script không chạy?
- [ ] Không phụ thuộc một global bị thiếu mà không có xử lý lỗi?
- [ ] HTML ban đầu có `lang`, `meta charset`, heading và landmark phù hợp?
- [ ] Các nút/links/forms dùng đúng ngữ nghĩa và có tên truy cập?
- [ ] Nội dung cốt lõi được tạo sẵn, không chỉ là container rỗng đợi JS?
- [ ] Form/link có endpoint hoạt động nếu JS lỗi, không chỉ dựa vào `noscript`?
- [ ] CSS không tải vẫn cho thứ tự đọc và nhãn hợp lý?
- [ ] Ảnh có `alt` và kích thước phù hợp khi nguồn lỗi hoặc tải chậm?
- [ ] Đã thử JS 404, network throttling, Disable cache và reload nhiều lần?
- [ ] Đã xác minh thứ tự bằng Console/Network/Performance, không chỉ nhìn waterfall?
- [ ] Đã kiểm tra bàn phím/focus và công nghệ hỗ trợ khi trang khởi tạo chậm?
- [ ] Thao tác có hậu quả máy chủ được xác nhận bằng phản hồi thật, không phải sự kiện `load` hay DCL?

## 35. Ghi nhớ

- **`defer` dành cho classic external script có `src`**: trình duyệt tải trong lúc HTML tiếp tục được parse, rồi thực thi sau khi tài liệu phân tích xong và trước `DOMContentLoaded`.
- **Các classic parser-inserted deferred scripts giữ thứ tự thực thi theo markup**, ngay cả khi file tải xong không theo thứ tự đó.
- **`async` không bảo đảm thứ tự**, có thể chạy trước khi DOM hoàn chỉnh; khi cùng có `async defer` trên classic script, nhánh async ưu tiên.
- **`defer` không có tác dụng trên classic script inline**; boolean attribute `defer="false"` vẫn là trạng thái hiện diện.
- **Module scripts defer mặc định** khi không có async; không cần thêm `defer` và nên dùng import/export để khai báo phụ thuộc.
- **`DOMContentLoaded` không phải `window.load`**: nó đến sau parse và deferred/module work liên quan, không trực tiếp chờ mọi ảnh, iframe hay async script.
- **CSS có thể gián tiếp trì hoãn DCL** vì deferred scripts có thể chờ các stylesheet đang chặn script.
- **`document.readyState="interactive"` chỉ nói parser đã xong**, không phải mọi code ứng dụng đã sẵn sàng; `"complete"` gắn với mốc tải hoàn tất.
- **Script async/chèn động có thể đến sau DCL**; dùng readyState guard khi cần, và đừng coi dynamic script có `defer` là parser-inserted defer.
- **Chạy sau DOM chưa đủ để hoàn tất nghiệp vụ**: API, hình ảnh, font, dữ liệu và phản hồi server cần điều kiện riêng.
- **HTML có ngữ nghĩa, link thật, label và form gốc** giúp trang sử dụng được khi JS/CSS/mạng tải chậm hoặc lỗi. `defer` chỉ là một phần của thiết kế bền vững ấy.

**Tài liệu tham khảo:**

- [WHATWG HTML Living Standard – The `script` element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element): quy tắc classic/module, `async` và `defer`.
- [WHATWG HTML Living Standard – Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): parser-inserted scripts, deferred scripts, kết thúc parsing và DOMContentLoaded.
- [MDN – `script` HTML element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script): thuộc tính `async`/`defer`, type=module và ví dụ.
- [MDN – DOMContentLoaded event](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): DOM readiness, stylesheet, deferred scripts và late listener.
- [MDN – Document.readyState](https://developer.mozilla.org/en-US/docs/Web/API/Document/readyState): `loading`, `interactive` và `complete`.
- [MDN – Window load event](https://developer.mozilla.org/en-US/docs/Web/API/Window/load_event): phân biệt DCL và load.
- [MDN – Using JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules): module graph, import/export và môi trường chạy.
- [MDN – HTMLScriptElement.async](https://developer.mozilla.org/en-US/docs/Web/API/HTMLScriptElement/async): async ở script element và trường hợp thêm động.
- [MDN – HTMLScriptElement.defer](https://developer.mozilla.org/en-US/docs/Web/API/HTMLScriptElement/defer): ý nghĩa thuộc tính defer.
- [web.dev – Optimize resource loading](https://web.dev/learn/performance/optimize-resource-loading): đánh giá thứ tự tải và tối ưu tài nguyên.
- [W3C WAI – Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): giữ form có nhãn và hành vi gốc.
