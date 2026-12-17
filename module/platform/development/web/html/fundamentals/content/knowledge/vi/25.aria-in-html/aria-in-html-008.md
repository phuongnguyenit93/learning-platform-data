# `aria-hidden` và nguy cơ ẩn phần tử đang chứa focus

Giả sử người dùng đang điền một biểu mẫu trong hộp thoại. Khi họ nhấn **Đóng**, lập trình viên đặt `aria-hidden="true"` lên toàn bộ hộp thoại, rồi chạy hiệu ứng làm mờ. Hộp thoại biến mất khỏi thông tin mà trình đọc màn hình nhận được, nhưng con trỏ bàn phím (*keyboard focus*) vẫn đang nằm trên nút **Đóng** bên trong. Người dùng tiếp tục nhấn Tab mà không biết focus ở đâu, còn công nghệ hỗ trợ có thể không công bố được tên hay vai trò của điều khiển đang nhận focus.

Vấn đề nằm ở một khác biệt cốt lõi: **`aria-hidden` điều khiển việc phơi bày nội dung cho công nghệ hỗ trợ; nó không tự ẩn phần tử về mặt thị giác và cũng không tự chặn focus, Tab hoặc sự kiện click.** Vì thế, nếu áp dụng lên phần tử đang có focus hoặc một tổ tiên của phần tử ấy, giao diện có thể tạo ra trạng thái khó sử dụng hoặc mâu thuẫn.

Bài học thuộc chương **ARIA trong HTML** của học phần **WEB_HTML**. Chúng ta sẽ phân tích ngữ nghĩa của `aria-hidden`, nhận diện rủi ro khi focus còn trong vùng bị ẩn, chọn giải pháp HTML gốc như `hidden`, `inert` và `dialog`, quản lý chuyển focus an toàn, đồng thời kiểm tra hành vi khi CSS hoặc JavaScript tải chậm hay thất bại.

> **Nguyên tắc chính:** Không đặt `aria-hidden="true"` lên một phần tử có thể nhận focus, hoặc lên tổ tiên của các điều khiển vẫn có thể được focus. Nếu một vùng thực sự phải đóng, hãy xử lý **hiển thị, tương tác và vị trí focus** như một hệ thống thống nhất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tác dụng của `aria-hidden="true"` và `aria-hidden="false"` đối với cây khả năng tiếp cận (*accessibility tree*).
2. Phân biệt ba câu hỏi: **phần tử có nhìn thấy không**, **công nghệ hỗ trợ có biết đến nó không**, và **nó có thể nhận focus không**.
3. Nhận diện lỗi khi `aria-hidden="true"` được áp dụng lên nút, liên kết, trường nhập hoặc tổ tiên đang chứa `document.activeElement`.
4. Giải thích vì sao `tabindex="-1"`, `pointer-events: none`, `opacity: 0` và `aria-hidden` không thay thế cho nhau.
5. Chọn `hidden`, `inert`, `display: none` hoặc cơ chế modal gốc khi cần ẩn hay vô hiệu hóa cả vùng tương tác.
6. Chuyển focus đến đích hợp lý **trước khi** ẩn hoặc loại bỏ vùng đang chứa focus.
7. Thiết kế menu, hộp thoại, form nhiều bước và vùng thông báo có tên, vai trò, trạng thái và thứ tự Tab nhất quán.
8. Kiểm tra trong DevTools và với bàn phím, trình đọc màn hình; xử lý trường hợp script, CSS hoặc tài nguyên mạng bị lỗi.
9. Phân tích tình huống và sửa ví dụ HTML/JavaScript sai mà không làm mất chức năng cơ bản.

## 2. Trước khi dùng ARIA: phân biệt DOM, hình ảnh, accessibility tree và focus

Một phần tử có thể ở các trạng thái khác nhau trong bốn lớp sau:

| Lớp | Mô tả | Câu hỏi cần hỏi |
| --- | --- | --- |
| **DOM** | Nút HTML và thuộc tính tồn tại trong cấu trúc tài liệu | `querySelector()` còn tìm được phần tử không? |
| **Rendering** | Nội dung được trình duyệt bố trí và vẽ ra màn hình | Người dùng nhìn thấy gì? |
| **Accessibility tree** | Thông tin vai trò, tên, trạng thái, giá trị và nội dung được trình duyệt cung cấp cho công nghệ hỗ trợ | Trình đọc màn hình có nhận ra điều khiển và đọc được nội dung không? |
| **Focus và thao tác** | Vị trí nhận phím và khả năng tương tác | Tab có tới được đó không? `document.activeElement` đang là gì? |

Không thể suy từ một lớp ra toàn bộ các lớp còn lại.

Ví dụ:

```html
<button id="save" aria-hidden="true">
  Lưu thay đổi
</button>
```

- Nút **có trong DOM**.
- Nếu không có CSS ẩn, nút **vẫn nhìn thấy**.
- `aria-hidden="true"` khiến nút thường **không được công bố như một nút trong accessibility tree**.
- Nút **vẫn có thể được Tab tới** theo hành vi mặc định, vì `aria-hidden` không chặn focus.

Đây là trạng thái không nên tạo ra: người dùng bàn phím kết hợp công nghệ hỗ trợ có thể gặp một điểm focus mà thông tin trợ năng không mô tả đúng.

### 2.1. Focus là gì?

**Focus** là nơi các sự kiện bàn phím được định tuyến trong giao diện, chẳng hạn người dùng đang gõ vào một `input` hoặc có thể kích hoạt nút bằng Enter/Space.

Trong Console:

```js
console.log(document.activeElement);
```

`document.activeElement` trả về phần tử đang nhận focus trong tài liệu trong trường hợp thông thường. Với iframe, shadow DOM hoặc tài liệu lồng nhau, việc xác định focus có thể cần đi sâu hơn; bài học trước hết dùng ví dụ DOM đơn giản.

### 2.2. Focus bằng Tab và focus bằng script không giống hệt nhau

Có phần tử nhận focus qua Tab theo thứ tự tự nhiên:

```html
<button type="button">Tiếp tục</button>
```

Có phần tử chỉ được phép nhận focus theo chương trình hoặc trong một số ngữ cảnh đặc biệt:

```html
<h2 id="result-title" tabindex="-1">Kết quả đăng ký</h2>
```

`tabindex="-1"` thường **loại phần tử khỏi thứ tự Tab tuần tự**, nhưng **không làm nó mất khả năng nhận focus bằng script**:

```js
document.querySelector("#result-title")?.focus();
```

Vì vậy, chỉ gắn `tabindex="-1"` lên một nút đang nằm trong vùng `aria-hidden="true"` không chứng minh vùng ấy an toàn. Nó cũng có thể bị focus theo chương trình, còn những điều khiển con khác vẫn cần xử lý.

## 3. `aria-hidden` thực sự làm gì?

`aria-hidden` là một trạng thái ARIA cho biết một phần tử và cây con **có nên được phơi bày trong accessibility tree** hay không.

Ví dụ:

```html
<span aria-hidden="true">★</span>
<span>Sản phẩm nổi bật</span>
```

Biểu tượng ngôi sao là trang trí. Văn bản “Sản phẩm nổi bật” đã diễn đạt ý nghĩa, nên việc loại icon khỏi công bố riêng có thể giúp tránh đọc lặp.

### 3.1. `aria-hidden="true"`

```html
<div aria-hidden="true">
  <p>Nội dung không được công bố như vùng thông thường.</p>
</div>
```

Giá trị `true` thường yêu cầu loại **phần tử và các hậu duệ** khỏi accessibility tree, trừ các ngoại lệ cụ thể trong thuật toán tính tên hoặc mô tả truy cập.

Điều nó **không làm**:

- Không tự thêm `display: none`.
- Không tự xóa phần tử khỏi DOM.
- Không tự vô hiệu hóa nút hay liên kết.
- Không tự chặn Tab.
- Không tự xóa focus đang tồn tại bên trong.
- Không ngăn người dùng hoặc script sửa giá trị, gửi request hoặc kích hoạt hành động.

### 3.2. `aria-hidden="false"`

```html
<div aria-hidden="false">
  <p>Nội dung được yêu cầu không bị ẩn bằng trạng thái ARIA này.</p>
</div>
```

`aria-hidden="false"` không phải lệnh “bắt buộc công bố” trong mọi hoàn cảnh. Nếu phần tử vẫn bị `hidden`, `display: none` hoặc nằm dưới một tổ tiên `aria-hidden="true"`, giá trị `false` **không tự khắc phục** tình trạng đó.

Đặc biệt:

```html
<section aria-hidden="true">
  <button aria-hidden="false" type="button">
    Gửi đăng ký
  </button>
</section>
```

Nút không trở lại accessibility tree chỉ nhờ `aria-hidden="false"` trên chính nó khi tổ tiên vẫn có `aria-hidden="true"`.

### 3.3. Không dùng ARIA để thay HTML gốc khi HTML đã có chức năng

Nếu muốn đóng hẳn một panel, `hidden` hoặc cơ chế ẩn phù hợp thường rõ ràng hơn `aria-hidden`.

Nếu muốn điều khiển trạng thái mở/đóng của `details`, hãy ưu tiên `details`/`summary` và thuộc tính `open`.

Nếu muốn mở modal, hãy cân nhắc `dialog.showModal()` thay vì tự đặt `aria-hidden` trên cả trang.

ARIA **bổ sung ngữ nghĩa** khi cần; nó không nên tạo một trạng thái song song trái với HTML hoặc hành vi thực tế.

## 4. Vì sao ẩn phần tử đang chứa focus lại nguy hiểm?

Xét một hộp thông báo:

```html
<section id="notice" aria-label="Thông báo">
  <p>Đã cập nhật trạng thái.</p>
  <button id="close-notice" type="button">Đóng</button>
</section>
```

Người dùng Tab tới nút “Đóng”. Script sau được chạy:

```js
const notice = document.querySelector("#notice");
notice?.setAttribute("aria-hidden", "true");
```

Tại thời điểm này, focus có thể **vẫn nằm trên `#close-notice`**. Tổ tiên `#notice` bị yêu cầu loại khỏi accessibility tree, nhưng nút con vẫn tồn tại, vẫn nhìn thấy nếu CSS chưa đổi và không bị `aria-hidden` vô hiệu hóa.

### 4.1. Chuỗi sự kiện gây lỗi

```text
1. Người dùng Tab đến nút "Đóng"
                  │
                  ▼
2. document.activeElement = nút Đóng
                  │
                  ▼
3. Script đặt aria-hidden="true" lên cha
                  │
                  ▼
4. Công nghệ hỗ trợ không còn được phơi bày
   phần tử cha và cây con như trước
                  │
                  ▼
5. Focus có thể vẫn ở nút con
                  │
                  ▼
6. Focus và accessibility tree mâu thuẫn
   → không nghe/không hiểu được điều khiển đang focus
```

Tùy trình duyệt, việc thay thuộc tính có thể gây cảnh báo, bị từ chối trong một số trường hợp hoặc được áp dụng theo cách khác nhau. **Không thể dựa vào trình duyệt tự cứu tình huống này.** Giải pháp bền vững là thiết kế luồng focus và trạng thái ẩn hợp lệ ngay từ đầu.

### 4.2. Đây không chỉ là lỗi của trình đọc màn hình

Người dùng thuần bàn phím cũng bị ảnh hưởng khi giao diện đồng thời làm mờ/ẩn một phần tử bằng CSS mà **không đổi khả năng nhận Tab**.

Ví dụ:

```css
#notice.is-closing {
  opacity: 0;
}
```

Nút Đóng có thể trở nên trong suốt nhưng vẫn nhận focus. Người dùng sẽ không biết vì sao một lần Tab tiếp theo đi đến một vùng không thấy.

### 4.3. Rủi ro khi ẩn cả tổ tiên

Không chỉ việc gắn `aria-hidden` trực tiếp vào nút mới nguy hiểm. Nếu phần tử **đang focus nằm sâu trong cây con**, ẩn tổ tiên cũng gây cùng vấn đề:

```html
<main aria-hidden="true">
  <section>
    <form>
      <label for="email">Email</label>
      <input id="email" name="email" type="email">
    </form>
  </section>
</main>
```

Nếu focus đang ở `#email`, nó nằm trong một khu vực bị yêu cầu ẩn khỏi công nghệ hỗ trợ.

Vì vậy, mỗi lần đổi trạng thái trên một **container**, cần hỏi: “Bên trong container này có đang chứa focus hoặc điều khiển focusable không?”.

## 5. Hai lỗi khác nhau: ẩn một điểm focus, và giấu cả nhóm vẫn có thể focus

Có hai dạng vấn đề cần phân biệt.

### 5.1. Ẩn ngay phần tử đang focus

```html
<button id="next" aria-hidden="true">Tiếp tục</button>
```

Một `button` có thể nằm trong thứ tự Tab nhưng bị loại khỏi thông tin công bố.

### 5.2. Ẩn tổ tiên còn chứa các điểm Tab

```html
<nav aria-hidden="true" aria-label="Điều hướng phụ">
  <a href="/chu-de">Chủ đề</a>
  <a href="/bai-tap">Bài tập</a>
</nav>
```

Các liên kết có thể vẫn Tab tới. Ngay cả khi **không có liên kết nào đang focus tại thời điểm đặt thuộc tính**, vấn đề vẫn tồn tại: người dùng có thể đi vào vùng đó **sau này**.

Một kiểm tra chỉ hỏi `container.contains(document.activeElement)` sẽ phát hiện **rủi ro tức thời**, nhưng chưa phát hiện hết **rủi ro tiềm tàng** từ các hậu duệ focusable.

### 5.3. Vì sao cả hai đều phải sửa?

- Trường hợp 1 có thể làm mất ngữ cảnh của vị trí focus **ngay lúc chuyển trạng thái**.
- Trường hợp 2 khiến giao diện có điểm Tab “không được công bố” **trong suốt thời gian vùng bị ẩn**.

Mục tiêu không chỉ là tránh một cảnh báo Console. Mục tiêu là không để vùng **bị loại khỏi accessibility tree nhưng vẫn có tương tác như bình thường**.

## 6. So sánh `aria-hidden` với các kỹ thuật khác

| Kỹ thuật | Ẩn khỏi màn hình? | Thông thường có trong accessibility tree? | Tác động đến Tab/focus | Mục đích phù hợp |
| --- | --- | --- | --- | --- |
| `aria-hidden="true"` | **Không** | Loại phần tử/cây con | **Không tự chặn** | Bỏ công bố nội dung dư thừa, trang trí |
| `hidden` HTML | Có | Thông thường không | Loại khỏi tương tác thông thường | Đóng vùng thực sự không nên hiện |
| `display: none` | Có, bỏ hộp bố cục | Thông thường không | Không tham gia Tab khi bị ẩn | Ẩn phần tử/nhánh đang không dùng |
| `visibility: hidden` | Có, thường giữ chỗ bố cục | Thông thường không | Thông thường không nhận Tab | Ẩn trực quan theo CSS, có cân nhắc |
| `opacity: 0` | Trong suốt | **Có thể vẫn có** | **Có thể vẫn focus** | Hiệu ứng thị giác, không phải cơ chế đóng hoàn chỉnh |
| `pointer-events: none` | Không | Vẫn có thể có | **Không tự chặn Tab** | Điều chỉnh nhận sự kiện con trỏ |
| `inert` HTML | **Không tự ẩn** | Thông thường không | Loại khả năng tương tác/focus trong vùng | Vùng tạm ngừng tương tác, nền modal |
| `tabindex="-1"` | Không | Thường vẫn có nếu phần tử đang hiển thị | Bỏ khỏi thứ tự Tab thường, **vẫn có thể focus bằng script** | Đích focus theo chương trình |
| Lớp `visually-hidden` | Ẩn thị giác | Thường **vẫn có** | Điều khiển con có thể vẫn focus | Văn bản hỗ trợ, không dùng để đóng menu |

Bảng mô tả hành vi thông thường; các ngoại lệ có thể phụ thuộc browser, loại phần tử và sự kết hợp thuộc tính. Hãy thử trên môi trường mục tiêu.

### 6.1. `hidden` khác `aria-hidden` ở đâu?

```html
<div hidden>
  <button type="button">Nút không hiển thị</button>
</div>
```

Ở trạng thái thông thường, nội dung không hiển thị và không có điểm Tab bên trong.

Ngược lại:

```html
<div aria-hidden="true">
  <button type="button">Nút vẫn có thể hiện</button>
</div>
```

Nút có thể vẫn xuất hiện và vẫn nhận Tab.

Khi mục tiêu thật là **đóng một panel**, `hidden` thường diễn đạt đầy đủ hơn.

### 6.2. `inert` làm gì?

```html
<section inert>
  <h2>Vùng đang tạm khóa</h2>
  <button type="button">Hành động không khả dụng</button>
</section>
```

`inert` giúp loại vùng khỏi các tương tác như focus và thường khỏi accessibility tree, nhưng **không tự làm phần tử biến mất**. Nó phù hợp khi giao diện cố ý giữ hình ảnh của một vùng nhưng tạm ngăn thao tác, chẳng hạn phần nền trong một chế độ tương tác đặc biệt.

Đừng dùng `inert` thay `hidden` nếu người dùng không nên nhìn thấy panel chút nào. Ngoài ra, `inert` **không phải bảo vệ quyền truy cập**: máy chủ vẫn phải kiểm tra quyền và dữ liệu.

### 6.3. `disabled` có giải quyết được cả vùng không?

Thuộc tính `disabled` có thể vô hiệu hóa một số điều khiển form gốc:

```html
<button type="submit" disabled>Gửi</button>
```

Nhưng `disabled` **không áp dụng chung cho mọi loại phần tử**, chẳng hạn một `a href` không tự trở thành vô hiệu chỉ vì thêm `disabled`. Nó cũng không có nghĩa là toàn bộ container đã được ẩn.

Nếu một vùng gồm cả liên kết, nút và trường nhập cần ngừng tương tác, đừng trông chờ thêm `disabled` vào một phần tử cha tùy ý sẽ thay thế đầy đủ `hidden` hoặc `inert`.

## 7. Các dấu hiệu cho thấy bạn sắp tạo lỗi `aria-hidden` + focus

Hãy kiểm tra kỹ nếu mã có một trong các tình huống sau:

1. Nút **Đóng** được đặt **bên trong** panel rồi script gắn `aria-hidden="true"` lên panel.
2. Khi mở dialog, script gắn `aria-hidden="true"` lên `body` chứa luôn dialog.
3. Một menu có `aria-hidden="true"` nhưng các liên kết vẫn nhìn thấy hoặc vẫn Tab tới.
4. Một vùng được animate bằng `opacity: 0` rồi cũng bị gắn `aria-hidden="true"`, không có xử lý focus.
5. Khi đổi tab giao diện, tab panel cũ bị ẩn trong lúc focus vẫn ở nút nằm trong panel ấy.
6. Một thông báo lỗi được gắn `aria-hidden="true"` dù người dùng cần đọc để sửa.
7. Script chỉ đổi `aria-expanded` của nút, nhưng không điều khiển trạng thái tương tác của vùng liên quan.
8. Nội dung được giấu bằng CSS responsive khi màn hình thu nhỏ, trong lúc focus đang nằm ở liên kết bên trong.
9. Một framework tháo hoặc ẩn component có focus trong quá trình render nhưng không xác định focus sẽ đi đâu.
10. Người viết thêm `aria-hidden="false"` lên một hậu duệ và tưởng có thể vượt qua tổ tiên đang bị `aria-hidden="true"`.

Nếu gặp những dấu hiệu này, hãy quay lại câu hỏi nền tảng: **phần nào phải hiện, phần nào được Tab tới, focus phải ở đâu, nội dung nào cần được công bố?**

## 8. Kiểm tra focus trước khi thay trạng thái

Giả sử một panel có nút mở/đóng ở ngoài:

```html
<button
  id="toggle-panel"
  type="button"
  aria-controls="panel"
  aria-expanded="true">
  Ẩn thông tin
</button>

<section id="panel" aria-label="Thông tin bổ sung">
  <a href="/huong-dan">Đọc hướng dẫn</a>
  <button type="button">Hành động khác</button>
</section>
```

Trong Console, bạn có thể kiểm tra:

```js
const panel = document.querySelector("#panel");

if (panel) {
  const focused = document.activeElement;
  console.log("Phần tử đang focus:", focused);
  console.log(
    "Focus có nằm trong panel?",
    focused ? panel.contains(focused) : false
  );
}
```

### 8.1. `contains()` giải đáp một câu hỏi cụ thể

`panel.contains(document.activeElement)` giúp biết focus của tài liệu có đang nằm ở panel hoặc một hậu duệ hay không trong trường hợp DOM thông thường.

Nếu kết quả `true`, đừng chuyển panel sang trạng thái ẩn khỏi công nghệ hỗ trợ mà **chưa có kế hoạch đưa focus tới đâu**.

### 8.2. Vì sao kiểm tra này chưa đủ cho mọi trường hợp?

- Panel có thể không chứa focus **hiện tại**, nhưng chứa nhiều nút có thể được Tab đến **sau đó**.
- Focus trong iframe hoặc shadow DOM có thể cần xử lý sâu hơn.
- Một script khác có thể di chuyển focus ngay sau khi bạn kiểm tra.
- Những phần tử có `tabindex="-1"` có thể nhận focus theo chương trình dù không ở thứ tự Tab.

Vì vậy, ngoài kiểm tra focus tức thời, cần đánh giá **toàn bộ hậu duệ có thể tương tác** và kiểm thử thao tác thực tế.

## 9. Quy tắc đóng vùng an toàn: xác định điểm đến, chuyển focus, rồi mới ẩn

Một quy trình dễ hiểu khi đóng một vùng tương tác:

```text
Người dùng yêu cầu đóng panel
             │
             ▼
Xác định panel sẽ không còn hoạt động
             │
             ▼
Focus đang ở trong panel?
        ┌────┴────┐
        │         │
       Có        Không
        │         │
        ▼         │
Chuyển focus       │
đến nút mở hoặc    │
đích hợp lý        │
        └────┬────┘
             │
             ▼
Ẩn panel bằng hidden/cơ chế đúng
             │
             ▼
Cập nhật aria-expanded/trạng thái
             │
             ▼
Kiểm tra Tab và accessibility tree
```

**Thứ tự rất quan trọng.** Nếu bạn ẩn vùng trước, việc gọi `focus()` trên một hậu duệ vừa bị ẩn có thể không hoạt động. Khi đó trình duyệt có thể đưa focus về `body` hoặc vị trí khác không rõ ràng.

### 9.1. Mẫu đóng panel đơn giản

```js
function closePanel(panel, trigger) {
  if (!panel || !trigger) return;

  if (panel.contains(document.activeElement)) {
    trigger.focus();
  }

  panel.hidden = true;
  trigger.setAttribute("aria-expanded", "false");
  trigger.textContent = "Hiện thông tin";
}
```

Hàm này phù hợp khi:

- `trigger` là một nút đang hiển thị, còn trong DOM, có thể focus.
- Nút nằm **ngoài** panel.
- Panel là một vùng đơn giản có thể dùng `hidden` để đóng.
- Trạng thái mở/đóng của giao diện được quản lý ở một nơi.

Nếu trigger đã bị xóa khỏi DOM hoặc tự bị ẩn, phải chọn **đích focus khác có ý nghĩa**.

### 9.2. Nếu focus ở ngoài panel?

Trong đa số trường hợp, không cần chuyển focus chỉ vì đóng một panel khi người dùng đang làm việc ở nơi khác. Tránh gọi `trigger.focus()` vô điều kiện vì nó có thể giật focus khỏi một trường nhập mà người dùng đang điền.

### 9.3. Không thay `panel.hidden = true` bằng `aria-hidden = true`

Không nên:

```js
panel.setAttribute("aria-hidden", "true");
```

Đoạn này chỉ yêu cầu thay đổi công bố trợ năng, không tự đóng panel hay chặn các liên kết con. Nếu panel cần biến mất, hãy thay **trạng thái hiển thị và tương tác thực tế**.

## 10. Ví dụ hoàn chỉnh: menu phụ mở/đóng mà không bỏ quên focus

Đây là một ví dụ **progressive enhancement**: khi JavaScript không chạy, các liên kết vẫn hiển thị; khi script hoạt động, người dùng có thể thu gọn menu bằng nút.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Menu phụ có quản lý focus | WEB_HTML</title>

  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
    }

    button, a {
      font: inherit;
    }

    :focus-visible {
      outline: 3px solid #0757ba;
      outline-offset: 3px;
    }

    /* Chỉ áp dụng bố cục khi panel không có hidden. */
    #lesson-links:not([hidden]) {
      display: grid;
      gap: 0.75rem;
      margin-block: 1rem;
    }
  </style>
</head>

<body>
  <main>
    <h1>Tài liệu HTML</h1>
    <p>Chọn một liên kết để học tiếp.</p>

    <nav aria-label="Điều hướng bài học">
      <button
        id="links-toggle"
        type="button"
        aria-controls="lesson-links"
        aria-expanded="true"
        hidden>
        Ẩn liên kết
      </button>

      <div id="lesson-links">
        <a href="/html/co-ban">HTML cơ bản</a>
        <a href="/html/bieu-mau">Biểu mẫu</a>
        <a href="/html/kha-nang-tiep-can">Khả năng tiếp cận</a>
      </div>
    </nav>

    <p>
      <a href="/html">Xem toàn bộ khóa học</a>.
    </p>
  </main>

  <script>
    const toggle = document.querySelector("#links-toggle");
    const links = document.querySelector("#lesson-links");

    function setLinksOpen(open) {
      if (!toggle || !links) return;

      if (!open && links.contains(document.activeElement)) {
        toggle.focus();
      }

      links.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
      toggle.textContent = open ? "Ẩn liên kết" : "Hiện liên kết";
    }

    if (toggle && links) {
      toggle.addEventListener("click", () => {
        setLinksOpen(links.hidden);
      });

      links.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && !links.hidden) {
          event.preventDefault();
          setLinksOpen(false);
        }
      });

      // Chỉ hiện nút sau khi hành vi điều khiển đã được gắn.
      toggle.hidden = false;
    }
  </script>
</body>
</html>
```

### 10.1. Khi JavaScript chưa tải hoặc bị tắt

- Nút “Ẩn liên kết” mang `hidden` nên không xuất hiện như một nút vô dụng.
- Các liên kết thật đã nằm trong HTML và **hiển thị**.
- Người dùng có thể điều hướng đến tài liệu mà không phải chờ script.

### 10.2. Khi người dùng đóng menu

- Script đặt `links.hidden = true`.
- Các liên kết bên trong không còn là điểm Tab thông thường.
- `aria-expanded="false"` được cập nhật để phản ánh trạng thái thu gọn.
- Nếu focus ở bên trong vùng liên kết, nó được chuyển đến nút điều khiển **trước khi** vùng bị ẩn.

### 10.3. Vì sao CSS dùng `:not([hidden])`?

Một quy tắc có độ ưu tiên cao như:

```css
#lesson-links {
  display: grid;
}
```

có thể ghi đè kiểu ẩn từ thuộc tính `hidden` trong một số cấu hình cascade. Khi đó thuộc tính DOM có thể báo “ẩn” nhưng panel vẫn hiển thị.

Sử dụng:

```css
#lesson-links:not([hidden]) {
  display: grid;
}
```

giúp bảo đảm quy tắc hiển thị grid **chỉ áp dụng ở trạng thái mở**. Trong dự án thật, hãy kiểm tra thêm stylesheet chung để không có quy tắc khác ép hiển thị phần tử đang hidden.

### 10.4. Nếu người dùng nhấn Escape khi focus nằm trong panel

Handler `keydown` chuyển focus về nút và đóng panel. Đây là **hành vi bổ sung của ví dụ**, không phải yêu cầu bắt buộc cho mọi nhóm liên kết. Hành vi mở/đóng vẫn hoạt động bằng cách kích hoạt nút; bàn phím có đường sử dụng rõ ràng.

### 10.5. Những giới hạn cần nói rõ

- Các đường dẫn `/html/...` là URL minh họa và cần được website thật triển khai.
- Mã chỉ xử lý một panel đơn giản, không phải menu ứng dụng theo mô hình ARIA `menu`.
- Nếu ứng dụng có animation, thao tác ngoài vùng hoặc responsive layout phức tạp, cần quản lý thêm trạng thái và kiểm thử focus.
- Không tự thêm `role="menu"` hay các phím điều hướng kiểu desktop menu cho danh sách liên kết web thông thường nếu không triển khai đầy đủ mô hình tương tác đó.

## 11. Hộp thoại: nguy cơ lớn khi ẩn cả nền trang bằng `aria-hidden`

Một lỗi thường xuất hiện khi nhóm phát triển tự làm modal:

```html
<body>
  <main id="page-content">
    <button id="open-modal">Mở hộp thoại</button>
    <p>Nội dung trang.</p>
  </main>

  <div id="modal">
    <h2>Hộp thoại</h2>
    <button id="modal-close">Đóng</button>
  </div>
</body>
```

Và script:

```js
document.body.setAttribute("aria-hidden", "true");
```

Nếu modal cũng nằm trong `body`, đoạn này có thể **ẩn luôn modal** khỏi accessibility tree. Việc đặt `aria-hidden="false"` cho nút đóng hay modal con **không khắc phục được một tổ tiên đang bị `aria-hidden="true"`**.

### 11.1. Focus đang ở đâu khi mở modal?

Trước khi mở, focus thường ở nút **Mở hộp thoại** thuộc vùng nội dung nền.

Nếu tự đặt `aria-hidden="true"` cho `main` **ngay trong lúc nút mở đang focus**, bạn tạo ra tình huống ẩn một tổ tiên của phần tử đang focus.

Nếu sau đó quên chuyển focus vào hộp thoại, người dùng vẫn ở nền bị ẩn khỏi công nghệ hỗ trợ.

### 11.2. Ưu tiên `dialog.showModal()` cho modal đúng nghĩa

```html
<p>
  <a href="/chinh-sach">
    Đọc chính sách trên trang riêng
  </a>
</p>

<button id="open-policy" type="button" hidden>
  Xem tóm tắt chính sách
</button>

<dialog id="policy-dialog" aria-labelledby="policy-heading">
  <h2 id="policy-heading">Tóm tắt chính sách</h2>
  <p>
    Kiểm tra mục đích sử dụng dữ liệu trước khi gửi biểu mẫu.
  </p>
  <p><a href="/chinh-sach">Đọc đầy đủ</a></p>

  <form method="dialog">
    <button type="submit">Đóng hộp thoại</button>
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

### 11.3. Cơ chế modal gốc giải quyết điều gì?

Khi `showModal()` được sử dụng theo đúng điều kiện, trình duyệt có cơ chế đưa dialog vào lớp hiển thị phù hợp và **làm nội dung ngoài modal không thể tương tác theo mô hình modal**. Điều này giảm nhu cầu viết thủ công `aria-hidden` trên từng phần của trang.

Tuy vậy, vẫn cần kiểm tra:

1. Hộp thoại có **tên truy cập** từ tiêu đề không?
2. Focus ban đầu có hợp lý khi mở?
3. Có nút đóng rõ ràng và thao tác Escape khi phù hợp?
4. Focus có quay về nút mở hoặc một vị trí có nghĩa sau khi đóng?
5. Có thể cuộn và đọc nội dung dài trên thiết bị nhỏ?
6. Khi API không hỗ trợ hoặc script không chạy, **liên kết tới trang chính sách** có còn hoạt động?

### 11.4. `dialog open` không phải modal

```html
<dialog open>
  <p>Hộp thoại đang hiển thị không modal.</p>
</dialog>
```

Thuộc tính `open` thể hiện dialog đang mở **không modal**. Nó không tự tương đương việc gọi `showModal()` và không bảo đảm nền trang bị ngăn tương tác giống modal.

### 11.5. Không dùng `method="dialog"` để thay POST nghiệp vụ

```html
<form method="dialog">
  <button type="submit">Đóng</button>
</form>
```

Đây là cơ chế đóng dialog, không tự gửi một yêu cầu lưu/xóa dữ liệu tới máy chủ. Với hành động nhạy cảm, vẫn cần form/endpoint phù hợp, kiểm tra quyền và bảo vệ chống gửi giả mạo. **Ẩn hay đóng dialog không xác nhận giao dịch đã hoàn tất.**

## 12. Animation: làm mờ trước khi ẩn có thể tạo “focus vô hình”

Một thiết kế có hiệu ứng đóng:

```css
.panel {
  transition: opacity 200ms ease;
}

.panel.is-closing {
  opacity: 0;
}
```

Khi panel đang mờ dần, nó vẫn có thể nhận focus. Nếu đồng thời gắn `aria-hidden="true"`, công nghệ hỗ trợ có thể không đọc được vùng trong khi người dùng vẫn có thể thao tác.

### 12.1. Cách nghĩ đúng khi đóng có hiệu ứng

Nếu panel phải ngừng tương tác ngay:

1. Xác định focus có đang trong panel không.
2. Chuyển focus tới điểm đến hợp lý khi cần.
3. Cho panel ngừng nhận tương tác bằng cơ chế phù hợp, chẳng hạn `inert` trong giai đoạn animation.
4. Khi kết thúc hiệu ứng, đặt `hidden` hoặc loại khỏi rendering nếu panel không nên còn hiện.
5. Khi mở lại, loại trạng thái ẩn/inert theo thứ tự có kiểm soát rồi khôi phục tương tác.

**Không dùng `aria-hidden` làm biện pháp chặn tương tác**, vì nó không có tác dụng đó.

### 12.2. Ví dụ trạng thái chuyển tiếp minh họa

```js
function beginClose(panel, trigger) {
  if (!panel || !trigger) return;

  if (panel.contains(document.activeElement)) {
    trigger.focus();
  }

  // Không cho tương tác với panel trong quá trình làm mờ.
  panel.inert = true;
  panel.classList.add("is-closing");

  // Ở ứng dụng thật, xử lý transitionend và cả trường hợp
  // không có transition (reduced motion, CSS tải lỗi),
  // rồi đặt panel.hidden = true để kết thúc trạng thái.
}
```

Đoạn trên **chưa phải giải pháp animation hoàn chỉnh**. Nếu thiếu bước kết thúc, panel có thể nằm ở trạng thái inert nhưng vẫn tồn tại trong bố cục. Khi không cần hiệu ứng, dùng `hidden` trực tiếp thường ít rủi ro hơn.

### 12.3. `prefers-reduced-motion` cũng quan trọng

Người dùng có thể yêu cầu giảm chuyển động. Nếu mã chỉ đợi `transitionend` để ẩn panel, nhưng CSS giảm chuyển động bỏ transition, sự kiện có thể không xuất hiện như dự kiến.

Vì vậy một hệ thống animation thực tế phải có **đường hoàn tất trạng thái không phụ thuộc tuyệt đối vào hiệu ứng**. Đừng để tính năng accessibility làm giao diện bị kẹt ở panel mờ nhưng vẫn đang hoạt động.

## 13. Form nhiều bước: không giấu trường đang focus bằng ARIA

Giả sử người dùng điền bước 1, nhấn **Tiếp tục**, rồi ứng dụng chuyển sang bước 2.

Nếu script chỉ:

```js
step1.setAttribute("aria-hidden", "true");
step2.setAttribute("aria-hidden", "false");
```

thì bước 1 có thể vẫn hiển thị, còn các trường trong bước 1 vẫn focusable. Nút **Tiếp tục** lúc vừa nhấn có thể vẫn là `document.activeElement` bên trong vùng vừa bị ẩn khỏi accessibility tree.

### 13.1. Dùng trạng thái hiển thị thật

Ví dụ cấu trúc:

```html
<section id="step-1" aria-labelledby="step-1-title">
  <h2 id="step-1-title">Bước 1: Thông tin liên hệ</h2>
  <label for="email">Email</label>
  <input id="email" name="email" type="email">
  <button id="next-step" type="button" hidden>
    Tiếp tục
  </button>
</section>

<section id="step-2" aria-labelledby="step-2-title" hidden>
  <h2 id="step-2-title" tabindex="-1">
    Bước 2: Kiểm tra dữ liệu
  </h2>
  <p>Kiểm tra thông tin trước khi xác nhận.</p>
</section>
```

Trong ví dụ này, bước 2 bị ẩn cho tới khi có hành vi chuyển bước; nút **Tiếp tục** ban đầu ẩn để tránh một điều khiển không hoạt động nếu JS không chạy. Nhưng **để quy trình thực sự dùng được khi không có JS**, trang cần một form gửi sang bước 2 do máy chủ xử lý, hoặc một đường điều hướng tương đương. Đoạn này chỉ minh họa trạng thái các vùng.

### 13.2. Thứ tự chuyển bước bằng script

Pseudocode:

```js
function showStepTwo(step1, step2, heading) {
  if (!step1 || !step2 || !heading) return;

  step2.hidden = false; // Đích sắp nhận focus phải hiện trước.
  heading.focus();      // Đưa focus đến ngữ cảnh mới.
  step1.hidden = true;  // Giờ mới ẩn bước cũ.
}
```

Điểm mạnh của thứ tự này:

- Focus được đưa tới **tiêu đề của bước mới** có `tabindex="-1"`.
- Bước cũ không bị ẩn khi focus vẫn còn bên trong.
- Trường của bước cũ không còn điểm Tab trong giai đoạn bước 2.
- Không cần `aria-hidden` cho những vùng đã có `hidden`.

### 13.3. Không đánh đồng “giấu bước” với “xóa dữ liệu”

Khi bước cũ bị `hidden`, các giá trị input trong DOM có thể vẫn được giữ. Tuy nhiên, cách gửi form và điều kiện hợp lệ còn phụ thuộc kiến trúc: các điều khiển `required` bị ẩn trong một form duy nhất có thể ảnh hưởng kiểm tra trước khi submit.

Nếu quy trình nhiều bước, cần quyết định rõ bước nào được gửi, trường nào được kiểm tra và dữ liệu nào được máy chủ giữ. Không tự suy rằng `hidden` làm input bị loại khỏi dữ liệu gửi hoặc ràng buộc kiểm tra.

## 14. Toast, thông báo trạng thái và vùng live region

Một thông báo “Đã lưu bản nháp” có thể cần được công bố khi trạng thái thay đổi.

Không nên:

```html
<p id="save-status"
   role="status"
   aria-hidden="true">
  Đã lưu bản nháp.
</p>
```

Dù đoạn văn nhìn thấy, `aria-hidden="true"` có thể ngăn công nghệ hỗ trợ nhận biết nó như một vùng trạng thái.

### 14.1. Một vùng trạng thái nhìn thấy

```html
<p id="save-status" role="status">
  Chưa lưu thay đổi.
</p>
```

```js
const status = document.querySelector("#save-status");

function reportSaveSuccess() {
  if (status) {
    status.textContent = "Đã lưu bản nháp.";
  }
}
```

**Chỉ gọi khi thật sự lưu thành công.** Thông báo giao diện không thay cho xác nhận từ máy chủ.

### 14.2. Văn bản chỉ dành cho trình đọc màn hình

Khi giao diện đã có cách hiển thị trạng thái tương đương nhưng cần thông báo bổ trợ cho công nghệ hỗ trợ, có thể dùng lớp `visually-hidden` thay vì `aria-hidden`:

```html
<p id="screenreader-status"
   class="visually-hidden"
   role="status"></p>
```

Nếu vùng còn trong accessibility tree và được tạo trước lúc cập nhật, thông báo có thể được công bố khi `textContent` thay đổi theo cơ chế live region. Hành vi thực tế còn tùy công nghệ hỗ trợ và thời điểm cập nhật.

### 14.3. Tại sao không giấu lỗi quan trọng?

Thông báo như “Email chưa đúng định dạng” có ích cho **tất cả người dùng**, không chỉ trình đọc màn hình. Hãy hiển thị lỗi bằng văn bản và nối nó với trường bằng `aria-describedby` khi phù hợp; không đặt `aria-hidden="true"` lên thông báo lỗi.

## 15. Icon trang trí: trường hợp `aria-hidden` thường phù hợp

`aria-hidden="true"` rất hữu ích khi **nội dung không cần được công bố riêng** vì đã có văn bản diễn đạt đúng chức năng.

Ví dụ:

```html
<button type="submit">
  <span aria-hidden="true">✓</span>
  Hoàn tất đăng ký
</button>
```

Ở đây:

- Nút vẫn xuất hiện và có tên truy cập “Hoàn tất đăng ký”.
- Biểu tượng dấu tick chỉ là trang trí, nên có thể bị loại khỏi công bố riêng.
- Không có điều khiển focusable bên trong phần tử `span` đang được `aria-hidden`.

### 15.1. SVG trong nút có văn bản

```html
<button type="button">
  <svg
    viewBox="0 0 24 24"
    width="20"
    height="20"
    aria-hidden="true"
    focusable="false">
    <path d="M5 12h14M13 6l6 6-6 6"
          fill="none"
          stroke="currentColor"
          stroke-width="2"/>
  </svg>
  Xem chi tiết
</button>
```

Đúng chủ đích là **ẩn icon**, không ẩn nút.

### 15.2. Nút chỉ có icon

Nếu giao diện thật sự chỉ có icon, nút vẫn phải có **accessible name**. Có thể dùng `aria-label`:

```html
<button type="button" aria-label="Đóng thông báo">
  <span aria-hidden="true">×</span>
</button>
```

Nhưng người dùng nhìn màn hình cũng cần hiểu icon. Với hành động quan trọng, nhãn chữ **hiển thị** thường rõ ràng hơn:

```html
<button type="button">
  <span aria-hidden="true">×</span>
  Đóng thông báo
</button>
```

### 15.3. `alt=""` cho ảnh trang trí cũng là lựa chọn gốc

```html
<button type="submit">
  <img src="/images/search.svg" alt="" width="20" height="20">
  Tìm kiếm
</button>
```

Với một ảnh thuần trang trí trong nút có chữ, `alt=""` là phương án HTML tự nhiên; không cần thêm `aria-hidden` chỉ để che một tên ảnh trùng lặp. Nếu ảnh mang thông tin không có ở chữ xung quanh, cần nội dung thay thế thực sự.

## 16. Khi nội dung được tham chiếu để tính tên truy cập: ngoại lệ cần hiểu đúng

Có một điểm dễ gây hiểu lầm: nội dung bị ẩn có thể **đóng góp văn bản** vào tên hoặc mô tả truy cập của một phần tử khác khi được **tham chiếu rõ** bằng `aria-labelledby` hay `aria-describedby`, theo quy tắc tính accessible name/description.

Ví dụ minh họa:

```html
<p id="extra-name" hidden>Đăng ký tài khoản</p>

<button type="button" aria-labelledby="extra-name">
  <span aria-hidden="true">+</span>
</button>
```

Trong một số quy tắc tính tên, văn bản của phần tử bị ẩn nhưng **được tham chiếu trực tiếp** có thể được sử dụng để đặt tên nút. Tuy nhiên:

1. Điều đó không có nghĩa `#extra-name` được công bố như một đoạn văn thông thường trong cây khả năng tiếp cận.
2. Không có nghĩa mọi nội dung mang `aria-hidden="true"` đều được trình đọc màn hình đọc như bình thường.
3. **Không hợp thức hóa** việc đặt `aria-hidden="true"` lên chính nút hoặc tổ tiên đang chứa focus.
4. Nếu có thể, nhãn chữ hiển thị hoặc `aria-label` được thiết kế phù hợp có thể đơn giản và dễ kiểm tra hơn.

Đừng dùng ngoại lệ tính tên như “mẹo” để vượt qua một vùng bị ẩn sai. Vấn đề gốc vẫn là **cấu trúc và trạng thái focus**.

## 17. `role="presentation"` và `aria-hidden` không giống nhau

Một số người dùng `role="presentation"` hoặc `role="none"` để “ẩn” phần tử.

```html
<ul role="presentation">
  <li>Mục A</li>
  <li>Mục B</li>
</ul>
```

Tùy ngữ cảnh và quy tắc ARIA, vai trò trình bày có thể làm mất ngữ nghĩa danh sách của container, nhưng **không tự xóa toàn bộ văn bản Mục A/Mục B khỏi thông tin tiếp cận**.

So sánh:

- `role="presentation"`: chủ yếu xử lý **vai trò ngữ nghĩa** của phần tử trong trường hợp được phép.
- `aria-hidden="true"`: yêu cầu loại phần tử và cây con khỏi **công bố trợ năng**.
- `hidden`: điều khiển **trạng thái hiển thị** theo HTML và thường loại khỏi công bố/Tab.

Vì thế, không dùng `role="presentation"` để chữa lỗi focus đang ở trong vùng `aria-hidden`. Nếu HTML đã có ngữ nghĩa phù hợp, cũng không nên loại bỏ ngữ nghĩa ấy một cách tùy ý.

## 18. Khi giao diện responsive làm ẩn vùng đang chứa focus

Lỗi không chỉ xảy ra khi người dùng bấm nút Đóng. Giả sử desktop có sidebar chứa liên kết, còn mobile ẩn sidebar:

```css
@media (max-width: 40rem) {
  .desktop-sidebar {
    display: none;
  }
}
```

Nếu người dùng đang focus một liên kết trong sidebar rồi thay đổi kích thước cửa sổ khiến media query áp dụng, focus có thể bị ảnh hưởng. Nếu ứng dụng dùng **`aria-hidden="true"` thay vì ẩn thật**, các liên kết cũng có thể còn trong thứ tự Tab của giao diện mobile.

### 18.1. Thiết kế tốt hơn: chuyển vị trí hoặc có đường tương đương

Nếu sidebar chứa thông tin thiết yếu, cân nhắc:

- Đưa nội dung đó vào vùng chính.
- Dùng CSS để chuyển sidebar xuống sau nội dung thay vì loại bỏ hoàn toàn.
- Cung cấp nút mở menu mobile với panel có `hidden`/trạng thái focus đúng.
- Giữ đường liên kết dẫn tới cùng chức năng trong điều hướng mobile.

### 18.2. Kiểm thử thay đổi viewport khi đang focus

1. Đặt focus vào một liên kết trong sidebar.
2. Thu nhỏ viewport qua mốc media query.
3. Kiểm tra phần tử còn nhìn thấy hay đã bị ẩn.
4. Quan sát `document.activeElement`.
5. Nhấn Tab xem focus đi tới đâu.
6. Kiểm tra accessibility tree có còn công bố điều khiển vô hình không.
7. Nếu cần, thiết kế chuyển focus có chủ đích khi layout thay đổi.

Không chỉ thử tải trang ở kích thước mobile từ đầu; **thời điểm thay đổi trạng thái** cũng có thể tạo lỗi.

## 19. SPA và thay đổi DOM bất đồng bộ: focus có thể bị bỏ lại

Trong ứng dụng có thành phần được tạo và hủy liên tục, một callback mạng có thể:

- Xóa nút mà người dùng đang focus.
- Chuyển panel sang trạng thái hidden.
- Thay route sang màn hình mới.
- Mở modal từ một nút rồi xóa nút mở.
- Đặt `aria-hidden` trong khi quá trình render chưa tạo đích focus mới.

### 19.1. Đừng giả định framework tự giải quyết focus

Một component render đúng hình ảnh vẫn có thể tạo trải nghiệm khó dùng nếu focus mất hoặc accessibility tree cập nhật không nhất quán với vị trí người dùng.

Khi chuyển màn hình, cần xác định:

1. **Đích focus mới là gì?** Ví dụ heading của màn hình mới.
2. **Đích đã có trong DOM và hiển thị chưa?**
3. **Vùng cũ có còn chứa focus không?**
4. **Vùng cũ được ẩn bằng cách nào?**
5. **Sau chuyển trạng thái, trình đọc màn hình có hiểu ngữ cảnh mới không?**

### 19.2. Ví dụ khi xóa một thông báo

Người dùng đang focus nút Đóng ở thông báo. Sau khi đóng, ứng dụng xóa cả thông báo khỏi DOM. Nên chọn một vị trí còn tồn tại như heading của vùng chính hoặc nút đã mở thông báo, **tùy ngữ cảnh**, trước khi xóa nút đang focus.

Pseudocode:

```js
function dismissNotice(notice, returnTarget) {
  if (!notice) return;

  if (
    notice.contains(document.activeElement) &&
    returnTarget &&
    returnTarget.isConnected
  ) {
    returnTarget.focus();
  }

  notice.remove();
}
```

Ví dụ này giả định `returnTarget` đang hiển thị và focusable. Nếu không có đích phù hợp, cần xây phương án khác; **không gọi `focus()` lên một nút đã bị ẩn hoặc bị tháo khỏi DOM**.

### 19.3. Cần xử lý sự kiện phát sinh muộn

Một request có thể trả về sau khi người dùng đã chuyển trang. Callback cũ không được tự ý gắn `aria-hidden="true"` lên vùng mới hoặc đưa focus quay về một phần tử đã hết liên quan.

Trong ứng dụng thật, cần kiểm tra trạng thái màn hình/giao dịch còn hợp lệ trước khi áp dụng kết quả bất đồng bộ. Bài học không triển khai toàn bộ bộ định tuyến, nhưng nguyên tắc focus vẫn giữ nguyên.

## 20. Khi JavaScript hoặc CSS lỗi: đừng để lại nút không dùng được

Một mẫu rủi ro:

```html
<button id="open-help" type="button">
  Xem hướng dẫn
</button>

<div id="help" aria-hidden="true">
  <h2>Hướng dẫn</h2>
  <p>Thông tin cần thiết để hoàn tất biểu mẫu.</p>
</div>
```

Nếu JavaScript không chạy, nút có thể không mở được gì. Nội dung có thể vẫn nhìn thấy nhưng bị yêu cầu ẩn khỏi công nghệ hỗ trợ. Đây là **một trạng thái xấu cho cả hai đường sử dụng**.

### 20.1. Nền tảng HTML trước

```html
<section aria-labelledby="help-title">
  <h2 id="help-title">Hướng dẫn</h2>
  <p>
    Điền email và kiểm tra thông tin trước khi gửi.
  </p>
  <p>
    <a href="/huong-dan">Đọc hướng dẫn đầy đủ</a>.
  </p>
</section>
```

Người dùng nhận được nội dung cốt lõi kể cả khi không có JavaScript.

### 20.2. Chỉ bật điều khiển nâng cao khi đã sẵn sàng

Nếu muốn mở/đóng thêm một khối thông tin, có thể dùng `details`:

```html
<details>
  <summary>Xem ví dụ điền biểu mẫu</summary>
  <p>
    Họ tên và email nên được kiểm tra trước khi gửi.
  </p>
</details>
```

Hoặc xây menu tăng cường từ nội dung vốn đã hiển thị như ví dụ ở mục 10. Khi script không chạy, không được để một nút chết làm đường truy cập duy nhất.

### 20.3. CSS không được làm mâu thuẫn trạng thái `hidden`

Nếu stylesheet ghi đè `[hidden]` bằng `display:block`, một panel bị yêu cầu ẩn có thể vẫn hiển thị. Người nhìn màn hình vẫn thấy nó, nhưng accessibility tree và focus có thể không phù hợp với ý định. Hãy giữ CSS và trạng thái HTML thống nhất.

### 20.4. Không dùng `noscript` như bảo đảm duy nhất

`noscript` có thể hiện thông báo khi scripting bị vô hiệu hóa, nhưng không xử lý mọi trường hợp **script bật nhưng tải lỗi hoặc ném exception**. Nội dung và liên kết quan trọng cần có trong HTML nền tảng.

## 21. Kiểm tra lỗi trong DevTools

### 21.1. Elements: kiểm tra DOM và thuộc tính

Trong DevTools → **Elements**, tìm vùng nghi vấn và kiểm tra:

- Có `aria-hidden="true"` trên chính phần tử không?
- Có tổ tiên nào đang `aria-hidden="true"` không?
- Phần tử đang có `hidden`, `inert` hoặc `disabled` không?
- CSS thực tế là `display:none`, `visibility:hidden` hay `opacity:0`?
- Có `tabindex` và các hậu duệ `button`, `a href`, `input` không?
- Nếu là panel, `aria-expanded` có khớp trạng thái mở/đóng không?

Không dừng ở việc thấy thuộc tính trong DOM. Mục tiêu là kiểm tra **cả hệ thống trạng thái**.

### 21.2. Console: có đang giấu chính focus không?

```js
const focused = document.activeElement;

const hiddenAncestor = focused?.closest('[aria-hidden="true"]');

console.log("Focus hiện tại:", focused);
console.log("Tổ tiên bị ẩn bằng ARIA:", hiddenAncestor);
```

Đoạn mã giúp phát hiện một tình huống thường gặp: **phần tử đang focus nằm trong một vùng bị `aria-hidden=true`**. Nếu chính phần tử focus cũng mang `aria-hidden`, `closest` cũng có thể tìm thấy nó.

**Giới hạn:** với shadow DOM, iframe và trường hợp focus phức tạp, việc kiểm tra cần mở rộng theo cấu trúc thật. Câu lệnh không thay được kiểm thử accessibility tree.

### 21.3. Console: liệt kê hậu duệ có vẻ focusable

```js
const region = document.querySelector('[aria-hidden="true"]');

if (region) {
  const candidates = region.querySelectorAll(
    'a[href], button, input, select, textarea, ' +
    '[tabindex], [contenteditable]'
  );

  console.table(
    [...candidates].map((element) => ({
      tag: element.tagName.toLowerCase(),
      id: element.id,
      tabindex: element.getAttribute("tabindex"),
      disabled: "disabled" in element ? element.disabled : false
    }))
  );
}
```

Danh sách trên là **ứng viên cần kiểm tra**, không phải kết luận mọi phần tử đều có thể Tab tới. Khả năng Tab còn phụ thuộc CSS, thuộc tính disabled, inert, shadow DOM, thứ tự điều hướng và các điều kiện khác.

Nếu có nút hoặc liên kết đang hoạt động trong vùng `aria-hidden="true"`, đó là tín hiệu cần xem lại cấu trúc.

### 21.4. Theo dõi thay đổi focus khi kiểm thử

```js
document.addEventListener("focusin", (event) => {
  const node = event.target;
  console.log("Focus:", node);

  if (
    node instanceof Element &&
    node.closest('[aria-hidden="true"]')
  ) {
    console.warn("Focus đang nằm trong vùng aria-hidden.");
  }
});
```

Mã này dùng trong **môi trường thử nghiệm/Console**; không cần để lại vĩnh viễn trong sản phẩm. Nó giúp phát hiện các chuyển động focus bất ngờ khi đóng menu hoặc mở dialog.

### 21.5. Không tin tuyệt đối một cảnh báo của trình duyệt

Một số trình duyệt có thể cảnh báo khi một thao tác đặt `aria-hidden` sẽ làm ẩn phần tử đang nhận focus. Nhưng:

- Không phải môi trường nào cũng phát cùng cảnh báo.
- Không phải mọi trường hợp focusable hậu duệ đều tạo cảnh báo ngay.
- Không có cảnh báo **không có nghĩa** cấu trúc đã đúng.
- Việc trình duyệt có cơ chế bảo vệ trong một tình huống không thay yêu cầu thiết kế focus.

Hãy kiểm tra bằng bàn phím và cây khả năng tiếp cận, không chỉ bằng Console.

## 22. Accessibility tree và trình đọc màn hình: kiểm tra điều gì?

Trong DevTools → **Accessibility**, chọn vùng hoặc nút liên quan và kiểm tra:

1. **Role:** đó có thật là nút, liên kết, trường nhập, dialog hoặc heading không?
2. **Accessible name:** có tên nói rõ chức năng không?
3. **State:** có expanded/collapsed, disabled, invalid tương ứng không?
4. **Presence:** phần tử có mặt hay bị loại khỏi tree đúng với ý định không?
5. **Focus:** công nghệ hỗ trợ có công bố được điều khiển đang focus không?
6. **Quan hệ:** `aria-controls`, `aria-describedby`, `aria-labelledby` có trỏ đúng ID không?
7. **Thứ tự đọc:** khi panel đóng/mở, nội dung có xuất hiện trong đúng ngữ cảnh không?
8. **Khôi phục:** sau khi đóng dialog/menu, người dùng có nhận ra mình đang ở đâu không?

### 22.1. Một kịch bản kiểm thử bằng bàn phím

1. Mở trang và chỉ dùng bàn phím.
2. Tab đến nút **Mở menu**.
3. Kích hoạt nút.
4. Tab vào một liên kết trong menu.
5. Đóng menu bằng tương tác được thiết kế, ví dụ Escape.
6. Xác nhận focus trở về nút mở hoặc một đích hợp lý.
7. Nhấn Tab tiếp; không được đi vào các liên kết ẩn.
8. Mở lại; các liên kết phải trở lại đúng thứ tự.
9. Tắt JavaScript rồi tải lại; các liên kết nền tảng vẫn dùng được nếu thiết kế cam kết progressive enhancement.
10. Lặp lại với trình đọc màn hình trong tổ hợp trình duyệt được hỗ trợ.

### 22.2. Kiểm thử bằng chuột chưa đủ

Một menu có thể đóng bằng click và không nhìn thấy gì sai, nhưng người dùng bàn phím vẫn gặp các điểm Tab vô hình. Ngược lại, một giao diện có thể hiện đúng bằng mắt nhưng tên/role bị mất vì `aria-hidden`.

Cần thử **nhiều phương thức tương tác**, không chỉ nhấn chuột trên một trình duyệt.

### 22.3. Kiểm tra khi tăng zoom và trên màn hình nhỏ

Khi viewport thay đổi, panel có thể bị che hoặc chuyển trạng thái. Hãy xem focus có còn thấy được không và những điều khiển cũ có bị loại khỏi thứ tự Tab đúng lúc không.

Accessibility tree đúng về tên chưa đủ nếu nút Đóng bị cắt ngoài màn hình hoặc lớp phủ ngăn thao tác.

## 23. Bảng quyết định nhanh: nên dùng kỹ thuật nào?

| Nhiệm vụ | Cách tiếp cận ưu tiên | Không nên làm |
| --- | --- | --- |
| Icon chỉ trang trí cạnh chữ nút | `aria-hidden="true"` trên icon hoặc `alt=""` cho ảnh trang trí | `aria-hidden` trên cả nút |
| Menu đã đóng và không được tương tác | `hidden`/cơ chế đóng thực sự | Chỉ `aria-hidden="true"` |
| Panel cần hiện nhưng tạm không được thao tác | `inert` khi phù hợp, kèm giải thích trạng thái | Dùng `opacity:0` để giả chặn |
| Modal | `dialog.showModal()` khi phù hợp | `aria-hidden="true"` trên cả `body` |
| Văn bản bổ trợ chỉ cho công nghệ hỗ trợ | Lớp `visually-hidden` có kiểm thử | `display:none` để mong vẫn được đọc |
| Thông báo chưa xuất hiện | `hidden` rồi bật khi cần | Nội dung lỗi ẩn bằng ARIA nhưng vẫn hiện màu đỏ |
| Đóng một vùng đang chứa focus | Chuyển focus đến đích hợp lý rồi ẩn thực sự | Gắn `aria-hidden` trong khi focus còn bên trong |
| Link bỏ qua điều hướng | Ẩn thị giác khi chưa focus, hiện rõ khi focus | `display:none` từ đầu |
| Đổi bước form | Hiện bước mới, chuyển focus, ẩn bước cũ, giữ dữ liệu | Chỉ đổi `aria-hidden` trên từng bước |
| Nội dung bị mất nếu script lỗi | Render nội dung/đường đi HTML nền tảng | Phụ thuộc vào nút JS chết |

### 23.1. Đặt ba câu hỏi trước khi ẩn

1. **Người dùng có còn cần nhìn hoặc đọc nội dung không?**
2. **Người dùng có còn cần Tab, click hoặc nhập trong vùng đó không?**
3. **Focus hiện tại phải đi đâu sau khi thay trạng thái?**

Nếu chưa trả lời được cả ba, đừng vội chọn `aria-hidden`.

## 24. Những lỗi triển khai phổ biến

**“`aria-hidden=true` là cách ẩn menu đơn giản nhất.”** Không. Nó không ngăn Tab hoặc click. Menu đóng nên có trạng thái hiển thị/tương tác phù hợp.

**“Chỉ cần chuyển `aria-expanded=false` là menu tự thu gọn.”** Không. Trạng thái ARIA không tự thay đổi rendering hay focus.

**“Nếu nút vẫn nhận Tab, trình đọc màn hình sẽ tự hiểu từ DOM.”** Không nên dựa vào điều đó. Một nút trong vùng `aria-hidden` có thể không được công bố đúng cho công nghệ hỗ trợ.

**“`aria-hidden=false` ở con sẽ mở lại tổ tiên đang ẩn.”** Không. Trạng thái ẩn của tổ tiên không được đảo ngược đơn giản như thế.

**“Đặt `tabindex=-1` là hết nguy cơ.”** Không. Phần tử vẫn có thể focus bằng script và những hậu duệ khác có thể vẫn tương tác.

**“`pointer-events:none` ngăn cả bàn phím.”** Không. Nó không tự loại khỏi thứ tự Tab.

**“`opacity:0` tương đương `hidden`.”** Không. Trong suốt không đồng nghĩa mất vai trò hoặc không nhận focus.

**“Đã có `disabled` thì mọi phần tử con đều bị vô hiệu.”** Không. Hành vi disabled gốc chỉ áp dụng cho những điều khiển và quy tắc cụ thể.

**“Ẩn toàn bộ `body` rồi bật dialog là an toàn.”** Không. Dialog có thể nằm trong body và bị loại khỏi accessibility tree theo yêu cầu ẩn đó.

**“`dialog open` là modal.”** Không. Dùng `showModal()` cho hành vi modal gốc khi phù hợp.

**“Nếu trình duyệt có cảnh báo là nó sẽ tự sửa hết.”** Không. Cảnh báo chỉ là tín hiệu; không phải thiết kế focus.

**“Không thấy cảnh báo nghĩa là không có lỗi.”** Không. Hậu duệ focusable có thể thành vấn đề trong lần Tab kế tiếp.

**“Ẩn focus bằng ARIA giúp người dùng ít bị làm phiền.”** Không. Người dùng có thể mất ngữ cảnh, còn lỗi vẫn tồn tại.

**“Chỉ cần sửa DOM, không cần kiểm thử trên màn hình nhỏ.”** Không. CSS responsive có thể thay trạng thái và vị trí focus.

**“`aria-hidden` là công cụ bảo mật.”** Không. Nó không ngăn đọc source, gửi request hoặc sửa DOM. Máy chủ phải kiểm tra quyền và hành động.

**“Một vùng trạng thái có `role=status` luôn được đọc dù có `aria-hidden`.”** Không được bảo đảm. Vùng bị loại khỏi tree có thể không hoạt động như live region.

**“Ẩn nội dung trong lúc người dùng đang nhập thì trình duyệt sẽ tự lưu lại mọi thứ.”** Không có bảo đảm đó. Cần quản lý dữ liệu, trạng thái và khôi phục theo kiến trúc sản phẩm.

## 25. Bài tập thực hành

### Bài 1: Giải thích trạng thái của nút

Cho:

```html
<button id="save" aria-hidden="true">Lưu bản nháp</button>
```

Hãy phân tích bốn lớp: DOM, rendering, accessibility tree và thứ tự Tab. Giải thích vì sao đây là cấu trúc không phù hợp cho một nút đang hoạt động.

### Bài 2: Tổ tiên chứa focus

```html
<section id="notice">
  <p>Thao tác đã hoàn tất.</p>
  <button id="close" type="button">Đóng</button>
</section>
```

Người dùng đang focus `#close`. Script gọi:

```js
document.querySelector("#notice")
  ?.setAttribute("aria-hidden", "true");
```

Nêu rủi ro, viết biểu thức kiểm tra focus có nằm trong `#notice` hay không và đề xuất cách đóng thông báo an toàn.

### Bài 3: Sửa một menu chỉ ẩn bằng ARIA

```html
<nav id="menu" aria-hidden="true">
  <a href="/html">HTML</a>
  <a href="/css">CSS</a>
</nav>
```

Vì sao hai liên kết vẫn có thể gây vấn đề? Hãy thay trạng thái ẩn bằng thuộc tính phù hợp và nêu cách đồng bộ với nút `aria-expanded`.

### Bài 4: `tabindex="-1"` có đủ không?

Một lập trình viên đặt `tabindex="-1"` lên nút trong panel `aria-hidden="true"` rồi tuyên bố đã sửa xong. Hãy chỉ ra ít nhất ba lý do kết luận này chưa đủ.

### Bài 5: Lựa chọn kỹ thuật

Chọn giải pháp phù hợp cho:

1. Icon kính lúp trang trí bên cạnh chữ “Tìm kiếm”.
2. Panel chứa năm liên kết đã đóng.
3. Vùng nền tạm thời không được tương tác khi một modal đang mở.
4. Một đoạn chữ hướng dẫn chỉ ẩn về mặt thị giác nhưng cần công nghệ hỗ trợ đọc.
5. Thông báo lỗi chưa xảy ra.
6. Một nút đang focus mà ứng dụng muốn xóa khỏi trang.

Giải thích vì sao **không dùng cùng một `aria-hidden` cho cả sáu**.

### Bài 6: Chuyển focus rồi đóng panel

Viết hàm JavaScript nhận `panel` và `trigger` sao cho:

- Nếu focus đang trong panel, chuyển sang trigger.
- Panel được ẩn bằng `hidden`.
- `aria-expanded` trên trigger thành `false`.
- Không di chuyển focus vô lý khi nó đang nằm ngoài panel.

### Bài 7: Dialog và `body aria-hidden`

Một ứng dụng gọi:

```js
document.body.setAttribute("aria-hidden", "true");
dialog.setAttribute("open", "");
```

để mở một modal. Hãy nêu ít nhất bốn vấn đề và viết một cách mở modal gốc phù hợp hơn, kèm điều kiện kiểm tra API.

### Bài 8: Animation và inert

Một panel có CSS `opacity:0` trong 200ms khi đóng; nó chứa một link đang focus. Hãy trình bày **thứ tự xử lý** để người dùng không bị mắc kẹt tại link vô hình. Giải thích vai trò của `inert` trong giai đoạn animation và của `hidden` khi kết thúc.

### Bài 9: Thông báo lỗi bị ẩn nhầm

```html
<input id="email" type="email" aria-invalid="true">
<p id="error" aria-hidden="true">
  Email chưa đúng định dạng.
</p>
```

Hãy sửa HTML để input có nhãn, thông báo lỗi nhìn thấy và liên kết qua `aria-describedby`. Nêu khi nào cần cập nhật `aria-invalid`.

### Bài 10: Kiểm thử theo Tab

Viết một kịch bản kiểm thử với ít nhất sáu bước cho menu:

- Mở menu.
- Đi tới một liên kết bằng Tab.
- Đóng bằng Escape.
- Quan sát vị trí focus.
- Thử Tab sau khi đóng.
- Mở lại và truy cập liên kết.

Nêu cách DevTools hỗ trợ phát hiện focus nằm trong vùng `aria-hidden`.

### Bài 11: Form nhiều bước

Bước 1 chứa email và nút Tiếp tục, bước 2 chứa tiêu đề “Kiểm tra thông tin”. Script dự định gắn `aria-hidden=true` cho bước 1 và `aria-hidden=false` cho bước 2. Hãy đề xuất thứ tự chuyển trạng thái đúng hơn, chỉ ra rủi ro về focus và một yêu cầu khi JavaScript không chạy.

### Bài 12: Chẩn đoán lỗi mobile

Trên desktop một sidebar có liên kết hỗ trợ. Khi thu màn hình xuống dưới 640px, lập trình viên chỉ đặt `aria-hidden=true` lên sidebar nhưng vẫn giữ nó ở vị trí ngoài viewport bằng CSS transform. Hãy phân tích điều có thể xảy ra khi Tab và đề xuất hai cách thiết kế lại.

## 26. Đáp án tham khảo

### Đáp án bài 1

- DOM: nút còn tồn tại.
- Rendering: vẫn có thể nhìn thấy nếu không có CSS ẩn.
- Accessibility tree: `aria-hidden=true` thường loại nút khỏi công bố.
- Focus: nút có thể vẫn là điểm Tab vì ARIA không vô hiệu hóa nó.

Không nên đặt `aria-hidden` lên một điều khiển cần sử dụng. Bỏ thuộc tính ấy; nếu nút không nên hoạt động, dùng trạng thái/điều khiển phù hợp như `hidden` hoặc cơ chế vô hiệu hóa thật.

### Đáp án bài 2

Khi focus ở nút Đóng, ẩn tổ tiên bằng ARIA có thể làm mất ngữ cảnh của điều khiển đang focus mà không di chuyển focus.

Kiểm tra:

```js
const notice = document.querySelector("#notice");
const focusIsInside =
  notice?.contains(document.activeElement) ?? false;

console.log(focusIsInside);
```

Khi đóng, chuyển focus đến **đích hợp lý đang hiển thị** nếu cần, sau đó ẩn hoặc xóa thông báo. Nếu thông báo chỉ là nội dung có thể đóng mà không cần giữ trong bố cục, `hidden` thường phù hợp hơn `aria-hidden`.

### Đáp án bài 3

`aria-hidden` không tự loại các liên kết khỏi Tab. Đối với menu đóng:

```html
<nav id="menu" aria-label="Điều hướng phụ" hidden>
  <a href="/html">HTML</a>
  <a href="/css">CSS</a>
</nav>
```

Nút điều khiển phải nằm ngoài panel:

```html
<button
  type="button"
  aria-controls="menu"
  aria-expanded="false">
  Mở menu
</button>
```

Ứng dụng cần gắn hành vi cho nút, đồng bộ `hidden` và `aria-expanded`; nếu JS lỗi, cần đường điều hướng gốc không bị ẩn. Hai đoạn chỉ minh họa trạng thái đóng.

### Đáp án bài 4

Ít nhất ba lý do:

1. `tabindex=-1` không ngăn `focus()` từ script.
2. Các hậu duệ focusable khác vẫn có thể tham gia Tab.
3. `aria-hidden=true` vẫn không ẩn hình hoặc chặn click.
4. Trạng thái focus hiện tại có thể chưa được chuyển ra khỏi panel.
5. Cần xem mục đích: nếu panel đóng thì `hidden`/`inert` thường phù hợp hơn.

### Đáp án bài 5

1. Dùng `aria-hidden="true"` trên icon hoặc `alt=""` cho ảnh trang trí.
2. Dùng `hidden` cho panel đóng, đồng bộ nút mở.
3. Dùng hành vi modal gốc `dialog.showModal()`; khi tự xây đặc biệt, cân nhắc `inert` cho vùng nền phù hợp.
4. Dùng CSS `visually-hidden` có kiểm thử.
5. Dùng `hidden` cho thông báo chưa phát sinh.
6. Chọn đích focus khác có nghĩa, chuyển focus, rồi mới ẩn/xóa nút/vùng.

Các mục đích khác nhau cần hành vi khác nhau.

### Đáp án bài 6

```js
function closePanel(panel, trigger) {
  if (!panel || !trigger) return;

  if (panel.contains(document.activeElement)) {
    trigger.focus();
  }

  panel.hidden = true;
  trigger.setAttribute("aria-expanded", "false");
}
```

Đảm bảo trigger ở ngoài panel, còn trong DOM và có thể focus. Nếu không, cần một đích dự phòng phù hợp. Không gọi `focus()` vô điều kiện vì người dùng có thể đang ở nơi khác.

### Đáp án bài 7

Các vấn đề:

1. `aria-hidden` trên `body` có thể ẩn cả dialog con.
2. `open` không tạo modal.
3. Focus có thể còn trong nút mở ở vùng bị ẩn.
4. Không có cơ chế inert nền/modal đúng.
5. Nếu không xóa trạng thái ARIA khi đóng, toàn trang có thể bị ẩn khỏi công nghệ hỗ trợ.

Cách mở bằng API gốc:

```js
const dialog = document.querySelector("#confirm-dialog");

if (
  dialog &&
  typeof dialog.showModal === "function" &&
  !dialog.open
) {
  dialog.showModal();
}
```

HTML cần có dialog có tên, nút Đóng và đường fallback nếu môi trường không hỗ trợ; thử focus và đọc màn hình thực tế.

### Đáp án bài 8

Thứ tự:

1. Kiểm tra link có đang focus trong panel.
2. Nếu có, chuyển focus ra nút mở/đích thích hợp.
3. Đặt panel `inert` để ngăn tương tác trong lúc làm mờ.
4. Bật class animation.
5. Khi hiệu ứng kết thúc, đặt `panel.hidden=true`.
6. Có đường hoàn tất nếu CSS không chạy hoặc người dùng yêu cầu giảm chuyển động.

`inert` ngăn tương tác nhưng không tự ẩn ảnh; `hidden` kết thúc trạng thái bằng việc loại panel khỏi hiển thị/tương tác. Không dựa vào `aria-hidden` để khóa các liên kết.

### Đáp án bài 9

```html
<label for="email">Email</label>
<input
  id="email"
  name="email"
  type="email"
  aria-invalid="true"
  aria-describedby="error">

<p id="error">
  Email chưa đúng định dạng. Ví dụ: an@example.org.
</p>
```

Đây là trạng thái **sau khi lỗi đã được phát hiện**. Khi người dùng sửa đúng và ứng dụng xác minh lại, cập nhật `aria-invalid` và thông báo lỗi; không giữ trạng thái invalid trên trường đã hợp lệ.

### Đáp án bài 10

Kịch bản:

1. Dùng Tab đến nút Mở.
2. Enter/Space để mở; kiểm tra `aria-expanded=true`.
3. Tab đến link đầu, kiểm tra focus nhìn thấy.
4. Nhấn Escape để đóng; quan sát focus trở về nút mở.
5. Nhấn Tab, xác minh không vào liên kết bị ẩn.
6. Mở lại, Tab và kích hoạt một liên kết.
7. Kiểm tra bằng trình đọc màn hình; tên và trạng thái phải tương ứng.

Trong Console, dùng `document.activeElement` và `closest('[aria-hidden="true"]')` để phát hiện focus nằm trong vùng bị ẩn bằng ARIA.

### Đáp án bài 11

Thứ tự hợp lý:

```js
function goToStepTwo(step1, step2, heading) {
  step2.hidden = false;
  heading.focus();
  step1.hidden = true;
}
```

`heading` cần có `tabindex="-1"` nếu muốn focus bằng chương trình. Không giấu bước 1 bằng ARIA khi nút Tiếp tục vẫn đang focus trong đó. Khi không có JS, quy trình cần form/action và máy chủ chuyển bước hoặc đường HTML khác phù hợp; nếu không, người dùng không thể tiếp tục.

### Đáp án bài 12

Sidebar có thể bị loại khỏi accessibility tree do `aria-hidden=true`, nhưng các link vẫn còn focusable. `transform` ra ngoài viewport không tự chặn Tab. Người dùng có thể gặp điểm focus ngoài màn hình.

Hai cách cải thiện:

1. Giữ nội dung trong luồng trang, dùng CSS đổi vị trí thay vì ẩn hoàn toàn.
2. Cung cấp điều hướng mobile thật, với nút mở và panel dùng `hidden` ở trạng thái đóng, đồng bộ focus/expanded, có đường nền nếu JavaScript lỗi.

Cần thử khi **thay đổi kích thước lúc đang focus**, không chỉ tải trang mobile từ đầu.

## 27. Checklist trước khi xuất bản

1. **Ngữ nghĩa:** `aria-hidden` có dùng để bỏ công bố nội dung dư thừa chứ không dùng thay cơ chế đóng?
2. **Hậu duệ:** có nút, liên kết, input, select, textarea hoặc phần tử `tabindex` trong vùng `aria-hidden=true` không?
3. **Focus hiện tại:** `document.activeElement` có đang nằm trong vùng sắp ẩn không?
4. **Đích focus:** nếu cần di chuyển, có đích còn hiện, còn trong DOM và có thể nhận focus?
5. **Thứ tự thao tác:** đã chuyển focus trước khi ẩn/xóa vùng đang chứa nó?
6. **Tab sau khi đóng:** có tránh mọi điểm Tab vô hình?
7. **Hiển thị:** `hidden`, CSS và trạng thái ARIA có thống nhất không?
8. **ARIA kế thừa:** có tránh mong `aria-hidden=false` ở con vượt qua tổ tiên ẩn?
9. **Icon:** chỉ phần trang trí bị `aria-hidden`, nút thật vẫn có tên rõ ràng?
10. **Menu:** `aria-expanded`, `aria-controls` và `panel.hidden` có được đồng bộ?
11. **CSS:** không có quy tắc `display` ép hiện phần tử đang `hidden`?
12. **Dialog:** có dùng `showModal()` khi cần modal thay vì ẩn toàn `body`?
13. **Animation:** trong lúc làm mờ, vùng có được chặn tương tác khi cần, và hoàn tất sang hidden?
14. **Reduced motion:** đường hoàn tất không phụ thuộc tuyệt đối vào `transitionend`?
15. **Form:** khi chuyển bước, focus được đưa tới nội dung mới trước khi ẩn bước cũ?
16. **Trạng thái lỗi:** thông báo lỗi không bị ẩn khỏi công nghệ hỗ trợ?
17. **Live region:** vùng trạng thái có mặt đúng lúc và không bị `aria-hidden` khi cần công bố?
18. **SPA:** khi route/component thay đổi, focus không bị bỏ lại ở phần tử bị tháo?
19. **Responsive:** khi viewport đổi, không tạo link vô hình còn nhận Tab?
20. **JavaScript lỗi:** nội dung/đường thao tác cốt lõi vẫn có trong HTML?
21. **CSS lỗi:** nút thật và thông điệp còn hiểu được mà không cần hiệu ứng?
22. **DevTools:** đã xem Elements, Computed styles, accessibility tree và Console?
23. **Bàn phím:** đã thử Tab, Shift+Tab, Enter/Space và Escape theo chức năng?
24. **Trình đọc màn hình:** đã kiểm tra tên/role/state/focus trên tổ hợp trình duyệt hỗ trợ?
25. **Trạng thái hiện/ẩn:** có kiểm tra cả lúc mở, lúc đóng và **thời điểm chuyển trạng thái**?
26. **Bảo mật:** không coi `aria-hidden`/`inert` là cơ chế xác thực hoặc phân quyền?
27. **Kiểm thử hồi quy:** có thử cả khi mạng chậm, script tải lỗi và sau nâng cấp giao diện?

## 28. Tài liệu tham khảo

- **MDN — `aria-hidden`:** https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Attributes/aria-hidden
- **W3C WAI-ARIA — States and Properties (`aria-hidden`):** https://www.w3.org/TR/wai-aria-1.2/#aria-hidden
- **W3C WAI — ACT Rule: `aria-hidden="true"` elements do not contain focusable elements:** https://www.w3.org/WAI/standards-guidelines/act/rules/6cfa84/
- **MDN — HTML `hidden` global attribute:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/hidden
- **MDN — HTML `inert` global attribute:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert
- **MDN — `<dialog>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog
- **W3C WAI — Web Content Accessibility Guidelines (WCAG) 2.2:** https://www.w3.org/TR/WCAG22/
- **W3C WAI — Accessible Name and Description Computation:** https://www.w3.org/TR/accname-1.2/

Các nguồn trên giúp kiểm tra thuật ngữ, ngữ nghĩa ARIA và phương pháp đánh giá hậu duệ focusable. Khi xây sản phẩm thực, **mức hỗ trợ và cách công bố** có thể khác giữa trình duyệt, hệ điều hành và trình đọc màn hình; cần kiểm chứng trên tổ hợp người dùng thực tế sử dụng.

**Ghi nhớ:** `aria-hidden="true"` **không phải công cụ đóng một panel**, càng không phải cách an toàn để “ẩn khỏi trình đọc màn hình” một vùng đang có focus. Nó chủ yếu quyết định nội dung có được phơi bày cho công nghệ hỗ trợ hay không, **không tự thay đổi thứ tự Tab, click hoặc rendering**. Hãy dùng `aria-hidden` cho nội dung dư thừa không tương tác, dùng `hidden` hoặc cơ chế HTML phù hợp khi một vùng thực sự đóng, chuyển focus trước khi ẩn vùng đang chứa nó, và kiểm tra cả DOM, accessibility tree lẫn thao tác bàn phím. Khi những trạng thái này nhất quán, người dùng có thể tiếp tục đọc, định hướng và hoàn thành nhiệm vụ ngay cả khi giao diện thay đổi hoặc tài nguyên tải lỗi.
