# Focus ban đầu, đóng hộp thoại và trả focus về nơi khởi phát

**Chương:** Tương tác khai báo  
**Học phần:** WEB_HTML

Một trang HTML có nút **“Xem hướng dẫn”**. Khi người học kích hoạt nút đó bằng bàn phím, một hộp thoại xuất hiện. Họ cần biết nội dung hộp thoại là gì, tiếp tục thao tác bằng `Tab`, đóng bằng nút hoặc phím phù hợp, rồi quay lại đúng vị trí trước khi mở. Nếu sau khi đóng, focus nhảy về đầu trang hoặc biến mất, người dùng bàn phím và trình đọc màn hình có thể phải tìm lại công việc đang làm dở.

Đây là ba yêu cầu có quan hệ chặt chẽ:

1. **Focus ban đầu:** Khi hộp thoại mở, phần tử nào bên trong nên nhận focus?
2. **Đóng hộp thoại:** Người dùng có những cách thoát nào, và cách nào kích hoạt các sự kiện đóng?
3. **Trả focus về nơi khởi phát:** Khi hộp thoại đóng, người dùng tiếp tục từ nút/liên kết đã mở hộp thoại hoặc một vị trí hợp lý khác như thế nào?

HTML hiện đại có phần tử **`<dialog>`** và cơ chế điều khiển khai báo qua **`command`/`commandfor`** trên `<button>`. Trình duyệt có thể tự xử lý nhiều công việc liên quan đến modal và focus, thay vì yêu cầu người viết tự dựng mọi thứ từ các `<div>` và sự kiện JavaScript.

Bài học nằm trong WEB_HTML: xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận; hiểu trình duyệt phân tích HTML thành DOM và điều khiển tương tác; giữ cho nội dung chính vẫn sử dụng được khi JavaScript, CSS hoặc tài nguyên khác tải chậm hoặc lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **modal dialog** với hộp thoại không modal và nội dung trong trang thông thường.
- Tạo một `<dialog>` có tên truy cập bằng `aria-labelledby`, nội dung rõ ràng và nút đóng thật.
- Mở modal qua `command="show-modal"`/`commandfor` hoặc `dialog.showModal()`.
- Chọn focus ban đầu bằng `autofocus` theo mục đích: thao tác chính, hành động an toàn hoặc nội dung tĩnh đầu hộp thoại.
- Đóng bằng `command="close"`, `command="request-close"`, `<form method="dialog">`, `dialog.close()` hoặc yêu cầu đóng từ người dùng.
- Phân biệt `cancel`, `close`, `returnValue` và các trường hợp không nên ngăn hộp thoại đóng.
- Giải thích hành vi **khôi phục focus** về phần tử khởi phát, và xử lý ngoại lệ khi phần tử đó không còn sử dụng được.
- Kiểm thử toàn bộ bằng bàn phím, trình đọc màn hình và tình huống tính năng mới chưa được hỗ trợ.

## 1. Focus là gì và vì sao quan trọng?

**Focus** là trạng thái cho biết phần tử nào đang nhận thao tác bàn phím. Trong trang web, người dùng thường di chuyển focus bằng `Tab`/`Shift+Tab`, kích hoạt nút bằng `Enter` hoặc `Space`, và điều khiển nhiều trường biểu mẫu bằng phím chuyên dụng.

Ví dụ:

```html
<button type="button">Xem hướng dẫn</button>
<a href="#noi-dung">Đi đến nội dung</a>
```

Khi focus ở nút, nhấn `Enter` thường kích hoạt nó. Khi focus ở liên kết, nhấn `Enter` thường điều hướng theo `href`.

Trình duyệt có thể cho biết phần tử đang được focus thông qua:

```js
console.log(document.activeElement);
```

**Focus khác với con trỏ chuột và vị trí cuộn.** Một hộp thoại nhìn thấy ở giữa màn hình không có nghĩa focus tự động nằm đúng nơi. Khi hộp thoại đóng, giao diện có thể cuộn về một vị trí mà focus vẫn không ở đó.

### 1.1. Vòng đời focus của một modal hợp lý

```text
Trang cha
  Focus: nút "Xem hướng dẫn"
              |
              | Mở modal
              v
Hộp thoại đang mở
  Focus: mục được chọn ban đầu trong hộp thoại
              |
              | Tab / Shift+Tab
              v
  Focus di chuyển trong vùng modal
              |
              | Nút Đóng hoặc Esc
              v
Trang cha
  Focus: trở lại nút "Xem hướng dẫn"
```

Đây là **hành vi mong đợi thông thường**, không phải quy tắc “mọi tình huống phải ép focus về cùng một nút”. Nếu hành động trong hộp thoại xóa phần tử khởi phát hoặc chuyển người dùng sang ngữ cảnh làm việc mới, điểm đến hợp lý sau khi đóng có thể khác.

### 1.2. Ba lỗi thường gặp

| Lỗi | Hệ quả |
| --- | --- |
| Hộp thoại mở nhưng focus vẫn ở nội dung nền | Người dùng tiếp tục Tab vào những điều khiển không nên tương tác. |
| Focus ban đầu nhảy đến nút nguy hiểm | Người dùng có thể vô tình xác nhận thao tác phá hủy. |
| Đóng hộp thoại làm focus mất vị trí | Người dùng phải tìm lại nút đã mở hoặc tác vụ đang làm. |

## 2. `<dialog>`: phần tử HTML cho hộp thoại

Ví dụ một hộp thoại:

```html
<dialog id="huong-dan" aria-labelledby="tieu-de-huong-dan">
  <h2 id="tieu-de-huong-dan">Hướng dẫn thực hành</h2>
  <p>Hãy thử dùng bàn phím để đi qua các trường nhập.</p>
  <button type="button">Đóng</button>
</dialog>
```

`<dialog>` biểu diễn một hộp thoại hoặc thành phần tương tác cùng kiểu. Trong HTML nguồn, nếu chưa được mở, nó không xuất hiện như một hộp thoại hoạt động.

Thuộc tính `aria-labelledby` trỏ đến heading nhìn thấy để cung cấp **tên truy cập**. Đây là một lựa chọn phù hợp khi hộp thoại có tiêu đề, và thường tốt hơn việc chỉ đặt tên chung chung là “Hộp thoại”.

### 2.1. Modal và non-modal khác nhau thế nào?

| Thuộc tính | Modal dialog | Non-modal dialog |
| --- | --- | --- |
| Cách mở điển hình | `showModal()` hoặc `command="show-modal"` | `show()` |
| Phần nội dung nền | Trở thành **inert** trong lúc modal hoạt động | Vẫn có thể tương tác |
| Focus khi mở | Trình duyệt thực hiện bước đặt focus ban đầu trong modal | Có quy tắc focus tương ứng, nhưng không có khóa tương tác nền kiểu modal |
| Điều hướng bàn phím | Focus được quản lý trong ngữ cảnh modal | Có thể chuyển giữa dialog và phần còn lại của trang |
| Dùng khi | Người dùng cần xử lý/đóng một tương tác trước khi tiếp tục phần còn lại | Công cụ phụ hoặc cửa sổ thông tin không ngăn tác vụ nền |

Đừng dùng modal cho mọi thông báo nhỏ. Một đoạn chú giải bình thường, bảng trợ giúp luôn hiện hoặc nội dung chỉ cần mở rộng có thể phù hợp hơn với `<details>` hoặc một phần HTML trong trang.

### 2.2. `open` không đồng nghĩa `showModal()`

```html
<dialog open>
  <p>Hộp thoại được hiển thị theo chế độ không modal.</p>
</dialog>
```

Có thuộc tính `open` nghĩa là hộp thoại đang ở trạng thái hiển thị, nhưng **không tự tạo modal**. Việc chỉ thêm/xóa `open` không thay thế đầy đủ các bước quản lý modal, top layer và focus của `showModal()`.

Không nên điều khiển modal chỉ bằng:

```js
dialog.setAttribute("open", "");
```

Hãy dùng API hoặc lệnh khai báo đúng mục đích.

### 2.3. Modal không chỉ là một hộp được tô nền

Khi gọi `showModal()`, trình duyệt đưa hộp thoại vào **top layer** và làm những phần còn lại của tài liệu trở nên **inert** đối với tương tác. CSS có thể dùng `dialog::backdrop` để trình bày nền phía sau.

```css
dialog::backdrop {
  background: rgb(0 0 0 / 0.55);
}
```

Lớp nền mờ chỉ hỗ trợ nhận biết hình ảnh; bản chất modal nằm ở **cơ chế tương tác và khả năng tiếp cận**, không phải việc CSS có vẽ một hình chữ nhật hay không.

## 3. Mở hộp thoại theo cách khai báo

HTML hiện đại cho phép nút gửi lệnh tới phần tử được xác định bằng ID.

```html
<button
  type="button"
  commandfor="hop-thoai"
  command="show-modal"
>
  Mở hướng dẫn
</button>

<dialog id="hop-thoai" aria-labelledby="ten-hop-thoai">
  <h2 id="ten-hop-thoai">Hướng dẫn</h2>
  <p>Nội dung của hộp thoại.</p>

  <button
    type="button"
    commandfor="hop-thoai"
    command="close"
    autofocus
  >
    Đóng
  </button>
</dialog>
```

Trong trình duyệt hỗ trợ **Invoker Commands API**:

- `commandfor="hop-thoai"` chỉ tới `id` của phần tử được điều khiển.
- `command="show-modal"` yêu cầu mở `<dialog>` theo chế độ modal.
- Nút trong hộp thoại dùng `command="close"` để đóng.
- `autofocus` giúp chỉ định nút **Đóng** là vị trí focus ban đầu ở ví dụ ngắn này.
- Khi đóng modal, trình duyệt thường khôi phục focus về nút **Mở hướng dẫn**.

**Điểm đáng chú ý:** Không cần viết `onclick` hoặc một hàm `showModal()` tùy chỉnh chỉ để có thao tác mở/đóng cơ bản trong những trình duyệt hỗ trợ lệnh khai báo.

### 3.1. Mối liên hệ giữa `commandfor` và `id`

```text
button[commandfor="hop-thoai"]
          |
          v
dialog[id="hop-thoai"]
```

Giá trị `commandfor` là **ID trực tiếp**, không phải URL fragment có dấu `#`.

```html
<!-- Đúng -->
<button type="button" commandfor="hop-thoai" command="show-modal">
  Mở
</button>

<!-- Sai kỳ vọng: không dùng # trong commandfor -->
<button type="button" commandfor="#hop-thoai" command="show-modal">
  Mở
</button>
```

Không dùng trùng ID cho nhiều dialog trên cùng trang. Nếu đặt sai ID, nút sẽ không điều khiển đúng hộp thoại.

### 3.2. Vì sao ghi rõ `type="button"`?

Trong `<form>`, nút `<button>` không khai báo `type` có thể tham gia hành vi submit. Một nút chỉ dùng để mở/đóng hộp thoại **không nên** vô tình gửi biểu mẫu.

```html
<form action="/luu" method="post">
  <button
    type="button"
    commandfor="xac-nhan"
    command="show-modal"
  >
    Xem thông tin xác nhận
  </button>
</form>
```

Các lệnh `command` có quy tắc riêng liên quan điều khiển và submitter. Để mã dễ hiểu, **chủ động dùng `type="button"`** cho nút ra lệnh, đặc biệt khi nó nằm trong hoặc có liên quan đến biểu mẫu.

### 3.3. Giới hạn hỗ trợ cần được kiểm tra

`<dialog>` và các API `showModal()`/`close()` được hỗ trợ rộng hơn so với cặp thuộc tính **`command`/`commandfor`**, vốn là tính năng HTML được triển khai sau. Vì vậy, không thể mặc định mọi trình duyệt cũ đều mở được dialog chỉ bằng lệnh khai báo.

Khi hỗ trợ trình duyệt cũ là một yêu cầu thực tế, bạn có thể:

- Cung cấp nội dung thay thế trong HTML ngay trên trang hoặc một đường liên kết thật.
- Nâng cấp bằng JavaScript `dialog.showModal()` và `dialog.close()` khi lệnh khai báo chưa được hỗ trợ nhưng API dialog có sẵn.
- Kiểm thử trên các trình duyệt mục tiêu và ghi rõ phạm vi hỗ trợ thay vì đưa ra một danh sách phiên bản bất biến.

**Không thể tạo sự tương thích tuyệt đối chỉ bằng cú pháp hợp lệ.** Hãy thiết kế đường tiếp cận nội dung khi API mới vắng mặt.

## 4. Cách chọn focus ban đầu

Không có một phần tử luôn đúng cho mọi hộp thoại. Quyết định phụ thuộc **nội dung và hành động người dùng cần thực hiện trước**.

### 4.1. Hộp thoại ngắn chỉ có một thao tác

```html
<dialog id="thong-bao" aria-labelledby="tieu-de-thong-bao">
  <h2 id="tieu-de-thong-bao">Đã hoàn tất</h2>
  <p>Các mục trong bài học đã được đánh dấu hoàn thành.</p>

  <button type="button" autofocus>
    Đã hiểu
  </button>
</dialog>
```

Khi nội dung ngắn, người dùng chủ yếu cần xác nhận rồi đóng, focus ban đầu tại nút **Đã hiểu** có thể phù hợp. Đoạn minh họa chỉ nói về **vị trí focus**; để đóng thật, cần thêm lệnh hoặc cơ chế đóng như phần sau.

### 4.2. Hộp thoại có biểu mẫu: focus trường cần nhập

```html
<dialog id="doi-ten" aria-labelledby="tieu-de-doi-ten">
  <h2 id="tieu-de-doi-ten">Đổi tên mục</h2>

  <form method="dialog">
    <label for="ten-moi">Tên mới</label>
    <input
      id="ten-moi"
      name="tenMoi"
      type="text"
      autofocus
    >

    <button type="submit" value="huy">Hủy</button>
    <button type="submit" value="dong-y">Xác nhận</button>
  </form>
</dialog>
```

`autofocus` trên ô **Tên mới** cho biết đây là bước nhập liệu đầu tiên. Tuy nhiên, trong ví dụ `method="dialog"` chỉ đóng hộp thoại và đặt `returnValue`; nó **không tự lưu tên mới lên máy chủ**. Phần xử lý xác nhận thực sự cần logic ứng dụng hoặc một luồng submit khác.

Nếu biểu mẫu có nhiều trường và thông tin hướng dẫn quan trọng ở đầu, có thể cần focus vào một phần nội dung tĩnh trước thay vì luôn vào input đầu tiên.

### 4.3. Hành động phá hủy: ưu tiên thao tác an toàn

Một hộp thoại xác nhận xóa có hai nút:

```html
<dialog id="xac-nhan-xoa" aria-labelledby="tieu-de-xoa">
  <h2 id="tieu-de-xoa">Xóa tài liệu?</h2>
  <p>Thao tác này không thể hoàn tác trong ví dụ nghiệp vụ.</p>

  <button
    type="button"
    commandfor="xac-nhan-xoa"
    command="close"
    value="huy"
    autofocus
  >
    Giữ tài liệu
  </button>

  <button
    type="button"
    commandfor="xac-nhan-xoa"
    command="close"
    value="xoa"
  >
    Xác nhận xóa
  </button>
</dialog>
```

Focus ban đầu ở **Giữ tài liệu** giúp giảm nguy cơ người dùng vô tình kích hoạt hành động nguy hiểm. Bản thân việc đóng hộp thoại với `value="xoa"` **không xóa tệp**; ứng dụng phải xử lý xác nhận và xác minh quyền một cách riêng biệt.

Không tự động đặt focus vào nút **Xóa** chỉ vì nó nổi bật trên giao diện.

### 4.4. Hộp thoại dài: có thể focus nội dung tĩnh đầu tiên

Khi hộp thoại chứa nhiều đoạn, danh sách hoặc bảng, focus ngay nút cuối có thể khiến phần đầu nội dung không được đọc hoặc bị cuộn khỏi vùng nhìn. Có thể đặt `tabindex="-1"` trên một heading/nội dung tĩnh bên trong rồi focus nó.

```html
<dialog id="dieu-khoan" aria-labelledby="ten-dieu-khoan">
  <h2 id="ten-dieu-khoan" tabindex="-1" autofocus>
    Điều khoản sử dụng bản thử
  </h2>

  <p>Đây là phần mô tả phạm vi xử lý dữ liệu...</p>
  <ul>
    <li>Chỉ sử dụng dữ liệu thử nghiệm.</li>
    <li>Không đưa mật khẩu vào biểu mẫu minh họa.</li>
  </ul>

  <button
    type="button"
    commandfor="dieu-khoan"
    command="close"
  >
    Đóng
  </button>
</dialog>
```

Vì heading có `tabindex="-1"`, nó có thể nhận focus theo yêu cầu mà không bị thêm vào vòng Tab thông thường. `autofocus` hướng việc đặt focus ban đầu vào heading khi modal được mở, trong môi trường có hỗ trợ phù hợp.

**Không đặt `tabindex` lên chính phần tử `<dialog>`** như một mẹo chung. Với nội dung tĩnh dài, đặt focus lên **một phần tử bên trong** như heading hoặc đoạn mở đầu và kiểm tra cách trình đọc màn hình công bố cấu trúc.

### 4.5. Không đặt `autofocus` tràn lan

Nếu nhiều phần tử có `autofocus`, ý định ưu tiên không rõ và có thể sinh hành vi khó đoán. Hãy chọn **một điểm focus ban đầu** phù hợp cho mỗi hộp thoại, hoặc dựa trên hành vi mặc định của trình duyệt sau khi kiểm thử.

Bảng gợi ý:

| Loại hộp thoại | Focus ban đầu nên cân nhắc |
| --- | --- |
| Thông báo ngắn, một nút | Nút Đã hiểu/Đóng |
| Nhập dữ liệu đơn giản | Trường nhập đầu tiên cần thao tác |
| Xác nhận thao tác nguy hiểm | Nút Hủy/Giữ/Không thực hiện |
| Nội dung dài, nhiều cấu trúc | Heading hoặc đoạn đầu có `tabindex="-1"` |
| Có lỗi nhập liệu trong hộp thoại | Trường cần sửa hoặc tóm tắt lỗi theo thiết kế và kiểm thử |

## 5. Điều gì xảy ra khi modal mở?

Khi modal được mở đúng cách:

1. Trình duyệt đưa `<dialog>` lên **top layer**.
2. Nội dung bên ngoài trở nên **inert** đối với tương tác trong lúc modal đang hoạt động.
3. Trình duyệt tìm vị trí focus ban đầu theo thuật toán và `autofocus` nếu có.
4. Người dùng dùng `Tab`/`Shift+Tab` để di chuyển giữa các điều khiển focus được trong modal.
5. Yêu cầu đóng hợp lệ kết thúc modal, cho phép tương tác với trang cha trở lại.

### 5.1. Modal không cần một thư viện “focus trap” tùy biến chỉ để khóa nền

Với modal `<dialog>` gốc mở bằng `showModal()`, trình duyệt quản lý hành vi modal và vùng nội dung nền. Bạn thường **không cần tự đặt** `aria-hidden="true"` lên toàn bộ tài liệu, hoặc tự chặn hàng trăm phần tử focus bằng JavaScript.

Việc tự chồng thêm một bộ focus trap thiếu chính xác lên cơ chế native có thể gây xung đột, nhất là khi có nhiều modal hoặc thay đổi DOM.

### 5.2. Non-modal không có cùng kỳ vọng

```js
dialog.show();
```

Lệnh này mở một **hộp thoại không modal**. Nội dung nền không bị inert; người dùng có thể tương tác với các phần khác của trang.

Do đó, không thể dùng quy tắc “focus luôn nằm trong hộp thoại” cho mọi `<dialog>` bất kể cách mở. Khi người dùng cần tương tác đồng thời giữa dialog và trang cha, hãy chọn non-modal và thiết kế hành vi focus riêng phù hợp.

## 6. Những cách đóng hộp thoại

Có nhiều cách đóng, nhưng **không phải cách nào cũng phát cùng chuỗi sự kiện**.

### 6.1. Đóng bằng lệnh khai báo `command="close"`

```html
<button
  type="button"
  commandfor="hop-thoai"
  command="close"
>
  Đóng hộp thoại
</button>
```

Đây là cơ chế đóng trực tiếp, tương đương về mục đích với `dialog.close()` trong điều kiện tương ứng. Nút nên có **tên hành động rõ ràng**, không chỉ dùng ký hiệu `×` mà không có nhãn truy cập.

### 6.2. Yêu cầu đóng bằng `command="request-close"`

```html
<button
  type="button"
  commandfor="hop-thoai"
  command="request-close"
>
  Yêu cầu đóng
</button>
```

`request-close` gửi **yêu cầu đóng**. Hộp thoại có thể phát sự kiện `cancel` trước; nếu logic hợp lệ gọi `preventDefault()` trên một sự kiện có thể hủy, hộp thoại sẽ **không đóng**.

Điều này khác `close`, vốn thực hiện đóng trực tiếp. `request-close` phù hợp hơn nếu ứng dụng có **dữ liệu chưa lưu** và cần hỏi thêm trước khi bỏ dữ liệu.

### 6.3. Đóng bằng `<form method="dialog">`

```html
<dialog id="lua-chon" aria-labelledby="ten-lua-chon">
  <form method="dialog">
    <h2 id="ten-lua-chon">Chọn phương án</h2>

    <button type="submit" value="huy" autofocus>
      Hủy
    </button>

    <button type="submit" value="dong-y">
      Đồng ý
    </button>
  </form>
</dialog>
```

Khi một nút submit trong form kiểu `dialog` được kích hoạt theo cơ chế tương ứng:

- Hộp thoại có thể được đóng.
- `dialog.returnValue` có thể nhận `value` của nút submit được kích hoạt.
- Biểu mẫu **không được gửi như một POST/GET thông thường** tới máy chủ chỉ vì người dùng nhấn Đồng ý.

Cách này hữu ích để thu một quyết định cục bộ. Nếu cần cập nhật dữ liệu thật, ứng dụng vẫn phải xử lý xác nhận và gửi yêu cầu phù hợp.

**Tránh lồng `<form>` vào một `<form>` khác:** HTML không cho phép nested forms theo cách này. Nếu dialog nằm trong một luồng nhập liệu lớn, đặt nó ở vị trí phù hợp ngoài form cha hoặc thiết kế nút/`formmethod` rõ ràng.

### 6.4. Đóng bằng JavaScript

```js
const dialog = document.querySelector("#hop-thoai");

dialog.close();
```

Hoặc chỉ định giá trị trả về:

```js
dialog.close("da-hieu");
```

`.close()` kết thúc hộp thoại; nó **không tự lưu** dữ liệu form và không tự gửi một request. Trong trường hợp thông thường, trình duyệt cũng thực hiện quy trình khôi phục focus liên quan.

### 6.5. Đóng bằng `Escape` và yêu cầu từ nền tảng

Modal thường có thể nhận yêu cầu đóng từ người dùng, chẳng hạn `Escape` trên máy tính hoặc thao tác Back/Dismiss thích hợp trên thiết bị di động. Yêu cầu đóng này có thể tạo sự kiện `cancel`.

Đừng giả định người dùng **phải nhấp chuột** vào nút Đóng mới thoát được. Nhưng cũng không nên chỉ dựa vào `Escape`: hãy có **nút Đóng/Hủy nhìn thấy, dùng được bằng bàn phím**.

### 6.6. Nhấp ra ngoài không phải lúc nào cũng đóng

Modal `<dialog>` mặc định **không có nghĩa là nhấp vào vùng backdrop luôn đóng hộp thoại**. Thuộc tính mới hơn `closedby` có thể điều chỉnh các kiểu hành vi đóng:

```html
<dialog id="tro-giup" closedby="any">
  ...
</dialog>
```

Các giá trị thường gặp:

| `closedby` | Ý nghĩa khái quát |
| --- | --- |
| `any` | Có thể cho phép light dismiss (nhấp/chạm ngoài), yêu cầu đóng của nền tảng và cơ chế đóng do tác giả cung cấp. |
| `closerequest` | Cho phép yêu cầu đóng của nền tảng và cơ chế tác giả; không bật light dismiss chỉ vì thuộc tính này. |
| `none` | Chỉ cho đóng bằng cơ chế do tác giả cung cấp theo quy tắc tương ứng. |

`closedby` là tính năng mới có **độ hỗ trợ không đồng đều** giữa trình duyệt và phiên bản. Không thiết kế hành vi quan trọng mà phụ thuộc hoàn toàn vào light dismiss; luôn giữ nút Đóng và kiểm thử trên môi trường mục tiêu.

## 7. `cancel`, `close` và `returnValue`

Ba khái niệm này không tương đương nhau.

### 7.1. Bảng sự kiện

| Cơ chế | Có thể có sự kiện `cancel` trước? | Có sự kiện `close` khi đóng thành công? |
| --- | --- | --- |
| Người dùng nhấn `Escape` ở modal | Thường có | Có, nếu yêu cầu không bị ngăn |
| `dialog.requestClose()` | Có | Có, nếu không bị ngăn |
| `command="request-close"` | Có | Có, nếu không bị ngăn |
| `dialog.close()` | Không dùng bước yêu cầu đóng kiểu `cancel` | Có |
| `command="close"` | Không dùng bước yêu cầu đóng kiểu `cancel` | Có |
| `<form method="dialog">` kích hoạt đóng | Không phải luồng yêu cầu đóng bằng `cancel` mặc định | Có |

Chi tiết sự kiện có thể bị ảnh hưởng bởi phiên bản trình duyệt, cách kích hoạt và cấu hình `closedby`. Để quan sát chính xác, dùng DevTools với những cách đóng mà ứng dụng thực sự cung cấp.

### 7.2. Lắng nghe `cancel`

```js
const dialog = document.querySelector("#hop-thoai");

dialog.addEventListener("cancel", (event) => {
  console.log("Có yêu cầu đóng.");

  // Nếu ứng dụng có thay đổi chưa lưu và việc ngăn được cho phép:
  // event.preventDefault();
});
```

Sự kiện `cancel` liên quan **yêu cầu đóng**. Khả năng hủy nó có thể phụ thuộc loại yêu cầu và điều kiện của nền tảng. Với tình huống `requestClose()` do script gọi, sự kiện được thiết kế để có thể bị ngăn. Không nên tuyên bố mọi thao tác `Escape` trong mọi môi trường luôn hủy được theo cách giống nhau.

**Không ngăn `Escape` vô điều kiện.** Nếu cần cảnh báo dữ liệu chưa lưu, cung cấp một cách thoát rõ ràng, tránh khiến người dùng mắc kẹt trong hộp thoại.

### 7.3. Lắng nghe `close`

```js
dialog.addEventListener("close", () => {
  console.log("Hộp thoại đã đóng.");
});
```

`close` báo rằng hộp thoại đã đóng. Nó không phải sự kiện được thiết kế để gọi `preventDefault()` nhằm ngăn việc đóng sau khi sự kiện đã phát.

Nếu cần **chặn** thao tác đóng vì một điều kiện có thể giải thích, hãy thiết kế theo cơ chế **yêu cầu đóng/cancel** hoặc kiểm tra điều kiện **trước khi gọi `.close()`**, thay vì cố ngăn sự kiện `close`.

### 7.4. `returnValue` giúp phân biệt nút nào đã kích hoạt đóng

```html
<dialog id="xac-nhan" aria-labelledby="tieu-de-xac-nhan">
  <h2 id="tieu-de-xac-nhan">Tiếp tục?</h2>

  <form method="dialog">
    <button type="submit" value="huy" autofocus>Hủy</button>
    <button type="submit" value="dong-y">Đồng ý</button>
  </form>
</dialog>
```

Trong script:

```js
const dialog = document.querySelector("#xac-nhan");

dialog.addEventListener("close", () => {
  console.log("Kết quả:", dialog.returnValue);
});
```

Khi người dùng nhấn **Đồng ý** theo cơ chế form dialog, `returnValue` thường là `dong-y`; khi nhấn **Hủy**, nó thường là `huy`.

**Lưu ý trạng thái cũ:** Đóng bằng `Escape` hoặc một đường khác có thể không đặt một giá trị mới theo ý định ứng dụng; nếu hộp thoại đã mở/đóng nhiều lần, `returnValue` có thể giữ giá trị cũ. Khi cần phân tích quyết định của **từng lượt mở**, hãy đặt lại trước lúc mở:

```js
dialog.returnValue = "";
dialog.showModal();
```

Trong code sản phẩm, chỉ coi `dong-y` là xác nhận khi hành vi và dữ liệu đã được kiểm tra; không suy ra `returnValue` không rỗng nghĩa là người dùng vừa đồng ý ở lần hiện tại.

### 7.5. `requestClose()` khác `.close()`

```js
dialog.requestClose();
```

`requestClose()` đi qua luồng **yêu cầu đóng** và có thể phát `cancel` trước khi đóng. `.close()` đóng trực tiếp.

`requestClose()` là API được hỗ trợ trên các trình duyệt mới hơn, không có ở một số môi trường cũ. Có thể kiểm tra:

```js
if (typeof dialog.requestClose === "function") {
  dialog.requestClose();
} else {
  dialog.close();
}
```

**Cảnh báo về fallback:** `.close()` không kích hoạt cùng cơ chế `cancel`; nếu ứng dụng cần bảo vệ dữ liệu chưa lưu, fallback đơn giản trên **không giữ nguyên** logic chặn đóng. Khi tính năng đó quan trọng, hãy triển khai kiểm tra điều kiện một cách tường minh thay vì dựa vào hai API như thể hoàn toàn tương đương.

## 8. Trả focus về nơi đã mở hộp thoại

### 8.1. Hành vi mặc định cần ưu tiên

Khi một modal `<dialog>` được mở và đóng qua cơ chế chuẩn, trình duyệt thông thường **tự khôi phục focus về phần tử trước khi mở**, thường là nút đã kích hoạt hộp thoại.

```html
<button type="button" commandfor="tro-giup" command="show-modal">
  Xem trợ giúp
</button>

<dialog id="tro-giup" aria-labelledby="ten-tro-giup">
  <h2 id="ten-tro-giup">Trợ giúp</h2>
  <p>Hướng dẫn ngắn về thao tác trên trang.</p>

  <button
    type="button"
    commandfor="tro-giup"
    command="close"
    autofocus
  >
    Đóng
  </button>
</dialog>
```

Kỳ vọng khi dùng bàn phím:

1. `Tab` đến nút **Xem trợ giúp**.
2. `Enter` mở dialog; focus đến **Đóng** theo `autofocus`.
3. `Enter` đóng dialog.
4. Focus quay về **Xem trợ giúp**.
5. Nhấn `Tab` tiếp sẽ đi đến phần tử kế tiếp của trang cha theo thứ tự hợp lý.

**Không cần tự thêm** `openButton.focus()` trong mọi listener `close`: trình duyệt vốn có quy trình khôi phục focus. Chèn lệnh focus thủ công vô điều kiện có thể gây giật focus, đặc biệt khi ứng dụng có nhiều dialog hoặc hành động đóng đồng thời điều hướng sang chỗ khác.

### 8.2. “Nơi khởi phát” có thể là nút hoặc liên kết nào?

Trong ví dụ khai báo, nơi khởi phát thường chính là **nút có `command="show-modal"`**. Trong ví dụ JS, nó thường là phần tử đang có focus khi gọi `dialog.showModal()`.

Không nên suy ra nơi khởi phát bằng cách chọn đại một nút cùng tên trong DOM; hãy dùng quan hệ invoker thực tế hoặc lưu tham chiếu đúng khi ứng dụng có luồng mở đặc biệt.

### 8.3. Khi không thể trả focus về nút cũ

Có những ngoại lệ thực sự:

- Nút khởi phát **đã bị xóa** khỏi DOM sau khi một thao tác được xác nhận.
- Nút khởi phát trở thành `disabled` hoặc `hidden`.
- Hành động trong dialog tạo **một mục mới** và tác vụ hợp lý tiếp theo là làm việc với mục đó.
- Ứng dụng chuyển sang một trang mới hoặc thay cả khu vực nội dung.

Trong các trường hợp này, không nên cố focus phần tử đã mất. Hãy chọn một **điểm đến mới hợp lý**: heading xác nhận, mục mới được tạo hoặc vùng thông báo kết quả.

Ví dụ mô tả một tác vụ xóa:

```text
Trước:
  Nút "Xóa mục A" → mở dialog

Sau xác nhận:
  Mục A bị xóa khỏi DOM
  Nút "Xóa mục A" không còn tồn tại

Điểm đến hợp lý:
  Heading danh sách còn lại
  hoặc thông báo "Đã xóa mục A"
```

Đây là **điều kiện ngoại lệ**, không phải lý do để luôn tự can thiệp vào focus restoration của `<dialog>`.

### 8.4. Mẫu dự phòng khi invoker thật sự không còn

Trong một ứng dụng có thay đổi DOM, ta có thể kiểm tra phần tử cần focus khi thao tác hoàn tất:

```js
const headingDanhSach = document.querySelector("#tieu-de-danh-sach");

// Sau khi dữ liệu và DOM đã thực sự được cập nhật:
if (headingDanhSach?.isConnected) {
  headingDanhSach.focus();
}
```

Heading cần có `tabindex="-1"` nếu không nhận focus tự nhiên:

```html
<h2 id="tieu-de-danh-sach" tabindex="-1">
  Danh sách còn lại
</h2>
```

Chỉ áp dụng khi tác vụ đã chuyển sang một ngữ cảnh mới hoặc invoker không còn. Đừng đặt lệnh `headingDanhSach.focus()` vào mọi sự kiện `close` bất kể vì sao đóng, vì người dùng nhấn **Hủy** thường mong trở lại nút khởi phát cũ.

## 9. So sánh `<dialog>`, `<details>` và popover

Ba cơ chế đều có thể hiển thị nội dung theo yêu cầu, nhưng mục đích khác nhau.

| Cơ chế | Mục đích phổ biến | Focus/đóng |
| --- | --- | --- |
| `<dialog>` mở bằng `showModal()` | Tác vụ cần xử lý trong một hộp thoại tạm thời | Trình duyệt quản lý modal, focus ban đầu và khôi phục focus |
| `<dialog>` mở bằng `show()` | Hộp thoại không modal, người dùng vẫn có thể tương tác với nền | Không có cùng khóa tương tác nền như modal |
| `<details><summary>` | Mở rộng nội dung **ngay trong luồng tài liệu** | Không chuyển thành modal; trạng thái mở/đóng gắn với details |
| Phần tử có `popover` | Nội dung nổi theo Popover API | Có cơ chế light dismiss/focus riêng, không mặc định là modal dialog |

### 9.1. Khi chỉ cần hiện một câu giải thích

Không cần modal để hiển thị một phần ghi chú:

```html
<details>
  <summary>Vì sao dùng thẻ button?</summary>
  <p>
    Button hỗ trợ kích hoạt bằng bàn phím và có
    ngữ nghĩa hành động rõ ràng.
  </p>
</details>
```

`<details>` có thể dùng khi không cần chuyển người dùng vào một hộp thoại hay khóa nội dung nền. Đây cũng là một phương án **không cần JavaScript** rất hữu ích.

### 9.2. Khi cần xác nhận tác vụ nguy hiểm

Dùng modal phù hợp hơn để ngăn người dùng vô tình tương tác với phần còn lại trong lúc họ đang đưa ra quyết định:

```html
<button
  type="button"
  commandfor="xac-nhan-xoa"
  command="show-modal"
>
  Yêu cầu xóa
</button>
```

Nhưng vẫn cần đảm bảo tên dialog, nút Hủy, focus ban đầu an toàn và một luồng xử lý nghiệp vụ có xác minh. Chỉ đưa hành động xóa vào một modal **không thay thế** phân quyền phía máy chủ.

## 10. Ví dụ HTML hoàn chỉnh: modal khai báo có phương án thay thế

Lưu tài liệu sau thành `focus-dialog.html` rồi mở trong trình duyệt. Không cần máy chủ hoặc tài nguyên ngoài để đọc nội dung.

Ví dụ có:

- Nút mở dùng `commandfor`/`command="show-modal"`.
- Dialog có tên truy cập qua heading.
- `autofocus` trên nút **Đóng**.
- Nút đóng bằng `command="close"`.
- Nội dung hướng dẫn tương đương đặt trong trang dưới dạng `<details>` để **vẫn đọc được** nếu dialog không hoạt động.
- Một đoạn JavaScript nhỏ làm **fallback** cho trình duyệt có `showModal()` nhưng chưa hỗ trợ Invoker Commands.
- Một thông báo kết quả đóng không thay thế cho quy trình khôi phục focus native.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Focus và đóng hộp thoại HTML</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 46rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    button, a {
      font: inherit;
    }

    button {
      padding: 0.6rem 1rem;
    }

    button:focus-visible, a:focus-visible,
    summary:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    dialog {
      max-width: min(90vw, 32rem);
      border: 1px solid #666;
      border-radius: 0.5rem;
      padding: 1.25rem;
    }

    dialog::backdrop {
      background: rgb(0 0 0 / 0.55);
    }

    details {
      margin: 1rem 0;
    }
  </style>
</head>
<body>
  <main>
    <h1>Thử focus của hộp thoại</h1>

    <p>
      Dùng Tab để đến nút Mở hướng dẫn, nhấn Enter.
      Khi dialog mở, quan sát focus trên nút Đóng;
      sau khi đóng, kiểm tra focus trở lại nút Mở.
    </p>

    <button
      id="nut-mo"
      type="button"
      commandfor="hop-thoai-huong-dan"
      command="show-modal"
    >
      Mở hướng dẫn
    </button>

    <p>
      Nếu hộp thoại không mở trên trình duyệt của bạn,
      <a href="#huong-dan-trong-trang">đọc nội dung trong trang</a>.
    </p>

    <details id="huong-dan-trong-trang">
      <summary>Hướng dẫn bằng văn bản trong trang</summary>
      <p>
        Bước 1: dùng Tab hoặc Shift+Tab để di chuyển.
      </p>
      <p>
        Bước 2: dùng Enter/Space để kích hoạt nút.
      </p>
      <p>
        Bước 3: khi modal đóng, tìm lại focus ở nơi mở.
      </p>
    </details>

    <p id="thong-bao" role="status"></p>

    <p>
      <a href="#cuoi-trang">Liên kết kế tiếp để thử Tab sau khi đóng</a>.
    </p>

    <p id="cuoi-trang">Kết thúc phần thực hành.</p>
  </main>

  <dialog
    id="hop-thoai-huong-dan"
    aria-labelledby="ten-hop-thoai"
    aria-describedby="mo-ta-hop-thoai"
  >
    <h2 id="ten-hop-thoai">Hướng dẫn bàn phím</h2>

    <p id="mo-ta-hop-thoai">
      Đây là hộp thoại ngắn, có nút đóng an toàn.
    </p>

    <ol>
      <li>Quan sát phần tử đang có focus.</li>
      <li>Dùng Tab/Shift+Tab trong modal.</li>
      <li>Nhấn Đóng hoặc thử Escape.</li>
      <li>Kiểm tra focus quay về nút đã mở.</li>
    </ol>

    <button
      id="nut-dong"
      type="button"
      commandfor="hop-thoai-huong-dan"
      command="close"
      autofocus
    >
      Đã hiểu, đóng
    </button>
  </dialog>

  <script>
    const dialog = document.querySelector("#hop-thoai-huong-dan");
    const nutMo = document.querySelector("#nut-mo");
    const nutDong = document.querySelector("#nut-dong");
    const thongBao = document.querySelector("#thong-bao");

    const hoTroInvoker =
      "command" in HTMLButtonElement.prototype &&
      "commandForElement" in HTMLButtonElement.prototype;

    // Nếu không hỗ trợ command/commandfor nhưng có showModal/close,
    // nâng cấp hai nút bằng API dialog có hỗ trợ rộng hơn.
    if (!hoTroInvoker &&
        typeof dialog.showModal === "function" &&
        typeof dialog.close === "function") {
      nutMo.addEventListener("click", () => {
        if (!dialog.open) {
          dialog.showModal();
        }
      });

      nutDong.addEventListener("click", () => {
        dialog.close();
      });
    }

    // Không có API để mở modal: ẩn nút không thể thực hiện tác vụ;
    // liên kết tới nội dung trong trang vẫn hoạt động.
    if (!hoTroInvoker &&
        typeof dialog.showModal !== "function") {
      nutMo.hidden = true;
    }

    dialog.addEventListener("close", () => {
      thongBao.textContent = "Hộp thoại đã đóng.";
      // Không gọi nutMo.focus() vô điều kiện:
      // trình duyệt thường tự trả focus về nơi đã mở modal.
    });
  </script>
</body>
</html>
```

### 10.1. Điều gì hoạt động **không cần JavaScript**?

Trong trình duyệt hỗ trợ **Invoker Commands**, hai nút khai báo có thể mở/đóng modal dù JavaScript bị tắt. Trong trình duyệt cũ không hỗ trợ lệnh khai báo, nút có thể không mở được khi script bị tắt, **nhưng** liên kết và `<details>` vẫn cung cấp nội dung hướng dẫn.

Đây là sự phân biệt quan trọng: một tính năng **khai báo** không đồng nghĩa được hỗ trợ ở **mọi phiên bản trình duyệt**. Progressive enhancement cần một đường dùng nội dung cơ bản mà không bị khóa bởi tính năng mới.

### 10.2. Vì sao ví dụ chọn `autofocus` tại nút Đóng?

Đây là hộp thoại ngắn và người dùng chỉ cần đọc hướng dẫn rồi đóng. Vì vậy, focus vào **Đã hiểu, đóng** là một điểm khởi đầu hợp lý.

Với hộp thoại chứa nhiều đoạn dài, biểu mẫu nhập liệu hoặc hành động nguy hiểm, có thể cần chọn điểm focus khác như đã giải thích ở mục 4.

### 10.3. Vì sao vẫn có `<details>`?

`<details>` không phải hộp thoại dự phòng có đầy đủ hành vi modal, nhưng nó bảo đảm **nội dung chính vẫn được đọc trên trang**. Nếu nút `command` không hoạt động, người dùng vẫn có thể theo liên kết đến phần hướng dẫn và mở phần đó.

Do đó ví dụ không hứa hẹn “modal chạy trên mọi trình duyệt”, mà bảo đảm **thông tin không bị mất khi modal không thể mở**.

### 10.4. Vì sao không gọi `.focus()` trong `close` listener?

Modal native có hành vi khôi phục focus. Gọi `nutMo.focus()` ngay trong mọi sự kiện `close` có thể đánh cắp focus của một tiến trình khác hoặc làm người dùng bị nhảy ngược khi họ vừa hoàn thành một hành động tạo nội dung mới.

Nếu kiểm thử thấy invoker vẫn tồn tại và focus được khôi phục đúng, **để trình duyệt xử lý** là lựa chọn đơn giản và ổn định.

### 10.5. Vì sao `role="status"` không thay thế thông tin focus?

`role="status"` có thể giúp công bố rằng hộp thoại đã đóng, nhưng nó **không di chuyển focus** và không thay vai trò của focus restoration. Người dùng vẫn cần có điểm bàn phím hợp lý sau khi modal biến mất.

## 11. Ví dụ xác nhận: giữ focus ở hành động an toàn

Một hộp thoại hỏi có muốn **bỏ chỉnh sửa** không nên focus ngay nút **Bỏ thay đổi**.

```html
<button
  type="button"
  commandfor="bo-chinh-sua"
  command="show-modal"
>
  Yêu cầu hủy chỉnh sửa
</button>

<dialog id="bo-chinh-sua" aria-labelledby="ten-bo-chinh-sua">
  <h2 id="ten-bo-chinh-sua">Bỏ các thay đổi chưa lưu?</h2>

  <p>
    Nếu tiếp tục, nội dung đang nhập có thể bị mất.
    Hãy chọn Giữ chỉnh sửa nếu chưa chắc chắn.
  </p>

  <button
    type="button"
    commandfor="bo-chinh-sua"
    command="close"
    value="giu"
    autofocus
  >
    Giữ chỉnh sửa
  </button>

  <button
    type="button"
    commandfor="bo-chinh-sua"
    command="close"
    value="bo"
  >
    Bỏ thay đổi
  </button>
</dialog>
```

Đây là **giao diện hỏi lựa chọn**, chưa có logic xóa giá trị input. Nếu muốn thực sự bỏ thay đổi, code ứng dụng phải xử lý quyết định `bo` và dữ liệu hiện tại một cách có chủ đích.

Nếu chọn **Giữ chỉnh sửa**, hộp thoại đóng, người dùng thường trở lại nút đã mở và tiếp tục công việc. Nếu chọn **Bỏ thay đổi** và ứng dụng chuyển tới trang khác, điểm focus cũ có thể không còn liên quan; khi đó việc định hướng sau điều hướng quan trọng hơn ép focus vào nút đã biến mất.

### 11.1. Kiểm tra giá trị trả về

```js
const dialog = document.querySelector("#bo-chinh-sua");

dialog.addEventListener("close", () => {
  const ketQua = dialog.returnValue;

  if (ketQua === "bo") {
    console.log("Người dùng chọn bỏ thay đổi.");
  }

  if (ketQua === "giu") {
    console.log("Người dùng chọn giữ chỉnh sửa.");
  }

  dialog.returnValue = "";
});
```

Đặt `returnValue=""` sau khi xử lý giúp hạn chế việc dùng nhầm kết quả cũ ở lần mở sau. Với các đường đóng như `Escape`, **đừng mặc định** có một kết quả `giu` hay `bo` nếu không được xác định rõ.

Trong sản phẩm, cần tách hành động **hỏi quyết định**, **đóng dialog** và **xóa dữ liệu**. Đặc biệt, không tự xóa dữ liệu khi người dùng nhấn Escape hoặc chỉ đóng hộp thoại.

## 12. Kiểm thử bằng bàn phím theo một kịch bản có thể lặp lại

### 12.1. Dữ liệu và môi trường thử

Dùng file `focus-dialog.html` ở mục 10. Kiểm thử ít nhất:

- Trình duyệt desktop hiện đại có hỗ trợ Invoker Commands.
- Trình duyệt khác hoặc phiên bản cần hỗ trợ; nếu thiếu `command`, kiểm tra JS fallback.
- Chế độ không JavaScript.
- Màn hình hẹp và mức phóng to lớn.
- Một tổ hợp trình duyệt và trình đọc màn hình mục tiêu.

Không đánh giá chỉ bằng hình ảnh hộp thoại. Cần ghi lại **phần tử nhận focus**, khả năng đóng và vị trí sau khi đóng.

### 12.2. Ma trận kiểm thử

| Mã | Hành động | Kỳ vọng |
| --- | --- | --- |
| F-01 | `Tab` tới “Mở hướng dẫn” | Focus thấy rõ trên nút. |
| F-02 | `Enter` ở nút mở | Modal xuất hiện; focus chuyển vào bên trong, tại nút Đóng theo `autofocus`. |
| F-03 | `Tab` trong modal | Không Tab vào liên kết/điều khiển nền trong khi modal đang hoạt động. |
| F-04 | `Shift+Tab` trong modal | Focus vẫn thuộc ngữ cảnh modal; không lùi về trang nền. |
| F-05 | `Enter`/`Space` ở nút Đóng | Hộp thoại đóng và focus thường trở lại nút mở. |
| F-06 | Mở lại rồi nhấn `Escape` | Modal đóng theo cơ chế yêu cầu đóng nếu không bị ngăn; focus quay về nơi hợp lý. |
| F-07 | Sau khi đóng, nhấn `Tab` | Đi tiếp theo trật tự focus của trang cha. |
| F-08 | Dùng chuột mở, bàn phím đóng | Focus được đặt hữu ích, không mất trong phần tử đã bị ẩn. |
| F-09 | Tắt JavaScript, dùng trình duyệt hỗ trợ command | Nút khai báo vẫn có thể mở/đóng modal. |
| F-10 | Tắt JavaScript trên môi trường không hỗ trợ command | Liên kết và `<details>` vẫn cho đọc nội dung. |
| F-11 | Phóng to, cuộn, thay đổi kích thước | Heading, nút Đóng và nội dung không bị che hoặc cắt khó dùng. |
| F-12 | Trình đọc màn hình | Tên dialog, nội dung, nút Đóng và vị trí trở về được công bố hợp lý. |

### 12.3. Trình tự kiểm thử chi tiết

**Bước A — Mở bằng bàn phím**

1. Tải trang.
2. Dùng `Tab` tới nút “Mở hướng dẫn”.
3. Nhấn `Enter`.
4. Quan sát vị trí focus và tên dialog được công bố.

Nếu không xuất hiện hoặc focus không vào modal, kiểm tra hỗ trợ `commandfor` và nhánh fallback; đừng kết luận ngay đó là lỗi CSS.

**Bước B — Duyệt khi modal đang mở**

1. Khi modal mở, nhấn `Tab`.
2. Nhấn `Shift+Tab`.
3. Thử kích hoạt một phần tử nền bằng bàn phím mà không đóng modal.

Kỳ vọng nội dung nền **không nhận tương tác bình thường** trong modal; nếu focus vào nền, kiểm tra có mở đúng bằng `showModal()` thay vì chỉ đặt `open` hay không.

**Bước C — Đóng qua nút**

1. Focus nút “Đã hiểu, đóng”.
2. Nhấn `Enter`.
3. Quan sát modal biến mất.
4. Xác nhận focus trở lại nút “Mở hướng dẫn” hoặc điểm hợp lý trong ngoại lệ thực tế.

**Bước D — Đóng qua yêu cầu của nền tảng**

1. Mở lại modal.
2. Nhấn `Escape` trên desktop.
3. Kiểm tra modal đóng, focus trở lại.
4. Nếu ứng dụng có logic ngăn đóng, xác nhận người dùng vẫn có đường thoát rõ.

**Bước E — Không JavaScript**

1. Tắt JavaScript, tải lại trang.
2. Thử nút khai báo trên trình duyệt hỗ trợ.
3. Nếu nút không hoạt động, dùng liên kết đọc hướng dẫn trong trang.
4. Xác nhận nội dung vẫn có thể tiếp cận bằng bàn phím.

## 13. Quan sát focus và trạng thái dialog trong DevTools

### 13.1. Xác định phần tử đang có focus

Trong Console:

```js
console.log(document.activeElement);
```

Khi modal mở và nút Đóng được autofocus, kết quả thường là phần tử:

```html
<button id="nut-dong" ...>
```

Sau khi đóng, kết quả thường là:

```html
<button id="nut-mo" ...>
```

Nếu kết quả khác, xem xét vị trí mở, cách đóng, trình duyệt và các script khác đang chạy. Đừng vội thêm nhiều `.focus()` liên tiếp để “chữa” nếu chưa xác định nguyên nhân.

### 13.2. Quan sát `dialog.open`

```js
const dialog = document.querySelector("#hop-thoai-huong-dan");

console.log(dialog.open);
```

- `true`: dialog đang ở trạng thái mở.
- `false`: dialog đang đóng.

**`dialog.open === true` chưa đủ để kết luận đang mở theo chế độ modal**, vì `show()` hoặc thuộc tính `open` có thể tạo trạng thái non-modal. Muốn xác minh modal, quan sát thao tác mở và việc nội dung nền inert/focus không thoát khỏi modal.

### 13.3. Theo dõi sự kiện đóng

Chạy trước khi thử đóng:

```js
const dialog = document.querySelector("#hop-thoai-huong-dan");

dialog.addEventListener("cancel", () => {
  console.log("Có yêu cầu đóng (cancel).");
});

dialog.addEventListener("close", () => {
  console.log("Đã đóng (close).");
});
```

Thử lần lượt:

- Đóng bằng nút có `command="close"`.
- Mở lại rồi nhấn `Escape`.
- Thử `dialog.close()` từ Console.
- Nếu trình duyệt hỗ trợ, thử `dialog.requestClose()`.

So sánh thứ tự sự kiện, nhưng đừng dựa vào một lần chạy để suy ra hành vi giống nhau ở mọi trình duyệt. Đặc biệt, `cancel` không phải sự kiện chắc chắn xảy ra khi **đóng trực tiếp**.

### 13.4. Kiểm tra tên truy cập

Trong tab Accessibility của DevTools (nếu có), quan sát:

- Vai trò dialog.
- Tên từ `aria-labelledby="ten-hop-thoai"`.
- Nội dung mô tả ngắn từ `aria-describedby`, nếu phù hợp.
- Nút Đóng có tên đọc được.
- Trạng thái modal/khả năng tương tác của nội dung nền.

Không nhất thiết cần thêm `role="dialog"` hoặc `aria-modal="true"` vào `<dialog>` mở bằng `showModal()`: phần tử native đã cung cấp ngữ nghĩa modal theo cơ chế trình duyệt. Thêm ARIA thủ công không tự sửa lỗi mở modal bằng cách sai.

### 13.5. Kiểm tra phần tử khởi phát còn tồn tại không

Khi một tác vụ làm thay đổi DOM:

```js
const nutMo = document.querySelector("#nut-mo");

console.log(nutMo?.isConnected);
console.log(nutMo?.disabled);
console.log(nutMo?.hidden);
```

Nếu `isConnected` là `false`, nút đã bị tháo khỏi cây DOM đang kết nối; không nên cố buộc focus trở về nút đó. Nếu bị `disabled` hoặc ẩn, cần quyết định điểm focus mới theo luồng ứng dụng.

## 14. Tình huống nâng cao và những điều dễ nhầm

### 14.1. Nút nằm trong form

```html
<form action="/gui" method="post">
  <input name="ghiChu">

  <button
    type="button"
    commandfor="tro-giup"
    command="show-modal"
  >
    Xem trợ giúp
  </button>

  <button type="submit">Gửi</button>
</form>
```

Nút Xem trợ giúp không được làm form gửi dữ liệu. Nút Gửi mới là submitter. Tránh dựa vào kiểu mặc định của button khi có lệnh điều khiển.

### 14.2. Nội dung dialog có nhiều đoạn dài

Nếu chỉ focus nút cuối, phần đầu có thể khó đọc. Dùng một heading hoặc đoạn đầu có `tabindex="-1"` để làm vị trí focus ban đầu như mục 4.4, và không gắn `aria-describedby` vào **toàn bộ nội dung dài** chỉ để trình đọc màn hình đọc tất cả thành một khối không có cấu trúc.

### 14.3. Người dùng đang nhập dữ liệu chưa lưu

Nếu đóng dialog làm mất dữ liệu, cần thiết kế **luồng xác nhận rõ ràng**. `request-close`/`cancel` có thể là một phần cơ chế, nhưng cũng cần đường thoát dễ hiểu, không khóa người dùng vĩnh viễn và xử lý trạng thái lưu/khôi phục.

Không chỉ gắn `cancel.preventDefault()` vô điều kiện vì “không muốn người dùng nhấn Escape”; điều đó gây trải nghiệm khó tiếp cận.

### 14.4. `returnValue` không phải bằng chứng phân quyền

Một chuỗi như `dialog.returnValue === "xoa"` chỉ phản ánh lựa chọn giao diện theo một cơ chế đóng. Nó **không chứng minh** người dùng có quyền xóa dữ liệu trên máy chủ. Khi tác vụ nguy hiểm, phía máy chủ vẫn phải xác thực, kiểm tra quyền và xử lý kết quả thật.

### 14.5. Đóng xong không nhất thiết luôn quay về nút cũ

Khi người dùng chỉ xem trợ giúp hoặc hủy thao tác, quay về invoker thường đúng. Khi họ xác nhận **tạo mục mới**, focus có thể chuyển tới mục vừa được tạo để tiếp tục thao tác. Khi họ xác nhận **xóa mục chứa nút khởi phát**, invoker có thể không còn; cần chọn vị trí hữu ích mới.

Đừng áp dụng một handler `close` ép focus vào nút cũ cho cả ba tình huống.

### 14.6. Tương tác CSS không phải trạng thái focus

Một nút có lớp CSS `.active` không đồng nghĩa đang nhận focus. Một dialog nhìn thấy trên màn hình cũng không đồng nghĩa đã mở theo chế độ modal. Hãy quan sát **`document.activeElement`**, sự kiện và hành vi bàn phím thật.

## 15. Các lỗi thường gặp

| Cách làm | Vì sao không ổn | Cách sửa |
| --- | --- | --- |
| Dùng `<div>` làm modal nhưng không quản lý focus/nền | Người dùng vẫn Tab vào nền; thiếu ngữ nghĩa. | Ưu tiên `<dialog>` mở bằng `showModal()` khi cần modal. |
| Chỉ thêm `open` để giả lập modal | Không tạo cơ chế modal đầy đủ. | Dùng `showModal()` hoặc `command="show-modal"`. |
| Dùng `commandfor="#hop-thoai"` | Không phải ID trực tiếp. | Dùng `commandfor="hop-thoai"`. |
| Quên ID mục tiêu hoặc dùng ID trùng | Nút điều khiển sai/không điều khiển. | Dùng ID duy nhất và khớp chính xác. |
| Nút điều khiển trong form không có `type` rõ ràng | Có thể tạo hành vi submit ngoài ý định hoặc không hoạt động. | Dùng `type="button"` cho lệnh mở/đóng. |
| Hộp thoại không có heading hoặc tên | Người dùng công nghệ hỗ trợ khó biết mục đích. | Dùng heading và `aria-labelledby`. |
| Focus ban đầu nằm trên nút phá hủy | Dễ kích hoạt nhầm thao tác nguy hiểm. | Focus nút Hủy/Giữ. |
| Focus ở nút cuối của dialog dài | Phần đầu nội dung bị bỏ qua hoặc cuộn mất. | Focus heading/đoạn đầu phù hợp. |
| Đặt `tabindex` lên `<dialog>` như giải pháp chung | Không đúng mẫu khuyến nghị cho phần tử dialog. | Nếu cần, đặt `tabindex="-1"` trên nội dung tĩnh bên trong. |
| Không có nút Đóng và chỉ dựa vào backdrop | Không bảo đảm light dismiss hoặc hỗ trợ bàn phím. | Cung cấp nút đóng có tên. |
| Nghĩ nhấp backdrop luôn đóng | Mặc định không phải lúc nào cũng vậy. | Hiểu `closedby`, kiểm thử và giữ đường đóng tường minh. |
| Coi `close` và `request-close` giống hệt | Khác đường `cancel` và khả năng ngăn đóng. | Chọn đúng theo nhu cầu nghiệp vụ. |
| Cố ngăn `close` event sau khi dialog đã đóng | Không phải cơ chế hủy đóng. | Kiểm tra trước khi đóng hoặc dùng luồng yêu cầu đóng. |
| Coi `form method="dialog"` là submit máy chủ | Thực tế cơ chế này dùng để đóng và lấy lựa chọn. | Thực hiện lưu/gửi bằng một luồng riêng. |
| Đọc `returnValue` của lần trước như kết quả hiện tại | Có thể xử lý sai khi nhấn Escape. | Reset kết quả theo lượt mở/đóng. |
| Gọi `.focus()` trong mọi listener `close` | Có thể đánh cắp focus khi ngữ cảnh đã đổi. | Tin cơ chế native; chỉ can thiệp cho ngoại lệ. |
| Focus vào invoker đã xóa khỏi DOM | Focus không có điểm đến hữu ích. | Chọn heading/mục mới/tiến trình kế tiếp. |
| Chỉ thử bằng chuột | Không phát hiện lỗi vòng Tab và focus khôi phục. | Kiểm thử chỉ dùng bàn phím và công nghệ hỗ trợ. |
| Tính năng command chưa hỗ trợ mà không có dự phòng | Nút mở có thể không hoạt động. | Có liên kết/nội dung trong trang và JS fallback khi thích hợp. |
| Tắt Escape không có cách thoát khác | Người dùng bị mắc kẹt. | Cung cấp đường thoát rõ ràng và dễ tiếp cận. |

## 16. Bài tập thực hành

Các tình huống dưới đây dùng dữ liệu giả định. Hãy hoàn thành trước khi xem phần đáp án.

### Bài 1 — Chọn vị trí focus ban đầu

Với từng trường hợp, hãy chọn vị trí focus ban đầu phù hợp và giải thích:

1. Hộp thoại ngắn chỉ báo hoàn thành, một nút **Đã hiểu**.
2. Hộp thoại nhập một tên mới, có input và hai nút **Hủy/Xác nhận**.
3. Hộp thoại hỏi có muốn **xóa vĩnh viễn** một tài liệu không.
4. Hộp thoại chứa điều khoản dài với nhiều đoạn và danh sách.

### Bài 2 — Sửa nút khai báo

Đoạn sau có ít nhất ba vấn đề:

```html
<form action="/luu" method="post">
  <button commandfor="#tro-giup" command="show-modal">
    Trợ giúp
  </button>
</form>

<dialog id="tro-giup">
  <p>Nội dung trợ giúp.</p>
  <span onclick="dong()">Đóng</span>
</dialog>
```

Hãy sửa cú pháp lệnh, loại nút, tên truy cập và cách đóng bằng nút thật.

### Bài 3 — Dự đoán focus

Ban đầu focus ở nút “Mở hướng dẫn”. Hộp thoại ngắn có nút **Đóng** mang `autofocus`. Người dùng:

1. Nhấn Enter ở nút mở.
2. Nhấn Enter khi modal đã mở.
3. Nhấn Tab.

Hãy mô tả focus mong đợi sau mỗi thao tác và khi nào cần làm khác nếu invoker bị xóa.

### Bài 4 — `cancel` và `close`

Giả sử dialog đang mở bằng `showModal()`. Hãy dự đoán cơ chế sự kiện khi:

1. Gọi `dialog.close()`.
2. Gọi `dialog.requestClose()` trên trình duyệt hỗ trợ.
3. Nhấn `Escape` trên desktop trong điều kiện cho phép.
4. Nhấn một nút có `command="close"`.

Giải thích tại sao không thể đặt logic “ngăn đóng do dữ liệu chưa lưu” chỉ trong listener `close`.

### Bài 5 — `returnValue` từ hai nút

Viết một `<dialog>` có heading, `<form method="dialog">` với hai nút **Hủy** (`value="huy"`) và **Đồng ý** (`value="dong-y"`). Đặt `autofocus` trên Hủy. Viết JS lắng nghe `close` và in `dialog.returnValue`.

Nêu sự khác biệt giữa “đóng với kết quả đồng ý” và “thực sự gửi dữ liệu lên máy chủ”.

### Bài 6 — Trình duyệt không hỗ trợ `commandfor`

Một trang có nút `command="show-modal"` và `<dialog>`. Trên trình duyệt cũ, nút không mở được.

Hãy đề xuất **hai phương án dự phòng**: một không cần JavaScript và một dùng JavaScript khi có `showModal()`.

### Bài 7 — Điểm khởi phát đã biến mất

Người dùng nhấn **Xóa mục A**, modal hỏi xác nhận. Sau khi thực hiện xóa, cả hàng dữ liệu chứa nút mở bị loại khỏi DOM.

1. Có nên gọi `nutXoaCu.focus()` trong mọi tình huống không?
2. Focus nên đến đâu sau khi xóa thành công?
3. Nếu người dùng nhấn Hủy, focus nên ở đâu?
4. Nếu có lỗi máy chủ, cần giữ trạng thái và thông báo ra sao?

### Bài 8 — Kiểm thử bàn phím và tiếp cận

Lập một danh sách kiểm thử ít nhất **sáu thao tác** gồm:

- Mở bằng Enter.
- Kiểm tra focus ban đầu.
- Tab/Shift+Tab trong modal.
- Đóng qua nút.
- Đóng bằng Escape.
- Trả focus đúng nơi mở.
- Kiểm tra môi trường không hỗ trợ `commandfor`.
- Trình đọc màn hình công bố tên dialog.

Nêu kết quả mong đợi cho từng thao tác.

---

## 17. Đáp án tự đối chiếu

### Đáp án bài 1

1. Nút **Đã hiểu**, vì dialog ngắn và thao tác chủ yếu là đóng.
2. **Input tên mới**, nếu đó là hành động chính đầu tiên và không có nội dung quan trọng cần đọc trước.
3. Nút an toàn **Hủy/Giữ**, tránh mặc định đưa focus vào nút Xóa.
4. **Heading hoặc nội dung đầu** có `tabindex="-1"`, có thể dùng `autofocus` theo cấu trúc phù hợp; giữ phần đầu trong vùng đọc.

### Đáp án bài 2

Một cách sửa:

```html
<form action="/luu" method="post">
  <button
    type="button"
    commandfor="tro-giup"
    command="show-modal"
  >
    Trợ giúp
  </button>
</form>

<dialog id="tro-giup" aria-labelledby="ten-tro-giup">
  <h2 id="ten-tro-giup">Trợ giúp</h2>
  <p>Nội dung trợ giúp.</p>

  <button
    type="button"
    commandfor="tro-giup"
    command="close"
    autofocus
  >
    Đóng
  </button>
</dialog>
```

Các sửa đổi: `commandfor` không có dấu `#`; nút mở có `type="button"` để không gửi form; dialog có tên từ heading; dùng nút Đóng thật; `autofocus` đặt điểm bắt đầu hợp lý.

### Đáp án bài 3

1. Sau Enter ở nút mở, focus chuyển vào dialog, thường đến nút Đóng có `autofocus`.
2. Sau Enter ở nút Đóng, dialog đóng và focus thường trở về nút **Mở hướng dẫn**.
3. `Tab` sau đó chuyển theo thứ tự của trang cha, không quay vào nội dung dialog đã đóng.

Nếu nút mở đã bị xóa/ẩn/vô hiệu hóa do tác vụ, chọn một phần tử còn tồn tại và có ý nghĩa như heading danh sách hoặc mục mới. Không ép focus vào invoker không còn hữu dụng.

### Đáp án bài 4

1. `.close()` đóng trực tiếp và phát `close`, không thực hiện bước `cancel` của yêu cầu đóng.
2. `.requestClose()` phát yêu cầu có `cancel`; nếu không bị ngăn, dialog đóng và phát `close`.
3. `Escape` có thể kích hoạt `cancel`, sau đó `close` nếu không bị ngăn; khả năng can thiệp phụ thuộc điều kiện nền tảng.
4. `command="close"` đóng trực tiếp, về ý định giống `.close()`.

Không thể dùng `close` event để “ngăn” một thao tác đã hoàn tất. Cần kiểm tra điều kiện trước khi đóng hoặc chọn cơ chế yêu cầu đóng và can thiệp hợp lệ ở `cancel`.

### Đáp án bài 5

```html
<dialog id="xac-nhan" aria-labelledby="ten-xac-nhan">
  <form method="dialog">
    <h2 id="ten-xac-nhan">Xác nhận tiếp tục?</h2>

    <button type="submit" value="huy" autofocus>Hủy</button>
    <button type="submit" value="dong-y">Đồng ý</button>
  </form>
</dialog>
```

```js
const dialog = document.querySelector("#xac-nhan");

dialog.addEventListener("close", () => {
  console.log(dialog.returnValue);
  dialog.returnValue = "";
});
```

`method="dialog"` tạo cơ chế đóng và lấy kết quả, không tự gửi POST/GET đến máy chủ. Nếu người dùng đồng ý thực hiện thao tác, ứng dụng vẫn phải xác thực và xử lý yêu cầu riêng.

### Đáp án bài 6

Hai phương án:

- **Không JavaScript:** Cho nội dung tương đương trong `<details>` hoặc một section HTML có liên kết thật để đọc.
- **Có JavaScript:** Nếu không hỗ trợ `command`/`commandfor` nhưng có `HTMLDialogElement.showModal()`, đăng ký handler `click` trên nút mở để gọi `.showModal()` và handler trên nút Đóng để gọi `.close()`.

Ví dụ ý tưởng:

```js
if (!("commandForElement" in HTMLButtonElement.prototype)) {
  const dialog = document.querySelector("#tro-giup");
  const nutMo = document.querySelector("#nut-mo");
  const nutDong = document.querySelector("#nut-dong");

  if (typeof dialog.showModal === "function") {
    nutMo.addEventListener("click", () => dialog.showModal());
    nutDong.addEventListener("click", () => dialog.close());
  }
}
```

Không gọi `.showModal()` hai lần cho cùng một lần kích hoạt trong trình duyệt vốn đã xử lý lệnh declarative. Kiểm thử tính năng thay vì chỉ dựa vào tên trình duyệt.

### Đáp án bài 7

1. **Không.** `nutXoaCu` có thể đã bị xóa khỏi DOM; ép focus vào nó không hữu ích.
2. Sau xóa thành công, focus có thể chuyển tới **heading danh sách còn lại**, mục kế bên hoặc thông báo kết quả theo thiết kế.
3. Khi Hủy, thông thường focus trở về nút **Xóa mục A** vì không có thay đổi ngữ cảnh.
4. Nếu máy chủ lỗi, không tuyên bố xóa thành công. Giữ hoặc khôi phục giao diện nhất quán, hiển thị thông báo lỗi rõ ràng và chọn focus phù hợp để người dùng sửa/thử lại.

### Đáp án bài 8

Một kịch bản mẫu:

1. `Tab` đến nút mở: thấy focus rõ.
2. `Enter` mở modal: hộp thoại xuất hiện, có tên từ heading.
3. Kiểm tra focus ban đầu: tại phần tử có `autofocus` đúng mục đích.
4. `Tab`/`Shift+Tab`: focus không đi vào nội dung nền trong khi modal hoạt động.
5. Kích hoạt nút Đóng: modal đóng và focus trở về invoker nếu còn.
6. Mở lại, nhấn `Escape`: modal đóng theo cơ chế yêu cầu đóng nếu không bị ngăn.
7. Thử không JS và môi trường thiếu `commandfor`: nội dung vẫn đọc được qua đường dự phòng.
8. Dùng trình đọc màn hình: tên dialog, nội dung quan trọng, nút đóng và vị trí sau khi đóng được nhận biết đúng.

## 18. Checklist trước khi triển khai

1. **Có thật sự cần modal không?** Nếu chỉ là ghi chú, cân nhắc `<details>` hoặc nội dung trong trang.
2. **Dialog có tên truy cập rõ chưa?** Ưu tiên heading thật và `aria-labelledby`.
3. **Đã mở đúng kiểu chưa?** Modal dùng `showModal()` hoặc `command="show-modal"`, không chỉ thêm `open`.
4. **`commandfor` có khớp `id` không?** Dùng ID trực tiếp, không dấu `#`.
5. **Nút điều khiển có loại rõ ràng không?** Dùng `type="button"` cho mở/đóng, tránh gửi form ngoài ý định.
6. **Focus ban đầu có phù hợp nhiệm vụ không?** Trường đầu cho nhập liệu, Hủy cho tác vụ nguy hiểm, heading cho nội dung dài.
7. **Có cơ chế đóng nhìn thấy được không?** Nút Đóng/Hủy dùng được bằng bàn phím, không chỉ dựa vào nhấp bên ngoài.
8. **Đã phân biệt `close` với `request-close` chưa?** Lựa chọn luồng sự kiện phù hợp khi cần kiểm tra thay đổi chưa lưu.
9. **`returnValue` có thể bị giữ từ lần mở trước không?** Reset theo lượt xử lý nếu ứng dụng dựa vào nó.
10. **Khi đóng, focus về đâu?** Tin cơ chế native cho trường hợp bình thường; chỉ chọn điểm focus khác khi ngữ cảnh thực sự thay đổi.
11. **Có vô tình tạo focus trap kép không?** Tránh tự chồng cơ chế khóa focus không cần thiết lên modal native.
12. **Đã thử Tab/Shift+Tab/Enter/Space/Escape chưa?** Không chỉ thử chuột.
13. **Có dùng công nghệ hỗ trợ để kiểm thử không?** Xác minh tên dialog, nội dung và điểm focus.
14. **Mức hỗ trợ API mới có phù hợp không?** Có phương án đọc nội dung hoặc fallback khi `commandfor` không hoạt động.
15. **Khi CSS/JS lỗi thì thông tin chính có còn không?** Tránh để chỉ còn một nút không làm gì.
16. **Nếu tác vụ làm thay đổi dữ liệu, đã có kiểm tra máy chủ chưa?** `dialog.returnValue` không thay xác thực/phân quyền.

## 19. Tài liệu tham khảo

- [MDN – `<dialog>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog): modal/non-modal, `showModal`, `autofocus`, đóng và các cơ chế khai báo.
- [MDN – `<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): `command`, `commandfor`, `show-modal`, `close` và `request-close`.
- [MDN – Invoker Commands API](https://developer.mozilla.org/en-US/docs/Web/API/Invoker_Commands_API): điều khiển thành phần bằng thuộc tính khai báo.
- [MDN – `HTMLDialogElement.requestClose()`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDialogElement/requestClose): khác biệt giữa yêu cầu đóng và đóng trực tiếp.
- [WHATWG HTML Living Standard – Interactive elements](https://html.spec.whatwg.org/multipage/interactive-elements.html): các thuật toán của `<dialog>` và cách tương tác.
- [WAI-ARIA APG – Modal Dialog Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): hướng dẫn chọn focus ban đầu, dùng bàn phím và trả focus sau khi đóng.

Các API mới như `commandfor`, `requestClose()` hoặc `closedby` có thể có phạm vi hỗ trợ khác nhau giữa các phiên bản trình duyệt. Hãy kiểm thử trên môi trường mục tiêu và giữ nội dung cơ bản có thể truy cập được.

**Ghi nhớ cốt lõi:** Một hộp thoại HTML tốt không chỉ cần **mở ra được**. Nó phải **đặt focus ban đầu đúng chỗ**, **có cách đóng bằng bàn phím**, và **trả focus về vị trí người dùng có thể tiếp tục công việc**. Dùng `<dialog>` cùng lệnh khai báo và cơ chế focus native giúp giảm mã tự quản lý, nhưng vẫn cần kiểm thử điều kiện khác trình duyệt, hộp thoại có dữ liệu chưa lưu và trường hợp phần tử khởi phát không còn tồn tại.
