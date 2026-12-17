# novalidate, formnovalidate và trách nhiệm của cơ chế thay thế

Một biểu mẫu đăng ký có thể yêu cầu người dùng điền email hợp lệ và tất cả trường bắt buộc trước khi gửi. Trình duyệt HTML có sẵn cơ chế **kiểm tra ràng buộc (constraint validation)** để phát hiện một số lỗi nhập liệu như trường `required` đang trống, email sai cú pháp hoặc dữ liệu không khớp `pattern`. Tuy nhiên, có những tình huống sản phẩm cần **tạm bỏ qua bước kiểm tra tự động khi gửi**, chẳng hạn lưu bản nháp chưa hoàn chỉnh, chuyển dữ liệu tới một luồng kiểm tra riêng hoặc để ứng dụng hoàn toàn tự quản lý giao diện thông báo lỗi.

HTML cung cấp hai thuộc tính quan trọng: `novalidate` trên `<form>` và `formnovalidate` trên nút gửi biểu mẫu. Cả hai đều liên quan đến việc **bỏ qua kiểm tra ràng buộc tương tác do trình duyệt thực hiện ở thời điểm gửi form**, nhưng có phạm vi khác nhau. Chúng **không làm dữ liệu tự trở nên đúng**, **không xóa các ràng buộc của trường** và **không miễn trách nhiệm kiểm tra ở máy chủ**.

Bài này thuộc chương **Xác thực và gửi biểu mẫu** trong module **WEB_HTML**. Module hướng tới HTML đúng ngữ nghĩa, dễ tiếp cận qua cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời giải thích cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn hữu ích khi mạng chậm hoặc gặp lỗi. Trọng tâm bài là **phân biệt kiểm tra của trình duyệt, lựa chọn luồng gửi và cơ chế xác thực thay thế có trách nhiệm**.

Sau bài học, bạn có thể:

- Giải thích thời điểm trình duyệt thực hiện constraint validation khi người dùng gửi một biểu mẫu.
- Dùng `novalidate` để bỏ qua kiểm tra khi gửi đối với **toàn form**, và `formnovalidate` để bỏ qua kiểm tra khi gửi bằng **một nút cụ thể**.
- Phân biệt các thuộc tính HTML với `checkValidity()`, `reportValidity()`, `requestSubmit()` và `submit()` của JavaScript.
- Thiết kế biểu mẫu có hai hành động **“Gửi chính thức”** và **“Lưu bản nháp”**, trong đó bản nháp được phép thiếu dữ liệu nhưng bản xuất bản phải đạt quy tắc.
- Viết thông báo lỗi dễ tiếp cận và duy trì khả năng hoạt động cơ bản khi JavaScript/CSS bị lỗi.
- Nêu trách nhiệm phía máy chủ về kiểm tra đầu vào, quyền truy cập, bảo vệ dữ liệu, xử lý lỗi và tránh gửi trùng.

## 1. Constraint validation: trình duyệt đang kiểm tra điều gì?

HTML có một tập **ràng buộc đầu vào** mà trình duyệt có thể đánh giá trước khi gửi biểu mẫu. Các ràng buộc phổ biến gồm:

| Ràng buộc hoặc trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `required` | `<input required>` | Trường bắt buộc phải có giá trị phù hợp. |
| `type="email"` | `<input type="email">` | Giá trị phải có cú pháp email mà trình duyệt chấp nhận nếu không rỗng. |
| `type="url"` | `<input type="url">` | Giá trị phải có cú pháp URL hợp lệ theo quy tắc loại trường. |
| `minlength` / `maxlength` | `minlength="10"` | Giới hạn độ dài đầu vào trong những trường hợp áp dụng. |
| `min` / `max` | `<input type="number" min="1" max="10">` | Giới hạn phạm vi với những kiểu dữ liệu phù hợp. |
| `step` | `<input type="number" step="0.5">` | Giới hạn bước giá trị khi có hiệu lực. |
| `pattern` | `pattern="[A-Z]{3}"` | Yêu cầu giá trị khớp mẫu với những kiểu trường hỗ trợ. |
| Lỗi tùy chỉnh | `setCustomValidity("...")` | JavaScript đánh dấu trường không hợp lệ theo quy tắc ứng dụng. |

Một ví dụ:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <label for="ma-hoc-vien">Mã học viên (3 chữ cái viết hoa)</label>
  <input id="ma-hoc-vien" name="student_code"
         pattern="[A-Z]{3}" required>

  <button type="submit">Gửi đăng ký</button>
</form>
```

Khi người dùng nhấn “Gửi đăng ký”, trình duyệt thông thường thực hiện **kiểm tra ràng buộc tương tác trước khi gửi**. Nếu một trường có lỗi và tham gia vào constraint validation, trình duyệt có thể ngăn việc gửi và thông báo/đưa focus tới trường cần sửa. Nếu đạt yêu cầu, quá trình gửi có thể tiếp tục, trừ khi JavaScript hoặc cơ chế khác hủy thao tác.

Cần phân biệt:

- `required` và `pattern` **định nghĩa quy tắc ở trường**.
- Cơ chế kiểm tra lúc gửi quyết định **có kiểm tra và chặn lượt gửi đó hay không**.
- Máy chủ vẫn phải đánh giá dữ liệu thực tế **sau khi nhận yêu cầu**, bất kể trình duyệt đã kiểm tra gì.

### 1.1. HTML không tự biết mọi quy tắc nghiệp vụ

Trình duyệt có thể biết trường email trông đúng cú pháp nhưng không thể xác nhận email đó tồn tại hay người dùng được phép đăng ký. Nó cũng không biết học viên đã đóng phí, tên khóa học hợp lệ hay trạng thái bản nháp có thể xuất bản.

Do đó, constraint validation ở trình duyệt chủ yếu giúp **phản hồi sớm** với một phần lỗi nhập. Nó không phải xác thực danh tính, kiểm soát quyền, chống giả mạo yêu cầu hay lớp bảo vệ dữ liệu cuối cùng.

## 2. novalidate: bỏ qua kiểm tra khi gửi toàn biểu mẫu

Thuộc tính `novalidate` được khai báo trên `<form>`:

```html
<form action="/luu-phieu" method="post" novalidate>
  <label for="email-no-validate">Email</label>
  <input id="email-no-validate"
         name="email"
         type="email"
         required>

  <button type="submit">Gửi phiếu</button>
</form>
```

Khi form trên được gửi theo cơ chế bình thường, `novalidate` chỉ ra rằng **không thực hiện bước kiểm tra ràng buộc tương tác mặc định của trình duyệt như điều kiện trước khi gửi**. Vì vậy, người dùng có thể gửi ngay cả khi trường `required` đang trống hoặc có giá trị email không đúng cú pháp.

**Không nên hiểu rằng trình duyệt đã công nhận dữ liệu là hợp lệ.** Giá trị không hợp lệ chỉ không bị cơ chế kiểm tra khi gửi đó chặn.

### 2.1. novalidate là thuộc tính Boolean

Tương tự `required`, `disabled` hoặc `checked`, `novalidate` là **thuộc tính Boolean** trong HTML: sự **có mặt** của nó là tín hiệu bật.

```html
<!-- Đều bật novalidate. -->
<form novalidate></form>
<form novalidate=""></form>
<form novalidate="novalidate"></form>

<!-- Dễ gây nhầm: chuỗi "false" vẫn không tắt Boolean attribute. -->
<form novalidate="false"></form>

<!-- Không có thuộc tính: trình duyệt kiểm tra khi gửi nếu đủ điều kiện. -->
<form></form>
```

Nếu muốn bật/tắt bằng JavaScript, có thể dùng thuộc tính DOM Boolean:

```javascript
const form = document.querySelector("form");
if (form) {
  form.noValidate = true;  // Bỏ qua kiểm tra mặc định khi gửi.
  form.noValidate = false; // Khôi phục hành vi kiểm tra lúc gửi.
}
```

Không tạo hai bản form chỉ khác `novalidate="true"` và `novalidate="false"`, vì cả hai đều biểu thị **có novalidate**.

### 2.2. Khi nào hợp lý để dùng novalidate?

Một số tình huống có thể có lý do rõ ràng:

1. **Ứng dụng quản lý toàn bộ quy trình báo lỗi bằng cơ chế riêng**, có kiểm tra phù hợp và đã đánh giá khả năng tiếp cận.
2. **Luồng dữ liệu chỉ lưu bản nháp**, không đòi đầy đủ tất cả trường ngay lúc gửi (dù nhiều sản phẩm nên ưu tiên `formnovalidate` cho nút lưu nháp thay vì tắt trên toàn form).
3. **Một ứng dụng chuyên biệt có quy trình xác thực nhiều bước** và cần chủ động điều phối kiểm tra, nhưng vẫn phải giữ đường hoạt động phù hợp khi script không chạy.

Không nên thêm `novalidate` đơn giản vì “hộp thông báo lỗi của trình duyệt trông không đẹp”. Nếu đã tắt kiểm tra tự động, bạn nhận trách nhiệm xây dựng lại một cơ chế báo lỗi **đúng, đầy đủ, dễ dùng và được máy chủ kiểm chứng**.

## 3. formnovalidate: chỉ bỏ kiểm tra cho nút gửi đang được kích hoạt

Thuộc tính `formnovalidate` đặt trên **submitter** — nút/điều khiển được dùng để gửi form — nhằm yêu cầu bỏ qua constraint validation **cho lượt gửi bằng submitter đó**.

```html
<form action="/bai-viet" method="post">
  <label for="tieu-de">Tiêu đề</label>
  <input id="tieu-de" name="title" required>

  <label for="noi-dung">Nội dung</label>
  <textarea id="noi-dung" name="body" required></textarea>

  <button type="submit" name="intent" value="publish">
    Gửi chính thức
  </button>

  <button type="submit" name="intent" value="draft" formnovalidate>
    Lưu bản nháp
  </button>
</form>
```

Trong ví dụ:

- Nút **Gửi chính thức** không có `formnovalidate`, nên khi nhấn, trình duyệt có thể kiểm tra `required` ở tiêu đề và nội dung trước khi gửi.
- Nút **Lưu bản nháp** có `formnovalidate`, nên trình duyệt không chặn lượt gửi này chỉ vì tiêu đề/nội dung còn thiếu.
- Cặp `name="intent" value="publish"` hoặc `name="intent" value="draft"` của **nút gửi được kích hoạt** thường được gửi cùng dữ liệu form, cho máy chủ biết người dùng muốn thực hiện hành động nào.
- Máy chủ phải dùng `intent` để áp dụng quy tắc tương ứng. Thuộc tính `formnovalidate` **không tự lưu nháp** và cũng không tự tách dữ liệu vào cơ sở dữ liệu khác.

Trong một form thông thường, chỉ một submitter là nguồn khởi tạo lượt gửi. Các nút submit khác không tự đóng góp `name/value` của chúng vào cùng lượt gửi.

### 3.1. Thuộc tính được đặt trên phần tử nào?

`formnovalidate` áp dụng cho nút submit có liên kết tới form, thường là:

- `<button type="submit">` (hoặc `<button>` trong form khi nó mặc định là submit).
- `<input type="submit">`.
- `<input type="image">` (nút gửi hình ảnh, cần xử lý tên và tọa độ phù hợp nếu dùng).

Ví dụ:

```html
<form id="phieu" action="/phieu" method="post">
  <label for="ten-phieu">Tên phiếu</label>
  <input id="ten-phieu" name="title" required>
</form>

<button type="submit" form="phieu"
        name="intent" value="draft" formnovalidate>
  Lưu bản nháp
</button>
```

Nút ở **ngoài form** vẫn có thể gửi đúng form vì thuộc tính `form="phieu"` trỏ tới ID của biểu mẫu cùng tài liệu; nếu nút này được kích hoạt, `formnovalidate` vẫn có tác dụng cho lượt gửi đó.

Ngược lại, đặt `formnovalidate` lên `<input type="text">`, `<textarea>` hoặc một `<button type="button">` không làm chúng thành submitter và **không bỏ kiểm tra của các nút gửi khác**.

### 3.2. formnovalidate cũng là Boolean

```html
<!-- Có mặt là bật, không cần giá trị. -->
<button type="submit" formnovalidate>Lưu bản nháp</button>

<!-- Viết vậy vẫn bật, không phải tắt. -->
<button type="submit" formnovalidate="false">Lưu bản nháp</button>

<!-- Không có formnovalidate: mặc định không yêu cầu bỏ kiểm tra. -->
<button type="submit">Gửi chính thức</button>
```

JavaScript có thể đọc/đổi qua thuộc tính DOM `formNoValidate` của submitter tương ứng, nhưng với hai hành động cố định, **viết sẵn hai nút HTML** rõ ràng thường đơn giản và bền vững hơn.

## 4. Bảng so sánh novalidate và formnovalidate

| Thuộc tính | Đặt ở đâu? | Phạm vi | Ví dụ điển hình |
| --- | --- | --- | --- |
| `novalidate` | `<form>` | Bỏ qua kiểm tra ràng buộc tương tác **khi gửi form bằng các submitter của form**. | Form có cơ chế kiểm tra/báo lỗi thay thế cho toàn bộ lượt gửi. |
| `formnovalidate` | Submitter: `<button type="submit">`, `<input type="submit">`… | Bỏ qua kiểm tra **cho lượt gửi do submitter đó kích hoạt**. | Nút “Lưu bản nháp” bên cạnh “Gửi chính thức”. |
| Không có cả hai | Form và submitter không yêu cầu bỏ kiểm tra | Trình duyệt kiểm tra trước khi gửi theo constraint validation nếu các trường tham gia và có ràng buộc. | Biểu mẫu đăng ký/gửi thông thường. |

Tình huống cụ thể:

| Form có novalidate? | Nút được nhấn có formnovalidate? | Kiểm tra mặc định trước khi gửi? |
| --- | --- | --- |
| Không | Không | **Có**, nếu form có các ràng buộc áp dụng. |
| Không | Có | **Bỏ qua** cho lượt gửi của nút này. |
| Có | Không | **Bỏ qua** vì form đã yêu cầu. |
| Có | Có | **Bỏ qua**; nút không thể tự khôi phục kiểm tra trên form đã novalidate. |

**Hệ quả thiết kế:** Nếu bạn cần một nút “Gửi chính thức” vẫn được trình duyệt kiểm tra và một nút “Lưu nháp” không bị chặn vì dữ liệu thiếu, **không gắn `novalidate` lên form**. Hãy chỉ gắn `formnovalidate` lên nút “Lưu bản nháp”.

Nếu form đã có `novalidate`, việc bỏ thuộc tính `formnovalidate` khỏi nút “Gửi” **không bật kiểm tra trở lại**. Phải xem xét thuộc tính ở chính form.

## 5. Ví dụ hai hành động: lưu bản nháp và gửi chính thức

Tình huống một trang học HTML cho phép người học viết bài thu hoạch rồi chọn lưu dở hoặc nộp để chấm.

```html
<form action="/bai-thu-hoach" method="post">
  <fieldset>
    <legend>Bài thu hoạch HTML</legend>

    <label for="hoc-vien">Tên học viên</label>
    <input id="hoc-vien"
           name="learner"
           autocomplete="name"
           required>

    <label for="bai-title">Tiêu đề bài</label>
    <input id="bai-title"
           name="title"
           minlength="5"
           required>

    <label for="bai-body">Nội dung bài</label>
    <textarea id="bai-body"
              name="body"
              rows="8"
              minlength="100"
              required></textarea>
  </fieldset>

  <button type="submit" name="intent" value="submit">
    Nộp bài chính thức
  </button>
  <button type="submit" name="intent" value="draft" formnovalidate>
    Lưu bản nháp
  </button>
</form>
```

Nếu nhấn **Nộp bài chính thức** với các ô còn trống, trình duyệt có thể phát hiện lỗi và ngăn gửi. Nếu nhấn **Lưu bản nháp**, form có thể gửi dữ liệu đang có, kể cả thiếu trường hoặc chưa đạt `minlength` do lượt gửi này bỏ qua kiểm tra tương tác.

Nhưng luồng cần **máy chủ thật**. Máy chủ nhận `intent=submit` hay `intent=draft`, sau đó:

- Với `draft`: cho phép trường chưa hoàn chỉnh, lưu dưới trạng thái bản nháp và vẫn kiểm tra quyền truy cập, giới hạn dung lượng, loại dữ liệu, cấu trúc và an toàn xử lý.
- Với `submit`: kiểm tra **tất cả quy tắc nghiệp vụ** như tiêu đề đầy đủ, nội dung tối thiểu, người dùng hợp lệ và trạng thái được phép nộp; chỉ đánh dấu “đã nộp” khi đạt yêu cầu.
- Với `intent` không có hoặc không nhận biết được: áp dụng chính sách rõ ràng, **không tự mặc định là bản nháp để cho phép vượt qua quy tắc xuất bản**.
- Trong cả hai: bảo đảm việc gửi chỉ được xử lý khi người dùng có quyền; áp dụng biện pháp chống giả mạo yêu cầu, hạn chế lạm dụng và lưu trữ đúng.

### 5.1. Tại sao đặt nút “Nộp bài” trước nút “Lưu nháp”?

Với biểu mẫu có nhiều nút submit, nhấn **Enter** trong một số trường có thể kích hoạt thao tác gửi ngầm (**implicit submission**) thông qua nút mặc định của biểu mẫu. Trên nhiều trường hợp, nút submit đầu tiên trong thứ tự DOM đóng vai trò nút mặc định. Nếu nút “Lưu bản nháp” có `formnovalidate` được đặt trước, việc nhấn Enter có thể **bỏ kiểm tra không như người dùng mong đợi**.

Do đó, khi bài học dùng một nút gửi quan trọng và một nút bỏ kiểm tra, hãy xem xét **thứ tự DOM** và hành vi Enter trên trình duyệt mục tiêu. Ví dụ đặt nút “Nộp bài chính thức” trước để thao tác mặc định thiên về kiểm tra đầy đủ; vẫn phải xác nhận mục đích gửi ở phía máy chủ. Không dùng CSS `order` để làm thứ tự thị giác và thứ tự DOM trái ngược gây khó hiểu cho người dùng bàn phím.

### 5.2. Đừng dùng formnovalidate để xác định endpoint

`formnovalidate` chỉ liên quan tới kiểm tra ràng buộc, **không tự đổi URL, phương thức hay tên hành động**. Nếu muốn hai nút có endpoint riêng, HTML còn có các thuộc tính dành cho submitter như `formaction`, `formmethod`, `formenctype` và `formtarget` trong những trường hợp phù hợp.

Ví dụ tách endpoint:

```html
<form action="/xuat-ban" method="post">
  <label for="noi-dung-chinh">Nội dung</label>
  <textarea id="noi-dung-chinh" name="body" required></textarea>

  <button type="submit">Xuất bản</button>

  <button type="submit"
          formaction="/luu-nhap"
          formmethod="post"
          formnovalidate>
    Lưu nháp
  </button>
</form>
```

Nút “Lưu nháp” ghi rõ URL và phương thức riêng. Tuy vậy, **hai endpoint đều phải tự kiểm tra quyền và dữ liệu**. Không nên chuyển sang `GET` để gửi nội dung có dữ liệu cá nhân hoặc nội dung nhạy cảm chỉ vì đó là bản nháp.

## 6. Điều gì vẫn tồn tại khi bỏ kiểm tra lúc gửi?

Đây là khác biệt dễ bị hiểu sai nhất. Giả sử:

```html
<form id="example-no-validate" action="/save" method="post" novalidate>
  <label for="demo-email">Email</label>
  <input id="demo-email"
         name="email"
         type="email"
         required>
  <button type="submit">Gửi</button>
</form>
```

Khi form có `novalidate`:

- `required` **vẫn được khai báo** trên trường.
- `type="email"` **vẫn là loại trường email**, không biến thành `type="text"`.
- Trạng thái hợp lệ/không hợp lệ của một điều khiển **vẫn có thể được đánh giá** bằng API.
- CSS `:valid`/`:invalid` vẫn có thể phản ánh trạng thái ràng buộc của trường, tùy trường và thời điểm.
- Khi form được gửi theo cơ chế thông thường, **bước chặn gửi bằng kiểm tra ràng buộc tương tác mặc định bị bỏ qua**.
- Máy chủ **vẫn có thể nhận dữ liệu sai hoặc thiếu** và phải xử lý.

Điều này cũng đúng về bản chất khi một lượt gửi được bỏ kiểm tra nhờ `formnovalidate`. Không nên hiểu hai thuộc tính là lệnh “xóa required”, “tự biến email sai thành đúng” hoặc “cho phép dữ liệu không hợp lệ thành dữ liệu an toàn”.

### 6.1. Trạng thái :invalid và giao diện CSS

```css
input:invalid,
textarea:invalid {
  border-color: #a22;
}
```

Cặp pseudo-class này dựa vào **trạng thái ràng buộc của điều khiển**, không phải việc form có `novalidate` hay không. Vì vậy, nếu dùng CSS trên, một ô trống `required` có thể bị tô viền ngay từ lúc người dùng chưa nhập, dù nút “Lưu nháp” được phép gửi.

Đây không nhất thiết là trải nghiệm tốt. Có thể cân nhắc trạng thái `:user-invalid` ở trình duyệt hỗ trợ hoặc đánh dấu lỗi sau khi người dùng tương tác/gửi. Nhưng **không dùng màu đơn độc** để giải thích lỗi; cần có thông báo bằng chữ và kiểm tra ở công nghệ hỗ trợ.

### 6.2. Điều khiển không tham gia validation

Không phải mọi điều khiển đều tham gia constraint validation trong mọi trạng thái. Ví dụ trường `disabled`, nhiều điều khiển `readonly` hoặc một số loại input đặc biệt có quy tắc khác nhau. API `willValidate` trên điều khiển cho biết tại thời điểm đó nó có là đối tượng của constraint validation hay không.

```javascript
const email = document.querySelector('input[type="email"]');

if (email) {
  console.log("Có tham gia kiểm tra:", email.willValidate);
  console.log("Hiện có hợp lệ:", email.validity.valid);
}
```

Đoạn mã chỉ quan sát cơ chế. Nó không gửi dữ liệu, không thay thế thông báo lỗi và không chứng minh phía máy chủ đã chấp nhận.

## 7. JavaScript: checkValidity, reportValidity, requestSubmit và submit

Những API này thường bị nhầm với `novalidate` hoặc `formnovalidate` nhưng vai trò khác nhau.

### 7.1. checkValidity(): kiểm tra và trả Boolean

```javascript
const form = document.querySelector("#example-no-validate");

if (form) {
  const hopLe = form.checkValidity();
  console.log("Các ràng buộc hiện tại đạt không?", hopLe);
}
```

`checkValidity()` đánh giá ràng buộc hiện tại và trả `true` hoặc `false`. Nó có thể phát sự kiện `invalid` trên các điều khiển không đạt ràng buộc, nhưng **không tự gửi form** và **không mặc định hiển thị toàn bộ giao diện báo lỗi tương tác** như `reportValidity()`.

Điểm quan trọng: một form có `novalidate` **vẫn có thể cho kết quả `checkValidity() === false`** nếu có trường không hợp lệ. `novalidate` không “tẩy trắng” trạng thái của dữ liệu.

### 7.2. reportValidity(): kiểm tra và yêu cầu báo lỗi tương tác

```javascript
const form = document.querySelector("#example-no-validate");

if (form) {
  const hopLe = form.reportValidity();
  if (!hopLe) {
    console.log("Còn trường chưa đáp ứng ràng buộc.");
  }
}
```

`reportValidity()` kiểm tra và, khi lỗi không bị hủy bằng cách phù hợp, yêu cầu trình duyệt **báo lỗi tới người dùng** theo cơ chế hỗ trợ. Dù form có `novalidate`, việc bạn **gọi API này trực tiếp** vẫn nhằm thực hiện kiểm tra/báo lỗi; đây không phải thao tác gửi form.

Không phải lúc nào cũng nên gọi `reportValidity()` cho nút “Lưu nháp”: nó có thể hiện lỗi về các trường bắt buộc mà luồng lưu nháp **chủ ý cho phép bỏ trống**, khiến người dùng hiểu nhầm rằng bản nháp không thể lưu.

### 7.3. requestSubmit(): gửi qua quy trình như một submitter

```html
<form id="draft-form" action="/bai-viet" method="post">
  <label for="draft-title">Tiêu đề</label>
  <input id="draft-title" name="title" required>

  <button id="send-publish" type="submit"
          name="intent" value="publish">
    Xuất bản
  </button>

  <button id="send-draft" type="submit"
          name="intent" value="draft" formnovalidate>
    Lưu nháp
  </button>
</form>
```

JavaScript có thể kích hoạt đúng quy trình gửi với submitter được chỉ định:

```javascript
const form = document.getElementById("draft-form");
const nutLuuNhap = document.getElementById("send-draft");
const nutXuatBan = document.getElementById("send-publish");

if (form && nutLuuNhap && nutXuatBan) {
  // Hai lời gọi sau chỉ để so sánh; không gọi liên tiếp trong ứng dụng thật:
  // form.requestSubmit(nutLuuNhap);  // Bỏ kiểm tra nhờ formnovalidate.
  // form.requestSubmit(nutXuatBan);  // Kiểm tra trước khi xuất bản.
}
```

`requestSubmit(submitter)` thực hiện quy trình gửi như khi người dùng kích hoạt submitter tương ứng: xét ràng buộc và thuộc tính submitter (`formnovalidate`, `formaction`…), sau đó phát `submit` nếu lượt gửi đạt điều kiện hoặc đã được phép bỏ kiểm tra.

Khi không truyền submitter, hành vi mặc định có các quy tắc riêng; **không giả định nó tự chọn nút “Lưu nháp” hoặc tự gửi `intent=draft`**. Với luồng có nhiều hành động, nên truyền **đúng submitter** mà ứng dụng muốn sử dụng. Nếu truyền một phần tử không phải submit button hoặc không thuộc form phù hợp, trình duyệt có thể ném lỗi.

### 7.4. form.submit() khác requestSubmit()

```javascript
const form = document.getElementById("draft-form");

if (form) {
  // Ví dụ cho mục đích giải thích, KHÔNG khuyến nghị
  // dùng thay thao tác gửi chuẩn chỉ để né validation:
  // form.submit();
}
```

Phương thức `form.submit()` truyền thống **bỏ qua kiểm tra ràng buộc** và **không phát sự kiện `submit`** theo cùng quy trình với việc người dùng nhấn submit button. Nó cũng không chọn một submitter để gửi `name/value` tương ứng. Vì vậy, nó có thể bỏ qua logic gắn vào `submit` mà người viết ứng dụng mong đợi.

Với hầu hết trường hợp cần gửi biểu mẫu theo hành động rõ ràng, ưu tiên **nút submit HTML thực** hoặc `requestSubmit(submitter)`. Không dùng `submit()` như “mẹo” để bỏ kiểm tra và không dựa vào logic kiểm tra phía JavaScript để bảo vệ máy chủ.

Ngoài ra, nếu form có điều khiển `name="submit"` hoặc `id="submit"`, tên đó có thể **che khuất phương thức `form.submit`** trên đối tượng DOM. Đây là một lý do khác để đặt tên trường cẩn thận và không lạm dụng phương thức này.

### 7.5. Bảng API ngắn gọn

| Cơ chế | Kiểm tra ràng buộc? | Gửi form? | Có submit event theo quy trình thông thường? |
| --- | --- | --- | --- |
| Người dùng nhấn nút submit bình thường | Có, nếu không bị bỏ qua | Có thể | Có, **nếu không bị chặn bởi validation**. |
| Người dùng nhấn submitter có `formnovalidate` | Bỏ qua lúc gửi | Có thể | Có, trừ khi bị hủy bởi script. |
| Form có `novalidate` | Bỏ qua lúc gửi | Có thể | Có, trừ khi bị hủy bởi script. |
| `form.checkValidity()` | Có | Không | Không. |
| `form.reportValidity()` | Có, kèm báo lỗi tương tác khi phù hợp | Không | Không. |
| `form.requestSubmit(submitter)` | Theo form và submitter cụ thể | Có thể | Có nếu quy trình đi tới bước gửi. |
| `form.submit()` | Bỏ qua | Có thể | Không. |

“Có thể gửi” nghĩa là trình duyệt bắt đầu quy trình gửi; thành công thực tế còn tùy sự kiện bị hủy, kết nối, phản hồi máy chủ và chính sách của môi trường.

## 8. Sự kiện invalid và submit: thứ tự cần hiểu

Khi người dùng nhấn nút “Xuất bản” và biểu mẫu cần kiểm tra:

1. Trình duyệt đánh giá những điều khiển tham gia constraint validation.
2. Điều khiển nào không hợp lệ có thể phát **sự kiện `invalid`**.
3. Nếu có lỗi chặn lượt gửi, **sự kiện `submit` của form không xảy ra** theo nhánh gửi thông thường.
4. Nếu hợp lệ, hoặc nếu lượt gửi được phép bỏ kiểm tra nhờ `novalidate`/`formnovalidate`, trình duyệt có thể phát `submit`.
5. JavaScript có thể gọi `event.preventDefault()` trong `submit` để ngăn gửi mặc định, ví dụ khi sử dụng xử lý bất đồng bộ.
6. Nếu không bị hủy, trình duyệt chuẩn bị dữ liệu biểu mẫu và tiếp tục gửi tới endpoint.

Một đoạn quan sát đơn giản:

```javascript
const form = document.getElementById("draft-form");

if (form) {
  form.addEventListener("submit", (event) => {
    const nut = event.submitter;

    console.log("Hành động được kích hoạt:", nut?.value);
    // Chỉ quan sát trong ví dụ; KHÔNG log dữ liệu cá nhân của form.
  });

  form.addEventListener("invalid", (event) => {
    console.log("Trường không hợp lệ:", event.target.name);
  }, true);
}
```

Sự kiện `invalid` **không nổi bọt (non-bubbling) theo cách thông thường**; dùng listener ở pha capture trên form như ví dụ giúp quan sát các điều khiển con. Trong nhiều trường hợp, người viết có thể đặt listener trực tiếp trên từng điều khiển để xử lý đơn giản hơn.

Sự kiện `submit` có thuộc tính `submitter` ở các trình duyệt hỗ trợ, cho biết phần tử gửi đã kích hoạt lượt gửi. Không nên coi JavaScript đọc `submitter` là **cơ chế bảo mật**: dữ liệu yêu cầu từ client có thể bị giả mạo. Máy chủ vẫn phải áp quy tắc từng hành động.

### 8.1. Đừng ngăn gửi mọi lúc mà không có đường dự phòng

```javascript
// Cách viết có thể gây kẹt form nếu không có xử lý tiếp:
// form.addEventListener("submit", (event) => event.preventDefault());
```

Nếu ứng dụng luôn gọi `preventDefault()` nhưng mạng lỗi, script có bug hoặc API không phản hồi, người dùng có thể không gửi được. Khi xây dựng form cơ bản, nên tận dụng `action`, `method` và nút submit trong HTML để có đường gửi mặc định. Chỉ thay thế bằng JavaScript khi có nhu cầu rõ và phải xử lý trạng thái tải, thành công, thất bại và thử lại.

## 9. Trách nhiệm của cơ chế thay thế: máy chủ phải xác thực lại

Đây là phần **quan trọng nhất về an toàn và tính đúng đắn**.

`novalidate` hay `formnovalidate` không cấp quyền “cho phép mọi dữ liệu”. Chúng chỉ ảnh hưởng việc trình duyệt **có chặn lượt gửi vì constraint validation hay không**. Dữ liệu gửi đến máy chủ vẫn có thể bị sửa hoặc gửi bằng công cụ khác, thậm chí khi trang không dùng hai thuộc tính này.

### 9.1. Máy chủ cần kiểm tra gì?

| Trách nhiệm | Ví dụ với bài thu hoạch | Vì sao không thể giao hết cho HTML? |
| --- | --- | --- |
| Xác thực người dùng | Người gửi đã đăng nhập đúng tài khoản chưa? | HTML không xác minh phiên máy chủ. |
| Kiểm soát quyền | Người học có được sửa bản nháp này không? | Giao diện không quyết định quyền trên dữ liệu server. |
| Phân biệt hành động | `intent=draft` hay `intent=submit`? | Client có thể tự gửi giá trị intent bất kỳ. |
| Kiểm tra kiểu và cấu trúc | Chuỗi, độ dài, số lượng tệp, MIME, kích thước. | Validation ở trình duyệt có thể bị bỏ qua. |
| Quy tắc nghiệp vụ | Chỉ nộp khi đã có đủ nội dung, trước hạn, đúng chủ sở hữu. | Phụ thuộc dữ liệu và trạng thái hệ thống. |
| Chống giả mạo yêu cầu | Bảo vệ phiên và yêu cầu thay đổi dữ liệu, ví dụ CSRF khi áp dụng. | Nút submit không phải cơ chế chống giả mạo. |
| An toàn lưu trữ và hiển thị | Không để dữ liệu không tin cậy gây XSS khi xem bản nháp. | Người dùng có thể gửi HTML hoặc chuỗi tùy ý. |
| Chống gửi trùng | Người dùng nhấn hai lần hoặc thử lại do mạng chậm. | Trình duyệt có thể gửi nhiều yêu cầu hợp lệ. |
| Xử lý lỗi và phản hồi | Phản hồi trạng thái, giữ dữ liệu, thông báo dễ hiểu. | HTML tĩnh không biết kết quả lưu phía máy chủ. |

### 9.2. Bản nháp và bản nộp có những quy tắc khác nhau

**Bản nháp** có thể thiếu tiêu đề hoặc chưa đủ độ dài; đó là đặc điểm của luồng. Nhưng “cho phép thiếu dữ liệu” không có nghĩa “bỏ qua mọi kiểm tra”. Máy chủ vẫn cần giới hạn dung lượng, kiểm tra quyền và kiểm soát dữ liệu nhập trước khi lưu.

**Bản nộp chính thức** phải đáp ứng tất cả điều kiện của sản phẩm. Nếu người dùng giả mạo yêu cầu `intent=submit` kèm trường rỗng, máy chủ phải từ chối cho tới khi đủ điều kiện, ngay cả khi trình duyệt nào đó đã gửi yêu cầu mà không kiểm tra.

Ví dụ luồng xử lý **giả mã** (không phải mã máy chủ hoàn chỉnh):

```text
POST /bai-thu-hoach

1. Kiểm tra phiên, quyền người dùng, chống giả mạo yêu cầu.
2. Đọc intent, kiểm tra intent có thuộc tập cho phép.
3. Chuẩn hóa và kiểm tra độ dài/kiểu/giới hạn đầu vào.
4. Nếu intent = "draft":
     - cho phép title/body chưa hoàn chỉnh
     - lưu trạng thái "draft" cho đúng chủ sở hữu
     - trả xác nhận đã lưu hoặc lỗi cụ thể
5. Nếu intent = "submit":
     - yêu cầu title/body và các điều kiện nghiệp vụ
     - nếu sai: không chuyển trạng thái, trả lỗi cho trường
     - nếu đúng: chuyển thành "submitted" một cách an toàn
6. Ghi log trạng thái kỹ thuật, không log bí mật hay dữ liệu riêng tư thừa.
```

Không coi mã ví dụ là đủ để triển khai an toàn; chi tiết CSRF, phân quyền, lưu trữ, transaction và kiểm tra cần phù hợp hệ thống thực.

### 9.3. Một nút bỏ kiểm tra không được phép vượt quyền

Sai lầm nguy hiểm là xử lý:

```text
Nếu intent = "draft" thì bỏ qua toàn bộ xác thực, lưu bất kỳ bản ghi nào.
```

Điều này có thể cho phép người dùng không có quyền ghi vào dữ liệu của người khác hoặc lưu nội dung độc hại. Phân biệt **bỏ kiểm tra tính đầy đủ của một số trường cho bản nháp** với **bỏ xác thực người dùng/quyền và an toàn dữ liệu**.

### 9.4. Xử lý lỗi trả về có vai trò gì?

Nếu yêu cầu gửi thất bại, máy chủ cần có phản hồi phù hợp với luồng:

- **Bản nháp hợp lệ:** xác nhận “Đã lưu bản nháp” chỉ sau khi lưu thành công; không khẳng định khi người dùng vừa bấm.
- **Bản nộp thiếu trường:** hiển thị lỗi theo từng trường, không chuyển bản nháp thành bản đã nộp.
- **Thiếu quyền:** thông báo không được phép và giữ an toàn dữ liệu.
- **Lỗi tạm thời:** giải thích người dùng có thể thử lại; cân nhắc cách tránh tạo bản ghi trùng khi thử lại.

Thông thường, sau khi gửi thành công, ứng dụng có thể áp dụng mô hình **Post/Redirect/Get** để giảm nguy cơ gửi lại dữ liệu khi người dùng refresh, tùy yêu cầu; nhưng redirect một mình không thay cho biện pháp chống xử lý trùng ở máy chủ.

## 10. Khả năng tiếp cận khi không dùng báo lỗi mặc định

Một khi biểu mẫu sử dụng `novalidate` và tự xử lý kiểm tra/báo lỗi, bạn cần đảm bảo người dùng **thấy, nghe được và sửa được lỗi** mà không lệ thuộc vào màu sắc hay hiệu ứng.

### 10.1. Nhãn và hướng dẫn trước khi nhập

```html
<label for="email-check">Email liên hệ</label>
<p id="email-help">
  Nhập email để chúng tôi gửi kết quả xét duyệt.
</p>
<input id="email-check"
       name="email"
       type="email"
       autocomplete="email"
       aria-describedby="email-help"
       required>
```

- `<label>` là tên điều khiển có thể nhìn thấy và được công nghệ hỗ trợ nhận biết.
- `aria-describedby` liên kết trường với hướng dẫn bằng chữ.
- `required` vẫn mô tả yêu cầu; không xóa nó chỉ để tắt hộp thoại kiểm tra khi gửi.
- Nếu quy tắc xuất bản khác quy tắc lưu nháp, viết hướng dẫn rõ: **“Bạn có thể lưu bản nháp khi chưa điền đủ; cần hoàn tất các trường bắt buộc trước khi gửi chính thức.”**

### 10.2. Khi xác định một lỗi cụ thể

Một ví dụ HTML **trả về từ máy chủ sau khi người dùng gửi chính thức bị từ chối**:

```html
<form action="/bai-thu-hoach" method="post">
  <p role="alert">
    Chưa thể nộp bài. Hãy kiểm tra trường Tiêu đề.
  </p>

  <label for="title-error">Tiêu đề</label>
  <input id="title-error"
         name="title"
         required
         aria-invalid="true"
         aria-describedby="title-error-message">

  <p id="title-error-message">
    Tiêu đề là thông tin bắt buộc khi nộp bài chính thức.
  </p>

  <button type="submit" name="intent" value="submit">
    Nộp bài chính thức
  </button>

  <button type="submit" name="intent" value="draft" formnovalidate>
    Lưu bản nháp
  </button>
</form>
```

`aria-invalid="true"` được đặt **khi trường đã được xác định lỗi**; không nên đánh dấu mọi trường sai ngay trước khi người dùng có cơ hội nhập. `aria-describedby` chỉ tới thông báo bằng chữ. Thông báo tổng quan và chi tiết cho phép người dùng định vị và sửa.

Với trang được dựng lại sau POST, `role="alert"` không nhất thiết được mọi công nghệ hỗ trợ công bố tự động giống cập nhật động; nên có **tiêu đề/trạng thái rõ ràng, liên kết tới lỗi hoặc quản lý focus hợp lý**, thử nghiệm thực tế thay vì chỉ dựa vào role. Đặc biệt, thông báo lỗi không nên tự chứa thông tin bí mật hoặc giá trị nhạy cảm vừa nhập.

### 10.3. Khi JavaScript tự quản lý validation

Nếu tự xây thông báo lỗi khi người dùng nhấn gửi:

1. Phát hiện lỗi của những trường phải kiểm tra trong luồng hiện tại.
2. Đưa ra mô tả lỗi **bằng văn bản**, gần trường.
3. Liên kết lỗi/hướng dẫn bằng `aria-describedby`.
4. Chỉ gắn `aria-invalid="true"` với trường được xác định sai.
5. Quản lý focus tới phần tổng hợp lỗi hoặc trường đầu tiên lỗi khi phù hợp.
6. Không đánh dấu rỗng là lỗi xuất bản khi người dùng **chủ ý lưu nháp**.
7. Kiểm tra bằng bàn phím, phóng to trang và trình đọc màn hình.
8. **Vẫn xác thực lại trên máy chủ** và hiển thị lỗi phía máy chủ khi cần.

Không dùng việc tự tô viền đỏ bằng CSS làm cơ chế thay thế toàn bộ constraint validation.

## 11. Khi JavaScript, CSS hoặc mạng gặp lỗi

Một trang học HTML đúng ngữ nghĩa cần hoạt động cơ bản khi tài nguyên phụ trợ bị lỗi. Điều này đặc biệt quan trọng với hai nút nộp/lưu nháp.

| Sự cố | Form HTML vẫn làm được gì? | Phần cần triển khai để không mất dữ liệu? |
| --- | --- | --- |
| JavaScript chưa tải hoặc lỗi | Label, input, textarea và hai nút submit vẫn có trong DOM; form có thể gửi bằng action/method. | Endpoint máy chủ phân biệt intent, kiểm tra và phản hồi HTML phù hợp. |
| CSS không tải | Các điều khiển và nội dung vẫn có kiểu hiển thị mặc định và thứ tự DOM. | Thứ tự nhãn, hướng dẫn, nút và thông báo lỗi phải rõ ràng ngay trong HTML. |
| Mạng chậm | Người dùng có thể nhập trong các trường HTML dù tải tài nguyên khác chưa hoàn tất. | Không thông báo “đã lưu” trước khi server xác nhận; có phản hồi khi chờ hoặc lỗi. |
| Kết nối bị mất khi gửi | Trình duyệt có thể không nhận được phản hồi xác nhận. | Có cơ chế thử lại/an toàn khi gửi trùng và cách kiểm tra dữ liệu đã lưu. |
| API hoặc endpoint trả 4xx | Form đã cố gửi nhưng bị từ chối do dữ liệu/quyền. | Thông báo chính xác, giữ dữ liệu cho phép giữ, đánh dấu trường cần sửa. |
| Máy chủ trả 5xx | Không thể xem là lưu thành công. | Thông báo lỗi tạm thời, hướng thử lại; cân nhắc idempotency. |
| Người dùng mở trang trên máy không có lưu sẵn dữ liệu | Form vẫn có thể nhập hoàn toàn thủ công. | Không phụ thuộc autofill để trường bắt buộc có giá trị. |

### 11.1. Không xác nhận thành công chỉ từ sự kiện click

```javascript
// KHÔNG nên dùng khi chưa có kết quả từ máy chủ:
// saveButton.addEventListener("click", () => {
//   status.textContent = "Đã lưu thành công!";
// });
```

Sự kiện nhấp chỉ cho biết người dùng đã kích hoạt nút; nó **không chứng minh** dữ liệu tới máy chủ hoặc đã được ghi lại. Nếu một hệ thống dùng `fetch()` để gửi, cần chờ phản hồi, xác nhận mã trạng thái/nội dung, xử lý trường hợp timeout/mất mạng và tránh xử lý trùng khi gửi lại.

### 11.2. Chặn gửi liên tiếp cần thận trọng

Nếu nút bị vô hiệu hóa quá sớm, người dùng có thể mất cách thử lại khi mạng lỗi. Nếu không có bảo vệ máy chủ, nhấn lặp nhiều lần có thể tạo bản ghi trùng. Một thiết kế tốt thường kết hợp:

- Trạng thái đang gửi và thông báo rõ cho người dùng.
- Cách khôi phục sau lỗi, không xóa dữ liệu vô cớ.
- Idempotency hoặc xử lý trùng phía server khi tác vụ cần thiết.
- Nút hoạt động bình thường khi JavaScript bị tắt.

Với form HTML đơn giản, **nút submit và phản hồi từ máy chủ** là nền tảng đáng tin cậy hơn việc điều khiển hoàn toàn bằng một script không có đường dự phòng.

## 12. Ví dụ trang HTML hoàn chỉnh, không cần JavaScript

Trang dưới đây minh họa một bài thu hoạch có thể **nộp chính thức hoặc lưu bản nháp**. Nó không dùng `novalidate` trên form vì nộp chính thức vẫn cần trình duyệt kiểm tra. Chỉ nút lưu nháp dùng `formnovalidate`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Viết bài thu hoạch HTML, lưu nháp hoặc nộp chính thức.">
  <title>Nộp bài thu hoạch HTML</title>
  <style>
    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }
    label {
      display: block;
      margin-top: 1rem;
    }
    input, textarea, button {
      font: inherit;
    }
    input, textarea {
      box-sizing: border-box;
      width: 100%;
      max-width: 100%;
      padding: 0.6rem;
    }
    button {
      margin: 0.5rem 0.5rem 0.5rem 0;
      padding: 0.6rem 1rem;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Bài thu hoạch về HTML ngữ nghĩa</h1>
    <p>
      Bạn có thể lưu bản nháp khi chưa điền đủ.
      Nộp bài chính thức yêu cầu hoàn thành các trường bắt buộc.
    </p>

    <form action="/bai-thu-hoach" method="post">
      <fieldset>
        <legend>Nội dung bài thu hoạch</legend>

        <label for="learner-name">Họ và tên học viên</label>
        <input id="learner-name"
               name="learner"
               autocomplete="name"
               required>

        <label for="assignment-title">Tiêu đề bài</label>
        <input id="assignment-title"
               name="title"
               minlength="5"
               aria-describedby="title-help"
               required>
        <p id="title-help">
          Khi nộp chính thức, tiêu đề cần ít nhất 5 đơn vị ký tự.
        </p>

        <label for="assignment-body">Nội dung bài</label>
        <textarea id="assignment-body"
                  name="body"
                  rows="10"
                  minlength="100"
                  aria-describedby="body-help"
                  required></textarea>
        <p id="body-help">
          Khi nộp chính thức, nội dung cần ít nhất 100 đơn vị ký tự.
          Lưu nháp có thể chưa đầy đủ.
        </p>
      </fieldset>

      <button type="submit"
              name="intent"
              value="submit">
        Nộp bài chính thức
      </button>

      <button type="submit"
              name="intent"
              value="draft"
              formnovalidate>
        Lưu bản nháp
      </button>
    </form>

    <section aria-labelledby="help-title">
      <h2 id="help-title">Khi gặp lỗi gửi bài</h2>
      <p>
        Nếu chưa nhận được xác nhận từ hệ thống,
        hãy kiểm tra trạng thái bài và kết nối trước khi thử lại.
        Có thể xem <a href="/ho-tro">hướng dẫn hỗ trợ</a>.
      </p>
    </section>
  </main>
</body>
</html>
```

Những URL `/bai-thu-hoach`, `/ho-tro`, `/bai-hoc` là **đường dẫn minh họa**. Muốn trang dùng được thật, máy chủ cần phục vụ nội dung, xác thực người học, xử lý POST và trả trang kết quả hoặc lỗi.

Điểm quan trọng trong ví dụ:

1. **Không có JavaScript:** các nút submit hoạt động bằng HTML và gửi được nếu máy chủ xử lý đúng.
2. **Không có novalidate trên form:** lượt gửi từ nút “Nộp bài chính thức” vẫn kiểm tra constraint validation.
3. **Chỉ nút “Lưu bản nháp” có formnovalidate:** người học không bị yêu cầu hoàn thành toàn bộ trường khi chỉ muốn lưu tiến độ.
4. **Nút có name/value:** máy chủ nhận được intent tương ứng với submitter đã kích hoạt.
5. **Nút chính thức trước nút nháp trong DOM:** giảm nguy cơ thao tác gửi ngầm Enter vô tình ưu tiên hành động bỏ kiểm tra, nhưng vẫn cần thử thực tế.
6. **Nhãn và hướng dẫn rõ:** dùng `<label>`, `<fieldset>`, `<legend>` và `aria-describedby` để mô tả.
7. **CSS là bổ sung:** không cần stylesheet ngoài hay script để hiểu bài hoặc sử dụng form cơ bản.
8. **Máy chủ là nguồn xác nhận:** không hiển thị “Đã nộp” hoặc “Đã lưu” chỉ vì HTML có nút tương ứng.

## 13. Kiểm thử trong trình duyệt và Developer Tools

### 13.1. Thử hai nút với một form cố định

Tạo một form có `<input required>` và hai nút submit. Thử các trường hợp sau trong **môi trường thử nghiệm**, không dùng dữ liệu cá nhân thật.

| Tình huống | Dữ liệu thử | Nút được kích hoạt | Kết quả cần quan sát |
| --- | --- | --- | --- |
| A | Trường bắt buộc trống | “Nộp chính thức” | Trình duyệt có thể chặn gửi và báo lỗi. |
| B | Trường bắt buộc trống | “Lưu bản nháp” có `formnovalidate` | Lượt gửi không bị kiểm tra native chặn; máy chủ cần cho phép nháp. |
| C | Email sai cú pháp | “Nộp chính thức” | Constraint validation của `type="email"` được áp dụng. |
| D | Email sai cú pháp | “Lưu bản nháp” | Có thể gửi phần dữ liệu chưa hợp lệ về mặt native. |
| E | Điền đủ dữ liệu đúng cấu trúc | “Nộp chính thức” | Lượt gửi có thể tới máy chủ; server vẫn kiểm tra. |
| F | Form thêm `novalidate` | “Nộp chính thức” | Cũng bỏ qua native validation; cần phát hiện sai cấu hình. |
| G | Nút đặt `formnovalidate="false"` | Nút ấy | Vẫn bỏ kiểm tra vì đây là Boolean attribute. |
| H | Gửi nhờ `requestSubmit(nutNop)` | Thiếu dữ liệu | Quy trình kiểm tra theo nút nộp, không như `submit()`. |

### 13.2. Những bước kiểm tra thực tế

1. **Elements:** kiểm tra `novalidate` có xuất hiện trên `<form>` hay không; `formnovalidate` chỉ ở đúng nút.
2. **Network:** nếu lượt gửi đi được, xem URL đích, phương thức HTTP, mã phản hồi và tên hành động `intent`. Chỉ dùng dữ liệu thử nghiệm.
3. **Đối chiếu Enter:** thử nhấn Enter từ những trường có thể kích hoạt implicit submission; xem nút mặc định và hành vi kiểm tra.
4. **Kiểm tra submit/invalid events:** nếu dùng script chẩn đoán, quan sát xem lượt gửi không hợp lệ có phát `submit` không. Tránh log giá trị nhạy cảm.
5. **Tắt JavaScript:** form có sẵn vẫn phải gửi bằng HTML; endpoint cần trả trang kết quả có ích.
6. **Tắt CSS:** nhãn, hướng dẫn, thứ tự nút phải còn rõ ràng.
7. **Thử bàn phím:** dùng Tab, Shift+Tab, Enter/Space để điều hướng và kích hoạt nút cần thiết.
8. **Thử máy chủ từ chối:** gửi dữ liệu không hợp lệ bằng một công cụ kiểm thử riêng đến endpoint để xác nhận **máy chủ** thực sự kiểm tra, không chỉ trình duyệt.
9. **Thử mạng chậm/gián đoạn:** xem thông báo trạng thái, khả năng thử lại và nguy cơ tạo bản ghi trùng.
10. **Thử trình đọc màn hình khi có:** xem nhãn, trường bắt buộc, thông báo lỗi và hai nút khác mục đích có được công bố rõ không.

### 13.3. Quan sát form.noValidate và submitter.formNoValidate

```javascript
const form = document.querySelector("form");
const buttons = document.querySelectorAll('button[type="submit"]');

if (form) {
  console.log("Form bỏ kiểm tra:", form.noValidate);
}

for (const button of buttons) {
  console.log({
    action: button.value,
    skipsValidation: button.formNoValidate
  });
}
```

Chỉ dùng mã này để xem **cấu hình**, không đọc `input.value` của dữ liệu cá nhân thật. Kết quả cũng không thay cho kiểm thử quy trình gửi và phản hồi máy chủ.

## 14. Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao là vấn đề | Cách sửa |
| --- | --- | --- |
| Gắn `novalidate` lên form rồi nghĩ nút “Gửi” vẫn kiểm tra | Form đã yêu cầu bỏ native validation cho mọi lượt gửi. | Bỏ novalidate trên form, chỉ đặt formnovalidate ở nút “Lưu nháp”. |
| Viết `novalidate="false"` để tắt | Có thuộc tính Boolean tức là đang bật. | Xóa thuộc tính hoặc đặt DOM property `noValidate=false`. |
| Viết `formnovalidate="false"` để tắt | Vẫn bật trên submitter. | Bỏ thuộc tính khỏi nút cần kiểm tra. |
| Đặt `formnovalidate` trên trường văn bản | Trường không phải submitter, thuộc tính không có tác dụng bỏ validation cho form. | Đặt lên đúng submit button. |
| Cho rằng formnovalidate tự lưu bản nháp | Nó chỉ bỏ bước kiểm tra ở trình duyệt. | Dùng `name/value`, endpoint và xử lý server rõ ràng. |
| Cho rằng required bị “xóa” khi dùng novalidate | Ràng buộc và trạng thái invalid vẫn tồn tại. | Phân biệt rule với việc kiểm tra/chặn lúc gửi. |
| Nhấn “Lưu nháp” nhưng script gọi `reportValidity()` và chặn | Hiện lỗi không phù hợp mục đích lưu thiếu dữ liệu. | Áp kiểm tra riêng cho nháp hoặc không gọi reportValidity ở nhánh đó. |
| Dùng `form.submit()` thay `requestSubmit()` | Có thể bỏ qua validation, submit event và thông tin submitter. | Dùng nút submit thật hoặc `requestSubmit(submitter)`. |
| Tên điều khiển là `submit` | Có thể che khuất phương thức form.submit. | Dùng tên trường rõ và tránh trùng API DOM. |
| Nút “Lưu nháp” đứng trước, Enter bất ngờ kích hoạt nó | Thao tác mặc định có thể chọn submitter bỏ validation. | Xem lại thứ tự DOM, thử implicit submission. |
| Tắt native validation mà không có cơ chế báo lỗi | Người dùng không biết vì sao máy chủ từ chối. | Xây báo lỗi bằng chữ, nhãn, focus và liên hệ aria phù hợp. |
| Chỉ kiểm tra JavaScript ở client | Request có thể bị sửa hoặc bỏ qua kiểm tra. | Máy chủ kiểm tra lại mọi quy tắc, kể cả với draft. |
| Cho lưu nháp là bỏ luôn xác thực/phân quyền | Có thể cho lưu vào bản ghi không được phép. | Luồng nháp vẫn kiểm tra phiên, quyền, an toàn và giới hạn. |
| Báo “Đã lưu” ngay khi click | Chưa biết máy chủ đã ghi dữ liệu chưa. | Chỉ xác nhận sau phản hồi thành công đáng tin cậy. |
| Chỉ dùng màu để biểu thị lỗi | Người dùng có thể không hiểu hoặc không nhận biết. | Có thông báo lỗi bằng văn bản và liên kết với trường. |
| Phụ thuộc toàn bộ JavaScript để dựng form | Script lỗi khiến không thể gửi. | Giữ form cốt lõi trong HTML; JS là bổ sung. |

## 15. Thực hành: hai hành động, hai mức yêu cầu dữ liệu

**Bối cảnh:** Bạn đang xây dựng trang **đăng ký đề xuất đề tài HTML** cho một chương trình học. Người học có thể **Lưu bản nháp** bất cứ lúc nào hoặc **Gửi đề xuất chính thức** khi đã đủ thông tin. Dữ liệu gồm:

| Trường | Tên khi gửi | Quy tắc của lượt gửi chính thức |
| --- | --- | --- |
| Họ và tên | `learner` | Bắt buộc. |
| Email | `email` | Bắt buộc, đúng cú pháp email. |
| Tên đề tài | `title` | Bắt buộc, ít nhất 5 đơn vị ký tự theo quy tắc HTML. |
| Nội dung đề xuất | `description` | Bắt buộc, ít nhất 100 đơn vị ký tự theo quy tắc HTML. |

Đây là **quy tắc giả định của bài tập** để minh họa cơ chế kiểm tra HTML; không phải chính sách áp dụng cho mọi chương trình. URL `/de-xuat` trong bài cũng là endpoint giả định; nếu muốn chạy thật phải xây dựng server tương ứng.

### Phần A — Form HTML

1. Viết HTML đầy đủ với `<!doctype html>`, `<html lang="vi">`, `<title>`, `<main>` và `<h1>`.
2. Tạo `<form action="/de-xuat" method="post">` **không có novalidate**.
3. Mỗi trường có `<label>`, ID và `name`; email dùng `type="email"`, họ tên dùng `autocomplete="name"`.
4. Thêm `required` cho các trường tương ứng, `minlength="5"` cho tiêu đề, `minlength="100"` cho nội dung.
5. Tạo hai nút, đặt **Gửi đề xuất chính thức** trước và **Lưu bản nháp** sau trong DOM.
6. Nút chính thức dùng `type="submit" name="intent" value="submit"`, **không** có formnovalidate.
7. Nút nháp dùng `type="submit" name="intent" value="draft" formnovalidate`.
8. Thêm đoạn hướng dẫn bằng chữ nêu rõ bản nháp có thể chưa đầy đủ nhưng bản chính thức phải đáp ứng ràng buộc.

### Phần B — Kiểm tra hành vi

1. Để trống mọi trường rồi nhấn “Gửi đề xuất chính thức”; quan sát native validation.
2. Cũng dữ liệu rỗng đó, nhấn “Lưu bản nháp”; xem form có thể khởi tạo lượt gửi không.
3. Thử email sai cú pháp, tiêu đề quá ngắn, nội dung dưới 100 đơn vị ký tự rồi so sánh hai nút.
4. Thêm `novalidate` vào form **chỉ trong bản thử nghiệm**; giải thích vì sao nút chính thức không còn bị native validation chặn. Xóa thuộc tính để khôi phục thiết kế đúng.
5. Thử `formnovalidate="false"` ở nút chính thức, quan sát vì sao cách viết đó không vô hiệu hóa Boolean attribute.
6. Thử nút bằng bàn phím và phím Enter trong trường để hiểu implicit submission.
7. Thử tắt JavaScript; xác nhận form vẫn có thể gửi nếu server được cấu hình.
8. Quan sát Network với dữ liệu giả, xác minh `intent` theo nút, phương thức POST và mã phản hồi; không ghi log dữ liệu nhạy cảm.
9. Thiết kế một thông báo lỗi HTML cho trường tiêu đề nếu **máy chủ** từ chối lượt gửi chính thức.

### Phần C — Thiết kế cơ chế thay thế phía máy chủ

Viết giả mã luồng xử lý `POST /de-xuat` với hai nhánh:

- **Nháp:** cho phép thiếu nội dung bắt buộc nhưng vẫn kiểm tra đăng nhập/quyền, giới hạn dữ liệu và an toàn lưu trữ; chỉ xác nhận thành công sau khi ghi.
- **Chính thức:** kiểm tra đầy đủ người học, email, tên và nội dung đề tài, quyền và trạng thái; nếu chưa đạt, trả lỗi rõ và **không** chuyển đề xuất sang trạng thái đã gửi.
- **Trường hợp không rõ intent:** từ chối theo chính sách rõ, không tự xem là nháp hoặc bỏ qua kiểm tra.
- **Khi mạng lỗi:** cho phép thử lại phù hợp, có cách giảm rủi ro lưu trùng.

### Gợi ý tự đối chiếu

Phần nút gửi phù hợp:

```html
<button type="submit" name="intent" value="submit">
  Gửi đề xuất chính thức
</button>

<button type="submit" name="intent" value="draft" formnovalidate>
  Lưu bản nháp
</button>
```

Bảng so sánh hành vi mong đợi:

| Điều kiện | Gửi chính thức | Lưu bản nháp |
| --- | --- | --- |
| Trường bắt buộc trống | Native validation có thể chặn. | Bỏ native validation lúc gửi. |
| Email sai cú pháp | Native validation có thể chặn. | Không bị chặn chỉ vì lỗi native đó. |
| Tất cả trường đáp ứng ràng buộc | Có thể gửi tới server. | Cũng có thể gửi tới server. |
| Server từ chối vì thiếu quyền | **Không được ghi**. | **Không được ghi**. |
| Script không chạy | Nút HTML vẫn gửi được. | Nút HTML vẫn gửi được. |

### Câu hỏi kiểm tra hiểu biết

1. `novalidate` và `formnovalidate` khác phạm vi như thế nào?
2. Vì sao `novalidate="false"` vẫn làm trình duyệt bỏ kiểm tra lúc gửi?
3. Nếu form đã có novalidate, một submitter không có formnovalidate có bật lại kiểm tra được không?
4. `formnovalidate` có tự lưu trạng thái bản nháp trong database không?
5. Một trường `required` có biến thành không bắt buộc ở cấp thuộc tính khi nhấn “Lưu nháp” không?
6. Vì sao `form.checkValidity()` có thể trả `false` dù form có novalidate?
7. Khác biệt lớn giữa `requestSubmit(submitter)` và `submit()` là gì?
8. Nếu form không hợp lệ và không được bỏ kiểm tra, sự kiện `submit` có xảy ra không?
9. Cơ chế nào giúp người dùng biết lỗi khi ứng dụng tự kiểm tra thay trình duyệt?
10. Vì sao bản nháp được phép thiếu tiêu đề nhưng vẫn phải kiểm tra quyền và an toàn ở máy chủ?
11. Tại sao nhấn Enter có thể kích hoạt nút không như mong đợi trong form có nhiều nút submit?
12. Khi nào giao diện mới được hiển thị “Đã lưu bản nháp thành công”?

**Đối chiếu nhanh:** (1) novalidate ở form, formnovalidate cho lượt gửi qua submitter. (2) Boolean attribute được bật khi có mặt. (3) Không. (4) Không, cần endpoint và server. (5) Không, chỉ bỏ bước chặn native lúc gửi; ràng buộc còn đó. (6) API vẫn đánh giá validity. (7) requestSubmit dùng quy trình kiểm tra và submit event như nút được chọn; submit bỏ qua hai bước đó. (8) Không theo nhánh gửi thông thường bị chặn. (9) Nhãn, thông báo lỗi bằng chữ, liên hệ `aria-describedby`, focus và `aria-invalid` khi cần. (10) Đó là hai loại quy tắc khác nhau. (11) Implicit submission dùng nút mặc định theo DOM/điều kiện trình duyệt. (12) Sau khi máy chủ xác nhận đã ghi dữ liệu.

## 16. Ghi nhớ và áp dụng

- **`novalidate` trên form** bỏ qua constraint validation tương tác mặc định trước khi gửi toàn biểu mẫu; **`formnovalidate` trên submitter** chỉ áp dụng cho lượt gửi do submitter đó kích hoạt.
- Cả hai là **thuộc tính Boolean**: viết `novalidate="false"` hoặc `formnovalidate="false"` vẫn được hiểu là bật.
- Bỏ bước kiểm tra lúc gửi **không xóa ràng buộc** như `required`, `minlength`, `type="email"`. API `checkValidity()` và `reportValidity()` vẫn có thể đánh giá các trường.
- Khi có **Nộp chính thức** và **Lưu bản nháp**, thường đặt `formnovalidate` **chỉ trên nút nháp**, kèm `name/value` rõ để máy chủ nhận diện hành động. Cẩn thận với nút mặc định khi nhấn Enter.
- `requestSubmit(submitter)` giữ quy trình gửi gắn với nút được chọn; `form.submit()` bỏ qua validation và sự kiện submit theo cách thông thường.
- **Không có thuộc tính HTML nào thay cho kiểm tra phía máy chủ**. Kể cả nháp cũng cần xác thực người dùng, quyền, giới hạn dữ liệu và bảo vệ lưu trữ; chính thức cần đủ các quy tắc nghiệp vụ.
- Dù JavaScript/CSS hoặc mạng có lỗi, form cần còn **nhãn, trường, nút gửi, hướng dẫn và phương án thông báo lỗi**. Chỉ báo lưu/nộp thành công khi đã có xác nhận đáng tin cậy từ máy chủ.

