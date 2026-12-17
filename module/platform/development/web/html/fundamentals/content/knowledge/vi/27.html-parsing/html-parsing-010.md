# Vì sao HTML do parser tự sửa có thể gây sai khác khi hydration

Trong chương **Phân tích tài liệu** của **WEB_HTML**, có một tình huống dễ gây nhầm lẫn: mã HTML trả về từ server trông như đúng cấu trúc mà lập trình viên vừa viết, nhưng bảng **Elements** lại hiển thị những phần tử khác hoặc một thứ tự nút khác. Khi ứng dụng phía client bắt đầu **hydration**, Console có thể báo cấu trúc HTML không khớp, dù server và client dường như dùng cùng một component.

Nguyên nhân có thể nằm giữa hai giai đoạn ấy: **HTML parser của trình duyệt không chỉ sao chép chuỗi thẻ thành các nút theo đúng cách người viết tưởng tượng**. Nó thực hiện các thuật toán phân tích và dựng cây DOM theo chuẩn HTML. Với một số cấu trúc thiếu hoặc lồng sai thẻ, parser **tự đóng phần tử, thêm phần tử trung gian, bỏ qua token hoặc chuyển nút sang vị trí khác**. Cây DOM nhận được vì vậy có thể khác với cấu trúc mà framework phía client định khôi phục (*hydrate*).

Bài học này giải thích cơ chế, chỉ ra các ví dụ có thể tái hiện bằng JavaScript thuần, hướng dẫn phân biệt **source HTML**, **DOM đã parse** và **cây mà client mong đợi**, rồi xây dựng quy trình sửa lỗi ngay tại markup. Mục tiêu không chỉ là làm mất một dòng cảnh báo: tài liệu còn phải **đúng ngữ nghĩa, dễ tiếp cận và hoạt động hữu ích khi JavaScript tải chậm hoặc gặp lỗi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chuỗi HTML do server trả về**, **DOM được browser tạo khi parse** và **cây/virtual DOM mà client muốn hydrate**.
2. Giải thích tại sao HTML parser có quy tắc **error recovery**, vì sao “trình duyệt vẫn hiển thị được” không đồng nghĩa markup đúng.
3. Nhận diện các trường hợp tiêu biểu: `<p>` bị đóng trước `<div>`, `<tbody>` được thêm, nội dung sai chỗ trong `<table>` bị chuyển vị trí, và các phần tử tương tác bị lồng sai.
4. Phân biệt **sửa cấu trúc do parser** với **sai khác do dữ liệu render** như thời gian, số ngẫu nhiên hoặc locale.
5. Kiểm tra HTML nguồn qua **Network → Document → Response**, rồi so sánh với **Elements**, API DOM và kết quả khi tắt JavaScript.
6. Tạo ví dụ nhỏ bằng `DOMParser` để quan sát cách HTML string thành DOM khác như thế nào.
7. Viết lại markup bằng `<div>`, `<p>`, `<table>`/`<tbody>` và các phần tử HTML khác theo đúng quan hệ cha–con.
8. Lập một checklist tiền kiểm cho nội dung SSR, hydration, biểu mẫu, bảng và nội dung đa phương tiện.
9. Hiểu giới hạn của phương án “tắt cảnh báo” và xác định khi nào cần kiểm tra khả năng tiếp cận, focus, dữ liệu form sau khi framework phục hồi DOM.

## 2. Ba cấu trúc phải phân biệt

Một trang kết hợp server-side rendering (**SSR**) và client-side hydration thường đi qua các giai đoạn:

```text
(1) Component + dữ liệu trên server
                 |
                 v
     Chuỗi HTML trong HTTP response
                 |
                 v
(2) HTML tokenizer + tree builder của trình duyệt
                 |
                 v
      Cây DOM sau khi phân tích HTML
      (có thể có đóng/mở/thay vị trí nút)
                 |
                 v
(3) Mã JavaScript phía client chạy
    và tính cây thành phần dự kiến ban đầu
                 |
                 v
(4) Hydration:
    đối chiếu / gắn hành vi vào DOM đã có
                 |
      +----------+-----------+
      |                      |
      v                      v
   Cấu trúc khớp         Cấu trúc lệch
   → tiếp tục             → cảnh báo/phục hồi
                           tùy framework
```

Phân biệt rõ:

| Khái niệm | Nó là gì? | Có thể quan sát ở đâu? |
|---|---|---|
| **HTML source / response** | Văn bản HTML server gửi, gồm các ký tự `<`, `>`, tên thẻ, thuộc tính, text. | Network → Document → Response; View Page Source có thể hữu ích. |
| **DOM sau parse** | Các đối tượng `Element`, `Text`… mà browser dựng theo quy tắc HTML. | Elements, `document.querySelector()`, `children`. |
| **Cây client dự kiến** | Các nút/virtual nodes mà ứng dụng dự kiến có khi render lần đầu ở client. | Component tree, đầu ra renderer/framework, mã template/JSX. |
| **DOM sau hydration** | DOM sau khi framework đã đối chiếu, gắn event và có thể phục hồi sai khác. | Elements và DOM sau khi mã client chạy. |

Một lỗi phổ biến là so sánh **source HTML trước khi parser chạy** với **DOM sau khi framework đã sửa tiếp** rồi kết luận tất cả sai khác đều do parser. Để phân biệt chính xác, cần quan sát **DOM trước hydration** (ví dụ tắt JavaScript hoặc tạm dừng script client) và sau đó mới quan sát kết quả có framework.

### 2.1. Hydration không phải lúc nào cũng cần thiết

- Với trang HTML tĩnh hoặc form native, trình duyệt vẫn tạo DOM, người dùng vẫn có thể theo link, điền form và sử dụng nhiều phần tử tương tác **không cần hydration**.
- Với ứng dụng client-rendered hoàn toàn, JavaScript có thể tạo các nút qua DOM API mà không có HTML SSR cho cùng phần giao diện.
- Với ứng dụng **SSR + hydration**, phần HTML đã được server render **và đã bị parser biến thành DOM** trước khi client cố gắng dùng lại nó.

Vì thế, khái niệm “hydration mismatch” chỉ thực sự có ý nghĩa ở luồng **server có markup ban đầu, client muốn đồng bộ với markup đó**. Parser vẫn tồn tại ở mọi tài liệu HTML, nhưng không phải mỗi lần trình duyệt tự đóng một thẻ đều dẫn đến lỗi hydration.

## 3. Parser HTML làm gì khi gặp cấu trúc không như mong đợi?

HTML được chuẩn hóa bằng **thuật toán tokenizer** (đọc chuỗi đầu vào thành token) và **tree builder** (quyết định tạo/chèn/đóng nút trong cây). Tree builder có các **insertion modes** (chế độ chèn) khác nhau, ví dụ “in body”, “in table”, “in row”; nó theo dõi **stack of open elements** (ngăn xếp phần tử đang mở).

Điểm quan trọng:

- HTML parser **không phải XML parser**. Nó không đơn giản bắt buộc mọi thẻ mở phải có thẻ đóng cùng tên theo cách người viết tưởng tượng.
- Có những thẻ đóng **có thể lược bỏ hợp lệ** trong một số ngữ cảnh, như nhiều trường hợp `</li>` hoặc `</p>`. Đó không nhất thiết là lỗi.
- Với một số lồng ghép không phù hợp, parser có **quy tắc khôi phục xác định** chứ không chỉ “đoán mò”.
- Kết quả DOM có thể **khác với thứ tự thẻ trong chuỗi nguồn**, nhưng parser **không sửa lại tệp HTML trên server**.
- Không phải **mọi** markup có content model không hợp lệ đều được parser “sửa” thành một cây khác. Cần quan sát **tình huống cụ thể**.

Một ví dụ ngắn:

```html
<p>Giới thiệu <div>Khối nội dung</div> kết thúc.</p>
```

Người viết có thể tưởng rằng `div` là con của `p`. Nhưng `p` chỉ được chứa **phrasing content**; khi parser gặp một thẻ mở nhất định như `<div>`, nó có thể **kết thúc p đang mở** trước khi tạo div. Phần text sau div vì vậy cũng không còn nằm trong p như tác giả tưởng.

### 3.1. “Tự sửa” không có nghĩa làm HTML trở nên hợp lệ hoàn toàn

Cụm “browser tự sửa HTML” chỉ là cách nói ngắn. Về kỹ thuật, browser tuân theo quy tắc parse và xử lý lỗi để có một cây DOM có thể sử dụng. Nó **không bảo đảm**:

- Ngữ nghĩa của trang vẫn đúng như tác giả mong muốn.
- Nhãn biểu mẫu hoặc nhóm bảng vẫn được liên kết đúng.
- Thứ tự đọc/focus vẫn phù hợp.
- Cây DOM khớp với client virtual DOM.
- Mọi lỗi trong source đều đã được phát hiện và loại bỏ.

Vì vậy, **trang vẫn render** không phải là dấu hiệu đủ để đánh dấu SSR/hydration là đúng.

## 4. Trường hợp 1 — `<p>` tự kết thúc khi gặp `<div>`

Đây là ví dụ rất dễ gặp trong template, JSX hoặc component có nội dung động.

### 4.1. HTML nguồn không phù hợp

```html
<div id="app">
  <p class="description">
    Thông báo:
    <div class="message">Đăng ký đã được tiếp nhận.</div>
  </p>
</div>
```

Người viết dự kiến:

```text
div#app
└── p.description
    ├── #text "Thông báo:"
    └── div.message
        └── #text "Đăng ký đã được tiếp nhận."
```

Nhưng trong **HTML parser của tài liệu**, `<div>` không được đặt bên trong `<p>`. Khi gặp thẻ mở `<div>`, parser kết thúc phần tử `p` đang mở. Thẻ `</p>` còn lại sau khi div đóng có thể dẫn tới một **phần tử p rỗng bổ sung** theo quy tắc parse.

Với ví dụ đơn giản:

```html
<p><div>Xin chào</div></p>
```

cây con sau parse tương đương:

```html
<p></p>
<div>Xin chào</div>
<p></p>
```

Đây là ví dụ được mô tả trong tài liệu SSR chính thức của Vue.

### 4.2. Vì sao hydration có thể lệch?

Giả sử renderer phía client dự kiến cấu trúc:

```text
p
└── div.message
```

Nhưng browser **đã tạo hai p tách rời** và một div đứng bên ngoài p. Khi hydration cố gắng tìm nút con phù hợp dưới p ban đầu, vị trí/nút có thể không khớp. Framework có thể ghi cảnh báo, bỏ một số nút, render lại nhánh con hoặc thực hiện chiến lược phục hồi riêng.

Một chi tiết cần phân biệt: nếu code client dùng **DOM API** như `document.createElement("p")` và `appendChild()`, DOM API có thể tạo cấu trúc `p > div` mà **không chạy thuật toán parse chuỗi HTML** cho cặp phần tử ấy. Vì vậy “render client từ component” và “parse HTML SSR” **không nhất thiết dựng ra cùng cây** nếu component mô tả lồng ghép sai.

### 4.3. Cách sửa đúng

Nếu cần một khối chứa nhiều block:

```html
<div class="description">
  <p>Thông báo:</p>
  <div class="message">Đăng ký đã được tiếp nhận.</div>
</div>
```

Nếu nội dung thực sự chỉ là một đoạn văn, dùng các phần tử phù hợp với **phrasing content**:

```html
<p class="description">
  Thông báo:
  <strong>Đăng ký đã được tiếp nhận.</strong>
</p>
```

**Quy tắc thiết kế:** chọn `p` cho **đoạn văn**, không dùng nó làm wrapper tiện lợi cho mọi component. Nếu vùng bên trong có heading, section, div, table hoặc nhiều block độc lập, hãy dùng một phần tử chứa phù hợp như `div`, `section` hoặc cấu trúc ngữ nghĩa tương ứng.

## 5. Trường hợp 2 — Parser tự thêm `<tbody>` trong bảng

Một ví dụ dễ bị bỏ qua vì giao diện gần như không đổi:

```html
<table>
  <tr>
    <td>HTML</td>
  </tr>
</table>
```

Khi parse văn bản HTML, trình duyệt có thể **tạo phần tử `tbody` trung gian** để đặt `tr` vào đúng ngữ cảnh bảng. DOM khi đó có cấu trúc tương đương:

```html
<table>
  <tbody>
    <tr>
      <td>HTML</td>
    </tr>
  </tbody>
</table>
```

**Không nên kết luận rằng thiếu thẻ `<tbody>` luôn là HTML không hợp lệ.** Chuẩn HTML cho phép lược bỏ một số thẻ ở những điều kiện nhất định. Nhưng khi cần so khớp **cấu trúc nút chính xác** giữa server và client, phần tử ngầm định này là một khác biệt đáng chú ý.

### 5.1. Vì sao có thể gây mismatch?

Một client renderer nào đó có thể dự kiến `tr` là con trực tiếp của `table` vì nó tạo DOM bằng API hoặc dựa trên cấu trúc component:

```text
Cây dự kiến:       DOM sau khi parse:
table              table
└── tr             └── tbody
    └── td             └── tr
                          └── td
```

Một số framework/phiên bản có thể chuẩn hóa trường hợp này; một số có thể cảnh báo hoặc cần phục hồi. **Không có một kết luận chung cho mọi framework và mọi chế độ render.**

### 5.2. Cách viết rõ ràng và bền vững

```html
<table>
  <caption>Danh sách bài học</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML ngữ nghĩa</th>
      <td>45 phút</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>60 phút</td>
    </tr>
  </tbody>
</table>
```

Lợi ích không chỉ ở hydration:

- `caption` mô tả mục đích của bảng.
- `thead` và `tbody` làm rõ nhóm hàng.
- `th scope="col"` và `th scope="row"` giúp xác định tiêu đề.
- Cấu trúc SSR và cây client dự kiến có thể được mô tả **tường minh**.
- Khi CSS/JavaScript tải chậm, bảng vẫn giữ ngữ nghĩa và dữ liệu.

### 5.3. Phân biệt parse chuỗi và tạo nút trực tiếp

Ví dụ này giúp thấy khác biệt trong cách xây dựng:

```js
// Cách A: phân tích chuỗi HTML
const container = document.createElement("div");
container.innerHTML = "<table><tr><td>A</td></tr></table>";
console.log(
  container.querySelector("table").firstElementChild.tagName
); // Thường là "TBODY" do HTML parser

// Cách B: tạo DOM bằng API, không parse cùng chuỗi HTML
const table = document.createElement("table");
const row = document.createElement("tr");
const cell = document.createElement("td");
cell.textContent = "A";
row.append(cell);
table.append(row);

console.log(table.firstElementChild.tagName); // "TR"
```

Đoạn mã dùng một giá trị tĩnh, tin cậy. Với dữ liệu không tin cậy, không dùng `innerHTML` để chèn HTML tùy ý.

Bài học rút ra: **HTML parser và API dựng DOM là hai con đường khác nhau**. Đó chính là một nguồn gốc gây khác biệt giữa đầu ra SSR và cây mà client dự kiến.

## 6. Trường hợp 3 — Nội dung đặt sai trong `<table>` bị chuyển vị trí

Đối với bảng, HTML parser có quy tắc đặc biệt thường được gọi là **foster parenting**: một số nội dung nằm sai chỗ trong cấu trúc bảng sẽ được chèn **ra ngoài vị trí tác giả viết**.

### 6.1. Ví dụ source không phù hợp

```html
<div id="report">
  <table>
    <div class="note">Lưu ý về dữ liệu bảng</div>
    <tr><td>HTML</td></tr>
  </table>
</div>
```

Một `div` như vậy **không phải con phù hợp trực tiếp của `table`**. Trong một tài liệu HTML thông thường, parser có thể **chuyển `div.note` ra trước bảng**. DOM thu được với tình huống cơ bản tương đương:

```html
<div id="report">
  <div class="note">Lưu ý về dữ liệu bảng</div>
  <table>
    <tbody>
      <tr><td>HTML</td></tr>
    </tbody>
  </table>
</div>
```

Như vậy có **hai điểm đổi cấu trúc**: `div.note` chuyển vị trí và `tbody` được tạo.

### 6.2. Vì sao nguy hiểm hơn lỗi “thiếu tbody”?

Nếu client mong đợi `div.note` nằm trong table, còn DOM parser đưa nó ra ngoài:

- Vị trí của vùng ghi chú trong cây có thể khác.
- CSS dựa trên quan hệ con có thể không còn khớp.
- Framework có thể không tìm thấy nút ở vị trí dự kiến khi hydrate.
- Với DOM bị thay thế để phục hồi, người dùng có thể gặp thay đổi bố cục hoặc mất focus nếu đã bắt đầu thao tác.
- Các quan hệ bảng, tiêu đề và vùng tương tác có thể trở nên khó đọc bằng công nghệ hỗ trợ.

Không chỉ “cố giấu lỗi” bằng `display: block` trên phần tử lạc chỗ. **Cần sửa cấu trúc HTML nguồn.**

### 6.3. Cách sửa theo ý nghĩa nội dung

Nếu ghi chú mô tả **toàn bộ bảng**, có thể dùng `caption`:

```html
<table>
  <caption>Thống kê thời lượng học các chủ đề HTML</caption>
  <tbody>
    <tr><td>HTML</td><td>45 phút</td></tr>
  </tbody>
</table>
```

Nếu ghi chú là đoạn văn **đứng trước bảng**:

```html
<section aria-labelledby="report-heading">
  <h2 id="report-heading">Báo cáo bài học</h2>
  <p>Lưu ý: số phút chỉ là dữ liệu minh họa.</p>

  <table>
    <caption>Thời lượng tham khảo</caption>
    <tbody>
      <tr><td>HTML</td><td>45 phút</td></tr>
    </tbody>
  </table>
</section>
```

Nếu cần nội dung **trong một ô** của bảng, đặt nó bên trong `td` hoặc `th` phù hợp, không đặt `div` tùy ý làm con trực tiếp của `table`.

## 7. Trường hợp 4 — Lồng liên kết, biểu mẫu và cấu trúc tương tác sai

Các phần tử tương tác không phải khối chứa tùy ý. Một số mẫu lồng ghép có thể làm parser tự đóng hoặc bỏ qua token; một số mẫu khác tạo DOM nhưng vi phạm mô hình nội dung hoặc gây tương tác bàn phím khó hiểu.

### 7.1. Hai liên kết lồng nhau

```html
<!-- Tránh: hai liên kết tương tác lồng nhau -->
<a href="/khoa-hoc">
  Khóa học
  <a href="/khoa-hoc/html">HTML cơ bản</a>
</a>
```

Trong luồng parse HTML thông thường, thẻ mở `a` thứ hai có thể làm parser xử lý đóng liên kết trước đó theo thuật toán xử lý formatting elements, thay vì tạo cây liên kết lồng nhau như tác giả tưởng. Cấu trúc DOM có thể khác cây component dự kiến.

Ngay cả ở môi trường có thể tạo liên kết lồng bằng DOM API, **liên kết trong liên kết không phải nội dung tương tác hợp lệ** và có thể gây vấn đề cho click, focus, vùng kích hoạt và công nghệ hỗ trợ.

Sửa theo ý nghĩa:

```html
<div class="course-links">
  <a href="/khoa-hoc">Danh sách khóa học</a>
  <a href="/khoa-hoc/html">Khóa học HTML cơ bản</a>
</div>
```

Nếu một thẻ card cần cả liên kết toàn card lẫn liên kết con, hãy **thiết kế lại vùng tương tác** thay vì bọc toàn bộ card bằng `a` rồi đặt một `a` khác bên trong.

### 7.2. Biểu mẫu lồng nhau

```html
<!-- Tránh: form lồng form -->
<form action="/dang-ky" method="post">
  <label for="name">Họ và tên</label>
  <input id="name" name="fullName">

  <form action="/kiem-tra" method="get">
    <button type="submit">Kiểm tra</button>
  </form>
</form>
```

HTML **không cho phép form descendant bên trong một form khác** theo mô hình nội dung thông thường. HTML parser có các quy tắc riêng cho `form` và con trỏ form trong khi phân tích; thẻ mở form thứ hai có thể bị bỏ qua, còn thẻ đóng có thể ảnh hưởng đến cấu trúc.

Hậu quả có thể là:

- DOM có ít phần tử form hơn tác giả tưởng.
- Nút submit thuộc form khác với suy nghĩ ban đầu.
- Hành vi GET/POST và xác thực ràng buộc không như mong muốn.
- Client hydration không tìm thấy đúng cấu trúc form dự kiến.

Sửa bằng **hai form độc lập** hoặc **một form có nhiều nút submit** với `formaction`, `formmethod` khi thiết kế nghiệp vụ yêu cầu:

```html
<form id="register" action="/dang-ky" method="post">
  <label for="full-name">Họ và tên</label>
  <input id="full-name" name="fullName" required>
  <button type="submit">Đăng ký</button>
</form>

<form action="/kiem-tra" method="get">
  <label for="code">Mã đăng ký</label>
  <input id="code" name="code" required>
  <button type="submit">Tra cứu mã</button>
</form>
```

### 7.3. Nút lồng nút và các cấu trúc không phù hợp khác

```html
<!-- Không hợp lệ theo mô hình nội dung tương tác -->
<button type="button">
  Xem chi tiết
  <button type="button">Lưu</button>
</button>
```

Không phải **mọi** trường hợp lồng sai đều được parser thay cấu trúc theo cùng cách. Tuy nhiên, ngoài rủi ro hydration, nút lồng nhau còn gây tranh chấp sự kiện, ngữ nghĩa và focus. Thiết kế lại:

```html
<div class="actions">
  <button type="button">Xem chi tiết</button>
  <button type="button">Lưu</button>
</div>
```

Đây là lý do **kiểm tra content model và hành vi bàn phím** quan trọng không kém việc hết cảnh báo trên Console.

## 8. Những cấu trúc khác đáng kiểm tra

Không chỉ có `p` và `table`; HTML parser còn có nhiều quy tắc tùy ngữ cảnh.

| Cấu trúc nguồn | Điều parser có thể làm | Có gây hydration mismatch? |
|---|---|---|
| `<p><div>...</div></p>` | Kết thúc p trước div, có thể tạo p rỗng sau đó. | **Có thể**, nếu client dự kiến div nằm trong p. |
| `<table><tr>...</tr></table>` | Tạo `tbody` khi parse. | **Có thể**, tùy cây client/framework. |
| Nội dung không phù hợp trực tiếp trong `table` | Chuyển nút ra vị trí khác bằng foster parenting. | **Có thể**. |
| `<a>...<a>...` | Áp dụng quy tắc xử lý thẻ định dạng/liên kết đang mở. | **Có thể**, đồng thời sai ngữ nghĩa. |
| `<form>...<form>...` | Áp dụng quy tắc form riêng; có thể bỏ token. | **Có thể**, ảnh hưởng submit. |
| `<ul><li>A<li>B</ul>` | Tự kết thúc li theo quy tắc HTML. | **Không mặc nhiên**; việc lược bỏ `</li>` có thể hợp lệ. |
| `<html>` thiếu `<head>`/`<body>` tường minh | Parser vẫn tạo cấu trúc tài liệu phù hợp. | **Không mặc nhiên**; HTML có quy tắc lược bỏ tag. |
| `<div/>` trong HTML | Dấu tự đóng không làm div thành void element; cần kiểm tra phạm vi thẻ. | **Có thể** dẫn đến DOM khác ý định. |
| `<template>...</template>` | Nội dung nằm trong template content fragment, không hiển thị trực tiếp. | Chỉ nếu client/server quản lý template khác nhau. |

### 8.1. Không nhầm `<div/>` với thẻ tự đóng kiểu XML

Trong cú pháp HTML thông thường:

```html
<!-- Tránh khi muốn đóng một div ngay tại đây -->
<div class="box"/>
<p>Nội dung sau div</p>
```

`div` **không phải void element**. Cú pháp tự đóng như `<div/>` không có nghĩa “mở và đóng div” như trong XML; parser có thể xem nó như thẻ mở `<div>` và nội dung phía sau bị đặt trong div tới khi đóng/khép theo ngữ cảnh.

Sửa:

```html
<div class="box"></div>
<p>Nội dung sau div</p>
```

Ngược lại, các phần tử void như `<img>`, `<br>` và `<input>` có quy tắc khác. Không sao chép cú pháp XML/JSX mà không hiểu **đầu ra HTML thực sự sẽ được gửi tới browser**.

### 8.2. “Sửa markup” phải dựa vào chuẩn, không dựa vào một screenshot

Parser có những thuật toán như **adoption agency algorithm** để xử lý một số thẻ định dạng bị lồng sai, và **foster parenting** với bảng. Những thuật toán này có thể tạo cây DOM khó đoán chỉ bằng nhìn chuỗi.

Khi nghi ngờ, hãy:

1. Tạo **ví dụ tối thiểu** tái hiện.
2. Dùng HTML parser của trình duyệt để xem DOM.
3. Đối chiếu chuẩn HTML cho ngữ cảnh đó.
4. Viết lại **markup có quan hệ cha–con rõ ràng**, không thử vá bằng CSS hoặc thay thứ tự DOM sau khi framework đã hydrate.

## 9. Vì sao lỗi parser trở thành lỗi hydration?

### 9.1. Hydration thường muốn dùng lại DOM đã có

SSR giúp server trả **HTML có thể hiển thị sớm**. Trình duyệt parse HTML, dựng DOM và có thể vẽ giao diện **trước khi bundle JavaScript tải xong**. Sau đó framework phía client chạy, tính cây component cho lần render đầu và **kết nối hành vi/tương tác với DOM hiện hữu** thay vì đơn giản dựng lại mọi thứ.

Nếu cây DOM có cấu trúc mà client **không dự kiến**:

- Số nút con khác nhau.
- Loại nút ở vị trí cần hydrate khác nhau.
- Một phần tử đã được parser đẩy ra ngoài phần tử cha.
- Một wrapper (như `tbody`) xuất hiện ở giữa hai cấp.
- Nội dung text hoặc thuộc tính không khớp với render client.

Framework có thể cần **phục hồi** thay vì gắn hành vi trực tiếp trên DOM ban đầu.

### 9.2. Một ví dụ đối chiếu đơn giản

```text
Server tạo HTML string:
  <p><div>Thông báo</div></p>

Browser parse DOM:
  p
  div
  p

Client dự kiến từ component:
  p
  └── div

Hydration:
  Mong đợi div nằm bên trong p,
  nhưng p trong DOM không có div con.
  → cấu trúc không khớp
```

Điều bất ngờ ở đây: **server và client có thể dùng cùng một template/component**, nhưng parser chen vào giữa hai giai đoạn. Không cần có “race condition” hay thay đổi dữ liệu mới xuất hiện sự khác biệt này.

### 9.3. Kết quả phục hồi không giống nhau ở mọi framework

Không thể khẳng định một hydration mismatch sẽ **luôn** làm trang trắng, **luôn** render lại toàn trang hoặc **luôn** không gây hậu quả.

Theo tài liệu chính thức:

- **React** yêu cầu cây lần render client khớp với đầu ra server để hydrate đúng. Một số mismatch có thể được phục hồi, nhưng chúng được xem là lỗi cần sửa; trong trường hợp xấu, event handler có thể gắn sai hoặc quá trình phục hồi ảnh hưởng tương tác.
- **Vue SSR** mô tả cấu trúc HTML lồng sai bị browser sửa là một nguyên nhân mismatch; khi phát hiện sai khác, Vue có thể cố phục hồi bằng cách bỏ/nối lại các nút phù hợp, kèm chi phí hiệu năng.
- Các framework, phiên bản, mode phát triển/sản xuất và cách render có thể xử lý chi tiết khác nhau.

Vì vậy, khi viết tài liệu kiến thức HTML, nên nói **“có thể gây hydration mismatch”** và yêu cầu kiểm tra trên stack thực, thay vì hứa rằng một mẫu chắc chắn gây cùng một cảnh báo trên mọi framework.

### 9.4. Các hậu quả người dùng có thể gặp

| Hậu quả | Vì sao đáng chú ý |
|---|---|
| Nhấp nút không hoạt động như mong đợi | Logic gắn vào phần tử khác hoặc nhánh UI bị thay. |
| Form mất giá trị đã nhập | Một nhánh DOM có thể bị tạo lại khi người dùng đã nhập dữ liệu. |
| Focus thay đổi bất ngờ | Điều khiển đang focus bị thay thế trong quá trình phục hồi. |
| Bố cục nhảy khi JS tải xong | DOM/cây component bị điều chỉnh sau khi HTML đã xuất hiện. |
| Thứ tự đọc hoặc ngữ nghĩa bảng sai | Markup lồng sai có thể làm DOM không còn cấu trúc dự kiến. |
| Tương tác khi JS chậm bị rối | Người dùng nhìn thấy HTML SSR nhưng hành vi client chưa sẵn sàng. |
| Cảnh báo Console và chi phí render | Tốn công debug, framework có thể phải sửa hoặc tạo lại nút. |

Các hậu quả trên là **rủi ro cần kiểm thử**, không phải hiện tượng chắc chắn xảy ra với mọi lỗi.

## 10. So sánh HTML nguồn với DOM thực tế

Một lỗi hydrate nên được phân tích theo trình tự **source → DOM sau parse → client**.

### 10.1. Xem HTML mà server trả về

Trong Developer Tools:

1. Mở tab **Network**.
2. Tải lại trang.
3. Chọn request loại **Document** (HTML chính).
4. Mở **Response** để xem markup của phản hồi.
5. Tìm vùng component đang báo lỗi.

Với trang SSR thực tế, **View Page Source** cũng có thể hữu ích, nhưng Network → Response thường rõ hơn cho việc xem đúng phản hồi đang điều tra. Cần chú ý cache, chuyển hướng, streaming, môi trường dev và việc View Source có thể thực hiện tải riêng trong một số trình duyệt.

Mục tiêu là có **bằng chứng của chuỗi HTML trước khi browser dựng DOM**, không phải đoán từ giao diện.

### 10.2. Xem DOM sau parser

Mở **Elements** và tìm vùng tương ứng. Nếu HTML nguồn:

```html
<p><div>Thông báo</div></p>
```

nhưng Elements hiển thị:

```html
<p></p>
<div>Thông báo</div>
<p></p>
```

hãy nghi ngờ parser đã khôi phục cấu trúc.

**Nhưng lưu ý:** Elements hiển thị **DOM hiện tại**. Nếu JavaScript/framework đã chạy, DOM có thể đã được thay đổi **lần nữa** sau khi parser hoàn tất. Để xác định sửa đổi nào đến từ parser, hãy thực hiện thêm bước sau.

### 10.3. Tắt JavaScript để quan sát cây sau parse

1. Tắt JavaScript trong DevTools hoặc dùng một trang thử HTML tĩnh.
2. Tải lại trang để browser parse source mà **không chạy logic hydration của ứng dụng**.
3. Xem Elements; so sánh với Network → Response.
4. Ghi lại các khác biệt cấu trúc đã xuất hiện **trước hydration**.
5. Bật lại JavaScript, tải lại và xem thông báo hydration trong Console.

**Giới hạn:** nếu toàn bộ HTML được **client-rendered** khi có JS (không có SSR) thì tắt JS sẽ khiến nội dung ứng dụng không xuất hiện, và phép thử không cho biết cây do parser sửa ở vùng chưa tồn tại. Cần có HTML SSR/static tối thiểu hoặc fixture riêng.

### 10.4. Truy vấn bằng DOM API

```js
const root = document.querySelector("#app");
console.log(root?.innerHTML);

const firstTable = root?.querySelector("table");
console.log("Con đầu của table:", firstTable?.firstElementChild?.tagName);

const message = root?.querySelector(".message");
console.log("Cha của message:", message?.parentElement?.tagName);
```

Khi có `table` parse từ `<table><tr>...`, con đầu có thể là `TBODY`. Với cấu trúc `<p><div class="message">...`, cha của `div.message` có thể là wrapper bên ngoài p.

`innerHTML` ở đây là **chuỗi tuần tự hóa DOM hiện tại**, không phải bản sao byte-for-byte của HTML HTTP response. Khi trình duyệt serialize DOM, thẻ/thuộc tính/escape và cấu trúc có thể được thể hiện khác source.

## 11. Thực nghiệm bằng `DOMParser` và DOM API

Không cần cài React/Vue để chứng minh bước **browser parse chuỗi HTML** có thể đổi cấu trúc. Dùng `DOMParser` trên một fixture tĩnh, sau đó kiểm tra cây trả về.

### 11.1. So sánh đoạn `p` và `table`

```js
const fixtures = [
  {
    name: "div nằm trong p",
    source: '<main id="case"><p><div>Xin chào</div></p></main>'
  },
  {
    name: "tr trực tiếp trong table",
    source: '<main id="case"><table><tr><td>A</td></tr></table></main>'
  },
  {
    name: "div đặt sai trong table",
    source: '<main id="case"><table><div>Ghi chú</div><tr><td>A</td></tr></table></main>'
  }
];

for (const fixture of fixtures) {
  const doc = new DOMParser().parseFromString(
    fixture.source,
    "text/html"
  );
  const root = doc.querySelector("#case");

  console.log("Ví dụ:", fixture.name);
  console.log("Source:", fixture.source);
  console.log("DOM được parse:", root.innerHTML);
}
```

**Kỳ vọng chính:**

- Trường hợp `p`: p bị đóng trước div; có thể thấy p rỗng bổ sung sau div.
- Trường hợp `table`: có `tbody` xuất hiện.
- Trường hợp `div` trong table: ghi chú bị chuyển ra trước table, và có `tbody` cho hàng.

Đầu ra `innerHTML` có thể khác chút ít về cách tuần tự hóa, khoảng trắng hoặc dấu ngoặc kép, nhưng **quan hệ cha–con** mới là điều cần kiểm tra.

### 11.2. Kiểm tra bằng `parentElement` và `children`

```js
const doc = new DOMParser().parseFromString(
  '<main id="case"><table><tr><td>A</td></tr></table></main>',
  "text/html"
);

const table = doc.querySelector("table");
const tr = doc.querySelector("tr");

console.log("table.firstElementChild:", table.firstElementChild.tagName);
// "TBODY"

console.log("tr.parentElement:", tr.parentElement.tagName);
// "TBODY"
```

Đây là bằng chứng chính xác hơn việc chỉ nhìn bảng có một hàng với chữ “A”. Bảng có thể trông giống nhau **trước và sau khi thêm tbody**, nhưng cây DOM có một cấp khác.

### 11.3. Đối chiếu với DOM API

```js
const p = document.createElement("p");
const div = document.createElement("div");
div.textContent = "Xin chào";

p.append(div);

console.log(div.parentElement === p); // true
console.log(p.outerHTML); // <p><div>Xin chào</div></p>
```

Đoạn này tạo `p > div` bằng API DOM. DOM API **không chạy lại thuật toán parser** cho các nút được append. Tuy vậy, đây vẫn là **mô hình nội dung HTML không hợp lệ** cho `p`. Hãy thử lấy `p.outerHTML` rồi **parse lại thành chuỗi HTML**:

```js
const reparsed = new DOMParser().parseFromString(
  p.outerHTML,
  "text/html"
);

console.log(reparsed.body.innerHTML);
// Có thể thấy p và div đã tách nhau.
```

Đó là một cách quan sát nguồn gốc mismatch: **cùng một ý định tạo cây trong JavaScript không bảo đảm tái tạo được từ chuỗi HTML parse lại**.

### 11.4. Không dùng fixture không tin cậy như dữ liệu thật

`DOMParser.parseFromString(html, "text/html")` phục vụ mục tiêu học cách parse và có các đặc tính inert ở tài liệu trả về, nhưng **không phải bộ lọc bảo mật HTML**. Khi làm công cụ thực tế, không được lấy HTML không tin cậy rồi đưa trực tiếp sang DOM sống. Dùng fixture tĩnh và những kỹ thuật bảo vệ phù hợp khi xử lý nội dung người dùng.

## 12. Ví dụ HTML hoàn chỉnh: “phòng thí nghiệm parser”

Lưu ví dụ sau thành một tệp `.html` và mở trong trình duyệt hiện đại. Nó trình bày ba chuỗi HTML **cố ý có cấu trúc không phù hợp**, phân tích bằng `DOMParser` rồi hiển thị **source** và **DOM đã được dựng** như văn bản. Nó **không cần framework và không thực hiện hydration**; mục tiêu là cô lập bước browser parse.

Văn bản của bài học vẫn hiển thị khi JavaScript tắt; phần bảng so sánh động là tính năng bổ sung, không phải cách duy nhất để đọc kết luận.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thí nghiệm HTML parser và DOM</title>
  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      margin: 0;
      color: #182338;
      background: #fff;
    }

    main {
      max-width: 54rem;
      margin-inline: auto;
      padding: 1rem;
    }

    .case {
      border: 1px solid #8793a5;
      border-radius: 0.5rem;
      padding: 1rem;
      margin-block: 1rem;
    }

    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      border: 1px solid #c4ccd5;
      padding: 0.75rem;
      background: #f7f9fc;
    }

    code, pre {
      font-family: ui-monospace, monospace;
    }

    :focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <main>
    <h1>Quan sát parser biến HTML thành DOM</h1>

    <p>
      Ví dụ tách bước parse khỏi hydration: dữ liệu thử
      là những chuỗi tĩnh, không chứa HTML do người dùng nhập.
    </p>

    <p>
      Khi JavaScript không chạy, bạn vẫn có thể đọc
      ba quy tắc sau: p không chứa div, parser thường
      tạo tbody cho tr trong table, và nội dung
      đặt sai trong table có thể bị chuyển vị trí.
    </p>

    <section aria-labelledby="results-heading">
      <h2 id="results-heading">So sánh các trường hợp</h2>
      <div id="results">
        <p>
          Nếu không thấy kết quả động, JavaScript có thể
          chưa tải hoặc đã bị tắt. Nội dung giải thích ở trên
          vẫn đọc được.
        </p>
      </div>
    </section>

    <p>
      Câu hỏi kiểm tra: phần tử tr có còn là con trực tiếp
      của table sau khi phân tích HTML không?
    </p>
  </main>

  <script>
    const examples = [
      {
        name: "Parser đóng p trước div",
        html: '<main id="fixture"><p><div>Xin chào</div></p></main>'
      },
      {
        name: "Parser tạo tbody",
        html: '<main id="fixture"><table><tr><td>A</td></tr></table></main>'
      },
      {
        name: "Nội dung sai chỗ trong table",
        html: '<main id="fixture"><table><div>Ghi chú</div><tr><td>A</td></tr></table></main>'
      }
    ];

    const results = document.getElementById("results");
    results.replaceChildren();

    for (const example of examples) {
      const parsed = new DOMParser().parseFromString(
        example.html,
        "text/html"
      );

      const root = parsed.querySelector("#fixture");

      const section = document.createElement("section");
      section.className = "case";

      const heading = document.createElement("h3");
      heading.textContent = example.name;

      const sourceLabel = document.createElement("h4");
      sourceLabel.textContent = "HTML nguồn";

      const source = document.createElement("pre");
      source.textContent = example.html;

      const domLabel = document.createElement("h4");
      domLabel.textContent = "DOM sau khi parse";

      const dom = document.createElement("pre");
      dom.textContent = root.innerHTML;

      section.append(heading, sourceLabel, source, domLabel, dom);
      results.append(section);
    }
  </script>
</body>
</html>
```

### 12.1. Tại sao ví dụ dùng `textContent` thay vì `innerHTML` để hiển thị kết quả?

`source.textContent = example.html` và `dom.textContent = root.innerHTML` giúp **hiển thị ký tự `<` và `>` như văn bản**. Nếu đặt chúng vào `innerHTML` của vùng kết quả, browser sẽ lại **phân tích chúng thành các nút mới**, làm người học khó thấy sự khác biệt mà bài muốn minh họa.

`root.innerHTML` trong ví dụ được dùng **để lấy chuỗi tuần tự hóa**; còn thao tác gán vào màn hình là `textContent`.

### 12.2. Dự đoán kết quả trước khi chạy

| Trường hợp | Source mô tả | DOM sau parse cần tìm |
|---|---|---|
| `p` chứa `div` | Một div được viết giữa thẻ mở và đóng p. | Div không còn là con của p. |
| `table` chứa `tr` | Tr nằm trực tiếp sau table trong source. | Tr nằm dưới tbody được parser tạo. |
| `table` chứa div và tr | Div nằm trước tr nhưng bên trong table ở source. | Div được đặt trước table, tr nằm dưới tbody. |

Sau khi chạy, mở **Elements** và Console để kiểm tra quan hệ cha–con. Không cần so sánh chuỗi **byte-for-byte**: DOM serialization có thể thể hiện khoảng trắng, escape hoặc tag đóng theo cách khác source.

### 12.3. Vì sao ví dụ không phải “đang hydrate”?

Nó chỉ thực hiện **HTML string → DOM** bằng `DOMParser`, sau đó hiển thị kết quả. Không có server tạo virtual tree và không có framework cố gắn hành vi vào DOM đã parse. Đây là một **bài thử cô lập nguyên nhân**: nếu cây đã thay đổi ngay sau parser, bạn có bằng chứng một lý do khiến hydration với cây client khác đi có thể gặp vấn đề.

## 13. Quy trình chẩn đoán khi thấy hydration mismatch

Khi một ứng dụng SSR báo lỗi, đừng sửa theo cảm giác. Dùng quy trình có thứ tự để xác định **mismatch do parser** hay **do server/client render khác nhau**.

### Bước 1 — Ghi lại tình huống tối thiểu

Ghi:

- Trang/URL và đường dẫn component.
- Framework, phiên bản, chế độ dev/prod.
- Trình duyệt và hệ điều hành.
- Vùng UI bị ảnh hưởng.
- Thông báo Console và call stack có liên quan (không chứa dữ liệu bí mật).
- Lỗi xuất hiện ở lần tải đầu, khi chuyển trang, hay sau khi người dùng nhập dữ liệu.

Hydration error thường chỉ ra **vị trí phát hiện sai khác**, không nhất thiết chỉ ra **thẻ gốc gây ra nó**. Ví dụ `p` bị đóng có thể khiến lỗi xuất hiện ở một `div` phía sau.

### Bước 2 — Kiểm tra HTML nguồn từ server

Vào **Network → Document → Response**. Tìm component nghi ngờ và hỏi:

- Có `div`, `section`, `table` hoặc heading nằm trong `p`?
- Có `tr` đứng trực tiếp trong `table` trong khi client dự kiến bảng khác?
- Có nội dung phi bảng đứng trực tiếp trong `table`?
- Có link trong link, form trong form hoặc button trong button?
- Có thẻ tự đóng không phải void element, thẻ mở/đóng nhầm?
- Có dữ liệu không được escape, khiến ký tự `<` từ dữ liệu bị parse như markup?

Nếu lỗi do dữ liệu do người dùng nhập được đưa vào HTML nguồn không escape đúng, ngoài hydration còn có **rủi ro bảo mật và lỗi ngữ nghĩa**. Sửa output encoding trước; không dùng các mẹo tắt cảnh báo để che lỗi.

### Bước 3 — So sánh với DOM sau parse khi chưa hydrate

Tắt JS, tạm dừng client bundle hoặc tạo một file HTML thử chỉ chứa markup nghi ngờ. Trong **Elements**, kiểm tra:

- `parentElement` của phần tử nghi ngờ.
- `children` và `firstElementChild` của wrapper.
- Có `tbody` mới xuất hiện không?
- Có p rỗng hoặc div bị đẩy ra vị trí khác không?
- Có liên kết hoặc form nào bị tách/bỏ do parser không?

Nếu sự khác biệt đã tồn tại **khi không có script**, đó là bằng chứng mạnh cho thấy parser là một phần nguyên nhân.

### Bước 4 — Đối chiếu cây client mong đợi

Mở template/JSX/component tương ứng (nội dung bạn đang phát triển, **không phải chỉ screenshot**) và xác định chính xác cây:

```text
Parent
├── child 1 (loại thẻ gì?)
├── child 2 (ở vị trí nào?)
└── child 3 (có wrapper nào ở giữa?)
```

Tập trung vào **thẻ, cấu trúc và vị trí nút**. Một đoạn `<div>` bị tự đẩy khỏi `p` quan trọng hơn sự khác biệt xuống dòng vô hại trong code formatter.

### Bước 5 — Sửa markup ngay ở nguồn

- Thay `p` làm wrapper cho block bằng `div`/`section` phù hợp.
- Thêm `tbody` khi cần khớp cấu trúc bảng.
- Đưa nội dung ngoài bảng hoặc vào ô bảng đúng ngữ nghĩa.
- Không lồng link/form/button sai mô hình nội dung.
- Đóng các phần tử đúng cú pháp HTML.
- Đảm bảo server và client dùng **cùng cấu trúc hợp lệ** ở lần render đầu.

Đừng vá bằng cách chạy `element.appendChild()` sau khi parse chỉ để “đặt lại cho giống dự kiến”. Framework có thể đang quản lý vùng DOM ấy; sửa DOM bằng tay có thể gây lệch lần cập nhật tiếp theo.

### Bước 6 — Kiểm tra các nguyên nhân không thuộc parser

Nếu DOM sau parse **đã đúng**, chuyển sang các nhóm sai khác khác:

- Server và client nhận **dữ liệu khác nhau**.
- Render dùng `Math.random()` hoặc ID không ổn định.
- Render phụ thuộc `Date`, múi giờ hoặc định dạng locale khác nhau.
- Render đọc `window.innerWidth`, `localStorage` hoặc `matchMedia` ngay trong lần render đầu phía client.
- Tài nguyên/API tải bất đồng bộ tạo trạng thái ban đầu khác.
- Trình duyệt extension/script ngoài ứng dụng thay DOM trước hydration.
- Khoảng trắng hoặc text node có ý nghĩa đối với cách framework hydrate.

**Cùng một thông báo “hydration mismatch” không chứng minh parser là thủ phạm.** Dùng sự khác nhau giữa source và DOM **trước khi client chạy** làm ranh giới chẩn đoán.

### Bước 7 — Kiểm thử lại bằng bàn phím và mạng chậm

Sau khi sửa:

1. Tải lại, kiểm tra cảnh báo hydration.
2. Gửi form, thay đổi dữ liệu và tương tác với các nút.
3. Dùng `Tab` và `Shift+Tab` để xem focus.
4. Kiểm tra nhãn, heading, tiêu đề bảng và thông báo lỗi.
5. Thử throttling/Slow Network để xem HTML SSR có hữu ích trước hydration không.
6. Tắt JavaScript để xác nhận **nội dung và hành vi HTML native** phù hợp vẫn dùng được.
7. Kiểm tra framework không cần bỏ và dựng lại DOM ở lần tải đầu vì cấu trúc sai.

## 14. Các cách sửa sai thường gặp

### 14.1. Chỉ ẩn cảnh báo

Ở một số framework có cơ chế giảm cảnh báo cho sai khác **không thể tránh**. Ví dụ React có `suppressHydrationWarning` cho một số trường hợp sai khác văn bản/thuộc tính ở mức giới hạn. Đây **không phải** giải pháp tổng quát cho cây DOM `p > div` sai hoặc `tbody` không mong đợi.

Nếu bạn chỉ làm Console yên lặng:

- Cấu trúc DOM sai có thể vẫn tồn tại.
- Event/focus/accessibility vẫn có thể bị ảnh hưởng.
- Mất cơ hội phát hiện lỗi SSR thật.
- Thông tin hiển thị khi JS tắt/chậm có thể khác sau hydration.

**Sửa markup không hợp lệ trước khi cân nhắc cơ chế bỏ qua sai khác có chủ đích.**

### 14.2. Chỉ thêm `setTimeout()` hoặc chờ mạng

Parser sửa `p` và `table` **theo quy tắc dựng cây**, không phụ thuộc vào việc script chạy nhanh hay chậm. Chờ thêm vài mili-giây không tự biến DOM đã parse thành cấu trúc hợp lệ.

Giảm độ ưu tiên hoặc trì hoãn hydration có thể làm lỗi **xuất hiện muộn hơn**, nhưng không giải quyết cây SSR không khớp.

### 14.3. Dùng CSS để “làm giống hình”

CSS có thể làm hai cây DOM trông tương tự, nhưng hydration làm việc với **cấu trúc nút**, không chỉ pixel. Ví dụ đặt `display: contents` lên div lạc chỗ không làm nó trở về con của p hay thay đổi `parentElement`.

### 14.4. Tắt SSR cho toàn bộ ứng dụng

Có thể có những vùng thực sự chỉ phù hợp render phía client, nhưng **tắt SSR toàn trang** chỉ để tránh sửa một `p` lồng `div` là giải pháp quá tốn kém. Nó có thể làm mất lợi ích HTML đọc được sớm, điều hướng/link native và trải nghiệm khi JS tải chậm.

Hãy chọn phạm vi client-only chỉ khi có lý do kỹ thuật/nghiệp vụ rõ ràng, đồng thời cung cấp phương án thay thế hữu ích cho người dùng.

### 14.5. So sánh HTML bằng cách xóa hết khoảng trắng

Một số whitespace text node có thể quan trọng với hydration, nhưng không phải mọi khác biệt xuống dòng source đều gây mismatch. Xóa **toàn bộ** khoảng trắng có thể nối từ, thay nghĩa hoặc làm hỏng văn bản trong `pre`, `textarea` và các ngữ cảnh bảo toàn khoảng trắng.

Hãy phân biệt **cấu trúc DOM, text node và nội dung người dùng đọc được**. Chỉ xử lý khoảng trắng sau khi xác định đó thật sự là nguồn sai khác.

## 15. Kiểm thử markup trước khi tích hợp SSR

### 15.1. Kiểm tra cấu trúc ngay khi viết component

Dùng một danh sách thực dụng:

| Vùng | Cần hỏi | Cách sửa thường phù hợp |
|---|---|---|
| Đoạn văn | `p` có bọc `div`, heading, table hoặc section không? | Tách p, dùng wrapper phù hợp. |
| Bảng | `tr` có được đặt dưới nhóm hàng rõ ràng không? | Viết `thead`, `tbody`, `tfoot` khi cần. |
| Bảng | Có div/p/ul đặt sai trực tiếp trong table không? | Đưa ra ngoài hoặc vào ô `td`/`th`. |
| Liên kết | Có a trong a hoặc vùng click chồng nhau không? | Tách liên kết/hành động. |
| Biểu mẫu | Có form trong form không? | Tách form hoặc dùng nút submit đúng cấu hình. |
| Nút | Có button bên trong button không? | Tách các hành động thành sibling. |
| Cú pháp | Có `<div/>` hoặc đóng thẻ không đúng HTML không? | Dùng thẻ đóng tường minh khi cần. |
| Nội dung động | Dữ liệu chứa `<`/`&` đã được escape theo ngữ cảnh chưa? | Encode đúng ở server/template. |
| SSR vs client | Đầu ra lần render đầu có cùng dữ liệu và điều kiện không? | Đồng bộ trạng thái ban đầu/serialized data. |
| Accessibility | Cấu trúc sau parser có đúng heading, label và table semantics không? | Kiểm tra DOM và trình đọc màn hình. |

### 15.2. Dùng validator để phát hiện lỗi content model

Một công cụ kiểm tra HTML phù hợp có thể nhận diện nhiều trường hợp:

- `div` đặt trong `p`.
- `form` lồng form.
- Nội dung không được phép ở vị trí con trực tiếp của `table`.
- Quan hệ phần tử hoặc thuộc tính không phù hợp.

Có thể dùng dịch vụ **Nu HTML Checker** hoặc công cụ lint markup/template tương đương trong quy trình phát triển. Tuy nhiên, validator **không thay thế chạy SSR trong browser thật**: nhiều sai khác đến từ dữ liệu và cây client, không chỉ từ markup tĩnh.

Một vấn đề cũng cần chú ý: một đoạn **JSX/template fragment** có thể chưa phải HTML response thực cuối cùng. Hãy kiểm tra **HTML thực sự được server gửi**, không chỉ mã nguồn component.

### 15.3. Tạo fixture parser tự động

Trong một bài test, có thể dùng một fixture tĩnh để assert cấu trúc browser parse:

```js
const html = "<table><tr><td>A</td></tr></table>";
const doc = new DOMParser().parseFromString(html, "text/html");

const table = doc.querySelector("table");
const row = doc.querySelector("tr");

console.assert(
  table.firstElementChild.tagName === "TBODY",
  "Kỳ vọng parser tạo tbody"
);

console.assert(
  row.parentElement.tagName === "TBODY",
  "Kỳ vọng tr nằm dưới tbody"
);
```

Đây là **bài kiểm tra về parser**, không phải bằng chứng app sẽ hydrate thành công. Thêm test SSR/framework ở cấp tích hợp nếu ứng dụng thực tế dùng hydration.

### 15.4. Kiểm thử HTML khi JavaScript không hoạt động

Một sản phẩm web đáng tin cậy cần đặt câu hỏi:

- HTML SSR có **heading, liên kết và văn bản chính** hữu ích trước khi JS tải không?
- Form có `action`, `method`, `label` và nút submit native không?
- Bảng có `caption` và tiêu đề hàng/cột đúng ý nghĩa không?
- Khi hydration thất bại, người dùng có bị mất toàn bộ nội dung/khả năng thao tác không?
- Có cơ chế phản hồi lỗi server giúp người dùng hiểu vấn đề và giữ dữ liệu phù hợp không?

Đây là mục tiêu phù hợp với **WEB_HTML**: tài liệu đúng ngữ nghĩa và dễ tiếp cận **trước** khi ứng dụng JavaScript chạy, không chỉ sau khi hydration hoàn thành.

## 16. Ma trận chẩn đoán nhanh

| Mã | HTML/điều kiện | Dự kiến sau parse | Rủi ro khi hydrate |
|---|---|---|---|
| H01 | `<p><div>...` | p đóng trước div, có thể thêm p rỗng. | Cây client mong đợi div dưới p. |
| H02 | `<table><tr>...` | Tr dưới tbody được parser tạo. | Cây client bỏ qua wrapper tbody. |
| H03 | Div trực tiếp trong table | Div có thể bị chuyển ra trước table. | Vị trí nút không khớp. |
| H04 | Link lồng link | Parser xử lý liên kết đang mở, cấu trúc khác ý định. | Vùng tương tác và DOM khác. |
| H05 | Form lồng form | Parser áp quy tắc form, có thể bỏ token. | Sai owner của control/submit. |
| H06 | Button lồng button | Markup sai ngữ nghĩa tương tác. | Có thể khó thao tác, cần kiểm tra cụ thể. |
| H07 | `<ul><li>A<li>B</ul>` | Hai li sibling theo quy tắc optional end tag. | **Không mặc nhiên lỗi**. |
| H08 | Source hợp lệ, `Math.random()` khác | DOM parse có thể đúng. | Client text/state khác server. |
| H09 | Source hợp lệ, múi giờ khác | DOM parse có thể đúng. | Text thời gian khác ở client. |
| H10 | Source hợp lệ, extension thay DOM | DOM đã biến đổi sau parser. | Cần phân biệt tác nhân khác parser. |
| H11 | HTML parser đã đúng, component thay state trước hydrate | DOM parse đúng. | Cây client đầu tiên khác server. |
| H12 | HTML hợp lệ và dữ liệu đồng nhất | DOM/cây client tương thích. | Thường là mục tiêu cần đạt; vẫn phải thử thực tế. |

Bảng trên mô tả **nguyên nhân và rủi ro**. Nó **không** nói mỗi case sẽ gây ra một kiểu thông báo lỗi cố định ở mọi framework.

## 17. Bài tập thực hành

### Bài 1 — Dự đoán DOM sau parser

Cho HTML:

```html
<main>
  <p>Giới thiệu <div>Ví dụ</div></p>
</main>
```

Yêu cầu:

1. Vẽ cây mà người viết **tưởng** parser sẽ tạo.
2. Vẽ cây parser **thực sự có thể tạo** theo quy tắc p/div trong tài liệu HTML.
3. Nêu vì sao cây 2 có thể làm hydration mismatch.
4. Viết lại markup hợp lệ mà vẫn giữ nội dung “Giới thiệu” và “Ví dụ”.
5. Giải thích vì sao chỉ dùng CSS làm hai khối trông chung một dòng không sửa cấu trúc.

### Bài 2 — Kiểm tra bảng và `tbody`

Cho đoạn:

```html
<table>
  <tr>
    <th>Chủ đề</th>
    <th>Thời lượng</th>
  </tr>
  <tr>
    <td>HTML</td>
    <td>45 phút</td>
  </tr>
</table>
```

Yêu cầu:

1. Dự đoán các hàng `tr` sẽ nằm dưới phần tử nào sau khi browser parse.
2. Viết lại bảng với `caption`, `thead`, `tbody` và `scope` đúng.
3. Dùng `DOMParser` để kiểm tra `tr.parentElement.tagName`.
4. Giải thích vì sao thêm `tbody` tường minh có thể hỗ trợ SSR/hydration.
5. Nêu vì sao việc thiếu thẻ `tbody` không **tự động** đồng nghĩa HTML lỗi trong mọi ngữ cảnh.

### Bài 3 — Foster parenting trong bảng

Xét:

```html
<section id="result">
  <table>
    <div class="hint">Dữ liệu minh họa</div>
    <tr><td>Đầu mục A</td></tr>
  </table>
</section>
```

Yêu cầu:

1. Dùng `DOMParser` hoặc một file HTML thử để kiểm tra vị trí `div.hint` sau parse.
2. Xác nhận có hay không phần tử `tbody`.
3. Viết lại theo hai cách: ghi chú **ngoài bảng**, hoặc dùng `caption` nếu ghi chú là nhan đề.
4. Nêu hệ quả nếu client kỳ vọng `div.hint` nằm trong `table`.
5. Giải thích vì sao chèn CSS `position: absolute` không giải quyết nguồn mismatch.

### Bài 4 — Phân biệt parser với dữ liệu khác nhau

Hai tình huống:

**A.** Server trả `<p><div>Hello</div></p>`, client dự kiến `p` chứa `div`.

**B.** Server trả `<p>10:00</p>`, client render `<p>11:00</p>` do múi giờ khác.

Hãy:

1. Xác định trường hợp nào có bằng chứng **parser làm đổi cấu trúc**.
2. Xác định trường hợp nào là **text/data mismatch**.
3. Đề xuất một bước chẩn đoán khác nhau cho A và B.
4. Giải thích vì sao không nên dùng một mẹo tắt cảnh báo chung cho cả hai.

### Bài 5 — Tạo thử nghiệm bằng DOM API

Không cần framework:

1. Tạo `p` và `div` với `document.createElement()`.
2. Dùng `append()` để đặt div vào trong p.
3. In `p.outerHTML` và kiểm tra `div.parentElement`.
4. Dùng `DOMParser.parseFromString(p.outerHTML, "text/html")`.
5. So sánh cây **tạo bằng API** với cây **parse lại từ string**.
6. Giải thích mối liên hệ với SSR/hydration.

### Bài 6 — Sửa form và liên kết lồng sai

Cho:

```html
<form action="/dang-ky" method="post">
  <a href="/khoa-hoc">
    Khóa học <a href="/khoa-hoc/html">HTML</a>
  </a>

  <form action="/kiem-tra" method="get">
    <input name="code">
    <button type="submit">Kiểm tra</button>
  </form>
</form>
```

Yêu cầu:

1. Chỉ ra các phần tử lồng sai.
2. Tách thành cấu trúc hợp lệ với hai liên kết độc lập và hai form độc lập.
3. Thêm `label` cho input, dùng `type="submit"` tường minh.
4. Giải thích vì sao lỗi có thể ảnh hưởng cả hydration **lẫn hành vi submit/bàn phím**.
5. Kiểm tra HTML với một validator và dùng Tab/Enter để thử.

### Bài 7 — Lập quy trình debug thực tế

Một trang SSR báo hydration mismatch khi hiển thị bảng bài học. Network → Response cho thấy:

```html
<div id="app">
  <p>
    Danh sách bài học:
    <table>
      <tr><td>HTML cơ bản</td></tr>
    </table>
  </p>
</div>
```

Yêu cầu:

1. Tìm **ít nhất hai** vấn đề cấu trúc dự kiến.
2. Mô tả thứ tự kiểm tra Network, Elements, tắt JavaScript và Console.
3. Viết markup thay thế đúng ngữ nghĩa, có `caption` và `tbody`.
4. Nêu cách chứng minh DOM sau parse khớp với cấu trúc client dự kiến.
5. Kiểm thử lại khi mạng chậm và khi người dùng chỉ dùng bàn phím.

### Bài 8 — Viết ma trận kiểm thử

Lập bảng có ít nhất **10 kịch bản** và các cột:

- Mã kiểm thử.
- HTML/điều kiện.
- Cấu trúc DOM dự kiến.
- Kết quả khi JS tắt.
- Kết quả khi hydration chạy.
- Bằng chứng và kết luận.

Bắt buộc có ít nhất ba kịch bản về parser (`p`, `tbody`, foster parenting), hai kịch bản không do parser (random/timezone), một kịch bản tương tác biểu mẫu, một kịch bản accessibility và một kịch bản mạng chậm. Không ghi “đạt” với trường hợp framework chưa được chạy thử.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Cây tưởng tượng có `p > div`. Cây sau parse có `p` bị kết thúc trước `div`, và một `p` rỗng có thể được tạo khi gặp `</p>` không còn khớp. Sửa:

```html
<div>
  <p>Giới thiệu</p>
  <div>Ví dụ</div>
</div>
```

Hoặc dùng `<p>Giới thiệu <strong>Ví dụ</strong></p>` nếu muốn một đoạn văn thực sự.

**Bài 2:** Trong ví dụ parse chuỗi, các `tr` thường nằm dưới `tbody`. Một bảng rõ:

```html
<table>
  <caption>Thời lượng bài học</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>45 phút</td>
    </tr>
  </tbody>
</table>
```

**Bài 3:** `div.hint` có thể được parser chuyển ra trước table; `tbody` có thể xuất hiện. Nếu ghi chú tách riêng, dùng `<p>...` ngoài table. Nếu là tiêu đề, dùng `caption`. CSS không đổi quan hệ cha–con.

**Bài 4:** A là **parser-induced structural mismatch**; B là **data/text mismatch**. A kiểm tra DOM sau parse và sửa lồng thẻ; B cố định đầu ra lần đầu hoặc thống nhất dữ liệu/múi giờ, sau đó cập nhật phù hợp ở client. Cơ chế bỏ qua cảnh báo không thay thế việc sửa nguyên nhân.

**Bài 5:** DOM API có thể tạo p chứa div, nhưng khi serialize rồi parse lại HTML, parser áp quy tắc p và tách div ra. Đây là lý do component tương tự không bảo đảm cây SSR sau parse giống cây tạo trực tiếp bằng DOM API.

**Bài 6:** Link trong link và form trong form đều không phù hợp. Dùng hai liên kết sibling và các form độc lập; đặt label cho code, kiểm tra `action`/`method`. Không dùng `role` hoặc CSS để “sửa” một vùng tương tác lồng sai.

**Bài 7:** `table` nằm trong p làm p tự kết thúc; các `tr` trực tiếp dưới table làm parser có thể thêm tbody. Sửa:

```html
<div id="app">
  <p>Danh sách bài học:</p>
  <table>
    <caption>Các bài học HTML</caption>
    <tbody>
      <tr><td>HTML cơ bản</td></tr>
    </tbody>
  </table>
</div>
```

Đối chiếu Network → Response với DOM khi JS tắt, sau đó kiểm tra cây client/render ban đầu và Console khi bật JS. Thử cả focus và tương tác khi mạng chậm.

**Bài 8:** Bảng kiểm thử cần phân biệt **parser đã sửa DOM trước khi JS chạy**, **framework đã sửa DOM sau hydration** và **data mismatch không liên quan parser**. Không có một kết quả cố định cho mọi phiên bản framework.

</details>

## 18. Checklist bàn giao bài học

- [ ] Tài liệu SSR có **doctype, lang, head, body** và nội dung HTML có nghĩa.
- [ ] Không đặt `div`, `section`, `table` hoặc heading bên trong `p`.
- [ ] Bảng có `caption` và nhóm hàng rõ; client/server thống nhất cấu trúc `tbody` khi cần.
- [ ] Không có div/text sai chỗ trực tiếp trong table.
- [ ] Không lồng link, form, button hoặc các điều khiển tương tác trái mô hình.
- [ ] Không dùng cú pháp tự đóng XML cho phần tử HTML không phải void.
- [ ] Đã kiểm tra HTML thực sự gửi bằng Network → Response, **không chỉ code template**.
- [ ] Đã so sánh DOM khi tắt JS với source để tách ảnh hưởng parser khỏi framework.
- [ ] Đã kiểm tra cây render client ban đầu và những nguồn dữ liệu không ổn định.
- [ ] Không che mismatch cấu trúc bằng CSS, timeout hay suppression warning.
- [ ] Form, bảng, liên kết và heading vẫn dùng được khi JS tải chậm hoặc không chạy ở mức phù hợp.
- [ ] Đã thử keyboard/focus và công nghệ hỗ trợ khi cần.
- [ ] Có test/validator hoặc fixture parser cho các mẫu có nguy cơ cao.
- [ ] Có bước tái hiện rõ, bằng chứng DOM và kết luận cho mỗi lỗi.

## 19. Ghi nhớ và tài liệu tham khảo

- **Source HTML không phải DOM.** Browser chạy HTML parser, có thể tự đóng thẻ, thêm wrapper hoặc chuyển nút theo thuật toán dựng cây.
- Với `p`, thẻ mở như `div` có thể khiến p đóng; `</p>` còn lại có thể tạo p rỗng.
- Với `table`, parser có thể thêm `tbody` hoặc **foster-parent** nội dung đặt sai chỗ ra ngoài bảng.
- **DOM API và parse HTML string không giống nhau**: DOM API có thể dựng quan hệ cha–con mà parser sẽ biến đổi khi cùng cấu trúc được serialize rồi parse lại.
- Hydration hoạt động **sau khi browser đã có DOM**. Nếu cây client dự kiến khác DOM thực, framework có thể cảnh báo, phục hồi hoặc render lại một vùng theo quy tắc riêng.
- **Không phải mọi mismatch đều do parser**. Random, thời gian, locale, dữ liệu server/client khác hoặc script ngoài ứng dụng cũng có thể là nguyên nhân.
- Sửa **HTML nguồn theo ngữ nghĩa**, không chỉ xóa cảnh báo. Kiểm tra cả bảng, form, link, focus, SSR khi mạng chậm và phiên bản không có JavaScript.
- **Quy trình đáng tin cậy:** xem response → xem DOM sau parse → xem cây client dự kiến → sửa nguồn → kiểm thử lại hydration và khả năng tiếp cận.

Tài liệu tham khảo:

- [HTML Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html)
- [HTML Standard — The p element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-p-element)
- [HTML Standard — The table element](https://html.spec.whatwg.org/multipage/tables.html#the-table-element)
- [HTML Standard — Syntax and optional tags](https://html.spec.whatwg.org/multipage/syntax.html#optional-tags)
- [MDN — HTML content categories](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Content_categories)
- [MDN — DOMParser.parseFromString()](https://developer.mozilla.org/en-US/docs/Web/API/DOMParser/parseFromString)
- [React — hydrateRoot](https://react.dev/reference/react-dom/client/hydrateRoot)
- [Vue — Server-Side Rendering: Hydration Mismatch](https://vuejs.org/guide/scaling-up/ssr.html#hydration-mismatch)
- [Nu HTML Checker](https://validator.w3.org/nu/)
