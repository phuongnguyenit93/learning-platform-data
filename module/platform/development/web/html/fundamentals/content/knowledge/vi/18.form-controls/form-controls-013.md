# Dùng `input image` để gửi tọa độ và cung cấp tên truy cập cho nút bằng ảnh

Một nút gửi biểu mẫu có thể hiển thị dưới dạng hình ảnh thay vì chữ. Ví dụ, một website dùng biểu tượng kính lúp để gửi truy vấn tìm kiếm, hoặc một trang tra cứu sơ đồ cho phép người dùng chọn một điểm trên hình rồi gửi vị trí đã chọn tới máy chủ.

HTML có kiểu điều khiển chuyên biệt: **`<input type="image">`**. Khác với `<img>` chỉ hiển thị hình và khác với `<button type="submit">` thông thường, điều khiển này vừa là **nút gửi biểu mẫu**, vừa có thể gửi **hai tọa độ của vị trí kích hoạt**.

Bài học thuộc chương **Điều khiển biểu mẫu** của học phần **WEB_HTML**. Trọng tâm là chọn đúng `type="image"`, hiểu cách truyền `x`/`y`, đặt **tên có thể truy cập** bằng `alt`, thiết kế thao tác bàn phím và phương án thay thế khi người dùng không thể chọn tọa độ trên hình. Những lựa chọn này góp phần xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và giữ được đường đi cơ bản khi CSS, JavaScript hoặc ảnh tải chậm hay gặp lỗi.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt `<input type="image">`, `<img>`, `<button>` và bản đồ ảnh `<map>/<area>`.
2. Viết nút gửi bằng ảnh với `src`, `alt`, `name`, `width`, `height` và `form` khi thích hợp.
3. Giải thích vì sao khi gửi form, một nút ảnh có tên `point` tạo dữ liệu tọa độ dưới các khóa **`point.x`** và **`point.y`**.
4. Hiểu giới hạn của tọa độ khi kích hoạt bằng bàn phím, khi ảnh co giãn hoặc khi dữ liệu từ phía trình duyệt không đáng tin cậy.
5. Viết `alt` diễn đạt **hành động của nút**, không chỉ mô tả màu sắc hay hình dạng.
6. Cung cấp một cách thao tác **không phụ thuộc việc nhìn hoặc nhấp chính xác vào ảnh** khi tọa độ có ý nghĩa nghiệp vụ.
7. Kiểm tra việc gửi dữ liệu, tên truy cập, thứ tự focus và cách trang hoạt động khi ảnh hoặc JavaScript gặp lỗi.

## 2. `input type="image"` thực chất là gì?

Ví dụ cơ bản:

```html
<form action="/tim-kiem" method="get">
  <label for="query">Từ khóa</label>
  <input id="query" name="q" type="search">

  <input
    type="image"
    src="/images/nut-tim-kiem.png"
    alt="Tìm kiếm"
    name="search"
    width="120"
    height="44">
</form>
```

Trong đoạn này:

- `form` quyết định địa chỉ và phương thức gửi dữ liệu.
- `input type="search"` là trường nhập truy vấn, có `name="q"`.
- `input type="image"` là **nút gửi biểu mẫu được thể hiện bằng hình**.
- `src` là URL tệp ảnh dùng để vẽ nút.
- `alt="Tìm kiếm"` cung cấp văn bản thay thế và tên có thể truy cập cho hành động gửi.
- `name="search"` là **tiền tố** của hai trường tọa độ khi nút này được dùng để gửi.
- `width` và `height` cung cấp kích thước dự kiến của hình; không xác nhận ảnh thực tế có đúng kích thước hoặc tọa độ đã được xử lý hợp lệ.

Nếu người dùng nhập “HTML” rồi kích hoạt nút ảnh, trình duyệt sẽ thực hiện quy trình gửi biểu mẫu theo phương thức `GET`, khi biểu mẫu hợp lệ và URL xử lý tồn tại. Ngoài `q`, yêu cầu có thể chứa dữ liệu tọa độ của lần kích hoạt.

**Không có JavaScript cũng gửi được:** đây là hành vi gốc của HTML, không đòi hỏi `onclick` để gọi `form.submit()`.

### Bảng phân biệt các phần tử dễ nhầm

| Phần tử | Chức năng chính | Có tự gửi form? | Có tự gửi tọa độ nhấp? |
| --- | --- | --- | --- |
| `<img src="..." alt="...">` | Hiển thị hình ảnh | Không | Không |
| `<button type="submit">Gửi</button>` | Nút gửi biểu mẫu | Có | Không |
| `<button type="submit"><img ...></button>` | Nút gửi có hình bên trong | Có | Không |
| `<input type="image" src="..." alt="...">` | Nút gửi bằng ảnh | Có | **Có** |
| `<img usemap="#...">` cùng `<map>/<area>` | Nhiều vùng liên kết trên một hình | Các `area href` thường điều hướng như liên kết | Không gửi cặp `name.x`/`name.y` của nút ảnh |

Hãy chọn **`input type="image"` khi thực sự cần nút gửi bằng hình hoặc cần dữ liệu vị trí kích hoạt**. Nếu chỉ cần một nút “Gửi”, `button type="submit"` với văn bản dễ hiểu thường đơn giản và bền vững hơn.

## 3. Cú pháp và các thuộc tính quan trọng

Cú pháp tự chứa:

```html
<input
  type="image"
  src="/images/gui.png"
  alt="Gửi biểu mẫu"
  name="send"
  width="128"
  height="48">
```

`input` là phần tử **rỗng** (*void element*): không chứa văn bản con và không dùng `</input>`. Thuộc tính `type="image"` xác định loại điều khiển.

| Thuộc tính | Ý nghĩa đối với nút ảnh | Ghi nhớ |
| --- | --- | --- |
| `type="image"` | Xác định đây là nút gửi bằng ảnh | Không phải một trường văn bản |
| `src` | Đường dẫn đến hình dùng cho nút | Tài nguyên có thể tải chậm hoặc lỗi |
| `alt` | Văn bản thay thế, đồng thời là nguồn tên truy cập quan trọng của nút | Viết **hành động hoặc đích gửi**, không chỉ “ảnh” |
| `name` | Tiền tố tên dữ liệu tọa độ gửi cùng form | Ví dụ `name="point"` → `point.x`, `point.y` |
| `width`, `height` | Kích thước dự kiến của hình | Có ích cho bố cục; không bảo đảm vùng nhấp sẽ hợp lý trên mọi màn hình |
| `disabled` | Vô hiệu hóa nút | Nút không dùng để gửi khi đang bị vô hiệu hóa |
| `form` | Liên kết tới một `form` có ID khi điều khiển nằm ngoài form | Dùng khi cấu trúc trang cần |
| `formaction`, `formmethod` | Ghi đè đích/phương thức gửi của form khi nút này là nút gửi | Chỉ dùng khi có chủ đích |
| `formnovalidate` | Bỏ qua kiểm tra ràng buộc của form đối với lần gửi qua nút này | Không được coi là bỏ kiểm tra máy chủ |

### 3.1. `src` không phải URL xử lý biểu mẫu

Ví dụ:

```html
<form action="/xu-ly" method="post">
  <input
    type="image"
    src="/images/nut-gui.png"
    alt="Gửi yêu cầu"
    name="submit-image">
</form>
```

Ở đây:

- `src="/images/nut-gui.png"`: tải **ảnh nút**.
- `action="/xu-ly"`: URL **nhận dữ liệu** khi form được gửi.

Đặt API xử lý trong `src` sẽ không tự biến nó thành endpoint của form. Ngược lại, một ảnh hiển thị đúng cũng chưa chứng minh đích gửi hoạt động.

### 3.2. `alt` khác với `title`

Ví dụ thiếu tên phù hợp:

```html
<!-- Chưa tốt: alt không nói nút dùng để làm gì. -->
<input
  type="image"
  src="/images/kinh-lup.png"
  alt="Hình kính lúp"
  title="Tìm kiếm">
```

Nên viết:

```html
<input
  type="image"
  src="/images/kinh-lup.png"
  alt="Tìm kiếm">
```

`alt` thể hiện **chức năng của nút**. `title` có thể tạo tooltip ở một số thiết bị, nhưng không phải giải pháp đáng tin cậy để đặt tên cho điều khiển trên mọi trình duyệt, bàn phím hay màn hình cảm ứng.

### 3.3. Một nút ảnh nằm ngoài `form`

Điều khiển liên kết với form thông qua ID:

```html
<form id="search-form" action="/tim" method="get">
  <label for="search-query">Từ khóa</label>
  <input id="search-query" name="q" type="search">
</form>

<input
  type="image"
  form="search-form"
  src="/images/tim.png"
  alt="Tìm kiếm"
  name="search">
```

`form="search-form"` trỏ đến `id` của form để nút tham gia form đó dù không nằm bên trong theo cấu trúc DOM. Hãy kiểm tra `id` là duy nhất và đúng, tránh một nút vô tình gửi nhầm form.

## 4. Cơ chế gửi tọa độ `x` và `y`

Đây là khác biệt quan trọng nhất của `input type="image"`.

Giả sử:

```html
<form action="/chon-diem" method="get">
  <input
    type="image"
    src="/images/so-do.png"
    alt="Chọn điểm trên sơ đồ rồi gửi vị trí"
    name="point"
    width="600"
    height="300">
</form>
```

Khi người dùng nhấp vào một vị trí cụ thể trên nút ảnh, trình duyệt có thể tạo hai cặp dữ liệu minh họa:

```text
point.x=184
point.y=76
```

Nếu dùng `GET`, một URL minh họa là:

```text
/chon-diem?point.x=184&point.y=76
```

Số `184` và `76` chỉ là **giá trị ví dụ**, không phải kết quả mà bài học đã đo trên một tệp ảnh thực. Vị trí nhấp thực tế và cách ảnh được hiển thị quyết định tọa độ.

### 4.1. `name` tạo tiền tố cho hai khóa dữ liệu

Nếu nút khai báo:

```html
<input type="image" src="/images/map.png"
       alt="Gửi vị trí đã chọn" name="location">
```

thì tên dữ liệu là:

```text
location.x
location.y
```

Nếu **không có `name`**, cặp khóa tọa độ theo quy tắc gửi của loại nút này là:

```text
x
y
```

Vì vậy, đặt tên có ý nghĩa giúp máy chủ phân biệt nguồn dữ liệu khi form có nhiều điều khiển hoặc nhiều nút gửi.

**Đừng nhầm `name="location"` với một khóa duy nhất `location=...`.** Với image submit, ý nghĩa chính của dữ liệu nút là cặp tọa độ, không phải chuỗi `value` như ở nhiều nút gửi thông thường.

### 4.2. Phân tích minh họa với thêm một trường nhập

```html
<form action="/tra-cuu" method="get">
  <label for="category">Chuyên mục</label>
  <input
    id="category"
    type="text"
    name="category"
    value="html">

  <input
    type="image"
    name="point"
    src="/images/so-do.png"
    alt="Tra cứu chuyên mục tại vị trí đã chọn">
</form>
```

Một truy vấn GET sau khi nhấp có thể chứa:

```text
category=html&point.x=80&point.y=120
```

`category` là giá trị trường text; `point.x` và `point.y` là dữ liệu nút ảnh đã kích hoạt. Các cặp được mã hóa theo quy tắc gửi biểu mẫu, và **không nên xây logic phụ thuộc cứng vào thứ tự xuất hiện trong URL**.

Nếu `method="post"`, các cặp vẫn có thể được gửi trong phần dữ liệu yêu cầu theo `enctype` tương ứng, thay vì hiển thị trên thanh địa chỉ. Dùng `POST` không làm dữ liệu trở nên đáng tin cậy hoặc bí mật một cách tự động.

### 4.3. Tọa độ tham chiếu tới đâu?

Theo ý nghĩa của điều khiển, vị trí được xác định **tương đối với ảnh dùng làm nút**; không phải vị trí tuyệt đối trên toàn màn hình. Người viết có thể hiểu điểm gốc là góc trên bên trái của vùng ảnh, với trục ngang `x` và trục dọc `y`.

```text
                  x tăng →
(0,0) ┌──────────────────────────────┐
      │                              │
      │           ● (x, y)           │
      │                              │
      └──────────────────────────────┘
      ↓
      y tăng
```

Tuy nhiên, giá trị gửi phản ánh cách **trình duyệt tính vị trí kích hoạt trên ảnh được trình bày**. Nếu ảnh bị thu nhỏ, phóng to, biến đổi, cắt xén hoặc thay nguồn, cùng một cặp số không nhất thiết chỉ cùng một vật thể trong ảnh gốc. Vì vậy, đừng tự xem `point.x=184` là “pixel thứ 184 của ảnh gốc” khi chưa xác nhận kích thước và cách hiển thị.

### 4.4. Tọa độ không phải định danh vị trí có ngữ nghĩa

Từ `point.x=184&point.y=76`, máy chủ **không tự biết** đó là “Phòng A”, “Quầy hướng dẫn” hay “Bản đồ tầng 2”. Muốn diễn giải tọa độ, ứng dụng cần:

1. Biết ảnh/bản đồ nào đang được chọn.
2. Có quy tắc xác định vùng hoặc điểm theo tọa độ.
3. Xử lý biến đổi tỷ lệ hay phiên bản ảnh nếu có.
4. Kiểm tra dữ liệu đầu vào trước khi đưa ra kết quả.

Đây là logic nghiệp vụ riêng, **không được `type="image"` tạo sẵn**.

## 5. Kích hoạt bằng bàn phím: cặp tọa độ có thể không mang ý nghĩa vị trí

Một nút ảnh phải có thể được nhận diện và kích hoạt như một **nút gửi**, không chỉ là bề mặt để nhấp chuột. Người dùng dùng Tab để đến điều khiển và kích hoạt bằng bàn phím theo hành vi trình duyệt/công nghệ hỗ trợ.

Khi kích hoạt **không có một điểm nhấp cụ thể**, cơ chế gửi vẫn cần biểu diễn hai tọa độ; một giá trị mặc định điển hình theo quy tắc HTML là **`0,0`**. Cặp `0,0` trong tình huống đó **không có nghĩa** người dùng chủ động chọn góc trái phía trên của hình.

Vì vậy:

- Nếu ảnh chỉ là **hình thức của nút “Gửi”**, máy chủ nên bỏ qua tọa độ và xử lý dữ liệu form bình thường.
- Nếu **tọa độ quyết định kết quả**, người chỉ dùng bàn phím có thể không có cách chọn một điểm tùy ý trên ảnh bằng `input type="image"`.
- **Không suy luận** rằng `x=0`, `y=0` luôn chứng tỏ người dùng bàn phím; một cú nhấp vào đúng góc hình cũng có thể cho tọa độ đó.
- Cần một **cách chọn thay thế tương đương về chức năng**, chẳng hạn danh sách khu vực, liên kết theo tên hoặc các điều khiển xác định vị trí được thiết kế có hỗ trợ bàn phím.

Đây là lý do một nút ảnh có `alt` tốt **vẫn chưa đủ** nếu nhiệm vụ thực tế là chỉ định một điểm trên sơ đồ mà không có đường đi khác.

## 6. `alt`: tên có thể truy cập phải diễn đạt chức năng

Với nút gửi bằng ảnh, `alt` là thuộc tính đặc biệt quan trọng để cung cấp **văn bản thay thế và tên có thể truy cập**.

### 6.1. Tên đúng mô tả hành động

| Hình và mục đích | `alt` nên dùng | `alt` chưa phù hợp |
| --- | --- | --- |
| Kính lúp để gửi tìm kiếm | `Tìm kiếm` | `Kính lúp màu xanh` |
| Hình mũi tên để gửi biểu mẫu | `Gửi đăng ký` | `Mũi tên sang phải` |
| Ảnh nút xác nhận đơn | `Xác nhận đơn hàng` | `Nút màu cam` |
| Sơ đồ để chọn điểm | `Chọn điểm trên sơ đồ và gửi vị trí` | `Sơ đồ tầng 1` |
| Hình có chữ “Tra cứu” | `Tra cứu` | `Hình có chữ` |

Tên nên **ngắn, diễn đạt kết quả khi kích hoạt và nhất quán với chữ hiển thị trên hình**.

Nếu ảnh nút có chữ “Tìm kiếm” nhưng tên truy cập lại là “Gửi”, một người dùng điều khiển bằng giọng nói có thể không khớp giữa nhãn nhìn thấy và tên điều khiển. Hãy đặt tên truy cập chứa **chữ nhìn thấy** khi có nhãn chữ trên ảnh.

### 6.2. Không để `alt` rỗng cho nút chức năng

Ví dụ không nên:

```html
<input
  type="image"
  src="/images/search.png"
  alt="">
```

`alt=""` có thể phù hợp với **ảnh trang trí** trong những ngữ cảnh khác, nhưng nút `input type="image"` là một **điều khiển có chức năng**. Để trống tên khiến người dùng công nghệ hỗ trợ khó biết nút dùng để làm gì.

Cũng không nên:

```html
<input type="image" src="/images/send.png" alt="Ảnh">
```

Tên “Ảnh” mô tả thể loại phương tiện mà không mô tả hành động. Nên thay bằng “Gửi biểu mẫu”, “Tìm kiếm” hoặc tên chức năng thực tế.

### 6.3. `aria-label` có thay được `alt` không?

Trong một số mô hình đặt tên truy cập, `aria-label` có thể ảnh hưởng tên mà công nghệ hỗ trợ công bố. Nhưng với `input type="image"`, **`alt` là thuộc tính HTML chuyên biệt cần được cung cấp** và là lựa chọn mặc định rõ ràng nhất.

Không nên viết:

```html
<!-- Không ưu tiên cách này để bỏ qua alt. -->
<input type="image"
       src="/images/send.png"
       aria-label="Gửi"
       alt="">
```

Hãy viết đơn giản:

```html
<input
  type="image"
  src="/images/send.png"
  alt="Gửi">
```

Tránh gắn cả `alt` và `aria-label` với hai nội dung trái nhau; khi đó người dùng có thể nhận một tên khác với thông tin người phát triển dự kiến hoặc nhãn trên hình.

### 6.4. `label` của trường nhập và `alt` của nút không có cùng nhiệm vụ

```html
<label for="email">Địa chỉ email</label>
<input id="email" name="email" type="email" required>

<input
  type="image"
  src="/images/gui.png"
  alt="Gửi yêu cầu liên hệ"
  name="send">
```

- `label` đặt tên cho **trường nhập email**.
- `alt` đặt tên cho **nút gửi bằng ảnh**.

Không dùng `alt="Email"` cho nút gửi chỉ vì nút nằm cạnh trường email. Mỗi điều khiển cần tên phù hợp với **hành động hoặc dữ liệu của chính nó**.

## 7. Bàn phím, focus và vùng nhấp đủ rõ

Kiểm tra bằng mắt không đủ để khẳng định một nút ảnh dễ tiếp cận.

### 7.1. Thứ tự focus

Xét:

```html
<form action="/gui" method="post">
  <label for="message">Nội dung</label>
  <input id="message" name="message" type="text" required>

  <input
    type="image"
    src="/images/gui.png"
    alt="Gửi nội dung"
    name="send">
</form>
```

Người dùng bàn phím phải có thể:

1. Nhấn Tab đến trường “Nội dung”.
2. Nhập dữ liệu.
3. Nhấn Tab đến nút có tên “Gửi nội dung”.
4. Kích hoạt nút theo hành vi bàn phím của trình duyệt.
5. Nhận kết quả hoặc thông báo xác thực hữu ích.

Không thêm `tabindex="-1"` lên nút để giấu nó khỏi chuỗi Tab. Không dùng `div onclick` thay cho điều khiển thật chỉ vì muốn tùy biến giao diện.

### 7.2. Giữ dấu focus có thể nhìn thấy

Ví dụ CSS:

```css
input[type="image"] {
  max-width: 100%;
  height: auto;
  border: 2px solid transparent;
}

input[type="image"]:focus-visible {
  outline: 3px solid #0b57d0;
  outline-offset: 3px;
}
```

`:focus-visible` có thể hiện dấu hiệu khi trình duyệt xác định nên hiển thị focus, thường là lúc dùng bàn phím. Nếu cần hỗ trợ thêm các môi trường khác, kiểm tra và cân nhắc kiểu cho `:focus`.

Đừng bỏ viền focus mà không có phương án khác, nhất là khi hình nút có nền trùng với nền trang.

### 7.3. Vùng tương tác phải đủ lớn

Nếu ảnh chỉ rộng 12 × 12 pixel, người dùng trên điện thoại có thể khó chạm chính xác. Nút cần kích thước và khoảng cách phù hợp, đồng thời không bị che bởi phần tử khác.

Việc tăng kích thước hình bằng CSS có thể cải thiện thao tác chạm, nhưng với nút gửi **tọa độ có ý nghĩa**, thay đổi kích thước hiển thị còn ảnh hưởng đến cách diễn giải `x`/`y`. Phải thử cả **tương tác** và **dữ liệu gửi**, không chỉ đo kích thước hình.

## 8. Tình huống A: ảnh chỉ là nút “Gửi”

Đây là trường hợp đơn giản nhất. Hình chỉ thay mặt nút gửi; tọa độ không có ý nghĩa nghiệp vụ.

```html
<form action="/tim-kiem" method="get">
  <label for="keyword">Từ khóa</label>
  <input
    id="keyword"
    name="q"
    type="search"
    required>

  <input
    type="image"
    src="/images/search-button.png"
    alt="Tìm kiếm"
    name="submit-search"
    width="120"
    height="44">
</form>
```

Giả sử người dùng nhập “CSS” rồi nhấp vào nút tại vị trí `(35,18)`, URL minh họa có thể là:

```text
/tim-kiem?q=CSS&submit-search.x=35&submit-search.y=18
```

**Máy chủ nên xử lý `q` như truy vấn tìm kiếm**, không diễn giải `submit-search.x`/`submit-search.y` thành vị trí trong tài liệu. Các tọa độ chỉ là hệ quả của kiểu nút đã chọn.

### Cách thay thế đơn giản hơn nếu không cần tọa độ

```html
<form action="/tim-kiem" method="get">
  <label for="keyword-simple">Từ khóa</label>
  <input id="keyword-simple" name="q" type="search">

  <button type="submit">Tìm kiếm</button>
</form>
```

Đây thường là lựa chọn **ưu tiên** vì có nhãn văn bản rõ ràng, không phải tải thêm ảnh và không phát sinh hai tham số tọa độ không dùng đến.

### Muốn nút có biểu tượng mà không cần tọa độ?

Dùng `button` chứa hình trang trí và văn bản:

```html
<button type="submit">
  <img
    src="/images/kinh-lup.svg"
    alt=""
    width="20"
    height="20">
  Tìm kiếm
</button>
```

Ở đây:

- `button` thực hiện việc gửi.
- Hình kính lúp là **trang trí**, vì chữ “Tìm kiếm” đã diễn đạt chức năng; `alt=""` trên `img` phù hợp trong ngữ cảnh này.
- Không có `name.x`/`name.y` được gửi chỉ vì nút chứa một `img`.
- Nếu ảnh không tải, chữ trên nút vẫn hiện.

**So sánh quan trọng:** `alt=""` trên ảnh **trang trí trong nút có chữ** có thể phù hợp; `alt=""` trên chính `input type="image"` là lựa chọn không phù hợp cho một điều khiển chức năng.

## 9. Tình huống B: gửi tọa độ điểm trên sơ đồ

Một ứng dụng có thể muốn người dùng nhấp vào một vị trí của sơ đồ để hỏi “đây là khu vực nào?”. Lúc đó `x` và `y` là dữ liệu đầu vào.

### 9.1. Biểu mẫu chọn điểm

```html
<section aria-labelledby="map-heading">
  <h2 id="map-heading">Chọn vị trí trên sơ đồ</h2>
  <p id="map-guide">
    Nếu có thể sử dụng hình, hãy chọn một điểm trên sơ đồ.
    Nếu không, hãy dùng danh sách khu vực bên dưới.
  </p>

  <form action="/tra-cuu-vi-tri" method="get">
    <input
      type="image"
      src="/images/so-do-trung-tam.png"
      name="point"
      alt="Chọn điểm trên sơ đồ để tra cứu khu vực"
      width="600"
      height="300"
      aria-describedby="map-guide">
  </form>

  <h3>Tra cứu theo tên khu vực</h3>
  <ul>
    <li><a href="/khu-vuc/a">Khu vực A</a></li>
    <li><a href="/khu-vuc/b">Khu vực B</a></li>
    <li><a href="/khu-vuc/c">Khu vực C</a></li>
  </ul>
</section>
```

Trong tình huống này:

- Chọn trên ảnh gửi `point.x` và `point.y` đến `/tra-cuu-vi-tri`.
- Máy chủ **phải tự ánh xạ tọa độ thành khu vực** theo sơ đồ và cách hiển thị đã được thiết kế.
- Danh sách liên kết cho phép đi đến cùng các khu vực **mà không cần nhìn hoặc nhấp vào hình**.
- Nếu ảnh lỗi, các liên kết vẫn có thể dùng khi URL đích được triển khai.
- Nếu người dùng muốn chọn một **điểm chính xác bất kỳ**, danh sách ba khu vực **chưa tương đương hoàn toàn**; cần một phương án nhập/chọn vị trí có mức chính xác tương ứng.

Các đường dẫn và tệp hình chỉ là ví dụ; bài học không cung cấp tệp sơ đồ hay endpoint máy chủ.

### 9.2. Phương án điều khiển không phụ thuộc ảnh

Nếu nhiệm vụ thực tế là chọn **một trong ba khu vực**, có thể cung cấp form bằng `select`:

```html
<form action="/tra-cuu-khu-vuc" method="get">
  <label for="zone">Chọn khu vực theo tên</label>
  <select id="zone" name="zone" required>
    <option value="">-- Chọn một khu vực --</option>
    <option value="a">Khu vực A</option>
    <option value="b">Khu vực B</option>
    <option value="c">Khu vực C</option>
  </select>
  <button type="submit">Tra cứu khu vực</button>
</form>
```

Đường đi này **không cần ảnh** và dùng các điều khiển HTML thông thường. Máy chủ phải hỗ trợ cả phương án tọa độ và phương án chọn tên, hoặc quy đổi chúng về cùng một mô hình khu vực.

### 9.3. Nếu nhiệm vụ cần chọn tọa độ chính xác

Một danh sách khu vực không thể thay thế thao tác chọn chính xác một điểm bất kỳ trên hình. Khi độ chính xác là yêu cầu bắt buộc, ứng dụng nên thiết kế một cơ chế khác cho người dùng bàn phím, chẳng hạn:

- Điều khiển di chuyển điểm chọn theo phím mũi tên, có thông báo vị trí và nút xác nhận.
- Hai trường tọa độ có nhãn và hướng dẫn về hệ tọa độ, nếu người dùng thực sự có đủ thông tin để nhập.
- Danh sách các điểm mốc định danh được, nếu nghiệp vụ cho phép chọn điểm theo tên.
- Một giao diện SVG được thiết kế và kiểm tra về focus, keyboard, tên vùng và cập nhật trạng thái.

**Chỉ thêm `alt` không làm người dùng bàn phím điều khiển được mọi tọa độ trên ảnh.** Khả năng tiếp cận cần giải quyết cả **tên** lẫn **phương thức chọn dữ liệu**.

## 10. Ảnh co giãn và ý nghĩa của tọa độ

Giả sử một hình dùng làm nút có kích thước thiết kế `600 × 300`. Trên điện thoại, nó được hiển thị với chiều rộng khoảng `300`. Nếu giao diện hoặc máy chủ giả định tọa độ luôn được tính theo chiều rộng gốc `600`, ứng dụng có thể ánh xạ sai khu vực.

Một phép đổi tỷ lệ hình học minh họa:

```text
Ảnh tham chiếu:    rộng 600, cao 300
Ảnh hiển thị:      rộng 300, cao 150

scaleX = 300 / 600 = 0.5
scaleY = 150 / 300 = 0.5

Điểm tham chiếu (200, 80)
→ điểm tương ứng trên hình thu nhỏ (100, 40)
```

Đây là **cách hiểu về biến đổi hình học**, không phải kết luận rằng mọi trình duyệt gửi tọa độ theo kích thước nào trong mọi tình huống. Trước khi viết logic quy đổi, phải xác nhận hệ tọa độ thực sự mà trình duyệt gửi trong cấu hình hiển thị của sản phẩm.

### 10.1. Tránh những giả định nguy hiểm

- **Không** tự xem `point.x` và `point.y` là tọa độ từ ảnh gốc khi CSS làm ảnh thay đổi kích thước.
- **Không** xem `width`/`height` trong HTML là bằng chứng kích thước ảnh đã được tải hoặc hiển thị đúng.
- **Không** bỏ qua `object-fit`, vùng bị cắt, CSS transform và khả năng ảnh thay nguồn theo thiết bị.
- **Không** dùng một bản đồ tọa độ cố định cho hình đã được cắt xén hoặc thay bố cục.
- **Không** chỉ thử nhấp vào chính giữa vùng lớn; cần kiểm tra gần các đường ranh giới.

Ví dụ CSS để giới hạn ảnh trong vùng chứa:

```css
input[type="image"].responsive-map {
  display: block;
  max-width: 100%;
  height: auto;
}
```

Quy tắc này **chỉ giải quyết phần hiển thị cơ bản**, không tự bảo đảm việc diễn giải tọa độ chính xác. Nếu mục tiêu thực sự là xác định vùng tương tác trên hình co giãn, một **SVG tương tác có tên vùng** hoặc hệ điều khiển khác có thể phù hợp hơn.

### 10.2. Máy chủ phải biết bối cảnh tọa độ

Giả sử ứng dụng dùng sơ đồ tầng 1 và tầng 2. Cùng một điểm `(100,50)` có thể chỉ hai phòng khác nhau. Nếu máy chủ xử lý cả hai bản đồ tại cùng endpoint, cần biết **bản đồ nào** đang được gửi.

Ví dụ minh họa truyền thêm định danh:

```html
<form action="/tra-cuu-vi-tri" method="get">
  <input type="hidden" name="map_id" value="tang-1">

  <input
    type="image"
    name="point"
    src="/images/tang-1.png"
    alt="Chọn điểm trên sơ đồ tầng 1"
    width="600"
    height="300">
</form>
```

Một yêu cầu có thể chứa:

```text
map_id=tang-1&point.x=130&point.y=75
```

Máy chủ dùng `map_id` để chọn dữ liệu bản đồ tương ứng, nhưng **không được tin tuyệt đối** trường `hidden`: người gửi có thể sửa bất kỳ dữ liệu nào ở phía trình duyệt. Server phải kiểm tra ID được phép, tọa độ hợp lệ và quyền truy cập.

## 11. Xử lý dữ liệu tọa độ ở máy chủ một cách an toàn

Cặp `point.x` và `point.y` là **dữ liệu người dùng gửi**, không phải phép đo đáng tin cậy từ một thiết bị đã được xác thực.

### 11.1. Những gì máy chủ cần kiểm tra

1. **Có đủ khóa dự kiến:** ví dụ cả `point.x` và `point.y` khi yêu cầu đi theo nhánh chọn ảnh.
2. **Giá trị có dạng số nguyên hợp lệ** theo hợp đồng API; từ chối chuỗi quá dài hoặc không phân tích được.
3. **Giới hạn tọa độ** theo không gian hiển thị/biến đổi mà hệ thống đã xác định, không lấy các số từ URL làm mặc định đáng tin.
4. **Mã bản đồ và phiên bản hình** có được hỗ trợ và người dùng được phép truy cập hay không.
5. **Kết quả ánh xạ** có trỏ đến một vùng hợp lệ; nếu không, trả thông báo rõ và cho chọn lại.
6. **Dữ liệu nhập khác** trong form có đạt quy tắc nghiệp vụ không.

### 11.2. Ví dụ pseudocode xử lý

```text
Nhận yêu cầu tra cứu vị trí
  │
  ├─ Kiểm tra quyền và map_id
  │
  ├─ Đọc point.x / point.y
  │
  ├─ Phân tích, kiểm tra giới hạn, xác định hệ tọa độ
  │
  ├─ Quy đổi về dữ liệu sơ đồ đã được xác minh
  │
  ├─ Tìm vùng ứng với điểm được chọn
  │
  └─ Trả về trang kết quả có heading, thông tin vùng
     và đường đi để chọn lại hoặc tra cứu bằng danh sách
```

Nếu không tìm được vùng, đừng trả một trang trống hoặc một lỗi không có mô tả. Ví dụ phản hồi dễ hiểu là: **“Chưa xác định được khu vực tại điểm đã chọn. Hãy chọn lại trên sơ đồ hoặc chọn khu vực theo tên.”**

### 11.3. Tọa độ có thể bị sửa thủ công

Người dùng có thể:

- Nhập trực tiếp một URL GET chứa `point.x`/`point.y`.
- Gửi yêu cầu HTTP mà không mở trang.
- Thay `map_id` hoặc giá trị khác qua DevTools.
- Dùng một trình duyệt có hành vi kích hoạt không tạo tọa độ như người phát triển dự kiến.

Vì vậy, **không dựa vào tọa độ để xác minh quyền hạn, thanh toán, quyền sở hữu hoặc mức độ tin cậy của người dùng**. Nếu form thay đổi dữ liệu quan trọng, máy chủ còn cần biện pháp xác thực, phân quyền và bảo vệ gửi yêu cầu phù hợp.

### 11.4. Không đưa thông tin nhạy cảm vào URL GET

Nếu dữ liệu chỉ là truy vấn tìm một khu vực công khai, `GET` có thể hợp lý. Nhưng tham số GET có thể xuất hiện trong lịch sử trình duyệt, log và các hệ thống theo dõi truy cập. Đừng đưa thông tin nhạy cảm vào đó chỉ vì ví dụ dùng `method="get"`.

`POST` không tự mã hóa thông tin; vẫn cần HTTPS, kiểm soát lưu trữ và chính sách xử lý dữ liệu thích hợp.

## 12. Nhiều nút gửi: phân biệt nút nào được kích hoạt

Một form có thể có cả nút gửi bằng ảnh và nút văn bản:

```html
<form action="/gui-phan-hoi" method="post">
  <label for="comment">Phản hồi</label>
  <input id="comment" name="comment" type="text" required>

  <input
    type="image"
    name="image-submit"
    src="/images/send.png"
    alt="Gửi phản hồi bằng nút ảnh">

  <button
    type="submit"
    name="text-submit"
    value="1">
    Gửi phản hồi bằng nút chữ
  </button>
</form>
```

Khi người dùng kích hoạt **nút ảnh**, dữ liệu có thể chứa `image-submit.x` và `image-submit.y`.

Khi người dùng kích hoạt **nút chữ**, dữ liệu có thể chứa `text-submit=1`. **Không nên mặc định** nút ảnh cũng góp cặp tọa độ trong lần gửi do nút chữ thực hiện.

Điều này giúp máy chủ nhận biết nút gửi đã dùng, nhưng không nên dùng nhiều nút khác nhau chỉ để tạo giao diện rối. Nếu mục đích là gửi cùng một form và **tọa độ không có ý nghĩa**, một nút chữ chuẩn thường đủ.

### 12.1. Ghi đè đích gửi trên nút ảnh

```html
<form action="/luu-nhap" method="post">
  <label for="title">Tiêu đề</label>
  <input id="title" name="title" type="text">

  <input
    type="image"
    src="/images/xuat-ban.png"
    alt="Xuất bản nội dung"
    name="publish"
    formaction="/xuat-ban"
    formmethod="post">

  <button type="submit">Lưu bản nháp</button>
</form>
```

Khi nút ảnh được kích hoạt, `formaction="/xuat-ban"` có thể ghi đè `action` của form cho lần gửi đó. Khi nút chữ “Lưu bản nháp” được kích hoạt, form dùng đích mặc định `/luu-nhap`.

Sự phân biệt nút gửi có thể hữu ích, nhưng phải kiểm tra cả hai endpoint và điều kiện xác thực. Không thêm `formnovalidate` vô ý chỉ để bỏ qua các trường bắt buộc nếu nghiệp vụ yêu cầu chúng.

## 13. Khi ảnh không tải hoặc JavaScript không chạy

### 13.1. Nút ảnh vẫn cần văn bản thay thế

`src` có thể sai URL, bị chặn hoặc tải chậm. Khi đó cách trình duyệt thể hiện điều khiển ảnh có thể khác nhau; không nên giả định mọi trình duyệt hiển thị một nút đẹp như thiết kế.

`alt` có ích để biểu thị chức năng cho công nghệ hỗ trợ và làm nội dung thay thế, nhưng **không bảo đảm giao diện khi ảnh lỗi sẽ đồng nhất trên mọi thiết bị**.

Với nhiệm vụ quan trọng như gửi đơn hàng hoặc liên hệ, cân nhắc dùng nút văn bản làm lựa chọn mặc định:

```html
<button type="submit">Gửi yêu cầu</button>
```

Nếu muốn hình trang trí:

```html
<button type="submit">
  <img
    src="/images/gui.svg"
    alt=""
    width="20"
    height="20">
  Gửi yêu cầu
</button>
```

Khi ảnh lỗi, nút còn chữ. Không cần `input type="image"` trừ khi yêu cầu cụ thể có giá trị từ nó.

### 13.2. Ưu tiên hành vi form gốc

Ví dụ có thể dùng khi không có JavaScript:

```html
<form action="/tra-cuu" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" required>

  <input
    type="image"
    name="send"
    src="/images/tim.png"
    alt="Tìm kiếm">
</form>
```

Khi biểu mẫu hợp lệ và endpoint `/tra-cuu` hoạt động, trình duyệt có thể gửi yêu cầu bằng hành vi chuẩn. Không cần:

```html
<!-- Không nên thay hành vi gốc bằng JavaScript không cần thiết. -->
<div onclick="sendForm()">Tìm kiếm</div>
```

Một `div` không tự có ngữ nghĩa nút, thứ tự focus hay hành vi kích hoạt như điều khiển HTML.

### 13.3. Nội dung thay thế khi yêu cầu chọn vị trí

Nếu người dùng cần xác định một phòng qua sơ đồ mà tệp ảnh không tải, trang vẫn phải có tên các khu, hướng dẫn hoặc một form chọn vị trí bằng chữ.

Bài học không yêu cầu lập trình cơ chế nhận diện vị trí phức tạp bằng JavaScript. **Điều quan trọng là người dùng vẫn có đường hoàn thành mục tiêu**, không chỉ nhìn thấy thông báo “Ảnh lỗi”.

## 14. Thử nghiệm trong trình duyệt và DevTools

### 14.1. Kiểm tra HTML và DOM

Trong **View Page Source** hoặc DevTools → Elements, kiểm tra:

1. `input` có `type="image"` đúng không?
2. `src` có hợp lệ và tài nguyên ảnh có tải thành công không?
3. `alt` có mô tả chức năng, không chỉ nói “ảnh” không?
4. `name` có đúng tiền tố dữ liệu server mong đợi không?
5. Nút có liên kết tới `form` phù hợp không?
6. Nút có bị `disabled`, `tabindex="-1"` hoặc CSS ẩn làm khó truy cập không?

### 14.2. Kiểm tra gửi tọa độ bằng Network

Ví dụ dùng `GET`:

```html
<form action="/tra-cuu-diem" method="get">
  <input
    type="image"
    src="/images/map.png"
    name="point"
    alt="Tra cứu điểm được chọn"
    width="400"
    height="200">
</form>
```

Các bước kiểm thử:

1. Mở DevTools → **Network** và giữ log nếu trang điều hướng.
2. Nhấp vào một điểm trên hình.
3. Quan sát URL yêu cầu; tìm `point.x` và `point.y` hoặc cặp dữ liệu tương ứng.
4. Nhấp một vị trí khác và kiểm tra giá trị có thay đổi hợp lý không.
5. Lặp lại trên giao diện điện thoại/viewport hẹp nếu ảnh có thể co giãn.
6. Kích hoạt bằng bàn phím, kiểm tra giá trị nhận được và **không diễn giải chúng như vị trí người dùng chủ động chọn**.

Với `POST`, dữ liệu thường xuất hiện trong phần **Payload/Form Data** của yêu cầu; đừng chỉ tìm trên thanh địa chỉ.

### 14.3. Kiểm tra nút và form bằng Console

```js
const imageSubmit = document.querySelector('input[type="image"]');

if (imageSubmit) {
  console.log("Loại điều khiển:", imageSubmit.type);
  console.log("Tên:", imageSubmit.name);
  console.log("Văn bản thay thế:", imageSubmit.alt);
  console.log("Nguồn ảnh:", imageSubmit.src);
  console.log("Form liên kết:", imageSubmit.form?.action);
}
```

Đoạn này kiểm tra **thuộc tính khai báo**, chưa chứng minh người dùng có thể gửi thành công hoặc dữ liệu tọa độ thực tế chính xác.

Bạn cũng có thể quan sát nút đã kích hoạt trong sự kiện submit khi hỗ trợ:

```js
const form = document.querySelector("form");

if (form) {
  form.addEventListener("submit", (event) => {
    console.log("Điều khiển gửi:", event.submitter);
    // Không gọi preventDefault() nếu đang thử gửi thực tế.
  });
}
```

Cần phân biệt **submitter** của lần gửi với tất cả điều khiển đang có trong form. Chỉ nhìn thấy nút ảnh trong DOM không có nghĩa mọi lần gửi form đều phát sinh dữ liệu từ nó.

### 14.4. Kiểm tra tên truy cập và bàn phím

- Trong accessibility tree, nút ảnh có **vai trò nút** và **tên từ `alt`** có ý nghĩa không?
- Nhấn Tab: có tìm thấy nút và thấy dấu focus không?
- Kích hoạt nút theo thao tác bàn phím của trình duyệt: biểu mẫu có đi đúng đích không?
- Với trang chọn điểm, có một cách **không dùng tọa độ nhấp bằng chuột** để đạt cùng nhiệm vụ không?
- Khi ảnh hỏng, có còn cách gửi/chọn dữ liệu rõ ràng?
- Khi phóng to hoặc xem trên màn hình nhỏ, nút có đủ lớn và không bị che không?

**Đọc đúng `alt` chưa đủ để kết luận toàn bộ tác vụ chọn tọa độ là tiếp cận được.** Phải thử cả hành vi thực tế và con đường thay thế.

## 15. Những nhầm lẫn thường gặp

**“`input type=image` chỉ là `img` được CSS làm đẹp.”** Không. Đây là **nút gửi biểu mẫu** có hành vi riêng, bao gồm dữ liệu tọa độ.

**“Nhấp vào đâu cũng chỉ gửi `name=value`.”** Với image submit, dữ liệu đặc trưng là **hai khóa tọa độ**. Nếu đặt `name="point"`, máy chủ cần tìm `point.x` và `point.y`.

**“Bỏ `name` thì nút sẽ không bao giờ gửi tọa độ.”** Không. Khi không có tên, các khóa có thể là `x` và `y`. Đặt tên vẫn nên làm để tránh mơ hồ.

**“`alt="Hình mũi tên"` là đủ vì ai cũng thấy nó là nút.”** Không. Tên cần nói **nút làm gì**, chẳng hạn “Gửi đơn hàng”.

**“Có `title` là không cần `alt`.”** Không nên. Tooltip không thay văn bản thay thế chuyên biệt của nút ảnh.

**“Có `alt` là người dùng bàn phím chọn được mọi điểm.”** Không. `alt` đặt tên; nó không tạo khả năng chọn tọa độ tùy ý bằng bàn phím.

**“Nhận được `0,0` nghĩa là người dùng chọn góc trái trên.”** Chưa chắc. Không nên suy đoán phương thức nhập từ một cặp tọa độ.

**“Ảnh tự co theo CSS nên máy chủ không cần biết gì về kích thước.”** Không có bảo đảm chung rằng tọa độ gửi khớp một bản đồ tọa độ cố định của ảnh gốc. Phải kiểm tra và thiết kế cách quy đổi phù hợp.

**“Đã có `required` nên tọa độ sẽ hợp lệ.”** `required` trên các trường khác kiểm tra tính hợp lệ của chính những trường đó; nó không xác minh cặp tọa độ hoặc khu vực đã chọn. Máy chủ vẫn phải xác thực.

**“Chỉ cần nút ảnh thì form tự có endpoint.”** Không. Phải có `form action` thích hợp hoặc thuộc tính ghi đè đúng trên nút, và máy chủ cần xử lý yêu cầu.

**“Một `button` chứa `img` cũng gửi tọa độ.”** Không. Nó là nút gửi bình thường; hình bên trong chỉ là nội dung của nút.

**“Bản đồ ảnh `map` và nút ảnh cùng là một loại.”** Không. `map`/`area` tạo các vùng liên kết trên ảnh; `input type=image` là điều khiển gửi tọa độ kích hoạt cùng form.

## 16. Bài tập thực hành

### Bài 1: Hoàn thiện nút ảnh tìm kiếm

Cho form:

```html
<form action="/search" method="get">
  <label for="term">Từ khóa</label>
  <input id="term" name="q" type="search">
  <input src="/images/search.png">
</form>
```

Hãy sửa phần tử cuối để trở thành nút ảnh có tên truy cập “Tìm kiếm”, `name="search"` và kích thước dự kiến `100 × 40`. Giải thích form sẽ gửi những nhóm dữ liệu nào khi nút được kích hoạt.

### Bài 2: Đọc tham số tọa độ

Một nút:

```html
<input
  type="image"
  src="/images/map.png"
  name="pick"
  alt="Gửi điểm đã chọn">
```

Người dùng nhấp tại vị trí mà trình duyệt báo là `(120,75)`.

1. Hai tên tham số của nút là gì?
2. Một URL GET minh họa trông ra sao nếu `action="/chon"`?
3. Nếu bỏ `name="pick"`, tên hai tham số sẽ là gì?

### Bài 3: Đánh giá `alt`

Chọn tên thay thế phù hợp cho từng trường hợp:

1. Nút ảnh kính lúp gửi truy vấn tìm kiếm.
2. Nút ảnh có chữ “Đăng ký” gửi form đăng ký.
3. Một hình bản đồ để người dùng chọn tọa độ và tra cứu khu vực.

Giải thích vì sao “Ảnh màu xanh”, “Nhấp vào đây” hoặc `alt=""` chưa phù hợp cho những nút chức năng này.

### Bài 4: So sánh hai cách tạo nút có ảnh

Phân tích khác biệt về dữ liệu gửi của hai đoạn:

```html
<input
  type="image"
  name="submit-image"
  src="/images/gui.png"
  alt="Gửi yêu cầu">
```

và:

```html
<button type="submit">
  <img src="/images/gui.png" alt="">
  Gửi yêu cầu
</button>
```

Khi nào cách thứ hai phù hợp hơn? Vì sao `img alt=""` trong nút chữ có thể hợp lý?

### Bài 5: Phát hiện lỗi khả năng tiếp cận

Một trang chọn khu vực trên sơ đồ có:

```html
<form action="/locate" method="get">
  <input type="image"
         name="point"
         src="/images/so-do.png"
         alt="Sơ đồ"
         tabindex="-1">
</form>
```

Hãy nêu ít nhất **ba** vấn đề và đề xuất cách sửa giúp người dùng bàn phím vẫn hoàn thành nhiệm vụ chọn khu vực.

### Bài 6: Tọa độ và ảnh responsive

Hình tham chiếu rộng `600`, cao `300`; trên điện thoại ảnh được trình bày khoảng `300 × 150`.

1. Nếu chỉ xét biến đổi hình học cùng tỷ lệ `0,5`, điểm tham chiếu `(240,100)` tương ứng điểm nào trên hình thu nhỏ?
2. Vì sao không nên mặc định cặp tọa độ nhận từ form luôn là tọa độ của ảnh gốc?
3. Bạn cần thử những gì ở trình duyệt trước khi dùng kết quả để xác định khu vực?

### Bài 7: Kiểm tra phía máy chủ

Một yêu cầu nhận được:

```text
map_id=tang-2&point.x=99999&point.y=-10
```

Nêu những việc máy chủ phải kiểm tra. Vì sao không được tin dữ liệu chỉ vì nó xuất phát từ form HTML?

### Bài 8: Lựa chọn thiết kế khi không cần tọa độ

Website chỉ cần nút “Gửi phản hồi” với biểu tượng phong thư. Có cần `input type=image` không? Hãy viết cách dùng `button` với hình trang trí và văn bản nhìn thấy, giải thích khi ảnh không tải thì điều gì vẫn dùng được.

### Bài 9: Đường đi dự phòng tương đương

Một sơ đồ có ba khu A, B, C; khi người dùng nhấp lên sơ đồ, máy chủ trả thông tin của khu tương ứng. Hãy viết một **phương án HTML không cần ảnh** giúp chọn được ba khu này, bằng liên kết hoặc `select` và nút gửi. Mô tả cách giữ cùng chức năng nếu máy chủ có hai endpoint khác nhau.

## 17. Đáp án tham khảo

### Đáp án bài 1

```html
<form action="/search" method="get">
  <label for="term">Từ khóa</label>
  <input id="term" name="q" type="search">

  <input
    type="image"
    src="/images/search.png"
    alt="Tìm kiếm"
    name="search"
    width="100"
    height="40">
</form>
```

Form có thể gửi khóa `q` cùng hai tọa độ `search.x`, `search.y` khi nút ảnh được dùng làm submitter. Giá trị thật phụ thuộc nội dung nhập và vị trí kích hoạt.

### Đáp án bài 2

1. `pick.x` và `pick.y`.
2. Ví dụ `/chon?pick.x=120&pick.y=75`.
3. Nếu thiếu `name`, hai khóa là `x` và `y`.

### Đáp án bài 3

1. `alt="Tìm kiếm"`.
2. `alt="Đăng ký"` để khớp chữ hiển thị trên ảnh.
3. `alt="Chọn điểm trên sơ đồ và tra cứu khu vực"`.

Các tên này mô tả chức năng. `alt=""` làm mất tên cần thiết của nút, còn nhãn như “Ảnh màu xanh” không cho biết kết quả khi kích hoạt.

### Đáp án bài 4

`input type=image` gửi tọa độ `submit-image.x`/`submit-image.y` khi được kích hoạt. `button type=submit` gửi form theo quy tắc thông thường mà không thêm tọa độ từ `img` bên trong. Khi chỉ cần “Gửi” chứ không cần vị trí nhấp, cách thứ hai rõ ràng và bền vững hơn; `img alt=""` hợp lý vì chữ “Gửi yêu cầu” đã đặt tên cho nút.

### Đáp án bài 5

Vấn đề: `alt="Sơ đồ"` không nói hành động; `tabindex="-1"` loại nút khỏi chuỗi Tab thông thường; không có cách chọn khu vực khi người dùng không thể chỉ điểm trên ảnh. Sửa `alt` thành “Chọn điểm trên sơ đồ và tra cứu khu vực”, bỏ `tabindex="-1"`, giữ dấu focus rõ, và cung cấp danh sách ba liên kết hoặc form `select` với tên khu vực tương ứng. Nếu nghiệp vụ yêu cầu chọn chính xác từng pixel, phải thiết kế cơ chế nhập vị trí chính xác bằng bàn phím.

### Đáp án bài 6

1. `(120,50)`.
2. Vì ảnh có thể hiển thị khác kích thước gốc, thay tỷ lệ hoặc bị cắt; phải hiểu cách trình duyệt tính và gửi tọa độ.
3. Thử kích hoạt ở tâm và ranh giới các vùng, với chuột, bàn phím, màn hình nhỏ và mức zoom khác nhau; quan sát Network, đối chiếu dữ liệu với kết quả máy chủ.

### Đáp án bài 7

Máy chủ cần kiểm tra `map_id` có tồn tại, được phép sử dụng; `point.x` và `point.y` là số nguyên hợp lệ; giới hạn tọa độ theo bản đồ/phiên bản và hệ quy đổi; yêu cầu có quyền truy cập; và trường hợp không khớp vùng phải có phản hồi rõ. Giá trị `99999` hoặc `-10` có thể nằm ngoài phạm vi; dữ liệu client có thể bị chỉnh thủ công, không phải bằng chứng người dùng đã nhấp hợp lệ.

### Đáp án bài 8

Không cần `input type=image` nếu tọa độ không được sử dụng. Ví dụ:

```html
<button type="submit">
  <img
    src="/images/phong-thu.svg"
    alt=""
    width="20"
    height="20">
  Gửi phản hồi
</button>
```

Nếu hình lỗi, văn bản “Gửi phản hồi” và hành vi nút vẫn tồn tại. Hình chỉ bổ sung trang trí, nên `alt=""` tránh đọc trùng.

### Đáp án bài 9

```html
<form action="/tra-cuu-khu-vuc" method="get">
  <label for="zone">Chọn khu vực</label>
  <select id="zone" name="zone" required>
    <option value="">-- Chọn --</option>
    <option value="a">Khu A</option>
    <option value="b">Khu B</option>
    <option value="c">Khu C</option>
  </select>
  <button type="submit">Xem thông tin</button>
</form>
```

Máy chủ xử lý `zone=a/b/c` thành cùng thông tin khu vực mà đường đi từ tọa độ trên sơ đồ sẽ dẫn đến. Nếu tách endpoint `/tra-cuu-vi-tri` và `/tra-cuu-khu-vuc`, cả hai vẫn phải cho người dùng truy cập **cùng bộ thông tin**; chỉ khác cách chọn.

## 18. Checklist trước khi hoàn thiện

1. **Đúng mục đích:** có thật sự cần nút gửi bằng ảnh hoặc dữ liệu tọa độ, hay `button` chữ là đủ?
2. **Loại điều khiển:** đã viết đúng `input type="image"` thay vì `img` thuần?
3. **Nguồn hình:** `src` có trỏ đến tài nguyên phù hợp, và đã thử khi ảnh không tải?
4. **Tên truy cập:** `alt` diễn đạt hành động, khớp chữ nhìn thấy trên hình nếu có?
5. **Khóa dữ liệu:** `name` có phù hợp với cách máy chủ đọc `name.x`, `name.y`?
6. **Form:** `action`/`method`, `form` hoặc thuộc tính ghi đè có trỏ đúng nơi xử lý?
7. **Bàn phím:** nút có thể nhận focus bằng Tab, có dấu focus và kích hoạt được?
8. **Tọa độ:** nếu cần vị trí, đã xác định hệ tọa độ, ảnh gốc, ảnh hiển thị và quy tắc biến đổi?
9. **Không suy đoán:** có tránh mặc định rằng `0,0` luôn là một lần nhấp chuột vào góc ảnh?
10. **Đường đi thay thế:** người không sử dụng được ảnh có cách đạt **cùng mục tiêu nghiệp vụ** không?
11. **Di động:** vùng nhấp đủ lớn và không bị che, dữ liệu tọa độ vẫn được kiểm tra khi ảnh co giãn?
12. **Máy chủ:** đã kiểm tra kiểu, giới hạn, phiên bản bản đồ, quyền và mọi giá trị từ client?
13. **Chịu lỗi:** không có JavaScript, form vẫn gửi được nếu endpoint hoạt động; ảnh hỏng vẫn còn thao tác hữu ích?
14. **Kiểm thử:** đã dùng DevTools Network, accessibility tree, bàn phím và khi có điều kiện trình đọc màn hình?
15. **Phạm vi thông tin:** không dùng tọa độ người dùng gửi làm căn cứ duy nhất cho quyết định nhạy cảm hoặc phân quyền?

**Ghi nhớ:** `<input type="image">` là **nút gửi biểu mẫu bằng ảnh**. Điểm đặc biệt của nó là gửi hai tọa độ `x` và `y`, trong khi `alt` cần đặt tên cho **hành động** của nút. Hai tính chất ấy phải được thiết kế cùng nhau: **tên rõ ràng giúp người dùng nhận biết nút, nhưng không tự tạo được cách chọn mọi điểm bằng bàn phím**. Nếu vị trí nhấp mang ý nghĩa, hãy cung cấp phương án thay thế tương đương, kiểm tra hệ tọa độ và xác thực dữ liệu ở máy chủ để trang tiếp tục hữu ích khi ảnh hoặc phần giao diện nâng cao gặp lỗi.
