# Landmark, tiêu đề và tên truy cập hỗ trợ điều hướng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ba lớp hỗ trợ định hướng trên trang HTML: **landmark** (vùng chức năng), **heading** (tiêu đề và cấp nội dung), **accessible name** (tên được công nghệ hỗ trợ sử dụng).
- Chọn đúng `header`, `nav`, `main`, `aside`, `footer`, `section` và `form` theo ngữ nghĩa; biết khi nào phần tử được nhận diện như một landmark.
- Tổ chức hệ thống `h1`–`h6` theo cấu trúc nội dung, độc lập với kích thước chữ CSS, không kỳ vọng trình duyệt tự tính cấp tiêu đề từ phần tử `section`.
- Đặt tên phân biệt cho nhiều vùng cùng loại bằng `aria-label` hoặc `aria-labelledby` mà không tạo quá nhiều landmark gây nhiễu.
- Viết liên kết, nút và ô nhập có **tên truy cập rõ ràng**, ưu tiên văn bản nhìn thấy được và hiểu vai trò của `label`, `alt`, `aria-labelledby`, `aria-label`, `aria-describedby`.
- Xây dựng **liên kết bỏ qua điều hướng** (*skip link*) để người dùng bàn phím có thể đến nhanh nội dung chính.
- Dùng cấu trúc HTML gốc để trang vẫn điều hướng được khi CSS, JavaScript hoặc một tài nguyên tải chậm/gặp lỗi.
- Kiểm tra trang bằng thứ tự Tab, trình đọc màn hình, DevTools và các tình huống mất CSS/JavaScript; biết giới hạn của kiểm tra tự động.

## 1. Người dùng cần một “bản đồ” để tìm đúng nội dung

Một trang chi tiết phòng cho thuê có thể bao gồm logo, thanh điều hướng, ô tìm kiếm, đường dẫn phân cấp, thông tin giá, điều khoản, biểu mẫu liên hệ và phần chân trang. Người nhìn màn hình có thể nhận biết những vùng này nhờ vị trí, kích thước chữ, khoảng trắng hoặc màu sắc.

Nhưng không phải ai cũng đọc trang theo cách đó:

- Người dùng **trình đọc màn hình** có thể mở danh sách landmark hoặc heading để di chuyển nhanh, thay vì nghe mọi đoạn từ đầu.
- Người dùng **bàn phím** cần đi qua các liên kết và điều khiển bằng Tab; họ hưởng lợi từ một liên kết “Bỏ qua điều hướng, đến nội dung chính”.
- Người dùng **phóng to trang** chỉ thấy một phần giao diện; tiêu đề và tên vùng giúp họ giữ ngữ cảnh.
- Người dùng **điều khiển bằng giọng nói** hoặc công cụ hỗ trợ khác cần tên nút/liên kết khớp với ý nghĩa thao tác.
- Người dùng trên **mạng chậm** vẫn cần đọc và điều hướng từ HTML ban đầu khi script hoặc CSS chưa sẵn sàng.

Ví dụ trang có nội dung:

```text
┌─────────────────────────────────────────────────────────┐
│ Đầu trang: tên dịch vụ                                  │
│ Điều hướng chính: Tìm phòng | Hướng dẫn | Liên hệ        │
├─────────────────────────────────────────────────────────┤
│ Nội dung chính                                          │
│   H1: Phòng P201 — Thông tin thuê                       │
│   Điều hướng trong trang: Chi phí | Điều kiện | Liên hệ  │
│   H2: Chi phí                                           │
│   H2: Điều kiện thuê                                    │
│   H2: Liên hệ xem phòng                                 │
├─────────────────────────────────────────────────────────┤
│ Thông tin bổ sung: Hỗ trợ khách thuê                     │
├─────────────────────────────────────────────────────────┤
│ Chân trang: chính sách, thông tin doanh nghiệp           │
└─────────────────────────────────────────────────────────┘
```

Một trang có thể **trông đúng như sơ đồ** bằng nhiều `div`, nhưng nếu HTML không có cấu trúc phù hợp, người dùng công nghệ hỗ trợ có thể không tìm được “nội dung chính”, “điều hướng” hoặc danh sách các tiêu đề. Vì vậy:

> **HTML ngữ nghĩa là bản đồ của tài liệu. CSS giúp bản đồ dễ nhìn; JavaScript có thể thêm hành vi, nhưng không nên là điều kiện để biết đâu là nội dung chính hoặc điều khiển nào làm gì.**

## 2. Ba cơ chế hỗ trợ điều hướng: không thể thay thế lẫn nhau

| Cơ chế | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Landmark** | “Tôi đang ở vùng chức năng nào?” | Điều hướng chính, nội dung chính, tìm kiếm, thông tin bổ sung, chân trang. |
| **Heading** | “Mục nội dung nào đang bắt đầu, nằm dưới mục nào?” | `h1` “Phòng P201”, `h2` “Chi phí”, `h3` “Tiền cọc”. |
| **Accessible name** | “Vùng/điều khiển này tên là gì?” | `nav aria-label="Chính"`, nút “Gửi yêu cầu xem phòng”, ô “Email liên hệ”. |

Ba lớp tương tác với nhau nhưng có nhiệm vụ riêng:

- Một `nav` có thể là landmark **navigation**, song tên cụ thể như “Chính” giúp phân biệt nó với `nav` “Trong trang”.
- Một `h2` có thể là tiêu đề của vùng `section`, nhưng **chỉ viết `h2` không tự khiến mọi `section` trở thành một landmark có tên**.
- Một nút có accessible name “Tìm phòng” vẫn không thay thế được việc nhóm các liên kết điều hướng trong `nav`.
- Một `main` giúp xác định nội dung chính nhưng **không tự tạo hệ thống tiêu đề** bên trong.

Người dùng trình đọc màn hình có thể chọn di chuyển theo landmark, heading hoặc điều khiển. Hãy xây dựng cả ba theo ngữ nghĩa, không chỉ tối ưu cho một danh sách kiểm tra.

### HTML, DOM và accessibility tree

Mô hình khái niệm:

```text
Mã nguồn HTML
      │
      ▼
Trình duyệt phân tích → DOM
      │                    │
      │                    └─ CSS / trạng thái hiển thị
      ▼
Ngữ nghĩa phần tử + tên/thuộc tính tiếp cận
      │
      ▼
Accessibility tree (mô hình cung cấp cho API trợ năng)
      │
      ▼
Trình đọc màn hình và công nghệ hỗ trợ khác
```

Công nghệ hỗ trợ không chỉ nhìn các thẻ dưới dạng chuỗi ký tự; trình duyệt diễn giải **vai trò**, **tên**, **trạng thái** và **quan hệ**. Cách diễn giải và lệnh điều hướng cụ thể thay đổi giữa trình duyệt và phần mềm hỗ trợ.

**Đừng đồng nhất “có trong DOM” với “dễ tiếp cận”.** Một nội dung bị `hidden`, `display: none` hoặc đánh dấu ARIA không phù hợp có thể không xuất hiện trong cây tiếp cận theo cách người dùng mong đợi.

## 3. Landmark là gì?

**Landmark** là vùng chức năng quan trọng của trang, cho phép người dùng nhảy nhanh giữa các phần lớn. Các vai trò landmark thường gặp gồm **banner, navigation, main, complementary, contentinfo, search, form, region**.

HTML có những phần tử mang ngữ nghĩa phù hợp sẵn. Khi có thể, ưu tiên phần tử HTML gốc thay vì dựng `div` rồi thêm `role`.

| Vai trò landmark | HTML thường dùng | Mục đích |
| --- | --- | --- |
| **banner** | `header` ở ngữ cảnh trang phù hợp | Phần đầu cấp trang: nhận diện và điều hướng chung. |
| **navigation** | `nav` | Nhóm liên kết điều hướng quan trọng. |
| **main** | `main` | Nội dung chính của trang, không lặp lại trên mọi trang. |
| **complementary** | `aside` ở ngữ cảnh phù hợp | Thông tin bổ trợ liên quan nhưng không phải nội dung chính. |
| **contentinfo** | `footer` ở ngữ cảnh trang phù hợp | Thông tin cuối trang, đơn vị vận hành, chính sách hoặc liên hệ chung. |
| **search** | Ví dụ `form role="search"` | Chức năng tìm kiếm của website. |
| **form** | `form` **có tên truy cập**, khi được ánh xạ như một vùng form | Nhóm form có mục đích riêng, ví dụ “Đăng ký xem phòng”. |
| **region** | `section` **có tên truy cập** | Một vùng nội dung đáng để điều hướng tới như một landmark. |

**Cảnh báo về ngữ cảnh:** không phải mọi `header` đều là landmark **banner**, và không phải mọi `footer` đều là **contentinfo**. Ví dụ `header` hoặc `footer` bên trong `article` là phần đầu/cuối của **bài viết đó**, không phải đầu/cuối của toàn trang.

Cũng không phải mọi `section` là một landmark `region`: một `section` không có tên truy cập thường **không** được đưa vào danh sách region như một landmark có tên.

### Bắt đầu từ khung trang đơn giản

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P201 — Chi tiết thuê phòng</title>
  </head>
  <body>
    <header>
      <p>Ứng dụng tìm phòng</p>
      <nav aria-label="Chính">
        <a href="/tim-phong">Tìm phòng</a>
        <a href="/huong-dan">Hướng dẫn</a>
        <a href="/lien-he">Liên hệ</a>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <h1>Phòng P201 — Chi tiết thuê phòng</h1>
      <h2>Chi phí thuê</h2>
      <p>Giá thuê minh họa: 5.000.000 đồng/tháng.</p>
    </main>

    <aside aria-labelledby="tieu-de-ho-tro">
      <h2 id="tieu-de-ho-tro">Hỗ trợ khách thuê</h2>
      <p>Những lưu ý cần xác nhận trước khi đặt cọc.</p>
    </aside>

    <footer>
      <p>Thông tin và chính sách của website.</p>
    </footer>
  </body>
</html>
```

Trong cấu trúc ở trên:

- `header` cấp trang biểu thị phần đầu, có thể được ánh xạ như **banner** trong ngữ cảnh phù hợp.
- `nav` tạo vùng **navigation** với tên truy cập “Chính”.
- `main` đánh dấu nội dung quan trọng nhất, người dùng có thể nhảy đến bằng lệnh điều hướng landmark.
- `aside` biểu thị vùng thông tin phụ, có tên từ heading qua `aria-labelledby`.
- `footer` cấp trang biểu thị **contentinfo** trong ngữ cảnh phù hợp.

Các URL `/tim-phong`, `/huong-dan`, `/lien-he` là minh họa; khi triển khai thực tế phải dẫn tới trang có nội dung thật, không dựa vào `href="#"` hoặc mã JavaScript chưa được tải.

### Vì sao chỉ nên có một vùng main chủ đạo?

Với một trang thông thường, giữ **một `main` đang được hiển thị** đại diện cho nội dung chính. Có nhiều vùng `main` đồng thời có thể khiến người dùng khó phân biệt đâu là nội dung chủ đạo.

```html
<!-- Không nên trong một trang có hai vùng main hiện cùng lúc -->
<main>
  <h1>Chi tiết phòng</h1>
</main>
<main>
  <h1>Thông tin khác</h1>
</main>
```

Tách “Thông tin khác” thành `section` hoặc `aside` đúng mục đích. Trong một ứng dụng có các màn hình chuyển đổi, nếu dùng nhiều vùng main trong DOM, cần quản lý để chỉ có vùng main phù hợp đang hiện và có ý nghĩa đối với người dùng tại một thời điểm.

### Header/footer bên trong bài viết

```html
<article aria-labelledby="tieu-de-bai">
  <header>
    <h2 id="tieu-de-bai">Hướng dẫn xem phòng an toàn</h2>
    <p>Cập nhật: 10/12/2026</p>
  </header>

  <p>Nội dung bài viết...</p>

  <footer>
    <p>Biên tập bởi nhóm nội dung.</p>
  </footer>
</article>
```

`header`/`footer` ở đây gắn với **article**, không phải hai landmark banner/contentinfo mới của trang. `article` có ngữ nghĩa của một đơn vị nội dung độc lập, nhưng **không phải một trong các vai trò landmark cốt lõi kể trên**. Người dùng vẫn có thể điều hướng theo tiêu đề, tùy trình đọc màn hình và chế độ đọc bài viết.

## 4. Khi trang có nhiều vùng `nav`: bắt buộc dễ phân biệt

Một website thực tế thường có nhiều nhóm liên kết:

1. Điều hướng chung: **Tìm phòng, Hướng dẫn, Liên hệ**.
2. Đường dẫn phân cấp: **Trang chủ → Phòng cho thuê → Phòng P201**.
3. Mục lục trong trang: **Chi phí, Điều kiện, Đăng ký xem phòng**.
4. Liên kết cuối trang: **Chính sách, Quy định, Trợ giúp**.

Tất cả có thể là `nav`, nhưng nếu không có tên riêng, danh sách landmark có thể chỉ hiển thị nhiều mục giống nhau “navigation”. Người dùng sẽ phải thử từng mục.

### Đặt tên bằng `aria-label`

```html
<nav aria-label="Chính">
  <ul>
    <li><a href="/tim-phong">Tìm phòng</a></li>
    <li><a href="/huong-dan">Hướng dẫn</a></li>
  </ul>
</nav>

<nav aria-label="Đường dẫn">
  <ol>
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/phong">Phòng cho thuê</a></li>
    <li><span aria-current="page">Phòng P201</span></li>
  </ol>
</nav>
```

- `aria-label="Chính"` đặt tên truy cập cho vùng navigation thứ nhất.
- `aria-label="Đường dẫn"` phân biệt vùng breadcrumb.
- `aria-current="page"` cho biết phần tử đại diện trang hiện tại trong tập điều hướng.
- `ol` phù hợp khi các bước trong đường dẫn có thứ tự.
- Vùng điều hướng **cần liên kết có đích thật**; `nav` không làm một URL giả tự hoạt động.

Không nhất thiết ghi “Điều hướng chính” vào `aria-label`, vì nhiều trình đọc màn hình sẽ tự thông báo thêm vai trò “navigation”. Tên ngắn như “Chính”, “Đường dẫn” hoặc “Trong trang” thường đủ; điều quan trọng là **các vùng cùng loại có thể phân biệt được**.

### Đặt tên bằng heading nhìn thấy: `aria-labelledby`

```html
<nav aria-labelledby="muc-luc">
  <h2 id="muc-luc">Trong trang</h2>
  <ul>
    <li><a href="#chi-phi">Chi phí</a></li>
    <li><a href="#dieu-kien">Điều kiện thuê</a></li>
    <li><a href="#lien-he">Đăng ký xem phòng</a></li>
  </ul>
</nav>
```

Ở đây, heading **“Trong trang”** vừa là tiêu đề hiển thị vừa cung cấp tên cho `nav`. Đây là một lựa chọn tốt khi người nhìn màn hình cũng cần thấy tên vùng.

**Đừng đặt cùng lúc `aria-label="Menu"` và `aria-labelledby="muc-luc"` nếu không có lý do rõ ràng.** Khi cả hai hiện diện, thuật toán tính tên có thứ tự ưu tiên; tên từ `aria-labelledby` thường được ưu tiên. Nhiều tên trùng/lệch làm mã khó bảo trì và dễ gây bất nhất.

### Nếu hai nhóm liên kết giống nhau thì sao?

Nếu có điều hướng chính ở đầu và cuối trang với **cùng mục đích và cùng tập liên kết**, đôi khi cùng tên truy cập có thể hợp lý. Nhưng nếu chúng phục vụ **mục đích khác nhau**, hãy đặt tên riêng. Mục tiêu không phải buộc mọi `nav` có tên khác vì hình thức, mà là giúp người dùng **chọn đúng vùng**.

Nếu một nhóm liên kết chỉ có vài liên kết nhỏ trong một đoạn văn, không nhất thiết phải bao tất cả trong `nav`. Dùng `nav` cho các nhóm điều hướng quan trọng của trang.

## 5. `section` không tự thành landmark chỉ vì có heading

Ví dụ:

```html
<section>
  <h2>Chi phí</h2>
  <p>Giá thuê và tiền cọc...</p>
</section>
```

Phần tử trên có một **heading** giúp điều hướng theo tiêu đề. Nhưng vì `section` chưa được gán **tên truy cập**, nó thường **không** được hiển thị như một landmark `region`.

Nếu đây là khu vực đủ quan trọng để người dùng nhảy tới bằng danh sách landmark, bạn có thể đặt tên rõ:

```html
<section aria-labelledby="tieu-de-chi-phi">
  <h2 id="tieu-de-chi-phi">Chi phí thuê phòng</h2>
  <p>Giá thuê: 5.000.000 đồng/tháng.</p>
  <p>Tiền cọc: 5.000.000 đồng.</p>
</section>
```

`aria-labelledby` tham chiếu tới **ID của heading hiển thị**, tạo tên truy cập cho `section`. Khi phù hợp, vùng có thể được cung cấp như landmark **region**.

### Không biến mọi section thành region

Nếu trang có 30 mục nhỏ và bạn thêm `aria-labelledby` vào cả 30 `section`, người dùng có thể phải duyệt một danh sách landmark dài, đầy các vùng ít quan trọng.

Quy tắc cân nhắc:

- **Mọi mục nội dung có cấu trúc** nên có heading phù hợp.
- **Chỉ một số mục có ý nghĩa định hướng lớn** mới cần được gắn tên để thành region landmark.
- Nếu đã có `h2` hoặc `h3` rõ, người dùng trình đọc màn hình thường có thể tìm mục qua **danh sách heading**, không nhất thiết qua landmark.

Landmark và heading là **hai bản đồ bổ sung**, không phải hai danh sách bắt buộc phải chứa cùng số mục.

### `form` có tên giúp phân biệt biểu mẫu

Một trang có thể có cả form tìm phòng và form đăng ký xem. Với form có ý nghĩa như một vùng riêng, có thể dùng tên truy cập:

```html
<form
  action="/yeu-cau-xem-phong"
  method="post"
  aria-labelledby="tieu-de-form-lien-he"
>
  <h2 id="tieu-de-form-lien-he">Đăng ký xem phòng</h2>

  <label for="email-lien-he">Email liên hệ</label>
  <input
    id="email-lien-he"
    name="email"
    type="email"
    autocomplete="email"
    required
  >

  <button type="submit">Gửi yêu cầu</button>
</form>
```

Khi được gắn tên, `form` có thể được nhận diện như landmark **form**. Không thêm `role="form"` chỉ để lặp lại vai trò mà phần tử có thể cung cấp.

Form tìm kiếm có **vai trò search** khác. Một mẫu tương thích rộng:

```html
<form action="/tim-phong" method="get" role="search">
  <label for="tu-khoa">Tìm phòng theo từ khóa</label>
  <input id="tu-khoa" name="q" type="search">
  <button type="submit">Tìm phòng</button>
</form>
```

`role="search"` xác định vùng tìm kiếm. Nếu có nhiều vùng tìm kiếm độc lập, đặt tên phân biệt khi cần, ví dụ tìm phòng và tìm bài hướng dẫn. Không biến mọi form nhập liệu thành `search`.

## 6. Heading: điều hướng theo cấu trúc ý nghĩa

Các phần tử `h1` đến `h6` mang **cấp heading**. Chúng giúp người đọc biết nội dung nào là chủ đề chính và nội dung nào là mục con.

Ví dụ cấu trúc cho trang phòng:

```text
H1  Phòng P201 — Thông tin thuê
    H2  Tổng quan
    H2  Chi phí
        H3  Giá thuê và tiền cọc
        H3  Phí khác
    H2  Điều kiện thuê
        H3  Thời hạn thông báo
        H3  Quy định trả cọc
    H2  Đăng ký xem phòng
```

HTML tương ứng:

```html
<main>
  <h1>Phòng P201 — Thông tin thuê</h1>

  <section>
    <h2>Tổng quan</h2>
    <p>Thông tin về vị trí, diện tích và tiện ích.</p>
  </section>

  <section>
    <h2>Chi phí</h2>
    <h3>Giá thuê và tiền cọc</h3>
    <p>Giá thuê và tiền cọc minh họa.</p>

    <h3>Phí khác</h3>
    <p>Điện, nước, gửi xe cần xác nhận.</p>
  </section>

  <section>
    <h2>Điều kiện thuê</h2>
    <h3>Thời hạn thông báo</h3>
    <p>Các mốc thời gian cần xem trong hợp đồng.</p>
  </section>

  <section>
    <h2>Đăng ký xem phòng</h2>
    <p>Hướng dẫn điền biểu mẫu.</p>
  </section>
</main>
```

### Một `h1` mô tả chủ đề chính là điểm xuất phát tốt

HTML cho phép những cách tổ chức tài liệu đa dạng, nhưng với phần lớn trang thông thường, có **một `h1` rõ ràng mô tả nội dung chính** giúp người dùng và công cụ điều hướng dễ hiểu hơn.

Không nên dùng hầu hết `h1` chỉ để tạo một dòng chữ rất to, rồi mới đặt nội dung chính trong `h4`. Một số trình đọc màn hình cho phép lọc heading theo cấp; cấu trúc lộn xộn làm việc duyệt kém hiệu quả.

### Không “nhảy cấp” chỉ để đạt kiểu chữ mong muốn

```html
<!-- Không nên khi mục con trực tiếp lại nhảy từ h1 xuống h4 -->
<h1>Phòng P201</h1>
<h4>Chi phí</h4>
<h6>Tiền cọc</h6>
```

Các heading vẫn có ý nghĩa riêng, nhưng người dùng có thể hiểu rằng những cấp h2/h3/h5 đang bị thiếu. Nên giữ chuỗi cấp **phù hợp cấu trúc**, ví dụ:

```html
<h1>Phòng P201</h1>
<h2>Chi phí</h2>
<h3>Tiền cọc</h3>
```

Không nhất thiết có đủ **mọi cấp** từ h1 tới h6 trên một trang; quan trọng là không chọn cấp ngẫu nhiên vì thẩm mỹ.

### CSS quyết định kích thước, HTML quyết định cấp

```html
<h2 class="tieu-de-goi-y">Chi phí thuê</h2>
```

```css
.tieu-de-goi-y {
  font-size: 1.1rem;
  line-height: 1.4;
  margin-block: 1rem 0.5rem;
}
```

Vẫn dùng `h2` dù thiết kế yêu cầu chữ nhỏ. Ngược lại, nếu chỉ muốn đoạn mô tả in đậm mà **không bắt đầu một mục nội dung mới**, hãy dùng `p` và CSS thay vì `h2`.

### Không dựa vào “outline” tự động của `section`

Đừng giả định rằng:

```html
<section>
  <h1>Chi phí</h1>
  <section>
    <h1>Tiền cọc</h1>
  </section>
</section>
```

sẽ được mọi trình duyệt/trình đọc màn hình hiểu như `h2` rồi `h3` chỉ vì `section` được lồng nhau. Hành vi đánh cấp heading theo mô hình outline lý thuyết **không phải cơ sở đáng tin cậy cho nội dung trợ năng thực tế**.

Hãy đặt cấp `h1`–`h6` **tường minh** theo cấu trúc bạn muốn người dùng điều hướng.

## 7. Tiêu đề khác với tên landmark

Một heading nằm bên trong `nav` không tự bảo đảm `nav` có **accessible name** là nội dung heading đó.

```html
<nav>
  <h2 id="tieu-de-dieu-huong">Trong trang</h2>
  <ul>
    <li><a href="#chi-phi">Chi phí</a></li>
  </ul>
</nav>
```

Heading “Trong trang” vẫn có trong cấu trúc heading; nhưng nếu muốn đặt tên landmark một cách tường minh, dùng `aria-labelledby`:

```html
<nav aria-labelledby="tieu-de-dieu-huong">
  <h2 id="tieu-de-dieu-huong">Trong trang</h2>
  <ul>
    <li><a href="#chi-phi">Chi phí</a></li>
  </ul>
</nav>
```

Tương tự, một `section` có `h2` không tự trở thành region landmark có tên. **Heading mô tả thứ bậc nội dung; `aria-labelledby` nối nội dung đó thành tên truy cập cho một vùng.**

### Khi nào dùng `aria-label`, khi nào dùng `aria-labelledby`?

- Dùng **`aria-labelledby`** khi đã có một tiêu đề/nhãn **hiển thị trên trang** và bạn muốn tái sử dụng chính văn bản đó làm tên truy cập.
- Dùng **`aria-label`** khi vùng cần một tên ngắn nhưng không có phần văn bản hiển thị thích hợp để tham chiếu, ví dụ vùng navigation chính ở header chỉ gồm liên kết.
- Đừng thêm cả hai bừa bãi; tên được tính theo quy tắc ưu tiên và có thể không giống phần bạn nghĩ.
- **Không dùng ARIA để che việc thiếu thông tin nhìn thấy được** nếu cả người nhìn và người dùng công nghệ hỗ trợ đều cần nhận biết vùng.

Ví dụ có nhãn hiển thị:

```html
<aside aria-labelledby="ho-tro-khach">
  <h2 id="ho-tro-khach">Hỗ trợ khách thuê</h2>
  <p>Kiểm tra hợp đồng và giấy tờ trước khi đặt cọc.</p>
</aside>
```

Ví dụ không cần heading trong chính nav:

```html
<nav aria-label="Chính">
  <a href="/tim-phong">Tìm phòng</a>
  <a href="/tin-da-luu">Tin đã lưu</a>
</nav>
```

## 8. Accessible name: “tên” mà công nghệ hỗ trợ dùng để gọi đối tượng

**Accessible name** là tên được trình duyệt tính từ nội dung, thuộc tính HTML và các thuộc tính trợ năng để công nghệ hỗ trợ nhận biết một điều khiển hoặc vùng.

Ví dụ:

```html
<a href="/phong/P201">Xem chi tiết phòng P201</a>
```

Liên kết có tên truy cập gần với phần văn bản nhìn thấy: **“Xem chi tiết phòng P201”**.

```html
<button type="submit">Gửi yêu cầu xem phòng</button>
```

Nút có tên từ văn bản bên trong: **“Gửi yêu cầu xem phòng”**.

```html
<label for="email">Email liên hệ</label>
<input id="email" name="email" type="email">
```

Ô nhập được đặt tên qua `label`: **“Email liên hệ”**.

### Các cách tạo tên: ưu tiên thông tin có thể nhìn thấy

| Thành phần | Cách đặt tên thường tốt | Lưu ý |
| --- | --- | --- |
| `a href` có văn bản | Văn bản liên kết cụ thể | Tránh “Xem thêm” lặp lại không có ngữ cảnh. |
| `button` có văn bản | Văn bản chỉ hành động | Không cần thêm `aria-label` nếu đã rõ. |
| `input` / `select` / `textarea` | `label for="id"` hoặc nhãn liên kết đúng | `placeholder` không thay cho nhãn. |
| `img` mang thông tin | `alt` mô tả chức năng/ý nghĩa ảnh theo ngữ cảnh | Ảnh trang trí dùng `alt=""` khi phù hợp. |
| Landmark `nav` | `aria-label` hoặc `aria-labelledby` | Cần phân biệt nhiều vùng cùng loại. |
| `section` quan trọng | `aria-labelledby` trỏ tới heading | Tránh tạo quá nhiều region. |
| Nút chỉ có biểu tượng | Tên nhìn thấy được hoặc `aria-label` phù hợp | Cần kiểm tra tên khớp chức năng thật. |

Accessible name khác **accessible description**. Ví dụ `aria-describedby` thường bổ sung lời giải thích, không thay thế phần tên cơ bản.

```html
<label for="ngay-xem">Ngày dự kiến xem phòng</label>
<input
  id="ngay-xem"
  name="ngay_xem"
  type="date"
  aria-describedby="goi-y-ngay"
>
<p id="goi-y-ngay">
  Lịch có thể thay đổi; chúng tôi sẽ xác nhận lại thời gian.
</p>
```

Trong ví dụ, tên trường là **“Ngày dự kiến xem phòng”**; lời nhắc “Lịch có thể thay đổi…” là mô tả bổ sung.

### `aria-labelledby` và `aria-label` có thể thay tên từ nội dung

Với nhiều phần tử hỗ trợ ARIA naming, tên từ `aria-labelledby` thường có độ ưu tiên cao hơn `aria-label`; tên được khai báo có thể thay hoặc ghi đè cách lấy tên từ văn bản nội dung.

```html
<!-- Văn bản nhìn thấy là “Lưu phòng”; tên truy cập bị thay thành “Ghi nhớ” -->
<button type="button" aria-label="Ghi nhớ">
  Lưu phòng
</button>
```

Người dùng điều khiển bằng giọng nói có thể nói “Lưu phòng” theo chữ họ thấy, nhưng tên công cụ nhận diện lại khác. Hãy tránh sự không khớp không cần thiết:

```html
<button type="button">Lưu phòng</button>
```

Nếu buộc phải thêm `aria-label` vào điều khiển có văn bản, bảo đảm **tên nhìn thấy là một phần của tên truy cập** và tên mô tả đúng hành động. Đây là nguyên tắc quan trọng cho điều khiển giọng nói và tiêu chí “Label in Name”.

### Nút chỉ có biểu tượng: cần tên truy cập

```html
<!-- Ví dụ riêng về đặt tên, không phải một nút chức năng hoàn chỉnh -->
<button type="button" aria-label="Đóng thông báo">
  <svg
    viewBox="0 0 24 24"
    width="24"
    height="24"
    aria-hidden="true"
    focusable="false"
  >
    <path d="M5 5L19 19M19 5L5 19"
          fill="none" stroke="currentColor" stroke-width="2"/>
  </svg>
</button>
```

`aria-label="Đóng thông báo"` cho tên để trình đọc màn hình nhận biết, còn SVG bị ẩn khỏi cây tiếp cận vì chỉ đóng vai trò biểu tượng trang trí bên trong nút. **Đặt tên không làm nút tự hoạt động**: cần logic đóng thông báo thật nếu triển khai.

Khi có thể, ưu tiên nút chứa **văn bản nhìn thấy** hoặc kết hợp biểu tượng và văn bản. Điều này giúp nhiều người hơn, bao gồm cả người dùng có khó khăn nhận biết ý nghĩa biểu tượng.

### Liên kết có cùng chữ “Xem thêm” gây khó khi duyệt danh sách liên kết

```html
<!-- Khó hiểu nếu người dùng gọi danh sách liên kết -->
<a href="/phong/P201">Xem thêm</a>
<a href="/phong/P202">Xem thêm</a>
<a href="/phong/P203">Xem thêm</a>
```

Tốt hơn:

```html
<a href="/phong/P201">Xem chi tiết phòng P201</a>
<a href="/phong/P202">Xem chi tiết phòng P202</a>
<a href="/phong/P203">Xem chi tiết phòng P203</a>
```

Tên liên kết nên có nghĩa khi được đọc **ngoài ngữ cảnh một đoạn văn cụ thể**, nếu có thể. Đừng chỉ dùng thuộc tính `title` để bổ sung tên quan trọng: tooltip phụ thuộc thiết bị và không phải thay thế đáng tin cho văn bản liên kết hoặc nhãn.

## 9. Tên và vai trò: bổ trợ nhưng không thể hoán đổi

Một nút có tên “Mở bộ lọc” cần có **vai trò button**, không phải `span` chỉ dùng `onclick`:

```html
<!-- Không nên -->
<span onclick="moBoLoc()">Mở bộ lọc</span>

<!-- Đúng ngữ nghĩa cho một hành động tại chỗ -->
<button type="button" id="mo-bo-loc">
  Mở bộ lọc
</button>
```

`button` có hành vi bàn phím cơ bản và tên từ văn bản. Tuy nhiên, nút trong ví dụ chỉ hoạt động khi có xử lý tương ứng; nếu bộ lọc là chức năng thiết yếu, cần thiết kế **đường dùng được khi JS không tải**, ví dụ form lọc HTML luôn hiển thị hoặc liên kết tới trang bộ lọc thực.

Ngược lại, nếu người dùng cần đi sang một URL, hãy dùng `a href`:

```html
<a href="/tim-phong">Đến trang tìm phòng</a>
```

Không dùng nút với JavaScript đổi `location` chỉ để thay một liên kết điều hướng thông thường. Liên kết HTML gốc có thể hoạt động khi script chưa tải và có hành vi mở tab mới phù hợp.

### `aria-label` không biến một `div` thành nút

```html
<!-- Có tên nhưng thiếu ngữ nghĩa và tương tác nút -->
<div aria-label="Đăng ký xem phòng" onclick="dangKy()">
  Đăng ký
</div>
```

ARIA không tự tạo hành vi bàn phím, focus, submit form hay điều hướng. Với thao tác gửi dữ liệu, sử dụng nút `type="submit"` trong form có `action` và `method` thật.

## 10. Skip link: bỏ qua điều hướng lặp lại để đến nội dung chính

Trang thường có nhiều liên kết ở header. Nếu người dùng bàn phím mở nhiều trang, việc phải Tab qua cùng một dãy “Tìm phòng”, “Hướng dẫn”, “Chính sách” ở mỗi lần tải trang là bất tiện.

Một **skip link** cho phép họ tới nhanh nội dung chính:

```html
<body>
  <a class="bo-qua-dieu-huong" href="#noi-dung-chinh">
    Bỏ qua điều hướng, đến nội dung chính
  </a>

  <header>
    <nav aria-label="Chính">
      <a href="/tim-phong">Tìm phòng</a>
      <a href="/huong-dan">Hướng dẫn</a>
    </nav>
  </header>

  <main id="noi-dung-chinh" tabindex="-1">
    <h1>Phòng P201</h1>
    <p>Thông tin cần biết về phòng.</p>
  </main>
</body>
```

Về nguyên tắc, skip link hoạt động bằng **fragment URL**: `href="#noi-dung-chinh"` chỉ tới `id="noi-dung-chinh"`. Nó không cần JavaScript để tạo điều hướng trong cùng tài liệu.

`tabindex="-1"` trên `main` cho phép phần tử nhận focus bằng chương trình trong những kịch bản cần quản lý focus mà **không biến main thành một điểm dừng Tab thường xuyên**. Hành vi focus chính xác khi kích hoạt liên kết fragment có thể khác nhau theo trình duyệt; cần thử cả cuộn tới vị trí và điểm focus sau khi kích hoạt.

### Chỉ hiện skip link khi nhận focus là một mẫu phổ biến

```css
.bo-qua-dieu-huong {
  position: absolute;
  inset-block-start: 0.5rem;
  inset-inline-start: 0.5rem;
  padding: 0.65rem 1rem;
  background: #fff;
  color: #111;
  border: 2px solid currentColor;
  transform: translateY(-170%);
}

.bo-qua-dieu-huong:focus {
  transform: translateY(0);
  z-index: 1000;
}

:focus-visible {
  outline: 3px solid #145a83;
  outline-offset: 3px;
}
```

Skip link là **một liên kết thật ở đầu thứ tự DOM**. CSS chỉ khiến nó tạm thời nằm ngoài vị trí nhìn thấy rồi xuất hiện khi focus. Nếu CSS không tải, liên kết có thể hiển thị ngay trên trang — đây là một phương án hoàn toàn có thể sử dụng.

**Không dùng `display: none` để “giấu cho đẹp” một skip link**: nó thường không còn nhận focus để người dùng Tab tới.

### Đừng đặt skip link trỏ tới vùng đang bị ẩn

```html
<!-- Không hữu ích nếu đích không thể hiển thị -->
<a href="#noi-dung-an">Đi đến chi tiết</a>
<div id="noi-dung-an" hidden>Chi tiết quan trọng...</div>
```

Kích hoạt fragment không tự bảo đảm bỏ trạng thái `hidden` của đích. Nếu nội dung đó thiết yếu, đưa nó ra vùng đọc được hoặc tạo cơ chế mở hợp lệ, có phương án dự phòng không cần JS.

## 11. Ví dụ hoàn chỉnh: trang chi tiết phòng có bản đồ điều hướng rõ ràng

Ví dụ sau tổ chức một trang HTML có **landmark, heading, accessible name và skip link**. Nội dung và giá chỉ là dữ liệu minh họa học tập.

Các đường dẫn `/tim-phong`, `/huong-dan`, `/dieu-khoan` và `/phong/P201/lien-he` chỉ hoạt động khi website thật có trang đích tương ứng.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P201 — Thông tin chi phí và điều kiện thuê</title>
    <style>
      * {
        box-sizing: border-box;
      }

      body {
        margin: 0 auto;
        max-width: 66rem;
        padding: 1rem;
        font: 1rem/1.55 system-ui, sans-serif;
      }

      .skip-link {
        position: absolute;
        inset-block-start: 0.5rem;
        inset-inline-start: 0.5rem;
        padding: 0.7rem 1rem;
        transform: translateY(-200%);
        background: #fff;
        color: #111;
        border: 2px solid currentColor;
      }

      .skip-link:focus {
        transform: translateY(0);
        z-index: 100;
      }

      a:focus-visible,
      button:focus-visible,
      main:focus {
        outline: 3px solid #12618c;
        outline-offset: 3px;
      }

      nav ul,
      nav ol {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem 1rem;
        padding-inline-start: 1.5rem;
      }

      main,
      aside {
        min-width: 0;
      }

      section {
        margin-block: 1.5rem;
      }

      table {
        border-collapse: collapse;
        width: 100%;
      }

      th,
      td {
        border: 1px solid #8796a1;
        padding: 0.65rem;
        text-align: start;
        vertical-align: top;
      }

      .bang-cuon {
        max-width: 100%;
        overflow-x: auto;
      }

      [tabindex="-1"]:focus {
        scroll-margin-block-start: 1rem;
      }
    </style>
  </head>

  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng, đến nội dung chính
    </a>

    <header>
      <p><strong>Ứng dụng tìm phòng — ví dụ học HTML</strong></p>

      <nav aria-label="Chính">
        <ul>
          <li><a href="/tim-phong">Tìm phòng</a></li>
          <li><a href="/huong-dan">Hướng dẫn thuê</a></li>
          <li><a href="/dieu-khoan">Điều khoản</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <nav aria-label="Đường dẫn">
        <ol>
          <li><a href="/">Trang chủ</a></li>
          <li><a href="/tim-phong">Tìm phòng</a></li>
          <li><span aria-current="page">Phòng P201</span></li>
        </ol>
      </nav>

      <h1>Phòng P201 — Thông tin thuê phòng</h1>
      <p>
        Thông tin giả định để minh họa cấu trúc HTML
        dễ điều hướng bằng bàn phím và trình đọc màn hình.
      </p>

      <nav aria-labelledby="tieu-de-muc-luc">
        <h2 id="tieu-de-muc-luc">Trong trang</h2>
        <ul>
          <li><a href="#chi-phi">Chi phí</a></li>
          <li><a href="#dieu-kien">Điều kiện thuê</a></li>
          <li><a href="#lien-he">Liên hệ xem phòng</a></li>
        </ul>
      </nav>

      <section aria-labelledby="chi-phi">
        <h2 id="chi-phi">Chi phí</h2>
        <p>
          Các khoản sau là dữ liệu minh họa,
          cần xác minh thông tin thực tế trước khi thuê.
        </p>

        <div class="bang-cuon" tabindex="0"
             role="region" aria-label="Bảng chi phí có thể cuộn ngang">
          <table>
            <caption>Chi phí minh họa của phòng P201</caption>
            <thead>
              <tr>
                <th scope="col">Khoản</th>
                <th scope="col">Giá trị</th>
                <th scope="col">Ghi chú</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Giá thuê</th>
                <td>5.000.000 đồng/tháng</td>
                <td>Chưa tính phí khác</td>
              </tr>
              <tr>
                <th scope="row">Tiền cọc</th>
                <td>5.000.000 đồng</td>
                <td>Điều kiện hoàn cọc theo hợp đồng</td>
              </tr>
              <tr>
                <th scope="row">Điện, nước</th>
                <td>Tính riêng</td>
                <td>Cần xác nhận đơn giá</td>
              </tr>
            </tbody>
          </table>
        </div>

        <h3>Chi phí cần xác nhận thêm</h3>
        <p>Hỏi rõ phí quản lý, gửi xe và khoản phát sinh nếu có.</p>
      </section>

      <section>
        <h2 id="dieu-kien">Điều kiện thuê</h2>
        <h3>Điều kiện hoàn cọc</h3>
        <p>
          Kiểm tra thời hạn thông báo và điều kiện hoàn cọc.
          <a href="/dieu-khoan">
            Đọc điều khoản thuê đầy đủ
          </a>.
        </p>

        <h3>Thời gian nhận phòng</h3>
        <p>
          Xác nhận ngày có thể nhận phòng trực tiếp với bên cho thuê.
        </p>
      </section>

      <section>
        <h2 id="lien-he">Liên hệ xem phòng</h2>
        <p>
          Bạn có thể tới một trang riêng để cung cấp
          thông tin đăng ký xem phòng.
        </p>
        <p>
          <a href="/phong/P201/lien-he">
            Đăng ký xem phòng P201
          </a>
        </p>
      </section>
    </main>

    <aside aria-labelledby="tieu-de-ho-tro">
      <h2 id="tieu-de-ho-tro">Hỗ trợ khách thuê</h2>
      <p>
        Trước khi thanh toán, hãy đối chiếu giá, khoản cọc
        và điều kiện thuê với thông tin chính thức.
      </p>
    </aside>

    <footer>
      <p>Thông tin minh họa về dịch vụ tìm phòng.</p>
      <nav aria-label="Chân trang">
        <ul>
          <li><a href="/dieu-khoan">Điều khoản</a></li>
          <li><a href="/lien-he">Liên hệ hỗ trợ</a></li>
        </ul>
      </nav>
    </footer>
  </body>
</html>
```

### Những landmark người học có thể kỳ vọng

Tùy trình duyệt và công nghệ hỗ trợ, trang có thể có các vùng với mục đích tương tự:

| Landmark | Tên hoặc vị trí mô tả | Nguồn trong HTML |
| --- | --- | --- |
| banner | Phần đầu của trang | `header` cấp trang. |
| navigation | Chính | `nav aria-label="Chính"`. |
| main | Nội dung chính | `main`. |
| navigation | Đường dẫn | `nav aria-label="Đường dẫn"`. |
| navigation | Trong trang | `nav aria-labelledby="tieu-de-muc-luc"`. |
| region | Chi phí | `section aria-labelledby="chi-phi"`. |
| region | Bảng chi phí có thể cuộn ngang | `div role="region" aria-label="..."` của wrapper cuộn. |
| complementary | Hỗ trợ khách thuê | `aside aria-labelledby="tieu-de-ho-tro"`. |
| contentinfo | Phần cuối trang | `footer` cấp trang. |
| navigation | Chân trang | `nav aria-label="Chân trang"`. |

**Lưu ý:** Bảng liệt kê theo mục đích, không bảo đảm một thứ tự thông báo hoặc cách gọi hoàn toàn giống nhau trên mọi trình đọc màn hình. Vùng cuộn bảng chỉ nên được đặt thành region có focus khi có nhu cầu thực tế và đã thử nghiệm; không biến mọi `div` thành region.

### Những heading quan trọng trong ví dụ

```text
H1  Phòng P201 — Thông tin thuê phòng
    H2  Trong trang
    H2  Chi phí
        H3  Chi phí cần xác nhận thêm
    H2  Điều kiện thuê
        H3  Điều kiện hoàn cọc
        H3  Thời gian nhận phòng
    H2  Liên hệ xem phòng
H2  Hỗ trợ khách thuê
```

Heading `H2 Hỗ trợ khách thuê` nằm trong `aside` ngoài `main`, nhưng vẫn là heading có thể tìm thấy khi người dùng duyệt toàn tài liệu. Không nên giả định rằng trình duyệt tự nâng hoặc hạ cấp heading dựa trên việc nó nằm trong `aside` hay `section`.

### Nếu không có CSS hoặc JavaScript?

- Trang **không cần JavaScript** để tạo các landmark, heading, liên kết hoặc bảng.
- Nếu CSS không tải, cấu trúc DOM và thứ tự đọc vẫn tồn tại; skip link có thể hiển thị thường trực và vẫn có đích.
- Các liên kết có URL thật; khi tải chậm, người dùng có thể biết chúng dẫn đi đâu từ tên, thay vì chờ một hàm JavaScript.
- Nội dung giá, cọc và điều kiện chính có mặt trong HTML, không nằm sau một dialog/panel cần script mới mở.
- Việc truy cập trang đích vẫn phụ thuộc máy chủ/cấu hình mạng; HTML ví dụ **không tự tạo** những URL hay dịch vụ.

### Vì sao không thêm ARIA cho mọi phần tử?

Ví dụ dùng `main` thay vì `div role="main"`, `nav` thay vì `div role="navigation"`, và heading thực thay vì `div role="heading" aria-level="2"`. ARIA được dùng **bổ sung nơi cần tên hoặc trạng thái**, không thay thế HTML gốc chỉ để mã trông “nhiều trợ năng”.

Một số cấu trúc như vùng cuộn có thể cần `role="region"` có tên để hỗ trợ cách điều hướng riêng; đó là lựa chọn có lý do, không phải quy tắc cho mọi container.

## 12. Điều hướng theo heading khác điều hướng bằng Tab

**Tab** chuyển giữa những phần tử có thể nhận focus trong thứ tự tương tác, ví dụ liên kết, nút và ô nhập. Heading thông thường **không phải điểm dừng Tab**.

Trình đọc màn hình có thể cung cấp lệnh riêng để đi theo:

- Heading tiếp theo hoặc heading cấp cụ thể.
- Landmark tiếp theo.
- Danh sách liên kết hoặc điều khiển.
- Bảng và các ô dữ liệu.

Do đó, khi chỉ thử nhấn Tab, bạn **không thể kết luận** heading có thứ bậc đúng hay người dùng screen reader tìm được main/region. Ngược lại, chỉ xem danh sách heading cũng chưa chứng minh tất cả nút và liên kết dùng được bằng bàn phím.

### Khi focus được chuyển bằng JavaScript

Trong ứng dụng chuyển “trang” mà không tải lại toàn bộ tài liệu (ví dụ SPA), việc thay đổi nội dung trong `main` không bảo đảm trình đọc màn hình tự biết đã sang một chủ đề mới.

Có thể cần:

1. Cập nhật `document.title` phù hợp với màn hình mới.
2. Có heading `h1` mô tả nội dung mới.
3. Đặt focus tới tiêu đề mới (ví dụ `tabindex="-1"`) **sau khi nội dung đã hiển thị**, khi thay đổi điều hướng đủ lớn.
4. Cập nhật các vùng navigation hiện hành nếu có, ví dụ `aria-current="page"`.
5. Không giật focus khỏi người dùng chỉ vì một bộ lọc nhỏ vừa thay đổi.
6. Thông báo lỗi/trạng thái phù hợp nhưng tránh để vùng live đọc lặp lại toàn trang.

Ví dụ minh họa nguyên tắc:

```html
<main id="noi-dung-moi">
  <h1 id="tieu-de-man-hinh" tabindex="-1">
    Kết quả tìm phòng
  </h1>
  <p>Nội dung trang mới đã sẵn sàng.</p>
</main>
```

```js
// Minh họa sau khi một luồng điều hướng SPA đã hoàn tất.
// Không chạy focus trên mỗi lần gõ hoặc mỗi thay đổi nhỏ.
const heading = document.getElementById('tieu-de-man-hinh');

document.title = 'Kết quả tìm phòng';
if (heading) heading.focus();
```

Đoạn mã không tự cung cấp router hay tải nội dung. Với trang HTML truyền thống, trình duyệt có sẵn cơ chế điều hướng tải trang; việc bổ sung focus bằng JS chỉ cần khi có lý do thật.

## 13. Kiểm thử landmark, heading và tên truy cập

### Thử bằng bàn phím trước

1. Tải trang, **không chạm chuột**, nhấn Tab đầu tiên. Kiểm tra skip link xuất hiện và đọc được.
2. Kích hoạt skip link bằng Enter. Quan sát vùng main được cuộn tới; kiểm tra vị trí focus và cách Tab tiếp theo hoạt động.
3. Đi qua các liên kết trong navigation chính, breadcrumb và mục lục. Kiểm tra tên liên kết có nghĩa.
4. Nhấn Enter trên liên kết fragment `#chi-phi`, `#dieu-kien`, `#lien-he`: mỗi đích phải tồn tại và có nội dung nhìn thấy được.
5. Đảm bảo thứ tự Tab không nhảy bất ngờ do `tabindex` dương, các nút/đường dẫn không bị CSS che và focus vẫn thấy được khi phóng to.
6. Thử màn hình hẹp và zoom: người dùng vẫn có thể đến nội dung chính và tìm các mục.

Không thêm `tabindex="1"`, `tabindex="2"`... chỉ để ép thứ tự focus. Thứ tự DOM có ý nghĩa thường bền vững hơn; dùng CSS bố cục không nên đảo thứ tự thị giác quá xa so với thứ tự đọc/focus.

### Thử với trình đọc màn hình nếu có

Dùng thiết bị và trình đọc màn hình thuộc môi trường kiểm thử, ví dụ NVDA với trình duyệt phù hợp, VoiceOver trên hệ điều hành hỗ trợ hoặc công cụ tương đương. Các phím tắt khác nhau theo công cụ; bài này không giả định một tổ hợp phím có giá trị cho mọi người.

Kiểm tra:

- Danh sách landmark có **main**, navigation được đặt tên, complementary và contentinfo phù hợp.
- Các vùng navigation được phân biệt: **Chính**, **Đường dẫn**, **Trong trang**, **Chân trang**.
- Danh sách heading có `h1` mô tả trang và `h2`/`h3` theo đúng thứ bậc.
- Liên kết “Đăng ký xem phòng P201” có tên rõ khi đọc độc lập.
- Biểu mẫu có nhãn thật, không chỉ có placeholder nếu trang có form.
- Vùng được ẩn có chủ đích không để lại các điểm focus “vô hình”.
- Nếu có nội dung động, tên vùng, heading và thông báo trạng thái cập nhật nhất quán.

### DevTools giúp kiểm tra, nhưng không đủ để kết luận

Một đoạn JavaScript chỉ để **khảo sát sơ bộ cấu trúc DOM**:

```js
const pageMain = [...document.querySelectorAll('main')];
const headings = [...document.querySelectorAll('h1, h2, h3, h4, h5, h6')];
const navs = [...document.querySelectorAll('nav')];

console.table(headings.map((h) => ({
  cap: h.tagName.toLowerCase(),
  noiDung: h.textContent.trim().replace(/\s+/g, ' ').slice(0, 80)
})));

console.log('So main:', pageMain.length);
console.log('So nav:', navs.length);
console.table(navs.map((nav) => ({
  ariaLabel: nav.getAttribute('aria-label'),
  ariaLabelledby: nav.getAttribute('aria-labelledby'),
  nhanVisible: nav.textContent.trim().replace(/\s+/g, ' ').slice(0, 50)
})));
```

Đoạn này giúp phát hiện **dấu hiệu** như không có main, nhiều h1 chưa được xem xét hoặc nav không có tên phân biệt. Nhưng nó **không tính accessible name đầy đủ** theo thuật toán của trình duyệt, không kiểm tra vùng bị ẩn, không xác nhận vai trò landmark cuối cùng và không thay thế việc thử với công nghệ hỗ trợ.

Khi DevTools có bảng **Accessibility**, có thể xem phần tử được công bố với role và name nào. Nếu tên bất ngờ khác văn bản hiển thị, hãy kiểm tra `aria-labelledby`, `aria-label`, `label` và trạng thái ẩn của nguồn tên.

### Thử khi tài nguyên gặp lỗi

| Trường hợp | Cách thử | Kết quả cần có |
| --- | --- | --- |
| JavaScript bị tắt | Tắt JS, tải lại | `nav`, `main`, heading, link và skip link vẫn có đường dùng được. |
| CSS không tải | Tắt stylesheet tùy biến | Thứ tự đọc vẫn hợp lý, liên kết hiển thị/nhận focus, nội dung không chỉ nằm trong hiệu ứng. |
| Ảnh logo hỏng | Chặn tải ảnh | Tên dịch vụ hoặc văn bản thay thế vẫn cho biết danh tính; không mất navigation. |
| Mạng chậm | Giả lập tải chậm | Cấu trúc HTML có thể đọc trước khi các hiệu ứng phụ tải xong. |
| Màn hình 320px hoặc zoom lớn | Thử ở viewport hẹp | Nội dung không bị cắt vĩnh viễn; menu cần điều khiển thật nếu có thu gọn. |
| Chỉ bàn phím | Tab, Shift+Tab, Enter, Space tùy điều khiển | Link/nút thao tác được; có skip link và dấu focus. |
| Screen reader | Duyệt landmarks/headings/links | Có tên rõ, thứ bậc mạch lạc và ít landmark vô nghĩa. |
| Trang kết quả lỗi | Thử URL/endpoint không tồn tại | Trang lỗi vẫn có heading và đường quay lại được. |

**Đặc biệt:** nếu header có menu chỉ xuất hiện khi JavaScript chạy, người dùng có thể mất toàn bộ lối điều hướng dù phần tử `nav` còn trong DOM. Với chức năng quan trọng, dùng HTML-first hoặc một phương án không-JS có liên kết hiển thị thực sự.

## 14. Những lỗi phổ biến và cách sửa

| Cách làm chưa phù hợp | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Toàn trang chỉ là `div` với class giống “header/main/footer”. | Thiếu ngữ nghĩa vùng chức năng. | Dùng `header`, `main`, `footer` và các phần tử phù hợp. |
| Có hai `main` hiển thị đồng thời. | Khó xác định nội dung chính. | Chỉ một main chủ đạo; tách phần bổ trợ ra section/aside. |
| `header` trong `article` được tưởng là banner cấp trang. | Hiểu sai ngữ cảnh landmark. | Phân biệt header của bài viết và header cấp trang. |
| Nhiều `nav` đều không có tên. | Danh sách landmark có nhiều mục navigation khó phân biệt. | Đặt tên theo mục đích: Chính, Đường dẫn, Trong trang. |
| Thêm `aria-label="navigation"` giống nhau cho mọi nav. | Vẫn không phân biệt được vùng. | Tên nêu chức năng cụ thể, không chỉ lặp vai trò. |
| Đánh dấu mọi `section` là region. | Danh sách landmark dài, nhiễu. | Chỉ đặt tên vùng lớn; phần còn lại dùng heading. |
| Có `h2` bên trong `section` nhưng tưởng section tự được đặt tên. | Region có thể không được công bố như mong muốn. | Dùng `aria-labelledby` khi cần landmark có tên. |
| Dùng `h4` ngay sau `h1` chỉ vì kiểu chữ nhỏ. | Cấp heading thiếu logic. | Dùng `h2` và CSS cho kích thước. |
| Dùng `strong`/`div` để giả heading. | Không tham gia điều hướng heading gốc. | Dùng `h1`–`h6` theo cấp nội dung. |
| Dùng toàn `h1` trong các section và tin browser tự tính cấp. | Heading thực có thể không như sơ đồ mong muốn. | Chọn cấp heading tường minh. |
| Liên kết lặp chữ “Xem thêm”. | Danh sách liên kết không rõ đích. | Viết “Xem chi tiết phòng P201”... |
| Icon button không có tên truy cập. | Trình đọc màn hình không biết nút làm gì. | Thêm văn bản hoặc accessible name phù hợp. |
| Nút có text “Lưu phòng” nhưng `aria-label="Ghi nhớ"`. | Tên truy cập có thể không khớp nhãn nhìn thấy. | Ưu tiên tên từ text hoặc giữ Label in Name. |
| `placeholder` thay `label` của form. | Tên trường có thể mất khi nhập và khó nhận biết. | Dùng `label for`/`id` đúng. |
| Dùng `aria-describedby` thay tên trường. | Mô tả không tương đương accessible name. | Có nhãn trước; description chỉ bổ sung. |
| Thêm `aria-hidden="true"` lên vùng chứa nút có thể focus. | Nội dung tương tác có thể biến mất khỏi cây tiếp cận. | Ẩn/hiện đúng cơ chế, kiểm tra focus và trạng thái. |
| Ẩn skip link bằng `display: none`. | Người dùng bàn phím không Tab tới được. | Đặt liên kết đầu DOM, hiện khi focus bằng CSS. |
| Skip link trỏ tới ID không tồn tại hoặc bị ẩn. | Không tới được nội dung chính. | Đích `main id` hiện hữu, kiểm tra focus/cuộn. |
| Dùng `a href="#"` làm navigation. | Không có đích nội dung thật. | Dùng URL/fragment hợp lệ hoặc button cho thao tác. |
| Menu thiết yếu chỉ dựng sau khi JS tải. | Mất điều hướng khi script lỗi. | Có HTML/link gốc; JS chỉ tăng cường. |
| Chỉ chạy công cụ kiểm tra tự động và coi là đủ. | Bỏ sót tên không rõ và điều hướng khó dùng. | Kết hợp bàn phím, DevTools và screen reader. |

## 15. Bài thực hành: sửa cấu trúc trang phòng P305

### Đề bài

Một trang giới thiệu **Phòng P305** cần có:

- Điều hướng chính tới **Tìm phòng** và **Hướng dẫn thuê**.
- Nội dung chính với tiêu đề trang, phần **Chi phí**, **Điều kiện thuê**, **Liên hệ**.
- Vùng thông tin bổ trợ “Hỗ trợ khách thuê”.
- Đường dẫn **bỏ qua điều hướng** tới nội dung chính.
- Liên kết đăng ký xem phòng có tên đủ rõ.
- Mục lục trong trang dẫn tới ba phần bằng fragment.
- Các đường dẫn là URL minh họa; mục tiêu bài tập là đúng ngữ nghĩa và điều hướng **không cần JavaScript**.

Mã ban đầu:

```html
<div class="dau-trang">
  <div class="menu">
    <span onclick="moTrangTimPhong()">Tìm phòng</span>
    <span onclick="moHuongDan()">Hướng dẫn thuê</span>
  </div>
</div>

<div class="noi-dung">
  <div class="chu-to">Phòng P305</div>
  <div class="chu-lon">Chi phí</div>
  <p>Giá thuê: 6.000.000 đồng/tháng.</p>

  <div class="chu-lon">Điều kiện thuê</div>
  <p>Xác nhận tiền cọc và điều kiện hoàn cọc trước khi ký.</p>

  <div class="chu-lon">Liên hệ</div>
  <a href="/phong/P305/lien-he">Xem thêm</a>
</div>

<div class="khung-phu">
  <div>Hỗ trợ khách thuê</div>
  <p>Đọc điều khoản trước khi thanh toán.</p>
</div>

<div class="chan-trang">
  <a href="/dieu-khoan">Điều khoản</a>
</div>
```

### Yêu cầu

1. Nêu ít nhất **sáu vấn đề** về landmark, heading, tên truy cập hoặc điều hướng bàn phím.
2. Thay `div` cấp trang bằng các phần tử ngữ nghĩa phù hợp: `header`, `nav`, `main`, `aside` và `footer`.
3. Thêm skip link ngay đầu body, dẫn tới `id` của `main`.
4. Dùng một `h1` mô tả trang; ba mục chính phải là `h2`.
5. Đặt tên riêng cho nav chính và nav trong trang; dùng `aria-labelledby` cho mục lục nếu có heading nhìn thấy.
6. Tạo các liên kết fragment tới `#chi-phi`, `#dieu-kien` và `#lien-he`; đảm bảo ba ID thật sự tồn tại.
7. Thay `span onclick` bằng các liên kết `a href` thật; không yêu cầu JavaScript để điều hướng.
8. Thay “Xem thêm” bằng tên liên kết chỉ rõ hành động và đối tượng.
9. Đặt tên vùng complementary từ heading bằng `aria-labelledby`.
10. Giải thích cách kiểm thử khi JavaScript/CSS bị tắt và bằng bàn phím, trình đọc màn hình.

### Đáp án gợi ý

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P305 — Thông tin thuê phòng</title>
    <style>
      .skip-link {
        position: absolute;
        top: 0.5rem;
        left: 0.5rem;
        transform: translateY(-180%);
        background: white;
        padding: 0.5rem;
      }

      .skip-link:focus {
        transform: translateY(0);
      }

      :focus-visible {
        outline: 3px solid #1b5f8c;
        outline-offset: 2px;
      }
    </style>
  </head>

  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng, đến nội dung chính
    </a>

    <header>
      <p>Ứng dụng tìm phòng</p>
      <nav aria-label="Chính">
        <ul>
          <li><a href="/tim-phong">Tìm phòng</a></li>
          <li><a href="/huong-dan">Hướng dẫn thuê</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h1>Phòng P305 — Thông tin thuê</h1>

      <nav aria-labelledby="muc-luc">
        <h2 id="muc-luc">Trong trang</h2>
        <ul>
          <li><a href="#chi-phi">Chi phí</a></li>
          <li><a href="#dieu-kien">Điều kiện thuê</a></li>
          <li><a href="#lien-he">Liên hệ xem phòng</a></li>
        </ul>
      </nav>

      <section>
        <h2 id="chi-phi">Chi phí</h2>
        <p>Giá thuê: 6.000.000 đồng/tháng.</p>
        <p>Hãy xác nhận tiền cọc và phí phát sinh.</p>
      </section>

      <section>
        <h2 id="dieu-kien">Điều kiện thuê</h2>
        <p>
          Kiểm tra thời hạn báo trước và điều kiện hoàn cọc
          trong hợp đồng trước khi ký.
        </p>
      </section>

      <section>
        <h2 id="lien-he">Liên hệ xem phòng</h2>
        <a href="/phong/P305/lien-he">
          Đăng ký xem phòng P305
        </a>
      </section>
    </main>

    <aside aria-labelledby="tieu-de-ho-tro">
      <h2 id="tieu-de-ho-tro">Hỗ trợ khách thuê</h2>
      <p>Đọc điều khoản và xác minh thông tin trước khi thanh toán.</p>
    </aside>

    <footer>
      <p><a href="/dieu-khoan">Điều khoản sử dụng</a></p>
    </footer>
  </body>
</html>
```

### Vì sao lời giải đúng hướng?

- `header`, `main`, `aside`, `footer` cung cấp ngữ nghĩa vùng chức năng của trang.
- Hai `nav` mang tên riêng **“Chính”** và **“Trong trang”**, giúp phân biệt trong danh sách landmark.
- `h1` mô tả trang; `h2` chia thành các mục lớn. Không dựa vào class CSS để giả heading.
- Skip link ở đầu DOM có `href="#noi-dung-chinh"` và đích thật; không cần mã JavaScript để thực hiện điều hướng fragment.
- `aria-labelledby="muc-luc"` đặt tên nav bằng heading nhìn thấy.
- `aside aria-labelledby="tieu-de-ho-tro"` có tên từ heading “Hỗ trợ khách thuê”.
- Các liên kết `href` dẫn tới URL hoặc ID thực. **Bài tập không cung cấp máy chủ**, nên những URL ngoài trang chỉ hoạt động khi website đã triển khai.
- Tên liên kết “Đăng ký xem phòng P305” rõ ràng hơn “Xem thêm”.
- CSS chỉ thay đổi trình bày skip link; nếu CSS tắt, nó vẫn là liên kết đầu trang.
- Không có bước nào buộc người dùng phải nhấn một `span` hoặc chờ script mới tới được nội dung.

### Tự đối chiếu từng bước

1. Lưu HTML vào tệp và mở trên trình duyệt. Đảm bảo có `<!doctype html>`, `html lang="vi"` và tiêu đề `title` dễ nhận biết.
2. Không dùng chuột: nhấn Tab đầu tiên, xác nhận skip link nhận focus và có thể nhìn thấy.
3. Nhấn Enter trên skip link: kiểm tra trang tới vùng `main`; thử Tab tiếp theo để chắc người dùng không bị đưa về đầu header một cách khó hiểu.
4. Từ mục lục, kích hoạt từng liên kết `#chi-phi`, `#dieu-kien`, `#lien-he` và kiểm tra vùng đích hiển thị.
5. Tắt JavaScript: các đường điều hướng vừa thử phải vẫn có hành vi HTML cơ bản.
6. Tắt CSS: heading, liên kết và nội dung vẫn có thứ tự đọc hợp lý.
7. Thử trên màn hình nhỏ/zoom lớn: không có liên kết bị cắt không thể truy cập; focus phải thấy được.
8. Nếu có trình đọc màn hình, duyệt danh sách landmark và kiểm tra: navigation **Chính**, main, navigation **Trong trang**, complementary **Hỗ trợ khách thuê**.
9. Duyệt danh sách heading: `h1` “Phòng P305 — Thông tin thuê”, các `h2` của mục lục, chi phí, điều kiện, liên hệ, hỗ trợ.
10. Nếu dùng công cụ kiểm tra tự động, coi cảnh báo là đầu mối sửa; không bỏ qua thao tác kiểm thử bằng người dùng thực hoặc công nghệ hỗ trợ.

## Ghi nhớ

- **Landmark** cho biết vùng chức năng của trang; **heading** cho biết cấu trúc nội dung; **accessible name** giúp gọi đúng vùng, liên kết và điều khiển. Ba cơ chế cần bổ sung lẫn nhau.
- Ưu tiên `header`, `nav`, `main`, `aside`, `footer` và HTML có ngữ nghĩa. Chú ý ngữ cảnh: `header`/`footer` trong `article` không tương đương banner/contentinfo cấp trang.
- Nhiều `nav` cần có **tên phân biệt theo mục đích**; `section` chỉ nên thành region khi đó là vùng đáng điều hướng riêng và có accessible name.
- Dùng `h1`–`h6` theo cấp nội dung tường minh, **không dùng cấp heading để chỉnh cỡ chữ** hoặc trông đợi `section` tự tính lại cấp.
- Ưu tiên tên truy cập từ **văn bản nhìn thấy**, `label` hoặc heading qua `aria-labelledby`; dùng `aria-label` khi thực sự cần và tránh tên lệch khỏi nhãn nhìn thấy.
- Skip link nên là `a href="#id-main"` thật, nhận được focus, có đích tồn tại và không bị `display: none` khóa lại.
- **HTML-first** giúp người dùng đọc và điều hướng kể cả khi CSS, JavaScript hoặc mạng có sự cố. Kiểm tra thực tế bằng bàn phím, trình đọc màn hình và DevTools; không dựa riêng vào cấu trúc DOM hay điểm số công cụ tự động.
