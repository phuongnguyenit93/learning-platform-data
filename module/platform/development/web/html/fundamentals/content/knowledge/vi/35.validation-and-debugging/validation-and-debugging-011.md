# Ghi lại lỗi tải tài nguyên và xác minh nội dung dự phòng

Một trang HTML có thể tải được phần văn bản chính nhưng thiếu ảnh, stylesheet, font, script, video hoặc dữ liệu từ API. Có khi DevTools báo lỗi nhưng người dùng vẫn hoàn thành nhiệm vụ; có khi Network trả `200 OK` mà trang vẫn không dùng được. Vì vậy, **gỡ lỗi tải tài nguyên** phải làm hai việc độc lập:

1. **Ghi nhận sự kiện và bằng chứng kỹ thuật**: tài nguyên nào, request nào, lỗi ở công đoạn nào, điều kiện tái hiện ra sao.
2. **Xác minh hậu quả đối với người dùng**: khi tài nguyên không có, nội dung cần hiểu và hành động cần thực hiện có còn khả dụng, có thông báo đúng và có đường dự phòng không?

Ví dụ, trang học HTML gồm:

~~~html
<h1>Buổi học HTML cơ bản</h1>
<p>Buổi học bắt đầu lúc 09:00 ngày 15/03/2027.</p>
<img src="/assets/classroom.png"
     alt="Sơ đồ một giáo viên và ba nhóm học viên"
     width="640"
     height="360">
<p><a href="/lessons/html">Mở nội dung buổi học</a></p>
~~~

Nếu ảnh trả `404`, đó là **một lỗi tải tài nguyên**. Nhưng heading, lịch học và liên kết vẫn có sẵn trong HTML. Người kiểm thử phải ghi nhận cả lỗi ảnh **và** bằng chứng rằng người học vẫn có thể đọc thông tin, mở liên kết bằng bàn phím. Nếu hình chứa thông tin chưa có trong chữ, còn phải kiểm tra văn bản thay thế đã truyền đủ ý nghĩa hay chưa.

Ngược lại, nếu nội dung buổi học **chỉ** được JavaScript tạo sau khi gọi API, khi API lỗi người học có thể thấy một trang trống. Dù mã có `catch` và ghi `console.error`, trang vẫn **không có dự phòng chức năng**.

Bài thuộc chương **Kiểm tra và gỡ lỗi** của module **WEB_HTML**: viết HTML có ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên, bảo đảm trang vẫn dùng được khi mạng chậm hoặc thất bại.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **thất bại ở mạng**, **HTTP error**, **lỗi chính sách**, **lỗi giải mã**, **lỗi chạy JavaScript** và **lỗi chức năng**.
2. Ghi lỗi tải có cấu trúc, đủ tái hiện nhưng không lộ URL có token, cookie hoặc dữ liệu cá nhân.
3. Dùng DevTools **Network, Console, Elements, Accessibility** để điều tra chuỗi request, redirect, cache và ảnh hưởng trên DOM.
4. Quan sát `error`/`load` của tài nguyên một cách đúng phạm vi; phân biệt sự kiện `error` trên phần tử với `window.error` và lỗi `fetch()`.
5. Kiểm tra fallback cho ảnh, CSS, font, script, `fetch()`, âm thanh/video, phụ đề và iframe, kể cả khi nội dung chỉ tải sau tương tác.
6. Viết HTML có heading, link, form, mô tả và thông báo trạng thái đủ nghĩa khi tính năng nâng cao thất bại.
7. Xây dựng ma trận kiểm thử 404/500/CORS/CSP/offline/slow-network, thực hiện kiểm tra keyboard, screen reader và không JavaScript.
8. Hoàn thiện một báo cáo lỗi có bằng chứng và tiêu chí **đã sửa** rõ ràng.

## 1. Phân biệt “lỗi tải” với “người dùng không làm được việc”

Không phải mọi dòng màu đỏ trong Console đều là một lỗi chặn tác vụ; cũng không phải mọi tài nguyên trả `200` đều tạo ra trải nghiệm đúng.

| Tình huống | Kết quả kỹ thuật | Điều cần xác minh về chức năng |
| --- | --- | --- |
| Logo trang trả `404` | Ảnh bị thiếu. | Tên trang có văn bản/alt phù hợp, không còn khoảng trắng làm cản nội dung. |
| CSS chính không tải | Không áp dụng được stylesheet đó. | Heading, liên kết, form, nội dung vẫn theo thứ tự có nghĩa. |
| Font web bị chặn | Font tùy biến không tải được. | Chữ tiếng Việt vẫn đọc được bằng font fallback, không mất icon mang nghĩa. |
| Script tăng cường bị chặn | Không có bộ lọc tức thời/animation. | Form native và liên kết học vẫn hoạt động. |
| API bài học trả `500` | Server phản hồi lỗi. | Có thông báo đúng, nội dung nền tảng hoặc liên kết thử lại/hỗ trợ. |
| API chậm | Trạng thái `pending` kéo dài. | Trang không báo thành công giả, vẫn có đường đọc nội dung cơ bản. |
| Video không phát | Lỗi mạng/định dạng/codec hoặc policy. | Có bản chép lời, phụ đề hoặc hướng dẫn HTML tương đương. |
| Hình tải xong nhưng nội dung HTML thiếu nhãn | HTTP thành công nhưng cấu trúc không tiếp cận được. | Kiểm tra ngữ nghĩa và keyboard, không chỉ Network. |

**Kết luận:** Ghi lỗi giúp tìm nguyên nhân, còn **kiểm chứng nội dung dự phòng** giúp xác nhận tác vụ của người dùng không bị mất. Hai bước phải xuất hiện trong cùng một quy trình QA.

## 2. Mô hình đường đi của tài nguyên

Khi một trang dùng hình ảnh, CSS hoặc script, đường đi có thể gồm nhiều giai đoạn:

~~~text
HTML source / DOM
       |
       v
Browser phát hiện tài nguyên cần dùng
       |
       v
Kiểm tra chính sách trước tải (CSP, mixed content...)
       |
       v
Cache / Service Worker / Network
       |
       +--> DNS, TCP/TLS, HTTP request, redirects
       |
       v
HTTP response / kiểm tra CORS, CORP...
       |
       v
Kiểm tra MIME, giải mã ảnh/font/media, phân tích CSS/JS
       |
       v
Ứng dụng/render/DOM sử dụng tài nguyên
       |
       v
Người dùng hiểu nội dung và thực hiện được nhiệm vụ?
~~~

Đây là **sơ đồ chẩn đoán khái quát**, không phải quy trình tuyến tính bất biến: browser có thể tải song song, lấy từ cache, sử dụng Service Worker, chặn một request trước khi gửi, hoặc trì hoãn một ảnh `loading="lazy"`.

### Phân loại lỗi theo tầng

| Tầng | Dấu hiệu thường gặp | Ví dụ |
| --- | --- | --- |
| Đường dẫn/tài liệu | URL bị viết sai, không có request như mong đợi. | `src="/assets/a.pgn"` thay vì `.png`. |
| Kết nối | DNS, TLS, offline, timeout mạng hoặc kết nối bị ngắt. | `net::ERR_NAME_NOT_RESOLVED`; tên lỗi khác tùy browser. |
| HTTP | Server trả status lỗi `404`, `403`, `500`. | CDN không có tệp. |
| Chính sách bảo mật | CSP, CORS, CORP/COEP, mixed content, SRI. | Module từ origin khác không được CORS cho phép. |
| Kiểu dữ liệu | MIME sai, dữ liệu ảnh/video hỏng hoặc codec không hỗ trợ. | URL `.js` thực ra trả HTML lỗi. |
| Thực thi | Tệp script tải được nhưng code ném exception. | `TypeError` trong handler. |
| Tích hợp | Tệp tải xong nhưng bị dùng sai. | Ảnh đã load nhưng bị CSS `display:none` ngoài ý muốn. |
| Nội dung/trợ năng | Thành phần có mà không đủ thông tin. | Ảnh sơ đồ không có `alt`; CTA chỉ là icon. |

**Không sửa mọi lỗi bằng cách thêm `crossorigin`.** Một tệp `404`, một script bị CSP chặn và một font bị CORS chặn là ba vấn đề khác nhau, cần bằng chứng và hướng xử lý khác nhau.

## 3. Trước khi debug: xác định nhiệm vụ và ngưỡng chấp nhận

Trên một trang bài học, hãy viết ra **nhiệm vụ người dùng**:

- Người học có đọc được tiêu đề/chủ đề bài?
- Người học có hiểu được hướng dẫn chính nếu ảnh/video lỗi?
- Người học có chọn và mở bài khác?
- Người học có gửi được biểu mẫu khi JavaScript không chạy?
- Nếu gửi yêu cầu thất bại, có biết trạng thái thật hay chưa?
- Người dùng chỉ dùng bàn phím hoặc trình đọc màn hình có làm được như người dùng chuột?

### Tài nguyên chính và tài nguyên tăng cường

Phân tài nguyên theo **mức độ phụ thuộc**:

| Loại | Ví dụ | Mục tiêu khi tải lỗi |
| --- | --- | --- |
| **Thiết yếu về ý nghĩa** | Hướng dẫn, thông tin ngày giờ, nhãn form. | Phải tồn tại bằng HTML/văn bản phù hợp, không chỉ trong asset. |
| **Thiết yếu cho tác vụ** | Liên kết mở bài, form gửi đăng ký. | Có hành vi native/server hoặc cơ chế thay thế rõ. |
| **Tăng cường** | Lọc tức thời, animation, đồ họa minh họa. | Có thể mất mà không làm mất mục đích cơ bản. |
| **Phụ trợ nhưng quan trọng về bao trùm** | Captions, transcript, alt, hướng dẫn lỗi. | Không được âm thầm biến mất khi media lỗi. |
| **Trang trí** | Hình nền, font thương hiệu, shadow. | Lỗi nên ít hoặc không ảnh hưởng tới nội dung. |

Không có “một fallback duy nhất đúng cho mọi asset”. Một ảnh trang trí có thể chỉ cần bỏ qua; một sơ đồ nhiều dữ liệu cần **mô tả nội dung tương đương**. Một API thanh toán/đăng ký thất bại cần **trạng thái trung thực**, không được tự giả lập thành công.

## 4. Ghi nhận một lỗi sao cho có thể tái hiện

Bản ghi tốt gồm **sự kiện, môi trường, bằng chứng và tác động**; không chỉ là ảnh chụp một dòng đỏ.

### Mẫu ghi nhận lỗi

~~~text
Mã sự cố: RESOURCE-IMG-01
Trang chức năng: /lessons/html
Tài nguyên: image /assets/diagram.png
Mục tiêu người dùng: hiểu cấu trúc phần head và body
Môi trường: trình duyệt + phiên bản + hệ điều hành
Điều kiện: tải trang mới; Network cache disabled
Thao tác tái hiện: mở trang, vào Network > Img
Kết quả quan sát:
  GET /assets/diagram.png -> HTTP 404
  Phần tử img còn trong Elements
  Dòng alt hiển thị/được truy cập tùy client
  Mô tả HTML bên cạnh vẫn nêu đủ thứ tự head/body
Kết quả mong đợi:
  Ảnh tải được; hoặc khi lỗi người học vẫn hiểu nội dung
Tác động: tài nguyên minh họa lỗi; nội dung chính vẫn dùng được
Bằng chứng: Network + DOM + thử keyboard/screen reader
Mức ưu tiên: đánh giá theo mức mất thông tin/tác vụ
Trạng thái: cần xử lý URL ảnh; fallback đã được xác minh
~~~

**Lưu ý:** giá trị trên là **một ví dụ báo cáo giả định**, không phải kết quả test thật. Nếu người dùng mất thông tin, ghi rõ **fallback FAIL** chứ không đánh dấu PASS chỉ vì có thuộc tính `alt`.

### Những trường nên có trong log kỹ thuật

| Trường | Nội dung nên ghi | Lưu ý an toàn |
| --- | --- | --- |
| `timestamp` | Thời điểm ISO 8601 với timezone. | Không tự suy giờ hệ thống người dùng là giờ server. |
| `page` | Route/loại trang, không cần query có dữ liệu riêng. | Tránh ghi session token trong URL. |
| `resourceType` | image, script, style, font, media, fetch, iframe... | Dùng danh mục nhất quán. |
| `assetId`/`path` | Mã asset hoặc pathname đã lọc dữ liệu riêng. | Không log URL đầy đủ nếu chứa query/token. |
| `method` | GET/POST/OPTIONS nếu biết và cần. | Không log request body nhạy cảm. |
| `status` | HTTP status **nếu thực sự quan sát được**. | Không bịa 404 khi browser chỉ trả lỗi mạng/CORS. |
| `failureKind` | network/http/policy/decode/runtime/unknown. | Ghi “unknown” nếu chưa có chứng cứ. |
| `context` | Browser/OS/viewport/thao tác/online status. | Không tự gom định danh nhạy cảm. |
| `userImpact` | Không thấy ảnh; không gửi form; mất chú thích… | Ưu tiên diễn đạt nhiệm vụ bị ảnh hưởng. |
| `fallbackStatus` | PASS/FAIL/NOT_TESTED và tiêu chí. | “Có phần tử fallback” chưa đồng nghĩa “dùng được”. |
| `evidence` | Request id, ảnh chụp đã che dữ liệu, bước kiểm tra. | Không chia sẻ cookie/auth headers công khai. |

### Một mẫu JSON log đã giảm dữ liệu

~~~json
{
  "timestamp": "2027-03-15T02:30:00Z",
  "page": "/lessons/html",
  "resourceType": "image",
  "assetId": "html-diagram-primary",
  "failureKind": "http",
  "httpStatus": 404,
  "fallbackStatus": "PASS",
  "userImpact": "Ảnh không hiện; mô tả bằng văn bản vẫn đủ nghĩa"
}
~~~

Số liệu, thời điểm và mã asset trong ví dụ là **giả định**. Một bản ghi phía client thường **không đọc được status HTTP của request ảnh từ `img`**; trường `httpStatus: 404` chỉ hợp lệ khi đã có **bằng chứng Network/server** hoặc qua API thật sự truy cập status. Không lấy `img.onerror` rồi tự gán status 404.

## 5. Quy trình DevTools: bắt đầu từ Network, sau đó kiểm tra DOM

Trong Chrome/Edge/Firefox/Safari, tên và vị trí công cụ có thể khác nhau. Quy trình thực hành:

1. Mở trang thử trong browser với môi trường xác định.
2. Mở Developer Tools → **Network** trước khi tái hiện.
3. Bật **Preserve log** nếu thao tác sẽ điều hướng/redirect.
4. Tạm **Disable cache** khi cần loại trừ HTTP cache; lưu ý chế độ này có thể chỉ hoạt động khi DevTools mở.
5. Tải lại trang hoặc thực hiện tương tác tạo request.
6. Lọc theo **Img, CSS, JS, Font, Media, Fetch/XHR** hoặc tìm theo tên tài nguyên.
7. Chọn request lỗi, xem **Request URL, Initiator, Status, Method, Redirects, Timing**.
8. Kiểm tra **Response/Preview** khi browser cho phép; đặc biệt trường hợp URL script trả một trang HTML lỗi.
9. Xem **Console** để biết CSP/CORS/MIME/mixed content và lỗi thực thi liên quan.
10. Mở **Elements**: phần tử `img`, `link`, `script` hoặc vùng fallback có thật trong DOM không?
11. Xem **Accessibility**: tên ảnh, heading, role/status, liên kết dự phòng có được công bố không?
12. Thử **bàn phím, network chậm và không JS/CSS** để xác nhận tác động thực.

### Đọc một request đúng trọng tâm

| Dữ kiện trong Network | Câu hỏi cần trả lời |
| --- | --- |
| URL thực | Tên file/path có đúng, URL cuối sau redirect là gì? |
| Initiator | HTML parser, CSS, script, fetch hay preload tạo request? |
| Status | Có response HTTP hay là lỗi do browser/mạng? |
| Response headers | MIME, CORS/CSP/CORP, cache, content encoding phù hợp không? |
| Response body | Thực là ảnh/JS/JSON hay HTML của trang 404? |
| Timing | Chậm ở chờ server, tải dữ liệu hay bị queue? |
| Size/cache/SW | Đến từ memory/disk cache, Service Worker hay network thật? |
| Redirect | Có chuyển sang origin khác, URL đăng nhập hoặc CDN lỗi không? |

**Đừng coi `200 OK` là đủ.** Ví dụ CDN trả HTML “Page not found” với status 200 cho đường script; module vẫn bị từ chối do MIME, hoặc trình duyệt cố giải mã ảnh từ nội dung sai và phát `error`.

## 6. Phân biệt trạng thái tải trong Console và Network

### HTTP error

Nếu `GET /images/topic.png` trả `404`, đó là một **HTTP response có mã lỗi**. Với `fetch()`, promise thường **resolve thành Response** và cần kiểm tra `response.ok`. Với `img`, bạn thường nhận `error` trên phần tử, **không nhận status code qua DOM**.

### Network error

DNS không tìm thấy server, kết nối bị cắt, offline, TLS certificate lỗi hoặc một yêu cầu bị chặn ở lớp mạng có thể khiến request không có response HTTP đọc được. Browser có thể đưa một mã riêng như `net::ERR_INTERNET_DISCONNECTED`; không nên gán `status=0` hay `404` như thể có HTTP response thật khi chưa xác minh.

### CORS

Một request cross-origin có thể **đã được gửi và có response**, nhưng browser không cho JavaScript đọc vì server không trả ACAO phù hợp. Với `fetch()`, kết quả ở script thường là **rejection** mang lỗi kiểu mạng/`TypeError`. Đừng khẳng định server chưa thực hiện hành động ghi dữ liệu chỉ vì client thấy CORS error.

### CSP hoặc mixed content

Một chính sách của trang có thể **chặn request trước khi tải** hoặc trong quá trình xử lý. Console thường nêu lý do như `script-src`, `img-src` hoặc mixed content. Lúc đó sửa `crossorigin` trên ảnh có thể không tác dụng; cần kiểm tra đúng policy.

### MIME/giải mã

Module script cần MIME JavaScript hợp lệ; image/Font/video cần dữ liệu mà browser giải mã được. Một response `200` với body không đúng định dạng vẫn có thể làm resource unusable.

### Lỗi thực thi JavaScript

Một file `.js` tải thành công nhưng ném lỗi `TypeError` ngay khi chạy không phải **lỗi download của script**. Khi gỡ lỗi, phải phân biệt “không có script do lỗi tải” với “script có nhưng logic hỏng”; cả hai có thể khiến UI enhancement mất tác dụng.

## 7. Bằng chứng nguồn HTML khác với DOM hiện tại

HTML parser có thể tự chèn `tbody`, đóng `p` ngầm định; JavaScript có thể tạo/xóa nút sau tải. Do đó:

- **Network → Document/Response** hoặc View Source: dữ liệu HTML server gửi ban đầu.
- **Elements**: DOM hiện tại sau phân tích và các thay đổi do JS.
- **Styles/Computed**: CSS nào áp dụng, có `display:none`/`visibility:hidden` hoặc font fallback không.
- **Accessibility**: role/name/state và thông tin có thể nhận bởi công nghệ hỗ trợ.

Một vùng không hiển thị có thể không phải lỗi tải: nó có thể bị `hidden` hoặc CSS ẩn. Ngược lại, ảnh bị lỗi tải nhưng thẻ `img` vẫn tồn tại trong DOM; `querySelector("img") !== null` **không chứng minh tài nguyên đã được tải**.

### Kiểm tra nhanh trong Console

~~~javascript
const image = document.querySelector("#lesson-diagram");

if (image instanceof HTMLImageElement) {
  console.log({
    src: image.currentSrc,
    complete: image.complete,
    naturalWidth: image.naturalWidth,
    naturalHeight: image.naturalHeight,
    alt: image.alt
  });
}
~~~

**Lưu ý quan trọng:** `image.complete === true` có thể xảy ra cả khi ảnh **đã tải lỗi** hoặc không có URL. Vì vậy, không được kiểm tra duy nhất `complete` rồi công bố ảnh thành công. `naturalWidth > 0` giúp kiểm tra ảnh đã giải mã và có kích thước nội tại trong trường hợp thông thường, nhưng không thay thế việc quan sát `load`/`error` và nội dung thực tế.

## 8. `load` và `error` trên phần tử tài nguyên

Nhiều phần tử HTML phát sự kiện `load` hoặc `error` khi một tài nguyên thành công/thất bại trong ngữ cảnh tương ứng. Nhưng tên sự kiện **không biến mọi loại lỗi thành cùng một dạng**.

### Theo dõi một ảnh

~~~html
<figure>
  <img id="lesson-diagram"
       src="/assets/html-diagram.png"
       width="640"
       height="360"
       alt="Sơ đồ: phần head chứa siêu dữ liệu;
            phần body chứa nội dung hiển thị.">
  <figcaption>Cấu trúc cơ bản của tài liệu HTML.</figcaption>
</figure>
~~~

~~~javascript
const diagram = document.querySelector("#lesson-diagram");

if (diagram instanceof HTMLImageElement) {
  diagram.addEventListener("load", () => {
    console.info("Image load", {
      asset: "html-diagram",
      naturalWidth: diagram.naturalWidth,
      naturalHeight: diagram.naturalHeight
    });
  });

  diagram.addEventListener("error", () => {
    console.warn("Image load failure", {
      asset: "html-diagram"
    });
  });
}
~~~

**Không suy ra HTTP status từ callback `error`.** Một ảnh có thể lỗi do 404, chặn request, dữ liệu hỏng, decode thất bại hay nguyên nhân khác. Xem Network để có bằng chứng.

### Gắn listener trước khi bắt đầu tải nếu có thể

Với tài nguyên được tạo bằng JavaScript:

~~~javascript
const image = new Image();

image.addEventListener("load", () => {
  console.log("Ảnh tải thành công.");
});

image.addEventListener("error", () => {
  console.log("Ảnh không tải/giải mã được.");
});

image.src = "/assets/lesson-diagram.png";
~~~

Nếu listener gắn sau khi resource đã tải hoặc lỗi, bạn có thể **bỏ lỡ sự kiện**. Với ảnh đã có trong HTML, parser có thể khởi động tải trước khi JavaScript cuối trang chạy. Khi kiểm tra ảnh đã tồn tại, hãy xét thêm trạng thái hiện tại và kết quả hiển thị; đừng chỉ phụ thuộc callback gắn muộn.

### `load` không phải lời cam kết tài nguyên hữu ích

Một ảnh đã tải có thể có `alt` không đúng; một stylesheet đã tải có thể ẩn nút; một script đã tải có thể ném lỗi thực thi. Do đó, **sự kiện tải thành công chỉ là bằng chứng cho giai đoạn tương ứng**, không phải kết luận đạt tiêu chí người dùng.

## 9. Bắt lỗi tài nguyên tập trung: `error` không bubble như click

Sự kiện `error` từ một số phần tử tài nguyên như `img`/`script`/`link` **không bubble** theo cách giống sự kiện `click`. Vì vậy, code kiểu:

~~~javascript
// Không nên dựa vào lắng nghe bubble mặc định.
document.addEventListener("error", (event) => {
  console.log(event.target);
});
~~~

có thể không nhận được những resource error bạn mong đợi. Muốn quan sát trong **capture phase**:

~~~javascript
document.addEventListener(
  "error",
  (event) => {
    const target = event.target;

    if (!(target instanceof Element)) return;

    if (target.matches("img, script, link, video, audio, track")) {
      // Ghi loại phần tử và mã asset đã được kiểm soát;
      // không tự gửi nguyên URL có query/token vào telemetry.
      console.warn("Resource element error", {
        tag: target.tagName.toLowerCase(),
        asset: target.getAttribute("data-asset-id") || "unclassified"
      });
    }
  },
  true
);
~~~

Lắng nghe ở **capture phase** cho phép quan sát nhiều lỗi khi sự kiện đi qua document theo cơ chế DOM. Tuy nhiên:

- Phải đăng ký listener **đủ sớm** để không bỏ lỡ tài nguyên tải nhanh hoặc lỗi sớm.
- Không đảm bảo nhìn thấy mọi request phụ, ví dụ một ảnh nền CSS hoặc tệp font bên trong stylesheet.
- Một số resource trong Shadow DOM hoặc iframe có cây/scope sự kiện riêng, cần giải pháp phù hợp.
- Browser có thể xử lý một số phần tử/phát sự kiện không đồng nhất. Cần kiểm thử những resource cụ thể.
- Cách ghi tập trung **không thay thế Network, server/CDN logs, CSP reports và thử chức năng**.

### Lỗi JavaScript tại window khác lỗi phần tử

~~~javascript
window.addEventListener("error", (event) => {
  if (event instanceof ErrorEvent) {
    console.error("JavaScript runtime error:", event.message);
  }
});
~~~

`ErrorEvent` ở `window` thường liên quan đến lỗi thực thi script. Lỗi tải `<script src>` có thể được phát trên **phần tử script** và được quan sát qua capture listener. Không suy rằng nghe `window.onerror` đơn lẻ bắt mọi lỗi mạng, mọi `fetch()`, mọi ảnh nền hoặc mọi script import.

### Promise rejection là nhánh khác

~~~javascript
window.addEventListener("unhandledrejection", (event) => {
  // Mục tiêu: nhận biết một promise bị reject mà code
  // không có handler phù hợp, không gửi dữ liệu nhạy cảm.
  console.warn("Unhandled promise rejection:", event.reason?.name || "unknown");
});
~~~

Sự kiện này có thể hỗ trợ phát hiện lỗi bất đồng bộ chưa được xử lý trong một số ngữ cảnh, nhưng không bảo đảm mọi lỗi đều báo đầy đủ vì chính sách bảo mật/browser. Hãy xử lý lỗi `fetch()` **tại nơi gọi** và cung cấp thông điệp hữu ích, không đợi global listener.

## 10. Script tải thất bại khác script thực thi thất bại

Với script ngoài:

~~~html
<script src="/js/enhance.js" defer></script>
~~~

Hai trường hợp:

**A. Không tải/không được chạy do tài nguyên**: đường dẫn 404, CSP chặn, integrity sai, MIME bị từ chối hoặc lỗi mạng. Script không tạo được tính năng tăng cường.

**B. Tải thành công nhưng logic hỏng**: code ném `TypeError` khi chạy, hoặc kết quả không đúng. Network có thể báo 200 nhưng UI vẫn hỏng.

| Dấu hiệu | Khả năng điều tra |
| --- | --- |
| Request script lỗi hoặc bị blocked | Kiểm tra URL/status/CSP/CORS/MIME/integrity. |
| Request script 200, Console có `TypeError` | Lỗi thực thi/logic, source map và stack nếu có. |
| Không thấy request script | Kiểm tra script có ở HTML, chính sách tải, điều kiện lazy/dynamic import, tag bị parser xử lý sai. |
| Module import fail | Xem từng URL trong **module graph** và CORS/MIME của dependency. |
| Script tải được nhưng nút không làm gì | Xem event handler, DOM selector, thời điểm chạy, lỗi runtime, không quy mọi thứ về network. |

### `<noscript>` chỉ giải quyết một phần

~~~html
<noscript>
  <p>
    Bạn đang dùng trang mà JavaScript không được bật.
    Danh sách bài học vẫn có thể mở bằng liên kết bên dưới.
  </p>
</noscript>
~~~

`noscript` liên quan tới trường hợp **scripting disabled**. Nếu JavaScript **được bật** nhưng tệp `/js/enhance.js` trả 404 hoặc chạy lỗi, nội dung `noscript` **không tự xuất hiện**. Do đó không được xem `noscript` là phương án dự phòng duy nhất cho mọi trường hợp JavaScript hỏng.

### Phương án đáng tin hơn: HTML đã có nội dung

~~~html
<main>
  <h1>Danh sách bài học HTML</h1>
  <ul>
    <li><a href="/html/co-ban">HTML cơ bản</a></li>
    <li><a href="/html/bieu-mau">Biểu mẫu HTML</a></li>
  </ul>

  <form action="/tim-bai" method="get">
    <label for="q">Từ khóa</label>
    <input id="q" name="q" type="search">
    <button type="submit">Tìm bài học</button>
  </form>
</main>
~~~

Thứ tự nội dung, liên kết và form vẫn hoạt động **ngay cả khi script hỏng**. Phần xử lý `/tim-bai` cần được máy chủ triển khai thật; HTML không tự tạo tuyến kết quả.

## 11. `fetch()`: tách HTTP status khỏi lỗi mạng và lỗi JSON

Ví dụ tải danh sách tăng cường:

~~~javascript
async function loadFeaturedLessons() {
  try {
    const response = await fetch("/api/featured-lessons", {
      headers: { "Accept": "application/json" }
    });

    if (!response.ok) {
      // Ví dụ: 404, 429 hoặc 500 sau khi có Response hợp lệ.
      throw new Error("HTTP " + response.status);
    }

    const contentType = response.headers.get("content-type") || "";
    if (!contentType.includes("application/json")) {
      throw new Error("Kiểu dữ liệu API không phù hợp.");
    }

    const data = await response.json();
    if (!Array.isArray(data.lessons)) {
      throw new Error("Cấu trúc dữ liệu không hợp lệ.");
    }

    return data.lessons;
  } catch (error) {
    console.error("Không đọc được danh sách bài nổi bật:", error);
    throw error;
  }
}
~~~

### Các loại thất bại cần phân biệt

- **HTTP lỗi:** `fetch()` có thể trả `Response` với `ok=false`, **không tự reject chỉ vì 404/500**.
- **Network/CORS/policy:** promise có thể reject, thường không có response status đọc được. Không thể suy ra 404 từ `TypeError`.
- **JSON lỗi:** response có thể 200 nhưng body không phải JSON hợp lệ hoặc dữ liệu không đúng schema.
- **Abort:** một yêu cầu được hủy có thể reject với `AbortError` trong trường hợp thông thường; hủy do UI chuyển trang **khác** server trả lỗi.
- **Trạng thái nghiệp vụ:** API trả 200 và JSON hợp lệ chưa đủ nếu `lessons` thiếu link/tên đúng hoặc người dùng không có quyền thao tác.

### `mode: "no-cors"` không làm JSON đọc được

~~~javascript
// Không dùng để "sửa" lỗi CORS khi ứng dụng phải đọc JSON.
fetch("https://api.example.org/featured", { mode: "no-cors" });
~~~

Một request cross-origin `no-cors` thường chỉ cung cấp **opaque response** cho script, không đọc được status/body/headers thật. Khi API cần trả JSON để client dùng, phải có CORS do server cho phép hoặc dùng tuyến backend same-origin được quản lý hợp lệ.

### Không tự động retry tác vụ ghi khi lỗi CORS

Một POST không cần preflight có thể **đã tới máy chủ**, nhưng browser bị chặn đọc response bởi CORS. Nếu đó là thao tác đăng ký/thanh toán, hiển thị **“Chưa nhận được xác nhận; hãy kiểm tra trạng thái trước khi thử lại”** thay vì “Đăng ký thất bại” hoặc gửi lại vô điều kiện. Tùy nghiệp vụ, dùng idempotency key/status endpoint được thiết kế an toàn.

## 12. Ảnh bị lỗi: alt, caption và nội dung tương đương

Một ảnh lỗi tải có thể để lại vùng trống hoặc biểu diễn alt theo cách khác nhau giữa các trình duyệt. `alt` là **văn bản thay thế có ngữ nghĩa**, không phải một ảnh placeholder đẹp được bảo đảm hiện giống nhau trong mọi client.

### Ảnh trang trí

~~~html
<img src="/assets/divider.svg"
     alt=""
     width="600"
     height="16">
~~~

Nếu ảnh chỉ trang trí và lỗi, trang vẫn không mất dữ liệu. `alt=""` tránh đọc “hình chia trang” khi điều đó không truyền nội dung mới.

### Ảnh chứa thông tin

~~~html
<figure>
  <img id="lesson-diagram"
       src="/assets/html-tree.svg"
       alt="Sơ đồ: html chứa head và body; body chứa main;
            main chứa h1, p và ul."
       width="640"
       height="360">
  <figcaption>Cây phần tử của một tài liệu HTML đơn giản.</figcaption>
</figure>
~~~

Nếu ảnh hỏng, người dùng công nghệ hỗ trợ vẫn có **mô tả nội dung chính**. Với sơ đồ phức tạp, bổ sung mô tả dài hơn bằng đoạn văn, danh sách hoặc bảng thật trong HTML.

### Khi cần dự phòng rõ cho tất cả người đọc

~~~html
<section aria-labelledby="structure-title">
  <h2 id="structure-title">Cấu trúc ví dụ</h2>
  <img src="/assets/html-tree.svg"
       alt=""
       width="640"
       height="360">
  <p>
    Tài liệu gồm một phần head chứa metadata và một phần
    body chứa nội dung. Trong body, main chứa tiêu đề h1,
    một đoạn văn và danh sách.
  </p>
</section>
~~~

Ở đây phần chữ **đã giải thích tương đương thông tin của ảnh**, nên ảnh có thể dùng `alt=""` nếu chỉ là minh họa lặp lại. Khi ảnh không tải, người dùng **vẫn thấy/đọc được mô tả thật**, không phụ thuộc vào cách browser trình bày alt khi ảnh hỏng.

### Placeholder thay ảnh bằng JS cần đúng ý nghĩa

~~~javascript
const image = document.querySelector("#lesson-diagram");
const notice = document.querySelector("#diagram-notice");

if (image instanceof HTMLImageElement && notice) {
  image.addEventListener("error", () => {
    notice.textContent =
      "Không tải được sơ đồ. Hãy đọc phần mô tả cấu trúc ngay bên dưới.";
    image.hidden = true;
  });
}
~~~

Mẫu trên chỉ hữu ích nếu **`#diagram-notice` và mô tả đã có trong HTML**, và listener kịp nhận error. Nếu JS cũng lỗi, văn bản mô tả vẫn có sẵn. Không viết placeholder chỉ gồm “Ảnh lỗi” rồi cho rằng người học đã hiểu dữ liệu trong ảnh.

## 13. `srcset`, `picture` và `loading="lazy"` có thể làm chẩn đoán nhầm URL

Ví dụ ảnh đáp ứng kích thước:

~~~html
<picture>
  <source media="(min-width: 50rem)"
          srcset="/assets/diagram-wide.webp">
  <img id="responsive-diagram"
       src="/assets/diagram-small.png"
       alt="Sơ đồ cấu trúc HTML cơ bản"
       loading="lazy"
       width="640"
       height="360">
</picture>
~~~

Browser có thể chọn `/assets/diagram-wide.webp` thay vì URL `src` tùy media condition và support. Do đó, khi ảnh lỗi:

~~~javascript
const img = document.querySelector("#responsive-diagram");
if (img) {
  console.log("src attribute:", img.getAttribute("src"));
  console.log("selected URL:", img.currentSrc);
}
~~~

**`currentSrc`** thường hữu ích hơn `getAttribute("src")` để biết tài nguyên ảnh nào đang được chọn khi có `picture`/`srcset`. Trong Network hãy xác nhận **URL request thực**.

### Ảnh lazy có thể chưa tải, không phải lỗi

Với `loading="lazy"`, browser có thể chưa bắt đầu request vì ảnh nằm xa viewport. Không thấy request ngay sau `DOMContentLoaded` **không đủ để kết luận lỗi tải**. Cuộn tới vùng ảnh, kiểm tra điều kiện tải và browser behavior rồi mới chốt.

### Ảnh `complete=true` chưa chắc thành công

Nếu ảnh hỏng, thuộc tính `complete` vẫn có thể true; kiểm tra `naturalWidth`, sự kiện, nội dung và Network. Với decode bất đồng bộ:

~~~javascript
async function inspectImage(img) {
  try {
    await img.decode();
    console.log("Ảnh có thể giải mã:", img.currentSrc);
  } catch {
    console.warn("Ảnh không giải mã được hoặc bị lỗi.");
  }
}
~~~

`decode()` có thể reject nếu nguồn ảnh không thể giải mã trong điều kiện tương ứng; nó không thay thế kiểm tra HTML/alt và không phải cách nhận biết chính xác HTTP status.

## 14. CSS không tải: nội dung vẫn phải theo thứ tự có nghĩa

Tài liệu:

~~~html
<link rel="stylesheet" href="/css/lessons.css">
~~~

Nếu stylesheet trả 404, browser không áp dụng được các quy tắc của file ấy. Nhưng HTML nên vẫn có:

~~~html
<main>
  <h1>Học HTML</h1>
  <p>Chọn chủ đề để bắt đầu.</p>
  <nav aria-label="Danh mục bài học">
    <ul>
      <li><a href="/html/co-ban">HTML cơ bản</a></li>
      <li><a href="/html/bieu-mau">Biểu mẫu HTML</a></li>
    </ul>
  </nav>
</main>
~~~

Danh sách `li`, link `a`, heading `h1` và tên vùng điều hướng là **ngữ nghĩa HTML**, không cần CSS để trở thành nội dung.

### Theo dõi load/error trên stylesheet

~~~html
<link id="lesson-css"
      rel="stylesheet"
      href="/css/lessons.css">
~~~

~~~javascript
const stylesheet = document.querySelector("#lesson-css");

if (stylesheet) {
  stylesheet.addEventListener("load", () => {
    console.info("Stylesheet resource loaded.");
  });
  stylesheet.addEventListener("error", () => {
    console.warn("Stylesheet resource failed.");
  });
}
~~~

**Đừng đánh đồng `load` của stylesheet với “mọi quy tắc CSS đang được dùng đúng”.** Một stylesheet có thể tải nhưng khai báo sai, selector không khớp, bị override hoặc phụ thuộc `@import`/font/ảnh nền lỗi. Không bắt được mọi yêu cầu con bằng listener trên `link`; hãy xem Network theo từng request.

### Kiểm tra CSS bị mất

1. Xóa tạm hoặc chặn request `/css/lessons.css` trong môi trường test.
2. Tải lại trang; xác nhận Network thể hiện lỗi/chặn.
3. Kiểm tra có đủ heading, paragraph, list, link và label hay không.
4. Di chuyển bằng Tab: thứ tự focus và liên kết vẫn hợp lý?
5. Nếu dùng bảng để dàn trang, thứ tự source có còn hợp lý khi CSS không áp dụng không?
6. Nội dung thiết yếu có nằm riêng trong `::before`/`::after` hay ảnh nền không?
7. Thử màn hình hẹp/zoom: có câu dựa vào “bên trái” hoặc thứ tự CSS không?

### CSS khác với thông tin mang ý nghĩa

~~~css
/* Không dùng dòng này làm nơi duy nhất ghi cảnh báo. */
.deadline::after {
  content: " Hết hạn hôm nay";
  color: red;
}
~~~

Văn bản được tạo qua CSS có thể biến mất khi stylesheet lỗi, và cách đọc của công nghệ hỗ trợ không đồng nhất. Sửa bằng:

~~~html
<p class="deadline">
  <strong>Lưu ý: Hết hạn hôm nay.</strong>
  Vui lòng hoàn thành bài tập trước khi kết thúc ngày.
</p>
~~~

Khi CSS mất, câu cảnh báo vẫn tồn tại. Cũng không được dựa **duy nhất vào màu đỏ** để báo lỗi, vì dark mode hoặc CSS không tải có thể thay màu.

## 15. Font lỗi: kiểm tra chữ, ký tự tiếng Việt và ý nghĩa icon

Ví dụ:

~~~css
@font-face {
  font-family: "Course Sans";
  src: url("/fonts/course-sans.woff2") format("woff2");
  font-display: swap;
}

body {
  font-family: "Course Sans", system-ui, sans-serif;
}
~~~

Khi font `course-sans.woff2` lỗi, browser có thể sử dụng `system-ui` hoặc font sans-serif khác. Đây là **dự phòng tốt về chữ** nếu các font thay thế hỗ trợ tiếng Việt.

### Cần quan sát

- Network request font có bị lỗi do URL, CORS, CSP, định dạng không được hỗ trợ hoặc dữ liệu font hỏng?
- Chữ có còn đủ dấu và glyph, không biến thành ô vuông?
- Khi metrics font thay đổi, heading/nút có tràn hoặc che nhau?
- Các icon nếu được tạo bằng **font biểu tượng** có còn ý nghĩa không?
- Trình đọc màn hình có tên/role của nút độc lập với icon font không?

### Tránh icon font là tên nút duy nhất

~~~html
<!-- Không đủ nếu ký tự icon biến mất khi font lỗi -->
<button type="button" class="icon-only"></button>
~~~

Sửa:

~~~html
<button type="button">
  <span aria-hidden="true">×</span>
  Đóng thông báo
</button>
~~~

Ngay cả khi ký tự icon hoặc font thất bại, **chữ “Đóng thông báo”** vẫn truyền tác vụ. Nếu chỉ muốn icon visual, cần cung cấp accessible name và trạng thái focus rõ; với nút quan trọng, một nhãn nhìn thấy được thường dễ dùng hơn.

### `document.fonts` hỗ trợ điều tra nhưng không phải chứng nhận UI

~~~javascript
document.fonts.ready.then(() => {
  console.log("Font loading operations ở trạng thái sẵn sàng.");
  console.log("Kiểm tra thêm trong Network và giao diện.");
});
~~~

Promise `document.fonts.ready` giúp biết một chu kỳ tải font liên quan đã hoàn tất/đạt trạng thái sẵn sàng, **không đồng nghĩa mọi font web đều tải thành công**. Một font có thể thất bại và browser vẫn sử dụng font fallback. Các API `document.fonts.check()`/`load()` hữu ích trong điều tra font cụ thể nhưng cần xét family, fallback, cú pháp và tình huống; đừng dùng một Boolean chung làm toàn bộ tiêu chí.

## 16. Video/audio lỗi: `controls`, phụ đề và bản chép lời

Ví dụ một video trong trang bài học:

~~~html
<section aria-labelledby="video-title">
  <h2 id="video-title">Giới thiệu cây DOM</h2>
  <video id="lesson-video"
         controls
         preload="metadata"
         width="640"
         poster="/assets/dom-poster.jpg">
    <source src="/media/dom-intro.webm" type="video/webm">
    <source src="/media/dom-intro.mp4" type="video/mp4">
    <track kind="captions"
           src="/captions/dom-vi.vtt"
           srclang="vi"
           label="Tiếng Việt"
           default>
    <p>Trình duyệt không hỗ trợ phát video HTML.</p>
  </video>

  <p>
    <a href="/transcripts/dom-intro.html">
      Đọc bản chép lời video giới thiệu cây DOM
    </a>
  </p>
</section>
~~~

### Vì sao liên kết transcript phải nằm **ngoài** video?

Nội dung fallback đặt **bên trong `video`** thường được dùng khi **phần tử video không được hỗ trợ**, không bảo đảm nó sẽ hiển thị khi browser hỗ trợ `video` nhưng các file `.webm`/`.mp4` đều lỗi. Một liên kết bản chép lời đặt **ngoài video** vẫn có thể nhìn thấy và thao tác khi nguồn media tải thất bại.

### Theo dõi trạng thái media

~~~javascript
const video = document.querySelector("#lesson-video");

if (video instanceof HTMLVideoElement) {
  video.addEventListener("error", () => {
    console.warn("Video element error", {
      code: video.error?.code ?? null,
      source: video.currentSrc
    });
  });

  video.addEventListener("loadedmetadata", () => {
    console.info("Video metadata available", {
      duration: video.duration
    });
  });
}
~~~

`video.error?.code` thuộc API `MediaError` khi có lỗi trên media element; nó **không phải HTTP status**. Với nhiều `<source>`, sự kiện và cách browser chuyển sang nguồn thay thế có các bước riêng, nên phải kiểm tra **Network của từng nguồn, media element và khả năng phát thực tế**. Phần tử có `controls` và tải metadata thành công không chứng minh nội dung phát/âm thanh/phụ đề đã đúng.

### Phụ đề cũng có thể lỗi độc lập

Nếu tệp `/captions/dom-vi.vtt` trả 404, video có thể vẫn phát nhưng người phụ thuộc phụ đề **không nhận được đầy đủ thông tin**. Kiểm tra nguồn track, ngôn ngữ, timing và nội dung. Bản chép lời là một **phương án khác**, nhưng không tự thay cho phụ đề đồng bộ khi tiêu chí sử dụng yêu cầu phụ đề.

### Thông báo khi media lỗi phải trung thực

Không hiển thị “Video không có” khi mới chỉ **chưa tải đủ dữ liệu** do mạng chậm. Không tự hiển thị “Đã xem xong bài học” chỉ vì tải metadata thành công. Khi lỗi xác nhận, dùng câu như:

> Không phát được video trong phiên này. Bạn có thể đọc bản chép lời hoặc thử lại khi kết nối ổn định.

Đặt văn bản hỗ trợ gần player, có link rõ đích và kiểm thử bằng bàn phím/screen reader.

## 17. Iframe và nội dung nhúng: có link độc lập để mở nguồn

Một trang có thể nhúng bài demo hoặc tài liệu bên ngoài:

~~~html
<section aria-labelledby="demo-title">
  <h2 id="demo-title">Bản demo biểu mẫu</h2>
  <iframe
    title="Bản demo biểu mẫu HTML"
    src="https://demos.example.org/form-demo"
    loading="lazy"
    width="640"
    height="360"></iframe>

  <p>
    <a href="https://demos.example.org/form-demo">
      Mở bản demo biểu mẫu trên trang riêng
    </a>.
  </p>
</section>
~~~

### Điều cần xác minh

- `iframe` có `title` mô tả nội dung không?
- Nếu iframe bị CSP `frame-src`, `X-Frame-Options` hoặc `frame-ancestors` chặn, **liên kết mở trang riêng** còn hữu ích không?
- Nếu iframe tải chậm, liên kết có sẵn trước khi iframe hoàn tất không?
- Người dùng Tab có rời iframe, trở về trang chính được không?
- Có cần một **mô tả tĩnh bằng HTML** nếu demo là dữ liệu bắt buộc của bài?

### Đừng dùng `iframe.onload` làm “health check” tuyệt đối

Tùy browser và cách xử lý bảo mật, sự kiện `load` của iframe **có thể phát ngay cả khi nội dung nhúng không hiển thị/không tải đúng**. `error` cũng không đáng tin như một nguồn phát hiện mọi thất bại của iframe. Không dựa duy nhất vào một sự kiện để công bố “Demo hoạt động tốt”.

Script trang cha **không được tự đọc DOM iframe cross-origin** theo same-origin policy. Đừng dùng mẹo bỏ bảo mật để chẩn đoán; hãy xem Network/Console và dùng `postMessage()` với kiểm tra origin nếu hai trang đã có giao thức hợp tác được thiết kế đúng.

## 18. API dữ liệu tăng cường: fallback không được đánh tráo trạng thái

Trang có ba bài học tĩnh và một vùng danh sách **bài nổi bật** lấy từ API:

~~~html
<section aria-labelledby="available-title">
  <h2 id="available-title">Bài học có sẵn</h2>
  <ul>
    <li><a href="/html/co-ban">HTML cơ bản</a></li>
    <li><a href="/html/dom">DOM và cách trình duyệt hoạt động</a></li>
    <li><a href="/html/form">Biểu mẫu HTML</a></li>
  </ul>
</section>

<section aria-labelledby="extra-title">
  <h2 id="extra-title">Bài nổi bật</h2>
  <p id="extra-status" role="status">
    Có thể tải thêm bài nổi bật khi kết nối sẵn sàng.
  </p>
  <button type="button" id="load-extra">
    Tải bài nổi bật
  </button>
  <ul id="extra-list"></ul>
</section>
~~~

Người dùng vẫn có **danh sách nội dung chính** dù API bổ sung thất bại. Khi yêu cầu không thành công, status cần mô tả chính xác:

~~~text
Không tải được bài nổi bật.
Bạn vẫn có thể mở các bài học trong danh sách có sẵn.
~~~

Nếu API không xác nhận đăng ký, không ghi “Đã đăng ký” rồi chờ sửa sau. **Dự phòng là một trạng thái đúng và có lối đi tiếp**, không phải giả vờ có dữ liệu.

### Nên phân biệt `loading`, `error` và `empty`

| Trạng thái | Ý nghĩa | Văn bản ví dụ |
| --- | --- | --- |
| **Idle** | Chưa yêu cầu dữ liệu. | “Chọn Tải bài nổi bật để xem thêm.” |
| **Loading** | Đang chờ kết quả. | “Đang tải bài nổi bật…” |
| **Success** | Đã nhận và kiểm tra dữ liệu. | “Đã tải 4 bài nổi bật.” |
| **Empty** | API trả dữ liệu hợp lệ nhưng không có mục. | “Hiện chưa có bài nổi bật.” |
| **Error** | Không nhận được dữ liệu có thể dùng. | “Chưa tải được. Danh sách chính vẫn dùng được.” |
| **Unknown outcome** | Request ghi có thể đã được xử lý nhưng response không đến được client. | “Chưa nhận được xác nhận; kiểm tra trạng thái trước khi thử lại.” |

**Đừng gộp “API không có dữ liệu” với “API không tải được”.** Một response trống hợp lệ khác mạng lỗi hoặc CORS error; người dùng cần thông điệp phù hợp.

## 19. Thử offline, chậm và phục hồi sau lỗi

### Offline khác cache

Trong một số trường hợp, khi bật offline, trang vẫn có thể tải **từ Service Worker hoặc cache**. Điều đó không chứng minh tài nguyên hoạt động qua mạng thật. Ngược lại, một request không hiển thị trong Network có thể chưa được tạo do lazy loading hoặc đã được xử lý từ cache.

### Quy trình thử lỗi mạng

1. Mở Network, ghi nhận trạng thái bình thường khi online.
2. Chặn **một URL cụ thể** để kiểm tra fallback từng tài nguyên.
3. Thử Offline trong DevTools hoặc cắt mạng có kiểm soát, xem trang hiện tại còn nội dung nào.
4. Thử throttling kết nối chậm để kiểm tra **trạng thái đang tải** và tránh báo lỗi sớm.
5. Nếu ứng dụng có Service Worker, xem **Application/Storage/Service Workers**, cache và nguồn response.
6. Tải lại sau khi kết nối phục hồi: nội dung có thể thử lại mà không mất dữ liệu người dùng không?
7. Đối với request ghi, kiểm tra tránh gửi trùng khi người dùng thử lại.

### `navigator.onLine` không phải bộ đo kết nối API

~~~javascript
console.log("Browser online hint:", navigator.onLine);
~~~

Giá trị này chỉ là **gợi ý về trạng thái kết nối mạng theo browser**, có thể báo online dù API không truy cập được, hoặc browser offline trong khi Service Worker vẫn phục vụ nội dung đã cache. Không dùng `navigator.onLine === true` để cam kết API sẽ thành công; **xử lý kết quả request thực tế**.

### Khi người dùng cần thử lại

Cung cấp nút **Thử lại** nếu yêu cầu là **đọc dữ liệu** và việc thử lại an toàn. Với thao tác ghi dữ liệu, cân nhắc trạng thái chưa rõ, xác minh backend và cơ chế idempotency để tránh gửi trùng.

### Thử thời điểm trước khi tải xong

Khi script chậm, HTML có thể đã hiển thị nhưng event handler chưa được gắn. Nếu một nút chỉ hoạt động nhờ JS, nó có thể chưa làm gì trong lúc chờ. Vì vậy, thao tác thiết yếu nên có cơ chế HTML/form native hoặc trạng thái rõ thay vì để một nút “chết” không giải thích.

## 20. Quan sát hiệu năng tài nguyên: dữ liệu Timing không phải bằng chứng thành công

Trong JavaScript có thể dùng **Performance API** để quan sát một số tài nguyên mà browser tải:

~~~javascript
const entries = performance.getEntriesByType("resource");

for (const entry of entries) {
  console.log({
    initiator: entry.initiatorType,
    duration: Math.round(entry.duration),
    // Không gửi thẳng entry.name lên telemetry nếu chứa
    // query string, token hoặc dữ liệu cá nhân.
    origin: new URL(entry.name).origin
  });
}
~~~

Đây là cách **thăm dò hiệu năng**, không phải phương pháp chứng minh tài nguyên nào cũng thành công:

- Một số yêu cầu bị chặn sớm, bị hủy, không được yêu cầu hoặc do Service Worker xử lý có thể không hiện theo cách bạn kỳ vọng.
- Thông tin timing chi tiết của **cross-origin** resource có thể bị giới hạn nếu server không cấp `Timing-Allow-Origin` phù hợp.
- Một số thuộc tính như `responseStatus` phụ thuộc mức hỗ trợ trình duyệt/điều kiện và có thể không cung cấp mã HTTP thực sự; không được mặc định có nó.
- Việc có performance entry không bảo đảm ảnh đã giải mã, script chạy đúng hay API dữ liệu hợp lệ.
- Tài nguyên `loading="lazy"` có thể chưa xuất hiện vì request chưa bắt đầu.

**`Timing-Allow-Origin` khác `Access-Control-Allow-Origin`.** TAO được dùng cho việc tiết lộ thông tin đo thời gian tài nguyên, còn ACAO liên quan quyền chia sẻ response theo CORS. Một server có thể cho phép đọc timing nhưng không cho script đọc dữ liệu API, hoặc ngược lại.

### PerformanceObserver cho phép theo dõi dần

~~~javascript
if ("PerformanceObserver" in window) {
  try {
    const observer = new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) {
        console.log("Resource timing:", entry.initiatorType);
      }
    });

    observer.observe({ type: "resource", buffered: true });
  } catch {
    // Browser/phiên bản có thể không hỗ trợ tùy chọn này.
  }
}
~~~

Không sử dụng PerformanceObserver để tự dựng “mã HTTP lỗi” từ các con số timing. Dùng **Network/server logs** khi cần phân tích HTTP và dùng kiểm thử giao diện cho fallback.

## 21. Ghi lỗi thực tế mà không lộ dữ liệu riêng

Một ứng dụng có thể tự thu thập sự kiện lỗi cho hệ thống giám sát. Nhưng yêu cầu ghi nhận **không trao quyền thu thập tất cả URL và nội dung request**.

### Nên gửi

- Tên tài nguyên logic như `course-banner`, `lesson-video`, `featured-api`.
- Loại lỗi khái quát `network`, `http`, `policy`, `decode`, `runtime`, `unknown` **chỉ khi đủ bằng chứng**.
- Route của trang đã loại bỏ query/fragment nhạy cảm.
- Browser/platform ở độ chi tiết cần thiết cho gỡ lỗi.
- Tình trạng fallback như `pass`/`fail`/`not_tested` kèm tiêu chí.
- Mã liên hệ nội bộ hoặc mã request đã được thiết kế không lộ người dùng.

### Không gửi nguyên văn

- `Authorization`, cookie, session id, CSRF token hoặc API key.
- Toàn bộ URL chứa `?token=...`, mã đăng nhập một lần, ID có thể định danh người dùng.
- Nội dung form, email, số điện thoại, thông tin học viên hoặc payload riêng tư.
- Stack trace được gắn dữ liệu cá nhân mà chưa lọc.
- Phần HTML chứa câu trả lời bài tập riêng hay thông tin bí mật.

### Một logger client tối giản

~~~javascript
function recordResourceFailure({ assetId, kind }) {
  const event = {
    event: "resource_failure",
    assetId: String(assetId),
    kind: String(kind),
    page: location.pathname,
    recordedAt: new Date().toISOString()
  };

  // Ví dụ chỉ in vào Console ở môi trường test.
  // Không tự gửi tới dịch vụ bên ngoài nếu chưa có
  // thiết kế quyền riêng tư, đồng ý và giới hạn dữ liệu.
  console.warn(event);
}

recordResourceFailure({
  assetId: "lesson-diagram",
  kind: "unknown"
});
~~~

Ở đây `kind: "unknown"` là chính xác khi chỉ biết ảnh báo `error` mà **chưa biết HTTP status hoặc nguyên nhân**.

### Đừng tin log client là toàn bộ sự thật

Không phải lỗi nào cũng gọi được logger: script logging có thể bị lỗi tải, người dùng chặn telemetry, thiết bị offline hoặc tab bị đóng. Với lỗi quan trọng, đối chiếu **server/CDN logs**, trạng thái API và kiểm thử thực tế. Một tỷ lệ “0 lỗi được báo cáo” có thể chỉ phản ánh **không thu thập được dữ liệu**.

## 22. Mô phỏng lỗi mà không phá môi trường thật

Các phương pháp phù hợp trong môi trường phát triển/kiểm thử:

| Cách mô phỏng | Mục tiêu | Cần lưu ý |
| --- | --- | --- |
| DevTools request blocking theo URL | Chặn riêng ảnh/CSS/JS/font/API. | Quy trình bật tính năng khác nhau theo browser; không phải server thật trả 404. |
| Điều hướng đến fixture 404 | Kiểm tra xử lý HTTP missing. | Tạo trong **môi trường test đã được phép**, không sửa endpoint production. |
| Fixture trả 500 hoặc JSON sai | Kiểm tra error branch của API. | Chỉ chạy trên môi trường test, tránh thao tác dữ liệu thật. |
| Network throttling | Kiểm tra loading/pending state và hành vi trước khi script sẵn sàng. | Throttle không tương đương offline hoặc CORS. |
| DevTools offline | Kiểm tra bản đang mở và tài nguyên/cache. | Service Worker/cache có thể vẫn trả response. |
| Tắt JavaScript | Kiểm tra cấu trúc HTML/form/link nền tảng. | Không giống bật JS nhưng script 404/runtime error; thử **cả hai**. |
| Vô hiệu stylesheet | Kiểm tra HTML và thứ tự nội dung khi mất CSS. | `noscript` không giúp khi CSS mất; kiểm tra source semantics. |
| CORS fixture có ACAO thiếu | Kiểm tra fetch/module/font tải bị chặn. | Phải là cross-origin thật, không mô phỏng bằng `file://`. |
| CSP header test | Kiểm tra chính sách chặn nguồn. | Phân biệt CSP với CORS/MIME. |
| Ngắt media/track hoặc đổi codec test | Kiểm tra transcript/subtitles. | Không đánh dấu video hỏng chỉ vì chưa vào viewport hoặc chưa play. |

### Không sửa API sản xuất để tạo lỗi

Không đổi quy tắc CORS hay trả 500 trên endpoint production chỉ để tạo ảnh chụp màn hình cho báo cáo. Ưu tiên fixture/test environment và **giả lập trên máy local** mà không làm ảnh hưởng người dùng thật.

### Kiểm tra cache và Service Worker

`Disable cache` của DevTools không đồng nghĩa **vô hiệu Service Worker**. Nếu ứng dụng có Service Worker, cần xác nhận request đến từ network hay cache/Service Worker, kiểm tra ứng dụng có đang dùng phiên bản asset cũ và reset môi trường test theo quy trình được cho phép.

### Tái hiện ở thời điểm khác nhau

Một lỗi có thể chỉ xuất hiện trong các tình huống:

1. **Tải trang lần đầu** — chưa có cache.
2. **Tải lại** — cache đã có.
3. **Đăng nhập lại** — cookie/chính sách truy cập khác.
4. **Cuộn đến ảnh lazy** — request mới bắt đầu.
5. **Nhấn nút để import module/fetch** — tải động.
6. **Chuyển từ offline sang online** — dữ liệu có thể được làm mới.
7. **Viewport nhỏ** — `picture/srcset` chọn URL khác.

Ghi rõ **thời điểm và thao tác** trong báo cáo. “Trang không tải ảnh” mà không cho biết ảnh nào được chọn, có cuộn tới nó chưa hoặc có SW không rất khó sửa đúng.

## 23. Ma trận xác minh fallback theo tài nguyên

| Tài nguyên lỗi | Bằng chứng kỹ thuật cần có | Fallback đạt khi… | Sai lầm khi đánh giá |
| --- | --- | --- | --- |
| Ảnh trang trí | Network 404/chặn hoặc sự kiện element error. | Không mất thông tin hay thao tác. | Coi mọi ảnh mất là lỗi cấp nghiêm trọng như nhau. |
| Ảnh chứa thông tin | URL thực `currentSrc`, lỗi tải, DOM alt/text. | Mô tả bằng chữ/alt truyền đủ quan hệ quan trọng. | Chỉ thấy `alt="image"` rồi đánh dấu PASS. |
| CSS | Stylesheet request failure, Computed. | Heading, list, form, link có cấu trúc đúng và đọc được. | Thấy trang trắng đen vẫn chưa xét thứ tự/tab. |
| Font | Font request và kiểu fallback. | Chữ đủ Unicode, không cắt, icon không mất ý nghĩa. | Font fallback hiển thị nhưng chữ/nút bị tràn. |
| Script | Network/Console: load error hoặc runtime. | Nội dung chính và form/link vẫn dùng, không có nút chết. | Chỉ kiểm tra `noscript` khi JS tắt. |
| API GET | `response.ok`/reject/schema, Network. | Có status đúng, dữ liệu nền tảng hoặc link thay thế. | “Không có dữ liệu” khi thực ra fetch fail. |
| API POST | Server/Network và response, trạng thái nghiệp vụ. | Không báo thành công/thất bại giả, tránh gửi trùng. | Retry vô điều kiện sau CORS error. |
| Video/audio | Media source/network/codec errors. | Có transcript hoặc nội dung tương đương, control phù hợp. | Text nằm trong `video` mà không thấy khi source fail. |
| Captions/WebVTT | Request track, kiểm tra nội dung/cues. | Người cần phụ đề tiếp cận được thông tin đồng bộ hoặc giải pháp phù hợp với yêu cầu. | Video phát nên coi captions cũng thành công. |
| Iframe | Policy/Network, link và nội dung nhúng. | Có đường truy cập độc lập/mô tả thay thế. | Dựa vào iframe `load` để kết luận tất cả ổn. |
| Ảnh lazy | Sau khi cuộn, request URL đã chọn và trạng thái. | Khi cần, có nội dung thay thế nếu tài nguyên lỗi. | Không thấy request lúc mới tải rồi gán lỗi. |
| Background image/pseudo CSS | Stylesheet/asset, so sánh CSS on/off. | Thông tin cốt lõi nằm trong HTML, không chỉ trong CSS. | Chữ chỉ ở `content:"..."`. |

### Tiêu chí PASS phải đo theo nhiệm vụ

Ví dụ ảnh sơ đồ “thứ tự phân tích HTML” lỗi:

**Không đủ:** có một alt “sơ đồ”.

**Đủ khi phù hợp:** trang còn mô tả “browser phân tích HTML tạo DOM, CSS tạo CSSOM, sau đó dùng thông tin kiểu dáng để layout và paint”; người học có thể đọc đoạn đó không cần ảnh.

Với API form đăng ký:

**Không đủ:** có một dòng `console.error`.

**Đủ khi phù hợp:** người dùng biết trạng thái chưa được xác nhận, có đường kiểm tra kết quả hoặc liên hệ, và hệ thống tránh gây ra request ghi trùng.

## 24. Bộ quy trình kiểm thử 10 bước

Để bảo đảm đủ cả điều tra và fallback, có thể thực hiện theo trình tự:

1. **Xác định nhiệm vụ:** nội dung/hành động người dùng phải hoàn thành.
2. **Lập danh sách dependency:** HTML/CSS/JS/font/ảnh/media/API/iframe, phân biệt thiết yếu và tăng cường.
3. **Ghi trạng thái chuẩn:** một lần online khi tài nguyên thành công; chụp bằng chứng có che dữ liệu.
4. **Chặn một dependency mỗi lượt:** ảnh 404, CSS fail, JS fail, API 500… không gộp nhiều ca rồi suy nguyên nhân.
5. **Ghi bằng chứng Network/Console:** URL đã chọn, status nếu có, policy, redirect, initiator, cache/SW.
6. **Quan sát DOM và trạng thái:** text/alt/label/links, `hidden`, aria, error status, phần tử đã được JS tạo hay chưa.
7. **Kiểm tra chức năng người dùng:** đọc heading, dùng form, mở link, chọn bài, tìm transcript hoặc mô tả.
8. **Thử bàn phím và công nghệ hỗ trợ:** Tab/Enter/Space, Accessibility panel và screen reader trong môi trường kiểm thử.
9. **Thử điều kiện thời gian:** mạng chậm, offline, tải sau tương tác, khôi phục online và retry an toàn.
10. **Ghi PASS/FAIL theo tiêu chí, sửa ở đúng tầng và chạy lại ca chuẩn lẫn ca lỗi.**

Nếu bước 4 chặn asset bằng DevTools mà không có một HTTP `404` thật, hãy mô tả **blocked request** thay vì gán server trả 404.

### Mỗi lần chỉ thay một biến quan trọng

Nếu vừa đổi CSS, vừa tắt JS, vừa chặn API và vừa xóa cache, bạn có thể tạo ra sự cố tổng hợp khó suy nguyên nhân. Trước hết kiểm thử từng trường hợp độc lập; sau đó mới thực hiện **ca tổng hợp** (ví dụ mạng yếu + ảnh chậm + script lỗi) để đánh giá khả năng phục hồi toàn trang.

## 25. Trang mẫu: HTML sử dụng được trước khi tài nguyên tải

Ví dụ này minh họa một trang học với các đường dẫn **giả định** `/assets/...`, `/lessons/...` và `/search`. Để thử trong ứng dụng thật, máy chủ cần có các tài nguyên/route tương ứng. Mục tiêu là **độ bền của nội dung và chức năng nền tảng**, không phải bản demo có thể chạy từ file `file://` mà không cần server.

### HTML nguồn

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thư viện bài học HTML</title>
    <link rel="stylesheet" href="/assets/lessons.css">
    <script src="/assets/lessons-enhance.js" defer></script>
  </head>
  <body>
    <header>
      <h1>Thư viện bài học HTML</h1>
      <p>Học cấu trúc HTML và cách trình duyệt tải tài nguyên.</p>
    </header>

    <main>
      <section aria-labelledby="intro-title">
        <h2 id="intro-title">Cấu trúc tài liệu</h2>

        <figure>
          <img id="html-structure-image"
               data-asset-id="html-structure-image"
               src="/assets/html-structure.svg"
               width="640"
               height="360"
               alt="">
          <figcaption>
            HTML gồm phần head cho siêu dữ liệu
            và phần body cho nội dung trang.
          </figcaption>
        </figure>

        <p>
          Trong body có thể dùng main để đánh dấu nội dung chính,
          h1 để đặt tiêu đề và các đoạn p để diễn đạt thông tin.
        </p>
      </section>

      <section aria-labelledby="search-title">
        <h2 id="search-title">Tìm bài học</h2>
        <form action="/search" method="get">
          <label for="lesson-query">Từ khóa</label>
          <input id="lesson-query"
                 name="q"
                 type="search"
                 required>
          <button type="submit">Tìm kiếm</button>
        </form>
      </section>

      <section aria-labelledby="lessons-title">
        <h2 id="lessons-title">Bài học có sẵn</h2>
        <ul>
          <li>
            <a href="/lessons/html-foundations">
              HTML cơ bản
            </a>
          </li>
          <li>
            <a href="/lessons/html-forms">
              Biểu mẫu HTML
            </a>
          </li>
          <li>
            <a href="/lessons/html-accessibility">
              Khả năng tiếp cận trong HTML
            </a>
          </li>
        </ul>
      </section>

      <section aria-labelledby="featured-title">
        <h2 id="featured-title">Bài nổi bật</h2>
        <p>
          <a id="featured-fallback-link"
             href="/lessons/featured">
            Mở trang các bài học nổi bật
          </a>
        </p>
        <p id="featured-status" role="status"></p>
        <ul id="featured-list"></ul>
      </section>

      <section aria-labelledby="video-title">
        <h2 id="video-title">Video giới thiệu</h2>
        <video controls preload="metadata" width="640">
          <source src="/media/html-intro.webm" type="video/webm">
          <source src="/media/html-intro.mp4" type="video/mp4">
          <track kind="captions"
                 src="/captions/html-intro-vi.vtt"
                 srclang="vi"
                 label="Tiếng Việt"
                 default>
          <p>Trình duyệt không hỗ trợ video HTML.</p>
        </video>

        <p>
          <a href="/transcripts/html-intro.html">
            Đọc bản chép lời video giới thiệu HTML
          </a>
        </p>
      </section>
    </main>
  </body>
</html>
~~~

### Vì sao mẫu có thể dùng khi tài nguyên lỗi?

| Khi lỗi | Điều HTML vẫn cung cấp |
| --- | --- |
| `lessons.css` không tải | Heading, đoạn văn, danh sách link, form native, captions/transcript link vẫn trong nguồn. |
| `lessons-enhance.js` không tải | Không có nút enhancement, nhưng `/lessons/featured` và các link chính vẫn có. |
| `html-structure.svg` không tải | `figcaption` và đoạn mô tả bên dưới truyền ý nghĩa hình; ảnh dùng `alt=""` vì nội dung đã có bản chữ tương đương. |
| Font thương hiệu không tải | Browser dùng font mặc định; chữ tiếng Việt vẫn là văn bản HTML, không phải ảnh. |
| Video/track không tải | Liên kết bản chép lời nằm **ngoài video**, không phụ thuộc vào player. |
| API nổi bật lỗi | Link tới trang bài nổi bật và danh sách bài sẵn có vẫn ở HTML. |
| Người dùng chỉ dùng bàn phím | Link, nút submit, input label và video controls native hỗ trợ thao tác cơ bản trong browser phù hợp. |

**Điều kiện:** tuyến `/search`, `/lessons/featured`, nội dung bài học và bản chép lời phải thực sự được server cung cấp thì fallback mới có ích. Một `href` trỏ tới 404 không phải giải pháp dự phòng đã đạt.

### Không nhầm “ảnh có alt” với “đã có nội dung đủ nghĩa”

Trong mẫu, `figcaption` và đoạn văn truyền thông tin của hình; `alt=""` được dùng vì ảnh mang vai trò minh họa lặp lại. Nếu ảnh thực sự có **chi tiết riêng** chưa có trong phần chữ, cần viết lại alt hoặc thêm mô tả tương đương. Không gán `alt=""` cho sơ đồ quan trọng rồi không có bất kỳ văn bản nào thay thế.

## 26. JavaScript tăng cường: lỗi API không làm hỏng HTML nền tảng

Nội dung giả định của `/assets/lessons-enhance.js`:

~~~javascript
const fallback = document.querySelector("#featured-fallback-link");
const status = document.querySelector("#featured-status");
const list = document.querySelector("#featured-list");

if (fallback && status && list) {
  // Chỉ tạo nút sau khi script đã chạy và gắn được logic.
  // Nếu script không tải, nút này không tồn tại;
  // liên kết fallback trong HTML vẫn luôn có.
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Tải bài nổi bật tại trang này";
  fallback.after(button);

  button.addEventListener("click", async () => {
    button.disabled = true;
    status.textContent = "Đang tải bài nổi bật…";

    try {
      const response = await fetch("/api/featured-lessons", {
        headers: { "Accept": "application/json" }
      });

      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }

      const contentType = response.headers.get("content-type") || "";
      if (!contentType.includes("application/json")) {
        throw new Error("API không trả JSON theo hợp đồng.");
      }

      const data = await response.json();
      if (!Array.isArray(data.lessons)) {
        throw new Error("Danh sách bài học không hợp lệ.");
      }

      const fragment = document.createDocumentFragment();
      let added = 0;

      for (const item of data.lessons) {
        if (
          !item ||
          typeof item.title !== "string" ||
          typeof item.href !== "string"
        ) {
          continue;
        }

        // Chỉ chấp nhận các liên kết bài học cùng origin.
        let url;
        try {
          url = new URL(item.href, location.origin);
        } catch {
          continue;
        }

        if (
          url.origin !== location.origin ||
          !url.pathname.startsWith("/lessons/")
        ) {
          continue;
        }

        const li = document.createElement("li");
        const anchor = document.createElement("a");
        anchor.href = url.href;
        anchor.textContent = item.title; // Không chèn HTML của API.
        li.append(anchor);
        fragment.append(li);
        added++;
      }

      list.replaceChildren(fragment);
      status.textContent = added === 0
        ? "Hiện chưa có bài nổi bật phù hợp."
        : "Đã tải " + added + " bài nổi bật.";
    } catch (error) {
      // Không nói "không có dữ liệu" khi request đã lỗi.
      console.warn("Featured API failure:", error?.name || "unknown");
      status.textContent =
        "Chưa tải được bài nổi bật tại trang này. " +
        "Bạn vẫn có thể mở trang các bài học nổi bật " +
        "qua liên kết bên trên.";
    } finally {
      button.disabled = false;
    }
  });
}
~~~

### Những trạng thái cần tự thử

1. Khi JS không tải: **không có nút enhancement**, nhưng liên kết `/lessons/featured` vẫn có.
2. Khi JS chạy: có nút “Tải bài nổi bật tại trang này” và link dự phòng rõ tên.
3. Khi API chậm: nút tạm disabled, status nói “Đang tải…”, danh sách có sẵn không mất.
4. Khi API 500/CORS/network fail: thông báo **không tải được**, không gọi đó là “danh sách rỗng”.
5. Khi API trả dữ liệu hợp lệ nhưng không có mục: thông báo **chưa có bài nổi bật**, không giả làm lỗi mạng.
6. Khi dữ liệu trả URL khác origin: ví dụ bỏ qua mục đó theo hợp đồng minh họa, không dùng `innerHTML` để chèn nội dung không tin cậy.
7. Khi CSS lỗi: cả link dự phòng lẫn nút mới đều là phần tử native có tên rõ.

Mẫu này không cố xử lý mọi chính sách auth, retry, cache hoặc timeout của ứng dụng thật. Nó minh họa **ràng buộc cốt lõi**: tính năng bổ sung có thể thất bại mà HTML nền tảng không biến mất.

### Lỗi CORS của API ngoài origin

Ví dụ dùng API same-origin `/api/featured-lessons` để tập trung vào fallback. Nếu chuyển API sang `https://api.example.org` thì server API cần **CORS hợp lệ** nếu browser phải đọc JSON. Đặt `mode:"no-cors"` chỉ tạo response opaque, không giúp mã đọc dữ liệu. Nếu API cần credentials, cần xét CORS headers, cookie policy, authentication và quyền truy cập tách biệt.

## 27. Báo cáo sự cố hoàn chỉnh: ảnh lỗi, fallback đạt

Một báo cáo mẫu với thông tin **giả định**, dùng để học cách ghi:

~~~text
ID: HTML-RESOURCE-023
Severity: Thấp đối với tác vụ; cần sửa asset
Trang: /lessons/html-foundations
Mục tiêu: Hiểu cấu trúc tài liệu HTML
Tài nguyên: image "html-structure-diagram"
Môi trường: Desktop browser, viewport 1280 × 800
Điều kiện: Tải mới; cache đã tắt trong DevTools

Các bước:
1. Mở trang bài học.
2. Vào Network > Img.
3. Tải lại trang.
4. Chọn request /assets/html-structure.svg.
5. Quan sát DOM, nội dung mô tả và kiểm tra Tab.

Actual (giả định):
- HTTP GET asset -> 404 Not Found.
- Ảnh không hiển thị trong khu vực bài học.
- HTML vẫn có heading và đoạn giải thích cấu trúc.
- Liên kết sang bài tiếp theo vẫn có thể dùng bằng Tab/Enter.
- Phần mô tả tương đương hình vẫn đọc được không cần ảnh.

Expected:
- Ảnh sơ đồ tải được.
- Nếu asset thất bại, học viên vẫn có nội dung chữ đầy đủ.

Fallback: PASS theo tiêu chí đọc cấu trúc head/body.
Root cause: CHƯA XÁC NHẬN; nghi URL asset sai,
  cần đối chiếu đường dẫn/CDN trên môi trường test.
Owner/next action: kiểm tra URL thật, deploy asset hoặc sửa link.
Evidence: Network request detail, ảnh DOM/Accessibility đã che dữ liệu.
Verification after fix: kiểm tra cả ảnh tải thành công
  và ca mô phỏng asset lỗi; không chỉ xóa Console error.
~~~

### Vì sao viết “root cause chưa xác nhận”?

Một HTTP 404 cho thấy server/endpoint **không tìm được tài nguyên ở URL yêu cầu**, nhưng chưa đủ để khẳng định ai gõ sai đường dẫn, CDN deploy thiếu file hay routing bị đổi. Ghi **đã biết** và **giả thuyết** tách biệt giúp người khác điều tra chính xác.

### Khi fallback không đạt

Nếu ảnh chứa toàn bộ ví dụ cây DOM mà phần HTML chỉ có một alt “hình minh họa”, phải ghi:

~~~text
Fallback: FAIL.
User impact: mất quan hệ cha–con trong sơ đồ;
  người học không thể hiểu cấu trúc từ chữ hiện có.
Required fix: thêm danh sách/đoạn mô tả quan hệ
  hoặc alt đầy đủ và phần giải thích tương đương.
~~~

Không dùng “Network thất bại, nhưng trang vẫn có `<img>`” làm bằng chứng fallback đạt. **Tồn tại thẻ khác với tồn tại ý nghĩa**.

## 28. Những nhầm lẫn phổ biến cần tránh

| Cách hiểu sai | Vì sao sai | Điều cần làm |
| --- | --- | --- |
| “Có dòng đỏ trong Console là trang hỏng hoàn toàn.” | Lỗi có thể thuộc asset trang trí, tác vụ chính không bị ảnh hưởng. | Ghi mức ảnh hưởng và thử nhiệm vụ người dùng. |
| “Network 200 nghĩa chức năng đúng.” | Body/MIME/schema hoặc logic có thể sai. | Kiểm tra nội dung, parsing và kết quả người dùng. |
| “Ảnh có `complete=true` là tải xong thành công.” | `complete` có thể true khi ảnh hỏng. | Kết hợp `currentSrc`/`naturalWidth`/`error`/Network. |
| “Thẻ `img` còn trong DOM tức ảnh đã tải.” | DOM chứa markup, không chứng minh download/decode. | Kiểm tra tài nguyên được chọn và trạng thái thật. |
| “Không thấy ảnh lazy trong Network tức ảnh lỗi.” | Yêu cầu có thể chưa bắt đầu. | Cuộn tới ảnh và xem `currentSrc`. |
| “`src` luôn là URL ảnh được tải.” | `picture`/`srcset` có thể chọn URL khác. | Kiểm tra `currentSrc`/Network. |
| “`img.onerror` cho status 404.” | Event không trả mã HTTP response. | Lấy bằng chứng từ Network/server hoặc Fetch khi phù hợp. |
| “`window.onerror` bắt mọi resource error.” | Lỗi tài nguyên, runtime và Promise có cơ chế riêng. | Dùng listener trên resource, capture và handler đúng loại. |
| “Mọi event `error` bubble.” | Nhiều resource error không bubble. | Dùng listener trực tiếp hoặc capture ở phạm vi phù hợp. |
| “Gắn listener cuối trang chắc chắn bắt lỗi lúc tải đầu.” | Sự kiện có thể đã xảy ra. | Gắn sớm, kiểm tra trạng thái hiện tại và Network. |
| “CSS `load` thành công thì mọi font và background cũng tải.” | CSS có các request con, hoặc rules không áp dụng. | Theo dõi từng font/ảnh/rule, kiểm tra Computed. |
| “Font tải lỗi thì trang không thể đọc.” | Có thể có font fallback tốt. | Đánh giá chữ tiếng Việt và nút/icon. |
| “Đặt nội dung trong `<video>` là fallback khi file video lỗi.” | Nội dung con thông thường dành cho browser không hỗ trợ element. | Đặt transcript/link dự phòng **ngoài player**. |
| “Video play được thì phụ đề chắc tải được.” | Track có URL, định dạng, timing và lỗi độc lập. | Kiểm tra `track`, cue và trải nghiệm phụ đề thực. |
| “Iframe `load` nghĩa trang trong iframe khỏe.” | Event không xác nhận nội dung/health trong mọi trường hợp. | Xem chính sách, Network và link ngoài. |
| “CORS error là server chưa nhận POST.” | Request có thể đã đến server trước khi response bị chặn. | Kiểm tra trạng thái backend, tránh gửi trùng. |
| “`fetch()` sẽ reject với HTTP 500.” | Fetch thường resolve thành Response `ok=false`. | Kiểm tra `response.ok` và status. |
| “API trả mảng rỗng tức mạng lỗi.” | Empty hợp lệ khác lỗi transport. | Thiết kế trạng thái `empty` riêng `error`. |
| “`no-cors` cho phép đọc JSON.” | Opaque response che body/status/headers. | Cấu hình CORS server hoặc backend same-origin. |
| “`navigator.onLine` chứng minh API dùng được.” | Chỉ là gợi ý kết nối. | Dựa vào request/result thực. |
| “`Disable cache` đảm bảo bỏ qua Service Worker.” | SW có thể vẫn trả cache. | Xác định nguồn response trong Application/Network. |
| “Resource Timing là log mọi request lỗi.” | Hạn chế, cross-origin timing, cache, request chưa phát. | Đối chiếu Network/server và UI. |
| “`Timing-Allow-Origin` và ACAO giống nhau.” | Một cái cấp thông tin timing, một cái cấp quyền CORS. | Kiểm tra header theo đúng mục đích. |
| “Không có log tức không có lỗi.” | Logger/script/network có thể hỏng. | Dùng nhiều nguồn quan sát và kiểm thử. |
| “Ghi nguyên URL vào telemetry để debug nhanh.” | URL có thể chứa token/dữ liệu cá nhân. | Ghi asset ID/path đã lọc query và policy phù hợp. |
| “Có `<noscript>` là đủ khi script 404.” | `noscript` dành cho scripting disabled. | Đặt nội dung/link/form chính trong HTML nguồn. |
| “Ẩn nút bằng `opacity:0` là chặn thao tác.” | Nút có thể vẫn Tab/click. | Dùng hidden/disabled/inert đúng nhu cầu, xét a11y. |
| “Lỗi CSS có thể sửa chỉ bằng ARIA.” | ARIA không áp dụng style/position. | Sửa đúng lớp gây vấn đề. |
| “Fallback có link là đạt, dù link 404.” | Liên kết không mở được thì tác vụ vẫn thất bại. | Kiểm tra tuyến cuối, trạng thái và nội dung trang đích. |
| “Ghi `fallback=PASS` vì đã có alt ngắn.” | Alt có thể không truyền đủ ý nghĩa. | Kiểm thử nội dung có thể hiểu độc lập. |
| “Chặn cùng lúc 10 tài nguyên giúp biết lỗi nào gây ra vấn đề.” | Nhiều biến cùng lúc khó quy nguyên nhân. | Thử từng dependency rồi thử tổ hợp. |
| “Lỗi đã sửa khi Console sạch.” | Nội dung/keyboard/screen reader vẫn có thể sai. | Chạy lại nhiệm vụ người dùng và ca lỗi. |

## 29. Bài tập thực hành

**Cách làm:** Từng bài là một tình huống độc lập. Hãy ghi **bằng chứng đã có**, **nhận định chưa chắc chắn**, **tác động đối với người dùng** và **cách xác minh fallback** trước khi đọc đáp án. Các URL/dữ liệu trong bài là giả định; không có yêu cầu thử trên production.

### Bài 1 — Phân loại lỗi thay vì ghi chung “tải thất bại”

Gắn nhãn `network`, `http`, `policy`, `decode/mime`, `runtime` hoặc `functional/a11y` cho từng tình huống:

1. `GET /assets/diagram.svg` trả 404.
2. Browser báo `ERR_NAME_NOT_RESOLVED` khi truy cập CDN.
3. Console báo request script bị CSP `script-src` chặn.
4. `/js/app.js` trả HTTP 200 nhưng `Content-Type: text/html` nên module không chạy.
5. Script tải xong nhưng `document.querySelector("#missing").focus()` ném `TypeError`.
6. Ảnh tải thành công nhưng không có alt, trong khi ảnh truyền toàn bộ sơ đồ.
7. API trả HTTP 200/JSON đúng schema nhưng nút “Mở bài” không có event handler.

Với mỗi trường hợp, nêu **ít nhất một loại bằng chứng** thích hợp.

### Bài 2 — Viết báo cáo lỗi có bằng chứng

Giả sử trong môi trường test:

- Trang: `/lessons/intro`.
- `/assets/topic-chart.png` trả `404`.
- Biểu đồ mô tả ba bước “HTML → DOM → render”.
- Trong trang chỉ có `alt="Biểu đồ"`, không có văn bản mô tả bên ngoài.
- Người dùng không hiểu được mối quan hệ ba bước khi ảnh bị chặn.

Hãy viết báo cáo tối thiểu gồm: ID, trang, asset, môi trường, bước tái hiện, observed, expected, tác động, fallback PASS/FAIL, bước sửa và ca xác minh sau sửa. Không được đánh dấu PASS chỉ vì đã có alt.

### Bài 3 — `img.complete` và URL ảnh thực

Cho:

~~~html
<picture>
  <source media="(min-width: 48rem)"
          srcset="/assets/diagram-wide.webp">
  <img id="diagram"
       src="/assets/diagram-small.png"
       loading="lazy"
       alt="Sơ đồ HTML và DOM">
</picture>
~~~

Hãy giải thích:

1. Vì sao đọc `img.src` chưa chắc biết request thực?
2. Thuộc tính nào phản ánh URL đã chọn?
3. Vì sao không thấy request lúc trang mới load chưa chắc là lỗi?
4. Vì sao `complete === true` không đủ để kết luận ảnh tải thành công?
5. Hãy nêu chuỗi kiểm tra hợp lý khi ảnh không xuất hiện.

### Bài 4 — Resource event và lỗi runtime

Bạn muốn ghi lỗi tải từ `img`, `link` và `script`. Một bạn viết:

~~~javascript
document.addEventListener("error", (event) => {
  console.log("Lỗi:", event.target);
});
~~~

1. Vì sao cách này có thể bỏ lỡ resource errors?
2. Viết lại listener dùng capture phase.
3. Nêu sự khác biệt với `window.addEventListener("error")` nhận `ErrorEvent` runtime.
4. Vì sao vẫn cần xem Network?
5. Vì sao không nên log nguyên `element.src` nếu URL có token?

### Bài 5 — `fetch()` trả 500 và mất mạng

Cho:

~~~javascript
const response = await fetch("/api/featured");
const data = await response.json();
displayFeatured(data);
~~~

Hãy viết lại để:

- Kiểm tra HTTP `response.ok`.
- Phân biệt JSON/schema lỗi với kết quả hợp lệ nhưng rỗng.
- Khi request lỗi, hiển thị “Chưa tải được...” chứ không khẳng định “Không có bài”.
- Không xóa danh sách bài học HTML ban đầu.
- Không chèn dữ liệu API bằng `innerHTML`.

### Bài 6 — CSS bị chặn mà nội dung mất nghĩa

Một trang chỉ có:

~~~html
<div class="title">Nộp bài tập</div>
<p class="deadline">Vui lòng hoàn thành.</p>
~~~

~~~css
.title {
  font-size: 2rem;
  font-weight: bold;
}
.deadline::after {
  content: " Hạn chót: 20:00 ngày 15/03/2027";
  color: red;
}
~~~

1. Khi CSS 404, người dùng mất thông tin nào?
2. Vì sao `.title` không trở thành heading ngữ nghĩa?
3. Viết lại HTML đảm bảo có tiêu đề và hạn chót bằng chữ.
4. Cần kiểm thử gì ngoài việc có chữ trong DOM?

### Bài 7 — Script hỏng nhưng `noscript` không xuất hiện

HTML:

~~~html
<button type="button" id="load-lessons">
  Tải danh sách bài học
</button>
<div id="results"></div>

<noscript>
  <p>Bạn cần bật JavaScript để xem bài học.</p>
</noscript>

<script src="/js/lessons.js" defer></script>
~~~

Tệp script trả 404 trong browser vẫn bật JavaScript.

1. Nội dung `noscript` có tự xuất hiện không?
2. Vì sao nút có thể không làm gì?
3. Viết lại phần HTML để người học vẫn mở được ít nhất hai bài học và tìm bài bằng form GET.
4. Nếu vẫn muốn nút tải tăng cường, nên tạo nút khi nào?

### Bài 8 — Video vẫn có phần tử nhưng không phát

Cho:

~~~html
<video controls width="640">
  <source src="/media/lesson.webm" type="video/webm">
  <p>
    Không phát được video.
    <a href="/transcripts/lesson.html">Đọc bản chép lời.</a>
  </p>
</video>
~~~

Giả sử browser hỗ trợ `video` nhưng URL `lesson.webm` trả 404.

1. Vì sao không thể bảo đảm đoạn link **bên trong video** sẽ hiện khi nguồn lỗi?
2. Viết lại HTML để transcript link luôn truy cập được.
3. Nêu bằng chứng cần thu thập cho video và captions.
4. `video.error?.code` có phải mã HTTP 404 không?
5. Có thể coi video dùng được khi mới tải metadata nhưng chưa phát thử không?

### Bài 9 — Iframe báo load nhưng nội dung không hiện

Cho:

~~~html
<iframe id="demo"
        src="https://demos.example.org/html-form"
        title="Thực hành biểu mẫu HTML"></iframe>
~~~

Trong Console có thông báo tài liệu đích không cho nhúng do chính sách.

1. Vì sao `iframe.onload` không đủ để xác minh demo hoạt động?
2. Có nên đọc `iframe.contentDocument` cross-origin để “kiểm tra sống” không?
3. Viết thêm HTML dự phòng cho người học mở bản demo trên trang riêng.
4. Nếu demo chứa kiến thức bắt buộc, cần bổ sung nội dung gì ngoài link?

### Bài 10 — Font lỗi nhưng mục tiêu người dùng vẫn đạt

Một font `/fonts/course.woff2` không tải. CSS đã có `font-family: "Course", system-ui, sans-serif`. Trang còn chữ và mọi thao tác hoạt động.

1. Bạn sẽ ghi lỗi kỹ thuật và mức độ ảnh hưởng ra sao?
2. Vì sao không coi `document.fonts.ready` resolve là bằng chứng font Course đã tải?
3. Nếu nút chỉ hiện một glyph font icon, điều gì cần sửa?
4. Cần kiểm tra gì với tiếng Việt có dấu, zoom và chiều cao nút?

### Bài 11 — Phân biệt cache/Service Worker với mạng thật

Khi bật Offline trong DevTools, trang vẫn hiện ảnh và CSS.

1. Có thể kết luận “Offline không hoạt động” không?
2. Nêu ba nơi cần quan sát trong DevTools để tìm nguồn tài nguyên.
3. `Disable cache` có tự bảo đảm bỏ qua Service Worker không?
4. Bạn sẽ thử gì để xác nhận fallback **khi asset thực sự không có**?
5. Tại sao test offline không đồng nghĩa test 404 hoặc CORS?

### Bài 12 — Ghi lỗi nhưng không rò rỉ token

Một ảnh không tải tại URL:

~~~text
https://cdn.example.org/user/image.png?token=SECRET&userId=123
~~~

Một logger đang ghi cả `img.src` lên hệ thống quan sát.

1. Dữ liệu nào có nguy cơ rò rỉ?
2. Viết một bản ghi thay thế dùng `assetId`, loại lỗi và route đã lọc.
3. Vì sao chỉ có `error` trên img chưa đủ để ghi `httpStatus:404`?
4. Một log telemetry không xuất hiện có chứng minh ảnh tải tốt không?
5. Nêu biện pháp phù hợp khi chia sẻ ảnh chụp Network với nhóm sửa lỗi.

### Bài 13 — Request POST trả CORS error sau khi server xử lý

Một người bấm “Đăng ký học”. Browser gửi POST, server có thể đã lưu, nhưng response cuối thiếu CORS headers nên script nhận `TypeError`.

1. Có thể hiển thị “Đăng ký thất bại, bấm lại ngay” không?
2. Nên thông báo trạng thái nào?
3. Cần kiểm tra ở client/server những gì?
4. Thiết kế retry thế nào để tránh đăng ký trùng?
5. Vì sao một screenshot Console CORS error **không xác nhận** trạng thái nghiệp vụ?

### Bài 14 — Lập ma trận nghiệm thu fallback

Một trang khóa học có ảnh sơ đồ, CSS, font, JavaScript tìm kiếm tức thời, form tìm bài, API bài nổi bật, video và iframe demo.

Hãy lập **ít nhất tám ca test độc lập**, mỗi ca gồm:

- Tài nguyên/công đoạn được mô phỏng lỗi.
- Bằng chứng trong Network/Console/DOM.
- Điều kiện **PASS** cho người dùng.
- Một ca kiểm thử bằng bàn phím hoặc trình đọc màn hình.

Yêu cầu có ít nhất một ca 404, một ca 500, một ca mạng chậm, một ca JavaScript tắt và một ca tài nguyên tải thành công nhưng nội dung vẫn sai ngữ nghĩa.

### Bài 15 — Cách đọc một báo cáo lỗi chưa đủ căn cứ

Báo cáo:

~~~text
Tình trạng: API hỏng, mã lỗi 404.
Bằng chứng: fetch() bị reject với TypeError.
Nguyên nhân: server chắc chắn bị mất.
Fallback: PASS vì có console.error.
Đã sửa: xóa log đỏ khỏi Console.
~~~

Hãy đánh dấu **ít nhất năm nhận định không được chứng minh** và viết lại báo cáo ở trạng thái chưa xác nhận, nêu các bước điều tra tiếp theo và tiêu chí fallback thực.

### Bài 16 — Hoàn thiện trang nền tảng không lệ thuộc JavaScript

Tạo HTML có:

- Doctype, `html lang="vi"`, charset, viewport, title.
- Một `h1`, mô tả bài học và danh sách ít nhất hai liên kết học.
- Ảnh minh họa có mô tả bằng chữ tương đương **bên ngoài ảnh**.
- Form GET có `action`, `name="q"`, `label` và nút submit native.
- Link tới bản chép lời video nằm **ngoài phần tử video**.
- Link mở danh sách nổi bật khi API/JS tăng cường không tải.
- Không có nội dung bắt buộc chỉ nằm trong CSS/JS.

Giải thích những bước kiểm tra để xác nhận: khi CSS lỗi, script lỗi và API lỗi, trang vẫn có thể đọc và thao tác bằng bàn phím; điều kiện server cần có để `href`/`action` thật sự là fallback.

## 30. Đáp án tự đối chiếu

### Bài 1 — Gắn nhãn theo bằng chứng

| Ca | Nhãn chính | Bằng chứng cần xem |
| --- | --- | --- |
| 1 — HTTP 404 của ảnh | **http** | Network request/response, URL đã chọn, server/CDN logs nếu cần. |
| 2 — DNS không phân giải | **network** | Network lỗi kết nối/DNS, điều kiện mạng. |
| 3 — CSP `script-src` chặn | **policy** | Console policy violation, CSP response/header hoặc meta tương ứng. |
| 4 — Module trả HTML | **decode/mime** hoặc **MIME/type** | Network response `Content-Type` và body, Console strict MIME error. |
| 5 — `TypeError` sau khi script chạy | **runtime** | Stack trace, line script, DOM selector. |
| 6 — Ảnh có ý nghĩa không alt | **functional/a11y** | HTML, Accessibility panel, kiểm tra người dùng không thấy ảnh. |
| 7 — Không có handler trên nút | **functional/logic** | DOM, listener/source JS và thao tác thực tế; HTTP 200 không chứng minh nút hoạt động. |

Một tình huống có thể có **nhiều tầng**. Ví dụ DNS fail gây mất ảnh; nếu ảnh đó chứa thông tin duy nhất thì có thêm **tác động nội dung**. Báo cáo nên ghi cả **nguyên nhân kỹ thuật** và **mức ảnh hưởng người dùng**, không ép tất cả vào một nhãn.

### Bài 2 — Báo cáo ảnh lỗi với fallback FAIL

~~~text
ID: HTML-CHART-01
Trang: /lessons/intro
Tài nguyên: /assets/topic-chart.png (image)
Môi trường: Browser/OS/viewport của lần test, cần điền thực tế
Điều kiện: Tắt cache, tải lại trong môi trường thử
Reproduce:
1. Mở /lessons/intro.
2. Kiểm tra Network > Img.
3. Chọn GET /assets/topic-chart.png.
4. Chặn ảnh hoặc quan sát response 404.
5. Đọc nội dung từ HTML không có ảnh.

Observed:
- GET ảnh trả 404 (theo giả định đề bài).
- Alt chỉ ghi "Biểu đồ".
- Không có chữ mô tả chuỗi HTML → DOM → render.
- Người đọc không hiểu ba bước khi ảnh lỗi.

Expected:
- Ảnh tải được, và khi ảnh lỗi vẫn có nội dung mô tả đầy đủ.
User impact: mất nội dung kiến thức trọng tâm.
Fallback: FAIL.
Root cause: thiếu asset tại URL; nguyên nhân triển khai cần xác minh.
Required fix:
- Sửa đường asset và triển khai ảnh đúng.
- Bổ sung mô tả HTML: HTML được phân tích thành DOM,
  rồi cùng style liên quan tạo dữ liệu cho bố trí/hiển thị.
Verification:
- Ảnh thành công khi online.
- Khi chặn ảnh, đoạn mô tả vẫn đọc được.
- Thử bằng bàn phím/screen reader, nội dung có nghĩa.
~~~

Thay mỗi `alt="Biểu đồ"` bằng `alt="HTML → DOM → render"` có thể tốt hơn nhưng vẫn cần xét **độ đầy đủ của quan hệ** và mục đích bài học. Với sơ đồ phức tạp nên có nội dung HTML diễn giải chi tiết.

### Bài 3 — `picture`/lazy/`complete`

1. `src` là URL fallback của `img`; browser có thể chọn `diagram-wide.webp` từ `source[srcset]`.
2. Dùng `img.currentSrc` để biết URL ảnh đang được chọn trong trạng thái hiện tại.
3. `loading="lazy"` có thể trì hoãn yêu cầu cho tới khi ảnh gần viewport. Cần cuộn tới vùng ảnh trước khi kết luận request thiếu.
4. `complete` có thể true sau khi request **thất bại**; không dùng làm bằng chứng thành công duy nhất.
5. Quy trình: xác nhận viewport và kích hoạt lazy → xem `currentSrc` → tìm request trong Network → xem status/MIME/policy/redirect → quan sát load/error hoặc `decode()` khi phù hợp → xác minh `alt`/mô tả dự phòng bằng chữ → thử lại sau sửa.

Không chỉ nhìn filename trong markup rồi đoán server lỗi: **media query và ảnh ứng viên được chọn** có thể khiến request thực khác dự kiến.

### Bài 4 — Resource `error`, runtime và quyền riêng tư

Lỗi tài nguyên như ảnh/script/stylesheet thường **không bubble** tới document theo cơ chế listener bubble mặc định. Dùng capture phase:

~~~javascript
document.addEventListener("error", (event) => {
  const target = event.target;
  if (!(target instanceof Element)) return;

  if (target.matches("img, link, script")) {
    console.warn({
      kind: "resource_error",
      tag: target.tagName.toLowerCase(),
      assetId: target.getAttribute("data-asset-id") || "unknown"
    });
  }
}, true);
~~~

Gắn đủ sớm và nhớ rằng ảnh nền CSS/font/iframe có cơ chế khác. Lỗi runtime nhận qua `window.addEventListener("error", handler)` với `ErrorEvent` khi thích hợp; Promise bị reject có handler/`unhandledrejection` khác. `error` trên `img` không cho mã HTTP; phải kiểm tra Network/server.

Không log toàn bộ `target.src` vì có thể chứa query token, email hoặc mã học viên. Dùng **mã asset logic** hoặc URL đã loại bỏ dữ liệu riêng; thỏa chính sách quyền riêng tư khi đưa telemetry ra ngoài.

### Bài 5 — Fetch HTTP khác network và trạng thái rỗng

Giả sử HTML **đã có** danh sách chính `#available-list`, một vùng tùy chọn `#featured-list` và status `#featured-status`. Code chỉ cập nhật phần tùy chọn:

~~~javascript
const featuredList = document.querySelector("#featured-list");
const status = document.querySelector("#featured-status");

async function showFeatured() {
  if (!featuredList || !status) return;

  status.textContent = "Đang tải bài nổi bật…";

  try {
    const response = await fetch("/api/featured", {
      headers: { "Accept": "application/json" }
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    const data = await response.json();
    if (
      !data ||
      !Array.isArray(data.lessons)
    ) {
      throw new Error("Sai schema bài học.");
    }

    const fragment = document.createDocumentFragment();
    let count = 0;

    for (const item of data.lessons) {
      if (
        !item ||
        typeof item.title !== "string" ||
        typeof item.href !== "string"
      ) {
        continue;
      }

      let href;
      try {
        href = new URL(item.href, location.origin);
      } catch {
        continue;
      }

      if (
        href.origin !== location.origin ||
        !href.pathname.startsWith("/lessons/")
      ) {
        continue;
      }

      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = href.href;
      a.textContent = item.title;
      li.append(a);
      fragment.append(li);
      count++;
    }

    featuredList.replaceChildren(fragment);
    status.textContent = count === 0
      ? "Chưa có bài nổi bật."
      : "Đã tải " + count + " bài nổi bật.";
  } catch (error) {
    console.warn("Featured load failed", error?.name || "unknown");
    status.textContent =
      "Chưa tải được bài nổi bật. " +
      "Bạn vẫn có thể mở các bài học có sẵn.";
  }
}
~~~

Không chạm tới `#available-list`. HTTP 500 được phát hiện ở `!response.ok`; mất mạng/CORS có thể reject; JSON sai/schema sai được xử lý bằng error branch. Kết quả **rỗng hợp lệ** có lời riêng. Dữ liệu người khác trả về được tạo bằng `textContent`, không chèn `innerHTML` không tin cậy.

### Bài 6 — Chữ quan trọng phải nằm trong HTML

Khi CSS lỗi, dòng “Hạn chót: 20:00 ngày 15/03/2027” chỉ có trong pseudo-element `::after` nên **biến mất**. `div.title` chỉ được trang trí chữ lớn, không tự là heading.

Sửa:

~~~html
<main>
  <h1>Nộp bài tập</h1>
  <p>
    Vui lòng hoàn thành bài tập.
  </p>
  <p>
    <strong>Hạn chót:</strong>
    20:00 ngày 15/03/2027
    (giờ Việt Nam, UTC+7).
  </p>
</main>
~~~

Kiểm thử tắt CSS, phóng to chữ, dark mode và trình đọc màn hình: heading, nhãn hạn chót, con số và múi giờ có nghĩa; không chỉ nhìn Elements có DOM node.

### Bài 7 — `noscript` không thay fallback khi script tải lỗi

Khi scripting vẫn bật, `noscript` **không tự xuất hiện chỉ vì `/js/lessons.js` trả 404**. Nút `type="button"` không có handler nên có thể không thực hiện gì.

HTML tự có chức năng:

~~~html
<main>
  <h1>Thư viện bài học HTML</h1>
  <ul>
    <li><a href="/lessons/html">HTML cơ bản</a></li>
    <li><a href="/lessons/forms">Biểu mẫu HTML</a></li>
  </ul>

  <form action="/search" method="get">
    <label for="query-answer">Từ khóa</label>
    <input id="query-answer" name="q" type="search" required>
    <button type="submit">Tìm bài</button>
  </form>

  <p>
    <a href="/lessons/featured">Mở danh sách bài nổi bật</a>
  </p>
</main>
~~~

Nếu cần nút nâng cao “Tải ngay tại đây”, **JavaScript chỉ tạo nút khi nó đã chạy và gắn được handler**; các link và form vẫn có trong nguồn. Máy chủ phải cung cấp route `/search` và các trang đích để fallback thực sự dùng được.

### Bài 8 — Video lỗi và transcript độc lập

Người đọc trong browser đã hỗ trợ `<video>` có thể không thấy nội dung fallback **đặt bên trong video** khi nguồn media lỗi. Sửa:

~~~html
<section aria-labelledby="media-answer">
  <h2 id="media-answer">Video bài học</h2>
  <video controls width="640">
    <source src="/media/lesson.webm" type="video/webm">
    <source src="/media/lesson.mp4" type="video/mp4">
    <track kind="captions"
           src="/captions/lesson-vi.vtt"
           srclang="vi"
           label="Tiếng Việt"
           default>
    <p>Trình duyệt không hỗ trợ phần tử video.</p>
  </video>
  <p>
    <a href="/transcripts/lesson.html">
      Đọc bản chép lời video bài học
    </a>
  </p>
</section>
~~~

Kiểm tra Network `.webm`, `.mp4` và `.vtt`; xem status/MIME/codec/range/CORS/policy tùy nguồn, thử phát/pause/đổi phụ đề bằng thao tác thật. `video.error?.code` là mã thuộc `MediaError`, **không phải HTTP 404**. Chỉ tải metadata được chưa chứng minh video đã phát được hoặc captions có nội dung đúng.

### Bài 9 — Iframe và sự kiện load

Sự kiện `load` trên `iframe` không phải health check đáng tin cho nội dung nhúng, nhất là khi browser áp dụng chính sách chặn frame hoặc điều hướng thất bại. Do SOP, script cha thường **không được đọc DOM iframe cross-origin** qua `contentDocument` để kiểm tra nội dung.

Sửa HTML:

~~~html
<section aria-labelledby="demo-answer-title">
  <h2 id="demo-answer-title">Bản demo biểu mẫu</h2>
  <iframe
    src="https://demos.example.org/html-form"
    title="Thực hành biểu mẫu HTML"
    width="640"
    height="360"
    loading="lazy"></iframe>

  <p>
    Nếu demo không hiển thị,
    <a href="https://demos.example.org/html-form">
      mở bản demo biểu mẫu trên trang riêng
    </a>.
  </p>
  <p>
    Demo gồm một ô nhập có nhãn và nút gửi;
    kiểm tra dữ liệu hợp lệ trước khi xử lý.
  </p>
</section>
~~~

Nếu kiến thức chính nằm trong iframe, cần thêm **hướng dẫn hoặc bản mô tả tương đương trong HTML**, không chỉ một link mà người dùng vẫn có thể không truy cập được. Kiểm tra `frame-src`, `frame-ancestors`, `X-Frame-Options`, sandbox, URL và Network của tài liệu nhúng.

### Bài 10 — Font fallback có thể đạt chức năng

**Ghi lỗi kỹ thuật**: request `/fonts/course.woff2` không tải (loại và status cần xác minh trong Network); có thể là lỗi mức thấp/trung bình nếu nội dung và thao tác cơ bản vẫn đầy đủ. Không tự gán mức độ chỉ dựa vào asset: nếu font icon quan trọng bị mất, tác động có thể cao hơn.

`document.fonts.ready` có thể resolve sau khi các hoạt động tải font đến trạng thái hoàn tất, **kể cả khi một font không thể tải thành công** và browser dùng fallback. Cần xem Network và kiểm tra giao diện thực, không chỉ promise.

Nếu nút chỉ có icon glyph, phải bổ sung **tên/nhãn nhìn thấy** hoặc accessible name thích hợp và fallback hiển thị để người dùng vẫn hiểu hành động. Thử chữ tiếng Việt có đủ dấu, cỡ chữ lớn, line height, nút không cắt chữ/che link, focus vẫn rõ khi font thay thế.

### Bài 11 — Offline, cache và Service Worker

Không thể kết luận Offline bị lỗi. Trang có thể đã **cache** HTML/CSS/ảnh, hoặc Service Worker cung cấp response theo chiến lược offline. Cần xem:

1. **Network**: nguồn response, cache/SW, request nào thực sự được gửi.
2. **Application/Storage → Service Workers**: có SW đang điều khiển trang không?
3. **Cache Storage/HTTP cache** và trạng thái tài nguyên đã lưu khi phù hợp.

`Disable cache` không bảo đảm bỏ qua Service Worker. Để kiểm tra fallback khi asset thực sự không có, hãy chặn URL cụ thể hoặc dùng fixture 404 trong môi trường test, đối chiếu Network và DOM/trải nghiệm sau chặn. Offline kiểm tra **mất kết nối**, không giống HTTP 404 có response, cũng không giống CORS policy chặn quyền đọc một response cross-origin.

### Bài 12 — Ghi lỗi mà không lộ token

URL có query `token=SECRET` và `userId=123`. Ghi nguyên URL vào log có thể tiết lộ thông tin truy cập hoặc định danh. Ghi dạng giảm dữ liệu:

~~~json
{
  "event": "resource_failure",
  "page": "/lessons/html",
  "assetId": "learner-image",
  "resourceType": "image",
  "failureKind": "unknown",
  "fallbackStatus": "NOT_TESTED"
}
~~~

Không có `httpStatus` nếu chỉ thấy `img.onerror`; cần xác minh Network/server để biết thật là 404, CORS, dữ liệu hỏng hay kết nối. Không có log có thể do script logger lỗi, offline hoặc người dùng chặn telemetry, **không chứng minh ảnh thành công**.

Khi chia sẻ ảnh chụp Network/HAR, phải che hoặc loại bỏ `Authorization`, cookie, query có token, dữ liệu response và định danh cá nhân. Không đưa HAR nguyên vẹn của phiên thật lên nơi công khai.

### Bài 13 — CORS error của POST và trạng thái chưa xác định

Không hiển thị chắc chắn “Đăng ký thất bại, bấm lại ngay” nếu client chỉ biết **không đọc được response**. POST có thể đã tạo đăng ký.

Một lời nhắn đúng hơn:

~~~text
Chưa nhận được xác nhận đăng ký.
Hãy kiểm tra trạng thái đăng ký hoặc liên hệ hỗ trợ
trước khi gửi lại yêu cầu.
~~~

Điều tra:

- Network: request có gửi thật không; preflight có không; response cuối, redirect và CORS headers.
- Server: log với request id thích hợp, bản ghi đăng ký có được tạo chưa, đã gửi email xác nhận chưa.
- Trạng thái tài khoản/nghiệp vụ: API tra cứu kết quả không gây thay đổi dữ liệu.
- Mã idempotency: nếu thiết kế nghiệp vụ hỗ trợ, dùng cùng idempotency key cho retry an toàn.
- UI: không xóa dữ liệu biểu mẫu hoặc tự báo thành công/thất bại trái sự thật.

Một screenshot CORS error chỉ chứng minh **browser không cho script đọc response theo chính sách ở thời điểm đó**; nó không cho biết chắc thao tác lưu server đã xảy ra hay chưa.

### Bài 14 — Ma trận nghiệm thu

Một ma trận gồm hơn tám ca:

| Ca độc lập | Bằng chứng kỹ thuật | Tiêu chí PASS người dùng |
| --- | --- | --- |
| 1. Ảnh sơ đồ trả 404 | Network Img 404; DOM img/alt. | Đoạn HTML bên cạnh mô tả đủ quan hệ trong sơ đồ. |
| 2. CSS bị chặn | Network CSS blocked; Computed khác. | Heading/list/form/link vẫn đúng thứ tự và đọc được. |
| 3. Font lỗi | Network font fail, font fallback. | Tiếng Việt đủ dấu; nút không mất tên, không cắt chữ. |
| 4. JS tăng cường trả 404 | Network JS 404; Console. | HTML có danh sách bài và form GET native, không có nút chết. |
| 5. Tắt JavaScript | Browser scripting disabled. | Liên kết, form GET và `details` native (nếu có) còn dùng. |
| 6. API GET trả 500 | Network status 500; `response.ok=false`. | Hiển thị lỗi thật; danh sách chính không mất. |
| 7. API chậm | Network throttling; status pending. | Không báo dữ liệu rỗng trước khi có kết quả; link nền tảng còn. |
| 8. Video source lỗi | Media request/codec; thử play. | Transcript link bên ngoài player mở được. |
| 9. Captions WebVTT lỗi | Track request/kiểm tra cue. | Báo rõ vấn đề và có phương án tiếp cận phù hợp; không coi video play là đủ. |
| 10. Iframe bị CSP/frame policy chặn | Console policy, request iframe. | Có link mở demo riêng và mô tả HTML cần thiết. |
| 11. Resource tải 200 nhưng heading giả `div` | Network success + Elements/Accessibility. | Sửa thành `h1`/`h2` đúng, screen reader nhận heading. |
| 12. Bàn phím/screen reader khi CSS/JS lỗi | Tab/Enter, Accessibility panel và kiểm thử AT. | Có nhãn input, tên link, focus đúng, status không tuyên bố sai. |

Sau mỗi ca, ghi **PASS/FAIL theo nhiệm vụ** và lưu bằng chứng. Thử thêm **ca tổng hợp** mạng chậm + ảnh lỗi + JS lỗi sau khi các ca độc lập đã được phân tích, để phát hiện tương tác giữa lỗi mà không làm mất khả năng quy nguyên nhân.

### Bài 15 — Báo cáo có kết luận không đủ bằng chứng

Các vấn đề:

1. `TypeError` do `fetch()` reject **không chứng minh status HTTP 404**.
2. Khi CORS/network thất bại, script có thể **không đọc được HTTP status nào**.
3. `TypeError` không chứng minh “server chắc chắn bị mất”; có thể là CORS, DNS, TLS, CSP hoặc lỗi khác.
4. `console.error` là **log**, không phải fallback người dùng có thể sử dụng.
5. Xóa thông báo đỏ khỏi Console không sửa nguyên nhân và **không chứng minh chức năng đã hoạt động**.
6. Báo cáo thiếu URL endpoint đã lọc, bước tái hiện, môi trường, Request/Response và tác động.
7. Không nêu quy trình kiểm thử sau sửa.

Bản sửa:

~~~text
STATUS: Cần điều tra
PAGE: /lessons/html
RESOURCE: featured-api (không ghi query/token)
OBSERVED: fetch rejected với TypeError.
HTTP STATUS: Chưa xác nhận.
ROOT CAUSE: Chưa xác nhận.
POSSIBILITIES: Network, CORS hoặc policy khác;
  cần kiểm tra Network, Console và server logs.
USER IMPACT: Bài nổi bật không tải.
FALLBACK: Chưa kiểm thử.
NEXT TEST:
1. Tái hiện trong Network với Preserve log.
2. Ghi Origin/ACAO/redirect/status nếu có.
3. Kiểm tra status UI và link bài học gốc.
4. Tắt CSS/JS và thử bằng bàn phím.
DONE CRITERIA:
- API tải và hiển thị đúng khi online.
- Khi API fail, status nói chưa tải được;
  các bài học nền tảng và liên kết vẫn dùng được.
~~~

### Bài 16 — HTML không lệ thuộc tài nguyên tăng cường

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hướng dẫn học HTML</title>
    <link rel="stylesheet" href="/assets/course.css">
    <script src="/assets/optional-enhancement.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Hướng dẫn học HTML</h1>
      <p>
        Bắt đầu với cấu trúc trang, sau đó thực hành biểu mẫu.
      </p>

      <figure>
        <img src="/assets/course-map.svg"
             alt=""
             width="640"
             height="360">
        <figcaption>
          Lộ trình học: HTML cơ bản → Biểu mẫu HTML →
          Khả năng tiếp cận.
        </figcaption>
      </figure>

      <h2>Bài học</h2>
      <ul>
        <li><a href="/lessons/html">HTML cơ bản</a></li>
        <li><a href="/lessons/forms">Biểu mẫu HTML</a></li>
      </ul>

      <h2>Tìm bài học</h2>
      <form action="/search" method="get">
        <label for="q-answer">Từ khóa</label>
        <input id="q-answer" name="q" type="search" required>
        <button type="submit">Tìm kiếm</button>
      </form>

      <h2>Bài nổi bật</h2>
      <p>
        <a href="/lessons/featured">
          Mở danh sách bài học nổi bật
        </a>
      </p>
      <p id="status-answer" role="status"></p>

      <h2>Video giới thiệu</h2>
      <video controls width="640">
        <source src="/media/intro.mp4" type="video/mp4">
        <p>Trình duyệt không hỗ trợ video HTML.</p>
      </video>
      <p>
        <a href="/transcripts/intro.html">
          Đọc bản chép lời video giới thiệu
        </a>
      </p>
    </main>
  </body>
</html>
~~~

**Khi CSS lỗi:** vẫn có heading, list, form có nhãn, link và nội dung. **Khi script lỗi:** nội dung chính không mất, form GET vẫn dùng; link bài nổi bật là đường dự phòng. **Khi API lỗi:** chỉ tính năng tăng cường bị ảnh hưởng, thông báo trạng thái nên nói đúng lỗi nếu script xử lý được. **Khi ảnh/video lỗi:** caption và bản chép lời bên ngoài còn cung cấp thông tin.

Kiểm tra qua Network từng asset, thử tắt CSS, tắt JS, chặn API, Tab/Enter, screen reader, và kiểm tra link/`action` có thật. Đường dẫn `/search`, `/lessons/...`, `/transcripts/...` cần có server trả nội dung phù hợp; nếu các URL đó 404 thì **chưa đạt fallback**, dù HTML đã viết đúng cấu trúc.

## 31. Checklist nghiệm thu cho một thay đổi sửa lỗi

Sau khi sửa một lỗi tải tài nguyên, người kiểm thử có thể sử dụng checklist dưới đây như **đầu ra của một ca nghiệm thu**, không phải mẫu để đánh dấu tự động:

| Câu hỏi nghiệm thu | PASS khi |
| --- | --- |
| **Đã tái hiện lỗi ban đầu?** | Bằng chứng có URL đã lọc, request/response hoặc policy cụ thể, môi trường và thao tác. |
| **Đã xác định tầng lỗi?** | Network/HTTP/CORS/CSP/MIME/decode/runtime/logic được phân biệt từ bằng chứng. |
| **Đã sửa nguyên nhân?** | Request mới hoặc logic mới hoạt động, không chỉ giấu thông báo Console. |
| **Đã thử trường hợp lỗi tương tự?** | Asset bị chặn/404, API 500 hoặc JS lỗi vẫn có trạng thái đúng. |
| **Nội dung HTML còn ý nghĩa?** | Heading, đoạn văn, danh sách, nhãn, alt và thứ tự đọc còn đúng. |
| **Đường dự phòng hoạt động?** | Link, form, transcript hoặc mô tả dẫn tới thông tin thật, không trả trang lỗi. |
| **Keyboard và trợ năng đạt?** | Tab/Enter/Space và screen reader dùng được cho nhiệm vụ tương ứng. |
| **Trạng thái bất đồng bộ trung thực?** | Loading/empty/error/success/unknown outcome không bị gộp làm một. |
| **Telemetry an toàn?** | Không ghi cookie, token, URL query nhạy cảm hoặc payload người dùng. |
| **Không gây regression?** | Ca tải thành công và ca tải lỗi được chạy lại sau sửa. |

Nếu một mục chưa thử, ghi **NOT_TESTED**; không tự đánh dấu PASS chỉ vì mã có nhánh `catch` hoặc vì nhìn có vẻ ổn trên một trình duyệt.

### Khi nào ghi “đã sửa”?

Một thay đổi nên được xác nhận trên **cả đường thành công lẫn đường thất bại**. Ví dụ:

- Ảnh mới tải được **và** bản mô tả vẫn truyền đủ kiến thức khi chủ động chặn ảnh.
- API nổi bật trả JSON thành công **và** lỗi 500 được báo chính xác, không xóa link bài học gốc.
- Video phát với phụ đề **và** link bản chép lời hoạt động khi nguồn video hỏng.
- Script tăng cường chạy đúng **và** khi chặn script, nút/link/form cơ bản vẫn hoạt động.

Đó là cách để lỗi tài nguyên không biến thành lỗi kiến thức hoặc lỗi tác vụ.

## 32. Nguồn tham khảo kỹ thuật

Những tài liệu dưới đây mô tả API và nguyên tắc được dùng trong bài. Với hành vi phụ thuộc trình duyệt/phiên bản, hãy đối chiếu đặc tả hiện hành và kiểm thử môi trường mục tiêu:

- [WHATWG HTML Standard — Images](https://html.spec.whatwg.org/multipage/images.html): `img`, nguồn ảnh đáp ứng, tải và giải mã hình ảnh.
- [WHATWG HTML Standard — Media elements](https://html.spec.whatwg.org/multipage/media.html): tải nguồn âm thanh/video, trạng thái media và lỗi.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): HTTP fetch, request mode, CORS và cách browser phân phối response.
- [MDN — HTMLImageElement.complete](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/complete): tại sao `complete` có thể true cả khi ảnh lỗi.
- [MDN — HTMLImageElement.currentSrc](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/currentSrc): URL nguồn ảnh được browser chọn.
- [MDN — HTMLImageElement.decode()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/decode): kiểm tra giải mã ảnh với Promise.
- [MDN — Window: error event](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event): phân biệt global runtime error và event từ resource.
- [MDN — Window: unhandledrejection event](https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event): Promise rejection chưa xử lý.
- [MDN — Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch): `response.ok`, HTTP error và request lỗi.
- [MDN — PerformanceResourceTiming](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming): đo thời gian tài nguyên và giới hạn thông tin.
- [MDN — Timing-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Timing-Allow-Origin): quyền công khai dữ liệu Resource Timing cross-origin.
- [MDN — Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API): cách SW can thiệp request và dùng cache.
- [MDN — video element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/video): nguồn media, controls và nội dung fallback.
- [MDN — track element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/track): phụ đề/track bên trong media.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): chặn và hạn chế nguồn tài nguyên.
- [W3C WCAG 2.2 — Non-text Content](https://www.w3.org/TR/WCAG22/#non-text-content): thông tin thay thế nội dung phi văn bản.
- [W3C WCAG 2.2 — Meaningful Sequence](https://www.w3.org/TR/WCAG22/#meaningful-sequence): thứ tự có nghĩa khi trình bày thay đổi.
- [W3C WCAG 2.2 — Status Messages](https://www.w3.org/TR/WCAG22/#status-messages): thông báo trạng thái cho công nghệ hỗ trợ.

**Giới hạn phạm vi:** Bài hướng dẫn đọc bằng chứng và viết fallback cho trang HTML học tập. Các URL `/assets/...`, `/lessons/...`, `/api/...` là minh họa; bài không thực thi request thật, không kiểm thử server nào, không chạy vòng QA học thuật chuyên sâu thay cho STEP 6.

## Ghi nhớ

- **Lỗi tải tài nguyên và lỗi chức năng là hai việc cần kiểm tra riêng.** Ghi lại URL/loại/status nếu có, môi trường, thao tác và bằng chứng; sau đó xác minh người dùng còn hiểu nội dung và hoàn thành tác vụ.
- **Đọc Network + Console + DOM + Accessibility**, không kết luận nguyên nhân chỉ từ một dòng đỏ hoặc một event. HTTP 404, CORS, CSP, MIME, giải mã, runtime và dữ liệu sai có cách điều tra khác nhau.
- `img.complete` **không chứng minh ảnh thành công**; dùng `currentSrc` với `picture/srcset`, xét lazy loading và trạng thái tải. `img.onerror` không cho HTTP status.
- Nhiều resource `error` **không bubble**; có thể lắng nghe trực tiếp hoặc capture phase. `window.error` runtime, `unhandledrejection` và `fetch()` là các đường quan sát khác nhau.
- `fetch()` **không tự reject chỉ vì HTTP 404/500**; kiểm tra `response.ok`, parse/schema và phân biệt **empty**, **error**, **loading** và **unknown outcome**. Đừng retry POST mù sau lỗi CORS.
- **Nội dung chính phải sống trong HTML nguồn:** heading, list, link, form `action`/`method`/`name`/`label`. `noscript` không cứu được mọi trường hợp script tải lỗi; JavaScript chỉ nên tăng cường khả năng đã có.
- **Fallback phải truyền đủ ý nghĩa:** ảnh có alt/mô tả thích hợp, CSS/font lỗi không mất chữ, video có transcript bên ngoài, iframe có link riêng và nội dung thay thế khi cần.
- **Test từng lỗi một**: request blocking/404, 500, mạng chậm, offline, JS/CSS lỗi, lazy load, cache và Service Worker. Thử thêm keyboard/screen reader rồi mới kết luận fallback PASS.
- **Telemetry phải an toàn**: dùng asset ID và route đã lọc; không gửi token, cookie, payload riêng hay URL nhạy cảm. Thiếu log không có nghĩa là thiếu lỗi.
- **Chỉ đóng lỗi sau khi thử lại cả thành công lẫn thất bại.** “Console sạch” không thay thế được nội dung dễ hiểu và đường thao tác thực sự hoạt động.
