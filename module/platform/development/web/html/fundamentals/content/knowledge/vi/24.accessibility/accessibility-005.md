# Phân biệt nội dung bị ẩn với nội dung còn trong cây khả năng tiếp cận

Một giao diện có thể **không nhìn thấy** một đoạn nội dung nhưng trình đọc màn hình vẫn nhận ra nó. Ngược lại, một thông báo có thể **hiển thị rất rõ** trên màn hình nhưng lại bị loại khỏi thông tin mà công nghệ hỗ trợ tiếp cận. Điều đó xảy ra vì “hiển thị”, “tồn tại trong DOM”, “có mặt trong cây khả năng tiếp cận” và “có thể nhận focus” là **những trạng thái khác nhau**.

Ví dụ: nút “Mở menu” làm xuất hiện một bảng liên kết. Nếu bảng bị ẩn bằng `opacity: 0`, người nhìn màn hình tưởng menu đã đóng, nhưng người dùng bàn phím vẫn có thể Tab vào các liên kết vô hình. Nếu bảng bị ẩn bằng `aria-hidden="true"`, công nghệ hỗ trợ có thể không thấy các liên kết, trong khi người dùng chuột vẫn nhìn thấy và nhấn được chúng. Nếu nút “Bỏ qua điều hướng” bị ẩn bằng `display: none`, người dùng bàn phím không thể dùng nó khi cần.

Bài thuộc chương **Khả năng tiếp cận** của học phần **WEB_HTML**. Chúng ta sẽ phân tích tác động của HTML, CSS và ARIA lên **DOM**, **cách trình duyệt vẽ**, **cây khả năng tiếp cận** (*accessibility tree*) và **thứ tự focus**. Từ đó, bạn sẽ biết khi nào cần ẩn nội dung khỏi tất cả mọi người, khi nào chỉ cần ẩn về mặt thị giác, và khi nào một thành phần vẫn phải được công nghệ hỗ trợ tìm thấy. Bài cũng hướng dẫn tạo giao diện chịu lỗi khi CSS, JavaScript và tài nguyên ngoài tải chậm hoặc không hoạt động.

> **Nguyên tắc:** Chọn cách ẩn theo **ý nghĩa và nhiệm vụ của người dùng**, không chọn chỉ vì một đoạn CSS trông có vẻ giấu được phần tử.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa **DOM**, kết quả hiển thị, cây khả năng tiếp cận và thứ tự điều hướng bằng bàn phím.
2. Phân biệt tác động của `hidden`, `display: none`, `visibility: hidden`, `opacity: 0`, kỹ thuật `visually-hidden`, `aria-hidden` và `inert`.
3. Xác định các trường hợp “không thấy bằng mắt nhưng còn trong accessibility tree” và “còn thấy bằng mắt nhưng bị loại khỏi tree”.
4. Thiết kế menu, nội dung mở rộng, hộp thoại, icon và thông báo có trạng thái ẩn/hiện nhất quán.
5. Tránh để người dùng Tab vào các điều khiển vô hình hoặc đặt `aria-hidden="true"` lên nội dung có thể nhận focus.
6. Viết nhãn và nội dung chỉ dành cho công nghệ hỗ trợ mà không giấu mất những chỉ dẫn quan trọng cho mọi người.
7. Kiểm tra **role, accessible name, state, focus** và cấu trúc bằng DevTools, bàn phím và trình đọc màn hình.
8. Thiết kế **progressive enhancement** để chức năng cơ bản vẫn có nghĩa khi JavaScript hoặc CSS không tải.

## 2. Bốn lớp cần phân biệt trước khi nói “ẩn”

Một phần tử HTML không chỉ có trạng thái “đang hiện” hoặc “đang ẩn”. Hãy xét bốn lớp:

| Lớp | Mô tả | Câu hỏi kiểm tra |
| --- | --- | --- |
| **DOM** | Cấu trúc nút và thuộc tính được trình duyệt tạo ra khi phân tích HTML và khi script chỉnh sửa | `document.querySelector()` có tìm thấy phần tử không? |
| **Hiển thị / rendering** | Phần tử có được tạo hộp bố cục, vẽ pixel và nhìn thấy không? | Người nhìn màn hình có nhìn thấy nó không? |
| **Accessibility tree** | Cấu trúc ngữ nghĩa mà trình duyệt phơi bày cho công nghệ hỗ trợ, cùng role, name, state, value, quan hệ | Trình đọc màn hình có thể nhận diện nội dung/điều khiển không? |
| **Focus và tương tác** | Điều khiển có thể được Tab đến, focus bằng script, nhấp hoặc kích hoạt không? | Người dùng bàn phím có thao tác được không? |

Một lớp không tự quyết định cả ba lớp còn lại.

### 2.1. Ví dụ phần tử có trong DOM nhưng không hiển thị

```html
<p id="internal-message" hidden>
  Đây là nội dung chưa được công bố.
</p>
```

Trong Console:

```js
const message = document.querySelector("#internal-message");
console.log(message !== null); // true
console.log(message?.hidden);  // true
```

Phần tử **vẫn nằm trong DOM**, nhưng thông thường không được vẽ và không được đưa vào accessibility tree như nội dung để người dùng đọc. `querySelector` tìm được nó **không chứng minh** người dùng nhìn thấy hay nghe được nó.

### 2.2. Ví dụ còn được vẽ nhưng không có trong accessibility tree

```html
<p aria-hidden="true">
  Nội dung này vẫn có thể nhìn thấy bằng mắt.
</p>
```

`aria-hidden="true"` không tạo `display: none`. Nội dung có thể vẫn được vẽ bình thường, nhưng phần tử và cây con thường bị loại khỏi accessibility tree. Đây chính là lý do **ARIA không phải công cụ CSS**.

### 2.3. Ví dụ không nhìn thấy nhưng còn khả năng được công bố

```html
<p class="visually-hidden">
  Câu này được ẩn về mặt thị giác nhưng vẫn hiện diện
  cho công nghệ hỗ trợ trong mô hình được thiết kế đúng.
</p>
```

Nếu lớp `visually-hidden` chỉ cắt hình ảnh khỏi vùng nhìn mà không dùng `display: none` hoặc `visibility: hidden`, văn bản thường **vẫn nằm trong accessibility tree**.

### 2.4. Accessibility tree không phải bản sao một-một của DOM

Không phải mọi `div`, `span` hay phần tử dùng thuần để bố cục đều xuất hiện thành một nút riêng có vai trò trong accessibility tree. Trình duyệt có thể gom nút văn bản, bỏ qua wrapper không mang ngữ nghĩa và tính toán **tên truy cập** (*accessible name*) từ nhiều nguồn.

Do đó, không thể kiểm tra tree bằng công thức “DOM có 20 phần tử thì accessibility tree phải có 20 nút”. Hãy đánh giá **nội dung và chức năng có được công bố đúng hay không**, thay vì đếm số nút.

## 3. Bảng tổng quan các cách ẩn thông dụng

Bảng dưới mô tả **hành vi thông thường** của các trình duyệt hiện đại với một phần tử cùng các phần tử con. Các chi tiết có thể khác theo trình duyệt, chế độ hỗ trợ và ngoại lệ đặc thù; phải kiểm thử thực tế.

| Kỹ thuật | Có nhìn thấy? | Trong accessibility tree? | Có thể Tab đến điều khiển con? |
| --- | --- | --- | --- |
| Thuộc tính HTML `hidden` thông thường | Không | Thông thường không | Không |
| CSS `display: none` | Không | Thông thường không | Không |
| CSS `visibility: hidden` | Không | Thông thường không | Không |
| CSS `opacity: 0` | Không thấy vì trong suốt | **Có thể vẫn có** | **Có thể vẫn Tab đến** |
| CSS chỉ đưa phần tử ra ngoài màn hình | Không nhìn thấy trong viewport | **Thường vẫn có** | Có thể vẫn Tab đến |
| Lớp `visually-hidden` đúng cách | Không thấy bằng mắt | **Thường vẫn có** | Điều khiển bên trong vẫn có thể focus |
| `aria-hidden="true"` | **Không thay đổi hiển thị** | Thông thường loại phần tử và cây con | **Không tự chặn Tab** |
| Thuộc tính `inert` | **Không tự ẩn về mặt thị giác** | Thông thường bị loại khỏi tree | Không nhận tương tác/focus theo cơ chế inert |
| `details` chưa `open` | Nội dung bên trong bị thu gọn, `summary` vẫn hiện | `summary` còn, nội dung thu gọn thường không | Các điều khiển trong nội dung thu gọn không nhận Tab |
| `dialog` chưa mở | Không | Không công bố như dialog đang hiện | Không |
| Popover ở trạng thái đóng | Không | Không công bố nội dung nổi đang đóng | Không |

**Ghi nhớ:** các cột có thể khác nhau. Đặc biệt, `opacity: 0` và `aria-hidden="true"` **không phải** những cách thay thế cho `hidden`.

### 3.1. Đừng hiểu bảng như một hệ quy tắc tuyệt đối

Một số ngoại lệ cần nhớ:

- Một phần tử bị ẩn nhưng **được tham chiếu trực tiếp bằng `aria-labelledby` hoặc `aria-describedby`** có thể đóng góp văn bản vào việc tính tên/mô tả của điều khiển khác, tùy quy tắc accessible name. Điều này **không đồng nghĩa** toàn bộ phần tử ấy trở thành nội dung duyệt được.
- Với `visibility`, phần tử con có thể được khai báo `visibility: visible` trong một số cấu trúc, khiến kết quả hiển thị phức tạp hơn.
- `hidden="until-found"` là chế độ đặc biệt của HTML, **không giống hoàn toàn** `hidden` thông thường.
- Trình đọc màn hình công bố nội dung qua API của hệ điều hành và trình duyệt; biểu hiện thực tế có thể khác thứ bạn quan sát bằng mắt.

Khi cần quyết định thiết kế, kiểm thử **chính thành phần và trạng thái đang dùng**, không chỉ nhớ một ô của bảng.

## 4. Thuộc tính HTML `hidden`: ẩn nội dung chưa nên xuất hiện

Ví dụ:

```html
<p id="draft-notice" hidden>
  Bản nháp chưa sẵn sàng để công bố.
</p>
```

`hidden` biểu thị nội dung **không nên được trình bày** trong trạng thái hiện tại. Thông thường, phần tử bị ẩn khỏi màn hình và khỏi accessibility tree; các điều khiển con cũng không tham gia thứ tự Tab.

### 4.1. Đây là thuộc tính boolean/thuộc tính trạng thái HTML

```html
<p hidden>Đang ẩn</p>
<p hidden="">Cũng đang ẩn</p>
```

Không nên cho rằng:

```html
<!-- Vẫn là trạng thái hidden thông thường, KHÔNG có nghĩa false. -->
<p hidden="false">Tôi tưởng đã hiện</p>
```

Trong HTML, `hidden="false"` **không có nghĩa** “hiện”. Đừng dùng chuỗi `false` để tắt trạng thái ẩn. Hãy **loại bỏ thuộc tính** hoặc dùng DOM API:

```js
const notice = document.querySelector("#draft-notice");

if (notice) {
  notice.hidden = false; // Hiện
  // notice.hidden = true; // Ẩn lại
}
```

### 4.2. Khi nào `hidden` phù hợp?

- Một panel chỉ xuất hiện khi người dùng chọn “Xem chi tiết”, **nếu có cơ chế điều khiển và trạng thái phù hợp**.
- Một bước giao diện chưa đến lượt, khi người dùng vẫn có đường tiếp tục an toàn.
- Nội dung chỉ áp dụng trong một điều kiện cụ thể.
- Một thông báo lỗi chưa phát sinh.
- Một điều khiển tăng cường bằng JavaScript chưa sẵn sàng để hoạt động.

### 4.3. Khi nào `hidden` không phù hợp?

Không dùng `hidden` để “chỉ ẩn bằng mắt nhưng trình đọc màn hình vẫn đọc”. Thuộc tính này thường loại nội dung khỏi tree. Nếu bạn muốn **văn bản cho công nghệ hỗ trợ**, hãy xem kỹ thuật `visually-hidden` ở phần sau.

Không giấu thông tin bắt buộc sau một điều khiển chỉ hoạt động bằng JavaScript, khiến khi script lỗi nội dung không thể đọc. Nội dung cơ bản nên có đường truy cập độc lập.

### 4.4. CSS và thuộc tính `hidden`

Trong trình duyệt, trạng thái `hidden` thông thường thường được trình bày tương tự `display: none`. Tuy vậy, đừng cố dùng CSS như `[hidden] { display: block }` để “ép hiện” một phần tử vẫn mang trạng thái ẩn.

Cách nhất quán là **thay đổi trạng thái HTML** bằng `element.hidden = false` hoặc loại bỏ thuộc tính `hidden`. Nếu stylesheet và trạng thái HTML mâu thuẫn, người phát triển rất khó dự đoán kết quả về hiển thị và khả năng tiếp cận.

## 5. `display: none`: ẩn cả bố cục lẫn nội dung được phơi bày

Ví dụ:

```html
<div class="panel-closed">
  <h2>Hướng dẫn thanh toán</h2>
  <a href="/thanh-toan">Tiếp tục thanh toán</a>
</div>
```

```css
.panel-closed {
  display: none;
}
```

Với `display: none`, phần tử và cây con **không tạo hộp bố cục** theo cách thông thường. Nội dung cũng thường **không nằm trong accessibility tree** và liên kết con không nằm trong chuỗi Tab.

### 5.1. Khi nào dùng `display: none`?

- Thành phần không liên quan trong trạng thái hiện tại.
- Một panel mà bạn cần **thực sự đóng**, không chỉ làm trong suốt.
- Nội dung đang được thay thế bằng một màn hình khác sau khi điều kiện được xác lập.

Nhưng nếu toàn bộ trang chỉ có một nút JS để bỏ `display: none`, người dùng có thể bị mắc kẹt khi script lỗi. Thiết kế khả năng chịu lỗi cần xét **trạng thái khởi đầu** và đường dự phòng.

### 5.2. CSS media query cũng có thể làm mất nội dung khỏi tree

Ví dụ:

```css
@media (max-width: 40rem) {
  .important-sidebar {
    display: none;
  }
}
```

Trên màn hình nhỏ, phần hướng dẫn trong sidebar không chỉ “được giấu cho gọn”: nó **có thể mất khỏi trải nghiệm của công nghệ hỗ trợ** khi layout này áp dụng.

Nếu sidebar chứa thông tin cần thiết, hãy:

- Đưa thông tin quan trọng vào nội dung chính.
- Cung cấp một nút mở panel có hành vi đúng.
- Hoặc chuyển vị trí/kiểu trình bày thay vì ẩn hoàn toàn.

Không được suy luận rằng “trình đọc màn hình không nhìn thấy màn hình nên media query không ảnh hưởng”. CSS đang áp dụng vẫn có thể quyết định accessibility tree.

### 5.3. Ngoại lệ khi tính tên từ nội dung bị ẩn

Một văn bản bị `display: none` có thể vẫn tham gia **tính accessible name hoặc description** nếu được tham chiếu theo cơ chế phù hợp, ví dụ qua `aria-labelledby` hoặc `aria-describedby`. Điều đó không có nghĩa phần tử ẩn có thể được đọc như một đoạn độc lập khi duyệt tài liệu.

Vì thế hãy phân biệt:

- **Xuất hiện như một nút nội dung** trong tree.
- **Đóng góp chuỗi văn bản** cho tên/mô tả của một điều khiển khác.

Nên ưu tiên nhãn hiển thị rõ ràng, tránh dùng nội dung ẩn làm cách đặt tên phức tạp khi có thể dùng `label` thật.

## 6. `visibility: hidden`: không hiển thị, thường không được công bố

`visibility: hidden` ẩn phần tử về mặt thị giác nhưng **cách xử lý bố cục khác** `display: none`: phần tử thường vẫn chiếm không gian trong bố cục.

```html
<p class="vis-hidden">
  Thông tin này không xuất hiện khi thuộc tính CSS được áp dụng.
</p>
```

```css
.vis-hidden {
  visibility: hidden;
}
```

Trong trạng thái thông thường, nội dung được ẩn bằng `visibility: hidden` cũng không được công bố cho công nghệ hỗ trợ và không thể thao tác như thành phần đang hiện.

### 6.1. Vì sao “giữ chỗ trống” không phải “vẫn đọc được”?

Người mới học thường suy luận:

> “`display:none` xóa bố cục; `visibility:hidden` giữ khoảng trống; vậy trình đọc màn hình vẫn đọc được.”

Suy luận này **sai**. Giữ chỗ bố cục không đồng nghĩa duy trì một nút trong accessibility tree.

### 6.2. Cần nhớ ngoại lệ về `visibility` được kế thừa

Thuộc tính CSS `visibility` được kế thừa. Trong một số trường hợp, con của phần tử có `visibility:hidden` có thể có `visibility:visible`, khiến cách hiển thị và khả năng công bố phức tạp hơn một quy tắc giản lược.

Nếu mục tiêu là **ẩn hoàn toàn một khối tương tác**, `hidden` hoặc `display:none` thường diễn đạt rõ hơn việc chỉ dựa vào `visibility`.

## 7. `opacity: 0` và đưa phần tử ra ngoài màn hình: ẩn bằng mắt, chưa chắc ẩn được tương tác

Một phần tử có `opacity:0` vẫn có thể:

- Chiếm không gian bố cục.
- Có mặt trong accessibility tree.
- Nhận Tab hoặc focus theo cách thông thường nếu là điều khiển focusable.
- Nhận sự kiện chuột trong nhiều trường hợp.

Ví dụ rủi ro:

```html
<nav class="menu-invisible" aria-label="Liên kết bổ sung">
  <a href="/dang-ky">Đăng ký</a>
  <a href="/ho-tro">Hỗ trợ</a>
</nav>
```

```css
.menu-invisible {
  opacity: 0;
}
```

Người nhìn màn hình tưởng menu đóng, nhưng người dùng bàn phím có thể Tab tới **hai liên kết không nhìn thấy**.

### 7.1. `pointer-events: none` không khắc phục mọi vấn đề

Một số giao diện thêm:

```css
.menu-invisible {
  opacity: 0;
  pointer-events: none;
}
```

`pointer-events:none` tác động đến việc nhận một số thao tác con trỏ, **không tự loại phần tử khỏi accessibility tree hoặc chuỗi Tab**. Nó không phải giải pháp hoàn chỉnh cho menu đóng.

Nếu menu **không nên tương tác**, hãy dùng trạng thái ẩn thật phù hợp, hoặc `inert` cho tình huống cần giữ hình trong quá trình chuyển động, đồng thời đồng bộ việc xuất hiện và biến mất theo kế hoạch thiết kế.

### 7.2. Đưa nội dung ra ngoài viewport

Ví dụ:

```css
.offscreen {
  position: absolute;
  left: -10000px;
}
```

Nội dung có thể không thấy ở viewport nhưng vẫn có trong accessibility tree. Với **điều khiển focusable**, khi người dùng Tab tới có thể gây cuộn lạ hoặc khiến họ không biết focus đang ở đâu.

Kỹ thuật “ra ngoài màn hình” có chỗ dùng trong thiết kế nội dung dành cho công nghệ hỗ trợ, nhưng **không phù hợp để đóng các menu, dialog hoặc nút không còn dùng**.

### 7.3. `transform` và clipping cũng không tự đổi vai trò

Đưa một panel ra khỏi vùng nhìn bằng `transform: translateX(...)` hoặc cắt bằng `clip-path` có thể chỉ làm thay đổi **hình ảnh**, trong khi focus và accessibility tree vẫn có thông tin.

Khi tạo animation mở/đóng, cần kiểm soát **cả trạng thái tương tác**, không chỉ vị trí và độ trong suốt.

## 8. Nội dung `visually-hidden`: không thấy bằng mắt nhưng vẫn có ích cho công nghệ hỗ trợ

Đôi khi giao diện có một cụm chữ thừa về mặt trình bày nhưng lại cần thiết để giải thích một ký hiệu, bảng hoặc nút với người dùng công nghệ hỗ trợ.

Ví dụ bảng giá trị chỉ dùng biểu tượng để đánh dấu tình trạng:

```html
<span aria-hidden="true">✓</span>
<span class="visually-hidden">Đã hoàn tất</span>
```

Dấu `✓` là biểu tượng nhìn thấy; văn bản “Đã hoàn tất” có thể được công nghệ hỗ trợ công bố dù không chiếm không gian hiển thị đáng kể.

### 8.1. Lớp CSS thường dùng

```css
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  clip-path: inset(50%);
  white-space: nowrap;
  border: 0;
}
```

Mục tiêu của mẫu này là:

- Văn bản vẫn ở **DOM**.
- Văn bản **không xuất hiện trực quan** trong bố cục bình thường.
- Không dùng `display:none`, `visibility:hidden` hoặc `aria-hidden=true` để loại nó khỏi accessibility tree.

Không nên sao chép lớp CSS này lên mọi thứ không muốn nhìn thấy. Nó phù hợp chủ yếu với **văn bản bổ trợ**, không phải để giấu những điều khiển mà người dùng bàn phím có thể focus.

### 8.2. Ví dụ tên nút chỉ có icon

```html
<button type="button" aria-label="Đóng thông báo">
  <svg
    viewBox="0 0 24 24"
    width="20"
    height="20"
    aria-hidden="true"
    focusable="false">
    <path d="M5 5l14 14M19 5L5 19"
          stroke="currentColor"
          stroke-width="2"/>
  </svg>
</button>
```

Ở đây, nút có **accessible name** là “Đóng thông báo”; SVG chỉ là icon trang trí và bị loại khỏi công bố riêng.

Một cách khác là dùng văn bản ẩn thị giác:

```html
<button type="button">
  <svg
    viewBox="0 0 24 24"
    width="20"
    height="20"
    aria-hidden="true"
    focusable="false">
    <path d="M5 5l14 14M19 5L5 19"
          stroke="currentColor"
          stroke-width="2"/>
  </svg>
  <span class="visually-hidden">Đóng thông báo</span>
</button>
```

Tuy vậy, nút chỉ có icon có thể khó hiểu với người nhìn màn hình. Với hành động quan trọng, **chữ hiển thị rõ** thường là giải pháp dễ sử dụng hơn:

```html
<button type="button">
  <span aria-hidden="true">×</span>
  Đóng thông báo
</button>
```

### 8.3. Phân biệt visually hidden với truly hidden

| Mục đích | Kỹ thuật phù hợp |
| --- | --- |
| Bỏ qua một icon trang trí khi đọc màn hình | `aria-hidden="true"` trên icon hoặc `alt=""` cho ảnh trang trí |
| Giữ một từ mô tả cho trình đọc màn hình, không hiển thị chữ trên giao diện | Lớp `visually-hidden` |
| Đóng menu và loại các liên kết khỏi tương tác | `hidden` hoặc cơ chế ẩn thật |
| Ẩn hoàn toàn thông báo chưa phát sinh | `hidden` |
| Ngăn tương tác với nền khi modal đang mở | Cơ chế modal gốc hoặc `inert` khi có lý do thiết kế |

**Quan trọng:** một nhãn chỉ tồn tại cho trình đọc màn hình không giúp người dùng nhìn màn hình nhưng gặp khó khăn nhận biết icon. Khi nhãn là thông tin thiết yếu cho mọi người, hãy để nó **hiển thị thật**.

## 9. `aria-hidden="true"`: thay đổi công bố trợ năng, không phải kiểu hiển thị

`aria-hidden="true"` thường loại **phần tử và toàn bộ cây con** khỏi accessibility tree. Nó **không tự ẩn CSS**, không ngăn click và không tự chặn Tab.

Ví dụ phù hợp cho icon trang trí:

```html
<button type="button">
  <span aria-hidden="true">🔍</span>
  Tìm kiếm
</button>
```

Nút vẫn có tên nhìn thấy “Tìm kiếm”; biểu tượng không cần được công bố riêng.

### 9.1. Ví dụ nguy hiểm: ẩn một nút focusable khỏi tree

```html
<!-- Không nên làm thế. -->
<button type="submit" aria-hidden="true">
  Hoàn tất đăng ký
</button>
```

Nút có thể vẫn **nhìn thấy và Tab tới được**, nhưng công nghệ hỗ trợ có thể không nhận ra nó theo cách mong đợi. Người dùng bàn phím kết hợp trình đọc màn hình có nguy cơ gặp một vị trí focus không có thông tin đáng tin cậy.

Không đặt `aria-hidden="true"` lên:

- `button` có thể kích hoạt.
- `a href` có thể nhận focus.
- `input`, `select`, `textarea`.
- Một khối cha có chứa những điều khiển vẫn có thể Tab đến.

### 9.2. Ẩn cha thì con cũng bị ảnh hưởng

```html
<section aria-hidden="true">
  <h2>Thông tin đơn hàng</h2>
  <a href="/don-hang">Xem đơn hàng</a>
</section>
```

Một `aria-hidden="true"` trên cha áp dụng về mặt công bố với **cả cây con**. Không nên kỳ vọng gắn `aria-hidden="false"` lên liên kết con sẽ tự “giải phóng” nó khỏi một tổ tiên đang bị ẩn bằng ARIA.

### 9.3. `aria-hidden` không phải giải pháp đóng menu

Ví dụ sai:

```html
<nav aria-hidden="true">
  <a href="/trang-chu">Trang chủ</a>
  <a href="/san-pham">Sản phẩm</a>
</nav>
```

Nếu CSS vẫn hiển thị liên kết, chúng **vẫn hiện bằng mắt**. Nếu chúng vẫn focusable, thứ tự Tab và accessibility tree mâu thuẫn.

Khi menu đóng, cần cơ chế làm các liên kết **thực sự không tham gia tương tác**, ví dụ `hidden` trên panel; chỉ dùng `aria-hidden` cho những thành phần **đã có xử lý focus/hiển thị phù hợp** và có lý do rõ ràng.

### 9.4. Không dùng `aria-hidden` để “xóa thông báo lỗi”

Một lỗi biểu mẫu phải được người dùng hiểu để sửa. Đừng viết thông báo lỗi nhìn thấy nhưng `aria-hidden="true"`; người dùng trình đọc màn hình có thể không nghe được lỗi.

Ngược lại, nếu lỗi chưa phát sinh, dùng `hidden` để giữ thông báo khỏi tất cả người dùng cho đến khi cần.

## 10. `inert`: chặn tương tác với cả một vùng, nhưng không tự làm nó biến mất

`inert` là thuộc tính HTML giúp đánh dấu một phần của tài liệu **không được người dùng tương tác trực tiếp** trong trạng thái hiện tại. Một vùng inert thường:

- Không tham gia việc nhận focus tương tác.
- Không được tiếp cận như nội dung thông thường trong accessibility tree.
- Không phản ứng với những thao tác kích hoạt trực tiếp như một vùng đang hoạt động.
- **Vẫn có thể nhìn thấy** nếu CSS không ẩn nó.

Ví dụ:

```html
<div inert>
  <p>Thông tin đang tạm khóa tương tác.</p>
  <button type="button">Không nên kích hoạt được</button>
</div>
```

Chữ và nút có thể vẫn được vẽ, nhưng vùng được đánh dấu inert.

### 10.1. Khi nào dùng `inert`?

- Một phần giao diện tạm thời **không nên tương tác**, trong khi trạng thái hiển thị có lý do cần giữ.
- Nội dung phía sau một chế độ tương tác ngăn thao tác nền, khi không dùng được cơ chế modal gốc.
- Các panel trong quá trình chuyển trạng thái phức tạp mà vẫn phải điều phối focus đúng.

Với hộp thoại modal, hãy **ưu tiên `dialog.showModal()`** khi phù hợp: trình duyệt tự có cơ chế làm nền inert theo mô hình modal, giảm nhu cầu tự gắn `inert` cho từng vùng.

### 10.2. `inert` không thay `hidden`

Nếu bạn muốn người dùng **không nhìn thấy và cũng không tương tác** với một panel đã đóng, `hidden` thường thể hiện ý định trực tiếp hơn.

`inert` phù hợp khi nội dung **có thể vẫn hiện** nhưng không được tương tác, ví dụ một vùng nền bị ngăn thao tác. Nhưng khi người dùng nhìn thấy một nút trông bình thường mà không thể dùng, họ có thể bối rối. Cần giao diện giải thích trạng thái hoặc hiệu ứng phù hợp, không lạm dụng inert.

### 10.3. `inert` không phải cơ chế bảo mật

Không coi `inert` là cách bảo vệ một thao tác trên máy chủ. Người dùng có thể sửa DOM hoặc gửi HTTP request trực tiếp. Quyền truy cập và kiểm tra nghiệp vụ vẫn do máy chủ thực thi.

Tương tự, việc đặt `inert` lên một vùng form không biến dữ liệu phía client thành đáng tin cậy.

### 10.4. Không dùng kết hợp mâu thuẫn

Tránh đặt `aria-hidden="true"` trên một vùng chứa focus còn hoạt động trong khi chỉ dùng CSS để làm mờ. Nếu dùng `inert` cho một vùng, cần chắc chắn **không có điểm focus đang bị bỏ lại trong vùng đó** khi thay trạng thái; việc quản lý focus vẫn là trách nhiệm quan trọng của thiết kế.

## 11. Các phần tử tương tác gốc và trạng thái ẩn của chúng

HTML có những phần tử tự quản lý việc hiển thị nội dung theo trạng thái. Đừng thay chúng bằng CSS thuần nếu hành vi gốc phù hợp.

### 11.1. `details`: phần tóm tắt vẫn có thể đọc, phần nội dung đóng thì không

```html
<details>
  <summary>Hướng dẫn nộp bài</summary>
  <p>
    Đặt tên tệp rõ ràng và kiểm tra định dạng
    trước khi gửi.
  </p>
  <a href="/huong-dan">Đọc hướng dẫn đầy đủ</a>
</details>
```

Khi `details` đóng, phần `summary` được trình bày để người dùng mở. Nội dung còn lại thường không được vẽ và không xuất hiện như nội dung có thể đọc bình thường trong accessibility tree; liên kết bên trong cũng không nằm trong chuỗi Tab cho tới khi mở.

Khi mở:

```html
<details open>
  <summary>Hướng dẫn nộp bài</summary>
  <p>Kiểm tra định dạng tệp và thông tin đã điền.</p>
</details>
```

Nội dung phía trong có thể được đọc và các điều khiển được tương tác theo trạng thái.

**Điểm quan trọng:** không cần gắn `aria-hidden` riêng lên nội dung trong `details` chỉ để lặp lại trạng thái đóng/mở đã do HTML quản lý. Các trạng thái song song dễ bị lệch nhau.

### 11.2. `dialog`: đóng, không modal và modal

```html
<dialog id="help-dialog" aria-labelledby="help-dialog-title">
  <h2 id="help-dialog-title">Trợ giúp</h2>
  <p>Vui lòng kiểm tra thông tin trước khi xác nhận.</p>
  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>
```

Một dialog **chưa mở** không được trình bày như hộp thoại đang hoạt động. Khi gọi:

```js
const dialog = document.querySelector("#help-dialog");

if (dialog && typeof dialog.showModal === "function") {
  dialog.showModal();
}
```

trình duyệt mở hộp thoại modal, quản lý những phần quan trọng của hành vi focus và làm nền trang không thể tương tác theo cơ chế modal. Nhưng vẫn cần kiểm tra tên, điểm focus ban đầu, nút đóng, nội dung dài và việc trả focus khi đóng.

**Không nhầm:** viết `<dialog open>` tạo trạng thái mở **không modal**; nó không tự tương đương `showModal()`.

### 11.3. Popover: trạng thái ẩn/hiện từ hành vi HTML

```html
<button type="button" popovertarget="quick-help">
  Xem mẹo nhanh
</button>

<div id="quick-help" popover="auto">
  <p>Dùng email còn hoạt động để nhận thông báo.</p>
</div>
```

Khi popover ở trạng thái đóng, nội dung không được hiển thị như một vùng nổi đang hoạt động. Trình duyệt quản lý việc mở/đóng trong môi trường hỗ trợ.

Với tính năng này:

- Đừng chỉ thêm `opacity:0` rồi coi là popover đã đóng.
- Đừng gắn `aria-hidden` tùy ý lên popover đang được mở.
- Kiểm tra nút khai báo `popovertarget` có hoạt động trong trình duyệt mục tiêu.
- Nếu hướng dẫn là **thiết yếu**, hãy có nội dung hoặc liên kết nền tảng độc lập.

### 11.4. Không biết tính năng có được hỗ trợ thì sao?

Một phần tử hoặc thuộc tính có mặt trong DOM **không bảo đảm** trình duyệt triển khai hành vi. Với tính năng chưa có trên môi trường mục tiêu, có thể dùng một trang hướng dẫn bằng liên kết `a href` thật hoặc nội dung HTML sẵn có.

Đừng để một nút bật popover không hoạt động là **đường duy nhất** dẫn tới thông tin quan trọng.

## 12. Nội dung trang trí, icon, ảnh và tên truy cập

Không phải thứ gì nhìn thấy cũng cần trở thành một thông báo riêng của trình đọc màn hình.

### 12.1. Ảnh trang trí

```html
<p>
  <img src="/images/star.svg" alt="">
  Nội dung nổi bật trong tuần.
</p>
```

Nếu hình ngôi sao chỉ trang trí và văn bản đã cung cấp toàn bộ ý nghĩa, `alt=""` là phù hợp. Trình đọc màn hình thường không công bố riêng ảnh trang trí.

Nếu ảnh **chứa thông tin**, ví dụ biểu đồ số liệu quan trọng, cần văn bản thay thế có ý nghĩa và nội dung giải thích khi phù hợp. Không dùng `alt=""` cho ảnh mang thông tin chỉ để làm màn hình đọc “gọn” hơn.

### 12.2. SVG hoặc icon trong nút có chữ

```html
<button type="submit">
  <svg viewBox="0 0 24 24" width="20" height="20"
       aria-hidden="true" focusable="false">
    <path d="M4 12h16M14 6l6 6-6 6"
          stroke="currentColor" stroke-width="2"/>
  </svg>
  Gửi biểu mẫu
</button>
```

`aria-hidden="true"` được đặt lên **icon trang trí**, không đặt lên toàn bộ nút. Nút vẫn có tên “Gửi biểu mẫu” từ chữ nhìn thấy.

### 12.3. Ký tự biểu tượng trong đoạn văn

Một dấu `✓` hoặc emoji có thể được công nghệ hỗ trợ công bố theo tên ký tự hoặc theo thiết bị, đôi khi tạo thông tin lặp.

Ví dụ:

```html
<p>
  <span aria-hidden="true">✓</span>
  <strong>Đã hoàn tất</strong>
</p>
```

Thông tin trạng thái nằm ở **chữ thật**; biểu tượng chỉ bổ sung. Không nên tạo trạng thái chỉ bằng dấu tick xanh mà không có lời mô tả.

### 12.4. `role="presentation"` không giống `aria-hidden`

`role="presentation"` hoặc `role="none"` có thể loại ý nghĩa cấu trúc của một phần tử trong những ngữ cảnh thích hợp, nhưng **không tự ẩn toàn bộ văn bản con khỏi accessibility tree**.

Ví dụ:

```html
<ul role="presentation">
  <li>Thông tin A</li>
  <li>Thông tin B</li>
</ul>
```

Cách này có thể làm mất ngữ nghĩa danh sách mà không làm văn bản “Thông tin A/B” biến mất hoàn toàn. Đừng dùng `role="presentation"` như cách thay `hidden` hoặc `aria-hidden`, và đừng bỏ ngữ nghĩa danh sách thật nếu không có lý do.

## 13. Biểu mẫu: nhãn và thông báo lỗi phải được công bố đúng

Một trường có thể **nhìn thấy ô nhập** nhưng công nghệ hỗ trợ không biết nó để làm gì nếu thiếu nhãn.

### 13.1. Nhãn hiển thị thường là phương án tốt nhất

```html
<label for="email">Email liên hệ</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  required>
```

`label` vừa tạo tên cho điều khiển vừa hiển thị chữ mà mọi người dùng đều có thể tham khảo. Không nên thay hoàn toàn bằng `placeholder` vì nó có thể biến mất khi nhập và không phải nhãn ổn định.

### 13.2. Một nhãn bị ẩn khác nhãn chỉ ẩn bằng mắt

Ví dụ chỉ ẩn thị giác khi thiết kế có lý do thực sự:

```html
<label class="visually-hidden" for="search-query">
  Tìm bài học
</label>

<input
  id="search-query"
  name="q"
  type="search"
  placeholder="Nhập từ khóa">
```

Nhãn vẫn là một phần của cấu trúc được công nghệ hỗ trợ sử dụng. Tuy vậy, **người nhìn màn hình cũng cần biết mục đích trường**; chỉ để placeholder đôi khi chưa đủ. Nếu có không gian, nên hiển thị nhãn rõ thay vì ẩn thị giác.

Đừng đổi thành:

```html
<!-- Rủi ro: không phải cách đặt tên hiển thị rõ cho mọi người. -->
<label style="display: none" for="search-query-2">
  Tìm bài học
</label>
<input id="search-query-2" type="search">
```

Một số cơ chế tính tên có thể sử dụng văn bản của nhãn được tham chiếu dù bị ẩn, nhưng cách này **không tạo nhãn nhìn thấy** và dễ dẫn đến suy luận sai rằng “bất kỳ chữ ẩn nào cũng luôn được đọc”. Ưu tiên `label` nhìn thấy hoặc lớp visually-hidden đúng chủ đích khi có lý do bố cục.

### 13.3. Thông báo lỗi bị `aria-hidden` là lỗi nghiêm trọng

Không nên:

```html
<input
  id="contact"
  name="contact"
  type="email"
  aria-invalid="true">
<p aria-hidden="true">
  Địa chỉ email không hợp lệ.
</p>
```

Người dùng nhìn thấy câu lỗi, nhưng công nghệ hỗ trợ có thể không được nhận thông tin đó như nội dung độc lập.

Cách rõ hơn:

```html
<label for="contact-email">Email liên hệ</label>
<input
  id="contact-email"
  name="email"
  type="email"
  value="sai-dinh-dang"
  aria-invalid="true"
  aria-describedby="email-error">

<p id="email-error">
  Email chưa đúng định dạng. Ví dụ: an@example.org.
</p>
```

**Đây là trạng thái sau khi lỗi đã được xác định.** Khi người dùng sửa đúng, giao diện phải cập nhật lỗi và `aria-invalid` phù hợp.

### 13.4. Thông báo lỗi chưa phát sinh có thể dùng `hidden`

```html
<label for="code">Mã khóa học</label>
<input id="code" name="code" type="text">

<p id="code-error" hidden>
  Mã khóa học chưa được nhận diện.
</p>
```

Lúc đầu lỗi chưa xảy ra nên đoạn thông báo bị ẩn. Khi máy chủ trả về HTML có lỗi hoặc script xác định được lỗi, bỏ `hidden` và liên kết mô tả vào trường:

```js
const input = document.querySelector("#code");
const error = document.querySelector("#code-error");

if (input && error) {
  error.hidden = false;
  input.setAttribute("aria-invalid", "true");
  input.setAttribute("aria-describedby", "code-error");
}
```

Cần cập nhật những thuộc tính này **khi có lỗi thực**, không gắn `aria-invalid=true` cho mọi trường từ khi tải trang.

## 14. Live region: nội dung đang ẩn có được công bố khi cập nhật không?

Một thông báo cập nhật động có thể cần được công nghệ hỗ trợ chú ý, ví dụ “Đã lưu bản nháp”.

### 14.1. Một vùng trạng thái nhìn thấy

```html
<p id="save-status" role="status">
  Chưa lưu thay đổi.
</p>
```

```js
const status = document.querySelector("#save-status");

if (status) {
  status.textContent = "Đã lưu bản nháp.";
}
```

`role="status"` là một cách cung cấp vùng thông báo trạng thái. Thông báo cần được cập nhật **sau khi thao tác thực sự thành công**; không được báo “Đã lưu” chỉ vì người dùng nhấn nút.

### 14.2. Đừng đặt live region ở vùng `display:none` rồi mong được đọc

```html
<!-- Không nên trông chờ vùng này được công bố khi vẫn ẩn hoàn toàn. -->
<p id="hidden-status" role="status" hidden></p>
```

Nếu vùng vẫn `hidden`, nó thường không được công bố như live region đang hoạt động. Thêm văn bản vào đó **không bảo đảm** trình đọc màn hình thông báo.

Nếu cần một vùng chỉ dành cho công nghệ hỗ trợ, có thể dùng lớp `visually-hidden` thay vì `hidden`:

```html
<p id="screenreader-status"
   class="visually-hidden"
   role="status"></p>
```

Đoạn văn vẫn có mặt trong accessibility tree. Khi thay `textContent` sau khi vùng đã có trong DOM, thông báo có khả năng được công bố theo cơ chế live region. Hành vi thật vẫn tùy công nghệ hỗ trợ và thời điểm cập nhật.

### 14.3. Khi nào nên để thông báo nhìn thấy?

Thông báo như “Không thể hoàn tất vì email đã được dùng” là thông tin **có ích cho mọi người**, không nên chỉ đưa vào một đoạn visually-hidden. Hãy hiển thị lỗi bằng chữ, gắn với trường, và chỉ bổ sung thông báo động khi cần.

**Một live region không chữa được lỗi nội dung thiếu hoặc sai ngữ nghĩa.** Đừng dùng vùng thông báo để che việc form mất giá trị hoặc nút không thể thao tác.

## 15. Skip link: trường hợp cần ẩn thị giác nhưng hiện khi nhận focus

**Skip link** giúp người dùng bàn phím bỏ qua khối điều hướng lặp và tới nội dung chính.

Nếu link bị `display:none`, người dùng không thể Tab đến nó. Nếu bị `opacity:0` mãi, họ có thể focus tới nhưng không biết link ở đâu. Cách phù hợp là **ẩn về mặt thị giác khi chưa focus, rồi hiện rõ khi focus**.

```html
<a class="skip-link" href="#main-content">
  Bỏ qua điều hướng, đến nội dung chính
</a>

<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/bai-hoc">Bài học</a>
    <a href="/ho-tro">Hỗ trợ</a>
  </nav>
</header>

<main id="main-content" tabindex="-1">
  <h1>Kiến thức HTML</h1>
  <p>Nội dung bài học bắt đầu tại đây.</p>
</main>
```

```css
.skip-link {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.skip-link:focus,
.skip-link:focus-visible {
  position: fixed;
  z-index: 1000;
  top: 0.5rem;
  left: 0.5rem;
  width: auto;
  height: auto;
  margin: 0;
  padding: 0.75rem 1rem;
  overflow: visible;
  clip-path: none;
  background: white;
  color: black;
  border: 2px solid black;
  outline: 3px solid #064fc4;
  outline-offset: 2px;
}

main:focus {
  outline: 3px solid #064fc4;
  outline-offset: 3px;
}
```

Trong thiết kế này:

1. Link còn ở DOM và không bị loại khỏi accessibility tree.
2. Nó có thể nhận Tab như một liên kết bình thường.
3. Khi focus, link **hiện rõ** để người dùng nhìn thấy.
4. `href` trỏ tới `id` thật.
5. `main tabindex="-1"` có thể nhận focus theo chương trình/điều hướng nhưng không bị thêm như một điểm Tab thông thường.
6. Trình duyệt có thể xử lý việc di chuyển focus khi điều hướng fragment theo hành vi riêng; cần kiểm tra cả **cuộn** và **focus**, không coi chúng đồng nhất tuyệt đối.

### 15.1. Lỗi thường gặp với skip link

Không nên:

```css
.skip-link {
  display: none;
}

.skip-link:focus {
  display: block;
}
```

Link đang `display:none` không có đường Tab thông thường để **nhận focus**, nên quy tắc `:focus` khó có cơ hội kích hoạt như người viết mong đợi.

### 15.2. Vì sao không áp dụng mẫu này cho mọi điều khiển?

Skip link là **một ngoại lệ có mục tiêu rõ ràng**: người dùng bàn phím có thể đến và thấy nó khi cần.

Một menu đóng gồm 20 liên kết không nên được ẩn bằng cùng kỹ thuật nếu các liên kết vẫn có thể Tab đến trong trạng thái đóng. Điều đó gây một chuỗi điểm focus không nhìn thấy. Với menu đóng, hãy sử dụng **trạng thái ẩn thực sự**.

## 16. Menu đóng/mở: đồng bộ hiển thị, focus và trạng thái truy cập

Một menu là tình huống dễ phát sinh bất đồng giữa giao diện và cây khả năng tiếp cận.

### 16.1. Một mẫu HTML an toàn về trạng thái đóng

```html
<nav aria-label="Điều hướng phụ">
  <button
    id="menu-toggle"
    type="button"
    aria-controls="menu-panel"
    aria-expanded="false">
    Mở menu phụ
  </button>

  <div id="menu-panel" hidden>
    <a href="/thong-tin">Thông tin</a>
    <a href="/tai-lieu">Tài liệu</a>
  </div>
</nav>
```

Ở trạng thái ban đầu:

- Nút có thể dùng bằng bàn phím.
- `aria-expanded="false"` diễn đạt trạng thái thu gọn.
- Panel có `hidden` nên liên kết bên trong không tạo các điểm Tab vô hình.
- `aria-controls` tham chiếu tới panel có `id="menu-panel"`.

Nhưng **đoạn HTML này chưa có hành vi mở** nếu không có JavaScript. Nếu không có đường dự phòng, người dùng sẽ bị chặn khi script lỗi.

### 16.2. Cách tốt hơn: nội dung có sẵn trước, JavaScript thêm khả năng thu gọn

HTML nền tảng:

```html
<nav aria-label="Liên kết học tập">
  <h2>Liên kết học tập</h2>

  <button
    id="toggle-links"
    type="button"
    aria-controls="learning-links"
    aria-expanded="true"
    hidden>
    Ẩn liên kết
  </button>

  <div id="learning-links">
    <a href="/html">HTML</a>
    <a href="/css">CSS</a>
    <a href="/a11y">Khả năng tiếp cận</a>
  </div>
</nav>
```

JavaScript:

```js
const toggle = document.querySelector("#toggle-links");
const panel = document.querySelector("#learning-links");

if (toggle && panel) {
  toggle.addEventListener("click", () => {
    const willOpen = panel.hidden;

    panel.hidden = !willOpen;
    toggle.setAttribute("aria-expanded", String(willOpen));
    toggle.textContent = willOpen ? "Ẩn liên kết" : "Hiện liên kết";
  });

  toggle.hidden = false;
}
```

Đây là **progressive enhancement**:

1. Khi JavaScript không chạy, nút thu gọn vẫn `hidden` còn các liên kết **hiển thị và hoạt động**.
2. Khi JavaScript chạy, nút được bật, người dùng có thể ẩn/hiện panel.
3. `panel.hidden` và `aria-expanded` luôn được đổi trong cùng handler.
4. Nếu panel đóng, các liên kết không còn nằm trong thứ tự Tab theo cơ chế `hidden`.
5. Nút ở bên ngoài panel, không bị tự ẩn khi panel đóng.

### 16.3. Vì sao không chỉ đổi `aria-expanded`?

`aria-expanded="false"` **không tự ẩn** nội dung. Nó chỉ công bố trạng thái cho công nghệ hỗ trợ. Nếu panel vẫn hiển thị và các liên kết vẫn có thể focus, người dùng sẽ gặp sự mâu thuẫn “đã thu gọn nhưng vẫn có liên kết”.

Ngược lại, chỉ đổi CSS `opacity:0` mà không xử lý focus cũng chưa đủ.

## 17. Hộp thoại, nền inert và trạng thái focus

Một hộp thoại modal thực sự cần phân biệt:

- **Dialog đang hiện và có thể tương tác**.
- **Nền trang đang bị ngăn tương tác**.
- **Nút mở và nút đóng**.
- **Đường dự phòng nếu tính năng modal không hoạt động**.

### 17.1. Mẫu modal cơ bản có đường fallback

```html
<p>
  <a href="/chinh-sach">Đọc chính sách trên trang riêng</a>.
</p>

<button id="open-policy" type="button" hidden>
  Xem tóm tắt trong hộp thoại
</button>

<dialog id="policy-dialog" aria-labelledby="policy-title">
  <h2 id="policy-title">Tóm tắt chính sách</h2>
  <p>
    Thông tin được sử dụng để xử lý đăng ký.
    Hãy đọc toàn văn trước khi cung cấp dữ liệu.
  </p>
  <p><a href="/chinh-sach">Đọc bản đầy đủ</a></p>

  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>
```

```js
const openPolicy = document.querySelector("#open-policy");
const policyDialog = document.querySelector("#policy-dialog");

if (
  openPolicy &&
  policyDialog &&
  typeof policyDialog.showModal === "function" &&
  typeof policyDialog.close === "function"
) {
  openPolicy.addEventListener("click", () => {
    if (!policyDialog.open) {
      policyDialog.showModal();
    }
  });

  openPolicy.hidden = false;
}
```

Nội dung **cốt lõi** có đường đọc bằng liên kết HTML, không phụ thuộc việc mở dialog. Nút dialog là lớp tiện ích bổ sung, chỉ hiện khi API phù hợp.

### 17.2. Đừng gắn `aria-hidden="true"` thủ công lên toàn bộ `body`

Một lỗi dễ xảy ra là muốn “ẩn nền khỏi trình đọc màn hình” rồi viết:

```js
document.body.setAttribute("aria-hidden", "true");
```

Đó là một thay đổi cực rộng: dialog cũng có thể nằm **bên trong body**, và bạn có nguy cơ ẩn chính hộp thoại khỏi accessibility tree. Ngoài ra, việc xóa thuộc tính khi đóng phải được quản lý chính xác; lỗi nhỏ có thể khiến trang không còn nội dung truy cập được.

**Ưu tiên cơ chế modal gốc** của `showModal()` thay vì tự ẩn toàn bộ trang bằng ARIA. Nếu buộc phải xây một thành phần phức tạp theo cách riêng, cần thiết kế/kiểm thử focus, inert background, tên và trạng thái như một hệ thống hoàn chỉnh.

### 17.3. Focus trong nền còn “mờ” có phải đã inert?

Không. Làm tối nền bằng CSS:

```css
.page-content {
  filter: brightness(0.6);
}
```

không tự làm nền mất khả năng tương tác. Trình duyệt chỉ nhận biết modal nếu bạn dùng cơ chế đúng hoặc tự quản lý hành vi đầy đủ; **hiệu ứng mờ không phải trạng thái trợ năng**.

## 18. `hidden="until-found"`: một trạng thái đặc biệt cần cẩn trọng

HTML có chế độ `hidden="until-found"` trong những trình duyệt triển khai phù hợp. Nó được thiết kế để nội dung có thể **được tìm thấy** thông qua chức năng tìm trong trang hoặc điều hướng đến fragment, trong khi ban đầu chưa được trình bày như nội dung mở.

Ví dụ:

```html
<h2 id="appendix-heading">Phụ lục</h2>

<section hidden="until-found" id="appendix">
  <h3>Ghi chú kỹ thuật</h3>
  <p>
    Nội dung có thể được trình duyệt làm hiện khi người dùng
    tìm kiếm hoặc điều hướng tới mục phù hợp.
  </p>
</section>
```

### 18.1. Khác với `hidden` thông thường

- `hidden` thông thường yêu cầu nội dung không được trình bày.
- `hidden="until-found"` tạo một **trạng thái có thể được khám phá qua cơ chế tìm/điều hướng của trình duyệt**, với quy tắc xử lý đặc biệt.
- Chế độ này có thể dựa trên `content-visibility` và vẫn ảnh hưởng bố cục khác `display:none`.
- Mức hỗ trợ và hành vi accessibility tree cần kiểm tra trên trình duyệt thực tế.

**Không nên coi `hidden="until-found"` là kỹ thuật mặc định để tạo nhãn “chỉ trình đọc màn hình”**. Nó phục vụ mục đích khác với lớp `visually-hidden`.

### 18.2. Không dùng CSS làm tính năng mất tác dụng

Một phần tử được đặt `display:none` trong stylesheet có thể ngăn cơ chế tìm/làm hiện mong đợi của `hidden="until-found"`. Nếu thiết kế dựa vào chế độ này, cần thử:

1. Tìm từ khóa trong trang.
2. Truy cập URL có fragment `#appendix`.
3. Quan sát nội dung có được làm hiện không.
4. Kiểm tra focus và khả năng đọc sau khi hiện.
5. Thử trình duyệt không hỗ trợ.

Khi nội dung là thiết yếu, vẫn nên có heading, liên kết và đường đọc trực tiếp mà người dùng có thể hiểu; không phụ thuộc tuyệt đối vào cơ chế đặc biệt chưa được xác minh.

## 19. Các trường hợp DOM còn, accessibility tree lại không nhất quán như bạn tưởng

Một số kỹ thuật hoặc trạng thái đặc thù có thể gây hiểu nhầm ngay cả khi bạn đã nhớ bảng ở mục 3.

### 19.1. `template` không phải nội dung hiển thị sẵn

```html
<template id="help-template">
  <section>
    <h2>Hướng dẫn</h2>
    <p>Phần này sẽ được chèn vào tài liệu khi cần.</p>
  </section>
</template>
```

Nội dung trong `template` không được hiển thị và không được công bố như nội dung đang có trên trang. Nó dùng để lưu cấu trúc có thể được script tạo bản sao/chèn vào DOM sống.

Nếu đây là **nguồn duy nhất** của một hướng dẫn thiết yếu và script lỗi, người dùng sẽ không đọc được hướng dẫn. Hãy giữ bản nội dung cốt lõi trong HTML thường.

### 19.2. `content-visibility: hidden` khác `visibility: hidden`

CSS `content-visibility` phục vụ điều khiển xử lý/render một cây con theo cơ chế riêng, không giống hoàn toàn thuộc tính `visibility`. Với `content-visibility: hidden`, nội dung bên trong có thể không được hiển thị và không được công bố như nội dung khả dụng bình thường, trong khi **hộp của phần tử chính** có thể vẫn tồn tại.

Đừng dùng tên gần giống nhau để suy rằng hai thuộc tính có cùng tác dụng. Nếu chọn `content-visibility` để tối ưu trang dài hoặc tạo trạng thái ẩn đặc biệt, hãy kiểm tra accessibility tree và hành vi tìm trong trang.

### 19.3. `display: contents` cũng không đơn giản

`display: contents` bỏ hộp layout của phần tử nhưng cho phép nội dung con tham gia bố cục theo cách khác. Nó **không phải** một cách ẩn nội dung như `display:none`. Trong một số kết hợp phần tử và trình duyệt, ngữ nghĩa có thể bị ảnh hưởng; không nên tự xem nó như công cụ sửa lỗi accessibility tree.

### 19.4. Pseudo-element CSS không thay văn bản quan trọng

```css
.required-field::after {
  content: " (bắt buộc)";
}
```

Nội dung được tạo từ CSS có thể được công nghệ hỗ trợ xử lý khác nhau tùy môi trường. Nếu chữ “bắt buộc” là thông tin cần hiểu để hoàn tất form, hãy ghi nó bằng **văn bản HTML thật**.

```html
<label for="name">Họ tên (bắt buộc)</label>
<input id="name" name="name" required>
```

CSS có thể bổ sung dấu sao hoặc biểu tượng, không nên là nguồn thông tin duy nhất.

## 20. Ví dụ trang hoàn chỉnh: thông tin rõ ràng, panel dùng được, icon trang trí không bị đọc lặp

Trang dưới mô phỏng một trung tâm trợ giúp nhỏ. Nó sử dụng:

- Một **skip link** ẩn thị giác nhưng hiện khi focus.
- `details` để mở câu hỏi thường gặp.
- Một panel liên kết mặc định **hiện khi JavaScript không chạy**.
- Nút nâng cao chỉ xuất hiện khi đã gắn hành vi.
- Icon trang trí có `aria-hidden="true"`.
- Một đoạn trạng thái hiển thị bằng chữ.
- Liên kết thật tới trang hỗ trợ.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trung tâm trợ giúp | WEB_HTML</title>

  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 52rem;
      margin: 0 auto;
      padding: 1rem;
    }

    .visually-hidden {
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      clip-path: inset(50%);
      white-space: nowrap;
      border: 0;
    }

    .skip-link {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
    }

    .skip-link:focus {
      position: fixed;
      inset: 0.5rem auto auto 0.5rem;
      width: auto;
      height: auto;
      clip-path: none;
      overflow: visible;
      z-index: 100;
      padding: 0.75rem;
      background: white;
      color: black;
      border: 2px solid black;
    }

    :focus-visible {
      outline: 3px solid #064fc4;
      outline-offset: 3px;
    }

    #useful-links:not([hidden]) {
      display: grid;
      gap: 0.5rem;
      padding: 0.75rem;
      border: 1px solid #999;
    }

    details {
      margin-block: 1rem;
      border: 1px solid #999;
      padding: 0.75rem;
    }
  </style>
</head>

<body>
  <a class="skip-link" href="#main">
    Bỏ qua điều hướng, đến nội dung chính
  </a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main id="main" tabindex="-1">
    <h1>Trung tâm trợ giúp</h1>

    <p>
      Bạn có thể đọc hướng dẫn ngay trên trang hoặc
      mở trang hỗ trợ để tìm thêm thông tin.
    </p>

    <section aria-labelledby="faq-title">
      <h2 id="faq-title">Câu hỏi thường gặp</h2>

      <details>
        <summary>Làm gì khi không nhận được xác nhận?</summary>
        <p>
          Kiểm tra địa chỉ email, hộp thư rác,
          hoặc liên hệ trung tâm hỗ trợ.
        </p>
      </details>
    </section>

    <section aria-labelledby="links-title">
      <h2 id="links-title">Liên kết hữu ích</h2>

      <button
        id="links-toggle"
        type="button"
        aria-controls="useful-links"
        aria-expanded="true"
        hidden>
        Ẩn liên kết
      </button>

      <div id="useful-links">
        <a href="/huong-dan">Hướng dẫn chi tiết</a>
        <a href="/faq">Danh sách câu hỏi thường gặp</a>
        <a href="/lien-he">Liên hệ hỗ trợ</a>
      </div>
    </section>

    <section aria-labelledby="state-title">
      <h2 id="state-title">Thông tin hiện tại</h2>

      <p>
        <span aria-hidden="true">✓</span>
        <strong>Nội dung trợ giúp có sẵn.</strong>
      </p>
    </section>
  </main>

  <script>
    const toggle = document.querySelector("#links-toggle");
    const panel = document.querySelector("#useful-links");

    if (toggle && panel) {
      toggle.addEventListener("click", () => {
        const nextOpen = panel.hidden;

        panel.hidden = !nextOpen;
        toggle.setAttribute(
          "aria-expanded",
          String(nextOpen)
        );
        toggle.textContent = nextOpen
          ? "Ẩn liên kết"
          : "Hiện liên kết";
      });

      toggle.hidden = false;
    }
  </script>
</body>
</html>
```

### 20.1. Vì sao không có điểm Tab vô hình khi panel đóng?

Khi người dùng nhấn “Ẩn liên kết”, script đặt `panel.hidden = true`. Các liên kết trong panel thường không còn tham gia chuỗi Tab. Khi mở lại, chúng trở lại theo thứ tự DOM.

Nếu thay bằng `opacity:0`, người dùng có thể vẫn Tab vào những liên kết không nhìn thấy.

### 20.2. Vì sao `aria-expanded` phải đi cùng `hidden`?

Nút điều khiển được công bố là **đang mở** hoặc **đang đóng**. Panel thực sự thay đổi trạng thái hiển thị và khả năng tương tác. Nếu chỉ đổi một vế, giao diện và accessibility tree sẽ mâu thuẫn.

### 20.3. Điều gì xảy ra nếu JavaScript tải lỗi?

Nút tăng cường vẫn `hidden`, nhưng panel `#useful-links` **được hiển thị ngay từ HTML**. Người dùng vẫn đọc và mở các liên kết.

### 20.4. Điều gì xảy ra nếu CSS tải lỗi?

Nội dung, heading, liên kết và `details` vẫn có cấu trúc cơ bản. Skip link có thể hiển thị ngay thay vì được giấu rồi hiện khi focus; điều đó thường **tốt hơn việc mất hoàn toàn đường bỏ qua điều hướng**.

### 20.5. Giới hạn của ví dụ

Các đường dẫn `/huong-dan`, `/faq` và `/lien-he` là URL minh họa, cần được website thật triển khai. Đoạn script chỉ điều khiển panel đơn giản; ứng dụng lớn có thể cần chính sách focus bổ sung nếu các bước chuyển động, thay trang hoặc tháo DOM diễn ra trong lúc người dùng đang thao tác.

Ví dụ này không triển khai bộ định tuyến, API hoặc quy trình xác thực; nó chỉ minh họa **nhất quán giữa hiển thị, accessibility tree và bàn phím**.

## 21. Phương pháp kiểm tra bằng DevTools và bàn phím

### 21.1. Kiểm tra DOM chưa đủ

Mở DevTools → **Elements**, kiểm tra:

- Phần tử có `hidden` không?
- CSS đang áp dụng `display:none`, `visibility:hidden` hay `opacity:0`?
- Có `aria-hidden` hoặc `inert` không?
- Có điều khiển con nhận focus không?
- Trạng thái `aria-expanded` có khớp với panel đang hiện không?
- Với dialog/popover, phần tử có đang mở theo cơ chế trình duyệt không?

Nhưng chưa dừng ở đó. Phải chuyển sang **Accessibility panel/tree** và kiểm tra role, name, state cũng như sự có mặt/vắng mặt của nội dung.

### 21.2. Thử nhanh bằng Console

Đoạn minh họa cho một panel:

```js
const panel = document.querySelector("#useful-links");

if (panel) {
  const style = getComputedStyle(panel);

  console.log({
    inDOM: true,
    hidden: panel.hidden,
    ariaHidden: panel.getAttribute("aria-hidden"),
    inert: panel.inert,
    display: style.display,
    visibility: style.visibility,
    opacity: style.opacity
  });
}
```

Kết quả giúp hiểu **HTML và CSS đang nói gì**, nhưng nó **không phải truy vấn đầy đủ accessibility tree**. Một phần tử có `opacity:0` sẽ báo opacity bằng 0 nhưng không vì thế mà được loại khỏi tree.

### 21.3. Kiểm tra focus

```js
console.log("Phần tử đang focus:", document.activeElement);
```

Khi panel đóng, dùng Tab đi qua trang. Nếu focus chuyển vào một liên kết không nhìn thấy, rất có thể cách ẩn chưa xử lý **khả năng tương tác**.

Có thể kiểm tra sự kiện focus theo cách không làm thay đổi trang:

```js
document.addEventListener("focusin", (event) => {
  console.log("Focus vào:", event.target);
});
```

Đây là mã hỗ trợ kiểm thử trong Console, không phải script nên bật vĩnh viễn trên mọi trang.

### 21.4. Kiểm tra accessibility tree

Trong DevTools của trình duyệt có hỗ trợ, chọn phần tử và xem:

1. Vai trò (*role*) có đúng, ví dụ button, link, heading, dialog?
2. Tên (*accessible name*) có nói rõ chức năng?
3. Có thông báo bị ẩn nhầm vì `aria-hidden`?
4. Nội dung thu gọn có còn được công bố khi không nên?
5. Nút bị ẩn thị giác có vẫn xuất hiện trong tree?
6. Trạng thái expanded/collapsed có cập nhật?
7. Có thành phần focusable đang tồn tại trong vùng bị loại khỏi tree không?

Khi tính năng thiết yếu, **thử bằng trình đọc màn hình thật** trong tổ hợp trình duyệt được hỗ trợ. Accessibility panel rất hữu ích nhưng không thay thế toàn bộ trải nghiệm công nghệ hỗ trợ.

### 21.5. Kịch bản bàn phím tối thiểu

1. Tải lại trang và **không chạm chuột**.
2. Nhấn Tab từ đầu; ghi thứ tự focus.
3. Mở và đóng panel bằng Enter/Space theo hành vi phần tử.
4. Kiểm tra nút mở/đóng có trạng thái đúng.
5. Khi panel đóng, xác minh Tab **không vào các liên kết con**.
6. Khi panel mở, xác minh các liên kết có thể được Tab đến và kích hoạt.
7. Thử Shift+Tab để quay lại.
8. Với skip link, xác minh nó hiện khi focus và đưa người dùng tới vùng chính.
9. Với dialog modal, kiểm tra điểm focus và cách rời hộp thoại.
10. Lặp lại khi CSS/JavaScript bị tắt nếu kiến trúc sản phẩm hỗ trợ.

### 21.6. Kiểm tra trên di động và khi phóng to

Ở viewport hẹp hoặc zoom lớn, một menu có thể bị che ngoài vùng nhìn nhưng các điều khiển bên trong vẫn focusable. Hãy kiểm tra:

- Nút đóng có nằm trong vùng nhìn hay có thể cuộn tới không?
- Các liên kết có bị CSS cắt và mất chữ không?
- Có lớp phủ vô hình che các điều khiển khác không?
- Có thông tin chỉ xuất hiện khi hover, khó dùng trên cảm ứng không?
- Thứ tự DOM và thứ tự nhìn thấy có quá khác nhau không?

Một accessibility tree đúng về mặt tên/role **chưa chắc** giải quyết được lỗi bố cục khiến người dùng không thể thao tác.

## 22. Kiểm thử khi tính năng hoặc tài nguyên gặp lỗi

| Tình huống | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| CSS bị chặn | Tắt stylesheet tác giả | Nội dung quan trọng vẫn đọc được, link hoạt động |
| JavaScript bị tắt | Tắt JS rồi tải lại | Không có nút JS chết, đường thao tác gốc vẫn có |
| Script tải lỗi | Chặn file JS nhưng scripting vẫn bật | Không mất nội dung cốt lõi; `noscript` không bị xem là giải pháp duy nhất |
| Ảnh không tải | Chặn hình/icon | Chữ hành động và nhãn vẫn hiểu được |
| Menu đóng | Dùng Tab khi panel được ẩn thật | Không vào liên kết vô hình |
| Menu mở | Dùng Tab và trình đọc màn hình | Nhận ra tên, liên kết và trạng thái expanded |
| Dialog đóng | Kiểm tra DOM, tree và Tab | Nội dung dialog không hoạt động như panel đang mở |
| Dialog modal mở | Dùng bàn phím từ đầu đến cuối | Nền không tương tác ngoài dự kiến; có cách đóng |
| Popover không hỗ trợ | Thử trình duyệt mục tiêu hoặc môi trường thiếu API | Nội dung và link dự phòng có thật |
| Thông báo lỗi | Gửi dữ liệu thử sai | Lỗi có chữ, liên kết với trường; không bị aria-hidden |
| Thông báo động | Cập nhật trạng thái ở đúng thời điểm | Công nghệ hỗ trợ nhận thông tin phù hợp, không đọc lặp liên tục |
| Màn hình nhỏ | Thu viewport hoặc zoom | Điều khiển không biến mất khỏi vùng sử dụng |

**Không tuyên bố “đạt” chỉ vì đoạn mã đã có `aria-label` hoặc `aria-hidden`.** Những thuộc tính này phải **đúng mục đích** và không mâu thuẫn với hành vi thực tế.

## 23. Những ngộ nhận và lỗi cần tránh

**“Ẩn khỏi màn hình cũng đồng nghĩa ẩn khỏi trình đọc màn hình.”** Không đúng với `opacity:0`, kỹ thuật đưa ra ngoài viewport và lớp `visually-hidden`.

**“Đã có trong DOM thì trình đọc màn hình chắc chắn thấy.”** Không. `hidden`, `display:none`, `inert` và các trạng thái khác có thể loại nội dung khỏi tree.

**“`visibility:hidden` vẫn được đọc vì nó chiếm diện tích.”** Thông thường không. Bố cục và accessibility tree là hai lớp khác nhau.

**“`aria-hidden=true` cũng giống `display:none`.”** Không. ARIA không ẩn trực quan và không tự chặn Tab hoặc click.

**“Một nút `aria-hidden=true` vẫn dùng chuột được nên không có vấn đề.”** Có vấn đề lớn với người dùng công nghệ hỗ trợ: điều khiển có thể còn hoạt động nhưng không được công bố đúng.

**“`opacity:0` là cách tốt nhất để đóng menu.”** Không nếu điều khiển con vẫn có thể Tab đến. Cần trạng thái ẩn hoặc inert và quản lý focus đúng.

**“`pointer-events:none` ngăn cả bàn phím.”** Không. Nó không tự chặn Tab.

**“Lớp visually-hidden là cách an toàn để giấu mọi thứ.”** Không. Nó phù hợp với một số nội dung văn bản trợ năng, không phù hợp để giấu hàng loạt điều khiển tương tác.

**“Ẩn một phần tử cha bằng ARIA, rồi đặt `aria-hidden=false` cho con là đủ.”** Không. Cây con vẫn chịu tác động của tổ tiên bị ẩn.

**“`role=presentation` xóa mọi nội dung khỏi tree.”** Không. Nó chủ yếu ảnh hưởng ngữ nghĩa vai trò trong ngữ cảnh được phép, không phải công cụ ẩn văn bản.

**“Đã có `aria-expanded=false` thì panel tự biến mất.”** Không. Trạng thái ARIA không thay đổi rendering; cần đồng bộ với `hidden` hoặc cơ chế hiển thị tương ứng.

**“`dialog open` đồng nghĩa modal.”** Không. `showModal()` mới dùng hành vi modal gốc; `open` đơn thuần là trạng thái không modal.

**“Có `aria-live` thì đoạn đang `display:none` vẫn được đọc ngay.”** Không được bảo đảm. Vùng bị loại khỏi tree không hoạt động như live region hiện diện bình thường.

**“`hidden=false` làm hiện phần tử.”** Không. Chuỗi đó vẫn là một giá trị thuộc trạng thái hidden thông thường. Cần loại thuộc tính hoặc dùng DOM property đúng.

**“Một liên kết skip link bị `display:none` sẽ hiện khi focus.”** Người dùng Tab không thể tới nó trong trạng thái ẩn đó.

**“Nếu trình duyệt hiểu cú pháp HTML thì tính năng đã hỗ trợ.”** Không. Cần kiểm tra hành vi, accessibility tree và cách dùng bằng bàn phím.

**“CSS có thể cung cấp toàn bộ thông tin bắt buộc bằng `content`.”** Không nên. Nội dung quan trọng cần có trong HTML thật.

**“Cứ gắn thêm ARIA sẽ tăng accessibility.”** Không. ARIA sai hoặc trạng thái mâu thuẫn có thể khiến trang khó dùng hơn HTML ngữ nghĩa chuẩn.

## 24. Bài tập thực hành

### Bài 1: Phân loại ba trạng thái

Cho ba đoạn:

```html
<p hidden>Thông báo A</p>

<p style="opacity: 0">Thông báo B</p>

<p aria-hidden="true">Thông báo C</p>
```

Hãy cho biết trong trường hợp thông thường:

1. Nội dung nào còn trong DOM?
2. Nội dung nào có thể bị ẩn về mặt thị giác?
3. Nội dung nào có thể còn trong accessibility tree?
4. Nội dung nào không tự ngăn tương tác chỉ vì thuộc tính/kiểu đang sử dụng?

### Bài 2: Phát hiện menu có liên kết vô hình

```html
<nav class="closed">
  <a href="/home">Trang chủ</a>
  <a href="/help">Trợ giúp</a>
</nav>
```

```css
.closed {
  opacity: 0;
  pointer-events: none;
}
```

Vì sao người dùng bàn phím vẫn có thể gặp rủi ro? Hãy sửa bằng `hidden` hoặc giải pháp tương đương phù hợp và mô tả kiểm tra Tab.

### Bài 3: Dùng `aria-hidden` trên icon hay nút?

Đánh giá:

```html
<button type="submit" aria-hidden="true">
  <span>✓</span>
  Hoàn tất
</button>
```

Hãy sửa sao cho hành động “Hoàn tất” vẫn được công bố, còn dấu tick chỉ mang tính trang trí.

### Bài 4: Phân biệt visually-hidden và truly hidden

Cho hai yêu cầu:

1. Một đoạn giải thích thêm chỉ muốn trình đọc màn hình có thể đọc được, còn giao diện nhìn thấy đã có ngữ cảnh đầy đủ.
2. Một panel chứa liên kết chưa được mở và không nên tham gia thứ tự Tab.

Chọn lớp `visually-hidden` hoặc `hidden` thích hợp cho từng trường hợp. Giải thích vì sao không thể đảo chúng cho nhau.

### Bài 5: Sửa skip link

Đoạn CSS:

```css
.skip {
  display: none;
}

.skip:focus {
  display: block;
}
```

Hãy giải thích vấn đề và đề xuất quy tắc để link có thể Tab đến, còn được công bố và **hiện rõ khi focus**.

### Bài 6: Tạo panel mở/đóng chịu lỗi

Thiết kế một panel “Liên kết hữu ích” với:

- Ba liên kết thật.
- Nút “Ẩn/Hiện” chỉ xuất hiện khi JavaScript đã có hành vi.
- Khi panel đóng: nội dung không được Tab đến.
- `aria-expanded` khớp trạng thái.
- Khi JavaScript bị tắt: ba liên kết vẫn xuất hiện.

Viết HTML và JS tối thiểu.

### Bài 7: Phân tích nội dung lỗi biểu mẫu

```html
<input type="email" id="email" aria-invalid="true">

<p aria-hidden="true">
  Email chưa đúng định dạng.
</p>
```

Hãy sửa để trường có nhãn, thông báo lỗi có thể đọc và được liên kết qua `aria-describedby`. Nêu khi nào cần bỏ `aria-invalid`.

### Bài 8: Dialog và nền trang

Một nhóm dự định dùng:

```js
document.body.setAttribute("aria-hidden", "true");
dialog.setAttribute("open", "");
```

để mở “hộp thoại modal”. Chỉ ra ít nhất ba vấn đề và đề xuất một phương án gốc HTML đáng tin cậy hơn.

### Bài 9: Một thông báo động bị ẩn

Trang có:

```html
<p id="status" role="status" style="display: none"></p>
```

Sau khi lưu thành công, script chỉ đổi `textContent` của `status` nhưng không thay style. Vì sao thông báo có thể không được công bố? Hãy viết cách giữ vùng trạng thái xuất hiện trong tree, có thể nhìn thấy hoặc ẩn thị giác hợp lý.

### Bài 10: Lập bảng kiểm thử

Hãy tạo bảng gồm ít nhất sáu trạng thái:

- Menu mở.
- Menu đóng.
- Skip link chưa focus.
- Skip link đang focus.
- Dialog modal mở.
- JavaScript không chạy.

Với mỗi trạng thái, mô tả điều bạn mong đợi ở **rendering**, **accessibility tree** và **thứ tự Tab**.

### Bài 11: Kiểm tra tính năng đặc biệt

Một sản phẩm dùng `hidden="until-found"` cho phụ lục dài, đồng thời khai báo `display:none` cho toàn bộ phụ lục trong CSS. Hãy nêu điều có thể xảy ra với việc tìm trong trang, cách thử với URL fragment và một giải pháp an toàn hơn khi nội dung phụ lục là bắt buộc.

### Bài 12: Tìm lỗi trong bố cục responsive

Trên desktop, sidebar chứa hướng dẫn làm bài. Trên mobile, CSS đặt `display:none` cho sidebar mà không có nơi hiển thị khác. Hãy phân tích ảnh hưởng với người nhìn màn hình và công nghệ hỗ trợ, rồi đề xuất ít nhất hai cách giữ nội dung.

## 25. Đáp án tham khảo

### Đáp án bài 1

- Cả **A, B, C** đều vẫn có nút DOM.
- **A** bị ẩn theo trạng thái HTML; **B** không nhìn thấy do trong suốt; **C** có thể vẫn nhìn thấy vì `aria-hidden` không vẽ CSS.
- **B** có thể còn trong accessibility tree; **A** và **C** thông thường bị loại như nội dung độc lập.
- `opacity:0` và `aria-hidden=true` **không tự chặn focus/tương tác**. Đoạn ví dụ là `p` không focusable mặc định, nhưng nếu thay bằng nút hoặc liên kết, rủi ro xuất hiện rõ.

### Đáp án bài 2

`pointer-events:none` không loại liên kết khỏi chuỗi Tab. Khi menu đóng, nên đặt trạng thái ẩn thật:

```html
<nav aria-label="Liên kết phụ" hidden>
  <a href="/home">Trang chủ</a>
  <a href="/help">Trợ giúp</a>
</nav>
```

Đây chỉ minh họa **trạng thái đang đóng**. Giao diện thật cần một cơ chế mở menu và trạng thái nút; nếu JS lỗi, nên có đường điều hướng gốc hoặc nội dung vẫn truy cập được. Kiểm tra Tab không đi vào liên kết khi đóng và đi vào đúng thứ tự khi mở.

### Đáp án bài 3

```html
<button type="submit">
  <span aria-hidden="true">✓</span>
  Hoàn tất
</button>
```

ARIA chỉ ẩn icon trang trí. Nút vẫn hiển thị, được focus và có tên truy cập “Hoàn tất”.

### Đáp án bài 4

1. Văn bản dành cho công nghệ hỗ trợ: dùng **`visually-hidden`** nếu đó thật sự là nội dung bổ trợ và không cần chữ hiển thị cho mọi người.
2. Panel đóng chứa liên kết: dùng **`hidden`** để loại khỏi hiển thị và thứ tự Tab.

Không dùng visually-hidden cho panel liên kết đóng vì các điểm Tab có thể vẫn hoạt động vô hình. Không dùng hidden cho văn bản cần công nghệ hỗ trợ đọc như nội dung riêng.

### Đáp án bài 5

`display:none` làm skip link không nhận Tab theo cách bình thường, nên không thể trông đợi `:focus` hiện nó. Mẫu đơn giản:

```css
.skip {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

.skip:focus {
  position: fixed;
  top: 0.5rem;
  left: 0.5rem;
  width: auto;
  height: auto;
  overflow: visible;
  clip-path: none;
  background: white;
  color: black;
  padding: 0.75rem;
  outline: 3px solid #064fc4;
}
```

Cần có `href="#main"` và `id="main"` thật. Thử Tab, Enter, khả năng thấy focus và điều hướng đến nội dung chính.

### Đáp án bài 6

```html
<nav aria-label="Liên kết hữu ích">
  <button
    type="button"
    id="toggle"
    aria-controls="panel"
    aria-expanded="true"
    hidden>
    Ẩn liên kết
  </button>

  <div id="panel">
    <a href="/html">HTML</a>
    <a href="/css">CSS</a>
    <a href="/a11y">Khả năng tiếp cận</a>
  </div>
</nav>
```

```js
const button = document.querySelector("#toggle");
const panel = document.querySelector("#panel");

if (button && panel) {
  button.addEventListener("click", () => {
    const open = panel.hidden;
    panel.hidden = !open;
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? "Ẩn liên kết" : "Hiện liên kết";
  });
  button.hidden = false;
}
```

Không JS thì nút vẫn ẩn, còn panel và liên kết vẫn hiện. Có JS thì `hidden` và `aria-expanded` được đồng bộ.

### Đáp án bài 7

```html
<label for="email">Địa chỉ email</label>
<input
  id="email"
  name="email"
  type="email"
  value="khong-dung"
  aria-invalid="true"
  aria-describedby="email-error">

<p id="email-error">
  Email chưa đúng định dạng. Ví dụ: an@example.org.
</p>
```

Khi lỗi đã được sửa và đánh giá lại, cần bỏ hoặc đặt lại `aria-invalid`, đồng thời cập nhật thông báo lỗi. Không dùng `aria-hidden=true` cho lỗi đang nhìn thấy và cần được sửa.

### Đáp án bài 8

Các vấn đề:

1. `aria-hidden=true` trên `body` có thể loại cả dialog con khỏi tree.
2. Thuộc tính `open` không tạo modal như `showModal()`.
3. Không có quản lý focus/đóng đúng.
4. Trạng thái ARIA có thể bị bỏ quên khi đóng, khiến trang tiếp tục bị ẩn với công nghệ hỗ trợ.

Nên dùng dialog có tên và gọi `showModal()` trong môi trường hỗ trợ:

```js
const dialog = document.querySelector("#confirm");

if (
  dialog &&
  typeof dialog.showModal === "function" &&
  !dialog.open
) {
  dialog.showModal();
}
```

Cần có nút Đóng/Thoát, đường fallback và kiểm tra tương tác thực; không cần tự `aria-hidden` toàn `body`.

### Đáp án bài 9

Vì `display:none` thường loại vùng khỏi accessibility tree; đổi `textContent` khi vùng vẫn ẩn không bảo đảm có thông báo live region.

Có thể dùng vùng trạng thái nhìn thấy:

```html
<p id="status" role="status">Chưa lưu thay đổi.</p>
```

Hoặc dùng `class="visually-hidden"` nếu nội dung thật sự chỉ cần được công bố cho công nghệ hỗ trợ. Giữ vùng có mặt trong DOM trước khi cập nhật và kiểm tra thời điểm thông báo bằng trình đọc màn hình thực.

### Đáp án bài 10

| Trạng thái | Rendering | Accessibility tree | Tab |
| --- | --- | --- | --- |
| Menu mở | Các liên kết hiện | Tên, role, expanded đúng | Vào được liên kết |
| Menu đóng bằng `hidden` | Liên kết không hiện | Liên kết con không được công bố thông thường | Không vào liên kết ẩn |
| Skip link chưa focus | Link ẩn thị giác | Link vẫn có tên và vai trò | Có thể Tab đến |
| Skip link focus | Link hiện rõ | Vẫn là link | Focus nhìn thấy, có thể Enter |
| Modal mở bằng `showModal()` | Dialog hiện, nền bị ngăn tương tác | Dialog có tên, nền chịu cơ chế modal | Focus trong dialog theo hành vi modal |
| JavaScript không chạy | Nội dung HTML nền vẫn hiện | Heading, link và form có nghĩa | Đường thao tác gốc còn sử dụng được |

Kết quả cần được kiểm tra trên trình duyệt và công nghệ hỗ trợ mục tiêu.

### Đáp án bài 11

`display:none` có thể làm mất tác dụng khám phá nội dung của `hidden="until-found"` trong những môi trường hỗ trợ. Cần thử Find in page và điều hướng URL `#appendix`, xem nội dung có hiện và được đọc không.

Nếu phụ lục **bắt buộc**, nên có heading, liên kết đến nội dung đầy đủ và một đường truy cập không phụ thuộc chức năng đặc biệt. Không xem `hidden="until-found"` là giải pháp mặc định cho mọi nội dung trợ năng.

### Đáp án bài 12

Trên mobile, `display:none` có thể khiến sidebar bị loại cả khỏi màn hình và accessibility tree, nên người dùng trình đọc màn hình trên mobile cũng mất hướng dẫn.

Cách cải thiện:

1. Đưa thông tin thiết yếu vào `main`, chỉ dùng sidebar để trình bày phụ.
2. Chuyển sidebar xuống dưới nội dung bằng CSS Grid/Flexbox mà không ẩn.
3. Hoặc tạo một panel mở/đóng có trạng thái và hành vi đúng, kèm đường fallback HTML khi JS lỗi.

Không giải quyết bằng `aria-hidden=false` trên một khối đang `display:none`: ARIA không tự khiến CSS hiện lại nội dung.

## 26. Checklist trước khi xuất bản

1. **Mục đích:** nội dung thực sự không nên có mặt, hay chỉ cần ẩn bằng mắt?
2. **DOM:** có phân biệt tồn tại trong DOM với được nhìn thấy/đọc được?
3. **Rendering:** đã kiểm tra `display`, `visibility`, `opacity`, clipping và biến đổi CSS?
4. **Accessibility tree:** vai trò, tên, trạng thái và nội dung có mặt/vắng mặt đúng mục đích?
5. **Tab:** người dùng bàn phím không bị đưa vào các nút và liên kết vô hình?
6. **`hidden`:** có dùng để đóng panel cần ẩn khỏi cả hiển thị và tương tác?
7. **`visually-hidden`:** chỉ dùng cho nội dung bổ trợ cần có trong tree, không dùng để ẩn nút chết?
8. **`aria-hidden`:** chỉ dùng khi có lý do rõ, không đặt lên phần tử focusable hoặc cha có điều khiển còn hoạt động?
9. **`inert`:** có hiểu là chặn tương tác, không phải tự ẩn hình?
10. **Icon:** ảnh/icon trang trí có được bỏ khỏi công bố mà không mất tên nút?
11. **Nhãn:** form có `label` thật, không phụ thuộc duy nhất vào placeholder?
12. **Lỗi:** thông báo lỗi bằng văn bản, không bị ẩn khỏi công nghệ hỗ trợ?
13. **Live region:** vùng thông báo có tồn tại trong tree khi được cập nhật?
14. **Skip link:** có thể Tab tới và hiện rõ khi focus?
15. **Menu:** `aria-expanded` và trạng thái hiển thị/focus của panel có đồng bộ?
16. **Details:** trạng thái mở/đóng có được xử lý bằng HTML, không lặp ARIA sai?
17. **Dialog:** có phân biệt modal và không modal, có cách đóng và focus hợp lý?
18. **Popover:** có kiểm tra hỗ trợ và đường fallback tới thông tin thiết yếu?
19. **Nội dung cần đọc:** có bị giấu sau script, CSS hoặc tương tác dễ lỗi không?
20. **JavaScript lỗi:** còn liên kết/form nền và không có nút vô hiệu trong chuỗi Tab?
21. **CSS lỗi:** nội dung quan trọng vẫn đọc được bằng văn bản?
22. **Ảnh lỗi:** tên hành động và trạng thái vẫn nhìn thấy?
23. **Màn hình hẹp:** có tránh ẩn mất nội dung quan trọng bằng media query?
24. **Trình đọc màn hình:** đã thử tên, vai trò, trạng thái và đường hoàn thành nhiệm vụ?
25. **Kiểm tra thực tế:** có ghi tổ hợp trình duyệt, thiết bị, chế độ trợ năng và kết quả?
26. **Bảo mật:** không xem `hidden`, `aria-hidden` hoặc `inert` là cơ chế kiểm tra quyền?
27. **Tài liệu:** đã ghi rõ phần nào ẩn với ai và vì sao thay vì chỉ ghi “ẩn”?

## 27. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Thuộc tính `hidden`, `inert` và các phần tử tương tác:** https://html.spec.whatwg.org/multipage/interaction.html
- **MDN — HTML `hidden` global attribute:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/hidden
- **MDN — HTML `inert` global attribute:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert
- **MDN — ARIA `aria-hidden`:** https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Attributes/aria-hidden
- **W3C WAI-ARIA — Accessible Name and Description Computation:** https://www.w3.org/TR/accname-1.2/
- **W3C WAI — Web Content Accessibility Guidelines (WCAG) 2.2:** https://www.w3.org/TR/WCAG22/
- **MDN — Accessibility tree:** https://developer.mozilla.org/en-US/docs/Glossary/Accessibility_tree

Tài liệu tham khảo giúp đối chiếu quy tắc và ví dụ kỹ thuật. Khả năng công bố nội dung còn phụ thuộc sự kết hợp giữa trình duyệt, hệ điều hành và công nghệ hỗ trợ. Vì vậy, sau khi chọn kỹ thuật ẩn, **vẫn cần kiểm tra hành vi trên môi trường mà người học hoặc người dùng thực tế sử dụng**.

**Ghi nhớ:** Một phần tử có thể còn trong **DOM** nhưng không còn trong **accessibility tree**; cũng có thể không nhìn thấy mà vẫn nằm trong cây đó và vẫn nhận focus. `hidden`/`display:none` thường dùng cho nội dung cần ẩn hoàn toàn; `visually-hidden` giữ văn bản cho công nghệ hỗ trợ; `aria-hidden` chỉ thay đổi cách công bố; `inert` chặn tương tác mà không tự làm biến mất hình ảnh. Khi chọn kỹ thuật phù hợp và kiểm tra cả **hiển thị, tên/role, trạng thái và đường Tab**, bạn tránh được các bẫy như nút vô hình nhưng còn focus, thông báo lỗi có mắt thấy mà trình đọc màn hình không biết, hay menu đóng không thật. Mục tiêu cuối cùng là người dùng vẫn **hiểu nội dung và hoàn thành nhiệm vụ** ngay cả khi CSS, JavaScript hoặc tài nguyên phụ gặp lỗi.
