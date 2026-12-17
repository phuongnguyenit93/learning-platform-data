# Skip link để đi thẳng tới nội dung chính

Hãy hình dung một trang học trực tuyến có thanh thương hiệu, menu 12 liên kết, ô tìm kiếm và một số nút ở đầu trang. Người dùng chuột có thể nhìn thấy bài học và nhấp vào phần cần đọc. Nhưng người chỉ dùng bàn phím phải nhấn **Tab** qua nhiều điều khiển trước khi đến liên kết đầu tiên của bài học. Khi họ mở trang kế tiếp có cùng menu, hành trình ấy lại lặp lại.

**Skip link** (liên kết bỏ qua các khối lặp lại) là một đường tắt HTML, thường đặt ở đầu tài liệu, cho phép người dùng chuyển thẳng tới vùng nội dung chính. Ví dụ, liên kết **“Đến nội dung chính”** trỏ đến `<main id="noi-dung">`. Skip link đặc biệt có ích cho người điều hướng bằng bàn phím, nhưng cũng hỗ trợ người dùng trình đọc màn hình hoặc những người muốn bỏ qua menu dài.

Trong chương **Điều hướng tài liệu** của học phần **WEB_HTML**, bài này tập trung vào cách thiết kế skip link có **đích thật, nhãn rõ ràng, kiểu hiển thị khi nhận focus và hành vi kiểm tra được**. Đây là một phần của việc tạo tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, đồng thời giữ khả năng sử dụng khi CSS, JavaScript hoặc tài nguyên mạng tải chậm hay gặp lỗi.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích vấn đề **đi qua các khối nội dung lặp lại** khi chỉ dùng bàn phím.
2. Viết skip link bằng `<a href="#...">` trỏ đến một phần tử `main` có `id` duy nhất.
3. Dùng CSS để liên kết có thể không chiếm chỗ trong giao diện thông thường nhưng **hiện rõ khi được focus**.
4. Phân biệt sự thay đổi **vị trí cuộn** với sự thay đổi **focus bàn phím** và kiểm tra cả hai.
5. Tránh các lỗi như ẩn skip link bằng `display: none`, trỏ sai đích, đặt liên kết sau menu, dùng JavaScript không cần thiết hoặc làm vùng đích bị thanh đầu trang che khuất.
6. Kết hợp skip link với landmark, hệ thống tiêu đề, thứ tự DOM và các liên kết thật trong thiết kế có khả năng chịu lỗi.

## 2. Vấn đề: phải duyệt lại menu ở mọi trang

Xét một bố cục đơn giản:

```html
<body>
  <header>
    <a href="/">WEB_HTML</a>

    <nav aria-label="Chính">
      <a href="/html">HTML</a>
      <a href="/css">CSS</a>
      <a href="/javascript">JavaScript</a>
      <a href="/bai-tap">Bài tập</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main>
    <h1>Hướng dẫn tạo liên kết</h1>
    <p>Liên kết là thành phần cơ bản của điều hướng web.</p>
    <a href="/html/vi-du">Xem ví dụ</a>
  </main>
</body>
```

Các liên kết trong `header` thường nằm **trước** liên kết “Xem ví dụ” theo thứ tự tài liệu. Khi nhấn Tab từ đầu trang, người dùng sẽ đi qua các liên kết ở đầu trang trước khi đến điều khiển trong nội dung chính. Với một menu dài được lặp lại ở nhiều trang, thao tác này gây tốn công.

Một **cơ chế bỏ qua các khối lặp lại** giúp người dùng đến phần quan trọng nhanh hơn. Skip link là cách phổ biến để đáp ứng mục đích đó; nó cũng phù hợp với ý tưởng trong tiêu chí WCAG **2.4.1 Bypass Blocks**. Tiêu chí này yêu cầu có cơ chế bỏ qua các khối nội dung được lặp trên nhiều trang, **không bắt buộc mọi website phải dùng đúng một mẫu skip link duy nhất**.

### Skip link không phải nút cuộn lên đầu trang

Hai nhu cầu khác nhau:

| Nhu cầu | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Bỏ qua điều hướng lặp lại | “Đến nội dung chính” | Chuyển tới vùng nội dung chính |
| Quay lên đầu trang | “Lên đầu trang” | Quay lại đầu tài liệu |
| Đi tới một chương | “Đến phần ví dụ” | Điều hướng tới một mục cụ thể |
| Mở menu hoặc hộp thoại | “Mở menu” | Thực hiện hành động trong giao diện |

Skip link là **liên kết điều hướng trong cùng tài liệu**, không phải nút thực thi một hành động tùy ý. Vì thế phần tử `a` với `href` phù hợp hơn `button` hoặc `div` gắn `onclick`.

## 3. Cấu trúc HTML tối thiểu của skip link

Giải pháp cơ bản chỉ cần một liên kết và một đích có `id`:

```html
<body>
  <a href="#noi-dung">Đến nội dung chính</a>

  <header>
    <nav aria-label="Chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
    </nav>
  </header>

  <main id="noi-dung" tabindex="-1">
    <h1>Bài học HTML</h1>
    <p>Đây là nội dung chính của trang.</p>
  </main>
</body>
```

Các thành phần có vai trò khác nhau:

- **`a href="#noi-dung"`**: một liên kết fragment (*mảnh URL*) tới phần tử có ID `noi-dung` ngay trong tài liệu.
- **Văn bản “Đến nội dung chính”**: tên liên kết cho biết đích đến và hành động mong đợi.
- **`main`**: landmark nhận diện vùng nội dung chính, có ngữ nghĩa riêng cho công nghệ hỗ trợ.
- **`id="noi-dung"`**: xác định điểm đích để liên kết fragment tìm đến.
- **`tabindex="-1"`**: cho phép phần tử vốn không phải điều khiển thông thường có thể nhận focus trong những tình huống điều hướng bằng chương trình hoặc trình duyệt, nhưng **không đưa `main` vào thứ tự Tab tuần tự**.

Trong các trường hợp đơn giản, liên kết fragment đến `main` có thể hoạt động chỉ với `id`. Thêm `tabindex="-1"` là lựa chọn thực hành hữu ích khi cần đích có thể nhận focus rõ ràng và kiểm tra hành vi bàn phím, nhất là khi có xử lý điều hướng bổ sung. Nó không phải một “phím tắt” tự động; cần kiểm tra trên trình duyệt và công nghệ hỗ trợ mục tiêu.

### 3.1. Vì sao đặt skip link trước `header`?

Thứ tự các phần tử quyết định thứ tự điều hướng mặc định của nhiều điều khiển:

```text
Thứ tự trong DOM:
1. Skip link: Đến nội dung chính
2. Liên kết thương hiệu
3. Các liên kết điều hướng chính
4. Nội dung trong main
5. Các liên kết khác trong trang
```

Người dùng nhấn **Tab lần đầu** có thể gặp skip link trước menu và chọn chuyển thẳng tới bài học. Nếu skip link lại đặt **sau** hàng chục liên kết trong menu, nó không giải quyết vấn đề bỏ qua khối lặp lại ban đầu.

Skip link thường là một trong những phần tử tương tác đầu tiên trong `body`. Không nên đặt nó trong một nhóm đã bị ẩn, sau menu dài hoặc ở vùng phải bấm nhiều lần mới tới.

### 3.2. `href` phải khớp đúng `id`

Đúng:

```html
<a href="#main-content">Đến nội dung chính</a>
<main id="main-content" tabindex="-1">
  <h1>Giới thiệu HTML</h1>
</main>
```

Sai vì không tìm thấy đích:

```html
<a href="#main-content">Đến nội dung chính</a>
<main id="primary-content">
  <h1>Giới thiệu HTML</h1>
</main>
```

Trong trường hợp sai, giá trị `#main-content` không khớp `id="primary-content"`. Trình duyệt có thể đổi mảnh URL mà không đưa người dùng tới vùng mong muốn.

Đối với `id`:

- Chọn tên ổn định, không có khoảng trắng, dễ đọc và không nhầm lẫn với những đích khác.
- **Không dùng trùng ID** cho nhiều phần tử trong cùng tài liệu.
- Đảm bảo đích thực sự có mặt khi người dùng kích hoạt liên kết.
- Nếu ứng dụng có nhiều giao diện, đừng để bản cập nhật JavaScript vô tình xóa hoặc đổi ID của vùng chính.

## 4. Focus và vị trí cuộn là hai điều cần kiểm tra riêng

Khi người dùng nhấn **Enter** trên skip link, có hai kết quả liên quan nhưng không hoàn toàn đồng nhất:

1. **Vị trí cuộn (scroll position)**: phần nội dung đích được đưa vào vùng nhìn.
2. **Focus bàn phím (keyboard focus)**: điểm nhận các thao tác bàn phím tiếp theo chuyển sang đích hoặc một vị trí có logic phù hợp.

Một trang có thể **cuộn đúng** nhưng focus vẫn ở liên kết tại đầu trang. Khi người dùng nhấn Tab tiếp, họ lại đi qua menu, trái với kỳ vọng bỏ qua điều hướng.

Trình duyệt có cơ chế điều hướng fragment và xử lý điểm focus, nhưng hành vi chi tiết có thể khác nhau giữa phiên bản trình duyệt và công nghệ hỗ trợ. Vì vậy không nên chỉ thử bằng chuột và nhìn xem trang đã cuộn hay chưa.

### 4.1. Vai trò của `tabindex="-1"`

```html
<main id="noi-dung" tabindex="-1">
  <h1>Nội dung chính</h1>
  <p>Bắt đầu đọc bài học tại đây.</p>
  <a href="/bai-tap">Làm bài tập</a>
</main>
```

Giá trị `-1` có nghĩa:

- `main` có thể là **đích focus** của những cơ chế phù hợp, như `element.focus()`.
- `main` không trở thành một điểm dừng mới trong thứ tự Tab thông thường chỉ vì thuộc tính này.
- Thuộc tính không biến `main` thành nút, liên kết hay điều khiển nhập dữ liệu.
- Focus đi đến `main` **không đồng nghĩa** người dùng sẽ nghe mọi nội dung bên trong ngay lập tức; cách công bố phụ thuộc công nghệ hỗ trợ.

Tránh `tabindex="1"` hoặc giá trị dương chỉ để “đẩy vùng chính lên trước”: chúng có thể làm thứ tự Tab mất tự nhiên. Với skip link thông thường, `tabindex="-1"` là lựa chọn đơn giản và ít gây xáo trộn.

### 4.2. Cách kiểm tra focus trong DevTools

Khi thử nghiệm:

1. Tải lại trang.
2. Nhấn **Tab** đến skip link.
3. Nhấn **Enter** để kích hoạt.
4. Quan sát vùng chính có hiện ra không.
5. Nhấn **Tab** tiếp: điểm focus có chuyển tới phần tương tác hợp lý bên trong hoặc sau vùng chính không?
6. Nếu cần chẩn đoán, dùng Console xem phần tử đang được focus.

```js
console.log(document.activeElement);
console.log(document.activeElement?.tagName);
```

Với đích `main tabindex="-1"`, trong nhiều tình huống khi trình duyệt chuyển focus đúng, `document.activeElement` có thể là `main`. Nhưng **không coi một kết quả DOM duy nhất là bằng chứng đủ**: hãy thử đường đi Tab thực tế và kiểm tra công nghệ hỗ trợ nếu có thể.

## 5. CSS để liên kết hiện khi nhận focus

Nhiều giao diện không muốn skip link luôn hiển thị trên màn hình. Điều đó có thể chấp nhận được **nếu liên kết vẫn nhận focus bằng bàn phím và hiện rõ khi người dùng đến nó**.

### 5.1. Mẫu CSS ẩn ngoài vùng nhìn, hiện khi focus

```html
<a class="skip-link" href="#noi-dung">Đến nội dung chính</a>
```

```css
.skip-link {
  position: absolute;
  top: -10rem;
  left: 1rem;
  z-index: 1000;

  padding: 0.75rem 1rem;
  border: 2px solid currentColor;
  border-radius: 0.25rem;
  background: #fff;
  color: #111;
}

.skip-link:focus {
  top: 1rem;
  outline: 3px solid #0b57d0;
  outline-offset: 3px;
}
```

Giải thích:

- `position: absolute` và `top: -10rem` đưa liên kết ra ngoài vùng nhìn thông thường mà **không dùng `display: none`**.
- `:focus` đặt nó về vị trí dễ thấy khi người dùng Tab tới.
- `z-index` giúp liên kết nằm trên các thành phần giao diện khác trong điều kiện xếp lớp thông thường; vẫn phải kiểm tra với thanh đầu trang có stacking context.
- Màu nền, màu chữ, viền và outline giúp liên kết có thể nhận biết rõ, không chỉ xuất hiện bằng một thay đổi màu rất nhẹ.

Mẫu này dùng giá trị minh họa. Với trang có cỡ chữ lớn, thanh đầu trang cố định hoặc mức phóng to cao, hãy điều chỉnh và thử thực tế để skip link không bị che khuất.

### 5.2. Những cách ẩn dễ làm skip link không dùng được

Không nên áp dụng:

```css
/* Lỗi thường gặp: liên kết không còn nhận focus qua Tab. */
.skip-link {
  display: none;
}
```

Hoặc:

```css
/* Thường làm liên kết không thể sử dụng bằng bàn phím. */
.skip-link {
  visibility: hidden;
}
```

Nếu liên kết bị ẩn theo các cách này, người dùng có thể không thể Tab đến nó, và quy tắc `:focus` sẽ không có cơ hội kích hoạt theo cách mong muốn. Việc xóa khỏi accessibility tree hoặc loại khỏi khả năng focus khiến cơ chế skip link mất tác dụng.

Cũng tránh:

```html
<a href="#noi-dung" tabindex="-1">Đến nội dung chính</a>
```

Ở đây `tabindex="-1"` đặt lên **chính liên kết**, khiến nó bị loại khỏi thứ tự Tab thường. Thuộc tính này có thể phù hợp cho **đích `main`**, nhưng **không phù hợp cho skip link cần người dùng Tab tới**.

### 5.3. Có thể để skip link luôn hiển thị

Không có yêu cầu rằng skip link phải ẩn ngoài màn hình. Một liên kết “Đến nội dung chính” luôn nhìn thấy được cũng là phương án hợp lệ:

```html
<body>
  <p><a href="#noi-dung">Bỏ qua menu, đến bài học</a></p>
  <header>...</header>
  <main id="noi-dung" tabindex="-1">...</main>
</body>
```

Khi thiết kế cho người lớn tuổi, người có thị lực yếu hoặc các hệ thống nội bộ có thao tác lặp nhiều, đường tắt hiển thị thường xuyên thậm chí có thể rõ ràng hơn. Điều quan trọng là **nó dùng được**, không phải nó ẩn hay hiện theo một phong cách cụ thể.

## 6. Bản HTML hoàn chỉnh: trang tài liệu có skip link

Mẫu sau có đầu trang, menu, nội dung chính và phần cuối. Không cần JavaScript để skip link thực hiện điều hướng cơ bản.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học liên kết HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Tìm hiểu cách tạo liên kết và điều hướng tài liệu HTML.">

  <style>
    .skip-link {
      position: absolute;
      top: -10rem;
      left: 1rem;
      z-index: 1000;
      padding: 0.75rem 1rem;
      color: #111;
      background: #fff;
      border: 2px solid currentColor;
    }

    .skip-link:focus {
      top: 1rem;
      outline: 3px solid #0b57d0;
      outline-offset: 3px;
    }

    nav ul {
      display: flex;
      gap: 1rem;
      flex-wrap: wrap;
    }

    main:focus {
      outline: 3px solid #0b57d0;
      outline-offset: 0.25rem;
    }

    main h1 {
      margin-block-start: 0.5rem;
    }
  </style>
</head>
<body>
  <a class="skip-link" href="#noi-dung">
    Đến nội dung chính
  </a>

  <header>
    <p><a href="/">WEB_HTML</a></p>

    <nav aria-label="Chính">
      <ul>
        <li><a href="/html">HTML</a></li>
        <li><a href="/css">CSS</a></li>
        <li><a href="/bai-tap">Bài tập</a></li>
        <li><a href="/ho-tro">Hỗ trợ</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung" tabindex="-1">
    <article>
      <h1>Liên kết và điều hướng trong HTML</h1>

      <p>
        Dùng phần tử <code>a</code> với <code>href</code>
        để tạo liên kết đến tài liệu hoặc vị trí khác.
      </p>

      <h2>Tạo liên kết</h2>
      <p>
        <a href="/html/lien-ket/vi-du">Xem ví dụ về liên kết</a>.
      </p>

      <h2>Thực hành</h2>
      <p>
        <a href="/html/lien-ket/bai-tap">Chuyển đến bài tập</a>.
      </p>
    </article>
  </main>

  <footer>
    <p>© 2026 WEB_HTML.</p>
    <a href="/lien-he">Liên hệ</a>
  </footer>
</body>
</html>
```

### Điểm cần quan sát

1. Skip link là phần tử `a` đầu tiên có thể nhận focus trong `body`, trước các liên kết thương hiệu và menu.
2. `href="#noi-dung"` khớp với `id="noi-dung"` trên `main`.
3. `main` có `tabindex="-1"` để hỗ trợ nhận focus mà không tạo điểm Tab dư thừa.
4. `h1` diễn đạt tiêu đề bài học; `main` diễn đạt **vùng chính**. Hai thành phần bổ sung nhau, không thay thế nhau.
5. Menu dùng `nav` cùng danh sách `ul` và các liên kết `a href` thật; skip link không làm menu mất tác dụng.
6. CSS chỉ điều khiển cách hiển thị skip link. Nếu CSS bị chặn, liên kết **vẫn hiển thị như liên kết thông thường** và có thể kích hoạt bằng bàn phím.
7. Mẫu không cần JavaScript cho điều hướng fragment, nên hành vi không bị phụ thuộc vào việc script tải thành công.

Các địa chỉ như `/html`, `/bai-tap` và `/lien-he` là minh họa; trong website thật, cần có trang đích tương ứng.

**Về focus outline của `main`:** ví dụ chủ động hiển thị viền khi vùng `main` nhận focus để người dùng nhận biết nơi vừa đến. Với bố cục dài, viền bao quanh cả vùng có thể không phải cách hiển thị thuận tiện nhất; có thể thay bằng cách làm nổi bật phần đầu vùng đích hoặc heading, miễn là dấu hiệu vị trí vẫn rõ ràng và đã được kiểm tra bằng bàn phím. Không nên xóa dấu focus mà không có giải pháp thay thế.

## 7. Skip link và landmark `main` bổ trợ nhau

Câu hỏi thường gặp: **“Nếu trang đã có `main` thì có cần skip link nữa không?”**

`main` giúp công nghệ hỗ trợ có khả năng điều hướng theo landmark nhận diện vùng nội dung chính. Tuy nhiên, người chỉ dùng bàn phím **không có trình đọc màn hình** thường dùng Tab để di chuyển giữa các điều khiển. Họ vẫn có thể phải đi qua menu dài nếu không có đường tắt.

| Cơ chế | Hữu ích nhất cho | Có tự giải quyết mọi tình huống? |
| --- | --- | --- |
| `<main>` | Xác định landmark nội dung chính cho công nghệ hỗ trợ | Không tạo liên kết Tab để bỏ qua menu |
| Skip link `<a href="#noi-dung">` | Người điều hướng theo Tab muốn đi thẳng đến nội dung | Cần đích tồn tại, hành vi fragment/focus và kiểu hiển thị đúng |
| Hệ thống `h1`–`h6` | Điều hướng giữa các đề mục của nội dung | Không thay thế landmark và skip link |
| `nav` với liên kết thật | Điều hướng giữa các tài liệu hoặc chuyên mục | Không phải là cơ chế bỏ qua menu |
| Thứ tự DOM hợp lý | Bảo đảm nội dung và focus có trình tự tự nhiên | Không loại bỏ hoàn toàn chi phí duyệt menu lặp lại |

**Lựa chọn tốt:** dùng `main` có ngữ nghĩa, skip link đến vùng chính và heading mô tả nội dung. Không nên thay `main` bằng một `div` gắn `class="main"` chỉ vì đã có skip link.

### Có cần gắn `role="main"` vào `main`?

Thông thường **không**:

```html
<main id="noi-dung" tabindex="-1">
  <h1>Bài học</h1>
</main>
```

Phần tử `main` đã có ngữ nghĩa tương ứng. Thêm `role="main"` thường chỉ lặp lại vai trò sẵn có. Tương tự, `nav` đã mang ngữ nghĩa điều hướng; hãy ưu tiên HTML gốc trước khi bổ sung ARIA.

### Có cần tạo nhiều `main` để có nhiều skip link?

Trong cấu trúc tài liệu thông thường, chỉ nên có **một vùng nội dung chính đang hoạt động**. Nếu muốn tạo đường tắt đến ô tìm kiếm, bảng dữ liệu lớn hoặc phần bài tập, có thể dùng liên kết fragment tới những vùng có ID riêng, **không tạo nhiều `main`**.

Ví dụ:

```html
<a href="#noi-dung">Đến nội dung chính</a>
<a href="#tim-kiem">Đến tìm kiếm</a>

<header>
  <form id="tim-kiem" action="/tim" method="get" role="search">
    <label for="q">Từ khóa</label>
    <input id="q" name="q" type="search">
    <button type="submit">Tìm</button>
  </form>
</header>

<main id="noi-dung" tabindex="-1">
  <h1>Trang tài liệu</h1>
</main>
```

Hai liên kết có đích và mục đích khác nhau. Nhưng **không nên thêm quá nhiều skip link** ở đầu trang khiến người dùng lại phải đi qua một danh sách đường tắt dài. Với các mục trong bài, thường nên có mục lục hoặc hệ thống tiêu đề để điều hướng.

## 8. Thanh đầu trang cố định và vấn đề đích bị che

Khi `header` dùng `position: sticky` hoặc `position: fixed`, trình duyệt có thể cuộn tới `main` nhưng phần đầu của nó bị thanh đầu trang che khuất.

Ví dụ:

```css
.site-header {
  position: sticky;
  top: 0;
  z-index: 50;
  background: white;
}

main[id] {
  scroll-margin-top: 5rem;
}
```

`scroll-margin-top` giúp chừa khoảng trống khi đích được cuộn vào vùng nhìn trong các cơ chế cuộn có hỗ trợ. Con số `5rem` chỉ là ví dụ; nên phù hợp với chiều cao thực tế của thanh đầu trang và kiểm tra trên nhiều kích thước màn hình.

Các lưu ý khác:

- Nếu header cao hơn trên điện thoại hoặc khi zoom, khoảng chừa cố định có thể không đủ.
- Skip link đang focus phải hiển thị **trên** header, không bị lớp phủ hoặc vùng có `overflow: hidden` cắt mất.
- Tránh chuyển trang bằng hiệu ứng cuộn dài không cần thiết. Nếu dùng `scroll-behavior: smooth`, cân nhắc tùy chọn người dùng giảm chuyển động (*prefers-reduced-motion*).
- Bảo đảm mục tiêu hiển thị ở vị trí **có thể định hướng được**; một trang cuộn đúng đến `main` nhưng chỉ hiện một khoảng trống lớn vẫn khó hiểu.

Với `position: fixed`, thanh đầu trang có thể nằm ngoài luồng tài liệu; cần thêm khoảng đệm bố cục phù hợp để không đè lên nội dung. Chỉ chỉnh `scroll-margin-top` không thay thế giải pháp bố cục đó.

### Khi trang có nhiều vùng cuộn

Một ứng dụng có khung nội dung `overflow: auto` bên trong layout có thể không dùng vùng cuộn của toàn cửa sổ. Skip link vẫn có thể tìm đến đích, nhưng **vùng cuộn nào di chuyển** và **điểm focus tiếp theo** cần được thử ở giao diện thật. Không chỉ kiểm tra việc thay đổi dấu `#...` trên URL.

## 9. Nội dung tải chậm, SPA và việc giữ đích ổn định

### 9.1. Trang HTML thông thường: ưu tiên hoạt động không cần script

Mẫu tốt:

```html
<body>
  <a href="#main-content">Đến nội dung chính</a>

  <header>
    <nav aria-label="Chính">
      <a href="/">Trang chủ</a>
    </nav>
  </header>

  <main id="main-content" tabindex="-1">
    <h1>Khái niệm về HTML</h1>
    <p>HTML xác định cấu trúc của một tài liệu web.</p>
  </main>
</body>
```

Cơ chế fragment có sẵn của trình duyệt hỗ trợ điều hướng cơ bản, **không phải chờ file JavaScript** để gắn sự kiện nhấp. Nếu CSS chưa tải, skip link vẫn là liên kết thật; nếu script gặp lỗi, vùng chính vẫn có nội dung để đọc.

Đây là nguyên tắc **progressive enhancement**: đưa chức năng cơ bản vào HTML, sau đó mới thêm hiệu ứng, cuộn mượt hoặc các tiện ích nâng cao khi cần.

### 9.2. Trường hợp đích chỉ xuất hiện sau JavaScript

Một trang ứng dụng chỉ có:

```html
<a href="#noi-dung">Đến nội dung chính</a>
<header>...</header>
<div id="app"></div>
<script src="/app.js" defer></script>
```

Trước khi `app.js` chạy, không có `id="noi-dung"`. Nếu người dùng kích hoạt skip link sớm, liên kết không có đích trong DOM. Khi mạng chậm hoặc script lỗi, nó có thể không bao giờ hoạt động.

Cách tốt hơn là giữ **vùng chính và ID ổn định trong HTML ban đầu**:

```html
<a href="#noi-dung">Đến nội dung chính</a>
<header>...</header>

<main id="noi-dung" tabindex="-1">
  <h1>Danh sách bài học</h1>
  <p>Đọc các bài học về cấu trúc và ngữ nghĩa HTML.</p>
  <a href="/bai-hoc">Xem bài học</a>
</main>

<script src="/app.js" defer></script>
```

JavaScript có thể bổ sung bộ lọc, phân trang hoặc nội dung nâng cao, nhưng vẫn nên giữ `main` và điểm đích. Nếu mô hình ứng dụng buộc phải dựng hoàn toàn phía client, cần thiết kế trạng thái tải, đích điều hướng và quản lý focus rõ ràng; bản thân skip link không tự sửa được sự thiếu vắng nội dung.

### 9.3. Ứng dụng một trang (SPA) cần phân biệt hai loại điều hướng

Trong SPA:

- **Skip link trong trang:** người dùng muốn bỏ qua menu lặp lại để đến vùng chính của màn hình hiện tại.
- **Điều hướng giữa các màn hình/route:** khi nội dung trang thay đổi không tải lại tài liệu, ứng dụng có thể cần chuyển focus tới heading hoặc vùng chính và công bố thay đổi phù hợp.

Hai vấn đề này có liên quan nhưng **không đồng nhất**. Giữ `main id="noi-dung"` ổn định giúp skip link không mất đích khi route thay đổi. Tuy nhiên, sau một lần điều hướng SPA, người dùng trình đọc màn hình có thể không tự được thông báo rằng nội dung chính đã đổi; cần xử lý riêng trong logic điều hướng ứng dụng.

Một xử lý focus đơn giản khi **ứng dụng chủ động chuyển route** có thể giống:

```js
// Chỉ minh họa bước focus sau khi nội dung route đã cập nhật.
const main = document.querySelector("#noi-dung");

if (main) {
  main.focus();
}
```

Đừng gắn đoạn `focus()` vào mọi sự kiện cuộn hoặc mọi nhấp liên kết: làm vậy có thể giật focus ngoài dự kiến. Đối với skip link HTML cơ bản, **ưu tiên để trình duyệt xử lý `href="#noi-dung"`** rồi chỉ bổ sung JavaScript nếu kiểm thử cho thấy một vấn đề cụ thể cần giải quyết.

Nếu bổ sung xử lý fragment bằng JavaScript, cần tránh gọi `event.preventDefault()` rồi quên cập nhật URL, cuộn hoặc focus. Khi can thiệp vào hành vi gốc, bạn phải kiểm tra lại cả điều hướng chuột, bàn phím, lịch sử và công nghệ hỗ trợ.

## 10. Cách viết tên skip link và những lỗi dễ gặp

Tên liên kết nên mô tả hành động và đích:

| Tên liên kết | Đánh giá |
| --- | --- |
| “Đến nội dung chính” | Rõ ràng, phù hợp |
| “Bỏ qua menu, đến bài học” | Rõ mục đích nếu menu là khối cần bỏ qua |
| “Skip to main content” | Phù hợp nếu ngôn ngữ giao diện là tiếng Anh |
| “Bấm vào đây” | Không cho biết đích đến |
| “Nhấn Enter để di chuyển” | Mô tả thao tác nhưng thiếu nội dung đích |
| “Đến cuối trang” | Không đúng nếu đích là `main` ở giữa tài liệu |

Với tài liệu tiếng Việt, dùng văn bản tiếng Việt và khai báo ngôn ngữ chính, ví dụ `<html lang="vi">`.

### Bảng lỗi và cách sửa

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| `href="#main"` nhưng không có `id="main"` | Không có đích tương ứng | Đồng bộ `href` và `id` |
| Nhiều phần tử trùng cùng `id` | Đích khó dự đoán, HTML không hợp lệ | Dùng ID duy nhất |
| Skip link đặt sau menu dài | Không bỏ qua được các liên kết lặp lại trước nó | Đặt trước `header` hoặc trước nhóm lặp lại |
| CSS `display: none` lên skip link | Không nhận focus bằng Tab như mong muốn | Ẩn ngoài vùng nhìn và hiện ở `:focus`, hoặc luôn hiển thị |
| `tabindex="-1"` đặt trên skip link | Liên kết không còn trong thứ tự Tab thường | Để skip link nhận focus mặc định; đặt `-1` trên **đích** nếu cần |
| Dùng `<div onclick>` thay cho `a href` | Thiếu hành vi liên kết và hỗ trợ bàn phím chuẩn | Dùng `a` với `href` |
| Đích là vùng ẩn hoặc chưa được tạo | Không dẫn đến nội dung người dùng có thể đọc | Bảo đảm `main` có trong DOM và hiển thị |
| Header sticky che nội dung sau khi nhảy | Người dùng không thấy nơi đã đến | Điều chỉnh bố cục, `scroll-margin-top` và kiểm tra zoom |
| Chỉ kiểm tra trang đã cuộn | Có thể bỏ sót focus vẫn ở menu | Thử Tab tiếp và xem `document.activeElement` |
| Chỉ dùng `main`, không cân nhắc người dùng Tab | Một số người vẫn phải duyệt menu dài | Cung cấp skip link hoặc cơ chế bỏ qua phù hợp |

### Có nên dùng `aria-label` cho skip link?

Nếu liên kết đã có văn bản dễ hiểu:

```html
<a href="#noi-dung">Đến nội dung chính</a>
```

thì thường **không cần** thêm `aria-label`. Văn bản liên kết đã cung cấp tên có thể truy cập. Nếu thêm một nhãn ARIA khác hẳn văn bản nhìn thấy, tên được công bố cho công nghệ hỗ trợ có thể không khớp với nội dung người dùng nhìn thấy, gây khó khăn khi tương tác.

Chỉ bổ sung thuộc tính trợ năng khi thực sự cần và bảo đảm tên nhất quán với văn bản hiển thị.

## 11. Kiểm tra theo từng góc nhìn người dùng

### 11.1. Thử chỉ bằng bàn phím

Thực hiện trên trang đã tải lại, không dùng chuột:

1. Đưa focus về đầu luồng điều hướng, chẳng hạn tải lại trang trong ngữ cảnh kiểm thử.
2. Nhấn **Tab**. Skip link có là một trong các điểm focus đầu tiên không?
3. Khi skip link được focus, nó có **xuất hiện rõ**, đủ tương phản và không bị che bởi menu/sticky header không?
4. Nhấn **Enter**. Nội dung chính có được đưa vào vùng nhìn không?
5. Nhấn **Tab** tiếp. Điểm focus có tiếp tục đến liên kết/điều khiển đúng trình tự nội dung không, hay nhảy lại menu?
6. Thử **Shift+Tab** để xem việc quay lại có logic, và không có điểm bị kẹt focus.

Các phím tắt riêng của trình đọc màn hình không thay thế bài kiểm tra này: người dùng chỉ có bàn phím vẫn cần một luồng thao tác có thể hiểu.

### 11.2. Kiểm tra trong DevTools

Xem đồng thời:

- **Elements/Inspector**: `a[href="#noi-dung"]` có đứng sớm trong `body` không; `main#noi-dung` có tồn tại không?
- **Computed styles**: liên kết có nhận `display: none`, `visibility: hidden` hoặc bị cắt bởi thuộc tính `overflow` từ phần tử cha không?
- **Accessibility tree**: liên kết có tên có thể truy cập rõ ràng; vùng chính có vai trò `main` không?
- **Console**: sau khi kích hoạt liên kết, thử `document.activeElement` nếu cần phân tích điểm focus.
- **Responsive/zoom**: ở mức phóng to lớn hoặc màn hình hẹp, skip link và đích vẫn hiện đủ không?

### 11.3. Thử bằng trình đọc màn hình

Với tổ hợp công nghệ có sẵn:

1. Kiểm tra tên liên kết skip có dễ hiểu và đúng ngôn ngữ không.
2. Kích hoạt liên kết và xem vị trí đọc có chuyển đến nội dung chính theo cách hợp lý không.
3. Kiểm tra landmark `main` có xuất hiện trong danh sách landmark.
4. Kiểm tra heading `h1` tại vùng chính, để người dùng nhận diện nơi vừa đến.

Các sản phẩm và phiên bản có thể khác nhau về việc công bố fragment, vị trí con trỏ đọc và focus. Vì thế đánh giá nên dựa trên thiết bị/trình duyệt mục tiêu thay vì suy đoán chỉ từ một thử nghiệm.

### 11.4. Thử khi tài nguyên bị lỗi

- **Tắt CSS:** skip link vẫn hiện như liên kết thường và nhảy được đến `main`?
- **Tắt JavaScript:** skip link vẫn hoạt động vì dùng `href` gốc? Nội dung chính có sẵn để đọc?
- **Mô phỏng mạng chậm:** đích có tồn tại sớm trong DOM? Người dùng có thể kích hoạt liên kết trước khi CSS/JS tải xong?
- **Tải ảnh lỗi:** bài viết vẫn có tiêu đề và văn bản hữu ích, ảnh quan trọng có `alt` phù hợp?
- **Lỗi một phần trong trang:** skip link không trỏ đến vùng bị ẩn hoặc bản sao ID do component render trùng?

Đây là cách kiểm tra khả năng chịu lỗi của toàn trang, không chỉ của một thẻ `a`.

## 12. Bài tập thực hành

### Bài 1: Thêm skip link cho trang đang thiếu

Cho mã HTML:

```html
<body>
  <header>
    <nav aria-label="Chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main>
    <h1>Cấu trúc tài liệu HTML</h1>
    <p>Đây là nội dung bài học.</p>
    <a href="/thuc-hanh">Thực hành</a>
  </main>
</body>
```

Yêu cầu: thêm liên kết **“Đến nội dung chính”**, bảo đảm đích đúng và có thể nhận focus khi cần; không sửa các liên kết menu thành phần tử khác.

### Bài 2: Phát hiện bốn lỗi

Một trang có đoạn mã:

```html
<style>
  .skip-link { display: none; }
  .skip-link:focus { display: block; }
</style>

<header>
  <nav>
    <a href="/">Trang chủ</a>
    <a href="/html">HTML</a>
  </nav>
</header>

<a class="skip-link" href="#main">Đến nội dung chính</a>
<main id="content"><h1>Bài học</h1></main>
```

Chỉ ra ít nhất **ba lỗi trực tiếp** và viết lại để skip link đứng đúng vị trí, có đích hợp lệ và có thể nhìn thấy khi focus.

### Bài 3: Focus và cuộn

Người kiểm thử nhấn Tab vào skip link, nhấn Enter và thấy `main` xuất hiện trên màn hình. Sau đó nhấn Tab lần nữa thì lại tới liên kết thương hiệu trong menu.

1. Điều gì đã hoạt động?
2. Vấn đề nào còn có thể tồn tại?
3. Bạn sẽ kiểm tra thuộc tính/điểm focus nào và cải tiến ra sao?

### Bài 4: Thanh đầu trang cố định

Trang có header cao khoảng 72px ở desktop và 112px ở mobile. Khi nhảy đến `main`, tiêu đề `h1` bị header che. Hãy nêu cách tiếp cận CSS để giải quyết và lý do cần thử ở nhiều kích thước màn hình hoặc mức phóng to.

### Bài 5: Phân biệt giải pháp cho hai nhóm người dùng

Một thành viên nói: “Đã có `main` rồi nên không cần skip link; người dùng trình đọc màn hình đã có phím nhảy landmark”.

Hãy giải thích vì sao nhận định này **chưa xét hết người dùng** và đề xuất giải pháp không làm thừa nhiều landmark.

### Bài 6: Trang ứng dụng tạo nội dung bằng script

Trang có skip link `href="#noi-dung"`, nhưng trước khi JavaScript chạy, tài liệu chỉ chứa một `div id="app"`. Nêu rủi ro khi script tải chậm và một cách sửa giữ đường tắt hoạt động càng sớm càng tốt.

## 13. Đáp án tham khảo

### Đáp án bài 1

```html
<body>
  <a href="#noi-dung">Đến nội dung chính</a>

  <header>
    <nav aria-label="Chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main id="noi-dung" tabindex="-1">
    <h1>Cấu trúc tài liệu HTML</h1>
    <p>Đây là nội dung bài học.</p>
    <a href="/thuc-hanh">Thực hành</a>
  </main>
</body>
```

Liên kết được đặt trước menu, `href` khớp `id` và `main` có thể được focus mà không tham gia thứ tự Tab thường. Ví dụ chưa thêm CSS, nên skip link **luôn hiển thị**; điều đó vẫn hợp lệ và dễ thử.

### Đáp án bài 2

Các lỗi chính:

1. `display: none` làm skip link không thể nhận focus qua Tab như mong đợi.
2. Skip link đặt **sau** menu; người dùng vẫn phải duyệt phần muốn bỏ qua.
3. `href="#main"` không khớp `id="content"`.
4. Chưa có kiểu hiển thị tương phản, dễ nhận biết khi focus (nếu chọn cách ẩn/hiện theo focus).

Một phương án sửa:

```html
<style>
  .skip-link {
    position: absolute;
    top: -10rem;
    left: 1rem;
    padding: 0.75rem 1rem;
    background: white;
    color: black;
  }
  .skip-link:focus {
    top: 1rem;
    outline: 3px solid blue;
  }
</style>

<a class="skip-link" href="#content">Đến nội dung chính</a>

<header>
  <nav aria-label="Chính">
    <a href="/">Trang chủ</a>
    <a href="/html">HTML</a>
  </nav>
</header>

<main id="content" tabindex="-1">
  <h1>Bài học</h1>
</main>
```

Đoạn minh họa giả định các phần tử nằm trong `body` và CSS nằm ở `head`. Không nên hiểu CSS trong ví dụ này là đã kiểm tra tương phản cho mọi hệ màu; cần thử trong giao diện thực tế.

### Đáp án bài 3

**Vị trí cuộn** đã thay đổi, nhưng **focus hoặc trình tự Tab** có thể chưa được chuyển đúng. Kiểm tra `href`, `id`, sự hiện diện của `tabindex="-1"` trên đích, thử `document.activeElement` và đường đi Tab thực tế. Nếu cần, kiểm tra đặc thù trình duyệt và chỉ bổ sung quản lý focus bằng script sau khi xác định được nguyên nhân. Không sửa bằng cách đặt `tabindex` dương cho các phần tử trong menu.

### Đáp án bài 4

Có thể điều chỉnh bố cục để nội dung không nằm sau header và đặt `scroll-margin-top` lên `main`. Ví dụ:

```css
main[id] {
  scroll-margin-top: 5rem;
}

@media (max-width: 40rem) {
  main[id] {
    scroll-margin-top: 8rem;
  }
}
```

Các giá trị chỉ minh họa, không phải số chính xác tương đương mọi cỡ chữ/zoom. Cần thử trên desktop/mobile và khi phóng to vì header có thể đổi chiều cao.

### Đáp án bài 5

`main` là landmark hữu ích cho trình đọc màn hình có lệnh điều hướng landmark, nhưng người **chỉ dùng bàn phím** không nhất thiết có các lệnh đó. Một skip link ở đầu `body` trỏ đến `main` cung cấp lối tắt cho nhóm người dùng này. Không cần tạo thêm `main` hay gắn vai trò ARIA trùng lặp.

### Đáp án bài 6

Nếu `main#noi-dung` chưa có trong DOM, liên kết fragment chưa có đích khi người dùng kích hoạt. Với trang có khả năng kết xuất HTML ban đầu, nên đặt `main id="noi-dung" tabindex="-1"` cùng tiêu đề và nội dung nền tảng ngay trong phản hồi HTML, rồi cho JavaScript nâng cấp giao diện. Nếu ứng dụng phải tạo nội dung client-side, cần quản lý trạng thái tải, thời điểm đích xuất hiện và hành vi focus một cách có kiểm thử.

## 14. Checklist triển khai

Trước khi hoàn thiện trang có skip link, kiểm tra:

1. **Đúng phần tử:** skip link là `a` có `href`, không phải `div` gắn sự kiện nhấp?
2. **Đặt sớm:** người nhấn Tab có gặp skip link trước khối điều hướng lặp lại?
3. **Tên rõ:** văn bản cho biết đích là nội dung chính, phù hợp ngôn ngữ trang?
4. **Đích thật:** `href="#..."` khớp với `id` duy nhất của vùng có nội dung?
5. **Landmark:** trang có `main` đúng ngữ nghĩa, không có nhiều vùng chính đang hoạt động?
6. **Focus:** `tabindex="-1"` trên đích khi phù hợp, nhưng không loại skip link khỏi thứ tự Tab?
7. **Hiển thị:** skip link có hiện rõ lúc focus, không bị `display: none` hoặc lớp phủ che?
8. **Sau kích hoạt:** vùng chính có hiện ra và Tab tiếp có đi theo trình tự hợp lý?
9. **Responsive:** ở điện thoại, khi zoom và với header sticky/fixed, đích có bị che không?
10. **Tải lỗi:** khi CSS hay JavaScript chưa tải, liên kết vẫn có đích và nội dung chính vẫn hữu ích?
11. **SPA:** khi route đổi hoặc nội dung được cập nhật, `id` của vùng chính có ổn định và focus có được quản lý hợp lý?
12. **Kiểm tra người dùng:** đã thử bàn phím, DevTools và khi có thể trình đọc màn hình trên các môi trường mục tiêu?

**Điểm cốt lõi:** skip link là một **đường dẫn thật đến nội dung chính**, không phải một hiệu ứng cuộn đẹp mắt. Thiết kế nó bằng HTML đơn giản, đích `main` rõ ràng, CSS có dấu focus dễ nhìn và quy trình thử nghiệm bao gồm cả **cuộn lẫn focus**. Khi đó người dùng có thể bỏ qua các khối điều hướng lặp lại mà vẫn tìm thấy nội dung, kể cả lúc tài nguyên tải chậm hoặc một phần giao diện gặp lỗi.
