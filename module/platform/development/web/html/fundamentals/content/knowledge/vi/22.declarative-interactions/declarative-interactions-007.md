# Popover, phần tử điều khiển và nội dung được mở theo khai báo

## Mục tiêu học tập

Sau khi học xong, bạn có thể:

- Giải thích **Popover API** của HTML: nội dung có thể tạm ẩn, được mở lên lớp hiển thị trên cùng (*top layer*) khi cần, và đóng lại thông qua cơ chế trình duyệt.
- Viết popover thuần HTML với thuộc tính `popover`, `id`, nút `<button popovertarget="...">` mà **không cần JavaScript** để đóng/mở.
- Dùng `popovertargetaction="toggle"`, `"show"` và `"hide"` để thiết kế các phần tử điều khiển có ý nghĩa.
- Phân biệt `popover="auto"`, `popover="manual"` và `popover="hint"` về hành vi đóng tự động, quản lý nhiều popover và trường hợp sử dụng.
- Phân biệt popover **không phải hộp thoại modal** với `<dialog>` và vùng chi tiết nội tuyến `<details>/<summary>`.
- Tổ chức tiêu đề, nút đóng, thứ tự đọc, điều hướng bàn phím và tên điều khiển để người dùng công nghệ hỗ trợ hiểu được nội dung vừa mở.
- Giải thích vì sao `popover` không tự cấp vai trò ARIA của một menu, tooltip hay dialog và vì sao không nên dùng `aria-haspopup` tùy tiện.
- Tạo một trang HTML có popover trợ giúp, biểu mẫu vẫn gửi được, liên kết dự phòng và CSS cải thiện hiển thị nhưng **không phụ thuộc vào script**.
- Kiểm tra các lỗi thường gặp: sai `id`, nút nằm trong form gây submit, nội dung quan trọng chỉ có trong popover, popover `manual` không có nút đóng, và trình duyệt thiếu hỗ trợ.

Bài thuộc chương **Tương tác khai báo** trong module **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, từ cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu đến nội dung đa phương tiện; tìm hiểu cách trình duyệt phân tích tài liệu thành DOM và tải tài nguyên để trang vẫn hữu ích khi mạng chậm hoặc gặp lỗi. Chủ đề này minh họa cách **HTML tự mô tả mối quan hệ giữa nút điều khiển và vùng nội dung**, để trình duyệt thực hiện đóng/mở mà không phải viết `onclick`.

## 1. Popover là gì, không phải là gì?

**Popover** là nội dung hiển thị tạm thời **phía trên nội dung trang** khi người dùng cần, chẳng hạn một bảng hướng dẫn ngắn, nhóm liên kết bổ sung, chi tiết của một nút hay thông tin giải thích.

Ví dụ đơn giản:

~~~html
<button type="button" popovertarget="help-popover">
  Xem hướng dẫn nhanh
</button>

<div id="help-popover" popover>
  <p>
    Hãy nhập email bạn thường dùng để nhận thông báo.
  </p>
</div>
~~~

Trong trình duyệt hỗ trợ Popover API:

1. Tài liệu được phân tích thành DOM, trong đó có một nút và một `<div>`.
2. Thuộc tính `popover` làm vùng `<div>` **không hiển thị lúc đầu** theo cơ chế trình duyệt.
3. Nút có `popovertarget="help-popover"` trỏ đến `id` của vùng nội dung.
4. Khi người dùng kích hoạt nút, trình duyệt mở vùng popover, đưa nó vào **top layer**.
5. Nhấn lại nút, nhấn bên ngoài hoặc dùng cơ chế đóng của trình duyệt như phím Escape thường đóng popover kiểu `auto`.

Không có `<script>`, không cần lập trình `addEventListener("click", ...)` để có hành vi cơ bản.

### Popover không phải một phần tử HTML riêng

Không có thẻ `<popover>` chuẩn. `popover` là **thuộc tính toàn cục**, có thể đặt trên phần tử HTML thích hợp:

~~~html
<div id="help" popover>Hướng dẫn ngắn</div>

<section id="related-links" popover aria-labelledby="related-title">
  <h2 id="related-title">Liên kết liên quan</h2>
  <ul>
    <li><a href="/html">Tài liệu HTML</a></li>
    <li><a href="/a11y">Khả năng tiếp cận</a></li>
  </ul>
</section>
~~~

Việc chọn `<section>`, `<div>` hoặc phần tử phù hợp là quyết định **ngữ nghĩa nội dung**. Thuộc tính `popover` chỉ bổ sung hành vi hiển thị, **không tự biến nội dung thành hộp thoại modal, menu hoặc tooltip**.

### Khi nào nên dùng?

Phù hợp:

- Hiển thị mẹo trợ giúp ngắn cạnh một thao tác.
- Hiển thị nhóm liên kết bổ sung mà người dùng có thể đóng dễ dàng.
- Hiển thị thông tin không phải điều kiện bắt buộc để hoàn thành biểu mẫu.
- Hiển thị các tùy chọn nhỏ trong giao diện, miễn đã thiết kế ngữ nghĩa và bàn phím đúng.

Không phù hợp nếu mục tiêu thực sự là:

- Một **hộp thoại modal** phải ngăn tương tác với phần còn lại của trang.
- Một đoạn nội dung quan trọng mà người dùng luôn phải đọc để hiểu trang.
- Một câu trả lời thường nên nằm cùng dòng nội dung và có thể mở rộng nội tuyến.
- Một menu ứng dụng phức tạp yêu cầu phím mũi tên, Home/End và các vai trò menuitem mà tác giả chưa định triển khai.

## 2. Cấu trúc HTML: vùng popover, ID và nút điều khiển

Ba thành phần chính:

~~~html
<button
  type="button"
  popovertarget="course-tip">
  Giải thích thuật ngữ
</button>

<aside
  id="course-tip"
  popover="auto"
  aria-labelledby="tip-title">
  <h2 id="tip-title">Thuật ngữ “DOM”</h2>
  <p>
    DOM là mô hình đối tượng của tài liệu mà trình duyệt
    tạo từ HTML, cho phép chương trình truy cập và thay đổi nội dung.
  </p>

  <button
    type="button"
    popovertarget="course-tip"
    popovertargetaction="hide">
    Đóng giải thích
  </button>
</aside>
~~~

**Phân tích:**

| Thành phần | Chức năng | Lưu ý |
| --- | --- | --- |
| `<button type="button">` | Phần tử có thể kích hoạt bằng chuột, bàn phím và công nghệ hỗ trợ. | Trong form, viết `type="button"` để không vô tình gửi form. |
| `popovertarget="course-tip"` | Kết nối nút điều khiển với popover có ID tương ứng. | Giá trị phải khớp `id` của một phần tử có `popover` trong **cùng cây DOM**. |
| `id="course-tip"` | Định danh duy nhất cho popover. | Không trùng ID trong tài liệu; không dùng ID của phần tử khác. |
| `popover="auto"` | Bật popover tự đóng khi có tương tác light dismiss. | Có thể viết ngắn là `popover` hoặc `popover=""`. |
| `aria-labelledby="tip-title"` | Liên kết tên vùng nội dung với tiêu đề hiển thị. | Không thay các tiêu đề và đoạn văn thật trong trang. |
| `popovertargetaction="hide"` | Nút chỉ **đóng** popover đang mở. | Phù hợp đặt bên trong vùng nội dung. |

Vùng popover nên được đặt **gần nút gọi trong thứ tự DOM**, thường ngay sau nút, để thứ tự đọc của trình đọc màn hình và thứ tự focus được dễ dự đoán. Hãy dùng **văn bản nhãn rõ** thay vì chỉ một biểu tượng dấu hỏi không có tên.

### 2.1. Mối quan hệ cùng một cây

Trong HTML chuẩn, giá trị `popovertarget` phải là ID của popover **trong cùng cây** với nút. Không thể đơn giản viết nút của trang cha trỏ thẳng vào `id` ở một trang nằm trong `<iframe>` khác.

Ví dụ sai:

~~~html
<button type="button" popovertarget="missing-id">
  Mở trợ giúp
</button>

<!-- Không có phần tử nào có id="missing-id" -->
<div id="help" popover>Nội dung trợ giúp</div>
~~~

Sửa bằng cách dùng **cùng một ID**:

~~~html
<button type="button" popovertarget="help">
  Mở trợ giúp
</button>

<div id="help" popover>Nội dung trợ giúp</div>
~~~

### 2.2. Không có `popovertarget`, vùng không tự mở

~~~html
<div id="notes" popover>Ghi chú mở rộng</div>
~~~

Đoạn trên khai báo vùng có thể hiển thị như popover, nhưng **chưa có phần tử điều khiển**. Nếu chỉ dùng HTML khai báo, phải thêm một nút `popovertarget` phù hợp để người dùng thực sự mở nó.

Có API JavaScript như `showPopover()`, nhưng **đó là một cách tùy chọn**, không phải yêu cầu của ví dụ khai báo.

## 3. `popovertargetaction`: `toggle`, `show` và `hide`

Nút có `popovertarget` có thể dùng `popovertargetaction` để nói chính xác hành vi mong muốn.

| Giá trị | Hành vi khi kích hoạt | Khi vùng đang mở/đóng |
| --- | --- | --- |
| `toggle` | Đảo trạng thái. | Đang ẩn → hiện; đang hiện → ẩn. |
| `show` | Yêu cầu mở. | Đang ẩn → hiện; đã hiện → giữ nguyên. |
| `hide` | Yêu cầu đóng. | Đang hiện → ẩn; đã ẩn → không làm gì. |

Nếu bỏ `popovertargetaction`, mặc định là **`toggle`**. Nếu nhập một giá trị không hợp lệ, chuẩn cũng dùng trạng thái `toggle`; không nên lợi dụng điều này để viết mã mập mờ.

### 3.1. Một nút đảo trạng thái

~~~html
<button
  type="button"
  popovertarget="quick-reference">
  Hiện hoặc ẩn ghi chú
</button>

<div id="quick-reference" popover="auto">
  <p>Giữ nhãn của điều khiển rõ ràng và có ý nghĩa.</p>
</div>
~~~

Nếu nội dung popover cần hiển thị ký hiệu thẻ HTML như **văn bản**, hãy escape dấu `<` và `>` bằng các thực thể HTML. Ví dụ, có thể biểu diễn `<strong>` bằng `&lt;strong&gt;`:

~~~html
<div id="quick-reference-safe" popover>
  <p>
    Phần tử <code>&lt;strong&gt;</code>
    đánh dấu mức độ quan trọng của nội dung.
  </p>
</div>
~~~

Trong ứng dụng, nếu không cung cấp nút có `popovertarget="quick-reference-safe"`, vùng ví dụ thứ hai vẫn ẩn như đã giải thích ở mục 2.

### 3.2. Hai nút điều khiển riêng

~~~html
<button
  type="button"
  popovertarget="checklist"
  popovertargetaction="show">
  Mở danh sách kiểm tra
</button>

<div id="checklist" popover>
  <h2>Trước khi nộp bài</h2>
  <ul>
    <li>Kiểm tra cấu trúc tiêu đề.</li>
    <li>Kiểm tra nhãn của biểu mẫu.</li>
    <li>Kiểm tra liên kết và văn bản thay thế.</li>
  </ul>

  <button
    type="button"
    popovertarget="checklist"
    popovertargetaction="hide">
    Đóng danh sách
  </button>
</div>
~~~

Đây là mẫu dễ hiểu: nút ngoài **mở**, nút trong **đóng**. Nút đóng có văn bản đầy đủ, có thể được focus bằng Tab và không phụ thuộc nút đóng dạng icon.

### 3.3. Có thể dùng `<input type="button">` không?

Có. HTML cho phép một phần tử `<input type="button">` làm trình kích hoạt:

~~~html
<input
  type="button"
  value="Mở mẹo nhập liệu"
  popovertarget="input-tip">

<div id="input-tip" popover>
  <p>Hãy điền địa chỉ email mà bạn có thể nhận thư.</p>
</div>
~~~

Tuy nhiên, `<button>` thường tiện hơn khi cần văn bản, icon hay nội dung có cấu trúc trong nút. Đừng dùng một `<div onclick="...">` thay button nếu không có nhu cầu kỹ thuật đặc biệt: div không tự có hành vi bàn phím và ngữ nghĩa của nút.

## 4. Các chế độ `popover`: auto, manual và hint

### 4.1. `popover="auto"`: mở tạm, dễ đóng

~~~html
<button type="button" popovertarget="auto-note">
  Xem lưu ý
</button>

<div id="auto-note" popover="auto">
  <p>Ghi chú này có thể được đóng bằng nút hoặc thao tác bên ngoài.</p>
</div>
~~~

Với `auto`:

- Trình duyệt cho **light dismiss**: bấm bên ngoài vùng popover có thể đóng nó.
- Thao tác đóng của trình duyệt, thường là **Escape**, có thể đóng popover.
- Thông thường khi mở một popover `auto` khác, popover `auto` trước đóng; **popover lồng nhau** theo đúng quan hệ có thể là ngoại lệ.
- Phù hợp với trợ giúp và nội dung phụ tạm thời, không nên dựa vào việc vùng này luôn hiện.

Ba cách viết dưới tương đương về trạng thái `auto`:

~~~html
<div id="note-a" popover>...</div>
<div id="note-b" popover="">...</div>
<div id="note-c" popover="auto">...</div>
~~~

**Không nhầm:** không khai báo `popover` nghĩa là phần tử không tham gia cơ chế popover; `popover=""` lại là một popover `auto`.

### 4.2. `popover="manual"`: phải có cách đóng chủ động

~~~html
<button
  type="button"
  popovertarget="manual-status"
  popovertargetaction="show">
  Xem trạng thái tác vụ
</button>

<aside id="manual-status" popover="manual">
  <h2>Trạng thái tác vụ</h2>
  <p>Bản nháp đã được lưu vào hồ sơ.</p>

  <button
    type="button"
    popovertarget="manual-status"
    popovertargetaction="hide">
    Đóng thông báo
  </button>
</aside>
~~~

Với `manual`:

- **Không light dismiss** bằng thao tác bấm bên ngoài.
- Không được hệ thống tự đóng theo **close request** thông thường như Escape.
- Có thể có nhiều popover manual độc lập cùng xuất hiện.
- Nên luôn cung cấp **nút đóng rõ ràng** có thể dùng bằng bàn phím.
- Phù hợp hơn khi ứng dụng thật sự muốn trạng thái mở được duy trì cho đến khi người dùng tự đóng.

**Không nên chọn manual chỉ vì sợ người dùng bấm nhầm ngoài vùng.** Với nội dung dài, thao tác có hậu quả hoặc phải xác nhận rõ, có thể nên dùng một trang riêng hay `<dialog>` phù hợp hơn.

### 4.3. `popover="hint"`: gợi ý hỗ trợ, độ hỗ trợ cần kiểm tra

Theo HTML Standard, `hint` dành cho những nội dung gợi ý tạm thời. Popover dạng hint:

- Có thể light dismiss và nhận close request.
- Khi mở thường đóng các **hint** khác nhưng **không tự đóng các popover `auto`**.
- Thường được ứng dụng điều khiển bằng sự kiện gắn với sự quan tâm/focus/di chuột, thay vì chỉ bằng nút click.

Ví dụ khai báo thuộc tính:

~~~html
<p id="hint-demo" popover="hint">
  Mẹo: đặt tên liên kết theo mục đích, không dùng “bấm vào đây”.
</p>
~~~

Đoạn này **chưa có trình điều khiển**, nên một mình nó không mở gợi ý. Với hint xuất hiện theo hover/focus, cách kích hoạt có thể cần các khả năng HTML mới hoặc JavaScript tùy mức hỗ trợ.

**Không coi `hint` là một tooltip đầy đủ và tương thích toàn bộ trình duyệt.** Nó mô tả chế độ hiển thị, không tự cấp vai trò tooltip, quy tắc focus và nội dung accessible; hãy thử trên các trình duyệt mục tiêu. Với bài học nhập môn, ưu tiên `auto` và nút khai báo để người dùng có đường mở chắc chắn.

### 4.4. Bảng so sánh

| Hành vi | `auto` | `manual` | `hint` |
| --- | --- | --- | --- |
| Hidden trước khi mở trong UA hỗ trợ | Có | Có | Có |
| Có thể dùng nút `popovertarget` | Có | Có | Có, cần đánh giá UX |
| Bấm ngoài để đóng | Có, theo light dismiss | **Không** | Có |
| Escape/close request thông thường | Có | **Không** | Có |
| Mở một popover cùng loại khác | Thường đóng auto trước nếu không lồng nhau | Không tự đóng manual khác | Thường đóng hint khác |
| Có thể tự chuyển thành modal? | Không | Không | Không |
| Trường hợp hợp lý | Ghi chú, trợ giúp, nội dung phụ | Vùng trạng thái cần đóng chủ động | Gợi ý ngắn, dùng khi có hỗ trợ phù hợp |

### 4.5. Không dùng giá trị giả để “tắt” popover

~~~html
<!-- Không dùng popover="false" để tắt popover. -->
<div id="wrong-state" popover="false">
  Nội dung
</div>
~~~

`popover` là thuộc tính liệt kê trạng thái. Chuẩn quy định giá trị không hợp lệ có hành vi mặc định **manual**, không có nghĩa “false = không có popover”. Muốn phần tử **không còn là popover**, phải **bỏ thuộc tính** `popover`. Mặt khác, dùng `popover=""` tương đương `auto`, không phải “rỗng = tắt”.

## 5. Light dismiss, Escape và top layer

### 5.1. Light dismiss nghĩa là gì?

Với popover `auto`, người dùng không phải tìm nút đóng trong mọi trường hợp. Trình duyệt có thể đóng khi họ:

- Nhấn chuột/bấm chạm bên ngoài vùng popover.
- Thực hiện close request như phím Escape.
- Mở popover `auto` khác không nằm trong quan hệ lồng nhau phù hợp.

Đây là hành vi được trình duyệt xử lý, không cần mã JS tự nghe sự kiện `document.click` hay `keydown`.

**Lưu ý**: hành vi bàn phím có thể phụ thuộc trình duyệt/thiết bị và cấu trúc trang. Khi nội dung popover có nhiều điều khiển, vẫn nên cung cấp một nút “Đóng” rõ ràng để người dùng có đường thao tác ổn định.

### 5.2. Top layer không phải `z-index` lớn

Khi mở, popover được đưa vào **top layer** do trình duyệt quản lý. Nó nằm trên nội dung trang theo mô hình hiển thị riêng, không chỉ là một `<div>` có `z-index: 999999`.

Ưu điểm:

- Giảm vấn đề bị nội dung khác che do chồng lớp CSS.
- Không bị cắt theo `overflow: hidden` của tổ tiên theo cách phần tử bình thường trong luồng có thể gặp.
- Có thể dùng pseudo-class `:popover-open` để chỉ định kiểu khi đang mở.

Tuy nhiên:

- Top layer **không tự định vị popover cạnh nút** theo ý đồ thiết kế. Vị trí mặc định có thể ở giữa vùng nhìn và chịu CSS của trình duyệt.
- Top layer **không biến popover thành modal**.
- Người dùng vẫn có thể tương tác với phần còn lại của trang nếu không có cơ chế khác; popover không tự làm nội dung phía sau `inert`.
- Một popover có thể vẫn chiếm nhiều diện tích gây khó sử dụng nếu nội dung dài hoặc CSS không đáp ứng màn hình hẹp.

### 5.3. CSS chỉ tạo kiểu, không tạo tương tác

~~~css
[popover] {
  max-width: min(90vw, 28rem);
  border: 1px solid #666;
  border-radius: 0.75rem;
  padding: 1rem;
  background: Canvas;
  color: CanvasText;
  box-shadow: 0 0.5rem 1.5rem rgb(0 0 0 / 0.2);
}

[popover]:popover-open {
  outline-offset: 0.25rem;
}

[popover]::backdrop {
  background: rgb(0 0 0 / 0.1);
}
~~~

- `:popover-open` chỉ khớp phần tử popover đang mở.
- `::backdrop` có thể dùng để trang trí phần phía sau popover trong top layer, nhưng **không đồng nghĩa ngăn tương tác với trang cha** như hộp thoại modal.
- Các màu hệ thống `Canvas`/`CanvasText` giúp thích ứng chủ đề; CSS này chỉ là gợi ý, không phải phần bắt buộc.

Không tự viết `display: block` cho toàn bộ `[popover]` khi chưa hiểu kiểu ẩn/hiện do trình duyệt quản lý; có thể tạo hành vi không đúng dự kiến. Cũng không cần `visibility: hidden`/`display: none` để tự quản lý trạng thái nếu mục tiêu là dùng API native.

## 6. Focus, nhãn và khả năng tiếp cận

Một popover có thể mở/đóng đúng về mặt kỹ thuật nhưng vẫn khó dùng nếu đặt nội dung và tên điều khiển kém.

### 6.1. Nút có tên dễ hiểu

Chưa tốt:

~~~html
<button type="button" popovertarget="tip">?</button>
<div id="tip" popover>...</div>
~~~

Tên nút chỉ là dấu hỏi, không thể hiện mục đích. Tốt hơn:

~~~html
<button type="button" popovertarget="form-tip">
  Xem cách nhập mã bưu chính
</button>

<section id="form-tip" popover aria-labelledby="tip-heading">
  <h2 id="tip-heading">Hướng dẫn mã bưu chính</h2>
  <p>Nhập mã đúng với địa chỉ nhận tài liệu.</p>
  <button
    type="button"
    popovertarget="form-tip"
    popovertargetaction="hide">
    Đóng hướng dẫn
  </button>
</section>
~~~

Khi dùng nút chỉ có biểu tượng, phải cung cấp tên truy cập được có ý nghĩa, ví dụ `aria-label="Mở hướng dẫn mã bưu chính"`. Nhưng **văn bản hiển thị thường dễ hiểu hơn** cho người dùng nhìn thấy màn hình và người dùng điều khiển giọng nói.

### 6.2. Quan hệ native giữa nút và popover

Khi quan hệ được thiết lập bằng `popovertarget`, trình duyệt hiện đại có thể:

- Cập nhật thứ tự focus để những điều khiển bên trong popover **tiếp theo hợp lý** sau nút mở.
- Cung cấp trạng thái mở/đóng tương đương `aria-expanded` trên nút gọi.
- Công bố một quan hệ chi tiết tương đương `aria-details` trong trường hợp phù hợp.
- Trả focus về nút gọi khi đóng bằng cơ chế bàn phím nhất định như Escape.

**Không cần tự thêm `aria-expanded="false"` rồi quên cập nhật nó**: trạng thái viết cứng có thể mâu thuẫn với trạng thái thật. Đồng thời, `popovertarget` **không tự tạo** quan hệ `aria-controls` hoặc `aria-haspopup`. Đừng thêm `aria-haspopup="menu"` cho một popover hướng dẫn văn bản, vì nó không phải menu tương tác theo mô hình ARIA.

### 6.3. Popover không tự có vai trò dialog hoặc tooltip

~~~html
<div id="help-panel" popover>
  <h2>Hướng dẫn</h2>
  <p>Nội dung trợ giúp.</p>
</div>
~~~

Thuộc tính `popover` giúp hiển thị, nhưng `<div>` không trở thành hộp thoại `role="dialog"` có hành vi modal. Vai trò ngữ nghĩa phụ thuộc phần tử HTML và ARIA tác giả chọn.

Không thêm `role="menu"` chỉ vì vùng chứa một vài liên kết: menu ARIA mang theo mô hình bàn phím và vai trò con phức tạp. Với nhóm liên kết điều hướng thông thường, danh sách `<ul>` chứa `<a>` thường phù hợp và dễ dùng hơn.

Nếu cần một dialog thực sự, hãy cân nhắc `<dialog>` và mô hình điều khiển modal đúng mục đích. Nếu cần tooltip, phải kiểm tra thêm cách kích hoạt bàn phím, mô tả, khả năng đóng và thời gian hiển thị — `popover="hint"` một mình không giải quyết toàn bộ.

### 6.4. Chú ý nội dung chứa trường nhập

Nếu popover chứa input, button hoặc link:

- Kiểm tra người dùng Tab vào nội dung trong vùng theo thứ tự logic.
- Không đặt `tabindex` dương để cố sửa thứ tự focus theo cảm tính.
- Có nút đóng rõ ràng, đặc biệt với `manual`.
- Không cho popover biến mất vô tình trong lúc người dùng đang tương tác nếu hành vi đó làm mất dữ liệu; đánh giá xem một giao diện khác phù hợp hơn.
- Tránh đưa **thông báo lỗi quan trọng** chỉ vào popover dễ đóng; thông báo liên quan trường nên hiện tại nơi người dùng sửa được.

### 6.5. `autofocus` và quản lý focus

Có thể đặt `autofocus` trên một điều khiển cụ thể trong popover để trình duyệt cố gắng đưa focus tới đó khi mở trong những điều kiện phù hợp. Nhưng:

- Không tự đặt `autofocus` lên nhiều nơi.
- Không giả định mọi popover đều cần lấy focus khỏi nút mở.
- Việc mở **popover không tự tạo focus trap**; nếu nhiệm vụ cần buộc focus ở vùng đó, đây có thể là dấu hiệu bạn cần một **dialog modal**.
- Kiểm thử với bàn phím và trình đọc màn hình thực trên trình duyệt mục tiêu.

**Nguyên tắc:** dùng quan hệ HTML native trước, chỉ bổ sung mã focus khi đã có nhu cầu thực và hiểu tác động đối với người dùng công nghệ hỗ trợ.

## 7. Chọn `<details>`, Popover hay `<dialog>`?

Không phải mọi tương tác đóng/mở đều cần popover. HTML cung cấp nhiều mô hình với mục đích khác nhau.

| Mục tiêu | Công cụ nên cân nhắc | Nội dung xuất hiện ở đâu? | Tác động tương tác |
| --- | --- | --- | --- |
| Mở rộng một đoạn nội dung ngay trong dòng đọc | `<details>` với `<summary>` | Trong luồng trang, đẩy nội dung bên dưới theo bố cục. | Người dùng mở/đóng tại chỗ, không tạo lớp nổi. |
| Hiển thị trợ giúp/tùy chọn nhỏ không modal | Phần tử có `popover="auto"` và nút `popovertarget` | Trên **top layer**, có thể chồng lên nội dung trang. | Có light dismiss; không khóa tương tác bên ngoài. |
| Giữ một vùng thông báo nổi đến khi người dùng đóng | `popover="manual"` | Trên top layer. | Phải có cách đóng; không tự modal. |
| Yêu cầu người dùng xử lý một hộp thoại có tính modal | `<dialog>` được mở modal đúng cách | Trên top layer với hành vi modal. | Có thể làm phần ngoài không tương tác và quản lý focus theo mô hình modal. |
| Hiển thị thông tin thiết yếu liên tục | HTML thông thường: `<section>`, `<p>`, `<aside>` | Trong luồng trang. | Không cần mở, đọc được ngay. |

### 7.1. `<details>`: mở rộng nội dung nội tuyến

~~~html
<details>
  <summary>Đọc thêm về giá trị aria-describedby</summary>

  <p>
    Thuộc tính aria-describedby tham chiếu ID của văn bản
    mô tả để công nghệ hỗ trợ cung cấp thêm ngữ cảnh.
  </p>
</details>
~~~

Ví dụ này có tương tác đóng/mở **không cần JavaScript**, nhưng khác Popover API:

- `<summary>` là nhãn của vùng mở rộng.
- Nội dung chi tiết nằm trong **dòng bố cục của trang**, thường đẩy các phần sau xuống khi mở.
- `<details>` có thuộc tính `open` để phản ánh trạng thái mở, không dùng `popovertarget`.
- Không xuất hiện trên top layer theo cơ chế popover.

Khi trợ giúp là một đoạn kiến thức dài, cần luôn theo mạch đọc hoặc cần hoạt động rộng rãi cả trên trình duyệt cũ, `<details>` thường là giải pháp đơn giản và phù hợp.

### 7.2. `<dialog>`: một mục đích khác

~~~html
<dialog id="confirm-dialog" aria-labelledby="confirm-title">
  <h2 id="confirm-title">Xác nhận thao tác</h2>
  <p>Bạn muốn tiếp tục thao tác này?</p>

  <form method="dialog">
    <button value="cancel">Hủy</button>
    <button value="continue">Tiếp tục</button>
  </form>
</dialog>
~~~

Đoạn trên **chỉ khai báo dialog**, không tự mở. Cách mở modal bằng `showModal()` trong JavaScript là một phương án phổ biến; một số môi trường hỗ trợ lệnh khai báo `commandfor`/`command="show-modal"`. Dù dùng cách nào, cần kiểm tra đầy đủ hành vi modal, tiêu đề và focus.

**Không kết luận:** một `<div popover>` cộng `::backdrop` màu đen tương đương với hộp thoại modal. Popover không tự làm phần ngoài bị chặn và không tự giữ focus bên trong.

### 7.3. Chọn giải pháp theo nhiệm vụ

Hãy trả lời trước khi viết HTML:

1. Nội dung có **phải được đọc để hoàn thành tác vụ** không? Nếu có, cân nhắc hiển thị trực tiếp hoặc `<details>` với hướng dẫn rõ.
2. Nội dung có cần **nổi lên** trên phần còn lại không? Nếu có, popover có thể hợp lý.
3. Người dùng có được tiếp tục tương tác với trang bên ngoài khi vùng đang mở không? Nếu có, popover không modal là lựa chọn có thể phù hợp.
4. Có bắt buộc quyết định “Đồng ý/Hủy” trước khi sử dụng phần còn lại không? Khi ấy xem xét dialog modal theo đúng mô hình.
5. Môi trường mục tiêu hỗ trợ tính năng nào? Nếu tính năng mở rộng chưa được hỗ trợ, cung cấp phương án HTML dễ đọc và dễ thao tác.

## 8. Nhiều popover và popover lồng nhau

### 8.1. Hai popover `auto` độc lập

~~~html
<button type="button" popovertarget="first-tip">Mẹo 1</button>
<div id="first-tip" popover="auto">
  <p>Đặt tên các liên kết có nghĩa.</p>
</div>

<button type="button" popovertarget="second-tip">Mẹo 2</button>
<div id="second-tip" popover="auto">
  <p>Dùng nhãn rõ ràng cho các trường nhập.</p>
</div>
~~~

Trong tình huống thông thường, mở **Mẹo 2** sẽ đóng **Mẹo 1**. Đây là hành vi nhằm tránh tạo nhiều vùng nổi `auto` độc lập cùng che nội dung trang.

### 8.2. Popover lồng nhau có quan hệ phù hợp

~~~html
<button type="button" popovertarget="outer-help">
  Mở trợ giúp
</button>

<section id="outer-help" popover="auto" aria-label="Trợ giúp">
  <h2>Các mẹo nhanh</h2>
  <p>Chọn chủ đề bạn muốn xem.</p>

  <button type="button" popovertarget="inner-help">
    Chi tiết về nhãn
  </button>

  <section id="inner-help" popover="auto" aria-label="Về nhãn">
    <p>
      Mỗi điều khiển nhập liệu nên có tên truy cập được rõ ràng.
    </p>
    <button
      type="button"
      popovertarget="inner-help"
      popovertargetaction="hide">
      Đóng chi tiết
    </button>
  </section>

  <button
    type="button"
    popovertarget="outer-help"
    popovertargetaction="hide">
    Đóng trợ giúp
  </button>
</section>
~~~

Khi trình duyệt nhận biết quan hệ lồng nhau, popover `auto` bên trong có thể mở mà **không làm đóng popover cha**. Tuy nhiên, hành vi focus và trình tự đóng trở nên phức tạp hơn. Với người mới học, hãy hạn chế quá nhiều lớp nổi: thay bằng danh sách liên kết hoặc một vùng trợ giúp đầy đủ nếu không thật sự cần lồng.

### 8.3. Nhiều `manual` tồn tại đồng thời

Hai vùng `manual` độc lập có thể mở cùng lúc vì chúng không tự đóng nhau. Điều này có thể hợp lý với nhiều thẻ trạng thái nhỏ, nhưng cũng dễ làm màn hình chật và khó tìm nút đóng. Đừng lạm dụng `manual` để tạo các “cửa sổ” tự chế trên trang.

### 8.4. Điều khiển từ nơi khác trong cùng trang

Nút mở và popover không bắt buộc phải là phần tử kề nhau để hoạt động. Ví dụ:

~~~html
<header>
  <button type="button" popovertarget="site-quicklinks">
    Liên kết nhanh
  </button>
</header>

<main>
  <h1>Học HTML</h1>
  <p>Nội dung bài học.</p>
</main>

<nav id="site-quicklinks" popover aria-label="Liên kết nhanh">
  <ul>
    <li><a href="/noi-dung">Danh sách bài</a></li>
    <li><a href="/lien-he">Liên hệ</a></li>
  </ul>

  <button
    type="button"
    popovertarget="site-quicklinks"
    popovertargetaction="hide">
    Đóng liên kết nhanh
  </button>
</nav>
~~~

Dù có thể hoạt động, đặt popover quá xa invoker trong DOM có thể gây khó hiểu cho **thứ tự đọc của trình đọc màn hình**. Khi có thể, đặt nội dung popover **ngay sau nút mở**; với các phần như điều hướng toàn cục, hãy kiểm tra thứ tự đọc thực tế.

## 9. Ví dụ trang hoàn chỉnh: trợ giúp biểu mẫu bằng popover khai báo

Tình huống: trang đăng ký tài liệu học HTML có trường email. Người dùng có thể mở một **mẹo ngắn bằng popover** để hiểu cách chọn email, nhưng yêu cầu cốt lõi phải **hiển thị ngay trong trang** để biểu mẫu còn có ích khi popover không hoạt động.

**Giả định triển khai:** route `POST /dang-ky/nhan-tai-lieu` phải được backend cung cấp và xác thực dữ liệu. Popover mở/đóng thuần HTML, nhưng **không tự lưu đăng ký**.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký nhận tài liệu HTML</title>
    <link rel="stylesheet" href="/assets/form-help.css">
  </head>

  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Thư viện học Web</a></p>

      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/html">Bài học HTML</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
        </ul>
      </nav>
    </header>

    <main id="main-content">
      <h1>Đăng ký nhận tài liệu HTML</h1>
      <p>
        Hãy nhập email bạn đang sử dụng để nhận tài liệu.
        Các trường bắt buộc được ghi rõ bằng chữ.
      </p>

      <form action="/dang-ky/nhan-tai-lieu" method="post">
        <div>
          <label for="reader-name">Họ và tên (bắt buộc)</label>
          <input
            id="reader-name"
            name="full_name"
            type="text"
            autocomplete="name"
            required>
        </div>

        <div>
          <label for="reader-email">Email nhận tài liệu (bắt buộc)</label>
          <p id="reader-email-hint">
            Địa chỉ email cần đúng định dạng và bạn có thể nhận thư.
          </p>

          <input
            id="reader-email"
            name="email"
            type="email"
            autocomplete="email"
            aria-describedby="reader-email-hint"
            required>
        </div>

        <div>
          <button
            type="button"
            popovertarget="email-popover"
            popovertargetaction="show">
            Xem mẹo chọn email
          </button>

          <section
            id="email-popover"
            popover="auto"
            aria-labelledby="email-popover-title">
            <h2 id="email-popover-title">
              Mẹo dùng email nhận tài liệu
            </h2>

            <p>
              Kiểm tra địa chỉ trước khi gửi.
              Tránh nhập email của người khác.
            </p>

            <button
              type="button"
              popovertarget="email-popover"
              popovertargetaction="hide">
              Đóng mẹo
            </button>
          </section>

          <p>
            <a href="#email-guide">
              Đọc hướng dẫn đầy đủ ở dưới
            </a>
          </p>
        </div>

        <button type="submit">Gửi đăng ký</button>
      </form>

      <section id="email-guide" aria-labelledby="email-guide-title">
        <h2 id="email-guide-title">Hướng dẫn chọn email</h2>
        <p>
          Dùng email của bạn và kiểm tra cách viết.
          Nếu đăng ký chưa thành công, hệ thống cần
          trả thông báo lỗi và cách sửa rõ ràng.
        </p>
      </section>

      <p>
        Bạn cũng có thể
        <a href="/tai-lieu/html">
          đọc tài liệu HTML trực tuyến
        </a>
        mà không cần đăng ký.
      </p>
    </main>

    <footer>
      <p>Ví dụ về tương tác khai báo trong HTML.</p>
    </footer>
  </body>
</html>
~~~

### 9.1. Phân tích từng lớp

**HTML nền tảng:**

- `<h1>`, `<label>`, `<input>` và `<form>` giữ cấu trúc đăng ký rõ ràng.
- Lời nhắc về email quan trọng nằm **ngoài popover** và được nối với input bằng `aria-describedby`.
- Nút “Xem mẹo chọn email” có `type="button"`, không làm submit form.
- Popover `auto` có tiêu đề riêng, nội dung ngắn và nút đóng.
- Liên kết tới `#email-guide` luôn hiện trong HTML, là **phương án đọc trực tiếp**.
- Nút “Gửi đăng ký” có `type="submit"`, gửi theo route backend ngay cả khi JS bị chặn.

**Nếu Popover API được hỗ trợ:**

- Trình duyệt mở `email-popover` trong top layer khi người dùng nhấn nút.
- Nút đóng, bấm bên ngoài hoặc Escape có thể đóng tùy cơ chế và trạng thái `auto`.
- Không cần script để mở hoặc đóng.

**Nếu browser không hỗ trợ Popover API:**

- Thuộc tính `popover` và `popovertarget` có thể bị bỏ qua.
- Nút mở popover có thể **không làm gì**; đừng hứa nó luôn hoạt động.
- Vùng `<section id="email-popover">` có thể được hiển thị như **nội dung HTML thông thường**.
- Người dùng vẫn có **hướng dẫn ngay ở trường**, liên kết tới `#email-guide` và biểu mẫu cơ bản.

Vì vậy, với yêu cầu quan trọng, **không được chỉ đặt hướng dẫn trong một popover ẩn** mà không có cách đọc khác. Nếu cần tương tác mở/đóng hoạt động rộng hơn trong HTML không JS, chọn `<details>` thay vì dựa vào popover.

### 9.2. CSS trang trí bổ sung

~~~css
body {
  max-width: 72rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

main {
  max-width: 42rem;
}

form > div {
  margin-block: 1rem;
}

label {
  display: block;
  font-weight: 600;
}

input,
button {
  font: inherit;
}

[popover] {
  max-width: min(90vw, 28rem);
  max-height: 80vh;
  overflow: auto;
  padding: 1rem;
  border: 1px solid #777;
  border-radius: 0.5rem;
  background: Canvas;
  color: CanvasText;
}

[popover]::backdrop {
  background: rgb(0 0 0 / 0.08);
}

a:focus-visible,
button:focus-visible,
input:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

CSS trên không đặt `display: none` cho popover, vì để **trình duyệt quản lý trạng thái ẩn/hiện**. Khi CSS lỗi, nội dung và nút HTML vẫn tồn tại; UA hỗ trợ popover vẫn áp cơ chế ẩn/hiện gốc của nó.

Đây là ví dụ CSS thông thường, không định vị popover sát nút mở. Nếu thiết kế yêu cầu neo popover vào vị trí invoker, có thể tìm hiểu **CSS Anchor Positioning** và quan hệ neo ngầm tạo bởi `popovertarget`, nhưng cần kiểm tra hỗ trợ và có cách hiển thị hợp lý khi tính năng CSS ấy không khả dụng.

## 10. Không JavaScript không có nghĩa là không cần dự phòng

### 10.1. Những điều đã được trình duyệt đảm nhiệm

Khi hỗ trợ Popover API, HTML thuần có thể:

- Ẩn popover trước khi mở.
- Mở/đóng theo nút `popovertarget`.
- Xử lý `toggle`/`show`/`hide`.
- Đặt nội dung vào top layer.
- Thực hiện light dismiss cho `auto`.
- Hỗ trợ quan hệ focus và một số ngữ nghĩa tiếp cận giữa invoker và vùng popover.

Đây là **các hành vi native**, không phụ thuộc việc website tải được một file JavaScript ngoài.

### 10.2. Những điều HTML popover không tự đảm bảo

- Nội dung đã được đặt tên đúng, có hướng dẫn đầy đủ, dễ đọc.
- Một menu ARIA phức tạp có điều khiển bằng phím mũi tên.
- Một dialog modal với focus trap.
- Hiển thị trợ giúp thiết yếu khi Popover API không hỗ trợ.
- Định vị sát nút theo mọi kiểu bố cục.
- Thông báo lỗi từ server sau khi gửi form.
- Đồng bộ dữ liệu bất kỳ giữa các điều khiển trong popover.
- Đóng popover `manual` sau một khoảng thời gian định sẵn.

Nếu sản phẩm cần các tính năng này, phải thiết kế thêm bằng HTML phù hợp, CSS/JavaScript có kiểm soát và backend tùy tác vụ.

### 10.3. Chọn phương án dự phòng đúng nhu cầu

| Nhu cầu | Phương án khi popover không hoạt động |
| --- | --- |
| Hướng dẫn nhập một trường bắt buộc | Đặt mô tả ngay dưới nhãn và liên kết bằng `aria-describedby`. |
| Đọc một đoạn hướng dẫn dài | Dùng `<details>` hoặc liên kết `href="#section"` tới nội dung trong trang. |
| Điều hướng tới các trang khác | Cung cấp danh sách liên kết bình thường bên ngoài popover, hoặc có trang điều hướng rõ ràng. |
| Xem giá trị cần xác nhận | Hiển thị trực tiếp trong HTML; không khóa trong vùng nổi. |
| Hoàn thành quy trình nhiều bước | Dùng form `action`/`method` và phản hồi backend, không phụ thuộc sự kiện JS của popover. |
| Nội dung trạng thái quan trọng | Đưa kết quả vào dòng đọc của trang, có tiêu đề/trạng thái rõ. |

### 10.4. Kiểm tra hỗ trợ bằng JS chỉ để chẩn đoán

Đoạn JS sau **không bắt buộc** để popover khai báo hoạt động:

~~~js
const supportsPopover =
  "popover" in HTMLElement.prototype;

console.log("Hỗ trợ Popover API:", supportsPopover);
~~~

Nếu trình duyệt cũ không hỗ trợ, ứng dụng có thể **ẩn nút không hoạt động qua một enhancement JS hợp lý** hoặc chọn giải pháp khác. Tuy nhiên, đừng ẩn luôn cả đường đọc nội dung quan trọng khi JavaScript thất bại. Nếu không có JS, mẫu HTML của mục 9 vẫn có lời hướng dẫn và liên kết nội bộ để người dùng tiếp tục.

## 11. JavaScript chỉ là lớp tăng cường tùy chọn

Lợi ích của Popover API là **không cần JavaScript để mở/đóng** trong trình duyệt hỗ trợ. Khi thật sự cần, JavaScript có thể quan sát sự kiện hoặc điều khiển trạng thái.

### 11.1. Theo dõi mở/đóng bằng sự kiện `toggle`

~~~html
<button type="button" popovertarget="js-observe">
  Xem ghi chú
</button>

<div id="js-observe" popover>
  <p>Ghi chú về HTML có ngữ nghĩa.</p>
</div>

<script>
  const popover = document.getElementById("js-observe");

  popover.addEventListener("toggle", (event) => {
    console.log(
      "Trạng thái trước:", event.oldState,
      "Trạng thái sau:", event.newState
    );
  });
</script>
~~~

Nếu script lỗi hoặc bị chặn, **nút vẫn hoạt động** vì `popovertarget` đã khai báo quan hệ. Đoạn JS chỉ ghi thông tin, không tự thực hiện `showPopover()` hoặc `hidePopover()`.

### 11.2. Điều khiển qua API khi có nhu cầu thực

~~~js
const panel = document.getElementById("js-observe");

if (panel && "showPopover" in panel) {
  // Mở một popover đang ẩn.
  // Chỉ gọi khi trạng thái và tình huống thật cho phép.
  if (!panel.matches(":popover-open")) {
    panel.showPopover();
  }
}
~~~

Cũng có `hidePopover()` và `togglePopover()`. Tuy nhiên, **không cần dùng chúng chỉ để thay thế một nút khai báo**. Lệnh sai trạng thái/ngữ cảnh có thể phát sinh lỗi; khi có logic JS phức tạp, cần kiểm tra đúng phần tử, tính hợp lệ, tình huống đang ẩn/đang mở và môi trường hỗ trợ.

### 11.3. Không chuyển một mẫu native tốt thành phụ thuộc JS

Ví dụ không nên dùng làm phương án duy nhất:

~~~html
<button type="button" onclick="openHelp()">
  Mở hướng dẫn
</button>
<div id="help-unsafe" hidden>
  Nội dung hướng dẫn.
</div>
~~~

Nếu `openHelp()` chưa được tải, nút không làm gì. Nếu chỉ cần một vùng popover tạm thời, dùng `popover` + `popovertarget`. Nếu cần mở rộng nội tuyến, dùng `<details>`. Đừng tự tạo hành vi JS khi HTML gốc đã đáp ứng yêu cầu.

## 12. Kiểm tra trong DevTools, bằng bàn phím và khi tài nguyên lỗi

### 12.1. Kiểm tra cú pháp và DOM

1. Mở trang với ví dụ popover.
2. Trong DevTools → Elements, tìm nút điều khiển.
3. Xác nhận `popovertarget` trùng **chính xác** `id` của phần tử mục tiêu.
4. Kiểm tra mục tiêu **thực sự có thuộc tính `popover`**.
5. Mở popover rồi kiểm tra trạng thái hiển thị và vị trí của nó.
6. Kiểm tra phần tử nằm trong **top layer** ở các công cụ trình duyệt hỗ trợ xem lớp này.
7. Nếu một vùng không mở, kiểm tra ID trùng, target ở cây khác hoặc lỗi cấu trúc HTML.

Dùng Console (chỉ hỗ trợ kiểm thử):

~~~js
const trigger = document.querySelector(
  '[popovertarget="email-popover"]'
);
const target = document.getElementById("email-popover");

console.log("Nút:", trigger);
console.log("Popover:", target);
console.log("Trạng thái khai báo:", target?.getAttribute("popover"));

if ("popover" in HTMLElement.prototype && target) {
  console.log("Đang mở?", target.matches(":popover-open"));
  console.log("Chế độ:", target.popover);
}
~~~

Nếu `target` là `null`, kiểm tra `id`. Nếu `target` có nhưng thiếu `popover`, nút không điều khiển đúng một popover theo mô hình khai báo.

### 12.2. Kiểm tra tương tác thật

- **Chuột/chạm:** nhấn nút mở; nhấn lại; bấm ngoài vùng `auto`.
- **Bàn phím:** dùng Tab đến nút, nhấn Enter/Space, Tab vào nội dung, thử Escape với `auto`.
- **Manual:** thử bấm ngoài và Escape để xác nhận **không tự đóng**; nút “Đóng” phải dùng được.
- **Focus:** khi mở, người dùng tìm thấy điều khiển trong vùng theo thứ tự hợp lý? Khi đóng, họ có tiếp tục thao tác ở vị trí dự đoán được?
- **Trình đọc màn hình:** tên nút, tiêu đề vùng, trạng thái mở/đóng và các liên kết có được công bố rõ không?
- **Màn hình nhỏ:** vùng có tràn ra ngoài màn hình, che nút đóng hoặc cần cuộn quá nhiều không?

### 12.3. Tình huống lỗi

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Nhấn nút không mở gì | `popovertarget` sai ID; phần tử đích không có `popover`; browser không hỗ trợ. | So ID, kiểm tra hỗ trợ, luôn có đường đọc nội dung khác. |
| Nhấn nút trợ giúp trong form lại gửi form | Nút không ghi `type="button"`. | Viết rõ loại nút trên mọi nút không gửi form. |
| Không đóng bằng cách bấm ngoài | `popover="manual"`, không phải `auto`. | Nếu muốn light dismiss, chọn `auto`; với manual cần nút đóng. |
| Escape không đóng | Manual hoặc môi trường/thiết kế khác dự kiến. | Kiểm tra trạng thái và cung cấp nút đóng. |
| Hai popover tự đóng nhau | Hai `auto` độc lập. | Cân nhắc có cần hai vùng cùng mở, nesting hợp lệ hoặc manual không. |
| Popover hiện ở giữa màn hình, không sát nút | Đây không phải lỗi chức năng; CSS chưa định vị theo yêu cầu. | Dùng CSS thích hợp; cân nhắc CSS Anchor Positioning và hỗ trợ. |
| Vùng nổi có nền mờ nhưng vẫn bấm được ngoài | `::backdrop` chỉ trang trí; popover không modal. | Dùng dialog modal nếu cần chặn tương tác trang ngoài. |
| Người dùng không tìm thấy nội dung | Nút đặt tên mơ hồ hoặc phần quan trọng bị giấu. | Đặt nhãn rõ, nội dung chính ngoài popover, liên kết dự phòng. |
| CSS không tải | Popover có thể còn hành vi native nhưng mất trang trí. | Giữ HTML đúng, không giấu thông tin quan trọng chỉ trong CSS. |
| JS không tải | Popover khai báo vẫn mở/đóng trên browser hỗ trợ. | Không dựa vào JS để tạo nội dung hoặc thực hiện hành vi cơ bản. |
| Browser thiếu Popover API | Nút có thể trơ và nội dung popover có thể hiển thị như HTML thường. | Dùng `<details>` hoặc nội dung/liên kết thường cho đường dự phòng. |

### 12.4. Kiểm tra “không có JavaScript” đúng cách

1. Tắt JavaScript trong DevTools của trình duyệt, sau đó **tải lại trang**.
2. Nhấn nút `popovertarget`, xác nhận `auto` vẫn mở/đóng trong browser hỗ trợ.
3. Kiểm tra biểu mẫu vẫn có thể gửi bằng `<button type="submit">`.
4. Xác nhận liên kết trợ giúp cố định nằm ngoài vùng popover.
5. Chặn CSS ngoài, tải lại; đọc trang và thử tương tác.
6. Nếu có trình duyệt chưa hỗ trợ, thử thêm; **đừng chỉ dựa trên một browser** rồi kết luận tương thích mọi môi trường.

## 13. Các lỗi tác giả thường gặp

**Lỗi 1 — Tạo thẻ `<popover>`.** HTML dùng **thuộc tính `popover`**, không phải phần tử có tên đó.

**Lỗi 2 — Quên `id` hoặc viết `popovertarget` khác ID mục tiêu.** Nút không tìm đúng vùng.

**Lỗi 3 — Dùng một `<div onclick>` thay nút.** Không có khả năng bàn phím và ngữ nghĩa nút mặc định; ưu tiên `<button>`.

**Lỗi 4 — Nhầm `popover=""` là tắt popover.** Giá trị rỗng có nghĩa **auto**.

**Lỗi 5 — Dùng `popover="false"` để tắt.** Giá trị không hợp lệ rơi vào trạng thái mặc định **manual**, không phải tắt tính năng.

**Lỗi 6 — Bỏ `type="button"` trên nút trong form.** Có nguy cơ kích hoạt submit thay vì chỉ mở trợ giúp.

**Lỗi 7 — Chọn `manual` nhưng không có nút đóng.** Vì không light dismiss, người dùng có thể không tìm được cách đóng bằng bàn phím.

**Lỗi 8 — Coi popover tự là dialog modal.** Nó không khóa nền và không tạo focus trap; dùng công cụ phù hợp nếu tác vụ yêu cầu modal.

**Lỗi 9 — Coi CSS `::backdrop` là cơ chế bảo mật hoặc khóa tương tác.** Nó chỉ tạo kiểu phần nền, không quyết định quyền tương tác.

**Lỗi 10 — Thêm `role="menu"` tùy tiện.** Một popover chứa liên kết không tự đáp ứng mô hình bàn phím của menu ARIA; dùng ngữ nghĩa danh sách/liên kết bình thường khi phù hợp.

**Lỗi 11 — Chỉ hiện nội dung quan trọng trong popover.** Khi browser cũ không hỗ trợ, khi người dùng bỏ qua nút hoặc đang dùng công nghệ hỗ trợ, họ có thể không tiếp cận được; cần nội dung hoặc đường dự phòng trong trang.

**Lỗi 12 — Tự thêm `aria-expanded` tĩnh mà không cập nhật.** Trạng thái do trình duyệt cung cấp qua `popovertarget` có thể bị xung đột với giá trị tác giả viết cứng.

**Lỗi 13 — Mở nhiều popover độc lập rồi tưởng chúng luôn cùng tồn tại.** `auto` thường đóng popover `auto` khác; nếu muốn hai vùng cùng mở, phải thiết kế lại mối quan hệ/trạng thái.

**Lỗi 14 — Dựa vào định vị ngầm sát nút.** Top layer không có nghĩa popover tự nằm đúng ngay dưới nút; CSS trình bày cần được kiểm tra.

**Lỗi 15 — Dùng popover dài như cả một trang biểu mẫu.** Người dùng khó thao tác, dễ mất ngữ cảnh; có thể cần trang riêng, `<details>` hoặc dialog đúng mục đích.

**Lỗi 16 — Chỉ kiểm tra bằng chuột ở một browser.** Cần thử Tab, Enter, Escape, trình đọc màn hình, CSS/JS bị chặn và màn hình nhỏ.

## 14. Thực hành

### Bài 1 — Popover ngắn thuần HTML

Tạo một trang với:

1. `<h1>` có nội dung “Ôn tập HTML”.
2. Nút “Xem mẹo viết tiêu đề” dùng `type="button"` và `popovertarget`.
3. Vùng `<section>` có `id` trùng, `popover="auto"`, `<h2>` và đoạn giải thích.
4. Nút “Đóng mẹo” bên trong dùng `popovertargetaction="hide"`.
5. Không JavaScript.

Kiểm tra nút mở và Escape. Tại sao nên đặt vùng popover ngay sau nút?

### Bài 2 — Điền đúng ba hành động

Cho đoạn HTML:

~~~html
<button type="button" popovertarget="note">Nút A</button>
<button
  type="button"
  popovertarget="note"
  popovertargetaction="show">Nút B</button>
<button
  type="button"
  popovertarget="note"
  popovertargetaction="hide">Nút C</button>

<div id="note" popover>
  <p>Ghi chú bài học.</p>
</div>
~~~

Hãy giải thích khi popover đang **ẩn** và khi **hiện**, nhấn A/B/C sẽ có kết quả gì. Vì sao nút A không ghi `popovertargetaction` mà vẫn hoạt động?

### Bài 3 — Phân biệt `auto`, `manual` và `hint`

Hãy xác định:

1. Chế độ nào thường đóng khi bấm ngoài?
2. Chế độ nào không tự đóng bởi close request như Escape?
3. Chế độ nào không tự đóng các popover `auto` khi hiển thị?
4. Chế độ nào phù hợp nhất cho trợ giúp ngắn mở bằng nút?
5. Khi cần giữ một vùng mở cho đến khi người dùng chủ động đóng, cần chú ý điều gì?

Thêm giải thích vì sao không nên chọn manual chỉ vì nghĩ nó “an toàn hơn”.

### Bài 4 — Sửa lỗi trong biểu mẫu

Đoạn HTML sau có vấn đề:

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <button popovertarget="help-panel">?</button>

  <div id="help-other" popover="manual">
    <p>Nhập email bạn có thể nhận thư.</p>
  </div>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Hãy chỉ ra ít nhất bốn vấn đề và sửa theo một phương án không cần JS. Nếu dùng manual, điều kiện bổ sung nào để người dùng đóng vùng dễ dàng?

### Bài 5 — Chọn công cụ phù hợp

Với mỗi yêu cầu, chọn `<details>`, popover `auto`, popover `manual`, `<dialog>` modal hoặc HTML hiển thị liên tục:

1. Một giải thích dài nằm ngay sau thuật ngữ.
2. Một mẹo nhập liệu ngắn khi người dùng bấm “Xem mẹo”.
3. Cảnh báo xác nhận trước thao tác nguy hiểm mà người dùng phải xử lý.
4. Một đoạn điều khoản bắt buộc người dùng phải biết trước khi nộp đơn.
5. Một thông báo trạng thái ngắn muốn giữ hiển thị tới khi người dùng đóng.

Giải thích lựa chọn theo hành vi, không chỉ vì giao diện nhìn giống nhau.

### Bài 6 — Kiểm thử khả năng tiếp cận và dự phòng

Dùng ví dụ mục 9:

1. Tắt JavaScript, tải lại.
2. Dùng Tab đến nút mở và dùng Enter hoặc Space.
3. Tab đến nút “Đóng mẹo”.
4. Dùng Escape với popover `auto`.
5. Tắt CSS, đọc lại yêu cầu email.
6. Thử liên kết “Đọc hướng dẫn đầy đủ ở dưới”.
7. Nếu có trình duyệt không hỗ trợ, kiểm tra nội dung và link dự phòng.
8. Xác nhận nút “Xem mẹo” **không gửi form**, nhưng nút “Gửi đăng ký” có gửi.

Viết lại kết quả thực tế theo trình duyệt bạn kiểm tra, không ghi “mọi browser đều giống nhau”.

### Bài 7 — Nhiều vùng nổi

Viết một ví dụ có hai popover `auto` độc lập. Kiểm tra khi đang mở A mà người dùng mở B. Sau đó thử một popover `auto` lồng bên trong A. Nhận xét khác biệt về thứ tự đóng, focus và độ phức tạp.

### Bài 8 — Tự dựng trang chịu lỗi

Thiết kế một trang tư vấn chọn định dạng tài liệu học tập:

- Có thông tin bắt buộc hiển thị trực tiếp, chẳng hạn “Chọn PDF hoặc HTML”.
- Có popover để xem mẹo ngắn.
- Có `<form method="get" action="/tai-lieu/tim-kiem">` với `name="format"` và nút submit thật.
- Có liên kết HTML trực tiếp tới hướng dẫn đầy đủ.
- Không dựa vào JS; nếu muốn cải thiện kiểu trình bày, thêm CSS `:popover-open` và `::backdrop`.
- Thử xem nội dung còn dùng được khi trình duyệt không hỗ trợ popover.

## 15. Gợi ý tự đối chiếu

<details>
<summary>Mở gợi ý và đáp án tham khảo</summary>

**Bài 1 — Một phương án:**

~~~html
<h1>Ôn tập HTML</h1>

<button type="button" popovertarget="heading-tip">
  Xem mẹo viết tiêu đề
</button>

<section id="heading-tip" popover="auto" aria-labelledby="heading-title">
  <h2 id="heading-title">Mẹo tiêu đề</h2>
  <p>
    Chọn cấp tiêu đề theo cấu trúc nội dung,
    không chỉ theo cỡ chữ muốn hiển thị.
  </p>

  <button
    type="button"
    popovertarget="heading-tip"
    popovertargetaction="hide">
    Đóng mẹo
  </button>
</section>
~~~

Đặt popover ngay sau invoker giúp thứ tự đọc màn hình dễ theo dõi. Nút có `type="button"` để không nhầm với submit trong form.

**Bài 2:** Nút A mặc định `toggle`: đang ẩn thì mở, đang hiện thì đóng. B chỉ `show`: ẩn thì mở, đã mở không thay đổi. C chỉ `hide`: hiện thì đóng, đã ẩn không thay đổi.

**Bài 3:** `auto` và `hint` có light dismiss; `manual` không phản ứng với close request thông thường. `hint` thường không đóng `auto`. Trợ giúp mở bằng nút cơ bản nên dùng `auto`. Nếu chọn manual, phải có nút đóng dùng được và xem xét khả năng người dùng bị kẹt trong giao diện.

**Bài 4:** Sai `id` (`help-panel` không trùng `help-other`); nút `?` đặt tên mơ hồ; nút mở không có `type="button"`; `manual` không có nút đóng; hướng dẫn quan trọng thiếu văn bản dễ đọc liên tục. Sửa bằng một `id` thống nhất, nhãn đầy đủ, `type="button"`, popover `auto` hoặc manual có nút hide và thêm hướng dẫn bên cạnh trường email.

**Bài 5:** (1) `<details>`; (2) `auto`; (3) modal dialog đúng chức năng; (4) HTML hiển thị liên tục; (5) có thể dùng `manual` nếu có nút đóng rõ ràng, nhưng cân nhắc trình bày nội tuyến hoặc trạng thái thường trực tùy mức quan trọng.

**Bài 6:** Trong trình duyệt hỗ trợ, nút mở/đóng native vẫn dùng được khi không có JS; khi không hỗ trợ, liên kết hướng dẫn và nội dung cốt lõi vẫn phải đọc được. Nút mở có `type=button` không submit; nút gửi thực dùng `type=submit`.

**Bài 7:** Hai `auto` độc lập thường đóng nhau khi mở cái mới, trong khi popover lồng nhau đúng quan hệ có thể cùng hiển thị. Kiểm tra thực tế focus và Escape; tránh dùng quá nhiều lớp nếu không cần.

**Bài 8 — Khung HTML rút gọn:**

~~~html
<main>
  <h1>Tìm tài liệu học tập</h1>
  <p>Chọn PDF hoặc HTML để lọc tài liệu.</p>

  <form action="/tai-lieu/tim-kiem" method="get">
    <label for="format">Định dạng</label>
    <select id="format" name="format">
      <option value="pdf">PDF</option>
      <option value="html">HTML</option>
    </select>

    <button type="button" popovertarget="format-tip">
      Xem mẹo chọn định dạng
    </button>
    <div id="format-tip" popover>
      <p>PDF phù hợp in; HTML thường thuận tiện để đọc trên web.</p>
      <button
        type="button"
        popovertarget="format-tip"
        popovertargetaction="hide">
        Đóng mẹo
      </button>
    </div>

    <button type="submit">Tìm tài liệu</button>
  </form>

  <p><a href="/tai-lieu/huong-dan">Đọc hướng dẫn đầy đủ</a></p>
</main>
~~~

Cần backend xử lý `GET /tai-lieu/tim-kiem`. Đường dẫn `/tai-lieu/huong-dan` phải tồn tại trong hệ thống thực.

</details>

## Ghi nhớ

- Popover API giúp **mở/đóng nội dung nổi theo khai báo** bằng `popover` trên phần tử và `popovertarget` trên nút, không cần JavaScript trong trình duyệt hỗ trợ.
- `popovertarget` phải trỏ tới `id` duy nhất của popover **trong cùng cây DOM**; `popovertargetaction` nhận `toggle`, `show`, `hide`; mặc định là `toggle`.
- `popover` hoặc `popover=""` tương đương **`auto`**; `manual` không light dismiss và cần cách đóng rõ ràng; `hint` phục vụ gợi ý và cần cân nhắc hỗ trợ.
- Popover xuất hiện trên **top layer**, nhưng **không phải modal**, không tự khóa trang nền hay tạo focus trap.
- Khi tạo nút bên trong biểu mẫu, ghi `type="button"` cho nút mở/đóng; giữ `type="submit"` cho nút gửi dữ liệu.
- `popovertarget` hỗ trợ quan hệ focus và trạng thái mở/đóng tiếp cận được; **không tự biến một `div` thành dialog/menu/tooltip**.
- `<details>` phù hợp nội dung mở rộng trong luồng; `<dialog>` modal phù hợp khi cần quyết định bắt buộc trước khi tiếp tục.
- Đừng đặt **nội dung thiết yếu** chỉ trong popover. Giữ mô tả, hướng dẫn và liên kết dự phòng ở HTML để trang còn dùng được khi Popover API hoặc tài nguyên khác không có.
- Thử cả chuột, bàn phím, Escape, trình đọc màn hình, CSS/JS bị chặn và browser không hỗ trợ. Chức năng native chỉ là nền tảng; chất lượng nội dung và khả năng tiếp cận vẫn thuộc trách nhiệm tác giả.

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — The popover attribute](https://html.spec.whatwg.org/multipage/popover.html)
- [WHATWG HTML Living Standard — Popover target attributes](https://html.spec.whatwg.org/multipage/popover.html#the-popover-target-attributes)
- [MDN — Using the Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using)
- [MDN — popover global HTML attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/popover)
- [MDN — Popover API overview](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API)
- [MDN — popovertarget](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button#popovertarget)
- [MDN — popovertargetaction](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button#popovertargetaction)
- [MDN — CSS :popover-open](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/:popover-open)
- [MDN — details: The Details disclosure element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details)
- [MDN — dialog: The Dialog element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog)
- [W3C WAI — Developing for Web Accessibility](https://www.w3.org/WAI/tips/developing/)


