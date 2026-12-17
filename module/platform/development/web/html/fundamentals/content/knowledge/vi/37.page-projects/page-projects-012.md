# Đồ án trang hội thảo đa ngôn ngữ có lịch, đăng ký và kiểm tra khi thiếu CSS hoặc JavaScript

Một hội thảo trực tuyến về HTML cần phục vụ người tham dự sử dụng **tiếng Việt** và **tiếng Anh**. Người tham dự cần biết thời gian, phiên trình bày, diễn giả, cách đăng ký và những điều cần chuẩn bị. Họ có thể mở trang bằng thiết bị di động, gặp mạng chậm, tắt JavaScript, hoặc dùng trình đọc màn hình. Nếu trang chỉ dựng nội dung qua JavaScript, tạo điều hướng từ các `div` có sự kiện click, hoặc giấu lịch đằng sau bảng CSS phức tạp, chỉ một tài nguyên bị lỗi cũng có thể khiến người tham dự không đọc được giờ bắt đầu hoặc không thể gửi đăng ký.

Đồ án này hướng dẫn xây dựng một **trang hội thảo HTML-first đa ngôn ngữ**, gồm lịch trình và biểu mẫu đăng ký có đường gửi về máy chủ. CSS nâng cấp bố cục; JavaScript có thể thêm tính năng lọc nhanh lịch, nhưng **không phải điều kiện để đọc lịch hoặc gửi đăng ký**.

Đây là bài trong chương **Mẫu trang và thực hành** thuộc học phần **WEB_HTML**. Trọng tâm là áp dụng HTML đúng ngữ nghĩa, dễ tiếp cận, dùng liên kết, bảng và biểu mẫu có chủ đích, đồng thời hiểu cách browser phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn dùng được khi CSS, JavaScript hoặc ảnh tải chậm hay lỗi.

> **Tiêu chí cốt lõi:** Khi chặn hoàn toàn CSS và JavaScript, người dùng vẫn xác định được ngôn ngữ trang, ngày–giờ–múi giờ của hội thảo, lịch từng phiên, lựa chọn đăng ký và thông báo thành công/thất bại sau khi gửi biểu mẫu đến máy chủ.

## 1. Mục tiêu học tập

Sau đồ án, bạn có thể:

1. Chuyển đề bài của một website hội thảo thành **các mục tiêu người dùng và tiêu chí nghiệm thu**.
2. Lập bộ dữ liệu lịch trình chung có thời gian, múi giờ, ID phiên, tiêu đề, mô tả và các bản dịch.
3. Tạo hai URL ngôn ngữ hoạt động độc lập thay vì trông chờ JavaScript dịch toàn bộ trang.
4. Khai báo `lang`, `title`, `meta charset`, viewport và `link rel="alternate" hreflang` đúng vai trò.
5. Tạo điều hướng đổi ngôn ngữ bằng `a href` thật, có tên link phù hợp với ngôn ngữ hiển thị.
6. Dùng `header`, `nav`, `main`, `section`, `footer` và heading theo thứ bậc nội dung.
7. Trình bày lịch hội thảo bằng `table` có `caption`, `th scope` và `time datetime`.
8. Phân biệt thời gian hiển thị theo ngôn ngữ với **thời điểm tuyệt đối kèm offset/múi giờ**.
9. Viết form đăng ký có `action`, `method`, `label`, `name`, `required`, email validation và submit native.
10. Định nghĩa hợp đồng backend để xử lý CSRF, xác thực, lỗi, giới hạn chỗ và xác nhận đăng ký.
11. Tạo trang cảm ơn và response báo lỗi rõ ràng; tránh ghi nhận thành công giả khi mạng/server thất bại.
12. Thiết kế CSS một cột làm nền và bố cục nâng cao bằng media queries hoặc Grid khi được hỗ trợ.
13. Dùng JavaScript để **lọc nhanh lịch** mà không loại bỏ đường lọc bằng GET trên máy chủ.
14. Bảo toàn tương tác bằng bàn phím, thứ tự focus và thông tin cho trình đọc màn hình.
15. Kiểm tra trường hợp CSS không tải, CSS chỉ tải một phần, JS lỗi, ảnh lỗi, mạng chậm và zoom.
16. Tránh lỗi đa ngôn ngữ: dịch không đồng bộ, đường link sai vùng ngôn ngữ, format ngày mơ hồ, thiếu nội dung tương đương.
17. Lập ma trận thử nghiệm, phân loại lỗi, viết báo cáo nghiệm thu và cách bàn giao.
18. Hoàn thành các bài tập kèm đáp án, tự đối chiếu với checklist phát hành.

## 2. Dữ kiện đề bài: hội thảo minh họa

Để bài có thể thực hành độc lập, toàn bộ ví dụ dùng **một sự kiện giả định** có thông số nhất quán. Đây không phải sự kiện thật và chưa có máy chủ đăng ký đang hoạt động.

| Trường | Giá trị minh họa |
| --- | --- |
| ID sự kiện | `html-day-2027` |
| Tên tiếng Việt | **Ngày hội HTML bền vững 2027** |
| Tên tiếng Anh | **Resilient HTML Day 2027** |
| Ngày | **20/03/2027** |
| Thời gian toàn sự kiện | **08:30–16:30** |
| Múi giờ | **Asia/Ho_Chi_Minh (UTC+07:00)** |
| Hình thức | **Trực tuyến** |
| Ngôn ngữ nội dung | **Tiếng Việt / English** |
| Trang tiếng Việt | `/vi/hoi-thao` |
| Trang tiếng Anh | `/en/conference` |
| Endpoint đăng ký tiếng Việt | `POST /vi/dang-ky` |
| Endpoint đăng ký tiếng Anh | `POST /en/register` |
| URL kết quả thành công | `/vi/dang-ky/thanh-cong` hoặc `/en/register/success` |
| Lọc lịch bằng GET | `GET /vi/hoi-thao?topic=forms` hoặc tương ứng tiếng Anh |

### 2.1. Lịch trình thống nhất cho hai ngôn ngữ

| Giờ bắt đầu | Giờ kết thúc | Mã | Nội dung tiếng Việt | Chủ đề |
| --- | --- | --- | --- | --- |
| 08:30 | 09:00 | `check-in` | Đón tiếp trực tuyến | `general` |
| 09:00 | 09:30 | `opening` | Khai mạc: HTML có ngữ nghĩa | `semantic` |
| 09:45 | 10:45 | `forms` | Biểu mẫu hoạt động khi thiếu JavaScript | `forms` |
| 11:00 | 12:00 | `resilience` | Nội dung còn đọc được khi tài nguyên lỗi | `semantic` |
| 13:30 | 14:30 | `i18n` | Xây dựng trang đa ngôn ngữ | `semantic` |
| 14:45 | 15:45 | `a11y` | Kiểm tra khả năng tiếp cận | `accessibility` |
| 15:45 | 16:30 | `closing` | Hỏi đáp và tổng kết | `general` |

Giữa các phiên có khoảng nghỉ. Không cần tạo những phiên không tồn tại chỉ để lấp đầy mọi phút. Người dùng phải đọc được giờ bắt đầu và kết thúc của từng mục bằng chữ, không phụ thuộc hình ảnh lịch.

### 2.2. Phiên cần đăng ký ưu tiên

Người tham dự chọn **một phiên quan tâm nhất** trong biểu mẫu:

| Giá trị gửi lên server | Tiếng Việt | English |
| --- | --- | --- |
| `opening` | Khai mạc: HTML có ngữ nghĩa | Opening: Semantic HTML |
| `forms` | Biểu mẫu không phụ thuộc JavaScript | Forms without JavaScript |
| `a11y` | Kiểm tra khả năng tiếp cận | Accessibility testing |

Đây là lựa chọn ưu tiên để cá nhân hóa thông tin, **không phải** bảo đảm chỗ ngồi ở một phiên chưa được server xác nhận.

### 2.3. Dữ liệu cần có ở form

- Họ tên (`full_name`).
- Email (`email`).
- Phiên quan tâm (`session`).
- CSRF token do server tạo/phát hành theo phiên, nếu ứng dụng dùng cookie-based session.
- Nút gửi `type="submit"`.

Không thu mật khẩu, ngày sinh, số định danh hay địa chỉ nhà cho mục tiêu đơn giản này. Nếu cần chấp thuận xử lý dữ liệu, phải thiết kế thông báo quyền riêng tư và cơ sở xử lý phù hợp thực tế, không chèn checkbox mang tính hình thức mà chưa có chính sách.

### 2.4. Tách dữ kiện ổn định và văn bản dịch

Các **mã phiên**, thời gian và đường xử lý có một bộ nguồn chung; title, mô tả, link label và lỗi được dịch. Một trang tiếng Anh không tự động đồng nghĩa múi giờ được chuyển thành giờ địa phương của người đọc.

## 3. Deliverables: hồ sơ cần bàn giao

Đồ án hoàn thành về mặt xây dựng khi có:

1. Trang HTML tiếng Việt `/vi/hoi-thao` với cấu trúc và lịch đầy đủ.
2. Trang HTML tiếng Anh `/en/conference` với cùng dữ kiện sự kiện.
3. Stylesheet `/assets/conference.css` để cải thiện trình bày, không giữ thông tin cốt lõi.
4. Script tùy chọn `/assets/agenda-filter.js` chỉ thêm lọc tức thì; GET filter ở server vẫn hoạt động.
5. Hợp đồng backend cho POST đăng ký và response lỗi/thành công theo ngôn ngữ.
6. Hai mẫu trang phản hồi thành công, lỗi đăng ký hoặc hướng dẫn rõ khi có lỗi.
7. Bảng đối chiếu lịch tiếng Việt/tiếng Anh, bao gồm ID và mốc giờ.
8. Kịch bản kiểm thử **CSS-off**, **JS-off**, **images-off**, CSS/JS chậm, bàn phím, screen reader và backend error.
9. Báo cáo PASS/FAIL/NOT TESTED có bằng chứng; không tuyên bố server đã chạy nếu mới chỉ viết HTML minh họa.

### 3.1. Cấu trúc triển khai gợi ý

```text
Trang trả về bởi server:
  /vi/hoi-thao
  /en/conference

Endpoint:
  GET  /vi/hoi-thao?topic=...
  GET  /en/conference?topic=...
  POST /vi/dang-ky
  POST /en/register
  GET  /vi/dang-ky/thanh-cong
  GET  /en/register/success

Tài nguyên tĩnh:
  /assets/conference.css
  /assets/agenda-filter.js
  /images/html-day-banner.webp (không bắt buộc)
```

Không cần dùng một framework cụ thể để hoàn thành đồ án. Một server-rendered HTML template cũng đáp ứng nếu giữ đúng chức năng và bảo mật.

### 3.2. Chức năng phải tồn tại không cần JS

Đọc giờ, xem lịch, đổi ngôn ngữ bằng link, lọc theo chủ đề bằng form GET và đăng ký bằng POST. JavaScript chỉ nâng trải nghiệm lọc lịch trên trang.

### 3.3. Những gì **không** thuộc kết quả hiện tại

Mã HTML minh họa không tự triển khai SMTP, database, xác nhận email hoặc đăng ký thật. Phần backend được quy định bằng hợp đồng rõ ràng để nhóm thực hiện riêng; mọi tuyên bố Pass về endpoint phải được kiểm chứng sau khi triển khai.

## 4. Mô hình nội dung đa ngôn ngữ: hai URL độc lập

**Chiến lược chính:** server cung cấp HTML hoàn chỉnh cho từng URL.

- `/vi/hoi-thao` có `<html lang="vi">`, nội dung và control bằng tiếng Việt.
- `/en/conference` có `<html lang="en">`, nội dung và control bằng tiếng Anh.
- Mỗi trang có một link thật tới bản dịch đối ứng.
- Cả hai chứa cùng thời điểm, cùng ID phiên và cùng chức năng đăng ký.

### 4.1. Vì sao không dùng JavaScript làm đường dịch duy nhất?

Mẫu kém bền vững:

```html
<div id="app"></div>
<script src="/assets/render-translation.js"></script>
```

Nếu script bị chặn hoặc bundle lỗi, trang không có nội dung. Với HTML-first:

```html
<main>
  <h1>Ngày hội HTML bền vững 2027</h1>
  <p>20/03/2027, 08:30–16:30 (UTC+07:00).</p>
</main>
```

Các thông tin chính có sẵn trước khi JS chạy.

### 4.2. `lang` của tài liệu

```html
<html lang="vi">
```

Thuộc tính `lang` giúp công nghệ hỗ trợ và browser biết ngôn ngữ tài liệu. Không gắn `lang="en"` cho một trang tiếng Việt chỉ vì có nút “English” trong điều hướng.

### 4.3. Tên link đổi ngôn ngữ

Trên bản tiếng Việt:

```html
<nav aria-label="Ngôn ngữ">
  <a href="/vi/hoi-thao" lang="vi" aria-current="page">
    Tiếng Việt
  </a>

  <a href="/en/conference" lang="en" hreflang="en">
    English
  </a>
</nav>
```

Trên bản tiếng Anh:

```html
<nav aria-label="Language">
  <a href="/vi/hoi-thao" lang="vi" hreflang="vi">
    Tiếng Việt
  </a>

  <a href="/en/conference" lang="en" aria-current="page">
    English
  </a>
</nav>
```

`lang` nói ngôn ngữ của **nội dung trong phần tử**; `hreflang` là gợi ý về ngôn ngữ tài nguyên **được liên kết đến**; `aria-current="page"` biểu thị link tới trang hiện tại.

### 4.4. `link rel="alternate" hreflang` trong `head`

```html
<link
  rel="alternate"
  hreflang="vi"
  href="https://events.example.org/vi/hoi-thao">

<link
  rel="alternate"
  hreflang="en"
  href="https://events.example.org/en/conference">
```

Đây là thông tin quan hệ phiên bản ngôn ngữ cho tác nhân xử lý phù hợp. Nó **không tạo điều khiển đổi ngôn ngữ**; người dùng vẫn cần `a href` thực trong body.

### 4.5. Hreflang không phải dịch máy

Nếu trang tiếng Anh chỉ có heading bằng tiếng Anh còn lịch và lỗi form vẫn tiếng Việt, nó **chưa phải** một bản dịch đủ dùng. Các label, helper text, thông báo server, tiêu đề lịch và trang cảm ơn cũng phải theo ngôn ngữ.

### 4.6. Đừng tự chuyển hướng chỉ dựa trên browser language

Tự động redirect có thể làm người dùng không chọn được ngôn ngữ mong muốn. Có thể đề xuất ngôn ngữ dựa trên `Accept-Language`, nhưng cần giữ URL cụ thể, quyền đổi ngôn ngữ và trạng thái lựa chọn rõ ràng.

## 5. Dữ liệu dịch dùng chung: invariant và localized strings

Một cấu trúc dữ liệu khái niệm:

```json
{
  "eventId": "html-day-2027",
  "date": "2027-03-20",
  "timeZone": "Asia/Ho_Chi_Minh",
  "offset": "+07:00",
  "start": "08:30",
  "end": "16:30",
  "sessions": [
    {
      "id": "opening",
      "start": "09:00",
      "end": "09:30",
      "topic": "semantic",
      "title": {
        "vi": "Khai mạc: HTML có ngữ nghĩa",
        "en": "Opening: Semantic HTML"
      }
    },
    {
      "id": "forms",
      "start": "09:45",
      "end": "10:45",
      "topic": "forms",
      "title": {
        "vi": "Biểu mẫu hoạt động khi thiếu JavaScript",
        "en": "Forms that work without JavaScript"
      }
    },
    {
      "id": "a11y",
      "start": "14:45",
      "end": "15:45",
      "topic": "accessibility",
      "title": {
        "vi": "Kiểm tra khả năng tiếp cận",
        "en": "Accessibility testing"
      }
    }
  ]
}
```

### 5.1. Mẫu JSON này không phải toàn bộ lịch

Để ngắn gọn, mã JSON chỉ thể hiện ba phiên có trong danh sách đăng ký ưu tiên. Các phiên còn lại phải có trong nguồn dữ liệu hoàn chỉnh khi triển khai. **Không được** âm thầm bỏ bốn dòng lịch vì ví dụ JSON rút gọn.

### 5.2. Mã định danh không được dịch

Ví dụ `forms` vẫn là `forms` trên cả hai URL. Nhờ vậy, backend không cần suy “Biểu mẫu” và “Forms” có phải cùng phiên không.

### 5.3. Dữ liệu thời gian cần xác minh

`2027-03-20T09:45:00+07:00` là một thời điểm có offset rõ. Nếu dữ liệu thực có daylight saving hoặc nhiều múi giờ, chỉ lưu một offset cố định có thể không đủ; cần dùng IANA timezone và quy tắc ngày tháng thích hợp. Ví dụ này ở **Asia/Ho_Chi_Minh, UTC+07:00**.

### 5.4. Nội dung lỗi cũng thuộc phạm vi dịch

Không được để form tiếng Anh báo “Email không hợp lệ” nếu người dùng đang ở `/en/register`. Các thông điệp lỗi, xác nhận, thông báo phiên hết chỗ và email giao dịch nếu có đều phải được dịch.

## 6. Cấu trúc tài liệu HTML-first

Bản trang tiếng Việt cần tối thiểu:

```text
html[lang=vi]
  head
    title, meta charset, viewport, description
    alternate language links
    CSS và defer JS tùy chọn
  body
    skip link
    header
      tên hội thảo
      nav các mục chính
      nav đổi ngôn ngữ
    main#main
      phần giới thiệu
      section#agenda: lịch
      section#registration: form đăng ký
      section#faq: hướng dẫn tham gia
    footer
      liên kết hỗ trợ/chính sách
```

### 6.1. `main` và heading

Một tài liệu cần vùng nội dung chính rõ ràng và các heading có cấp bậc hợp lý. Không dùng `<div class="title">` làm heading chỉ vì CSS làm chữ lớn.

### 6.2. Link điều hướng là link

```html
<a href="#agenda">Xem lịch</a>
<a href="#registration">Đăng ký</a>
```

Khi JS lỗi, các link fragment vẫn điều hướng đến ID trên cùng tài liệu. Đừng thay bằng `<div onclick="scrollToAgenda()">`.

### 6.3. Skip link

```html
<a href="#main">Bỏ qua điều hướng</a>
```

Khi CSS bị chặn, skip link có thể hiện trực tiếp; điều đó thường giúp hơn là làm biến mất tính năng bỏ qua thanh nav dài.

### 6.4. Nội dung video/ảnh là bổ sung

Nếu có banner ảnh, dùng alt đúng vai trò; tên, giờ và link vẫn là chữ thật. Một poster lớn không được là nguồn duy nhất chứa địa điểm hoặc thời gian.

## 7. Dùng `time datetime` cho lịch và múi giờ

### 7.1. Thời điểm có offset

```html
<time datetime="2027-03-20T09:00:00+07:00">
  09:00
</time>
```

Nội dung người đọc là `09:00`; giá trị máy đọc được gắn ngày, giờ và offset.

### 7.2. Ngày hội thảo

```html
<time datetime="2027-03-20">
  20/03/2027
</time>
```

Trên bản tiếng Anh:

```html
<time datetime="2027-03-20">
  March 20, 2027
</time>
```

Cùng một giá trị `datetime` nhưng cách trình bày được dịch cho người đọc.

### 7.3. Giờ kết thúc

```html
<time datetime="2027-03-20T16:30:00+07:00">
  16:30
</time>
```

### 7.4. Không giả định `time` tự đổi múi giờ

`<time>` không làm browser tự động chuyển 09:00 theo múi giờ của mỗi người. Trang phải **ghi rõ** lịch đang theo Asia/Ho_Chi_Minh (UTC+07:00), và nếu có tính năng chuyển múi giờ bằng JS thì đó là lớp nâng cao, không thay mốc gốc.

### 7.5. Không chỉ viết “09:00–16:30”

Nếu người tham dự từ quốc gia khác, thiếu ngày và múi giờ có thể gây hiểu nhầm. Trong phần giới thiệu và caption của lịch, nêu rõ **20/03/2027, UTC+07:00**.

## 8. Chọn cách trình bày lịch: table hay list?

Lịch hội thảo có nhiều dòng, cột “Bắt đầu / Kết thúc / Phiên / Chủ đề” — đây là **dữ liệu bảng**; `table` phù hợp.

### 8.1. Lý do dùng `table`

- Mỗi hàng tương ứng một phiên/khoảng mục.
- Mối quan hệ giờ–phiên được đọc theo cột.
- `caption` mô tả toàn bộ bảng.
- `th scope` giúp công nghệ hỗ trợ định vị header.
- Khi CSS lỗi, browser vẫn có ngữ nghĩa bảng.

### 8.2. Tránh bảng để làm bố cục toàn trang

Bảng dữ liệu lịch khác `table` chỉ để đặt sidebar bên trái/main bên phải. Với bố cục page shell, dùng `main`/`nav` và CSS; với dữ liệu lịch, giữ `table`.

### 8.3. Tiêu đề bảng

```html
<table>
  <caption>
    Lịch ngày 20/03/2027, giờ Việt Nam (UTC+07:00)
  </caption>
  <thead>
    <tr>
      <th scope="col">Bắt đầu</th>
      <th scope="col">Kết thúc</th>
      <th scope="col">Phiên</th>
      <th scope="col">Chủ đề</th>
    </tr>
  </thead>
  <tbody>
    <!-- Các hàng lịch -->
  </tbody>
</table>
```

### 8.4. Thời gian làm header hàng

Nếu dùng `<th scope="row">` cho giờ bắt đầu, bảng có một nhãn hàng tự nhiên; các cột còn lại có header cột rõ. Giữ cấu trúc nhất quán, tránh lồng các `th` không rõ vai trò.

### 8.5. Responsive không có nghĩa đổi bảng thành `div`

Trên mobile, có thể đặt bảng trong vùng scroll ngang có tên rõ và thêm CSS responsive. Khi CSS lỗi, dữ liệu còn nguyên; không tạo bản lịch thứ hai ẩn bằng CSS gây lặp đối với screen reader.

## 9. Mẫu trang tiếng Việt: HTML hoàn chỉnh làm nền

Mẫu dưới đây mô tả **response HTML** cho `GET /vi/hoi-thao` khi chưa lọc chủ đề. Các tên miền, asset và endpoint đều minh họa; server cần triển khai thực tế và thay chuỗi template `{{csrf_token}}` bằng token được tạo an toàn theo session.

### 9.1. Toàn bộ `/vi/hoi-thao`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">

  <meta
    name="viewport"
    content="width=device-width, initial-scale=1">

  <title>Ngày hội HTML bền vững 2027 | Lịch và đăng ký</title>

  <meta
    name="description"
    content="Hội thảo trực tuyến ngày 20/03/2027:
             lịch theo UTC+07:00 và biểu mẫu đăng ký.">

  <link
    rel="alternate"
    hreflang="vi"
    href="https://events.example.org/vi/hoi-thao">

  <link
    rel="alternate"
    hreflang="en"
    href="https://events.example.org/en/conference">

  <link rel="stylesheet" href="/assets/conference.css">
  <script src="/assets/agenda-filter.js" defer></script>
</head>

<body>
  <a class="skip-link" href="#main">
    Bỏ qua điều hướng
  </a>

  <header class="site-header">
    <p class="site-name">WEB_HTML — Hội thảo thực hành</p>

    <h1>Ngày hội HTML bền vững 2027</h1>

    <p>
      <time datetime="2027-03-20">20/03/2027</time>,
      từ
      <time datetime="2027-03-20T08:30:00+07:00">08:30</time>
      đến
      <time datetime="2027-03-20T16:30:00+07:00">16:30</time>
      — giờ Việt Nam (Asia/Ho_Chi_Minh, UTC+07:00).
    </p>

    <p>Hình thức: trực tuyến.</p>

    <nav aria-label="Điều hướng nội dung">
      <ul class="site-nav">
        <li><a href="#overview">Giới thiệu</a></li>
        <li><a href="#agenda">Lịch hội thảo</a></li>
        <li><a href="#registration">Đăng ký</a></li>
        <li><a href="#faq">Câu hỏi thường gặp</a></li>
      </ul>
    </nav>

    <nav aria-label="Chọn ngôn ngữ">
      <ul class="language-nav">
        <li>
          <a
            href="/vi/hoi-thao"
            lang="vi"
            aria-current="page">
            Tiếng Việt
          </a>
        </li>
        <li>
          <a
            href="/en/conference"
            lang="en"
            hreflang="en">
            English
          </a>
        </li>
      </ul>
    </nav>
  </header>

  <main id="main">
    <section id="overview" aria-labelledby="overview-title">
      <h2 id="overview-title">Giới thiệu</h2>

      <p>
        Hội thảo trao đổi về cấu trúc HTML,
        biểu mẫu, đa ngôn ngữ và khả năng
        sử dụng khi tài nguyên tải chậm hoặc lỗi.
      </p>

      <p>
        Bạn có thể đọc lịch và đăng ký
        ngay cả khi trình duyệt không chạy JavaScript.
      </p>

      <p>
        Đường tham dự trực tuyến chỉ được cung cấp
        sau khi đăng ký được hệ thống xác nhận.
      </p>
    </section>

    <section id="agenda" aria-labelledby="agenda-title">
      <h2 id="agenda-title">Lịch hội thảo</h2>

      <p>
        Tất cả thời gian bên dưới thuộc
        <strong>20/03/2027, UTC+07:00</strong>.
      </p>

      <form
        id="agenda-filter"
        action="/vi/hoi-thao"
        method="get">
        <label for="topic">
          Lọc lịch theo chủ đề
        </label>

        <select id="topic" name="topic">
          <option value="all" selected>Tất cả</option>
          <option value="semantic">Cấu trúc HTML</option>
          <option value="forms">Biểu mẫu</option>
          <option value="accessibility">
            Khả năng tiếp cận
          </option>
        </select>

        <button type="submit">Áp dụng bộ lọc</button>
      </form>

      <p id="filter-count" aria-live="polite"></p>

      <div
        class="agenda-scroll"
        role="region"
        aria-label="Khu vực cuộn lịch hội thảo"
        tabindex="0">

        <table class="agenda-table">
          <caption>
            Lịch ngày 20/03/2027 (UTC+07:00)
          </caption>

          <thead>
            <tr>
              <th scope="col">Bắt đầu</th>
              <th scope="col">Kết thúc</th>
              <th scope="col">Phiên</th>
              <th scope="col">Chủ đề</th>
            </tr>
          </thead>

          <tbody>
            <tr class="agenda-row" data-topic="general">
              <th scope="row">
                <time datetime="2027-03-20T08:30:00+07:00">
                  08:30
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T09:00:00+07:00">
                  09:00
                </time>
              </td>
              <td>Đón tiếp trực tuyến</td>
              <td>Chung</td>
            </tr>

            <tr class="agenda-row" data-topic="semantic">
              <th scope="row">
                <time datetime="2027-03-20T09:00:00+07:00">
                  09:00
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T09:30:00+07:00">
                  09:30
                </time>
              </td>
              <td>Khai mạc: HTML có ngữ nghĩa</td>
              <td>Cấu trúc HTML</td>
            </tr>

            <tr class="agenda-row" data-topic="forms">
              <th scope="row">
                <time datetime="2027-03-20T09:45:00+07:00">
                  09:45
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T10:45:00+07:00">
                  10:45
                </time>
              </td>
              <td>Biểu mẫu hoạt động khi thiếu JavaScript</td>
              <td>Biểu mẫu</td>
            </tr>

            <tr class="agenda-row" data-topic="semantic">
              <th scope="row">
                <time datetime="2027-03-20T11:00:00+07:00">
                  11:00
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T12:00:00+07:00">
                  12:00
                </time>
              </td>
              <td>Nội dung còn đọc được khi tài nguyên lỗi</td>
              <td>Cấu trúc HTML</td>
            </tr>

            <tr class="agenda-row" data-topic="semantic">
              <th scope="row">
                <time datetime="2027-03-20T13:30:00+07:00">
                  13:30
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T14:30:00+07:00">
                  14:30
                </time>
              </td>
              <td>Xây dựng trang đa ngôn ngữ</td>
              <td>Cấu trúc HTML</td>
            </tr>

            <tr class="agenda-row" data-topic="accessibility">
              <th scope="row">
                <time datetime="2027-03-20T14:45:00+07:00">
                  14:45
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T15:45:00+07:00">
                  15:45
                </time>
              </td>
              <td>Kiểm tra khả năng tiếp cận</td>
              <td>Khả năng tiếp cận</td>
            </tr>

            <tr class="agenda-row" data-topic="general">
              <th scope="row">
                <time datetime="2027-03-20T15:45:00+07:00">
                  15:45
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T16:30:00+07:00">
                  16:30
                </time>
              </td>
              <td>Hỏi đáp và tổng kết</td>
              <td>Chung</td>
            </tr>
          </tbody>
        </table>
      </div>

      <p>
        Ban tổ chức có thể điều chỉnh chương trình;
        thông tin cập nhật cần được công bố bằng chữ
        trên cả hai trang ngôn ngữ.
      </p>
    </section>

    <section
      id="registration"
      aria-labelledby="registration-title">
      <h2 id="registration-title">Đăng ký tham dự</h2>

      <p>
        Điền thông tin để nhận xác nhận và hướng dẫn
        tham gia. Việc gửi biểu mẫu chưa đồng nghĩa
        đăng ký thành công cho tới khi server xác nhận.
      </p>

      <form
        action="/vi/dang-ky"
        method="post"
        accept-charset="UTF-8">

        <!-- Server thay csrf_token bằng token thật khi render. -->
        <input
          type="hidden"
          name="csrf_token"
          value="{{csrf_token}}">

        <div class="form-field">
          <label for="full-name">
            Họ và tên
          </label>

          <input
            id="full-name"
            name="full_name"
            type="text"
            autocomplete="name"
            maxlength="120"
            required>
        </div>

        <div class="form-field">
          <label for="email">
            Email nhận xác nhận
          </label>

          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            maxlength="254"
            required>
        </div>

        <div class="form-field">
          <label for="session">
            Phiên bạn quan tâm nhất
          </label>

          <select
            id="session"
            name="session"
            required>
            <option value="">Chọn một phiên</option>
            <option value="opening">
              Khai mạc: HTML có ngữ nghĩa
            </option>
            <option value="forms">
              Biểu mẫu không phụ thuộc JavaScript
            </option>
            <option value="a11y">
              Kiểm tra khả năng tiếp cận
            </option>
          </select>
        </div>

        <p id="privacy-note">
          Thông tin được dùng để xử lý đăng ký
          và gửi hướng dẫn tham gia theo chính sách
          của đơn vị tổ chức.
          <a href="/vi/quyen-rieng-tu">
            Đọc chính sách quyền riêng tư
          </a>.
        </p>

        <button type="submit">
          Gửi đăng ký
        </button>
      </form>

      <p>
        Nếu gửi không thành công, hệ thống cần hiển thị
        lỗi bằng chữ và cho phép gửi lại mà không
        mất dữ liệu không nhạy cảm đã nhập.
      </p>
    </section>

    <section id="faq" aria-labelledby="faq-title">
      <h2 id="faq-title">Câu hỏi thường gặp</h2>

      <details>
        <summary>Hội thảo tổ chức ở đâu?</summary>
        <p>
          Sự kiện trực tuyến. Thông tin tham gia
          được cung cấp sau khi đăng ký được xác nhận.
        </p>
      </details>

      <details>
        <summary>Có cần bật JavaScript để đăng ký không?</summary>
        <p>
          Không. Biểu mẫu gửi yêu cầu POST đến server.
          Các tính năng JavaScript chỉ bổ sung trải nghiệm.
        </p>
      </details>
    </section>
  </main>

  <footer class="site-footer">
    <p>Hội thảo minh họa cho học phần WEB_HTML.</p>

    <p>
      <a href="/vi/tro-giup">Trợ giúp</a>
      ·
      <a href="/vi/quyen-rieng-tu">
        Quyền riêng tư
      </a>
    </p>
  </footer>
</body>
</html>
```

### 9.2. Kiểm tra nhanh sau khi đọc mẫu

- Một `h1` đặt tên sự kiện, các vùng `h2` rõ.
- `header`, `nav`, `main`, `footer` mang cấu trúc.
- Hai URL ngôn ngữ là link thật.
- Mỗi mốc giờ có `time datetime` cùng offset.
- Lịch là bảng dữ liệu với `caption`/`th`.
- Form lọc dùng GET, form đăng ký dùng POST.
- `input name` và `select name` có giá trị ổn định.
- Script dùng `defer` để chạy sau khi HTML đã parse; trang không cần nó để đọc.
- Chính sách quyền riêng tư có link nhưng **cần được triển khai thật**.

### 9.3. Bản rút gọn của dữ kiện không phải lược bớt nội dung

Trong trang mẫu đã ghi đủ cả bảy mục lịch. Nếu triển khai code từ hệ thống template, server phải lặp qua **cả bộ dữ liệu**, không dùng JSON minh họa rút gọn ở mục 5 như lịch đầy đủ.

### 9.4. Trạng thái CSRF trong HTML mẫu

`{{csrf_token}}` là ký hiệu của **template server**, không phải token dùng thật. Không gửi nguyên chuỗi đó lên production. Server cần sinh token/đảm bảo cơ chế bảo vệ phù hợp và thay giá trị một cách an toàn trước khi gửi HTML.

### 9.5. Lọc lịch không cần JavaScript

Người dùng chọn chủ đề và bấm **Áp dụng bộ lọc**. Browser gửi GET với query `topic=forms` chẳng hạn. Server cần chấp nhận giá trị cho phép và **trả lại HTML lịch có kết quả lọc**, giữ lựa chọn đã chọn trong `select`.

Với bản có lọc, một cách server-render là vẫn xuất toàn bộ bảng và thêm `hidden` lên hàng không phù hợp, còn hai hàng `general` luôn hiển thị. Điều này giúp script tùy chọn có thể hiện lại các hàng khi đổi bộ lọc. Khi không có JavaScript, browser vẫn ẩn hàng không phù hợp theo quy tắc HTML; không dựa vào CSS riêng để ẩn.

### 9.6. Không ép người dùng tin một filter chỉ chạy trên client

Nếu chức năng lọc được yêu cầu cho ứng dụng thật, server GET filter là đường hoạt động cơ bản. JS có thể lọc ngay khi select thay đổi, nhưng nút Submit và action **vẫn hiện**.

## 10. Trang tiếng Anh: bản dịch thật, không phải thay `lang`

Trang `GET /en/conference` phải trình bày **cùng thông tin** nhưng ngôn ngữ có nghĩa với người đọc. Ví dụ sau là một response HTML đầy đủ ở mức nội dung bắt buộc: header, lịch đủ bảy dòng, form, FAQ và link.

### 10.1. Toàn bộ `/en/conference`

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">

  <meta
    name="viewport"
    content="width=device-width, initial-scale=1">

  <title>Resilient HTML Day 2027 | Schedule and registration</title>

  <meta
    name="description"
    content="Online HTML conference on March 20, 2027:
             schedule in UTC+07:00 and registration.">

  <link
    rel="alternate"
    hreflang="vi"
    href="https://events.example.org/vi/hoi-thao">

  <link
    rel="alternate"
    hreflang="en"
    href="https://events.example.org/en/conference">

  <link rel="stylesheet" href="/assets/conference.css">
  <script src="/assets/agenda-filter.js" defer></script>
</head>

<body>
  <a class="skip-link" href="#main">
    Skip to main content
  </a>

  <header class="site-header">
    <p class="site-name">WEB_HTML — Practical conference</p>

    <h1>Resilient HTML Day 2027</h1>

    <p>
      <time datetime="2027-03-20">March 20, 2027</time>,
      from
      <time datetime="2027-03-20T08:30:00+07:00">08:30</time>
      to
      <time datetime="2027-03-20T16:30:00+07:00">16:30</time>
      — Vietnam time (Asia/Ho_Chi_Minh, UTC+07:00).
    </p>

    <p>Format: Online.</p>

    <nav aria-label="Page sections">
      <ul class="site-nav">
        <li><a href="#overview">Overview</a></li>
        <li><a href="#agenda">Schedule</a></li>
        <li><a href="#registration">Register</a></li>
        <li><a href="#faq">FAQ</a></li>
      </ul>
    </nav>

    <nav aria-label="Language">
      <ul class="language-nav">
        <li>
          <a
            href="/vi/hoi-thao"
            lang="vi"
            hreflang="vi">
            Tiếng Việt
          </a>
        </li>
        <li>
          <a
            href="/en/conference"
            lang="en"
            aria-current="page">
            English
          </a>
        </li>
      </ul>
    </nav>
  </header>

  <main id="main">
    <section id="overview" aria-labelledby="overview-title">
      <h2 id="overview-title">Overview</h2>

      <p>
        A practical online event about semantic HTML,
        forms, multilingual pages, and resilient content
        when resources load slowly or fail.
      </p>

      <p>
        You can read the schedule and register without
        enabling JavaScript.
      </p>

      <p>
        Joining instructions are provided only after
        the server confirms your registration.
      </p>
    </section>

    <section id="agenda" aria-labelledby="agenda-title">
      <h2 id="agenda-title">Conference schedule</h2>

      <p>
        All times below are on
        <strong>March 20, 2027 (UTC+07:00)</strong>.
      </p>

      <form
        id="agenda-filter"
        action="/en/conference"
        method="get">

        <label for="topic">Filter by topic</label>

        <select id="topic" name="topic">
          <option value="all" selected>All topics</option>
          <option value="semantic">Semantic HTML</option>
          <option value="forms">Forms</option>
          <option value="accessibility">Accessibility</option>
        </select>

        <button type="submit">Apply filter</button>
      </form>

      <p id="filter-count" aria-live="polite"></p>

      <div
        class="agenda-scroll"
        role="region"
        aria-label="Scrollable conference schedule"
        tabindex="0">

        <table class="agenda-table">
          <caption>
            Schedule for March 20, 2027 (UTC+07:00)
          </caption>

          <thead>
            <tr>
              <th scope="col">Start</th>
              <th scope="col">End</th>
              <th scope="col">Session</th>
              <th scope="col">Topic</th>
            </tr>
          </thead>

          <tbody>
            <tr class="agenda-row" data-topic="general">
              <th scope="row">
                <time datetime="2027-03-20T08:30:00+07:00">
                  08:30
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T09:00:00+07:00">
                  09:00
                </time>
              </td>
              <td>Online check-in</td>
              <td>General</td>
            </tr>

            <tr class="agenda-row" data-topic="semantic">
              <th scope="row">
                <time datetime="2027-03-20T09:00:00+07:00">
                  09:00
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T09:30:00+07:00">
                  09:30
                </time>
              </td>
              <td>Opening: Semantic HTML</td>
              <td>Semantic HTML</td>
            </tr>

            <tr class="agenda-row" data-topic="forms">
              <th scope="row">
                <time datetime="2027-03-20T09:45:00+07:00">
                  09:45
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T10:45:00+07:00">
                  10:45
                </time>
              </td>
              <td>Forms that work without JavaScript</td>
              <td>Forms</td>
            </tr>

            <tr class="agenda-row" data-topic="semantic">
              <th scope="row">
                <time datetime="2027-03-20T11:00:00+07:00">
                  11:00
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T12:00:00+07:00">
                  12:00
                </time>
              </td>
              <td>Content that survives resource failures</td>
              <td>Semantic HTML</td>
            </tr>

            <tr class="agenda-row" data-topic="semantic">
              <th scope="row">
                <time datetime="2027-03-20T13:30:00+07:00">
                  13:30
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T14:30:00+07:00">
                  14:30
                </time>
              </td>
              <td>Building multilingual pages</td>
              <td>Semantic HTML</td>
            </tr>

            <tr
              class="agenda-row"
              data-topic="accessibility">
              <th scope="row">
                <time datetime="2027-03-20T14:45:00+07:00">
                  14:45
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T15:45:00+07:00">
                  15:45
                </time>
              </td>
              <td>Accessibility testing</td>
              <td>Accessibility</td>
            </tr>

            <tr class="agenda-row" data-topic="general">
              <th scope="row">
                <time datetime="2027-03-20T15:45:00+07:00">
                  15:45
                </time>
              </th>
              <td>
                <time datetime="2027-03-20T16:30:00+07:00">
                  16:30
                </time>
              </td>
              <td>Questions and closing</td>
              <td>General</td>
            </tr>
          </tbody>
        </table>
      </div>

      <p>
        Programme updates will be announced as text
        on both language versions of this page.
      </p>
    </section>

    <section
      id="registration"
      aria-labelledby="registration-title">
      <h2 id="registration-title">Register</h2>

      <p>
        Provide the details below to request registration.
        Submission is not confirmation until the server
        accepts your request.
      </p>

      <form
        action="/en/register"
        method="post"
        accept-charset="UTF-8">

        <!-- The server replaces csrf_token on rendering. -->
        <input
          type="hidden"
          name="csrf_token"
          value="{{csrf_token}}">

        <div class="form-field">
          <label for="full-name">Full name</label>
          <input
            id="full-name"
            name="full_name"
            type="text"
            autocomplete="name"
            maxlength="120"
            required>
        </div>

        <div class="form-field">
          <label for="email">Confirmation email</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            maxlength="254"
            required>
        </div>

        <div class="form-field">
          <label for="session">
            Your session of greatest interest
          </label>

          <select id="session" name="session" required>
            <option value="">Choose a session</option>
            <option value="opening">Opening: Semantic HTML</option>
            <option value="forms">
              Forms that work without JavaScript
            </option>
            <option value="a11y">Accessibility testing</option>
          </select>
        </div>

        <p id="privacy-note">
          We use registration details to process your
          request and send joining information under
          the organiser's privacy policy.
          <a href="/en/privacy">Read the privacy policy</a>.
        </p>

        <button type="submit">Submit registration</button>
      </form>

      <p>
        If submission fails, the server should show
        a clear text error and allow another attempt.
      </p>
    </section>

    <section id="faq" aria-labelledby="faq-title">
      <h2 id="faq-title">Frequently asked questions</h2>

      <details>
        <summary>Where is the conference held?</summary>
        <p>
          Online. Joining details are provided after
          successful registration confirmation.
        </p>
      </details>

      <details>
        <summary>Do I need JavaScript to register?</summary>
        <p>
          No. The form submits a POST request to the server.
          JavaScript only adds optional enhancements.
        </p>
      </details>
    </section>
  </main>

  <footer class="site-footer">
    <p>Sample conference for the WEB_HTML course.</p>

    <p>
      <a href="/en/help">Help</a>
      ·
      <a href="/en/privacy">Privacy</a>
    </p>
  </footer>
</body>
</html>
```

### 10.2. Những điểm cần đối chiếu với trang tiếng Việt

| Kiểm tra | Tiếng Việt | English |
| --- | --- | --- |
| Tên trang | Ngày hội HTML bền vững 2027 | Resilient HTML Day 2027 |
| `lang` | `vi` | `en` |
| Ngày | `20/03/2027` | `March 20, 2027` |
| Giờ/múi giờ | 08:30–16:30, UTC+07:00 | 08:30–16:30, UTC+07:00 |
| Tổng dòng lịch | 7 | 7 |
| Mã phiên | Không dịch | Không dịch |
| Form POST | `/vi/dang-ky` | `/en/register` |
| Tên field | `full_name`, `email`, `session` | Cùng tên field |
| Đường thành công | `/vi/dang-ky/thanh-cong` | `/en/register/success` |
| Trợ giúp/quyền riêng tư | URL tiếng Việt | URL tiếng Anh |

### 10.3. Tên field giống nhau là có chủ đích

Khi POST, backend không nhận `"Họ và tên"` hoặc `"Full name"` làm key; cả hai đều gửi `full_name`. Đây là sự tách biệt giữa **văn bản đã bản địa hóa** và **mã dữ liệu ổn định**.

### 10.4. Đa ngôn ngữ còn bao gồm trang lỗi, thành công và chính sách

Hai page HTML chỉ là phần đầu. Form action tiếng Anh phải có server response tiếng Anh, không redirect về một trang tiếng Việt không giải thích. Các trang `/en/help`, `/en/privacy` cần được triển khai hoặc có phương án minh bạch khi bản dịch chưa có.

## 11. CSS chung: nâng cấp bố cục chứ không giữ nội dung

Tệp `/assets/conference.css` chỉ thay trình bày. Khi URL CSS trả 404, vẫn có heading, link, bảng, form và FAQ nhờ HTML.

### 11.1. Stylesheet minh họa

```css
:root {
  color-scheme: light;
}

*,
*::before,
*::after {
  box-sizing: border-box;
}

body {
  max-width: 76rem;
  margin-inline: auto;
  padding: 1rem;

  color: #1d2935;
  background-color: #ffffff;

  font: 1rem/1.6 system-ui, sans-serif;
}

.site-header,
.site-footer {
  padding-block: 1.25rem;
}

.site-name {
  font-weight: 700;
}

h1,
h2 {
  line-height: 1.25;
}

h1 {
  font-size: clamp(1.8rem, 4vw, 2.6rem);
}

main > section {
  margin-block: 2rem;
}

.site-nav,
.language-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.2rem;
  list-style: none;
  padding-inline-start: 0;
}

a {
  color: #124b93;
  text-decoration: underline;
}

a:focus-visible,
button:focus-visible,
input:focus-visible,
select:focus-visible,
summary:focus-visible,
.agenda-scroll:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

a[aria-current="page"] {
  font-weight: 700;
}

form {
  margin-block: 1rem;
}

.form-field {
  margin-block: 1rem;
}

label {
  display: block;
  font-weight: 600;
  margin-block-end: 0.35rem;
}

input,
select,
button {
  font: inherit;
  max-width: 100%;
}

input,
select {
  padding: 0.55rem;
  border: 1px solid #566779;
  border-radius: 0.25rem;
}

button {
  padding: 0.55rem 0.9rem;
  color: #ffffff;
  background-color: #124b93;
  border: 2px solid #124b93;
  border-radius: 0.25rem;
  cursor: pointer;
}

button:hover {
  background-color: #0c396f;
  border-color: #0c396f;
}

/* Lịch là bảng dữ liệu. Cho phép cuộn khi hẹp. */
.agenda-scroll {
  max-width: 100%;
  overflow-x: auto;
  padding: 0.25rem;
}

.agenda-table {
  width: 100%;
  border-collapse: collapse;
  min-width: 38rem;
}

.agenda-table caption {
  font-weight: 700;
  text-align: start;
  padding-block: 0.5rem;
}

.agenda-table th,
.agenda-table td {
  padding: 0.65rem;
  border: 1px solid #64778a;
  text-align: start;
  vertical-align: top;
}

.agenda-table thead {
  background-color: #edf3f9;
}

/* Không ép tr[hidden] display:table-row ở bất kỳ nơi nào. */

details {
  margin-block: 0.85rem;
  border: 1px solid #a9b6c2;
  padding: 0.75rem;
}

@media (min-width: 52rem) {
  #overview,
  #registration,
  #faq {
    max-width: 64rem;
  }
}

@media (prefers-reduced-motion: reduce) {
  * {
    scroll-behavior: auto;
  }
}
```

### 11.2. CSS không chứa nội dung bắt buộc

Không dùng `::before { content:"19:00"; }` để sinh giờ hội thảo; không tạo label form bằng pseudo-element; không giấu toàn `body` tới khi script đặt class `ready`.

### 11.3. Bảng cuộn ngang có đánh đổi

`min-width:38rem` giúp giữ bảng theo hàng/cột trên màn hình hẹp, vùng `agenda-scroll` có `overflow-x:auto`. Đây là một phương án minh họa, không thay kiểm thử mobile/zoom. Vùng có `tabindex="0"` cho phép nhận focus nếu cần dùng phím để cuộn; phải thử screen reader để tránh thêm vùng landmark không cần thiết hoặc thông báo lặp.

### 11.4. Khi CSS không tải

Không có flex nav, border hay khoảng cách như bản thiết kế. Nhưng `ul` điều hướng vẫn là danh sách link, `table` vẫn có header, `form` vẫn gửi được, `details` vẫn dùng native nếu browser hỗ trợ.

### 11.5. Khi CSS chỉ tải một phần

Một ứng dụng thật có thể tách base/layout/theme. Khi theme lỗi, không nên để chữ trắng nhưng nền sáng vì cặp màu bị tách file. Ví dụ đặt foreground/background của button **cùng quy tắc** trong baseline; cần kiểm thử từng tổ hợp file.

### 11.6. Màu sắc không là tín hiệu duy nhất

Chủ đề phiên được ghi bằng chữ trong cột; trạng thái lỗi phải có thông báo, không chỉ viền đỏ. Focus luôn có chỉ dấu không dựa hoàn toàn vào hover.

## 12. JavaScript tùy chọn: lọc lịch ngay trên trang

Khi JavaScript được tải, có thể lọc nhanh các hàng của bảng mà **không xóa GET form**. Nút “Áp dụng bộ lọc” vẫn tồn tại để người dùng tạo URL có thể chia sẻ và để chức năng còn khi JS tắt.

### 12.1. Tệp `/assets/agenda-filter.js`

```js
(() => {
  "use strict";

  const form = document.querySelector("#agenda-filter");
  const select = document.querySelector("#topic");
  const status = document.querySelector("#filter-count");

  const rows = Array.from(
    document.querySelectorAll(".agenda-row")
  );

  if (!form || !select || !status || rows.length === 0) {
    return;
  }

  const allowedTopics = new Set([
    "all",
    "semantic",
    "forms",
    "accessibility"
  ]);

  const lang = document.documentElement.lang === "en"
    ? "en"
    : "vi";

  function updatePreview() {
    const selected = allowedTopics.has(select.value)
      ? select.value
      : "all";

    let visible = 0;

    for (const row of rows) {
      const topic = row.dataset.topic;

      const show =
        selected === "all" ||
        topic === selected ||
        topic === "general";

      row.hidden = !show;

      if (show) {
        visible++;
      }
    }

    status.textContent = lang === "en"
      ? "Showing " + visible + " schedule entries."
      : "Đang hiển thị " + visible + " mục trong lịch.";
  }

  // Tính năng tăng cường: đổi select thì lọc ngay.
  select.addEventListener("change", updatePreview);

  // Không preventDefault trên submit:
  // GET form vẫn hoạt động, tạo URL ?topic=...
})();
```

### 12.2. Tại sao đây là progressive enhancement?

- Khi script bị 404, form GET vẫn submit.
- Khi script chạy, người dùng có phản hồi tức thì sau khi đổi select.
- Không dùng fetch, router, ứng dụng một trang hoặc dữ liệu riêng từ client.
- Script không đổi nội dung tên/giờ trong bảng.
- Khi có lỗi JS khác trên trang, HTML form vẫn ở đó.

### 12.3. `hidden` là trạng thái HTML

`row.hidden = !show` điều khiển trạng thái ẩn bằng attribute HTML. Không dùng mỗi class `.is-hidden` nếu script có thể chạy nhưng stylesheet chưa tải. Với `hidden`, theo quy tắc trình duyệt hỗ trợ, hàng không phù hợp có thể bị ẩn mà không cần stylesheet author; không viết CSS ghi đè `[hidden]` một cách vô ý.

### 12.4. Trạng thái lọc của server phải nhất quán

Nếu server nhận `?topic=forms`, nên:

1. Validate `topic` trong danh sách giá trị cho phép.
2. Render `<option value="forms" selected>` thay vì chọn `all`.
3. Render đủ dữ liệu lịch, có `hidden` ở hàng không thuộc `forms` hoặc `general`.
4. Giữ hai hàng chung (check-in và tổng kết) nếu đó là quy tắc lọc đã công bố.
5. Dùng cùng ID/topics trong cả hai bản ngôn ngữ.

Như vậy khi JS tắt, trang HTML trả về đã được lọc; khi JS hoạt động, hàng đầy đủ vẫn ở DOM để người dùng chọn lại mà không cần request mới.

### 12.5. Vì sao không tự động submit khi select thay đổi?

Nếu script gọi `form.submit()` mỗi lần đổi chủ đề, trải nghiệm sẽ điều hướng ngay và có thể khó dùng bằng bàn phím. Bài này chọn cập nhật preview trực tiếp, nhưng giữ button để người dùng chủ động gửi GET.

### 12.6. Thông báo trạng thái có cần `aria-live`?

`<p id="filter-count" aria-live="polite">` cho phép thông báo số mục đang hiển thị sau thay đổi. Không spam thông báo khi gõ từng ký tự vì ở đây chỉ phản hồi khi select thay đổi. Khi JS không chạy, vùng này rỗng; nội dung lịch vẫn hiện.

### 12.7. Không cần JavaScript cho đăng ký cơ bản

Form đăng ký POST trực tiếp. Nếu nhóm sau này thêm AJAX submission, **không được báo thành công khi fetch mới bắt đầu**; cần đợi response thành công và có đường xử lý lỗi/runtime, đồng thời giữ khả năng POST native khi script không chạy.

## 13. Hợp đồng đăng ký phía server: POST mới là đường xử lý chính

Một biểu mẫu HTML có `action` và `method` có thể **gửi** request mà không cần JavaScript. Nhưng để người dùng **đăng ký thành công**, server phải tồn tại và xử lý dữ liệu.

### 13.1. Đường đi của yêu cầu

```text
Người dùng đọc /vi/hoi-thao
        |
        v
Chọn phiên + nhập họ tên/email
        |
        v
Nhấn <button type=submit>
        |
        v
POST /vi/dang-ky
        |
        +--> Kiểm tra CSRF + xác thực dữ liệu
        |
        +--> Kiểm tra event và session hợp lệ
        |
        +--> Lưu đăng ký hoặc phát hiện trùng
        |
        +--> LỖI: Trả HTML form + lời giải thích
        |
        +--> THÀNH CÔNG: 303 See Other
                    |
                    v
          GET /vi/dang-ky/thanh-cong
```

Bản tiếng Anh đi qua `POST /en/register` và `GET /en/register/success`, dùng cùng logic nghiệp vụ nhưng response được dịch.

### 13.2. Dữ liệu POST dự kiến

```text
csrf_token=[giá trị bảo vệ do server sinh]
full_name=Nguyen Van A
email=learner@example.org
session=forms
```

Đây là minh họa payload. Browser mặc định gửi form theo `application/x-www-form-urlencoded` nếu không chọn `enctype` khác; dữ liệu thực phải được mã hóa đúng khi gửi và server phải decode an toàn.

### 13.3. Giá trị session là mã ổn định

Chỉ nhận `opening`, `forms` hoặc `a11y` theo danh sách đã công bố; không nhận text dịch tự do từ client như nguồn sự thật. Bất kỳ giá trị ngoài tập cho phép cần được từ chối hoặc xử lý theo chính sách đã xác định.

### 13.4. Validate phía server

Server cần kiểm tra tối thiểu:

- `full_name` không rỗng sau khi chuẩn hóa/trim hợp lý và không dài quá giới hạn.
- `email` được xử lý bằng validation phù hợp với hệ thống; không dùng regex đơn giản làm “chứng nhận email tồn tại”.
- `session` thuộc tập ID hợp lệ.
- Hội thảo còn nhận đăng ký, trạng thái phiên phù hợp.
- CSRF token hợp lệ nếu yêu cầu protection theo mô hình phiên.
- Quyền truy cập/rate limit/anti-abuse và chính sách lưu dữ liệu phù hợp.
- Không có duplicate không mong muốn, gửi lại do mạng/refresh không tạo nhiều bản ghi độc lập.

### 13.5. `required` và `type="email"` không thay backend validation

Browser có thể chặn một số yêu cầu thiếu dữ liệu, nhưng client có thể thay request, tắt validation hoặc dùng công cụ HTTP trực tiếp. Server vẫn chịu trách nhiệm xác thực mọi giá trị.

### 13.6. Không coi email xác nhận đã được gửi là điều kiện duy nhất cho trạng thái

Nếu dữ liệu đã lưu thành công nhưng dịch vụ email gửi xác nhận tạm lỗi, cần một trạng thái server rõ ràng và cơ chế gửi lại theo chính sách. Không hiển thị “Đăng ký thất bại” rồi âm thầm lưu thêm bản trùng nếu người dùng nhấn gửi lại.

## 14. Phản hồi lỗi đăng ký phải có HTML có ngữ nghĩa

Giả sử người dùng gửi email sai hoặc chưa chọn phiên. Backend cần trả response **có thể đọc được**, không chỉ một JSON lỗi mà frontend JS mới hiểu.

### 14.1. Trả trang lỗi theo ngôn ngữ

Một lựa chọn hợp lý là HTTP `422 Unprocessable Content` kèm HTML response có form và mô tả lỗi. Một số hệ thống có thể dùng HTTP 200 hoặc 400 tùy policy, nhưng tránh ghi 200 success rồi hiển thị lỗi như thành công.

Ví dụ phần hiển thị ở bản tiếng Việt sau khi submit không hợp lệ:

```html
<section id="registration" aria-labelledby="reg-title">
  <h2 id="reg-title">Đăng ký tham dự</h2>

  <div role="alert" aria-labelledby="error-title">
    <h3 id="error-title">Chưa thể gửi đăng ký</h3>
    <p>Vui lòng sửa các trường được nêu bên dưới.</p>
    <ul>
      <li>
        <a href="#email">Email chưa đúng định dạng.</a>
      </li>
      <li>
        <a href="#session">Bạn chưa chọn phiên quan tâm.</a>
      </li>
    </ul>
  </div>

  <form action="/vi/dang-ky" method="post">
    <!-- Token phải được server render lại hợp lệ. -->
    <input
      type="hidden"
      name="csrf_token"
      value="{{csrf_token}}">

    <label for="full-name">Họ và tên</label>
    <input
      id="full-name"
      name="full_name"
      type="text"
      value="Nguyen Van A"
      required>

    <label for="email">Email</label>
    <p id="email-error">Nhập địa chỉ email hợp lệ.</p>
    <input
      id="email"
      name="email"
      type="email"
      aria-invalid="true"
      aria-describedby="email-error"
      required>

    <label for="session">Phiên quan tâm nhất</label>
    <p id="session-error">Hãy chọn một phiên.</p>

    <select
      id="session"
      name="session"
      aria-invalid="true"
      aria-describedby="session-error"
      required>
      <option value="">Chọn một phiên</option>
      <option value="opening">Khai mạc</option>
      <option value="forms">Biểu mẫu</option>
      <option value="a11y">Accessibility</option>
    </select>

    <button type="submit">Gửi lại đăng ký</button>
  </form>
</section>
```

### 14.2. Mẫu lỗi là đoạn nội dung, không phải toàn tài liệu

Server phải bọc nó trong HTML đầy đủ với `<!doctype html>`, `<html lang="vi">`, title, header/nav/footer và liên kết hỗ trợ khi render response. Không đưa đoạn này trần tới client nếu hệ thống yêu cầu một trang hoàn chỉnh.

### 14.3. Lưu ý `aria-invalid` và `aria-describedby`

Chỉ gắn `aria-invalid="true"` cho trường thực sự đang lỗi. Khi trường hợp lệ, bỏ trạng thái lỗi và phần thông báo tương ứng. `aria-describedby` phải trỏ ID có trong DOM của response hiện tại.

### 14.4. Giữ dữ liệu đã nhập cần escape

Khi render lại `value="..."`, server phải escape đúng theo ngữ cảnh attribute, không ghép thẳng giá trị do người dùng gửi vào HTML. Tránh mất họ tên và lựa chọn phiên hợp lệ khi một trường khác sai. Không tự động render lại mật khẩu, token hoặc dữ liệu nhạy cảm nếu form có chúng trong sản phẩm thực.

### 14.5. Đặt focus tới lỗi không nhất thiết cần JavaScript

Khi server trả một trang mới, người dùng có thể điều hướng bằng heading/link trong danh sách lỗi. Nếu JS có, có thể cải thiện focus tới phần tóm tắt lỗi, nhưng không được bắt người dùng phụ thuộc JS để biết phải sửa trường nào.

### 14.6. Bản tiếng Anh

Response phải dịch:

- “Registration could not be submitted.”
- “Please enter a valid email address.”
- “Choose a session.”
- “Submit registration again.”

Nội dung chi tiết, nhãn và liên kết đều bằng tiếng Anh; mã field vẫn là `email`/`session`.

## 15. Phản hồi thành công và Post/Redirect/Get

Khi server **xác nhận đã ghi nhận đăng ký**, dùng mô hình Post/Redirect/Get (PRG) để tránh browser refresh trang POST gửi lặp một cách không mong muốn.

### 15.1. HTTP flow

```http
POST /vi/dang-ky
Content-Type: application/x-www-form-urlencoded

full_name=...&email=...&session=forms&csrf_token=...
```

Sau commit thành công:

```http
HTTP/1.1 303 See Other
Location: /vi/dang-ky/thanh-cong
```

Browser chuyển sang request GET trang kết quả.

### 15.2. Trang thành công tiếng Việt

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Đã ghi nhận đăng ký | Ngày hội HTML</title>
</head>
<body>
  <main>
    <h1>Đăng ký đã được ghi nhận</h1>

    <p>
      Hệ thống đã tiếp nhận đăng ký tham dự
      Ngày hội HTML bền vững 2027.
    </p>

    <p>
      Ngày hội thảo:
      <time datetime="2027-03-20">20/03/2027</time>,
      08:30–16:30 (UTC+07:00).
    </p>

    <p>
      Hãy kiểm tra email để nhận thông tin tham gia
      nếu hệ thống gửi thư xác nhận.
    </p>

    <p>
      <a href="/vi/hoi-thao">
        Quay lại lịch hội thảo
      </a>
    </p>
  </main>
</body>
</html>
```

### 15.3. Trang thành công tiếng Anh

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Registration received | Resilient HTML Day</title>
</head>
<body>
  <main>
    <h1>Registration received</h1>

    <p>
      Your registration for Resilient HTML Day 2027
      has been recorded.
    </p>

    <p>
      Event date:
      <time datetime="2027-03-20">March 20, 2027</time>,
      08:30–16:30 (UTC+07:00).
    </p>

    <p>
      Check your email for joining details if the
      registration service sends a confirmation.
    </p>

    <p>
      <a href="/en/conference">Back to the schedule</a>
    </p>
  </main>
</body>
</html>
```

### 15.4. “Đã nhận” khác “Đã có chỗ”

Nếu hệ thống có bước duyệt hoặc giới hạn sức chứa, có thể cần trạng thái “Đã nhận yêu cầu, đang xử lý” thay vì khẳng định “Bạn đã có chỗ tham dự”. Thông điệp thành công phải phản ánh **sự thật đã được server xác nhận**, không chỉ giá trị từ frontend.

### 15.5. Liên kết xác nhận không tự làm thay đổi trạng thái khi chỉ mở GET

Các hệ thống quét link tự động có thể truy cập URL trong email. Những thao tác nhạy cảm thay đổi trạng thái cần thiết kế idempotency, xác thực và xác nhận phù hợp, không phụ thuộc việc “chỉ người nhận mới bấm”.

## 16. Kiểm tra quyền riêng tư, bảo mật và spam

Dù đồ án tập trung HTML, một form công khai sẽ nhận dữ liệu người dùng nên cần ràng buộc tối thiểu.

### 16.1. Thu thập tối thiểu

Chỉ thu tên, email và phiên quan tâm. Không cần password, số giấy tờ hoặc thông tin thanh toán trong một form đăng ký hội thảo miễn phí giả định.

### 16.2. HTTPS cho website thực

Các URL công khai và form POST production cần chạy qua HTTPS. `https://events.example.org` trong bài là tên miền ví dụ, không phải endpoint thật; không đưa form production về HTTP không mã hóa.

### 16.3. CSRF

Mẫu HTML dùng `name="csrf_token"` như một điểm tích hợp. Server phải tạo và xác minh token hoặc dùng cơ chế protection tương đương phù hợp kiến trúc. Không hard-code một token tĩnh cho mọi người dùng.

### 16.4. HTML injection/XSS

Giá trị `full_name` trong response lỗi hoặc trang xác nhận phải escape theo HTML/text/attribute context. Không đưa nội dung do người dùng gửi trực tiếp vào `innerHTML` của client.

### 16.5. Rate limiting và anti-abuse

Form công khai có thể bị spam hoặc gửi lặp. Có thể dùng rate limiting, giới hạn đăng ký và cơ chế chống bot phù hợp. Nếu dùng CAPTCHA, phải cung cấp đường dễ tiếp cận và không để nó loại bỏ hoàn toàn khả năng đăng ký của người dùng công nghệ hỗ trợ.

### 16.6. Trùng đăng ký

Nếu cùng một địa chỉ email gửi hai lần do mạng chậm, backend cần có chính sách: cập nhật bản ghi hiện tại, thông báo đã đăng ký hoặc tạo bản mới chỉ khi có lý do. Đừng dựa vào JS tắt nút là biện pháp duy nhất chống duplicate.

### 16.7. Lỗi kỹ thuật không được tiết lộ bí mật

Khi server lỗi, hiển thị câu trung lập, ví dụ “Chưa thể xử lý đăng ký. Vui lòng thử lại sau”, không đổ stack trace, thông tin database hoặc token ra HTML. Log chi tiết ở nơi được kiểm soát.

### 16.8. Bảo vệ dữ liệu từ email xác nhận

Nếu hệ thống gửi thư xác nhận, không chèn token dài hạn, mật khẩu hoặc dữ liệu cá nhân không cần thiết vào email/link. Nội dung email cũng nên có plain-text alternative và link đáng tin nếu được triển khai.

## 17. Xử lý lỗi mạng chậm và request thất bại

“Form hiển thị” không có nghĩa “đăng ký hoạt động dưới mạng lỗi”.

### 17.1. Khi CSS tải chậm

Browser có thể trì hoãn render vì stylesheet trong `head`. Nhưng HTML nguồn vẫn có cấu trúc. Không thêm quy tắc khóa toàn body kiểu `opacity:0` để chờ một bundle JS/CSS tùy chọn rồi làm trang trắng vô thời hạn.

### 17.2. Khi JavaScript trả 404

Script lọc nhanh không chạy; người dùng vẫn chọn chủ đề và nhấn **Áp dụng bộ lọc** để gửi GET. Biểu mẫu POST độc lập với JS.

### 17.3. Khi request POST không tới server

Browser có thể hiển thị network error; không có cách nào bảo đảm **đăng ký mới sẽ thành công offline** nếu cần ghi vào database server. Trang chịu lỗi cần tránh hứa sai. Khi có mạng trở lại, người dùng gửi lại; server phải có chính sách xử lý duplicate.

### 17.4. Khi server trả 503

Thông báo lỗi nên có chữ rõ, không nói “Đã đăng ký thành công”. Server có thể trả một trang HTML đơn giản theo ngôn ngữ tương ứng:

```html
<h1>Chưa thể xử lý đăng ký</h1>
<p>
  Hệ thống tạm thời không sẵn sàng.
  Vui lòng thử lại sau.
</p>
<p>
  <a href="/vi/hoi-thao">
    Quay lại thông tin hội thảo
  </a>
</p>
```

Trên sản phẩm thực, response cần cả `<!doctype html>`/`html lang`/`head` và mã trạng thái HTTP thích hợp.

### 17.5. Khi người dùng nhấn gửi hai lần

Không giả định một button bị disabled ở client sẽ loại bỏ mọi trùng lặp: script có thể không chạy, người dùng refresh hoặc proxy retry. Xử lý trùng ở server theo policy. JS có thể hỗ trợ UX nhưng không phải cơ chế nhất quán duy nhất.

### 17.6. Khi network chậm và người dùng không thấy trạng thái

Với POST native, trình duyệt có trạng thái điều hướng/loading riêng; nếu cần trạng thái chờ bổ sung, có thể tăng cường bằng JS nhưng phải tránh thay UI thành “đã gửi” trước response. Đặc biệt không ẩn toàn bộ form khi chưa có xác nhận.

## 18. Không dùng ảnh, font hoặc video làm nguồn thông tin duy nhất

Hội thảo có thể dùng banner hoặc ảnh diễn giả; những tài nguyên này phải là **bổ sung**, không là nguồn duy nhất chứa tên, giờ, địa điểm/link và cách đăng ký.

### 18.1. Ảnh trang trí

```html
<img
  src="/images/html-day-banner.webp"
  alt=""
  width="1200"
  height="300"
  loading="lazy">
```

Nếu ảnh chỉ trang trí và những thông tin tương đương đã có bằng chữ, alt rỗng là phù hợp. Nếu ảnh mang thông tin riêng, viết alt hoặc mô tả chữ thích hợp. Ảnh hero ở đầu màn hình không nên bị lazy-load máy móc nếu có vai trò quan trọng đối với trải nghiệm/LCP.

### 18.2. Hình sơ đồ lịch

Nếu thiết kế có một sơ đồ dòng thời gian, vẫn giữ bảng lịch HTML. Khi ảnh hỏng, người dùng vẫn đọc các phiên, giờ và múi giờ.

### 18.3. Font dự phòng

CSS dùng `system-ui,sans-serif`. Nếu dùng web font từ CDN, thêm fallback và thử tiếng Việt có dấu. Không chọn một font duy nhất rồi ẩn text chờ font không thời hạn.

### 18.4. Video giới thiệu không phải điều kiện đọc lịch

Nếu có video mở đầu, không bắt người dùng xem video mới biết thông tin đăng ký. Đặt thông tin chữ và transcript/đường đọc tương đương bên ngoài media khi nội dung quan trọng chỉ có trong video.

## 19. Accessibility: kiểm tra bằng bàn phím

### 19.1. Kịch bản đọc trang tiếng Việt

1. Từ đầu trang, Tab tới skip link.
2. Dùng Enter để tới `#main` theo browser.
3. Tab qua link `#overview`, `#agenda`, `#registration`, `#faq`.
4. Tab qua hai link đổi ngôn ngữ.
5. Xác nhận link **English** mở `/en/conference`.
6. Tab tới select lọc chủ đề.
7. Chọn `Biểu mẫu` bằng bàn phím và nhấn **Áp dụng bộ lọc**.
8. Dùng vùng cuộn bảng khi viewport hẹp; xác nhận nội dung giờ không bị mất.
9. Tab tới họ tên, email, select phiên, submit.
10. Thử gửi dữ liệu hợp lệ/không hợp lệ khi có backend.
11. Quay lại bằng Shift+Tab; xác nhận focus visible.
12. Lặp lại sau khi chặn CSS và JS.

### 19.2. Không dùng tabindex dương để “điều chỉnh” thứ tự

Trang có thứ tự DOM rõ ràng; dùng `tabindex="1"`, `2` để ép focus có thể tạo thứ tự khó bảo trì. Với vùng cuộn bảng có `tabindex="0"`, đó là điểm focus bình thường để hỗ trợ cuộn; cần đánh giá nó có hữu ích trong client mục tiêu hay không.

### 19.3. Nút form đúng loại

`type="submit"` có hành vi native, không phải button `onclick`. Một số browser cho phép gửi form khi nhấn Enter trong input, nhưng không nên dựa vào một tổ hợp phím duy nhất; luôn có nút Submit rõ.

### 19.4. Skip link không phụ thuộc animation

Nếu CSS không tải, skip link vẫn tồn tại. Nếu browser áp dụng `scroll-behavior` trong phiên bản thiết kế đầy đủ, phải tôn trọng giảm chuyển động; bản nền điều hướng fragment vẫn hoạt động.

## 20. Accessibility: kiểm tra bằng trình đọc màn hình

### 20.1. Nội dung cần nghe được

- Tên hội thảo là một heading.
- Ngày, thời gian đầu/cuối và UTC+07:00 xuất hiện gần đầu.
- Hai nhóm navigation có tên phân biệt.
- Trang hiện tại có dấu hiệu `aria-current="page"` nếu được hỗ trợ.
- Lịch là bảng dữ liệu với caption và header.
- Các trường form có label và trạng thái required.
- Lỗi server có thông báo rõ và liên kết tới input tương ứng.
- Trang thành công có heading nói sự thật đã xác nhận.

### 20.2. Bảng lịch

Kiểm tra khi di chuyển theo hàng/cột:

- Đọc được tên cột “Bắt đầu”, “Kết thúc”, “Phiên”, “Chủ đề”.
- Giờ bắt đầu là `th scope="row"` và đọc được kết hợp dữ liệu cùng hàng.
- Các giá trị `time` không bị đọc như chuỗi kỹ thuật thay vì nội dung hiểu được.
- Khi lọc bằng JS, hàng ẩn không làm người dùng hiểu nhầm rằng lịch không còn các phiên khác; có chú thích bộ lọc và nút hiển thị “Tất cả”.

### 20.3. Language switching

Khi người dùng theo link English, document `lang=en` và các nhãn được dịch. `hreflang` là hint, nhưng tiêu chí quan trọng hơn là **nội dung trang tiếng Anh thực sự ở tiếng Anh**.

### 20.4. Tài liệu tham khảo không là bằng chứng kiểm thử

ARIA/HTML đúng cú pháp là nền tốt, nhưng phải thử tổ hợp browser + screen reader thực tế. Không tuyên bố “đạt WCAG” chỉ từ sự tồn tại `aria-live`, `lang` và `th scope`.

### 20.5. Trạng thái server

Nếu backend trả 422 và form lỗi, screen reader phải có đường duyệt rõ tới heading lỗi và từng trường. Không chỉ đặt class `.invalid` rồi tô đỏ viền.

## 21. Khả năng dùng khi màn hình hẹp, zoom và CSS bị mất

### 21.1. Một cột trước, bố cục nâng cao sau

DOM một cột là thứ tự đọc mặc định. CSS có thể bố trí nav và nội dung đẹp hơn ở desktop, nhưng không nên dùng `order` để làm bảng/lịch trước form trong thị giác còn DOM đặt ngược, gây lệch thứ tự focus.

### 21.2. Bảng rộng

Một bảng bốn cột có thể vượt viewport. CSS tạo vùng cuộn ngang, nhưng nội dung không bị cắt vĩnh viễn. Nếu CSS 404, có thể xuất hiện cuộn ngang ở cấp trang; vẫn phải thử khả năng đọc và chuyển tới form. Có thể cân nhắc một danh sách ngữ nghĩa thay vì bảng nếu đối tượng người dùng thực sự cần, nhưng không đồng thời render hai bản lịch gây lặp cho screen reader.

### 21.3. Zoom 200–400%

Kiểm tra heading, link đổi ngôn ngữ, bảng, label, select và nút Submit khi phóng to. Không cố định chiều cao container nhỏ khiến chữ rớt dòng bị cắt. Các bài kiểm tra WCAG reflow cần áp dụng theo tiêu chí và viewport tương ứng, không suy từ một ảnh chụp.

### 21.4. CSS-off

Khi thiếu CSS, bảng vẫn là bảng; danh sách nav vẫn là list; form vẫn có nhãn. Mất màu và căn lề là khác biệt được chấp nhận nếu thông tin và tác vụ còn.

### 21.5. Partial CSS

Nếu chia style thành `base.css`, `layout.css`, `theme.css`, chặn từng file. Không tách màu button foreground/background hoặc outline removal/focus replacement qua các file không bảo đảm cùng tải.

### 21.6. Forced colors và giảm chuyển động

Trạng thái và lựa chọn được truyền bằng chữ, không chỉ màu. Tùy chế độ hiển thị, browser có thể override màu; cần giữ link/focus và nội dung. Trang hiện không dùng animation thiết yếu.

## 22. Ma trận kiểm thử thực hành cho đồ án

Không đánh giá chỉ bằng “trang hiển thị được trên máy người viết”. Cần kiểm tra một số failure modes và tác vụ thật.

| ID | Điều kiện thử | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| T01 | CSS và JS bình thường | Mở `/vi/hoi-thao` | Lịch và form hiển thị |
| T02 | Chặn CSS | Đọc từ đầu, mở liên kết, gửi form | Nội dung và control vẫn dùng |
| T03 | Chặn JS | Chọn chủ đề, bấm lọc GET | Server trả lịch đã lọc |
| T04 | Chặn CSS + JS | Đổi ngôn ngữ, đọc lịch, submit | HTML-first vẫn hoạt động |
| T05 | CSS tải chậm | Throttle, reload | Không khóa body vô thời hạn |
| T06 | JS trả 404 | Đọc lịch và đăng ký | Không mất nội dung/tác vụ |
| T07 | Ảnh banner 404 | Đọc ngày, giờ, hình thức | Chữ đủ, không mất dữ kiện |
| T08 | `?topic=forms`, JS off | Mở URL trực tiếp | Chỉ mục forms + general được hiển thị theo hợp đồng |
| T09 | JS on | Đổi select sang accessibility | Hàng hiện đúng, status cập nhật |
| T10 | Mở English | Nhấn link English | Nội dung/labels bằng tiếng Anh |
| T11 | Đối chiếu 2 ngôn ngữ | So 7 dòng lịch | ID/giờ/offset giữ nguyên |
| T12 | Form trống | Nhấn Submit | Browser/server hướng dẫn trường bắt buộc |
| T13 | Email sai | Submit | Server trả lỗi bằng chữ theo ngôn ngữ |
| T14 | Session giả | POST `session=unknown` | Server từ chối hoặc thông báo phù hợp |
| T15 | CSRF thiếu/sai | POST theo môi trường test | Server không ghi đăng ký trái chính sách |
| T16 | Đăng ký hợp lệ | POST với server hoạt động | Có xác nhận thực, PRG 303 |
| T17 | Gửi trùng | Submit hai lần | Không tạo nhiều đăng ký không mong muốn |
| T18 | Server 503 | Submit trong mô phỏng lỗi | Không thông báo thành công giả |
| T19 | Keyboard | Tab/Shift+Tab/Enter/Space | Điều hướng và form sử dụng được |
| T20 | Screen reader | Đọc headings/table/form | Có tên, nhãn và thứ tự phù hợp |
| T21 | Zoom/viewport hẹp | Zoom 200–400% | Chữ, form không bị cắt; lịch có đường đọc |
| T22 | Font lỗi | Chặn web font nếu có | Tiếng Việt và tiếng Anh còn đọc |
| T23 | Dark/forced colors | Thử chế độ tương phản | Link/focus/trạng thái còn nhận biết |
| T24 | No-network sau tải | Thử đọc nội dung đã nhận | Nội dung HTML đang có vẫn đọc; không hứa POST thành công offline |
| T25 | Trang thành công/error | Mở response của từng ngôn ngữ | `lang`, nội dung và URL tương ứng |
| T26 | Link chính sách | Mở help/privacy của 2 locale | Đích thật, không lỗi 404 |
| T27 | CSS một phần | Chặn base/layout/theme nếu tách file | Không mất tương phản hoặc focus |
| T28 | XSS test trong môi trường an toàn | Submit ký tự `<`/`&` trong tên | Server escape đúng, không chèn HTML thực thi |

### 22.1. Thử từng nguyên nhân trước

Một lượt thử chặn CSS, JS, ảnh và server cùng lúc cho biết trang có vấn đề, nhưng không giúp biết **tầng nào** gây ra. Thử độc lập trước, sau đó chạy tổ hợp.

### 22.2. “CSS-off” có nhiều cách

- Chặn `/assets/conference.css` trong Network.
- Vô hiệu hóa author styles nếu DevTools hỗ trợ.
- Chặn từng file nếu stylesheet được chia.

Chặn một file không đồng nghĩa mọi CSS trong trang đều bị tắt nếu vẫn có inline/style khác.

### 22.3. “JS-off” không phải chỉ bỏ script trong source

Thử disable JavaScript ở client hoặc chặn đúng JS URL. Kiểm tra script có được cache/Service Worker trả lại không. Chức năng cơ bản phải qua HTTP thật, không phải giả bằng đường JS từ lượt trước.

### 22.4. Tình huống chặn backend cần kiểm soát

Chỉ giả lập 422/503 trong môi trường được phép; không cố gây lỗi hoặc spam endpoint production. Dùng dữ liệu thử không chứa thông tin người dùng thật.

### 22.5. Một case không có backend là `BLOCKED`

Nếu chỉ có HTML tĩnh, không thể khẳng định T16 “đăng ký hợp lệ” PASS. Cần ghi **BLOCKED: Chưa có endpoint POST** hoặc **NOT TESTED**, tùy thực tế; không gán Pass chỉ vì button có thể bấm.

## 23. Kịch bản chẩn đoán trong DevTools

### 23.1. Chặn stylesheet

1. Mở DevTools Network trước khi reload.
2. Bật request blocking đối với `/assets/conference.css`.
3. Reload; xác nhận request bị block trong Network.
4. Đọc h1, thời gian, caption, bảng, form.
5. Dùng Tab để đi qua các link và trường.
6. Chọn ngôn ngữ khác.
7. Kiểm tra không có nội dung bắt buộc chỉ tồn tại trong CSS.

### 23.2. Chặn JavaScript

1. Chặn `/assets/agenda-filter.js` hoặc disable JavaScript.
2. Reload `/vi/hoi-thao`.
3. Chọn chủ đề “Biểu mẫu”.
4. Bấm “Áp dụng bộ lọc”.
5. Xác nhận GET `/vi/hoi-thao?topic=forms` được gửi.
6. Xác nhận server trả các mục phù hợp và điều hướng vẫn hoạt động.
7. Nhập form đăng ký; xác nhận POST có thể được gửi.

### 23.3. Kiểm tra thời gian tải

Ghi thời điểm start/finish của HTML, CSS, JS và ảnh (nếu có). Request có thể chồng lấp; **không cộng thời lượng từng file để suy tổng thời gian trang**. Dùng Network và Performance để phân tích render-blocking, layout shift và khả năng tương tác thực.

### 23.4. Khi status 200 nhưng nội dung sai

- CSS URL trả HTML error page với `Content-Type` sai.
- JS trả redirect đến login.
- Server GET filter trả trang tiếng Việt trên URL `/en/conference`.
- Form POST trả 200 HTML “success” dù database chưa ghi.

Cần kiểm tra **response body, headers, redirect, DOM và kết quả nghiệp vụ**, không chỉ mã trạng thái.

### 23.5. Một số log có thông tin nhạy cảm

Request POST và HAR có thể chứa tên, email, cookie hoặc token. Không chụp/đăng log công khai; dùng dữ liệu thử và loại thông tin nhạy cảm khỏi báo cáo.

## 24. Kiểm thử đa ngôn ngữ theo nguồn sự thật

### 24.1. Ma trận giá trị ổn định

| Kiểu dữ liệu | Ví dụ | Có được dịch không? |
| --- | --- | --- |
| Event ID | `html-day-2027` | Không |
| Session ID | `opening`, `forms`, `a11y` | Không |
| Topic value | `semantic`, `forms`, `accessibility` | Không |
| Date ISO | `2027-03-20` | Không |
| Datetime với offset | `2027-03-20T09:00:00+07:00` | Không |
| Tên sự kiện | Ngày hội… / Resilient… | Có |
| Session title | Khai mạc… / Opening… | Có |
| Form labels | Họ tên / Full name | Có |
| Validation error | Email chưa đúng / Invalid email | Có |
| URL page/form | `/vi` / `/en` | Theo locale |
| Giờ hiển thị | 09:00 | Có thể định dạng theo ngôn ngữ, không tự đổi thời điểm |
| Múi giờ thể hiện | ICT/UTC+07:00 | Cần minh bạch ở cả hai |

### 24.2. Bộ kiểm tra dữ liệu lịch

Có thể viết một test server/template ở dự án thật để:

- So sánh số phiên giữa hai locale.
- So sánh ID và topic.
- So sánh ISO start/end của từng ID.
- Phát hiện phiên có giờ kết thúc trước giờ bắt đầu.
- Phát hiện URL liên kết đến phiên không tồn tại.
- Kiểm tra tiêu đề/description của mỗi locale không rỗng.
- Kiểm tra endpoint phản hồi bằng ngôn ngữ tương ứng.
- Kiểm tra nội dung thay đổi được cập nhật cả hai phiên bản.

### 24.3. Thử deep link

`/vi/hoi-thao#registration` và `/en/conference#registration` phải tới cùng phần chức năng tương đương. Khi đổi ngôn ngữ từ một mục sâu, dự án nâng cao có thể bảo tồn fragment tương ứng bằng link server-generated; không dùng JS là đường duy nhất để tìm phần đăng ký.

### 24.4. Thử tên ngày

Trang tiếng Việt dùng `20/03/2027`, tiếng Anh dùng `March 20, 2027` để tránh mơ hồ. Giá trị machine-readable ISO giống nhau. Nếu người đọc có timezone khác, vẫn biết toàn bộ lịch đang theo UTC+07:00.

### 24.5. Thử giọng đọc

`lang="en"` và `lang="vi"` hỗ trợ việc lựa chọn giọng đọc. Khi tên link đổi ngôn ngữ đặt trong trang Việt, `lang="en"` trên chữ English giúp công nghệ hỗ trợ có thông tin ngôn ngữ chính xác khi hỗ trợ.

## 25. Lỗi thường gặp khi xây đồ án

**Lỗi 1 — Chỉ có `<div id="app">`:** JS hỏng → không còn lịch hoặc form. Sửa bằng HTML render từ server.

**Lỗi 2 — Dùng một URL rồi thay toàn bộ text bằng JS:** JS tắt → một ngôn ngữ không dùng được. Dùng hai URL trang hoàn chỉnh.

**Lỗi 3 — Đổi chữ sang English nhưng vẫn để `lang="vi"`:** Công nghệ hỗ trợ có thể chọn giọng đọc không phù hợp. Sửa `lang` trên document.

**Lỗi 4 — Chỉ đổi `hreflang` trong `head`:** Người dùng không có link đổi ngôn ngữ. Thêm `a href` trong body.

**Lỗi 5 — Chỉ đổi tên ngôn ngữ, không đổi giờ/lỗi:** Trang dịch không đầy đủ. Dùng chung dữ liệu và dịch mọi chuỗi hướng dẫn.

**Lỗi 6 — Lịch chỉ là ảnh:** Ảnh 404 hoặc bị chặn → mất dữ kiện. Dùng bảng/danh sách HTML có mô tả.

**Lỗi 7 — Thời gian thiếu UTC offset:** Người dùng ở khu vực khác có thể tham dự sai giờ. Ghi rõ UTC+07:00.

**Lỗi 8 — `datetime` không nhất quán với chữ:** Máy và người đọc thấy mốc khác nhau. Sinh từ cùng dữ liệu.

**Lỗi 9 — Bảng lịch thiếu caption/header:** Screen reader khó biết cột giờ/phiên. Thêm `caption` và `th scope`.

**Lỗi 10 — Xây lịch bằng layout table không rõ nghĩa:** Người dùng nghe cấu trúc hàng/cột không đúng dữ liệu. Giữ data table thật và dùng CSS layout cho shell.

**Lỗi 11 — Lọc lịch chỉ qua JS:** JS 404 làm bộ lọc vô hiệu. Dùng GET form và server route.

**Lỗi 12 — Script lọc xóa hàng khỏi DOM:** Khi đổi topic không còn hàng để hiện lại. Giữ dữ liệu đầy đủ hoặc tải lại từ server; với mẫu này dùng `hidden`.

**Lỗi 13 — CSS override `[hidden]`:** Các hàng “ẩn” vẫn hiện. Kiểm tra cascade/Computed, không viết quy tắc display áp lên hàng trái ý định.

**Lỗi 14 — Không có `name` trong input:** Form không gửi key dự kiến. Kiểm tra request body.

**Lỗi 15 — `button type="button"` thay Submit:** Không có JS thì không gửi đăng ký. Dùng `type="submit"`.

**Lỗi 16 — Dựa vào HTML `required` như xác thực duy nhất:** Request HTTP có thể bỏ qua browser validation. Validate tại server.

**Lỗi 17 — CSRF token tĩnh trong template:** Không có bảo vệ hợp lệ. Tạo/kiểm tra theo kiến trúc server.

**Lỗi 18 — Gửi AJAX rồi báo thành công ngay:** Network/server lỗi vẫn hiện xác nhận giả. Chỉ xác nhận sau khi server xử lý thành công.

**Lỗi 19 — Response lỗi chỉ là màu đỏ:** Người tắt CSS không biết trường sai. Thêm chữ và liên kết `aria-describedby`.

**Lỗi 20 — Thư xác nhận là nguồn dữ liệu duy nhất:** Email bị chặn làm người dùng không có trạng thái rõ. Trang kết quả server phải thể hiện đúng.

**Lỗi 21 — Đăng ký trùng khi gửi lại:** Mạng chậm khiến người dùng bấm hai lần. Backend có chính sách duplicate/idempotency.

**Lỗi 22 — CSS body ẩn cho tới khi JS tải:** Mạng chậm → trang trắng. Để nội dung nền hiện sẵn.

**Lỗi 23 — Tách màu button qua file phụ thuộc:** CSS một phần gây chữ trắng/nền trắng. Đặt cặp màu baseline cùng nhau.

**Lỗi 24 — Chuyển DOM order bằng `order`:** Thứ tự focus không khớp màn hình. Sửa HTML source order.

**Lỗi 25 — Trang privacy/help là link giả:** Người dùng không có thông tin quan trọng. Triển khai route hoặc nêu chính xác phạm vi demo.

**Lỗi 26 — Gọi “đã test” dù chưa có backend/browser:** Đây là sai sót báo cáo. Ghi NOT TESTED hoặc BLOCKED theo thực tế.

## 26. Quy trình triển khai theo từng mốc

### Mốc A — Khóa dữ liệu và nội dung

1. Xác định tên, ngày, mốc giờ, offset và hình thức.
2. Chốt ID phiên không dịch.
3. Viết lịch tiếng Việt và tiếng Anh cùng dữ kiện.
4. Dịch nhãn form, FAQ và các lỗi backend.
5. Xác định URL các trang và endpoint.

**Điều kiện hoàn thành:** dữ liệu hội thảo nhất quán giữa hai ngôn ngữ.

### Mốc B — HTML không CSS/JS

1. Tạo hai HTML document có `lang` và metadata.
2. Thêm link đổi ngôn ngữ.
3. Tạo bảng lịch có caption, th/time.
4. Tạo form GET filter và POST registration.
5. Thêm liên kết support/privacy và FAQ.
6. Kiểm tra chỉ với HTML.

**Điều kiện hoàn thành:** người dùng đọc lịch, đổi ngôn ngữ, gửi request form native.

### Mốc C — Backend

1. Render dữ liệu HTML từ nguồn chung.
2. Triển khai GET filter.
3. Triển khai POST register.
4. Tạo CSRF token, validate và giới hạn chỗ phù hợp.
5. Trả HTML lỗi theo locale.
6. Sau thành công dùng 303 và trang kết quả.
7. Xử lý duplicate/spam/nỗ lực gửi lại.

**Điều kiện hoàn thành:** có bằng chứng đăng ký thật, không chỉ form hiển thị.

### Mốc D — CSS

1. Thêm typography/font fallback.
2. Thiết kế nav và bảng cuộn trên mobile.
3. Giữ focus ring và cặp màu text/background.
4. Test CSS chậm, CSS 404 và CSS một phần.
5. So lại zoom, dark/forced colors.

**Điều kiện hoàn thành:** CSS tăng tính dễ đọc, không trở thành điều kiện sống của nội dung.

### Mốc E — JavaScript tùy chọn

1. Gắn change listener vào select lọc.
2. Hiện/ẩn hàng bằng `hidden`.
3. Dùng `aria-live="polite"` phản hồi trạng thái.
4. Giữ nút Submit GET và server route.
5. Thử JS 404/runtime error.

**Điều kiện hoàn thành:** script thêm tiện ích nhưng không phá đường nền.

### Mốc F — Nghiệm thu

1. Chạy ma trận T01–T28.
2. Ghi kết quả theo từng browser/OS/phiên bản.
3. Chạy keyboard + screen reader.
4. So dữ liệu hai locale.
5. Ghi lỗi và mức độ.
6. Sửa rồi kiểm thử hồi quy.
7. Bàn giao bằng chứng, không chỉ ảnh chụp giao diện đẹp.

**Điều kiện hoàn thành:** các tác vụ cốt lõi đạt PASS trên môi trường đã cam kết; các ca chưa thử được nêu rõ.

## 27. Rubric chấm đồ án

Bảng dưới là rubric **đề xuất cho bài thực hành**, không phải tiêu chuẩn đánh giá duy nhất.

| Hạng mục | Điểm tối đa | Tiêu chí |
| --- | ---: | --- |
| Hai trang ngôn ngữ | 15 | `lang`, hreflang, link thật, text dịch đầy đủ |
| Lịch hội thảo | 15 | 7 mục nhất quán, table/caption/th/time/UTC+07:00 |
| Form HTML native | 15 | label/name/action/method/required/select/submit |
| Backend và xác nhận | 15 | validation, CSRF, 422 lỗi, 303 thành công, tránh trùng |
| Resilience CSS/JS | 15 | no-CSS/no-JS, GET filter, JS enhancement |
| Accessibility | 10 | heading/landmark/focus/table/lỗi/screen reader |
| Trải nghiệm responsive | 5 | zoom, bảng cuộn, màu và font dễ đọc |
| Kiểm thử & báo cáo | 10 | ma trận, bằng chứng, trạng thái, lỗi và hồi quy |
| **Tổng** | **100** | |

### 27.1. Điều kiện loại trừ nghiệm thu bất kể điểm

Không phê duyệt sản phẩm để dùng thật nếu:

- Trang mất toàn bộ lịch khi JS không chạy.
- Chỉ có một ngôn ngữ dùng được nhưng tuyên bố hỗ trợ hai ngôn ngữ.
- Form POST không triển khai nhưng báo đăng ký thành công.
- Hệ thống lưu dữ liệu sai/trùng nghiêm trọng hoặc có lỗi bảo mật.
- Giờ hội thảo giữa hai phiên bản không nhất quán.
- Người dùng bàn phím không thể đăng ký.
- Thông tin quan trọng chỉ nằm trong ảnh/CSS.

### 27.2. Điểm không thể cho chỉ từ đọc code

Phần backend và browser compatibility chỉ được xác nhận sau khi có endpoint và phép thử. Nếu mới hoàn thành HTML/CSS/JS mẫu, đánh dấu những hạng mục chưa chạy là **chưa xác minh**.

### 27.3. Dễ tiếp cận không phải “có thêm aria”

HTML semantic và control native đã giải quyết nhiều việc. ARIA nên mô tả thêm trạng thái thực, không dùng để che việc thiếu label, heading hoặc URL.

## 28. Biên bản kiểm thử mẫu

Một biểu mẫu ghi nhận có thể dùng:

```text
Mã đồ án: HTML-DAY-2027
Bản dựng: demo-v1
Ngôn ngữ: vi / en
Browser/OS: [ghi thực tế]
Ngày thử: [YYYY-MM-DD]
Môi trường: local / staging / production
Tài nguyên bị chặn: CSS / JS / ảnh / không
Trạng thái server: hoạt động / 422 / 503 / chưa có

Case ID: T03
Mục tiêu: Lọc lịch khi JS bị chặn

Các bước:
1. Chặn /assets/agenda-filter.js.
2. Mở /vi/hoi-thao.
3. Chọn Forms.
4. Bấm Áp dụng bộ lọc.
5. Kiểm tra URL và bảng lịch trả về.

Kết quả mong đợi:
- GET ?topic=forms được gửi.
- Server trả các dòng forms + general.
- Giá trị select được bảo toàn.

Kết quả thực tế:
[điền sau khi thử]

Trạng thái:
PASS / FAIL / BLOCKED / NOT TESTED

Bằng chứng:
[đường dẫn nội bộ được kiểm soát, đã bỏ dữ liệu nhạy cảm]

Mức độ lỗi:
P0 / P1 / P2 / P3 nếu FAIL

Người xử lý và phiên bản kiểm thử lại:
[điền]
```

### 28.1. Phân biệt bốn trạng thái

- **PASS:** đã thử và kết quả quan sát đúng tiêu chí.
- **FAIL:** đã thử và có bằng chứng khác tiêu chí.
- **BLOCKED:** không thể thử vì thiếu backend, quyền hoặc môi trường.
- **NOT TESTED:** chưa thực hiện ca.

Không ghi PASS cho những case chưa chạy.

### 28.2. Mức độ nghiêm trọng

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **P0** | Mất tác vụ cốt lõi hoặc rủi ro nghiêm trọng | Form không thể submit; báo thành công giả; lỗi quyền truy cập |
| **P1** | Trở ngại đáng kể cho nội dung/accessibility | Giờ sai giữa ngôn ngữ; không có label; link không dùng bằng keyboard |
| **P2** | Gây khó khăn nhưng còn đường dùng được | Bảng phải cuộn quá nhiều, layout vỡ trên mobile |
| **P3** | Khác biệt chủ yếu thẩm mỹ | Border, khoảng cách hoặc icon trang trí lệch |

### 28.3. Báo cáo phải có hành vi cụ thể

“Không được trên điện thoại” không đủ. Cần mô tả thiết bị, browser, viewport, bước tái hiện, URL và điều gì mất: nút bị che, bảng không cuộn hay server trả lỗi.

## 29. Bài tập thực hành

### Bài 1: Viết acceptance criteria

Với đồ án hội thảo ngày 20/03/2027, hãy ghi ít nhất sáu tiêu chí người tham dự phải đạt khi cả CSS và JS không có.

### Bài 2: Dịch nhưng giữ dữ kiện

Tạo cấu trúc hai URL `/vi/hoi-thao`, `/en/conference` với `lang`, tên hội thảo và link đổi ngôn ngữ. Nêu hai thuộc tính khác nhau giữa `lang` và `hreflang`.

### Bài 3: Metadata

Viết `head` tối thiểu có title, UTF-8, viewport và hai `alternate hreflang` URL đầy đủ. Giải thích vì sao chỉ `alternate` chưa đủ cho người dùng đổi ngôn ngữ.

### Bài 4: Timezone

Cho giờ bắt đầu phiên `forms` là 09:45 ngày 20/03/2027 theo UTC+07:00. Viết phần tử `time` đúng và đổi sang UTC. Có thể tự đổi giờ bằng `time` mà không dùng JS/server không?

### Bài 5: Kiểm tra chồng lấp lịch

Từ bảy mục lịch trong đề, tính tổng thời lượng có phiên và tổng thời lượng khoảng nghỉ từ 08:30 tới 16:30. Các phiên có chồng thời gian không?

### Bài 6: Bảng lịch

Tạo bảng hai hàng mẫu gồm `opening` 09:00–09:30 và `forms` 09:45–10:45. Bảng phải có `caption`, `th scope` và `time datetime`.

### Bài 7: Lọc lịch không JS

Viết form GET tới `/vi/hoi-thao` có select `name="topic"` với `all`, `semantic`, `forms` và `accessibility`. Mô tả server phải làm gì khi nhận `?topic=forms`.

### Bài 8: Lọc nhanh có JS

Một nhóm định xóa các `tr` không phù hợp khỏi DOM khi user chọn topic. Nêu nhược điểm, đề xuất cách nâng cấp an toàn hơn và cách giữ đường GET nền.

### Bài 9: Form đăng ký

Viết form POST `/vi/dang-ky` có full_name, email, session và submit native. Ghi rõ trường nào cần `name`/`required` và server phải xử lý CSRF thế nào.

### Bài 10: Server lỗi nhập

Người dùng để trống `session`. Đề xuất HTML response có thông báo lỗi, `aria-invalid` và liên kết nhãn/trường; nêu cách xử lý khi CSS và JS không tải.

### Bài 11: PRG

Sau POST hợp lệ, server muốn tránh người dùng refresh gửi lại form. Viết status và Location phù hợp, rồi mô tả trang nhận GET cần thông báo điều gì.

### Bài 12: Hai bản ngôn ngữ lỗi lệch giờ

Trang Việt ghi 09:45–10:45, trang Anh ghi 10:45–11:45 cho cùng ID `forms`. Đây là lỗi gì? Hãy đề xuất cách ngăn nó xuất hiện lần nữa.

### Bài 13: Images-off và font lỗi

Banner chứa dòng chữ “Đăng ký trước 17:00”; khi ảnh bị chặn, thông tin mất. Font CDN thiếu glyph dấu tiếng Việt. Hãy sửa cả hai theo HTML-first.

### Bài 14: CSS/JS kết hợp thất bại

Một trang đặt `body{opacity:0}` và chỉ thêm class `ready` khi JS đã tải và khởi tạo. CSS tải nhưng JS 404, hậu quả gì? Viết giải pháp không khóa nội dung.

### Bài 15: Keyboard/screen reader

Nêu ít nhất tám thao tác cần thử để xác minh đổi ngôn ngữ, bảng lịch, form, link và thông báo lỗi dùng được bằng bàn phím và trình đọc màn hình.

### Bài 16: Bảo mật dữ liệu form

Một backend chỉ kiểm tra `type=email` ở HTML, nhận mọi `session`, không kiểm tra CSRF và trả lại `full_name` vào HTML bằng nối chuỗi. Nêu tối thiểu bốn rủi ro và cách sửa.

### Bài 17: Chấm rubric

Một nhóm đạt: ngôn ngữ 12/15, lịch 14/15, form 12/15, backend 10/15, resilience 13/15, accessibility 8/10, responsive 5/5, báo cáo 7/10. Tính tổng. Nếu POST chưa có endpoint thật nhưng nhóm chấm backend 10/15, có thể coi sản phẩm đã nghiệm thu không?

### Bài 18: Bài tổng hợp bàn giao

Đề xuất gói đồ án hoàn chỉnh gồm hai HTML, CSS, JS, server contract, test matrix, kết quả, lỗi và hướng dẫn triển khai. Nêu ít nhất năm lỗi chặn phát hành và ba lỗi có thể ưu tiên sau theo tác động.

## 30. Đáp án tham khảo và cách tự đối chiếu

### Đáp án bài 1 — Acceptance criteria

Ít nhất sáu điều phải đúng khi CSS và JS không có:

1. Tên hội thảo và ngày 20/03/2027 hiển thị bằng chữ.
2. Múi giờ UTC+07:00 được nêu rõ.
3. Bảng lịch có đủ bảy mục, cột rõ và giờ đúng.
4. Link chuyển tiếng Việt/English mở được hai trang hoàn chỉnh.
5. Form GET filter có `action`, `name`, `select` và nút submit.
6. Form POST đăng ký có label/name/required và submit native.
7. Trang server trả lỗi/hoàn tất bằng HTML có nghĩa.
8. Link hỗ trợ/chính sách dẫn đến URL thật.
9. Skip link và thứ tự đọc/focus vẫn hợp lý.
10. Nội dung không nằm duy nhất trong ảnh hoặc CSS.

Tiêu chí phải được thử trên môi trường có backend, không suy rằng markup đẹp là đủ.

### Đáp án bài 2 — Hai URL/`lang`

```html
<!-- Trang tiếng Việt -->
<html lang="vi">
  <!-- ... -->
  <a href="/en/conference" lang="en" hreflang="en">
    English
  </a>
</html>
```

```html
<!-- Trang tiếng Anh -->
<html lang="en">
  <!-- ... -->
  <a href="/vi/hoi-thao" lang="vi" hreflang="vi">
    Tiếng Việt
  </a>
</html>
```

`lang` báo ngôn ngữ văn bản của phần tử/tài liệu; `hreflang` gợi ý ngôn ngữ **đích** liên kết. Không đặt hai document trong một HTML document thật; hai đoạn trên chỉ minh họa hai response riêng.

### Đáp án bài 3 — Metadata

```html
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1">

  <title>Ngày hội HTML bền vững 2027</title>

  <link
    rel="alternate"
    hreflang="vi"
    href="https://events.example.org/vi/hoi-thao">

  <link
    rel="alternate"
    hreflang="en"
    href="https://events.example.org/en/conference">
</head>
```

`rel="alternate"` là metadata quan hệ tài liệu; để người dùng chuyển ngôn ngữ, cần `<a href="/en/conference">English</a>` trong body.

### Đáp án bài 4 — `time` và UTC

```html
<time datetime="2027-03-20T09:45:00+07:00">
  09:45
</time>
```

Giờ UTC:

\[
09{:}45 - 07{:}00 = 02{:}45\text{ UTC}
\]

Đó là **02:45 UTC ngày 20/03/2027**, cùng thời điểm. `time` chỉ mang dữ liệu máy đọc được, không tự đổi giờ theo timezone của người dùng. Nếu muốn hiển thị nhiều múi giờ, phải chuẩn bị thêm nội dung ở server hoặc tăng cường JS có fallback.

### Đáp án bài 5 — Thời lượng

Thời lượng từng mục:

- Check-in 08:30–09:00: 30 phút.
- Opening 09:00–09:30: 30 phút.
- Forms 09:45–10:45: 60 phút.
- Resilience 11:00–12:00: 60 phút.
- i18n 13:30–14:30: 60 phút.
- Accessibility 14:45–15:45: 60 phút.
- Q&A 15:45–16:30: 45 phút.

Tổng thời gian các mục:

\[
30 + 30 + 60 + 60 + 60 + 60 + 45
= 345\text{ phút} = 5\text{ giờ }45\text{ phút}.
\]

Khung toàn sự kiện 08:30–16:30:

\[
8\times60 = 480\text{ phút}.
\]

Khoảng nghỉ/cách quãng:

- 09:30–09:45: 15 phút.
- 10:45–11:00: 15 phút.
- 12:00–13:30: 90 phút.
- 14:30–14:45: 15 phút.

\[
15 + 15 + 90 + 15 = 135\text{ phút}.
\]

Kiểm tra:

\[
345 + 135 = 480\text{ phút}.
\]

Các mục **không chồng lấp** theo mốc đầu/cuối đã cho; một số mục nối liền nhau mà không có khoảng trống (09:00 và 15:45).

### Đáp án bài 6 — Bảng hai dòng có dữ liệu thời gian

```html
<table>
  <caption>
    Hai phiên ngày 20/03/2027, giờ UTC+07:00
  </caption>

  <thead>
    <tr>
      <th scope="col">Bắt đầu</th>
      <th scope="col">Kết thúc</th>
      <th scope="col">Phiên</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">
        <time datetime="2027-03-20T09:00:00+07:00">
          09:00
        </time>
      </th>
      <td>
        <time datetime="2027-03-20T09:30:00+07:00">
          09:30
        </time>
      </td>
      <td>Khai mạc: HTML có ngữ nghĩa</td>
    </tr>

    <tr>
      <th scope="row">
        <time datetime="2027-03-20T09:45:00+07:00">
          09:45
        </time>
      </th>
      <td>
        <time datetime="2027-03-20T10:45:00+07:00">
          10:45
        </time>
      </td>
      <td>Biểu mẫu không phụ thuộc JavaScript</td>
    </tr>
  </tbody>
</table>
```

Đánh giá theo khả năng đọc được cột và mối quan hệ mỗi hàng, không theo màu sắc/độ rộng của bảng.

### Đáp án bài 7 — GET filter

```html
<form action="/vi/hoi-thao" method="get">
  <label for="topic">Lọc theo chủ đề</label>

  <select id="topic" name="topic">
    <option value="all">Tất cả</option>
    <option value="semantic">Cấu trúc HTML</option>
    <option value="forms">Biểu mẫu</option>
    <option value="accessibility">
      Khả năng tiếp cận
    </option>
  </select>

  <button type="submit">Áp dụng bộ lọc</button>
</form>
```

Server nhận `topic=forms`, xác thực giá trị, render chỉ hàng `forms` và `general` theo hợp đồng, giữ option `forms` selected và nêu rõ lịch đã lọc. Có thể giữ mọi hàng trong DOM với `hidden` để JS hiện lại khi cần.

### Đáp án bài 8 — Lọc bằng JS

Xóa hẳn hàng không phù hợp làm mất dữ liệu để hiện lại khi chọn topic khác. Không nên chỉ lọc bằng script vì nếu JS lỗi, chức năng lọc biến mất.

Phương án:

```js
function filterAgenda(rows, topic) {
  for (const row of rows) {
    row.hidden = !(
      topic === "all" ||
      row.dataset.topic === topic ||
      row.dataset.topic === "general"
    );
  }
}
```

Gắn với `change`, thêm thông báo `aria-live` sau thay đổi; **không** `preventDefault` trên GET Submit. Server vẫn hỗ trợ `?topic=...`.

### Đáp án bài 9 — Form đăng ký

```html
<form action="/vi/dang-ky" method="post">
  <!-- Server tạo token CSRF thật khi render. -->
  <input
    type="hidden"
    name="csrf_token"
    value="{{csrf_token}}">

  <label for="name">Họ và tên</label>
  <input
    id="name"
    name="full_name"
    type="text"
    required>

  <label for="email">Email</label>
  <input
    id="email"
    name="email"
    type="email"
    required>

  <label for="session">Phiên quan tâm</label>
  <select
    id="session"
    name="session"
    required>
    <option value="">Chọn phiên</option>
    <option value="opening">Khai mạc</option>
    <option value="forms">Biểu mẫu</option>
    <option value="a11y">Accessibility</option>
  </select>

  <button type="submit">Gửi đăng ký</button>
</form>
```

`name` cần có trên các control gửi dữ liệu; `required` cho những trường bắt buộc; server cần validate toàn bộ và xác minh CSRF theo session/chính sách.

### Đáp án bài 10 — Lỗi khi thiếu phiên

```html
<div role="alert">
  <h2>Chưa thể gửi đăng ký</h2>
  <p>Vui lòng chọn một phiên quan tâm.</p>
  <p>
    <a href="#session">
      Đi tới trường chọn phiên
    </a>
  </p>
</div>

<form action="/vi/dang-ky" method="post">
  <!-- Token CSRF phải được server render. -->

  <label for="session">Phiên quan tâm</label>

  <p id="session-error">
    Trường này bắt buộc.
  </p>

  <select
    id="session"
    name="session"
    aria-invalid="true"
    aria-describedby="session-error"
    required>
    <option value="">Chọn phiên</option>
    <option value="opening">Khai mạc</option>
    <option value="forms">Biểu mẫu</option>
    <option value="a11y">Accessibility</option>
  </select>

  <button type="submit">Gửi lại</button>
</form>
```

Đoạn minh họa lược những trường khác; response thật cần đủ form và CSRF token. Server không được phụ thuộc script để chèn lỗi; chữ và liên kết đã có trong HTML.

### Đáp án bài 11 — PRG

Sau khi lưu đăng ký hợp lệ:

```http
HTTP/1.1 303 See Other
Location: /vi/dang-ky/thanh-cong
```

Browser mở GET trang thành công, có `h1` xác nhận thực sự đã ghi nhận dữ liệu và link về hội thảo. Nếu chỉ mới tiếp nhận yêu cầu chờ duyệt, ghi rõ “Đã nhận yêu cầu” thay vì “Đã có chỗ”.

### Đáp án bài 12 — Lệch giờ giữa hai locale

Đây là **lỗi nhất quán dữ liệu nghiệp vụ**, có thể khiến người dùng tham dự sai giờ. Không sửa chỉ ở lớp hiển thị; dùng chung ID `forms` và mốc ISO trên server, sinh cả hai locale từ cùng nguồn và thêm test so sánh start/end theo ID.

### Đáp án bài 13 — Ảnh và font

Thêm đoạn chữ thực:

```html
<aside aria-labelledby="deadline-title">
  <h2 id="deadline-title">Hạn đăng ký</h2>
  <p>
    Đăng ký trước
    <strong>17:00 ngày 15/01/2027</strong>
    (UTC+07:00).
  </p>
</aside>
```

Đây là ví dụ về hạn đăng ký **giả định riêng của bài tập**, không làm thay đổi lịch hội thảo 20/03/2027. Nếu đưa vào sự kiện mẫu, phải xác nhận hạn đăng ký chính thức.

Font fallback:

```css
body {
  font-family: "Conference Sans", system-ui, Arial, sans-serif;
}
```

Nếu font riêng thiếu glyph tiếng Việt, cần đổi font/subset đúng, thử dấu tiếng Việt và giữ system fallback. Không biến thời hạn thành ảnh chữ.

### Đáp án bài 14 — Body vô hình

Nếu `body{opacity:0}` được áp dụng mà JS thêm `ready` bị lỗi, toàn nội dung có thể trở nên vô hình dù DOM đã có. Bỏ cơ chế ẩn toàn body, render HTML sẵn; CSS thêm bố cục nhưng không khóa khả năng đọc; script chỉ tăng cường các control đã có nền.

### Đáp án bài 15 — Keyboard và screen reader

Một danh sách hợp lệ:

1. Tab tới skip link.
2. Điều hướng trong nav các mục.
3. Đổi English và quay về Tiếng Việt.
4. Kiểm tra `lang` trên mỗi document.
5. Di chuyển theo heading.
6. Đọc caption và cột/hàng bảng lịch.
7. Tab/Enter tới filter GET.
8. Tab tới từng label/input/select.
9. Submit form.
10. Đọc thông báo lỗi và liên kết tới trường.
11. Đọc trang thành công có heading.
12. Lặp lại khi CSS/JS bị chặn.

Nêu rõ tổ hợp browser + assistive technology đã sử dụng khi báo cáo PASS.

### Đáp án bài 16 — Bảo mật và validation

Các lỗi:

- HTML `type=email` chỉ là client-side validation → server phải kiểm tra dữ liệu.
- Chấp nhận mọi `session` → validate bằng allowlist ID.
- Thiếu CSRF protection với cookie session → thêm cơ chế phù hợp.
- Ghép `full_name` thẳng vào HTML → XSS/injection; escape theo ngữ cảnh.
- Không giới hạn độ dài/tần suất → có thể gây spam/DoS.
- Không xử lý duplicate → có thể tạo đăng ký trùng.

Form HTML có ngữ nghĩa giúp UX, nhưng không thay thiết kế backend an toàn.

### Đáp án bài 17 — Rubric

Tổng:

\[
12 + 14 + 12 + 10 + 13 + 8 + 5 + 7 = 81/100.
\]

Dù 81/100, **không được nghiệm thu là sản phẩm đăng ký hoàn chỉnh** nếu POST chưa có endpoint thật. Điểm backend 10/15 trong điều kiện đó không có bằng chứng và cần được đánh giá lại; các ca xử lý đăng ký phải đánh dấu BLOCKED/NOT TESTED cho tới khi triển khai và kiểm tra. Rubric số không thay các điều kiện chặn phát hành.

### Đáp án bài 18 — Gói bàn giao và lỗi chặn

Gói bàn giao:

- Bộ dữ liệu lịch chung với ID/mốc thời gian.
- Hai trang HTML `lang=vi`/`lang=en`, meta/hreflang/link đổi ngôn ngữ.
- Stylesheet tối thiểu độc lập nội dung.
- JS lọc nhanh tùy chọn và route GET filter.
- Form POST có hợp đồng field/CSRF/validation.
- Response lỗi/303/trang thành công ở mỗi ngôn ngữ.
- Ma trận kiểm thử T01–T28 có trạng thái/bằng chứng.
- Bug report, người xử lý và kết quả hồi quy.
- Hướng dẫn triển khai domain/endpoint/privacy/help thật.

Lỗi phải sửa trước phát hành:

1. Trang không có lịch khi JS lỗi.
2. Link đổi ngôn ngữ sai đích hoặc chỉ một locale đầy đủ.
3. Giờ sai/mâu thuẫn giữa các phiên bản.
4. Form POST không hoạt động hoặc server trả thành công giả.
5. Keyboard không tới được Submit hoặc form thiếu label gây cản trở.
6. CSRF/XSS/validation có lỗi nghiêm trọng.
7. Lỗi backend làm mất dữ liệu đăng ký hoặc tạo trùng không kiểm soát.

Các vấn đề có thể xử lý theo mức ảnh hưởng, nếu **không** làm mất thông tin/tác vụ: icon trang trí không hiện, border chưa khớp thiết kế, khoảng cách giữa card chưa hoàn hảo.

## 31. Checklist trước khi nghiệm thu đồ án

### 31.1. Nội dung và đa ngôn ngữ

1. **Sự kiện:** cùng một ID `html-day-2027` trên cả hai locale.
2. **Tên:** bản tiếng Việt và tiếng Anh được dịch đầy đủ.
3. **Ngày:** cả hai mô tả đúng 20/03/2027.
4. **Giờ tổng:** 08:30–16:30, UTC+07:00 ở cả hai bản.
5. **Múi giờ:** Asia/Ho_Chi_Minh nêu rõ, không giả định giờ địa phương của người đọc.
6. **`lang`:** trang Việt `vi`, trang Anh `en`.
7. **Charset:** UTF-8 cho ký tự có dấu.
8. **Viewport:** phù hợp cho thiết bị di động.
9. **Title/description:** phù hợp từng ngôn ngữ.
10. **Alternate:** các `hreflang` liên kết tới URL đúng.
11. **Language nav:** có link thật để người dùng đổi ngôn ngữ.
12. **Current page:** `aria-current="page"` đặt đúng.
13. **Translation:** mọi label, FAQ, lỗi và thành công được dịch.
14. **Fallback:** không cần JS mới đọc được bản tiếng Anh.
15. **Links:** link help/privacy tồn tại trong cả hai ngôn ngữ.

### 31.2. Lịch hội thảo

16. **Đủ mục:** bảy dòng lịch theo dữ kiện đề bài.
17. **Mã:** ID phiên không bị dịch.
18. **Giờ:** mốc bắt đầu/kết thúc đúng, không chồng lấp.
19. **Dữ liệu:** hai locale có ISO datetime/offset giống nhau.
20. **`time`:** dùng `datetime` đúng chuẩn.
21. **Caption:** bảng mô tả ngày và múi giờ.
22. **Header:** `th scope` cho cột/hàng phù hợp.
23. **Không ảnh-only:** lịch không chỉ nằm trong banner.
24. **GET filter:** chọn một topic và bấm submit khi JS tắt.
25. **GET route:** server trả dữ liệu phù hợp, giữ lựa chọn.
26. **JS enhancement:** đổi select cập nhật nhanh, không ngăn Submit.
27. **`hidden`:** trạng thái ẩn nhất quán với CSS/JS/server.
28. **Mobile:** bảng có đường đọc/scroll thích hợp.
29. **Screen reader:** đọc được giờ, phiên và chủ đề.
30. **Thay đổi lịch:** cập nhật đồng thời cả hai ngôn ngữ.

### 31.3. Form đăng ký và backend

31. **POST:** `action` đúng locale và `method=post`.
32. **Labels:** họ tên, email, phiên có nhãn thực.
33. **`name`:** `full_name`, `email`, `session` đúng key.
34. **Required:** trường bắt buộc được khai báo.
35. **Email:** dùng `type=email` nhưng không thay backend check.
36. **Select:** option gửi ID ổn định, có prompt rỗng.
37. **CSRF:** token do server sinh/xác minh, không hard-code.
38. **Validation:** server giới hạn độ dài và allowlist session.
39. **Escape:** dữ liệu người dùng không chèn HTML không an toàn.
40. **Error:** response HTML có heading/text/link tới trường.
41. **`aria-invalid`:** chỉ đánh dấu field thực sự lỗi.
42. **`aria-describedby`:** trỏ thông báo lỗi có trong DOM.
43. **Preserve:** dữ liệu không nhạy cảm đã nhập không mất vô lý.
44. **Duplicate:** có cơ chế tránh ghi trùng không mong muốn.
45. **Abuse:** có rate limit/anti-bot hợp lý và accessible.
46. **Privacy:** đường chính sách dữ liệu được triển khai thật.
47. **Success:** chỉ xác nhận sau khi server ghi nhận.
48. **PRG:** có 303/GET theo chính sách khi thành công.
49. **Locale:** trang lỗi và thành công theo ngôn ngữ tương ứng.
50. **Server error:** 503 không bị nhầm thành success.

### 31.4. Resilience và accessibility

51. **No CSS:** nội dung, lịch và form còn.
52. **No JS:** điều hướng, GET filter, POST còn đường hoạt động.
53. **No CSS + No JS:** thử kết hợp sau khi thử riêng.
54. **JS 404:** không mất nội dung.
55. **CSS 404:** không mất link/nhãn/focus mặc định.
56. **Partial CSS:** không sinh chữ/nền mất tương phản.
57. **Slow network:** không ẩn body vô thời hạn.
58. **Image 404:** thông tin ngày/giờ có sẵn bằng chữ.
59. **Font fail:** tiếng Việt có dấu vẫn đọc được.
60. **Keyboard:** Tab/Shift+Tab/Enter/Space hợp lý.
61. **Focus:** vị trí focus nhìn được.
62. **Screen reader:** heading/landmark/table/form/error rõ nghĩa.
63. **Zoom:** thử 200–400% và màn hình hẹp.
64. **Forced colors:** trạng thái/link có tên, không chỉ màu.
65. **Reduced motion:** không có thông tin phụ thuộc animation.
66. **Form offline:** không hứa gửi thành công khi server chưa nhận.
67. **Accessibility testing:** ghi browser/AT đã dùng, không đoán.
68. **Không JS-only controls:** tính năng bắt buộc có đường nền.
69. **Trình tự DOM:** phù hợp với trình tự nhìn và focus.
70. **Không JS injection:** không dùng innerHTML với dữ liệu chưa escape.

### 31.5. Kiểm thử và bàn giao

71. **Ma trận:** T01–T28 được xem xét.
72. **Trạng thái:** phân biệt PASS/FAIL/BLOCKED/NOT TESTED.
73. **Version:** có mã build và ngày thử.
74. **Môi trường:** ghi client/browser/OS/viewport.
75. **Bằng chứng:** có bước tái hiện và quan sát thực.
76. **URL:** mọi route minh họa được thay bằng route thật khi triển khai.
77. **Dữ liệu thử:** không dùng tên/email thật không được phép.
78. **Log:** loại token, cookie và dữ liệu riêng tư khỏi báo cáo.
79. **Regression:** thử lại hai ngôn ngữ sau sửa.
80. **Release gate:** không còn lỗi chặn chức năng hoặc rủi ro nghiêm trọng.

## 32. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Semantics and elements:** https://html.spec.whatwg.org/multipage/semantics.html
- **WHATWG HTML Living Standard — Forms:** https://html.spec.whatwg.org/multipage/forms.html
- **WHATWG HTML Living Standard — Tables:** https://html.spec.whatwg.org/multipage/tables.html
- **WHATWG HTML Living Standard — `time`:** https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-time-element
- **MDN — HTML `lang`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/lang
- **MDN — `hreflang` attribute:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/hreflang
- **MDN — `time` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/time
- **MDN — `table` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/table
- **MDN — `form` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form
- **MDN — `select` element:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/select
- **MDN — HTML hidden attribute:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/hidden
- **MDN — HTTP 303 See Other:** https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/303
- **W3C WAI — Page structure:** https://www.w3.org/WAI/tutorials/page-structure/
- **W3C WAI — Tables:** https://www.w3.org/WAI/tutorials/tables/
- **W3C WAI — Forms:** https://www.w3.org/WAI/tutorials/forms/
- **W3C WAI — Images:** https://www.w3.org/WAI/tutorials/images/
- **W3C WAI — Language of page:** https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html
- **W3C WAI — WCAG 2.2:** https://www.w3.org/TR/WCAG22/
- **W3C Internationalization — Language declarations:** https://www.w3.org/International/questions/qa-html-language-declarations
- **OWASP — CSRF Prevention Cheat Sheet:** https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
- **Chrome for Developers — DevTools Network:** https://developer.chrome.com/docs/devtools/network/

Các địa chỉ trong bài là URL ví dụ. Mức hỗ trợ API/browser, cách xử lý CSS/JS failure và các quy định bảo vệ dữ liệu có thể thay đổi; khi triển khai thực tế, đối chiếu nguồn kỹ thuật phù hợp môi trường. Đồ án mẫu không cung cấp backend đang chạy hoặc một hệ thống gửi email xác nhận thực, vì vậy các bước cần server phải được đánh giá sau khi endpoint đã triển khai.

## 33. Tổng kết và tiêu chí hoàn thành cuối

### 33.1. Đồ án này kiểm tra điều gì?

Không chỉ khả năng viết HTML đẹp. Người học cần chứng minh rằng:

- **Nội dung:** tên, thời gian, múi giờ và lịch đọc được bằng HTML.
- **Đa ngôn ngữ:** hai URL có nội dung dịch, cùng dữ kiện sự kiện.
- **Đăng ký:** form POST gửi được khi JS lỗi, server có xác nhận thật.
- **Khả năng tiếp cận:** heading, landmark, bảng, label và focus rõ.
- **Khả năng chịu lỗi:** CSS, JS, ảnh hoặc font thất bại không làm mất nội dung cốt lõi.
- **Kiểm thử:** kết quả được quan sát có điều kiện, không suy đoán.

### 33.2. Thế nào là hoàn thành về mặt mã nguồn?

Hai trang HTML có đầy đủ nội dung và cấu trúc, stylesheet và script enhancement được tách riêng, backend contract được mô tả và tất cả routes/fields đã thống nhất. Đây là mức **mẫu đồ án có thể triển khai**.

### 33.3. Thế nào là hoàn thành sản phẩm có thể dùng thật?

Sau khi server, trang chính sách, tài nguyên và endpoint được triển khai, nhóm phải chạy thử các ca nghiệp vụ và resilience trên client mục tiêu. Chỉ khi các tác vụ cốt lõi và bảo mật đạt yêu cầu, mới kết luận trang hoạt động như một dịch vụ đăng ký hội thảo.

### 33.4. Nếu chỉ có thời gian kiểm tra ba thứ?

Ưu tiên:

1. **Tắt CSS và JavaScript:** đọc lịch, đổi ngôn ngữ, lọc GET, gửi POST còn đường hoạt động không?
2. **Gửi đăng ký thật:** server nhận, validate, trả lỗi/thành công đúng và không sinh bản ghi trùng?
3. **Bàn phím/trình đọc màn hình:** có đọc đúng giờ, tìm form, sửa lỗi và nhận biết trạng thái không?

**Kết luận:** Một trang hội thảo đa ngôn ngữ bền vững không đòi tất cả người dùng có JavaScript và CSS đầy đủ. Hãy tạo **hai tài liệu HTML có ngữ nghĩa**, dùng một bộ lịch với `time` và múi giờ rõ ràng, cung cấp **GET để lọc lịch và POST native để đăng ký**, rồi bổ sung CSS/JS như lớp tăng cường. Quan trọng nhất, kiểm thử thực tế khi tài nguyên bị chặn, khi server trả lỗi và khi người dùng sử dụng bàn phím hoặc trình đọc màn hình. Đồ án đạt mục tiêu khi người tham dự vẫn **hiểu lịch, chọn ngôn ngữ và có đường đăng ký đáng tin cậy** dù tài nguyên phụ tải chậm hoặc thất bại.
