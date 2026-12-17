# `<dialog>`, trạng thái mở và các kiểu hiển thị hộp thoại

Một trang hướng dẫn HTML có nút “Xem chi tiết” và thao tác “Xác nhận xóa ghi chú”. Hai tương tác cùng có thể hiển thị nội dung trong một khung nổi, nhưng nhu cầu của chúng khác nhau: khung chi tiết có thể cho phép tiếp tục thao tác với trang, còn xác nhận xóa thường cần người dùng đưa ra quyết định trước khi quay lại nội dung chính.

HTML cung cấp phần tử **`<dialog>`** để biểu diễn hộp thoại hoặc cửa sổ tương tác. Trình duyệt có thể quản lý trạng thái mở/đóng, focus, phím Escape và vùng hiển thị modal thông qua các API chuẩn. Nếu xây dựng đúng ngữ nghĩa, người dùng bàn phím và công nghệ hỗ trợ có thêm thông tin về ngữ cảnh đang mở. Đồng thời, trang phải có phương án phù hợp nếu JavaScript tải chậm hoặc bị lỗi.

Trong chương **Tương tác khai báo** của module **WEB_HTML**, bài này giải thích `<dialog>`, thuộc tính `open`, các phương thức `show()`, `showModal()` và `close()`, cùng những kiểu trình bày **modal** và **không modal**. Ta cũng sẽ phân biệt cách khai báo bằng HTML với mã JavaScript bổ sung, không nhầm việc “nhìn như hộp thoại” với hành vi tương tác thực sự.

Sau bài học, bạn có thể:

- Xác định khi nào nên dùng `<dialog>` và khi nào một phần nội dung thông thường phù hợp hơn.
- Phân biệt trạng thái đóng, mở không modal và mở modal.
- Dùng `open`, `show()`, `showModal()`, `close()` và `returnValue` đúng ngữ cảnh.
- Hiểu `<form method="dialog">`, các sự kiện `cancel` và `close`.
- Giữ focus, khả năng dùng bàn phím, tên truy cập và nội dung có thể đọc được.
- Tạo hộp thoại thích ứng màn hình nhỏ, không phá cơ chế đóng/mở chuẩn.
- Áp dụng progressive enhancement để người dùng vẫn có đường xử lý khi JavaScript không chạy.

## 1. Hộp thoại trong HTML là gì?

**Hộp thoại** (*dialog*) là một vùng giao diện dùng để hiển thị một nhiệm vụ hoặc thông tin có ngữ cảnh riêng, chẳng hạn:

- Hỏi người dùng xác nhận trước khi thực hiện một thao tác khó hoàn tác.
- Hiển thị bộ lựa chọn ngắn, ví dụ lọc dữ liệu theo một số điều kiện.
- Cho phép nhập hoặc sửa một phần thông tin mà không điều hướng tới trang khác.
- Hiển thị thông tin trợ giúp ngắn gắn với một thao tác hiện tại.

`<dialog>` là phần tử HTML có ý nghĩa hộp thoại. Khi **đóng**, nó không hiển thị theo cơ chế thông thường. Khi **mở**, nội dung của nó có thể được tương tác tùy theo cách mở.

Ví dụ cấu trúc:

```html
<dialog id="tro-giup">
  <h2>Trợ giúp nhập biểu mẫu</h2>
  <p>Mỗi trường bắt buộc được đánh dấu bằng chữ “bắt buộc”.</p>
  <button type="button">Đóng</button>
</dialog>
```

Đoạn trên khai báo một dialog **đang đóng**, nhưng nút “Đóng” chưa có hành vi vì chưa được liên kết với chức năng đóng. HTML có thể được dùng cùng API hoặc lệnh khai báo ở trình duyệt hỗ trợ để tạo tương tác hoàn chỉnh.

`<dialog>` không phải tên khác của `<div>`. Nó có hành vi và vai trò ngữ nghĩa dành riêng cho hộp thoại, nhất là khi mở bằng `showModal()`.

## 2. Ba trạng thái cần phân biệt

Cùng một `<dialog>` có thể tồn tại ở các tình trạng khác nhau:

| Trạng thái | Cách đạt tới | Có hiển thị? | Trang bên ngoài có thể tương tác? |
| --- | --- | --- | --- |
| **Đóng** | Không có `open`; chưa gọi API mở hoặc đã đóng. | Không hiển thị theo cơ chế mặc định. | Có. |
| **Mở không modal** | Có `open` trong HTML hoặc gọi `show()`. | Có. | Thông thường có. |
| **Mở modal** | Gọi `showModal()` hoặc một lệnh khai báo tương đương được hỗ trợ. | Có, trong *top layer*. | Nội dung còn lại của cùng tài liệu bị làm **inert** theo cơ chế modal. |

**Modal** nghĩa là người dùng được đưa vào một ngữ cảnh đòi hoàn thành hoặc đóng hộp thoại trước khi tiếp tục tương tác với phần còn lại của trang. **Không modal** cho phép người dùng chuyển qua lại với nội dung khác.

Hai hộp thoại có thể trông giống nhau về CSS nhưng khác nhau hoàn toàn về **focus, bàn phím, nền và khả năng tương tác**. Không được chỉ nhìn màu nền hoặc đường viền để kết luận một hộp thoại là modal.

Hình dung:

```text
Không modal:
  [Trang chính] <---- có thể tiếp tục tương tác ----> [Dialog]

Modal:
  [Trang chính bị inert]          [Dialog đang hoạt động]
          |                                 |
          +------ cần đóng dialog ----------+
                trước khi tương tác nền
```

Khi modal, “inert” không chỉ có nghĩa giảm độ sáng. Trình duyệt có cơ chế ngăn tương tác với vùng nằm ngoài dialog; đó là một phần hành vi ngữ nghĩa, không phải chỉ là lớp màu phủ bằng CSS.

## 3. `open`: thuộc tính Boolean biểu diễn trạng thái đang mở

Có thể khai báo dialog mở ngay trong HTML:

```html
<dialog open>
  <h2>Thông tin bổ sung</h2>
  <p>Đây là một hộp thoại đang mở ở chế độ không modal.</p>
</dialog>
```

Một số điểm quan trọng:

1. `open` là thuộc tính **Boolean**. Có mặt nghĩa là bật trạng thái mở; `open="false"` vẫn được tính là có mặt.
2. `<dialog open>` làm phần tử hiện ra ở chế độ **không modal**, không tự động chặn tương tác nền.
3. Thuộc tính `open` **không mô tả được đầy đủ kiểu mở**. Một dialog modal cũng có thể có trạng thái `open` là true sau khi mở bằng API.
4. Không tự suy ra dialog đang modal chỉ từ `dialog.open === true`.

Ví dụ sai kỳ vọng:

```html
<!-- Vẫn được coi là có thuộc tính open -->
<dialog open="false">
  <p>Đoạn này không có nghĩa là đang đóng.</p>
</dialog>
```

Muốn dialog đóng lúc tải trang, **bỏ thuộc tính `open`**. Đối với hộp thoại cần quản lý bằng sự kiện người dùng, thường để dialog đóng trong HTML rồi dùng API mở/đóng thay vì thường xuyên thêm/xóa `open` thủ công.

### Vì sao không nên chỉ đổi `open` bằng JavaScript?

Đoạn:

```javascript
dialog.setAttribute("open", "");
// hoặc:
dialog.open = true;
```

chỉ thao tác trạng thái thuộc tính, **không tương đương** với việc gọi `showModal()`. Nó không thực hiện quy trình modal như đưa hộp thoại vào top layer, thiết lập inert và quản lý focus theo hành vi modal chuẩn.

Khi cần mở hộp thoại, nên ưu tiên **`show()` hoặc `showModal()`** tùy mục đích. Khi cần đóng hộp thoại đã mở, ưu tiên `close()` hoặc cơ chế đóng chuẩn phù hợp.

## 4. `show()`: mở hộp thoại không modal

`show()` mở `<dialog>` theo kiểu **không modal**.

Ví dụ:

```html
<button type="button" id="mo-ghi-chu">
  Xem ghi chú
</button>

<dialog id="ghi-chu">
  <h2 id="tieu-de-ghi-chu">Ghi chú về HTML</h2>
  <p>Phần tử dialog biểu diễn một hộp thoại có ngữ nghĩa.</p>
  <button type="button" id="dong-ghi-chu">Đóng</button>
</dialog>

<script>
  const noteDialog = document.querySelector("#ghi-chu");

  document.querySelector("#mo-ghi-chu")
    .addEventListener("click", () => {
      if (!noteDialog.open) noteDialog.show();
    });

  document.querySelector("#dong-ghi-chu")
    .addEventListener("click", () => {
      noteDialog.close();
    });
</script>
```

Điều bạn cần quan sát:

- Người dùng nhấn nút để mở dialog.
- Dialog trở thành phần nội dung đang hiển thị.
- Nội dung bên ngoài **không bị làm inert** chỉ vì gọi `show()`.
- Nút “Đóng” gọi `close()`, đưa dialog về trạng thái đóng.
- `show()` không làm hộp thoại trở thành modal.

Nếu chỉ cần một phần giải thích ngắn có thể mở/đóng ngay trong dòng nội dung, hãy cân nhắc `<details>` với `<summary>` thay vì luôn tạo dialog. `<dialog>` hợp lý hơn khi nội dung có ngữ cảnh tương tác như một cửa sổ riêng.

## 5. `showModal()`: mở hộp thoại modal

`showModal()` mở dialog ở chế độ **modal**. Trình duyệt đặt dialog vào **top layer**, có thể vẽ `::backdrop` phía sau và quản lý tương tác bên ngoài dialog.

Ví dụ:

```html
<button type="button" id="mo-xac-nhan">
  Xem xác nhận
</button>

<dialog id="xac-nhan" aria-labelledby="tieu-de-xac-nhan">
  <h2 id="tieu-de-xac-nhan">Xác nhận thao tác</h2>
  <p>Bạn có muốn tiếp tục với lựa chọn này không?</p>
  <button type="button" id="dong-xac-nhan">Quay lại</button>
</dialog>

<script>
  const confirmDialog = document.querySelector("#xac-nhan");
  const openButton = document.querySelector("#mo-xac-nhan");
  const closeButton = document.querySelector("#dong-xac-nhan");

  openButton.addEventListener("click", () => {
    confirmDialog.showModal();
  });

  closeButton.addEventListener("click", () => {
    confirmDialog.close();
  });
</script>
```

Khi mở modal:

- Trang bên ngoài dialog được coi là **inert** đối với các tương tác thích hợp.
- Trình duyệt điều chỉnh focus vào ngữ cảnh dialog theo cơ chế modal.
- Trong trường hợp thông thường, phím **Escape** có thể gửi yêu cầu đóng dialog.
- `::backdrop` có thể dùng CSS để thể hiện lớp nền phía sau.
- Khi đóng, trình duyệt có thể khôi phục focus về vị trí liên quan; bạn vẫn cần kiểm thử hành vi focus cho luồng thực tế.

Đừng nhầm `showModal()` với `show()` cộng thêm `z-index: 9999`. **Top layer** là cơ chế trình duyệt quản lý riêng, không phải chỉ là một giá trị z-index cao.

## 6. Bảng so sánh `open`, `show()` và `showModal()`

| Tiêu chí | `<dialog open>` | `dialog.show()` | `dialog.showModal()` |
| --- | --- | --- | --- |
| Có thể kích hoạt chỉ bằng HTML lúc tải? | Có. | Không, cần API hoặc cách điều khiển tương đương. | Cần API hoặc lệnh khai báo được trình duyệt hỗ trợ. |
| Kiểu mở | Không modal. | Không modal. | Modal. |
| Vùng ngoài bị làm inert? | Không. | Không. | Có, theo cơ chế modal. |
| Được đưa vào top layer modal? | Không. | Không. | Có. |
| Có nền `::backdrop` modal? | Không theo cơ chế modal. | Không theo cơ chế modal. | Có thể tạo kiểu `::backdrop`. |
| Trình duyệt quản lý focus kiểu modal? | Không. | Không. | Có. |
| Phù hợp với | Nội dung đã mở không khóa trang. | Hộp thoại phụ hoặc công cụ hỗ trợ không modal. | Xác nhận và nhiệm vụ cần tập trung. |

**`dialog.open` không phân biệt ba cột trên.** Thuộc tính này chỉ cho biết dialog có đang mở hay không, không cho biết modal flag hoặc việc dialog có nằm trong top layer.

Nếu ứng dụng thật cần biết kiểu đang mở, hãy duy trì luồng điều khiển rõ ràng hoặc trạng thái của ứng dụng, đừng suy từ một Boolean duy nhất.

## 7. Đóng dialog bằng `close()` và đọc `returnValue`

Phương thức `close()` đóng dialog đang mở. Có thể truyền một giá trị kết quả:

```javascript
dialog.close("huy");
// hoặc:
dialog.close("dong-y");
```

Thuộc tính `returnValue` lưu giá trị kết quả gắn với việc đóng dialog theo cơ chế tương ứng.

Ví dụ:

```html
<button type="button" id="mo-phieu">Mở phiếu lựa chọn</button>

<dialog id="phieu" aria-labelledby="phieu-title">
  <h2 id="phieu-title">Chọn hướng xử lý</h2>
  <button type="button" id="huy-phieu">Hủy</button>
  <button type="button" id="chap-nhan-phieu">Đồng ý</button>
</dialog>

<p id="ket-qua-phieu" role="status"></p>

<script>
  const ballot = document.querySelector("#phieu");
  const result = document.querySelector("#ket-qua-phieu");

  document.querySelector("#mo-phieu").addEventListener("click", () => {
    ballot.returnValue = ""; // tránh dùng nhầm kết quả của lần mở trước
    ballot.showModal();
  });

  document.querySelector("#huy-phieu")
    .addEventListener("click", () => ballot.close("huy"));

  document.querySelector("#chap-nhan-phieu")
    .addEventListener("click", () => ballot.close("dong-y"));

  ballot.addEventListener("close", () => {
    result.textContent = ballot.returnValue === "dong-y"
      ? "Bạn đã chọn Đồng ý."
      : "Bạn đã hủy hoặc đóng hộp thoại.";
  });
</script>
```

Ví dụ này **chỉ cập nhật thông báo**. Nó chưa gửi dữ liệu hoặc thực hiện thao tác nguy hiểm ở máy chủ. Không được coi việc người dùng chọn “Đồng ý” trong DOM là bằng chứng đủ cho một nghiệp vụ cần xác thực/ủy quyền phía server.

### Vì sao nên làm mới `returnValue` trước mỗi lần mở?

Nếu dialog từng đóng với `returnValue="dong-y"`, lần mở sau người dùng có thể đóng bằng phím Escape hoặc cơ chế khác mà không tạo một giá trị mới. Tùy đường đóng, giá trị cũ có thể không được thay thế như bạn mong muốn. Nếu ứng dụng chỉ kiểm tra `returnValue` sau `close`, nó có thể hiểu nhầm Escape là đồng ý.

Đặt `returnValue=""` trước khi hiển thị giúp **tránh giữ kết quả cũ**. Đồng thời cần định nghĩa rõ ý nghĩa của từng kết quả; thông thường chỉ giá trị xác nhận tường minh mới dẫn tới hành động.

## 8. `<form method="dialog">`: đóng dialog bằng HTML

Một khả năng hữu ích của `<dialog>` là chứa `<form method="dialog">`. Khi người dùng submit form theo cơ chế này, trình duyệt **đóng hộp thoại thay vì gửi biểu mẫu đó như POST/GET thông thường tới máy chủ**.

Ví dụ:

```html
<button type="button" id="mo-cau-hoi">Mở câu hỏi</button>

<dialog id="cau-hoi" aria-labelledby="ten-cau-hoi">
  <h2 id="ten-cau-hoi">Bạn có muốn lưu lựa chọn?</h2>

  <form method="dialog">
    <button type="submit" value="huy">Hủy</button>
    <button type="submit" value="dong-y">Đồng ý</button>
  </form>
</dialog>

<p id="ket-qua" role="status"></p>

<script>
  const question = document.querySelector("#cau-hoi");

  document.querySelector("#mo-cau-hoi").addEventListener("click", () => {
    question.returnValue = "";
    question.showModal();
  });

  question.addEventListener("close", () => {
    document.querySelector("#ket-qua").textContent =
      question.returnValue === "dong-y"
        ? "Bạn đã xác nhận lựa chọn trong hộp thoại."
        : "Không có thao tác xác nhận nào được thực hiện.";
  });
</script>
```

Giải thích:

1. `method="dialog"` chỉ định **cơ chế đóng dialog** cho biểu mẫu này.
2. Nút được dùng để submit có `value`, có thể trở thành `returnValue` của dialog.
3. Sự kiện `close` cho JavaScript biết hộp thoại đã đóng để đọc kết quả.
4. **Không có yêu cầu POST/GET được gửi chỉ nhờ form `method="dialog"`**.
5. Nếu cần lưu, xóa, thanh toán hoặc thay đổi dữ liệu thật, ứng dụng vẫn phải thực hiện thao tác thích hợp và xác thực phía máy chủ.

Một mẫu xác nhận cần gửi dữ liệu lên server nên được thiết kế thành **hai bước rõ ràng**: dialog thu quyết định, sau đó một form POST hoặc API thực hiện thao tác và server kiểm tra quyền/điều kiện. Không biến `method="dialog"` thành lời hứa rằng dữ liệu đã lưu.

### `method="dialog"` không thay thế nút gửi form nghiệp vụ

```html
<!-- Đây là form dùng để đóng dialog, không phải POST đăng ký -->
<form method="dialog">
  <button value="dong-y">Đồng ý</button>
</form>
```

Nếu bạn cần gửi đăng ký tới `/dang-ky`, dùng một form nghiệp vụ `method="post" action="/dang-ky"` phù hợp **ngoài hoặc theo luồng đúng**, với CSRF/validation trên server. Đừng lồng một form POST vào form `method="dialog"`: HTML không cho lồng biểu mẫu theo cách đó.

## 9. Phím Escape, sự kiện `cancel` và `close`

Hai sự kiện thường được dùng với modal dialog:

- **`cancel`**: có thể phát sinh khi người dùng yêu cầu đóng, ví dụ nhấn Escape; đây là sự kiện **có thể bị ngăn mặc định** bằng `preventDefault()`.
- **`close`**: phát sinh khi dialog đã đóng; dùng để cập nhật giao diện, dọn dẹp trạng thái hoặc đọc `returnValue`.

Ví dụ kiểm tra:

```html
<dialog id="thong-tin">
  <h2>Chi tiết thao tác</h2>
  <p>Nhấn Escape để yêu cầu đóng khi đang ở chế độ modal.</p>
  <button type="button" id="dong-thong-tin">Đóng</button>
</dialog>

<script>
  const infoDialog = document.querySelector("#thong-tin");
  const closeInfo = document.querySelector("#dong-thong-tin");

  closeInfo.addEventListener("click", () => infoDialog.close());

  infoDialog.addEventListener("cancel", () => {
    console.log("Người dùng yêu cầu đóng dialog.");
  });

  infoDialog.addEventListener("close", () => {
    console.log("Dialog đã đóng, returnValue =", infoDialog.returnValue);
  });
</script>
```

Trong ví dụ, cần gọi `infoDialog.showModal()` từ một thao tác mở tương ứng để dùng thử Escape. Đoạn code chỉ lắp listener; nó không tự mở dialog.

### Không nên ngăn Escape tùy tiện

Có thể ngăn việc đóng do yêu cầu của người dùng:

```javascript
dialog.addEventListener("cancel", (event) => {
  event.preventDefault();
});
```

Nhưng **khóa khả năng đóng** có thể gây bẫy bàn phím, đặc biệt nếu nút đóng không hoạt động hoặc nội dung chưa tải xong. Chỉ dùng khi có yêu cầu rất rõ ràng và đã cung cấp một cách thoát dễ tiếp cận. Đối với form xác nhận thông thường, nên cho phép Hủy/Escape.

`close` không phải sự kiện “chuẩn bị đóng”; khi nó được xử lý, trạng thái đóng đã được thiết lập. Nếu cần quyết định có cho đóng hay không qua yêu cầu đóng, hãy xem `cancel` và các cơ chế điều khiển tương ứng.

## 10. `requestClose()` và yêu cầu đóng có thể hủy

Trong các môi trường hỗ trợ API mới hơn, `dialog.requestClose()` có thể **yêu cầu** đóng dialog thông qua cơ chế *close request*, cho phép logic liên quan đến `cancel` can thiệp khi phù hợp.

Ví dụ dùng có kiểm tra hỗ trợ:

```javascript
const dialog = document.querySelector("#ho-so");

function yeuCauDong() {
  if (typeof dialog.requestClose === "function") {
    dialog.requestClose("huy");
  } else {
    dialog.close("huy");
  }
}
```

Lưu ý:

- `requestClose()` không hoàn toàn đồng nghĩa với `close()`: một đường đi **yêu cầu đóng**, đường kia **đóng trực tiếp**.
- Nhánh fallback `close()` ở ví dụ **không tái tạo cơ chế `cancel` có thể bị ngăn** của `requestClose()`. Chỉ dùng fallback này nếu ứng dụng không cần điều kiện hủy đóng đặc biệt.
- Nếu hộp thoại chứa dữ liệu chưa lưu, hãy thiết kế lời nhắc hoặc hành vi hủy một cách nhất quán; đừng tự động xóa dữ liệu quan trọng khi người dùng nhấn nút “Đóng”.
- Kiểm tra khả năng hỗ trợ trên những trình duyệt mục tiêu; không gọi API mới mà không có phương án khi môi trường chưa hỗ trợ.

Cơ chế đóng nên **phục vụ nhu cầu của người dùng**. Không nên biến một dialog xác nhận đơn giản thành giao diện không thể thoát.

## 11. Phương thức mở sai chế độ có thể gây lỗi

Một dialog **không thể đồng thời ở hai chế độ modal và không modal**. Nếu đã mở không modal và bạn cố gọi `showModal()`, trình duyệt có thể ném lỗi `InvalidStateError`. Tương tự, không nên gọi `show()` trên dialog đang mở modal.

Ví dụ dễ gặp:

```html
<!-- Dialog đã mở ở chế độ không modal -->
<dialog id="hop-thoai" open>
  <p>Hộp thoại đang mở.</p>
</dialog>

<script>
  const d = document.querySelector("#hop-thoai");
  d.showModal(); // Không phải cách chuyển trực tiếp sang modal.
</script>
```

Nếu thật sự muốn chuyển chế độ, hãy thiết kế luồng **đóng chế độ hiện tại rồi mở lại ở chế độ mong muốn**, đồng thời bảo đảm không làm mất dữ liệu hoặc focus ngoài ý muốn.

Một mẫu kiểm tra đơn giản khi giao diện chỉ có một nút mở modal:

```javascript
const dialog = document.querySelector("#hop-thoai");
const button = document.querySelector("#nut-mo");

button.addEventListener("click", () => {
  if (!dialog.open) {
    dialog.showModal();
  }
});
```

Kiểm tra `!dialog.open` giúp tránh gọi mở lặp trong ví dụ này, nhưng **không chuyển một dialog đã mở không modal thành modal**. Nếu ứng dụng có nhiều đường mở, cần quy tắc trạng thái rõ hơn.

Không nên dùng câu lệnh `dialog.open = false` như thay thế tổng quát cho `close()`, đặc biệt khi ứng dụng quan tâm sự kiện, focus và giá trị kết quả.

## 12. Đặt tên hộp thoại để công nghệ hỗ trợ hiểu ngữ cảnh

Một dialog nên có **tên rõ ràng**. Cách thực dụng là dùng heading nhìn thấy và liên kết qua `aria-labelledby`:

```html
<dialog id="doi-mat-khau"
        aria-labelledby="doi-mat-khau-title"
        aria-describedby="doi-mat-khau-hint">
  <h2 id="doi-mat-khau-title">Đổi mật khẩu</h2>
  <p id="doi-mat-khau-hint">
    Nhập mật khẩu mới có ít nhất 12 ký tự.
  </p>

  <label for="mat-khau-moi">Mật khẩu mới</label>
  <input id="mat-khau-moi" type="password"
         name="mat-khau-moi" minlength="12">

  <button type="button">Hủy</button>
</dialog>
```

Ở đây:

- `<h2>` cung cấp tiêu đề nhìn thấy cho người dùng.
- `aria-labelledby` liên kết tiêu đề với dialog để tạo tên truy cập.
- `aria-describedby` liên kết phần mô tả **ngắn** khi có ích.
- `<label>` vẫn cần để đặt tên cho từng điều khiển bên trong.

`<dialog>` đã có ngữ nghĩa hộp thoại. Không cần thêm `role="dialog"` chỉ để lặp lại vai trò native. Với modal mở bằng `showModal()`, trình duyệt quản lý trạng thái modal; không nên tự gắn `aria-modal="true"` cho một dialog chỉ được mở bằng `open` hoặc `show()` vì như vậy tuyên bố sai về khả năng tương tác nền.

### Mô tả quá dài có thể gây nhiễu

Nếu dialog chứa nhiều đoạn văn, danh sách hoặc form phức tạp, không nhất thiết gắn `aria-describedby` trỏ đến **toàn bộ nội dung**. Điều đó có thể khiến công nghệ hỗ trợ đọc quá nhiều văn bản như một mô tả duy nhất.

Với dialog phức tạp, một tiêu đề `aria-labelledby` rõ ràng, cấu trúc heading/list có ý nghĩa và focus hợp lý có thể tốt hơn việc gom toàn bộ nội dung vào một đoạn mô tả truy cập.

## 13. Focus ban đầu, thứ tự Tab và khôi phục focus

Một hộp thoại modal tốt giúp người dùng xác định **focus đang ở đâu** khi mở và tìm lại được vị trí trước đó sau khi đóng.

Khi `showModal()` được gọi, trình duyệt thực hiện những bước focus theo quy tắc của dialog. Tuy vậy, nơi focus xuất hiện còn phụ thuộc nội dung, thuộc tính `autofocus` và trình duyệt.

Ví dụ cần bắt đầu ở heading trong dialog dài:

```html
<dialog id="quy-dinh" aria-labelledby="quy-dinh-title">
  <h2 id="quy-dinh-title" tabindex="-1" autofocus>
    Điều kiện tham gia khóa học
  </h2>

  <p>Vui lòng đọc các điều kiện trước khi xác nhận.</p>

  <ul>
    <li>Chuẩn bị trình duyệt hiện đại.</li>
    <li>Có thể truy cập bài giảng bằng văn bản.</li>
  </ul>

  <form method="dialog">
    <button value="dong">Đóng</button>
  </form>
</dialog>
```

`tabindex="-1"` cho phép heading được focus bằng cơ chế chương trình mà không thêm nó vào thứ tự Tab thông thường; `autofocus` gợi ý vị trí focus ban đầu khi dialog hiển thị. Cần kiểm tra trong môi trường mục tiêu để bảo đảm người dùng không bị bỏ qua nội dung.

### Nguyên tắc focus quan trọng

1. **Không giấu dấu hiệu focus** trên nút và ô nhập nếu không cung cấp kiểu thay thế rõ ràng.
2. Tab cần di chuyển hợp lý giữa những điều khiển bên trong dialog modal, theo hành vi focus của trình duyệt.
3. Khi đóng, focus nên trở lại nút hoặc ngữ cảnh đã mở dialog, trừ khi thao tác thực sự làm nút đó biến mất.
4. Với dialog không modal, đừng giả định trình duyệt sẽ “nhốt” focus như modal.
5. Không tự viết focus trap phức tạp trên một dialog native modal nếu hành vi chuẩn đã đáp ứng yêu cầu; code tùy biến dễ gây vòng lặp hoặc bỏ sót phần tử focus.
6. Đừng tự chuyển focus liên tục khi người dùng đang nhập liệu hoặc khi mạng chưa trả kết quả.

Nếu ứng dụng cần bảo đảm trả focus về nút mở sau đóng, có thể bổ sung một listener có điều kiện:

```javascript
const openButton = document.querySelector("#mo-dialog");
const dialog = document.querySelector("#dialog");

dialog.addEventListener("close", () => {
  if (openButton?.isConnected && !openButton.disabled) {
    openButton.focus();
  }
});
```

Đây là một chính sách ứng dụng minh họa; không bắt buộc cho mọi dialog. Nếu nút mở đã bị xóa hoặc nội dung phía sau thay đổi, cần chọn điểm focus hợp lý thay vì cố đưa focus tới một phần tử không còn tồn tại.

## 14. CSS cho dialog và `::backdrop`

Khi dialog được hiển thị, bạn có thể dùng CSS để đặt kích thước, khoảng cách, vùng cuộn và đường viền.

```html
<dialog class="dialog-bai-hoc" id="dia-lo-g">
  <h2>Chi tiết bài học</h2>
  <p>Học cách dùng phần tử dialog trong HTML.</p>
</dialog>
```

```css
.dialog-bai-hoc {
  width: min(90vw, 32rem);
  max-height: 85vh;
  box-sizing: border-box;
  overflow: auto;
  padding: 1.5rem;
  border: 1px solid #555;
  border-radius: 0.75rem;
  background: white;
  color: #222;
}

.dialog-bai-hoc::backdrop {
  background: rgb(0 0 0 / 0.55);
}
```

Điểm cần nhớ:

- `::backdrop` là pseudo-element dùng để tạo kiểu lớp nền khi dialog được mở **modal trong top layer**. Nó không tự biến dialog không modal thành modal.
- `width: min(90vw, 32rem)` giúp dialog không quá rộng trên điện thoại.
- `max-height: 85vh` và `overflow: auto` giúp nội dung dài có thể cuộn trong hộp thoại khi phù hợp.
- CSS trang trí không thay thế việc đặt tên, cơ chế đóng/mở và quản lý focus.
- Đừng dựa vào `z-index` để “giả modal” nếu nội dung ngoài vẫn tương tác được.

### Không phá trạng thái đóng bằng CSS

Trình duyệt có cơ chế mặc định ẩn `<dialog>` chưa mở. Tránh viết tùy tiện:

```css
/* Không nên dùng một cách vô điều kiện */
dialog {
  display: block;
}
```

Một quy tắc như vậy có thể **ghi đè cách ẩn mặc định** của dialog và khiến nội dung hiện ra ở trạng thái không mong muốn trên một số môi trường. Nếu cần thay display, hãy viết theo trạng thái mở và kiểm tra hành vi khi đóng:

```css
dialog:not([open]) {
  display: none;
}
```

Với nhiều thiết kế, bạn không cần tự quản lý thuộc tính display. Chỉ thay những đặc tính kích thước và trang trí cần thiết; để trình duyệt điều khiển trạng thái hiển thị.

## 15. Dialog không phải `<div>`, `<details>` hay popover

Những kiểu tương tác khác nhau có mục đích riêng:

| Thành phần | Thích hợp khi | Hành vi nổi bật |
| --- | --- | --- |
| `<dialog>` modal | Cần người dùng tập trung xác nhận hoặc hoàn thành một nhiệm vụ trước khi quay lại trang. | Top layer modal, nền inert, focus kiểu modal. |
| `<dialog>` không modal | Cần vùng hộp thoại riêng nhưng vẫn cho tương tác nền. | `show()`; không làm phần ngoài inert. |
| `<details>` với `<summary>` | Nội dung giải thích có thể mở rộng ngay trong dòng văn bản. | Mở/đóng nội dung tại chỗ, không phải modal. |
| Popover API | Menu hoặc bảng thông tin nổi có cơ chế hiển thị/ẩn popover theo HTML. | Có cơ chế riêng như `popover` và `popovertarget`; không tự đồng nghĩa dialog modal. |
| `<div>` thường | Nhóm nội dung hoặc bố cục chung. | Không có ngữ nghĩa/hành vi dialog native. |

Ví dụ nội dung có thể mở rộng, không cần hộp thoại:

```html
<details>
  <summary>Vì sao cần dùng doctype?</summary>
  <p>Doctype giúp trình duyệt dùng chế độ phân tích phù hợp.</p>
</details>
```

Nếu một hộp chỉ hiển thị một câu giải thích ngay cạnh nút, `<details>` có thể đơn giản và bền vững hơn.

Nếu một thao tác cần xác nhận có hậu quả như xóa dữ liệu, modal dialog có thể phù hợp. Nhưng với nội dung phức tạp hoặc tác vụ dài, **một trang riêng có URL và cấu trúc form rõ ràng** đôi khi dễ dùng hơn dialog, đặc biệt trên màn hình nhỏ.

## 16. Hộp thoại xác nhận không đồng nghĩa thao tác đã thành công

Một sai lầm phổ biến là coi việc nhấn nút “Đồng ý” trong dialog là bằng chứng nghiệp vụ đã hoàn tất.

Ví dụ một trang muốn xóa ghi chú:

```html
<dialog id="xac-nhan-xoa" aria-labelledby="xac-nhan-xoa-title">
  <h2 id="xac-nhan-xoa-title">Xóa ghi chú?</h2>
  <p>Thao tác xóa có thể không hoàn tác được.</p>
  <form method="dialog">
    <button value="huy">Hủy</button>
    <button value="dong-y">Tôi muốn xóa</button>
  </form>
</dialog>
```

Form `method="dialog"` ở đây chỉ **thu lựa chọn đóng dialog**. Nó không thực hiện một yêu cầu POST xóa ghi chú.

Một luồng đúng cho thao tác có tác dụng phụ:

1. Người dùng chọn “Xóa…” để mở hộp thoại xác nhận.
2. Người dùng chọn “Hủy” hoặc “Tôi muốn xóa”.
3. Nếu người dùng xác nhận, ứng dụng thực hiện **yêu cầu xóa thích hợp** qua form POST hoặc API được bảo vệ.
4. Máy chủ kiểm tra danh tính, quyền, ràng buộc dữ liệu và trạng thái thực.
5. Giao diện chỉ báo “Đã xóa” **sau khi có kết quả đáng tin**, không ngay khi vừa nhấn xác nhận.
6. Nếu mạng lỗi hoặc phản hồi mất, hiển thị trạng thái chưa rõ và phương án tra cứu/thử lại an toàn.

Đối với nghiệp vụ cho phép thử lại, backend cần ngăn tác dụng phụ trùng phù hợp. Dialog không tự bảo vệ khỏi hai request song song hoặc việc người dùng mở hai tab.

### Đừng đặt form lồng trong form

HTML không cho lồng một `<form>` bên trong một `<form>` khác theo cách thông thường. Nếu một dialog nằm trong trang đang có form chính, hãy tổ chức cấu trúc để tránh lồng form `method="dialog"` vào form nghiệp vụ, hoặc dùng nút `type="button"` và logic rõ ràng.

## 17. Điều khiển khai báo bằng `commandfor` và `command`

Một số trình duyệt hiện đại hỗ trợ cơ chế **lệnh khai báo** trên nút để điều khiển dialog mà không cần tự viết listener mở/đóng.

Ví dụ:

```html
<button
  type="button"
  commandfor="tro-giup-html"
  command="show-modal"
>
  Mở trợ giúp
</button>

<dialog id="tro-giup-html" aria-labelledby="tro-giup-title">
  <h2 id="tro-giup-title">Trợ giúp HTML</h2>
  <p>Đây là hộp thoại được mở bằng lệnh khai báo khi trình duyệt hỗ trợ.</p>

  <button
    type="button"
    commandfor="tro-giup-html"
    command="close"
  >
    Đóng
  </button>
</dialog>
```

Ý nghĩa:

- `commandfor` trỏ tới `id` của phần tử nhận lệnh.
- `command="show-modal"` yêu cầu mở dialog ở chế độ modal.
- `command="close"` yêu cầu đóng dialog; trên môi trường hỗ trợ lệnh đóng theo yêu cầu có thể dùng `command="request-close"` khi muốn luồng đóng có khả năng bị hủy.
- `type="button"` tránh việc nút vô tình trở thành nút submit nếu được đặt trong form.
- Khi trình duyệt **không hỗ trợ các thuộc tính/lệnh này**, nút có thể không mở/đóng dialog; không được coi mã này là phương án phổ quát không JavaScript.

Bởi mức hỗ trợ thuộc tính khai báo có thể khác nhau giữa trình duyệt và phiên bản, hãy **kiểm tra trên môi trường mục tiêu** và có đường thay thế cho nhiệm vụ quan trọng. Có thể dùng JavaScript nhẹ với `showModal()`/`close()` nếu cần hỗ trợ rộng hơn, hoặc một liên kết đến trang trợ giúp riêng khi script không hoạt động.

### Phân biệt với `popovertarget`

`popovertarget` và các giá trị `popovertargetaction` phục vụ **Popover API**. Chúng không tự mang đúng hành vi của dialog modal chỉ vì phần tử hiển thị như một tấm thẻ nổi. Khi cần modal, sử dụng đúng API/lệnh dialog và kiểm tra tương tác nền.

## 18. Trường hợp không có JavaScript: đường đi dự phòng thật

Nếu nội dung trợ giúp hoặc thao tác xóa chỉ truy cập được qua nút gọi `showModal()`, người dùng tắt JavaScript có thể **không vào được chức năng quan trọng**.

Một cách thiết kế **progressive enhancement** là bắt đầu bằng **liên kết điều hướng hoạt động**, sau đó nâng cấp thành dialog nếu trình duyệt hỗ trợ:

```html
<a id="mo-tro-giup" href="/huong-dan/nhap-form">
  Xem hướng dẫn nhập biểu mẫu
</a>

<dialog id="tro-giup-form" aria-labelledby="title-tro-giup-form">
  <h2 id="title-tro-giup-form">Hướng dẫn nhập biểu mẫu</h2>
  <p>Nhập thông tin bắt buộc và kiểm tra trước khi gửi.</p>

  <form method="dialog">
    <button value="dong">Đóng</button>
  </form>
</dialog>

<script>
  const link = document.querySelector("#mo-tro-giup");
  const dialog = document.querySelector("#tro-giup-form");

  if (typeof dialog.showModal === "function") {
    link.addEventListener("click", (event) => {
      // Chỉ ngăn điều hướng khi thực sự có cơ chế mở dialog.
      event.preventDefault();
      dialog.showModal();
    });
  }
</script>
```

Nếu JavaScript không chạy hoặc môi trường không hỗ trợ `showModal()`, liên kết vẫn dẫn đến trang `/huong-dan/nhap-form`, **giả sử trang trợ giúp đó tồn tại và được máy chủ phục vụ**.

Nếu script chạy, liên kết có thể mở hộp thoại modal, nhưng link vẫn là một đích rõ ràng để người dùng mở trong tab mới nếu phù hợp. Với thao tác xóa/sửa có hậu quả, trang đích dự phòng nên là **trang xác nhận GET** chứa form POST riêng, không phải một liên kết GET trực tiếp gây xóa dữ liệu.

Đây là sự khác biệt giữa **nâng cấp tương tác có chọn lọc** và xây dựng toàn bộ chức năng chỉ tồn tại sau khi tải thành công JavaScript.

## 19. Trường hợp UI phức tạp: nhiều dialog, dữ liệu dài và màn hình nhỏ

Các hộp thoại có thể phát sinh lỗi khi:

- Hai nút khác nhau cùng cố mở một dialog đang mở.
- Hộp thoại A mở modal rồi script cố mở A lần nữa ở chế độ không modal.
- Dialog có nhiều nội dung hơn chiều cao viewport.
- Form trong dialog báo lỗi, đẩy nút đóng xuống phía dưới vùng nhìn thấy.
- Dialog đóng xong nhưng phần tử mở đã bị xóa khỏi DOM.
- Mỗi lần mở, script tạo thêm listener `close` mà không dọn listener cũ.
- Một modal khác xuất hiện phía trên khi modal hiện tại chưa kết thúc; người dùng khó hiểu mình đang ở cấp nào.

Một cấu trúc hợp lý nên:

1. Chỉ mở dialog khi trạng thái cho phép.
2. Đặt tên và mục đích riêng cho mỗi dialog; không dùng tiêu đề mơ hồ “Thông báo”.
3. Hạn chế mở **nhiều modal chồng lên nhau** nếu không cần thiết.
4. Cho nội dung cuộn được trên viewport thấp, nhưng giữ lối thoát dễ tìm.
5. Giữ nhãn của input, thông báo lỗi và nút hành động có thể sử dụng bằng bàn phím.
6. Đảm bảo không có thao tác nền quan trọng vô tình vẫn nhận click trong lúc dialog modal.
7. Không giữ `returnValue` cũ khi một lần mở mới cần quyết định mới.
8. Cập nhật trạng thái một cách nhất quán dù request mạng chậm hoặc đã thất bại.

Ví dụ CSS thích ứng:

```css
dialog.dialog-form {
  box-sizing: border-box;
  inline-size: min(36rem, calc(100vw - 2rem));
  max-block-size: calc(100vh - 2rem);
  overflow: auto;
  padding: 1rem;
}

dialog.dialog-form form {
  display: grid;
  gap: 0.8rem;
}

dialog.dialog-form button {
  min-height: 2.5rem;
}
```

Nếu trình duyệt dùng bàn phím ảo làm thay đổi vùng nhìn thấy, hãy kiểm tra thao tác cuộn và nút xác nhận trên thiết bị thật, không chỉ dựa vào chế độ giả lập viewport trên desktop.

## 20. Hướng dẫn thử nghiệm bằng DevTools và bàn phím

Giả sử có dialog:

```html
<dialog id="demo-dialog">
  <h2>Hộp thoại thử nghiệm</h2>
  <p>Kiểm tra thuộc tính và các sự kiện trong Console.</p>
  <form method="dialog">
    <button value="huy">Hủy</button>
    <button value="dong-y">Đồng ý</button>
  </form>
</dialog>
```

Trong Console:

```javascript
const d = document.querySelector("#demo-dialog");

d.open;
// false khi chưa mở

d.showModal();

d.open;
// true khi đang mở modal

d.returnValue;
// Giá trị hiện tại; có thể là chuỗi rỗng hoặc giá trị còn lại từ lần trước.

d.close("huy");

d.open;
// false sau khi đóng

d.returnValue;
// "huy"
```

**Chỉ đọc `d.open` không cho biết d đang modal hay không.** Muốn kiểm tra cơ chế modal, quan sát focus, top layer, khả năng tương tác bên ngoài và backdrop trong môi trường thử.

Quy trình kiểm tra:

1. Mở trang bằng chuột, cảm ứng và phím **Enter/Space** trên nút mở.
2. Mở modal, thử Tab và Shift+Tab giữa các điều khiển; focus có ở ngữ cảnh dialog và không chạy ra nền không?
3. Nhấn Escape, quan sát sự kiện `cancel` và `close` theo cách cài đặt hiện tại.
4. Thử nút Hủy và Đồng ý; kiểm tra `returnValue` đúng từng lần, kể cả sau khi đã từng chọn Đồng ý.
5. Thử mở lại dialog liên tiếp, không để listener bị gắn lặp.
6. Kiểm tra tên dialog trong công nghệ hỗ trợ; heading có được công bố phù hợp không?
7. Tắt CSS; hộp thoại còn đúng thứ tự đọc, label và nút không?
8. Tắt JavaScript; nếu chức năng quan trọng, đường dẫn/trang dự phòng còn hoạt động không?
9. Thu nhỏ viewport, phóng to chữ, bật bàn phím ảo, thử nội dung dài và thông báo lỗi.
10. Nếu dialog dẫn đến thao tác ghi dữ liệu, thử mất kết nối và phản hồi đến muộn; **không tuyên bố thành công trước khi server xác nhận**.

### Theo dõi sự kiện trong Console

```javascript
const d = document.querySelector("#demo-dialog");

d.addEventListener("cancel", () => {
  console.log("cancel: người dùng hoặc nền tảng yêu cầu đóng");
});

d.addEventListener("close", () => {
  console.log("close:", d.returnValue);
});
```

Log chỉ dùng để chẩn đoán. Người dùng thật cần thông báo bằng ngôn ngữ dễ hiểu, không phải một danh sách sự kiện kỹ thuật.

## 21. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Thêm `open="false"` để đóng dialog. | Thuộc tính Boolean vẫn có mặt, dialog mở không modal. | Bỏ `open` khi cần trạng thái đóng. |
| Dùng `<dialog open>` và nghĩ đó là modal. | Nội dung nền vẫn có thể tương tác. | Dùng `showModal()` hoặc lệnh modal hỗ trợ. |
| Dùng CSS phủ nền và z-index cao thay vì modal native. | Thiếu inert/focus chuẩn và ngữ nghĩa chính xác. | Ưu tiên `<dialog>` modal. |
| Gọi `showModal()` trên dialog đang mở không modal. | Có thể ném `InvalidStateError`. | Thiết kế chuyển trạng thái đóng–mở đúng. |
| Chỉ đặt `dialog.open = true` rồi coi là mở modal. | Không kích hoạt cơ chế modal/top layer. | Dùng `showModal()`. |
| Không có tên dialog. | Người dùng công nghệ hỗ trợ khó biết đang ở hộp thoại nào. | Có heading và `aria-labelledby`. |
| Chỉ có nút đồng ý, không có đường hủy/đóng. | Có thể giam người dùng trong tác vụ. | Cung cấp nút Hủy/Đóng và kiểm tra Escape. |
| Ngăn mọi `cancel` bằng `preventDefault()`. | Người dùng có thể không thoát được. | Chỉ ngăn có chủ đích và có phương án thoát. |
| Dùng `method="dialog"` rồi tưởng dữ liệu đã gửi lên server. | Chỉ đóng dialog, không thực hiện POST/GET nghiệp vụ. | Thiết kế form hoặc API riêng cho tác dụng phụ. |
| Đọc `returnValue` cũ sau khi người dùng nhấn Escape. | Có thể hiểu nhầm Escape thành xác nhận. | Đặt lại kết quả trước khi mở và chỉ chấp nhận xác nhận tường minh. |
| Chèn một form bên trong form khác. | HTML không hợp lệ, DOM và submit có thể khác mong đợi. | Không lồng form; tổ chức lại luồng submit. |
| Dùng `::backdrop` rồi cho rằng đã chặn tương tác nền. | CSS backdrop không tạo modal nếu dialog không ở chế độ modal. | Dùng `showModal()`. |
| Đặt `aria-modal="true"` trên dialog không modal. | Trạng thái ARIA mâu thuẫn với hành vi thực. | Không tự khai báo sai; dùng cơ chế modal chuẩn. |
| Tạo dialog chỉ bằng JS mà không có đường thay thế. | Chức năng không truy cập được khi script lỗi. | Có HTML cơ bản hoặc trang dự phòng. |
| Dùng `commandfor` mà không kiểm tra hỗ trợ. | Nút có thể không hoạt động trên một số browser. | Kiểm tra tương thích và phương án thay thế. |
| Đóng dialog xong đưa focus đến phần tử đã bị xóa. | Mất ngữ cảnh bàn phím. | Chọn đích focus còn tồn tại, phù hợp thao tác. |
| Tuyên bố “Đã xóa” khi người dùng mới nhấn Xác nhận. | Có thể báo sai nếu server thất bại. | Chỉ báo thành công khi có kết quả tin cậy. |

## 22. Bài thực hành: nhận diện đúng kiểu hộp thoại

Giả định một trang **WEB_HTML** có các nhiệm vụ độc lập:

| Nhiệm vụ | Mong muốn |
| --- | --- |
| Xem ghi chú nhanh | Người dùng vẫn có thể tương tác với các phần khác của trang. |
| Xác nhận xóa bài nháp | Người dùng cần quyết định Hủy hoặc Tiếp tục trước khi quay lại trang. |
| Đọc phần hướng dẫn dài | Có thể mở rộng nội dung ngay trong bài, không khóa giao diện. |
| Trợ giúp nhập form | Có trang trợ giúp riêng khi JavaScript không hoạt động. |

**Bài A — Chọn kiểu:** Với ba nhiệm vụ đầu, hãy chọn `<dialog>` không modal, `<dialog>` modal hay `<details>` và giải thích.

**Bài B — `open`:** Viết `<dialog open="false">` có nghĩa là đóng hay mở? Nó là modal không? Sửa nếu muốn dialog đóng khi tải trang.

**Bài C — Mở và đóng:** Viết nút mở modal dialog cùng nút đóng, dùng `showModal()` và `close()`. Bảo đảm dialog có heading và nhãn truy cập.

**Bài D — Form đóng dialog:** Tạo `<form method="dialog">` với hai nút Hủy (`value="huy"`) và Đồng ý (`value="dong-y"`). Sau khi người dùng chọn Đồng ý, thuộc tính nào giúp biết kết quả? Hành động này có tự POST lên máy chủ không?

**Bài E — Escape sau lần Đồng ý:** Lần một người dùng chọn Đồng ý. Lần hai mở dialog rồi nhấn Escape. Có thể xảy ra lỗi logic gì nếu chỉ nhìn `returnValue`? Đề xuất cách phòng tránh.

**Bài F — CSS modal:** Một `<dialog open>` có `::backdrop` và `z-index: 9999`. Có chắc nền bị inert chưa? Vì sao?

**Bài G — Không có JavaScript:** Thiết kế liên kết trợ giúp hoạt động được khi script bị lỗi, nhưng mở modal khi script hoạt động và `showModal()` được hỗ trợ.

**Bài H — Tác dụng phụ:** Một dialog xác nhận xóa có `<form method="dialog">`. Khi người dùng bấm Đồng ý, trang hiện ngay “Đã xóa ghi chú” dù chưa liên hệ server. Nêu vấn đề và luồng đúng.

### Đáp án tự đối chiếu

**Bài A:**

- Ghi chú nhanh còn tương tác nền: `<dialog>` không modal qua `show()` có thể phù hợp.
- Xác nhận xóa cần tập trung: `<dialog>` modal qua `showModal()`.
- Hướng dẫn dài ngay trong bài: `<details>`/`<summary>` thường đơn giản hơn hộp thoại.

**Bài B:** `open="false"` vẫn là **open** vì thuộc tính Boolean có mặt; kiểu mở là **không modal**. Muốn đóng khi tải, bỏ thuộc tính:

```html
<dialog id="ho-tro">
  <p>Hướng dẫn bổ sung.</p>
</dialog>
```

**Bài C:**

```html
<button id="mo" type="button">Mở xác nhận</button>

<dialog id="xac-nhan" aria-labelledby="xac-nhan-title">
  <h2 id="xac-nhan-title">Xác nhận thay đổi</h2>
  <p>Bạn có muốn tiếp tục?</p>
  <button type="button" id="dong">Đóng</button>
</dialog>

<script>
  const d = document.querySelector("#xac-nhan");
  document.querySelector("#mo")
    .addEventListener("click", () => d.showModal());
  document.querySelector("#dong")
    .addEventListener("click", () => d.close());
</script>
```

**Bài D:**

```html
<dialog id="chon-ket-qua" aria-labelledby="title-chon">
  <h2 id="title-chon">Xác nhận lựa chọn</h2>
  <form method="dialog">
    <button value="huy">Hủy</button>
    <button value="dong-y">Đồng ý</button>
  </form>
</dialog>
```

Sau khi đóng, đọc `dialog.returnValue` để biết nút nào đã kết thúc form theo cơ chế này. **Không có POST đến máy chủ** chỉ nhờ `method="dialog"`.

**Bài E:** `returnValue` của lần trước có thể còn là `"dong-y"` nếu lần sau đóng mà không ghi giá trị mới. Hãy đặt `dialog.returnValue = ""` trước mỗi lần mở; phân biệt rõ nút xác nhận và các cách đóng khác.

**Bài F:** Không. `<dialog open>` đang mở **không modal**, không làm nền inert. `::backdrop` và `z-index` không tạo cơ chế modal. Dùng `showModal()` hoặc lệnh khai báo `show-modal` được hỗ trợ.

**Bài G:** Một cách viết:

```html
<a id="tro-giup-link" href="/huong-dan/form">
  Xem hướng dẫn
</a>

<dialog id="tro-giup-dialog" aria-labelledby="tro-giup-heading">
  <h2 id="tro-giup-heading">Hướng dẫn nhập form</h2>
  <p>Kiểm tra thông tin bắt buộc trước khi gửi.</p>
  <form method="dialog">
    <button value="dong">Đóng</button>
  </form>
</dialog>

<script>
  const link = document.querySelector("#tro-giup-link");
  const d = document.querySelector("#tro-giup-dialog");

  if (typeof d.showModal === "function") {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      d.showModal();
    });
  }
</script>
```

Khi script không chạy, liên kết vẫn tới trang trợ giúp (cần có endpoint thật).

**Bài H:** `method="dialog"` chỉ đóng dialog và cho biết quyết định. Nó **không xóa dữ liệu** ở backend. Sau xác nhận cần gửi POST/API có kiểm tra quyền và dữ liệu, chờ phản hồi đáng tin rồi mới hiện “Đã xóa”; nếu mất kết nối, thông báo kết quả chưa rõ và hướng xử lý an toàn.

## 23. Checklist trước khi xuất bản

- Tác vụ có thật sự cần một hộp thoại, hay `<details>`/trang riêng phù hợp hơn?
- Đã phân biệt đúng **dialog đóng**, **không modal** và **modal**?
- Có dùng `showModal()` để yêu cầu modal thay vì chỉ đặt `open` hoặc tăng z-index?
- Nếu dùng `show()`, đã chấp nhận rằng nội dung nền vẫn có thể tương tác?
- Hộp thoại có **heading/tên rõ ràng** và `aria-labelledby` khi cần?
- Nút mở/đóng là điều khiển HTML thật, có nhãn và `type="button"` phù hợp khi nằm trong form?
- Modal có đường Hủy/Đóng rõ, không lạm dụng `preventDefault()` trên `cancel`?
- Đã kiểm tra `Escape`, `cancel`, `close` và giá trị `returnValue` qua nhiều lần mở?
- Có làm mới kết quả cũ trước lần mở mới khi ứng dụng dùng kết quả để quyết định hành động?
- Với `<form method="dialog">`, có hiểu rằng nó **đóng dialog** chứ không tự gửi nghiệp vụ?
- Nếu cần POST ghi/xóa, đã có xác thực, phân quyền, kiểm tra và xử lý kết quả ở máy chủ?
- CSS có kích thước và vùng cuộn phù hợp cho màn hình nhỏ, không phá trạng thái đóng?
- Khi đóng, focus có trở lại ngữ cảnh hợp lý và các điều khiển có dấu hiệu focus nhìn thấy?
- Có tránh modal chồng lớp không cần thiết và không gắn listener lặp?
- Nếu dùng `commandfor`/`command`, đã kiểm tra hỗ trợ và có fallback cho nhiệm vụ quan trọng?
- Nếu JavaScript không chạy hoặc tải chậm, người dùng vẫn có **đường truy cập tương đương** như một trang trợ giúp/xác nhận riêng?
- Đã thử bằng chuột, bàn phím, thiết bị cảm ứng và công nghệ hỗ trợ trên môi trường mục tiêu?

**Ghi nhớ:** `<dialog>` biểu diễn một hộp thoại có ngữ nghĩa. `open` và `show()` cho trạng thái **mở không modal**, trong khi `showModal()` kích hoạt **modal** với top layer, inert và quản lý focus theo trình duyệt. `close()` và `<form method="dialog">` hỗ trợ đóng và trả kết quả, nhưng không thay thế thao tác dữ liệu phía máy chủ. Thiết kế đúng kiểu hiển thị, đặt tên rõ, giữ lối thoát và cung cấp phương án khi JavaScript lỗi sẽ giúp trang HTML dễ tiếp cận, nhất quán và bền vững khi tải tài nguyên chậm.
