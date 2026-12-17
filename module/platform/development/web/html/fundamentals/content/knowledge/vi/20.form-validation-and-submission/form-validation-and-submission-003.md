# Hiển thị lỗi ở từng trường và phần tổng hợp lỗi

Trong chương **Xác thực và gửi biểu mẫu** của học phần **WEB_HTML**, chúng ta sẽ thiết kế cách thông báo lỗi để người dùng biết **biểu mẫu đang sai ở đâu, vì sao sai và cần làm gì để sửa**. Một biểu mẫu có thể bị từ chối bởi kiểm tra HTML trong trình duyệt hoặc bởi máy chủ sau khi gửi. Trong cả hai trường hợp, chỉ đổi viền trường sang màu đỏ hay hiện thông báo chung “Dữ liệu không hợp lệ” thường chưa đủ.

Một cách tổ chức hữu ích là kết hợp **thông báo lỗi ngay tại từng trường** với **phần tổng hợp lỗi** gần đầu biểu mẫu. Thông báo tại trường giúp sửa chính xác; phần tổng hợp giúp biết còn bao nhiêu vấn đề và chuyển nhanh tới từng vị trí. Hai lớp này bổ sung cho nhau, nhất là với biểu mẫu dài, nhiều phần hoặc khi người dùng phóng to màn hình.

Bài học nằm trong phạm vi **WEB_HTML**: tài liệu HTML có ngữ nghĩa, dễ tiếp cận, từ cấu trúc trang tới biểu mẫu, đồng thời vẫn sử dụng được khi CSS/JavaScript chậm hoặc lỗi. Chúng ta ưu tiên **nội dung lỗi có sẵn trong HTML trả về từ máy chủ**, sau đó mới xét những cải tiến bằng JavaScript.

Sau bài học, bạn có thể:

- Phân biệt lỗi ở một trường với thông báo tổng hợp và lỗi hệ thống không thuộc về trường nào.
- Viết nhãn, hướng dẫn và lỗi bằng phần tử HTML có ý nghĩa; liên kết lỗi với trường bằng `aria-describedby` và `aria-invalid`.
- Tạo phần tổng hợp lỗi có tiêu đề, danh sách và liên kết `href="#id-truong"`.
- Giải thích quan hệ giữa kiểm tra HTML gốc, `invalid`/`submit`, lỗi phía máy chủ và thời điểm hiển thị lỗi.
- Quản lý focus, bàn phím, tên trường, trạng thái lỗi và tránh thông báo lặp đối với công nghệ hỗ trợ.
- Tạo trang phản hồi từ máy chủ vẫn cho người dùng sửa và gửi lại không cần JavaScript.
- Kiểm thử các trạng thái rỗng, sai định dạng, lỗi nhóm điều khiển, lỗi mạng và lỗi xác minh phía máy chủ.

## 1. Hai cấp thông báo phục vụ hai câu hỏi khác nhau

Giả sử người dùng gửi yêu cầu hỗ trợ với ba vấn đề:

1. Họ tên chỉ có dấu cách, không được máy chủ chấp nhận.
2. Chưa chọn chủ đề hỗ trợ.
3. Nội dung mô tả quá ngắn.

Nếu trang chỉ viết:

```html
<p style="color: red">Gửi không thành công!</p>
```

người dùng **không biết trường nào sai**, cũng không biết cách xử lý. Màu đỏ không có ngữ nghĩa thông báo lỗi cho trình đọc màn hình, và người không nhận biết màu có thể bỏ lỡ tín hiệu.

Một trang hữu ích hơn có hai lớp:

| Vị trí | Ví dụ nội dung | Mục tiêu |
| --- | --- | --- |
| **Tổng hợp gần đầu biểu mẫu** | “Có 3 lỗi cần sửa” kèm liên kết “Họ tên: Hãy nhập tên có ý nghĩa”. | Nhìn thấy toàn bộ vấn đề, di chuyển nhanh đến trường sai. |
| **Ngay cạnh trường Họ tên** | “Lỗi: Họ tên không được chỉ chứa dấu cách.” | Đọc hướng dẫn đúng chỗ khi đang sửa. |
| **Ngay cạnh Chủ đề** | “Lỗi: Hãy chọn chủ đề hỗ trợ.” | Biết lựa chọn còn thiếu. |
| **Ngay cạnh Nội dung** | “Lỗi: Nội dung cần ít nhất 20 đơn vị độ dài.” | Biết quy tắc cụ thể cần đạt. |

Hai lớp không nhất thiết phải có hai cách diễn đạt khác nhau. **Thông điệp cốt lõi nên nhất quán** để người dùng không gặp mâu thuẫn giữa danh sách tổng hợp và từng trường.

Một quy trình tương tác điển hình:

```text
Người dùng nhập dữ liệu
          |
          v
      Chọn Gửi
          |
          v
  Kiểm tra dữ liệu
     /          \
  Hợp lệ       Có lỗi
    |             |
    v             v
 Xử lý gửi   Hiện lỗi từng trường
                    |
                    v
             Hiện tổng hợp lỗi
                    |
                    v
          Chuyển tới trường cần sửa
                    |
                    v
                Gửi lại
```

Nếu yêu cầu đã được máy chủ tiếp nhận thành công, trang cần nói rõ **thành công** thay vì giữ nguyên thông báo lỗi cũ. Nếu xảy ra lỗi mạng hoặc máy chủ tạm thời không phản hồi, cần một thông báo **lỗi hệ thống** riêng thay vì gán bừa lỗi cho một trường nhập.

## 2. Phân loại lỗi trước khi hiển thị

Không phải lỗi nào cũng được phát hiện bởi cùng một lớp:

| Nhóm lỗi | Ví dụ | Nơi kiểm tra phù hợp | Cách hiển thị |
| --- | --- | --- | --- |
| Bắt buộc | Bỏ trống email | Trình duyệt và máy chủ | “Hãy nhập email” tại trường, có thể liệt kê trong tổng hợp. |
| Định dạng cơ bản | Email thiếu phần địa chỉ hợp lệ | `type="email"` và máy chủ | “Hãy nhập địa chỉ email hợp lệ.” |
| Độ dài | Mô tả ngắn hơn giới hạn | `minlength` khi áp dụng và máy chủ | Nêu giới hạn và hướng sửa, không chỉ viết “Sai độ dài”. |
| Nội dung theo nghiệp vụ | Họ tên chỉ là dấu cách | Kiểm tra bổ sung và máy chủ | “Họ tên không được chỉ chứa dấu cách.” |
| Quan hệ giữa các trường | Ngày kết thúc trước ngày bắt đầu | Kiểm tra ứng dụng và máy chủ | Gắn với trường phù hợp, giải thích quan hệ. |
| Giá trị đã được sử dụng | Tên đăng ký trùng | Máy chủ hoặc API có thẩm quyền | “Tên này đã được sử dụng. Hãy chọn tên khác.” |
| Lỗi hệ thống | Lỗi mạng, dịch vụ tạm ngừng | Hệ thống | Thông báo riêng, hướng thử lại; không nói dữ liệu người dùng sai khi chưa biết. |

**Ranh giới tin cậy:** kiểm tra trong trình duyệt có tác dụng giúp người dùng sửa sớm, nhưng máy chủ vẫn phải xác minh lại mọi yêu cầu. Người gửi có thể bỏ qua HTML validation bằng công cụ HTTP, sửa DOM hoặc dùng API gửi biểu mẫu không qua kiểm tra tương tác.

Đặc biệt, lỗi “Tài khoản không tồn tại” hay “Mật khẩu không đúng” có thể cần diễn đạt theo chính sách bảo mật của sản phẩm, tránh tiết lộ thông tin không cần thiết về tài khoản. Không bê nguyên thông báo lỗi kỹ thuật, stack trace hoặc giá trị nhạy cảm vào trang.

## 3. Giải phẫu thông báo lỗi ở một trường

Một trường bị lỗi thường cần bốn phần khác nhau:

1. **Nhãn** cho biết trường là gì.
2. **Hướng dẫn ổn định** cho biết định dạng hoặc yêu cầu trước khi nhập.
3. **Thông báo lỗi** mô tả vấn đề cụ thể sau khi xác minh.
4. **Trạng thái điều khiển** để công nghệ hỗ trợ biết trường hiện được đánh dấu không hợp lệ.

Ví dụ máy chủ trả về một trường email sai:

```html
<label for="email">Email liên hệ (bắt buộc)</label>
<p id="goi-y-email">Ví dụ: ten@example.org</p>
<p id="loi-email" class="loi-truong">
  Lỗi: Hãy nhập một địa chỉ email hợp lệ.
</p>
<input
  id="email"
  name="email"
  type="email"
  value="khong-phai-email"
  required
  aria-invalid="true"
  aria-describedby="goi-y-email loi-email">
```

Giải thích:

- `label for="email"` nối nhãn với trường có `id="email"`; đây là **tên trường**.
- Đoạn `goi-y-email` là **hướng dẫn nhập**, nên tồn tại cả trước và sau khi có lỗi.
- Đoạn `loi-email` là **thông điệp lỗi nhìn thấy được**. Nó nằm gần trường, không chỉ ở đầu trang.
- `aria-invalid="true"` báo rằng trường hiện đã được xác định không hợp lệ.
- `aria-describedby="goi-y-email loi-email"` nối **cả hướng dẫn lẫn lỗi** với trường, các ID cách nhau bằng khoảng trắng.
- `required` và `type="email"` vẫn cung cấp một lớp kiểm tra gốc của HTML.

Các ID phải **duy nhất trong tài liệu** và trỏ đến phần tử đang tồn tại. Khi thêm một lỗi có ID mới, hãy cập nhật `aria-describedby` đúng; khi lỗi đã hết, bỏ thông điệp lỗi hoặc cập nhật trạng thái để người dùng không còn được thông báo rằng trường vẫn sai.

### Không đặt `aria-invalid="true"` cho tất cả trường ngay khi trang mở

Một trường rỗng trong form chưa được gửi không nhất thiết đã là **lỗi cần cảnh báo ngay**. Đối với nhiều biểu mẫu, chính sách dễ hiểu là:

- **Trước lần gửi:** hiển thị nhãn, yêu cầu và hướng dẫn.
- **Sau khi kiểm tra thấy lỗi:** hiển thị lỗi và đánh dấu `aria-invalid="true"` trên trường tương ứng.
- **Sau khi người dùng sửa hợp lệ:** loại bỏ thông báo lỗi cũ và trạng thái không hợp lệ theo chính sách cập nhật của ứng dụng.

Điều này tránh tình trạng người dùng vừa mở trang đã thấy hàng loạt dấu lỗi dù chưa có cơ hội nhập. Một số luồng có thể kiểm tra trên `blur` hoặc trong lúc nhập, nhưng cần cân nhắc thời điểm để không liên tục ngắt quãng.

### `aria-describedby` và `aria-errormessage`

`aria-describedby` là cách phổ biến để cung cấp các mô tả liên quan tới một điều khiển. Thuộc tính `aria-errormessage` được thiết kế để chỉ tới **thông báo lỗi** khi `aria-invalid="true"`, nhưng mức hỗ trợ thực tế có thể khác nhau giữa trình duyệt và công nghệ hỗ trợ.

Ví dụ tùy chọn:

```html
<input id="ten" name="ten" aria-invalid="true"
       aria-describedby="goi-y-ten"
       aria-errormessage="loi-ten">
```

Nếu chọn cách này, phần tử `loi-ten` phải tồn tại và thông báo phải hiện theo trạng thái lỗi. **Đừng mặc định thay hết `aria-describedby` bằng `aria-errormessage`** khi chưa kiểm thử môi trường mục tiêu. Nếu đưa cùng một thông báo vào cả hai thuộc tính, một số tổ hợp công nghệ hỗ trợ có thể đọc lặp. Mẫu chính của bài dùng `aria-describedby` để giữ ví dụ nhất quán.

### Thông báo rõ hành động, không chỉ thông báo trạng thái

| Chưa hữu ích | Cải thiện |
| --- | --- |
| “Sai!” | “Hãy nhập email liên hệ.” |
| “Invalid input” | “Mã bài học phải gồm 6 ký tự.” |
| “Error 400” | “Hãy chọn một chủ đề hỗ trợ.” |
| “Ngày không hợp lệ” | “Ngày kết thúc không được trước ngày bắt đầu.” |
| “Trường này sai” | “Nội dung phản hồi cần ít nhất 20 đơn vị độ dài.” |

Thông điệp nên **nêu tên trường hoặc ngữ cảnh liên quan** và chỉ dẫn điều cần sửa. Tránh đổ lỗi cho người dùng bằng cách diễn đạt thiếu tôn trọng.

## 4. Phần tổng hợp lỗi: cấu trúc và liên kết tới trường

Với form dài có nhiều trường, phần tổng hợp nên đặt **gần đầu nội dung biểu mẫu**, trước các điều khiển cần sửa. Một mẫu có thể đọc được ngay cả khi CSS không tải:

```html
<div id="tong-hop-loi" class="tong-hop-loi"
     tabindex="-1" aria-labelledby="tieu-de-tong-hop">
  <h2 id="tieu-de-tong-hop">Có 3 lỗi cần sửa</h2>
  <ul>
    <li>
      <a href="#ho-ten">
        Họ tên: Không được chỉ chứa dấu cách.
      </a>
    </li>
    <li>
      <a href="#chu-de">
        Chủ đề: Hãy chọn một chủ đề hỗ trợ.
      </a>
    </li>
    <li>
      <a href="#noi-dung">
        Nội dung: Hãy viết ít nhất 20 đơn vị độ dài.
      </a>
    </li>
  </ul>
</div>
```

Đọc cấu trúc:

- **Tiêu đề `h2`** cho biết trạng thái tổng thể, ví dụ “Có 3 lỗi cần sửa”.
- **`ul`** cho biết đây là một danh sách lỗi, không phải một đoạn chữ nối liên tục.
- Mỗi **`a href="#..."`** trỏ tới `id` của điều khiển hoặc điểm đến phù hợp.
- **`tabindex="-1"`** cho phép chương trình chủ động đặt focus vào vùng tổng hợp khi cần, nhưng **không** thêm nó vào trình tự Tab thông thường.
- **`aria-labelledby`** gắn tên vùng với tiêu đề rõ nghĩa.

Để các liên kết làm việc, form bên dưới phải có các đích tương ứng:

```html
<input id="ho-ten" name="ho-ten">
<select id="chu-de" name="chu-de">...</select>
<textarea id="noi-dung" name="noi-dung"></textarea>
```

Lưu ý: dấu `...` chỉ là ký hiệu rút gọn trong ví dụ, không phải mã HTML cần sao chép nguyên trạng cho một `select` hợp lệ. Mẫu đầy đủ ở phần sau có các `option` thực.

**Lỗi trong tổng hợp không thay thế lỗi tại trường.** Người dùng có thể dùng liên kết để đến ô sai, nhưng khi họ bắt đầu sửa thì thông điệp ngay tại ô vẫn cần có để họ biết quy tắc.

### Liên kết tới trường có bảo đảm chuyển focus không?

Liên kết `href="#id"` giúp trình duyệt chuyển tới vị trí đích theo điều hướng fragment. **Hành vi cuộn và chuyển focus cụ thể có thể khác nhau** tùy phần tử và trình duyệt. Trường `input`/`select`/`textarea` vốn có thể nhận focus; nếu ứng dụng yêu cầu bảo đảm focus sau khi người dùng kích hoạt liên kết lỗi, hãy kiểm thử và có thể bổ sung xử lý focus bằng JavaScript.

Nếu nâng cấp bằng JavaScript, đừng thay thế liên kết thật bằng một dòng chữ chỉ có `onclick`; người dùng cần có khả năng kích hoạt qua bàn phím và được hưởng hành vi điều hướng cơ bản ngay cả khi script lỗi.

## 5. Quản lý focus khi xuất hiện tổng hợp lỗi

Phần tổng hợp có thể nằm phía trên vùng người dùng đang xem. Nếu nó xuất hiện **sau một thao tác gửi** mà focus vẫn nằm ở cuối form, người dùng bàn phím hoặc trình đọc màn hình có thể không nhận biết ngay các lỗi đã được đưa vào đầu trang.

Một chiến lược thường phù hợp:

1. Người dùng cố gửi form.
2. Ứng dụng xác định có lỗi và hiển thị tổng hợp **gần đầu form**.
3. Nếu tổng hợp xuất hiện động trong cùng trang, ứng dụng **chủ động chuyển focus đến tiêu đề hoặc vùng tổng hợp** đã được chuẩn bị để nhận focus.
4. Người dùng nghe/đọc số lỗi và dùng các liên kết để đến trường cần sửa.
5. Sau khi sửa, có thể gửi lại mà không mất dữ liệu hợp lệ đã nhập.

Ví dụ khi nội dung tổng hợp đã được tạo và hiển thị:

```js
const tongHop = document.querySelector("#tong-hop-loi");
tongHop.focus();
```

Đoạn JavaScript này chỉ có tác dụng nếu phần tử tổng hợp **đã tồn tại và nhận focus được**, chẳng hạn có `tabindex="-1"`. Hãy gọi nó **sau khi cập nhật nội dung lỗi**, không gọi trong lúc trang vừa mở mà chưa có lỗi.

### Tránh thông báo lặp

`role="alert"` hoặc một vùng `aria-live` có thể dùng để báo **nội dung lỗi mới được thêm động** mà không yêu cầu người dùng tự tìm. Tuy nhiên, nếu vừa thay nội dung một vùng `role="alert"` vừa **chuyển focus ngay vào vùng đó**, một số công nghệ hỗ trợ có thể đọc thông báo **hai lần**.

Hãy chọn một chiến lược chính cho từng luồng, ví dụ:

- **Focus vào tổng hợp lỗi** sau lần gửi không hợp lệ, rồi để người dùng duyệt liên kết; hoặc
- **Dùng live region phù hợp** để thông báo thay đổi mà không di chuyển focus, khi mục tiêu tương tác yêu cầu giữ vị trí.

Không lạm dụng `role="alert"` trên mọi thông báo tĩnh và mọi lần người dùng gõ. Cũng không tự động chuyển focus đến trường đầu tiên **và** đến tổng hợp trong cùng một lúc: focus chỉ có một vị trí thực, nên người dùng có thể bị mất ngữ cảnh.

### Sau phản hồi tải lại toàn trang

Nếu máy chủ trả về một tài liệu HTML mới với các lỗi đã hiển thị, **phần tổng hợp cần có mặt trong HTML ngay từ đầu**. Có thể dùng JavaScript bổ sung để chuyển focus đến nó sau khi trang tải, nhưng trải nghiệm **không được phụ thuộc hoàn toàn vào script**: tiêu đề lỗi, danh sách liên kết và thông báo tại trường vẫn phải đọc được trong bản HTML đã trả.

## 6. Kiểm tra gốc của HTML và thời điểm biểu mẫu được gửi

HTML có sẵn các ràng buộc như `required`, `type="email"`, `minlength`, `maxlength`, `min`, `max`. Ví dụ:

```html
<form action="/gui" method="post">
  <label for="email-dang-ky">Email (bắt buộc)</label>
  <input id="email-dang-ky" name="email"
         type="email" required>
  <button type="submit">Gửi</button>
</form>
```

Nếu email rỗng hoặc có định dạng không hợp lệ theo kiểm tra cơ bản, trình duyệt có thể **chặn lần gửi thông thường** và hiển thị thông báo theo giao diện của nó. Cách viết này **không đòi hỏi JavaScript**, nhưng trình duyệt không có nghĩa vụ tạo **một phần tổng hợp lỗi tùy chỉnh** giống ví dụ chúng ta thiết kế.

### Sự kiện `invalid` và `submit` không diễn ra giống nhau

- Sự kiện **`invalid`** được phát trên điều khiển không hợp lệ trong quá trình kiểm tra. Sự kiện này **không bubble** theo cách thông thường; có thể quan sát ở form bằng listener **capture**.
- Sự kiện **`submit`** xảy ra khi form đã đi tới bước gửi theo luồng tương tác. Nếu ràng buộc gốc chặn gửi, **listener `submit` có thể không chạy**.
- `checkValidity()` kiểm tra và trả kết quả boolean; `reportValidity()` còn yêu cầu trình duyệt trình bày phản hồi khi không hợp lệ.

Ví dụ quan sát:

```js
const form = document.querySelector("form");

form.addEventListener("invalid", (event) => {
  console.log("Không hợp lệ:", event.target.name);
}, true); // capture

form.addEventListener("submit", (event) => {
  console.log("Đang thực hiện quy trình gửi biểu mẫu");
});
```

Nếu người dùng bấm Gửi khi form chưa hợp lệ, không thấy thông báo trong listener `submit` **chưa chắc là lỗi JavaScript**; trình duyệt có thể đã dừng ở bước kiểm tra.

### `novalidate`, `formnovalidate` và xử lý riêng

```html
<form action="/luu" method="post">
  <label for="van-ban">Nội dung bài</label>
  <textarea id="van-ban" name="van-ban" required></textarea>

  <button type="submit" name="hanh-dong" value="xuat-ban">
    Xuất bản
  </button>
  <button type="submit" name="hanh-dong" value="ban-nhap"
          formnovalidate>
    Lưu bản nháp
  </button>
</form>
```

`formnovalidate` có thể bỏ qua kiểm tra ràng buộc HTML khi kích hoạt **nút Lưu bản nháp**; nút Xuất bản vẫn đi qua kiểm tra bình thường. Nếu đặt `novalidate` trên form, yêu cầu bỏ qua kiểm tra áp dụng ở cấp form.

Đây là lựa chọn luồng nghiệp vụ, **không có nghĩa dữ liệu là hợp lệ**. Máy chủ phải biết hành động nào đang được thực hiện và kiểm tra riêng việc xuất bản. `formnovalidate` cũng không biến điều khiển `disabled` thành dữ liệu gửi.

## 7. Kiểm tra phía máy chủ vẫn là nguồn quyết định

Máy chủ có thể biết những điều mà HTML cơ bản không thể xác minh: email đã đăng ký hay chưa, người dùng có quyền chỉnh sửa hay không, ngày có hợp lệ theo lịch nghiệp vụ hay không, hoặc nội dung chỉ chứa dấu cách.

Luồng máy chủ điển hình:

```text
POST /gui-phan-hoi
        |
        v
Đọc dữ liệu; xác thực quyền và chống giả mạo yêu cầu nếu cần
        |
        v
Kiểm tra từng quy tắc nghiệp vụ
     /        \
  Không lỗi   Có lỗi
     |           |
     v           v
 Lưu hợp lệ   Trả HTML có:
 và báo thành  - thông báo tổng hợp
 công         - lỗi từng trường
              - dữ liệu an toàn đã nhập
```

Trong các ứng dụng theo mô hình Post/Redirect/Get, yêu cầu thành công thường được chuyển hướng sang trang xác nhận, tránh gửi lại dữ liệu khi tải lại. Khi có lỗi, máy chủ có thể trả trang chứa form với trạng thái phù hợp và mã phản hồi thích hợp; **không được đánh đồng trang đã render với việc dữ liệu đã được lưu thành công**.

### Cấu trúc dữ liệu lỗi nên rõ ràng

Về mặt mô hình, kết quả kiểm tra có thể có dạng:

```text
ho-ten:
  "Họ tên không được chỉ chứa dấu cách."
chu-de:
  "Hãy chọn chủ đề hỗ trợ."
noi-dung:
  "Hãy viết ít nhất 20 đơn vị độ dài."
```

Đây là dữ liệu minh họa, **không phải nội dung JSON hoặc định dạng API bắt buộc**. Ứng dụng có thể dùng đối tượng, danh sách hoặc cấu trúc khác; điều quan trọng là **cùng một tập lỗi nhất quán** được dùng để tạo thông báo tại trường và danh sách tổng hợp.

Khi hiển thị lại dữ liệu người dùng đã nhập, phải **escape theo ngữ cảnh HTML**. Ví dụ, nếu người dùng nhập chuỗi `<script>`, dữ liệu này không được biến thành thẻ script trong phản hồi. Không đặt nguyên dữ liệu chưa tin cậy vào HTML bằng nối chuỗi hoặc `innerHTML`.

Với mật khẩu, mã xác thực một lần và dữ liệu bí mật, **không tự động điền lại** chỉ vì muốn giữ trạng thái form. Đối với trường không nhạy cảm, giữ lại nội dung hợp lệ giúp người dùng không phải nhập lại mọi thứ khi một trường có lỗi.

## 8. Ví dụ trang HTML đầy đủ: phản hồi máy chủ có ba lỗi

Ví dụ sau minh họa **trạng thái sau khi người dùng đã gửi và máy chủ đã xác định ba lỗi**. Đây là một tài liệu HTML độc lập, có thể lưu thành `index.html` và mở bằng trình duyệt để quan sát. Các URL `/gui-phan-hoi` là đường dẫn minh họa; chưa có máy chủ xử lý thật.

Giả định:

- Họ tên chứa toàn dấu cách nên không đạt quy tắc nghiệp vụ, dù input có thể qua kiểm tra `required` cơ bản.
- Chủ đề vẫn ở option giữ chỗ có `value=""`.
- Nội dung “Ngắn” không đạt yêu cầu máy chủ về độ dài tối thiểu 20 đơn vị mã.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sửa lỗi gửi phản hồi</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 52rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    .tong-hop-loi {
      border: 2px solid #ad2222;
      padding: 1rem;
      margin-block: 1.25rem;
    }

    .tong-hop-loi h2 { margin-top: 0; }
    .loi-truong { font-weight: 700; }
    .loi-truong::before { content: "⚠ "; }

    label {
      display: block;
      font-weight: 700;
      margin-block-start: 1.25rem;
    }

    input, select, textarea, button { font: inherit; }
    input, select, textarea {
      width: 100%;
      max-width: 40rem;
      padding: 0.6rem;
      border: 1px solid #777;
    }

    [aria-invalid="true"] { border: 3px solid #ad2222; }
    textarea { min-height: 9rem; resize: vertical; }
    button { margin-top: 1rem; padding: 0.6rem 1rem; }

    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Gửi phản hồi về bài học HTML</h1>
    <p>Các trường bắt buộc được ghi rõ trong nhãn.</p>
  </header>

  <main>
    <div id="tong-hop-loi"
         class="tong-hop-loi"
         tabindex="-1"
         aria-labelledby="tieu-de-tong-hop">
      <h2 id="tieu-de-tong-hop">Có 3 lỗi cần sửa</h2>
      <ul>
        <li>
          <a href="#ho-ten">
            Họ tên: Không được chỉ chứa dấu cách.
          </a>
        </li>
        <li>
          <a href="#chu-de">
            Chủ đề: Hãy chọn một chủ đề hỗ trợ.
          </a>
        </li>
        <li>
          <a href="#noi-dung">
            Nội dung: Hãy viết ít nhất 20 đơn vị độ dài.
          </a>
        </li>
      </ul>
    </div>

    <form action="/gui-phan-hoi" method="post">
      <label for="ho-ten">Họ tên (bắt buộc)</label>
      <p id="goi-y-ho-ten">
        Nhập họ tên có ý nghĩa, không chỉ gồm khoảng trắng.
      </p>
      <p id="loi-ho-ten" class="loi-truong">
        Lỗi: Họ tên không được chỉ chứa dấu cách.
      </p>
      <input
        id="ho-ten"
        name="ho-ten"
        type="text"
        value="   "
        required
        aria-invalid="true"
        aria-describedby="goi-y-ho-ten loi-ho-ten">

      <label for="email">Email liên hệ (bắt buộc)</label>
      <p id="goi-y-email">Ví dụ: ban@example.org</p>
      <input
        id="email"
        name="email"
        type="email"
        value="ban@example.org"
        required
        aria-describedby="goi-y-email">

      <label for="chu-de">Chủ đề hỗ trợ (bắt buộc)</label>
      <p id="loi-chu-de" class="loi-truong">
        Lỗi: Hãy chọn một chủ đề hỗ trợ.
      </p>
      <select
        id="chu-de"
        name="chu-de"
        required
        aria-invalid="true"
        aria-describedby="loi-chu-de">
        <option value="" selected>-- Chọn chủ đề --</option>
        <option value="noi-dung">Nội dung bài học</option>
        <option value="vi-du">Ví dụ thực hành</option>
        <option value="khac">Vấn đề khác</option>
      </select>

      <label for="noi-dung">Nội dung phản hồi (bắt buộc)</label>
      <p id="goi-y-noi-dung">
        Viết từ 20 đến 1000 đơn vị độ dài.
        Nêu vấn đề và kết quả mong đợi.
      </p>
      <p id="loi-noi-dung" class="loi-truong">
        Lỗi: Hãy viết ít nhất 20 đơn vị độ dài.
      </p>
      <textarea
        id="noi-dung"
        name="noi-dung"
        rows="6"
        cols="40"
        required
        minlength="20"
        maxlength="1000"
        aria-invalid="true"
        aria-describedby="goi-y-noi-dung loi-noi-dung">Ngắn</textarea>

      <button type="submit">Gửi lại phản hồi</button>
    </form>

    <p>
      Khi các lỗi đã được sửa, máy chủ cần kiểm tra lại,
      lưu dữ liệu hợp lệ và trả thông báo thành công.
    </p>
  </main>
</body>
</html>
```

### Vì sao ví dụ này có ngữ nghĩa?

1. **Phần tổng hợp có tiêu đề và danh sách**, không chỉ có màu viền.
2. Mỗi liên kết tổng hợp trỏ tới **ID thật** của trường cần sửa.
3. Mỗi trường lỗi có **một thông báo bằng chữ ngay cạnh**, kèm `aria-invalid="true"` và `aria-describedby` nối thông báo đó.
4. Trường email đang hợp lệ **không bị gắn `aria-invalid="true"`** và không có thông báo lỗi giả.
5. Hướng dẫn ổn định của tên và nội dung vẫn xuất hiện, không bị thay thế bởi lỗi.
6. Giá trị email đã nhập được giữ lại; ví dụ giữ chuỗi không nhạy cảm của các trường có lỗi để người dùng có thể sửa.
7. Dữ liệu và thông báo đã có trong HTML; **không cần JavaScript để xem lỗi**. Nếu CSS lỗi, tiêu đề, danh sách liên kết, nhãn và văn bản lỗi vẫn đọc được.

**Lưu ý về trạng thái:** đây là trang **sau một lần xác minh thất bại**. Khi người dùng sửa xong và máy chủ trả lại form ở trạng thái hợp lệ, không được giữ lại đoạn “Có 3 lỗi cần sửa” hoặc các `aria-invalid="true"` như nội dung tĩnh. Ứng dụng phải render lại theo tập lỗi hiện tại.

### Tại sao máy chủ vẫn báo nội dung quá ngắn dù trình duyệt có `minlength`?

Kiểm tra `minlength` trong HTML có những chi tiết về **nguồn và thời điểm thay đổi giá trị**. Một giá trị được máy chủ đặt sẵn trong markup, chẳng hạn `Ngắn`, không nhất thiết bị trình duyệt đánh dấu `tooShort` ngay khi trang vừa tải giống như một giá trị người dùng mới gõ.

Vì thế, **trạng thái lỗi của máy chủ là dữ liệu riêng cần hiển thị đúng**, không phụ thuộc vào việc `validity.tooShort` hiện có bằng `true` hay không. Máy chủ vẫn phải áp dụng độ dài theo quy tắc nghiệp vụ trên mọi lần nhận dữ liệu.

## 9. Lỗi cho radio, checkbox và nhóm trường

Không phải mọi câu hỏi đều có một input văn bản duy nhất.

### Nhóm radio bắt buộc

```html
<fieldset aria-describedby="loi-hinh-thuc">
  <legend>Hình thức tham gia (bắt buộc)</legend>
  <p id="loi-hinh-thuc">
    Lỗi: Hãy chọn một hình thức tham gia.
  </p>

  <label>
    <input type="radio" name="hinh-thuc"
           value="truc-tuyen" required>
    Trực tuyến
  </label>

  <label>
    <input type="radio" name="hinh-thuc"
           value="truc-tiep">
    Trực tiếp
  </label>
</fieldset>
```

`fieldset` và `legend` cung cấp tên câu hỏi cho **cả nhóm**, còn từng `label` đặt tên lựa chọn. Khi nhóm thiếu lựa chọn, thông báo lỗi nên nằm ngay trong vùng của nhóm. Nếu phần tổng hợp có liên kết tới câu hỏi này, có thể trỏ tới **radio đầu tiên** hoặc một điểm đến nhận focus được thiết kế rõ ràng, không trỏ tới một ID không tồn tại.

```html
<a href="#hinh-thuc-dau">
  Hình thức tham gia: Hãy chọn một lựa chọn.
</a>
```

Ở trường hợp đó, radio đầu cần có `id="hinh-thuc-dau"` để liên kết có đích thật. Hãy kiểm tra cách công nghệ hỗ trợ thông báo `legend`, lỗi của nhóm và trạng thái các radio; không dựa vào màu viền của một radio để biểu thị toàn bộ lỗi.

### Checkbox xác nhận

```html
<label for="xac-nhan">
  <input id="xac-nhan"
         type="checkbox"
         name="xac-nhan"
         value="co"
         required
         aria-invalid="true"
         aria-describedby="loi-xac-nhan">
  Tôi xác nhận đã đọc hướng dẫn (bắt buộc)
</label>
<p id="loi-xac-nhan">
  Lỗi: Hãy chọn ô xác nhận trước khi gửi.
</p>
```

Checkbox `required` yêu cầu **ô đó** được chọn. Khi có nhiều checkbox tùy chọn và nghiệp vụ yêu cầu “chọn ít nhất một”, đặt `required` lên tất cả checkbox sẽ buộc **tất cả** được chọn, không phải một. Khi ấy cần kiểm tra quy tắc nhóm bằng cơ chế ứng dụng và máy chủ, rồi đưa lỗi cạnh nhóm.

### Lỗi quan hệ giữa hai trường

Nếu ngày kết thúc phải sau hoặc bằng ngày bắt đầu, thông báo nên nói rõ **mối quan hệ**:

```text
Ngày kết thúc phải từ ngày bắt đầu trở đi.
```

Đặt lỗi cạnh trường mà người dùng hợp lý nhất sẽ sửa (ví dụ ngày kết thúc), và cân nhắc đưa tên cả hai trường trong thông điệp. Không gắn lỗi cho mọi trường liên quan một cách máy móc, vì làm vậy có thể nhân đôi số lỗi mà không giúp sửa nhanh hơn.

## 10. Nâng cấp bằng JavaScript mà không phá khả năng hoạt động cơ bản

Ví dụ trang phản hồi của máy chủ **không cần JavaScript để hiển thị lỗi**. Nhưng nếu ứng dụng muốn hiển thị tổng hợp ngay trên trang mà không tải lại, nó có thể triển khai một lớp nâng cấp.

Nguyên tắc quan trọng: **không đặt `novalidate` cứng trong HTML chỉ để chạy một trình kiểm tra tùy chỉnh** nếu phần kiểm tra ấy chỉ tồn tại qua JavaScript. Khi script không tải, bạn sẽ mất kiểm tra gốc của trình duyệt.

Một cách nâng cấp là **chỉ tắt kiểm tra tương tác gốc sau khi mã JavaScript đã được đăng ký thành công**, sau đó chính mã này có nhiệm vụ tạo lỗi và chặn gửi khi cần. Khi không có JS, form vẫn giữ `required`, `type`, `minlength`... để trình duyệt hỗ trợ kiểm tra trước khi gửi.

### Ví dụ minh họa việc tạo lỗi và tổng hợp

Giả sử trang có form đơn giản:

```html
<div id="tom-tat-js" hidden tabindex="-1"
     aria-labelledby="tieu-de-js">
  <h2 id="tieu-de-js">Có lỗi cần sửa</h2>
  <ul id="danh-sach-js"></ul>
</div>

<form id="form-js" action="/gui" method="post">
  <label for="ten-js">Họ tên (bắt buộc)</label>
  <p id="loi-ten-js" hidden></p>
  <input id="ten-js" name="ten" type="text"
         required aria-describedby="loi-ten-js">

  <label for="email-js">Email (bắt buộc)</label>
  <p id="loi-email-js" hidden></p>
  <input id="email-js" name="email" type="email"
         required aria-describedby="loi-email-js">

  <button type="submit">Gửi</button>
</form>
```

Mã nâng cấp dưới đây xử lý hai trường cụ thể, minh họa cách hiển thị **thông báo và liên kết từ cùng dữ liệu lỗi**:

```js
const form = document.querySelector("#form-js");
const summary = document.querySelector("#tom-tat-js");
const list = document.querySelector("#danh-sach-js");

const fields = [
  {
    control: document.querySelector("#ten-js"),
    error: document.querySelector("#loi-ten-js"),
    label: "Họ tên"
  },
  {
    control: document.querySelector("#email-js"),
    error: document.querySelector("#loi-email-js"),
    label: "Email"
  }
];

function messageFor(control) {
  if (control.validity.valueMissing) {
    return "Hãy nhập " + (control.name === "ten" ? "họ tên." : "email.");
  }
  if (control.validity.typeMismatch) {
    return "Hãy nhập địa chỉ email hợp lệ.";
  }
  return "Hãy kiểm tra lại giá trị của trường.";
}

function clearErrors() {
  for (const field of fields) {
    field.error.hidden = true;
    field.error.textContent = "";
    field.control.removeAttribute("aria-invalid");
  }
  list.replaceChildren();
  summary.hidden = true;
}

function showErrors(errors) {
  clearErrors();
  for (const field of errors) {
    const message = messageFor(field.control);
    field.error.textContent = "Lỗi: " + message;
    field.error.hidden = false;
    field.control.setAttribute("aria-invalid", "true");

    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = "#" + field.control.id;
    link.textContent = field.label + ": " + message;
    item.append(link);
    list.append(item);
  }

  summary.hidden = false;
  summary.querySelector("h2").textContent =
    "Có " + errors.length + " lỗi cần sửa";
  summary.focus();
}

form.addEventListener("submit", (event) => {
  const errors = fields.filter((field) => !field.control.validity.valid);

  if (errors.length === 0) {
    clearErrors();
    return; // Cho phép form được gửi theo HTML thông thường.
  }

  event.preventDefault();
  showErrors(errors);
});

// Chỉ bật chế độ tự xử lý sau khi listener đã được đăng ký.
form.noValidate = true;
```

Đây là **ví dụ kỹ thuật giới hạn ở hai trường**, không phải thư viện kiểm tra mọi trường và mọi trạng thái của một form. Ý tưởng chính:

1. Nếu script chạy, `form.noValidate = true` làm cho lần submit đi tới listener tùy chỉnh ngay cả khi dữ liệu không hợp lệ. Điều kiện này chỉ bật **sau** khi listener đã sẵn sàng.
2. Listener kiểm tra `validity` và dừng gửi bằng `preventDefault()` khi có lỗi.
3. Cùng một dữ liệu lỗi tạo cả `p` ngay cạnh trường và `li > a` trong tổng hợp.
4. Lỗi được gán bằng `textContent`, **không chèn nội dung người dùng qua `innerHTML`**.
5. Sau khi tạo lỗi, focus vào tổng hợp để người dùng biết cần sửa.
6. Nếu không có JavaScript, form không bị `novalidate` trong HTML; trình duyệt vẫn có thể thực hiện constraint validation gốc.

Mẫu này cố tình chỉ xét `required` và định dạng email. **Nếu cần kiểm tra dấu cách, giới hạn tùy chỉnh, nhiều lựa chọn hoặc các quy tắc giữa nhiều trường**, phải bổ sung các quy tắc riêng và luôn kiểm tra lại trên máy chủ. Ngoài ra, đối với ứng dụng thật, nên cập nhật/loại lỗi khi người dùng sửa và xác minh lại, không để trạng thái cũ gây hiểu nhầm. Người dùng vẫn phải nhận được phản hồi của máy chủ cho trường hợp kiểm tra phía client đã qua nhưng nghiệp vụ phía server từ chối.

### Một tinh chỉnh cần thiết cho ứng dụng thực tế

Trong mẫu trên, `aria-describedby` luôn trỏ tới đoạn lỗi đang `hidden`. Khi lỗi được hiển thị, đoạn đó bắt đầu đóng góp mô tả. Với những biểu mẫu phức tạp có cả hướng dẫn, bạn có thể đặt `aria-describedby="goi-y-ten loi-ten-js"` và bảo đảm **hướng dẫn luôn hiện, lỗi chỉ hiện khi sai**.

Khi người dùng sửa xong một trường, nên xóa `aria-invalid` và thông điệp lỗi cũ của **trường đã hợp lệ** theo chính sách kiểm tra của ứng dụng, đồng thời cập nhật danh sách tổng hợp. Không bắt buộc bật thông báo live cho mọi phím gõ; thông báo liên tục có thể gây phiền và ngắt lời trình đọc màn hình.

## 11. Những lỗi giao diện và ngữ nghĩa thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ đổi viền đỏ cho input | Người không nhìn màu hoặc dùng trình đọc màn hình không biết vấn đề. | Hiện thông báo bằng chữ, đánh dấu trạng thái và liên kết mô tả. |
| Chỉ có “Đã xảy ra lỗi” ở đầu trang | Người dùng không biết trường nào cần sửa. | Tạo danh sách tổng hợp có liên kết và lỗi ngay tại từng trường. |
| Chỉ có lỗi tại trường trong form dài | Người dùng ở cuối trang có thể bỏ sót lỗi trên đầu. | Thêm tổng hợp rõ ràng gần đầu form khi có nhiều lỗi. |
| Gắn `aria-invalid="true"` lên mọi ô ngay khi mới mở | Tạo cảm giác form sai trước khi người dùng tương tác. | Chỉ gắn sau khi phát hiện lỗi theo chính sách. |
| Dùng `aria-describedby="loi-email"` nhưng ID không tồn tại | Công nghệ hỗ trợ không liên kết được mô tả. | Đảm bảo ID đúng và phần tử được render ở trạng thái thích hợp. |
| Thông điệp chỉ ghi “Không hợp lệ” | Thiếu chỉ dẫn sửa lỗi. | Nêu quy tắc cụ thể và hành động người dùng cần thực hiện. |
| Tạo tổng hợp bằng `div` có `onclick` thay vì liên kết | Khó dùng với bàn phím khi JS lỗi. | Dùng `<a href="#id">` thật, nâng cấp focus nếu cần. |
| Tổng hợp lỗi xuất hiện ở đầu trang nhưng focus vẫn ở cuối form | Người dùng có thể không nhận ra lỗi mới. | Chọn chiến lược focus hoặc thông báo live rõ ràng. |
| Dùng cả `role="alert"` và gọi `.focus()` tùy tiện | Có thể đọc lặp hoặc ngắt lời. | Chọn một cách công bố chính, kiểm thử với công nghệ hỗ trợ. |
| Chỉ kiểm tra trên `submit`, không biết native validation chặn trước | Listener submit không chạy nên tổng hợp không xuất hiện. | Hiểu `invalid`/validation; thiết kế luồng tùy chỉnh có chủ đích. |
| Giữ lỗi cũ sau khi dữ liệu đã sửa và gửi lại | Trạng thái trình bày không đúng. | Đồng bộ lỗi, `aria-invalid`, tổng hợp và kết quả server. |
| Bỏ toàn bộ dữ liệu người dùng đã nhập khi một ô sai | Người dùng phải nhập lại, dễ bỏ cuộc. | Giữ giá trị không nhạy cảm đã nhập; không điền lại dữ liệu bí mật. |
| Hiển thị lỗi máy chủ bằng `innerHTML` từ chuỗi người dùng | Có nguy cơ chèn HTML/script. | Escape theo ngữ cảnh hoặc dùng `textContent` cho chữ thuần. |
| Báo “Email sai” khi thực tế lỗi mạng | Người dùng sửa trường không liên quan. | Phân biệt lỗi xác minh dữ liệu và sự cố hệ thống. |

## 12. Kiểm thử tổng hợp và lỗi tại trường

Kiểm thử cần bao quát **nội dung, điều hướng và hành vi**, không chỉ kiểm tra có viền đỏ:

1. **Form chưa gửi:** không có thông báo sai vô cớ; yêu cầu bắt buộc và hướng dẫn đã rõ.
2. **Bỏ trống trường bắt buộc:** thông điệp có nói tên trường và hành động cần làm không?
3. **Nhiều lỗi cùng lúc:** số lỗi và danh sách tổng hợp có khớp những lỗi thực sự hiển thị tại trường?
4. **Kích hoạt liên kết trong tổng hợp:** URL fragment trỏ đúng ID, có thể tới trường và sửa bằng bàn phím?
5. **Nội dung nhập sai định dạng:** email, độ dài, chuỗi toàn dấu cách hoặc quy tắc liên trường có thông điệp cụ thể?
6. **Sửa một lỗi:** trạng thái `aria-invalid`, mô tả và tổng hợp có cập nhật nhất quán theo chính sách?
7. **Gửi lại thành công:** trang không còn hiển thị thông báo thất bại cũ; người dùng có xác nhận rõ ràng.
8. **Tắt CSS:** tiêu đề, liên kết, nhãn, thông báo lỗi vẫn đọc được trong HTML.
9. **Tắt JavaScript:** trình duyệt vẫn dùng ràng buộc HTML gốc; lỗi nghiệp vụ từ server vẫn có thông báo ở phản hồi.
10. **Dùng trình đọc màn hình:** khi đến trường sai, người dùng có thể nghe tên trường, trạng thái và hướng dẫn/lỗi liên quan?
11. **Phóng to hoặc màn hình hẹp:** lỗi không bị che, cắt hoặc buộc cuộn hai chiều không cần thiết.
12. **Lỗi mạng:** không đánh dấu dữ liệu sai nếu server chưa kiểm tra được; có thông báo thử lại phù hợp.

### Quan sát với DevTools

Trong Console, xem trạng thái một trường:

```js
const email = document.querySelector("#email");

console.log({
  value: email.value,
  willValidate: email.willValidate,
  valid: email.validity.valid,
  valueMissing: email.validity.valueMissing,
  typeMismatch: email.validity.typeMismatch,
  ariaInvalid: email.getAttribute("aria-invalid"),
  describedBy: email.getAttribute("aria-describedby")
});
```

Đoạn mã chỉ dùng để **quan sát**, không tự chạy kiểm tra nghiệp vụ máy chủ. Ví dụ phần lớn sẽ trả `null` ở `ariaInvalid` nếu trường email đang được xem là hợp lệ trên trang mẫu, điều đó phù hợp: chỉ các trường đã biết lỗi mới cần `aria-invalid="true"`.

Để phân biệt hai nguồn lỗi, thử:

- Nhập email sai cú pháp và quan sát constraint validation gốc.
- Gửi email đúng cú pháp nhưng đã được hệ thống dùng (trên một hệ thống thử thật) để quan sát **lỗi máy chủ**.
- Thử form khi JavaScript bị tắt và khi đường dẫn gửi trả lỗi mạng.

Không thể kiểm chứng phản hồi server chỉ bằng mã HTML tĩnh; cần endpoint thử phù hợp.

## 13. Tiêu chí khả năng truy cập liên quan

Các thực hành trong bài liên hệ với **WCAG 2.x**:

| Tiêu chí | Ý nghĩa đối với form có lỗi |
| --- | --- |
| **3.3.1 Error Identification** | Khi tự động phát hiện lỗi nhập liệu, cần xác định mục bị lỗi và mô tả lỗi bằng văn bản. |
| **3.3.2 Labels or Instructions** | Cung cấp nhãn hoặc hướng dẫn khi cần người dùng nhập dữ liệu. |
| **3.3.3 Error Suggestion** | Khi phát hiện lỗi và biết cách sửa phù hợp, cần đưa gợi ý sửa trong phạm vi tiêu chí. |
| **1.3.1 Info and Relationships** | Thông tin, cấu trúc và quan hệ cần được thể hiện bằng ngữ nghĩa có thể xác định. |
| **1.4.1 Use of Color** | Không dùng màu sắc làm phương tiện duy nhất truyền đạt lỗi. |
| **4.1.3 Status Messages** | Những thông điệp trạng thái thuộc phạm vi tiêu chí cần được công nghệ hỗ trợ nhận biết mà không nhất thiết chuyển focus. |

**Có danh sách tổng hợp lỗi không tự bảo đảm tuân thủ mọi tiêu chí.** Cần kiểm tra tên trường, nội dung lỗi, hành vi focus, trình tự thao tác, khả năng sửa dữ liệu và những yêu cầu nghiệp vụ riêng.

Tham khảo:

- [W3C WAI — Forms: Validation](https://www.w3.org/WAI/tutorials/forms/validation/).
- [W3C WAI — Forms: Labels](https://www.w3.org/WAI/tutorials/forms/labels/).
- [W3C WAI — Forms: Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/).
- [WCAG 2.2 — Error Identification](https://www.w3.org/TR/WCAG22/#error-identification).
- [MDN — Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation).

## 14. Bài tập thực hành

### Bài 1: Chọn thông báo hữu ích

Một biểu mẫu có các lỗi: email rỗng, ngày kết thúc trước ngày bắt đầu, nội dung phản hồi ít hơn 20 đơn vị độ dài. Hãy viết **ba thông báo lỗi cạnh trường** có thể giúp người dùng sửa, rồi viết ba mục trong phần tổng hợp có liên kết tới các ID `email`, `ngay-ket-thuc`, `noi-dung`.

### Bài 2: Bổ sung `aria-describedby` và `aria-invalid`

Mã ban đầu:

```html
<label for="email">Email</label>
<p id="goi-y">Ví dụ: ban@example.org</p>
<p id="loi-email">Email sai định dạng.</p>
<input id="email" name="email" type="email"
       value="khong-hop-le">
```

Giả sử lỗi đã được xác minh. Hãy sửa để tên trường, hướng dẫn và lỗi có quan hệ đúng, đồng thời làm thông điệp lỗi rõ hành động cần sửa.

### Bài 3: Sửa phần tổng hợp không có liên kết

```html
<div class="error" onclick="chuyenDenLoi()">
  Có 2 lỗi: thiếu tên; thiếu chủ đề.
</div>
```

Hãy viết lại bằng tiêu đề, danh sách và hai liên kết HTML tới `#ho-ten` và `#chu-de`, sao cho người dùng vẫn điều hướng được khi JavaScript không tải.

### Bài 4: Dự đoán hành vi của `submit`

Form có `<input type="email" required>` và nút `type="submit"`. Một listener `submit` được dùng để tạo tổng hợp lỗi, nhưng khi người dùng bấm gửi lúc email rỗng, listener không chạy. Hãy giải thích nguyên nhân có thể và nêu hai hướng thiết kế nếu ứng dụng muốn có thông báo lỗi rõ ràng.

### Bài 5: Lỗi từ máy chủ

Trình duyệt chấp nhận chuỗi `"   "` ở trường họ tên `required`, nhưng máy chủ từ chối vì không có ký tự có nghĩa. Hãy mô tả máy chủ cần render lại những phần nào để người dùng sửa mà không mất nội dung email hợp lệ.

### Bài 6: Radio và checkbox

Một form có nhóm radio “Hình thức nhận tài liệu” và checkbox xác nhận đã đọc hướng dẫn. Cả hai đều bị bỏ trống khi gửi. Hãy đề xuất cách đặt thông báo cạnh nhóm radio, cạnh checkbox và cách trỏ hai mục tổng hợp vào đích có thật.

### Bài 7: Quản lý focus và trạng thái cập nhật

Sau khi nhấn Gửi, script thêm một tổng hợp lỗi ở đầu trang và gọi `focus()` tới phần này. Đồng thời phần tổng hợp có `role="alert"`. Người dùng trình đọc màn hình đôi khi nghe cùng một thông báo hai lần. Hãy đề xuất cách tổ chức lại để không thông báo trùng, và nêu khi nào phải xóa `aria-invalid="true"` trên một trường.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Có thể dùng: “Hãy nhập email liên hệ”; “Ngày kết thúc không được trước ngày bắt đầu”; “Nội dung phản hồi cần ít nhất 20 đơn vị độ dài”. Tổng hợp gồm `<li><a href="#email">Email: Hãy nhập email liên hệ</a></li>`, các mục tương tự trỏ tới `#ngay-ket-thuc` và `#noi-dung`. Các ID phải tồn tại trên những điều khiển tương ứng.

**Bài 2:** Gắn `required` nếu email bắt buộc; sửa `loi-email` thành “Lỗi: Hãy nhập địa chỉ email hợp lệ.” và sửa input:

```html
<input id="email" name="email" type="email"
       value="khong-hop-le"
       required
       aria-invalid="true"
       aria-describedby="goi-y loi-email">
```

Trong trang thật, ID `goi-y` nên đặc trưng cho trường (ví dụ `goi-y-email`) để không đụng ID của trường khác.

**Bài 3:** Dùng `<h2>Có 2 lỗi cần sửa</h2>` và danh sách:

```html
<ul>
  <li><a href="#ho-ten">Họ tên: Hãy nhập họ tên.</a></li>
  <li><a href="#chu-de">Chủ đề: Hãy chọn một chủ đề.</a></li>
</ul>
```

Phần tử tổng hợp không cần `onclick` để có liên kết hữu ích.

**Bài 4:** Trình duyệt chạy native constraint validation trước khi phát sự kiện `submit`; nếu input `required` rỗng, lần gửi có thể bị chặn. Một hướng là giữ kiểm tra gốc và thiết kế thông báo server-side sau những lần gửi hợp lệ mà nghiệp vụ từ chối. Hướng khác là nâng cấp có chủ đích: chỉ đặt `form.noValidate = true` sau khi đã gắn listener kiểm tra, tự tạo lỗi từng trường và tổng hợp, rồi vẫn xác minh ở máy chủ.

**Bài 5:** Máy chủ cần trả lại trang có tổng hợp lỗi chứa liên kết tới Họ tên, thông điệp cạnh trường “Họ tên không được chỉ chứa dấu cách”, trạng thái `aria-invalid="true"` trên ô tên, và giữ email không nhạy cảm đã nhập. Không được gán lỗi giả cho email khi email hợp lệ; mọi giá trị phải được escape trước khi đặt vào HTML.

**Bài 6:** Nhóm radio dùng `fieldset`/`legend` và thông điệp của nhóm, liên kết qua `aria-describedby`. Checkbox có nhãn riêng, lỗi riêng và `aria-invalid` khi đang sai. Tổng hợp liên kết tới ID của radio đầu tiên hoặc một đích nhóm được thiết kế có thể nhận focus, và tới ID của checkbox xác nhận.

**Bài 7:** Chọn một chiến lược chính: focus tới tổng hợp sau khi cập nhật nội dung **hoặc** dùng live region để thông báo thay đổi nếu cần giữ focus; tránh đồng thời cả hai khi gây đọc lặp. Khi trường đã được kiểm tra lại và trở nên hợp lệ, phải xóa trạng thái `aria-invalid` cùng lỗi cũ và cập nhật tổng hợp theo dữ liệu mới.

</details>

## Ghi nhớ

- **Lỗi ngay tại trường** giải thích cách sửa; **tổng hợp lỗi** cho biết toàn bộ vấn đề và cung cấp liên kết để đi đến trường.
- Dùng **`label`**, **`aria-describedby`** và **`aria-invalid="true"`** khi lỗi đã được xác định; không dùng `placeholder` hay chỉ màu đỏ để thay lời giải thích.
- Phần tổng hợp cần có **tiêu đề, danh sách và liên kết `href="#id"`** trỏ tới đích thật. Kiểm tra hành vi focus khi dùng bàn phím hoặc công nghệ hỗ trợ.
- Hiểu rằng **native validation có thể chặn form trước sự kiện `submit`**; muốn giao diện lỗi tùy chỉnh phải thiết kế luồng một cách có chủ đích.
- Máy chủ là nơi kiểm tra cuối cùng. Phản hồi lỗi cần có trong HTML, giữ lại dữ liệu không nhạy cảm hợp lệ và không để CSS/JavaScript là điều kiện duy nhất để nhận biết lỗi.
- Khi lỗi biến mất hoặc gửi thành công, **cập nhật cả lỗi từng trường, danh sách tổng hợp và trạng thái truy cập được**, tránh lưu thông báo lỗi đã lỗi thời.

Một biểu mẫu trong **WEB_HTML** được thiết kế tốt không chỉ ngăn người dùng gửi dữ liệu sai: nó còn giúp họ **hiểu vấn đề, tìm đúng vị trí, sửa với ít công sức và gửi lại thành công**, ngay cả khi thiết bị, trình duyệt hoặc mạng hoạt động không thuận lợi.
