# Hành vi đóng, phím Escape và tương tác ngoài vùng nổi

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **đóng tường minh**, **yêu cầu đóng** và **tự đóng khi tương tác bên ngoài** (*light dismiss*) đối với các vùng nội dung nổi.
2. Xác định hành vi của `popover="auto"`, `popover="manual"` và cách dùng `popovertarget`/`popovertargetaction` để mở hoặc đóng vùng nổi mà không cần viết sự kiện `click` thủ công.
3. Phân biệt `<dialog>` được mở bằng `showModal()` với `show()`, đặc biệt về nền trang, focus, phím Escape và thao tác nhấp bên ngoài.
4. Sử dụng thuộc tính `closedby` của `<dialog>` theo những mức cho phép yêu cầu đóng; hiểu giới hạn hỗ trợ giữa trình duyệt và cung cấp nút đóng rõ ràng.
5. Nhận diện đúng các sự kiện `cancel`, `close` của dialog và `beforetoggle`/`toggle` của popover, không nhầm việc đóng với việc gửi biểu mẫu hoặc điều hướng.
6. Thiết kế nút đóng, tên vùng nổi và trình tự bàn phím dễ tiếp cận; không chặn Escape tùy tiện hoặc dựa vào việc nhấp ngoài làm phương án duy nhất.
7. Kiểm thử trên DOM, DevTools, bàn phím, thiết bị cảm ứng và khi JavaScript/CSS tải chậm hoặc không hoạt động.

Đây là bài thuộc chương **Tương tác khai báo** trong module **WEB_HTML**. Mục tiêu chung của module là xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên. Vùng nổi là một ví dụ quan trọng: nếu dùng đúng tính năng sẵn có của HTML, trình duyệt có thể giúp quản lý cách mở/đóng, tương tác bên ngoài và phím Escape mà không buộc ứng dụng phải tự viết toàn bộ logic chuột, bàn phím và focus.

## 1. “Đóng vùng nổi” không phải lúc nào cũng là cùng một thao tác

Một trang học HTML có thể dùng nhiều loại nội dung tạm thời:

- **Bảng gợi ý thuật ngữ** chỉ cần đọc nhanh rồi tiếp tục nội dung.
- **Bảng chọn tùy chọn** không bắt người dùng hoàn tất bước quan trọng.
- **Hộp thoại xác nhận xóa** yêu cầu người dùng đưa ra quyết định.
- **Hộp thoại chỉnh sửa** chứa biểu mẫu cần chú ý.
- **Khối chi tiết** trong nội dung bài học có thể tự mở/thu gọn.

Nhìn bề ngoài chúng đều “nổi” hoặc “có thể đóng”, nhưng nguyên tắc tương tác khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Đóng tường minh** (*explicit close*) | Người dùng kích hoạt nút Đóng/Hủy, hoặc mã gọi API đóng. | Nhấn “Đóng” trong hộp trợ giúp. |
| **Yêu cầu đóng** (*close request*) | Môi trường gửi một yêu cầu đóng như phím Escape; phần tử có thể tiếp nhận hoặc từ chối theo cơ chế hỗ trợ. | Nhấn Escape khi dialog modal đang mở. |
| **Đóng khi tương tác bên ngoài** (*light dismiss*) | Một thao tác phù hợp bên ngoài vùng nổi khiến vùng đó ẩn/đóng theo quy tắc native. | Nhấp ra ngoài popover tự động. |
| **Bỏ qua thao tác ngoài** | Nhấp/chạm ngoài không đóng vùng nổi. | Popover thủ công cần người dùng chọn “Đóng”. |
| **Ẩn nội dung bằng CSS** | Chỉ thay đổi trình bày, không nhất thiết thực hiện đầy đủ quy trình đóng native. | Đặt `display: none` lên một thành phần tùy biến. |

Điểm cần nhớ: **phím Escape, nhấp bên ngoài và nút Đóng là ba đường tương tác khác nhau**. Chúng có thể dẫn đến cùng kết quả “vùng không còn mở”, nhưng không nhất thiết phát sinh cùng loại sự kiện, cùng thay đổi focus hoặc cùng cập nhật trạng thái.

### Câu hỏi cần trả lời trước khi chọn phần tử

1. Nội dung có **chặn người dùng tương tác với phần còn lại của trang** không?
2. Người dùng có cần hoàn thành một quyết định trước khi trở lại trang không?
3. Việc nhấp ngoài có phải tín hiệu hợp lý để bỏ qua nội dung này không?
4. Nhấn Escape có được coi là “Hủy/Đóng” không?
5. Người dùng bàn phím có thể **tìm và kích hoạt nút đóng** không?
6. Khi vùng đóng, focus có trở về vị trí hợp lý không?

Không nên chọn `<dialog>` hoặc `popover` chỉ vì hình thức trông giống nhau. Hãy chọn theo **ý nghĩa và mô hình tương tác**.

## 2. Bản đồ hành vi: popover, dialog và details

| Cấu trúc | Mục đích thường gặp | Escape | Nhấp ngoài | Tương tác với nền trang |
| --- | --- | --- | --- | --- |
| `popover="auto"` | Trợ giúp, bảng chọn hoặc thông tin tạm thời không modal | Thường ẩn theo hành vi native | **Light dismiss** | Thường vẫn có thể tương tác với nền |
| `popover="manual"` | Vùng nổi cần điều khiển đóng rõ ràng | Không có light-dismiss tự động của chế độ auto | Không tự ẩn chỉ vì nhấp ngoài | Không biến phần nền thành inert |
| `popover="hint"` | Gợi ý tạm thời, thường ngắn; tính năng nâng cao | Có cơ chế light dismiss khi được hỗ trợ | Có cơ chế light dismiss khi được hỗ trợ | Không modal |
| `<dialog>` với `showModal()` | Hộp thoại modal cần sự chú ý | Thường là **yêu cầu đóng** | **Không tự đóng theo mặc định** | Nền trang trở thành inert trong ngữ cảnh modal |
| `<dialog>` với `show()` | Hộp thoại không modal | Không nên giả định Escape luôn đóng | Không mặc định light dismiss | Có thể tiếp tục tương tác với nền |
| `<details>`/`<summary>` | Nội dung mở rộng trong luồng tài liệu | Không có quy tắc chung “Escape luôn thu gọn” | Không tự thu gọn | Nội dung vẫn ở luồng trang |

Bảng trên mô tả **hành vi native cơ bản**. Khả năng hỗ trợ `popover="hint"` hoặc `closedby`, tương tác khi nhiều vùng cùng mở và cách trình duyệt xử lý focus cần được kiểm tra trong các phiên bản mục tiêu.

Một quy tắc chọn nhanh:

- Muốn **vùng thông tin tạm thời, nhẹ, nhấp ngoài/Escape có thể ẩn**: cân nhắc `popover="auto"`.
- Muốn **vùng nổi không tự ẩn** chỉ vì người dùng chạm ngoài: cân nhắc `popover="manual"`, nhưng phải cung cấp cách đóng.
- Muốn **hộp thoại modal có nền không thể tương tác**: dùng `<dialog>` mở bằng `showModal()`, kèm nút đóng/hủy.
- Muốn **mở rộng nội dung ngay trong bài đọc**: thường chọn `<details>`.

## 3. Popover tự động: nhấp ngoài và Escape có thể ẩn vùng nổi

HTML cung cấp thuộc tính `popover` cho phép trình duyệt quản lý một vùng nổi. Ví dụ **không cần JavaScript**:

~~~html
<button
  type="button"
  popovertarget="html-help"
  popovertargetaction="toggle">
  Giải thích thuật ngữ DOM
</button>

<div id="html-help" popover="auto">
  <h2>DOM là gì?</h2>
  <p>
    Document Object Model là mô hình đối tượng được trình duyệt
    tạo từ tài liệu để mã có thể đọc và thay đổi cấu trúc trang.
  </p>
  <button
    type="button"
    popovertarget="html-help"
    popovertargetaction="hide">
    Đóng giải thích
  </button>
</div>
~~~

Khi trình duyệt hỗ trợ Popover API:

1. Nhấn nút **Giải thích thuật ngữ DOM** để mở/đóng popover.
2. Nhấp/chạm tại vị trí phù hợp **bên ngoài** popover sẽ kích hoạt light dismiss.
3. Nhấn **Escape** khi popover auto đang là vùng liên quan có thể yêu cầu ẩn nó.
4. Nút **Đóng giải thích** bên trong thực hiện thao tác ẩn **tường minh**.

Trong đoạn mã:

| Phần tử/thuộc tính | Vai trò |
| --- | --- |
| `popover="auto"` | Khai báo vùng có cơ chế tự ẩn khi thao tác bên ngoài hoặc yêu cầu đóng phù hợp. |
| `id="html-help"` | ID của vùng nổi để nút điều khiển tham chiếu. |
| `popovertarget="html-help"` | Liên kết nút với vùng popover, dùng **ID không có dấu #**. |
| `popovertargetaction="toggle"` | Nếu đang ẩn thì hiện; nếu đang hiện thì ẩn. |
| `popovertargetaction="hide"` | Chỉ yêu cầu ẩn, không mở lại khi đang đóng. |
| `type="button"` | Ngăn nút vô tình trở thành submit khi được đưa vào một `<form>`. |

### Tên và nội dung của popover

`popover` là một **cơ chế hiển thị/tương tác**, không tự chuyển mọi phần tử thành “dialog modal” hoặc “menu ARIA hoàn chỉnh”. Vì vậy:

- Viết tiêu đề có ý nghĩa nếu bảng trợ giúp có nội dung dài.
- Đặt nội dung theo thứ tự DOM dễ đọc.
- Không tự thêm `role="menu"` nếu không xây đủ quy tắc bàn phím của menu.
- Đừng biến một popover chỉ chứa một câu hướng dẫn thành hộp thoại modal cản trở toàn trang.

### Popover auto không làm phần nền thành inert

Khi popover auto mở, nội dung chính của trang **không mặc nhiên trở thành inert** như khi một dialog modal mở. Người dùng có thể tương tác với nội dung khác; chính việc tương tác bên ngoài phù hợp sẽ khiến popover auto ẩn đi.

Đây là khác biệt quan trọng giữa **light dismiss** và **modal**: một vùng có thể đóng khi nhấp ngoài nhưng không có nghĩa nó buộc người dùng phải ở bên trong.

## 4. Ba hành động khai báo với `popovertargetaction`

`popovertargetaction` hỗ trợ các giá trị:

| Giá trị | Hành vi khi kích hoạt nút |
| --- | --- |
| `toggle` | Chuyển trạng thái: đóng nếu đang mở, mở nếu đang đóng. |
| `show` | Chỉ yêu cầu mở popover. |
| `hide` | Chỉ yêu cầu đóng popover. |

Ví dụ ba nút cho một popover:

~~~html
<button type="button"
        popovertarget="shortcut-panel"
        popovertargetaction="show">
  Mở danh sách phím tắt
</button>

<button type="button"
        popovertarget="shortcut-panel"
        popovertargetaction="toggle">
  Bật/tắt danh sách
</button>

<div id="shortcut-panel" popover="auto">
  <h2>Phím tắt tham khảo</h2>
  <p>Tab: di chuyển focus. Enter: kích hoạt điều khiển phù hợp.</p>

  <button type="button"
          popovertarget="shortcut-panel"
          popovertargetaction="hide">
    Đóng danh sách
  </button>
</div>
~~~

Nếu không khai báo `popovertargetaction` trên một nút `popovertarget` hợp lệ, hành động mặc định thường là `toggle`. Tuy nhiên, **viết tường minh** giúp người bảo trì hiểu ý định; đặc biệt nút “Đóng” nên dùng `hide` để không vô tình mở lại.

### Vì sao không cần tự nghe click cho trường hợp này?

Không cần viết:

~~~js
openButton.addEventListener("click", () => {
  panel.style.display = "block";
});
~~~

chỉ để làm vùng nổi xuất hiện. Khi dùng `popover`/`popovertarget` đúng cách, trình duyệt xử lý hiển thị, light dismiss và các tương tác native liên quan. CSS có thể trang trí sau mà không phải là cơ chế quyết định trạng thái mở/đóng.

Điều này không có nghĩa **mọi** tương tác đều có thể khai báo không cần mã. Nếu vùng nổi cần lưu dữ liệu, xác nhận hành động hoặc lấy kết quả từ server, phần nghiệp vụ vẫn cần xử lý riêng.

## 5. Popover thủ công: không tự đóng vì Escape hoặc nhấp ngoài

Nếu muốn một vùng nổi **tiếp tục mở** trong khi người dùng thao tác với nội dung khác, có thể dùng:

~~~html
<button type="button"
        popovertarget="working-notes"
        popovertargetaction="show">
  Mở ghi chú thao tác
</button>

<aside id="working-notes" popover="manual">
  <h2>Ghi chú thao tác</h2>
  <p>
    Bạn có thể tiếp tục đọc tài liệu khi bảng ghi chú đang hiển thị.
  </p>

  <button type="button"
          popovertarget="working-notes"
          popovertargetaction="hide">
    Đóng ghi chú
  </button>
</aside>
~~~

Điểm khác:

- `popover="manual"` **không sử dụng light dismiss tự động** như auto khi nhấp bên ngoài.
- **Không kỳ vọng Escape tự đóng** một manual popover nếu không có cơ chế bổ sung do ứng dụng thiết kế.
- Muốn đóng, người dùng có thể kích hoạt nút khai báo `popovertargetaction="hide"` hoặc ứng dụng dùng API.
- Vùng manual vẫn là **nonmodal**; không khóa nền trang.

### Không dùng manual chỉ để “chặn người dùng thoát”

`manual` không phải cách tạo hộp thoại buộc người dùng xác nhận quyết định. Nếu yêu cầu ngữ nghĩa là **modal dialog**, hãy dùng `<dialog>` với cơ chế phù hợp, thay vì cố dùng manual popover cộng nhiều lớp JavaScript chặn click/Tab.

Với manual popover, nút đóng phải dễ tìm, đọc được bằng trình đọc màn hình và dùng được bằng bàn phím. Nếu nội dung là thông báo cần lưu lại, cân nhắc vị trí trong luồng tài liệu hoặc vùng trạng thái thay vì một popover khó tìm.

### Có nên tự nghe phím Escape để đóng manual popover?

Có thể, nếu thiết kế thực sự yêu cầu; nhưng **đừng gắn listener toàn trang cho mọi phím Escape mà không kiểm tra ngữ cảnh**. Ví dụ không nên:

~~~js
document.addEventListener("keydown", () => {
  document.querySelectorAll("[popover]").forEach((panel) => {
    panel.hidePopover();
  });
});
~~~

Mã trên phản ứng với **mọi phím**, không chỉ Escape; có thể gọi API lên vùng chưa mở hoặc không hỗ trợ; cũng có thể đóng những vùng không thuộc tương tác hiện tại.

Nếu cần bổ sung Escape cho một vùng cụ thể, hãy giới hạn theo trạng thái hiện tại, đối tượng đang hoạt động và thiết kế focus, đồng thời tránh tranh chấp với hộp thoại modal đang mở. **Với auto popover, trước tiên tận dụng hành vi native**.

## 6. Popover hint và nhiều vùng nổi

Một số trình duyệt hiện đại hỗ trợ `popover="hint"` cho các thông tin gợi ý tạm thời. Đây là khả năng nâng cao của Popover API, có cơ chế light dismiss nhưng có quan hệ ưu tiên/đóng với các popover khác **khác auto**.

~~~html
<button type="button"
        popovertarget="term-hint"
        popovertargetaction="toggle">
  Thuật ngữ: semantic HTML
</button>

<div id="term-hint" popover="hint">
  Semantic HTML dùng các phần tử phản ánh đúng ý nghĩa nội dung.
</div>
~~~

**Lưu ý tương thích:** Hỗ trợ `hint` có thể khác giữa trình duyệt/phiên bản. Trong ứng dụng cần bao phủ môi trường rộng, không xây chức năng thiết yếu chỉ dựa trên `hint` khi chưa thử trên các trình duyệt mục tiêu; `auto` và nút đóng tường minh thường là điểm bắt đầu dễ kiểm chứng hơn.

Không cần đi sâu thuật toán thứ tự vùng nổi trong bài này, nhưng hãy nhớ:

1. Khi có nhiều popover auto cùng cấp, việc mở vùng mới có thể làm ẩn vùng đang mở theo quy tắc native.
2. Một số popover có quan hệ cha–con hoặc mời gọi qua phần tử điều khiển; cách đóng không giống danh sách vùng độc lập hoàn toàn.
3. Escape thường xử lý vùng nổi có liên quan **ở trên cùng** trước, không phải phát một lệnh “đóng tất cả” tự viết.
4. Popover manual có thể tồn tại đồng thời với vùng auto; không nên mặc định nó tự ẩn theo chính sách auto.

Hãy thử tình huống nhiều vùng nổi thực tế và tránh lồng các bảng chọn một cách không cần thiết.

## 7. Dialog: mở không modal hay modal quyết định cách đóng

`<dialog>` là phần tử HTML dành cho hộp thoại. Hai phương thức mở phổ biến có ý nghĩa khác nhau.

### 7.1. `show()` tạo dialog không modal

~~~html
<button type="button" id="open-info">Mở thông tin</button>

<dialog id="info-dialog" aria-labelledby="info-title">
  <h2 id="info-title">Thông tin bài học</h2>
  <p>Bài này hướng dẫn ngữ nghĩa và khả năng tiếp cận của HTML.</p>
  <button type="button" id="close-info">Đóng</button>
</dialog>
~~~

~~~js
const infoDialog = document.getElementById("info-dialog");
document.getElementById("open-info").addEventListener("click", () => {
  if (!infoDialog.open) infoDialog.show();
});
document.getElementById("close-info").addEventListener("click", () => {
  infoDialog.close();
});
~~~

`show()` làm dialog hiển thị **không modal**. Nền trang không tự trở thành inert. Không nên mặc định nhấn Escape hoặc nhấp bên ngoài sẽ đóng một dialog không modal; muốn hành vi rõ ràng, cung cấp nút đóng hoặc thiết lập cơ chế được hỗ trợ.

### 7.2. `showModal()` tạo dialog modal

~~~html
<button type="button" id="open-confirm">Mở hộp thoại</button>

<dialog id="confirm-dialog" aria-labelledby="confirm-title">
  <h2 id="confirm-title">Xác nhận thao tác</h2>
  <p>Bạn có chắc muốn rời bản nháp này không?</p>
  <form method="dialog">
    <button type="submit" value="cancel">Hủy</button>
    <button type="submit" value="confirm">Tiếp tục</button>
  </form>
</dialog>
~~~

~~~js
const confirmDialog = document.getElementById("confirm-dialog");

document.getElementById("open-confirm").addEventListener("click", () => {
  if (!confirmDialog.open) {
    confirmDialog.showModal();
  }
});
~~~

Khi `showModal()` mở dialog:

- Dialog được đưa vào lớp hiển thị đặc biệt (*top layer*) với vùng nền `::backdrop` có thể được trang trí.
- Các phần khác của tài liệu thường trở thành **inert** đối với tương tác của người dùng trong ngữ cảnh modal, không chỉ đơn thuần bị che bởi CSS.
- Trình duyệt thực hiện hành vi quản lý focus cho modal; ứng dụng vẫn phải kiểm tra focus ban đầu và khi đóng.
- **Escape thường gửi yêu cầu đóng** dialog modal, có thể kích hoạt sự kiện `cancel`.
- **Nhấp ra ngoài dialog không tự động đóng theo hành vi modal mặc định**, trừ khi cơ chế hỗ trợ hoặc thiết kế có yêu cầu khác.

`showModal()` phù hợp khi người dùng đang cần xử lý một quyết định, một biểu mẫu hoặc một tác vụ tạm thời trước khi trở lại nội dung chính.

### 7.3. Đừng dùng mỗi thuộc tính `open` để “giả lập modal”

~~~html
<!-- Không biến dialog thành modal đúng nghĩa chỉ bằng open -->
<dialog open>
  <p>Thông báo quan trọng.</p>
</dialog>
~~~

Thuộc tính `open` biểu thị dialog đang mở, nhưng **không tự tạo mô hình modal** giống `showModal()`. Tránh thêm/xóa `open` bằng script như cách duy nhất để tạo modal và kỳ vọng Escape, backdrop, focus và inert hoạt động đầy đủ.

## 8. Phím Escape trên dialog: yêu cầu đóng và sự kiện cancel

Với dialog modal, khi người dùng nhấn Escape trong ngữ cảnh phù hợp, trình duyệt có thể gửi một **close request**. Hành vi thường gặp:

~~~text
Người dùng nhấn Escape
            │
            ▼
Trình duyệt gửi yêu cầu đóng modal dialog
            │
            ▼
Sự kiện cancel trên <dialog>
            │
       preventDefault()?
         ┌───┴───┐
        Có      Không
         │         │
   Giữ dialog      ▼
       mở       Dialog đóng
                    │
                    ▼
              Sự kiện close
~~~

Ví dụ quan sát:

~~~js
const dialog = document.getElementById("confirm-dialog");

dialog.addEventListener("cancel", (event) => {
  console.log("Nhận yêu cầu đóng:", event.type);
  // Không gọi preventDefault(): cho phép Escape đóng.
});

dialog.addEventListener("close", () => {
  console.log("Dialog đã đóng:", dialog.returnValue);
});
~~~

Trong luồng này:

- `cancel` là sự kiện **có thể hủy** trong ngữ cảnh yêu cầu đóng.
- `event.preventDefault()` ở `cancel` có thể ngăn lần đóng đó.
- `close` thông báo dialog **đã đóng**; không phải sự kiện “hỏi xem có được đóng không”.
- Nhấn Escape có thể đóng mà **không đi qua một nút submit** trong hộp thoại.

### Vì sao không nên chặn Escape một cách tùy tiện?

Ví dụ:

~~~js
dialog.addEventListener("cancel", (event) => {
  event.preventDefault(); // Chặn Escape và các close request phù hợp.
});
~~~

Nếu không có lý do và phương án thay thế rõ ràng, điều này khiến người dùng bàn phím khó thoát hộp thoại. Người dùng quen với Escape thường kỳ vọng đóng/hủy một tác vụ tạm thời.

Nếu biểu mẫu có thay đổi chưa lưu, có thể cân nhắc:

1. Cung cấp nút **Hủy/Đóng** hiển thị.
2. Thông báo trạng thái dữ liệu chưa lưu theo cách không đánh lừa người dùng.
3. Nếu cần xác nhận trước khi bỏ thay đổi, thiết kế một luồng xác nhận rõ ràng, không chỉ **khóa Escape vô hạn**.
4. Đảm bảo vẫn có đường thoát bằng bàn phím và thiết bị cảm ứng.

Không dùng việc chặn Escape làm một biện pháp bảo mật; người dùng vẫn có thể đóng tab, điều hướng hoặc gửi request khác.

## 9. Thuộc tính `closedby` của dialog: điều khiển nguồn có thể đóng

HTML hiện đại có thuộc tính `closedby` dành cho `<dialog>`. Nó mô tả loại hành vi mà dialog cho phép **người dùng đóng**. Đây là tính năng cần kiểm tra hỗ trợ theo trình duyệt/phiên bản: nếu môi trường không hỗ trợ, thuộc tính có thể bị bỏ qua và dialog dùng hành vi cũ.

Các giá trị cần biết:

| Giá trị `closedby` | Ý nghĩa |
| --- | --- |
| `any` | Cho phép yêu cầu đóng và thao tác đóng nhẹ khi tương tác bên ngoài (*light dismiss*) trong môi trường hỗ trợ. |
| `closerequest` | Cho phép **yêu cầu đóng** như Escape, nhưng không có light dismiss từ thao tác bên ngoài. |
| `none` | Không cho người dùng đóng qua các cơ chế native close request/light dismiss đó; vẫn có thể đóng **tường minh**. |
| `auto` hoặc không khai báo | Hành vi mặc định phụ thuộc cách dialog được mở, không phải lúc nào cũng giống một giá trị cố định. |

### 9.1. `closedby="any"`: modal có thể đóng khi nhấp ngoài

~~~html
<dialog id="quick-help" closedby="any" aria-labelledby="quick-help-title">
  <h2 id="quick-help-title">Trợ giúp nhanh</h2>
  <p>Nhấn Escape, nhấp ngoài hộp hoặc chọn Đóng khi được hỗ trợ.</p>
  <form method="dialog">
    <button type="submit" value="close">Đóng</button>
  </form>
</dialog>
~~~

Khi mở bằng `showModal()` trong một trình duyệt hỗ trợ thuộc tính:

- Escape có thể gửi yêu cầu đóng.
- Tương tác phù hợp **ngoài vùng hộp thoại** có thể gây light dismiss.
- Nút Đóng **vẫn cần có** để người dùng có cách đóng rõ ràng.

Không nên coi việc viết `closedby="any"` là bảo đảm tuyệt đối cho mọi trình duyệt. Với môi trường chưa hỗ trợ, modal có thể vẫn đóng bằng Escape nhưng **không tự đóng khi nhấp ngoài**.

### 9.2. `closedby="closerequest"`: Escape có thể đóng, nhấp ngoài không

~~~html
<dialog id="edit-settings" closedby="closerequest">
  <h2>Chỉnh sửa cài đặt</h2>
  <p>Nhấp ngoài không phải là thao tác Hủy.</p>
  <form method="dialog">
    <button type="submit" value="cancel">Hủy</button>
  </form>
</dialog>
~~~

Cách này phù hợp khi việc nhấp ngoài có thể xảy ra do vô ý và tác giả không muốn biến hành động đó thành quyết định đóng.

### 9.3. `closedby="none"`: vẫn cần nút thoát

~~~html
<dialog id="must-read" closedby="none">
  <h2>Thông báo cần đọc</h2>
  <p>Bạn có thể chọn Đóng sau khi đọc.</p>
  <form method="dialog">
    <button type="submit" value="acknowledged">Đóng thông báo</button>
  </form>
</dialog>
~~~

`closedby="none"` **không có nghĩa dialog vĩnh viễn không thể đóng**: nút đóng tường minh và các API đóng vẫn có thể hoạt động theo quy tắc phù hợp.

**Cảnh báo thiết kế:** Hạn chế Escape thường làm giảm khả năng thoát cho người dùng. Chỉ dùng khi có lý do mạnh, có hành động đóng rõ, và đã kiểm tra tương tác. Hỗ trợ trình duyệt có thể khác nhau nên không dựa vào `none` như cơ chế bắt buộc người dùng hoàn thành tác vụ nhạy cảm.

### 9.4. `closedby="auto"` không giống `popover="auto"`

Theo mô hình `closedby`:

- Dialog được mở bằng `showModal()`, khi `closedby` là `auto`, thường có hành vi tương đương **cho phép close request**, không mặc nhiên light dismiss khi nhấp ngoài.
- Dialog được mở **không modal** bằng `show()` hoặc chỉ có `open`, khi `closedby` là `auto` thường tương đương **không tự chấp nhận** những cơ chế close request/light dismiss đó.

Đừng suy luận từ chữ `auto` rằng dialog sẽ xử lý nhấp ngoài giống `popover="auto"`. Hai thuộc tính áp dụng cho **hai cơ chế khác nhau**.

## 10. Nhấp ngoài vùng nổi: hiểu đúng “outside”

Với popover auto, nhấp bên ngoài là một phần của hành vi light dismiss native. Với dialog modal, nhấp bên ngoài vùng hiển thị thường rơi vào **backdrop**; nhưng backdrop **không phải nút Đóng mặc định**.

### 10.1. Popover auto: nhấp ngoài có thể ẩn

~~~html
<button type="button" popovertarget="terms">Thuật ngữ</button>
<div id="terms" popover="auto">
  <p>HTML có các phần tử mang ngữ nghĩa cho nội dung.</p>
</div>
~~~

Khi popover mở, người dùng có thể nhấp vào một chỗ phù hợp bên ngoài, và trình duyệt quản lý việc ẩn. Không cần gắn một listener trên `document` để tự so sánh `event.target` cho ca phổ biến này.

### 10.2. Dialog modal: backdrop không tự là light dismiss

~~~html
<dialog id="notice">
  <p>Nội dung cần bạn chú ý.</p>
  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>
~~~

Khi mở bằng `showModal()`, phần nền có thể được trang trí:

~~~css
dialog::backdrop {
  background: rgb(0 0 0 / 0.5);
}
~~~

CSS này chỉ làm nền tối hơn, **không tự biến nhấp ngoài thành đóng dialog**. Nếu muốn light dismiss và môi trường mục tiêu hỗ trợ, hãy cân nhắc `closedby="any"`. Luôn giữ nút đóng rõ ràng.

### 10.3. Vì sao không nên tự viết “nhấp ngoài thì đóng tất cả”?

Mã dạng:

~~~js
document.addEventListener("click", () => {
  closeEveryOverlay();
});
~~~

có thể gây:

- Nhấp **bên trong** vùng nổi cũng bị hiểu nhầm là nhấp ngoài.
- Nhấp nút mở làm vùng nổi vừa mở đã đóng ngay trong cùng chuỗi sự kiện.
- Nhiều vùng nổi lồng nhau bị đóng sai thứ tự.
- Tranh chấp với hành vi native của popover hoặc dialog.
- Tác vụ trong dialog có thể bị bỏ dở mà không được người dùng dự định.
- Bỏ sót tình huống bàn phím và thiết bị cảm ứng.

Đừng dùng cách xử lý này khi trình duyệt đã có `popover="auto"` hoặc `closedby` đáp ứng yêu cầu. Nếu phải có fallback tương tác ngoài bằng JavaScript, cần thiết kế và kiểm thử riêng logic hit testing, trạng thái mở/đóng, thời điểm event, focus và những vùng nổi liên quan.

## 11. Đóng dialog bằng nút: `method="dialog"` và `returnValue`

Một phương án khai báo để đóng dialog là biểu mẫu có `method="dialog"`:

~~~html
<dialog id="delete-confirmation" aria-labelledby="delete-heading">
  <h2 id="delete-heading">Xóa bản nháp?</h2>
  <p>Thao tác này chỉ minh họa xác nhận; không xóa dữ liệu thật.</p>

  <form method="dialog">
    <button type="submit" value="cancel">Giữ bản nháp</button>
    <button type="submit" value="confirm">Xác nhận</button>
  </form>
</dialog>
~~~

Khi dialog đang mở, kích hoạt nút submit trong form `method="dialog"` thường đóng dialog và cập nhật `dialog.returnValue` từ `value` của submitter; **không gửi dữ liệu qua mạng chỉ vì phương thức dialog**.

~~~js
const confirmation = document.getElementById("delete-confirmation");

confirmation.addEventListener("close", () => {
  if (confirmation.returnValue === "confirm") {
    console.log("Người dùng đã chọn xác nhận.");
    // Nếu thật sự xóa dữ liệu, phải gửi yêu cầu riêng và kiểm tra quyền server.
  } else {
    console.log("Đóng/hủy hộp thoại.");
  }
});
~~~

### Phân biệt hành động đóng và hành động nghiệp vụ

Nếu người dùng chọn “Xác nhận xóa”, **dialog đóng** không có nghĩa backend đã xóa thành công. Khi tác vụ cần gọi server:

1. Nhận ý định người dùng rõ ràng.
2. Kiểm tra dữ liệu/quyền theo quy trình nghiệp vụ.
3. Chỉ thông báo “Đã xóa” sau khi có kết quả server phù hợp.
4. Nếu thao tác thất bại, cung cấp phản hồi và cách thử lại.

Tương tự, nút “Lưu” trong một dialog chứa form thật không thể chỉ gọi `close()` rồi tuyên bố dữ liệu đã được lưu.

### Escape có giống nút “Hủy” không?

Escape có thể đóng dialog mà **không kích hoạt một nút `method="dialog"`**. Vì vậy, không nên giả định `dialog.returnValue` luôn được đặt thành `"cancel"` khi Escape.

Một cách kiểm tra trong demo:

~~~js
function openForTest(dialog) {
  dialog.returnValue = ""; // Xóa giá trị cũ trong bản thử nghiệm.
  dialog.showModal();
}
~~~

Đoạn này tránh suy luận nhầm từ `returnValue` còn lại của lần mở trước. Khi người dùng dùng Escape, cần xem đó là đường **đóng/hủy không có xác nhận tường minh**, trừ khi ứng dụng đã định nghĩa luồng khác.

## 12. API và sự kiện: đóng khác yêu cầu đóng

### 12.1. API dành cho popover

Với một phần tử `<div id="help" popover="auto">`:

~~~js
const help = document.getElementById("help");

help.showPopover();   // Yêu cầu hiện.
help.hidePopover();   // Yêu cầu ẩn.
// help.togglePopover(); // Có thể chuyển trạng thái.
~~~

Những API này phục vụ quản lý popover, không phải API của dialog. Khi gọi bằng mã, cần kiểm tra **trạng thái hiện tại** và xử lý tình huống phần tử không được hỗ trợ hoặc không thể thực hiện chuyển trạng thái. Đừng gọi ẩn liên tiếp hoặc gọi show khi đang mở rồi mặc định sẽ luôn thành công.

### 12.2. Sự kiện `beforetoggle` và `toggle`

Popover cung cấp sự kiện để quan sát chuyển trạng thái:

~~~js
const help = document.getElementById("help");

help.addEventListener("beforetoggle", (event) => {
  console.log("Sắp chuyển:", event.oldState, "→", event.newState);
});

help.addEventListener("toggle", (event) => {
  console.log("Đã chuyển:", event.oldState, "→", event.newState);
});
~~~

Các trạng thái phổ biến là `"open"` và `"closed"`. Có thể dùng sự kiện để cập nhật thông báo hoặc trạng thái giao diện bổ sung, nhưng **không nên tự tái hiện toàn bộ logic đóng/mở native** khi nút `popovertarget` đã đảm nhiệm được việc đó.

Đừng mặc định `beforetoggle` luôn có thể bị hủy cho mọi chiều chuyển trạng thái; khả năng hủy và cách phát sự kiện phải được dùng theo quy tắc API được môi trường hỗ trợ.

### 12.3. API dành cho dialog

~~~js
const dialog = document.getElementById("confirm-dialog");

dialog.show();        // Mở không modal.
// dialog.showModal(); // Mở modal, dùng từ trạng thái hợp lệ.
dialog.close();       // Đóng tường minh.
~~~

`show()` và `showModal()` không nên gọi chồng lên trạng thái đang mở theo kiểu không tương thích; có thể phát sinh lỗi. Hãy kiểm tra `dialog.open` và mô hình đang sử dụng thay vì gọi bừa cả hai.

Trong môi trường hỗ trợ API mới, `dialog.requestClose()` có thể gửi **yêu cầu đóng** có thể đi qua cơ chế `cancel`, khác với `dialog.close()` là thao tác đóng tường minh. Nếu dùng, phải kiểm tra hỗ trợ:

~~~js
function requestDialogClose(dialog) {
  if (typeof dialog.requestClose === "function") {
    dialog.requestClose();
  } else {
    // Fallback theo thiết kế: đóng tường minh.
    dialog.close();
  }
}
~~~

Fallback trên **không tương đương hoàn toàn**: gọi `close()` trực tiếp không cho listener `cancel` cơ hội ngăn đóng giống một close request. Khi có dữ liệu chưa lưu, hãy thiết kế logic bảo vệ dữ liệu riêng thay vì nghĩ hai API giống hệt nhau.

### 12.4. Bảng so sánh sự kiện

| Sự kiện | Phần tử/ngữ cảnh | Thời điểm ý nghĩa |
| --- | --- | --- |
| `cancel` | `<dialog>` khi nhận yêu cầu đóng phù hợp | Có cơ hội ngăn yêu cầu đóng trước khi dialog đóng. |
| `close` | `<dialog>` | Dialog đã chuyển sang trạng thái đóng. |
| `beforetoggle` | Popover trong chuyển trạng thái được hỗ trợ | Trước khi ẩn/hiện; dữ liệu trạng thái cũ/mới hữu ích khi quan sát. |
| `toggle` | Popover trong chuyển trạng thái được hỗ trợ | Thông báo về thay đổi trạng thái hiển thị. |
| `click` | Nút/điều khiển | Hành động kích hoạt nút, **không phải bằng chứng duy nhất** về việc vùng đã đóng. |

Một lần đóng do Escape trên dialog không phải “nhấp nút Hủy”; một lần ẩn popover do nhấp ngoài cũng không phải “form được gửi”. Hãy chọn đúng sự kiện cho trạng thái bạn muốn quan sát.

## 13. Focus, thứ tự bàn phím và nền trang

### 13.1. Dialog modal cần được kiểm tra focus thực tế

Khi modal mở, người dùng bàn phím cần biết **đang ở trong hộp thoại** và có đường thoát. Trình duyệt hỗ trợ quản lý focus trong dialog modal, nhưng vị trí focus ban đầu, phần tử được chọn và quá trình phục hồi focus sau đóng cần được thử với nội dung thật.

Ví dụ:

~~~html
<dialog id="edit-name" aria-labelledby="edit-name-title">
  <h2 id="edit-name-title">Đổi tên hiển thị</h2>

  <label for="new-name">Tên mới</label>
  <input id="new-name" name="name" autocomplete="nickname">

  <form method="dialog">
    <button type="submit" value="cancel">Hủy</button>
  </form>
</dialog>
~~~

Nếu nội dung phức tạp và bạn có chủ đích muốn chọn vị trí focus ban đầu, có thể cân nhắc `autofocus` trên điều khiển phù hợp, nhưng không tự động focus một nút mang hậu quả nghiêm trọng. Ưu tiên trải nghiệm rõ ràng cho người dùng trình đọc màn hình và bàn phím.

### 13.2. Khi đóng, người dùng nên trở lại ngữ cảnh hợp lý

Một hành vi mong đợi là focus trở lại nút đã mở dialog hoặc điểm điều hướng có ý nghĩa. Môi trường hỗ trợ modal native thường có cơ chế phục hồi focus; nhưng nếu nút mở bị xóa khỏi DOM, giao diện thay đổi hoặc có nhiều lớp nổi, cần kiểm tra và xử lý phù hợp.

Đừng ép:

~~~js
document.body.focus();
~~~

như một cách “phục hồi focus” chung chung; `body` không phải lúc nào cũng là điểm focus tốt, và người dùng có thể mất vị trí công việc trước đó.

### 13.3. Popover không tự thành focus trap

Popover thường là nonmodal. Đừng tạo một vòng Tab giữ người dùng bên trong như dialog modal chỉ vì vùng nổi có màu nền và bóng đổ. Nếu thiết kế yêu cầu focus trap và chặn phần còn lại của trang, hãy xem xét chọn **dialog modal**.

Đối với popover trợ giúp:

- Nút mở có tên rõ nghĩa.
- Nội dung có thể đọc bằng bàn phím/công nghệ hỗ trợ.
- Nút Đóng có thể được kích hoạt không cần chuột.
- Người dùng không bị mất vị trí đọc khi vùng ẩn.

### 13.4. Escape và các lớp nổi cùng lúc

Khi modal dialog và popover cùng tồn tại, phím Escape có thể được xử lý theo **vùng nổi đang ưu tiên ở trên cùng**, phụ thuộc cấu trúc top layer và quy tắc native. Không nên dùng listener toàn tài liệu để đóng mọi vùng với một lần Escape:

~~~js
// Không nên: mọi lớp cùng bị đóng, bất kể vùng nào đang hoạt động.
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeAllDialogsAndPopovers();
  }
});
~~~

Với chức năng thông thường, để trình duyệt xử lý close request của các phần tử hỗ trợ. Nếu có yêu cầu đặc biệt, cần xác định vùng đang hoạt động, tránh can thiệp khi IME đang xử lý phím và giữ thứ tự đóng hợp lý.

## 14. Bản thực hành hoàn chỉnh: popover auto, manual và dialog

Mẫu sau dùng **một tài liệu HTML**. Popover auto/manual được điều khiển khai báo qua `popovertarget`; modal dialog được mở bằng `showModal()`. Thuộc tính `closedby="any"` giúp thử light dismiss của dialog trong môi trường hỗ trợ, nhưng **nút Đóng/Hủy vẫn luôn hiện diện**.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Kiểm thử hành vi đóng, Escape và nhấp ngoài vùng nổi.">
  <title>Thực hành đóng vùng nổi trong HTML</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    button { font: inherit; margin: 0.25rem; }
    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 3px;
    }

    [popover], dialog {
      max-width: min(90vw, 30rem);
      padding: 1rem;
      border: 2px solid #555;
      border-radius: 0.5rem;
      background: white;
      color: #111;
    }

    dialog::backdrop { background: rgb(0 0 0 / 0.5); }
    pre { white-space: pre-wrap; }
  </style>
</head>
<body>
  <main>
    <h1>Kiểm tra đóng vùng nổi</h1>
    <p>
      Thử chuột, cảm ứng, Tab và Escape.
      Trong mọi trường hợp, hãy tìm nút Đóng/Hủy tường minh.
    </p>

    <section aria-labelledby="auto-title">
      <h2 id="auto-title">1. Popover tự đóng</h2>
      <button
        type="button"
        popovertarget="auto-panel"
        popovertargetaction="toggle">
        Mở trợ giúp nhanh
      </button>

      <div id="auto-panel" popover="auto">
        <h3>Trợ giúp nhanh</h3>
        <p>
          Popover auto thường ẩn khi bạn nhấp ngoài
          hoặc nhấn Escape trong ngữ cảnh phù hợp.
        </p>
        <button
          type="button"
          popovertarget="auto-panel"
          popovertargetaction="hide">
          Đóng trợ giúp
        </button>
      </div>
    </section>

    <section aria-labelledby="manual-title">
      <h2 id="manual-title">2. Popover thủ công</h2>
      <button
        type="button"
        popovertarget="manual-panel"
        popovertargetaction="show">
        Mở ghi chú thao tác
      </button>

      <aside id="manual-panel" popover="manual">
        <h3>Ghi chú thao tác</h3>
        <p>Nhấp ngoài thường không tự ẩn vùng manual.</p>
        <button
          type="button"
          popovertarget="manual-panel"
          popovertargetaction="hide">
          Đóng ghi chú
        </button>
      </aside>
    </section>

    <section aria-labelledby="dialog-section-title">
      <h2 id="dialog-section-title">3. Hộp thoại modal</h2>
      <button type="button" id="open-dialog">
        Mở hộp thoại thử nghiệm
      </button>

      <dialog
        id="test-dialog"
        closedby="any"
        aria-labelledby="dialog-title">
        <h3 id="dialog-title">Xác nhận đọc hướng dẫn</h3>
        <p>
          Dùng nút Hủy, nhấn Escape hoặc thử nhấp nền ngoài hộp.
          Nhấp ngoài chỉ tự đóng nếu môi trường hỗ trợ closedby="any".
        </p>

        <form method="dialog">
          <button type="submit" value="cancel">Hủy và đóng</button>
          <button type="submit" value="acknowledged">
            Tôi đã đọc
          </button>
        </form>
      </dialog>
    </section>

    <h2>Trạng thái kiểm thử</h2>
    <p id="result" role="status">
      Chưa có sự kiện nào được ghi nhận.
    </p>

    <section aria-labelledby="static-title">
      <h2 id="static-title">Hướng dẫn luôn đọc được</h2>
      <p>
        Khi JavaScript không hoạt động, bạn vẫn có thể đọc phần này:
        popover auto thường light dismiss; popover manual cần nút đóng;
        dialog modal cần điều khiển rõ ràng và có thể nhận Escape.
      </p>
    </section>
  </main>

  <script>
    const result = document.getElementById("result");
    const dialog = document.getElementById("test-dialog");
    const openDialog = document.getElementById("open-dialog");

    openDialog.addEventListener("click", () => {
      if (!dialog.open) {
        dialog.returnValue = ""; // Không để kết quả cũ gây hiểu nhầm.
        dialog.showModal();
      }
    });

    dialog.addEventListener("cancel", () => {
      result.textContent =
        "Dialog nhận yêu cầu đóng (cancel), ví dụ từ Escape.";
    });

    dialog.addEventListener("close", () => {
      const value = dialog.returnValue;
      result.textContent = value
        ? "Dialog đã đóng với returnValue: " + value
        : "Dialog đã đóng không có giá trị xác nhận tường minh.";
    });

    for (const id of ["auto-panel", "manual-panel"]) {
      const panel = document.getElementById(id);
      panel.addEventListener("toggle", (event) => {
        result.textContent =
          id + " đổi trạng thái thành " + event.newState + ".";
      });
    }
  </script>
</body>
</html>
~~~

### Cách chạy đúng mục tiêu

1. Lưu thành `index.html` với UTF-8 và mở trong trình duyệt hỗ trợ Popover API và `<dialog>`.
2. Nhấn **Mở trợ giúp nhanh**, sau đó nhấp vào đoạn văn của trang ngoài popover. Ghi nhận vùng auto có ẩn không.
3. Mở lại auto rồi nhấn Escape. Theo dõi trạng thái `toggle` nếu trình duyệt phát sinh sự kiện tương ứng.
4. Mở **Ghi chú thao tác** (manual), nhấp ngoài và nhấn Escape. Quan sát nó không sử dụng cơ chế auto light dismiss.
5. Dùng nút **Đóng ghi chú**; vùng manual phải ẩn.
6. Mở dialog; nhấn Escape và quan sát sự kiện `cancel` rồi `close` khi yêu cầu không bị chặn.
7. Mở lại dialog rồi **nhấp backdrop**. Nếu trình duyệt hỗ trợ `closedby="any"`, dialog có thể đóng; nếu không, dùng nút Hủy để đóng.
8. Mở lại, chọn **Tôi đã đọc**. So sánh `returnValue` với trường hợp Escape.
9. Thử dùng Tab/Shift+Tab và xem focus khi dialog đang mở; kiểm tra việc trở lại nút mở sau khi đóng.
10. Tắt JavaScript: hai popover còn có thể vận hành khai báo trong trình duyệt hỗ trợ, nhưng nút mở dialog trong bản demo cần script nên không hoạt động; **hướng dẫn tĩnh vẫn đọc được**.
11. Tắt CSS: ngữ nghĩa và cơ chế native vẫn tồn tại; cách trình bày có thể thay đổi nhưng nội dung quan trọng vẫn có trong HTML.

**Giới hạn mẫu:** Trang chỉ là bài thực hành, không lưu dữ liệu lên server. Không nên kết luận đã xác nhận nghiệp vụ hoặc đã gửi biểu mẫu chỉ vì vùng nổi đóng thành công.

## 15. Kiểm tra bằng DevTools và API

### 15.1. Quan sát cấu trúc HTML

Mở **DevTools → Elements/Inspector**:

1. Tìm phần tử có `popover="auto"` và `popover="manual"`.
2. Kiểm tra `id` của popover khớp với `popovertarget` của các nút.
3. Đảm bảo nút đóng dùng `popovertargetaction="hide"`.
4. Tìm `<dialog>`, kiểm tra `closedby` và `aria-labelledby`.
5. Quan sát vị trí DOM của dialog; không suy luận modal chỉ từ vị trí CSS.
6. Kiểm tra có nút đóng thật và tên hành động rõ ràng không.

### 15.2. Xem trạng thái đang mở

Trong Console trên trang mẫu:

~~~js
const auto = document.getElementById("auto-panel");
const manual = document.getElementById("manual-panel");
const dialog = document.getElementById("test-dialog");

console.table({
  autoPopoverOpen: auto.matches(":popover-open"),
  manualPopoverOpen: manual.matches(":popover-open"),
  dialogOpen: dialog.open,
  dialogModal: dialog.matches(":modal"),
  declaredClosedBy: dialog.getAttribute("closedby")
});
~~~

Gợi ý đọc kết quả:

- `:popover-open` phản ánh popover đang ở trạng thái được hiển thị bằng cơ chế popover.
- `dialog.open` trả về dialog đang mở hay không, **không phân biệt đủ** giữa modal và nonmodal.
- `:modal` giúp kiểm tra trạng thái modal trong trình duyệt hỗ trợ selector này.
- `getAttribute("closedby")` chỉ đọc giá trị HTML **đã khai báo**, không chứng minh trình duyệt thực sự hỗ trợ và áp dụng mọi hành vi của nó.

### 15.3. Quan sát sự kiện thay vì chỉ nhìn CSS

~~~js
const auto = document.getElementById("auto-panel");
const dialog = document.getElementById("test-dialog");

auto.addEventListener("toggle", (event) => {
  console.log("Popover:", event.oldState, "→", event.newState);
});

dialog.addEventListener("cancel", (event) => {
  console.log("Dialog cancel, defaultPrevented:", event.defaultPrevented);
});

dialog.addEventListener("close", () => {
  console.log("Dialog close:", dialog.returnValue);
});
~~~

Đây là mã **quan sát**; nó không gọi `preventDefault()` nên không cố thay đổi luồng đóng. Thử Escape, nhấp ngoài (khi thích hợp) và nút Đóng để thấy các nguồn tương tác có thể tạo **chuỗi sự kiện khác nhau**.

### 15.4. Ma trận kiểm thử

| Tình huống | Điều cần quan sát | Đừng kết luận vội |
| --- | --- | --- |
| Popover auto + nhấp ngoài | Vùng có ẩn không? Sự kiện toggle ra sao? | “Mọi vùng nổi đều đóng khi nhấp ngoài”. |
| Popover auto + Escape | Vùng nào đóng khi có nhiều popover? | “Một Escape đóng mọi lớp”. |
| Popover manual + nhấp ngoài | Vùng có tiếp tục mở không? | “manual là dialog modal”. |
| Popover manual + Escape | Có tự đóng không? Có nút đóng không? | “Escape native luôn đóng manual”. |
| Modal dialog mặc định + Escape | Có cancel/close? | “Escape là click nút Hủy”. |
| Modal dialog mặc định + nhấp backdrop | Có tự đóng không? | “Backdrop tối nghĩa là nhấp sẽ đóng”. |
| Dialog `closedby="any"` + nhấp ngoài | Trình duyệt có hỗ trợ thuộc tính không? | “Chỉ cần ghi any là mọi trình duyệt sẽ đóng”. |
| Dialog `closedby="none"` + Escape | Môi trường có tôn trọng chính sách không? | “Không thể đóng dialog bằng bất kỳ cách nào”. |
| Dialog `show()` so với `showModal()` | Nền có inert không, focus thay đổi thế nào? | “Cả hai đều modal”. |
| Tắt JavaScript | Có nội dung tĩnh hoặc hành động khai báo còn dùng được không? | “Mọi hộp thoại vẫn mở được như cũ”. |

### 15.5. Thiết bị và công nghệ hỗ trợ

- Dùng bàn phím thuần: Tab/Shift+Tab, Enter, Space, Escape.
- Dùng chuột và cảm ứng: nhấn nút, nhấp/chạm ngoài, nhấn trong nội dung vùng nổi.
- Phóng to giao diện: nút đóng có còn nhìn thấy và sử dụng được không?
- Thử trình đọc màn hình mục tiêu: tên dialog, tên nút, nội dung vùng có được nhận biết không?
- Thử trình duyệt trên điện thoại thật khi một tính năng phụ thuộc light dismiss hoặc `closedby`.

Thiết bị di động, trình duyệt và công nghệ hỗ trợ có thể khác nhau về thao tác. Nếu một hành vi mới chưa được hỗ trợ, **nút đóng tường minh và nội dung thay thế** là tuyến sử dụng quan trọng.

## 16. Những lỗi thường gặp

| Lỗi | Vì sao không đúng? | Cách xử lý |
| --- | --- | --- |
| Dùng `popover="manual"` rồi mong nhấp ngoài tự đóng | Manual không có auto light dismiss. | Dùng `auto` nếu phù hợp hoặc cung cấp nút đóng. |
| Dùng `popover="auto"` nhưng mong nền trang bị khóa | Popover không tự tạo modal/inert như dialog modal. | Dùng `<dialog>` + `showModal()` khi cần modal. |
| Dùng `<dialog open>` rồi tưởng có modal | `open` không thay thế `showModal()`. | Mở bằng API phù hợp. |
| Nghĩ nhấn Escape luôn đóng mọi `<dialog>` | Phụ thuộc modal/nonmodal, `closedby` và môi trường. | Kiểm tra close request, giữ nút đóng. |
| Nghĩ nhấp backdrop mặc định đóng dialog modal | Backdrop không tự là light-dismiss control. | Cân nhắc `closedby="any"` có kiểm thử tương thích. |
| Dùng `closedby="any"` nhưng không có nút Đóng | Trình duyệt cũ hoặc người dùng bàn phím có thể thiếu lối thoát rõ. | Giữ nút Đóng/Hủy trong HTML. |
| Dùng `closedby="none"` để ép hoàn thành nghiệp vụ | Không phải biện pháp bảo mật, có thể gây khó thoát. | Thiết kế tác vụ rõ ràng, xử lý quyền ở server. |
| Lắng nghe `close` rồi gọi `preventDefault()` để giữ dialog mở | `close` thông báo việc đã đóng, không phải sự kiện hủy trước đóng. | Dùng `cancel` khi cần xử lý close request. |
| Gọi `dialog.close()` và chờ `cancel` luôn chạy | Đóng tường minh không giống yêu cầu đóng. | Chọn API/sự kiện đúng. |
| Dùng một `keydown Escape` toàn trang để đóng mọi lớp | Tranh chấp native và thứ tự vùng nổi. | Dựa vào cơ chế gốc, chỉ tùy biến theo ngữ cảnh. |
| Chỉ dùng CSS `display:none` để mô phỏng đóng dialog | Không quản lý đầy đủ modal, focus và sự kiện. | Dùng API đóng/mở của phần tử. |
| Nút mở popover thiếu `type="button"` khi ở trong form | Có thể vô tình submit form. | Đặt `type="button"`. |
| Nút Đóng dùng `toggle` dù chỉ muốn ẩn | Có thể mở lại khi đang ẩn. | Dùng `popovertargetaction="hide"`. |
| Gắn `role="menu"` cho mọi popover | Menu có yêu cầu bàn phím/ngữ nghĩa riêng. | Dùng vai trò theo nội dung và triển khai đủ tương tác. |
| Không kiểm tra focus sau khi modal đóng | Người dùng có thể mất vị trí thao tác. | Thử quy trình quay về nút mở hoặc điểm hợp lý. |
| Dùng thông báo “Đã lưu” khi dialog vừa đóng | Đóng UI không chứng minh server đã ghi dữ liệu. | Chờ kết quả nghiệp vụ thật. |
| Nội dung quan trọng chỉ tồn tại trong dialog cần JavaScript để mở | JS lỗi khiến nội dung không thể đọc. | Đưa thông tin thiết yếu vào HTML tĩnh hoặc fallback dùng được. |

## 17. Bài tập thực hành

### Bài 1: Chọn phần tử theo yêu cầu

Một trang học trực tuyến cần:

1. Bảng giải thích một thuật ngữ, nhấp ngoài hoặc Escape có thể ẩn.
2. Bảng ghi chú nhỏ, tiếp tục hiển thị khi người dùng nhấp vào bài đọc.
3. Hộp thoại xác nhận rời bài đang biên tập, nền trang phải tạm thời không tương tác được.
4. Phần “Đọc thêm” trong nội dung bài, không phải lớp nổi.

**Yêu cầu:** Chọn `popover="auto"`, `popover="manual"`, `<dialog>` mở bằng `showModal()` hoặc `<details>` cho từng trường hợp; giải thích lý do.

### Bài 2: Sửa một popover không có lối đóng rõ ràng

~~~html
<button popovertarget="tips">Hiện mẹo</button>
<div id="tips" popover="manual">
  <p>Nhớ đặt alt cho ảnh mang thông tin.</p>
</div>
~~~

**Yêu cầu:** Thêm `type="button"` cho nút mở, thêm một nút đóng tường minh bằng `popovertargetaction="hide"` và giữ chế độ manual.

### Bài 3: Escape và cancel

Giả sử một dialog được mở bằng `showModal()`:

~~~js
const dialog = document.querySelector("dialog");

dialog.addEventListener("cancel", (event) => {
  event.preventDefault();
});
~~~

**Yêu cầu:** Giải thích điều gì xảy ra khi người dùng nhấn Escape trong ngữ cảnh hỗ trợ. Nêu một tình huống cần cân nhắc trước khi chặn Escape.

### Bài 4: Nhấp ngoài dialog

Bạn có:

~~~html
<dialog id="help">
  <p>Hướng dẫn ngắn.</p>
  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>
~~~

**Yêu cầu:** Muốn thử khả năng đóng khi nhấp ra ngoài, nên thêm thuộc tính nào trong HTML hiện đại? Tại sao vẫn phải giữ nút Đóng? CSS `::backdrop` có tự thực hiện đóng không?

### Bài 5: Phân biệt method dialog và lưu dữ liệu

Một dialog có:

~~~html
<form method="dialog">
  <button type="submit" value="cancel">Hủy</button>
  <button type="submit" value="confirm">Đồng ý</button>
</form>
~~~

**Yêu cầu:** Giải thích `returnValue` của dialog có thể nhận gì sau khi chọn từng nút. Nhấn Escape có nhất thiết làm `returnValue="cancel"` không? Dialog đóng có đồng nghĩa server đã ghi thay đổi không?

### Bài 6: Quan sát hai loại sự kiện

Viết hai listener:

- Listener `toggle` trên một popover để log `oldState` và `newState`.
- Listener `cancel` trên dialog để log yêu cầu đóng, **không** hủy mặc định.

Thử bật/tắt popover bằng nút, nhấp ngoài, nhấn Escape, rồi mở modal và nhấn Escape. Ghi nhận sự kiện nào thuộc phần tử nào.

### Bài 7: Bàn phím và focus

Dùng trang phần 14 và:

1. Chỉ dùng Tab/Shift+Tab để đi đến nút mở auto popover.
2. Mở popover và tìm nút Đóng bằng bàn phím.
3. Nhấn Escape khi popover auto đang mở.
4. Mở dialog modal, kiểm tra focus có vào ngữ cảnh dialog không.
5. Nhấn Escape; sau đó kiểm tra focus có trở lại vị trí hợp lý không.
6. Thử lại trong trình duyệt khác hoặc trên thiết bị mục tiêu.

### Bài 8: Sửa lỗi đóng mọi lớp

Một ứng dụng gắn listener:

~~~js
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    document.querySelectorAll("dialog").forEach((dialog) => {
      dialog.close();
    });
  }
});
~~~

**Yêu cầu:** Nêu ít nhất ba vấn đề của cách này với nhiều dialog, dialog chưa mở hoặc close request cần xử lý qua `cancel`. Đề xuất hướng sửa tận dụng hành vi native.

### Bài 9: Giải thích `closedby`

Với một dialog modal trong trình duyệt hỗ trợ thuộc tính, so sánh:

~~~html
<dialog closedby="any">...</dialog>
<dialog closedby="closerequest">...</dialog>
<dialog closedby="none">...</dialog>
~~~

**Yêu cầu:** Dự đoán khác nhau khi Escape và nhấp ngoài; nêu giới hạn khi chạy trên một trình duyệt chưa hỗ trợ `closedby`.

## 18. Tự đối chiếu bài tập

**Bài 1:** (1) `popover="auto"` phù hợp vì thông tin tạm và light dismiss. (2) `popover="manual"` nếu thực sự cần bảng ghi chú không tự ẩn; phải có nút đóng. (3) `<dialog>` mở bằng `showModal()` vì là quyết định modal. (4) `<details>` phù hợp cho nội dung mở rộng trong luồng bài đọc.

**Bài 2:**

~~~html
<button type="button"
        popovertarget="tips"
        popovertargetaction="show">
  Hiện mẹo
</button>

<div id="tips" popover="manual">
  <p>Nhớ đặt alt cho ảnh mang thông tin.</p>
  <button type="button"
          popovertarget="tips"
          popovertargetaction="hide">
    Đóng mẹo
  </button>
</div>
~~~

Manual không tự đóng khi nhấp ngoài theo cơ chế của auto; nút hide cung cấp lối đóng rõ ràng.

**Bài 3:** Listener gọi `preventDefault()` ở sự kiện `cancel` có thể ngăn dialog đóng khi có close request như Escape. Không nên chặn nếu người dùng có nguy cơ bị kẹt trong hộp thoại hoặc không có đường thoát dễ tiếp cận. Nếu có thay đổi chưa lưu, thiết kế luồng xác nhận hợp lý.

**Bài 4:** Có thể khai báo `closedby="any"` trên dialog; trong môi trường hỗ trợ, nó cho phép light dismiss khi tương tác ngoài. Vẫn phải giữ nút Đóng cho khả năng khám phá, bàn phím và trình duyệt chưa hỗ trợ. CSS `::backdrop` chỉ tạo kiểu cho nền, không tự triển khai light dismiss.

**Bài 5:** Khi chọn nút có `value="cancel"` hoặc `value="confirm"` trong form `method="dialog"`, `returnValue` có thể phản ánh giá trị tương ứng. Escape không nhất thiết đặt `"cancel"`; nếu cần phân biệt chính xác, hãy quản lý giá trị ban đầu khi mở và xử lý đường đóng không qua nút. Đóng dialog không tự ghi dữ liệu lên server.

**Bài 6:** Ví dụ:

~~~js
const popover = document.getElementById("auto-panel");
const dialog = document.getElementById("test-dialog");

popover.addEventListener("toggle", (event) => {
  console.log("Popover:", event.oldState, event.newState);
});

dialog.addEventListener("cancel", () => {
  console.log("Dialog có yêu cầu đóng.");
});
~~~

Popover dùng sự kiện chuyển trạng thái; dialog nhận `cancel` khi có close request phù hợp. Một lần đóng tường minh có thể đi đường sự kiện khác.

**Bài 7:** Không có một chuỗi focus giống hệt ở mọi thiết bị. Kết quả đạt yêu cầu nếu người dùng biết vùng nào đang mở, tiếp cận được nút đóng, Escape hoạt động theo thiết kế và focus trở về vị trí không gây mất ngữ cảnh khi modal đóng.

**Bài 8:** Đoạn mã không phân biệt dialog mở/đóng; có thể gọi `close()` lên phần tử không mở; đóng mọi lớp cùng lúc; bỏ qua luồng `cancel` có thể ngăn yêu cầu đóng; có thể can thiệp vào Escape trong popover hoặc trường nhập. Nên tận dụng close request native của modal, nút đóng tường minh và chỉ bổ sung logic cho vùng cụ thể khi có yêu cầu rõ.

**Bài 9:** `any` cho phép close request **và** light dismiss; `closerequest` cho phép close request như Escape nhưng không light dismiss ngoài; `none` không tự chấp nhận hai cơ chế đó. Nút/đường đóng tường minh vẫn có thể tồn tại. Trên trình duyệt chưa hỗ trợ, thuộc tính có thể bị bỏ qua, nên phải thử thực tế và giữ phương án đóng rõ ràng.

## 19. Checklist trước khi xuất bản

- [ ] Đã chọn `popover`, `<dialog>` hay `<details>` theo **ý nghĩa tương tác**, không chỉ theo kiểu dáng.
- [ ] Với popover auto, nhấp ngoài và Escape được kiểm thử theo hành vi light dismiss native.
- [ ] Với popover manual, có nút **Đóng** rõ ràng; không kỳ vọng auto light dismiss.
- [ ] Nút mở/đóng popover dùng `popovertarget` đúng ID và `popovertargetaction` đúng ý định.
- [ ] Nút trong hoặc gần biểu mẫu có `type="button"` khi không dùng để gửi form.
- [ ] Không tự thêm `role="menu"` hoặc focus trap nếu chưa đáp ứng mô hình tương tác tương ứng.
- [ ] Dialog cần modal được mở bằng `showModal()`, không chỉ đặt `open` hoặc CSS.
- [ ] Với dialog modal, đã thử Escape, nút đóng, nhấp backdrop và khả năng tương tác nền.
- [ ] Nếu dùng `closedby`, đã kiểm tra `any`/`closerequest`/`none` trên trình duyệt mục tiêu và có fallback.
- [ ] Không dùng `closedby="none"` hoặc `cancel.preventDefault()` để cố khóa người dùng mà không có lối thoát.
- [ ] Đã phân biệt `cancel` (yêu cầu đóng) với `close` (đã đóng) trên dialog.
- [ ] Đã phân biệt sự kiện `toggle` của popover với sự kiện `submit` của form.
- [ ] Với `<form method="dialog">`, không nhầm đóng hộp thoại với lưu dữ liệu lên server.
- [ ] Không dựa vào `returnValue` cũ để đoán rằng người dùng vừa nhấn Hủy.
- [ ] Không viết listener Escape toàn trang đóng mọi vùng nổi không phân biệt trạng thái.
- [ ] Nút Đóng/Hủy có tên dễ hiểu, có thể Tab tới và kích hoạt bằng bàn phím.
- [ ] Focus và thứ tự đọc được kiểm tra khi vùng mở/đóng, kể cả nhiều lớp nổi.
- [ ] Nội dung thiết yếu có phương án đọc được khi JavaScript hoặc CSS chưa tải.
- [ ] Đã thử DevTools/Console, bàn phím, chuột/cảm ứng, trình duyệt và thiết bị mục tiêu.

**Ghi nhớ:** **Popover auto** thường tự ẩn khi có Escape hoặc tương tác ngoài phù hợp; **popover manual** không có cơ chế tự ẩn đó; còn **dialog modal** có mô hình close request, focus và nền inert riêng. `closedby` cho phép mô tả nguồn đóng của dialog trong môi trường hỗ trợ, nhưng **nút Đóng/Hủy tường minh và kiểm tra khả năng tiếp cận** vẫn cần thiết. Hãy dùng hành vi native trước khi tự viết những listener đóng/mở phức tạp, để tài liệu HTML ổn định hơn khi tài nguyên tải chậm hoặc gặp lỗi.
