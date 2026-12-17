# `pattern` và mô tả định dạng để người dùng hiểu trước khi nhập

> **Chương:** Thiết kế dữ liệu nhập  
> **Trọng tâm:** Dùng thuộc tính `pattern` để mô tả **ràng buộc định dạng** cho những kiểu `<input>` phù hợp, đồng thời trình bày quy tắc bằng ngôn ngữ dễ hiểu **trước khi người dùng nhập**. Xây dựng biểu mẫu có nhãn, hướng dẫn, ví dụ hợp lệ, phản hồi sửa lỗi và cơ chế gửi dữ liệu vẫn dùng được khi CSS hoặc JavaScript gặp lỗi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `pattern` là gì, những loại `<input>` hỗ trợ thuộc tính này và giới hạn của nó.
2. Viết những biểu thức chính quy đơn giản cho dữ liệu có định dạng, ví dụ **mã học viên** `HT-2048` hoặc **mã tra cứu** gồm sáu chữ số.
3. Phân biệt **định dạng dữ liệu**, **giá trị thực sự hợp lệ theo nghiệp vụ** và **giá trị được máy chủ tin cậy**.
4. Tạo hướng dẫn luôn hiển thị bằng `<label>`, văn bản gợi ý và `aria-describedby`; không thay chúng bằng `placeholder` hoặc `title` đơn độc.
5. Kết hợp `required`, `minlength`, `maxlength`, `inputmode`, `autocomplete` và `type` đúng mục đích, tránh thêm ràng buộc trùng lặp hoặc phản tác dụng.
6. Giải thích cơ chế kiểm tra biểu mẫu: giá trị rỗng, giá trị sai `pattern`, sự kiện `invalid` và hành vi gửi biểu mẫu.
7. Kiểm thử giao diện bằng bàn phím, màn hình nhỏ, trình đọc màn hình và khi JavaScript/CSS không tải.
8. Xử lý lỗi tại máy chủ, giữ lại dữ liệu đã nhập an toàn và cho người dùng một hướng khắc phục cụ thể.

## 1. Vấn đề không phải chỉ là “đúng regex”

Hãy hình dung một trang học HTML yêu cầu nhập **mã học viên** theo quy ước:

~~~text
Hai chữ cái viết hoa, dấu gạch ngang, bốn chữ số.
Ví dụ hợp lệ: HT-2048
~~~

Nếu chỉ cung cấp ô nhập với nhãn “Mã học viên”, người dùng có thể thử:

~~~text
ht2048
HT2048
HT-2048
HT-20A8
~~~

Chỉ chuỗi thứ ba phù hợp với quy ước minh họa. Nhưng khi quy tắc **không được nói trước**, người dùng có thể phải nhấn nút Gửi, gặp lỗi, đoán yêu cầu rồi nhập lại.

Mục tiêu thiết kế tốt hơn gồm **hai phần bổ sung**:

1. **Định nghĩa kỹ thuật:** biểu thức `pattern` cho phép trình duyệt kiểm tra một phần quy tắc.
2. **Hướng dẫn bằng ngôn ngữ tự nhiên:** văn bản luôn hiện rõ **trước khi nhập**, nêu cấu trúc và ví dụ.

Mã HTML ban đầu:

~~~html
<label for="ma-hoc-vien">Mã học viên</label>
<p id="huong-dan-ma">
  Gồm 2 chữ cái IN HOA, dấu gạch ngang (-) và 4 chữ số.
  Ví dụ: HT-2048.
</p>

<input
  id="ma-hoc-vien"
  name="maHocVien"
  type="text"
  pattern="[A-Z]{2}-[0-9]{4}"
  minlength="7"
  maxlength="7"
  aria-describedby="huong-dan-ma"
  required>
~~~

Các phần tử trên có công việc khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| `<label>` | Đặt tên cho trường nhập, giúp người dùng và công nghệ hỗ trợ nhận biết mục đích. |
| Đoạn `<p>` | Giải thích bằng lời cấu trúc hợp lệ **ngay trước khi nhập**. |
| `id="huong-dan-ma"` | Định danh văn bản gợi ý để có thể liên kết với trường. |
| `aria-describedby="huong-dan-ma"` | Đưa văn bản gợi ý vào mô tả truy cập của trường. |
| `pattern="[A-Z]{2}-[0-9]{4}"` | Ràng buộc cấu trúc kỹ thuật của chuỗi nhập. |
| `minlength="7" maxlength="7"` | Giới hạn độ dài theo quy định của trường này. |
| `required` | Không cho phép bỏ trống trong quá trình kiểm tra biểu mẫu thông thường. |
| `name="maHocVien"` | Tên cặp dữ liệu được gửi tới máy chủ. |

**Quy tắc cốt lõi:** viết `pattern` chính xác **không** miễn trách nhiệm giải thích. Người dùng không nên phải đọc regex để hiểu họ cần nhập gì.

## 2. `pattern` dùng cho những loại `<input>` nào?

Thuộc tính `pattern` của HTML biểu diễn **biểu thức chính quy JavaScript** dùng để kiểm tra toàn bộ giá trị của một số loại điều khiển nhập văn bản:

| `type` | Có áp dụng `pattern`? | Ví dụ phù hợp |
| --- | --- | --- |
| `text` | Có | Mã học viên `HT-2048` |
| `search` | Có | Từ khóa theo cú pháp tìm kiếm do ứng dụng quy định, nếu thật sự cần |
| `tel` | Có | Số liên hệ theo một định dạng được ứng dụng xác định |
| `url` | Có | URL với ràng buộc bổ sung, nếu có lý do nghiệp vụ rõ ràng |
| `email` | Có | Email với một quy tắc phụ, nhưng cần tránh cấm các địa chỉ hợp lệ không cần thiết |
| `password` | Có | Quy tắc định dạng bổ sung, nếu chính sách mật khẩu được thiết kế hợp lý |
| `number` | **Không** | Dùng `min`, `max`, `step` cho số; mã định danh gồm chữ số nên thường dùng `text` |
| `date`, `time`, `datetime-local`, `month`, `week` | **Không** | Có định dạng và cơ chế kiểm tra riêng theo loại ngày giờ |
| `checkbox`, `radio`, `file` | **Không** | Những điều khiển này có cơ chế và ràng buộc khác |
| `<textarea>` | **Không** | Không có thuộc tính kiểm tra `pattern` theo cách của `<input>` |

Đặt `pattern` trên một loại phần tử không hỗ trợ **không khiến trình duyệt tự áp dụng** quy tắc đó. Nếu ô nhập không phù hợp với kiểu điều khiển hiện tại, hãy chọn loại phù hợp thay vì cố ép `pattern` vào mọi nơi.

### 2.1. `pattern` là **ràng buộc phía trình duyệt**, không phải tường bảo mật

Trong quá trình gửi biểu mẫu theo hành vi mặc định, trình duyệt có thể dùng `pattern` để ngăn giá trị sai định dạng. Tuy nhiên:

- Một chương trình HTTP có thể gửi request trực tiếp mà không sử dụng HTML.
- JavaScript hoặc DevTools có thể thay đổi thuộc tính hoặc cách gửi.
- Trình duyệt cũ hoặc môi trường đặc biệt có thể xử lý khác.
- `novalidate` và một số cơ chế gửi có thể bỏ qua kiểm tra tự động.
- Một chuỗi phù hợp với regex có thể vẫn là **mã không tồn tại** trong hệ thống.

**Máy chủ phải xác minh dữ liệu độc lập.** Với mã học viên, máy chủ cần kiểm tra cả định dạng, quyền xem thông tin và sự tồn tại của mã; không tin chỉ vì biểu mẫu gắn `pattern`.

## 3. Cú pháp `pattern`: hiểu đủ để viết ràng buộc dễ bảo trì

Ví dụ:

~~~html
<input
  name="maHocVien"
  type="text"
  pattern="[A-Z]{2}-[0-9]{4}">
~~~

Biểu thức `[A-Z]{2}-[0-9]{4}` gồm:

| Thành phần regex | Ý nghĩa |
| --- | --- |
| `[A-Z]` | Một chữ cái Latin in hoa từ A đến Z |
| `{2}` | Lặp đúng hai lần phần đứng trước |
| `-` | Dấu gạch ngang thật, ở đây nằm **ngoài** lớp ký tự |
| `[0-9]` | Một chữ số từ 0 đến 9 |
| `{4}` | Lặp đúng bốn lần phần đứng trước |

Kết quả:

| Chuỗi nhập | Phù hợp `pattern`? | Vì sao |
| --- | --- | --- |
| `HT-2048` | Có | Hai chữ hoa, dấu `-`, bốn chữ số |
| `AB-0001` | Có | Các chữ số 0 đầu được giữ nguyên |
| `ht-2048` | Không | Chữ thường không nằm trong `[A-Z]` |
| `HT2048` | Không | Thiếu dấu gạch ngang |
| `HT-204` | Không | Chỉ có ba chữ số |
| `MHT-2048` | Không | Thừa một chữ cái |
| `HT-2048-` | Không | Thừa dấu gạch ngang cuối |

**Lưu ý:** dấu gạch ngang được đặt ngoài `[...]` để diễn tả ký tự `-`. Trong lớp ký tự, dấu này còn có thể dùng mô tả khoảng ký tự; với cú pháp `v` hiện hành của JavaScript, ký tự đặc biệt đặt ở vị trí cần diễn giải nguyên văn phải được escape đúng cách.

### 3.1. Regex của `pattern` phải khớp **toàn bộ** giá trị

Một biểu thức `pattern` hợp lệ của HTML được kiểm tra như thể có điều kiện khớp **từ đầu đến cuối chuỗi**. Bạn thường **không cần viết** `^` và `$`:

~~~html
<input pattern="[0-9]{6}">
~~~

Ví dụ này chỉ chấp nhận một chuỗi gồm **đúng sáu chữ số** khi thực hiện kiểm tra định dạng. Chuỗi `abc123456xyz` không hợp lệ dù có chứa `123456` ở giữa.

**Không thêm dấu gạch chéo phân cách regex kiểu JavaScript** vào thuộc tính:

~~~html
<!-- Sai ý định: dấu / không được dùng như delimiter trong pattern HTML. -->
<input pattern="/[0-9]{6}/">

<!-- Đúng: chỉ viết phần biểu thức. -->
<input pattern="[0-9]{6}">
~~~

`pattern` là chuỗi biểu thức, không phải cú pháp nguyên vẹn của một literal JavaScript dạng `/.../`.

### 3.2. Một số cú pháp cơ bản thường gặp

| Cú pháp | Mục đích | Ví dụ ứng dụng |
| --- | --- | --- |
| `[0-9]` | Một chữ số ASCII | Mã tra cứu số |
| `[A-Z]` | Chữ Latin in hoa | Tiền tố mã học viên |
| `[a-z]` | Chữ Latin in thường | Một số mã kỹ thuật |
| `{6}` | Lặp đúng sáu lần | Đúng sáu chữ số |
| `{2,4}` | Lặp từ hai đến bốn lần | Chuỗi độ dài có giới hạn |
| `?` | Phần ngay trước có thể có hoặc không | Hậu tố tùy chọn |
| `+` | Một hoặc nhiều lần | Nhóm ký tự có ít nhất một ký tự |
| Phép chọn nhánh (*alternation*) | Lựa chọn giữa các nhánh regex | Chỉ khi thật sự cần nhiều định dạng |
| `(...)` | Gom một nhóm | Ràng buộc cấu trúc phức tạp hơn |

Biểu thức càng phức tạp càng khó giải thích và bảo trì. Với một trường nhập thông thường, ưu tiên quy tắc dễ mô tả bằng một câu hoặc một vài ví dụ, không viết regex lớn chỉ vì nó có vẻ “kiểm tra đủ mọi trường hợp”.

### 3.3. Cú pháp hiện hành sử dụng cờ `v`

Trong đặc tả HTML hiện hành, regex của `pattern` được biên dịch theo cú pháp JavaScript **Unicode sets**, tương ứng với cờ `v`. Cú pháp này hỗ trợ nhiều khả năng xử lý Unicode nhưng có các quy tắc escape đặc biệt, đặc biệt **bên trong lớp ký tự** `[...]`.

Ví dụ mã học viên `[A-Z]{2}-[0-9]{4}` dùng các tính năng cơ bản nên dễ hiểu. Nếu cần khớp dấu gạch ngang như một phần tử của lớp ký tự, hãy dùng ký tự escape thích hợp, chẳng hạn:

~~~html
<!-- Trong lớp ký tự, \- biểu diễn dấu gạch ngang thật. -->
<input pattern="[A-Z0-9\-]{4,10}">
~~~

Để dùng các biểu thức phức tạp gồm ngoặc, dấu gạch chéo, toán tử tập hợp hoặc Unicode, cần kiểm thử trên những trình duyệt mục tiêu theo quy tắc cờ `v`. Các bài viết cũ về `pattern` có thể dùng cờ `u` hoặc khác biệt cú pháp, nên không sao chép mọi regex từ nguồn cũ mà không xác minh.

**Một `pattern` không hợp lệ về cú pháp có thể bị trình duyệt bỏ qua khi kiểm tra.** Đừng nghĩ trang an toàn vì thuộc tính đã có chữ `pattern`. Dùng Console, DevTools và thử các giá trị sai để xác nhận quy tắc thật sự hoạt động.

### 3.4. Regex định dạng không xác minh dữ liệu nghiệp vụ

Ví dụ chuỗi `ZZ-9999` có thể phù hợp với `[A-Z]{2}-[0-9]{4}`, nhưng không có nghĩa một học viên mang mã đó tồn tại. Regex chỉ trả lời câu hỏi “Chuỗi có **hình dạng đúng** không?”, không trả lời “Mã này có được **cấp thật** không?”.

Tương tự:

- Số điện thoại đúng số chữ số chưa chắc có thuê bao hợp lệ.
- Email có định dạng phù hợp chưa chắc hộp thư tồn tại hoặc thuộc người dùng.
- URL có định dạng hợp lệ chưa chắc trang đích an toàn.
- Mã giảm giá đúng cú pháp chưa chắc được phép sử dụng hoặc còn hiệu lực.

Đó là các tầng kiểm tra riêng, đặc biệt khi hệ thống làm việc với dữ liệu thật hoặc phân quyền truy cập.

## 4. `required` và `pattern`: giá trị trống xử lý ra sao?

Một điểm dễ nhầm: `pattern` **không tự biến trường thành bắt buộc**.

~~~html
<label for="ma-gioi-thieu">Mã giới thiệu (không bắt buộc)</label>
<input
  id="ma-gioi-thieu"
  name="maGioiThieu"
  type="text"
  pattern="[A-Z]{2}-[0-9]{4}">
~~~

Trong ví dụ, người dùng có thể **để trống** trường và gửi biểu mẫu, vì không có `required`. Nếu có giá trị, nó cần phù hợp với `pattern` trong quá trình kiểm tra biểu mẫu thông thường.

Nếu trường bắt buộc:

~~~html
<label for="ma-bat-buoc">Mã học viên (bắt buộc)</label>
<input
  id="ma-bat-buoc"
  name="maHocVien"
  type="text"
  pattern="[A-Z]{2}-[0-9]{4}"
  required>
~~~

Trong điều kiện kiểm tra áp dụng:

| Giá trị | Không có `required` | Có `required` |
| --- | --- | --- |
| Rỗng | Có thể hợp lệ | Không hợp lệ do thiếu giá trị |
| `HT-2048` | Hợp lệ về định dạng | Hợp lệ về định dạng và có giá trị |
| `ht2048` | Không hợp lệ về định dạng | Không hợp lệ về định dạng |

Điểm khác biệt trong hệ thống thuộc tính tính hợp lệ:

- **`valueMissing`:** không có giá trị cho trường bắt buộc.
- **`patternMismatch`:** có giá trị nhưng không phù hợp biểu thức `pattern` hợp lệ.

Đừng viết `pattern` rất phức tạp để thay `required`. Hai thuộc tính có mục đích khác nhau và nên phối hợp rõ ràng.

## 5. Hướng dẫn định dạng phải có **trước khi nhập**

Thông báo lỗi sau khi gửi là cần thiết, nhưng **không thay thế thông tin trước khi nhập**. Một biểu mẫu có thể giúp người dùng tránh lỗi ngay từ đầu bằng cách viết quy tắc cạnh trường và đưa một ví dụ hợp lệ.

### 5.1. Nhãn + gợi ý luôn hiển thị + liên kết truy cập

~~~html
<label for="ma-hv-2">Mã học viên (bắt buộc)</label>
<p id="goi-y-ma-hv">
  Nhập 2 chữ cái viết hoa, dấu gạch ngang và 4 chữ số.
  Ví dụ: HT-2048. Không thêm khoảng trắng.
</p>
<input
  id="ma-hv-2"
  name="maHocVien"
  type="text"
  pattern="[A-Z]{2}-[0-9]{4}"
  minlength="7"
  maxlength="7"
  aria-describedby="goi-y-ma-hv"
  required>
~~~

**Vì sao cấu trúc này hữu ích?**

1. Người dùng nhìn thấy yêu cầu trước khi bắt đầu.
2. Văn bản được giữ lại khi trường có giá trị.
3. `aria-describedby` liên kết hướng dẫn với điều khiển, hữu ích cho trình đọc màn hình.
4. `pattern` giúp trình duyệt có thể phát hiện chuỗi không phù hợp.
5. Mã gửi tới máy chủ có thể được đối chiếu độc lập với quy tắc nghiệp vụ.

Nếu muốn dùng `<small>` thay `<p>` cho văn bản ngắn, vẫn cần bảo đảm dễ đọc và không sử dụng kiểu chữ quá nhỏ hoặc tương phản kém:

~~~html
<label for="ma-nho">Mã tra cứu</label>
<small id="goi-y-ma-nho">
  Gồm đúng 6 chữ số, ví dụ 004218.
</small>
<input
  id="ma-nho"
  name="maTraCuu"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  maxlength="6"
  aria-describedby="goi-y-ma-nho">
~~~

`<small>` có ngữ nghĩa nội dung phụ/chú thích; điều đó không đồng nghĩa phải làm chữ quá nhỏ.

### 5.2. `placeholder` không phải hướng dẫn thay thế

Ví dụ chưa đủ:

~~~html
<label for="ma-chi-placeholder">Mã học viên</label>
<input
  id="ma-chi-placeholder"
  name="maHocVien"
  placeholder="HT-2048"
  pattern="[A-Z]{2}-[0-9]{4}">
~~~

Placeholder biến mất hoặc thay đổi khi người dùng bắt đầu nhập trong nhiều giao diện; không bảo đảm luôn đọc được với người dùng công nghệ hỗ trợ hoặc khi trường đã có giá trị.

**Có thể thêm placeholder như thông tin phụ**, nhưng **quy tắc quan trọng phải là văn bản hiển thị ngoài trường**. Với ví dụ mã học viên, mô tả “hai chữ hoa – dấu gạch ngang – bốn chữ số” có ích hơn chỉ một placeholder `HT-2048`.

### 5.3. `title` chỉ là thông tin bổ sung

~~~html
<input
  name="maHocVien"
  pattern="[A-Z]{2}-[0-9]{4}"
  title="Hai chữ cái viết hoa, dấu gạch ngang, bốn chữ số">
~~~

Trình duyệt có thể sử dụng `title` trong những tình huống hiển thị giải thích ràng buộc, nhưng hành vi thông báo và khả năng truy cập **không đồng nhất**. Tooltip từ `title` có thể khó thấy trên màn hình cảm ứng, bàn phím hoặc công nghệ hỗ trợ.

Không dùng `title` làm **nơi duy nhất** chứa quy tắc định dạng. Nếu dùng `title`, nội dung phải chính xác và không mâu thuẫn với văn bản hướng dẫn ngoài trường.

### 5.4. Ví dụ đủ rõ, không yêu cầu người dùng đoán

So sánh:

| Gợi ý | Đánh giá |
| --- | --- |
| “Nhập đúng định dạng.” | Quá mơ hồ, không nói định dạng gì. |
| “Chỉ nhập ký tự hợp lệ.” | Không giải thích ký tự nào hợp lệ. |
| “Mã học viên: HT-2048.” | Có ví dụ nhưng thiếu quy tắc tổng quát. |
| “Hai chữ cái A–Z viết hoa, dấu `-` và bốn chữ số 0–9; ví dụ HT-2048.” | Rõ ràng, có thể tự kiểm tra trước khi nhập. |
| “Số liên hệ (không gồm khoảng trắng): đúng 10 chữ số, bắt đầu bằng 0.” | Rõ ràng **nếu đó đúng là quy tắc của ứng dụng**. |

**Gợi ý phải mô tả chính xác quy tắc đang được thực thi.** Không được viết “chấp nhận chữ thường hoặc in hoa” nhưng regex chỉ có `[A-Z]`. Nếu muốn người dùng nhập linh hoạt, cần sửa quy tắc và chiến lược chuẩn hóa, không chỉ sửa màu thông báo.

## 6. Thiết kế định dạng theo **ý nghĩa dữ liệu**, không theo hình dạng “số”

### 6.1. Mã sáu chữ số không phải đại lượng số học

Mã tra cứu:

~~~text
004218
~~~

là **chuỗi định danh**, không phải số lượng. Nếu dùng `type="number"`, bạn có thể gặp những vấn đề như:

- `pattern` **không áp dụng** cho `number`.
- Dữ liệu có thể bị diễn giải theo quy tắc số và mất ý nghĩa của các số `0` ở đầu.
- UI có thể xuất hiện nút tăng/giảm, không phù hợp với mã định danh.
- Giao diện có thể hỗ trợ những dạng nhập số không mong muốn cho mã, như dấu hoặc ký hiệu số mũ trong một số môi trường.

Với mã gồm chữ số, nên dùng:

~~~html
<label for="ma-tra-cuu">Mã tra cứu</label>
<p id="mo-ta-tra-cuu">
  Gồm đúng 6 chữ số 0–9. Ví dụ: 004218.
  Hãy giữ nguyên các số 0 ở đầu nếu có.
</p>
<input
  id="ma-tra-cuu"
  name="maTraCuu"
  type="text"
  inputmode="numeric"
  pattern="[0-9]{6}"
  minlength="6"
  maxlength="6"
  aria-describedby="mo-ta-tra-cuu"
  required>
~~~

Ở đây `type="text"` giữ định danh dưới dạng chữ, `inputmode="numeric"` **gợi ý bàn phím số** trên thiết bị hỗ trợ, còn `pattern` quy định định dạng. `inputmode` **không** phải cơ chế kiểm tra, và người dùng vẫn có thể dán hoặc nhập ký tự khác.

### 6.2. `inputmode` không thay `type` hoặc `pattern`

| Thuộc tính | Chức năng |
| --- | --- |
| `type="text"` | Chọn điều khiển nhập văn bản. |
| `type="tel"` | Cho biết nội dung là số điện thoại; thường cung cấp bàn phím thuận tiện. |
| `inputmode="numeric"` | Gợi ý bàn phím số trên một số thiết bị. |
| `inputmode="tel"` | Gợi ý bàn phím phù hợp số điện thoại. |
| `pattern="[0-9]{6}"` | Định nghĩa kiểm tra định dạng cho giá trị không rỗng. |
| `maxlength="6"` | Giới hạn độ dài nhập trên kiểu hỗ trợ. |
| `required` | Yêu cầu không để trống. |

Những cơ chế này **bổ sung nhau**, nhưng không phải càng nhiều thuộc tính càng tốt. Chỉ thêm thuộc tính cần để phản ánh yêu cầu thật, và bảo đảm không cản trở thao tác dán, nhập bằng công nghệ hỗ trợ hoặc bàn phím phần cứng.

### 6.3. Đừng ép tên người thành mã máy

Trường **họ và tên** thường cần hỗ trợ dấu tiếng Việt, dấu cách và nhiều quy ước tên khác nhau. Một regex như `[A-Za-z]+` sẽ **loại nhiều tên hợp lệ**, ví dụ có dấu hoặc có khoảng trắng.

~~~html
<!-- Không phù hợp với họ tên tự nhiên đa dạng. -->
<input name="hoTen" pattern="[A-Za-z]+">
~~~

Nếu không có quy tắc nghiệp vụ chặt chẽ và lý do chính đáng, **không nên áp dụng pattern cứng** cho tên người. Có thể dùng `type="text"`, `autocomplete="name"`, nhãn rõ ràng và giới hạn độ dài hợp lý, rồi kiểm tra an toàn và chất lượng dữ liệu phía máy chủ.

### 6.4. Email: ưu tiên `type="email"` trước

~~~html
<label for="email-lien-he">Email liên hệ</label>
<input
  id="email-lien-he"
  name="email"
  type="email"
  autocomplete="email"
  required>
~~~

`type="email"` đã có ràng buộc định dạng email cơ bản của HTML. Không cần sao chép một regex email dài vào `pattern` chỉ để có cảm giác kiểm tra chặt hơn. Regex email tự viết rất dễ **loại địa chỉ hợp lệ** hoặc **chấp nhận trường hợp không mong muốn**.

Nếu sản phẩm có quy định bổ sung chính đáng, ví dụ chỉ tài khoản của một tên miền tổ chức được đăng ký, có thể kiểm tra quy tắc đó ở máy chủ và hiển thị lý do rõ ràng trước khi nhập. **Không** coi một email “đúng cấu trúc” là địa chỉ thật sự tồn tại hoặc đã xác minh.

### 6.5. Điện thoại: một định dạng ví dụ không phải quy tắc cho mọi số

Nếu ứng dụng thử nghiệm yêu cầu **mã số liên hệ nội bộ** bắt đầu bằng `0` và có tổng cộng 10 chữ số:

~~~html
<label for="so-lien-he">Số liên hệ theo quy ước biểu mẫu này</label>
<p id="goi-y-so">
  Nhập đúng 10 chữ số, bắt đầu bằng 0;
  không dùng khoảng trắng hay dấu gạch ngang.
</p>
<input
  id="so-lien-he"
  name="soLienHe"
  type="tel"
  inputmode="tel"
  pattern="0[0-9]{9}"
  aria-describedby="goi-y-so"
  required>
~~~

**Giới hạn:** biểu thức `0[0-9]{9}` chỉ xác minh hình dạng được **quy ước cho biểu mẫu giả định**. Nó **không** chứng minh số là một số điện thoại đang hoạt động, hợp lệ theo tất cả kế hoạch đánh số hay dùng được cho người ở mọi quốc gia.

Nếu website phục vụ nhiều quốc gia, nên thiết kế cách nhập số quốc tế và chuẩn hóa bằng công cụ xử lý số điện thoại đáng tin cậy; tránh dùng một regex ngắn mang tính địa phương để chặn mọi số khác.

## 7. `minlength`, `maxlength` và `pattern` có nên dùng cùng nhau?

Có thể dùng chung nhưng phải hiểu mục đích:

~~~html
<input
  name="maHocVien"
  type="text"
  minlength="7"
  maxlength="7"
  pattern="[A-Z]{2}-[0-9]{4}">
~~~

- `minlength`/`maxlength` đặt giới hạn độ dài.
- `pattern` đặt **cấu trúc** hai chữ cái, một dấu gạch ngang và bốn chữ số.
- `required`, nếu thêm vào, yêu cầu phải có giá trị.

Với ví dụ này, regex đã định nghĩa độ dài bảy ký tự. Hai giới hạn độ dài là **thông tin bổ trợ**, không phải điều kiện bắt buộc về kỹ thuật. Đừng tạo quá nhiều quy tắc trùng lặp rồi để chúng mâu thuẫn khi thay đổi yêu cầu.

Ví dụ mâu thuẫn:

~~~html
<!-- Sai ý định: pattern yêu cầu 7 ký tự nhưng maxlength chỉ cho nhập 6. -->
<input
  name="ma"
  pattern="[A-Z]{2}-[0-9]{4}"
  maxlength="6"
  required>
~~~

Người dùng có thể không thể nhập đủ ký tự hợp lệ trong giao diện thông thường. Nếu cần đổi định dạng, **cập nhật đồng thời** regex, giới hạn độ dài, gợi ý và kiểm tra phía máy chủ.

## 8. Khi nào trình duyệt báo `patternMismatch`?

Trình duyệt có API **Constraint Validation** để kiểm tra các ràng buộc HTML. Với một `input` hỗ trợ `pattern`, một giá trị **không rỗng** không phù hợp với regex hợp lệ có thể làm thuộc tính `validity.patternMismatch` trở thành `true`.

Ví dụ:

~~~html
<form id="form-kiem-tra" action="/tra-cuu" method="get">
  <label for="ma-kiem-tra">Mã học viên</label>
  <p id="goi-y-kiem-tra">
    Hai chữ cái in hoa, dấu -, bốn chữ số; ví dụ HT-2048.
  </p>
  <input
    id="ma-kiem-tra"
    name="maHocVien"
    type="text"
    pattern="[A-Z]{2}-[0-9]{4}"
    aria-describedby="goi-y-kiem-tra"
    required>
  <button type="submit">Tra cứu</button>
</form>
~~~

Đọc trạng thái trong môi trường phát triển:

~~~js
const ma = document.getElementById("ma-kiem-tra");

console.log(ma.value);                    // Giá trị hiện tại.
console.log(ma.validity.valueMissing);    // Thiếu khi required.
console.log(ma.validity.patternMismatch); // Sai regex nếu có giá trị.
console.log(ma.validity.valid);           // Kết hợp các ràng buộc.
console.log(ma.validationMessage);        // Thông báo do trình duyệt cung cấp.
~~~

**Không dựa vào nội dung `validationMessage` để so sánh chuỗi cố định**, bởi thông báo có thể được dịch và thay đổi theo trình duyệt, hệ điều hành hoặc ngôn ngữ.

### 8.1. Vì sao `submit` có thể không xảy ra?

Khi người dùng kích hoạt nút gửi trong luồng HTML thông thường, trình duyệt kiểm tra ràng buộc trước khi gửi nếu quá trình kiểm tra được áp dụng. Nếu một điều khiển không hợp lệ:

- Trình duyệt có thể hiển thị thông báo lỗi và đưa focus tới trường.
- Biểu mẫu không được gửi qua hành vi thông thường.
- Sự kiện `invalid` được phát cho điều khiển không hợp lệ.
- Sự kiện `submit` thông thường **không** phát nếu quá trình gửi đã bị chặn vì không hợp lệ.

Do đó, không nên chỉ đăng ký sự kiện `submit` rồi kỳ vọng nó sẽ xử lý **mọi** lỗi định dạng của trình duyệt.

### 8.2. `checkValidity()` và `reportValidity()`

Các API có mục đích khác nhau:

~~~js
const form = document.getElementById("form-kiem-tra");

// Kiểm tra ràng buộc và trả về true/false.
const hopLe = form.checkValidity();
console.log("Hợp lệ theo trình duyệt:", hopLe);

// Kiểm tra và yêu cầu trình duyệt trình bày phản hồi nếu cần.
// Chỉ gọi trong luồng UI phù hợp, không gọi lặp liên tục khi gõ.
// form.reportValidity();
~~~

Nếu muốn gửi bằng JavaScript mà vẫn qua kiểm tra và sự kiện submit bình thường, có thể dùng `form.requestSubmit()` trong môi trường hỗ trợ. API `form.submit()` cũ **bỏ qua quá trình kiểm tra ràng buộc và không phát sự kiện `submit` thông thường**.

### 8.3. `novalidate` không phải cơ chế “hợp thức hóa” dữ liệu

~~~html
<form action="/tra-cuu" method="get" novalidate>
  <input name="maHocVien" pattern="[A-Z]{2}-[0-9]{4}">
  <button type="submit">Gửi</button>
</form>
~~~

`novalidate` trên `<form>` yêu cầu bỏ qua kiểm tra ràng buộc tự động trong lần gửi theo cơ chế tương ứng. Một nút submit còn có thể dùng `formnovalidate` để bỏ qua kiểm tra khi gửi qua nút đó.

Điều này **không** khiến một mã sai thành mã hợp lệ trong nghiệp vụ. Máy chủ vẫn phải kiểm tra định dạng và quyền truy cập. Chỉ sử dụng bỏ qua kiểm tra khi có luồng phù hợp, ví dụ **lưu nháp** chưa hoàn thiện.

## 9. Phản hồi lỗi phải giúp **sửa được**, không chỉ đánh dấu sai

Một thông báo “Giá trị không hợp lệ” khiến người dùng tiếp tục phải đoán. Tốt hơn:

> Mã học viên chưa đúng. Hãy nhập hai chữ cái A–Z viết hoa, dấu gạch ngang và bốn chữ số, ví dụ HT-2048.

Hướng dẫn này cần tồn tại **trước khi nhập**; khi có lỗi, thông báo bổ sung nên nói rõ trường nào sai và cách sửa.

### 9.1. Lỗi phía máy chủ ở gần trường liên quan

Ví dụ khi máy chủ đã xác định chuỗi không phù hợp:

~~~html
<form action="/tra-cuu" method="get">
  <label for="ma-loi">Mã học viên</label>
  <p id="quy-tac-ma">
    Dùng hai chữ cái viết hoa, dấu - và bốn chữ số.
    Ví dụ: HT-2048.
  </p>
  <p id="loi-ma" role="alert">
    Mã vừa nhập chưa đúng định dạng. Hãy sửa theo ví dụ phía trên.
  </p>

  <input
    id="ma-loi"
    name="maHocVien"
    type="text"
    pattern="[A-Z]{2}-[0-9]{4}"
    value="ht2048"
    aria-describedby="quy-tac-ma loi-ma"
    aria-invalid="true"
    required>

  <button type="submit">Tra cứu lại</button>
</form>
~~~

Trong ví dụ:

- `aria-describedby="quy-tac-ma loi-ma"` trỏ đến **cả hướng dẫn và thông báo lỗi**.
- `aria-invalid="true"` thông báo trạng thái lỗi đã được xác định.
- Dữ liệu `ht2048` được giữ để người dùng sửa, thay vì buộc nhập lại từ đầu.
- Văn bản lỗi có nội dung cụ thể, không chỉ dùng màu đỏ.

**Đây là trạng thái lỗi minh họa**, không phải đoạn nên xuất hiện vĩnh viễn trên mọi lần mở trang. Khi không có lỗi, không giữ `aria-invalid="true"` hoặc thông báo lỗi cũ. Nếu được cập nhật động, vùng thông báo cần tránh lặp đọc quá nhiều lần và phải phù hợp với luồng focus.

**Bảo mật khi trả lại giá trị:** đoạn `value` do người dùng gửi phải được **escape đúng ngữ cảnh thuộc tính HTML** trước khi máy chủ đưa vào trang. Đừng phản chiếu thẳng chuỗi đầu vào không tin cậy vào HTML, vì có thể tạo lỗ hổng chèn mã. Ví dụ dùng dữ liệu tĩnh minh họa nên không trình bày triển khai template phía máy chủ ở đây.

### 9.2. Phản hồi khi mã đúng định dạng nhưng không tồn tại

Hai loại lỗi khác nhau:

| Trường hợp | Phản hồi phù hợp |
| --- | --- |
| `ht2048` | “Mã chưa đúng định dạng. Hãy nhập như HT-2048.” |
| `ZZ-9999` đúng regex nhưng hệ thống không có dữ liệu | “Không tìm thấy mã phù hợp.” hoặc phản hồi theo chính sách quyền truy cập |

Trong những hệ thống có thông tin cá nhân hoặc dữ liệu cần bảo vệ, việc báo mã nào tồn tại có thể làm lộ thông tin. Máy chủ cần có chính sách xác thực, phân quyền và nội dung lỗi phù hợp; không được chỉ dựa vào regex để quyết định cho phép truy cập hồ sơ học viên.

## 10. Tăng cường bằng JavaScript mà không phụ thuộc JavaScript

### 10.1. Nền tảng không cần script

Biểu mẫu HTML đơn giản:

~~~html
<form action="/tra-cuu" method="get">
  <label for="ma-doc-lap">Mã học viên</label>
  <p id="goi-y-doc-lap">
    Hai chữ hoa, dấu - và bốn chữ số. Ví dụ HT-2048.
  </p>
  <input
    id="ma-doc-lap"
    name="maHocVien"
    pattern="[A-Z]{2}-[0-9]{4}"
    aria-describedby="goi-y-doc-lap"
    required>
  <button type="submit">Tra cứu</button>
</form>
~~~

vẫn có nhãn, gợi ý, ràng buộc và nút gửi ngay cả khi JavaScript chưa tải. Trình duyệt có thể gửi GET đến `/tra-cuu`, **nếu máy chủ cung cấp endpoint đó**.

CSS có thể đổi màu lỗi, khoảng cách và bố cục nhưng không nên là nơi duy nhất cung cấp thông tin định dạng. Ví dụ, không dùng CSS pseudo-element `::after` để tạo toàn bộ câu hướng dẫn mà không có văn bản tương ứng trong HTML.

### 10.2. Chỉ thêm kiểm tra tùy biến khi thật sự cần

Nếu cần thông báo cụ thể hơn cho một điều kiện **không diễn đạt dễ dàng bằng ràng buộc HTML**, JavaScript có thể dùng `setCustomValidity()` và làm mới trạng thái:

~~~html
<form id="dang-ky-vi-du" action="/dang-ky" method="post">
  <label for="ma-nhom">Mã nhóm thực hành</label>
  <p id="mo-ta-nhom">
    Gồm đúng 2 chữ cái viết hoa và 2 chữ số;
    ví dụ HT12.
  </p>
  <input
    id="ma-nhom"
    name="maNhom"
    type="text"
    pattern="[A-Z]{2}[0-9]{2}"
    aria-describedby="mo-ta-nhom"
    required>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

~~~js
const inputMaNhom = document.getElementById("ma-nhom");

if (inputMaNhom) {
  inputMaNhom.addEventListener("input", () => {
    // Xóa lỗi tùy biến cũ khi người dùng chỉnh sửa.
    inputMaNhom.setCustomValidity("");
  });

  inputMaNhom.addEventListener("invalid", () => {
    if (inputMaNhom.validity.valueMissing) {
      inputMaNhom.setCustomValidity("Hãy nhập mã nhóm, ví dụ HT12.");
    } else if (inputMaNhom.validity.patternMismatch) {
      inputMaNhom.setCustomValidity(
        "Dùng 2 chữ cái in hoa rồi 2 chữ số, ví dụ HT12."
      );
    }
  });
}
~~~

Mẫu này bổ sung thông báo tùy biến bằng JavaScript nhưng **không ngăn hành vi gửi HTML mặc định khi hợp lệ**. Nếu script không chạy, trình duyệt vẫn có `required` và `pattern` để kiểm tra cơ bản.

**Lưu ý khi tự tạo lỗi:** một thông báo không rỗng từ `setCustomValidity()` sẽ giữ điều khiển **không hợp lệ** cho đến khi được xóa bằng `setCustomValidity("")`. Vì vậy, phải xóa lỗi cũ đúng lúc. Tại môi trường sản phẩm, cần kiểm tra luồng `invalid`/`input`, tránh ghi đè những lỗi khác và không phát thông báo liên tục gây khó sử dụng.

### 10.3. Tránh kiểm tra quá sớm hoặc quá gắt

Khi người dùng mới nhập `H`, điều khiển chưa thể khớp quy tắc `HT-2048` vì họ còn đang gõ. Nếu bạn hiện lỗi đỏ lớn hoặc phát thông báo âm thanh sau **mỗi** ký tự, trải nghiệm sẽ khó chịu.

Cách tiếp cận thường tốt hơn:

1. Hiển thị hướng dẫn định dạng **trước khi nhập**.
2. Cho phép người dùng hoàn tất chuỗi mà không bị chặn vô cớ.
3. Khi phù hợp, phản hồi sau khi rời trường (*blur*) hoặc khi người dùng cố gửi.
4. Nếu phản hồi trong lúc gõ, thể hiện trạng thái nhẹ nhàng và không sử dụng thông báo gây gián đoạn.
5. Khi có lỗi, đưa hướng dẫn sửa rõ ràng, không chỉ một biểu tượng hoặc màu.

Thuộc tính `pattern` là một ràng buộc, không phải lý do bắt người dùng nhập mọi ký tự đúng ngay từ phím đầu tiên.

## 11. Ký tự Unicode, khoảng trắng và việc “tự sửa dữ liệu”

### 11.1. `[A-Z]` không phải “mọi chữ cái”

`[A-Z]` chỉ nhận các chữ Latin in hoa trong dải A–Z. Nó **không** đại diện cho mọi chữ có dấu tiếng Việt hoặc mọi chữ viết của ngôn ngữ khác.

Nếu một trường mã kỹ thuật **được quy định chỉ dùng ASCII**, điều này hoàn toàn có thể phù hợp. Nhưng đối với **họ tên, địa chỉ, tên địa điểm hoặc nội dung tự do**, hạn chế ASCII thường gây lỗi không cần thiết.

Trong những trường hợp thật sự cần xử lý Unicode trong regex, JavaScript có các thuộc tính Unicode như `\p{L}` cho các chữ cái và cơ chế cờ `v` hiện hành; tuy nhiên, bài toán tên người vẫn phức tạp hơn một nhóm regex đơn giản. Không khuyến nghị tự tạo một mẫu chung cho mọi tên người chỉ bằng một biểu thức ngắn.

### 11.2. Khoảng trắng đầu/cuối không tự biến mất

Ví dụ người dùng dán:

~~~text
 HT-2048 
~~~

Nếu regex là `[A-Z]{2}-[0-9]{4}`, chuỗi có khoảng trắng đầu hoặc cuối **không khớp**, bởi `pattern` kiểm tra toàn bộ giá trị. Trình duyệt không có nghĩa vụ tự xóa khoảng trắng cho mọi kiểu điều khiển.

Có hai lựa chọn thiết kế:

- **Quy tắc yêu cầu không có khoảng trắng:** nói rõ trước khi nhập, như ví dụ mã học viên.
- **Ứng dụng chấp nhận dữ liệu có khoảng trắng thừa:** thiết kế bước chuẩn hóa có chủ đích và nhất quán, thường ở máy chủ; có thể tăng cường phía trình duyệt để phản hồi thân thiện.

Nếu dùng JavaScript để tự trim, hãy bảo đảm không làm thay đổi những dữ liệu mà khoảng trắng **thực sự có ý nghĩa** như mật khẩu hoặc nội dung văn bản.

### 11.3. Hiển thị chữ hoa bằng CSS không thay giá trị gửi

~~~css
.ma-viet-hoa {
  text-transform: uppercase;
}
~~~

CSS trên có thể làm chữ **trông như chữ hoa** nhưng **không tự đổi giá trị của trường trong dữ liệu gửi**. Người dùng nhập `ht-2048` có thể thấy `HT-2048` do CSS, trong khi `input.value` vẫn là `ht-2048` và `pattern="[A-Z]{2}-[0-9]{4}"` vẫn không khớp.

Đừng dùng một thay đổi **trình bày** để giả vờ dữ liệu đã được chuẩn hóa.

### 11.4. Không thay dữ liệu người dùng một cách âm thầm

Tự biến `ht-2048` thành `HT-2048` có thể hợp lý nếu đây là mã kỹ thuật không phân biệt hoa thường và sản phẩm có chính sách chuẩn hóa rõ ràng. Nhưng với mật khẩu hoặc dữ liệu có phân biệt chữ hoa/thường, tự sửa có thể gây hậu quả nghiêm trọng.

Đưa yêu cầu vào văn bản rõ ràng, cân nhắc xác thực ở máy chủ và chỉ chuẩn hóa khi đã định nghĩa rõ ý nghĩa của dữ liệu.

## 12. Kiểm tra biểu mẫu khi CSS, JavaScript hoặc mạng gặp lỗi

Chức năng nhập dữ liệu cơ bản nên có trong HTML ban đầu, thay vì chỉ xuất hiện sau khi tải một script lớn.

### 12.1. Nếu CSS tải chậm hoặc không tải

Kiểm tra:

- Nhãn và hướng dẫn vẫn **hiện như văn bản HTML**.
- Trường nhập và nút Gửi vẫn có mặt, theo thứ tự DOM hợp lý.
- Yêu cầu định dạng không chỉ được truyền đạt qua màu, biểu tượng hoặc CSS `content`.
- Trường không bị CSS che khi phóng to hoặc trên màn hình hẹp.

Đây là lý do nên đặt câu hướng dẫn trong `<p id="...">` hoặc `<small id="...">` thay vì chỉ trong hiệu ứng tooltip phụ thuộc CSS.

### 12.2. Nếu JavaScript chưa chạy

Trình duyệt vẫn có thể áp dụng `required`, `pattern` và gửi biểu mẫu bằng `<button type="submit">`. Không cần sự kiện `click` tự viết để có hành vi submit cơ bản.

Ngược lại, nếu form được tạo hoàn toàn bởi script:

~~~html
<!-- Rủi ro: nếu script không chạy, người dùng không có form. -->
<div id="form-root"></div>
<script src="/assets/form-app.js"></script>
~~~

thì biểu mẫu có thể không có mặt khi JavaScript lỗi. Với tác vụ quan trọng, cần HTML form từ máy chủ hoặc một đường dự phòng thật sự.

### 12.3. Nếu máy chủ từ chối dữ liệu

Máy chủ cần trả thông báo rõ ràng cho người dùng, kể cả khi dữ liệu vượt qua regex phía trình duyệt. Ví dụ:

- Sai cú pháp: “Mã học viên phải có dạng HT-2048.”
- Mã không tồn tại: thông báo phù hợp với quyền truy cập và chính sách bảo mật.
- Hệ thống bận: thông báo thử lại, không khẳng định dữ liệu đã được xử lý.

Người dùng không nên mất tất cả nội dung vừa nhập khi sửa một trường, trừ khi có lý do an toàn rõ ràng.

### 12.4. Nếu mất mạng giữa lúc gửi

Biểu mẫu với `action` thật vẫn có thể tạo request, nhưng không bảo đảm máy chủ nhận hoặc xử lý thành công. Khi mạng lỗi sau khi gửi, hệ thống có thể không biết ngay liệu yêu cầu đã được xử lý.

Đối với thao tác thay đổi trạng thái (đăng ký, tạo đơn, thanh toán), cần quy trình thông báo và xử lý trùng lặp phù hợp. `pattern` chỉ kiểm tra một **dạng chuỗi**, không giải quyết lỗi mạng hoặc giao dịch.

## 13. Ví dụ hoàn chỉnh: tra cứu mã học viên và đăng ký liên hệ

Trang dưới đây có hai chức năng độc lập:

1. **Tra cứu** bằng GET với mã `HT-2048` theo định dạng cố định.
2. **Đăng ký liên hệ** bằng POST với tên và email, không áp dụng regex ASCII bất hợp lý cho tên người.

Các đường dẫn `/tra-cuu`, `/dang-ky-lien-he` chỉ là endpoint **minh họa**. Khi triển khai, máy chủ phải có các tuyến xử lý và kiểm tra dữ liệu thật.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Tra cứu mã học viên và đăng ký liên hệ theo định dạng rõ ràng.">
    <title>Tra cứu và đăng ký liên hệ học HTML</title>
    <style>
      body {
        max-width: 46rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }
      .truong {
        margin-block: 1rem;
      }
      .truong label {
        display: block;
        font-weight: 600;
      }
      .goi-y {
        margin-block: 0.25rem;
      }
      input,
      button {
        max-width: 100%;
        font: inherit;
      }
      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 2px;
      }
    </style>
  </head>
  <body>
    <header>
      <p>Nền tảng học HTML</p>
    </header>

    <main>
      <h1>Tra cứu và đăng ký liên hệ</h1>

      <section aria-labelledby="tra-cuu-heading">
        <h2 id="tra-cuu-heading">Tra cứu mã học viên</h2>
        <form action="/tra-cuu" method="get">
          <div class="truong">
            <label for="ma-hoc-vien">Mã học viên (bắt buộc)</label>
            <p class="goi-y" id="dinh-dang-ma">
              Gồm 2 chữ cái A–Z in hoa, dấu gạch ngang và
              4 chữ số. Ví dụ: HT-2048. Không thêm khoảng trắng.
            </p>
            <input
              id="ma-hoc-vien"
              name="maHocVien"
              type="text"
              pattern="[A-Z]{2}-[0-9]{4}"
              minlength="7"
              maxlength="7"
              autocomplete="off"
              aria-describedby="dinh-dang-ma"
              required>
          </div>
          <button type="submit">Tra cứu mã học viên</button>
        </form>
      </section>

      <section aria-labelledby="dang-ky-heading">
        <h2 id="dang-ky-heading">Đăng ký nhận thông tin</h2>
        <p>
          Nhập tên và địa chỉ email để bộ phận hỗ trợ
          có thể trả lời khi hệ thống đã xử lý yêu cầu.
        </p>

        <form action="/dang-ky-lien-he" method="post">
          <div class="truong">
            <label for="ho-ten">Họ và tên (bắt buộc)</label>
            <input
              id="ho-ten"
              name="hoTen"
              type="text"
              autocomplete="name"
              maxlength="120"
              required>
          </div>

          <div class="truong">
            <label for="email">Email liên hệ (bắt buộc)</label>
            <p class="goi-y" id="goi-y-email">
              Nhập địa chỉ email bạn có thể nhận thư,
              ví dụ hocvien@example.org.
            </p>
            <input
              id="email"
              name="email"
              type="email"
              autocomplete="email"
              aria-describedby="goi-y-email"
              required>
          </div>

          <button type="submit">Gửi đăng ký liên hệ</button>
        </form>
      </section>
    </main>

    <footer>
      <p>Thông tin chung của khóa học HTML.</p>
    </footer>
  </body>
</html>
~~~

### 13.1. Các lựa chọn có chủ đích

- Phần tra cứu dùng `type="text"` và `pattern` vì mã gồm ký tự chữ, dấu và số, không phải một đại lượng.
- Gợi ý được **hiển thị ngoài trường** và liên kết bằng `aria-describedby`.
- Họ tên dùng `type="text"` và không bị giới hạn trong `[A-Za-z]`.
- Email dùng `type="email"`, không sao chép một regex email phức tạp không cần thiết.
- GET được dùng cho tra cứu vì đây là yêu cầu đọc dữ liệu; POST được dùng cho đăng ký vì máy chủ có thể ghi nhận yêu cầu.
- Không có script bắt buộc để tạo các trường hoặc gửi biểu mẫu.
- Nếu CSS không tải, hướng dẫn vẫn là đoạn văn HTML dễ đọc.
- Máy chủ phải kiểm tra mã học viên, email, quyền truy cập, bảo mật và phản hồi thành công/lỗi trước khi hiển thị kết quả.

### 13.2. Dữ liệu gửi có dạng gì?

Nếu người dùng nhập mã `HT-2048` và gửi form tra cứu, trình duyệt có thể điều hướng đến:

~~~text
/tra-cuu?maHocVien=HT-2048
~~~

Nếu form đăng ký được gửi bằng POST, dữ liệu `hoTen` và `email` thường nằm trong **phần thân yêu cầu** theo cách mã hóa biểu mẫu mặc định. Không có `pattern` nào tự chứng minh email có thể nhận thư hoặc máy chủ đã lưu đăng ký.

**Lưu ý riêng tư:** nếu một mã tra cứu là bí mật hoặc có thể mở dữ liệu nhạy cảm, đừng tự động đưa mã vào GET/query. Cần thiết kế xác thực và kênh gửi phù hợp, cân nhắc POST và kiểm soát truy cập. Việc dùng GET ở ví dụ chỉ phù hợp khi mã minh họa và nghiệp vụ tra cứu **không xem mã như bí mật**.

## 14. Quy trình kiểm thử: nội dung, kỹ thuật và khả năng tiếp cận

### 14.1. Kiểm tra bằng tay

Với ô mã học viên trong ví dụ:

1. Mở trang và **đọc hướng dẫn trước khi chạm vào ô nhập**.
2. Chỉ dùng bàn phím: nhấn Tab đến ô và nút Gửi, quan sát focus.
3. Thử để trống rồi gửi: trường `required` phải được trình duyệt xem xét.
4. Nhập `ht-2048`: kiểm tra lỗi chữ thường.
5. Nhập `HT2048`: kiểm tra lỗi thiếu gạch ngang.
6. Nhập `HT-2048`: kiểm tra trạng thái hợp lệ về định dạng.
7. Thử mã đúng regex nhưng không có trong hệ thống: xác minh lỗi nghiệp vụ do máy chủ xử lý.
8. Dán chuỗi có khoảng trắng và xem quy tắc đang xử lý ra sao.
9. Bật phóng to và thử màn hình hẹp; hướng dẫn không bị che hoặc cắt.
10. Tắt JavaScript rồi tải lại; form vẫn hiện và có thể gửi tới endpoint thực.
11. Chặn CSS rồi tải lại; nhãn và gợi ý vẫn hiện bằng văn bản.
12. Thử trình đọc màn hình nếu có: tên trường, yêu cầu bắt buộc và mô tả định dạng được công bố rõ.

### 14.2. Ma trận kiểm thử

| Mã | Đầu vào/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| PAT-01 | Trường `required` rỗng | Không gửi bình thường khi ràng buộc được áp dụng; người dùng biết phải nhập. |
| PAT-02 | `HT-2048` | Khớp định dạng; bước xác minh nghiệp vụ vẫn do máy chủ thực hiện. |
| PAT-03 | `ht-2048` | Không khớp do chữ thường. |
| PAT-04 | `HT2048` | Không khớp vì thiếu dấu `-`. |
| PAT-05 | `HT-204` | Không khớp vì thiếu một chữ số. |
| PAT-06 | `ZZ-9999` | Khớp regex; máy chủ vẫn kiểm tra có dữ liệu và quyền truy cập. |
| PAT-07 | Mã sáu chữ số `004218` | Giữ nguyên số 0 đầu khi dùng `type="text"`. |
| PAT-08 | Mã sáu chữ số có chữ cái | Bị kiểm tra sai định dạng với `pattern="[0-9]{6}"`. |
| PAT-09 | Trường có `pattern` nhưng không có `required` bị để trống | Có thể vượt qua kiểm tra định dạng nếu không có lỗi khác. |
| PAT-10 | Một `pattern` sai cú pháp | Không được tin rằng ràng buộc có hiệu lực; phát hiện bằng kiểm tra thực tế. |
| PAT-11 | Họ tên có dấu tiếng Việt | Không bị regex ASCII cứng từ chối nếu trường tên không đặt giới hạn đó. |
| PAT-12 | CSS bị chặn | Nhãn và gợi ý vẫn đọc được trong HTML. |
| PAT-13 | JavaScript bị chặn | Form HTML tĩnh vẫn gửi được theo GET/POST nếu endpoint thật tồn tại. |
| PAT-14 | Máy chủ trả lỗi định dạng | Lỗi dễ hiểu, giữ dữ liệu không nhạy cảm đã nhập, liên kết lỗi với trường. |
| PAT-15 | Chỉ dùng bàn phím hoặc công nghệ hỗ trợ | Có tên trường, mô tả định dạng và thứ tự focus hợp lý. |
| PAT-16 | Tải chậm/lỗi mạng khi gửi | Không khẳng định dữ liệu đã được xử lý khi chưa nhận phản hồi đáng tin cậy. |

### 14.3. Kiểm tra trạng thái qua Console

Trong môi trường có JavaScript:

~~~js
const input = document.querySelector('input[name="maHocVien"]');

if (input) {
  for (const value of ["", "HT-2048", "ht-2048", "HT2048", "ZZ-9999"]) {
    input.value = value;
    console.log({
      value,
      valid: input.validity.valid,
      valueMissing: input.validity.valueMissing,
      patternMismatch: input.validity.patternMismatch
    });
  }
}
~~~

Đây là **kiểm tra tại DOM**, không tự gửi request. Mã trên chủ động thay giá trị của điều khiển trong môi trường thử nghiệm. Muốn biết điều gì đã gửi thực tế, hãy xem **Network** của DevTools hoặc phản hồi từ endpoint thử nghiệm.

### 14.4. Kiểm tra phía máy chủ

Máy chủ phải lặp lại các kiểm tra quan trọng và bảo vệ hệ thống:

- Bắt buộc có giá trị khi nghiệp vụ yêu cầu, không chỉ tin `required`.
- Xác minh định dạng bằng bộ xử lý an toàn và giới hạn chiều dài.
- Kiểm tra mã thật sự tồn tại và người dùng có quyền truy cập.
- Không lưu hoặc phản chiếu dữ liệu đầu vào không tin cậy vào HTML mà thiếu escape phù hợp.
- Không dùng regex quá phức tạp trên chuỗi dài không giới hạn gây tốn tài nguyên.
- Trả lỗi rõ ràng nhưng không tiết lộ dữ liệu nhạy cảm hoặc trạng thái tài khoản trái phép.
- Ghi nhận lỗi/tình trạng mạng đúng cách và không tự khẳng định thành công nếu chưa xử lý.

## 15. Những lỗi thường gặp và cách sửa

### Lỗi A — Chỉ đặt `pattern`, không giải thích định dạng

~~~html
<!-- Thiếu gợi ý: người dùng phải đoán cấu trúc. -->
<label for="ma-a">Mã học viên</label>
<input id="ma-a" name="ma" pattern="[A-Z]{2}-[0-9]{4}">
~~~

Sửa bằng hướng dẫn hiển thị trước trường:

~~~html
<label for="ma-a">Mã học viên</label>
<p id="goi-y-a">Hai chữ in hoa, dấu - và bốn chữ số. Ví dụ HT-2048.</p>
<input
  id="ma-a"
  name="ma"
  pattern="[A-Z]{2}-[0-9]{4}"
  aria-describedby="goi-y-a">
~~~

### Lỗi B — Dùng `placeholder` làm nhãn và hướng dẫn duy nhất

~~~html
<!-- Không đủ: thiếu label, hướng dẫn biến mất khi gõ. -->
<input placeholder="HT-2048" pattern="[A-Z]{2}-[0-9]{4}">
~~~

Sửa bằng `<label>`, đoạn mô tả gắn bằng `aria-describedby` và `name` nếu cần gửi dữ liệu.

### Lỗi C — Đặt `pattern` trên `type="number"`

~~~html
<!-- Không áp dụng pattern như mong muốn; mã có thể mất số 0 đầu. -->
<input type="number" name="ma" pattern="[0-9]{6}">
~~~

Sửa:

~~~html
<input
  type="text"
  name="ma"
  inputmode="numeric"
  pattern="[0-9]{6}">
~~~

### Lỗi D — Chỉ định định dạng sai trong văn bản

~~~html
<p>Cho phép chữ thường hoặc in hoa.</p>
<input pattern="[A-Z]{2}-[0-9]{4}">
~~~

Mô tả không khớp quy tắc. Phải thống nhất giữa **mô tả**, **regex**, **cách chuẩn hóa** và **kiểm tra máy chủ**.

### Lỗi E — Regex chỉ khớp một phần nhưng người viết hiểu nhầm

~~~html
<input pattern="[0-9]{6}">
~~~

Biểu thức trên **không** chấp nhận `ABC123456XYZ`, vì `pattern` yêu cầu khớp **toàn chuỗi**. Nếu nghiệp vụ cần mã chứa tiền tố, phải diễn đạt toàn bộ định dạng và cập nhật gợi ý.

### Lỗi F — Bỏ `required` nhưng nghĩ regex sẽ chặn rỗng

~~~html
<input name="ma" pattern="[A-Z]{2}-[0-9]{4}">
~~~

Nếu muốn bắt buộc có mã, cần thêm `required`. Nếu trường tùy chọn, giải thích rõ “không bắt buộc”.

### Lỗi G — Tự kiểm tra email bằng regex quá hạn chế

~~~html
<!-- Regex đơn giản có thể loại các địa chỉ thực tế hợp lệ. -->
<input type="text" name="email" pattern="[A-Za-z]+@[A-Za-z]+">
~~~

Sửa cơ bản:

~~~html
<label for="email-dung">Email</label>
<input id="email-dung" type="email" name="email" required>
~~~

Máy chủ vẫn cần kiểm tra và có thể phải thực hiện xác minh quyền sở hữu địa chỉ nếu nghiệp vụ yêu cầu.

### Lỗi H — Chỉ tô màu đỏ khi sai

~~~css
input:invalid {
  border-color: red;
}
~~~

Nếu chỉ dựa vào viền đỏ, người dùng có thể không biết **vì sao** sai, đặc biệt khi phân biệt màu khó hoặc dùng trình đọc màn hình. Giữ hướng dẫn bằng chữ và cung cấp thông báo lỗi gần trường. Cân nhắc rằng `:invalid` có thể khớp với trường bắt buộc ngay trước khi người dùng tương tác; không phải lúc nào cũng nên tô đỏ biểu mẫu từ lúc tải.

### Lỗi I — Cho phép script “sửa” giá trị mà không giải thích

~~~js
// Nguy hiểm nếu đây là dữ liệu có phân biệt chữ hoa/thường.
input.value = input.value.toUpperCase();
~~~

Với mã kỹ thuật, chuẩn hóa có thể hợp lý khi có quy tắc rõ. Với tên người hoặc mật khẩu, tự sửa thiếu suy xét là sai. Không dùng CSS `text-transform` để giả vờ giá trị đã được chuẩn hóa.

### Lỗi J — Tin dữ liệu vì trình duyệt đã báo hợp lệ

~~~text
Người dùng nhập HT-2048
→ regex cho qua
→ không có nghĩa mã đã tồn tại hoặc người dùng được xem hồ sơ.
~~~

Định dạng đúng là **điều kiện cần trong ví dụ**, không phải kiểm tra quyền hoặc tính hợp lệ của giao dịch.

## 16. Bài tập thực hành

### Bài A — Viết `pattern` và gợi ý định dạng

Một nền tảng học yêu cầu **mã bài tập** có dạng:

~~~text
BT-1234
~~~

Quy tắc:

- Hai ký tự đầu là chữ cái viết hoa `A–Z`.
- Tiếp theo một dấu `-`.
- Cuối cùng là **bốn chữ số**.
- Trường **bắt buộc**.

Hãy viết `<label>`, hướng dẫn hiển thị, `<input>` có `name`, `pattern`, `required` và `aria-describedby`. Kiểm tra chuỗi `BT-1234`, `bt-1234`, `BT1234` và `BT-12A4`.

### Bài B — Chọn đúng kiểu cho mã sáu chữ số

Mã tra cứu `004218` có đúng sáu chữ số và phải giữ nguyên các số 0 đầu. Hãy chọn giữa:

1. `type="number" min="0" max="999999"`.
2. `type="text" inputmode="numeric" pattern="[0-9]{6}"`.

Giải thích ảnh hưởng đến số 0 đầu, `pattern` và bàn phím di động. Thêm hướng dẫn định dạng để người dùng biết mã **không** phải một số lượng.

### Bài C — Sửa hướng dẫn mâu thuẫn

Đoạn HTML:

~~~html
<label for="ma-c">Mã học viên</label>
<p id="goi-y-c">Bạn có thể dùng chữ thường hoặc in hoa.</p>
<input
  id="ma-c"
  name="ma"
  type="text"
  pattern="[A-Z]{2}-[0-9]{4}"
  aria-describedby="goi-y-c">
~~~

Hãy nêu **hai cách sửa có thể chấp nhận**:

- Giữ quy tắc chỉ chữ hoa, sửa hướng dẫn.
- Hoặc thay quy tắc để chấp nhận chữ thường và in hoa, đồng thời mô tả chiến lược lưu/chuẩn hóa nếu nghiệp vụ cần.

### Bài D — Dự đoán tính hợp lệ

Với trường:

~~~html
<input
  type="text"
  name="ma"
  pattern="[A-Z]{2}-[0-9]{4}"
  required>
~~~

Hãy điền:

| Giá trị | `valueMissing`? | `patternMismatch`? | Có hợp lệ về các ràng buộc đang xét? |
| --- | --- | --- | --- |
| Rỗng | ? | ? | ? |
| `HT-2048` | ? | ? | ? |
| `ht-2048` | ? | ? | ? |
| `HT2048` | ? | ? | ? |
| `ZZ-9999` | ? | ? | ? |

Giải thích tại sao ô `ZZ-9999` có thể hợp lệ ở trình duyệt nhưng không được máy chủ chấp nhận.

### Bài E — Thiết kế lỗi có thể sửa

Máy chủ nhận mã `ht2048` rồi trả về trang biểu mẫu. Hãy thiết kế:

1. Câu hướng dẫn luôn hiển thị trước trường.
2. Thông báo lỗi ngắn, chỉ rõ cấu trúc đúng.
3. `aria-describedby` liên kết cả hướng dẫn và lỗi.
4. `aria-invalid="true"` khi có lỗi.
5. Cách giữ giá trị người dùng đã nhập mà **không tạo nguy cơ chèn HTML**.

Chỉ cần mã HTML minh họa với giá trị cố định `ht2048` và giải thích quy tắc escape phía máy chủ; không phải viết server thật.

### Bài F — Kiểm tra khi JavaScript hoặc CSS không chạy

Một biểu mẫu hiện tại chỉ chứa:

~~~html
<div id="app"></div>
<script src="/assets/registration.js"></script>
~~~

Script sẽ thêm ô nhập, hướng dẫn và nút Gửi sau khi tải xong. Hãy đề xuất cấu trúc HTML thay thế sao cho:

- Mã định dạng `BT-1234` vẫn được hướng dẫn trước khi nhập.
- Biểu mẫu có `action` và `method` phù hợp với nghiệp vụ giả định.
- Có nhãn, `name`, `pattern`, `required` và nút submit thật.
- Nếu CSS hoặc JavaScript lỗi, người dùng vẫn có thể nhập và gửi yêu cầu.
- Máy chủ vẫn chịu trách nhiệm kiểm tra mã và phản hồi lỗi.

### Bài G — Xác định giới hạn regex

Giả sử mã học viên `HT-2048` đúng mẫu, nhưng máy chủ không tìm thấy mã. Hãy trả lời:

1. `pattern` đã kiểm tra được điều gì?
2. Nó chưa kiểm tra được những điều gì?
3. Có nên phản hồi “Mã sai định dạng” không?
4. Nếu mã là dữ liệu nhạy cảm, máy chủ cần lưu ý gì trước khi thông báo mã tồn tại hay không?

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý và đáp án sau khi tự làm</summary>

**Bài A — Một đáp án:**

~~~html
<label for="ma-bt">Mã bài tập (bắt buộc)</label>
<p id="goi-y-bt">
  Hai chữ cái in hoa, dấu - và bốn chữ số.
  Ví dụ: BT-1234.
</p>
<input
  id="ma-bt"
  name="maBaiTap"
  type="text"
  pattern="[A-Z]{2}-[0-9]{4}"
  aria-describedby="goi-y-bt"
  required>
~~~

`BT-1234` hợp lệ về định dạng; `bt-1234` sai chữ hoa; `BT1234` thiếu dấu gạch ngang; `BT-12A4` có chữ `A` ở phần phải là chữ số.

**Bài B:** Chọn phương án **2**, vì mã là chuỗi định danh, cần giữ `00` đầu và `pattern` không áp dụng cho `number`. `inputmode="numeric"` chỉ gợi ý bàn phím; định dạng được kiểm tra bởi `pattern` và máy chủ. Hướng dẫn: “Gồm đúng 6 chữ số 0–9; ví dụ 004218. Giữ nguyên số 0 ở đầu.”

**Bài C:** Nếu chỉ cho chữ in hoa, sửa gợi ý thành “Hai chữ A–Z viết hoa, dấu -, bốn chữ số; ví dụ HT-2048.” Nếu thực sự nhận cả hai kiểu chữ, có thể dùng `[A-Za-z]{2}-[0-9]{4}` rồi xác định rõ việc lưu giữ nguyên hay chuẩn hóa mã tại máy chủ; gợi ý phải khớp chính sách đó.

**Bài D:**

| Giá trị | `valueMissing` | `patternMismatch` | Hợp lệ theo các điều kiện đang xét |
| --- | --- | --- | --- |
| Rỗng | Có | Không | Không |
| `HT-2048` | Không | Không | Có |
| `ht-2048` | Không | Có | Không |
| `HT2048` | Không | Có | Không |
| `ZZ-9999` | Không | Không | Có |

`ZZ-9999` đúng hình dạng nhưng có thể không tồn tại, không thuộc người dùng hoặc không đủ quyền tra cứu. Đó là việc máy chủ phải xác minh.

**Bài E — Một trạng thái lỗi minh họa:**

~~~html
<label for="ma-e">Mã học viên</label>
<p id="mo-ta-e">
  Hai chữ in hoa, dấu - và bốn chữ số; ví dụ HT-2048.
</p>
<p id="loi-e" role="alert">
  Mã chưa đúng định dạng. Hãy sửa theo ví dụ trên.
</p>
<input
  id="ma-e"
  name="maHocVien"
  type="text"
  value="ht2048"
  pattern="[A-Z]{2}-[0-9]{4}"
  aria-describedby="mo-ta-e loi-e"
  aria-invalid="true">
~~~

Trong ứng dụng thật, `value` là dữ liệu không tin cậy và phải được escape đúng ngữ cảnh thuộc tính trước khi server chèn vào HTML. Thông báo lỗi chỉ hiện khi có lỗi.

**Bài F — Một mẫu có thể dùng không cần script:**

~~~html
<form action="/nop-ma-bai-tap" method="post">
  <label for="ma-bai">Mã bài tập (bắt buộc)</label>
  <p id="giai-thich-ma-bai">
    Hai chữ cái in hoa, dấu - và bốn chữ số;
    ví dụ BT-1234.
  </p>
  <input
    id="ma-bai"
    name="maBaiTap"
    type="text"
    pattern="[A-Z]{2}-[0-9]{4}"
    aria-describedby="giai-thich-ma-bai"
    required>
  <button type="submit">Gửi mã bài tập</button>
</form>
~~~

Mẫu dùng POST theo giả định gửi mã tạo/yêu cầu xử lý nghiệp vụ. Nếu chỉ tra cứu thông tin công khai và không có thay đổi trạng thái, GET có thể hợp lý hơn. Endpoint phải tồn tại và máy chủ phải xác minh dữ liệu.

**Bài G:** `pattern` chỉ kiểm tra cú pháp mã. Nó không biết mã tồn tại, có hợp lệ theo nghiệp vụ, còn hiệu lực hay người dùng được quyền truy cập. Nếu mã đã đúng định dạng, nên phân biệt lỗi không tìm thấy hoặc lỗi quyền truy cập theo chính sách sản phẩm, không gọi nhầm là sai cấu trúc. Với mã nhạy cảm, máy chủ cần tránh tiết lộ dữ liệu hoặc sự tồn tại của tài khoản trái phép.

</details>

## 17. Câu hỏi tự kiểm tra

1. `pattern` là biểu thức gì và được dùng ở lớp xử lý nào của biểu mẫu?
2. `pattern` có áp dụng cho `type="number"` và `<textarea>` không?
3. Vì sao `pattern="[0-9]{6}"` không chấp nhận `AA123456BB`?
4. Tại sao không đặt dấu `/` phân cách regex ở đầu và cuối `pattern`?
5. Một trường tùy chọn có `pattern` nhưng rỗng có thể gửi được không?
6. Khi nào cần dùng `required` cùng `pattern`?
7. Gợi ý định dạng tốt cần nói điều gì ngoài việc đưa một ví dụ?
8. `aria-describedby` có ích gì khi có nhiều đoạn hướng dẫn?
9. Vì sao `placeholder` hoặc `title` không nên là nơi duy nhất cung cấp quy tắc?
10. `type="text" inputmode="numeric"` có lợi gì cho mã có số 0 đầu?
11. Vì sao thường không nên tự viết regex ngắn hạn chế tên người hoặc email?
12. Phân biệt `valueMissing` với `patternMismatch`.
13. Tại sao `setCustomValidity("")` quan trọng sau khi người dùng sửa giá trị?
14. Vì sao `CSS text-transform: uppercase` không làm regex chữ hoa tự khớp?
15. Biểu mẫu cần làm gì để giữ hướng dẫn khi JavaScript chưa tải?
16. Nếu mã đúng regex nhưng không tồn tại, máy chủ phải làm gì?
17. Vì sao cần escape dữ liệu trả lại trong `value` khi máy chủ render trang lỗi?
18. Một biểu mẫu có `pattern` hợp lệ đã đủ để ngăn dữ liệu độc hại hoặc truy cập trái phép chưa?

## 18. Ghi nhớ và checklist

**`pattern` là quy tắc định dạng kỹ thuật; hướng dẫn trước khi nhập là lời hứa với người dùng.** Hai phần phải khớp nhau. Một biểu mẫu tốt không buộc người dùng đoán cấu trúc, không chỉ dùng màu báo lỗi và không dựa vào kiểm tra trình duyệt để quyết định dữ liệu đáng tin.

Trước khi hoàn thành một trường có `pattern`, hãy kiểm tra:

- Kiểu `<input>` đã chọn có hỗ trợ `pattern` không?
- Regex có khớp **toàn bộ giá trị** và không chứa dấu `/.../` sai cú pháp không?
- Regex có hợp lệ theo cú pháp Unicode sets `v` của HTML hiện hành không?
- Nếu trường bắt buộc, đã có `required` chưa?
- Nếu trường tùy chọn, hướng dẫn có nói rõ người dùng được để trống không?
- Hướng dẫn định dạng và ví dụ hợp lệ có **luôn hiển thị trước khi nhập** không?
- Văn bản đó có được liên kết với ô nhập qua `aria-describedby` không?
- Gợi ý, `pattern`, `minlength`/`maxlength` và kiểm tra máy chủ có đồng nhất không?
- Có tránh regex quá hẹp cho tên người, email và số liên hệ đa dạng không?
- Với mã chỉ gồm chữ số, có cần dùng `type="text"` để giữ các số 0 đầu không?
- Thông báo lỗi có nói rõ cách sửa, không chỉ đổi màu hoặc ghi “Sai định dạng” không?
- Khi có lỗi do máy chủ trả về, dữ liệu không nhạy cảm có được giữ lại và escape an toàn không?
- Với bàn phím và công nghệ hỗ trợ, tên trường và gợi ý có dễ đọc không?
- Khi CSS hoặc JavaScript chưa tải, người dùng vẫn thấy hướng dẫn, nhập được và gửi form cơ bản không?
- Máy chủ có xác minh dữ liệu, quyền truy cập và xử lý lỗi mạng độc lập không?

Khi kết hợp quy tắc kỹ thuật với hướng dẫn rõ ràng, `pattern` giúp **giảm lỗi nhập** thay vì chỉ “bắt lỗi sau cùng”. Đây là một phần quan trọng của HTML đúng ngữ nghĩa, dễ tiếp cận và dùng được ngay cả khi tài nguyên bổ trợ tải chậm hoặc gặp sự cố.

### Tài liệu tham khảo

- [HTML Living Standard — The input element](https://html.spec.whatwg.org/multipage/input.html)
- [HTML Living Standard — Constraint validation](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api)
- [MDN — HTML pattern attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/pattern)
- [MDN — Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation)
- [MDN — ValidityState.patternMismatch](https://developer.mozilla.org/en-US/docs/Web/API/ValidityState/patternMismatch)
- [MDN — inputmode](https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes/inputmode)
- [MDN — HTMLInputElement.setCustomValidity()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/setCustomValidity)
- [W3C WAI — Form Instructions](https://www.w3.org/WAI/tutorials/forms/instructions/)
- [W3C WAI — Form Validation](https://www.w3.org/WAI/tutorials/forms/validation/)
