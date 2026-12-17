# Thử truyền HTML theo từng đoạn và quan sát parser xử lý bảng, script và tài nguyên đến muộn

Khi tải trang từ mạng, trình duyệt thường không nhận toàn bộ HTML trong một lần. Máy chủ có thể gửi byte theo nhiều đợt, trình duyệt giải mã dần, đưa dữ liệu vào **HTML parser**, tạo DOM và bắt đầu tải các tài nguyên mà nó phát hiện. Nhờ đó, một phần trang có thể dùng được khi phần còn lại vẫn đang đến. Tuy nhiên, bảng có quy tắc tạo cây riêng, script có thể tạm ngừng parser và ảnh tải chậm có thể làm bố cục thay đổi nếu không được dành kích thước.

Trong mô-đun **WEB_HTML**, chương **Mẫu trang và thực hành** sử dụng một thí nghiệm HTTP streaming để quan sát các hiện tượng trên. Mục tiêu không phải đo tốc độ tuyệt đối, mà là **dự đoán và đối chiếu trạng thái DOM, thứ tự thực thi script và thời điểm tài nguyên sẵn sàng**. Kết quả giúp tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và chịu lỗi khi mạng chậm.

## 1. Mục tiêu và mô hình cần hiểu

Sau khi hoàn thành bài, bạn sẽ có thể:

1. Phân biệt **đợt byte mà server ghi** với **token HTML** và **phần tử DOM**. Một đợt có thể kết thúc giữa thẻ hoặc giữa ký tự UTF-8.
2. Giải thích vì sao trình duyệt có thể tự thêm `<tbody>`, chuyển văn bản đặt sai trong bảng ra vị trí khác hoặc tự kết thúc phần tử.
3. Quan sát tác động của script ngoài dạng classic thông thường, `defer` và `async` lên tiến độ parser.
4. Phân biệt `DOMContentLoaded`, `load`, lúc ảnh được yêu cầu tải và lúc ảnh có thể hiển thị.
5. Đo và ghi lại bằng **Network, Elements, Console, Performance** thay vì suy đoán từ mã nguồn.
6. Đề xuất cấu trúc HTML giúp người dùng vẫn đọc được nội dung quan trọng khi script, hình ảnh hoặc đường truyền gặp lỗi.

### Trình tự tổng quát

~~~text
HTTP response đưa byte về theo từng đợt
       |
       v
Giải mã byte (UTF-8) -> tokenizer HTML
       |
       v
Tree builder xử lý token -> DOM hiện có
       |                            |
       |                            +-> Có thể layout/paint nội dung đã sẵn sàng
       v
Phát hiện <script>, <img>, <link> ...
       |
       +-> Tài nguyên được yêu cầu qua mạng
       +-> Một số script có thể ngừng tiến độ HTML parser
       +-> DOM tiếp tục tăng khi có dữ liệu và parser không bị chặn
       v
Kết thúc parse -> các script cần chờ được chạy -> DOMContentLoaded
       |
       v
Tài nguyên thuộc điều kiện tải trang hoàn tất -> load
~~~

Sơ đồ mang tính khái quát: tải tài nguyên, tính layout và thực thi script có thể xen kẽ nhau. Trình duyệt còn có **bộ quét tài nguyên dự đoán (speculative/preload scanner)** để phát hiện URL ở những byte đã tới, kể cả khi parser chính đang chờ script. Do đó, **thứ tự request mạng không nhất thiết bằng thứ tự tạo phần tử DOM**.

## 2. “Theo từng đoạn” là mức nào?

Một số thuật ngữ dễ nhầm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| `response.write(...)` trong ví dụ Node.js | Máy chủ đưa thêm dữ liệu vào luồng phản hồi; thường đẩy dữ liệu ra mà chưa đóng kết nối |
| TCP packet / HTTP/2 frame / HTTP/1.1 chunk | Đơn vị truyền tải do các lớp mạng/giao thức quyết định; không phải ranh giới ngữ nghĩa HTML |
| HTML token | Token như thẻ mở, thẻ đóng, ký tự; được tokenizer sinh ra sau khi giải mã và nhận đủ cú pháp |
| DOM node | Nút mà tree builder đã tạo và gắn vào cây tài liệu |
| Lần vẽ (paint) | Thời điểm trình duyệt trình bày những phần có thể hiển thị; không bảo đảm xảy ra ngay sau mỗi `write` |

Ví dụ, server có thể ghi ba lần:

~~~text
Đợt 1: <p>Chào <
Đợt 2: strong>mọi người</str
Đợt 3: ong></p>
~~~

Trình duyệt vẫn phải xử lý thành một cấu trúc tương đương:

~~~html
<p>Chào <strong>mọi người</strong></p>
~~~

**Ranh giới byte của luồng không tự tạo thẻ, nút hoặc lần vẽ.** Khi một thẻ chưa hoàn chỉnh, tokenizer phải chờ thêm dữ liệu để nhận ra token. Nếu một ký tự UTF-8 nhiều byte bị cắt giữa hai đợt, bộ giải mã streaming thường giữ byte chưa đủ và hoàn thành ký tự khi byte còn lại đến, miễn luồng mã hóa hợp lệ.

Việc server gọi `write` không đảm bảo người dùng thấy một cập nhật tương ứng. Trình duyệt, proxy, cơ chế nén, bộ đệm mạng và lịch vẽ đều có thể gộp hoặc trì hoãn dữ liệu. Để làm thí nghiệm dễ quan sát, ta chủ động đặt khoảng nghỉ đủ rõ và tắt cache trong môi trường thử.

## 3. Chuẩn bị thí nghiệm bằng một máy chủ Node.js nhỏ

**Yêu cầu:** Node.js phiên bản hiện đại hỗ trợ ES modules và `node:timers/promises` (ví dụ Node.js 18 trở lên), một trình duyệt có DevTools và một trình soạn thảo. Thí nghiệm chạy trên `127.0.0.1`, không cần cài gói npm.

Tạo một tệp tên `server.mjs` ở thư mục thực hành của bạn và chép nội dung sau. Máy chủ tạo trực tiếp HTML, JavaScript và SVG, nên không cần tạo thêm tệp tài nguyên. Tất cả nội dung dùng dữ liệu minh họa và chỉ phục vụ trên máy của bạn.

~~~js
import http from "node:http";
import { setTimeout as sleep } from "node:timers/promises";

const HOST = "127.0.0.1";
const PORT = 8080;

function send(res, status, type, content) {
  res.writeHead(status, {
    "Content-Type": type,
    "Cache-Control": "no-store"
  });
  res.end(content);
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://localhost");

  // Một script classic ngoài được cố ý làm chậm.
  if (url.pathname === "/slow.js") {
    await sleep(2600);
    if (res.destroyed) return;

    send(
      res,
      200,
      "text/javascript; charset=utf-8",
      "mark('slow.js chạy; #after-script đã có = ' + " +
        "Boolean(document.getElementById('after-script')));"
    );
    return;
  }

  // Ảnh ngoài được trả về trễ hơn HTML.
  if (url.pathname === "/slow.svg") {
    await sleep(3700);
    if (res.destroyed) return;

    send(
      res,
      200,
      "image/svg+xml",
      '<svg xmlns="http://www.w3.org/2000/svg" ' +
        'width="640" height="320" viewBox="0 0 640 320">' +
        '<rect width="640" height="320" fill="#dbeafe"/>' +
        '<text x="25" y="170" font-size="28">' +
        'Ảnh đã tải xong</text></svg>'
    );
    return;
  }

  if (url.pathname === "/favicon.ico") {
    res.writeHead(204);
    res.end();
    return;
  }

  if (url.pathname !== "/") {
    send(res, 404, "text/plain; charset=utf-8", "Not found");
    return;
  }

  const requested = url.searchParams.get("mode");
  const mode = ["blocking", "defer", "async"].includes(requested)
    ? requested
    : "blocking";
  const scriptAttribute = mode === "blocking" ? "" : " " + mode;

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });

  // ĐỢT A: HTML ban đầu, bảng còn đang mở.
  res.write(`<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử parser theo từng đoạn</title>
  <style>
    body { font: 1rem/1.5 system-ui, sans-serif; margin: 1rem; }
    main { max-width: 44rem; }
    table { width: 100%; border-collapse: collapse; }
    th, td { border: 1px solid #64748b; padding: 0.5rem; }
    pre { white-space: pre-wrap; background: #f1f5f9;
          padding: 1rem; min-height: 6rem; }
    img { display: block; max-width: 100%; height: auto;
          background: #e2e8f0; }
  </style>
</head>
<body>
<main>
  <h1>Quan sát HTML streaming</h1>
  <p id="intro">Nội dung đầu trang đã có trong đợt A.</p>
  <pre id="log" aria-live="polite"></pre>
  <script>
    const started = performance.now();
    function mark(message) {
      const text = Math.round(performance.now() - started) +
        " ms: " + message;
      console.log(text);
      document.getElementById("log").textContent += text + String.fromCharCode(10);
    }
    document.addEventListener("DOMContentLoaded", () => {
      mark("DOMContentLoaded");
    });
    window.addEventListener("load", () => {
      mark("window load");
    });
    mark("Đợt A: script nội tuyến chạy");
  </script>
  <table id="schedule">
    <caption>Lịch học HTML</caption>
    <thead>
      <tr><th scope="col">Giờ</th><th scope="col">Nội dung</th></tr>
    </thead>
    <tr><td>09:00</td><td>HTML cơ bản`);

  console.log("Đã gửi đợt A");
  await sleep(1200);
  if (res.destroyed) return;

  // ĐỢT B: hoàn thành bảng; cố tình đặt text lạc trong table.
  res.write(`
    </td></tr>
    CHỮ LẠC CHỖ TRONG TABLE
    <tr><td>10:00</td><td>Thực hành DOM</td></tr>
  </table>
  <p id="before-script">Đoạn trước script ngoài.</p>
  <script` + scriptAttribute + ` src="/slow.js"></script>`);

  console.log("Đã gửi đợt B; chế độ script: " + mode);
  await sleep(350);
  if (res.destroyed) return;

  // ĐỢT C: byte được gửi dù script blocking còn đang tải.
  res.end(`
  <p id="after-script">Đoạn sau script ngoài.</p>
  <figure>
    <img id="slow-image" src="/slow.svg" width="640" height="320"
         alt="Hình minh họa được tải chậm">
    <figcaption>Ảnh đến muộn nhưng có tỷ lệ 2:1.</figcaption>
  </figure>
  <script>
    mark("Đợt C được parser xử lý");
    mark("Có tbody tự sinh = " +
      Boolean(document.querySelector("#schedule > tbody")));
    document.getElementById("slow-image").addEventListener("load", () => {
      mark("Ảnh slow.svg tải xong");
    });
    document.getElementById("slow-image").addEventListener("error", () => {
      mark("Ảnh slow.svg lỗi");
    });
  </script>
</main>
</body>
</html>`);

  console.log("Đã gửi đợt C và đóng response HTML");
});

server.listen(PORT, HOST, () => {
  console.log("Mở http://" + HOST + ":" + PORT + "/?mode=blocking");
});
~~~

**Cách chạy:**

~~~sh
node server.mjs
~~~

Mở ba URL trong cùng trình duyệt, mỗi lần tải lại từ đầu:

- `http://127.0.0.1:8080/?mode=blocking` — script ngoài dạng classic thông thường.
- `http://127.0.0.1:8080/?mode=defer` — script classic có `defer`.
- `http://127.0.0.1:8080/?mode=async` — script classic có `async`.

Dừng máy chủ bằng **Ctrl+C** trong terminal sau thí nghiệm.

**Chú ý khi đọc mã:** những chỗ có `await sleep(...)` chỉ tạo khoảng chờ minh họa. Thông điệp “Đã gửi đợt A/B/C” xuất hiện trong **terminal của máy chủ**; các thông điệp từ `mark(...)` xuất hiện trong **Console và khối `<pre id="log">` của trang**. Hai loại log phản ánh các thời điểm khác nhau: server đã ghi byte và browser đã phân tích/thực thi chúng.

## 4. Quan sát parser khi bảng đến chưa đủ

Trong đợt A, mã nguồn kết thúc tại:

~~~html
<table id="schedule">
  <caption>Lịch học HTML</caption>
  <thead>
    <tr><th scope="col">Giờ</th><th scope="col">Nội dung</th></tr>
  </thead>
  <tr><td>09:00</td><td>HTML cơ bản
~~~

Khi chưa có đợt B, trình duyệt đã có thể tạo một phần DOM, nhưng **cách vẽ phần bảng chưa hoàn chỉnh phụ thuộc tiến độ layout và chiến lược của trình duyệt**. Không kết luận rằng “không thấy bảng” nghĩa là parser chưa đọc token nào.

HTML tree builder có các trạng thái xử lý đặc biệt cho `table`, `tbody`, `tr` và `td`. Với `<tr>` được đặt trực tiếp dưới `<table>` trong mã nguồn, HTML parser thường tự chèn một phần tử `<tbody>` vào DOM theo thuật toán tạo cây, dù source không hề viết `<tbody>`.

Sau khi trang hoàn tất, mở **Elements** để tìm:

~~~html
<table id="schedule">
  <caption>...</caption>
  <thead>...</thead>
  <tbody>
    <tr>...</tr>
    <tr>...</tr>
  </tbody>
</table>
~~~

Đây là **mô tả cấu trúc** để quan sát, không phải lời khẳng định trình duyệt sẽ giữ nguyên mọi khoảng trắng và nút text như minh họa. `<tbody>` được tạo do quy tắc parser, không phải do JavaScript của bài.

### Văn bản bị đặt sai trong `<table>`

Đợt B cố tình đưa vào chuỗi:

~~~html
CHỮ LẠC CHỖ TRONG TABLE
~~~

nằm giữa hai hàng bảng. Trong HTML, nội dung văn bản không phải khoảng trắng thông thường không hợp lệ tại vị trí đó. Tree builder có cơ chế thường gọi là **foster parenting**: trình duyệt có thể chèn văn bản này **trước bảng** trong DOM thay vì giữ tại đúng vị trí mà người viết đặt trong source.

Sau khi tải xong, hãy quan sát trong tab Elements và so sánh thứ tự của chuỗi “CHỮ LẠC CHỖ TRONG TABLE” với `<table>`. Trên trang thử theo `text/html`, thường bạn sẽ thấy nó ở bên ngoài và trước bảng. Đây là bằng chứng rằng **DOM là kết quả của thuật toán parser, không phải bản sao máy móc của chuỗi HTML gốc**.

Để tránh phụ thuộc vào cơ chế sửa lỗi, viết cấu trúc có ý nghĩa ngay từ đầu:

~~~html
<p>Ghi chú về lịch học.</p>
<table>
  <caption>Lịch học HTML</caption>
  <thead>
    <tr><th scope="col">Giờ</th><th scope="col">Nội dung</th></tr>
  </thead>
  <tbody>
    <tr><td>09:00</td><td>HTML cơ bản</td></tr>
    <tr><td>10:00</td><td>Thực hành DOM</td></tr>
  </tbody>
</table>
~~~

Bảng dùng để mô tả dữ liệu dạng hàng/cột: `<caption>` nói rõ mục đích và `<th scope="col">` xác định tiêu đề cột cho công cụ hỗ trợ. Không đặt đoạn văn tự do trong vùng bảng rồi trông chờ browser chuyển nó ra vị trí phù hợp.

## 5. Script classic thông thường: parser có thể phải đợi

Ở chế độ `blocking`, đợt B kết thúc bằng:

~~~html
<p id="before-script">Đoạn trước script ngoài.</p>
<script src="/slow.js"></script>
~~~

Đợt C được máy chủ ghi sau đó 350 ms; nó chứa phần tử:

~~~html
<p id="after-script">Đoạn sau script ngoài.</p>
~~~

Nhưng script classic ngoài **không có `async` hoặc `defer`** trong mã HTML thường chặn tiến độ của HTML parser tại vị trí script cho đến khi tệp được tải và thực thi (khi không có điều kiện khác thay đổi hành vi). Trong thí nghiệm, `/slow.js` bị trì hoãn 2600 ms trên server, nên **byte của đợt C có thể đã đến** trong lúc parser vẫn chưa tạo `#after-script`.

Script ngoài có câu lệnh:

~~~js
mark(
  "slow.js chạy; #after-script đã có = " +
  Boolean(document.getElementById("after-script"))
);
~~~

Với `blocking`, giá trị thường là **false** khi script chạy: phần tử ở sau script trong source vẫn chưa được HTML parser thêm vào DOM. Trong Console, bạn dự kiến quan sát thứ tự:

~~~text
Đợt A: script nội tuyến chạy
slow.js chạy; #after-script đã có = false
Đợt C được parser xử lý
Có tbody tự sinh = true
DOMContentLoaded
Ảnh slow.svg tải xong
window load
~~~

Số mili giây có thể thay đổi; nếu ảnh đến sớm hoặc bị lỗi, các dòng sự kiện liên quan cũng có thể khác. Điểm mấu chốt là **script ngoài xuất hiện trước log của script nội tuyến trong đợt C**, dù server đã gửi toàn bộ HTML trước khi script ngoài hoàn tất.

### Vì sao request ảnh có thể bắt đầu sớm?

Một số trình duyệt dùng speculative/preload scanner phát hiện `src="/slow.svg"` trong các byte HTML đã nhận và gửi yêu cầu tải ảnh dù parser chính đang dừng tại script. Vì thế, ở Network bạn có thể thấy request ảnh **đã khởi tạo** trước khi `#after-script` có trong DOM. Đây không phải bằng chứng HTML parser đã vượt qua script.

**Tránh kết luận từ một lần thử:** thứ tự request và thời gian vẽ chịu ảnh hưởng bởi browser, lịch tác vụ, cache, băng thông và việc mã HTML đã đến lúc nào.

## 6. So sánh `defer`, `async` và module

Ba URL của thí nghiệm chỉ đổi thuộc tính của script ngoài. HTML và thời gian chờ do server đặt vẫn giống nhau.

| Cách tải script | Ảnh hưởng đến HTML parser | Thời điểm thực thi thường gặp | Quan hệ với `DOMContentLoaded` |
| --- | --- | --- | --- |
| `<script src="/slow.js"></script>` | Script classic thông thường chặn parser tại vị trí gặp thẻ cho đến khi chạy | Khi tệp sẵn sàng, trước khi parser tiếp tục phần HTML sau nó | Parser chưa thể hoàn tất trước khi script chạy |
| `<script defer src="/slow.js"></script>` | Không chặn tiến độ phân tích HTML | Sau khi tài liệu đã được phân tích, trước `DOMContentLoaded`; nhiều script defer thường giữ thứ tự tài liệu | `DOMContentLoaded` chờ deferred scripts tương ứng thực thi |
| `<script async src="/slow.js"></script>` | Không chặn parser trong lúc tải | Khi script sẵn sàng, thứ tự tương đối với parser không được bảo đảm | `DOMContentLoaded` không chờ async script |
| `<script type="module" src="/module.js"></script>` | Module script thường có hành vi trì hoãn thực thi đến sau parse theo mặc định | Sau parse và khi các dependency cần thiết sẵn sàng, theo quy tắc module | `DOMContentLoaded` thường chờ module scripts không async |

Bảng mô tả các trường hợp phổ biến của script **do parser phát hiện trong tài liệu**. Script được chèn động hoặc có thuộc tính/điều kiện khác có thể có hành vi khác. Thí nghiệm trực tiếp này chỉ thử ba dạng classic; không cần biến nó thành một phép đo đầy đủ của module loader.

### Điều mong đợi với `defer`

HTML parser tiếp tục xử lý đợt C dù `/slow.js` chưa tải xong. Vì vậy, log `Đợt C được parser xử lý` thường xuất hiện **trước** `slow.js chạy`. Tuy nhiên `DOMContentLoaded` phải đợi script defer hoàn thành.

~~~text
Đợt A: script nội tuyến chạy
Đợt C được parser xử lý
Có tbody tự sinh = true
slow.js chạy; #after-script đã có = true
DOMContentLoaded
...
~~~

### Điều mong đợi với `async`

Parser cũng có thể tiếp tục đợt C. Script ngoài thực thi khi tải xong, nhưng `DOMContentLoaded` **không chờ** nó. Với độ trễ đã thiết kế, bạn thường quan sát:

~~~text
Đợt A: script nội tuyến chạy
Đợt C được parser xử lý
Có tbody tự sinh = true
DOMContentLoaded
slow.js chạy; #after-script đã có = true
...
~~~

Đây là **thứ tự dự kiến theo độ trễ của ví dụ**, không phải quy tắc rằng mọi async script luôn chạy sau `DOMContentLoaded`. Nếu async script về rất nhanh, nó có thể chạy khi parser chưa hoàn tất. Dùng `defer` hoặc module không async cho mã cần DOM đã phân tích xong theo thứ tự thích hợp; dùng `async` cho mã độc lập và không giả định thứ tự DOM hay thứ tự các script khác.

### CSS có thể tác động đến việc chạy script

Ví dụ để dễ so sánh chỉ dùng CSS nội tuyến. Trong trang thật, một stylesheet đã gặp trước script nhưng chưa tải xong có thể khiến việc thực thi một script parser-blocking phải chờ stylesheet tương ứng, do script có thể đọc style đã được tính. Đừng quy mọi khoảng dừng tại script cho **riêng** thời gian tải JavaScript mà không nhìn waterfall của CSS.

## 7. `DOMContentLoaded`, `load` và ảnh đến muộn

Ba mốc này có ý nghĩa khác nhau:

1. **Tài liệu đang được phân tích:** parser đã có thể tạo DOM cho phần HTML đến đủ sớm. Một nút có thể đã tồn tại trước `DOMContentLoaded`.
2. **`DOMContentLoaded`:** được phát khi tài liệu ban đầu đã được phân tích xong và các deferred/module scripts cần chờ đã thực thi. Sự kiện này không chờ ảnh hoàn tất theo cách `window.load` thường làm.
3. **`window.load`:** được phát sau khi tài liệu và những tài nguyên liên quan thuộc điều kiện tải trang, như ảnh thông thường và một số script, đã hoàn tất tải hoặc thất bại. Một số tài nguyên tải lười và các hoạt động tiếp tục về sau không nhất thiết nằm trong điều kiện này.

Trong thí nghiệm, `slow.svg` cố tình đến muộn; ảnh có:

~~~html
<img src="/slow.svg"
     width="640"
     height="320"
     alt="Hình minh họa được tải chậm">
~~~

Hai thuộc tính `width`/`height` cho phép trình duyệt dự trù tỷ lệ **2:1**. CSS `max-width:100%; height:auto` giúp ảnh co giãn theo chiều rộng mà vẫn giữ tỷ lệ. Nhờ vậy, đoạn văn ở dưới không phải đột ngột bị đẩy xuống khi ảnh xuất hiện. Nếu bỏ cả hai kích thước và không đặt vùng `aspect-ratio` phù hợp, trang có thể gặp **layout shift**.

`alt` truyền đạt ý nghĩa khi hình ảnh không hiển thị và hỗ trợ công cụ đọc màn hình. Nếu tài nguyên ảnh thất bại, tiêu đề, bảng lịch học và mô tả vẫn tồn tại ở dạng văn bản. Trang HTML có thể dùng được trước khi `load` xảy ra — đó là một lý do nên giữ thông tin chính ngoài ảnh và ngoài script.

### Thời điểm tải không đồng nghĩa thời điểm paint

Một sự kiện `load` của ảnh cho biết trình duyệt đã có tài nguyên theo điều kiện của sự kiện đó, nhưng không chứng minh khung hình đã được vẽ ngay lập tức. Trình duyệt còn thực hiện giải mã ảnh và bố trí lịch vẽ. Khi cần phân tích thời điểm hiển thị trực quan, dùng Performance và các chỉ số phù hợp, không suy từ một log đơn lẻ.

## 8. Công cụ quan sát và bảng ghi kết quả

Trước mỗi lần mở URL thí nghiệm:

1. Mở **DevTools → Network**, bật **Preserve log** và **Disable cache** nếu có.
2. Tải `/?mode=blocking` rồi thử `/?mode=defer`, `/?mode=async`. Dùng nút tải lại để bắt đầu một lần đo mới; mỗi lần mở URL đã phục vụ phải tạo lại timeline.
3. Nhìn cột **Waterfall/Timing** của request tài liệu HTML, `slow.js` và `slow.svg`. Ghi rõ thời điểm request bắt đầu/kết thúc, nhưng không coi chúng là thời điểm DOM node được tạo.
4. Trong **Console** và `<pre id="log">`, ghi thứ tự `mark(...)`, `DOMContentLoaded`, ảnh và `load`.
5. Trong **Elements**, xác minh `<tbody>` xuất hiện dù source không viết, vị trí của chuỗi “CHỮ LẠC CHỖ TRONG TABLE” và sự tồn tại của `#after-script`.
6. Dùng **Sources/Debugger** hoặc đặt breakpoint tại script ngoài nếu muốn quan sát DOM ngay lúc parser đang chờ/chạy script; lưu ý breakpoint tự làm thay đổi thời gian.
7. Trong **Performance**, ghi một lần tải và so sánh thời gian thực thi script, parser, layout và paint. Nếu kiểm tra layout shift, thử bỏ kích thước ảnh ở môi trường thực hành rồi đối chiếu.

Bảng mẫu để tự điền từ thực nghiệm:

| Mục quan sát | `blocking` | `defer` | `async` |
| --- | --- | --- | --- |
| `#after-script` đã có khi `slow.js` chạy? | Dự kiến chưa | Dự kiến có | Thường có với độ trễ này |
| Script inline của đợt C chạy trước `slow.js`? | Không | Có | Thường có |
| `DOMContentLoaded` chờ `slow.js`? | Gián tiếp, vì parser phải tiếp tục | Có | Không |
| DOM có `<tbody>` tự thêm? | Có | Có | Có |
| Văn bản lạc trong table được chuyển khỏi table? | Theo HTML parser | Theo HTML parser | Theo HTML parser |
| `load` xảy ra trước hay sau ảnh thường? | Thường sau khi ảnh kết thúc tải/lỗi | Tương tự | Tương tự |

Trong lần chạy thực tế, nếu thứ tự khác các từ “dự kiến”, hãy ghi chính xác kết quả rồi phân tích nguyên nhân: độ trễ thực, kết nối, cache, preload scanner, thời điểm server gửi và lịch thực thi của browser. Một thí nghiệm có giá trị khi **kết luận dựa trên quan sát**, không phải ép log khớp bảng.

### Tách nguồn HTML, DOM và request để tránh nhầm

| Nơi xem | Bạn học được điều gì? | Giới hạn |
| --- | --- | --- |
| **View Source / Network → Response** | Chuỗi HTML do server gửi, gồm cả lỗi đặt text trong bảng | Không thể hiện chính xác cây DOM mà parser đã sửa |
| **Elements** | DOM hiện tại, gồm `<tbody>` tự chèn và text bị chuyển vị trí | Có thể đã bị JavaScript chỉnh sửa sau khi parse |
| **Network** | Request, header, thời gian tài nguyên, trạng thái HTTP | Không trực tiếp chứng minh lúc nào phần tử được tạo/paint |
| **Console** | Log do script phát khi chạy, lỗi JavaScript, `document.readyState` | Log phụ thuộc vị trí mã chạy và có thể bị mất khi điều hướng |
| **Performance** | Mốc parse, script, layout, paint và dịch chuyển bố cục trong phiên đo | Ghi hình và profiling có thể ảnh hưởng một phần thời gian |

## 9. Đặt nội dung vào đúng chỗ để trang chịu lỗi tốt hơn

Thí nghiệm cố tình làm sai cấu trúc bảng và trì hoãn script để quan sát. Trong sản phẩm thật, nên thiết kế ngược lại:

- **Tạo bảng hoàn chỉnh và đúng ngữ nghĩa:** `caption`, `thead`, `tbody`, các tiêu đề `th` và dữ liệu `td` được lồng đúng. Đừng dựa vào foster parenting để sửa thông tin.
- **Giữ nội dung cốt lõi trong HTML ban đầu:** tiêu đề, mô tả, liên kết và thông tin hành động quan trọng nên đọc được trước khi JavaScript tải về.
- **Đưa script cần DOM vào `defer` hoặc module thích hợp:** giảm tình huống parser phải dừng tại script classic ngoài. Chỉ dùng `async` khi không phụ thuộc thứ tự thực thi hay sự có mặt của những nút phía sau.
- **Đặt kích thước hoặc tỷ lệ cho ảnh và media:** tránh nội dung phía dưới đổi vị trí khi tài nguyên hoàn tất.
- **Có trạng thái khi tài nguyên thất bại:** cung cấp `alt` cho ảnh có ý nghĩa, thông báo lỗi/tải lại phù hợp cho dữ liệu API và liên kết dự phòng.
- **Đừng giả định một lần `write` tạo một lần paint:** ưu tiên chia luồng HTML tại các đoạn đã có cấu trúc đủ để đọc, giúp người dùng nhận thông tin sớm mà không làm cú pháp khó theo dõi.
- **Không dùng `document.write()` để “bổ sung” HTML động:** hành vi phụ thuộc thời điểm parser; sau khi trang tải, nó có thể gây thay thế tài liệu hoặc làm mất trạng thái. Tạo nút bằng API DOM và dùng `textContent` cho văn bản không tin cậy.
- **Kiểm tra script và CSS được tải từ nguồn tin cậy:** luồng HTML không thay thế ranh giới bảo mật. Dữ liệu động đưa vào HTML vẫn phải escape/sanitize theo ngữ cảnh.

Một cách dựng phần đầu đơn giản, bền vững:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Lịch học</title>
  <script src="/app.js" defer></script>
</head>
<body>
  <main>
    <h1>Lịch học tuần này</h1>
    <table>
      <caption>Ca học tại thư viện</caption>
      <thead>
        <tr><th scope="col">Giờ</th><th scope="col">Nội dung</th></tr>
      </thead>
      <tbody>
        <tr><td>09:00</td><td>HTML cơ bản</td></tr>
      </tbody>
    </table>
    <p>Liên hệ thư viện nếu bạn cần hỗ trợ.</p>
    <a href="/lien-he">Xem thông tin liên hệ</a>
  </main>
</body>
</html>
~~~

Ngay cả khi `/app.js` không tải, lịch học và liên kết vẫn nằm trong HTML. Đây là **progressive enhancement**: script thêm hành vi, còn thông tin quan trọng có sẵn trong tài liệu.

## 10. Bài thực hành mở rộng: thay một biến mỗi lần

Thực hiện lần lượt trên mã `server.mjs` ở **môi trường thử**. Sau mỗi thay đổi, tải lại và ghi kết quả; không dùng dữ liệu cá nhân hay request thực tới hệ thống sản xuất.

### Thí nghiệm A — ranh giới đợt HTML cắt giữa thẻ

Thay điểm kết thúc đợt A để dữ liệu dừng giữa `<str` và phần `ong>` của một thẻ `strong`. Đợt B gửi phần còn lại. Dự đoán HTML parser sẽ tạo `<strong>` hoàn chỉnh hay hai chuỗi văn bản riêng? Quan sát Elements và so sánh với nguồn đã ghép đủ.

**Tự đối chiếu:** parser nhận luồng byte liên tục; ranh giới `res.write` không chia cú pháp thẻ. Khi toàn bộ token có mặt và hợp lệ, kết quả tương đương gửi cùng nội dung trong một đợt.

### Thí nghiệm B — sửa bảng sai cấu trúc

Chuyển dòng “CHỮ LẠC CHỖ TRONG TABLE” thành một `<p>` nằm **trước** `<table>`, đồng thời thêm `<tbody>` tường minh quanh các hàng. So sánh source và DOM. Còn xuất hiện text bị “chuyển chỗ” do parser không?

**Tự đối chiếu:** khi phần tử và văn bản đã đặt đúng ngữ cảnh, trình duyệt không cần áp dụng foster parenting cho văn bản đó. Với `tbody` tường minh, cây DOM phản ánh rõ hơn ý định tác giả.

### Thí nghiệm C — thử sự cố script

Sửa đường dẫn script thành `/khong-ton-tai.js` để nhận 404. Quan sát Console, Network và xem nội dung sau script có còn xuất hiện không.

**Tự đối chiếu:** một script classic bị tải lỗi có thể khiến parser chờ đến khi quá trình tải **thất bại** rồi tiếp tục; HTML phía sau vẫn có thể được phân tích. Tuy nhiên trong ví dụ này, đợt C có script inline gọi `mark(...)` do đợt A định nghĩa, nên vẫn hoạt động. Nếu mã nguồn thực phụ thuộc hàm từ script thất bại, phần giao diện cần xử lý lỗi để không mất chức năng. Sự kiện `load` của trang không bảo đảm mọi script tải thành công.

### Thí nghiệm D — thử ảnh đến muộn

Tạm thay `/slow.svg` bằng `/khong-co-anh.svg`; quan sát khối ảnh và văn bản thay thế. Sau đó bỏ `width`/`height` của ảnh trong một lần đo khác, xem phần tử ở dưới có bị dịch chuyển đáng kể khi ảnh thực tải xong không.

**Tự đối chiếu:** ảnh có `alt` và tỷ lệ được khai báo giúp giữ ý nghĩa và không gian khi mạng chậm/lỗi. Không dùng kết quả một trình duyệt duy nhất để khẳng định mọi giao diện đều có mức dịch chuyển giống nhau.

### Thí nghiệm E — script, CSS và mốc sự kiện

Thử đổi script sang `defer` rồi `async`; quan sát giá trị `#after-script` khi script ngoài chạy và thứ tự `DOMContentLoaded`. Ghi chú vì sao kết luận “`async` luôn chạy sau `DOMContentLoaded`” là sai, ngay cả khi nó xảy ra trong các lần thử này.

**Tự đối chiếu:** `async` không chờ parse xong và `DOMContentLoaded` không chờ `async`; thứ tự phụ thuộc thời gian tải và thời điểm parser xử lý. `defer` dùng cho classic external script có thứ tự xử lý sau parse trước `DOMContentLoaded`.

## 11. Câu hỏi tự đánh giá

1. Nếu `res.write` dừng sau ký tự `<`, trình duyệt có lập tức tạo một phần tử mới không? Vì sao?
2. Tại sao Elements có `<tbody>` dù HTML nguồn chỉ có `<table><tr>...`?
3. Khi script ngoài chưa tải xong, có thể thấy request ảnh phía sau script trong Network không? Điều đó chứng minh gì và **không** chứng minh gì?
4. Vì sao `DOMContentLoaded` không phải thời điểm mọi ảnh đã sẵn sàng?
5. Nếu `slow.js` trả 404, HTML phía sau có còn được parser xử lý không? Phần nào của ứng dụng có thể vẫn thất bại?
6. Nếu cần một bảng lịch đọc được trên mạng rất chậm, bạn sẽ đặt thành phần nào trong HTML đầu tiên và tài nguyên nào nên là phần nâng cao?

**Đáp án tóm tắt:** (1) Chưa; tokenizer cần thêm dữ liệu để xác định thẻ. (2) HTML tree builder có thể tự chèn `tbody` theo quy tắc bảng. (3) Có thể do speculative scanner; nó không có nghĩa DOM phía sau script đã được tạo. (4) Parser hoàn tất và deferred script xong không đồng nghĩa ảnh tải xong. (5) Có thể, parser tiếp tục sau khi tải script thất bại; mã phụ thuộc script đó có thể lỗi. (6) Đưa tiêu đề, bảng có caption/headers, nội dung chính và liên kết vào HTML ngay từ đầu; dùng script không chặn parse khi phù hợp, kích thước ảnh rõ ràng và fallback khi tài nguyên lỗi.

## Ghi nhớ

HTML streaming là **một luồng byte được phân tích dần**, không phải tập các mảnh DOM do server quyết định sẵn. HTML parser có quy tắc sửa cấu trúc đặc biệt cho bảng; classic script có thể khiến parser phải đợi; `defer` và `async` thay đổi cách script tương tác với parse và `DOMContentLoaded`. Tài nguyên ảnh đến muộn không nên làm mất ý nghĩa hoặc thay đổi vị trí nội dung chính. Hãy đối chiếu **source, DOM, Network và mốc sự kiện** trong cùng một lần tải để hiểu điều đã xảy ra và xây dựng trang HTML có thể sử dụng khi tài nguyên đến chậm hoặc thất bại.
