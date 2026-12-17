# Script ngoài, script nội tuyến và thời điểm thực thi

**Chương:** CSS và JavaScript trong HTML  
**Học phần:** WEB_HTML

Một trang giới thiệu các bài học có tiêu đề, đoạn văn, liên kết và nút “Lọc bài học”. Khi mở trang bằng mạng nhanh, mọi thứ hoạt động tốt. Nhưng khi mô phỏng mạng chậm trong DevTools, nút xuất hiện muộn; đôi khi Console báo `Cannot read properties of null` vì JavaScript tìm một phần tử chưa có trong DOM. Có lần script phân tích truy cập được tải trước nội dung, có lần lại sau. Vì sao?

Câu trả lời thường nằm ở **cách chèn `<script>` vào HTML** và **thời điểm trình duyệt tải, phân tích, thực thi mã**.

Đặt một script cổ điển trong `<head>`:

```html
<head>
  <script src="/js/app.js"></script>
</head>
```

không có cùng lịch hoạt động với:

```html
<head>
  <script src="/js/app.js" defer></script>
</head>
```

hoặc:

```html
<head>
  <script src="/js/metrics.js" async></script>
</head>
```

Cũng không giống:

```html
<head>
  <script type="module" src="/js/app.js"></script>
</head>
```

và lại khác với một script **nội tuyến**:

```html
<script>
  console.log("JavaScript nằm ngay trong HTML");
</script>
```

Sự khác nhau không chỉ nằm ở cú pháp. Nó ảnh hưởng đến việc **HTML parser có bị dừng**, phần tử cần truy vấn **đã tồn tại chưa**, các script có **giữ thứ tự thực thi không**, sự kiện `DOMContentLoaded` có xảy ra trước hay sau script, và trang có còn sử dụng được khi tài nguyên JavaScript gặp lỗi hay không.

Bài này bám sát mục tiêu **WEB_HTML**: xây dựng tài liệu HTML có cấu trúc và ngữ nghĩa, dễ tiếp cận; hiểu trình duyệt phân tích tài liệu, tạo DOM, tải CSS/JavaScript và giữ chức năng cốt lõi hữu ích khi mạng chậm hoặc có lỗi. Trọng tâm là **tích hợp script vào HTML**; không phải một khóa lập trình JavaScript đầy đủ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt script **nội tuyến** với script **ngoài** qua thuộc tính `src`.
2. Phân biệt script **classic** và **JavaScript module** qua `type="module"`.
3. Giải thích cơ chế thực thi của script classic **đồng bộ**, `defer`, `async` và module.
4. Dự đoán thời điểm `document.querySelector()` có thể tìm thấy một phần tử được viết ở phía sau script trong HTML.
5. Hiểu quan hệ giữa **HTML parsing**, tải stylesheet, `DOMContentLoaded`, `load` và `document.readyState`.
6. Chọn cách nạp script phù hợp với **mã khởi tạo giao diện**, **thư viện có phụ thuộc thứ tự**, và **script độc lập như đo lường**.
7. Viết một trang HTML có chức năng cốt lõi **không phụ thuộc JavaScript**, rồi bổ sung hành vi qua progressive enhancement.
8. Tránh một số lỗi phổ biến: `defer` trên script nội tuyến, `async` cho chuỗi script phụ thuộc, dùng `src` cùng nội dung inline, thêm handler `onclick` thiếu kiểm soát, và chèn HTML không tin cậy.
9. Dùng DevTools **Elements, Console, Network, Performance** để xác minh thứ tự nạp và thực thi.
10. Tự dựng bài thực hành ba tệp, mô phỏng tải chậm, tắt JavaScript và kiểm tra kết quả có thể lặp lại.

---

## 1. `<script>` trong tài liệu HTML làm gì?

`<script>` là phần tử HTML để đưa **mã thực thi** hoặc một số **loại dữ liệu đặc biệt** vào tài liệu. Với JavaScript thông thường, nó có hai cách tổ chức chính:

- Đặt mã **trực tiếp giữa** thẻ mở và thẻ đóng: script nội tuyến.
- Đưa mã vào **một tệp riêng** và tham chiếu bằng `src`: script ngoài.

### 1.1. Script nội tuyến

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ script nội tuyến</title>
</head>
<body>
  <h1>Trang minh họa</h1>

  <script>
    console.log("Script nội tuyến đã chạy");
  </script>
</body>
</html>
```

Đoạn mã được chứa ngay trong tệp HTML. Trong trường hợp này, script classic thường được thực thi khi HTML parser gặp phần tử `<script>` ở cuối body.

### 1.2. Script ngoài

HTML:

```html
<script src="./app.js"></script>
```

Nội dung của **tệp riêng** `app.js`:

```js
console.log("Script ngoài đã chạy");
```

Trình duyệt cần lấy tài nguyên mà `src` trỏ tới (qua mạng hoặc bộ nhớ đệm tùy trường hợp), sau đó phân tích và thực thi nó theo quy tắc của loại script và các thuộc tính kèm theo.

### 1.3. HTML và JavaScript là hai vai trò khác nhau

Ví dụ:

```html
<h1 id="tieu-de">Bài học HTML</h1>

<script>
  const tieuDe = document.querySelector("#tieu-de");
  tieuDe.textContent = "Bài học HTML đã cập nhật";
</script>
```

- `<h1>` khai báo **cấu trúc và nội dung ban đầu**.
- Script truy cập **DOM đã được parser tạo**.
- JavaScript thay đổi text của heading.

Script không “biến HTML thành JavaScript”; nó thao tác trên các đối tượng DOM mà trình duyệt cung cấp.

### 1.4. `<script>` không nhất thiết luôn là JavaScript có thể chạy

Một số giá trị `type` có ý nghĩa khác:

```html
<script type="module" src="./app.js"></script>
```

đánh dấu một **JavaScript module**.

```html
<script type="importmap">
  {
    "imports": {
      "lesson-lib": "/js/lesson-lib.js"
    }
  }
</script>
```

chứa một **import map**, không phải mã JavaScript classic được chạy từng dòng như ví dụ đầu.

Một `type` là MIME type không phải JavaScript có thể dùng làm **data block** trong một số trường hợp:

```html
<script type="application/json" id="du-lieu">
  {"tieuDe":"HTML căn bản"}
</script>
```

Nội dung này **không tự được thực thi** như chương trình JavaScript. Nếu script khác cần đọc nó, phải truy cập phần tử và xử lý chuỗi JSON theo cách phù hợp.

**Phạm vi bài:** Chúng ta tập trung vào script JavaScript classic và module, không xem mọi `<script>` là một chương trình được chạy ngay.

---

## 2. Script nội tuyến và script ngoài: lựa chọn theo mục đích

### 2.1. Một nhiệm vụ, hai cách tổ chức

Cách nội tuyến:

```html
<button type="button" id="nut-xin-chao">Xin chào</button>

<script>
  const nut = document.querySelector("#nut-xin-chao");

  nut.addEventListener("click", () => {
    console.log("Xin chào từ script nội tuyến!");
  });
</script>
```

Cách tách tệp:

```html
<button type="button" id="nut-xin-chao">Xin chào</button>
<script src="./app.js"></script>
```

`app.js`:

```js
const nut = document.querySelector("#nut-xin-chao");

nut.addEventListener("click", () => {
  console.log("Xin chào từ script ngoài!");
});
```

Trong ví dụ này, script đều đứng **sau button**, nên khi được thực thi theo cơ chế classic thông thường, phần tử mục tiêu đã được parser tạo.

### 2.2. Bảng đối chiếu

| Tiêu chí | Script nội tuyến | Script ngoài |
| --- | --- | --- |
| Nơi chứa mã | Trong tài liệu HTML | Trong một tài nguyên `.js` riêng |
| Thuộc tính cơ bản | Không cần `src` | Có `src` |
| HTTP request riêng cho mã | Không | Có thể có, tùy cache và cách nạp |
| Tái sử dụng giữa nhiều trang | Khó hơn nếu phải chép mã | Thuận tiện hơn |
| Cache tài nguyên JS riêng | Không có file JS riêng để cache | Có thể cache độc lập |
| Bảo trì và kiểm thử | Phù hợp đoạn rất nhỏ, có thể khó mở rộng | Thường dễ tổ chức hơn |
| CSP nghiêm ngặt | Script inline có thể bị chặn nếu không được chính sách cho phép | Vẫn chịu CSP; thường dễ quản lý từ nguồn được phép |
| Thứ tự thực thi | Tùy loại và vị trí | Tùy loại, vị trí và các thuộc tính tải |
| Có thể dùng `async`/`defer` như script classic ngoài | Không theo cách tương đương | Có |

**Không có quy tắc “script ngoài luôn nhanh hơn” hoặc “script nội tuyến luôn chạy sau”.** Thời gian và thứ tự phụ thuộc **vị trí, loại script, cache, mạng và các thuộc tính**.

### 2.3. Đừng kết hợp `src` với mã inline cùng phần tử

Không nên viết:

```html
<script src="./app.js">
  console.log("Mã inline bổ sung");
</script>
```

Đối với script classic có `src`, tác giả không được dùng nội dung giữa hai thẻ làm đoạn mã chạy kèm tệp ngoài; cấu trúc này **không hợp lệ cho mục đích chứa cả hai script**, và nội dung bên trong không được xử lý như một script inline độc lập.

Muốn chạy cả hai, viết **hai phần tử**:

```html
<script src="./app.js"></script>

<script>
  console.log("Một script nội tuyến riêng");
</script>
```

Lúc đó phải tiếp tục xét **thời điểm chạy** của cả hai, thay vì mặc định rằng script trước trong source luôn chạy trước nếu có `async`/`defer`.

### 2.4. `src` là URL, không nhất thiết là đường dẫn trên ổ đĩa

```html
<script src="./assets/app.js"></script>
```

được giải quyết dựa trên **base URL của tài liệu** (bao gồm ảnh hưởng của `<base href>` nếu có).

Nó không có nghĩa tệp luôn nằm trong thư mục mà bạn thấy ở công cụ biên tập. Khi kiểm tra lỗi tải, xem URL thực trong **Network**:

```js
const script = document.querySelector('script[src]');

console.log(script.src);
// URL đã được trình duyệt giải quyết
```

Nếu đổi vị trí trang HTML hoặc thêm `<base>`, đường dẫn tương đối tới script có thể đổi theo.

---

## 3. Vì sao thời điểm thực thi quan trọng?

Trình duyệt không đợi toàn bộ tài liệu xong rồi mới luôn chạy mọi script. Nó có một quá trình **đọc token HTML**, **xây cây DOM** và **xử lý script** theo các quy tắc.

### 3.1. Ví dụ script chạy quá sớm

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Script chạy sớm</title>

  <script>
    const tieuDe = document.querySelector("#tieu-de");
    console.log(tieuDe);
  </script>
</head>
<body>
  <h1 id="tieu-de">Học HTML</h1>
</body>
</html>
```

Khi parser gặp script classic trong head, nó thực thi mã **trước khi đi tiếp đến `<h1>` ở body**.

Kết quả dự kiến:

```text
null
```

Không phải `querySelector()` hỏng, cũng không nhất thiết ID bị sai. Ở thời điểm đó, heading **chưa được tạo trong DOM**.

### 3.2. Đặt script cuối body

```html
<body>
  <h1 id="tieu-de">Học HTML</h1>

  <script>
    const tieuDe = document.querySelector("#tieu-de");
    console.log(tieuDe.textContent);
  </script>
</body>
```

Vì parser đã xử lý `<h1>` trước khi gặp script, script classic có thể truy cập heading ngay.

Đây là một cách đơn giản cho bài nhỏ, nhưng khi có nhiều script phụ thuộc, bạn vẫn cần quản lý thứ tự và việc tải tài nguyên.

### 3.3. Sơ đồ timeline đơn giản

Script classic ở head, không `async`/`defer`:

```text
Parser:  <head> ---- gặp script ---- [tạm dừng] ---- <body> ---- <h1>
                                |
Script:                  tải nếu cần + chạy
                                |
DOM:     head hiện có                           h1 được tạo sau
```

Script classic cuối body:

```text
Parser:  <head> ---- <body> ---- <h1> ---- gặp script ---- [dừng]
                                                   |
Script:                                        tải + chạy
                                                   |
DOM:     head        body        h1 đã có
```

Đây là **mô hình tư duy**, không phải biểu đồ tuyệt đối về mọi tối ưu hóa tải trước tài nguyên của từng trình duyệt. Trình duyệt hiện đại có thể có preload scanner để phát hiện tài nguyên sớm, nhưng quy tắc **khi nào được thực thi** vẫn phải được hiểu đúng.

---

## 4. Script classic đồng bộ: có thể chặn parser

Script classic không `async`/`defer` được parser gặp ở một vị trí có thể trở thành **parser-blocking script**.

Ví dụ:

```html
<head>
  <script src="./setup.js"></script>
</head>
```

Nếu `setup.js` tải chậm, parser có thể phải chờ để chạy script trước khi tiếp tục phân tích phần tài liệu phía sau.

### 4.1. Vì sao cần dừng parser?

JavaScript có thể:

- Truy cập và sửa những DOM node đã tồn tại.
- Gọi các API ảnh hưởng đến quá trình phân tích tài liệu.
- Chèn nội dung hoặc thay trạng thái.
- Quyết định hành vi trước khi parser tiếp tục.

Đặc biệt, những cơ chế cũ như `document.write()` gắn với khả năng script ảnh hưởng trực tiếp vào dòng phân tích HTML. Vì vậy, không thể giả định parser luôn đi hết tài liệu trước khi script đồng bộ chạy.

### 4.2. Mã đồng bộ ở head thường chưa thấy body

```html
<head>
  <script>
    console.log(document.body); // thường null ở vị trí này
  </script>
</head>
```

Không nên giải quyết bằng cách cố chờ thời gian cố định, chẳng hạn `setTimeout(..., 1000)` rồi tin rằng DOM chắc chắn đã sẵn sàng. Nếu script chỉ cần DOM đã parse, hãy dùng **`defer`, module theo mặc định hoặc mốc DOM sẵn sàng**.

### 4.3. Khi nào script đồng bộ thật sự có lý do?

Có những đoạn script rất nhỏ cần chạy đúng điểm parser gặp nó, chẳng hạn đoạn thiết lập mang tính đặc thù được thiết kế kỹ. Nhưng với mã tương tác UI thông thường, script đồng bộ trong head có thể:

- Chặn quá trình xử lý HTML.
- Làm nội dung phía sau xuất hiện muộn.
- Không tìm thấy các node chưa được parser tạo.
- Làm hiệu năng khó dự đoán khi script ngoài tải chậm.

**Mặc định thực dụng cho script classic khởi tạo giao diện:** cân nhắc script ngoài có `defer` trong head, thay vì script ngoài parser-blocking không cần thiết.

---

## 5. `defer`: tải song song và thực thi sau khi HTML được parse

Cú pháp:

```html
<head>
  <script src="./app.js" defer></script>
</head>
```

Với **script classic ngoài**:

1. Trình duyệt có thể bắt đầu tải script trong khi tiếp tục HTML parsing.
2. Script **không chặn parser như script classic đồng bộ** chỉ vì được gặp trong head.
3. Nó được thực thi **sau khi tài liệu đã được phân tích xong**, trước `DOMContentLoaded`.
4. Nhiều script classic ngoài có `defer` được thực thi **theo thứ tự tài liệu**.

### 5.1. Mã trong `app.js` có thể truy cập phần tử ở body

HTML:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ defer</title>

  <script src="./app.js" defer></script>
</head>
<body>
  <h1 id="tieu-de">Học HTML</h1>
</body>
</html>
```

`app.js`:

```js
const tieuDe = document.querySelector("#tieu-de");

console.log(tieuDe?.textContent);
// "Học HTML" nếu file được nạp và chạy thành công
```

Vì script được trì hoãn đến sau parsing, `<h1>` đã có khi mã thực thi.

### 5.2. `defer` giữ thứ tự giữa các script classic ngoài được trì hoãn

```html
<script src="./library.js" defer></script>
<script src="./feature.js" defer></script>
```

Nếu `feature.js` phụ thuộc vào API mà `library.js` tạo ra, đây là một mẫu có thứ tự được xác định **cho các script classic ngoài `defer`**.

Ngay cả khi `feature.js` tải xong sớm hơn, thứ tự thực thi của các script `defer` classic tương ứng được giữ theo thứ tự tài liệu.

**Điều kiện:** Hai tệp phải tải và thực thi thành công. Giữ thứ tự không cứu được tình huống `library.js` trả lỗi 404 hoặc ném exception trước khi tạo API cần thiết.

### 5.3. `defer` không áp dụng cho inline classic như nhiều người tưởng

Không nên viết:

```html
<script defer>
  console.log("Tôi sẽ đợi HTML parse xong?");
</script>
```

Với một **script classic nội tuyến**, `defer` không có tác dụng trì hoãn như với script classic ngoài.

Nếu script nằm trong head và không có `src`, nó có thể chạy ngay khi parser gặp nó. Muốn trì hoãn, có thể:

- Đưa mã vào tệp ngoài và dùng `defer`.
- Đăng ký xử lý ở mốc `DOMContentLoaded`.
- Đặt script classic nội tuyến ở cuối body, sau các node cần dùng.
- Dùng `type="module"` khi chương trình thực sự được tổ chức theo mô hình module.

### 5.4. `defer` không có nghĩa chờ mọi ảnh tải xong

Script `defer` đợi **HTML parsing** theo quy tắc, không đòi mọi ảnh trên trang đã tải xong mới chạy.

Nếu mục tiêu là đọc và gắn sự kiện lên các node HTML, bạn thường không cần chờ tài nguyên ảnh. Nếu cần **kích thước ảnh thật**, có thể phải kiểm tra tải ảnh hoặc dùng API chuyên biệt như `HTMLImageElement.decode()` phù hợp.

---

## 6. `async`: thực thi khi script sẵn sàng, không bảo đảm thứ tự

Cú pháp:

```html
<head>
  <script src="./metrics.js" async></script>
</head>
```

Với script classic ngoài:

1. Trình duyệt có thể tải script **song song** với việc tiếp tục parsing HTML.
2. Khi script sẵn sàng và được phép thực thi, nó có thể chạy **trước hoặc sau** parser đi qua một vị trí nào đó trong tài liệu.
3. Nhiều script `async` **không được bảo đảm thực thi theo thứ tự xuất hiện trong HTML**.
4. `DOMContentLoaded` **không đợi** các script `async` classic theo cách nó đợi `defer`.

### 6.1. Một ví dụ về thứ tự không bảo đảm

```html
<script src="./a.js" async></script>
<script src="./b.js" async></script>
```

Dù `a.js` đứng trước `b.js`, kết quả có thể là:

```text
a.js chạy
b.js chạy
```

hoặc:

```text
b.js chạy
a.js chạy
```

tùy tài nguyên nào sẵn sàng và được thực thi trước.

**Không dùng `async` cho một chuỗi phụ thuộc thứ tự thực thi chỉ được thiết kế theo thứ tự thẻ trong HTML.**

### 6.2. Khi nào dùng `async` hợp lý?

Những script **độc lập**, không cần chờ những node chưa tạo và không làm điều kiện tiên quyết cho chức năng khác, chẳng hạn một số công cụ đo lường hoặc các script bổ sung không liên quan trực tiếp tới giao diện chính.

Ví dụ `metrics.js` chỉ ghi một log:

```js
console.log("Đã chạy mã đo lường", document.readyState);
```

Nó không giả định `<main>` đã tồn tại và không yêu cầu một thư viện khác phải chạy trước.

Nếu script đo lường **thực sự cần DOM đã hoàn thành**, bản thân script phải kiểm tra mốc sẵn sàng thay vì chỉ dựa vào `async`.

### 6.3. Một ví dụ không nên dùng `async`

```html
<script src="./library.js" async></script>
<script src="./feature.js" async></script>
```

Nếu `feature.js` gọi API do `library.js` tạo, bạn đã tạo một **race condition**: feature có thể chạy trước khi library sẵn sàng.

Nếu không chuyển sang module/import, dùng script classic `defer` theo thứ tự là lựa chọn dễ dự đoán hơn cho cặp phụ thuộc này.

### 6.4. `async` không có nghĩa trang không bao giờ phải chờ script

`async` nói về **cơ chế nạp/thực thi so với parsing và thứ tự các script**, không phải lời cam kết không ảnh hưởng bất kỳ mốc tải nào hoặc không tốn tài nguyên CPU.

Một script `async` vẫn có thể:

- Dùng CPU khi chạy.
- Sửa DOM sai thời điểm.
- Gây lỗi JavaScript.
- Gây thêm request.
- Ảnh hưởng đến các mốc tải theo quy tắc của nền tảng.

Vì vậy, hãy đo thực tế bằng DevTools, không suy luận hiệu năng chỉ từ tên thuộc tính.

---

## 7. Bảng so sánh script classic thường, `defer` và `async`

Bảng này nói riêng về **script classic ngoài**, tức `<script src="...">` không có `type="module"`.

| Cách chèn | Có tiếp tục parse HTML trong khi tải? | Khi nào thực thi? | Bảo đảm thứ tự giữa các script cùng loại? | `DOMContentLoaded` đợi? |
| --- | --- | --- | --- | --- |
| `<script src="a.js"></script>` | Thường bị chặn ở vị trí parser gặp script cho đến khi tải/chạy | Khi parser đến script và tài nguyên sẵn sàng | Theo trình tự parser gặp những script đồng bộ | Có thể bị trì hoãn vì parser phải chờ |
| `<script src="a.js" defer></script>` | Có | Sau parsing, trước DOMContentLoaded | **Có**, cho classic deferred scripts theo thứ tự tài liệu | **Có** |
| `<script src="a.js" async></script>` | Có | Khi tài nguyên sẵn sàng, thời điểm không cố định so với parsing | **Không** | **Không đợi riêng script async** |

### 7.1. Cách đọc bảng

Nếu yêu cầu là:

> “Khởi tạo form sau khi HTML đã có và cần dùng thư viện classic trước.”

Nên cân nhắc:

```html
<script src="./form-library.js" defer></script>
<script src="./form-app.js" defer></script>
```

Nếu yêu cầu là:

> “Chạy một script độc lập, không phụ thuộc DOM hoặc thư viện khác.”

Có thể cân nhắc:

```html
<script src="./metrics.js" async></script>
```

Nếu yêu cầu là:

> “Dùng một đoạn inline đơn giản ngay sau vùng HTML tương ứng.”

Có thể đặt script cuối body:

```html
<main id="noi-dung">...</main>

<script>
  console.log(document.querySelector("#noi-dung"));
</script>
```

### 7.2. `async` và `defer` cùng xuất hiện

```html
<script src="./app.js" async defer></script>
```

Trong trình duyệt hiện đại hỗ trợ `async`, **hành vi async có ưu tiên**, không phải “async và defer kết hợp theo cả hai lịch”.

Mẫu này từng được dùng cho tương thích cũ, nhưng nó không phải lựa chọn để “vừa bảo đảm thứ tự vừa chạy sớm”. Với code mới, hãy chọn một thuộc tính có mục đích rõ ràng.

### 7.3. “Không chặn parser” không đồng nghĩa “không chặn main thread khi chạy”

Script `defer` hoặc `async` có thể nạp song song HTML parsing, nhưng khi JavaScript thực thi trên luồng chính, đoạn mã dài vẫn có thể chiếm thời gian xử lý và làm giao diện phản hồi chậm.

**Phân biệt việc tải tài nguyên với việc chạy code.** Một thuộc tính HTML giúp tránh một kiểu chặn parser không giải quyết mọi vấn đề hiệu năng.

---

## 8. JavaScript module: `type="module"`

Khi cần import/export giữa các tệp, dùng JavaScript modules.

HTML:

```html
<script type="module" src="./main.js"></script>
```

`main.js`:

```js
import { chao } from "./greetings.js";

chao("Người học HTML");
```

`greetings.js`:

```js
export function chao(ten) {
  console.log(`Xin chào, ${ten}!`);
}
```

Trình duyệt tải **module graph**: file chính và những module mà nó nhập.

### 8.1. Module mặc định có đặc tính trì hoãn parsing

Một script module bình thường:

```html
<script type="module" src="./main.js"></script>
```

được xử lý theo mô hình trì hoãn việc thực thi ban đầu đến sau HTML parsing theo quy tắc, tương tự lợi ích cơ bản của `defer`.

**Không cần viết thêm `defer` cho module**:

```html
<!-- defer thừa ở đây -->
<script type="module" src="./main.js" defer></script>
```

Với module, `defer` không tạo một cấp trì hoãn mới như nó làm với script classic ngoài.

### 8.2. Module nội tuyến cũng có lịch khác inline classic

```html
<head>
  <script type="module">
    const tieuDe = document.querySelector("#tieu-de");
    console.log(tieuDe?.textContent);
  </script>
</head>
<body>
  <h1 id="tieu-de">Bài học module</h1>
</body>
```

Module nội tuyến không được xem như **script classic nội tuyến parser-blocking**. Nó được xử lý theo lịch của module; trong ví dụ hợp lệ, mã module thông thường chạy sau khi parser đã tạo heading.

**Đừng suy rằng mọi `<script>` nội tuyến đều chạy ngay lập tức**: cần xét `type`.

### 8.3. Module có phạm vi riêng

Trong script classic:

```html
<script>
  var tenKhoaHoc = "HTML";
</script>
```

`var` ở phạm vi toàn cục của script classic có thể tạo thuộc tính tương ứng trên `window` trong nhiều trường hợp.

Trong module:

```html
<script type="module">
  const tenKhoaHoc = "HTML";
</script>
```

`tenKhoaHoc` thuộc **module scope**, không tự trở thành biến toàn cục cho các script khác truy cập.

Không nên dựa vào việc một module âm thầm tạo biến toàn cục. Dùng `export`/`import` để mô tả phụ thuộc.

### 8.4. Module sử dụng strict mode

JavaScript module tự vận hành theo strict mode. Điều này giúp phát hiện một số lỗi lập trình sớm hơn nhưng cũng có thể làm mã cũ không tương thích nếu trước đó dựa vào hành vi không nghiêm ngặt của script classic.

Khi chuyển script classic sang module, cần xem lại:

- Phạm vi của biến và hàm.
- Các `import`/`export`.
- Những giả định về `this` ở top level.
- Đường dẫn tới module phụ thuộc.
- CORS và MIME type.
- Cách ứng dụng khởi tạo.

### 8.5. Module cần lưu ý CORS khi tải từ origin khác

Ví dụ:

```html
<script
  type="module"
  src="https://cdn.example.org/js/main.js"
></script>
```

Đối với module xuyên origin, trình duyệt áp dụng **quy tắc CORS**. Nếu máy chủ CDN không trả những header cho phép thích hợp, module có thể bị chặn dù URL tồn tại.

Script classic ngoài có thể có quy tắc tải chéo origin khác, nhưng vẫn chịu CSP, MIME, SRI và các hạn chế khác. Không coi “classic tải được” là bằng chứng module sẽ tải được.

### 8.6. Module không nên được thử chỉ qua `file://`

Một bộ module nhiều tệp thường nên thử với một **HTTP server local phù hợp**, vì các hạn chế origin/CORS của `file://` có thể khiến `import` thất bại.

Trong phạm vi bài, bạn chỉ cần biết cách viết HTML và chẩn đoán sự khác biệt. Không cần triển khai một hệ bundler phức tạp để hiểu `type="module"`.

### 8.7. `async` có thể dùng với module khi thật sự cần

```html
<script type="module" src="./independent.js" async></script>
```

`async` khiến module được thực thi khi module graph sẵn sàng theo chế độ async thay vì lịch trì hoãn mặc định.

Điều này cũng mang rủi ro về thời điểm nếu module cần những node chưa tồn tại. Vì vậy, nếu module dùng để **khởi tạo toàn bộ UI theo DOM đã parse**, thường cứ để module bình thường, không thêm `async` một cách tùy tiện.

### 8.8. `nomodule` là gì?

Có thể gặp:

```html
<script type="module" src="./modern.js"></script>
<script nomodule src="./legacy.js"></script>
```

`nomodule` được thiết kế để script classic dự phòng không chạy trong trình duyệt **có hỗ trợ JavaScript modules**. Đây là một cơ chế tương thích với trình duyệt cũ, nhưng không có nghĩa `legacy.js` tự động hoạt động trên mọi thiết bị cũ.

Khi sử dụng thật, cần kiểm tra browser support, lỗi lịch sử và phiên bản JavaScript được build. Không cần dùng `nomodule` trong bài thực hành cơ bản của chúng ta.

---

## 9. `DOMContentLoaded`, `load` và `readyState`

Để biết khi nào DOM có thể được truy vấn, cần phân biệt các mốc của document.

### 9.1. `DOMContentLoaded`

```js
document.addEventListener("DOMContentLoaded", () => {
  console.log("HTML đã được phân tích");
});
```

`DOMContentLoaded` được phát khi tài liệu HTML đã được parser xử lý xong **và các deferred scripts/module scripts có liên quan được tải và thực thi** theo quy tắc.

Nó **không đợi toàn bộ ảnh tải xong**.

Điều này khiến `DOMContentLoaded` thường hữu ích cho mã cần truy cập những phần tử viết sẵn trong HTML.

### 9.2. `load`

```js
window.addEventListener("load", () => {
  console.log("Window load đã phát");
});
```

`load` được phát sau khi tài liệu và những tài nguyên phụ thuộc cần đợi đã được xử lý theo quy tắc của trình duyệt. Không phải mọi tài nguyên đều chặn `load`, chẳng hạn những cơ chế tải lười có quy tắc riêng.

Nếu chỉ muốn tìm một `<button>` đã được parser tạo, thường không cần chờ `load`.

Nếu muốn đo kích thước tài nguyên hoặc kiểm tra ảnh đã tải, hãy sử dụng mốc/API thích hợp cho chính tài nguyên đó; đừng dựa một cách máy móc vào `load` cho mọi trường hợp.

### 9.3. `document.readyState`

```js
console.log(document.readyState);
```

Ba trạng thái:

| Giá trị | Ý nghĩa khái quát |
| --- | --- |
| `loading` | Parser còn đang xử lý tài liệu. |
| `interactive` | HTML đã được parse; những deferred/module scripts có thể vẫn đang trong giai đoạn xử lý trước DOMContentLoaded. |
| `complete` | Tài liệu đạt trạng thái hoàn tất tải theo quy tắc tương ứng. |

Đặc biệt, **`interactive` không nhất thiết có nghĩa tất cả deferred/module scripts đã chạy xong**. Nếu script A phụ thuộc vào tác dụng của script B, vẫn cần hiểu lịch thực thi của hai script, không chỉ xét một chữ `interactive`.

### 9.4. Mẫu xử lý khi script có thể được nạp muộn

Một module hoặc script được chèn động có thể chạy **sau khi `DOMContentLoaded` đã phát**. Nếu lúc đó mới đăng ký listener, callback có thể không bao giờ được gọi.

Mẫu an toàn:

```js
function khoiTao() {
  const nut = document.querySelector("#nut-hanh-dong");

  if (!nut) return;

  nut.addEventListener("click", () => {
    console.log("Người dùng đã kích hoạt nút");
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", khoiTao, {
    once: true
  });
} else {
  khoiTao();
}
```

Điểm quan trọng:

- Nếu parser vẫn đang chạy: đợi `DOMContentLoaded`.
- Nếu parsing đã hoàn tất: thực thi ngay.
- Không dùng `setTimeout` cố định để đoán thời điểm.
- Không đăng ký nhiều lần nếu code có thể được gọi lặp theo vòng đời ứng dụng.

Trong một script classic ngoài được `defer` hợp lệ, bạn có thể khởi tạo trực tiếp sau parsing; mẫu trên đặc biệt hữu ích khi **script có thể được nạp theo nhiều con đường/thời điểm khác nhau**.

### 9.5. Script không bảo đảm ảnh và API nghiệp vụ đã sẵn sàng

Dù `DOMContentLoaded` đã xảy ra:

- Ảnh có thể đang tải.
- Một request `fetch` có thể chưa trả dữ liệu.
- Font web có thể chưa sẵn sàng.
- Component được thêm về sau có thể chưa tồn tại.
- Script `async` độc lập có thể chưa chạy.

Vì vậy, chọn **mốc cụ thể theo dữ liệu cần dùng**, không gom tất cả vào một khái niệm mơ hồ là “trang đã tải xong”.

---

## 10. CSS có ảnh hưởng thời điểm thực thi script không?

Chương có tên **CSS và JavaScript trong HTML**, nên cần nhìn cả quan hệ giữa stylesheet và script.

### 10.1. CSS không thay đổi trực tiếp DOM structure

```html
<link rel="stylesheet" href="./styles.css">
```

CSS thường điều khiển **cách trình bày**, không tạo/sửa node DOM chỉ vì stylesheet được tải.

Nếu một nút có trong DOM nhưng không thấy trên màn hình, hãy kiểm tra `hidden`, `display`, `visibility`, kích thước và lớp phủ, không kết luận selector DOM bị sai.

### 10.2. Stylesheet có thể trì hoãn việc chạy script

Một hiểu nhầm thường gặp là: “CSS không chặn HTML parser như script, vậy CSS không liên quan tới DOMContentLoaded”.

Thực tế tinh tế hơn.

Nếu một **stylesheet tải chậm đã được parser gặp trước script classic đồng bộ**, một số script cần chờ stylesheet hoàn tất trước khi thực thi vì script có thể đọc style tính toán được.

Ví dụ:

```html
<head>
  <link rel="stylesheet" href="./styles.css">
  <script src="./app.js"></script>
</head>
```

Trong tình huống này, tải `styles.css` chậm có thể **làm script phải chờ**, và vì script parser-blocking, HTML parsing cũng bị kéo dài gián tiếp.

### 10.3. `DOMContentLoaded` có thể bị ảnh hưởng gián tiếp bởi CSS

Bản thân `DOMContentLoaded` **không trực tiếp đợi mọi stylesheet** như một điều kiện đơn giản. Tuy nhiên, deferred scripts hoặc classic script có thể **đợi stylesheet đã gặp trước đó** theo quy tắc; vì `DOMContentLoaded` đợi các script cần thiết, thời điểm sự kiện có thể bị đẩy lùi **gián tiếp**.

Ví dụ:

```html
<head>
  <link rel="stylesheet" href="./styles.css">
  <script src="./app.js" defer></script>
</head>
```

Nếu stylesheet chặn quá trình thực thi script deferred trong tình huống tương ứng, `DOMContentLoaded` có thể đến muộn hơn.

**Đừng ghi quy tắc tuyệt đối “CSS không bao giờ ảnh hưởng DOMContentLoaded”.**

### 10.4. Inline `<style>` và stylesheet ngoài

Inline style:

```html
<style>
  body {
    font-family: system-ui, sans-serif;
  }
</style>
```

được chứa ngay trong HTML. Một stylesheet ngoài:

```html
<link rel="stylesheet" href="./styles.css">
```

có request hoặc cache tài nguyên riêng. Cũng như script, chọn cách tổ chức dựa trên bảo trì, reuse, cache, chính sách bảo mật và mục tiêu hiển thị.

Nhưng CSS và JS **không có cùng thuộc tính tải**: `async`/`defer` được dùng cho `<script>` theo cơ chế được định nghĩa; không đặt `defer` lên `<link rel="stylesheet">` rồi mong có nghĩa giống hệt.

### 10.5. Muốn kiểm tra tài nguyên nào chậm, mở Network

Khi trang bị chậm:

1. Mở Network trước khi reload.
2. Kiểm tra request stylesheet và script.
3. Xem loại tài nguyên, URL, HTTP status, thời gian và cache.
4. Thử mô phỏng mạng chậm trong môi trường phát triển.
5. Quan sát các mốc `DOMContentLoaded`/`load` nếu công cụ hiển thị.
6. So sánh trạng thái DOM tại những thời điểm hữu ích.

Không tối ưu “bằng trực giác” chỉ dựa vào vị trí thẻ trong source.

---

## 11. Quản lý phụ thuộc và thứ tự script

### 11.1. Thư viện classic trước, mã ứng dụng sau

Giả sử `library.js` cung cấp:

```js
window.lessonUtils = {
  formatLabel(value) {
    return String(value).trim();
  }
};
```

`app.js` gọi:

```js
console.log(window.lessonUtils.formatLabel("  HTML  "));
```

Nếu dùng `defer`:

```html
<script src="./library.js" defer></script>
<script src="./app.js" defer></script>
```

thì hai script classic ngoài chạy **theo thứ tự tài liệu** khi tải thành công.

Đừng đổi cả hai thành `async` rồi giả định không thể xảy ra race.

### 11.2. Inline classic đứng sau defer không nhất thiết chạy sau defer

Dễ nhầm:

```html
<head>
  <script src="./library.js" defer></script>

  <script>
    console.log(window.lessonUtils);
  </script>
</head>
```

Script inline classic thứ hai chạy **khi parser gặp nó**, trong khi `library.js` deferred **chưa chạy** vì parser chưa hoàn tất tài liệu.

Console có thể in:

```text
undefined
```

Dù script ngoài `library.js` được khai báo **ở dòng trước**.

**Quy tắc:** Thứ tự thẻ trong source chỉ đảm bảo thứ tự chạy trong những nhóm có quy tắc tương ứng, không phải giữa mọi kiểu script trộn lẫn.

### 11.3. Sửa bằng deferred external script

```html
<script src="./library.js" defer></script>
<script src="./app.js" defer></script>
```

hoặc tổ chức chương trình thành module với phụ thuộc tường minh:

```js
import { formatLabel } from "./library.js";

console.log(formatLabel("  HTML  "));
```

Một cách khác là đặt mã khởi tạo vào `DOMContentLoaded` khi phù hợp, nhưng vẫn phải xét khả năng thư viện có chạy thành công trước callback hay không.

### 11.4. Module import mô tả phụ thuộc tốt hơn

`app.js`:

```js
import { formatLabel } from "./library.js";

console.log(formatLabel("  HTML  "));
```

`library.js`:

```js
export function formatLabel(value) {
  return String(value).trim();
}
```

HTML:

```html
<script type="module" src="./app.js"></script>
```

Module graph biểu đạt **phụ thuộc qua import**, không dựa vào việc tên biến ngẫu nhiên có sẵn trên `window`.

### 11.5. Đường import tương đối với module, không luôn tương đối với HTML

Trong `app.js`:

```js
import { formatLabel } from "./library.js";
```

đường `./library.js` được giải quyết theo **URL của module `app.js`** trong trường hợp module ngoài, chứ không đơn giản là thư mục của trang HTML.

Cần phân biệt:

```html
<script type="module" src="./js/app.js"></script>
```

với import bên trong:

```js
import { formatLabel } from "./library.js";
```

Khi `app.js` nằm trong `/js/`, import thường trỏ tới `/js/library.js` theo cấu trúc URL module.

---

## 12. Progressive enhancement: HTML hữu ích trước, script bổ sung sau

Một trang tốt không nên biến mọi nội dung thành “chờ JS mới thấy” nếu có thể gửi sẵn HTML ngữ nghĩa.

### 12.1. Nên giữ liên kết thật

Nếu mục đích là điều hướng sang bài khác:

```html
<a href="/bai-hoc/html">Mở bài HTML</a>
```

Không cần thay bằng:

```html
<div onclick="location.href='/bai-hoc/html'">
  Mở bài HTML
</div>
```

Liên kết HTML có ngữ nghĩa `link`, có thể đi bằng Tab/Enter và có đường đích thật mà không cần script.

### 12.2. Dùng `<details>` cho nội dung mở rộng đơn giản

```html
<details>
  <summary>Gợi ý học bài</summary>
  <p>Hãy đọc các ví dụ trước khi làm bài tập.</p>
</details>
```

Đây là một tương tác HTML native. Không cần script chỉ để mở/đóng một đoạn nội dung đơn giản.

### 12.3. Nút chỉ dùng được nhờ JS phải có chiến lược sẵn sàng

Không nên gửi HTML như sau rồi không có fallback:

```html
<button type="button" id="nut-loc">
  Lọc bài học
</button>
```

nếu script lọc là một tệp bên ngoài có thể lỗi tải, và nút **không làm gì** khi thiếu JS.

Có hai chiến lược:

1. Dùng một form HTML GET/POST với server xử lý để tính năng cơ bản vẫn hoạt động.
2. Nếu chức năng thật sự chỉ tồn tại phía client, **chỉ hiển thị nút nâng cao sau khi gắn handler thành công**.

Ví dụ:

```html
<button type="button" id="nut-loc" hidden>
  Lọc bài học nâng cao
</button>

<script src="./enhance.js" defer></script>
```

`enhance.js`:

```js
const nut = document.querySelector("#nut-loc");

if (nut) {
  nut.addEventListener("click", () => {
    console.log("Thực hiện lọc giao diện");
  });

  nut.hidden = false;
}
```

Đây là một chiến lược **nâng cấp có kiểm soát**: khi script không tải, nút không hiện ra như một chức năng bấm được nhưng vô dụng.

### 12.4. `<noscript>` có vai trò gì?

```html
<noscript>
  <p>
    JavaScript đang không khả dụng.
    Bạn vẫn có thể đọc bài và mở các liên kết bên dưới.
  </p>
</noscript>
```

`<noscript>` cung cấp nội dung dự phòng trong những điều kiện script bị vô hiệu hóa/không được hỗ trợ theo quy tắc HTML. Nó **không phải bộ dò lỗi mọi loại script**.

Ví dụ, nếu JavaScript được bật nhưng `app.js` trả 404 hoặc gặp exception, nội dung `<noscript>` **không tự hiện** chỉ vì script ngoài bị lỗi.

Do đó, không thể coi `<noscript>` là giải pháp duy nhất cho mọi lỗi nạp JS. HTML cốt lõi vẫn nên có ý nghĩa và hoạt động độc lập.

### 12.5. Tránh giấu cả trang chờ JS nếu không cần

Một mẫu rủi ro:

```html
<main hidden id="noi-dung">
  <h1>Học HTML</h1>
  <p>Đây là bài học quan trọng.</p>
</main>
```

và chỉ bỏ `hidden` bằng JavaScript. Nếu script lỗi, người dùng có thể không đọc được gì.

Nếu nội dung **không thực sự cần JS để hiểu**, hãy để nó xuất hiện mặc định. Chỉ trì hoãn những phần chức năng nâng cao thực sự chưa sẵn sàng.

---

## 13. Sự kiện inline như `onclick` không giống script inline trong `<script>`

Hai cách viết sau đều liên quan đến JavaScript, nhưng cấu trúc khác nhau.

### 13.1. Handler inline

```html
<button type="button" onclick="alert('Xin chào')">
  Xin chào
</button>
```

Đây là mã trong **thuộc tính xử lý sự kiện**. Nó làm logic dính vào markup, khó bảo trì, và thường không phù hợp với **Content Security Policy (CSP)** nghiêm ngặt nếu không được cho phép.

### 13.2. Tách hành vi bằng `addEventListener()`

HTML:

```html
<button type="button" id="nut-xin-chao">
  Xin chào
</button>

<script src="./app.js" defer></script>
```

`app.js`:

```js
const nut = document.querySelector("#nut-xin-chao");

nut.addEventListener("click", () => {
  console.log("Xin chào!");
});
```

Cách này tách cấu trúc HTML khỏi logic ứng dụng và dễ kiểm thử thứ tự gắn handler.

### 13.3. Không có handler không có nghĩa button native hoàn toàn vô dụng

Một `<button type="submit">` trong form có thể **gửi form** mà không cần JavaScript. Một `<button type="reset">` có cơ chế reset theo HTML. Nhưng `<button type="button">` chỉ dùng cho hành động tùy biến thường cần handler khi có tương tác nghiệp vụ.

**Chọn `type` theo chức năng**, đặc biệt khi button nằm trong form. Nếu không chỉ định `type`, button có thể mặc định hoạt động như nút submit trong ngữ cảnh phù hợp.

### 13.4. Script không thay đổi HTML semantics của phần tử

Gắn `click` handler lên `<div>` không tự làm nó thành button có focus, phím Enter/Space và tên truy cập đầy đủ.

Nếu là hành động, dùng `<button>`; nếu điều hướng, dùng `<a href>`. Sau đó mới bổ sung JS nếu cần.

---

## 14. An toàn nội dung: CSP, XSS, SRI và nguồn script

Script có thể thao tác trang và dữ liệu trong phạm vi origin/quyền mà trang cung cấp. Vì vậy, lựa chọn nạp script không chỉ là vấn đề hiệu năng.

### 14.1. CSP có thể chặn inline script

Một Content Security Policy nghiêm ngặt có thể không cho chạy:

```html
<script>
  console.log("Inline JS");
</script>
```

hoặc handler inline:

```html
<button onclick="doSomething()">Bấm</button>
```

nếu không được chính sách cho phép.

CSP thường được cấu hình từ **HTTP response header** hoặc trong những tình huống thích hợp từ phần tử metadata. Các chiến lược phổ biến có thể dùng nguồn script được phép, **nonce** hoặc **hash** phù hợp.

Đừng giải quyết đơn giản bằng cách bật `unsafe-inline` trên mọi trang mà không đánh giá rủi ro.

### 14.2. Nonce không phải chuỗi tĩnh sao chép mãi

Bạn có thể thấy cú pháp:

```html
<script nonce="GIÁ_TRỊ_DO_MÁY_CHỦ_TẠO">
  console.log("Ví dụ minh họa cú pháp nonce");
</script>
```

Đây chỉ minh họa **vị trí của thuộc tính**. Một nonce dùng thật phải được tạo **khó dự đoán và phù hợp với CSP của từng response**, không phải chuỗi cố định copy vào mọi trang.

Không tự triển khai cơ chế nonce/hashing ngẫu hứng trong một trang học tĩnh chỉ để “qua CSP”.

### 14.3. Không đưa dữ liệu người dùng trực tiếp thành HTML thực thi

Rủi ro:

```js
container.innerHTML = userInput;
```

Nếu `userInput` không đáng tin cậy, nó có thể chứa markup nguy hiểm dẫn đến **cross-site scripting (XSS)** qua các cơ chế được trình duyệt hỗ trợ. Việc một số `<script>` được chèn bằng `innerHTML` không tự thực thi **không khiến toàn bộ thao tác an toàn**.

Nếu chỉ muốn hiển thị văn bản:

```js
container.textContent = userInput;
```

Nếu cần chèn HTML thật từ nguồn không tin cậy, phải có quy trình sanitization/trust phù hợp và được kiểm chứng.

### 14.4. Subresource Integrity (SRI)

Khi dùng một script ngoài từ nơi phân phối tài nguyên, có thể gặp:

```html
<script
  src="https://cdn.example.org/lib.js"
  integrity="sha384-GIA_TRI_HASH_THUC_TE"
  crossorigin="anonymous"
></script>
```

Thuộc tính `integrity` yêu cầu trình duyệt xác minh **hash của nội dung tài nguyên**. Giá trị `GIA_TRI_HASH_THUC_TE` ở đây **không phải hash hợp lệ để đem chạy**; phải tạo đúng hash từ nội dung đã kiểm chứng.

SRI giúp phát hiện nội dung tài nguyên bị thay đổi ngoài ý muốn, nhưng:

- Không thay thế CSP.
- Không thay thế việc tin cậy nhà cung cấp thư viện.
- Không làm script nguy hiểm trở thành an toàn.
- Có những điều kiện CORS riêng với tài nguyên cross-origin.
- Hash phải được cập nhật nếu nội dung tệp thay đổi.

### 14.5. Không công khai bí mật trong JavaScript client

Tệp JS ngoài và inline đều được gửi tới máy khách; người dùng có thể xem chúng trong DevTools.

Đừng đặt **mật khẩu máy chủ, khóa API bí mật, token quản trị** vào script rồi nghĩ rằng “để trong file `.js` riêng” sẽ giấu được.

### 14.6. Kiểm tra request và chính sách trong Console/Network

Nếu script không chạy, một trong những nguyên nhân có thể là:

- URL sai hoặc tài nguyên 404.
- Server trả nội dung không phải JavaScript.
- MIME type bị từ chối, đặc biệt với module.
- Lỗi CORS của module cross-origin.
- CSP chặn tải/chạy.
- SRI hash không khớp.
- Script có lỗi cú pháp hoặc exception khi chạy.
- Script chạy đúng nhưng selector không tìm được DOM.

Dùng **thông báo thực tế trong Console và Network** để phân biệt, không vội đoán rằng `defer` bị hỏng.

---

## 15. Bài thực hành hoàn chỉnh: ba tệp và ba lịch chạy

Hãy tạo **ba tệp trong cùng một thư mục**:

```text
thuc-hanh-script/
├── index.html
├── app.js
└── metrics.js
```

Đây là **mã nguồn thực hành**, không cần thư viện ngoài, server nghiệp vụ hay công cụ build. Có thể mở `index.html` trực tiếp để quan sát script classic; nếu triển khai sang module/import trong bài nâng cao, nên dùng HTTP server local phù hợp.

Mục tiêu thực hành:

- Một script classic **nội tuyến trong head** chạy khi parser chưa tạo `<main>`.
- Một script ngoài **`defer`** gắn chức năng khi DOM đã parse.
- Một script ngoài **`async`** ghi log độc lập, thứ tự so với các log khác có thể thay đổi.
- Một script classic **nội tuyến cuối body** thấy được các phần tử đã xuất hiện trước đó.
- `DOMContentLoaded` và `load` được ghi log.
- Nội dung HTML chính vẫn **đọc được khi không có JavaScript**.
- Chỉ hiển thị nút nâng cao khi handler đã được gắn.

### 15.1. Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thực hành thời điểm chạy JavaScript</title>

  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      line-height: 1.6;
    }

    a:focus-visible,
    button:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    button {
      padding: 0.5rem 0.75rem;
      font: inherit;
    }

    .khung {
      border: 1px solid #777;
      padding: 1rem;
      border-radius: 0.5rem;
    }
  </style>

  <script>
    console.log(
      "1. Inline head",
      document.readyState,
      document.querySelector("#noi-dung")
    );

    document.addEventListener("DOMContentLoaded", () => {
      console.log(
        "4. DOMContentLoaded",
        document.readyState
      );
    });

    window.addEventListener("load", () => {
      console.log("5. Window load", document.readyState);
    });
  </script>

  <script src="./app.js" defer></script>
  <script src="./metrics.js" async></script>
</head>

<body>
  <header>
    <h1>Kiểm tra lịch chạy script</h1>
    <p>
      Bản HTML cơ bản luôn có nội dung và liên kết.
      JavaScript chỉ bổ sung nút thao tác.
    </p>
  </header>

  <main id="noi-dung">
    <section class="khung" aria-labelledby="bai-hoc">
      <h2 id="bai-hoc">Danh sách bài học</h2>

      <ul id="danh-sach">
        <li>HTML ngữ nghĩa</li>
        <li>CSS căn bản</li>
      </ul>

      <p>
        <a href="#ghi-chu">Đến ghi chú cuối trang</a>
      </p>

      <button type="button" id="nut-them" hidden>
        Thêm bài JavaScript
      </button>

      <p id="trang-thai" role="status">
        Có hai bài học ban đầu.
      </p>

      <noscript>
        <p>
          JavaScript không khả dụng. Danh sách và
          liên kết cơ bản vẫn có thể sử dụng.
        </p>
      </noscript>
    </section>

    <section id="ghi-chu">
      <h2>Ghi chú kiểm thử</h2>
      <p>
        Mở Console và tải lại để quan sát thứ tự.
        Thử chế độ mạng chậm trong Network.
      </p>
    </section>
  </main>

  <footer>
    <p>Không có dữ liệu nào được gửi tới máy chủ.</p>
  </footer>

  <script>
    console.log(
      "2. Inline cuối body",
      document.readyState,
      Boolean(document.querySelector("#noi-dung"))
    );
  </script>
</body>
</html>
```

### 15.2. Tệp `app.js` — `defer`

```js
console.log(
  "3. app.js defer",
  document.readyState,
  Boolean(document.querySelector("#noi-dung"))
);

const danhSach = document.querySelector("#danh-sach");
const nutThem = document.querySelector("#nut-them");
const trangThai = document.querySelector("#trang-thai");

if (danhSach && nutThem && trangThai) {
  nutThem.addEventListener("click", () => {
    const daCo = danhSach.querySelector(
      'li[data-them-boi-js="true"]'
    );

    if (daCo) {
      trangThai.textContent =
        "Bài JavaScript đã có trong danh sách.";
      return;
    }

    const li = document.createElement("li");
    li.dataset.themBoiJs = "true";
    li.textContent = "JavaScript cơ bản";
    danhSach.append(li);

    trangThai.textContent =
      "Đã thêm bài JavaScript vào danh sách.";
  });

  nutThem.hidden = false;
}
```

`app.js` truy vấn các node trong body. Với `defer`, khi file được tải và thực thi thành công, parser đã hoàn thành cấu trúc HTML.

### 15.3. Tệp `metrics.js` — `async`

```js
console.log(
  "metrics.js async",
  document.readyState,
  Boolean(document.querySelector("#noi-dung"))
);
```

Script này chỉ quan sát trạng thái và ghi log. Nó **không truy cập thuộc tính của một node giả định chắc chắn tồn tại**, vì thời điểm chạy của async không được bảo đảm so với HTML parser.

### 15.4. Kết quả nào ổn định, kết quả nào không?

Trong cấu trúc ba tệp, những quan hệ quan trọng:

- Script inline **trong head** chạy trước khi `<main id="noi-dung">` được parser tạo.
- Script inline **cuối body** thấy `<main>` vì HTML phía trên đã được phân tích.
- `app.js` với `defer` chạy **sau khi parser hoàn thành** và **trước `DOMContentLoaded`**.
- `DOMContentLoaded` đến sau script deferred tương ứng.
- `load` đến sau giai đoạn tải tài nguyên mà nó cần đợi theo quy tắc.
- `metrics.js` với `async` có thể chạy ở nhiều vị trí khác nhau trong chuỗi log.

Một lần chạy có thể cho kết quả gần như:

```text
1. Inline head loading null
metrics.js async loading false
2. Inline cuối body loading true
3. app.js defer interactive true
4. DOMContentLoaded interactive
5. Window load complete
```

Một lần khác có thể cho:

```text
1. Inline head loading null
2. Inline cuối body loading true
3. app.js defer interactive true
4. DOMContentLoaded interactive
metrics.js async complete true
5. Window load complete
```

**Hai bảng chỉ là những khả năng minh họa, không phải chuỗi duy nhất phải xuất hiện**. Đặc biệt, nhãn số `"1"`, `"2"`, `"3"`, `"4"`, `"5"` chỉ giúp nhận dạng log, **không được dùng như bằng chứng bắt buộc thứ tự chạy của `metrics.js`**. Thứ tự thật phụ thuộc tài nguyên, cache, mạng và scheduler.

### 15.5. Thử bằng bàn phím

1. Mở trang và nhấn `Tab` tới liên kết “Đến ghi chú cuối trang”.
2. Nhấn `Enter`, kiểm tra fragment navigation hoạt động.
3. Nhấn `Tab` tới nút “Thêm bài JavaScript” nếu script đã chạy.
4. Nhấn `Enter` hoặc `Space` để thêm mục.
5. Kiểm tra thông báo `role="status"` có nội dung được cập nhật.
6. Tắt JS và **reload**: nút nâng cao không hiện, nhưng heading, danh sách và link vẫn ở đó.

### 15.6. Vì sao nút có `hidden` từ đầu?

Nếu `app.js` không tải hoặc gặp lỗi trước khi gắn listener, nút không giả vờ cung cấp một chức năng mà trang không thực hiện được. HTML cơ bản không cần nút đó để đọc nội dung.

Chú ý: nếu trang có script bị lỗi **sau** khi đã mở nút hoặc trạng thái ứng dụng thay đổi, cần đánh giá tình huống riêng. `hidden` lúc đầu chỉ là một phần của chiến lược nâng cấp, không phải cơ chế phòng mọi lỗi JavaScript.

---

## 16. Dùng DevTools xác minh lịch nạp và thực thi

### 16.1. Console: đọc sự kiện và lỗi

Mở **Console** và reload trang thực hành. Quan sát:

- `Inline head` có thấy `#noi-dung` không?
- `Inline cuối body` có thấy main không?
- `app.js defer` chạy trước hay sau `DOMContentLoaded`?
- `metrics.js async` chạy lúc `readyState` nào?
- Có `404`, `SyntaxError`, `ReferenceError` hoặc CSP/CORS error không?

Nếu log `async` luôn xuất hiện cùng một vị trí trong vài lần thử, **không suy rằng nó có thứ tự được bảo đảm**. Hãy đổi điều kiện tải để thấy khả năng khác.

### 16.2. Network: tệp nào được yêu cầu?

Trong Network:

1. Bật ghi request nếu cần.
2. Reload.
3. Lọc theo JS hoặc tìm `app.js`, `metrics.js`.
4. Xem URL, HTTP status, loại nội dung và thời gian tải.
5. Chọn request để xem Response (nội dung file nếu có).
6. Thử tắt cache trong lúc DevTools mở nếu công cụ hỗ trợ.
7. Thử throttling để mô phỏng mạng chậm.

Tệp `app.js` có thể tải chậm mà DOM phía trước vẫn được parser tạo; nhưng `DOMContentLoaded` phải đợi script `defer` liên quan thực thi xong theo quy tắc.

### 16.3. Thử chặn riêng `app.js`

Nếu DevTools có tính năng **Request Blocking**, chặn `app.js` rồi reload.

Kỳ vọng:

- Nội dung HTML chính vẫn có.
- Nút “Thêm bài JavaScript” vẫn `hidden`.
- `metrics.js` có thể chạy nếu nó không bị chặn.
- Console/Network báo lỗi tải script theo cách của công cụ.
- `DOMContentLoaded` vẫn có thể xảy ra sau khi trình duyệt xử lý lỗi tải của script liên quan; không chờ vô hạn chỉ vì file lỗi.

### 16.4. Thử chặn riêng `metrics.js`

Nếu chỉ chặn `metrics.js`:

- `app.js` vẫn có thể gắn handler, mở nút.
- Danh sách cơ bản vẫn hoạt động.
- Log của metrics không xuất hiện.
- Trang không nên thất bại vì script đo lường độc lập gặp lỗi.

Đó là lý do script không thiết yếu thường không nên nằm trên đường phụ thuộc bắt buộc của chức năng cốt lõi.

### 16.5. Disable JavaScript khác Request Blocking

**Disable JavaScript** khiến mã JS không chạy theo cơ chế của trình duyệt, nhưng HTML/CSS vẫn được parse và hiển thị.

**Request Blocking một tệp JS** chỉ mô phỏng việc tài nguyên đó không tải được; những script khác vẫn có thể hoạt động.

Hai phép thử có ích cho hai loại rủi ro khác nhau.

### 16.6. Elements: phân biệt HTML nguồn và DOM động

Trong View Source của `index.html`, button đã có sẵn nhưng **mang thuộc tính `hidden`**. Script `app.js` không tạo button, mà:

- Gắn listener.
- Đặt `hidden = false`.
- Khi nhấn, tạo một `<li>` mới.

Nếu kiểm tra Elements sau thao tác, DOM có `<li data-them-boi-js="true">` mà source ban đầu chưa có.

**Hãy phân biệt:** phần tử do parser tạo từ source, phần tử vốn có nhưng được script đổi thuộc tính, và phần tử mới được script tạo bằng `createElement()`.

### 16.7. Performance: thời gian chạy code là vấn đề khác với tải file

Network giúp biết **file tải lúc nào**. Performance (nếu công cụ hỗ trợ) giúp phân tích **CPU làm gì** khi code chạy, chẳng hạn một task JavaScript dài làm chậm tương tác.

Một file đã tải rất nhanh vẫn có thể chạy code nặng và làm giao diện giật. `defer` không tự biến code nặng thành nhẹ.

---

## 17. Các tình huống lỗi cần nhận diện

### 17.1. `Cannot read properties of null`

Nguồn:

```html
<head>
  <script>
    document.querySelector("#nut").addEventListener("click", xuLy);
  </script>
</head>
<body>
  <button id="nut" type="button">Bấm</button>
</body>
```

**Nguyên nhân khả dĩ:** Script chạy trước khi button được parser tạo.

Sửa bằng một trong các cách:

```html
<script src="./app.js" defer></script>
```

hoặc đợi DOM sẵn sàng trong script nội tuyến phù hợp:

```html
<script>
  document.addEventListener("DOMContentLoaded", () => {
    const nut = document.querySelector("#nut");
    if (nut) nut.addEventListener("click", xuLy);
  });
</script>
```

Với hai cách, vẫn phải bảo đảm hàm `xuLy` tồn tại trong đúng phạm vi lúc được gọi.

### 17.2. `ReferenceError` dù script thư viện đứng trước trong HTML

Nguồn:

```html
<script src="./library.js" defer></script>
<script>
  doSomethingFromLibrary();
</script>
```

Inline classic có thể chạy **trước** script deferred. Đổi mã khởi tạo thành một script ngoài `defer` theo thứ tự hoặc dùng module import.

### 17.3. Async chạy trước DOM

```html
<script src="./widget.js" async></script>
```

Nếu `widget.js` giả định:

```js
document.querySelector("#panel").textContent = "...";
```

mà `#panel` xuất hiện sau trong tài liệu, đôi lúc sẽ lỗi.

Sửa bằng **`defer`** nếu đây là script khởi tạo giao diện classic, hoặc cho chính widget đợi phần tử/DOM phù hợp.

### 17.4. `defer` inline không làm điều mong đợi

```html
<head>
  <script defer>
    console.log(document.body);
  </script>
</head>
```

Đây là inline classic, không nhận lịch trì hoãn như external classic `defer`. Chuyển thành script ngoài `defer` hoặc dùng listener `DOMContentLoaded`.

### 17.5. `DOMContentLoaded` handler không chạy

Một script được thêm rất muộn:

```js
document.addEventListener("DOMContentLoaded", khoiTao);
```

có thể đăng ký sau khi sự kiện đã phát.

Sửa bằng mẫu `document.readyState` ở mục 9.

### 17.6. Script module bị từ chối trên `file://`

Có thể do quy tắc module loading/origin/CORS. Thử lại với local HTTP server phù hợp; kiểm tra Console và đường module import.

### 17.7. `src` trả HTML thay vì JavaScript

Nếu server cấu hình đường dẫn sai, một URL `.js` có thể trả **trang lỗi HTML**. Trình duyệt có thể từ chối thực thi do MIME type hoặc cho lỗi parse.

Kiểm tra trong Network:

- URL yêu cầu.
- HTTP status.
- `Content-Type`.
- Response thực.
- Thông báo Console.

Đừng đổi `async` thành `defer` để che vấn đề **tài nguyên không đúng**.

### 17.8. CSP chặn script nội tuyến

Thông báo Console có thể chỉ ra CSP không cho inline script hoặc event handler.

Sửa ở kiến trúc: chuyển code sang nguồn được cho phép, hoặc sử dụng nonce/hash theo chính sách được thiết kế an toàn. Không coi việc vô hiệu hóa CSP là cách sửa mặc định.

### 17.9. Script chạy hai lần

Có thể do:

- Cùng file được thêm hai thẻ `<script>`.
- Framework chèn thêm script.
- Code khởi tạo được gọi lại nhưng không có guard.
- Listener được gắn nhiều lần.
- Tính năng hot reload trong môi trường phát triển.

Kiểm tra số thẻ trong DOM:

```js
const scripts = [
  ...document.querySelectorAll("script[src]")
];

console.table(scripts.map((s) => ({ src: s.src })));
```

Đây chỉ là một bằng chứng: một module hoặc script có thể được nạp qua cơ chế khác, còn danh sách thẻ trong DOM không chứng minh chính xác số lần mã nghiệp vụ chạy. Kiểm tra thêm log/breakpoint.

---

## 18. Bảng chọn nhanh phương án nhúng script

| Tình huống | Phương án đáng cân nhắc | Lý do |
| --- | --- | --- |
| Một đoạn minh họa rất ngắn chạy sau nội dung trong HTML | Inline classic cuối body | Đơn giản, thấy DOM đã xuất hiện trước. |
| Ứng dụng classic ngoài cần DOM đã parse | `<script src="./app.js" defer>` | Không chặn parser như script classic đồng bộ, chạy trước DOMContentLoaded. |
| Hai script classic ngoài phụ thuộc thứ tự | Hai thẻ `defer` theo thứ tự | Giữ trình tự thực thi khi tải thành công. |
| Script đo lường độc lập | `<script src="./metrics.js" async>` | Không cần chờ theo thứ tự của script khác. |
| Ứng dụng dùng `import/export` | `<script type="module" src="./main.js">` | Phụ thuộc tường minh, lịch xử lý module. |
| Module độc lập cần chạy khi module graph sẵn sàng | Module có `async`, sau khi đánh giá timing | Có thể chạy vào thời điểm không cố định so với DOM. |
| Tính năng chuyển trang | `<a href>` thay vì JavaScript bắt buộc | Điều hướng native, vẫn chạy không JS. |
| Form gửi dữ liệu thông thường | `<form>` với method/action và button submit | Dùng hành vi HTML native. |
| Nội dung mở rộng đơn giản | `<details>/<summary>` | Không cần script. |
| JS bổ sung chức năng không thiết yếu | Nút `hidden` ban đầu, hiện sau khi gắn handler | Không hiển thị tác vụ không hoạt động. |

**Đây là gợi ý lựa chọn cho tình huống thường gặp**, không phải danh sách bắt buộc cho mọi kiến trúc hiện đại. Khi sử dụng một framework, hệ thống build, bundler, CSP hoặc loader riêng, cần hiểu **HTML cuối cùng** mà trình duyệt nhận và lịch thực thi thực tế.

---

## 19. Ma trận kiểm thử

| Mã | Thử nghiệm | Kết quả cần quan sát |
| --- | --- | --- |
| JS-01 | Inline classic trong head truy vấn main ở body | Có thể trả `null` vì parser chưa đến main. |
| JS-02 | Inline classic cuối body truy vấn main phía trên | Main đã tồn tại. |
| JS-03 | Script classic ngoài `defer` truy vấn main | Có main khi script chạy thành công. |
| JS-04 | Script `async` truy vấn main ngay | Kết quả có thể khác giữa các điều kiện tải. |
| JS-05 | Hai classic deferred scripts có phụ thuộc | Chạy theo thứ tự tài liệu. |
| JS-06 | Hai classic async scripts có phụ thuộc | Thứ tự không được bảo đảm. |
| JS-07 | Inline classic có `defer` trong head | Không tự trì hoãn như external defer. |
| JS-08 | Module thường trong head | Chạy theo lịch module sau parsing. |
| JS-09 | Module cross-origin không có CORS hợp lệ | Có thể bị từ chối; kiểm tra Console/Network. |
| JS-10 | `DOMContentLoaded` cùng script `defer` | Sự kiện đến sau khi deferred script liên quan chạy. |
| JS-11 | Đăng ký `DOMContentLoaded` sau khi sự kiện đã xảy ra | Listener không tự được gọi lại; dùng readyState guard. |
| JS-12 | Chặn `app.js` | Nút nâng cao không hiện; HTML cơ bản vẫn đọc được. |
| JS-13 | Chặn `metrics.js` | Tính năng chính không phụ thuộc metrics. |
| JS-14 | Tắt JavaScript và reload | Link/heading/danh sách/details HTML vẫn dùng được. |
| JS-15 | Mô phỏng mạng chậm | Quan sát thứ tự request và log, không suy từ một lần chạy. |
| JS-16 | Chèn `onclick` nhưng CSP cấm inline | Kiểm tra thông báo CSP, chuyển sang thiết kế phù hợp. |
| JS-17 | Tải sai URL JS | Network/Console cho biết 404/MIME lỗi. |
| JS-18 | Kiểm tra keyboard nút JS | Tab/Enter/Space hoạt động khi handler đã có. |
| JS-19 | Kiểm tra `role="status"` khi nhấn nút | Thông báo trạng thái được cập nhật bằng văn bản. |
| JS-20 | Truy vấn `script[src]` trong DOM | Xác định URL script sau khi browser resolve. |

---

## 20. Bài tập thực hành

Hãy tự trả lời trước khi đọc đáp án. Các tên file dưới đây là giả định cho bài thực hành; nếu chạy mã, tạo tệp tương ứng trong thư mục thử nghiệm riêng.

### Bài 1 — Phân biệt nội tuyến và ngoài

Cho ba đoạn:

```html
<script>console.log("A");</script>
<script src="./a.js"></script>
<script type="module" src="./main.js"></script>
```

Đoạn nào là script nội tuyến? Đoạn nào là script ngoài? Đoạn nào là module?

### Bài 2 — Vì sao `querySelector` trả null?

```html
<head>
  <script>
    console.log(document.querySelector("#bai-hoc"));
  </script>
</head>
<body>
  <h1 id="bai-hoc">Học HTML</h1>
</body>
```

Giải thích nguyên nhân và đưa ra **hai cách sửa** khác nhau mà không dùng `setTimeout`.

### Bài 3 — Giữ thứ tự phụ thuộc

Trang có hai tệp `library.js` và `app.js`. `app.js` gọi `window.library.run()` ngay khi chạy. Hãy viết hai thẻ script trong head sao cho `app.js` chạy sau `library.js` khi cả hai tải thành công, không dùng module.

### Bài 4 — `async` phù hợp không?

Một tệp `analytics.js` chỉ gửi một sự kiện đo lường, không cần DOM và không phụ thuộc script khác. Một tệp `form.js` phải tìm các control trong form ở body và gắn listener.

Hãy chọn `async` hoặc `defer` hợp lý cho mỗi tệp và giải thích.

### Bài 5 — Bẫy inline `defer`

```html
<head>
  <script defer>
    console.log(document.body);
  </script>
</head>
```

Vì sao dòng này không bảo đảm body có sẵn? Hãy viết lại với `DOMContentLoaded`.

### Bài 6 — Thứ tự script trộn lẫn

```html
<head>
  <script src="./library.js" defer></script>
  <script>
    console.log(window.library);
  </script>
</head>
```

Có bảo đảm `window.library` tồn tại không? Nếu không, hãy đề xuất cấu trúc khác.

### Bài 7 — `DOMContentLoaded` và `load`

Trang có nhiều ảnh lớn. Script chỉ cần gắn click handler lên một button đã có trong HTML.

Nên chờ `DOMContentLoaded` hay `load`? `DOMContentLoaded` có đợi toàn bộ ảnh tải xong không?

### Bài 8 — Module và `defer`

```html
<script type="module" src="./main.js" defer></script>
```

`defer` có phải điều kiện bắt buộc để module đợi parsing không? Viết cú pháp ngắn hơn và giải thích một khác biệt giữa module và classic script.

### Bài 9 — Node có thể không tồn tại khi dùng async

```html
<script src="./highlight.js" async></script>
```

Trong `highlight.js`:

```js
document.querySelector("#tieu-de").classList.add("noi-bat");
```

Vì sao code có thể lỗi khi mạng rất nhanh hoặc cache? Có hai hướng sửa nào?

### Bài 10 — Progressive enhancement

Một trang có:

```html
<button type="button" id="loc-bai">Lọc bài</button>
<script src="./filter.js" defer></script>
```

Nút chỉ hoạt động nếu script chạy. Hãy chỉnh HTML và JS sao cho khi `filter.js` lỗi tải, người dùng không thấy một nút có vẻ hoạt động nhưng bấm không có kết quả. Nêu thêm một phương án nếu việc lọc có thể thực hiện trên server.

### Bài 11 — Đọc lịch chạy từ thực hành ba tệp

Dựa vào ví dụ mục 15:

1. Log inline trong head có thấy `#noi-dung` không?
2. Log inline cuối body có thấy `#noi-dung` không?
3. `app.js` chạy trước hay sau `DOMContentLoaded`?
4. `metrics.js` có chắc chắn chạy trước `app.js` không?
5. Nút “Thêm bài JavaScript” còn xuất hiện khi JS bị tắt và reload không?
6. Nội dung nào còn có ích khi JS không chạy?

### Bài 12 — CSP và mã không tin cậy

Một ứng dụng dùng:

```html
<button onclick="save()">Lưu</button>
```

và:

```js
container.innerHTML = userInput;
```

Nêu ít nhất **hai rủi ro** và đề xuất cấu trúc phù hợp hơn cho nút cùng cách đưa văn bản người dùng vào DOM.

### Bài 13 — Lỗi tải tài nguyên module

```html
<script
  type="module"
  src="https://cdn.example.org/app.js"
></script>
```

Console báo lỗi CORS hoặc MIME. Chỉ thay `type="module"` thành classic có phải một cách sửa đúng trong mọi trường hợp không? Hãy nêu các điều cần kiểm tra.

### Bài 14 — CSS và DOMContentLoaded

Trang khai báo:

```html
<link rel="stylesheet" href="./slow.css">
<script src="./app.js" defer></script>
```

Một bạn nói: “`DOMContentLoaded` không đợi CSS, nên stylesheet chậm chắc chắn không ảnh hưởng thời điểm sự kiện.”

Giải thích vì sao nhận xét đó có thể sai và nêu một cách kiểm tra.

### Bài 15 — Script nạp muộn

Một loader chèn script sau khi người dùng đã tương tác. File đó chứa:

```js
document.addEventListener("DOMContentLoaded", khoiTao);
```

Nhưng `khoiTao()` không chạy. Hãy sửa bằng `readyState` để hoạt động cả trước và sau mốc DOMContentLoaded.

### Bài 16 — Kế hoạch kiểm thử thực tế

Đề xuất tối thiểu **tám phép kiểm** cho trang HTML có `app.js` defer và `metrics.js` async. Phải có: Network, Console, điều kiện tải chậm, thứ tự thực thi, no-JS, chặn một script, keyboard và accessibility.

---

## 21. Đáp án tự đối chiếu

### Đáp án bài 1

```html
<script>console.log("A");</script>
```

là script classic nội tuyến.

```html
<script src="./a.js"></script>
```

là script classic ngoài, đồng bộ theo mô hình thông thường.

```html
<script type="module" src="./main.js"></script>
```

là **module ngoài**. Module có lịch xử lý khác classic và hỗ trợ `import/export`.

### Đáp án bài 2

Script classic nội tuyến trong head chạy khi parser chưa tạo `<h1>` ở body, nên selector có thể trả `null`.

Cách 1: dùng script ngoài `defer`:

```html
<script src="./app.js" defer></script>
```

Cách 2: đăng ký `DOMContentLoaded`:

```html
<script>
  document.addEventListener("DOMContentLoaded", () => {
    const h1 = document.querySelector("#bai-hoc");
    console.log(h1);
  });
</script>
```

Hoặc đặt script classic cuối body sau h1.

### Đáp án bài 3

```html
<script src="./library.js" defer></script>
<script src="./app.js" defer></script>
```

Trong nhóm classic outside defer, thứ tự thực thi theo tài liệu được giữ nếu tải thành công.

### Đáp án bài 4

Phương án thông dụng:

```html
<script src="./analytics.js" async></script>
<script src="./form.js" defer></script>
```

Analytics độc lập có thể dùng async. Form code cần DOM đã parse nên dùng defer. Đây không phải quy tắc tuyệt đối: nếu analytics cần DOM hoặc form code có cơ chế chờ riêng, phải điều chỉnh.

### Đáp án bài 5

`defer` không trì hoãn inline classic như external classic.

```html
<script>
  document.addEventListener("DOMContentLoaded", () => {
    console.log(document.body);
  });
</script>
```

Script ở head đăng ký callback; callback chạy khi DOM đã parse.

### Đáp án bài 6

**Không bảo đảm.** Inline classic chạy khi parser gặp nó; `library.js` deferred chạy sau parsing.

Sửa:

```html
<script src="./library.js" defer></script>
<script src="./app.js" defer></script>
```

với `app.js` gọi API thư viện; hoặc dùng module import tường minh.

### Đáp án bài 7

Chọn `DOMContentLoaded` hoặc dùng `defer` cho script classic ngoài vì chỉ cần DOM đã được parser tạo. `DOMContentLoaded` **không đợi mọi ảnh tải xong**. Đợi `load` có thể làm gắn handler muộn không cần thiết.

### Đáp án bài 8

Không cần `defer`:

```html
<script type="module" src="./main.js"></script>
```

Module bình thường có lịch thực thi trì hoãn theo cơ chế module; module có phạm vi riêng, hỗ trợ `import/export` và sử dụng strict mode.

### Đáp án bài 9

`async` có thể chạy **trước khi parser tạo `#tieu-de`**, nên `querySelector()` trả null, tiếp đó truy cập `.classList` gây lỗi.

Hai hướng:

```html
<script src="./highlight.js" defer></script>
```

hoặc để script tự kiểm tra DOM readiness trước khi thao tác:

```js
function toMau() {
  document.querySelector("#tieu-de")?.classList.add("noi-bat");
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", toMau, {
    once: true
  });
} else {
  toMau();
}
```

### Đáp án bài 10

HTML:

```html
<button id="loc-bai" type="button" hidden>
  Lọc bài
</button>
<script src="./filter.js" defer></script>
```

`filter.js`:

```js
const nut = document.querySelector("#loc-bai");

if (nut) {
  nut.addEventListener("click", () => {
    console.log("Thực hiện lọc");
  });

  nut.hidden = false;
}
```

Nếu script không tải, nút vẫn ẩn. Nếu có thể lọc qua server, một `<form action="/tim-kiem" method="get">` với `input` và nút submit là phương án **HTML native có thể hoạt động không cần JS**.

### Đáp án bài 11

1. Inline head chạy trước khi main được parse, thường log `null`.
2. Inline cuối body thấy main, log `true`.
3. `app.js` defer chạy **trước `DOMContentLoaded`** khi file thành công.
4. Không, `metrics.js` async có thứ tự không cố định so với defer.
5. Không, nút `hidden` không được bỏ khi không có JS.
6. Heading, đoạn văn, danh sách, link và phần nội dung tĩnh vẫn có thể đọc/dùng.

### Đáp án bài 12

Hai rủi ro:

- Handler `onclick` inline gây khó bảo trì và có thể bị CSP nghiêm ngặt chặn.
- `innerHTML = userInput` có thể khiến HTML không tin cậy được parse, tạo nguy cơ XSS.

Sửa:

```html
<button type="button" id="nut-luu">Lưu</button>
```

```js
document.querySelector("#nut-luu").addEventListener("click", save);
container.textContent = userInput;
```

Mã minh họa giả định hàm `save` có sẵn. Nếu nút liên quan tác vụ phải hoạt động không JS, cần thiết kế form/backend phù hợp hoặc chỉ hiện nút khi handler sẵn sàng.

### Đáp án bài 13

Không. Phải kiểm tra:

- Module URL có trả nội dung JavaScript thật không?
- `Content-Type` có phù hợp không?
- CDN có cấu hình CORS cho origin của trang không?
- CSP có cho phép nguồn script đó không?
- SRI nếu có có khớp không?
- Đường `import` của module có hợp lệ và được cấp quyền không?
- Có đang thử từ `file://` gây giới hạn môi trường không?

Đổi loại script có thể phá `import/export`, scope và lịch thực thi; đây không phải cách sửa nguyên nhân CORS/MIME đúng đắn.

### Đáp án bài 14

CSS tải chậm có thể trì hoãn việc thực thi script phụ thuộc trước đó; script `defer` và các script phù hợp còn liên quan tới thời điểm `DOMContentLoaded`. Vì vậy, `DOMContentLoaded` có thể bị **ảnh hưởng gián tiếp** bởi stylesheet.

Kiểm tra bằng Network throttling, quan sát timing stylesheet/script và mốc DOMContentLoaded; so sánh khi stylesheet có/không có trong môi trường thử.

### Đáp án bài 15

```js
function khoiTao() {
  console.log("Khởi tạo khi DOM sẵn sàng");
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", khoiTao, {
    once: true
  });
} else {
  khoiTao();
}
```

Nếu DOM còn đang parse thì đợi; nếu đã qua mốc parser hoàn tất, chạy ngay.

### Đáp án bài 16

Một checklist:

1. Mở Network và reload, kiểm tra `app.js`/`metrics.js` có request thành công.
2. Quan sát Console: inline head chưa có main, inline cuối body có main.
3. Xác nhận `app.js` defer chạy trước DOMContentLoaded.
4. Mô phỏng mạng chậm, kiểm tra async không có thứ tự cố định.
5. Chặn `metrics.js`, xác nhận tính năng chính vẫn hoạt động.
6. Chặn `app.js`, xác nhận nút tăng cường không xuất hiện nhưng HTML cơ bản vẫn đọc được.
7. Tắt JS rồi reload, kiểm tra liên kết và nội dung HTML hoạt động.
8. Dùng Tab/Enter/Space với nút khi app.js sẵn sàng.
9. Kiểm tra Accessibility pane: button có tên đúng và trạng thái `role="status"` được cập nhật.
10. Thử response script lỗi HTTP/MIME/CSP và ghi bằng chứng từ Console/Network.
11. Thử zoom lớn và CSS lỗi: link và heading vẫn đọc được.
12. Đảm bảo script không làm mất focus hay thay các node không cần thiết khi tăng cường.

---

## 22. Checklist trước khi triển khai

1. **Script là classic hay module?** Chọn `type` đúng mục tiêu.
2. **Mã nằm trong HTML hay file ngoài?** Dùng `src` đúng, không đặt inline content bên trong cùng thẻ có `src`.
3. **Script cần phần tử nào trong DOM?** Phân tích xem node đã được parser tạo khi code chạy chưa.
4. **Có cần chạy đồng bộ chặn parser không?** Tránh nếu không có lý do cụ thể.
5. **Classic app.js có dùng `defer` thích hợp không?** Khi cần toàn bộ HTML đã parse.
6. **Có dùng `async` chỉ cho script độc lập không?** Tránh race giữa các script phụ thuộc.
7. **Có nhầm `defer` inline classic không?** Nó không có tác dụng như `defer` external classic.
8. **Có hiểu `async` + `defer` không?** Không coi hai thuộc tính là kết hợp đảm bảo mọi ưu điểm.
9. **Module có cần `defer` không?** Thường không; hiểu lịch xử lý module mặc định.
10. **Module import có đúng URL/CORS/MIME không?** Kiểm tra trên môi trường HTTP phù hợp.
11. **Có phụ thuộc thứ tự script khác không?** Dùng deferred classic scripts có thứ tự hoặc module import.
12. **Có dùng DOMContentLoaded đúng chỗ không?** Nếu script chạy muộn, kiểm tra `readyState` trước khi đăng ký.
13. **Có nhầm DOMContentLoaded với load không?** Không đợi ảnh nếu chỉ cần DOM.
14. **Stylesheet có thể trì hoãn script không?** Kiểm tra ảnh hưởng gián tiếp của CSS lên timing.
15. **Code có thêm event handler quá sớm/quá muộn không?** Đặt đúng vòng đời.
16. **HTML có nội dung cốt lõi mà không JS không?** Heading, text, link, form cơ bản nên có giá trị độc lập.
17. **Nút JS-only có được nâng cấp khi script sẵn sàng không?** Không tạo UI “bấm vô dụng”.
18. **Có dùng phần tử HTML native đúng chức năng không?** Link cho điều hướng, button cho hành động.
19. **CSP/SRI/CORS có được cấu hình đúng và an toàn không?** Không bỏ bảo vệ chỉ để script chạy.
20. **Có tránh chèn HTML không tin cậy không?** Ưu tiên `textContent` khi chỉ cần văn bản.
21. **Có kiểm tra Network/Console trước khi đoán lỗi không?** URL, request, response, MIME, CSP.
22. **Đã thử chặn từng script và tắt JS rồi reload chưa?** Hai phép thử tìm hai loại phụ thuộc khác nhau.
23. **Đã thử bàn phím và công nghệ hỗ trợ chưa?** Tính năng JS bổ sung phải vẫn có ngữ nghĩa và focus phù hợp.
24. **Đã đo hoạt động CPU khi script chạy chưa?** Không coi `async`/`defer` là giải pháp cho mọi tác vụ JS nặng.

---

## 23. Tài liệu tham khảo

- [MDN – The `<script>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script): `src`, `type`, `async`, `defer`, `nomodule`, `integrity`, `crossorigin` và các thuộc tính liên quan.
- [MDN – `DOMContentLoaded`](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): quan hệ giữa parsing, deferred scripts, modules và stylesheets.
- [MDN – `Document.readyState`](https://developer.mozilla.org/en-US/docs/Web/API/Document/readyState): các trạng thái `loading`, `interactive` và `complete`.
- [MDN – JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules): `import/export`, module scope, URL và vấn đề môi trường local.
- [MDN – `HTMLScriptElement`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLScriptElement): thuộc tính và hành vi của script element trong DOM.
- [MDN – Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): chính sách tải/chạy mã, inline script, nonce và hash.
- [MDN – Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity): xác minh nội dung tài nguyên ngoài bằng hash.
- [WHATWG HTML Living Standard – The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element): thuật toán xử lý script, classic scripts, modules và các thuộc tính.
- [WHATWG HTML Living Standard – Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): trình phân tích HTML và quan hệ với script.
- [Chrome DevTools – Network](https://developer.chrome.com/docs/devtools/network/): kiểm tra request, response và thời điểm tải tài nguyên.
- [Chrome DevTools – JavaScript debugging](https://developer.chrome.com/docs/devtools/javascript/): breakpoint và quan sát khi script thực thi.

**Ghi nhớ cốt lõi:** **Script nội tuyến** chứa mã ngay trong HTML; **script ngoài** lấy mã qua `src`. Với script **classic**, loại đồng bộ có thể chặn parser, `defer` trì hoãn thực thi đến sau HTML parsing và giữ thứ tự giữa các script deferred tương ứng, còn `async` chạy khi tài nguyên sẵn sàng mà không bảo đảm thứ tự. **Module** có mô hình import và lịch thực thi riêng. Để trang WEB_HTML đáng tin cậy, hãy **giữ nội dung thiết yếu trong HTML ngữ nghĩa**, chỉ dùng JavaScript để nâng cấp hành vi cần thiết, và xác minh timing bằng **Console, Network, thử tải chậm, tắt JS rồi reload** thay vì đoán theo vị trí thẻ trong mã nguồn.
