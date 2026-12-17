# Thực hành sửa markup tạo DOM ngoài dự kiến

## Mục tiêu bài học

Hoàn thành bài thực hành này, bạn có thể:

1. Phân biệt **HTML source**, các token do HTML parser đọc được và **DOM tree** trình duyệt thực sự tạo ra.
2. Nhận diện những lỗi markup khiến parser **tự đóng phần tử**, **bỏ qua thẻ**, **chèn phần tử ngầm** hoặc **chuyển node** sang vị trí không ngờ.
3. Kiểm tra những trường hợp quan trọng: `<p>` bọc nội dung khối, lồng `<a>`, lồng `<button>`, cấu trúc bảng thiếu `<tbody>`, nội dung sai vị trí trong `<table>`, lồng `<form>` và thứ tự tiêu đề.
4. Dùng **View Source/Network Response** và **DevTools Elements** để đối chiếu HTML được gửi với DOM sau khi parse; phân biệt thêm thay đổi DOM do JavaScript chạy.
5. Giải thích tại sao cây DOM hiển thị “có vẻ hợp lệ” sau khi parser sửa lỗi **không chứng minh HTML nguồn đúng ngữ nghĩa hay dễ tiếp cận**.
6. Sửa lỗi bằng cách sắp xếp lại **phần tử HTML có ngữ nghĩa** và quan hệ cha–con, không dựa vào CSS hoặc JavaScript để che cấu trúc sai.
7. Kiểm tra tác động tới thứ tự đọc, cấu trúc bảng, chủ sở hữu biểu mẫu, liên kết, thao tác bàn phím và DOM selectors.
8. Thực hiện một dự án trang minh họa có bản markup lỗi, bản đã sửa, bảng kiểm thử, bài tập và đáp án.
9. Giữ nội dung thiết yếu có sẵn trong HTML để trang vẫn hữu ích khi CSS/JavaScript hoặc tài nguyên khác tải chậm hay gặp lỗi.

Bài thuộc chương **Mẫu trang và thực hành** của module **WEB_HTML**. Mục tiêu của module là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, từ cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện đến cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên. Đây là bài tổng hợp: sử dụng **HTML parser và DevTools** để phát hiện khoảng cách giữa markup bạn định viết với DOM thực tế mà trình duyệt, JavaScript và công nghệ hỗ trợ phải làm việc.

## 1. Bài toán: “Tôi viết thẻ này nằm trong thẻ kia, sao Elements lại khác?”

Giả sử tác giả muốn một đoạn văn chứa khối thông báo:

~~~html
<p id="description">
  Để đăng ký:
  <div class="notice">Đọc điều kiện trước khi gửi.</div>
  sau đó tiếp tục điền biểu mẫu.
</p>
~~~

Ý định của tác giả là một phần tử `p#description` bao hết nội dung. Tuy nhiên, trong cú pháp HTML thông thường, **`div` không được đặt bên trong `p`**.

Khi HTML parser gặp `<div>` trong trạng thái đang mở một `p`, nó có thể **đóng `p` trước khi chèn div**. Hệ quả: trong DOM, `div.notice` không còn là hậu duệ của `p#description`. Văn bản phía sau có thể trở thành Text node ngoài đoạn p, và thẻ `</p>` cuối cùng cũng có thể dẫn đến một `p` rỗng ngầm theo thuật toán xử lý thẻ kết thúc.

Điều này gây lỗi thực tế:

~~~js
const description = document.getElementById("description");
console.log(description.textContent);
~~~

Kết quả **không chứa toàn bộ nội dung** mà tác giả tưởng đã đặt trong p.

Nếu CSS chọn `#description .notice` thì selector này không chọn được phần tử `div.notice`, bởi quan hệ cha–con trong DOM đã khác ý định.

### Nhiệm vụ của người sửa markup

Không sửa vấn đề bằng cách tăng độ ưu tiên selector hoặc chuyển div bằng JavaScript sau khi trang mở. Trước hết hãy **sửa HTML source** để phù hợp ngữ nghĩa và mô hình nội dung.

Một phương án:

~~~html
<section aria-labelledby="register-title">
  <h2 id="register-title">Đăng ký</h2>
  <p>Để đăng ký, hãy đọc điều kiện trước khi gửi.</p>
  <div class="notice">
    <p>Đọc điều kiện và xác nhận thông tin cần thiết.</p>
  </div>
  <p>Sau đó tiếp tục điền biểu mẫu.</p>
</section>
~~~

Ở bản sửa này, mỗi p chứa nội dung đoạn văn phù hợp; div được đặt **bên ngoài** p. Cấu trúc vẫn có thể được cải tiến theo yêu cầu nội dung thật, nhưng không còn dựa vào parser sửa một quan hệ lồng thẻ sai.

## 2. Phân biệt bốn thứ dễ bị gọi chung là “HTML”

| Khái niệm | Thực chất | Bạn quan sát ở đâu? |
| --- | --- | --- |
| **HTML source** | Ký tự trong tài liệu nguồn hoặc HTML response. | View Page Source, file HTML, Network → Response. |
| **HTML parser** | Thuật toán nhận token từ HTML và tạo cây; có quy tắc xử lý lỗi. | Suy luận từ chuẩn parsing và thử nghiệm. |
| **DOM tree** | Cấu trúc node thực tế: Document, Element, Text, Comment... | DevTools Elements, DOM API. |
| **DOM sau JavaScript** | Cây DOM có thể đã được script ứng dụng thêm, xóa, di chuyển hoặc thay văn bản. | DevTools Elements/Console sau khi trang chạy. |

Một tài liệu có thể thay đổi qua nhiều giai đoạn:

~~~text
HTML trong response
        |
        v
Tokenization + tree construction
        |
        +----> Tự đóng thẻ / chèn tbody / foster parenting...
        |
        v
DOM sau parse
        |
        +----> JavaScript thêm/xóa/chuyển node
        |
        v
DOM tại thời điểm bạn xem Elements
        |
        v
Layout / accessibility tree / rendering
~~~

**Điểm trọng tâm:** DevTools Elements phản ánh DOM đang tồn tại. Nó **không phải bản sao byte-for-byte của HTML source**.

### DOM và giao diện nhìn thấy không phải một thứ

CSS có thể:

- Đổi cách hiển thị phần tử bằng `display`.
- Thay vị trí nhìn thấy bằng flex/grid `order`.
- Ẩn vùng nội dung.
- Thêm nội dung trang trí bằng pseudo-elements.

Nhưng những việc này **không tự sửa quan hệ cha–con trong DOM**. Nếu markup lồng sai, làm đẹp trang bằng CSS không thay đổi lỗi ngữ nghĩa, thứ tự đọc hoặc việc API truy vấn sai cây.

### Không nhầm HTML parser với XML parser

HTML trong tài liệu `text/html` có cơ chế xử lý lỗi và dựng cây đặc thù. Một tài liệu XML/XHTML được phân tích theo quy tắc XML có thể báo lỗi thay vì phục hồi cùng cách. Bài này tập trung vào **HTML document được phân tích như HTML**.

## 3. Chu trình thực hành: dự đoán, quan sát, sửa, kiểm chứng

Với mỗi bài nhỏ, làm theo **sáu bước**:

1. **Đọc source:** xác định tác giả định xây những quan hệ cha–con nào.
2. **Dự đoán:** liệt kê thẻ nào có thể được parser đóng/chèn/đổi vị trí.
3. **Mở Elements:** quan sát cây đã parse bằng cách mở rộng node, không chỉ nhìn giao diện.
4. **Kiểm tra Console:** dùng `parentElement`, `children`, `childNodes`, `textContent`, `closest()`, `querySelector()` và `outerHTML` khi cần.
5. **Sửa source:** viết lại markup hợp lệ và có ngữ nghĩa.
6. **Nghiệm thu:** reload, so sánh DOM, kiểm tra thao tác bàn phím và chế độ không JavaScript.

### Ghi kết quả theo mẫu

| Trường | Nội dung cần điền |
| --- | --- |
| Mẫu lỗi | Đoạn HTML source chính xác gây lỗi. |
| Ý định của tác giả | Element nào dự định làm cha/con, tương tác nào mong đợi? |
| DOM thực tế | Quan hệ node quan sát được. |
| Cơ chế parser | Tự đóng, chèn ngầm, bỏ qua token, chuyển node hay JS mutation? |
| Bản sửa | HTML hợp lệ, dễ đọc và dễ bảo trì. |
| Kiểm tra sau sửa | DOM, keyboard, screen reader, CSS/JS tắt, validator. |

Tránh chỉ ghi “đã đẹp” hoặc “không còn lỗi Console”: trang có thể trông giống cũ nhưng **cây DOM vẫn sai**.

## 4. Thực hành A: `<p>` bị tự đóng khi gặp nội dung khối

### A1. Markup có vấn đề

~~~html
<main>
  <p id="summary">
    Hãy đọc thông báo
    <section id="important">
      <h2>Điều kiện quan trọng</h2>
      <p>Chỉ gửi khi thông tin đã chính xác.</p>
    </section>
    trước khi tiếp tục.
  </p>
</main>
~~~

Vấn đề: phần tử `p` chỉ chứa **phrasing content**, còn `section` là phần tử phân đoạn có cấu trúc riêng. Khi parser gặp thẻ bắt đầu `section` trong một p đang mở, nó **đóng p** theo quy tắc HTML.

### A2. Quan sát trong DOM

Một sơ đồ cây rút gọn có thể thấy:

~~~text
main
├── p#summary
│   └── Text("Hãy đọc thông báo ...")
├── section#important
│   ├── h2
│   └── p
├── Text("trước khi tiếp tục.")
└── p (có thể được tạo từ thẻ đóng </p> không khớp)
~~~

Whitespace Text nodes còn phụ thuộc xuống dòng/thụt lề trong source. Đừng so sánh số `childNodes` tuyệt đối nếu chưa tính chúng.

Chạy:

~~~js
const summary = document.getElementById("summary");
const important = document.getElementById("important");

console.log(important.parentElement === summary); // false
console.log(summary.contains(important));          // false
console.log(important.parentElement?.localName);   // "main"
~~~

### A3. Sửa cho đúng

~~~html
<main>
  <p>Hãy đọc thông báo trước khi tiếp tục.</p>
  <section id="important" aria-labelledby="important-heading">
    <h2 id="important-heading">Điều kiện quan trọng</h2>
    <p>Chỉ gửi khi thông tin đã chính xác.</p>
  </section>
</main>
~~~

Với nội dung chỉ là một lời nhấn mạnh trong câu, dùng phần tử phù hợp như `<strong>` hoặc `<em>` **trong p**, không cần cố nhét một section vào giữa câu.

### A4. Điểm tự kiểm tra

- `section` còn nằm trong `p` hay đã là phần tử đồng cấp?
- CSS selector phụ thuộc cha–con có chọn đúng không?
- Khi CSS bị tắt, thứ tự câu văn và heading có hợp lý không?
- Có phần văn bản nào nằm “lơ lửng” ngoài p ngoài dự tính không?

## 5. Thực hành B: thẻ liên kết `<a>` lồng nhau

### B1. Markup có vấn đề

~~~html
<p>
  <a id="course-link" href="/courses/html">
    Xem khóa học
    <a id="detail-link" href="/courses/html/details">
      Chi tiết
    </a>
  </a>
</p>
~~~

Một phần tử `a` có `href` không được chứa một phần tử `a` khác. HTML parser có các quy tắc phục hồi khi gặp **anchor bắt đầu mới trong khi anchor trước còn đang active**, nên cây cuối có thể không giữ cấu trúc lồng mà tác giả tưởng tượng.

**Không dựa vào việc click “vẫn được”** để kết luận hợp lệ. Link có thể bị tách hoặc nằm sai cấu trúc, khiến tên liên kết, vùng click và thứ tự Tab khó dự đoán.

### B2. Kiểm tra thay vì đoán bằng mắt

~~~js
const course = document.getElementById("course-link");
const detail = document.getElementById("detail-link");

console.log(course?.contains(detail)); // Không được giả định true.
console.log(detail?.parentElement?.localName);
console.log([...document.querySelectorAll("a")].map(a => ({
  label: a.textContent.trim(),
  href: a.getAttribute("href")
})));
~~~

Quan sát Elements thật và thử Tab: bao nhiêu lần nhấn Tab đến các liên kết, tên và đích của từng liên kết là gì?

### B3. Bản sửa

~~~html
<nav aria-label="Tài liệu khóa HTML">
  <a href="/courses/html">Xem khóa học</a>
  <a href="/courses/html/details">Xem chi tiết khóa học</a>
</nav>
~~~

Hai liên kết độc lập, tên dễ hiểu, không lồng nhau. Nếu đó không phải một tập điều hướng riêng, có thể đặt hai link trong p/list thay vì tạo nav chỉ để bọc mọi liên kết.

### B4. Không sửa bằng việc gắn hai listener click vào một vùng

Một script bắt sự kiện click không thể làm HTML lồng anchor sai thành đúng. Nó còn làm trang **phụ thuộc JavaScript** cho một tác vụ điều hướng vốn đã có phần tử native `<a href>`.

## 6. Thực hành C: nút `<button>` lồng nhau hoặc chứa điều khiển tương tác

### C1. Hai button lồng nhau

~~~html
<button id="outer-button" type="button">
  Xem mục
  <button id="inner-button" type="button">Mở rộng</button>
</button>
~~~

Một `button` không được chứa **interactive content** (và có thêm các ràng buộc mô hình nội dung). Khi HTML parser gặp một nút bắt đầu mới trong lúc một button đang nằm trong button scope, parser HTML có quy tắc **đóng button trước** rồi xử lý button mới. DOM có thể chứa hai button thành các phần tử đồng cấp thay vì lồng nhau.

### C2. Kiểm tra

~~~js
const outer = document.getElementById("outer-button");
const inner = document.getElementById("inner-button");

console.log(outer?.contains(inner)); // Không nên dựa vào kết quả true.
console.log(inner?.parentElement?.localName);
~~~

Sự kiện click, focus và hành vi submit của button có thể không như dự định. Đặc biệt, một button **không có `type` rõ ràng** ở trong form có thể mặc định là nút submit.

### C3. Bản sửa

~~~html
<div class="actions">
  <button type="button" id="view-topic">
    Xem chủ đề
  </button>
  <button type="button" id="expand-topic">
    Mở rộng chủ đề
  </button>
</div>
~~~

Nếu hành động “Xem chủ đề” thực chất là **đi đến URL**, dùng link:

~~~html
<div class="actions">
  <a href="/topics/html">Xem chủ đề HTML</a>
  <button type="button" id="expand-topic">
    Mở rộng mô tả
  </button>
</div>
~~~

### C4. Một lỗi khác: `<button><a href="...">...`

Một số cấu trúc tương tác lồng sai **không được parser tự sửa thành hai phần tử đồng cấp một cách đáng tin**. Ví dụ anchor bên trong button có thể vẫn tồn tại trong DOM nhưng **vi phạm mô hình nội dung** và gây rối về focus/tác vụ.

**Bài học:** DOM nhìn “có đủ hai node” vẫn có thể không đúng HTML semantics. Cần vừa kiểm tra parser vừa dùng trình kiểm tra hợp lệ HTML và bàn phím.

## 7. Thực hành D: `<tbody>` xuất hiện dù source không ghi

### D1. Source

~~~html
<table id="prices">
  <tr>
    <th scope="col">Gói</th>
    <th scope="col">Giá</th>
  </tr>
  <tr>
    <td>Cơ bản</td>
    <td>0 đồng</td>
  </tr>
</table>
~~~

HTML parser thông thường sẽ **chèn ngầm một `tbody`** khi gặp các hàng tr trực tiếp trong table theo quy tắc xây cây.

### D2. DOM quan sát được

~~~text
table#prices
└── tbody
    ├── tr
    │   ├── th
    │   └── th
    └── tr
        ├── td
        └── td
~~~

Vì vậy:

~~~js
const table = document.getElementById("prices");

console.log(table.firstElementChild?.localName); // "tbody"
console.log(table.querySelectorAll(":scope > tr").length); // 0
console.log(table.rows.length); // 2
~~~

Nếu CSS dùng selector `table > tr`, nó không chọn các hàng trong DOM đã parse. Với JavaScript, API `table.rows` truy cập hàng theo mô hình bảng, không đồng nhất với mọi Element con trực tiếp.

### D3. Bản sửa rõ ràng

~~~html
<table id="prices">
  <caption>Bảng gói học HTML</caption>
  <thead>
    <tr>
      <th scope="col">Gói</th>
      <th scope="col">Giá</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cơ bản</th>
      <td>0 đồng</td>
    </tr>
  </tbody>
</table>
~~~

Bản sửa không chỉ nói rõ cấu trúc mà còn dùng `caption`, `thead`, `tbody` và ô tiêu đề phù hợp để bảng có ý nghĩa hơn với người dùng và công nghệ hỗ trợ.

### D4. Trường hợp tạo bảng bằng DOM API

Khi JavaScript gọi:

~~~js
const table = document.createElement("table");
const row = document.createElement("tr");
table.append(row);
~~~

đây là **thao tác DOM trực tiếp**, không phải HTML parser xây cây từ chuỗi `<table><tr>`. Đừng mặc định `tbody` được tạo ngầm bởi mọi phương thức DOM. Ngược lại, một số API bảng như `insertRow()` có hành vi riêng. **Phân biệt parser từ source/innerHTML với DOM API tạo node trực tiếp**.

## 8. Thực hành E: nội dung bị chuyển ra ngoài bảng (foster parenting)

### E1. Markup có vấn đề

~~~html
<main id="content">
  <table id="schedule">
    <p id="warning">Nhớ kiểm tra giờ học.</p>
    <tr><td>Thứ hai</td></tr>
  </table>
</main>
~~~

Một `p` không phải cấu trúc được phép đặt trực tiếp trong `table` như vậy. Trong các trạng thái parser liên quan bảng, thuật toán HTML có cơ chế **foster parenting**: một số token/nội dung không phù hợp có thể được chèn **trước bảng hoặc tại vị trí khác**, thay vì trở thành hậu duệ của table.

### E2. Điều cần quan sát

Trong Elements, xem `p#warning` **không còn nằm bên trong table**. Một sơ đồ rút gọn có thể là:

~~~text
main#content
├── p#warning
└── table#schedule
    └── tbody
        └── tr
            └── td
~~~

Chính xác vị trí các Text node khoảng trắng và node khác phụ thuộc input; hãy đọc cây thực tế trước khi viết kết luận về thứ tự con.

Kiểm tra:

~~~js
const warning = document.getElementById("warning");
const schedule = document.getElementById("schedule");

console.log(schedule?.contains(warning)); // false
console.log(warning?.nextElementSibling === schedule);
~~~

### E3. Bản sửa

~~~html
<section aria-labelledby="schedule-heading">
  <h2 id="schedule-heading">Lịch học</h2>
  <p>Nhớ kiểm tra giờ học.</p>

  <table>
    <caption>Lịch học tuần</caption>
    <tbody>
      <tr>
        <th scope="row">Thứ hai</th>
        <td>Học HTML</td>
      </tr>
    </tbody>
  </table>
</section>
~~~

Không dựa vào foster parenting như một kỹ thuật bố trí nội dung. Bảng dùng cho **dữ liệu dạng hàng/cột**, còn đoạn giải thích đặt ngoài table hoặc trong caption khi phù hợp.

## 9. Thực hành F: hai `<form>` lồng nhau và điều khiển bị sai chủ sở hữu

### F1. Markup có vấn đề

~~~html
<form id="main-form" action="/apply" method="post">
  <label for="full-name">Họ và tên</label>
  <input id="full-name" name="fullName" required>

  <form id="search-form" action="/search" method="get">
    <label for="keyword">Tìm thông tin</label>
    <input id="keyword" name="q">
    <button type="submit">Tìm</button>
  </form>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

HTML **không cho phép lồng form bên trong form**. Với tài liệu HTML được parser xử lý trong trường hợp thông thường, thẻ mở form bên trong có thể **bị bỏ qua**, và thẻ đóng form phía trong có thể kết thúc form bên ngoài. Các nút/điều khiển phía sau đó có thể có **form owner** khác với dự định.

### F2. Những kết luận không nên đoán

- Không khẳng định `search-form` sẽ có một form DOM riêng chỉ vì source có thẻ.
- Không khẳng định nút “Tìm” sẽ gửi tới `/search`.
- Không khẳng định nút “Gửi đăng ký” vẫn thuộc `#main-form`.
- Không dựa vào màu sắc/viền CSS của hai vùng để suy ra form owner.

### F3. Dùng DOM API kiểm tra

~~~js
const keyword = document.getElementById("keyword");
const mainForm = document.getElementById("main-form");
const searchForm = document.getElementById("search-form");

console.log({ mainForm, searchForm });
console.log("Owner của keyword:", keyword?.form?.id ?? null);

for (const button of document.querySelectorAll('button[type="submit"]')) {
  console.log(button.textContent.trim(), button.form?.id ?? null);
}
~~~

`HTMLInputElement.form` và `HTMLButtonElement.form` phản ánh **biểu mẫu mà điều khiển thuộc về**, không đơn giản là phần tử form gần nhất nhìn thấy trên giao diện.

### F4. Sửa thành hai biểu mẫu riêng

~~~html
<section aria-labelledby="search-title">
  <h2 id="search-title">Tìm thông tin</h2>
  <form action="/search" method="get">
    <label for="keyword">Từ khóa</label>
    <input id="keyword" name="q">
    <button type="submit">Tìm</button>
  </form>
</section>

<section aria-labelledby="apply-title">
  <h2 id="apply-title">Đăng ký</h2>
  <form action="/apply" method="post">
    <label for="full-name">Họ và tên</label>
    <input id="full-name" name="fullName" required>
    <button type="submit">Gửi đăng ký</button>
  </form>
</section>
~~~

Hai form là các vùng **đồng cấp** rõ ràng. Mỗi form có `action`, `method`, label và submit riêng. Khi chạy thật, các endpoint `/search` và `/apply` phải được server cung cấp; ví dụ **không tự tạo backend**.

### F5. Nếu điều khiển nằm ngoài form trong bố cục

HTML cho phép liên kết control với một form bằng thuộc tính `form` khi cần:

~~~html
<form id="checkout" action="/checkout" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
</form>

<button type="submit" form="checkout">Gửi thông tin</button>
~~~

Đây là cơ chế hợp lệ, **không phải cách sửa mọi lỗi lồng form bằng CSS**. Cần bảo đảm ID form tồn tại, duy nhất và form owner đúng khi kiểm tra.

## 10. Thực hành G: đóng `<li>` ngầm khác lồng danh sách sai

### G1. Thiếu thẻ đóng li có thể được parser xử lý

~~~html
<ul id="chapters">
  <li>Giới thiệu
  <li>Siêu dữ liệu
  <li>Liên kết
</ul>
~~~

Trong HTML, thẻ đóng `</li>` có thể được **lược bỏ trong một số điều kiện nhất định**. Khi gặp `<li>` mới, parser xử lý việc đóng li đang mở phù hợp với thuật toán của nó.

DOM thường có ba li **đồng cấp**, không phải một chuỗi li lồng nhau:

~~~text
ul#chapters
├── li -> "Giới thiệu"
├── li -> "Siêu dữ liệu"
└── li -> "Liên kết"
~~~

**Điểm cần phân biệt:** “Parser tự đóng một thẻ” không tự động đồng nghĩa source sai. Có trường hợp **HTML cho phép bỏ thẻ kết thúc**. Tuy nhiên, với bài học và dự án cần dễ bảo trì, ghi rõ thẻ đóng thường giúp người đọc mã dễ hiểu và tránh sai khi sửa cấu trúc về sau.

### G2. Markup sai thật: đặt phần tử ngoài li vào ul

~~~html
<ul id="chapters">
  <p>Danh sách bài học:</p>
  <li>Giới thiệu</li>
  <li>Liên kết</li>
</ul>
~~~

Một `ul` bình thường phải chứa các `li` (và những phần tử hỗ trợ script theo quy tắc mô hình nội dung), không phải đoạn `p` tự do làm con trực tiếp.

Parser **không nhất thiết chuyển p ra ngoài ul** trong trường hợp này. DOM có thể vẫn giữ p bên trong ul dù HTML nguồn **không hợp lệ về ngữ nghĩa**.

### G3. Bản sửa

~~~html
<section aria-labelledby="chapters-title">
  <h2 id="chapters-title">Danh sách bài học</h2>
  <p>Chọn một chủ đề để bắt đầu.</p>
  <ul id="chapters">
    <li><a href="/lessons/intro">Giới thiệu</a></li>
    <li><a href="/lessons/links">Liên kết</a></li>
  </ul>
</section>
~~~

Đoạn giới thiệu đặt ngoài ul, từng mục li chứa nội dung phù hợp. Link chỉ hoạt động nếu URL thật tồn tại; kiểm tra đường dẫn khi triển khai.

### G4. Danh sách lồng đúng

~~~html
<ul>
  <li>
    Biểu mẫu
    <ul>
      <li>Label và input</li>
      <li>Validation</li>
    </ul>
  </li>
</ul>
~~~

Danh sách con nằm **bên trong li cha**, không nằm ngay cạnh li cha như một `ul` con trực tiếp của một `ul` khác mà không có li bao.

## 11. Thực hành H: các heading bị lồng sai

### H1. Markup gây cây ngoài dự kiến

~~~html
<h2 id="heading-a">
  Nội dung chính
  <h3 id="heading-b">Chi tiết</h3>
</h2>
~~~

Heading `h1`–`h6` không được lồng những heading khác theo cách này. Khi HTML parser gặp một thẻ heading bắt đầu mới trong khi heading trước đang mở theo trạng thái parsing liên quan, nó có thể **đóng heading trước** và tạo heading tiếp theo riêng.

### H2. Quan sát

~~~js
const first = document.getElementById("heading-a");
const second = document.getElementById("heading-b");

console.log(first?.contains(second)); // Không nên giả định true.
console.log(first?.nextElementSibling === second);
~~~

Một bộ điều hướng theo heading hoặc trình đọc màn hình sẽ đọc những heading dựa trên **DOM thực**, không dựa trên dấu thụt lề trong source.

### H3. Bản sửa

~~~html
<section aria-labelledby="heading-a">
  <h2 id="heading-a">Nội dung chính</h2>
  <section aria-labelledby="heading-b">
    <h3 id="heading-b">Chi tiết</h3>
    <p>Mô tả của phần chi tiết.</p>
  </section>
</section>
~~~

Thứ bậc heading và section phải phản ánh **nội dung thực tế**, không chỉ tăng/giảm số heading để thay kích thước chữ. Nếu chỉ muốn chữ nhỏ hơn, dùng CSS cho heading đúng cấp thay vì chọn h3 vì trông đẹp.

## 12. Thực hành I: phần tử `html`/`head`/`body` có thể xuất hiện dù source lược bỏ

### I1. HTML tối giản

~~~html
<!doctype html>
<title>Ví dụ DOM</title>
<h1>Xin chào</h1>
<p>Nội dung.</p>
~~~

HTML parser trong tài liệu `text/html` có thể tạo các phần tử `html`, `head` và `body` **theo quy tắc ngầm** ngay cả khi source không viết đủ các thẻ mở/đóng.

Trong Console:

~~~js
console.log(document.documentElement.localName); // "html"
console.log(document.head?.localName);            // "head"
console.log(document.body?.localName);            // "body"
~~~

Điểm cần lưu ý: HTML có những quy tắc **lược thẻ tùy chọn** hợp lệ trong các điều kiện nhất định. Không nên gắn nhãn mọi tag bị lược bỏ là lỗi cú pháp.

### I2. Bản khuyến nghị cho dự án học tập

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ví dụ DOM</title>
</head>
<body>
  <main>
    <h1>Xin chào</h1>
    <p>Nội dung.</p>
  </main>
</body>
</html>
~~~

Markup tường minh giúp học viên:

- Thấy rõ vùng metadata và nội dung hiển thị.
- Gắn `lang="vi"` và charset phù hợp.
- Tránh hiểu nhầm khi parser phục hồi từ HTML rút gọn.
- Có landmarks và cấu trúc dễ truy cập.

**Không suy rằng phiên bản tối giản luôn sai về mặt HTML.** Bài thực hành khuyến khích cấu trúc rõ để dễ học, dễ kiểm tra và ít bất ngờ.

## 13. Thực hành J: `<textarea>`, `<script>` và `<template>` không được parse như nội dung thường

Không phải mọi dấu `<` trong HTML source đều khởi đầu một Element node thông thường. **Trạng thái của HTML parser** phụ thuộc phần tử đang xử lý.

### J1. Nội dung trong textarea

~~~html
<label for="notes">Ghi chú</label>
<textarea id="notes" name="notes"><strong>Chữ</strong></textarea>
~~~

Ở đây `<strong>Chữ</strong>` là **văn bản ban đầu của textarea**, không tạo phần tử `strong` bên trong DOM theo cách của một p.

Kiểm tra:

~~~js
const notes = document.getElementById("notes");
console.log(notes.querySelector("strong")); // null
console.log(notes.defaultValue);            // "<strong>Chữ</strong>"
console.log(notes.value);                   // Giá trị hiện tại của control.
~~~

Một textarea có trạng thái giá trị hiện tại; sau khi người dùng nhập, `value` có thể khác `defaultValue`. Không dùng `textContent` để mặc định kết luận điều người dùng đang gõ.

### J2. Nội dung script là mã, không phải HTML con bình thường

~~~html
<script>
  const example = "<p>Chuỗi trong JavaScript</p>";
  console.log(example);
</script>
~~~

Trong tài liệu HTML, dữ liệu bên trong classic script không được hiểu là element `p` theo cú pháp thông thường. Nhưng khi viết script inline phải cẩn trọng chuỗi chứa **`</script>`**, vì parser HTML có thể coi đó là thẻ kết thúc script bất kể ý định JavaScript string. Đây là một lý do nên ưu tiên file script ngoài hoặc encoding/serialization đúng ngữ cảnh.

**Không chèn trực tiếp dữ liệu không tin cậy vào JavaScript inline** rồi giả định HTML escaping text thuần là đủ.

### J3. Nội dung template nằm trong DocumentFragment

~~~html
<template id="card-template">
  <article class="card">
    <h2>Thẻ bài mẫu</h2>
    <p>Nội dung mẫu chưa hiển thị.</p>
  </article>
</template>
~~~

Kiểm tra:

~~~js
const template = document.getElementById("card-template");
console.log(template.querySelector(".card"));         // Thường null.
console.log(template.content.querySelector(".card")); // Element article.
console.log(template.content.nodeType);               // 11 (DocumentFragment).
~~~

Nội dung của `template` được lưu ở `template.content` chứ không phải các Element con thông thường của template trong cùng vị trí DOM.

Nếu dùng script clone:

~~~js
const copy = template.content.cloneNode(true);
document.querySelector("main")?.append(copy);
~~~

thì DOM sau JavaScript **khác DOM ban đầu**, nhưng nguyên nhân là **DOM mutation**, không nhất thiết là parser tự sửa lỗi.

### J4. Bài học phân loại nguồn sai khác

| Triệu chứng | Khả năng giải thích |
| --- | --- |
| `strong` trong textarea không có Element node | Trạng thái parsing của textarea. |
| Chuỗi `"<p>..."` trong script không tạo p | Raw text/script handling. |
| Card nằm trong `template.content` | Nội dung template được tách trong fragment. |
| Card xuất hiện dưới main sau khi click | JavaScript clone và chèn node. |
| `tbody` xuất hiện khi parse table từ source | Phần tử được parser chèn ngầm. |

## 14. Thực hành K: script, thời điểm parse và DOM sau khởi tạo

### K1. Script truy vấn phần tử chưa được parse

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Thời điểm DOM</title>
  <script>
    console.log(document.getElementById("target")); // null
  </script>
</head>
<body>
  <main>
    <h1 id="target">Ví dụ</h1>
  </main>
</body>
</html>
~~~

Khi script parser-blocking chạy ở head, HTML parser chưa nhất thiết đi đến `h1#target` trong body. `null` lúc này không chứng minh markup h1 thiếu; nó chỉ là **chưa được parse**.

### K2. Cách tổ chức đơn giản

Đặt mã trong file ngoài có `defer`:

~~~html
<head>
  <script src="./inspect-dom.js" defer></script>
</head>
~~~

Tệp `inspect-dom.js`:

~~~js
const title = document.getElementById("target");
if (title) {
  console.log("Đã có:", title.textContent);
}
~~~

Với classic external script parser-inserted có `defer`, việc thực thi được hoãn đến sau khi HTML đã parse. Điều này **không sửa HTML sai cấu trúc**; nó chỉ giúp script đọc DOM khi phần tử đã tồn tại theo tiến trình parser.

### K3. Script có thể thay đổi DOM

~~~html
<main id="content">
  <h1>Chủ đề HTML</h1>
  <p id="status">Chưa cập nhật.</p>
</main>
<script>
  document.getElementById("status").textContent = "Đã cập nhật.";
</script>
~~~

Elements lúc sau có chữ “Đã cập nhật”, còn View Source có “Chưa cập nhật.”. Đó là **thay đổi từ JavaScript**, không phải parser tự điều chỉnh cấu trúc.

### K4. Tránh dùng `document.write()` để “sửa cây”

`document.write()` có những quy tắc tương tác đặc biệt với HTML parser và khả năng làm thay đổi/ghi đè tài liệu trong một số hoàn cảnh. Nó dễ tạo hành vi phụ thuộc thời điểm thực thi, khó debug và không phải giải pháp tốt để sửa markup sai.

Ưu tiên viết HTML source đúng ngay từ đầu; khi cần bổ sung giao diện động, dùng DOM API an toàn như `createElement()`, `append()` và `textContent` theo nhu cầu, đồng thời xử lý accessibility và trạng thái.

### K5. Nếu script dùng async

`<script src="./feature.js" async>` **không đợi HTML parse xong**; script có thể chạy trước hoặc sau phần tử đích được tạo. Nếu script cần DOM, dùng kiểm tra `document.readyState` hoặc tổ chức defer/module phù hợp.

Mẫu xử lý:

~~~js
function setup() {
  const target = document.getElementById("target");
  if (!target) return;
  // Khởi tạo hành vi bổ sung tại đây.
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setup, { once: true });
} else {
  setup();
}
~~~

Không sửa lỗi parse bằng cách chèn `setTimeout` đoán trước rồi hy vọng DOM cuối cùng “đúng”.

## 15. Thực hành L: phân biệt lỗi parse với lỗi HTML semantics

Có ít nhất **ba nhóm vấn đề** cần tách ra:

| Nhóm | Ví dụ | Điều xảy ra |
| --- | --- | --- |
| **Parser sửa cấu trúc** | `p` chứa div, button lồng, nested a, table có p ở sai chỗ. | DOM có thể khác cấu trúc thẻ trong source. |
| **Parser chèn phần tử ngầm hợp lệ** | `tbody`, `html`/`head`/`body`, một số thẻ đóng tùy chọn. | DOM bổ sung cấu trúc theo quy tắc, không nhất thiết source là lỗi. |
| **DOM giữ cấu trúc nhưng semantics sai** | `ul` chứa p trực tiếp, button chứa a, `img` thiếu alt, thẻ dùng sai vai trò. | DOM có thể “nhìn giống source” nhưng HTML vẫn sai hoặc khó tiếp cận. |

### L1. Markup không tự được parser làm đúng

~~~html
<ul>
  <p>Những chương nên đọc:</p>
  <li>HTML căn bản</li>
  <li>Biểu mẫu</li>
</ul>
~~~

Parser có thể giữ p như con của ul, nhưng cấu trúc này **không đáp ứng mô hình nội dung mong đợi**. Sửa HTML thay vì viện lý do “Elements vẫn có đủ node”.

### L2. Sai về chức năng dù markup có thể parse

~~~html
<div onclick="openCourse()">Mở khóa học</div>
~~~

Một div có handler click có thể chạy trên môi trường có JavaScript, nhưng nó **không tự là link**, không có `href`, không có hành vi bàn phím/focus native của anchor. Nếu chức năng thật là điều hướng:

~~~html
<a href="/courses/html">Mở khóa học HTML</a>
~~~

Đây không phải lỗi parser tự đóng thẻ, mà là lỗi chọn **phần tử sai ngữ nghĩa**. Mục tiêu bài dự án gồm sửa cả những sai lệch này khi đánh giá DOM và trải nghiệm.

### L3. Sai về thứ tự DOM dù bố cục trông đúng

~~~html
<main class="layout">
  <section id="extra"><h2>Thông tin phụ</h2></section>
  <section id="primary"><h2>Nội dung chính</h2></section>
</main>
~~~

Nếu CSS dùng `order` hoặc grid placement để làm nội dung chính hiện bên trái/đầu màn hình, **DOM order vẫn là extra rồi primary**. Trình đọc màn hình và điều hướng bàn phím không tự đổi theo vị trí nhìn thấy.

Sửa bằng cách **đặt nội dung theo thứ tự logic trong HTML**; chỉ dùng CSS bố cục nếu không tạo mâu thuẫn với dòng đọc/thao tác.

## 16. Công cụ quan sát: View Source, Elements, Console và validator

### 16.1. View Source / Network Response

Xem nội dung **trước khi parser sửa cấu trúc**. Nếu JavaScript tải HTML từ API rồi chèn, cần xem cả response của API liên quan và vị trí chèn trong code.

### 16.2. Elements / Inspector

Xem các **Element/Text nodes thực sự đang tồn tại**:

- Mở rộng `main`, `p`, `table`, `form` để nhìn quan hệ cha–con.
- Tìm `tbody` ngầm hoặc p chuyển trước table.
- Phân biệt Text node khoảng trắng với Element.
- So sánh trước/sau thao tác khi ứng dụng có script thay DOM.

### 16.3. Console: truy vấn không làm thay đổi DOM

~~~js
const target = document.getElementById("target");

console.log({
  exists: Boolean(target),
  parent: target?.parentElement?.localName,
  childElements: target?.children?.length ?? 0,
  childNodes: target?.childNodes?.length ?? 0,
  html: target?.outerHTML ?? null,
  text: target?.textContent ?? null
});
~~~

`outerHTML` của một Element là **bản serialize của DOM tại thời điểm đọc**, không nhất thiết trùng HTML source. `textContent` bao gồm dữ liệu text của các hậu duệ, không tương đương với chữ đang nhìn thấy sau CSS.

### 16.4. Validator / conformance checker

Dùng một HTML validator hoặc conformance checker đáng tin để tìm:

- Nội dung sai mô hình phần tử.
- Thẻ đóng/mở không khớp.
- ID trùng.
- Thuộc tính không hợp lệ.
- Phần tử/nhãn thiếu theo những quy tắc được công cụ hỗ trợ.

**Giới hạn:** validator không mô phỏng trọn vẹn hành vi ứng dụng, không tự kiểm tra hiệu quả thao tác bàn phím hay mọi vấn đề accessibility. Kết hợp **validator + DevTools DOM + thao tác thật**.

### 16.5. Accessibility Tree

Nếu DevTools có phần Accessibility, kiểm tra:

- Có role/accessible name hợp lý của link và button không?
- Heading có cấp đúng và thứ tự đọc rõ không?
- Bảng có caption, row/column headers phù hợp không?
- Form controls có tên từ label không, form submission có tới đích đúng không?
- Có tương tác lồng khiến tên/role của điều khiển bị hiểu không rõ không?

Không suy accessibility tree là bản sao một-một của DOM. Công nghệ hỗ trợ có thể diễn giải và lọc node theo ngữ nghĩa/hiển thị; kiểm tra với bàn phím và trình đọc màn hình khi phù hợp.

## 17. Dự án tổng hợp: điều tra một trang bài học có nhiều lỗi markup

### Bối cảnh

Một trang giới thiệu khóa WEB_HTML hiển thị tiêu đề, mục lục, danh sách chương, bảng học phí và hai form tìm kiếm/đăng ký. Tác giả báo rằng:

- CSS không chọn được thông báo nằm “bên trong đoạn giới thiệu”.
- Link “Chi tiết” có vùng click hoặc vị trí Tab bất thường.
- Nút phụ đôi khi không nằm nơi tác giả tưởng.
- Script tìm bảng không thấy hàng trực tiếp dưới table.
- Dòng lưu ý bị hiển thị trước bảng.
- Nút gửi biểu mẫu có thể submit sai chỗ.

Đừng sửa CSS/JavaScript ngay. Hãy **chẩn đoán HTML parser và DOM structure**.

### 17.1. Trang lỗi: `broken-page.html`

Đây là **mã cố tình sai để luyện tập**, không được dùng như mẫu phát hành:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trang giới thiệu WEB_HTML — bản lỗi</title>
  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 52rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }
  </style>
</head>
<body>
  <header>
    <h1>Học HTML có ngữ nghĩa</h1>
  </header>

  <nav aria-label="Điều hướng khóa học">
    <a id="course-link" href="/courses/html">
      Tổng quan khóa học
      <a id="detail-link" href="/courses/html/details">
        Xem chi tiết
      </a>
    </a>
  </nav>

  <main>
    <p id="intro">
      Chào mừng đến khóa học.
      <section id="notice">
        <h2>Lưu ý</h2>
        <p>Đọc trước khi đăng ký.</p>
      </section>
      Hãy tiếp tục xem các mục.
    </p>

    <section aria-labelledby="chapters-heading">
      <h2 id="chapters-heading">Chương học</h2>
      <ul>
        <p>Danh sách các chủ đề:</p>
        <li>Cấu trúc tài liệu</li>
        <li>Liên kết</li>
      </ul>
    </section>

    <section aria-labelledby="price-heading">
      <h2 id="price-heading">Học phí</h2>
      <table id="prices">
        <p id="price-note">Kiểm tra thông tin trước khi đăng ký.</p>
        <tr>
          <th scope="col">Gói</th>
          <th scope="col">Giá</th>
        </tr>
        <tr>
          <td>Cơ bản</td>
          <td>0 đồng</td>
        </tr>
      </table>
    </section>

    <section aria-labelledby="register-heading">
      <h2 id="register-heading">Đăng ký và tìm thông tin</h2>
      <form id="register" action="/register" method="post">
        <label for="name">Họ tên</label>
        <input id="name" name="name" required>

        <form id="search" action="/search" method="get">
          <label for="keyword">Từ khóa</label>
          <input id="keyword" name="q">
          <button type="submit">Tìm</button>
        </form>

        <button type="submit">Đăng ký</button>
      </form>
    </section>
  </main>
</body>
</html>
~~~

### 17.2. Nhiệm vụ quan sát

Mở file qua một môi trường thử nghiệm thích hợp; không gửi form thật tới các đường dẫn `/register` hoặc `/search` nếu chưa có server thử nghiệm.

Ghi lại:

1. `#notice` có phải hậu duệ của `#intro` không?
2. `#detail-link` còn nằm trong `#course-link` không?
3. Phần tử con trực tiếp của `ul` gồm những gì? Có p sai vị trí không?
4. `#prices` có con trực tiếp là `tr` hay đã có `tbody`?
5. `#price-note` có nằm trong table không?
6. `#search` có thực sự tồn tại dưới dạng form riêng không?
7. Nút “Đăng ký” có form owner nào? Nút “Tìm” có form owner nào?
8. Khi dùng Tab, từng link và button có thứ tự/nội dung dễ hiểu không?
9. Khi CSS bị tắt, thứ tự nội dung có cho thấy những văn bản bị đặt sai vị trí không?

### 17.3. Đoạn Console chỉ đọc để kiểm tra

~~~js
const intro = document.getElementById("intro");
const notice = document.getElementById("notice");
const course = document.getElementById("course-link");
const detail = document.getElementById("detail-link");
const prices = document.getElementById("prices");
const priceNote = document.getElementById("price-note");

console.table({
  noticeInsideIntro: intro?.contains(notice),
  detailInsideCourse: course?.contains(detail),
  priceNoteInsideTable: prices?.contains(priceNote),
  directTableRows: prices?.querySelectorAll(":scope > tr").length,
  tbodyCount: prices?.querySelectorAll(":scope > tbody").length
});

console.log("Form IDs:", [...document.forms].map(form => form.id));

for (const button of document.querySelectorAll('button[type="submit"]')) {
  console.log(button.textContent.trim(), button.form?.id ?? null);
}
~~~

**Quan sát kết quả trong môi trường thật**, không viết test phụ thuộc toàn bộ whitespace hoặc vị trí chính xác của mọi Text node trong source có nhiều lỗi tương tác.

### 17.4. Xác định nguyên nhân riêng cho từng lỗi

| Triệu chứng | Nguyên nhân chính | Sửa ở đâu? |
| --- | --- | --- |
| Section không nằm trong p | Parser đóng p khi gặp section. | Tách p và section thành phần tử đồng cấp. |
| Link con không nằm đúng như source | Anchor lồng nhau gây phục hồi parser. | Tách link thành hai anchor độc lập. |
| P nằm trong ul | Markup sai mô hình nội dung; parser có thể giữ nguyên. | Chuyển p ra ngoài ul. |
| `tbody` không có trong source nhưng có trong DOM | Parser chèn tbody ngầm. | Viết `thead`/`tbody` tường minh. |
| P “bị đẩy” ra khỏi table | Foster parenting. | Đặt p trước table hoặc trong phần mô tả hợp lệ. |
| Form tìm kiếm không có như dự kiến | Parser bỏ qua form lồng. | Tách hai form đồng cấp. |
| Nút submit gửi sai mục tiêu | Form owner khác dự định. | Sửa cấu trúc và kiểm tra `button.form`. |

**Đừng cố đếm những lỗi parser như “càng nhiều càng tốt”.** Mục tiêu là thấy một quan hệ sai có thể lan tới CSS selector, JavaScript, keyboard navigation và khả năng tiếp cận.

## 18. Bản sửa hoàn chỉnh: `fixed-page.html`

Trang sau là ví dụ **HTML-first**: thông tin và liên kết được viết sẵn; không cần JavaScript để đọc các mục. CSS giúp trình bày, không phải công cụ sửa cấu trúc.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Trang giới thiệu thực hành HTML có ngữ nghĩa.">
  <title>Giới thiệu khóa học WEB_HTML</title>
  <style>
    body {
      max-width: 52rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
      color: #222;
      background: #fff;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    .skip-link {
      position: absolute;
      left: -10000px;
      top: auto;
    }
    .skip-link:focus {
      left: 1rem;
      top: 1rem;
      padding: 0.5rem;
      color: #000;
      background: #fff;
      z-index: 10;
    }
    a {
      text-underline-offset: 0.15em;
      overflow-wrap: anywhere;
    }
    nav ul {
      list-style: none;
      padding: 0;
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
    }
    section {
      margin-block: 2rem;
    }
    .notice {
      border-left: 4px solid #555;
      background: #f3f3f3;
      padding: 0.75rem 1rem;
    }
    table {
      border-collapse: collapse;
      width: 100%;
    }
    th, td {
      border: 1px solid #888;
      padding: 0.5rem;
      text-align: left;
    }
    form {
      border: 1px solid #888;
      padding: 1rem;
      margin-block: 1rem;
    }
    label {
      display: block;
      margin-block-end: 0.25rem;
    }
    input, button {
      font: inherit;
      max-width: 100%;
    }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }
    @media print {
      body { margin: 0; max-width: none; }
      nav, .skip-link, form { display: none; }
      h1, h2 { break-after: avoid; }
      table { break-inside: avoid; }
    }
  </style>
</head>
<body>
  <a class="skip-link" href="#content">
    Đến nội dung chính
  </a>

  <header>
    <p><strong>Thư viện WEB_HTML</strong></p>
    <h1>Giới thiệu khóa học HTML</h1>
    <p>
      Tìm hiểu cấu trúc HTML có ngữ nghĩa,
      cách trình duyệt dựng DOM và các quy tắc biểu mẫu.
    </p>
  </header>

  <nav aria-label="Điều hướng khóa học">
    <ul>
      <li><a href="#chapters">Chương học</a></li>
      <li><a href="#prices">Thông tin học phí</a></li>
      <li><a href="#search">Tìm khóa học</a></li>
      <li><a href="#register">Đăng ký</a></li>
    </ul>
  </nav>

  <main id="content">
    <section aria-labelledby="intro-heading">
      <h2 id="intro-heading">Trước khi bắt đầu</h2>
      <p>
        Khóa học tập trung vào cấu trúc tài liệu,
        liên kết, bảng, biểu mẫu và nội dung đa phương tiện.
      </p>
      <aside class="notice" aria-labelledby="notice-heading">
        <h3 id="notice-heading">Lưu ý</h3>
        <p>Đọc thông tin khóa học trước khi đăng ký.</p>
      </aside>
      <p>
        Bạn có thể xem từng phần bằng mục lục ở phía trên.
      </p>
    </section>

    <section id="chapters" aria-labelledby="chapters-heading">
      <h2 id="chapters-heading">Chương học</h2>
      <p>Chọn chủ đề để đọc nội dung tương ứng.</p>
      <ul>
        <li>
          <a href="/lessons/document-structure">
            Cấu trúc tài liệu
          </a>
        </li>
        <li>
          <a href="/lessons/links">
            Liên kết và điều hướng
          </a>
        </li>
        <li>
          <a href="/lessons/forms">
            Biểu mẫu HTML
          </a>
        </li>
      </ul>
    </section>

    <section id="prices" aria-labelledby="prices-heading">
      <h2 id="prices-heading">Thông tin học phí</h2>
      <p>
        Ví dụ dùng số liệu minh họa;
        không đại diện bảng giá một dịch vụ thật.
      </p>
      <table>
        <caption>Gói học và giá minh họa</caption>
        <thead>
          <tr>
            <th scope="col">Gói</th>
            <th scope="col">Giá</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Cơ bản</th>
            <td>0 đồng</td>
          </tr>
          <tr>
            <th scope="row">Mở rộng</th>
            <td>100.000 đồng</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section id="search" aria-labelledby="search-heading">
      <h2 id="search-heading">Tìm khóa học</h2>
      <form action="/search" method="get">
        <label for="keyword">Từ khóa cần tìm</label>
        <input id="keyword" name="q" autocomplete="off">
        <button type="submit">Tìm khóa học</button>
      </form>
    </section>

    <section id="register" aria-labelledby="register-heading">
      <h2 id="register-heading">Đăng ký khóa học</h2>
      <form action="/register" method="post">
        <label for="full-name">Họ và tên</label>
        <input
          id="full-name"
          name="fullName"
          autocomplete="name"
          required>

        <label for="email">Địa chỉ email</label>
        <input
          id="email"
          name="email"
          type="email"
          autocomplete="email"
          required>

        <button type="submit">Gửi đăng ký</button>
      </form>
    </section>
  </main>

  <footer>
    <p>Trang minh họa cho mục đích học HTML.</p>
  </footer>
</body>
</html>
~~~

### 18.1. Những gì bản sửa bảo đảm ở mức markup

- Một `main` với ID `content` để skip link đến đúng vùng.
- Các vùng `header`, `nav`, `main`, `footer` có vai trò cấu trúc phù hợp; `aside` chứa lưu ý bổ sung.
- Các liên kết điều hướng riêng biệt, không có `a` lồng nhau.
- Mỗi đoạn p chỉ chứa nội dung phù hợp.
- Các li nằm đúng trong ul và đoạn giới thiệu nằm ngoài ul.
- Bảng có caption, thead/tbody rõ ràng và ô th theo row/col.
- Hai form **không lồng nhau**, mỗi form có action/method và nút submit riêng.
- Tên form controls đến từ các label liên kết đúng for/id.
- Nội dung và cấu trúc vẫn đọc được nếu CSS/JavaScript không chạy.
- Phần in dùng CSS độc lập nhưng không xóa nội dung chính.

### 18.2. Những gì bản sửa **chưa tự bảo đảm**

Các URL `/lessons/...`, `/search`, `/register` là **đường dẫn minh họa**. Bản HTML không tạo route/backend thật, cũng không gửi/lưu dữ liệu thành công nếu server chưa xử lý. Khi đưa lên sản phẩm, phải:

1. Cấu hình những URL đó hoặc thay bằng route có thật.
2. Kiểm tra validation và xử lý dữ liệu biểu mẫu ở server.
3. Có màn hình/thông báo kết quả nghiệp vụ trung thực.
4. Kiểm thử trên nhiều viewport, thiết bị và công nghệ hỗ trợ.
5. Đối chiếu nội dung khóa học và học phí với dữ liệu đã phê duyệt.

**Đừng báo form “đã hoạt động đầy đủ” chỉ vì `button.form` đúng và nút có thể bấm.** Bài này xác minh cấu trúc HTML, không giả lập hệ thống xử lý đăng ký.

## 19. So sánh sau sửa: checklist DOM có thể kiểm chứng

Chạy đoạn chỉ đọc sau trên `fixed-page.html`:

~~~js
const main = document.querySelector("main");
const nav = document.querySelector('nav[aria-label="Điều hướng khóa học"]');
const tables = document.querySelectorAll("table");
const forms = [...document.forms];

console.table({
  mainCount: document.querySelectorAll("main").length,
  namedNavCount: document.querySelectorAll("nav[aria-label]").length,
  nestedAnchorCount: document.querySelectorAll("a a").length,
  nestedButtonCount: document.querySelectorAll("button button").length,
  directParagraphInList: document.querySelectorAll("ul > p").length,
  directTableRows: document.querySelectorAll("table > tr").length,
  tablesWithCaption: document.querySelectorAll("table > caption").length,
  formsCount: forms.length
});

console.log("Main:", main?.id, "Nav:", Boolean(nav));
console.log("Các section:", [...document.querySelectorAll("main > section")]
  .map((s) => s.id || s.querySelector("h2")?.textContent.trim()));

for (const form of forms) {
  const submitButtons = [...form.querySelectorAll('button[type="submit"]')];
  console.log(form.action, form.method, submitButtons.map(b => ({
    label: b.textContent.trim(),
    belongsToForm: b.form === form
  })));
}

for (const table of tables) {
  console.log("Caption:", table.caption?.textContent.trim());
  console.log("Thead:", Boolean(table.tHead));
  console.log("Tbody:", table.tBodies.length);
}
~~~

### Giới hạn các phép đếm

Đoạn trên giúp xác minh **một số** quy tắc DOM. Nó không chứng minh mọi nhãn, accessibility name, thứ tự Tab, URL hoặc yêu cầu server đều đúng.

Ví dụ, `document.querySelectorAll("a a").length === 0` **không tự chứng minh** source không từng chứa anchor lồng; parser đã có thể tách chúng ra. Vì vậy luôn **đối chiếu source với DOM** và chạy validator.

### Kiểm tra dựa vào cấu trúc cần có

| Điều muốn đạt | Đo bằng DOM | Xác minh thêm |
| --- | --- | --- |
| Có một main | `querySelectorAll("main").length === 1` | Nội dung chính có mặt, skip link đúng. |
| Navigation có tên | `nav[aria-label]` | Tên rõ, link đúng đích. |
| Không anchor lồng | `querySelectorAll("a a")` | Đọc source + validator vì parser có thể sửa. |
| Không form lồng | `document.forms`, `button.form` | Đọc source + validator, thử submit đúng endpoint. |
| Bảng có cấu trúc rõ | `table.caption`, `tHead`, `tBodies` | Kiểm tra th/scope và nội dung bảng. |
| ID fragment hợp lệ | `getElementById()` | ID duy nhất, click thực, thứ tự focus. |
| Heading đúng cấp | Danh sách h1...h6 | Kiểm tra cấu trúc nội dung và screen reader. |

## 20. Quy trình debug khi sự cố vẫn còn sau khi sửa markup

### Bước 1 — Xác nhận đang xem đúng tài liệu

Kiểm tra `document.URL`, response HTML và phiên bản build. Một trang trong cache cũ có thể khác file bạn vừa sửa.

~~~js
console.log(document.URL);
console.log(document.readyState);
console.log(document.querySelector("title")?.textContent);
~~~

### Bước 2 — Tắt JavaScript trong bản thử nghiệm

Nếu DOM đã khác source **ngay cả khi JS không chạy**, nguyên nhân có thể là HTML parser. Nếu DOM chỉ thay đổi khi JS chạy, cần xem phần code DOM mutation/hydration và thời điểm.

**Không suy rằng mọi script đã tắt chỉ vì Console không in log.** Phải dùng công cụ/cấu hình thử nghiệm thật.

### Bước 3 — So với response, không chỉ file trên máy

Nếu server dùng template/SSR, HTML được gửi có thể khác file source của tác giả. Network Response phản ánh tài liệu trình duyệt thực nhận.

### Bước 4 — Kiểm tra selector có phụ thuộc lồng thẻ không

Ví dụ:

~~~css
#intro #notice {
  border: 2px solid;
}
~~~

Nếu `#notice` không nằm dưới `#intro` trong DOM thì selector không chọn. Sửa quan hệ HTML, không tăng `!important` để giải quyết sai quan hệ node.

### Bước 5 — Kiểm tra form owner, không chỉ vị trí nhìn thấy

~~~js
for (const control of document.querySelectorAll("input, select, textarea, button")) {
  console.log(
    control.localName,
    control.id || control.name || "(không tên)",
    control.form?.id ?? "(không thuộc form có id)"
  );
}
~~~

Nếu form không có ID, `control.form?.id` có thể là chuỗi rỗng dù control **đang thuộc một form**. Đừng coi việc in ra chuỗi trống là “không có form”; xem đối tượng `control.form` thực tế.

### Bước 6 — Kiểm tra thứ tự DOM và accessibility

CSS có thể đổi layout mà không đổi DOM; chạy thử Tab từ đầu trang, nghe thứ tự heading và đọc tên của các link/button.

### Bước 7 — Sửa từ nguồn tạo markup

Nếu HTML sinh từ component/template, sửa **template hoặc component tạo HTML nguồn**, không sửa tay DOM trong DevTools rồi coi đã sửa ứng dụng. Sửa DOM trong DevTools chỉ là thử nghiệm tạm thời.

### Bước 8 — Tạo regression test

Ghi lại ca “trước sửa DOM sai thế nào” và “sau sửa đạt gì”, ví dụ:

~~~text
CASE: TABLE_STRUCTURE
Given: HTML tài liệu được parse từ bản phát hành
When: lấy #prices và xem cây
Then: bảng có caption và hàng ở thead/tbody
And: không có phần p nằm sai vị trí trong table
And: thứ tự đọc của tiêu đề, mô tả, bảng đúng
~~~

Một test DOM đơn lẻ có thể bỏ sót lỗi source được parser sửa ngầm; kết hợp validator hoặc lint cho HTML đã sinh.

## 21. Ma trận kiểm thử dự án trước và sau khi sửa

Một dự án hoàn chỉnh nên kiểm tra **nguồn, DOM và trải nghiệm**. Không chỉ chụp ảnh trước/sau rồi kết luận.

| Ca | Thiết lập | Hành động | Kỳ vọng sau sửa |
| --- | --- | --- | --- |
| P01 | Browser có JS | Mở `fixed-page.html` | Nội dung đầy đủ, h1/main/nav rõ ràng. |
| P02 | Xem source | Đọc đoạn giới thiệu và aside | P và aside không lồng sai. |
| P03 | Elements | Mở `main > section` | Các phần ở thứ tự logic, không có p rỗng ngoài ý muốn. |
| P04 | Elements | Tìm mọi anchor | Không anchor lồng nhau; tên, href rõ. |
| P05 | Bàn phím | Tab qua menu | Từng link có focus hiển thị và đích hợp lý. |
| P06 | Elements | Kiểm tra ul/li | Chỉ có li là mục danh sách thông thường; mô tả ở ngoài ul. |
| P07 | Elements | Xem table | Có caption, thead, tbody, th/scope phù hợp. |
| P08 | Console | Query `table > tr` | Không phụ thuộc row là con trực tiếp. |
| P09 | Console | Kiểm tra `document.forms` | Hai biểu mẫu độc lập. |
| P10 | Console | Kiểm tra `button.form` | Nút tìm thuộc form tìm, nút đăng ký thuộc form đăng ký. |
| P11 | Validator | Kiểm tra HTML source | Không còn lỗi lồng phần tử đã nhận diện. |
| P12 | JavaScript tắt | Mở fixed page | Heading, link, table, form vẫn có mặt. |
| P13 | CSS tắt | Đọc từ đầu trang | Thứ tự nội dung đúng, link/form có ngữ nghĩa. |
| P14 | Viewport nhỏ | Zoom hoặc thu hẹp cửa sổ | Nội dung còn đọc được, không bị che bởi bố cục. |
| P15 | Trình đọc màn hình | Di chuyển theo heading/landmark | Vùng và heading có tên/cấp hợp lý. |
| P16 | Không có backend | Trước khi submit form | Không tuyên bố dữ liệu đã được lưu. |
| P17 | HTML response lỗi | Gây một lỗi parser riêng trong môi trường thử | DevTools cho thấy DOM khác source có thể xác minh. |
| P18 | Script chèn node | Quan sát Elements sau thao tác | Phân biệt mutation do script với parser recovery. |
| P19 | Mạng chậm | Mở bản HTML chính | Nội dung thiết yếu đọc được trước script/tài nguyên phụ. |
| P20 | Chế độ in | Xem Print Preview nếu hỗ trợ | Nội dung phần giới thiệu/bảng không bị mất. |

### Cần ghi kết quả đúng thực tế

Ví dụ:

~~~text
Mã ca: P10
Tài liệu: fixed-page.html
Trình duyệt: <tên và phiên bản thực>
Thiết lập: DOM đã parse, không submit tới server thật
Hành động: đọc button.form của hai nút submit
Kỳ vọng: từng nút thuộc form tương ứng
Quan sát: <kết quả Console thực tế>
Kết luận: PASS / FAIL / BLOCKED
~~~

Đừng tự điền giá trị phiên bản, kết quả Console hay số liệu hiệu năng nếu chưa chạy thử. Nếu ca liên quan server chưa có endpoint, ghi **BLOCKED** cho phần nghiệp vụ, không coi HTML có nút submit là PASS toàn bộ.

## 22. Những lỗi và ngộ nhận thường gặp

| Nhận định sai hoặc thao tác sai | Vấn đề thực tế | Hướng xử lý |
| --- | --- | --- |
| “Source thụt vào như vậy tức là node nằm trong node kia.” | Parser không dùng indentation để quyết định mô hình nội dung hợp lệ. | Xem Elements/DOM API, sửa lồng thẻ. |
| “Elements khác source thì DevTools hỏng.” | Parser có thể phục hồi hoặc script sửa DOM. | Tách source, parser output và JS mutation. |
| “Browser hiển thị được tức HTML hợp lệ.” | HTML parser có cơ chế sửa lỗi. | Validator + DOM + kiểm thử chức năng. |
| “P có thể chứa mọi loại khối.” | `p` chỉ chứa phrasing content. | Đặt section/div ở ngoài p. |
| “Đóng p cuối cùng sẽ giữ tất cả trong p.” | p có thể đã bị đóng ngầm sớm. | Sửa cấu trúc source, không dựa vào `</p>` phía sau. |
| “Tôi đã viết a bên trong a nên chắc là link con.” | Nested anchor sai; parser có thể tách/chỉnh. | Dùng hai a đồng cấp. |
| “Button chứa button là một nhóm nút.” | Nested interactive content không hợp lệ. | Dùng container phù hợp với button đồng cấp. |
| “Một button chứa a thì vẫn ổn vì DOM có hai node.” | Parser không nhất thiết tự sửa lỗi semantics; focus/click bị rối. | Dùng a cho navigation, button cho action. |
| “Nếu source không có tbody thì DOM không có.” | Parser có thể chèn tbody ngầm. | Viết cấu trúc table tường minh. |
| “CSS table > tr chọn mọi hàng.” | DOM thực thường có tbody giữa table/tr. | Dùng selector phù hợp với cấu trúc thực. |
| “Đặt p trong table là cách cho ghi chú sát hàng.” | Foster parenting có thể đưa p ra ngoài. | Đặt mô tả ngoài table/caption phù hợp. |
| “Form lồng form tạo hai form.” | Parser có thể bỏ thẻ form bên trong. | Tách form đồng cấp, kiểm tra form owner. |
| “Button submit gần form nào thì submit form đó.” | Quan hệ form ownership có quy tắc riêng và thuộc tính form. | Kiểm tra `button.form`, ID và source. |
| “Mọi li không có end tag là lỗi.” | HTML cho phép bỏ `</li>` trong một số trường hợp. | Phân biệt optional tags với markup thật sự sai. |
| “P trong ul sẽ được parser tự đưa ra ngoài.” | Không nhất thiết có cơ chế sửa đúng như mong muốn. | Đặt p ngoài ul theo content model. |
| “Heading cấp khác nên lồng h3 trong h2.” | Heading không phải container cho heading khác. | Dùng các heading đồng cấp trong section lồng phù hợp. |
| “Thiếu html/head/body nghĩa DOM không có chúng.” | Parser HTML có thể chèn node ngầm. | Kiểm tra `document.documentElement/head/body`. |
| “Trong textarea có strong nên giao diện in đậm.” | Textarea chứa giá trị dạng text. | Dùng control theo mục đích nhập dữ liệu. |
| “Template con nằm trong querySelector bình thường.” | Template content ở DocumentFragment riêng. | Truy vấn `template.content`. |
| “Script trong head query null vì id sai.” | Có thể DOM chưa parse tới body. | Dùng defer/module/readyState đúng. |
| “Đặt setTimeout là sửa lỗi parser.” | Delay không sửa markup sai và không chắc chờ đủ. | Sửa source và thời điểm chạy độc lập. |
| “DOM có li/anchor đầy đủ thì parser đã sửa đúng tất cả.” | Semantics có thể còn sai dù cây có vẻ đầy đủ. | Validator/accessibility/keyboard test. |
| “CSS order đổi thứ tự DOM.” | Chỉ đổi vị trí nhìn thấy, không đổi document order. | Đặt thứ tự source theo logic. |
| “Mất style thì không còn cấu trúc.” | HTML semantic vẫn có ngữ nghĩa nếu viết đúng. | Thiết kế HTML-first. |
| “Mỗi lỗi markup chỉ ảnh hưởng hiển thị.” | Có thể ảnh hưởng JS query, form submit, focus, AT. | Test nhiều lớp. |
| “Chỉ cần một Console log không lỗi là xong.” | Sự cố có thể không ném exception. | Kiểm tra DOM, interactive behavior và source. |
| “HTML sanitizer là giải pháp sửa nesting bị lỗi.” | Sanitizer bảo vệ dữ liệu không tin cậy, không thay thiết kế markup đúng. | Phân biệt input-security với HTML conformance. |
| “Có thẻ a trong DOM tức href chạy thật.” | Đích có thể không tồn tại hoặc bị chặn. | Thử điều hướng, Network và fallback. |
| “Submit button xuất hiện tức backend đã lưu.” | HTML không tự xử lý nghiệp vụ phía server. | Test endpoint và thông báo kết quả thật. |
| “Sửa DOM trong Elements rồi đã sửa project.” | DevTools edit tạm thời không thay source/bản build. | Sửa đúng file/component sinh markup. |

## 23. Bài tập thực hành

Các bài dưới đây **độc lập**. Làm từ nguồn HTML đã cho, không cộng dồn mọi ví dụ thành một document rồi suy ra một cây chung. Trừ khi nêu khác, giả định tài liệu được browser phân tích như `text/html`.

### Bài 1 — Tại sao selector không chọn được section?

Cho:

~~~html
<p id="intro">Giới thiệu <section id="detail">Chi tiết</section> kết thúc.</p>
~~~

**Yêu cầu:** Dự đoán `document.querySelector("#intro #detail")`; giải thích cơ chế parser và viết lại để có đoạn giới thiệu + section hợp lệ.

### Bài 2 — So sánh source và Elements

Một lập trình viên thấy `<tbody>` trong Elements nhưng source chỉ có:

~~~html
<table><tr><td>Xin chào</td></tr></table>
~~~

**Yêu cầu:** Ai tạo tbody? Source thiếu tbody có luôn là lỗi HTML không? Viết bản cấu trúc rõ ràng.

### Bài 3 — Foster parenting

~~~html
<main>
  <table>
    <p id="note">Giải thích bảng.</p>
    <tr><td>A</td></tr>
  </table>
</main>
~~~

**Yêu cầu:** `#note` có được bảo đảm là con của table không? Viết markup hợp lý để ghi chú đặt trước bảng.

### Bài 4 — Nested anchor

~~~html
<a href="/courses">Danh sách
  <a href="/courses/html">Khóa HTML</a>
</a>
~~~

**Yêu cầu:** Vì sao không nên dựa vào thứ tự hoặc quan hệ lồng từ source? Viết lại hai link có tên dễ hiểu.

### Bài 5 — Button trong button

~~~html
<button type="button">Tác vụ
  <button type="button">Chi tiết</button>
</button>
~~~

**Yêu cầu:** Nêu vấn đề mô hình nội dung, tác động DOM/parser và viết lại thành hai nút đồng cấp.

### Bài 6 — Button chứa anchor

~~~html
<button type="button">
  <a href="/help">Trợ giúp</a>
</button>
~~~

**Yêu cầu:** DOM có thể chứa cả button và a nhưng HTML đã đúng chưa? Nếu mục đích là điều hướng, nên dùng phần tử nào?

### Bài 7 — Form owner

~~~html
<form id="outer" action="/save">
  <input name="title">
  <form id="inner" action="/lookup">
    <input name="q">
  </form>
  <button type="submit">Lưu</button>
</form>
~~~

**Yêu cầu:** Có thể chắc chắn `inner` trở thành form DOM riêng không? Dùng property nào để kiểm tra nút “Lưu” thuộc form nào? Viết lại hai form đồng cấp.

### Bài 8 — Lược end tag li

~~~html
<ul><li>Đầu tiên<li>Thứ hai<li>Thứ ba</ul>
~~~

**Yêu cầu:** DOM thường có mấy li trực tiếp trong ul? Việc lược `</li>` có luôn là lỗi không? Viết bản source rõ hơn.

### Bài 9 — P trực tiếp trong ul

~~~html
<ul>
  <p>Các chủ đề học:</p>
  <li>HTML</li>
  <li>CSS</li>
</ul>
~~~

**Yêu cầu:** Vì sao không được kết luận parser sẽ luôn chuyển p ra ngoài ul? Sửa ngữ nghĩa.

### Bài 10 — Heading lồng sai

~~~html
<h2>Biểu mẫu <h3>Validation</h3></h2>
~~~

**Yêu cầu:** Viết lại dùng section và heading phù hợp. Nếu muốn chữ “Validation” nhỏ hơn, CSS có nên là lý do duy nhất để chọn h3?

### Bài 11 — DOM ngầm

~~~html
<!doctype html>
<title>Trang thử</title>
<h1>Tiêu đề</h1>
~~~

**Yêu cầu:** Kể những Element node `html/head/body` mà parser có thể tạo ngầm. Mẫu source này có nhất thiết không hợp lệ chỉ vì thiếu các tag đó không? Viết bản có `lang="vi"` và metadata rõ ràng.

### Bài 12 — Textarea

~~~html
<textarea id="content"><em>Mẫu nhập</em></textarea>
~~~

**Yêu cầu:** `document.querySelector("#content em")` trả gì? Viết cách đọc giá trị hiện tại khi người dùng đã gõ thay đổi.

### Bài 13 — Template content

~~~html
<template id="row-template">
  <p class="row">Dữ liệu mẫu</p>
</template>
~~~

**Yêu cầu:** Viết code lấy element `.row` trong template và tạo bản sao đưa vào `main` (nếu main tồn tại). Giải thích vì sao node bản sao không phải “parser tự sửa lỗi”.

### Bài 14 — Script chạy trước DOM

~~~html
<head>
  <script>console.log(document.getElementById("topic"));</script>
</head>
<body>
  <h1 id="topic">HTML</h1>
</body>
~~~

**Yêu cầu:** Vì sao script có thể in `null` dù ID đúng? Nêu hai cách xử lý thời điểm khởi tạo khi mã ở tệp ngoài.

### Bài 15 — CSS order

Source đặt section “Bổ sung” trước section “Nội dung chính”; CSS làm “Nội dung chính” hiện bên trái/trên cùng.

**Yêu cầu:** DOM order có đổi không? Thứ tự đọc/công nghệ hỗ trợ có nhất thiết đổi theo CSS không? Cần sửa ở đâu?

### Bài 16 — Viết đoạn kiểm tra

Một trang có các ID:

~~~text
#main-content
#course-nav
#prices
#search-form
#register-form
~~~

**Yêu cầu:** Viết JavaScript **chỉ đọc** để kiểm tra sự tồn tại của các phần tử, số `tbody` bên trong bảng và form owner của mọi nút `type="submit"`. Không dùng code để sửa DOM thay cho việc sửa source.

### Bài 17 — Phân biệt parse và mutation

View Source chứa:

~~~html
<p id="status">Chưa xử lý</p>
~~~

Elements sau khi tải trang chứa:

~~~html
<p id="status">Đã xử lý</p>
~~~

**Yêu cầu:** Có đủ căn cứ để kết luận HTML parser tự đổi chữ không? Cần kiểm tra gì để xác định JavaScript đã đổi DOM?

### Bài 18 — Sửa trang tổng hợp

Nhận đoạn source:

~~~html
<main>
  <p>
    Chọn chủ đề
    <div><a href="/html">HTML</a></div>
  </p>
  <ul><p>Danh sách</p><li>Trang chủ</li></ul>
  <table><tr><th>Gói</th><td>Cơ bản</td></tr></table>
</main>
~~~

**Yêu cầu:** Viết lại markup có ngữ nghĩa, không lồng sai p/ul, có tiêu đề bảng và thứ tự nội dung dễ đọc. Khi không có JavaScript, người học còn mở được liên kết HTML không?

## 24. Đáp án và tự đối chiếu

### Đáp án 1 — Section không ở trong p

Vì khi parser gặp `<section>`, nó có thể đóng p đang mở, nên selector `#intro #detail` **không chọn được** section theo ý định. Một bản sửa:

~~~html
<section aria-labelledby="detail-heading">
  <p>Giới thiệu.</p>
  <h2 id="detail-heading">Chi tiết</h2>
  <p>Kết thúc phần giới thiệu và chuyển sang nội dung chi tiết.</p>
</section>
~~~

Nếu nội dung là một câu duy nhất, không nên dùng section ở giữa; dùng strong/em hoặc phần tử phrasing thích hợp.

### Đáp án 2 — Tbody do parser chèn

Trong chế độ parse HTML source, browser có thể tạo `tbody` dù mã nguồn viết tr trực tiếp trong table. Đây là quy tắc xây cây, **không tự đủ để khẳng định HTML thiếu tbody là lỗi**, vì thẻ tbody có thể được lược trong điều kiện cho phép.

Một bản rõ ràng:

~~~html
<table>
  <caption>Ví dụ bảng</caption>
  <tbody>
    <tr><td>Xin chào</td></tr>
  </tbody>
</table>
~~~

Nếu có hàng tiêu đề, nên thêm thead/th theo nội dung, không tự biến mọi ô dữ liệu thành th.

### Đáp án 3 — P trước table

`p#note` không được bảo đảm là con table; trong trường hợp table parsing cụ thể, foster parenting có thể chèn nó bên ngoài/đứng trước bảng. Sửa:

~~~html
<section aria-labelledby="table-title">
  <h2 id="table-title">Giải thích bảng</h2>
  <p>Đọc chú thích trước khi xem các hàng dữ liệu.</p>
  <table>
    <caption>Bảng minh họa</caption>
    <tbody><tr><td>A</td></tr></tbody>
  </table>
</section>
~~~

### Đáp án 4 — Hai anchor đồng cấp

Không lồng anchor:

~~~html
<nav aria-label="Khóa học">
  <a href="/courses">Xem tất cả khóa học</a>
  <a href="/courses/html">Xem khóa HTML</a>
</nav>
~~~

Parser HTML có thuật toán xử lý anchor lồng, nên DOM có thể không như source. Bản sửa có hai link riêng với accessible name độc lập. Nếu chúng không tạo thành một nhóm điều hướng, có thể đặt trong đoạn văn hoặc danh sách liên kết phù hợp.

### Đáp án 5 — Hai button đồng cấp

~~~html
<div class="actions">
  <button type="button">Thực hiện tác vụ</button>
  <button type="button">Xem chi tiết tác vụ</button>
</div>
~~~

Button lồng nhau không hợp lệ; parser có thể đóng button ngoài khi gặp button mới. Ngay cả khi DOM có những button, vẫn phải thử focus, click, tác dụng của `type` và việc submit nếu đặt trong form.

### Đáp án 6 — Dùng anchor cho navigation

DOM có cả button và a **không đồng nghĩa** nesting tương tác hợp lệ. Nếu mục tiêu là điều hướng:

~~~html
<a href="/help">Mở trang trợ giúp</a>
~~~

Không cần button bọc bên ngoài. Đường dẫn phải thật sự tồn tại; CSS có thể trang trí anchor như một nút **mà không làm nó đổi ngữ nghĩa điều hướng**.

### Đáp án 7 — Tách form và kiểm tra owner

Không thể bảo đảm `form#inner` được tạo riêng từ nguồn lồng form. Kiểm tra bằng:

~~~js
const save = [...document.querySelectorAll("button")]
  .find(button => button.textContent.trim() === "Lưu");
console.log(save?.form);
~~~

Bản sửa:

~~~html
<form id="lookup-form" action="/lookup" method="get">
  <label for="query">Từ khóa</label>
  <input id="query" name="q">
  <button type="submit">Tra cứu</button>
</form>

<form id="save-form" action="/save" method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title">
  <button type="submit">Lưu</button>
</form>
~~~

Từng form có mục đích, label, action và submit riêng. Các endpoint là **minh họa**, cần server thật để xử lý dữ liệu.

### Đáp án 8 — Các li đồng cấp

DOM parser thông thường tạo **ba li**. Việc lược end tag `</li>` có thể hợp lệ trong ngữ cảnh cho phép:

~~~html
<ul>
  <li>Đầu tiên</li>
  <li>Thứ hai</li>
  <li>Thứ ba</li>
</ul>
~~~

Thêm end tag giúp source rõ khi đọc/sửa, không phải vì parser luôn đã làm sai trong ví dụ ban đầu.

### Đáp án 9 — Đặt p ngoài ul

Parser không có trách nhiệm “sửa mọi sai ngữ nghĩa” theo ý định tác giả. Một p trực tiếp trong ul có thể còn nằm ở đó trong DOM. Sửa:

~~~html
<section aria-labelledby="topics-title">
  <h2 id="topics-title">Các chủ đề học</h2>
  <p>Chọn nội dung cần xem:</p>
  <ul>
    <li>HTML</li>
    <li>CSS</li>
  </ul>
</section>
~~~

### Đáp án 10 — Heading không lồng trong heading

~~~html
<section aria-labelledby="forms-title">
  <h2 id="forms-title">Biểu mẫu</h2>
  <section aria-labelledby="validation-title">
    <h3 id="validation-title">Validation</h3>
    <p>Các điều kiện kiểm tra đầu vào biểu mẫu.</p>
  </section>
</section>
~~~

Chọn cấp heading theo cấu trúc tài liệu. Nếu chỉ muốn chữ nhỏ hơn, sửa CSS thay vì dùng heading sai cấp.

### Đáp án 11 — Các phần tử cấu trúc ngầm

Parser HTML có thể tạo `html`, `head`, `body` theo quy tắc xây cây. Không thể kết luận mã nguồn **nhất thiết sai** chỉ vì các tag đó được lược, vì HTML cho phép bỏ một số tag trong điều kiện nhất định. Bản tường minh:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trang thử</title>
</head>
<body>
  <main>
    <h1>Tiêu đề</h1>
  </main>
</body>
</html>
~~~

### Đáp án 12 — Textarea là control text

`document.querySelector("#content em")` trả `null` vì đoạn `<em>...</em>` được hiểu như văn bản bên trong textarea, không tạo Element `em` theo cú pháp thường.

Đọc nội dung hiện tại:

~~~js
const field = document.getElementById("content");
console.log(field.value);
~~~

Sau khi người dùng nhập, `value` là nguồn phù hợp hơn `textContent` cho trạng thái hiện tại.

### Đáp án 13 — `template.content`

~~~js
const template = document.getElementById("row-template");
const sample = template?.content.querySelector(".row");
console.log(sample?.textContent);

const main = document.querySelector("main");
if (template && main) {
  const copy = template.content.cloneNode(true);
  main.append(copy);
}
~~~

Đây là **DOM mutation do script** chèn clone. Parser ban đầu đặt nội dung template trong DocumentFragment; việc clone sau đó không phải một lần parser “sửa nesting”.

### Đáp án 14 — Script ở head chạy quá sớm

Khi script đồng bộ ở head được chạy, parser chưa đến h1 trong body; `getElementById("topic")` có thể trả `null`.

Hai cách:

1. Tệp classic external script có `defer`, không async, để chạy sau parse.
2. Kiểm tra `document.readyState` và đăng ký `DOMContentLoaded` khi còn loading; nếu DOM đã parse thì khởi tạo ngay.

Ví dụ:

~~~html
<script src="./feature.js" defer></script>
~~~

Hoặc:

~~~js
function setup() {
  const topic = document.getElementById("topic");
  if (topic) console.log(topic.textContent);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", setup, { once: true });
} else {
  setup();
}
~~~

### Đáp án 15 — CSS order không sửa DOM order

Đổi vị trí bằng flex/grid `order` không đổi thứ tự node trong DOM. Thứ tự duyệt bằng công nghệ hỗ trợ/bàn phím **không được giả định** tự theo bố cục nhìn thấy. Sắp nội dung theo thứ tự logic trong **HTML source** trước, sau đó dùng CSS không tạo mâu thuẫn giữa dòng đọc và vị trí nhìn thấy.

### Đáp án 16 — Đoạn audit chỉ đọc

~~~js
const ids = [
  "main-content",
  "course-nav",
  "prices",
  "search-form",
  "register-form"
];

console.table(ids.map((id) => ({
  id,
  exists: document.getElementById(id) !== null
})));

const table = document.getElementById("prices");
console.log(
  "Tbody trong bảng:",
  table?.querySelectorAll(":scope > tbody").length ?? 0
);

for (const button of document.querySelectorAll('button[type="submit"]')) {
  console.log({
    label: button.textContent.trim(),
    formId: button.form?.id ?? null,
    formElement: button.form
  });
}
~~~

Kết quả là quan sát DOM **tại thời điểm chạy**. Nếu source vẫn có form lồng sai, các phép kiểm tra không thay thế việc sửa HTML.

### Đáp án 17 — Chưa đủ căn cứ đổ cho parser

Một p có text khác trong Elements không chứng minh parser tự biến “Chưa xử lý” thành “Đã xử lý”. Khả năng phổ biến là **JavaScript cập nhật textContent/innerHTML/replaceChildren** hoặc một hệ thống hydration/render của ứng dụng thay đổi DOM.

Kiểm tra:

1. View Source/Network Response thật.
2. Elements sau khi tắt JS trong bản thử nghiệm.
3. Script có query ID `status` hay cập nhật vùng chứa không.
4. MutationObserver hoặc DOM breakpoint nếu DevTools hỗ trợ.
5. Sự thay đổi diễn ra trước hay sau sự kiện/tương tác nào.

### Đáp án 18 — Sửa HTML tổng hợp

Một phương án:

~~~html
<main>
  <section aria-labelledby="course-title">
    <h1 id="course-title">Chọn chủ đề học</h1>
    <p>Chọn một chủ đề trong đường dẫn dưới đây.</p>
    <p><a href="/html">Mở chủ đề HTML</a></p>
  </section>

  <section aria-labelledby="list-title">
    <h2 id="list-title">Danh sách</h2>
    <ul>
      <li>Trang chủ</li>
    </ul>
  </section>

  <section aria-labelledby="table-title">
    <h2 id="table-title">Các gói học</h2>
    <table>
      <caption>Thông tin gói học minh họa</caption>
      <tbody>
        <tr>
          <th scope="row">Gói</th>
          <td>Cơ bản</td>
        </tr>
      </tbody>
    </table>
  </section>
</main>
~~~

Liên kết `<a href="/html">` là một phần tử native nên có thể điều hướng **không cần JavaScript**, với điều kiện route `/html` được phục vụ thật trong môi trường triển khai. Bản sửa tránh lồng p/div sai, đặt p ngoài ul và thêm cấu trúc bảng rõ ràng.

## 25. Checklist kiểm tra trước khi nộp dự án

### Nguồn HTML và cấu trúc

- [ ] Có `<!doctype html>`, `html lang="vi"`, charset và title rõ ràng.
- [ ] Các vùng header/nav/main/footer có ngữ nghĩa, không tạo main trùng ngoài ý định.
- [ ] Heading có thứ tự hợp lý; không lồng heading vào heading.
- [ ] Các p chỉ chứa nội dung phù hợp; không lồng div/section/table/form trong p.
- [ ] Không có anchor lồng anchor.
- [ ] Không có button lồng button, button bọc anchor hoặc điều khiển tương tác lồng sai.
- [ ] Form không lồng form.
- [ ] Danh sách ul/ol có các li phù hợp; đoạn giới thiệu nằm ngoài ul.
- [ ] Nếu dùng danh sách lồng, danh sách con nằm bên trong li cha.
- [ ] Bảng có caption khi cần, thead/tbody/th/td theo cấu trúc rõ.
- [ ] Không đặt p/div ngoài mô hình nội dung trực tiếp trong table rồi dựa vào foster parenting.
- [ ] ID được dùng cho liên kết/label là duy nhất và có đích thật.
- [ ] Đã phân biệt tag tùy chọn được lược hợp lệ với markup vi phạm content model.

### Parser và DOM

- [ ] Đã xem HTML thực được gửi qua View Source hoặc Network Response.
- [ ] Đã xem DOM bằng Elements, không chỉ nhìn giao diện.
- [ ] Đã đối chiếu những phần tử parser có thể chèn ngầm: tbody/html/head/body.
- [ ] Đã kiểm tra p bị đóng sớm do section/div hoặc phần tử không thuộc phrasing content.
- [ ] Đã kiểm tra nested a và nested button bị parser xử lý khác ý định.
- [ ] Đã kiểm tra foster parenting với nội dung đặt sai trong table.
- [ ] Đã kiểm tra form owner qua `control.form`.
- [ ] Đã kiểm tra Text node/whitespace khi dùng `firstChild` hoặc `childNodes`.
- [ ] Đã phân biệt nội dung trong textarea, script và template với HTML elements bình thường.
- [ ] Đã phân biệt DOM sau parser với DOM bị JavaScript sửa khi chạy.
- [ ] Không dùng DOM API hoặc setTimeout để che lỗi HTML nguồn mà lẽ ra cần sửa.
- [ ] Không coi Elements serialize là bằng chứng source gốc có cấu trúc đó.

### Ngữ nghĩa, trợ năng và hành vi

- [ ] Link dùng `<a href>`, button dùng cho hành động, form dùng cho gửi dữ liệu phù hợp.
- [ ] Link có tên mô tả đích, đường dẫn được kiểm tra.
- [ ] Nút có `type` thích hợp (đặc biệt bên trong form).
- [ ] Điều khiển có label gắn đúng for/id.
- [ ] Bảng có tiêu đề và quan hệ header giúp đọc dữ liệu.
- [ ] Skip link/landmark hoạt động theo cấu trúc của dự án.
- [ ] Đã thử Tab, Shift+Tab, Enter/Space, focus rõ và thứ tự điều hướng.
- [ ] Không dùng CSS order để đảo dòng đọc một cách gây hiểu nhầm.
- [ ] Đã quan sát Accessibility Tree hoặc thử với công nghệ hỗ trợ khi phù hợp.
- [ ] Đã thử tắt CSS và xác nhận nội dung vẫn có thứ tự logic.
- [ ] Đã thử tắt JavaScript; nội dung cốt lõi, liên kết và các form native vẫn tồn tại.
- [ ] Không tạo toàn bộ nội dung quan trọng chỉ từ script phụ có thể tải lỗi.

### Kiểm thử và báo cáo

- [ ] Đã chạy validator hoặc conformance checker đáng tin cho HTML nguồn/response.
- [ ] Mỗi lỗi ban đầu có mô tả nguồn, DOM thực, nguyên nhân và cách sửa.
- [ ] Đã chạy lại trên bản sửa và đối chiếu đúng các điều kiện cần.
- [ ] Không dùng việc “Console không có lỗi” làm tiêu chí duy nhất.
- [ ] Đã kiểm tra viewport nhỏ, zoom, CSS tắt và mạng chậm.
- [ ] Nếu dùng route/endpoint minh họa, đã phân biệt rõ phần chưa có server.
- [ ] Không báo dữ liệu đã lưu khi mới chỉ bấm nút HTML.
- [ ] Đã ghi kết quả kiểm thử thật, không tự tạo số liệu hoặc đánh dấu PASS khi chưa chạy.
- [ ] Đã xác nhận thay đổi nằm trong file/template nguồn được phát hành, không chỉ trong DevTools.
- [ ] Không mở rộng phạm vi sửa sang file khác không thuộc bài thực hành này.

## 26. Ghi nhớ trọng tâm

**HTML source diễn đạt ý định của tác giả, còn DOM là cây node trình duyệt thực sự xây dựng và ứng dụng sử dụng.** Khi HTML sai mô hình nội dung, parser có thể tự đóng p, xử lý nested anchor/button, bỏ qua form lồng hoặc chuyển node ra khỏi table. Mặt khác, parser cũng có thể **chèn cấu trúc ngầm hợp lệ** như tbody hay html/head/body. Không được gọi mọi khác biệt là lỗi, và cũng không được gọi một DOM trông bình thường là bằng chứng HTML nguồn đúng.

Cách sửa bền vững là **đọc source, dự đoán parser, quan sát Elements, dùng DOM API kiểm tra quan hệ, sửa đúng markup và thử lại**. Với trang thực tế, phải kiểm tra cả thứ tự đọc, bàn phím, label, bảng, form owner, URL và khi CSS/JavaScript không tải.

Mục tiêu của dự án WEB_HTML không phải buộc trình duyệt “hiển thị đẹp bằng mọi giá”, mà là tạo tài liệu **có cấu trúc đúng, ngữ nghĩa rõ ràng và dễ tiếp cận**, để nội dung chính vẫn dùng được khi tài nguyên tải chậm hoặc gặp lỗi.
