# `aria-current` cho vị trí hiện tại trong tập điều hướng

Trong chương **ARIA trong HTML** của **WEB_HTML**, người dùng thường cần trả lời câu hỏi rất cụ thể: **“Tôi đang ở đâu trong hệ thống trang hoặc trong quy trình này?”**. Thanh điều hướng có nhiều đường dẫn, breadcrumb cho biết cấp trang hiện tại, bộ phân trang có nhiều số trang, hoặc hướng dẫn đăng ký có các bước liên tiếp. Nếu mục hiện tại chỉ được nhận biết bằng màu sắc hoặc một đường gạch dưới, người sử dụng trình đọc màn hình có thể không nhận được thông tin tương đương.

Thuộc tính ARIA `aria-current` giúp **biểu đạt bằng ngữ nghĩa mục nào đang là mục hiện tại trong một tập các mục có liên quan**. Nó không tự thay đổi URL, không di chuyển focus, không bấm liên kết và không tạo CSS. Công dụng là bổ sung một trạng thái mà trình duyệt có thể cung cấp cho công nghệ hỗ trợ, đồng thời cho phép CSS dùng chính trạng thái ấy để tô điểm mục đang xem.

Bài này đi từ ví dụ menu HTML gốc, đến breadcrumb, phân trang, các bước đăng ký, vị trí trong cùng trang và cập nhật trạng thái khi ứng dụng thay đổi điều hướng. Mục tiêu cuối cùng là **người dùng nhìn thấy, nghe được và kiểm tra được vị trí hiện tại** mà chức năng điều hướng vẫn sử dụng được khi CSS hoặc JavaScript gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ý nghĩa của `aria-current`: **mục hiện tại trong một tập liên quan**, không phải “mục đang được rê chuột” hay “mục đang focus”.
2. Chọn đúng các giá trị `page`, `step`, `location`, `date`, `time`, `true` và `false`.
3. Đánh dấu trang hiện tại trong `<nav>`, breadcrumb và bộ phân trang mà không làm mất hành vi liên kết HTML.
4. Chỉ đánh dấu **một mục hiện tại trong mỗi tập điều hướng** và phân biệt các tập có ngữ cảnh khác nhau.
5. Kết hợp tên điều hướng rõ nghĩa, văn bản liên kết, trạng thái `aria-current` và kiểu CSS dễ nhận biết.
6. Phân biệt `aria-current` với `aria-selected`, `aria-expanded`, `aria-pressed`, `:focus` và `tabindex`.
7. Viết JavaScript cập nhật vị trí hiện tại khi điều hướng trong cùng trang mà **không thêm nhiều mục hiện tại ngoài ý muốn**.
8. Kiểm tra DOM, Accessibility Tree, trình đọc màn hình, bàn phím và trường hợp JavaScript không chạy.

## 2. Vấn đề: tô màu mục hiện tại chưa truyền đủ thông tin

Ví dụ một thanh menu có ba liên kết:

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
  <a href="/lien-he">Liên hệ</a>
</nav>
```

Giả sử trang đang xem có URL `/khoa-hoc`. Người thiết kế có thể gắn class `active` và cho liên kết “Khóa học” chữ đậm:

```html
<a class="active" href="/khoa-hoc">Khóa học</a>
```

```css
.active {
  font-weight: 700;
  text-decoration: underline;
}
```

Người nhìn thấy có thể nhận ra mục đang mở, nhưng **class active không có ý nghĩa chuẩn về trạng thái hiện tại** trong cây accessibility. Trình đọc màn hình không nhất thiết biết đây là trang đang xem.

Thêm trạng thái ngữ nghĩa:

```html
<a href="/khoa-hoc" aria-current="page">Khóa học</a>
```

Trình duyệt có thể cung cấp trạng thái **current page** cho công nghệ hỗ trợ. Trình đọc màn hình có thể công bố bằng cách tương đương “Khóa học, trang hiện tại, liên kết”, nhưng **từ ngữ và thứ tự công bố khác nhau theo môi trường**. Bản thân liên kết vẫn có `href` thật nên dùng được với Tab và Enter.

**Nguyên tắc:** nếu một mục được trình bày là “đang hiện tại”, nên có thông tin ngữ nghĩa tương ứng; nếu đang ở một trang khác, cần cập nhật trạng thái thay vì chỉ đổi CSS.

## 3. `aria-current` biểu đạt điều gì?

Theo WAI-ARIA, `aria-current` chỉ ra phần tử **đại diện cho mục hiện tại trong một vùng chứa hoặc một tập các phần tử liên quan**. Ví dụ:

- Một liên kết đại diện cho **trang đang xem** trong menu.
- Một mục đại diện cho **trang hiện tại** trong breadcrumb.
- Một số đại diện cho **trang số 3** trong bộ phân trang.
- Một bước đại diện cho **bước đang thực hiện** của quy trình đăng ký.
- Một ngày đại diện cho **ngày hiện tại** trong lịch.

### 3.1. Cú pháp cơ bản

```html
<nav aria-label="Các trang trong khóa học">
  <a href="/khoa-hoc/tong-quan">Tổng quan</a>
  <a href="/khoa-hoc/bieu-mau" aria-current="page">Biểu mẫu</a>
  <a href="/khoa-hoc/hinh-anh">Hình ảnh</a>
</nav>
```

Điểm cần chú ý:

1. `aria-current` được đặt trên **phần tử đại diện mục hiện tại** (trong ví dụ là liên kết “Biểu mẫu”), không đặt chung lên `<nav>` để thông báo toàn bộ menu đang hiện tại.
2. Các mục khác **không cần `aria-current="false"`**; bỏ thuộc tính hoàn toàn là cách đơn giản.
3. Trong **cùng một tập** trên, chỉ có **một** mục đánh dấu hiện tại.
4. `<nav aria-label="Các trang trong khóa học">` đặt **tên cho vùng điều hướng**; nó bổ sung ngữ cảnh nhưng **không thay `aria-current`** trên mục con.
5. `aria-current` không làm liên kết bị disabled. Liên kết đến chính trang hiện tại vẫn là liên kết nếu có `href`.

### 3.2. Khác nhau giữa mục hiện tại và các trạng thái khác

| Trạng thái | Câu hỏi trả lời | Cơ chế thường dùng |
|---|---|---|
| **Hiện tại** | Người dùng đang ở trang/bước/vị trí nào trong tập? | `aria-current`. |
| **Focus** | Bàn phím hiện sẽ tác động vào phần tử nào? | Focus native, `:focus-visible`. |
| **Hover** | Con trỏ đang chỉ vào đâu? | `:hover`; không phải trạng thái điều hướng hiện tại. |
| **Được chọn** | Một tùy chọn/tab có đang được chọn trong widget không? | `aria-selected` hoặc trạng thái native phù hợp. |
| **Đang mở** | Một menu/disclosure có mở hay không? | `aria-expanded` hoặc cấu trúc native như `<details>`. |
| **Đang được nhấn/bật** | Một nút bật/tắt có trạng thái gì? | `aria-pressed` khi phù hợp. |
| **Đã truy cập** | Người dùng đã từng mở liên kết chưa? | Trạng thái lịch sử, thường liên quan `:visited`; **không phải `aria-current`**. |

Một người có thể **focus vào “Liên hệ”** khi vẫn đang ở trang **“Khóa học”**. Lúc này:

- “Liên hệ” có focus, nên cần dấu focus rõ.
- “Khóa học” vẫn là trang hiện tại, nên giữ `aria-current="page"`.
- Không chuyển `aria-current` sang “Liên hệ” chỉ vì người dùng nhấn Tab tới đó.

## 4. Các giá trị hợp lệ của `aria-current`

`aria-current` là thuộc tính có các giá trị token xác định. Hãy chọn giá trị **diễn đạt đúng ngữ cảnh**, thay vì luôn dùng `true`.

| Giá trị | Ý nghĩa | Ví dụ nên dùng |
|---|---|---|
| `page` | Trang hiện tại trong một tập các trang. | Menu website, breadcrumb có liên kết đến trang hiện tại, phân trang. |
| `step` | Bước hiện tại trong quy trình nhiều bước. | Đăng ký tài khoản, thanh toán nhiều bước, quy trình nộp hồ sơ. |
| `location` | Vị trí hiện tại trong một môi trường hoặc ngữ cảnh. | Vị trí đang xem trong sơ đồ quy trình hoặc mục lục có theo dõi vị trí. |
| `date` | Ngày hiện tại trong tập ngày. | Lịch ngày/tháng với ô ngày hiện tại. |
| `time` | Thời gian hiện tại trong tập thời điểm. | Lịch trình/khung giờ có thời điểm hiện tại. |
| `true` | Mục hiện tại, không nêu loại cụ thể hơn. | Danh sách các mục có khái niệm “hiện tại” nhưng không đúng các loại trên. |
| `false` | Mục **không** hiện tại; đây là mặc định về ý nghĩa. | Thường chỉ cần **bỏ thuộc tính** ở mục không hiện tại. |

Ví dụ một trang:

```html
<a href="/tai-lieu/html" aria-current="page">Tài liệu HTML</a>
```

Ví dụ bước hiện tại:

```html
<li aria-current="step">Bước 2: Chọn khóa học</li>
```

Ví dụ ngày hiện tại trong lịch:

```html
<time datetime="2026-12-16" aria-current="date">16/12/2026</time>
```

Đoạn `time` chỉ minh họa cấu trúc **ngày đang được đánh dấu trong một lịch có ngữ cảnh phù hợp**; không nên sao chép một ngày cố định rồi để nó mang trạng thái “ngày hiện tại” vĩnh viễn. Trong ứng dụng thực, trạng thái cần dựa trên ngày/vùng thời gian của lịch đang hiển thị.

### 4.1. Trường hợp `aria-current="false"` hoặc không có thuộc tính

```html
<a href="/khoa-hoc">Khóa học</a>

<a href="/bai-tap" aria-current="false">Bài tập</a>
```

Cả hai đều **không được công bố là hiện tại**. Viết `false` trên mọi liên kết khác thường dài dòng mà không đem lại lợi ích. Trong HTML tĩnh, chỉ cần thêm `aria-current="page"` lên **duy nhất liên kết hiện tại**.

### 4.2. Giá trị rỗng và giá trị sai

Theo quy tắc WAI-ARIA:

- **Không có** `aria-current` → không có trạng thái hiện tại được công bố.
- `aria-current=""` hoặc thuộc tính không có giá trị → tương đương trạng thái không hiện tại.
- `aria-current="false"` → không hiện tại.
- Một giá trị không nằm trong danh sách hợp lệ, chẳng hạn `aria-current="active"`, thường được công nghệ hỗ trợ xử lý **như `true`**, không có ngữ nghĩa cụ thể “trang hiện tại”.

Ví dụ cần tránh:

```html
<!-- Không phải giá trị hợp lệ của aria-current -->
<a href="/khoa-hoc" aria-current="active">Khóa học</a>

<!-- Dùng giá trị chuyên biệt -->
<a href="/khoa-hoc" aria-current="page">Khóa học</a>
```

Không dùng `aria-current="selected"` để mô phỏng `aria-selected`. Giá trị sai có thể không gây lỗi HTML hiển thị rõ rệt nhưng làm mất thông tin chính xác cho công nghệ hỗ trợ.

## 5. Quy tắc “một mục hiện tại trong một tập”

Đây là quy tắc quan trọng nhất khi sử dụng `aria-current`:

> Trong một tập các mục có liên quan, **chỉ nên có một phần tử được đánh dấu là hiện tại** bằng một giá trị khác `false`.

### 5.1. Ví dụ đúng

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc" aria-current="page">Khóa học</a></li>
    <li><a href="/lien-he">Liên hệ</a></li>
  </ul>
</nav>
```

Trong tập “Điều hướng chính”, chỉ mục “Khóa học” đang hiện tại.

### 5.2. Ví dụ sai: nhiều mục cùng hiện tại

```html
<nav aria-label="Điều hướng chính">
  <a href="/" aria-current="page">Trang chủ</a>
  <a href="/khoa-hoc" aria-current="page">Khóa học</a>
  <a href="/lien-he">Liên hệ</a>
</nav>
```

Nếu trang hiện tại là `/khoa-hoc`, việc cùng lúc đánh dấu “Trang chủ” và “Khóa học” là trang hiện tại tạo **thông tin mâu thuẫn**. Hãy bỏ thuộc tính ở “Trang chủ”.

### 5.3. Hai tập khác nhau có thể có hai trạng thái hiện tại khác nhau

Một trang có thể có **menu chính** và **breadcrumb**. Mỗi vùng là một tập riêng:

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc" aria-current="page">Khóa học</a>
</nav>

<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/khoa-hoc/html" aria-current="page">HTML cơ bản</a></li>
  </ol>
</nav>
```

Ví dụ trên cần **xem xét ý nghĩa**. Nếu URL thực sự đang hiển thị là `/khoa-hoc/html`, liên kết “Khóa học” trong menu chính có thể đại diện **nhóm/chuyên mục chứa trang hiện tại**, nhưng không phải chính trang đang xem. Không nên gắn `aria-current="page"` cho nó chỉ vì cần tô đậm mục cha.

Thiết kế thường rõ ràng hơn khi:

- Breadcrumb đánh dấu **“HTML cơ bản”** bằng `aria-current="page"`.
- Menu chính có thể làm nổi bật **nhóm đang chứa trang** bằng một phong cách thị giác và câu chữ phù hợp, nhưng **không tuyên bố “Khóa học” chính là trang hiện tại** nếu không phải như vậy.
- Nếu menu chính có một liên kết trực tiếp đến `/khoa-hoc/html`, có thể đánh dấu chính liên kết đó là trang hiện tại trong menu của nó.

Vì vậy, quy tắc không phải là “mỗi `nav` bắt buộc có một `aria-current`”. **Chỉ đánh dấu khi tập có một mục thực sự đại diện cho vị trí hiện tại**. Một trang có thể có nhiều tập riêng mà mỗi tập biểu đạt trạng thái hiện tại khác nhau theo ngữ cảnh, nhưng không nên tạo ra thông tin sai về trang đang xem.

### 5.4. Đánh dấu mục cha trong menu lồng nhau

Ví dụ:

```text
Khóa học
  - HTML cơ bản
  - CSS cơ bản
  - JavaScript
```

Nếu người dùng đang ở “HTML cơ bản”, `aria-current="page"` nên đánh dấu **“HTML cơ bản”** trong tập liên kết có mục này. “Khóa học” là **mục tổ tiên/nhóm**, không tự động là trang hiện tại.

Không dùng `aria-current="page"` trên toàn bộ nhóm cha chỉ vì CSS muốn giữ mục cha màu xanh. Nếu mục cha là một **nút mở menu**, trạng thái mở/đóng thuộc về `aria-expanded` của nút, không phải `aria-current`.

## 6. Ví dụ menu website: trang hiện tại

Một menu có thể dùng HTML ngữ nghĩa, không cần JavaScript cho điều hướng:

```html
<nav aria-label="Điều hướng chính">
  <ul class="site-nav">
    <li><a href="/">Trang chủ</a></li>
    <li>
      <a href="/khoa-hoc/html" aria-current="page">
        Khóa học HTML
      </a>
    </li>
    <li><a href="/bai-tap">Bài tập</a></li>
    <li><a href="/lien-he">Liên hệ</a></li>
  </ul>
</nav>
```

CSS có thể dựa vào thuộc tính ngữ nghĩa:

```css
.site-nav {
  display: flex;
  gap: 1rem;
  flex-wrap: wrap;
  list-style: none;
  padding: 0;
}

.site-nav a {
  color: #163c72;
  text-decoration: underline;
}

.site-nav a[aria-current="page"] {
  font-weight: 700;
  text-decoration-thickness: 0.2em;
  text-underline-offset: 0.2em;
}

.site-nav a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

### 6.1. Vì sao chọn selector theo `aria-current`?

Thay vì cập nhật **hai trạng thái độc lập** (class `active` cho CSS và `aria-current` cho công nghệ hỗ trợ), CSS có thể trực tiếp dựa vào `[aria-current="page"]`. Khi ứng dụng chuyển marker, giao diện cùng thay đổi.

Bạn vẫn có thể giữ class cho mục đích bố cục, nhưng không nên để class chỉ mục A “đang xem” trong khi `aria-current` lại chỉ mục B.

### 6.2. Focus có thể nằm trên liên kết không hiện tại

Khi đang ở trang “Khóa học HTML”, người dùng nhấn Tab đến “Liên hệ”:

- “Khóa học HTML” vẫn đậm và có `aria-current="page"`.
- “Liên hệ” có đường viền focus nhờ `:focus-visible`.
- Cả hai trạng thái đồng thời **không mâu thuẫn** vì một trạng thái là “vị trí hiện tại”, trạng thái kia là “phần tử đang nhận tương tác”.

Đừng xóa `outline` của các liên kết khác để “giữ nguyên một mục được đánh dấu”. Focus là thông tin riêng, cần nhìn thấy rõ.

### 6.3. Có nên bỏ `href` ở trang hiện tại?

Nếu mục hiện tại **vẫn là một liên kết**, giữ `href` là cách nhất quán. `aria-current` **không vô hiệu hóa liên kết**.

Một thiết kế khác có thể hiển thị mục hiện tại như **văn bản không phải liên kết**:

```html
<nav aria-label="Điều hướng">
  <a href="/">Trang chủ</a>
  <span aria-current="page">Khóa học HTML</span>
  <a href="/lien-he">Liên hệ</a>
</nav>
```

Trong trường hợp này, `span` không tham gia thứ tự Tab như liên kết vì không có `href`. Cách dùng có thể phù hợp nếu người dùng không cần mở lại chính trang hiện tại từ menu, nhưng hãy **giữ ngữ cảnh điều hướng và tính nhất quán** với thiết kế chung. Không biến một phần tử thành `button` chỉ để ngăn click vào trang hiện tại.

## 7. Breadcrumb: vị trí trong hệ phân cấp

**Breadcrumb** cho biết đường đi phân cấp của trang, ví dụ:

```text
Trang chủ / Khóa học / Phát triển web / HTML cơ bản
```

Một cấu trúc HTML hợp lý:

```html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/khoa-hoc/web">Phát triển web</a></li>
    <li>
      <a href="/khoa-hoc/web/html" aria-current="page">
        HTML cơ bản
      </a>
    </li>
  </ol>
</nav>
```

Giải thích:

1. `<nav>` tạo **vùng điều hướng** và `aria-label` phân biệt nó với menu chính.
2. `<ol>` cho biết **thứ tự phân cấp**.
3. Các cấp trước là liên kết đến trang tổ tiên; không có `aria-current`.
4. Cấp cuối đại diện trang đang xem nên nhận `aria-current="page"`.
5. Dấu phân cách “/” có thể được trình bày bằng CSS trang trí; không cần đặt ký tự phân cách vào tên từng liên kết.

### 7.1. Nếu cấp cuối là văn bản thường

Một mẫu rất phổ biến:

```html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li aria-current="page">HTML cơ bản</li>
  </ol>
</nav>
```

Vì cấp cuối đã là văn bản thường, người dùng có thể hiểu đó là điểm cuối của breadcrumb mà không cần link. Theo **WAI-ARIA Authoring Practices**, nếu mục hiện tại trong breadcrumb **không phải liên kết**, `aria-current` **có thể được bỏ qua**. Tuy nhiên, đặt `aria-current="page"` lên mục cuối có thể giúp truyền đạt rõ ràng trạng thái trong những cấu trúc phù hợp.

Không cần biến cấp cuối thành một liên kết giả chỉ để dùng `aria-current`.

### 7.2. Breadcrumb không phải `aria-selected`

Breadcrumb biểu diễn **đường phân cấp đến trang hiện tại**, không phải widget nhiều lựa chọn. Đừng viết `aria-selected="true"` trên `<li>` hoặc `<a>` để thông báo trang hiện tại. Chọn `aria-current="page"` đúng nghĩa.

## 8. Phân trang: trang số mấy đang hiển thị?

Một danh sách bài học có nhiều trang có thể dùng các liên kết GET:

```html
<nav aria-label="Phân trang bài học">
  <ul class="pagination">
    <li><a href="/bai-hoc?page=1">1</a></li>
    <li>
      <a href="/bai-hoc?page=2" aria-current="page">
        2
      </a>
    </li>
    <li><a href="/bai-hoc?page=3">3</a></li>
    <li><a href="/bai-hoc?page=3">Trang sau</a></li>
  </ul>
</nav>
```

Nếu danh sách đang hiển thị **trang 2**, chỉ liên kết “2” có `aria-current="page"`. Liên kết “Trang sau” **không hiện tại**, dù cũng dẫn tới trang 3.

### 8.1. Tên liên kết phân trang có thể cụ thể hơn

Một người dùng trình đọc màn hình chỉ nghe “1, 2, 3” có thể thiếu bối cảnh nếu tách khỏi tên vùng. Có thể thêm tên rõ hơn:

```html
<nav aria-label="Phân trang bài học">
  <a href="/bai-hoc?page=1" aria-label="Trang 1">1</a>
  <a href="/bai-hoc?page=2"
     aria-label="Trang 2"
     aria-current="page">2</a>
  <a href="/bai-hoc?page=3" aria-label="Trang 3">3</a>
</nav>
```

Ở đây `aria-label` đặt tên liên kết đầy đủ như “Trang 2”, và chữ **“2” vẫn xuất hiện trong tên**. Điều này hữu ích cho quy tắc **nhãn hiển thị nằm trong tên truy cập**. Có thể dùng văn bản ẩn theo kỹ thuật CSS thích hợp thay cho `aria-label` nếu hệ thống ưu tiên tên đến từ nội dung.

Không cần thêm `aria-label="Trang 2 hiện tại"` chỉ để tự nói “hiện tại”: `aria-current="page"` đã cung cấp trạng thái riêng. Việc lặp ý có thể khiến một số trình đọc màn hình công bố dài dòng.

### 8.2. Kiểm thử phân trang bằng bàn phím

1. Dùng `Tab` đến bộ phân trang.
2. Nghe tên hoặc đọc Accessibility Tree của “Trang 2”.
3. Xác nhận thuộc tính hiện tại nằm **đúng một mục** trong bộ phân trang.
4. Dùng Enter trên “Trang 3”, chờ server trả danh sách trang 3.
5. Trong HTML của phản hồi, **Trang 3** phải trở thành mục có `aria-current="page"`.
6. Kiểm tra URL, nội dung danh sách và trạng thái hiện tại **nhất quán**, không chỉ thay CSS.
7. Nếu URL không tồn tại, đó là vấn đề endpoint/điều hướng, không phải thuộc tính `aria-current` tự tạo nội dung mới.

## 9. Quy trình nhiều bước: `aria-current="step"`

Một biểu mẫu đăng ký khóa học có ba bước:

1. Thông tin cá nhân.
2. Chọn khóa học.
3. Kiểm tra và gửi.

Có thể trình bày bước hiện tại bằng danh sách có thứ tự:

```html
<nav aria-label="Các bước đăng ký">
  <ol>
    <li>1. Thông tin cá nhân — đã hoàn thành</li>
    <li aria-current="step">2. Chọn khóa học</li>
    <li>3. Kiểm tra và gửi</li>
  </ol>
</nav>

<main>
  <h1>Đăng ký khóa học: bước 2</h1>

  <form action="/dang-ky/buoc-2" method="post">
    <label for="course">Khóa học</label>
    <select id="course" name="course" required>
      <option value="">-- Chọn khóa học --</option>
      <option value="html">HTML</option>
      <option value="css">CSS</option>
    </select>
    <button type="submit">Tiếp tục đến bước 3</button>
  </form>
</main>
```

Trong ví dụ:

- **Bước 2** có `aria-current="step"`: nó đang được thực hiện.
- Bước 1 **đã hoàn thành** nhưng **không còn là bước hiện tại**.
- Bước 3 **sắp tới** nhưng chưa hiện tại.
- Danh sách `<ol>` và văn bản vẫn hiểu được khi CSS hoặc JavaScript không chạy.
- Endpoint `/dang-ky/buoc-2` chỉ minh họa; server cần xử lý dữ liệu và điều hướng sang trang của bước tiếp theo.

### 9.1. Hoàn thành khác hiện tại

`aria-current="step"` **không có nghĩa** “đã hoàn thành”. Đừng gắn `aria-current="step"` lên mọi bước đã làm xong. Nếu muốn thể hiện lịch sử, hãy dùng **văn bản “Đã hoàn thành”** và cách trình bày phù hợp, bảo đảm không chỉ dùng màu sắc.

Nếu các bước trước có thể mở lại, có thể dùng liên kết `<a href>` thật trên các bước đó. Nếu bước sau chưa được phép mở, không tạo liên kết vô hiệu chỉ trông có thể click; cung cấp văn bản hoặc trạng thái khả dụng rõ ràng.

### 9.2. Mỗi lượt điều hướng cần cập nhật bước hiện tại

Sau khi server chuyển sang bước 3, HTML mới phải có:

```html
<nav aria-label="Các bước đăng ký">
  <ol>
    <li>1. Thông tin cá nhân — đã hoàn thành</li>
    <li>2. Chọn khóa học — đã hoàn thành</li>
    <li aria-current="step">3. Kiểm tra và gửi</li>
  </ol>
</nav>
```

Không giữ `aria-current="step"` ở bước 2 khi người dùng đã chuyển sang bước 3. Đối với wizard chạy bằng JavaScript, ứng dụng phải cập nhật DOM khi bước thay đổi; nếu chỉ cập nhật hình ảnh mà giữ ARIA cũ, thông tin thị giác và ngữ nghĩa sẽ lệch nhau.

## 10. `aria-current="location"` cho vị trí trong ngữ cảnh

`location` diễn tả **vị trí hiện tại trong một môi trường hoặc ngữ cảnh**, không nhất thiết là một trang HTML riêng.

Ví dụ:

- Thành phần hiện tại trong một **sơ đồ quy trình**.
- Một vị trí đang theo dõi trong **mục lục của tài liệu dài**.
- Mục hiện tại trong một bản đồ/chuỗi vị trí có tổ chức, khi thực sự có khái niệm “đang ở đây”.

Một mục lục liên kết tới các fragment cùng trang:

```html
<nav aria-label="Mục lục bài học">
  <ol>
    <li>
      <a href="#tong-quan" aria-current="location">Tổng quan</a>
    </li>
    <li><a href="#gia-tri">Các giá trị aria-current</a></li>
    <li><a href="#thuc-hanh">Thực hành</a></li>
  </ol>
</nav>

<main>
  <h1>Hướng dẫn aria-current</h1>

  <section id="tong-quan">
    <h2>Tổng quan</h2>
    <p>Giới thiệu thuộc tính.</p>
  </section>

  <section id="gia-tri">
    <h2>Các giá trị aria-current</h2>
    <p>Mô tả page, step và location.</p>
  </section>

  <section id="thuc-hanh">
    <h2>Thực hành</h2>
    <p>Thử kiểm tra DOM và bàn phím.</p>
  </section>
</main>
```

Đoạn này là **ảnh chụp trạng thái ví dụ** khi mục lục đang đánh dấu phần Tổng quan. Nó **không tự cập nhật** khi người dùng điều hướng đến fragment khác hoặc cuộn xuống bằng chuột. Với mục lục tĩnh không theo dõi vị trí, **không cần gắn `aria-current`**. Nếu ứng dụng muốn thông báo vị trí động, phải quản lý trạng thái thật (xem phần 12).

### 10.1. `page` hay `location`?

- Nếu các mục điều hướng là **những trang khác nhau**, chọn `aria-current="page"` cho trang đang hiển thị.
- Nếu các mục là **những phần khác nhau của cùng một trang** và ứng dụng thực sự xác định phần đang là vị trí hiện tại, `location` có thể hợp lý hơn.
- Nếu không có khái niệm vị trí hiện tại được theo dõi một cách đáng tin cậy, **đừng thêm thuộc tính chỉ để trang trông đầy đủ ARIA**.

### 10.2. Cuộn trang không tự thay đổi `aria-current`

Chỉ có HTML tĩnh và các liên kết fragment không có nghĩa trình duyệt sẽ **tự di chuyển marker** `aria-current` giữa các mục khi người dùng cuộn. Đó là trách nhiệm của mã ứng dụng nếu chọn xây tính năng “mục đang xem”. Không nên để một marker cũ sai khi người dùng đã đi sang vị trí khác và ứng dụng đang khẳng định nó theo dõi vị trí thời gian thực.

## 11. `aria-current` không thay thế `aria-selected` và trạng thái widget

Một lỗi thường gặp là thấy phần tử được tô nổi bật rồi luôn dùng `aria-current`, bất kể phần tử đó là liên kết hay widget.

### 11.1. Tab trong tablist dùng `aria-selected`

```html
<!-- Trích đoạn minh họa trạng thái của widget tab đã được triển khai đầy đủ -->
<div role="tablist" aria-label="Thông tin khóa học">
  <button role="tab"
          id="tab-overview"
          aria-selected="true"
          aria-controls="panel-overview">
    Tổng quan
  </button>
  <button role="tab"
          id="tab-requirements"
          aria-selected="false"
          aria-controls="panel-requirements"
          tabindex="-1">
    Yêu cầu
  </button>
</div>

<div role="tabpanel"
     id="panel-overview"
     aria-labelledby="tab-overview">
  <p>Thông tin tổng quan về khóa học.</p>
</div>

<div role="tabpanel"
     id="panel-requirements"
     aria-labelledby="tab-requirements"
     hidden>
  <p>Yêu cầu kiến thức trước khi học.</p>
</div>
```

Đây **chỉ là trích đoạn minh họa tên vai trò và trạng thái**, **không phải một tab widget hoàn chỉnh**: để hoạt động như tabs thực, cần quản lý phím mũi tên, focus, chọn tab, hiển thị panel và đồng bộ ARIA. Với mục đích giải thích `aria-current`, điểm quan trọng là **tab được chọn** dùng `aria-selected`, không dùng `aria-current="page"` thay thế.

Trong một navigation tree phức tạp, `aria-current` và `aria-selected` có thể cùng tồn tại khi chúng **thực sự biểu đạt hai khái niệm khác nhau**, ví dụ mục đang hiển thị và mục đang chọn để thực hiện thao tác. Đừng tự gắn cả hai nếu ứng dụng không có sự khác biệt đó.

### 11.2. Menu mở/đóng dùng trạng thái mở/đóng

```html
<button type="button"
        aria-expanded="false"
        aria-controls="menu-khoa-hoc">
  Danh sách khóa học
</button>
```

Nếu đây là nút điều khiển một vùng có thể mở/đóng, trạng thái phù hợp là `aria-expanded` theo hành vi thực. Không dùng `aria-current` để báo “menu đang mở”.

Đây chỉ là một nút **mô tả trạng thái ban đầu**; nếu dùng để điều khiển giao diện thật, cần triển khai hành vi nhấn và cập nhật `aria-expanded` theo trạng thái. Nếu chỉ cần nội dung mở/đóng đơn giản mà không có JavaScript, có thể dùng `<details>`/`<summary>`.

### 11.3. Đừng dùng `aria-current` để thay tên liên kết

```html
<!-- Trạng thái có nhưng tên liên kết quá chung chung -->
<a href="/khoa-hoc/html" aria-current="page">Xem thêm</a>
```

`aria-current` **không bổ sung tên mô tả điểm đến**. Hãy sửa văn bản liên kết:

```html
<a href="/khoa-hoc/html" aria-current="page">
  Khóa học HTML cơ bản
</a>
```

Nội dung nhìn thấy, tên truy cập và trạng thái **mỗi thứ có một nhiệm vụ riêng**.

## 12. Cập nhật `aria-current` khi điều hướng thay đổi

Với trang tải lại toàn bộ sau mỗi liên kết, server thường có thể render `aria-current="page"` lên mục đúng trong **HTML của trang hiện tại**. Đây là cách đơn giản và bền vững: khi JavaScript không chạy, trạng thái vẫn chính xác.

Với ứng dụng có điều hướng **không tải lại toàn trang**, JavaScript cần giữ marker đồng bộ với vị trí điều hướng đã thực sự thay đổi.

### 12.1. Quy trình cập nhật an toàn

Giả sử một vùng nav có ba liên kết và ứng dụng xác định mục hiện tại mới. Quy trình:

1. Tìm **tập điều hướng cụ thể**, không dùng một truy vấn toàn trang gây sửa nhầm breadcrumb.
2. Xóa `aria-current` khỏi **những mục không còn hiện tại**.
3. Gắn `aria-current` phù hợp vào **một mục hiện tại duy nhất** trong tập.
4. Cập nhật nội dung, tiêu đề trang, focus hoặc thông báo điều hướng khi ứng dụng có trách nhiệm xử lý chúng; **`aria-current` không tự thực hiện các bước đó**.
5. Kiểm tra bằng bàn phím và công nghệ hỗ trợ sau chuyển trang.

### 12.2. Một ví dụ thực tế: mục lục cập nhật theo fragment URL

Đây là ví dụ hoàn chỉnh nhỏ, **giữ được liên kết fragment khi JavaScript bị tắt**. JavaScript chỉ thêm trạng thái `aria-current="location"` cho mục khớp với fragment hiện tại:

```html
<nav id="muc-luc" aria-label="Mục lục bài học">
  <ol>
    <li><a href="#phan-tong-quan">Tổng quan</a></li>
    <li><a href="#phan-gia-tri">Các giá trị</a></li>
    <li><a href="#phan-bai-tap">Bài tập</a></li>
  </ol>
</nav>

<main>
  <h1>Tìm hiểu aria-current</h1>
  <section id="phan-tong-quan">
    <h2>Tổng quan</h2>
    <p>aria-current chỉ vị trí hiện tại trong một tập mục liên quan.</p>
  </section>

  <section id="phan-gia-tri">
    <h2>Các giá trị</h2>
    <p>Các giá trị bao gồm page, step, location và những giá trị khác.</p>
  </section>

  <section id="phan-bai-tap">
    <h2>Bài tập</h2>
    <p>Kiểm tra điều hướng và Accessibility Tree.</p>
  </section>
</main>

<script>
  const toc = document.getElementById("muc-luc");
  const tocLinks = [...toc.querySelectorAll('a[href^="#"]')];

  function updateCurrentFromHash() {
    const currentHash = window.location.hash;

    for (const link of tocLinks) {
      if (currentHash && link.getAttribute("href") === currentHash) {
        link.setAttribute("aria-current", "location");
      } else {
        link.removeAttribute("aria-current");
      }
    }
  }

  window.addEventListener("hashchange", updateCurrentFromHash);
  updateCurrentFromHash();
</script>
```

**Hành vi:**

- Khi URL có `#phan-gia-tri`, liên kết “Các giá trị” là mục duy nhất có `aria-current="location"`.
- Khi chuyển sang `#phan-bai-tap`, marker cũ được bỏ và marker mới được thêm.
- Nếu URL không có fragment trùng mục nào, không có mục nào được đánh dấu hiện tại; điều đó tốt hơn **đánh dấu sai**.
- Nếu JavaScript bị tắt, các liên kết fragment vẫn điều hướng được; chỉ **tính năng đánh dấu động** không có.
- Đoạn mã theo dõi **fragment URL**, **không theo dõi vị trí cuộn thực tế**. Người dùng cuộn bằng bánh xe/phím Page Down mà không đổi fragment có thể nhìn thấy phần khác nhưng marker không đổi. Muốn theo dõi phần đang nhìn thấy cần cơ chế quan sát vị trí cuộn riêng và chiến lược xác định mục hiện tại đáng tin cậy.
- Nếu script của ứng dụng tự gọi `history.pushState()` để thay URL mà không phát `hashchange`, cần gọi hàm cập nhật ngay trong logic điều hướng tương ứng.

### 12.3. Truy vấn và cập nhật thuộc tính trong DOM

```js
const nav = document.querySelector('[aria-label="Mục lục bài học"]');
const current = nav.querySelector('[aria-current="location"]');

console.log("Mục được đánh dấu:", current?.textContent.trim());

// Chuyển trạng thái có chủ đích:
const next = nav.querySelector('a[href="#phan-bai-tap"]');

for (const link of nav.querySelectorAll("a[aria-current]")) {
  link.removeAttribute("aria-current");
}

next?.setAttribute("aria-current", "location");
```

Đoạn này minh họa **việc đổi thuộc tính**, không thay URL hay nội dung trang. Không chạy riêng các dòng trên rồi cho rằng người dùng đã được điều hướng sang mục mới. Hành động điều hướng và cập nhật trạng thái phải được đồng bộ trong ứng dụng.

### 12.4. `Element.ariaCurrent` là một API phản chiếu thuộc tính

Các môi trường hiện đại có thể hỗ trợ thuộc tính DOM `ariaCurrent`:

```js
const link = document.querySelector('a[aria-current="page"]');

if (link) {
  console.log(link.getAttribute("aria-current")); // "page"
  console.log(link.ariaCurrent);                  // "page" nếu API được hỗ trợ
}
```

Dù sử dụng API DOM hay `setAttribute()`, ý nghĩa vẫn là **trạng thái ngữ nghĩa của phần tử**. Việc thay đổi thuộc tính **không** gửi request, không tự thay focus và không điều hướng.

## 13. HTML đầy đủ: trang khóa học có menu, breadcrumb và phân trang

Ví dụ sau **không cần JavaScript**. Trang minh họa là **trang 2 của danh sách bài học HTML** nằm ở URL giả định `/khoa-hoc/html/bai-hoc?page=2`.

Có ba tập:

1. **Menu điều hướng chính:** chỉ đường dẫn đến những khu vực lớn, không bắt buộc có marker trang hiện tại nếu không có liên kết khớp trang hiện tại.
2. **Breadcrumb:** chỉ trang danh sách bài học HTML đang xem.
3. **Phân trang:** chỉ trang **2** của tập kết quả.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bài học HTML — Trang 2</title>
  <style>
    body {
      font: 1rem/1.5 system-ui, sans-serif;
      color: #182338;
      background: #fff;
      max-width: 56rem;
      margin: 1.5rem auto;
      padding: 0 1rem;
    }

    nav ul {
      list-style: none;
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      padding: 0;
    }

    nav[aria-label="Đường dẫn phân cấp"] ol {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      padding-left: 1.25rem;
    }

    a {
      color: #154a88;
      text-decoration: underline;
    }

    a[aria-current="page"] {
      color: #12233e;
      font-weight: 700;
      text-decoration-thickness: 0.2em;
    }

    a:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }

    .page-list {
      display: grid;
      gap: 0.75rem;
    }
  </style>
</head>
<body>
  <header>
    <nav aria-label="Điều hướng chính">
      <ul>
        <li><a href="/">Trang chủ</a></li>
        <li><a href="/khoa-hoc">Khóa học</a></li>
        <li><a href="/bai-tap">Bài tập</a></li>
      </ul>
    </nav>
  </header>

  <nav aria-label="Đường dẫn phân cấp">
    <ol>
      <li><a href="/">Trang chủ</a></li>
      <li><a href="/khoa-hoc">Khóa học</a></li>
      <li><a href="/khoa-hoc/html">HTML cơ bản</a></li>
      <li>
        <a href="/khoa-hoc/html/bai-hoc?page=2" aria-current="page">
          Danh sách bài học
        </a>
      </li>
    </ol>
  </nav>

  <main>
    <h1>Bài học HTML — Trang 2</h1>
    <p>
      Các bài học thuộc phần khả năng tiếp cận và điều hướng.
    </p>

    <ol class="page-list">
      <li>
        <a href="/khoa-hoc/html/bai-hoc/aria-co-ban">
          Giới thiệu ARIA trong HTML
        </a>
      </li>
      <li>
        <a href="/khoa-hoc/html/bai-hoc/aria-current">
          Đánh dấu mục hiện tại với aria-current
        </a>
      </li>
    </ol>

    <nav aria-label="Phân trang bài học">
      <ul>
        <li>
          <a href="/khoa-hoc/html/bai-hoc?page=1"
             aria-label="Trang 1">1</a>
        </li>
        <li>
          <a href="/khoa-hoc/html/bai-hoc?page=2"
             aria-label="Trang 2"
             aria-current="page">2</a>
        </li>
        <li>
          <a href="/khoa-hoc/html/bai-hoc?page=3"
             aria-label="Trang 3">3</a>
        </li>
        <li>
          <a href="/khoa-hoc/html/bai-hoc?page=3">Trang sau</a>
        </li>
      </ul>
    </nav>
  </main>
</body>
</html>
```

### 13.1. Vì sao có hai `aria-current="page"` trong trang này?

- Trong **breadcrumb**, liên kết “Danh sách bài học” đại diện cho trang danh sách hiện tại.
- Trong **phân trang**, liên kết “2” đại diện cho trang kết quả đang xem.
- Chúng thuộc **hai tập khác nhau**, với **hai mục đích khác nhau**, nên mỗi tập có một marker riêng.
- Trong **menu chính**, không có liên kết trực tiếp đến trang danh sách kết quả hiện tại; vì thế không cần tô “Khóa học” thành `aria-current="page"` để chỉ một mục cha.

Hãy phân biệt **“một mục trên mỗi tập”** với **“một mục trên toàn bộ tài liệu”**. Một trang có nhiều hệ điều hướng được đặt tên và phân chia ngữ cảnh hợp lý có thể có nhiều marker, nhưng người dùng cần hiểu mỗi marker thuộc tập nào.

### 13.2. Tính năng vẫn dùng được khi CSS hoặc JS không chạy

- Các `<nav>`, `<ol>`, `<ul>` và `<a href>` vẫn là HTML có ngữ nghĩa.
- Đường dẫn phân cấp và phân trang không bị vô hiệu nếu CSS không tải.
- `aria-current` vẫn tồn tại trong DOM, không phụ thuộc vào class JavaScript.
- Nếu server trả trang 3, **server phải render lại marker** cho trang 3; HTML tĩnh trang 2 không tự biết kết quả mới.
- Mọi URL ở ví dụ là **đường dẫn minh họa**; muốn điều hướng thành công cần nội dung và endpoint tương ứng trên website thực.

### 13.3. Kiểm tra thứ tự bàn phím

Dùng `Tab` từ đầu:

1. Các liên kết menu chính.
2. Các liên kết breadcrumb.
3. Các liên kết bài học trong danh sách.
4. Các liên kết phân trang.

Với mỗi liên kết, `:focus-visible` phải giúp nhìn thấy focus. Một liên kết có `aria-current="page"` **vẫn có thể nhận focus và kích hoạt** nếu nó có `href`.

## 14. Kiểm thử bằng Accessibility Tree, bàn phím và Console

### 14.1. Kiểm thử thủ công

| Kịch bản | Thao tác | Kết quả mong đợi |
|---|---|---|
| Điều hướng chính | Tab qua các link | Tên link rõ ràng, focus nhìn thấy, liên kết điều hướng hoạt động. |
| Trang hiện tại | Đọc link có `aria-current="page"` bằng công nghệ hỗ trợ | Có thông tin tương đương “trang hiện tại” khi môi trường hỗ trợ. |
| Breadcrumb | Duyệt vùng được đặt tên “Đường dẫn phân cấp” | Có thứ tự các cấp và xác định được trang cuối. |
| Phân trang | Tab tới trang 2 rồi Enter sang trang 3 | Sau tải trang 3, nội dung và marker trang hiện tại đúng. |
| Focus khác trang hiện tại | Tab đến một link khác | Marker vẫn ở trang hiện tại; focus có chỉ báo riêng. |
| Tắt CSS | Tải lại trang | Cấu trúc liên kết, breadcrumb và aria-current vẫn có. |
| Tắt JS | Tải lại trang | Điều hướng native và marker server-rendered vẫn hoạt động. |
| Trang lỗi/URL khác | Mở URL mới hoặc endpoint chưa tồn tại | Không hiểu nhầm aria-current là cơ chế chuyển trang hoặc tạo dữ liệu. |
| Trình đọc màn hình | Thử bằng NVDA/VoiceOver/TalkBack nếu có | Ghi kết quả thực tế theo môi trường; không giả định lời công bố giống nhau. |

### 14.2. Kiểm tra các mục hiện tại theo từng tập

Dùng Console trên trang ở mục 13:

```js
const navs = [...document.querySelectorAll("nav")];

for (const nav of navs) {
  const currentItems = [
    ...nav.querySelectorAll("[aria-current]")
  ].filter(element => {
    const value = element.getAttribute("aria-current");
    return value !== null && value !== "" && value !== "false";
  });

  console.log(
    "Tập:",
    nav.getAttribute("aria-label") || "(chưa đặt tên)",
    "Số mục hiện tại:",
    currentItems.length,
    "Tên:",
    currentItems.map(item => item.textContent.trim())
  );
}
```

Với ví dụ:

- Menu chính: **0** marker, vì nó chỉ liệt kê những khu vực lớn.
- Breadcrumb: **1** marker cho “Danh sách bài học”.
- Phân trang: **1** marker cho “2”.

Lưu ý: mã trên kiểm tra theo từng `nav` để **minh họa các tập trong ví dụ**. Trong ứng dụng phức tạp, một tập có thể là một vùng không phải nav, hoặc một nav có các nhóm con độc lập. Hãy xác định **ranh giới tập theo ý nghĩa thực tế**, không dựa vào một selector duy nhất cho mọi trường hợp.

### 14.3. Phát hiện giá trị lạ

```js
const allowed = new Set([
  "page", "step", "location", "date", "time", "true", "false"
]);

const unexpected = [...document.querySelectorAll("[aria-current]")]
  .filter(element => {
    const value = element.getAttribute("aria-current");
    return value !== "" && !allowed.has(value);
  });

console.log("Các mục aria-current có giá trị lạ:", unexpected);
```

Nếu một phần tử dùng `aria-current="active"`, đoạn kiểm tra sẽ giúp phát hiện. Theo WAI-ARIA, token không hợp lệ có thể bị xử lý như `true`, nhưng điều đó **không biến nó thành giá trị nên dùng**.

### 14.4. Accessibility Tree và công nghệ hỗ trợ

Trong Developer Tools (nếu trình duyệt hỗ trợ bảng Accessibility):

1. Chọn liên kết “2” trong phân trang.
2. Kiểm tra **Role** thường là link, **Name** thường là “Trang 2” nếu có `aria-label`, **Current** hoặc thông tin trạng thái tương đương là `page`.
3. Chọn liên kết “Trang 1”; xác nhận nó **không** có trạng thái hiện tại.
4. Kiểm tra landmark nav có tên “Phân trang bài học”.
5. Dùng trình đọc màn hình thật để nghe tên, role và trạng thái; ghi lại môi trường vì lời công bố thay đổi.

Accessibility Tree giúp quan sát dữ liệu ngữ nghĩa, nhưng **không thay thế hoàn toàn kiểm thử bằng bàn phím và trình đọc màn hình**. Một link có marker chính xác mà `href` hỏng hoặc chỉ báo focus biến mất vẫn là lỗi trải nghiệm.

## 15. Những lỗi phổ biến và cách khắc phục

| Lỗi | Vì sao gây vấn đề? | Cách sửa |
|---|---|---|
| Chỉ thêm class `active` cho mục hiện tại | CSS không tự truyền trạng thái “hiện tại” cho công nghệ hỗ trợ. | Thêm `aria-current` với giá trị phù hợp trên mục thực sự hiện tại. |
| Gắn `aria-current` lên `<nav>` thay vì mục con | Không chỉ rõ mục cụ thể trong tập điều hướng. | Đặt trên link/list item đại diện cho trang, bước hoặc vị trí. |
| Gắn `aria-current="page"` cho mọi mục trong menu | Nhiều trang cùng bị công bố là hiện tại. | Chỉ một mục hiện tại trong mỗi tập. |
| Luôn gắn `aria-current="page"` cho mục cha dù ở trang con | Nhầm trang hiện tại với nhóm/chuyên mục chứa trang. | Chỉ đánh dấu phần tử đại diện đúng trang đang hiển thị. |
| Viết `aria-current="active"` | Không phải token hợp lệ, có thể bị hiểu là `true` chung chung. | Dùng `page`, `step` hoặc token chuẩn khác. |
| Viết `aria-current="false"` trên tất cả các link còn lại | Dài dòng không cần thiết. | Bỏ thuộc tính ở các mục không hiện tại. |
| Dùng `aria-current` thay cho `aria-selected` trong tablist | Mục được chọn và vị trí hiện tại là hai khái niệm khác nhau. | Dùng `aria-selected` cho tab phù hợp, triển khai widget đầy đủ. |
| Dùng `aria-current` để báo menu đang mở | Không mô tả trạng thái mở/đóng. | Dùng `aria-expanded` hoặc details/summary native. |
| Đổi `aria-current` khi focus hoặc hover chuyển | Focus/hover không có nghĩa người dùng đã chuyển trang. | Cập nhật khi vị trí/URL/quy trình thực sự thay đổi. |
| Chỉ đổi màu khi click, quên cập nhật marker | Trạng thái nhìn thấy và trạng thái ngữ nghĩa lệch nhau. | Đồng bộ DOM khi điều hướng hoàn tất. |
| Chỉ cập nhật marker mà quên điều hướng hoặc nội dung | ARIA không tự chuyển trang. | Xử lý URL/nội dung bằng link/server/router phù hợp. |
| Dùng `page` cho bước hiện tại của form nhiều bước | Không phản ánh đúng ý nghĩa bước. | Dùng `aria-current="step"`. |
| Dùng `page` cho ngày hiện tại trong lịch | Không phản ánh đúng ngữ cảnh ngày. | Dùng `aria-current="date"` khi thực sự biểu diễn ngày hiện tại. |
| Đặt marker vào mục lục tĩnh rồi không cập nhật khi vị trí thay đổi | Người dùng nhận trạng thái cũ/sai. | Bỏ marker hoặc triển khai theo dõi vị trí thật. |
| Gắn cả class `active` và `aria-current` nhưng cập nhật lệch | Người nhìn và người nghe nhận thông tin khác nhau. | Cho CSS dựa trên `[aria-current]` hoặc đồng bộ một nguồn trạng thái. |
| Nghĩ `aria-current` làm link không bấm được | Trạng thái ARIA không đổi khả năng kích hoạt của link. | Giữ `href` khi cần liên kết, hoặc dùng văn bản nếu cố ý không điều hướng. |
| Dùng tên link chung “Xem thêm” rồi chỉ thêm marker | Trạng thái không sửa được tên điểm đến thiếu rõ nghĩa. | Viết tên liên kết cụ thể. |
| Không đặt tên cho nhiều vùng `nav` | Người dùng khó phân biệt menu chính, breadcrumb, phân trang. | Dùng nhãn vùng điều hướng rõ nghĩa. |
| Không kiểm tra khi JavaScript bị tắt | Marker do JS dựng có thể biến mất hoặc không còn phù hợp. | Ưu tiên HTML server-rendered cho navigation chính; có fallback hữu ích. |
| Không giữ chỉ báo focus do CSS nhấn mạnh current | Người dùng bàn phím không biết đang focus ở đâu. | Thiết kế `:focus-visible` riêng, dễ nhìn thấy. |

## 16. Bài tập thực hành

### Bài 1 — Chọn giá trị phù hợp

Với mỗi tình huống, chọn giá trị đúng nhất của `aria-current`:

1. Liên kết “Biểu mẫu” dẫn đến chính trang HTML đang xem trong menu.
2. Mục “Bước 2: Xác nhận thông tin” của quy trình đăng ký đang thực hiện.
3. Ngày 16/12 trong lịch biểu, được xác nhận là ngày hiện tại theo ngữ cảnh lịch.
4. Vị trí hiện tại trong sơ đồ quy trình.
5. Một mục hiện tại trong tập mà không có loại cụ thể hơn.
6. Liên kết “Trang chủ” không phải trang đang xem.

Giải thích vì sao không nên dùng `true` cho mọi tình huống khi đã có token cụ thể hơn.

### Bài 2 — Sửa menu có nhiều mục hiện tại

Cho đoạn HTML:

```html
<nav aria-label="Điều hướng chính">
  <a href="/" aria-current="page">Trang chủ</a>
  <a href="/html" class="active">HTML</a>
  <a href="/css" aria-current="page">CSS</a>
</nav>
```

Giả sử URL hiện tại là `/html`. Hãy:

1. Sửa để chỉ liên kết “HTML” đại diện trang hiện tại.
2. Đưa CSS tô đậm về một selector dựa trên `aria-current`.
3. Giải thích vì sao Tab tới “CSS” không biến “CSS” thành trang hiện tại.
4. Nêu cách kiểm tra kết quả trong Accessibility Tree.

### Bài 3 — Viết breadcrumb

Tạo breadcrumb cho trang:

```text
Trang chủ → Khóa học → Phát triển web → HTML cơ bản
```

Yêu cầu:

- Dùng `<nav>` được đặt tên “Đường dẫn phân cấp”.
- Dùng `<ol>` và các liên kết có `href` hợp lý.
- Đánh dấu đúng mục hiện tại bằng `aria-current="page"`.
- Viết thêm phiên bản **mục cuối là văn bản thường** và giải thích khi nào `aria-current` có thể bỏ qua.

### Bài 4 — Phân trang và tên liên kết

Tạo bộ phân trang của danh sách bài học gồm 4 trang, giả định đang ở trang 3. Mỗi trang có URL `/bai-hoc?page=N`.

Yêu cầu:

1. Chỉ mục “3” nhận `aria-current="page"`.
2. Có nhãn nav “Phân trang bài học”.
3. Tên liên kết số có ngữ cảnh “Trang N”.
4. Nút/đường dẫn “Trang trước” và “Trang sau” là liên kết thật khi có trang tương ứng.
5. Kiểm tra bằng Tab và Enter; giải thích điều gì phải đổi khi chuyển sang trang 4.

### Bài 5 — Quy trình đăng ký nhiều bước

Một quy trình có bốn bước:

1. Tạo tài khoản.
2. Chọn khóa học.
3. Xác nhận thông tin.
4. Hoàn tất.

Người dùng đang ở bước 3. Hãy viết HTML có `<ol>`, đánh dấu `aria-current="step"` đúng mục và dùng văn bản “đã hoàn thành” cho các bước trước. Giải thích tại sao `aria-current` không dùng để đánh dấu mọi bước đã hoàn tất.

### Bài 6 — Cập nhật khi fragment thay đổi

Với mục lục gồm ba liên kết `#tong-quan`, `#noi-dung`, `#bai-tap`:

1. Viết HTML các section có `id` tương ứng.
2. Viết JavaScript dùng `hashchange` để gắn `aria-current="location"` vào duy nhất liên kết trùng fragment.
3. Khi URL không có fragment phù hợp, không đánh dấu mục nào.
4. Tắt JavaScript, xác nhận liên kết fragment vẫn dùng được.
5. Giải thích hạn chế của việc theo dõi `location.hash` nếu người dùng chỉ cuộn mà không đổi URL.

### Bài 7 — Phân biệt ARIA trong widget

Xác định thuộc tính hoặc cơ chế thích hợp:

- Một tab trong tablist đang được chọn để hiện tabpanel.
- Một menu disclosure đang mở.
- Một liên kết trong breadcrumb đại diện cho trang hiện tại.
- Một button bật/tắt tính năng đang ở trạng thái bật.
- Một liên kết khác đang nhận focus bằng Tab nhưng không phải trang hiện tại.

Giải thích vì sao không thể thay tất cả bằng `aria-current`.

### Bài 8 — Kiểm thử thực tế

Dùng ví dụ ở mục 13, lập một bảng kiểm thử với **ít nhất tám dòng**:

- Xác nhận marker của breadcrumb.
- Xác nhận marker của bộ phân trang.
- Kiểm tra menu chính không đánh dấu sai mục cha.
- Tab từ đầu đến cuối trang.
- Dùng Enter trên liên kết sang trang khác.
- Kiểm tra focus và current là hai trạng thái độc lập.
- Kiểm tra role/name/current trong Accessibility Tree.
- Tắt CSS.
- Tắt JavaScript.
- Thử trình đọc màn hình nếu có.

Mỗi dòng ghi **môi trường, bước thao tác, kết quả mong đợi, kết quả quan sát**. Nếu chưa có endpoint thực, đánh dấu bước chuyển trang là **chưa kiểm chứng** thay vì kết luận thành công.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) `page`; (2) `step`; (3) `date`; (4) `location`; (5) `true`; (6) bỏ thuộc tính hoặc dùng `false`. Token cụ thể giúp cung cấp ý nghĩa chính xác hơn cho công nghệ hỗ trợ.

**Bài 2:**

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/html" aria-current="page">HTML</a>
  <a href="/css">CSS</a>
</nav>
```
```css
nav a[aria-current="page"] {
  font-weight: 700;
  text-decoration-thickness: 0.2em;
}

nav a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Focus ở “CSS” chỉ thể hiện điều khiển đang nhận bàn phím; URL vẫn là `/html` nên HTML giữ trạng thái current cho liên kết HTML.

**Bài 3:**

```html
<nav aria-label="Đường dẫn phân cấp">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/khoa-hoc/web">Phát triển web</a></li>
    <li><a href="/khoa-hoc/web/html" aria-current="page">HTML cơ bản</a></li>
  </ol>
</nav>
```

Nếu mục cuối không cần link, có thể thay bằng `<li>HTML cơ bản</li>`. Theo mẫu breadcrumb APG, trạng thái `aria-current` **là tùy chọn** trong trường hợp mục cuối không phải link.

**Bài 4:** Ví dụ phần chính:

```html
<nav aria-label="Phân trang bài học">
  <a href="/bai-hoc?page=2">Trang trước</a>
  <a href="/bai-hoc?page=1" aria-label="Trang 1">1</a>
  <a href="/bai-hoc?page=2" aria-label="Trang 2">2</a>
  <a href="/bai-hoc?page=3"
     aria-label="Trang 3" aria-current="page">3</a>
  <a href="/bai-hoc?page=4" aria-label="Trang 4">4</a>
  <a href="/bai-hoc?page=4">Trang sau</a>
</nav>
```

Khi thực sự xem trang 4, marker phải chuyển sang liên kết “4”; liên kết “Trang sau” cần được bỏ, vô hiệu hóa đúng ngữ nghĩa hoặc thay đổi theo quy tắc phân trang, không giữ URL vượt phạm vi.

**Bài 5:**

```html
<nav aria-label="Các bước đăng ký">
  <ol>
    <li>1. Tạo tài khoản — đã hoàn thành</li>
    <li>2. Chọn khóa học — đã hoàn thành</li>
    <li aria-current="step">3. Xác nhận thông tin</li>
    <li>4. Hoàn tất</li>
  </ol>
</nav>
```

Chỉ bước 3 đang diễn ra; hoàn thành là **trạng thái khác** với hiện tại.

**Bài 6:** Có thể dùng cách ở mục 12.2 với danh sách liên kết thay bằng ba fragment yêu cầu. Logic: duyệt mọi liên kết, nếu `href` trùng `location.hash` thì `setAttribute("aria-current","location")`, ngược lại `removeAttribute("aria-current")`. Hãy gọi khi tải trang và sau `hashchange`. Nếu chỉ cuộn trang, hash không nhất thiết thay đổi.

**Bài 7:** Tab được chọn → `aria-selected`; vùng mở → `aria-expanded` hoặc HTML native phù hợp; breadcrumb hiện tại → `aria-current="page"`; nút bật/tắt → `aria-pressed` khi đúng mô hình; link focus → cơ chế focus native và CSS `:focus-visible`. Các trạng thái biểu đạt **những câu hỏi khác nhau**.

**Bài 8:** Không có kết quả “đạt” chung cho mọi thiết bị. Ghi rõ trình duyệt, hệ điều hành, công nghệ hỗ trợ nếu có và hành vi quan sát; đừng đánh đồng sự tồn tại của thuộc tính với hiệu quả trải nghiệm.

</details>

## 17. Ghi nhớ và tài liệu tham khảo

- `aria-current` biểu đạt **mục hiện tại trong một tập các mục liên quan**, không tạo điều hướng, không thay URL và không di chuyển focus.
- Chọn đúng token: `page` cho trang, `step` cho bước, `location` cho vị trí, `date` cho ngày, `time` cho thời gian, `true` nếu không có loại cụ thể; `false` hoặc bỏ thuộc tính khi không hiện tại.
- **Mỗi tập chỉ nên có một mục hiện tại**. Các tập khác nhau như breadcrumb và phân trang có thể có marker riêng nếu đúng ngữ cảnh.
- Kết hợp `<nav>` được đặt tên rõ, liên kết có `href` thật, tên link phân biệt và CSS dựa trên `aria-current`. Không chỉ dựa vào màu.
- **Focus không đồng nghĩa current**. `aria-selected`, `aria-expanded` và `aria-pressed` diễn tả trạng thái khác; không thay thế lẫn nhau.
- Với điều hướng server-rendered, cập nhật marker theo **trang thực sự trả về**. Với giao diện không tải lại toàn trang, đồng bộ marker với router/fragment khi vị trí thay đổi.
- Kiểm thử bằng **Tab/Enter, Accessibility Tree, trình đọc màn hình, tắt CSS/JavaScript**, và kiểm tra số mục hiện tại trong từng tập; không dựa riêng vào ảnh chụp màn hình.

Tài liệu tham khảo:

- [WAI-ARIA 1.2 — aria-current state](https://www.w3.org/TR/wai-aria-1.2/#aria-current)
- [MDN — ARIA: aria-current attribute](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-current)
- [MDN — Element.ariaCurrent](https://developer.mozilla.org/en-US/docs/Web/API/Element/ariaCurrent)
- [W3C WAI — ARIA26: Using aria-current to identify the current item in a set](https://www.w3.org/WAI/WCAG21/Techniques/aria/ARIA26)
- [W3C WAI — Breadcrumb Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/breadcrumb/)
- [MDN — ARIA: aria-selected attribute](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-selected)
- [MDN — Accessibility: ARIA](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA)
