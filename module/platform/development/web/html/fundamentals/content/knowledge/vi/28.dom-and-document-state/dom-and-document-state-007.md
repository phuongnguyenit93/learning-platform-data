# DOMContentLoaded, load và các mốc tải tài liệu

Khi mở một trang học HTML, người dùng có thể nhìn thấy tiêu đề và bắt đầu đọc trước khi ảnh minh họa lớn tải xong. Trong khi đó, JavaScript muốn gắn xử lý cho nút “Hiện đáp án” chỉ cần **nút đã tồn tại trong DOM**; một tính năng dùng kích thước ảnh thật có thể phải đợi **riêng ảnh đó**. Nếu mọi chức năng đều chờ sự kiện `load` của toàn trang, người dùng có thể bị giữ lại không cần thiết trên kết nối chậm.

Trình duyệt cung cấp những **mốc tải tài liệu** có mục đích khác nhau:

- **`document.readyState`**: trạng thái hiện tại của tài liệu, thường lần lượt `loading`, `interactive`, `complete`.
- **`readystatechange`**: sự kiện khi `readyState` chuyển trạng thái.
- **`DOMContentLoaded`**: mốc HTML ban đầu đã parse xong và những script cần chạy sau parsing, như script `defer` và module không `async`, đã được xử lý theo quy tắc.
- **`window.load`**: mốc tải trang ban đầu kết thúc đối với những tài nguyên phụ thuộc được tính đến, chẳng hạn ảnh tải thông thường, CSS, script và iframe; **không phải mọi yêu cầu mạng có thể xảy ra trong tương lai**.

Bài thuộc chương **DOM và trạng thái tài liệu** trong module **WEB_HTML**. Trọng tâm là hiểu cách trình duyệt phân tích tài liệu, tạo DOM, thực thi script và tải tài nguyên để thiết kế nội dung HTML **đúng ngữ nghĩa, dễ tiếp cận và vẫn dùng được khi tải chậm hoặc gặp lỗi**.

Sau bài học, bạn có thể:

1. Phân biệt `DOMContentLoaded` với `load` và ba giá trị `document.readyState`.
2. Giải thích tác động của script đồng bộ, `defer`, `async` và `type="module"` lên tiến trình tải.
3. Hiểu vì sao stylesheet có thể làm `DOMContentLoaded` đến muộn **gián tiếp**.
4. Chọn đúng mốc để khởi tạo nút, biểu mẫu, ảnh hoặc nội dung được thêm động.
5. Viết hàm khởi tạo không bỏ lỡ mốc khi script chạy sau `DOMContentLoaded`.
6. Phân biệt lần tải tài liệu với lần quay lại bằng back/forward cache và cập nhật DOM sau tải.
7. Kiểm tra các mốc qua Console, Network, Performance và Navigation Timing API.

## 1. Bốn khái niệm không nên đánh đồng

Một trang web có thể trải qua nhiều giai đoạn:

```text
Bắt đầu nhận và parse HTML
            |
            v
DOM đang được tạo dần
            |
            v
HTML parse xong
document.readyState = "interactive"
            |
            v
Chạy các deferred/module scripts cần hoàn thành
            |
            v
DOMContentLoaded
            |
            v
Hoàn thành những tài nguyên tính vào tải trang
document.readyState = "complete"
            |
            v
window.load
            |
            v
Trang còn có thể tải thêm dữ liệu/ảnh lazy sau đó
```

Sơ đồ là **thứ tự khái niệm cho một lần tải trang thông thường**, không phải cam kết về thời gian tuyệt đối. Trình duyệt có thể tải CSS, script và ảnh **song song** với parsing, chứ không chỉ tải chúng sau `DOMContentLoaded`.

| Mốc | Câu hỏi chính | Có chắc ảnh đã tải hết? |
| --- | --- | --- |
| `readyState = "loading"` | HTML parser còn đang làm việc? | Không. |
| `readyState = "interactive"` | Parser đã hoàn tất cây HTML ban đầu? | Không. |
| `DOMContentLoaded` | DOM ban đầu và script trì hoãn cần chạy đã sẵn sàng? | Không. |
| `readyState = "complete"` | Tài liệu và nhóm tài nguyên cần tính cho tải trang đã kết thúc? | Không bảo đảm mọi ảnh lazy hoặc yêu cầu mạng về sau. |
| `window.load` | Lần tải trang ban đầu hoàn thành đối với những tài nguyên được tính? | Không với lazy-loaded và tài nguyên phát sinh sau. |

Điểm quan trọng nhất: **“DOM sẵn sàng” không đồng nghĩa “mọi hình ảnh sẵn sàng”**, còn “`load` đã xảy ra” không đồng nghĩa ứng dụng sẽ không tải gì thêm.

## 2. `document.readyState` có ba giá trị

Thuộc tính chỉ đọc `document.readyState` cho biết trạng thái tải hiện tại của `Document`:

```javascript
console.log(document.readyState);
// "loading", "interactive" hoặc "complete"
```

Ý nghĩa:

| Giá trị | Ý nghĩa chính | Trường hợp thường gặp |
| --- | --- | --- |
| `"loading"` | Parser còn đang xây dựng tài liệu HTML ban đầu. | Script đồng bộ trong `<head>` khi phần `body` chưa parse xong. |
| `"interactive"` | Parser đã hoàn tất; tài liệu đã có cấu trúc DOM ban đầu. | Trong giai đoạn thực thi script `defer`/module trước `DOMContentLoaded`. |
| `"complete"` | Tài liệu và các tài nguyên cần đợi cho tải trang đã hoàn thành về mặt mốc `readyState`. | Gần thời điểm `window.load`, hoặc sau đó. |

`readyState` là **trạng thái hiện tại**, không phải một sự kiện. Khi chương trình đọc được `"interactive"`, điều đó **không chứng minh rằng `DOMContentLoaded` đã được phát**: state có thể chuyển sang interactive **trước** khi script defer/module chạy xong.

Đồng thời, `readyState === "complete"` không bảo đảm mọi tính năng của một ứng dụng có dữ liệu đến từ API riêng đã sẵn sàng; `fetch()` được gọi sau tải trang có thể còn chạy.

## 3. `readystatechange`: theo dõi việc chuyển trạng thái

Khi `document.readyState` thay đổi, `document` phát sự kiện `readystatechange`.

Ví dụ:

```html
<script>
  console.log("Ban đầu:", document.readyState);

  document.addEventListener("readystatechange", () => {
    console.log("Trạng thái mới:", document.readyState);
  });
</script>
```

Khi script được đặt sớm trong tài liệu, bạn có thể thấy log chuyển qua `interactive` rồi `complete`. Nếu đặt listener **quá muộn**, bạn có thể không thấy các chuyển trạng thái đã xảy ra.

Cần nhớ:

- Listener gắn vào **`document`**.
- `readystatechange` thông báo **state đổi**, không có nghĩa từng tài nguyên đã tải thành công.
- Sự kiện không phải cách tốt nhất để đợi một ảnh riêng hoặc request API riêng.
- Nếu chỉ cần tương tác sau khi DOM ban đầu sẵn sàng, mẫu xử lý `DOMContentLoaded`/`readyState` thường đơn giản hơn.

Ví dụ đọc trạng thái mà không cần chờ chuyển trạng thái:

```javascript
if (document.readyState === "complete") {
  console.log("Trang đã đạt mốc complete.");
}
```

Một phép kiểm tra trạng thái trả lời **tình trạng lúc này**, không tự kích hoạt callback trong tương lai.

## 4. `DOMContentLoaded` đánh dấu điều gì?

Sự kiện **`DOMContentLoaded`** được phát trên `document` khi:

1. **HTML ban đầu đã được phân tích thành DOM**.
2. Những script được lên lịch chạy sau parsing và cần hoàn tất trước mốc này — như classic script có `defer` và script `type="module"` không `async` — đã được tải và thực thi theo quy tắc.

Ví dụ:

```javascript
document.addEventListener("DOMContentLoaded", () => {
  const button = document.querySelector("#hien-dap-an");
  console.log("Nút đã có trong DOM:", Boolean(button));
});
```

Sự kiện này thích hợp để:

- Tìm các phần tử đã có trong HTML ban đầu.
- Gắn listener cho nút, điều khiển biểu mẫu và vùng mở rộng.
- Khởi tạo hành vi nâng cấp (*progressive enhancement*) sau khi có DOM.
- Đọc hoặc chỉnh cấu trúc nội dung mà không cần kích thước ảnh đã tải.

`DOMContentLoaded` **không đợi**:

- Ảnh tải thông thường hoàn thành.
- Iframe tải xong.
- Script `async` hoàn tất.
- Mọi yêu cầu `fetch()` do ứng dụng tạo.
- Các tài nguyên lazy-load xuất hiện sau đó.

**Ngoại lệ cần hiểu đúng:** Stylesheet không trực tiếp là điều kiện riêng mà `DOMContentLoaded` luôn phải chờ, nhưng CSS có thể làm **script trì hoãn hoặc script đồng bộ** phải chờ, nên gián tiếp làm mốc `DOMContentLoaded` đến muộn. Phần 12 giải thích kỹ hơn.

## 5. `window.load` đánh dấu điều gì?

Sự kiện **`load` của `window`** được phát khi quá trình tải trang ban đầu và những tài nguyên phụ thuộc thuộc diện phải chờ đã hoàn tất, bao gồm nhiều trường hợp:

- Stylesheet.
- Script thông thường, `defer`, `async` và module liên quan.
- Ảnh được tải theo cách thông thường.
- Nội dung iframe và những tài nguyên liên quan theo quy tắc tải.

Ví dụ:

```javascript
window.addEventListener("load", () => {
  console.log("Mốc load của trang đã xảy ra.");
});
```

`load` thích hợp hơn `DOMContentLoaded` nếu công việc thật sự cần **các tài nguyên thuộc diện tải trang đã hoàn tất**. Tuy nhiên, cần hiểu hai giới hạn:

1. **Hoàn tất tải** không đồng nghĩa **tải thành công từng tài nguyên**. Một ảnh lỗi có thể đã kết thúc quá trình tải theo nghĩa đợi của trang.
2. `load` **không đợi mọi thứ vĩnh viễn**: ảnh hoặc iframe `loading="lazy"` không nằm trong điều kiện đợi thông thường; dữ liệu API, dynamic import hoặc nội dung được tải sau có thể vẫn tiếp tục.

Không nên lấy `window.load` làm điều kiện để bật các chức năng cơ bản như nút gửi form, menu điều hướng hoặc hiển thị chữ đã có trong HTML.

## 6. Thứ tự quan trọng trên một lần tải tài liệu

Một mô hình thời gian đơn giản:

```text
HTML parsing bắt đầu
   |
   |  parser có thể gặp script đồng bộ và chờ script
   |
   +--> readyState "interactive"
   |
   |  deferred scripts / module scripts thích hợp chạy
   |
   +--> DOMContentLoaded
   |
   |  chờ những tài nguyên còn được tính vào tải trang
   |
   +--> readyState "complete"
   |
   +--> window.load
```

Thông thường:

- `loading → interactive → complete` theo tiến trình của tài liệu.
- `DOMContentLoaded` đến **sau bước parsing** và những script trì hoãn liên quan.
- `window.load` đến **sau `DOMContentLoaded`** trong lần tải bình thường.
- `readystatechange` phản ánh việc state thay đổi ở các mốc tương ứng.

**Không nên điền sẵn một số mili-giây cụ thể** cho từng mốc: mạng, bộ nhớ đệm, kích thước tài liệu, công việc CPU và trình duyệt có thể làm thời điểm chênh lệch lớn.

Cũng không nên suy ra các mốc có độ trễ cố định. Nếu mọi tài nguyên đã sẵn trong cache, `load` có thể đến rất gần `DOMContentLoaded`; nếu ảnh lớn tải chậm, hai mốc có thể cách xa nhau.

## 7. Listener của hai sự kiện nên gắn ở đâu?

Hai cách phổ biến:

```javascript
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOM ban đầu và script cần đợi đã sẵn sàng.");
});

window.addEventListener("load", () => {
  console.log("Mốc load của toàn trang.");
});
```

| Sự kiện | Đối tượng nên lắng nghe | Ghi nhớ |
| --- | --- | --- |
| `DOMContentLoaded` | `document` | Liên quan DOM ban đầu. |
| `readystatechange` | `document` | Theo dõi `document.readyState`. |
| `load` của trang | `window` | Liên quan toàn trang ban đầu. |
| `load` của ảnh | Chính phần tử `<img>` | Liên quan một ảnh cụ thể, không phải toàn trang. |
| `pageshow` | `window` | Hữu ích khi quay lại trang qua history/BFCache. |

`DOMContentLoaded` và `window.load` không phải những sự kiện có thể hủy để ngăn việc trình duyệt đạt mốc tải. Việc gọi `preventDefault()` trong listener không phải chiến lược “kéo dài thời gian tải”.

Hạn chế dùng:

```javascript
window.onload = () => {
  console.log("Một handler load");
};
```

Cách gán `window.onload` **thay thế** handler đã được gán trước đó trên cùng thuộc tính. `addEventListener()` cho phép nhiều thành phần đăng ký listener độc lập dễ bảo trì hơn.

## 8. Script đồng bộ trong `<head>` có thể chặn parser

Một classic script không có `async` hoặc `defer`, khi được parser gặp, thường phải được thực thi theo cơ chế **parser-blocking** trước khi parser tiếp tục.

Ví dụ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Script ở đầu trang</title>

  <script>
    console.log(document.querySelector("#nut-xem"));
    // null: phần tử trong body phía dưới chưa được parser tạo.
  </script>
</head>
<body>
  <button id="nut-xem" type="button">Xem nội dung</button>
</body>
</html>
```

Tại thời điểm script đồng bộ trong `head` chạy, DOM **mới được xây một phần**. Script có thể tìm những phần tử đã xuất hiện **trước nó**, nhưng không thể mặc định tìm thấy các nút mà parser chưa đi tới.

Đây là một lý do thường dùng:

- `DOMContentLoaded`.
- `<script defer src="...">` với classic external script.
- `<script type="module" src="...">` khi phù hợp.
- Đặt classic script cuối `body`.

**Không nên giải quyết lỗi “querySelector trả null” bằng cách đợi toàn bộ ảnh và iframe qua `window.load`** nếu điều duy nhất thiếu là phần tử HTML chưa được parse.

## 9. `defer` của classic external script

Một classic external script có `defer` được tải song song trong khi parser tiếp tục, rồi thực thi **sau khi tài liệu parse xong** và **trước `DOMContentLoaded`** theo quy tắc.

Ví dụ:

```html
<head>
  <script src="/js/dieu-khien-bai-hoc.js" defer></script>
</head>
<body>
  <button id="xem-dap-an" type="button">Xem đáp án</button>
</body>
```

Trong `/js/dieu-khien-bai-hoc.js` có thể viết:

```javascript
const button = document.querySelector("#xem-dap-an");

button.addEventListener("click", () => {
  console.log("Người học muốn xem đáp án.");
});
```

Vì script defer của tài liệu ban đầu chạy sau parsing, nút từ markup ban đầu đã có trong DOM khi script thực thi. `DOMContentLoaded` sẽ chờ script defer phù hợp hoàn tất.

Những lưu ý:

- `defer` có ý nghĩa với **classic external scripts** có `src`; không trông chờ nó có tác dụng tương đương trên classic script inline.
- Các classic deferred scripts của tài liệu có quy tắc giữ thứ tự so với nhau.
- Script defer không cần tự đợi `DOMContentLoaded` chỉ để truy vấn phần tử có sẵn trong tài liệu ban đầu.
- Script defer **có thể chờ stylesheet thích hợp** được tải, khiến `DOMContentLoaded` đến muộn gián tiếp.

Nếu script tải thất bại, trình duyệt có thể tiếp tục tiến trình tài liệu theo quy tắc sau lỗi; **sự kiện tải trang vẫn không bảo đảm script nghiệp vụ đã chạy thành công**. HTML nền vì vậy phải hữu ích mà không phụ thuộc hoàn toàn vào file JS.

## 10. Script `async` có thứ tự tải/thực thi khác

Một classic external script có `async` được tải độc lập và thực thi khi sẵn sàng; nó **không bảo đảm** chạy theo thứ tự các script `async` khác hoặc đợi parser hoàn tất.

Ví dụ:

```html
<script src="/js/thong-ke.js" async></script>
<script src="/js/tien-ich.js" async></script>
```

Không được giả định `tien-ich.js` luôn chạy sau `thong-ke.js` hoặc ngược lại chỉ vì thứ tự xuất hiện.

Đối với `DOMContentLoaded`:

- Sự kiện **không chờ script async** tải/thực thi xong.
- Tùy tốc độ tải, một script async **có thể chạy trước hoặc sau** `DOMContentLoaded`.
- Do đó, script async không nên dựa vào giả định “DOM chắc chắn đã sẵn sàng” chỉ nhờ thuộc tính `async`.
- Trong quá trình tải trang ban đầu, script async được tính theo những quy tắc liên quan đến mốc `load`.

Script độc lập như đo lường/thống kê có thể phù hợp với `async`. Với mã điều khiển giao diện cần nút/input từ HTML và quan hệ thứ tự giữa nhiều module, `defer` hoặc mô hình module thường dễ dự đoán hơn.

Nếu một script async cần DOM đã parse, phải **kiểm tra `readyState`** hoặc dùng cơ chế khởi tạo tương đương ở phần sau.

## 11. `type="module"` và thuộc tính `async` của module

Script module trong tài liệu HTML có cách lập lịch riêng. Theo cơ chế thông thường, một module script **không có `async`** được thực thi sau khi tài liệu parse xong theo kiểu trì hoãn, và `DOMContentLoaded` chờ các module script thuộc diện đó.

Ví dụ:

```html
<script type="module" src="/js/bai-hoc.js"></script>
```

Không cần thêm `defer` để đạt hành vi trì hoãn mặc định đó. Nếu module có `async`, quy tắc lập lịch khác:

```html
<script type="module" src="/js/thong-ke-module.js" async></script>
```

Một module `async` được xử lý theo hướng thực thi khi sẵn sàng, không phải cam kết chạy theo thứ tự module không async trước `DOMContentLoaded`.

Chú ý:

1. Module có cơ chế **import, dependency graph và tải tài nguyên** riêng.
2. Không giả định module phải chạy đúng thời điểm đơn giản chỉ từ tốc độ mạng; độ trễ phụ thuộc dependency và mã.
3. `DOMContentLoaded` chờ những module scripts phù hợp trong tài liệu ban đầu, không phải mọi `import()` động phát sinh sau đó.
4. Mã có `await` hoặc tác vụ bất đồng bộ cần phân biệt **việc chạy/evaluate module** với **mọi request khác mà ứng dụng có thể khởi tạo**.
5. Nếu cần đảm bảo module A dùng API từ module B, dùng **`import` tường minh**, không dựa vào một listener tải trang để giải quyết phụ thuộc logic.

## 12. CSS có thể làm `DOMContentLoaded` đến muộn gián tiếp

Câu “`DOMContentLoaded` không đợi stylesheet” cần hiểu đúng. Chính sự kiện `DOMContentLoaded` không đặt điều kiện phải đợi mọi CSS độc lập, **nhưng script có thể phụ thuộc vào stylesheet**, và `DOMContentLoaded` lại phải chờ script trì hoãn.

Ví dụ:

```html
<head>
  <link rel="stylesheet" href="/css/bai-hoc-cham.css">
  <script src="/js/bai-hoc.js" defer></script>
</head>
```

Một kịch bản:

1. HTML parser gặp stylesheet.
2. Trình duyệt tải stylesheet.
3. Script defer có thể phải đợi stylesheet thích hợp trước khi chạy.
4. `DOMContentLoaded` đợi script defer hoàn tất.
5. CSS tải chậm làm mốc `DOMContentLoaded` **đến muộn gián tiếp**.

Tương tự, classic parser-blocking script có thể bị chặn bởi các stylesheet đã được parser xử lý trước đó; việc chờ CSS ảnh hưởng đến thời gian parser hoàn tất.

**Không kết luận rằng mọi stylesheet tải chậm đều chắc chắn giữ `DOMContentLoaded`** trong mọi tài liệu. Cần xem cấu trúc script, vị trí CSS và các quy tắc chặn tương ứng.

Ví dụ tự khảo sát:

```javascript
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOMContentLoaded:", performance.now());
});

window.addEventListener("load", () => {
  console.log("load:", performance.now());
});
```

Thử với stylesheet và script khác nhau, dùng DevTools Network throttling để quan sát **thời điểm thực tế**.

## 13. Tải ảnh thông thường: vì sao `load` thường đến sau?

Xét:

```html
<main>
  <h1>Bài học DOM</h1>
  <p>Hãy đọc phần giải thích trước khi xem hình.</p>

  <img
    id="hinh-dom"
    src="/images/cay-dom-lon.png"
    alt="Sơ đồ các nút của một cây DOM"
    width="900"
    height="600"
  >
</main>
```

Nếu hình lớn và kết nối chậm:

- HTML có thể đã parse xong; `DOMContentLoaded` có thể đã phát.
- Tiêu đề, đoạn văn và `alt` đã có trong DOM để trình duyệt và công nghệ hỗ trợ sử dụng.
- Ảnh có thể **chưa tải xong** tại thời điểm `DOMContentLoaded`.
- Ảnh tải thông thường có thể khiến `window.load` đến muộn hơn.

Đây là lý do ứng dụng không nên trì hoãn **gắn listener nút, kích hoạt form và hiển thị văn bản** chỉ để đợi hình minh họa.

Các thuộc tính `width` và `height` cung cấp thông tin kích thước/gợi ý tỉ lệ cho layout, giúp hạn chế thay đổi bố cục khi ảnh tải sau. `alt` cung cấp mô tả thay thế phù hợp khi ảnh không tải hoặc người dùng không nhìn thấy.

**Lưu ý:** `window.load` diễn tả hoàn tất quá trình tải theo quy tắc, không có nghĩa ảnh đã chắc chắn tải **thành công**. Muốn xác nhận một ảnh riêng sẵn sàng, kiểm tra trạng thái của chính nó.

## 14. `loading="lazy"` không bị `window.load` đợi như ảnh thường

HTML hỗ trợ tải trì hoãn cho ảnh và iframe trong các môi trường phù hợp:

```html
<img
  src="/images/vi-du-cuoi-bai.png"
  alt="Ví dụ hoàn chỉnh ở cuối bài học"
  loading="lazy"
  width="800"
  height="450"
>
```

Với `loading="lazy"`, trình duyệt có thể chờ đến lúc phù hợp mới tải tài nguyên. Những tài nguyên lazy **không nằm trong nhóm mà mốc `load` của toàn trang phải chờ như tải eager thông thường**.

Do đó:

```javascript
window.addEventListener("load", () => {
  // Không được suy: mọi ảnh loading="lazy" đều đã tải xong.
});
```

Nếu một ảnh lazy mới xuất hiện khi người dùng cuộn xuống sau `load`, nó còn có thể bắt đầu tải **sau mốc tải trang**.

Một vài hệ quả:

- Không dùng `window.load` để báo “toàn bộ 200 ảnh trong bài đều sẵn sàng” nếu nhiều ảnh lazy.
- Không dùng `load` để khởi tạo hành vi chỉ cần DOM.
- Nếu tính năng cần một ảnh cụ thể, theo dõi **ảnh đó** bằng sự kiện/thuộc tính/phương thức phù hợp.
- Giữ `alt` và kích thước hợp lý để giao diện có ích trước khi ảnh tải.

Mức độ hỗ trợ và chiến lược tải lazy có thể thay đổi theo môi trường, cấu hình và điều kiện của trình duyệt; không nên dự đoán chính xác thời điểm tải của từng ảnh.

## 15. Iframe và những tài nguyên phụ thuộc

Một `<iframe>` có thể nhúng nội dung khác:

```html
<iframe
  src="/vi-du/cau-truc-trang"
  title="Ví dụ cấu trúc trang HTML"
  width="640"
  height="360"
></iframe>
```

Với iframe tải theo cách thông thường, việc tải của frame có thể là một phần những tài nguyên mà `window.load` của trang cha chờ. Tuy nhiên:

- `DOMContentLoaded` của trang cha **không phải lời hứa** rằng nội dung iframe đã xong.
- `loading="lazy"` có thể thay đổi thời điểm tải frame.
- Một iframe có **tài liệu và sự kiện vòng đời riêng**, không phải chỉ là một đoạn HTML trong DOM của trang cha.
- Chính sách same-origin giới hạn quyền đọc DOM của iframe khác nguồn.
- Một frame có thể tiếp tục thực hiện request hoặc cập nhật giao diện sau sự kiện tải riêng của nó.

Nếu cần biết một iframe cụ thể có đạt mốc load của nó hay chưa, xem xét sự kiện `load` của **chính phần tử iframe** và kiến trúc giao tiếp thích hợp (ví dụ `postMessage` có xác minh nguồn khi cần). Không dùng `window.load` của trang cha như bằng chứng nội dung bên trong iframe đã thực hiện xong mọi nghiệp vụ.

## 16. `fetch()` và dữ liệu API không tự gắn với `DOMContentLoaded`

Một ứng dụng có thể tải dữ liệu bổ sung sau khi DOM sẵn sàng:

```html
<section aria-labelledby="tai-lieu-title">
  <h2 id="tai-lieu-title">Tài liệu bổ sung</h2>
  <p id="tai-lieu-status">Đang chờ dữ liệu bổ sung.</p>
</section>
```

```javascript
document.addEventListener("DOMContentLoaded", async () => {
  const status = document.querySelector("#tai-lieu-status");

  try {
    status.textContent = "Đang tải danh sách tài liệu…";

    const response = await fetch("/api/tai-lieu");
    if (!response.ok) {
      throw new Error("Yêu cầu không thành công.");
    }

    const items = await response.json();

    status.textContent =
      "Đã nhận " + items.length + " mục tài liệu.";
  } catch {
    status.textContent =
      "Không tải được tài liệu bổ sung. Bạn vẫn có thể đọc bài chính.";
  }
});
```

Ví dụ giả định endpoint trả **mảng JSON**. Điểm quan trọng:

- `DOMContentLoaded` không đợi `fetch()` này hoàn thành.
- Listener `async` trả về Promise, nhưng trình duyệt **không mặc định chờ toàn bộ Promise đó trước mốc tải trang**.
- `window.load` cũng không là một cam kết tổng quát rằng mọi request fetch của ứng dụng đã hoàn tất.
- Cần xử lý `response.ok`, lỗi mạng và định dạng dữ liệu theo ứng dụng thực.
- Nội dung chính đã có sẵn trong HTML, nên API thất bại không làm trang thành màn hình trống.

**Không** dùng một sự kiện tải tài liệu làm thay thế cho trạng thái **đang tải/thành công/thất bại** của request API.

## 17. `load` của một ảnh khác `load` của `window`

Nếu tính năng cần biết chính xác **một ảnh** đã tải xong, lắng nghe phần tử ảnh:

```html
<img
  id="anh-vi-du"
  src="/images/bang-html.png"
  alt="Ảnh minh họa một bảng HTML"
  width="700"
  height="400"
>

<p id="ket-qua-anh" role="status"></p>
```

```javascript
const image = document.querySelector("#anh-vi-du");
const status = document.querySelector("#ket-qua-anh");

image.addEventListener("load", () => {
  status.textContent = "Ảnh minh họa đã tải thành công.";
});

image.addEventListener("error", () => {
  status.textContent =
    "Ảnh chưa tải được; hãy đọc mô tả thay thế.";
});
```

`load` trên `<img>` là **sự kiện của phần tử**, không phải `load` của toàn trang. Sự kiện load trên tài nguyên không nổi bọt lên `window` để thay cho sự kiện load của trang.

**Vấn đề có thể xảy ra:** Nếu script chạy muộn, ảnh có thể đã tải thành công hoặc lỗi **trước khi listener được gắn**. Khi cần kết quả ngay cả sau thời điểm đó, phải đọc trạng thái hiện tại hoặc dùng cơ chế phù hợp.

Với nhiều ảnh, thường không cần đặt listener chỉ để hiện một thông báo chung. Hãy chỉ làm việc này khi tính năng thật sự phụ thuộc vào tải/giải mã của ảnh.

## 18. Kiểm tra ảnh đã tải với `complete` và `naturalWidth`

`HTMLImageElement.complete` báo quá trình tải ảnh ở trạng thái đã hoàn tất theo các điều kiện của API, nhưng **cũng có thể là true khi ảnh hỏng**. Vì vậy không thể chỉ dựa vào `complete` để báo thành công.

Ví dụ:

```javascript
const image = document.querySelector("#anh-vi-du");

function renderImageState() {
  if (!image.complete) {
    return;
  }

  if (image.naturalWidth > 0) {
    console.log("Ảnh đã có dữ liệu kích thước tự nhiên.");
  } else {
    console.log("Ảnh có thể tải lỗi hoặc chưa có dữ liệu hợp lệ.");
  }
}

image.addEventListener("load", renderImageState);
image.addEventListener("error", renderImageState);

renderImageState();
```

Điều hữu ích:

- `complete === false`: ảnh chưa hoàn tất.
- `complete === true` **không đủ** để kết luận tải thành công.
- `naturalWidth > 0` là kiểm tra thực dụng cho ảnh thông thường đã tải thành công và có kích thước tự nhiên.
- Với yêu cầu phải có bitmap đã giải mã để vẽ, `image.decode()` trả Promise giúp kiểm soát bước giải mã theo API thích hợp.

Ví dụ giải mã:

```javascript
async function drawAfterDecode(img) {
  try {
    await img.decode();
    console.log("Ảnh đã giải mã, có thể dùng cho thao tác cần ảnh.");
  } catch {
    console.log("Không giải mã được ảnh.");
  }
}
```

Không nên buộc **mọi nội dung văn bản** đợi `decode()` của một hình minh họa không thiết yếu.

## 19. Chọn đúng mốc theo công việc

| Việc cần làm | Mốc/cơ chế thường phù hợp | Lý do |
| --- | --- | --- |
| Gắn click listener cho nút trong HTML ban đầu | DOM sẵn sàng; `defer`/module hoặc `DOMContentLoaded` | Chỉ cần nút đã tồn tại. |
| Điền lời gợi ý cho input có sẵn | DOM sẵn sàng | Không cần đợi ảnh. |
| Khởi tạo accordion trên HTML nền | DOM sẵn sàng | Nội dung đã có, chỉ nâng cấp tương tác. |
| Đo kích thước thực của một ảnh riêng | Theo dõi ảnh đó, `complete`/`naturalWidth` hoặc `decode()` theo nhu cầu | Không cần chờ mọi tài nguyên khác. |
| Làm việc thật sự phụ thuộc nhóm tài nguyên tải trang ban đầu | `window.load` | Cần tài nguyên thuộc diện trang đã hoàn tất. |
| Biết dữ liệu API `fetch()` đã tới | `await fetch()` và xử lý kết quả | Sự kiện tải document không đại diện cho API. |
| Dùng lại trạng thái khi quay lại trang bằng BFCache | `pageshow` và `event.persisted` | Không parse/tải lại document như ban đầu. |
| Xử lý widget được chèn sau khi trang đã tải | Hàm khởi tạo sau chèn hoặc event delegation | `DOMContentLoaded` không phát lại. |
| Biết font thực sự sẵn cho tính toán kiểu chữ | `document.fonts.ready` khi phù hợp | Không suy từ DOM sẵn sàng. |

**Không có một sự kiện duy nhất hợp lý cho mọi nhu cầu.** Chọn sự kiện gần nhất với **điều kiện mà tính năng thực sự cần**.

## 20. Mẫu khởi tạo an toàn khi script chạy muộn

Sai lầm thường gặp:

```javascript
document.addEventListener("DOMContentLoaded", () => {
  initPage();
});
```

Mẫu trên ổn với một script được thực thi **trước** khi sự kiện phát. Nhưng nếu script được tải bằng `async`, được thêm động hoặc được chạy sau một `await`, có thể sự kiện **đã phát xong**. Listener mới được thêm **không nhận lại sự kiện cũ**.

Mẫu bền vững:

```javascript
function initPage() {
  const button = document.querySelector("#hien-dap-an");

  if (!button) {
    return;
  }

  button.addEventListener("click", () => {
    console.log("Yêu cầu hiển thị đáp án.");
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initPage, {
    once: true
  });
} else {
  initPage();
}
```

Vì sao hoạt động:

1. Nếu parser còn đang chạy, đợi `DOMContentLoaded`.
2. Nếu đã tới `interactive` hoặc `complete`, DOM ban đầu đã parse xong nên khởi tạo ngay.
3. Không đợi ảnh tải xong một cách không cần thiết.
4. `{ once: true }` tránh chạy listener này nhiều lần dù bản chất `DOMContentLoaded` của một document chỉ phát một lần.

**Lưu ý về phụ thuộc:** Nếu `initPage()` phải dùng một biến do **script defer/module khác** tạo, trạng thái `interactive` có thể xuất hiện **trước script đó chạy xong**. Khi đó hãy giải quyết phụ thuộc bằng thứ tự script, module `import` hoặc một cơ chế sẵn sàng tường minh, thay vì nghĩ `interactive` tương đương “mọi script khởi tạo đã xong”.

### Có lỗi race giữa `if` và `addEventListener()` không?

Không trong cùng một lượt thực thi JavaScript đồng bộ theo cơ chế **run-to-completion**: trình duyệt không chen một `DOMContentLoaded` vào giữa câu lệnh `if` và lệnh đăng ký listener của cùng lượt chạy để làm bạn bỏ lỡ sự kiện.

Nếu bản thân logic có `await` **giữa** kiểm tra và đăng ký, phải đánh giá lại; ví dụ an toàn ở trên không làm điều đó.

## 21. Đặt classic script cuối `body`

Với một trang HTML không phức tạp, đặt script cuối `body` là cách đơn giản để các nút phía trên đã được parse:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ nút</title>
</head>
<body>
  <main>
    <h1>Ví dụ DOM</h1>
    <button id="hien-dap-an" type="button">
      Hiện đáp án
    </button>
    <p id="dap-an" hidden>Thẻ a với href tạo liên kết.</p>
  </main>

  <script>
    const button = document.querySelector("#hien-dap-an");
    const answer = document.querySelector("#dap-an");

    button.addEventListener("click", () => {
      answer.hidden = !answer.hidden;
    });
  </script>
</body>
</html>
```

Script ở cuối trang **không nhất thiết phải đợi `DOMContentLoaded`** để truy vấn những nút đã xuất hiện trước nó. Nhưng nó có thể chạy **trước sự kiện** này, vì parser chưa hoàn toàn đến cuối tài liệu hoặc còn script trì hoãn khác.

Nếu file script trở nên lớn hoặc có phụ thuộc, `defer` hoặc module giúp tách mã ra khỏi markup. Với tính năng chỉ mở/đóng một đoạn giải thích, cân nhắc `<details>`/`<summary>` để có HTML native không cần script.

## 22. Dùng `defer` ở `head` cho giao diện rõ ràng

Ví dụ hướng thường gặp:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đọc tài liệu HTML</title>
  <script src="/js/hoc-html.js" defer></script>
</head>
<body>
  <main>
    <h1>Học HTML</h1>
    <button id="nut-gioi-thieu" type="button">
      Xem giới thiệu
    </button>
    <p id="gioi-thieu" hidden>
      HTML mô tả cấu trúc và ý nghĩa nội dung.
    </p>
  </main>
</body>
</html>
```

File `/js/hoc-html.js`:

```javascript
const button = document.querySelector("#nut-gioi-thieu");
const intro = document.querySelector("#gioi-thieu");

button.addEventListener("click", () => {
  intro.hidden = !intro.hidden;
});
```

Ưu điểm:

- Script không chặn parser theo kiểu classic đồng bộ thông thường.
- Các phần tử trong HTML ban đầu đã có khi script thực thi.
- `DOMContentLoaded` đến sau khi script defer hoàn thành.
- Nội dung cốt lõi đã tồn tại từ HTML.

**Giới hạn:** Nếu file JS lỗi, nút “Xem giới thiệu” không hoạt động nhưng nội dung lại đang `hidden`. Với nội dung thiết yếu, cần thiết kế HTML nền khác, chẳng hạn `<details>`, hoặc chỉ ẩn nội dung **sau khi** JS đã khởi tạo thành công.

## 23. Mô hình nâng cấp không làm mất nội dung khi script lỗi

Nếu nội dung hướng dẫn quan trọng, hãy bắt đầu bằng HTML native:

```html
<details>
  <summary>Hướng dẫn nộp bài</summary>
  <p>Kiểm tra tên, email và câu trả lời trước khi gửi.</p>
</details>
```

Không cần chờ `DOMContentLoaded` mới cho người dùng đọc và mở nội dung. JavaScript sau đó chỉ dùng để bổ sung các tiện ích không thiết yếu.

Nếu cần giao diện tùy biến dùng nút và panel, nên để **panel hiển thị trong HTML nền** và chỉ chuyển sang trạng thái điều khiển bằng JavaScript **sau khi mã sẵn sàng**:

```html
<button id="nut-help" type="button" hidden>
  Hiện/ẩn hướng dẫn
</button>

<div id="help">
  <h2>Hướng dẫn</h2>
  <p>Nhập các trường bắt buộc trước khi gửi.</p>
</div>

<script defer src="/js/help.js"></script>
```

`/js/help.js`:

```javascript
const button = document.querySelector("#nut-help");
const panel = document.querySelector("#help");

button.setAttribute("aria-controls", "help");
button.setAttribute("aria-expanded", "false");

button.addEventListener("click", () => {
  const nextExpanded =
    button.getAttribute("aria-expanded") !== "true";

  button.setAttribute("aria-expanded", String(nextExpanded));
  panel.hidden = !nextExpanded;
});

panel.hidden = true;
button.hidden = false;
```

Đây là bản nâng cấp minh họa: khi script không chạy, nội dung vẫn đọc được và nút không hoạt động cũng không xuất hiện; khi script thành công, nút có cơ chế ẩn/hiện đầy đủ. Khi triển khai thực, kiểm tra focus, tên, trạng thái ARIA và thứ tự thao tác bằng bàn phím.

## 24. Script tải động và `import()` có thể đến sau mốc sẵn sàng

Ví dụ:

```javascript
const script = document.createElement("script");
script.src = "/js/tien-ich.js";
document.head.append(script);
```

Script được thêm động có vòng đời tải/thực thi khác script có sẵn trong HTML nguồn ban đầu. Mã trong nó **có thể chạy sau** `DOMContentLoaded`, vì thế không nên chỉ đăng ký listener một lần rồi chờ sự kiện đã qua.

Với module được nhập động:

```javascript
async function startFeature() {
  const feature = await import("/js/feature.js");
  feature.init();
}
```

Nếu `feature.init()` cần DOM, hãy đảm bảo **DOM đã có** trước khi gọi, bằng mẫu readiness hoặc bằng hợp đồng của phần được gọi. `import()` không tự làm `DOMContentLoaded` chạy lại.

Một anti-pattern khác:

```javascript
await fetch("/api/config");

// Nếu DOMContentLoaded đã xảy ra trong lúc chờ fetch,
// listener đăng ký sau đây sẽ không nhận lại sự kiện.
document.addEventListener("DOMContentLoaded", initPage);
```

Cách sửa là gọi một hàm kiểm tra readiness sau `await`, hoặc tổ chức phụ thuộc để init sau khi cả **DOM** và **config** đã sẵn sàng:

```javascript
async function start() {
  const response = await fetch("/api/config");
  if (!response.ok) throw new Error("Không tải được config.");

  const config = await response.json();

  const init = () => {
    const main = document.querySelector("main");
    if (main) main.dataset.mode = config.mode || "default";
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, {
      once: true
    });
  } else {
    init();
  }
}
```

Ví dụ này cần **gọi `start()` và xử lý lỗi Promise** ở nơi sử dụng. Không nên để một lỗi tải config khiến giao diện chính biến mất; thông tin cốt lõi vẫn ở HTML nền.

## 25. Quay lại trang bằng back/forward cache (BFCache)

Không phải mọi lần người dùng nhìn lại một trang đều tạo **Document mới rồi parse HTML từ đầu**. Trình duyệt có thể khôi phục một trang đã được giữ trong **back/forward cache (BFCache)**, bao gồm DOM và một phần trạng thái JavaScript.

Khi khôi phục từ BFCache:

- Không cần parse lại HTML như một lần navigation mới thông thường.
- `DOMContentLoaded` và `window.load` của document đó **không phát lại** chỉ vì khôi phục từ cache.
- `pageshow` có thể phát khi trang được hiển thị/khôi phục trong luồng điều hướng.
- `event.persisted === true` chỉ ra lần hiển thị này đến từ trạng thái trang được lưu lại theo cơ chế cache phù hợp.

Ví dụ:

```javascript
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    console.log("Trang được khôi phục từ BFCache.");

    // Nếu dữ liệu có thời hạn, hãy đánh giá có cần tải lại.
    // Không xóa trạng thái form mà người dùng đang nhập
    // chỉ vì pageshow xảy ra.
  }
});
```

Trong lần tải đầu, `pageshow` thường đến **sau `load`**. Với BFCache, `pageshow` hữu ích để **làm mới những thông tin có thể đã cũ**, nhưng không nên tái gắn tất cả listener khởi tạo nếu chúng vẫn còn trong DOM/JS được khôi phục.

Nếu trình duyệt **không dùng BFCache** cho điều hướng quay lại, nó có thể tạo/tải lại document theo luồng khác. Vì thế, tránh quy tắc cứng rằng “Back luôn không phát load” hoặc “Back luôn phát load”: cần biết **có khôi phục BFCache hay không**.

## 26. `pageshow` không phải `visibilitychange`

Tên sự kiện có thể gây hiểu nhầm:

- `pageshow` liên quan một trang được hiển thị trong một số luồng điều hướng/khôi phục, **không đơn thuần là mỗi lần người dùng chuyển tab quay lại**.
- `visibilitychange` phản ánh thay đổi trạng thái nhìn thấy của document, chẳng hạn tab bị ẩn hoặc hiện.
- `DOMContentLoaded`/`load` liên quan **vòng đời tải ban đầu** của document.
- Sự kiện thao tác `click`/`submit` liên quan **tương tác** của người dùng, không phải tải trang.

Ví dụ:

```javascript
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    console.log("Document hiện ở trạng thái visible.");
  }
});
```

Không dùng `DOMContentLoaded` để “phát hiện người dùng vừa quay lại tab”, vì khi đổi tab, DOM không cần được parse lại.

Nếu ứng dụng có bộ đếm thời gian, dữ liệu hay trạng thái thời gian thực, hãy chọn sự kiện theo **điều kiện nghiệp vụ**. Một bài đọc HTML tĩnh thường không cần làm gì cả khi tab chỉ được đổi sang visible.

## 27. Chèn nội dung sau tải không làm `DOMContentLoaded` chạy lại

Một trang có thể cập nhật DOM lâu sau khi cả `DOMContentLoaded` và `load` đã diễn ra:

```html
<ul id="danh-sach-bai">
  <li>Giới thiệu HTML</li>
</ul>

<button type="button" id="them-bai">
  Thêm bài
</button>
```

```javascript
const list = document.querySelector("#danh-sach-bai");
const addButton = document.querySelector("#them-bai");

addButton.addEventListener("click", () => {
  const item = document.createElement("li");
  item.textContent = "Các mốc tải tài liệu";
  list.append(item);
});
```

Đây là **cập nhật DOM sau tải**. Nó không tạo một document mới, không chạy lại HTML document parser từ đầu và **không phát lại `DOMContentLoaded`**.

Nếu chèn thêm nút có tương tác sau tải, bạn cần:

- Gắn listener cho nút mới **sau khi tạo**.
- Hoặc dùng event delegation trên container phù hợp.
- Giữ tên nút, label, focus và thứ tự DOM dễ tiếp cận.
- Thông báo thay đổi quan trọng theo cách phù hợp khi cần, không phụ thuộc mốc tải tài liệu.

Không đặt logic “khởi tạo mọi nút của toàn trang” chỉ trong `DOMContentLoaded` rồi mặc định nó cũng xử lý các nút sinh ra **sau này**.

## 28. Event delegation cho danh sách cập nhật động

Một cách tránh gắn listener lại cho từng nút mới là để container xử lý những sự kiện phù hợp:

```html
<ul id="bai-tap">
  <li>
    <button type="button" data-id="html-01">
      Mở bài HTML cơ bản
    </button>
  </li>
</ul>
```

```javascript
const list = document.querySelector("#bai-tap");

list.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-id]");

  if (!button || !list.contains(button)) {
    return;
  }

  console.log("Người học chọn:", button.dataset.id);
});
```

Khi thêm nút mới bên trong `#bai-tap` bằng DOM API, listener trên `list` có thể nhận click nổi bọt từ nút mới mà không cần đợi `DOMContentLoaded` thêm một lần.

Những giới hạn:

- Chỉ có hiệu quả với sự kiện có đường truyền phù hợp; không phải mọi sự kiện đều nổi bọt giống click.
- Chú ý `event.target` có thể là phần tử con của nút.
- Đối với Shadow DOM hoặc các boundary khác, cần hiểu **event retargeting** và đường truyền sự kiện.
- Bảo đảm nút mới vẫn là HTML tương tác native, không chỉ là `<span onclick>`.

Event delegation là **cách tổ chức listener**, không phải một “mốc tải” mới.

## 29. DOM sẵn sàng không đồng nghĩa giao diện đã vẽ ổn định

`DOMContentLoaded` trả lời câu hỏi về **DOM/parser và script cần đợi**. Nó **không khẳng định**:

- Trình duyệt đã vẽ pixel của toàn trang.
- Mọi ảnh đã giải mã và có kích thước thực.
- Tất cả font web đã sẵn sàng.
- Layout sẽ không còn thay đổi.
- Người dùng đã nhìn thấy nội dung.
- Trang đã phản hồi nhanh với mọi thao tác.

`window.load` cũng không phải một chỉ số hoàn chỉnh cho **trải nghiệm hiển thị hoặc khả năng tương tác**.

Các khái niệm khác có thể liên quan tùy bài toán:

| Khái niệm | Mục đích |
| --- | --- |
| `requestAnimationFrame()` | Lập lịch callback gần một lượt cập nhật hình ảnh; không đợi toàn bộ mạng. |
| `document.fonts.ready` | Theo dõi quá trình sẵn sàng của tập font liên quan ở thời điểm đó. |
| `PerformanceNavigationTiming` | Đọc các mốc thời gian navigation/DOMContentLoaded/load. |
| First Contentful Paint / Largest Contentful Paint | Các chỉ số hiển thị nội dung, khác DCL/load. |
| Trạng thái ứng dụng | Cho biết dữ liệu nghiệp vụ đã tải/kiểm tra/ghi thành công hay chưa. |

Không chờ mọi mốc chỉ để sửa văn bản của một `<p>`. Ngược lại, khi thao tác yêu cầu đo đạc canvas/font/ảnh, cần chọn **tín hiệu liên quan trực tiếp** đến tài nguyên đó.

## 30. Font web và `document.fonts.ready`

Ví dụ một trang dùng phông chữ tải qua CSS:

```html
<link rel="stylesheet" href="/css/font-hoc-lieu.css">

<h1 id="title">Học HTML có ngữ nghĩa</h1>
```

Nếu tính năng đo chiều rộng chữ cần font sẵn sàng, có thể cân nhắc:

```javascript
async function measureTitle() {
  await document.fonts.ready;

  const title = document.querySelector("#title");
  console.log(title.getBoundingClientRect().width);
}
```

`document.fonts.ready` là tín hiệu liên quan tới **FontFaceSet** và các font đang được dùng theo cơ chế tương ứng, không phải tên khác của `DOMContentLoaded` hay `window.load`.

Cẩn thận:

- Đã có DOM không đảm bảo font web đã sẵn.
- Đã có `window.load` không nên bị diễn giải thành lời hứa mọi phép đo trong ứng dụng sẽ không đổi nữa.
- Resize, nội dung động, thay CSS và tải thêm font sau đó vẫn có thể làm layout thay đổi.
- Nếu không cần số đo chính xác dựa trên font, đừng giữ nội dung văn bản ẩn chỉ để chờ lời hứa font.

Đối với học liệu, **văn bản và ngữ nghĩa phải hiển thị được bằng font dự phòng** khi font web chưa tải hoặc lỗi.

## 31. Đo mốc bằng `PerformanceNavigationTiming`

DevTools Performance và Navigation Timing API giúp đọc những **mốc thời gian của một lần điều hướng**.

Ví dụ:

```javascript
const [navigation] =
  performance.getEntriesByType("navigation");

if (navigation) {
  console.table({
    domInteractive: navigation.domInteractive,
    domContentLoadedStart:
      navigation.domContentLoadedEventStart,
    domContentLoadedEnd:
      navigation.domContentLoadedEventEnd,
    domComplete: navigation.domComplete,
    loadStart: navigation.loadEventStart,
    loadEnd: navigation.loadEventEnd
  });
}
```

Các giá trị thường tính bằng **mili-giây tương đối với `performance.timeOrigin`** của navigation entry, không phải thời điểm đồng hồ lịch như `Date.now()`.

| Thuộc tính | Mốc diễn giải |
| --- | --- |
| `domInteractive` | Gần lúc `readyState` chuyển sang `interactive`. |
| `domContentLoadedEventStart` | Ngay trước khi event `DOMContentLoaded` bắt đầu được xử lý. |
| `domContentLoadedEventEnd` | Ngay sau phần xử lý sự kiện `DOMContentLoaded` hoàn tất. |
| `domComplete` | Gần lúc `readyState` chuyển sang `complete`. |
| `loadEventStart` | Ngay trước event `window.load`. |
| `loadEventEnd` | Ngay sau xử lý event `window.load` hoàn tất. |

Nếu đọc **trước khi một mốc xảy ra**, trường thời gian liên quan có thể chưa có giá trị hữu ích. Hãy đo sau mốc cần quan sát hoặc kiểm tra state trước khi diễn giải số.

**Không nhầm `domInteractive` với “Time to Interactive” của người dùng.** DOM đã xây xong không đồng nghĩa main thread rảnh, script không nặng hay nút phản hồi nhanh.

Các timestamp không tự giải thích nguyên nhân chậm. Muốn hiểu nguyên nhân, kết hợp Network waterfall, script timing và Performance panel.

## 32. Thí nghiệm tổng hợp: log sự kiện và trạng thái

Trang sau cho phép thử thứ tự `readystatechange`, `DOMContentLoaded` và `load` trên một lần tải. Bạn có thể lưu nó thành trang thử nghiệm và mở trong trình duyệt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử các mốc tải HTML</title>

  <script>
    const logs = [];

    function logMilestone(name) {
      const line = {
        name,
        readyState: document.readyState,
        timeMs: Math.round(performance.now())
      };

      logs.push(line);
      console.log(line);
    }

    logMilestone("inline script trong head");

    document.addEventListener("readystatechange", () => {
      logMilestone("readystatechange");
    });

    document.addEventListener("DOMContentLoaded", () => {
      logMilestone("DOMContentLoaded");
      document.querySelector("#ket-qua").textContent =
        "DOM ban đầu đã sẵn sàng.";
    });

    window.addEventListener("load", () => {
      logMilestone("window.load");
      console.table(logs);
    });
  </script>
</head>
<body>
  <main>
    <h1>Quan sát mốc tải</h1>

    <p id="ket-qua">Trang có thể đọc ngay cả khi script không chạy.</p>

    <img
      src="/images/so-do-dom.png"
      alt="Sơ đồ cây DOM minh họa quan hệ các phần tử"
      width="640"
      height="360"
    >
  </main>
</body>
</html>
```

Trang có ảnh `/images/so-do-dom.png` chỉ để minh họa trường hợp tải tài nguyên; **nếu đường dẫn ảnh không tồn tại, sự kiện lỗi của ảnh có thể xảy ra nhưng `window.load` vẫn có thể phát khi các điều kiện tải kết thúc**.

Kết quả log hợp lý thường có:

1. Inline script trong `head` lúc `readyState = "loading"`.
2. `readystatechange` khi state thành `interactive`.
3. `DOMContentLoaded` sau parsing/script cần đợi.
4. `readystatechange` khi state thành `complete`.
5. `window.load`.

Tùy trình duyệt và tài nguyên, các mốc có thể rất gần nhau. Không suy ra thời gian tải ảnh chỉ bằng một con số chênh lệch nếu trang có những tài nguyên khác đang tải.

### Để kiểm tra ảnh chậm

Phục vụ một tệp ảnh **tồn tại thật** và dùng Network throttling. Đừng cố làm thí nghiệm bằng một URL luôn lỗi rồi coi thời gian lỗi đó là thời gian tải thành công.

## 33. Bài thí nghiệm với script `defer`, `async` và CSS

Tạo một trang thử nghiệm về mặt ý tưởng:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thử script timing</title>

  <link rel="stylesheet" href="/css/slow.css">

  <script src="/js/defer-a.js" defer></script>
  <script src="/js/defer-b.js" defer></script>
  <script src="/js/async-c.js" async></script>
</head>
<body>
  <h1>Thử tải tài liệu</h1>
  <button id="nut-thu" type="button">Thử</button>

  <script>
    document.addEventListener("DOMContentLoaded", () => {
      console.log("DOMContentLoaded");
    });

    window.addEventListener("load", () => {
      console.log("load");
    });
  </script>
</body>
</html>
```

Đây là **khung thí nghiệm**: muốn chạy, bạn phải cung cấp những tệp có thật tương ứng. Mỗi file có thể log tên và `document.readyState`:

```javascript
console.log("tên file đang chạy", document.readyState);
```

Những nhận xét nên kiểm chứng:

- `defer-a.js` và `defer-b.js` có quy tắc chạy theo thứ tự khai báo giữa các classic deferred scripts.
- `DOMContentLoaded` đợi chúng hoàn tất theo quy tắc.
- `async-c.js` không giữ `DOMContentLoaded`; nó có thể chạy trước hoặc sau sự kiện tùy tốc độ tải.
- `/css/slow.css` có thể ảnh hưởng tới việc chạy script trì hoãn và thời điểm `DOMContentLoaded` gián tiếp.
- `window.load` liên quan cả các script, stylesheet và tài nguyên thuộc nhóm phải chờ cho tải trang.

Không cố **bảo đảm** một thứ tự duy nhất giữa `async-c.js` và `DOMContentLoaded`. Hãy dùng thí nghiệm để thấy khác biệt giữa một quan hệ được bảo đảm bởi cơ chế và một quan hệ chỉ xảy ra do mạng nhanh/chậm.

## 34. Khi mạng lỗi: đừng nhầm mốc tải với “thành công”

Giả sử file CSS hoặc ảnh không tải được:

- Trang vẫn có thể phát `DOMContentLoaded` và sau đó `load` khi các điều kiện của lần tải đã kết thúc.
- Một ảnh lỗi **không tự khiến `window.load` vĩnh viễn không phát**.
- Việc mốc tải đã qua **không chứng minh** mọi file được tải thành công.
- Nếu script thiết yếu lỗi, tính năng phụ thuộc script có thể không hoạt động dù `DOMContentLoaded`/`load` vẫn xảy ra.

Vì vậy, cần thiết kế:

1. Nội dung chính trong HTML sẵn có.
2. Liên kết `<a href>` thật cho điều hướng.
3. Form `<form action method>` dùng được theo cơ chế HTML gốc khi thích hợp.
4. `alt` cho ảnh mang nội dung; kích thước để hạn chế thay đổi bố cục.
5. Xử lý `error` cho tài nguyên quan trọng khi thực sự cần.
6. Trạng thái `loading/success/error` riêng cho dữ liệu API.
7. Không công bố “Đã gửi/đã lưu” trước phản hồi đáng tin từ máy chủ.
8. Không giấu toàn bộ nội dung cho đến `window.load` nếu không có nhu cầu kỹ thuật thực.

**Mục tiêu WEB_HTML:** tải tài nguyên chậm hoặc lỗi không được làm người học mất khả năng đọc và sử dụng những nội dung/nghiệp vụ có thể hoạt động bằng HTML gốc.

## 35. Mẫu form có progressive enhancement

Một form đăng ký thực tế phải có hành vi cơ bản mà không cần đợi ảnh hay script:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký bài học HTML</title>
  <script src="/js/enhance-form.js" defer></script>
</head>
<body>
  <main>
    <h1>Đăng ký nhận tài liệu HTML</h1>

    <form action="/dang-ky" method="post">
      <label for="email">Email (bắt buộc)</label>
      <input
        id="email"
        name="email"
        type="email"
        autocomplete="email"
        required
      >

      <button type="submit">Gửi đăng ký</button>
    </form>

    <p>
      <a href="/huong-dan">Đọc hướng dẫn HTML</a>
    </p>
  </main>
</body>
</html>
```

Giả định máy chủ có endpoint `POST /dang-ky` xử lý biểu mẫu, xác thực dữ liệu và quyền phù hợp.

Khi `/js/enhance-form.js` tải thành công, nó có thể thêm trải nghiệm nâng cao như hiển thị lời nhắc hoặc phản hồi chưa gửi. Khi JS lỗi:

- Input vẫn có label.
- Kiểm tra kiểu `email`/`required` ở phía trình duyệt vẫn có hiệu lực trong điều kiện thích hợp.
- Nút submit vẫn có hành vi HTML gốc.
- Link hướng dẫn vẫn có đích điều hướng.
- Tác dụng phụ ghi dữ liệu và xác thực ở máy chủ không phụ thuộc sự kiện `load` của trang.

Đừng viết:

```html
<!-- Thiết kế kém cho hành động thiết yếu -->
<button type="button" disabled id="dang-ky">
  Đăng ký
</button>
```

rồi chỉ bật nút ở `window.load` nếu không thực sự cần tất cả ảnh và tài nguyên trang. Người dùng có thể bị chặn vô ích hoặc bị chặn vĩnh viễn khi script lỗi.

## 36. Lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao sai hoặc rủi ro | Cách khắc phục |
| --- | --- | --- |
| Dùng `window.load` chỉ để tìm nút trong HTML. | Đợi thêm ảnh/iframe không cần thiết. | Dùng DOM ready, `defer` hoặc script cuối body. |
| Nghĩ `DOMContentLoaded` có nghĩa ảnh đã tải xong. | DCL không đợi ảnh. | Theo dõi chính ảnh hoặc `window.load` nếu thật sự cần nhóm tài nguyên. |
| Nghĩ `window.load` đợi tất cả ảnh lazy. | Lazy-loaded resources không nằm trong điều kiện chờ thông thường. | Theo dõi tài nguyên cụ thể khi cần. |
| Nghĩ `load` chắc chắn mọi ảnh tải thành công. | Load kết thúc cả khi một tài nguyên có lỗi. | Kiểm tra `img.complete`, `naturalWidth`, `error`. |
| Gọi `Boolean("false")` để đọc `readyState`/mốc khác. | Chuỗi không rỗng là truthy, không phản ánh trạng thái. | So sánh chuỗi cụ thể khi cần. |
| Tưởng `interactive` nghĩa DCL đã phát. | DCL thường đến sau defer/module. | Phân biệt state và event; giải quyết phụ thuộc rõ. |
| Gắn listener DCL sau một `await` mà không kiểm tra state. | Có thể sự kiện đã phát, init không chạy. | Dùng mẫu check `document.readyState`. |
| Coi `async` là `defer` có thứ tự. | Async không bảo đảm thứ tự và không đợi parser như defer. | Chọn đúng cơ chế hoặc module import. |
| Dùng `defer` trên inline classic script rồi mong được trì hoãn. | Không có hiệu lực như classic external defer. | Dùng script external `src` hoặc đặt script đúng vị trí. |
| Nghĩ CSS không bao giờ ảnh hưởng DCL. | CSS có thể giữ script cần đợi. | Xét tương quan stylesheet và script. |
| Dùng `window.onload = fn` tại nhiều nơi. | Handler sau có thể ghi đè handler trước. | Dùng `addEventListener("load", ...)`. |
| Nghĩ `DOMContentLoaded` phát lại sau `innerHTML`. | Đây là sự kiện của lần parse tài liệu ban đầu. | Khởi tạo riêng các nút mới hoặc delegation. |
| Nghĩ quay lại trang luôn chạy lại DCL/load. | BFCache có thể khôi phục document cũ. | Dùng `pageshow`/`persisted` cho logic refresh hợp lý. |
| Dùng `pageshow` như mỗi lần tab thành visible. | Không cùng mục đích. | `visibilitychange` cho visibility. |
| Tin `fetch()` được `window.load` đợi trong mọi hoàn cảnh. | Request API không thuộc lời hứa chung này. | Dùng Promise của request và trạng thái riêng. |
| Ẩn nội dung chính cho đến `window.load`. | Nội dung bị giữ khi ảnh/font chậm hoặc JS lỗi. | HTML nền có thể đọc được; progressive enhancement. |
| Xóa vùng có focus bằng `innerHTML` sau load. | Người dùng có thể mất focus/giá trị. | Cập nhật đúng nút, quản lý focus. |
| Xem `domInteractive` là chỉ số phản hồi thao tác hoàn chỉnh. | Nó phản ánh mốc parse, không phải trải nghiệm toàn diện. | Dùng thêm các chỉ số performance/interaction phù hợp. |
| Kiểm tra chỉ trong điều kiện mạng nhanh. | Che giấu thứ tự race và lỗi phụ thuộc. | Dùng throttling, tắt tài nguyên, thử BFCache. |
| Chỉ báo thành công dựa vào `load` của trang. | Mốc tải không cho biết kết quả nghiệp vụ ở server. | Chờ response nghiệp vụ đáng tin. |

## 37. Bài thực hành: dự đoán mốc và chọn sự kiện

Các bài sau là **tình huống độc lập** cho website học **WEB_HTML**. Mỗi bài có dữ kiện riêng, không cộng dồn trạng thái giữa các câu. Không cần backend để trả lời các câu về thứ tự DOM/sự kiện; với API minh họa, chỉ phân tích hành vi theo giả định nêu trong đề.

**Bài A — Mốc DOM:** Trình duyệt đã parse xong HTML, nhưng một ảnh eager còn tải và các deferred scripts đã chạy xong. Sự kiện nào có thể đã xảy ra: `DOMContentLoaded` hay `window.load`? Vì sao?

**Bài B — Trạng thái:** Khi `document.readyState === "interactive"`, có được khẳng định `DOMContentLoaded` đã phát chưa? Khi nào DCL được phát trong quan hệ với script defer/module?

**Bài C — Parser blocking:** Một classic inline script ở `head` đọc `document.querySelector("#submit")`, còn nút `id="submit"` xuất hiện sau trong `body`. Vì sao kết quả có thể `null`? Chọn hai cách sửa.

**Bài D — `async`:** Hai file `a.js` và `b.js` được khai báo `async`. Có thể dựa vào thứ tự trong HTML để bảo đảm `b.js` chạy sau `a.js` không? Nếu cả hai cần DOM ban đầu, giải quyết thế nào?

**Bài E — CSS:** Một stylesheet tải rất chậm đứng trước script defer. `DOMContentLoaded` có thể đến muộn gián tiếp không? Vì sao không nên nói CSS luôn trực tiếp chặn DCL?

**Bài F — Listener muộn:** Một script chạy sau `await fetch(...)` mới gắn listener `DOMContentLoaded`. Nếu DCL đã phát trong lúc chờ, hàm có được gọi không? Viết mẫu sẵn sàng an toàn.

**Bài G — `load` của ảnh:** Ảnh đang tải chậm nhưng nút gửi form đã có trong DOM. Có nên vô hiệu hóa nút tới `window.load` không? Nếu cần vẽ lên canvas từ ảnh, nên theo dõi điều gì?

**Bài H — Lazy loading:** Trang có 30 ảnh `loading="lazy"` bên dưới vùng nhìn thấy. Khi `window.load` phát, có chắc 30 ảnh đều có `naturalWidth > 0` không?

**Bài I — API:** `DOMContentLoaded` chạy hàm `async` gọi `fetch("/api/data")`. DCL có đợi Promise của fetch hoàn tất không? Cần làm gì để báo trạng thái tải?

**Bài J — BFCache:** Người dùng quay lại trang, `pageshow.persisted === true`. Có nên chạy lại toàn bộ `DOMContentLoaded` listeners? Sự kiện nào phù hợp để kiểm tra dữ liệu có thể cũ?

**Bài K — Nội dung thêm động:** Sau `window.load`, script thêm một nút `<button>` vào danh sách. DCL có phát lại để gắn listener không? Nêu hai cách làm.

**Bài L — Navigation Timing:** Phân biệt `domInteractive`, `domContentLoadedEventEnd` và `loadEventEnd`. Có nên đọc `loadEventEnd` trong script ở `head` rồi giả định giá trị đã có?

**Bài M — `complete` và thành công:** `img.complete === true` nhưng `img.naturalWidth === 0`. Có thể báo “Ảnh tải thành công” không? Giải thích.

**Bài N — Progressive enhancement:** Một trang chỉ có `<div id="app"></div>`, mọi nội dung bài được tạo từ file JS. Nếu JS không tải, người dùng thấy gì? Đề xuất cấu trúc HTML nền hữu ích.

### Đáp án tự đối chiếu

**Bài A:** `DOMContentLoaded` có thể đã xảy ra vì HTML đã parse xong và deferred scripts liên quan đã chạy. `window.load` có thể **chưa xảy ra** do ảnh eager còn tải. Không buộc giao diện đợi load nếu chỉ cần DOM.

**Bài B:** **Không.** `interactive` có thể xuất hiện khi parser vừa xong, **trước** script `defer`/module không async chạy xong. DCL được phát sau khi các script thuộc diện cần đợi này hoàn tất theo quy tắc.

**Bài C:** Script đồng bộ trong `head` chạy lúc parser chưa đến nút trong body. Sửa bằng: (1) classic external script `defer` ở head; hoặc (2) đặt script sau nút gần cuối body; hoặc (3) đợi `DOMContentLoaded` và truy vấn trong callback.

**Bài D:** **Không bảo đảm.** `async` thực thi khi tải sẵn, không giữ thứ tự giữa hai file. Dùng `defer` cho classic external scripts có thứ tự khi phù hợp, hoặc module `import` cho phụ thuộc; nếu script async tự khởi tạo, dùng kiểm tra `readyState` trước khi thao tác DOM.

**Bài E:** **Có thể.** Stylesheet có thể làm deferred script chờ; DCL lại chờ deferred script, tạo độ trễ gián tiếp. Nhưng DCL không tự đặt điều kiện phải đợi mọi stylesheet không liên quan.

**Bài F:** Listener gắn **sau khi DCL đã phát** không được gọi lại cho sự kiện cũ. Mẫu:

```javascript
function init() {
  console.log("DOM đã có để khởi tạo.");
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init, {
    once: true
  });
} else {
  init();
}
```

Mẫu này dành cho khởi tạo chỉ cần DOM đã parse; nếu phụ thuộc script khác, cần giải quyết phụ thuộc riêng.

**Bài G:** Không cần vô hiệu hóa nút form chỉ vì ảnh. Đối với canvas cần ảnh, có thể dùng `img.addEventListener("load", ...)` kết hợp kiểm tra `complete`/`naturalWidth` khi listener gắn muộn, hoặc `await img.decode()` trong tác vụ phù hợp.

**Bài H:** **Không.** Lazy-loaded images không được mốc `window.load` chờ theo cách eager; nhiều ảnh có thể chưa được yêu cầu tải cho tới khi người dùng cuộn hoặc điều kiện trình duyệt phù hợp.

**Bài I:** Không đợi Promise của `fetch()` chỉ vì listener `DOMContentLoaded` là `async`. Hiển thị trạng thái tải, `await` request, kiểm tra phản hồi và bắt lỗi riêng; giữ nội dung chính trong HTML.

**Bài J:** Không nên tái gắn toàn bộ listener đã có, vì document có thể được khôi phục cùng trạng thái. Dùng `window.addEventListener("pageshow", handler)` và kiểm tra `event.persisted` để đánh giá refresh dữ liệu thời hạn.

**Bài K:** DCL **không phát lại**. Có thể: (1) gắn listener ngay sau khi tạo nút; hoặc (2) dùng event delegation trên container để bắt sự kiện từ nút mới.

**Bài L:** `domInteractive` gần mốc parser hoàn tất; `domContentLoadedEventEnd` sau khi xử lý DCL xong; `loadEventEnd` sau khi xử lý load xong. Đọc trong script `head` quá sớm có thể thấy những mốc chưa diễn ra; không diễn giải số chưa được ghi là tải xong.

**Bài M:** **Không.** `complete` có thể true khi ảnh hỏng; `naturalWidth === 0` là dấu hiệu không có kích thước tự nhiên hợp lệ của ảnh thông thường. Cần xử lý lỗi thay vì báo thành công.

**Bài N:** Nếu JS lỗi, `#app` có thể **rỗng**. Nên đưa heading, bài đọc, link thật và form cần thiết vào HTML ban đầu:

```html
<main>
  <h1>DOMContentLoaded và load</h1>
  <p>
    DOMContentLoaded đánh dấu DOM ban đầu đã parse xong
    và script trì hoãn liên quan đã chạy.
  </p>
  <p>
    <a href="/bai-tap/dom">Làm bài tập DOM</a>
  </p>
</main>
```

JS chỉ bổ sung tương tác hoặc dữ liệu phụ; khi JS lỗi, người học vẫn tiếp cận được nội dung thiết yếu.

## 38. Checklist trước khi xuất bản

- Bạn đã phân biệt được `loading`, `interactive` và `complete` là **trạng thái**, không phải tên các sự kiện?
- Bạn có biết `DOMContentLoaded` gắn với `document`, còn `load` của trang gắn với `window`?
- Bạn có tránh dùng `window.load` chỉ để chọn một nút/input đã có trong DOM?
- Bạn có hiểu `DOMContentLoaded` chờ các script `defer`/module liên quan nhưng **không đợi ảnh, iframe hoặc async script**?
- Bạn đã kiểm tra ảnh hưởng gián tiếp của stylesheet tới script cần chờ khi phân tích DCL?
- Bạn có phân biệt parser-blocking classic scripts, classic `defer`, `async` và `type="module"`?
- Bạn có tránh phụ thuộc thứ tự thực thi giữa những script `async`?
- Nếu script có thể chạy muộn, bạn đã dùng `readyState` để tránh bỏ lỡ DOM readiness?
- Nếu init có phụ thuộc script/module khác, bạn có giải quyết bằng thứ tự/import/hợp đồng sẵn sàng thay vì chỉ nhìn `interactive`?
- Bạn có nhớ `window.load` không chứng minh mọi tài nguyên đã tải **thành công**?
- Bạn có tránh giả định `load` đợi mọi ảnh/iframe lazy và mọi `fetch()` của ứng dụng?
- Khi cần ảnh cụ thể, bạn có dùng sự kiện/thuộc tính/phương thức của ảnh đó thay vì chờ mọi tài nguyên?
- Nếu `img.complete` true, bạn có xét `naturalWidth`/`error` trước khi báo thành công?
- Bạn có phân biệt `DOMContentLoaded` với các lần thay DOM sau khi script chạy?
- Với nội dung động, bạn có hàm khởi tạo hoặc event delegation phù hợp?
- Khi quay lại trang, bạn có xét BFCache và `pageshow.persisted` thay vì tự chạy lại mọi khởi tạo?
- Bạn có phân biệt `pageshow` với `visibilitychange`?
- Khi đo hiệu năng, bạn có đọc đúng `domInteractive`, `domContentLoadedEventEnd`, `loadEventEnd` và hiểu chúng không phải chỉ số UX hoàn chỉnh?
- Bạn có kiểm thử mạng chậm, ảnh lỗi, script lỗi và trang không JavaScript?
- HTML nền có thể đọc được, liên kết có `href` thật, form có label và đường submit phù hợp?
- Bạn có tránh giữ tính năng thiết yếu disabled chỉ để chờ những tài nguyên không liên quan?
- Khi thao tác nghiệp vụ thất bại, bạn có dùng kết quả từ server để báo lỗi/thành công, không suy từ sự kiện tải trang?
- Bạn có thử bàn phím và công nghệ hỗ trợ trên giao diện thực, không chỉ nhìn Console?

## 39. Tài liệu chuẩn để đọc thêm

Các nguồn dưới đây mô tả API và mốc chuẩn; bài học vẫn đủ giải thích và bài tập mà không buộc người học mở tài liệu ngoài.

- [MDN — Document: DOMContentLoaded event](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): điều kiện phát sự kiện, quan hệ với script và CSS, mẫu kiểm tra `readyState`.
- [MDN — Document.readyState](https://developer.mozilla.org/en-US/docs/Web/API/Document/readyState): ba trạng thái và sự kiện `readystatechange`.
- [MDN — Window: load event](https://developer.mozilla.org/en-US/docs/Web/API/Window/load_event): tài nguyên phải chờ, ngoại lệ lazy và cách đăng ký listener.
- [MDN — Window: pageshow event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event): lần tải đầu và khôi phục trang từ history/BFCache.
- [MDN — PerformanceNavigationTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming): đo các mốc navigation, DOM và load.
- [MDN — Lazy loading](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/Lazy_loading): mối quan hệ giữa tải trì hoãn và trang.
- [WHATWG HTML Living Standard — The end](https://html.spec.whatwg.org/multipage/syntax.html#the-end): các bước và sự kiện khi HTML parser đi đến cuối tài liệu.
- [WHATWG HTML Living Standard — Scripting](https://html.spec.whatwg.org/multipage/scripting.html): xử lý classic scripts, modules và các thuộc tính liên quan.

**Ghi nhớ:** **`DOMContentLoaded`** cho biết **HTML ban đầu đã parse xong và những script trì hoãn liên quan đã xử lý**; nó không đợi ảnh/iframe hay `async`. **`window.load`** đánh dấu lần tải trang và nhóm tài nguyên phụ thuộc đã hoàn tất, nhưng không chờ mọi tài nguyên lazy, mọi request mạng về sau hoặc bảo đảm mọi ảnh thành công. **`document.readyState`** chỉ trạng thái `loading`, `interactive`, `complete`; riêng `interactive` chưa chứng minh DCL đã phát. Hãy chọn mốc gần với điều kiện của tính năng, kiểm tra readiness nếu script có thể chạy muộn, dùng `pageshow` khi khôi phục BFCache, và giữ HTML ngữ nghĩa có thể đọc/submit ngay cả khi CSS, JavaScript hoặc mạng gặp lỗi.
