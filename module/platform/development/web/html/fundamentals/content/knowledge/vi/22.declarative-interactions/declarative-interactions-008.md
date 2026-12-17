# Phân biệt popover auto, manual và hint qua cách mở, đóng và chuyển focus

Một giao diện học HTML có thể cần **mở bảng tùy chọn**, **giữ thông báo trên màn hình**, hoặc **hiển thị lời gợi ý khi người dùng di chuột/đưa focus vào một nút**. Cả ba nội dung đều có thể nằm trong một lớp nổi (*popover*), nhưng hành vi mong muốn rất khác nhau:

- Bảng tùy chọn nên **đóng khi người dùng bấm ra ngoài hoặc nhấn Escape**.
- Thông báo được người dùng chủ động ghim lại nên **không tự biến mất khi bấm ra ngoài**.
- Lời gợi ý thoáng qua nên **không làm đóng bảng tùy chọn đang mở**.

HTML cung cấp thuộc tính `popover` với ba trạng thái **`auto`, `manual` và `hint`** để phân biệt các nhu cầu ấy. Ngoài chuyện hiển thị, bạn còn phải hiểu **cách mở/đóng**, **light dismiss**, **thứ tự focus khi dùng bàn phím**, **focus trở lại đâu** và cách giao diện hoạt động khi JavaScript hoặc CSS không tải.

Bài thuộc chương **Tương tác khai báo** trong module **WEB_HTML**. Mục tiêu là xây dựng HTML đúng ngữ nghĩa, dễ tiếp cận và hiểu cách trình duyệt phân tích DOM, quản lý lớp nổi, tương tác và tải tài nguyên. Đây là bài về **hành vi gốc của popover**; không phải hướng dẫn xây dựng một hộp thoại modal hoặc menu ARIA phức tạp từ đầu.

Sau bài học, bạn có thể:

1. So sánh `auto`, `manual` và `hint` theo **cách kích hoạt, light dismiss, nút đóng, Escape, tương tác với popover khác và focus**.
2. Viết các nút khai báo dùng `popovertarget`/`popovertargetaction` để mở, đóng và chuyển trạng thái.
3. Giải thích khi nào trình duyệt tự sắp xếp thứ tự Tab, khi nào cần `autofocus` và khi nào không nên chuyển focus.
4. Tạo `hint` không làm mất một `auto` đang hiển thị, đồng thời cung cấp cách tiếp cận bằng bàn phím.
5. Nhận biết giới hạn hỗ trợ của `hint` và có nội dung thay thế khi browser hoặc script không hỗ trợ.
6. Kiểm tra sự kiện `beforetoggle`/`toggle`, bộ chọn `:popover-open`, API JavaScript và các lỗi thường gặp.
7. Lựa chọn đúng giữa popover, `<dialog>` modal và nội dung tĩnh khi thiết kế luồng thực tế.

## 1. Popover là gì? Nó không tự là modal hay tooltip

`popover` là **thuộc tính toàn cục của HTML** có thể đặt trên nhiều phần tử. Khi được kích hoạt, phần tử được đưa lên **top layer** để hiển thị nổi phía trên nội dung trang, thay vì bị giới hạn bởi những khung `overflow` thông thường.

~~~html
<button type="button" popovertarget="basic-note">
  Xem hướng dẫn
</button>

<div id="basic-note" popover="auto">
  <p>Đặt tiêu đề tài liệu trong phần head.</p>
</div>
~~~

Ở ví dụ:

- Nút **mở/đóng** lớp nổi nhờ `popovertarget="basic-note"`.
- `id="basic-note"` nhận diện đúng phần tử đích trong DOM.
- `popover="auto"` quy định hành vi của lớp nổi.
- Trình duyệt quản lý trạng thái **đang mở/đang đóng** mà không cần JavaScript xử lý `display: none` bằng tay.

Lưu ý: ví dụ trên không yêu cầu CSS để mở/đóng. Bạn có thể thêm kiểu dáng sau, nhưng không được coi CSS là nơi lưu trạng thái nghiệp vụ.

### Khi đóng, popover vẫn còn trong DOM

Một popover chưa mở thường bị trình duyệt ẩn khỏi hiển thị; khi mở, nó hiện trong top layer. Việc đóng **không xóa phần tử khỏi DOM** và không tự xóa nội dung của nó. Nếu JavaScript đã đặt văn bản hoặc giá trị biểu mẫu bên trong, chúng vẫn tồn tại cho tới khi bạn chủ động thay đổi hoặc trang được tải lại.

Vì vậy, **trạng thái hiển thị ≠ trạng thái dữ liệu**. Đóng popup không có nghĩa bỏ đăng ký, hoàn tác các thay đổi hay xóa các lựa chọn trước đó.

### Ba hiểu nhầm cần tránh ngay từ đầu

| Hiểu nhầm | Sự thật |
| --- | --- |
| “`popover` luôn là hộp thoại modal.” | Popover thông thường **không khóa tương tác với phần còn lại của trang**, không tự làm nền inert và không tự bẫy focus. |
| “`popover="hint"` tự hiển thị khi hover.” | Kiểu `hint` mô tả hành vi **khi đã được mở**, còn sự kiện mở do mã JS hoặc cơ chế khai báo tương ứng phải thực hiện. |
| “Có `popover` là công nghệ hỗ trợ tự hiểu đây là `role="menu"`/`role="tooltip"`.” | Thuộc tính không tự cấp vai trò widget chuyên biệt; tác giả phải chọn nội dung, HTML/ARIA và tương tác phù hợp. |

## 2. Bảng so sánh tổng quát ba kiểu

| Câu hỏi | `popover="auto"` | `popover="manual"` | `popover="hint"` |
| --- | --- | --- | --- |
| Mục đích thường gặp | Tùy chọn, bảng trợ giúp, lớp nổi cần đóng nhanh. | Thông báo/khung độc lập cần chủ động đóng hoặc duy trì. | Gợi ý ngữ cảnh khi hover/focus, không làm đóng auto. |
| Có thể mở bằng `popovertarget`? | Có. | Có. | Có nếu trình duyệt hỗ trợ. |
| Có thể mở/đóng bằng API JS? | Có. | Có. | Có nếu hỗ trợ. |
| Click bên ngoài (light dismiss)? | Có trong hành vi thông thường. | **Không.** | Có trong hành vi thông thường. |
| Escape/close request? | Có hỗ trợ đóng theo yêu cầu đóng, thường qua Escape. | **Không tự đóng** bởi close request thông thường. | Có hỗ trợ close request, thường qua Escape. |
| Mở cái mới có đóng cái cũ cùng loại? | Thường đóng `auto` khác không phải ancestor. | Không tự đóng `manual` khác. | Thường đóng `hint` khác không phải ancestor của nó. |
| Mở hint có đóng auto đang mở? | — | — | **Không** chỉ vì mở hint. |
| Focus khi mở | Không mặc định bẫy focus; có thứ tự Tab liên quan invoker; `autofocus` có thể chủ động chuyển. | Không bẫy focus; cần quy định focus khi có tương tác quan trọng. | Thường **giữ focus ở phần tử được gợi ý**; tránh `autofocus` trong tooltip. |
| Focus khi đóng | Trường hợp đóng bằng Escape có thể khôi phục focus trước đó theo thuật toán. | Không nên trông chờ trình duyệt tự trả focus như auto; tự thiết kế khi cần. | Thông thường không nên chuyển focus sang hint ngay từ đầu, nên ít cần khôi phục. |

**Ghi nhớ:** “không tự đóng” của `manual` không có nghĩa **không thể đóng**. Một nút `popovertargetaction="hide"` hoặc `hidePopover()` vẫn đóng được nó. “Tự đóng” trong bảng nói về **light dismiss, close request và tương tác với những popover khác**, không phải sự tồn tại của nút đóng.

### Giá trị mặc định và trường hợp sai chính tả

`popover` là **thuộc tính enumerated**, không phải thuộc tính Boolean thuần túy:

~~~html
<!-- Tương đương auto -->
<div popover id="note-a">Gợi ý A</div>
<div popover="" id="note-b">Gợi ý B</div>
<div popover="auto" id="note-c">Gợi ý C</div>

<!-- Chọn manual một cách tường minh -->
<div popover="manual" id="note-d">Khung duy trì</div>
~~~

Theo HTML Standard, khi `popover` có mặt nhưng mang **giá trị không hợp lệ** như `popover="false"` hoặc `popover="automatic"`, trạng thái được dùng là **manual**, không phải “tắt popover” hay “auto”.

~~~html
<!-- Sai ý định: "false" không tắt popover -->
<div id="wrong-popover" popover="false">
  Vẫn là phần tử popover theo trạng thái fallback manual.
</div>
~~~

Muốn phần tử **không còn là popover**, bỏ thuộc tính `popover`; muốn lớp nổi tự light-dismiss, viết `popover="auto"` hoặc `popover` rỗng. Trình duyệt cũ không hỗ trợ thuộc tính có thể diễn giải theo cách khác, nên cần kiểm tra tính tương thích nếu ứng dụng phụ thuộc vào nó.

## 3. Cách mở/đóng khai báo: `popovertarget` và `popovertargetaction`

Một nút có `popovertarget` liên kết với một phần tử có `popover` thông qua **ID**:

~~~html
<button type="button"
        popovertarget="help-panel">
  Hiện hoặc ẩn hướng dẫn
</button>

<aside id="help-panel" popover="auto">
  <h2>Hướng dẫn</h2>
  <p>Hãy nhập tên bài học trước khi gửi.</p>
</aside>
~~~

`popovertargetaction` nhận ba giá trị:

| Giá trị | Khi lớp nổi đang đóng | Khi lớp nổi đang mở |
| --- | --- | --- |
| `toggle` | Mở | Đóng |
| `show` | Mở | Không cần thay đổi |
| `hide` | Không cần thay đổi | Đóng |

Nếu không khai báo `popovertargetaction`, hành động mặc định là **`toggle`**.

### Ví dụ ba hành động riêng

~~~html
<button type="button"
        popovertarget="detail-panel"
        popovertargetaction="show">
  Mở chi tiết
</button>

<button type="button"
        popovertarget="detail-panel"
        popovertargetaction="hide">
  Đóng chi tiết
</button>

<button type="button"
        popovertarget="detail-panel"
        popovertargetaction="toggle">
  Chuyển trạng thái chi tiết
</button>

<section id="detail-panel" popover="manual">
  <h2>Chi tiết bài học</h2>
  <p>Bài học được chia thành lý thuyết và bài tập.</p>
</section>
~~~

Trong ví dụ này, `manual` vẫn có thể mở và đóng **không dùng JavaScript** vì các nút khai báo điều khiển nó. Nó chỉ không tự đóng khi bấm bên ngoài hoặc nhấn Escape.

### Vì sao nên có `type="button"`?

Một nút `<button>` bên trong `<form>` mặc định có thể hoạt động như nút submit. Nếu ý định chỉ là mở lớp nổi, hãy ghi rõ:

~~~html
<form action="/tim-kiem" method="get">
  <label for="query">Từ khóa</label>
  <input id="query" name="q">

  <button type="button" popovertarget="search-help">
    Cách tìm kiếm
  </button>

  <button type="submit">Tìm kiếm</button>
</form>

<div id="search-help" popover="auto">
  <p>Có thể tìm theo tên bài học hoặc thẻ chủ đề.</p>
</div>
~~~

`type="button"` giúp tránh **gửi biểu mẫu ngoài ý muốn** nếu trình duyệt không xử lý đúng thuộc tính popover hoặc khi mã được thay đổi về sau. Đừng đặt một nút chỉ mở trợ giúp thành submit chỉ vì quên khai báo type.

## 4. `auto`: lớp nổi đóng nhanh theo tương tác người dùng

Khi chọn `popover="auto"`, trình duyệt thường hỗ trợ ba đường đóng chính:

1. **Nút** liên kết với `popovertargetaction="hide"` hoặc `toggle`.
2. **Light dismiss:** tương tác như bấm/click bên ngoài lớp nổi.
3. **Close request:** ví dụ nhấn phím **Escape** khi phù hợp.

~~~html
<button type="button"
        popovertarget="course-options">
  Tùy chọn khóa học
</button>

<div id="course-options" popover="auto">
  <h2>Tùy chọn hiển thị</h2>
  <p>Chọn nội dung muốn đọc tiếp.</p>
  <ul>
    <li><a href="/html/co-ban">HTML cơ bản</a></li>
    <li><a href="/html/bieu-mau">Biểu mẫu HTML</a></li>
  </ul>
  <button type="button"
          popovertarget="course-options"
          popovertargetaction="hide">
    Đóng tùy chọn
  </button>
</div>
~~~

Đây là một **bảng tùy chọn nội dung**, không bắt buộc áp `role="menu"`. Những liên kết `<a href>` vẫn mang ngữ nghĩa điều hướng thông thường.

### Hai auto không liên quan thường không cùng mở

~~~html
<button type="button" popovertarget="panel-a">Mở bảng A</button>
<div id="panel-a" popover="auto">Nội dung bảng A.</div>

<button type="button" popovertarget="panel-b">Mở bảng B</button>
<div id="panel-b" popover="auto">Nội dung bảng B.</div>
~~~

Nếu A đang mở, kích hoạt nút B sẽ **thường đóng A rồi mở B**. Điều đó ngăn giao diện đầy các khung tạm thời.

**Ngoại lệ:** các `auto` **lồng nhau** có quan hệ ancestor theo thuật toán của trình duyệt có thể cùng mở. Đây không đơn giản là quy tắc “chỉ một auto trên toàn trang” không có ngoại lệ. Mối quan hệ lồng có thể dựa trên cây DOM hoặc vị trí nút invoker trong popover cha.

### Auto không đồng nghĩa “mở theo hover”

Nếu một `auto` được mở bằng nút, nó thường mở bằng **click/kích hoạt nút**. Muốn nội dung hiển thị theo hover hay focus, bạn cần hành vi khác phù hợp, và `hint` thường là lựa chọn thích hợp hơn.

### Auto không phải modal

Khi `auto` mở, người dùng thường vẫn có thể Tab hoặc click vào phần khác của trang. Nó **không tự khóa nền** và **không bảo đảm giữ focus bên trong**. Nếu tác vụ yêu cầu xác nhận quan trọng, bắt buộc người dùng giải quyết trước khi quay lại trang, hãy xem xét **`<dialog>` với `showModal()`** và thiết kế focus chuyên biệt.

## 5. `manual`: lớp nổi tồn tại cho tới khi được đóng chủ động

`popover="manual"` phù hợp khi ứng dụng muốn chủ động kiểm soát việc đóng:

~~~html
<button type="button"
        id="open-pinned-note"
        popovertarget="pinned-note"
        popovertargetaction="show">
  Hiện ghi chú đã ghim
</button>

<aside id="pinned-note" popover="manual">
  <h2>Ghi chú ôn tập</h2>
  <p>Nhớ dùng label để đặt tên điều khiển biểu mẫu.</p>
  <button type="button"
          popovertarget="pinned-note"
          popovertargetaction="hide">
    Đóng ghi chú
  </button>
</aside>
~~~

Hành vi:

- Bấm **“Hiện ghi chú đã ghim”** → ghi chú hiện.
- Bấm ngoài ghi chú → **ghi chú vẫn hiện**.
- Nhấn Escape theo cơ chế đóng popover mặc định → **không tự đóng** `manual`.
- Bấm **“Đóng ghi chú”** → ghi chú đóng.

### Manual không chặn các popover khác

Nếu một `manual` đang mở rồi bạn mở `auto`, `manual` thường **vẫn còn**. Nếu mở thêm một `manual` khác, hai khung có thể hiển thị đồng thời. Đây có thể là hành vi bạn muốn (hai bảng thông tin độc lập) hoặc là vấn đề nếu lớp nổi che nội dung chính.

**Đừng chọn manual chỉ vì nó “mạnh hơn”.** Manual có thể gây cản trở nếu người dùng không tìm được nút đóng, đặc biệt ở màn hình nhỏ và khi phóng to.

### Nút đóng phải dễ nhận ra và có thể dùng bằng bàn phím

Manual không tự light-dismiss, vì vậy một nút đóng **bên trong chính popover** là mẫu thường an toàn hơn chỉ đặt nút ở xa trên trang. Đừng tạo nút đóng bằng một `<span onclick>` không có ngữ nghĩa nút và thao tác bàn phím.

### Khi mở/đóng manual, focus cần được cân nhắc riêng

Một `manual` **không tự cung cấp một mô hình “bấm Escape rồi focus trở lại”** tương đương auto. Khi nội dung có nhiều thao tác, tác giả cần quyết định:

1. Có chuyển focus vào nội dung mới mở không?
2. Nếu chuyển, phần tử nào nhận focus đầu tiên?
3. Khi đóng bằng nút bên trong, focus nên trở lại nút mở hay tới phần tử kế tiếp nào?
4. Nếu đang có nhiều manual cùng lúc, việc chuyển focus có gây bất ngờ không?

Đừng áp dụng `autofocus` và tự động gọi `focus()` cho mọi lớp nổi manual. Chỉ làm thế khi **tác vụ đòi hỏi**, và cần thử với bàn phím/trình đọc màn hình. Phần hướng dẫn focus cụ thể ở các mục sau.

## 6. `hint`: hiện gợi ý mà không làm mất `auto`

`popover="hint"` được thiết kế cho những nội dung **gợi ý theo ngữ cảnh**, điển hình là khi người dùng hover hoặc focus một điều khiển trong giao diện vốn đã có `auto`.

Tình huống:

- Một nút “Bộ lọc” mở `auto` chứa các lựa chọn.
- Trong lúc `auto` đang mở, người dùng đưa chuột lên biểu tượng “?” để đọc gợi ý.
- Gợi ý `hint` hiện mà **không tự đóng bộ lọc `auto`**.

Đây là điểm khác biệt lớn so với dùng thêm một `auto` cho gợi ý: một auto không liên quan có thể đóng bảng lọc đang mở.

~~~html
<button type="button" popovertarget="filter-panel">
  Bộ lọc khóa học
</button>

<div id="filter-panel" popover="auto">
  <h2>Bộ lọc</h2>
  <p>Chọn hình thức học theo nhu cầu.</p>
  <label><input type="checkbox" name="mode" value="online"> Trực tuyến</label>
</div>

<button type="button" id="filter-help"
        aria-describedby="filter-help-static">
  Cách dùng bộ lọc
</button>
<p id="filter-help-static">
  Tích vào “Trực tuyến” để lọc các khóa học trực tuyến.
</p>

<div id="filter-hint" popover="hint" role="tooltip">
  Gợi ý: có thể chọn hình thức học trong bảng bộ lọc.
</div>
~~~

Trong mẫu này:

- `filter-panel` là `auto`: mở bằng nút kích hoạt, đóng khi light-dismiss/Escape.
- `filter-hint` là `hint`: **chưa có mã kích hoạt hover/focus**; cần nối sự kiện bằng JavaScript hoặc dùng một cơ chế khai báo tương thích khác nếu trình duyệt hỗ trợ.
- Đoạn `filter-help-static` là **giải thích luôn có trong HTML**, để người dùng vẫn nhận thông tin quan trọng nếu JavaScript/hint không hoạt động.
- `role="tooltip"` ở đây chỉ phù hợp khi gợi ý là **văn bản không tương tác**; không đặt nút, biểu mẫu hoặc liên kết bắt buộc trong tooltip này.

### Hint không phải một “thuộc tính hover”

~~~html
<!-- Chỉ khai báo trạng thái hint, CHƯA có hành vi tự mở khi hover -->
<div id="hint-only" popover="hint">
  Giải thích ngắn.
</div>
~~~

Không có một cơ chế kích hoạt đã nối, phần tử này có thể **tiếp tục ẩn**. Bản thân `popover="hint"` không phải CSS `:hover` và không tự đăng ký listener chuột.

### Dùng JavaScript gắn hover và focus

Một phiên bản dùng chính nút `filter-help` trong ví dụ trên:

~~~javascript
const trigger = document.querySelector("#filter-help");
const hint = document.querySelector("#filter-hint");

if (
  trigger &&
  hint &&
  typeof hint.showPopover === "function" &&
  typeof hint.hidePopover === "function"
) {
  const show = () => {
    if (!hint.matches(":popover-open")) {
      hint.showPopover({ source: trigger });
    }
  };

  const hide = () => {
    if (hint.matches(":popover-open")) {
      hint.hidePopover();
    }
  };

  trigger.addEventListener("mouseenter", show);
  trigger.addEventListener("mouseleave", hide);
  trigger.addEventListener("focus", show);
  trigger.addEventListener("blur", hide);
}
~~~

Ý nghĩa:

- `mouseenter`/`mouseleave`: đáp ứng người dùng chuột.
- `focus`/`blur`: thêm đường tiếp cận cho bàn phím; **không làm gợi ý chỉ phụ thuộc hover**.
- `showPopover({ source: trigger })` gắn nguồn kích hoạt để hỗ trợ quan hệ điều hướng/định vị theo API khi được hỗ trợ.
- `:popover-open` kiểm tra trạng thái thực trước khi gọi `showPopover()`/`hidePopover()`, tránh các trường hợp gọi sai trạng thái.
- Khi người dùng **Tab rời nút**, gợi ý được ẩn; focus không cần nhảy vào tooltip.

Đây là mẫu cho **gợi ý ngắn, không có nội dung tương tác**. Với tooltip có kích thước lớn, người dùng cần di chuột vào chính tooltip để đọc/chọn văn bản, cách đóng ngay trên `mouseleave` của trigger có thể **không đủ** theo yêu cầu trợ năng. Khi đó cần thiết kế hoverable/persistent/dismissible, ví dụ theo dõi cả pointer trên tooltip, có cách đóng rõ hoặc chuyển sang popover auto mở bằng nút.

### Nhiều hint không tự chất đống

Khi một `hint` đang hiển thị, mở `hint` khác sẽ thường đóng các `hint` không phải ancestor của nó. Vì vậy, khi người dùng đi qua các nút có gợi ý, **thường chỉ hiện gợi ý đang quan tâm**, thay vì tích lũy hàng loạt hộp gợi ý.

### Điểm cần nhớ về khả năng tương thích

Hành vi `hint` mới hơn `auto` và `manual`, nên **không nên giả định tất cả trình duyệt hoặc phiên bản cũ hỗ trợ y hệt**. Theo tài liệu MDN, trong môi trường chưa hiểu giá trị `hint`, nó có thể được xử lý như **`manual`** (do quy tắc giá trị không hợp lệ). Hệ quả: gợi ý có thể **không tự light-dismiss hoặc đóng bằng Escape** nếu môi trường không hỗ trợ hint, mặc dù các lệnh mở/ẩn bằng JavaScript vẫn có thể hoạt động.

Trong mẫu JS trên, hai listener `mouseleave`/`blur` vẫn giúp ẩn sau khi rời trigger nếu API chung được hỗ trợ. Tuy nhiên, cần **kiểm tra trình duyệt mục tiêu**, đặc biệt nếu sản phẩm dựa vào light-dismiss/Escape để đóng hint.

## 7. Hai ngăn xếp `auto` và `hint`, còn `manual` độc lập

Trình duyệt quản lý một **ngăn xếp các popover auto** và một **ngăn xếp các popover hint**. `manual` không tự tham gia hai ngăn xếp này.

Sơ đồ đơn giản khi không có lớp lồng nhau:

~~~text
Trước:
  auto stack: [Bảng tùy chọn A]
  hint stack: []
  manual:     [Ghi chú M]

Mở gợi ý H1:
  auto stack: [Bảng tùy chọn A]  ← vẫn mở
  hint stack: [H1]
  manual:     [Ghi chú M]        ← vẫn mở

Mở gợi ý H2 không lồng H1:
  auto stack: [Bảng tùy chọn A]
  hint stack: [H2]                ← H1 đóng
  manual:     [Ghi chú M]

Mở một auto B không liên quan A:
  auto stack: [B]                 ← A thường đóng
  hint stack: tùy quan hệ/cách mở
  manual:     [Ghi chú M]        ← không tự đóng
~~~

Đây là sơ đồ **tình huống phổ biến**, không mô tả mọi chi tiết của thuật toán khi có các popover lồng nhau. Trong thực tế:

1. Mở `hint` **không đóng `auto`** chỉ vì nó xuất hiện.
2. Mở `hint` mới **thường đóng `hint` khác** không phải ancestor.
3. Mở `auto` mới **thường đóng `auto` khác** không phải ancestor.
4. Click ngoài popover có thể light-dismiss những `auto` và `hint` không phải ancestor trong ngữ cảnh đó.
5. Đóng một `auto` có thể đóng các `hint` là hậu duệ của nó; các hint không có quan hệ này **không nhất thiết** bị đóng.
6. `manual` không bị đóng tự động chỉ vì mở/đóng `auto` hoặc `hint`.

### Tại sao phải biết quan hệ ancestor?

Khi một popover con được mở **từ bên trong** một popover cha, trình duyệt có thể giữ cha mở để người dùng tiếp tục tương tác. Hãy phân biệt **nội dung nhiều tầng có quan hệ cha–con** với **hai lớp nổi độc lập**.

~~~html
<button type="button" popovertarget="parent-options">
  Mở tùy chọn chính
</button>

<div id="parent-options" popover="auto">
  <h2>Tùy chọn chính</h2>
  <button type="button" popovertarget="child-options">
    Mở tùy chọn bổ sung
  </button>

  <div id="child-options" popover="auto">
    <p>Tùy chọn bổ sung thuộc bảng chính.</p>
  </div>
</div>
~~~

Khi kích hoạt nút con, hai lớp nổi có thể cùng hiện theo quan hệ lồng. Nhưng nếu một nút ngoài cả hai mở auto không liên quan, những lớp trước thường được đóng theo quy tắc ngăn xếp.

**Không dùng chỉ số `z-index` để tự suy đoán quan hệ ancestor.** Quan hệ hiển thị và đóng được quyết định bởi thuật toán popover, cấu trúc DOM và nguồn kích hoạt, không chỉ bởi CSS.

## 8. Focus: thứ tự Tab khác với tự chuyển focus

Từ “focus” trong giao diện có ít nhất ba ý:

1. **Phần tử đang nhận focus:** nơi phím bàn phím sẽ tác động.
2. **Thứ tự điều hướng bằng Tab:** phần tử nào sẽ nhận focus tiếp theo.
3. **Khôi phục focus:** khi lớp nổi đóng, người dùng nên quay lại đâu.

Ba điều này **không đồng nghĩa**. Một popover có thể hiển thị phía trên nội dung nhưng vẫn chưa tự đặt focus vào phần tử đầu tiên.

### Quan hệ invoker giúp thứ tự Tab dễ hiểu hơn

Khi sử dụng `<button popovertarget="...">` đúng cách, trình duyệt tạo quan hệ giữa nút **invoker** và popover:

~~~html
<button type="button" id="open-help"
        popovertarget="keyboard-help">
  Mở trợ giúp bàn phím
</button>

<div id="keyboard-help" popover="auto">
  <h2>Trợ giúp bàn phím</h2>
  <a href="/tai-lieu-ban-phim">Đọc hướng dẫn đầy đủ</a>
  <button type="button" popovertarget="keyboard-help"
          popovertargetaction="hide">
    Đóng trợ giúp
  </button>
</div>
~~~

Khi popover mở, các phần tử có thể nhận focus bên trong được đưa vào vị trí hợp lý trong **thứ tự điều hướng Tab sau invoker**, ngay cả khi popup được đưa lên top layer.

Điều đó **không** có nghĩa trình duyệt luôn tự nhảy focus vào liên kết đầu tiên ngay sau khi mở. Nếu chưa có `autofocus`, người dùng có thể cần nhấn Tab để đi vào nội dung.

### `autofocus` chuyển focus một cách có chủ đích

~~~html
<button type="button" popovertarget="quick-search">
  Mở tìm kiếm nhanh
</button>

<div id="quick-search" popover="auto">
  <label for="quick-search-field">Từ khóa tìm kiếm</label>
  <input id="quick-search-field"
         type="search"
         name="q"
         autofocus>
  <button type="button"
          popovertarget="quick-search"
          popovertargetaction="hide">
    Đóng
  </button>
</div>
~~~

Khi popup được mở, `autofocus` trên input có thể đưa focus vào ô tìm kiếm theo **quy tắc focus của popover**. Điều này phù hợp vì tác vụ chính là gõ từ khóa.

Tuy nhiên:

- Đừng đặt `autofocus` lên mọi điều khiển để làm “chắc”.
- Không dùng `autofocus` trong một `hint` chỉ chứa giải thích; gợi ý nên **giữ focus ở nút/đối tượng cần giải thích**.
- Chuyển focus có thể gây ngạc nhiên với người đọc màn hình hoặc người đang gõ. Chỉ dùng khi tác vụ rõ ràng yêu cầu.
- Trong một popover, nếu có nhiều nơi đánh dấu autofocus, cần tránh cấu hình mâu thuẫn; hãy chọn một điểm focus chủ đích.

### Khi đóng auto bằng Escape, focus về đâu?

Trong luồng phổ biến: người dùng kích hoạt nút mở, focus đi vào popover (do Tab hoặc autofocus), rồi nhấn **Escape**. Trình duyệt thường có cơ chế **khôi phục focus trước đó/invoker** khi đóng popover thích hợp.

Nhưng **không viết quy tắc tuyệt đối** rằng mọi lời gọi `hidePopover()` đều tự chuyển focus tới nút mở trong mọi tình huống. Theo thuật toán HTML, việc khôi phục focus phụ thuộc trạng thái focus trước đó, ngăn xếp popover, cách đóng và việc focus có đang ở bên trong popover khi đóng hay không.

Ví dụ nếu người dùng click một điều khiển khác ngoài popup để light-dismiss, focus có thể thuộc về điều khiển mới ấy; cưỡng bức focus quay lại nút mở trong JavaScript có thể làm hành vi trở nên khó hiểu.

### Không tự thêm focus trap cho popover thường

**Focus trap** buộc người dùng Tab chỉ giữa các điều khiển trong lớp nổi. Đây **không phải hành vi mặc định** của popover non-modal. Tự thêm trap cho một bảng trợ giúp auto có thể khiến người dùng bị “kẹt” không cần thiết; nếu thật sự cần nội dung nền không tương tác, hãy xem xét **modal dialog**.

## 9. Hành vi focus của `manual` và `hint`

### Manual: nội dung hành động cần điểm bắt đầu và đường quay về

Giả sử một `manual` chứa biểu mẫu cài đặt:

~~~html
<button type="button" id="open-settings"
        popovertarget="settings-panel"
        popovertargetaction="show">
  Mở cài đặt nhanh
</button>

<section id="settings-panel" popover="manual">
  <h2>Cài đặt nhanh</h2>
  <label for="font-size">Kích cỡ chữ</label>
  <select id="font-size" name="font_size" autofocus>
    <option value="normal">Bình thường</option>
    <option value="large">Lớn</option>
  </select>
  <button type="button" id="close-settings"
          popovertarget="settings-panel"
          popovertargetaction="hide">
    Đóng cài đặt
  </button>
</section>
~~~

`autofocus` chuyển focus tới select khi mở (nếu môi trường hỗ trợ đúng), nhưng khi nút **“Đóng cài đặt”** kích hoạt, `manual` **không cung cấp một hành vi khôi phục focus tự động giống việc đóng auto theo close request**.

Nếu UX yêu cầu focus về nút “Mở cài đặt nhanh” sau khi đóng bằng nút:

~~~javascript
const openSettings = document.querySelector("#open-settings");
const closeSettings = document.querySelector("#close-settings");

if (openSettings && closeSettings) {
  closeSettings.addEventListener("click", () => {
    // Nút đóng vẫn kích hoạt hành vi popovertargetaction="hide".
    // Chuyển focus về vị trí đã xác định cho luồng cài đặt.
    openSettings.focus();
  });
}
~~~

Đây là một lựa chọn UX **cần kiểm thử**; listener click không thay cơ chế đóng khai báo. Nếu người dùng đóng popup bằng hành động khác, bạn có thể cần xử lý focus bổ sung, nhưng tránh điều hướng focus vô điều kiện sau mọi lần ẩn khi người dùng đã chủ động chuyển sang vị trí khác.

**Khi JS bị tắt:** nút mở/đóng `manual` vẫn có tác dụng ở browser hỗ trợ popover; việc focus quay lại theo quy tắc tùy chỉnh ở trên không xảy ra. Nếu điều đó là yêu cầu trợ năng bắt buộc trong một nhiệm vụ phức tạp, nên cân nhắc thiết kế đơn giản hơn hoặc dùng cơ chế phù hợp với dialog.

### Hint: focus nên ở nút, không ở phần giải thích

Với tooltip hỗ trợ focus:

~~~html
<button type="button" id="shortcut-button"
        aria-describedby="shortcut-tooltip">
  Phím tắt
</button>

<span id="shortcut-tooltip" popover="hint" role="tooltip">
  Dùng Tab để chuyển giữa các điều khiển.
</span>
~~~

Nếu script mở hint trên sự kiện `focus` và đóng trên `blur`, focus nên **ở lại `shortcut-button`**. Người dùng trình đọc màn hình có thể tiếp cận nội dung mô tả qua `aria-describedby`; người dùng bàn phím thấy gợi ý khi Tab đến nút.

Đừng đưa một form, nút “Xác nhận” hoặc liên kết bắt buộc chỉ vào tooltip rồi ẩn ngay khi trigger mất focus. Nếu người dùng phải tương tác với nội dung, hãy dùng **auto mở bằng nút** hoặc cấu trúc luôn có sẵn với hướng điều hướng rõ.

### Không phải hint nào cũng bắt buộc dùng `role="tooltip"`

`hint` là **trạng thái đóng/mở**, không phải vai trò ARIA. Một văn bản giải thích tĩnh có thể dùng `role="tooltip"` nếu thật sự theo mẫu tooltip; nếu nội dung là thông báo hay vùng hỗ trợ có ngữ nghĩa khác, cần chọn vai trò đúng hoặc giữ HTML bình thường.

Đừng thêm `role="alert"` để mỗi lần hover người dùng bị đọc một lời gợi ý lặp lại ở mức ưu tiên cao.

## 10. Khi nào nút bên ngoài đóng popup và khi nào không?

Xét ba trường hợp cùng có một nút mở:

~~~html
<button type="button" popovertarget="auto-example">Mở auto</button>
<div id="auto-example" popover="auto">
  Auto tự light-dismiss.
</div>

<button type="button" popovertarget="manual-example">Mở manual</button>
<div id="manual-example" popover="manual">
  Manual không tự light-dismiss.
  <button type="button" popovertarget="manual-example"
          popovertargetaction="hide">Đóng manual</button>
</div>

<button type="button" popovertarget="hint-example">Mở hint</button>
<div id="hint-example" popover="hint">
  Hint có light dismiss khi được hỗ trợ.
</div>
~~~

Thử bấm ra vùng trống:

- `auto-example`: **thường đóng**.
- `manual-example`: **vẫn mở**, trừ khi mã khác chủ động đóng.
- `hint-example`: **thường đóng** ở browser hỗ trợ `hint`; trong browser không hiểu `hint` có thể rơi về manual và **không đóng** như kỳ vọng.

Với `hint`, ví dụ bấm nút chỉ nhằm quan sát trạng thái; một tooltip thực tế nên thường mở theo hover/focus thay vì click, nhất là khi đang có `auto` khác mở. **Click ngoài một auto đang mở có thể light-dismiss auto đó**, cho dù mục tiêu click là một nút mở hint.

### Escape thường đóng lớp nào?

Trong môi trường hỗ trợ đầy đủ, một close request như Escape có thể **đóng lớp auto/hint ở mức phù hợp với ngăn xếp**. Nếu có các lớp lồng nhau, đừng đoán rằng một lần Escape sẽ đóng **tất cả**. `manual` không tự phản ứng với Escape.

Đừng viết `document.addEventListener("keydown", ...)` để đóng toàn bộ popover vào mỗi Escape nếu trình duyệt đã quản lý auto/hint; làm vậy có thể gây đóng hai lớp cùng lúc hoặc làm focus nhảy không mong muốn.

## 11. JavaScript Popover API khi cần điều khiển chủ động

Ba API thường dùng:

| API | Khi gọi đúng trạng thái | Ý nghĩa |
| --- | --- | --- |
| `element.showPopover()` | Khi popover chưa hiện | Yêu cầu mở popup. |
| `element.hidePopover()` | Khi popover đang hiện | Yêu cầu ẩn popup. |
| `element.togglePopover()` | Khi popup có trạng thái hợp lệ | Đổi giữa mở và ẩn. |

~~~html
<button type="button" id="show-note">Hiện ghi chú</button>
<button type="button" id="hide-note">Ẩn ghi chú</button>

<div id="api-note" popover="manual">
  <p>Nội dung của ghi chú.</p>
</div>
~~~

~~~javascript
const note = document.querySelector("#api-note");
const showButton = document.querySelector("#show-note");
const hideButton = document.querySelector("#hide-note");

if (
  note && showButton && hideButton &&
  typeof note.showPopover === "function"
) {
  showButton.addEventListener("click", () => {
    if (!note.matches(":popover-open")) note.showPopover();
  });

  hideButton.addEventListener("click", () => {
    if (note.matches(":popover-open")) note.hidePopover();
  });
}
~~~

Trong ví dụ này, **cần JavaScript** vì các nút không có `popovertarget`. Nếu có thể dùng điều khiển khai báo thì giải pháp đó thường tốt hơn, ít mã hơn và có quan hệ invoker thuận lợi hơn.

### Tránh gọi sai trạng thái

Không cứ bấm một nút là gọi `showPopover()` nhiều lần lên cùng phần tử mà không kiểm tra trạng thái. Tùy API và tình huống, lời gọi có thể không có hiệu lực hoặc phát sinh ngoại lệ liên quan trạng thái. Cách kiểm tra:

~~~javascript
if (!popoverElement.matches(":popover-open")) {
  popoverElement.showPopover();
}
~~~

Trong mã thật, cần kiểm tra `popoverElement` tồn tại và tính năng có hỗ trợ. `:popover-open` chỉ khớp khi phần tử popover **đang hiển thị**, không phải chỉ vì phần tử có thuộc tính `popover`.

### `source` khi gọi từ JavaScript

~~~javascript
const invoker = document.querySelector("#show-note");
const popover = document.querySelector("#api-note");

if (invoker && popover && typeof popover.showPopover === "function") {
  invoker.addEventListener("click", () => {
    if (!popover.matches(":popover-open")) {
      popover.showPopover({ source: invoker });
    }
  });
}
~~~

`{ source: invoker }` giúp trình duyệt biết phần tử nguồn của hành động, ảnh hưởng đến thứ tự focus và có thể tạo quan hệ anchor ngầm. **Nhưng API source không tự tạo tất cả ánh xạ ARIA** như khi khai báo `popovertarget` trên nút. Vì vậy, ưu tiên HTML khai báo khi nó đủ đáp ứng.

## 12. Sự kiện `beforetoggle` và `toggle`

Các phần tử popover có thể phát sinh sự kiện khi chuyển trạng thái:

- `beforetoggle` xảy ra trước việc chuyển mở/đóng.
- `toggle` thông báo về lần chuyển trạng thái, có thể được đưa vào hàng đợi tác vụ và được gộp trong một số trường hợp chuyển nhanh.

~~~html
<button type="button" popovertarget="event-demo">
  Chuyển trạng thái popup
</button>

<div id="event-demo" popover="auto">
  <p>Ví dụ quan sát sự kiện popover.</p>
</div>
~~~

~~~javascript
const panel = document.querySelector("#event-demo");

if (panel) {
  panel.addEventListener("beforetoggle", (event) => {
    console.log("Sắp đổi:", event.oldState, "→", event.newState);
  });

  panel.addEventListener("toggle", (event) => {
    console.log("Đã đổi:", event.oldState, "→", event.newState);
    console.log("Đang mở?", panel.matches(":popover-open"));
  });
}
~~~

Các trạng thái sự kiện thường là `"closed"` và `"open"`. Sự kiện hữu ích để cập nhật giao diện phụ trợ, ghi nhận thao tác cho mục đích được phép hoặc chạy logic bổ sung.

**Đừng dùng `beforetoggle` để gọi `showPopover()` của popup khác một cách tùy tiện.** Đặc tả có giới hạn khi một popover đang trong quá trình mở/đóng; lời gọi chồng chéo có thể gây `InvalidStateError`. Nếu cần phối hợp nhiều lớp nổi, hãy sử dụng các cơ chế đóng/mở khai báo hoặc lập trình theo trạng thái rõ ràng, kiểm thử sự kiện.

### Đừng tự tái tạo một trạng thái sai

Nếu bạn có một biến `isOpen` trong JavaScript nhưng người dùng đóng popover bằng Escape hoặc click bên ngoài, biến tự quản lý có thể không được cập nhật. Muốn biết trạng thái hiển thị thực tế, kiểm tra `:popover-open` hoặc lắng nghe sự kiện `toggle`.

## 13. CSS: làm đẹp mà không phá cơ chế đóng/mở

Ví dụ kiểu dáng:

~~~css
[popover] {
  max-width: min(28rem, 90vw);
  padding: 1rem;
  border: 1px solid #777;
  border-radius: 0.5rem;
  box-shadow: 0 0.5rem 1.5rem rgb(0 0 0 / 0.2);
}

[popover]:popover-open {
  display: block;
}

[popover]::backdrop {
  background: transparent;
}

button:focus-visible,
[popover] :focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
~~~

`[popover]` chọn các phần tử có thuộc tính; `:popover-open` chỉ chọn những phần tử **đang mở**. `::backdrop` có thể dùng để tạo lớp nền nếu thiết kế cần, nhưng **backdrop không biến popover thành modal** và không tự làm nền inert.

### Lỗi phổ biến: CSS luôn ép display của popover

~~~css
/* Tránh: có thể làm hiện cả nội dung đáng lẽ phải bị ẩn */
[popover] {
  display: block;
}
~~~

Một quy tắc `display: block` áp dụng vô điều kiện có thể xung đột với cơ chế hiển thị ẩn/mở do trình duyệt quản lý, khiến nội dung xuất hiện ngoài ý định. Hãy chỉ thiết lập `display` trong trạng thái đang mở khi thực sự cần hoặc để UA xử lý mặc định.

### Top layer không phải chỉ là `z-index: 999999`

Popover được đưa vào **top layer** do trình duyệt quản lý, nên cách nó chồng lên nội dung khác **không tương đương** việc đặt một `div` thường với `position: fixed` và `z-index` rất cao. CSS có thể thay đổi vị trí/kích thước nhưng không thay được những quy tắc **light-dismiss** và **ngăn xếp auto/hint**.

Khi nhiều phần tử top layer (popover, dialog…) cùng xuất hiện, thứ tự và hành vi phụ thuộc quy tắc trình duyệt. Không dùng đơn thuần `z-index` để cố giải quyết một lỗi đóng/mở.

## 14. Khả năng tiếp cận: ARIA không thay thế cấu trúc tương tác

Khai báo `popovertarget` trên nút cung cấp cho trình duyệt thông tin về **invoker**. Theo HTML Accessibility API Mappings, trình duyệt có thể:

- Cập nhật **thứ tự điều hướng focus** để nội dung đang mở nằm hợp lý sau invoker.
- Cung cấp trạng thái **mở/đóng** tương đương `aria-expanded`.
- Cung cấp quan hệ chi tiết tương đương `aria-details` trong những trường hợp áp dụng.

Nhưng nó **không tự thêm `aria-controls` hoặc `aria-haspopup` trong mọi trường hợp**, và không tự tạo role `menu`, `tooltip` hoặc `dialog`. Chỉ thêm các ARIA role khi bạn thật sự triển khai mô hình tương tác tương ứng.

### Mẫu bảng trợ giúp không cần role menu

~~~html
<button type="button" popovertarget="html-help">
  Trợ giúp HTML
</button>

<aside id="html-help" popover="auto">
  <h2>Trợ giúp HTML</h2>
  <p>&lt;h1&gt; là tiêu đề cấp cao nhất của nội dung chính.</p>
  <a href="/html/tieu-de">Đọc thêm về heading</a>
</aside>
~~~

Trong ví dụ này, chuỗi `&lt;h1&gt;` được dùng để **hiển thị nguyên văn tên thẻ**. Nếu viết thẳng `<h1>` trong nguồn HTML bên trong đoạn văn, trình duyệt sẽ phân tích nó như **thẻ thật** thay vì dòng chữ mô tả. Đây là cách escape an toàn:

~~~html
<p>&lt;h1&gt; là tiêu đề cấp cao nhất của nội dung chính.</p>
~~~

Đây là minh họa mối liên hệ với mục tiêu module: HTML được **trình duyệt phân tích cú pháp rồi tạo DOM**. Nếu nội dung bên trong popover chứa ví dụ mã HTML, hãy viết văn bản có escape hoặc dùng `<code>` với dấu `&lt;` và `&gt;`.

### Khi nào dùng dialog thay vì popover?

| Yêu cầu | Lựa chọn thường phù hợp |
| --- | --- |
| Trợ giúp ngắn, tùy chọn có thể đóng nhanh, nền vẫn dùng được | `popover="auto"`. |
| Ghi chú cần được người dùng chủ động đóng, không tự mất | `popover="manual"`. |
| Gợi ý tạm thời khi hover/focus mà không đóng bảng auto | `popover="hint"` + cơ chế kích hoạt tương ứng. |
| Xác nhận xóa vĩnh viễn, bắt buộc quyết định trước khi thao tác tiếp | `<dialog>` modal với `showModal()`, focus và xử lý xác nhận phù hợp. |
| Thông tin quan trọng cần luôn đọc được | **HTML tĩnh** thay vì chỉ giấu trong popover. |

Đừng dùng `popover="manual"` làm “modal giả” rồi chỉ thêm lớp nền tối. Nền tối không tự làm các phần tử sau nó ngừng nhận focus, và manual không có cơ chế bẫy focus như modal dialog.

### Popover không phải một live region

Mở một popup không đồng nghĩa mọi nội dung bên trong sẽ tự được **đọc thành tiếng** cho người dùng trình đọc màn hình. Với thông báo cập nhật bất đồng bộ, cân nhắc cấu trúc có `role="status"` hoặc `<output>` khi thực sự phù hợp; tránh phát quá nhiều thông báo lặp.

## 15. Hỗ trợ trình duyệt và progressive enhancement

Hỗ trợ `popover="auto"`/`manual"` và các API cơ bản phổ biến hơn, còn `hint` là trường hợp cần **kiểm tra riêng**. Tài liệu MDN ghi rõ trường hợp browser không hỗ trợ `hint` có thể xử lý nó như `manual`.

### Phát hiện Popover API

~~~javascript
function supportsPopoverAPI() {
  return "showPopover" in HTMLElement.prototype;
}
~~~

Đoạn này chỉ kiểm tra **API chung**, không chứng minh `hint` có hành vi đúng.

### Kiểm tra riêng giá trị `hint`

~~~javascript
function supportsHintPopover() {
  const probe = document.createElement("div");
  probe.setAttribute("popover", "hint");
  return probe.popover === "hint";
}
~~~

Nếu false, ứng dụng không nên trông chờ việc `hint` tự light-dismiss/Escape theo mô hình chuẩn. Khi đó có thể:

1. Hiển thị **giải thích bằng HTML tĩnh** (đơn giản, bền vững).
2. Dùng JS để mở/ẩn theo hover/focus trên môi trường có Popover API, đồng thời chủ động đóng khi blur/mouseleave nếu cần.
3. Chuyển nhu cầu nội dung dài hoặc có thao tác thành `auto` mở bằng nút.
4. Kiểm thử từng trình duyệt trong phạm vi sản phẩm thực sự hỗ trợ.

Không cần tự cài polyfill chỉ để giữ một hiệu ứng trang trí mà người dùng vẫn hiểu được nội dung qua HTML gốc.

### Nếu JS không chạy

- `auto` và `manual` **mở bằng `popovertarget`/`popovertargetaction` vẫn có thể hoạt động** trên trình duyệt hỗ trợ Popover API khai báo.
- Một `hint` chỉ được kích hoạt bằng sự kiện JS **không tự hiện** khi thiếu JS.
- Vì vậy, nội dung thiết yếu phải có **bản tĩnh** hoặc liên kết đi tới tài liệu, không chỉ nằm trong hint.
- Nếu browser rất cũ không hỗ trợ `popover`, phần tử có thể hiển thị khác mong đợi. Cần quyết định CSS dự phòng hoặc bố cục HTML sao cho không bị mất ý nghĩa.

Ví dụ khi giải thích quy tắc nhập ngày:

~~~html
<label for="course-date">Ngày học</label>
<input id="course-date" name="course_date" type="date"
       aria-describedby="date-help">
<p id="date-help">Chọn ngày phù hợp trong lịch học đã công bố.</p>

<button type="button" popovertarget="extra-date-help">
  Xem ví dụ nhập ngày
</button>
<aside id="extra-date-help" popover="auto">
  <h2>Ví dụ nhập ngày</h2>
  <p>Giá trị gửi từ date input có dạng YYYY-MM-DD.</p>
</aside>
~~~

`date-help` vẫn hiện **kể cả khi popup không mở**. Nội dung phụ có thể truy cập qua nút trong trình duyệt hỗ trợ. Nếu popup không hoạt động ở môi trường mục tiêu, người dùng vẫn biết yêu cầu cốt lõi của trường.

## 16. Bài thực hành hoàn chỉnh: auto + manual + hint cùng trang

Mẫu sau cho thấy ba vai trò trên một trang học HTML. Nó dùng **HTML khai báo** cho `auto` và `manual`, JavaScript nhỏ để hiện `hint` trên hover/focus. Nội dung quan trọng vẫn hiện bằng chữ bên ngoài các popover.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thực hành các kiểu popover</title>
    <style>
      [popover] {
        max-width: min(24rem, 90vw);
        padding: 1rem;
        border: 1px solid #888;
        border-radius: 0.5rem;
      }
      button:focus-visible,
      [popover] :focus-visible {
        outline: 3px solid currentColor;
      }
    </style>
    <script defer src="/js/popover-lesson.js"></script>
  </head>
  <body>
    <main>
      <h1>Thực hành các kiểu popover</h1>
      <p>
        Auto thích hợp cho tùy chọn đóng nhanh, manual cho ghi chú
        cần giữ, hint cho gợi ý ngắn theo hover hoặc focus.
      </p>

      <section>
        <h2>Tùy chọn — auto</h2>
        <button type="button" popovertarget="options">
          Mở tùy chọn
        </button>
        <div id="options" popover="auto">
          <h3>Chọn phần muốn đọc</h3>
          <a href="/html/semantic">HTML ngữ nghĩa</a>
          <button type="button" popovertarget="options"
                  popovertargetaction="hide">
            Đóng tùy chọn
          </button>
        </div>
      </section>

      <section>
        <h2>Ghi chú — manual</h2>
        <button type="button" popovertarget="pinned">
          Hiện hoặc ẩn ghi chú
        </button>
        <aside id="pinned" popover="manual">
          <h3>Ghi chú học tập</h3>
          <p>Đặt nhãn rõ ràng cho các điều khiển biểu mẫu.</p>
          <button type="button" popovertarget="pinned"
                  popovertargetaction="hide">
            Đóng ghi chú
          </button>
        </aside>
      </section>

      <section>
        <h2>Gợi ý — hint</h2>
        <p id="hint-explanation">
          Gợi ý có thể mở theo hover hoặc focus mà không tự đóng auto.
        </p>
        <button type="button" id="hint-invoker"
                aria-describedby="hint-explanation">
          Tại sao dùng hint?
        </button>
        <div id="quick-hint" popover="hint" role="tooltip">
          Hint giữ bảng auto đang mở khi bản thân hint xuất hiện.
        </div>
      </section>
    </main>
  </body>
</html>
~~~

Tệp `/js/popover-lesson.js` được nạp khi có JavaScript:

~~~javascript
const hintInvoker = document.querySelector("#hint-invoker");
const quickHint = document.querySelector("#quick-hint");

if (
  hintInvoker &&
  quickHint &&
  typeof quickHint.showPopover === "function"
) {
  function showHint() {
    if (!quickHint.matches(":popover-open")) {
      quickHint.showPopover({ source: hintInvoker });
    }
  }

  function hideHint() {
    if (quickHint.matches(":popover-open")) {
      quickHint.hidePopover();
    }
  }

  hintInvoker.addEventListener("mouseenter", showHint);
  hintInvoker.addEventListener("mouseleave", hideHint);
  hintInvoker.addEventListener("focus", showHint);
  hintInvoker.addEventListener("blur", hideHint);
}
~~~

**Lưu ý quan trọng về đường dẫn:** `/js/popover-lesson.js` và các trang `/html/...` chỉ là ví dụ; sản phẩm phải cung cấp các tài nguyên thật. Nếu JS không tải, người dùng vẫn thấy đoạn mô tả `hint-explanation` và có thể sử dụng nút `auto`/`manual` ở trình duyệt hỗ trợ.

**Giới hạn của mẫu:** nó mô tả một gợi ý không tương tác. Không mặc định đây là cách xử lý đầy đủ cho mọi tooltip dài/hoverable hoặc một menu ứng dụng phức tạp. Hãy kiểm thử các phiên bản browser thực tế và có nội dung dự phòng nếu `hint` bị hiểu như `manual`.

## 17. Kiểm thử theo hành động, không chỉ nhìn màn hình

Một bài kiểm tra đáng tin cần quan sát **mở/đóng và focus**, chứ không chỉ thấy popup xuất hiện.

| Ca kiểm thử | `auto` | `manual` | `hint` |
| --- | --- | --- | --- |
| Mở bằng nút khai báo | Hiện | Hiện | Hiện nếu hỗ trợ |
| Bấm ngoài | Đóng trong luồng thường | Vẫn hiện | Đóng trong browser hỗ trợ |
| Nhấn Escape | Đóng theo close request phù hợp | Vẫn hiện | Đóng theo close request phù hợp nếu hỗ trợ |
| Mở một cái cùng loại không liên quan | Cái cũ thường đóng | Cái cũ vẫn hiện | Cái cũ thường đóng |
| Mở `hint` khi `auto` đang mở | `auto` vẫn hiện vì chỉ mở hint | Không đổi | Hint hiện, không tự đóng auto |
| Tab sau nút mở liên kết | Có thứ tự focus thuận lợi trong popup | Cũng có thể điều hướng popup thông qua invoker | Trường hợp gợi ý text không cần đưa focus vào |
| Bấm nút đóng `hide` | Đóng | Đóng | Đóng |
| Không có JavaScript | Nút khai báo thường vẫn mở/đóng | Nút khai báo thường vẫn mở/đóng | Nếu chỉ kích hoạt bằng JS thì không tự mở |

### Bước 1: dùng bàn phím

1. Tải trang và dùng **Tab** để đến nút mở auto.
2. Nhấn **Enter** hoặc **Space** để kích hoạt.
3. Nhấn **Tab** lần nữa, quan sát phần tử nào nhận focus.
4. Nhấn **Escape** khi focus trong popup, quan sát popup đóng và focus trở về vị trí nào.
5. Mở `manual`, thử Escape và click ngoài; xác nhận nó không tự đóng.
6. Tab đến nút `hint`, quan sát gợi ý hiện; Tab đi tiếp xem gợi ý có ẩn và focus có bị đưa vào tooltip không.
7. Kiểm tra dấu focus rõ, không phụ thuộc màu nền của popup.

### Bước 2: thử nhiều popup

1. Mở auto A rồi auto B không liên quan: A thường đóng.
2. Mở manual M rồi mở auto A: M vẫn hiển thị.
3. Mở auto A rồi kích hoạt hint H bằng hover/focus: A vẫn hiển thị.
4. Mở hint H2 sau hint H1: H1 thường đóng.
5. Với auto lồng nhau, kiểm tra điều hướng trong lớp con không làm mất lớp cha ngoài ý muốn.

### Bước 3: kiểm tra DevTools

Trong bảng Elements và Console:

~~~javascript
const popovers = document.querySelectorAll("[popover]");

for (const element of popovers) {
  console.log({
    id: element.id,
    configured: element.getAttribute("popover"),
    reflected: element.popover,
    open: element.matches(":popover-open")
  });
}
~~~

`getAttribute("popover")` đọc **chuỗi khai báo trong DOM**; `element.popover` là trạng thái phản chiếu do browser hỗ trợ; `matches(":popover-open")` kiểm tra **đang hiển thị**. Sự khác nhau giúp phát hiện `popover=""` được hiểu là auto hoặc `popover="hint"` rơi về manual trong môi trường chưa hỗ trợ.

### Bước 4: thử điều kiện lỗi/tương thích

- Tắt JavaScript: auto/manual có khai báo còn mở/đóng được không? Văn bản thiết yếu có bị mất vì chỉ nằm trong hint không?
- Tắt CSS: các nút và nội dung còn rõ ràng, dễ thao tác không?
- Thử bản browser không hỗ trợ `hint`: có fallback về manual và không light-dismiss không?
- Phóng to màn hình, giảm chiều ngang: popup có che nút đóng hoặc thoát khỏi vùng nhìn thấy không?
- Nếu popup chứa form, kiểm tra nút mở có `type="button"` và không vô tình submit.
- Dùng trình đọc màn hình: invoker có tên phù hợp, trạng thái mở/đóng được thông báo, tooltip có nội dung mô tả có thể tiếp cận.

## 18. Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| Viết `popover="false"` để tắt. | Giá trị không hợp lệ rơi về manual, không phải tắt popover. | Bỏ thuộc tính khi không muốn popover; dùng auto/manual/hint chính xác. |
| Nghĩ `popover="hint"` tự bật trên `:hover`. | Chỉ có trạng thái, chưa có cơ chế kích hoạt. | Nối JS hover/focus hoặc cơ chế khai báo được hỗ trợ. |
| Dùng auto cho tooltip rồi ngạc nhiên vì bảng auto đang mở bị đóng. | Auto mới không liên quan thường đóng auto cũ. | Dùng hint khi gợi ý cần cùng tồn tại với auto. |
| Dùng manual cho bảng tùy chọn nhưng không có nút đóng. | Người dùng không thể light-dismiss hoặc Escape để đóng. | Chọn auto hoặc thêm nút đóng rõ ràng. |
| Dùng manual làm modal giả. | Không có inert nền hoặc focus trap tự động. | Dùng modal dialog phù hợp. |
| Gọi `showPopover()` lặp khi đang mở. | Dễ gây lỗi trạng thái trong một số tình huống. | Kiểm tra `:popover-open`, dùng toggle khi thích hợp. |
| Chỉ mở hint bằng hover, bỏ qua focus. | Người dùng bàn phím có thể không thấy gợi ý. | Hỗ trợ focus/blur và văn bản mô tả có thể đọc. |
| Đặt nút tương tác quan trọng bên trong tooltip ẩn khi blur. | Người dùng không thể điều hướng tới nút. | Dùng auto mở bằng nút hoặc nội dung tĩnh. |
| Tự focus vào hint mỗi khi hover. | Focus bị cướp khi người dùng di chuột. | Giữ focus ở trigger; không autofocus tooltip. |
| Nghĩ popover tự bẫy focus. | Popover mặc định là non-modal. | Đừng thêm bẫy focus nếu không cần; dùng dialog cho tác vụ modal. |
| Khẳng định mọi `hidePopover()` trả focus về nút mở. | Focus restoration phụ thuộc ngữ cảnh và cách đóng. | Kiểm thử và chỉ chủ động xử lý khi cần. |
| Dùng `<button>` mở popup trong form mà quên `type="button"`. | Có thể gửi form ngoài ý muốn. | Thêm type button. |
| Tạo vai trò `menu` nhưng chỉ có các link thông thường. | Role menu kéo theo kỳ vọng điều hướng phức tạp. | Giữ HTML link/list bình thường nếu không thực hiện mẫu menu. |
| Ẩn thông tin thiết yếu trong hint phụ thuộc JS. | Khi JS/browser không hỗ trợ, người dùng mất thông tin. | Có mô tả tĩnh hoặc liên kết tài liệu. |
| Dùng `z-index` để sửa lỗi đóng popup. | Không quyết định ngăn xếp auto/hint. | Sửa kiểu popover và quan hệ nguồn kích hoạt. |
| Chỉ nhìn bằng chuột mà không thử Tab/Escape. | Có thể mất focus, không thể đóng bằng bàn phím. | Kiểm thử hành vi và công nghệ hỗ trợ. |

## 19. Bài tập thực hành

### Bài 1 — Chọn đúng loại

Với mỗi tình huống, hãy chọn `auto`, `manual`, `hint`, modal dialog hoặc HTML tĩnh, kèm lý do:

1. Bảng các liên kết tùy chọn, người dùng muốn đóng khi click bên ngoài.
2. Ghi chú ôn tập được ghim, cần tiếp tục hiện khi người dùng click trang.
3. Chú giải ngắn khi focus vào nút “Bộ lọc”; một auto khác có thể đang mở.
4. Xác nhận xóa vĩnh viễn, yêu cầu người dùng ra quyết định trước khi tương tác nền.
5. Hướng dẫn bắt buộc để hoàn thành biểu mẫu, phải đọc được cả khi JS không chạy.

### Bài 2 — Mở/đóng không dùng JavaScript

Viết HTML với:

- Nút “Mở thông tin” dùng `popovertargetaction="show"`.
- Một `div` có `id="info"` và `popover="manual"`.
- Nút “Đóng thông tin” bên trong popup dùng `popovertargetaction="hide"`.

Giải thích hành vi khi nhấn Escape và bấm ngoài.

### Bài 3 — Phân tích giá trị `popover`

Cho:

~~~html
<div id="p1" popover></div>
<div id="p2" popover=""></div>
<div id="p3" popover="manual"></div>
<div id="p4" popover="hint"></div>
<div id="p5" popover="false"></div>
<div id="p6"></div>
~~~

Trong browser hỗ trợ `hint`, hãy xác định trạng thái của từng phần tử. Nếu browser chưa hỗ trợ `hint`, điều gì có thể xảy ra với `p4`?

### Bài 4 — So sánh hai auto và một hint

Trên một trang có:

- Nút A mở `auto` A.
- Nút B mở `auto` B, không lồng A.
- Một gợi ý H dạng `hint` mở theo hover/focus trên nút trợ giúp.

Hãy dự đoán:

1. Mở A rồi mở B, A còn mở không?
2. Mở A rồi mở H, A còn mở không?
3. Mở H1 rồi H2 không lồng nhau, H1 còn mở không?
4. Khi click ngoài, các auto/hint không phải ancestor thường thế nào?

### Bài 5 — Focus và `autofocus`

Viết một `auto` chứa ô tìm kiếm `type="search"` được focus khi popup mở. Dùng một nút khai báo mở popup. Giải thích:

- Vì sao `autofocus` có ích với tìm kiếm nhưng không nên dùng cho hint?
- Khi nhấn Tab sau khi mở, trình duyệt sắp xếp focus như thế nào?
- Khi nhấn Escape, vì sao không nên khẳng định focus **luôn luôn** quay về nút mở trong mọi ngữ cảnh?

### Bài 6 — Hint dùng được với bàn phím

Tạo nút `id="hint-button"` và `div id="help-hint" popover="hint"` chỉ chứa văn bản giải thích ngắn. Viết JavaScript mở hint trên `mouseenter` và `focus`, ẩn trên `mouseleave` và `blur`, kiểm tra `:popover-open`. Bổ sung văn bản HTML tĩnh để thông tin thiết yếu không biến mất khi JS lỗi.

### Bài 7 — Manual với nhiều popup

Một trang có ghi chú manual M và hai auto A/B không liên quan nhau. Khi lần lượt:

1. Mở M.
2. Mở A.
3. Mở B.
4. Nhấn Escape.

Hãy dự đoán popup nào còn hiển thị sau mỗi bước. Nêu rõ rằng việc nhấn Escape áp dụng theo ngăn xếp đóng của browser, không phải nút đóng mọi phần tử.

### Bài 8 — Debug một popover không hoạt động

Đoạn mã:

~~~html
<form action="/tim-kiem">
  <button popovertarget="help">Xem trợ giúp</button>
  <div id="helper" popover="auto">
    Trợ giúp nhập từ khóa.
  </div>
</form>
~~~

Hãy tìm ít nhất hai lỗi/vấn đề và sửa. Sau đó bổ sung nút đóng trong popover, thử bằng Tab/Escape và giải thích cách kiểm tra `:popover-open` trong Console.

### Bài 9 — Xây trang tổng hợp ba kiểu popover

Viết tài liệu HTML tiếng Việt có `<!doctype html>`, `html lang="vi"`, `meta charset`, `title`, `main`/`h1` và ba trường hợp:

- Auto mở bằng nút “Tùy chọn” và có nút đóng.
- Manual ghi chú được mở bằng nút khai báo và không light-dismiss, có nút đóng.
- Hint cho nút “Gợi ý” mở bằng JS trên hover/focus, không cướp focus; có lời giải thích quan trọng bằng HTML tĩnh.

Phân tích những gì còn đọc và tương tác được khi CSS/JS không tải, và trường hợp browser chưa hỗ trợ `hint`.

### Đáp án tự đối chiếu

**Bài 1:**

1. `auto`: muốn light-dismiss/Escape và chỉ một bảng tạm thời.
2. `manual`: cần duy trì cho tới khi người dùng đóng chủ động.
3. `hint`: không làm auto đang mở tự đóng, phù hợp gợi ý thoáng qua.
4. Modal `dialog` phù hợp hơn popover non-modal: cần hạn chế tương tác với nền và focus theo luồng xác nhận.
5. **HTML tĩnh**: thông tin bắt buộc phải đọc được không phụ thuộc popup hay JS.

**Bài 2:**

~~~html
<button type="button"
        popovertarget="info"
        popovertargetaction="show">
  Mở thông tin
</button>

<div id="info" popover="manual">
  <h2>Thông tin</h2>
  <p>Đây là nội dung cần giữ khi click bên ngoài.</p>
  <button type="button"
          popovertarget="info"
          popovertargetaction="hide">
    Đóng thông tin
  </button>
</div>
~~~

Escape/click ngoài **không tự** đóng manual. Nút đóng được khai báo sẽ đóng; không cần script. Nên kiểm thử focus khi nút đóng ở bên trong popup.

**Bài 3:** `p1` và `p2` là `auto`, `p3` là `manual`, `p4` là `hint` nếu có hỗ trợ, `p5` là `manual` vì giá trị sai nên rơi về trạng thái invalid-value default, `p6` **không có popover**. Trong browser không hỗ trợ hint, `p4` có thể rơi về `manual`, mất light-dismiss/Escape vốn mong đợi ở hint.

**Bài 4:** (1) A thường đóng khi B mở vì hai auto không liên quan. (2) A vẫn mở khi H mở, do hint không tự đóng auto. (3) H1 thường đóng khi H2 không lồng mở. (4) Click ngoài có thể light-dismiss các auto/hint không phải ancestor theo ngữ cảnh; manual không bị ảnh hưởng.

**Bài 5:**

~~~html
<button type="button" popovertarget="search-popover">
  Mở tìm kiếm
</button>

<div id="search-popover" popover="auto">
  <label for="term-answer">Từ khóa</label>
  <input id="term-answer" type="search" autofocus>
  <button type="button"
          popovertarget="search-popover"
          popovertargetaction="hide">
    Đóng tìm kiếm
  </button>
</div>
~~~

`autofocus` đúng với tác vụ nhập từ khóa. Tooltip hint nên giữ focus tại phần tử được giải thích. `popovertarget` tạo mối quan hệ giúp thứ tự Tab đi tới nội dung popup; lúc mở không có autofocus thì không mặc định nhảy vào phần tử đầu. Khi Escape, trình duyệt có thuật toán khôi phục focus phụ thuộc ngữ cảnh, không phải mọi cách ẩn đều có kết quả giống nhau.

**Bài 6:**

~~~html
<button type="button" id="hint-button"
        aria-describedby="static-help">
  Gợi ý
</button>
<p id="static-help">
  Bạn có thể dùng Tab để chuyển giữa các mục.
</p>

<div id="help-hint" popover="hint" role="tooltip">
  Nhấn Tab để đi tới phần tử tương tác tiếp theo.
</div>
~~~

~~~javascript
const trigger = document.querySelector("#hint-button");
const hint = document.querySelector("#help-hint");

if (trigger && hint && typeof hint.showPopover === "function") {
  const open = () => {
    if (!hint.matches(":popover-open")) {
      hint.showPopover({ source: trigger });
    }
  };
  const close = () => {
    if (hint.matches(":popover-open")) {
      hint.hidePopover();
    }
  };

  trigger.addEventListener("mouseenter", open);
  trigger.addEventListener("mouseleave", close);
  trigger.addEventListener("focus", open);
  trigger.addEventListener("blur", close);
}
~~~

Trong browser không hỗ trợ hint, kiểm tra fallback sang manual và đảm bảo listener đóng hoạt động; văn bản `static-help` không phụ thuộc script.

**Bài 7:** Sau (1), M mở. Sau (2), M và A mở. Sau (3), M và B mở, A thường đóng. Sau (4), B có thể đóng theo close request Escape nếu nó là auto đang ở vị trí phù hợp trong stack; M vẫn mở vì manual không tự phản ứng Escape. Cần kiểm tra focus và ngăn xếp trong browser thật.

**Bài 8:** `popovertarget="help"` không trỏ đến `id="helper"`, nên nút không điều khiển popup như muốn; trong form, nút thiếu `type="button"` nên có thể submit form ngoài ý định. Sửa:

~~~html
<form action="/tim-kiem" method="get">
  <label for="query-answer">Từ khóa</label>
  <input id="query-answer" name="q">

  <button type="button" popovertarget="helper">
    Xem trợ giúp
  </button>

  <div id="helper" popover="auto">
    <p>Trợ giúp nhập từ khóa.</p>
    <button type="button" popovertarget="helper"
            popovertargetaction="hide">
      Đóng trợ giúp
    </button>
  </div>

  <button type="submit">Tìm kiếm</button>
</form>
~~~

Trong Console: `document.querySelector("#helper").matches(":popover-open")` trả true khi popup đang mở và false khi đã đóng. Thử Tab, Enter và Escape để kiểm tra hành vi thật.

**Bài 9:** Một lời giải rút gọn:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ba kiểu popover</title>
  </head>
  <body>
    <main>
      <h1>Ba kiểu popover</h1>
      <p>Thông tin cốt lõi vẫn nằm trong HTML ban đầu.</p>

      <button type="button" popovertarget="auto-answer">
        Tùy chọn
      </button>
      <div id="auto-answer" popover="auto">
        <p>Bảng tùy chọn có light-dismiss.</p>
        <button type="button" popovertarget="auto-answer"
                popovertargetaction="hide">Đóng tùy chọn</button>
      </div>

      <button type="button" popovertarget="manual-answer">
        Ghi chú
      </button>
      <aside id="manual-answer" popover="manual">
        <p>Ghi chú không tự đóng khi click ngoài.</p>
        <button type="button" popovertarget="manual-answer"
                popovertargetaction="hide">Đóng ghi chú</button>
      </aside>

      <p id="hint-answer-static">
        Hint bổ sung lời giải thích khi hover hoặc focus.
      </p>
      <button type="button" id="hint-answer-trigger"
              aria-describedby="hint-answer-static">
        Gợi ý
      </button>
      <div id="hint-answer" popover="hint" role="tooltip">
        Hint không tự đóng auto đang mở.
      </div>
    </main>
    <script>
      const trigger = document.querySelector("#hint-answer-trigger");
      const hint = document.querySelector("#hint-answer");
      if (trigger && hint && typeof hint.showPopover === "function") {
        const open = () => {
          if (!hint.matches(":popover-open")) {
            hint.showPopover({ source: trigger });
          }
        };
        const close = () => {
          if (hint.matches(":popover-open")) hint.hidePopover();
        };
        trigger.addEventListener("mouseenter", open);
        trigger.addEventListener("mouseleave", close);
        trigger.addEventListener("focus", open);
        trigger.addEventListener("blur", close);
      }
    </script>
  </body>
</html>
~~~

Không có CSS, các nút và nội dung HTML vẫn có ngữ nghĩa. Không có JS, auto/manual khai báo vẫn dùng được trong browser hỗ trợ, trong khi hint không tự mở; đoạn `hint-answer-static` vẫn giải thích mục đích. Nếu browser chưa hỗ trợ hint, nó có thể rơi về manual nên cần kiểm thử light-dismiss/Escape; các listener hide khi rời trigger vẫn giúp ích khi API chung được hỗ trợ.

## 20. Nguồn tham khảo kỹ thuật

Các quy tắc popover, đặc biệt `hint` và điều hướng focus, có thể khác nhau theo phiên bản trình duyệt. Khi triển khai, nên đối chiếu tài liệu chuẩn cập nhật:

- [WHATWG HTML Standard — Popover](https://html.spec.whatwg.org/multipage/popover.html): ba trạng thái, ngăn xếp mở/đóng, focus, các API và sự kiện.
- [MDN — Thuộc tính HTML popover](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/popover): giá trị `auto`, `manual`, `hint` và hành vi light-dismiss.
- [MDN — Using the Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API/Using): ví dụ khai báo, trợ năng, ngăn xếp auto/hint và tương thích.
- [MDN — HTMLButtonElement.popoverTargetElement](https://developer.mozilla.org/en-US/docs/Web/API/HTMLButtonElement/popoverTargetElement): quan hệ nút kích hoạt với popup và thứ tự focus.
- [MDN — HTMLElement.showPopover()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/showPopover): mở popup bằng JavaScript, `source` và kiểm tra ngoại lệ.

Các địa chỉ `/html/...` và `/js/...` trong mã ví dụ là **đường dẫn minh họa**, cần được triển khai nếu dùng trong ứng dụng thật.

## Ghi nhớ

- **`auto`** dành cho lớp nổi có thể light-dismiss, phản ứng với close request như Escape và thường đóng các auto khác không phải ancestor. `popover` rỗng tương đương `auto`.
- **`manual`** không tự light-dismiss, không tự đóng do Escape hoặc do auto khác mở; phải có cách đóng chủ động bằng nút khai báo hoặc JavaScript.
- **`hint`** có light-dismiss/Escape và thường đóng hint khác, **nhưng không tự đóng auto đang mở**. Bản thân `popover="hint"` **không kích hoạt hover**; cần cơ chế mở thích hợp, đồng thời kiểm tra hỗ trợ browser và fallback manual.
- Dùng **`popovertarget` và `popovertargetaction`** để điều khiển khai báo với `toggle`, `show`, `hide`; đặt `type="button"` khi nút không có nhiệm vụ gửi form.
- **Thứ tự Tab, chuyển focus và khôi phục focus là ba việc khác nhau.** Quan hệ invoker giúp điều hướng; `autofocus` chỉ nên dùng có chủ đích; popover không tự làm modal hay focus trap.
- `popover` không tự gán role menu/dialog/tooltip. Chọn HTML/ARIA theo nội dung, có nhãn và điểm đóng rõ; chỉ dùng `role="tooltip"` cho gợi ý không tương tác thích hợp.
- Giữ **nội dung thiết yếu trong HTML gốc**, không lệ thuộc vào hover, CSS hay JavaScript. Thử click, Tab, Escape, trình đọc màn hình, nhiều popover và trình duyệt không hỗ trợ hint trước khi đưa vào sản phẩm.
