# Ghi đè cấu hình form bằng `formaction`, `formmethod`, `formenctype` và `formtarget` trên từng nút gửi

Trong chương **Xác thực và gửi biểu mẫu** của **WEB_HTML**, một biểu mẫu có thể có nhiều hành động: **Lưu**, **Xem trước**, **Xuất dữ liệu** hoặc **Gửi chính thức**. Những hành động này thường dùng **cùng các ô nhập**, nhưng cần gửi đến **đường dẫn**, theo **phương thức HTTP**, với **cách mã hóa** hoặc đến **ngữ cảnh hiển thị** khác nhau. HTML cho phép cấu hình mặc định ở `<form>` và **ghi đè trên nút gửi cụ thể** bằng bốn thuộc tính:

- `formaction` — đích nhận dữ liệu.
- `formmethod` — phương thức gửi.
- `formenctype` — cách mã hóa dữ liệu gửi, chủ yếu có ý nghĩa với POST.
- `formtarget` — ngữ cảnh duyệt nhận phản hồi.

Khi chọn đúng **nút submit**, trình duyệt sử dụng cấu hình của nút ấy khi có thuộc tính ghi đè; các thuộc tính không được ghi đè sẽ tiếp tục lấy cấu hình của form. Đây là một tính năng của **HTML gốc**, không cần JavaScript để chuyển hướng gửi dữ liệu. Kết hợp đúng với nhãn, xác thực và xử lý phía máy chủ, trang vẫn có chức năng cốt lõi khi script tải chậm hoặc gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt các thuộc tính `action`, `method`, `enctype`, `target` trên form với các thuộc tính ghi đè tương ứng trên từng nút submit.
2. Tạo biểu mẫu có hai hoặc nhiều nút gửi dùng chung dữ liệu nhưng khác URL/phương thức/kiểu mã hóa/nơi hiển thị kết quả.
3. Giải thích lúc nào nên dùng GET, POST, `application/x-www-form-urlencoded` và `multipart/form-data`.
4. Biết các thuộc tính này áp dụng cho `<button type="submit">` và `<input type="submit">` hoặc `<input type="image">` khi dùng làm nút gửi.
5. Phân biệt việc **vô hiệu hóa kiểm tra ràng buộc cho một nút** bằng `formnovalidate` với bốn thuộc tính ghi đè chính.
6. Kiểm tra nút nào đã kích hoạt form thông qua `SubmitEvent.submitter`, Network, FormData và DOM.
7. Tránh gửi dữ liệu nhạy cảm bằng GET, chuyển dữ liệu đến URL không tin cậy, hoặc giả định rằng client-side validation thay thế kiểm tra ở server.

## 2. Cấu hình mặc định của form và cấu hình trên nút gửi

Trước tiên, một form thông thường:

```html
<form
  action="/ho-so/luu"
  method="post"
  enctype="application/x-www-form-urlencoded"
  target="_self">

  <label for="tieu-de">Tiêu đề hồ sơ</label>
  <input id="tieu-de" name="title" required>

  <button type="submit">Lưu hồ sơ</button>
</form>
```

Nếu người dùng chọn **Lưu hồ sơ** và dữ liệu hợp lệ, trình duyệt sẽ gửi đến `/ho-so/luu` bằng phương thức POST, dùng kiểu mã hóa mặc định được khai báo, rồi hiển thị phản hồi trong cùng ngữ cảnh duyệt (`_self`).

Khi thêm một nút có ghi đè:

```html
<form
  action="/ho-so/luu"
  method="post"
  enctype="application/x-www-form-urlencoded"
  target="_self">

  <label for="ten-ho-so">Tiêu đề hồ sơ</label>
  <input id="ten-ho-so" name="title" required>

  <button type="submit">Lưu hồ sơ</button>

  <button
    type="submit"
    formaction="/ho-so/xem-truoc"
    formmethod="post"
    formtarget="_blank">
    Xem trước trong tab mới
  </button>
</form>
```

Nút thứ hai ghi đè **URL**, **phương thức** (dù vẫn là POST trong ví dụ) và **đích hiển thị phản hồi**; vì không khai báo `formenctype`, nó kế thừa kiểu mã hóa của form. Hai nút dùng chung trường `title` nhưng đưa dữ liệu đến hai endpoint khác nhau.

### Bảng đối chiếu bốn cặp thuộc tính

| Trên `<form>` | Trên nút gửi | Điều được thay thế khi dùng nút đó |
|---|---|---|
| `action="/ho-so/luu"` | `formaction="/ho-so/xem-truoc"` | **URL đích** nhận dữ liệu. |
| `method="post"` | `formmethod="get"` | **Phương thức** gửi dữ liệu. |
| `enctype="application/x-www-form-urlencoded"` | `formenctype="multipart/form-data"` | **Kiểu mã hóa** dữ liệu biểu mẫu khi áp dụng. |
| `target="_self"` | `formtarget="_blank"` | **Ngữ cảnh duyệt** nhận kết quả (thường là tab/cửa sổ mới). |

**Điểm then chốt:** thuộc tính ghi đè áp dụng theo **nút submit được sử dụng**, không đổi vĩnh viễn thuộc tính `action` hoặc `method` của form trong mã HTML. Các nút khác vẫn có thể gửi theo mặc định của form hoặc theo ghi đè riêng của chúng.

Các nút `type="button"` và `type="reset"` **không phải nút gửi**, nên không kích hoạt cơ chế gửi form chỉ vì chúng có `formaction` hoặc các thuộc tính tương tự.

## 3. Nút nào là nút submit?

Phần tử dùng cho việc gửi form thường là:

```html
<button type="submit">Gửi</button>

<input type="submit" value="Gửi">

<input type="image"
       src="/images/gui.png"
       alt="Gửi biểu mẫu"
       width="120"
       height="40">
```

Bốn thuộc tính ghi đè chính có thể được dùng trên các **nút gửi** dạng `<button>`, `<input type="submit">` và `<input type="image">`.

Đối với `<button>` có liên kết với một form, nếu không ghi `type`, mặc định thông thường là **submit**. Vì vậy nên ghi tường minh:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q">

  <button type="submit">Tìm kiếm</button>
  <button type="button" id="xoa-tu-khoa">Xóa nội dung ô nhập</button>
</form>
```

Nút `type="button"` cần một hành vi phù hợp, ví dụ JavaScript để làm trống ô nhập; bản thân nó **không gửi form**. Trên trang không có JavaScript, đừng tạo nút hành động trông như có thể dùng nhưng không thực hiện gì.

### 3.1. Nút gửi bên ngoài form

HTML còn cho phép gắn một nút gửi vào form ở vị trí khác bằng thuộc tính `form`:

```html
<form id="form-luu" action="/ghi-chu/luu" method="post">
  <label for="noi-dung">Nội dung ghi chú</label>
  <textarea id="noi-dung" name="content" required></textarea>
</form>

<div class="thanh-cong-cu">
  <button
    type="submit"
    form="form-luu"
    formaction="/ghi-chu/xem-truoc"
    formtarget="_blank">
    Xem trước ghi chú
  </button>
</div>
```

Nút **không nằm bên trong form** nhưng vẫn thuộc về form có `id="form-luu"`. Thuộc tính `form` chỉ định **form sở hữu điều khiển**; `formaction` chọn **URL gửi dữ liệu**. Hai thuộc tính này khác mục đích và không thể thay thế nhau.

Trong ví dụ, nút kế thừa `method="post"` và kiểu mã hóa của form, nhưng ghi đè URL và target. Việc nhấn nút vẫn phải vượt qua kiểm tra ràng buộc của các trường bắt buộc, trừ khi có cơ chế bỏ qua xác thực phù hợp.

### 3.2. Nút gửi cũng có thể có `name` và `value`

Một form có thể gửi dấu hiệu nhận biết nút nào được nhấn:

```html
<form action="/bai-viet/xu-ly" method="post">
  <label for="noi-dung-bai">Nội dung</label>
  <textarea id="noi-dung-bai" name="content"></textarea>

  <button type="submit" name="intent" value="draft">
    Lưu nháp
  </button>
  <button type="submit" name="intent" value="publish">
    Xuất bản
  </button>
</form>
```

Khi người dùng kích hoạt một nút, **nút gửi đó** có thể đóng góp cặp tên–giá trị của nó (`intent=draft` hoặc `intent=publish`) vào dữ liệu biểu mẫu; nút gửi còn lại không tự gửi cặp riêng của mình. Việc có một `name` như vậy hữu ích khi server dùng một endpoint cho nhiều hành động, nhưng **không bắt buộc** nếu bạn đã dùng các URL khác nhau qua `formaction`.

## 4. `formaction`: ghi đè URL nhận dữ liệu

`formaction` xác định **đích gửi của một nút** thay cho `action` của form.

```html
<form action="/bao-cao/luu" method="post">
  <label for="ten-bao-cao">Tên báo cáo</label>
  <input id="ten-bao-cao" name="reportName" required>

  <button type="submit">Lưu báo cáo</button>

  <button
    type="submit"
    formaction="/bao-cao/xem-truoc">
    Xem trước báo cáo
  </button>
</form>
```

Kết quả:

- Chọn **Lưu báo cáo** → yêu cầu gửi đến `/bao-cao/luu`.
- Chọn **Xem trước báo cáo** → yêu cầu gửi đến `/bao-cao/xem-truoc`.
- Cả hai vẫn dùng POST vì nút thứ hai **không ghi đè `formmethod`**.
- Cả hai vẫn phải tuân theo kiểm tra ràng buộc của ô `reportName` khi không có thuộc tính bỏ qua kiểm tra.

### 4.1. URL tương đối và tuyệt đối

Giống như các URL khác trong HTML, `formaction` có thể là đường dẫn từ gốc website, URL tương đối hoặc URL tuyệt đối:

```html
<button type="submit" formaction="/don-hang/luu">Lưu</button>
<button type="submit" formaction="xem-truoc">Xem trước</button>
<button type="submit" formaction="https://example.org/nhan">Gửi ra ngoài</button>
```

Ví dụ cuối chỉ minh họa cú pháp, **không phải khuyến nghị gửi dữ liệu người dùng đến dịch vụ bên ngoài**. Trình duyệt phân giải URL tương đối theo URL cơ sở của tài liệu (có thể chịu ảnh hưởng của `<base>`). Hãy kiểm tra đường dẫn trên môi trường triển khai thật.

**Cảnh báo về dữ liệu:** một nút có `formaction` trỏ tới origin khác có thể gửi dữ liệu biểu mẫu tới máy chủ khác. Việc thay đổi đích không tạo ra cơ chế xin phép hoặc lọc thông tin nhạy cảm mặc định. Chỉ dùng endpoint đáng tin cậy, đánh giá dữ liệu sẽ được gửi và dùng HTTPS ở môi trường thật.

### 4.2. Một nút “Xem trước” vẫn cần server thực hiện chức năng

`formaction="/bao-cao/xem-truoc"` chỉ điều hướng yêu cầu tới đích đó. Nó **không tự biến nội dung thành trang xem trước**. Server phải xử lý dữ liệu và trả về phản hồi phù hợp; nếu endpoint không tồn tại, người dùng có thể nhận trang lỗi.

## 5. `formmethod`: ghi đè GET, POST hoặc hành vi dialog

`formmethod` ghi đè `method` trên form đối với lần gửi bằng nút đó. Hai phương thức HTTP chính của biểu mẫu thông thường là **GET** và **POST**.

| Phương thức | Nơi dữ liệu biểu mẫu thường được đưa vào | Nên dùng cho | Không nên dùng cho |
|---|---|---|---|
| `get` | Tham số **query string** của URL. | Tìm kiếm, lọc, điều hướng đến kết quả không thay đổi trạng thái server. | Mật khẩu, dữ liệu nhạy cảm, xóa/sửa dữ liệu. |
| `post` | **Phần thân yêu cầu** HTTP theo kiểu mã hóa. | Tạo, cập nhật, gửi dữ liệu hoặc tệp. | Các hành động tìm kiếm đơn giản chỉ cần một URL chia sẻ được, nếu không có lý do riêng. |
| `dialog` | **Không gửi yêu cầu HTTP** theo cơ chế submit dialog. | Đóng hộp thoại `<dialog>` theo cơ chế native. | Thay GET/POST khi thật sự cần gửi dữ liệu lên server. |

Lưu ý: POST **không tự mã hóa bí mật** và không thay thế HTTPS. Dữ liệu GET có thể nằm trong URL, lịch sử trình duyệt, nhật ký server hoặc vị trí khác nơi URL được xử lý. Những trường hợp cần bảo vệ thông tin phải được thiết kế tổng thể, không chỉ đổi từ GET sang POST.

### 5.1. Dùng GET cho nút xem danh sách theo bộ lọc

```html
<form action="/bao-cao/tao" method="post">
  <label for="thang">Tháng báo cáo</label>
  <select id="thang" name="month">
    <option value="10">Tháng 10</option>
    <option value="11">Tháng 11</option>
    <option value="12">Tháng 12</option>
  </select>

  <button type="submit">Tạo báo cáo mới</button>

  <button
    type="submit"
    formaction="/bao-cao/danh-sach"
    formmethod="get">
    Xem danh sách theo tháng
  </button>
</form>
```

Nếu chọn **Tháng 11**:

- Nút **Tạo báo cáo mới** dùng POST đến `/bao-cao/tao`.
- Nút **Xem danh sách theo tháng** dùng GET đến `/bao-cao/danh-sach` với query có thể là `?month=11`.

Đây là ví dụ có cùng dữ liệu `month` nhưng hai mục đích khác nhau. Server cần giữ đúng ngữ nghĩa: **GET chỉ truy xuất danh sách**, không tạo, cập nhật hoặc xóa dữ liệu.

### 5.2. `formmethod="dialog"` là trường hợp đặc biệt

Nếu form nằm trong một `<dialog>`, nút có thể dùng `formmethod="dialog"` để đóng dialog thay vì gửi HTTP:

```html
<dialog id="xac-nhan">
  <form action="/don-hang/tao" method="post">
    <p>Bạn có muốn đóng hộp thoại này?</p>

    <button type="submit" formmethod="dialog" value="cancel">
      Đóng
    </button>
    <button type="submit">
      Gửi đơn hàng
    </button>
  </form>
</dialog>

<button type="button" id="mo-xac-nhan">Mở hộp thoại</button>

<script>
  const dialog = document.getElementById("xac-nhan");
  document.getElementById("mo-xac-nhan")
    .addEventListener("click", () => dialog.showModal());
</script>
```

Nút **Đóng** sử dụng cơ chế dialog, không tạo yêu cầu gửi tới `/don-hang/tao`. Nút **Gửi đơn hàng** kế thừa POST. Đây là ví dụ về cú pháp và hành vi cơ bản; trong ứng dụng thật, nếu việc gửi hoàn tất cần đóng dialog, ứng dụng còn phải xử lý phản hồi thích hợp.

**Không** dùng `formmethod="put"`, `patch` hoặc `delete` với kỳ vọng form HTML hỗ trợ các phương thức HTTP đó trực tiếp. Các giá trị chuẩn dùng cho cơ chế submit ở đây là `get`, `post` và `dialog`; nếu hệ thống cần PUT/PATCH/DELETE, phải thiết kế giao thức và cách gửi phù hợp riêng (chẳng hạn qua JavaScript hoặc quy ước server).

## 6. `formenctype`: chọn cách mã hóa dữ liệu gửi

`formenctype` ghi đè `enctype` của form cho lần submit tương ứng. Thuộc tính này **chủ yếu có ý nghĩa khi gửi POST**, bởi GET thông thường biểu diễn các cặp tên–giá trị trong query URL.

Các giá trị thường gặp:

| Giá trị | Đặc điểm | Trường hợp |
|---|---|---|
| `application/x-www-form-urlencoded` | Các cặp tên–giá trị được mã hóa theo định dạng biểu mẫu URL-encoded; đây là mặc định phổ biến. | Biểu mẫu văn bản đơn giản. |
| `multipart/form-data` | Mỗi trường có một phần riêng trong thân yêu cầu; phù hợp để gửi **dữ liệu tệp**. | Biểu mẫu có `<input type="file">` và thực sự tải tệp lên server. |
| `text/plain` | Biểu diễn văn bản đơn giản, không phải định dạng an toàn/tiện lợi cho xử lý form thông thường. | Hiếm khi phù hợp cho hệ thống thật; chỉ dùng khi có yêu cầu tương thích cụ thể. |

### 6.1. Ví dụ: nút gửi tệp dùng `multipart/form-data`

```html
<form action="/ho-so/luu-mo-ta"
      method="post"
      enctype="application/x-www-form-urlencoded">
  <label for="mo-ta-ho-so">Mô tả hồ sơ</label>
  <textarea id="mo-ta-ho-so" name="description"></textarea>

  <label for="tep-ho-so">Tệp đính kèm</label>
  <input id="tep-ho-so" name="attachment" type="file">

  <button type="submit">
    Lưu mô tả, không tải tệp lên
  </button>

  <button
    type="submit"
    formaction="/ho-so/tai-len"
    formmethod="post"
    formenctype="multipart/form-data">
    Tải hồ sơ kèm tệp lên
  </button>
</form>
```

Hai nút được **đặt tên theo chức năng cụ thể**:

- **Lưu mô tả, không tải tệp lên**: sử dụng cách mã hóa URL-encoded của form. Trong kiểu mã hóa này, tệp **không được truyền lên dưới dạng nội dung nhị phân của tệp**; vì thế không được dùng nút này để hứa đã tải tệp thành công.
- **Tải hồ sơ kèm tệp lên**: gửi POST với `multipart/form-data`, cho phép trình duyệt gửi nội dung tệp được chọn. Server ở `/ho-so/tai-len` phải có chức năng nhận, kiểm tra kích thước, loại tệp, quyền người dùng và lưu trữ an toàn.

Đây là ví dụ có chủ đích để thấy **`formenctype` thật sự thay đổi**. Trong ứng dụng mà **mọi nút đều phải gửi tệp**, cách rõ ràng hơn là đặt `enctype="multipart/form-data"` trên form và không cần lặp ở từng nút.

### 6.2. Không dùng `formenctype` để đổi cách GET truyền dữ liệu

```html
<button type="submit"
        formmethod="get"
        formenctype="multipart/form-data">
  Lọc kết quả
</button>
```

Mẫu này gây hiểu nhầm: việc thêm `formenctype="multipart/form-data"` **không biến yêu cầu GET thành tải tệp lên**. Với GET thông thường, dữ liệu biểu mẫu được mã hóa vào URL theo cơ chế query. Nếu cần truyền nội dung tệp, hãy sử dụng POST cùng `multipart/form-data`.

### 6.3. Có cần tự đặt header `Content-Type` không?

Với form HTML gửi bằng cơ chế native, trình duyệt tự tạo request theo kiểu mã hóa đã khai báo, bao gồm thông tin cần thiết như boundary của `multipart/form-data`. Bạn **không cần JavaScript để tự ghép request** trong ví dụ này. Nếu sau này gửi bằng `fetch` và `FormData`, không nên tự đặt một `Content-Type: multipart/form-data` thiếu boundary; hãy để trình duyệt thiết lập header tương ứng.

## 7. `formtarget`: nơi hiển thị phản hồi

`formtarget` ghi đè `target` của form, xác định **ngữ cảnh duyệt** nơi phản hồi của lần gửi được mở.

| Giá trị | Ý nghĩa thường gặp |
|---|---|
| `_self` | Hiển thị trong ngữ cảnh duyệt hiện tại. |
| `_blank` | Mở trong ngữ cảnh duyệt mới, thường là tab mới. |
| `_parent` | Nhắm tới ngữ cảnh cha khi biểu mẫu nằm trong iframe; nếu không có cha phù hợp thì gần với `_self`. |
| `_top` | Nhắm tới ngữ cảnh duyệt cấp cao nhất. |
| Một tên ngữ cảnh duyệt hợp lệ | Nhắm tới ngữ cảnh có tên tương ứng nếu được phép. |

Ví dụ:

```html
<form action="/bao-cao/tao" method="post" target="_self">
  <label for="ten">Tên báo cáo</label>
  <input id="ten" name="title" required>

  <button type="submit">Tạo báo cáo</button>

  <button
    type="submit"
    formaction="/bao-cao/xem-truoc"
    formtarget="_blank">
    Xem trước báo cáo (tab mới)
  </button>
</form>
```

Nút **Tạo báo cáo** dùng ngữ cảnh hiện tại; nút **Xem trước** yêu cầu mở phản hồi trong ngữ cảnh mới. `formtarget` **không phải cơ chế gửi nền**: nếu server mất nhiều thời gian phản hồi, ngữ cảnh mới vẫn có thể đang tải.

### 7.1. Thông báo trước khi mở tab mới

Việc bất ngờ mở tab/cửa sổ có thể làm người dùng mất phương hướng. Nhãn “Xem trước báo cáo (tab mới)” giúp thông báo hành vi, đặc biệt với người dùng công nghệ hỗ trợ.

Không coi `formtarget="_blank"` là yêu cầu bắt buộc của chức năng xem trước. Nếu không có lý do rõ ràng, hiển thị kết quả trong cùng tab có thể đơn giản hơn. Khi chọn mở ngữ cảnh mới, hãy kiểm tra hành vi focus, thao tác quay lại và chính sách của trình duyệt.

### 7.2. Đừng nhầm tên tùy ý với từ khóa đặc biệt

`formtarget="blank"` (không có dấu gạch dưới) không giống `formtarget="_blank"`. Chuỗi `blank` là tên ngữ cảnh thông thường, còn `_blank` là từ khóa đặc biệt yêu cầu ngữ cảnh mới.

Nếu nhắm tới iframe hoặc cửa sổ có tên, cần kiểm tra quyền điều hướng và hành vi thực tế; chính sách sandbox/iframe có thể hạn chế việc chuyển hướng hoặc mở cửa sổ.

## 8. Ví dụ tổng hợp: ba nút và bốn thuộc tính ghi đè

Mẫu sau mô phỏng việc quản lý hồ sơ học tập. Người dùng có thể **Lưu hồ sơ**, **Xem trước chỉ phần mô tả trong tab mới** hoặc **Lưu bản nháp chưa đầy đủ**.

Để việc ghi đè `formenctype` có ý nghĩa, nút xem trước được thiết kế rõ ràng là **không tải nội dung tệp lên**; nó chỉ gửi dữ liệu văn bản để server dựng bản xem trước. Nếu muốn bản xem trước bao gồm chính tệp được chọn, hãy dùng `multipart/form-data` và xử lý file an toàn ở server.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Gửi hồ sơ học tập</title>
  <style>
    main { max-width: 42rem; margin-inline: auto; padding: 1rem; }
    .field { margin-block: 1rem; }
    label { display: block; margin-block-end: 0.35rem; }
    input, textarea, button { font: inherit; }
    input[type="text"], textarea {
      box-sizing: border-box;
      display: block;
      width: 100%;
      padding: 0.5rem;
    }
    .actions { display: flex; gap: 0.5rem; flex-wrap: wrap; }
    :focus-visible { outline: 3px solid currentColor; outline-offset: 2px; }
  </style>
</head>
<body>
  <main>
    <h1>Gửi hồ sơ học tập</h1>
    <p>
      Điền tiêu đề và mô tả. Bạn có thể lưu bản nháp,
      xem trước nội dung văn bản hoặc nộp kèm tệp.
    </p>

    <form
      id="ho-so"
      action="/ho-so/nop"
      method="post"
      enctype="multipart/form-data"
      target="_self">

      <div class="field">
        <label for="ho-so-title">Tiêu đề hồ sơ (bắt buộc khi nộp)</label>
        <input id="ho-so-title"
               name="title"
               type="text"
               required>
      </div>

      <div class="field">
        <label for="ho-so-description">Mô tả hồ sơ</label>
        <textarea id="ho-so-description"
                  name="description"
                  rows="5"></textarea>
      </div>

      <div class="field">
        <label for="ho-so-file">Tệp đính kèm (nếu có)</label>
        <input id="ho-so-file"
               name="attachment"
               type="file">
      </div>

      <div class="actions">
        <button type="submit" name="intent" value="submit">
          Nộp hồ sơ kèm tệp
        </button>

        <button
          type="submit"
          name="intent"
          value="preview"
          formaction="/ho-so/xem-truoc-van-ban"
          formmethod="post"
          formenctype="application/x-www-form-urlencoded"
          formtarget="_blank">
          Xem trước mô tả (tab mới, không gửi tệp)
        </button>

        <button
          type="submit"
          name="intent"
          value="draft"
          formaction="/ho-so/luu-nhap"
          formmethod="post"
          formnovalidate>
          Lưu bản nháp
        </button>
      </div>
    </form>
  </main>
</body>
</html>
```

### 8.1. Mỗi nút thực sự dùng cấu hình nào?

| Nút được kích hoạt | URL | Method | Enctype | Target | Kiểm tra HTML mặc định |
|---|---|---|---|---|---|
| Nộp hồ sơ kèm tệp | `/ho-so/nop` | POST | `multipart/form-data` | `_self` | Có. |
| Xem trước mô tả | `/ho-so/xem-truoc-van-ban` | POST | `application/x-www-form-urlencoded` | `_blank` | Có. |
| Lưu bản nháp | `/ho-so/luu-nhap` | POST | `multipart/form-data` | `_self` | **Bỏ qua kiểm tra ràng buộc native** nhờ `formnovalidate`. |

Mẫu này cho thấy:

1. Nút **Nộp hồ sơ kèm tệp** không ghi đè gì: dùng toàn bộ cấu hình form.
2. Nút **Xem trước mô tả** ghi đè **đủ bốn thuộc tính** và nêu rõ trong nhãn rằng **không gửi nội dung tệp**. Với URL-encoded, đừng coi tệp đã được tải lên.
3. Nút **Lưu bản nháp** đổi đích URL nhưng vẫn kế thừa phương thức, kiểu mã hóa và target. `formnovalidate` cho phép nhấn dù tiêu đề bắt buộc chưa có; **server phải chấp nhận bản nháp thiếu trường nhưng vẫn kiểm tra dữ liệu và quyền người dùng**.
4. Các nút có `name="intent"` và giá trị khác nhau; máy chủ có thể biết ý định gửi nếu nhận được cặp đó.
5. Các URL và endpoint chỉ minh họa. HTML không tạo sẵn chức năng lưu, xem trước, xử lý tệp hay bảo vệ dữ liệu nếu server chưa được triển khai.

### 8.2. Các trường hợp cần phân biệt

- Nếu form có `novalidate`, kiểm tra ràng buộc HTML bị bỏ qua cho **toàn form**, không chỉ một nút.
- Nếu một nút có `formnovalidate`, việc bỏ qua kiểm tra chỉ áp dụng cho **lần submit thông qua nút đó**, không tự áp dụng cho mọi nút khác.
- Bỏ qua kiểm tra HTML **không bỏ qua kiểm tra server**. Ngay cả một bản nháp cũng cần được xử lý an toàn.
- Nút “Xem trước mô tả” trong ví dụ vẫn yêu cầu tiêu đề, vì **không** có `formnovalidate`.
- Nếu tệp đính kèm là dữ liệu bắt buộc cho thao tác “Nộp”, cần thiết kế ràng buộc rõ ràng. Không nên thêm `required` vào trường file rồi kỳ vọng nút xem trước văn bản được miễn kiểm tra tự nhiên; nó cũng sẽ bị kiểm tra trừ khi có cách xử lý riêng phù hợp. Ví dụ trên giữ file **tùy chọn**.

## 9. Kiểm tra nút gửi bằng JavaScript và Developer Tools

Mặc dù các thuộc tính ghi đè hoạt động **không cần JavaScript**, JavaScript hữu ích để **quan sát** điều gì đã xảy ra.

### 9.1. Biết nút nào đã kích hoạt: `SubmitEvent.submitter`

Dùng với form có `id="ho-so"` từ mục 8:

```js
const form = document.getElementById("ho-so");

form.addEventListener("submit", (event) => {
  const button = event.submitter;

  console.log("Nút kích hoạt:", button?.textContent.trim());
  console.log("Ý định:", button?.value);
  console.table([{
    actionMacDinh: form.getAttribute("action"),
    actionGhiDe: button?.getAttribute("formaction") ?? "(kế thừa)",
    methodMacDinh: form.getAttribute("method"),
    methodGhiDe: button?.getAttribute("formmethod") ?? "(kế thừa)",
    enctypeMacDinh: form.getAttribute("enctype"),
    enctypeGhiDe: button?.getAttribute("formenctype") ?? "(kế thừa)",
    targetMacDinh: form.getAttribute("target"),
    targetGhiDe: button?.getAttribute("formtarget") ?? "(kế thừa)",
    boQuaKiemTra: button?.hasAttribute("formnovalidate") ?? false
  }]);
});
```

`event.submitter` tham chiếu **nút gửi thực sự kích hoạt lần submit** khi sự kiện có submitter. Không nên đoán nút được dùng bằng cách lấy nút submit đầu tiên trong DOM.

**Lưu ý:** đoạn mã chỉ ghi thông tin và cho phép tiếp tục gửi form. Trình duyệt có thể điều hướng ngay sau đó nên Console có thể bị xóa; bật **Preserve log** trong DevTools hoặc chạy trên endpoint thực hành. Nếu validation native chặn gửi, sự kiện `submit` sẽ **không phát** cho lần thử bị chặn đó.

### 9.2. Sự khác nhau giữa `requestSubmit()` và `submit()`

Nếu thực sự cần kích hoạt gửi bằng JavaScript, hãy phân biệt:

```js
const form = document.getElementById("ho-so");
const previewButton = form.querySelector('button[value="preview"]');

// Gần với việc kích hoạt nút gửi đã chọn:
form.requestSubmit(previewButton);
```

`requestSubmit(previewButton)` sử dụng **nút submit được chỉ định**, thực hiện cơ chế kiểm tra ràng buộc phù hợp và có sự kiện submit nếu được phép gửi. Vì thế, nó giúp giữ các ghi đè của nút xem trước.

Ngược lại:

```js
// Chỉ để minh họa sự khác nhau, KHÔNG phải cách ưu tiên:
form.submit();
```

`form.submit()` gửi trực tiếp theo cơ chế khác: **không chạy kiểm tra ràng buộc tương tác thông thường và không phát sự kiện submit**. Nó cũng không dùng một nút submit được chỉ định làm submitter để áp dụng ghi đè riêng của nút đó. Vì vậy, dùng `submit()` thay cho thao tác nhấn nút có thể khiến dữ liệu đi **sai endpoint hoặc sai cấu hình** so với dự kiến.

Nếu gọi `requestSubmit()` **không truyền nút**, đừng giả định trình duyệt sẽ tự chọn nút “Xem trước”. Khi cần ghi đè cụ thể, **truyền đúng nút submit** vào hàm.

### 9.3. Đọc dữ liệu được gửi bằng `FormData`

```js
const form = document.getElementById("ho-so");
const preview = form.querySelector('button[value="preview"]');

const data = new FormData(form, preview);

console.log([...data.entries()]);
```

Với môi trường hỗ trợ **constructor nhận submitter**, `new FormData(form, preview)` cho phép quan sát tập dữ liệu gồm cả nút gửi đang xét (nếu nút có `name`). Đừng hiểu nhầm: **FormData chỉ mô tả các cặp dữ liệu form**, không quyết định phương thức GET/POST, URL đích, kiểu mã hóa của một lần gửi native hoặc nơi phản hồi được hiển thị.

Nếu môi trường chưa hỗ trợ tham số submitter, có thể dùng `new FormData(form)` để kiểm tra các trường cơ bản và xem `event.submitter` trong sự kiện submit. Không dùng `FormData` như bằng chứng một nút ghi đè đã được áp dụng lên request; hãy kiểm tra Network.

### 9.4. Quan sát Network để xác nhận

Quy trình:

1. Mở **Developer Tools → Network**, bật **Preserve log** nếu cần giữ request sau điều hướng.
2. Điền trường bắt buộc bằng dữ liệu **giả định, không nhạy cảm**.
3. Nhấn từng nút submit trong các lượt thử riêng; ghi lại **Request URL**, **Request Method**, **Request Headers/Content-Type**, **Payload/Form Data** và trang nhận phản hồi.
4. Với nút xem trước, kiểm tra request gửi POST đến `/ho-so/xem-truoc-van-ban` theo URL-encoded và phản hồi mở ở ngữ cảnh mới.
5. Với nút nộp, kiểm tra POST dùng multipart; nếu chọn tệp, xem dữ liệu file có thực sự xuất hiện trong cấu trúc request không (không dùng tệp chứa bí mật trong môi trường học).
6. Với nút lưu nháp, để trống trường `title` và xem request có được gửi không; sau đó thử nút nộp để so sánh cơ chế kiểm tra ràng buộc.
7. Kiểm tra phản hồi từ server; một request được gửi **không đồng nghĩa** dữ liệu đã được lưu thành công.

## 10. Những lỗi dễ gặp và cách sửa

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đặt `formaction` trên `<button type="button">` rồi mong form được gửi | Nút thường không tự kích hoạt submit. | Dùng `type="submit"` nếu đó là thao tác gửi. |
| Quên `type` trên nút phụ ở trong form | Nút có thể mặc định là submit và gửi dữ liệu ngoài ý muốn. | Ghi tường minh `type="button"` hoặc `type="submit"`. |
| Tưởng `formaction` đổi vĩnh viễn `action` của form | Nhầm cấu hình theo từng lượt gửi với thuộc tính form. | Hiểu ghi đè chỉ áp dụng cho submitter đó. |
| Dùng `formmethod="put"` hoặc `delete` | Không phải giá trị submit HTML tiêu chuẩn để thực hiện PUT/DELETE. | Dùng GET/POST/dialog đúng mục đích; tích hợp giao thức khác khi cần. |
| Dùng GET cho thao tác xóa hay sửa dữ liệu | URL GET có thể bị truy cập ngoài ý muốn, sai ngữ nghĩa HTTP. | Dùng POST cho thao tác thay đổi trạng thái và xác thực phía server. |
| Gửi mật khẩu hoặc dữ liệu nhạy cảm với `formmethod="get"` | Dữ liệu có thể lộ trong URL và log. | Dùng POST qua HTTPS và áp dụng biện pháp bảo vệ phù hợp. |
| Có input file nhưng gửi `application/x-www-form-urlencoded` và tưởng nội dung tệp đã được tải | Bytes của tệp không được truyền như multipart file. | Dùng POST + `multipart/form-data` cho thao tác tải tệp. |
| Dùng `formenctype="multipart/form-data"` với GET và tưởng upload sẽ hoạt động | Kiểu mã hóa này không làm GET trở thành request tải tệp. | Dùng POST khi gửi dữ liệu tệp. |
| Dùng `formtarget="blank"` thay vì `_blank` | `blank` là tên ngữ cảnh, không phải từ khóa mở ngữ cảnh mới. | Dùng `formtarget="_blank"` khi thật sự cần. |
| Mở tab mới nhưng nhãn nút không nói trước | Người dùng có thể mất phương hướng. | Ghi rõ “(tab mới)” trong tên nút khi phù hợp. |
| Dùng `formnovalidate` cho nút nộp chính rồi coi như không cần kiểm tra | Client không kiểm tra ràng buộc, server vẫn có nguy cơ nhận dữ liệu sai. | Dùng bỏ qua xác thực cho trường hợp đặc biệt như lưu nháp; luôn kiểm tra server. |
| Gọi `form.submit()` để giả lập nút xem trước | Bỏ qua cơ chế submitter, validation và submit event. | Dùng thao tác nhấn nút thật hoặc `requestSubmit(previewButton)`. |
| Cho rằng chỉ cần đổi URL là endpoint sẽ tự tạo bản xem trước | HTML chỉ gửi request, không tạo chức năng server. | Triển khai endpoint và xử lý phản hồi thật. |
| Gửi dữ liệu nhạy cảm đến URL ngoài qua `formaction` mà không đánh giá | Có thể làm lộ thông tin cho origin khác. | Giới hạn đích tin cậy; kiểm tra URL và dữ liệu. |
| Chỉ dùng JS để thay `form.action` ngay trước submit | Dễ tạo trạng thái khó kiểm thử, mất hành vi khi script lỗi. | Ưu tiên các thuộc tính ghi đè HTML trên nút khi phù hợp. |
| Nhìn vào `form.method` rồi kết luận phương thức request thực tế | Nút có thể ghi đè bằng `formmethod`. | Kiểm tra submitter và Network. |

## 11. Thiết kế truy cập được và hoạt động khi lỗi tải

### 11.1. Mỗi nút phải nói rõ hành động

Trong ví dụ nhiều nút, các tên **“Gửi”**, **“Gửi”**, **“Gửi”** không cho biết sự khác biệt. Hãy đặt tên như:

```html
<button type="submit">Lưu báo cáo</button>
<button type="submit"
        formaction="/bao-cao/xem-truoc"
        formtarget="_blank">
  Xem trước báo cáo (tab mới)
</button>
<button type="submit"
        formaction="/bao-cao/luu-nhap"
        formnovalidate>
  Lưu bản nháp
</button>
```

Văn bản trong `<button>` thường tạo **tên truy cập** cho nút. Ô nhập vẫn cần nhãn `<label>` và khi cần `aria-describedby` cho hướng dẫn hay lỗi. Bốn thuộc tính ghi đè **không thay cho nhãn hoặc thông báo lỗi**.

### 11.2. Bàn phím và gửi ngầm định

- Dùng `Tab` để chuyển focus tới các nút.
- Dùng `Enter` hoặc `Space` để kích hoạt nút submit phù hợp.
- Khi nhấn `Enter` trong một ô văn bản, trình duyệt có thể thực hiện **implicit submission** thông qua nút gửi mặc định của form tùy cấu trúc và tình huống. Vì vậy, **đừng giả định người dùng sẽ luôn chủ động nhấp nút thứ hai**.
- Nếu form có hành động thay đổi dữ liệu nghiêm trọng, hãy sắp xếp nút mặc định có ý nghĩa, đặt nhãn rõ ràng và có bước xác nhận khi cần.
- Nút `disabled` không thể được kích hoạt như nút bình thường; không dùng trạng thái disabled mà không giải thích vì sao thao tác không khả dụng.

### 11.3. Tách tác dụng của HTML và server

Các ghi đè trên nút gửi là **hành vi HTML native**:

- Trình duyệt vẫn có thể chọn đích, phương thức, kiểu mã hóa và target mà không cần JavaScript.
- Form vẫn có thể kiểm tra `required`, `type="email"` và các ràng buộc gốc khi phù hợp.
- Nếu endpoint bị lỗi mạng, dữ liệu **chưa chắc đã lưu**; cần thông báo kết quả thành công/thất bại đáng tin cậy từ hệ thống.
- Cần xử lý phiên đăng nhập, quyền, CSRF, xác thực và dữ liệu file ở **server**, không chỉ dựa vào HTML.
- Các nút mở tab mới không tạo cơ chế retry hoặc lưu offline; người dùng vẫn cần cách biết kết quả thao tác.

### 11.4. Không dựa vào CSS để xác định nút hành động

CSS có thể làm một nút xanh và nút khác xám, nhưng màu không cho biết đủ chức năng cho mọi người dùng. Nội dung chữ và phần tử `button` cần mang ngữ nghĩa đúng, vẫn phân biệt được khi CSS không tải.

## 12. Bài tập thực hành

### Bài 1 — Chọn đích gửi theo nút

Một biểu mẫu có hai trường `title` và `description`, cần:

- Nút **“Lưu bài viết”**: POST đến `/bai-viet/luu`.
- Nút **“Xem trước bài viết”**: POST đến `/bai-viet/xem-truoc`, mở kết quả trong tab mới.

Yêu cầu: viết một `<form>` có cấu hình mặc định cho “Lưu” và chỉ thêm những thuộc tính ghi đè cần thiết cho “Xem trước”. Đặt nhãn cho hai ô, dùng `type="submit"` và giải thích thuộc tính nào được kế thừa.

### Bài 2 — Phân biệt GET và POST

Một trang cho phép chọn `year` trong select và có hai thao tác:

1. **“Xem báo cáo năm”**: GET đến `/bao-cao/danh-sach`.
2. **“Tạo báo cáo lưu trên server”**: POST đến `/bao-cao/tao`.

Hãy viết form mặc định GET cho việc xem, sau đó tạo nút thứ hai với `formaction` và `formmethod` phù hợp. Cho biết nếu chọn năm 2026 thì URL truy vấn khi nhấn nút xem sẽ chứa tham số nào.

### Bài 3 — Ghi đè kiểu mã hóa khi tải tệp

Một form có ô `name="description"` và `<input type="file" name="attachment">`. Mặc định, nút **“Lưu mô tả”** gửi POST URL-encoded đến `/tep/luu-mo-ta`. Nút **“Tải tệp lên”** phải gửi POST multipart đến `/tep/upload`.

Hãy viết form và hai nút submit. Nêu rõ nút nào **thực sự tải nội dung tệp** và vì sao. Không dùng GET để upload.

### Bài 4 — Tìm lỗi trong cấu hình

Xét đoạn HTML:

```html
<form action="/tai-lieu/luu" method="post">
  <label for="ten">Tên tài liệu</label>
  <input id="ten" name="title" required>

  <button type="button"
          formaction="/tai-lieu/xem-truoc"
          formtarget="blank">
    Xem trước
  </button>

  <button type="submit"
          formaction="/tai-lieu/xoa"
          formmethod="get">
    Xóa tài liệu
  </button>
</form>
```

Hãy chỉ ra ít nhất **ba vấn đề** và sửa để:

- Nút xem trước thực sự gửi form và mở phản hồi trong ngữ cảnh mới.
- Nút xóa không sử dụng GET để thay đổi dữ liệu server.
- Tên nút mô tả rõ hậu quả của thao tác.

### Bài 5 — Kiểm tra bằng DevTools

Tạo form từ ví dụ mục 8 trên môi trường thực hành có endpoint phù hợp. Với mỗi nút:

1. Dùng `event.submitter` để đọc nút đang gửi.
2. Kiểm tra **URL**, **method**, **Content-Type**, **payload** trong Network.
3. Để trống tiêu đề và thử lần lượt “Nộp” rồi “Lưu nháp”: ràng buộc HTML có áp dụng khác nhau không?
4. Với “Xem trước”, quan sát tab mới và xác nhận **không có nội dung tệp được gửi** trong request URL-encoded.
5. Tắt JavaScript, lặp lại kiểm tra các nút.
6. Mô tả vì sao yêu cầu gửi thành công ở phía trình duyệt chưa đủ chứng minh dữ liệu đã được server lưu.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:**

```html
<form action="/bai-viet/luu" method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title" required>

  <label for="description">Mô tả</label>
  <textarea id="description" name="description"></textarea>

  <button type="submit">Lưu bài viết</button>
  <button type="submit"
          formaction="/bai-viet/xem-truoc"
          formtarget="_blank">
    Xem trước bài viết (tab mới)
  </button>
</form>
```

Nút xem trước ghi đè URL và target, **kế thừa POST và kiểu mã hóa** của form.

**Bài 2:**

```html
<form action="/bao-cao/danh-sach" method="get">
  <label for="year">Năm báo cáo</label>
  <select id="year" name="year">
    <option value="2025">2025</option>
    <option value="2026">2026</option>
  </select>

  <button type="submit">Xem báo cáo năm</button>
  <button type="submit"
          formaction="/bao-cao/tao"
          formmethod="post">
    Tạo báo cáo mới
  </button>
</form>
```

Chọn 2026 và nhấn nút xem tạo truy vấn như `/bao-cao/danh-sach?year=2026`, nếu không có tham số khác.

**Bài 3:**

```html
<form action="/tep/luu-mo-ta" method="post"
      enctype="application/x-www-form-urlencoded">
  <label for="mo-ta">Mô tả</label>
  <input id="mo-ta" name="description">

  <label for="tep-dinh-kem">Tệp đính kèm</label>
  <input id="tep-dinh-kem" name="attachment" type="file">

  <button type="submit">Lưu mô tả, không tải tệp</button>
  <button type="submit"
          formaction="/tep/upload"
          formenctype="multipart/form-data">
    Tải tệp lên
  </button>
</form>
```

Nút upload sử dụng POST kế thừa và multipart ghi đè để gửi nội dung tệp. Nút lưu mô tả theo URL-encoded **không tải nội dung tệp**; server phải xử lý hai endpoint theo cách tương ứng.

**Bài 4:** `type="button"` không tự gửi form; `formtarget="blank"` không giống `_blank`; dùng GET để xóa là không phù hợp; cần tên và/hoặc xác nhận hậu quả xóa. Một hướng sửa:

```html
<form action="/tai-lieu/luu" method="post">
  <label for="ten">Tên tài liệu</label>
  <input id="ten" name="title" required>

  <button type="submit"
          formaction="/tai-lieu/xem-truoc"
          formtarget="_blank">
    Xem trước tài liệu (tab mới)
  </button>

  <button type="submit"
          formaction="/tai-lieu/xoa"
          formmethod="post">
    Xóa tài liệu
  </button>
</form>
```

Trong hệ thống thực, server còn phải kiểm tra quyền, bảo vệ chống CSRF và thực hiện xác nhận phù hợp trước khi xóa.

**Bài 5:** Các request và phản hồi phụ thuộc endpoint thật, không phải mọi ví dụ URL đều có sẵn. Nút nộp bắt buộc có `title` do `required`, còn nút lưu nháp bỏ qua kiểm tra ràng buộc native nhờ `formnovalidate`. Nút xem trước dùng POST URL-encoded đến URL riêng, mở phản hồi trong tab mới và **không gửi nội dung nhị phân của tệp**. Server vẫn cần xác thực, kiểm tra, xử lý trạng thái và trả thông báo thành công/thất bại.

</details>

## 13. Ghi nhớ và tài liệu tham khảo

- Bốn thuộc tính **`formaction`, `formmethod`, `formenctype`, `formtarget`** ghi đè tương ứng **`action`, `method`, `enctype`, `target` của form**, **theo nút submit được dùng**.
- Nút `type="button"` không tự submit; ưu tiên `type="submit"` tường minh cho nút gửi và dùng tên nút diễn đạt ý định.
- **GET** phù hợp cho truy vấn an toàn, chia sẻ được bằng URL; **POST** thường phù hợp với hành động thay đổi trạng thái và dữ liệu nhạy cảm hơn. Bất kể method nào, HTTPS và xử lý server vẫn cần thiết.
- Tải nội dung file bằng form native nên dùng **POST + `multipart/form-data`**; `formenctype` không làm GET trở thành cơ chế upload.
- `formtarget="_blank"` yêu cầu mở phản hồi trong ngữ cảnh mới; nên cho người dùng biết trước. `formnovalidate` cho phép một nút bỏ qua kiểm tra ràng buộc **HTML**, không miễn kiểm tra server.
- Khi cần gửi theo nút cụ thể từ JavaScript, ưu tiên `requestSubmit(button)` thay vì `form.submit()`. Dùng `SubmitEvent.submitter` và Network để xác nhận nút, URL, phương thức và payload.
- Cấu trúc HTML có nhãn và hành động rõ nghĩa vẫn có thể hoạt động khi JavaScript không tải, **nếu server có endpoint xử lý thật**. Người gửi không nên coi request thành công nghĩa là dữ liệu đã được chấp nhận hoặc lưu.

Tài liệu tham khảo:

- [HTML Standard — The form element](https://html.spec.whatwg.org/multipage/forms.html#the-form-element)
- [HTML Standard — The button element](https://html.spec.whatwg.org/multipage/form-elements.html#the-button-element)
- [HTML Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission)
- [MDN — `<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button)
- [MDN — `<form>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form)
- [MDN — `HTMLFormElement.requestSubmit()`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit)
- [MDN — `SubmitEvent.submitter`](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter)
