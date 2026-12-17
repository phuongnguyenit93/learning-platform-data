# Tránh đưa dữ liệu bí mật vào head hoặc các phần khác của HTML

## Mục tiêu bài học

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích vì sao mọi nội dung HTML gửi đến trình duyệt, kể cả trong `<head>` hoặc phần tử bị ẩn, đều có thể bị người nhận trang đọc được.
2. Nhận diện dữ liệu bí mật, thông tin cá nhân và các giá trị công khai có chủ đích; không đánh đồng mọi chuỗi trông giống “token”.
3. Phát hiện những vị trí dễ làm lộ dữ liệu trong `<title>`, `<meta>`, thuộc tính HTML, bình luận, biểu mẫu, dữ liệu khởi tạo và mã JavaScript.
4. Thiết kế cách truyền **dữ liệu tối thiểu cần hiển thị** cho trình duyệt, giữ thông tin xác thực và khóa bí mật thực sự ở phía máy chủ.
5. Tự kiểm tra trang bằng View Page Source, DevTools và Network; biết các bước xử lý khi lỡ công bố bí mật.

Đây là bài trong chương **Metadata** thuộc module **WEB_HTML**. Một tài liệu HTML tốt cần đúng ngữ nghĩa, dễ tiếp cận và sử dụng được khi tài nguyên tải chậm; đồng thời, tài liệu ấy phải **không tiết lộ dữ liệu mà người đọc trang không được phép biết**. Bài tập tập trung vào cách trình duyệt phân tích HTML, tạo DOM, tải tài nguyên và hệ quả bảo mật của việc gửi dữ liệu xuống máy người dùng.

## 1. Ranh giới quan trọng: máy chủ và trình duyệt

Khi truy cập một trang, trình duyệt nhận tài liệu HTML từ máy chủ hoặc đọc một tệp cục bộ. Trình duyệt phân tích HTML thành **Document Object Model (DOM)**, có thể tải thêm CSS, ảnh, JavaScript, font, dữ liệu API và hiển thị giao diện. Những byte đã gửi cho phía trình duyệt nằm trong phạm vi người dùng có thể quan sát bằng công cụ, kể cả khi giao diện không hiển thị chúng.

~~~text
MÁY CHỦ                                      TRÌNH DUYỆT NGƯỜI DÙNG
┌───────────────────────────────┐            ┌───────────────────────────────┐
│ Cơ sở dữ liệu                 │            │ HTML nguồn / DOM             │
│ Khóa bí mật dịch vụ           │            │ CSS / JavaScript được tải    │
│ Quy tắc phân quyền            │            │ Network: yêu cầu / phản hồi  │
│ Xử lý nghiệp vụ nhạy cảm      │            │ Nội dung hiển thị / bị ẩn    │
└───────────────┬───────────────┘            └───────────────────────────────┘
                │                                         ▲
                └── Chỉ gửi dữ liệu người dùng được xem ─┘
~~~

**Quy tắc an toàn:** Dữ liệu được nhúng vào HTML hoặc tài nguyên mà trình duyệt tải về cần được coi là **đã được công bố cho người nhận tài liệu đó**. CSS, thuộc tính `hidden` và việc không vẽ nội dung lên màn hình chỉ ảnh hưởng đến hiển thị, không tạo cơ chế giữ bí mật.

Ví dụ, đoạn sau có chữ “bí mật” dù người dùng không nhìn thấy nó trên trang:

~~~html
<p hidden>Mã truy cập nội bộ: DEMO-SECRET-NOT-REAL</p>
~~~

Một người mở DevTools → Elements hoặc View Page Source vẫn có thể đọc chuỗi trên. Chuỗi minh họa **không phải thông tin xác thực thật**. Trong dự án thực tế, tuyệt đối không thử nghiệm bằng khóa hoặc dữ liệu cá nhân thật.

### Ba phạm vi dữ liệu cần phân biệt

| Loại dữ liệu | Ví dụ | Có nên đưa vào HTML? |
| --- | --- | --- |
| **Công khai** | Tên khóa học, tiêu đề bài viết, thời lượng, đường dẫn ảnh công khai | Có, khi đúng nhu cầu của trang. |
| **Chỉ dành cho người dùng đã được phép xem** | Thông tin hồ sơ, lịch sử giao dịch của chính người đó | Chỉ gửi sau khi **xác thực và kiểm tra quyền**; gửi đúng trường cần dùng, hạn chế lưu/cache. |
| **Bí mật phía máy chủ** | Khóa riêng, mật khẩu cơ sở dữ liệu, khóa ký, token quản trị dịch vụ, thông tin xác thực giữa các hệ thống | **Không** đưa vào HTML, JavaScript tải xuống hay dữ liệu API công khai. |

Không phải mọi dữ liệu cá nhân đều tuyệt đối không thể xuất hiện trong HTML: khi một người xem trang hồ sơ của **chính họ**, máy chủ có thể phải trả một số thông tin để hiển thị. Điều cần kiểm soát là **ai được phép xem**, **trường dữ liệu nào thực sự cần** và **nó có thể bị lưu hoặc chia sẻ ngoài ý muốn hay không**.

## 2. Vì sao phần `<head>` vẫn là nơi có thể rò rỉ dữ liệu?

Phần `<head>` không vẽ trực tiếp thành các đoạn văn trong trang, nhưng vẫn là một phần của tài liệu HTML. Nó chứa metadata được trình duyệt và nhiều hệ thống khác đọc.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Khóa học HTML | Thư viện học Web</title>
  <meta name="description"
        content="Thực hành cấu trúc HTML và quan sát DOM trong trình duyệt.">
</head>
<body>
  <main>
    <h1>Khóa học HTML</h1>
    <p>Khám phá cách tổ chức nội dung trang theo ngữ nghĩa.</p>
  </main>
</body>
</html>
~~~

Đoạn trên là ví dụ metadata phù hợp: tiêu đề và mô tả nói về **nội dung công khai của trang**. Hãy so sánh với trường hợp không phù hợp:

~~~html
<!-- KHÔNG LÀM: các giá trị chỉ là chuỗi giả để minh họa -->
<head>
  <title>Hồ sơ Nguyễn A - số định danh 000000000</title>
  <meta name="description"
        content="Mã mở khóa hồ sơ: DEMO-PRIVATE-CODE">
  <meta name="internal-api-key"
        content="DEMO-SERVER-KEY">
</head>
~~~

Các giá trị giả trong ví dụ biểu diễn thông tin cá nhân hoặc bí mật nghiệp vụ. Vấn đề không nằm ở tên `name="internal-api-key"` mà ở việc **giá trị nhạy cảm đã được gửi cùng HTML**.

### Những vị trí trong `<head>` cần đặc biệt lưu ý

| Vị trí | Dữ liệu phù hợp | Dữ liệu không nên đưa vào |
| --- | --- | --- |
| `<title>` | Tên trang hoặc chức năng, chẳng hạn “Chi tiết đơn hàng” | Mật khẩu, mã xác minh, số giấy tờ, số thẻ, thông tin riêng tư không cần thiết |
| `<meta name="description">` | Mô tả chủ đề công khai | Mô tả chứa bí mật, thông tin khách hàng hoặc chi tiết hồ sơ |
| `<meta property="og:title">` và `og:description` | Tiêu đề/mô tả cho bản xem trước khi chia sẻ | Dữ liệu cá nhân hoặc nội dung chỉ người có quyền mới được xem |
| `<link rel="canonical">` | URL đại diện của một trang | URL kèm mã phiên, mã khôi phục hoặc tham số bí mật |
| `<script>` / dữ liệu khởi tạo | Cấu hình công khai hoặc dữ liệu người dùng được phép xem | Mật khẩu dịch vụ, token quản trị, khóa riêng hoặc hồ sơ của người dùng khác |
| `<link rel="preload">` / `<link rel="prefetch">` | Tài nguyên có thể công khai và được phép tải | Đường dẫn mang thông tin xác thực trong query string |

Tiêu đề tab có thể xuất hiện khi chia sẻ màn hình hoặc khi duyệt lịch sử/dấu trang. Metadata dành cho chia sẻ như Open Graph cũng có thể bị dịch vụ bên ngoài lấy để tạo bản xem trước. Không coi phần `<head>` là “vùng kín” chỉ vì người dùng thường không nhìn thấy nó trên giao diện.

## 3. Những chỗ khác trong HTML cũng không giữ được bí mật

### 3.1. Phần tử ẩn, vùng bị che và thuộc tính `data-*`

~~~html
<!-- Sai: cố giấu thông tin xác thực trong DOM -->
<div id="config" hidden
     data-admin-token="DEMO-ADMIN-TOKEN">
</div>

<span style="display:none">
  DEMO-INTERNAL-PASSWORD
</span>
~~~

Thuộc tính `hidden`, `display:none`, `visibility:hidden`, phần tử ở ngoài màn hình hoặc một tab giao diện chưa được mở **không tạo bảo vệ dữ liệu**. CSS chỉ quyết định có vẽ nội dung hay không. Công cụ đọc màn hình cũng có những quy tắc riêng về nội dung ẩn, nên cách “giấu” bằng giao diện vừa không bảo mật vừa có thể làm giảm khả năng tiếp cận.

Thuộc tính `data-*` thích hợp để lưu **thông tin giao diện không nhạy cảm** như mã loại thẻ, chế độ hiển thị hoặc số thứ tự. Không dùng `data-*` làm nơi cất token, mật khẩu, khóa truy cập hay dữ liệu khách hàng ngoài quyền xem của người nhận trang.

### 3.2. Trường `<input type="hidden">`

~~~html
<!-- Sai: bí mật phía máy chủ nằm trong HTML của người dùng -->
<input type="hidden"
       name="servicePassword"
       value="DEMO-SECRET">
~~~

Một input “hidden” chỉ là **điều khiển biểu mẫu không được vẽ**. Người dùng có thể thấy và chỉnh giá trị trong DevTools hoặc khi gửi yêu cầu. Không dùng giá trị hidden làm bằng chứng về phân quyền, giá tiền cuối cùng hay quyền quản trị. Máy chủ phải kiểm tra lại mọi dữ liệu được gửi từ biểu mẫu.

Ví dụ đúng: dùng trường hidden cho một lựa chọn **không nhạy cảm** mà máy chủ vẫn cần kiểm tra:

~~~html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" autocomplete="email" required>
  <input type="hidden" name="courseId" value="html-basic">
  <button type="submit">Đăng ký</button>
</form>
~~~

`courseId` chỉ là mã khóa học công khai; máy chủ phải tự xác minh khóa học tồn tại và người dùng đủ quyền đăng ký. Bất kỳ người nào cũng có thể sửa `courseId` trước khi gửi.

**Phân biệt quan trọng:** Một số ứng dụng hợp lệ đặt **CSRF token** trong input hidden để chống giả mạo yêu cầu. Token này được tạo và xác thực theo cơ chế chống CSRF, có thể được gửi cho phiên hoặc biểu mẫu của người dùng được phép truy cập. Nó **không phải khóa bí mật quản trị dùng chung của máy chủ**. Cần triển khai đúng vòng đời, phạm vi và cơ chế xác minh của token; đừng kết luận mọi giá trị tên “token” đều phải giấu khỏi HTML.

### 3.3. Bình luận HTML, dữ liệu JSON và biểu diễn dữ liệu có cấu trúc

~~~html
<!-- Sai: bình luận vẫn nằm trong mã HTML tải về
     Database password: DEMO-DB-PASSWORD
-->

<script type="application/json" id="page-data">
  {"course":"HTML","internalKey":"DEMO-SECRET"}
</script>
~~~

Bình luận HTML không hiển thị như văn bản thông thường, nhưng vẫn nằm trong mã nguồn. `<script type="application/json">` có thể dùng hợp lệ để nhúng **dữ liệu công khai hoặc đã được phân quyền để hiển thị**, nhưng nó vẫn là nội dung phía trình duyệt. Điều tương tự áp dụng cho JSON-LD, thuộc tính `aria-*`, nội dung biểu mẫu chưa mở và dữ liệu “hydration” dùng để khởi tạo ứng dụng.

Chỉ việc xóa một phần tử khỏi DOM sau khi tải trang **không thu hồi** dữ liệu đã được đưa đến người dùng. Dữ liệu có thể đã có trong HTML nguồn, Network hoặc bản sao được lưu trong bộ nhớ.

### 3.4. URL, liên kết và tài nguyên được tải

~~~html
<!-- Sai: mã riêng tư nằm trong URL -->
<a href="/tai-tai-lieu?secret=DEMO-PRIVATE-CODE">
  Tải tài liệu
</a>

<img src="/avatar?access_token=DEMO-ACCESS-TOKEN"
     alt="Ảnh đại diện">
~~~

Giá trị trong URL có thể xuất hiện ở thanh địa chỉ, lịch sử, bản ghi máy chủ, nhật ký mạng, ảnh chụp màn hình hoặc được truyền qua cơ chế chia sẻ URL. Trong một số tình huống, URL cũng có thể bị lộ qua thông tin referrer; mức độ phụ thuộc vào chính sách `Referrer-Policy` và nơi điều hướng. Không xây dựng bảo mật dựa trên giả định rằng người dùng sẽ không nhìn thấy đường dẫn hoặc tham số.

Nếu một hệ thống buộc phải sử dụng **URL có quyền truy cập tạm thời** (signed URL), hãy giới hạn phạm vi, thời hạn và quyền, quản lý việc chia sẻ, cache và ghi log phù hợp. Dạng URL này vẫn là **bearer credential** trong thời gian còn hiệu lực: ai có URL có thể dùng theo quyền mà URL cấp. Không được coi URL tạm là bí mật an toàn nếu nó đã bị công bố rộng rãi.

## 4. JavaScript gửi đến trình duyệt cũng là dữ liệu phía người dùng

Một lỗi thường gặp là chuyển bí mật từ HTML sang mã JavaScript rồi cho rằng đã an toàn:

~~~html
<!-- Sai: giá trị vẫn được tải xuống trình duyệt -->
<script>
  const SERVER_API_SECRET = "DEMO-SERVER-SECRET";
  // Không gọi API máy chủ bằng bí mật nội bộ tại đây.
</script>
~~~

Ngay cả khi mã được nén, đổi tên biến hoặc đặt trong tệp riêng `app.min.js`, người dùng vẫn có thể tải tệp và phân tích nội dung. Source map có thể giúp đọc mã dễ hơn, nhưng **không có source map** cũng không khiến khóa bí mật trong bundle được bảo vệ.

Các cách xử lý sau **không tạo ra bí mật**:

- Mã hóa Base64 hoặc biến đổi một chuỗi rồi giải mã trong trình duyệt.
- Nối bí mật từ nhiều biến JavaScript.
- Giấu một giá trị trong CSS, HTML comment hoặc thuộc tính `data-*`.
- Đặt bí mật vào biến cấu hình được nhúng trong lúc build ứng dụng client.
- Chỉ ẩn nút trong giao diện để ngăn người dùng truy cập chức năng quản trị.

Nếu trình duyệt cần giá trị để giải mã hoặc sử dụng, người có quyền kiểm soát trình duyệt cũng có thể quan sát cách giá trị được tạo và sử dụng.

### Biến môi trường không tự bảo vệ dữ liệu nếu bị đưa vào bản build

Ví dụ về điều **không được làm trong mã chạy ở trình duyệt**:

~~~js
// KHÔNG đặt khóa bí mật của hệ thống vào cấu hình client
const analyticsSecret = "DEMO-SERVER-ONLY-KEY";
sendToService(analyticsSecret);
~~~

Một số hệ thống build cho phép đọc biến môi trường và **thay trực tiếp giá trị vào mã JavaScript xuất bản**. Do đó, tên biến như `SECRET_KEY` hoặc việc lưu nó trong tệp `.env` lúc phát triển không đủ để bảo vệ nếu mã client đã chứa giá trị sau build. Quyết định bảo mật dựa trên **bản HTML/JS thực tế được phân phối**, không chỉ dựa trên nơi người lập trình lưu cấu hình trước khi build.

## 5. Cấu trúc đúng: giữ bí mật ở máy chủ, trả dữ liệu cần hiển thị

Giả sử trang danh sách khóa học cần hiển thị tên và thời lượng. Máy chủ dùng khóa riêng để hỏi một hệ thống nội bộ; trình duyệt **không cần biết** khóa đó.

~~~text
Trình duyệt                   Máy chủ ứng dụng                Dịch vụ nội bộ
    │ GET /api/courses-public       │                              │
    ├──────────────────────────────►│                              │
    │                               │ Dùng khóa nội bộ phía server  │
    │                               ├─────────────────────────────►│
    │                               │◄──────── Dữ liệu khóa học ───┤
    │◄──── Chỉ tên, slug, thời lượng┤                              │
    │ Hiển thị nội dung công khai   │                              │
~~~

Ví dụ minh họa dưới đây **chạy trên máy chủ**, không đóng gói vào JavaScript phía trình duyệt:

~~~js
// Ví dụ khái niệm phía server (giả định có app và fetch)
app.get("/api/courses-public", async (req, res) => {
  try {
    // Khóa chỉ được đọc tại tiến trình server.
    const serviceKey = process.env.COURSE_SERVICE_SECRET;

    const response = await fetch("https://internal.example/courses", {
      headers: { Authorization: "Bearer " + serviceKey }
    });

    if (!response.ok) {
      return res.status(502).json({ error: "Dữ liệu tạm thời chưa sẵn sàng" });
    }

    const courses = await response.json();

    // Danh sách chỉ chứa các trường đã xác định là công khai.
    const publicCourses = courses
      .filter((course) => course.isPublished)
      .map((course) => ({
        slug: course.slug,
        title: course.title,
        durationMinutes: course.durationMinutes
      }));

    res.json(publicCourses);
  } catch {
    res.status(502).json({ error: "Không tải được khóa học" });
  }
});
~~~

`internal.example` là địa chỉ minh họa. Đoạn mã giả định server đã được cấu hình đúng, biến môi trường được bảo quản an toàn và dữ liệu đầu vào được xác thực. Trong dự án thật còn cần kiểm soát lỗi, timeout, phân quyền, cấu hình mạng, thông tin ghi log và cách quản lý khóa phù hợp.

Trình duyệt chỉ cần:

~~~html
<main>
  <h1>Khóa học hiện có</h1>
  <ul id="course-list">
    <li>Danh sách đang được tải…</li>
  </ul>
</main>
~~~

Nếu dùng JavaScript để tải danh sách, giao diện cần thông báo trạng thái đang tải và lỗi tải, đồng thời sử dụng `textContent` hoặc phương pháp tạo phần tử an toàn khi đưa dữ liệu vào DOM. Trong trường hợp nội dung quan trọng cần hiển thị ngay hoặc khi JavaScript chưa tải xong, máy chủ có thể dựng sẵn danh sách khóa học **công khai** vào HTML. Dù chọn cách nào, máy chủ vẫn phải giới hạn các trường trả về.

> **Kiểm tra then chốt:** Không gửi toàn bộ bản ghi rồi ẩn các trường nhạy cảm bằng CSS hoặc JavaScript. Hãy lọc và kiểm tra quyền **trước khi tạo phản hồi**.

### Trường hợp dữ liệu dành riêng cho một người dùng

Nếu API cung cấp lịch sử đăng ký của người đang đăng nhập, máy chủ phải xác thực phiên, xác định đúng chủ thể và kiểm tra quyền với từng đối tượng trước khi gửi dữ liệu. Ví dụ, URL `/api/users/42/orders` **không được** tự động cho phép người dùng 41 đọc đơn hàng của 42 chỉ vì họ biết hoặc sửa được số 42.

Các phép kiểm tra quyền ở phía client chỉ giúp giao diện; **máy chủ phải là nơi quyết định** dữ liệu nào có thể được tiết lộ. Với trang chứa dữ liệu riêng tư, còn phải cân nhắc chỉ thị cache thích hợp (chẳng hạn `Cache-Control: no-store` khi phù hợp), kiểm soát chia sẻ, log và thời gian tồn tại dữ liệu.

## 6. Những giá trị trông như “token” nhưng có vai trò khác nhau

Không thể xác định dữ liệu có bí mật hay không chỉ bằng tên trường.

| Giá trị | Vai trò | Cách ứng xử |
| --- | --- | --- |
| Khóa riêng để gọi dịch vụ thanh toán | Cấp quyền cho tiến trình máy chủ | Chỉ dùng phía máy chủ; không nhúng vào HTML/bundle/đáp ứng API client. |
| Mật khẩu cơ sở dữ liệu | Xác thực kết nối tới cơ sở dữ liệu | Giữ tại môi trường máy chủ, hạn chế quyền và quản lý vòng đời. |
| Access token của người dùng | Có thể cho phép truy cập API theo quyền được cấp | Không nhúng bừa vào metadata hoặc HTML công khai; quản lý bằng kiến trúc xác thực phù hợp. |
| CSRF token của một phiên/biểu mẫu | Giúp máy chủ xác nhận yêu cầu cùng ngữ cảnh, chống một số dạng CSRF | Có thể được đặt trong biểu mẫu theo thiết kế bảo vệ CSRF hợp lệ; server phải xác minh. |
| CSP nonce cho `<script>` | Cho phép script cụ thể theo Content Security Policy của phản hồi | Xuất hiện trong HTML theo cơ chế CSP; dùng nonce khó đoán, tạo mới phù hợp mỗi phản hồi và chính sách tương ứng. |
| Khóa dùng để **định danh** một ứng dụng client công khai | Nhận diện dự án hoặc tính năng, không tự cấp quyền bí mật | Có thể xuất hiện ở client **nếu** tài liệu dịch vụ xác nhận là loại công khai; vẫn cần giới hạn domain/quota/quyền ở phía dịch vụ. |
| ID khóa học công khai | Chỉ định bản ghi để hiển thị | Có thể nằm trong URL hoặc HTML; server vẫn xác minh quyền với hành động nhạy cảm. |
| ID/số hồ sơ riêng tư | Có thể nhận diện cá nhân | Chỉ gửi khi có nhu cầu hợp lệ và người nhận có quyền xem. |

Ví dụ hệ thống yêu cầu **đăng nhập** thường dùng cookie phiên với các thuộc tính `HttpOnly`, `Secure` và `SameSite` phù hợp. Cookie `HttpOnly` hạn chế JavaScript truy cập giá trị cookie, nhưng trình duyệt vẫn gửi cookie theo quy tắc và máy chủ vẫn phải kiểm tra quyền, chống CSRF và bảo vệ phiên. Đừng tự đổ giá trị cookie hoặc session token vào `<meta>` để “tiện dùng” ở client.

Một số dịch vụ phân biệt **public/publishable key** với **secret key**. Chỉ sử dụng phía client những giá trị được nhà cung cấp **chỉ rõ là có thể công khai**; không suy đoán dựa trên tên hay việc khóa “vẫn chạy được” trong mã JavaScript.

## 7. Metadata và nội dung riêng tư: các tình huống dễ bỏ sót

### 7.1. Trang tài khoản, đơn hàng và thanh toán

Ví dụ cần tránh:

~~~html
<title>Hóa đơn của Nguyễn A - số thẻ 0000-0000-0000-0000</title>
<meta name="description"
      content="Đơn hàng riêng tư và địa chỉ giao hàng đầy đủ của khách hàng.">
~~~

Ngay cả khi chính người dùng được phép xem hóa đơn, metadata quá chi tiết có thể xuất hiện trên tab, lịch sử, danh sách cửa sổ hoặc bản xem trước. Tên chung nhưng có ích có thể là:

~~~html
<title>Chi tiết đơn hàng | Cửa hàng mẫu</title>
<meta name="description"
      content="Xem thông tin và trạng thái đơn hàng trong tài khoản của bạn.">
~~~

Các số và tên trong ví dụ sai chỉ mang tính minh họa, không phải dữ liệu thật. Khi triển khai, nội dung thực tế trong `<body>` chỉ được gửi cho người dùng đã xác thực và được phép xem.

### 7.2. Nội dung chưa công bố, bản nháp và kết quả tìm kiếm riêng tư

Không đưa văn bản nháp mật, nội dung nhóm kín hoặc thông tin tài khoản của người khác vào HTML rồi chỉ dựa vào `hidden` hoặc CSS để ngăn truy cập. Trang “xem trước” cần kiểm tra quyền ngay khi **yêu cầu dữ liệu**, kể cả khi URL khó đoán. Một URL khó đoán hoặc mã trong query có thể là cơ chế chia sẻ có chủ đích, nhưng phải hiểu rõ quyền nó cấp và vòng đời của nó.

### 7.3. `noindex` và `robots.txt` không phải cơ chế phân quyền

~~~html
<meta name="robots" content="noindex">
~~~

Thẻ này có thể hướng dẫn những hệ thống tìm kiếm hỗ trợ nó không lập chỉ mục trang. Nó **không chặn người truy cập URL** và không thu hồi nội dung đã lộ. Tương tự, `robots.txt` không thay thế xác thực. Trang nhạy cảm cần kiểm tra quyền truy cập ở máy chủ, không chỉ cài đặt cho bot tìm kiếm.

### 7.4. Khả năng truy cập không đồng nghĩa với bí mật

`aria-label`, `alt`, vùng chỉ dành cho người đọc màn hình và các phần tử ẩn nhằm hỗ trợ giao diện **vẫn chứa dữ liệu trong tài liệu**. Không bao giờ đặt bí mật vào các trường này. Hãy mô tả mục đích của nút hoặc hình ảnh bằng văn bản vừa đủ, chính xác, tránh chèn mã xác minh hoặc dữ liệu cá nhân không cần thiết.

Ví dụ:

~~~html
<!-- Phù hợp: tên thao tác không tiết lộ thông tin riêng tư -->
<button type="button" aria-label="Mở thông tin tài khoản">
  <span aria-hidden="true">☰</span>
</button>
~~~

## 8. Tự kiểm tra một trang bằng DevTools

Chỉ kiểm tra website bạn sở hữu hoặc được phép kiểm thử; dùng **dữ liệu giả** khi thử nghiệm.

### Bước 1: Xem HTML nguồn

1. Mở trang và chọn **View Page Source / Xem nguồn trang**.
2. Tìm các thẻ `<title>`, `<meta>`, `<script>`, phần tử `hidden`, thuộc tính `data-*` và bình luận HTML.
3. So sánh với mục đích của trang: phần nào là dữ liệu công khai, phần nào là thông tin cá nhân, phần nào là cấu hình máy chủ?

View Page Source thường cho thấy HTML ban đầu mà trình duyệt nhận được. Nếu JavaScript thêm nội dung sau đó, phần ấy có thể không nằm trong nguồn ban đầu.

### Bước 2: Xem DOM hiện tại

Mở **DevTools → Elements / Inspector**. Tìm phần tử có `hidden`, `style="display:none"`, `data-*` hoặc `<script type="application/json">`. Một phần tử không hiển thị vẫn có thể xuất hiện trong cây DOM.

Các lệnh Console dưới đây giúp **liệt kê vị trí cần xem lại** trong chính trang thử nghiệm:

~~~js
document.title
document.querySelector('meta[name="description"]')?.content
document.querySelectorAll('[hidden], [data-secret], input[type="hidden"]').length
document.querySelectorAll('script[type="application/json"]').length
~~~

Lệnh chỉ đọc những phần tử nhất định, không kết luận trang an toàn. Bí mật có thể mang tên trường bất kỳ hoặc nằm trong phản hồi mạng chứ không có trong DOM. Tránh in hoặc sao chép giá trị bí mật thật vào Console, ảnh chụp hoặc báo cáo.

### Bước 3: Kiểm tra Network

1. Mở tab **Network**, bật ghi nhận yêu cầu và tải lại trang.
2. Chọn tài liệu chính (**Doc/Document**) để xem HTML được tải.
3. Xem những yêu cầu **Fetch/XHR**, tệp JavaScript và dữ liệu JSON mà trang nhận được.
4. Đối chiếu từng trường dữ liệu với quyền xem và nhu cầu hiển thị của người dùng.
5. Chú ý URL có tham số nhạy cảm, API trả về nhiều trường hơn giao diện dùng và các phản hồi lỗi chứa chi tiết nội bộ.

Tệp HTML mở bằng `file://` vẫn có thể kiểm tra DOM/nguồn, nhưng kiểm tra xác thực, header HTTP, caching và quyền truy cập cần môi trường máy chủ phù hợp. Trình duyệt không nhất thiết hiển thị toàn bộ cache hoặc nhật ký hệ thống; Network chỉ là một góc nhìn của việc dữ liệu được gửi đến client.

### Bước 4: Kiểm tra bản HTML/JS thực sự phát hành

Nếu dùng hệ thống render template hoặc build ứng dụng, cần kiểm tra **tệp và phản hồi đã được phát hành**, không chỉ mã nguồn phát triển. Đối chiếu tên biến môi trường, dữ liệu khởi tạo và bản phản hồi API. Việc đã đưa bí mật ra khỏi HTML nhưng còn trong JavaScript bundle hay JSON API **chưa giải quyết vấn đề**.

## 9. Thực hành: sửa một trang để không lộ dữ liệu

Giả sử bạn làm trang giới thiệu khóa học HTML. Nội dung công khai gồm tên khóa học, thời lượng và đường dẫn đăng ký. Dịch vụ nội bộ sử dụng một khóa xác thực riêng, không dành cho người học.

### Đề bài

Đoạn mã sau cố tình có **nhiều lỗi**. Các chuỗi có tiền tố `DEMO-` đều là giá trị giả:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>HTML cơ bản - Mã truy cập DEMO-PRIVATE</title>
  <meta name="description"
        content="Khóa nội bộ DEMO-SERVICE-KEY dùng để lấy danh sách bài học.">
</head>
<body>
  <main>
    <h1>Khóa học HTML cơ bản</h1>
    <p>Thời lượng: 90 phút</p>

    <!-- Khóa nội bộ DEMO-SERVICE-KEY -->
    <input type="hidden" name="serverKey" value="DEMO-SERVICE-KEY">

    <a href="/dang-ky?apiKey=DEMO-SERVICE-KEY">
      Đăng ký
    </a>
  </main>
  <script>
    const serverKey = "DEMO-SERVICE-KEY";
  </script>
</body>
</html>
~~~

**Yêu cầu:**

1. Liệt kê ít nhất **năm vị trí** đang xuất hiện dữ liệu giả đại diện cho bí mật.
2. Viết lại `<title>` và meta description để nói đúng nội dung công khai.
3. Xóa mọi vị trí đang gửi khóa nội bộ cho trình duyệt.
4. Giữ liên kết đăng ký rõ ràng, không đặt khóa riêng trong URL.
5. Giải thích nơi nào nên giữ khóa dịch vụ và ai phải kiểm tra quyền nếu người học mở trang đăng ký.
6. Nêu hai cách kiểm tra lại sau khi sửa.

Hãy thử tự giải trước khi đọc phần đối chiếu.

### Gợi ý tự đối chiếu

Có ít nhất sáu vị trí cần sửa: **title**, **meta description**, **bình luận HTML**, **input hidden**, **URL liên kết** và **biến JavaScript**.

Một phiên bản HTML hợp lý:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Khóa học HTML cơ bản | Thư viện học Web</title>
  <meta name="description"
        content="Tìm hiểu HTML cơ bản trong 90 phút: cấu trúc tài liệu và cách tổ chức nội dung ngữ nghĩa.">
</head>
<body>
  <main>
    <h1>Khóa học HTML cơ bản</h1>
    <p>Thời lượng: 90 phút</p>
    <a href="/dang-ky">Đăng ký khóa học</a>
  </main>
</body>
</html>
~~~

Máy chủ cần giữ `COURSE_SERVICE_SECRET` trong môi trường bí mật phù hợp hoặc hệ thống quản lý bí mật; không đưa giá trị đó vào template HTML hay bundle JavaScript. Khi nhận yêu cầu đăng ký, máy chủ xác thực người dùng nếu cần, kiểm tra quyền, giá và điều kiện đăng ký bằng dữ liệu đáng tin cậy rồi mới thực hiện.

Kiểm tra lại bằng **View Page Source** và **Network** để chắc chắn không còn các chuỗi bí mật trong HTML, URL hoặc phản hồi API. Kiểm tra **Elements** bổ sung để phát hiện dữ liệu được thêm vào DOM sau khi trang tải. Không chụp màn hình hoặc ghi lại khóa thật để chứng minh đã kiểm tra.

## 10. Nếu một bí mật đã bị đưa ra phía client thì xử lý thế nào?

Việc xóa chuỗi khỏi HTML trong bản phát hành mới là cần thiết nhưng **chưa đủ** nếu khóa đã từng được phát hành. Tùy phạm vi sự cố và quy trình của tổ chức, cần:

1. **Ngăn gửi tiếp** bí mật trong HTML, JavaScript, API hoặc URL.
2. **Thu hồi/đổi** khóa, token hoặc thông tin xác thực đã lộ; nếu là phiên người dùng thì đánh giá việc vô hiệu hóa phiên bị ảnh hưởng.
3. **Xác định phạm vi**: những phiên bản, URL, tệp build, cache, log hoặc phản hồi nào có thể chứa giá trị đó.
4. **Kiểm tra truy cập bất thường** bằng dữ liệu nhật ký đã được phân quyền xem, tránh phát tán thêm chính bí mật trong báo cáo.
5. **Sửa nguyên nhân gốc**: template, cấu hình build, API trả dư trường, thiếu kiểm tra quyền hoặc thói quen chèn dữ liệu vào metadata.
6. **Kiểm tra lại bản triển khai** và áp dụng quy trình ứng phó sự cố của tổ chức nếu có dữ liệu cá nhân hay quyền truy cập bị ảnh hưởng.

Đừng giả định “ít người mở trang” hay “đã xóa khỏi giao diện” có nghĩa là không ai từng nhận được dữ liệu. Bản copy có thể còn trong lịch sử phát hành, cache, nhật ký hoặc ảnh chụp.

## 11. Checklist khi viết HTML và xuất bản

- [ ] `<title>`, `<meta name="description">` và metadata chia sẻ chỉ chứa thông tin được phép công khai.
- [ ] Không có mật khẩu, khóa riêng, token quản trị hoặc dữ liệu bí mật trong `<head>`, `<body>`, bình luận, `data-*` hay script.
- [ ] Không dựa vào `hidden`, CSS, phần tử ngoài màn hình hoặc Base64 để giấu dữ liệu.
- [ ] Các trường `input[type="hidden"]` chỉ chứa giá trị có mục đích hợp lệ; máy chủ xác minh mọi đầu vào.
- [ ] URL, liên kết và đường dẫn tải tài nguyên không mang thông tin xác thực lâu dài hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] API và dữ liệu khởi tạo chỉ trả về trường mà người nhận trang được phép xem.
- [ ] Khóa bí mật thật chỉ được dùng trong xử lý máy chủ và không bị nhúng vào bản build client.
- [ ] Các endpoint nhạy cảm có xác thực, kiểm tra quyền và xử lý caching thích hợp.
- [ ] Đã kiểm tra HTML nguồn, DOM hiện tại và yêu cầu/đáp ứng Network với dữ liệu thử nghiệm.
- [ ] Có quy trình thu hồi khóa, kiểm tra phạm vi ảnh hưởng và sửa nguyên nhân nếu lỡ tiết lộ.

**Ghi nhớ:** HTML là tài liệu **được trao cho phía trình duyệt**. Trình duyệt có thể đọc nó để tạo DOM và tải tài nguyên; người đang sử dụng trình duyệt cũng có thể xem những dữ liệu đã được trao. Giữ bí mật ở máy chủ, kiểm tra quyền trước khi trả dữ liệu và chỉ gửi những gì trang thực sự cần để hoạt động đúng, dễ sử dụng và an toàn hơn khi gặp lỗi hoặc tải chậm.
