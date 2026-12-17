# Phát hiện id trùng, thuộc tính sai và phần tử lồng không hợp lệ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **HTML hợp lệ theo quy tắc cú pháp/cấu trúc** với **trang vẫn được trình duyệt hiển thị** và **trang thực sự sử dụng được**.
- Phát hiện `id` bị trùng, giải thích tác động của nó đến fragment URL, `label for`, `aria-labelledby`, `aria-describedby`, CSS và JavaScript.
- Phân biệt `id` với `name`, `class`, `data-*`; chọn cách định danh đúng cho các mục lặp lại và điều khiển biểu mẫu.
- Nhận ra **thuộc tính sai tên, sai vị trí hoặc sai giá trị**: `href`/`src`, `for`/`id`, `name`, `type`, `required`, `disabled`, `alt`, `scope`, `lang` và một số thuộc tính ARIA.
- Hiểu đặc điểm **boolean attributes** của HTML: `disabled="false"` vẫn làm điều khiển bị vô hiệu hóa; không nhầm với trạng thái chuỗi `aria-expanded="false"`.
- Xác định các cấu trúc lồng không hợp lệ: `p` chứa `div`, `button` chứa điều khiển tương tác, `a` lồng `a`, `form` lồng `form`, `li` ngoài danh sách và các phần tử bảng đặt sai.
- Hiểu vì sao **HTML parser có thể tự đóng thẻ, tạo `tbody` hoặc chuyển vị trí một số nút**, khiến cây DOM trong DevTools khác cách đọc mã nguồn ban đầu.
- Sử dụng trình kiểm tra HTML (*HTML checker/validator*), **View Source**, **Elements**, **Console**, **Network** và kiểm thử bằng bàn phím để truy tìm nguyên nhân thay vì sửa kiểu dáng bằng thử–sai.
- Xây dựng quy trình **phát hiện → xác định tác động → sửa nguồn → xác minh lại**, bao gồm trường hợp HTML được JavaScript tạo động.
- Sửa một trang danh sách phòng và biểu mẫu đăng ký xem phòng bị lỗi thành HTML có ngữ nghĩa, đủ nhãn, thứ tự đọc đúng và vẫn hoạt động cơ bản khi CSS hoặc JavaScript gặp lỗi.

## 1. Trang hiện được không có nghĩa HTML đã đúng

Trình duyệt được thiết kế để xử lý cả HTML không hoàn hảo. Ví dụ, khi gặp thẻ thiếu, một số cách lồng sai hoặc phần tử không đặt đúng chỗ, bộ phân tích HTML (*HTML parser*) có thể **tự điều chỉnh cây DOM** theo những quy tắc xác định.

Điều này hữu ích cho người dùng: một trang có lỗi nhỏ vẫn có thể xuất hiện. Nhưng với lập trình viên, nó tạo ra tình huống khó hiểu:

- Nhìn màn hình thì các thẻ phòng vẫn nằm đúng hàng.
- Bấm nhãn “Email” lại không đưa focus đến trường email mong muốn.
- Liên kết `#chi-tiet` cuộn đến sai mục.
- JavaScript chỉ cập nhật thẻ phòng đầu tiên mặc dù có ba thẻ trùng `id`.
- Một nút trong form bỗng gửi form thay vì chỉ mở phần giải thích.
- Một vùng `div` trong đoạn văn trở thành phần tử **anh em**, không còn là con như tác giả tưởng.
- CSS chọn `table > tr` không khớp vì trình duyệt đã bổ sung `tbody`.

Một trang có thể **hiển thị gần như bình thường** mà vẫn tồn tại lỗi cấu trúc, ảnh hưởng đến khả năng bảo trì, hành vi tương tác, liên kết nội bộ và công nghệ hỗ trợ.

### Ba câu hỏi cần phân biệt

| Câu hỏi | Công cụ/hướng kiểm tra | Điều kết quả chưa chứng minh |
| --- | --- | --- |
| **HTML có phù hợp các quy tắc khai báo và lồng phần tử không?** | HTML checker, kiểm tra source. | Chưa bảo đảm trang dễ dùng, không có lỗi nghiệp vụ. |
| **Trình duyệt đã tạo cây DOM nào?** | DevTools → Elements, Console. | Chưa bảo đảm DOM phản ánh đúng ý định hoặc dễ tiếp cận. |
| **Người dùng có thực hiện tác vụ được không?** | Bàn phím, trình đọc màn hình, thử form, thử link, môi trường lỗi. | Không thể suy ra chỉ từ thông báo “validator passed”. |

**Mục tiêu bài này không phải làm cho bộ đếm lỗi bằng 0 bằng mọi giá.** Mục tiêu là hiểu **nguyên nhân**, sửa đúng ngữ nghĩa và xác minh kết quả thực.

## 2. Quy trình kiểm tra trước khi sửa mã

Khi gặp một trang có hành vi lạ, thực hiện theo trình tự:

```text
1. Ghi nhận triệu chứng
       │
       ▼
2. Tái hiện lỗi ở trường hợp cụ thể
       │
       ▼
3. Xem HTML nguồn + chạy HTML checker
       │
       ▼
4. So sánh với DOM thực trong DevTools
       │
       ▼
5. Xác định loại lỗi
       ├── id trùng / tham chiếu sai
       ├── thuộc tính sai tên, sai giá trị, sai mục đích
       └── lồng phần tử / content model không hợp lệ
       │
       ▼
6. Sửa đúng nguồn HTML/template tạo ra nó
       │
       ▼
7. Kiểm tra lại checker + DOM + tương tác
       │
       ▼
8. Thử với CSS/JS lỗi và công nghệ hỗ trợ
```

### Bước 1: mô tả lỗi cụ thể

Không nên chỉ ghi “form lỗi”. Hãy nêu:

- Trang nào, phiên bản nào?
- Người dùng làm gì (Tab, Enter, click nhãn, nhấn submit)?
- Kết quả quan sát được và kết quả mong đợi?
- Điều kiện có khác khi chỉ dùng bàn phím hoặc khi JavaScript không chạy không?
- Lỗi xuất hiện ngay từ HTML ban đầu hay sau khi một script thêm nội dung?

Ví dụ mô tả tốt:

> Trong danh sách hai phòng P201/P202, cả hai nút điều hướng có `href="#chi-tiet"`. Khi chọn liên kết của P202, trang cuộn đến chi tiết P201. HTML tạo hai phần tử cùng `id="chi-tiet"`.

Mô tả này cho phép tìm và sửa nguyên nhân mà không cần thay CSS bừa bãi.

### Bước 2: xem source và DOM

- **View Page Source** cho biết HTML nguồn tải về (hoặc phiên bản được trình duyệt cho xem theo cơ chế tương ứng).
- **DevTools → Elements** cho biết cây DOM tại thời điểm hiện tại, có thể đã được parser tự sửa và JavaScript thay đổi.
- **DevTools → Console** giúp kiểm tra selector và quan hệ nút.
- **DevTools → Network** giúp kiểm tra liên kết, script hoặc stylesheet có tải thành công không.

Nếu một `id` chỉ trùng **sau khi JS thêm thẻ phòng mới**, xem source ban đầu có thể không thấy lỗi. Cần kiểm tra DOM **sau đúng thao tác gây lỗi**.

## 3. `id` là định danh, không phải nhãn trang trí

Trong cùng một cây tài liệu HTML thông thường, giá trị `id` của mỗi phần tử phải **duy nhất** nếu được sử dụng.

```html
<main>
  <section id="chi-phi">
    <h2>Chi phí phòng P201</h2>
  </section>

  <section id="dieu-khoan">
    <h2>Điều khoản thuê</h2>
  </section>
</main>
```

Ở đây, `chi-phi` và `dieu-khoan` là hai định danh khác nhau.

`id` có nhiều tác dụng:

- Là đích của fragment URL: `href="#chi-phi"`.
- Là đích của nhãn biểu mẫu: `<label for="email">` nối tới `<input id="email">`.
- Là tham chiếu ARIA: `aria-labelledby="tieu-de-chi-phi"`.
- Là điểm truy cập của JavaScript: `document.getElementById('chi-phi')`.
- Có thể được chọn bằng CSS: `#chi-phi`.

**Một ID trùng có thể phá nhiều chức năng cùng lúc**, không chỉ vi phạm quy tắc phong cách đặt tên.

### Ví dụ sai: hai khối cùng ID

```html
<section id="chi-tiet">
  <h2>Phòng P201</h2>
  <p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
</section>

<section id="chi-tiet">
  <h2>Phòng P202</h2>
  <p>Giá tham khảo: 6.000.000 đồng/tháng.</p>
</section>
```

Điểm sai: cả hai `section` đều có `id="chi-tiet"`.

Khi chạy:

```js
const section = document.getElementById('chi-tiet');
console.log(section);
```

API sẽ trả về một phần tử phù hợp trong cây theo quy tắc của nó, **không trả cả hai phần tử**. Với DOM thông thường, kết quả là phần tử đầu tiên theo thứ tự cây. Không nên sử dụng điều này như một “cách chọn nhóm”.

### Cách sửa

```html
<section id="chi-tiet-p201">
  <h2>Phòng P201</h2>
  <p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
</section>

<section id="chi-tiet-p202">
  <h2>Phòng P202</h2>
  <p>Giá tham khảo: 6.000.000 đồng/tháng.</p>
</section>
```

Khi mỗi mục có ID riêng, URL fragment, CSS và JS có thể nhắm chính xác.

Nếu mục đích là **định dạng chung**, hãy dùng `class`:

```html
<section id="chi-tiet-p201" class="the-phong">...</section>
<section id="chi-tiet-p202" class="the-phong">...</section>
```

```css
.the-phong {
  border: 1px solid #8799a5;
  padding: 1rem;
}
```

## 4. Đừng nhầm `id`, `class`, `name` và `data-*`

| Thuộc tính | Công dụng chính | Có thể lặp giữa nhiều phần tử? |
| --- | --- | --- |
| `id` | Định danh **một phần tử** trong tài liệu; nối fragment, nhãn, ARIA. | Không được dùng cùng giá trị cho hai phần tử trong cùng phạm vi cần duy nhất. |
| `class` | Nhóm phần tử theo kiểu/ý nghĩa giao diện; CSS/JS chọn nhóm. | Có, thường xuyên. |
| `name` | Tên trường tham gia dữ liệu form; một số phần tử khác cũng có thuộc tính riêng tên `name`. | Có thể; đặc biệt nhóm radio cùng tên cần có chung `name`. |
| `data-*` | Mang dữ liệu tùy biến của ứng dụng trên Element. | Có thể; không thay chức năng ID duy nhất. |

Ví dụ danh sách phòng:

```html
<ul>
  <li class="the-phong" data-room-id="P201">Phòng P201</li>
  <li class="the-phong" data-room-id="P202">Phòng P202</li>
</ul>
```

Cả hai được định dạng bởi `.the-phong` nhưng có mã phòng khác nhau trong `data-room-id`.

Nếu cần tham chiếu tới từng phòng từ URL, có thể thêm ID duy nhất:

```html
<ul>
  <li id="phong-p201" class="the-phong" data-room-id="P201">
    Phòng P201
  </li>
  <li id="phong-p202" class="the-phong" data-room-id="P202">
    Phòng P202
  </li>
</ul>
```

### `name` trùng không phải luôn là lỗi

Một nhóm radio được thiết kế đúng khi dùng **cùng `name` nhưng ID khác nhau**:

```html
<fieldset>
  <legend>Khung giờ muốn xem phòng</legend>

  <input
    type="radio"
    id="gio-09"
    name="khung_gio"
    value="09:00"
    required
  >
  <label for="gio-09">09:00</label>

  <input
    type="radio"
    id="gio-14"
    name="khung_gio"
    value="14:00"
  >
  <label for="gio-14">14:00</label>
</fieldset>
```

- Hai radio chung `name="khung_gio"` để thuộc cùng nhóm.
- Mỗi radio có `id` riêng để nhãn trỏ đúng.
- `value` là dữ liệu gửi lên server khi một lựa chọn được chọn.

Đừng viết một quy tắc tự động “mọi thuộc tính `name` trùng đều sai”. Quy tắc đó sẽ báo lỗi giả cho radio, checkbox và một số cấu trúc biểu mẫu có chủ đích.

## 5. ID trùng làm hỏng nhãn biểu mẫu như thế nào?

Xét HTML sai:

```html
<form action="/yeu-cau-xem-phong" method="post">
  <label for="lien-he">Họ tên</label>
  <input id="lien-he" name="ho_ten" type="text">

  <label for="lien-he">Email</label>
  <input id="lien-he" name="email" type="email">

  <button type="submit">Gửi yêu cầu</button>
</form>
```

Cả hai `label` đều tham chiếu `for="lien-he"`, và cả hai `input` cùng `id="lien-he"`.

Hậu quả có thể xảy ra:

- Click vào “Email” có thể focus **ô họ tên** thay vì ô email.
- Tên truy cập được công nghệ hỗ trợ suy ra có thể bị sai hoặc thiếu.
- `document.getElementById('lien-he')` không giúp tìm chính xác cả hai trường.
- Một script kiểm tra lỗi có thể đánh dấu nhầm điều khiển.
- Người dùng bàn phím khó hiểu trường nào đang được nhắc tới.

### Sửa đúng cặp `for`/`id`

```html
<form action="/yeu-cau-xem-phong" method="post">
  <p>
    <label for="ho-ten">Họ tên</label>
    <input
      id="ho-ten"
      name="ho_ten"
      type="text"
      autocomplete="name"
      required
    >
  </p>

  <p>
    <label for="email">Email</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required
    >
  </p>

  <button type="submit">Gửi yêu cầu</button>
</form>
```

Ở đây:

- `for="ho-ten"` trỏ đến `id="ho-ten"`.
- `for="email"` trỏ đến `id="email"`.
- `name="ho_ten"` và `name="email"` là tên trường **gửi qua HTTP**, độc lập với ID.
- `required` và `type="email"` hỗ trợ validation ở browser, nhưng server vẫn phải kiểm tra lại.
- `action` là đường dẫn minh họa; website thật phải triển khai endpoint xử lý POST.

**Cần phân biệt:** một `label` bọc trực tiếp đúng một điều khiển phù hợp cũng có thể tạo liên kết nhãn ngầm định mà không cần `for`/`id`. Ví dụ `<label>Email <input name="email"></label>` là một mẫu hợp lệ theo ngữ cảnh. Nhưng nếu đã dùng `for`, phải có ID duy nhất và khớp chính xác.

## 6. ID trùng ảnh hưởng fragment, ARIA và JavaScript

### Fragment URL

```html
<nav aria-label="Trong trang">
  <a href="#chi-phi-p201">Chi phí phòng P201</a>
  <a href="#chi-phi-p202">Chi phí phòng P202</a>
</nav>

<section aria-labelledby="chi-phi-p201">
  <h2 id="chi-phi-p201">Chi phí phòng P201</h2>
</section>

<section aria-labelledby="chi-phi-p202">
  <h2 id="chi-phi-p202">Chi phí phòng P202</h2>
</section>
```

Mẫu trên minh họa một cách nối fragment tới `h2` và dùng `aria-labelledby` đặt tên cho `section`. Các ID là duy nhất.

Nếu cả hai heading đều có `id="chi-phi"`, cả hai fragment `#chi-phi` đều chỉ mang **một chuỗi định danh**, không đủ để xác định phòng nào. Đây là lỗi điều hướng, không phải lỗi màu sắc hay CSS.

### `aria-labelledby` và `aria-describedby`

```html
<section aria-labelledby="tieu-de-p201">
  <h2 id="tieu-de-p201">Phòng P201</h2>

  <label for="ngay-xem">Ngày dự kiến xem phòng</label>
  <input
    id="ngay-xem"
    name="ngay_xem"
    type="date"
    aria-describedby="goi-y-ngay"
  >
  <p id="goi-y-ngay">
    Chọn ngày; hệ thống sẽ xác nhận lịch còn trống.
  </p>
</section>
```

- `aria-labelledby` tham chiếu ID của phần tử cung cấp tên.
- `aria-describedby` tham chiếu ID của phần tử cung cấp mô tả.
- Giá trị của một số thuộc tính tham chiếu như `aria-describedby` có thể gồm **nhiều ID phân tách bằng khoảng trắng**.
- Nếu ID bị trùng, thiếu hoặc đánh sai, tên/mô tả truy cập có thể không đúng như mong muốn.

Sai:

```html
<input id="ngay-xem" aria-describedby="ghi-chu">

<p id="ghi-chu">Chọn ngày dự kiến.</p>
<p id="ghi-chu">Ngày phải còn lịch trống.</p>
```

Sửa:

```html
<input
  id="ngay-xem"
  name="ngay_xem"
  type="date"
  aria-describedby="goi-y-ngay dieu-kien-ngay"
>

<p id="goi-y-ngay">Chọn ngày dự kiến.</p>
<p id="dieu-kien-ngay">
  Khung giờ còn trống sẽ được xác nhận khi gửi.
</p>
```

### Không nhầm ARIA với chức năng

```html
<button
  type="button"
  aria-expanded="false"
  aria-controls="chi-tiet-p201"
>
  Xem thông tin bổ sung
</button>
```

`aria-expanded="false"` là **thông tin trạng thái**, không tự mở/đóng vùng. Nếu cần tương tác không phụ thuộc JavaScript, cân nhắc `details`/`summary` cho thông tin bổ sung. Nếu dùng nút với script, phải cập nhật trạng thái ARIA **đồng bộ với trạng thái thực**.

### CSS và JS nhắm ID trùng

```css
#chi-tiet {
  border: 1px solid #789;
}
```

CSS selector có thể khớp nhiều Element mang cùng ID, vì CSS không “sửa” lỗi trùng ID của HTML. Trong khi đó, `getElementById('chi-tiet')` trả một Element phù hợp. Hai cơ chế quan sát khác nhau dễ khiến lập trình viên tưởng CSS/JS “không nhất quán”.

**Không dùng ID trùng như một thủ thuật để áp CSS cho nhiều phần tử**; dùng class nếu cần chọn nhóm.

## 7. Cách phát hiện ID trùng trong DOM hiện tại

Một HTML checker có thể báo ID trùng từ mã nguồn. Nhưng khi script tạo thêm thẻ phòng sau khi tải trang, lỗi có thể chỉ có trong **DOM đã chạy**.

Đoạn Console dưới đây tìm ID trùng trong phần DOM tài liệu có thể truy vấn theo cách thông thường:

```js
const byId = new Map();

for (const element of document.querySelectorAll('[id]')) {
  const id = element.id;

  if (!byId.has(id)) {
    byId.set(id, []);
  }

  byId.get(id).push(element);
}

for (const [id, elements] of byId) {
  if (elements.length > 1) {
    console.warn('ID trùng:', id, elements);
  }
}
```

Cách hoạt động:

1. `document.querySelectorAll('[id]')` tìm các Element có thuộc tính `id`.
2. `Map` nhóm các Element theo giá trị ID.
3. Nhóm nào có nhiều hơn một Element được báo là trùng.
4. Các phần tử trong log giúp mở đúng vị trí trong DevTools → Elements.

### Giới hạn của đoạn kiểm tra

- Đoạn mã kiểm tra **DOM hiện tại**, không thay thế validator của HTML nguồn.
- Nó không tự đi sâu vào mọi `shadowRoot`, nội dung `template` chưa gắn vào DOM hoặc nội dung của iframe ở tài liệu khác. Các vùng đó có quy tắc/phạm vi cây riêng và cần kiểm tra theo ngữ cảnh.
- Nếu một phần tử chỉ được thêm sau khi người dùng click, phải chạy kiểm tra **sau khi click**.
- Tập kết quả hiện tại không chứng minh tất cả `aria-describedby`, `for` hay fragment trỏ tới ID đúng; cần kiểm tra **các tham chiếu** riêng.
- Không nên đưa toàn bộ dữ liệu cá nhân vào log. Đoạn mã chỉ in ID và tham chiếu phần tử, không in giá trị trường nhập.

### Kiểm tra một ID cụ thể

```js
console.log(document.querySelectorAll('[id="email"]').length);
```

Với một form chỉ có một trường `id="email"`, kết quả mong đợi là `1`.

Giá trị `0` nghĩa là không có phần tử phù hợp trong phạm vi đang truy vấn; `2` hoặc lớn hơn cho thấy trùng ID trong phạm vi đó.

Lưu ý: `getElementById('email') !== null` **không chứng minh** ID duy nhất.

## 8. Tên ID, chữ hoa/chữ thường và selector

Một số lỗi xuất hiện vì lập trình viên tưởng ID phải tuân theo những quy tắc không đúng.

### Phân biệt chính xác giá trị

```html
<input id="email" name="email">
```

```js
document.getElementById('email'); // tìm đúng giá trị
document.getElementById('Email'); // không phải cùng ID
```

Trong trường hợp HTML thông thường, giá trị ID là chuỗi định danh, và so khớp bằng những API như `getElementById` phân biệt chữ hoa/thường.

### Khoảng trắng trong ID không hợp lệ

Không nên:

```html
<section id="chi phi"></section>
```

`id` phải không chứa ký tự khoảng trắng ASCII theo yêu cầu của HTML. Dùng:

```html
<section id="chi-phi"></section>
```

Một ID **không nhất thiết phải bắt đầu bằng chữ cái** theo cú pháp của HTML hiện đại, nhưng chọn ID đơn giản như `phong-p201` giúp dùng trong fragment và CSS dễ hơn.

### CSS selector khác `getElementById()`

Một ID có ký tự đặc biệt có thể cần escape khi đặt trong CSS selector. Ví dụ, ID bắt đầu bằng chữ số có thể hợp lệ trong HTML nhưng cần xử lý khi dùng với `querySelector()`.

```html
<div id="123">Nội dung minh họa</div>
```

```js
document.getElementById('123'); // hoạt động

// Nếu dùng querySelector, CSS.escape giúp tạo selector hợp lệ.
document.querySelector('#' + CSS.escape('123'));
```

Với bài nhập môn, nên chọn ID không có khoảng trắng và dùng kiểu tên dễ đọc `phong-p201`, `chi-phi-p201`, `email-lien-he`. Đừng tự phát minh quy tắc “ID bắt buộc bắt đầu bằng chữ cái” rồi coi đó là lỗi validator.

## 9. Thuộc tính sai: lỗi cú pháp, sai phần tử hay sai ý nghĩa?

Thuộc tính là thông tin gắn trên **thẻ mở** của một phần tử. Không phải thuộc tính nào cũng có ý nghĩa trên mọi Element.

```html
<a href="/dieu-khoan">Đọc điều khoản</a>
<img src="/images/phong-p201.jpg" alt="Ảnh phòng P201">
<input id="email" name="email" type="email" required>
```

Đúng về mặt vai trò:

- `href` tạo đích điều hướng cho `a`.
- `src` chỉ nguồn ảnh cho `img`.
- `alt` cung cấp văn bản tương đương cho ảnh theo mục đích.
- `type="email"` và `required` có ý nghĩa trên điều khiển `input` thích hợp.

Ví dụ sai:

```html
<a src="/dieu-khoan">Đọc điều khoản</a>

<img href="/images/phong-p201.jpg">

<input
  id="email"
  name="email"
  type="emial"
  required="false"
>
```

Vấn đề:

1. `a` thiếu `href` đúng, nên không có liên kết điều hướng như mong đợi.
2. `img` cần `src` để chỉ nguồn ảnh; `href` không thay thế.
3. `type="emial"` gõ sai; không tạo điều khiển email đúng mục đích. Giá trị loại không được nhận diện trên `input` thường được xử lý theo trạng thái mặc định tương đương text.
4. `required="false"` **vẫn là required** vì `required` là boolean attribute, không phải thuộc tính nhận chuỗi “true/false”.

Một phần tử có một thuộc tính “trông đúng tiếng Anh” không đảm bảo thuộc tính đó được tiêu chuẩn HTML sử dụng theo mục đích người viết.

### Bảng lỗi tên/giá trị thường gặp

| Mục đích | Sai dễ gặp | Đúng hơn |
| --- | --- | --- |
| Điều hướng | `<a src="/phong/P201">` | `<a href="/phong/P201">` |
| Nguồn ảnh | `<img href="/p201.jpg">` | `<img src="/p201.jpg" alt="...">` |
| Nhãn cho input | `<label name="email">` khi muốn trỏ tới ID | `<label for="email">` + `<input id="email">` |
| Gửi giá trị form | Chỉ có `id="email"`, không `name` | Có `name="email"` đúng hợp đồng backend |
| Kiểu email | `type="emial"` | `type="email"` |
| Nút không gửi form | Nút phụ không khai báo loại | `<button type="button">` |
| Nút gửi form | `type="button"` và chỉ có `onclick` | `<button type="submit">` |
| Văn bản thay thế ảnh | `<img ...>` thiếu `alt` | `alt` đúng theo mục đích ảnh, có thể `alt=""` nếu trang trí |
| Header của bảng | `<td scope="col">` | `<th scope="col">` |
| Mã ngôn ngữ | `lang="vn"` để diễn đạt tiếng Việt | `lang="vi"` |
| Dữ liệu tùy biến | Thuộc tính tự chế `roomId="P201"` | `data-room-id="P201"` khi cần dữ liệu ứng dụng |

Một số tên thuộc tính không được định nghĩa có thể vẫn được trình duyệt giữ lại trong DOM; điều đó **không chứng minh chúng có hành vi chuẩn**. Trình kiểm tra có thể báo lỗi hoặc cảnh báo tùy loại thuộc tính và ngữ cảnh. Khi cần lưu dữ liệu tùy biến trên Element, ưu tiên `data-*` hợp lệ.

## 10. Boolean attribute: `disabled="false"` vẫn là disabled

Đây là một lỗi rất dễ gây hiểu nhầm khi debug biểu mẫu.

```html
<button type="submit" disabled="false">
  Gửi yêu cầu
</button>
```

Người viết có thể nghĩ nút đang được bật vì chuỗi `"false"`, nhưng với **boolean HTML attribute**, việc thuộc tính **có mặt** đã biểu diễn trạng thái bật.

Tương tự:

```html
<input type="email" name="email" required="false">
```

Ô email vẫn bị ràng buộc bắt buộc trong những trường hợp áp dụng `required`.

### So sánh nhanh

| Cú pháp HTML | Ý nghĩa cơ bản |
| --- | --- |
| `<button disabled>` | Bị vô hiệu hóa. |
| `<button disabled="">` | Bị vô hiệu hóa. |
| `<button disabled="disabled">` | Bị vô hiệu hóa. |
| `<button disabled="false">` | **Vẫn bị vô hiệu hóa**. |
| `<button>` | Không có thuộc tính `disabled` từ mã này. |
| `<input required>` | Trường bắt buộc nếu thuộc loại hỗ trợ required. |
| `<input required="false">` | **Vẫn là required** nếu được áp dụng. |

Một số boolean attribute thường gặp: `disabled`, `required`, `checked`, `selected`, `multiple`, `readonly`, `hidden` và `open` (trên `details`).

### Phân biệt với ARIA

`aria-expanded` **không** phải boolean HTML attribute theo cùng quy tắc có/không. Nó nhận những giá trị trạng thái dạng chuỗi:

```html
<button
  type="button"
  aria-expanded="false"
  aria-controls="goi-y"
>
  Xem gợi ý
</button>
```

Ở đây `aria-expanded="false"` diễn đạt trạng thái **đang thu gọn** nếu đúng với UI thực. Đổi nó thành `"true"` chưa tự mở panel; script hoặc một cơ chế HTML tương ứng phải thay đổi trạng thái thực.

### Cập nhật bằng JavaScript khi cần

```js
const button = document.querySelector('#gui-yeu-cau');

if (button) {
  button.disabled = false; // dùng DOM property boolean
  button.removeAttribute('disabled'); // cũng loại bỏ thuộc tính
}
```

Không viết `button.setAttribute('disabled', 'false')` để mở nút. Thao tác đó **vẫn đặt thuộc tính disabled**, khiến nút tiếp tục không hoạt động.

**Nhưng tránh disable nút submit chỉ vì script đang tải.** Với form HTML-first, điều khiển submit cần hoạt động cơ bản không phụ thuộc JS. Nếu dùng AJAX, phải xử lý được lỗi và phục hồi nút khi request chưa thành công.

## 11. Thuộc tính hợp lệ nhưng dùng sai ngữ nghĩa

Không phải mọi lỗi đều được validator báo.

### `alt`: có cú pháp đúng vẫn có thể kém

```html
<img src="/media/p201.jpg" alt="hình ảnh">
```

Cú pháp có thể hợp lệ nhưng `alt="hình ảnh"` rất ít thông tin. Với ảnh nội dung quan trọng, cần văn bản thay thế diễn đạt ý nghĩa phù hợp:

```html
<img
  src="/media/p201.jpg"
  alt="Phòng P201 có giường, bàn và cửa sổ"
  width="960"
  height="640"
>
```

Nếu ảnh chỉ trang trí, `alt=""` có thể phù hợp. Nếu dữ liệu tiền cọc chỉ nằm trên một ảnh, **alt tốt cũng không thay thế việc hiển thị dữ liệu quan trọng bằng HTML text**.

### `placeholder` không thay cho label

```html
<input name="ho_ten" placeholder="Họ tên">
```

Trường có thể vẫn hoạt động, nhưng người dùng cần một tên trường ổn định. Dùng:

```html
<label for="ho-ten">Họ tên (bắt buộc)</label>
<input id="ho-ten" name="ho_ten" type="text" required>
```

### `lang` và `dir`

```html
<html lang="vi">
```

`lang="vi"` khai báo ngôn ngữ tiếng Việt. Nếu có một đoạn tiếng Anh, có thể đánh dấu riêng:

```html
<p>
  Trạng thái:
  <span lang="en">Pending review</span>
</p>
```

Một giá trị `lang` sai có thể làm phát âm của công nghệ hỗ trợ không đúng, ngay cả khi giao diện nhìn vẫn bình thường. Với nội dung có hướng chữ khác, `dir` hoặc `bdi` có thể cần dùng theo ngữ cảnh; không phải mọi nội dung đa ngôn ngữ chỉ là vấn đề font.

### `role` và `aria-*`

```html
<!-- Không nên làm bảng phí mất ngữ nghĩa -->
<table role="presentation">
  <tr><th>Khoản phí</th><th>Giá trị</th></tr>
  <tr><td>Tiền cọc</td><td>5.000.000 đồng</td></tr>
</table>
```

`role="presentation"` có thể thích hợp cho bảng **chỉ dàn trang**, nhưng **không thích hợp cho bảng dữ liệu thực**. Đây là một lỗi ngữ nghĩa dù cú pháp role có thể được nhận diện.

Khi có sẵn phần tử HTML mang ý nghĩa phù hợp, ưu tiên phần tử đó thay vì tạo widget giả bằng `div role="button"`. Ví dụ link điều hướng nên là `a href`, nút bấm nên là `button`.

### Đường dẫn đúng cú pháp vẫn có thể hỏng

```html
<a href="/phong/P201">Xem phòng P201</a>
```

HTML có thể hợp lệ nhưng URL `/phong/P201` vẫn có thể trả 404 nếu server không cung cấp trang đó. Dùng **Network**, thao tác click hoặc công cụ kiểm tra link để phát hiện, không kỳ vọng validator HTML xác minh mọi URL ngoài.

## 12. Phần tử lồng không hợp lệ: hiểu content model

HTML có quy tắc về **loại nội dung nào được phép nằm bên trong từng phần tử** (*content model*).

Một số ví dụ:

- `ul` và `ol` được thiết kế để chứa các mục `li` (ngoài một số phần tử hỗ trợ script theo quy tắc).
- `p` chứa nội dung dạng *phrasing content*, không phải mọi phần tử dạng khối.
- `button` có ràng buộc về nội dung; không được chứa những thành phần tương tác khác ở bên trong.
- `a href` không được bao những phần tử tương tác khác như nút hay một liên kết hoạt động lồng nhau.
- Một `form` không được chứa một `form` lồng trong.
- `table` có cấu trúc riêng: `caption`, nhóm cột nếu cần, `thead`, `tbody`, `tfoot`, hàng `tr` và ô `th`/`td` theo quy tắc thích hợp.

**Thụt lề đẹp không khiến một cấu trúc sai trở thành hợp lệ.** Trình duyệt phân tích thẻ theo quy tắc HTML chứ không dựa vào khoảng trắng của mã nguồn.

## 13. Ví dụ: `p` không chứa `div` hoặc heading

Mã dễ gây nhầm:

```html
<p class="mo-ta">
  Thông tin phòng:
  <div class="chi-phi">
    Tiền thuê: 5.000.000 đồng/tháng.
  </div>
</p>
```

Một `div` không phải loại nội dung được phép làm con của `p`. Trong ngữ cảnh phân tích HTML thông thường, parser sẽ **tự đóng `p` trước `div`** theo quy tắc phân tích. Thẻ `</p>` phía sau còn có thể ảnh hưởng cây theo một cách không trực quan.

Ý định của tác giả là “div nằm trong p”, nhưng DOM tạo ra có thể giống:

```text
Element p.mo-ta
  └── Text "Thông tin phòng:"

Element div.chi-phi
  └── Text "Tiền thuê: 5.000.000 đồng/tháng."

(có thể có thêm phần tử p rỗng do cách xử lý thẻ đóng)
```

Đây là sơ đồ giải thích khái niệm, không liệt kê mọi Text node khoảng trắng. Hãy xem DOM thực trong DevTools để biết parser đã tạo cây cụ thể nào.

### Sửa theo mục đích

Nếu ý định là một nhóm nội dung:

```html
<section aria-labelledby="tieu-de-chi-phi">
  <h2 id="tieu-de-chi-phi">Chi phí phòng P201</h2>
  <p>Tiền thuê: 5.000.000 đồng/tháng.</p>
</section>
```

Hoặc nếu không cần `section`:

```html
<div class="thong-tin-phong">
  <p>Thông tin phòng:</p>
  <p>Tiền thuê: 5.000.000 đồng/tháng.</p>
</div>
```

Đừng sửa bằng cách thêm `display:block` hay `display:inline`: CSS **không thay đổi quy tắc lồng phần tử của HTML**.

### Heading cũng không nên nằm trong `p`

Sai:

```html
<p>
  <h2>Chi phí</h2>
  Giá thuê: 5.000.000 đồng/tháng.
</p>
```

Đúng:

```html
<h2>Chi phí</h2>
<p>Giá thuê: 5.000.000 đồng/tháng.</p>
```

Điều này còn giúp thứ tự tiêu đề và đoạn văn rõ ràng hơn với trình đọc màn hình.

## 14. Lồng điều khiển tương tác: lỗi dễ gây khó dùng

Không nên đặt một phần tử có hành vi tương tác **bên trong một phần tử tương tác khác** theo cách vi phạm content model.

### `button` chứa `button`

Sai:

```html
<button type="button" id="mo-chi-tiet">
  Mở chi tiết
  <button type="button" id="dong-chi-tiet">
    Đóng
  </button>
</button>
```

Việc lồng hai button không hợp lệ; parser có thể xử lý thẻ khiến DOM khác cách lồng tác giả nghĩ.

Đúng hơn:

```html
<div class="nhom-nut">
  <button type="button" id="mo-chi-tiet">Mở chi tiết</button>
  <button type="button" id="dong-chi-tiet">Đóng chi tiết</button>
</div>
```

Với chức năng chỉ mở/đóng nội dung bổ sung, `details`/`summary` có thể giúp không cần script:

```html
<details>
  <summary>Mẹo kiểm tra phòng</summary>
  <p>Hãy kiểm tra ổ cắm và nguồn nước khi được phép.</p>
</details>
```

### `a` lồng `a`

Sai:

```html
<a href="/phong/P201">
  Xem phòng P201
  <a href="/dieu-khoan">Điều khoản thuê</a>
</a>
```

Hai liên kết độc lập không nên lồng nhau. Sửa:

```html
<p><a href="/phong/P201">Xem phòng P201</a></p>
<p><a href="/dieu-khoan">Đọc điều khoản thuê</a></p>
```

### Nút nằm trong link

Sai:

```html
<a href="/yeu-cau/P201">
  <button type="button">Xem yêu cầu</button>
</a>
```

`a` có `href` không nên chứa một nút tương tác như `button`. Nếu mục đích là điều hướng, dùng một `a` và CSS định dạng giống nút:

```html
<a class="nut-dieu-huong" href="/yeu-cau/P201">
  Xem trạng thái yêu cầu P201
</a>
```

CSS không tự làm `a` thành button về ý nghĩa; nó vẫn là link, đúng cho điều hướng.

### Nút phụ trong form có thể vô tình submit

Mã này **không sai về nesting**, nhưng sai mục đích nếu nút “Xem mẹo” không nên gửi form:

```html
<form action="/yeu-cau-xem-phong" method="post">
  <button id="meo">Xem mẹo</button>
  <button type="submit">Gửi yêu cầu</button>
</form>
```

Trong form, `button` không khai báo `type` có thể hoạt động như nút submit. Sửa:

```html
<button id="meo" type="button">Xem mẹo</button>
```

Đây là ví dụ **cú pháp hợp lệ nhưng hành vi sai mục đích**, thường không được HTML checker báo.

## 15. Không lồng `form` bên trong `form`

Mẫu sai:

```html
<form action="/tim-phong" method="get">
  <label for="q">Tìm phòng</label>
  <input id="q" name="q" type="search">

  <form action="/yeu-cau-xem-phong" method="post">
    <label for="email">Email liên hệ</label>
    <input id="email" name="email" type="email">
    <button type="submit">Gửi yêu cầu</button>
  </form>

  <button type="submit">Tìm phòng</button>
</form>
```

HTML **không cho phép lồng form** theo cách này. Bộ phân tích HTML có quy tắc xử lý riêng với các thẻ `form` lồng nhau; điều khiển có thể bị gán vào form không như tác giả kỳ vọng, thẻ mở form bên trong có thể bị bỏ qua và thẻ đóng có thể làm cấu trúc khó suy luận.

Hậu quả thực tế có thể là:

- Nhấn “Gửi yêu cầu” lại gửi form tìm kiếm bằng GET.
- Một số trường không được gửi theo endpoint dự kiến.
- JavaScript `form.elements` không liệt kê nhóm điều khiển tác giả tưởng.
- Trình đọc màn hình gặp thứ tự và nhóm trường khó hiểu.

### Sửa thành hai form độc lập

```html
<section aria-labelledby="tieu-de-tim-kiem">
  <h2 id="tieu-de-tim-kiem">Tìm phòng</h2>

  <form action="/tim-phong" method="get">
    <label for="q">Từ khóa</label>
    <input id="q" name="q" type="search">
    <button type="submit">Tìm phòng</button>
  </form>
</section>

<section aria-labelledby="tieu-de-yeu-cau">
  <h2 id="tieu-de-yeu-cau">Đăng ký xem phòng</h2>

  <form action="/yeu-cau-xem-phong" method="post">
    <label for="email">Email liên hệ</label>
    <input id="email" name="email" type="email" required>
    <button type="submit">Gửi yêu cầu</button>
  </form>
</section>
```

Không phải vì hai form nhìn gần nhau mà chúng phải lồng nhau trong DOM.

### Thuộc tính `form` có thể kết nối điều khiển ngoài form

HTML có cơ chế để một số điều khiển biểu mẫu nằm ngoài thẻ `form` nhưng liên kết tới form bằng thuộc tính `form="id-form"`. Đây là cơ chế hợp lệ khi dùng đúng, **không phải lý do để lồng hai form**.

```html
<form id="form-tim-phong" action="/tim-phong" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search">
</form>

<button type="submit" form="form-tim-phong">
  Tìm phòng
</button>
```

`form="form-tim-phong"` là tham chiếu tới ID của form cần điều khiển. Nếu ID form trùng hoặc bị gõ sai, hành vi có thể không đúng.

## 16. Danh sách: `li` thuộc đúng loại danh sách

Mẫu sai:

```html
<ul>
  <div class="the-phong">
    <li>Phòng P201</li>
  </div>
  <div class="the-phong">
    <li>Phòng P202</li>
  </div>
</ul>
```

`ul` được thiết kế để chứa các mục `li` trực tiếp (ngoài những trường hợp nội dung hỗ trợ script được cho phép). Việc đặt `div` bao `li` trực tiếp trong `ul` vi phạm mô hình nội dung mong đợi.

Đúng hơn:

```html
<ul class="danh-sach-phong">
  <li class="the-phong">
    <h3>Phòng P201</h3>
    <p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
  </li>
  <li class="the-phong">
    <h3>Phòng P202</h3>
    <p>Giá tham khảo: 6.000.000 đồng/tháng.</p>
  </li>
</ul>
```

Các phần tử nội dung bên trong `li` có thể là heading và đoạn văn phù hợp. Chuyển class bố cục từ `div` lên `li` giúp giữ cấu trúc danh sách đơn giản.

Không nên sửa lỗi bằng cách thêm `role="list"` cho `div` bao quanh từng item. Chọn đúng thẻ HTML gốc trước khi cân nhắc ARIA.

### `dl` có quy tắc riêng

Danh sách mô tả `dl` dùng `dt` và `dd` theo nhóm tên–giá trị, và HTML hiện đại cho phép một số cách nhóm bằng `div` trực tiếp khi tuân thủ content model. Vì vậy, **không áp quy tắc “ul phải có li” một cách máy móc cho mọi loại danh sách**.

```html
<dl>
  <dt>Tiền thuê</dt>
  <dd>5.000.000 đồng/tháng</dd>

  <dt>Tiền cọc</dt>
  <dd>5.000.000 đồng</dd>
</dl>
```

Đây là mô hình đơn giản, phù hợp khi chỉ cần diễn đạt vài cặp nhãn–giá trị.

## 17. Bảng dữ liệu: đặt `tr`, `th`, `td` đúng chỗ

Mã sai:

```html
<table>
  <div class="dong">
    <td>Tiền thuê</td>
    <td>5.000.000 đồng</td>
  </div>
</table>
```

`table` không chấp nhận một `div` tùy ý làm wrapper cho ô bảng như vậy. Các `td` cũng cần nằm trong `tr` theo cấu trúc bảng. Parser HTML có những quy tắc đặc biệt khi gặp nội dung đặt sai trong bảng, bao gồm việc chuyển một số nút ra ngoài bảng (*foster parenting*).

Vì vậy, **cây DOM có thể không giống sơ đồ tưởng tượng theo thụt lề HTML**.

### Cấu trúc bảng dữ liệu đơn giản, đúng

```html
<table>
  <caption>Chi phí tham khảo của phòng P201</caption>
  <thead>
    <tr>
      <th scope="col">Khoản phí</th>
      <th scope="col">Mức tiền hoặc tình trạng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Tiền thuê mỗi tháng</th>
      <td>5.000.000 đồng</td>
    </tr>
    <tr>
      <th scope="row">Tiền cọc dự kiến</th>
      <td>5.000.000 đồng</td>
    </tr>
    <tr>
      <th scope="row">Điện và nước</th>
      <td>Tính riêng; cần xác nhận đơn giá</td>
    </tr>
  </tbody>
</table>
```

Điểm đúng:

- `table` chứa cấu trúc bảng thay vì `div` đặt tùy ý.
- `caption` mô tả bảng.
- `thead` có hàng tiêu đề.
- `tbody` có hàng dữ liệu.
- `th scope="col"` là tiêu đề cột, `th scope="row"` là tiêu đề hàng.
- `td` chứa giá trị.

### `tbody` tự sinh không nhất thiết là lỗi

Đây là một đoạn nguồn HTML hợp lệ trong ngữ cảnh thông thường:

```html
<table id="chi-phi">
  <tr>
    <td>Tiền thuê</td>
    <td>5.000.000 đồng</td>
  </tr>
</table>
```

Khi parse HTML, trình duyệt thường tạo một `tbody` ngầm định:

```text
table#chi-phi
└── tbody
    └── tr
        ├── td
        └── td
```

Vì vậy, `table > tr` có thể **không khớp** với DOM được parser tạo. Nhưng việc parser chèn `tbody` ở trường hợp này không đồng nghĩa đoạn nguồn vốn sai. Viết `tbody` tường minh giúp dễ đọc, ổn định hơn cho code và selector.

**Bài học:** phân biệt một sự biến đổi DOM **được quy tắc HTML cho phép** với một lỗi lồng phần tử thật sự như đặt `div` trực tiếp bao quanh `td`.

## 18. Phân tích nguồn khác với kiểm tra DOM đã sửa

Một ví dụ ngắn:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Thử parser HTML</title>
  </head>
  <body>
    <p>Giới thiệu <div>Chi phí</div></p>

    <table id="bang">
      <tr><td>Giá</td><td>5.000.000 đồng</td></tr>
    </table>
  </body>
</html>
```

Khi xem trong **View Source**, ta thấy nguyên cú pháp `p` và `div` bị lồng. Khi mở **Elements**, DOM đã qua phân tích có thể cho thấy `div` tách khỏi `p` và `tbody` xuất hiện trong bảng.

Đừng “sửa” CSS để ép `div` quay vào `p`. Hãy sửa **HTML nguồn** theo content model.

### Cẩn trọng với kết quả của `innerHTML`

JavaScript có thể tạo hoặc thay nội dung DOM bằng:

```js
const host = document.getElementById('noi-dung');

host.innerHTML = '<p>Giới thiệu <div>Chi phí</div></p>';
```

Chuỗi này được phân tích như HTML fragment và có thể tạo cấu trúc khác dự tính. Ngoài lỗi lồng phần tử, nếu chuỗi chứa dữ liệu không tin cậy, việc dùng `innerHTML` còn gây nguy cơ XSS.

Đối với nội dung văn bản:

```js
const paragraph = document.createElement('p');
paragraph.textContent = 'Chi phí phòng P201';
host.append(paragraph);
```

Khi cần tạo cấu trúc phức tạp, dùng API DOM thích hợp hoặc template đã kiểm soát; vẫn phải tuân thủ các quy tắc nội dung của phần tử nơi chèn.

## 19. Kiểm tra HTML bằng validator/checker

Một **HTML checker** giúp phát hiện nhiều lỗi cấu trúc từ mã nguồn:

- ID không duy nhất.
- Thuộc tính không được phép ở phần tử đó.
- Giá trị thuộc tính sai theo quy tắc HTML.
- Thẻ mở/đóng không phù hợp.
- Phần tử đặt sai vị trí trong content model.
- Một số lỗi tham chiếu, cấu trúc bảng hoặc biểu mẫu.

Ví dụ có thể dùng trình kiểm tra HTML tương thích với **WHATWG HTML**, thường được biết đến như **Nu Validator/HTML checker**, hoặc tích hợp công cụ kiểm tra vào quy trình phát triển.

### Quy trình dùng checker

1. Lấy **đúng HTML** muốn kiểm tra, ưu tiên bản đang triển khai hoặc source được server trả.
2. Chạy công cụ kiểm tra trên tệp, URL hoặc nội dung đầu vào theo cách công cụ hỗ trợ.
3. Đọc **thông điệp lỗi cụ thể và số dòng/cột**; không chỉ nhìn số lượng.
4. Sửa **lỗi gốc sớm nhất** có thể làm parser hiểu sai phần còn lại.
5. Chạy lại checker, vì việc sửa một lỗi nesting có thể làm biến mất nhiều lỗi thứ cấp.
6. Kiểm tra lại DOM và thao tác thực tế, đặc biệt các phần tử được JavaScript tạo sau khi tải.

### Thận trọng khi đưa mã lên công cụ trực tuyến

Nếu HTML chứa:

- Dữ liệu khách hàng hoặc email/số điện thoại thật.
- Token phiên hoặc URL nội bộ nhạy cảm.
- Nội dung chưa công bố hoặc dữ liệu của tổ chức.

thì **không tự tải toàn bộ mã lên dịch vụ kiểm tra công khai** mà không được phép. Dùng dữ liệu giả, công cụ có thể chạy nội bộ hoặc quy trình được tổ chức phê duyệt.

### Không đánh đồng validation với accessibility audit

Một đoạn HTML có thể không có lỗi cú pháp nhưng vẫn:

- Có chữ quá nhỏ hoặc tương phản kém.
- Có `alt` vô nghĩa.
- Dùng ngôn ngữ/nội dung gây nhầm lẫn.
- Có phần tử bị CSS ẩn khi người dùng cần đọc.
- Có nút được JavaScript tạo nhưng không có xử lý bàn phím.
- Báo “Đã gửi” trước khi backend xác nhận.

HTML checker là **một lớp kiểm tra**, không thay thử nghiệm với người dùng và công nghệ hỗ trợ.

## 20. Truy tìm lỗi bằng DevTools và Console

### Xem cấu trúc thật

Trong DevTools → Elements:

1. Chọn `main` hoặc form đang có vấn đề.
2. Mở từng mức con để thấy nơi parser đã đặt `p`, `div`, `table` và `tbody`.
3. Quan sát các `id` trùng xuất hiện trên Element nào.
4. Chọn Element và xem **Attributes** hoặc mã HTML đã được phân tích.
5. Xem các Element thay đổi sau khi click một nút tạo thẻ phòng.

Đối chiếu với View Source. Nếu DOM xuất hiện nút do JS, hãy tìm **template hoặc script tạo nút đó** thay vì sửa trực tiếp trong DevTools và coi là đã giải quyết.

### Kiểm tra nhãn và phần tử nhận focus

Giả sử có `<label for="email">`:

```js
const label = document.querySelector('label[for="email"]');

console.log(label?.htmlFor); // "email"
console.log(label?.control); // Element điều khiển gắn với nhãn, nếu có
```

`label.control` có thể giúp kiểm tra điều khiển được liên kết trong DOM thực. Nếu trùng ID, kết quả có thể cho thấy nhãn gắn nhầm.

Kiểm tra điều khiển sau khi focus bằng bàn phím hoặc click nhãn:

```js
console.log(document.activeElement);
```

**Đừng chỉ dùng script để kết luận.** Thử thao tác trực tiếp và quan sát tên truy cập bằng công cụ trợ năng của trình duyệt nếu có.

### Kiểm tra `form` đang quản lý input

```js
const emailInput = document.querySelector('input[name="email"]');

console.log(emailInput?.form);
```

Thuộc tính DOM `input.form` cho biết đối tượng form sở hữu điều khiển trong cấu trúc hiện tại. Điều này hữu ích khi nghi ngờ lỗi **lồng form** hoặc dùng `form="..."` sai.

### Kiểm tra type và trạng thái boolean

```js
const input = document.querySelector('input[name="email"]');

if (input) {
  console.log({
    type: input.type,
    required: input.required,
    disabled: input.disabled,
    name: input.name
  });
}
```

Nếu trong nguồn viết `required="false"`, `input.required` vẫn có thể là `true`. Nếu viết `type="emial"`, `input.type` có thể cho thấy loại điều khiển thực tế đã được áp dụng, chẳng hạn `text`.

### Đừng dùng DOM inspector để “sửa mã nguồn”

Khi sửa thẻ trong DevTools, bạn thay **DOM đang chạy**; file HTML/template ở server không tự đổi. Cần ghi lại sửa đổi vào nguồn được phép, triển khai lại và kiểm chứng.

## 21. Lỗi HTML ảnh hưởng đến CSS và JavaScript như thế nào?

Một số lập trình viên phát hiện CSS sai trước khi biết HTML sai.

### Selector phụ thuộc quan hệ cha–con

CSS:

```css
section > p {
  margin-block: 0.75rem;
}
```

Nếu parser đã tự đóng `p` trước `div`, quan hệ cây thực có thể khác cách nguồn được thụt lề. Một selector `p > .chi-phi` không thể khớp nếu `.chi-phi` không nằm trong `p` theo DOM.

### Script đọc một Element thay vì nhiều

```js
document.getElementById('chi-tiet').textContent =
  'Đã cập nhật';
```

Nếu có nhiều `id="chi-tiet"`, dòng này không cập nhật tất cả phòng. **Sửa ID nguồn** và chọn theo class/attribute phù hợp:

```js
for (const card of document.querySelectorAll('.the-phong')) {
  // Xử lý từng card theo mục tiêu của ứng dụng.
  console.log(card.dataset.roomId);
}
```

### Không nên “vá” bằng selector quá mạnh

Thấy CSS không khớp, một người có thể thêm:

```css
body main section p,
body main div p,
body main article p {
  margin: 0 !important;
}
```

Cách này không sửa lỗi DOM, thậm chí tạo xung đột cascade. Hãy sửa cấu trúc HTML cho đúng trước khi chọn selector ổn định.

### JavaScript tạo thẻ mới phải tạo ID duy nhất

Mẫu dễ lỗi:

```js
function addCard(container, name) {
  const article = document.createElement('article');
  article.id = 'phong';
  article.textContent = name;
  container.append(article);
}
```

Mỗi lần thêm tạo `id="phong"`; ngay cả khi HTML nguồn ban đầu hợp lệ, DOM sau tương tác sẽ bị trùng.

Sửa:

```js
function addCard(container, roomId, name) {
  const article = document.createElement('article');
  article.id = 'phong-' + roomId.toLowerCase();
  article.className = 'the-phong';
  article.dataset.roomId = roomId;
  article.textContent = name;
  container.append(article);
}
```

Trong sản phẩm thật, cần bảo đảm `roomId` đã được xác thực/chuẩn hóa và duy nhất trong tập dữ liệu; không chỉ dựa vào một phép nối chuỗi để bảo đảm không va chạm. Đối với dữ liệu từ nguồn không tin cậy, dùng `textContent` để hiển thị văn bản thay vì đưa trực tiếp vào `innerHTML`.

## 22. Trang HTML minh họa có nhiều lỗi

Đây là **đoạn mã cố ý sai** để luyện đọc; không dùng làm mẫu sản phẩm.

Giả sử dịch vụ thử nghiệm giới thiệu hai phòng P201/P202 và biểu mẫu đăng ký xem phòng.

```html
<!doctype html>
<html lang="vn">
  <head>
    <meta charset="utf-8">
    <title>Thông tin phòng</title>
  </head>
  <body>
    <div class="page">
      <p>
        <h1>Danh sách phòng</h1>
      </p>

      <ul>
        <div class="the-phong">
          <li id="phong">Phòng P201</li>
        </div>
        <div class="the-phong">
          <li id="phong">Phòng P202</li>
        </div>
      </ul>

      <a src="/dieu-khoan">Đọc điều khoản thuê</a>

      <form action="/tim-phong" method="get">
        <input name="q" placeholder="Từ khóa">

        <form action="/yeu-cau-xem-phong" method="post">
          <label for="lien-he">Họ tên</label>
          <input id="lien-he" name="ho_ten">

          <label for="lien-he">Email</label>
          <input id="lien-he" name="email" type="emial"
                 required="false">

          <button type="button" onclick="guiYeuCau()">
            Gửi yêu cầu
          </button>
        </form>

        <button>Tìm phòng</button>
      </form>

      <table>
        <div class="dong">
          <td>Tiền cọc</td>
          <td>5.000.000 đồng</td>
        </div>
      </table>

      <button disabled="false">Xem lịch</button>

      <img src="/media/p201.jpg">
    </div>
  </body>
</html>
```

### Bảng phân tích từng lỗi

| Vị trí | Lỗi hoặc rủi ro | Tác động có thể xảy ra |
| --- | --- | --- |
| `lang="vn"` | Giá trị mã ngôn ngữ không đúng cho tiếng Việt. | Công nghệ hỗ trợ có thể không xử lý ngôn ngữ như dự định. |
| `p` chứa `h1` | Không đúng content model. | Parser tự kết thúc `p`, DOM khác dự đoán. |
| `ul > div > li` | `li` không là con trực tiếp của danh sách. | Ngữ nghĩa danh sách không theo cấu trúc đúng. |
| Hai `id="phong"` | ID trùng. | Fragment, CSS, JS và tham chiếu thiếu duy nhất. |
| `a src` | Sai thuộc tính cho URL điều hướng. | Không có link `href` đúng. |
| `input` chỉ có placeholder | Không có nhãn ổn định cho từ khóa. | Tên truy cập không rõ. |
| `form` lồng nhau | Content model sai. | Form owner và submit có thể khác dự kiến. |
| Hai `for="lien-he"` cùng ID | Nhãn có thể nối sai. | Focus và tên trường không đúng. |
| `type="emial"` | Sai loại input. | Không có hành vi email như dự định. |
| `required="false"` | Boolean attr vẫn bật. | Người dùng tưởng không bắt buộc nhưng browser yêu cầu. |
| `type="button"` để gửi | Không submit HTML gốc. | JavaScript lỗi thì không gửi. |
| `table > div > td` | Cấu trúc bảng sai. | Parser có thể chuyển nút, bảng khó đọc. |
| `disabled="false"` | Vẫn vô hiệu nút. | Nút “Xem lịch” không bấm được. |
| `img` thiếu `alt` | Không mô tả mục đích ảnh. | Người dùng không thấy ảnh có thể thiếu thông tin. |

Hãy **sửa nguồn**, không chỉ đặt một CSS selector bao phủ toàn bộ trang.

## 23. Ví dụ hoàn chỉnh đã sửa: hai phòng, bảng phí và hai form độc lập

Mẫu sau minh họa một trang HTML có cấu trúc đúng, ID duy nhất, các trường có nhãn và không phụ thuộc JavaScript cho hành động cơ bản.

Các giá trị là **dữ liệu giả định của bài học**:

- Phòng P201: giá tham khảo 5.000.000 đồng/tháng.
- Phòng P202: giá tham khảo 6.000.000 đồng/tháng.
- Tiền cọc P201: 5.000.000 đồng.
- Điện/nước: tính riêng, cần xác nhận đơn giá.
- URL như `/phong/P201`, `/tim-phong`, `/yeu-cau-xem-phong` chỉ là đường dẫn minh họa; phải có server thật khi triển khai.

### HTML/CSS hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Danh sách phòng và đăng ký xem phòng</title>

    <style>
      *,
      *::before,
      *::after {
        box-sizing: border-box;
      }

      body {
        max-width: 52rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.55 system-ui, sans-serif;
      }

      a {
        color: #18587f;
      }

      :focus-visible {
        outline: 3px solid #145f87;
        outline-offset: 3px;
      }

      .the-phong {
        margin-block: 1rem;
        padding: 1rem;
        border: 1px solid #8798a6;
      }

      .nhom-truong {
        margin-block: 1rem;
      }

      .nhom-truong label,
      .nhom-truong input {
        display: block;
      }

      input,
      button {
        font: inherit;
        max-width: 100%;
      }

      input {
        padding: 0.5rem;
      }

      table {
        width: 100%;
        border-collapse: collapse;
      }

      th,
      td {
        padding: 0.6rem;
        border: 1px solid #8c9eaa;
        text-align: start;
        vertical-align: top;
      }

      @media (max-width: 38rem) {
        body {
          padding: 0.75rem;
        }
      }
    </style>
  </head>

  <body>
    <header>
      <p>Danh sách phòng — ví dụ HTML chuẩn ngữ nghĩa</p>
      <nav aria-label="Chính">
        <a href="/tim-phong">Tìm phòng</a>
        <a href="/dieu-khoan">Đọc điều khoản thuê</a>
      </nav>
    </header>

    <main>
      <h1>Danh sách phòng minh họa</h1>

      <p>
        Các giá trị dưới đây chỉ dùng để thực hành
        kiểm tra cấu trúc HTML, không phải báo giá thật.
      </p>

      <section aria-labelledby="tieu-de-danh-sach">
        <h2 id="tieu-de-danh-sach">Phòng đang được giới thiệu</h2>

        <ul>
          <li
            id="phong-p201"
            class="the-phong"
            data-room-id="P201"
          >
            <h3>Phòng P201</h3>
            <p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
            <a href="/phong/P201">Xem thông tin phòng P201</a>
          </li>

          <li
            id="phong-p202"
            class="the-phong"
            data-room-id="P202"
          >
            <h3>Phòng P202</h3>
            <p>Giá tham khảo: 6.000.000 đồng/tháng.</p>
            <a href="/phong/P202">Xem thông tin phòng P202</a>
          </li>
        </ul>
      </section>

      <section aria-labelledby="tieu-de-chi-phi">
        <h2 id="tieu-de-chi-phi">Chi phí tham khảo phòng P201</h2>

        <table>
          <caption>Khoản phí và mức tiền phòng P201</caption>
          <thead>
            <tr>
              <th scope="col">Khoản phí</th>
              <th scope="col">Mức tiền hoặc tình trạng</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Tiền thuê mỗi tháng</th>
              <td>5.000.000 đồng</td>
            </tr>
            <tr>
              <th scope="row">Tiền cọc dự kiến</th>
              <td>5.000.000 đồng</td>
            </tr>
            <tr>
              <th scope="row">Điện và nước</th>
              <td>Tính riêng; cần xác nhận đơn giá</td>
            </tr>
          </tbody>
        </table>

        <p>
          Đọc
          <a href="/dieu-khoan">
            điều khoản hoàn cọc và các khoản phí khác
          </a>
          trước khi quyết định thuê.
        </p>
      </section>

      <section aria-labelledby="tieu-de-tim">
        <h2 id="tieu-de-tim">Tìm phòng khác</h2>

        <form action="/tim-phong" method="get" role="search">
          <div class="nhom-truong">
            <label for="tu-khoa">Từ khóa tìm phòng</label>
            <input
              id="tu-khoa"
              name="q"
              type="search"
            >
          </div>

          <button type="submit">Tìm phòng</button>
        </form>
      </section>

      <section aria-labelledby="tieu-de-lien-he">
        <h2 id="tieu-de-lien-he">Đăng ký xem phòng P201</h2>

        <p>
          Gửi yêu cầu không có nghĩa lịch đã được xác nhận.
          Hệ thống thật cần kiểm tra lịch trước khi tiếp nhận.
        </p>

        <form action="/yeu-cau-xem-phong" method="post">
          <!-- Backend cần tạo token CSRF và kiểm tra dữ liệu. -->
          <input
            type="hidden"
            name="phong_id"
            value="P201"
          >

          <div class="nhom-truong">
            <label for="ho-ten">Họ tên (bắt buộc)</label>
            <input
              id="ho-ten"
              name="ho_ten"
              type="text"
              autocomplete="name"
              required
            >
          </div>

          <div class="nhom-truong">
            <label for="email">Email (bắt buộc)</label>
            <input
              id="email"
              name="email"
              type="email"
              autocomplete="email"
              required
            >
          </div>

          <button type="submit">
            Gửi yêu cầu xem phòng P201
          </button>
        </form>
      </section>

      <section aria-labelledby="tieu-de-goi-y">
        <h2 id="tieu-de-goi-y">Gợi ý bổ sung</h2>

        <details>
          <summary>Mẹo kiểm tra phòng khi đến xem</summary>
          <p>
            Kiểm tra khóa cửa, nguồn nước và các thiết bị
            khi được phép; xác nhận cách tính điện và nước.
          </p>
        </details>
      </section>
    </main>

    <footer>
      <p>Ví dụ minh họa kiểm tra và gỡ lỗi HTML.</p>
    </footer>
  </body>
</html>
```

### Vì sao ví dụ đã sửa đúng trọng tâm?

1. `lang="vi"` chỉ ngôn ngữ chính của trang.
2. `h1` không nằm trong `p`; heading và đoạn văn được sắp đúng thứ tự.
3. Hai `li` là con trực tiếp của `ul`; class đặt trên `li`.
4. `id="phong-p201"` và `id="phong-p202"` khác nhau.
5. Liên kết có `href`, văn bản link nêu rõ đích.
6. Hai `form` **không lồng nhau**: GET tìm kiếm và POST gửi yêu cầu tách biệt.
7. Nhãn `label for` trỏ tới ID duy nhất; trường có `name` để gửi dữ liệu.
8. `type="email"` và `required` dùng đúng, không có `required="false"`.
9. Bảng chi phí có `caption`, `thead`, `tbody`, `tr`, `th scope` và `td` đúng vai trò.
10. Không có nút vô hiệu vì `disabled="false"` hoặc nút phụ ngầm submit.
11. `details`/`summary` cung cấp tương tác HTML gốc cho gợi ý bổ sung.
12. Giá, cọc, điều khoản, liên kết và form đều **nằm trong HTML**, không chờ script dựng trang.

### Điều ví dụ không tự giải quyết

- Những URL minh họa phải được máy chủ cung cấp nếu muốn điều hướng/gửi thành công.
- Backend cần kiểm tra dữ liệu, phân quyền, CSRF khi phù hợp và trạng thái lịch thực tế; không được tin `phong_id` chỉ vì nó nằm trong hidden input.
- Các khoản tiền chỉ để học; không dùng làm căn cứ giao dịch.
- Bố cục CSS và HTML validator không tự kiểm tra tương phản màu, zoom hoặc hiệu quả của hướng dẫn sử dụng; vẫn phải kiểm thử accessibility.

## 24. Kiểm thử lại sau khi sửa

Đừng dừng tại “file đã lưu” hoặc “validator báo hết lỗi”.

### A. Kiểm tra cấu trúc

1. Chạy HTML checker trên **bản đã sửa**.
2. Kiểm tra không còn cảnh báo ID trùng hoặc các lỗi content model liên quan.
3. Mở DevTools → Elements, xem `ul` có hai `li` trực tiếp.
4. Kiểm tra `table` chứa `thead` và `tbody`, ô bên trong hàng `tr`.
5. Kiểm tra không có `form` lồng; mỗi nút gửi thuộc form phù hợp.

### B. Kiểm tra fragment, nhãn, ARIA

1. Click từng nhãn “Họ tên”, “Email”: focus đi đến đúng input.
2. Kiểm tra `document.getElementById('email')` và `querySelectorAll('[id="email"]').length`.
3. Kiểm tra mỗi `section aria-labelledby` trỏ tới một heading tồn tại.
4. Thử `href="#..."` nếu trang có điều hướng nội bộ; fragment phải có đích duy nhất.
5. Với vùng lỗi form, kiểm tra `aria-describedby` có ID đúng và thông báo tương ứng.

### C. Kiểm tra hành động

1. Submit tìm kiếm: trình duyệt gửi GET tới endpoint tìm kiếm nếu server có thật.
2. Submit yêu cầu: trình duyệt gửi POST và không phụ thuộc `onclick`.
3. Để trống trường bắt buộc hoặc nhập email sai: trình duyệt có thể hỗ trợ cảnh báo; server vẫn phải xác thực request trực tiếp.
4. Không cho rằng nhấn Gửi = đã giữ lịch; cần phản hồi backend xác nhận.
5. Dùng Tab/Shift+Tab, Enter/Space: link và button cần hoạt động theo ý nghĩa HTML.

### D. Kiểm tra khả năng chịu lỗi

| Điều kiện | Kết quả tối thiểu mong đợi |
| --- | --- |
| JavaScript bị tắt | Link, HTML form, heading, giá/cọc vẫn có nghĩa. |
| CSS bị tắt | Thứ tự đọc, danh sách, bảng và nhãn còn rõ. |
| Ảnh không tải | Nội dung quan trọng không phụ thuộc ảnh; alt đúng nếu có ảnh nội dung. |
| URL điều khoản trả 404 | Đây là lỗi tài nguyên cần sửa; validator HTML không tự bảo đảm link sống. |
| POST bị mạng ngắt | Không báo thành công sai; server cần hỗ trợ trạng thái/khôi phục hợp lý. |
| Trang được JS thêm phòng | Kiểm tra lại ID duy nhất **sau** khi thêm. |
| Màn hình nhỏ hoặc zoom lớn | Bảng và các trường có thể đọc/thao tác, không bị cắt nội dung thiết yếu. |
| Trình đọc màn hình | Heading, bảng dữ liệu và tên nhãn/liên kết có nghĩa. |

### E. Kiểm tra ở đâu?

- **Checker**: lỗi cấu trúc/thuộc tính từ nguồn.
- **Elements**: cây DOM sau parser/JS.
- **Console**: kiểm tra ID trùng, liên kết giữa label và input, `form` của điều khiển.
- **Network**: tài nguyên/endpoint/URL có hoạt động không.
- **Accessibility panel hoặc trình đọc màn hình**: tên truy cập, cấu trúc heading, bảng, điều khiển.
- **Thiết bị và người dùng thực**: lỗi tương tác mà công cụ tự động có thể bỏ sót.

## 25. Những lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai hoặc rủi ro? | Cách sửa |
| --- | --- | --- |
| “Trang vẫn hiện nên HTML đúng.” | Parser có thể tự sửa cấu trúc. | Chạy checker và xem DOM. |
| “Validator pass nên trang đã tiếp cận được.” | Checker không đánh giá đầy đủ hành vi và ngữ nghĩa. | Thử bàn phím, screen reader, môi trường lỗi. |
| Đặt cùng ID cho tất cả thẻ phòng. | Link fragment/ARIA/JS thiếu duy nhất. | ID riêng cho từng mục, class cho phần chung. |
| Dùng `getElementById()` để “lấy nhiều phần tử”. | API trả một Element hoặc null. | Dùng `querySelectorAll()` với class/data-* phù hợp. |
| Cho rằng `name` trùng luôn sai. | Radio/checkbox có thể dùng chung name hợp lệ. | Chỉ yêu cầu ID duy nhất; name theo nghiệp vụ form. |
| Dùng `for` trỏ tới ID thiếu hoặc trùng. | Nhãn có thể focus sai hoặc không gắn. | Mỗi label trỏ đúng một điều khiển có ID duy nhất. |
| `aria-describedby` trỏ hai mô tả cùng ID. | Mô tả có thể không đúng hoặc thiếu. | ID duy nhất, liệt kê các ID riêng bằng khoảng trắng. |
| Nghĩ CSS `#id` chỉ khớp đúng một Element trong DOM sai. | CSS không tự sửa lỗi ID trùng. | Sửa HTML, dùng class nếu cần chọn nhóm. |
| Viết ID chứa khoảng trắng. | Giá trị ID không đáp ứng yêu cầu HTML. | Dùng dạng đơn giản như `chi-phi-p201`. |
| Bắt mọi ID bắt đầu bằng chữ cái. | Không phải yêu cầu chung của HTML hiện đại. | Chọn ID dễ dùng, escape selector khi cần. |
| `<a src="...">` hoặc `<img href="...">`. | Nhầm vai trò thuộc tính URL. | `a href`, `img src`. |
| `type="emial"`. | Loại input sai; không có kiểm tra email như dự kiến. | `type="email"`. |
| `required="false"` hoặc `disabled="false"`. | Boolean attr vẫn bật do có mặt. | Xóa attr khi muốn false; dùng DOM property phù hợp. |
| `aria-expanded="false"` rồi nghĩ panel tự đóng. | ARIA chỉ công bố trạng thái, không thay hành vi. | Đồng bộ UI thực và ARIA; dùng `details` nếu phù hợp. |
| Dùng `placeholder` thay label. | Thiếu tên trường rõ ràng. | `label` kết nối `for`/`id`. |
| Dùng `alt="image"` cho mọi ảnh. | Không mô tả mục đích ảnh. | Alt đúng theo ngữ cảnh, `alt=""` cho trang trí. |
| `p` chứa `div` hoặc `h2`. | Parser có thể tự đóng `p`. | Dùng `div`/`section` làm container; heading/paragraph là con hợp lệ. |
| `a` lồng `a` hoặc `button` lồng `button`. | Vi phạm content model, gây khó dùng. | Tách các điều khiển thành anh em. |
| `button` nằm trong `a href`. | Lồng tương tác sai. | Dùng một link thật cho điều hướng. |
| Form tìm kiếm chứa form đăng ký. | Lồng form không hợp lệ, form owner khó dự đoán. | Tách thành hai form độc lập. |
| `ul > div > li`. | Cấu trúc danh sách không đúng. | `ul > li`, đặt wrapper bên trong `li` nếu cần. |
| `table > div > td`. | Cấu trúc bảng sai; parser có thể di chuyển nút. | `table > tbody > tr > td/th` phù hợp. |
| Coi `tbody` tự sinh là lỗi chắc chắn. | Parser có thể bổ sung hợp lệ. | Phân biệt tự bổ sung chuẩn và nội dung sai thật. |
| Nút phụ trong form không khai báo `type`. | Có thể vô tình submit. | `type="button"` cho nút phụ, `submit` cho gửi. |
| Sửa DOM trong DevTools và nghĩ đã sửa server. | Chỉ thay trạng thái tab hiện tại. | Sửa nguồn, render/triển khai lại và thử. |
| Chỉ kiểm tra HTML nguồn trước khi JS thêm nội dung. | ID trùng động không có trong source ban đầu. | Kiểm tra DOM sau tương tác. |
| Dùng `innerHTML` với dữ liệu người dùng để “sửa nhanh”. | Có nguy cơ XSS và parser sửa cấu trúc. | Tạo Element đúng, dùng `textContent` cho văn bản. |
| Chạy validator bằng dữ liệu khách hàng thật trên dịch vụ không được phép. | Rủi ro lộ dữ liệu. | Dùng dữ liệu giả và công cụ được phê duyệt. |

## 26. Bài thực hành: chẩn đoán lỗi của trang P305

### Bối cảnh

Một trang học tập giả định giới thiệu **hai phòng P305 và P306**:

- Phòng P305: giá tham khảo **6.000.000 đồng/tháng**, tiền cọc **6.000.000 đồng**.
- Phòng P306: giá tham khảo **6.500.000 đồng/tháng**, tiền cọc **6.500.000 đồng**.
- Điện/nước của cả hai: **tính riêng, cần xác nhận đơn giá**.
- Hai đường dẫn chi tiết: `/phong/P305` và `/phong/P306`.
- Form tìm phòng: GET `/tim-phong` với trường `q`.
- Form đăng ký xem phòng P305: POST `/yeu-cau-xem-phong` với `phong_id=P305`, họ tên và email bắt buộc.

Đây là dữ kiện giả định. Các đường dẫn chỉ hoạt động nếu có máy chủ phục vụ tương ứng.

### Mã lỗi cần sửa

```html
<!doctype html>
<html lang="vn">
  <head>
    <meta charset="utf-8">
    <title>Danh sách phòng</title>
  </head>
  <body>
    <p><h1>Danh sách phòng P305/P306</h1></p>

    <ul>
      <div>
        <li id="phong">
          <a src="/phong/P305">Phòng P305</a>
        </li>
      </div>
      <div>
        <li id="phong">
          <a src="/phong/P306">Phòng P306</a>
        </li>
      </div>
    </ul>

    <table>
      <div>
        <tr><td>Phí P305</td><td>6.000.000 đồng</td></tr>
      </div>
    </table>

    <form action="/tim-phong" method="get">
      <input name="q" placeholder="Tìm phòng">

      <form action="/yeu-cau-xem-phong" method="post">
        <input name="phong_id" value="P305" type="hidden">

        <label for="contact">Họ tên</label>
        <input id="contact" name="ho_ten" required="false">

        <label for="contact">Email</label>
        <input id="contact" name="email" type="emial">

        <button type="button" onclick="send()">Gửi yêu cầu</button>
      </form>
      <button>Tìm phòng</button>
    </form>
  </body>
</html>
```

### Yêu cầu

1. Liệt kê ít nhất **10 lỗi/rủi ro** và phân loại thành **ID trùng**, **thuộc tính sai**, **phần tử lồng sai** hoặc **hành vi/ngữ nghĩa không đúng**.
2. Sửa `lang` cho tiếng Việt và cấu trúc heading.
3. Giữ hai `li` là con trực tiếp của `ul`, mỗi phòng có ID duy nhất.
4. Sửa `a src` thành `a href` và tên link có nghĩa.
5. Tạo bảng chi phí có `caption`, `thead`, `tbody`, `th scope`, `td`; không dùng `div` trực tiếp trong bảng.
6. Tách form tìm kiếm và form đăng ký thành hai form độc lập; GET cho tìm kiếm, POST cho yêu cầu.
7. Thêm nhãn cho từ khóa và sửa cặp `label for`/`input id` cho họ tên và email.
8. Dùng `type="email"`, `required` đúng; không viết `required="false"` để tắt required.
9. Sửa nút gửi thành `type="submit"`. Không bắt buộc JavaScript để submit cơ bản.
10. Mô tả cách xác minh HTML đã sửa bằng checker, DevTools, bàn phím và môi trường tắt JavaScript.
11. Giải thích vì sao **không nên báo “đã giữ chỗ”** chỉ vì browser gửi form thành công.
12. Nếu một script tạo thêm thẻ phòng sau khi tải, nêu cách kiểm tra ID trùng **trong DOM đã thay đổi**.

### Đáp án gợi ý: HTML sửa đúng cấu trúc

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P305 và P306</title>
  </head>

  <body>
    <main>
      <h1>Danh sách phòng P305/P306</h1>

      <p>
        Các khoản phí chỉ là dữ liệu minh họa.
        Hãy xác nhận điều kiện thật trước khi thuê.
      </p>

      <section aria-labelledby="tieu-de-danh-sach">
        <h2 id="tieu-de-danh-sach">Phòng đang giới thiệu</h2>

        <ul>
          <li id="phong-p305">
            <h3>Phòng P305</h3>
            <p>Giá tham khảo: 6.000.000 đồng/tháng.</p>
            <a href="/phong/P305">Xem chi tiết phòng P305</a>
          </li>

          <li id="phong-p306">
            <h3>Phòng P306</h3>
            <p>Giá tham khảo: 6.500.000 đồng/tháng.</p>
            <a href="/phong/P306">Xem chi tiết phòng P306</a>
          </li>
        </ul>
      </section>

      <section aria-labelledby="tieu-de-phi">
        <h2 id="tieu-de-phi">Các khoản phí tham khảo</h2>

        <table>
          <caption>Chi phí của phòng P305 và P306</caption>

          <thead>
            <tr>
              <th scope="col">Khoản phí</th>
              <th scope="col">Phòng P305</th>
              <th scope="col">Phòng P306</th>
            </tr>
          </thead>

          <tbody>
            <tr>
              <th scope="row">Tiền thuê mỗi tháng</th>
              <td>6.000.000 đồng</td>
              <td>6.500.000 đồng</td>
            </tr>

            <tr>
              <th scope="row">Tiền cọc dự kiến</th>
              <td>6.000.000 đồng</td>
              <td>6.500.000 đồng</td>
            </tr>

            <tr>
              <th scope="row">Điện và nước</th>
              <td>Tính riêng; cần xác nhận đơn giá</td>
              <td>Tính riêng; cần xác nhận đơn giá</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section aria-labelledby="tieu-de-tim">
        <h2 id="tieu-de-tim">Tìm phòng</h2>

        <form action="/tim-phong" method="get" role="search">
          <label for="tu-khoa">Từ khóa tìm phòng</label>
          <input id="tu-khoa" name="q" type="search">

          <button type="submit">Tìm phòng</button>
        </form>
      </section>

      <section aria-labelledby="tieu-de-dang-ky">
        <h2 id="tieu-de-dang-ky">Đăng ký xem phòng P305</h2>

        <p>
          Gửi yêu cầu chưa đồng nghĩa lịch đã được
          xác nhận hoặc phòng đã được giữ chỗ.
        </p>

        <form action="/yeu-cau-xem-phong" method="post">
          <input type="hidden" name="phong_id" value="P305">

          <p>
            <label for="ho-ten">Họ tên (bắt buộc)</label>
            <input
              id="ho-ten"
              name="ho_ten"
              type="text"
              autocomplete="name"
              required
            >
          </p>

          <p>
            <label for="email">Email (bắt buộc)</label>
            <input
              id="email"
              name="email"
              type="email"
              autocomplete="email"
              required
            >
          </p>

          <button type="submit">Gửi yêu cầu xem phòng P305</button>
        </form>
      </section>
    </main>
  </body>
</html>
```

### Đáp án gợi ý: danh sách lỗi

| Nhóm | Lỗi từ mã cũ | Cách khắc phục |
| --- | --- | --- |
| Thuộc tính | `lang="vn"` thay vì `"vi"`. | Dùng `lang="vi"`. |
| Lồng | `p` chứa `h1`. | Đặt `h1` độc lập trong `main`. |
| Lồng | `ul > div > li`. | `ul > li`. |
| ID | Hai phần tử cùng `id="phong"`. | `phong-p305`, `phong-p306`. |
| Thuộc tính | `a src`. | `a href`. |
| Lồng | `table > div > tr`. | `table > tbody > tr` hợp lệ. |
| Ngữ nghĩa | Bảng dữ liệu không có caption/header. | Thêm `caption` và `th scope`. |
| Ngữ nghĩa | Input tìm kiếm không có label. | `label for="tu-khoa"` và ID duy nhất. |
| Lồng | `form` tìm kiếm chứa `form` yêu cầu. | Hai form độc lập. |
| ID/label | Hai input cùng `id="contact"`. | ID riêng cho `ho-ten` và `email`. |
| Thuộc tính | `required="false"`. | Bỏ nếu không bắt buộc; dùng `required` nếu bắt buộc. |
| Thuộc tính | `type="emial"`. | `type="email"`. |
| Hành vi | Nút gửi là `type="button"` gọi script. | `type="submit"`, có endpoint POST thật. |
| Hành vi | Không phân biệt gửi yêu cầu với giữ lịch. | Server xác nhận kết quả thật, thông báo rõ. |

Trong ví dụ sửa, cả tên và email đều là trường bắt buộc theo yêu cầu đề bài. Vì vậy, `required` được khai báo **có mặt**; không dùng chuỗi `"true"` hay `"false"` để điều khiển thuộc tính.

### Kiểm tra nhanh trong Console sau khi sửa

```js
// Mỗi phòng có ID khác nhau.
console.log(document.querySelectorAll('#phong-p305').length); // 1
console.log(document.querySelectorAll('#phong-p306').length); // 1

// Mỗi nhãn trỏ đúng input.
console.log(document.querySelector('label[for="email"]').control.id);
// "email"

// Không có form lồng.
console.log(document.querySelectorAll('form').length); // 2

// Bảng thực sự có caption và các ô tiêu đề.
console.log(document.querySelectorAll('table caption').length); // 1
console.log(document.querySelectorAll('th[scope="col"]').length); // 3
console.log(document.querySelectorAll('th[scope="row"]').length); // 3
```

Các kết quả ví dụ áp dụng cho tài liệu đã sửa ở trên, trước khi thêm script hoặc nội dung khác. Các truy vấn Console là **kiểm tra bổ sung**, không thay HTML checker hay kiểm thử thực tế.

### Tự kiểm chứng

1. Chạy HTML checker với mã đã sửa, xem thông báo về ID, thuộc tính và content model.
2. Trong DevTools, kiểm tra `ul` có hai `li` trực tiếp, `table` có `thead`/`tbody`.
3. Trong Console, chạy đoạn phát hiện trùng ID ở mục 7, xác nhận không có cặp ID lặp trong phạm vi kiểm tra.
4. Click vào label “Họ tên”, “Email” và xem focus đi đến đúng ô.
5. Dùng bàn phím Tab đến link phòng P305/P306, form tìm kiếm và form đăng ký.
6. Để trống trường bắt buộc, thử email sai rồi submit; browser hỗ trợ phản hồi, backend vẫn phải kiểm tra.
7. Tắt JavaScript: liên kết và form vẫn có đường thao tác HTML gốc nếu các endpoint tồn tại.
8. Tắt CSS: thứ tự heading, danh sách, bảng và nhãn vẫn hiểu được.
9. Kiểm tra trong Network các URL `/phong/P305`, `/phong/P306`, `/tim-phong`, `/yeu-cau-xem-phong` ở môi trường có server thử nghiệm.
10. Thử zoom hoặc màn hình hẹp: bảng không được làm mất khả năng đọc dữ liệu cốt lõi.
11. Với trình đọc màn hình nếu có, duyệt heading, bảng và các trường để xác nhận tên truy cập phù hợp.
12. Nếu một script sau đó tạo card P307, **chạy lại kiểm tra ID trùng** trên DOM mới và đảm bảo không tái sử dụng `phong-p305`.

## 27. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `document.getElementById('email')` trả về một Element không chứng minh `id="email"` là duy nhất?

**Gợi ý:** API này trả về **một** phần tử phù hợp. Cần kiểm tra có bao nhiêu Element mang cùng ID trong phạm vi cần duy nhất và sửa tại nguồn.

**Câu 2.** Hai radio cùng `name="khung_gio"` nhưng ID khác nhau có sai không?

**Gợi ý:** Không. Chung `name` là cơ chế nhóm radio; các ID vẫn phải duy nhất để nhãn trỏ đúng.

**Câu 3.** `<button disabled="false">` đang bật hay tắt?

**Gợi ý:** Bị vô hiệu hóa. `disabled` là boolean HTML attribute; chuỗi `"false"` không làm nó biến mất.

**Câu 4.** Tại sao CSS `display:block` không sửa được `<p><div>...`?

**Gợi ý:** CSS thay cách trình bày, còn parser HTML áp quy tắc content model và có thể tự đóng `p` trước `div`.

**Câu 5.** Khi source viết `table > tr`, DevTools hiển thị `table > tbody > tr`. Có thể kết luận source sai không?

**Gợi ý:** Không. Parser HTML có thể tạo `tbody` ngầm định hợp lệ. Phải phân biệt bổ sung chuẩn với lỗi như `table > div > td`.

**Câu 6.** Một form gửi POST dùng `button type="button" onclick="send()"`. Vì sao chỉ sửa CSS sẽ không làm form dùng được khi JavaScript bị lỗi?

**Gợi ý:** Đây là vấn đề **hành vi HTML**, không phải bố cục. Cần nút `type="submit"` và `form action/method` có endpoint thật.

**Câu 7.** HTML checker báo không còn lỗi. Có thể kết luận link đến điều khoản hoạt động và tên nút đủ rõ chưa?

**Gợi ý:** Chưa. Cần kiểm tra HTTP/Network, điều hướng thực, văn bản link và khả năng thao tác bằng bàn phím/trình đọc màn hình.

**Câu 8.** Bảng khoản phí được gắn `role="presentation"`. Đây là lỗi gì?

**Gợi ý:** Lỗi **ngữ nghĩa** nếu bảng diễn đạt quan hệ hàng/cột thực. Nên bỏ presentation role, dùng `caption` và `th scope`.

## Ghi nhớ

- **Trình duyệt hiển thị được không có nghĩa HTML hợp lệ.** Bộ phân tích có thể tự đóng thẻ, thêm `tbody` hoặc điều chỉnh DOM. Hãy so sánh source với DOM thật.
- **`id` phải duy nhất** trong phạm vi tài liệu/cây tương ứng. Dùng `class` khi muốn chọn nhiều phần tử; `name` có thể lặp hợp lệ ở nhóm radio.
- ID trùng ảnh hưởng **fragment URL, `label for`, ARIA, CSS và JavaScript**. Đừng dùng `getElementById()` như bằng chứng duy nhất để khẳng định không trùng.
- **Thuộc tính đúng tên, đúng phần tử, đúng giá trị và đúng ý nghĩa.** `a href` khác `img src`; `type="email"` khác `"emial"`; `placeholder` không thay `label`.
- Boolean HTML attributes như `disabled` và `required` **đang bật khi có mặt**, kể cả khi giá trị được ghi `"false"`. Không nhầm với thuộc tính ARIA có giá trị trạng thái chuỗi.
- **Lồng phần tử theo content model**, không theo hình dáng trên màn hình: `p` không chứa `div`/heading; `a` không lồng link hoặc button; `form` không lồng form; `ul` có `li` trực tiếp; ô `td`/`th` thuộc hàng `tr`.
- HTML checker giúp tìm lỗi nguồn; DevTools giúp quan sát **DOM hiện tại**; Console giúp kiểm tra tham chiếu/ID và Network giúp tìm URL lỗi. Không công cụ nào thay hoàn toàn kiểm thử người dùng.
- **Sửa lỗi ở HTML/template tạo ra nó**, rồi chạy lại checker, xem cây DOM và thử thao tác bằng bàn phím, không có CSS/JS. Khi JavaScript tạo thêm nút, phải kiểm tra lại DOM sau tương tác.
- Mục đích cuối cùng là **HTML đúng ngữ nghĩa, dễ tiếp cận và bền vững**: thông tin phòng, giá, điều khoản, liên kết và biểu mẫu phải còn sử dụng được khi tải chậm hoặc một tài nguyên phụ gặp lỗi.
