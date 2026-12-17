# Hoàn thiện tài liệu HTML qua validator và kiểm tra khả năng tiếp cận

Một trang HTML có thể mở được trong trình duyệt mà vẫn chứa nhiều lỗi: thẻ lồng sai khiến parser tự sửa cây DOM, tiêu đề không phản ánh cấu trúc nội dung, bảng thiếu quan hệ hàng/cột, liên kết chỉ dùng được bằng chuột, biểu mẫu không có nhãn đúng, hoặc thông báo lỗi chỉ hiển thị bằng màu. Vì vậy, **hoàn thiện một tài liệu HTML** không dừng ở việc nhìn thấy giao diện “đúng mẫu”. Cần **kiểm tra cú pháp, ngữ nghĩa, hành vi và khả năng tiếp cận**, rồi sửa lỗi và kiểm tra lại theo hành trình người dùng.

Trong mô-đun **WEB_HTML**, người học xây dựng tài liệu có ngữ nghĩa và dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi mạng chậm hoặc có lỗi. Chương **Mẫu trang và thực hành** đưa những kiến thức đó vào một dự án nhỏ: **kiểm tra, sửa và bàn giao trang giới thiệu buổi học HTML**.

Bài học hướng dẫn dùng **HTML validator**, công cụ phân tích khả năng tiếp cận và **kiểm tra thủ công theo nhiệm vụ**. Các đoạn code, dữ liệu và URL bên dưới là ví dụ tự chứa để thực hành; **không có khẳng định rằng các công cụ đã thực sự được chạy trên một website bên ngoài**.

> **Kết quả mong muốn:** Một tài liệu HTML có cấu trúc hợp lệ, nội dung rõ, điều khiển native, tên truy cập chính xác, tương tác bằng bàn phím, thông tin thay thế khi ảnh hoặc script lỗi, và **báo cáo kiểm tra có phạm vi, bằng chứng, giới hạn cụ thể**. “Validator không báo lỗi” và “axe không thấy vi phạm” là bằng chứng hữu ích nhưng **không phải giấy chứng nhận mọi tiêu chí WCAG đều đạt**.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Xác định **tiêu chí hoàn thiện** cho một trang HTML từ yêu cầu nội dung và hành trình người dùng.
2. Dùng **Nu HTML Checker** hoặc validator phù hợp để phát hiện lỗi cú pháp, phần tử lồng không hợp lệ, thuộc tính/ID sai và những trường hợp parser tự sửa HTML.
3. Phân biệt **HTML nguồn**, **DOM thực tế trong Elements** và **accessibility tree** mà công nghệ hỗ trợ có thể nhận.
4. Kết hợp công cụ tự động như **axe-core/axe DevTools**, **Lighthouse** và **DevTools** mà không đánh đồng kết quả quét với khả năng sử dụng thực tế.
5. Sửa cấu trúc **`doctype`, `html lang`, `head`, `title`, heading, navigation, main, link, figure, table và form**.
6. Kiểm tra **tên truy cập, mô tả ảnh, caption/bảng, nhãn trường, thông báo lỗi và thành phần tương tác bằng bàn phím**.
7. Kiểm tra thủ công với **Tab, Shift+Tab, Enter, Space**, dấu focus, phóng to, viewport hẹp và công nghệ hỗ trợ.
8. Mô phỏng tình huống **ảnh/video không tải, CSS/JS lỗi, mạng chậm, server trả lỗi**, bảo đảm nội dung chính vẫn có đường tiếp cận.
9. Tạo **ma trận kiểm thử**, ticket có bước tái hiện và quy trình kiểm lại sau khi sửa.
10. Hoàn thiện **một trang HTML mẫu chạy độc lập để xem nội dung** và nêu rõ các tính năng cần server mới kiểm tra được từ đầu đến cuối.

## 2. Bài toán dự án và những điều kiện phải bảo toàn

Nhóm học tập muốn công bố trang giới thiệu **Workshop HTML có ngữ nghĩa**. Người truy cập cần:

- Đọc được tiêu đề, mô tả và **lịch ba hoạt động** của workshop.
- Tìm thấy link **“Xem nội dung chương trình”** và dùng được bằng bàn phím.
- Hiểu sơ đồ cấu trúc HTML dù không nhìn thấy hình.
- Điền email để yêu cầu nhận tài liệu; có hướng dẫn và thông báo nếu dữ liệu không hợp lệ.
- Nhận phản hồi đúng từ server sau khi gửi, hoặc biết có sự cố và cách thử lại.
- Sử dụng trang trên màn hình nhỏ và khi phóng to mà không mất nội dung thiết yếu.
- Tiếp tục đọc và điều hướng khi tài nguyên mạng tải chậm hoặc JavaScript phụ bị lỗi.

### 2.1. Dữ liệu cố định của workshop

| Hạng mục | Dữ liệu minh họa |
| --- | --- |
| Mã dự án | `WEBHTML-PAGE-01` |
| Tên sự kiện | Workshop HTML có ngữ nghĩa |
| Chủ đề 1 | Cấu trúc tài liệu — **30 phút** |
| Chủ đề 2 | Liên kết và bảng — **45 phút** |
| Chủ đề 3 | Biểu mẫu và khả năng tiếp cận — **45 phút** |
| Đường dẫn hướng dẫn | `/chuong-trinh` |
| Endpoint nhận yêu cầu tài liệu | `POST /dang-ky` |
| Email hợp lệ dùng thử | `hocvien@example.test` |
| Email sai định dạng | `email-sai` |
| Đầu ra khi thành công | Trang có heading `Yêu cầu đã được ghi nhận` |
| Đầu ra khi lỗi server | Thông báo `Chưa gửi được yêu cầu` và đường thử lại |

Các URL `/chuong-trinh`, `/dang-ky` và `example.test` chỉ mô tả **hợp đồng hệ thống giả định**. Nếu mở file `.html` trực tiếp trong trình duyệt, có thể xem nội dung, đi qua liên kết nội trang và kiểm tra HTML constraint validation; **không thể tuyên bố form POST đã hoàn thành nghiệp vụ khi chưa có server xử lý**.

### 2.2. Tiêu chí chấp nhận ở mức dự án

| Mã | Điều kiện chấp nhận | Bằng chứng dự kiến |
| --- | --- | --- |
| `AC-01` | Có `<!doctype html>`, ngôn ngữ trang, title, charset và viewport phù hợp. | HTML nguồn; validator. |
| `AC-02` | Cấu trúc heading, landmark và thứ tự nội dung dễ hiểu. | Source/DOM, danh sách heading và kiểm tra thủ công. |
| `AC-03` | Link là `a[href]` có tên rõ và đích hợp lý. | DOM, Tab/Enter, xác nhận URL đích. |
| `AC-04` | Bảng lịch có caption và tiêu đề cột/hàng đúng. | HTML, accessibility tree, kiểm tra bảng. |
| `AC-05` | Hình minh họa có văn bản tương đương đúng mục đích. | Đối chiếu hình, tiêu đề/mô tả và kiểm tra đọc nội dung. |
| `AC-06` | Form dùng `label`/`id` đúng, có kiểm tra email và nút submit thật. | Validator, accessibility tree, thao tác form. |
| `AC-07` | Lỗi nhập liệu và phản hồi server có thể hiểu, không báo thành công giả. | Thử dữ liệu sai, server test và thông báo lỗi. |
| `AC-08` | Có dấu focus, thao tác bàn phím và thứ tự focus hợp lý. | Kiểm tra thủ công qua toàn bộ hành trình. |
| `AC-09` | Không mất chữ/tác vụ khi màn hình hẹp, phóng to hoặc ảnh/CSS/JS lỗi. | Viewport, zoom, Network request blocking. |
| `AC-10` | Báo cáo phân biệt **đã kiểm, chưa kiểm và giới hạn**. | Ma trận test, issue và bằng chứng. |

**Phạm vi bài học:** Tập trung vào việc **hoàn thiện tài liệu HTML**. Nội dung backend như xác thực đăng ký, chống spam, lưu email, bảo mật cookie và vận hành server cần được triển khai và kiểm thử riêng; không giả định nó đã tồn tại.

## 3. Validator, kiểm tra tự động và kiểm tra thủ công trả lời các câu hỏi khác nhau

Ba nhóm kiểm tra thường bị gộp thành một:

| Nhóm | Câu hỏi chính | Ví dụ phát hiện | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **HTML validator** | Source có tuân thủ cấu trúc/quy tắc HTML không? | ID trùng, phần tử lồng sai, thuộc tính không hợp lệ. | Nội dung dễ hiểu, link đúng nghiệp vụ. |
| **Kiểm tra trợ năng tự động** | Trong DOM/trạng thái hiện tại có lỗi thuộc tập rule mà công cụ kiểm tra được không? | Input thiếu tên, tham chiếu ARIA không tồn tại, một số tương phản màu. | Toàn bộ WCAG đã đạt, alt mô tả đúng ý hoặc Tab đi hợp lý. |
| **Kiểm tra thủ công theo hành trình** | Người dùng có hiểu, thao tác và hoàn thành mục tiêu không? | Link có tên đúng nhưng dẫn sai, thông báo thành công giả, focus bị mất. | Không tự thay phép phân tích cú pháp toàn tài liệu. |

### 3.1. Vì sao một kết quả “pass” chưa đủ?

```html
<button type="button">Đăng ký</button>
```

Đoạn này có thể **hợp lệ về HTML**, và button native có tên truy cập từ text. Nhưng nếu nó nằm trong form mà không có JavaScript xử lý, `type="button"` **không tự gửi form**. Người dùng bấm mà tác vụ không hoàn tất.

Một trường hợp khác:

```html
<img src="dom-tree.svg" alt="Hình ảnh">
```

Thuộc tính `alt` tồn tại, nhưng không cho biết sơ đồ có những thành phần nào. **Một số phép quét tự động sẽ không thể nhận ra mô tả quá chung**. Phải đối chiếu hình với ngữ cảnh và mục đích người đọc.

### 3.2. Tư duy kiểm tra theo vòng lặp

```mermaid
flowchart TD
  A["Định nghĩa mục tiêu người dùng"] --> B["Kiểm tra HTML nguồn với validator"]
  B --> C["Sửa lỗi cấu trúc/thuộc tính"]
  C --> D["Mở trang, xem DOM và accessibility tree"]
  D --> E["Chạy audit tự động ở trạng thái phù hợp"]
  E --> F["Kiểm tra thủ công: đọc, bàn phím, form, zoom"]
  F --> G["Thử tài nguyên lỗi, mạng chậm, server lỗi"]
  G --> H{"Đạt tiêu chí chấp nhận?"}
  H -->|Chưa| I["Ghi lỗi, sửa nguồn và chạy hồi quy"]
  I --> B
  H -->|Đạt| J["Ghi báo cáo có phạm vi và giới hạn"]
```

Đây là **quy trình dự án được đề xuất**, không phải một thuật toán bắt buộc của trình duyệt hay validator.

## 4. Phiên bản đầu có lỗi: mã thực hành để tự tìm vấn đề

Hãy đọc source sau trước khi xem bảng gợi ý và bản sửa. Đây là **file minh họa cố ý chứa nhiều vấn đề**, không phải mẫu nên đưa lên production.

### 4.1. `index-broken.html`

```html
<!doctype html>
<html>
  <head>
    <meta charset="utf-8">
    <title>Workshop HTML</title>
    <style>
      body { font-family: Arial, sans-serif; }
      .link-like { color: blue; text-decoration: underline; }
      .error { color: red; }
      button:focus { outline: none; }
    </style>
  </head>
  <body>
    <div class="header">
      <span class="link-like"
            onclick="location.href='/chuong-trinh'">
        Xem nội dung chương trình
      </span>
    </div>

    <div class="content">
      <h1>Workshop HTML có ngữ nghĩa</h1>
      <h3>Lịch hoạt động</h3>
      <p>
        Học cấu trúc và tương tác HTML.
        <div class="tip">Phù hợp cho người mới học.</div>
      </p>

      <table>
        <tr><td>Chủ đề</td><td>Thời lượng</td></tr>
        <tr><td>Cấu trúc tài liệu</td><td>30 phút</td></tr>
        <tr><td>Liên kết và bảng</td><td>45 phút</td></tr>
        <tr><td>Biểu mẫu và khả năng tiếp cận</td>
            <td>45 phút</td></tr>
      </table>

      <img src="/images/structure.svg" alt="Hình ảnh">

      <h3>Nhận tài liệu</h3>
      <form action="/dang-ky" method="get">
        <label for="email">Email nhận tài liệu</label>
        <input id="contact" name="email" type="text">
        <input id="contact" name="copy" type="checkbox">
        <span>Gửi một bản sao</span>
        <button type="button" id="send">Gửi</button>
      </form>

      <p id="notice" class="error"></p>
    </div>

    <script>
      document.querySelector("#send")
        .addEventListener("click", () => {
          document.querySelector("#notice").textContent =
            "Đăng ký thành công!";
        });
    </script>
  </body>
</html>
```

### 4.2. Phân nhóm vấn đề trước khi sửa

Đừng chỉ viết “trang này không tốt”. Hãy phân nhóm để chọn công cụ thích hợp:

| Dấu hiệu trong phiên bản lỗi | Loại vấn đề | Cách kiểm tra nên phối hợp |
| --- | --- | --- |
| `<html>` không có `lang` | Thiếu khai báo ngôn ngữ tài liệu. | Validator/axe, xem DOM và đọc với AT. |
| Thiếu viewport metadata | Trải nghiệm responsive cần xem xét. | Source, mobile viewport, zoom. |
| `<p>` chứa `<div>` | Sai mô hình nội dung, parser có thể đóng `p` sớm. | Validator **và** Elements. |
| `h1` rồi `h3` | Cấu trúc heading có thể không phản ánh cấp nội dung. | Review nội dung, di chuyển danh sách heading. |
| `span onclick` giả link | Không có native link/focus/keyboard behavior. | Kiểm tra Tab/Enter, role/name. |
| Bảng toàn `td` | Không thể hiện rõ caption/header. | Kiểm tra bảng bằng người + accessibility tree. |
| `alt="Hình ảnh"` | Có alt nhưng thiếu thông tin thực của sơ đồ. | Đối chiếu hình/ý nghĩa với người đọc. |
| `for="email"` không khớp `id="contact"` | Label không gắn đúng input. | Validator/axe, click label, accessibility tree. |
| Hai `id="contact"` | ID không duy nhất, tham chiếu có thể mơ hồ. | Validator, kiểm tra DOM references. |
| Checkbox có text cạnh bên nhưng không có label | Người dùng có thể không biết tên checkbox. | Axe và kiểm tra đọc bằng AT. |
| Form GET nhận email | Email có thể bị đưa lên query URL khi gửi form. | Kiểm tra HTML, Network, chính sách dữ liệu. |
| Nút `type="button"` | Không gửi form native. | Kiểm tra click/Enter và request thực. |
| Script báo thành công ngay | Thông báo sai dù không có request server. | Kiểm tra chức năng theo hành trình. |
| `button:focus { outline: none }` | Nguy cơ mất chỉ báo focus. | Kiểm tra bằng bàn phím và CSS computed. |
| Chỉ có class `error` màu đỏ | Không tự thể hiện thông tin lỗi cần sửa. | Kiểm tra thông báo và tương phản thực. |

**Không mặc định mọi hàng trong bảng đều là thông báo cụ thể của Nu HTML Checker.** Validator chủ yếu xác minh quy tắc markup, còn ý nghĩa link, mức đủ chi tiết của alt hoặc hành vi server đòi hỏi kiểm tra khác.

## 5. Chạy HTML validator: từ cảnh báo tới nguyên nhân thật

**Nu HTML Checker** là điểm khởi đầu hữu ích để kiểm tra sự phù hợp của tài liệu HTML với các quy tắc được công cụ hỗ trợ. Hãy sử dụng nó **trước khi tối ưu màu sắc hoặc thêm JavaScript**, để tránh phải gỡ lỗi trên một cây DOM đã bị parser sửa khác với dự định.

### 5.1. Chọn đầu vào cho đúng môi trường

Các cách kiểm tra thường có:

1. **URL:** khi trang test đã được phục vụ từ web server và công cụ có thể truy cập.
2. **Tải file lên:** khi nội dung chỉ có sẵn dưới dạng một file HTML.
3. **Nhập trực tiếp source:** dán đoạn HTML hoặc tài liệu hoàn chỉnh để kiểm tra.

Với đoạn mã bài học, có thể dùng một trong hai cách sau cùng. **Không gửi HTML chứa token, dữ liệu khách hàng hoặc thông tin nội bộ nhạy cảm tới một website kiểm tra công khai**. Trong dự án có yêu cầu bảo mật, cần trình kiểm tra chạy trong phạm vi được cho phép.

### 5.2. Quy trình bảy bước

1. Lưu phiên bản lỗi thành `index-broken.html` trong khu vực thực hành của người học.
2. Mở [Nu HTML Checker](https://validator.w3.org/nu/) và chọn nguồn đầu vào phù hợp.
3. Chạy kiểm tra, **ghi nguyên văn thông báo và vị trí dòng** nếu công cụ cung cấp.
4. Xác định **source nào tạo lỗi**: viết tay, template server, thành phần được sinh từ framework, hay HTML đã được xử lý.
5. Sửa source: thí dụ đưa `div` ra ngoài `p`, đổi ID trùng, sửa `for`.
6. Chạy validator **lần nữa** sau khi sửa.
7. Mở trang trong browser, dùng **DevTools → Elements** để kiểm tra DOM đã hình thành đúng ý tác giả chưa.

Không có cơ sở để ghi “Validator PASS” nếu chưa thực sự chạy. Trong phiếu test, dùng trạng thái `NOT TESTED` khi chỉ đọc bài lý thuyết.

### 5.3. Một lỗi parser có thể đổi cây DOM

Trong source lỗi:

```html
<p>
  Học cấu trúc và tương tác HTML.
  <div class="tip">Phù hợp cho người mới học.</div>
</p>
```

Khi parse tài liệu `text/html`, trình duyệt xử lý `<div>` ở vị trí không hợp lệ bên trong `<p>` bằng cơ chế phục hồi; paragraph có thể bị **đóng sớm**, rồi thẻ `</p>` ở cuối không còn đóng node như tác giả tưởng.

Sửa thành:

```html
<p>Học cấu trúc và tương tác HTML.</p>
<p class="tip">Phù hợp cho người mới học.</p>
```

Việc trang cũ “nhìn có vẻ đúng” chỉ cho biết CSS che được một số biểu hiện; không chứng minh **cây DOM và mô hình nội dung** đúng.

### 5.4. ID và label: hai kiểm tra liên hệ nhau

Ví dụ lỗi:

```html
<label for="email">Email</label>
<input id="contact" type="email" name="email">
<input id="contact" type="checkbox" name="copy">
```

Có hai vấn đề độc lập:

- `for="email"` không tìm đúng phần tử `id="email"`.
- Hai node có cùng `id="contact"`; giá trị ID cần duy nhất trong document.

Sửa:

```html
<label for="email">Email</label>
<input id="email" type="email" name="email">

<label>
  <input id="copy" type="checkbox" name="copy" value="yes">
  Gửi một bản sao xác nhận
</label>
```

Sau sửa, kiểm tra thêm bằng **click vào label** và **tên truy cập trong accessibility tree**. Validator phát hiện một số dấu hiệu nhưng người dùng phải thực sự hiểu và thao tác được.

### 5.5. Không nhầm warning, error và yêu cầu nghiệp vụ

| Phát hiện | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Lỗi cú pháp/mô hình nội dung | `p` chứa `div`. | Sửa đúng phần tử và thứ tự HTML. |
| Trùng ID | Hai node `id="contact"`. | Đặt ID duy nhất, kiểm tra reference liên quan. |
| Thuộc tính không được hỗ trợ ở phần tử | Sử dụng sai thuộc tính dành riêng cho form. | Đọc đặc tả của phần tử tương ứng. |
| Cảnh báo về phương án viết | Công cụ đề xuất hướng sử dụng nhất quán. | Xem mức tác động và quyết định có căn cứ. |
| Lỗi hành vi không thuộc phạm vi validator | `button type="button"` không submit. | Kiểm tra hành trình và hợp đồng server. |
| Lỗi nội dung | Link “Đọc chương trình” dẫn sang route sai. | Đọc/nhấn link và so sánh yêu cầu. |

Không **xóa phần tử hoặc thêm ARIA tùy tiện chỉ để giảm số dòng báo lỗi**. Mỗi thay đổi phải bảo toàn ngữ nghĩa và chức năng mong muốn.

## 6. Kiểm tra source, DOM và accessibility tree

Sau khi HTML được browser nhận:

- **Source HTML/Network response** là mã được gửi tới parser trong lần tải.
- **DOM trong Elements** là cây hiện tại, đã được parser sửa lỗi hoặc JavaScript cập nhật.
- **Accessibility tree** phản ánh cách browser tính toán các vai trò, tên, trạng thái và quan hệ có thể được công nghệ hỗ trợ dùng.

Chúng có liên hệ nhưng **không hoàn toàn giống nhau**. Trình duyệt có thể ngầm thêm `tbody` vào bảng, đóng `p` sớm hoặc script tạo/xóa node sau khi tài liệu tải.

### 6.1. Kiểm tra DOM bảng thật

Giả sử source:

```html
<table id="schedule">
  <tr><th>Chủ đề</th><th>Thời lượng</th></tr>
  <tr><td>HTML</td><td>30 phút</td></tr>
</table>
```

Khi HTML parser xây dựng cây, thường sẽ có node `tbody` ngầm:

```text
table#schedule
└── tbody
    ├── tr
    └── tr
```

Một selector như `table > tr` sẽ không thấy các hàng ấy theo DOM thường gặp. Nếu muốn xác định cấu trúc chính xác, xem **Elements** và dùng selector phù hợp thay vì dựa vào source thụt lề.

### 6.2. Kiểm tra tên truy cập của nút

```html
<button type="button">
  <svg viewBox="0 0 20 20" aria-hidden="true">
    <circle cx="9" cy="9" r="5"></circle>
    <path d="M13 13 L18 18"></path>
  </svg>
</button>
```

Button icon-only phía trên có thể không có tên truy cập hữu ích. Cách sửa khi đó là tìm **tên mô tả hành động**:

```html
<button type="submit" aria-label="Tìm kiếm">
  <svg viewBox="0 0 20 20" aria-hidden="true">
    <circle cx="9" cy="9" r="5"></circle>
    <path d="M13 13 L18 18"></path>
  </svg>
</button>
```

Nhưng trong trang thực hành này, tốt hơn có thể đơn giản là:

```html
<button type="submit">Gửi yêu cầu tài liệu</button>
```

Button đã có tên từ text hiển thị, không cần `aria-label` thêm vào. Kiểm tra **role = button** và **name** trong accessibility panel là kiểm tra **cấu trúc được phơi bày**, còn việc gửi đúng request cần một bài test chức năng riêng.

### 6.3. Đọc các trạng thái sau tương tác

Một trang có thể đạt audit khi mới mở nhưng sai sau khi người dùng:

- Gửi form không hợp lệ.
- Mở phần `details` hoặc dialog.
- Chuyển tab nội dung.
- Nhận lỗi mạng và hiện thông báo.

Nếu ứng dụng tạo node mới sau tương tác, cần **kiểm tra lại DOM và accessibility tree trong trạng thái đó**. Chỉ quét trạng thái mặc định là chưa bao phủ hết hành trình.

## 7. Hoàn thiện ngữ nghĩa trang trước khi chỉnh hình thức

Một tài liệu đọc tốt cần **cấu trúc nội dung**, không chỉ có những hộp xếp đẹp bằng CSS.

### 7.1. Bộ khung tài liệu đúng

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Chương trình và thông tin đăng ký workshop HTML.">
    <title>Workshop HTML có ngữ nghĩa</title>
  </head>
  <body>
    <header>
      <nav aria-label="Điều hướng chính">
        <a href="#chuong-trinh">Chương trình</a>
        <a href="#dang-ky">Đăng ký</a>
      </nav>
    </header>
    <main>
      <h1>Workshop HTML có ngữ nghĩa</h1>
    </main>
  </body>
</html>
```

`lang="vi"` cho biết ngôn ngữ chính; `title` là tên tài liệu có ý nghĩa với browser/người dùng; `meta viewport` phù hợp với responsive. Các landmark `header`, `nav` và `main` giúp xác định khu vực nội dung.

Không nên dùng `role="main"` trên một `<div>` khi phần tử `<main>` native đáp ứng mục đích, hoặc thay mọi thành phần bằng `div` rồi xây lại semantics từ đầu.

### 7.2. Heading theo ý nghĩa

```html
<main>
  <h1>Workshop HTML có ngữ nghĩa</h1>

  <section aria-labelledby="chuong-trinh-heading">
    <h2 id="chuong-trinh-heading">Lịch hoạt động</h2>
  </section>

  <section aria-labelledby="dang-ky-heading">
    <h2 id="dang-ky-heading">Nhận tài liệu</h2>
  </section>
</main>
```

Hai section là hai nội dung ngang cấp dưới `h1`, nên dùng `h2`. Không chọn `h3` chỉ vì muốn kích thước chữ nhỏ: **CSS chịu trách nhiệm trình bày**, heading thể hiện phân cấp.

### 7.3. Link dùng native HTML

Phản ví dụ:

```html
<span onclick="location.href='/chuong-trinh'">
  Xem nội dung chương trình
</span>
```

Span không có native link semantics, không vào thứ tự Tab mặc định và không có hành vi Enter như anchor. Sửa:

```html
<a href="/chuong-trinh">Xem nội dung chương trình</a>
```

Link này hoạt động khi JavaScript bị chặn, nhưng endpoint `/chuong-trinh` **phải tồn tại** để điều hướng hoàn chỉnh. Trong một trang HTML độc lập, có thể dùng liên kết nội trang `href="#chuong-trinh"` để thực hành ngay không cần server.

### 7.4. Skip link phải có đích thật

```html
<a class="skip-link" href="#noi-dung-chinh">
  Bỏ qua điều hướng
</a>

<main id="noi-dung-chinh" tabindex="-1">
  <h1>Workshop HTML có ngữ nghĩa</h1>
</main>
```

Hãy kiểm tra bằng Tab rồi Enter: trình duyệt có chuyển đến nội dung không? Focus có rõ không? Dù `tabindex="-1"` không đưa main vào thứ tự Tab bình thường, nó có thể giúp điều khiển focus có chủ đích trong những tình huống cần thiết.

### 7.5. Vùng điều hướng cần nhãn có nghĩa

Nếu trang có nhiều `nav`, cần phân biệt mục đích, ví dụ “Điều hướng chính” và “Điều hướng tài liệu”. Không đặt nhãn giống hệt nhau cho nhiều landmark có nhiệm vụ khác nhau. Một `nav` chứa một hoặc nhiều link HTML đã có ngữ nghĩa; không cần thêm `role="navigation"` tùy tiện.

## 8. Hoàn thiện bảng và sơ đồ minh họa

### 8.1. Lịch hoạt động là bảng dữ liệu

Ba hoạt động và thời lượng thích hợp để diễn đạt bằng `table`:

```html
<table>
  <caption>Lịch ba hoạt động của workshop</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc tài liệu</th>
      <td>30 phút</td>
    </tr>
    <tr>
      <th scope="row">Liên kết và bảng</th>
      <td>45 phút</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu và khả năng tiếp cận</th>
      <td>45 phút</td>
    </tr>
  </tbody>
</table>
```

`caption` cho bảng một tên, `th scope="col"` xác định tiêu đề cột, `th scope="row"` xác định nhãn của từng hàng. Khi kiểm tra thủ công, **đọc từng hàng** xem người dùng có hiểu “45 phút” ứng với hoạt động nào không.

Không dùng `table` chỉ để bố trí các hộp; table thích hợp cho **dữ liệu có quan hệ hàng/cột**. Những layout thông thường dùng CSS.

### 8.2. Ảnh có thông tin cần văn bản thay thế có nghĩa

Ví dụ một ảnh tài liệu:

```html
<figure>
  <img
    src="/images/structure.svg"
    width="800"
    height="450"
    alt="Sơ đồ html gồm hai nhánh head và body;
         body chứa main là khu vực nội dung chính">
  <figcaption>
    Quan hệ phần tử trong cấu trúc HTML cơ bản.
  </figcaption>
</figure>
```

Khi ảnh là sơ đồ phức tạp hơn mô tả trên, có thể cần **đoạn giải thích hoặc bảng dữ liệu HTML** gần hình. Một chuỗi `alt="Hình ảnh"` không truyền được ý nghĩa của sơ đồ.

### 8.3. Ảnh trang trí không nên được đọc lặp

```html
<img
  src="/images/decorative-separator.svg"
  alt=""
  width="600"
  height="20">
```

Nếu hình chỉ là đường ngăn trang trí, `alt=""` là chủ đích đúng. Việc đánh giá **ảnh có vai trò thông tin hay trang trí** phải dựa trên ngữ cảnh, không chỉ kiểm tra “alt khác rỗng”.

### 8.4. Khi ảnh/video không tải

Với media:

```html
<video controls preload="metadata">
  <source src="/media/html-workshop.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/html-workshop.vi.vtt"
    srclang="vi"
    label="Tiếng Việt">
  Trình duyệt không hỗ trợ phát video HTML ở đây.
</video>

<p>
  <a href="/tai-lieu/ban-chep-video">
    Đọc bản chép nội dung video
  </a>.
</p>
```

Đây là **mẫu tùy chọn cần các file/route thật**; không có trong file HTML độc lập ở cuối bài. Validator có thể xem thuộc tính `track`, nhưng **không xác minh nội dung VTT được đồng bộ, chính xác hay transcript đầy đủ**. Phải phát video, bật phụ đề, đối chiếu nội dung, thử dùng bàn phím, và kiểm tra link transcript/đường thay thế khi nguồn media bị lỗi.

## 9. Hoàn thiện form: nhãn, hướng dẫn, ràng buộc và phản hồi trung thực

Form là nơi một tài liệu giới thiệu chuyển thành **hành trình có thao tác thật**. Vì vậy, không chỉ kiểm tra `input` và `button` có trong DOM, mà phải hỏi: người dùng có biết nhập gì, có sửa được lỗi và có biết server đã xử lý yêu cầu hay chưa?

### 9.1. Dùng HTML native và nhãn rõ

```html
<form action="/dang-ky" method="post">
  <label for="email">Email nhận tài liệu</label>
  <p id="email-help">
    Nhập email đang sử dụng. Đây là địa chỉ để gửi tài liệu.
  </p>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    aria-describedby="email-help"
    required>

  <label>
    <input name="copy" type="checkbox" value="yes">
    Gửi thêm bản sao xác nhận
  </label>

  <button type="submit">Gửi yêu cầu tài liệu</button>
</form>
```

Các chi tiết có tác dụng:

- `label[for]` liên kết đúng `id` của trường email.
- `type="email"` bật ràng buộc định dạng email của trình duyệt.
- `required` thể hiện trường bắt buộc.
- `autocomplete="email"` hỗ trợ nhập dữ liệu khi người dùng chọn.
- `aria-describedby` nối hướng dẫn bổ sung với trường; **không thay label**.
- Checkbox có tên truy cập qua nội dung `label` bao nó.
- Button `type="submit"` thực hiện đường gửi native.
- `method="post"` tránh việc email được đưa vào query chỉ vì dùng GET; vẫn cần HTTPS và xử lý an toàn ở server.

### 9.2. Bắt lỗi email trong trình duyệt

Với form trên:

```text
Giá trị trống             → valueMissing có thể true.
email-sai                 → typeMismatch có thể true.
hocvien@example.test      → typeMismatch thường false.
```

Trình duyệt có quyền hiển thị thông báo validation theo cách riêng. Nếu tự xây thông báo bằng JS, cần bảo đảm **cập nhật trạng thái, không mất focus và kiểm tra lại bằng bàn phím/công nghệ hỗ trợ**. Không suy luận rằng mọi chuỗi có dấu `@` đều là email hợp lệ theo nghiệp vụ; server luôn phải kiểm tra.

### 9.3. Phản hồi lỗi phải chỉ ra điều cần sửa

Một trạng thái lỗi được server render sau khi dữ liệu đã được xử lý có thể có dạng:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email nhận tài liệu</label>
  <p id="email-error">
    Email chưa đúng định dạng. Ví dụ: hocvien@example.test.
  </p>
  <input
    id="email"
    name="email"
    type="email"
    value="email-sai"
    aria-invalid="true"
    aria-describedby="email-error">
  <button type="submit">Thử gửi lại</button>
</form>
```

Đây là **markup một trạng thái lỗi cụ thể**, không phải mẫu lúc ban đầu và không phải cách tự phát hiện lỗi bằng `aria-invalid`. `aria-invalid="true"` báo trạng thái lỗi cho công nghệ hỗ trợ; nó **không tự tạo logic validation**. Khi lỗi được sửa, trạng thái cần được cập nhật phù hợp.

### 9.4. Xử lý phản hồi server

Hợp đồng minh họa cho endpoint:

```text
POST /dang-ky
  name: email
  value: hocvien@example.test

Nếu hợp lệ và hệ thống xử lý thành công:
  HTTP 303 See Other
  Location: /dang-ky/hoan-tat
  Trang đích: <h1>Yêu cầu đã được ghi nhận</h1>

Nếu dịch vụ tạm lỗi:
  HTTP 503 Service Unavailable
  Trang lỗi: <h1>Chưa gửi được yêu cầu</h1>
  Có hướng dẫn thử lại.
```

Đây chỉ là **hợp đồng server giả định cho việc kiểm thử**. Đoạn HTML client không tự cung cấp endpoint, không khẳng định có email đã gửi và không quyết định mọi chi tiết xác thực, CSRF hoặc lưu dữ liệu.

### 9.5. Đừng viết “thành công” chỉ vì người dùng click

Phản ví dụ:

```js
button.addEventListener("click", () => {
  status.textContent = "Đăng ký thành công!";
});
```

Đoạn này không kiểm tra request hoặc response. Nó có thể **nói dối người dùng** nếu server lỗi, mạng mất kết nối hoặc chưa hề có submit. Nếu cần JavaScript tăng cường, phải quản lý vòng đời request, validation, trạng thái pending/error/success và fallback; bài mẫu cuối chọn **native form** để giảm những phụ thuộc không cần thiết.

### 9.6. Trường hợp input rỗng và bị vô hiệu hóa

Đừng dùng `disabled` cho input rồi hy vọng dữ liệu vẫn tham gia việc gửi form: một control disabled thường không được submit trong form data. Tương tự, `readonly` khác `disabled` về khả năng gửi và tương tác. Khi muốn hiển thị trạng thái không chỉnh sửa, cần chọn đúng semantics và kiểm tra dữ liệu thực gửi bằng Network.

## 10. Kiểm tra bàn phím: hành trình không được phụ thuộc chuột

Một trang có thể vượt qua validator nhưng link giả hoặc nút không có dấu focus khiến một nhóm người dùng **không thể hoàn thành mục tiêu**.

### 10.1. Hành trình Tab tối thiểu

1. Tải lại trang; không click bằng chuột sau khi bắt đầu bài kiểm tra.
2. Nhấn **Tab** tới link “Bỏ qua điều hướng”.
3. Nhấn **Enter**, xác minh đích nội dung chính.
4. Dùng **Tab/Shift+Tab** qua link chương trình và các điều khiển form.
5. Nhập email bằng bàn phím.
6. Dùng **Space** trên checkbox nếu có.
7. Dùng **Enter** hoặc **Space** trên button theo hành vi native.
8. Quan sát điều xảy ra sau khi gửi: chặn validation, điều hướng hoặc thông báo server.
9. Với form có lỗi, sửa nội dung và thử gửi lại.

**Không nên chỉ đếm số lần Tab.** Thứ tự focus phải hợp lý với thứ tự đọc, điều khiển cần có tên rõ và focus không mất sau khi UI cập nhật.

### 10.2. Không xóa chỉ báo focus

Phản ví dụ trong phiên bản lỗi:

```css
button:focus {
  outline: none;
}
```

Nếu không có chỉ báo thay thế đủ rõ, người dùng không biết vị trí thao tác. Mẫu tốt hơn:

```css
:where(a, button, input, select, textarea):focus-visible {
  outline: 3px solid #0b5c8f;
  outline-offset: 3px;
}
```

Kiểm tra trên **màu nền thực**, trong trạng thái khác nhau và khi dùng chế độ tương phản cao nếu có. Một đường viền có trong CSS không chứng minh nó **nhìn rõ** trên mọi nền.

### 10.3. Đừng dùng `tabindex` dương để “sửa nhanh” thứ tự

```html
<!-- Phản ví dụ. -->
<input tabindex="3">
<button tabindex="1">Gửi</button>
<a href="#lich" tabindex="2">Lịch học</a>
```

`tabindex` dương có thể khiến thứ tự focus lệch khỏi thứ tự nội dung và khó duy trì khi thêm controls. Hãy bố trí **HTML theo thứ tự logic**, sử dụng phần tử native có focus mặc định. `tabindex="-1"` chỉ phù hợp khi cần focus có chủ đích, ví dụ `main` làm skip target hoặc heading của thông báo.

### 10.4. Trình đọc màn hình bổ sung kiểm tra bàn phím

Trong một trình đọc màn hình/browser phù hợp với môi trường, kiểm tra:

- Danh sách heading cho thấy `h1` và các `h2` đúng mục đích.
- Landmark navigation/main có tên và thứ tự hợp lý.
- Danh sách link có “Xem nội dung chương trình” thay vì mơ hồ “nhấn vào đây”.
- Bảng có caption và quan hệ tiêu đề hàng/cột.
- Input được đọc là “Email nhận tài liệu”, có hướng dẫn đi kèm.
- Checkbox được đọc với tên trạng thái.
- Khi xuất hiện lỗi, có đường phát hiện/đọc/thử lại.

Kiểm tra bằng công nghệ hỗ trợ cần **ghi tên/phần mềm và phiên bản**; Accessibility panel giúp điều tra nhưng không hoàn toàn mô phỏng trải nghiệm người dùng một trình đọc màn hình.

## 11. Kiểm tra tương phản, reflow và phóng to

### 11.1. Độ tương phản màu

Với tiêu chí WCAG 2.x mức AA thường gặp:

- **Text thông thường** cần tỷ lệ tương phản **ít nhất 4,5:1**, trừ các ngoại lệ được tiêu chí quy định.
- **Text lớn** đáp ứng ngưỡng lớn theo WCAG có ngưỡng **ít nhất 3:1**.
- **Một số thành phần giao diện và đối tượng đồ họa cần thiết** cần tương phản không phải chữ ít nhất **3:1**, với các trường hợp ngoại lệ riêng.

Những con số này là **ngưỡng theo tiêu chí nhất định**, không được áp máy móc lên mọi pixel, logo hay ảnh trang trí. Dùng contrast checker trên màu **thực ở trạng thái thực**; nếu text nằm trên ảnh/gradient, cần kiểm tra những vùng nền có thể xuất hiện.

### 11.2. Cảnh báo chỉ bằng màu chưa đủ

```html
<label for="email">Email</label>
<input id="email" type="email" class="error">
```

Một viền đỏ không nói tại sao trường sai. Nếu có lỗi, cần **văn bản giải thích và quan hệ với trường**, ví dụ:

```html
<p id="email-error">
  Email chưa đúng định dạng. Hãy nhập một địa chỉ như
  hocvien@example.test.
</p>
```

Khi ứng dụng render lỗi động, cần cập nhật `aria-describedby`/`aria-invalid` đúng trạng thái và kiểm tra focus/thông báo. Không cố giải quyết toàn bộ bằng CSS màu.

### 11.3. Kiểm tra zoom và viewport hẹp

Một lịch test minh họa:

```text
Viewport desktop: 1280 x 800 CSS px
Viewport mobile: 390 x 844 CSS px
Zoom: 200% và 400% trong môi trường phù hợp
Đầu vào: form rỗng, email sai, form có lỗi server
```

Các số trên là **cấu hình thử gợi ý**, không phải kích thước chuẩn duy nhất. Khi kiểm tra reflow theo tiêu chí WCAG liên quan, cần hiểu ngưỡng viewport tương đương, ngoại lệ cho nội dung cần trình bày hai chiều như bảng/sơ đồ, và không chỉ chụp ảnh desktop rồi thu nhỏ bằng CSS.

Ở mỗi cấu hình, thử:

1. Heading, đoạn văn và link có bị cắt không?
2. Bảng có giữ được quan hệ hàng/cột, cần cuộn riêng hợp lý hay không?
3. Input/button có nằm ngoài viewport hoặc bị lớp phủ che không?
4. Khi Tab, focus có hiển thị và tự cuộn tới control không?
5. Thông báo lỗi có che phần form cần sửa không?
6. Khi tăng cỡ chữ, có phần nào biến mất hoặc tràn không?

### 11.4. Chế độ tương phản cao và giảm chuyển động

Nếu trang dùng các trạng thái màu hoặc animation, hãy thử **forced colors/high contrast** và chế độ **prefers-reduced-motion** khi thiết bị hỗ trợ. Với dự án mẫu không có animation thiết yếu, đây là **kiểm tra phạm vi giao diện**, không phải lý do thêm nhiều hiệu ứng mới vào bài học.

## 12. Tự động kiểm tra trợ năng ở các trạng thái quan trọng

Công cụ quét như **axe-core**, tiện ích **axe DevTools** hoặc audit accessibility của **Lighthouse** giúp phát hiện một phần lỗi có quy tắc rõ trên **DOM hiện tại**. Chúng phù hợp với quy trình phát triển nhưng không thay toàn bộ kiểm thử bằng người.

### 12.1. Quét lúc nào?

Ít nhất phải phân biệt:

1. **Trang vừa tải:** heading, landmark, link, bảng, form gốc.
2. **Sau khi mở nội dung tương tác:** `details`, menu/dialog nếu dự án có.
3. **Sau khi form báo lỗi:** nội dung lỗi, `aria-invalid`, `aria-describedby` và focus.
4. **Khi server báo thất bại:** heading/trạng thái, cách người dùng khôi phục.

Nếu UI tạo thêm node sau khi click, chỉ quét lần đầu có thể bỏ sót lỗi của node mới. Nếu UI chuyển sang tài liệu khác, phải kiểm tra **response/trang đích** tương ứng.

### 12.2. Lưu kết quả theo phạm vi

Một bản ghi đúng:

```text
Build: demo-1
Trang: /workshop
Trạng thái: trước khi submit
Browser/ruleset: ghi theo môi trường sử dụng
Công cụ: axe-core hoặc browser extension
Kết quả: (ghi output thật sau khi chạy)
Manual follow-up: keyboard, alt, bảng, form, server response
```

Không ghi số violation hoặc điểm Lighthouse **giả** rồi trình bày như kết quả thực. Nếu chưa chạy, dùng `NOT TESTED`.

### 12.3. Những lỗi quét tự động khó kết luận

| Ví dụ | Vì sao vẫn cần người kiểm tra? |
| --- | --- |
| `alt="Hình ảnh"` | Thuộc tính tồn tại nhưng không diễn đạt ý nghĩa. |
| Link có tên nhưng trỏ sai route | Checker không biết mục đích nghiệp vụ. |
| Form báo “thành công” trước khi server phản hồi | Cần xác minh request/response và trạng thái nghiệp vụ. |
| Heading dùng đúng tag nhưng phân cấp khó hiểu | Cần đọc cấu trúc nội dung thật. |
| Video có `track` nhưng phụ đề sai | Cần mở video, nghe/đọc và đối chiếu phụ đề. |
| Tab tới được control nhưng focus bị che | Cần thao tác thật với viewport và trạng thái hiện có. |
| Bảng có `th` nhưng header không tương ứng dữ liệu | Cần hiểu mô hình dữ liệu. |

**Không thể kết luận “đạt WCAG hoàn toàn” chỉ từ một báo cáo tự động không có lỗi.** Các tiêu chí WCAG và phương pháp đánh giá còn đòi hỏi chọn phạm vi, đánh giá bằng người và xác minh những yếu tố mà tool không quan sát đủ.

### 12.4. Lưu ý khi dùng Lighthouse

Điểm Lighthouse thay đổi theo **browser/version, cache, network, CPU, nội dung, trạng thái và phiên bản công cụ**. Điểm performance không phải tỷ lệ phần trăm người dùng có trải nghiệm tốt, và điểm accessibility không phải một phép chứng nhận chuẩn. Khi đánh giá tốc độ, đo nhiều lần với điều kiện tương đương; khi đánh giá trợ năng, vẫn đi qua hành trình bằng bàn phím và công nghệ hỗ trợ.

## 13. Bản HTML hoàn thiện: một file độc lập để đọc và thử giao diện

Dưới đây là bản minh họa sau khi sửa các vấn đề chính của mục 4. Người học có thể **chép toàn bộ vào một file `workshop.html` và mở trong browser** để kiểm tra bố cục, heading, điều hướng nội trang, bảng, sơ đồ, form validation và phần tăng cường tùy chọn.

**Giới hạn được công bố trước:** File đơn lẻ **không chứa server** cho `/chuong-trinh` hoặc `POST /dang-ky`. Do đó liên kết tới route ngoài trang và submit thành công **chỉ kiểm thử hoàn chỉnh khi triển khai server giả định**. Sơ đồ trong file dùng **SVG inline**, nên người học không cần tải một ảnh từ đường dẫn ngoài để hiểu nội dung. Một nút mẹo tùy chọn chỉ xuất hiện khi JS gắn handler thành công; nếu tắt JavaScript, nội dung và form gốc vẫn có.

### 13.1. Toàn bộ file `workshop.html`

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta
      name="viewport"
      content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Lịch và thông tin workshop HTML có ngữ nghĩa.">
    <title>Workshop HTML có ngữ nghĩa</title>

    <style>
      *,
      *::before,
      *::after {
        box-sizing: border-box;
      }

      body {
        max-width: 58rem;
        margin: 0 auto;
        padding: 1.5rem;
        color: #17212b;
        background: #fff;
        font: 1rem/1.6 system-ui, sans-serif;
      }

      .skip-link {
        position: absolute;
        top: -5rem;
        left: 1rem;
        padding: 0.5rem;
        background: #fff;
      }

      .skip-link:focus {
        top: 0.5rem;
      }

      :where(a, button, input, summary):focus-visible {
        outline: 3px solid #075a8f;
        outline-offset: 3px;
      }

      nav ul {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem 1.25rem;
        padding-inline-start: 1.25rem;
      }

      main > section {
        margin-block: 2.5rem;
      }

      a {
        color: #084b83;
      }

      table {
        width: 100%;
        border-collapse: collapse;
      }

      th,
      td {
        border: 1px solid #4b5563;
        padding: 0.6rem;
        text-align: left;
        overflow-wrap: anywhere;
      }

      th {
        background: #f1f5f9;
      }

      figure {
        margin-inline: 0;
      }

      svg {
        display: block;
        width: 100%;
        max-width: 40rem;
        height: auto;
      }

      input[type="email"] {
        display: block;
        width: min(100%, 28rem);
        min-height: 2.5rem;
        margin-block: 0.5rem 1rem;
        padding: 0.5rem;
        border: 1px solid #4b5563;
        font: inherit;
      }

      button {
        padding: 0.6rem 1rem;
        border: 2px solid #123b57;
        border-radius: 0.3rem;
        background: #123b57;
        color: #fff;
        font: inherit;
        cursor: pointer;
      }

      .note {
        padding-inline-start: 0.75rem;
        border-inline-start: 4px solid #075a8f;
      }
    </style>
  </head>

  <body>
    <a class="skip-link" href="#noi-dung-chinh">
      Bỏ qua điều hướng
    </a>

    <header>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="#chuong-trinh">Lịch hoạt động</a></li>
          <li><a href="#so-do">Sơ đồ HTML</a></li>
          <li><a href="#dang-ky">Nhận tài liệu</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h1>Workshop HTML có ngữ nghĩa</h1>
      <p>
        Tìm hiểu cấu trúc tài liệu, liên kết, bảng,
        biểu mẫu và những kiểm tra trợ năng thiết yếu.
      </p>

      <section
        id="chuong-trinh"
        aria-labelledby="chuong-trinh-heading">
        <h2 id="chuong-trinh-heading">Lịch hoạt động</h2>
        <p>
          Workshop có ba hoạt động, tổng thời lượng
          120 phút, chưa tính thời gian nghỉ.
        </p>

        <table>
          <caption>Lịch ba hoạt động của workshop</caption>
          <thead>
            <tr>
              <th scope="col">Chủ đề</th>
              <th scope="col">Thời lượng</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Cấu trúc tài liệu</th>
              <td>30 phút</td>
            </tr>
            <tr>
              <th scope="row">Liên kết và bảng</th>
              <td>45 phút</td>
            </tr>
            <tr>
              <th scope="row">
                Biểu mẫu và khả năng tiếp cận
              </th>
              <td>45 phút</td>
            </tr>
          </tbody>
          <tfoot>
            <tr>
              <th scope="row">Tổng thời lượng</th>
              <td>120 phút</td>
            </tr>
          </tfoot>
        </table>

        <p>
          <a href="/chuong-trinh">
            Xem nội dung chương trình đầy đủ
          </a>.
        </p>
      </section>

      <section id="so-do" aria-labelledby="so-do-heading">
        <h2 id="so-do-heading">Sơ đồ tài liệu HTML</h2>

        <figure>
          <svg
            xmlns="http://www.w3.org/2000/svg"
            viewBox="0 0 640 230"
            width="640"
            height="230"
            role="img"
            aria-labelledby="svg-title svg-desc">
            <title id="svg-title">
              Cây cấu trúc HTML cơ bản
            </title>
            <desc id="svg-desc">
              Nút html ở trên cùng.
              Hai nhánh dẫn tới head và body.
              Bên dưới body có main.
            </desc>

            <g fill="none" stroke="#174666" stroke-width="3">
              <path d="M320 48 V80 H160 V107"></path>
              <path d="M320 80 H480 V107"></path>
              <path d="M480 149 V178"></path>
            </g>

            <g fill="#eaf2fa" stroke="#174666" stroke-width="2">
              <rect x="260" y="8" width="120" height="40" rx="6"></rect>
              <rect x="100" y="108" width="120" height="40" rx="6"></rect>
              <rect x="420" y="108" width="120" height="40" rx="6"></rect>
              <rect x="420" y="180" width="120" height="40" rx="6"></rect>
            </g>

            <g
              fill="#17212b"
              text-anchor="middle"
              font-family="system-ui, sans-serif"
              font-size="20">
              <text x="320" y="35">html</text>
              <text x="160" y="135">head</text>
              <text x="480" y="135">body</text>
              <text x="480" y="207">main</text>
            </g>
          </svg>

          <figcaption>
            Cây phần tử đơn giản của một trang HTML.
          </figcaption>
        </figure>

        <p>
          Trong sơ đồ, phần tử <code>html</code>
          chứa <code>head</code> và <code>body</code>.
          Phần tử <code>main</code> nằm trong
          <code>body</code> và chứa nội dung chính.
        </p>

        <details>
          <summary>Đọc thêm về DOM và parser</summary>
          <p>
            Trình duyệt tạo cây DOM từ HTML.
            Nếu thẻ lồng không hợp lệ, DOM thực
            có thể khác cấu trúc tác giả dự định.
          </p>
        </details>
      </section>

      <section id="dang-ky" aria-labelledby="dang-ky-heading">
        <h2 id="dang-ky-heading">Nhận tài liệu workshop</h2>
        <p class="note" id="email-help">
          Nhập email có thể truy cập để nhận tài liệu.
          Trường email là bắt buộc.
        </p>

        <form action="/dang-ky" method="post">
          <label for="email">Email nhận tài liệu</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            aria-describedby="email-help"
            required>

          <label>
            <input
              type="checkbox"
              name="copy"
              value="yes">
            Gửi thêm bản sao xác nhận
          </label>

          <p>
            <button type="submit">
              Gửi yêu cầu tài liệu
            </button>
          </p>
        </form>

        <p>
          Nếu cần hỗ trợ, hãy
          <a href="#tro-giup">
            xem hướng dẫn ngay bên dưới
          </a>.
        </p>
      </section>

      <section id="tro-giup" aria-labelledby="tro-giup-heading">
        <h2 id="tro-giup-heading">Hướng dẫn và mẹo kiểm tra</h2>
        <p>
          Khi gửi biểu mẫu, server phải xác minh dữ liệu
          và trả thông báo xác nhận hoặc thông báo lỗi.
          Chỉ riêng file HTML này chưa cung cấp server.
        </p>

        <button id="show-tip" type="button" hidden>
          Hiển thị một mẹo kiểm tra
        </button>
        <p id="tip-result" role="status"></p>
      </section>
    </main>

    <footer>
      <p>
        Tài liệu minh họa dành cho thực hành WEB_HTML.
      </p>
    </footer>

    <script>
      // Chỉ tăng cường một mẹo tùy chọn.
      // Nội dung và biểu mẫu không phụ thuộc mã này.
      const tipButton = document.querySelector("#show-tip");
      const tipResult = document.querySelector("#tip-result");

      if (tipButton && tipResult) {
        tipButton.addEventListener("click", () => {
          tipResult.textContent =
            "Mẹo: kiểm tra cả DOM và HTML nguồn bằng validator.";
          tipButton.hidden = true;
        });

        // Chỉ hiển thị khi handler đã được gắn.
        tipButton.hidden = false;
      }
    </script>
  </body>
</html>
```

### 13.2. Những điểm có thể kiểm tra ngay khi mở file

- Heading h1/h2, link nội trang, `details`/`summary`, bảng và SVG inline xuất hiện từ HTML.
- Dùng Tab qua link và form; mở `details` bằng bàn phím.
- Input email rỗng/sai định dạng có ràng buộc của trình duyệt.
- Nút “Hiển thị một mẹo kiểm tra” chỉ hiện khi JavaScript tăng cường chạy và gắn listener thành công.
- Nếu tắt JavaScript, nút mẹo vẫn ẩn, nhưng lịch hoạt động, sơ đồ, lời giải thích, link và form vẫn có.

**Không thể kiểm tra đầy đủ offline:** Route `/chuong-trinh` và POST `/dang-ky` cần server. Nếu mở bằng `file://`, URL tuyệt đối theo origin có thể được diễn giải khác môi trường web server. Không gọi một response lỗi do **chưa có server** là bug nghiệp vụ của đoạn HTML minh họa.

### 13.3. Giải thích những cải thiện quan trọng

| Phiên bản ban đầu | Phiên bản hoàn thiện | Lợi ích |
| --- | --- | --- |
| Thiếu `lang`/viewport | `lang="vi"` và `meta viewport`. | Browser/công nghệ hỗ trợ có thêm thông tin; mobile layout thuận lợi hơn. |
| `div` không có landmarks | `header`/`nav`/`main`/`section`. | Điều hướng cấu trúc dễ hiểu. |
| `span onclick` | `a href`. | Native keyboard/link behavior, không cần JS. |
| `h1` rồi `h3` | h1/h2 theo cấp. | Cấu trúc heading hợp lý. |
| Bảng thiếu tiêu đề | Caption và `th scope`. | Bảng có quan hệ dữ liệu rõ. |
| Ảnh ngoài với alt chung | SVG inline có title/desc, figcaption và đoạn giải thích. | Sơ đồ có mô tả chữ, không phụ thuộc request ảnh. |
| Label sai/trùng ID | ID duy nhất, label đúng, checkbox có label. | Accessible name, tương tác nhãn rõ. |
| GET và nút không submit | POST + `button type="submit"`. | Đường gửi HTML native; vẫn cần server. |
| Thông báo thành công giả | Không hiển thị success khi chưa có response. | Trạng thái trung thực với người dùng. |
| Xóa outline | Style `:focus-visible`. | Có chỉ báo focus để kiểm tra. |
| JS là điều kiện link hoạt động | JS chỉ hỗ trợ mẹo tùy chọn. | Trang bền vững khi JS lỗi. |

## 14. Xử lý trang thành công/lỗi: phần còn thiếu của dự án

Trang HTML ở mục 13 mới là **mặt trước của hệ thống**. Để chốt yêu cầu `AC-07` và kiểm thử từ đầu đến cuối, server thử nghiệm cần có hành vi được định nghĩa.

### 14.1. Bản mô tả response giả định

```text
Request:
  POST /dang-ky
  Form field email = hocvien@example.test
  Optional field copy = yes (nếu người dùng chọn)

Success:
  HTTP 303 See Other
  Location: /dang-ky/hoan-tat
  Trang đích có heading "Yêu cầu đã được ghi nhận"

Invalid input:
  Server từ chối/hiển thị trạng thái có giải thích.
  Người dùng biết trường nào sai và có thể gửi lại.

Service unavailable:
  HTTP 503 Service Unavailable
  Trang lỗi có heading "Chưa gửi được yêu cầu"
  và liên kết/hướng dẫn thử lại.
```

Các status và route trên là **hợp đồng học tập**, chưa phải kết quả công cụ. Server thực tế có thể có thiết kế khác nếu đáp ứng đầy đủ các yêu cầu an toàn/người dùng.

### 14.2. Trang xác nhận HTML mẫu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Yêu cầu đã được ghi nhận</title>
  </head>
  <body>
    <main>
      <h1>Yêu cầu đã được ghi nhận</h1>
      <p>
        Yêu cầu nhận tài liệu đã được ghi nhận.
        Vui lòng xem email để nhận thông tin tiếp theo.
      </p>
      <a href="/workshop">Quay lại workshop</a>
    </main>
  </body>
</html>
```

### 14.3. Trang lỗi HTML mẫu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Chưa gửi được yêu cầu</title>
  </head>
  <body>
    <main>
      <h1>Chưa gửi được yêu cầu</h1>
      <p>
        Hệ thống tạm thời không thể nhận đăng ký.
        Bạn có thể thử lại sau.
      </p>
      <a href="/workshop#dang-ky">Quay lại biểu mẫu</a>
    </main>
  </body>
</html>
```

Nếu server trả lỗi, phải gửi **HTTP status phù hợp** chứ không chỉ hiển thị text lỗi trong một response thành công giả. Với form có dữ liệu dài, cần cân nhắc cách phục hồi dữ liệu khi retry; không đưa credential hoặc dữ liệu cá nhân không cần thiết vào URL/log.

### 14.4. Không đánh đồng validation client với xác thực nghiệp vụ

`type="email"`/`required` giúp phát hiện một số lỗi nhập liệu ở browser; mọi request HTTP vẫn có thể được tạo bởi các client khác. Backend phải xác minh dữ liệu, chính sách quyền truy cập và hành động thực sự. **Validator HTML không phải security scanner** và **axe không kiểm tra toàn bộ xử lý server**.

## 15. Thực hiện vòng kiểm tra sau khi có trang hoàn chỉnh

Hãy lấy file `workshop.html` ở mục 13 làm **đối tượng duy nhất** cho lần kiểm tra này. Quy trình cố ý bắt đầu từ source, chuyển sang DOM, rồi tới trạng thái tương tác và lỗi mạng.

### 15.1. Vòng 1 — Kiểm tra HTML nguồn

1. Lưu file bằng mã hóa UTF-8.
2. Dùng Nu HTML Checker để kiểm tra **toàn bộ file**, không chỉ phần `body`.
3. Đọc kết quả theo vị trí dòng/node: lỗi cấu trúc, tên thuộc tính, ID, mô hình nội dung.
4. Nếu có lỗi, **sửa ở source**, lưu lại và quét lại.
5. Kiểm tra lại doctype, `html lang="vi"`, charset, viewport, title và các closing tags.
6. Ghi rõ **ngày, phiên bản công cụ và kết quả thật** nếu bài được triển khai trong một môi trường có báo cáo.

Trong tài liệu hướng dẫn này **không có kết quả chạy validator thực tế**, vì các phép kiểm tra đó là bước người học tự thực hiện trong browser/công cụ tương ứng.

### 15.2. Vòng 2 — Xem DOM và accessibility tree

Mở file hoặc trang thử bằng trình duyệt, dùng DevTools:

- **Elements:** các phần tử `header`, `nav`, `main`, `section`, `table`, `form` có đúng quan hệ cha–con không?
- **Accessibility panel:** main/navigation/heading/table/input/button hiện role và tên gì?
- **Console:** có exception từ script mẹo tùy chọn không?
- **Network:** nếu trang được phục vụ qua HTTP, có request nào 404 hoặc bị chặn không?

Trong một file độc lập, các URL `/chuong-trinh` hoặc `/dang-ky` không tự được gọi khi chỉ mở trang; **không thể dùng trạng thái Network chưa có request làm bằng chứng endpoint đã hoạt động**.

### 15.3. Vòng 3 — Quét tự động

Khi có bộ quét tương thích với trình duyệt và quyền sử dụng:

1. Chạy quét trang khi vừa tải.
2. Mở `details`, bấm nút mẹo nếu JavaScript đang bật.
3. Quét lại khi các node/trạng thái mới xuất hiện, nếu cần.
4. Với trang server success/error, kiểm tra từng tài liệu đích riêng.
5. Ghi đúng các violation/needs-review do công cụ thực tế báo, không tự điền kết quả.

**Một số nội dung của bản cuối đã được thiết kế có ngữ nghĩa**, nhưng không nên tuyên bố mặc định “axe = 0 violations” khi chưa chạy.

### 15.4. Vòng 4 — Thao tác thủ công

Thực hiện ít nhất hai hành trình:

**J-READ — Đọc và tìm thông tin**

1. Vào trang, dùng skip link.
2. Đọc heading/giới thiệu, tới lịch hoạt động.
3. Đối chiếu dữ liệu bảng: **30 + 45 + 45 = 120 phút**.
4. Điều hướng đến sơ đồ, đọc mô tả bằng chữ.
5. Mở/đóng phần `details` bằng bàn phím.
6. Tìm link nội dung chương trình đầy đủ, xác nhận tên và URL.

**J-SUBMIT — Yêu cầu tài liệu**

1. Tới form bằng Tab.
2. Thử submit khi email trống.
3. Nhập `email-sai`, thử submit.
4. Sửa thành `hocvien@example.test`, đánh dấu hoặc bỏ chọn bản sao.
5. Submit trên **server thử nghiệm có hợp đồng nêu ở mục 14**.
6. Quan sát kết quả 303/thông báo thành công hoặc 503/trang lỗi.
7. Thử lại sau lỗi, không mất đường điều hướng.

Khi file chỉ chạy trên `file://`, bước 5–7 **chưa thể đạt yêu cầu end-to-end**. Ghi `NOT TESTED — backend unavailable` thay vì tự ghi PASS.

### 15.5. Vòng 5 — Trạng thái xấu

| Cách tạo trạng thái | Tác vụ cần kiểm tra | Kỳ vọng phù hợp |
| --- | --- | --- |
| JavaScript disabled | Đọc lịch, mở details, link nội trang, nhập form. | Nội dung gốc còn, nút mẹo tùy chọn ẩn. |
| Chặn ảnh ngoài nếu có | Đọc phần có hình. | Alt/mô tả hoặc nội dung thay thế vẫn có. |
| Tắt stylesheet | Đọc và thao tác HTML native. | Cấu trúc vẫn hiểu được; trình bày có thể kém đẹp. |
| Mạng chậm | Đọc heading trước khi tải xong tài nguyên ngoài. | Không có trang trống vô lý hoặc chức năng cốt lõi phụ thuộc JS phụ. |
| Server trả 503 | Gửi yêu cầu tài liệu. | Có thông báo lỗi trung thực, bước tiếp theo. |
| Viewport 320–390 CSS px | Đọc bảng, chọn checkbox, gửi form. | Không mất điều khiển vì tràn/che. |
| Phóng to | Đi qua toàn bộ form bằng Tab. | Nội dung/reflow vẫn dùng được theo yêu cầu áp dụng. |

**Lưu ý SVG inline:** Trong file hoàn chỉnh, sơ đồ là SVG **nằm trong HTML**, không phát request `.svg` riêng. Nếu muốn thực hành tình huống ảnh ngoài 404, hãy tạo **một biến thể thử nghiệm** dùng `<img src="/images/structure.svg">` với alt và đoạn mô tả, rồi chặn request ở môi trường được phép; không báo “đã thử ảnh 404” trên bản chỉ có SVG inline.

## 16. Tạo phép kiểm tra tự động hỗ trợ dự án

Trong dự án có test runner, bạn có thể tự động hóa những kỳ vọng **có thể xác định chính xác từ DOM hoặc request**. Các ví dụ sau dùng cú pháp **Playwright** làm minh họa, cần môi trường Node/test server và các package phù hợp nếu muốn chạy. **Không có lệnh cài đặt nào được thực thi trong bài học này.**

### 16.1. E2E: heading, bảng và link

Giả định server thử nghiệm phục vụ file tại `http://localhost:4173/workshop`.

```ts
import { test, expect } from "@playwright/test";

test("J-READ: có heading, bảng và link", async ({ page }) => {
  await page.goto("http://localhost:4173/workshop");

  await expect(
    page.getByRole("heading", {
      level: 1,
      name: "Workshop HTML có ngữ nghĩa"
    })
  ).toBeVisible();

  const schedule = page.getByRole("table", {
    name: "Lịch ba hoạt động của workshop"
  });
  await expect(schedule).toBeVisible();

  await expect(
    page.getByRole("link", {
      name: "Xem nội dung chương trình đầy đủ"
    })
  ).toHaveAttribute("href", "/chuong-trinh");
});
```

Test xác minh **role/name và thuộc tính**. Nó chưa chứng minh trang `/chuong-trinh` thực sự tồn tại, bảng được đọc dễ hiểu bằng mọi trình đọc màn hình hay người dùng có thể hoàn thành đăng ký.

### 16.2. E2E: kiểm tra Constraint Validation API

```ts
import { test, expect } from "@playwright/test";

test("J-SUBMIT: email sai tạo typeMismatch", async ({ page }) => {
  await page.goto("http://localhost:4173/workshop");

  const email = page.getByRole("textbox", {
    name: "Email nhận tài liệu"
  });

  await email.fill("email-sai");

  const flags = await email.evaluate(
    (node: HTMLInputElement) => ({
      typeMismatch: node.validity.typeMismatch,
      valid: node.validity.valid
    })
  );

  expect(flags.typeMismatch).toBe(true);
  expect(flags.valid).toBe(false);
});
```

Ở đây `email-sai` là giá trị cố định của bài. Test không cần submit tới server để xác minh cờ validation của input; nó **không thay test phản hồi server**.

### 16.3. E2E: trang còn nội dung khi tắt JavaScript

```ts
import { test, expect } from "@playwright/test";

test("J-READ: tài liệu vẫn đọc được khi tắt JS", async ({
  browser
}) => {
  const context = await browser.newContext({
    javaScriptEnabled: false
  });

  try {
    const page = await context.newPage();
    await page.goto("http://localhost:4173/workshop");

    await expect(
      page.getByRole("heading", {
        name: "Workshop HTML có ngữ nghĩa"
      })
    ).toBeVisible();

    await expect(
      page.getByRole("button", {
        name: "Gửi yêu cầu tài liệu"
      })
    ).toBeVisible();

    await expect(
      page.getByRole("button", {
        name: "Hiển thị một mẹo kiểm tra"
      })
    ).toBeHidden();
  } finally {
    await context.close();
  }
});
```

Chú ý: kiểm tra **nút submit có mặt** khi JS tắt không tự chứng minh backend xử lý thành công. Phải có test end-to-end riêng với response server.

### 16.4. Quét axe ở trạng thái render

Khi đã thiết lập `@axe-core/playwright` và server test:

```ts
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("J-READ: quét lỗi trợ năng tự động", async ({ page }) => {
  await page.goto("http://localhost:4173/workshop");

  const result = await new AxeBuilder({ page }).analyze();
  expect(result.violations).toEqual([]);
});
```

Đây là **mẫu kỳ vọng test**, không phải kết quả đã chạy. Test chỉ bao phủ tập rule của axe ở thời điểm phân tích. Muốn kiểm tra trang lỗi 503 hoặc UI động, cần **điều hướng/tạo trạng thái đó và quét lại**.

### 16.5. Kiểm thử POST trên staging phải kiểm tra response thật

Một test chặt cần xác minh ít nhất:

1. Người dùng nhập `hocvien@example.test` và gửi bằng button native.
2. Server nhận request với **method POST** và dữ liệu dự kiến.
3. Phản hồi thành công theo hợp đồng, ví dụ 303 tới `/dang-ky/hoan-tat`.
4. Trang đích có heading **“Yêu cầu đã được ghi nhận”**.
5. Nếu server trả 503, người dùng nhìn thấy **“Chưa gửi được yêu cầu”**, không bị báo thành công giả.

Nếu server chưa được triển khai, test này **phải đánh dấu chưa thể chạy**, không mock một thông báo thành công trong DOM rồi gọi đó là kiểm tra end-to-end.

### 16.6. Tự động hóa vẫn cần người điều tra cảnh báo

Các locator theo role/name giúp test phản ánh phần nào semantics; nhưng **không đảm bảo**:

- Nội dung `svg-desc`/`alt` phù hợp với sơ đồ thật.
- Phụ đề video (nếu có) chính xác.
- Tất cả thứ tự Tab/focus hợp lý.
- Tên link dễ hiểu với người mới học.
- Mọi điều kiện WCAG đã thỏa.

Automation nên giữ các lỗi có thể tái hiện khỏi tái xuất hiện; kiểm tra thủ công bảo vệ **ý nghĩa và trải nghiệm thực**.

## 17. Ma trận kiểm thử và kết quả phải ghi

Một ma trận giúp tránh tình trạng “đã quét trang” nhưng không biết **đã kiểm tra hành trình nào và ở trạng thái gì**.

| ID kiểm tra | Hành trình | Trạng thái/đầu vào | Kết quả cần xác minh | Loại kiểm tra |
| --- | --- | --- | --- | --- |
| `T-01` | Đọc | Trang mới tải | Có h1, h2, title, lang đúng. | Validator + DOM + review. |
| `T-02` | Đọc | Tab đầu trang | Skip link focus/đi tới main. | Bàn phím. |
| `T-03` | Đọc | Chọn link nội trang | Chuyển tới lịch/sơ đồ/form. | Bàn phím + DOM. |
| `T-04` | Đọc | Xem bảng | Có caption, tiêu đề và thời lượng đúng. | Validator + AT/manual. |
| `T-05` | Đọc | Xem SVG | Tên/mô tả khớp sơ đồ, text thay thế có nghĩa. | Accessibility tree + manual. |
| `T-06` | Đọc | Mở details | Nội dung có thể mở/đóng bằng phím. | Bàn phím. |
| `T-07` | Form | Email rỗng | Bị chặn theo `required` và có cách sửa. | API + manual. |
| `T-08` | Form | `email-sai` | `typeMismatch` và hướng sửa phù hợp. | Automation + manual. |
| `T-09` | Form | `hocvien@example.test` | Request POST/response đúng theo hợp đồng. | E2E với server. |
| `T-10` | Form | Server 503 | Trang lỗi trung thực và có đường tiếp tục. | E2E + manual. |
| `T-11` | Độ bền | JavaScript disabled | Nội dung, link, details, form native vẫn có. | Browser + automation. |
| `T-12` | Độ bền | CSS bị chặn | HTML vẫn đọc/điều hướng được. | Browser/Network. |
| `T-13` | Độ bền | Ảnh ngoài 404 (biến thể) | Alt và mô tả vẫn giữ ý nghĩa. | Network + manual. |
| `T-14` | Hiển thị | Viewport nhỏ | Không mất chữ, link, input, button. | Responsive/manual. |
| `T-15` | Hiển thị | Zoom 200–400% | Reflow, focus và lỗi form vẫn có thể dùng. | Manual. |
| `T-16` | Trợ năng | Trang mới tải và trạng thái sau tương tác | Ghi các issue tự động thực tế và review bằng người. | Axe + AT/manual. |

### 17.1. Ba trạng thái không nên nhầm

- **PASS:** đã thực sự kiểm tra với điều kiện đã ghi và đạt kỳ vọng.
- **FAIL:** đã kiểm tra, có bằng chứng về kết quả không đạt.
- **NOT TESTED:** chưa chạy hoặc thiếu hạ tầng, không được hiểu là PASS.

Có thể bổ sung `BLOCKED` khi hạ tầng lỗi khiến test không thể thực hiện, nhưng cần giải thích **vì sao bị chặn**. Không cộng test `NOT TESTED` vào số test đạt.

### 17.2. Mẫu báo cáo một lượt kiểm thử

```text
Dự án: WEBHTML-PAGE-01
Build/commit: (ghi khi triển khai)
Trình duyệt/phiên bản: (ghi khi chạy)
Viewport/zoom: (ghi khi chạy)
Nguồn HTML: workshop.html
Trạng thái server: local only / staging available

T-01: NOT TESTED — chưa chạy Nu HTML Checker
T-02: NOT TESTED — chưa thử Tab trong browser
T-08: NOT TESTED — chưa mở trang để thử Constraint Validation
T-09: BLOCKED — chưa có backend POST /dang-ky
T-10: BLOCKED — chưa có response 503 test

Ghi chú:
  Các đoạn code trong bài là mẫu để triển khai/kiểm thử.
  Không coi các giá trị trên là kết quả thật của một lượt audit.
```

Khi tự chạy bài, người học thay từng dòng bằng **kết quả quan sát thật** và thêm bằng chứng tương ứng. Những dòng minh họa ở đây cố ý **không giả lập báo cáo xanh**.

## 18. Liên hệ kết quả với tiêu chí WCAG có liên quan

Nếu dự án đặt mục tiêu theo **WCAG 2.2**, cần đọc **nội dung chính xác của từng success criterion và các ngoại lệ**, không rút gọn toàn bộ thành những kiểm tra dưới đây. Bảng này giúp người học **tìm điểm bắt đầu**:

| Tiêu chí WCAG | Nội dung kiểm tra liên quan trong dự án | Lưu ý |
| --- | --- | --- |
| **1.1.1 Non-text Content (A)** | SVG/ảnh có mô tả text tương đương phù hợp. | Không chỉ cần tồn tại `alt` hay `title`; phải khớp vai trò hình. |
| **1.3.1 Info and Relationships (A)** | Heading, landmark, bảng, label và mối quan hệ thông tin. | CSS không thay quan hệ ngữ nghĩa. |
| **1.3.2 Meaningful Sequence (A)** | Nội dung được đọc theo thứ tự hợp lý. | Đối chiếu thứ tự DOM, không chỉ thị giác. |
| **2.1.1 Keyboard (A)** | Link, details, checkbox và submit thao tác bằng bàn phím. | Native controls giảm nhu cầu tái tạo hành vi. |
| **2.4.1 Bypass Blocks (A)** | Skip link tới main. | Xác minh đích và hành vi điều hướng. |
| **2.4.6 Headings and Labels (AA)** | Heading và label mô tả chủ đề/mục đích. | Sự tồn tại của tag không đủ bảo đảm tên có nghĩa. |
| **2.4.7 Focus Visible (AA)** | Có dấu focus khi thao tác bằng bàn phím. | Kiểm tra màu nền/trạng thái thật. |
| **2.4.11 Focus Not Obscured (Minimum) (AA, WCAG 2.2)** | Focus không bị thành phần khác che hoàn toàn. | Cần thử ở viewport và trạng thái UI phù hợp. |
| **3.1.1 Language of Page (A)** | `html lang="vi"`. | Kiểm tra nội dung đổi ngôn ngữ khi có. |
| **3.3.1 Error Identification (A)** | Lỗi được nhận diện, mô tả bằng text khi phát hiện. | Chỉ đổi màu input chưa đủ. |
| **3.3.2 Labels or Instructions (A)** | Form email có nhãn/hướng dẫn rõ. | Nội dung hướng dẫn phải phù hợp nhiệm vụ. |
| **4.1.2 Name, Role, Value (A)** | Native link/button/form, tên/trạng thái được phơi bày. | Cần xem DOM/accessibility tree sau tương tác. |
| **1.4.3 Contrast (Minimum) (AA)** | Tương phản chữ và nền theo điều kiện áp dụng. | Một số ngoại lệ; không đo bằng mắt thay phép đo. |
| **1.4.10 Reflow (AA)** | Nội dung ở chiều rộng tương đương thu hẹp. | Có ngoại lệ cho nội dung cần bố cục hai chiều. |
| **1.4.11 Non-text Contrast (AA)** | Biên điều khiển, trạng thái/đồ họa cần thiết. | Không áp bừa lên hình thuần trang trí. |

**Bảng không phải một bản đánh giá WCAG đã hoàn thành.** Một tiêu chí còn có các điều kiện khác ngoài phạm vi ví dụ; dự án có thể có tiêu chí bổ sung. Muốn kết luận mức tuân thủ, cần xác định **phiên bản chuẩn, mức A/AA/AAA, phạm vi trang/hành trình, phương pháp kiểm tra và kết quả có bằng chứng**.

### 18.1. Nhận diện lỗi bằng tiêu chí, không “chữa” theo số

Ví dụ: nếu phát hiện focus không rõ, người học không nên chỉ thêm một thuộc tính ARIA ngẫu nhiên. Trước tiên quan sát **focus thật**, tìm CSS làm mất outline, thiết kế lại style và kiểm tra keyboard trên mọi vùng nền. Một success criterion là **kỳ vọng về hành vi người dùng**, không phải một từ khóa trong HTML.

### 18.2. Bộ quét không bao phủ trọn vẹn mọi tiêu chí

Ví dụ bộ kiểm tra có thể phát hiện input không có accessible name, nhưng không biết người dùng **có hiểu khái niệm “Gửi bản sao” không**. Với một trang thực tế, phải kiểm tra nội dung, tình huống và người dùng mục tiêu; không ép toàn bộ tính đúng đắn vào quy tắc máy móc.

## 19. Ghi lỗi, sửa và kiểm tra hồi quy

Khi một phép quét hoặc bước thủ công phát hiện vấn đề, **chưa nên kết thúc ở dòng cảnh báo**. Cần chứng minh lỗi, tìm đúng nguồn và kiểm tra lại **hành trình liên quan**.

### 19.1. Mẫu ticket lỗi

```text
ID lỗi: WEBHTML-PAGE-01-FORM-01
Trang: /workshop (phiên bản lỗi)
Hành trình: J-SUBMIT
Môi trường: ghi browser, viewport, build, network

Bước tái hiện:
  1. Mở trang phiên bản lỗi.
  2. Nhập hocvien@example.test.
  3. Nhấn nút "Gửi".

Kết quả dự đoán từ source:
  - Script gán text "Đăng ký thành công!".
  - Button type="button" không thực hiện submit native.
  - Không có đoạn fetch/submit thay thế trong mã minh họa.

Kết quả mong đợi:
  - Form gửi POST /dang-ky khi đầu vào hợp lệ.
  - Server xác nhận kết quả rồi mới hiển thị thông báo.
  - Khi thất bại có cách xử lý/thử lại.

Tác động:
  Người dùng có thể tin rằng đã đăng ký dù chưa gửi yêu cầu.

Đề xuất sửa:
  Dùng button type="submit"; form method="post";
  không tự tạo thông báo thành công trước response.

Hồi quy:
  Email rỗng, email sai, email hợp lệ, server 503,
  keyboard và JavaScript bị tắt.

Bằng chứng:
  Cần bổ sung Network trace/screenshot sau khi chạy thực.
```

Đây là **ticket dự đoán từ đoạn mã**, không phải kết quả thử nghiệm đã được ghi từ một server thực tế. Khi đã chạy test, cần thay phần “dự đoán” bằng kết quả quan sát và dẫn chứng.

### 19.2. Mức ưu tiên theo tác động tới người dùng

| Lỗi | Tác động | Hướng ưu tiên |
| --- | --- | --- |
| Form báo thành công giả | Người dùng bị hiểu nhầm về kết quả nhiệm vụ. | Sửa trước phát hành. |
| Link chương trình không dùng được bằng bàn phím | Chặn người dùng không dùng chuột. | Sửa trước phát hành. |
| Input email không có label đúng | Người dùng khó biết tên/trường, công nghệ hỗ trợ bị ảnh hưởng. | Ưu tiên cao và chạy hồi quy. |
| Bảng thiếu header quan hệ | Người dùng khó kết nối số phút với chủ đề. | Sửa ngữ nghĩa và kiểm tra đọc. |
| Sơ đồ thiếu mô tả | Mất nội dung thông tin khi không nhìn được hình. | Bổ sung văn bản phù hợp. |
| Trang trí có đường viền chưa đồng đều | Thường ít ảnh hưởng hơn lỗi ngăn tác vụ. | Phân loại theo bối cảnh. |

Không lấy độ lớn của danh sách cảnh báo làm đại diện trực tiếp cho mức tác động. Một lỗi logic nghiêm trọng có thể **không có bất kỳ lỗi validator nào**.

### 19.3. Hồi quy phải theo nơi thay đổi có ảnh hưởng

Sau khi sửa `label`:

1. Chạy validator/axe để kiểm tra label/reference.
2. Click nhãn xem input có focus đúng không.
3. Dùng Tab và nghe accessible name trong công nghệ hỗ trợ.
4. Thử trạng thái lỗi `aria-describedby` nếu có.
5. Đảm bảo không sinh ID trùng mới.

Sau khi thay `span onclick` bằng `a href`:

1. Tab/Enter có tới và mở link?
2. `href` có đúng đích?
3. Mất JavaScript có còn mở được link?
4. Kiểu focus/hover có rõ trên màn hình nhỏ?
5. Có điều hướng hai lần do handler cũ còn tồn tại không?

Sau khi thay GET bằng POST:

1. Server có route POST và kiểm tra dữ liệu?
2. Không gửi thông tin nhạy cảm qua query ngoài dự kiến?
3. Browser validation vẫn có tác dụng?
4. Redirect và trang lỗi được trả đúng?
5. Có rủi ro CSRF/session/logging cần team backend xử lý?

**Mọi sửa đổi hành vi phải được kiểm tra ở cả đường thành công và đường lỗi.**

### 19.4. Những dữ kiện tối thiểu trong báo cáo kiểm thử

```text
Project/build: ...
Phiên bản HTML: broken / corrected
Browser/version + OS: ...
Viewport + zoom: ...
Network/cache/JS state: ...
Hành trình + đầu vào: ...
Công cụ + phiên bản/ruleset: ...
Bước tái hiện: ...
Kết quả thực: ...
Kết quả mong đợi: ...
Ảnh/DOM/request/log làm bằng chứng: ...
Mức tác động + người phụ trách: ...
Kiểm tra lại: PASS / FAIL / NOT TESTED / BLOCKED
Giới hạn còn tồn tại: ...
```

Không đính kèm mật khẩu, access token thật hoặc dữ liệu cá nhân của người dùng vào báo cáo. Dùng dữ liệu thử như `hocvien@example.test` là đủ để kiểm tra cấu trúc.

## 20. Đầu ra bàn giao và thang đánh giá dự án

Một bài thực hành capstone cần có **sản phẩm** lẫn **bằng chứng kiểm tra**. Không phải chỉ gửi một file HTML và nói “đã hoàn thành”.

### 20.1. Bộ đầu ra khuyến nghị

Trong môi trường học tập do người học tự tạo, có thể bàn giao:

1. **`workshop.html`** — trang hoàn chỉnh theo mục 13, hoặc bản do người học tự sửa đạt cùng yêu cầu.
2. **Bản so sánh trước/sau** — những thay đổi chính và lý do dựa trên validator/khả năng tiếp cận.
3. **Báo cáo validator** — công cụ, phiên bản, đầu vào, lỗi/cảnh báo thực tế, kết quả sau sửa.
4. **Báo cáo audit tự động** — DOM/trạng thái được quét, kết quả và giới hạn.
5. **Ma trận kiểm thử thủ công** — keyboard, form, screen reader, responsive, tài nguyên lỗi; PASS/FAIL/NOT TESTED.
6. **Ticket lỗi và kiểm tra lại** — ít nhất một lỗi có bước tái hiện/bằng chứng/sửa/hồi quy.
7. **Danh sách phụ thuộc** — route nào cần backend hoặc file ngoài; cái nào còn chưa kiểm thử end-to-end.

Các mục trên là **sản phẩm đề xuất cho người học**, không phải yêu cầu Worker tạo thêm file. Trong nhiệm vụ hiện tại, toàn bộ nội dung nằm trong **một tài liệu Markdown của bài học**.

### 20.2. Thang chấm gợi ý (100 điểm)

| Nhóm | Điểm tối đa | Minh chứng kỳ vọng |
| --- | ---: | --- |
| Cấu trúc HTML/metadata và sửa lỗi validator | 20 | Source nhất quán, không còn lỗi cấu trúc được xác nhận. |
| Ngữ nghĩa, heading, link, bảng và sơ đồ | 20 | Nội dung hiểu được, có text thay thế và quan hệ dữ liệu. |
| Form và trạng thái lỗi | 20 | Label/constraint/native submit; không báo success giả; server dependency rõ. |
| Bàn phím, screen reader, focus, reflow và tương phản | 20 | Có kiểm tra thủ công và bằng chứng phù hợp. |
| Trạng thái tài nguyên lỗi và tính bền vững | 10 | No-JS/CSS lỗi/media lỗi có đường đọc/tác vụ. |
| Báo cáo có phạm vi và hồi quy | 10 | Ma trận, issue, log, kết quả thật/NOT TESTED trung thực. |
| **Tổng** | **100** | **Không biến điểm thành giấy chứng nhận WCAG.** |

Điểm là **rubric học tập**, không phải một tiêu chuẩn kiểm toán chính thức. Dù điểm tổng cao, nếu form báo thành công giả hoặc link chính không dùng được bằng bàn phím, đó vẫn là **lỗi chặn nhiệm vụ cần sửa**, không nên cho qua chỉ vì đủ điểm.

## 21. Bài thực hành tổng hợp: hoàn thiện `WEBHTML-PAGE-01`

### 21.1. Đề bài và quy tắc làm bài

Bạn được giao hai phiên bản:

- **Phiên bản lỗi** `index-broken.html` ở mục 4.
- **Phiên bản tham khảo** `workshop.html` ở mục 13.

Yêu cầu là **tự chẩn đoán** trước khi đọc lời giải ở mục 22. Bạn có thể tạo file từ các đoạn code trong bài, mở trực tiếp bằng browser để thử những hành vi không cần backend; nếu cần kiểm tra server, dùng hợp đồng test ở mục 14 và chỉ chạy trên môi trường do mình được phép sử dụng.

Giữ nguyên dữ kiện dự án:

```text
Mã: WEBHTML-PAGE-01
Tên: Workshop HTML có ngữ nghĩa
Lịch: 30 phút + 45 phút + 45 phút = 120 phút
Link chương trình: /chuong-trinh
Form: POST /dang-ky
Email hợp lệ: hocvien@example.test
Email không đúng định dạng: email-sai
Success: heading "Yêu cầu đã được ghi nhận"
Server error: heading "Chưa gửi được yêu cầu"
```

### 21.2. Phần A — Dự đoán kết quả validator và DOM

**Câu 1.** Tìm ít nhất **ba lỗi cấu trúc hoặc thuộc tính** trong `index-broken.html` mà validator có lý do để cảnh báo/báo lỗi. Nêu chính xác vị trí markup.

**Câu 2.** Trong đoạn `<p><div class="tip">…</div></p>`, parser HTML có thể làm gì với `p`? Vì sao nhìn bằng mắt có thể không phát hiện?

**Câu 3.** Hai phần tử cùng `id="contact"` tạo rủi ro gì cho `label` và CSS/JS? Hãy viết bộ ID mới.

**Câu 4.** Vì sao `label for="email"` không liên kết đúng với input trong phiên bản lỗi?

**Câu 5.** Thiếu `lang` có thể ảnh hưởng điều gì, và sửa ở đâu?

**Câu 6.** Cấu trúc h1 rồi h3 trong trang này nên được xem xét như thế nào? Chọn heading phù hợp với hai section.

**Câu 7.** Nếu validator báo không có lỗi markup sau khi sửa, còn cần xem DOM trong Elements không? Vì sao?

**Câu 8.** Phân biệt **HTML nguồn**, **DOM** và **accessibility tree** bằng một ví dụ ngay trong bài.

### 21.3. Phần B — Cấu trúc có nghĩa và nội dung tương đương

**Câu 9.** `span onclick` khác `a href` ở ba khía cạnh nào liên quan keyboard, semantics hoặc fallback?

**Câu 10.** Viết một skip link và phần tử nhận đích cho nó. Nêu cách kiểm tra bằng bàn phím.

**Câu 11.** Chuyển bảng lịch của phiên bản lỗi thành bảng có caption, tiêu đề cột/hàng; kiểm tra tổng phút.

**Câu 12.** Vì sao `alt="Hình ảnh"` không đủ cho sơ đồ `html/head/body`?

**Câu 13.** Nếu hình thuần trang trí, `alt=""` có phải là lỗi không? Giải thích.

**Câu 14.** Với SVG inline mô tả cây DOM, nêu các thành phần làm tên/mô tả trở nên dễ truy cập trong bản hoàn chỉnh.

**Câu 15.** Nếu video có một file `track kind="captions"`, vì sao không thể chỉ nhìn markup rồi tuyên bố phụ đề đã tốt?

**Câu 16.** Một link có text “Xem chương trình” nhưng `href` dẫn tới `/xoa-tai-khoan`. Validator có đủ căn cứ xem đây là lỗi nghiệp vụ không? Người kiểm thử phải làm gì?

### 21.4. Phần C — Biểu mẫu và phản hồi

**Câu 17.** Tại sao form ban đầu `method="get"` có thể gây bất lợi khi thu email? POST có tự làm mọi dữ liệu an toàn không?

**Câu 18.** Viết hai controls native có label đúng: input email bắt buộc và checkbox “Gửi thêm bản sao xác nhận”.

**Câu 19.** `email-sai` có thể kích hoạt cờ nào của Constraint Validation API khi input dùng `type=email`? Khi input rỗng và có `required` thì sao?

**Câu 20.** Vì sao nút `type=button` không tự submit? Viết nút phù hợp cho form này.

**Câu 21.** Script của bản lỗi thay `#notice` thành “Đăng ký thành công!” ngay khi click. Người dùng có thể bị hiểu nhầm như thế nào?

**Câu 22.** Với server 503, trang cần có những nội dung gì? Có nên chỉ đổi border input sang màu đỏ?

**Câu 23.** Nêu ba điều kiện để test `POST /dang-ky` được coi là có bằng chứng end-to-end, không chỉ click nút.

**Câu 24.** Nếu mở file HTML bằng `file://` chưa có server, trạng thái kiểm tra submit đến `/dang-ky` nên ghi PASS, FAIL hay NOT TESTED/BLOCKED? Vì sao?

### 21.5. Phần D — Công cụ và kiểm tra thủ công

**Câu 25.** Chọn công cụ/thao tác phù hợp cho: (a) `p` lồng `div`; (b) accessible name của input; (c) focus bị ẩn; (d) request trả 503; (e) alt mô tả sai nghĩa hình.

**Câu 26.** Nêu ít nhất **sáu bước** của một lượt test keyboard từ đầu trang tới form.

**Câu 27.** Xóa `outline` ở `:focus` có luôn vi phạm WCAG không? Cần kiểm tra thực tế điều gì trước khi kết luận?

**Câu 28.** Khi thử màn hình nhỏ và zoom lớn, cần ghi ít nhất **bốn** điều kiện/kết quả để người khác tái hiện.

**Câu 29.** Nếu axe báo **0 violations** ở trạng thái trang mới tải, có thể suy ra form lỗi/server lỗi, phụ đề video và toàn bộ WCAG đã đạt không?

**Câu 30.** Khi chỉ chặn một file analytics ngoài, có thể gọi đó là kiểm tra “no-JS” đầy đủ không?

**Câu 31.** Sơ đồ là SVG inline, không tạo request ảnh riêng. Vậy muốn thử ảnh 404 nên làm thế nào mà không báo sai kết quả?

**Câu 32.** Lighthouse cho điểm cao trong một lượt thử. Nêu ba yếu tố có thể khiến điểm biến động và một lý do không thể dùng điểm ấy làm bằng chứng nghiệp vụ thành công.

### 21.6. Phần E — Hồi quy và bàn giao

**Câu 33.** Sau khi sửa label, vì sao cần thử **click label, Tab, accessibility tree và validation**, thay vì chỉ chạy lại validator?

**Câu 34.** Khi có hai ticket, một về viền nút hơi lệch và một về thông báo thành công giả, ưu tiên ticket nào? Dựa vào tiêu chí gì?

**Câu 35.** Viết tối thiểu **năm trường dữ liệu** trong một báo cáo bug có thể tái hiện.

**Câu 36.** Một test E2E chỉ xác nhận nút “Gửi yêu cầu tài liệu” hiện trên trang. Nó đã chứng minh hoàn thành `AC-07` chưa? Cần thêm assert nào?

**Câu 37.** Nếu không có backend, phần nào của rubric 100 điểm **có thể đánh giá từ file HTML**, phần nào phải đánh dấu chưa kiểm?

**Câu 38.** Giải thích vì sao “đã chạy validator, axe và Lighthouse” vẫn chưa phải kết luận “website đã hoàn thiện” nếu chưa thử hành trình bằng bàn phím và trạng thái lỗi.

### 21.7. Bài tự thực hiện nâng cao

Hãy tự chọn **một** trong hai nhánh độc lập sau; **không cộng dồn điều kiện nếu chưa được yêu cầu**:

**Nhánh N1 — Tập trung form**

Triển khai server test giả định để trả 303/503 theo hợp đồng; viết test thành công, test server lỗi, thử no-JS và ghi một ticket minh họa về phản hồi không đúng.

**Nhánh N2 — Tập trung media**

Thay SVG inline bằng `img` tải từ một file ảnh riêng, giữ mô tả text tương đương. Thử ảnh tải thành công, ảnh 404, màn hình nhỏ và đọc bằng trình đọc màn hình; nếu thêm video, cần có media/captions/transcript thật hoặc đánh dấu phần đó chưa thể kiểm tra.

Ở cả hai nhánh, **không được điền PASS khi chưa có phép kiểm tra thực**. Dữ liệu trong bài chỉ đủ để tính toán và lập kế hoạch; bằng chứng thực tế phải do người học tự thu thập trên môi trường được phép.

## 22. Lời giải và hướng tự đối chiếu

### 22.1. Đáp án phần A — Validator và DOM

**Câu 1.** Ba ví dụ nổi bật trong `index-broken.html`:

- `<p>…<div class="tip">…</div></p>`: `div` không được lồng trong `p` theo mô hình nội dung HTML; parser có thể tự đóng paragraph.
- Hai input cùng `id="contact"`: ID trùng.
- `<label for="email">` không có input `id="email"` tương ứng.

Ngoài ra thiếu `lang`, viewport cần được review, checkbox không có nhãn phù hợp và các phần khác cần kiểm tra. **Không tuyên bố validator cụ thể sẽ dùng chính xác cùng câu chữ lỗi**; hãy đọc thông báo thật khi chạy.

**Câu 2.** Khi gặp `div` trong paragraph, parser có thể kết thúc `p` sớm; thẻ `</p>` phía sau không kết thúc đúng node tác giả nghĩ. CSS có thể khiến trang vẫn trông bình thường, nhưng DOM và selectors/semantics khác dự kiến.

**Câu 3.** ID trong document phải duy nhất. Gán `id="email"` cho input email và `id="copy"` cho checkbox; sửa `label for` liên quan. ID trùng có thể ảnh hưởng việc chọn phần tử, aria reference và liên kết nhãn.

**Câu 4.** `for="email"` yêu cầu phần tử có `id="email"`, nhưng input lại là `id="contact"`. Sửa cả tham chiếu và đảm bảo không trùng ID khác.

**Câu 5.** `lang` cho biết ngôn ngữ chính để công nghệ hỗ trợ và công cụ xử lý phù hợp hơn. Thêm `<html lang="vi">` khi nội dung chính là tiếng Việt.

**Câu 6.** Hai mục “Lịch hoạt động” và “Nhận tài liệu” đều là section trực tiếp dưới h1; dùng `h2` là cách thể hiện phân cấp phù hợp trong ví dụ. Chọn heading dựa trên ý nghĩa, không dựa kích cỡ font.

**Câu 7.** Có. DOM được parser xây dựng và có thể được JavaScript sửa; những node như `tbody` có thể được chèn tự động. Validator source không kiểm tra tất cả trạng thái runtime.

**Câu 8.** Source có thể ghi `table > tr`; DOM browser có thể tạo `table > tbody > tr`; accessibility tree có thể thể hiện table, row, cell và accessible names khác tùy markup. Ba lớp đều hữu ích nhưng không tương đương.

### 22.2. Đáp án phần B — Ngữ nghĩa và media

**Câu 9.** `span onclick` không là native link, thường không Tab tới được, không có Enter navigation mặc định và phụ thuộc JavaScript để điều hướng. `a href` có role link, native keyboard interaction và có thể hoạt động khi JS bị chặn.

**Câu 10.**

```html
<a href="#noi-dung-chinh">Bỏ qua điều hướng</a>
<main id="noi-dung-chinh" tabindex="-1">
  <h1>Workshop HTML có ngữ nghĩa</h1>
</main>
```

Thử Tab để focus link, Enter để chuyển đích; xác minh nội dung chính được đưa vào vùng đọc/focus phù hợp. Khi cần, CSS làm skip link hiện rõ lúc focus.

**Câu 11.** Dùng `<caption>`, `<th scope="col">` cho hai cột “Chủ đề”, “Thời lượng” và `<th scope="row">` cho nhãn chủ đề ở từng hàng, như mẫu mục 8. Dữ kiện: `30 + 45 + 45 = 120` phút.

**Câu 12.** “Hình ảnh” không diễn đạt sơ đồ. Có thể mô tả: “Cây HTML gồm html với hai phần tử con head và body; trong body có main.” Nếu sơ đồ chi tiết hơn, thêm đoạn HTML giải thích những quan hệ không thể tóm tắt gọn.

**Câu 13.** Không. `alt=""` có thể đúng với hình hoàn toàn trang trí để tránh công nghệ hỗ trợ đọc thông tin thừa. Phải xác nhận vai trò hình trong ngữ cảnh.

**Câu 14.** SVG bản hoàn chỉnh có `role="img"`, `aria-labelledby="svg-title svg-desc"`, `<title>` và `<desc>`, bên cạnh figcaption và đoạn văn HTML diễn giải. Cần kiểm tra accessibility tree/browser thực xem tên/mô tả được phơi bày đúng hay không.

**Câu 15.** `track` chỉ khai báo một nguồn phụ đề. File VTT có thể sai chính tả, thiếu lời, sai timing hoặc không mô tả âm thanh có nghĩa. Phải mở media, bật captions, nghe/đọc và so sánh nội dung; transcript/đường thay thế cũng cần hoạt động thật.

**Câu 16.** Validator có thể thấy link có cú pháp `href` đúng. Nhưng đường dẫn sai nghiệp vụ nguy hiểm, cần người thử bấm link, kiểm tra URL/đích thực và so sánh mục tiêu “Xem chương trình”.

### 22.3. Đáp án phần C — Form và server

**Câu 17.** Với GET, form data có thể trở thành query URL, làm email đi vào history/log/referrer theo điều kiện. POST phù hợp hơn cho hành động đăng ký, nhưng **không tự mã hóa request hoặc bảo vệ server**; cần HTTPS và kiểm tra dữ liệu, quyền, logging.

**Câu 18.**

```html
<label for="email">Email nhận tài liệu</label>
<input
  id="email"
  name="email"
  type="email"
  autocomplete="email"
  required>

<label>
  <input type="checkbox" name="copy" value="yes">
  Gửi thêm bản sao xác nhận
</label>
```

Checkbox được lồng trong label để có tên dễ hiểu. Input email có ID duy nhất và `label[for]` trỏ đúng nó.

**Câu 19.** Với `email-sai` trên `type=email`, `validity.typeMismatch` có thể là `true`, `validity.valid` là `false`. Với input rỗng có `required`, `valueMissing` có thể là `true`.

**Câu 20.** `type=button` không kích hoạt submit form native. Dùng:

```html
<button type="submit">Gửi yêu cầu tài liệu</button>
```

**Câu 21.** Người dùng có thể tin rằng server đã nhận yêu cầu khi mã chỉ đặt text trong DOM. Không có bằng chứng về request, xác thực dữ liệu hoặc xử lý thành công. Đây là lỗi chức năng và độ tin cậy cần sửa.

**Câu 22.** Trang lỗi cần heading/văn bản “Chưa gửi được yêu cầu”, lý do hoặc hướng xử lý khi phù hợp, đường thử lại/tiếp tục. Một border đỏ chỉ là dấu hiệu thị giác, không truyền đủ thông tin lỗi.

**Câu 23.** Ít nhất: (1) request thực sự có method POST đến endpoint; (2) response đúng hợp đồng, chẳng hạn 303 sau xử lý; (3) người dùng đến trang có heading “Yêu cầu đã được ghi nhận”. Cần thử đường 503 và không báo thành công giả.

**Câu 24.** `NOT TESTED` hoặc `BLOCKED` có giải thích vì thiếu backend: file HTML không chứa server tiếp nhận POST. Có thể kiểm tra form markup/constraint validation ở client, nhưng không ghi `PASS` cho xử lý đăng ký end-to-end.

### 22.4. Đáp án phần D — Công cụ và thủ công

**Câu 25.**

| Vấn đề | Công cụ/kiểm tra cần dùng |
| --- | --- |
| (a) `p` chứa `div` | Nu HTML Checker, Elements để xem parser sửa DOM. |
| (b) Tên truy cập input | Axe/accessibility tree, thử label bằng click và công nghệ hỗ trợ. |
| (c) Focus bị ẩn | Tab/Shift+Tab thực tế, computed CSS và xem màu nền. |
| (d) Request 503 | Network/response, E2E và kiểm tra thông báo lỗi ở giao diện. |
| (e) Alt sai nội dung | Người đọc đối chiếu hình và văn bản tương đương, không chỉ quét alt tồn tại. |

**Câu 26.** Một chuỗi hợp lý: Tab tới skip link → Enter tới main → Tab tới các link section → đến `details` và bật bằng Space/Enter → Tab tới email → nhập → Tab tới checkbox và Space → Tab tới submit và Enter → xác nhận phản hồi/khôi phục.

**Câu 27.** Không thể kết luận từ một dòng CSS nếu có dấu focus thay thế đủ rõ ở trạng thái đó. Tuy nhiên **xóa outline không có phương án thay thế** làm focus có nguy cơ không nhìn thấy. Phải thử bàn phím và contrast thực ở những vùng nền khác nhau.

**Câu 28.** Ghi browser/version, viewport CSS px/zoom, trạng thái lỗi hoặc UI đang mở, thứ tự thao tác, ảnh/video hoặc mô tả node bị che/cắt, và kết quả mong đợi so với thực.

**Câu 29.** Không. Báo cáo axe không có violation ở trạng thái đầu không chứng nhận mọi tiêu chí WCAG, hành vi server, tính đúng của transcript/phụ đề hoặc lỗi DOM sinh sau khi submit.

**Câu 30.** Không. Chặn một file JS chỉ thử **mất file ấy**. No-JS yêu cầu tắt JavaScript cho trang/context rồi kiểm tra lại các tác vụ thiết yếu.

**Câu 31.** Dùng **một biến thể** chuyển sơ đồ thành `img src` trỏ file ngoài, giữ alt/mô tả HTML, rồi chặn request ảnh ở môi trường được phép. SVG inline không có request `.svg` riêng để trả 404.

**Câu 32.** Các yếu tố: cache, CPU throttling, network, phiên bản trình duyệt/Lighthouse, script ngoài, trạng thái backend. Điểm audit chỉ là một phép đo/phần của chất lượng; nó không xác nhận yêu cầu POST đã được server xử lý đúng.

### 22.5. Đáp án phần E — Hồi quy và bàn giao

**Câu 33.** Validator chủ yếu xác minh markup; click label chứng minh liên kết hành vi, Tab thử keyboard, accessibility tree xem tên truy cập, validation xem dữ liệu lỗi có được phát hiện. Sửa ID có thể ảnh hưởng nhiều reference nên cần kiểm tra liên quan.

**Câu 34.** Thông báo thành công giả thường ưu tiên hơn viền nút lệch, vì nó khiến người dùng **hiểu sai trạng thái nhiệm vụ** và có thể bỏ lỡ việc đăng ký. Đánh giá theo tác động, khả năng tái hiện và rủi ro với người dùng.

**Câu 35.** Ví dụ: ID, môi trường/browser/build, hành trình, bước tái hiện, dữ liệu giả, kết quả thực, kết quả mong đợi, bằng chứng Network/DOM, mức tác động, cách sửa và kiểm tra lại.

**Câu 36.** Chưa. `AC-07` yêu cầu trạng thái kết quả trung thực. Cần thêm assert request/response POST đúng hợp đồng, trang xác nhận hoặc trang lỗi đúng, và thử điều kiện server 503.

**Câu 37.** Có thể đánh giá source/semantics, form client, keyboard, responsive, quét tự động và no-JS (khi đã thực sự chạy file). Phần xử lý server success/error, bảo vệ dữ liệu và end-to-end submit phải **NOT TESTED/BLOCKED** nếu backend không có; không cho trọn điểm của phần chưa đo.

**Câu 38.** Vì ba công cụ chỉ bao phủ các tập rule/metric nhất định. Chúng không luôn phát hiện link trỏ sai nghiệp vụ, nội dung khó hiểu, thông báo thành công giả, lỗi focus sau tương tác hay điều khiển không dùng được bằng phím. **Hành trình người dùng và trạng thái lỗi** là điều kiện bổ sung để kết luận mức độ hoàn thiện trong phạm vi dự án.

### 22.6. Tự đối chiếu nhánh nâng cao

**Nhánh N1 — Form:** kết quả phải cho thấy **POST thực**, response success/error được kiểm tra, có bước thử no-JS và ticket nếu phát hiện phản hồi sai. Không có server hoặc không chạy E2E thì chưa thể khẳng định hoàn thành nhánh.

**Nhánh N2 — Media:** kết quả phải cho thấy **ảnh được yêu cầu thật**, thử trường hợp ảnh 404, xác nhận alt/mô tả, responsive và đọc với công nghệ hỗ trợ. Nếu có video, kiểm tra caption/transcript theo media thật. Nếu không có file media, đánh dấu chưa kiểm chứng, không sáng tác kết quả.

## 23. Những lỗi và ngộ nhận thường gặp khi “hoàn thiện” trang

| Ngộ nhận hoặc cách làm sai | Vấn đề thực tế | Cách kiểm tra/sửa phù hợp |
| --- | --- | --- |
| “Trang nhìn đẹp là HTML đúng.” | Browser có thể phục hồi markup sai, DOM khác source. | Chạy validator và xem Elements. |
| “Validator pass nghĩa đạt WCAG.” | Validator không đánh giá đầy đủ trợ năng/hành vi. | Kết hợp axe, keyboard, AT và review nội dung. |
| “Axe không báo lỗi nghĩa mọi người đều dùng được.” | Nhiều vấn đề ý nghĩa và hành trình nằm ngoài rule tự động. | Kiểm tra người dùng thực và trạng thái khác nhau. |
| “Một điểm Lighthouse cao nghĩa hoàn thiện.” | Điểm đo một tập audit/điều kiện nhất định. | Đo lại có kiểm soát, thử chức năng và lỗi mạng. |
| “Có `alt` là ảnh đã tiếp cận được.” | Alt có thể sai, chung chung hoặc thiếu ý quan trọng. | Đối chiếu ảnh và mô tả/text thay thế. |
| “Ảnh trang trí có `alt=""` là lỗi.” | Alt rỗng có thể đúng cho hình thuần trang trí. | Phân biệt chức năng hình trước khi sửa. |
| “Có `h1` thì các heading còn lại không quan trọng.” | Phân cấp vẫn có thể gây khó tìm nội dung. | Dùng heading theo cấu trúc, review danh sách heading. |
| “Dùng `h3` để chữ nhỏ hơn h2.” | Trộn hình thức và ngữ nghĩa. | Dùng h2 đúng cấp rồi chỉnh CSS. |
| “`div` và `span` có thể thay link/button chỉ bằng `onclick`.” | Thiếu native keyboard/role/submit. | Ưu tiên `a href` và `button`. |
| “Đặt `role=button` lên div là đủ.” | Không tự có Enter/Space hoặc submit behavior. | Dùng button native khi phù hợp. |
| “Label nằm cạnh input là tự liên kết.” | Vị trí nhìn thấy không tạo liên kết lập trình. | Dùng `for`/`id` hoặc lồng input trong label, kiểm tra AT. |
| “Hai node dùng chung ID không ảnh hưởng.” | Label, ARIA, CSS và JS có thể tham chiếu mơ hồ. | Giữ ID duy nhất, chạy validator. |
| “`aria-label` thêm ở mọi nơi càng tốt.” | Có thể ghi đè tên nhìn thấy hoặc làm sai tên truy cập. | Dùng tên native trước, thêm ARIA khi cần. |
| “Tất cả lỗi biểu mẫu chỉ cần viền đỏ.” | Người dùng không biết lỗi gì/cách sửa. | Có text và quan hệ với trường, kiểm tra focus/AT. |
| “`type=email` là kiểm tra đủ ở server.” | Client validation có thể bị bỏ qua. | Server xác minh mọi dữ liệu và quyền. |
| “`button type=button` trong form tự gửi dữ liệu.” | Không thực hiện submit native. | Dùng `type=submit` khi đó là hành động gửi. |
| “Click là đã gửi thành công.” | Request có thể không có hoặc server lỗi. | Xác minh request, response và kết quả giao diện. |
| “Dùng POST nghĩa không cần HTTPS.” | POST không tự mã hóa dữ liệu. | HTTPS, validation, logging an toàn và chính sách server. |
| “Để `button:focus {outline:none}` cho đẹp.” | Có thể mất dấu focus. | Thiết kế `:focus-visible` rõ và thử thực. |
| “Tab qua hai nút là đạt keyboard.” | Còn link, details, checkbox, focus sau lỗi. | Đi hết hành trình và thử đường lỗi. |
| “Accessibility tree chính là trải nghiệm mọi trình đọc màn hình.” | Cách công nghệ hỗ trợ tương tác phụ thuộc phần mềm, browser và ngữ cảnh. | Dùng screen reader thật trong môi trường phù hợp. |
| “Bảng có hai cột thì không cần `th`.” | Quan hệ ô dữ liệu/tiêu đề có thể không rõ. | Caption, `th scope` và kiểm tra nội dung. |
| “SVG inline lỗi tải ảnh 404.” | SVG inline không cần request file ảnh riêng. | Tạo biến thể `img src` để thử lỗi mạng. |
| “Có `track` là phụ đề đã chính xác.” | Nội dung VTT có thể sai, thiếu hoặc không đồng bộ. | Xem/nghe video và đối chiếu caption/transcript. |
| “Tắt một script analytics là đã thử trang không JS.” | Các script khác vẫn có thể chạy. | Tắt JavaScript ở browser/context để test riêng. |
| “Form vẫn hiện khi offline là đã gửi được.” | Request có thể chưa tới server. | Phân biệt giao diện native với xử lý end-to-end. |
| “Không thấy lỗi Console nghĩa trang không có lỗi.” | Sai link/alt/logic có thể không ném exception. | Kiểm tra nhiệm vụ người dùng và Network. |
| “Markup đã sửa nên không cần test lại.” | Sửa ID/structure có thể phá selector hoặc hành vi khác. | Chạy hồi quy tự động và thủ công. |
| “Không có server thì đánh dấu PASS cho endpoint.” | Chưa có bằng chứng hoàn thành. | Dùng `NOT TESTED`/`BLOCKED` có giải thích. |
| “Chụp một screenshot là chứng minh WCAG.” | Ảnh tĩnh không thể hiện Tab/AT/logic server. | Có ma trận test, bước tái hiện và quan sát động. |
| “Thêm nhiều thuộc tính cho validator im là đủ.” | Có thể tạo semantics sai hoặc mất hành vi. | Sửa đúng nguyên nhân, đọc đặc tả và thử chức năng. |

### 23.1. Không sửa lỗi theo kiểu “tắt quy tắc”

Nếu một bộ lint/axe báo vấn đề:

1. Hiểu quy tắc gì đã bị vi phạm.
2. Xác nhận DOM/ngữ cảnh gây ra cảnh báo.
3. Chọn hướng sửa **giữ mục tiêu người dùng**.
4. Kiểm tra hồi quy trên trạng thái liên quan.
5. Nếu đúng là false positive, ghi bằng chứng/phạm vi ngoại lệ theo quy trình dự án.

**Không tắt toàn bộ rule để làm báo cáo đẹp** hoặc thay HTML native bằng role ARIA phức tạp khi chưa cần.

### 23.2. Không chạy kiểm thử an toàn trên tài nguyên ngoài khi không có quyền

Không thử POST lặp nhiều lần, chặn dịch vụ của tổ chức khác hoặc quét hệ thống không được phép. Dùng **localhost/staging và dữ liệu giả** khi luyện tập. Nếu bài yêu cầu kiểm tra route `/dang-ky` mà bạn không có server, hãy **mô tả test cần thực hiện và ghi chưa kiểm chứng**, không gửi dữ liệu vào endpoint ngẫu nhiên.

## 24. Checklist bàn giao trang HTML

### 24.1. Nền tảng tài liệu và ngữ nghĩa

```text
[ ] Có <!doctype html>, html lang, head, meta charset, title, viewport.
[ ] Heading h1/h2... phản ánh đúng cấu trúc và thứ tự nội dung.
[ ] Header, nav, main, section/footer được dùng theo mục đích.
[ ] Link có href thật, tên dễ hiểu, đích được xác minh.
[ ] Skip link có đích đúng và dùng được bằng bàn phím.
[ ] Không có ID trùng hoặc label tham chiếu sai.
[ ] Bảng có caption, tiêu đề cột/hàng và dữ liệu đúng.
[ ] Ảnh/sơ đồ có text alternative đúng ngữ cảnh.
[ ] Media tùy chọn có caption/transcript hoặc đường thay thế phù hợp.
```

### 24.2. Validator và DOM

```text
[ ] Đã chọn đầu vào HTML đúng cho validator, không rò dữ liệu thật.
[ ] Đã lưu công cụ/version và thông báo lỗi thực tế.
[ ] Đã sửa nguồn của các lỗi lồng thẻ, thuộc tính, ID.
[ ] Chạy lại validator sau khi sửa.
[ ] Đã so sánh source với DOM trong DevTools Elements.
[ ] Nếu JS tạo nội dung, đã kiểm tra DOM sau tương tác.
[ ] Không nhầm validator pass với mọi tiêu chí trợ năng pass.
```

### 24.3. Trợ năng tự động và thủ công

```text
[ ] Đã chạy audit trợ năng tại trạng thái được xác định.
[ ] Đã thử Tab/Shift+Tab, Enter/Space qua hành trình.
[ ] Focus có thể nhìn thấy, không bị che hoặc mắc kẹt.
[ ] Input có tên và hướng dẫn; checkbox có label đúng.
[ ] Lỗi hiển thị bằng chữ, có cách sửa và thử lại.
[ ] Đã kiểm tra heading, link, bảng, form bằng công nghệ hỗ trợ.
[ ] Đã xem tương phản chữ/điều khiển tại các trạng thái cần thiết.
[ ] Đã thử mobile viewport, tăng cỡ chữ và zoom phù hợp.
[ ] Alt/caption/transcript được người kiểm tra đối chiếu nội dung.
[ ] Không tự kết luận đạt WCAG chỉ từ công cụ tự động.
```

### 24.4. Chức năng, tải lỗi và server

```text
[ ] Form dùng method/action/button type phù hợp.
[ ] Đã thử input rỗng, email sai và email hợp lệ.
[ ] Không hiện thông báo thành công khi chưa có căn cứ từ server.
[ ] Backend test trả response thành công/lỗi đúng hợp đồng khi có.
[ ] Nếu chưa có backend, trạng thái submit E2E là NOT TESTED/BLOCKED.
[ ] Nội dung chính vẫn có khi tắt JS.
[ ] CSS lỗi không khiến văn bản/link/form mất ngữ nghĩa.
[ ] Media/ảnh ngoài lỗi không làm mất thông tin cốt lõi.
[ ] Đã thử mạng chậm hoặc lỗi server ở môi trường được phép.
[ ] Không đưa credential/thông tin nhạy cảm vào test hay report.
```

### 24.5. Báo cáo và phát hành

```text
[ ] Có ID dự án, build, browser, viewport, network state.
[ ] Có ma trận hành trình và tiêu chí PASS/FAIL/NOT TESTED.
[ ] Mỗi bug có bước tái hiện, kết quả thực và kết quả mong đợi.
[ ] Bằng chứng liên quan được lưu theo quy định bảo mật.
[ ] Lỗi chặn nhiệm vụ đã được ưu tiên xử lý.
[ ] Sau sửa đã chạy lại validator/audit liên quan.
[ ] Sau sửa đã đi lại hành trình bàn phím, form, lỗi và responsive.
[ ] Có ghi rõ những trang/tính năng chưa được kiểm thử.
[ ] Kết luận chất lượng chỉ áp dụng trong phạm vi đã kiểm chứng.
```

## 25. Tài liệu tra cứu

Những nguồn sau giúp đối chiếu chuẩn, cách dùng công cụ và các yêu cầu đánh giá. Chọn **phiên bản chuẩn/công cụ thực tế** khi thực hiện dự án:

- [WHATWG HTML Living Standard](https://html.spec.whatwg.org/multipage/): phần tử, cấu trúc, parser, bảng, form và thuộc tính HTML.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra markup HTML của URL, file hoặc source.
- [W3C WAI — Evaluating Web Accessibility Overview](https://www.w3.org/WAI/test-evaluate/): phương pháp đánh giá trợ năng kết hợp công cụ và con người.
- [W3C WAI — Easy Checks](https://www.w3.org/WAI/test-evaluate/preliminary/): title, headings, images, keyboard và kiểm tra sơ bộ.
- [W3C WAI — WCAG 2 Overview](https://www.w3.org/WAI/standards-guidelines/wcag/): các phiên bản và mức tuân thủ WCAG.
- [W3C WAI — WCAG 2.2](https://www.w3.org/TR/WCAG22/): success criteria và các điều kiện/ngoại lệ chính xác.
- [W3C WAI — WCAG-EM](https://www.w3.org/TR/WCAG-EM/): phương pháp đánh giá khả năng tiếp cận website theo phạm vi và quy trình.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn và thông báo lỗi form.
- [W3C WAI — Tables Tutorial](https://www.w3.org/WAI/tutorials/tables/): caption, headers và cấu trúc dữ liệu bảng.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): lựa chọn text alternative theo chức năng của hình.
- [W3C WAI — Media Accessibility User Requirements](https://www.w3.org/TR/media-accessibility-reqs/): phụ đề, bản chép và nhu cầu tiếp cận media.
- [MDN — HTML](https://developer.mozilla.org/en-US/docs/Web/HTML): ngữ nghĩa HTML, forms, tables và cấu trúc.
- [MDN — Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): `ValidityState`, ràng buộc và hành vi form.
- [MDN — `:focus-visible`](https://developer.mozilla.org/en-US/docs/Web/CSS/:focus-visible): dấu focus cho điều khiển theo tương tác.
- [axe-core](https://github.com/dequelabs/axe-core): công cụ phân tích lỗi trợ năng có quy tắc tự động.
- [Playwright — Testing](https://playwright.dev/docs/intro): viết kiểm thử trình duyệt.
- [Playwright — Locators](https://playwright.dev/docs/locators): chọn phần tử theo role và accessible name.
- [Lighthouse](https://developer.chrome.com/docs/lighthouse/overview/): audit performance, accessibility và những hạng mục được hỗ trợ.
- [Chrome DevTools — Elements](https://developer.chrome.com/docs/devtools/dom/): quan sát DOM và sửa thử cấu trúc.
- [Chrome DevTools — Network](https://developer.chrome.com/docs/devtools/network/): request, response, trạng thái lỗi và request blocking.
- [Chrome DevTools — Performance](https://developer.chrome.com/docs/devtools/performance/): quan sát tải, scripting và render.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): bối cảnh an toàn web vượt ngoài HTML validation.

**Tra cứu chuẩn là một phần của quá trình học, không phải bằng chứng đã kiểm thử.** Báo cáo chỉ nên ghi PASS khi đã có phép kiểm tra với môi trường, trạng thái và kết quả quan sát được.

## Ghi nhớ

Để **hoàn thiện tài liệu HTML qua validator và kiểm tra khả năng tiếp cận**, hãy bắt đầu bằng **mục tiêu và hành trình người dùng**, không phải bảng điểm của công cụ. Dùng validator tìm lỗi cú pháp, mô hình nội dung, ID và thuộc tính; sau đó xem DOM mà parser thực sự tạo, kiểm tra role/name trong accessibility tree và quét những lỗi có thể tự động phát hiện. **Validator pass không tự có nghĩa trang dễ dùng; không có violation từ axe không có nghĩa mọi tiêu chí WCAG đã đạt.**

Hãy sửa bằng **HTML native, đúng ngữ nghĩa**: h1/h2 có cấp hợp lý, `a href` cho điều hướng, `button type="submit"` cho gửi form, `label` liên kết đúng, bảng có caption và tiêu đề, ảnh/sơ đồ có mô tả tương đương. Kiểm tra thủ công với **bàn phím, công nghệ hỗ trợ, zoom, màn hình nhỏ và trạng thái lỗi**; thử nội dung khi JavaScript, CSS hoặc ảnh tải chậm/thất bại. Tách **kiểm tra giao diện client** khỏi **xác nhận tác vụ đầu cuối qua server**, tuyệt đối không báo đăng ký thành công khi chưa có kết quả xử lý.

Cuối cùng, bàn giao **source đã sửa, ma trận kiểm thử, báo cáo lỗi và bằng chứng hồi quy**. Dùng trạng thái **PASS, FAIL, NOT TESTED/BLOCKED** trung thực theo những gì đã kiểm. Một trang được hoàn thiện tốt là trang **đúng cấu trúc, hiểu được, điều khiển được, phản hồi đúng, có đường dự phòng và có thể kiểm chứng lại**, không chỉ là trang “không có cảnh báo”.
