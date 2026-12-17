# `<section>` cho nhóm nội dung có chủ đề và tiêu đề

Trong HTML, nhiều phần thông tin cùng phục vụ một chủ đề: mục tiêu khóa học, chương trình học, lịch học hoặc hướng dẫn đăng ký. Phần tử `<section>` dùng để biểu đạt **một phần nội dung theo chủ đề** trong tài liệu. Khi dùng đúng, nó tạo cấu trúc dễ hiểu cho người đọc, giúp công nghệ hỗ trợ nhận biết các nhóm nội dung và giúp người phát triển duy trì mã nguồn.

Bài học thuộc chương **Ngữ nghĩa trang** của module **WEB_HTML**. Module hướng đến xây dựng HTML đúng ngữ nghĩa và dễ tiếp cận, bao gồm cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên trong điều kiện mạng chậm hoặc gặp lỗi. Bài này tập trung vào **khi nào dùng `<section>` và cách đặt tiêu đề**, thay vì dùng section như một lớp bọc để tạo bố cục.

Sau bài học, bạn có thể:

- Nhận diện một nhóm nội dung có chủ đề đủ rõ để dùng `<section>`.
- Phân biệt `<section>` với `<div>`, `<article>`, `<nav>`, `<aside>`, `<main>` và `<fieldset>`.
- Chọn cấp tiêu đề `<h1>`–`<h6>` theo cấu trúc nội dung thực tế.
- Đặt tên cho section bằng `aria-labelledby` khi cần một vùng (region) trong cây tiếp cận.
- Viết trang có các section và liên kết mục lục hoạt động bằng HTML thuần, kể cả khi JavaScript không tải.

## 1. `<section>` biểu thị điều gì?

`<section>` là **sectioning content**: phần nội dung có một chủ đề xác định trong tài liệu hay ứng dụng. Một section **thường có tiêu đề** cho biết nội dung của nó nói về điều gì.

```html
<main>
  <h1>Khóa học HTML căn bản</h1>
  <p>Tìm hiểu cấu trúc và các phần tử ngữ nghĩa.</p>

  <section>
    <h2>Mục tiêu học tập</h2>
    <ul>
      <li>Đọc và viết cấu trúc HTML cơ bản.</li>
      <li>Sử dụng liên kết và biểu mẫu có nhãn.</li>
    </ul>
  </section>

  <section>
    <h2>Lịch học</h2>
    <p>Khóa học có bốn buổi thực hành.</p>
  </section>
</main>
```

Hai section hợp lý vì hai nhóm nói về **hai chủ đề**: mục tiêu và lịch học. Cả hai có heading rõ ràng. Nếu CSS hoặc JavaScript không tải, người dùng vẫn đọc được nội dung và trật tự các mục.

Điểm cần nhớ:

1. `<section>` nói lên **ý nghĩa nhóm nội dung**; nó không tự vẽ khung, tạo cột, đổi màu hay tạo tương tác.
2. Section có thể chứa đoạn văn, danh sách, hình ảnh, bảng, biểu mẫu và những section con có chủ đề nhỏ hơn.
3. Dù HTML không yêu cầu mọi section phải chứa heading trong mọi tình huống, **nếu không đặt được tiêu đề có ý nghĩa cho nhóm, cần xem lại lựa chọn section**.
4. Không dùng section chỉ vì cần một phần tử để gắn class CSS hoặc áp dụng JavaScript; khi đó `<div>` có thể phù hợp hơn.

### 1.1. Ngữ nghĩa và bố cục là hai lựa chọn khác nhau

Ví dụ hai chủ đề được trình bày thành hai cột:

```html
<main class="luoi">
  <section aria-labelledby="noi-dung-title">
    <h2 id="noi-dung-title">Nội dung khóa học</h2>
    <p>Gồm HTML ngữ nghĩa và khả năng tiếp cận.</p>
  </section>

  <section aria-labelledby="thoi-gian-title">
    <h2 id="thoi-gian-title">Thời gian</h2>
    <p>Học vào thứ Ba và thứ Năm.</p>
  </section>
</main>
```

```css
.luoi {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr));
  gap: 1rem;
}
```

Hai `<section>` diễn đạt các chủ đề; CSS quyết định hình thức hai cột. Nếu bỏ CSS, thứ tự đọc vẫn là "Nội dung khóa học" rồi đến "Thời gian".

## 2. Khi nào dùng section, khi nào dùng phần tử khác?

Đặt ba câu hỏi:

- **Có chủ đề riêng không?** Một phần "Yêu cầu đầu vào", "Chương trình học" hoặc "Câu hỏi thường gặp" thường có chủ đề riêng.
- **Có thể đặt tiêu đề mang nghĩa không?** Nếu chỉ là khung bo góc chứa icon và một dòng nhãn, đó có thể là nhóm bố cục.
- **HTML đã có phần tử cụ thể hơn chưa?** Điều hướng cần `<nav>`; nhóm điều khiển biểu mẫu cần cân nhắc `<fieldset>`.

| Phần tử | Dùng cho | Ví dụ |
| --- | --- | --- |
| `<section>` | Nhóm nội dung theo một chủ đề, thường có heading | "Lịch học", "Yêu cầu tham gia". |
| `<div>` | Nhóm không mang ý nghĩa chủ đề, thường phục vụ bố cục hoặc xử lý kỹ thuật | Khung chứa icon và nhãn. |
| `<article>` | Nội dung tự thân, có thể đứng độc lập hoặc tái phân phối | Bài blog, bài tin, nhận xét hoàn chỉnh. |
| `<nav>` | Nhóm liên kết điều hướng chính hoặc đáng kể | Menu đầu trang, mục lục bài học. |
| `<aside>` | Nội dung bổ trợ hoặc liên quan gián tiếp tới vùng chứa nó | Thông tin tham khảo bên lề. |
| `<main>` | Nội dung chính đặc trưng của tài liệu | Nội dung bài học nằm giữa header và footer. |
| `<header>`, `<footer>` | Phần giới thiệu và phần kết của trang hoặc vùng phù hợp | Tên tác giả, thông tin cuối bài. |
| `<fieldset>` cùng `<legend>` | Nhóm các điều khiển biểu mẫu liên quan | Radio "Hình thức học". |

**Nên dùng section** khi một trang khóa học có các mục "Mục tiêu", "Lịch học", "Đăng ký" với nội dung tương ứng.

**Không nên dùng section** khi chỉ cần bọc một nhãn và một hình nhỏ để căn chỉnh:

```html
<div class="huy-hieu">
  <img src="/icons/check.svg" alt="" width="20" height="20">
  <span>Đã xác minh</span>
</div>
```

Đây chỉ là một nhóm phục vụ trình bày; không có chủ đề tài liệu riêng. `alt=""` hợp lý khi hình dấu kiểm chỉ trang trí và chữ "Đã xác minh" đã truyền đạt thông tin cần thiết.

### 2.1. Danh sách không cần một section cho mỗi mục

Nếu có danh sách bài học, dùng cấu trúc danh sách:

```html
<section aria-labelledby="bai-hoc-title">
  <h2 id="bai-hoc-title">Danh sách bài học</h2>
  <ul>
    <li><a href="/html/structure">Cấu trúc tài liệu</a></li>
    <li><a href="/html/links">Liên kết</a></li>
    <li><a href="/html/forms">Biểu mẫu</a></li>
  </ul>
</section>
```

Mỗi `<li>` không cần section riêng khi chỉ có một liên kết và vài từ mô tả. Nếu từng mục là bài viết có thể đứng độc lập, có thể dùng `<article>` bên trong danh sách thích hợp.

## 3. Đặt tiêu đề đúng cấp

`<h1>` đến `<h6>` thể hiện **cấp bậc thông tin**, không phải các kích thước chữ có sẵn để lựa chọn tùy ý.

Ví dụ cấu trúc:

```text
h1  Học HTML
 ├─ h2  Mục tiêu
 ├─ h2  Chương trình
 │   ├─ h3  Cấu trúc tài liệu
 │   └─ h3  Biểu mẫu
 └─ h2  Đăng ký
```

HTML tương ứng:

```html
<main>
  <h1>Học HTML</h1>

  <section>
    <h2>Mục tiêu</h2>
    <p>Hiểu các thành phần cơ bản của tài liệu.</p>
  </section>

  <section>
    <h2>Chương trình</h2>

    <section>
      <h3>Cấu trúc tài liệu</h3>
      <p>Tìm hiểu html, head và body.</p>
    </section>

    <section>
      <h3>Biểu mẫu</h3>
      <p>Gắn nhãn và xác thực cơ bản.</p>
    </section>
  </section>

  <section>
    <h2>Đăng ký</h2>
    <p>Gửi thông tin tham gia.</p>
  </section>
</main>
```

**Không dựa vào cách lồng section để tự suy ra cấp heading.** Thuật toán outline HTML từng được nhắc đến trong tài liệu kỹ thuật không được các trình duyệt và công nghệ hỗ trợ thực hiện như cơ chế tự động đáng tin cậy. Một `<h1>` bên trong section con không tự trở thành heading cấp ba. Hãy chọn cấp h1/h2/h3 một cách tường minh.

Một số thực hành tốt:

- Thông thường dùng `<h1>` cho chủ đề chính của trang, `<h2>` cho mục lớn và `<h3>` cho mục con.
- Không nhảy từ `<h2>` tới `<h5>` chỉ vì muốn cỡ chữ nhỏ hơn; dùng CSS cho trình bày.
- Đặt tiêu đề cụ thể, ví dụ "Thời gian và địa điểm" thay vì "Thông tin khác".
- Để người dùng duyệt theo heading, không cần biến tất cả section thành vùng region riêng.

## 4. Section có tên và vùng region trong cây tiếp cận

Trình duyệt chuyển thông tin từ DOM thành **cây tiếp cận (accessibility tree)** để hỗ trợ trình đọc màn hình và các công cụ liên quan. Một `<section>` **có tên có thể tiếp cận** thường được ánh xạ thành một vùng (region landmark). Section không có tên thường không được công bố thành một landmark region riêng.

So sánh:

```html
<!-- Có heading để duyệt theo tiêu đề, nhưng chưa đặt tên cho region. -->
<section>
  <h2>Điều kiện tham gia</h2>
  <p>Người học cần biết sử dụng trình duyệt.</p>
</section>

<!-- Có heading và tên section lấy từ heading. -->
<section aria-labelledby="dieu-kien-title">
  <h2 id="dieu-kien-title">Điều kiện tham gia</h2>
  <p>Người học cần biết sử dụng trình duyệt.</p>
</section>
```

`aria-labelledby="dieu-kien-title"` tham chiếu phần tử có `id="dieu-kien-title"`. Tên có thể tiếp cận của section được lấy từ nội dung heading.

Phân biệt hai cách điều hướng:

- **Duyệt bằng tiêu đề:** người dùng công nghệ hỗ trợ có thể đi qua các h1/h2/h3 ở cả hai ví dụ.
- **Duyệt bằng landmark:** với section được đặt tên, người dùng có thể nhận ra vùng "Điều kiện tham gia" như một region trên những trình duyệt/công nghệ hỗ trợ tương thích.

Các nguyên tắc:

1. `aria-labelledby` không thay thế heading hiển thị. Nên có tiêu đề thật và tham chiếu vào tiêu đề đó.
2. `aria-label` có thể đặt tên trực tiếp nếu thực sự cần, nhưng khi đã có heading hiển thị, `aria-labelledby` thường giúp hai tên luôn trùng nhau.
3. Chỉ đặt tên những section đủ **quan trọng** để xuất hiện trong danh sách landmark. Nếu mọi mục nhỏ đều là một vùng, danh sách landmark sẽ rối.
4. Không cần thêm `role="region"` vào một section đã có tên phù hợp; đây thường là thông tin vai trò dư thừa.
5. ID được tham chiếu phải tồn tại và duy nhất trong tài liệu. Nếu viết sai tên ID, tên vùng có thể không đúng như mong đợi.

**Chú ý:** Chỉ đặt một heading bên trong `<section>` **không tự động** khiến section có tên từ heading đó. Khi thực sự muốn một region được gọi tên rõ ràng, dùng liên kết `aria-labelledby` như ví dụ.

## 5. Trang hoàn chỉnh: các nhóm nội dung có tiêu đề

Ví dụ này tạo một trang giới thiệu khóa học. Mục lục liên kết tới từng section bằng `href="#..."`, bảng dùng ngữ nghĩa hàng/cột, biểu mẫu dùng nhãn và phương thức gửi HTTP thông thường.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Mục tiêu, lịch học và đăng ký khóa HTML cơ bản.">
  <title>Khóa học HTML – Mục tiêu, lịch học và đăng ký</title>
  <link rel="stylesheet" href="/assets/course.css">
  <script src="/assets/course.js" defer></script>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung chính</a>

  <header>
    <p>Trung tâm học web</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/khoa-hoc">Các khóa học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Khóa HTML cơ bản</h1>
    <p>Học cách xây dựng tài liệu dễ đọc và dễ tiếp cận.</p>

    <nav aria-label="Mục lục khóa học">
      <ul>
        <li><a href="#muc-tieu">Mục tiêu</a></li>
        <li><a href="#lich-hoc">Lịch học</a></li>
        <li><a href="#dang-ky">Đăng ký</a></li>
      </ul>
    </nav>

    <section id="muc-tieu" aria-labelledby="muc-tieu-title">
      <h2 id="muc-tieu-title">Mục tiêu</h2>
      <ul>
        <li>Viết HTML theo ngữ nghĩa.</li>
        <li>Hiểu vai trò của tiêu đề và liên kết.</li>
        <li>Thao tác biểu mẫu bằng bàn phím.</li>
      </ul>
    </section>

    <section id="lich-hoc" aria-labelledby="lich-hoc-title">
      <h2 id="lich-hoc-title">Lịch học</h2>
      <table>
        <caption>Lịch học dự kiến</caption>
        <thead>
          <tr>
            <th scope="col">Buổi</th>
            <th scope="col">Chủ đề</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">1</th>
            <td>Cấu trúc trang</td>
          </tr>
          <tr>
            <th scope="row">2</th>
            <td>Biểu mẫu và khả năng tiếp cận</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section id="dang-ky" aria-labelledby="dang-ky-title">
      <h2 id="dang-ky-title">Đăng ký</h2>
      <p>Nhập email để gửi yêu cầu tham gia.</p>
      <form action="/dang-ky" method="post">
        <label for="email">Email (bắt buộc)</label>
        <input id="email" name="email" type="email"
               autocomplete="email" required>
        <button type="submit">Gửi đăng ký</button>
      </form>
    </section>
  </main>

  <footer>
    <p>Thông tin hỗ trợ khóa học.</p>
  </footer>
</body>
</html>
```

Những ý quan trọng:

- `<main>` chứa nội dung chính; `<h1>` xác định chủ đề toàn trang.
- Ba section có **ba chủ đề**, ba heading `<h2>`, và ba tên vùng lấy từ heading qua `aria-labelledby`.
- Mục lục dùng `<nav>`, với các liên kết phân đoạn tới ID của section; không cần JavaScript để tìm đích liên kết.
- Bảng có `<caption>` và tiêu đề `<th scope>` giúp xác định quan hệ dữ liệu.
- Form có `<label>`, `id`, `name`, `action` và `method`, vì vậy người dùng có thể gửi yêu cầu bằng HTML. Máy chủ phải có endpoint `POST /dang-ky` thật và xác thực dữ liệu.
- Nếu hai tệp `/assets/course.css` và `/assets/course.js` không tồn tại hoặc tải lỗi, nội dung chính vẫn có trong HTML. Để triển khai đầy đủ, các địa chỉ liên kết và endpoint trong ví dụ phải được cung cấp trên máy chủ.

### 5.1. Phân biệt ID của vùng và ID của tiêu đề

```html
<section id="hoi-dap" aria-labelledby="hoi-dap-title">
  <h2 id="hoi-dap-title">Câu hỏi thường gặp</h2>
  <p>Các giải đáp cho người mới bắt đầu.</p>
</section>
```

Trong ví dụ, `id="hoi-dap"` làm **đích của liên kết** `href="#hoi-dap"`. Còn `id="hoi-dap-title"` được `aria-labelledby` tham chiếu để **đặt tên cho section**.

Không phải lúc nào cũng cần hai ID. Nếu mục lục chỉ cần liên kết trực tiếp tới tiêu đề, có thể đặt ID trên heading và tham chiếu cùng ID trong `aria-labelledby`. Điều quan trọng là các ID thực sự có nghĩa và không bị trùng.

Liên kết phân đoạn thường giúp trình duyệt cuộn tới đích. Việc focus sau khi chuyển vị trí có thể khác nhau tùy trình duyệt và công nghệ hỗ trợ; không nên coi liên kết `href="#..."` tương đương với việc lập trình chuyển focus khi xử lý các tương tác phức tạp.

## 6. Section lồng nhau và chủ đề con

Khi một phần lớn chứa các chủ đề nhỏ hơn, có thể lồng section:

```html
<article>
  <h1>Hướng dẫn biểu mẫu HTML</h1>

  <section aria-labelledby="tao-form">
    <h2 id="tao-form">Tạo biểu mẫu</h2>
    <p>Bắt đầu bằng form và những trường có nhãn.</p>

    <section>
      <h3>Trường nhập văn bản</h3>
      <p>Dùng label liên kết với input qua for và id.</p>
    </section>

    <section>
      <h3>Nhóm lựa chọn</h3>
      <p>Dùng fieldset và legend cho các điều khiển liên quan.</p>
    </section>
  </section>

  <section aria-labelledby="xu-ly">
    <h2 id="xu-ly">Xử lý dữ liệu</h2>
    <p>Kiểm tra dữ liệu tại cả trình duyệt và máy chủ.</p>
  </section>
</article>
```

`<article>` phù hợp vì bài hướng dẫn có thể đứng độc lập; section chia bài thành các chủ đề. Hai section nhỏ dưới "Tạo biểu mẫu" không nhất thiết cần `aria-labelledby` vì người dùng đã có thể duyệt bằng `<h3>` và việc tạo thêm nhiều landmark có thể gây nhiễu.

Tránh lồng nhiều section chỉ vì muốn hai lớp màu nền:

```html
<!-- Hai section nhưng chỉ một chủ đề: không cần thiết. -->
<section class="nen">
  <section class="khung">
    <h2>Lịch học</h2>
    <p>Học vào hai buổi mỗi tuần.</p>
  </section>
</section>
```

Nên giữ một section có chủ đề "Lịch học" và dùng `<div>` hoặc CSS nếu thật sự cần lớp bọc trình bày.

## 7. Section, DOM và khả năng hoạt động cơ bản

Trình duyệt phân tích mã HTML và tạo **DOM (Document Object Model)**. Các thẻ `<main>`, `<section>`, `<h2>` và nội dung của chúng trở thành các nút trong cây DOM. CSS định dạng cách hiển thị; JavaScript có thể truy vấn hoặc thay đổi các nút.

Ví dụ:

```javascript
const sectionLichHoc = document.querySelector("#lich-hoc");

if (sectionLichHoc) {
  const tieuDe = sectionLichHoc.querySelector("h2");
  console.log(tieuDe?.textContent);
}
```

Đoạn JavaScript chỉ **đọc** DOM; sự tồn tại của nội dung và liên kết mục lục không phụ thuộc vào script này. Khi dùng `<script src="..." defer>` trong ví dụ đầy đủ, trình duyệt có thể tiếp tục phân tích HTML trong lúc tải script và chạy script sau khi phân tích tài liệu xong.

| Tình huống | Khả năng sử dụng cần giữ |
| --- | --- |
| CSS không tải | Tiêu đề, đoạn văn, danh sách, liên kết, bảng và biểu mẫu vẫn hiển thị theo kiểu mặc định. |
| JavaScript không tải | Các section có nội dung sẵn từ HTML, liên kết mục lục vẫn đi tới đích, biểu mẫu có thể gửi yêu cầu thông thường. |
| Hình ảnh minh họa tải lỗi | Văn bản thay thế `alt` cần truyền đạt thông tin quan trọng của ảnh; heading của section vẫn tồn tại bằng chữ. |
| Mạng chậm | Nội dung HTML có thể được phân tích dần khi nhận dữ liệu; CSS vẫn có thể ảnh hưởng thời điểm hiển thị thực tế. |
| Máy chủ xử lý biểu mẫu không hoạt động | Form không thể hoàn tất giao dịch; cần phản hồi lỗi và khả năng thử lại. Ngữ nghĩa section không thay thế xử lý phía máy chủ. |

Để người dùng đọc được nội dung thiết yếu khi script lỗi, nên có phần nội dung chính trong HTML ban đầu hoặc một luồng truy cập HTML phù hợp. Nếu nội dung được tải bất đồng bộ, hãy cung cấp chỉ dẫn/tiêu đề và thông báo lỗi rõ ràng.

### 7.1. Thứ tự mã nguồn quan trọng hơn vị trí nhìn thấy

CSS Grid, Flexbox hoặc thuộc tính `order` có thể thay đổi vị trí hiển thị nhưng **không tự đổi thứ tự DOM**. Trình đọc màn hình và thứ tự Tab thường dựa trên thứ tự phần tử trong mã nguồn. Vì vậy, tổ chức các section theo thứ tự đọc hợp lý trước khi áp dụng CSS. Tránh dùng `tabindex` dương để cố sửa thứ tự bàn phím do bố cục đảo ngược.

## 8. Khả năng tiếp cận không chỉ nằm ở thẻ section

Một trang có section đúng ngữ nghĩa vẫn có thể khó sử dụng nếu các yếu tố khác chưa đáp ứng:

- **Heading:** chọn cấp hợp lý và văn bản mô tả đúng chủ đề.
- **Landmark:** chỉ tạo tên vùng cho các section đáng kể, tránh tên trùng nhau hoặc quá nhiều vùng nhỏ.
- **Liên kết:** dùng văn bản có mục đích, ví dụ "Đến lịch học" thay vì nhiều liên kết đều ghi "Xem".
- **Bàn phím:** `<section>` không tự nhận focus hay hoạt động như nút. Dùng phần tử tương tác thực sự nếu cần tương tác.
- **Biểu mẫu:** dùng nhãn `<label>`, nhóm `<fieldset>` và thông báo lỗi dễ hiểu.
- **Đa phương tiện:** ảnh có ý nghĩa cần `alt`; video quan trọng cần phụ đề hoặc bản chép lời phù hợp.
- **Giao diện:** kiểm tra khi zoom, ở màn hình hẹp và khi CSS bị chặn; nội dung không bị che hoặc mất thứ tự đọc.

Ví dụ về câu hỏi mở/đóng trong một section:

```html
<section aria-labelledby="cau-hoi-title">
  <h2 id="cau-hoi-title">Câu hỏi thường gặp</h2>
  <details>
    <summary>Có cần biết lập trình trước không?</summary>
    <p>Không. Khóa học bắt đầu từ HTML cơ bản.</p>
  </details>
</section>
```

Section đặt chủ đề; `<details>` và `<summary>` tạo tương tác mở/đóng có sẵn của trình duyệt. Đừng gắn `onclick` lên cả section rồi giả định nó trở thành nút có thể dùng bằng bàn phím.

## 9. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đổi mọi `<div>` thành `<section>` | Nhiều nhóm không có chủ đề rõ ràng | Dùng section cho nội dung theo chủ đề, div cho lớp bọc bố cục. |
| Dùng section cho menu chính | Thiếu phần tử chuyên biệt cho điều hướng | Dùng `<nav>`. |
| Mỗi thẻ nhỏ đều có section được đặt tên | Danh sách region landmark trở nên quá dài | Chỉ đặt tên các vùng lớn cần duyệt; dùng danh sách cho nhiều mục đồng loại. |
| Các section lồng nhau đều dùng `<h1>` | Không có cấp tiêu đề đáng tin cậy khi duyệt | Chọn h1/h2/h3 theo cấu trúc thực tế. |
| `aria-labelledby` tham chiếu ID không tồn tại | Tên vùng không được lấy đúng | Kiểm tra ID và tính duy nhất. |
| Dùng `aria-label` khác tiêu đề hiển thị | Tên công bố không nhất quán với tên người dùng nhìn thấy | Ưu tiên tham chiếu heading qua `aria-labelledby`. |
| Dùng section cho nhóm radio thay `<fieldset>` | Người dùng khó nhận biết tên chung của nhóm điều khiển | Dùng fieldset/legend. |
| CSS đảo các section theo hình thức | Thứ tự đọc và Tab không khớp bố cục | Sắp xếp HTML theo logic trước. |
| Toàn bộ nội dung section chỉ được tạo từ script | Khi script lỗi, nội dung có thể biến mất | Cung cấp nội dung cốt lõi trong HTML hoặc phương án dự phòng phù hợp. |

## 10. Bài thực hành

**Tình huống:** Xây dựng trang "Học HTML trong 4 buổi" gồm giới thiệu, "Mục tiêu" (ba gạch đầu dòng), "Lộ trình" (hai chủ đề con "Cấu trúc tài liệu" và "Biểu mẫu"), "Câu hỏi thường gặp" (một mục có thể mở/đóng) và "Đăng ký" (biểu mẫu email). Trang phải giữ được nội dung và điều hướng khi CSS/JavaScript không tải. Giả định máy chủ có endpoint `POST /dang-ky`.

**Yêu cầu:**

1. Viết tài liệu đầy đủ với `<!doctype html>`, `<html lang="vi">`, `<head>`, `<title>` và một `<main>`.
2. Dùng một heading `<h1>` cho trang, `<h2>` cho các phần lớn và `<h3>` cho hai chủ đề con của "Lộ trình".
3. Dùng section cho các nhóm thật sự có chủ đề; đặt tên cho những section lớn quan trọng bằng `aria-labelledby` trỏ tới heading.
4. Tạo mục lục `<nav>` với liên kết `href="#..."` đến các section; tất cả ID phải tồn tại và duy nhất.
5. Dùng `<details>/<summary>` trong FAQ; trong form dùng `<label>`, `name`, `type="email"`, `required`, nút gửi và `action`.
6. Thử chỉ dùng bàn phím, tắt JavaScript và CSS; kiểm tra heading và các vùng region bằng công cụ tiếp cận nếu có.

### Gợi ý tự đối chiếu

- Mục lục là điều hướng nên dùng `<nav>`, không dùng section để thay thế.
- Section "Lộ trình" có thể có hai section con chứa `<h3>`; không nhất thiết đặt tên landmark cho cả hai mục con.
- Các section lớn có cấu trúc `<section aria-labelledby="id-heading">` cùng heading `<h2 id="id-heading">...`. Đây là tên vùng bổ sung, không thay heading.
- Khi không bật CSS, toàn bộ nội dung cần đọc hợp lý theo thứ tự nguồn. Khi không bật JavaScript, các liên kết phân đoạn, details và form HTML vẫn có chức năng cơ bản.
- Nếu form không thể gửi được dù HTML hợp lệ, cần kiểm tra phía máy chủ; section không xử lý yêu cầu HTTP.

### Câu hỏi tự kiểm tra

1. Một trang có ba hộp dùng để căn cột nhưng chỉ có một chủ đề. Có nên đổi cả ba div thành section không?
2. Khi nào `<article>` phù hợp hơn section?
3. Một section có h2 nhưng không có `aria-labelledby`. Người dùng có thể duyệt h2 không? Section có chắc là region landmark không?
4. Lồng một section bên trong section khác có tự động thay đổi cấp của h1 thành h3 không?
5. Vì sao dùng `<fieldset><legend>` cho nhóm radio lại chính xác hơn chỉ dùng section?
6. Nếu nội dung chính chỉ được chèn bởi JavaScript thì điều gì xảy ra khi script tải lỗi?

**Đối chiếu nhanh:** (1) Không, nếu chỉ là bố cục thì div phù hợp. (2) Article cho nội dung tự đứng độc lập; section cho phần theo chủ đề trong một tài liệu. (3) Heading vẫn duyệt được; section không chắc được công bố như region nếu không có tên. (4) Không, phải chọn cấp heading thật. (5) Fieldset và legend truyền đạt tên chung của nhóm điều khiển. (6) Nội dung có thể mất hoàn toàn, nên ưu tiên HTML chứa nội dung nền tảng hoặc một phương án HTML dự phòng.

**Ghi nhớ:** Dùng `<section>` khi bạn có một **nhóm nội dung theo chủ đề, thường có tiêu đề**. Chọn đúng phần tử, cấp heading và tên vùng khi cần; giữ thứ tự DOM hợp lý và nội dung chính trong HTML để trang vẫn có giá trị khi tài nguyên tải chậm hoặc gặp lỗi.

