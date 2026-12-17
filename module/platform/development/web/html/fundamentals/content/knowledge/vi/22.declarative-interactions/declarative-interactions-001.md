# `details`, `summary` và nội dung mở rộng thu gọn

Trong mô-đun **WEB_HTML**, chúng ta học xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận: cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Trình duyệt phân tích HTML thành DOM và tải những tài nguyên cần thiết để tạo trang. Vì vậy, một tương tác đơn giản nên tận dụng **hành vi gốc của HTML** khi có thể, thay vì buộc toàn bộ trang phụ thuộc JavaScript.

Ở chương **Tương tác khai báo**, cặp phần tử `<details>` và `<summary>` cho phép tác giả tạo vùng **mở rộng/thu gọn** (*disclosure*) bằng HTML. Người dùng có thể kích hoạt nhãn tóm tắt để xem hoặc ẩn nội dung, còn trình duyệt xử lý trạng thái và tương tác cơ bản. Đây là lựa chọn hữu ích cho câu hỏi thường gặp, giải thích bổ sung, ví dụ tùy chọn hay chi tiết kỹ thuật không cần xuất hiện đầy đủ ngay khi mở trang.

Tuy nhiên, `details` không phải “ẩn mọi thứ mà trình duyệt chưa tải” và cũng không phải nơi cất dữ liệu bí mật. Nội dung có thể **đã nằm trong DOM**, các tài nguyên bên trong vẫn có thể tạo yêu cầu tải và người dùng có thể không nhìn thấy nội dung quan trọng nếu tác giả đặt sai vị trí. Bài học này giúp bạn thiết kế một disclosure **có ý nghĩa, dùng được bằng bàn phím, bền vững khi tải chậm hoặc gặp lỗi**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **disclosure** với điều hướng, hộp thoại, tab và biểu mẫu; chọn `details` khi phù hợp.
2. Viết cấu trúc `details`/`summary` đúng ngữ nghĩa, xác định nội dung luôn hiển thị và nội dung chỉ hiện khi mở.
3. Giải thích thuộc tính boolean `open`, trạng thái mặc định, cách người dùng mở/đóng và sự khác nhau giữa `open` với `open="false"`.
4. Thiết kế văn bản `summary` ngắn, rõ mục đích, dễ hiểu với người dùng công nghệ hỗ trợ.
5. Sử dụng thuộc tính `name` cho một nhóm disclosure có hành vi mở loại trừ nhau, và hiểu những giới hạn hỗ trợ cần kiểm thử.
6. Trang trí bằng CSS mà không làm mất dấu hiệu mở/đóng hay chỉ báo focus.
7. Quan sát trạng thái với `HTMLDetailsElement.open`, sự kiện `toggle` và tăng cường bằng JavaScript khi thực sự cần.
8. Phân biệt **ẩn khỏi hiển thị** với **không tồn tại trong DOM**, **không gửi dữ liệu** và **không tải tài nguyên**.
9. Tạo trang FAQ hoàn chỉnh, kiểm thử bàn phím, CSS/JS lỗi, màn hình nhỏ và các trường hợp nội dung quan trọng bị che.

## 2. Disclosure là gì và khi nào nên dùng?

Một **disclosure** có hai trạng thái cơ bản:

- **Đóng:** người dùng thấy nhãn tóm tắt, chưa thấy phần nội dung chi tiết theo cách hiển thị thông thường.
- **Mở:** nhãn vẫn hiện, nội dung bổ sung được trình bày ngay bên dưới hoặc trong cùng vùng.

Người dùng chuyển giữa hai trạng thái bằng một hành động trực tiếp, thường là kích hoạt nhãn. Hành vi này phù hợp khi nội dung được mở ra **giải thích thêm về một mục đã nhận biết**.

Những ví dụ thường phù hợp:

- “Đọc cách tính phí vận chuyển” dưới bảng giá.
- “Những câu hỏi thường gặp” với câu hỏi và câu trả lời.
- “Xem thông tin kỹ thuật” dưới một sản phẩm.
- “Xem đoạn mã ví dụ” trong tài liệu học tập.
- “Giải thích thuật ngữ” trong một bài đọc dài.
- “Hiển thị bản chép lời” của một đoạn âm thanh ngắn nếu nội dung có sẵn bằng HTML.

Những trường hợp nên cân nhắc kỹ:

- **Nút điều hướng đến trang khác:** dùng `<a href>`, không dùng disclosure làm thay cho liên kết.
- **Chọn một trong nhiều mục:** cân nhắc `<select>`, radio hoặc mẫu tương tác phù hợp.
- **Hộp thoại yêu cầu xác nhận:** cân nhắc `<dialog>` và cơ chế tương tác/điều khiển focus liên quan.
- **Nội dung cần mọi người nhìn thấy trước khi hành động:** nên hiển thị trực tiếp thay vì đặt trong vùng đóng.
- **Một widget với logic phức tạp:** có thể cần một mẫu tương tác khác, nhưng chỉ thêm JavaScript khi có lý do rõ.

Đây là mục tiêu chính của HTML khai báo: tác giả **mô tả ý nghĩa và trạng thái ban đầu**, trình duyệt thực hiện phần lớn hành vi.

## 3. Cấu trúc tối thiểu và ý nghĩa của từng thẻ

Mẫu nhỏ nhất nên viết như sau:

```html
<details>
  <summary>Phí giao hàng được tính thế nào?</summary>
  <p>
    Phí giao hàng phụ thuộc địa chỉ nhận hàng và phương thức
    vận chuyển. Tổng phí được hiển thị trước khi xác nhận đơn.
  </p>
</details>
```

Ở đây:

1. `<details>` tạo vùng thông tin có trạng thái mở/đóng.
2. `<summary>` cung cấp **nhãn có thể kích hoạt** cho vùng.
3. Đoạn `<p>` sau `summary` là phần nội dung bổ sung.
4. Không có `open` nên vùng thường **đóng lúc ban đầu**.
5. Trình duyệt cung cấp cơ chế kích hoạt bằng chuột, chạm và bàn phím mà không cần một handler `onclick` tự viết.

### 3.1. `summary` nên là con trực tiếp đầu tiên

Một mẫu rõ ràng và đúng ngữ nghĩa đặt `summary` làm **phần tử con đầu tiên** của `details`:

```html
<details>
  <summary>Xem yêu cầu cấu hình</summary>
  <ul>
    <li>Trình duyệt có hỗ trợ HTML hiện đại.</li>
    <li>Kết nối mạng để tải những ví dụ từ máy chủ.</li>
  </ul>
</details>
```

Đừng tách `summary` ra ngoài rồi hy vọng nó tự điều khiển `details`:

```html
<!-- Sai về mô hình disclosure mong muốn. -->
<summary>Các yêu cầu cấu hình</summary>
<details>
  <p>Thông tin chi tiết...</p>
</details>
```

`summary` chỉ đảm nhận vai trò nhãn disclosure khi nằm đúng trong `details`. Trong phần tử `details` không có `summary` hợp lệ, trình duyệt có thể tạo **nhãn mặc định**, thường theo ngôn ngữ/cài đặt của nó. Điều đó không giúp người dùng hiểu **phần nội dung này là gì**. Hãy luôn tự viết nhãn có ý nghĩa.

### 3.2. Không đặt nhiều `summary` cạnh nhau để tạo nhiều nút

```html
<!-- Không nên: hai summary không có nghĩa là hai công tắc độc lập. -->
<details>
  <summary>Thông tin cơ bản</summary>
  <summary>Thông tin nâng cao</summary>
  <p>Nội dung...</p>
</details>
```

Một `details` đại diện cho **một trạng thái disclosure** và có **một nhãn điều khiển**. Nếu có hai nhóm nội dung riêng, tạo hai `details` với hai `summary` tương ứng hoặc chọn cấu trúc khác.

## 4. Thuộc tính boolean `open`: trạng thái mặc định

Để vùng **mở sẵn** khi trang được hiển thị, thêm thuộc tính `open`:

```html
<details open>
  <summary>Thông báo bảo trì</summary>
  <p>
    Trang sẽ có một khoảng thời gian bảo trì.
    Bạn có thể đọc hướng dẫn tiếp tục sử dụng bên dưới.
  </p>
</details>
```

`open` là một **thuộc tính boolean** của HTML: sự **hiện diện** của thuộc tính biểu thị trạng thái bật, bất kể chuỗi viết trong nó.

| Markup | Trạng thái ban đầu |
| --- | --- |
| `<details>` | Đóng. |
| `<details open>` | Mở. |
| `<details open="">` | Mở. |
| `<details open="open">` | Mở. |
| `<details open="false">` | **Vẫn mở.** |

Đây là lỗi rất phổ biến:

```html
<!-- Sai nếu tác giả muốn đóng. Thuộc tính open vẫn hiện diện. -->
<details open="false">
  <summary>Chi tiết</summary>
  <p>Nội dung...</p>
</details>
```

Muốn đóng ban đầu, **bỏ hoàn toàn thuộc tính `open`**:

```html
<details>
  <summary>Chi tiết</summary>
  <p>Nội dung...</p>
</details>
```

### 4.1. Khi người dùng tương tác, trạng thái thay đổi

Trình duyệt có thể thêm hoặc bỏ `open` khi người dùng kích hoạt `summary`. Trạng thái mở/đóng cũng xuất hiện qua thuộc tính DOM `details.open`:

```js
const section = document.querySelector("details");

console.log(section.open); // true nếu hiện đang mở.

section.open = true;  // Mở theo chương trình.
section.open = false; // Đóng theo chương trình.
```

Không nhầm `details.open` với thuộc tính `open` của cửa sổ hoặc một hàm JavaScript tên tương tự. Đây là property phản ánh trạng thái của **phần tử `details`**.

### 4.2. Khi nào nên dùng `open` mặc định?

Hãy xét nhu cầu thông tin:

- Nếu một cảnh báo hoặc hướng dẫn **phải được đọc trước khi thao tác**, tốt hơn là đặt **ngoài disclosure** hoặc để mở sẵn với ngữ cảnh rõ.
- Nếu một FAQ chỉ cung cấp thông tin tham khảo, để đóng ban đầu thường giúp trang ngắn gọn.
- Nếu phần nội dung liên quan đến một lỗi hiện tại, có thể mở sẵn khi server render trang lỗi, để người dùng không cần đoán chỗ sửa.
- Nếu in trang hoặc lưu nội dung, cần kiểm tra hành vi của nội dung đóng vì có thể không được in như phần mở.

Không nên quyết định trạng thái chỉ vì “đóng thì trông gọn hơn”. Người dùng có thể bỏ qua nội dung mà tác giả đã đặt quá sâu.

## 5. Tương tác bàn phím và công nghệ hỗ trợ

Trong trình duyệt hỗ trợ `details`/`summary`, `summary` hoạt động giống một **điểm kích hoạt disclosure**. Người dùng thường có thể:

1. Nhấn **Tab** đến `summary`.
2. Kích hoạt bằng **Enter** hoặc **Space** tùy hành vi trình duyệt/nền tảng.
3. Quan sát phần chi tiết xuất hiện hoặc biến mất.
4. Tiếp tục Tab tới những liên kết/điều khiển trong nội dung đã mở nếu có.

Trình duyệt/công nghệ hỗ trợ thường công bố tên của `summary` và trạng thái **đã mở/đã thu gọn**, nhưng lời đọc và phím thao tác cụ thể có thể khác theo môi trường. Cần kiểm thử bằng thiết bị và công nghệ hỗ trợ mà sản phẩm thực tế nhắm đến.

### 5.1. Không bổ sung ARIA trùng lặp khi không cần

```html
<!-- Nên: dùng hành vi và ngữ nghĩa gốc. -->
<details>
  <summary>Xem hướng dẫn chi tiết</summary>
  <p>Nội dung hướng dẫn...</p>
</details>
```

Thông thường **không cần** gán thủ công `role="button"`, `aria-expanded` hoặc `tabindex="0"` lên `summary`, vì trình duyệt đã cung cấp ngữ nghĩa và trạng thái của disclosure. Nếu cố tự quản lý thêm `aria-expanded="false"` rồi quên cập nhật khi mở, bạn có thể tạo ra thông tin **mâu thuẫn** với trạng thái thật.

Chỉ dùng ARIA khi giải quyết một yêu cầu đã được kiểm tra, không phải để “làm giàu” markup mà không hiểu tác dụng.

### 5.2. Văn bản `summary` là tên của điều khiển

So sánh:

```html
<!-- Không rõ phần mở ra là gì. -->
<details>
  <summary>Xem thêm</summary>
  <p>Điều kiện đổi trả...</p>
</details>

<!-- Tự mô tả tốt hơn. -->
<details>
  <summary>Điều kiện đổi trả sản phẩm</summary>
  <p>
    Sản phẩm có thể được yêu cầu đổi trả theo các điều kiện
    được công bố trên trang chính sách.
  </p>
</details>
```

Nhãn nên trả lời “**Tôi sẽ thấy gì khi mở?**”. Tránh một trang có mười `summary` cùng ghi “Chi tiết” khiến người dùng đọc danh sách điều khiển không phân biệt được mục nào.

### 5.3. Giữ dấu hiệu focus rõ

```css
details > summary:focus-visible {
  outline: 3px solid #185abc;
  outline-offset: 3px;
}
```

Đừng xóa toàn bộ `outline` chỉ để giao diện tối giản. Nếu thay dấu hiệu focus của trình duyệt, phải cung cấp kiểu **nhận biết được bằng mắt** cho bàn phím.

## 6. Nội dung bên trong `details` vẫn là HTML thực

Một `details` đang đóng có thể khiến phần nội dung chi tiết không được trình bày theo cách thông thường, nhưng các phần tử bên trong **vẫn thuộc tài liệu và cây DOM** sau khi trình duyệt phân tích HTML.

```html
<details>
  <summary>Xem mã ví dụ</summary>

  <p>Đây là một đoạn HTML:</p>
  <pre><code>&lt;h1&gt;Xin chào&lt;/h1&gt;</code></pre>

  <a href="/bai-tap/html">Mở bài tập thực hành</a>
</details>
```

Phân biệt ba khái niệm:

| Câu hỏi | Khi `details` đóng |
| --- | --- |
| Phần tử bên trong có tồn tại trong DOM không? | **Có**, nếu HTML đã được phân tích và phần tử được tạo. |
| Người dùng có nhìn thấy chi tiết như khi mở không? | **Không**, theo cách hiển thị disclosure thông thường. |
| Script có thể truy cập những phần tử bên trong không? | **Có** theo quyền và điều kiện của script trên trang. |
| Tất cả tài nguyên bên trong chắc chắn chưa được tải? | **Không**; việc tải có các quy tắc riêng. |
| Dữ liệu trong phần đóng có trở thành bí mật không? | **Không**; nó vẫn nằm ở phía client. |
| Một input trong phần đóng chắc chắn không được gửi không? | **Không**; quy tắc gửi form là vấn đề khác. |

### 6.1. `details` không phải công cụ bảo mật

```html
<!-- KHÔNG NÊN: bí mật nằm ngay trong HTML gửi tới người dùng. -->
<details>
  <summary>Thông tin quản trị</summary>
  <p>Mã nội bộ minh họa: ADMIN-SECRET-EXAMPLE</p>
</details>
```

Người dùng có thể mở disclosure, xem mã nguồn hoặc DevTools. Đừng đặt khóa API bí mật, mật khẩu quản trị, token nhạy cảm hay dữ liệu người dùng **không được phép biết** vào vùng đóng. Phân quyền và quyết định dữ liệu nào được trả về phải thực hiện **ở server trước khi render HTML**.

### 6.2. Đóng `details` không bảo đảm trì hoãn tải tài nguyên

```html
<details>
  <summary>Xem bản đồ</summary>
  <iframe
    src="https://maps.example.org/embed/location-a"
    title="Bản đồ địa điểm A"
    width="640"
    height="360">
  </iframe>
</details>
```

Đừng suy luận rằng chỉ khi người dùng mở thì iframe mới tải. Tùy loại tài nguyên, chính sách tải, thuộc tính như `loading="lazy"` và trình duyệt, request **có thể được thực hiện từ trước**. Điều này ảnh hưởng hiệu năng, dữ liệu di động và quyền riêng tư khi nhúng dịch vụ bên thứ ba.

Nếu nghiệp vụ yêu cầu **không tải bên thứ ba trước khi người dùng chấp thuận**, cần thiết kế cơ chế chỉ tạo hoặc cấp `src` cho iframe **sau hành động đồng ý**, đồng thời giữ đường truy cập thay thế không phụ thuộc script. `details` và `loading="lazy"` **không phải** cơ chế kiểm soát đồng ý hay cam kết không gửi request.

### 6.3. Nội dung quan trọng không nên phụ thuộc việc mở một chi tiết mơ hồ

Ví dụ thông báo:

```html
<h2>Đăng ký sự kiện</h2>
<p>
  Thời hạn đăng ký: trước 17:00 ngày 20/12/2026
  (giờ Việt Nam).
</p>

<details>
  <summary>Điều kiện tham gia và cách chuẩn bị</summary>
  <ul>
    <li>Chuẩn bị thiết bị có trình duyệt hiện đại.</li>
    <li>Kiểm tra kết nối mạng trước buổi học.</li>
  </ul>
</details>
```

Ở đây, **thời hạn quyết định hành động** vẫn hiện rõ trong trang. Điều kiện bổ sung được đặt trong disclosure để người muốn đọc thêm có thể mở.

Nếu một điều kiện ẩn có thể làm người dùng mất quyền lợi hoặc thao tác sai, hãy xem xét **đưa nó ra ngoài**, đặt nhãn rõ và cung cấp link trực tiếp đến chính sách.

## 7. Disclosure khác với các thành phần tương tác khác

| Thành phần/mẫu | Chức năng phù hợp | Có nên thay bằng `details` không? |
| --- | --- | --- |
| `<a href>` | Điều hướng đến URL hoặc fragment. | Không. Disclosure không tự thay việc điều hướng. |
| `<button>` | Thực hiện hành động tại chỗ. | Không, trừ trường hợp mục tiêu thực sự chỉ là mở/đóng nội dung. |
| `<dialog>` | Tạo hộp thoại, có thể là modal. | Không. `details` không khóa tương tác và không quản lý focus như modal. |
| `<select>` | Chọn một/một số giá trị của biểu mẫu. | Không. Mở/đóng nội dung không phải hành vi chọn dữ liệu. |
| `<details>` | Cho xem/ẩn thông tin bổ sung trong dòng đọc. | Có, chính mục đích của phần tử. |
| Tab giao diện | Đổi vùng nội dung được chọn trong một tập tab. | `details` không mặc nhiên có hành vi tab/tabpanel. |
| Tooltip | Giải thích ngắn gắn với một điều khiển. | `details` có thể quá nặng và khác mô hình tương tác. |
| Nội dung bắt buộc | Thông tin người dùng cần thấy trước khi quyết định. | Thường nên hiển thị trực tiếp hoặc mở sẵn, không ẩn tùy tiện. |

### 7.1. Không nhầm disclosure với popover hoặc menu

Khi mở `details`, nội dung thường tham gia luồng bố cục và có thể đẩy nội dung phía sau xuống. Nó không tự nổi trên giao diện như popover, không có cơ chế tự đóng khi click ngoài như một số mẫu khác, và không tự bẫy focus. Nếu thiết kế yêu cầu những đặc tính đó, cần chọn **mẫu tương tác phù hợp**.

### 7.2. Không đặt các liên kết điều hướng thiết yếu sau một `summary` chung chung

```html
<!-- Dễ làm người dùng bỏ lỡ đường liên hệ. -->
<details>
  <summary>Khác</summary>
  <a href="/tro-giup">Liên hệ hỗ trợ khi không truy cập được tài khoản</a>
</details>
```

Nếu đường khôi phục tài khoản là quan trọng, hãy đặt **liên kết rõ ràng ngoài disclosure** để người dùng có thể tìm thấy mà không phải đoán “Khác” nghĩa là gì.

## 8. CSS: tùy biến nhưng giữ tín hiệu mở/đóng

Trình duyệt thường hiển thị dấu tam giác hoặc marker cạnh `summary`. Marker giúp báo rằng đây là vùng có thể mở. Có thể thay đổi màu sắc, khoảng cách và nền theo thiết kế:

```html
<details class="help-item">
  <summary>Vì sao trang tải chậm?</summary>
  <p>
    Tài nguyên từ máy chủ và dịch vụ ngoài có thể đến chậm.
    Phần văn bản chính vẫn nên đọc được trước khi tất cả tải xong.
  </p>
</details>
```

```css
.help-item {
  border: 1px solid #888;
  border-radius: 0.5rem;
  padding: 0.75rem 1rem;
  margin-block: 0.75rem;
}

.help-item > summary {
  cursor: pointer;
  font-weight: 700;
}

.help-item > summary::marker {
  color: #155e75;
}

.help-item[open] {
  border-color: #155e75;
}

.help-item > summary:focus-visible {
  outline: 3px solid #155e75;
  outline-offset: 4px;
}
```

Kết quả:

- Vùng có viền để người dùng nhận biết nhóm.
- `summary` có con trỏ thích hợp và chữ rõ.
- Marker vẫn hiện theo cơ chế trình duyệt.
- Thuộc tính `[open]` giúp CSS đổi kiểu theo **trạng thái thật** mà không cần class do JavaScript cập nhật.
- Chỉ báo focus vẫn hoạt động với bàn phím.

### 8.1. Cẩn thận khi xóa marker

```css
/* Chỉ nên làm nếu thiết kế có dấu mở/đóng thay thế rõ ràng. */
details > summary {
  list-style: none;
}
```

Nếu xóa marker mà không thêm dấu thay thế, người dùng có thể không biết dòng chữ `summary` có thể bấm. Trình duyệt có thể có khác biệt về `::marker` và pseudo-element riêng cho marker trong các bản cũ; cần thử CSS trên các trình duyệt mục tiêu.

Một cách tăng cường có thể tạo dấu cộng/trừ bằng CSS:

```css
.faq-item > summary {
  list-style: none;
  cursor: pointer;
}

.faq-item > summary::before {
  content: "+ ";
  font-weight: 700;
}

.faq-item[open] > summary::before {
  content: "− ";
}

.faq-item > summary:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Dấu `+`/`−` chỉ là **trang trí**, không thay đổi ngữ nghĩa. Trạng thái mở/đóng vẫn nên được trình duyệt công bố qua disclosure gốc. Khi tắt CSS, marker mặc định và chức năng `summary` vẫn cần hoạt động.

### 8.2. CSS `display` có thể làm mất hành vi dễ nhận biết

Một số kiểu `display` đặc biệt áp dụng cho `summary` có thể thay đổi marker hoặc cách trình bày. Đừng tùy tiện dùng `display: contents` hay gỡ toàn bộ kiểu hiển thị gốc mà không kiểm thử bàn phím và công nghệ hỗ trợ.

Nếu muốn bố cục có biểu tượng và dòng chữ, ưu tiên CSS đơn giản trước, giữ `summary` làm **một vùng kích hoạt rõ ràng**.

## 9. JavaScript tăng cường: `open` và sự kiện `toggle`

Một disclosure đơn giản **không cần JavaScript**. Tuy nhiên, ứng dụng có thể cần đồng bộ trạng thái với một thông báo khác hoặc ghi nhận thao tác phục vụ kiểm thử.

```html
<details id="requirements">
  <summary>Yêu cầu trước khi bắt đầu</summary>
  <ul>
    <li>Mở tài liệu HTML bằng trình duyệt.</li>
    <li>Biết cách kiểm tra cây DOM qua DevTools.</li>
  </ul>
</details>

<p id="requirements-status">Danh sách đang được thu gọn.</p>
```

```js
const requirements = document.querySelector("#requirements");
const status = document.querySelector("#requirements-status");

function updateStatus() {
  status.textContent = requirements.open
    ? "Danh sách đã mở."
    : "Danh sách đang được thu gọn.";
}

requirements.addEventListener("toggle", updateStatus);
updateStatus();
```

Ở đây:

- `toggle` báo sự thay đổi trạng thái disclosure.
- `requirements.open` phản ánh trạng thái hiện tại.
- Script chỉ cập nhật **văn bản bổ sung**, không tạo lại hành vi mở/đóng.
- Nếu JavaScript không chạy, người dùng vẫn có thể mở `summary` và đọc danh sách.

### 9.1. Một số đặc điểm của sự kiện `toggle`

Sự kiện `toggle` thường được phát **sau khi trạng thái đã thay đổi**, và trình duyệt có thể gộp những thay đổi liên tiếp trước khi thông báo. Vì thế, không nên coi mỗi thao tác gán `open` đều tạo một sự kiện độc lập được nhận ngay lập tức.

`toggle` cũng không phải một “sự kiện có thể hủy” để ngăn người dùng mở vùng bằng `preventDefault()`. Nếu một disclosure không nên mở, bạn cần xem lại thiết kế thay vì cố dùng `toggle` để khóa chức năng gốc.

### 9.2. Mở vùng theo một thao tác riêng

Có thể dùng nút riêng để giúp người dùng đi đến một phần giải thích dài:

```html
<button type="button" id="show-policy">
  Mở phần giải thích điều kiện đổi trả
</button>

<details id="return-policy">
  <summary>Điều kiện đổi trả sản phẩm</summary>
  <p>Thông tin chính sách được trình bày ở đây...</p>
</details>
```

```js
const showPolicy = document.querySelector("#show-policy");
const policy = document.querySelector("#return-policy");

showPolicy.addEventListener("click", () => {
  policy.open = true;
  policy.querySelector("summary").focus();
});
```

Đây là một ví dụ **tăng cường**. Nếu nút phụ là con đường duy nhất để xem nội dung mà script không chạy, người dùng sẽ bị chặn; trong mẫu này `summary` vẫn là điều khiển gốc. Khi chuyển focus bằng script, hãy kiểm tra có phù hợp ngữ cảnh đọc và mong đợi của người dùng không.

### 9.3. Đừng chuyển một disclosure gốc thành hệ thống trạng thái JavaScript bắt buộc

Phản ví dụ thường thấy:

```html
<!-- Đây không phải disclosure gốc; chỉ để so sánh. -->
<div class="fake-summary" onclick="toggleDetails()">
  Xem thông tin
</div>
<div class="fake-content" style="display:none">
  Nội dung chi tiết...
</div>
```

Nếu script không tải, nội dung không thể mở. `div` cũng không tự cung cấp tương tác Enter/Space, tên điều khiển, focus và trạng thái. Để đạt tương đương cần tự xử lý nhiều phần hơn — trong khi `details` đã có sẵn chính xác hành vi mà bài toán đơn giản cần.

## 10. Thuộc tính `name`: nhóm disclosure có hành vi mở loại trừ nhau

Khi có nhiều `details`, một câu hỏi thiết kế là: **người dùng có được mở nhiều vùng cùng lúc không?**

Mặc định, các `details` độc lập:

```html
<details>
  <summary>Phương thức thanh toán</summary>
  <p>Chúng tôi hỗ trợ các hình thức thanh toán được công bố.</p>
</details>

<details>
  <summary>Thời gian giao hàng</summary>
  <p>Thời gian dự kiến được hiển thị trước khi xác nhận đơn.</p>
</details>
```

Người dùng có thể mở **cả hai** vùng để so sánh thông tin. Điều này có ích khi các chi tiết liên quan và người dùng muốn đọc đồng thời.

### 10.1. Dùng `name` khi muốn mỗi lúc chỉ một vùng mở

HTML có thuộc tính `name` cho `details` để tạo **nhóm mở loại trừ nhau**, thường gọi nôm na là *accordion* khai báo:

```html
<section aria-labelledby="help-title">
  <h2 id="help-title">Câu hỏi về đơn hàng</h2>

  <details name="order-help" open>
    <summary>Làm sao kiểm tra trạng thái đơn?</summary>
    <p>Truy cập trang Đơn hàng và chọn đơn cần tra cứu.</p>
  </details>

  <details name="order-help">
    <summary>Khi nào có thể đổi địa chỉ giao?</summary>
    <p>Thay đổi địa chỉ tùy thuộc trạng thái xử lý đơn hàng.</p>
  </details>

  <details name="order-help">
    <summary>Làm thế nào yêu cầu hỗ trợ?</summary>
    <p>Truy cập trang Trợ giúp để gửi yêu cầu.</p>
  </details>
</section>
```

Khi trình duyệt hỗ trợ tính năng nhóm này, việc mở một thành viên sẽ làm thành viên đang mở khác trong **cùng nhóm** đóng lại. Nhờ đó, trang có thể giữ vùng FAQ gọn gàng mà không cần tự viết logic “đóng tất cả rồi mở mục mới”.

Những điểm cần nhớ:

- Các thành viên dùng **cùng giá trị `name` khác rỗng** để thuộc một nhóm.
- `name` ở đây là tên **nhóm disclosure**, không phải `name` của trường gửi biểu mẫu.
- Không nhất thiết phải là các anh em trực tiếp của cùng một container, nhưng nên **đặt các thành viên gần nhau** để người dùng hiểu chúng có quan hệ.
- Mẫu HTML nên có **tối đa một** thành viên trong cùng nhóm được khai báo `open` ban đầu.
- Một nhóm riêng nên dùng một tên khác: `name="shipping-help"` chẳng hạn, để hai nhóm không vô tình điều khiển trạng thái của nhau.
- Các bản trình duyệt cũ có thể không hỗ trợ hành vi loại trừ của `name`; khi đó các vùng thường vẫn hoạt động như `details` độc lập. Cần kiểm thử trên trình duyệt mục tiêu.

### 10.2. Sai lầm: đặt `open` cho mọi phần tử cùng nhóm

```html
<!-- Không nên: nhiều thành viên cùng nhóm đều khai báo open. -->
<details name="faq" open>
  <summary>Câu A</summary>
  <p>Trả lời A.</p>
</details>

<details name="faq" open>
  <summary>Câu B</summary>
  <p>Trả lời B.</p>
</details>
```

Nếu cần phần đầu tiên mở sẵn, **chỉ đặt `open` cho một phần tử**. Khi người dùng mở phần B, trình duyệt hỗ trợ nhóm có thể đóng phần A. Đừng dựa vào thứ tự thực thi ngẫu nhiên để quyết định mục nào “thắng” khi nhiều phần tử mở sẵn.

### 10.3. Khi nào không nên mở loại trừ?

Không ép cơ chế “mỗi lúc chỉ một mục” nếu người dùng cần:

- So sánh hai định nghĩa hoặc hai điều kiện cạnh nhau.
- Sao chép một đoạn mã rồi đối chiếu với đoạn mã khác.
- Xem nhiều hướng dẫn liên quan trong cùng một quá trình.
- Giữ một phần thông tin tham khảo mở trong khi thực hiện nhiệm vụ bên dưới.

**Gọn giao diện** không luôn đồng nghĩa **dễ sử dụng**. Mặc định độc lập có thể tốt hơn khi việc đóng tự động làm người dùng mất bối cảnh.

## 11. Lựa chọn nội dung trong vùng đóng

Nội dung bên trong `details` có thể là nhiều phần tử HTML hợp lệ: đoạn văn, danh sách, bảng, liên kết, hình ảnh và thậm chí điều khiển biểu mẫu. Nhưng cần cân nhắc **mức độ quan trọng**, **thứ tự đọc** và **trạng thái đang đóng**.

### 11.1. Đoạn văn và danh sách: trường hợp đơn giản nhất

```html
<details>
  <summary>Chuẩn bị gì trước buổi học?</summary>
  <ol>
    <li>Cài đặt hoặc mở trình duyệt hiện đại.</li>
    <li>Chuẩn bị trình soạn thảo văn bản.</li>
    <li>Lưu tệp có phần mở rộng <code>.html</code>.</li>
  </ol>
</details>
```

Đây là mô hình disclosure lý tưởng: người dùng biết rõ chủ đề, mở ra sẽ thấy một danh sách có thứ tự.

### 11.2. Bảng: phải giữ cấu trúc ngữ nghĩa

```html
<details>
  <summary>So sánh phương thức nhận thông báo</summary>

  <table>
    <caption>Đặc điểm các phương thức</caption>
    <thead>
      <tr>
        <th scope="col">Phương thức</th>
        <th scope="col">Cần kết nối mạng?</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Email</th>
        <td>Có, khi gửi và nhận.</td>
      </tr>
      <tr>
        <th scope="row">Thông báo tại trang</th>
        <td>Tùy chức năng và trạng thái tải trang.</td>
      </tr>
    </tbody>
  </table>
</details>
```

`details` không biến bảng thành ảnh hoặc chuỗi chữ. Vẫn cần `caption`, `th` và `scope` phù hợp để người dùng đọc cấu trúc bảng.

### 11.3. Liên kết trong nội dung đã mở

```html
<details>
  <summary>Tìm hiểu chính sách đổi trả</summary>
  <p>
    Bạn có thể đọc
    <a href="/chinh-sach/doi-tra">chính sách đổi trả đầy đủ</a>
    hoặc <a href="/tro-giup">liên hệ hỗ trợ</a>.
  </p>
</details>
```

Liên kết vẫn là `a[href]` thật. Khi disclosure đóng, các liên kết bên trong không nên trở thành điểm Tab **không nhìn thấy**; hành vi gốc của trình duyệt phải được kiểm thử, nhất là khi bạn tùy biến `display`/`visibility` bằng CSS.

Nếu một liên kết là **con đường duy nhất để khôi phục tài khoản hoặc gửi biểu mẫu**, cân nhắc đặt nó **ngoài vùng đóng** để người dùng tìm thấy ngay.

### 11.4. Đừng đặt điều khiển tương tác khác ngay trong `summary` nếu không cần

Ví dụ dễ gây xung đột thao tác:

```html
<!-- Không nên nếu không có lý do thiết kế đặc biệt. -->
<details>
  <summary>
    Câu hỏi trợ giúp
    <button type="button">Gửi phản hồi</button>
  </summary>
  <p>Câu trả lời...</p>
</details>
```

Khi có nút hay liên kết **bên trong vùng kích hoạt**, người dùng có thể khó phân biệt thao tác “mở chi tiết” và “kích hoạt nút” hoặc gặp thứ tự focus không mong muốn. Thay vào đó:

```html
<details>
  <summary>Câu hỏi trợ giúp</summary>
  <p>Câu trả lời...</p>
  <button type="button">Gửi phản hồi về câu trả lời</button>
</details>
```

Nút bên trong phần mở chỉ nên có nếu ứng dụng triển khai một hành động tại chỗ có ý nghĩa; trong một trang tĩnh, nếu mục tiêu là điều hướng, hãy dùng liên kết `a[href]` thay vì nút không có handler.

### 11.5. Điều khiển biểu mẫu bị thu gọn vẫn có thể được gửi

Giả sử một biểu mẫu có thông tin bổ sung:

```html
<form action="/gui-yeu-cau" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <details>
    <summary>Thông tin bổ sung</summary>
    <label for="reference">Mã tham chiếu (tùy chọn)</label>
    <input id="reference" name="reference" value="REF-101">
  </details>

  <button type="submit">Gửi yêu cầu</button>
</form>
```

Ngay cả khi disclosure đóng, `input name="reference" value="REF-101"` vẫn là một điều khiển thuộc form, không bị `disabled`. Theo quy tắc form thông thường, nó **có thể tạo entry `reference=REF-101` khi gửi**. Tình trạng đóng `details` **không tự** tương đương với vô hiệu hóa trường.

Một ô `required` đặt trong vùng đóng còn có thể làm quy trình gửi và xử lý focus lỗi **khó hiểu**: trình duyệt có thể cần tìm và trình bày một trường mà người dùng không thấy. Đừng đặt các trường bắt buộc hoặc lỗi quan trọng vào disclosure đang đóng mà không kiểm thử cách trình duyệt và công nghệ hỗ trợ xử lý tình huống đó. Với thông tin cần hoàn thành để gửi, **hiển thị trực tiếp** thường là lựa chọn tốt hơn.

## 12. Nội dung dài, liên kết fragment, tìm kiếm và in ấn

`details` rất hữu ích nhưng không phải công cụ tổ chức mọi nội dung dài của website.

### 12.1. Trang chính sách dài nên có tiêu đề và URL ổn định

Nếu một disclosure chứa hàng chục đoạn và bảng dữ liệu lớn, người dùng có thể:

- Khó tìm vị trí cần đọc.
- Phải mở đi mở lại để đối chiếu với phần khác.
- Không biết chính sách thay đổi khi nào.
- Khó in hoặc chia sẻ một đoạn cụ thể.

Đối với tài liệu lớn, cân nhắc **trang riêng** có cấu trúc heading, mục lục và liên kết tới từng phần. Có thể giữ một đoạn tóm tắt trong `details`, kèm link tới tài liệu đầy đủ:

```html
<details>
  <summary>Tóm tắt quy định bảo hành</summary>
  <p>
    Thời hạn và điều kiện cụ thể phụ thuộc loại sản phẩm.
  </p>
  <p>
    <a href="/bao-hanh">Đọc toàn bộ quy định bảo hành</a>.
  </p>
</details>
```

### 12.2. Liên kết tới fragment bên trong disclosure

```html
<p>
  <a href="#refund-step">Đi đến bước yêu cầu hoàn tiền</a>.
</p>

<details>
  <summary>Các bước yêu cầu hoàn tiền</summary>
  <ol>
    <li id="refund-step">Mở trang yêu cầu hỗ trợ.</li>
    <li>Chọn đơn hàng cần xử lý.</li>
  </ol>
</details>
```

Nhiều trình duyệt hiện đại có cơ chế **tự bộc lộ nội dung chi tiết khi điều hướng tới mục tiêu fragment bên trong vùng đóng**; hành vi này phụ thuộc cách triển khai và hoàn cảnh. Không dựa hoàn toàn vào tính năng đó để đảm bảo mọi đường dẫn tới nội dung quan trọng đều dùng được trên mọi trình duyệt. Hãy thử URL fragment thực tế, kể cả khi tải trang trực tiếp với `#refund-step`.

Nếu một hướng dẫn cần được chia sẻ và truy cập ổn định, một `id` trong phần nội dung **hiển thị trực tiếp** hoặc một trang tài liệu riêng thường dễ dự đoán hơn.

### 12.3. Tìm trong trang và chỉ mục

Nội dung của disclosure có thể nằm trong HTML và được công cụ tìm kiếm/trình duyệt xử lý khác nhau. Đừng giả định:

- Đóng `details` nghĩa là nội dung **không thể** được tìm thấy.
- Mở `details` đồng nghĩa nội dung chắc chắn được mọi hệ thống lập chỉ mục giống hệt phần luôn hiển thị.
- Người dùng nhấn tìm trong trang lúc nào cũng có cùng hành vi tự mở vùng trong mọi môi trường.

Đối với nội dung pháp lý hoặc nghiệp vụ quan trọng, hãy xuất bản tài liệu có cấu trúc rõ và kiểm tra chức năng tìm trong trang, liên kết sâu và công cụ hỗ trợ.

### 12.4. In tài liệu khi có disclosure đóng

Một vùng đang đóng có thể **không in phần nội dung chi tiết** theo cách thông thường. Nếu tài liệu cần in đầy đủ, hãy cung cấp **bản in/HTML độc lập** hoặc triển khai chức năng in có chủ đích và kiểm thử trước khi phát hành. CSS `@media print` đơn thuần không thể thay trạng thái `open` một cách đáng tin cậy như một tương tác.

Đừng đặt một điều khoản bắt buộc phải đọc trong disclosure rồi coi tệp in từ trình duyệt luôn chứa điều khoản đó.

## 13. Ví dụ hoàn chỉnh: trang FAQ cho một khóa học HTML

Mục tiêu: tạo trang câu hỏi thường gặp **không phụ thuộc JavaScript**, dễ dùng bằng bàn phím, hiển thị thời gian/sự kiện thiết yếu ở ngoài disclosure, có FAQ độc lập và một nhóm mở loại trừ nhau.

Các URL `/khoa-hoc`, `/dang-ky`, `/tro-giup` trong ví dụ chỉ là route **giả định**. Trang thật phải triển khai/kiểm tra các đích liên kết trước khi xuất bản.

### 13.1. Tài liệu HTML đầy đủ

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Câu hỏi thường gặp — Khóa học HTML</title>
    <style>
      body {
        font-family: system-ui, sans-serif;
        line-height: 1.6;
        max-width: 50rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
      }
      .faq-item {
        padding: 0.75rem 1rem;
        margin-block: 0.75rem;
        border: 1px solid #888;
        border-radius: 0.5rem;
      }
      .faq-item > summary {
        cursor: pointer;
        font-weight: 700;
      }
      .faq-item[open] {
        border-color: #155e75;
      }
      :where(a, button, summary):focus-visible {
        outline: 3px solid #185abc;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/khoa-hoc">Khóa học</a>
        <a href="/tro-giup">Trợ giúp</a>
      </nav>
    </header>

    <main id="main-content" tabindex="-1">
      <h1>Câu hỏi thường gặp về khóa học HTML</h1>
      <p>
        Buổi học minh họa bắt đầu lúc
        <time datetime="2026-12-20T09:00:00+07:00">
          09:00 ngày 20/12/2026 (UTC+07:00)
        </time>.
      </p>
      <p>
        Nếu cần đăng ký, hãy
        <a href="/dang-ky">mở trang đăng ký</a>.
        Thông tin này vẫn hiển thị khi tất cả FAQ đang đóng.
      </p>

      <section aria-labelledby="quick-faq">
        <h2 id="quick-faq">Học và chuẩn bị</h2>

        <details class="faq-item">
          <summary>Cần kiến thức nào trước khi bắt đầu?</summary>
          <p>
            Bạn chỉ cần biết sử dụng trình duyệt và tạo một tệp văn bản.
            Bài học sẽ giới thiệu cấu trúc tài liệu HTML từ đầu.
          </p>
        </details>

        <details class="faq-item">
          <summary>Cần chuẩn bị công cụ gì?</summary>
          <ul>
            <li>Trình duyệt web.</li>
            <li>Trình soạn thảo văn bản hoặc mã nguồn.</li>
            <li>Một thư mục để lưu các bài tập HTML.</li>
          </ul>
        </details>

        <details class="faq-item">
          <summary>Có thể học nếu video không tải không?</summary>
          <p>
            Có. Hãy đọc tài liệu và làm các bài thực hành HTML
            có kèm ví dụ bằng chữ. Video chỉ là một cách minh họa.
          </p>
          <p>
            <a href="/khoa-hoc">Mở tài liệu khóa học</a>.
          </p>
        </details>
      </section>

      <section aria-labelledby="support-faq">
        <h2 id="support-faq">Chính sách và hỗ trợ</h2>
        <p>
          Trong nhóm sau, khi trình duyệt hỗ trợ thuộc tính
          <code>name</code>, chỉ một mục được mở mỗi lúc.
        </p>

        <details class="faq-item" name="policy-faq" open>
          <summary>Thông tin học phí ở đâu?</summary>
          <p>
            Học phí và những khoản thu được công bố ở
            <a href="/khoa-hoc">trang khóa học</a>.
          </p>
        </details>

        <details class="faq-item" name="policy-faq">
          <summary>Nếu gặp lỗi truy cập tài liệu thì sao?</summary>
          <p>
            Bạn có thể thử tải lại trang hoặc
            <a href="/tro-giup">liên hệ hỗ trợ</a>.
          </p>
        </details>

        <details class="faq-item" name="policy-faq">
          <summary>Làm sao tìm thông tin đăng ký?</summary>
          <p>
            <a href="/dang-ky">Mở trang đăng ký</a>
            để xem điều kiện và biểu mẫu.
          </p>
        </details>
      </section>

      <section aria-labelledby="contact-title">
        <h2 id="contact-title">Vẫn chưa tìm được câu trả lời?</h2>
        <p>
          <a href="/tro-giup">Đến Trung tâm trợ giúp</a>.
          Liên kết này không bị ẩn trong disclosure.
        </p>
      </section>
    </main>

    <footer>
      <p>Trang FAQ minh họa cho bài học HTML.</p>
    </footer>
  </body>
</html>
```

### 13.2. Vì sao mẫu này là một ứng dụng của progressive enhancement?

1. Tất cả câu hỏi, câu trả lời và link đều nằm trong **HTML ban đầu**, không được tạo muộn bằng script.
2. Trình duyệt có hành vi `details` gốc, nên người dùng mở/đóng không cần JavaScript.
3. CSS chỉ giúp bố cục, marker và focus dễ nhận biết; nếu stylesheet lỗi, markup vẫn có ý nghĩa và tính năng gốc còn hoạt động.
4. `name="policy-faq"` tăng cường nhóm loại trừ khi được hỗ trợ; nếu không, các disclosure vẫn mở độc lập và **nội dung không mất**.
5. Thời gian, trang đăng ký và Trung tâm trợ giúp nằm **ngoài vùng đóng**, nên người dùng không cần mở FAQ để hoàn thành tác vụ quan trọng.
6. `label` điều hướng và heading `h1`/`h2` giúp người dùng nhận biết cấu trúc trang.
7. Trang không yêu cầu tài nguyên bên thứ ba để mở FAQ; nếu mạng chậm, người dùng vẫn thấy nội dung HTML đã tải.

### 13.3. Phân biệt “HTML đã viết” với “trang đã triển khai”

Trang trên không tự tạo route `/khoa-hoc`, `/dang-ky` hay `/tro-giup`. Một triển khai thật phải kiểm tra những URL đó tồn tại, không chặn người dùng không phù hợp và có nội dung đúng. Nếu liên kết chỉ là ví dụ chưa được triển khai, đừng tuyên bố người dùng đã có phương án hỗ trợ đầy đủ.

Tương tự, thông tin sự kiện ghi trong trang là **dữ liệu minh họa** của bài học; phải thay bằng thời gian/thông tin thật trước khi sử dụng cho một sự kiện thực tế.

## 14. Các lỗi và ngộ nhận thường gặp

| Lỗi hoặc ngộ nhận | Vì sao có vấn đề? | Cách làm phù hợp |
| --- | --- | --- |
| Bỏ `summary` khỏi `details` | Trình duyệt có thể tạo nhãn mặc định khó hiểu. | Viết một `summary` có nội dung cụ thể làm con đầu tiên. |
| Dùng `<summary>` đứng ngoài `details` | Không tạo disclosure như mong muốn. | Lồng `summary` đúng trong `details`. |
| Viết `open="false"` để đóng | Thuộc tính boolean vẫn có mặt nên vùng mở. | Bỏ `open` nếu muốn đóng ban đầu. |
| Dùng `div onclick` thay thế hoàn toàn | Mất hành vi bàn phím, ngữ nghĩa và phụ thuộc script. | Dùng `details`/`summary` gốc. |
| Đặt mọi nhãn là “Xem thêm” | Người dùng khó phân biệt nội dung từng mục. | Nhãn nêu rõ thông tin được mở. |
| Tự thêm `role="button"`/`aria-expanded` lên `summary` | Có thể tạo trạng thái thừa hoặc mâu thuẫn. | Dùng ngữ nghĩa gốc nếu đủ. |
| Xóa marker, không thay dấu nhận biết | Nội dung trông như chữ thường, người dùng không biết có thể mở. | Giữ marker hoặc cung cấp ký hiệu/kiểu rõ ràng. |
| Xóa `outline` mà không có kiểu khác | Người dùng bàn phím không thấy focus. | Dùng `:focus-visible` có tương phản phù hợp. |
| Ẩn thông tin khẩn cấp trong FAQ đóng | Người dùng có thể không thấy thông báo quan trọng. | Đưa phần thiết yếu ra ngoài hoặc mở sẵn có lý do. |
| Nghĩ `details` đóng sẽ chặn tải iframe | Tài nguyên vẫn có thể tải theo cơ chế riêng. | Không dùng `details` như biện pháp chặn request/đồng ý. |
| Dùng `details` để che bí mật | HTML vẫn ở client/DOM. | Không trả dữ liệu không được phép xem. |
| Đặt input `required` trong vùng đóng mà không thử | Người dùng có thể khó thấy/sửa lỗi validation. | Hiển thị trường quan trọng, kiểm thử focus và lỗi. |
| Nghĩ trường trong `details` đóng không được gửi | Trạng thái disclosure không tự vô hiệu hóa input. | Xem `name`, `disabled`, form owner, trạng thái giá trị. |
| Mọi `details` cùng `name` dù khác nhóm | Các mục có thể vô tình làm nhau đóng. | Dùng tên nhóm duy nhất cho mỗi nhóm có liên quan. |
| Khai báo nhiều `open` cùng một nhóm | Trạng thái ban đầu xung đột với mô hình loại trừ. | Tối đa một phần tử mở sẵn trong nhóm. |
| Bắt mọi FAQ phải đóng loại trừ | Người dùng khó so sánh nội dung giữa hai vùng. | Chọn độc lập hoặc nhóm theo nhu cầu thực tế. |
| Dùng `toggle` để luôn hủy sự kiện mở | `toggle` không phải cơ chế hủy hành vi gốc. | Để disclosure gốc hoạt động, hoặc chọn mô hình phù hợp khác. |
| Nghĩ CSS/JS lỗi thì trang hết dùng được | Nếu khai báo đúng, disclosure gốc vẫn hoạt động. | Không phụ thuộc vào custom widget không cần thiết. |
| Dùng `details` làm modal/dialog | Không quản lý focus và lớp phủ như hộp thoại. | Dùng `dialog` cho nhiệm vụ hộp thoại. |
| Cho rằng validator chứng minh trợ năng hoàn hảo | Validator không kiểm tra ngữ cảnh, nhãn hay focus thực tế. | Kiểm thử người dùng, bàn phím và công nghệ hỗ trợ. |

## 15. Quy trình kiểm thử `details`/`summary`

### 15.1. Kiểm tra cấu trúc ban đầu

Mở trang và dùng **DevTools → Elements**:

1. Xác nhận từng `details` có `summary` làm phần tử con đầu tiên.
2. Xác nhận phần mở có nội dung HTML thực, không chỉ là lời hứa “sẽ tải sau”.
3. Kiểm tra `open` trên mục nào cần mở sẵn; tránh `open="false"`.
4. Nếu có nhóm loại trừ, kiểm tra giá trị `name` và số lượng mục `open` ban đầu.
5. Xem nội dung quan trọng và đường hỗ trợ đã ở ngoài disclosure chưa.

### 15.2. Kiểm tra bằng bàn phím

1. Không dùng chuột, nhấn **Tab** đến một `summary`.
2. Kiểm tra **focus nhìn thấy** trên dòng câu hỏi.
3. Kích hoạt bằng Enter hoặc Space theo nền tảng.
4. Quan sát phần trả lời hiện/ẩn và thử tiếp tục Tab vào liên kết trong phần mở.
5. Đóng disclosure; xác nhận các liên kết trong phần đang đóng không trở thành các điểm focus vô hình.
6. Thử nhóm `name`: mở mục B có làm mục A đóng như kỳ vọng trên trình duyệt mục tiêu không?

### 15.3. Kiểm tra công nghệ hỗ trợ

Với trình đọc màn hình hoặc công cụ trợ năng có sẵn, kiểm tra:

- Nhãn `summary` có được công bố rõ ràng không?
- Người dùng có nhận biết trạng thái mở/đóng không?
- Thứ tự tiêu đề và nội dung bên trong có hợp lý không?
- Các câu hỏi có đủ phân biệt, không chỉ là “Xem thêm” lặp lại?
- Người dùng có thể tới đường hỗ trợ mà không phải mở nhiều lớp không?

Đừng đánh giá trợ năng chỉ bằng cách nhìn marker hoặc kiểm tra code; các công nghệ hỗ trợ có thể công bố phần tử hơi khác nhau.

### 15.4. Tắt JavaScript, CSS và thử màn hình nhỏ

Thử từng điều kiện:

| Điều kiện | Kỳ vọng |
| --- | --- |
| JavaScript không chạy | Disclosure gốc vẫn mở/đóng; nội dung đã có trong HTML. |
| CSS bị chặn | Người dùng vẫn thấy tên `summary`, marker/hành vi mặc định và nội dung khi mở. |
| Viewport hẹp | Nội dung bên trong không vượt ra ngoài màn hình, link dễ kích hoạt. |
| Phóng to văn bản | Câu hỏi, marker và phần trả lời không đè lên nhau. |
| Mạng chậm | Nội dung HTML không đợi script bên thứ ba chỉ để mở FAQ. |
| Link fragment | Thử đi đến `id` trong vùng đóng; có đường thay thế khi hành vi khác nhau. |
| In trang | Kiểm tra phần nội dung đóng có được in theo yêu cầu sản phẩm không. |
| Nhiều trình duyệt | Kiểm tra `name` và những tùy biến CSS/marker có hỗ trợ không. |

### 15.5. Quan sát trạng thái và `toggle`

Với phần tử có `id="faq-one"`:

```html
<details id="faq-one">
  <summary>Điều gì xảy ra khi mở?</summary>
  <p>Thuộc tính open sẽ phản ánh trạng thái đang mở.</p>
</details>
```

Trong Console:

```js
const faq = document.querySelector("#faq-one");

console.log("Trạng thái:", faq.open);
console.log("Có thuộc tính open:", faq.hasAttribute("open"));

faq.addEventListener("toggle", () => {
  console.log("Đã thay đổi. open =", faq.open);
});

// Thử kích hoạt summary bằng bàn phím hoặc chuột.
```

Sau khi mở, `faq.open` và `faq.hasAttribute("open")` đều phản ánh trạng thái mở. Thay đổi nhanh có thể được gộp khi phát `toggle`; không dùng số lần nhận sự kiện như một bản ghi tuyệt đối mọi lần gán property.

## 16. Bài thực hành: xây trang FAQ có nhóm mở độc lập và nhóm loại trừ

### 16.1. Tình huống

Một website học HTML cần giới thiệu bài học và thông tin hỗ trợ. Yêu cầu dữ liệu minh họa:

- Tên trang: **Câu hỏi thường gặp về khóa HTML cơ bản**.
- Thời điểm buổi học: **09:00 ngày 20/12/2026, UTC+07:00**.
- Đường đăng ký `/dang-ky`.
- Đường trợ giúp `/tro-giup`.
- Phần “Chuẩn bị học” gồm **hai câu hỏi mở độc lập**:
  - “Cần cài phần mềm gì?” — Có thể dùng trình duyệt và trình soạn thảo văn bản.
  - “Có tài liệu khi video lỗi không?” — Có tài liệu HTML bằng chữ; liên kết `/tai-lieu/html`.
- Phần “Đăng ký và hỗ trợ” gồm **ba câu hỏi mở loại trừ nhau** dùng chung `name="support-faq"`:
  - “Đăng ký bằng cách nào?” — Mở trang `/dang-ky`.
  - “Nếu quên thông tin đăng ký?” — Xem `/tro-giup`.
  - “Liên hệ khi tài nguyên không tải?” — Xem `/tro-giup`.

### 16.2. Nhiệm vụ

1. Tạo tài liệu đầy đủ có `<!doctype html>`, `html lang="vi"`, `meta charset`, viewport, `title`, `main` và `h1`.
2. Đưa **thời điểm buổi học** và liên kết **Đăng ký** **ra ngoài tất cả `details`**.
3. Tạo hai mục `details` độc lập trong phần “Chuẩn bị học”, mỗi mục có đúng một `summary` rõ nghĩa.
4. Tạo ba mục `details name="support-faq"` trong phần “Đăng ký và hỗ trợ”; chỉ mục đầu tiên có `open` ban đầu.
5. Giữ liên kết `/tro-giup` ở cuối trang **ngoài disclosure**.
6. Viết CSS có `:focus-visible`, giữ marker hoặc thay bằng ký hiệu mở/đóng dễ nhận biết.
7. Không dùng JavaScript để tạo tương tác mở/đóng; giải thích vì sao HTML gốc vẫn hoạt động khi JS tắt.
8. Dự đoán kết quả khi người dùng mở hai mục chuẩn bị, rồi lần lượt mở mục hỗ trợ thứ hai và thứ ba.
9. Kiểm tra `open="false"` có đúng nghĩa “đóng” không.
10. Trình bày cách thử trạng thái với `details.open` và giải thích vì sao một iframe trong `details` đóng **không bảo đảm** chưa tải.

### 16.3. Một đáp án HTML để tự đối chiếu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>FAQ khóa HTML cơ bản</title>
    <style>
      body {
        font-family: system-ui, sans-serif;
        line-height: 1.6;
        max-width: 48rem;
        margin: 1rem auto;
        padding: 0 1rem;
      }
      details {
        margin: 0.75rem 0;
        padding: 0.75rem 1rem;
        border: 1px solid #777;
        border-radius: 0.5rem;
      }
      summary {
        cursor: pointer;
        font-weight: 700;
      }
      summary:focus-visible,
      a:focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 4px;
      }
      details[open] {
        border-color: #155e75;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Câu hỏi thường gặp về khóa HTML cơ bản</h1>
      <p>
        Buổi học bắt đầu:
        <time datetime="2026-12-20T09:00:00+07:00">
          09:00 ngày 20/12/2026 (UTC+07:00)
        </time>.
      </p>
      <p>
        <a href="/dang-ky">Mở trang đăng ký khóa học</a>.
      </p>

      <section aria-labelledby="prepare-title">
        <h2 id="prepare-title">Chuẩn bị học</h2>

        <details>
          <summary>Cần cài phần mềm gì?</summary>
          <p>
            Có thể dùng trình duyệt và trình soạn thảo văn bản.
          </p>
        </details>

        <details>
          <summary>Có tài liệu khi video lỗi không?</summary>
          <p>
            Có. Bạn có thể
            <a href="/tai-lieu/html">đọc tài liệu HTML bằng chữ</a>.
          </p>
        </details>
      </section>

      <section aria-labelledby="support-title">
        <h2 id="support-title">Đăng ký và hỗ trợ</h2>

        <details name="support-faq" open>
          <summary>Đăng ký bằng cách nào?</summary>
          <p>
            <a href="/dang-ky">Mở trang đăng ký</a>.
          </p>
        </details>

        <details name="support-faq">
          <summary>Nếu quên thông tin đăng ký?</summary>
          <p>
            Xem <a href="/tro-giup">hướng dẫn tại Trung tâm trợ giúp</a>.
          </p>
        </details>

        <details name="support-faq">
          <summary>Liên hệ khi tài nguyên không tải?</summary>
          <p>
            Đến <a href="/tro-giup">Trung tâm trợ giúp</a>.
          </p>
        </details>
      </section>

      <p>
        <a href="/tro-giup">Liên hệ hỗ trợ</a>
        nếu bạn cần trợ giúp ngay.
      </p>
    </main>
  </body>
</html>
```

### 16.4. Tự đối chiếu trạng thái

Giả sử trình duyệt **hỗ trợ `name` trên `details`**:

1. Lúc đầu, hai mục “Chuẩn bị học” đều **đóng**, còn “Đăng ký bằng cách nào?” **mở**.
2. Mở “Cần cài phần mềm gì?” rồi “Có tài liệu khi video lỗi không?”: **cả hai cùng mở**, vì không có `name` nhóm loại trừ.
3. Mở “Nếu quên thông tin đăng ký?”: mục “Đăng ký bằng cách nào?” **đóng**, mục vừa chọn **mở**.
4. Mở “Liên hệ khi tài nguyên không tải?”: mục “Nếu quên thông tin đăng ký?” **đóng**, mục thứ ba **mở**.
5. Hai mục “Chuẩn bị học” **giữ trạng thái độc lập**, không bị nhóm hỗ trợ tác động.
6. Thêm `open="false"` vào một `details` **không làm nó đóng**; muốn đóng ban đầu phải bỏ `open`.

Nếu trình duyệt **không hỗ trợ nhóm `name`**, người dùng vẫn có thể mở/đóng từng mục, nhưng nhiều mục hỗ trợ có thể mở cùng lúc. Đây là một **suy giảm chấp nhận được** nếu yêu cầu cốt lõi là người dùng đọc được câu trả lời. Nếu yêu cầu bắt buộc chỉ một mục mở cho một lý do khác, cần đánh giá hỗ trợ trước khi triển khai.

### 16.5. Tự đối chiếu kiểm tra DOM

```js
const supportItems = document.querySelectorAll(
  'details[name="support-faq"]'
);

console.log(supportItems.length); // 3

for (const item of supportItems) {
  console.log(
    item.querySelector("summary").textContent.trim(),
    item.open
  );
}
```

Đoạn script này **chỉ quan sát** trạng thái, không cần thiết để mở/đóng. Nó cũng không thay thế việc dùng Tab/Enter/Space và công nghệ hỗ trợ để kiểm thử tương tác thực.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** `<details open="false">` có đóng mặc định không?

**Đáp án:** Không. `open` là thuộc tính boolean; chỉ cần hiện diện là mở. Muốn đóng phải loại bỏ thuộc tính.

**Câu 2.** Khi `details` đang đóng, một input có `name` bên trong có chắc chắn bị bỏ khỏi dữ liệu gửi biểu mẫu không?

**Đáp án:** Không. Trạng thái disclosure **không** tự ảnh hưởng quy tắc “successful controls” theo hướng vô hiệu hóa input. Cần xem `disabled`, `name`, quan hệ form và trạng thái điều khiển.

**Câu 3.** Có thể dùng CSS để ẩn marker rồi vẫn coi giao diện dễ hiểu không?

**Đáp án:** Chỉ khi thiết kế có tín hiệu thay thế rõ và được kiểm thử. Nếu không còn dấu nhận biết, người dùng có thể tưởng `summary` là chữ tĩnh.

**Câu 4.** `details name="faq"` khác `details` độc lập thế nào?

**Đáp án:** Các `details` có cùng `name` khác rỗng có thể tạo nhóm mở loại trừ nhau trong trình duyệt hỗ trợ. Các `details` không nhóm có thể mở đồng thời.

**Câu 5.** Chỉ bọc iframe bằng `details` đóng có đảm bảo không gọi tới dịch vụ ngoài không?

**Đáp án:** Không. Quy trình tải tài nguyên riêng biệt với trạng thái disclosure. Nếu phải xin đồng ý trước khi tải, cần thiết kế cơ chế không tạo/cấp URL tải trước khi đồng ý.

**Câu 6.** `details` có tự tạo popup nổi và khóa focus như modal không?

**Đáp án:** Không. Nội dung thường mở trong luồng trang. Với hộp thoại cần dùng đúng mô hình `dialog` và kiểm thử focus.

**Câu 7.** Có cần `role="button" aria-expanded="false"` cho mọi `summary` không?

**Đáp án:** Thường không; `details`/`summary` cung cấp ngữ nghĩa và trạng thái gốc. ARIA thủ công không đúng có thể mâu thuẫn với trạng thái thật.

## 18. Tài liệu tra cứu

- [WHATWG HTML Living Standard — The details element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-details-element): ý nghĩa, `open`, nhóm `name` và sự kiện liên quan.
- [WHATWG HTML Living Standard — The summary element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-summary-element): vai trò của nhãn trong `details`.
- [MDN — `<details>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details): ví dụ, hành vi mở/đóng, `open`, `name`, `toggle`.
- [MDN — `<summary>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/summary): cách khai báo nhãn disclosure.
- [MDN — HTMLDetailsElement](https://developer.mozilla.org/en-US/docs/Web/API/HTMLDetailsElement): API DOM, thuộc tính `open`.
- [MDN — toggle event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/toggle_event): quan sát khi một phần tử disclosure đổi trạng thái.
- [W3C WAI — Disclosure (Show/Hide) Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/): hiểu nguyên tắc tương tác, bàn phím và trạng thái disclosure; khi dùng HTML gốc, tránh ARIA dư thừa.
- [W3C WAI — Keyboard Accessible](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html): yêu cầu thao tác bàn phím.
- [W3C WAI — Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html): duy trì chỉ báo focus.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cấu trúc HTML; không thay thế kiểm thử giao diện và công nghệ hỗ trợ.

## Ghi nhớ

**`<details>` cùng `<summary>` là disclosure khai báo có sẵn trong HTML**: tác giả viết nhãn và nội dung, trình duyệt cung cấp thao tác mở/đóng cơ bản mà không cần JavaScript. Đặt **một `summary` rõ nghĩa làm con đầu tiên** của `details`; dùng `open` khi muốn mở ban đầu, và nhớ rằng `open="false"` **vẫn có nghĩa là mở**. Với nhiều vùng, để độc lập nếu cần so sánh, hoặc dùng `name` giống nhau để tạo nhóm mở loại trừ khi trình duyệt hỗ trợ.

Giữ marker hoặc tín hiệu tương tác rõ, không xóa focus, tránh ARIA và JavaScript thừa. **Nội dung vùng đóng vẫn có thể nằm trong DOM, được gửi qua form hoặc khiến tài nguyên tải**; `details` không bảo vệ bí mật và không phải cơ chế đồng ý tải bên thứ ba. Đặt thông tin thiết yếu và đường hỗ trợ ở nơi dễ thấy, kiểm thử bàn phím, công nghệ hỗ trợ, CSS/JS lỗi, in ấn và trình duyệt khác nhau. Đó là cách thiết kế nội dung mở rộng thu gọn vừa gọn gàng vừa đáng tin cậy.
