# Phân biệt hộp thoại modal với nội dung nổi không modal

Trong chương **Tương tác khai báo** của học phần **WEB_HTML**, chúng ta tìm hiểu cách chọn đúng mô hình tương tác khi một phần giao diện cần xuất hiện phía trước nội dung hiện tại. Có lúc người dùng phải đưa ra quyết định trước khi quay lại trang; có lúc họ chỉ muốn xem một lời giải thích, bảng tùy chọn hoặc thông tin bổ sung rồi tiếp tục công việc đang làm. Hai tình huống ấy không nên bị gọi chung là “popup”.

**Hộp thoại modal** (*modal dialog*) tạm thời giới hạn tương tác vào một vùng và khiến phần còn lại của tài liệu không thể tương tác như bình thường. **Nội dung nổi không modal** (*non-modal floating content*) có thể xuất hiện chồng lên giao diện nhưng không yêu cầu người dùng hoàn thành nó trước khi tiếp tục thao tác với trang. Phân biệt này ảnh hưởng trực tiếp đến focus bàn phím, trình đọc màn hình, thao tác đóng, hành vi trình duyệt và khả năng sử dụng khi CSS hoặc JavaScript gặp lỗi.

HTML hiện đại cung cấp các thành phần hữu ích: `<dialog>` có thể mở **modal** bằng `showModal()` hoặc mở **không modal** bằng `show()`; thuộc tính `popover` cùng `popovertarget` cho phép khai báo nội dung nổi mà không cần tự viết JavaScript chỉ để mở/đóng; `<details>`/`<summary>` phù hợp cho nội dung mở rộng nằm ngay trong luồng trang. Dù đều có thể “hiện rồi ẩn”, chúng có **ngữ nghĩa và hành vi khác nhau**.

Bài học gắn với mục tiêu **WEB_HTML**: dùng cấu trúc HTML đúng ngữ nghĩa, dễ tiếp cận; hiểu cách trình duyệt phân tích DOM và hiển thị các lớp nội dung; thiết kế tài liệu vẫn hữu ích khi tài nguyên tải chậm hoặc gặp lỗi.

Sau bài học, bạn có thể:

- Nhận ra khi nào một tương tác **thực sự cần modal**, khi nào nội dung nổi không modal là đủ.
- Phân biệt `dialog.showModal()`, `dialog.show()`, thuộc tính `open`, `popover` và `details`.
- Giải thích **top layer**, **`::backdrop`**, **inert**, focus ban đầu, focus quay lại và thao tác đóng bằng bàn phím.
- Tạo popover khai báo bằng `button popovertarget` mà không cần JavaScript để điều khiển mở/đóng.
- Xây dựng modal `dialog` có tên truy cập được, nút hủy/tiếp tục và đường đi dự phòng khi JavaScript không hoạt động.
- Kiểm tra và sửa các lỗi thường gặp như “modal” chỉ là một `div` có `z-index`, popover bị gắn `aria-modal` sai, hoặc hộp thoại không có cách đóng.

## 1. Điểm khác biệt quyết định: có chặn thao tác với trang phía sau hay không?

Hãy tưởng tượng một trang soạn bài tập:

**Tình huống A — Xác nhận rời trang khi chưa lưu.** Người dùng bấm “Rời trang”. Hệ thống cần hỏi “Bạn muốn rời đi và bỏ thay đổi chưa lưu?” trước khi tiếp tục. Trong thời gian trả lời, các thao tác chỉnh sửa phía sau không nên tiếp nhận tương tác. Đây là một trường hợp **có thể phù hợp với modal**.

**Tình huống B — Xem giải thích ký hiệu.** Người dùng bấm “Giải thích `alt`” để xem một đoạn mô tả ngắn, rồi có thể quay lại tiếp tục đọc bài. Không có quyết định bắt buộc nào ngăn họ dùng trang. Đây là **nội dung bổ sung không modal**; popover hoặc `details` có thể phù hợp.

| Câu hỏi | Modal | Không modal |
| --- | --- | --- |
| Người dùng cần xử lý nội dung mới trước khi tiếp tục trang? | Thường **có**. | Thường **không**. |
| Phần phía sau còn tương tác được? | **Không** trong lúc modal đang hoạt động. | **Có**, tùy hành vi đóng nội dung nổi. |
| Focus bàn phím có bị giới hạn vào vùng đang mở? | Cần giữ luồng tương tác trong modal; `showModal()` cung cấp cơ chế gốc. | Không khóa focus trong vùng nổi theo kiểu modal. |
| Phần phía sau có trở thành **inert**? | Có với `dialog.showModal()` theo cơ chế modal gốc. | Không chỉ vì dùng `popover` hoặc `dialog.show()`. |
| Ví dụ | Xác nhận hành động quan trọng, biểu mẫu buộc hoàn thành trước khi trở lại. | Giải thích thuật ngữ, bảng tùy chọn nhỏ, thông tin hỗ trợ. |

**Hình thức chồng lớp không quyết định tính modal.** Một bảng thông tin nổi giữa màn hình, có bóng đổ và nền tối, **vẫn không tự trở thành modal** nếu tương tác nền chưa bị vô hiệu hóa và focus chưa được quản lý đúng.

Ngược lại, `dialog.showModal()` làm phần còn lại của tài liệu không tương tác được dù bạn chưa viết một dòng CSS tạo bóng hay tô tối nền. Tính modal là một **mô hình hành vi và khả năng truy cập**, không chỉ là hiệu ứng thị giác.

## 2. Chọn phần tử trước khi chọn CSS

Các lựa chọn HTML thường gặp:

| Thành phần/cách mở | Dành cho | Hành vi chính |
| --- | --- | --- |
| `<dialog>` + `showModal()` | Hộp thoại **modal** | Đưa dialog vào **top layer**, khiến phần còn lại của tài liệu **inert** và áp dụng hành vi focus/modal. |
| `<dialog>` + `show()` | Hộp thoại **không modal** | Hiển thị dialog nhưng **không khóa tương tác** với phần còn lại của trang. |
| `<dialog open>` | Một dialog hiển thị không modal theo trạng thái thuộc tính | Có nội dung hiển thị, **không tự có hành vi modal**. |
| `<div popover="auto">` + nút `popovertarget` | Nội dung nổi tạm thời, không modal | Mở/đóng khai báo; tự đóng khi *light dismiss* trong điều kiện thích hợp. |
| `<div popover="manual">` | Nội dung nổi cần điều khiển đóng có chủ đích | Không tự đóng theo cơ chế light dismiss của popover `auto`. |
| `<details>` + `<summary>` | Phần nội dung mở rộng **trong luồng tài liệu** | Mở/thu gọn theo điều khiển gốc, không phải một lớp phủ modal. |

**Nội dung có thể hiện lên trên các phần khác chưa chắc cần `role="dialog"`.** Ví dụ một popover giải thích một thuật ngữ có thể chỉ là một vùng văn bản. Nếu cần một hộp thoại không modal có tiêu đề và các điều khiển, `dialog.show()` có thể diễn đạt ngữ nghĩa của hộp thoại tốt hơn một `div` nổi tùy ý.

## 3. Modal gốc với `<dialog>` và `showModal()`

Một modal đơn giản gồm:

1. **Nút mở** có tên dễ hiểu.
2. **Phần tử `dialog`** chứa tiêu đề và nội dung.
3. **Nút đóng/hủy** truy cập được bằng bàn phím.
4. **Luồng xử lý kết quả** nếu người dùng xác nhận một hành động.

Ví dụ rút gọn:

```html
<button type="button" id="mo-xac-nhan">
  Mở hộp thoại xác nhận
</button>

<dialog id="hop-thoai" aria-labelledby="tieu-de-xac-nhan">
  <h2 id="tieu-de-xac-nhan">Xác nhận thao tác</h2>
  <p>Bạn muốn tiếp tục hay hủy thao tác?</p>

  <form method="dialog">
    <button value="huy" autofocus>Hủy</button>
    <button value="tiep-tuc">Tiếp tục</button>
  </form>
</dialog>

<script>
  const nutMo = document.querySelector("#mo-xac-nhan");
  const dialog = document.querySelector("#hop-thoai");

  nutMo.addEventListener("click", () => {
    dialog.returnValue = "";
    dialog.showModal();
  });

  dialog.addEventListener("close", () => {
    console.log("Kết quả đóng:", dialog.returnValue);
  });
</script>
```

Các thành phần đáng chú ý:

- `dialog.showModal()` là API mở **modal thực sự**, không phải chỉ đặt `display: block`.
- `aria-labelledby` lấy **tên truy cập được** từ tiêu đề `h2`; người dùng trình đọc màn hình biết hộp thoại đang yêu cầu điều gì.
- `<form method="dialog">` dùng cơ chế nộp form để **đóng dialog** theo giá trị của nút đã kích hoạt; nó **không gửi form này tới máy chủ**.
- `value="huy"` và `value="tiep-tuc"` là hai kết quả để ứng dụng phân biệt, không phải cứ bấm nút là thực thi tác vụ mạng.
- `autofocus` trên nút Hủy thể hiện lựa chọn focus ban đầu an toàn cho một câu hỏi xác nhận.
- Thuộc tính DOM `dialog.returnValue` giúp đọc kết quả; đặt rỗng khi mở để tránh nhầm giá trị cũ trong lần trước.

**Không dùng `<dialog open>` thay cho `showModal()`.** Có `open` chỉ làm dialog hiển thị, không tự thêm cơ chế **inert** cho nền hay đưa dialog vào trạng thái modal.

### Modal tác động tới nội dung nền như thế nào?

Khi `showModal()` mở một dialog, trình duyệt đưa nó lên **top layer**, một lớp hiển thị đặc biệt không dựa đơn thuần vào `z-index` của các phần tử thông thường. Phần còn lại của tài liệu trở thành **inert đối với tương tác**, nghĩa là các phần tử nền không thể được kích hoạt theo cách thông thường và bị loại khỏi luồng focus liên quan.

Điều đó không có nghĩa là DOM của các phần tử nền bị xóa. Bạn vẫn thấy chúng trong DevTools, nhưng người dùng không thể tiếp tục bấm một nút nền trong lúc modal đang thực sự mở. Các cơ chế về khả năng truy cập và focus do trình duyệt hỗ trợ giúp modal thể hiện đúng phạm vi tương tác.

Khi modal đóng, trình duyệt thường cố gắng **trả focus về phần tử đã kích hoạt** theo thuật toán gốc. Tuy nhiên, nếu nút mở bị xóa, ẩn hoặc có thao tác điều hướng, kết quả có thể khác; nên kiểm thử bằng bàn phím thay vì khẳng định mọi tình huống đều khôi phục focus giống nhau.

### `::backdrop` là hiệu ứng thị giác, không phải cơ chế khóa nền

```css
dialog::backdrop {
  background: rgb(0 0 0 / 0.55);
}
```

Pseudo-element `::backdrop` cho phép làm tối nền phía sau modal. **Nền bị khóa bởi `showModal()`, không phải bởi màu `::backdrop`**. Nếu bỏ CSS, modal vẫn là modal. Nếu tự tạo một lớp phủ tối nhưng không khóa nền, bạn chỉ mới tạo hiệu ứng nhìn giống modal.

## 4. Dialog không modal: `show()` và trạng thái `open`

`<dialog>` cũng hỗ trợ một cách hiển thị **không modal**:

```html
<button type="button" id="mo-ghi-chu">Mở ghi chú phụ</button>

<dialog id="ghi-chu" aria-labelledby="tieu-de-ghi-chu">
  <h2 id="tieu-de-ghi-chu">Ghi chú về tài liệu</h2>
  <p>Thông tin này chỉ để tham khảo, không cần xác nhận.</p>
  <button type="button" id="dong-ghi-chu">Đóng ghi chú</button>
</dialog>

<script>
  const note = document.querySelector("#ghi-chu");
  document.querySelector("#mo-ghi-chu").addEventListener("click", () => {
    if (!note.open) note.show();
  });
  document.querySelector("#dong-ghi-chu").addEventListener("click", () => {
    note.close();
  });
</script>
```

Ở đây `show()` mở **hộp thoại không modal**: các phần tử khác của trang **không trở thành inert**. Người dùng có thể chuyển sang những vùng khác khi ghi chú đang mở. Hãy sử dụng kiểu này cho nội dung hỗ trợ cần giữ nguyên mà người dùng vẫn tương tác được với trang chính.

Một `<dialog open>` viết sẵn trong markup cũng không phải modal:

```html
<dialog open aria-labelledby="tieu-de-canh-bao">
  <h2 id="tieu-de-canh-bao">Thông báo không modal</h2>
  <p>Nội dung này đang hiển thị trong trang.</p>
</dialog>
```

Nhưng **đừng mở/đóng dialog bằng cách tùy tiện thêm/xóa thuộc tính `open`** khi bạn cần hành vi focus, sự kiện và thao tác đóng chuẩn. Ưu tiên `show()`, `showModal()` và `close()` vì các API này vận hành đúng cơ chế tương ứng.

### Đối chiếu `show()` và `showModal()`

| Hành vi | `show()` | `showModal()` |
| --- | --- | --- |
| Hiển thị `dialog` | Có | Có |
| Modal | **Không** | **Có** |
| Phần nền thành inert | Không | Có |
| Được đưa vào top layer theo cơ chế modal | Không | Có |
| Focus chỉ nằm trong luồng tương tác modal | Không | Có cơ chế quản lý focus cho modal |
| Có backdrop kiểu modal mặc định để tô màu | Không | Có `::backdrop` cho modal |
| Có thể gọi `.close()` để đóng | Có | Có |

Một hộp thoại không modal **không nên tự nhận `aria-modal="true"`**, vì điều đó báo sai cho công nghệ hỗ trợ rằng các phần còn lại của trang không thể tương tác. Tránh chồng `aria-modal` lên một dialog mở bằng `show()` chỉ vì nó có nền trắng hoặc đặt giữa màn hình.

## 5. Popover khai báo: nội dung nổi nhưng **không phải modal**

Thuộc tính HTML `popover` cho phép một phần tử bình thường được mở dưới dạng nội dung nổi. Nút `popovertarget` có thể bật/tắt nội dung ấy bằng hành vi trình duyệt **không cần JavaScript tự gắn sự kiện click**.

```html
<button type="button" popovertarget="giai-thich-alt">
  Giải thích thuộc tính alt
</button>

<div id="giai-thich-alt" popover="auto">
  <h2>Thuộc tính alt</h2>
  <p>
    Văn bản alt mô tả thông tin thay thế có ý nghĩa
    cho hình ảnh khi cần.
  </p>
  <button type="button"
          popovertarget="giai-thich-alt"
          popovertargetaction="hide">
    Đóng giải thích
  </button>
</div>
```

Trong ví dụ:

- `popover="auto"` khai báo một **popover tự quản lý light dismiss**.
- `id="giai-thich-alt"` là đích của `popovertarget`.
- `button popovertarget="giai-thich-alt"` mặc định thực hiện thao tác **toggle**, tức bật khi đang đóng và đóng khi đang mở.
- `popovertargetaction="hide"` trên nút trong popover yêu cầu đóng cụ thể; không cần một `onclick` chỉ để ẩn nội dung.
- Nội dung có tiêu đề và văn bản thật. Nếu CSS không tải, trình duyệt vẫn có thể thực hiện hành vi popover gốc khi được hỗ trợ.

### Popover `auto` được “light dismiss” nghĩa là gì?

*Light dismiss* nghĩa là popover có thể được đóng khi người dùng tương tác **bên ngoài** vùng nổi hoặc thực hiện yêu cầu đóng phù hợp như phím **Escape**, theo thuật toán của trình duyệt.

Nó **không đồng nghĩa với modal**: thao tác ngoài vùng nổi không bị khóa trong một lớp tương tác riêng. Một popover `auto` thường tự ẩn để nhường chỗ cho phần khác của trang, trong khi modal bắt người dùng xử lý hộp thoại trước khi trở lại tương tác nền.

**Popover có thể nằm trong top layer mà vẫn không modal.** Top layer chỉ nói về cách trình duyệt xếp lớp hiển thị; không tự khiến các phần tử nền bị inert hoặc tạo vòng lặp focus của modal.

### `popover="manual"`: đóng bằng hành động rõ ràng

Khi không muốn nội dung tự đóng do light dismiss, có thể dùng `manual`:

```html
<button type="button"
        popovertarget="thong-tin-manual"
        popovertargetaction="show">
  Hiển thị chú thích
</button>

<aside id="thong-tin-manual" popover="manual">
  <h2>Chú thích đang mở</h2>
  <p>
    Nội dung này không tự đóng khi bấm ra ngoài
    theo cơ chế light dismiss của popover auto.
  </p>
  <button type="button"
          popovertarget="thong-tin-manual"
          popovertargetaction="hide">
    Đóng chú thích
  </button>
</aside>
```

Với `manual`, nhà phát triển phải cung cấp **cách đóng rõ ràng** và kiểm tra hành vi bàn phím. `manual` **không** được tự động coi là modal; nội dung nền vẫn có thể tương tác. Trong những luồng yêu cầu chặn trang phía sau, hãy dùng modal `dialog.showModal()` thay vì đổi từ `auto` sang `manual`.

### `popover` không tự cung cấp ngữ nghĩa dialog

Một phần tử `div popover` vẫn là một `div` về ngữ nghĩa; `popover` là **cơ chế hành vi hiển thị**. Không tự thêm `role="dialog"` hoặc `aria-modal="true"` lên mọi popover.

Với một lời giải thích đơn giản, tiêu đề và đoạn văn có thể đủ. Nếu nội dung thực sự là một hộp thoại không modal có nhiều điều khiển và yêu cầu quản lý focus, nên cân nhắc `<dialog>` mở bằng `show()` hoặc thiết kế ngữ nghĩa và tương tác chuyên biệt. **Không áp đặt role modal khi nền vẫn hoạt động.**

## 6. Popover, dialog và `details`: chọn theo mục tiêu chứ không theo giao diện

Một nội dung có thể “mở/đóng” bằng nhiều cách nhưng trải nghiệm khác nhau:

```html
<details>
  <summary>Khi nào cần văn bản alt?</summary>
  <p>
    Ảnh truyền tải thông tin cần phương án văn bản tương đương.
    Ảnh thuần trang trí thường dùng alt rỗng.
  </p>
</details>
```

`<details>` là **nội dung mở rộng nằm trong luồng tài liệu**; nó không phủ lên phần khác và không chặn tương tác. Đây thường là lựa chọn đơn giản nhất cho câu hỏi thường gặp hoặc đoạn giải thích người đọc có thể mở ra khi cần.

| Mục tiêu | Lựa chọn thường phù hợp | Tránh |
| --- | --- | --- |
| Hỏi có tiếp tục một thao tác quan trọng hay không | `dialog.showModal()` | Chỉ tạo `div` nổi có viền và `z-index`. |
| Giải thích nhanh một thuật ngữ gần nút | `popover="auto"` hoặc `details` | Bắt người dùng xử lý modal chỉ để đọc một câu. |
| Hiện hướng dẫn chi tiết nhưng người dùng vẫn sửa biểu mẫu nền | `dialog.show()`, vùng bổ trợ trong trang hoặc thiết kế không modal khác | `aria-modal="true"` khi phần nền vẫn hoạt động. |
| Hiển thị thêm nội dung trong chính luồng bài học | `details`/`summary` | Dùng lớp phủ phức tạp không cần thiết. |
| Bảng công cụ nổi có chủ đích giữ mở | Popover `manual` hoặc non-modal dialog, tùy ngữ nghĩa | Giả định nó tự khóa focus như modal. |
| Chọn một tùy chọn từ menu có cấu trúc | Điều khiển native phù hợp hoặc menu có mô hình bàn phím rõ ràng | Xem một `div popover` tự trở thành menu truy cập được. |

**Không phải mọi thông báo quan trọng đều cần modal.** Những thông báo trạng thái như “Đã lưu thành công” thường phù hợp với văn bản trong trang hoặc một vùng trạng thái có thể tiếp cận, thay vì làm người dùng phải đóng hộp thoại.

## 7. Focus ban đầu, focus quay lại và thao tác bàn phím

Focus là nơi bàn phím sẽ tác động và thường là vị trí công nghệ hỗ trợ theo dõi. Khi mở lớp nội dung, việc “thấy nó” bằng mắt **không có nghĩa** người dùng bàn phím đã tới được nội dung đó.

### Với modal

Một modal hợp lý cần:

1. Có **nút mở** mà người dùng tìm thấy và kích hoạt được.
2. Có **tên hộp thoại** rõ ràng, thường qua `aria-labelledby` trỏ tới tiêu đề.
3. Có **focus ban đầu** ở vị trí có chủ đích, chẳng hạn nút Hủy hoặc tiêu đề có thể nhận focus khi nội dung dài.
4. Cho người dùng chuyển focus giữa các thành phần **trong modal**, không đi vào vùng nền inert.
5. Có **cách đóng/hủy** rõ ràng ngoài việc trông đợi người dùng biết phím tắt.
6. Trả focus về một điểm hợp lý khi đóng, thường là nút đã mở modal.

Với hành động có nguy cơ mất dữ liệu, nên cân nhắc đặt focus vào **Hủy** thay vì nút xác nhận nguy hiểm. Nếu nội dung modal dài, có thể đặt focus vào tiêu đề bằng `tabindex="-1"` và gọi `.focus()` sau khi mở để người dùng đọc theo thứ tự; lúc đó cần kiểm thử cách thông báo tên và mô tả của dialog.

### Với popover không modal

Popover không tự áp dụng quy tắc “Tab chỉ được ở trong lớp nổi”. Người dùng có thể cần đi từ nút mở tới nội dung nổi và tiếp tục sang phần khác của trang. Mức quản lý focus phù hợp phụ thuộc vào loại nội dung:

- Popover giải thích một câu: không nhất thiết phải chuyển focus cưỡng bức.
- Popover chứa ô tìm kiếm hoặc nút điều khiển: cần bảo đảm người dùng có thể **tới được các điều khiển** theo thứ tự bàn phím và thoát ra hợp lý.
- Popover `auto` có thể đóng khi thao tác ra ngoài; thử cả chuột, bàn phím và công nghệ hỗ trợ.
- Popover `manual` phải có **điều khiển đóng** dễ tìm, không để nội dung phủ trang không thể xử lý.

Không gắn `aria-modal="true"` với hy vọng thuộc tính ARIA sẽ tự khóa bàn phím. **ARIA mô tả trạng thái; nó không tự cài đặt hành vi inert hoặc focus trap.**

### Escape có làm mọi lớp nổi biến mất không?

Không được giả định như vậy:

- Modal `dialog` thường hỗ trợ yêu cầu đóng bằng **Escape**; sự kiện `cancel` cho phép ứng dụng kiểm soát yêu cầu đóng, và `close` báo khi dialog đã đóng.
- Popover `auto` hỗ trợ **light dismiss**, thường bao gồm thao tác Escape.
- Popover `manual` **không** tự đóng do light dismiss, nên cần nút hoặc cơ chế đóng thích hợp.
- Dialog không modal mở bằng `show()` **không nên được coi là tự có toàn bộ hành vi hủy giống modal**; luôn có cách đóng rõ ràng.

Khả năng hỗ trợ và chi tiết thao tác có thể khác nhau theo trình duyệt, phiên bản và thiết bị. Đừng thiết kế một nút nổi không thể thoát chỉ vì đã thử bằng chuột trên máy phát triển.

## 8. `cancel`, `close` và `returnValue` của dialog

Đối với modal, hai sự kiện dễ bị nhầm:

| Sự kiện | Khi nào quan tâm? | Ý nghĩa |
| --- | --- | --- |
| `cancel` | Khi người dùng yêu cầu hủy/đóng bằng cơ chế đóng của trình duyệt, điển hình là Escape trên modal | Có thể được xử lý để quyết định có cho phép yêu cầu hủy hay không. |
| `close` | Khi `dialog` đã thực sự đóng | Có thể dùng để dọn trạng thái hoặc xử lý `returnValue`. |

Ví dụ:

```js
const dialog = document.querySelector("#hop-thoai");

dialog.addEventListener("cancel", () => {
  console.log("Người dùng đã yêu cầu hủy modal.");
  // Không gọi preventDefault nếu muốn Escape đóng bình thường.
});

dialog.addEventListener("close", () => {
  console.log("Dialog đã đóng.");
  console.log("Kết quả:", dialog.returnValue);
});
```

**Không chặn Escape vô cớ.** Nếu người dùng phải hoàn thành một tác vụ trước khi tiếp tục, hãy đánh giá yêu cầu nghiệp vụ và khả năng truy cập; đa số hộp thoại xác nhận nên có cách hủy rõ ràng. Ngăn người dùng đóng hộp thoại thường tạo trải nghiệm kém và có thể khiến họ mắc kẹt.

`returnValue` là **giá trị trạng thái trong dialog**, không phải bằng chứng máy chủ đã thực hiện một hành động. Ví dụ một nút `value="xoa"` trong form `method="dialog"` chỉ đóng hộp thoại và đặt kết quả; nếu cần xóa dữ liệu thật, ứng dụng phải triển khai quy trình xác thực và gửi yêu cầu phù hợp, không được đồng nhất hai bước.

## 9. Các lỗi dễ gây sai ngữ nghĩa

### Sai lầm 1: `div` có `position: fixed` được gọi là modal

```html
<div class="lop-phu">
  <h2>Thông báo</h2>
  <button>OK</button>
</div>
```

```css
.lop-phu {
  position: fixed;
  inset: 20%;
  z-index: 99999;
  background: white;
}
```

Đoạn này chỉ tạo một phần tử có giao diện nổi. Nó **không tự thêm tên dialog cho công nghệ hỗ trợ**, không làm nền inert, không quản lý focus, không xử lý Escape hay đưa focus về nút mở. Người dùng bàn phím có thể vô tình đi tới các điều khiển nằm phía sau.

Nếu cần modal thực sự, hãy dùng `<dialog>` và `showModal()` khi hỗ trợ. Một modal tùy chỉnh có thể được triển khai với nhiều kỹ thuật bổ sung, nhưng không nên tự xây dựng chỉ để thay thế hành vi đã có sẵn trong HTML.

### Sai lầm 2: chỉ thêm `aria-modal="true"`

```html
<!-- Sai nếu nền vẫn tương tác được -->
<div role="dialog" aria-modal="true">
  <h2>Tùy chọn</h2>
  <button>Đóng</button>
</div>
```

Thuộc tính ARIA **không tự tạo inert, không giữ focus trong hộp thoại và không vận hành nút đóng**. Khai báo modal khi hành vi không modal còn có thể khiến công nghệ hỗ trợ hiểu sai khả năng truy cập tới phần còn lại của trang.

Đối với `dialog.showModal()`, trình duyệt đã biết nó đang ở trạng thái modal; không cần thêm `aria-modal="true"` chỉ để thay thế JavaScript mở dialog. Đối với `dialog.show()` hoặc popover thông thường, đừng quảng bá trạng thái modal giả.

### Sai lầm 3: popover có `::backdrop` thì trở thành modal

Popover có thể được hiển thị ở top layer và được CSS trang trí bằng những kỹ thuật tương tự lớp phủ. **Trang trí backdrop hoặc nâng `z-index` không làm phần nền thành inert.** Chỉ dùng popover khi mô hình tương tác không modal là phù hợp.

### Sai lầm 4: mọi nội dung bổ sung đều mở modal

Người dùng đang đọc đoạn văn hoặc điền form, nhưng mỗi lần hỏi “Giải thích thêm” lại phải đóng một hộp thoại chắn cả trang. Điều này tạo thêm thao tác, ngắt focus và có thể làm mất ngữ cảnh. Nếu thông tin chỉ để tham khảo, hãy thử `details`, popover hoặc vùng hỗ trợ hiển thị trực tiếp.

### Sai lầm 5: modal không có tên và cách đóng

```html
<dialog id="hop-thoai-khong-ten">
  <p>Bạn chắc chắn chứ?</p>
</dialog>
```

Nếu ứng dụng mở modal này nhưng không có tiêu đề gắn tên hoặc nút hủy, người dùng có thể khó hiểu ngữ cảnh và khó thoát. Hãy thêm tiêu đề `h2`, `aria-labelledby` và lựa chọn đóng rõ ràng. Escape nên được giữ hữu ích khi phù hợp.

## 10. Một ví dụ HTML hoàn chỉnh: popover không cần JS, modal có đường dự phòng

Trang sau minh họa **hai quyết định thiết kế khác nhau** trong cùng tài liệu:

- **Nội dung nổi không modal:** nút “Xem giải thích” mở `popover="auto"` bằng `popovertarget`, không cần JavaScript cho mở/đóng trong trình duyệt có hỗ trợ.
- **Xác nhận quan trọng:** liên kết “Rời bài soạn” mặc định dẫn đến một **trang xác nhận phía máy chủ**. Khi JavaScript và `dialog.showModal()` khả dụng, liên kết được nâng cấp để mở modal trước; bấm **Tiếp tục** vẫn dẫn đến trang xác nhận, **chưa xóa hoặc rời trang bằng một yêu cầu nguy hiểm chỉ qua GET**.

Các URL bắt đầu bằng `/xac-nhan-...` là **đường dẫn minh họa**; ứng dụng thực tế phải có endpoint và kiểm soát quyền tương ứng. Trong trường hợp không có JavaScript, liên kết vẫn dùng được thay vì trở thành một nút không làm gì.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phân biệt modal và popover</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 50rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    button, a {
      font: inherit;
    }

    button {
      padding: 0.5rem 0.9rem;
      cursor: pointer;
    }

    a:focus-visible,
    button:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }

    [popover], dialog {
      max-width: min(90vw, 32rem);
      padding: 1.25rem;
      border: 1px solid #777;
      border-radius: 0.5rem;
      background: white;
      color: #222;
    }

    dialog::backdrop {
      background: rgb(0 0 0 / 0.55);
    }

    .nhom-nut {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin-top: 1rem;
    }
  </style>
</head>
<body>
  <header>
    <h1>Soạn ghi chú cho bài học HTML</h1>
    <p>
      Giải thích là thông tin phụ. Hành động rời bài
      khi chưa lưu cần một bước xác nhận riêng.
    </p>
  </header>

  <main>
    <section aria-labelledby="huong-dan">
      <h2 id="huong-dan">Giải thích không modal</h2>
      <p>
        Thuộc tính <code>alt</code> trên ảnh cung cấp
        văn bản thay thế có ý nghĩa theo ngữ cảnh.
      </p>

      <button type="button" popovertarget="giai-thich">
        Xem giải thích alt
      </button>

      <div id="giai-thich" popover="auto">
        <h3>Văn bản thay thế cho ảnh</h3>
        <p>
          Ảnh mang thông tin cần phương án văn bản tương đương.
          Ảnh thuần trang trí thường có alt rỗng.
        </p>
        <button type="button"
                popovertarget="giai-thich"
                popovertargetaction="hide">
          Đóng giải thích
        </button>
      </div>
    </section>

    <section aria-labelledby="roi-bai">
      <h2 id="roi-bai">Xác nhận rời bài soạn</h2>
      <p>
        Nếu chưa lưu ghi chú, hãy kiểm tra trước khi rời.
        Việc rời trang được xử lý qua một bước xác nhận riêng.
      </p>

      <a id="lien-ket-xac-nhan"
         href="/xac-nhan-roi-bai">
        Rời bài soạn
      </a>

      <dialog id="xac-nhan"
              aria-labelledby="tieu-de-xac-nhan"
              aria-describedby="mo-ta-xac-nhan">
        <h2 id="tieu-de-xac-nhan">
          Rời bài soạn?
        </h2>
        <p id="mo-ta-xac-nhan">
          Những thay đổi chưa lưu có thể bị mất.
          Bạn muốn tiếp tục đến trang xác nhận rời bài không?
        </p>

        <form method="dialog">
          <div class="nhom-nut">
            <button type="submit" value="huy" autofocus>
              Hủy, tiếp tục soạn
            </button>
            <button type="submit" value="tiep-tuc">
              Tiếp tục đến trang xác nhận
            </button>
          </div>
        </form>
      </dialog>
    </section>

    <section aria-labelledby="ghi-chu">
      <h2 id="ghi-chu">Ghi chú đang soạn</h2>
      <label for="noi-dung">Nội dung ghi chú</label>
      <textarea id="noi-dung" rows="6" cols="40">
Đây là nội dung minh họa.
      </textarea>
      <p>
        Trường ghi chú chỉ dùng để quan sát tương tác:
        khi modal mở, phần nội dung này không thể nhận
        tương tác như bình thường.
      </p>
    </section>
  </main>

  <script>
    const link = document.querySelector("#lien-ket-xac-nhan");
    const dialog = document.querySelector("#xac-nhan");

    if (typeof dialog.showModal === "function") {
      link.addEventListener("click", (event) => {
        event.preventDefault();
        dialog.returnValue = "";
        dialog.showModal();
      });

      dialog.addEventListener("close", () => {
        if (dialog.returnValue === "tiep-tuc") {
          // Đến trang xác nhận; chưa thực hiện xóa dữ liệu bằng GET.
          window.location.assign(link.href);
        }
      });
    }
  </script>
</body>
</html>
```

### Những điểm cần quan sát

1. Khi bấm **Xem giải thích alt**, popover được mở theo khai báo; người dùng không phải chặn toàn trang để đọc giải thích.
2. Bấm ra ngoài popover `auto` hoặc yêu cầu đóng phù hợp khiến nội dung nổi ẩn theo cơ chế light dismiss.
3. Khi bấm **Rời bài soạn** trong trình duyệt hỗ trợ JS/`showModal()`, modal xuất hiện; nền trở thành inert, các điều khiển ngoài modal không còn tương tác được.
4. Focus ban đầu ưu tiên **Hủy**, giúp tránh xác nhận rời bài ngoài ý muốn; có thể dùng Tab để đi trong hộp thoại.
5. Bấm **Hủy** đóng modal, không điều hướng; bấm **Tiếp tục** dẫn đến **trang xác nhận**. Không tự động xóa dữ liệu bằng cách đọc `returnValue`.
6. Nếu JavaScript không chạy, liên kết **Rời bài soạn** vẫn dẫn tới trang xác nhận phía máy chủ. Trang ví dụ chỉ minh họa URL đó, không tạo backend.
7. Nếu CSS không tải, các tiêu đề, đoạn văn, nhãn và nút vẫn có ngữ nghĩa. `dialog.showModal()` và `popover` là cơ chế trình duyệt, không phụ thuộc vào việc tô tối bằng CSS.

**Lưu ý về bản demo:** vùng `textarea` được đưa vào chỉ để quan sát sự khác nhau giữa lúc modal đóng/mở; nó chưa thuộc một form lưu nội dung thật. Nếu triển khai trình soạn thảo, cần cơ chế lưu thực tế và xử lý mất thay đổi chưa lưu phù hợp, không coi ví dụ này là ứng dụng đã bảo vệ dữ liệu.

## 11. Progressive enhancement: khi JavaScript hoặc tính năng trình duyệt không sẵn có

Một điểm mạnh của HTML khai báo là nó có thể **tự cung cấp hành vi** cho một số tương tác. Nhưng cần phân biệt những tính năng cần JavaScript với tính năng có thể hoạt động theo markup.

| Tính năng | Không cần JavaScript để mở/đóng? | Phương án dự phòng |
| --- | --- | --- |
| `<details>`/`<summary>` | **Có** khi trình duyệt hỗ trợ | Nội dung thông thường vẫn có thể đọc trong môi trường không hỗ trợ; kiểm tra cách hiển thị. |
| `popover` với `popovertarget` | **Có** trong trình duyệt hỗ trợ Popover API | Để nội dung HTML có nghĩa và tránh CSS ẩn cưỡng bức khiến nó không bao giờ hiện khi API không được hỗ trợ. |
| `dialog.showModal()` | **Không**, cần gọi API qua JavaScript hoặc một cơ chế ứng dụng tương ứng | Dùng liên kết đến trang xác nhận hoặc đưa tác vụ quan trọng vào một trang có thể truy cập độc lập. |
| `dialog.show()` | **Không**, cần lệnh mở phù hợp | Dùng nội dung bổ trợ trong trang, `details` hoặc đường dẫn thay thế khi cần. |

Không nên xây dựng toàn bộ hướng dẫn bài học hoặc dữ liệu cần đọc **chỉ bên trong một dialog bị ẩn** nếu không có đường đi dự phòng. Với nội dung quan trọng, người dùng không thể mở dialog khi JS lỗi sẽ không có cách tiếp cận.

### Popover không được hỗ trợ thì sao?

Trong môi trường không hỗ trợ thuộc tính và hành vi popover, phần tử có thể được xử lý như nội dung HTML thông thường thay vì tự biến thành vùng nổi. Nếu bạn đặt nội dung có nghĩa trong một `div` và **không dùng CSS `display:none` cứng**, nội dung có cơ hội được đọc trực tiếp.

Đừng tự viết:

```css
/* Có thể làm nội dung bị ẩn vĩnh viễn khi popover không hoạt động */
#giai-thich { display: none; }
```

rồi kỳ vọng thuộc tính `popover` luôn ghi đè quy tắc này. Hãy thử với JavaScript tắt, trình duyệt cũ và các môi trường mục tiêu; khi cần hỗ trợ đặc biệt, cung cấp liên kết hoặc `details` tương đương.

### Modal cần fallback từ một luồng có thật

Một nút `type="button"` chỉ có listener gọi `showModal()` sẽ **không làm gì** nếu script không chạy. Nếu modal là con đường duy nhất để thực hiện thao tác quan trọng, người dùng có thể bị mắc kẹt. Trong trường hợp xác nhận rời trang, **liên kết tới một trang xác nhận an toàn** là một phương án dễ hiểu; script chỉ nâng cấp thành modal khi môi trường hỗ trợ.

Với hành động thay đổi dữ liệu như xóa, gửi yêu cầu **POST có bảo vệ phù hợp** từ một form hoặc endpoint, không dùng một liên kết GET làm thao tác xóa trực tiếp. Modal chỉ là giao diện xác nhận, **không thay thế kiểm tra quyền, chống CSRF và xử lý tại máy chủ**.

## 12. DOM, top layer và lý do `z-index` không giải quyết được modal

Trình duyệt phân tích HTML thành DOM. Những phần tử `dialog`, `button`, `div popover` đều tồn tại như các nút DOM. Khi mở modal hoặc popover, trình duyệt thay đổi **trạng thái hiển thị và cơ chế xếp lớp**, nhưng không nhất thiết di chuyển phần tử khỏi vị trí của nó trong DOM.

```text
document
└── body
    └── main
        ├── button [popovertarget]
        ├── div [popover]
        ├── a [mở dialog]
        ├── dialog [modal khi showModal()]
        └── textarea [nội dung nền]
```

Hai cơ chế cần phân biệt:

- **Top layer:** vùng hiển thị đặc biệt của trình duyệt dành cho một số phần tử như modal `dialog` và popover đang mở. Nó không hoạt động như một `z-index` thông thường trong cùng một stacking context.
- **Inertness:** trạng thái khiến vùng ngoài modal không thể tương tác theo cách thông thường; do `showModal()` tạo ra cho phần nền, không phát sinh chỉ bởi việc một phần tử được đưa vào top layer.

Vì vậy, một popover đang ở top layer có thể che một phần giao diện nhưng **không tự khóa toàn trang**. Một hộp `div` có `z-index: 999999` có thể phủ lên nội dung khác nhưng **không tự quản lý focus hoặc ngữ nghĩa modal**.

### Kiểm tra trạng thái trong DevTools

Nếu trang có `dialog id="xac-nhan"`:

```js
const dialog = document.querySelector("#xac-nhan");
console.log(dialog.open);
```

`dialog.open` chỉ cho biết dialog đang được đánh dấu **mở**; riêng giá trị boolean này không đủ để phân biệt một lần mở bằng `show()` với `showModal()`. Để kiểm tra modal thực sự, hãy thử thao tác với nền và xem các trạng thái của trình duyệt. Một cách quan sát CSS selector trong môi trường hỗ trợ:

```js
console.log(dialog.matches(":modal"));
```

`:modal` chọn những phần tử đang ở trạng thái modal theo CSS; nó không nên được dùng như một phương án thay thế cho kiểm thử focus và tương tác. Với popover:

```js
const pop = document.querySelector("#giai-thich");
console.log(pop.matches(":popover-open"));
```

`:popover-open` cho biết phần tử đang ở trạng thái popover mở khi được hỗ trợ. Không suy rằng `pop.matches(":popover-open") === true` có nghĩa phần nền đã bị khóa.

## 13. Kiểm thử bằng bàn phím, trình đọc màn hình và khi tài nguyên lỗi

Một bài kiểm tra tốt gồm **luồng mở – tương tác – đóng – quay lại công việc**. Hãy thử:

| Tình huống | Câu hỏi kiểm tra |
| --- | --- |
| Mở modal bằng bàn phím | Focus chuyển đến vị trí thích hợp trong dialog không? Tên dialog có rõ không? |
| Nhấn Tab nhiều lần khi modal mở | Focus có tránh các phần tử nền inert không? Có điều khiển nào trong modal bị bỏ sót? |
| Nhấn Escape khi modal mở | Modal có cho hủy theo thiết kế không? Nếu `cancel` bị chặn, có giải thích và đường thoát khác không? |
| Đóng modal bằng nút Hủy | Focus có quay lại nút mở hoặc một vị trí hợp lý không? |
| Mở popover `auto` | Nội dung có xuất hiện gần ngữ cảnh? Có thể tới và đọc nội dung bằng bàn phím không? |
| Bấm ra ngoài popover `auto` | Nó có đóng theo light dismiss mà vẫn cho người dùng tiếp tục trang không? |
| Mở popover `manual` | Có nút đóng hữu dụng không, kể cả khi nội dung phủ phần khác? |
| Chuyển sang phần nền khi popover mở | Nội dung nền vẫn hoạt động; không bị khóa như modal? |
| Phóng to 200–400% hoặc dùng màn hình nhỏ | Nội dung có bị cắt không? Nút đóng có còn nhìn thấy và truy cập được không? |
| Tắt CSS | Tiêu đề, nhãn, điều khiển và nội dung cốt lõi còn có nghĩa? |
| Tắt JavaScript | Popover khai báo/`details` còn hữu ích? Tác vụ yêu cầu modal có trang dự phòng? |
| Trình đọc màn hình | Tên dialog, lời mô tả, trạng thái modal và thứ tự đọc có hợp lý? |

### Không giả định mọi công cụ hỗ trợ có hành vi y hệt

Mặc dù HTML gốc cung cấp nhiều chức năng quan trọng, từng tổ hợp trình duyệt, hệ điều hành và trình đọc màn hình có thể khác về cách công bố dialog, cách đưa focus vào nội dung dài, vị trí tab hoặc thao tác Escape. Kiểm tra ít nhất một môi trường bàn phím và một công nghệ hỗ trợ phổ biến phù hợp với người dùng dự kiến.

### Không kiểm tra chỉ bằng chuột

Một popover hoặc modal có thể “trông đẹp” khi bấm bằng chuột nhưng thất bại khi:

- Nút mở không thể nhận focus.
- Focus vẫn nằm ở một ô nhập phía sau modal.
- Các thành phần trong modal không có tên truy cập được.
- Người dùng đóng modal nhưng focus nhảy lên đầu trang.
- Popover che nút đóng hoặc không thể tới nội dung của nó bằng Tab.

Đó là lý do cần kiểm thử **ngữ nghĩa DOM, trạng thái bàn phím và luồng focus**, không chỉ ảnh chụp giao diện.

## 14. Những lỗi thường gặp và cách sửa

| Lỗi | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Dùng `<dialog open>` và coi là modal | Không tạo cơ chế modal, nền không tự inert. | Dùng `showModal()` khi cần chặn tương tác nền. |
| Gọi `show()` nhưng đặt `aria-modal="true"` | Báo sai trạng thái cho công nghệ hỗ trợ. | Giữ đúng mô hình không modal hoặc đổi sang `showModal()`. |
| Tạo `div` nổi với `z-index` cực lớn | Chỉ thay hình thức, thiếu focus và ngữ nghĩa modal. | Ưu tiên `dialog.showModal()` cho modal thật. |
| Dùng popover cho xác nhận cần khóa trang | Popover không tự làm nền inert. | Chọn modal dialog hoặc trang xác nhận. |
| Dùng modal cho một định nghĩa dài một câu | Chặn người dùng không cần thiết. | Dùng `details`, popover hoặc giải thích ngay trong bài. |
| Modal không có tên | Người dùng trình đọc màn hình khó nhận ra ngữ cảnh. | Thêm tiêu đề và `aria-labelledby`. |
| Modal chỉ đóng bằng click vào nền | Không có cách đóng rõ cho bàn phím. | Thêm nút Hủy/Đóng; hỗ trợ Escape phù hợp. |
| Đặt focus mặc định vào nút xóa nguy hiểm | Dễ xác nhận nhầm khi người dùng bấm phím. | Ưu tiên nút Hủy hoặc vị trí an toàn. |
| Popover `manual` không có nút đóng | Nội dung nổi dễ gây bế tắc. | Thêm `popovertargetaction="hide"` hoặc cơ chế đóng tương đương. |
| Nhầm top layer với inert | Nghĩ mọi popover đều khóa trang. | Xem riêng cách xếp lớp và mô hình tương tác. |
| Chỉ dùng JavaScript để mở modal mà không có fallback | Khi script lỗi, tính năng cốt lõi biến mất. | Dùng liên kết/trang xác nhận hoặc một luồng HTML thay thế. |
| Dùng `form method="dialog"` và tưởng đã gửi dữ liệu lên server | Nó chủ yếu dùng để đóng dialog với kết quả. | Xử lý gửi/yêu cầu thực bằng cơ chế ứng dụng phù hợp. |
| Giữ `returnValue` cũ giữa hai lần mở | Dễ xử lý nhầm hành động sau lần đóng không chọn nút. | Đặt lại trạng thái trước lần mở, xét kết quả thực của lần đóng. |
| Chỉ tô đậm backdrop nhưng không khóa nền | Giao diện nhìn như modal nhưng vẫn truy cập nền. | Dùng API modal gốc, không thay cơ chế bằng CSS. |
| Dùng CSS ẩn vĩnh viễn phần `popover` | Khi tính năng không hỗ trợ, nội dung có thể mất. | Giữ nội dung HTML có nghĩa và kiểm thử fallback. |

## 15. Bài tập thực hành

### Bài 1: Chọn mô hình tương tác

Với từng tình huống, chọn **modal dialog**, **nội dung nổi không modal**, **`details`** hoặc **nội dung nằm trực tiếp trên trang**, rồi giải thích:

1. Người học muốn đọc định nghĩa ngắn của thuộc tính `alt`.
2. Người dùng bấm thao tác có thể làm mất một bản nháp chưa lưu và cần xác nhận.
3. Trang FAQ cần ẩn/hiện lời giải thích dưới từng câu hỏi.
4. Người dùng muốn mở bảng công cụ phụ và vẫn sửa tài liệu nền.
5. Ứng dụng vừa lưu xong và muốn thông báo “Đã lưu thành công”.

### Bài 2: Phân biệt `show()` và `showModal()`

Một phần tử có `<dialog id="thong-bao">`. Người viết gọi:

```js
document.querySelector("#thong-bao").show();
```

Sau đó họ thêm nền tối bằng CSS và `aria-modal="true"`. Hãy trả lời:

1. Dialog đã trở thành modal thực sự chưa?
2. Phần nền có bị inert chỉ nhờ hai thay đổi trên không?
3. Nếu yêu cầu phải chặn tương tác nền, nên thay lời gọi API thế nào?

### Bài 3: Viết popover khai báo

Viết một nút “Giải thích thuộc tính `lang`” để mở popover `auto`, nội dung có tiêu đề và mô tả ngắn về ngôn ngữ tài liệu; thêm nút đóng bằng `popovertargetaction="hide"`. Không dùng `onclick`.

### Bài 4: Popover `manual` có phải modal?

Một người viết cho rằng `popover="manual"` sẽ hoạt động như một modal vì “nó không tự đóng”. Hãy giải thích vì sao **không tự đóng** khác **không thể tương tác với nền**. Nêu cách đặt nút đóng rõ ràng cho manual popover.

### Bài 5: Sửa modal thiếu ngữ nghĩa

```html
<button id="mo">Xác nhận</button>
<div id="hop-thoai" style="position: fixed; z-index: 9999">
  <p>Bạn muốn tiếp tục?</p>
  <button>OK</button>
</div>
```

Hãy nêu ít nhất bốn vấn đề về ngữ nghĩa hoặc tương tác, rồi viết một phiên bản dùng `dialog` với tiêu đề, nút Hủy và nút Tiếp tục. Chỉ cần mô tả hoặc viết script mở modal, không phải triển khai backend.

### Bài 6: Thiết kế fallback khi JavaScript lỗi

Ứng dụng cần đưa người dùng tới trang xác nhận rời bài. Nhà phát triển tạo `<button type="button">Rời bài</button>` và chỉ gắn listener `showModal()`. Hãy đề xuất cách giữ chức năng cốt lõi khi JS không tải và giải thích vì sao không được dùng một yêu cầu GET để xóa dữ liệu thật.

### Bài 7: Quan sát focus và top layer

Trên một trang có một modal `dialog`, một popover `auto` và nhiều input nền, hãy lập kế hoạch kiểm tra:

- Focus khi vừa mở modal.
- Tab qua các điều khiển trong modal.
- Escape và focus sau khi đóng.
- Tương tác với nền khi popover mở.
- Kết quả khi tắt CSS hoặc JS.

Những kết quả nào là dấu hiệu bạn đang nhầm **top layer** với **modal**?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) popover `auto` hoặc `details`; (2) modal dialog hoặc một trang xác nhận riêng nếu phù hợp; (3) `details`; (4) non-modal dialog hoặc vùng công cụ không modal; (5) thông báo trạng thái bằng chữ trong trang, không cần modal. Mục tiêu là không khóa giao diện nếu người dùng không cần đưa ra quyết định bắt buộc.

**Bài 2:** (1) Chưa: `show()` mở dialog không modal. (2) Không: CSS và ARIA không tự tạo inert. (3) Sử dụng `showModal()` cùng điều khiển đóng, tiêu đề và focus hợp lý. Tránh đặt `aria-modal="true"` khi hành vi thực tế vẫn là không modal.

**Bài 3:** Một lời giải:

```html
<button type="button" popovertarget="giai-thich-lang">
  Giải thích thuộc tính lang
</button>

<div id="giai-thich-lang" popover="auto">
  <h2>Ngôn ngữ tài liệu</h2>
  <p>
    Thuộc tính lang giúp khai báo ngôn ngữ của nội dung,
    ví dụ lang="vi" cho tài liệu tiếng Việt.
  </p>
  <button type="button"
          popovertarget="giai-thich-lang"
          popovertargetaction="hide">
    Đóng
  </button>
</div>
```

**Bài 4:** `manual` không light-dismiss theo cách của `auto`, nhưng **không làm nền inert hay khóa focus**. Cần một nút đóng có `popovertarget="id"` và `popovertargetaction="hide"` hoặc API `hidePopover()` khi phù hợp.

**Bài 5:** Vấn đề: `div` không tự có ngữ nghĩa dialog/modal; không khóa nền; không quản lý focus; không có tên truy cập được; không có nút Hủy; không có xử lý Escape/khôi phục focus. Ví dụ:

```html
<button type="button" id="mo">Xác nhận</button>

<dialog id="hop-thoai" aria-labelledby="tieu-de">
  <h2 id="tieu-de">Xác nhận thao tác</h2>
  <p>Bạn muốn tiếp tục?</p>
  <form method="dialog">
    <button value="huy" autofocus>Hủy</button>
    <button value="tiep-tuc">Tiếp tục</button>
  </form>
</dialog>

<script>
  document.querySelector("#mo").addEventListener("click", () => {
    document.querySelector("#hop-thoai").showModal();
  });
</script>
```

Nếu thao tác thật sự làm thay đổi dữ liệu, xử lý kết quả `tiep-tuc` bằng quy trình có kiểm tra quyền và xác nhận phía máy chủ, không chỉ coi nút trong form `method="dialog"` là đã thực hiện tác vụ.

**Bài 6:** Đặt một `<a href="/xac-nhan-roi-bai">Rời bài</a>` có đích là trang xác nhận hợp lệ. Khi JS khả dụng, có thể chặn hành vi điều hướng mặc định để mở modal; xác nhận trong modal vẫn đến trang xác nhận hoặc gửi một yêu cầu POST được bảo vệ theo thiết kế. Một hành động xóa dữ liệu không nên diễn ra chỉ bằng GET vì GET dùng cho truy xuất tài nguyên an toàn, không phải tác vụ gây thay đổi trạng thái.

**Bài 7:** Modal: tên rõ, focus vào vùng dialog, Tab không rơi vào nền inert, Escape cho hủy thích hợp và focus quay lại hợp lý. Popover: có thể tới nội dung và trở lại thao tác nền; nó không inert dù hiển thị ở top layer. Khi CSS/JS lỗi, chức năng cốt lõi vẫn có đường dự phòng. Nếu cho rằng một popover chỉ cần `z-index` cao là có khóa focus, đó là nhầm hai khái niệm.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — The dialog element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-dialog-element): cơ chế dialog, `show()`, `showModal()`, `close()`, focus và trạng thái modal.
- [WHATWG HTML Living Standard — The popover attribute](https://html.spec.whatwg.org/multipage/popover.html): popover, light dismiss và các thuộc tính điều khiển khai báo.
- [MDN — `<dialog>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog): ví dụ, sự kiện và phương thức.
- [MDN — Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API): tạo nội dung nổi với thuộc tính `popover` và điều khiển tương ứng.
- [MDN — `<details>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details): nội dung mở rộng trong luồng trang.
- [W3C WAI-ARIA Authoring Practices — Dialog (Modal) Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): kỳ vọng đối với tên, focus và tương tác bàn phím trong modal.

## Ghi nhớ

- **Modal** không chỉ “nổi lên”: nó yêu cầu người dùng hoàn thành hoặc hủy tương tác trước khi tiếp tục với nền. `dialog.showModal()` cung cấp cơ chế modal gốc.
- **Non-modal** không khóa nền: `dialog.show()`, popover hoặc `details` phù hợp cho các tình huống khác nhau, tùy nội dung.
- **Popover đang ở top layer vẫn không đồng nghĩa với modal**. `popover="auto"` hỗ trợ light dismiss; `popover="manual"` cần cách đóng rõ ràng.
- **`<dialog open>` không tự là modal**, CSS `z-index`, lớp phủ tối hay `aria-modal="true"` cũng không tự làm nền inert hoặc cài đặt focus trap.
- Cần **tên truy cập được, nút đóng, focus phù hợp và thao tác bàn phím**; với lựa chọn nguy hiểm, nên ưu tiên focus ban đầu an toàn.
- Với tương tác chỉ cần hiện/ẩn ngắn, **HTML khai báo** như `popovertarget` hoặc `details` có thể tránh phụ thuộc JavaScript. Với tác vụ cần modal, hãy chuẩn bị **đường đi dự phòng** khi script hoặc API không khả dụng.
- Modal hay popover chỉ là giao diện: **máy chủ vẫn chịu trách nhiệm kiểm tra quyền và xử lý hành động thật**, đồng thời tài liệu HTML cần giữ lại nội dung thiết yếu khi tài nguyên gặp lỗi.

Một thiết kế tốt trong **WEB_HTML** chọn đúng mức độ can thiệp: **chặn tương tác chỉ khi thật sự cần**, và để người dùng tiếp tục công việc khi họ chỉ muốn đọc thêm hoặc điều chỉnh tùy chọn. Sự khác biệt giữa modal và nội dung nổi không modal phải được thể hiện bằng cả **ngữ nghĩa HTML, hành vi focus và cách đóng**, chứ không chỉ bằng màu nền hay vị trí trên màn hình.
