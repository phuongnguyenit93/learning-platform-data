# Kiểm tra tên truy cập, nhãn và thứ tự focus khi dùng shadowrootdelegatesfocus

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **Declarative Shadow DOM (DSD)**, phần tử *host*, *shadow root*, nội dung bên trong `<template shadowrootmode="open">` và vai trò của thuộc tính boolean `shadowrootdelegatesfocus`.
- Phân biệt **focus được chuyển vào shadow tree**, **thứ tự Tab/Shift+Tab**, **vòng viền focus hiển thị** và **tên truy cập (*accessible name*)**; hiểu rằng bốn thứ không tự động tương đương.
- Tạo một thành phần Shadow DOM có `<label>` liên kết `<input>` **trong cùng cây**, có tên dễ hiểu, mô tả bằng `aria-describedby` và điều khiển gửi biểu mẫu gốc.
- Nhận biết lỗi khi dùng `<label for="...">` hoặc `aria-labelledby="..."` **băng qua ranh giới light DOM/shadow DOM**.
- Giải thích vì sao `shadowrootdelegatesfocus` **không tự đặt role, label, description, trạng thái ARIA hay thứ tự focus đúng**.
- So sánh `shadowrootdelegatesfocus` của HTML với tùy chọn JavaScript `attachShadow({mode: "open", delegatesFocus: true})`, và kiểm tra giá trị qua `ShadowRoot.delegatesFocus`.
- Kiểm thử bằng bàn phím, DevTools **Accessibility Tree**, `document.activeElement` và `shadowRoot.activeElement`; biết giới hạn của việc chỉ quan sát viền focus.
- Thiết kế phương án đọc/hoàn thành tác vụ khi trình duyệt không hỗ trợ Declarative Shadow DOM, JavaScript bị chặn hoặc CSS tải lỗi.
- Phát hiện và sửa các lỗi thường gặp khi đóng gói trường nhập vào Web Component: mất nhãn, focus vào nút sai, `tabindex="-1"` được chọn ngoài ý muốn, ngữ nghĩa bị trùng lặp và trường trong shadow tree không gửi theo form ngoài.

Đây là bài thuộc chương **Template và cấu trúc tái sử dụng** của module **WEB_HTML**. Module hướng đến tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận: cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, nội dung đa phương tiện; đồng thời làm rõ cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi mạng chậm hoặc gặp lỗi. Trọng tâm của bài không chỉ là tạo một Shadow DOM “chạy được”, mà là **chứng minh người dùng bàn phím và công nghệ hỗ trợ vẫn biết họ đang ở trường nào, đang nhập gì, và sẽ đi đến đâu khi nhấn Tab**.

## 1. Bối cảnh: Shadow DOM thay đổi cấu trúc nào?

Trong HTML thông thường, tác giả đặt một nhãn và điều khiển cùng trong cây tài liệu:

~~~html
<label for="search-classic">Từ khóa tìm kiếm</label>
<input id="search-classic" name="q" type="search">
~~~

Trình duyệt liên kết `for="search-classic"` với `id="search-classic"`, nên nhãn có thể cung cấp **tên truy cập** cho trường tìm kiếm và việc nhấp nhãn thường chuyển focus đến trường.

Khi xây dựng thành phần tái sử dụng, ta có thể đặt nội dung vào **shadow tree** để tách biệt cấu trúc và kiểu dáng của thành phần khỏi phần còn lại của trang. Ví dụ:

~~~html
<div id="search-host">
  <template shadowrootmode="open">
    <label for="search-inside">Từ khóa tìm kiếm</label>
    <input id="search-inside" name="q" type="search">
  </template>
</div>
~~~

Với trình duyệt hỗ trợ **Declarative Shadow DOM**, khi HTML được parser xử lý, trình duyệt gắn một `ShadowRoot` vào `<div id="search-host">` rồi đặt nội dung template **vào shadow tree**. Sau khi phân tích, trong DOM của trình duyệt có thể hình dung:

~~~text
Document
└─ div#search-host                    ← shadow host (light DOM)
   └─ #shadow-root (open)             ← ranh giới shadow tree
      ├─ label[for="search-inside"]
      └─ input#search-inside
~~~

**Hai điểm quan trọng:**

1. `<template shadowrootmode="open">` ở đây là **cú pháp tạo Shadow DOM khi phân tích HTML**; trong trình duyệt hỗ trợ, nó không đơn giản trở thành một `<template>` còn nguyên với nội dung ẩn chờ script clone.
2. `open` cho phép JavaScript bên ngoài truy cập `host.shadowRoot`. Điều này **không quyết định** nội dung có xuất hiện trong accessibility tree hay không; một shadow root `closed` cũng không tự động có nghĩa là “vô hình với trình đọc màn hình”.

### Shadow DOM không phải iframe

| Khái niệm | Chức năng | Điểm cần nhớ |
| --- | --- | --- |
| **Light DOM** | Cây DOM tài liệu bên ngoài shadow root. | Các selector/document query thông thường nhìn thấy các phần tử light DOM. |
| **Shadow host** | Phần tử mang shadow root. | `document.activeElement` có thể phản ánh host khi focus thật nằm trong shadow tree. |
| **Shadow root** | Gốc của một cây con DOM riêng. | Có phạm vi ID, style, truy vấn DOM và focus riêng theo cách thích hợp. |
| **Slot** | Điểm chèn nội dung light DOM vào bố cục shadow tree. | Phần tử được slot **vẫn thuộc cây gốc light DOM** về mặt DOM, không tự chuyển thành phần tử shadow tree. |
| **iframe** | Tài liệu HTML riêng trong một ngữ cảnh duyệt khác. | Không tương đương Shadow DOM; quy tắc truy cập, điều hướng và bảo mật khác. |

Shadow DOM giúp đóng gói, **không thay thế yêu cầu ngữ nghĩa**. Nếu một input không có nhãn, việc đặt nó vào shadow root không làm nó tự có tên.

## 2. `shadowrootdelegatesfocus` là gì?

Thuộc tính `shadowrootdelegatesfocus` được đặt **trên `<template>` có `shadowrootmode`** khi tạo Shadow DOM theo khai báo:

~~~html
<div id="picker-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="picker-input">Mã học viên</label>
    <input id="picker-input" name="student_code">
  </template>
</div>
~~~

Trong trình duyệt hỗ trợ, ShadowRoot được tạo ra với `delegatesFocus === true`.

Ý nghĩa thực hành:

- Khi tác giả/chương trình cố gắng **focus host** bằng `host.focus()`, trình duyệt có thể chuyển focus tới phần tử focusable phù hợp trong shadow tree, thay vì dừng tại host.
- Khi người dùng nhấp một phần không thể nhận focus trong shadow tree, trình duyệt có thể **ủy quyền focus** vào phần tử focusable bên trong.
- Shadow host có thể nhận **kiểu `:focus`** mặc dù điểm focus hữu hiệu là một phần tử con trong shadow tree.
- **Hành vi duyệt tuần tự bằng Tab không được định nghĩa đơn giản là “host nhận focus rồi chuyển cho phần tử đầu tiên”**: chuẩn tạo thứ tự focus theo các phạm vi/tabindex và làm phẳng các phạm vi ấy. Phải kiểm tra thứ tự Tab thực tế.

Thuộc tính này **không**:

- Tự tạo `<label>`, accessible name hoặc mô tả cho input.
- Tự đặt `name` để dữ liệu được gửi qua form.
- Tự khiến `<label>` bên ngoài shadow root liên kết với input bên trong.
- Tự bảo đảm phần tử nhận focus đầu tiên là phần tử **đúng ý định người dùng**.
- Tự thêm `role="textbox"` trên host hay tạo một control hợp lệ thay cho input.
- Tự tạo bẫy focus (*focus trap*) hoặc buộc Tab luôn nằm trong component.
- Tự làm giao diện hoạt động trên trình duyệt không hỗ trợ DSD.

### 2.1. Cú pháp tương đương và cú pháp dễ gây nhầm

~~~html
<!-- Bật focus delegation theo khai báo -->
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <input aria-label="Mã học viên">
  </template>
</div>
~~~

`shadowrootdelegatesfocus` là **thuộc tính boolean**: **có mặt** nghĩa là bật, không cần gán `"true"`.

~~~html
<!-- SAI nếu tác giả định tắt: boolean attribute vẫn hiện diện -->
<template shadowrootmode="open" shadowrootdelegatesfocus="false">
  ...
</template>
~~~

Để **không** bật ủy quyền focus, **bỏ hẳn** thuộc tính:

~~~html
<template shadowrootmode="open">
  ...
</template>
~~~

Khi có `shadowrootmode="closed"`, shadow root vẫn có thể dùng `shadowrootdelegatesfocus`; tuy nhiên `host.shadowRoot` trả `null` khi truy cập từ script bên ngoài, làm việc chẩn đoán bằng Console khó hơn. Bài này ưu tiên `open` để dễ học và kiểm tra.

### 2.2. So sánh cách khai báo và JavaScript

| Cách tạo Shadow DOM | Cú pháp cốt lõi | Tình huống |
| --- | --- | --- |
| **Declarative Shadow DOM** | `<template shadowrootmode="open" shadowrootdelegatesfocus>` | HTML được parser tạo shadow tree, có thể xuất từ server, không cần JS để tạo cây. |
| **Imperative Shadow DOM** | `host.attachShadow({mode: "open", delegatesFocus: true})` | JavaScript tạo shadow root và thêm nội dung. |
| Không ủy quyền focus | Bỏ `shadowrootdelegatesfocus` hoặc `delegatesFocus: false`. | Focus host và điều khiển con hoạt động theo mô hình không delegation. |

Ví dụ JavaScript **để so sánh API**, không cần chạy nếu dùng bản khai báo:

~~~js
const host = document.getElementById("client-host");

const root = host.attachShadow({
  mode: "open",
  delegatesFocus: true
});

const label = document.createElement("label");
label.htmlFor = "client-code";
label.textContent = "Mã học viên";

const input = document.createElement("input");
input.id = "client-code";
input.name = "student_code";

root.append(label, input);
~~~

Lưu ý: ví dụ cần có `<div id="client-host"></div>` trong trang và JavaScript phải chạy sau khi host tồn tại. **Không gọi `attachShadow()` lần nữa lên một host đã có shadow root DSD mà không hiểu quy tắc attach/hydration**; có thể xóa hoặc thay thế cây đã render, làm mất trường nhập và focus hiện tại. Với bài tập về DSD, không cần script tạo Shadow DOM thứ hai.

### 2.3. Focus delegation ưu tiên phần tử nào?

Theo tài liệu MDN và HTML Standard, hành vi mặc định có thể chọn **phần tử focusable đầu tiên phù hợp** trong shadow tree khi host được focus. Điều đó không hẳn là phần tử có `tabindex="0"` đầu tiên:

~~~html
<div id="bad-focus-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <button type="button" tabindex="-1">
      Hành động phụ
    </button>

    <label for="main-field">Thông tin chính</label>
    <input id="main-field" type="text">
  </template>
</div>
~~~

Mặc dù nút `tabindex="-1"` **không nằm trong thứ tự Tab tuần tự thông thường**, nó vẫn có thể được focus bằng chương trình và được chọn trong một số tình huống **delegated focus**. Vì vậy, “nhấn Tab thì vào trường đầu tiên” và “gọi `host.focus()` thì vào trường đầu tiên” **không phải hai thao tác luôn tương đương**.

Cách giảm bất ngờ:

- Sắp xếp thứ tự DOM của các điều khiển theo trình tự sử dụng thật.
- Không đặt một nút phụ focusable trước trường nhập chính nếu người dùng cần vào trường chính trước.
- Hạn chế `tabindex="-1"` trên những phần tử không có lý do cần nhận focus.
- Nếu bài toán thực sự cần một **focus delegate cụ thể**, tìm hiểu `autofocus` và thuật toán lựa chọn đích; tránh dùng `autofocus` bừa bãi vì nó có thể làm người dùng bỏ qua nội dung và gây chuyển focus không mong muốn.

## 3. Focus thực sự ở đâu? Host, shadow root và viền focus

Khi focus nằm trong một shadow tree `open`:

~~~js
const host = document.getElementById("picker-host");
const root = host.shadowRoot;

console.log(document.activeElement); // thường là shadow host
console.log(root?.activeElement);     // input hoặc phần tử đang focus bên trong
console.log(root?.delegatesFocus);    // true nếu bật delegation
~~~

Lý do phải đọc **cả hai** là thuộc tính `activeElement` được quan sát trong **phạm vi cây tương ứng**. `document.activeElement` thường trả về **host** khi phần tử focus thực nằm sâu bên trong shadow root. `shadowRoot.activeElement` cho biết phần tử focus trong cây ấy. Với shadow root lồng nhau, có thể cần tiếp tục kiểm tra từng root.

### 3.1. Ba lớp “focus” không được đồng nhất

| Lớp | Cách quan sát | Câu hỏi trả lời |
| --- | --- | --- |
| **Focus hành vi** | Người dùng Tab/Shift+Tab, Enter/Space, nhấp chuột. | Phần tử nào thực sự nhận phím và cho phép thao tác? |
| **Focus DOM** | `document.activeElement` và `shadowRoot.activeElement`. | Focus hiện đang nằm ở đâu trong từng phạm vi cây? |
| **Focus trực quan** | Viền focus, `:focus` và `:focus-visible`. | Người nhìn màn hình có thấy nơi đang thao tác không? |

Một host có kiểu viền focus **không có nghĩa nó là trường nhập**; khi delegatesFocus, viền có thể được áp lên host trong lúc input bên trong mới là mục tiêu nhận phím.

### 3.2. CSS cho cả host và input

~~~html
<div id="visual-focus-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <style>
      :host {
        display: block;
        max-width: 30rem;
        padding: 1rem;
        border: 1px solid #777;
        border-radius: 0.5rem;
      }

      :host(:focus-within) {
        border-color: currentColor;
      }

      input:focus-visible,
      button:focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>

    <label for="visual-input">Tên đăng ký</label>
    <input id="visual-input" name="name" type="text">
  </template>
</div>
~~~

**Chủ ý của CSS này:**

- Viền của host giúp nhìn thấy cả khu vực đang tương tác.
- Viền `input:focus-visible` trực tiếp chỉ ra điều khiển nào nhận phím.
- Không xóa `outline` mặc định bằng `outline: none`.
- Dùng `:host(:focus-within)` khi muốn phản ánh focus ở bất kỳ phần tử con nào, thay vì suy diễn chỉ từ trạng thái `:focus`.

Nếu stylesheet trong DSD không tải hoặc bị tắt, các điều khiển chuẩn vẫn có hành vi focus gốc. **Đừng dựa riêng vào màu viền host** để truyền đạt trạng thái mà không có cách nhận biết khác.

### 3.3. Chạy `host.focus()` chỉ là một phép thử

Có thể thử:

~~~js
const host = document.getElementById("visual-focus-host");

host.focus();

console.log("Document:", document.activeElement);
console.log("Inside:", host.shadowRoot?.activeElement);
~~~

Trong trình duyệt hỗ trợ, thao tác sẽ tìm focus delegate phù hợp. Tuy vậy, đây là **focus lập trình**; không chứng minh thứ tự Tab tuần tự là đúng. Muốn đánh giá bàn phím, phải **trực tiếp nhấn Tab và Shift+Tab** từ phần tử đứng trước đến phần tử đứng sau component.

Không dùng `host.focus()` khi mỗi trang tải lên chỉ để ép người dùng vào một trường nếu chưa hiểu nhu cầu của họ; thay đổi focus tự động có thể gây mất ngữ cảnh cho trình đọc màn hình.

## 4. Tên truy cập (*accessible name*) là gì và vì sao focus delegation không giải quyết nó?

**Accessible name** là tên của điều khiển được trình duyệt cung cấp qua cây khả năng tiếp cận để công nghệ hỗ trợ công bố. Ví dụ người dùng có thể nghe “Email nhận tài liệu, ô nhập, bắt buộc” khi focus đến input.

Một input có focus đúng nhưng **không có tên** vẫn là vấn đề:

~~~html
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <input type="email" name="email" placeholder="Nhập email">
  </template>
</div>
~~~

Ở ví dụ này, `placeholder` là gợi ý; **không nên dùng nó thay cho nhãn**. Nhiều công nghệ hỗ trợ có thể suy ra một tên từ thuộc tính khác trong vài trường hợp, nhưng thiết kế đó thiếu nhãn rõ ràng và dễ nhầm khi placeholder biến mất lúc nhập.

Sửa bằng nhãn nội bộ:

~~~html
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="email-inside">Email nhận tài liệu</label>
    <input
      id="email-inside"
      name="email"
      type="email"
      autocomplete="email"
      required>
  </template>
</div>
~~~

Nhãn và input nằm **trong cùng shadow tree** nên quan hệ `for`/`id` hoạt động theo mô hình HTML. Focus delegation có thể giúp đưa focus vào input, nhưng **accessible name đến từ `<label>`**, không đến từ `shadowrootdelegatesfocus`.

### 4.1. Những nguồn tên thường gặp

| Cách cung cấp tên | Ví dụ | Khi nào sử dụng? |
| --- | --- | --- |
| `<label for="id">` cùng cây | `<label for="user-email">Email</label>` | **Ưu tiên** cho input; tên hiển thị và mối quan hệ rõ ràng. |
| Bao input trong `<label>` | `<label>Email <input type="email"></label>` | Phù hợp khi cấu trúc gọn, quan hệ vẫn nằm trong cùng cây. |
| `aria-labelledby` tham chiếu ID **cùng cây** | `aria-labelledby="email-label"` | Khi có văn bản tiêu đề/nhãn hiện hữu và cấu trúc cần cách đặt tên đặc biệt. |
| `aria-label` trên input | `aria-label="Email nhận tài liệu"` | Khi không thể cung cấp nhãn hiển thị theo thiết kế; cần thận trọng về người dùng nhìn thấy và điều khiển giọng nói. |
| `placeholder` | `placeholder="ten@example.org"` | **Gợi ý**, không phải thay thế nhãn bền vững. |
| Thuộc tính `title` | `title="Email"` | Có thể là nguồn tên dự phòng trong một số ngữ cảnh, nhưng không phải giải pháp nhãn ưu tiên. |

**Nguyên tắc:** kiểm tra tên thực trong **Accessibility Inspector**, thay vì chỉ suy từ mắt nhìn thấy văn bản gần input.

### 4.2. Mô tả khác tên

Một tên nói điều khiển **là gì**; mô tả nói **nhập thế nào**.

~~~html
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="password-inside">Mật khẩu mới</label>
    <p id="password-help">
      Ít nhất 12 ký tự; không dùng lại mật khẩu cũ.
    </p>
    <input
      id="password-inside"
      name="new_password"
      type="password"
      autocomplete="new-password"
      aria-describedby="password-help"
      minlength="12"
      required>
  </template>
</div>
~~~

Trong ví dụ này, `aria-describedby="password-help"` tham chiếu phần tử **cùng shadow tree**. Người dùng công nghệ hỗ trợ có thể nhận tên “Mật khẩu mới” rồi nghe mô tả yêu cầu độ dài. Việc có focus đúng không có nghĩa mô tả đã đúng; phải kiểm tra cả tên lẫn description.

### 4.3. Không gắn vai trò textbox hai lần

Ví dụ gây mơ hồ:

~~~html
<div role="textbox" aria-label="Email">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="real-email">Email</label>
    <input id="real-email" type="email">
  </template>
</div>
~~~

Host có `role="textbox"` trong khi input bên trong **cũng là textbox thực**; công nghệ hỗ trợ có thể phải xử lý hai thực thể tương tác hoặc thông tin lặp. Đừng thêm vai trò input trên host chỉ để “giúp Shadow DOM có tên” nếu điều khiển thực đã nằm trong shadow tree.

Với những **custom element tự là một điều khiển** (không bọc input native theo mô hình này), có thiết kế chuyên biệt bằng **Form-associated Custom Elements** và `ElementInternals`; đó là chủ đề nâng cao, không có nghĩa chỉ thêm `delegatesFocus` là đủ.

## 5. Ranh giới ID: label và ARIA không tự xuyên qua Shadow DOM

Đây là lỗi trung tâm của bài.

### 5.1. Sai: `label` bên ngoài, input bên trong

~~~html
<label for="shadow-email">Email đăng ký</label>

<div id="label-boundary-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <input
      id="shadow-email"
      type="email"
      name="email">
  </template>
</div>
~~~

Tuy văn bản nhãn nhìn thấy gần trường, `for="shadow-email"` của label thuộc **light DOM** và `id="shadow-email"` của input nằm trong **shadow tree**. Với quan hệ ID chuẩn, **không thể tùy tiện tham chiếu qua ranh giới**. Nhấp nhãn bên ngoài không nhất thiết focus input, và accessible name có thể thiếu.

**Cách sửa ưu tiên:** chuyển nhãn **vào cùng shadow tree** với input:

~~~html
<div id="fixed-label-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="shadow-email">Email đăng ký</label>
    <input
      id="shadow-email"
      type="email"
      name="email">
  </template>
</div>
~~~

Trong phạm vi riêng của cây này, `for` liên kết đúng `id`. Nếu trang có **nhiều instance cùng template**, mỗi shadow root có phạm vi ID riêng; nhưng trong **một shadow tree**, ID của các phần tử vẫn nên duy nhất và không gây mơ hồ.

### 5.2. Sai: `aria-labelledby` tham chiếu ra ngoài

~~~html
<h2 id="external-title">Tìm khóa học</h2>

<div id="aria-boundary-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <input
      type="search"
      aria-labelledby="external-title">
  </template>
</div>
~~~

`aria-labelledby="external-title"` bên trong shadow tree đang tìm một ID nằm ở **light DOM**. Quan hệ IDREF theo thuộc tính thông thường không tự vượt qua cây ấy, nên accessible name từ tiêu đề ngoài **không được bảo đảm**.

Cách sửa bằng một nhãn thật trong shadow tree:

~~~html
<h2>Tìm khóa học</h2>

<div id="aria-fixed-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="course-query">Từ khóa khóa học</label>
    <input
      id="course-query"
      type="search"
      name="q">
  </template>
</div>
~~~

Nếu ứng dụng bắt buộc dùng một văn bản bên ngoài để gán tên cho phần tử shadow-internal, các API **reflected ARIA element references** hoặc kiến trúc `ElementInternals` có thể giúp trong những trường hợp được hỗ trợ, nhưng đó không phải lý do để giả định **chuỗi IDREF tự đi xuyên qua shadow root**. Ở bài cơ bản, **để nhãn và điều khiển trong cùng cây** là cách rõ ràng, bền vững hơn.

### 5.3. Sai chiều ngược lại: tham chiếu từ light DOM vào shadow DOM

~~~html
<div id="inner-info-host">
  <template shadowrootmode="open">
    <p id="inside-description">Nhập tối thiểu 3 ký tự.</p>
  </template>
</div>

<input
  type="text"
  name="code"
  aria-describedby="inside-description">
~~~

Input nằm ở light DOM, còn mô tả ở shadow tree. Chuỗi `aria-describedby="inside-description"` **không tự trỏ xuyên vào**. Sửa bằng cách đặt mô tả ở light DOM cạnh input hoặc đưa cả hai vào cùng shadow tree.

### 5.4. Nội dung được phân vào slot không tự chuyển thành shadow node

Ví dụ:

~~~html
<div id="slot-host">
  <template shadowrootmode="open">
    <label for="slotted-input">Mã số</label>
    <slot></slot>
  </template>

  <input id="slotted-input" name="code">
</div>
~~~

Dù `<slot>` khiến input **hiển thị ở vị trí** nằm bên trong giao diện shadow, input thực tế vẫn thuộc **light DOM**. Label trong shadow tree và input được slot vào không tự trở thành một cặp `for`/`id` hợp lệ như thể chúng cùng một cây. Cần thiết kế lại mối quan hệ nhãn–điều khiển theo đúng phạm vi.

### 5.5. Bảng chẩn đoán ranh giới

| Văn bản đặt ở đâu? | Input đặt ở đâu? | `for`/`aria-labelledby` bằng ID có được dựa vào không? |
| --- | --- | --- |
| Cùng light DOM | Cùng light DOM | Có, khi ID khớp và cấu trúc hợp lệ. |
| Cùng một shadow tree | Cùng shadow tree | Có, khi ID khớp và cấu trúc hợp lệ. |
| Light DOM | Shadow tree bên trong | **Không tự bảo đảm** với IDREF thông thường. |
| Shadow tree | Light DOM, kể cả input được slot | **Không tự bảo đảm** với IDREF thông thường. |
| Hai shadow tree khác nhau | Hai shadow tree khác nhau | **Không** với IDREF chuỗi trực tiếp thông thường. |

**Chìa khóa:** Shadow DOM là ranh giới của cấu trúc và phạm vi ID. Accessibility Tree có thể phản ánh điều khiển bên trong để công nghệ hỗ trợ truy cập, nhưng điều đó **không tự khôi phục** những quan hệ nhãn bị tác giả khai báo sai phạm vi.

## 6. Thứ tự Tab/Shift+Tab khi focus được ủy quyền

Tên truy cập có thể đúng nhưng trải nghiệm vẫn khó sử dụng nếu Tab đưa người dùng tới một nút bất ngờ, bỏ qua trường chính hoặc không tìm được lối ra khỏi thành phần.

### 6.1. Kỳ vọng hợp lý với một thành phần gồm hai điều khiển

~~~html
<p><a href="#before">Liên kết đứng trước</a></p>

<div id="tab-order-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="query-order">Từ khóa</label>
    <input id="query-order" name="q" type="search">

    <button type="button">Xóa bộ lọc</button>
  </template>
</div>

<p><a href="#after">Liên kết đứng sau</a></p>
~~~

Khi dùng Tab theo thứ tự thông thường trên một trình duyệt hỗ trợ, kỳ vọng kiểm thử là:

~~~text
Liên kết đứng trước
         │ Tab
         ▼
Input "Từ khóa" trong shadow root
         │ Tab
         ▼
Nút "Xóa bộ lọc" trong shadow root
         │ Tab
         ▼
Liên kết đứng sau
~~~

Chiều ngược lại dùng **Shift+Tab**. Tùy cài đặt hệ điều hành/trình duyệt, một số loại liên kết/điều khiển có thể có hành vi Tab khác; ví dụ chỉ là **kịch bản cần kiểm tra**, không phải khẳng định mọi thiết bị có cùng số lần nhấn phím.

Một điểm tinh tế: với shadow root `delegatesFocus`, **host không nhất thiết là một trạm dừng Tab riêng**. Chuẩn xây dựng *flattened sequential focus navigation order* từ các phạm vi focus khác nhau. Bởi vậy, không nên giải thích quy trình thành “Tab vào host, tiếp theo Tab vào input, tiếp theo Tab vào button” như thể host luôn chiếm thêm một lần nhấn.

### 6.2. `tabindex="0"` và `tabindex="-1"` không phải công cụ sửa thứ tự tùy ý

- `tabindex="0"` đưa phần tử phù hợp vào thứ tự focus tuần tự khi có thể; thứ tự thường theo cây đã được làm phẳng.
- `tabindex="-1"` làm phần tử **không được duyệt bằng Tab tuần tự** nhưng vẫn có thể nhận focus bằng chương trình.
- `tabindex` số **dương** cố thay đổi thứ tự focus; thường gây khó hiểu, đặc biệt qua nhiều shadow root.
- Một shadow host không tương tác **không cần** `tabindex="0"` chỉ để có thể trang trí viền. Ưu tiên các input/button thật bên trong.
- Nếu host đại diện cho **một điều khiển tùy biến duy nhất**, mô hình focus, vai trò và trạng thái có thể cần thiết kế riêng bằng `ElementInternals` thay vì chỉ bọc các native control.

Ví dụ dễ có lỗi:

~~~html
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <button tabindex="5" type="button">Bỏ qua</button>
    <label for="primary-input">Giá trị chính</label>
    <input id="primary-input" tabindex="1">
  </template>
</div>
~~~

Ở đây thứ tự nhấn Tab có thể bị thay đổi khó dự đoán theo các phạm vi focus. **Không dùng tabindex dương để tạo vẻ đúng trong một bài demo**; hãy đặt input trước nút nếu đó là trình tự hợp lý.

### 6.3. `autofocus` không phải cách sửa mọi lỗi focus

Khi một nút phụ trước input bị chọn làm focus delegate, tác giả có thể nghĩ đến `autofocus` trên input chính:

~~~html
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <button type="button" tabindex="-1">Nút phụ</button>
    <label for="preferred-field">Trường cần nhập</label>
    <input id="preferred-field" autofocus>
  </template>
</div>
~~~

Trong một số trường hợp, `autofocus` có thể ảnh hưởng việc lựa chọn focus delegate. Nhưng nó cũng có thể **thay đổi focus ngay khi trang tải** hoặc bỏ qua lời hướng dẫn trước form, gây trở ngại cho công nghệ hỗ trợ. Không dùng `autofocus` chỉ để vượt qua việc bố trí sai thứ tự DOM; trước hết hãy đặt nội dung và điều khiển theo thứ tự có ý nghĩa, rồi kiểm thử nhu cầu focus khi mở/đi tới host.

### 6.4. Phân biệt nhấp host với nhấp input hoặc nhãn

- **Nhấp input**: input được focus trực tiếp theo hành vi gốc; `delegatesFocus` không phải điều kiện để input hoạt động.
- **Nhấp label cùng tree**: label kích hoạt liên kết tới input và thường focus input; đây là chức năng của `<label>`.
- **Nhấp vùng không focusable trong shadow tree**: khi `delegatesFocus` bật, trình duyệt có thể đưa focus đến delegate phù hợp.
- **Gọi `host.focus()`**: có thể được chuyển tới phần tử focusable bên trong.
- **Nhấn Tab**: đi qua các phần tử tuần tự theo thuật toán focus; cần kiểm tra riêng, không thể suy từ một lần click.

### 6.5. Khi phần tử đầu tiên bị vô hiệu hóa hoặc bị ẩn

~~~html
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <button type="button" disabled>Không khả dụng</button>

    <label for="available-field">Thông tin cần nhập</label>
    <input id="available-field" type="text">
  </template>
</div>
~~~

Nút `disabled` thường không nhận focus bằng hành vi tương tác thông thường, nên nó **không nên** được chọn làm điểm nhập tiếp theo chỉ vì xuất hiện trước. Ngược lại, phần tử có `tabindex="-1"` vẫn có thể focus bằng chương trình, như đã giải thích. Nếu CSS chỉ **dịch phần tử ra ngoài màn hình** mà không loại bỏ khỏi thứ tự Tab, người dùng có thể focus vào một điều khiển họ không thấy. Vì thế hãy thử trạng thái disabled, hidden, aria-hidden và CSS trên thành phần thực tế, không chỉ trường hợp bình thường.

## 7. Ví dụ hoàn chỉnh: tìm kiếm trong Declarative Shadow DOM

Mục tiêu:

- Có một form tìm kiếm hoạt động bằng **HTML gốc** trong trình duyệt hỗ trợ DSD.
- Gắn nhãn và mô tả **cùng shadow tree** với input.
- Bật `shadowrootdelegatesfocus` nhưng không tự thêm vai trò textbox trên host.
- Có CSS trong shadow root để hiển thị focus rõ, không xóa outline.
- Có liên kết **phương án khác** khi trình duyệt cũ không phân tích được DSD.
- Có nút/link đứng trước và sau để người học kiểm thử thứ tự Tab.
- Không phụ thuộc JavaScript để hiển thị, gắn nhãn hoặc gửi form.

> **Điều kiện của ví dụ:** `GET /tim-kiem` và `/tim-kiem-co-ban` là **URL minh họa**. Muốn tìm kiếm ra kết quả thật, backend cần triển khai các route và phản hồi tương ứng. Đoạn HTML không tự tạo chức năng tra cứu hoặc cơ sở dữ liệu.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tìm bài học với Declarative Shadow DOM</title>
    <style>
      body {
        max-width: 56rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }

      a:focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>

  <body>
    <header>
      <a href="#main-content">Đến phần nội dung chính</a>
    </header>

    <main id="main-content">
      <h1>Tìm bài học HTML</h1>

      <p>
        <a href="#guide">Đọc hướng dẫn tìm kiếm trước</a>
      </p>

      <section id="search-widget">
        <template shadowrootmode="open" shadowrootdelegatesfocus>
          <style>
            :host {
              display: block;
              padding: 1rem;
              border: 1px solid #666;
              border-radius: 0.5rem;
            }

            :host(:focus-within) {
              border-color: currentColor;
            }

            label {
              display: block;
              font-weight: 600;
            }

            p {
              margin-block: 0.5rem;
            }

            input,
            button {
              font: inherit;
            }

            input:focus-visible,
            button:focus-visible {
              outline: 3px solid currentColor;
              outline-offset: 3px;
            }
          </style>

          <form action="/tim-kiem" method="get" role="search">
            <label for="lesson-keyword">
              Từ khóa bài học (bắt buộc)
            </label>

            <p id="lesson-keyword-help">
              Nhập ít nhất hai ký tự, ví dụ “biểu mẫu”.
            </p>

            <input
              id="lesson-keyword"
              name="q"
              type="search"
              minlength="2"
              aria-describedby="lesson-keyword-help"
              required>

            <button type="submit">Tìm bài học</button>
          </form>
        </template>
      </section>

      <p>
        Nếu ô tìm kiếm không xuất hiện,
        <a href="/tim-kiem-co-ban">
          mở trang tìm kiếm đơn giản
        </a>.
      </p>

      <section id="guide">
        <h2>Hướng dẫn tìm kiếm</h2>
        <p>
          Bạn có thể nhập từ khóa rồi chọn “Tìm bài học”.
          Hệ thống sẽ trả kết quả nếu có route xử lý yêu cầu.
        </p>
      </section>

      <p>
        <a href="/tai-lieu/html">
          Tiếp tục đọc tài liệu HTML
        </a>
      </p>
    </main>
  </body>
</html>
~~~

### 7.1. Vì sao form đặt bên trong shadow root?

Toàn bộ `<form>`, `<label>` và `<input>` được đặt **trong cùng shadow tree** để:

- `label[for="lesson-keyword"]` kết nối được với `input#lesson-keyword`.
- `aria-describedby="lesson-keyword-help"` tìm được mô tả.
- `<input name="q">` là điều khiển thuộc form bên trong shadow tree, nên trình duyệt có thể gửi bằng GET.
- Nút `type="submit"` là submitter của form nội bộ.

**Đây không phải tương đương** với việc đặt form ở light DOM rồi đặt input bên trong shadow root và hy vọng trình duyệt tự kết nối chúng. Một input shadow-internal thường **không trở thành trường của form ở light DOM** vì form owner/ID reference bị giới hạn theo cây. Nếu custom element cần góp giá trị vào **form ngoài**, phải thiết kế **Form-associated Custom Elements** với `ElementInternals` hoặc chuyển điều khiển thực ra light DOM, không chỉ dùng `shadowrootdelegatesfocus`.

### 7.2. Điều gì xảy ra khi JavaScript bị chặn?

Trong trình duyệt **hỗ trợ DSD**, parser tạo shadow root từ `<template>` nên input và form vẫn hiển thị ngay; JS không phải điều kiện để tạo giao diện.

- Người dùng Tab vào input, nghe nhãn và đọc hướng dẫn theo hỗ trợ của trình duyệt/công nghệ hỗ trợ.
- Người dùng có thể nhập và nhấn nút tìm kiếm.
- Trình duyệt gửi GET; backend trả kết quả.
- Các liên kết trước và sau thành phần vẫn hoạt động.

Trong trình duyệt **không hỗ trợ DSD**, `<template shadowrootmode>` có thể được hiểu như template thông thường với **nội dung inert, không tự hiển thị**. Vì vậy ví dụ cung cấp một **liên kết light DOM trực tiếp** tới trang tìm kiếm đơn giản. Đó chỉ là fallback đầy đủ **khi route dự phòng thật sự tồn tại và hoạt động**.

Không dùng `<noscript>` làm phương án duy nhất cho browser thiếu DSD: người dùng có thể có JavaScript đang bật nhưng parser vẫn không hỗ trợ DSD, khiến nội dung `<noscript>` không hiện.

### 7.3. Kịch bản kiểm tra thứ tự focus

Với Chrome/Firefox/Safari mục tiêu, thử theo thứ tự (không đoán từ ảnh tĩnh):

1. Từ liên kết “Đọc hướng dẫn tìm kiếm trước”, nhấn **Tab**.
2. Xác nhận điểm focus tiếp theo là input “Từ khóa bài học”, không phải một vùng host trống làm trạm dừng vô nghĩa.
3. Nhấn **Tab**: tới nút “Tìm bài học”.
4. Nhấn **Tab**: ra ngoài shadow root tới liên kết “mở trang tìm kiếm đơn giản”.
5. Dùng **Shift+Tab** quay lại từ liên kết đó tới nút, rồi input.
6. Click vào vùng padding không focusable trong shadow tree và kiểm tra browser có ủy quyền focus vào điều khiển hợp lý không.
7. Xem **Accessibility Tree** của input: role phù hợp (`searchbox` trong các môi trường hỗ trợ), **name “Từ khóa bài học (bắt buộc)”**, description “Nhập ít nhất hai ký tự…” và trạng thái required.
8. Thử không nhập hoặc nhập một ký tự rồi gửi: validation gốc có báo phù hợp không?

Kết quả focus và ngôn ngữ công bố có thể khác nhau giữa trình duyệt/hệ điều hành/trình đọc màn hình; hãy ghi nhận **điều quan sát được**, không chỉ kết luận từ thuộc tính.

### 7.4. CSS không quyết định accessible name

Đoạn `:host(:focus-within)` và `input:focus-visible` chỉ giúp **hiển thị dấu focus**. Nếu bỏ toàn bộ stylesheet, `<label>`, `aria-describedby`, input và submit vẫn phải có quan hệ ngữ nghĩa phù hợp. Một vùng có viền đẹp nhưng không có tên truy cập vẫn là lỗi accessibility.

## 8. Chẩn đoán bằng Console và DevTools

JavaScript trong phần này phục vụ **kiểm tra trong lúc phát triển**, không phải yêu cầu của trang HTML ở mục 7.

### 8.1. Mở đúng shadow root

~~~js
const host = document.getElementById("search-widget");
const root = host?.shadowRoot;

console.log("Có shadow root open?", Boolean(root));
console.log("Delegates focus?", root?.delegatesFocus);
console.log("Số ô tìm kiếm trong shadow root:",
  root?.querySelectorAll('input[type="search"]').length);
~~~

Trong trình duyệt hỗ trợ DSD, kỳ vọng:

~~~text
Có shadow root open? true
Delegates focus? true
Số ô tìm kiếm trong shadow root: 1
~~~

`document.querySelector("#lesson-keyword")` **thường trả `null`**, vì phần tử này nằm trong shadow tree, không phải cây light DOM được document query trực tiếp. Muốn lấy input, cần:

~~~js
const input = root?.getElementById("lesson-keyword");
console.log(input?.name); // q
~~~

Nếu `root` là `null`, có thể là browser không hỗ trợ DSD, có lỗi parser/cú pháp, hoặc root được tạo ở chế độ `closed`. Đừng lập tức suy ra nội dung “chưa có” mà không kiểm tra cách tạo shadow root.

### 8.2. Kiểm tra tên nhãn trong cùng cây

~~~js
const input = root?.getElementById("lesson-keyword");

if (input) {
  console.log("Label text:",
    Array.from(input.labels || [])
      .map(label => label.textContent.trim()));

  console.log("Described by:",
    input.getAttribute("aria-describedby"));

  console.log("Required:", input.required);
}
~~~

`input.labels` cho biết các `<label>` native có liên kết với input theo cơ chế HTML. Đây là kiểm tra **quan hệ DOM**, chưa phải phép đo trực tiếp accessible name cuối cùng của công nghệ hỗ trợ. Cần mở **Accessibility** panel để kiểm tra:

- Role của điều khiển.
- **Name** được tính ra thực tế.
- Description được tính ra thực tế.
- Các trạng thái như required, disabled, invalid khi áp dụng.

Không kết luận “accessible name đúng” chỉ vì Console có một chuỗi gần input.

### 8.3. Kiểm tra focus ở hai cây

~~~js
const host = document.getElementById("search-widget");
const root = host?.shadowRoot;

console.log("Focus trong document:", document.activeElement);
console.log("Focus trong shadow root:", root?.activeElement);
~~~

Khi người dùng đang gõ ở input, `document.activeElement` có thể là `section#search-widget`, còn `root.activeElement` là `input#lesson-keyword`.

Để quan sát khi thực sự nhấn Tab, có thể tạm thêm listener chẩn đoán:

~~~js
document.addEventListener("focusin", event => {
  const host = document.getElementById("search-widget");

  console.log("Focusin target (retargeted):", event.target);
  console.log("Deepest open shadow focus:",
    host?.shadowRoot?.activeElement);
});
~~~

Sự kiện đi qua ranh giới shadow có thể **được retarget** sang host ở listener ngoài, nên `event.target` quan sát ở document không nhất thiết là điều khiển sâu nhất. Đừng dựa vào `event.target` ngoài shadow root để quyết định luôn điều khiển nào nhận phím.

### 8.4. Kiểm tra form thực sự có nhận giá trị

~~~js
const root = document.getElementById("search-widget")?.shadowRoot;
const form = root?.querySelector("form");

if (form) {
  const input = root.getElementById("lesson-keyword");
  input.value = "biểu mẫu";

  console.log("Form data:", new FormData(form).get("q"));
  console.log("Action:", form.action);
  console.log("Method:", form.method);
}
~~~

Kỳ vọng `FormData(form).get("q")` chứa `biểu mẫu`. Tuy nhiên, bước này **chỉ xác nhận dữ liệu trong form**, không chứng minh backend đã nhận/xử lý thành công. Muốn kiểm tra gửi thật, nhấn nút và xem DevTools → Network để đọc URL GET có `q` được mã hóa.

### 8.5. Không dùng `innerHTML` để thử DSD một cách máy móc

Declarative Shadow DOM là khả năng của **HTML parser**. Việc làm:

~~~js
const container = document.createElement("div");

container.innerHTML =
  '<div><template shadowrootmode="open">' +
  '<input aria-label="Mã">' +
  '</template></div>';

console.log(container.firstElementChild.shadowRoot);
~~~

không nhất thiết tạo shadow root, vì `innerHTML` thông thường không xử lý DSD như lúc phân tích tài liệu. Nếu cần tạo DSD từ một chuỗi theo API mới, phải cân nhắc phương thức parsing hỗ trợ shadow root như `setHTMLUnsafe()`/`Document.parseHTMLUnsafe()`, đồng thời bảo vệ nội dung không tin cậy; các API ấy có yêu cầu bảo mật riêng.

**Không dùng parsing không an toàn để sửa một ví dụ đơn giản.** Cách học dễ nhất là lưu **một trang HTML hoàn chỉnh**, mở trong browser hỗ trợ, rồi xem `host.shadowRoot` sau khi tải.

## 9. Form bên ngoài và component trong shadow tree: giới hạn cần hiểu

Một cấu trúc dễ gây nhầm:

~~~html
<form id="outer-form" action="/dang-ky" method="get">
  <div id="inner-host">
    <template shadowrootmode="open" shadowrootdelegatesfocus>
      <label for="inner-value">Mã học viên</label>
      <input id="inner-value" name="student_code">
    </template>
  </div>

  <button type="submit">Gửi</button>
</form>
~~~

Ở đây, `<form id="outer-form">` thuộc **light DOM**, còn `<input name="student_code">` thuộc **shadow DOM**. Dù người dùng có thể focus/gõ vào input, **không được mặc nhiên kỳ vọng form ngoài sẽ gửi `student_code`**. Đây là một giới hạn riêng của form association, hoàn toàn khác việc focus được ủy quyền.

### 9.1. Tại sao focus đúng nhưng dữ liệu không gửi?

- `shadowrootdelegatesfocus` xử lý việc focus vào shadow tree.
- `<label>` trong shadow tree xử lý tên và mối quan hệ với input trong cùng cây.
- `<form>` ngoài shadow root không tự coi input bên trong là phần tử con tương ứng để thu thập dữ liệu.
- `form="outer-form"` trên input bên trong cũng không phải “đường dẫn xuyên shadow tree” đến một form ở cây khác.

Muốn kiểm tra, dùng:

~~~js
const form = document.getElementById("outer-form");
const input = document.getElementById("inner-host")
  .shadowRoot.getElementById("inner-value");

console.log("Input has value:", input.value);
console.log("Input form owner:", input.form);
console.log("Outer form data:",
  new FormData(form).get("student_code"));
~~~

Kết quả `input.form` ở một số trình duyệt/phiên bản đã từng khác nhau trong những tình huống Shadow DOM; hãy **kiểm tra kết quả FormData thực sự**. Theo mô hình thiết kế an toàn của bài, **đừng dựa vào input shadow-internal để cung cấp giá trị cho form ngoài** nếu chưa triển khai cơ chế form association đúng cách.

### 9.2. Ba giải pháp kiến trúc

1. **Đặt form và điều khiển trong cùng shadow root**, như ví dụ ở mục 7, nếu component có thể tự gửi.
2. **Đặt input native trong light DOM** nếu nó cần tham gia trực tiếp vào form light DOM; có thể dùng slot để tổ chức bố cục, nhưng lưu ý quy tắc nhãn và ID khi slot.
3. Nếu custom element phải là **một điều khiển của form ngoài**, dùng **Form-associated Custom Elements**: khai báo `static formAssociated = true`, lấy `ElementInternals` bằng `attachInternals()`, dùng `setFormValue()` cùng với logic validation và accessible name đúng; đây là cơ chế riêng và cần JavaScript.

Không sửa bằng cách sao chép giá trị sang một hidden input không được kiểm tra rồi kết luận đã hỗ trợ biểu mẫu, nhất là với dữ liệu quyết định quyền hoặc trạng thái nghiệp vụ.

## 10. Tên truy cập của custom element tự là một điều khiển: giới hạn nâng cao

Có hai mô hình cần phân biệt:

### Mô hình A — Host chỉ bọc input native

~~~html
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="actual-text">Tên hiển thị</label>
    <input id="actual-text" name="display_name">
  </template>
</div>
~~~

Input bên trong là điều khiển có **role, tên và giá trị** của riêng nó. Host chỉ là vùng chứa. **Đừng đặt thêm role textbox trên host**.

### Mô hình B — Host là custom form control

~~~html
<label for="profile-name">Tên hiển thị</label>
<profile-name id="profile-name" name="display_name"></profile-name>
~~~

Ở đây, `<profile-name>` là custom element. **Chỉ đoạn HTML trên chưa đủ** để nó trở thành điều khiển nhập dữ liệu native, nhận label hoặc gửi giá trị. Muốn mô hình B hoạt động như một form-associated custom element, cần định nghĩa lớp custom element bằng JavaScript, thiết lập `formAssociated`, `ElementInternals`, xử lý focus/giá trị/validation và tương thích nhãn.

Ví dụ **khung khái niệm**, chưa phải component sản xuất:

~~~js
class ProfileName extends HTMLElement {
  static formAssociated = true;

  constructor() {
    super();
    this._internals = this.attachInternals();

    const root = this.attachShadow({
      mode: "open",
      delegatesFocus: true
    });

    const input = document.createElement("input");
    input.type = "text";
    input.setAttribute("aria-label", "Tên hiển thị");

    input.addEventListener("input", () => {
      this._internals.setFormValue(input.value);
    });

    root.append(input);
  }
}

customElements.define("profile-name", ProfileName);
~~~

**Đây chỉ là minh họa mối liên hệ `setFormValue()` và delegation**, không phải mẫu hoàn chỉnh: cần xử lý giá trị ban đầu, form reset, disabled, constraint validation, khôi phục trạng thái, ngôn ngữ, tập trung vào role/name của host hay input, và quan hệ label ngoài qua `ElementInternals.labels`. Mẫu này cũng **không hoạt động khi JavaScript bị chặn** trừ khi có kiến trúc fallback riêng.

Không đưa thẳng nó vào sản phẩm trước khi kiểm thử chuyên sâu; ở bài học hiện tại, **mô hình A** với nhãn và input native trong cùng shadow tree là mục tiêu chính.

## 11. Khả năng tiếp cận khi CSS, JavaScript hoặc DSD gặp lỗi

### 11.1. Ba tình huống khác nhau

| Tình huống | Điều gì xảy ra? | Cách thiết kế an toàn |
| --- | --- | --- |
| **JS bị chặn**, browser hỗ trợ DSD | Shadow root được tạo trong quá trình phân tích HTML, nội dung có thể hiển thị và form nội bộ gửi native. | Không phụ thuộc script để sinh label/input. |
| **CSS ngoài bị chặn**, browser hỗ trợ DSD | DSD và ngữ nghĩa HTML vẫn tồn tại; chỉ mất phần trình bày do CSS bị chặn. | Dùng điều khiển native và không xóa focus outline. |
| **Browser không hỗ trợ DSD** | `<template>` có thể inert; form nằm trong template không hiển thị. | Có **nội dung/liên kết dự phòng trong light DOM** dẫn tới chức năng tương đương. |

**Vì vậy, “DSD không cần JavaScript” chỉ đúng trong trình duyệt có hỗ trợ DSD**; không có nghĩa mọi browser cũ tự hiểu các thuộc tính mới.

### 11.2. Phương án dự phòng có thể dùng được

~~~html
<section id="contact-shadow">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="contact-inside">Địa chỉ email</label>
    <input id="contact-inside" type="email" name="email">
  </template>
</section>

<p>
  Nếu trường nhập không xuất hiện,
  <a href="/lien-he-co-ban">
    mở biểu mẫu liên hệ cơ bản
  </a>.
</p>
~~~

Khi dùng trong sản phẩm, đường dẫn `/lien-he-co-ban` **phải tồn tại và có nội dung đủ để hoàn thành tác vụ**. Một liên kết rỗng hoặc dẫn đến trang “sắp ra mắt” không phải fallback đạt yêu cầu.

Nếu muốn có form hoạt động ngay **trên cùng trang** trong mọi trình duyệt, một giải pháp thực dụng là **không đặt chức năng cốt lõi trong DSD**: dùng form native light DOM, chỉ dùng Shadow DOM cho các phần trang trí/tính năng tăng cường. Thiết kế đó tránh việc cần phát hiện browser bằng JS.

### 11.3. SSR và bản HTML được parser xử lý

Declarative Shadow DOM rất phù hợp với nội dung HTML được **server render**, vì browser có thể tạo shadow tree từ markup ngay khi phân tích trang. Điều này giúp giao diện có cơ hội xuất hiện sớm ngay cả khi JS tải chậm.

Nhưng các kỹ thuật render lại trên client có thể vô tình:

- Xóa shadow root đã được parser tạo;
- Thay input và làm mất nội dung người dùng đang nhập;
- Đặt lại focus không mong muốn;
- Làm cho ID/label ở cây khác phạm vi;
- Biến `<template>` thành template inert khi chèn bằng `innerHTML`.

Do đó, nếu có bước nâng cấp custom element, hãy **tôn trọng shadow root đã tồn tại**, kiểm tra code hydration, không tự tạo lại toàn bộ markup khi người dùng đang nhập dữ liệu.

## 12. Checklist kiểm thử tên, nhãn và focus

### 12.1. Kiểm tra cấu trúc

1. `<template>` có `shadowrootmode="open"` hoặc `"closed"` hợp lệ?
2. `shadowrootdelegatesfocus` được bật bằng **sự hiện diện của thuộc tính**, không bị hiểu nhầm `"false"`?
3. Host tồn tại và template nằm đúng vị trí là con của host khi HTML được parser xử lý?
4. Với open root, `host.shadowRoot` có tồn tại?
5. `shadowRoot.delegatesFocus` có đúng giá trị mong muốn?
6. Nội dung cốt lõi không chỉ được tạo bằng JS nếu đang yêu cầu hoạt động không JS?
7. Mỗi `id` trong một tree không bị trùng gây mơ hồ?
8. Label, input và mô tả bằng ID nằm trong **cùng một cây**?

### 12.2. Kiểm tra accessible name, role, description

Với từng điều khiển:

- Có **tên truy cập** mô tả mục đích, ví dụ “Email nhận kết quả”, không phải “Input 1”?
- Tên đến từ `<label>` native khi có thể, không chỉ từ placeholder?
- Nếu dùng `aria-labelledby`/`aria-describedby`, các ID tham chiếu có trong cùng phạm vi?
- **Role** có phù hợp với điều khiển thật, không bị lặp giữa host và input?
- Trạng thái `required`, `disabled`, `invalid` được công bố khi áp dụng?
- Trong **Accessibility Inspector**, name/description tính được có đúng nội dung mà người dùng cần?
- Khi dùng trình đọc màn hình với bàn phím, người dùng có nghe tên trường và mục đích trước khi nhập?

### 12.3. Kiểm tra thứ tự focus

| Hành động | Điều nên quan sát | Dấu hiệu cần sửa |
| --- | --- | --- |
| Tab từ điều khiển trước host | Tới điều khiển đầu tiên **có ý nghĩa** trong component. | Đi vào nút phụ không liên quan hoặc host trống. |
| Tab tiếp theo | Qua các điều khiển bên trong theo trình tự hợp lý. | Nhảy lộn thứ tự hoặc bỏ trường cần thiết. |
| Tab rời component | Tới điều khiển tiếp theo bên ngoài. | Bị kẹt, lặp hoặc mất focus. |
| Shift+Tab | Quay ngược hợp lý qua các điều khiển. | Mất đường quay về. |
| Nhấp label nội bộ | Focus input được gắn nhãn. | Không chuyển focus hoặc nhãn sai trường. |
| Nhấp vùng không focusable trong shadow tree | Nếu delegatesFocus bật, có thể chuyển tới focus delegate hợp lý. | Chuyển vào nút phụ nguy hiểm/không phù hợp. |
| Gọi `host.focus()` khi kiểm thử | Focus được chuyển phù hợp, quan sát được qua root.activeElement. | Focus vào phần tử `tabindex=-1` không chủ định. |
| CSS bị chặn | Focus native vẫn có dấu hiệu đủ rõ trên môi trường mục tiêu. | Focus biến mất do style xóa outline. |

### 12.4. Kiểm tra form và lỗi

1. Dùng `FormData(form)` trên **form nằm trong cùng shadow tree** để xác nhận giá trị có tên.
2. Thử GET/POST qua Network; đừng coi việc gõ được vào input là bằng chứng dữ liệu sẽ được gửi.
3. Nếu form ở ngoài shadow tree, kiểm tra kỹ form association thay vì giả định input nội bộ đã tham gia.
4. Kiểm tra `required` và các ràng buộc validation gốc.
5. Khi backend trả lỗi, có tiêu đề/thông báo dễ hiểu và cách sửa không?
6. Dữ liệu người dùng được server render lại phải **escape đúng ngữ cảnh**.
7. Khi cần giữ dữ liệu qua bước tiếp theo, backend phải xử lý trạng thái; Shadow DOM tự nó không lưu dữ liệu xuyên trang.

### 12.5. Kiểm tra tương thích

- Chrome, Firefox và Safari trên phiên bản/thiết bị thuộc phạm vi hỗ trợ của dự án.
- Bàn phím thật, bao gồm Tab/Shift+Tab và thao tác kích hoạt control.
- Một tổ hợp trình đọc màn hình và trình duyệt tiêu biểu nếu dự án có thể thử.
- JS bị chặn và tải lại toàn trang.
- CSS bị chặn và tải lại.
- Trang mở ở kết nối chậm, script tải trễ.
- Trình duyệt thiếu DSD, xác nhận link/phương án dự phòng thực sự dùng được.
- Phóng to 200%/400% hoặc xem trên màn hình hẹp để tìm vấn đề bị che focus.

### 12.6. Các tiêu chí WCAG liên quan

| WCAG | Trọng tâm đánh giá | Điểm bài học giúp kiểm tra |
| --- | --- | --- |
| **1.3.1 Info and Relationships (A)** | Quan hệ được truyền đạt bằng cấu trúc, không chỉ bằng hình thức. | Label/description đúng quan hệ trong shadow tree. |
| **2.1.1 Keyboard (A)** | Chức năng dùng được bằng bàn phím. | Tab đến trường, nhập và kích hoạt nút. |
| **2.4.3 Focus Order (A)** | Thứ tự focus giữ ý nghĩa và khả năng thao tác. | Kiểm tra Tab/Shift+Tab qua host và shadow tree. |
| **2.4.7 Focus Visible (AA)** | Người dùng nhìn thấy focus. | Không xóa outline; có chỉ báo focus cho input thật. |
| **2.4.11 Focus Not Obscured (Minimum) (AA)** | Focus không bị che hoàn toàn bởi nội dung do tác giả tạo. | Kiểm tra bố cục, sticky elements và vùng chứa khi focus. |
| **3.3.2 Labels or Instructions (A)** | Có nhãn/hướng dẫn khi cần nhập dữ liệu. | Nhãn thật, mô tả hỗ trợ, không chỉ placeholder. |
| **4.1.2 Name, Role, Value (A)** | Các thành phần UI có tên, role, trạng thái/giá trị đúng. | Accessibility Tree và native control. |

**Không có một thuộc tính `shadowrootdelegatesfocus` nào tự khiến trang đạt toàn bộ WCAG.** Các tiêu chí trên là hướng đánh giá theo tác vụ thực, cần kiểm thử với nội dung và môi trường mà ứng dụng hỗ trợ.

## 13. Những lỗi thường gặp

**Lỗi 1 — Có focus nhưng không có accessible name.** Delegation có thể làm input nhận phím, nhưng nhãn vẫn phải được liên kết đúng. Thêm `<label>` trong cùng shadow tree.

**Lỗi 2 — `<label for>` bên ngoài trỏ đến input bên trong.** Tham chiếu ID không tự xuyên shadow boundary. Đặt nhãn cùng cây hoặc thiết kế custom form-associated control chuẩn.

**Lỗi 3 — `aria-labelledby`/`aria-describedby` xuyên cây.** Chuỗi IDREF thông thường phải được kiểm tra phạm vi; không giả định văn bản nhìn gần là accessible name/description.

**Lỗi 4 — Input được slot nên nghĩ nó thuộc shadow tree.** Slot thay đổi bố cục, không tự chuyển sở hữu cây DOM; quan hệ label có thể sai.

**Lỗi 5 — `shadowrootdelegatesfocus="false"` để tắt.** Đây là thuộc tính boolean, có mặt vẫn bật. Muốn tắt hãy bỏ thuộc tính.

**Lỗi 6 — Chỉ nhìn `document.activeElement`.** Khi focus sâu trong open shadow tree, document thường trả host. Đọc thêm `shadowRoot.activeElement`.

**Lỗi 7 — Coi viền host là bằng chứng input có tên.** CSS focus không phản ánh accessible name; cần Accessibility Inspector và kiểm thử thực.

**Lỗi 8 — Đặt nút phụ `tabindex="-1"` trước input rồi nghĩ nó không thể nhận delegated focus.** Nó có thể được focus bằng chương trình. Thiết kế thứ tự thật thay vì dựa vào loại trừ khỏi Tab.

**Lỗi 9 — Sửa thứ tự bằng `tabindex` dương.** Làm phức tạp thứ tự Tab giữa các phạm vi; ưu tiên DOM logic và điều khiển native.

**Lỗi 10 — Gắn `autofocus` tràn lan.** Có thể cướp focus khi trang tải và khiến người dùng bỏ qua tiêu đề/hướng dẫn.

**Lỗi 11 — Tự gắn `role="textbox"` lên host đã bọc input native.** Có thể tạo trùng ngữ nghĩa tương tác; vai trò nên thuộc điều khiển thực.

**Lỗi 12 — Đặt input trong shadow, form ở light DOM, rồi tưởng sẽ gửi.** Focus delegation không giải quyết form association; kiểm tra FormData và kiến trúc.

**Lỗi 13 — Trông chờ `document.querySelector()` tìm input trong shadow tree.** Với open root, truy vấn qua `host.shadowRoot`.

**Lỗi 14 — Thêm `shadowrootmode` bằng `innerHTML` rồi nghĩ shadow root được tạo.** DSD dựa vào cơ chế phân tích hỗ trợ; không phải mọi API parsing đều tạo shadow tree.

**Lỗi 15 — Không có phương án khi browser thiếu DSD.** Template có thể inert, chức năng cốt lõi biến mất; thêm light-DOM fallback thật hoặc giữ form cốt lõi ngoài shadow.

**Lỗi 16 — Ghi lại shadow root khi nâng cấp custom element.** Có thể xóa giá trị người dùng đang nhập và làm rơi focus. Hydration phải giữ trạng thái và DOM hợp lý.

**Lỗi 17 — Chọn `closed` rồi khẳng định component “an toàn hơn”.** Closed root không phải ranh giới bảo mật dữ liệu; nó chỉ hạn chế cách truy cập JS vào root.

**Lỗi 18 — Chỉ thử chuột, không thử Tab/Shift+Tab.** Delegation khi nhấp và thứ tự Tab là hai cơ chế cần kiểm chứng riêng.

## 14. Thực hành

### Bài 1 — Tạo Shadow DOM có nhãn đúng

Viết một trang HTML gồm:

1. Một phần tử host `<div id="student-host">`.
2. `<template shadowrootmode="open" shadowrootdelegatesfocus>`.
3. `<label>` cho “Mã học viên”.
4. `<input name="student_code">` có ID trùng với `for` của nhãn.
5. Một đoạn hướng dẫn “Mã có sáu ký tự” và `aria-describedby` liên kết cùng cây.

Không dùng JavaScript để tạo shadow root. Giải thích vì sao nhãn và hướng dẫn phải ở cùng shadow tree với input.

### Bài 2 — Dự đoán focus

Cho:

~~~html
<div id="focus-quiz">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <button type="button" tabindex="-1">
      Hành động phụ
    </button>

    <label for="main-quiz">Trường chính</label>
    <input id="main-quiz">
  </template>
</div>
~~~

Hãy trả lời:

1. Nút `tabindex="-1"` có nằm trong thứ tự Tab thường không?
2. Khi gọi `document.getElementById("focus-quiz").focus()`, có nên **mặc nhiên** kết luận focus chắc chắn tới input không? Tại sao?
3. Nên sửa markup theo hướng nào để trường chính được ưu tiên mà không dựa vào autofocus tùy tiện?
4. Hai thuộc tính DOM nào nên quan sát để biết focus ở host hay bên trong?

### Bài 3 — Phát hiện nhãn xuyên ranh giới

Đánh giá:

~~~html
<label for="email-shadow">Email</label>

<div id="email-boundary">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <input id="email-shadow" type="email">
  </template>
</div>
~~~

Người dùng có thể đọc chữ “Email”, nhưng vì sao accessible name của input **không được đảm bảo**? Sửa lại bằng `<label>` cùng shadow root.

### Bài 4 — Phân biệt label, aria-label và mô tả

Viết trường email **trong cùng shadow tree**, có:

- Tên hiển thị “Email nhận tài liệu”.
- Mô tả “Hãy dùng địa chỉ bạn có thể nhận thư”.
- `type="email"`, `required` và `autocomplete="email"`.
- `aria-describedby` đúng ID mô tả.

Dự đoán role/name/description/required trong Accessibility Tree. Khi nào mới cân nhắc `aria-label` thay label hiển thị?

### Bài 5 — Sửa thứ tự Tab

Một component chứa liên kết `A` trước, một input, nút “Làm mới”, và liên kết `B` sau. Người thiết kế đặt `tabindex="5"` trên nút và `tabindex="2"` trên input.

1. Vì sao tabindex dương có thể làm thứ tự focus khó dự đoán?
2. Hãy sửa về cấu trúc DOM tuần tự và các control native không có tabindex dương.
3. Nêu đường đi kỳ vọng Tab/Shift+Tab và cách kiểm chứng thực tế.

### Bài 6 — Form ngoài và input bên trong

Cho:

~~~html
<form id="outer" action="/dang-ky" method="get">
  <div id="field-host">
    <template shadowrootmode="open" shadowrootdelegatesfocus>
      <label for="code">Mã</label>
      <input id="code" name="student_code">
    </template>
  </div>
  <button type="submit">Gửi</button>
</form>
~~~

Hãy giải thích vì sao không nên tin rằng `student_code` sẽ có trong `new FormData(document.getElementById("outer"))`. Đề xuất **hai kiến trúc** sửa để biểu mẫu gửi đúng trong trường hợp không cần custom element form-associated.

### Bài 7 — Kiểm tra bằng DevTools

Dùng ví dụ hoàn chỉnh mục 7:

1. Mở trang trong trình duyệt hỗ trợ DSD, kiểm tra `host.shadowRoot`.
2. Đọc `shadowRoot.delegatesFocus`.
3. Đọc `input.labels`.
4. Kiểm tra Accessibility panel: role/name/description.
5. Dùng Tab và Shift+Tab đi qua input, button và link bên ngoài.
6. Quan sát `document.activeElement`, `root.activeElement`.
7. Chọn kết quả đúng với Console: `document.querySelector("#lesson-keyword")` có thường thấy input không?
8. Tắt JavaScript rồi tải lại. Form nội bộ có còn hiển thị?
9. Thử môi trường thiếu DSD. Liên kết dự phòng có dẫn tới thao tác có thể hoàn thành không?

Ghi nhận **kết quả quan sát** theo browser và phiên bản; không suy ra chỉ từ code nguồn.

### Bài 8 — Đánh giá WCAG

Một sinh viên viết:

~~~html
<user-search tabindex="0" role="textbox" aria-label="Tìm kiếm">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <input name="q" placeholder="Tìm ở đây">
  </template>
</user-search>
~~~

Hãy nêu các vấn đề tiềm ẩn về tên, role, nhãn hiển thị, focus và form association. Viết phương án ưu tiên dùng input native có label cùng shadow root, không đặt role textbox trên host, và có lựa chọn dự phòng.

### Bài 9 — Cấu hình boolean và parser

Với mỗi cấu hình, cho biết sự hiện diện của thuộc tính có bật delegation hay không:

~~~html
<template shadowrootmode="open" shadowrootdelegatesfocus>
  ...
</template>

<template shadowrootmode="open" shadowrootdelegatesfocus="false">
  ...
</template>

<template shadowrootmode="open">
  ...
</template>
~~~

Giải thích vì sao tạo một `<template>` bằng `document.createElement("template")` rồi thêm `shadowrootmode` sau đó **không tự chuyển** nó thành ShadowRoot.

## 15. Gợi ý tự đối chiếu

<details>
<summary>Mở phần đáp án tham khảo</summary>

**Bài 1 — Một lời giải:**

~~~html
<div id="student-host">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="student-code">Mã học viên</label>
    <p id="student-code-hint">Mã có sáu ký tự.</p>
    <input
      id="student-code"
      name="student_code"
      type="text"
      minlength="6"
      maxlength="6"
      aria-describedby="student-code-hint">
  </template>
</div>
~~~

Nhãn, input và mô tả nằm cùng một shadow tree; `for`/`id` và `aria-describedby` có thể liên kết đúng. Nếu cần gửi qua form, phải thiết kế form owner phù hợp như mục 7.

**Bài 2:** (1) `tabindex="-1"` thường loại nút khỏi thứ tự Tab; (2) **không** kết luận focus chắc chắn vào input, vì nút ấy vẫn có thể nhận delegated focus khi gọi từ host; (3) đưa input/label lên trước, xét có thật cần nút phụ focusable không; (4) đọc `document.activeElement` và `host.shadowRoot.activeElement`.

**Bài 3 — Sửa đúng cây:**

~~~html
<div id="email-boundary">
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="email-shadow">Email</label>
    <input id="email-shadow" type="email" name="email">
  </template>
</div>
~~~

**Bài 4 — Ví dụ:**

~~~html
<div>
  <template shadowrootmode="open" shadowrootdelegatesfocus>
    <label for="mail-lesson">Email nhận tài liệu</label>
    <p id="mail-help">Hãy dùng địa chỉ bạn có thể nhận thư.</p>
    <input
      id="mail-lesson"
      name="email"
      type="email"
      autocomplete="email"
      aria-describedby="mail-help"
      required>
  </template>
</div>
~~~

Trong Accessibility Tree, kỳ vọng role tương ứng email/textbox, name “Email nhận tài liệu”, description là hướng dẫn và trạng thái required. `aria-label` thường chỉ nên cân nhắc khi nhãn hiển thị không khả thi; không dùng thay `<label>` nếu có thể.

**Bài 5:** Bỏ tabindex dương, đặt các control và liên kết theo thứ tự logic. Kiểm thử A → input → “Làm mới” → B, và chiều ngược Shift+Tab. Kết quả thật có thể phụ thuộc trình duyệt và cấu trúc cây.

**Bài 6:** Form ngoài không tự thu thập input shadow-internal theo mô hình form association thường dùng. Sửa bằng cách (a) đặt form và input trong cùng shadow root, hoặc (b) đưa input native ra light DOM cùng form và tổ chức phần trang trí tùy ý. Nếu vẫn muốn host là một field của form ngoài, cần thiết kế form-associated custom element bằng JS/`ElementInternals`.

**Bài 7:** `host.shadowRoot` tồn tại trên browser hỗ trợ open DSD; `delegatesFocus` là true; `input.labels` chứa label đúng. `document.querySelector` không đi xuyên shadow root; nên truy vấn `host.shadowRoot.getElementById`. JS bị chặn không phá DSD trên browser hỗ trợ; browser không hỗ trợ cần trang/link dự phòng.

**Bài 8:** Không nên để host `role="textbox"` trong khi có input thực bên trong. Placeholder không thay label; cần nhãn hiển thị gắn input nội bộ, mô tả nếu cần và kiểm tra focus. Form owner không tự chạy xuyên shadow boundary; tránh hứa form ngoài sẽ nhận giá trị.

**Bài 9:** Hai ví dụ đầu đều **bật** delegation vì thuộc tính boolean có mặt, kể cả khi giá trị chuỗi là `"false"`. Ví dụ thứ ba **không** bật. Thay thuộc tính trên một template DOM thường không khiến parser xử lý lại nó để tạo shadow root.

</details>

## Ghi nhớ

- `shadowrootdelegatesfocus` là thuộc tính **boolean** trên `<template shadowrootmode="open|closed">`; nó tạo ShadowRoot có `delegatesFocus === true` khi trình duyệt hỗ trợ Declarative Shadow DOM.
- Delegation chỉ điều chỉnh cách chọn đích **focus** khi tương tác với host/vùng không focusable; **không tự đặt accessible name, label, description, role, validation hay form association**.
- `<label for>`, `aria-labelledby` và `aria-describedby` bằng chuỗi ID thông thường phải tôn trọng **ranh giới cây**; label và input nên ở **cùng shadow tree**.
- `document.activeElement` có thể chỉ ra **host**, còn `shadowRoot.activeElement` cho biết điều khiển thực đang nhận focus bên trong.
- **Tab/Shift+Tab** đi theo thứ tự focus tuần tự đã được làm phẳng qua các phạm vi, không đơn giản luôn là “host rồi con”; cần kiểm tra thật bằng bàn phím.
- `tabindex="-1"` vẫn có thể được focus lập trình và trở thành focus delegate trong một số tình huống; tránh tabindex dương và autofocus không có lý do.
- Đặt `<form>` và điều khiển **trong cùng shadow tree** nếu muốn gửi native không JS. Nếu form ngoài phải nhận giá trị từ một custom control, cần kiến trúc form-associated phù hợp; `delegatesFocus` không tự giải quyết.
- Declarative Shadow DOM có thể tạo giao diện khi JS bị chặn **trên browser hỗ trợ**; browser cũ có thể coi `<template>` là inert. Giữ hướng dẫn/đường thao tác dự phòng ở light DOM.
- Chỉ kết luận khả năng tiếp cận sau khi kiểm tra **Accessibility Tree, bàn phím, focus trực quan, phản hồi form** và môi trường hỗ trợ thực.

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — The template element and declarative shadow roots](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element)
- [WHATWG HTML Living Standard — Focus and sequential focus navigation](https://html.spec.whatwg.org/multipage/interaction.html#focus)
- [WHATWG DOM Standard — Shadow root delegates focus](https://dom.spec.whatwg.org/#dom-shadowroot-delegatesfocus)
- [MDN — template HTML element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/template)
- [MDN — ShadowRoot.delegatesFocus](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot/delegatesFocus)
- [MDN — Using Shadow DOM](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_shadow_DOM)
- [MDN — HTMLInputElement.labels](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/labels)
- [MDN — Document.activeElement](https://developer.mozilla.org/en-US/docs/Web/API/Document/activeElement)
- [MDN — ShadowRoot.activeElement](https://developer.mozilla.org/en-US/docs/Web/API/ShadowRoot/activeElement)
- [MDN — Attribute reflection and element ID reference scope](https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model/Reflected_attributes)
- [MDN — ElementInternals.labels](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals/labels)
- [MDN — Form-associated custom elements](https://developer.mozilla.org/en-US/docs/Web/API/ElementInternals)
- [MDN — tabindex](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex)
- [Chrome for Developers — Accessible Web Components](https://developer.chrome.com/docs/modern-web-guidance/guides/html/accessible-web-components)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
- [W3C WAI — Labels](https://www.w3.org/WAI/tutorials/forms/labels/)
- [W3C WCAG 2.2 — Focus Order (2.4.3)](https://www.w3.org/TR/WCAG22/#focus-order)
- [W3C WCAG 2.2 — Name, Role, Value (4.1.2)](https://www.w3.org/TR/WCAG22/#name-role-value)


