# Sanitize nội dung rich text theo tập phần tử, thuộc tính cho phép

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

1. Giải thích vì sao **rich text lấy từ nguồn không tin cậy** phải được xử lý trước khi đưa vào HTML và DOM.
2. Phân biệt **văn bản thuần**, **HTML escaping**, **HTML sanitization**, **validation** và **phân quyền**; biết giới hạn của từng biện pháp.
3. Xây dựng chính sách **allowlist** rõ ràng: cho phép những **phần tử HTML nào**, những **thuộc tính nào trên từng loại phần tử**, những **URL nào** và lý do.
4. Nhận diện nhóm rủi ro thường gặp: script, thuộc tính `on*`, URL `javascript:`, nhúng iframe, SVG/MathML, `style`, form điều hướng, DOM clobbering và nội dung bị trình duyệt phân tích lại.
5. Dùng một **sanitizer đã được duy trì và kiểm thử**, ví dụ DOMPurify, thay vì tự xóa thẻ bằng biểu thức chính quy.
6. Hiển thị chuỗi chưa tin cậy dưới dạng **text** bằng `textContent`; chỉ đưa rich text đã qua chính sách vào DOM khi thực sự cần định dạng.
7. Giải thích tại sao phải kiểm tra cả **server-side** và **client-side**, đồng thời cập nhật thư viện, áp dụng CSP/Trusted Types như lớp bảo vệ bổ sung khi môi trường hỗ trợ.
8. Đưa ra quy trình kiểm thử bằng DevTools với dữ liệu hợp lệ, dữ liệu bị từ chối, URL lạ, nội dung lồng không hợp lệ và trường hợp script/sanitizer tải lỗi.
9. Giữ **HTML có ngữ nghĩa, dễ tiếp cận** và có phương án dự phòng để trang vẫn đọc được khi mạng chậm hoặc tài nguyên gặp lỗi.

Bài thuộc chương **Ranh giới bảo mật** của module **WEB_HTML**. Mục tiêu chung của module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên. Bảo mật rich text liên quan trực tiếp tới các mục tiêu đó, vì **dữ liệu người dùng** nếu bị hiểu nhầm thành **lệnh HTML/JavaScript** có thể thay đổi cây DOM và hành vi của trang.

## 1. Tình huống: ô bình luận cho phép in đậm, nhưng không cho phép chạy mã

Một diễn đàn học tập cho phép thành viên viết:

~~~html
<p>Bài học này <strong>rất hữu ích</strong>.</p>
<p>Đọc thêm tại <a href="/lessons/html">bài HTML</a>.</p>
~~~

Đây là **rich text**: văn bản có một số cấu trúc định dạng như đoạn, in đậm, danh sách và liên kết. Người quản trị muốn giữ những định dạng đó.

Nhưng thành viên cũng có thể gửi một chuỗi như:

~~~html
<p>Bình luận bình thường.</p>
<script>console.log("Không được chạy từ bình luận");</script>
~~~

Hoặc:

~~~html
<a href="javascript:alert('Không an toàn')">
  Mở bài học
</a>
~~~

Không được đưa nguyên xi những chuỗi này qua `innerHTML` vào trang. Nếu trình duyệt phân tích chúng như markup, nội dung không tin cậy có thể tác động lên hành vi của ứng dụng.

**Mục tiêu mong muốn:**

- Giữ `<p>`, `<strong>`, `<em>`, danh sách và liên kết được cho phép.
- Loại bỏ phần tử/thuộc tính nguy hiểm hoặc chuyển hướng xử lý theo chính sách rõ ràng.
- Từ chối URL không phù hợp, ngay cả khi thẻ `<a>` bản thân được cho phép.
- Không tự nhận là “an toàn tuyệt đối”: còn các ranh giới xác thực, phân quyền, nội dung, URL, tài nguyên và trình duyệt cần kiểm soát.

### Ranh giới tin cậy

~~~text
Người dùng / editor / API / database / Markdown
                  |
                  v
         Chuỗi nội dung KHÔNG TIN CẬY
                  |
                  v
   Parser + sanitizer được duy trì, có allowlist
                  |
                  v
    Kiểm soát URL / thuộc tính / chính sách riêng
                  |
                  v
       DOM nhận các node đã được chấp thuận
                  |
                  v
        Trình duyệt render nội dung
~~~

Một cơ sở dữ liệu “nội bộ” **không tự khiến dữ liệu đáng tin**. Nội dung có thể bắt nguồn từ người dùng, bản import cũ, API bên thứ ba hoặc một bước xử lý bị lỗi. Hãy coi dữ liệu rich text là **không tin cậy cho tới khi được xử lý đúng tại ranh giới đưa vào HTML**.

## 2. Phân biệt text, HTML escaping, sanitization và validation

Các thao tác sau có liên quan nhưng **không thay thế cho nhau**.

| Hoạt động | Đầu vào và đầu ra | Khi nào dùng | Giới hạn |
| --- | --- | --- | --- |
| Hiển thị text thuần | Chuỗi được hiển thị như ký tự, không parse HTML. | Tên người dùng, nhãn, trạng thái, đoạn không cần định dạng. | Không giữ in đậm/liên kết dưới dạng HTML. |
| HTML escaping/encoding | Biến ký tự cú pháp `<`, `&`, dấu nháy... thành biểu diễn phù hợp theo **ngữ cảnh**. | Chèn dữ liệu vào HTML text/attribute qua template server. | Cần chọn đúng ngữ cảnh; không phải bộ lọc tag cho rich text. |
| HTML sanitization | Parse HTML và giữ/chỉnh các phần được **chính sách cho phép**, loại cấu trúc nguy hiểm. | Bình luận rich text, mô tả CMS, HTML chuyển từ Markdown. | Cần thư viện đáng tin, policy và kiểm thử. |
| Validation | Kiểm tra định dạng, độ dài, cấu trúc và quy tắc nghiệp vụ của dữ liệu. | Form/API nhận rich text, độ dài giới hạn, yêu cầu phải có nội dung. | Dữ liệu “hợp lệ” về nghiệp vụ vẫn có thể không an toàn để render. |
| Authorization | Kiểm tra ai được xem/sửa/đăng nội dung. | Bình luận riêng tư, tài liệu có quyền. | Không loại bỏ XSS nếu người có quyền gửi HTML độc hại. |

### 2.1. Khi không cần rich text, dùng text

HTML:

~~~html
<p id="comment"></p>
~~~

JavaScript:

~~~js
const comment = document.getElementById("comment");
const userText = "<strong>Đây là chữ</strong>";

comment.textContent = userText;
~~~

Trình duyệt hiển thị đúng các dấu `<strong>` như **ký tự**. Nó **không tạo phần tử `strong`** và không diễn giải chuỗi người dùng là HTML.

### 2.2. HTML escaping trong bản mẫu server

Nếu server muốn đưa một tên vào nội dung văn bản:

~~~html
<p>Xin chào, &lt;người học&gt;!</p>
~~~

HTML parser tạo ra chữ `Xin chào, <người học>!` trong DOM. Dấu `<` không được hiểu là mở thẻ vì trong source nó đã được escape.

Nhưng **escape theo ngữ cảnh** vẫn quan trọng: dữ liệu đặt vào text node, giá trị thuộc tính, URL, CSS hoặc JavaScript string không có cùng quy tắc. Đừng dùng một hàm escape HTML text rồi mặc định nó an toàn cho mọi sink.

### 2.3. Sanitization khi cần giữ định dạng

Với:

~~~html
<p>Chào <strong>bạn</strong>.</p>
~~~

Ta muốn giữ element `p`/`strong`. Không thể dùng `textContent` nếu yêu cầu là **render in đậm**. Thay vào đó, sử dụng sanitizer theo allowlist để tạo nội dung DOM phù hợp.

**Sanitization không phải “xóa tất cả thẻ”.** Một sanitizer có thể giữ những thẻ an toàn theo chính sách, bỏ thẻ bị cấm, bỏ thuộc tính bị cấm và xử lý URL theo quy tắc. Chính sách cần xác định rõ **nội dung chữ bên trong thẻ bị cấm có được giữ lại hay phải loại luôn**.

## 3. XSS: vì sao rich text là một ranh giới bảo mật?

**Cross-Site Scripting (XSS)** là nhóm lỗ hổng trong đó dữ liệu không tin cậy bị xử lý như mã/markup có khả năng tạo hành vi ngoài ý định của ứng dụng, làm ảnh hưởng tính bí mật hoặc toàn vẹn phiên người dùng.

Ví dụ đoạn mã sai:

~~~js
const preview = document.getElementById("preview");
preview.innerHTML = richTextFromApi; // SAI nếu dữ liệu chưa đáng tin.
~~~

Nếu `richTextFromApi` chứa HTML ngoài chính sách, trình duyệt sẽ phân tích đoạn đó và xây DOM; một số thuộc tính, URL, phần tử hoặc sự kiện có thể tạo hành vi không mong muốn.

### Các nguồn không tin cậy thường gặp

- Bình luận và bài viết do người dùng nhập.
- Mô tả sản phẩm, tiểu sử, chữ ký có cho phép định dạng.
- Nội dung từ WYSIWYG editor trong trình duyệt.
- HTML được chuyển từ Markdown.
- Kết quả CMS, dữ liệu import CSV/HTML, feed ngoài.
- Tham số query string, hash fragment hoặc dữ liệu từ API.
- Nội dung được lưu trong database từ những phiên bản ứng dụng cũ.

### “Editor chỉ cho bấm nút in đậm” có an toàn chưa?

Chưa đủ. Giao diện editor có thể giới hạn thao tác của người dùng bình thường, nhưng một client khác vẫn có thể gửi request trực tiếp đến API hoặc thay đổi payload.

**Không được dùng cấu hình toolbar làm chính sách bảo mật server.** Tầng nhận và tầng render phải áp dụng quy tắc tương ứng với định dạng thực, bất kể giao diện nhập dữ liệu có những nút nào.

### DOM XSS và stored XSS

Hai tình huống:

1. **DOM-based:** script client lấy chuỗi từ URL/API rồi gán thẳng vào `innerHTML`.
2. **Stored:** server lưu nội dung không tin cậy và những người khác xem về sau trong một trang render HTML.

Cả hai đều có thể cần sanitization hoặc tránh HTML parsing ở đúng sink; việc nội dung đi qua database **không làm nó tự an toàn**.

## 4. Chính sách allowlist: chỉ giữ phần tử thực sự cần thiết

Nếu sản phẩm cho phép rich text **cơ bản**, hãy bắt đầu bằng một tập nhỏ thay vì cố hỗ trợ mọi HTML.

### 4.1. Ví dụ allowlist phần tử

| Nhóm | Phần tử có thể cho phép | Vì sao |
| --- | --- | --- |
| Đoạn và ngắt dòng | `p`, `br` | Văn bản chia đoạn dễ đọc. |
| Nhấn mạnh | `strong`, `em` | Giữ ngữ nghĩa nhấn mạnh. |
| Danh sách | `ul`, `ol`, `li` | Cấu trúc thông tin có thứ tự/không thứ tự. |
| Trích dẫn | `blockquote` | Đánh dấu nội dung trích dẫn. |
| Mã nguồn | `code`, `pre` | Hiển thị mã như chữ; cần escaping đúng. |
| Liên kết | `a` | Điều hướng khi URL được kiểm soát. |
| Tiêu đề trong rich text dài | `h2`, `h3` (khi cần) | Bố cục phần nội dung; không thay heading chính của trang. |

Danh sách chỉ là **ví dụ cho một sản phẩm giả định**. Nếu ô bình luận chỉ cho in đậm và nghiêng, không cần cho phép heading hay blockquote. Mỗi phần tử thêm vào là một khả năng mới cần xem xét.

### 4.2. Những phần tử thường nên loại khỏi một chính sách rich text cơ bản

| Phần tử/nhóm | Lý do thận trọng |
| --- | --- |
| `script` | Có thể chứa JavaScript. |
| `iframe` | Nhúng một tài liệu và các hành vi/tài nguyên khác. |
| `object`, `embed` | Nội dung nhúng có bề mặt rủi ro lớn. |
| `form`, `input`, `button` | Có thể tạo điều khiển, giao diện giả mạo hoặc hành vi gửi dữ liệu. |
| `style` và cấu trúc CSS tùy ý | Có thể thay đổi trình bày trang, che nội dung hoặc tạo tải tài nguyên không mong muốn. |
| `svg`, `math` | Có namespace, thuộc tính và cơ chế parse phức tạp; không tự xem là an toàn chỉ vì không phải script. |
| `template` | Nội dung có thể được diễn giải lại nếu script khác lấy/clone về sau. |
| `base` | Có thể ảnh hưởng cách các URL tương đối được giải quyết. |
| `meta`, `link` | Có thể tác động metadata hoặc việc tải tài nguyên. |

Không nên dựa vào một **danh sách từ chối ngắn** như “cấm `script` là xong”. HTML có nhiều khả năng tương tác và cách biểu diễn nội dung khác nhau. Chính sách **cho phép ít, đúng mục tiêu** có diện tích kiểm tra rõ hơn.

### 4.3. Nội dung bên trong một phần tử bị cấm

Xét:

~~~html
<div class="layout">
  <p>Xin chào <strong>bạn</strong>.</p>
</div>
~~~

Nếu `div` không nằm trong allowlist, sanitizer có thể **bỏ lớp div nhưng giữ p và strong** tùy cấu hình/cách hoạt động. Điều này khác với:

~~~html
<script>console.log("Ví dụ bị cấm");</script>
~~~

Với những phần tử có nội dung không được xem là văn bản người dùng hợp lệ hoặc có khả năng gây nguy hiểm, chính sách có thể cần **loại cả phần tử và nội dung liên quan**.

**Quy tắc cần nắm:** việc giữ, tháo bọc hay xóa hoàn toàn node bị cấm **không phải điều có thể đoán chỉ từ một danh sách tag**; phải hiểu và kiểm thử hành vi của thư viện sanitizer cùng cấu hình cụ thể.

## 5. Allowlist thuộc tính: kiểm soát bên trong thẻ được cho phép

Cho phép `<a>` **không có nghĩa** cho phép mọi thuộc tính trên `<a>`.

Ví dụ nội dung không nên được giữ nguyên:

~~~html
<a
  href="/lessons"
  onclick="alert('Không được phép')"
  style="position:fixed; inset:0">
  Mở bài học
</a>
~~~

Thẻ `a` có thể hợp lệ theo policy, nhưng `onclick` và `style` không thuộc chính sách rich text cơ bản.

### 5.1. Mẫu chính sách theo từng phần tử

| Phần tử | Thuộc tính cho phép trong ví dụ | Thuộc tính bị loại và lý do |
| --- | --- | --- |
| `p`, `strong`, `em` | Không cần thuộc tính. | `style`, `onclick`, `id`, `name`... |
| `ul`, `ol`, `li` | Không cần thuộc tính trong chính sách nhỏ. | Event handlers, CSS tùy ý, thuộc tính không liên quan. |
| `blockquote`, `pre`, `code` | Không cần thuộc tính. | Không nhận class/style/handler từ user nếu chưa cần. |
| `h2`, `h3` | Không cần thuộc tính. | Không cho user đặt `id` tùy ý làm ảnh hưởng ứng dụng. |
| `a` | `href` theo **URL policy**, `title` là text phụ tùy nhu cầu. | `on*`, `style`, `download`, `ping`, `target` theo chính sách mặc định. |

Nếu sản phẩm muốn thêm `class` để tô màu mã hoặc `dir`/`lang` cho nội dung đa ngôn ngữ, đó là **mở rộng policy có điều kiện**; cần kiểm soát giá trị và tác động, không mở toàn bộ thuộc tính toàn cục.

### 5.2. Nhóm thuộc tính cần đặc biệt thận trọng

- **Event handler attributes:** `onclick`, `onerror`, `onload` và họ `on*` không được giữ trong rich text không tin cậy.
- **URL-bearing attributes:** `href`, `src`, `srcset`, `formaction`... cần phân tích URL/ngữ cảnh; danh sách thuộc tính được cho phép **chưa đủ**.
- **Arbitrary CSS:** `style` chứa CSS có thể thay đổi bố cục, ẩn/che UI hoặc kéo tài nguyên theo cú pháp được hỗ trợ.
- **Nhận dạng DOM:** `id`/`name` tùy ý có thể tạo xung đột, ảnh hưởng tra cứu phần tử hoặc các mẫu DOM clobbering.
- **Nhúng tài liệu:** `srcdoc`, `sandbox`, `allow`... không thuộc một rich text cơ bản.
- **Thuộc tính điều hướng/chuyển dữ liệu:** `target`, `ping`, `download` cần chính sách riêng nếu ứng dụng thực sự cần.

### 5.3. Chính sách theo từng loại element, không chỉ một danh sách global

Một bộ config có thể nói “cho phép `href` và `title`” nhưng ứng dụng vẫn cần xác định **href chỉ được dùng trên `a`**, và `title` được phép trên nhóm element nào. Điều này phụ thuộc khả năng thư viện sanitizer và các bước xác thực bổ sung.

Không tự triển khai một HTML sanitizer chỉ với logic:

~~~js
if (tagName === "SCRIPT") {
  node.remove();
}
~~~

Vì còn **thuộc tính**, URL, namespace, lỗi parser, cấu trúc lồng và nhiều khả năng không nằm trong một cái tên thẻ.

## 6. `href`: thuộc tính “được cho phép” vẫn phải có luật URL

Một thẻ liên kết rich text:

~~~html
<a href="/lessons/dom">Đọc thêm về DOM</a>
~~~

thường phù hợp. Nhưng chuỗi:

~~~html
<a href="javascript:alert('Ví dụ URL không hợp lệ')">
  Đọc thêm về DOM
</a>
~~~

không được xem là an toàn chỉ vì element `a` nằm trong allowlist.

### Ví dụ chính sách URL đơn giản

Với một ứng dụng **chỉ cho phép liên kết web**, ta có thể quy định:

1. Chấp nhận URL tương đối trỏ vào các trang thuộc ứng dụng.
2. Chấp nhận URL tuyệt đối **HTTPS** của trang web ngoài nếu sản phẩm cho phép.
3. Không chấp nhận `javascript:`, `data:`, `vbscript:`, `file:` hoặc các scheme không cần thiết.
4. Không chấp nhận URL sai định dạng.
5. Không chấp nhận `http:` ngoài môi trường thử nghiệm đặc biệt nếu chính sách yêu cầu chỉ HTTPS.
6. Không chấp nhận `mailto:`, `tel:` nếu sản phẩm không có nhu cầu; nếu có, thiết kế quy tắc riêng.

**Tập scheme cho phép là một quyết định nghiệp vụ/bảo mật.** Không có một danh sách chung tự phù hợp với mọi sản phẩm.

### 6.1. Không xác định scheme bằng phép tìm chuỗi đơn giản

Ví dụ cách làm không vững:

~~~js
// Không nên dùng làm bộ kiểm soát URL duy nhất.
const allowed = !href.includes("javascript:");
~~~

Trình duyệt có quy tắc giải mã entity, xử lý khoảng trắng/ký tự điều khiển và phân tích URL. Một phép tìm chuỗi thô trên HTML source không tương đương phân tích URL mà trình duyệt dùng.

Thay vào đó, hãy để **sanitizer chuyên dụng xử lý HTML**, rồi khi có chính sách URL riêng, phân tích giá trị thuộc tính bằng API URL và giới hạn scheme/origin một cách tường minh.

### 6.2. Ví dụ hàm kiểm tra URL HTTPS và đường dẫn nội bộ

~~~js
function isAllowedLinkHref(rawHref) {
  if (typeof rawHref !== "string" || rawHref.trim() === "") {
    return false;
  }

  let parsed;
  try {
    parsed = new URL(rawHref, document.baseURI);
  } catch {
    return false;
  }

  // Chính sách minh họa: chỉ chấp nhận HTTPS.
  return parsed.protocol === "https:";
}
~~~

Hàm này giải thích cách **phân tích URL** sau khi nhận chuỗi. Nó chỉ thích hợp khi trang chạy trên HTTPS (hoặc bạn chủ đích không cho phép URL HTTP nội bộ); URL tương đối sẽ được giải quyết dựa trên `document.baseURI`. Nếu trang thử nghiệm chạy trên HTTP localhost, hàm trên sẽ **từ chối cả liên kết tương đối sau khi chúng được giải quyết thành HTTP**, điều này phù hợp với chính sách “chỉ HTTPS” nhưng có thể không phù hợp với UX của một demo localhost.

Đừng tự biến hàm ví dụ thành quy tắc chung mà không cân nhắc base URL, proxy, origin và sản phẩm.

### 6.3. Cần bảo vệ ranh giới khỏi `<base>`

Tài liệu có thể có `<base href="...">` do chính ứng dụng tạo. Điều này thay đổi cách giải quyết URL tương đối. Trong rich text không tin cậy, **không cho phép thẻ `base`**; nếu yêu cầu liên kết nội bộ luôn gắn với origin của ứng dụng, hãy cân nhắc dùng origin/path chuẩn được ứng dụng kiểm soát thay vì ngầm tin mọi URL tương đối khi base URL có thể khác.

### 6.4. Không cho phép `target` tùy tiện

Một chính sách đơn giản có thể **không cho phép `target`**: mọi liên kết mở trong tab hiện tại theo HTML mặc định.

Nếu sản phẩm thật sự cần `target="_blank"`, kiểm soát giá trị được phép và cân nhắc `rel="noopener noreferrer"` theo yêu cầu bảo vệ tab mới và chính sách referrer. Đừng cho phép người dùng đặt tùy ý `target`, `rel` hoặc các thuộc tính điều hướng khác mà không xem tác động.

## 7. Tại sao không sanitize HTML bằng regex?

Một cách làm thường được đề xuất:

~~~js
// Sai về cách tiếp cận: không phải HTML sanitizer đáng tin.
const cleaned = input.replace(/<script[^>]*>.*?<\/script>/gis, "");
~~~

Cách này không giải quyết:

- Thuộc tính event handler nằm trên thẻ được cho phép.
- URL nguy hiểm trên một liên kết hợp lệ.
- Cách viết HTML lồng, đóng thẻ lỗi, entity và case handling.
- Namespace SVG/MathML và các quy tắc parser khác.
- Những phần tử có hành vi nhúng, form hoặc CSS.
- Tình huống DOM được trình duyệt **parse lại** sau khi làm sạch.
- Sự khác biệt giữa các môi trường phân tích HTML và chuẩn hóa URL.

HTML là một ngôn ngữ có **parser và thuật toán xây cây**, không phải một chuỗi có thể làm an toàn hoàn chỉnh bằng vài phép tìm/thay.

### Dùng cây DOM để hiểu vấn đề không có nghĩa tự viết sanitizer

Bạn có thể dùng `DOMParser` hoặc `template.innerHTML` để quan sát cây trong bài tập. Tuy nhiên, **việc parse thành một cây riêng không tự làm dữ liệu an toàn**. Cần sanitizer xử lý đầy đủ các quy tắc và kiểm thử bảo mật.

**Khuyến nghị:** chọn thư viện sanitizer được duy trì, áp dụng cấu hình cho phép nhỏ, cập nhật khi có bản vá và kiểm tra đầu ra trước khi chèn vào trang.

## 8. Chính sách rich text mẫu cho khóa học WEB_HTML

Giả sử một sản phẩm muốn người học viết nhận xét có định dạng cơ bản. Chính sách dự kiến:

~~~text
POLICY: course-review-basic-v1

Được phép:
  p, br, strong, em, ul, ol, li,
  blockquote, code, pre, a, h2, h3

Thuộc tính:
  a.href  -> URL được chính sách chấp nhận
  title   -> text trên các element cho phép (nếu cần)
  Các thuộc tính khác -> loại bỏ

URL:
  https: ở origin ngoài hoặc origin hiện tại
  http: chỉ tại chính origin của trang thử nghiệm trên localhost
  URL tương đối được resolve theo base URL do ứng dụng quản lý
  Không chấp nhận javascript:, data:, blob:, file:, vbscript:

Không cho phép:
  script, style, iframe, object, embed, form,
  input, button, svg, math, template, base, meta, link
  on*, style, id, name, class tùy ý, src, srcset, srcdoc...

Không có:
  Hình ảnh do người dùng nhúng trực tiếp
  CSS tự do
  iframe/video nhúng từ bên thứ ba
  JavaScript tùy biến
~~~

**Phạm vi của chính sách:** Đây là nhận xét rich text, không phải trình soạn thảo HTML tổng quát. Nếu bài học cần chèn ảnh, video hoặc iframe của một nguồn đã được xác minh, nên có **tính năng riêng** để chọn tài nguyên theo ID, kiểm tra URL và sinh HTML từ template được kiểm soát, thay vì mở mọi thuộc tính nhúng trong nội dung người dùng.

### Vì sao có h2/h3 mà không có h1?

Trang WEB_HTML đã có `<h1>` đại diện cho tiêu đề chính. Trong một rich text dài, cho phép `h2` và `h3` có thể giúp người viết cấu trúc nội dung phụ. Cần hướng dẫn thứ tự heading và kiểm tra không phá vỡ luồng đọc của trang.

Với ô bình luận ngắn, có thể **không cho phép heading nào cả** để giữ policy gọn hơn.

### Vì sao không cho phép img?

Ảnh người dùng đưa vào có nhiều ranh giới: URL nguồn ảnh, tải tài nguyên ngoài, tiết lộ thông tin request, mô tả alt, kích thước, khả năng layout shift, giới hạn tệp và quyền truy cập. Nếu sản phẩm cần ảnh, xây **luồng upload và render ảnh riêng** phù hợp hơn mở `<img src="...">` tự do.

### Vì sao không cho phép id/name?

Các thuộc tính định danh do user tùy ý cung cấp có thể trùng với phần tử hoặc tên property mà ứng dụng sử dụng. Một số mẫu JavaScript cũ dễ bị **DOM clobbering** khi tra cứu tên/ID toàn cục. Bỏ quyền tạo định danh tùy ý làm giảm một nhóm rủi ro và xung đột.

## 9. Sử dụng DOMPurify: thư viện sanitizer thay vì tự lọc chuỗi

**DOMPurify** là ví dụ về thư viện phổ biến để sanitize HTML trong môi trường DOM. Ứng dụng thực tế cần dùng phiên bản đang được duy trì, cập nhật bản vá và kiểm thử trên các trình duyệt/môi trường được hỗ trợ.

Bài này dùng DOMPurify để minh họa **cấu hình chính sách allowlist**, không tự tuyên bố thay thế đánh giá bảo mật của thư viện hay môi trường triển khai.

### 9.1. Gọi sanitizer với tập tag/attribute nhỏ

Đoạn minh họa sau giả định ứng dụng **đã tải DOMPurify**:

~~~js
const allowedTags = [
  "p", "br", "strong", "em",
  "ul", "ol", "li", "blockquote",
  "pre", "code", "a", "h2", "h3"
];

const sanitized = DOMPurify.sanitize(userProvidedHtml, {
  ALLOWED_TAGS: allowedTags,
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
});
~~~

**Lưu ý:** `ALLOWED_ATTR` mô tả một tập tên thuộc tính cho phép ở mức cấu hình DOMPurify. Chính sách nghiệp vụ phía trên vẫn cần đảm bảo **href chỉ nằm trên a**, đồng thời **URL của href được chấp thuận**. Không nên xem hai dòng `ALLOWED_TAGS`/`ALLOWED_ATTR` là mô tả đầy đủ của mọi trường hợp bảo mật.

### 9.2. Cấu hình mẫu trả về DocumentFragment

Nếu muốn chèn **node đã được sanitizer tạo ra** mà không tự nối chuỗi HTML, có thể dùng lựa chọn trả về DOM fragment:

~~~js
function sanitizeRichTextToFragment(rawHtml) {
  return DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: [
      "p", "br", "strong", "em",
      "ul", "ol", "li", "blockquote",
      "pre", "code", "a", "h2", "h3"
    ],
    ALLOWED_ATTR: ["href", "title"],
    ALLOW_DATA_ATTR: false,
    ALLOW_ARIA_ATTR: false,
    RETURN_DOM_FRAGMENT: true
  });
}
~~~

Một fragment là **tập các node**, có thể được chèn bằng `replaceChildren(fragment)`. Điều này tránh phải lấy chuỗi sanitized rồi **phân tích lại** qua `innerHTML` trong chính thao tác chèn.

### 9.3. Áp dụng chính sách URL sau bước sanitize

Nếu sản phẩm muốn **chỉ chấp nhận URL HTTPS** và **HTTP cùng origin trên localhost khi thử nghiệm**, có thể áp dụng kiểm tra trên những anchor thuộc fragment đã được sanitizer tạo:

~~~js
function isAllowedLinkUrl(url) {
  if (url.protocol === "https:") {
    return true;
  }

  const localHostnames = new Set([
    "localhost",
    "127.0.0.1",
    "[::1]"
  ]);

  return url.protocol === "http:" &&
    url.origin === window.location.origin &&
    localHostnames.has(window.location.hostname);
}

function enforceLinkPolicy(fragment) {
  for (const element of fragment.querySelectorAll("*")) {
    if (element.localName !== "a") {
      element.removeAttribute("href");
      continue;
    }

    const href = element.getAttribute("href");
    if (href === null || href.trim() === "") {
      element.removeAttribute("href");
      continue;
    }

    try {
      const url = new URL(href, window.location.href);
      if (!isAllowedLinkUrl(url)) {
        element.removeAttribute("href");
        continue;
      }

      // Cố định URL đã được xác thực, tránh hiểu khác do base URL.
      element.setAttribute("href", url.href);
    } catch {
      element.removeAttribute("href");
    }
  }
}
~~~

Chính sách này **cho phép HTTPS bên ngoài**, không đảm bảo website đích đáng tin hoặc không lừa đảo. Nếu sản phẩm chỉ cho phép liên kết nội bộ, cần thêm kiểm tra `url.origin === location.origin`, hoặc một chính sách tên miền đáng tin được quản lý từ server.

**Lưu ý:** Ví dụ minh họa URL ở phía client. Nếu server dùng một thư viện URL khác hoặc chính sách khác, kết quả có thể lệch. Hệ thống thật cần thống nhất quy tắc ở phía nhận và phía render, test các URL tương đối, `#fragment`, địa chỉ localhost, IDN, URL có dấu và trường hợp base URL thay đổi.

### 9.4. Chèn fragment đã qua allowlist

~~~js
function renderSanitizedRichText(target, input) {
  if (!window.DOMPurify) {
    // Khi sanitizer không có, hiển thị văn bản thuần.
    target.textContent = input;
    return;
  }

  const fragment = sanitizeRichTextToFragment(input);
  enforceLinkPolicy(fragment);
  target.replaceChildren(fragment);
}
~~~

Nếu thư viện không được tải, **fallback thành text**, không dùng `innerHTML = input`. Nếu sanitizer phát sinh lỗi hoặc việc xác thực URL không chạy thành công, ứng dụng nên áp dụng chính sách **fail closed** (không render raw HTML chưa xử lý).

### 9.5. Vì sao không sửa HTML theo chuỗi sau khi sanitize?

Không nên làm:

~~~js
const cleaned = DOMPurify.sanitize(userProvidedHtml);
const changed = cleaned.replace("href=", "onclick=...");
target.innerHTML = changed; // Phá vỡ giả định về nội dung đã xử lý.
~~~

Ví dụ trên minh họa sai lầm **chỉnh chuỗi HTML theo cách không an toàn sau bước sanitize**, không phải một quy trình cần dùng. Đầu ra được phép chỉ nên được thay đổi bằng những thao tác **được kiểm soát và không đưa trở lại dữ liệu nguy hiểm**.

Nếu một thư viện khác nhận nội dung đã sanitize rồi tự gán `innerHTML`, sửa namespace/thuộc tính, hoặc nối thêm raw HTML, thì **ranh giới tin cậy đã thay đổi**. Cần đánh giá lại đúng sink cuối cùng.

## 10. Ví dụ đầu vào và kết quả mong đợi theo chính sách

Các ví dụ dưới đây mô tả **ý định** của chính sách ở phần 8; biểu diễn chính xác chuỗi đầu ra có thể khác theo sanitizer và cách serializer xử lý. Đừng viết test chỉ dựa vào một cách thụt lề hoặc thứ tự thuộc tính.

### 10.1. Định dạng hợp lệ

Đầu vào:

~~~html
<p>Học <strong>HTML</strong> và <em>trợ năng</em>.</p>
~~~

Kết quả mong muốn: giữ `p`, `strong`, `em`, không thêm hành vi thực thi.

### 10.2. Thuộc tính event handler bị loại

Đầu vào:

~~~html
<p onclick="alert('Ví dụ không được phép')">
  Nội dung bài học.
</p>
~~~

Kết quả mong muốn:

~~~html
<p>Nội dung bài học.</p>
~~~

Văn bản `Nội dung bài học.` được giữ; `onclick` bị loại.

### 10.3. Liên kết HTTPS được chấp thuận

Đầu vào:

~~~html
<a href="https://example.org/lessons" title="Trang đọc thêm">
  Đọc thêm
</a>
~~~

Kết quả mong muốn: vẫn là liên kết HTTPS với nội dung và title, theo chính sách cho phép HTTPS.

### 10.4. Liên kết có URL nguy hiểm bị vô hiệu hóa

Đầu vào:

~~~html
<a href="javascript:alert('Không được phép')">
  Nhấn vào đây
</a>
~~~

Kết quả mong muốn: **không giữ href nguy hiểm**. Chữ `Nhấn vào đây` có thể được giữ dưới dạng văn bản hoặc anchor không còn href tùy cách sanitizer render; không có URL `javascript:` nào được hoạt hóa.

### 10.5. Thẻ nhúng không được phép

Đầu vào:

~~~html
<p>Đoạn văn trước khung.</p>
<iframe src="https://example.org/embed"></iframe>
<p>Đoạn văn sau khung.</p>
~~~

Kết quả mong muốn: không xuất hiện iframe được điều khiển bởi rich text; các đoạn văn hợp lệ vẫn có thể được giữ.

### 10.6. CSS tùy ý bị loại

Đầu vào:

~~~html
<p style="position:fixed; inset:0">
  Nội dung không được tự thay đổi bố cục trang.
</p>
~~~

Kết quả mong muốn: bỏ `style`. Nếu sản phẩm cần một kiểu nhấn mạnh đặc biệt, hãy biểu diễn bằng phần tử/định dạng an toàn được thiết kế sẵn thay vì CSS do người dùng nhập tùy ý.

### 10.7. Không cho tạo ID tùy ý

Đầu vào:

~~~html
<p id="preview">Một đoạn có ID trùng ứng dụng.</p>
~~~

Kết quả mong muốn: loại `id` trong chính sách ví dụ. Nội dung text có thể được giữ.

### 10.8. Element ngoài allowlist có nội dung hợp lệ

Đầu vào:

~~~html
<div><p>Một đoạn hợp lệ.</p></div>
~~~

Kết quả có thể giữ đoạn `p` và tháo lớp `div`, nếu sanitizer đang cấu hình giữ nội dung của một wrapper không được phép. Nhưng **không coi cách tháo bọc là bất biến trên mọi thẻ bị cấm**. Test riêng với `script`, `style`, `template`, SVG và các nhóm có ngữ nghĩa đặc biệt.

## 11. Markdown và WYSIWYG editor: vẫn cần ranh giới HTML

Markdown và rich text editor thường tạo cảm giác an toàn hơn vì người dùng không trực tiếp gõ thẻ HTML. Tuy nhiên:

1. Người dùng có thể gửi dữ liệu trực tiếp tới API.
2. Một Markdown renderer có thể hỗ trợ **raw HTML** hoặc cú pháp liên kết đặc biệt.
3. Nội dung được chuyển đổi có thể tạo ra những thẻ/thuộc tính ngoài chính sách sản phẩm.
4. Nội dung lấy từ bộ nhớ hoặc database vẫn phải được xem xét ở ranh giới khi **render sang HTML**.

### Pipeline gợi ý cho Markdown

~~~text
Người dùng nhập Markdown
          |
          v
Kiểm tra giới hạn dữ liệu và phân quyền nhập
          |
          v
Markdown parser/renderer có cấu hình phù hợp
          |
          v
HTML output chưa được mặc định tin cậy
          |
          v
HTML sanitizer + allowlist + URL policy
          |
          v
Node/HTML an toàn theo chính sách đi vào sink đã định
~~~

Nếu Markdown renderer có tùy chọn **không cho raw HTML**, thường nên tắt raw HTML khi sản phẩm không cần. Nhưng **chỉ tắt raw HTML không thay thế hoàn toàn đánh giá URL, thuộc tính và chính sách của HTML đầu ra**.

### WYSIWYG toolbar không phải allowlist server

Ví dụ toolbar chỉ có Bold, Italic và Link. Khi submit, client có thể gửi:

~~~json
{
  "bodyHtml": "<p><strong>Tài liệu</strong></p>"
}
~~~

Server không được giả định rằng `bodyHtml` luôn chỉ gồm những nút toolbar cho phép. Client không phải ranh giới tin cậy. Cần kiểm tra và xử lý tương ứng ở server theo chính sách của chức năng.

## 12. Server-side sanitization: không dựa hoàn toàn vào trình duyệt người gửi

Đối với ứng dụng có tài khoản/bình luận/CMS, **server phải xử lý nội dung người dùng** khi lưu, xuất hoặc trả về HTML theo chính sách.

### Vì sao client-side chưa đủ?

- Người dùng có thể gọi API mà không qua editor.
- Một script client có thể bị tắt, tải lỗi hoặc bị thay đổi.
- Nội dung từ import/công cụ nội bộ cũng có thể không qua sanitizer của editor.
- Những phiên bản ứng dụng cũ có thể gửi markup khác hiện tại.
- Một API server có thể được nhiều client sử dụng; không thể dựa vào code của một trang web duy nhất.

### Những mô hình lưu trữ phổ biến

| Mô hình | Điểm mạnh | Điều cần cẩn trọng |
| --- | --- | --- |
| Lưu input gốc có quyền kiểm soát, sanitize **mỗi lần render** | Có thể cập nhật policy rồi render lại khi thay đổi yêu cầu. | Mọi sink phải dùng sanitizer đúng; dữ liệu gốc nguy hiểm không được xuất trực tiếp. |
| Sanitize trước khi lưu, chỉ lưu bản đã xử lý | Giảm khả năng các đường đọc sau vô tình dùng raw HTML. | Mất thông tin bị loại; khi policy thay đổi, có thể không khôi phục bản gốc. |
| Lưu riêng bản gốc và bản đã xử lý với policy version | Linh hoạt cho hệ thống biên tập lớn, có thể kiểm toán/migration. | Cần phân quyền chặt với bản gốc, invalidation và kiểm soát mọi đường render. |

Không có một mô hình lưu duy nhất phù hợp mọi sản phẩm. Điều bắt buộc là **không bao giờ coi dữ liệu gốc chưa tin cậy là HTML đã được phép thực thi**, và mọi nơi xuất HTML phải dùng chính sách thích hợp.

### Server với DOMPurify cần môi trường DOM đáng tin

Nếu dùng DOMPurify ở phía server trong Node.js, cần một triển khai DOM/HTML parser phù hợp, ví dụ kết hợp với **jsdom phiên bản được duy trì** theo hướng dẫn chính thức của thư viện. Những lỗ hổng trong DOM implementation phía server có thể phá vỡ giả định của sanitizer.

**Không tự lấy một đoạn code client browser rồi chạy trên server và mặc định có `window`, `document`, `location`.** Chính sách URL phía server cần base URL tin cậy từ cấu hình ứng dụng và bộ phân tích URL phù hợp.

### Đừng ghép nội dung sau sanitize vào ngữ cảnh khác

Một chuỗi đã được sanitize để trở thành **HTML fragment** không tự an toàn khi:

- Chèn như giá trị một thuộc tính HTML khác.
- Chèn vào một JavaScript string trong `<script>`.
- Đưa vào CSS, URL, JSON không đúng encoding.
- Sử dụng làm nguồn HTML cho một trình phân tích khác với policy/DOM khác.

**Tính an toàn phụ thuộc ngữ cảnh sink.** Nếu mục tiêu là text, vẫn ưu tiên textContent/escaping theo ngữ cảnh thay vì vận dụng một “chuỗi đã sanitize” cho mọi nơi.

## 13. Đừng nhúng hình, iframe và CSS tùy ý vào policy bình luận cơ bản

Đây không phải vì mọi hình ảnh hoặc iframe đều nguy hiểm trong mọi hoàn cảnh. Vấn đề là **mở rộng một loại nội dung làm tăng các kiểm soát phải thực hiện**.

### 13.1. Nếu cần ảnh do người dùng tải lên

Một thiết kế an toàn hơn thường gồm:

1. Người dùng gửi tệp qua endpoint upload có kiểm tra quyền, kích thước và loại tệp.
2. Backend xác minh/ xử lý định dạng ảnh theo chính sách; lưu ngoài vùng chạy mã hoặc tại hệ thống lưu trữ phù hợp.
3. Backend tạo ID hoặc URL tài nguyên do ứng dụng kiểm soát.
4. Rich text lưu **tham chiếu có cấu trúc** tới ảnh thay vì tự cho mọi `img src`.
5. Khi render, ứng dụng tạo `<img>` có `src` đã kiểm tra, `alt` do người dùng mô tả, `width`/`height` phù hợp.
6. Kiểm tra quyền truy cập ảnh, cache và giới hạn dung lượng.

Không mặc định cho phép `data:` ảnh hoặc `svg` do user nhập trực tiếp chỉ để hỗ trợ emoji/hình nhỏ.

### 13.2. Nếu cần video hoặc tài liệu nhúng

Thay vì cho phép `<iframe src="...">` tùy ý trong rich text:

1. Cho người dùng chọn loại embed đã được hỗ trợ.
2. Lấy một ID nội dung hợp lệ hoặc URL thuộc miền cho phép.
3. Backend kiểm tra ID, phân quyền, chính sách embed.
4. Trình render của ứng dụng **tự tạo iframe cố định** với title, sandbox/allow khi thích hợp, kích thước và liên kết thay thế.
5. Xem xét quyền riêng tư và việc liên hệ dịch vụ bên thứ ba.

Đây là một **thành phần ứng dụng** được kiểm soát, khác với cho phép HTML nhúng tự do.

### 13.3. Nếu cần màu chữ hoặc style cơ bản

Có thể biểu diễn kiểu chữ bằng một tập token:

~~~json
{
  "type": "highlight",
  "variant": "note",
  "text": "Điểm cần ghi nhớ"
}
~~~

Ứng dụng kiểm tra `variant` theo danh sách có sẵn, rồi render HTML/CSS từ **template của ứng dụng**. Không cần cho rich text nhập:

~~~html
<span style="...">...</span>
~~~

với toàn bộ CSS tùy ý. Những thiết kế **dữ liệu có cấu trúc** thường dễ kiểm soát hơn một bề mặt HTML/CSS rộng.

## 14. Những ranh giới sâu hơn: mXSS, parser và DOM clobbering

### 14.1. HTML parser có thể hiệu chỉnh cấu trúc

HTML trình duyệt là ngôn ngữ có **quy tắc sửa lỗi và xây cây**. Một chuỗi markup lồng sai có thể được parser tự đóng/mở phần tử hoặc chèn node.

Ví dụ:

~~~html
<table><tr><td>Ví dụ</td></tr></table>
~~~

DOM HTML thường có `tbody` được parser tạo vào giữa `table` và `tr` dù source không ghi tường minh.

Do đó, các quyết định bảo mật dựa vào việc “chuỗi source có đúng mẫu tag” **không đủ**. Sanitizer cần đánh giá **cây được parse**, namespace và hành vi serializer đúng theo môi trường.

### 14.2. Mutation XSS (mXSS)

**Mutation XSS** mô tả những tình huống một chuỗi/DOM sau khi được làm sạch có thể bị **thay đổi cách hiểu** khi trình duyệt hoặc một thư viện parse/serialize lại, tạo ra markup nguy hiểm mà kiểm tra ban đầu bỏ sót.

Hệ quả thực hành:

- Dùng thư viện sanitizer hiện đại, duy trì bản vá.
- Tránh nhiều vòng `innerHTML`/serialization không cần thiết sau sanitization.
- Tránh “tự sửa thêm HTML” bằng nối chuỗi.
- Test các đầu vào có HTML lồng lỗi và namespace phức tạp khi policy của ứng dụng liên quan.
- Không tự tạo một sanitizer bằng regex hoặc các quy tắc bỏ thẻ đơn giản.

### 14.3. DOM clobbering

Một số ứng dụng JavaScript tra cứu đối tượng qua property toàn cục hoặc giả định tên nào đó không thể bị nội dung HTML ảnh hưởng:

~~~js
// Mẫu cần thận trọng trong code cũ:
const target = window.preview;
~~~

Nếu HTML không tin cậy được phép tạo phần tử `id="preview"` hoặc `name="preview"`, việc tra cứu dựa trên property có thể dẫn tới xung đột/đối tượng không như kỳ vọng tùy API và môi trường.

Phòng tránh:

1. Không cho user tạo `id`/`name` tùy ý trong chính sách rich text.
2. Không dùng element globals ngầm thay cho `document.getElementById()` hoặc biến ứng dụng được khai báo rõ.
3. Giữ vùng DOM rich text tách khỏi cấu trúc/định danh ứng dụng.
4. Không xem “sanitizer đã bỏ script” là lời bảo đảm về mọi loại DOM clobbering nếu policy cho phép nhiều cấu trúc nguy hiểm.

### 14.4. Namespace SVG/MathML

HTML có thể chứa nội dung thuộc các namespace như SVG và MathML. Tên thẻ/thuộc tính và hành vi parse có thể khác HTML thông thường. Nếu rich text **không cần** biểu đồ vector hoặc công thức dạng HTML nhúng, cách đơn giản là **không cho phép cả nhóm**.

Nếu cần hỗ trợ, phải có chính sách/hệ thống render chuyên dụng và đánh giá sâu hơn, không chỉ thêm `svg` hay `math` vào allowlist rồi coi là hoàn tất.

## 15. CSP và Trusted Types: phòng thủ bổ sung, không phải thay thế sanitizer

### 15.1. Content Security Policy (CSP)

**CSP** có thể hạn chế nguồn script và những hành vi nhất định của trang. Ví dụ cấu hình minh họa (không phải chính sách triển khai đầy đủ):

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

Một CSP được cấu hình đúng có thể giảm tác động của một số tình huống chèn nội dung, nhưng:

- CSP không phải HTML sanitizer.
- Những chi tiết như nguồn CDN, API, ảnh, font, iframe, nonces/hashes và hành vi ứng dụng phải được xác định theo triển khai thật.
- Nếu ứng dụng cho phép HTML nguy hiểm hoặc logic sai, CSP **không tự đảm bảo** mọi lỗ hổng XSS biến mất.
- Một CSP minh họa có thể chặn script inline được viết trong demo nếu áp dụng nguyên xi; cần thiết kế script ngoài/nonce/hashes tương ứng.

### 15.2. Trusted Types

Ở những trình duyệt hỗ trợ **Trusted Types** và chính sách CSP phù hợp, ứng dụng có thể hạn chế việc đưa chuỗi bất kỳ vào một số **DOM injection sinks**, yêu cầu giá trị do một policy được xác định tạo ra.

Ví dụ mang tính định hướng:

~~~js
// Mô hình khái niệm; cấu hình Trusted Types cụ thể
// phụ thuộc trình duyệt, thư viện và CSP của ứng dụng.
const sanitizedHtml = trustedSanitizer(rawHtml);
target.innerHTML = sanitizedHtml;
~~~

Đoạn trên **không chạy độc lập** vì `trustedSanitizer` là tên giả định. Khi triển khai thật, phải dùng API Trusted Types và/hoặc cấu hình DOMPurify tương thích. Không tạo một policy “tin tất cả chuỗi” chỉ để vượt qua lỗi của browser.

**Vai trò:** Trusted Types giúp siết **đường đưa dữ liệu vào sink**, CSP giúp giới hạn một số hành vi thực thi; **sanitization/escaping đúng ngữ cảnh vẫn là trọng tâm**.

### 15.3. Không hứa hỗ trợ đồng nhất ở mọi browser

Khả năng áp dụng Trusted Types và API sanitizer bản địa có thể khác giữa trình duyệt/phiên bản. Nếu một tính năng bảo mật không được hỗ trợ trong môi trường người dùng, **không được chuyển sang render raw HTML**. Hãy duy trì sanitizer/escaping và một fallback an toàn được thiết kế từ trước.

## 16. Thiết kế quy trình: dữ liệu vào, xử lý và render

Một luồng triển khai có thể chia thành các bước:

~~~text
Rich text đến từ editor/API/import
          |
          v
Xác thực người gửi / quyền đăng / giới hạn dữ liệu
          |
          v
Parse định dạng đầu vào thật:
  HTML fragment hoặc Markdown (nếu được hỗ trợ)
          |
          v
Sanitizer chuyên dụng + allowlist tag/attribute
          |
          v
Policy URL và kiểm tra luật nghiệp vụ
          |
          v
Lưu phiên bản dữ liệu theo mô hình đã chọn
          |
          v
Khi render: bảo đảm vẫn là nội dung được phép
  theo policy hiện hành và sink hiện tại
          |
          v
DOM/HTML output được tạo có kiểm soát
          |
          v
Trình duyệt hiển thị / người dùng tương tác
~~~

### 16.1. Không dựa vào một bước duy nhất

Việc kiểm tra ở client có ích cho trải nghiệm biên tập, nhưng server phải kiểm soát dữ liệu nhận. Việc sanitize ở server rất quan trọng với nội dung lưu trữ/chia sẻ, nhưng client cũng không nên tự ý lấy dữ liệu chưa được xử lý từ một nguồn khác rồi gán trực tiếp vào `innerHTML`.

### 16.2. Gắn version cho chính sách

Nếu sản phẩm đổi allowlist qua thời gian (ví dụ bỏ hỗ trợ `iframe` hoặc đổi URL scheme), có thể cần:

- Ghi nhận phiên bản policy hiện hành.
- Xác định dữ liệu cũ cần được làm sạch lại hay không.
- Kiểm tra cache chứa HTML đã xử lý theo policy cũ.
- Lập quy trình migration/rollback khi thay đổi lớn.
- Ghi log các phần nội dung bị từ chối theo cách không làm lộ dữ liệu nhạy cảm.

Không nên lưu một chuỗi “đã sạch” rồi **mặc định mãi mãi tin** nó khi yêu cầu sản phẩm, thư viện hay cách render thay đổi.

### 16.3. Hạn chế quyền của vùng rich text

Không để user rich text tự quyết định:

- Script nào được tải.
- Form nào được submit.
- Iframe nhúng từ domain nào.
- CSS nào che/thay đổi UI ứng dụng.
- URL nào được dùng cho điều hướng hoặc gửi dữ liệu nhạy cảm.
- ID/name nào có thể ghi đè thành phần của trang.

Thay vào đó, ứng dụng tạo ra những **thành phần đã được kiểm soát** dựa trên dữ liệu có cấu trúc, quyền và chính sách của chính ứng dụng.

## 17. Ví dụ HTML hoàn chỉnh: bản xem trước rich text theo allowlist

Ví dụ này có một `<textarea>` chứa rich text mẫu, một nút để xem trước và một vùng HTML được render theo chính sách.

**Cơ chế bảo vệ quan trọng:**

1. HTML gốc đã có **tiêu đề, hướng dẫn, danh sách, liên kết** và đoạn xem trước mặc định; nội dung đó đọc được khi script chưa chạy.
2. Nút xem trước ban đầu `hidden`, chỉ được hiện khi mã khởi tạo; nếu JavaScript bị tắt sẽ không có nút “bấm mà không hoạt động”.
3. Khi không tải được DOMPurify, ứng dụng **chỉ hiển thị ký tự nguyên văn bằng `textContent`**. Nó **không chuyển sang `innerHTML`** để giữ kiểu chữ.
4. Khi thư viện sẵn sàng, chỉ giữ những tag/attribute được policy cho phép.
5. Link được xác thực và chuẩn hóa URL trước khi chèn vào tài liệu.
6. Khi có lỗi xử lý, hiển thị văn bản thuần và thông báo rõ, **không xuất bản raw HTML**.
7. Đoạn mã là ví dụ **phía trình duyệt**; khi nội dung được đăng/lưu lên server, server vẫn cần thực thi chính sách phù hợp.

### 17.1. Phụ thuộc cần có để chạy

Trang demo giả định bạn đã cài đặt một **bản DOMPurify chính thức còn được duy trì** vào đường dẫn do ứng dụng kiểm soát:

~~~text
/vendor/dompurify/purify.min.js
~~~

Đây chỉ là **đường dẫn tài nguyên minh họa**. Bài này không cung cấp hay tự tải thư viện. Khi thực hành, ứng dụng cần phục vụ file từ vị trí phù hợp và xác minh phiên bản, nguồn cung cấp và chính sách CSP.

### 17.2. Trang HTML

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta
    name="description"
    content="Thực hành allowlist và sanitization cho rich text.">
  <title>Thực hành sanitize rich text</title>
  <style>
    body {
      max-width: 52rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }
    textarea {
      box-sizing: border-box;
      display: block;
      width: 100%;
      min-height: 9rem;
      margin-block: 0.5rem;
      font: 0.95rem/1.5 ui-monospace, monospace;
    }
    button { font: inherit; }
    .preview {
      border: 1px solid #888;
      padding: 1rem;
      min-height: 3rem;
      overflow-wrap: anywhere;
    }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a href="#main-content">Bỏ qua điều hướng</a>
  <header>
    <p><strong>Thư viện WEB_HTML</strong></p>
  </header>

  <nav aria-label="Điều hướng chính">
    <a href="/lessons">Danh sách bài học</a>
    <a href="/security">Kiến thức bảo mật</a>
  </nav>

  <main id="main-content">
    <h1>Sanitize nội dung rich text</h1>
    <p>
      Văn bản chưa tin cậy không được đưa trực tiếp vào DOM
      như markup. Bản xem trước chỉ giữ những phần tử,
      thuộc tính và URL đã được chấp thuận.
    </p>

    <section aria-labelledby="policy-heading">
      <h2 id="policy-heading">Chính sách minh họa</h2>
      <ul>
        <li>Cho phép đoạn, nhấn mạnh, danh sách, trích dẫn, mã, liên kết và h2/h3.</li>
        <li>Không cho phép script, CSS tùy ý, iframe hoặc form.</li>
        <li>Liên kết phải là HTTPS, hoặc HTTP cùng origin khi chạy localhost.</li>
      </ul>
    </section>

    <section aria-labelledby="editor-heading">
      <h2 id="editor-heading">Nhập HTML rich text để kiểm tra</h2>
      <p id="editor-help">
        Ví dụ có định dạng hợp lệ và một thuộc tính/URL
        không được phép. Dữ liệu chỉ được xem trước tại
        trình duyệt; không gửi lên máy chủ.
      </p>

      <label for="source">Nội dung HTML cần xem trước</label>
      <textarea id="source" aria-describedby="editor-help">
<p>Chào <strong>người học HTML</strong>!</p>
<p><em>Tập trung vào cấu trúc và ngữ nghĩa.</em></p>
<p onclick="alert('không được phép')">Đoạn này không được giữ onclick.</p>
<a href="javascript:alert('không được phép')">Liên kết bị vô hiệu hóa</a>
<p><a href="https://example.org/lessons">Liên kết HTTPS</a></p>
      </textarea>

      <button id="render-button" type="button" hidden>
        Hiển thị bản xem trước
      </button>
      <p id="render-status" role="status">
        Bản xem trước chưa khởi tạo. Nội dung hướng dẫn vẫn đọc được.
      </p>
    </section>

    <section aria-labelledby="preview-heading">
      <h2 id="preview-heading">Bản xem trước</h2>
      <div id="preview" class="preview">
        <p>
          Chưa yêu cầu xem trước. Bạn vẫn có thể xem
          hướng dẫn và liên kết bài học ở phía trên.
        </p>
      </div>
    </section>

    <section aria-labelledby="learn-heading">
      <h2 id="learn-heading">Cách tự kiểm tra</h2>
      <ol>
        <li>Xem nội dung nào được giữ và thuộc tính nào bị loại.</li>
        <li>Kiểm tra thẻ a trong DevTools Elements.</li>
        <li>Chặn tải thư viện để quan sát fallback dạng text.</li>
        <li>Không dùng bản demo client này thay cho kiểm tra server.</li>
      </ol>
      <p>
        <a href="/lessons/html-security">
          Đọc bài học tiếp theo về ranh giới bảo mật
        </a>
      </p>
    </section>
  </main>

  <!-- Tải thư viện trước script ứng dụng.
       Nếu thư viện lỗi, ứng dụng vẫn phải fail closed. -->
  <script src="/vendor/dompurify/purify.min.js"></script>
  <script>
    (function () {
      const textarea = document.getElementById("source");
      const button = document.getElementById("render-button");
      const preview = document.getElementById("preview");
      const status = document.getElementById("render-status");

      if (!textarea || !button || !preview || !status) return;

      const tags = [
        "p", "br", "strong", "em",
        "ul", "ol", "li", "blockquote",
        "code", "pre", "a", "h2", "h3"
      ];

      const localHosts = new Set([
        "localhost", "127.0.0.1", "[::1]"
      ]);

      function validUrl(parsed) {
        if (parsed.protocol === "https:") return true;

        return parsed.protocol === "http:" &&
          parsed.origin === window.location.origin &&
          localHosts.has(window.location.hostname);
      }

      function sanitizeToFragment(source) {
        const fragment = window.DOMPurify.sanitize(source, {
          ALLOWED_TAGS: tags,
          ALLOWED_ATTR: ["href", "title"],
          ALLOW_DATA_ATTR: false,
          ALLOW_ARIA_ATTR: false,
          RETURN_DOM_FRAGMENT: true
        });

        // Bước policy bổ sung trên fragment đã được sanitize.
        for (const element of fragment.querySelectorAll("*")) {
          if (element.localName !== "a") {
            element.removeAttribute("href");
            continue;
          }

          const href = element.getAttribute("href");
          if (href === null || href.trim() === "") {
            element.removeAttribute("href");
            continue;
          }

          try {
            // URL base do tài liệu ứng dụng kiểm soát.
            const parsed = new URL(href, window.location.href);
            if (!validUrl(parsed)) {
              element.removeAttribute("href");
            } else {
              // Không giữ cách diễn giải URL mơ hồ.
              element.setAttribute("href", parsed.href);
            }
          } catch {
            element.removeAttribute("href");
          }
        }

        return fragment;
      }

      button.hidden = false;

      if (!window.DOMPurify) {
        status.textContent =
          "Bộ lọc HTML chưa sẵn sàng; bản xem trước " +
          "sẽ chỉ hiển thị văn bản thuần.";
      } else {
        status.textContent =
          "Bộ lọc đã sẵn sàng. Có thể xem trước nội dung.";
      }

      button.addEventListener("click", () => {
        const raw = textarea.value;

        if (!window.DOMPurify) {
          preview.textContent = raw;
          status.textContent =
            "Đã hiển thị văn bản thuần; không render HTML.";
          return;
        }

        try {
          const safeFragment = sanitizeToFragment(raw);
          preview.replaceChildren(safeFragment);
          status.textContent =
            "Đã tạo bản xem trước theo allowlist. " +
            "Hãy kiểm tra DOM và URL trong DevTools.";
        } catch (error) {
          console.error("Không xử lý được rich text:", error);
          preview.textContent = raw;
          status.textContent =
            "Không thể kiểm tra HTML. Đang hiển thị " +
            "văn bản thuần để tránh render markup chưa xử lý.";
        }
      });
    })();
  </script>
</body>
</html>
~~~

### 17.3. Các hành vi mong đợi

| Trường hợp | Điều người học nên thấy |
| --- | --- |
| DOMPurify tải và khởi tạo thành công | Nút xem trước xuất hiện; khi bấm, `p`/`strong`/`em` được render theo allowlist. |
| Đoạn có `onclick` | Chữ vẫn đọc được nhưng attribute handler không còn trong DOM bản xem trước. |
| Anchor có `javascript:` | Không còn `href` nguy hiểm ở vùng bản xem trước. |
| Anchor HTTPS hợp lệ | Có thể là liên kết HTTPS theo policy. |
| Chèn `<iframe>` hoặc `<form>` vào textarea | Không tạo iframe/form từ nội dung không tin cậy. |
| Chặn `purify.min.js` | Bản xem trước chuyển sang **hiển thị raw input như ký tự**, không parse HTML. |
| Tắt JavaScript | Nút demo không xuất hiện; heading, thông tin và các link HTML chính vẫn đọc được. |
| Tắt CSS | Cấu trúc heading/section/label/textarea/link vẫn có ý nghĩa. |
| Sanitizer ném exception | Đoạn mã `catch` hiển thị nội dung thuần và trạng thái lỗi. |

### 17.4. Những giới hạn quan trọng của bản demo

- **Không** tạo backend, API hoặc lưu bình luận thật. Nếu tích hợp vào hệ thống lưu trữ, server cần kiểm tra và sanitize theo policy tương ứng.
- **Không** cho phép ảnh, video, iframe, CSS hoặc JavaScript trong rich text. Nếu cần, phải thiết kế thêm các loại dữ liệu và policy riêng.
- Demo dùng DOMPurify có sẵn tại URL nội bộ; nếu chưa cài thư viện, bạn chỉ thử được **fallback dạng text**, không thể kết luận allowlist đã hoạt động.
- Đường dẫn `/lessons`, `/security`, `/lessons/html-security` chỉ minh họa; phải có route thật trong ứng dụng.
- Dạng `href` đã chuẩn hóa có thể được browser serialize khác cách người dùng nhập; kiểm tra **scheme, origin và khả năng điều hướng**, không so chuỗi HTML nguyên xi một cách cứng nhắc.
- Chấp nhận HTTPS **không có nghĩa website đích đáng tin**. Sản phẩm có thể cần thêm danh sách miền được duyệt hoặc cảnh báo liên kết ngoài.
- URL trên HTTP localhost được chấp nhận chỉ để phục vụ **môi trường thử nghiệm**. Không dùng ngoại lệ đó như quy tắc chấp nhận HTTP mọi nơi.
- Vùng rich text không tự trở thành một ứng dụng bị cô lập hoàn toàn. Các yêu cầu như cách ly nội dung không tin cậy có độ phức tạp cao cần thiết kế bảo mật bổ sung.

## 18. Kiểm thử bằng DevTools và bộ ca âm tính

### 18.1. Bước kiểm tra với Console/Elements

1. Mở trang demo khi thư viện được phục vụ thật.
2. Xem **Network**: tệp `purify.min.js` có trả response thành công không?
3. Nhấn nút xem trước.
4. Mở **Elements** tại `div#preview`.
5. Xem `p`, `strong` và `em` được tạo đúng không.
6. Kiểm tra không còn attribute `onclick` trên đoạn thử.
7. Kiểm tra link có `javascript:` không còn `href`.
8. Thử chèn một thẻ không cho phép trong textarea và nhấn lại.
9. Nếu thay đổi code/config, reload và kiểm tra lại mọi loại ca.

Đoạn Console hỗ trợ quan sát:

~~~js
const preview = document.getElementById("preview");

console.log("Script nodes:", preview.querySelectorAll("script").length);
console.log("Iframe nodes:", preview.querySelectorAll("iframe").length);
console.log("Form nodes:", preview.querySelectorAll("form").length);
console.log("Styled nodes:", preview.querySelectorAll("[style]").length);
console.log("Elements có ID:", preview.querySelectorAll("[id]").length);
~~~

Những phép đếm này **chỉ kiểm tra một số tính chất**. Không coi “không thấy script/iframe” là bằng chứng sanitizer an toàn trước mọi kỹ thuật XSS.

### 18.2. Kiểm tra URL các anchor đã render

~~~js
const links = document.querySelectorAll("#preview a");

console.table(Array.from(links, (link) => ({
  text: link.textContent,
  rawHref: link.getAttribute("href"),
  resolvedHref: link.href || null
})));
~~~

Trường `rawHref` là giá trị attribute trong DOM, còn `link.href` có thể là URL đã được giải quyết thành tuyệt đối. Với anchor đã bị loại href, đừng tự động suy rằng việc tồn tại `<a>` vẫn cho phép điều hướng; phải kiểm tra thuộc tính thực tế.

### 18.3. Test cả dạng dữ liệu hợp lệ và không hợp lệ

| Ca kiểm thử | Đầu vào | Mong đợi |
| --- | --- | --- |
| T1 | `<p>Chào <strong>bạn</strong></p>` | Giữ p và strong. |
| T2 | `<em>Nhấn mạnh</em>` | Giữ em. |
| T3 | `<ul><li>A</li><li>B</li></ul>` | Giữ cấu trúc danh sách. |
| T4 | `<pre><code>&lt;a&gt;</code></pre>` | Giữ pre/code, không biến ký tự trong code thành liên kết. |
| T5 | `<p onclick="...">Chữ</p>` | Giữ chữ, không giữ onclick. |
| T6 | `<a href="javascript:...">Link</a>` | Không có href thuộc scheme bị cấm. |
| T7 | `<a href="data:text/html,...">Link</a>` | Không có href data:. |
| T8 | `<a href="https://example.org/a">Link</a>` | Được giữ khi HTTPS hợp lệ theo policy. |
| T9 | `<iframe src="..."></iframe>` | Không render iframe. |
| T10 | `<form><input></form>` | Không tạo form/input từ rich text. |
| T11 | `<p style="...">Chữ</p>` | Không có style từ input. |
| T12 | `<p id="preview">Chữ</p>` | Không có id từ input. |
| T13 | `<svg>...</svg>` | Không render SVG theo policy. |
| T14 | HTML lồng không hợp lệ | Không có hành vi ngoài allowlist; nội dung hiển thị an toàn. |
| T15 | Chuỗi có `&lt;`, dấu tiếng Việt/emoji | Không bị hỏng ký tự Unicode hoặc parse thành lệnh ngoài ý muốn. |
| T16 | Thư viện sanitizer bị chặn | Chỉ text, không HTML chưa được làm sạch. |
| T17 | JavaScript bị tắt | Nội dung hướng dẫn và liên kết gốc vẫn đọc/dùng được. |
| T18 | CSP chặn inline script demo | Không có cách đưa raw HTML vào preview; trang chính vẫn hữu ích. |

Với ca `onclick="..."`, `javascript:...`, `data:...` trong bảng, dấu ba chấm là **ký hiệu mô tả** đầu vào không được phép. Không cần viết những payload nguy hiểm phức tạp để xác nhận policy.

### 18.4. Đừng kiểm tra bằng cách cố thực thi payload trong sản phẩm thật

Hãy dùng **môi trường thử nghiệm biệt lập**, dữ liệu mẫu và quan sát DOM/thuộc tính. Không thử các chuỗi có hành vi độc hại trên trang đang có người dùng/dữ liệu thật. Kết quả có thể được xác nhận bằng việc phần tử và attribute nguy hiểm **không tồn tại hoặc không còn hoạt tính** trong DOM sau sanitization.

### 18.5. Kiểm tra khả năng tiếp cận

- Heading `h1` của trang vẫn có mặt; rich text h2/h3 không phá trình tự đọc.
- Đoạn, danh sách và trích dẫn được render với ngữ nghĩa HTML thực.
- Một anchor bị loại href **không bị hiểu nhầm là liên kết hoạt động**; cân nhắc cách diễn đạt nếu nội dung gây hiểu nhầm cho người đọc.
- Link hợp lệ có tên liên kết mô tả, không dùng toàn “bấm vào đây”.
- Vùng trạng thái `role="status"` cung cấp thông tin ngắn khi bản xem trước thay đổi; tránh tự động đọc lại quá nhiều nội dung.
- Điều hướng bằng Tab/Enter không đưa người dùng đến những điều khiển giả mạo trong rich text.

### 18.6. Kiểm tra hành vi với CSS/JS bị chặn

Nếu stylesheet không tải, các đoạn HTML có ngữ nghĩa vẫn dễ đọc theo style mặc định. Nếu JS hoặc thư viện sanitizer lỗi, **đừng cho người học một vùng trống hoặc tự mở khóa raw HTML**. Nội dung chính và liên kết hướng dẫn phải ở sẵn trong HTML ban đầu.

**Tính năng xem trước** có thể không hoạt động đầy đủ khi script không chạy, nhưng điều đó không được làm mất thông tin cốt lõi hoặc biến một chuỗi chưa tin cậy thành markup không được kiểm soát.

## 19. Những sai lầm thường gặp và cách khắc phục

| Sai lầm | Vì sao nguy hiểm hoặc chưa đúng? | Cách làm phù hợp |
| --- | --- | --- |
| Gán raw comment vào `innerHTML`. | Browser parse dữ liệu như markup. | Dùng `textContent` nếu không cần định dạng; nếu cần, sanitize trước. |
| Chỉ loại `<script>`. | Event attributes, URL, iframe, CSS, namespace... vẫn có rủi ro. | Chính sách allowlist đầy đủ và sanitizer chuyên dụng. |
| Dùng regex để “lọc XSS”. | HTML parser phức tạp, chuỗi lồng/parse lại khác giả định. | Thư viện sanitizer được duy trì và thử trên DOM thực. |
| Cho phép mọi thuộc tính trên `<p>` vì p “an toàn”. | `on*`, `style`, `id` có tác động ngoài nội dung. | Allowlist thuộc tính theo phần tử và nhu cầu. |
| Cho phép `a.href` mà không kiểm tra URL. | Có thể chứa scheme không được phép. | Dùng sanitizer và URL policy kiểm tra scheme/origin. |
| Kiểm tra URL chỉ bằng `href.includes("javascript:")`. | Parsing/encoding có thể khác phép kiểm tra chuỗi đơn giản. | Parse URL bằng API phù hợp trên giá trị đã được giải mã. |
| Coi mọi URL HTTPS là “website đáng tin”. | HTTPS xác thực kết nối tới host, không bảo đảm nội dung đích lành tính. | Có chính sách origin/domain, cảnh báo link ngoài khi cần. |
| Dùng `href="#"` làm fallback cho URL bị loại. | Có thể tạo điều hướng không có ý nghĩa hoặc nhảy trang. | Loại href hoặc thay bằng văn bản rõ nghĩa. |
| Cho user đặt `target` bất kỳ. | Điều hướng có thể khó lường; tab mới có ranh giới riêng. | Giới hạn target; dùng rel an toàn khi phù hợp. |
| Mở `style` để “cho chọn màu” mà không kiểm tra. | User CSS có thể che UI/thay bố cục/kéo tài nguyên. | Dùng token kiểu dữ liệu và style do ứng dụng quản lý. |
| Mở `id`/`name` tự do. | Có thể xung đột định danh hoặc tăng rủi ro DOM clobbering. | Bỏ khỏi rich text cơ bản hoặc cấp ID do hệ thống sinh. |
| Mở `img src` tự do để hỗ trợ hình. | Tải tài nguyên ngoài, vấn đề quyền truy cập và nội dung. | Luồng upload/ảnh có chính sách riêng và URL được kiểm soát. |
| Cho phép `iframe` tùy ý. | Nhúng tài liệu ngoài, hành vi, quyền và tải tài nguyên không mong muốn. | Thành phần embed có whitelist ID/domain, CSP/sandbox/fallback. |
| Cho phép SVG/MathML chỉ vì “không phải script”. | Namespace/thuộc tính/parse có bề mặt phức tạp. | Không cho phép trừ khi có nhu cầu và policy chuyên biệt. |
| Tin vào toolbar WYSIWYG. | Client có thể bị bỏ qua hoặc gọi API trực tiếp. | Thực thi chính sách trên server. |
| Tin vào database vì chỉ nhân viên nhập liệu. | Nguồn nội bộ/import có thể bị lỗi hoặc không tin cậy. | Phân loại nguồn và kiểm soát sink như nhau. |
| Coi HTML từ Markdown mặc định an toàn. | Renderer có thể cho raw HTML/link không hợp lệ. | Cấu hình renderer và sanitize HTML output. |
| Sanitize ở client rồi gửi raw HTML lên server và coi như đã kiểm soát. | API nhận dữ liệu từ client bất kỳ. | Server xác thực và sanitize theo policy. |
| Sanitize ở server rồi client ghép thêm raw HTML. | Chuỗi sau cùng có thể vượt ranh giới đã được xử lý. | Bảo vệ sink cuối cùng; dùng DOM API an toàn. |
| Sanitize một lần rồi mãi mãi tin mọi bản ghi cũ. | Policy và thư viện có thể thay đổi, dữ liệu cũ có đường render khác. | Version hóa policy và đánh giá lại khi cần. |
| Dùng một chuỗi HTML sanitized vào JavaScript/CSS/URL tùy ý. | Sanitizer HTML fragment không giải quyết mọi context. | Escape/validate đúng ngữ cảnh đích. |
| Tự sửa HTML qua regex sau khi sanitize. | Có thể tái đưa vào cấu trúc nguy hiểm. | Giới hạn phép biến đổi; tránh tái parse không cần thiết. |
| Dùng `DOMParser` và nghĩ “đã an toàn”. | Parsing riêng chỉ dựng cây, không tự lọc policy. | Áp dụng sanitizer chuyên dụng. |
| Cho phép base do user đặt. | Có thể thay cách các URL tương đối được hiểu. | Loại `base` và kiểm soát base URL của app. |
| Coi CSP là sanitizer. | CSP chỉ bổ sung giới hạn thực thi và nguồn, không lọc HTML. | CSP + sanitization + kiểm tra sink. |
| Tạo Trusted Types policy trả về mọi chuỗi raw. | Vô hiệu hóa ý nghĩa kiểm soát sink. | Policy chỉ chấp nhận đầu ra qua cơ chế tin cậy thật. |
| Nếu DOMPurify không tải, hiển thị raw HTML để không mất định dạng. | Fail open: đúng lúc mất kiểm soát thì cho parse input nguy hiểm. | Fallback sang text thuần hoặc từ chối render rich text. |
| Dùng `innerHTML` sau một bước xử lý nhưng không kiểm thử kết quả. | Có thể bị xử lý/parse lại khác giả định. | Kiểm tra DOM cuối cùng, cập nhật sanitizer và tránh biến đổi nguy hiểm. |
| Không thử Unicode, entity và HTML lồng lỗi. | Test thiếu các trường hợp parser thực xử lý. | Kiểm tra nội dung hợp lệ, bị cấm và cạnh biên. |
| Không giữ bản HTML có ngữ nghĩa khi JS lỗi. | Nội dung cốt lõi có thể biến mất. | HTML-first, tăng cường chức năng riêng khi script sẵn sàng. |

## 20. Bài tập thực hành

### Bài 1: Phân biệt bốn hoạt động

Một trang nhận nội dung:

~~~html
<p>Học <strong>HTML</strong> &amp; CSS.</p>
~~~

**Yêu cầu:** Giải thích sự khác nhau giữa:

1. Hiển thị input bằng `textContent`.
2. Escape toàn bộ chuỗi để chèn trong HTML text.
3. Sanitize để giữ `p` và `strong`.
4. Validation độ dài nội dung.

Thao tác nào cần nếu sản phẩm muốn người dùng **thấy chữ HTML được in đậm** nhưng không được chèn hành vi tùy ý?

### Bài 2: Thiết kế allowlist nhỏ nhất

Một ô bình luận chỉ cần đoạn văn, in đậm, in nghiêng, xuống dòng và danh sách không thứ tự.

**Yêu cầu:** Đề xuất `ALLOWED_TAGS` nhỏ nhất hợp lý. Có cần cho phép `style`, `id`, `onclick` hoặc `iframe` không? Vì sao?

### Bài 3: Một thẻ an toàn nhưng thuộc tính không an toàn

~~~html
<p onclick="alert('Ví dụ')">Chào bạn</p>
~~~

**Yêu cầu:** Nếu `p` được cho phép nhưng `onclick` không được phép, nội dung sau sanitize nên còn gì? Tại sao chỉ kiểm tra `tagName === "P"` là thiếu?

### Bài 4: Kiểm tra URL trong rich text

Cho danh sách `href`:

~~~text
/lessons/dom
https://example.org/html
javascript:alert(1)
data:text/html,example
mailto:teacher@example.org
~~~

Giả sử policy cho phép **URL tương đối vào website HTTPS hiện tại và URL HTTPS ngoài**, không cho mailto.

**Yêu cầu:** Phân loại các giá trị được chấp thuận/từ chối và giải thích vì sao cần parse URL thay vì chỉ kiểm tra chuỗi con.

### Bài 5: HTML escaping hay sanitization?

Một ứng dụng chỉ cần hiển thị tên thành viên:

~~~text
<strong>Lan</strong>
~~~

**Yêu cầu:** Nên dùng `textContent` hay rich text sanitizer rồi chèn HTML? Nếu tên người dùng không hỗ trợ định dạng, tại sao?

### Bài 6: Markdown không đồng nghĩa HTML an toàn

Một trang cho viết Markdown và kết quả được chuyển thành HTML bằng thư viện renderer. Renderer có tùy chọn giữ raw HTML.

**Yêu cầu:** Đề xuất pipeline từ Markdown đầu vào tới DOM. Nếu sản phẩm không cần HTML thô trong Markdown, nên chọn cấu hình nào? Sanitization nên nằm ở đâu?

### Bài 7: Không dùng regex để xóa XSS

Một đồng nghiệp viết:

~~~js
const cleaned = html.replace(/<script[^>]*>.*?<\/script>/gis, "");
target.innerHTML = cleaned;
~~~

**Yêu cầu:** Nêu ít nhất bốn nhóm đầu vào nguy hiểm hoặc lỗi logic mà cách này không xử lý. Đề xuất kiến trúc thay thế.

### Bài 8: Kiểm soát thuộc tính trên anchor

Một chính sách cho phép `a` và `href`. Người dùng gửi:

~~~html
<a
  href="https://example.org"
  onclick="alert('Ví dụ')"
  target="_blank"
  style="display:block">
  Tài liệu tham khảo
</a>
~~~

**Yêu cầu:** Theo chính sách bài học, những thuộc tính nào nên bị loại? Nếu sản phẩm muốn mở tab mới, cần những quyết định nào?

### Bài 9: DOM clobbering

Ứng dụng có vùng xem trước `id="preview"` và một đoạn JavaScript cũ đọc `window.preview`. Rich text được phép đưa vào:

~~~html
<p id="preview">Đoạn do thành viên nhập.</p>
~~~

**Yêu cầu:** Nêu rủi ro và hai thay đổi giúp giảm phụ thuộc vào DOM globals/tên do người dùng kiểm soát.

### Bài 10: Khi sanitizer không tải

Một trang dùng DOMPurify từ đường dẫn bị lỗi 404. Code hiện tại:

~~~js
if (!window.DOMPurify) {
  target.innerHTML = rawHtml;
}
~~~

**Yêu cầu:** Chỉ ra vì sao đây là thiết kế fail open và viết lại một dòng an toàn cho nội dung thuần. Nếu sản phẩm yêu cầu bắt buộc xem trước HTML, nên thông báo gì?

### Bài 11: Sanitize ở client đã đủ chưa?

Editor chỉ cho phép nút Bold, Italic và Link. Server nhận request JSON có trường `bodyHtml`. Một người dùng có thể gọi API trực tiếp thay vì dùng editor.

**Yêu cầu:** Liệt kê các bước cần có ở server để đảm bảo nội dung không vượt policy, và mô tả cách client nên render.

### Bài 12: Hình ảnh và iframe

Một CMS muốn cho thành viên chèn:

~~~html
<iframe src="https://example.org/embed/123"></iframe>
<img src="https://images.example.org/file.webp">
~~~

**Yêu cầu:** Vì sao không nên chỉ thêm `iframe` và `img` cùng các thuộc tính `src` vào policy bình luận? Đề xuất đường nhập dữ liệu có cấu trúc cho hai loại nội dung.

### Bài 13: Thử kết quả trong DevTools

Một trang có vùng `#preview` đã được render. Viết JavaScript **chỉ đọc** để:

1. Đếm số phần tử `script` trong preview.
2. Đếm số phần tử mang thuộc tính `style`.
3. Liệt kê `href` của các anchor.

**Yêu cầu:** Giải thích vì sao ba phép kiểm tra đó chưa chứng minh hoàn toàn rằng đầu ra an toàn.

### Bài 14: Chính sách thay đổi qua thời gian

Trước đây CMS cho phép `iframe`; sau đó đội phát triển quyết định **chỉ cho phép chữ, danh sách và liên kết**.

**Yêu cầu:** Nêu cách xử lý dữ liệu đã lưu, cache, bản render cũ và quyền truy cập bản gốc. Vì sao không nên chỉ đổi toolbar editor rồi kết luận toàn bộ trang đã an toàn?

### Bài 15: Phân biệt sanitizer và CSP

Một sản phẩm bật CSP nhưng vẫn dùng:

~~~js
preview.innerHTML = rawHtmlFromApi;
~~~

**Yêu cầu:** CSP đã thay thế HTML sanitizer chưa? Nêu một cách sửa chính ở sink và một vai trò bổ sung của CSP/Trusted Types.

### Bài 16: Hành vi khi tài nguyên lỗi

Một trang bài học tải sanitizer ở phía client để render toàn bộ nội dung, kể cả tiêu đề chính, đoạn mô tả và liên kết sang bài tiếp theo. Khi thư viện bị chặn, trang chỉ còn khung trống.

**Yêu cầu:** Thiết kế lại theo hướng HTML-first: giữ phần nào ở HTML ban đầu, phần nào chờ sanitizer, và điều gì xảy ra khi thư viện tải lỗi?

## 21. Tự đối chiếu và đáp án

**Bài 1:** `textContent` hiển thị nguyên các dấu thẻ như văn bản; escaping cho phép đặt chuỗi ở một ngữ cảnh HTML text mà không bị parse thành thẻ; sanitization có thể **giữ cấu trúc p/strong** theo policy và bỏ phần không cho phép; validation kiểm tra quy tắc dữ liệu (ví dụ độ dài). Nếu mục tiêu là **giữ in đậm** từ input không tin cậy, cần **HTML sanitizer theo allowlist** trước khi render HTML, cộng với kiểm soát server/sink phù hợp.

**Bài 2:** Một policy tối giản có thể gồm:

~~~js
const allowedTags = ["p", "br", "strong", "em", "ul", "li"];
const allowedAttributes = [];
~~~

Không cần `style`, `id`, `onclick` hay `iframe`. Càng ít loại markup được phép, càng ít hành vi phải bảo vệ và kiểm thử. Nếu editor cần `ol` hoặc `blockquote` về sau, đó là quyết định mở rộng policy có chủ đích.

**Bài 3:** Kết quả mong muốn:

~~~html
<p>Chào bạn</p>
~~~

`onclick` phải bị loại. Kiểm tra tag p mà không kiểm tra thuộc tính sẽ bỏ qua khả năng phần tử hợp lệ vẫn mang hành vi nguy hiểm.

**Bài 4:** Với một trang HTTPS và đúng policy:

| URL | Kết quả | Lý do |
| --- | --- | --- |
| `/lessons/dom` | Cho phép | URL tương đối được resolve thành HTTPS của origin hiện tại. |
| `https://example.org/html` | Cho phép | Scheme HTTPS nằm trong policy. |
| `javascript:alert(1)` | Từ chối | Scheme thực thi không được cho phép. |
| `data:text/html,example` | Từ chối | Scheme data không được cho phép. |
| `mailto:teacher@example.org` | Từ chối | Policy chưa hỗ trợ mailto. |

Dùng URL parser đúng ngữ cảnh sau bước HTML sanitization, thay vì suy từ chuỗi thô chưa được parser xử lý. Trên trang HTTP localhost, policy có thể có ngoại lệ riêng cho link nội bộ trong môi trường thử nghiệm.

**Bài 5:** Dùng:

~~~js
const nameElement = document.getElementById("member-name");
nameElement.textContent = memberName;
~~~

Nếu tên thành viên không hỗ trợ định dạng, việc parse thành HTML là **không cần thiết** và tạo thêm bề mặt rủi ro. Có thể giữ đúng chuỗi `<strong>Lan</strong>` như chữ.

**Bài 6:** Pipeline:

~~~text
Markdown input
    -> giới hạn dữ liệu, kiểm tra quyền
    -> Markdown renderer cấu hình không nhận raw HTML nếu không cần
    -> HTML output được xem là chưa tin cậy
    -> sanitizer allowlist + URL policy
    -> DOM hoặc HTML sink đúng ngữ cảnh
~~~

Cấu hình renderer tắt raw HTML là một lớp giảm diện tích rủi ro; vẫn cần đánh giá liên kết và HTML được renderer tạo.

**Bài 7:** Regex chỉ tìm script bỏ sót `on*` trên thẻ hợp lệ, URL `javascript:`/`data:`, iframe/form/nhúng, style tùy ý, SVG/MathML và các trường hợp HTML parser sửa cấu trúc. Thay bằng sanitizer được duy trì, allowlist tag/attribute, kiểm soát URL và không chèn raw input vào sink.

**Bài 8:** Theo policy mẫu:

- Giữ `a`, văn bản và `href="https://example.org"` nếu URL chấp thuận.
- Loại `onclick` và `style`.
- Loại `target` nếu chính sách không cho phép.
- Nếu thực sự cần mở tab mới, chỉ nhận giá trị được quy định (thường là `_blank`) và áp dụng `rel`/referrer policy thích hợp; không nhận target tùy ý từ nội dung không tin cậy.

**Bài 9:** Rich text tự tạo ID trùng với mã ứng dụng có thể gây xung đột và tăng khả năng DOM clobbering khi code dùng property toàn cục ngầm. Hai biện pháp: (1) không cho `id`/`name` do user đặt trong rich text; (2) dùng truy vấn phần tử tường minh và biến cục bộ thay vì `window.preview`. Ngoài ra nên tách vùng rich text khỏi cây điều khiển ứng dụng.

**Bài 10:** Đây là **fail open** vì khi không còn công cụ kiểm soát, code lại cho browser parse raw HTML.

~~~js
if (!window.DOMPurify) {
  target.textContent = rawHtml;
}
~~~

Nếu bắt buộc cần bản HTML rich text, nên thông báo “Không thể hiển thị định dạng an toàn lúc này; vui lòng thử lại” hoặc giữ bản text, **không đưa raw HTML vào DOM**.

**Bài 11:** Server cần xác thực người gửi, kiểm tra quyền đăng/sửa, giới hạn kích thước và kiểu dữ liệu, chạy quy trình parse/sanitize theo policy tương ứng, kiểm tra URL, lưu theo mô hình được chọn và bảo đảm các đường render không dùng bản raw không kiểm soát. Client render text bằng `textContent` hoặc render rich text đã được xử lý qua cơ chế được tin cậy/sanitizer phù hợp. Không dựa vào toolbar editor như bằng chứng an toàn.

**Bài 12:** Cho `iframe/src` và `img/src` tự do tạo ra các rủi ro tải tài nguyên ngoài, chính sách URL, nội dung nhúng, quyền riêng tư, accessibility và kiểm soát kích thước. Thay vì nhận HTML iframe/image tùy ý, cho người dùng chọn **loại embed được hỗ trợ + ID hợp lệ** hoặc upload ảnh qua luồng kiểm tra server. Khi render, ứng dụng tự tạo phần tử có thuộc tính cố định, URL được kiểm soát, alt/title, kích thước và fallback.

**Bài 13:**

~~~js
const preview = document.getElementById("preview");

console.log(preview.querySelectorAll("script").length);
console.log(preview.querySelectorAll("[style]").length);
console.table([...preview.querySelectorAll("a")].map((a) => ({
  label: a.textContent,
  href: a.getAttribute("href")
})));
~~~

Những lệnh này phát hiện **một số loại vi phạm**, nhưng không kiểm tra hết mọi thuộc tính, namespace, script side effect hay biến đổi sau sanitization. Cần policy, thư viện được duy trì và bộ test bảo mật đầy đủ hơn.

**Bài 14:** Xem dữ liệu đã lưu qua chính sách mới, định nghĩa migration nếu cần, xử lý cache/bản render theo phiên bản policy, bảo vệ bản raw, kiểm thử lại đường xuất HTML từ server và client. Đổi toolbar chỉ tác động các thao tác UI mới, **không thay những bản ghi cũ hoặc request trực tiếp**.

**Bài 15:** CSP không tự lọc HTML được đưa vào sink; cần tránh `innerHTML` với input chưa tin cậy. Nếu không cần định dạng dùng:

~~~js
preview.textContent = rawHtmlFromApi;
~~~

Nếu cần định dạng, sanitize bằng thư viện chuyên dụng và kiểm soát policy trước khi đưa DOM/HTML vào sink phù hợp. CSP giảm khả năng thực thi một số mã không mong muốn; Trusted Types giúp siết một số DOM injection sinks trong môi trường hỗ trợ. Chúng là **phòng thủ bổ sung**.

**Bài 16:** Một cấu trúc HTML-first:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ranh giới bảo mật của HTML</title>
</head>
<body>
  <main>
    <h1>Sanitize rich text</h1>
    <p>
      Giữ định dạng được cho phép nhưng không chạy mã
      và thuộc tính nguy hiểm từ nội dung người dùng.
    </p>
    <a href="/lessons/security">Đọc bài tiếp theo</a>

    <section aria-labelledby="sample-title">
      <h2 id="sample-title">Ví dụ nâng cao</h2>
      <p id="sample-preview">
        Bản xem trước rich text chưa sẵn sàng.
      </p>
    </section>
  </main>
</body>
</html>
~~~

HTML ban đầu chứa nội dung và link chính; sanitizer/JavaScript chỉ thêm bản xem trước không thiết yếu. Khi thư viện lỗi, giữ thông báo có nghĩa hoặc hiển thị text bằng `textContent`. Không đưa raw HTML vào `innerHTML` để “cứu” trải nghiệm.

## 22. Checklist trước khi xuất bản

- [ ] Xác định rõ **nguồn rich text** và **sink** cuối cùng nhận dữ liệu.
- [ ] Nếu không cần định dạng HTML, đã dùng text/escaping thay vì parse markup.
- [ ] Nếu cần rich text, đã có sanitizer được duy trì, không tự lọc bằng regex.
- [ ] Tập `ALLOWED_TAGS` bắt đầu nhỏ và phản ánh đúng nhu cầu sản phẩm.
- [ ] Tập `ALLOWED_ATTR` không mở toàn bộ global attributes khi không cần.
- [ ] Thuộc tính được kiểm soát **theo từng phần tử**, không chỉ theo tên chung.
- [ ] Không giữ event handlers dạng `on*` từ dữ liệu người dùng.
- [ ] Không cho user cung cấp `script`, `iframe`, `object`, `embed`, `form`, `input` tùy ý trong policy cơ bản.
- [ ] Không cho user đưa CSS tùy ý qua `style` khi sản phẩm không có nhu cầu/phương án kiểm soát rõ.
- [ ] Không cho `svg`/`math`/`template` theo thói quen hoặc chỉ vì chúng “trông vô hại”.
- [ ] Không cho user đặt `base` làm thay đổi ý nghĩa URL tương đối.
- [ ] Không cho rich text tùy ý tạo `id`/`name` trùng thành phần của ứng dụng.
- [ ] `href` được xác thực theo scheme/origin và mục tiêu điều hướng của sản phẩm.
- [ ] Đã kiểm tra URL có entity/encoding, dạng tương đối, fragment, URL ngoài, tên miền quốc tế khi phù hợp.
- [ ] Không suy website an toàn chỉ vì URL sử dụng HTTPS.
- [ ] Chính sách `target`/`rel` cho link ngoài được xác định nếu hỗ trợ mở tab mới.
- [ ] Nếu hỗ trợ ảnh, có cơ chế upload/URL, alt, kích thước và quyền riêng, không mở src tùy ý.
- [ ] Nếu hỗ trợ iframe, có loại embed/ID/domain do ứng dụng quản lý và đường fallback.
- [ ] Nếu hỗ trợ Markdown, parser được cấu hình phù hợp và HTML output vẫn được đánh giá theo policy.
- [ ] Không coi toolbar WYSIWYG là ranh giới bảo mật.
- [ ] Server kiểm tra quyền và áp dụng chính sách với dữ liệu client/API/import.
- [ ] Có mô hình lưu bản raw/sanitized được xác định, không tự tin mọi bản ghi trong database.
- [ ] Đã xem xét policy version, cache và khả năng cần sanitize lại dữ liệu cũ.
- [ ] Chỉ đưa đầu ra đã được cho phép vào đúng ngữ cảnh HTML/DOM; không dùng lại bừa cho JS/CSS/URL.
- [ ] Không nối chuỗi HTML chưa tin cậy trước/sau bước sanitizer.
- [ ] Không parse lại hoặc biến đổi tùy ý đầu ra đã sanitize theo cách có thể gây mXSS.
- [ ] Thư viện sanitizer/DOM parser phía server được cập nhật và kiểm thử theo môi trường thực.
- [ ] CSP được thiết kế như lớp bổ sung, không thay thế sanitization.
- [ ] Trusted Types được dùng theo khả năng hỗ trợ và policy thật, không tạo policy chấp nhận raw input vô điều kiện.
- [ ] Khi thư viện sanitizer không tải, ứng dụng **fail closed**: text thuần hoặc thông báo không thể render HTML.
- [ ] Khi sanitizer ném exception, không render raw HTML ở nhánh `catch`.
- [ ] Đã test nội dung hợp lệ: đoạn, nhấn mạnh, danh sách, mã, trích dẫn và liên kết.
- [ ] Đã test đầu vào bị cấm: event handler, JavaScript URL, data URL, style, id/name, iframe, form, SVG.
- [ ] Đã test HTML lồng lỗi, entity, Unicode tiếng Việt và các trường hợp cạnh biên phù hợp.
- [ ] Đã kiểm tra **DOM sau render** bằng Elements/Console, không chỉ so sánh HTML source.
- [ ] Đã kiểm tra khả năng tiếp cận: heading, link name, thứ tự Tab, thông báo lỗi và tính dễ đọc.
- [ ] Không tạo liên kết nhìn giống hoạt động nhưng không có href mà không có cách diễn đạt thay thế khi cần.
- [ ] Nội dung cốt lõi của trang không phụ thuộc vào việc sanitizer phía client tải thành công.
- [ ] Khi JavaScript/CSS tải chậm hoặc gặp lỗi, heading, hướng dẫn và liên kết HTML vẫn đọc/dùng được.
- [ ] Không gọi thao tác đã an toàn hay đã lưu thành công nếu chưa có bằng chứng từ sanitizer/backend tương ứng.

## 23. Ghi nhớ trọng tâm

**Sanitize rich text là quá trình áp dụng một chính sách allowlist có thể kiểm chứng, không phải một phép thay thế chuỗi.** Phần tử được phép phải đi cùng thuộc tính được phép **theo đúng loại phần tử**; thuộc tính chứa URL phải có **quy tắc URL riêng**. Những phần tử và khả năng không phục vụ mục tiêu bài viết nên bị loại khỏi chính sách.

Với văn bản không cần định dạng, **ưu tiên `textContent`**. Với rich text cần giữ HTML, dùng **sanitizer được duy trì** và kiểm soát cả client, server, dữ liệu lưu và sink cuối cùng. Không dùng regex để tự tạo sanitizer, không tin toolbar editor, không bật raw `innerHTML` khi thư viện lỗi. CSP và Trusted Types giúp củng cố ranh giới nhưng không thay thế sanitization/escaping đúng ngữ cảnh.

Trong module WEB_HTML, bảo mật và khả năng tiếp cận phải đi cùng nhau: giữ heading, paragraph, danh sách và liên kết có nghĩa, không để HTML không tin cậy tạo giao diện hoặc hành vi giả mạo. Thiết kế **HTML-first**, chỉ tăng cường khi tài nguyên đã sẵn sàng, giúp trang vẫn đọc và sử dụng được khi CSS/JavaScript hoặc sanitizer tải chậm hay gặp lỗi.
