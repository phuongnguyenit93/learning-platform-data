# Thiết kế landmark giúp người dùng di chuyển giữa các vùng trang

Một trang dài có thể có phần đầu, menu điều hướng, ô tìm kiếm, bài viết chính, nội dung liên quan và phần cuối. Người dùng nhìn màn hình thường nhận ra các vùng nhờ bố cục; nhưng người sử dụng **trình đọc màn hình** hoặc bàn phím có thể cần cách di chuyển trực tiếp đến đúng vùng, thay vì phải lần lượt duyệt tất cả liên kết và đoạn văn. Trong HTML, các **landmark** (vùng mốc ngữ nghĩa) giúp tạo ra bản đồ các vùng quan trọng của trang.

Bài học thuộc chương **Ngữ nghĩa trang** của học phần **WEB_HTML**. Mục tiêu là biết chọn phần tử cấu trúc và nhãn phù hợp để người dùng có thể tìm đến nội dung chính, điều hướng, tìm kiếm và phần thông tin bổ trợ. Thiết kế landmark là một phần của việc xây dựng HTML đúng ngữ nghĩa, dễ tiếp cận; cấu trúc đó nên có ích ngay khi trình duyệt mới phân tích tài liệu và khi CSS, JavaScript hoặc tài nguyên tải chậm hay gặp lỗi.

Sau bài học, bạn có thể:

- Phân biệt landmark với phần tử bố cục thuần túy và với tiêu đề `h1`–`h6`.
- Dùng `header`, `nav`, `main`, `aside`, `footer` và các landmark có tên đúng mục đích.
- Đặt **accessible name** để phân biệt nhiều landmark cùng loại mà không tạo danh sách mốc quá dài.
- Bổ sung liên kết **bỏ qua điều hướng** (*skip link*) cho người dùng bàn phím.
- Kiểm tra cây ngữ nghĩa, thứ tự nội dung và hành vi khi tài nguyên tải lỗi.

## 1. Landmark là gì?

**Landmark** là một vùng có vai trò ngữ nghĩa cụ thể, được trình duyệt cung cấp qua **accessibility tree** cho công nghệ hỗ trợ. Trình đọc màn hình có thể cung cấp danh sách hoặc lệnh nhảy giữa những landmark như *banner*, *navigation* và *main*. Nhờ vậy, người dùng có thể chuyển đến nội dung chính mà không cần nghe lại từng liên kết trong thanh menu.

Landmark có ba đặc điểm cần nhớ:

1. **Phản ánh vai trò của vùng**, không phản ánh màu nền, độ rộng hay vị trí trên màn hình. Ví dụ, một vùng có nền xanh chưa chắc là `navigation`.
2. **Thường xuất phát từ HTML ngữ nghĩa**: `<nav>` tự mang vai trò điều hướng; không cần viết thêm `role="navigation"` để nhắc lại.
3. **Không tự tạo thao tác bàn phím mới cho mọi người dùng**: phím tắt nhảy landmark thường là chức năng của trình đọc màn hình hoặc công nghệ hỗ trợ. Người chỉ dùng bàn phím vẫn hưởng lợi từ liên kết bỏ qua điều hướng và thứ tự focus hợp lý.

Nói cách khác, **cấu trúc DOM**, **accessibility tree** và **giao diện được vẽ** liên quan đến nhau nhưng không phải một thứ. CSS có thể dàn hai vùng thành hai cột; landmark mô tả chúng có vai trò gì. Nếu JavaScript thay đổi DOM, cây trợ năng cũng có thể thay đổi theo.

### Landmark không thay thế heading

Xét:

```html
<main>
  <h1>Hướng dẫn HTML</h1>
  <section>
    <h2>Liên kết</h2>
    <p>Phần tử a dùng cùng href để tạo liên kết.</p>
  </section>
  <section>
    <h2>Biểu mẫu</h2>
    <p>Form dùng để thu thập và gửi dữ liệu.</p>
  </section>
</main>
```

Ở đây, `main` xác định **vùng nội dung chính**. Các `h1` và `h2` tạo **hệ thống tiêu đề** để người đọc nhận biết các chủ đề bên trong. Hai `section` không được đặt tên truy cập riêng, nên không nhất thiết xuất hiện thành hai landmark `region`; điều đó có thể phù hợp vì các heading đã giúp điều hướng trong bài.

Landmark giúp nhảy giữa **vùng lớn của trang**; heading giúp di chuyển giữa **mục nội dung**. Một trang tốt thường cần cả hai.

## 2. Những phần tử và vai trò landmark thường dùng

| HTML | Vai trò landmark thường được ánh xạ | Nên dùng khi | Cần chú ý |
| --- | --- | --- | --- |
| `<header>` ở cấp trang | `banner` | Phần đầu chung: nhận diện website, tiêu đề chung | `header` bên trong `article`, `section`, `main` hoặc các vùng nội dung khác không mặc nhiên là `banner` |
| `<nav>` | `navigation` | Nhóm liên kết điều hướng quan trọng | Nếu có nhiều `nav` với mục đích khác nhau, cần tên phân biệt |
| `<main>` | `main` | Nội dung chính của trang | Thường chỉ có **một** `main` đang hiển thị/hoạt động |
| `<aside>` | `complementary` | Nội dung phụ trợ có liên hệ với nội dung chính | Không dùng chỉ vì cần cột bên phải |
| `<footer>` ở cấp trang | `contentinfo` | Thông tin cuối trang, liên hệ, chính sách | `footer` của một `article` không phải landmark `contentinfo` cấp trang |
| `<section aria-labelledby="...">` | `region` khi có tên truy cập | Vùng nội dung đủ quan trọng để nhảy đến trực tiếp | Không biến mọi `section` thành `region` |
| `<form aria-label="...">` | `form` khi có tên truy cập | Biểu mẫu cần định danh như một vùng riêng | Form không có tên có thể không được ánh xạ thành landmark `form` |
| `<form role="search">` | `search` | Vùng thực hiện tìm kiếm | Gắn vai trò `search` khi đúng là biểu mẫu tìm kiếm |

Bảng mô tả cách ánh xạ thông thường trong tài liệu HTML. **Ngữ cảnh lồng phần tử, thuộc tính ARIA và khả năng hỗ trợ của trình duyệt/công nghệ hỗ trợ** có thể ảnh hưởng đến cây trợ năng thực tế. Vì thế khi kiểm tra cần xem cả HTML lẫn accessibility tree.

Không phải mọi phần tử mang ngữ nghĩa đều là landmark: `<article>` biểu diễn một nội dung độc lập nhưng bản thân nó không phải một trong những landmark điều hướng chính; `<div>` và `<span>` thường là phần tử trung tính về ngữ nghĩa.

### Nhớ quy tắc về `header` và `footer`

```html
<body>
  <header>
    <p>Trang học HTML</p>
  </header>

  <main>
    <article>
      <header>
        <h1>Landmark là gì?</h1>
        <p>Tác giả: Nhóm biên soạn</p>
      </header>
      <p>Đây là nội dung bài viết.</p>
      <footer>
        <p>Cập nhật lần cuối: 01/12/2026</p>
      </footer>
    </article>
  </main>

  <footer>
    <p>© 2026 Trang học HTML.</p>
  </footer>
</body>
```

Hai phần tử `header` có ý nghĩa trong **hai phạm vi** khác nhau. `header` cấp trang thường mang vai trò `banner`; `header` của bài viết dùng để giới thiệu bài viết đó. Tương tự, `footer` cấp trang thường là `contentinfo`, còn `footer` trong `article` chứa thông tin kết thúc bài viết mà không tạo thêm `contentinfo` cấp trang.

Nếu gắn `role="banner"` thủ công vào mọi `header`, trang có thể sinh nhiều mốc *banner* sai mục đích. Hãy để HTML có ngữ nghĩa xác định vai trò theo ngữ cảnh.

## 3. Thiết kế sơ đồ landmark trước khi viết giao diện

Giả sử trang tài liệu có yêu cầu:

- Phần đầu hiển thị tên website.
- Điều hướng chính đến các chuyên mục.
- Một vùng tìm kiếm bài học.
- Bài viết chính chứa tiêu đề và nội dung.
- Danh sách bài liên quan.
- Phần cuối có thông tin bản quyền và một số liên kết phụ.

Có thể thiết kế sơ đồ vùng:

```text
Document
├── banner: phần đầu website
│   ├── tên website
│   ├── navigation "Chính"
│   └── search "Tìm bài học"
├── main: nội dung chính
│   └── article: bài viết
│       ├── h1
│       └── các mục h2
├── complementary: bài viết liên quan
└── contentinfo: phần cuối website
    └── navigation "Phụ"
```

Đây là **sơ đồ ngữ nghĩa**, không quy định vùng liên quan phải nằm bên trái hay bên phải. CSS có thể dàn `main` và `aside` thành hai cột trên màn hình rộng rồi xếp dọc ở màn hình nhỏ. Thứ tự trong HTML cần tiếp tục hợp lý khi CSS không tải.

### Mã HTML minh họa đầy đủ

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Landmark trong HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Tìm hiểu cách tổ chức landmark để điều hướng các vùng trang dễ tiếp cận.">
  <style>
    .skip-link {
      position: absolute;
      left: 0.5rem;
      top: -5rem;
      padding: 0.5rem;
      background: white;
      color: black;
      z-index: 100;
    }
    .skip-link:focus {
      top: 0.5rem;
    }
    .page-layout {
      display: grid;
      grid-template-columns: minmax(0, 3fr) minmax(12rem, 1fr);
      gap: 2rem;
    }
    @media (max-width: 48rem) {
      .page-layout {
        grid-template-columns: 1fr;
      }
    }
  </style>
</head>
<body>
  <a class="skip-link" href="#noi-dung">Đến nội dung chính</a>

  <header>
    <p><a href="/">WEB_HTML</a></p>

    <nav aria-label="Chính">
      <ul>
        <li><a href="/html">HTML</a></li>
        <li><a href="/css">CSS</a></li>
        <li><a href="/huong-dan">Hướng dẫn</a></li>
      </ul>
    </nav>

    <form role="search" action="/tim-kiem" method="get"
          aria-label="Tìm bài học">
      <label for="q">Tìm bài học</label>
      <input id="q" name="q" type="search" required>
      <button type="submit">Tìm</button>
    </form>
  </header>

  <div class="page-layout">
    <main id="noi-dung" tabindex="-1">
      <article>
        <h1>Thiết kế landmark trong HTML</h1>
        <p>Landmark giúp nhận diện các vùng quan trọng của trang.</p>

        <h2>Điều hướng</h2>
        <p>Phần tử nav nhóm những liên kết điều hướng quan trọng.</p>

        <h2>Nội dung chính</h2>
        <p>Phần tử main nhận diện nội dung chính của tài liệu.</p>
      </article>
    </main>

    <aside aria-labelledby="related-heading">
      <h2 id="related-heading">Bài viết liên quan</h2>
      <ul>
        <li><a href="/html/tieu-de">Sử dụng tiêu đề HTML</a></li>
        <li><a href="/html/bieu-mau">Biểu mẫu có nhãn</a></li>
      </ul>
    </aside>
  </div>

  <footer>
    <p>© 2026 WEB_HTML.</p>
    <nav aria-label="Phụ">
      <a href="/lien-he">Liên hệ</a>
      <a href="/chinh-sach">Chính sách</a>
    </nav>
  </footer>
</body>
</html>
```

Trong ví dụ:

1. Liên kết `href="#noi-dung"` đứng **trước menu** để người dùng bàn phím có thể bỏ qua phần điều hướng lặp lại.
2. `header` cấp trang tạo ngữ nghĩa *banner*; hai `nav` được đặt tên **“Chính”** và **“Phụ”** để phân biệt.
3. Biểu mẫu có `role="search"` thể hiện vùng tìm kiếm; `label` mô tả trường nhập và nút `submit` dùng hành vi form chuẩn.
4. `main` là vùng nội dung chính; `article` chứa bài viết và các heading diễn đạt cấu trúc bên trong.
5. `aside` chứa bài liên quan, có tiêu đề và tên truy cập được liên kết bằng `aria-labelledby`.
6. `footer` cấp trang tạo vai trò *contentinfo*.
7. CSS chỉ thay đổi **cách bố trí**. Nếu CSS lỗi, nội dung HTML và các landmark vẫn hiện theo thứ tự tài liệu; nếu JavaScript không chạy, liên kết và form vẫn có hành vi nền tảng khi các URL đích được máy chủ hỗ trợ.

Các địa chỉ dạng `/html`, `/tim-kiem` và `/lien-he` là đường dẫn minh họa. Trong ứng dụng thật cần triển khai trang đích và endpoint tìm kiếm. Trình duyệt không tự tạo kết quả tìm kiếm chỉ vì form có `role="search"`.

## 4. Đặt tên landmark để người dùng phân biệt

### 4.1. Một `nav` và nhiều `nav`

Nếu trang chỉ có một vùng điều hướng, thông thường có thể dùng:

```html
<nav>
  <ul>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/bai-hoc">Bài học</a></li>
  </ul>
</nav>
```

Vai trò *navigation* đã cho biết mục đích của vùng; không cần nhãn chung chung chỉ để thêm thuộc tính.

Khi có **nhiều vùng `nav` có mục đích khác nhau**, nên đặt tên:

```html
<nav aria-label="Chính">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<nav aria-label="Trong bài">
  <a href="#khai-niem">Khái niệm</a>
  <a href="#vi-du">Ví dụ</a>
</nav>
```

Tên cần **ngắn, mô tả mục đích và phân biệt được**. Một số trình đọc màn hình đã công bố vai trò *navigation*; nếu đặt `aria-label="Điều hướng chính"`, người dùng có thể nghe ý trùng lặp như “Điều hướng chính, navigation”. Tên “Chính”, “Trong bài”, “Phụ” thường đủ rõ trong ngữ cảnh.

Nếu hai vùng điều hướng thực sự có cùng mục đích và cùng bộ liên kết, việc dùng cùng tên có thể hợp lý. Nhưng nếu chúng dẫn đến những nơi khác nhau, hãy dùng tên khác nhau.

### 4.2. Dùng `aria-labelledby` khi vùng có tiêu đề nhìn thấy

Ví dụ một vùng hỗ trợ:

```html
<aside aria-labelledby="support-title">
  <h2 id="support-title">Hỗ trợ người học</h2>
  <p>Tìm trợ giúp về tài khoản và tiến độ học.</p>
  <a href="/ho-tro">Trung tâm hỗ trợ</a>
</aside>
```

`aria-labelledby` tham chiếu đến `id` của heading hiển thị, nên tên truy cập của vùng là **“Hỗ trợ người học”**. Cách này hạn chế việc phải duy trì hai chuỗi tên riêng như `aria-label` và heading. Khi đổi tiêu đề, tên truy cập cập nhật cùng nó.

Khác biệt:

| Cách đặt tên | Khi nào phù hợp | Điểm cần nhớ |
| --- | --- | --- |
| `aria-label="Chính"` | Vùng không có tiêu đề nhìn thấy nhưng cần phân biệt với vùng cùng loại | Tên được cung cấp trực tiếp trong thuộc tính |
| `aria-labelledby="related-title"` | Vùng có heading hoặc văn bản hiển thị làm tên phù hợp | `id` phải tồn tại và tham chiếu đúng phần tử |
| Không gắn tên | Một landmark duy nhất, vai trò đã rõ | Phù hợp khi không cần phân biệt nhiều mốc cùng loại |

Đừng đặt `aria-label` lên tất cả phần tử chỉ để “tăng accessibility”. Các phần tử không nhận tên theo cùng quy tắc và tên ARIA có thể ghi đè tên ngữ nghĩa hoặc làm cách đọc khó hiểu nếu dùng sai.

### 4.3. `section` có tên trở thành vùng `region`

```html
<section aria-labelledby="faq-title">
  <h2 id="faq-title">Câu hỏi thường gặp</h2>
  <p>Giải đáp những vấn đề được hỏi nhiều.</p>
</section>
```

Trong trường hợp này, `section` có tên truy cập nhờ `aria-labelledby` và thường được ánh xạ thành landmark `region`. Việc đặt tên có ích nếu đây là một **vùng độc lập đủ quan trọng để người dùng nhảy trực tiếp đến**.

Ngược lại, trang dài có 15 `section` tương ứng 15 mục con không nhất thiết cần 15 landmark `region`. Nếu mỗi mục có heading phù hợp, người dùng công nghệ hỗ trợ đã có thể duyệt theo heading. Tạo quá nhiều landmark khiến danh sách mốc kém hữu ích.

**Quy tắc thực hành:** chỉ nâng một nhóm nội dung thành vùng có tên khi người dùng thật sự cần nhận diện nó như một vùng độc lập.

## 5. Tránh những lỗi bố trí landmark phổ biến

### 5.1. Chỉ nên có một vùng nội dung chính đang hoạt động

Ví dụ không nên dùng trong một trang thông thường:

```html
<main>
  <h1>Trang chủ</h1>
</main>
<main>
  <h1>Tin tức</h1>
</main>
```

Hai vùng chính cùng tồn tại làm người dùng khó nhận biết nội dung chính cần nhảy đến. Thông thường nên có **một `main` đang hiển thị**; những vùng khác dùng `section`, `article` hoặc `aside` tùy mục đích. Trong ứng dụng có nhiều màn hình được giữ sẵn trong DOM, các vùng không hoạt động cần được quản lý trạng thái và khả năng tiếp cận cẩn thận, thay vì để nhiều `main` hoạt động đồng thời.

`main` cũng không nên bị đặt tùy tiện làm con của `article`, `aside`, `header`, `footer` hoặc `nav`. Hãy dùng nó ở vị trí phù hợp với vai trò nội dung chính toàn trang.

### 5.2. Không dùng `nav` để bọc mọi tập hợp liên kết

Ví dụ một đoạn văn có liên kết tham khảo:

```html
<p>
  Xem thêm
  <a href="/tai-lieu-html">tài liệu HTML</a>
  để tìm hiểu cách trình duyệt phân tích trang.
</p>
```

Đoạn văn này **không cần** `nav` chỉ vì chứa liên kết. `nav` dành cho những nhóm liên kết điều hướng quan trọng, như menu chính, danh mục nội dung hoặc điều hướng chân trang. Quá nhiều `nav` nhỏ có thể làm người dùng phải duyệt qua hàng loạt mốc giống nhau.

### 5.3. Không dùng `aside` chỉ để tạo cột bên phải

`aside` có ý nghĩa **nội dung bổ trợ**. Nếu một phần chứa nội dung cốt lõi của bài, đừng đẩy vào `aside` chỉ vì nó nằm bên phải trong thiết kế. Ngược lại, “Bài liên quan”, “Thông tin tác giả”, “Đọc thêm” có thể là nội dung bổ trợ phù hợp khi chúng thực sự liên hệ với nội dung chính.

Cách dàn cột thuộc CSS:

```css
.layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 18rem;
  gap: 1.5rem;
}
```

Tên phần tử HTML nên dựa trên **vai trò thông tin**, không dựa trên kích thước hay vị trí vùng.

### 5.4. Không dùng ARIA để thay thế phần tử HTML phù hợp

Đoạn sau có thể tạo mốc *navigation* nếu công nghệ hỗ trợ xử lý vai trò ARIA:

```html
<div role="navigation" aria-label="Chính">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</div>
```

Nhưng nếu không có ràng buộc đặc biệt, viết trực tiếp sẽ rõ hơn:

```html
<nav aria-label="Chính">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>
```

Tương tự, `<main role="main">` và `<nav role="navigation">` thường là khai báo trùng lặp. Ưu tiên HTML có ngữ nghĩa sẵn có; chỉ dùng vai trò ARIA khi thực sự cần bổ sung hoặc giải quyết trường hợp không có phần tử HTML tương ứng.

### 5.5. Không dùng landmark để sửa thứ tự nội dung sai

Giả sử mã HTML đặt phần nội dung liên quan **trước** bài chính chỉ vì muốn nó xuất hiện bên trái. Trên giao diện CSS, hai vùng có thể trông hợp lý, nhưng khi CSS tắt hoặc công nghệ hỗ trợ duyệt DOM tuần tự, người dùng vẫn gặp phần phụ trước phần chính.

Hãy sắp xếp **thứ tự nguồn hợp lý**: phần điều hướng cần thiết, nội dung chính, phần bổ trợ rồi phần cuối; dùng CSS để đổi bố cục hiển thị khi phù hợp. Landmark không tự sắp lại thứ tự đọc hoặc thứ tự focus.

## 6. Skip link: đường tắt cho người chỉ dùng bàn phím

Trình đọc màn hình thường có cách nhảy giữa landmark, nhưng người dùng chỉ điều khiển bằng **Tab** có thể phải đi qua nhiều mục menu ở đầu mọi trang. Một liên kết bỏ qua điều hướng giúp họ chuyển thẳng đến nội dung chính.

### 6.1. Cách viết

```html
<body>
  <a href="#main-content" class="skip-link">
    Đến nội dung chính
  </a>

  <header>
    <nav aria-label="Chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main id="main-content" tabindex="-1">
    <h1>Bắt đầu học HTML</h1>
    <p>Nội dung đầu tiên của trang.</p>
  </main>
</body>
```

- `href="#main-content"` hướng đến phần tử có `id="main-content"`.
- Liên kết đặt **sớm trong `body`**, trước cụm menu, để dễ tiếp cận bằng Tab.
- `tabindex="-1"` cho phép phần tử `main` được nhận focus bằng chương trình hoặc cơ chế điều hướng fragment trong các tình huống hỗ trợ, nhưng **không thêm `main` vào chuỗi Tab thông thường**.
- Hành vi chuyển vị trí cuộn và focus khi kích hoạt fragment có thể khác nhau giữa trình duyệt; cần kiểm tra trên các trình duyệt mục tiêu.

### 6.2. Hiện skip link khi focus

```css
.skip-link {
  position: absolute;
  left: 0.5rem;
  top: -5rem;
  padding: 0.75rem 1rem;
  background: white;
  color: black;
  z-index: 1000;
}

.skip-link:focus {
  top: 0.5rem;
}
```

Liên kết này thường nằm ngoài màn hình ở trạng thái chưa focus và **xuất hiện khi người dùng nhấn Tab đến nó**. Tránh `display: none` hoặc `visibility: hidden` cho trạng thái mặc định vì phần tử có thể không nhận focus qua Tab. Cũng đừng xóa viền focus nếu không cung cấp dấu hiệu focus khác đủ rõ.

Skip link chỉ hữu ích khi **đích tồn tại**, nhãn mô tả đúng và người dùng có thể nhận thấy nơi mình được đưa đến.

## 7. Landmark và khả năng chịu lỗi khi tải trang

Cấu trúc ngữ nghĩa nên tồn tại trong HTML ngay từ đầu, đặc biệt với các vùng cốt lõi:

```html
<main id="content">
  <h1>Tra cứu bài học</h1>
  <p>Bạn có thể xem danh sách bài học hoặc gửi yêu cầu tìm kiếm.</p>

  <form role="search" action="/tim" method="get">
    <label for="query">Từ khóa</label>
    <input id="query" name="q" type="search">
    <button type="submit">Tìm kiếm</button>
  </form>

  <p><a href="/tat-ca-bai-hoc">Xem tất cả bài học</a></p>
</main>
```

Ở ví dụ này:

- `main`, `h1` và liên kết tồn tại ngay trong HTML, không phụ thuộc script để tạo ý nghĩa cơ bản.
- `form` có hành vi gửi chuẩn nếu máy chủ có endpoint `/tim` xử lý `GET`; vai trò `search` không tự tạo kết quả.
- `label`, `input` và `button` hỗ trợ hành vi nhập liệu bằng bàn phím và công nghệ hỗ trợ.
- Nếu mạng chậm, CSS lỗi hoặc JavaScript không hoạt động, người dùng vẫn nhìn được tiêu đề, văn bản và liên kết.

**Không nhầm “DOM có landmark” với “tính năng đã tải xong”.** Phần tử `<form>` hoặc `<img>` có thể xuất hiện trong DOM trước khi script xử lý hoặc ảnh được tải. Landmark phản ánh cấu trúc vùng, còn trạng thái tài nguyên/tính năng cần kiểm tra riêng.

### Khi nội dung chính được tạo sau bằng JavaScript

Nếu ứng dụng chỉ có:

```html
<div id="app"></div>
<script src="/app.js" defer></script>
```

thì trước khi script chạy, HTML chưa có cấu trúc nội dung chính đáng kể. Với những trang cần khả dụng khi tải chậm, có thể đưa `main`, heading, thông tin nền tảng và các liên kết cần thiết vào HTML ban đầu, rồi để script tăng cường nội dung hoặc tương tác. Nếu ứng dụng yêu cầu cập nhật nội dung chính động, cần kiểm tra **landmark hiện tại trong DOM**, thứ tự focus và thông báo trạng thái sau mỗi thay đổi.

## 8. Kiểm tra landmark bằng trình duyệt và công nghệ hỗ trợ

### 8.1. Kiểm tra cấu trúc nguồn và DOM

1. Mở **View Page Source** để xem các phần tử `header`, `nav`, `main`, `aside` và `footer` có trong HTML ban đầu không.
2. Mở **DevTools → Elements** để xem cây DOM sau khi trình duyệt phân tích và script cập nhật. Kiểm tra `main` đúng vị trí, `id` không trùng và `aria-labelledby` tham chiếu phần tử có thật.
3. Dùng **Accessibility inspector/tree** trong DevTools (tên tab tùy trình duyệt) để xem các vai trò *banner*, *navigation*, *main*, *complementary*, *contentinfo*, *search* hoặc *region* có hiển thị như mong đợi không.
4. Nếu có nhiều mốc cùng loại, so sánh **tên truy cập** của chúng. Ví dụ, hai vùng `nav` “Chính” và “Phụ” cần phân biệt được.
5. Kiểm tra `header`/`footer` bên trong `article` để tránh hiểu nhầm chúng là banner/contentinfo cấp trang.

### 8.2. Thử bằng bàn phím

- Tải lại trang và nhấn **Tab**: skip link có xuất hiện khi focus không?
- Nhấn **Enter** trên skip link: trang có chuyển đến vùng nội dung chính không?
- Tiếp tục dùng Tab: focus có di chuyển hợp lý đến liên kết, biểu mẫu và các điều khiển tiếp theo không?
- Kiểm tra **Shift+Tab** để quay ngược; xem có thành phần nào không thể tiếp cận hoặc dấu focus bị ẩn không.

Các thao tác này đánh giá **điều hướng bàn phím**. Chúng không tự chứng minh trình đọc màn hình thấy đúng landmark; cần kiểm tra thêm ở tầng trợ năng.

### 8.3. Thử bằng trình đọc màn hình

Nếu có thể, sử dụng trình đọc màn hình trên hệ điều hành mục tiêu để:

1. Mở danh sách landmark hoặc dùng lệnh di chuyển landmark mà phần mềm hỗ trợ.
2. Xác nhận những vùng chính xuất hiện với vai trò và tên có ý nghĩa.
3. Nhảy đến `main` và đọc tiêu đề `h1` đầu tiên.
4. Nhảy giữa các vùng `navigation` và xác nhận tên phân biệt đúng.
5. Thử duyệt heading bên trong `main`; đối chiếu việc điều hướng theo heading với theo landmark.

Không phải tất cả tổ hợp trình duyệt và trình đọc màn hình đều dùng cùng phím tắt hoặc hiển thị tên theo cùng cách. Vì vậy, nên đánh giá với tổ hợp công nghệ thực sự được người dùng của sản phẩm sử dụng.

### 8.4. Công cụ tự động giúp gì?

Công cụ kiểm tra HTML và accessibility có thể phát hiện nhiều lỗi thường gặp như thiếu `main`, nhãn ARIA trỏ sai `id` hoặc landmark trùng tên không hợp lý. Tuy nhiên, chúng không thể tự hiểu hoàn toàn ý định nội dung. Một `aside` được đánh dấu đúng vẫn có thể chứa nội dung không liên quan; một `nav` có tên hợp lệ vẫn có thể có nhãn mơ hồ.

Kết hợp **đọc yêu cầu**, **xem DOM**, **kiểm tra trợ năng** và **thử thao tác thật**.

## 9. Những lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| Trình đọc màn hình không tìm thấy nội dung chính | Chỉ có `div class="main"` | Dùng `main` đúng vị trí |
| Danh sách landmark có nhiều “navigation” giống nhau | Nhiều `nav` không được đặt tên phân biệt | Đặt tên “Chính”, “Trong bài”, “Phụ” theo mục đích |
| Danh sách landmark quá dài | Biến mọi `section` thành `region` hoặc dùng quá nhiều `nav` | Giữ landmark cho vùng quan trọng, dùng heading cho mục nội dung |
| Có nhiều “banner” | Gắn thủ công `role="banner"` vào `header` của từng bài viết | Dùng `header` đúng phạm vi, bỏ vai trò trùng hoặc sai |
| Người dùng Tab phải đi qua nhiều menu | Thiếu skip link hoặc đặt sau menu | Đặt liên kết bỏ qua điều hướng trước phần lặp lại |
| Skip link không thể dùng | Đích `id` không tồn tại hoặc liên kết không nhận focus | Sửa `href`/`id`, kiểm tra CSS và bàn phím |
| Bố cục đẹp nhưng thứ tự đọc lộn xộn | Thứ tự DOM khác thứ tự ý nghĩa | Sắp xếp HTML theo trình tự hợp lý rồi bố trí bằng CSS |
| Form tìm kiếm có landmark nhưng gửi không hoạt động | Chưa cấu hình `action` hoặc endpoint | Triển khai đường dẫn xử lý và kiểm tra dữ liệu; `role="search"` chỉ định vai trò |
| Heading có vẻ đúng nhưng không tìm được vùng | Chỉ dùng CSS làm chữ to, thiếu heading hoặc landmark | Dùng `h1`–`h6` và phần tử landmark phù hợp |
| Vùng phụ xuất hiện như nội dung chính | Đặt `main` hoặc `role="main"` sai mục đích | Dùng `aside`, `section` hoặc `article` đúng ngữ cảnh |

## 10. Luyện tập

### Bài 1: Phân tích cấu trúc trang

Cho HTML:

```html
<header>
  <h1>Thư viện bài học</h1>
  <nav>
    <a href="/">Trang chủ</a>
    <a href="/khoa-hoc">Khóa học</a>
  </nav>
</header>

<div class="content">
  <h2>Giới thiệu HTML</h2>
  <p>HTML tạo cấu trúc cho tài liệu web.</p>
</div>

<footer>
  <a href="/lien-he">Liên hệ</a>
</footer>
```

Hãy trả lời:

1. Những landmark nào có thể được suy ra từ `header`, `nav` và `footer` ở phạm vi trang?
2. Vì sao `div class="content"` chưa giúp người dùng nhảy đến vùng nội dung chính bằng landmark?
3. Sửa cấu trúc thế nào để có một `main` và giữ hệ thống heading rõ ràng?

### Bài 2: Đặt tên hai vùng điều hướng

Trang có menu chuyên mục ở đầu trang và menu chính sách ở cuối trang. Viết **hai phần tử `nav`** với tên truy cập khác nhau. Mỗi vùng có ít nhất hai liên kết thật với `href` minh họa. Tránh thêm `role="navigation"` trùng lặp.

### Bài 3: Thêm skip link

Một trang có `main id="noi-dung"` và một menu rất dài trong `header`. Viết liên kết giúp người dùng bàn phím đến nội dung chính. Đặt liên kết ở vị trí hợp lý và thêm CSS để nó xuất hiện khi nhận focus. Giải thích ý nghĩa của `tabindex="-1"` trên `main` nếu bạn dùng thuộc tính này.

### Bài 4: Landmark hay heading?

Một bài viết dài có 12 mục `h2`. Người phát triển định đặt `aria-label` cho cả 12 `section` để tạo 12 landmark `region`. Bạn có cần làm như vậy không? Nêu nguyên tắc quyết định vùng nào đáng tạo landmark.

### Bài 5: Phát hiện cách dùng sai

Cho mã:

```html
<body>
  <header role="banner">
    <nav><a href="/">Trang chủ</a></nav>
  </header>

  <main><h1>Bài viết</h1></main>

  <aside role="main">
    <h2>Bài liên quan</h2>
  </aside>

  <footer role="contentinfo">
    <nav><a href="/chinh-sach">Chính sách</a></nav>
  </footer>
</body>
```

Hãy phát hiện ít nhất hai vấn đề và đề xuất cách sửa.

### Đối chiếu đáp án

**Bài 1:** `header` cấp trang thường ánh xạ thành *banner*; `nav` thành *navigation*; `footer` cấp trang thành *contentinfo*. `div` trung tính về ngữ nghĩa và lớp CSS không tự tạo landmark. Có thể thay nó bằng `<main><h1>Giới thiệu HTML</h1><p>...</p></main>`; đồng thời giữ tên website ở `header` bằng phần tử phù hợp như `p` hoặc liên kết thương hiệu để `h1` của trang thể hiện nội dung chính.

**Bài 2:** Ví dụ:

```html
<nav aria-label="Chính">
  <a href="/khoa-hoc">Khóa học</a>
  <a href="/bai-viet">Bài viết</a>
</nav>

<nav aria-label="Phụ">
  <a href="/chinh-sach">Chính sách</a>
  <a href="/lien-he">Liên hệ</a>
</nav>
```

**Bài 3:** Đặt `<a class="skip-link" href="#noi-dung">Đến nội dung chính</a>` trước `header`; trong CSS đặt liên kết ngoài màn hình và đưa nó vào vùng nhìn khi `:focus`. `tabindex="-1"` giúp `main` có thể nhận focus mà không trở thành một điểm Tab thông thường. Cần kiểm tra hành vi thực tế khi kích hoạt liên kết.

**Bài 4:** **Không cần** mặc định biến 12 mục thành 12 landmark. Các heading `h2` đã cho phép di chuyển giữa mục. Chỉ tạo `region` có tên nếu một mục là vùng độc lập đủ quan trọng, người dùng cần nhảy đến như một mốc lớn của trang.

**Bài 5:** `aside role="main"` sai vì ghi đè ngữ nghĩa bổ trợ thành vùng chính thứ hai; bỏ `role="main"` để giữ `aside` là *complementary*. Hai `nav` mang mục đích khác nhau nhưng chưa có tên; nên đặt `aria-label="Chính"` và `aria-label="Phụ"`. `role="banner"` trên `header` cấp trang và `role="contentinfo"` trên `footer` cấp trang là khai báo thừa, thường nên bỏ vì HTML đã có ngữ nghĩa tương ứng.

## 11. Checklist khi hoàn thiện trang

Trước khi bàn giao một trang, hãy kiểm tra lần lượt:

1. **Vùng chính:** Có một `main` hiện diện đúng mục đích và chứa nội dung chủ yếu không?
2. **Phần đầu/cuối:** `header`/`footer` cấp trang và của từng `article` được đặt đúng phạm vi chưa?
3. **Điều hướng:** `nav` chỉ bao quanh các cụm liên kết điều hướng quan trọng không?
4. **Tên truy cập:** Những landmark cùng vai trò nhưng khác mục đích có tên phân biệt dễ hiểu không?
5. **Vùng bổ trợ:** `aside` chứa thông tin liên quan thực sự, không chỉ phục vụ dàn cột?
6. **Region/form/search:** Có dùng tên truy cập cho những vùng cần phân biệt mà không tạo quá nhiều landmark không?
7. **Heading:** `h1`–`h6` có diễn đạt hệ thống nội dung, bổ sung cho landmark không?
8. **Bàn phím:** Skip link có hiện rõ khi focus, có đích chính xác và không gây mất vị trí focus không?
9. **DOM và trợ năng:** Vai trò, tên landmark và thứ tự đọc có đúng trong DevTools và công nghệ hỗ trợ không?
10. **Tải lỗi:** Với CSS hoặc JavaScript chưa sẵn sàng, HTML vẫn có tiêu đề, nội dung nền tảng, liên kết và biểu mẫu có thể sử dụng khi máy chủ hỗ trợ không?

Landmark có ích nhất khi nó tạo **bản đồ ngắn gọn và đáng tin cậy về các vùng quan trọng**. Dùng phần tử HTML đúng vai trò, đặt tên khi cần phân biệt và kết hợp với heading, skip link cùng thứ tự nội dung hợp lý. Cách thiết kế này giúp người dùng tìm đúng vùng nhanh hơn và giữ cấu trúc trang rõ ràng ngay cả khi tài nguyên tải chậm hoặc xảy ra lỗi.
