# Script cổ điển không `async` hoặc `defer` và ảnh hưởng tới parser

Trong mô-đun **WEB_HTML**, mục tiêu là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và có cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Để trang vẫn sử dụng được khi mạng chậm hoặc một tài nguyên bị lỗi, tác giả phải hiểu trình duyệt **phân tích HTML, tạo DOM và tải tài nguyên theo thời gian**. Một trong những điểm ảnh hưởng mạnh tới quá trình đó là **vị trí và cách tải JavaScript**.

Ở chương **CSS và JavaScript trong HTML**, bài này tập trung vào một tình huống cụ thể: **script cổ điển (*classic script*) được khai báo trong HTML mà không có `async` hoặc `defer`**. Khi gặp một script loại này trong lúc phân tích tài liệu, trình duyệt thường phải **tạm dừng việc xây dựng DOM từ các token tiếp theo** để tải (nếu script ngoài) và thực thi JavaScript. Vì thế, một script nhỏ ở đầu trang có thể khiến nội dung phía sau chưa được parser tạo thành node, còn một file JavaScript chậm có thể kéo dài thời gian người dùng nhìn thấy trang chưa hoàn chỉnh.

**Ý tưởng cốt lõi:** **HTML nguồn đã chứa một phần tử không có nghĩa DOM của phần tử đó đã tồn tại tại thời điểm script đang chạy.** Hãy phân biệt *đã có trong source*, *parser đã đi qua token*, *DOM đã có node*, *tài nguyên đã được tải* và *trang đã hiển thị*.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **classic script** trong `<script>` và phân biệt script **inline** với script **ngoài** qua `src`.
2. Mô tả tiến trình **parser gặp script không `async`/`defer` → tạm dừng phân tích → tải/thực thi → tiếp tục parse** trong trường hợp thông thường.
3. Giải thích vì sao một script chạy trong `head` có thể không tìm thấy một phần tử nằm ở `body` phía sau.
4. Dự đoán **thứ tự thực thi** của nhiều script cổ điển đồng bộ và những giới hạn khi script mạng tải lỗi.
5. Phân biệt **parser-blocking** với **render-blocking**, và hiểu vai trò của stylesheet gặp trước script.
6. Giải thích tác động lên `DOMContentLoaded`, `load` và `document.readyState`.
7. So sánh hành vi cốt lõi của classic script **không thuộc tính**, **`defer`**, **`async`**, **`type="module"`** và script được chèn bằng DOM API.
8. Sửa lỗi truy vấn DOM quá sớm mà không cần thêm các khoảng chờ thời gian tùy ý.
9. Kiểm tra tiến trình trong **DevTools → Network, Performance, Elements và Console**, phân biệt thời điểm tải file với thời điểm thực thi.
10. Thiết kế trang HTML có nội dung, liên kết và biểu mẫu cốt lõi **không phụ thuộc JavaScript**; dùng script cho tăng cường tùy chọn.
11. Làm bài thực hành về dự đoán log, DOM và thời điểm sự kiện, kèm lời giải tự đối chiếu.

## 2. Nhận diện classic script

Một phần tử `script` có thể chứa mã trực tiếp hoặc trỏ tới file JavaScript:

```html
<!-- Classic script inline. -->
<script>
  console.log("Mã nằm ngay trong tài liệu HTML");
</script>

<!-- Classic script bên ngoài, tải từ file riêng. -->
<script src="/assets/app.js"></script>
```

Khi không khai báo `type="module"` hoặc một loại script khác, phần tử `script` mặc định thường được xử lý như **classic JavaScript script**; `type="text/javascript"` là cách khai báo truyền thống nhưng thường không cần thiết trong HTML hiện đại.

Trong bài này, cụm **“không `async` hoặc `defer`”** có nghĩa là đang xét dạng:

```html
<script src="/assets/app.js"></script>
```

và dạng inline:

```html
<script>
  // Mã chạy khi parser xử lý phần tử này.
</script>
```

Khái niệm **parser-blocking** trong các ví dụ chính áp dụng cho **script cổ điển được parser chèn khi phân tích tài liệu**, không mặc định áp dụng y hệt cho mọi script được tạo bằng `document.createElement("script")` hoặc script module.

### 2.1. Các phần của thẻ `script`

| Phần | Ý nghĩa |
| --- | --- |
| `<script>` | Bắt đầu một phần tử script. |
| `src="/assets/app.js"` | Chỉ định tài nguyên script ở ngoài. |
| Không có `src` | Mã thường được viết trực tiếp giữa hai thẻ `script` và `</script>`. |
| Không có `async`/`defer` | Trong bối cảnh parser-inserted classic script thông thường, script có tính **chặn tiến trình phân tích**. |
| `</script>` | Thẻ đóng bắt buộc trong cú pháp HTML thông thường; `script` không phải phần tử void. |

Đừng viết:

```html
<!-- Không nên dùng dạng tự đóng này trong tài liệu text/html. -->
<script src="/assets/app.js" />
```

Trong cú pháp HTML, `<script>` **không tự đóng** như `<img>`. Dấu `/>` không có nghĩa giống XHTML; source thiếu `</script>` có thể khiến parser xử lý phần nội dung phía sau không như dự kiến.

### 2.2. Script cổ điển khác script module

```html
<!-- Classic script: phạm vi trọng tâm của bài. -->
<script src="/assets/classic.js"></script>

<!-- Module script: có cơ chế tải và thứ tự thực thi khác. -->
<script type="module" src="/assets/main.js"></script>
```

Script module có semantics của ECMAScript modules, `import`/`export`, cơ chế tải dependency và hành vi thực thi mặc định **không giống** classic script đồng bộ. Không áp quy tắc “không có `defer` thì chặn parser ngay” cho **mọi** thẻ `script` bất kể `type`.

### 2.3. Script và phần tử hiển thị là hai loại nội dung khác nhau

`script` không tạo ra một hộp giao diện như `p` hoặc `button`. Nhưng **mã chạy bên trong nó** có thể sửa DOM, thay CSS class, thêm văn bản, khởi tạo request hoặc cài listener.

Điều đó có nghĩa **không nhìn thấy phần tử script** không phải bằng chứng script không ảnh hưởng khả năng hiển thị của cả trang.

## 3. Mô hình parser: gặp classic script đồng bộ thì xảy ra gì?

Trong một tài liệu HTML bình thường, parser đọc token theo một chuỗi logic. Khi đến một **classic script được parser chèn** mà không `async`/`defer`, nó thường phải:

1. Ghi nhận vị trí script trong quá trình phân tích.
2. Nếu có `src`, bảo đảm tài nguyên script được lấy về trước khi chạy (hoặc xử lý lỗi tải).
3. Chờ một số điều kiện khác có thể chặn script, ví dụ stylesheet chặn script đã gặp trước đó.
4. Thực thi JavaScript khi sẵn sàng.
5. **Tiếp tục phân tích các token HTML còn lại** sau khi script hoàn tất.

Sơ đồ khái niệm:

```mermaid
flowchart TD
  A["Parser đang đọc HTML"] --> B{"Gặp classic script không async/defer?"}
  B -->|Không| C["Tiếp tục dựng DOM theo token"]
  B -->|Có| D["Tạm dừng parser"]
  D --> E{"Script có src?"}
  E -->|Có| F["Lấy script từ cache/mạng; xử lý nếu lỗi"]
  E -->|Không| G["Mã inline đã có trong HTML"]
  F --> H["Chờ điều kiện chặn script nếu có"]
  G --> H
  H --> I["Thực thi JavaScript"]
  I --> J["Parser tiếp tục với HTML phía sau"]
  C --> K["Dựng thêm node"]
  J --> K
```

**Chặn parser** ở đây chủ yếu nói tới luồng **tree construction** từ HTML chính: các phần tử ở phía sau chưa nhất thiết được tạo trong DOM, dù trình duyệt có thể **đã tải trước một số tài nguyên** bằng những cơ chế tối ưu riêng.

### 3.1. Ví dụ nhìn thấy rõ thứ tự

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Thứ tự parser và script</title>
  </head>
  <body>
    <p id="before">Đã xuất hiện trước script.</p>

    <script>
      console.log("before?", !!document.querySelector("#before"));
      console.log("after?", !!document.querySelector("#after"));
    </script>

    <p id="after">Xuất hiện sau script.</p>
  </body>
</html>
```

Với tài liệu này được phân tích bình thường, Console dự kiến:

```text
before? true
after? false
```

Tại thời điểm script chạy:

- Parser đã xử lý `<p id="before">`, nên `#before` có trong DOM.
- Parser **chưa đi qua** `<p id="after">`, nên `#after` chưa có.
- Sau khi script kết thúc, parser tiếp tục và tạo `#after`.

Nếu mở Console **sau khi trang tải xong** rồi gõ `document.querySelector("#after")`, bạn sẽ thấy phần tử tồn tại. Hai kết quả **không mâu thuẫn**: truy vấn được thực hiện ở **hai thời điểm khác nhau**.

### 3.2. Parser tạm dừng không phải DOM bị đóng băng

Trong lúc một script chạy, **chính script đó vẫn có thể sửa DOM đã tồn tại**:

```html
<p id="status">Đang chuẩn bị...</p>

<script>
  document.querySelector("#status").textContent =
    "Đã cập nhật trong lúc parser tạm dừng.";
</script>

<p id="later">Nội dung được parser xử lý sau script.</p>
```

Sự tạm dừng nói về **parser chưa xử lý tiếp markup**, không cấm JavaScript gán `textContent`, thêm node hoặc thay class. JavaScript có thể khiến DOM hiện tại khác HTML nguồn từ rất sớm.

### 3.3. Script ngoài chậm có thể giữ parser lâu hơn

```html
<h1>Trang học HTML</h1>
<script src="/assets/slow-example.js"></script>
<main id="content">
  <h2>Bài học đầu tiên</h2>
  <p>Nội dung cần đọc.</p>
</main>
```

Trong bối cảnh script ngoài chưa có trong cache và tải chậm, parser có thể **phải chờ file script được tải hoặc thất bại** trước khi tạo các node `main` phía sau. Người dùng đã nhận được một phần HTML nhưng nội dung tiếp theo chưa được parser đưa vào DOM.

Không nên tuyên bố trình duyệt “chắc chắn không tải bất kỳ thứ gì phía sau script”: có cơ chế **preload scanner/speculative parser** có thể phát hiện sớm tài nguyên ở đoạn HTML chưa được tree builder xử lý. Đây là tối ưu **tìm/tải tài nguyên**, không đồng nghĩa phần tử đã được đưa vào DOM chính.

## 4. Script đặt trong `head` và DOM phía sau

Một lỗi phổ biến là đặt JavaScript trong `head` rồi truy vấn một phần tử ở `body` chưa được parser tạo:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Ví dụ lỗi DOM chưa có</title>
    <script>
      const button = document.querySelector("#save-button");
      console.log(button); // null trong luồng parse này.
    </script>
  </head>
  <body>
    <button id="save-button" type="button">Lưu</button>
  </body>
</html>
```

Tại vị trí script trong `head`, parser chưa đọc đến `<button id="save-button">`, nên `querySelector` trả `null`. Nếu lập tức viết `button.addEventListener(...)`, JavaScript có thể ném lỗi do cố truy cập thuộc tính trên `null`.

### 4.1. Sửa bằng cách đặt script sau phần tử cần dùng

```html
<button id="save-button" type="button">Lưu</button>

<script>
  const button = document.querySelector("#save-button");

  button.addEventListener("click", () => {
    console.log("Nút đã được kích hoạt.");
  });
</script>
```

Parser đã tạo nút trước khi thực thi script inline. Đây là một cách **đơn giản** nếu script nhỏ và bạn có thể kiểm soát vị trí nó được xuất bản.

Tuy nhiên, mẫu này chỉ minh họa gắn listener. Nếu nút “Lưu” là thao tác quan trọng, ứng dụng thật phải có cơ chế lưu có kết quả đúng, không chỉ ghi log. Với chức năng gửi form, ưu tiên `<button type="submit">` trong `form` hợp lệ để trang hoạt động cơ bản **không cần script**.

### 4.2. Sửa bằng cách chờ `DOMContentLoaded`

```html
<head>
  <meta charset="utf-8">
  <script>
    document.addEventListener("DOMContentLoaded", () => {
      const button = document.querySelector("#save-button");
      if (!button) return;

      button.addEventListener("click", () => {
        console.log("Đã kích hoạt nút.");
      });
    });
  </script>
</head>
<body>
  <button id="save-button" type="button">Lưu</button>
</body>
```

Đây là **đoạn minh họa được rút từ tài liệu đầy đủ**, không phải một file HTML hoàn chỉnh độc lập vì không có `<!doctype html>` hoặc `<html>`.

Khi mã đăng ký listener chạy **trong quá trình parser đang phân tích**, sự kiện `DOMContentLoaded` chưa xảy ra, nên callback có thể chờ đến lúc HTML được parse xong. Đây là một giải pháp hợp lý để tách script ra khỏi vị trí của phần tử.

**Lưu ý:** Với script có thể được tải/chạy **sau `DOMContentLoaded`** (ví dụ do loader động), chỉ đăng ký listener lúc đó sẽ bỏ lỡ sự kiện. Khi cần hỗ trợ cả hai thời điểm, dùng `document.readyState` như phần sau.

### 4.3. Không sửa bằng cách “đợi 2 giây”

```js
// Không đáng tin: mạng và thời điểm parse không tuân theo 2 giây.
setTimeout(() => {
  const button = document.querySelector("#save-button");
}, 2000);
```

Trên máy nhanh, chờ vô ích; trên máy chậm, 2 giây có thể chưa đủ. **Thời điểm lifecycle** như `DOMContentLoaded` hoặc vị trí chèn script phù hợp đáng tin hơn một con số tự đặt.

## 5. Script cổ điển **inline** cũng chặn parser

Nhiều người chỉ nghĩ file JS ngoài mới chặn parser vì phải tải qua mạng. Thực tế, **mã inline classic** ở vị trí parser đang phân tích cũng có thể giữ parser tại chỗ trong lúc chạy:

```html
<p>Trước script.</p>

<script>
  // Minh họa công việc đồng bộ; không nên sử dụng kiểu này thật.
  let total = 0;
  for (let i = 0; i < 1_000_000; i++) {
    total += i;
  }
  console.log(total);
</script>

<p>Sau script.</p>
```

Không có request mạng cho **phần code inline**, nhưng JavaScript **thực thi đồng bộ** trên luồng xử lý chính liên quan tới parser; nội dung phía sau chưa được phân tích cho đến khi mã hoàn tất.

### 5.1. Đừng đặt vòng lặp nặng ở đầu tài liệu

Một script dài hoặc xử lý nặng có thể:

- Làm chậm việc tạo DOM phía sau.
- Chiếm main thread, trì hoãn phản hồi tương tác.
- Kéo lùi các cơ hội vẽ/cập nhật giao diện tùy trình duyệt.
- Khiến người dùng mạng chậm hoặc thiết bị yếu thấy trang chưa hoàn chỉnh.

Đừng cố giải quyết bằng cách chuyển toàn bộ logic sang một `<script>` inline dài hơn. Cần **giảm công việc đồng bộ**, chia nhỏ tác vụ khi có cơ chế phù hợp, và ưu tiên đưa nội dung HTML thiết yếu vào markup có thể đọc ngay.

### 5.2. `async` và `defer` trên inline classic script không có tác dụng như script ngoài

```html
<!-- Không dùng để trì hoãn một inline classic script. -->
<script defer>
  console.log("Tôi không được defer chỉ vì thuộc tính này.");
</script>
```

Với **classic inline script không có `src`**, `async`/`defer` **không cung cấp hành vi trì hoãn/tải bất đồng bộ** như trên classic external script. Hãy hiểu đúng điều kiện của từng thuộc tính, thay vì cứ thêm `defer` lên mọi thẻ.

Module script inline có semantics riêng; đừng áp dụng nguyên xi quy tắc classic inline cho `<script type="module">`.

## 6. Stylesheet gặp trước script có thể khiến script phải chờ CSS

Không chỉ JavaScript ảnh hưởng đến tốc độ xây dựng DOM. Một **stylesheet chặn script** được gặp trước classic parser-blocking script có thể làm script **đợi stylesheet sẵn sàng**, ngay cả khi bản thân file JS đã được tải.

Xem ví dụ:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>CSS và classic script</title>
    <link rel="stylesheet" href="/assets/site.css">
    <script src="/assets/app.js"></script>
  </head>
  <body>
    <h1>Trang học HTML</h1>
    <p>Nội dung chính của trang.</p>
  </body>
</html>
```

Giả sử `site.css` tải chậm, còn `app.js` được cache và tải nhanh. Trong trường hợp stylesheet **có điều kiện chặn script đang áp dụng**, trình duyệt có thể cần **chờ CSS** trước khi thực thi `app.js`. Vì parser chờ script, phần `body` ở phía sau cũng bị chậm theo.

### 6.1. Mối quan hệ nhân quả

```mermaid
flowchart TD
  A["Parser đọc link stylesheet"] --> B["Trình duyệt bắt đầu tải CSS"]
  A --> C["Parser tới classic script không defer/async"]
  C --> D["Parser dừng tại script"]
  D --> E["Tải JS nếu có src"]
  B --> F["CSS cần thiết sẵn sàng"]
  E --> G["Chờ điều kiện script-blocking stylesheet"]
  F --> G
  G --> H["Chạy JS"]
  H --> I["Tiếp tục parse body"]
```

Không nên hiểu rằng mọi request CSS và JS **luôn tải tuần tự**. Trình duyệt có thể bắt đầu tải các tài nguyên song song; điều quan trọng ở đây là **điều kiện cho phép script thực thi và parser tiến tiếp**.

### 6.2. Phân biệt parser-blocking và render-blocking

| Cơ chế | Đang ngăn điều gì? | Ví dụ thông thường |
| --- | --- | --- |
| **Parser-blocking** | Tiến trình phân tích/đưa các token HTML tiếp theo vào DOM. | Classic parser-inserted script không `async`/`defer`. |
| **Render-blocking** | Một số cơ hội trình bày nội dung ra màn hình trước khi tài nguyên sẵn sàng. | Stylesheet áp dụng cho môi trường đang hiển thị, trong những điều kiện thường gặp. |
| **Script-blocking stylesheet** | Việc **thực thi** một số script phải đợi stylesheet gặp trước đó. | `link rel="stylesheet"` trong `head` trước classic script. |
| **Main-thread blocking** | Khả năng xử lý tác vụ/phản hồi khi công việc JS dài đang chạy. | Vòng lặp hoặc xử lý đồng bộ nặng trong script. |

Các cơ chế này **có thể chồng lên nhau**. Không đồng nhất “chặn parser” với “không cho bất kỳ pixel nào xuất hiện”. Trình duyệt có thể đã hiển thị một phần nội dung trước đó theo chính sách của nó; nhưng parser chưa thể xây xong phần HTML phía sau script cho tới khi điều kiện chặn kết thúc.

### 6.3. Stylesheet ở sau script không phải điều kiện chặn đã gặp trước

```html
<script src="/assets/first.js"></script>
<link rel="stylesheet" href="/assets/later.css">
```

Trong luồng parse thông thường, stylesheet chưa gặp tại thời điểm script đầu thực thi **không thể được coi là stylesheet đã gặp trước để buộc script ấy chờ**, dù trình duyệt có thể phát hiện tài nguyên sớm bằng preload scanner. Không xây dựng chiến lược dựa vào việc trình duyệt “tình cờ” tải stylesheet sớm.

### 6.4. Thuộc tính `media` của stylesheet

```html
<link rel="stylesheet"
      href="/assets/print.css"
      media="print">
```

Một stylesheet dành cho in có thể không chặn trình bày ở màn hình theo cách stylesheet `media="all"` làm, nhưng quy tắc tải, điều kiện media và chặn script có các chi tiết triển khai cần kiểm chứng. Khi tối ưu hiệu năng, **kiểm tra môi trường và DevTools thực tế**, không suy luận rằng mọi `link rel="stylesheet"` chặn giống nhau trong mọi điều kiện.

## 7. Thứ tự chạy khi có nhiều classic script đồng bộ

Các classic parser-inserted scripts **không `async`/`defer`** thông thường được thực thi theo **thứ tự parser gặp chúng**:

```html
<script src="/assets/config.js"></script>
<script src="/assets/helpers.js"></script>
<script src="/assets/app.js"></script>
```

Trong tình huống tải và thực thi thành công, code từ `config.js` hoàn tất trước `helpers.js`, và `helpers.js` hoàn tất trước `app.js`. Đây là lý do mô hình script cổ điển đồng bộ từng được dùng để nạp thư viện phụ thuộc thứ tự.

### 7.1. Một ví dụ không cần file ngoài

```html
<script>
  window.courseConfig = { title: "HTML cơ bản" };
  console.log("1: đã tạo cấu hình");
</script>

<script>
  console.log("2:", window.courseConfig.title);
</script>

<script>
  document.documentElement.dataset.courseReady = "yes";
  console.log("3: đã đánh dấu trạng thái");
</script>
```

Khi parser gặp lần lượt ba script này, Console dự kiến:

```text
1: đã tạo cấu hình
2: HTML cơ bản
3: đã đánh dấu trạng thái
```

**Cẩn thận:** `window.courseConfig` là biến/thuộc tính toàn cục do ví dụ tạo; trong sản phẩm thực, tùy kiến trúc, không nên đưa quá nhiều dữ liệu và hàm vào global scope. Script module thường giúp quản lý phụ thuộc tốt hơn.

### 7.2. Script ngoài bị lỗi tải có phá toàn bộ HTML không?

```html
<h1>Bài học HTML</h1>
<script src="/assets/khong-ton-tai.js"></script>
<p>Đoạn văn vẫn thuộc HTML tiếp theo.</p>
```

Nếu request JS thất bại (ví dụ HTTP 404), script đó **không thể thực thi thành công**, nhưng HTML parser không mặc nhiên vĩnh viễn ngừng đọc phần còn lại của tài liệu. Sau khi lỗi được xác định và xử lý theo quy tắc tải script, parser có thể tiếp tục.

Tuy nhiên, một file JS đang **mắc kẹt ở request chậm** có thể trì hoãn tiến trình đáng kể trước khi trình duyệt xác định kết quả. Vì thế nội dung phía sau script không nên là **con đường duy nhất** để thực hiện tác vụ quan trọng khi có thể chọn cách bố trí tốt hơn.

### 7.3. Exception trong script và parser

```html
<script>
  console.log("Trước lỗi");
  throw new Error("Lỗi minh họa");
  // Dòng sau trong cùng script sẽ không chạy.
  console.log("Không đến đây");
</script>

<p id="after-error">Tài liệu HTML tiếp tục.</p>
```

Một exception chưa được bắt làm kết thúc **luồng thực thi đang lỗi** và thường được báo ở Console. Nó **không biến phần sau của HTML thành mã JavaScript** hay mặc nhiên cấm parser tiếp tục; `#after-error` vẫn có thể được tạo. Nhưng nếu script chịu trách nhiệm khởi tạo tính năng thiết yếu, tính năng đó có thể không dùng được.

**Bài học thiết kế:** HTML cốt lõi phải đủ hữu ích trước, JavaScript bổ sung chức năng có phương án lỗi.

### 7.4. `async` không có nghĩa “theo thứ tự source”

Nếu đổi các thẻ trên thành:

```html
<script async src="/assets/config.js"></script>
<script async src="/assets/helpers.js"></script>
<script async src="/assets/app.js"></script>
```

các script ngoài có thể thực thi khi từng tài nguyên sẵn sàng, nên **không đảm bảo theo thứ tự khai báo**. Nếu `app.js` cần một biến do `config.js` tạo, việc chỉ chuyển tất cả thành `async` có thể gây race condition.

## 8. `DOMContentLoaded`, `load` và `document.readyState`

Ba cơ chế thường được dùng để xác định “trang đã sẵn sàng”, nhưng chúng **không có cùng ý nghĩa**.

| Cơ chế | Ý nghĩa thực hành |
| --- | --- |
| `document.readyState === "loading"` | Tài liệu vẫn đang được parser phân tích. |
| `document.readyState === "interactive"` | Parser đã hoàn thành việc phân tích tài liệu; các deferred/module scripts có thể còn đang chạy/chờ, tùy thời điểm. |
| `DOMContentLoaded` | DOM ban đầu đã được phân tích và những script `defer`/module có liên quan đã hoàn tất theo quy tắc; không chờ mọi ảnh tải xong. |
| `document.readyState === "complete"` | Trang và các công việc tải liên quan tới sự kiện `load` đã tới giai đoạn hoàn tất theo thuật toán trình duyệt. |
| `window.load` | Sự kiện khi tài liệu và các tài nguyên được sự kiện này chờ đã tải hoàn tất hoặc thất bại, theo các quy tắc tương ứng. |

### 8.1. Classic script đồng bộ làm `DOMContentLoaded` đến muộn hơn

Nếu parser phải chờ script ngoài trước khi dựng phần HTML còn lại, **`DOMContentLoaded` chưa thể xảy ra cho đến khi parser hoàn tất**. Vì vậy, dù sự kiện này không trực tiếp yêu cầu tất cả ảnh tải xong, một classic script đồng bộ chậm nằm trên đường parse vẫn có thể trì hoãn nó đáng kể.

```html
<script src="/assets/slow-classic.js"></script>
<p>Nội dung ở sau script.</p>

<script>
  document.addEventListener("DOMContentLoaded", () => {
    console.log("DOM đã được phân tích.");
  });
</script>
```

Trong ví dụ, listener `DOMContentLoaded` được đăng ký **sau script chậm**, nhưng trước khi parser hoàn tất. Không nên đợi sự kiện để khắc phục độ trễ do script không cần thiết ở đầu tài liệu: listener chỉ chạy **sau khi việc parse đã qua các điểm chặn**.

### 8.2. `DOMContentLoaded` không cần chờ mọi ảnh

```html
<img
  src="/images/large-illustration.jpg"
  alt="Sơ đồ cấu trúc HTML"
  width="800"
  height="450">

<script>
  document.addEventListener("DOMContentLoaded", () => {
    console.log("DOM ready; ảnh có thể vẫn đang tải.");
  });
</script>
```

Tại `DOMContentLoaded`, ảnh có thể chưa tải xong. Nếu tác vụ yêu cầu kích thước tự nhiên hoặc dữ liệu ảnh đã tải, cần kiểm tra trạng thái `complete`/`naturalWidth` hoặc chờ sự kiện thích hợp của ảnh; còn nếu chỉ gắn listener vào DOM, **không cần đợi `window.load`**.

### 8.3. Stylesheet và `DOMContentLoaded`: ảnh hưởng gián tiếp

Một stylesheet **không tự động** khiến `DOMContentLoaded` chờ tất cả CSS như một điều kiện độc lập trong mọi trường hợp. Nhưng **deferred script hoặc classic script chờ stylesheet đã gặp trước** có thể khiến sự kiện này trễ theo. Phải hiểu chuỗi phụ thuộc:

```text
CSS chậm
   ↓
Script cần chờ CSS
   ↓
Parser hoặc deferred execution bị trì hoãn
   ↓
DOMContentLoaded có thể trễ
```

Không kết luận “CSS không ảnh hưởng `DOMContentLoaded`” chỉ từ định nghĩa ngắn của sự kiện.

### 8.4. Một bộ khởi tạo hoạt động khi mã chạy trước hoặc sau DOM sẵn sàng

Khi code có thể được thực thi bởi loader hoặc chèn động sau khi tài liệu đã parse xong:

```js
function initPage() {
  const form = document.querySelector("#search-form");
  if (!form) return;

  // Chỉ tăng cường giao diện khi cần;
  // form HTML vẫn có action và method gốc.
  form.dataset.initialized = "true";
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initPage, {
    once: true
  });
} else {
  initPage();
}
```

Vì không có JavaScript nào có thể chạy chen vào **giữa việc kiểm tra `readyState` và đăng ký listener trong cùng một tác vụ đồng bộ**, mẫu này tránh bỏ lỡ `DOMContentLoaded` do race ngay tại hai lệnh đó. Khi được gọi nhiều lần trong một ứng dụng phức tạp, vẫn cần thiết kế `initPage()` **idempotent** hoặc kiểm soát khởi tạo lặp.

### 8.5. Bảng thời điểm tham khảo

Giả sử tài liệu:

```html
<script>
  console.log("A", document.readyState);
</script>
<p>Nội dung</p>
<script>
  document.addEventListener("DOMContentLoaded", () => {
    console.log("B", document.readyState);
  });
  window.addEventListener("load", () => {
    console.log("C", document.readyState);
  });
</script>
```

Trong trường hợp đơn giản, có thể quan sát:

```text
A loading
B interactive
C complete
```

Đây là **mẫu kết quả minh họa**, không phải cam kết rằng mọi tài liệu/loader sẽ luôn có cùng log hay chính xác từng khoảng thời gian. Hãy dùng `Performance`/`Console` trên tài liệu thực và hiểu ba trạng thái như các giai đoạn khác nhau.

## 9. So sánh cách tải `script` thường gặp

Để hiểu sâu script **không `async`/`defer`**, cần thấy nó khác những lựa chọn khác ở đâu:

| Cách khai báo | Parser phải chờ script? | Thứ tự thực thi theo source? | Quan hệ với thời điểm DOM parse |
| --- | --- | --- | --- |
| `<script src="/a.js"></script>` | **Thường có** đối với parser-inserted classic script. | **Có** giữa các classic scripts đồng bộ thành công. | Thực thi ngay tại vị trí parser gặp; DOM phía sau có thể chưa có. |
| `<script>…</script>` classic inline | **Có trong lúc chạy mã inline.** | **Có** theo vị trí token script. | Chỉ thấy DOM đã được phân tích tới đó, trừ node tự tạo. |
| `<script defer src="/a.js"></script>` | Không chặn parser theo cùng cách; có thể tải song song. | **Có** giữa deferred classic scripts theo thứ tự tài liệu. | Thực thi sau parse, trước `DOMContentLoaded`. |
| `<script async src="/a.js"></script>` | Không dừng parser chỉ để đợi file trước; chạy khi sẵn sàng. | **Không đảm bảo.** | Có thể chạy trước, trong hoặc sau khi parser hoàn tất. |
| `<script type="module" src="/m.js"></script>` | Không chặn parser theo kiểu classic đồng bộ mặc định. | Theo ngữ nghĩa/module graph và thuộc tính; không suy y hệt classic. | Thường deferred theo mặc định và có quan hệ với `DOMContentLoaded`. |
| Script tạo bằng DOM API | Không phải parser-inserted nên **không dừng HTML parser như thẻ nguồn đồng bộ**. | Phụ thuộc cách tạo, `async` và cơ chế loader. | Chạy theo thời điểm chèn/tải, có thể sau DOM ready. |

**Lưu ý:** Bảng là mô hình của **những trường hợp điển hình**. HTML Standard còn có các trường hợp script bất thường, parser fragment, tính chất async của script động, module graph và điều kiện trì hoãn sự kiện. Đừng biến bảng thành câu khẳng định tuyệt đối cho mọi biến thể.

### 9.1. Lựa chọn `defer` cho script cần DOM hoàn chỉnh

```html
<head>
  <script defer src="/assets/app.js"></script>
</head>
```

Với classic external script, `defer` cho phép tài nguyên được tải trong quá trình parser tiếp tục xây DOM và script được chạy sau khi parse xong, trước `DOMContentLoaded` theo quy tắc áp dụng. Đây thường là lựa chọn tốt cho code cần tìm phần tử trong `body` và muốn giữ trật tự giữa nhiều file deferred.

Nhưng **`defer` không đảm bảo logic ứng dụng tự đúng**: file có thể bị lỗi, URL sai, dependency thiếu hoặc code gây exception. Nó giải quyết **thời điểm parse tương đối**, không tự cung cấp phương án fallback.

### 9.2. Chọn `async` cho script độc lập

```html
<script async src="/assets/analytics.js"></script>
```

Nếu script **độc lập**, không cần DOM cụ thể lúc ban đầu, không dựa vào thứ tự chạy với file khác, `async` có thể phù hợp. Nhưng script có thể chạy ở những thời điểm khác nhau theo mạng/cache, nên nó phải tự xử lý dữ liệu/phần tử chưa có hoặc đã có.

Đặc biệt, **đừng dùng `async` cho một chuỗi file có phụ thuộc thứ tự nhưng không có loader quản lý phụ thuộc**.

### 9.3. `type="module"` không cần `defer` để có hành vi deferred mặc định

```html
<script type="module" src="/assets/main.js"></script>
```

Module script được xử lý khác classic script đồng bộ; mặc định nó không làm parser tạm dừng ngay theo cơ chế classic parser-blocking. Thuộc tính `defer` thường không mang ý nghĩa bổ sung như với classic script ngoài. `async` trên module có thể làm thay đổi cách thực thi; `import` còn tạo một **module dependency graph**.

Đây là bối cảnh đối chiếu, không phải bài thay thế hướng dẫn chi tiết về module loading.

### 9.4. Script ở cuối `body` là lựa chọn truyền thống

```html
<main>
  <h1>Khóa học HTML</h1>
  <p>Nội dung chính đã được parser xử lý.</p>
</main>
<script src="/assets/app.js"></script>
```

Khi script đồng bộ ở cuối body, phần **markup chính phía trước** đã được đưa vào DOM. Parser vẫn tạm dừng tại script đó (và `DOMContentLoaded` phải đợi nó), nhưng tác động lên **việc xây DOM nội dung cốt lõi ở phía sau** thường giảm nếu sau script chỉ còn các thẻ đóng.

Đặt cuối body **không biến script thành `defer`**, cũng không làm tác vụ main-thread nặng vô hại. Hãy chọn giải pháp dựa trên yêu cầu tải, thứ tự và hiệu năng thực.

## 10. Script được tạo bằng JavaScript không giống script do parser gặp trong source

Một trang có thể nạp mã bằng DOM API thay vì khai báo thẻ `script` trong HTML nguồn:

```js
const script = document.createElement("script");
script.src = "/assets/optional-feature.js";
document.head.append(script);
```

Đây là một **script được chèn động**. Trong trường hợp thông thường, việc thêm nó bằng `append()` **không làm HTML parser dừng ở vị trí nguồn** giống một classic script parser-inserted không `async`/`defer`.

### 10.1. Thứ tự script động cần được quản lý

Các classic external scripts tạo bằng DOM API thường có hành vi tải/thực thi kiểu **async mặc định**, nên hai lần `append()` liên tiếp **không tự đảm bảo thứ tự thực thi theo thứ tự thêm node**:

```js
const first = document.createElement("script");
first.src = "/assets/first.js";
document.head.append(first);

const second = document.createElement("script");
second.src = "/assets/second.js";
document.head.append(second);
```

Nếu `second.js` phụ thuộc `first.js`, cần chủ động quản lý, chẳng hạn:

```js
const first = document.createElement("script");
first.async = false;
first.src = "/assets/first.js";

const second = document.createElement("script");
second.async = false;
second.src = "/assets/second.js";

document.head.append(first, second);
```

Khi tạo classic external script động và thiết lập `async = false` **trước khi chèn**, trình duyệt có thể xử lý nhóm script này theo thứ tự thêm vào theo cơ chế ordered script-inserted execution. **Điều đó không biến chúng thành parser-blocking source scripts**. Nếu sử dụng loader phức tạp, hãy kiểm thử trình duyệt mục tiêu và cân nhắc module dependency hoặc một bộ quản lý tải rõ ràng.

### 10.2. Biết file đã tải chưa không đồng nghĩa ứng dụng đã sẵn sàng

Khi nạp script động, có thể quan sát `load`/`error` của **chính phần tử script**:

```js
function loadOptionalFeature(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");

    script.addEventListener("load", () => resolve(), {
      once: true
    });
    script.addEventListener("error", () => {
      reject(new Error("Không tải được script: " + src));
    }, { once: true });

    script.src = src;
    document.head.append(script);
  });
}

loadOptionalFeature("/assets/optional-feature.js")
  .then(() => console.log("Script đã tải và được xử lý."))
  .catch((error) => console.error(error.message));
```

Ví dụ này giả định URL **do ứng dụng kiểm soát**. Sự kiện `load` của phần tử script không đảm bảo **toàn bộ logic nghiệp vụ bên trong code đã thành công**, ví dụ một callback bất đồng bộ do file khởi tạo có thể vẫn lỗi sau đó. Nếu feature quan trọng, cần có cơ chế báo trạng thái và xử lý lỗi ở mức ứng dụng.

### 10.3. `document.createElement` không tái phân tích một `script` như source HTML

Script tạo động, script trong `<template>`, script được thêm qua `innerHTML` và script do parser xử lý **không phải cùng một tình huống**. Ví dụ, các `script` được đưa vào DOM bằng cách gán `innerHTML` thường **không thực thi** theo cách một script parser-inserted của tài liệu chính thực thi.

Không nên dựa vào việc gán một chuỗi HTML không tin cậy vào `innerHTML` để “nạp script”. Đây vừa là mô hình không đáng tin cậy vừa tạo nguy cơ **HTML injection/XSS**.

## 11. Parser-blocking không có nghĩa tải mọi thứ tuần tự

Trình duyệt hiện đại có thể dùng bộ quét tài nguyên trước (*preload scanner/speculative scanner*) để tìm những URL trong HTML mà parser chính chưa hoàn tất xử lý. Nó có thể bắt đầu tải một số script, stylesheet, ảnh trước khi những node tương ứng được đưa vào DOM.

### 11.1. Một tiến trình minh họa

Giả sử nguồn HTML:

```html
<script src="/assets/critical-classic.js"></script>
<link rel="stylesheet" href="/assets/later.css">
<img src="/images/lesson-cover.jpg"
     alt="Bìa tài liệu HTML">
```

Tại điểm parser chạm classic script:

- Parser chính **tạm dừng** trước khi tạo các node sau script.
- `critical-classic.js` có thể đang tải.
- Một cơ chế phát hiện tài nguyên trước có thể **nhìn vào bytes HTML phía sau** và bắt đầu tải `later.css` hoặc ảnh.
- Việc file ảnh đã xuất hiện trong Network **không chứng minh `img` đã có trong DOM chính**.

Vì thế, DevTools có thể cho thấy request tải **chồng lên nhau**, trong khi `document.querySelector("img")` chạy ở script đầu vẫn trả `null`.

### 11.2. Không có bảo đảm preload trong mọi môi trường

Mạng chậm, cache, kích thước tài liệu, cách server stream HTML, HTML được sinh sau bằng JavaScript và các tối ưu của từng trình duyệt đều ảnh hưởng khả năng tải trước. Không viết code dựa trên giả định preload scanner **luôn tìm và tải toàn bộ tài nguyên phía sau**.

Quy tắc bền vững hơn là đặt **HTML cốt lõi** ở nơi trình duyệt có thể parse sớm và hạn chế script đồng bộ không cần thiết trên đường đi đó.

### 11.3. `preload` chỉ hỗ trợ tải, không thay thứ tự thực thi

```html
<link
  rel="preload"
  href="/assets/app.js"
  as="script">
<script src="/assets/app.js"></script>
```

Trong những tình huống phù hợp, `preload` gợi ý bắt đầu lấy tài nguyên sớm hơn. Nhưng thẻ `script` classic không `async`/`defer` vẫn có thể **chặn parser tại vị trí thực thi**. Preload **không tự chuyển script thành async**.

Preload sai tài nguyên hoặc preload nhưng không dùng có thể tốn băng thông; hãy chỉ áp dụng sau khi có lý do hiệu năng và đo thực tế.

## 12. Tác động tới hiệu năng và trải nghiệm người dùng

Script cổ điển đồng bộ không phải “sai” theo chuẩn HTML. Nhưng nếu nó đặt sớm, lớn hoặc phụ thuộc mạng, nó có thể ảnh hưởng **quá trình xuất hiện nội dung và phản hồi tương tác**.

### 12.1. Những kiểu chậm thường gặp

| Nguyên nhân | Điều người dùng có thể thấy | Điểm cần kiểm tra |
| --- | --- | --- |
| File JS ngoài tải chậm trong `head` | HTML `body` phía sau được parse muộn. | Request duration, vị trí script trong source, thời điểm DOM xuất hiện. |
| CSS trước script tải chậm | Script phải đợi stylesheet có liên quan, parser tiếp tục muộn. | Waterfall của CSS/JS và thời điểm thực thi. |
| Script inline tính toán nặng | Main thread bận, cập nhật giao diện và phản hồi chậm. | Performance main-thread tasks, scripting duration. |
| Nhiều classic scripts nối tiếp | Có nhiều điểm dừng parser, phụ thuộc request. | Thứ tự file, dependency, khả năng dùng `defer`/module. |
| Third-party script ở đầu trang | Tài nguyên ngoài làm chậm HTML cốt lõi hoặc thất bại. | Phụ thuộc bên thứ ba, timeout/failure và đường fallback. |
| Chèn toàn bộ giao diện bằng script | Không có nội dung dùng được khi script bị chặn/lỗi. | HTML server-rendered, no-JS test, đường trợ giúp. |

### 12.2. Các chỉ số hiệu năng không đồng nhất với parser-blocking

Việc tối ưu script có thể cải thiện những kết quả như:

- **First Contentful Paint (FCP):** thời điểm một nội dung có thể tính FCP xuất hiện.
- **Largest Contentful Paint (LCP):** thời điểm nội dung lớn nhất phù hợp được trình bày.
- **DOMContentLoaded timing:** một mốc liên quan hoàn thành phân tích DOM.
- **Long tasks:** dấu hiệu công việc chính chiếm thời gian dài, có thể ảnh hưởng tương tác.

Nhưng **không thể tính chính xác FCP hay LCP chỉ từ số lượng thẻ `script`**. Tài nguyên CSS, font, hình ảnh, thiết bị, cache, ưu tiên tải và logic khác đều quan trọng. Cần đo bằng dữ liệu thật.

### 12.3. Một script ngắn vẫn có thể cần đồng bộ

Có những ứng dụng cố tình cần một đoạn script nhỏ chạy tại vị trí cụ thể trong giai đoạn parse, ví dụ để thiết lập cấu hình trước khi các phần script phụ thuộc chạy. Điều đó không tự động là lỗi.

Tuy nhiên, trước khi đặt parser-blocking script, hãy trả lời:

1. Có **thật sự cần** nó chạy trước khi parser đọc tiếp không?
2. Có thể **render nội dung quan trọng bằng HTML** mà không đợi script không?
3. Có thể dùng `defer` hoặc module và quản lý dependency rõ ràng không?
4. Có cách chuyển phần logic không thiết yếu sang sau khi trang dùng được không?
5. Nếu file lỗi tải, giao diện có còn đường dùng không?

Không biến “tất cả script phải defer” thành luật mù quáng; hãy chọn dựa vào **yêu cầu đúng thứ tự**, **DOM** và **trải nghiệm khi lỗi**.

## 13. Bảo mật và độ tin cậy khi tải classic script

Một classic script có quyền thực thi JavaScript trong ngữ cảnh trang theo chính sách và giới hạn bảo mật của môi trường. Một script bên thứ ba đáng ngờ có thể làm thay đổi DOM và hành vi người dùng. Việc **không `async`/`defer`** chỉ nói về cơ chế lập lịch parser; nó **không làm script đáng tin hơn**.

### 13.1. Chỉ tải script từ nguồn được tin cậy

```html
<!-- Ví dụ đường dẫn nội bộ do ứng dụng triển khai. -->
<script src="/assets/registration-ui.js"></script>
```

Với thư viện ngoài, cần đánh giá nguồn, phiên bản, thay đổi và chính sách phân phối. Một script tải nhanh nhưng không đáng tin có thể gây hậu quả nghiêm trọng hơn một trễ tải.

### 13.2. CSP và SRI là các biện pháp riêng, không thay lịch parser

**Content Security Policy (CSP)** có thể giúp giới hạn nguồn script và cách thực thi inline, tùy chính sách được triển khai. **Subresource Integrity (SRI)** cho phép khai báo giá trị hash để kiểm tra tài nguyên tải qua `src` có khớp nội dung kỳ vọng hay không.

Ví dụ minh họa cấu trúc:

```html
<script
  src="https://cdn.example.invalid/library-1.0.js"
  integrity="sha384-BASE64_HASH_THUC_TE_CUA_FILE"
  crossorigin="anonymous"></script>
```

**Không sao chép snippet này để dùng thật:** URL `example.invalid` và chuỗi hash là **placeholder giải thích cú pháp**. Khi triển khai thực, phải dùng URL tồn tại, hash SRI được tính từ **đúng bytes của file đã phát hành**, cấu hình CORS nếu cần, và CSP phù hợp.

Ngay cả khi SRI/CSP được thiết lập đúng, một classic parser-inserted script không `async`/`defer` **vẫn có hành vi chặn parser** theo điều kiện áp dụng. Đây là **hai nhóm vấn đề khác nhau**.

### 13.3. Inline script và chính sách bảo mật

```html
<script>
  console.log("Script inline");
</script>
```

Nếu website triển khai CSP hạn chế inline script, đoạn trên có thể **bị chặn** trừ khi chính sách cho phép theo cơ chế phù hợp (ví dụ nonce/hash hợp lệ). Đừng đề nghị tắt toàn bộ CSP chỉ để giữ một ví dụ inline.

Trong sản phẩm thật, thường có lý do tách script sang file quản lý phiên bản, áp dụng chính sách tải rõ ràng, và giữ HTML cốt lõi sử dụng được ngay cả khi script bị chặn.

### 13.4. `document.write()` làm quá trình parse khó dự đoán hơn

Classic script đồng bộ từng được dùng với:

```html
<script>
  // Chỉ minh họa cú pháp cũ, không khuyến nghị sử dụng.
  document.write("<p>Nội dung được ghi vào luồng HTML.</p>");
</script>
```

`document.write()` có thể thao tác trực tiếp trên luồng parser trong một số ngữ cảnh và có những quy tắc/giới hạn khác khi chạy bất đồng bộ hoặc sau khi tài liệu đã tải. Nó dễ tạo cấu trúc khó kiểm soát, lệ thuộc thứ tự và có nguy cơ injection nếu ghép dữ liệu không tin cậy.

Ưu tiên viết HTML trực tiếp từ server hoặc dùng **DOM API an toàn** khi cần bổ sung giao diện, ví dụ `document.createElement()` và `textContent`; đừng dùng `document.write()` như cách tải nội dung ứng dụng thông thường.

## 14. Progressive enhancement: đừng để script quyết định người dùng có đọc được trang hay không

Một nguyên tắc của **WEB_HTML** là nội dung cốt lõi vẫn hữu ích nếu tài nguyên tải chậm hoặc gặp lỗi. Classic parser-blocking script có thể làm người dùng phải chờ **trước khi parser đến nội dung phía sau**; nếu toàn bộ nội dung còn được tạo bằng JavaScript, rủi ro càng lớn.

### 14.1. Cách xây dựng dễ hỏng

```html
<main id="app"></main>
<script src="/assets/render-entire-page.js"></script>
```

Nếu file script lỗi, trang có thể chỉ còn một `main` rỗng. Bản thân `main` có ngữ nghĩa tốt nhưng **không cung cấp nội dung, liên kết hoặc hướng dẫn**. Chỉ di chuyển script xuống cuối body cũng không tự tạo fallback.

### 14.2. Cách xây dựng bền vững hơn

```html
<main>
  <h1>Đăng ký khóa học HTML</h1>
  <p>Đọc hướng dẫn và điền biểu mẫu bên dưới.</p>

  <form action="/dang-ky" method="post">
    <label for="email">Email</label>
    <input id="email" name="email" type="email" required>
    <button type="submit">Gửi đăng ký</button>
  </form>

  <p>
    <a href="/huong-dan">Đọc hướng dẫn đăng ký</a>.
  </p>
</main>
```

Ở đây:

- Heading, mô tả và liên kết đã nằm trong HTML.
- Form có `action`, `method`, label, input và nút submit.
- Trình duyệt có thể áp dụng kiểm tra HTML như `required` và `type="email"`.
- Backend vẫn phải kiểm tra lại dữ liệu và quyền; ví dụ HTML không tự triển khai server.
- Script có thể **tăng cường** trải nghiệm sau đó, nhưng không phải điều kiện tiên quyết để đọc thông tin hoặc gửi form cơ bản.

### 14.3. `noscript` có vai trò nhưng không thay HTML cốt lõi

```html
<noscript>
  <p>
    Một số tiện ích bổ sung không hoạt động khi JavaScript bị tắt.
    Bạn vẫn có thể <a href="/huong-dan">đọc hướng dẫn</a>.
  </p>
</noscript>
```

`noscript` có thể cung cấp thông điệp khi scripting bị tắt/không có sẵn theo chế độ xử lý của trình duyệt. Nhưng nếu người dùng **đã bật JavaScript** mà một file JS bị lỗi mạng hay exception, nội dung `noscript` **không nhất thiết xuất hiện**.

Do đó, để người dùng có đường sử dụng đáng tin cậy, hãy đặt những thông tin và liên kết thiết yếu trong **HTML bình thường**.

### 14.4. Chỉ hiện điều khiển cần JS sau khi code đã gắn được hành vi

Phản ví dụ:

```html
<button type="button" id="preview">Xem trước</button>
<script src="/assets/preview.js"></script>
```

Nếu nút không có hành vi gốc và script lỗi tải, người dùng có thể nhấn một điều khiển **không làm gì**. Tốt hơn:

```html
<button type="button" id="preview" hidden>
  Xem trước
</button>
```

Sau khi mã đã tìm được phần tử và gắn listener thành công, có thể đặt `button.hidden = false`. Tuy nhiên, **không dùng nút “Xem trước” làm cách duy nhất xem nội dung quan trọng**: vẫn cần dữ liệu được trình bày bằng HTML hoặc đường truy cập thay thế.

## 15. Ví dụ hoàn chỉnh: quan sát parser chạy qua hai classic inline scripts

Trang sau là **một file HTML độc lập**, có thể lưu thành `parser-and-script.html` rồi mở trực tiếp bằng trình duyệt. Không cần thư viện, API hay file script ngoài để thực hành. Nó minh họa:

1. Một classic inline script ở `head` chạy **trước** khi có phần tử `main`.
2. Một script khác nằm giữa hai phần tử trong `body` chỉ tìm thấy **DOM đã được parse trước nó**.
3. Listener `DOMContentLoaded` được đăng ký ở `head` và chạy **sau khi parser hoàn tất**.
4. Nội dung học tập và form tìm kiếm luôn có trong HTML, **không cần JavaScript** để đọc.
5. Một nút “Mẹo bổ sung” chỉ xuất hiện sau khi script đã gắn handler.

### 15.1. Tài liệu HTML đầy đủ

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Classic script và HTML parser</title>

    <style>
      body {
        max-width: 50rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }
      .note {
        margin-block: 1rem;
        padding: 0.75rem 1rem;
        border: 1px solid #777;
        border-radius: 0.5rem;
      }
      :where(a, button, input):focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
    </style>

    <script>
      // Classic inline script: parser đang ở phần head.
      console.log(
        "HEAD: có course-intro?",
        !!document.querySelector("#course-intro")
      );

      document.addEventListener("DOMContentLoaded", () => {
        console.log(
          "DOM READY: có after-script?",
          !!document.querySelector("#after-script")
        );
      });
    </script>
  </head>
  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <a href="#main-content">Nội dung bài học</a>
        <a href="#search-section">Tìm tài liệu</a>
      </nav>
    </header>

    <main id="main-content" tabindex="-1">
      <h1>Classic script và HTML parser</h1>
      <p id="course-intro">
        HTML của trang cung cấp nội dung cốt lõi.
        Không cần JavaScript để đọc đoạn này.
      </p>

      <section aria-labelledby="explanation-title">
        <h2 id="explanation-title">Vị trí thực thi</h2>
        <p id="before-script">
          Paragraph này nằm trước script thứ hai.
        </p>

        <aside class="note" aria-labelledby="tip-title">
          <h3 id="tip-title">Mẹo bổ sung</h3>
          <button id="show-tip" type="button" hidden>
            Hiển thị mẹo
          </button>
          <p id="tip-result" role="status"></p>
          <p>
            Thông tin quan trọng của bài không nằm trong
            nội dung bổ sung này.
          </p>
        </aside>

        <script>
          // Parser đã đi qua trước script, chưa đi qua sau script.
          console.log(
            "BODY: có before-script?",
            !!document.querySelector("#before-script")
          );
          console.log(
            "BODY: có after-script?",
            !!document.querySelector("#after-script")
          );

          const tipButton = document.querySelector("#show-tip");
          const tipResult = document.querySelector("#tip-result");

          tipButton.addEventListener("click", () => {
            tipResult.textContent =
              "Mẹo: mở Elements để so sánh DOM với View Source.";
            tipButton.hidden = true;
          });

          // Hiện nút khi JS đã gắn được handler.
          tipButton.hidden = false;
        </script>

        <p id="after-script">
          Paragraph này nằm sau script thứ hai.
          Nó sẽ được parser tạo khi script đã chạy xong.
        </p>
      </section>

      <section id="search-section" aria-labelledby="search-title">
        <h2 id="search-title">Tìm tài liệu</h2>
        <form action="/tim-kiem" method="get">
          <label for="query">Từ khóa</label>
          <input id="query" name="q" type="search" required>
          <button type="submit">Tìm kiếm</button>
        </form>
        <p>
          Đây là form HTML thật. Đường dẫn
          <code>/tim-kiem</code> chỉ là ví dụ và cần
          backend tương ứng khi triển khai.
        </p>
      </section>
    </main>
  </body>
</html>
```

### 15.2. Dự đoán Console

Với script được phép chạy và không có mã bên ngoài sửa DOM, thứ tự thường là:

```text
HEAD: có course-intro? false
BODY: có before-script? true
BODY: có after-script? false
DOM READY: có after-script? true
```

Giải thích theo vị trí token:

- **HEAD:** `<body>` và `#course-intro` chưa được parser xử lý.
- **BODY trước script:** `#before-script` đã có.
- **BODY sau script:** `#after-script` chưa có khi script đang chạy.
- **DOM READY:** parser hoàn tất, `#after-script` đã được tạo.

Nút “Hiển thị mẹo” được hiện sau khi mã đã gắn listener; nếu JavaScript bị chặn, nút vẫn ẩn. Nội dung bài, liên kết nội bộ và form vẫn tồn tại vì được viết bằng HTML.

### 15.3. Khi tắt JavaScript

Hãy tắt JavaScript trong công cụ thử nghiệm rồi tải lại:

- Heading và hai paragraph trước/sau script vẫn được parser tạo.
- Điều hướng bằng `a[href]` vẫn hoạt động.
- Form còn cấu trúc và có thể gửi request GET theo HTML (server ví dụ có thể chưa tồn tại).
- Nút mẹo vẫn `hidden`, không tạo điều khiển không có hành vi.
- Không có các log JS, nhưng **nội dung chính không mất**.

Đây là **progressive enhancement**: JavaScript không là điều kiện để hiểu bài học.

### 15.4. Khi CSS không tải

Trong ví dụ, CSS inline được parser xử lý mà không cần request file `.css` ngoài. Nếu thử xóa toàn bộ `<style>`, nội dung vẫn có heading, đoạn văn, link, form và nhãn đúng ngữ nghĩa. Giao diện có thể kém đẹp hơn, nhưng nội dung và chức năng cơ bản vẫn rõ.

### 15.5. Khi script ở `head` ném lỗi

Nếu cố ý thêm:

```js
throw new Error("Lỗi minh họa ở head");
```

vào cuối script `head`, phần HTML phía sau **vẫn có thể được parse**. Listener `DOMContentLoaded` đã đăng ký **trước lệnh throw** vẫn có thể chạy, tùy logic trong script khác và quy tắc sự kiện. Những tác vụ nằm **sau lệnh throw trong cùng script** không chạy.

Phân biệt rõ **parser tiếp tục tạo HTML** với **tính năng JS có chạy đúng hay không**.

## 16. Ví dụ script ngoài: network chậm làm chậm parser đến `main`

Hai phần dưới đây minh họa **hai tệp cần được triển khai cùng nhau**. Không tạo file thứ hai trong thư mục bài học; đây là mã mẫu để người học tự dựng trong môi trường của mình.

### 16.1. Tệp HTML

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Classic script bên ngoài</title>

    <script src="./classic-app.js"></script>
  </head>
  <body>
    <main id="lesson">
      <h1>Tài liệu HTML</h1>
      <p>Nội dung này nằm sau script.</p>
      <a href="./guide.html">Đọc hướng dẫn</a>
    </main>
  </body>
</html>
```

### 16.2. Tệp `classic-app.js`

```js
console.log("Classic script đang thực thi.");
console.log(
  "Có main#lesson?",
  document.querySelector("#lesson") !== null
);

document.addEventListener("DOMContentLoaded", () => {
  console.log(
    "Sau khi parse, có main#lesson?",
    document.querySelector("#lesson") !== null
  );
});
```

Nếu cả hai file đúng đường dẫn, bạn dự kiến:

```text
Classic script đang thực thi.
Có main#lesson? false
Sau khi parse, có main#lesson? true
```

### 16.3. Thử thay bằng `defer` để so sánh

Đổi duy nhất dòng:

```html
<script defer src="./classic-app.js"></script>
```

Với classic external script, khi mã chạy theo cơ chế deferred sau khi tài liệu được parse, việc tìm `#lesson` trong đầu file có thể trả **`true`** thay vì `false`. Listener `DOMContentLoaded` đăng ký trong file deferred được chạy trước sự kiện đó trong tiến trình thông thường.

Hãy tự so sánh hai lần tải trong DevTools. **Không cần chuyển toàn bộ bài học sang hướng dẫn chuyên sâu về `defer`**; điểm đối chiếu là nhận ra **vị trí script trong tiến trình parser**.

### 16.4. Nếu file `classic-app.js` không tồn tại

Request bị lỗi và Console/Network có thể báo không tải được tài nguyên. Sau khi trình duyệt xử lý lỗi tải, `main#lesson` vẫn được parser tạo từ HTML và link tới `guide.html` vẫn tồn tại. Nhưng link chỉ hoạt động tới một trang thật nếu người học tạo tệp `guide.html` hoặc triển khai route tương ứng.

### 16.5. Không được dùng thời gian giả định làm số liệu thực đo

Nếu nói “JS tải mất 800 ms” trong một kịch bản giả định, đó **không phải** số liệu thực tế của trình duyệt. Khi thực hành, ghi lại timing từ Network/Performance; cache, throttling, CPU và môi trường có thể khiến kết quả thay đổi rất nhiều.

## 17. Cách đo và kiểm chứng trong DevTools

Không nên chỉ dựa vào suy luận “script đồng bộ nên chậm”. Hãy có **bằng chứng về request, parser và DOM**.

### 17.1. Tab Elements: DOM đã có tới đâu?

Với ví dụ inline ở `15`:

1. Mở trang và DevTools → **Elements**.
2. Sau khi trang tải, quan sát `#before-script` và `#after-script` đều tồn tại.
3. Xem log được ghi **trong lúc parse** để thấy `#after-script` từng chưa tồn tại.
4. Thử di chuyển inline script từ vị trí giữa hai paragraph xuống dưới chúng; xem log thay đổi.
5. Nếu script được thay bởi `defer src`, đảm bảo file thật tồn tại và chạy đúng.

Đừng nhầm một ảnh chụp Elements **sau khi tải xong** là ảnh của DOM tại mọi thời điểm trước đó.

### 17.2. Tab Network: thời điểm tải script và CSS

Trong môi trường thử nghiệm của chính bạn:

1. Mở DevTools → **Network**.
2. Bật ghi network và thử **Disable cache** nếu muốn đo request không có cache.
3. Tải lại với script ngoài `classic-app.js`.
4. Quan sát **Start Time**, thời gian chờ, download và loại tài nguyên.
5. Thử chọn cấu hình mạng chậm bằng throttling; so sánh với mạng bình thường.
6. Nếu thêm stylesheet trước script, kiểm tra quan hệ thời điểm CSS tải hoàn tất và JS bắt đầu chạy.

**Waterfall thể hiện việc tải tài nguyên**, không phải một ảnh chụp chính xác duy nhất của sự kiện parser tạm dừng. Để thấy phần thực thi trên main thread, dùng Performance.

### 17.3. Tab Performance: long tasks và trình tự xử lý

1. Bắt đầu ghi **Performance**.
2. Tải lại ví dụ với classic script.
3. Tìm các hoạt động **Parse HTML**, **Evaluate Script** và những main-thread tasks liên quan trong timeline (tên mục có thể thay đổi theo phiên bản DevTools).
4. Quan sát việc thực thi script xen vào/gián đoạn giai đoạn parse.
5. Nếu có công việc JS dài, xem nó tác động tới mốc nội dung xuất hiện hay phản hồi tương tác ra sao.

Khi so sánh `classic` và `defer`, giữ cùng nội dung script, cùng điều kiện cache/network và ghi lại sự khác nhau có thể quan sát. Đừng tự tuyên bố cải thiện **FCP/LCP** nếu chưa đo.

### 17.4. Tab Console: đo thứ tự log

Một script:

```html
<script>
  console.log("A: trong lúc parser đọc HTML");
  document.addEventListener("DOMContentLoaded", () => {
    console.log("C: DOMContentLoaded");
  });
</script>

<p>Nội dung sau script.</p>

<script>
  console.log("B: script sau paragraph");
</script>
```

Khi script chạy thành công, thứ tự dự kiến:

```text
A: trong lúc parser đọc HTML
B: script sau paragraph
C: DOMContentLoaded
```

Log cho biết **thứ tự sự kiện**, không tự cho biết chính xác network đã tải bao nhiêu byte. Khi cần số liệu timing, dùng Performance/Network hoặc API đo hiệu năng phù hợp.

### 17.5. Kiểm tra `document.readyState` có ngữ cảnh

```js
console.log(
  "Trạng thái tại lúc gọi:",
  document.readyState
);
```

Nếu gõ câu lệnh này **thủ công sau khi trang đã tải**, thường bạn thấy `"complete"`. Nó **không chứng minh** một classic script ở `head` từng thấy `"complete"`. Muốn đo thời điểm script thực thi, đặt log **ngay bên trong script đó**.

### 17.6. Kiểm thử mạng chậm, file 404 và JavaScript bị chặn

| Tình huống | Kết quả cần quan sát |
| --- | --- |
| Classic script ngoài chậm | Parser có thể dừng trước HTML nằm sau script; thời gian chờ tăng. |
| Classic script ngoài 404 | Mã ngoài không chạy; parser có thể tiếp tục; HTML cốt lõi vẫn có. |
| Classic inline script ném lỗi | Mã phía sau lỗi trong script dừng; HTML vẫn có thể parse tiếp. |
| CSS chặn script tải chậm | Script có thể phải đợi CSS dù JS sẵn sàng. |
| JavaScript bị tắt | HTML cốt lõi và form/link gốc phải đọc và dùng được. |
| CSS bị tắt | Markup và ngữ nghĩa phải còn, không phụ thuộc màu/hình. |
| Thiết bị CPU yếu | Mã đồng bộ nặng ảnh hưởng main thread; cần kiểm tra Performance thực tế. |

Mọi thử nghiệm nên thực hiện trên **trang do bạn quản lý** và môi trường cho phép kiểm tra lỗi/request. Không dùng script demo để gây tải quá mức hoặc thử endpoint ngoài phạm vi được phép.

## 18. Các lỗi và ngộ nhận thường gặp

| Lỗi hoặc ngộ nhận | Vì sao có vấn đề? | Cách hiểu và xử lý |
| --- | --- | --- |
| “JavaScript trong `head` luôn thấy toàn bộ `body`.” | Classic script chạy ngay tại vị trí parser gặp; body phía sau có thể chưa có. | Đặt script sau DOM cần dùng, dùng `defer` cho script ngoài hoặc xử lý lifecycle đúng. |
| “Không có `src` thì không thể chặn parser.” | Classic inline script vẫn chạy đồng bộ khi parser tới nó. | Giữ mã inline ngắn và không xử lý nặng không cần thiết. |
| “Mọi thẻ `script` đều chặn parser như nhau.” | Module, async, deferred và script tạo động có cơ chế khác. | Xét loại script, thuộc tính và cách chèn. |
| “Classic script không `async`/`defer` sẽ chạy sau khi body parse.” | Thông thường nó chạy **tại vị trí parser gặp**. | Xác định đoạn DOM nào đã tồn tại trước script. |
| “`async` giữ thứ tự theo source.” | Script ngoài async có thể chạy theo thời điểm tải sẵn sàng. | Không dùng cho dependency chuỗi khi chưa quản lý thứ tự. |
| “`defer` trên inline classic script làm mã chạy muộn.” | Không có hiệu quả defer như classic external script có `src`. | Chọn vị trí phù hợp hoặc đưa mã sang file ngoài với `defer`. |
| “Thêm `defer` vào module mới có tác dụng defer.” | Module script mặc định có semantics deferred riêng. | Hiểu `type="module"` thay vì sao chép thuộc tính vô nghĩa. |
| “File JS đã tải là parser chắc chắn tiếp tục.” | Có thể script còn cần chờ stylesheet có điều kiện chặn. | Xem waterfall CSS/JS và quy tắc thực thi. |
| “CSS chỉ ảnh hưởng màu sắc, không ảnh hưởng thời điểm JS.” | Stylesheet gặp trước có thể trì hoãn classic script. | Phân biệt render-blocking với script-blocking. |
| “Parser tạm dừng thì trình duyệt không tải bất kỳ file sau đó.” | Preload scanner có thể phát hiện/tải tài nguyên sớm. | Phân biệt request trong Network với node đã có trong DOM. |
| “Network có request ảnh tức DOM đã có `img`.” | Request có thể được phát hiện trước khi tree builder đến token ảnh. | Kiểm tra DOM đúng thời điểm. |
| “`DOMContentLoaded` phải đợi tất cả ảnh.” | Sự kiện không trực tiếp chờ mọi ảnh. | Dùng lifecycle phù hợp với tác vụ; chờ riêng ảnh nếu cần dữ liệu ảnh. |
| “CSS không thể tác động `DOMContentLoaded`.” | CSS có thể làm trễ script cần chờ, kéo theo parsing/deferred execution. | Xem chuỗi phụ thuộc, không nhìn một nguồn duy nhất. |
| “`window.load` và `DOMContentLoaded` giống nhau.” | Chúng có điều kiện và thời điểm khác nhau. | Chọn sự kiện dựa trên thứ thật sự cần sẵn sàng. |
| “Sau khi gõ Console thấy `readyState='complete'`, script head cũng thấy vậy.” | Lệnh Console thủ công chạy ở thời điểm khác. | Ghi log ngay trong script khi nó thực thi. |
| “Script 404 sẽ khiến HTML vĩnh viễn không parse tiếp.” | Parser có thể tiếp tục sau xử lý lỗi tài nguyên. | Vẫn giữ HTML cốt lõi hữu ích; xử lý feature lỗi. |
| “Exception trong một script làm HTML phía sau không tồn tại.” | Exception dừng code trong luồng lỗi, không tự kết thúc HTML parser. | Phân biệt lỗi chức năng JS với tiến trình parse. |
| “`setTimeout(fn, 2000)` chắc chắn DOM đã sẵn sàng.” | Thời gian cố định không diễn đạt lifecycle. | Dùng vị trí script, `DOMContentLoaded` hoặc `readyState`. |
| “Script tạo qua `createElement` giống script parser gặp.” | Script động có lập lịch/tính async khác. | Quản lý thứ tự và load/error riêng. |
| “Đặt script cuối body có nghĩa nó không chặn parser.” | Nó vẫn có thể dừng parser tại vị trí ấy. | Chỉ có thể giảm phần HTML quan trọng nằm sau điểm chặn. |
| “Preload tự biến script thành non-blocking.” | Preload là gợi ý tải, không thay kiểu thực thi. | Muốn đổi lịch thực thi, dùng mô hình script phù hợp. |
| “CSP hoặc SRI giúp script chạy không chặn parser.” | Chúng thuộc bảo mật/kiểm tra tài nguyên, không phải lịch parser. | Xử lý bảo mật và hiệu năng như những vấn đề độc lập. |
| “`noscript` hiển thị khi file JS có lỗi 404.” | Khi scripting vẫn bật, `noscript` có thể không hiện. | Nội dung và liên kết thiết yếu viết trong HTML bình thường. |
| “Đặt nút cần JS luôn hiện, nếu JS lỗi thì thôi.” | Người dùng thấy điều khiển vô dụng. | Chỉ hiển thị sau khi hành vi sẵn sàng, giữ đường thay thế. |
| “Dùng `document.write()` để chèn nội dung an toàn.” | Can thiệp parser và rủi ro injection/phụ thuộc thời điểm. | Dùng HTML server-rendered hoặc DOM API an toàn. |
| “Chỉ cần chạy Lighthouse/validator, không cần nhìn trang khi JS tắt.” | Công cụ không xác nhận mọi tác vụ và fallback dùng được. | Kiểm thử thực tế Network, DOM, keyboard, no-JS và màn hình nhỏ. |

### 18.1. Một ví dụ lỗi không nằm ở HTML parser nhưng dễ bị gán nhầm

```js
// Giả định #submit-button đã tồn tại.
document.querySelector("#submit-button").addEventListener(
  "click",
  () => fetch("/submit", { method: "POST" })
);
```

Nếu `#submit-button` thực ra không có trong HTML, đây là **lỗi chọn phần tử/khởi tạo**. Nếu nó tồn tại nhưng endpoint `/submit` trả lỗi, đây là **lỗi nghiệp vụ hoặc mạng**. Nếu script nằm trong `head` trước khi button được parse, đây là **lỗi thời điểm script**. Đừng dùng nhãn chung chung “trang bị parser lỗi” cho ba nguyên nhân khác nhau.

### 18.2. Một lỗi hình thức nhỏ có thể làm parser hiểu sai script

```html
<!-- Sai trong text/html nếu định tự đóng script. -->
<script src="/assets/example.js"/>
<p>Thông tin tiếp theo</p>
```

`script` không phải phần tử void, vì vậy phải viết:

```html
<script src="/assets/example.js"></script>
<p>Thông tin tiếp theo</p>
```

Một lỗi cú pháp khiến parser coi đoạn phía sau là nội dung thuộc `script` cho đến khi gặp thẻ đóng phù hợp có thể khiến **toàn bộ phần HTML dự định hiển thị không được dựng thành các node như tác giả tưởng**. Đây là lý do kiểm tra cú pháp HTML vẫn cần thiết trước khi phân tích hiệu năng.

## 19. Bài thực hành: dự đoán parser, thứ tự script và trạng thái DOM

### 19.1. Bối cảnh

Một trang giới thiệu khóa **WEB_HTML** đang dùng classic inline scripts và một classic external script. Nhóm phát triển cần:

- Nội dung giới thiệu và form tìm kiếm **luôn đọc/gửi được bằng HTML**.
- Script không truy vấn node chưa được parser tạo.
- Một nút bổ sung chỉ xuất hiện khi tính năng JS đã sẵn sàng.
- Không tạo phụ thuộc không kiểm soát giữa hai file script ngoài.
- Có thể kiểm tra khác biệt giữa `DOMContentLoaded` và `load`.

Không có dữ liệu sản phẩm hoặc thông tin cá nhân thật; tất cả URL là route ví dụ. Các câu yêu cầu đo Network không có số thời gian cố định, vì kết quả phụ thuộc máy và kết nối.

### 19.2. Đề A — Thứ tự log trong HTML

Xem tài liệu:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Đo thời điểm DOM</title>
    <script>
      console.log(
        "A",
        document.querySelector("#first") !== null
      );

      document.addEventListener("DOMContentLoaded", () => {
        console.log(
          "D",
          document.querySelector("#second") !== null
        );
      });
    </script>
  </head>
  <body>
    <p id="first">Đoạn thứ nhất.</p>

    <script>
      console.log(
        "B",
        document.querySelector("#first") !== null,
        document.querySelector("#second") !== null
      );
    </script>

    <p id="second">Đoạn thứ hai.</p>

    <script>
      console.log(
        "C",
        document.querySelector("#second") !== null
      );
    </script>
  </body>
</html>
```

**Câu hỏi:**

1. Ghi **đúng thứ tự** bốn log A, B, C, D cùng giá trị boolean dự kiến.
2. Tại sao lệnh A không tìm thấy `#first` dù có trong source?
3. Vì sao B thấy `#first` nhưng chưa thấy `#second`?
4. Nếu chuyển script B xuống dưới `<p id="second">`, giá trị nào của B thay đổi?
5. Nếu tắt JavaScript, hai paragraph có vẫn xuất hiện không? Giải thích.

### 19.3. Đề B — Script ngoài và CSS

Giả sử nguồn HTML:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Kiểm tra CSS và JS</title>
    <link rel="stylesheet" href="/assets/site.css">
    <script src="/assets/app.js"></script>
  </head>
  <body>
    <main id="app">
      <h1>Nội dung khóa học</h1>
      <p>Thông tin được render bằng HTML.</p>
    </main>
  </body>
</html>
```

File `/assets/app.js` trong giả định chỉ có:

```js
console.log("Có main?", document.querySelector("#app") !== null);
```

**Câu hỏi:**

6. Nếu `app.js` được tải/thực thi thành công theo cơ chế classic script đồng bộ ở `head`, log `Có main?` dự kiến là `true` hay `false`?
7. Nếu CSS tải chậm nhưng JS tải nhanh, tại sao classic script vẫn có thể phải đợi CSS?
8. Parser có nhất thiết đã tạo `#app` chỉ vì Network đã thấy request ảnh hoặc CSS nằm ở phần HTML phía sau script?
9. Nếu `app.js` trả HTTP 404, nội dung `main` có chắc chắn biến mất vĩnh viễn không?
10. Chỉ thay `<script src="/assets/app.js"></script>` thành `<script defer src="/assets/app.js"></script>`, dự kiến kết quả truy vấn `#app` khi file chạy thay đổi thế nào?

### 19.4. Đề C — Quy tắc `async`, `defer` và inline

Quan sát ba biến thể:

```html
<!-- Biến thể C1 -->
<script src="/assets/config.js"></script>
<script src="/assets/app.js"></script>

<!-- Biến thể C2 -->
<script async src="/assets/config.js"></script>
<script async src="/assets/app.js"></script>

<!-- Biến thể C3 -->
<script defer>
  console.log("Inline classic");
</script>
```

**Câu hỏi:**

11. Với C1, điều kiện tải thành công và không có code khác, thứ tự thực thi giữa hai classic external scripts theo source ra sao?
12. Với C2, có bảo đảm `config.js` chạy trước `app.js` không? Vì sao?
13. Với C3, thêm `defer` có làm classic inline script chờ parse xong không?
14. Nếu thay C1 bằng hai classic external scripts `defer`, thứ tự của chúng có còn được duy trì theo tài liệu không?
15. Có nên dùng `setTimeout(..., 3000)` để sửa lỗi truy vấn DOM quá sớm không?

### 19.5. Đề D — Sửa giao diện không phụ thuộc script

Đoạn ban đầu:

```html
<main id="app"></main>
<script src="/assets/render.js"></script>
<button id="show-details" type="button">
  Xem chi tiết
</button>
```

Yêu cầu sửa:

16. HTML phải chứa **`h1`**, đoạn giới thiệu và liên kết `/tai-lieu` trước cả khi có JS.
17. Có form GET `/tim-kiem` với `label`, input `name="q"` và nút submit đúng.
18. Nút “Xem mẹo thêm” chỉ có khi JavaScript gắn handler thành công.
19. Không dùng `document.write` hay `innerHTML` ghép dữ liệu không tin cậy.
20. Giải thích ngắn vì sao `noscript` không thay thế toàn bộ fallback khi JS tải lỗi.

### 19.6. Đề E — Kiểm thử có bằng chứng

21. Hãy nêu ba tab DevTools giúp phân biệt **request tải script**, **thực thi JS trên main thread** và **DOM hiện tại**.
22. Nêu hai cách cố ý tạo điều kiện kiểm thử: mạng chậm và lỗi script (trong môi trường riêng).
23. Nêu ít nhất ba thông tin phải ghi khi báo cáo tác động của một classic script tới khả năng sử dụng của trang.
24. Nếu chạy `console.log(document.readyState)` sau khi trang đã tải và thấy `complete`, có thể kết luận script ở `head` cũng thấy `complete` không?
25. Nếu no-JS vẫn có heading và form nhưng form trỏ tới route không tồn tại, có thể kết luận tác vụ gửi đã hoạt động đầu cuối không?

## 20. Lời giải và hướng tự đối chiếu

### 20.1. Lời giải A — Thứ tự parser

Với HTML ở đề A và scripts được phép chạy, dự kiến:

```text
A false
B true false
C true
D true
```

Giải thích:

- **A false:** Script ở `head` được parser thực thi trước khi tới `#first`.
- **B true false:** `#first` nằm trước script B, còn `#second` nằm sau nó.
- **C true:** Script C nằm sau `#second`.
- **D true:** `DOMContentLoaded` được phát sau khi parse xong và `#second` đã tồn tại.
- Chuyển B xuống sau `#second` làm giá trị thứ hai của B thành **`true`**.
- Nếu JavaScript bị tắt, **hai paragraph vẫn được parser tạo**, vì chúng là HTML bình thường, không do JS sinh.

### 20.2. Lời giải B — Script ngoài và CSS

6. `false`: script parser-inserted classic trong `head` chạy tại vị trí đó, khi `main#app` chưa được parser tạo.

7. Một stylesheet có điều kiện chặn script gặp trước đó có thể khiến classic script phải **đợi CSS sẵn sàng** trước khi thực thi. Parser vẫn ở điểm script và nội dung `body` phía sau chưa được xây tiếp.

8. **Không.** Network request có thể được bắt đầu sớm bởi preload scanner. Nó không chứng minh DOM đã chứa phần tử tương ứng.

9. **Không.** Khi trình duyệt xử lý xong lỗi tải JS, parser vẫn có thể tiếp tục và tạo `main` từ HTML. Nhưng tính năng phụ thuộc file JS sẽ không được khởi tạo thành công.

10. Khi đổi classic external script thành `defer`, code thường thực thi **sau khi HTML được parse**, nên `document.querySelector("#app") !== null` dự kiến là **`true`**. Đây là sự khác nhau quan trọng của đề bài.

### 20.3. Lời giải C — Lập lịch script

11. Với classic external scripts không `async`/`defer` trong source, `config.js` chạy **trước** `app.js` khi tải/thực thi thành công theo tiến trình thông thường.

12. **Không.** Với `async`, thứ tự thực thi có thể theo thời điểm từng file sẵn sàng, không được đảm bảo theo thứ tự source.

13. **Không.** `defer` không tạo cơ chế trì hoãn như mong đợi cho classic inline script không có `src`.

14. **Có**, với các classic external scripts dùng `defer` theo quy tắc thông thường, thứ tự thực thi tương ứng với thứ tự xuất hiện trong tài liệu.

15. **Không nên.** Thời lượng cố định không đại diện lifecycle. Dùng vị trí script phù hợp, `defer` cho script ngoài hoặc lắng nghe `DOMContentLoaded`/kiểm tra `readyState` theo bối cảnh.

### 20.4. Lời giải D — HTML bền vững khi script lỗi

Một phương án trả lời đầy đủ:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Thực hành HTML</title>
  </head>
  <body>
    <main>
      <h1>Thực hành HTML</h1>
      <p>
        Học cách tạo tài liệu có ngữ nghĩa,
        đọc được khi JavaScript bị lỗi.
      </p>

      <p>
        <a href="/tai-lieu">
          Mở tài liệu học đầy đủ
        </a>.
      </p>

      <form action="/tim-kiem" method="get">
        <label for="query">Từ khóa</label>
        <input
          id="query"
          name="q"
          type="search"
          required>
        <button type="submit">Tìm kiếm</button>
      </form>

      <button id="show-tip" type="button" hidden>
        Xem mẹo thêm
      </button>
      <p id="tip" role="status"></p>
    </main>

    <script>
      // Classic inline script ở cuối body: DOM mục tiêu đã có.
      const button = document.querySelector("#show-tip");
      const tip = document.querySelector("#tip");

      if (button && tip) {
        button.addEventListener("click", () => {
          tip.textContent =
            "Mẹo: kiểm tra DOM thực tế trong DevTools.";
          button.hidden = true;
        });

        button.hidden = false;
      }
    </script>
  </body>
</html>
```

Vì sao đạt:

- `h1`, đoạn văn và link `/tai-lieu` có sẵn **không cần JS**.
- Form GET có `action`, `method`, `label`, input và submit thật. Cần backend thực để xử lý request.
- Nút mẹo `hidden` ban đầu; chỉ hiện sau khi handler gắn thành công.
- Mã chỉ dùng `textContent` để thêm chữ, không ghép dữ liệu người dùng vào `innerHTML`.
- Script ở cuối body vẫn **là classic script đồng bộ**, nhưng node nó dùng đã tồn tại.
- `noscript` không phải đường fallback duy nhất, vì khi file JS lỗi nhưng scripting bật, `noscript` có thể không hiển thị.

### 20.5. Lời giải E — Đo và báo cáo

21. **Network** cho request và thời điểm tải; **Performance** cho giai đoạn parse/script evaluation và main-thread tasks; **Elements** cho DOM đang tồn tại. Có thể thêm **Console** để ghi thứ tự log và lỗi JS.

22. Dùng Network throttling có kiểm soát để thử mạng chậm; đổi `src` sang đường 404 trên môi trường thử hoặc dùng cơ chế chặn request của DevTools để kiểm tra lỗi tải. Không thử trên hệ thống không được phép.

23. Ít nhất ghi: **vị trí và kiểu script** (`src`/inline, `async`/`defer`), **tình trạng network/cache**, **DOM đã có trước và sau điểm chặn**, **mốc sự kiện**, và **tác vụ người dùng còn thực hiện được khi JS lỗi**. Không dùng cảm giác “chậm hơn” thay cho dữ liệu.

24. **Không.** Console thủ công được gọi sau khi tải khác thời điểm classic script chạy trong `head`.

25. **Không.** HTML có form đúng và không phụ thuộc JS mới chứng minh **giao diện phía client có đường gửi**; tác vụ đầu cuối cần endpoint hoạt động và xử lý request ở server.

## 21. Quy trình ra quyết định khi thêm script vào HTML

Khi thêm một `<script>` vào trang, hãy phân biệt **chức năng cần chạy khi nào** với **lập lịch tải tài nguyên**.

```mermaid
flowchart TD
  A["Sắp thêm JavaScript vào HTML"] --> B{"Thông tin hoặc tác vụ này có cốt lõi?"}
  B -->|Có| C["Đưa nội dung/form/link cốt lõi vào HTML trước"]
  B -->|Không| D["Cân nhắc tăng cường tùy chọn"]
  C --> E{"Code cần DOM toàn trang?"}
  D --> E
  E -->|Có| F["Cân nhắc classic external defer hoặc module"]
  E -->|Không| G{"Cần chạy chính xác tại vị trí parser gặp?"}
  G -->|Có, đã có lý do| H["Classic sync có thể phù hợp; giữ nhỏ"]
  G -->|Không| I["Cân nhắc cuối body, defer hoặc async"]
  F --> J["Xem dependency và thứ tự chạy"]
  H --> J
  I --> J
  J --> K["Thử JS/CSS lỗi và đo DevTools"]
```

Đây là **cây quyết định tham khảo**, không phải thuật toán bắt buộc của trình duyệt. Với script cần sự độc lập hoàn toàn, `async` có thể phù hợp; với script phụ thuộc DOM và thứ tự, `defer`/module hoặc script ở cuối body thường dễ quản lý hơn. Nếu thực sự có lý do cần đồng bộ tại điểm parse, classic script không flags vẫn là một công cụ hợp lệ.

### 21.1. Các câu hỏi trước khi chấp nhận một parser-blocking script

1. **Vị trí:** Script ở `head`, giữa body hay cuối body?
2. **Loại:** Classic inline, classic external, module hay được chèn động?
3. **Phụ thuộc DOM:** Những phần tử script truy vấn đã được parser tạo chưa?
4. **Phụ thuộc CSS:** Có stylesheet gặp trước cần hoàn tất trước khi script chạy không?
5. **Phụ thuộc file:** File khác có phải chạy trước không? Dựa vào thứ tự đồng bộ hay module graph?
6. **Chi phí:** Mã có thực hiện tác vụ đồng bộ nặng hoặc tải qua nguồn thứ ba không?
7. **Lỗi:** Nếu request 404 hoặc JavaScript exception, người dùng còn đọc được nội dung/gửi form cơ bản không?
8. **Trợ năng:** Có nút “trống chức năng”, nhãn bị tạo muộn hoặc nội dung quan trọng chỉ được chèn bằng script không?
9. **Đo lường:** Có bằng chứng từ Network/Performance/Console chứ không chỉ phỏng đoán không?

### 21.2. Một nguyên tắc cần giữ trong bài tập

Không sửa script ở `head` bằng cách **lặp `querySelector` trong một vòng chờ**. Đó là công việc không cần thiết và có thể tiếp tục cản parser; lựa chọn đúng thường là **thay điểm chạy** hoặc **dời vị trí script**.

Khi mã cần DOM, nó phải dựa vào điều kiện DOM đã sẵn sàng theo lifecycle, không dựa vào việc CPU đủ nhanh hay file JS tình cờ được cache.

## 22. Checklist kiểm thử trước khi xuất bản

### 22.1. Cú pháp và vị trí script

```text
[ ] Mọi <script> có thẻ đóng </script> đúng.
[ ] Đã xác định classic/script module/inline/external.
[ ] Không gán ý nghĩa defer cho classic inline script.
[ ] Không giả định script trong head thấy phần tử body phía sau.
[ ] Nếu script cần DOM, vị trí hoặc lifecycle phù hợp.
[ ] Nếu dùng nhiều file có phụ thuộc, thứ tự được kiểm soát.
[ ] Không dùng document.write() để dựng nội dung cốt lõi.
```

### 22.2. CSS và tài nguyên mạng

```text
[ ] Biết những stylesheet quan trọng nào nằm trước script.
[ ] Đã kiểm tra request JS/CSS trên Network.
[ ] Hiểu preload có thể tải sớm nhưng không tạo DOM.
[ ] Đã thử mạng chậm và script trả lỗi/tải thất bại.
[ ] Không mặc định file tải xong là toàn bộ feature chạy thành công.
[ ] Không suy FCP/LCP từ số thẻ script mà không đo thực tế.
```

### 22.3. Hành vi và khả năng tiếp cận

```text
[ ] Nội dung cốt lõi là HTML, không chỉ là container rỗng.
[ ] Link có href và tên rõ, không cần JS để điều hướng.
[ ] Form có action/method/label/nút submit hợp lệ.
[ ] Nút chỉ dùng JS không hiện trước khi handler sẵn sàng.
[ ] Khi JS bị tắt/lỗi, người dùng còn đường đọc và thực hiện tác vụ.
[ ] Các đoạn text mới được gán bằng textContent khi dữ liệu là chữ.
[ ] Có trạng thái/lỗi bằng văn bản khi feature quan trọng thất bại.
[ ] Đã kiểm tra Tab, focus và tên truy cập của các điều khiển.
```

### 22.4. Kiểm thử thứ tự thực tế

```text
[ ] Ghi log trong lúc script thực thi, không chỉ gõ Console sau tải.
[ ] So sánh View Source với Elements khi nghi DOM chưa sẵn sàng.
[ ] Đã phân biệt DOMContentLoaded với window.load.
[ ] Kiểm tra document.readyState ở đúng thời điểm cần biết.
[ ] Dùng Performance để quan sát parse và Evaluate Script.
[ ] Không nhầm request tải sớm với node đã được parser tạo.
[ ] Thử bật/tắt cache hoặc throttling có kiểm soát.
```

## 23. Câu hỏi củng cố cuối bài

**Câu 1.** Trong source, `<script src="/app.js"></script>` ở `head` không có `async`/`defer`, còn `<main id="app">` ở body. File chạy thành công và `document.querySelector("#app")` trả gì tại thời điểm đầu file?

**Đáp án:** Thường là `null` vì parser chưa xử lý body. Nếu script được dùng theo mô hình `defer` hoặc đặt sau `main` thì điều kiện DOM khác.

**Câu 2.** Một classic inline script có vòng lặp đồng bộ dài có chặn parser dù không cần tải file JS không?

**Đáp án:** Có, khi nó là script được parser xử lý tại vị trí đó trong HTML, parser phải đợi thực thi xong trước khi tiếp tục token phía sau.

**Câu 3.** File JavaScript được cache và sẵn sàng, nhưng stylesheet trước nó vẫn đang tải. Parser chắc chắn chạy tiếp ngay không?

**Đáp án:** Không. Stylesheet có điều kiện chặn script gặp trước có thể trì hoãn thực thi của script, kéo theo parser chờ.

**Câu 4.** Có phải mọi tài nguyên nằm sau script chỉ bắt đầu tải khi parser tiếp tục không?

**Đáp án:** Không. Trình duyệt có thể dùng preload scanner để phát hiện request sớm. Tuy nhiên việc tải sớm **không đồng nghĩa node đã có trong DOM**.

**Câu 5.** Vì sao `DOMContentLoaded` không có nghĩa “tất cả ảnh đã tải xong”?

**Đáp án:** Nó gắn với DOM đã được phân tích và những script deferred/module liên quan đã hoàn tất theo quy tắc. Ảnh có cơ chế tải riêng; nếu cần ảnh sẵn sàng, cần kiểm tra/chờ phù hợp.

**Câu 6.** `defer` trên `<script>console.log("Hi")</script>` có trì hoãn classic inline script không?

**Đáp án:** Không. `defer` có hiệu lực trong mô hình classic **external** script dùng `src`, không phải cách trì hoãn classic inline như ví dụ.

**Câu 7.** Khi hai script classic có `async` phụ thuộc nhau, trình duyệt có đảm bảo thứ tự như source không?

**Đáp án:** Không. Cần loader quản lý dependency, module graph hoặc mô hình thực thi đảm bảo thứ tự phù hợp.

**Câu 8.** Script động bằng `document.createElement("script")` có làm parser tạm dừng tại vị trí giống classic script trong HTML source không?

**Đáp án:** Không theo cơ chế parser-inserted classic script thông thường. Thứ tự chạy của script động cũng cần quản lý riêng.

**Câu 9.** Script ở `head` lỗi 404. Có chắc phần `body` bị mất vĩnh viễn không?

**Đáp án:** Không. Parser có thể tiếp tục sau khi lỗi tải được xử lý; nhưng tính năng phụ thuộc script sẽ không được khởi tạo.

**Câu 10.** Nếu trang chỉ có `<main id="app"></main>` và script render toàn bộ nội dung, thêm `noscript` có đủ bảo đảm mọi lỗi JS đều có fallback không?

**Đáp án:** Không. `noscript` không tự hiện khi scripting vẫn được bật nhưng file JS lỗi. Nội dung thiết yếu nên có trong HTML bình thường hoặc có lối truy cập độc lập, được kiểm thử.

## 24. Tài liệu tra cứu

- [WHATWG HTML Living Standard — The `script` element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element): cú pháp `script`, `src`, `async`, `defer`, `type` và các trường hợp xử lý.
- [WHATWG HTML Living Standard — Processing model for scripts](https://html.spec.whatwg.org/multipage/scripting.html#script-processing-model): cơ chế chuẩn bị, tải và thực thi script trong các bối cảnh.
- [WHATWG HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html): tokenizer/tree builder, script và việc tạm dừng parser.
- [MDN — `<script>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script): script cổ điển, module, `async` và `defer`.
- [MDN — `DOMContentLoaded`](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): thời điểm parse hoàn tất và tương quan với script.
- [MDN — `Document.readyState`](https://developer.mozilla.org/en-US/docs/Web/API/Document/readyState): trạng thái `loading`, `interactive` và `complete`.
- [MDN — Window `load` event](https://developer.mozilla.org/en-US/docs/Web/API/Window/load_event): thời điểm load của tài liệu/tài nguyên liên quan.
- [MDN — `document.createElement()`](https://developer.mozilla.org/en-US/docs/Web/API/Document/createElement): tạo node bằng DOM API.
- [MDN — `HTMLScriptElement.async`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLScriptElement/async): thuộc tính async và script tạo động.
- [MDN — `<link>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/link): stylesheet, `media` và `preload`.
- [MDN — Using the Performance API](https://developer.mozilla.org/en-US/docs/Web/API/Performance_API): khái niệm đo thời điểm và hoạt động hiệu năng.
- [web.dev — Optimize resource loading](https://web.dev/learn/performance/optimize-resource-loading): mối quan hệ giữa việc tải tài nguyên và hiệu năng.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): biểu mẫu gốc dễ tiếp cận khi script không hoạt động.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp HTML; cần kết hợp DevTools và thử trạng thái tải.

## Ghi nhớ

**Classic script được parser chèn và không có `async`/`defer` thường chặn tiến trình phân tích HTML tại chính vị trí gặp script.** Nếu là file ngoài, trình duyệt cần lấy file và thực thi trước khi tiếp tục, có thể còn phải đợi stylesheet chặn script gặp trước. Nếu là mã inline, nó vẫn thực thi đồng bộ và có thể chặn parser dù không phát sinh request JS riêng. Những node HTML **nằm sau script** không nhất thiết đã tồn tại trong DOM khi code chạy.

Hãy tách biệt **tải tài nguyên**, **thực thi JavaScript**, **tiến trình parser** và **hiển thị**. Preload scanner có thể tìm/tải URL sớm nhưng không khiến DOM tự có các node sau script. `DOMContentLoaded` liên quan hoàn thành parse và deferred/module scripts theo quy tắc, khác `window.load`; `document.readyState` phụ thuộc **thời điểm truy vấn**. `async`, `defer`, modules và script chèn động có các quy tắc khác nhau — không áp chúng máy móc cho mọi script.

Đặt **nội dung thiết yếu, liên kết, nhãn và biểu mẫu trong HTML có ngữ nghĩa**; chọn cách tải JavaScript dựa trên phụ thuộc DOM, thứ tự thực thi và điều kiện mạng. Khi nghi ngờ, hãy **ghi log tại điểm script chạy, xem DOM trong Elements, request trong Network và tác vụ trong Performance**, rồi thử JS/CSS bị chặn hoặc tải lỗi. Mục tiêu không chỉ là tải trang nhanh hơn mà là tạo trang **dự đoán được, dễ tiếp cận và vẫn dùng được khi tài nguyên gặp sự cố**.
