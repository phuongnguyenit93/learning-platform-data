# Tạo trang giới thiệu với landmark, điều hướng và skip link

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập sơ đồ nội dung của một **trang giới thiệu** (*introduction/landing page*) trước khi viết CSS, xác định tên trang, mục tiêu, các mục nội dung và hành động chính.
- Xây dựng HTML đúng ngữ nghĩa với `header`, `nav`, `main`, `section`, `aside` và `footer`; giải thích các **landmark** giúp người dùng công nghệ hỗ trợ điều hướng nhanh ra sao.
- Phân biệt `header`/`footer` cấp trang với `header`/`footer` bên trong `article` hoặc `section`; không coi mọi phần tử có tên giống nhau đều tạo landmark cấp trang.
- Tạo **một vùng `main` chính**, thứ tự heading `h1` → `h2` → `h3` hợp lý và các `section` có chủ đề rõ.
- Tạo menu bằng `nav`, `ul`, `li` và `a href` thật; dùng nhãn rõ cho những vùng điều hướng khác nhau.
- Tạo **skip link** đầu trang bằng fragment URL, giúp người dùng bàn phím bỏ qua menu lặp lại và chuyển tới nội dung chính ngay cả khi JavaScript không chạy.
- Phân biệt fragment `#id` với URL điều hướng trang; kiểm tra ID duy nhất, đích tồn tại, khả năng cuộn tới đích và hành vi focus.
- Viết CSS vừa đủ để skip link **ẩn khỏi vị trí nhìn bình thường nhưng hiện rõ khi nhận focus**, trong khi vẫn hiện thành liên kết văn bản nếu CSS bị vô hiệu hóa.
- Tổ chức layout responsive mà **không làm sai thứ tự đọc**, không dùng CSS hoặc JavaScript để tạo duy nhất nội dung bắt buộc.
- Hoàn thành một **trang giới thiệu dịch vụ tìm phòng giả định** bằng một tệp HTML độc lập, có điều hướng, skip link, các section, aside, phần hỏi đáp và thông tin liên hệ.
- Sử dụng HTML checker, DevTools, bàn phím, chế độ không CSS/JS, zoom lớn và công nghệ hỗ trợ để xác minh trang thực sự dễ tiếp cận.

## 1. Bài toán: tạo trang giới thiệu mà người dùng có thể định hướng

Giả sử bạn được giao dựng một **trang giới thiệu dịch vụ tìm phòng**. Trang chỉ dùng cho bài thực hành, không đại diện cho một dịch vụ hoặc thông tin giao dịch thật.

Trang cần giới thiệu:

1. Dịch vụ hỗ trợ người xem phòng tìm hiểu thông tin gì.
2. Ba lợi ích chính của việc đối chiếu giá, điều kiện thuê và thời điểm xem phòng.
3. Các bước cơ bản để tìm hiểu một phòng và gửi yêu cầu.
4. Lưu ý rằng giá, cọc, lịch và điều kiện cần được xác nhận.
5. Một phương án liên hệ minh họa.
6. Liên kết điều hướng tới các phần của **chính trang này**.

Người dùng có thể đến bằng nhiều cách:

- Người dùng chuột xem menu và nhấn vào mục mình quan tâm.
- Người dùng bàn phím nhấn **Tab** qua từng liên kết.
- Người dùng trình đọc màn hình duyệt theo landmark, heading hoặc danh sách link.
- Người dùng điện thoại phóng to nội dung, bật cỡ chữ lớn.
- Người dùng mở trang khi CSS bị chặn, JavaScript tắt hoặc mạng rất chậm.

Nếu trang chỉ được dàn bằng một chuỗi `div` không có tiêu đề hoặc liên kết thật, người dùng khó tìm nhanh nội dung chính. Nếu menu dài xuất hiện đầu mỗi trang và không có skip link, người dùng bàn phím có thể phải Tab qua nhiều liên kết lặp lại trước khi đến nội dung cần đọc.

**Mục tiêu sản phẩm:** tạo cấu trúc để người dùng biết “mình đang ở trang nào”, “đâu là nội dung chính” và “làm sao đi đến phần quan tâm” mà không cần đoán dựa trên vị trí thị giác.

## 2. Thiết kế cấu trúc trước khi viết HTML

Trước khi chọn màu và bố cục, viết một bản đồ nội dung:

```text
Trang giới thiệu dịch vụ tìm phòng
│
├── Skip link: Bỏ qua điều hướng, đến nội dung chính
│
├── Header cấp trang
│   ├── Tên website (văn bản)
│   └── Navigation: Chính
│       ├── Giới thiệu
│       ├── Lợi ích
│       ├── Quy trình
│       └── Liên hệ
│
├── Main: Nội dung chính
│   ├── H1: Giới thiệu dịch vụ tìm phòng
│   ├── Navigation: Trong trang (mục lục)
│   ├── Section: Giới thiệu (H2)
│   ├── Section: Lợi ích (H2)
│   │   ├── Lợi ích 1 (H3)
│   │   ├── Lợi ích 2 (H3)
│   │   └── Lợi ích 3 (H3)
│   ├── Section: Quy trình (H2)
│   │   ├── Bước 1 (H3)
│   │   ├── Bước 2 (H3)
│   │   └── Bước 3 (H3)
│   ├── Section: Câu hỏi thường gặp (H2)
│   │   └── Details/Summary cho giải thích bổ sung
│   ├── Aside: Lưu ý quan trọng (H2)
│   └── Section: Liên hệ (H2)
│
└── Footer cấp trang
    └── Chú thích đây là mẫu học tập
```

Sơ đồ trên **không phải cú pháp HTML**. Nó là bản mô tả thứ tự nội dung để quyết định phần tử nào phù hợp. Người đọc theo tuyến tính có thể đi từ tên trang tới từng chủ đề, thông tin lưu ý và cuối cùng là liên hệ.

### Đừng dùng CSS để sửa thứ tự nội dung

Nếu trong DOM phần “Liên hệ” được đặt trước “Lợi ích”, nhưng CSS Grid hiển thị “Lợi ích” trước trên màn hình, người dùng bàn phím và trình đọc màn hình có thể gặp thứ tự khác cách nhìn.

Với một trang giới thiệu đơn giản, hãy chọn **thứ tự HTML là thứ tự đọc hợp lý**, sau đó mới sử dụng CSS để tạo cột, khoảng cách và nền.

## 3. Landmark là gì và giúp điều hướng thế nào?

**Landmark** là những vùng có vai trò điều hướng quan trọng trong trang. Công nghệ hỗ trợ có thể cho phép người dùng nhảy giữa các vùng như banner, navigation, main, complementary và contentinfo mà không cần đọc lần lượt mọi dòng.

HTML có các phần tử ngữ nghĩa thường tự mang landmark phù hợp trong **đúng ngữ cảnh**:

| Phần tử | Landmark/ý nghĩa thường gặp | Dùng cho trang giới thiệu |
| --- | --- | --- |
| `header` cấp trang | **banner** | Danh tính trang và điều hướng đầu trang. |
| `nav` | **navigation** | Các liên kết điều hướng cùng mục đích. |
| `main` | **main** | Nội dung chính duy nhất của trang hiện tại. |
| `aside` | **complementary** khi ở ngữ cảnh thích hợp | Thông tin phụ liên quan tới nội dung chính. |
| `footer` cấp trang | **contentinfo** | Thông tin chân trang, chú thích, chính sách hoặc liên hệ. |
| `section` có tên truy cập | Có thể tạo **region** landmark | Một phần nội dung có chủ đề riêng, cần được nhận diện như vùng. |

Không phải cứ đặt một `section` vào HTML là mọi công nghệ hỗ trợ sẽ công bố nó như một region có tên. Một `section` **có accessible name** (chẳng hạn thông qua `aria-labelledby` trỏ tới heading) có thể được công bố như một vùng region.

`article` đại diện nội dung có thể tồn tại tương đối độc lập, ví dụ một bài viết, tin tức hoặc bài đăng. Nó không thay thế `main` và không phải lựa chọn mặc định cho mọi thẻ chỉ vì CSS cần bo góc.

### Landmark giúp gì ngoài việc “đúng chuẩn”?

Một người đọc màn hình có thể muốn:

- “Đi thẳng tới **main**”.
- “Liệt kê các vùng **navigation**”.
- “Tới **complementary** để xem lưu ý”.
- “Đọc mục **Quy trình** theo heading”.

Nếu toàn bộ trang là những `div` đặt tên class như `menu`, `content`, `footer`, người dùng vẫn có thể đọc văn bản, nhưng **không nhận được cùng thông tin landmark từ bản thân tên class**.

Ví dụ:

```html
<div class="header">...</div>
<div class="nav">...</div>
<div class="main">...</div>
```

Các class này hữu ích cho CSS nhưng **không tự biến phần tử thành banner, navigation hoặc main landmark**.

Tốt hơn:

```html
<header>...</header>
<nav aria-label="Chính">...</nav>
<main>...</main>
```

Ưu tiên **HTML có ngữ nghĩa gốc**; không thêm `role="banner"` vào `header` cấp trang nếu vai trò đã được HTML cung cấp phù hợp.

## 4. `header` và `footer` không phải lúc nào cũng là landmark cấp trang

Một nhầm lẫn phổ biến là nghĩ mọi `header` đều tạo banner và mọi `footer` đều tạo contentinfo.

Trên trang tổng thể:

```html
<body>
  <header>
    <p>Tên website</p>
  </header>

  <main>
    <h1>Giới thiệu</h1>
    <p>Nội dung chính.</p>
  </main>

  <footer>
    <p>Thông tin chân trang.</p>
  </footer>
</body>
```

`header` và `footer` ở cấp này thường biểu thị banner/contentinfo của tài liệu.

Nhưng trong một bài viết:

```html
<article aria-labelledby="tieu-de-bai-viet">
  <header>
    <h2 id="tieu-de-bai-viet">Cách kiểm tra phí thuê</h2>
    <p>Thông tin tổng quan của bài viết.</p>
  </header>

  <p>Văn bản nội dung bài viết.</p>

  <footer>
    <p>Ghi chú riêng của bài viết.</p>
  </footer>
</article>
```

Hai phần tử `header`/`footer` ở trong `article` là **đầu và cuối của bài viết**, không tự trở thành banner/contentinfo toàn trang. Ngữ cảnh chứa chúng quyết định vai trò được công bố.

### Có nên lặp nhiều `header`?

HTML có thể có header cục bộ trong nhiều section/article hợp lệ. Tuy nhiên, một trang giới thiệu đơn giản thường chỉ cần **một header cấp trang**, rõ ràng. Không tạo nhiều banner cấp trang tùy tiện hoặc thêm ARIA role để ép mỗi khối thành một banner.

## 5. `main`: điểm đích quan trọng nhất của skip link

`main` bao phần nội dung **chính của trang hiện tại**, khác với các phần lặp lại như danh tính website, menu toàn cục hoặc footer.

```html
<main id="noi-dung-chinh" tabindex="-1">
  <h1>Giới thiệu dịch vụ tìm phòng</h1>
  <p>Nội dung chính bắt đầu ở đây.</p>
</main>
```

Ba phần đáng chú ý:

- `main` cung cấp ngữ nghĩa **main landmark**.
- `id="noi-dung-chinh"` là đích của URL fragment `#noi-dung-chinh`.
- `tabindex="-1"` cho phép Element có thể được nhận focus **theo chương trình hoặc theo một số cơ chế điều hướng fragment của trình duyệt**, nhưng **không đưa nó vào chuỗi Tab tuần tự** như một điều khiển thông thường.

**Không thêm `tabindex="0"` một cách máy móc** chỉ để tạo skip link. Điều đó đưa vùng main vào thứ tự Tab thông thường và có thể tạo một điểm dừng không cần thiết khi người dùng duyệt trang.

### Bao nhiêu main?

Đối với một tài liệu trang thông thường, mục tiêu là **một vùng main đang hiển thị** mô tả nội dung chính. Không chia mỗi section thành một `main` hoặc tạo một main cho header và một main cho form.

Sai:

```html
<main><h1>Giới thiệu</h1></main>
<main><h2>Liên hệ</h2></main>
```

Đúng:

```html
<main>
  <h1>Giới thiệu</h1>

  <section aria-labelledby="tieu-de-lien-he">
    <h2 id="tieu-de-lien-he">Liên hệ</h2>
  </section>
</main>
```

Có những giao diện phức tạp thay thế màn hình và dùng vùng ẩn, nhưng với trang giới thiệu cơ bản nên giữ một main rõ ràng và không dùng `hidden` để giấu duy nhất nội dung cần đọc.

### Đặt main ở đâu?

`main` thường là phần tử con trực tiếp hoặc nằm trong cấu trúc phù hợp của `body`, nhưng không được dùng như một mảnh nội dung lồng trong `nav` hay `header`. Trong mẫu bài này, `main` được đặt giữa header cấp trang và footer cấp trang.

## 6. `nav`: nhóm liên kết có chức năng điều hướng

Menu chính thường nên viết:

```html
<nav aria-label="Chính">
  <ul>
    <li><a href="#gioi-thieu">Giới thiệu</a></li>
    <li><a href="#loi-ich">Lợi ích</a></li>
    <li><a href="#quy-trinh">Quy trình</a></li>
    <li><a href="#lien-he">Liên hệ</a></li>
  </ul>
</nav>
```

Lý do chọn cấu trúc:

- `nav` biểu thị **vùng điều hướng**.
- `aria-label="Chính"` giúp phân biệt menu này với menu khác nếu trang có nhiều vùng điều hướng.
- `ul`/`li` diễn đạt một tập các lựa chọn liên kết **không cần thứ tự bước**.
- `a href="#..."` là **liên kết thật**, có hành vi bàn phím, sao chép địa chỉ và điều hướng fragment mặc định.
- CSS có thể làm danh sách này nằm ngang; thứ tự DOM vẫn là thứ tự liên kết.

### Có bắt buộc mọi danh sách link đều nằm trong nav?

Không. `nav` dành cho **nhóm liên kết điều hướng quan trọng**. Một liên kết đơn lẻ tới điều khoản trong đoạn văn hoặc một danh sách tài liệu tham khảo không nhất thiết phải được bọc bằng `nav`.

Không nên lồng hàng loạt `nav` chỉ để đạt số lượng landmark nhiều hơn. Quá nhiều vùng điều hướng trùng tên có thể khiến người dùng trình đọc màn hình khó chọn đúng.

## 7. Nhiều `nav` trên một trang: đặt tên để phân biệt

Trang có thể có:

1. Menu chính của website.
2. Mục lục điều hướng **trong chính trang giới thiệu**.

Ví dụ:

```html
<header>
  <nav aria-label="Chính">
    <ul>
      <li><a href="#gioi-thieu">Giới thiệu</a></li>
      <li><a href="#lien-he">Liên hệ</a></li>
    </ul>
  </nav>
</header>

<main id="noi-dung-chinh">
  <h1>Giới thiệu dịch vụ</h1>

  <nav aria-label="Mục lục trang">
    <ul>
      <li><a href="#loi-ich">Đến các lợi ích</a></li>
      <li><a href="#quy-trinh">Đến quy trình</a></li>
    </ul>
  </nav>
</main>
```

Tên “Chính” và “Mục lục trang” mô tả **mục đích khác nhau** của hai navigation landmark.

`aria-label` không cần chứa từ “navigation” hoặc “điều hướng” trong mọi trường hợp, vì nhiều công nghệ hỗ trợ đã công bố vai trò navigation riêng. Điều quan trọng là tên đủ phân biệt.

### `aria-labelledby` khi menu có heading nhìn thấy

Nếu đã có một tiêu đề hiển thị dành cho menu, có thể dùng tiêu đề đó để đặt tên:

```html
<nav aria-labelledby="tieu-de-muc-luc">
  <h2 id="tieu-de-muc-luc">Mục lục trang</h2>
  <ul>
    <li><a href="#loi-ich">Lợi ích</a></li>
    <li><a href="#quy-trinh">Quy trình</a></li>
  </ul>
</nav>
```

Đây là một cách tốt để tránh có nhãn riêng không xuất hiện trên màn hình. **Không bắt buộc vừa `aria-label` vừa `aria-labelledby`** cho cùng một vùng; chọn cơ chế phù hợp, kiểm tra tên truy cập thực tế và tránh tạo ID trùng.

### Link hiện tại trong hệ thống nhiều trang

Ở một website nhiều trang, có thể dùng:

```html
<a href="/gioi-thieu" aria-current="page">Giới thiệu</a>
```

`aria-current="page"` thông báo liên kết tương ứng với **trang hiện tại** theo ngữ cảnh. Với menu fragment trong cùng một trang, đừng gắn `aria-current="page"` cho mọi mục hoặc tưởng nó tự đổi khi người dùng cuộn. Nếu muốn công bố mục hiện tại, cần xác định trạng thái thực và dùng giá trị phù hợp; ví dụ mẫu dưới đây **không cần** cơ chế đó.

## 8. Skip link giải quyết vấn đề gì?

Một trang có nhiều liên kết menu lặp lại đầu trang. Người dùng bàn phím có thể phải Tab qua từng liên kết trước khi đến form hoặc nội dung chính.

**Skip link** là một liên kết được đặt gần đầu `body`, trước những liên kết điều hướng lặp lại, cho phép bỏ qua vùng này.

```html
<body>
  <a href="#noi-dung-chinh">
    Bỏ qua điều hướng, đến nội dung chính
  </a>

  <header>...</header>

  <main id="noi-dung-chinh" tabindex="-1">
    <h1>Giới thiệu</h1>
  </main>
</body>
```

Không cần JavaScript để một liên kết fragment hoạt động trong trình duyệt có hỗ trợ điều hướng HTML thông thường.

### Vì sao skip link phải xuất hiện sớm?

Nếu đặt skip link **sau** toàn bộ menu, người dùng đã phải đi qua điều muốn bỏ qua. Mẫu phù hợp là **phần tử nhận focus đầu tiên hoặc gần đầu nhất** khi từ đầu trang nhấn Tab, trước menu chính.

### Văn bản link phải nêu đích

Không tốt:

```html
<a href="#noi-dung-chinh">Bỏ qua</a>
```

Rõ hơn:

```html
<a href="#noi-dung-chinh">
  Bỏ qua điều hướng, đến nội dung chính
</a>
```

Tên link nói rõ người dùng bỏ qua cái gì và sẽ tới đâu; hữu ích khi duyệt danh sách link bằng trình đọc màn hình.

### Vì sao dùng `href="#noi-dung-chinh"`?

`#noi-dung-chinh` là **fragment identifier**. Trình duyệt tìm phần tử có `id="noi-dung-chinh"` trong tài liệu hiện tại, rồi điều hướng tới vị trí tương ứng.

Điều kiện tối thiểu:

1. `href` chứa ID đúng chính tả.
2. Phần tử đích **tồn tại**.
3. Giá trị ID **duy nhất**.
4. Phần tử đích không bị ẩn hoặc vô hiệu hóa do một thiết kế sai.
5. Người dùng có thể đọc nội dung tiếp theo và Tab tới các điều khiển theo hướng dự kiến.

Đừng viết `href="#"` rồi gọi một hàm JavaScript để “bỏ qua” nếu không cần. Khi script lỗi, đó không còn là đường dự phòng hữu dụng.

## 9. CSS cho skip link: ẩn về thị giác khi chưa focus, hiện rõ khi focus

Nếu skip link luôn hiện đầu trang, nó vẫn là liên kết hợp lệ. Tuy nhiên, trên giao diện thiết kế, người ta thường muốn nó chỉ hiện khi người dùng bàn phím đi tới.

Một mẫu:

```css
.skip-link {
  position: absolute;
  top: 0.5rem;
  left: 0.5rem;
  z-index: 1000;
  padding: 0.65rem 0.9rem;
  color: #102c3a;
  background: #ffffff;
  border: 2px solid currentColor;
  transform: translateY(-180%);
}

.skip-link:focus,
.skip-link:focus-visible {
  transform: translateY(0);
  outline: 3px solid #145f84;
  outline-offset: 3px;
}
```

HTML:

```html
<a class="skip-link" href="#noi-dung-chinh">
  Bỏ qua điều hướng, đến nội dung chính
</a>
```

Ý nghĩa:

- Link vẫn nằm trong HTML và có `href`.
- CSS đưa nó ra ngoài vị trí nhìn thường thấy, **không loại link khỏi thứ tự Tab**.
- Khi nhận focus, transform trở lại 0 để link được nhìn thấy.
- Màu chữ/nền và viền có độ tương phản rõ.
- Khi CSS lỗi, link **hiển thị như một liên kết thông thường ở đầu trang** — một phương án giảm cấp sử dụng được.

### Cách ẩn dễ gây lỗi

Không dùng mẫu sau cho skip link:

```css
.skip-link {
  display: none;
}
```

`display:none` thường khiến liên kết không tham gia focus/điều hướng thông thường, nên người dùng bàn phím không thể tới để kích hoạt.

Tương tự, `visibility:hidden` thường không phải cách giấu một điều khiển cần nhận focus. Nếu dùng `opacity:0` mà không đảm bảo link **hiện khi focus**, người dùng có thể Tab tới một mục đang vô hình.

**Nguyên tắc:** “ẩn khi không focus” phải đi cùng “hiển thị khi focus” và cần được thử trên trình duyệt thật.

### Không chỉ báo focus bằng đổi màu rất nhẹ

```css
a:focus-visible {
  outline: 3px solid #145f84;
  outline-offset: 3px;
}
```

Dấu focus giúp người dùng biết mình đang ở đâu. Đừng xóa `outline` toàn cục mà không có phương án rõ ràng. `:focus-visible` hữu ích cho việc điều chỉnh theo kiểu tương tác, nhưng vẫn nên thử focus của skip link qua `:focus` để nó xuất hiện đáng tin hơn trên môi trường mục tiêu.

## 10. Skip link: cuộn tới đích và focus không hoàn toàn là một việc

Nhấn một fragment link thường giúp trình duyệt **cuộn tới phần tử đích**. Nhưng việc focus chính xác đi đâu sau khi kích hoạt có thể chịu ảnh hưởng của trình duyệt và loại phần tử.

Vì thế, mẫu thường đặt:

```html
<main id="noi-dung-chinh" tabindex="-1">
  <h1>Giới thiệu dịch vụ tìm phòng</h1>
</main>
```

`tabindex="-1"` cho phép main có thể nhận focus bằng những cơ chế điều hướng hoặc chương trình nhất định mà không tạo điểm dừng Tab thường xuyên.

### Vì sao cần kiểm tra hành vi thật?

Một kiểm thử hữu ích:

1. Tải trang ở đầu tài liệu.
2. Nhấn **Tab**: skip link phải trở thành mục focus nhìn thấy.
3. Nhấn **Enter**: màn hình chuyển tới main; địa chỉ có thể xuất hiện fragment.
4. Quan sát vùng nào nhận focus theo cách trình duyệt đang dùng.
5. Nhấn Tab tiếp: focus có tiến tới điều khiển thích hợp **sau vùng đích** không?
6. Thử lại trên các trình duyệt/công nghệ hỗ trợ thuộc phạm vi sản phẩm.

Không khẳng định mọi trình duyệt luôn đặt `document.activeElement` vào `main` theo một cách giống nhau chỉ vì đã thêm `tabindex="-1"`. **Chức năng cần đạt là người dùng bỏ qua menu được và tiếp tục đọc/thao tác từ nội dung chính**, không chỉ là URL có fragment.

### Nếu một ứng dụng tự quản lý điều hướng

Trong ứng dụng JavaScript cập nhật nội dung mà **không tải trang mới**, có thể cần quản lý focus theo ý định khi chuyển màn hình. Nhưng trang giới thiệu của bài này dùng liên kết fragment HTML gốc, **không cần viết `onclick` và `focus()` chỉ để tạo skip link**.

## 11. Header dính và phần đích bị che: `scroll-margin-top`

Giả sử một trang có header `position:sticky` hoặc `position:fixed`. Khi kích hoạt `href="#quy-trinh"`, trình duyệt có thể cuộn tới heading nhưng heading lại bị header che.

Đây là vấn đề **bố cục**, không phải lý do bỏ fragment link.

Một cách điều chỉnh:

```css
html {
  scroll-padding-top: 5rem;
}

section[id],
main[id] {
  scroll-margin-top: 5rem;
}
```

Các giá trị chỉ để minh họa và cần được kiểm tra với chiều cao header thực tế. Không nhất thiết dùng cả hai trong mọi thiết kế; hãy chọn quy tắc phù hợp, tránh tạo khoảng trắng quá lớn.

Không nên dùng JavaScript cuộn cưỡng ép sau mỗi click nếu điều hướng fragment HTML gốc cùng CSS đã đáp ứng yêu cầu. Nếu có hiệu ứng cuộn mượt, cân nhắc người dùng muốn giảm chuyển động.

```css
@media (prefers-reduced-motion: reduce) {
  html {
    scroll-behavior: auto;
  }
}
```

Trong trang mẫu hoàn chỉnh bên dưới, header **không dính** để giữ cấu trúc đơn giản. Phần này chỉ giúp bạn chẩn đoán khi mở rộng dự án.

## 12. Heading: cấu trúc nội dung quan trọng hơn cỡ chữ

Một trang giới thiệu nên có tiêu đề nội dung chính rõ ràng:

```html
<main>
  <h1>Giới thiệu dịch vụ tìm phòng</h1>

  <section aria-labelledby="tieu-de-loi-ich">
    <h2 id="tieu-de-loi-ich">Lợi ích</h2>

    <h3>Đối chiếu chi phí</h3>
    <p>Đọc tiền thuê, tiền cọc và các khoản phí khác.</p>

    <h3>Hiểu quy trình</h3>
    <p>Biết khi nào cần xác nhận lịch xem phòng.</p>
  </section>
</main>
```

- `h1` xác định chủ đề chính của trang.
- `h2` chia các chủ đề lớn.
- `h3` mô tả các phần nhỏ nằm dưới chủ đề `h2`.
- Dùng CSS để thay cỡ chữ; **không chọn `h4` chỉ vì nó nhỏ**.
- Không dùng `<strong>` thay heading khi đó thực sự là tiêu đề một phần.

### Có được bỏ cấp heading không?

Một cấu trúc `h1` → `h3` mà không có `h2` có thể vẫn được trình duyệt hiển thị, nhưng người dùng điều hướng theo heading sẽ khó hiểu quan hệ. Với mẫu bài học, giữ phân cấp không nhảy bậc để nội dung dễ duyệt.

### Tên website và tên trang

Tên website trong header có thể là `p` hoặc link về trang đầu. Trong mẫu, `h1` dành cho **tiêu đề của nội dung đang đọc**. Không cần tạo một `h1` cho logo rồi một `h1` cho trang chỉ để có cỡ chữ lớn.

Việc HTML cho phép có hơn một `h1` trong những ngữ cảnh nhất định không có nghĩa mọi thiết kế nên tạo nhiều `h1` tùy tiện. Một `h1` rõ ràng là phương án dễ hiểu cho dự án nhập môn.

## 13. `section`, `article`, `aside` và `div`: chọn theo ý nghĩa

| Phần tử | Khi nào nên dùng? | Ví dụ |
| --- | --- | --- |
| `section` | Một chủ đề của trang, thường có heading. | “Lợi ích”, “Quy trình”, “Liên hệ”. |
| `article` | Một đơn vị nội dung tương đối độc lập, có thể đứng riêng. | Bài viết hướng dẫn kiểm tra hợp đồng thuê. |
| `aside` | Thông tin bổ sung liên quan, không phải luồng chính. | Lưu ý về xác minh phí và điều kiện. |
| `div` | Chỉ cần nhóm để tạo bố cục hoặc hook CSS/JS, không có ngữ nghĩa riêng. | Wrapper giới hạn chiều rộng. |

**Không có quy tắc “mọi `div` đều phải thay bằng `section`”.** `div` là phần tử phù hợp khi chỉ tạo khung hiển thị và không cần một vùng có chủ đề.

### Section có tên truy cập

```html
<section aria-labelledby="tieu-de-quy-trinh">
  <h2 id="tieu-de-quy-trinh">Quy trình tìm hiểu phòng</h2>
  <p>...</p>
</section>
```

`aria-labelledby` trỏ tới một `id` duy nhất ở heading, cung cấp tên cho vùng. Một số công nghệ hỗ trợ có thể công bố `section` có tên như **region landmark**.

Tuy nhiên, nếu trang có hàng chục section nhỏ, việc đặt tên và tạo region cho tất cả có thể làm danh sách landmark quá dài. Chỉ tạo các vùng có ý nghĩa cần nhận diện; các phần phụ nhỏ có thể dùng heading, list và đoạn văn mà không thêm một landmark mới.

### Aside có cần hiện trên màn hình?

`aside` không phải nội dung mặc định bị ẩn. Nó vẫn là văn bản HTML trong DOM và thường được hiển thị. CSS có thể tạo nền hoặc viền riêng, nhưng thông tin trong aside cần có vị trí hợp lý trong thứ tự đọc.

Nếu một khoản phí bắt buộc mang tính quyết định, đừng đặt nó chỉ trong một tooltip hoặc aside bị ẩn bằng JavaScript. Trong trang mẫu, aside chỉ bổ sung **lời lưu ý**, không phải nơi duy nhất ghi giá/điều kiện quan trọng.

## 14. Cấu trúc liên kết và ID duy nhất

Một menu fragment chỉ hoạt động đúng khi có cặp `href`–`id` chính xác.

```html
<a href="#quy-trinh">Xem quy trình</a>

<section id="quy-trinh" aria-labelledby="tieu-de-quy-trinh">
  <h2 id="tieu-de-quy-trinh">Quy trình tìm phòng</h2>
  ...
</section>
```

`id="quy-trinh"` đặt trên section để fragment nhắm đúng mục. `id="tieu-de-quy-trinh"` đặt trên heading để `aria-labelledby` cung cấp tên.

Cần tránh:

```html
<!-- Sai: hai phần tử dùng chung một ID -->
<section id="quy-trinh">...</section>
<section id="quy-trinh">...</section>
```

Nếu ID trùng:

- Fragment `#quy-trinh` không còn xác định đúng một đích.
- `document.getElementById('quy-trinh')` chỉ lấy một Element.
- Công nghệ hỗ trợ tham chiếu ID có thể gắn nhầm tên.
- Kiểm tra định danh và hành vi bàn phím trở nên khó dự đoán.

### Không đặt ID chứa khoảng trắng

Không nên:

```html
<section id="quy trinh"></section>
```

Nên:

```html
<section id="quy-trinh"></section>
```

Một quy ước dễ dùng: ID chữ thường, không dấu, nối từ bằng dấu gạch ngang. Đây là **quy ước giúp dễ bảo trì**, không phải tuyên bố rằng HTML bắt buộc ID phải dùng tiếng Anh hoặc chỉ có chữ thường.

### Khi nào dùng URL trang khác?

`href="#quy-trinh"` nhắm một mục trong **tài liệu hiện tại**. Nếu muốn sang một trang khác, cần URL tới trang đó:

```html
<a href="/huong-dan-thue">Đọc hướng dẫn thuê đầy đủ</a>
```

Đường dẫn `/huong-dan-thue` chỉ là minh họa nếu chưa có server cung cấp trang. Không dùng `href="#"` hoặc `javascript:void(0)` làm đường điều hướng chính.

## 15. Dự án hoàn chỉnh: trang giới thiệu bằng **một tệp HTML**

### Yêu cầu triển khai

Trang mẫu dưới đây dùng **một file `index.html`**. Mọi CSS cần thiết nằm trong `style`, không cần JavaScript hoặc tài nguyên ảnh ngoài.

Nội dung là **dữ liệu giả định để học HTML**, không phải lời cam kết về dịch vụ thực:

- Tên minh họa: **Phòng Mẫu**.
- Mục đích: giới thiệu cách người dùng đọc thông tin phòng và chuẩn bị trước khi liên hệ.
- Không đưa ra giá thực tế, lịch trống hay địa chỉ cụ thể.
- Email liên hệ `hotro@example.org` chỉ để minh họa cú pháp `mailto:`; không phải địa chỉ nhận hỗ trợ thật.
- Các liên kết điều hướng đến section đều là fragment **có đích trong chính tệp**.
- Không có form POST vì ví dụ một tệp không thể tạo backend thực. Nếu cần đăng ký xem phòng, phải triển khai endpoint máy chủ phù hợp, không giả thành công bằng JavaScript.

### Mã nguồn `index.html`

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta
      name="viewport"
      content="width=device-width, initial-scale=1"
    >
    <meta
      name="description"
      content="Trang mẫu giới thiệu cách tìm hiểu phòng, các bước
               đối chiếu thông tin và lưu ý trước khi liên hệ."
    >
    <title>
      Giới thiệu dịch vụ tìm phòng — Phòng Mẫu
    </title>

    <style>
      *,
      *::before,
      *::after {
        box-sizing: border-box;
      }

      body {
        margin: 0;
        color: #20313f;
        background: #ffffff;
        font: 1rem/1.6 system-ui, Arial, sans-serif;
      }

      .container {
        max-width: 64rem;
        margin-inline: auto;
        padding-inline: 1rem;
      }

      .skip-link {
        position: absolute;
        top: 0.5rem;
        left: 0.5rem;
        z-index: 1000;
        padding: 0.65rem 0.9rem;
        color: #102c3a;
        background: #ffffff;
        border: 2px solid currentColor;
        transform: translateY(-180%);
      }

      .skip-link:focus,
      .skip-link:focus-visible {
        transform: translateY(0);
        outline: 3px solid #145f84;
        outline-offset: 3px;
      }

      a {
        color: #145c83;
        text-underline-offset: 0.2em;
      }

      a:focus-visible,
      summary:focus-visible {
        outline: 3px solid #145f84;
        outline-offset: 3px;
      }

      main:focus {
        outline: 3px solid #145f84;
        outline-offset: -3px;
      }

      .site-header {
        padding-block: 1.25rem;
        border-block-end: 2px solid #aebec8;
      }

      .site-name {
        margin: 0 0 0.75rem;
        font-size: 1.25rem;
        font-weight: 700;
      }

      .nav-list {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem 1.25rem;
        margin: 0;
        padding-inline-start: 1.5rem;
      }

      .page-title {
        margin-block: 2rem 0.5rem;
        line-height: 1.3;
      }

      section {
        margin-block: 2rem;
      }

      .intro {
        max-width: 48rem;
      }

      .toc {
        border-inline-start: 4px solid #527c98;
        padding: 0.75rem 1rem;
        background: #f2f7fa;
      }

      .toc p {
        margin-block: 0 0.5rem;
        font-weight: 700;
      }

      .toc ul {
        margin-block: 0;
      }

      .cards {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 1rem;
        padding-inline-start: 0;
        list-style: none;
      }

      .cards li {
        padding: 1rem;
        border: 1px solid #9eafb9;
        border-radius: 0.5rem;
        min-width: 0;
      }

      .cards h3 {
        margin-block-start: 0;
      }

      .steps li {
        margin-block-end: 1rem;
      }

      .steps h3 {
        margin-block: 0.3rem;
      }

      .note {
        padding: 1rem;
        border-inline-start: 4px solid #527c98;
        background: #f2f7fa;
      }

      .site-footer {
        margin-block-start: 2rem;
        padding-block: 1.25rem;
        border-block-start: 2px solid #aebec8;
      }

      .site-footer p {
        margin: 0;
      }

      section[id],
      main[id] {
        scroll-margin-top: 1rem;
      }

      @media (max-width: 42rem) {
        .cards {
          grid-template-columns: 1fr;
        }

        .page-title {
          margin-block-start: 1.5rem;
        }
      }
    </style>
  </head>

  <body>
    <!-- Link đầu tiên: giúp bỏ qua menu lặp lại -->
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng, đến nội dung chính
    </a>

    <!-- Header cấp trang, thường tương ứng banner landmark -->
    <header class="site-header">
      <div class="container">
        <p class="site-name">Phòng Mẫu — website minh họa</p>

        <!-- Điều hướng chính -->
        <nav aria-label="Chính">
          <ul class="nav-list">
            <li>
              <a href="#gioi-thieu">Giới thiệu</a>
            </li>
            <li>
              <a href="#loi-ich">Lợi ích</a>
            </li>
            <li>
              <a href="#quy-trinh">Quy trình</a>
            </li>
            <li>
              <a href="#lien-he">Liên hệ</a>
            </li>
          </ul>
        </nav>
      </div>
    </header>

    <!-- Nội dung chính: một main, ID đích cho skip link -->
    <main
      id="noi-dung-chinh"
      tabindex="-1"
      class="container"
    >
      <h1 class="page-title">
        Giới thiệu dịch vụ tìm phòng
      </h1>

      <p class="intro">
        Trang học tập này minh họa cách người dùng tìm hiểu
        thông tin phòng, đối chiếu điều kiện thuê và chuẩn bị
        trước khi liên hệ. Mọi thông tin dịch vụ tại đây
        là giả định để thực hành HTML.
      </p>

      <!-- Navigation thứ hai: mục lục trong trang -->
      <nav class="toc" aria-label="Mục lục trang">
        <p>Chuyển nhanh đến nội dung</p>
        <ul>
          <li><a href="#loi-ich">Ba lợi ích chính</a></li>
          <li><a href="#quy-trinh">Các bước tìm hiểu phòng</a></li>
          <li><a href="#cau-hoi">Câu hỏi thường gặp</a></li>
        </ul>
      </nav>

      <section
        id="gioi-thieu"
        aria-labelledby="tieu-de-gioi-thieu"
      >
        <h2 id="tieu-de-gioi-thieu">
          Dịch vụ mẫu này giới thiệu điều gì?
        </h2>

        <p>
          Trước khi quyết định thuê, người xem phòng
          nên đọc đầy đủ mô tả, điều kiện sử dụng,
          tiền thuê, tiền cọc và các khoản phí liên quan.
        </p>

        <p>
          Trang giới thiệu không khẳng định một phòng
          cụ thể đang còn trống hoặc một mức phí đang
          có hiệu lực. Dữ liệu thật phải được xác nhận
          tại nguồn có thẩm quyền.
        </p>
      </section>

      <section
        id="loi-ich"
        aria-labelledby="tieu-de-loi-ich"
      >
        <h2 id="tieu-de-loi-ich">
          Ba lợi ích của việc tìm hiểu trước
        </h2>

        <ul class="cards">
          <li>
            <h3>Đối chiếu chi phí</h3>
            <p>
              Đọc riêng tiền thuê, tiền cọc, điện,
              nước và khoản phát sinh nếu có.
            </p>
          </li>

          <li>
            <h3>Hiểu điều kiện thuê</h3>
            <p>
              Làm rõ thời hạn, điều khoản hoàn cọc
              và trách nhiệm của các bên.
            </p>
          </li>

          <li>
            <h3>Chuẩn bị khi xem phòng</h3>
            <p>
              Liệt kê những điểm cần hỏi và kiểm tra
              thực tế trước khi ra quyết định.
            </p>
          </li>
        </ul>
      </section>

      <section
        id="quy-trinh"
        aria-labelledby="tieu-de-quy-trinh"
      >
        <h2 id="tieu-de-quy-trinh">
          Quy trình tìm hiểu một phòng
        </h2>

        <ol class="steps">
          <li>
            <h3>Đọc thông tin</h3>
            <p>
              Xem mô tả, hình ảnh và bảng chi phí
              từ nguồn được phép truy cập.
            </p>
          </li>

          <li>
            <h3>Đối chiếu điều kiện</h3>
            <p>
              Kiểm tra tiền cọc, các khoản phí khác
              và điều khoản cần biết trước khi liên hệ.
            </p>
          </li>

          <li>
            <h3>Yêu cầu xác nhận</h3>
            <p>
              Liên hệ qua kênh chính thức và chờ
              xác nhận lịch. Việc gửi yêu cầu
              chưa phải là giữ chỗ thành công.
            </p>
          </li>
        </ol>
      </section>

      <section
        id="cau-hoi"
        aria-labelledby="tieu-de-cau-hoi"
      >
        <h2 id="tieu-de-cau-hoi">
          Câu hỏi thường gặp
        </h2>

        <!-- Thông tin bổ sung, có cơ chế HTML gốc -->
        <details>
          <summary>
            Nên chuẩn bị gì trước khi xem phòng?
          </summary>

          <p>
            Nên ghi lại câu hỏi về phí, nội thất,
            tình trạng thiết bị và cách xác nhận
            lịch hẹn trước khi di chuyển.
          </p>
        </details>

        <details>
          <summary>
            Gửi yêu cầu có đồng nghĩa đã giữ chỗ không?
          </summary>

          <p>
            Không. Chỉ khi hệ thống có thẩm quyền
            kiểm tra và xác nhận, trạng thái
            mới được cập nhật tương ứng.
          </p>
        </details>
      </section>

      <!-- Aside: thông tin liên quan, không thay nội dung chính -->
      <aside class="note" aria-labelledby="tieu-de-luu-y">
        <h2 id="tieu-de-luu-y">
          Lưu ý khi đọc thông tin phòng
        </h2>

        <p>
          Đừng chuyển tiền cọc hoặc chia sẻ dữ liệu
          cá nhân nhạy cảm chỉ dựa trên một lời giới thiệu
          chưa được kiểm chứng. Hãy xác minh đơn vị liên hệ
          và điều khoản trước khi thực hiện giao dịch.
        </p>
      </aside>

      <section
        id="lien-he"
        aria-labelledby="tieu-de-lien-he"
      >
        <h2 id="tieu-de-lien-he">
          Liên hệ và bước tiếp theo
        </h2>

        <p>
          Trong một website thật, phần này cần cung cấp
          thông tin liên hệ đã được xác minh hoặc
          một biểu mẫu gửi tới máy chủ có xử lý thật.
        </p>

        <p>
          Liên kết email minh họa:
          <a href="mailto:hotro@example.org">
            Gửi thư tới địa chỉ hỗ trợ mẫu
          </a>.
          Đây không phải địa chỉ hỗ trợ của một dịch vụ thật.
        </p>

        <p>
          <a href="#noi-dung-chinh">
            Quay về đầu nội dung chính
          </a>.
        </p>
      </section>
    </main>

    <!-- Footer cấp trang, thường tương ứng contentinfo landmark -->
    <footer class="site-footer">
      <div class="container">
        <p>
          Trang mẫu phục vụ bài học HTML về landmark,
          điều hướng và skip link. Không cung cấp
          báo giá hoặc dịch vụ thuê phòng thực tế.
        </p>
      </div>
    </footer>
  </body>
</html>
```

### Đọc lại cấu trúc của trang hoàn chỉnh

```text
body
├── a.skip-link[href="#noi-dung-chinh"]
├── header.site-header
│   └── div.container
│       ├── p.site-name
│       └── nav[aria-label="Chính"]
│           └── ul > li > a
├── main#noi-dung-chinh[tabindex="-1"]
│   ├── h1
│   ├── p.intro
│   ├── nav[aria-label="Mục lục trang"]
│   ├── section#gioi-thieu
│   ├── section#loi-ich
│   │   └── ul.cards > li > h3 + p
│   ├── section#quy-trinh
│   │   └── ol.steps > li > h3 + p
│   ├── section#cau-hoi
│   │   └── details > summary + p
│   ├── aside.note
│   └── section#lien-he
└── footer.site-footer
```

Các thẻ `div` còn lại chỉ dùng làm **wrapper bố cục** cho header/footer, không đóng giả landmark.

### Những điểm cần kiểm tra trong source

- `lang="vi"`: ngôn ngữ chính.
- `charset="utf-8"`: hỗ trợ tiếng Việt có dấu.
- `viewport`: giúp responsive trên thiết bị di động.
- Một `h1` chính và các `h2` theo chủ đề; `h3` thuộc nhóm con.
- Một `main` với ID duy nhất.
- Skip link ở đầu body, trước nav chính.
- Hai `nav` có accessible name phân biệt: “Chính” và “Mục lục trang”.
- Các fragment `#gioi-thieu`, `#loi-ich`, `#quy-trinh`, `#cau-hoi`, `#lien-he` đều có đích.
- Mỗi `section aria-labelledby` trỏ đến heading có ID riêng.
- Thẻ `aside` có tên truy cập và chỉ chứa lưu ý liên quan.
- `details`/`summary` là tương tác khai báo bổ sung, không yêu cầu JavaScript.
- Không có hình ảnh hoặc stylesheet/script ngoài cần tải mới đọc được trang.

## 16. Tự chạy dự án một tệp

1. Tạo một tệp tên `index.html`.
2. Sao chép **toàn bộ ví dụ** ở mục 15 vào tệp, dùng UTF-8.
3. Mở bằng trình duyệt hoặc một server thử nghiệm đơn giản.
4. Quan sát tên trang và các mục trong điều hướng.
5. Nhấn từng link `Giới thiệu`, `Lợi ích`, `Quy trình`, `Liên hệ` để xem trình duyệt cuộn tới đúng mục.
6. Nhấn Tab khi trang ở đầu để thử skip link.
7. Thu hẹp màn hình để xem danh sách ba lợi ích xếp thành một cột.
8. Tắt JavaScript, tải lại và thử liên kết, mục lục, `details`.
9. Thử vô hiệu CSS: nội dung vẫn phải có thứ tự, heading, list, skip link và link dùng được.

### Có cần build tool hoặc framework?

Không. Bài thực hành này dùng khả năng gốc của HTML và CSS. Bạn không cần React, router, thư viện JavaScript hoặc các lệnh build để thử cấu trúc landmark.

Nếu phát triển thành một website thật, có thể dùng template/server/framework để tái sử dụng header/footer. Nhưng kết quả cuối cùng vẫn nên cung cấp **HTML có ngữ nghĩa tương đương**, các ID duy nhất và liên kết hoạt động.

### Nếu không có ứng dụng email ở địa chỉ minh họa?

`mailto:hotro@example.org` là ví dụ cú pháp. Trên thiết bị không có ứng dụng email được cấu hình, kích hoạt link có thể không mở trình soạn thư như mong đợi. Đó không phải lỗi landmark hay skip link. Trong sản phẩm thật, cần cung cấp **kênh liên hệ đã xác minh và phương án thay thế**.

## 17. Trường hợp CSS hoặc JavaScript không hoạt động

Một trang chịu lỗi phải giữ nhiệm vụ chính khi một phần trình bày hay tương tác không chạy.

### Khi CSS bị tắt

Trong ví dụ, skip link là phần tử `a` đầu tiên của body:

```html
<a class="skip-link" href="#noi-dung-chinh">
  Bỏ qua điều hướng, đến nội dung chính
</a>
```

Khi không có CSS:

- Nó sẽ hiện như một link bình thường, **không mất chức năng**.
- Menu chính trở thành danh sách `ul` thông thường.
- Lợi ích trở thành các mục `li` theo thứ tự hợp lý, không cần Grid.
- Heading và đoạn văn vẫn phân cấp rõ.
- `aside` vẫn xuất hiện như văn bản.
- `details`/`summary` vẫn có tương tác gốc nếu môi trường hỗ trợ.

Đó là lý do CSS **không nên là nơi duy nhất tạo tên mục hoặc thông tin liên hệ** bằng pseudo-element `::before`/`::after`.

### Khi JavaScript bị tắt

Trang hoàn chỉnh **không có JavaScript**, nên điều hướng bằng fragment, skip link và `details` vẫn sử dụng cơ chế HTML gốc.

Nếu về sau thêm một hiệu ứng như nút cuộn mượt hoặc menu mở rộng, đừng thay `a href` bằng `span onclick`. Phần tăng cường mới phải không được phá đường điều hướng HTML đã có.

### Khi mạng rất chậm

Tệp HTML đơn gồm nội dung và CSS nhúng, không yêu cầu tải script hoặc stylesheet ngoài trước khi người dùng đọc chủ đề. Khi phát triển thực tế có thêm ảnh/font/CSS ngoài, cần:

- Giữ tiêu đề, nội dung và link thật trong HTML ban đầu.
- Không giấu `main` rồi chờ script tải xong mới bỏ `hidden`.
- Nếu ảnh truyền đạt nội dung, dùng `img alt` phù hợp; không để ảnh là nguồn duy nhất cho thông tin quan trọng.
- Kiểm tra trường hợp font ngoài không tải: hệ thống font dự phòng vẫn dễ đọc.

**Không được suy ra** rằng một trang một tệp sẽ luôn tải nhanh trong mọi môi trường. Dung lượng HTML, server và mạng vẫn quan trọng; bài này chỉ loại bỏ các phụ thuộc không cần thiết cho thao tác cơ bản.

## 18. Thử landmark bằng công nghệ hỗ trợ

Một cách đọc tài liệu bằng mắt có thể không cho thấy sự khác biệt giữa `div class="main"` và `main`. Hãy thử các phương pháp bổ sung.

### Với DevTools Accessibility

Tùy trình duyệt, trong bảng kiểm tra accessibility bạn có thể thấy vai trò và tên truy cập:

- Header cấp trang → **banner**.
- Nav chính → **navigation**, tên **“Chính”**.
- Main → **main**.
- Nav trong trang → **navigation**, tên **“Mục lục trang”**.
- Aside → **complementary**, tên **“Lưu ý khi đọc thông tin phòng”**.
- Footer cấp trang → **contentinfo**.
- Các `section` có tên truy cập có thể được công bố như **region** với tên phù hợp.

Cách công cụ biểu diễn landmark có thể khác theo browser và trình đọc màn hình; đừng coi danh sách trên là lời hứa về chuỗi thông báo chính xác trên mọi thiết bị.

### Với trình đọc màn hình

Nếu có môi trường thử nghiệm phù hợp:

1. Mở danh sách **landmark**.
2. Tìm main và từng navigation được đặt tên.
3. Chuyển tới main.
4. Mở danh sách **heading**; xác minh thứ tự `h1`, `h2`, `h3`.
5. Mở danh sách **link**; xem “Giới thiệu”, “Lợi ích”, “Quy trình” và “Liên hệ” có tên rõ không.
6. Đi tới aside và nghe phần lưu ý.
7. Kích hoạt `summary` của một `details`; thử đọc nội dung mở.
8. Thử skip link bằng bàn phím và tiếp tục điều hướng sau khi kích hoạt.

### Đừng chỉ đếm landmark

Quá nhiều `nav`, `aside` hoặc `section` có tên đôi khi làm trang khó định hướng hơn. Chất lượng nằm ở **đúng vai trò, đúng tên và đúng nội dung**, không phải càng nhiều landmark càng tốt.

## 19. Thử skip link bằng bàn phím

Một bài kiểm thử thủ công ngắn nhưng có giá trị:

| Bước | Hành động | Quan sát mong đợi |
| --- | --- | --- |
| 1 | Mở lại trang từ đầu. | Tiêu đề trang và menu hiện bình thường. |
| 2 | Nhấn Tab lần đầu trong trạng thái focus bắt đầu từ trang. | Skip link hiện rõ và có viền focus. |
| 3 | Nhấn Enter. | Trình duyệt điều hướng tới `main#noi-dung-chinh`, không đứng lại tại menu. |
| 4 | Kiểm tra vị trí và focus. | Nội dung chính có thể đọc tiếp; thử Tab tới tương tác tiếp theo. |
| 5 | Nhấn Tab nhiều lần. | Các link trong main xuất hiện theo thứ tự hợp lý, không bị kẹt. |
| 6 | Tắt CSS và tải lại. | Skip link xuất hiện bình thường ở đầu body và vẫn có `href`. |
| 7 | Tắt JavaScript và tải lại. | Skip link và fragment navigation vẫn hoạt động. |
| 8 | Zoom 200% hoặc 400%. | Skip link hiện đủ lớn khi focus; không bị che hay cắt. |
| 9 | Kiểm tra viewport hẹp. | Link và heading đích còn nhìn thấy. |

**Cần lưu ý:** nếu focus trước đó nằm trong thanh địa chỉ hoặc công cụ trình duyệt, lần Tab đầu có thể không đi vào trang theo đúng cách bạn dự tính. Hãy đảm bảo bắt đầu kiểm thử từ vùng nội dung trang và ghi nhận khác biệt của trình duyệt.

### Kiểm tra nhanh trong Console

```js
const skip = document.querySelector('.skip-link');
const main = document.getElementById('noi-dung-chinh');

console.log({
  hasSkipLink: Boolean(skip),
  skipTarget: skip?.getAttribute('href'),
  hasMain: Boolean(main),
  mainMatchesTarget:
    Boolean(skip && main && skip.hash === '#'+ main.id),
  mainTabIndex: main?.getAttribute('tabindex')
});
```

Đoạn mã giúp kiểm tra sự tồn tại và cặp `href`/`id`. **Nó không chứng minh skip link thực sự sử dụng được bằng bàn phím trên mọi browser**; cần thử thao tác.

Bạn cũng có thể xem focus sau khi kích hoạt:

```js
console.log(document.activeElement);
```

Kết quả cần được hiểu theo trình duyệt và thời điểm kiểm tra. Không biến một giá trị của `document.activeElement` thành quy tắc duy nhất để kết luận cơ chế fragment navigation đúng/sai.

## 20. Kiểm tra ID trùng và liên kết fragment bị thiếu đích

Vì skip link phụ thuộc vào ID, kiểm tra này đặc biệt hữu ích.

### Tìm ID trùng trong DOM hiện tại

```js
const idMap = new Map();

for (const element of document.querySelectorAll('[id]')) {
  const id = element.id;
  if (!idMap.has(id)) idMap.set(id, []);
  idMap.get(id).push(element);
}

for (const [id, elements] of idMap) {
  if (elements.length > 1) {
    console.warn('ID trùng:', id, elements);
  }
}
```

Nếu cả `main` và một `section` cùng `id="noi-dung-chinh"`, fragment không còn có một đích duy nhất. Sửa từ HTML/template, không chỉ chọn một Element ngẫu nhiên bằng JavaScript.

### Kiểm tra fragment nội bộ đơn giản

```js
for (const link of document.querySelectorAll('a[href^="#"]')) {
  const href = link.getAttribute('href');

  if (!href || href === '#') {
    console.warn('Fragment không có đích rõ:', link);
    continue;
  }

  let targetId;
  try {
    targetId = decodeURIComponent(href.slice(1));
  } catch (error) {
    console.warn('Fragment mã hóa sai:', href);
    continue;
  }

  if (!document.getElementById(targetId)) {
    console.warn('Thiếu đích cho:', href, link);
  }
}
```

Đây là phép kiểm tra **đơn giản cho các fragment kiểu `#id`** trong tài liệu hiện tại. Nó không xử lý mọi dạng URL tương đối, mọi quy tắc fragment dành cho một loại tài liệu khác, hoặc các mục được tạo sau tương tác; cũng không kiểm tra được focus và việc vùng đích có bị ẩn hay không.

Nếu một liên kết trỏ tới `/huong-dan#phan-2`, cần kiểm tra trang đích thực trên server, không chỉ tra `document.getElementById()` trong trang hiện tại.

### Kiểm tra link trong Network

HTML checker có thể xác minh cấu trúc `a href` nhưng **không bảo đảm server có tài nguyên**. Với những URL rời khỏi trang, thử điều hướng hoặc xem Network/HTTP status phù hợp.

## 21. Responsive: giảm cột, không đảo thứ tự đọc

Trong trang mẫu, các lợi ích được viết:

```html
<ul class="cards">
  <li>
    <h3>Đối chiếu chi phí</h3>
    <p>...</p>
  </li>
  <li>
    <h3>Hiểu điều kiện thuê</h3>
    <p>...</p>
  </li>
  <li>
    <h3>Chuẩn bị khi xem phòng</h3>
    <p>...</p>
  </li>
</ul>
```

CSS đặt ba mục trên một hàng ở viewport rộng:

```css
.cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}

@media (max-width: 42rem) {
  .cards {
    grid-template-columns: 1fr;
  }
}
```

Khi CSS lỗi, cả ba vẫn là `li` có heading và đoạn văn theo đúng thứ tự. Người đọc không mất tên hay nội dung từng lợi ích.

### Tránh CSS `order` gây lệch với bàn phím

Các thuộc tính thay thứ tự **trình bày** (chẳng hạn `order` trong Flexbox) thường không thay DOM theo cùng cách. Nếu người dùng nhìn thấy “Liên hệ” trước “Quy trình” nhưng Tab đi theo thứ tự DOM ngược lại, việc điều hướng có thể khó hiểu.

Chỉ dùng thay thứ tự trình bày khi đã cân nhắc thứ tự tương tác và kiểm thử thực tế; tốt nhất là chỉnh lại **cấu trúc nguồn** để khớp nhu cầu.

### Zoom và chữ dài

Hãy thử:

- Zoom 200% và 400% ở viewport nhỏ.
- Tăng cỡ chữ theo thiết lập trình duyệt.
- Tên mục dài có dấu tiếng Việt.
- Thu hẹp cửa sổ đến mức danh sách menu phải xuống nhiều hàng.

Menu nên có `flex-wrap:wrap` hoặc một cấu trúc có thể xuống dòng, không ép các liên kết ra khỏi vùng nhìn. Không cần thêm một menu hamburger có JavaScript chỉ để thực hiện bài tập này.

## 22. Những lỗi phổ biến khi làm trang giới thiệu

| Sai lầm | Vì sao có vấn đề? | Cách sửa |
| --- | --- | --- |
| Dùng toàn bộ `div` mà không có landmark. | Người dùng công nghệ hỗ trợ khó chuyển vùng nhanh. | Dùng `header`, `nav`, `main`, `aside`, `footer` đúng mục đích. |
| Có hai `main` cùng hiển thị. | Main landmark không còn rõ là một vùng nội dung chính. | Dùng một `main`, tách các phần bằng `section`. |
| Bọc `main` trong `nav`. | Sai quan hệ nội dung và ý nghĩa landmark. | Đặt main độc lập với navigation. |
| Cho rằng mọi `header` đều tạo banner. | Header cục bộ trong bài viết/section khác header cấp trang. | Hiểu ngữ cảnh chứa phần tử. |
| Đặt `role="banner"` trên mọi khối đầu section. | Tạo landmark không phù hợp và gây nhiễu. | Ưu tiên HTML ngữ nghĩa gốc, không ép role thừa. |
| Tạo hàng chục `section` có tên không cần thiết. | Danh sách region quá dài, khó định hướng. | Chỉ tạo những section có chủ đề và tên thực sự hữu ích. |
| Hai `nav` cùng tên “Menu”. | Khó phân biệt nav chính và mục lục. | `aria-label="Chính"`, `"Mục lục trang"` hoặc tên phân biệt khác. |
| Dùng `div onclick` làm link menu. | Không có điều hướng HTML gốc và hành vi link chuẩn. | Dùng `a href`. |
| Dùng `href="#"` làm “đến nội dung”. | Không trỏ tới ID cụ thể. | Dùng fragment thật như `#noi-dung-chinh`. |
| Viết `href="#main"` nhưng `main id="noi-dung-chinh"`. | Không tìm đúng đích. | Khớp nguyên giá trị fragment/ID. |
| Trùng `id` ở hai section. | Fragment, nhãn và JS thiếu đích duy nhất. | ID duy nhất, class cho kiểu dùng chung. |
| Đặt skip link sau menu. | Người dùng phải Tab qua menu mới tới skip. | Đặt trước menu, gần đầu body. |
| Ẩn skip link bằng `display:none`. | Link có thể mất khỏi thứ tự focus. | Ẩn ngoài vị trí nhìn và hiện khi focus. |
| Skip link nhận focus nhưng vẫn vô hình. | Người dùng không biết vị trí focus. | Có style `:focus` rõ và thử thật. |
| Dùng JS bắt buộc để kích hoạt skip. | JS lỗi khiến không bỏ qua được menu. | Dùng `a href="#id"` gốc. |
| Chỉ thử cuộn, không thử Tab sau khi skip. | Có thể cuộn đúng nhưng tiếp tục focus không như mong đợi. | Kiểm tra cả focus và thao tác tiếp theo trên browser mục tiêu. |
| Đặt header sticky che heading đích. | Người dùng đến sai vùng nhìn. | Dùng scroll offset phù hợp và kiểm thử. |
| Dùng `h3` trực tiếp sau `h1` chỉ vì cỡ chữ. | Heading hierarchy khó hiểu. | Dùng `h2` cho chủ đề, CSS cho cỡ chữ. |
| Chỉ tô đậm chữ “Lợi ích” bằng `strong`. | Không tạo heading điều hướng. | Dùng `h2` hoặc `h3` phù hợp. |
| Bố cục bằng CSS đảo khác thứ tự DOM. | Bàn phím và trình đọc màn hình đi theo thứ tự khác mắt nhìn. | Thiết kế source order hợp lý trước. |
| Đưa thông tin bắt buộc chỉ trong tooltip/`hidden`. | Script lỗi làm mất thông tin. | Hiển thị văn bản quan trọng trong HTML. |
| Chuyển `aside` thành vùng giấu toàn bộ điều khoản. | Phần quyết định dễ bị bỏ qua hoặc khóa. | Dữ kiện cốt lõi ở main, aside chỉ bổ sung. |
| Thêm link liên hệ không có đích thật. | HTML có link nhưng nghiệp vụ không hoàn tất. | Cung cấp URL/endpoint chính thức hoặc ghi rõ demo. |
| Dùng ảnh background chứa toàn bộ thông điệp. | CSS/ảnh lỗi là mất nội dung. | Văn bản thật, ảnh có alt khi mang ý nghĩa. |
| Tin validator pass đồng nghĩa accessibility hoàn chỉnh. | Còn focus, tương phản, ngôn ngữ, thứ tự, link sống. | Kết hợp validator, DevTools, bàn phím và người dùng. |
| Chỉ kiểm thử màn hình rộng với chuột. | Bỏ qua điện thoại, zoom, keyboard. | Test viewport hẹp, keyboard, screen reader, no-CSS/JS. |

## 23. Bài thực hành: sửa một trang giới thiệu khó điều hướng

### Đề bài

Bạn nhận một mẫu HTML giới thiệu giả định cho **dịch vụ xem phòng P305/P306**. Đây chỉ là bối cảnh học tập, không có phòng thật được xác nhận.

Trang cần có:

- Tên trang: **Giới thiệu quy trình xem phòng**.
- Mục **Lợi ích**: đối chiếu phí và hiểu điều khoản trước khi thuê.
- Mục **Quy trình**: đọc thông tin → gửi yêu cầu → chờ xác nhận lịch.
- Mục **Liên hệ**: lời hướng dẫn tìm kênh liên hệ chính thức; không giả rằng email mẫu là hộp thư thật.
- **Một skip link** cho phép người dùng bàn phím bỏ qua menu.
- **Menu chính** và **mục lục trong trang** được đặt tên khác nhau.
- **Một main**; các phần có heading hợp lý và ID duy nhất.
- Không cần JavaScript để điều hướng, không ẩn nội dung quan trọng.
- Khi CSS không tải, cấu trúc vẫn đọc được.

Mã ban đầu cố ý sai:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Giới thiệu</title>
    <style>
      .skip { display: none; }
      .menu { display: flex; }
    </style>
  </head>

  <body>
    <div class="menu">
      <span onclick="gotoBenefits()">Lợi ích</span>
      <a href="#">Quy trình</a>
      <a href="#lien-he">Liên hệ</a>
    </div>

    <a class="skip" href="#noi-dung">Bỏ qua menu</a>

    <main id="content">
      <h1>Giới thiệu quy trình xem phòng</h1>

      <div id="noi-dung">
        <strong>Lợi ích</strong>
        <p>Đối chiếu phí trước khi thuê.</p>
      </div>

      <section id="quy-trinh">
        <h3>Quy trình</h3>
        <p>Đọc thông tin, gửi yêu cầu, chờ xác nhận.</p>
      </section>

      <section id="quy-trinh">
        <h3>Liên hệ</h3>
        <p>Hãy tìm kênh liên hệ chính thức.</p>
      </section>
    </main>

    <main>
      <p>Ghi chú cuối trang.</p>
    </main>
  </body>
</html>
```

### Yêu cầu

1. Chỉ ra tối thiểu **tám lỗi hoặc điểm khó dùng** trong mã trên.
2. Sửa điều hướng bằng `nav`, `ul`, `li` và `a href`.
3. Tạo skip link **trước menu**, trỏ đúng `main` và hiện khi nhận focus.
4. Chỉ giữ **một `main`**; chuyển phần ghi chú cuối trang sang footer hoặc aside theo ý nghĩa.
5. Đặt tiêu đề `h2` cho “Lợi ích”, “Quy trình”, “Liên hệ”; không dùng `strong` hoặc nhảy thẳng lên `h3`.
6. Dùng ID riêng: `loi-ich`, `quy-trinh`, `lien-he` và `noi-dung-chinh`; không lặp `id="quy-trinh"`.
7. Thêm mục lục nav thứ hai và **nhãn phân biệt** với nav chính.
8. Cho main `tabindex="-1"` để hỗ trợ điều hướng focus mà không thêm điểm dừng Tab thông thường.
9. Dùng CSS chỉ để trình bày; khi CSS tắt, skip link và các liên kết vẫn có nghĩa.
10. Mô tả cách thử Tab → Enter → tiếp tục Tab, cách kiểm tra bằng DevTools và HTML checker.
11. Nếu thêm nội dung phí hay điều kiện quan trọng, đặt nó thành **văn bản HTML đọc được**, không giấu sau JS.
12. Giải thích vì sao riêng việc hai menu có `aria-label` khác nhau **không đủ** để đảm bảo mọi liên kết có đích đúng.

### Đáp án gợi ý: HTML độc lập đã sửa

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Giới thiệu quy trình xem phòng</title>

    <style>
      body {
        max-width: 52rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }

      .skip-link {
        position: absolute;
        top: 0.5rem;
        left: 0.5rem;
        z-index: 100;
        padding: 0.6rem 0.9rem;
        background: white;
        color: #153d59;
        border: 2px solid currentColor;
        transform: translateY(-180%);
      }

      .skip-link:focus {
        transform: translateY(0);
        outline: 3px solid #145f84;
      }

      a:focus-visible {
        outline: 3px solid #145f84;
        outline-offset: 3px;
      }

      main:focus {
        outline: 3px solid #145f84;
      }

      .menu-list {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
      }

      section {
        margin-block: 2rem;
      }
    </style>
  </head>

  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng, đến nội dung chính
    </a>

    <header>
      <p><strong>Trang giới thiệu mẫu</strong></p>

      <nav aria-label="Chính">
        <ul class="menu-list">
          <li><a href="#loi-ich">Lợi ích</a></li>
          <li><a href="#quy-trinh">Quy trình</a></li>
          <li><a href="#lien-he">Liên hệ</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h1>Giới thiệu quy trình xem phòng</h1>

      <p>
        Đây là bài học HTML minh họa, không phải
        thông báo lịch xem hoặc giá thuê thực tế.
      </p>

      <nav aria-label="Mục lục trang">
        <ul>
          <li><a href="#loi-ich">Đọc lợi ích</a></li>
          <li><a href="#quy-trinh">Đọc quy trình</a></li>
          <li><a href="#lien-he">Tới mục liên hệ</a></li>
        </ul>
      </nav>

      <section id="loi-ich" aria-labelledby="tieu-de-loi-ich">
        <h2 id="tieu-de-loi-ich">Lợi ích</h2>
        <p>
          Đối chiếu tiền thuê, tiền cọc và các khoản phí.
          Đọc điều khoản trước khi quyết định.
        </p>
      </section>

      <section id="quy-trinh" aria-labelledby="tieu-de-quy-trinh">
        <h2 id="tieu-de-quy-trinh">Quy trình</h2>

        <ol>
          <li>Đọc thông tin phòng.</li>
          <li>Gửi yêu cầu qua hệ thống có xử lý thật.</li>
          <li>Chờ xác nhận lịch trước khi đến.</li>
        </ol>
      </section>

      <section id="lien-he" aria-labelledby="tieu-de-lien-he">
        <h2 id="tieu-de-lien-he">Liên hệ</h2>
        <p>
          Khi sử dụng dịch vụ thật, hãy tìm kênh liên hệ
          chính thức đã được xác minh. Trang mẫu
          không tiếp nhận yêu cầu hoặc giữ lịch.
        </p>
      </section>
    </main>

    <footer>
      <p>
        Trang mẫu để luyện landmark, điều hướng và skip link.
      </p>
    </footer>
  </body>
</html>
```

### Vì sao đáp án đáp ứng yêu cầu?

- Skip link đứng trước header/menu và `href` trỏ đúng `id="noi-dung-chinh"`.
- `main tabindex="-1"` có thể được nhắm đến mà không xuất hiện như một điểm Tab thông thường.
- Menu chính và mục lục có **hai tên navigation landmark khác nhau**.
- Link menu đều là `a href`, không phải `span onclick` hoặc `href="#"`.
- Một `main` bao phần nội dung chính; `footer` riêng ở cuối.
- Các section có ID riêng và `aria-labelledby` trỏ đúng `h2`.
- Nội dung lợi ích và quy trình là văn bản/lists thật, không chỉ sinh từ CSS.
- Khi CSS không chạy, skip link hiện ở đầu trang, các link và nội dung vẫn đọc được.
- Trang không dùng JavaScript, không phụ thuộc API hoặc một nút giả.
- Không khẳng định có lịch trống, giá thật hay request đã được tiếp nhận.

### Các lỗi trong mã ban đầu

| Lỗi | Tác động | Cách sửa |
| --- | --- | --- |
| Skip link sau menu | Người dùng phải qua menu trước khi skip. | Đưa skip lên đầu body. |
| `.skip { display:none }` | Liên kết không thể nhận focus thông thường. | Chỉ đẩy khỏi vị trí nhìn và hiện khi focus. |
| `href="#noi-dung"` không trỏ main | Skip tới div bên trong, không nhắm main như mong muốn. | `href="#noi-dung-chinh"` và ID tương ứng. |
| `span onclick` | Không có liên kết điều hướng gốc. | `a href="#loi-ich"`. |
| `href="#"` | Không có đích cụ thể. | `href="#quy-trinh"`. |
| Menu dùng `div` thường | Thiếu navigation landmark. | `nav` có nhãn phân biệt. |
| `strong` dùng làm tiêu đề Lợi ích | Không tạo heading trong outline. | `h2`. |
| `h3` cho section cấp cao | Nhảy bậc từ `h1`. | `h2`. |
| Hai `id="quy-trinh"` | Fragment có đích không duy nhất. | Mỗi section có ID riêng. |
| Hai `main` hiển thị | Main landmark không rõ. | Một main, chuyển ghi chú sang footer. |
| Không có mục lục có nhãn | Khó phân biệt các kiểu navigation nếu có nhiều menu. | Thêm nav “Mục lục trang”. |
| Chỉ có CSS để làm menu ngang | Không sửa được lỗi ngữ nghĩa/đích. | Sửa HTML trước, CSS sau. |

### Tự kiểm chứng

1. Chạy HTML checker với HTML đã sửa.
2. Mở DevTools, xác nhận có **một `main`**, hai `nav` và một `footer` cấp trang.
3. Kiểm tra các ID `noi-dung-chinh`, `loi-ich`, `quy-trinh`, `lien-he` đều duy nhất.
4. Nhấn Tab từ đầu trang: skip link hiện ra.
5. Nhấn Enter: nhảy tới main; thử Tab tiếp theo để xem luồng focus.
6. Click từng link của hai menu: mỗi fragment tới đúng section.
7. Tắt CSS: skip link vẫn là link ở đầu trang và danh sách có ngữ nghĩa.
8. Tắt JavaScript: điều hướng và nội dung vẫn sử dụng được.
9. Dùng trình đọc màn hình nếu có: main, banner, navigation “Chính”, navigation “Mục lục trang”, contentinfo và heading được công bố phù hợp.
10. Thử màn hình nhỏ/zoom lớn, menu vẫn xuống dòng chứ không tràn.
11. Kiểm tra bằng bàn phím: không có mục tương tác chỉ hoạt động khi rê chuột.
12. Đọc lại nội dung: không có khoản phí hoặc lời xác nhận giao dịch bị giấu trong hiệu ứng.

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Một trang có `div class="main"` và một `main`. Hai phần tử có cung cấp cùng ngữ nghĩa landmark không?

**Gợi ý:** Không. Tên class không tự tạo main landmark. `main` có ý nghĩa HTML phù hợp trong ngữ cảnh đúng.

**Câu 2.** Tại sao nên đặt skip link **trước** navigation?

**Gợi ý:** Người dùng bàn phím có thể bỏ qua menu lặp lại mà không phải Tab qua menu đó trước.

**Câu 3.** `href="#noi-dung-chinh"` có hoạt động nếu `main id="content"` không?

**Gợi ý:** Không trỏ đúng ID; sửa cặp href/ID để khớp chính xác.

**Câu 4.** Viết `<a class="skip-link" href="#noi-dung-chinh">...` và CSS `display:none` có phải cách ẩn skip link tốt không?

**Gợi ý:** Không. `display:none` thường loại link khỏi tương tác focus. Cần cho nó xuất hiện khi nhận focus.

**Câu 5.** Vì sao hai `nav` nên có tên khác nhau?

**Gợi ý:** Người dùng công nghệ hỗ trợ cần phân biệt menu **Chính** với **Mục lục trang**. Nhãn rõ làm điều hướng theo landmark hữu ích hơn.

**Câu 6.** `header` bên trong `article` có nhất thiết là banner toàn trang không?

**Gợi ý:** Không. Nó thường mô tả phần đầu của article, không phải header cấp tài liệu.

**Câu 7.** Vì sao `section aria-labelledby` cần một ID duy nhất ở heading?

**Gợi ý:** Thuộc tính ARIA tham chiếu đúng Element cung cấp accessible name. ID trùng/mất làm tên vùng khó tin cậy.

**Câu 8.** Khi CSS tạo ba cột lợi ích, người đọc màn hình có bắt buộc đọc theo cột đang hiển thị không?

**Gợi ý:** Thứ tự đọc thường liên quan DOM. Cần sắp HTML đúng trình tự có nghĩa, không dùng CSS để đảo thứ tự khác ý định.

**Câu 9.** Một trang có skip link, `main` và menu đúng nhưng mọi thông tin chỉ được JavaScript thêm khi tải xong. Trang đã bền vững chưa?

**Gợi ý:** Chưa. Khi script lỗi, nội dung quan trọng có thể biến mất. Đưa thông tin thiết yếu vào HTML ban đầu hoặc một đường dự phòng tin cậy.

**Câu 10.** HTML checker báo không còn lỗi. Có phải skip link chắc chắn dễ dùng trên mọi trình duyệt không?

**Gợi ý:** Không. Cần thử focus, cuộn, Tab tiếp theo, CSS ẩn/hiện, sticky header, zoom và công nghệ hỗ trợ.

## Ghi nhớ

- **Trang giới thiệu tốt bắt đầu từ cấu trúc nội dung**, không phải hiệu ứng. Xác định tiêu đề, các mục và hành động chính trước khi dàn trang.
- Dùng **`header` cấp trang, `nav`, một `main`, `section`, `aside` phù hợp và `footer`** để tạo landmark/ngữ nghĩa giúp người dùng điều hướng.
- Với nhiều vùng `nav`, đặt tên phân biệt bằng `aria-label` hoặc `aria-labelledby`; trong mỗi menu dùng **`a href` thật**, thường nằm trong danh sách `ul`/`li`.
- **Skip link** đặt gần đầu `body`, trước menu, có `href="#id"` trỏ tới `main` hiện hữu. `tabindex="-1"` trên main có thể hỗ trợ đích focus mà không thêm điểm dừng Tab tuần tự.
- Nếu dùng CSS để ẩn skip link khi không focus, phải **hiện rõ khi focus** và không dùng `display:none` để vô hiệu đường tới.
- `h1` diễn đạt chủ đề chính, `h2` cho các section và `h3` cho các mục con. Chọn cấp heading theo cấu trúc, không theo cỡ chữ.
- ID của fragment/ARIA phải **duy nhất và khớp chính xác**; kiểm tra cả scroll và focus, đặc biệt với header dính.
- Giữ **thứ tự DOM có nghĩa**, menu responsive có thể xuống dòng và nội dung không chỉ tồn tại dưới dạng CSS/ảnh/JavaScript.
- Kiểm thử **checker, DOM, keyboard Tab/Enter, zoom, trình đọc màn hình và chế độ CSS/JS lỗi**. Trang cần duy trì nội dung, liên kết và định hướng khi tài nguyên phụ tải chậm hoặc không hoạt động.
- Bài thực hành một tệp chỉ là **mẫu học HTML**, không tạo kênh liên hệ, form backend hoặc dữ liệu phòng thật. Khi áp dụng vào sản phẩm, mọi URL, lịch và thông tin giao dịch phải được triển khai và xác minh.
