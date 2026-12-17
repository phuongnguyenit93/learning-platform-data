# async và việc không dựa vào thứ tự giữa các script độc lập

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích thuộc tính `async` trên phần tử `<script>` và lý do **thứ tự các thẻ script trong HTML không phải thứ tự chạy được bảo đảm** đối với các script async.
2. Phân biệt **thời điểm tải xong**, **thời điểm thực thi**, **thời điểm HTML parser dựng được phần tử** và các mốc `DOMContentLoaded`/`load`.
3. Lựa chọn đúng giữa script classic thông thường, `async`, `defer`, module mặc định và module có `async`.
4. Nhận diện hai script có **phụ thuộc ngầm** qua biến toàn cục, trạng thái DOM, side effect hoặc thứ tự gắn listener; không coi chúng độc lập chỉ vì nằm ở hai tệp.
5. Thiết kế script độc lập, tự kiểm tra phần tử cần dùng, có dữ liệu dự phòng và không làm hỏng chức năng chính nếu tải chậm hoặc lỗi.
6. Xử lý an toàn tình huống async script chạy **trước hoặc sau** `DOMContentLoaded`.
7. Chọn cách giải quyết phụ thuộc tường minh: `defer` có thứ tự cho classic external scripts phù hợp, `import` của ES modules, hoặc một quy trình khởi tạo có thứ tự được kiểm soát.
8. Kiểm thử thứ tự tải/thực thi với DevTools Network, Console, Network throttling và mô phỏng script bị chặn.
9. Tạo trang HTML đúng ngữ nghĩa, dễ tiếp cận; tiêu đề, liên kết, biểu mẫu và nội dung quan trọng vẫn hoạt động khi JavaScript không đến được.

Đây là bài trong chương **CSS và JavaScript trong HTML** của module **WEB_HTML**. Mục tiêu chung của module là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn dùng được khi mạng chậm hoặc gặp lỗi. `async` là một ví dụ rõ ràng về việc tải tài nguyên và trình tự thực thi ảnh hưởng trực tiếp đến trải nghiệm người dùng.

## 1. Vấn đề: hai thẻ script không phải lúc nào cũng chạy từ trên xuống dưới

Giả sử có HTML:

~~~html
<head>
  <script src="/js/feature-a.js" async></script>
  <script src="/js/feature-b.js" async></script>
</head>
~~~

Nhìn mã nguồn, `feature-a.js` được viết trước `feature-b.js`. Tuy nhiên, với **classic external scripts có `async`**, trình duyệt không phải chờ script A tải xong rồi mới thực thi script B.

Nếu mạng và cache khiến B sẵn sàng sớm hơn, **B có thể thực thi trước A**.

~~~text
Thứ tự trong HTML:
    feature-a.js
    feature-b.js

Một lần tải có thể xảy ra:
    0 ms: HTML parser gặp A; bắt đầu tải A
    1 ms: HTML parser gặp B; bắt đầu tải B
   25 ms: B tải xong -> B được thực thi
   80 ms: A tải xong -> A được thực thi

Thứ tự thực thi của lần này:
    B -> A
~~~

Các mốc thời gian **chỉ minh họa**. Một lần tải khác có thể là A rồi B. Cache, độ lớn tệp, kết nối, mức ưu tiên mạng và điều kiện thực thi đều có thể làm kết quả thay đổi.

**Nguyên tắc quan trọng:** Nếu **B chỉ hoạt động khi A chạy trước**, thì A và B **không độc lập** và không nên được tổ chức thành hai script async không có cơ chế quản lý phụ thuộc.

### “Độc lập” nghĩa là gì?

Hai script thực sự độc lập khi việc hoàn thành chức năng của từng script **không đòi hỏi** script còn lại:

- Đã khai báo một biến/hàm toàn cục.
- Đã tải thư viện hoặc cấu hình.
- Đã sửa một vùng DOM dùng chung.
- Đã đăng ký một custom element hoặc event handler cần thiết.
- Đã khởi tạo một dịch vụ, API client hay dữ liệu.
- Đã chạy trước hoặc sau trong một thứ tự nhất định.

Ví dụ: một script thêm tiện ích sao chép mã, script khác thống kê lượt xem **có thể** độc lập, nếu mỗi script tự khởi tạo và thất bại của tiện ích này không ảnh hưởng tiện ích kia. Nhưng nếu script thống kê cần một ID do script sao chép mã đặt vào `window` thì chúng không còn độc lập.

## 2. `async` là thuộc tính gì?

Trong HTML:

~~~html
<script src="/js/optional-help.js" async></script>
~~~

Thuộc tính `async` là **Boolean attribute**. Với một classic script lấy từ tệp ngoài:

1. Trình duyệt có thể **tải script song song** trong khi vẫn tiếp tục phân tích HTML.
2. Khi script đã sẵn sàng, nó được thực thi tại thời điểm thích hợp **mà không chờ các async script đứng trước trong HTML**.
3. Script **không đợi toàn bộ tài liệu parse xong** chỉ vì có `async`.
4. Việc tải các tệp async thường **không chặn HTML parser phải chờ tải xong**, khác với parser-blocking classic script thông thường.
5. **Thứ tự thực thi giữa những async script độc lập không được bảo đảm theo thứ tự thẻ**.

Mô hình rút gọn:

~~~text
HTML parser: ──────── gặp <script A async> ── tiếp tục parse ───
                            |                         |
                            v                         v
Tải A:                   [ bắt đầu tải ... kết thúc ]
                                                    |
                                                    v
Thực thi A:                                         [ chạy ]

Tải B:             [ bắt đầu ... kết thúc ]
                                        |
                                        v
Thực thi B:                             [ chạy ]
~~~

Không có nghĩa script chạy hoàn toàn “song song” trên nhiều luồng JavaScript. **Tải tài nguyên có thể song song**, còn việc thực thi JavaScript trong cùng ngữ cảnh trang thường diễn ra theo cơ chế lập lịch và quy tắc run-to-completion của môi trường. Một script đang chạy vẫn có thể chiếm main thread và làm chậm tương tác.

### So sánh với classic script không có async/defer

~~~html
<script src="/js/legacy-dependency.js"></script>
~~~

Một **parser-inserted classic external script** không có `async` hoặc `defer` thường làm HTML parser **chờ lấy và thực thi script** tại vị trí script trước khi tiếp tục phân tích phần HTML tiếp theo.

Điều này có thể bảo đảm một số thứ tự cần thiết, nhưng cũng **làm chậm việc parse và hiển thị nội dung phía sau**.

### Ví dụ vì sao async có ích

Một trang nội dung đã có HTML:

~~~html
<main>
  <h1>Hướng dẫn HTML</h1>
  <p>Người học có thể đọc bài ngay mà không cần script phụ.</p>
  <a href="/lessons/intro">Mở bài học</a>
</main>
<script src="/js/optional-telemetry.js" async></script>
~~~

Nếu telemetry là một **tính năng bổ sung không bắt buộc**, việc cho script tải không chặn parser thường hợp lý hơn đặt một script chặn parser giữa đầu trang. Người đọc vẫn có nội dung và liên kết native ngay cả khi script phụ tải lỗi.

## 3. “Đã tải xong” khác “đã thực thi” và “đã dựng DOM”

Khi debug async, cần phân biệt ít nhất bốn sự kiện:

| Mốc | Câu hỏi cần trả lời |
| --- | --- |
| **HTML parser gặp thẻ** | Trình duyệt đã nhìn thấy yêu cầu tải script chưa? |
| **Resource fetched** | Tệp JavaScript đã được lấy về thành công chưa? |
| **Script evaluated/executed** | Mã đã được thực thi thành công hay phát sinh lỗi? |
| **Element parsed/DOM available** | Phần tử mà script muốn truy vấn đã tồn tại trong DOM chưa? |

Đoạn mã minh họa:

~~~html
<head>
  <script src="/js/setup-panel.js" async></script>
</head>
<body>
  <main>
    <h1>Đọc tài liệu</h1>
    <div id="panel">Nội dung dự phòng.</div>
  </main>
</body>
~~~

Nếu `setup-panel.js` tải rất nhanh từ cache và chạy khi HTML parser **chưa tạo ra** `div#panel`, kết quả:

~~~js
const panel = document.getElementById("panel");
console.log(panel); // Có thể là null.
~~~

Lỗi này không nhất thiết do script đứng sai thứ tự so với script khác. Nó có thể là **phụ thuộc vào tiến độ phân tích HTML**.

Ngược lại, với mạng chậm, script có thể đến sau khi `div#panel` đã tồn tại và đoạn code “vô tình chạy được”. Chính sự thay đổi kết quả giữa lần tải nhanh và chậm khiến lỗi khó phát hiện.

### Không dùng mạng nhanh làm bằng chứng script đúng

Nếu một đoạn mã chỉ chạy đúng khi được cache hoặc tải chậm theo một cách nhất định, nó **chưa được thiết kế an toàn cho async**.

Hãy kiểm tra rõ:

1. Script có phụ thuộc một **script khác** hay không?
2. Script có phụ thuộc **node DOM ở phía sau thẻ script** hay không?
3. Script có phụ thuộc dữ liệu API, fonts hay ảnh đã hoàn tất tải hay không?
4. Nếu điều kiện chưa đạt, có đường khởi tạo an toàn không?

## 4. Bảng so sánh classic script, async, defer và module

| Cách khai báo | Quan hệ với việc parse HTML | Thứ tự chạy giữa nhiều script cùng loại | Khi thường phù hợp |
| --- | --- | --- | --- |
| `<script src="a.js"></script>` | Classic external script parser-inserted thường **chặn parser** tại vị trí thẻ để lấy và chạy. | Thứ tự HTML có ý nghĩa theo xử lý parser thông thường. | Mã cũ cần thứ tự tại vị trí parse; cân nhắc hiệu năng. |
| `<script src="a.js" async></script>` | Tải không buộc parser chờ; script chạy khi sẵn sàng, có thể trước khi parse xong. | **Không bảo đảm** theo thứ tự HTML. | Script độc lập, không phụ thuộc DOM chưa parse hoặc script khác. |
| `<script src="a.js" defer></script>` | Tải trong lúc parse; thực thi **sau khi tài liệu đã được parse**. | Với các **classic external scripts được parser chèn** có defer, thường giữ thứ tự HTML. | Một nhóm script classic có phụ thuộc cần thứ tự, hoặc cần DOM đã parse. |
| `<script type="module" src="a.js"></script>` | Module thông thường có hành vi hoãn thực thi theo quy tắc module. | Phụ thuộc được diễn đạt bằng import graph; không nên suy từ hai tệp độc lập. | Ứng dụng có ES modules và import/export rõ ràng. |
| `<script type="module" src="a.js" async></script>` | Module async có thể thực thi khi graph phụ thuộc sẵn sàng, không đợi quy trình hoãn mặc định. | Không bảo đảm thứ tự với module async độc lập khác. | Graph module độc lập, không cần thứ tự theo HTML. |

Bảng này tập trung vào **những script khai báo trong HTML do parser gặp khi đọc tài liệu**. Script được tạo động bằng JavaScript có các quy tắc lịch thực thi riêng, xem phần 12.

### `defer` là lựa chọn khác `async` về ý nghĩa

~~~html
<head>
  <script src="/js/library.js" defer></script>
  <script src="/js/app.js" defer></script>
</head>
~~~

Trong trường hợp **classic external scripts parser-inserted**, `defer` cho phép hai tệp tải trong lúc HTML tiếp tục được parse nhưng **thực thi theo thứ tự các thẻ defer**. Nếu `app.js` cần API được khai báo trong `library.js`, đây là một phương án có thể phù hợp.

Tuy nhiên, chính phụ thuộc đó nên được tài liệu hóa rõ và có kiểm tra lỗi. Khi dùng **ES modules**, một câu `import` minh bạch thường là giải pháp dễ bảo trì hơn.

### Không mặc định mọi kiểu defer đều như nhau

- `defer` trên **classic external script** có hiệu lực theo mô hình trên.
- `defer` trên **classic inline script không có src** không tạo ý nghĩa hoãn thực thi tương đương.
- Module script thông thường có cơ chế thực thi được hoãn theo mặc định; `defer` không cần để tạo hiệu ứng đó.
- Khi cả `async` và `defer` cùng có mặt trên một classic external script, **async thường được ưu tiên** nếu môi trường hỗ trợ async.

Mục tiêu là **chọn cơ chế đúng**, không phải gắn cả hai thuộc tính “cho chắc”.

## 5. Thế nào là hai script thực sự độc lập?

Xét hai tính năng của một trang hướng dẫn:

1. **Gắn nhãn đã đọc** cho một mục khi người dùng nhấn nút.
2. **Đọc và hiển thị thời gian tải tài liệu** phục vụ chẩn đoán bổ sung.

Nếu script A chỉ thao tác phần tử riêng của nó, script B chỉ thao tác phần tử riêng của nó và **không cùng ghi/đọc trạng thái dùng chung**, chúng có thể được viết độc lập.

Ví dụ:

~~~html
<section aria-labelledby="lesson-state-title">
  <h2 id="lesson-state-title">Trạng thái bài học</h2>
  <button type="button" id="mark-read">Đánh dấu đã đọc</button>
  <p id="read-status">Chưa đánh dấu.</p>
</section>

<section aria-labelledby="diagnostics-title">
  <h2 id="diagnostics-title">Chẩn đoán bổ sung</h2>
  <p id="diagnostics-status">Không có kết quả chẩn đoán.</p>
</section>

<script src="/js/mark-read.js" async></script>
<script src="/js/page-diagnostics.js" async></script>
~~~

Hai tệp được thiết kế **không chia sẻ biến toàn cục, không gọi hàm của nhau**:

~~~js
// mark-read.js
function setupMarkRead() {
  const button = document.getElementById("mark-read");
  const status = document.getElementById("read-status");
  if (!button || !status) return;

  button.addEventListener("click", () => {
    status.textContent = "Đã đánh dấu trong giao diện.";
  });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupMarkRead, {
    once: true
  });
} else {
  setupMarkRead();
}
~~~

~~~js
// page-diagnostics.js
function setupDiagnostics() {
  const status = document.getElementById("diagnostics-status");
  if (!status) return;

  const nav = performance.getEntriesByType("navigation")[0];
  status.textContent = nav
    ? "Đã lấy được thông tin điều hướng của trang."
    : "Trình duyệt chưa cung cấp dữ liệu điều hướng.";
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupDiagnostics, {
    once: true
  });
} else {
  setupDiagnostics();
}
~~~

**Lưu ý:** Đây là mã minh họa cho tách tính năng và thời điểm DOM sẵn sàng. Nếu tích hợp thật, không nên dùng biến/hàm khai báo ở top-level của nhiều classic scripts rồi vô tình ghi đè tên của nhau. Có thể bọc mỗi tệp trong một phạm vi riêng (IIFE) hoặc dùng ES module.

### Một tính năng độc lập phải chịu được tính năng kia thất bại

Thử chặn tải `page-diagnostics.js`:

- Nút **Đánh dấu đã đọc** vẫn hoạt động nếu `mark-read.js` tải bình thường.
- Nội dung “Không có kết quả chẩn đoán” vẫn có mặt, không phải một vùng trống.
- Tiêu đề, đoạn văn và đường dẫn chính của trang vẫn đọc được.

Ngược lại, thử chặn `mark-read.js`:

- Script chẩn đoán vẫn chạy.
- Nút demo có thể không phản hồi vì đó là tính năng bổ sung cần JS; **không được giới thiệu nó như hành động đã lưu dữ liệu lên server**.
- Nội dung HTML cốt lõi vẫn phải có sẵn.

## 6. Không đồng nhất “tệp riêng” với “phụ thuộc độc lập”

Ví dụ sai:

~~~html
<script src="/js/config.js" async></script>
<script src="/js/start-app.js" async></script>
~~~

Tệp A:

~~~js
// config.js
window.courseConfig = {
  language: "vi",
  title: "Học HTML"
};
~~~

Tệp B:

~~~js
// start-app.js
console.log(window.courseConfig.title);
~~~

Nếu `start-app.js` thực thi trước `config.js`, `window.courseConfig` còn `undefined` và việc đọc `title` có thể phát sinh `TypeError`.

### Lỗi nằm ở đâu?

- Script B **phụ thuộc dữ liệu** script A tạo.
- Thứ tự khai báo thẻ trong HTML không bảo đảm thứ tự chạy khi **cả hai đều async**.
- Cache có thể khiến lỗi chỉ xuất hiện một số lần.
- Thêm `setTimeout(..., 100)` không biến phụ thuộc này thành đáng tin cậy; 100 ms chỉ là một phỏng đoán.

### Không sửa bằng một độ trễ đoán trước

~~~js
// Tránh mẫu này.
setTimeout(() => {
  console.log(window.courseConfig.title);
}, 100);
~~~

Nếu A tải mất 500 ms hoặc thất bại, B vẫn lỗi. Nếu A tải 1 ms, B bị trì hoãn vô cớ.

**Sửa tận gốc:** bộc lộ phụ thuộc trong cấu trúc tải/khởi tạo, hoặc đảm bảo B có thể tự vận hành với dữ liệu mặc định được khai báo trong chính tệp của nó mà không cần A.

## 7. Phụ thuộc rõ ràng: chọn defer, module import hoặc gộp khởi tạo

### 7.1. Hai classic external scripts có thứ tự bắt buộc

~~~html
<head>
  <script src="/js/config.js" defer></script>
  <script src="/js/start-app.js" defer></script>
</head>
~~~

Với các classic external scripts parser-inserted, thứ tự thực thi theo thứ tự thẻ `defer` giúp `config.js` chạy trước `start-app.js` khi tải thành công.

Vẫn phải xử lý lỗi tải `config.js`; `defer` không tự tạo biến `window.courseConfig` nếu tệp lỗi hoặc JavaScript trong đó ném exception.

### 7.2. ES module import thể hiện phụ thuộc trực tiếp

Tệp `config.js`:

~~~js
// config.js (ES module)
export const courseConfig = {
  language: "vi",
  title: "Học HTML"
};
~~~

Tệp `app.js`:

~~~js
// app.js (ES module)
import { courseConfig } from "./config.js";

function setupApp() {
  const heading = document.getElementById("course-heading");
  if (!heading) return;
  heading.textContent = courseConfig.title;
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupApp, { once: true });
} else {
  setupApp();
}
~~~

HTML:

~~~html
<h1 id="course-heading">Khóa học HTML</h1>
<script type="module" src="/js/app.js"></script>
~~~

Ở đây `app.js` khai báo phụ thuộc bằng `import`. Hệ thống module quản lý việc tải/liên kết/evaluate đồ thị module theo các quy tắc của nó; không dựa vào việc “tệp cấu hình xuất hiện trước trong HTML”. Nếu tệp import không tải được, module phụ thuộc cũng không khởi chạy bình thường, vì vậy **nội dung HTML dự phòng** vẫn quan trọng.

### 7.3. Khởi tạo có thứ tự trong một entry point

Nếu không cần hai script độc lập, có thể tổ chức:

~~~js
async function startApp() {
  const config = await loadConfiguration();
  await initializeLibrary(config);
  renderApp(config);
}

startApp().catch((error) => {
  showUsefulErrorState(error);
});
~~~

Đây là **sơ đồ giải pháp**, các hàm `loadConfiguration`, `initializeLibrary`, `renderApp` và `showUsefulErrorState` phải được định nghĩa trong ứng dụng thật. Ý tưởng là **nói rõ thứ tự bằng code**, không đặt hai script async phụ thuộc nhau và hy vọng điều kiện mạng sẽ thuận lợi.

### 7.4. Khi nào vẫn nên giữ async?

Đối với các script không chia sẻ phụ thuộc và có thể tự khởi tạo, `async` là lựa chọn hợp lý. Ví dụ:

- Một chức năng trang trí/đo lường bổ sung có thể không hoạt động mà nội dung bài học vẫn đọc được.
- Một widget phụ trợ dùng vùng DOM và dữ liệu riêng.
- Một script độc lập gửi tín hiệu chẩn đoán được thiết kế không làm gián đoạn luồng chính.

**Không dùng async chỉ vì “trông nhanh hơn”** khi các script có phụ thuộc, cần DOM đã parse hoặc cần trình tự khởi tạo xác định.

## 8. Async script có thể chạy trước hoặc sau khi DOM sẵn sàng

Đây là một lỗi rất phổ biến:

~~~html
<head>
  <script src="/js/highlight.js" async></script>
</head>
<body>
  <main>
    <h1 id="lesson-title">Học JavaScript trong HTML</h1>
  </main>
</body>
~~~

Nội dung tệp:

~~~js
// highlight.js — dễ lỗi nếu DOM chưa có phần tử.
const title = document.getElementById("lesson-title");
title.classList.add("emphasized");
~~~

Nếu script chạy **trước khi** trình duyệt tạo `#lesson-title`, `title` là `null` và gọi `classList` gây lỗi. Nếu script chạy **sau khi** node tồn tại, đoạn code có thể hoạt động. Mã như vậy phụ thuộc một **cuộc đua giữa tải script và HTML parser**.

### Cách sửa: hàm khởi tạo có kiểm tra sẵn sàng

~~~js
// highlight.js — an toàn hơn với async.
(function () {
  function setupHighlight() {
    const title = document.getElementById("lesson-title");
    if (!title) {
      // Trang không có vùng tính năng này: không làm hỏng phần khác.
      return;
    }

    title.classList.add("emphasized");
  }

  if (document.readyState === "loading") {
    document.addEventListener(
      "DOMContentLoaded",
      setupHighlight,
      { once: true }
    );
  } else {
    setupHighlight();
  }
})();
~~~

Giải thích hai nhánh:

- `document.readyState === "loading"`: parser còn đang phân tích HTML, nên đăng ký `DOMContentLoaded` để chạy sau khi những phần tử trong tài liệu được parse.
- Trạng thái khác `loading`: tài liệu đã qua giai đoạn parse cần thiết, nên có thể khởi tạo ngay thay vì chờ một sự kiện có thể đã phát.

**Vì sao không chỉ dùng `DOMContentLoaded` listener?**

~~~js
document.addEventListener("DOMContentLoaded", setupHighlight);
~~~

Nếu async script tải **sau khi `DOMContentLoaded` đã phát**, listener mới được đăng ký sẽ **không được sự kiện cũ gọi lại**, khiến tính năng không khởi tạo. Kiểm tra `readyState` trước khi quyết định nghe sự kiện giúp tránh trường hợp này.

### Có race giữa kiểm tra readyState và đăng ký listener không?

Hai dòng:

~~~js
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setupHighlight, {
    once: true
  });
}
~~~

được chạy liên tục trong một lượt thực thi JavaScript. Theo mô hình run-to-completion thông thường, trình duyệt không tự chen một lần dispatch `DOMContentLoaded` vào giữa phép kiểm tra và việc đăng ký listener trong cùng đoạn mã đồng bộ. Đây là một mẫu khởi tạo thường dùng để xử lý script có thể đến muộn.

### ReadyState không chứng minh mọi phụ thuộc đã sẵn sàng

Ngay cả khi HTML đã parse xong, các điều kiện sau **có thể chưa hoàn tất**:

- Hình ảnh chưa tải hoặc chưa decode.
- Web font chưa sẵn sàng.
- API cá nhân hóa chưa trả kết quả.
- Một script độc lập khác chưa chạy.
- Một custom element chưa được đăng ký.

Nếu tính năng của bạn phụ thuộc vào chúng, cần **theo dõi đúng điều kiện cụ thể**, không gọi `DOMContentLoaded` rồi mặc định mọi tài nguyên/ứng dụng đều đã sẵn sàng.

## 9. `DOMContentLoaded`, `load` và tiến trình script async

Các mốc có mục đích khác nhau:

| Mốc/sự kiện | Ý nghĩa chính | Điều không được suy luận |
| --- | --- | --- |
| `document.readyState === "loading"` | HTML đang được parse. | Không có script async nào đã chạy. |
| `document.readyState === "interactive"` | Parser đã hoàn tất giai đoạn dựng tài liệu chính. | Mọi defer/module script hoặc API đã xong. |
| `DOMContentLoaded` | HTML đã parse, các script hoãn phù hợp đã được xử lý theo quy tắc của sự kiện. | **Mọi async script** đã chạy xong. |
| `window.load` | Các tài nguyên được xét trong quá trình load của trang đã hoàn tất theo quy tắc load. | Mọi dữ liệu từ fetch/ứng dụng hoặc mọi script tạo động sau đó đã xong. |
| `document.readyState === "complete"` | Tài liệu đã vào trạng thái hoàn tất tải theo mô hình HTML. | Mọi công việc bất đồng bộ của ứng dụng đã xong. |

Với **classic external async scripts**:

- Chúng **không phải chờ** `DOMContentLoaded` để chạy.
- `DOMContentLoaded` **không đợi** từng async script bên ngoài chỉ vì có `async`.
- Một async script có thể chạy trước hoặc sau `DOMContentLoaded`.
- Một async script đã được phát hiện trong quá trình tải tài liệu thường thuộc những tài nguyên có thể ảnh hưởng mốc `load`; tuy nhiên, `load` **không phải cơ chế quản lý thứ tự giữa các async script**.

### Không dùng `window.load` để sửa phụ thuộc giữa các script

Sai về mô hình:

~~~js
window.addEventListener("load", () => {
  startAppDependingOnAnotherAsyncScript();
});
~~~

Nếu script này tải sau khi sự kiện `load` đã xảy ra, listener sẽ không được gọi. Và ngay cả khi load đã phát, việc phụ thuộc vào một API/thao tác do script khác tạo cần được diễn đạt **tường minh**, không chỉ dựa vào dấu mốc toàn trang.

Khi phụ thuộc là **DOM đã parse**, dùng readyState/DOMContentLoaded hoặc defer/module phù hợp. Khi phụ thuộc là **một module hoặc giá trị do module khác tạo**, dùng import/await. Khi phụ thuộc là **dữ liệu API**, chờ Promise của chính request đó và xử lý lỗi.

## 10. Thuộc tính async là Boolean: cú pháp và những hiểu nhầm

Các cách viết sau **đều có nghĩa async hiện diện** trong HTML:

~~~html
<script src="/js/one.js" async></script>
<script src="/js/two.js" async=""></script>
<script src="/js/three.js" async="async"></script>
<script src="/js/four.js" async="false"></script>
~~~

**Chú ý đặc biệt:** `async="false"` **không tắt async** trong HTML markup, vì đây là **Boolean attribute**. Giá trị chuỗi `"false"` vẫn khiến thuộc tính có mặt.

Để không dùng async với classic parser-inserted script:

~~~html
<script src="/js/ordered.js" defer></script>
~~~

hoặc:

~~~html
<script src="/js/parser-blocking.js"></script>
~~~

Hai ví dụ trên có ý nghĩa khác nhau về việc chặn parser và thời điểm thực thi; không coi chúng hoàn toàn tương đương.

### JavaScript property khác cú pháp chuỗi trong HTML

Khi tạo phần tử script bằng DOM:

~~~js
const script = document.createElement("script");
script.src = "/js/extra.js";
script.async = true; // Boolean JS property, không phải chuỗi "false".
document.head.append(script);
~~~

Ở đây `script.async = true` là gán **giá trị boolean** cho property. Một script được tạo động có quy tắc thời điểm chạy khác parser-inserted script; phần tiếp theo giải thích cách tránh giả định về thứ tự.

### `async` trên classic inline script không mang lợi ích tải file

~~~html
<script async>
  console.log("Script viết trực tiếp trong HTML.");
</script>
~~~

Không có `src` để tải bất đồng bộ; trên **classic inline script** thông thường, thêm `async` không tạo cơ chế tải file ngoài hay thứ tự thực thi bất định như hai classic external async scripts.

Nếu cần mã inline chạy khi DOM sẵn sàng, hãy đặt đúng vị trí hoặc dùng cơ chế khởi tạo phù hợp; **đừng gắn async vào script inline rồi cho rằng nó tự đợi HTML**.

### Nếu gắn cả async và defer?

~~~html
<script src="/js/feature.js" async defer></script>
~~~

Trên các trình duyệt hiện đại hỗ trợ async cho classic scripts, **async được ưu tiên** khi cả hai thuộc tính cùng có. Không nên dùng mẫu này khi bạn cần **thứ tự defer được bảo đảm**.

### Gắn async không làm script “an toàn hơn”

`async` thay đổi mô hình **tải và thực thi**, không tự:

- Bảo đảm script không gây lỗi.
- Chống XSS.
- Tạo fallback UI.
- Đảm bảo dữ liệu đã tải.
- Bảo đảm script chỉ chạy một lần nếu mã tự khởi tạo trùng.
- Giữ thứ tự phụ thuộc.

Đó là những vấn đề phải được giải quyết ở mức kiến trúc và kiểm thử riêng.

## 11. Module script có async: độc lập ở mức đồ thị phụ thuộc

ES modules có đặc điểm:

~~~html
<script type="module" src="/js/main.js"></script>
~~~

Module thông thường được tải và xử lý theo cơ chế module, với hành vi hoãn thực thi phù hợp trong tài liệu HTML. Nếu `main.js` dùng:

~~~js
import { formatTitle } from "./format-title.js";

const heading = document.getElementById("course-heading");
if (heading) {
  heading.textContent = formatTitle("HTML cơ bản");
}
~~~

thì trình duyệt biết `format-title.js` là **phụ thuộc thật** của `main.js`, không cần có một thẻ script riêng đứng trước để cố tạo thứ tự.

Nếu dùng:

~~~html
<script type="module" src="/js/independent-a.js" async></script>
<script type="module" src="/js/independent-b.js" async></script>
~~~

thì mỗi module cùng đồ thị phụ thuộc riêng có thể thực thi khi đồ thị ấy sẵn sàng. **Không nên giả định A chạy trước B theo thứ tự HTML** chỉ vì cả hai mang `type="module"`.

### Import bảo đảm quan hệ trong graph, không bảo đảm hai entry độc lập

Hai module entry:

~~~html
<script type="module" src="/js/a.js" async></script>
<script type="module" src="/js/b.js" async></script>
~~~

nếu B thực sự cần một hàm của A, hãy làm rõ quan hệ bằng module import:

~~~js
// b.js
import { requiredFunction } from "./shared.js";

requiredFunction();
~~~

Tệp `shared.js` chứa định nghĩa được export phù hợp. Đây là **quan hệ phụ thuộc do mã thể hiện**, chứ không phải một giả định “a.js luôn tải trước b.js”.

### Tương thích và cách chạy module

Module scripts có quy tắc MIME và CORS khác classic scripts. Khi thực hành, chạy bằng HTTP server có cấu hình phù hợp thường đáng tin cậy hơn mở những ví dụ dùng import qua `file://`, vì chính sách trình duyệt có thể chặn module tải từ file cục bộ.

Nếu module không tải được, nội dung HTML quan trọng vẫn phải **đọc được** chứ không phụ thuộc hoàn toàn vào việc khởi tạo module.

## 12. Script được tạo động: không đồng nhất với các thẻ trong HTML source

Một ứng dụng có thể tạo script bằng JavaScript:

~~~js
const a = document.createElement("script");
a.src = "/js/a.js";
document.head.append(a);

const b = document.createElement("script");
b.src = "/js/b.js";
document.head.append(b);
~~~

Các classic scripts **được tạo động** thường có hành vi async theo mặc định; không được suy rằng hai dòng `append` liên tiếp làm tệp A thực thi trước tệp B.

### Khi thật sự cần thứ tự ở nhóm script dynamic

Trong trường hợp cần duy trì thứ tự thực thi giữa các **classic external dynamically inserted scripts** theo cơ chế được hỗ trợ, có thể đặt property `async` về `false` **trước khi** chèn:

~~~js
const first = document.createElement("script");
first.async = false;
first.src = "/js/library.js";

const second = document.createElement("script");
second.async = false;
second.src = "/js/app.js";

document.head.append(first);
document.head.append(second);
~~~

Đoạn mã trên thể hiện một cách yêu cầu **thứ tự của nhóm dynamic classic scripts**; không áp dụng máy móc cho module scripts, script đã được chèn trước khi đổi property hoặc những dependency khác như API responses.

### Cách kiểm soát thứ tự tường minh bằng load

Một phương án khác là tạo Promise chỉ hoàn thành khi external script đã tải/thực thi theo cơ chế load, rồi mới tải script phụ thuộc:

~~~js
function loadClassicScript(url) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = url;

    script.addEventListener("load", resolve, { once: true });
    script.addEventListener("error", () => {
      reject(new Error("Không tải được script: " + url));
    }, { once: true });

    document.head.append(script);
  });
}

async function startLegacyScripts() {
  try {
    await loadClassicScript("/js/library.js");
    await loadClassicScript("/js/app.js");
  } catch (error) {
    console.error(error);
    // Nội dung HTML cơ bản phải tiếp tục sử dụng được.
  }
}

startLegacyScripts();
~~~

**Giới hạn quan trọng:** Sự kiện `load` của script liên quan tới việc tài nguyên script đã được lấy/xử lý ở mức tải thích hợp; nó **không chứng minh tất cả quá trình khởi tạo bất đồng bộ do script tự bắt đầu đã hoàn tất**. Nếu script thư viện có một Promise `initialize()`, phải đợi Promise đó theo giao thức riêng trước khi khởi động ứng dụng phụ thuộc.

Trong ứng dụng hiện đại, **module import** thường giúp quản lý phụ thuộc sạch hơn việc tự chèn hàng loạt classic script.

## 13. Thiết kế fallback: tải script chậm hoặc lỗi không làm trang trắng

Một trang WEB_HTML cần bắt đầu từ nội dung có nghĩa.

### Cách chỉ dựa vào script: dễ mất nội dung

~~~html
<main id="app"></main>
<script src="/js/render-everything.js" async></script>
~~~

Nếu script chạy muộn, lỗi 404, bị CSP chặn hoặc JavaScript bị tắt, `main` có thể rỗng. Điều này đi ngược mục tiêu xây trang **dùng được ngay cả khi tài nguyên gặp lỗi**.

### Cách HTML-first: nội dung có sẵn

~~~html
<main>
  <h1>Học CSS và JavaScript trong HTML</h1>
  <p>
    Học cách tải script đúng nhu cầu, giữ thứ tự logic
    và sử dụng HTML có ngữ nghĩa.
  </p>
  <a href="/lessons/scripts">Mở bài học về script</a>

  <section aria-labelledby="extras-title">
    <h2 id="extras-title">Tiện ích bổ sung</h2>
    <p id="extras-state">
      Trang vẫn có thể đọc ngay cả khi tiện ích không tải.
    </p>
  </section>
</main>

<script src="/js/optional-extras.js" async></script>
~~~

Nếu `optional-extras.js` đến muộn:

- Người học vẫn đọc tiêu đề, đoạn mô tả và mở được liên kết nếu route đích tồn tại.
- Phần trạng thái phụ không tuyên bố sai rằng đã hoàn tất tải dữ liệu.
- JS có thể **bổ sung** tính năng khi sẵn sàng, không cần tái tạo nội dung chính.

### Những dạng lỗi cần phân biệt

| Tình huống | Quan sát có thể xảy ra | Thiết kế phù hợp |
| --- | --- | --- |
| Script tải chậm | Tính năng bổ sung đến sau nội dung HTML. | Giữ trạng thái mặc định hữu ích; khởi tạo theo readyState. |
| Script 404 | Không có logic bổ sung. | HTML chính vẫn dùng; không có điều khiển bắt buộc phụ thuộc tệp lỗi. |
| Script tải được nhưng lỗi cú pháp | Script không chạy thành công. | Kiểm tra Console; không dựa vào tệp để tạo toàn bộ nội dung. |
| Script thực thi nhưng ném exception | Có thể dừng trước khi gắn listener/cập nhật UI. | Giới hạn tác động, xử lý trạng thái lỗi và log phù hợp. |
| Script B chạy trước A | Có thể lỗi nếu B đọc biến của A. | Loại bỏ phụ thuộc hoặc diễn đạt phụ thuộc bằng defer/import. |
| Script chạy trước DOM cần dùng | Query trả `null`. | Gắn logic khởi tạo theo DOM readiness. |
| JavaScript bị tắt | Không có tăng cường. | Link, form, details và nội dung gốc vẫn có giá trị. |
| CSS bị chặn | Giao diện mất trang trí. | Giữ DOM order, nhãn và heading rõ. |

### Không thêm nút “cần JS” nếu không có đường đi thay thế

Ví dụ:

~~~html
<button type="button" id="open-lesson">Mở bài học</button>
~~~

Nếu nút chỉ có listener ở một async script, nó sẽ **không hoạt động** khi script lỗi. Nếu mục tiêu thật là điều hướng, nên dùng:

~~~html
<a href="/lessons/scripts">Mở bài học</a>
~~~

Liên kết native có chức năng điều hướng mà không cần JavaScript; async script chỉ nên hỗ trợ tính năng phụ, không làm nhiệm vụ duy nhất mở một URL có sẵn.

## 14. Ví dụ hoàn chỉnh: hai async script thật sự độc lập

Ví dụ gồm **một trang HTML** và **hai tệp JavaScript độc lập** được mô tả ngay trong bài. Khi thử trong dự án, lưu ba đoạn vào đúng đường dẫn tương ứng; bài học **không yêu cầu tạo thêm file trong module**.

### 14.1. Tệp HTML: `index.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Ví dụ hai script async không phụ thuộc thứ tự thực thi.">
  <title>Thực hành async trong HTML</title>
  <style>
    body {
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    section {
      padding: 1rem;
      border: 1px solid #888;
      margin-block: 1rem;
    }
    button { font: inherit; }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
  </style>

  <!-- Không script nào cần chạy trước script còn lại. -->
  <script src="/js/optional-tip.js" async></script>
  <script src="/js/optional-clock.js" async></script>
</head>
<body>
  <header>
    <p>Thư viện WEB_HTML</p>
  </header>

  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/lessons">Danh sách bài học</a>
  </nav>

  <main>
    <h1>Hai script async độc lập</h1>
    <p>
      Các script chỉ bổ sung tiện ích.
      Tiêu đề, hướng dẫn và liên kết này đã ở trong HTML.
    </p>

    <section aria-labelledby="tip-title">
      <h2 id="tip-title">Mẹo học HTML</h2>
      <p id="tip-text">
        Dùng phần tử HTML có ngữ nghĩa trước khi viết JavaScript.
      </p>
      <button type="button" id="tip-button">
        Hiển thị mẹo tiếp theo
      </button>
      <p>
        Nếu tiện ích không chạy, mẹo ban đầu vẫn đọc được.
      </p>
    </section>

    <section aria-labelledby="clock-title">
      <h2 id="clock-title">Thông tin thời gian phía client</h2>
      <p id="clock-text">
        Thời gian trên thiết bị chưa được cập nhật bởi tiện ích.
      </p>
      <p>
        Thông tin thời gian này chỉ là phần bổ sung,
        không ảnh hưởng đến bài học.
      </p>
    </section>

    <section aria-labelledby="study-title">
      <h2 id="study-title">Tiếp tục học</h2>
      <p>
        <a href="/lessons/script-loading">
          Đọc bài về cách tải CSS và JavaScript
        </a>
      </p>
      <details>
        <summary>Nhắc lại vai trò của async</summary>
        <p>
          Async cho script độc lập chạy khi sẵn sàng,
          không bảo đảm thứ tự thực thi theo HTML.
        </p>
      </details>
    </section>
  </main>

  <footer>
    <p>Ví dụ không gửi hoặc lưu dữ liệu lên máy chủ.</p>
  </footer>
</body>
</html>
~~~

### 14.2. Tệp `/js/optional-tip.js`

~~~js
// Tính năng A tự xử lý DOM và state của mình.
(function () {
  function setupTip() {
    const button = document.getElementById("tip-button");
    const text = document.getElementById("tip-text");

    if (!button || !text) return;

    const tips = [
      "Dùng phần tử HTML đúng ngữ nghĩa.",
      "Kiểm tra thao tác bằng bàn phím.",
      "Giữ nội dung chính đọc được khi JavaScript lỗi."
    ];
    let index = 0;

    button.addEventListener("click", () => {
      index = (index + 1) % tips.length;
      text.textContent = tips[index];
    });

    console.log("optional-tip.js đã khởi tạo.");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setupTip, {
      once: true
    });
  } else {
    setupTip();
  }
})();
~~~

### 14.3. Tệp `/js/optional-clock.js`

~~~js
// Tính năng B không gọi hoặc chờ bất cứ hàm nào của A.
(function () {
  function setupClock() {
    const text = document.getElementById("clock-text");
    if (!text) return;

    const now = new Date();
    const time = new Intl.DateTimeFormat("vi-VN", {
      hour: "2-digit",
      minute: "2-digit"
    }).format(now);

    text.textContent = "Giờ trên thiết bị: " + time + ".";
    console.log("optional-clock.js đã khởi tạo.");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setupClock, {
      once: true
    });
  } else {
    setupClock();
  }
})();
~~~

### Vì sao hai script này độc lập?

- Không dùng biến chung như `window.currentFeature`.
- Không gọi hàm bên trong tệp kia.
- Không cần tệp kia đăng ký custom element hoặc thư viện.
- Mỗi script chỉ chọn những phần tử riêng của mình.
- Mỗi script tự quyết định khi nào DOM đã được parse.
- Script A thất bại không khiến B thiếu dữ liệu cần thiết để chạy; ngược lại cũng vậy.
- Hai phần nội dung cơ bản được viết sẵn trong HTML; thiếu JS vẫn không làm trang trắng.

### Cần thử những trạng thái nào?

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Cả hai script tải thành công | Có thể đổi mẹo và hiển thị giờ thiết bị. |
| Script A chạy trước B | Từng tính năng vẫn làm việc. |
| Script B chạy trước A | Từng tính năng vẫn làm việc. |
| Chỉ A tải thành công | Nút đổi mẹo hoạt động; đoạn giờ còn thông báo tĩnh. |
| Chỉ B tải thành công | Thời gian hiện; mẹo ban đầu vẫn hiển thị nhưng nút bổ sung không đổi. |
| Cả hai script bị chặn | Trang vẫn có h1, p, link và details; hai tiện ích JS không hoạt động. |
| CSS không tải | Nội dung và cấu trúc HTML còn; kiểu trang trí có thể khác. |

**Giới hạn bản demo:** Nút “Hiển thị mẹo tiếp theo” là một tính năng nâng cao nên không phản hồi nếu JS tắt. Chức năng **đọc và điều hướng bài học** vẫn hoạt động nhờ HTML native. Đây là phân biệt quan trọng giữa chức năng cốt lõi và phần bổ sung.

Các đường dẫn `/js/...`, `/lessons/...` là ví dụ; một web server dùng cho thực hành cần thật sự phục vụ những URL đó và trả tệp JS với MIME phù hợp.

## 15. Kiểm thử trong DevTools: xác nhận không có phụ thuộc thứ tự

### 15.1. Kiểm tra request và thời điểm tải tệp

Trong Chrome/Edge/Firefox hoặc trình duyệt có DevTools phù hợp:

1. Mở trang thực hành.
2. Vào **Network**, chọn lọc tài nguyên JavaScript nếu công cụ hỗ trợ.
3. Reload để thấy yêu cầu tới `optional-tip.js` và `optional-clock.js`.
4. Kiểm tra response status (ví dụ 200) và nội dung tệp có được gửi đúng không.
5. Xem waterfall/timing để so sánh thời gian tải; chú ý cache có thể ảnh hưởng kết quả.
6. Bật chế độ giảm tốc mạng (**throttling**) và reload.
7. Kiểm tra nội dung HTML đã đọc được ngay cả khi script chưa hoàn thành.

**Không nhầm waterfall với thứ tự thực thi.** Thứ tự kết thúc request không tự kể hết thời điểm JavaScript được thực thi. Script có thể cần parse, compile, chạy trên main thread, và khi callback khởi tạo dùng `DOMContentLoaded`, log khởi tạo có thể xuất hiện **muộn hơn việc tài nguyên đã tải**.

### 15.2. Ghi log tại thời điểm mã bắt đầu thực thi

Trong một bản thực hành riêng, thêm log ở đầu từng tệp:

~~~js
// Dòng đầu của tệp A (bản thử nghiệm)
console.log("[A] đánh dấu thực thi", performance.now());
~~~

~~~js
// Dòng đầu của tệp B (bản thử nghiệm)
console.log("[B] đánh dấu thực thi", performance.now());
~~~

So sánh:

- **Log top-level**: chỉ ra khi mã tệp bắt đầu được đánh giá.
- **Log trong `setupTip()`/`setupClock()`**: chỉ ra khi callback khởi tạo tính năng chạy.
- **Network timing**: chỉ ra những mốc lấy tài nguyên.

Ba loại dữ liệu không nhất thiết có cùng thứ tự trong mọi lần chạy.

### 15.3. Thử đảo điều kiện mạng

Nếu có môi trường thử nghiệm/server do bạn kiểm soát, cấu hình:

1. Lần thử thứ nhất: A được trả sớm, B trả chậm.
2. Lần thử thứ hai: B được trả sớm, A trả chậm.
3. Lần thứ ba: cả hai tải qua cache.
4. Lần thứ tư: một tệp bị chặn hoặc trả lỗi HTTP.

Sau mỗi lần, xác nhận:

~~~text
Trang HTML chính vẫn đọc được.
Tính năng A hoạt động nếu A tải và khởi tạo thành công.
Tính năng B hoạt động nếu B tải và khởi tạo thành công.
A không đòi B chạy trước.
B không đòi A chạy trước.
Không có TypeError do biến toàn cục chưa xuất hiện.
~~~

Không nhất thiết phải tạo thời gian chờ cố định bằng `setTimeout` trong mã ứng dụng; đó chỉ làm lỗi **có vẻ biến mất** trong một điều kiện mạng nhất định.

### 15.4. Chặn script trong Network

Một số DevTools có tính năng **Request blocking**:

- Chặn `optional-tip.js`: script đồng hồ vẫn nên có thể hoạt động.
- Chặn `optional-clock.js`: script mẹo vẫn nên có thể hoạt động.
- Chặn cả hai: HTML chính, đường link và khối `<details>` vẫn dùng được.

Nếu một script lỗi làm script khác thất bại, cần tìm phụ thuộc ẩn như:

~~~js
window.sharedState
window.appConfig
globalHelper()
document.querySelector("#shared-node")
~~~

và xem script nào tạo/đổi trạng thái mà script kia đang giả định.

### 15.5. Tắt JavaScript hoàn toàn

Khi JavaScript bị tắt:

- Cả hai tệp async không thực thi.
- Những nút chỉ có handler từ JS sẽ không có chức năng bổ sung.
- Heading, paragraph, list, link có `href`, form HTML hợp lệ và `<details>` vẫn có ý nghĩa/hoạt động cơ bản khi phù hợp.

Đừng mô tả **tính năng chỉ có JS** là có fallback nếu người dùng vẫn bắt buộc phải dùng nó để hoàn thành mục tiêu chính. Nếu mục tiêu là điều hướng, dùng liên kết native. Nếu mục tiêu là gửi dữ liệu, cân nhắc form có `action`/`method` và backend thích hợp.

### 15.6. Thử tương tác bằng bàn phím

1. Dùng **Tab** đến các liên kết và nút ở đúng thứ tự DOM.
2. Dùng **Enter** trên liên kết, hoặc **Enter/Space** trên nút native.
3. Mở/thu gọn `<details>` bằng bàn phím trong môi trường được hỗ trợ.
4. Quan sát focus có hiển thị và vẫn có vị trí hợp lý khi một async script cập nhật nội dung không.
5. Nếu có thông báo cập nhật động, xem tên/trạng thái trong **Accessibility Tree** và thử với công nghệ hỗ trợ khi có thể.

Async **không phải** công cụ xử lý khả năng tiếp cận. Phần tử native có ngữ nghĩa, trình tự DOM hợp lý, tên điều khiển rõ ràng và trạng thái nhất quán vẫn là trách nhiệm của HTML/CSS/JS.

## 16. Quy trình quyết định trước khi dùng async

Khi nhận yêu cầu thêm script, hãy lần lượt trả lời:

### Bước 1 — Script có bắt buộc cho nội dung chính không?

Nếu **có**, cân nhắc có thể đưa nội dung/chức năng gốc vào HTML server-rendered, native link/form hoặc cấu trúc tĩnh trước không. Nếu không thể, cần có trạng thái lỗi/tải rõ ràng và cách xử lý dự phòng phù hợp.

Nếu **không**, nó có thể là một ứng viên cho async.

### Bước 2 — Script có cần một script khác không?

- Không: có thể tiếp tục xem xét async.
- Có: dùng `defer` theo thứ tự cho classic external scripts khi phù hợp, hoặc một ES module entry với `import`, hoặc quy trình khởi tạo rõ ràng.

### Bước 3 — Script có đọc/sửa DOM được tạo ở phía sau không?

- Có: dùng logic readyState/DOMContentLoaded, hoặc tổ chức `defer`/module phù hợp.
- Không: có thể tự khởi tạo sớm hơn, nhưng vẫn phải xét các tài nguyên/điều kiện riêng.

### Bước 4 — Script có tác động lên vùng mà script khác cũng thay đổi không?

Nếu cả hai cùng thay `innerHTML` của một container, cùng đăng ký handler làm thay đổi một trạng thái hoặc cùng đặt một biến cấu hình, chúng **có thể có phụ thuộc thứ tự** dù không trực tiếp gọi hàm của nhau.

### Bước 5 — Script có tự xử lý lỗi không?

Khi script chặn bởi CSP, trả 404, lỗi cú pháp hay gặp runtime exception, trạng thái trang nên còn **trung thực** và người dùng không bị kẹt.

### Bước 6 — Đã thử ít nhất hai thứ tự hoàn thành khác nhau chưa?

Nếu chỉ từng thử trên một máy và một mạng, chưa đủ để kết luận không có race. Dùng DevTools/server thử nghiệm để tạo điều kiện khác nhau và xác nhận.

Sơ đồ:

~~~text
Script mới
    |
    v
Cần tạo nội dung/chức năng chính?
    | Có
    +------> HTML-first và fallback trước
    |
    v
Có phụ thuộc script khác?
    | Có
    +------> defer có thứ tự / module import / explicit await
    |
    v
Có cần DOM đã parse?
    | Có
    +------> readyState + DOMContentLoaded / defer / module
    |
    v
Có thể hoạt động khi script khác lỗi và chạy ở thứ tự bất kỳ?
    | Không
    +------> Xem lại thiết kế phụ thuộc
    |
    v
Ứng viên cho async + kiểm thử mạng chậm, đảo thứ tự, chặn tệp
~~~

**Không có lựa chọn “luôn dùng async cho mọi script”**. Quyết định dựa trên tính độc lập và nhu cầu của từng tệp.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả có thể xảy ra | Cách sửa |
| --- | --- | --- |
| Cho A và B đều async vì A đứng trước B trong HTML | B có thể chạy trước A. | Chỉ dùng async khi thật sự độc lập; dùng defer/import nếu phụ thuộc. |
| Cho B đọc `window.config` do A khai báo | Race, `undefined` hoặc TypeError. | Nêu rõ dependency trong module graph hoặc pipeline. |
| Đặt `setTimeout(..., 100)` để “chờ A” | Không chắc A đã tải/chạy, phí thời gian vô cớ. | Chờ đúng sự kiện/Promise hoặc dùng defer/import. |
| Coi thứ tự request trong Network là thứ tự chạy | Tải, đánh giá và khởi tạo có mốc khác nhau. | Log cả top-level và callback setup; kiểm tra runtime. |
| Chỉ đăng ký `DOMContentLoaded` trong async script | Script có thể đến sau khi sự kiện đã phát. | Kiểm tra `document.readyState` trước khi đăng ký. |
| Truy vấn DOM ngay khi async script ở head chạy | Phần tử body phía sau có thể chưa được parse. | Dùng DOM-ready guard hoặc defer/module. |
| Coi `DOMContentLoaded` là mọi async script đã xong | Event không đợi classic async scripts. | Theo dõi phụ thuộc thật bằng API/Promise riêng. |
| Coi `window.load` là mọi ứng dụng bất đồng bộ đã sẵn sàng | Fetch/app work có thể còn chạy hoặc phát sinh sau đó. | Xác nhận đúng điều kiện dữ liệu cần dùng. |
| Ghi `async="false"` trong HTML để tắt async | Boolean attribute vẫn hiện diện, nên vẫn bật. | Bỏ thuộc tính khỏi markup hoặc dùng cách tải phù hợp. |
| Dùng `async defer` rồi mong thứ tự defer | Với classic external script hiện đại, async ưu tiên. | Chỉ dùng defer khi cần thứ tự defer. |
| Gắn `async` lên classic inline script và mong nó chờ DOM | Không có src để tải async; không tạo hành vi cần thiết. | Đặt script đúng chỗ hoặc dùng DOM readiness. |
| Nghĩ `defer` trên classic inline script có tác dụng như external | Defer không tạo hành vi hoãn tương đương. | Dùng external classic defer hoặc module/handler. |
| Gắn async vào module script rồi mong thứ tự giữa các module entry | Các graph async độc lập không đảm bảo thứ tự HTML. | Đặt phụ thuộc trong import graph. |
| Nghĩ import graph đảm bảo mọi API bên ngoài đã trả dữ liệu | Import diễn đạt phụ thuộc module, không tự chờ fetch nghiệp vụ ngoài ý muốn. | Await đúng Promise của dữ liệu/khởi tạo. |
| Tạo dynamic scripts bằng append liên tiếp rồi mong chạy lần lượt | Dynamic scripts có quy tắc async riêng. | Dùng import, explicit load chain hoặc kiểm soát async property với classic scripts. |
| Chỉ dựa vào script để tạo h1, p, a của bài học | Trang trắng khi script lỗi/tắt. | Viết nội dung chính bằng HTML ban đầu. |
| Dùng `<button>` mở trang chỉ nhờ click listener JS | Không điều hướng khi script không tải. | Dùng `<a href>` cho điều hướng. |
| Dùng `innerHTML` để cập nhật chuỗi người dùng | Có thể parse markup nguy hiểm/XSS. | Dùng `textContent` hoặc DOM API phù hợp. |
| Hai script độc lập nhưng cùng ghi toàn bộ nội dung một vùng | Có thể ghi đè nhau theo thứ tự ngẫu nhiên. | Tách vùng sở hữu hoặc quản lý trạng thái tập trung. |
| Chỉ thử mạng nhanh và cache nóng | Race có thể chưa lộ. | Thử mạng chậm, cache khác, chặn một tệp, đảo thứ tự. |
| Đặt trạng thái “Đã hoàn thành” ngay khi script chạy | Script chạy không chứng minh tác vụ/API đã thành công. | Thông báo theo kết quả nghiệp vụ thực. |

## 18. Bài tập thực hành

### Bài 1: Dự đoán thứ tự chạy

Cho:

~~~html
<script src="/js/a.js" async></script>
<script src="/js/b.js" async></script>
~~~

Biết A tải mất 150 ms, B tải mất 30 ms trong một lần đo.

**Yêu cầu:** Có được bảo đảm rằng A thực thi trước B không? Nếu B hoàn thành tải sớm, có thể có thứ tự nào? Vì sao không nên đưa thời gian 30/150 ms vào logic nghiệp vụ?

### Bài 2: Sửa phụ thuộc toàn cục

~~~html
<script src="/js/config.js" async></script>
<script src="/js/app.js" async></script>
~~~

Tệp `app.js` gọi:

~~~js
console.log(window.config.language);
~~~

**Yêu cầu:** Chỉ ra lỗi tiềm ẩn. Viết lại hai thẻ script dùng cơ chế phù hợp nếu đây là **classic external scripts có phụ thuộc thứ tự**.

### Bài 3: Async script chạy trước DOM

~~~html
<head>
  <script src="/js/labels.js" async></script>
</head>
<body>
  <p id="status">Chưa cập nhật.</p>
</body>
~~~

Trong `labels.js`:

~~~js
document.getElementById("status").textContent = "Đã cập nhật.";
~~~

**Yêu cầu:** Vì sao đoạn code có thể ném lỗi? Viết phiên bản `labels.js` xử lý được cả trường hợp `DOMContentLoaded` đã phát và chưa phát.

### Bài 4: DOMContentLoaded và async

Một script async tải rất muộn, **sau** `DOMContentLoaded`.

**Yêu cầu:** Nếu nó chỉ viết `document.addEventListener("DOMContentLoaded", setup)` thì có chắc `setup()` được gọi không? Cần kiểm tra trạng thái nào để khởi tạo ngay khi phù hợp?

### Bài 5: Chọn async hay defer

Chọn cách khai báo và giải thích:

1. Một tệp đo chẩn đoán không cần script khác và không thay đổi nội dung chính.
2. Hai classic scripts `library.js` và `app.js`, app phải dùng API do library tạo.
3. Một module entry `main.js` import `formatter.js`.
4. Một script cần query những phần tử body và không cần thứ tự với script khác.

### Bài 6: Boolean attribute

~~~html
<script src="a.js" async="false"></script>
<script src="b.js" async=""></script>
<script src="c.js" async></script>
~~~

**Yêu cầu:** Những script nào có thuộc tính async được bật theo cú pháp HTML? Sửa cách viết nếu bạn muốn `a.js` dùng defer thay vì async.

### Bài 7: Nhận diện phụ thuộc ẩn qua DOM

Script A:

~~~js
document.getElementById("summary").innerHTML = "<p>Bản A</p>";
~~~

Script B:

~~~js
document.getElementById("summary").innerHTML = "<p>Bản B</p>";
~~~

**Yêu cầu:** Hai script có độc lập nếu đều chạy async và cập nhật cùng vùng `#summary` không? Nêu phương án tổ chức trạng thái bền vững hơn.

### Bài 8: Module import

Thay vì dùng hai tệp async với `window.formatTitle`, hãy viết một module export hàm `formatTitle(text)` và một module import hàm đó. Nêu vì sao đây là cách diễn đạt phụ thuộc tốt hơn thứ tự ngẫu nhiên của hai script.

### Bài 9: Tạo script động

~~~js
const a = document.createElement("script");
a.src = "/js/a.js";
document.head.append(a);

const b = document.createElement("script");
b.src = "/js/b.js";
document.head.append(b);
~~~

**Yêu cầu:** Được bảo đảm a.js thực thi trước b.js không? Với **classic external scripts** tạo động, bạn có thể đặt property gì trước khi chèn nếu cần cơ chế thực thi có thứ tự?

### Bài 10: Thiết kế fallback

Trang hiện có:

~~~html
<main id="app"></main>
<script src="/js/render-course.js" async></script>
~~~

**Yêu cầu:** Viết HTML ban đầu có h1, p và liên kết với href thật tới bài học (đường dẫn minh họa phù hợp). Mô tả một chức năng bổ sung mà script async có thể thực hiện sau.

### Bài 11: Kế hoạch kiểm thử

Một sản phẩm có hai script async độc lập: A điều khiển trợ giúp, B cập nhật thông báo chẩn đoán.

**Yêu cầu:** Đề xuất một ma trận thử nghiệm ít nhất sáu trường hợp, gồm B tải trước A, A tải trước B, một tệp bị chặn, cả hai bị chặn và CSS/JS tắt.

### Bài 12: Mốc sự kiện

Một async script tải sau `DOMContentLoaded` nhưng trước khi người dùng nhấn nút trên trang.

**Yêu cầu:** Chỉ ra sự khác biệt giữa:

- Script **đã tải**.
- Script **đã thực thi**.
- Hàm `setup()` **đã gắn listener**.
- Người dùng **đã thực hiện một thao tác thành công**.

Tại sao không thể đồng nhất cả bốn?

### Bài 13: Kiểm tra code “chờ 100 ms”

~~~js
setTimeout(() => {
  window.library.init();
}, 100);
~~~

**Yêu cầu:** Nêu ít nhất ba lý do đoạn mã không an toàn nếu `window.library` do một classic async script khác tạo. Đề xuất một hướng sửa không dùng thời gian chờ đoán trước.

### Bài 14: Phân loại một nhóm script

Một trang có:

~~~html
<script src="/js/analytics.js" async></script>
<script src="/js/config.js" async></script>
<script src="/js/app.js" async></script>
~~~

`analytics.js` không cần dữ liệu của hai tệp còn lại, nhưng `app.js` bắt buộc đọc `config.js`.

**Yêu cầu:** Đề xuất cách dùng async/defer hoặc module để giữ analytics độc lập mà vẫn bảo đảm phụ thuộc cấu hình của ứng dụng.

## 19. Tự đối chiếu bài tập

**Bài 1:** Không được bảo đảm A chạy trước B. B có thể thực thi trước A vì `async` không duy trì thứ tự HTML giữa classic scripts độc lập. Tuy nhiên, các mốc 30/150 ms chỉ mô tả một lần đo; thời điểm thực tế còn phụ thuộc lập lịch, main thread và điều kiện tải. Không xây nghiệp vụ dựa trên những con số đo mạng cố định.

**Bài 2:** `app.js` có thể chạy trước `config.js`; khi đó `window.config` chưa tồn tại. Một sửa chữa với classic external scripts parser-inserted:

~~~html
<script src="/js/config.js" defer></script>
<script src="/js/app.js" defer></script>
~~~

Khi cả hai tệp tải và thực thi thành công, nhóm defer classic sẽ giữ thứ tự HTML. Vẫn cần xử lý khi config lỗi tải hoặc nội dung không hợp lệ.

**Bài 3:** `document.getElementById("status")` có thể trả `null` nếu parser chưa đến phần tử trong body. Một phương án:

~~~js
(function () {
  function setup() {
    const status = document.getElementById("status");
    if (status) {
      status.textContent = "Đã cập nhật.";
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setup, {
      once: true
    });
  } else {
    setup();
  }
})();
~~~

Nếu DOM đã parse, khởi tạo ngay; nếu chưa, đợi `DOMContentLoaded`.

**Bài 4:** Không chắc listener được gọi. Nếu `DOMContentLoaded` đã phát trước khi script async đăng ký listener, sự kiện **không phát lại** cho listener mới. Kiểm tra `document.readyState`; nếu còn `"loading"`, đăng ký listener, còn không thì gọi `setup()` ngay.

**Bài 5:**

1. Tệp chẩn đoán độc lập: có thể dùng `async`.
2. Hai classic scripts có phụ thuộc thứ tự: dùng `defer` và ghi thứ tự library trước app, hoặc chuyển sang module import.
3. Module entry có import: dùng `<script type="module" src="/js/main.js"></script>` với `import` trong mã, không bắt buộc thêm async.
4. Script đọc DOM, không cần script khác: `defer` là lựa chọn đơn giản nếu có thể; hoặc `async` với **guard DOM readiness** hợp lệ.

**Bài 6:** Cả ba script đều có async vì thuộc tính Boolean **có mặt**, kể cả `async="false"`. Nếu muốn a.js dùng defer:

~~~html
<script src="a.js" defer></script>
~~~

**Bài 7:** Hai script không độc lập về kết quả giao diện vì **cùng ghi đè một vùng DOM**. Kết quả cuối cùng có thể tùy script nào chạy sau. Nên chỉ có một thành phần sở hữu vùng `#summary`, hoặc tách hai vùng riêng, hoặc tổ chức một quy trình cập nhật state có thứ tự tường minh. Nếu chuỗi là dữ liệu người dùng, không dùng `innerHTML` trực tiếp.

**Bài 8:** Một cách viết:

~~~js
// format-title.js
export function formatTitle(text) {
  return "Bài học: " + text;
}
~~~

~~~js
// main.js
import { formatTitle } from "./format-title.js";

const heading = document.getElementById("title");
if (heading) {
  heading.textContent = formatTitle("HTML cơ bản");
}
~~~

HTML:

~~~html
<h1 id="title">HTML cơ bản</h1>
<script type="module" src="/js/main.js"></script>
~~~

Dependency được thể hiện bằng `import`; module loader không cần một thẻ async riêng cho tệp format đứng trước theo thứ tự HTML.

**Bài 9:** Không bảo đảm với hai dynamic scripts mặc định. Với nhóm classic external dynamically inserted scripts và khi thực sự cần thứ tự, có thể đặt `script.async = false` **trước lúc chèn**, hoặc dùng một quy trình tải script tường minh theo thứ tự. Không suy ra quy tắc y hệt cho module hoặc các tác vụ bất đồng bộ bên trong script.

**Bài 10 – HTML-first:**

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Học HTML và JavaScript</title>
  <script src="/js/optional-highlights.js" async></script>
</head>
<body>
  <main>
    <h1>Học cách tải JavaScript</h1>
    <p>
      Nội dung quan trọng đã có trong HTML, không phụ thuộc
      vào script để tạo tiêu đề hay liên kết.
    </p>
    <a href="/lessons/script-loading">Đọc bài học</a>
  </main>
</body>
</html>
~~~

Script có thể bổ sung đánh dấu từ khóa, phần chẩn đoán hoặc tiện ích không bắt buộc. Tệp HTML vẫn đọc được nếu script bị chặn; URL đích phải được cấu hình tồn tại trong sản phẩm thật.

**Bài 11:** Một ma trận có thể dùng:

| Ca | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| 1 | A tải và chạy trước B | Hai tiện ích vận hành. |
| 2 | B tải và chạy trước A | Hai tiện ích vẫn vận hành. |
| 3 | A bị chặn | B hoạt động; có nội dung dự phòng cho A. |
| 4 | B bị chặn | A hoạt động; có nội dung dự phòng cho B. |
| 5 | Cả hai bị chặn | Nội dung và liên kết HTML chính vẫn dùng được. |
| 6 | JavaScript bị tắt | Trang không trắng; các hành động native còn phù hợp. |
| 7 | CSS bị chặn | Cấu trúc, tên nút và thứ tự đọc vẫn có nghĩa. |
| 8 | Mạng chậm, cache lạnh | Không có exception do thiếu node/biến, các phần bổ sung có thể đến muộn. |

**Bài 12:** Tải xong nghĩa là có tài nguyên; thực thi nghĩa là mã được đánh giá; `setup()` gắn listener nghĩa là tính năng đã được khởi tạo tới bước đăng ký hành vi; thao tác thành công nghĩa là người dùng đã kích hoạt và ứng dụng xử lý đúng. Script có thể tải nhưng lỗi cú pháp, chạy nhưng không thấy DOM, gắn listener nhưng handler lỗi, hoặc xử lý UI nhưng server thất bại. Do đó, **không thể dùng một mốc để chứng minh toàn bộ quy trình đã thành công**.

**Bài 13:** (1) Mạng có thể chậm hơn 100 ms; (2) A có thể tải lỗi/được chặn; (3) A có thể đã tải nhưng lỗi runtime hoặc phần khởi tạo riêng chưa xong; (4) trì hoãn khi A đã sẵn sàng là vô ích. Thay bằng module import, defer theo thứ tự cho classic scripts, hoặc một Promise khởi tạo/ready chính thức.

**Bài 14:** Giữ analytics async nếu nó thực sự độc lập, còn hai script cấu hình/ứng dụng dùng defer có thứ tự:

~~~html
<script src="/js/analytics.js" async></script>
<script src="/js/config.js" defer></script>
<script src="/js/app.js" defer></script>
~~~

Trong ví dụ parser-inserted classic scripts, config/app thực thi theo thứ tự defer; analytics có thể chạy trước, giữa hoặc sau chúng mà không ảnh hưởng chức năng nếu nó **thật sự độc lập**. Một phương án hiện đại hơn là để `app.js` là module entry và import config trực tiếp.

## 20. Checklist trước khi xuất bản

- [ ] Mỗi `<script async>` đã được đánh giá là **thật sự độc lập** với các script khác.
- [ ] Không dựa vào thứ tự thẻ HTML để suy ra thứ tự chạy của nhiều classic external async scripts.
- [ ] Đã phân biệt tải song song với việc JavaScript thực thi trong môi trường trình duyệt.
- [ ] Đã phân biệt HTML parser gặp script, tài nguyên tải xong, mã thực thi và DOM được dựng.
- [ ] Script async không truy vấn phần tử DOM chưa được parse mà thiếu cơ chế chờ phù hợp.
- [ ] Nếu dùng `DOMContentLoaded` trong async script, có nhánh xử lý khi sự kiện **đã phát**.
- [ ] Không coi `DOMContentLoaded` là điểm mọi async script hoặc API đã hoàn tất.
- [ ] Không dùng `window.load` như bằng chứng mọi tác vụ bất đồng bộ của ứng dụng đã sẵn sàng.
- [ ] Script không đọc biến/hàm do script async khác tạo nếu chưa có quy trình phụ thuộc rõ.
- [ ] Những side effects lên vùng DOM chung đã được đánh giá như một dạng phụ thuộc.
- [ ] Khi cần thứ tự classic external scripts parser-inserted, đã cân nhắc `defer` theo đúng thứ tự.
- [ ] Khi dùng module, phụ thuộc được khai báo bằng `import` thay vì giả định thứ tự hai entry script.
- [ ] Nếu dùng `async` trên module, hiểu nó không bảo đảm thứ tự giữa các graph module độc lập.
- [ ] Không dùng `setTimeout` cố định để “đợi” một script hoặc thư viện khác tải xong.
- [ ] Không viết `async="false"` để cố tắt Boolean attribute trong HTML.
- [ ] Không mong `async`/`defer` trên classic inline script không có src tạo hành vi của external scripts.
- [ ] Không gắn `async defer` rồi kỳ vọng thứ tự defer khi async có hiệu lực.
- [ ] Với dynamic scripts, đã hiểu cơ chế async mặc định và cách xử lý có thứ tự khi thật sự cần.
- [ ] Không nhầm sự kiện `load` của script với Promise khởi tạo ứng dụng bất đồng bộ đã hoàn thành.
- [ ] Đã xác định đường xử lý khi script lỗi HTTP, bị CSP chặn, lỗi cú pháp hoặc ném exception.
- [ ] HTML ban đầu có heading, đoạn mô tả, liên kết/form/chi tiết nội dung cần thiết.
- [ ] Chức năng điều hướng dùng `<a href>`, không chỉ dựa vào nút có handler từ async script.
- [ ] Không để người dùng mắc kẹt trong trạng thái “Đang tải…” vô hạn khi tiện ích phụ thất bại.
- [ ] Thông báo đã lưu/đã hoàn thành chỉ xuất hiện khi nghiệp vụ thật sự thành công.
- [ ] Các nút, liên kết có tên rõ nghĩa, thứ tự DOM/Tab hợp lý và chỉ báo focus thấy được.
- [ ] Script không dùng `innerHTML` không an toàn với dữ liệu chưa tin cậy.
- [ ] Đã thử Network throttling, cache khác nhau và log **thực thi** ngoài timing của request.
- [ ] Đã thử ít nhất hai thứ tự chạy: A trước B và B trước A.
- [ ] Đã thử chặn A, chặn B, chặn cả hai và tắt JavaScript.
- [ ] Đã thử tắt CSS để chắc chắn nội dung chính và cấu trúc HTML vẫn đọc được.
- [ ] Các đường dẫn `src` và `href` thực tế được phục vụ đúng, không chỉ đúng trong bản minh họa.
- [ ] Trang vẫn hữu ích khi script tải chậm, lỗi hoặc không được thực thi.

**Ghi nhớ:** **`async` phù hợp với những script độc lập và không mang lời hứa về thứ tự thực thi theo thứ tự HTML.** Nếu B cần A, hãy khai báo và quản lý phụ thuộc bằng cơ chế thích hợp như `defer` theo thứ tự cho classic external scripts, `import` của ES modules hoặc quy trình khởi tạo tường minh. Nếu script cần DOM, hãy xử lý tình huống nó chạy cả trước lẫn sau khi HTML parse xong. Luôn để nội dung cốt lõi trong HTML có ngữ nghĩa để trang WEB_HTML vẫn đọc và dùng được khi mạng chậm hoặc JavaScript gặp lỗi.
