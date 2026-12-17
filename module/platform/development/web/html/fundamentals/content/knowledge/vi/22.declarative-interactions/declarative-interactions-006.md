# Dùng closedby để xác định cách đóng dialog và giữ nút đóng dự phòng

Một cửa sổ thông báo có thể cho phép đóng bằng phím **Esc**, thao tác **Back** trên thiết bị phù hợp, nút **Đóng**, hoặc bấm ra ngoài hộp thoại. Nhưng không phải hộp thoại nào cũng nên đóng bằng mọi cách: một hướng dẫn ngắn có thể cho phép bấm bên ngoài để đóng, còn biểu mẫu đang chỉnh sửa dễ làm mất dữ liệu nếu người dùng vô tình chạm vào nền trang.

HTML cung cấp thuộc tính `closedby` trên `<dialog>` để **mô tả những kiểu hành động đóng mà người dùng được phép thực hiện**. Ba giá trị chính là `any`, `closerequest` và `none`. Tuy nhiên, thuộc tính này **không thay thế một nút đóng rõ ràng bên trong hộp thoại**: trình duyệt có thể chưa hỗ trợ `closedby`, một người có thể không dùng được Esc hoặc thao tác chạm, và thao tác đóng bằng nút cũng dễ khám phá hơn đối với nhiều người dùng.

Bài học thuộc chương **Tương tác khai báo** của module **WEB_HTML**: xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận, gồm cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi tải chậm hoặc gặp lỗi. Trọng tâm ở đây là **thiết kế chính sách đóng `<dialog>` bằng thuộc tính HTML**, và bảo đảm luôn có đường thoát/đường dùng nội dung phù hợp.

Sau bài này, bạn có thể:

- Giải thích vai trò của `<dialog>`, cách mở bằng `showModal()` hoặc `show()`, và sự khác biệt giữa modal và non-modal.
- Sử dụng đúng `closedby="any"`, `closedby="closerequest"` và `closedby="none"`.
- Phân biệt **light dismiss**, **close request của nền tảng** và **cách đóng do tác giả cung cấp**.
- Xây dựng nút **Đóng/Hủy** bằng `<form method="dialog">` để người dùng không phụ thuộc vào việc trình duyệt có hỗ trợ `closedby` hay không.
- Phân biệt `close()`, `requestClose()`, sự kiện `cancel` và `close`.
- Bảo vệ nội dung chưa lưu, đặt tên dialog, kiểm tra focus/bàn phím và cung cấp cách xem nội dung khi JavaScript hoặc tính năng mới không hoạt động.
- Kiểm thử nhiều trình duyệt, tình huống mất tài nguyên và các đường đóng khác nhau.

## 1. dialog là một phần tử tương tác có ngữ nghĩa

`<dialog>` đại diện cho một hộp thoại hoặc một thành phần tương tác dạng cửa sổ con. Nó khác với một `<div>` được tô viền và đặt nổi bằng CSS: trình duyệt có thể hỗ trợ quản lý hiển thị, focus, lớp hiển thị trên cùng và một số tương tác đóng theo nền tảng.

Ví dụ cấu trúc chưa mở:

```html
<dialog id="dialog-huong-dan" aria-labelledby="tieu-de-huong-dan">
  <h2 id="tieu-de-huong-dan">Hướng dẫn gửi bài</h2>
  <p>Kiểm tra tiêu đề và nội dung trước khi nộp.</p>

  <form method="dialog">
    <button type="submit">Đóng hướng dẫn</button>
  </form>
</dialog>
```

Ở trạng thái không có `open` và chưa được mở bằng API, dialog thường **không hiển thị**. HTML vẫn chứa nội dung bên trong trong DOM; người dùng sẽ chỉ tương tác với hộp thoại khi nó được mở theo cách phù hợp.

Điểm ngữ nghĩa quan trọng:

- `<dialog>` xác định hộp thoại.
- `aria-labelledby` liên kết dialog với tiêu đề hiển thị, giúp công nghệ hỗ trợ có tên dễ hiểu cho hộp thoại.
- `<form method="dialog">` cùng nút submit cung cấp **cách đóng do tác giả chỉ định**.
- `closedby` — nếu thêm vào — **quyết định các kiểu hành động đóng bổ sung** mà trình duyệt cho phép; nó không tự tạo nút đóng.

### 1.1. Dialog có cần JavaScript không?

Để mở bằng API, có thể dùng JavaScript:

```javascript
const dialog = document.getElementById("dialog-huong-dan");
const nutMo = document.getElementById("mo-huong-dan");

nutMo?.addEventListener("click", () => {
  dialog?.showModal();
});
```

Ngoài ra, những trình duyệt hỗ trợ **lệnh HTML khai báo** có thể cho nút mở dialog bằng `command="show-modal"` và `commandfor` mà không phải tự viết click handler; phần này sẽ được giải thích sau. Vì mức hỗ trợ các tính năng mới có thể khác nhau, **không được dựa vào một kỹ thuật mở duy nhất mà bỏ qua phương án dự phòng**.

Khi dialog đã mở, nút `<form method="dialog">` có thể đóng nó **mà không cần tự viết handler gọi `close()`** trong các trình duyệt hỗ trợ dialog và form method này.

## 2. Ba đường đóng khác nhau cần phân biệt

Với dialog, nên phân biệt rõ ba loại hành động:

| Loại hành động | Ví dụ | Ai thực hiện? |
| --- | --- | --- |
| **Light dismiss** | Nhấp/chạm bên ngoài hộp thoại; vùng ngoài hộp không phải nút Đóng | Trình duyệt xử lý khi chính sách cho phép. |
| **Close request từ nền tảng** | Nhấn `Esc` trên desktop; hành động Back/dismiss trên một số thiết bị | Trình duyệt/hệ điều hành gửi yêu cầu đóng tương ứng. |
| **Đóng do tác giả chỉ định** | Nút “Đóng”, nút “Hủy”, `<form method="dialog">`, gọi `close()` hoặc `requestClose()` | Giao diện hoặc mã của ứng dụng cung cấp. |

Một dialog có thể cho phép một số loại nhưng không cho phép những loại khác. Chẳng hạn, hộp thoại xem nhanh ảnh có thể cho phép bấm nền ngoài để đóng; hộp thoại xác nhận xóa có thể yêu cầu nhấn nút **Hủy** hoặc **Xác nhận** rõ ràng.

### 2.1. Light dismiss không đồng nghĩa bấm nút Đóng

`closedby="any"` cho phép light dismiss trong trình duyệt hỗ trợ. Điều đó **không làm xuất hiện một nút** trong nội dung dialog và không cung cấp thông báo bằng chữ cho người không biết có thể nhấn ngoài vùng.

Vì thế, kể cả khi muốn người dùng đóng bằng thao tác nhẹ, hãy có **một điều khiển Đóng được nhìn thấy và đặt tên rõ**.

### 2.2. Esc không phải cách thoát duy nhất

Một số người dùng thao tác bằng chuột, cảm ứng, thiết bị hỗ trợ hoặc phương thức điều khiển không có phím Esc. Ngoài ra, trình duyệt hoặc bối cảnh nhúng có thể không xử lý phím theo cách bạn tưởng. Do đó, **“Có thể nhấn Esc” không đủ để coi hộp thoại đã dễ tiếp cận**.

## 3. Cú pháp closedby: any, closerequest, none

Thuộc tính `closedby` đặt trực tiếp trên phần tử `<dialog>`:

```html
<dialog closedby="any">
  <!-- Cho phép light dismiss, close request và nút do tác giả tạo. -->
</dialog>

<dialog closedby="closerequest">
  <!-- Cho phép close request và nút do tác giả tạo. -->
</dialog>

<dialog closedby="none">
  <!-- Chỉ cho phép cơ chế đóng do tác giả chỉ định. -->
</dialog>
```

Bảng ý nghĩa:

| Giá trị | Bấm/chạm ngoài dialog | Esc/Back yêu cầu đóng | Nút Đóng của tác giả |
| --- | --- | --- | --- |
| `any` | **Có** nếu trình duyệt hỗ trợ light dismiss cho dialog | **Có** | **Có** |
| `closerequest` | **Không** theo chính sách này | **Có** | **Có** |
| `none` | **Không** theo chính sách này | **Không** theo cơ chế close request nền tảng | **Có** |
| Bỏ `closedby` hoặc giá trị không hợp lệ | Theo **trạng thái tự động (Auto)** | Theo Auto | **Có** |

**Chú ý:** Bảng mô tả hành vi của trình duyệt hỗ trợ thuộc tính. Nếu trình duyệt chưa hiểu `closedby`, nó có thể **bỏ qua thuộc tính** và dùng hành vi dialog mặc định. Điều này đặc biệt quan trọng khi thử `closedby="any"` hoặc `closedby="none"`.

### 3.1. closedby không phải thuộc tính Boolean

`closedby` là thuộc tính nhận **một giá trị từ danh sách quy định**, không phải bật/tắt bằng sự hiện diện như `required` hoặc `disabled`.

```html
<!-- Có ý nghĩa rõ ràng. -->
<dialog closedby="any"></dialog>
<dialog closedby="closerequest"></dialog>
<dialog closedby="none"></dialog>

<!-- Không phải cú pháp bật/tắt hợp lệ theo ý định. -->
<dialog closedby></dialog>
<dialog closedby="false"></dialog>
<dialog closedby="true"></dialog>
```

Khi giá trị thiếu hoặc không hợp lệ, chính sách thường rơi về trạng thái **Auto**, không phải được hiểu là false/true hay tự suy ra `none` từ chuỗi `"false"`.

### 3.2. Không viết tên giá trị theo cách phỏng đoán

Các chuỗi sau **không phải giá trị chính thức** của thuộc tính:

```html
<!-- Không đúng tên giá trị. -->
<dialog closedby="close-request"></dialog>
<dialog closedby="outside"></dialog>
<dialog closedby="escape"></dialog>
<dialog closedby="auto"></dialog>
```

Trạng thái Auto là **hành vi khi thiếu hoặc giá trị không hợp lệ**, không phải một trong ba giá trị khai báo hợp lệ cần dùng. Khi muốn ý định rõ ràng, chọn `any`, `closerequest` hoặc `none`.

## 4. Hành vi Auto: modal và non-modal không giống nhau

Nếu không chỉ định `closedby`, chính sách phụ thuộc vào cách dialog được mở.

- Dialog mở bằng `showModal()` có hành vi mặc định **tương đương `closedby="closerequest"`**.
- Dialog mở bằng `show()` hoặc cách không tạo modal có hành vi mặc định **tương đương `closedby="none"`**.

Ví dụ:

```html
<dialog id="modal-mac-dinh" aria-labelledby="modal-title">
  <h2 id="modal-title">Hộp thoại modal</h2>
  <form method="dialog">
    <button>Đóng</button>
  </form>
</dialog>

<dialog id="nonmodal-mac-dinh" aria-labelledby="nonmodal-title">
  <h2 id="nonmodal-title">Hộp thoại không modal</h2>
  <form method="dialog">
    <button>Đóng</button>
  </form>
</dialog>
```

```javascript
const modal = document.getElementById("modal-mac-dinh");
const nonModal = document.getElementById("nonmodal-mac-dinh");

// Ví dụ tách biệt để so sánh, không gọi liên tiếp trong một UI thật:
// modal.showModal();
// nonModal.show();
```

Điều này không có nghĩa modal **không thể** dùng `closedby="any"` hoặc non-modal **không thể** khai báo giá trị khác. Nó chỉ mô tả chính sách **mặc định** khi tác giả chưa chọn.

### 4.1. showModal() tạo modal đúng nghĩa

Khi dùng `dialog.showModal()`, trình duyệt đưa dialog vào lớp hiển thị trên cùng và thông thường khiến phần còn lại của tài liệu trở nên **inert** đối với tương tác trong khi modal đang mở. Trình duyệt hỗ trợ xử lý focus và có thể dựng lớp `::backdrop` phía sau.

```javascript
const dialog = document.querySelector("dialog");
dialog?.showModal();
```

Với `dialog.show()`, dialog được hiển thị **không modal**; phần nền trang không bị khóa tương tác theo cùng cách.

Đừng nhầm thêm một lớp phủ CSS với việc tạo modal có ngữ nghĩa. Một `<div>` nổi lên nhưng không quản lý bàn phím/focus tương ứng sẽ cần nhiều công việc hơn để có trải nghiệm đúng.

### 4.2. Không dùng open thay cho showModal()

```html
<!-- Đây là dialog có open, không tự biến thành modal. -->
<dialog open>
  <p>Nội dung đang hiển thị theo cơ chế non-modal.</p>
</dialog>
```

Thuộc tính `open` cho biết trạng thái hiển thị, nhưng đặt `open` trực tiếp **không tương đương** `showModal()`. Đặc biệt, không nên tự bật/tắt `open` như phương pháp đóng modal:

```javascript
// Không khuyến nghị dùng để đóng modal:
// dialog.removeAttribute("open");

// Ưu tiên API đóng tương ứng:
dialog.close();
```

Tự gỡ `open` có thể khiến sự kiện `close`, trạng thái dialog hoặc việc khóa tài liệu không được cập nhật như mong đợi. Dùng `close()` hoặc `requestClose()` khi cần đóng bằng mã.

## 5. closedby="any": cho phép bấm ngoài để đóng

Một dialog hướng dẫn ngắn, không có dữ liệu đang nhập, có thể phù hợp với `closedby="any"`:

```html
<button id="open-tip" type="button">Xem mẹo viết HTML</button>

<dialog id="tip-dialog"
        closedby="any"
        aria-labelledby="tip-title">
  <h2 id="tip-title">Mẹo viết HTML ngữ nghĩa</h2>
  <p>
    Dùng một tiêu đề h1 mô tả mục tiêu trang;
    các phần nội dung có thể dùng heading theo cấu trúc hợp lý.
  </p>

  <form method="dialog">
    <button type="submit">Đóng mẹo</button>
  </form>
</dialog>
```

```javascript
const openTip = document.getElementById("open-tip");
const tipDialog = document.getElementById("tip-dialog");

openTip?.addEventListener("click", () => {
  tipDialog?.showModal();
});
```

Trong trình duyệt hỗ trợ `closedby="any"`, khi modal đang mở, người dùng có thể:

1. Nhấp/chạm bên ngoài nội dung dialog để light dismiss.
2. Dùng thao tác close request phù hợp, chẳng hạn Esc.
3. Kích hoạt nút **Đóng mẹo**.

Nút Đóng vẫn hữu ích nếu trình duyệt **chưa hỗ trợ light dismiss bằng closedby** hoặc người dùng không thể thực hiện thao tác nhấp ngoài.

### 5.1. Không tự viết click handler toàn trang chỉ để đóng

Một cách triển khai cũ là bắt sự kiện `click` hoặc `pointerdown` rồi suy đoán người dùng có nhấp ngoài dialog hay không. Việc này dễ phát sinh lỗi:

- Nhấp vào nội dung, vùng đệm hoặc phần tử con có thể bị hiểu sai là nhấp ngoài.
- Kéo chuột từ trong ra ngoài hoặc từ ngoài vào trong có thể bị coi như yêu cầu đóng.
- Nhiều hộp thoại chồng nhau khó xác định cái nào được phép đóng.
- Tương tác trên thiết bị cảm ứng và trình đọc màn hình có thể không giống chuột.
- Cơ chế tự viết có thể bypass sự kiện `cancel` nếu gọi trực tiếp `close()`.

Nếu đã dùng trình duyệt hỗ trợ `closedby="any"`, **không cần tự bổ sung listener light-dismiss chỉ để có hành vi này**. Khi cần tương thích với trình duyệt cũ, hãy cân nhắc tính năng thật sự cần thiết và bảo đảm nút Đóng luôn hoạt động, thay vì mặc định tạo thêm một hệ thống đóng thủ công phức tạp.

### 5.2. Không bật light dismiss cho mọi tình huống

Một biểu mẫu đang nhập nhiều trường có nguy cơ mất nội dung nếu người dùng vô ý chạm ra ngoài. Khi đó `closedby="closerequest"` hoặc thiết kế xác nhận trước khi thoát thường phù hợp hơn. Lựa chọn cần dựa trên **mức độ rủi ro của việc đóng**, không chỉ cảm giác giao diện giống một hộp popover.

## 6. closedby="closerequest": nhận Esc/Back nhưng không light dismiss

`closedby="closerequest"` cho phép trình duyệt xử lý **close request** của nền tảng và cơ chế đóng do ứng dụng cung cấp, nhưng không cho phép đóng bằng nhấp ngoài theo chính sách này.

```html
<button id="open-form-guide" type="button">Xem hướng dẫn</button>

<dialog id="form-guide"
        closedby="closerequest"
        aria-labelledby="form-guide-title">
  <h2 id="form-guide-title">Trước khi gửi biểu mẫu</h2>
  <p>Hãy kiểm tra các thông tin đã nhập.</p>

  <form method="dialog">
    <button type="submit">Đã hiểu, đóng hướng dẫn</button>
  </form>
</dialog>
```

Khi dialog được mở bằng `showModal()`:

- Esc hoặc hành động Back/dismiss tương ứng **có thể đóng** thông qua close request.
- Nhấp vào vùng ngoài hộp **không phải** một cách đóng được cho phép bởi `closerequest`.
- Nút **Đã hiểu, đóng hướng dẫn** vẫn đóng dialog theo cơ chế tác giả cung cấp.

Đây cũng là **hành vi mặc định của modal không khai báo closedby** trong trình duyệt hỗ trợ đặc tả tương ứng. Tuy vậy, khai báo rõ giúp người đọc mã biết ý định thiết kế.

### 6.1. Esc có thể bị chặn bởi xử lý cancel

Close request có thể tạo sự kiện `cancel`; nếu handler gọi `preventDefault()`, dialog có thể ở lại mở. Việc này được dùng khi cần cảnh báo về dữ liệu chưa lưu, nhưng không nên chặn Esc một cách tùy tiện mà không có cách thoát.

Chi tiết sự kiện và ví dụ bảo vệ dữ liệu nằm ở phần sau.

## 7. closedby="none": chỉ dùng cơ chế đóng do tác giả chỉ định

`closedby="none"` yêu cầu trình duyệt **không đóng theo light dismiss hoặc close request mặc định**. Người dùng phải dùng một cơ chế do ứng dụng cung cấp.

Ví dụ hộp thoại chọn một hành động:

```html
<dialog id="confirm-dialog"
        closedby="none"
        aria-labelledby="confirm-title"
        aria-describedby="confirm-description">

  <h2 id="confirm-title">Rời bài đang soạn?</h2>
  <p id="confirm-description">
    Thay đổi chưa lưu sẽ bị mất nếu bạn rời trang soạn thảo.
  </p>

  <form method="dialog">
    <button type="submit" value="keep" autofocus>
      Tiếp tục chỉnh sửa
    </button>
    <button type="submit" value="leave">
      Rời mà không lưu
    </button>
  </form>
</dialog>
```

Với dialog đang được mở bằng `showModal()`:

- Khi hỗ trợ `closedby="none"`, nhấn Esc hoặc chạm nền **không phải** đường đóng thông thường.
- Người dùng vẫn có thể chọn một trong **hai nút rõ ràng**.
- `<form method="dialog">` giúp dialog được đóng qua việc gửi form theo phương thức dialog.
- `autofocus` trên nút an toàn “Tiếp tục chỉnh sửa” có thể giúp focus khởi đầu ở lựa chọn ít phá hủy hơn.

**Tuyệt đối tránh thiết kế `closedby="none"` mà không cung cấp đường thoát.** Điều này dễ tạo hộp thoại khóa người dùng, đặc biệt với người thao tác bằng công nghệ hỗ trợ. Một dialog yêu cầu xác nhận vẫn cần nút **Hủy**, **Quay lại** hoặc cách đóng tương đương, dễ tìm và kích hoạt được bằng bàn phím.

### 7.1. "none" không phải khóa bảo mật

`closedby="none"` là **quy tắc tương tác giao diện**, không phải cơ chế phân quyền hay bảo vệ dữ liệu. Script có quyền vẫn có thể gọi `dialog.close()`, một form `method="dialog"` vẫn có thể đóng, và trình duyệt không hỗ trợ thuộc tính có thể xử lý Esc theo hành vi mặc định.

Nếu quy trình thực sự cần người dùng hoàn tất một điều kiện nghiệp vụ trước khi rời đi, điều kiện đó phải được xác minh ở **máy chủ hoặc hệ thống điều khiển trạng thái phù hợp**, không chỉ dựa vào `closedby="none"` để ngăn một hành động.

### 7.2. Đóng thông qua form không có nghĩa đã hoàn tất tác vụ

Trong ví dụ xác nhận, nhấn “Rời mà không lưu” có thể làm dialog đóng. Nhưng nó **không tự điều hướng trang** và không xóa bản nháp. Nếu ứng dụng muốn rời trang, cần thiết kế hành động tương ứng một cách an toàn và xác minh ý định.

Nên phân biệt “**đóng hộp thoại**” với “**hoàn tất giao dịch, lưu dữ liệu hoặc xóa tài nguyên**”. HTML dialog không tự thực hiện quy tắc nghiệp vụ.

## 8. Giữ nút Đóng dự phòng bằng form method="dialog"

Một mẫu rất hữu ích là đặt **nút đóng thật trong mọi dialog**, bất kể giá trị `closedby`:

```html
<dialog id="more-info"
        closedby="any"
        aria-labelledby="more-info-title">

  <h2 id="more-info-title">Giải thích bổ sung</h2>
  <p>
    Trình duyệt chuyển HTML thành DOM trước khi
    tính bố cục và hiển thị nội dung.
  </p>

  <form method="dialog">
    <button type="submit" value="close">
      Đóng giải thích
    </button>
  </form>
</dialog>
```

Khi nút được kích hoạt trong một dialog mở, form có `method="dialog"` **đóng dialog** thay vì gửi yêu cầu HTTP tới một endpoint.

Những lợi ích:

1. **Có mục tiêu điều khiển nhìn thấy được:** người dùng không phải đoán có thể bấm ngoài hay nhấn Esc.
2. **Không cần JavaScript riêng để đóng:** giảm phụ thuộc vào script đóng trong khi dialog đã được mở.
3. **Dùng được bằng bàn phím:** `<button>` native hỗ trợ focus và kích hoạt.
4. **Hoạt động khi `closedby` không được hỗ trợ:** nút vẫn là đường đóng trong những trình duyệt đã hỗ trợ `<dialog>` và `method="dialog"`.
5. **Đúng ngữ nghĩa:** trình duyệt biết đây là submitter của một form dành riêng cho hành động đóng dialog.

### 8.1. form method="dialog" không gửi dữ liệu lên server

```html
<form method="dialog">
  <button type="submit" value="dismiss">Đóng</button>
</form>
```

Đây **không phải** form đăng ký, thanh toán hay lưu bài viết; phương thức `dialog` đóng hộp thoại thay vì tạo request POST thông thường. Nếu cần lưu dữ liệu lên server, phải dùng một cơ chế gửi phù hợp riêng và chỉ đóng sau khi đã có kết quả mong muốn.

### 8.2. Tránh lồng form sai cấu trúc

HTML không cho phép lồng `<form>` trực tiếp vào `<form>`. Nếu dialog đã chứa form nhập liệu, đừng chèn thêm một `<form method="dialog">` bên trong form đó.

Cách tổ chức an toàn thường là:

- Với dialog thông tin, một `<form method="dialog">` riêng cho nút Đóng.
- Với dialog có form nhập liệu, thiết kế rõ hành động **Lưu** và **Hủy**, cân nhắc `formmethod="dialog"` trên một nút submit hoặc nút `type="button"` gọi API đóng theo quy trình phù hợp.
- Nếu cần xác nhận dữ liệu chưa lưu, xem xét `requestClose()` cùng sự kiện `cancel` thay vì để mọi nút đóng thẳng, bỏ qua bước xác nhận.

Ví dụ nút Hủy thuộc form nhập liệu:

```html
<dialog id="edit-dialog"
        closedby="closerequest"
        aria-labelledby="edit-title">
  <h2 id="edit-title">Sửa tên bài học</h2>

  <form action="/doi-ten" method="post">
    <label for="lesson-name">Tên bài học</label>
    <input id="lesson-name" name="title" required>

    <button type="submit">Lưu thay đổi</button>

    <button type="submit"
            formmethod="dialog"
            formnovalidate
            value="cancel">
      Hủy và đóng
    </button>
  </form>
</dialog>
```

Nút Hủy có `formmethod="dialog"` nên chọn cách đóng dialog thay vì gửi dữ liệu tới `/doi-ten`; `formnovalidate` tránh để ràng buộc `required` cản thao tác hủy theo mục đích của ví dụ. Nút **Lưu thay đổi** vẫn là gửi POST thông thường, và server phải kiểm tra dữ liệu.

**Cảnh báo:** Nếu có thay đổi chưa lưu và cần cảnh báo riêng trước khi hủy, việc dùng `formmethod="dialog"` để đóng thẳng **không tự thực hiện** bước cảnh báo đó. Hãy thiết kế hành động Hủy có xử lý phù hợp, không coi `closedby` là giải pháp đầy đủ cho bảo vệ dữ liệu.

### 8.3. Nút đóng không thay thế nội dung dự phòng bên ngoài dialog

Nút Đóng là đường thoát **khi dialog đã xuất hiện**. Nếu toàn bộ nội dung cốt lõi của bài nằm trong dialog và JavaScript dùng để mở không chạy, người dùng có thể không xem được gì. Nội dung quan trọng cần có **đường đọc độc lập trong HTML chính**, chẳng hạn một đoạn tóm tắt và liên kết đến trang hướng dẫn.

## 9. Trang hoàn chỉnh: progressive enhancement, closedby và nút đóng

Ví dụ sau đặt nội dung chính trong HTML thông thường. Nút **Mở mẹo** ban đầu bị ẩn; khi trình duyệt hỗ trợ API mở modal và JavaScript khởi tạo được, nút mới xuất hiện. Dialog có `closedby="any"` để cho phép light dismiss trên trình duyệt hỗ trợ, **nhưng luôn có nút Đóng bằng form method="dialog"**.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Bài học HTML về dialog và cách đóng an toàn.">
  <title>Hướng dẫn sử dụng dialog – Học HTML</title>

  <style>
    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.55;
    }
    dialog {
      max-width: min(90vw, 34rem);
      border: 1px solid #555;
      border-radius: 0.6rem;
      padding: 1.25rem;
    }
    dialog::backdrop {
      background: rgb(0 0 0 / 0.5);
    }
    button {
      font: inherit;
      padding: 0.5rem 0.9rem;
    }
    button:focus-visible, a:focus-visible {
      outline: 3px solid #1762ae;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Danh sách bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Cách trình duyệt hiểu tài liệu HTML</h1>

    <p>
      Trình duyệt phân tích HTML và xây dựng cây DOM.
      Các phần tử ngữ nghĩa giúp mô tả cấu trúc nội dung.
    </p>

    <section aria-labelledby="tom-tat-title">
      <h2 id="tom-tat-title">Tóm tắt nội dung</h2>
      <p>
        Hãy dùng heading đúng cấp, biểu mẫu có nhãn rõ ràng
        và liên kết có tên thể hiện đích đến.
      </p>

      <button id="mo-meo" type="button" hidden>
        Xem mẹo bổ sung trong hộp thoại
      </button>

      <p>
        <a href="/tai-lieu/meo-html.html">
          Đọc đầy đủ mẹo HTML trên trang riêng
        </a>
      </p>
    </section>

    <dialog id="meo-dialog"
            closedby="any"
            aria-labelledby="meo-title">
      <h2 id="meo-title">Mẹo đọc HTML</h2>
      <p>
        Khi trang có nhiều mục, hãy dùng tiêu đề có thứ bậc.
        Liên kết nên mô tả đích đến thay vì chỉ ghi "Bấm vào đây".
      </p>

      <form method="dialog">
        <button type="submit" value="close">
          Đóng mẹo
        </button>
      </form>
    </dialog>
  </main>

  <script>
    const nutMo = document.getElementById("mo-meo");
    const hopThoai = document.getElementById("meo-dialog");

    if (nutMo && hopThoai &&
        typeof hopThoai.showModal === "function") {
      nutMo.addEventListener("click", () => {
        if (!hopThoai.open) hopThoai.showModal();
      });
      nutMo.hidden = false;
    }
  </script>
</body>
</html>
```

Các điểm cần phân tích:

1. **Nội dung quan trọng không nằm chỉ trong dialog.** Phần tóm tắt đã có ở trang chính.
2. **Nút mở bị ẩn ban đầu.** Nếu JavaScript không chạy hoặc trình duyệt không hỗ trợ `showModal()`, người dùng không gặp một nút trống chức năng.
3. **Đường đọc độc lập:** liên kết đến trang tài liệu vẫn xuất hiện trong HTML. URL ví dụ `/tai-lieu/meo-html.html` phải tồn tại khi triển khai thật.
4. **Mở modal bằng API:** `showModal()` tạo trạng thái modal; thuộc tính `closedby="any"` chỉ điều chỉnh cách người dùng đóng.
5. **Nút đóng nội bộ:** `<form method="dialog">` bảo đảm có cách đóng ngay cả khi light dismiss chưa được trình duyệt hỗ trợ.
6. **Tên dialog dễ hiểu:** `aria-labelledby="meo-title"` trỏ tới tiêu đề.
7. **CSS chỉ cải thiện giao diện:** nếu CSS không tải, dialog vẫn có ngữ nghĩa và các điều khiển native.
8. **Tránh mở lại khi đã mở:** ví dụ kiểm tra `!hopThoai.open` trước khi gọi API.
9. **Không phụ thuộc mạng ngoài cho chức năng đóng:** nút đóng native không cần thư viện JavaScript khác hoặc tệp CSS từ CDN.

Đây là mã mẫu cho việc học, chưa có điều hướng hoặc máy chủ thật ở các URL minh họa. Khi triển khai, hãy kiểm tra trình duyệt mục tiêu, bàn phím và cách hiển thị trong các bối cảnh nhúng khác nhau.

## 10. Đóng bằng close(), requestClose() và sự kiện cancel/close

Ngoài `<form method="dialog">`, HTMLDialogElement có API liên quan đến đóng. Cần phân biệt **đóng ngay** với **yêu cầu đóng có thể bị hủy**.

### 10.1. close() đóng trực tiếp

```javascript
const dialog = document.getElementById("meo-dialog");

// Ví dụ gọi khi người dùng đã chọn hành động phù hợp:
dialog?.close("done");
```

`close()` đóng dialog. Đối số chuỗi tùy chọn cập nhật `returnValue` của dialog để ứng dụng biết kết quả theo một số luồng. API này **không phát `cancel` trước khi đóng**, nên một handler `cancel` không thể chặn trực tiếp việc gọi `close()`.

Nếu dialog đang chứa dữ liệu chưa lưu, việc gọi thẳng `close()` có thể bỏ qua cơ chế hỏi lại đang được gắn ở `cancel`.

### 10.2. requestClose() yêu cầu đóng, cho phép hủy

```javascript
const dialog = document.getElementById("meo-dialog");

// Dùng trong môi trường hỗ trợ API:
// dialog?.requestClose("cancel");
```

`requestClose()` gửi **yêu cầu đóng** đến dialog: trước tiên nó tạo sự kiện `cancel`, và nếu sự kiện không bị chặn bởi `preventDefault()`, dialog sẽ đóng và phát `close`.

Điểm tinh tế nhưng quan trọng: **`requestClose()` không bị ràng buộc bởi giá trị `closedby`**. Kể cả khi `closedby="none"`, tác giả vẫn có thể chủ động gọi `requestClose()` để bắt đầu quy trình đóng có thể bị hủy.

Do đó:

- `closedby` chi phối những **kiểu yêu cầu đóng do người dùng/nền tảng** được phép đưa tới dialog.
- `requestClose()` là **cách tác giả gửi yêu cầu đóng**, có thể đi qua handler `cancel`.
- `close()` là **cách tác giả đóng trực tiếp** mà không đi qua sự kiện cancel trước.

### 10.3. Sự kiện cancel khác close

```javascript
const dialog = document.getElementById("meo-dialog");

dialog?.addEventListener("cancel", (event) => {
  console.log("Có yêu cầu đóng; ứng dụng có thể ngăn bằng preventDefault.");
});

dialog?.addEventListener("close", () => {
  console.log("Dialog đã đóng.");
});
```

| Sự kiện | Thời điểm khái quát | Có thể ngăn đóng bằng `preventDefault()`? |
| --- | --- | --- |
| `cancel` | Khi có yêu cầu đóng đi qua cơ chế close request | **Có**, khi sự kiện cho phép hủy. |
| `close` | Sau khi dialog đã đóng | **Không**; không phải bước xác nhận trước khi đóng. |

Không viết `event.preventDefault()` trong listener `close` rồi kỳ vọng dialog hiện lại. Nếu cần chặn một đường đóng, phải xử lý **trước khi đóng**, với thiết kế phù hợp cho từng đường đóng.

### 10.4. Nút form method="dialog" và cancel

Nút bên trong `<form method="dialog">` thường **đóng trực tiếp** theo cơ chế của phương thức dialog. Nó **không phải** một lệnh `requestClose()` do bạn gọi, nên **không nên coi handler cancel là lớp bảo vệ được chạy với mọi nút form method=dialog**.

Nếu ứng dụng cần kiểm tra dữ liệu chưa lưu **cho tất cả đường đóng**, phải xác định:

- Đường Esc/Back và light dismiss được xử lý qua close request.
- Nút Hủy có đi qua `requestClose()` để cùng chịu kiểm tra không, hay trực tiếp gọi `close()`?
- Nút `formmethod="dialog"` có được phép đóng ngay không?
- Nút Xác nhận đang thực hiện tác vụ gì trước khi dialog đóng?

Một thiết kế đơn giản, đúng mục đích thường tốt hơn việc cố gom mọi hành vi vào một listener mà quên các đường đóng khác.

### 10.5. returnValue giúp biết nút đóng nào được chọn

```html
<dialog id="choice-dialog"
        aria-labelledby="choice-title"
        closedby="none">
  <h2 id="choice-title">Bạn muốn làm gì?</h2>

  <form method="dialog">
    <button value="keep">Tiếp tục chỉnh sửa</button>
    <button value="discard">Bỏ thay đổi</button>
  </form>
</dialog>
```

```javascript
const choiceDialog = document.getElementById("choice-dialog");

choiceDialog?.addEventListener("close", () => {
  const selected = choiceDialog.returnValue;

  if (selected === "keep") {
    console.log("Người dùng chọn tiếp tục chỉnh sửa.");
  } else if (selected === "discard") {
    console.log("Người dùng chọn bỏ thay đổi.");
  }

  // Xóa giá trị cũ để lần mở sau không đọc nhầm.
  choiceDialog.returnValue = "";
});
```

`returnValue` phản ánh kết quả do cơ chế đóng đặt trong những trường hợp phù hợp. **Không giả định Esc hoặc light dismiss luôn xóa giá trị cũ** theo cùng cách ở mọi trình duyệt. Nếu dùng kết quả để điều khiển ứng dụng, nên đặt lại `returnValue` sau khi xử lý và thiết kế giá trị mặc định rõ ràng.

**Cảnh báo:** `returnValue` chỉ là trạng thái phía client, không phải chứng cứ xác thực cho một hành động nguy hiểm như xóa dữ liệu trên server. Tác vụ thực cần quyền và xác nhận phù hợp.

## 11. Bảo vệ dữ liệu chưa lưu: chọn close policy theo rủi ro

Một hộp thoại đang chứa tên bài học chưa lưu cần xử lý khác một hộp thoại chỉ hiển thị văn bản.

### 11.1. Chọn chính sách trước khi viết code

| Tình huống | Chính sách thường hợp lý | Vì sao |
| --- | --- | --- |
| Mẹo nhanh, không có dữ liệu nhập | `any` | Có thể light dismiss tiện lợi; vẫn giữ nút Đóng. |
| Hướng dẫn hoặc biểu mẫu có thể mất nội dung nếu nhấp nhầm nền | `closerequest` | Không light dismiss; vẫn có Esc/Back và nút Hủy/Đóng. |
| Hộp xác nhận hai lựa chọn rõ ràng | `none` **chỉ khi có điều khiển thoát rõ** | Muốn người dùng chọn một đường do ứng dụng cung cấp; không biến thành bẫy. |
| Biểu mẫu có thay đổi chưa lưu cần hỏi lại | `closerequest` và xử lý `cancel` phù hợp | Có thể chặn close request để cảnh báo; phải bao phủ cả nút đóng tự tạo. |
| Luồng bắt buộc xử lý nghiệp vụ ở server | Không dùng closedby làm cơ chế bảo mật | Server phải kiểm tra quyền và trạng thái. |

Lựa chọn này không phải luật cứng cho mọi thiết kế. Quan trọng nhất là **người dùng biết có thể làm gì**, **không vô tình mất dữ liệu**, và **không bị mắc kẹt**.

### 11.2. Ví dụ kiểm tra dirty state khi có close request

Một dialog dùng để chỉnh sửa tên có thể ghi nhận việc người dùng đã thay đổi ô nhập:

```html
<dialog id="editor-dialog"
        closedby="closerequest"
        aria-labelledby="editor-title">
  <h2 id="editor-title">Sửa tên bài học</h2>

  <label for="editor-name">Tên bài học</label>
  <input id="editor-name" value="HTML ngữ nghĩa">

  <p id="editor-status" aria-live="polite"></p>

  <button id="editor-cancel" type="button">
    Hủy chỉnh sửa
  </button>

  <button id="editor-save" type="button">
    Lưu thay đổi
  </button>
</dialog>
```

```javascript
const editor = document.getElementById("editor-dialog");
const input = document.getElementById("editor-name");
const status = document.getElementById("editor-status");
const cancelButton = document.getElementById("editor-cancel");
const saveButton = document.getElementById("editor-save");

let hasUnsavedChanges = false;

input?.addEventListener("input", () => {
  hasUnsavedChanges = true;
});

editor?.addEventListener("cancel", (event) => {
  if (hasUnsavedChanges) {
    event.preventDefault();
    if (status) {
      status.textContent =
        "Bạn có thay đổi chưa lưu. Hãy lưu hoặc xác nhận hủy.";
    }
  }
});

cancelButton?.addEventListener("click", () => {
  // Bắt đầu cùng luồng cancel khi API hỗ trợ.
  if (typeof editor?.requestClose === "function") {
    editor.requestClose("cancel");
  } else if (!hasUnsavedChanges) {
    // Fallback có chủ đích: chỉ đóng trực tiếp khi không có thay đổi.
    editor?.close("cancel");
  } else if (status) {
    status.textContent =
      "Có thay đổi chưa lưu. Hãy chọn lưu hoặc xác nhận bỏ thay đổi.";
  }
});

saveButton?.addEventListener("click", () => {
  // Trong ứng dụng thật phải lưu dữ liệu và đợi xác nhận thành công.
  if (status) {
    status.textContent =
      "Ví dụ chưa triển khai lưu lên máy chủ.";
  }
});
```

Đây là **mẫu giải thích cơ chế cancel**, chưa phải trình soạn thảo hoàn chỉnh: nó **không có** nút “Xác nhận bỏ thay đổi” hay endpoint lưu dữ liệu thực. Không đưa nguyên xi vào ứng dụng rồi để người dùng bị kẹt. Bài tập thực hành sẽ yêu cầu hoàn thiện đường xác nhận.

Những điểm kỹ thuật:

- `cancel` được dùng để chặn close request khi có thay đổi.
- Nút Hủy gọi `requestClose()` nếu API hỗ trợ để đi qua cùng sự kiện `cancel`.
- Fallback chỉ gọi `close()` khi không có thay đổi chưa lưu.
- Trong luồng thực, **phải có một nút rõ ràng để người dùng xác nhận bỏ thay đổi**, hoặc cách lưu bản nháp và rời đi.
- Một phương án bảo vệ dữ liệu hoàn chỉnh cần xem xét cả đường `form method="dialog"`, các nút tự tạo và hành động chuyển trang; `closedby` không tự giải quyết tất cả.

### 11.3. Đừng chặn Esc vô thời hạn mà không hướng dẫn

Khi người dùng nhấn Esc nhưng dialog không đóng, cần có lý do và đường giải quyết dễ hiểu. Tránh kịch bản “Esc không có tác dụng, nút Hủy cũng không có tác dụng, nhưng UI không giải thích vì sao”.

Một xác nhận hủy tốt cần nêu **hậu quả của việc bỏ thay đổi**, có lựa chọn “Tiếp tục chỉnh sửa” và “Bỏ thay đổi”, và đặt focus vào lựa chọn an toàn khi phù hợp.

## 12. Tương tác khai báo mở và đóng bằng command/commandfor

Ngoài cách dùng JavaScript với `showModal()`, các trình duyệt hỗ trợ cơ chế **invoker commands** có thể dùng thuộc tính `commandfor` và `command` trên nút để điều khiển dialog.

Ví dụ:

```html
<button type="button"
        commandfor="declarative-dialog"
        command="show-modal">
  Mở hướng dẫn
</button>

<dialog id="declarative-dialog"
        closedby="any"
        aria-labelledby="declarative-title">
  <h2 id="declarative-title">Hướng dẫn nhanh</h2>
  <p>Dùng h1 cho tiêu đề chính của trang.</p>

  <form method="dialog">
    <button type="submit" value="close">
      Đóng hướng dẫn
    </button>
  </form>
</dialog>
```

Trong trình duyệt hỗ trợ `command="show-modal"`, nút có thể mở dialog **theo cách khai báo**, không cần viết listener click. Nút đóng bằng `<form method="dialog">` vẫn là đường đóng đơn giản.

Một số cơ chế khai báo còn cung cấp lệnh như `close` hoặc `request-close` để điều khiển dialog. Nhưng **khả năng hỗ trợ của các lệnh này có thể khác theo trình duyệt/phiên bản**. Với một bài học thiết kế bền vững, cần kiểm tra hỗ trợ thực tế và bảo đảm không để nút mở/đóng quan trọng trở thành điều khiển không hoạt động.

### 12.1. command không thay closedby

Hai nhóm thuộc tính có nhiệm vụ khác nhau:

- `commandfor`/`command` mô tả **một hành động mà nút yêu cầu thực hiện**, ví dụ mở modal.
- `closedby` trên dialog mô tả **những kiểu hành động đóng người dùng được phép áp dụng**.
- `<form method="dialog">` tạo **đường đóng qua form dialog** ngay trong nội dung.

Không viết `closedby="show-modal"` hoặc `command="any"` vì hai hệ thống giá trị không giống nhau.

### 12.2. Progressive enhancement cho lệnh mới

Nếu sản phẩm cần chạy trên nhiều trình duyệt, có hai lựa chọn:

1. Dùng nút mở có handler `showModal()` được kích hoạt sau khi kiểm tra API, như trang hoàn chỉnh ở mục 9.
2. Dùng `command`/`commandfor` khi phạm vi thiết bị đã kiểm chứng hỗ trợ; ngoài ra cung cấp **liên kết hoặc nội dung HTML thay thế** nếu không thể mở dialog.

**Không viết một nút chỉ có command mới rồi coi mọi trình duyệt đều sử dụng được.** Một tính năng giao diện có thể hỗ trợ tốt ở trình duyệt của tác giả nhưng chưa có trên thiết bị của người học.

## 13. Khả năng tiếp cận: tên, focus, bàn phím, đường thoát

Một modal có thể đúng cú pháp nhưng vẫn khó dùng nếu người dùng không biết mục đích hoặc không thể tìm thấy cách đóng.

### 13.1. Dialog cần tên dễ hiểu

```html
<dialog id="accessible-dialog"
        closedby="closerequest"
        aria-labelledby="accessible-title"
        aria-describedby="accessible-help">
  <h2 id="accessible-title">Xác nhận gửi bài</h2>
  <p id="accessible-help">
    Bạn sắp nộp bản chính thức. Hãy kiểm tra nội dung.
  </p>

  <form method="dialog">
    <button type="submit" value="cancel">Quay lại chỉnh sửa</button>
  </form>
</dialog>
```

`aria-labelledby` chỉ tới heading nhìn thấy; `aria-describedby` có thể bổ sung mô tả ngắn. Tránh tên chung chung như “Dialog 1” hoặc “Cửa sổ” vì người dùng công nghệ hỗ trợ khó hiểu bối cảnh.

Không cần thêm `role="dialog"` một cách máy móc vào phần tử `<dialog>` native. Khi dùng modal bằng `showModal()`, trình duyệt cung cấp nhiều hành vi modal sẵn có; không cần tự gán `aria-modal="true"` cho mọi dialog, đặc biệt **không gắn modal semantics cho dialog mở bằng `show()` rồi vẫn cho phép tương tác nền**.

### 13.2. Nút đóng phải có nhãn rõ

So sánh:

```html
<!-- Không tốt nếu ký hiệu là tên duy nhất. -->
<button type="button">×</button>

<!-- Rõ ràng hơn. -->
<button type="button">Đóng hộp thoại</button>
```

Nếu thiết kế dùng icon thay chữ, nút vẫn cần tên có thể tiếp cận, ví dụ `aria-label="Đóng hướng dẫn"`. Không chỉ dùng màu sắc hoặc hình ảnh để truyền đạt chức năng.

### 13.3. Quản lý focus không được gây kẹt

Khi modal mở, trình duyệt thường quản lý focus và hạn chế tương tác ngoài hộp. Nhưng vẫn cần thử:

- Focus ban đầu có ở vị trí hợp lý không?
- Người dùng có thể Tab qua các điều khiển trong modal không?
- Sau khi nhấn nút Đóng, focus có trở lại vị trí hợp lý, thường là nút đã mở dialog, không?
- Dialog có tên rõ, và nội dung quan trọng có thể được đọc bằng công nghệ hỗ trợ không?
- Với hộp xác nhận nguy hiểm, focus ban đầu có ưu tiên hành động **an toàn** thay vì nút xóa không?

Không tự viết hệ thống giữ focus phức tạp nếu cơ chế modal native đã đáp ứng. Khi dùng non-modal, đừng áp hành vi khóa focus của modal một cách sai mục đích.

**Không đặt `tabindex` trên phần tử `<dialog>`**; cấu trúc và hành vi focus của dialog có quy tắc riêng. Nếu cần đặt focus cụ thể, cân nhắc `autofocus` trên một điều khiển phù hợp bên trong và kiểm thử.

### 13.4. Giữ nút Đóng dù có Esc hoặc bấm ngoài

Nút đóng là một cơ chế giao diện **không phụ thuộc vào người dùng biết thủ thuật**. Cần giữ nút này khi:

- Dialog dùng `closedby="any"` và light dismiss hoạt động.
- Dialog dùng `closedby="closerequest"` và Esc hoạt động.
- Dialog dùng `closedby="none"`.
- Trình duyệt bỏ qua thuộc tính `closedby`.
- Thiết bị dùng thao tác chạm hoặc công nghệ hỗ trợ thay vì bàn phím vật lý.

Không dùng `closedby="none"` để tạo hộp thoại không thể thoát chỉ vì ứng dụng muốn “buộc người dùng phải xem”. Một dialog không có đường thoát phù hợp làm suy giảm khả năng tiếp cận và có thể khiến người dùng phải tải lại trang, mất dữ liệu.

## 14. Khi trình duyệt, JavaScript hoặc tài nguyên không hỗ trợ

`closedby` là tính năng mới hơn phần tử `<dialog>` cơ bản. Mức hỗ trợ có thể **khác nhau giữa trình duyệt và phiên bản**; vì thế phải thiết kế theo hướng **graceful degradation**.

### 14.1. Ma trận tính năng và đường dự phòng

| Tình huống | Điều có thể xảy ra | Đường dự phòng nên có |
| --- | --- | --- |
| Browser hỗ trợ `closedby="any"` | Có thể light dismiss, Esc/Back và bấm nút. | Giữ nút Đóng để dễ khám phá. |
| Browser hiểu `<dialog>` nhưng chưa hỗ trợ `closedby` | Bỏ qua thuộc tính; modal có thể chỉ đóng bằng Esc/Back và nút. | `<form method="dialog">` hoặc nút đóng có API phù hợp. |
| `closedby="none"` trên browser chưa hỗ trợ | Esc/Back có thể vẫn đóng modal theo mặc định. | Không dựa vào none để bảo vệ dữ liệu; xử lý an toàn ở hệ thống. |
| JavaScript dùng để mở không chạy | Nút mở JS có thể không hoạt động nếu không được xử lý. | Nút mở chỉ hiện khi nâng cấp thành công; có nội dung/link độc lập. |
| CSS lỗi | Dialog native có thể vẫn dùng nhưng bố cục đơn giản hơn. | Giữ tiêu đề, nhãn và nút native bằng HTML. |
| Trang tài liệu bên ngoài tải chậm | Liên kết có thể không mở thành công. | Để tóm tắt quan trọng ngay trong HTML chính. |
| Người dùng thao tác không có Esc | Không thể dựa vào shortcut. | Nút Đóng/Hủy rõ ràng, focus được. |
| Script xử lý đóng lỗi | Light dismiss/Esc có thể còn tùy chính sách. | Nút `<form method="dialog">` cho dialog đơn giản; không bắt buộc JS để đóng. |
| Bị nhúng trong iframe hoặc ứng dụng webview | Hành vi Back, focus và top layer có thể khác bối cảnh thông thường. | Kiểm tra trên môi trường triển khai thực tế. |

### 14.2. Có thể kiểm tra hỗ trợ closedBy qua JavaScript

Ở những trình duyệt triển khai API, thuộc tính DOM `closedBy` phản ánh giá trị `closedby`:

```javascript
const dialog = document.querySelector("dialog");

if (dialog) {
  console.log("Giá trị khai báo:", dialog.getAttribute("closedby"));

  if ("closedBy" in dialog) {
    console.log("Giá trị qua API:", dialog.closedBy);
  } else {
    console.log("Trình duyệt chưa cung cấp thuộc tính closedBy.");
  }
}
```

Việc có property cho biết một phần khả năng triển khai API; **không thay thế thử hành vi thực** như nhấp ngoài, Esc và nút Đóng. Đặc biệt, đừng giả định chỉ cần `getAttribute("closedby")==="any"` là trình duyệt đã thực thi light dismiss; `getAttribute` chỉ đọc văn bản HTML.

### 14.3. Dùng thử với JavaScript tắt

Trong trang mẫu ở mục 9, khi JavaScript tắt:

- Nút “Xem mẹo bổ sung trong hộp thoại” có thuộc tính `hidden` nên không xuất hiện như điều khiển chết.
- Nội dung tóm tắt có sẵn trong `<section>`, người dùng vẫn đọc được.
- Liên kết tới tài liệu đầy đủ vẫn hiện diện.
- Dialog không được mở bằng API, nên không cần cách đóng cho trạng thái không mở.

Đây là **phương án dự phòng khi chức năng mở không hoạt động**. Nó khác với **nút đóng dự phòng bên trong một dialog đã mở**, và một thiết kế tốt cần xem xét cả hai.

## 15. Kiểm tra với DevTools và bàn phím

### 15.1. Kiểm tra từng giá trị closedby

Tạo ba dialog với nội dung tương tự, khác giá trị `closedby`, sau đó mở chúng riêng từng cái bằng `showModal()`. Thử theo ma trận:

| Ca thử | `closedby="any"` | `closedby="closerequest"` | `closedby="none"` |
| --- | --- | --- | --- |
| Nhấp vùng ngoài modal | Mong đợi đóng trên browser hỗ trợ | Mong đợi không đóng | Mong đợi không đóng |
| Nhấn Esc | Mong đợi đóng | Mong đợi đóng | Mong đợi không đóng |
| Dùng hành động Back/dismiss nền tảng | Có thể đóng nếu là close request hỗ trợ | Có thể đóng nếu là close request hỗ trợ | Không nên đóng theo cơ chế này |
| Bấm nút `<form method="dialog">` | Đóng | Đóng | Đóng |
| Dùng bàn phím tới nút Đóng | Có thể | Có thể | Có thể |
| Trình duyệt chưa hiểu closedby | Có thể không light dismiss | Hành vi modal mặc định có thể tương tự | Có thể Esc vẫn đóng |

Kết quả phải được kiểm chứng trên thiết bị/trình duyệt đang dùng; đây là **kỳ vọng theo đặc tả đối với phần hỗ trợ tương ứng**, không phải cam kết tất cả môi trường có hành vi giống nhau.

### 15.2. Các bước thử chi tiết

1. Mở trang qua trình duyệt mục tiêu và quan sát HTML trong Elements. Xác nhận `closedby` có giá trị đúng và dialog có `aria-labelledby`.
2. Mở modal bằng nút, xem nó có hiển thị trên nền `::backdrop` và phần nền trang có bị hạn chế tương tác như modal không.
3. Thử nhấp vào **nội dung dialog**, sau đó nhấp **ngoài dialog**, phân biệt hai vùng.
4. Thử Esc và, nếu thiết bị hỗ trợ, hành động Back/dismiss. So sánh với chính sách `any`, `closerequest`, `none`.
5. Thử nút Đóng bằng chuột, chạm, Tab và Enter/Space; đừng chỉ kiểm tra một cách nhấn.
6. Quan sát sự kiện `cancel` và `close` bằng listener chẩn đoán, không ghi dữ liệu nhạy cảm.
7. Thử dialog chứa dữ liệu chưa lưu: đảm bảo người dùng được cảnh báo và có nút **Tiếp tục** hoặc **Bỏ thay đổi** rõ ràng.
8. Tắt JavaScript; nội dung chính và liên kết dự phòng phải vẫn có ích.
9. Tắt CSS hoặc chặn stylesheet bên ngoài; xác nhận nút Đóng và nội dung native không phụ thuộc chỉ vào hình ảnh/icon.
10. Kiểm tra màn hình hẹp: dialog không tràn và che mất nút đóng; nếu nội dung dài, vẫn cuộn/điều hướng tới nút.
11. Kiểm tra trình đọc màn hình khi có: tên dialog được công bố, focus khởi đầu hợp lý và quay lại vị trí phù hợp khi đóng.
12. Kiểm tra một trình duyệt không hỗ trợ `closedby` hoặc một phiên bản cũ trong phạm vi sản phẩm: nút Đóng vẫn hoạt động ngay cả khi không light dismiss.

### 15.3. Quan sát sự kiện không phải kiểm thử hoàn chỉnh

```javascript
const dialog = document.getElementById("meo-dialog");

dialog?.addEventListener("cancel", () => {
  console.log("cancel: nhận yêu cầu đóng.");
});

dialog?.addEventListener("close", () => {
  console.log("close: đã đóng.");
});
```

Đoạn này chỉ giúp hiểu **thứ tự sự kiện**. Không suy ra tất cả đường đóng đều đi qua `cancel`, và không suy ra modal đã dễ tiếp cận chỉ vì các sự kiện xuất hiện. Cần đánh giá focus, tên dialog, đường thoát và trải nghiệm thật.

## 16. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây vấn đề | Cách sửa |
| --- | --- | --- |
| Chỉ ghi `closedby="any"` rồi không có nút Đóng | Người dùng có thể không biết hoặc không dùng được light dismiss. | Giữ nút Đóng có tên rõ bên trong dialog. |
| Nghĩ mọi trình duyệt đều hiểu `closedby` | Tính năng có thể chưa được hỗ trợ ở một số phiên bản. | Kiểm tra tương thích; form method=dialog hoặc nút API làm fallback. |
| Viết `closedby="auto"` như giá trị chính thức | Auto là trạng thái khi thiếu/không hợp lệ. | Dùng any, closerequest, none hoặc bỏ thuộc tính. |
| Dùng `closedby="false"` | Thuộc tính không phải Boolean. | Chọn đúng một giá trị từ ba giá trị hợp lệ. |
| Cho rằng `none` ngăn cả `dialog.close()` | none chỉ giới hạn kiểu đóng người dùng/nền tảng được phép. | Phân biệt close request với cơ chế tác giả; kiểm tra logic ứng dụng. |
| Dùng `closedby="none"` và bỏ nút Hủy | Dễ khóa người dùng trong hộp thoại. | Luôn có đường thoát/hành động an toàn. |
| Nghĩ `closerequest` cho phép nhấp nền ngoài để đóng | Chính sách này không bật light dismiss. | Dùng any nếu muốn nhấp ngoài và phù hợp với rủi ro. |
| Gọi `close()` rồi kỳ vọng handler `cancel` chặn | close() không tạo cancel trước. | Dùng requestClose() và xử lý cancel khi cần, kèm fallback rõ. |
| Dùng `form method="dialog"` rồi nghĩ dữ liệu đã được lưu | Phương thức dialog đóng hộp, không gửi POST. | Lưu qua hành động riêng và chờ xác nhận. |
| Gắn form method=dialog lồng trong form nhập liệu | HTML form không được lồng trực tiếp. | Dùng formmethod="dialog" hoặc tách form hợp lý. |
| Tự xóa thuộc tính `open` để đóng modal | Có thể bỏ qua cleanup/sự kiện/khóa trang đúng. | Dùng close()/requestClose() hoặc nút native. |
| Chỉ dùng icon × mà không có tên truy cập | Người dùng công nghệ hỗ trợ khó hiểu chức năng. | Dùng nhãn “Đóng…” hoặc aria-label phù hợp. |
| Thêm `tabindex` trực tiếp lên `<dialog>` | Không phù hợp quy tắc của phần tử dialog. | Đặt focus qua điều khiển con/autofocus nếu phù hợp. |
| Bật `any` cho form chưa lưu mà không cảnh báo | Người dùng có thể mất thay đổi vì chạm nền. | Dùng closerequest hoặc thiết kế xác nhận dữ liệu chưa lưu. |
| Chặn Esc nhưng nút Hủy cũng không hoạt động | Dialog trở thành bẫy tương tác. | Có nút thoát, giải thích lỗi và luồng xác nhận rõ ràng. |
| Chỉ mở bằng JavaScript nhưng không có nội dung ngoài dialog | Script lỗi khiến người dùng mất thông tin. | Giữ nội dung cốt lõi và liên kết dự phòng trong trang chính. |
| Báo lưu thành công ngay khi dialog đóng | Đóng giao diện không chứng minh đã lưu dữ liệu. | Chỉ báo thành công sau phản hồi thực từ server. |

## 17. Bài thực hành: ba chính sách đóng và nút dự phòng

**Bối cảnh:** Website học HTML muốn tạo ba hộp thoại:

1. **Mẹo HTML:** chỉ hiển thị giải thích, không có dữ liệu cần lưu. Người học có thể bấm ngoài, nhấn Esc hoặc nút Đóng.
2. **Hướng dẫn nộp bài:** hiển thị thông tin quan trọng. Người học được đóng bằng Esc hoặc nút Đóng, nhưng bấm nền ngoài không được đóng.
3. **Xác nhận bỏ bản nháp:** có hai lựa chọn “Tiếp tục chỉnh sửa” và “Bỏ thay đổi”. Không muốn người học đóng tình cờ bằng Esc hoặc chạm nền, nhưng vẫn phải có **đường thoát rõ ràng bằng nút**.

### Phần A — Viết cấu trúc HTML

1. Tạo trang có `<!doctype html>`, `<html lang="vi">`, `<title>`, `<main>` và `<h1>`.
2. Tạo ba nút mở, mỗi nút có tên rõ ràng và mỗi dialog có `id` khác nhau.
3. Dùng `closedby="any"` cho dialog **Mẹo HTML**.
4. Dùng `closedby="closerequest"` cho dialog **Hướng dẫn nộp bài**.
5. Dùng `closedby="none"` cho dialog **Xác nhận bỏ bản nháp**.
6. Mỗi dialog có heading `<h2>` và `aria-labelledby` trỏ đúng heading.
7. Dialog Mẹo và Hướng dẫn phải có `<form method="dialog">` cùng nút **Đóng** rõ ràng.
8. Dialog xác nhận có hai nút `<form method="dialog">` với `value="keep"` và `value="discard"`; ưu tiên focus ở lựa chọn an toàn.
9. Thêm trong trang chính đoạn văn giải thích ngắn hoặc liên kết đến hướng dẫn độc lập để người tắt JavaScript vẫn nhận được nội dung thiết yếu.

### Phần B — Mở dialog

Chọn **một** cơ chế theo môi trường:

- Với JavaScript phổ biến, gắn `click` để gọi `showModal()` sau khi kiểm tra API.
- Với trình duyệt đã kiểm chứng hỗ trợ, thử dùng `command="show-modal"` và `commandfor` trên nút.

Nếu dựa vào JavaScript mở, nên **ẩn nút mở ban đầu** và chỉ hiện khi script đã gắn xử lý; liên kết đến nội dung bên ngoài dialog phải vẫn có trong HTML.

### Phần C — Kiểm thử chính sách

1. Mở dialog Mẹo: thử click nền, Esc và nút Đóng.
2. Mở dialog Hướng dẫn: thử click nền (không đóng), Esc (đóng), nút Đóng (đóng).
3. Mở dialog Xác nhận: thử click nền và Esc trong môi trường hỗ trợ `none` (không đóng); hai nút lựa chọn phải vẫn kích hoạt được.
4. Thử bằng Tab/Shift+Tab và Enter/Space để kiểm tra tương tác bàn phím.
5. Thử một browser chưa hỗ trợ `closedby`: ghi lại khác biệt và xác nhận **nút Đóng vẫn dùng được**.
6. Thử tắt JavaScript và CSS: nội dung trang chính không biến mất; nếu nút mở phụ thuộc script, nó không được để lộ như nút vô dụng.
7. Kiểm tra focus sau khi đóng, tên dialog trên công nghệ hỗ trợ nếu có và hiển thị ở viewport hẹp.
8. Gắn listener `cancel` và `close` để quan sát nhưng không coi việc có sự kiện là xác nhận đã lưu bất kỳ dữ liệu nào.

### Phần D — Tình huống dữ liệu chưa lưu

Giả định hộp thoại thứ ba liên quan tới một bản nháp người dùng đang sửa:

- Chỉ cho phép bỏ bản nháp khi người dùng **chủ động nhấn “Bỏ thay đổi”**, không tự bỏ vì bấm nền.
- Nếu trình duyệt chưa hỗ trợ `closedby="none"`, đừng dựa vào attribute này để bảo đảm hành vi. Cần kiểm soát logic dữ liệu và có cơ chế khôi phục bản nháp phù hợp.
- Nếu ứng dụng muốn Esc mở một bước xác nhận khác, cân nhắc `cancel` và `requestClose()` cùng đường hủy rõ; không tạo bẫy focus.
- Không xóa bản nháp trên server chỉ vì dialog đóng. Cần một hành động được kiểm tra quyền và được server xác nhận.

### Gợi ý tự đối chiếu mã

Mẫu dialog có light dismiss và nút đóng dự phòng:

```html
<dialog id="meo"
        closedby="any"
        aria-labelledby="meo-tieu-de">
  <h2 id="meo-tieu-de">Mẹo học HTML</h2>
  <p>Dùng các phần tử ngữ nghĩa khi có thể.</p>

  <form method="dialog">
    <button type="submit">Đóng mẹo</button>
  </form>
</dialog>
```

Mẫu dialog đóng qua lựa chọn rõ:

```html
<dialog id="xac-nhan"
        closedby="none"
        aria-labelledby="xac-nhan-tieu-de">
  <h2 id="xac-nhan-tieu-de">Bỏ bản nháp?</h2>
  <p>Thay đổi chưa lưu có thể bị mất.</p>

  <form method="dialog">
    <button value="keep" autofocus>Tiếp tục chỉnh sửa</button>
    <button value="discard">Bỏ thay đổi</button>
  </form>
</dialog>
```

Cả hai ví dụ **chưa chứa nút mở**; muốn chạy, phải thêm nút mở tương ứng và một cơ chế như `showModal()` hoặc lệnh khai báo được trình duyệt hỗ trợ. Hai nút `keep`/`discard` chỉ đóng dialog và đặt kết quả; **không tự xóa dữ liệu trong ứng dụng hoặc server**.

### Câu hỏi tự kiểm tra

1. Ba giá trị hợp lệ của `closedby` là gì?
2. `closedby="any"` cho phép những đường đóng nào?
3. `closedby="closerequest"` có bật bấm ngoài để đóng không?
4. `closedby="none"` có làm nút `<form method="dialog">` mất tác dụng không?
5. Nếu bỏ `closedby`, `showModal()` và `show()` có cùng chính sách đóng mặc định không?
6. Vì sao một dialog đã có light dismiss vẫn nên có nút Đóng?
7. `showModal()` khác việc gắn `open` thủ công ở đâu?
8. `requestClose()` khác `close()` về sự kiện `cancel` như thế nào?
9. `closedby="none"` có ngăn tác giả gọi `requestClose()` không?
10. Vì sao `<form method="dialog">` không được xem là cơ chế lưu dữ liệu?
11. Cần làm gì nếu người dùng nhấn Esc khi có thay đổi chưa lưu?
12. Nếu nút mở bằng JavaScript không chạy, làm sao để người dùng vẫn xem được nội dung quan trọng?

**Đối chiếu nhanh:** (1) `any`, `closerequest`, `none`. (2) Light dismiss, close request nền tảng và cơ chế do tác giả cung cấp. (3) Không. (4) Không, nút vẫn là cơ chế đóng do tác giả chỉ định. (5) Không; modal mặc định như closerequest, non-modal như none. (6) Dễ khám phá, hỗ trợ người không dùng được Esc/chạm và khi closedby chưa được hỗ trợ. (7) showModal tạo modal đúng nghĩa, còn open trực tiếp không làm nền inert và không thay thế API modal. (8) requestClose tạo cancel trước; close đóng trực tiếp. (9) Không. (10) Nó đóng dialog, không POST lên server. (11) Dùng cancel/luồng xác nhận và cho người dùng lựa chọn rõ. (12) Để thông tin cơ bản và liên kết thay thế trong HTML chính.

## 18. Ghi nhớ

- `<dialog>` là phần tử tương tác có ngữ nghĩa; `showModal()` mở modal, `show()` mở non-modal. Chỉ thêm `open` không tạo modal đúng nghĩa.
- `closedby="any"` cho phép light dismiss, close request và cơ chế đóng do tác giả cung cấp; `closedby="closerequest"` cho phép close request nhưng không light dismiss; `closedby="none"` chỉ cho phép đường đóng do tác giả chỉ định trong trình duyệt hỗ trợ.
- Nếu thiếu/không hợp lệ, `closedby` rơi về Auto: modal mở bằng `showModal()` mặc định như closerequest; cách mở không modal mặc định như none.
- **Luôn giữ nút Đóng/Hủy rõ ràng bên trong dialog.** `<form method="dialog">` là đường đóng đơn giản, hữu ích khi browser chưa hỗ trợ `closedby`. Với dialog có form nhập liệu, tránh lồng form và thiết kế hành động hủy riêng.
- `requestClose()` đi qua sự kiện `cancel` có thể bị chặn và **không bị giá trị closedby giới hạn**; `close()` đóng trực tiếp. Chọn API theo rủi ro mất dữ liệu, không giả định mọi đường đóng đều phát cancel.
- Tên dialog, focus, nút đóng, bàn phím, đường đọc nội dung ngoài dialog và khả năng hoạt động khi JavaScript/CSS lỗi là **một phần của thiết kế tương tác đúng ngữ nghĩa, dễ tiếp cận**.
- `closedby` là **chính sách giao diện**, không phải bảo vệ dữ liệu hoặc xác thực quyền. Việc lưu, xóa và thay đổi trạng thái thật phải được hệ thống xử lý và xác nhận riêng.

### Tài liệu tham khảo kỹ thuật

- [HTML Standard — Dialog và các cơ chế đóng](https://html.spec.whatwg.org/multipage/interactive-elements.html).
- [MDN — Phần tử dialog](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog).
- [MDN — Thuộc tính API closedBy](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/closedBy).
- [MDN — Phương thức requestClose()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/requestClose).

Khi áp dụng vào sản phẩm thực tế, hãy kiểm tra khả năng hỗ trợ của **trình duyệt, hệ điều hành và công nghệ hỗ trợ mà người học sử dụng**, đặc biệt với các tính năng khai báo mới. Tính năng bấm ngoài hoặc phím tắt chỉ là **đường đóng bổ sung**; nút Đóng có thể nhìn thấy và nội dung dự phòng đáng tin cậy vẫn cần được duy trì.

