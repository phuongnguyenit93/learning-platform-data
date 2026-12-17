# Phân biệt script bị tải lỗi với môi trường hoàn toàn tắt scripting

> **Chương:** CSS và JavaScript trong HTML  
> **Mục tiêu chính:** Hiểu rằng **JavaScript không được bật** và **JavaScript được bật nhưng tài nguyên script không tải/chạy được** là hai tình huống khác nhau. Thẻ `<noscript>` chủ yếu dựa trên trạng thái **scripting được bật hay tắt khi HTML được phân tích**; nó **không phải** thông báo dự phòng chung cho mọi lỗi mạng, CSP, mã JavaScript hoặc quá trình khởi tạo ứng dụng. Thiết kế HTML nền tảng có nội dung, liên kết và biểu mẫu hoạt động độc lập giúp trang vẫn hữu ích khi mạng chậm hoặc tài nguyên hỏng.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt ít nhất ba nhóm: **scripting disabled**, **script không tải/không được phép thực thi**, và **script đã tải nhưng gặp lỗi khi chạy**.
2. Giải thích tại sao `<noscript>` có thể hiện khi người dùng tắt JavaScript, nhưng **không hiện** khi `app.js` trả 404, bị CSP từ chối hoặc ném exception trong môi trường scripting vẫn bật.
3. Mô tả các nguyên nhân tải script thất bại: URL sai, 404/5xx, mất mạng, lỗi DNS/TLS, chặn nội dung hỗn hợp, CSP, MIME, SRI, import phụ thuộc và tiện ích mở rộng chặn tài nguyên.
4. Biết phân biệt sự kiện tải tài nguyên `load`/`error` với lỗi **đánh giá mã** (*evaluation error*) và lỗi bất đồng bộ.
5. Dự đoán ảnh hưởng của `defer`, `async` và `type="module"` tới thời điểm chạy, thứ tự khởi tạo và sự kiện `DOMContentLoaded`.
6. Thiết kế **progressive enhancement**: HTML nền tảng hoạt động trước, JavaScript tăng cường sau; không để toàn bộ trang trống nếu script lỗi.
7. Viết ví dụ có nút tương tác **chỉ hiện sau khi listener được gắn thành công**, đồng thời giữ liên kết/biểu mẫu native sử dụng được nếu JavaScript thất bại.
8. Xây dựng thông báo lỗi có giá trị nhưng **không hứa** một trình kiểm tra bằng JavaScript có thể tự hoạt động khi JavaScript đã tắt.
9. Dùng DevTools và các thử nghiệm độc lập để xác nhận 404, offline, CSP, lỗi cú pháp, exception và disabled scripting; không dựa vào một tín hiệu duy nhất.
10. Biết phân biệt script fallback với CSS fallback và xác định nội dung nào phải có sẵn trong HTML để phục vụ khả năng tiếp cận.

## 2. Một trang có thể “không có JavaScript” theo nhiều nguyên nhân

Giả sử trang học HTML viết:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Trang bài học</title>
    <script src="/assets/ung-dung.js" defer></script>
  </head>
  <body>
    <div id="app"></div>
    <noscript>
      <p>Trình duyệt của bạn không chạy JavaScript.</p>
    </noscript>
  </body>
</html>
~~~

Trong tình huống lý tưởng, `ung-dung.js` có thể tạo nội dung và đưa vào `#app`. Nhưng hãy xét ba người dùng:

- **Người A** đã tắt JavaScript trong thiết lập trình duyệt.
- **Người B** cho phép JavaScript, nhưng mạng của họ không tải được `/assets/ung-dung.js`.
- **Người C** cho phép JavaScript và tải được tệp, nhưng script gặp exception trước khi render nội dung.

Ba người đều có thể nhìn thấy vùng `#app` rỗng. Tuy nhiên, **lý do kỹ thuật khác nhau**, và thẻ `<noscript>` không phản ứng giống nhau.

### 2.1. Bảng đối chiếu trọng tâm

| Tình huống | Scripting flag của HTML parser | Tệp script có chạy không? | `<noscript>` trong body có được thể hiện như fallback khi parser đọc? | HTML nền tảng có còn hữu dụng không? |
| --- | --- | --- | --- | --- |
| JavaScript bị tắt trước khi parse | **Disabled** | Không | **Có**, trong cách dùng phù hợp | Có **nếu tác giả thực sự viết sẵn** |
| JavaScript bật, script 404 | **Enabled** | Không, do tải thất bại | **Không chỉ vì 404** | Có nếu HTML nền tảng độc lập |
| JavaScript bật, mất mạng khi tải tệp | **Enabled** | Có thể không | **Không chỉ vì offline** | Có nếu HTML/asset thiết yếu đã có |
| JavaScript bật, script bị CSP chặn | **Enabled** trong trường hợp thông thường | Script bị chặn | **Không chỉ vì CSP** | Có nếu HTML không phụ thuộc script |
| JavaScript bật, mã có syntax error | **Enabled** | Không hoàn tất quá trình đánh giá mã đó | **Không** | Có nếu HTML nền tảng độc lập |
| JavaScript bật, mã ném exception | **Enabled** | Có thể chạy một phần rồi dừng theo ngữ cảnh lỗi | **Không** | Có nếu HTML nền tảng độc lập |
| JavaScript bật, promise bị reject | **Enabled** | Mã khác có thể vẫn chạy | **Không** | Phụ thuộc thiết kế HTML và xử lý trạng thái |

**Không đồng nhất:** “JavaScript không hoạt động với người dùng” là **triệu chứng**, còn “scripting disabled” là **một trạng thái cụ thể** của môi trường phân tích tài liệu.

### 2.2. Dòng thời gian giúp thấy khác biệt

~~~text
Trình duyệt nhận byte HTML
         |
         v
HTML parser bắt đầu phân tích tài liệu
         |
         +---- Scripting flag: disabled?
         |           |
         |           +---- Có --> noscript theo nhánh không scripting
         |           |
         |           +---- Không --> noscript KHÔNG thành fallback hiển thị
         |                         chỉ vì script riêng lẻ hỏng
         |
         v
Tài nguyên script có thể được tìm/nạp/kiểm tra
         |
         +---- Mạng / CSP / MIME / SRI có thể thất bại
         |
         v
Mã script được thực thi nếu đủ điều kiện
         |
         +---- Syntax / runtime / import / promise có thể thất bại
         |
         v
Giao diện tăng cường có thể khởi tạo thành công hoặc không
~~~

Sơ đồ là **mô hình học tập giản lược**. Trên thực tế, parser, preload scanner, tải tài nguyên, module graph và việc thực thi có thể chồng lấn thời gian. Quan trọng là **quyết định về `noscript` không được tính lại mỗi khi một file JavaScript thất bại**.

## 3. “Scripting disabled” có nghĩa gì đối với HTML?

HTML có **scripting flag** liên quan tới cách parser xử lý một số cấu trúc, đặc biệt là `<noscript>`. Trạng thái này không đơn thuần là kết quả cuối cùng của một phép thử `typeof window...` nào đó.

### 3.1. Một trường hợp tắt scripting thực sự

Người dùng hoặc môi trường trình duyệt không cho thực thi JavaScript khi tài liệu được xử lý:

~~~html
<main>
  <h1>Khóa học HTML</h1>
  <p>Bạn có thể đọc nội dung mà không cần JavaScript.</p>

  <noscript>
    <p>
      Các tính năng tương tác bổ sung không khả dụng vì
      môi trường không chạy scripting.
    </p>
  </noscript>
</main>
~~~

Trong ngữ cảnh body với parser **scripting disabled**, markup bên trong `noscript` có thể được xử lý thành nội dung HTML thông thường và xuất hiện trên trang.

### 3.2. Không phải mọi trường hợp “không chạy được script” đều là disabled

Ví dụ, HTML chứa:

~~~html
<script src="/assets/khong-ton-tai.js" defer></script>

<noscript>
  <p>Bật JavaScript để xem ứng dụng.</p>
</noscript>
~~~

Nếu trình duyệt **có bật scripting** nhưng tệp ở đường dẫn đó trả 404, nhánh `noscript` **không tự xuất hiện**. Chính vì vậy, lời nhắn “Bật JavaScript” còn có thể **sai nguyên nhân**: JavaScript đã bật, chỉ có tài nguyên không tải được.

### 3.3. Scripting flag không phải cờ “ứng dụng đã sẵn sàng”

Một ứng dụng có thể có:

- JavaScript được phép chạy.
- Tệp đầu vào đã tải.
- Một số module đã chạy.
- Nhưng dữ liệu API, DOM cần thiết hoặc phần khởi tạo cuối vẫn lỗi.

Không có quy tắc trong HTML khiến `noscript` hiện lên khi một ứng dụng tự đặt `ready = false`.

**Kết luận thực hành:** trạng thái **ứng dụng sẵn sàng** cần được thiết kế riêng; không suy trực tiếp từ trạng thái parser có hay không scripting.

## 4. `<noscript>` có làm được gì và không làm được gì?

### 4.1. Vai trò đúng

`<noscript>` có thể cung cấp **nội dung thay thế hoặc giải thích** cho trường hợp scripting không được hỗ trợ/bị tắt trong cách xử lý tài liệu thích hợp.

~~~html
<main>
  <h1>Danh sách bài học</h1>
  <p>Các bài học cơ bản vẫn được hiển thị.</p>
  <ul>
    <li><a href="/bai-hoc/html">HTML</a></li>
    <li><a href="/bai-hoc/css">CSS</a></li>
  </ul>

  <noscript>
    <p>
      Chức năng lọc tức thì cần scripting.
      Bạn vẫn có thể mở từng bài bằng các liên kết trên.
    </p>
  </noscript>
</main>
~~~

Điểm tốt: nội dung chính đã có sẵn **bên ngoài** `noscript`. Thông báo chỉ mô tả phần bị hạn chế.

### 4.2. Không phải fallback cho 404

~~~html
<script src="/js/app.js" defer></script>
<noscript>
  <p>Không tải được app.js.</p>
</noscript>
~~~

Đoạn trên diễn đạt **không chính xác**. `noscript` không được bật chỉ vì `app.js` thất bại. Nếu scripting disabled, thông báo về lỗi tải tệp lại có thể không liên quan.

### 4.3. Không phải fallback cho lỗi cú pháp hoặc exception

~~~html
<script>
  throw new Error("Lỗi khởi tạo minh họa");
</script>
<noscript>
  <p>Mã JavaScript đã gặp exception.</p>
</noscript>
~~~

Nếu scripting enabled, script có thể ném lỗi và `noscript` vẫn không hiển thị. Không nên dạy người học rằng `noscript` là một cơ chế `try/catch` của HTML.

### 4.4. `noscript` trong `head` có quy tắc riêng

Ở phần `head`, HTML parser áp dụng những quy tắc nội dung và insertion mode đặc biệt cho `noscript`. Không thể chuyển nguyên một đoạn `<noscript><p>…</p></noscript>` vào `head` rồi kỳ vọng hành vi y như trong `body`.

**Đối với lời giải thích bằng văn bản cho người dùng**, đặt `noscript` ở nơi hợp lệ trong `body`, với cấu trúc HTML phù hợp.

### 4.5. Tắt script sau khi trang đã parse không làm `noscript` “mở lại”

Nếu ứng dụng đã được phân tích trong một môi trường có scripting enabled, một lỗi về sau hoặc việc chặn một request **không khiến trình duyệt phân tích lại** những thẻ `noscript` cũ theo nhánh scripting-disabled.

Khi thử “Disable JavaScript” trong DevTools, phải **tải lại tài liệu** theo cách công cụ hướng dẫn để kiểm tra trạng thái parser từ đầu.

### 4.6. `noscript` không thay thế progressive enhancement

Ví dụ trang không bền vững:

~~~html
<main id="ung-dung"></main>
<script src="/assets/app.js" defer></script>
<noscript>Vui lòng bật JavaScript.</noscript>
~~~

Nếu scripting bật nhưng script 404, `<main>` vẫn trống. Thẻ `noscript` không giải quyết được lỗi này.

Một lựa chọn bền vững:

~~~html
<main>
  <h1>Tài liệu HTML</h1>
  <p>Chọn một bài học để bắt đầu.</p>
  <ul>
    <li><a href="/bai-hoc/cau-truc">Cấu trúc trang HTML</a></li>
    <li><a href="/bai-hoc/lien-ket">Liên kết và URL</a></li>
  </ul>
</main>
<script src="/assets/tang-cuong.js" defer></script>
~~~

JavaScript có thể thêm tìm kiếm, đánh dấu đã đọc, gợi ý hoặc lọc — **không phải nguồn duy nhất tạo phần nội dung thiết yếu**.

## 5. Script bị tải lỗi: những nguyên nhân cần phân biệt

Giả sử:

~~~html
<script src="/static/app.js" defer></script>
~~~

Một thất bại khi lấy script có thể do:

| Nhóm lỗi | Ví dụ | Dấu hiệu có thể kiểm tra |
| --- | --- | --- |
| Đường dẫn/tên tệp | `/static/app.js` không tồn tại; URL sai chữ hoa/thường | Network 404, URL được yêu cầu không đúng |
| Máy chủ | 5xx, gateway lỗi hoặc trả trang HTML lỗi | Network status/response |
| Mạng | Offline, DNS, TLS, request timeout hoặc reset | Request failed/blocked |
| Chính sách trình duyệt | CSP `script-src` từ chối nguồn hoặc inline script | Console báo vi phạm CSP |
| Nội dung hỗn hợp | HTTPS tải tài nguyên HTTP không được phép | Mixed-content warning/block |
| Kiểu nội dung | Module nhận response với MIME không hợp lệ | Console báo strict MIME |
| Integrity | Hash `integrity` không khớp hoặc điều kiện xác minh không đạt | SRI error/blocked |
| Import phụ thuộc | Entrypoint module có import một tệp khác bị lỗi | Network/Console trong module graph |
| Phần mềm chặn tài nguyên | Extension, firewall, cấu hình mạng | Request canceled/blocked, phụ thuộc môi trường |

Các nhóm này có thể cùng dẫn tới **UI không được tăng cường**, nhưng cách sửa khác nhau. Không thể kết luận “người dùng tắt JavaScript” chỉ từ việc một nút không phản hồi.

### 5.1. Sai URL hoặc 404

~~~html
<script src="/assets/ten-khong-ton-tai.js" defer></script>
~~~

Khi server trả 404, tài nguyên script không thể được thực thi như mã ứng dụng mong đợi. Tab **Network** giúp thấy URL, mã trạng thái và request failed. Nếu trang được mở bằng `file://`, cơ chế URL/gốc và các hạn chế riêng của trình duyệt có thể ảnh hưởng việc thử; nên dùng môi trường server phát triển khi kiểm tra request thật.

### 5.2. 200 không bảo đảm script hợp lệ

Server có thể trả **HTTP 200** nhưng body lại là **HTML của trang đăng nhập** thay vì JavaScript. Với module, việc kiểm tra MIME đặc biệt nghiêm; script có thể bị từ chối vì response không phải JavaScript MIME phù hợp.

Ngay cả khi script được lấy thành công, nội dung có thể có **syntax error** hoặc logic khởi tạo sai. Vì vậy, “Network màu xanh” không chứng minh giao diện hoạt động.

### 5.3. CSP có thể chặn script riêng lẻ

Ví dụ một chính sách chặt:

~~~http
Content-Security-Policy: script-src 'self'
~~~

Một script lấy từ origin không được phép hoặc inline script không thỏa chính sách có thể bị từ chối. Điều đó **không đồng nghĩa** HTML parser chuyển sang scripting-disabled.

**Không dùng `<noscript>` làm bộ phát hiện CSP.** Phải kiểm tra Console, cấu hình header/chính sách, nguồn script và cơ chế nonce/hash nếu có.

### 5.4. Subresource Integrity (SRI)

~~~html
<script
  src="https://cdn.example.test/widget.js"
  integrity="sha384-REPLACE_WITH_REAL_HASH"
  crossorigin="anonymous"
  defer></script>
~~~

Hash trên là **placeholder minh họa, không phải mã hash hoạt động**. Khi triển khai, cần tạo hash từ **tệp phát hành đúng** và cấu hình CORS/cross-origin phù hợp. Nếu nội dung không khớp integrity, trình duyệt có thể từ chối tài nguyên dù request được tải.

Đừng sửa bằng cách **tắt SRI vô điều kiện**; cần kiểm tra bản build, file CDN và quy trình triển khai.

### 5.5. Module imports và đường dẫn phụ thuộc

~~~html
<script type="module" src="/js/main.js"></script>
~~~

Ngay cả khi `main.js` tồn tại, một import từ bên trong:

~~~js
import { khoiTao } from "./phu-thuoc.js";
khoiTao();
~~~

vẫn có thể làm module graph không đánh giá được nếu `phu-thuoc.js` không tìm thấy, lỗi MIME, bị CSP/CORS chặn hoặc có lỗi trong khi đánh giá. Chẩn đoán phải xem **cả phụ thuộc**, không chỉ entrypoint.

### 5.6. Lỗi chặn request không phải là “người dùng cố ý tắt JS”

Một máy mạng công ty có thể chặn CDN, một extension có thể chặn một URL hoặc kết nối có thể rớt. Người dùng vẫn có thể muốn chạy JavaScript và đã cho phép nó.

Thông báo phù hợp là **mô tả tính năng không khả dụng và lối đi tiếp tục**; không đổ lỗi cho thiết lập người dùng khi chưa có bằng chứng.

## 6. Script tải được nhưng **chạy lỗi**

Tải tài nguyên thành công mới chỉ là một phần. JavaScript còn phải được phân tích cú pháp, đánh giá và khởi tạo giao diện.

### 6.1. Syntax error

Ví dụ nội dung `app.js` bị lỗi cú pháp:

~~~js
const danhSach = [1, 2, 3;
console.log(danhSach);
~~~

Dấu `]` đóng mảng bị thiếu. Trình duyệt có thể đã **tải đủ tệp**, nhưng parser JavaScript không thể thực thi đoạn mã đó. Trong Console thường có thông báo `SyntaxError`.

Lỗi này **không biến trình duyệt thành scripting-disabled**; một script độc lập khác có thể vẫn chạy bình thường.

### 6.2. Runtime exception

~~~js
const nut = document.getElementById("nut-khong-ton-tai");
nut.addEventListener("click", () => {
  console.log("Clicked");
});
~~~

Nếu `nut` là `null`, việc gọi `addEventListener()` ném lỗi. Lý do có thể là:

- HTML không có phần tử được mong đợi.
- Script chạy **trước khi DOM liên quan được tạo**.
- ID sai hoặc phần tử bị thay đổi khi triển khai.

Trong trường hợp này, request `app.js` có thể hoàn toàn thành công nhưng tính năng vẫn không được khởi tạo.

### 6.3. Khởi tạo được một phần

~~~js
const trangThai = document.getElementById("trang-thai");
trangThai.textContent = "Đang chuẩn bị...";

// Một phần việc đã làm trước khi phát sinh lỗi.
const loi = document.querySelector("#khong-ton-tai");
loi.textContent = "Không thể tới đây";

// Những dòng tiếp theo có thể không chạy.
trangThai.textContent = "Đã sẵn sàng";
~~~

Kết quả có thể là một giao diện **nửa khởi tạo**, chứ không phải hoàn toàn trống. Đây là lý do phải thiết kế các trạng thái tăng cường sao cho **chưa sẵn sàng thì không hiện điều khiển phụ thuộc JavaScript**.

### 6.4. Lỗi trong event handler

~~~js
button.addEventListener("click", () => {
  throw new Error("Lỗi khi người dùng nhấn");
});
~~~

Script đã tải, listener đã được gắn, nhưng **thao tác sau đó** mới thất bại. Sự kiện `error` của **phần tử script dùng để tải resource** không phải cơ chế chung để phát hiện loại lỗi này.

### 6.5. Promise rejection

~~~js
async function napDuLieu() {
  const response = await fetch("/api/bai-hoc");
  if (!response.ok) {
    throw new Error("Không lấy được dữ liệu bài học");
  }
  return response.json();
}
~~~

Nếu caller không xử lý trường hợp Promise bị reject, ứng dụng có thể không cập nhật được UI. Cần có xử lý có chủ đích:

~~~js
async function taiDanhSach() {
  const trangThai = document.getElementById("trang-thai");

  try {
    const duLieu = await napDuLieu();
    trangThai.textContent =
      "Đã nhận " + duLieu.length + " bài học.";
  } catch (error) {
    // Không xóa nội dung nền tảng có sẵn.
    trangThai.textContent =
      "Chưa cập nhật được danh sách mới. Bạn vẫn có thể " +
      "dùng các liên kết bài học có sẵn.";
    console.error("Tải danh sách thất bại:", error);
  }
}
~~~

Trong dự án thật, phải kiểm tra schema và quyền truy cập trước khi dùng dữ liệu API. Ví dụ này tập trung vào **đường đi khi lỗi**: giữ nguyên HTML nền tảng thay vì thay nó bằng một vùng trắng.

### 6.6. Một lỗi không chứng minh mọi mã JavaScript đều ngừng

Khi một file hoặc callback ném exception, trình duyệt có thể tiếp tục xử lý những tác vụ/sự kiện khác theo mô hình event loop. Vì vậy, kết luận “trang có một exception nên **mọi** mã JS bị tắt” thường sai.

Hãy phân biệt:

- Một script không parse được.
- Một script đã chạy một phần rồi throw.
- Một callback lỗi.
- Một Promise bị reject.
- Một tính năng đã khởi tạo nhưng request phụ thuộc thất bại.

Mỗi trường hợp cần cách kiểm tra và xử lý trạng thái tương ứng.

## 7. Sự kiện `load`, `error` và giới hạn của khả năng phát hiện lỗi

Các sự kiện có tên giống nhau nhưng diễn ra ở **đối tượng và giai đoạn khác nhau**.

### 7.1. `error` của script element: tập trung vào tải/ xử lý tài nguyên

Ví dụ minh họa khi **JavaScript bootstrap đã có thể chạy**:

~~~html
<p id="thong-bao">
  Bài học cơ bản có sẵn. Tính năng phụ đang được chuẩn bị.
</p>
<script>
  const scriptPhu = document.createElement("script");
  scriptPhu.src = "/assets/tinh-nang-phu.js";
  scriptPhu.async = true;

  scriptPhu.addEventListener("load", () => {
    console.log("Tài nguyên script đã tải/xử lý.");
  });

  scriptPhu.addEventListener("error", () => {
    document.getElementById("thong-bao").textContent =
      "Không tải được tính năng bổ sung; " +
      "nội dung bài học vẫn sử dụng được.";
  });

  document.head.append(scriptPhu);
</script>
~~~

**Giới hạn cần nói rõ:**

- Đoạn bootstrap cũng là JavaScript. **Nếu scripting bị tắt**, nó không chạy để gắn listener.
- Nếu chính inline bootstrap bị CSP chặn, cơ chế này cũng không được khởi tạo.
- `error` trên script element có thể phản ánh lỗi nạp/xử lý resource, **không phải lời cam kết sẽ báo mọi exception trong mã JavaScript đã thực thi**.
- `load` không đồng nghĩa “toàn bộ ứng dụng khởi tạo thành công”; mã còn có thể throw hoặc phụ thuộc vào API khác.
- Với script/module động có cấu trúc phức tạp, cần kiểm thử semantics sự kiện trong trình duyệt mục tiêu.

### 7.2. Lỗi thực thi JavaScript và global error

Trong ứng dụng đang chạy, có thể ghi nhận một số lỗi chưa được xử lý:

~~~js
window.addEventListener("error", (event) => {
  console.error("Lỗi được báo ở phạm vi window:", event.message);
});
~~~

Đây là phương tiện **quan sát lỗi**, không bảo đảm bắt mọi lỗi. Lỗi từ script cross-origin có thể bị hạn chế thông tin; `error` của resource có ngữ nghĩa và đường lan truyền riêng, và một số lỗi không được báo theo cách bạn mong muốn.

Để phát hiện Promise rejection chưa được xử lý:

~~~js
window.addEventListener("unhandledrejection", (event) => {
  console.error("Promise rejection chưa được xử lý:", event.reason);
});
~~~

**Không dùng** hai listener này thay cho `try/catch`, `.catch()` và thông báo lỗi sát nghiệp vụ. Cũng không khẳng định chúng có thể tự động sửa tính năng đã hỏng.

### 7.3. Vì sao không kiểm tra “JS bật” bằng cách chạy JS rồi ghi “JS bật”?

~~~js
document.documentElement.dataset.js = "enabled";
~~~

Nếu câu lệnh trên chạy, nó chứng minh **đoạn mã này đã thực thi tới đây**. Nhưng nó không chứng minh:

- Mọi file JavaScript đều tải.
- Mọi module import được.
- Tính năng form, filter, search đều khởi tạo.
- Không có lỗi bất đồng bộ xuất hiện sau đó.

Khi scripting tắt, câu lệnh **không chạy** — nó không thể tự thay bằng một thông báo để nói “JS tắt”.

### 7.4. Kiểm tra tính năng cụ thể tốt hơn kiểm tra cờ chung

Thay vì:

~~~js
document.body.classList.add("js-enabled");
~~~

rồi CSS làm hiện **mọi nút JavaScript** ngay lập tức, hãy để mỗi tính năng tự xác nhận việc khởi tạo:

~~~js
const nutLoc = document.getElementById("loc-bai-hoc");

if (nutLoc) {
  nutLoc.addEventListener("click", xuLyLoc);
  nutLoc.hidden = false;
}
~~~

Chỉ hiện nút khi handler cụ thể đã được gắn thành công. Các thao tác có thể còn thất bại **khi người dùng nhấn**, nhưng bạn tránh được tình trạng nút xuất hiện ngay cả khi script chưa khởi tạo.

### 7.5. `navigator.onLine` không phải bộ phát hiện script 404

~~~js
console.log(navigator.onLine);
~~~

Giá trị này chỉ là một **tín hiệu về tình trạng kết nối** theo cách trình duyệt/hệ điều hành nhận biết. Nó không chứng minh đường dẫn `app.js`, API hoặc CDN cụ thể có thể truy cập, và cũng không cho biết **scripting bị tắt**. Không dùng nó như điều kiện duy nhất quyết định có hiển thị fallback hay không.

### 7.6. Không tự báo lỗi tải script bằng JavaScript khi JavaScript bị tắt

Đây là hạn chế logic:

~~~text
Muốn chạy một JS handler báo lỗi
          |
          +-- Cần có JS đang chạy
          |
          +-- Nếu scripting disabled -> handler không thể thực thi
~~~

Vì vậy, một fallback chịu lỗi thật sự phải bắt đầu từ **HTML có nội dung hữu ích**, chứ không chỉ “thêm một listener báo lỗi”.

## 8. `async`, `defer` và `type="module"`: thời điểm chạy cũng quan trọng

Không phải lỗi nào nhìn như “script hỏng” cũng do mạng. Đôi khi file tải thành công nhưng **thời điểm chạy** không phù hợp.

### 8.1. Script classic không có `async`/`defer`

~~~html
<head>
  <script src="/js/app.js"></script>
</head>
<body>
  <button id="gui">Gửi</button>
</body>
~~~

Script classic bên ngoài được parser gặp ở `head` thường có thể **chặn việc phân tích HTML** trong lúc lấy/đánh giá theo quy tắc, vì vậy nếu code cố tìm `#gui` ngay ở top-level thì element **chưa được parser tạo**.

~~~js
const nut = document.getElementById("gui"); // Có thể null.
~~~

Giải pháp có thể là đặt script vào vị trí thích hợp, dùng `defer` cho script classic bên ngoài, hoặc chờ thời điểm DOM đã sẵn sàng theo thiết kế.

### 8.2. `defer` cho classic external script

~~~html
<script src="/js/app.js" defer></script>
~~~

Với classic script có `src`, `defer` yêu cầu trình duyệt tiếp tục parse HTML và đánh giá script sau khi tài liệu được parse theo quy tắc, trước `DOMContentLoaded`. Các deferred classic scripts thường giữ **thứ tự xuất hiện**.

`defer` **không làm script miễn nhiễm** khỏi 404, CSP, lỗi cú pháp hoặc runtime.

**Lưu ý:** `defer` không đem cùng tác dụng cho inline classic script không có `src`. Đừng dùng `<script defer>…</script>` rồi giả định đoạn inline sẽ được trì hoãn như một tệp external deferred.

### 8.3. `async` cho classic script

~~~html
<script src="/js/analytics.js" async></script>
~~~

Script dùng `async` được tải song song và có thể đánh giá ngay khi sẵn sàng, **không bảo đảm thứ tự với các script async khác**. Phù hợp với đoạn độc lập khi việc chạy sớm hoặc muộn không ảnh hưởng nội dung cốt lõi.

Không nên đặt hai file có quan hệ phụ thuộc theo thứ tự:

~~~html
<script src="/js/thu-vien.js" async></script>
<script src="/js/su-dung-thu-vien.js" async></script>
~~~

rồi mong file thứ nhất luôn chạy trước. Lỗi `ReferenceError` có thể phát sinh dù cả hai tải thành công.

### 8.4. Module script

~~~html
<script type="module" src="/js/main.js"></script>
~~~

Module scripts thường có hành vi **trì hoãn đánh giá tương tự deferred scripts** theo quy tắc module, cùng cơ chế resolve/load module graph. Có thêm các yêu cầu như CORS, MIME và import resolution.

`defer` đặt trên module script thường không có thêm tác dụng. `async` với module có semantics riêng: có thể khiến graph module được xử lý theo thời điểm sẵn sàng thay vì trật tự defer thông thường.

Một module thất bại vì **import phụ thuộc** vẫn thuộc nhóm “scripting enabled, nhưng tính năng không khởi tạo được”.

### 8.5. `DOMContentLoaded` không chứng minh ứng dụng sẵn sàng

~~~js
document.addEventListener("DOMContentLoaded", () => {
  console.log("DOM đã được parse.");
});
~~~

`DOMContentLoaded` báo giai đoạn DOM đã được phân tích và các deferred/module scripts liên quan đã được xử lý theo quy tắc. Nó **không đồng nghĩa**:

- Mọi `fetch()` hoàn tất.
- Mọi thao tác bất đồng bộ của ứng dụng thành công.
- Không có deferred/module script nào bị lỗi.
- Tất cả điều khiển JavaScript đã được gắn listener.

Một ứng dụng cần trạng thái *ready* của **từng chức năng**, không chỉ một sự kiện ở cấp document.

### 8.6. Sự kiện `window.load` cũng không bảo đảm “không có lỗi”

Sự kiện `load` của window liên quan tới việc tài liệu và những tài nguyên tham gia vào điều kiện tải được xử lý. Nhưng một request có thể thất bại hoặc JS có thể ném exception trong quá trình tải. **Việc event `load` xảy ra không xác minh đúng chức năng nghiệp vụ.**

### 8.7. `nomodule` không phải fallback cho JavaScript bị tắt

~~~html
<script type="module" src="/js/app-modern.js"></script>
<script nomodule src="/js/app-legacy.js"></script>
~~~

`nomodule` được dùng cho **môi trường không hỗ trợ module scripts** trong những chiến lược tương thích phù hợp. Nó **không phải** một nhánh HTML xuất hiện khi scripting hoàn toàn bị tắt.

Nếu scripting disabled, cả modern module script và classic `nomodule` script đều không cung cấp chức năng JavaScript. Nội dung nền tảng vẫn phải có trong HTML.

### 8.8. Khi nào nên chọn từng loại?

| Trường hợp | Lựa chọn tham khảo | Cần lưu ý |
| --- | --- | --- |
| Classic JS phụ thuộc DOM và các file có thứ tự | `defer` trên external script | Vẫn xử lý lỗi tải/thực thi. |
| Script độc lập, không quyết định nội dung chính | `async` | Không dựa vào thứ tự chạy. |
| Ứng dụng dùng import/export JavaScript | `type="module"` | Kiểm tra module graph, CORS/MIME và lỗi import. |
| Nội dung HTML cốt lõi | **Không phụ thuộc script** | Render từ server hoặc HTML sẵn. |
| Môi trường không hỗ trợ module | `nomodule` khi thiết kế tương thích phù hợp | Không giải quyết scripting disabled. |

**Quy tắc:** `async`/`defer` là công cụ **lập lịch tải và thực thi**, không phải công tắc bật/tắt scripting hoặc hệ thống fallback.

## 9. Chiến lược phát triển: HTML nền tảng trước, JavaScript tăng cường sau

**Progressive enhancement** phù hợp đặc biệt với nội dung học, điều hướng, biểu mẫu và trang cần chịu mạng chậm.

### 9.1. Thiết kế khởi đầu tốt

~~~html
<main>
  <h1>Bài học HTML</h1>
  <p>Chọn nội dung bạn muốn đọc.</p>
  <ul>
    <li><a href="/html/nen-tang">HTML nền tảng</a></li>
    <li><a href="/html/bieu-mau">Biểu mẫu</a></li>
  </ul>
</main>

<script src="/assets/bo-loc-tang-cuong.js" defer></script>
~~~

Trước khi JS có mặt, người dùng **đã đọc và mở được liên kết**. Nếu tệp JS lỗi, trang chỉ thiếu một tính năng phụ.

### 9.2. Thiết kế khởi đầu yếu

~~~html
<main id="root">
  <p>Đang tải...</p>
</main>
<script src="/js/entire-app.js" defer></script>
~~~

Nếu script thất bại, trang có thể kẹt ở “Đang tải...” mãi. Với tài liệu học hoặc chức năng cốt lõi, cách này không bảo đảm người dùng tiếp tục được.

### 9.3. Giữ những thứ quan trọng trong HTML

Nên có từ đầu:

- Tiêu đề trang và cấu trúc heading.
- Nội dung chính tối thiểu có giá trị.
- Liên kết với `href` thật.
- Nhãn và biểu mẫu HTML phù hợp khi có server xử lý.
- Thông tin hỗ trợ/đường quay lại khi dịch vụ nâng cao không khả dụng.
- Thông báo dễ hiểu bằng văn bản, không chỉ biểu tượng hoặc hiệu ứng.

Chỉ tăng cường sau bằng JavaScript:

- Lọc danh sách tại chỗ.
- Đánh dấu/ghi nhớ trạng thái cục bộ.
- Tìm kiếm gợi ý thời gian thực.
- Xem trước dữ liệu trước khi gửi.
- Mở rộng nội dung có thể dùng `<details>` sẵn khi không cần logic tùy biến.

### 9.4. Form có hành vi native và server fallback

~~~html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Tìm bài học</label>
  <input id="tu-khoa" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Nếu server có endpoint `/tim-kiem` thật, người dùng vẫn tìm kiếm bằng request GET khi JS tắt hoặc lỗi. Script có thể tăng cường gợi ý tìm kiếm, nhưng không cần chiếm quyền submit trừ khi đã có giải pháp trả kết quả và xử lý lỗi đầy đủ.

**Không tuyên bố mẫu trên hoạt động khi máy chủ chưa triển khai `/tim-kiem`.** Khả năng chịu lỗi còn phụ thuộc endpoint, kết nối, cách render kết quả và mã trạng thái HTTP.

### 9.5. Không chặn submit mặc định quá sớm

~~~js
form.addEventListener("submit", (event) => {
  event.preventDefault();
  // Nếu fetch sau đó thất bại mà không có đường đi khác,
  // người dùng bị mất chức năng native vốn đang hoạt động.
});
~~~

Hãy cân nhắc **giữ native submit** nếu mục đích không đòi hỏi AJAX. Nếu tăng cường bằng fetch, cần kế hoạch rõ về lỗi, trạng thái chờ, thông báo, retry, bảo toàn giá trị và thao tác phục hồi.

### 9.6. Đừng biến liên kết thành nút chỉ chạy JS

Không tốt:

~~~html
<a href="#" onclick="moBaiHoc()">Mở bài học</a>
~~~

Khi JS không chạy, `href="#"` không mở trang bài học. Khi script chạy mà handler lỗi, người dùng cũng có thể chỉ nhảy tới đầu trang.

Tốt hơn:

~~~html
<a href="/bai-hoc/nen-tang">Mở bài học nền tảng</a>
~~~

Nếu cần chuyển trang phía client, có thể tăng cường trên liên kết **đã có đích hợp lệ**, miễn là vẫn giữ hành vi fallback trong điều kiện tương ứng.

### 9.7. Nội dung nền tảng và khả năng tiếp cận

HTML native có:

- Tên link và đích rõ.
- Nhãn `<label>` cho input.
- Trình tự DOM có ý nghĩa.
- Nút bấm native cho hành động.
- `<details>`/`<summary>` để mở/đóng phần giải thích cơ bản.

Những yếu tố này giúp người dùng bàn phím, trình đọc màn hình và các môi trường tải tài nguyên không ổn định. **Dự phòng khi JS lỗi và khả năng tiếp cận là hai yêu cầu có liên hệ nhưng không thay thế nhau**: vẫn cần kiểm tra focus, thông báo trạng thái và ngữ nghĩa của các tính năng được tăng cường.

## 10. Chỉ hiển thị điều khiển JavaScript **sau khi khởi tạo thành công**

Một nguyên tắc có thể áp dụng trực tiếp: **đừng đưa một nút bắt buộc JS vào trạng thái “nhìn như hoạt động” trước khi handler của nó sẵn sàng**.

### 10.1. Sai: nút xuất hiện ngay nhưng handler nằm ở tệp dễ thất bại

~~~html
<button id="nut-loc" type="button">Lọc bài học</button>
<script src="/assets/loc-bai-hoc.js" defer></script>
~~~

Nếu tệp không tải, nút vẫn hiển thị và nhận focus, nhưng nhấn không có kết quả. Người dùng không biết lỗi ở đâu.

### 10.2. Tốt hơn: nút được ẩn từ HTML, script mở sau khi gắn hành vi

~~~html
<ul id="danh-sach">
  <li><a href="/bai-1">Bài HTML 1</a></li>
  <li><a href="/bai-2">Bài HTML 2</a></li>
</ul>

<button id="nut-loc" type="button" hidden>
  Lọc bài học
</button>
<script src="/assets/loc-bai-hoc.js" defer></script>
~~~

Nội dung `loc-bai-hoc.js` có thể:

~~~js
const nut = document.getElementById("nut-loc");
const danhSach = document.getElementById("danh-sach");

if (nut && danhSach) {
  nut.addEventListener("click", () => {
    // Ví dụ minh họa: xử lý lọc danh sách.
    console.log("Điều khiển lọc đã được kích hoạt.");
  });

  // Chỉ hiện sau khi các phụ thuộc và listener cơ bản đã tồn tại.
  nut.hidden = false;
}
~~~

Khi scripting disabled, tệp lỗi, hoặc script không thể thực thi tới đoạn cuối:

- Danh sách HTML vẫn hiển thị.
- Các liên kết vẫn có `href` thật.
- Nút tăng cường còn `hidden`, không tạo điểm Tab vô ích.
- Không cần dựa vào `noscript` để “cứu” nút.

**Giới hạn của cách này:** nó bảo vệ giai đoạn **khởi tạo ban đầu**. Nếu callback sau khi nút hiện mới lỗi, cần xử lý lỗi trong callback. `nut.hidden = false` không chứng minh tất cả request trong tương lai sẽ thành công.

### 10.3. `hidden` và `disabled` phục vụ hai mục đích khác nhau

| Cách dùng | Mục tiêu phù hợp | Rủi ro nếu dùng sai |
| --- | --- | --- |
| `hidden` cho tính năng chỉ có khi JS được khởi tạo | Không xuất hiện/không nhận Tab khi chưa sẵn sàng | Nếu JS không chạy, tính năng không xuất hiện; HTML cốt lõi phải độc lập |
| `disabled` cho một điều khiển HTML đang có trạng thái không khả dụng | Cho biết điều khiển không thể kích hoạt, thường loại khỏi Tab | Nếu JS thất bại trước khi bật lại, điều khiển có thể bị khóa mãi |
| `aria-disabled="true"` | Công bố trạng thái không khả dụng khi vẫn cần giữ điều khiển trong thứ tự focus | Không tự ngăn click hoặc Enter/Space; phải tự xử lý |
| `aria-hidden="true"` | Loại nội dung khỏi cây trợ năng trong những trường hợp phù hợp | Không tự ngăn focus; không dùng để “ẩn nút JS” khỏi bàn phím |

Khi viết giao diện cần JS, ưu tiên cơ chế **trực tiếp có ngữ nghĩa** hơn là dàn nhiều class như `js-on`, `js-off` rồi suy đoán lúc nào chúng đồng bộ.

### 10.4. Tránh “ẩn toàn bộ trang cho tới khi script chạy”

Một anti-pattern:

~~~html
<body style="display:none">
  <h1>Bài học HTML</h1>
  <p>Nội dung chính của bài.</p>
  <script src="/assets/mo-trang.js"></script>
</body>
~~~

Nếu script không tải, cả nội dung HTML đã có cũng không hiển thị. Với một trang học hoặc trang thông tin, điều này đi ngược mục tiêu chịu lỗi.

Tốt hơn: **chỉ ẩn đúng phần tăng cường chưa sẵn sàng**, giữ nội dung, liên kết và biểu mẫu nền tảng bình thường.

### 10.5. Khi CSS không tải, `hidden` có giữ ý nghĩa không?

Thuộc tính `hidden` là **tín hiệu trạng thái HTML**, không phải tên class CSS tự đặt. Trình duyệt thường không hiển thị phần tử có `hidden` ngay cả khi stylesheet của dự án không tải. Tuy nhiên, CSS của tác giả có thể ảnh hưởng việc hiển thị nếu cố ghi đè quy tắc liên quan; cần tránh những rule vô tình làm các phần tử `hidden` xuất hiện.

Không đánh đồng:

~~~html
<button hidden>Chưa sẵn sàng</button>
~~~

với:

~~~html
<button class="an-khi-chua-co-js">Chưa sẵn sàng</button>
~~~

Ở phiên bản thứ hai, nếu CSS chứa class bị chặn, nút sẽ **không còn bị ẩn** chỉ vì class có tên “ẩn”. Đây là một lý do nên dùng thuộc tính HTML phù hợp cho trạng thái không tương tác.

## 11. Ví dụ hoàn chỉnh: danh sách bài học vẫn dùng được khi scripting tắt hoặc script lỗi

Ví dụ sau có thể lưu thành một tệp `.html` rồi mở. Nó **không yêu cầu server, thư viện ngoài hay API mạng** để thể hiện các phần cốt lõi.

Thiết kế:

- Một tiêu đề, ba liên kết nội bộ và ba mục nội dung được viết **trực tiếp trong HTML**.
- Các liên kết có `href="#..."` dẫn tới những section đã tồn tại.
- Một khối `<details>` có thể mở/đóng **không cần JavaScript**.
- Nút “Chỉ hiện bài về HTML” có `hidden` ngay từ nguồn.
- JavaScript đặt cuối body; chỉ sau khi gắn listener mới cho hiện nút.
- Nếu JavaScript thất bại, mọi mục bài học vẫn được thấy và đọc.
- `<noscript>` đưa lời giải thích riêng cho môi trường không chạy scripting, không tuyên bố phát hiện mọi lỗi tải.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Danh sách bài học HTML hoạt động cả khi JavaScript lỗi.">
    <title>Bài học HTML và CSS</title>
    <style>
      body {
        max-width: 55rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }

      nav ul {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
        padding-inline-start: 1.5rem;
      }

      section {
        border: 1px solid currentColor;
        border-radius: 0.5rem;
        padding: 1rem;
        margin-block: 1rem;
      }

      button {
        font: inherit;
        padding: 0.5rem;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <header>
      <p>Thư viện học web</p>
      <nav aria-label="Điều hướng bài học">
        <ul>
          <li><a href="#cac-bai">Danh sách bài học</a></li>
          <li><a href="#bai-html">Bài về HTML</a></li>
          <li><a href="#faq">Câu hỏi thường gặp</a></li>
        </ul>
      </nav>
    </header>

    <main>
      <h1>Bài học HTML và CSS</h1>
      <p>
        Các nội dung sau có sẵn trong HTML.
        JavaScript chỉ bổ sung chức năng lọc tại chỗ.
      </p>

      <noscript>
        <p>
          Môi trường đang không chạy scripting.
          Bạn vẫn có thể đọc và mở từng mục bằng liên kết ở trên.
          Chức năng lọc tại chỗ không khả dụng.
        </p>
      </noscript>

      <p id="trang-thai-loc" role="status">
        Đang hiển thị toàn bộ bài học.
      </p>

      <button id="nut-loc" type="button" hidden aria-pressed="false">
        Chỉ hiện bài về HTML
      </button>

      <div id="cac-bai">
        <section id="bai-html" data-chu-de="html">
          <h2>Giới thiệu HTML</h2>
          <p>
            HTML mô tả cấu trúc và ý nghĩa của nội dung web.
          </p>
          <a href="#faq">Xem câu hỏi thường gặp</a>
        </section>

        <section id="bai-css" data-chu-de="css">
          <h2>Giới thiệu CSS</h2>
          <p>
            CSS kiểm soát cách trình bày nội dung được tạo bởi HTML.
          </p>
          <a href="#faq">Xem câu hỏi thường gặp</a>
        </section>

        <section id="bai-bieu-mau" data-chu-de="html">
          <h2>Biểu mẫu HTML</h2>
          <p>
            Phần tử form, label và input cung cấp cơ chế nhập dữ liệu.
          </p>
          <a href="#faq">Xem câu hỏi thường gặp</a>
        </section>
      </div>

      <section id="faq">
        <h2>Câu hỏi thường gặp</h2>
        <details>
          <summary>Không có JavaScript thì tôi có học được không?</summary>
          <p>
            Có. Tiêu đề, đoạn văn, liên kết và phần giải thích
            vẫn có sẵn trong HTML.
          </p>
        </details>
      </section>
    </main>

    <footer>
      <p>Trang ví dụ dùng HTML làm nền tảng và script làm tăng cường.</p>
    </footer>

    <script>
      (() => {
        const nut = document.getElementById("nut-loc");
        const vungBai = document.getElementById("cac-bai");
        const trangThai = document.getElementById("trang-thai-loc");

        if (!nut || !vungBai || !trangThai) return;

        const cacMuc = [...vungBai.querySelectorAll("section[data-chu-de]")];
        if (cacMuc.length === 0) return;

        let chiHTML = false;

        function capNhatLoc() {
          for (const muc of cacMuc) {
            muc.hidden = chiHTML && muc.dataset.chuDe !== "html";
          }

          nut.setAttribute("aria-pressed", String(chiHTML));
          trangThai.textContent = chiHTML
            ? "Đang hiển thị các bài thuộc nhóm HTML."
            : "Đang hiển thị toàn bộ bài học.";
        }

        nut.addEventListener("click", () => {
          chiHTML = !chiHTML;
          capNhatLoc();
        });

        // Chỉ hiện nút sau khi đã kiểm tra node và gắn listener.
        nut.hidden = false;
      })();
    </script>
  </body>
</html>
~~~

### 11.1. Vì sao nội dung không phụ thuộc script?

Ngay từ HTML source đã có:

- Heading `<h1>` và ba heading `<h2>`.
- Ba section có nội dung thực.
- Ba liên kết điều hướng với fragment ID trùng đúng đích.
- Một `details/summary` có hành vi native.

JavaScript chỉ quyết định **lọc các section**, không sinh tất cả nội dung từ một vùng trống.

### 11.2. Nếu scripting hoàn toàn bị tắt

Dự kiến:

1. Trình duyệt phân tích phần `noscript` ở body theo trạng thái scripting-disabled phù hợp.
2. Thông báo `noscript` có thể xuất hiện.
3. Nút lọc vẫn `hidden` vì không có JS bật nó.
4. Cả ba bài học, liên kết điều hướng và câu hỏi dạng `details` vẫn dùng được.

### 11.3. Nếu inline script bị chặn hoặc mã không chạy

Dự kiến:

1. HTML parser vẫn có thể ở trạng thái **scripting enabled**, do đó `noscript` **không tự hiển thị**.
2. Nút lọc vẫn `hidden` vì code không mở nút.
3. Ba section không bị xóa và không bị lọc.
4. Liên kết và `details` vẫn hoạt động bằng HTML gốc.

Bạn có thể mô phỏng trường hợp script bị CSP chặn bằng cách thử **trên bản sao** của tệp với một CSP phù hợp; xem mục kiểm thử bên dưới.

### 11.4. Nếu JavaScript tải chậm

Toàn bộ bài học và các liên kết đã có sẵn **trước khi script chạy**. Khi script hoàn tất khởi tạo, nút lọc mới xuất hiện. Người dùng có thể bắt đầu đọc ngay thay vì đợi một vùng `#app` trống được render.

### 11.5. Nếu CSS bị chặn

Bố cục viền, khoảng cách và Flexbox sẽ không còn, nhưng HTML vẫn có heading, danh sách, link và nội dung theo thứ tự DOM. Nút có `hidden` vẫn có trạng thái HTML phù hợp; việc xử lý lọc bằng `hidden` không phụ thuộc class CSS riêng của tác giả.

### 11.6. Nếu người dùng đang focus một liên kết trong mục bị lọc

Trong ví dụ, việc lọc chỉ diễn ra khi người dùng nhấn nút lọc nằm **trước** các section. Trường hợp ứng dụng phức tạp ẩn một vùng chứa **phần tử đang focus**, cần thêm quản lý focus để không làm người dùng mất vị trí thao tác.

Khi dùng `hidden` để ẩn section, những liên kết trong section đó không nên còn là điểm Tab của vùng đã ẩn. Hãy kiểm tra Tab/Shift+Tab sau mỗi lần lọc.

Các liên kết ở điều hướng đầu trang trong ví dụ trỏ tới **những đích luôn hiển thị** (vùng danh sách, bài HTML và FAQ). Nếu thiết kế một menu trỏ trực tiếp tới mục có thể bị lọc ẩn, cần đồng bộ bộ lọc với thao tác điều hướng để không tạo liên kết fragment tới vùng đang ẩn.

Nút lọc giữ nguyên tên **“Chỉ hiện bài về HTML”** và cập nhật `aria-pressed` giữa `true`/`false` như một **toggle button**. Giữ tên ổn định giúp người dùng công nghệ hỗ trợ hiểu đây là một lựa chọn bật/tắt; trạng thái hiện tại còn được mô tả bằng văn bản ở vùng `role="status"`.

### 11.7. Vì sao không ẩn nội dung bằng CSS rồi mới hiện nhờ JS?

Ví dụ:

~~~css
section {
  display: none;
}
.js-ready section {
  display: block;
}
~~~

Nếu JavaScript bị chặn nhưng CSS vẫn tải, **toàn bộ bài học biến mất**. Đây là lỗi phổ biến của “JS-controlled content visibility”.

Thiết kế tốt hơn là **giữ HTML cốt lõi hiển thị**, chỉ tạo/hiển thị những điều khiển bổ sung sau khi khởi tạo.

### 11.8. Giới hạn của demo

Ví dụ tự chứa dùng inline script để dễ mở bằng tệp HTML độc lập. **Không dùng nó để chứng minh request external script trả 404**, vì không có external script nào trong tệp hoàn chỉnh này.

Để thử đúng trường hợp tải tệp thất bại, tạo một bản sao thử nghiệm và **chuyển nội dung script sang một tệp JavaScript bên ngoài**, sau đó tham chiếu đường dẫn sai hoặc chặn request. Phần HTML nền tảng và nút `hidden` không đổi; xem mục 13.

Ví dụ cũng không lưu trạng thái lọc qua lần tải trang mới và không có endpoint backend. Nó minh họa **nguyên tắc chịu lỗi**, không phải sản phẩm hoàn chỉnh.

## 12. Khi có file JavaScript ngoài: thiết kế fallback không phụ thuộc phát hiện lỗi

Ví dụ một trang thường triển khai trên server:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Học HTML</title>
    <script src="/assets/hoc-html.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Hướng dẫn HTML</h1>
      <p>Đọc nội dung căn bản bằng HTML thuần.</p>
      <a href="/bai-hoc/intro">Mở bài nhập môn</a>

      <button id="nut-tang-cuong" type="button" hidden>
        Đánh dấu đã xem
      </button>
      <p id="phan-hoi" role="status"></p>

      <noscript>
        <p>
          Chức năng đánh dấu cần scripting;
          bài học và liên kết vẫn dùng được.
        </p>
      </noscript>
    </main>
  </body>
</html>
~~~

Với file `/assets/hoc-html.js`:

~~~js
const nut = document.getElementById("nut-tang-cuong");
const phanHoi = document.getElementById("phan-hoi");

if (nut && phanHoi) {
  nut.addEventListener("click", () => {
    phanHoi.textContent = "Đã đánh dấu trong phiên sử dụng này.";
    nut.textContent = "Đã đánh dấu";
    nut.disabled = true;
  });

  nut.hidden = false;
}
~~~

**Khi tệp không tải:**

- Không có mã để mở nút tăng cường.
- `<noscript>` không xuất hiện chỉ vì tải lỗi.
- Người dùng vẫn đọc được heading, đoạn và mở liên kết nếu server có đích `/bai-hoc/intro`.

Đây là dạng **fallback mặc định theo cấu trúc HTML**, không cần lập trình một trình kiểm tra tải lỗi phức tạp.

### 12.1. Có nên luôn thêm spinner “Đang tải”?

Không phải mọi trang đều cần. Nếu bạn viết:

~~~html
<main>
  <p>Đang tải dữ liệu bài học...</p>
</main>
~~~

rồi chờ script thay thế bằng nội dung, người dùng gặp kết nối hỏng có thể kẹt ở thông báo vô hạn.

Thay bằng nội dung đã có giá trị ngay từ server, hoặc có phương án HTML/điều hướng đáng tin cậy cho nội dung bắt buộc. Nếu chờ dữ liệu không tránh được, phải thiết kế:

- Trạng thái đang tải có thời điểm bắt đầu rõ.
- Lỗi và thông báo có thể hiểu.
- Phương án thử lại hoặc truy cập nội dung nền tảng.
- Không xóa bỏ các nội dung đang dùng được.

### 12.2. Khi file JS lỗi nhưng cần thông báo riêng

Một script bootstrap đã tải thành công có thể phát hiện lỗi **một tài nguyên tăng cường khác**, ví dụ qua `error` event của script tạo động. Nhưng chính bootstrap đó có thể cũng thất bại, nên **thông báo JS không được là lối thoát duy nhất**.

Một lựa chọn sản phẩm có kiểm soát:

1. HTML có sẵn bài học và liên kết.
2. JS khởi tạo riêng từng tính năng.
3. Thành công thì hiện điều khiển tương ứng.
4. Thất bại đã phát hiện được thì thêm một thông báo ngắn, không làm trang trắng.
5. Những thất bại chưa thể phát hiện cũng không phá nội dung nền tảng.

### 12.3. Khả năng tiếp cận của thông báo lỗi

Thông báo lỗi quan trọng nên:

- Dùng **văn bản**, không chỉ icon/màu đỏ.
- Nói rõ **hành động bị ảnh hưởng**, không khẳng định người dùng “đã tắt JavaScript” khi chưa chắc.
- Nêu đường đi khác nếu có: “Bạn vẫn có thể đọc bài qua liên kết”.
- Chỉ dùng live region như `role="status"` khi có **thay đổi động thực sự** cần công bố.
- Không đẩy focus bất ngờ mỗi khi một request phụ thất bại.
- Không tự động chặn hoặc vô hiệu hóa các link và form native đang hoạt động.

Ví dụ dễ hiểu hơn “Có lỗi JS”:

> “Không thể bật chức năng lọc tức thì. Danh sách bài học đầy đủ vẫn ở bên dưới.”

Đó là thông báo về **tác động đến người dùng**, không đoán một nguyên nhân kỹ thuật cụ thể.

## 13. Quy trình kiểm thử: chứng minh nguyên nhân, không chỉ quan sát trang trắng

Muốn phân biệt **scripting disabled** với **external script fetch failure**, hãy làm hai bài thử **độc lập**, mỗi lần tải lại tài liệu trong điều kiện đã thiết lập.

### 13.1. Thử A — Tắt JavaScript thật sự rồi tải lại trang

1. Mở trang thử bằng trình duyệt.
2. Dùng tùy chọn **Disable JavaScript** hoặc quyền script của site theo khả năng công cụ.
3. **Tải lại toàn bộ trang HTML** với scripting disabled từ lúc parse.
4. Kiểm tra nội dung `noscript` trong body có xuất hiện theo ngữ cảnh mong đợi không.
5. Kiểm tra HTML nền tảng: heading, link, form và `details`.
6. Thử Tab và Enter trên các phần tử tương tác native.
7. Xác nhận nút chỉ dành cho JS không xuất hiện nếu từ HTML có `hidden`.

**Kết luận hợp lý:** môi trường đang không thực thi scripting theo bài thử, và giao diện có/không có fallback HTML phù hợp.

**Không kết luận:** mọi trường hợp nút không hoạt động ở người dùng thực đều xuất phát từ việc họ tắt JavaScript.

### 13.2. Thử B — Giữ scripting bật nhưng chặn riêng file script

Với trang:

~~~html
<h1>Trang bài học</h1>
<p>Nội dung sẵn có trong HTML.</p>
<script src="/assets/ung-dung.js" defer></script>
<noscript><p>Scripting bị tắt.</p></noscript>
~~~

1. Bật lại JavaScript và tải lại để chắc chắn scripting enabled.
2. Mở DevTools **Network**, chọn cơ chế chặn request phù hợp hoặc thử một URL script cố ý không tồn tại trong **môi trường kiểm thử**.
3. Tải lại **HTML vẫn truy cập được** nhưng request script bị chặn/404.
4. Xem status của request và các thông báo Console.
5. Kiểm tra `noscript` có xuất hiện không.
6. Kiểm tra heading/đoạn văn vẫn đọc được.

**Dự kiến:** `noscript` **không tự hiện** chỉ vì file bị lỗi. Bài kiểm tra này minh họa rõ nhất khác biệt với Thử A.

**Cảnh báo với chế độ offline:** nếu bạn bật **Offline** rồi tải lại một trang chưa có trong cache, **chính HTML cũng có thể không tải được**. Khi đó không thể đánh giá fallback HTML của tài liệu. Muốn kiểm tra **riêng lỗi script**, bảo đảm HTML được phục vụ/cached hoặc chặn riêng URL của script.

### 13.3. Thử C — CSP chặn inline script nhưng scripting vẫn bật

Trên **bản sao tệp thử**, thêm trong `<head>` trước các script:

~~~html
<meta
  http-equiv="Content-Security-Policy"
  content="script-src 'none'">
~~~

Khi trình duyệt áp dụng policy này cho tài liệu:

- Inline script và nguồn script không được phép theo `script-src` sẽ bị chặn.
- HTML parser **không vì vậy tự coi scripting là disabled** cho mục đích `noscript` trong trường hợp thông thường.
- Nút phụ thuộc JS vẫn ở trạng thái HTML ban đầu nếu mã không chạy.
- Console có thể báo **Refused to execute ... because it violates Content Security Policy**.

Mục đích là **kiểm thử nguyên nhân**, không phải khuyến nghị bỏ CSP. CSP qua HTTP header có quyền năng và đặc điểm áp dụng khác với meta trong một số tình huống; cần hiểu chính sách thực tế khi triển khai.

### 13.4. Thử D — Tệp tải thành công nhưng ném exception

Một tệp JavaScript thử:

~~~js
console.log("Tôi đã bắt đầu chạy");
throw new Error("Lỗi thử nghiệm có chủ đích");
console.log("Không tới được đây");
~~~

Khi script được phép chạy:

- Console có thể in “Tôi đã bắt đầu chạy”.
- Tiếp theo có exception.
- Lệnh phía sau `throw` trong cùng luồng không chạy.
- `noscript` không tự hiển thị.
- HTML nền tảng vẫn tồn tại nếu không bị mã này xóa/sửa.

Đây là lỗi **thực thi** chứ không phải tình huống scripting-disabled.

### 13.5. Thử E — Tệp tải thành công nhưng cú pháp sai

Nội dung thử:

~~~js
const baiHoc = { ten: "HTML" ;
console.log(baiHoc);
~~~

Tệp có `SyntaxError`. Không nên nhầm với lỗi tài nguyên 404: request có thể là 200 nhưng mã **không parse thành JavaScript hợp lệ**.

### 13.6. Thử F — Module graph thiếu một tệp

Trang:

~~~html
<script type="module" src="/js/main.js"></script>
~~~

Nội dung `main.js`:

~~~js
import { taoGiaoDien } from "./module-khong-ton-tai.js";
taoGiaoDien();
~~~

Hãy kiểm tra:

- Network request cho `main.js`.
- Request của module import.
- Console báo lỗi load, MIME/CORS hay resolve.
- Trang HTML nền tảng và thẻ `noscript`.

**Dự kiến:** module graph có thể không hoàn tất; scripting vẫn enabled và `noscript` không tự xuất hiện.

### 13.7. Thử G — CSS thất bại, JavaScript vẫn có thể chạy

Nếu stylesheet bên ngoài không tải, nội dung có thể mất viền, font, bố cục hoặc hình ảnh nền, nhưng **đây không phải dấu hiệu JavaScript bị tắt**.

Với HTML có ngữ nghĩa:

~~~html
<link rel="stylesheet" href="/assets/style.css">
<main>
  <h1>Học HTML</h1>
  <p>Thông tin quan trọng vẫn có trong HTML.</p>
</main>
~~~

Nội dung đọc được dù CSS không tải. Đừng đưa thông báo “JavaScript bị tắt” chỉ vì giao diện thiếu CSS.

### 13.8. Sử dụng DevTools đúng lớp nguyên nhân

| Công cụ/vị trí | Kiểm tra điều gì? | Không nên suy ra điều gì? |
| --- | --- | --- |
| **Network** | URL, status, response, MIME, transfer, request blocked | 200 không bảo đảm ứng dụng chạy đúng |
| **Console** | Lỗi cú pháp, exception, CSP, MIME, module import | Không có lỗi in ra không bảo đảm mọi tính năng đúng |
| **Elements/DOM** | HTML nền tảng còn không; nút có `hidden` không; nội dung có bị JS xóa không | DOM hiện tại không tự chỉ nguyên nhân tải lỗi |
| **Sources/Debugger** | Script có được tải, parse, chạy tới breakpoint nào | Script có trong Sources không chắc đã khởi tạo thành công |
| **Application/Storage** | Cache, service worker và tài nguyên đang được lưu | Có cache không bảo đảm mọi lần tải đều thành công |
| **Accessibility** | Heading, link, tên điều khiển, focus và thông báo | Không thay thế kiểm tra mạng/Console |

### 13.9. Khi service worker hoặc cache tham gia

Một trang có thể tiếp tục hoạt động offline nếu HTML/tài nguyên thích hợp đã được cache; ngược lại, cache cũ có thể tạo sai phiên bản file và dẫn tới lỗi module. Không kết luận “offline tức là không có script” hoặc “cache hit tức là script đúng”.

Nếu dự án có service worker, kiểm thử thêm:

- Lần truy cập đầu chưa cache.
- Truy cập lại với cache hợp lệ.
- Sau khi triển khai phiên bản JS mới.
- Khi server trả HTML và JS thuộc hai phiên bản không tương thích.
- Khi service worker lỗi/cũ hoặc không có.

Đây là yếu tố triển khai bổ sung, không làm thay đổi nguyên tắc: **HTML cốt lõi nên tự hữu dụng khi lớp tăng cường gặp lỗi**.

## 14. Ma trận kiểm thử: 30 trường hợp cần phân biệt

| Mã | Điều kiện | Hành vi `noscript` và JavaScript dự kiến | Kiểm tra giao diện nền tảng |
| --- | --- | --- | --- |
| SS-01 | Scripting disabled trước khi parser đọc HTML | `noscript` trong body được xử lý theo nhánh không scripting | Heading/link/form vẫn có |
| SS-02 | Scripting enabled, mọi tệp hợp lệ | `noscript` không hiện; JS có thể khởi tạo | Nội dung nền tảng vẫn có từ đầu |
| SS-03 | External JS URL trả 404 | `noscript` không tự hiện; script không tải | Nội dung/link không biến mất |
| SS-04 | Server trả 500 khi tải JS | Scripting vẫn enabled | UI không mắc kẹt “Đang tải” |
| SS-05 | Network chặn riêng JS | Script không chạy; `noscript` không tự hiện | HTML vẫn điều hướng |
| SS-06 | Mất mạng làm cả HTML không tải | Không có tài liệu mới để đánh giá `noscript` | Cần phân biệt tài liệu lỗi với script lỗi |
| SS-07 | CSP chặn inline script | Scripting enabled; inline code bị từ chối | Nút phụ trợ còn `hidden` |
| SS-08 | CSP chặn external script | Code bị từ chối dù URL đúng | Link native vẫn dùng được |
| SS-09 | SRI hash không khớp | Tài nguyên có thể bị từ chối | Không xóa nội dung chính |
| SS-10 | Module nhận MIME không phù hợp | Graph module không thực thi đúng | Baseline không phụ thuộc module |
| SS-11 | Module import thiếu tệp | Entrypoint không bảo đảm khởi tạo thành công | Content đã server-render |
| SS-12 | Script parse báo `SyntaxError` | `noscript` không hiện vì lỗi cú pháp | Nội dung HTML độc lập |
| SS-13 | Script ném exception ngay đầu | Code dừng ở đoạn lỗi; `noscript` không hiện | Link/form vẫn còn |
| SS-14 | Script ném exception sau khi sửa DOM | Có thể gặp UI nửa khởi tạo | Tránh xóa baseline quá sớm |
| SS-15 | Event handler ném exception khi nhấn | Script đã tải; thao tác mới lỗi | Lỗi hiển thị, giữ khả năng đọc |
| SS-16 | Promise reject, có `catch` | Thông báo lỗi của tính năng | Không xóa nội dung nền |
| SS-17 | Promise reject, không xử lý | Có thể báo unhandled rejection | Không suy ra scripting disabled |
| SS-18 | `async` scripts phụ thuộc nhau | Có thể chạy sai thứ tự | Dùng cơ chế tải đúng phụ thuộc |
| SS-19 | Classic external script có `defer` | Thực thi sau parsing theo quy tắc | DOM cốt lõi có sẵn |
| SS-20 | Module script bình thường | Có cơ chế defer và module graph | Vẫn kiểm tra import/MIME |
| SS-21 | `nomodule` trên trình duyệt hiện đại hỗ trợ module | Không phải fallback cho JS disabled | Nội dung HTML vẫn cần có |
| SS-22 | `DOMContentLoaded` xảy ra | Không chứng minh API/async đã hoàn thành | Quan sát trạng thái chức năng |
| SS-23 | `window.load` xảy ra | Không chứng minh không có exception | Kiểm tra thực thi nghiệp vụ |
| SS-24 | Script element phát `load` | Không tự bảo đảm callback khởi tạo thành công | Cần kiểm tra trạng thái ready |
| SS-25 | Script element phát `error` | Phát hiện được một lớp lỗi resource | Bootstrap cũng có thể thất bại |
| SS-26 | `navigator.onLine === true` | Không bảo đảm `app.js` hay API đến được | Test URL cụ thể |
| SS-27 | Button chỉ có JS nhưng được `hidden` mặc định | Không có JS thì không hiện | Có link/thao tác thay thế |
| SS-28 | Nút JS hiển thị ngay, script tải lỗi | Nút không phản hồi | Phát hiện lỗi thiết kế |
| SS-29 | CSS không tải | Không đồng nghĩa JS disabled | Thứ tự DOM, link, form còn dùng |
| SS-30 | Trình đọc màn hình + script lỗi | `noscript` không phải giải pháp duy nhất | Ngữ nghĩa, tên link, thông báo rõ |

### 14.1. Tách các biến khi kiểm thử

Đừng gộp tất cả vào một lần bật chế độ Offline rồi tuyên bố cả 404, CSP, exception và disabled scripting cùng được kiểm tra.

Một bài thử tốt chỉ thay **một điều kiện chính**, ví dụ:

- Tắt scripting nhưng giữ HTML sẵn có.
- Giữ scripting bật, chặn một URL.
- Giữ network hoạt động, đưa một cú pháp JS lỗi vào bản thử.
- Giữ mã hợp lệ, chặn bằng CSP.

Như vậy bạn mới quy được nguyên nhân thay đổi giao diện cho một loại thất bại cụ thể.

### 14.2. Xác minh kết quả **trong DOM và qua bàn phím**

Không dừng ở ảnh chụp trang. Hãy kiểm tra:

1. Heading có tồn tại trong DOM hay chỉ xuất hiện sau script?
2. Link có `href` hợp lệ và đích thực?
3. Nút phụ thuộc script có còn focusable khi script không chạy không?
4. Biểu mẫu có submit native được nếu backend hỗ trợ không?
5. `<details>` có mở/đóng bằng bàn phím khi script không có không?
6. Nội dung hướng dẫn có bị CSS ẩn chờ một class `js-ready` không?
7. Thông báo lỗi có nói đúng điều người dùng có thể làm tiếp theo không?
8. Có thay đổi focus bất ngờ khi một lỗi xảy ra không?

### 14.3. Phân biệt thông tin có thể biết và không thể biết

| Tín hiệu | Kết luận tương đối chắc | Điều không được suy rộng |
| --- | --- | --- |
| Parser hiển thị nội dung `noscript` khi tắt script trong bài thử phù hợp | Bài thử đang theo nhánh không scripting | Không chứng minh mọi lỗi JS ngoài đời là do disabled |
| Network 404 cho `app.js` | Tệp yêu cầu không được cung cấp thành công | Không chứng minh trình duyệt tắt JavaScript |
| CSP violation trong Console | Có nội dung bị policy từ chối | Không chứng minh mọi code JS đều bị từ chối |
| Có `SyntaxError` trong Console | Một đoạn mã parse lỗi | Không chứng minh HTML parser không có scripting |
| Một nút mới được thêm bằng JS | Có đoạn JS đã chạy đủ để tạo nút | Không chứng minh mọi chức năng khác đã sẵn sàng |
| `DOMContentLoaded` đã phát | Một mốc vòng đời document đã đạt | Không chứng minh các request và callback thành công |

## 15. Những sai lầm thường gặp

### Sai lầm A — “Script 404 thì `noscript` tự hiện”

Không. Nếu scripting vẫn enabled, 404 không làm HTML parser chuyển sang nhánh scripting-disabled. Sửa bằng HTML nền tảng và chiến lược thông báo lỗi của từng tính năng khi có JS bootstrap phù hợp.

### Sai lầm B — “Có `noscript` là đủ để chống trang trắng”

Không. Script có thể tải rồi exception, import lỗi hoặc bị CSP chặn trong môi trường vẫn bật scripting. Cần nội dung cốt lõi **bên ngoài `noscript`**.

### Sai lầm C — “Cứ thấy màn hình trắng là người dùng đã tắt JavaScript”

Màn hình trắng còn có thể do HTML rỗng, CSS ẩn nội dung, render phía client lỗi, dữ liệu API thiếu hoặc lỗi ứng dụng. Chẩn đoán với Network, Console, DOM và các trạng thái giả lập riêng.

### Sai lầm D — “Tệp trả 200 nghĩa là script chạy tốt”

200 có thể chứa HTML thay JS, script có lỗi cú pháp hoặc module import thất bại. Kiểm tra MIME, nội dung phản hồi, Console và hành vi khởi tạo.

### Sai lầm E — “Sự kiện `load` của script chứng minh ứng dụng hoàn thành”

`load` là tín hiệu của quá trình resource, không phải kiểm định chức năng nghiệp vụ. Thêm trạng thái ready có ý nghĩa cho từng tính năng và kiểm thử thao tác thật.

### Sai lầm F — “Sự kiện `error` của script bắt mọi exception JS”

Không. Lỗi tải và lỗi thực thi thuộc các lớp khác nhau. Dùng `try/catch`/`catch` theo tình huống, quan sát Console và các sự kiện toàn cục khi hữu ích.

### Sai lầm G — “`navigator.onLine` true là mọi tài nguyên tải được”

Không. Một origin, file hoặc API có thể lỗi trong khi trình duyệt vẫn cho biết online. Kiểm tra request liên quan và hiển thị fallback cụ thể.

### Sai lầm H — “`defer` sửa mọi vấn đề”

`defer` giúp thời điểm chạy classic external script, không sửa 404, CSP, SRI, module import hay exception. Không đặt `defer` vào inline script rồi suy tác dụng như classic external.

### Sai lầm I — “`nomodule` là bản dự phòng cho tắt JavaScript”

`nomodule` liên quan đến hỗ trợ module, không phải môi trường scripting-disabled. Nếu scripting bị tắt, không có bản JS nào thay thế nội dung HTML cốt lõi.

### Sai lầm J — “Nút JavaScript cứ hiện trước, lỗi thì để người dùng tự hiểu”

Nút có thể nhận Tab nhưng không thao tác được. Dùng `hidden` cho **nút tăng cường**, chỉ mở sau khi gắn listener thành công; giữ thao tác native khi có thể.

### Sai lầm K — “Ẩn toàn bộ trang bằng CSS, đợi script mở”

Nếu script thất bại, người dùng mất cả nội dung HTML sẵn có. Đừng ẩn nội dung quan trọng chỉ để có hiệu ứng xuất hiện.

### Sai lầm L — “Form nào cũng phải submit bằng `fetch()`”

Biểu mẫu HTML có cơ chế submit native. Nếu server hỗ trợ, đây là một fallback hữu ích. Chỉ `preventDefault()` khi có lý do và xử lý lỗi/khôi phục đầy đủ.

### Sai lầm M — “Bật `aria-disabled` thì trình duyệt chặn mọi kích hoạt”

`aria-disabled` thông báo trạng thái, không tự chặn click hoặc Enter/Space. Chỉ dùng khi hiểu mô hình tương tác; nếu cần nút không tương tác, cân nhắc native `disabled` hoặc `hidden` theo ngữ cảnh.

### Sai lầm N — “Bật Offline rồi trang không tải nên HTML fallback sai”

Nếu **HTML document** cũng không lấy được, bạn chưa thử được trường hợp chỉ script bị lỗi. Chặn riêng script hoặc chuẩn bị bản HTML đã có/cached trước.

### Sai lầm O — “JS chạy lỗi thì `noscript` được parser tính lại”

Không. Một exception sau khi parser đã xử lý `noscript` không tự làm tài liệu được phân tích lại với scripting flag disabled.

### Sai lầm P — “Báo lỗi cho người dùng bằng câu ‘Bạn đã tắt JavaScript’ trong mọi trường hợp”

Đây có thể là suy đoán sai và gây bối rối. Nên nói **chức năng cụ thể chưa khả dụng** và đề xuất đường thay thế, trừ khi thật sự biết môi trường đang trong nhánh scripting-disabled.

## 16. Bài tập thực hành

### Bài A — Chọn đúng nguyên nhân

Một trang chứa:

~~~html
<main>
  <h1>Bài học HTML</h1>
  <p>Nội dung ban đầu đã có trong HTML.</p>
</main>
<script src="/assets/lesson.js" defer></script>
<noscript>
  <p>Scripting không khả dụng.</p>
</noscript>
~~~

Hãy phân loại từng tình huống vào **scripting-disabled**, **resource blocked/unavailable**, **execution error** hoặc **asynchronous application failure**:

1. Người dùng đã tắt JavaScript và tải lại trang.
2. Request `lesson.js` trả 404.
3. `lesson.js` tải 200 nhưng có `SyntaxError`.
4. Code chạy đến `throw new Error("Demo")`.
5. `fetch("/api/lessons")` reject sau khi script khởi tạo.
6. CSP `script-src` chặn chính file script.
7. Toàn bộ trang HTML không tải được vì DNS lỗi.

Với các tình huống từ 1 đến 6, cho biết `noscript` có **tự** hiện trong môi trường scripting vẫn enabled hay không.

### Bài B — Sửa thông báo `noscript` sai mục đích

Trang:

~~~html
<script src="/js/app.js" defer></script>
<main id="app"></main>
<noscript>
  <p>Không thể tải app.js, hãy thử lại sau.</p>
</noscript>
~~~

Hãy:

1. Chỉ ra **hai vấn đề** về nội dung và fallback.
2. Thay thông báo bằng mô tả **đúng phạm vi** của `noscript`.
3. Viết lại `main` có heading, đoạn văn và ít nhất một liên kết thật.
4. Giải thích kết quả nếu scripting bật nhưng `app.js` tải lỗi.

### Bài C — Thiết kế nút tăng cường đúng thời điểm

Cho HTML:

~~~html
<ul id="bai-hoc">
  <li><a href="/bai-hoc/1">Bài học 1</a></li>
  <li><a href="/bai-hoc/2">Bài học 2</a></li>
</ul>
<button id="dem-bai" type="button">Đếm bài học</button>
<p id="ket-qua" role="status"></p>
<script src="/js/dem-bai.js" defer></script>
~~~

Yêu cầu:

1. Sửa nút để không trở thành một điều khiển không phản hồi khi script 404.
2. Viết code `dem-bai.js` gắn listener và sau đó mới hiện nút.
3. Nếu script gặp lỗi **trước khi** hiện nút thì người dùng thấy gì?
4. Đảm bảo danh sách và các liên kết vẫn dùng được không cần JS.

### Bài D — `load` không bằng “ứng dụng chạy đúng”

Cho đoạn bootstrap:

~~~js
const script = document.createElement("script");
script.src = "/js/app.js";

script.addEventListener("load", () => {
  console.log("Đã tải");
});

script.addEventListener("error", () => {
  console.log("Lỗi tải");
});

document.head.append(script);
~~~

Hãy trả lời:

1. `error` trên script element hữu ích với loại lỗi nào?
2. `load` có bảo đảm `app.js` không ném exception không?
3. Nếu chính bootstrap không chạy vì scripting disabled, listener nào ở trên có hoạt động không?
4. Khi nào dùng `try/catch`, `.catch()` hoặc xử lý lỗi trong event handler?
5. Vì sao HTML nền tảng vẫn cần có dù đã gắn hai listener?

### Bài E — Phân biệt `async`, `defer` và module

Cho:

~~~html
<script src="/js/core.js" async></script>
<script src="/js/ui.js" async></script>
~~~

Giả sử `ui.js` sử dụng một hàm phải được định nghĩa bởi `core.js`.

1. Có bảo đảm `core.js` luôn chạy trước không?
2. Trong một ứng dụng classic, khi thứ tự phụ thuộc phải được bảo toàn, hãy đề xuất cách đặt script phù hợp.
3. `defer` có sửa được `core.js` 404 không?
4. Module script có thêm nhóm lỗi nào liên quan tới import graph?
5. `nomodule` có giúp khi scripting hoàn toàn bị tắt không?

### Bài F — Một form vẫn hoạt động khi script lỗi

Trang hiện tại:

~~~html
<input id="q" type="search">
<button id="tim" type="button">Tìm</button>
<script src="/js/tim-ajax.js" defer></script>
~~~

Hãy sửa thành form HTML có:

- `<label>` liên kết với input.
- `action="/tim-kiem"`, `method="get"`.
- Input có `name="q"`.
- Nút `type="submit"`.
- Chức năng gửi native không cần script.

Giải thích **điều kiện cần ở phía máy chủ** và vì sao không nên gọi `preventDefault()` ngay khi chưa có cách xử lý request và lỗi đáng tin cậy.

### Bài G — Mô phỏng và ghi nhận ba chế độ lỗi

Trên một bản sao trang kiểm thử, chuẩn bị:

1. Scripting disabled trước khi tải lại HTML.
2. Scripting enabled nhưng script external nhận 404.
3. Scripting enabled và script có `throw new Error("Demo")`.

Ghi vào bảng riêng:

- Cách tạo điều kiện.
- Request JS có được thử hay không.
- Console có tín hiệu gì.
- `noscript` có xuất hiện không.
- Các liên kết HTML có còn dùng được không.

Không gộp ba điều kiện vào một lượt thử.

### Bài H — CSP không phải tắt JavaScript

Cho bản HTML:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta
      http-equiv="Content-Security-Policy"
      content="script-src 'none'">
    <title>Bài học</title>
  </head>
  <body>
    <h1>Bài học HTML</h1>
    <button id="goi-y" type="button" hidden>Gợi ý nâng cao</button>
    <noscript><p>Scripting bị tắt.</p></noscript>
    <script>
      document.getElementById("goi-y").hidden = false;
    </script>
  </body>
</html>
~~~

Hãy:

1. Dự đoán code inline có được thực thi không khi policy được áp dụng.
2. `noscript` có hiện chỉ vì CSP chặn inline script không?
3. Trạng thái nút `hidden` có lợi gì?
4. Giải thích khác biệt giữa **chính sách script cho phép hay không** và **scripting flag** của HTML parser.

### Bài I — Khi ứng dụng chỉ có spinner

Trang:

~~~html
<main>
  <p id="loading">Đang tải bài học...</p>
</main>
<script src="/js/render-all.js" defer></script>
~~~

Bạn được giao bảo đảm người dùng vẫn đọc được bài nhập môn khi script tải lỗi.

Hãy viết bản HTML có:

1. Tiêu đề trang.
2. Một đoạn giới thiệu hữu ích.
3. Hai liên kết tới tài liệu (dùng URL minh họa và nêu rõ cần triển khai thật).
4. Một tính năng phụ có thể bật bằng JS sau khi khởi tạo.
5. Không ẩn nội dung cốt lõi bằng CSS trước khi JS sẵn sàng.

### Bài J — Lỗi khi dùng `aria-hidden` hoặc `disabled`

Cho:

~~~html
<div aria-hidden="true">
  <button id="nut-nang-cao" type="button">
    Mở tính năng nâng cao
  </button>
</div>
~~~

1. Vì sao có nguy cơ focus vào một nút bị ẩn khỏi cây trợ năng?
2. Nếu nút **chỉ có ích khi JS chạy**, nên dùng trạng thái HTML nào mặc định?
3. `disabled` khác `hidden` về ý nghĩa ra sao?
4. Có nên để nút tăng cường nhận Tab trước khi listener được gắn?

### Bài K — Một chương trình có thể lỗi **sau** khi nút đã xuất hiện

Ví dụ:

~~~js
button.addEventListener("click", async () => {
  const response = await fetch("/api/bai-hoc");
  const data = await response.json();
  hienThi(data);
});

button.hidden = false;
~~~

1. Khi network request lỗi sau cú click, `noscript` có hiện không?
2. Sửa handler với `try/catch` và `response.ok`.
3. Đảm bảo thông báo kết quả bằng chữ.
4. Không xóa danh sách bài học có sẵn khi request lỗi.
5. Có nên vô hiệu hóa nút vĩnh viễn sau **mọi** lỗi mạng không? Giải thích.

### Bài L — Một bản kiểm thử thực tế

Hãy viết ít nhất **tám trường hợp kiểm thử** cho trang có:

- HTML nền tảng.
- Một file classic script dùng `defer`.
- Một module script nhập một dependency.
- Một chức năng phụ có nút mặc định `hidden`.
- Một form GET native.
- Một `noscript` mô tả đúng trường hợp không scripting.

Với mỗi case, ghi **điều kiện**, **công cụ kiểm tra**, **kết quả mong đợi** và **khả năng tiếp tục của người dùng**.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý và đáp án sau khi tự thực hành</summary>

**Bài A:** (1) Scripting disabled, `noscript` ở body có thể xuất hiện theo cách parser xử lý nhánh này. (2) Resource 404. (3) Syntax/evaluation failure. (4) Runtime exception. (5) Asynchronous application failure. (6) Resource/policy blocked. (7) Lỗi tải **HTML document**, không chỉ script; khi không có document được parse, không thể đánh giá fallback của tài liệu mới. Với các ca 2–6 scripting vẫn bật, `noscript` **không tự hiện** chỉ vì loại lỗi đó.

**Bài B:** `noscript` không báo 404 và `main` trống khiến trang trắng khi JS lỗi. Một cách sửa:

~~~html
<main>
  <h1>Tài liệu HTML</h1>
  <p>Hãy chọn một bài nhập môn để bắt đầu.</p>
  <a href="/bai-hoc/intro">Mở bài nhập môn</a>
  <button id="tinh-nang" type="button" hidden>
    Lọc tại chỗ
  </button>
</main>
<noscript>
  <p>
    Chức năng lọc tại chỗ không khả dụng khi
    môi trường không chạy scripting.
  </p>
</noscript>
<script src="/js/app.js" defer></script>
~~~

`app.js` tải lỗi thì nút vẫn ẩn, nội dung và liên kết vẫn tồn tại. URL bài học phải được máy chủ cung cấp thật.

**Bài C — Một đáp án:**

~~~html
<ul id="bai-hoc">
  <li><a href="/bai-hoc/1">Bài học 1</a></li>
  <li><a href="/bai-hoc/2">Bài học 2</a></li>
</ul>
<button id="dem-bai" type="button" hidden>Đếm bài học</button>
<p id="ket-qua" role="status"></p>
<script src="/js/dem-bai.js" defer></script>
~~~

~~~js
const nut = document.getElementById("dem-bai");
const ds = document.getElementById("bai-hoc");
const ketQua = document.getElementById("ket-qua");

if (nut && ds && ketQua) {
  nut.addEventListener("click", () => {
    const soBai = ds.querySelectorAll("li").length;
    ketQua.textContent = "Có " + soBai + " bài học.";
  });
  nut.hidden = false;
}
~~~

Nếu script lỗi trước `nut.hidden=false`, nút không hiện; danh sách và liên kết có sẵn vẫn dùng được khi URL được triển khai.

**Bài D:** Script element `error` chủ yếu hữu ích với lỗi resource/tải; `load` không chứng minh mọi mã trong script đánh giá và khởi tạo thành công. Khi scripting disabled, bootstrap không chạy nên không có listener nào hoạt động. `try/catch` dùng cho lỗi đồng bộ hoặc đoạn `await` phù hợp; `.catch()` cho Promise; event handler cần xử lý lỗi phát sinh khi thao tác. HTML nền tảng phòng cả lỗi mà code không thể tự phát hiện.

**Bài E:** Hai script `async` không bảo đảm thứ tự. Với classic script có quan hệ phụ thuộc, có thể dùng:

~~~html
<script src="/js/core.js" defer></script>
<script src="/js/ui.js" defer></script>
~~~

theo đúng thứ tự phụ thuộc trong tài liệu. `defer` không sửa 404. Module scripts còn có resolution/CORS/MIME/import graph và evaluation error. `nomodule` không giúp khi JS bị tắt hoàn toàn.

**Bài F:**

~~~html
<form action="/tim-kiem" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Server cần triển khai `/tim-kiem` nhận tham số `q` và trả trang kết quả phù hợp. Khi JS bị tắt/lỗi nhưng server hoạt động, request GET native vẫn có thể dùng; `preventDefault()` trước khi có phương án thay thế đáng tin sẽ làm mất hành vi đó.

**Bài G:** Tạo ba lần tải riêng. Scripting disabled: không có mã JS chạy, `noscript` xuất hiện theo body fallback; link nền tảng vẫn hoạt động. 404: Network hiển thị request thất bại, `noscript` không tự hiện; link HTML còn. Exception: request có thể thành công, Console báo lỗi khi đánh giá, `noscript` không tự hiện; link HTML còn trừ khi script đã làm hỏng/ẩn chúng.

**Bài H:** Với policy `script-src 'none'` được áp dụng, inline script bị chặn. Nút `#goi-y` vẫn `hidden`; `noscript` không tự xuất hiện chỉ vì CSP. **Scripting enabled** là trạng thái parser của môi trường, còn CSP điều khiển tài nguyên/mã nào được phép thực thi.

**Bài I — Một mẫu nền tảng:**

~~~html
<main>
  <h1>Nhập môn HTML</h1>
  <p>HTML mô tả cấu trúc và ý nghĩa của tài liệu.</p>
  <ul>
    <li><a href="/bai-hoc/html">Học thẻ HTML</a></li>
    <li><a href="/bai-hoc/lien-ket">Học liên kết</a></li>
  </ul>
  <button id="loc-nhanh" type="button" hidden>Lọc nhanh</button>
</main>
<script src="/js/render-all.js" defer></script>
~~~

Code tăng cường chỉ mở `#loc-nhanh` sau khi khởi tạo hành vi. Các đích `/bai-hoc/...` phải có tài nguyên thật khi triển khai.

**Bài J:** `aria-hidden="true"` không tự ngăn focus, nên có thể tạo một nút được Tab tới nhưng không xuất hiện trong cây trợ năng. Với tính năng chỉ có khi JS đã khởi tạo, dùng `hidden` mặc định. `disabled` mô tả một điều khiển không khả dụng; `hidden` mô tả nội dung đang ẩn. Đừng cho nút JS-only tham gia Tab trước khi handler có mặt.

**Bài K — Một đáp án:**

~~~js
button.addEventListener("click", async () => {
  const trangThai = document.getElementById("trang-thai");

  try {
    trangThai.textContent = "Đang cập nhật dữ liệu...";
    const response = await fetch("/api/bai-hoc");
    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    const data = await response.json();
    hienThi(data);
    trangThai.textContent = "Đã cập nhật dữ liệu.";
  } catch (error) {
    trangThai.textContent =
      "Chưa cập nhật được dữ liệu mới. " +
      "Các bài học có sẵn vẫn đọc được.";
    console.error(error);
  }
});
~~~

Nội dung nền tảng không bị xóa trước khi biết kết quả; hàm `hienThi()` cần được viết an toàn, kiểm tra schema và cập nhật DOM theo thiết kế. `noscript` không tự xuất hiện khi request fail. Không mặc định khóa nút vĩnh viễn cho lỗi tạm thời; có thể hỗ trợ thử lại hoặc đường đi khác tùy sản phẩm.

**Bài L:** Có thể chọn SS-01, SS-03, SS-07, SS-10, SS-11, SS-12, SS-17, SS-19, SS-27, SS-29, SS-30 để tạo ma trận. Phải ghi rõ mỗi case có **script được phép** hay không, có **tài liệu HTML** để đọc không và còn **thao tác native** nào để người dùng tiếp tục.

</details>

## 17. Câu hỏi tự kiểm tra

1. “Scripting disabled” có đồng nghĩa một URL script trả 404 không?
2. `<noscript>` dùng trạng thái nào của HTML parser để quyết định cách xử lý?
3. Khi script bị CSP chặn nhưng scripting enabled, `noscript` có tự hiện không?
4. Khi JavaScript có syntax error, bạn nên tìm dấu hiệu ở Network hay Console, hay cả hai?
5. Sự kiện `error` trên script element có bắt mọi exception bên trong script không?
6. Sự kiện `load` của script có bảo đảm một tính năng đã khởi tạo thành công không?
7. Vì sao `DOMContentLoaded` không phải một tín hiệu toàn bộ ứng dụng “ready”?
8. Khi tệp JS tải 200 nhưng response là HTML, loại lỗi nào có thể phát sinh?
9. Với module script, lỗi một import phụ thuộc có thể ảnh hưởng điều gì?
10. `defer` giúp giải quyết vấn đề thời điểm hay vấn đề 404?
11. `async` có bảo đảm thứ tự của hai external scripts không?
12. `nomodule` hỗ trợ trường hợp nào và không hỗ trợ trường hợp nào?
13. Vì sao nội dung HTML không nên bị ẩn đến khi script chạy?
14. Một nút JS-only nên được ẩn bằng cơ chế HTML nào lúc ban đầu?
15. `aria-hidden="true"` có phải cách loại một nút khỏi Tab không?
16. Vì sao không nên mặc định `disabled` lên mọi nút submit native?
17. Form GET có `action` thật sẽ hoạt động trong tình huống nào khi JS lỗi?
18. Nếu không có backend cho URL `action` thì HTML form có thể bảo đảm xử lý thành công không?
19. Vì sao `navigator.onLine` không chứng minh một CDN có thể truy cập?
20. Khi người dùng offline mà HTML chưa cache, bạn có đang thử được fallback của một script riêng lẻ không?
21. Nếu JS tải rồi ném exception, code trước exception có thể đã thay đổi DOM không?
22. Có thể tin `noscript` sẽ hiện khi một promise rejection xảy ra không?
23. Một lỗi JS trong callback click có làm trình duyệt tắt scripting không?
24. Người dùng cần thông báo gì khi bộ lọc nâng cao lỗi nhưng các bài học vẫn đọc được?
25. Nếu trang có script tải chậm, nội dung chính có nhất thiết phải chờ script không?
26. Vì sao nên kiểm thử cả khi CSS không tải?
27. Có nên kiểm tra khả năng dùng bàn phím khi script bị chặn không?
28. Khi ứng dụng thay thế toàn bộ `main` bằng JS, vấn đề gì có thể xảy ra nếu script lỗi giữa chừng?
29. Có những nguyên nhân nào khiến một external module không chạy dù entrypoint trả 200?
30. Điều gì khác giữa **khả năng phát hiện một lỗi JS** và **khả năng duy trì trang hữu dụng khi lỗi đó không được phát hiện**?

## 18. Checklist trước khi bàn giao tính năng

### 18.1. HTML nền tảng

- Có `<!doctype html>`, `<html lang="vi">` và khai báo UTF-8 phù hợp không?
- Tiêu đề chính, đoạn giải thích và các mục học quan trọng có trong HTML gốc không?
- Liên kết điều hướng có `href` và đích hoạt động, không chỉ `href="#"` không?
- Biểu mẫu cơ bản có nhãn, `name`, `method` và `action` được server hỗ trợ không?
- Các tương tác mở/đóng đơn giản có thể dùng `details/summary` không?
- Có tránh trang trắng/chờ spinner vô hạn khi script không chạy không?

### 18.2. Script và trạng thái sẵn sàng

- Có phân biệt **scripting disabled** với **script 404/CSP/MIME/SRI** không?
- Có phân biệt lỗi tải với syntax error, runtime exception và Promise rejection không?
- Có hiểu `noscript` không hiện chỉ vì một file JS lỗi không?
- Các nút JS-only có mặc định `hidden` và chỉ hiện sau khi listener đã được gắn không?
- Nội dung bắt buộc có được giữ hiển thị nếu một tính năng tăng cường thất bại không?
- Có xử lý lỗi API một cách có chủ đích mà không xóa nội dung đang dùng được không?
- Có kiểm tra thời điểm thực thi của `async`, `defer` và module đúng với quan hệ phụ thuộc không?
- Có tránh dùng sự kiện `load` làm bằng chứng tất cả nghiệp vụ thành công không?
- Có tránh tuyên bố người dùng tắt JS chỉ từ `navigator.onLine` hoặc một request fail không?

### 18.3. Khả năng tiếp cận và kiểm thử

- Khi JS tắt, còn link, heading, biểu mẫu native và thứ tự Tab hợp lý không?
- Khi JS bật nhưng script 404, người dùng vẫn đọc nội dung chính không?
- Khi JS chạy một phần rồi exception, giao diện có bị nửa ẩn/nửa hiện khó hiểu không?
- Có kiểm tra lỗi CSP, module import, response MIME, SRI bằng DevTools không?
- Có kiểm tra riêng khi CSS lỗi, chứ không gộp thành “lỗi JavaScript” không?
- Thông báo lỗi có nói **tính năng nào bị ảnh hưởng** và **người dùng làm gì tiếp được** không?
- Có tránh đặt nút focusable trong vùng `aria-hidden="true"` không?
- Có thử Tab/Shift+Tab, Enter/Space và công nghệ hỗ trợ trên trạng thái lỗi không?
- Có dùng một ma trận giả lập độc lập thay vì kết luận nguyên nhân từ hình ảnh trang trắng không?

**Kết luận:** **Scripting bị tắt hoàn toàn** là một điều kiện môi trường/phân tích HTML, còn **script tải lỗi hoặc chạy lỗi** là thất bại của một tài nguyên hay một đoạn mã khi scripting vẫn có thể được bật. `<noscript>` có vai trò giới hạn; nó không phải cơ chế xử lý lỗi tổng quát. Cách bền vững nhất là đặt nội dung và hành vi HTML cơ bản đúng ngay từ đầu, sau đó để JavaScript tăng cường từng tính năng và thất bại **mà không phá lớp nền tảng**.

### Tài liệu tham khảo

- [HTML Living Standard — The noscript element](https://html.spec.whatwg.org/multipage/scripting.html#the-noscript-element)
- [HTML Living Standard — The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element)
- [HTML Living Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html)
- [MDN — HTML noscript element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/noscript)
- [MDN — HTML script element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script)
- [MDN — Script loading strategies](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting/What_is_JavaScript#script_loading_strategies)
- [MDN — Document: DOMContentLoaded event](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event)
- [MDN — HTMLElement: load event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/load_event)
- [MDN — Window: error event](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event)
- [MDN — Window: unhandledrejection event](https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event)
- [MDN — Navigator.onLine](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/onLine)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity)
- [MDN — HTML hidden global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/hidden)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Page structure](https://www.w3.org/WAI/tutorials/page-structure/)
