# Tùy biến `select` bằng `selectedcontent` và kiểm tra giá trị gửi ở chế độ mặc định

Một biểu mẫu tìm bài học HTML thường có menu chọn chủ đề. Người dùng muốn thấy **tên chủ đề dễ đọc**, đôi khi kèm biểu tượng và dòng mô tả. Máy chủ lại cần nhận một **mã ổn định** như `html`, `css` hoặc `forms`. Nếu giao diện được tùy biến, điều quan trọng là giá trị gửi đi vẫn chính xác, kể cả khi trình duyệt không hỗ trợ tính năng mới hoặc CSS và JavaScript chưa tải.

HTML hiện có cơ chế **customizable select**: giữ phần tử `<select>` quen thuộc, cho phép dùng `<button>` và `<selectedcontent>` để trình bày lựa chọn hiện tại, kết hợp CSS `appearance: base-select` để tùy biến giao diện.

Ví dụ cấu trúc cơ bản:

```html
<form action="/tai-lieu" method="get">
  <label for="chu-de">Chủ đề</label>

  <select id="chu-de" name="chuDe" class="lua-chon">
    <button>
      <selectedcontent></selectedcontent>
    </button>

    <option value="html" selected>HTML</option>
    <option value="css">CSS</option>
    <option value="forms">Biểu mẫu</option>
  </select>

  <button type="submit">Xem tài liệu</button>
</form>
```

Nếu người dùng chưa đổi lựa chọn và gửi biểu mẫu, dữ liệu dự kiến là `chuDe=html`; khi dùng GET, URL đích điển hình là `/tai-lieu?chuDe=html`. **Nội dung hiển thị trong `<selectedcontent>` không phải là nguồn quyết định giá trị gửi.** Giá trị đến từ `<option>` được chọn thông qua cơ chế vốn có của `<select>`.

Bài thuộc chương **Điều khiển biểu mẫu** của mô-đun **WEB_HTML**. Trọng tâm là ngữ nghĩa, tính dễ tiếp cận, cách trình duyệt tạo DOM và giữ biểu mẫu dùng được khi tải chậm hoặc một tính năng tùy biến không có sẵn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao dùng `<select>` gốc vẫn có lợi khi cần tùy biến giao diện.
2. Viết đúng vị trí `<button><selectedcontent></selectedcontent></button>` và danh sách `<option>`.
3. Áp dụng `appearance: base-select` cho `select` và `::picker(select)` khi trình duyệt hỗ trợ.
4. Phân biệt **nội dung được sao chép để hiển thị** với **giá trị biểu mẫu thực sự được gửi**.
5. Xác định giá trị được gửi khi trang vừa tải, khi đổi lựa chọn và khi người dùng reset.
6. Dùng `new FormData(form)`, `select.value`, `selectedIndex` và DevTools để kiểm tra mà không phải gửi dữ liệu thật.
7. Giữ giao diện hoạt động theo kiểu `select` mặc định trong trình duyệt chưa hỗ trợ customizable select.
8. Xử lý lựa chọn rỗng, `required`, `disabled` và trường hợp thiếu `name`.
9. Tránh lỗi về cây DOM được sao chép, `id` trùng, các phần tử tương tác trong `option` và cập nhật dữ liệu động.
10. Hoàn thành ví dụ form GET có nội dung tùy biến và thử nghiệm khả năng tiếp cận bằng bàn phím.

## 2. Bắt đầu từ `<select>` thông thường

Trước khi thêm `selectedcontent`, hãy nắm rõ hành vi gốc:

```html
<form action="/tai-lieu" method="get">
  <label for="chu-de-co-ban">Chọn chủ đề</label>

  <select id="chu-de-co-ban" name="chuDe">
    <option value="html" selected>HTML cơ bản</option>
    <option value="css">CSS cơ bản</option>
    <option value="forms">Biểu mẫu HTML</option>
  </select>

  <button type="submit">Tìm tài liệu</button>
</form>
```

Các phần tử đảm nhận những vai trò khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| `form` | Nhóm điều khiển và xác định cách gửi dữ liệu. |
| `action="/tai-lieu"` | Đích nhận yêu cầu từ trình duyệt. |
| `method="get"` | Đưa các cặp tên–giá trị vào query string khi gửi biểu mẫu GET theo cơ chế thông thường. |
| `label for="chu-de-co-ban"` | Gắn tên dễ hiểu cho điều khiển. |
| `select id="chu-de-co-ban"` | Một điều khiển chọn trong DOM, được liên kết với nhãn qua `id`. |
| `name="chuDe"` | Tên trường được dùng trong dữ liệu gửi. |
| `option value="forms"` | Lựa chọn có giá trị dữ liệu `forms`, văn bản hiển thị là “Biểu mẫu HTML”. |
| `selected` | Đánh dấu lựa chọn mặc định khi biểu mẫu ở trạng thái ban đầu. |
| `button type="submit"` | Nút gửi form; không phải nút hiển thị lựa chọn bên trong `select`. |

### `selected` là một thuộc tính boolean

```html
<option value="html" selected>HTML</option>
```

`selected` có mặt nghĩa là được chọn mặc định. Viết `selected="false"` **không** tắt thuộc tính: nó vẫn hiện diện nên vẫn được xem là được chọn mặc định.

Khi muốn lựa chọn CSS là mặc định, hãy bỏ `selected` khỏi HTML và thêm nó cho CSS:

```html
<option value="html">HTML</option>
<option value="css" selected>CSS</option>
```

Với một `select` chọn **một** giá trị, không nên đặt `selected` cho nhiều `option` cùng lúc. Trong bài này, tất cả ví dụ tập trung vào lựa chọn đơn để kiểm tra giá trị gửi dễ dàng.

### Không có `selected` thì sao?

Với một `select` chọn đơn có các `option` khả dụng, trình duyệt thường chọn lựa chọn đủ điều kiện đầu tiên khi trang khởi tạo, nếu không có mục nào được đánh dấu mặc định. Tuy nhiên, để bài học và kiểm thử có kết quả xác định, **nên khai báo `selected` tường minh** khi thực sự muốn một giá trị mặc định.

## 3. Customizable select là gì?

Các trình duyệt truyền thống thường dùng giao diện menu chọn do hệ điều hành hoặc trình duyệt cung cấp. Tác giả có thể thay đổi một số thuộc tính CSS của `select`, nhưng khó tùy biến toàn bộ phần mở danh sách và từng mục.

Customizable select mở rộng khả năng của phần tử gốc thay vì yêu cầu viết lại một điều khiển bằng `div`, JavaScript và nhiều thuộc tính ARIA.

Một bộ tính năng thường được dùng:

- `appearance: base-select` để bật cơ chế trình bày có thể tùy biến.
- `select::picker(select)` để nhắm đến danh sách lựa chọn được mở.
- `<button>` là con đầu của `<select>` để xác định phần hiển thị khi menu đóng.
- `<selectedcontent>` bên trong nút đó để phản ánh nội dung `<option>` hiện được chọn.
- `option:checked` để tạo kiểu lựa chọn hiện tại.
- `::picker-icon` và `::checkmark` để tùy biến ký hiệu tương ứng trong môi trường hỗ trợ.

**Không nên xem đây là tính năng có mặt trong mọi trình duyệt.** Tại thời điểm viết, khả năng hỗ trợ `selectedcontent` và các phần của customizable select vẫn không đồng đều giữa các nền tảng; nó chưa thuộc nhóm có thể mặc định dựa vào ở mọi trình duyệt. Vì vậy bài này sử dụng **progressive enhancement**: HTML gốc phải vẫn hoạt động như một `select` bình thường.

### Vì sao vẫn chọn `select` thay vì dựng lại từ `div`?

Phần tử gốc đã có sẵn:

- Quan hệ với `label` và `form`.
- Giá trị, lựa chọn hiện tại và khả năng kiểm tra `required`.
- Tích hợp với dữ liệu biểu mẫu gửi tới máy chủ.
- Hành vi bàn phím và khả năng tiếp cận do trình duyệt cung cấp.
- Cách sử dụng quen thuộc trên những nền tảng hỗ trợ giao diện chọn gốc.

Tùy biến bằng `selectedcontent` là **nâng cấp cách trình bày**, không phải tạo ra một hệ thống gửi dữ liệu mới.

## 4. Vị trí đúng của `<selectedcontent>`

Cấu trúc tối thiểu:

```html
<label for="chu-de">Chủ đề học</label>

<select id="chu-de" name="chuDe" class="lua-chon">
  <button>
    <selectedcontent></selectedcontent>
  </button>

  <option value="html" selected>HTML</option>
  <option value="css">CSS</option>
  <option value="javascript">JavaScript</option>
</select>
```

Các điểm cần nhớ:

1. `<button>` tùy biến phải là **phần tử con đầu tiên** của `<select>` trong cấu trúc dùng `selectedcontent`.
2. `<selectedcontent>` nằm **trong nút đó**; trong mẫu cơ bản, nó là phần tử con duy nhất.
3. Các `<option>` được khai báo **sau nút**.
4. `selectedcontent` thường được khai báo rỗng trong HTML nguồn; trình duyệt hỗ trợ sẽ đưa **bản sao nội dung `option` hiện được chọn** vào đó.
5. `name` vẫn đặt trên **`select`**, không đặt trên `selectedcontent`.
6. Một nút gửi form riêng, nếu có, nằm **ngoài `select`**.

Ví dụ sai:

```html
<!-- Sai cấu trúc: selectedcontent không nằm trong button đầu của select -->
<select name="chuDe">
  <selectedcontent></selectedcontent>
  <option value="html">HTML</option>
</select>
```

Ví dụ sai khác:

```html
<!-- Sai ý định: button gửi biểu mẫu bị đưa vào vị trí tùy biến -->
<select name="chuDe">
  <option value="html">HTML</option>
  <button type="submit">Gửi biểu mẫu</button>
</select>
```

Đừng đặt nút gửi vào bên trong `select`; phần tử `button` ở đầu `select` có vai trò đặc biệt, không phải nút thực hiện thao tác gửi biểu mẫu.

## 5. `<selectedcontent>` hiển thị lựa chọn như thế nào?

Trong môi trường hỗ trợ, khi `select` có một `option` đang được chọn, trình duyệt **sao chép các nút con** của `option` sang `selectedcontent`. Khi người dùng đổi lựa chọn, nội dung được hiển thị sẽ được cập nhật theo lựa chọn mới.

```html
<select name="chuDe" class="lua-chon">
  <button>
    <selectedcontent></selectedcontent>
  </button>

  <option value="html" selected>
    <span>HTML</span>
  </option>

  <option value="css">
    <span>CSS</span>
  </option>
</select>
```

Trạng thái ban đầu có thể hình dung:

```text
select.value = "html"
select.selectedIndex = 0

option đang chọn:
  <option value="html" selected>
    <span>HTML</span>
  </option>

selectedcontent hiển thị bản sao:
  <span>HTML</span>
```

Sau khi chọn CSS:

```text
select.value = "css"
select.selectedIndex = 1

selectedcontent hiển thị:
  <span>CSS</span>
```

**Điểm cốt lõi:** những nút trong `selectedcontent` là **bản sao dùng để trình bày**, không phải `option` gốc. Chúng không tự làm thay đổi cơ chế gửi form và không phải nguồn dữ liệu chính để xác định giá trị.

### Nội dung được sao chép không phải phản chiếu sống cho mọi thay đổi

Nếu JavaScript chỉ thay văn bản hoặc thuộc tính bên trong `option` đang chọn, bản sao đã được tạo trong `selectedcontent` **không nhất thiết cập nhật ngay**. Theo mô hình hiện hành, việc thay đổi lựa chọn sẽ kích hoạt cập nhật bản sao; những chỉnh sửa nội dung con thuần túy có thể cần cơ chế đồng bộ riêng.

Với ứng dụng thay đổi danh sách bằng JavaScript hoặc framework, hãy thử thật cả ba trạng thái:

- Khi trang mới tải.
- Khi chọn mục khác.
- Khi nội dung của mục đang chọn được cập nhật mà lựa chọn không đổi.

Tránh coi bản sao của `selectedcontent` là nơi lưu trữ dữ liệu chuẩn của biểu mẫu.

## 6. Bật kiểu trình bày mới bằng CSS

Một mẫu CSS đơn giản:

```css
@supports (appearance: base-select) {
  .lua-chon,
  .lua-chon::picker(select) {
    appearance: base-select;
  }

  .lua-chon {
    border: 1px solid #566270;
    border-radius: 0.5rem;
    background: #ffffff;
    color: #14202e;
    padding: 0.6rem 0.9rem;
    font: inherit;
    min-width: 15rem;
  }

  .lua-chon::picker(select) {
    border: 1px solid #566270;
    border-radius: 0.5rem;
    background: #ffffff;
    padding: 0.4rem;
    box-shadow: 0 0.3rem 1rem #00000033;
  }

  .lua-chon option {
    padding: 0.65rem;
  }

  .lua-chon option:checked {
    font-weight: 700;
  }
}
```

`appearance: base-select` cần được áp dụng cho phần tử `select` và phần picker để sử dụng đầy đủ cơ chế kiểu mới trong môi trường hỗ trợ. `@supports` giúp giới hạn quy tắc vào môi trường nhận biết giá trị CSS phù hợp.

Một số pseudo-element có thể dùng khi được hỗ trợ:

```css
@supports (appearance: base-select) {
  .lua-chon::picker-icon {
    color: #2459a4;
  }

  .lua-chon option::checkmark {
    color: #2459a4;
  }
}
```

Những quy tắc này **chỉ thay đổi giao diện**. Chúng không đổi `select.value`, `option.value`, `name` hay dữ liệu gửi theo GET/POST.

### Khi không có CSS hoặc trình duyệt không hỗ trợ

Trong trường hợp fallback, `select` cần được trình bày như điều khiển chọn gốc. Với markup có nội dung tùy biến, các phần tử không được hỗ trợ như `button` hoặc các thẻ con phong phú trong `option` có thể bị parser cũ bỏ qua hoặc xử lý khác; điều quan trọng là **văn bản lựa chọn còn đủ rõ và `value` vẫn đúng**.

Không dùng CSS để ẩn toàn bộ `select` rồi dựng một menu bằng `div` mà không có cơ chế bàn phím và gửi form tương đương.

## 7. Thêm nhãn phụ và biểu tượng trong `<option>`

Khi dùng giao diện mới, `option` có thể chứa nội dung trình bày phong phú hơn văn bản thuần: `span`, hình minh họa hoặc biểu tượng mang tính trang trí.

```html
<label for="chu-de-rich">Chủ đề học</label>

<select id="chu-de-rich" name="chuDe" class="lua-chon">
  <button>
    <selectedcontent></selectedcontent>
  </button>

  <option value="html" selected>
    <span class="ten">HTML</span>
    <span class="mo-ta">Cấu trúc và ngữ nghĩa trang</span>
  </option>

  <option value="css">
    <span class="ten">CSS</span>
    <span class="mo-ta">Trình bày và bố cục</span>
  </option>

  <option value="javascript">
    <span class="ten">JavaScript</span>
    <span class="mo-ta">Tương tác và xử lý dữ liệu</span>
  </option>
</select>
```

CSS có thể làm menu mở hiển thị đầy đủ tên và mô tả, nhưng khi đóng chỉ hiện tên:

```css
@supports (appearance: base-select) {
  .lua-chon,
  .lua-chon::picker(select) {
    appearance: base-select;
  }

  .lua-chon option {
    padding: 0.7rem;
  }

  .lua-chon option .ten,
  .lua-chon option .mo-ta {
    display: block;
  }

  .lua-chon option .mo-ta {
    color: #3c4652;
    font-size: 0.875rem;
  }

  /* Chỉ ẩn mô tả trong bản sao hiển thị khi menu đóng. */
  .lua-chon selectedcontent .mo-ta {
    display: none;
  }
}
```

Vì `selectedcontent` phản ánh các nút con của lựa chọn đang chọn, CSS riêng dành cho `selectedcontent` có thể làm phần đóng khác phần menu đang mở.

### Vì sao nên khai báo `value` tường minh?

```html
<!-- Đúng: mã ổn định tách khỏi nhãn và mô tả dài -->
<option value="html">
  <span>HTML</span>
  <span>Cấu trúc và ngữ nghĩa trang</span>
</option>
```

Giá trị gửi là `html`, bất kể nhãn và mô tả có thay đổi để phục vụ trình bày hay dịch ngôn ngữ.

Nếu `option` **không có `value`**, trình duyệt sử dụng cách rút trích văn bản theo quy tắc của HTML. Với nội dung phong phú, kết quả có thể bao gồm cả văn bản mô tả, khoảng trắng hoặc thông tin trang trí; đó thường **không phải mã ổn định** mà máy chủ mong đợi.

```html
<!-- Dễ gây nhầm khi muốn máy chủ nhận đúng "html" -->
<option>
  <span>HTML</span>
  <span>Cấu trúc và ngữ nghĩa trang</span>
</option>
```

**Khuyến nghị:** với form gửi dữ liệu sản phẩm, hãy luôn quy định `value` cho mỗi `option` quan trọng. Nhãn hiển thị phục vụ người đọc; `value` phục vụ giao tiếp dữ liệu.

## 8. Kiểm tra giá trị **ở trạng thái mặc định khi trang tải**

Cụm “chế độ mặc định” có hai ý cần phân biệt:

- **Trạng thái chọn mặc định:** lựa chọn được đánh dấu `selected` trước khi người dùng tương tác.
- **Giao diện mặc định:** cách `select` gốc hoạt động khi không có CSS `base-select`, khi CSS thất bại hoặc khi trình duyệt chưa hỗ trợ tính năng mới.

Trong cả hai trường hợp, **giá trị biểu mẫu phải được xác định bởi `select` và `option`, không bởi cách nó được vẽ**.

Ví dụ:

```html
<form id="bo-loc" action="/tai-lieu" method="get">
  <label for="chu-de-test">Chủ đề</label>

  <select id="chu-de-test" name="chuDe" class="lua-chon">
    <button>
      <selectedcontent></selectedcontent>
    </button>

    <option value="html" selected>HTML</option>
    <option value="css">CSS</option>
    <option value="forms">Biểu mẫu</option>
  </select>

  <button type="submit">Xem tài liệu</button>
</form>
```

Khi tài liệu mới tải, nếu chưa có mã khác thay đổi trạng thái và các mục đều khả dụng, ta dự kiến:

| Cách quan sát | Giá trị kỳ vọng | Giải thích |
| --- | --- | --- |
| Nội dung lựa chọn hiện tại | HTML | Lựa chọn `option` đầu có `selected`. |
| `select.value` | `"html"` | Giá trị hiện tại lấy từ `option value="html"`. |
| `select.selectedIndex` | `0` | Mục đầu tiên trong danh sách `options` được chọn. |
| `new FormData(form).get("chuDe")` | `"html"` | Dữ liệu gửi với tên trường `chuDe`. |
| URL khi gửi form GET | `/tai-lieu?chuDe=html` | Cặp tên–giá trị được đưa vào query string. |
| Nội dung `selectedcontent` | HTML nếu được hỗ trợ | Bản sao nội dung phục vụ hiển thị, không quyết định giá trị. |

### Kiểm tra bằng JavaScript không cần gửi thật

```js
const form = document.querySelector("#bo-loc");
const select = document.querySelector("#chu-de-test");
const data = new FormData(form);

console.log("Giá trị select:", select.value);        // "html"
console.log("Vị trí đang chọn:", select.selectedIndex); // 0
console.log("Dữ liệu form:", data.get("chuDe"));      // "html"
```

`new FormData(form)` **tạo một ảnh chụp các cặp tên–giá trị của form tại thời điểm gọi**; nó không tự gửi request đến máy chủ. Đây là cách tiện lợi để xem logic gửi ở trạng thái ban đầu.

Sau khi đổi sang CSS, chạy lại:

```js
const dataSauKhiChon = new FormData(form);

console.log(select.value);                    // "css"
console.log(dataSauKhiChon.get("chuDe"));      // "css"
```

Kết quả ghi chú `"css"` ở đoạn này **giả định người dùng đã chọn CSS**. Không cần phụ thuộc `selectedcontent` để đọc giá trị.

## 9. Kiểm tra URL GET, dữ liệu POST và sự khác nhau với nội dung hiển thị

Với form:

```html
<form action="/tai-lieu" method="get">
  <label for="loai">Loại bài</label>
  <select id="loai" name="category">
    <option value="tutorial" selected>
      Hướng dẫn từng bước
    </option>
    <option value="reference">
      Tài liệu tham khảo
    </option>
  </select>

  <button type="submit">Tìm tài liệu</button>
</form>
```

Khi chưa đổi lựa chọn, URL điển hình là:

```text
/tai-lieu?category=tutorial
```

**Không** phải:

```text
/tai-lieu?category=Hướng+dẫn+từng+bước
```

vì `option` có `value="tutorial"` tường minh.

Nếu đổi `method="post"`:

```html
<form action="/luu-tuy-chon" method="post">
  <label for="muc-do">Mức độ</label>
  <select id="muc-do" name="level">
    <option value="basic" selected>Cơ bản</option>
    <option value="advanced">Nâng cao</option>
  </select>
  <button type="submit">Lưu lựa chọn</button>
</form>
```

Dữ liệu form POST theo kiểu mặc định `application/x-www-form-urlencoded` có thể có body:

```text
level=basic
```

**Không phải** chuỗi nội dung được sao chép từ `selectedcontent`. Nút chọn tùy biến không đổi phương thức HTTP. Phía máy chủ vẫn phải kiểm tra mã hợp lệ và quyền xử lý yêu cầu, thay vì tin rằng dữ liệu đã đúng chỉ vì người dùng chọn trên giao diện.

## 10. Nút `<button>` bên trong `select` có gửi biểu mẫu không?

Trong cấu trúc customizable select, `<button>` là **phần tử con đầu của `select`** và được trình duyệt xử lý như một phần của điều khiển chọn. Theo HTML, nút này có tính **inert** trong ngữ cảnh đó: nó không hoạt động như một nút gửi form bình thường.

```html
<form action="/tai-lieu" method="get">
  <label for="chu-de-btn">Chủ đề</label>

  <select id="chu-de-btn" name="chuDe" class="lua-chon">
    <!-- Nút này dành cho phần hiển thị lựa chọn -->
    <button>
      <selectedcontent></selectedcontent>
    </button>

    <option value="html" selected>HTML</option>
    <option value="css">CSS</option>
  </select>

  <!-- Nút này mới là nút gửi biểu mẫu -->
  <button type="submit">Xem bài học</button>
</form>
```

Điều cần nhớ:

- Nút **bên trong select** không tạo một cặp dữ liệu gửi riêng.
- Nó không tạo một điểm tương tác `Tab` độc lập để người dùng chuyển tiêu điểm vào bên trong `selectedcontent`.
- Nút **ngoài select** với `type="submit"` mới kích hoạt việc gửi form.
- Không đặt liên kết, input hay nút phụ vào `selectedcontent` để kỳ vọng chúng hoạt động; nội dung của vùng này inert.
- Không gắn `name` và `value` lên nút hiển thị trong select rồi kỳ vọng chúng thay `select name`.

Đây là lý do customizable select an toàn hơn việc tự dựng một menu từ nhiều phần tử không có ngữ nghĩa, nhưng tác giả vẫn phải **giữ đúng cấu trúc và thử tương tác bàn phím**.

## 11. `selected`, `value`, `selectedIndex` và trạng thái sau thay đổi

JavaScript có thể quan sát hoặc thay đổi trạng thái thực của `select` thông qua giao diện DOM chuẩn:

```html
<select id="muc-do" name="level">
  <option value="basic" selected>Cơ bản</option>
  <option value="advanced">Nâng cao</option>
</select>
```

```js
const select = document.querySelector("#muc-do");

console.log(select.value);                  // "basic"
console.log(select.selectedIndex);          // 0
console.log(select.options[0].selected);    // true
console.log(select.options[0].defaultSelected); // true

select.value = "advanced";

console.log(select.value);                  // "advanced"
console.log(select.options[1].selected);    // true
console.log(select.options[0].defaultSelected); // true
```

Các thuộc tính có ý nghĩa khác nhau:

| Thuộc tính DOM | Ý nghĩa |
| --- | --- |
| `select.value` | Giá trị của lựa chọn hiện tại. |
| `select.selectedIndex` | Chỉ số lựa chọn đang được chọn; có thể là `-1` khi không có lựa chọn. |
| `option.selected` | Trạng thái đang được chọn hiện tại. |
| `option.defaultSelected` | Trạng thái được đánh dấu mặc định qua thuộc tính HTML `selected`. |
| `option.value` | Chuỗi dữ liệu của lựa chọn. |
| `select.options` | Tập hợp các lựa chọn của `select`. |

Đổi `select.value` không đồng nghĩa sửa `selected` trong HTML nguồn. Đây là điều quan trọng khi muốn **reset** một biểu mẫu về mặc định.

### `form.reset()` và lựa chọn ban đầu

```html
<form id="form-reset">
  <label for="cap-do">Cấp độ</label>
  <select id="cap-do" name="level">
    <option value="basic" selected>Cơ bản</option>
    <option value="advanced">Nâng cao</option>
  </select>

  <button type="reset">Khôi phục mặc định</button>
</form>
```

Nếu người dùng chọn Nâng cao rồi bấm “Khôi phục mặc định”, trình duyệt đưa `select` về lựa chọn Cơ bản theo trạng thái mặc định. Trong môi trường hỗ trợ, phần hiển thị `selectedcontent` cũng cần phản ánh lựa chọn hiện tại sau reset.

**Lưu ý:** `reset` xóa các thay đổi người dùng vừa chọn về trạng thái ban đầu, vì vậy không nên thêm nút reset một cách máy móc vào biểu mẫu dài khi nó có thể làm người dùng mất công nhập dữ liệu.

## 12. Lựa chọn rỗng, `required` và lựa chọn bị `disabled`

Một mẫu phổ biến là yêu cầu người dùng **tự chọn** thay vì tự động gửi một chủ đề mặc định.

```html
<form action="/tai-lieu" method="get">
  <label for="chu-de-bat-buoc">Chọn chủ đề *</label>

  <select id="chu-de-bat-buoc" name="chuDe" required>
    <option value="" selected>-- Chọn chủ đề --</option>
    <option value="html">HTML</option>
    <option value="css">CSS</option>
  </select>

  <button type="submit">Tiếp tục</button>
</form>
```

Với `select` đơn, `required` và lựa chọn đầu có `value=""` dùng làm nhãn gợi ý, trình duyệt sẽ coi giá trị rỗng là **chưa có lựa chọn hợp lệ** trong trường hợp này. Người dùng cần chọn một mã khác trước khi gửi theo cơ chế kiểm tra ràng buộc thông thường.

**Đừng nhầm:** “Có một `option` đang được chọn” không tự chứng minh form hợp lệ nếu `required` và giá trị đang chọn là chuỗi rỗng.

### `disabled` trên `option`

```html
<select name="chuDe">
  <option value="html" selected>HTML</option>
  <option value="css" disabled>CSS – tạm đóng</option>
  <option value="forms">Biểu mẫu</option>
</select>
```

Lựa chọn CSS bị vô hiệu hóa với người dùng khi tương tác theo quy tắc trình duyệt. Nếu cập nhật nội dung bằng script hoặc gửi request tự tạo, máy chủ vẫn phải xác minh xem mã `css` có được phép hay không.

### `disabled` trên `select`

```html
<select name="chuDe" disabled>
  <option value="html" selected>HTML</option>
  <option value="css">CSS</option>
</select>
```

Một `select` bị `disabled` **không tham gia dữ liệu biểu mẫu gửi theo cơ chế bình thường**. Dù có `option selected` hay có nội dung trong `selectedcontent`, trường `chuDe` không được gửi. Nếu dự kiến gửi giá trị, không dùng `disabled` chỉ vì muốn làm nó trông như nhãn tĩnh.

### `value` rỗng và `disabled` không giống nhau

| Tình huống | Kết quả thường gặp khi thu thập FormData |
| --- | --- |
| `select` có `name`, chọn `option value="html"` | Có cặp `chuDe=html` |
| `select` có `name`, chọn `option value=""` và form được phép thu thập | Có cặp `chuDe=` |
| `select` bị `disabled` | Không có cặp `chuDe` |
| `select` thiếu `name` | Không có cặp mang tên đó |
| `select` đang chọn `option value="css"` | Có cặp `chuDe=css` nếu điều khiển khả dụng |

`new FormData(form)` tạo dữ liệu theo trạng thái điều khiển hiện tại; nó **không phải lệnh submit thực tế và không nhất thiết chặn thu thập dữ liệu chỉ vì một trường đang không hợp lệ**. Hãy kiểm tra tính hợp lệ bằng `form.checkValidity()` hoặc hành vi gửi form nếu đó là điều bạn cần đánh giá.

## 13. Trình duyệt chưa hỗ trợ `selectedcontent`: phải kiểm tra gì?

Một mục tiêu quan trọng là **không đánh mất chức năng chọn và gửi dữ liệu** trong chế độ trình duyệt mặc định.

Với cấu trúc:

```html
<select name="chuDe" class="lua-chon">
  <button><selectedcontent></selectedcontent></button>
  <option value="html" selected>HTML</option>
  <option value="css">CSS</option>
  <option value="forms">Biểu mẫu</option>
</select>
```

Ở trình duyệt chưa hỗ trợ tính năng tùy biến, `select` vẫn nên trở về điều khiển gốc. Những thẻ mới và phần tử con phong phú có thể bị parser kiểu cũ bỏ qua, trong khi **văn bản của các `option` vẫn cần có nghĩa**.

### Chiến lược tăng cường dần

1. Viết `<label>`, `<select name>` và `<option value>` có ý nghĩa **trước**.
2. Bảo đảm từng option có văn bản đủ hiểu khi biểu tượng hoặc thẻ `span` không được giữ lại.
3. Thêm cấu trúc `button/selectedcontent` theo mô hình HTML mới.
4. Chỉ áp dụng CSS tùy biến khi tính năng liên quan được hỗ trợ.
5. Đọc `select.value` và `FormData` để xác nhận giá trị không đổi khi kiểu hiển thị thay đổi.
6. Thử bằng trình duyệt có và không có tính năng, cả điều khiển chuột lẫn bàn phím.
7. Nếu tính năng phụ không khả dụng, **cho phép sử dụng `select` gốc** thay vì ẩn hoặc chặn form.

### Kiểm tra hỗ trợ CSS

```js
console.log(CSS.supports("appearance", "base-select"));
```

Kết quả này kiểm tra việc trình duyệt nhận biết cặp thuộc tính/giá trị CSS. **Nó không thay thế kiểm thử toàn bộ tính năng**, vì khả năng hỗ trợ parser, pseudo-element, nội dung phong phú và hành vi trợ năng có thể khác nhau.

Không cần viết JavaScript để “bật” `selectedcontent` khi HTML/CSS có sẵn và trình duyệt đã hỗ trợ. JavaScript chỉ hữu ích cho logic dữ liệu thực tế hoặc việc kiểm tra.

## 14. Khi nội dung `option` phong phú: tránh các lỗi trợ năng

Ví dụ về một lựa chọn kèm hình minh họa:

```html
<select name="chuDe" class="lua-chon">
  <button><selectedcontent></selectedcontent></button>

  <option value="html" selected>
    <img src="/icons/html.svg" width="20" height="20" alt="">
    <span>HTML – cấu trúc trang web</span>
  </option>

  <option value="css">
    <img src="/icons/css.svg" width="20" height="20" alt="">
    <span>CSS – giao diện và bố cục</span>
  </option>
</select>
```

Ở ví dụ, ảnh mang tính trang trí vì tên đã có đầy đủ trong văn bản, nên `alt=""` phù hợp. Các URL hình là minh họa; ứng dụng thật phải có tài nguyên tương ứng.

Những điểm quan trọng:

- Mỗi option có văn bản đủ rõ khi ảnh không tải hoặc thẻ `img` không được parser cũ giữ lại.
- Không đặt liên kết, nút, trường nhập hoặc nội dung tương tác bên trong option. Đó không phải cách tạo một menu đa hành động.
- Không áp dụng `aria-label` lên option để thay thế một tên nhìn thấy phong phú nhưng lại thiếu thông tin quan trọng, vì người dùng công nghệ hỗ trợ có thể nhận được tên khác người nhìn.
- Không dùng màu hoặc biểu tượng làm thông tin duy nhất để phân biệt lựa chọn.
- Giữ `label` có nghĩa cho toàn bộ `select`.
- Tránh đưa văn bản mô tả quá dài vào menu khiến các mục khó đọc, khó thao tác bằng bàn phím.

### `selectedcontent` không biến nội dung con thành tương tác độc lập

Nút hiển thị bên trong `select` là inert. Nếu bản sao có các thẻ giống liên kết hoặc nút, chúng không trở thành các điểm tương tác thông thường. Khi một lựa chọn cần hành động riêng như “Xem chi tiết”, hãy đặt **liên kết hoặc nút riêng ngoài `select`**.

## 15. Rủi ro sao chép DOM: `id`, sự kiện và nội dung động

Vì nội dung `selectedcontent` là **bản sao** của các nút con trong `option`, một số giả định DOM có thể không còn đúng.

### Tránh `id` trên nội dung sẽ bị sao chép

```html
<!-- Không nên dùng id ở nội dung có thể được sao chép -->
<option value="html">
  <span id="ten-html">HTML</span>
</option>
```

Khi clone được đưa vào `selectedcontent`, một `id` tương tự có thể tồn tại hai lần trong DOM. Điều này gây vấn đề với `getElementById()`, selector theo ID hoặc các tham chiếu ARIA.

Thường nên dùng `class` cho các chi tiết trình bày:

```html
<option value="html">
  <span class="ten-chu-de">HTML</span>
</option>
```

### Đừng giữ tham chiếu đến nút clone như dữ liệu chính

```js
const select = document.querySelector("#chu-de-test");
console.log(select.value); // Nguồn dữ liệu đáng tin cho lựa chọn hiện tại.
```

Không cần đọc `selectedcontent.textContent` để quyết định mã chủ đề, bởi:

- Nội dung có thể chứa nhãn dài và mô tả.
- CSS có thể ẩn một số chi tiết chỉ khi menu đóng.
- Clone có thể bị thay thế hoàn toàn khi đổi lựa chọn.
- Trong trình duyệt không hỗ trợ, phần tử `selectedcontent` có thể không hiện diện theo cây DOM như môi trường mới.

### Thay đổi văn bản bằng script

Nếu ứng dụng cập nhật text của `option` hiện đang chọn mà không đổi selectedness, bản sao trong `selectedcontent` **có thể không cập nhật đồng thời**. Với dữ liệu động:

1. Thay đổi dữ liệu chuẩn ở nơi ứng dụng sở hữu.
2. Cập nhật `option` theo dữ liệu đó.
3. Kiểm thử việc đồng bộ phần hiển thị trên các trình duyệt hỗ trợ.
4. Khi cần, sử dụng chiến lược cập nhật DOM rõ ràng thay vì giả định clone luôn theo thời gian thực.
5. Không sửa trực tiếp `selectedcontent` làm nguồn dữ liệu gửi.

Nhớ rằng `option.value` và `select.value` vẫn là cơ chế kiểm tra mã dữ liệu, độc lập với vấn đề bản sao hiển thị.

## 16. Các kỹ thuật kiểm tra trong DevTools

Để kiểm tra giá trị được gửi **không cần máy chủ**, trước hết dùng `FormData`:

```js
const form = document.querySelector("#bo-loc");
const select = form.elements.namedItem("chuDe");

console.log("select.value =", select.value);
console.log("selectedIndex =", select.selectedIndex);
console.log("defaultSelected =", select.options[0].defaultSelected);

const data = new FormData(form);
console.log("FormData:", data.get("chuDe"));
console.log("Query mô phỏng:", new URLSearchParams(data).toString());
```

Nếu chỉ có điều khiển `select name="chuDe"` với HTML được chọn mặc định và nút submit **không có `name`**, kết quả tham khảo:

```text
select.value = html
selectedIndex = 0
defaultSelected = true
FormData: html
Query mô phỏng: chuDe=html
```

`URLSearchParams` hữu ích cho form đơn giản gồm các chuỗi. Không dùng phép chuyển đổi này để giả định cách gửi đúng đối với tệp tải lên, trường nhiều giá trị hoặc mọi kiểu mã hóa POST. Ví dụ trên chỉ minh họa form GET chọn một chủ đề.

### Kiểm tra giá trị trước khi gửi thật

Một form có thể dùng sự kiện `submit` để **quan sát** và ngăn request khi đang thử nghiệm trên trang mẫu:

```js
const form = document.querySelector("#bo-loc");

form.addEventListener("submit", (event) => {
  event.preventDefault(); // Chỉ dùng để thử nghiệm, không phải hành vi sản phẩm.
  const data = new FormData(form);
  console.log("Dữ liệu dự kiến:", [...data.entries()]);
});
```

Đoạn code trên cố ý ngăn gửi thật, nên **không chứng minh endpoint máy chủ đã nhận request**. Khi kiểm thử tích hợp thực tế, cần bỏ phần ngăn gửi và kiểm tra kết quả trong Network hoặc phản hồi từ máy chủ.

### Kiểm tra bằng Network

1. Mở DevTools → Network.
2. Chọn giá trị mặc định của `select`, gửi form.
3. Với GET, kiểm tra URL chứa đúng query string, chẳng hạn `chuDe=html`.
4. Với POST, kiểm tra dữ liệu biểu mẫu được gửi trong request body theo kiểu mã hóa form.
5. Đổi lựa chọn CSS và gửi lại; kiểm tra giá trị thành `css`.
6. Tắt CSS tùy biến và lặp lại. Giá trị gửi không được đổi chỉ vì giao diện trở về native select.
7. Kiểm tra cả trạng thái form có `required`, `disabled` và lựa chọn rỗng.

Trong các ví dụ bài học, đường dẫn `/tai-lieu` và `/luu-tuy-chon` là URL minh họa; cần có endpoint thật để yêu cầu gửi hoạt động hoàn chỉnh.

## 17. Tương tác bàn phím và trạng thái tập trung

Dù giao diện được tùy biến, `select` vẫn phải cho phép người dùng thao tác bằng bàn phím và công nghệ hỗ trợ.

Một quy trình kiểm tra:

1. Dùng `Tab` để di chuyển tới `select`.
2. Kiểm tra dấu hiệu focus nhìn thấy rõ ràng.
3. Mở hoặc thay đổi lựa chọn bằng các phím mà trình duyệt hỗ trợ cho điều khiển đó.
4. Dùng phím mũi tên để duyệt các mục theo quy tắc của giao diện đang dùng.
5. Chọn một mục, kiểm tra nhãn hiển thị thay đổi.
6. Tiếp tục dùng `Tab` tới nút gửi form nằm ngoài `select`.
7. Kiểm tra `select.value` và `FormData` khớp lựa chọn.
8. Nếu có trình đọc màn hình, kiểm tra tên trường, lựa chọn hiện tại và các mô tả cần thiết được thông báo.

Thao tác chính xác có thể khác giữa trình duyệt, hệ điều hành và công nghệ hỗ trợ. Vì vậy không nên viết mã giả định mọi người dùng đều phải dùng cùng một phím mở picker. Quan trọng là **có thể hoàn thành tác vụ và nhận biết trạng thái**.

### Không xóa dấu focus chỉ vì muốn giao diện đẹp

```css
.lua-chon:focus-visible {
  outline: 3px solid #2459a4;
  outline-offset: 2px;
}
```

Nếu CSS của bạn dùng `outline: none`, hãy bảo đảm có một chỉ báo focus thay thế đủ rõ và có độ tương phản phù hợp. Trạng thái focus không phải chi tiết trang trí có thể bỏ tùy ý.

## 18. Ví dụ hoàn chỉnh: tùy biến nhưng vẫn gửi mã mặc định đúng

Ví dụ sau là một trang HTML tự chứa để thử nghiệm. Nó không cần JavaScript để **hiển thị select, chọn chủ đề và gửi form**. Phần script chỉ hỗ trợ **kiểm tra trực quan mã được chọn** trước khi gửi.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chọn chủ đề tài liệu HTML</title>

  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      max-width: 42rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    label {
      display: block;
      margin-bottom: 0.4rem;
    }

    .lua-chon {
      max-width: 100%;
    }

    @supports (appearance: base-select) {
      .lua-chon,
      .lua-chon::picker(select) {
        appearance: base-select;
      }

      .lua-chon {
        width: min(100%, 25rem);
        min-height: 2.8rem;
        border: 1px solid #43556a;
        border-radius: 0.6rem;
        background: white;
        color: #17212b;
        padding: 0.6rem 0.8rem;
        font: inherit;
      }

      .lua-chon::picker(select) {
        border: 1px solid #43556a;
        border-radius: 0.6rem;
        background: white;
        box-shadow: 0 0.4rem 1rem #00000033;
        padding: 0.3rem;
      }

      .lua-chon option {
        padding: 0.65rem;
      }

      .lua-chon option .ten,
      .lua-chon option .mo-ta {
        display: block;
      }

      .lua-chon option .mo-ta {
        color: #3c4652;
        font-size: 0.9rem;
      }

      /* Bản sao trong nút đóng chỉ hiện tên. */
      .lua-chon selectedcontent .mo-ta {
        display: none;
      }

      .lua-chon option:checked {
        font-weight: 700;
      }
    }

    .lua-chon:focus-visible {
      outline: 3px solid #2459a4;
      outline-offset: 2px;
    }

    button[type="submit"] {
      margin-top: 1rem;
      padding: 0.55rem 0.9rem;
    }
  </style>
</head>
<body>
  <main>
    <h1>Chọn tài liệu để học</h1>
    <p>Chọn chủ đề rồi xem danh sách tài liệu phù hợp.</p>

    <form id="bo-loc" action="/tai-lieu" method="get">
      <label for="chu-de">Chủ đề</label>

      <select id="chu-de" name="chuDe" class="lua-chon">
        <button>
          <selectedcontent></selectedcontent>
        </button>

        <option value="html" selected>
          <span class="ten">HTML</span>
          <span class="mo-ta">Cấu trúc và ngữ nghĩa trang</span>
        </option>

        <option value="css">
          <span class="ten">CSS</span>
          <span class="mo-ta">Kiểu dáng và bố cục</span>
        </option>

        <option value="forms">
          <span class="ten">Biểu mẫu</span>
          <span class="mo-ta">Nhập, kiểm tra và gửi dữ liệu</span>
        </option>
      </select>

      <button type="submit">Xem tài liệu</button>
    </form>

    <p>
      Giá trị dự kiến gửi:
      <output id="gia-tri" for="chu-de"></output>
    </p>
  </main>

  <script>
    const form = document.querySelector("#bo-loc");
    const select = document.querySelector("#chu-de");
    const output = document.querySelector("#gia-tri");

    function hienThiGiaTri() {
      const data = new FormData(form);
      const value = data.get("chuDe");

      output.textContent = value === null
        ? "Không có trường chuDe"
        : "chuDe=" + value;
    }

    select.addEventListener("change", hienThiGiaTri);
    form.addEventListener("reset", () => {
      // Giá trị reset sẽ có hiệu lực sau thuật toán reset của trình duyệt.
      queueMicrotask(hienThiGiaTri);
    });

    hienThiGiaTri();
  </script>
</body>
</html>
```

**Kết quả dự kiến ban đầu:**

```text
Trên màn hình:
  Chủ đề: HTML

Vùng output, nếu JavaScript chạy:
  chuDe=html

Khi gửi form GET:
  /tai-lieu?chuDe=html
```

**Sau khi chọn “Biểu mẫu”:**

```text
Trên màn hình:
  Chủ đề: Biểu mẫu

Vùng output, nếu JavaScript chạy:
  chuDe=forms

Khi gửi form GET:
  /tai-lieu?chuDe=forms
```

Những giới hạn đã được chủ động giữ rõ:

- Các ví dụ URL chỉ hoạt động nếu có trang hoặc endpoint `/tai-lieu` tương ứng.
- `output` được script cập nhật để thử nghiệm; nếu JavaScript không chạy, nó rỗng nhưng **form vẫn có nhãn, lựa chọn và nút submit thật**.
- Khi trình duyệt không hỗ trợ CSS/HTML tùy biến, menu có thể trở về kiểu native; người dùng vẫn chọn được các giá trị văn bản.
- Các option có `value` tường minh nên mã gửi không phụ thuộc đoạn mô tả dài.
- Nếu muốn kiểm tra reset trong ví dụ đầy đủ, có thể thêm một nút `type="reset"` bên ngoài `select`; không nên thêm nếu chức năng thực tế không cần.

## 19. Những lỗi thường gặp

### Lỗi 1: Thiếu `name` trên `select`

```html
<!-- Có thể chọn nhưng không gửi cặp tên–giá trị tương ứng -->
<select id="chu-de">
  <option value="html" selected>HTML</option>
</select>
```

**Sửa:** `<select id="chu-de" name="chuDe">`; giữ `label for="chu-de"`.

### Lỗi 2: Đọc mã từ `selectedcontent.textContent`

```js
// Dễ sai vì nội dung hiển thị có thể gồm cả mô tả dài.
const text = document.querySelector("selectedcontent").textContent;
```

**Sửa:** đọc `document.querySelector("select[name='chuDe']").value` hoặc `new FormData(form).get("chuDe")`. Không dùng văn bản trình bày làm mã dữ liệu.

### Lỗi 3: Bỏ `value` khỏi option có mô tả phong phú

```html
<!-- Văn bản rút trích có thể dài hơn mã backend mong muốn -->
<option>
  <span>HTML</span>
  <span>Cấu trúc trang</span>
</option>
```

**Sửa:** `<option value="html">…</option>` với nội dung hiển thị vẫn giữ nguyên.

### Lỗi 4: Đặt `selectedcontent` ra ngoài nút đầu

```html
<!-- Sai mẫu -->
<select name="chuDe">
  <selectedcontent></selectedcontent>
  <option value="html" selected>HTML</option>
</select>
```

**Sửa:**

```html
<select name="chuDe">
  <button><selectedcontent></selectedcontent></button>
  <option value="html" selected>HTML</option>
</select>
```

### Lỗi 5: Dùng nút trong `select` để gửi form

```html
<select name="chuDe">
  <button type="submit">Gửi</button>
  <option value="html">HTML</option>
</select>
```

**Sửa:** nút bên trong `select` dành cho phần hiển thị lựa chọn; nút gửi thực tế đặt ngoài `select` và có `type="submit"`.

### Lỗi 6: Viết `selected="false"`

```html
<!-- Vẫn là selected vì thuộc tính có mặt -->
<option value="html" selected="false">HTML</option>
```

**Sửa:** bỏ hẳn thuộc tính nếu không muốn chọn mặc định.

### Lỗi 7: Áp dụng `appearance: base-select` nhưng quên picker

```css
/* Chưa cung cấp đầy đủ phần styling của picker */
.lua-chon {
  appearance: base-select;
}
```

**Sửa:** thêm quy tắc cho `.lua-chon::picker(select)` ở môi trường hỗ trợ khi muốn tận dụng đầy đủ giao diện tùy biến.

### Lỗi 8: Ẩn `select` gốc ở trình duyệt không hỗ trợ

```css
/* Không phù hợp khi chỉ dựa trên một menu tự dựng không có fallback */
select {
  display: none;
}
```

**Sửa:** giữ `select` gốc dùng được; chỉ thêm CSS tùy biến có điều kiện. Đừng làm người dùng không còn điều khiển để chọn hoặc gửi giá trị.

### Lỗi 9: Đưa liên kết và nút phụ vào `option`

Một `option` không phải nơi chứa danh sách nhiều hành động. Các thành phần tương tác trong rich option không có hành vi, vai trò hoặc hỗ trợ bàn phím tương tự các điều khiển độc lập.

**Sửa:** đặt thao tác phụ bằng `a` hoặc `button` thật ngoài `select`.

### Lỗi 10: Chỉ kiểm tra nhãn trên màn hình, không kiểm tra `FormData`

Giao diện có thể hiển thị “HTML” đúng nhưng option lại khai báo nhầm `value="css"`.

```html
<!-- Nhãn và dữ liệu không nhất quán -->
<option value="css" selected>HTML</option>
```

**Sửa:** mã phải đúng với lựa chọn. Kiểm tra `select.value`, `new FormData(form)` và request thật.

### Lỗi 11: Nhầm `disabled` với chọn mặc định

`select disabled` không được gửi theo cơ chế form thông thường. Dù selectedcontent có hiển thị “HTML”, `FormData` không có cặp `chuDe`.

**Sửa:** chỉ dùng disabled khi thật sự muốn vô hiệu hóa điều khiển; không dùng nó làm biện pháp bảo mật dữ liệu.

### Lỗi 12: Nghĩ `CSS.supports()` chứng minh đã đạt trợ năng

Trình duyệt nhận `appearance: base-select` không có nghĩa toàn bộ tương tác, hỗ trợ trình đọc màn hình, tính dễ đọc và fallback đã đạt yêu cầu.

**Sửa:** kiểm thử trên môi trường mục tiêu; đặc biệt kiểm tra bàn phím, focus, giá trị gửi và nội dung option có ý nghĩa khi bỏ hình ảnh.

## 20. Bài thực hành: sửa menu chủ đề tùy biến nhưng gửi sai giá trị

**Bối cảnh:** Trang tài liệu học HTML cần một điều khiển chọn chủ đề, hiển thị nhãn và mô tả, sau đó gửi yêu cầu GET tới `/tai-lieu`.

Các mã hợp lệ:

| Nhãn | Mô tả | Giá trị phải gửi |
| --- | --- | --- |
| HTML | Cấu trúc trang và ngữ nghĩa | `html` |
| CSS | Giao diện và bố cục | `css` |
| Biểu mẫu | Nhập và kiểm tra dữ liệu | `forms` |

**Yêu cầu nghiệp vụ:** khi tải trang lần đầu, **HTML được chọn mặc định**. Khi người dùng nhấn “Xem tài liệu”, máy chủ nhận cặp tên–giá trị `chuDe=html` nếu không đổi lựa chọn.

Mã ban đầu cố tình có lỗi:

```html
<form id="bo-loc" action="/tai-lieu" method="get">
  <label for="chu-de">Chọn chủ đề</label>

  <select id="chu-de" class="lua-chon">
    <selectedcontent></selectedcontent>

    <option selected="false">
      HTML – Cấu trúc trang và ngữ nghĩa
    </option>

    <option value="css">
      CSS – Giao diện và bố cục
    </option>

    <option value="forms">
      Biểu mẫu – Nhập và kiểm tra dữ liệu
    </option>
  </select>

  <button type="submit">Xem tài liệu</button>
</form>

<style>
  .lua-chon {
    appearance: base-select;
  }
</style>
```

**Yêu cầu thực hành:**

1. Sửa cấu trúc `button/selectedcontent`.
2. Thêm tên trường `name="chuDe"`.
3. Dùng `selected` đúng để chọn HTML mặc định.
4. Bổ sung `value="html"` và xác nhận mã của các lựa chọn khác.
5. Tùy biến CSS cho cả `select` và `::picker(select)` trong môi trường hỗ trợ.
6. Nếu muốn, tách mỗi option thành `span` tên và `span` mô tả. Bảo đảm văn bản vẫn có nghĩa trong fallback.
7. Dùng `select.value` và `new FormData(form)` để kiểm tra **trước khi gửi**.
8. Viết URL GET dự kiến khi chọn HTML và khi chọn CSS.
9. Giải thích vì sao không nên lấy dữ liệu từ `selectedcontent.textContent`.
10. Nêu ít nhất ba kiểm tra bằng bàn phím hoặc trình duyệt mặc định.

<details>
<summary>Đáp án gợi ý</summary>

```html
<form id="bo-loc" action="/tai-lieu" method="get">
  <label for="chu-de">Chọn chủ đề</label>

  <select id="chu-de" name="chuDe" class="lua-chon">
    <button>
      <selectedcontent></selectedcontent>
    </button>

    <option value="html" selected>
      <span class="ten">HTML</span>
      <span class="mo-ta">Cấu trúc trang và ngữ nghĩa</span>
    </option>

    <option value="css">
      <span class="ten">CSS</span>
      <span class="mo-ta">Giao diện và bố cục</span>
    </option>

    <option value="forms">
      <span class="ten">Biểu mẫu</span>
      <span class="mo-ta">Nhập và kiểm tra dữ liệu</span>
    </option>
  </select>

  <button type="submit">Xem tài liệu</button>
</form>

<style>
  @supports (appearance: base-select) {
    .lua-chon,
    .lua-chon::picker(select) {
      appearance: base-select;
    }

    .lua-chon option {
      padding: 0.6rem;
    }

    .lua-chon option .ten,
    .lua-chon option .mo-ta {
      display: block;
    }

    .lua-chon selectedcontent .mo-ta {
      display: none;
    }
  }
</style>
```

**Mã tự kiểm tra:**

```js
const form = document.querySelector("#bo-loc");
const select = document.querySelector("#chu-de");

console.log(select.value);                    // "html" khi vừa tải
console.log(select.selectedIndex);            // 0
console.log(new FormData(form).get("chuDe"));  // "html"

// Sau khi người dùng chọn CSS:
// select.value === "css"
// new FormData(form).get("chuDe") === "css"
```

**URL GET kỳ vọng:**

```text
Khi chọn HTML:
  /tai-lieu?chuDe=html

Khi chọn CSS:
  /tai-lieu?chuDe=css
```

**Giải thích:** `selectedcontent` chỉ hiển thị bản sao nội dung option đang được chọn. Dữ liệu gửi vẫn là `value` của option, qua `select name="chuDe"`. CSS tùy biến có thể không được hỗ trợ trên một số trình duyệt; menu chọn gốc và văn bản option phải vẫn sử dụng được.

**Kiểm thử:** dùng phím Tab tới select và nút gửi, kiểm tra focus; chọn từng mục rồi đọc `select.value`; tắt CSS tùy biến hoặc kiểm tra trên trình duyệt không hỗ trợ; bảo đảm form vẫn gửi đúng mã. Các URL là ví dụ và cần endpoint thật nếu muốn thử gửi request thành công.

</details>

## 21. Bảng kiểm tra toàn diện

| Tình huống | Giá trị kỳ vọng từ `FormData` | Kết quả cần kiểm tra |
| --- | --- | --- |
| Mới tải, `option value="html" selected` | `"html"` | Bản hiển thị chọn HTML. |
| Đổi sang CSS | `"css"` | Bản hiển thị, `select.value` và dữ liệu form cùng đổi. |
| Nhấn reset sau khi đổi CSS | `"html"` | Trở về trạng thái mặc định. |
| Chuyển CSS sang native select | Không đổi chỉ vì CSS | Giá trị vẫn dựa trên option được chọn. |
| Không có JavaScript | `"html"` khi gửi form gốc ở trạng thái ban đầu | Select và nút submit vẫn hoạt động. |
| Bỏ thuộc tính `name` | `null` nếu hỏi `get("chuDe")` | Trường không được gửi với tên đó. |
| `select disabled` | `null` nếu hỏi `get("chuDe")` | Trường không tham gia gửi form. |
| `option value=""` được chọn | `""` khi thu thập và điều khiển được phép gửi | Nếu có `required`, thao tác gửi có thể bị chặn do thiếu lựa chọn hợp lệ. |
| `option value="forms"` nhưng nhãn là “Biểu mẫu” | `"forms"` | Dữ liệu gửi là mã, không phải nhãn. |
| Trình duyệt không hỗ trợ `selectedcontent` | Mã option gốc | Giao diện native vẫn dùng được, không phụ thuộc script. |

Bảng này giả định **select đơn, thuộc form phù hợp và không bị thành phần khác ghi đè trạng thái**. Khi dùng `multiple`, dữ liệu có thể có nhiều cặp cùng tên và cách phản ánh trong `selectedcontent` theo đặc tả hiện hành cũng khác. Nên học và kiểm thử lựa chọn đơn vững trước khi mở rộng sang đa lựa chọn.

## 22. Danh sách kiểm tra trước khi dùng trong sản phẩm

- [ ] `select` có `label` liên kết đúng với `id`?
- [ ] `select` có `name` chính xác theo hợp đồng dữ liệu của máy chủ?
- [ ] Các `option` có `value` tường minh, ổn định và đúng ý nghĩa?
- [ ] Lựa chọn mặc định được đánh dấu bằng `selected` đúng một lần trong mẫu chọn đơn?
- [ ] `<button><selectedcontent></selectedcontent></button>` nằm ở đầu `select`?
- [ ] Nút gửi `type="submit"` nằm ngoài `select`?
- [ ] CSS `appearance: base-select` được áp dụng đúng cho `select` và `::picker(select)` khi hỗ trợ?
- [ ] Trình duyệt không hỗ trợ vẫn hiển thị đủ văn bản của các option?
- [ ] Không có nội dung cần tương tác độc lập bên trong `option` hoặc `selectedcontent`?
- [ ] Không đưa `id` dễ bị sao chép trùng vào con của option?
- [ ] Đã xác minh `select.value`, `selectedIndex` và `new FormData(form)` ở trạng thái mặc định?
- [ ] Đã kiểm tra thay lựa chọn, reset và trường bị disabled?
- [ ] Đã kiểm tra GET/POST đúng mã thực tế trong DevTools → Network khi endpoint sẵn sàng?
- [ ] Có thể dùng bàn phím, thấy dấu focus và nhận biết lựa chọn đang chọn?
- [ ] Không coi CSS hoặc JavaScript là điều kiện bắt buộc để form có thể gửi?
- [ ] Máy chủ vẫn kiểm tra dữ liệu và quyền hợp lệ, không tin tuyệt đối vào giá trị trên giao diện?
- [ ] Nếu framework cập nhật nội dung option động, đã kiểm tra bản sao trong `selectedcontent` không bị cũ?
- [ ] Đã kiểm tra trên các trình duyệt và hệ điều hành mục tiêu, thay vì chỉ nhìn mẫu trong một công cụ phát triển?

## 23. Ghi nhớ

- **`<selectedcontent>` là thành phần hiển thị lựa chọn hiện tại** trong mô hình customizable `<select>`, không phải điều khiển dữ liệu riêng.
- Cấu trúc cơ bản là **`<select><button><selectedcontent></selectedcontent></button><option>…</option></select>`**.
- CSS **`appearance: base-select`** trên `select` và `::picker(select)` cho phép tùy biến trong môi trường hỗ trợ; không đồng nghĩa tính năng có mặt ở mọi trình duyệt.
- **Giá trị gửi form** đến từ `<select name="...">` và `<option value="...">` đang được chọn. Nhãn hiển thị phong phú, ảnh và bản sao trong `selectedcontent` **không thay thế giá trị đó**.
- Với một `select` chọn đơn có `selected` mặc định, hãy kiểm tra trạng thái bằng `select.value`, `selectedIndex` và `new FormData(form).get(name)`.
- `selected` là boolean; `selected="false"` vẫn mang nghĩa được chọn mặc định. `disabled` trên `select` làm trường không tham gia dữ liệu gửi.
- Trong trình duyệt không hỗ trợ tính năng mới, **select gốc phải vẫn đọc được, dùng được và gửi đúng mã**.
- Giữ văn bản option có nghĩa, sử dụng `label`, tránh phần tử tương tác con và kiểm thử bàn phím, focus, giá trị gửi cùng tình huống CSS/JS không hoạt động.
- Khi ứng dụng thay đổi nội dung option động, phải kiểm tra sự đồng bộ của nội dung **được sao chép** vào `selectedcontent`; dữ liệu chuẩn vẫn là trạng thái của `select`.

**Tài liệu tham khảo:** [HTML Living Standard – The select element](https://html.spec.whatwg.org/multipage/form-elements.html#the-select-element), [HTML Living Standard – The selectedcontent element](https://html.spec.whatwg.org/multipage/form-elements.html#the-selectedcontent-element), [MDN – selectedcontent](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/selectedcontent), [MDN – Customizable select elements](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Customizable_select), [Chrome for Developers – Customizable select](https://developer.chrome.com/blog/a-customizable-select), [MDN – FormData](https://developer.mozilla.org/en-US/docs/Web/API/FormData).
