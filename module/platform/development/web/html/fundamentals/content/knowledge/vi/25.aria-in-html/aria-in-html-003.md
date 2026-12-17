# `aria-label`, `aria-labelledby` và cách tạo tên truy cập

Một nút chỉ có biểu tượng kính lúp có thể dễ hiểu đối với người nhìn màn hình, nhưng trình đọc màn hình cần biết **nút ấy được gọi là gì**. Một vùng điều hướng có năm liên kết có thể hoạt động bằng bàn phím, nhưng nếu trang có **hai vùng điều hướng**, người dùng cần phân biệt “Điều hướng chính” với “Trong bài học”. Một ô nhập có chữ “Email” ngay phía trên vẫn có thể **không có tên truy cập** nếu chữ ấy chỉ là một đoạn văn không được liên kết đúng cách.

Đó là lúc cần hiểu **accessible name** — trong bài này gọi là **tên truy cập** hoặc **tên dễ tiếp cận**: chuỗi tên mà trình duyệt tính để công nghệ hỗ trợ nhận biết một đối tượng trong giao diện.

HTML có sẵn nhiều cách tạo tên tốt: nội dung của `<button>`, văn bản của `<a href>`, `<label>` gắn với ô nhập, `alt` của ảnh, `<legend>` của nhóm biểu mẫu, `<caption>` của bảng. Khi các cơ chế đó không đủ, ARIA cung cấp hai thuộc tính rất quan trọng:

- **`aria-label="Tên"`**: cung cấp tên bằng **chuỗi trực tiếp** trong thuộc tính.
- **`aria-labelledby="id-cua-nhan"`**: yêu cầu trình duyệt **lấy văn bản từ một hoặc nhiều phần tử DOM được tham chiếu** để tính tên.

Ví dụ:

```html
<!-- Nút chỉ có biểu tượng: không có văn bản nhìn thấy -->
<button type="button" aria-label="Tìm kiếm">
  <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24">
    <circle cx="10" cy="10" r="6" fill="none" stroke="currentColor"/>
    <path d="m14 14 7 7" fill="none" stroke="currentColor"/>
  </svg>
</button>

<!-- Vùng có nhãn văn bản đã hiện trên trang -->
<h2 id="bai-hoc-moi">Bài học mới</h2>
<section aria-labelledby="bai-hoc-moi">
  <p>Ba bài thực hành HTML vừa được bổ sung.</p>
</section>
```

Ở ví dụ đầu, nút có tên truy cập **“Tìm kiếm”** dù chỉ hiển thị biểu tượng; ở ví dụ thứ hai, phần tử `section` sử dụng chính heading **“Bài học mới”** để đặt tên và có thể được biểu diễn như một **region landmark**.

**Điều cần ghi nhớ từ đầu:** ARIA không phải công cụ gắn tên tùy tiện lên mọi thẻ HTML. Tên chỉ có ý nghĩa khi **role của phần tử cho phép đặt tên**. Khi đã có tên rõ ràng từ HTML gốc, thường **không cần** thêm `aria-label` hay `aria-labelledby`.

Bài thuộc chương **ARIA trong HTML** của mô-đun **WEB_HTML**. Trọng tâm vẫn là viết tài liệu HTML có ngữ nghĩa, dễ tiếp cận; hiểu cách trình duyệt phân tích tài liệu thành DOM, suy ra dữ liệu trợ năng và bảo đảm cấu trúc cốt lõi sử dụng được khi JavaScript, CSS hoặc tài nguyên ngoài tải chậm hay gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tên truy cập là gì và phân biệt **role**, **name**, **description**, **state** và `name` dùng khi gửi form.
2. Chọn cơ chế HTML gốc để đặt tên trước khi dùng ARIA.
3. Dùng `aria-label` đúng tình huống: nút biểu tượng, landmark cần tên phân biệt hoặc điều khiển không có nguồn văn bản nhãn có thể tham chiếu.
4. Dùng `aria-labelledby` để tham chiếu phần tử có `id`, kết hợp nhiều nhãn theo đúng thứ tự.
5. Hiểu vì sao `aria-labelledby` thường **ưu tiên** `aria-label` và các nguồn tên thấp hơn khi cùng hợp lệ.
6. Tránh để tên từ ARIA **che mất nhãn nhìn thấy** hoặc làm sai tiêu chí *Label in Name*.
7. Phân biệt `aria-labelledby` với `aria-describedby`, `<label>`, `title`, `placeholder` và thuộc tính HTML `name`.
8. Hiểu giới hạn của cách đặt tên trên phần tử `div`/`span` có role `generic`.
9. Xử lý nhãn tham chiếu bị ẩn, ID trùng/không tồn tại, nhãn động và vấn đề ngôn ngữ.
10. Kiểm tra **tên đã được trình duyệt tính** trong DevTools; thử hoạt động bằng bàn phím và công nghệ hỗ trợ.
11. Hoàn thành bài thực hành sửa một trang tìm kiếm/tài liệu có các nhãn trợ năng sai.

## 2. Tên truy cập không phải thuộc tính `name` của HTML

Xem một ô nhập:

```html
<label for="tim-tai-lieu">Từ khóa</label>
<input id="tim-tai-lieu"
       name="q"
       type="search"
       value="html">
```

Một cách hiểu đơn giản về dữ liệu trợ năng mà trình duyệt có thể cung cấp:

```text
Role: searchbox
Name: Từ khóa
Value: html
```

Trong khi đó, dữ liệu biểu mẫu GET khi gửi có thể là:

```text
q=html
```

Đây là những thông tin **khác nhau**:

| Thuộc tính/khái niệm | Công dụng |
| --- | --- |
| `id="tim-tai-lieu"` | Định danh phần tử trong DOM, làm đích cho `for` và tham chiếu ID. |
| `name="q"` | Tên trường khi thu thập/gửi dữ liệu biểu mẫu. |
| `value="html"` | Giá trị hiện tại hoặc giá trị ban đầu của điều khiển tùy loại. |
| `<label>` | Nguồn tạo **tên truy cập** cho điều khiển nhờ liên kết HTML gốc. |
| Accessible name “Từ khóa” | Tên mà công nghệ hỗ trợ sử dụng để nhận biết ô nhập. |
| `aria-label` / `aria-labelledby` | Cơ chế bổ sung/ghi đè tên truy cập khi được phép và cần thiết. |

Một input có `name="email"` **không tự nhiên được đặt tên truy cập “Email”** theo cách tác giả có thể tin cậy. `name` là khóa dữ liệu form; `aria-label` không thay thế `name` khi gửi request.

Ví dụ lỗi:

```html
<!-- Tên gửi form có nhưng tên truy cập không rõ -->
<input name="studentEmail" type="email">
```

Sửa bằng HTML gốc:

```html
<label for="student-email">Email học viên</label>
<input id="student-email"
       name="studentEmail"
       type="email">
```

## 3. Vì sao tên truy cập quan trọng?

Người dùng trình đọc màn hình thường không thể dựa vào việc một nút “nằm cạnh ảnh kính lúp”. Họ cần nhận biết nó theo **tên và role**.

```text
Không tốt:
  "button"           ← Không biết sẽ làm gì.

Tốt:
  "Tìm kiếm, button" ← Có tên và vai trò phù hợp.
```

Người dùng **điều khiển bằng giọng nói** cũng cần tên khớp hoặc chứa nhãn hiện trên màn hình để nói những lệnh như “Nhấp Tìm kiếm”.

Tên truy cập tốt giúp:

- Phân biệt các nút biểu tượng giống nhau.
- Duyệt danh sách liên kết và landmark mà không phải đọc toàn trang.
- Nhận biết ô nhập, radio, checkbox và nhóm lựa chọn.
- Tìm được các thao tác trên trang phức tạp.
- Giảm lệch giữa những gì người nhìn **thấy** và những gì công nghệ hỗ trợ **đọc**.

Tên truy cập **không thay thế** tất cả yếu tố khả năng tiếp cận. Một nút có tên hoàn hảo nhưng không thể kích hoạt bằng bàn phím vẫn không đạt mục tiêu tương tác. Một form có tên trường đúng nhưng máy chủ trả lỗi không rõ ràng cũng cần cải thiện.

## 4. Role quyết định phần tử có thể được đặt tên hay không

Trong thuật toán Accessible Name and Description Computation, cách phần tử nhận tên phụ thuộc **vai trò trợ năng** (*role*). Các role có thể cho phép:

- **Name from author**: tên do tác giả chỉ định qua nguồn như `aria-labelledby`, `aria-label` hoặc cơ chế HTML gốc cho phép.
- **Name from content**: tên từ nội dung, chẳng hạn văn bản trong `button` hoặc `a href`.
- **Naming prohibited**: role **không cho phép** đặt tên bằng `aria-label`/`aria-labelledby`.

Ví dụ:

```html
<!-- Nội dung tự trở thành tên của button -->
<button type="submit">Nộp bài thực hành</button>

<!-- Nội dung tự trở thành tên của link -->
<a href="/bai-tap">Xem bài tập</a>
```

Tên tương ứng thường là “Nộp bài thực hành” và “Xem bài tập”. Không cần lặp lại bằng ARIA.

Ngược lại:

```html
<!-- Không nên kỳ vọng div generic được đặt tên hợp lệ -->
<div aria-label="Khu vực tài liệu">
  <p>Danh sách tài liệu được cập nhật.</p>
</div>
```

Một `div` thông thường có implicit role `generic`, thuộc nhóm **không cho phép tên do tác giả đặt** theo quy tắc ARIA in HTML. Thuộc tính `aria-label` ở đây không tự biến `div` thành landmark có tên.

Nếu nội dung thực sự là **một vùng có ý nghĩa**, dùng phần tử phù hợp:

```html
<section aria-labelledby="tai-lieu-title">
  <h2 id="tai-lieu-title">Tài liệu</h2>
  <p>Danh sách tài liệu được cập nhật.</p>
</section>
```

Nếu `div` chỉ phục vụ bố cục, **không nhất thiết phải đặt tên cho nó**.

## 5. HTML gốc là lựa chọn đầu tiên

Trước khi thêm ARIA, hãy kiểm tra **đã có phần tử HTML phù hợp chưa**.

| Đối tượng | Nguồn tên tự nhiên nên ưu tiên | Khi nào cân nhắc ARIA |
| --- | --- | --- |
| Nút có chữ | Nội dung `button` | Chỉ khi cần tên khác có lý do rõ ràng; tránh ghi đè chữ thấy được. |
| Link có chữ | Nội dung `a href` | Khi tên “Xem thêm” lặp lại cần thêm ngữ cảnh. |
| Trường nhập | `label for`/`id` hoặc input lồng trong label | Khi không thể cung cấp nhãn HTML thích hợp, hoặc cần tái sử dụng văn bản khác. |
| Ảnh thông tin | `img alt` | Thông thường không cần ARIA; ưu tiên `alt`. |
| Nhóm radio | `fieldset` và `legend` | Khi dùng widget/nhóm không thể biểu đạt bằng cấu trúc gốc. |
| Bảng dữ liệu | `table` và `caption` | Khi cần tham chiếu tên đã có ở vị trí khác. |
| Vùng điều hướng | `nav` | `aria-label`/`aria-labelledby` để phân biệt nhiều nav. |
| Vùng nội dung | `section` có tên | `aria-labelledby` từ heading khi cần region landmark. |
| Hộp thoại | `dialog` | `aria-labelledby` từ heading trong dialog. |

Ví dụ form không cần ARIA:

```html
<form action="/tai-lieu" method="get">
  <label for="tu-khoa">Từ khóa</label>
  <input id="tu-khoa" name="q" type="search" required>

  <button type="submit">Tìm kiếm</button>
</form>
```

Ở đây:

1. Input có tên từ label.
2. Button có tên từ nội dung.
3. `required` cung cấp trạng thái bắt buộc khi thích hợp.
4. Form có hành vi gửi GET gốc, không phụ thuộc JavaScript.

Không thêm `aria-label="Từ khóa"` cho input chỉ để “có ARIA”. Việc lặp nguồn tên có thể gây bất nhất khi nội dung trên màn hình đổi hoặc được dịch.

## 6. `aria-label`: đặt tên bằng chuỗi trực tiếp

Cú pháp:

```html
<button type="button" aria-label="Đóng hộp thoại">
  <span aria-hidden="true">×</span>
</button>
```

Giả sử nút nằm trong hộp thoại và có hành vi đóng được triển khai phù hợp, trình duyệt có thể cung cấp:

```text
Role: button
Name: Đóng hộp thoại
```

`aria-label` hữu ích khi **điều khiển không có văn bản nhìn thấy** mà bạn có thể tái sử dụng làm tên.

### Nên đặt tên theo hành động hoặc mục đích

```html
<!-- Tên mơ hồ -->
<button type="button" aria-label="Nút">
  <span aria-hidden="true">×</span>
</button>

<!-- Tên rõ mục đích -->
<button type="button" aria-label="Đóng bảng bộ lọc">
  <span aria-hidden="true">×</span>
</button>
```

Tên “Đóng bảng bộ lọc” giúp phân biệt với một nút khác có biểu tượng tương tự dùng để xóa thẻ tìm kiếm.

### `aria-label` không tạo chức năng

```html
<button type="button" aria-label="Xóa từ khóa">×</button>
```

Thuộc tính trên chỉ đặt **tên**, không tự xóa nội dung của trường nào. Nút còn cần cơ chế hành động thật (HTML tích hợp nếu có hoặc JavaScript phù hợp). Nếu không có hành vi, một tên hay cũng không làm nút trở nên hữu ích.

### `aria-label` không phải tooltip nhìn thấy

Trình duyệt không có nghĩa vụ hiển thị `aria-label` như chú thích khi rê chuột. Nếu người dùng nhìn màn hình nhưng không biết biểu tượng nghĩa gì, bạn nên cân nhắc **văn bản hiển thị** hoặc một giao diện giải thích phù hợp, thay vì chỉ thêm nhãn ẩn với công nghệ hỗ trợ.

## 7. Nút chỉ có biểu tượng: mẫu phổ biến

Một nút tìm kiếm chỉ có SVG:

```html
<form action="/tai-lieu" method="get" role="search">
  <label for="tim">Từ khóa</label>
  <input id="tim" type="search" name="q">

  <button type="submit" aria-label="Tìm tài liệu">
    <svg viewBox="0 0 24 24"
         width="24" height="24"
         aria-hidden="true"
         focusable="false">
      <circle cx="10" cy="10" r="6"
              fill="none" stroke="currentColor" stroke-width="2"/>
      <path d="m14.5 14.5 6.5 6.5"
            fill="none" stroke="currentColor" stroke-width="2"/>
    </svg>
  </button>
</form>
```

**Phân tích:**

- `button type="submit"` có hành vi gửi form gốc.
- `aria-label="Tìm tài liệu"` đặt tên cho nút chỉ có icon.
- `svg aria-hidden="true"` làm biểu tượng **trang trí về mặt tên**, tránh nó bổ sung thông báo không cần thiết.
- `focusable="false"` trên SVG là một hỗ trợ tương thích cho một số môi trường; nó không thay cho việc kiểm tra focus thực tế.
- `input` có nhãn nhìn thấy qua `label`, không nhờ biểu tượng.
- Nếu hình không được vẽ do CSS hoặc trình duyệt, **nút có thể trở nên khó nhận biết với người nhìn**; một nút có chữ “Tìm tài liệu” thường bền vững hơn nếu bố cục cho phép.

### Khi nào nên dùng văn bản ẩn bằng CSS thay vì `aria-label`?

Một cách khác:

```html
<button type="submit">
  <svg aria-hidden="true" width="20" height="20"
       viewBox="0 0 24 24">
    <circle cx="10" cy="10" r="6"
            fill="none" stroke="currentColor"/>
  </svg>
  <span class="chi-doc-man-hinh">Tìm tài liệu</span>
</button>
```

```css
.chi-doc-man-hinh {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
```

Văn bản trong nút có thể trở thành tên từ nội dung nếu cách ẩn **không loại nó khỏi cây trợ năng**. Đừng dùng `display: none`, `hidden` hoặc `aria-hidden="true"` cho chính văn bản đặt tên trong mẫu này rồi kỳ vọng nó được đọc như nội dung bình thường.

Ưu và nhược điểm:

- `aria-label` ngắn gọn, không cần CSS.
- Văn bản HTML thật có thể dễ dịch, dễ kiểm tra và có khả năng hiển thị khi CSS không tải.
- Cả hai đều cần thử với hệ điều hành/trình duyệt và ngôn ngữ thực tế; không nên dùng cả hai một cách máy móc.

## 8. `aria-labelledby`: lấy tên từ phần tử đã có trong DOM

Cú pháp:

```html
<h2 id="bo-loc-title">Bộ lọc bài học</h2>

<section aria-labelledby="bo-loc-title">
  <p>Chọn chủ đề, mức độ và trạng thái.</p>
</section>
```

Trình duyệt:

1. Xem giá trị `aria-labelledby="bo-loc-title"`.
2. Tìm phần tử có `id="bo-loc-title"` trong cùng phạm vi tham chiếu phù hợp.
3. Dùng nội dung đủ điều kiện của phần tử được tham chiếu để tính tên cho `section`.
4. Có thể đưa `section` có tên vào cây trợ năng dưới vai trò `region`.

Kết quả ý niệm:

```text
Role: region
Name: Bộ lọc bài học
```

### `aria-labelledby` không dùng dấu `#`

```html
<!-- Sai cú pháp giá trị IDREF -->
<section aria-labelledby="#bo-loc-title">
  ...
</section>
```

Đúng:

```html
<section aria-labelledby="bo-loc-title">
  ...
</section>
```

Khác với CSS selector hoặc `href="#bo-loc-title"`, `aria-labelledby` nhận **ID reference** thuần, không nhận selector.

### Tham chiếu không làm thay đổi vị trí phần tử

Heading vẫn tồn tại đúng vị trí trong DOM và trang; `aria-labelledby` không di chuyển heading vào trong phần tử được gắn nhãn. Nó chỉ cung cấp **quan hệ dùng để tính tên**.

## 9. Nhiều ID trong `aria-labelledby`: thứ tự quyết định tên

`aria-labelledby` nhận **danh sách ID cách nhau bởi khoảng trắng**.

Ví dụ:

```html
<h2 id="chu-de">HTML ngữ nghĩa</h2>
<span id="muc">Bài 3</span>

<section aria-labelledby="muc chu-de">
  <p>Trong bài này, bạn học cách tạo nhãn truy cập.</p>
</section>
```

Tên dự kiến:

```text
"Bài 3 HTML ngữ nghĩa"
```

Nếu đảo thứ tự thuộc tính:

```html
<section aria-labelledby="chu-de muc">
  ...
</section>
```

Tên dự kiến đảo thành:

```text
"HTML ngữ nghĩa Bài 3"
```

Trật tự trong `aria-labelledby` quyết định trật tự các mảnh tên, **không phải vị trí nhìn thấy của phần tử trên trang**.

### Quy tắc tránh tên quá dài

Không làm như sau:

```html
<h2 id="title">Đăng ký bài học HTML</h2>
<p id="instructions">
  Vui lòng điền email hợp lệ, đọc kỹ điều khoản,
  kiểm tra thời hạn nộp và bảo đảm mạng ổn định.
</p>

<form aria-labelledby="title instructions">
  ...
</form>
```

Cách đó làm **tên form trở nên dài** vì cả đoạn hướng dẫn bị ghép vào tên. Nên dùng tên ngắn:

```html
<form aria-labelledby="title"
      aria-describedby="instructions">
  ...
</form>
```

**Tên** nên giúp người dùng nhận diện nhanh; **mô tả** dành cho chỉ dẫn bổ sung dài hơn.

## 10. Kết hợp tên hiển thị và ngữ cảnh: “Đọc thêm” ở mỗi thẻ

Một trang có nhiều liên kết “Đọc thêm”:

```html
<article>
  <h2>HTML ngữ nghĩa</h2>
  <p>Giới thiệu các phần tử nền tảng.</p>
  <a href="/bai-hoc/html-ngu-nghia">Đọc thêm</a>
</article>
```

Trong danh sách link của trình đọc màn hình, nhiều link cùng tên “Đọc thêm” có thể gây khó phân biệt. Cách tốt nhất nếu có thể là **viết nội dung link rõ ràng ngay trên màn hình**:

```html
<a href="/bai-hoc/html-ngu-nghia">
  Đọc thêm về HTML ngữ nghĩa
</a>
```

Nếu thiết kế bắt buộc dùng nhãn ngắn, có thể kết hợp **nội dung của link** với **heading** bằng `aria-labelledby`:

```html
<article>
  <h2 id="title-html">HTML ngữ nghĩa</h2>
  <p>Giới thiệu các phần tử nền tảng.</p>

  <a id="more-html"
     href="/bai-hoc/html-ngu-nghia"
     aria-labelledby="more-html title-html">
    Đọc thêm
  </a>
</article>
```

Tên dự kiến:

```text
"Đọc thêm HTML ngữ nghĩa"
```

Trong trường hợp này, `aria-labelledby` tham chiếu:

1. **Chính link** có `id="more-html"` để lấy văn bản “Đọc thêm”.
2. Heading có `id="title-html"` để bổ sung ngữ cảnh.

Đây là **mẫu tự tham chiếu có chủ đích** mà thuật toán tính tên cho phép. Nó khác với một vòng tham chiếu vô tình giữa nhiều phần tử.

### Thứ tự và tính dễ hiểu

`aria-labelledby="title-html more-html"` sẽ tạo tên theo thứ tự khác: “HTML ngữ nghĩa Đọc thêm”. Khi cần phù hợp nguyên tắc *Label in Name*, nên đặt **nhãn nhìn thấy “Đọc thêm” ở đầu**, giúp người dùng giọng nói và người dùng trình đọc màn hình có trải nghiệm nhất quán hơn.

### ID trùng không giúp thêm tên

Nếu một ID được lặp trong danh sách `aria-labelledby`, thuật toán không đơn giản ghép cùng văn bản hai lần. Tuy nhiên, **đừng cố tận dụng hành vi đó**; hãy liệt kê mỗi ID một lần cho rõ và tránh nhầm lẫn.

## 11. Thứ tự ưu tiên giữa `aria-labelledby` và `aria-label`

Khi **cả hai được áp dụng hợp lệ trên role có thể đặt tên**, quy tắc thông thường là:

1. **`aria-labelledby` có ID tham chiếu hợp lệ và tạo tên** được ưu tiên.
2. Nếu không có nguồn `aria-labelledby` hiệu lực, **`aria-label` có nội dung phù hợp** có thể cung cấp tên.
3. Nếu không có tên ARIA ưu tiên, trình duyệt dùng **cơ chế HTML gốc** và/hoặc **tên từ nội dung** theo thuật toán của phần tử.
4. Một số nguồn dự phòng như `title` chỉ tham gia khi những nguồn thích hợp khác không cung cấp tên.

Bảng dưới đây là **quy tắc định hướng**, không thay thế đặc tả cho mọi role và phần tử. Tên thực tế có thể chịu ảnh hưởng quy tắc HTML-AAM, nguồn hợp lệ, nhãn rỗng hoặc role không được đặt tên.

### Ví dụ: hai thuộc tính ARIA cùng hiện diện

```html
<span id="ten-hanh-dong">Xem báo cáo</span>

<button type="button"
        aria-label="Mở tài liệu"
        aria-labelledby="ten-hanh-dong">
  Nút
</button>
```

Tên truy cập dự kiến là **“Xem báo cáo”** từ `aria-labelledby`, không phải “Mở tài liệu” và cũng không phải “Nút”.

Đây là lý do **không nên đặt đồng thời cả hai** khi không có nhu cầu rõ ràng. Nó tạo hai nguồn sự thật và dễ khiến người bảo trì không biết tên nào đang được dùng.

### Ví dụ: ghi đè cả `label` gốc

```html
<label for="email">Email đăng ký</label>
<input id="email"
       name="email"
       type="email"
       aria-label="Thông tin liên hệ">
```

Tên truy cập có thể trở thành **“Thông tin liên hệ”**, trong khi nhãn nhìn thấy vẫn là **“Email đăng ký”**. Người dùng điều khiển giọng nói đọc “Email đăng ký” có thể khó tìm được input nếu tên chương trình không chứa cụm đó.

**Sửa:** bỏ `aria-label` và để label HTML tự đặt tên.

### Ví dụ: `aria-labelledby` ghi đè nội dung nút

```html
<span id="status-text">Trạng thái bài học</span>

<button type="button"
        aria-labelledby="status-text">
  Xem tiến độ
</button>
```

Tên dự kiến là “Trạng thái bài học”; nhãn nhìn thấy “Xem tiến độ” đã bị thay bằng tên khác. Có thể cần bỏ `aria-labelledby`, hoặc tham chiếu cả hai phần tử theo thứ tự phù hợp.

## 12. Bảng quyết định: nên dùng `label`, `aria-label` hay `aria-labelledby`?

| Hoàn cảnh | Cách nên ưu tiên | Lý do |
| --- | --- | --- |
| Input có thể có nhãn chữ nhìn thấy | `<label for="id">` | HTML gốc; nhấp label thường đưa focus/kích hoạt điều khiển liên kết. |
| Checkbox có văn bản ngay sau | `<label><input> Văn bản</label>` | HTML gốc; tránh ARIA thừa. |
| Nút có chữ rõ ràng | Nội dung `button` | Tên tự nhiên, khớp nhãn nhìn thấy. |
| Link có tên rõ | Văn bản trong `a href` | Hành vi và tên gốc. |
| Nút chỉ có icon | `aria-label` hoặc văn bản ẩn có ý nghĩa | Cần tên khi không có chữ hiển thị. |
| Hai vùng `nav` cần tên phân biệt | `aria-label` hoặc `aria-labelledby` | Giúp người dùng chọn đúng landmark. |
| `section` có heading đã hiện | `aria-labelledby="id-heading"` | Tận dụng nhãn có sẵn, tạo named region khi phù hợp. |
| Dialog có heading | `aria-labelledby` | Gắn tên dialog với heading hiển thị. |
| Form có heading tên nhóm | `aria-labelledby` trên form nếu muốn named landmark | Tái sử dụng heading. |
| Nút/link “Đọc thêm” muốn thêm ngữ cảnh | Nội dung link đầy đủ; nếu bị ràng buộc thiết kế thì `aria-labelledby` | Tránh nhiều điều khiển không phân biệt. |
| Cần hướng dẫn dài cho input | `aria-describedby` | Đó là mô tả, không phải tên. |
| Bảng dữ liệu có tiêu đề riêng | `caption` | HTML gốc cho tên/ngữ cảnh bảng. |
| Một `div` chỉ làm layout | Thường **không cần tên** | Role generic không cho phép tác giả tự đặt tên. |

**Không có một thuộc tính ARIA “tốt nhất” cho mọi trường hợp.** Trước hết xác định role và thông tin người dùng cần, sau đó chọn cách đặt tên tương thích với phần tử.

## 13. `aria-label` trên điều hướng: phân biệt các landmark

Một trang có thể có nhiều vùng `nav`:

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/tai-lieu">Tài liệu</a></li>
  </ul>
</nav>

<nav aria-label="Trong bài học">
  <ul>
    <li><a href="#muc-tieu">Mục tiêu</a></li>
    <li><a href="#thuc-hanh">Thực hành</a></li>
  </ul>
</nav>
```

Trình duyệt có thể trình bày hai landmark dưới dạng:

```text
navigation, name "Điều hướng chính"
navigation, name "Trong bài học"
```

Nhờ vậy, người dùng công nghệ hỗ trợ không phải chọn giữa hai mục đều chỉ được thông báo là “navigation”.

### Không nhất thiết phải lặp từ “điều hướng” trong tên

Tên như “Chính” hoặc “Trong bài học” có thể đủ khi role đã được thông báo là navigation. Tuy nhiên, “Điều hướng chính” vẫn là tên dễ hiểu trong nhiều ứng dụng. Điều quan trọng là **hai tên phân biệt đúng mục đích**, không nhồi cụm từ dài hoặc tên giống nhau.

### Lấy tên từ heading nếu đã có

```html
<h2 id="noi-dung-trang">Nội dung trang này</h2>

<nav aria-labelledby="noi-dung-trang">
  <a href="#gioi-thieu">Giới thiệu</a>
  <a href="#vi-du">Ví dụ</a>
</nav>
```

Khi có heading hiển thị, `aria-labelledby` giúp giữ tên và văn bản nhất quán nếu nhóm nội dung được dịch hoặc cập nhật.

## 14. `aria-labelledby` cho `section`, `form` và `dialog`

### `section` có tên

```html
<section aria-labelledby="thuc-hanh-title">
  <h2 id="thuc-hanh-title">Thực hành</h2>
  <p>Viết một form tìm kiếm và tự kiểm tra bằng bàn phím.</p>
</section>
```

Một `section` có accessible name thường có implicit role **`region`**, hỗ trợ điều hướng bằng landmark. Không đặt tên mỗi `section` một cách máy móc; **quá nhiều region landmark** sẽ làm danh sách vùng trở nên khó sử dụng.

### `form` có tên

```html
<h2 id="tim-kiem-title">Tìm bài học</h2>

<form action="/tai-lieu"
      method="get"
      aria-labelledby="tim-kiem-title">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search">
  <button type="submit">Tìm kiếm</button>
</form>
```

Tên form dự kiến “Tìm bài học”, trong khi input bên trong vẫn có tên riêng “Từ khóa”. **Tên nhóm không tự thay nhãn từng điều khiển**.

Với form tìm kiếm, có thể cân nhắc `role="search"` trên `form` (hoặc phần tử `search` ở môi trường hỗ trợ). Chọn cấu trúc dựa trên mục đích, không thêm role chỉ để “tăng số landmark”.

### `dialog` có tên

```html
<button type="button"
        commandfor="xac-nhan"
        command="show-modal">
  Xem xác nhận
</button>

<dialog id="xac-nhan"
        aria-labelledby="xac-nhan-title">
  <h2 id="xac-nhan-title">Xác nhận nộp bài</h2>
  <p>Hãy kiểm tra tài liệu trước khi nộp.</p>

  <button type="button"
          commandfor="xac-nhan"
          command="request-close">
    Đóng
  </button>
</dialog>
```

`aria-labelledby` cho dialog tên “Xác nhận nộp bài” từ heading thực trên màn hình. **Không cần** viết thêm `aria-label="Xác nhận nộp bài"` nếu đã có tham chiếu hợp lệ.

Lệnh `command`/`commandfor` là cơ chế tương tác mới, hỗ trợ khác nhau giữa các trình duyệt. Nếu chức năng xác nhận quan trọng, cần cung cấp **liên kết đến trang tương đương hoặc phương án fallback** cho trình duyệt chưa hỗ trợ. Thuộc tính đặt tên không tự mở modal.

## 15. Nhóm form: dùng `fieldset`/`legend` trước

Các lựa chọn radio cần **tên của từng mục và tên câu hỏi**:

```html
<fieldset>
  <legend>Hình thức học</legend>

  <label>
    <input type="radio"
           name="format"
           value="online"
           checked>
    Trực tuyến
  </label>

  <label>
    <input type="radio"
           name="format"
           value="offline">
    Trực tiếp
  </label>
</fieldset>
```

`legend` cung cấp ngữ cảnh nhóm, còn `label` cung cấp tên riêng cho mỗi radio. Đây là cách **HTML gốc** và thường không cần `aria-labelledby` để đặt tên lại.

Một cách có thể sử dụng cho nhóm tùy biến khi có thiết kế/kiểm thử chuyên sâu:

```html
<h2 id="bo-loc-level">Mức độ</h2>

<div role="group" aria-labelledby="bo-loc-level">
  <label><input type="checkbox" name="level" value="beginner">Cơ bản</label>
  <label><input type="checkbox" name="level" value="advanced">Nâng cao</label>
</div>
```

Nhưng nếu nội dung thực sự là một nhóm form thông thường, **`fieldset` và `legend` đơn giản hơn và thường bền vững hơn**.

## 16. Với bảng và hình ảnh, cơ chế HTML gốc vẫn quan trọng

### `table` nên dùng `caption`

```html
<table>
  <caption>Tiến độ học HTML</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Ngữ nghĩa HTML</th>
      <td>Hoàn thành</td>
    </tr>
  </tbody>
</table>
```

`caption` cho người dùng nhìn màn hình và công nghệ hỗ trợ một tên/ngữ cảnh của bảng; nó còn là nội dung hiển thị thật. Đừng bỏ `caption` chỉ để viết `aria-label="Bảng tiến độ"` rồi khiến người nhìn không có tiêu đề.

### `img` nên dùng `alt`

```html
<img src="/assets/so-do-dom.png"
     alt="Sơ đồ từ mã HTML qua DOM đến dữ liệu trợ năng."
     width="640" height="320">
```

`alt` là văn bản thay thế theo HTML. Không cần `aria-label` trùng nội dung trên `img`.

Ảnh trang trí:

```html
<img src="/assets/trang-tri.svg"
     alt=""
     width="24" height="24">
```

Với ảnh chỉ để trang trí, `alt=""` thường giúp loại nhiễu khỏi cách thông báo. **Không đặt `aria-label` lên ảnh trang trí** khiến nó lại được đọc như một đối tượng có tên không cần thiết.

### Link và button có văn bản bên trong

```html
<a href="/bai-hoc">Danh sách bài học</a>
<button type="submit">Gửi bài</button>
```

Cả hai đã có nguồn tên từ **nội dung**. ARIA là lựa chọn bổ sung khi thực sự có vấn đề đặt tên, không phải yêu cầu bắt buộc cho mọi link/nút.

## 17. `aria-labelledby` và `aria-describedby`: tên khác mô tả

Hai thuộc tính đều nhận **danh sách ID tham chiếu**, nhưng phục vụ hai nhiệm vụ khác nhau.

```html
<h2 id="form-title">Đăng ký nhận bài học</h2>
<p id="form-help">
  Chúng tôi dùng email để gửi thông báo về các bài mới.
</p>

<form action="/dang-ky" method="post"
      aria-labelledby="form-title"
      aria-describedby="form-help">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <button type="submit">Đăng ký</button>
</form>
```

Phân tách:

| Trường | Giá trị dự kiến | Ý nghĩa |
| --- | --- | --- |
| Form accessible name | “Đăng ký nhận bài học” | `aria-labelledby` tham chiếu heading. |
| Form description | Câu mô tả cách dùng email | `aria-describedby` tham chiếu đoạn văn. |
| Input accessible name | “Email” | `label for` liên kết với input. |
| Nút accessible name | “Đăng ký” | Nội dung nút. |

Đừng nhầm:

- `aria-labelledby`: **đây là gì?**
- `aria-describedby`: **còn cần biết gì để sử dụng đúng?**

Một ô nhập có `aria-describedby` nhưng không có `label` hay nguồn tên hợp lệ vẫn có thể **thiếu accessible name**.

### Hướng dẫn dài không nên làm tên quá dài

```html
<label for="mat-khau">Mật khẩu</label>
<input id="mat-khau"
       type="password"
       name="password"
       minlength="8"
       aria-describedby="mat-khau-help">

<p id="mat-khau-help">
  Mật khẩu cần tối thiểu tám ký tự.
</p>
```

Tên: **Mật khẩu**. Mô tả: **Mật khẩu cần tối thiểu tám ký tự.**

### `aria-description` là một lựa chọn khác

`aria-description="..."` có thể cung cấp một mô tả chuỗi trực tiếp trong môi trường hỗ trợ. Khi có đoạn hướng dẫn hiện trên trang, **`aria-describedby` thường phù hợp hơn** để giữ một nguồn văn bản và cung cấp thông tin cho cả người nhìn màn hình.

## 18. Nguồn nhãn bị ẩn: hiểu đúng ngoại lệ của thuật toán

Một phần tử có `hidden` hoặc `display: none` thường **không xuất hiện như đối tượng riêng** trong cây trợ năng. Nhưng thuật toán tính tên/mô tả có ngoại lệ khi **một phần tử bị ẩn được tham chiếu trực tiếp** qua `aria-labelledby` hoặc `aria-describedby`.

Ví dụ:

```html
<span id="ten-nut" hidden>
  Mở tùy chọn nâng cao
</span>

<button type="button"
        aria-labelledby="ten-nut">
  <svg aria-hidden="true" width="20" height="20"
       viewBox="0 0 24 24">
    <circle cx="12" cy="12" r="4"
            fill="currentColor"/>
  </svg>
</button>
```

Trong mô hình tính tên hiện hành, **văn bản của `span` được tham chiếu trực tiếp dù nó bị ẩn** vẫn có thể tạo tên nút. Điều đó **không có nghĩa span xuất hiện như nội dung độc lập** cho người dùng trình đọc màn hình.

**Tuy nhiên, đây không phải lý do nên ẩn nhãn hữu ích khỏi người nhìn.** Nếu có thể, hãy giữ tên nhìn thấy hoặc dùng một mẫu văn bản ẩn thị giác phù hợp, đặc biệt khi sản phẩm cần hỗ trợ điều khiển bằng giọng nói.

### Không phải mọi hậu duệ ẩn đều được cộng vào tên

Ví dụ:

```html
<span id="label-visible">
  Tìm tài liệu
  <span hidden>không hiển thị</span>
</span>

<button type="button"
        aria-labelledby="label-visible">
  🔍
</button>
```

Tham chiếu trực tiếp đến `label-visible` **không tự bảo đảm** mọi hậu duệ bị ẩn bên trong được cộng vào tên. Theo thuật toán, ngoại lệ bao gồm cây con ẩn khi **chính gốc được tham chiếu** là phần tử bị ẩn; nếu nút được tham chiếu đang hiển thị, các hậu duệ ẩn thường bị loại khỏi phép tính thông thường.

Nên **kiểm tra kết quả thực tế trong Accessibility panel**, nhất là khi mã có các lớp ẩn lồng nhau hoặc cập nhật DOM động.

### `aria-hidden="true"` trên điều khiển có thể nhận focus là lỗi khác

```html
<!-- Không nên: button có thể focus trong vùng bị loại khỏi trợ năng -->
<div aria-hidden="true">
  <button type="button">Xem chi tiết</button>
</div>
```

Đừng nhầm cách dùng văn bản ẩn **làm nguồn tên được tham chiếu** với việc đặt `aria-hidden` lên các điều khiển tương tác thật.

## 19. Các phần tử `div`, `span`, `p` không phải nơi đặt ARIA tùy ý

Một lỗi phổ biến:

```html
<div aria-label="Danh sách bài tập">
  <p>Bài 1</p>
  <p>Bài 2</p>
</div>
```

Với vai trò `generic`, `div` không phải phần tử cho phép tác giả tự đặt tên bằng `aria-label`/`aria-labelledby` theo **ARIA in HTML**. Tên đó có thể không trở thành một đối tượng có ích trong cây trợ năng; quan trọng hơn, ngay cả khi bạn có ý định, đây vẫn không phải lựa chọn ngữ nghĩa tốt.

Nếu thực sự là danh sách:

```html
<section aria-labelledby="ds-title">
  <h2 id="ds-title">Danh sách bài tập</h2>
  <ul>
    <li>Bài 1</li>
    <li>Bài 2</li>
  </ul>
</section>
```

Khi một `div` có **explicit role cho phép tác giả đặt tên**, các thuộc tính tên ARIA có thể hợp lệ. Ví dụ widget chuyên biệt dùng `role="group"`, `role="region"`… Nhưng **đổi role không tự làm phần tử có hành vi gốc**: nếu tạo một widget giả, ứng dụng còn phải thực hiện quy tắc bàn phím, focus và trạng thái theo ARIA Authoring Practices.

Không viết:

```html
<!-- Role button được thông báo nhưng chưa có hành vi bàn phím gốc -->
<div role="button"
     aria-label="Lưu bài">
</div>
```

Nên dùng:

```html
<button type="submit">Lưu bài</button>
```

Nếu hành động là gửi form, **nút HTML gốc** là nền tảng đầy đủ hơn rất nhiều so với một container có role.

## 20. WCAG 2.5.3 “Label in Name”: tên nên chứa nhãn nhìn thấy

Một nguyên tắc rất quan trọng: khi một điều khiển có **nhãn bằng văn bản nhìn thấy**, tên truy cập của nó cần **chứa văn bản đó** theo tiêu chí WCAG 2.5.3 (*Label in Name*, Level A). Tốt hơn nữa, tên thường nên **bắt đầu bằng nhãn nhìn thấy** để dễ dùng với lệnh giọng nói.

Ví dụ sai:

```html
<button type="button"
        aria-label="Tác vụ số ba">
  Tải tài liệu
</button>
```

Nhãn nhìn thấy: **Tải tài liệu**. Tên truy cập: **Tác vụ số ba**. Người dùng nói “Nhấp Tải tài liệu” có thể gặp khó khăn vì tên máy đọc không chứa cụm đó.

Ví dụ tốt nhất:

```html
<button type="button">Tải tài liệu</button>
```

Nếu cần thêm ngữ cảnh để phân biệt hai nút, **giữ từ ngữ nhìn thấy trong tên**:

```html
<button type="button"
        aria-label="Tải tài liệu bài HTML">
  Tải tài liệu
</button>
```

Tên “Tải tài liệu bài HTML” bắt đầu bằng nhãn hiển thị “Tải tài liệu”. Tuy nhiên, vì `aria-label` là chuỗi tĩnh, cần cập nhật nó nếu tên bài học thay đổi.

Một cách tốt hơn khi có heading:

```html
<h2 id="bai-html-title">Bài HTML</h2>

<button type="button"
        id="tai-html"
        aria-labelledby="tai-html bai-html-title">
  Tải tài liệu
</button>
```

Tên dự kiến: **“Tải tài liệu Bài HTML”**. Văn bản “Tải tài liệu” được lấy từ nút; heading cung cấp ngữ cảnh.

**Lưu ý nghiệp vụ:** các ví dụ `type="button"` mới minh họa cách đặt tên. Muốn thực sự tải tệp, nên dùng `<a href="/duong-dan-tep">` nếu đây là điều hướng/tải tài nguyên, hoặc triển khai hành động phù hợp. ARIA không tự thực hiện tải tệp.

## 21. Tên động: khi nội dung thay đổi, phải giữ đồng bộ

Một ứng dụng có nút mở/đóng bộ lọc. Khi trạng thái thay đổi, tên phải mô tả hành động hiện tại và trạng thái `aria-expanded` phải phản ánh đúng.

HTML mẫu ban đầu:

```html
<button type="button"
        id="nut-bo-loc"
        aria-expanded="false"
        aria-controls="noi-dung-bo-loc">
  Hiện bộ lọc
</button>

<div id="noi-dung-bo-loc" hidden>
  <p>Chọn chủ đề để lọc tài liệu.</p>
</div>
```

Nếu ứng dụng cần một disclosure tùy biến, có thể đồng bộ:

```js
const button = document.querySelector("#nut-bo-loc");
const panel = document.querySelector("#noi-dung-bo-loc");

button.addEventListener("click", () => {
  const willOpen = panel.hidden;

  panel.hidden = !willOpen;
  button.setAttribute("aria-expanded", String(willOpen));
  button.textContent = willOpen ? "Ẩn bộ lọc" : "Hiện bộ lọc";
});
```

Ở ví dụ này, **tên từ nội dung nút** cập nhật cùng trạng thái, không cần `aria-label`. Người dùng nhìn thấy và công nghệ hỗ trợ nhận tên nhất quán.

Nhưng nếu JS không chạy, nút không mở panel. Đối với một vùng nội dung hiện/ẩn thông thường, HTML gốc `details` có thể tốt hơn:

```html
<details>
  <summary>Bộ lọc tài liệu</summary>
  <p>Chọn chủ đề để lọc tài liệu.</p>
</details>
```

### Nếu dùng `aria-label` tĩnh

```html
<button type="button"
        aria-label="Hiện bộ lọc"
        aria-expanded="true">
  Ẩn bộ lọc
</button>
```

Đây là trạng thái **không nhất quán**: tên ARIA nói “Hiện”, văn bản nhìn thấy nói “Ẩn” và `aria-expanded` đã là true. Nếu dùng `aria-label` cho một nút đổi trạng thái, **cần đồng bộ tên và hành vi cùng lúc**.

### Cập nhật tên có tự được đọc tức thời không?

Khi accessible name thay đổi, trình duyệt có thể cập nhật dữ liệu trợ năng. Tuy vậy, **không bảo đảm trình đọc màn hình tự thông báo mọi thay đổi tên trong mọi ngữ cảnh**. Không dùng việc đổi `aria-label` như một giải pháp duy nhất để thông báo kết quả quan trọng. Khi cần, dùng cơ chế thông báo trạng thái phù hợp và kiểm thử thực tế.

## 22. Nhãn dài, ngôn ngữ và khả năng dịch nội dung

`aria-label` đặt một **chuỗi tĩnh trong markup**:

```html
<button type="button" aria-label="Mở giỏ tài liệu">
  <span aria-hidden="true">☰</span>
</button>
```

Chuỗi đó cần được dịch nếu giao diện chuyển ngôn ngữ. Đừng để trang hiển thị tiếng Việt nhưng tên truy cập vẫn ở tiếng Anh do bỏ sót bản dịch.

```html
<html lang="vi">
```

Khi trang đa ngôn ngữ:

- Đặt `lang` trên `html` theo ngôn ngữ chính.
- Đặt `lang` ở cụm văn bản khác ngôn ngữ khi cần.
- Kiểm tra `aria-label` của các nút icon vì chúng không có nội dung nhìn thấy để người kiểm thử dễ phát hiện lỗi dịch.
- Nếu dùng `aria-labelledby` tới văn bản đã hiển thị và được dịch cùng giao diện, **ít có nguy cơ tạo hai bản dịch khác nhau**.
- Không đưa một đoạn hướng dẫn dài vào tên chỉ vì muốn “người dùng nghe hết”; dùng `aria-describedby` cho nội dung bổ sung phù hợp.

### Tránh các tên giống nhau, mơ hồ

```html
<button type="button" aria-label="Mở">...</button>
<button type="button" aria-label="Mở">...</button>
<button type="button" aria-label="Mở">...</button>
```

Không thể biết ba nút mở thứ gì. Nếu chỉ có icon, tên nên đủ ngữ cảnh: “Mở bộ lọc”, “Mở tài liệu đính kèm”, “Mở thông tin bài học”.

### Không nhồi vai trò vào tên một cách máy móc

`aria-label="Nút Tìm kiếm"` có thể khiến công nghệ hỗ trợ đọc tương đương “Nút Tìm kiếm, nút”. Thường chỉ cần `aria-label="Tìm kiếm"`, vì role `button` đã được cung cấp riêng.

## 23. Lỗi ID và DOM khiến `aria-labelledby` mất tác dụng

`aria-labelledby` phụ thuộc các **tham chiếu ID**. Những lỗi sau rất thường gặp.

### Không tồn tại ID đích

```html
<section aria-labelledby="title">
  <h2 id="heading">Bài học mới</h2>
</section>
```

`aria-labelledby="title"` không trỏ đến `heading`. Sửa:

```html
<section aria-labelledby="heading">
  <h2 id="heading">Bài học mới</h2>
</section>
```

### Thêm dấu `#` như selector

```html
<!-- Không đúng -->
<section aria-labelledby="#heading">...</section>
```

Sửa thành `aria-labelledby="heading"`.

### Trùng `id`

```html
<h2 id="title">Bài HTML</h2>
<h2 id="title">Bài CSS</h2>

<section aria-labelledby="title">
  ...
</section>
```

Khi có ID trùng, quan hệ tham chiếu trở nên **mơ hồ hoặc sai mục đích**. Không dựa vào việc một trình duyệt tình cờ chọn phần tử “đúng” để coi markup hợp lệ. Hãy bảo đảm ID duy nhất trong phạm vi cần thiết.

### Cập nhật DOM nhưng quên cập nhật ID

Các framework có thể tạo danh sách nhiều thẻ bài học. Nếu mọi thẻ cùng dùng `id="card-title"`, các nút `aria-labelledby` trỏ nhầm tiêu đề.

Ví dụ mã hóa trực tiếp hai thẻ:

```html
<article aria-labelledby="card-html-title">
  <h2 id="card-html-title">HTML</h2>
  <a href="/html">Xem bài HTML</a>
</article>

<article aria-labelledby="card-css-title">
  <h2 id="card-css-title">CSS</h2>
  <a href="/css">Xem bài CSS</a>
</article>
```

Sử dụng ID có tính duy nhất, không dùng cùng một chuỗi ID cố định cho mọi component.

### Nguồn nằm ở phạm vi DOM không thể tham chiếu trực tiếp

Quan hệ IDREF có giới hạn theo **cây/phạm vi tham chiếu**; các phần tử ở shadow root khác hoặc chưa được tạo không nhất thiết được tìm thấy như các node ở cùng một cây. Khi dùng Web Components, đừng tự giả định chuỗi ID toàn trang có thể tham chiếu xuyên mọi ranh giới Shadow DOM. Cần nghiên cứu API và quy tắc riêng khi thực sự dùng shadow DOM.

### Nguồn bị xóa hoặc đổi nội dung

Khi script xóa phần tử mang ID hoặc tạo lại nó với ID khác, tên truy cập có thể mất hoặc đổi. Tránh dùng cấu trúc DOM không ổn định làm nguồn tên của điều khiển quan trọng mà không kiểm thử.

## 24. CSS và sự khác nhau giữa văn bản nhìn thấy, văn bản được đọc

Tên truy cập không hoàn toàn đồng nhất với `element.textContent`. CSS và trạng thái hiển thị có thể ảnh hưởng cách tính tên.

```html
<button type="button">
  <span aria-hidden="true">★</span>
  Lưu bài học
</button>
```

Tên hợp lý dự kiến: **“Lưu bài học”**; ngôi sao bị ẩn khỏi cách tính tên theo ý nghĩa trang trí.

### `display: none` không phải kỹ thuật ẩn chữ để trình đọc màn hình đọc theo cách thông thường

```html
<button type="button">
  <span style="display:none">Tìm tài liệu</span>
  🔍
</button>
```

Đoạn “Tìm tài liệu” bị ẩn theo CSS và thông thường **không đóng góp như văn bản hiện diện** cho tên từ nội dung. Có ngoại lệ khi một node ẩn được **tham chiếu trực tiếp** bằng `aria-labelledby`, như phần trước. Nhưng nên chọn mẫu rõ ràng hơn: nút có tên nhìn thấy, `aria-label` cho icon-only, hoặc văn bản ẩn thị giác bằng CSS phù hợp.

### `opacity: 0` và phần tử nằm ngoài màn hình

Những cách làm trong suốt hoặc đặt nội dung ngoài vùng nhìn **không nhất thiết loại nó khỏi cây trợ năng**. Tuy nhiên, đừng lạm dụng để giấu văn bản quan trọng; nội dung có thể vẫn chiếm vị trí focus hoặc tạo trải nghiệm không nhất quán.

### CSS pseudo-element `::before`, `::after`

Văn bản do CSS sinh ra có thể tham gia tính tên trong một số trường hợp theo thuật toán và triển khai. Nhưng **không dùng pseudo-element làm nguồn tên duy nhất cho điều khiển quan trọng**: nếu CSS không tải, thông tin mất; kết quả có thể khác giữa các trình duyệt/công nghệ hỗ trợ.

### `title` không phải lựa chọn đặt tên chính

```html
<button type="button" title="Tìm kiếm">
  🔍
</button>
```

`title` có thể tham gia làm nguồn tên hoặc mô tả dự phòng tùy phần tử và nguồn tên khác. Nhưng tooltip thường khó truy cập nhất quán bằng bàn phím/chạm, vì vậy **không thay thế nhãn có ý nghĩa hoặc `aria-label` phù hợp**.

## 25. Kiểm tra trong DevTools: đọc tên *đã tính*, không chỉ thuộc tính

Giả sử có:

```html
<h2 id="doc-title">Tài liệu đang học</h2>

<section id="doc-panel"
         aria-labelledby="doc-title">
  <p>Học HTML ngữ nghĩa và ARIA.</p>
</section>
```

Bước kiểm tra:

1. Mở trang trong một trình duyệt hiện đại.
2. Mở DevTools → Elements/Inspector.
3. Chọn `section#doc-panel`.
4. Mở mục **Accessibility** hoặc **Accessibility Tree** (tên thay đổi theo trình duyệt).
5. Quan sát **role** và **accessible name đã được tính**.
6. So sánh kết quả khi xóa `aria-labelledby` trong bản thử nghiệm.
7. Đổi giá trị thành ID không tồn tại rồi quan sát tên có còn không.
8. Thử thêm `aria-label` bên cạnh `aria-labelledby` và xem nguồn nào thắng.
9. Kiểm tra đối tượng trong cây trợ năng có tên phù hợp khi trang được cập nhật.
10. Lặp lại với button, nav, dialog và input có `label`.

### API DOM đọc attribute không cho biết toàn bộ accessible name

```js
const section = document.querySelector("#doc-panel");

console.log(section.getAttribute("aria-labelledby"));
// "doc-title"

console.log(document.querySelector("#doc-title").textContent);
// "Tài liệu đang học"
```

Đoạn JavaScript đọc **chuỗi thuộc tính** và text của node, chứ **không chạy toàn bộ thuật toán tính tên truy cập** của trình duyệt. Đừng tự viết hàm “accessible name = aria-label || textContent” rồi tin kết quả đúng cho mọi phần tử.

### Kiểm tra `label` gốc

```html
<label for="email-debug">Email đăng ký</label>
<input id="email-debug" name="email" type="email">
```

```js
const input = document.querySelector("#email-debug");

console.log(input.labels?.[0]?.textContent.trim());
// "Email đăng ký"
```

`input.labels` giúp kiểm tra liên kết HTML gốc, nhưng tên đã tính cuối cùng vẫn phải được kiểm tra trong Accessibility panel, đặc biệt nếu input có thêm ARIA.

## 26. Thử bằng bàn phím và công nghệ hỗ trợ

Tên truy cập là thông tin quan trọng, nhưng **không thay thế kiểm thử thao tác**.

### Quy trình bàn phím

1. Không dùng chuột, nhấn `Tab` tới các link và button.
2. Kiểm tra chỉ báo focus có đủ rõ.
3. Thử `Enter` trên link để điều hướng.
4. Thử `Enter`/`Space` theo quy tắc native của button.
5. Dùng `Tab` tới trường form; kiểm tra label nhìn thấy và trình tự nhập.
6. Kích hoạt form GET bằng nút submit; kiểm tra URL query đúng.
7. Đổi nội dung một nhóm disclosure; kiểm tra trạng thái mở/đóng nhất quán.
8. Nếu có dialog, thử focus trong modal, Esc và nút đóng.
9. Thử khi CSS hoặc JavaScript bị tắt để xác định nội dung cốt lõi còn truy cập được không.

### Quy trình với trình đọc màn hình

Nếu có môi trường kiểm thử, dùng công cụ phù hợp như NVDA, VoiceOver hoặc TalkBack. Từng công cụ có phím tắt riêng; không giả định cùng một cách điều hướng.

Cần xác minh:

- Nút icon-only được đọc là “Tìm kiếm, nút” hoặc cách tương đương có đủ ngữ cảnh?
- Hai nav có tên khác nhau?
- Một region được đặt tên từ heading đúng?
- Form control được đọc bằng nhãn nhìn thấy?
- Các link “Đọc thêm” có đủ ngữ cảnh khi duyệt danh sách link?
- Dialog có tên và có đường đóng?
- Các mô tả bổ sung được công bố đúng lúc, không làm tên quá dài?

### Điều khiển bằng giọng nói

Nếu hệ thống có công nghệ nhập bằng giọng nói, hãy nói **chính văn bản nhãn nhìn thấy**. Nếu nút ghi “Tải tài liệu” nhưng chương trình đặt tên “Tác vụ số 3”, đây là tín hiệu cần sửa theo *Label in Name*.

Không yêu cầu người dùng ghi nhớ một nhãn ARIA bí mật khác hoàn toàn với nội dung đang thấy.

## 27. Ví dụ hoàn chỉnh: trang tìm tài liệu có tên truy cập rõ ràng

Ví dụ dưới đây kết hợp:

- Landmark điều hướng được đặt tên.
- Form tìm kiếm GET với `label` gốc.
- Nút biểu tượng có `aria-label`.
- `section` có tên từ heading.
- Các liên kết “Đọc thêm” tự kết hợp tên với heading.
- `details` mở/đóng phần hướng dẫn **không cần JavaScript**.
- CSS focus và nội dung được giữ hữu ích khi CSS không tải.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thư viện tài liệu HTML</title>

  <style>
    body {
      max-width: 50rem;
      padding: 0 1rem;
      margin: 2rem auto;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #17212b;
      background: #fff;
    }

    nav ul {
      display: flex;
      gap: 1rem;
      flex-wrap: wrap;
      padding: 0;
      list-style: none;
    }

    button {
      font: inherit;
      padding: 0.5rem 0.7rem;
    }

    a:focus-visible,
    button:focus-visible,
    input:focus-visible,
    summary:focus-visible {
      outline: 3px solid #2459a4;
      outline-offset: 3px;
    }

    .bo-qua {
      position: absolute;
      left: -10000px;
      top: 0;
    }

    .bo-qua:focus {
      left: 1rem;
      top: 1rem;
      background: white;
      padding: 0.5rem;
    }
  </style>
</head>
<body>
  <a class="bo-qua" href="#noi-dung">
    Bỏ qua điều hướng
  </a>

  <header>
    <p>Thư viện học HTML</p>

    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/">Trang chủ</a></li>
        <li><a href="/tai-lieu">Tài liệu</a></li>
        <li><a href="/bai-tap">Bài tập</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung" tabindex="-1">
    <h1>Tài liệu HTML</h1>

    <section aria-labelledby="tim-title">
      <h2 id="tim-title">Tìm tài liệu</h2>

      <form action="/tai-lieu"
            method="get"
            role="search"
            aria-label="Tìm trong thư viện">
        <label for="q">Từ khóa</label>
        <input id="q"
               name="q"
               type="search"
               required>

        <button type="submit" aria-label="Tìm tài liệu">
          <svg viewBox="0 0 24 24"
               width="20" height="20"
               aria-hidden="true" focusable="false">
            <circle cx="10" cy="10" r="6"
                    fill="none" stroke="currentColor"
                    stroke-width="2"/>
            <path d="m14.5 14.5 6.5 6.5"
                  fill="none" stroke="currentColor"
                  stroke-width="2"/>
          </svg>
        </button>
      </form>
    </section>

    <section aria-labelledby="bai-title">
      <h2 id="bai-title">Bài học nổi bật</h2>

      <article aria-labelledby="html-title">
        <h3 id="html-title">HTML ngữ nghĩa</h3>
        <p>Viết cấu trúc trang theo mục đích nội dung.</p>
        <a href="/tai-lieu/html-ngu-nghia"
           id="more-html"
           aria-labelledby="more-html html-title">
          Đọc thêm
        </a>
      </article>

      <article aria-labelledby="form-title">
        <h3 id="form-title">Biểu mẫu HTML</h3>
        <p>Tạo nhãn và gửi dữ liệu theo cơ chế gốc.</p>
        <a href="/tai-lieu/bieu-mau"
           id="more-form"
           aria-labelledby="more-form form-title">
          Đọc thêm
        </a>
      </article>
    </section>

    <section aria-labelledby="guide-title">
      <h2 id="guide-title">Hướng dẫn</h2>

      <details>
        <summary>Cách tìm bài học nhanh</summary>
        <p>
          Nhập từ khóa vào ô tìm kiếm hoặc chọn
          một liên kết trong danh sách bài học.
        </p>
      </details>
    </section>
  </main>

  <footer>
    <p>Thư viện học HTML tiếng Việt.</p>
  </footer>
</body>
</html>
```

### Một số tên truy cập dự kiến

| Đối tượng | Role (định hướng) | Tên truy cập dự kiến |
| --- | --- | --- |
| `nav` | navigation | Điều hướng chính |
| `form role="search"` | search | Tìm trong thư viện |
| `input#q` | searchbox | Từ khóa |
| Nút biểu tượng tìm | button | Tìm tài liệu |
| `section` bài nổi bật | region | Bài học nổi bật |
| `article` đầu | article | HTML ngữ nghĩa |
| Link “Đọc thêm” đầu | link | Đọc thêm HTML ngữ nghĩa |
| Link “Đọc thêm” sau | link | Đọc thêm Biểu mẫu HTML |
| `details/summary` | disclosure/summary theo ánh xạ trình duyệt | Cách tìm bài học nhanh |

Tên role, số node và cách thông báo thực tế **có thể khác nhau theo công cụ**. Đây là bảng dự đoán để người học kiểm chứng, không phải yêu cầu mọi browser dùng cùng một chuỗi.

### Vì sao đây là ví dụ tăng cường dần?

- Khi CSS lỗi, heading, nav, link, form và details vẫn tồn tại với ngữ nghĩa.
- Khi JavaScript không chạy, link vẫn điều hướng và `details` vẫn mở/đóng bằng cơ chế HTML gốc.
- Form GET vẫn có thể gửi dữ liệu theo `action` khi có endpoint thật.
- Nút biểu tượng cần SVG hiển thị để người nhìn hiểu tác dụng; trong sản phẩm thực tế, cân nhắc thêm văn bản nhìn thấy nếu không gian cho phép.
- `aria-labelledby` tham chiếu heading và link thật, không cần script để tổng hợp tên.

**Giới hạn:** các đường dẫn `/tai-lieu`, `/bai-tap` là URL minh họa. Ứng dụng phải triển khai tài nguyên và xử lý form phía máy chủ; tên truy cập đúng **không tự tạo chức năng backend**.

## 28. Những lỗi thường gặp và cách sửa

### Lỗi 1: Dùng `aria-label` thay mọi `label` gốc

```html
<input name="email" type="email" aria-label="Email">
```

Có thể tạo tên chương trình, nhưng **không có nhãn nhìn thấy**. Khi làm biểu mẫu thông thường, nên viết:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email">
```

### Lỗi 2: Gắn `aria-label` khác hẳn chữ trên nút

```html
<button type="button"
        aria-label="Thao tác số 2">
  Đọc bài
</button>
```

Tên ARIA che mất “Đọc bài”. **Sửa:** bỏ aria-label, hoặc bảo đảm tên mới chứa nhãn nhìn thấy theo *Label in Name*.

### Lỗi 3: Đồng thời viết `aria-label` và `aria-labelledby` không có lý do

```html
<span id="title">Mở danh sách</span>
<button aria-label="Chọn bài"
        aria-labelledby="title">
  Mở
</button>
```

`aria-labelledby` ưu tiên; không có nghĩa hai tên tự cộng lại. **Sửa:** một nguồn tên rõ ràng, hoặc thiết kế tham chiếu có chủ đích.

### Lỗi 4: Viết `aria-labelledby="#title"`

```html
<section aria-labelledby="#title">
  <h2 id="title">Kết quả</h2>
</section>
```

**Sửa:** `aria-labelledby="title"`.

### Lỗi 5: ID được tham chiếu không tồn tại

Nếu `aria-labelledby="filter-title"` nhưng phần tử thật là `id="filters-title"`, tên có thể trống hoặc rơi về nguồn khác. **Sửa:** đồng bộ ID và kiểm tra tên đã tính trong DevTools.

### Lỗi 6: ID trùng trong nhiều component

Hai nút cùng tham chiếu `id="card-title"` có thể lấy sai tên. **Sửa:** mỗi thẻ dùng ID riêng, ví dụ `card-html-title` và `card-css-title`.

### Lỗi 7: Tạo tên dài bằng `aria-labelledby` tham chiếu hướng dẫn

```html
<input aria-labelledby="long-instructions">
<p id="long-instructions">
  Vui lòng nhập đầy đủ thông tin theo hướng dẫn...
</p>
```

**Sửa:** dùng `label` ngắn và `aria-describedby` cho hướng dẫn dài.

### Lỗi 8: Dùng `aria-describedby` thay tên

```html
<input aria-describedby="email-help">
<p id="email-help">Email dùng để nhận bài học.</p>
```

Trường vẫn có thể thiếu name. **Sửa:** thêm `label` hoặc nguồn tên phù hợp; giữ `aria-describedby` cho mô tả.

### Lỗi 9: Dùng `aria-label` trên generic `div`

```html
<div aria-label="Bảng tin">
  ...
</div>
```

Role generic không cho tác giả đặt tên theo cách đó. **Sửa:** dùng `section` có named region nếu thật sự là vùng riêng, hoặc giữ `div` trung tính khi chỉ dùng layout.

### Lỗi 10: Tên trùng nhau cho nhiều nút chỉ có icon

```html
<button aria-label="Xóa">×</button>
<button aria-label="Xóa">×</button>
```

Trong một bảng có nhiều hàng, người dùng có thể không biết xóa mục nào. **Sửa:** bổ sung ngữ cảnh vào tên (“Xóa bài HTML”, “Xóa bài CSS”) và có xác nhận phù hợp khi hành động nguy hiểm.

### Lỗi 11: Cho rằng ARIA tự làm nút hoạt động

```html
<div role="button"
     aria-label="Mở hướng dẫn">
  ...
</div>
```

Chưa có khả năng kích hoạt native. **Sửa:** dùng `button type="button"` với hành vi phù hợp hoặc phần tử `details` cho nội dung disclosure.

### Lỗi 12: Nhét vai trò vào tên

`aria-label="Nút Tìm kiếm"` có thể đọc lặp “nút”. **Sửa:** đặt tên hành động “Tìm kiếm”, để role đến từ `button`.

### Lỗi 13: Dùng `title` làm tên duy nhất

`title` có thể góp phần tạo tên/mô tả dự phòng, nhưng tooltip không dễ tiếp cận nhất quán qua chạm/bàn phím. **Sửa:** nhãn nhìn thấy, `aria-label` trên icon-only hoặc `aria-labelledby` khi có text phù hợp.

### Lỗi 14: Ẩn điều khiển bằng `aria-hidden`

```html
<div aria-hidden="true">
  <button type="button">Đóng</button>
</div>
```

Nút vẫn có thể focus nhưng bị ẩn khỏi mô hình trợ năng. **Sửa:** không đặt vùng tương tác thật trong cây bị `aria-hidden`; chọn cơ chế ẩn/khóa phù hợp.

### Lỗi 15: Chỉ đọc `getAttribute("aria-label")` để báo đã kiểm thử tên

Thuộc tính tồn tại không chứng minh accessible name đã đúng. Nó có thể bị `aria-labelledby` ghi đè hoặc role cấm đặt tên. **Sửa:** kiểm tra **computed accessible name** trong Accessibility panel và thử công nghệ hỗ trợ.

### Lỗi 16: Không cập nhật tên sau khi dịch hoặc đổi trạng thái

`aria-label` cũ có thể không còn khớp nút hiện tại. **Sửa:** quản lý tên cùng dữ liệu/i18n và trạng thái; ưu tiên tên lấy từ nội dung nhìn thấy khi có thể.

### Lỗi 17: Đặt tên cho mọi container để “tăng accessibility”

Việc thêm hàng chục named region làm danh sách landmark ồn và khó duyệt. **Sửa:** chỉ đặt tên các nhóm có mục đích thật sự, dựa trên cấu trúc nội dung.

## 29. Bài thực hành: sửa nhãn cho trang học HTML

**Bối cảnh.** Trang học HTML có:

- Hai vùng điều hướng: chính và mục lục trong bài.
- Form GET tìm tài liệu, input `name="q"`.
- Nút chỉ có biểu tượng kính lúp.
- Hai thẻ bài học, mỗi thẻ có heading và link “Đọc thêm”.
- Một vùng hướng dẫn có heading nhìn thấy.

**Yêu cầu nghiệp vụ:**

1. Hai `nav` có tên truy cập phân biệt.
2. Ô tìm kiếm có **nhãn nhìn thấy “Từ khóa”** và tên chương trình tương ứng.
3. Nút kính lúp có tên **“Tìm tài liệu”**.
4. Mỗi link “Đọc thêm” phải có tên truy cập chứa chính cụm **“Đọc thêm”** và tên bài học.
5. Vùng hướng dẫn lấy tên từ heading nhìn thấy.
6. Nội dung và link cơ bản vẫn dùng được khi JavaScript bị tắt.
7. Không gắn ARIA cho các `div` chỉ dùng bố cục.

### Mã ban đầu cố tình có lỗi

```html
<nav>
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<nav>
  <a href="#vi-du">Ví dụ</a>
  <a href="#thuc-hanh">Thực hành</a>
</nav>

<form action="/tai-lieu" method="get">
  <input name="q"
         type="search"
         placeholder="Từ khóa">

  <button type="submit" aria-label="Nút số một">🔍</button>
</form>

<div class="vung" aria-label="Hướng dẫn">
  <h2 id="guide">Hướng dẫn</h2>
  <p>Chọn một bài học để đọc.</p>
</div>

<article>
  <h2 id="title">HTML cơ bản</h2>
  <a href="/html" aria-label="Thông tin">Đọc thêm</a>
</article>

<article>
  <h2 id="title">Biểu mẫu</h2>
  <a href="/forms" aria-labelledby="#title">Đọc thêm</a>
</article>
```

### Việc cần làm

1. Sửa tên hai vùng `nav` bằng `aria-label` hoặc `aria-labelledby`.
2. Thêm `label` cho input; giữ `name="q"` để form GET gửi đúng dữ liệu.
3. Đổi tên ARIA của nút biểu tượng, tránh lặp từ “nút”.
4. Sửa vùng `div` thành phần tử ngữ nghĩa phù hợp, dùng heading để đặt tên.
5. Sửa ID trùng ở hai heading bài học.
6. Đặt tên link “Đọc thêm” theo mẫu `aria-labelledby` có tự tham chiếu hoặc, tốt hơn nếu được, đổi văn bản link nhìn thấy thành tên đầy đủ.
7. Viết kết quả dự kiến của ít nhất sáu đối tượng trong Accessibility panel.
8. Giải thích vì sao `aria-describedby` không thay cho `label`.
9. Xác định ít nhất ba lỗi mà **chỉ thêm `aria-label`** không giải quyết được.
10. Kiểm tra keyboard, link, dữ liệu GET và fallback khi JS/CSS lỗi.

<details>
<summary>Đáp án gợi ý — mở sau khi tự sửa</summary>

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<nav aria-label="Trong bài học">
  <a href="#vi-du">Ví dụ</a>
  <a href="#thuc-hanh">Thực hành</a>
</nav>

<form action="/tai-lieu" method="get" role="search">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" type="search" required>

  <button type="submit" aria-label="Tìm tài liệu">
    <span aria-hidden="true">🔍</span>
  </button>
</form>

<section aria-labelledby="guide-title">
  <h2 id="guide-title">Hướng dẫn</h2>
  <p>Chọn một bài học để đọc.</p>
</section>

<article aria-labelledby="title-html">
  <h2 id="title-html">HTML cơ bản</h2>

  <a id="more-html"
     href="/html"
     aria-labelledby="more-html title-html">
    Đọc thêm
  </a>
</article>

<article aria-labelledby="title-forms">
  <h2 id="title-forms">Biểu mẫu</h2>

  <a id="more-forms"
     href="/forms"
     aria-labelledby="more-forms title-forms">
    Đọc thêm
  </a>
</article>
```

**Tên dự kiến:**

| Phần tử | Role (định hướng) | Accessible name |
| --- | --- | --- |
| `nav` đầu | navigation | Điều hướng chính |
| `nav` sau | navigation | Trong bài học |
| `input#q` | searchbox | Từ khóa |
| Nút biểu tượng | button | Tìm tài liệu |
| `section` | region | Hướng dẫn |
| `article` HTML | article | HTML cơ bản |
| Link HTML | link | Đọc thêm HTML cơ bản |
| Link biểu mẫu | link | Đọc thêm Biểu mẫu |

**Ba lỗi không sửa chỉ bằng aria-label:**

1. `input` không có nhãn **nhìn thấy**: nên dùng `label`, không chỉ tên ẩn.
2. Hai heading cùng `id="title"`: phải sửa **ID trùng**.
3. `div aria-label` không phải region hợp lệ theo ngữ nghĩa gốc.
4. Tên link “Đọc thêm” có thể không chứa chữ nhìn thấy nếu dùng `aria-label` sai; cần giữ *Label in Name*.
5. Nếu link `href` hoặc form endpoint thiếu, tên truy cập đúng cũng **không tạo hành vi điều hướng/gửi**.

**Kiểm thử:** dùng Tab đến nav/link/form, thử Enter trên link và submit, kiểm tra vùng focus. Mở Accessibility panel để đối chiếu role/name. Khi nhập `html` rồi gửi form, URL dự kiến có `q=html`; đích `/tai-lieu` và các đường dẫn khác phải được ứng dụng triển khai thật.

</details>

## 30. Bảng kiểm tra trước khi xuất bản

- [ ] Đã chọn phần tử HTML có ngữ nghĩa thích hợp trước khi thêm ARIA?
- [ ] Đã xác định role của phần tử **có cho phép đặt tên từ tác giả** không?
- [ ] Những nút có chữ hoặc link có tên rõ có thực sự cần ARIA bổ sung không?
- [ ] Form control có nhãn `<label>` nhìn thấy và liên kết đúng khi có thể?
- [ ] Không nhầm `name` gửi form với accessible name?
- [ ] Nút icon-only có tên mô tả hành động và icon trang trí không tạo nhiễu?
- [ ] Nếu dùng `aria-label`, tên có rõ mục đích và được dịch đúng ngôn ngữ?
- [ ] Nếu có nhãn chữ nhìn thấy, accessible name có **chứa nhãn đó** theo WCAG 2.5.3?
- [ ] Nếu dùng `aria-labelledby`, mỗi ID tham chiếu có thật, không trùng và không có dấu `#`?
- [ ] Thứ tự nhiều ID trong `aria-labelledby` tạo tên tự nhiên, không đảo ngữ?
- [ ] Không tham chiếu một đoạn hướng dẫn quá dài để làm tên?
- [ ] `aria-describedby` được dùng cho mô tả, không thay nhãn?
- [ ] Không đặt `aria-label` và `aria-labelledby` đồng thời một cách vô cớ?
- [ ] Không ghi đè tên HTML gốc bằng một chuỗi ARIA khác nhãn nhìn thấy?
- [ ] Hai `nav` hoặc nhiều landmark cùng loại có tên đủ phân biệt?
- [ ] `section`/`form` chỉ được đặt tên khi nhóm thực sự có ý nghĩa?
- [ ] `dialog` dùng heading có tên và cơ chế mở/đóng phù hợp?
- [ ] `fieldset`/`legend` được ưu tiên cho nhóm form thông thường?
- [ ] `table`/`caption` và `img`/`alt` được dùng theo ngữ nghĩa gốc?
- [ ] Không cố đặt tên lên generic `div`/`span`/`p` bằng ARIA không hợp lệ?
- [ ] Không có nút focusable trong vùng `aria-hidden="true"`?
- [ ] Nguồn văn bản ẩn được tham chiếu có hành vi đúng sau khi kiểm tra computed name?
- [ ] Tên, văn bản nhìn thấy và trạng thái được đồng bộ khi giao diện cập nhật?
- [ ] CSS không làm mất nhãn hoặc dấu focus quan trọng?
- [ ] Form/link/nội dung cốt lõi có đường hoạt động khi JS lỗi?
- [ ] Đã đọc **computed accessible name** trong DevTools, không chỉ nhìn attribute?
- [ ] Đã thử điều hướng bằng bàn phím, công nghệ hỗ trợ và giọng nói khi có điều kiện?
- [ ] Đã kiểm tra trên những trình duyệt/thiết bị mục tiêu quan trọng?
- [ ] Máy chủ vẫn kiểm tra dữ liệu và quyền; ARIA không được coi là kiểm tra bảo mật?

## 31. Ghi nhớ

- **Accessible name** là tên chương trình mà công nghệ hỗ trợ dùng để nhận biết đối tượng; nó khác `name` của form, `id` của DOM và giá trị nhập.
- **HTML gốc trước:** `button`, `a href`, `label`, `alt`, `legend`, `caption` thường đã cung cấp tên phù hợp, không cần ARIA bổ sung.
- **`aria-label`** đặt một **chuỗi tên trực tiếp**; hữu ích cho nút chỉ có icon hoặc landmark cần tên khi không có văn bản để tham chiếu.
- **`aria-labelledby`** lấy tên từ **một hoặc nhiều phần tử có ID**. ID viết **không có `#`**; thứ tự ID quyết định thứ tự các phần văn bản trong tên.
- Khi cùng hợp lệ, **`aria-labelledby` thường ưu tiên `aria-label`**, và cả hai có thể ghi đè tên từ HTML gốc hoặc nội dung.
- **Không phải role nào cũng được đặt tên.** `div`/`span` generic không trở thành named region chỉ nhờ `aria-label`.
- **WCAG 2.5.3 Label in Name:** nếu có nhãn chữ nhìn thấy, tên truy cập nên **chứa nhãn nhìn thấy**, tốt hơn khi bắt đầu bằng cùng cụm từ.
- **`aria-describedby`** mô tả bổ sung, không thay tên. Hãy dùng nhãn ngắn, dễ hiểu và hướng dẫn riêng.
- **Nhãn tham chiếu ẩn có quy tắc đặc biệt** trong thuật toán tính tên; cần kiểm thử với CSS/ARIA và DevTools, không suy luận đơn giản từ DOM text.
- **Tên tốt chưa đủ:** một điều khiển còn phải hoạt động bằng bàn phím, có trạng thái đúng, có đường fallback khi JS/CSS lỗi và có xử lý dữ liệu thật khi cần.

**Tài liệu tham khảo:**

- [W3C – Accessible Name and Description Computation 1.2](https://www.w3.org/TR/accname-1.2/): thuật toán tính tên, mô tả, thứ tự tham chiếu và nội dung ẩn.
- [W3C – ARIA in HTML](https://www.w3.org/TR/html-aria/): giới hạn vai trò và trường hợp không được dùng `aria-label`/`aria-labelledby` trên HTML.
- [W3C – HTML Accessibility API Mappings](https://www.w3.org/TR/html-aam-1.0/): nguồn tên và vai trò của từng phần tử HTML.
- [W3C WAI – Providing Accessible Names and Descriptions](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/): thực hành chọn tên và mô tả.
- [W3C WCAG 2.2 – Understanding 2.5.3 Label in Name](https://www.w3.org/WAI/WCAG22/Understanding/label-in-name): sự liên quan giữa nhãn nhìn thấy và tên truy cập.
- [MDN – aria-label](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-label): cú pháp, tình huống và giới hạn.
- [MDN – aria-labelledby](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-labelledby): tham chiếu nhiều ID, ưu tiên và kết hợp tên.
- [MDN – aria-describedby](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-describedby): mô tả bổ sung cho điều khiển.
- [W3C WAI – Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn, nhóm biểu mẫu theo HTML gốc.
