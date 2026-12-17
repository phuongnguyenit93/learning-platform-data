# Thiết kế liên kết dự phòng khi dịch vụ nhúng không tải được

Trong mô-đun **WEB_HTML**, mục tiêu của chúng ta là tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, có cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Trình duyệt phân tích HTML thành DOM rồi tải tài nguyên: CSS, JavaScript, ảnh và cả tài liệu từ dịch vụ khác. Những tài nguyên này có thể tới chậm, bị chặn hoặc không hoạt động. Trang vẫn cần giúp người dùng **đọc thông tin và hoàn thành tác vụ cốt lõi** trong các tình huống đó.

Ở chương **Nội dung nhúng**, tình huống điển hình là nhúng bản đồ, video, biểu mẫu, bài đăng mạng xã hội, báo cáo hoặc một ứng dụng khác bằng `<iframe>`. Phần tử nhúng có thể hiển thị tốt trong môi trường của tác giả nhưng không tải trên thiết bị của người dùng vì kết nối, chính sách trình duyệt, quyền truy cập hoặc dịch vụ bên ngoài. **Liên kết dự phòng** là một cách cung cấp đường truy cập khác, có thể dùng ngay cả khi khung nhúng không xuất hiện hoặc bị lỗi.

Tuy nhiên, chỉ đặt một liên kết “Mở ở trang gốc” chưa chắc đã đủ. Nếu **chính dịch vụ gốc đang ngừng hoạt động**, liên kết ấy cũng có thể thất bại. Bài học này hướng dẫn xây dựng các **tầng dự phòng**: mở tài nguyên ở môi trường khác, đọc nội dung hoặc thông tin thiết yếu ngay trên trang, và thực hiện hành động thay thế khi cần.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **nội dung nhúng**, **liên kết tới nguồn gốc** và **nội dung dự phòng độc lập**.
2. Viết `iframe` có `title` rõ nghĩa, kích thước phù hợp và liên kết dự phòng đặt **ngoài** khung.
3. Giải thích vì sao chữ đặt giữa `<iframe>` và `</iframe>` không phải giải pháp đáng tin cậy khi trang bên trong khung lỗi.
4. Thiết kế dự phòng theo nhu cầu thực tế của bản đồ, video, biểu mẫu, bài đăng mạng xã hội, PDF hoặc bảng điều khiển dữ liệu.
5. Xem xét khả năng truy cập bằng bàn phím, trình đọc màn hình, mạng chậm, CSS/JavaScript bị chặn và người dùng không muốn tải nội dung bên thứ ba.
6. Nhận diện giới hạn do `sandbox`, `allow`, `referrerpolicy`, CSP, `X-Frame-Options` và chính sách truy cập cùng nguồn.
7. Kiểm tra đường dẫn, thông báo và tình huống lỗi bằng DevTools mà không nhầm một sự kiện tải khung thành bằng chứng nội dung đã hoạt động.

## 2. Nhúng và liên kết khác nhau thế nào?

Một **liên kết** (`a[href]`) cung cấp URL để người dùng chủ động mở một tài nguyên. Một **khung nhúng** (`iframe[src]`) đưa một ngữ cảnh duyệt trang con (*nested browsing context*) vào trang hiện tại; trình duyệt phải tải và thực thi trang được nhúng theo các chính sách tương ứng.

```html
<!-- Liên kết: người dùng chủ động điều hướng. -->
<a href="https://media.example.org/watch/html-intro">
  Mở bài giảng trên website của nhà cung cấp
</a>

<!-- Nhúng: trình duyệt tạo vùng chứa tài liệu từ website khác. -->
<iframe
  src="https://media.example.org/embed/html-intro"
  title="Bài giảng giới thiệu HTML"
  width="800"
  height="450">
</iframe>
```

*Các địa chỉ `example.org` trong bài chỉ dùng để minh họa, không đại diện cho dịch vụ hoặc video có thật.*

| Khía cạnh | `a[href]` | `iframe[src]` |
| --- | --- | --- |
| Hành vi cơ bản | Người dùng kích hoạt để mở URL. | Trình duyệt có thể tải tài liệu con và hiển thị trong trang. |
| Phụ thuộc dịch vụ bên ngoài | Khi người dùng mở đích. | Có thể phát sinh tải và mã bên thứ ba trong quá trình hiển thị trang. |
| Điều hướng bằng bàn phím | Liên kết có hành vi Tab/Enter gốc. | Người dùng có thể cần đi vào và ra khỏi nội dung của khung. |
| Quyền kiểm soát nội dung | Trang hiện tại kiểm soát tên liên kết, không kiểm soát trang đích. | Trang hiện tại thường không kiểm soát DOM của trang nhúng khác origin. |
| Nếu dịch vụ gặp lỗi | Liên kết cũng có thể không mở được. | Khung có thể trắng, hiển thị lỗi, chặn hoặc tiếp tục tải. |
| Dự phòng phù hợp | Một đường khác hoặc nội dung độc lập. | Liên kết ngoài khung **và** thông tin/tác vụ thay thế. |

**Nguyên tắc thiết kế:** Dùng nhúng khi trải nghiệm ngay trong trang thực sự có ích. Nhưng **không biến nhúng thành đường duy nhất** để nhận thông tin quan trọng hoặc hoàn thành tác vụ thiết yếu.

## 3. Tại sao dịch vụ nhúng có thể không tải?

Không phải mọi khung trống đều do mã HTML sai. Cần phân biệt những nguyên nhân phổ biến:

| Nhóm nguyên nhân | Dấu hiệu hoặc ví dụ | Lựa chọn cho người dùng |
| --- | --- | --- |
| Mạng chậm hoặc ngắt kết nối | Trình phát quay tải lâu; iframe trắng. | Đọc thông tin tóm tắt/bản chữ có sẵn; mở nguồn khi kết nối ổn định. |
| Dịch vụ ngừng hoạt động | URL nguồn trả lỗi máy chủ, cả trang gốc cũng không dùng được. | Nội dung thiết yếu đặt ngay trên trang; liên hệ hoặc quy trình thay thế độc lập. |
| Website đích cấm nhúng | CSP `frame-ancestors` hoặc `X-Frame-Options` từ chối. | Liên kết mở **trang gốc** có thể vẫn hoạt động nếu chính sách chỉ cấm nhúng. |
| Chính sách của trang chứa | CSP `frame-src` chặn URL khung. | Sửa cấu hình khi được phép; vẫn giữ liên kết và thông tin dự phòng. |
| Thiếu quyền truy cập | Dịch vụ yêu cầu đăng nhập, phiên hết hạn, nội dung riêng tư. | Giải thích yêu cầu truy cập; liên kết gốc và phương án hỗ trợ hợp lệ. |
| Cookie hoặc chặn theo dõi | Đăng nhập trong iframe không hoạt động; tài nguyên bên thứ ba bị chặn. | Mở trong tab riêng; tránh buộc người dùng chấp nhận theo dõi để xem thông tin thiết yếu. |
| Trình duyệt/tiện ích chặn | Tiện ích bảo vệ quyền riêng tư chặn script hoặc domain nhúng. | Liên kết rõ nghĩa, nội dung HTML độc lập; không ép vô hiệu hóa bảo vệ. |
| URL, ID, quyền chia sẻ sai | Nhúng bài đăng bị xóa; tài liệu chưa công khai. | Kiểm tra và sửa URL/quyền; nội dung bản địa không phụ thuộc link lỗi. |
| Cấu hình iframe hạn chế quá mức | `sandbox` thiếu quyền cần thiết, `allow` không cấp khả năng. | Điều chỉnh **có kiểm soát** sau khi xác minh; không xóa mọi giới hạn một cách vội vàng. |

Tình huống quan trọng: **website từ chối được nhúng không đồng nghĩa website từ chối được mở trực tiếp**. Khi đó, liên kết tới trang gốc là một đường đi khác thực sự hữu ích. Ngược lại, khi dịch vụ gốc ngừng hoạt động, cần một **phương án độc lập với dịch vụ đó**.

## 4. Ba tầng dự phòng cần cân nhắc

Tùy mức độ quan trọng của nội dung, xây dựng các tầng theo thứ tự:

1. **Tầng A — Nhúng để tăng tiện lợi:** người dùng xem video, bản đồ hoặc form ngay trên trang khi được phép.
2. **Tầng B — Đường mở ngoài iframe:** `a[href]` tới trang gốc, bản phát riêng, tài liệu trực tiếp hoặc bản xem khác, có tên rõ ràng.
3. **Tầng C — Nội dung hay tác vụ độc lập:** mô tả, hướng dẫn từng bước, dữ kiện chính, bản chép lời, bảng dữ liệu, địa chỉ hay kênh liên hệ được viết bằng HTML của trang hiện tại.

```mermaid
flowchart TD
  A["Người dùng đến trang HTML"] --> B["Đọc tiêu đề và mô tả có sẵn"]
  B --> C{"Khung nhúng dùng được?"}
  C -->|Có| D["Xem hoặc tương tác trong iframe"]
  C -->|Không hoặc không muốn dùng| E["Mở liên kết tới trang gốc"]
  E --> F{"Trang gốc dùng được?"}
  F -->|Có| G["Tiếp tục ở trang gốc"]
  F -->|Không| H["Đọc thông tin hoặc làm tác vụ thay thế trên trang hiện tại"]
  C -->|Cần cách khác ngay| H
```

**Tầng C là phần khác biệt giữa “có liên kết dự phòng” và “vẫn dùng được khi dịch vụ lỗi”.** Không phải lúc nào cũng cần sao chép nguyên một ứng dụng lớn về trang hiện tại, nhưng phải nêu được **thông tin nào là thiết yếu** và **hành động nào người dùng vẫn có thể thực hiện**.

Ví dụ một bản đồ nhúng: tầng B là “Mở bản đồ ở website cung cấp”; tầng C là **địa chỉ bằng chữ, chỉ dẫn đường cơ bản và số liên hệ**. Nếu hệ thống bản đồ lỗi, người dùng vẫn có thể tìm địa điểm bằng cách khác.

## 5. Mẫu HTML cơ bản: iframe + liên kết luôn hiển thị

Một cách triển khai gọn:

```html
<section aria-labelledby="map-title">
  <h2 id="map-title">Vị trí lớp học</h2>
  <p>
    Địa điểm minh họa: Trung tâm A,
    số 10 Đường Ví Dụ, Thành phố Mẫu.
  </p>

  <iframe
    title="Bản đồ vị trí lớp học tại Trung tâm A"
    src="https://maps.example.org/embed/trung-tam-a"
    width="640"
    height="360"
    loading="lazy">
  </iframe>

  <p>
    Nếu bản đồ không xuất hiện,
    <a href="https://maps.example.org/place/trung-tam-a"
       target="_blank" rel="noopener noreferrer">
      mở địa điểm trên website bản đồ
    </a>.
  </p>

  <p>
    Bạn cũng có thể dùng địa chỉ bằng chữ phía trên
    hoặc <a href="/lien-he">liên hệ trung tâm</a>.
  </p>
</section>
```

Đây là các URL giả định; khi dùng thật, thay bằng địa chỉ và route đã kiểm chứng. Điều cần quan sát:

- `section` có chủ đề; `h2` giúp người dùng xác định nội dung vùng.
- `iframe[title]` cho công nghệ hỗ trợ **tên của khung**, tránh một iframe vô danh.
- `width`, `height` dự trữ vùng hiển thị ban đầu; CSS có thể điều chỉnh cho điện thoại.
- `loading="lazy"` là gợi ý trì hoãn tải khi thích hợp, không phải bảo đảm iframe luôn tải hoặc không bao giờ tải.
- Liên kết dự phòng là **phần tử `a` nằm ngoài iframe**, có `href` thật và hoạt động khi JavaScript không chạy.
- Địa chỉ và liên hệ nằm trong HTML của trang; không cần chờ nhà cung cấp bản đồ để biết nội dung cốt lõi.

Thuộc tính `target="_blank"` trong mẫu mở tab mới. Điều này **không bắt buộc** cho liên kết dự phòng; mở cùng tab cũng thường hợp lý. Nếu mở tab mới, tên liên kết hoặc văn bản gần đó nên cho người dùng biết điều đó khi có thể. `rel="noopener noreferrer"` giúp giảm trao đổi quyền cửa sổ và thông tin referrer theo mục đích của tác giả; nếu ứng dụng thật cần truyền referrer vì yêu cầu nghiệp vụ, phải quyết định có chủ đích.

### 5.1. Đặt liên kết dự phòng ở vị trí nào?

Đặt **gần iframe** và dễ nhận biết khi người dùng chỉ đọc bằng bàn phím hoặc trình đọc màn hình. Một `p` ngay sau khung phù hợp khi chỉ có một hoặc hai liên kết; với nhiều đường truy cập quan trọng, có thể tạo danh sách `ul` có nhãn rõ.

Không nên đặt liên kết trong một modal chỉ xuất hiện khi JavaScript xử lý lỗi, vì nếu script bị chặn thì **liên kết cũng không tồn tại**. Cũng không nên ẩn liên kết mặc định bằng CSS rồi hy vọng phát hiện lỗi iframe bằng script để hiện lên: cách đó tự tạo thêm điểm phụ thuộc.

## 6. Vì sao nội dung giữa `<iframe>` và `</iframe>` không đủ?

Một lỗi thường gặp:

```html
<!-- Không phải phương án dự phòng tin cậy khi dịch vụ lỗi. -->
<iframe
  src="https://video.example.org/embed/bai-1"
  title="Bài giảng HTML">
  Không xem được? <a href="/tai-lieu/bai-1">Đọc bài giảng</a>.
</iframe>
```

Trong các trình duyệt hiện đại có hỗ trợ iframe, **nội dung con của iframe trong tài liệu chứa thường không được hiển thị như một thông báo khi URL bên trong tải lỗi hoặc bị chặn**. Khung có thể còn xuất hiện với lỗi mạng, nội dung rỗng hoặc thông báo từ chính trình duyệt/dịch vụ. Do đó không được coi đoạn chữ nằm giữa thẻ mở/đóng là đường dự phòng đảm bảo.

Mẫu nên dùng:

```html
<iframe
  src="https://video.example.org/embed/bai-1"
  title="Bài giảng HTML"
  width="800" height="450">
</iframe>

<p>
  <a href="https://video.example.org/watch/bai-1">
    Mở bài giảng trên website phát video
  </a>
  hoặc
  <a href="/tai-lieu/bai-1">đọc bài giảng dạng chữ</a>.
</p>
```

Ở mẫu đúng, **hai liên kết là anh em của iframe trong DOM**, nên người dùng vẫn thấy và kích hoạt được dù khung không tải. Tuy nhiên, nếu cả `video.example.org` ngừng hoạt động thì liên kết sang website video cũng lỗi; bản chữ `/tai-lieu/bai-1` là lối đi độc lập *nếu máy chủ hiện tại còn hoạt động*.

**Phân biệt với `<object>`:** phần tử `object` có mô hình nội dung dự phòng riêng có thể được dùng khi đối tượng không được trình bày, nhưng vẫn phải thử tương thích và hành vi lỗi. Không suy từ quy tắc của `object` sang `iframe`. Còn `embed` là phần tử rỗng (*void element*), không chứa fallback HTML trực tiếp.

## 7. Dự phòng cho từng loại nội dung nhúng

### 7.1. Bản đồ — luôn có địa chỉ dạng chữ

Người dùng có thể cần vị trí mà không tải được bản đồ tương tác. Thông tin nên có ngay trong HTML:

```html
<section aria-labelledby="location-heading">
  <h2 id="location-heading">Địa điểm tổ chức</h2>
  <p>
    Trung tâm A, số 10 Đường Ví Dụ,
    Thành phố Mẫu (địa chỉ minh họa).
  </p>
  <p>
    Lối vào ở phía đường chính.
    Nếu cần xác nhận đường đi, hãy
    <a href="/lien-he">liên hệ ban tổ chức</a>.
  </p>

  <iframe
    src="https://maps.example.org/embed/trung-tam-a"
    title="Bản đồ chỉ vị trí Trung tâm A"
    width="640" height="360" loading="lazy">
  </iframe>

  <p>
    <a href="https://maps.example.org/place/trung-tam-a">
      Mở bản đồ riêng
    </a>.
  </p>
</section>
```

Một bản đồ phụ trợ không nên giữ độc quyền địa chỉ. Đừng chỉ ghi “Đến địa điểm như trên bản đồ” vì người không thấy khung sẽ không biết đi đâu.

### 7.2. Video — mở bản gốc, đồng thời có transcript hoặc hướng dẫn

```html
<section aria-labelledby="video-heading">
  <h2 id="video-heading">Hướng dẫn tìm đơn hàng</h2>

  <iframe
    src="https://video.example.org/embed/tra-cuu"
    title="Video hướng dẫn tra cứu đơn hàng"
    width="800" height="450"
    loading="lazy"
    allow="fullscreen"
    allowfullscreen>
  </iframe>

  <p>
    <a href="https://video.example.org/watch/tra-cuu">
      Mở video ở trang gốc
    </a>
    hoặc
    <a href="/huong-dan/tra-cuu">đọc hướng dẫn dạng chữ</a>.
  </p>

  <h3>Thao tác chính</h3>
  <ol>
    <li>Mở <a href="/don-hang">Danh sách đơn hàng</a>.</li>
    <li>Nhập mã đơn vào ô tìm kiếm.</li>
    <li>Chọn nút Tra cứu và xem trạng thái.</li>
  </ol>
</section>
```

Các bước HTML vẫn có ích khi dịch vụ video bị chặn. Nếu video chứa thông tin khác như mã lệnh, thao tác thị giác hoặc cảnh báo, bản chữ phải bao gồm **đủ nội dung cần thiết**, không chỉ ba dòng tóm tắt rồi gọi là transcript hoàn chỉnh.

### 7.3. Biểu mẫu bên thứ ba — đừng khiến người dùng mất cơ hội gửi yêu cầu

Một biểu mẫu khảo sát hoặc đăng ký được nhúng có thể không hoạt động khi người dùng chặn cookie bên thứ ba hoặc khi chính sách khung của nhà cung cấp thay đổi.

```html
<section aria-labelledby="registration-heading">
  <h2 id="registration-heading">Đăng ký nhận thông tin</h2>
  <p>Bạn sẽ được yêu cầu nhập email và chọn chủ đề quan tâm.</p>

  <iframe
    src="https://forms.example.org/embed/khoa-hoc"
    title="Biểu mẫu đăng ký thông tin khóa học"
    width="640" height="520"
    loading="lazy">
  </iframe>

  <p>
    Nếu biểu mẫu trong trang không sử dụng được,
    <a href="https://forms.example.org/f/khoa-hoc">
      mở biểu mẫu ở trang riêng
    </a>.
  </p>
  <p>
    Nếu dịch vụ biểu mẫu tạm ngừng,
    xem <a href="/lien-he">các kênh liên hệ khác</a>.
  </p>
</section>
```

Không tự tuyên bố người dùng đã đăng ký chỉ vì iframe tải xong hoặc vừa đóng. Trang chứa thường **không biết form bên thứ ba đã gửi thành công** nếu không có cơ chế xác nhận chính thức, ví dụ một thông điệp hoặc callback từ nhà cung cấp được thiết kế rõ ràng.

Nếu đăng ký là chức năng **bắt buộc**, cân nhắc một form HTML trực tiếp tới backend của chính ứng dụng hoặc một quy trình hỗ trợ độc lập đã được xây dựng và bảo vệ. Khi thu thập dữ liệu cá nhân, phải giải thích rõ nơi xử lý, tính hợp lệ của đồng ý và cách bảo vệ dữ liệu; không tạo đường gửi email chứa thông tin nhạy cảm mà không đánh giá rủi ro.

### 7.4. Bài đăng mạng xã hội — liên kết nguồn và ngữ cảnh riêng

Một widget mạng xã hội có thể bị tiện ích chống theo dõi chặn hoàn toàn. Đường thay thế tốt gồm URL bài đăng và **ngữ cảnh không phụ thuộc widget**:

```html
<section aria-labelledby="announcement-heading">
  <h2 id="announcement-heading">Thông báo từ ban tổ chức</h2>
  <p>
    Sự kiện được chuyển sang hình thức trực tuyến.
    Thời gian bắt đầu không thay đổi.
  </p>

  <iframe
    src="https://social.example.org/embed/post-123"
    title="Bài đăng thông báo của ban tổ chức"
    width="600" height="430"
    loading="lazy">
  </iframe>

  <p>
    <a href="https://social.example.org/posts/123">
      Xem bài đăng trên nền tảng gốc
    </a>.
  </p>
</section>
```

Phần tóm tắt phải **đúng với thông báo** và cập nhật khi thông báo thay đổi. Nếu nội dung được phép trích dẫn/tái xuất bản, chỉ đưa dữ liệu cần thiết và tuân thủ quy định sử dụng nguồn. Không coi widget xã hội là nguồn đáng tin duy nhất cho hướng dẫn khẩn cấp hoặc nghĩa vụ quan trọng.

### 7.5. PDF hoặc tài liệu nhúng — có liên kết mở/tải và HTML tóm tắt

```html
<section aria-labelledby="policy-heading">
  <h2 id="policy-heading">Quy định tham gia</h2>
  <p>
    Người tham gia cần đăng ký trước hạn và mang giấy tờ
    được nêu trong mục chuẩn bị.
  </p>

  <iframe
    src="/documents/quy-dinh.pdf"
    title="Tài liệu PDF: Quy định tham gia"
    width="800" height="540">
  </iframe>

  <p>
    <a href="/documents/quy-dinh.pdf">Mở bản PDF riêng</a>
    hoặc
    <a href="/quy-dinh">đọc quy định ở định dạng HTML</a>.
  </p>
</section>
```

Trình duyệt có thể không có trình xem PDF nội bộ, hoặc trình xem có giới hạn trợ năng. Liên kết riêng cho phép mở bằng công cụ khác nhưng **không tự đảm bảo** PDF dễ tiếp cận. Một bản HTML có tiêu đề, danh sách và bảng đúng ngữ nghĩa có thể là đường đọc thay thế thuận tiện khi nội dung pháp lý hoặc hướng dẫn cần được hiểu đầy đủ.

### 7.6. Dashboard hoặc biểu đồ bên thứ ba — đưa dữ kiện chính ra khỏi khung

```html
<section aria-labelledby="stats-heading">
  <h2 id="stats-heading">Tổng quan kết quả khảo sát</h2>
  <p>Ví dụ minh họa: 120 người tham gia khảo sát.</p>
  <table>
    <caption>Kết quả tóm tắt minh họa</caption>
    <thead>
      <tr><th scope="col">Lựa chọn</th><th scope="col">Số người</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">Thích học trực tuyến</th><td>75</td></tr>
      <tr><th scope="row">Thích học trực tiếp</th><td>45</td></tr>
    </tbody>
  </table>

  <iframe
    src="https://reports.example.org/embed/survey-2026"
    title="Bảng điều khiển kết quả khảo sát"
    width="800" height="500"
    loading="lazy">
  </iframe>

  <p>
    <a href="https://reports.example.org/survey-2026">
      Mở bảng điều khiển trên website báo cáo
    </a>.
  </p>
</section>
```

Bảng dữ kiện trên trang cần **được đồng bộ** với nguồn dữ liệu thực tế. Nếu dashboard cập nhật theo giờ nhưng bảng tóm tắt được cập nhật theo ngày, nên nói rõ thời điểm dữ liệu để tránh hiểu nhầm. Khi phân tích dữ liệu quan trọng, bảng HTML hoặc bản tải xuống có cấu trúc có thể đáng tin cậy hơn việc chỉ xem biểu đồ trong iframe.

## 8. Đặt tên iframe và liên kết để người dùng định hướng

`iframe` có thể tạo ra một điểm chuyển ngữ cảnh khi người dùng di chuyển bằng công nghệ hỗ trợ. Thuộc tính `title` giúp xác định **iframe chứa gì**:

```html
<iframe
  title="Video giới thiệu sản phẩm"
  src="https://video.example.org/embed/product-1"
  width="800" height="450">
</iframe>
```

Không nên đặt tất cả khung là `title="Nội dung nhúng"` hoặc `title="iframe"`. Nếu có nhiều khung, tên mỗi khung phải **phân biệt được**:

- “Video: Giới thiệu bài học”
- “Bản đồ: Địa điểm lớp học”
- “Biểu mẫu: Đăng ký sự kiện”
- “Báo cáo: Kết quả khảo sát tháng 12”

`title` dùng đặt tên khung, **không thay** heading, mô tả nội dung hoặc liên kết thay thế. Bên cạnh đó, nhãn liên kết phải truyền đạt đích cụ thể:

```html
<!-- Mơ hồ nếu có nhiều liên kết giống nhau. -->
<a href="https://reports.example.org/survey-2026">Xem thêm</a>

<!-- Rõ mục đích và điểm đến hơn. -->
<a href="https://reports.example.org/survey-2026">
  Mở báo cáo khảo sát đầy đủ trên website cung cấp
</a>
```

Nếu link mở tab mới, có thể bổ sung thông tin “mở trong tab mới” vào nhãn hoặc văn bản gần đó khi cách mở bất ngờ ảnh hưởng người dùng. Đừng bắt buộc mở tab mới cho mọi link: người dùng có thể muốn tự quyết định bằng hành vi trình duyệt.

### 8.1. Đường dự phòng phải thật sự focus và kích hoạt được

```html
<!-- Không nên: không có liên kết thật khi JavaScript lỗi. -->
<span class="external-link" onclick="openMap()">Mở bản đồ</span>

<!-- Nên: href là URL có thể điều hướng bằng Tab và Enter. -->
<a href="https://maps.example.org/place/trung-tam-a">Mở bản đồ riêng</a>
```

CSS có thể làm liên kết trông như nút. Tuy vậy, **điều hướng** vẫn nên dùng `a[href]`, còn **hành động tại chỗ** như mở/đóng vùng thông tin nên dùng `button`. Không tạo `div tabindex="0"` rồi cho rằng nó đã có hành vi nút hoàn chỉnh.

## 9. Bố cục khi iframe chậm, trắng hoặc có tỷ lệ khung hình khác

Một khung có thể mất thời gian tải; nếu không dự trữ không gian, nội dung bên dưới có thể bị xô lệch. Khai báo kích thước HTML và CSS thích ứng giúp trải nghiệm ổn định:

```html
<div class="embed-frame">
  <iframe
    src="https://video.example.org/embed/bai-1"
    title="Video bài học HTML"
    width="800" height="450"
    loading="lazy"
    allow="fullscreen">
  </iframe>
</div>

<p>
  <a href="/tai-lieu/bai-1">Đọc bài học dạng chữ</a>.
</p>
```

```css
.embed-frame {
  width: 100%;
  max-width: 800px;
  aspect-ratio: 16 / 9;
}

.embed-frame iframe {
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}
```

- `aspect-ratio` giữ vùng chứa có tỷ lệ cố định, trong ví dụ là 16:9.
- `max-width` tránh một khung video quá rộng; `width: 100%` giúp thu nhỏ theo vùng chứa.
- `border: 0` thay đổi **giao diện**, không bỏ cơ chế tải hay chính sách bảo mật.
- Nếu là **form dài** hoặc bản đồ cần tương tác, khung 16:9 có thể quá thấp; phải thiết kế chiều cao phù hợp với nội dung và kiểm tra trên thiết bị thực.
- Một iframe trắng có thể là do lỗi tải hoặc do nội dung chưa được phép chạy; vùng dự trữ chỉ giúp bố cục ổn định, không sửa được dịch vụ.

**Không thay liên kết dự phòng bằng một spinner vô thời hạn.** Spinner có thể là tín hiệu tăng cường nhưng nếu dịch vụ không bao giờ trả kết quả, người dùng cần một đường khác **luôn hiện** hoặc có thể nhận biết được.

## 10. Quyền riêng tư: không phải ai cũng muốn tải bên thứ ba

Ngay khi người dùng mở trang có iframe, trình duyệt có thể gửi request đến domain bên thứ ba. Request có thể mang địa chỉ IP, thông tin trình duyệt và các dữ liệu khác theo cơ chế HTTP/trình duyệt; dịch vụ có thể dùng cookie hoặc kỹ thuật theo dõi tùy chính sách và cài đặt. Với trang dành cho nhiều đối tượng, đây là vấn đề thiết kế chứ không chỉ là lỗi tải.

Một lựa chọn **ít phụ thuộc hơn** là đưa thông tin thiết yếu và liên kết ra trước, chỉ nhúng dịch vụ khi có lý do rõ:

```html
<section aria-labelledby="map-simple-title">
  <h2 id="map-simple-title">Đường đến địa điểm</h2>
  <p>Trung tâm A, số 10 Đường Ví Dụ, Thành phố Mẫu.</p>
  <p>
    <a href="https://maps.example.org/place/trung-tam-a">
      Mở bản đồ trên website cung cấp
    </a>
  </p>
  <p>Trong ví dụ này trang không tải iframe mặc định.</p>
</section>
```

Khi thật sự cần một **nút đồng ý để tải nhúng**, ứng dụng có thể dùng một cơ chế server-side hoặc JavaScript để **chỉ tạo iframe sau khi người dùng chấp thuận**. Nhưng vẫn phải giữ địa chỉ và liên kết HTML bình thường hoạt động khi script không tải.

**Cảnh báo:** Chỉ bọc `iframe` trong `details` đang đóng **không bảo đảm** trình duyệt sẽ không yêu cầu tài nguyên bên thứ ba. `details` điều khiển hiển thị nội dung, không phải cơ chế đồng ý quyền riêng tư hay bảo đảm trì hoãn network. `loading="lazy"` cũng chỉ là gợi ý về thời điểm tải, không thay thế hệ thống đồng ý khi có yêu cầu pháp lý hoặc sản phẩm.

## 11. Bảo mật nhúng: tách quyền của trang chứa và trang được nhúng

Nhúng nội dung ngoài website làm xuất hiện các giới hạn bảo mật và chính sách trình duyệt. **Liên kết dự phòng không phải cách vượt qua một chính sách chặn**; nó chỉ cung cấp phương án phù hợp và minh bạch.

### 11.1. Same-origin policy

Giả sử trang chứa ở `https://hoc.example.vn` còn iframe ở `https://video.example.org`. JavaScript của trang chứa thường **không được đọc trực tiếp DOM hoặc trạng thái nội bộ** của iframe khác origin do *same-origin policy*. Không nên cố thao tác:

```js
// Không phải cách kiểm tra nội dung trong iframe khác origin.
const frame = document.querySelector("#video-frame");

// Truy cập tài liệu con dưới đây thường bị hạn chế:
// frame.contentWindow.document.body.textContent
```

Nếu bên thứ ba có API hợp tác, có thể trao đổi thông điệp bằng `postMessage` và **xác minh origin, dữ liệu và nguồn gửi** trước khi xử lý. Không dùng `postMessage("*")` vô điều kiện để gửi dữ liệu nhạy cảm và không tin nội dung nhận được chỉ vì nó đến từ một iframe.

### 11.2. `sandbox` — hạn chế quyền, không xóa bừa

`sandbox` trên `iframe` áp dụng những giới hạn nhất định cho tài liệu con; các token như `allow-scripts` hoặc `allow-forms` cho phép bỏ bớt một số giới hạn cụ thể.

```html
<iframe
  src="https://reports.example.org/embed/public-summary"
  title="Báo cáo tổng hợp công khai"
  sandbox="allow-scripts"
  width="800" height="500">
</iframe>
```

Ví dụ này **chỉ là cú pháp minh họa**, chưa chắc widget báo cáo thực tế chạy được dưới sandbox như vậy. Với iframe cần form, mở cửa sổ, tải tệp hoặc đăng nhập, chính sách sandbox có thể làm chức năng thất bại. Cần đọc tài liệu của nguồn nhúng và cấp **quyền tối thiểu cần thiết** sau khi thử. Đặc biệt, kết hợp `allow-scripts` và `allow-same-origin` cho nội dung không tin cậy **cùng origin với trang chứa** có thể làm suy yếu mạnh hiệu quả cách ly sandbox.

Không thêm mọi token `allow-*` cho đến khi nội dung “chạy được”. Khi không thể tạo một cấu hình nhúng an toàn, **bỏ nhúng và dùng liên kết gốc** có thể là lựa chọn tốt hơn.

### 11.3. `allow` là chính sách khả năng của iframe

Một số nội dung như trình phát video muốn dùng chế độ toàn màn hình hoặc các tính năng khác. `allow` có thể quy định những khả năng được phép cho iframe:

```html
<iframe
  src="https://video.example.org/embed/bai-1"
  title="Video hướng dẫn"
  width="800" height="450"
  allow="fullscreen"
  allowfullscreen>
</iframe>
```

`allow="fullscreen"` và `allowfullscreen` ở đây minh họa cấp quyền toàn màn hình; việc có thể sử dụng còn tùy trình duyệt, website nhúng và các chính sách khác. **Cấp quyền không đồng nghĩa khắc phục mạng, codec, cookie hoặc lỗi server.**

### 11.4. CSP `frame-src`, `frame-ancestors` và `X-Frame-Options`

Có hai phía cần phân biệt:

| Chính sách | Bên quy định | Tác động thường gặp |
| --- | --- | --- |
| CSP `frame-src` | **Trang chứa** | Giới hạn những URL iframe mà trang này được tải. |
| CSP `frame-ancestors` | **Trang được nhúng** | Quy định những trang cha nào được phép nhúng nó. |
| Header `X-Frame-Options` | **Trang được nhúng** | Cơ chế cũ để cấm hoặc giới hạn việc hiển thị trong frame. |

Nếu bên cung cấp nội dung trả header từ chối nhúng, tác giả trang chứa **không thể hợp lệ hóa bằng cách thêm thuộc tính `allow` hoặc sửa CSS**. Đừng đề xuất xóa/chỉnh header của website bên thứ ba khi bạn không kiểm soát nó; thay vào đó, dùng liên kết mở trang gốc và phương án độc lập.

Một trang HTTPS cũng có thể chặn iframe HTTP do vấn đề *mixed content* hoặc quy định trình duyệt. Hãy dùng địa chỉ HTTPS tin cậy khi có thể, nhưng không thêm `https://` vào một URL không hỗ trợ HTTPS rồi kỳ vọng nó tự hoạt động.

### 11.5. `referrerpolicy` và chia sẻ thông tin đường dẫn

`referrerpolicy` cho phép trang chứa điều chỉnh thông tin referrer gửi khi tải iframe:

```html
<iframe
  src="https://video.example.org/embed/bai-1"
  title="Bài học HTML"
  width="800" height="450"
  referrerpolicy="no-referrer">
</iframe>
```

Với `no-referrer`, yêu cầu tải iframe không gửi thông tin `Referer`. Một số nhà cung cấp có thể yêu cầu referrer hợp lệ để chống sử dụng trái phép hoặc kiểm tra domain, do đó chính sách cần được chọn **có chủ đích và kiểm thử**. Không coi `referrerpolicy` là biện pháp ngăn mọi dạng dữ liệu người dùng được truyền sang dịch vụ ngoài.

## 12. Không dựa duy nhất vào `iframe.onload` để phát hiện lỗi

Một cách tiếp cận có vẻ tiện:

```js
const frame = document.querySelector("#external-frame");

frame.addEventListener("load", () => {
  console.log("iframe đã phát sự kiện load");
});
```

Sự kiện `load` của iframe **không bảo đảm** ứng dụng bên trong đã hoạt động hoặc người dùng nhìn thấy nội dung mong muốn. Trong trình duyệt, `iframe.onload` có thể xảy ra ngay cả khi trang được nhúng không tải thành công theo cách mà tác giả mong muốn; `error` trên iframe cũng **không phải tín hiệu tin cậy** cho mọi lỗi network/chặn chính sách.

Vì vậy:

- Không ẩn liên kết dự phòng ngay khi nhận `load`.
- Không xem `load` là xác nhận rằng biểu mẫu bên thứ ba đã gửi thành công, video phát được hoặc dashboard đã hiển thị dữ liệu.
- Không dùng thao tác đọc DOM của iframe khác origin để “tự kiểm tra” trạng thái.
- Nếu có API chính thức từ nhà cung cấp, dùng sự kiện **sẵn sàng** hoặc **hoàn tất** do chính họ định nghĩa, đồng thời kiểm tra origin và nội dung thông điệp.
- Nếu không có API tin cậy, hãy để liên kết dự phòng **luôn hiển thị**, tránh hứa rằng có thể phát hiện mọi lỗi tự động.

### Ví dụ thông báo tiến trình nhưng không che liên kết

```html
<section aria-labelledby="report-title">
  <h2 id="report-title">Báo cáo trực tuyến</h2>
  <p id="report-hint">
    Nếu bảng nhúng trống hoặc tải lâu, hãy dùng một liên kết dưới đây.
  </p>

  <iframe
    id="external-frame"
    src="https://reports.example.org/embed/overview"
    title="Bảng tổng quan dữ liệu"
    width="800" height="500"
    aria-describedby="report-hint">
  </iframe>

  <p>
    <a href="https://reports.example.org/overview">
      Mở báo cáo trên website cung cấp
    </a>
    hoặc
    <a href="/bao-cao/tom-tat">đọc tóm tắt kết quả bằng chữ</a>.
  </p>
</section>
```

`aria-describedby` tham chiếu đoạn hướng dẫn bằng `id` trong tài liệu chứa, để một số công nghệ hỗ trợ có thể kết hợp thông tin mô tả với tên của iframe. Tên `title` vẫn cần rõ ràng. Mẫu không yêu cầu script; cả hai đường dự phòng hiện sẵn dù iframe không tải.

## 13. Ví dụ hoàn chỉnh: trang thông tin sự kiện có bản đồ nhúng

Giả định người dùng cần xem một trang giới thiệu buổi học thực hành. Bản đồ là tiện ích thêm; thông tin cốt lõi gồm tên sự kiện, giờ, địa chỉ, liên hệ và đường đăng ký. Các URL/tên địa điểm dưới đây là **dữ liệu minh họa**, phải thay bằng dữ liệu thật trước khi phát hành.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thông tin buổi học HTML</title>
    <style>
      body {
        margin: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }

      .map-shell {
        width: 100%;
        max-width: 680px;
        aspect-ratio: 16 / 9;
      }

      .map-shell iframe {
        display: block;
        width: 100%;
        height: 100%;
        border: 0;
      }

      a:focus-visible {
        outline: 3px solid #1757a6;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/su-kien">Các sự kiện</a>
        <a href="/tro-giup">Trợ giúp</a>
      </nav>
    </header>

    <main id="noi-dung" tabindex="-1">
      <h1>Buổi thực hành HTML ngữ nghĩa</h1>

      <p>
        Thời gian:
        <time datetime="2026-12-20T09:00:00+07:00">
          09:00 ngày 20/12/2026 (UTC+07:00)
        </time>.
      </p>

      <section aria-labelledby="place-title">
        <h2 id="place-title">Địa điểm</h2>

        <p>
          Trung tâm A, số 10 Đường Ví Dụ,
          Thành phố Mẫu (địa chỉ minh họa).
        </p>

        <p id="map-instruction">
          Bản đồ dưới đây dùng dịch vụ bên ngoài.
          Nếu không hiển thị hoặc bạn không muốn dùng bản đồ nhúng,
          hãy mở liên kết riêng hoặc dùng địa chỉ dạng chữ.
        </p>

        <div class="map-shell">
          <iframe
            title="Bản đồ địa điểm Buổi thực hành HTML tại Trung tâm A"
            src="https://maps.example.org/embed/trung-tam-a"
            width="680" height="383"
            loading="lazy"
            referrerpolicy="no-referrer"
            aria-describedby="map-instruction">
          </iframe>
        </div>

        <p>
          <a href="https://maps.example.org/place/trung-tam-a">
            Mở địa điểm trên website bản đồ
          </a>.
        </p>

        <p>
          Nếu cần chỉ đường thêm, xem
          <a href="/lien-he">thông tin liên hệ ban tổ chức</a>.
        </p>
      </section>

      <section aria-labelledby="register-title">
        <h2 id="register-title">Đăng ký tham gia</h2>
        <p>
          Bạn có thể mở
          <a href="/dang-ky">trang đăng ký trên website này</a>.
        </p>
      </section>
    </main>

    <footer>
      <p><a href="/chinh-sach">Điều khoản tham gia</a></p>
    </footer>
  </body>
</html>
```

### 13.1. Vì sao mẫu này bền vững hơn một iframe đơn độc?

1. **Tên sự kiện, thời gian và địa chỉ** là nội dung HTML thực, xuất hiện trước khi iframe tải.
2. `time[datetime]` biểu diễn thời điểm có độ lệch UTC để người đọc biết rõ múi giờ; không phụ thuộc dịch vụ bản đồ.
3. `iframe[title]` có tên phân biệt; `aria-describedby` kết nối với đoạn hướng dẫn có thật.
4. `loading="lazy"` có thể tiết kiệm tài nguyên khi iframe chưa ở gần viewport, nhưng **không phải cơ chế phát hiện lỗi**.
5. Liên kết bản đồ là `a[href]` bình thường, có thể dùng bằng Tab/Enter; không được tạo sau một callback JavaScript.
6. Nếu cả bản đồ nhúng và liên kết bản đồ cùng lỗi, địa chỉ và kênh liên hệ vẫn có.
7. Form đăng ký là một trang nội bộ riêng; tác giả không buộc người dùng phải sử dụng một iframe bên thứ ba để đăng ký.
8. CSS chỉ thay bố cục và chỉ báo focus; khi CSS không tải, địa chỉ, heading, link và cấu trúc chính vẫn tồn tại.

### 13.2. Còn điều gì phải được làm ngoài HTML?

Mẫu HTML **không tự tạo** tài nguyên bản đồ, route `/dang-ky` hay `/lien-he`. Người phát triển phải triển khai và kiểm tra URL thật, cập nhật địa chỉ thực, xác nhận quyền truy cập của dịch vụ bản đồ và thực hiện kiểm thử trên trình duyệt. Nếu dùng một dịch vụ yêu cầu API key, token hoặc quy định xuất bản đặc biệt, phải tuân thủ hướng dẫn của nhà cung cấp; không đặt khóa bí mật trong URL HTML.

## 14. Quy trình kiểm tra khi nhúng bị lỗi

### Bước 1 — Xác nhận HTML cơ bản

Mở DevTools → **Elements**. Kiểm tra:

- Iframe có `src` hợp lệ, `title` mô tả được nội dung, `width`/`height` hoặc CSS kích thước rõ ràng.
- Liên kết thay thế có `href` thật, ở **ngoài iframe** và có nhãn phản ánh tài nguyên.
- Nội dung thiết yếu (heading, mô tả, địa chỉ, bước thao tác) có trong DOM của trang chứa, không chỉ nằm bên trong iframe.
- Không có phần tử dùng `display: none` hay `aria-hidden="true"` làm ẩn mất liên kết duy nhất.

### Bước 2 — Xem request và chính sách trong Network/Console

1. Mở **Network** và xem request tới URL iframe, tình trạng DNS, mã HTTP, redirect, thời gian tải.
2. Mở **Console** để tìm thông báo liên quan `frame-src`, `frame-ancestors`, `X-Frame-Options`, sandbox, mixed content hoặc cookie.
3. Xem URL đã phân giải, vì đường dẫn tương đối phụ thuộc URL cơ sở và `<base>` nếu có.
4. Khi khung bị chặn bởi chính sách, **không coi tắt bảo mật trình duyệt là cách sửa chính thức**. Sửa cấu hình được phép hoặc dùng liên kết/dự phòng.

### Bước 3 — Thử trang gốc

Mở liên kết ngoài khung bằng cách người dùng sẽ thực hiện:

- Nếu trang gốc hoạt động nhưng iframe bị cấm nhúng, liên kết gốc là phương án hữu ích.
- Nếu trang gốc cũng lỗi, đánh giá lại nội dung hoặc tác vụ **độc lập** trên website của bạn.
- Nếu trang gốc yêu cầu đăng nhập, giải thích rõ điều kiện quyền truy cập; không tự tìm cách vượt đăng nhập.

### Bước 4 — Thử mạng chậm và chặn nội dung bên thứ ba

Giảm tốc độ mạng bằng DevTools, chặn request tới domain nhúng trong môi trường thử hoặc dùng trình duyệt/tiện ích bảo vệ quyền riêng tư. Xác nhận người dùng vẫn thấy văn bản, liên kết và hướng dẫn **không phụ thuộc việc khung hoàn tất tải**.

Không cần đưa trải nghiệm của người dùng vào trạng thái đợi không kết thúc; nếu có spinner, nó không được che liên kết và nội dung dự phòng.

### Bước 5 — Thử bàn phím và công nghệ hỗ trợ

Dùng Tab/Shift+Tab để đến những liên kết và nội dung tương tác. Với `iframe`, kiểm tra cách người dùng vào và rời vùng khung; nội dung phức tạp bên thứ ba có thể có thứ tự focus riêng. Với trình đọc màn hình nếu có, kiểm tra tên iframe, thứ tự heading và mô tả liên kết. Không dựa vào mắt nhìn khung để suy ra nó dùng được bằng bàn phím.

### Bước 6 — Tắt JavaScript và CSS

Tắt script, sau đó tải lại:

- Liên kết dự phòng vẫn phải hiện và có thể mở.
- Địa chỉ, tiêu đề, mô tả và những bước thiết yếu vẫn đọc được.
- Nếu khung bên thứ ba cần JavaScript để hiện nội dung, nó có thể không hoạt động; đây chính là lý do cần phương án HTML độc lập.

Tắt CSS: các thành phần có thể xếp dọc hoặc nhìn đơn giản hơn, nhưng người dùng vẫn phải nhận ra nội dung quan trọng và các đường liên kết.

### Bước 7 — Kiểm tra trên thiết bị thật và quyền truy cập

Thử viewport hẹp, phóng to chữ, trình duyệt khác và trạng thái người dùng đã/không đăng nhập vào dịch vụ nhúng. Kiểm tra iframe không tràn ngang, không che nút, không tạo bẫy focus và liên kết ngoài khung đủ dễ chạm.

## 15. Danh sách lỗi thường gặp

| Lỗi hoặc ngộ nhận | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng `iframe` và không có liên kết riêng | Người dùng không có đường đi nếu khung trắng/lỗi. | Luôn cung cấp `a[href]` độc lập khi nội dung có ích. |
| Đặt link dự phòng giữa `<iframe>` và `</iframe>` | Trình duyệt hiện đại thường không hiển thị link khi trang trong khung lỗi. | Đặt link **sau hoặc trước** iframe trong trang chứa. |
| Chỉ link tới cùng dịch vụ đang ngừng hoạt động | Dịch vụ lỗi toàn bộ thì hai đường đều lỗi. | Đưa thông tin/tác vụ quan trọng vào HTML riêng. |
| Dùng `iframe.onload` làm bằng chứng thành công | `load` không khẳng định dịch vụ bên trong đã làm việc. | Không ẩn fallback theo `load`; dùng API chính thức nếu có. |
| Iframe thiếu `title` hoặc mọi title giống nhau | Khó phân biệt khung với công nghệ hỗ trợ. | Đặt tên ngắn, cụ thể và phân biệt được. |
| Link chỉ ghi “Bấm vào đây” | Người dùng không rõ đích khi điều hướng theo danh sách liên kết. | Ghi “Mở bản đồ”, “Đọc hướng dẫn” kèm ngữ cảnh. |
| Mặc định ép mở mọi link trong tab mới | Có thể làm thay đổi ngữ cảnh ngoài dự kiến. | Chỉ dùng khi có lý do; thông báo cho người dùng. |
| Phụ thuộc `onclick` để tạo link | Khi JS lỗi, link không thể sử dụng. | Dùng `a href` trong HTML ban đầu. |
| Dùng `details` như công cụ chặn request iframe | Nội dung ẩn không đồng nghĩa tài nguyên chưa tải. | Nếu cần chấp thuận trước tải, chỉ tạo iframe sau hành động được cho phép. |
| Xóa mọi thuộc tính sandbox để widget hoạt động | Tăng quyền cho nội dung không tin cậy. | Cấp quyền tối thiểu sau khi kiểm tra. |
| Muốn trang chứa đọc DOM iframe khác origin | Vi phạm same-origin policy. | Dùng API `postMessage` có kiểm chứng khi nhà cung cấp hỗ trợ. |
| Cố sửa `X-Frame-Options` của website khác bằng HTML | Quyền quyết định thuộc trang được nhúng. | Mở trang gốc, dùng nguồn được phép hoặc không nhúng. |
| Để URL chứa token đăng nhập bí mật trong HTML | Có thể lộ thông tin trong mã nguồn, lịch sử, log và bên thứ ba. | Dùng cơ chế xác thực phù hợp; không nhúng khóa bí mật. |
| Gọi một bản tóm tắt vài chữ là transcript đầy đủ | Người dùng mất thông tin chỉ có trong video. | Tạo bản chữ tương đương với nội dung cốt lõi. |
| Chỉ kiểm tra trên máy đang đăng nhập vào dịch vụ | Người dùng khác thấy màn hình yêu cầu quyền hoặc lỗi. | Kiểm thử phiên khách, tài khoản không có quyền và môi trường chặn cookie. |
| Chỉ chạy HTML validator rồi kết luận iframe ổn | Validator không xác minh iframe được phép nhúng hoặc link có hoạt động. | Kiểm tra Network/Console và thực tế sử dụng. |

## 16. Bài thực hành: trang đăng ký hội thảo có iframe lỗi

**Tình huống minh họa:** Trang thông báo hội thảo HTML có form đăng ký nhúng từ nhà cung cấp ngoài. Người dùng phàn nàn iframe đôi khi chỉ hiện khung trắng. Các dữ kiện được cung cấp:

- Tên sự kiện: **Hội thảo HTML dễ tiếp cận**.
- Thời gian bắt đầu: **09:00 ngày 20/12/2026, UTC+07:00**.
- URL iframe: `https://forms.example.org/embed/html-accessibility`.
- URL mở form ở trang gốc: `https://forms.example.org/f/html-accessibility`.
- Trang liên hệ độc lập trên website tổ chức: `/lien-he`.
- Quy trình đăng ký khác được ban tổ chức hỗ trợ: người tham gia có thể truy cập `/lien-he` và gửi yêu cầu đăng ký, cung cấp **họ tên và thông tin liên hệ cần thiết**, theo hướng dẫn của trang đó.
- Cần giữ đường đi cơ bản hoạt động khi JavaScript tắt, nhưng không giả định form nhúng có thể dùng trong trường hợp đó.

### 16.1. Đoạn HTML ban đầu có vấn đề

```html
<h1>Hội thảo HTML dễ tiếp cận</h1>

<iframe
  src="https://forms.example.org/embed/html-accessibility">
  Nếu lỗi, <a href="https://forms.example.org/f/html-accessibility">
    bấm vào đây
  </a>.
</iframe>
```

Những hạn chế:

- Iframe **thiếu `title`**.
- Liên kết được đặt **bên trong iframe**, không đáng tin khi dịch vụ bị lỗi.
- Không có thông tin thời gian, cách gửi yêu cầu khác hoặc giải thích cho người dùng.
- Nếu cả dịch vụ `forms.example.org` ngừng hoạt động, link trang gốc cũng không giải quyết được.
- Không có bố cục đáp ứng và phần nội dung được chia theo cấu trúc rõ.

### 16.2. Nhiệm vụ

1. Viết một trang HTML với `html lang="vi"`, `title`, `main`, `h1`, `section` và heading phù hợp.
2. Hiển thị ngày-giờ bằng `time[datetime]`, ghi đúng `UTC+07:00`.
3. Thêm iframe `src` theo dữ kiện, `title` mô tả form đăng ký và `loading="lazy"` nếu phù hợp.
4. Đặt **ngoài iframe** một liên kết mở form ở trang gốc với `href` và tên rõ.
5. Thêm đoạn hướng dẫn **độc lập** tới trang `/lien-he` và nêu dữ liệu cần chuẩn bị. Không khẳng định yêu cầu đã được đăng ký thành công cho đến khi ban tổ chức xác nhận.
6. Viết CSS responsive để iframe không tràn viewport, có kích thước đủ dùng cho form dài.
7. Thử với DevTools: chặn domain `forms.example.org`, tắt JavaScript, chỉ dùng bàn phím và mở link liên hệ.
8. Giải thích vì sao `iframe.onload` không đủ để quyết định ẩn các liên kết dự phòng và vì sao không nên tự bỏ toàn bộ giới hạn bảo mật iframe.

### 16.3. Một đáp án để tự đối chiếu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký Hội thảo HTML dễ tiếp cận</title>
    <style>
      .registration-frame {
        display: block;
        width: 100%;
        max-width: 720px;
        min-height: 560px;
        border: 1px solid #777;
      }
      a:focus-visible {
        outline: 3px solid #164ca5;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Hội thảo HTML dễ tiếp cận</h1>
      <p>
        Bắt đầu:
        <time datetime="2026-12-20T09:00:00+07:00">
          09:00 ngày 20/12/2026 (UTC+07:00)
        </time>.
      </p>

      <section aria-labelledby="registration-title">
        <h2 id="registration-title">Đăng ký tham gia</h2>
        <p>
          Bạn có thể đăng ký bằng biểu mẫu bên dưới
          hoặc mở biểu mẫu trên website cung cấp.
        </p>

        <iframe
          class="registration-frame"
          src="https://forms.example.org/embed/html-accessibility"
          title="Biểu mẫu đăng ký Hội thảo HTML dễ tiếp cận"
          width="720"
          height="560"
          loading="lazy">
        </iframe>

        <p>
          Nếu khung không hiển thị,
          <a href="https://forms.example.org/f/html-accessibility">
            mở biểu mẫu đăng ký ở trang riêng
          </a>.
        </p>

        <p>
          Nếu dịch vụ biểu mẫu không hoạt động,
          <a href="/lien-he">liên hệ ban tổ chức</a>
          để gửi yêu cầu đăng ký. Hãy chuẩn bị họ tên
          và thông tin liên hệ cần thiết.
          Yêu cầu chỉ được xác nhận khi ban tổ chức phản hồi.
        </p>
      </section>
    </main>
  </body>
</html>
```

**Tự đối chiếu:** Người dùng đọc được tên và thời gian hội thảo ngay trong HTML; iframe có tên rõ; liên kết ngoài iframe không phụ thuộc sự kiện tải; trang liên hệ là phương án độc lập với `forms.example.org`. Khi chặn dịch vụ form, không có gì buộc người dùng đợi trong khung trắng. Tuy nhiên, đường `/lien-he` và quy trình xử lý đăng ký phải được **triển khai thật**; HTML mẫu không tự gửi yêu cầu hay bảo đảm ban tổ chức đã nhận thông tin.

## 17. Danh sách kiểm tra trước khi phát hành

| Câu hỏi kiểm tra | Đạt khi nào? |
| --- | --- |
| Người dùng có hiểu nội dung khung dùng để làm gì? | Có heading và `iframe[title]` rõ ràng. |
| Người dùng có thể mở đích ngoài iframe? | Có `a[href]` hiển thị ngoài khung và URL được kiểm chứng. |
| Nếu chính dịch vụ gốc tắt hoàn toàn thì sao? | Có thông tin/tác vụ thiết yếu không phụ thuộc dịch vụ đó. |
| Không có JavaScript thì sao? | Link, tiêu đề và hướng dẫn HTML vẫn có. |
| Chỉ dùng bàn phím thì sao? | Có thể Tab tới link, Enter để mở; không bị bẫy focus. |
| Trình đọc màn hình có định hướng được không? | Iframe có tên; heading và tên liên kết có ý nghĩa. |
| Mạng chậm và iframe không tới được? | Trang không khóa nội dung sau spinner hay widget. |
| Có chính sách chặn nhúng? | Được nhận diện trong Console; không cố vượt `frame-ancestors`/`X-Frame-Options`. |
| Tài nguyên nhúng gửi dữ liệu ra ngoài? | Quyền riêng tư được đánh giá; không tải không cần thiết. |
| Link dự phòng có thể tự lỗi? | Đã thử trang gốc và có phương án độc lập nếu tác vụ quan trọng. |
| CSS và kích thước nhỏ? | Iframe, link và văn bản không tràn, che nhau hoặc mất focus. |
| Dữ liệu sao chép từ dịch vụ ngoài có còn đúng? | Có quy trình cập nhật và nêu thời điểm phiên bản khi cần. |

## 18. Tài liệu tra cứu

- [WHATWG HTML Living Standard — The iframe element](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element): định nghĩa, hành vi, thuộc tính và bối cảnh duyệt của `iframe`.
- [MDN — `<iframe>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe): `title`, `loading`, `allow`, `sandbox`, `referrerpolicy` và các lưu ý về sự kiện tải.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): hạn chế truy cập nội dung khác origin.
- [MDN — Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): giao tiếp giữa các cửa sổ và kiểm tra origin.
- [MDN — CSP: frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src): chính sách nguồn frame phía trang chứa.
- [MDN — CSP: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): trang được nhúng xác định những trang cha được phép.
- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options): cơ chế header hạn chế nhúng.
- [W3C WAI — Frames](https://www.w3.org/WAI/tutorials/frames/): cách đặt tên và thiết kế khung để công nghệ hỗ trợ có thể định hướng.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra cú pháp HTML; không xác minh dịch vụ nhúng có hoạt động.

## Ghi nhớ

**Iframe là một tiện ích hiển thị, không được là con đường duy nhất tới thông tin hoặc hành động thiết yếu.** Hãy đặt `a[href]` dự phòng **ngoài iframe**, có tên rõ và đi tới trang gốc hoặc nguồn thích hợp. Với tình huống dịch vụ ngoài ngừng hoàn toàn, cung cấp **thông tin hay tác vụ thay thế độc lập** ngay trong HTML: địa chỉ, bản chữ, bảng dữ liệu, hướng dẫn hoặc kênh hỗ trợ. Đặt `title` cho iframe, giữ focus và bố cục dễ sử dụng, xem xét quyền riêng tư và bảo mật; không dùng `iframe.onload` như chứng cứ dịch vụ thành công. Kiểm tra bằng bàn phím, DevTools, mạng chậm và khi JavaScript/CSS bị chặn để nội dung vẫn hữu ích khi nhúng không tải được.
