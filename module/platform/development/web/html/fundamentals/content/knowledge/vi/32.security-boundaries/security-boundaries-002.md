# Escape nội dung theo ngữ cảnh HTML thay vì ghép chuỗi không kiểm soát

Một ứng dụng có thể hiển thị tên người dùng, tiêu đề bài viết, đường dẫn, kết quả tìm kiếm hoặc phản hồi từ máy chủ bên trong HTML. Những giá trị này là **dữ liệu**. Nếu ghép trực tiếp chúng vào chuỗi HTML, trình duyệt có thể diễn giải một phần dữ liệu thành **thẻ, thuộc tính hoặc mã có khả năng thực thi**. Kết quả có thể chỉ là giao diện hỏng, nhưng cũng có thể tạo lỗ hổng **cross-site scripting (XSS)**.

Trong mô-đun **WEB_HTML**, chương **Ranh giới bảo mật** gắn việc viết tài liệu đúng ngữ nghĩa và dễ tiếp cận với cách trình duyệt phân tích HTML, tạo DOM, tải liên kết, biểu mẫu và tài nguyên. Bài này trình bày cách giữ ranh giới giữa dữ liệu không đáng tin cậy và cú pháp HTML: **chọn cách đưa dữ liệu vào dựa trên ngữ cảnh sử dụng**, ưu tiên API DOM và công cụ tạo mẫu tự escape, đồng thời kiểm tra riêng những giá trị có ý nghĩa điều hướng hoặc thực thi.

## 1. Vấn đề nằm ở ranh giới giữa dữ liệu và mã đánh dấu

Xét ứng dụng cho phép người dùng nhập tên hiển thị:

~~~text
Tên hiển thị: <strong>Minh</strong>
~~~

Nếu hệ thống muốn hiển thị nguyên văn tên, người đọc phải thấy cả ký tự `<`, `>` và chữ `strong`. Nhưng khi nội dung được ghép vào HTML:

~~~js
const name = '<strong>Minh</strong>'; // Dữ liệu người dùng.
const html = '<p>Xin chào ' + name + '</p>';
container.innerHTML = html; // Không an toàn cho dữ liệu chưa xử lý.
~~~

Trình phân tích HTML hiểu `<strong>Minh</strong>` là phần tử HTML. Dữ liệu đã vượt qua ranh giới để trở thành mã đánh dấu. Một giá trị độc hại hơn có thể tạo phần tử mang sự kiện, liên kết nguy hiểm hoặc những cấu trúc ngoài ý muốn.

**Nguyên tắc:** không quyết định mức độ an toàn chỉ dựa trên việc dữ liệu có “trông giống mã” hay không. Bất kỳ giá trị nào có thể bị thay đổi bởi người dùng, API, cơ sở dữ liệu, URL, nội dung nhập từ hệ thống khác hoặc dữ liệu đã lưu trước đó đều cần được xử lý đúng ở nơi đưa vào tài liệu. Dữ liệu được lưu trong cơ sở dữ liệu chưa tự động trở nên an toàn.

### Vì sao phải xét ngữ cảnh?

Cùng một chuỗi `"abc"` có thể được đưa vào:

- **Văn bản HTML:** `<p>...</p>`.
- **Giá trị thuộc tính:** `<input value="...">`.
- **Địa chỉ liên kết:** `<a href="...">`.
- **JavaScript:** `<script>const x = "...";</script>`.
- **CSS:** `<style>...</style>` hoặc thuộc tính `style`.
- **HTML con:** nội dung `iframe srcdoc` hoặc chuỗi đưa qua `innerHTML`.

Mỗi vị trí có bộ quy tắc phân tích khác nhau. Không có một phép `escape()` chung bảo đảm an toàn cho mọi trường hợp.

## 2. Phân biệt các ngữ cảnh khi hiển thị dữ liệu

| Đích chứa dữ liệu | Cách làm nên dùng | Lưu ý bảo mật |
| --- | --- | --- |
| Văn bản trong phần tử HTML | `textContent` hoặc autoescape văn bản của template engine | Các ký tự như `<` và `&` phải được coi là chữ, không tạo thẻ. |
| Thuộc tính HTML bình thường, tên cố định | DOM property/`setAttribute` trên **tên thuộc tính tin cậy**, hoặc escape giá trị trong template có dấu nháy | Escape giá trị **không** khiến tên thuộc tính do người dùng đặt thành an toàn. |
| URL trong `href`/`src` | Phân tích và kiểm tra URL theo quy tắc ứng dụng, sau đó gán qua DOM hoặc escape theo ngữ cảnh thuộc tính | HTML escape không chặn `javascript:` hay một đích đáng ngờ. |
| JavaScript, handler `onclick` | **Không nội suy** dữ liệu vào mã JS; dùng script riêng và truyền dữ liệu qua DOM/API an toàn | Escape HTML không phải escape cho chuỗi JavaScript. |
| CSS hoặc thuộc tính `style` | Dùng class/giá trị đã định nghĩa trước; kiểm tra loại và miền giá trị | Dữ liệu tùy ý không nên trở thành đoạn CSS hay selector. |
| HTML có chủ ý từ người biên tập | Dùng chính sách cho phép markup và bộ lọc HTML chuyên dụng đã kiểm thử | Lọc HTML (sanitization) khác với escape thành văn bản. |

**Escape** biến những ký tự có ý nghĩa cú pháp thành biểu diễn chỉ dùng để hiển thị dữ liệu. **Sanitize** phân tích nội dung HTML và loại bỏ hoặc thay đổi các thành phần không được phép. **Validate** kiểm tra giá trị có đúng định dạng, miền giá trị và chính sách của ứng dụng hay không. Ba công việc liên quan nhưng không thay thế nhau.

## 3. Escape văn bản HTML và giá trị thuộc tính

### Văn bản nằm giữa các thẻ

Ví dụ, người dùng nhập:

~~~text
Mai & Nam <3 HTML
~~~

Muốn hiển thị nguyên văn trong một đoạn văn HTML, có thể xuất:

~~~html
<p>Mai &amp; Nam &lt;3 HTML</p>
~~~

Trình duyệt hiển thị thành `Mai & Nam <3 HTML`. Các character references `&amp;`, `&lt;`, `&gt;` mô tả ký tự văn bản; chúng không tạo lại thẻ HTML từ chuỗi được escape.

Các ký tự thường gặp:

| Ký tự gốc | Character reference | Công dụng |
| --- | --- | --- |
| `&` | `&amp;` | Tránh dấu `&` bị hiểu là mở đầu một character reference. |
| `<` | `&lt;` | Tránh mở một thẻ hoặc đoạn đánh dấu. |
| `>` | `&gt;` | Thường escape để nhất quán, dù không phải mọi vị trí văn bản đều bắt buộc. |
| `"` | `&quot;` | Bảo vệ giá trị thuộc tính được bao bằng nháy kép. |
| `'` | `&#39;` | Bảo vệ giá trị thuộc tính được bao bằng nháy đơn. |

Bảng trên áp dụng cho **nội dung HTML thông thường và thuộc tính có dấu nháy**, không phải quy trình riêng cho JS, CSS hay URL. Có thể dùng UTF-8 để ghi trực tiếp tiếng Việt và emoji; không cần biến mọi ký tự Unicode thành entity.

Nếu tự viết một hàm escape khi tạo HTML trên máy chủ, cần thay `&` cùng các ký tự HTML đặc biệt mà **không double escape** dữ liệu đã được xử lý:

~~~js
function escapeHtml(value) {
  const entities = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  };

  return String(value).replace(/[&<>"']/g, character => entities[character]);
}

escapeHtml('Mai & Nam <3');
// "Mai &amp; Nam &lt;3"
~~~

Đây là minh họa cho **ngữ cảnh văn bản và giá trị thuộc tính HTML được đặt trong dấu nháy**. Trên ứng dụng thực, ưu tiên chức năng escape đã được kiểm thử của template engine hoặc thư viện render. Tránh escape nhiều lần: chạy lại hàm trên `&amp;` sẽ tạo `&amp;amp;`, khiến người dùng nhìn thấy `&amp;`.

### Thuộc tính phải được đặt trong dấu nháy

Sai:

~~~html
<!-- Giá trị name do người dùng nhập; không được ghép trực tiếp. -->
<input name="displayName" value=GIÁ_TRỊ_TỪ_NGƯỜI_DÙNG>
~~~

Trong ngữ cảnh thuộc tính không có nháy, khoảng trắng, dấu `=` và các ký tự khác có thể làm thay đổi cách phân tích. Quy tắc dễ kiểm soát hơn là luôn đặt giá trị động trong **nháy kép**, rồi escape đúng nội dung:

~~~html
<!-- Đầu vào gốc: An "Chuyên gia" & bạn bè -->
<input
  name="displayName"
  value="An &quot;Chuyên gia&quot; &amp; bạn bè"
>
~~~

Trình duyệt đọc giá trị thuộc tính thành `An "Chuyên gia" & bạn bè`. Nếu đây là biểu mẫu, vẫn cần một `<label>` liên kết với `<input>` trong HTML thực tế; escape dữ liệu không thay thế yêu cầu ngữ nghĩa và khả năng tiếp cận.

Quan trọng: **không cho dữ liệu bên ngoài quyết định tên thẻ hoặc tên thuộc tính**, chẳng hạn ghép tên thuộc tính từ đầu vào người dùng. Nếu cần bật/tắt một thuộc tính như `disabled`, dùng nhánh logic với các tên thuộc tính cố định được chương trình kiểm soát.

## 4. Ưu tiên API DOM tự đưa dữ liệu vào đúng vai trò

Khi làm việc trong trình duyệt, cách đơn giản nhất để đưa một chuỗi vào vị trí văn bản là gán `textContent`. Trình duyệt tự tạo nút văn bản, nên không cần tự biến `<` thành `&lt;`.

~~~html
<p id="loi-chao"></p>
<script>
  const displayName = '<strong>Minh</strong> & bạn bè';
  const greeting = document.querySelector("#loi-chao");

  greeting.textContent = "Xin chào " + displayName;
</script>
~~~

Người dùng thấy chữ `<strong>Minh</strong> & bạn bè`, không thấy chữ “Minh” được in đậm. `textContent` không phân tích chuỗi thành phần tử HTML.

Khi cần cấu trúc HTML, **tạo phần tử bằng API DOM với tên thẻ do chương trình định nghĩa**:

~~~js
const name = '<strong>Minh</strong> & bạn bè';

const card = document.createElement("article");
const heading = document.createElement("h2");
heading.textContent = "Thành viên";
const paragraph = document.createElement("p");
paragraph.textContent = name;

card.append(heading, paragraph);
document.querySelector("#danh-sach").append(card);
~~~

Các API và thuộc tính nên phân biệt:

- **Dành cho văn bản:** `textContent`, `document.createTextNode()`; `value` khi đặt giá trị điều khiển biểu mẫu.
- **Dành cho cấu trúc:** `createElement()`, `append()`, `replaceChildren()` với các nút do chương trình tạo.
- **Cần kiểm soát chặt khi nhận chuỗi:** `innerHTML`, `outerHTML`, `insertAdjacentHTML()`, `document.write()` vì chúng khiến trình duyệt **phân tích chuỗi thành HTML**.
- **Dành cho thuộc tính:** `setAttribute()` hoặc DOM property với **tên thuộc tính đã chọn trước**; riêng giá trị URL phải được xác thực như phần kế tiếp.

Không áp dụng quy tắc “escape mọi chuỗi rồi mới gán `textContent`”: làm như vậy khiến người dùng nhìn thấy các ký tự entity như `&lt;` thay vì dấu `<`, bởi `textContent` đã xử lý an toàn việc hiển thị văn bản.

## 5. URL phải được kiểm tra ý nghĩa trước khi đưa vào `href` hoặc `src`

Hãy xét một liên kết tạo từ dữ liệu bên ngoài:

~~~html
<a href="GIÁ_TRỊ_TỪ_API">Xem tài liệu</a>
~~~

Dù một giá trị đã được escape để không thoát khỏi dấu nháy HTML, một URL có scheme nguy hiểm vẫn có thể xuất hiện, ví dụ chuỗi bắt đầu bằng `javascript:`. **HTML escaping bảo vệ cú pháp thuộc tính, nhưng không quyết định URL có được phép điều hướng tới hay không.**

Ví dụ khi tạo liên kết bằng JavaScript:

~~~js
function safeWebUrl(raw, baseUrl = location.origin) {
  try {
    const url = new URL(String(raw), baseUrl);

    if (url.protocol !== "http:" && url.protocol !== "https:") {
      return null;
    }

    return url;
  } catch {
    return null;
  }
}

function makeDocumentLink(rawUrl, label) {
  const url = safeWebUrl(rawUrl);
  if (url === null) {
    return null; // Không tạo liên kết với URL không hợp lệ.
  }

  const anchor = document.createElement("a");
  anchor.href = url.href;
  anchor.textContent = label;
  return anchor;
}

const link = makeDocumentLink("/huong-dan", "Xem hướng dẫn");
if (link) document.querySelector("#tai-lieu").append(link);
~~~

Ví dụ trên cho phép URL có giao thức HTTP hoặc HTTPS, kể cả khi trỏ ra ngoài website. Nếu ứng dụng chỉ cho phép liên kết nội bộ, **cần thêm kiểm tra origin hoặc danh sách host được phép**. Không dùng phép kiểm tra chuỗi sơ sài như `raw.startsWith("https")`: cách đó không thay thế bộ phân tích URL và chính sách đích truy cập.

Nếu URL được xây bằng tham số người dùng, dùng `URL` và `URLSearchParams` để mã hóa **thành phần URL**, ví dụ:

~~~js
const searchUrl = new URL("/tim-kiem", location.origin);
searchUrl.searchParams.set("q", 'HTML & "an toàn"');
// Tham số q được mã hóa theo cú pháp URL.
~~~

**Mã hóa URL** phục vụ phân tách đường dẫn, query và fragment; **escape HTML** phục vụ phân tách thẻ/thuộc tính; **kiểm tra URL** phục vụ chính sách điều hướng. Ba bước không đồng nghĩa. Khi đưa URL đã được kiểm tra vào một chuỗi HTML trên máy chủ, vẫn cần escape thuộc tính HTML; khi gán vào `anchor.href` qua DOM, không cần tự HTML-escape giá trị đó.

Tùy ứng dụng, URL bên ngoài còn cần hiển thị rõ đích đến để người dùng nhận biết. Nếu dùng `target="_blank"`, đặt chính sách `rel` phù hợp như `noopener noreferrer` khi cần, nhưng đây không phải cách ngăn URL có scheme bị cấm.

## 6. Không đưa dữ liệu vào script, handler hoặc CSS dưới dạng chuỗi

Có những ngữ cảnh mà escape HTML là **không đủ**:

~~~html
<!-- Không dùng mô hình nội suy dữ liệu không tin cậy vào mã. -->
<button onclick="XỬ_LÝ_DỮ_LIỆU_ĐỘNG">Chọn</button>
<script>
  // Không ghép dữ liệu người dùng thành JavaScript tại đây.
</script>
<style>
  /* Không ghép chuỗi đầu vào thành quy tắc CSS tại đây. */
</style>
~~~

Các bộ phân tích HTML, JavaScript và CSS dùng ngữ pháp khác nhau. Ngay cả khi đã escape dấu nháy kiểu HTML, giá trị nằm trong handler `onclick` còn phải được hiểu theo cú pháp JavaScript. Chuỗi `</script>` cũng có ý nghĩa với bộ phân tích HTML bên ngoài, kể cả khi người viết tưởng nó chỉ là nội dung bên trong một chuỗi JavaScript.

**Cách tổ chức nên dùng:**

~~~html
<button id="chon-muc" type="button">Chọn mục</button>
<p id="ket-qua" aria-live="polite"></p>
<script src="/assets/app.js" defer></script>
~~~

~~~js
// Ví dụ nội dung /assets/app.js
const button = document.querySelector("#chon-muc");
const output = document.querySelector("#ket-qua");

// Trong ứng dụng thật, nhãn có thể đến từ API hoặc một trường biểu mẫu.
const label = '<b>Mục đầu tiên</b>';

button.addEventListener("click", () => {
  output.textContent = "Đã chọn: " + label;
});
~~~

Ở đây, mã JavaScript ở trong tệp riêng, tên phần tử và hành động được lập trình cố định, còn giá trị động được hiển thị dưới dạng văn bản.

Với CSS, dùng lớp đã được định nghĩa hoặc kiểm tra giá trị theo miền cho phép:

~~~js
const colorChoice = "warning"; // Ví dụ dữ liệu nhận được.

const allowedClasses = {
  info: "notice-info",
  warning: "notice-warning",
  success: "notice-success"
};

const element = document.querySelector("#thong-bao");
element.classList.add(allowedClasses[colorChoice] ?? "notice-info");
~~~

Không nhận một chuỗi CSS bất kỳ từ người dùng rồi đưa vào `style` hoặc `<style>`. Với kích thước hoặc màu cần tùy biến, kiểm tra kiểu, dải giá trị và định dạng cụ thể trước khi đặt DOM property. Cũng cần bảo vệ những ngữ cảnh HTML đặc biệt khác như `iframe srcdoc` — về bản chất nội dung `srcdoc` là cả một tài liệu HTML, không phải một thuộc tính văn bản vô hại.

## 7. Kết xuất phía máy chủ: template autoescape và kiểm soát URL

Khi máy chủ dựng HTML, engine tạo mẫu thường có chế độ **autoescape**: giá trị nội suy vào vị trí văn bản/thuộc tính được chuyển thành nội dung hiển thị an toàn. Cần biết rõ cú pháp và mặc định của engine đang dùng, bởi một số engine cho phép tắt escape hoặc đánh dấu nội dung “an toàn”.

Ví dụ minh họa cú pháp template giả định có autoescape bật:

~~~html
<article>
  <h2>{{ articleTitle }}</h2>
  <p>{{ articleSummary }}</p>
  <a href="{{ validatedDocumentUrl }}">Đọc tài liệu</a>
</article>
~~~

Trong ví dụ, `articleTitle` và `articleSummary` phải được escape theo vị trí HTML do template engine đảm nhiệm. `validatedDocumentUrl` **còn phải được xác thực chính sách URL từ trước**; autoescape không kiểm tra nội dung `href` có an toàn hay dẫn tới website được phép. Cú pháp `{{ ... }}` chỉ minh họa, không ngụ ý mọi template engine đều dùng cú pháp này hoặc bật autoescape mặc định.

Những rủi ro thường gặp ở lớp template:

1. Dùng cú pháp “xuất HTML thô”, “unescaped output” hoặc đánh dấu giá trị là trusted/safe chỉ vì đã lấy dữ liệu từ cơ sở dữ liệu.
2. Nội suy dữ liệu vào **tên thẻ, tên thuộc tính**, mảnh CSS/JavaScript hoặc đoạn thuộc tính không có dấu nháy.
3. Escape toàn bộ dữ liệu từ lúc nhập hoặc lưu rồi escape tiếp khi hiển thị, dẫn đến lỗi double escape và khó kiểm soát các ngữ cảnh sử dụng sau này.
4. Tin rằng autoescape có thể thay thế việc kiểm tra scheme URL, kiểm tra phân quyền, validation nghiệp vụ hoặc bảo vệ ở phía máy chủ.

Thiết kế dễ bảo trì là **lưu dữ liệu gốc theo chuẩn dữ liệu**, xác thực kiểu và quy tắc nghiệp vụ tại ranh giới đầu vào, rồi **escape ở thời điểm đưa ra từng ngữ cảnh HTML**. Với nội dung văn bản, ưu tiên template có autoescape; với URL, xác thực URL trước rồi để template escape khi kết xuất; với mã JavaScript/CSS, thay đổi cách truyền dữ liệu thay vì cố dùng một hàm escape đa năng.

## 8. Khi người dùng được phép nhập HTML có định dạng

Một trình soạn thảo bài viết đôi khi cho phép chữ đậm, danh sách, liên kết hoặc tiêu đề. Nếu dùng `textContent` thì mọi thẻ đều hiện nguyên văn; nếu dùng `innerHTML` với nội dung thô thì có nguy cơ XSS.

Khi **thực sự cần HTML có định dạng**:

1. Xác định danh sách thẻ/thuộc tính được phép theo nhu cầu bài viết, ví dụ đoạn văn, nhấn mạnh, danh sách và liên kết an toàn.
2. Dùng **bộ thư viện sanitize HTML chuyên dụng, đang được duy trì**, áp dụng cấu hình phù hợp trước khi đưa kết quả tới điểm phân tích HTML.
3. Với `href`/`src`, vẫn bảo đảm chính sách URL cho phép; không bật các thẻ hay thuộc tính có thể tạo mã thực thi khi không cần.
4. Không ghép thêm nội dung chưa được kiểm tra vào kết quả đã sanitize; thay đổi HTML sau bước lọc có thể tạo lỗ hổng mới.
5. Kiểm thử nội dung phức tạp và các trình duyệt mục tiêu; cân nhắc thực hiện xử lý ở ranh giới tin cậy của hệ thống, tùy kiến trúc ứng dụng.

Không nên tự viết một bộ lọc dựa trên vài regex để “xóa `<script>`” rồi cho phép các thẻ còn lại. HTML có nhiều cách biểu diễn, thuộc tính sự kiện, URL và quy tắc phân tích; lọc một chuỗi con không đồng nghĩa đã loại bỏ các trường hợp nguy hiểm.

Các biện pháp như **Content Security Policy (CSP)** và, nơi được hỗ trợ, **Trusted Types**, có thể giảm tác động hoặc hạn chế việc truyền chuỗi vào các điểm phân tích HTML nguy hiểm. Chúng là **lớp phòng vệ bổ sung**, không thay thế cách đưa dữ liệu vào đúng ngữ cảnh, kiểm tra URL và sanitization khi cho phép HTML thô.

## 9. Ví dụ ứng dụng: tên, mô tả và liên kết trong thẻ tài liệu

Yêu cầu: hiển thị danh sách tài liệu lấy từ API. Mỗi mục có `title`, `description`, `url`. Dữ liệu có thể chứa dấu tiếng Việt, `&`, `<`, dấu nháy hoặc một URL không được phép.

**Cách làm gây rủi ro:**

~~~js
function renderUnsafe(item) {
  return '<article><h2>' + item.title + '</h2><p>' +
    item.description + '</p><a href="' + item.url +
    '">Mở tài liệu</a></article>';
}

document.querySelector("#documents").innerHTML =
  items.map(renderUnsafe).join("");
~~~

Chỉ cần một giá trị có cú pháp HTML, cấu trúc hoặc thuộc tính mong muốn có thể bị thay đổi. Đây là ví dụ **không nên triển khai**.

**Cách làm có ranh giới rõ ràng:**

~~~html
<section aria-labelledby="document-heading">
  <h2 id="document-heading">Tài liệu tham khảo</h2>
  <div id="documents"></div>
</section>
~~~

~~~js
function allowedDocumentUrl(raw) {
  try {
    const url = new URL(String(raw), location.origin);
    if (!["http:", "https:"].includes(url.protocol)) return null;
    return url;
  } catch {
    return null;
  }
}

function renderDocument(item) {
  const article = document.createElement("article");

  const title = document.createElement("h3");
  title.textContent = String(item.title ?? "");

  const summary = document.createElement("p");
  summary.textContent = String(item.description ?? "");

  article.append(title, summary);

  const url = allowedDocumentUrl(item.url);
  if (url !== null) {
    const anchor = document.createElement("a");
    anchor.href = url.href;
    anchor.textContent = "Mở tài liệu";
    article.append(anchor);
  } else {
    const notice = document.createElement("p");
    notice.textContent = "Liên kết hiện không khả dụng.";
    article.append(notice);
  }

  return article;
}

const items = [
  {
    title: 'HTML & "bảo mật"',
    description: "Giữ nguyên chuỗi <strong> khi hiển thị.",
    url: "/html/an-toan"
  },
  {
    title: "Nguồn chưa kiểm chứng",
    description: "Liên kết có giao thức bị từ chối.",
    url: "javascript:alert(1)"
  }
];

const container = document.querySelector("#documents");
container.replaceChildren(...items.map(renderDocument));
~~~

Kết quả mong muốn:

- Tiêu đề `HTML & "bảo mật"` và chuỗi `<strong>` hiển thị đúng dưới dạng văn bản.
- Chỉ liên kết có URL được chấp nhận mới được tạo; mục chứa `javascript:` hiện thông báo thay thế.
- Mỗi `article` có tiêu đề và mô tả với cấu trúc rõ ràng cho người đọc và công cụ hỗ trợ.
- Khi API trả dữ liệu chậm hoặc thất bại, ứng dụng vẫn có thể giữ `<section>`, tiêu đề và thông báo trạng thái được dựng từ HTML sẵn có. Việc bảo vệ dữ liệu và giữ trang dùng được khi gặp lỗi là hai yêu cầu cần kết hợp.
- Nếu `url` được phép dẫn sang website bên ngoài, cần bổ sung chính sách đích tin cậy khi yêu cầu sản phẩm đòi hỏi. Kiểm tra giao thức ở đây là mức cơ bản.

## 10. Các hiểu lầm dễ dẫn đến lỗi

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Dữ liệu đã được lưu trong database nên an toàn.” | Nội dung lưu trữ vẫn có thể chứa ký tự điều khiển cú pháp khi đưa vào HTML. |
| “Chỉ cần thay `<` bằng `&lt;`.” | Cần xử lý theo **vị trí**: văn bản, thuộc tính, URL và các ngữ cảnh đặc biệt có quy tắc khác nhau. |
| “Đưa URL vào `setAttribute` là đủ.” | Gán DOM attribute tránh phá vỡ cú pháp HTML, nhưng URL vẫn phải qua kiểm tra scheme/đích. |
| “`JSON.stringify` là đủ để nhúng chuỗi vào `<script>`.” | Bộ phân tích HTML vẫn có thể nhận chuỗi đóng `</script>`; nên tách mã JS khỏi dữ liệu hoặc dùng cơ chế truyền dữ liệu chuyên dụng. |
| “Mọi giá trị đều phải HTML escape trước khi dùng `textContent`.” | `textContent` đã tạo văn bản an toàn; escape trước có thể khiến entity bị hiển thị nguyên văn. |
| “CSP sẽ tự khắc phục HTML ghép chuỗi nguy hiểm.” | CSP hỗ trợ giảm rủi ro, nhưng lỗi phân tách dữ liệu và cú pháp vẫn tồn tại. |
| “Thay `innerHTML` bằng `innerText` là tương đương.” | `textContent` rõ ý nghĩa đưa dữ liệu thành text; `innerText` phụ thuộc cách hiển thị và có hành vi khác. |

## 11. Thực hành và tự đối chiếu

**Tình huống:** một trang thư viện dùng HTML để hiển thị đánh giá sách. API trả:

~~~json
{
  "reviewer": "An <b>Coder</b>",
  "comment": "Sách về HTML & bảo mật rất hữu ích.",
  "referenceUrl": "javascript:alert(1)"
}
~~~

Tập dữ liệu trên chỉ là **giá trị đầu vào để thử cách hiển thị**. Giả sử trang có vùng `<section id="reviews" aria-label="Đánh giá của độc giả"></section>`.

**Bài tập:**

1. Tạo một `<article>` chứa tên người đánh giá và bình luận, bảo đảm `<b>Coder</b>` được hiển thị nguyên văn, không thành thẻ in đậm.
2. Xây dựng logic cho liên kết “Xem nguồn”: chỉ xuất hiện nếu URL có giao thức `http:` hoặc `https:`; nếu không, hiện thông báo rõ ràng.
3. Giải thích vì sao `escapeHtml(referenceUrl)` rồi ghép vào `href` chưa đủ.
4. Nếu sản phẩm bắt buộc cho phép bình luận có chữ đậm và danh sách, bạn sẽ thay đổi cách xử lý ở bước nào?
5. Kiểm tra thêm dữ liệu chứa dấu nháy kép, nháy đơn, `&` và `<` ở cả tên lẫn bình luận. Quan sát DOM bằng DevTools để xác minh giá trị text không tạo thẻ lạ.

**Gợi ý đáp án:**

~~~js
const review = {
  reviewer: "An <b>Coder</b>",
  comment: "Sách về HTML & bảo mật rất hữu ích.",
  referenceUrl: "javascript:alert(1)"
};

const article = document.createElement("article");
const heading = document.createElement("h3");
heading.textContent = review.reviewer;

const comment = document.createElement("p");
comment.textContent = review.comment;

const linkUrl = allowedDocumentUrl(review.referenceUrl);

article.append(heading, comment);
if (linkUrl !== null) {
  const link = document.createElement("a");
  link.href = linkUrl.href;
  link.textContent = "Xem nguồn";
  article.append(link);
} else {
  const fallback = document.createElement("p");
  fallback.textContent = "Nguồn tham khảo không khả dụng.";
  article.append(fallback);
}

document.querySelector("#reviews").append(article);
~~~

Đoạn mã dùng hàm `allowedDocumentUrl` đã định nghĩa ở phần ví dụ trước. Kết quả hiển thị nguyên văn `An <b>Coder</b>`; liên kết `javascript:` bị bỏ qua. Nếu cần HTML có định dạng, nội dung đó phải đi qua một bước **sanitization chuyên dụng** với chính sách rõ ràng trước khi cho phép browser parse như HTML. Với liên kết, yêu cầu validation độc lập với HTML escape vì loại giao thức và điểm đến vẫn mang ý nghĩa điều hướng.

## Ghi nhớ

**Dữ liệu từ bên ngoài phải giữ vai trò dữ liệu cho tới khi được đặt vào đúng vị trí hiển thị.** Trong trình duyệt, dùng `textContent` để tạo văn bản, DOM API để tạo cấu trúc bằng tên thẻ/thuộc tính cố định. Khi tạo HTML bằng template, dùng autoescape theo ngữ cảnh; thuộc tính URL vẫn phải được kiểm tra chính sách. Không ghép dữ liệu không tin cậy thành JavaScript, CSS, handler sự kiện hoặc HTML thô. Khi cần hỗ trợ HTML do người dùng biên tập, dùng bộ lọc chuyên dụng có chính sách rõ ràng và kiểm thử phù hợp. Cách tổ chức này giúp giao diện HTML vừa có ý nghĩa, dễ tiếp cận, vừa hạn chế nguy cơ dữ liệu bị trình duyệt hiểu nhầm thành mã thực thi.
