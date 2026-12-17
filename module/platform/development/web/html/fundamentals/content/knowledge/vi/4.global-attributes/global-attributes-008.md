# `inert` và việc tạm loại một vùng khỏi tương tác

Một trang HTML thường có nhiều vùng hoạt động cùng lúc: biểu mẫu chỉnh sửa, nút điều hướng, nội dung phía sau hộp thoại, bảng điều khiển hoặc khu vực đang cập nhật dữ liệu. Đôi khi giao diện cần **giữ một vùng hiển thị nhưng tạm thời ngăn người dùng tương tác với các phần tử bên trong**. Thuộc tính toàn cục `inert` được HTML thiết kế cho trường hợp này.

Ví dụ ngắn:

```html
<section inert>
  <h2>Thông tin đang được xử lý</h2>
  <p>Nội dung vẫn có thể xuất hiện trên màn hình.</p>
  <button type="button">Chỉnh sửa</button>
  <a href="/chi-tiet">Xem chi tiết</a>
</section>
```

Khi `section` có `inert`, trình duyệt coi **toàn bộ vùng và các phần tử con thuộc phạm vi ảnh hưởng** là không tương tác: người dùng không thể lấy tiêu điểm vào nút hay liên kết trong vùng bằng cách thông thường, không kích hoạt chúng bằng thao tác người dùng và công nghệ hỗ trợ thường không trình bày vùng đó như nội dung có thể truy cập.

Bài học này thuộc chương **Thuộc tính toàn cục** của mô-đun **WEB_HTML**. Việc sử dụng `inert` đúng cách hỗ trợ xây dựng tài liệu HTML có ngữ nghĩa và dễ tiếp cận, đồng thời kiểm soát vùng tương tác bằng khả năng gốc của trình duyệt thay vì dựa hoàn toàn vào CSS hoặc các đoạn mã xử lý sự kiện.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `inert` là thuộc tính gì và những khả năng tương tác nào bị ảnh hưởng.
- Nhận biết tác động của `inert` đến **chuột, bàn phím, tiêu điểm, lựa chọn văn bản, tìm kiếm trong trang và cây trợ năng**.
- Sử dụng đúng cú pháp boolean trong HTML và bật/tắt `inert` bằng DOM.
- Chọn `inert`, `disabled`, `hidden`, `aria-hidden` hoặc CSS theo mục đích thực tế.
- Tổ chức thông báo trạng thái và quản lý tiêu điểm khi một vùng chuyển sang hoặc thoát khỏi trạng thái inert.
- Hiểu tại sao hộp thoại modal `<dialog>` có quy tắc đặc biệt và khi nào không nên tự làm cả trang thành inert.

## 2. `inert` là thuộc tính toàn cục boolean

`inert` là **thuộc tính toàn cục** của HTML, nghĩa là có thể đặt trên các phần tử HTML để đánh dấu một vùng không hoạt động theo cơ chế inert. `inert` cũng là **thuộc tính boolean**: sự **có mặt** của thuộc tính biểu thị trạng thái bật; thiếu thuộc tính biểu thị không bật bằng khai báo đó.

```html
<!-- Bật: vùng không tương tác -->
<div inert>
  <button type="button">Không thể bấm bằng tương tác thông thường</button>
</div>

<!-- Bật: tương đương cách viết ngắn -->
<div inert="">
  <button type="button">Cũng không thể bấm</button>
</div>

<!-- Không bật: không có thuộc tính inert -->
<div>
  <button type="button">Có thể bấm</button>
</div>
```

Cảnh báo cú pháp quan trọng:

```html
<!-- SAI KỲ VỌNG: vẫn bật inert vì thuộc tính có mặt -->
<div inert="false">Vùng này vẫn inert.</div>

<!-- ĐÚNG: bỏ thuộc tính nếu muốn vùng hoạt động -->
<div>Vùng này hoạt động theo các quy tắc tương tác thông thường.</div>
```

Tương tự những thuộc tính boolean như `disabled` hoặc `required`, chuỗi `"false"` **không có chức năng tắt** `inert`.

## 3. Điều gì xảy ra khi một vùng trở thành inert?

Một phần tử có `inert` và các **hậu duệ theo cây phẳng (flat tree descendants)** của nó được xử lý như những phần tử inert. Nói đơn giản, đa số nội dung nằm bên trong vùng được đánh dấu đều chịu hiệu lực, kể cả khi nội dung có nhiều cấp lồng nhau. Cách diễn đạt “cây phẳng” quan trọng với các thành phần web sử dụng Shadow DOM hoặc slot vì phạm vi thực tế không chỉ dựa vào cách thụt lề trong mã HTML.

Những hệ quả chính:

| Khả năng | Khi vùng có `inert` |
| --- | --- |
| Bấm nút hoặc kích hoạt liên kết bằng thao tác người dùng | Trình duyệt ngăn các thao tác nhấp/kích hoạt thông thường nhắm vào nội dung inert. |
| Điều hướng bằng phím `Tab` | Các phần tử trong vùng không trở thành điểm dừng lấy tiêu điểm thông thường. |
| Lấy tiêu điểm | Phần tử trong vùng không được lấy tiêu điểm, kể cả bằng lệnh lập trình lấy tiêu điểm trong những trường hợp thường gặp. |
| Nhập, chỉnh sửa văn bản | Người dùng không thể chỉnh sửa nội dung trong vùng, kể cả vùng `contenteditable`. |
| Chọn văn bản | Người dùng không thể lựa chọn văn bản trong nội dung inert theo cách thông thường. |
| Tìm kiếm nội dung trong trang | Nội dung inert thường bị bỏ qua bởi chức năng tìm kiếm trong trang của trình duyệt. |
| Công nghệ hỗ trợ | Nội dung inert bị loại khỏi cây trợ năng để không xuất hiện như một vùng tương tác/đọc thông thường. |
| Hiển thị | `inert` **không tự ẩn vùng bằng CSS**; nội dung có thể vẫn được vẽ ra. |

Ví dụ:

```html
<div id="vung-nhap" inert>
  <h2>Chỉnh sửa hồ sơ</h2>

  <label for="ten">Họ tên</label>
  <input id="ten" name="ten" value="An">

  <p contenteditable="true">Đoạn ghi chú có thể chỉnh sửa khi vùng hoạt động.</p>

  <a href="/ho-so">Xem hồ sơ</a>
</div>

<p>Trạng thái: Đang tạm khóa vùng chỉnh sửa.</p>
```

Trong ví dụ, ô nhập, đoạn chỉnh sửa và liên kết đều nằm trong phạm vi `inert`. Người dùng không thể tương tác với chúng dù từng phần tử bên trong không có thuộc tính `disabled`.

**Điểm cần hiểu chính xác:** `inert` quy định **hành vi tương tác của giao diện**, không phải cơ chế bảo mật, phân quyền hay cách vô hiệu hóa toàn bộ API JavaScript. Chương trình vẫn có thể đọc dữ liệu, thay đổi DOM hoặc gọi hàm xử lý nghiệp vụ. Dữ liệu từ máy khách vẫn cần được xác thực ở máy chủ.

### `inert` không tạo ra phong cách hiển thị mặc định để người dùng tự hiểu

Một vùng inert có thể trông gần như vùng đang hoạt động nếu tác giả không định dạng thêm. Vì vậy, khi người dùng cần hiểu lý do tạm khóa, hãy kèm thông điệp rõ ràng và, nếu phù hợp, phong cách thể hiện trạng thái bị hạn chế.

```html
<style>
  .khu-vuc-tam-khoa[inert] {
    opacity: 0.65;
  }
</style>

<section class="khu-vuc-tam-khoa" inert>
  <h2>Danh sách đang xử lý</h2>
  <button type="button">Thêm mục</button>
</section>

<p role="status">Đang cập nhật danh sách, vui lòng thử lại sau.</p>
```

CSS làm giảm độ đậm của vùng chỉ là **tín hiệu trực quan**. Khả năng ngăn tương tác thực sự do `inert` cung cấp. Thông báo `role="status"` được đặt **ngoài vùng inert**, để người dùng công nghệ hỗ trợ vẫn có thể tiếp cận.

## 4. Phạm vi tác động: phần tử cha và các phần tử con

Xem cấu trúc sau:

```html
<main>
  <h1>Quản lý tài khoản</h1>

  <section id="thong-tin" inert>
    <h2>Thông tin cá nhân</h2>

    <form>
      <label for="so-dien-thoai">Số điện thoại</label>
      <input id="so-dien-thoai" name="soDienThoai" type="tel">

      <button type="submit">Cập nhật</button>
    </form>
  </section>

  <button type="button" id="tro-giup">Trợ giúp</button>
</main>
```

Có thể hình dung như sau:

```text
main
├── h1 (ngoài vùng inert)
├── section#thong-tin [inert]
│   ├── h2 [inert theo vùng]
│   └── form [inert theo vùng]
│       ├── label [inert theo vùng]
│       ├── input [inert theo vùng]
│       └── button [inert theo vùng]
└── button#tro-giup (không chịu inert từ section)
```

Do `inert` đặt trên `section#thong-tin`, nó tác động đến biểu mẫu và nút bên trong. Nút `Trợ giúp` ở ngoài `section` vẫn tương tác được.

### Có thể “mở lại” một phần tử con bằng `inert="false"` không?

**Không.** `inert="false"` vẫn bật inert ngay trên phần tử con. Hơn nữa, một phần tử bình thường không thể thoát khỏi trạng thái inert được áp lên tổ tiên bằng cách đặt `inert` thành giá trị khác.

```html
<section inert>
  <button inert="false">Vẫn không thể tương tác</button>
  <button>Vẫn không thể tương tác</button>
</section>
```

Khi cần một nút tiếp tục hoạt động, hãy bố trí nó **bên ngoài vùng bị khóa**:

```html
<section inert>
  <p>Chi tiết đang tải.</p>
</section>
<button type="button">Hủy thao tác tải</button>
```

Điều này đặc biệt quan trọng với nút `Hủy`, thông báo lỗi hoặc phương án khôi phục: nếu đặt chúng bên trong vùng inert, người dùng có thể không thể tiếp cận để xử lý tình huống.

### Ngoại lệ liên quan đến `<dialog>` modal

Một hộp thoại được mở bằng `dialog.showModal()` có quy tắc đặc biệt: nó có thể **thoát khỏi inertness do phần tử tổ tiên gây ra**. Quy tắc này giúp hộp thoại modal có thể nổi lên trên phần nền bị khóa. Nếu chính phần tử `dialog` được đánh dấu `inert` trực tiếp, nó vẫn có thể bị làm inert.

Không áp dụng ngoại lệ này tùy ý cho `div`, `section` hay một cửa sổ mô phỏng hộp thoại bằng CSS.

## 5. Bật và tắt `inert` bằng JavaScript

Với phần tử HTML hiện đại, thuộc tính DOM `HTMLElement.inert` phản chiếu thuộc tính HTML boolean `inert`. Bạn có thể thay đổi nó trực tiếp:

```html
<section id="bang-dieu-khien">
  <h2>Bảng điều khiển</h2>
  <button type="button">Tải lại dữ liệu</button>
</section>
```

```js
const vung = document.querySelector("#bang-dieu-khien");

// Bật inert: vùng tạm không tương tác.
vung.inert = true;

// Kiểm tra thuộc tính trong DOM.
console.log(vung.hasAttribute("inert")); // true
console.log(vung.inert);                 // true

// Tắt inert: cho phép tương tác trở lại.
vung.inert = false;

console.log(vung.hasAttribute("inert")); // false
console.log(vung.inert);                 // false
```

Có thể dùng các API thao tác thuộc tính:

| API | Ý nghĩa |
| --- | --- |
| `element.inert = true` | Bật inert bằng thuộc tính DOM phản chiếu. |
| `element.inert = false` | Bỏ inert trên chính phần tử đó. |
| `element.setAttribute("inert", "")` | Thêm thuộc tính inert. |
| `element.removeAttribute("inert")` | Xóa thuộc tính inert. |
| `element.hasAttribute("inert")` | Kiểm tra thuộc tính inert có hiện diện trực tiếp trên phần tử không. |
| `element.toggleAttribute("inert", isLocked)` | Thêm hoặc xóa tùy boolean JavaScript `isLocked`. |

Hai cách bật/tắt tương đương trong trường hợp thông thường:

```js
vung.inert = true;
vung.inert = false;

// Hoặc:
vung.setAttribute("inert", "");
vung.removeAttribute("inert");
```

**Sai lầm thường gặp:**

```js
// Sai nếu mục đích là mở lại vùng:
// Chuỗi "false" vẫn tạo ra thuộc tính inert.
vung.setAttribute("inert", "false");

// Đúng:
vung.removeAttribute("inert");

// Hoặc:
vung.inert = false;
```

Một lưu ý khi kiểm tra: `vung.hasAttribute("inert")` chỉ phản ánh thuộc tính **đặt trực tiếp trên `vung`**, không cho biết `vung` có đang chịu inert từ một tổ tiên hay từ cơ chế modal hay không. Vì vậy, một nút có thể không có thuộc tính `inert` mà vẫn không lấy được tiêu điểm khi nó nằm trong vùng inert.

## 6. So sánh `inert` với các cơ chế dễ nhầm lẫn

Nhiều cách xử lý giao diện có vẻ cùng mục đích “tạm vô hiệu hóa”, nhưng tác động thực tế rất khác nhau.

| Cơ chế | Phạm vi tác động chính | Có còn hiển thị? | Khác biệt cần nhớ |
| --- | --- | --- | --- |
| `inert` trên vùng chứa | Ngăn tương tác và loại khỏi cây trợ năng đối với vùng và hậu duệ chịu ảnh hưởng | Có thể có | Phù hợp khi muốn giữ vùng trên màn hình nhưng tạm khóa tương tác. |
| `disabled` trên điều khiển hỗ trợ | Vô hiệu hóa điều khiển biểu mẫu theo ngữ nghĩa của phần tử | Có | Giá trị điều khiển bị disabled không được gửi cùng biểu mẫu. |
| `readonly` trên điều khiển hỗ trợ | Không cho sửa trực tiếp giá trị | Có | Điều khiển thường vẫn có thể lấy tiêu điểm và giá trị vẫn có thể được gửi. |
| `hidden` hoặc CSS `display: none` | Giấu nội dung khỏi luồng hiển thị thông thường | Không theo kiểu thông thường | Dùng khi nội dung không nên xuất hiện; không thay bằng inert nếu muốn ẩn. |
| `aria-hidden="true"` | Ẩn nội dung khỏi cây trợ năng | Có thể có | **Không tự chặn** nhấp chuột hoặc lấy tiêu điểm bằng bàn phím. |
| CSS `pointer-events: none` | Vô hiệu hóa nhắm đích của một số sự kiện con trỏ | Có | **Không ngăn** lấy tiêu điểm bằng bàn phím; chưa đủ để khóa vùng. |
| `tabindex="-1"` | Loại một phần tử khỏi thứ tự Tab tuần tự | Có | Vẫn có thể nhận tiêu điểm theo chương trình; không vô hiệu hóa nhấp chuột. |
| `aria-disabled="true"` | Báo trạng thái vô hiệu hóa cho công nghệ hỗ trợ | Có | **Không tự ngăn** tương tác; tác giả cần triển khai hành vi phù hợp. |

### Ví dụ: CSS một mình không thay được `inert`

```html
<style>
  .khong-nhan-chuot {
    pointer-events: none;
  }
</style>

<div class="khong-nhan-chuot">
  <button type="button">Có thể vẫn được lấy tiêu điểm bằng Tab</button>
</div>
```

CSS `pointer-events: none` hạn chế cách chuột/con trỏ nhắm vào phần tử nhưng **không bảo đảm loại bỏ tương tác bàn phím**. Nếu yêu cầu là khóa cả vùng, `inert` là cơ chế HTML thích hợp hơn.

### Ví dụ: `aria-hidden` không tắt sự kiện

```html
<!-- Không phù hợp: nút vẫn có thể tương tác, dù bị ẩn khỏi cây trợ năng -->
<div aria-hidden="true">
  <button type="button">Mở cài đặt</button>
</div>
```

Người dùng bàn phím vẫn có thể chạm đến nút trong nhiều tình huống, trong khi công nghệ hỗ trợ không biết rõ phần tử đó. Đây là bất nhất nghiêm trọng về khả năng tiếp cận. Nếu mục đích là chặn cả vùng tương tác tạm thời, dùng `inert` trên vùng phù hợp; không mặc định kết hợp `aria-hidden` khi `inert` đã giải quyết mục đích.

### `inert` có giống `disabled` trên biểu mẫu không?

Không. `inert` ngăn người dùng tương tác với vùng, nhưng không mang cùng quy tắc dữ liệu biểu mẫu như `disabled`. Ví dụ, trường nhập vẫn có thể nằm trong dữ liệu `FormData` hoặc được chương trình xử lý ngay cả khi khu vực đang inert.

```html
<form id="don-hang" inert>
  <label for="ma">Mã đơn</label>
  <input id="ma" name="ma" value="D-102">

  <button type="submit">Gửi</button>
</form>
```

```js
const form = document.querySelector("#don-hang");
const duLieu = new FormData(form);

console.log(duLieu.get("ma")); // "D-102"
```

Điều khiển không được tự động đánh dấu `disabled` chỉ vì tổ tiên inert. Bởi vậy, đừng dùng `inert` như cơ chế bảo vệ dữ liệu hoặc thay thế việc kiểm tra quyền thao tác tại máy chủ.

## 7. Trường hợp sử dụng phù hợp: vùng đang lưu dữ liệu

Một tình huống phổ biến là người dùng vừa gửi biểu mẫu, hệ thống đang lưu và muốn ngăn sửa đi sửa lại trong lúc chờ phản hồi.

Mẫu dưới đây được tổ chức theo nguyên tắc:

1. Biểu mẫu HTML có `action` và `method` để vẫn gửi được bằng cơ chế chuẩn khi JavaScript không chạy.
2. Chỉ khi mã JavaScript đang xử lý gửi dữ liệu, vùng biểu mẫu mới tạm chuyển sang inert.
3. Thông báo trạng thái đặt **ngoài biểu mẫu inert**.
4. Khi yêu cầu kết thúc, luôn gỡ inert để người dùng có thể sửa hoặc thử lại.
5. Chuyển tiêu điểm có chủ đích đến vị trí thông báo bên ngoài vùng bị khóa.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cập nhật hồ sơ</title>
  <style>
    form[inert] {
      opacity: 0.65;
    }
  </style>
</head>
<body>
  <main>
    <h1>Cập nhật hồ sơ</h1>

    <form id="ho-so" action="/ho-so" method="post">
      <label for="ho-ten">Họ tên</label>
      <input id="ho-ten" name="hoTen" required>

      <button type="submit">Lưu hồ sơ</button>
    </form>

    <p id="thong-bao" role="status" tabindex="-1"></p>
  </main>

  <script>
    const form = document.querySelector("#ho-so");
    const thongBao = document.querySelector("#thong-bao");

    form.addEventListener("submit", async (event) => {
      event.preventDefault();

      // Lấy dữ liệu trước khi khóa vùng tương tác.
      const duLieu = new FormData(form);

      thongBao.textContent = "Đang lưu hồ sơ...";
      thongBao.focus(); // Điểm nhận tiêu điểm nằm ngoài vùng inert.
      form.inert = true;

      try {
        const ketQua = await fetch(form.action, {
          method: "POST",
          body: duLieu
        });

        if (!ketQua.ok) {
          throw new Error("Không thể lưu hồ sơ");
        }

        thongBao.textContent = "Đã lưu hồ sơ thành công.";
      } catch (error) {
        thongBao.textContent = "Lưu thất bại. Bạn có thể thử lại.";
      } finally {
        form.inert = false; // Khôi phục tương tác dù thành công hay lỗi.
      }
    });
  </script>
</body>
</html>
```

Đây là ví dụ **minh họa phía trình duyệt**: máy chủ cần có điểm nhận `POST /ho-so` và xác thực dữ liệu phù hợp. Khi chưa có JavaScript, biểu mẫu vẫn gửi theo phương thức HTML chuẩn đến URL trong `action`; máy chủ cần trả về phản hồi tương ứng.

Trong ví dụ, thông báo `role="status"` nằm ngoài biểu mẫu để công nghệ hỗ trợ có thể nhận được thay đổi. `tabindex="-1"` cho phép chương trình chuyển tiêu điểm tới thông báo mà không tạo một điểm dừng `Tab` thường xuyên. Ứng dụng thực tế cần cân nhắc vị trí tiêu điểm sau khi lưu: nếu người dùng cần sửa lại, có thể đưa tiêu điểm đến trường liên quan hoặc nút phù hợp sau khi vùng được mở.

**Tình huống cần tránh:** không đặt `inert` sẵn trên toàn bộ biểu mẫu chỉ với hy vọng JavaScript sẽ gỡ nó sau khi tải xong. Nếu JavaScript lỗi hoặc tải quá chậm, người dùng có thể bị khóa khỏi chức năng cốt lõi. Hãy thêm `inert` chỉ trong khoảng thời gian thực sự cần hạn chế tương tác, và có cách khôi phục khi thao tác thất bại.

## 8. Hộp thoại modal: ưu tiên cơ chế của `<dialog>`

Khi mở hộp thoại modal, người dùng thường chỉ nên tương tác với hộp thoại, còn nội dung phía sau tạm không hoạt động. Trình duyệt có cơ chế gốc cho `<dialog>` modal: gọi `showModal()` đưa dialog vào top layer và khiến phần còn lại của tài liệu trở nên inert theo cơ chế modal.

```html
<button type="button" id="mo-hop-thoai">Xóa tài liệu</button>

<dialog id="xac-nhan">
  <h2>Xác nhận xóa</h2>
  <p>Thao tác này không thể hoàn tác.</p>

  <form method="dialog">
    <button value="huy">Hủy</button>
    <button value="dong-y">Tiếp tục</button>
  </form>
</dialog>

<script>
  const hopThoai = document.querySelector("#xac-nhan");
  const nutMo = document.querySelector("#mo-hop-thoai");

  nutMo.addEventListener("click", () => hopThoai.showModal());

  hopThoai.addEventListener("close", () => {
    // Đưa người dùng trở lại nút đã mở hộp thoại khi phù hợp.
    nutMo.focus();
    // Trong ứng dụng thật, xử lý giá trị trả về nếu có xác nhận.
  });
</script>
```

Khi `showModal()` được gọi, trình duyệt quản lý tính modal và hạn chế tương tác với phần nền. Không cần tự đặt `inert` trên từng `header`, `main`, `footer` chỉ để tạo tính modal.

Cần phân biệt:

- `dialog.showModal()` mở hộp thoại **modal**, tạo cơ chế inert cho phần bên ngoài.
- `dialog.show()` mở hộp thoại **không modal**; không mang quy tắc tự khóa phần còn lại của tài liệu.
- Một `div` được tạo kiểu giống hộp thoại không tự được hưởng hành vi modal, quản lý tiêu điểm và ngữ nghĩa của `<dialog>`.
- Ngoại lệ thoát inert do tổ tiên chỉ dành cho dialog **modal** theo quy tắc của HTML; đặt trực tiếp `inert` lên dialog vẫn có thể khiến nó không tương tác.

Mẫu `<dialog>` trên tập trung vào cơ chế modal; nếu hộp thoại điều khiển thao tác xóa thật, chỉ xử lý xóa sau khi xác nhận và thực hiện xác thực/phân quyền phù hợp ở máy chủ.

## 9. Khả năng tiếp cận: khóa vùng nhưng không khóa đường thoát

Thuộc tính `inert` giúp tránh một số lỗi thường thấy khi tác giả tự “vô hiệu hóa” bằng CSS hoặc chỉ gắn `aria-hidden`. Tuy nhiên, cách chọn **phạm vi khóa** và thông báo cho người dùng vẫn rất quan trọng.

### Đặt thông báo bên ngoài vùng inert

```html
<section id="ket-qua" inert>
  <h2>Kết quả tìm kiếm</h2>
  <button type="button">Lọc kết quả</button>
</section>

<p role="status">
  Đang cập nhật kết quả. Các bộ lọc tạm thời không khả dụng.
</p>
```

Nếu đưa thông báo duy nhất vào bên trong vùng inert, người dùng công nghệ hỗ trợ có thể không tiếp cận được thông báo. Cần giữ thông tin trạng thái, cách hủy hoặc cách khôi phục **ngoài vùng bị khóa**.

### Xử lý tiêu điểm khi vùng đang hoạt động chuyển sang inert

Nếu người dùng đang đặt tiêu điểm vào một nút bên trong vùng, rồi chương trình bật `inert` cho cả vùng, phần tử đó không còn phù hợp để giữ tiêu điểm tương tác. Cách trình duyệt phản ứng về mặt tiêu điểm có thể khác nhau; vì vậy **đừng dựa vào việc trình duyệt tự đưa tiêu điểm đến một vị trí hữu ích**.

Quy trình nên cân nhắc:

1. Xác định điểm nhận tiêu điểm hợp lý **ở ngoài vùng sẽ bị khóa**, nếu tình huống cần chuyển tiêu điểm.
2. Thông báo trạng thái trước hoặc khi bắt đầu khóa.
3. Bật `inert` cho đúng vùng cần tạm dừng.
4. Khi mở lại, xem xét trả tiêu điểm đến nơi phù hợp với thao tác kế tiếp của người dùng, không cố chuyển đến phần tử đã bị xóa hay không còn phù hợp.

Với hộp thoại modal, cơ chế tiêu điểm gốc của `<dialog>` là điểm khởi đầu phù hợp hơn cách tự làm hộp thoại bằng `div`.

### Đừng khóa quá rộng

Không nên đặt `inert` lên toàn bộ `body` để khóa giao diện nếu còn cần hiển thị thông báo, nút hủy hoặc hộp thoại hỗ trợ người dùng. Nếu nút khôi phục nằm trong phạm vi inert, người dùng có thể không thể tự thoát khỏi tình trạng này.

Đối với nội dung chính như bài học, biểu mẫu đăng nhập, nút thanh toán hay chức năng khẩn cấp, hãy xác định rõ vì sao cần khóa, khóa trong bao lâu và làm thế nào để khôi phục nếu mạng hoặc JavaScript gặp lỗi. Dùng trạng thái chờ với thời gian không xác định mà không có phương án phục hồi sẽ gây ra trải nghiệm kém.

### `inert` không thay việc phân quyền

`inert` là cơ chế giao diện, không phải kiểm soát truy cập. Dù một nút bị inert, dữ liệu HTML vẫn có thể được gửi bằng cách khác và mã JavaScript vẫn có thể gọi API. Quyền cập nhật, xóa hoặc xem tài nguyên cần được kiểm tra độc lập ở phía máy chủ.

## 10. Những lỗi thường gặp

### Lỗi 1: Dùng `inert="false"` để mở lại vùng

```html
<!-- Vẫn bị khóa -->
<section inert="false">
  <a href="/bai-hoc">Xem bài học</a>
</section>
```

**Sửa:** Xóa thuộc tính `inert` khỏi phần tử. Với JavaScript, đặt `element.inert = false`.

### Lỗi 2: Đặt nút “Thử lại” bên trong vùng inert

```html
<!-- Sai về khả năng phục hồi -->
<section inert>
  <p>Không tải được dữ liệu.</p>
  <button type="button">Thử lại</button>
</section>
```

**Sửa:** Chuyển nút “Thử lại” và thông báo quan trọng ra **ngoài vùng inert**, sau đó gỡ `inert` khi đã có thể sử dụng vùng.

### Lỗi 3: Chỉ dùng `pointer-events: none` để khóa biểu mẫu

```css
.dang-xu-ly {
  pointer-events: none;
}
```

**Vấn đề:** Một số thao tác bằng bàn phím vẫn có thể thực hiện. **Sửa:** Dùng `inert` trên vùng khi thực sự cần khóa tất cả tương tác người dùng trong vùng; đồng thời đưa thông báo trạng thái và hành động phục hồi ra ngoài vùng.

### Lỗi 4: Dùng `aria-hidden="true"` để tắt nút bấm

```html
<!-- Không tự vô hiệu hóa nút -->
<button type="button" aria-hidden="true">Xác nhận</button>
```

**Vấn đề:** Nút có thể vẫn tương tác được dù bị ẩn khỏi cây trợ năng. **Sửa:** Khi chỉ muốn vô hiệu hóa nút biểu mẫu, dùng `disabled` theo đúng ngữ nghĩa; khi muốn khóa cả vùng, cân nhắc `inert`.

### Lỗi 5: Quên gỡ `inert` khi thao tác thất bại

```js
// Dễ gây kẹt vùng nếu hàm lưu ném lỗi.
form.inert = true;
await luuDuLieu();
form.inert = false;
```

**Sửa:** Gỡ `inert` trong `finally` để nhánh thành công và nhánh lỗi đều khôi phục khả năng tương tác:

```js
form.inert = true;

try {
  await luuDuLieu();
} finally {
  form.inert = false;
}
```

Nếu giao diện có nhiều tác vụ bất đồng bộ chạy chồng nhau, cần thiết kế trạng thái chờ để tránh mở khóa quá sớm khi vẫn còn tác vụ khác đang yêu cầu khóa vùng. Ví dụ thực tế có thể dùng biến đếm tác vụ đang hoạt động hoặc điều phối gửi yêu cầu, tùy kiến trúc ứng dụng.

## 11. Thực hành: tạm khóa bảng tùy chọn khi đang áp dụng thay đổi

**Bối cảnh.** Một trang cấu hình có vùng `section#tuy-chon` chứa ô chọn và nút chỉnh sửa. Khi người dùng bấm “Áp dụng”, ứng dụng cần tạm khóa vùng này. Trong lúc đó, người dùng vẫn phải đọc được trạng thái và bấm nút “Hủy chờ” nằm bên ngoài.

Mã ban đầu:

```html
<section id="tuy-chon">
  <h2>Tùy chọn hiển thị</h2>

  <label>
    <input type="checkbox" name="hieuUng">
    Bật hiệu ứng chuyển động
  </label>

  <button type="button">Chỉnh sửa</button>
  <button type="button" id="huy-cho">Hủy chờ</button>
</section>

<p id="trang-thai">Sẵn sàng.</p>

<button type="button" id="ap-dung">Áp dụng</button>
```

**Yêu cầu:**

1. Sửa cấu trúc HTML để nút “Hủy chờ” ở ngoài vùng sẽ trở thành inert.
2. Viết mã JavaScript bật `inert` khi nhấn “Áp dụng”; khi nhấn “Hủy chờ” thì gỡ `inert`.
3. Đặt thông báo trạng thái ở vị trí vẫn được tiếp cận khi vùng inert.
4. Giải thích vì sao `setAttribute("inert", "false")` là cách sai để hủy trạng thái khóa.

<details>
<summary>Đáp án tự đối chiếu</summary>

```html
<section id="tuy-chon">
  <h2>Tùy chọn hiển thị</h2>

  <label>
    <input type="checkbox" name="hieuUng">
    Bật hiệu ứng chuyển động
  </label>

  <button type="button">Chỉnh sửa</button>
</section>

<p id="trang-thai" role="status">Sẵn sàng.</p>

<button type="button" id="ap-dung">Áp dụng</button>
<button type="button" id="huy-cho">Hủy chờ</button>

<script>
  const tuyChon = document.querySelector("#tuy-chon");
  const apDung = document.querySelector("#ap-dung");
  const huyCho = document.querySelector("#huy-cho");
  const trangThai = document.querySelector("#trang-thai");

  apDung.addEventListener("click", () => {
    tuyChon.inert = true;
    trangThai.textContent = "Đang áp dụng thay đổi.";
    huyCho.focus();
  });

  huyCho.addEventListener("click", () => {
    tuyChon.inert = false;
    trangThai.textContent = "Đã hủy chờ. Có thể chỉnh sửa tiếp.";
    apDung.focus();
  });
</script>
```

Trong ví dụ, cả hai nút điều khiển chu trình và thông báo đều ở ngoài `section#tuy-chon`. Gán `tuyChon.inert = false` giúp xóa thuộc tính boolean; `setAttribute("inert", "false")` vẫn để thuộc tính hiện diện nên không mở vùng.

Đây là bài thực hành thao tác trạng thái giao diện. Trong ứng dụng thật, nếu “Áp dụng” khởi chạy một yêu cầu mạng, nút “Hủy chờ” còn cần xử lý hủy hoặc bỏ qua kết quả yêu cầu đó, tùy cách tổ chức logic bất đồng bộ.

</details>

## 12. Tự kiểm tra trước khi dùng trong sản phẩm

Dùng các câu hỏi sau để rà soát một thành phần có `inert`:

- Khi bật inert, người dùng có còn thể bấm, nhấn `Tab` hay nhập vào các phần tử bên trong không?
- Trạng thái đang chờ và hướng dẫn xử lý lỗi có nằm **ngoài vùng inert** không?
- Có đường khôi phục phù hợp khi thao tác thất bại, ứng dụng tải chậm hoặc JavaScript không chạy không?
- Nếu đang có tiêu điểm bên trong vùng, chương trình đã xử lý tiêu điểm theo cách có thể dự đoán được chưa?
- Có thật sự cần khóa **cả vùng**, hay chỉ cần `disabled` trên một điều khiển cụ thể?
- Nếu đó là hộp thoại modal, đã cân nhắc `<dialog>` và `showModal()` chưa?
- Việc khóa tương tác có bị hiểu nhầm là kiểm tra quyền truy cập hay bảo vệ dữ liệu không?

## 13. Ghi nhớ

- `inert` là **thuộc tính toàn cục boolean** của HTML: có mặt thì vùng và các hậu duệ chịu ảnh hưởng được coi là inert; muốn mở lại thì **bỏ thuộc tính**.
- Trạng thái inert hạn chế tương tác người dùng, lấy tiêu điểm, chỉnh sửa, lựa chọn văn bản và tìm kiếm trong trang; đồng thời loại vùng khỏi cây trợ năng.
- `inert` không tự ẩn hình ảnh của vùng và không tự giải thích cho người dùng lý do bị khóa.
- Thông báo, điểm nhận tiêu điểm và hành động khôi phục nên nằm bên ngoài vùng inert.
- `inert` khác `disabled`, `readonly`, `aria-hidden`, `hidden` và CSS `pointer-events: none`; mỗi cơ chế có vai trò riêng.
- Với hộp thoại modal, `<dialog>` kết hợp `showModal()` cung cấp hành vi modal và inert cho phần nền theo cơ chế trình duyệt.
- Chỉ khóa vùng trong khoảng thời gian cần thiết, khôi phục khi hoàn thành hoặc gặp lỗi, và giữ chức năng cốt lõi có thể sử dụng khi JavaScript không sẵn sàng.
