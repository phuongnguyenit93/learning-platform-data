# allow, referrerpolicy và các quyền cần cân nhắc

Nhúng bản đồ, video, biểu mẫu hoặc công cụ của một website khác vào trang HTML là cách mở rộng tính năng nhanh chóng. Nhưng mỗi lần dùng `<iframe>`, trang chủ động yêu cầu trình duyệt tải **một tài liệu khác**, đôi khi do một nhà cung cấp bên thứ ba kiểm soát. Điều đó đặt ra ba câu hỏi quan trọng:

1. **Nội dung nhúng cần được phép dùng những tính năng nào?** Thuộc tính `allow` giúp mô tả *Permissions Policy* cho một iframe, ví dụ chế độ toàn màn hình hoặc quyền sử dụng camera khi thật sự cần.
2. **Địa chỉ trang chứa iframe có được gửi cho máy chủ nhúng không?** Thuộc tính `referrerpolicy` kiểm soát lượng thông tin nguồn tham chiếu (*referrer*) trong yêu cầu tải tài liệu iframe.
3. **Nhúng bên thứ ba có tác động gì đến bảo mật, quyền riêng tư và khả năng sử dụng?** Ngoài hai thuộc tính trên, cần cân nhắc `sandbox`, tiêu đề dễ tiếp cận, chính sách từ HTTP, quyền do người dùng cấp, độ tin cậy nhà cung cấp và phương án dự phòng.

Bài học thuộc chương **Nội dung nhúng** trong module **WEB_HTML**. Mục tiêu chung là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận; hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang còn hữu ích khi nội dung nhúng, CSS hoặc JavaScript tải chậm hay bị chặn. Trọng tâm của bài là **cấp quyền tối thiểu cần thiết**, không phải khai báo thật nhiều quyền để iframe “chạy được bằng mọi giá”.

Sau bài này, bạn có thể:

- Viết iframe có `src`, `title`, kích thước và liên kết dự phòng rõ ràng.
- Hiểu cú pháp `allow`, một số tính năng phổ biến và cách nó phối hợp với HTTP `Permissions-Policy`.
- Dùng `referrerpolicy` để hạn chế địa chỉ nguồn được gửi đi, đặc biệt khi trang chứa tham số nhạy cảm.
- Phân biệt việc **cho phép API** với việc **người dùng chấp thuận quyền camera/microphone/vị trí**.
- Phân biệt `allow`, `sandbox`, **same-origin policy**, **CSP** và chính sách chống bị nhúng.
- Kiểm tra iframe bằng Developer Tools, trình đọc màn hình, bàn phím và khi nguồn bên ngoài gặp lỗi.

## 1. Trước khi cấp quyền: hiểu iframe đang làm gì

`<iframe>` tạo một **ngữ cảnh duyệt lồng** (*nested browsing context*) chứa tài liệu HTML khác bên trong trang hiện tại.

~~~html
<section aria-labelledby="intro-heading">
  <h2 id="intro-heading">Video giới thiệu HTML</h2>
  <p>Video minh họa cách tạo tài liệu HTML đầu tiên.</p>

  <iframe
    src="https://video.example.org/embed/html-intro"
    title="Video giới thiệu cách tạo trang HTML"
    width="800"
    height="450"
    loading="lazy">
  </iframe>

  <p>
    <a href="https://video.example.org/watch/html-intro">
      Mở video giới thiệu HTML trên website của nhà cung cấp
    </a>
  </p>
</section>
~~~

Các URL dùng tên miền `example.org` trong bài là **địa chỉ minh họa**, không phải dịch vụ video, bản đồ hoặc API có thể dùng ngay. Khi áp dụng, cần thay bằng địa chỉ nhúng được nhà cung cấp hỗ trợ thực sự.

| Thành phần | Vai trò | Điều cần chú ý |
| --- | --- | --- |
| `iframe` | Chứa một tài liệu nhúng. | Nội dung trong iframe có thể hoạt động và tải tài nguyên riêng. |
| `src` | URL tài liệu được nhúng. | Nên dùng HTTPS và nguồn tin cậy; URL phải là địa chỉ cho phép nhúng. |
| `title` | Tên dễ tiếp cận của iframe. | Mô tả mục đích cụ thể để người dùng công nghệ hỗ trợ nhận diện vùng nhúng. |
| `width`/`height` | Kích thước khung mặc định. | Giúp dành chỗ; có thể kết hợp CSS đáp ứng màn hình nhỏ. |
| `loading="lazy"` | Gợi ý trì hoãn tải iframe tới khi phù hợp. | Không bảo đảm thời điểm tải chính xác, không thay việc xin phép người dùng. |
| `allow` | Chính sách tính năng dành cho iframe. | Không cấp quyền vượt quá các chính sách cấp trên hoặc sự đồng ý của người dùng. |
| `referrerpolicy` | Cách gửi thông tin nguồn tham chiếu khi tải iframe. | Không ẩn URL đích, IP của người dùng hoặc mọi dữ liệu mạng. |
| `sandbox` | Áp đặt một tập hạn chế cho tài liệu nhúng. | Khác với `allow`; cấu hình sai có thể làm ứng dụng nhúng không hoạt động. |

### Tài liệu nhúng không phải phần tử con bình thường của DOM

Trình duyệt phân tích HTML cha và tạo một phần tử `iframe` trong DOM của trang cha. Bên trong iframe là **một tài liệu riêng** có DOM, script và cơ chế tải tài nguyên của chính nó.

Nếu iframe khác **origin** (khác giao thức, tên máy chủ hoặc cổng), **same-origin policy** thường ngăn mã JavaScript của trang cha tùy ý đọc DOM bên trong iframe và ngược lại. Việc iframe hiển thị trên trang **không có nghĩa** mã cha có thể mở mọi thuộc tính, cookie hoặc dữ liệu trong iframe.

Đặt `allow="camera"` hay `allow="geolocation"` cũng **không xóa bỏ** same-origin policy.

## 2. `allow`: khai báo tính năng mà iframe có thể được sử dụng

Thuộc tính `allow` quy định một **Permissions Policy** riêng cho iframe. Nó có thể điều chỉnh khả năng sử dụng một số API hoặc tính năng trình duyệt, chẳng hạn camera, microphone, geolocation, fullscreen hoặc picture-in-picture.

Ví dụ video chỉ cần toàn màn hình và chế độ hình trong hình:

~~~html
<iframe
  src="https://video.example.org/embed/html-intro"
  title="Video giới thiệu HTML"
  width="800"
  height="450"
  loading="lazy"
  allow="fullscreen; picture-in-picture"
  referrerpolicy="strict-origin-when-cross-origin">
</iframe>
~~~

Trong chuỗi `allow`, mỗi tính năng là một **directive**, các directive được phân tách bằng dấu chấm phẩy `;`. Cú pháp và tên tính năng phải được trình duyệt hỗ trợ; một tên lạ hoặc không được hỗ trợ **không tự biến thành quyền hợp lệ**.

Ví dụ một ứng dụng họp trực tuyến nhúng cần camera và microphone:

~~~html
<iframe
  src="https://meeting.example.org/room/demo"
  title="Phòng họp trực tuyến dùng camera và microphone"
  width="960"
  height="540"
  allow="camera; microphone; fullscreen"
  referrerpolicy="no-referrer">
</iframe>
~~~

Đây chỉ là **minh họa cách khai báo**, không bảo đảm có thể dùng dịch vụ họp cụ thể. Ứng dụng phải dùng HTTPS và chạy trong môi trường hỗ trợ, chính sách cha phải cho phép, thiết bị phải có camera/microphone và người dùng vẫn có thể được yêu cầu **chấp thuận quyền riêng**.

### `allow` không phải nút “cấp quyền toàn bộ”

Giả sử bạn khai báo:

~~~html
<iframe
  src="https://maps.example.org/embed"
  title="Bản đồ địa điểm"
  allow="geolocation">
</iframe>
~~~

Ý nghĩa không phải “trang bản đồ chắc chắn biết vị trí người dùng”. Nó chỉ đưa tính năng geolocation vào phạm vi có thể được phép dùng trong iframe theo quy tắc của Permissions Policy. Trình duyệt vẫn có thể từ chối theo chính sách, nguồn không an toàn, lựa chọn người dùng hoặc cài đặt riêng tư.

**Không khai báo camera, microphone, vị trí hoặc clipboard nếu mục đích nhúng không cần chúng.** Một khung chỉ phát video đã ghi thường không cần quyền camera hay microphone.

## 3. Cú pháp allowlist trong `allow`

Với nhiều tính năng, bạn có thể chỉ rõ **origin nào** được phép sử dụng:

~~~html
<iframe
  src="https://meeting.example.org/room/demo"
  title="Phòng họp trực tuyến"
  allow="camera https://meeting.example.org; microphone https://meeting.example.org">
</iframe>
~~~

Mỗi directive có dạng khái quát:

~~~text
ten-tinh-nang [allowlist]
~~~

Ví dụ:

~~~html
<!-- Cho phép theo origin của URL trong src -->
<iframe src="https://maps.example.org/embed"
        title="Bản đồ"
        allow="geolocation 'src'"></iframe>

<!-- Từ chối geolocation trong iframe -->
<iframe src="https://maps.example.org/embed"
        title="Bản đồ không dùng vị trí thiết bị"
        allow="geolocation 'none'"></iframe>
~~~

| Giá trị trong iframe `allow` | Ý nghĩa khái quát |
| --- | --- |
| Chỉ tên tính năng, ví dụ `geolocation` | Với tính năng đó, cách viết ngắn của `geolocation 'src'`. |
| `'src'` | Origin được lấy từ URL trong thuộc tính `src`; là giá trị mặc định cho directive được liệt kê nhưng không chỉ rõ allowlist. |
| `'self'` | Origin của tài liệu chứa iframe. |
| `'none'` | Không cho phép tính năng đó trong iframe. |
| `https://meeting.example.org` | Cho phép origin cụ thể, miễn không bị chính sách cấp trên chặn. |
| `*` | Cho phép ở phạm vi rộng theo cú pháp tính năng; cần cân nhắc kỹ trước khi dùng. |

Trong **cú pháp thuộc tính iframe**, các token đặc biệt như `'src'`, `'self'` và `'none'` có dấu nháy đơn. Origin ghi trực tiếp, ví dụ `https://meeting.example.org`, **không đặt trong dấu nháy đơn**. Đừng nhầm cú pháp này với danh sách origin của **header HTTP**.

### Khi iframe điều hướng sang origin khác

`allow="camera"` mặc định gắn với origin trong `src`. Nếu ứng dụng nhúng **điều hướng đến một origin khác**, chính sách cho origin ban đầu không mặc nhiên chuyển sang origin mới.

Chỉ khi có nhu cầu đã xác minh mới nên liệt kê những origin điều hướng được tin cậy:

~~~html
<iframe
  src="https://meeting.example.org/start"
  title="Ứng dụng họp trực tuyến"
  allow="camera https://meeting.example.org https://call.example.org;
         microphone https://meeting.example.org https://call.example.org">
</iframe>
~~~

Ví dụ này không thay thế việc kiểm tra redirect thực tế, chính sách từ máy chủ và sự đồng ý của người dùng. **Không mở rộng thành `*` chỉ vì một bước điều hướng không hoạt động**; hãy xác định đúng origin và tính năng cần thiết.

### Các directive thường được cân nhắc

| Directive | Nhu cầu có thể phù hợp | Điều cần thẩm định |
| --- | --- | --- |
| `fullscreen` | Video, trình chiếu, bảng điều khiển cần xem toàn màn hình. | Người dùng phải chủ động điều khiển; chính sách và browser có thể giới hạn. |
| `picture-in-picture` | Video muốn hiện thành cửa sổ nổi. | Khả năng hỗ trợ và chính sách trình duyệt khác nhau. |
| `autoplay` | Một số trải nghiệm media có lý do rõ ràng. | Chính sách tự phát, đặc biệt âm thanh, có thể vẫn chặn; cần khả năng dừng. |
| `camera` | Gọi video, chụp ảnh trong dịch vụ tin cậy. | Rủi ro riêng tư cao; cần sự chấp thuận của người dùng. |
| `microphone` | Gọi âm thanh hoặc ghi âm theo yêu cầu. | Rủi ro riêng tư cao; cần kiểm tra trạng thái cấp quyền. |
| `geolocation` | Bản đồ định vị hiện tại khi người dùng chọn. | Vị trí nhạy cảm; cân nhắc phương án nhập địa chỉ thủ công. |
| `clipboard-write` | Một số ứng dụng cần thao tác sao chép. | Không giả định mọi cách ghi clipboard đều khả dụng; có yêu cầu tương tác/bảo mật riêng. |

**Danh sách chỉ mang tính minh họa.** Không phải mọi directive đều được mọi trình duyệt triển khai, và mỗi tính năng có chính sách mặc định riêng. Khi xây dựng ứng dụng thật, cần tra cứu hỗ trợ của các trình duyệt mục tiêu và thử luồng chức năng thực tế.

## 4. Permissions Policy từ máy chủ và `allow` phối hợp ra sao?

Có hai nơi quan trọng để cấu hình Permissions Policy:

1. **HTTP response header `Permissions-Policy`** của trang, do máy chủ cung cấp.
2. **Thuộc tính `allow` trên một iframe cụ thể**, do HTML của trang cha cung cấp.

Hai nơi này **không cộng quyền một cách vô điều kiện**. Một iframe chỉ có thể sử dụng tính năng trong **giới hạn được cho phép bởi chính sách áp dụng và chính sách kế thừa từ tài liệu cha**. Thuộc tính `allow` không thể vượt qua một hạn chế cứng từ máy chủ cấp trên.

Giả sử ứng dụng học Web cho phép sử dụng vị trí ở chính trang của mình và trong một dịch vụ bản đồ đã được duyệt:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.org")
~~~

Trong HTML của trang:

~~~html
<iframe
  src="https://maps.example.org/embed/location"
  title="Bản đồ hỗ trợ xem vị trí hiện tại"
  allow="geolocation"
  width="700"
  height="400">
</iframe>
~~~

Với nhiều tính năng sử dụng từ iframe **khác origin**, cần vừa có chính sách cấp trên cho phép origin tương ứng (nếu header có hạn chế), vừa có cách ủy quyền phù hợp qua `allow`. Nếu header của trang cha cấm geolocation hoàn toàn:

~~~http
Permissions-Policy: geolocation=()
~~~

thì việc viết `allow="geolocation"` ở iframe **không thể tự mở lại** tính năng đã bị cấm.

### Đừng trộn cú pháp header và thuộc tính HTML

| Nơi cấu hình | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Header HTTP | `Permissions-Policy: camera=(self "https://meeting.example.org")` | Cú pháp `ten-tinh-nang=(...)`, các origin trong danh sách thường đặt trong dấu nháy kép. |
| Thuộc tính iframe | `allow="camera https://meeting.example.org"` | Cú pháp các directive phân cách bằng `;`; origin được ghi trực tiếp trong chuỗi. |
| Từ chối hoàn toàn qua header | `camera=()` | Danh sách origin rỗng. |
| Từ chối qua iframe | `allow="camera 'none'"` | Token đặc biệt `'none'` trong thuộc tính. |

Đừng sao chép nguyên `camera=(self "https://...")` từ header vào `allow`. Cũng không nên nghĩ `allow="camera"` thay thế được yêu cầu người dùng chấp thuận quyền truy cập thiết bị.

### Tính năng được phép chưa chắc dùng thành công

Quá trình sử dụng camera/microphone/vị trí thường còn phụ thuộc:

- Ngữ cảnh an toàn, thường là HTTPS, và trình duyệt có hỗ trợ API tương ứng.
- Quyền do người dùng cấp hoặc từ chối qua trình duyệt/hệ điều hành.
- Phần cứng, thiết bị đầu vào và các giới hạn môi trường.
- Chính sách của trang cha, iframe, nhà cung cấp và cấu hình bảo mật khác.

**Permissions Policy là một tầng giới hạn tính năng, không phải giải pháp cấp phép người dùng hay xác thực tài khoản.**

## 5. `referrerpolicy`: gửi bao nhiêu thông tin về trang nguồn?

Khi trang `https://hoc.example.org/khoa-hoc/html?nguon=lop` nhúng nội dung từ `https://video.example.org/embed/abc`, trình duyệt có thể gửi header HTTP **`Referer`** trong yêu cầu tải iframe. Header này cho máy chủ đích biết thông tin về **trang khởi tạo yêu cầu** theo chính sách hiện hành.

Chú ý sự khác nhau về chính tả:

- Thuộc tính HTML viết là `referrerpolicy`, với hai chữ **r** ở `referrer`.
- Header HTTP lịch sử viết là `Referer`, thiếu một chữ **r** trong từ tiếng Anh *referrer*.

Ví dụ muốn **không gửi URL trang nguồn** khi tải iframe:

~~~html
<iframe
  src="https://video.example.org/embed/abc"
  title="Video bài học HTML"
  referrerpolicy="no-referrer"
  width="800"
  height="450">
</iframe>
~~~

`referrerpolicy="no-referrer"` yêu cầu trình duyệt **không gửi header `Referer` cho yêu cầu tải tài liệu iframe**. Điều đó không ngăn máy chủ bên ngoài nhận được chính URL `src`, địa chỉ IP, thông tin kết nối hoặc cookie mà trình duyệt có thể gửi theo các quy tắc riêng.

### Origin khác gì URL đầy đủ?

Lấy trang nguồn minh họa:

~~~text
https://hoc.example.org/khoa-hoc/html?nguon=lop
~~~

- **Origin:** `https://hoc.example.org` — gồm giao thức, hostname và cổng nếu khác cổng mặc định.
- **URL đầy đủ dùng làm referrer:** thông thường bao gồm origin, đường dẫn và chuỗi query, nhưng **không bao gồm fragment** (`#...`) và cũng không bao gồm tên người dùng/mật khẩu trong URL.

Nếu URL trang chứa mã khóa học, chiến dịch, tìm kiếm hoặc tham số riêng tư, việc gửi cả đường dẫn/query sang bên thứ ba có thể gây rò rỉ thông tin không cần thiết.

## 6. Các giá trị `referrerpolicy` thường dùng

| Giá trị | Cách gửi `Referer` khái quát | Khi cân nhắc |
| --- | --- | --- |
| `no-referrer` | Không gửi `Referer`. | Tăng riêng tư cho nội dung nhúng; kiểm tra dịch vụ có yêu cầu referrer hay không. |
| `origin` | Chỉ gửi origin, không gửi đường dẫn/query. | Nhà cung cấp cần biết website nguồn ở mức tên miền. |
| `same-origin` | Gửi referrer cho yêu cầu cùng origin, không gửi cho yêu cầu khác origin. | Muốn hạn chế dữ liệu sang bên thứ ba. |
| `strict-origin` | Chỉ gửi origin khi không hạ mức an toàn từ HTTPS xuống HTTP; nếu hạ mức thì không gửi. | Giảm dữ liệu tiết lộ, đồng thời tránh rò rỉ sang HTTP. |
| `strict-origin-when-cross-origin` | Gửi URL đầy đủ cho cùng origin; chỉ origin cho khác origin ở mức an toàn phù hợp; không gửi khi HTTPS → HTTP. | Là mặc định thông dụng của các trình duyệt hiện đại khi không có chính sách khác. |
| `origin-when-cross-origin` | Gửi URL đầy đủ cho cùng origin, chỉ origin cho khác origin, kể cả khi mức an toàn thấp hơn theo cách chính sách này quy định. | Cần cân nhắc rủi ro khi khác giao thức. |
| `no-referrer-when-downgrade` | Gửi URL đầy đủ trong nhiều trường hợp, nhưng không gửi khi HTTPS → HTTP. | Chính sách cũ, tiết lộ đường dẫn/query cho nhiều yêu cầu khác origin. |
| `unsafe-url` | Gửi URL đầy đủ rộng rãi, kể cả trường hợp hạ mức an toàn. | **Không nên dùng** cho trường hợp thông thường do rủi ro lộ đường dẫn/query. |

Các mô tả trên tập trung vào **yêu cầu tải tài liệu nhúng**. Việc một tài nguyên khác có gửi referrer ra sao còn phụ thuộc chính sách áp dụng cho chính yêu cầu và tài liệu đó. Trình duyệt, lựa chọn quyền riêng tư và môi trường mạng có thể áp đặt hạn chế bổ sung.

### So sánh hai tình huống cụ thể

Giả sử trang cha là:

~~~text
https://hoc.example.org/bai-hoc/html?ma-lop=ABC
~~~

**Tình huống A — iframe đến origin khác qua HTTPS:**

~~~text
https://video.example.org/embed/123
~~~

| Chính sách | `Referer` có thể gửi |
| --- | --- |
| `no-referrer` | Không có header `Referer`. |
| `origin` | `https://hoc.example.org/` |
| `strict-origin-when-cross-origin` | `https://hoc.example.org/` |
| `unsafe-url` | `https://hoc.example.org/bai-hoc/html?ma-lop=ABC` |

**Tình huống B — iframe cùng origin:**

~~~text
https://hoc.example.org/widget
~~~

Với `strict-origin-when-cross-origin`, trình duyệt có thể gửi **đường dẫn và query đầy đủ** trong `Referer`. Với `origin`, chỉ origin được gửi; với `no-referrer`, không gửi. Vì vậy, chính sách mặc định thường giữ nhiều thông tin hơn cho yêu cầu cùng origin.

**Bài học về quyền riêng tư:** nếu trang nguồn có URL chứa dữ liệu riêng tư không nên chia sẻ, đừng chỉ dựa vào chính sách mặc định. Có thể đặt `referrerpolicy="no-referrer"` riêng cho iframe nhạy cảm, hoặc chọn chính sách trang phù hợp, đồng thời **tránh đặt bí mật vào URL** ngay từ đầu.

## 7. `referrerpolicy` không phải kiểm soát mọi dữ liệu

Một số nhầm lẫn rất quan trọng:

1. **`referrerpolicy` không thay đổi URL ở `src`.** Nếu bạn viết `src="https://other.example.org/embed?token=SECRET"`, chính URL yêu cầu vẫn chứa token; `no-referrer` không thể che nó khỏi máy chủ nhận yêu cầu.
2. **Không ẩn địa chỉ IP của người dùng khỏi server nhúng.** Khi kết nối đến server, dữ liệu mạng vẫn được trao đổi theo giao thức đang dùng.
3. **Không tự vô hiệu hóa cookie, định danh phiên hoặc cơ chế theo dõi của bên thứ ba.** Việc gửi/lưu cookie chịu các chính sách trình duyệt, ngữ cảnh và phản hồi riêng.
4. **Không ngăn iframe chạy JavaScript nếu script được phép.** `referrerpolicy` chỉ giải quyết một phần thông tin nguồn trong yêu cầu mạng.
5. **Không cấp hay thu hồi camera/microphone.** Việc giới hạn API liên quan `allow`/Permissions Policy và cơ chế quyền riêng.

Ví dụ không an toàn:

~~~html
<!-- Cần tránh: không đặt bí mật trong URL nhúng -->
<iframe
  src="https://video.example.org/embed?access_token=SECRET"
  title="Video nội bộ"
  referrerpolicy="no-referrer">
</iframe>
~~~

Ngay khi tài liệu được tải, máy chủ đích nhận `access_token` trong URL yêu cầu. Ngoài ra, thông tin có thể xuất hiện trong nhật ký hoặc những nơi khác. **Không đưa khóa API riêng, token nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào URL iframe.**

### Khi dịch vụ yêu cầu biết website nguồn

Một số nhà cung cấp dùng referrer làm tín hiệu phân tích hoặc để kiểm tra điều kiện tích hợp. Nếu chọn `no-referrer` làm widget không hoạt động:

- Kiểm tra tài liệu nhà cung cấp và lỗi HTTP, tránh bật ngay `unsafe-url`.
- Nếu nhà cung cấp chỉ cần origin, thử `referrerpolicy="origin"` khi phù hợp và được cho phép.
- Xem xét phương pháp xác thực chính thức do nhà cung cấp hỗ trợ thay vì phụ thuộc vào việc gửi đường dẫn/query.
- Giữ bí mật và dữ liệu nhạy cảm ở phía máy chủ; **referrer không phải một cơ chế xác thực an toàn**.

## 8. `allow` khác `sandbox` ở điểm nào?

`allow` giúp **ủy quyền/giới hạn một nhóm tính năng** như camera, geolocation hoặc fullscreen. `sandbox` lại **áp dụng các hạn chế của môi trường nhúng** đối với script, biểu mẫu, điều hướng, popup, origin và một số hành vi khác.

~~~html
<iframe
  src="https://widget.example.org/read-only"
  title="Bảng nội dung tham khảo"
  sandbox="">
</iframe>
~~~

`sandbox=""` (có thuộc tính nhưng không liệt kê token bỏ hạn chế) áp dụng tập hạn chế sandbox tương đối nghiêm ngặt. Nhiều widget thật sẽ **không hoạt động đầy đủ** trong chế độ đó.

Khi thực sự cần nới một số hạn chế:

~~~html
<iframe
  src="https://widget.example.org/form-demo"
  title="Biểu mẫu demo của đối tác"
  sandbox="allow-forms allow-scripts"
  referrerpolicy="no-referrer">
</iframe>
~~~

Ví dụ này cho phép một số hành vi biểu mẫu và script theo các token sandbox; nó **không tự cho iframe truy cập camera/microphone**, và còn có thể bị các chính sách khác chặn.

| Cơ chế | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| `allow` | Tính năng trình duyệt/API nào iframe được cân nhắc sử dụng? | `allow="fullscreen; picture-in-picture"` |
| `sandbox` | Hành vi của tài liệu nhúng nào bị hạn chế hoặc được nới ra? | `sandbox="allow-scripts allow-forms"` |
| `referrerpolicy` | URL nguồn được gửi tới iframe ở mức độ nào? | `referrerpolicy="no-referrer"` |
| Same-origin policy | JavaScript của hai origin có thể đọc trực tiếp tài liệu của nhau không? | Khác origin thường bị ngăn đọc DOM trực tiếp. |
| CSP từ trang cha | Trang cha được tải iframe từ nguồn nào? | `Content-Security-Policy: frame-src ...` |

### Cảnh báo về `allow-scripts` kết hợp `allow-same-origin`

Trong iframe **cùng origin với trang cha**, kết hợp:

~~~html
<iframe
  src="/widgets/noi-bo"
  title="Widget nội bộ"
  sandbox="allow-scripts allow-same-origin">
</iframe>
~~~

có thể làm mất phần lớn lợi ích bảo vệ của sandbox nếu tài liệu nhúng có thể chạy script và tác động lên iframe hoặc trang cha. **Không dùng tổ hợp đó như một hàng rào bảo mật tin cậy cho mã cùng origin không đáng tin**. Cách ly nguồn nhúng ở origin riêng được quản lý phù hợp và áp dụng chính sách tối thiểu thường an toàn hơn.

Ngoài ra, `allow-same-origin` không có nghĩa là “cho iframe quyền truy cập mọi origin”. Nó ảnh hưởng đến cách sandbox xử lý origin của tài liệu nhúng, trong khi **same-origin policy** vẫn có quy tắc riêng.

### Không dùng sandbox một cách máy móc

Một dịch vụ video có thể cần script, cookie, popup hoặc điều hướng để làm việc. Áp sandbox nghiêm ngặt mà không thử có thể làm widget bị hỏng; bỏ toàn bộ sandbox chỉ để widget chạy có thể làm tăng rủi ro. Hãy:

1. Xác định nguồn nhúng có đáng tin và được phép nhúng không.
2. Liệt kê các chức năng bắt buộc (phát video, gửi biểu mẫu, đăng nhập, mở tab mới…).
3. Cấp các token sandbox và directive `allow` **ít nhất đủ đáp ứng yêu cầu**, trong khả năng hỗ trợ của trình duyệt.
4. Kiểm tra giao diện, lỗi console và hành vi quyền truy cập trong môi trường thử nghiệm.

## 9. CSP, X-Frame-Options và quyền nhúng: hai chiều khác nhau

Việc bạn đặt đúng `iframe src` không bảo đảm trang bên ngoài chấp nhận bị nhúng. Có những chính sách do **bên cung cấp tài liệu nhúng** kiểm soát.

### Trang cha giới hạn nơi được nhúng vào trang mình

Ví dụ máy chủ của trang học Web gửi:

~~~http
Content-Security-Policy: frame-src 'self' https://video.example.org
~~~

`frame-src` thuộc **Content Security Policy (CSP)** kiểm soát nguồn mà trang cha được phép tải trong iframe/frame. Nếu bạn trỏ `src` đến `https://other.example.org` trong khi chính sách này không cho phép, trình duyệt có thể từ chối tải khung nhúng.

Đây là **kiểm soát danh sách nguồn tải**, khác với `allow` vốn liên quan khả năng dùng tính năng trong iframe.

### Trang con quyết định ai được phép nhúng mình

Máy chủ cung cấp một trang có thể gửi:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

`frame-ancestors` quy định **những trang cha/ancestor nào được phép nhúng trang đó**. Nếu trang ở origin khác không nằm trong danh sách, trình duyệt có thể chặn việc hiển thị. Một cơ chế cũ hơn là header `X-Frame-Options`, chẳng hạn `DENY` hoặc `SAMEORIGIN`.

Phân biệt nhanh:

| Chính sách | Ai thường cấu hình? | Mục tiêu |
| --- | --- | --- |
| `CSP frame-src` | Máy chủ của trang đang nhúng | Quy định trang cha có thể tải iframe từ nguồn nào. |
| `CSP frame-ancestors` | Máy chủ của tài liệu được nhúng | Quy định những trang nào được phép nhúng tài liệu đó. |
| `X-Frame-Options` | Máy chủ của tài liệu được nhúng | Cơ chế chống bị nhúng truyền thống; thường cần xét cùng CSP. |
| `Permissions-Policy` | Máy chủ của trang hoặc tài liệu, tùy mô hình | Giới hạn tính năng/API. |
| `iframe allow` | Mã HTML trang cha | Chính sách tính năng cho iframe cụ thể. |
| `iframe referrerpolicy` | Mã HTML trang cha | Chính sách thông tin nguồn trong yêu cầu tải iframe. |

**Không nên dùng JavaScript hoặc cấu hình `allow` để tìm cách vượt qua chính sách chống nhúng của nhà cung cấp.** Hãy dùng URL embed/API được công bố, xin phép tích hợp nếu cần, hoặc cung cấp liên kết mở trang ở bên ngoài iframe.

## 10. Bảo mật, quyền riêng tư và sự tin tưởng nhà cung cấp

Khi nhúng nội dung từ nguồn ngoài, người dùng có thể tiếp xúc với code, request và chính sách của **nhà cung cấp**, không chỉ của trang chủ.

Những câu hỏi cần xem xét trước khi đưa iframe vào sản phẩm:

- **Ai kiểm soát URL ở `src`?** Có phải nhà cung cấp đã được phê duyệt, hay là URL do người dùng nhập không kiểm tra?
- **Có yêu cầu đăng nhập, camera, microphone, vị trí, clipboard hoặc thanh toán không?** Nếu không cần, đừng cấp quyền.
- **Có trao đổi dữ liệu cá nhân trong URL, query, referrer, message hoặc biểu mẫu không?** Giảm dữ liệu chia sẻ đến mức cần thiết.
- **Có tải script, cookie, hình theo dõi hoặc tài nguyên của bên thứ ba không?** `referrerpolicy="no-referrer"` không ngăn tất cả hoạt động đó.
- **Trang có chính sách đồng ý (consent) hoặc nghĩa vụ riêng tư liên quan nội dung nhúng không?** Nếu có, cần thiết kế theo yêu cầu thực tế của sản phẩm và pháp luật áp dụng.
- **Nếu nhà cung cấp đổi nội dung hoặc ngừng dịch vụ, trang còn có cách truy cập thông tin quan trọng không?**

### Đừng tạo iframe từ URL không tin cậy mà không kiểm soát

Ví dụ ứng dụng tự động lấy mọi `src` do người dùng gửi và hiển thị:

~~~html
<!-- Đây là ví dụ cần đánh giá rủi ro, không phải mẫu triển khai -->
<iframe src="https://unknown.example.org/some-page"></iframe>
~~~

Tài liệu nhúng có thể hiển thị nội dung mạo danh giao diện của website, dẫn người dùng đến trang đăng nhập giả hoặc yêu cầu quyền thiết bị không cần thiết. **Kiểm tra và giới hạn origin**, dùng khung có tiêu đề rõ, không biến tài liệu ngoài thành nơi thực hiện hành động nhạy cảm mà người dùng tưởng là tính năng do bạn vận hành.

Nếu iframe dùng `srcdoc` để nhúng HTML từ chuỗi, phải đặc biệt chú ý **escape dữ liệu không tin cậy, CSP và sandbox**. Không đưa HTML người dùng nhập vào `srcdoc` mà xem đó là nội dung an toàn chỉ vì nó nằm trong iframe.

## 11. Trao đổi thông tin giữa trang cha và iframe qua `postMessage`

Với iframe khác origin, trang cha không thể tùy ý đọc trực tiếp DOM trong iframe. Nếu hai phía **cần phối hợp hợp lệ**, có thể sử dụng API `window.postMessage()` với kiểm tra origin và định dạng dữ liệu.

Ví dụ trang cha gửi yêu cầu thay giao diện cho một iframe đã được tin cậy:

~~~html
<iframe id="partner-frame"
        src="https://widget.example.org/app"
        title="Ứng dụng đối tác"
        width="800"
        height="480">
</iframe>
~~~

~~~javascript
const frame = document.querySelector("#partner-frame");
const allowedOrigin = "https://widget.example.org";

function sendTheme() {
  if (!frame?.contentWindow) return;

  frame.contentWindow.postMessage(
    { type: "set-theme", theme: "dark" },
    allowedOrigin
  );
}

function handleMessage(event) {
  if (event.origin !== allowedOrigin) return;
  if (!frame || event.source !== frame.contentWindow) return;
  if (
    !event.data ||
    event.data.type !== "resize-request" ||
    !Number.isFinite(event.data.height)
  ) {
    return;
  }

  const requestedHeight = Math.max(200, Math.min(800, event.data.height));
  frame.style.height = requestedHeight + "px";
}

window.addEventListener("message", handleMessage);
~~~

Đây là **mẫu trao đổi có kiểm tra**, chưa phải triển khai đầy đủ. Bên iframe phải chủ động hỗ trợ cùng giao thức thông điệp; `sendTheme()` chỉ chạy nếu code của trang cha gọi nó khi thích hợp. Ngoài việc kiểm tra `origin` và `source`, ứng dụng thật cần kiểm tra **kiểu dữ liệu, giá trị hợp lệ và quyền thực hiện hành động** trước khi xử lý.

Không gửi mật khẩu, khóa API hoặc dữ liệu nhạy cảm trong message chỉ vì có `postMessage`. Tránh `targetOrigin="*"` khi biết origin đích; với khung có thể chuyển origin, cần thiết kế lại cách xác thực thông điệp, không mặc định rằng origin luôn như lúc đầu.

**`postMessage` không thay thế `allow` hoặc `referrerpolicy`.** Nó giải quyết việc phối hợp dữ liệu giữa hai ngữ cảnh khi cả hai bên tham gia.

## 12. Khả năng tiếp cận: `title`, focus và nội dung dự phòng

Một iframe có thể chiếm vùng đáng kể trên trang, nhưng người dùng công nghệ hỗ trợ cần biết **đó là nội dung gì** trước khi đi vào bên trong.

~~~html
<section aria-labelledby="map-heading">
  <h2 id="map-heading">Vị trí cơ sở học tập</h2>
  <p>Địa chỉ: 25 Đường Ví Dụ, Thành phố Minh Họa.</p>

  <iframe
    src="https://maps.example.org/embed/learning-center"
    title="Bản đồ vị trí cơ sở học tập"
    width="700"
    height="400"
    loading="lazy"
    referrerpolicy="no-referrer">
  </iframe>

  <p>
    <a href="https://maps.example.org/place/learning-center">
      Mở bản đồ cơ sở học tập trên trang bản đồ
    </a>
  </p>
</section>
~~~

Địa chỉ và URL ở trên là **dữ liệu minh họa**, không được dùng thay địa chỉ thật của một cơ sở. Điều quan trọng là:

1. `title` đặt **tên cho iframe**, ví dụ “Bản đồ vị trí cơ sở học tập”, không chỉ “iframe” hoặc “Nội dung”.
2. `h2` và đoạn địa chỉ **bên ngoài iframe** cho biết mục đích nội dung ngay cả khi bản đồ không hiển thị.
3. Liên kết có `href` thật là phương án đi đến nguồn trên trang khác; đặt tên rõ để hiểu khi đọc tách riêng.
4. Nếu iframe có những điều khiển tương tác, cần thử **Tab, Shift+Tab, Enter, Escape** theo hành vi phù hợp và bảo đảm người dùng có thể thoát khỏi vùng điều khiển; điều này phụ thuộc cả mã của nhà cung cấp.

Không phải mọi iframe đều cần một `aria-label` nếu đã có `title` phù hợp. Tránh đặt hai tên mâu thuẫn, vì có thể làm tên do công nghệ hỗ trợ đọc khác điều người nhìn thấy.

### Nội dung đặt giữa thẻ iframe không phải fallback đáng tin cậy cho mọi lỗi

Ví dụ:

~~~html
<iframe src="https://widget.example.org/embed"
        title="Công cụ minh họa">
  Trình duyệt không hỗ trợ iframe.
</iframe>
~~~

Văn bản con này không được bảo đảm xuất hiện khi **trình duyệt vẫn hỗ trợ iframe nhưng máy chủ từ chối nhúng, tệp lỗi hoặc mạng mất kết nối**. Vì thế, nếu thông tin là quan trọng, hãy tạo nội dung dự phòng **bên ngoài iframe**:

~~~html
<p>
  Nếu bản minh họa không hiển thị, hãy
  <a href="https://widget.example.org/view">
    mở nội dung minh họa trên trang của nhà cung cấp
  </a>.
</p>
~~~

Tuy nhiên, liên kết bên ngoài iframe cũng có thể không hoạt động nếu chính máy chủ đó gặp lỗi. Với thông tin thiết yếu, cần **văn bản hoặc dữ liệu HTML tương đương trên trang cha**, chứ không chỉ dẫn người dùng đi đến cùng một dịch vụ bị lỗi.

## 13. Tốc độ tải và progressive enhancement

Nội dung nhúng thường kéo theo tải thêm HTML, script, stylesheet, ảnh, video hoặc font từ bên thứ ba. Điều đó có thể ảnh hưởng tốc độ, quyền riêng tư và mức dùng tài nguyên.

~~~html
<iframe
  src="https://video.example.org/embed/lesson"
  title="Video hướng dẫn HTML"
  width="800"
  height="450"
  loading="lazy"
  allow="fullscreen; picture-in-picture"
  referrerpolicy="strict-origin-when-cross-origin">
</iframe>
~~~

`loading="lazy"` gợi ý trì hoãn tải iframe đến khi người dùng tiến gần vùng nội dung; nhưng **không phải cơ chế xin phép tải tài nguyên bên thứ ba** và không đảm bảo không có request nào xảy ra. Nếu sản phẩm cần cơ chế đồng ý trước khi tải nội dung bên thứ ba, hãy thiết kế **một bước tương tác riêng** theo yêu cầu cụ thể, không dựa hoàn toàn vào `loading`.

### Để khung không chiếm quá nhiều chiều ngang

~~~css
.embed {
  width: 100%;
  max-width: 800px;
  aspect-ratio: 16 / 9;
  border: 0;
}
~~~

~~~html
<iframe
  class="embed"
  src="https://video.example.org/embed/lesson"
  title="Video hướng dẫn HTML"
  loading="lazy"
  allow="fullscreen">
</iframe>
~~~

Mã CSS ở trên là một gợi ý bố cục; có thể thêm `width`/`height` trong HTML để dành chỗ trước khi stylesheet tải, hoặc dùng container có kích thước ổn định. Không để iframe che mất nội dung khác trên màn hình nhỏ.

### Nội dung cốt lõi phải tồn tại ngoài iframe

Ví dụ một bài học dùng video như phương tiện tăng cường:

~~~html
<article>
  <h2>Tạo tài liệu HTML đầu tiên</h2>
  <p>
    Đầu tiên, khai báo doctype; tiếp theo tạo html, head và body.
    Đặt tiêu đề trang trong head, đặt nội dung đọc được trong body.
  </p>

  <ol>
    <li>Khai báo doctype để dùng chế độ hiển thị chuẩn.</li>
    <li>Đặt title và charset trong head.</li>
    <li>Đặt main, h1 và đoạn văn trong body.</li>
  </ol>

  <iframe
    src="https://video.example.org/embed/html-first-page"
    title="Video minh họa tạo trang HTML"
    width="800"
    height="450"
    loading="lazy"
    allow="fullscreen"
    referrerpolicy="no-referrer">
  </iframe>

  <p>
    <a href="https://video.example.org/watch/html-first-page">
      Xem video hướng dẫn HTML trên trang nhà cung cấp
    </a>
  </p>
</article>
~~~

Khi iframe bị chặn bởi CSP, mạng lỗi hoặc nhà cung cấp ngừng hoạt động, **đoạn văn và danh sách vẫn còn**. Khi CSS hoặc JavaScript bị lỗi, các heading, danh sách và liên kết được trình duyệt đọc từ HTML ban đầu. Video có thể không xem được, nhưng **ý chính của bài học không bị mất**.

## 14. Quy trình kiểm tra iframe theo từng tầng

Khi một iframe không hoạt động, đừng vội thêm mọi directive vào `allow`. Hãy xác định tầng nào gây lỗi.

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra phù hợp |
| --- | --- | --- |
| Khung trắng hoặc thông báo từ chối hiển thị | Trang con chặn nhúng bằng `frame-ancestors`/`X-Frame-Options`. | Xem Console, Network và header trả về của tài liệu nhúng. |
| Trang cha không tải được một origin | CSP `frame-src` của trang cha chặn. | Xem lỗi CSP và cấu hình máy chủ của trang cha. |
| Camera không bật trong ứng dụng nhúng | Thiếu `allow`, header Permissions Policy chặn, người dùng từ chối hoặc thiếu HTTPS. | Kiểm tra từng tầng chính sách và quyền thiết bị; thử khi người dùng chủ động bật. |
| Video không thể toàn màn hình | Thiếu quyền fullscreen hoặc UI/provider/browser hạn chế. | Kiểm tra `allow`, chính sách và hỗ trợ của browser. |
| Nhà cung cấp báo thiếu referrer | `referrerpolicy="no-referrer"` hoặc cấu hình riêng tư xung đột yêu cầu. | Xem Request Headers và hợp đồng tích hợp; không chuyển ngay sang `unsafe-url`. |
| Iframe hoạt động ở desktop nhưng chậm trên di động | Tải nhiều tài nguyên, khung lớn, mạng chậm, lazy-load. | Kiểm tra Network/Performance, kích thước và phương án dự phòng. |
| Ứng dụng nhúng chạy script nhưng form không gửi | Token `sandbox` thiếu `allow-forms` hoặc cơ chế khác ngăn gửi. | Kiểm tra sandbox, yêu cầu chức năng, Network và Console. |
| Trình đọc màn hình báo iframe không rõ tên | `title` thiếu/mơ hồ. | Kiểm tra accessible name và tên gợi ý cụ thể. |
| Có địa chỉ trong query bị gửi sang dịch vụ ngoài | URL `src` chứa dữ liệu hoặc `Referer` gửi quá nhiều. | Phân biệt URL request và header `Referer`; sửa thiết kế dữ liệu/chính sách. |

### Bước 1: kiểm tra DOM và thuộc tính

Mở **Developer Tools → Elements**, tìm `iframe`:

- `src` có đúng URL nhúng được phép và đang sử dụng HTTPS không?
- `title` có mô tả đúng mục đích không?
- `allow` có đúng các directive cần thiết không, có origin phù hợp không?
- `referrerpolicy` có phản ánh yêu cầu riêng tư không?
- `sandbox` có hạn chế chức năng mà widget cần không?
- Có kích thước đủ để người dùng thấy và thao tác không?

### Bước 2: kiểm tra Network và các response header

Mở **Developer Tools → Network**, tải lại trang và xem yêu cầu tới URL iframe:

1. URL yêu cầu có dữ liệu nhạy cảm trong query không?
2. Request Headers có `Referer` không? Nếu có, là origin hay URL đầy đủ?
3. Máy chủ trả status nào và có chuyển hướng đến origin khác không?
4. Phản hồi có CSP, X-Frame-Options hoặc chính sách khác ngăn nhúng không?
5. Trang cha có `Permissions-Policy` hoặc `frame-src` giới hạn trường hợp này không?

Không xem request/response header qua hình chụp rồi khẳng định tất cả dữ liệu riêng tư đều đã được bảo vệ; còn cookie, request con, script và các cơ chế khác có thể hoạt động riêng.

### Bước 3: kiểm tra quyền tính năng

Nếu iframe dùng camera/microphone/geolocation, hãy:

- Thử tính năng trong ngữ cảnh HTTPS được hỗ trợ.
- Xác nhận nhà cung cấp thật sự gọi API, không chỉ hiển thị nút minh họa.
- Kiểm tra thông báo cấp quyền của trình duyệt và hành vi khi người dùng chọn **Từ chối**.
- So sánh việc có và không có directive `allow` tương ứng trong môi trường kiểm thử được phép.
- Kiểm tra cả chính sách cấp trên, vì `allow` không tự vượt qua header hoặc sandbox.

### Bước 4: kiểm tra trợ năng và tải lỗi

- Dùng **Tab** để đi vào các điều khiển iframe, xác định có thể điều hướng ra ngoài.
- Quan sát **tên dễ tiếp cận** của iframe trong bảng Accessibility hoặc trình đọc màn hình.
- Chặn URL nhúng hoặc giả lập mạng chậm để xem nội dung bên ngoài iframe còn có ý nghĩa không.
- Tắt JavaScript/CSS của trang cha trong môi trường thử nghiệm; xác định heading, đoạn văn và liên kết chính vẫn còn.

## 15. Ví dụ trang hoàn chỉnh với chính sách có chủ đích

Ví dụ sau là một bài hướng dẫn HTML có video nhúng. Video chỉ cần chức năng toàn màn hình và picture-in-picture nếu được hỗ trợ; nó **không cần camera, microphone hoặc vị trí của người dùng**.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hướng dẫn cấu trúc tài liệu HTML</title>
    <style>
      .lesson-embed {
        display: block;
        width: 100%;
        max-width: 800px;
        aspect-ratio: 16 / 9;
        border: 0;
      }
    </style>
  </head>
  <body>
    <main>
      <article>
        <h1>Hướng dẫn cấu trúc tài liệu HTML</h1>
        <p>
          Mỗi tài liệu có vùng head cho siêu dữ liệu và body cho nội dung.
          Main chứa nội dung chính mà người dùng cần đọc.
        </p>

        <h2>Các thành phần cơ bản</h2>
        <ol>
          <li>Đặt doctype ở đầu tài liệu.</li>
          <li>Thêm html với lang phù hợp.</li>
          <li>Thêm head với charset và title.</li>
          <li>Thêm body với main, h1 và nội dung học tập.</li>
        </ol>

        <h2>Video minh họa</h2>
        <p>Video bổ sung cách thực hiện bốn bước trên.</p>
        <iframe
          class="lesson-embed"
          src="https://video.example.org/embed/html-structure"
          title="Video minh họa cấu trúc tài liệu HTML"
          width="800"
          height="450"
          loading="lazy"
          allow="fullscreen; picture-in-picture"
          referrerpolicy="strict-origin-when-cross-origin">
        </iframe>

        <p>
          <a href="https://video.example.org/watch/html-structure">
            Mở video cấu trúc HTML trên trang nhà cung cấp
          </a>
        </p>
      </article>
    </main>
  </body>
</html>
~~~

Lý do lựa chọn:

- **`title`:** nêu đúng mục đích iframe, không để “Video” chung chung.
- **`allow`:** chỉ xin hai khả năng phục vụ video nếu trình duyệt và nhà cung cấp hỗ trợ; không cấp camera/microphone/geolocation.
- **`referrerpolicy`:** dùng chính sách mặc định thường thấy, chỉ gửi origin cho yêu cầu sang origin khác qua HTTPS; nếu bài học yêu cầu riêng tư cao hơn, có thể cân nhắc `no-referrer` và kiểm tra tích hợp.
- **`loading="lazy"`:** gợi ý tải khung khi cần, không thay thế cơ chế consent.
- **Nội dung HTML:** ý chính và bốn bước có trong đoạn văn và danh sách; iframe không phải nơi duy nhất người học tiếp cận kiến thức.
- **Liên kết dự phòng:** người dùng có thể mở nguồn ngoài iframe nếu chính sách trang chặn nhúng, với điều kiện nhà cung cấp vẫn hoạt động.

Không sao chép các URL `example.org` vào sản phẩm thật rồi kỳ vọng video xuất hiện. Hãy dùng URL nhúng và chính sách được nhà cung cấp công bố, kiểm tra quyền trước khi đưa lên môi trường công khai.

## 16. Sai lầm thường gặp

| Sai lầm | Vì sao có vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| `allow="camera; microphone; geolocation; autoplay"` cho mọi iframe. | Cấp quá nhiều khả năng so với mục đích, làm tăng rủi ro riêng tư. | Cấp theo từng use case đã xác minh. |
| Nghĩ `allow="camera"` chắc chắn bật webcam. | Vẫn bị giới hạn bởi HTTPS, policy cấp trên, thiết bị và quyền người dùng. | Kiểm tra toàn bộ tầng chính sách và thao tác xin quyền. |
| Dùng `allow` để cố vượt `frame-ancestors`. | Hai chính sách giải quyết hai việc khác nhau. | Dùng endpoint embed được nhà cung cấp cho phép. |
| Đặt `referrerpolicy="unsafe-url"` để sửa mọi lỗi tích hợp. | Có thể lộ đường dẫn/query, cả trong tình huống hạ mức an toàn. | Xác định nhà cung cấp cần thông tin gì, ưu tiên origin hoặc no-referrer. |
| Nghĩ `no-referrer` che được token trong `src`. | URL iframe vẫn được gửi nguyên đến máy chủ đích. | Không đặt bí mật trong URL nhúng. |
| Dùng cú pháp header `camera=(self ...)` nguyên trong `allow`. | Sai loại cú pháp, có thể bị bỏ qua. | Dùng cú pháp iframe `allow="camera https://..."`. |
| Bỏ `title` hoặc dùng `title="iframe"`. | Trình đọc màn hình khó xác định mục đích khung. | Đặt tên cụ thể “Bản đồ vị trí…”, “Video hướng dẫn…”. |
| Chỉ đặt văn bản fallback trong thẻ `iframe`. | Không bảo đảm hiển thị khi nguồn lỗi nhưng trình duyệt vẫn hỗ trợ iframe. | Đặt liên kết và nội dung cốt lõi bên ngoài iframe. |
| Áp `sandbox=""` rồi tự cho rằng widget vẫn hoạt động. | Chặn nhiều khả năng script, form, điều hướng. | Thử và nới đúng token tối thiểu nếu cần. |
| Dùng `allow-scripts allow-same-origin` như giải pháp cách ly an toàn cho mã cùng origin không đáng tin. | Có thể làm suy yếu bảo vệ sandbox. | Cách ly nguồn và thiết kế lại mức tin cậy. |
| Chỉ kiểm tra thấy iframe hiện hình trên desktop. | Có thể lỗi bàn phím, mobile, quyền thiết bị hoặc mạng chậm. | Kiểm tra trợ năng, quyền, network và fallback. |
| Nghĩ `loading="lazy"` đồng nghĩa người dùng đồng ý cho bên thứ ba tải dữ liệu. | Lazy-load chỉ là gợi ý về tải. | Thiết kế consent riêng khi cần. |

## 17. Bài tập thực hành

### Bài 1 — Chọn quyền cho video bài học

Một trang công khai nhúng **video đã ghi sẵn** từ `https://video.example.org/embed/lesson-1`. Người dùng cần phát video, có thể toàn màn hình hoặc picture-in-picture khi trình duyệt hỗ trợ. Video **không yêu cầu** camera, microphone hoặc vị trí.

Hãy viết iframe có `title` rõ, `width="800"`, `height="450"`, `loading="lazy"`, `referrerpolicy="strict-origin-when-cross-origin"` và `allow` chỉ liệt kê khả năng cần thiết. Giải thích tại sao không thêm `camera` hoặc `geolocation`.

### Bài 2 — Phân tích `allow` và giới hạn của nó

Cho:

~~~html
<iframe
  src="https://meeting.example.org/room/demo"
  title="Phòng họp"
  allow="camera; microphone">
</iframe>
~~~

Trang cha được máy chủ trả:

~~~http
Permissions-Policy: camera=(), microphone=(self "https://meeting.example.org")
~~~

Giả sử iframe và người dùng đều có điều kiện HTTPS và phần cứng cần thiết. Camera trong iframe có thể hoạt động chỉ nhờ `allow="camera"` hay không? Với microphone, vì sao `allow` vẫn chưa phải lời hứa sẽ dùng được? Nêu hai điều kiện ngoài thuộc tính iframe cần kiểm tra.

### Bài 3 — So sánh chính sách referrer

Trang cha:

~~~text
https://hoc.example.org/bai-hoc/html?ma-lop=ABC
~~~

Iframe cần tải:

~~~text
https://video.example.org/embed/abc
~~~

Hãy nêu giá trị `Referer` dự kiến (hoặc vắng mặt) tương ứng với:

1. `referrerpolicy="no-referrer"`.
2. `referrerpolicy="origin"`.
3. `referrerpolicy="strict-origin-when-cross-origin"`.
4. `referrerpolicy="unsafe-url"`.

Với trang có tham số `ma-lop` không muốn tiết lộ, nên cân nhắc lựa chọn nào và vì sao?

### Bài 4 — Phân biệt ba cơ chế

Ghép cơ chế với chức năng:

- A. `iframe allow`.
- B. `iframe referrerpolicy`.
- C. `iframe sandbox`.
- D. `CSP frame-src` của trang cha.
- E. `CSP frame-ancestors` của trang con.

Các chức năng: (1) giới hạn nguồn có thể tải làm iframe; (2) kiểm soát tính năng như camera/fullscreen; (3) quyết định mức gửi referrer; (4) hạn chế script/form/điều hướng của nội dung nhúng; (5) quy định trang nào được phép nhúng tài liệu này.

### Bài 5 — Sửa iframe quá nhiều quyền và thiếu fallback

Đoạn mã:

~~~html
<iframe
  src="https://video.example.org/embed/html"
  allow="camera; microphone; geolocation; autoplay; fullscreen"
  referrerpolicy="unsafe-url">
  Không hiển thị được video.
</iframe>
~~~

Giả sử đây chỉ là **video giới thiệu HTML đã ghi**, không cần camera, microphone, geolocation và autoplay. Hãy sửa để có tiêu đề iframe, quyền tối thiểu, referrer ít tiết lộ hơn, kích thước hợp lý, một liên kết mở video ngoài iframe và đoạn văn nói rõ nội dung video.

### Bài 6 — Kiểm tra quyền riêng tư khi iframe lỗi

Một widget có URL:

~~~text
https://widget.example.org/embed?session_token=ABC123
~~~

Trang cha viết `referrerpolicy="no-referrer"` nhưng chủ trang vẫn lo bị lộ token. Hãy giải thích vì sao `no-referrer` không xử lý rủi ro này, nêu ít nhất ba biện pháp thiết kế an toàn hơn và chỉ ra cách kiểm tra trong Network.

### Bài 7 — Thiết kế trang vẫn dùng được khi nguồn nhúng bị chặn

Viết một tài liệu HTML tiếng Việt có:

- `<!doctype html>`, `html lang="vi"`, `meta charset` và `title`.
- `main`, `h1` “Học cấu trúc HTML”, một đoạn giới thiệu.
- Danh sách `ol` có ba bước tạo trang: doctype; head với title/charset; body với main/h1.
- Iframe minh họa video từ `https://video.example.org/embed/first-html` có `title`, `allow="fullscreen"`, `referrerpolicy="no-referrer"`, `loading="lazy"`.
- Một liên kết mở video ở `https://video.example.org/watch/first-html`.

Giải thích phần nào còn đọc/điều hướng được khi iframe, CSS hoặc JavaScript không hoạt động.

### Đáp án tự đối chiếu

**Bài 1:**

~~~html
<iframe
  src="https://video.example.org/embed/lesson-1"
  title="Video bài học HTML số một"
  width="800"
  height="450"
  loading="lazy"
  allow="fullscreen; picture-in-picture"
  referrerpolicy="strict-origin-when-cross-origin">
</iframe>
~~~

Camera, microphone và geolocation không cần thiết cho video ghi sẵn, nên không cấp các khả năng đó. Tính năng hiển thị thực tế còn phụ thuộc trình duyệt và nhà cung cấp.

**Bài 2:** Camera **không** được tự mở chỉ nhờ `allow` vì header `camera=()` đã chặn ở cấp trên. Microphone được header cân nhắc cho origin `https://meeting.example.org` và iframe đã liệt kê `microphone`, nhưng vẫn cần người dùng cho phép, API hỗ trợ trong môi trường an toàn, thiết bị có microphone và ứng dụng hoạt động phù hợp. Hai điều kiện ngoài `allow` có thể nêu là **quyền người dùng** và **HTTPS/thiết bị hỗ trợ**.

**Bài 3:** Với HTTPS khác origin: (1) `no-referrer`: không có `Referer`; (2) `origin`: `https://hoc.example.org/`; (3) `strict-origin-when-cross-origin`: `https://hoc.example.org/`; (4) `unsafe-url`: `https://hoc.example.org/bai-hoc/html?ma-lop=ABC`. Nếu `ma-lop` không nên chia sẻ, ưu tiên `no-referrer` khi tích hợp cho phép, hoặc `origin` nếu nhà cung cấp cần biết tên miền nguồn; tránh `unsafe-url`. Đồng thời không đặt dữ liệu thật sự bí mật trong URL trang.

**Bài 4:** A → (2); B → (3); C → (4); D → (1); E → (5).

**Bài 5:** Một cách sửa:

~~~html
<section>
  <h2>Video giới thiệu HTML</h2>
  <p>Video minh họa cách bắt đầu một tài liệu có head và body.</p>

  <iframe
    src="https://video.example.org/embed/html"
    title="Video minh họa cấu trúc tài liệu HTML"
    width="800"
    height="450"
    loading="lazy"
    allow="fullscreen; picture-in-picture"
    referrerpolicy="strict-origin-when-cross-origin">
  </iframe>

  <p>
    <a href="https://video.example.org/watch/html">
      Mở video giới thiệu HTML trên trang nhà cung cấp
    </a>
  </p>
</section>
~~~

Nếu sản phẩm yêu cầu nghiêm ngặt hơn về việc gửi nguồn tham chiếu, có thể dùng `no-referrer`. Văn bản và liên kết **nằm ngoài iframe** nên vẫn xuất hiện khi nguồn nhúng bị chặn.

**Bài 6:** `referrerpolicy="no-referrer"` chỉ giảm thông tin từ `Referer`; `session_token=ABC123` là **một phần của chính URL nguồn** mà trình duyệt phải gửi tới máy chủ widget. Các biện pháp tốt hơn gồm: không đặt token bí mật trong URL; sử dụng luồng xác thực chính thức phía máy chủ; áp dụng token ngắn hạn/phạm vi tối thiểu nếu có thiết kế được duyệt và không có lựa chọn phù hợp hơn; không xuất bản dữ liệu nhạy cảm trong HTML công khai; giới hạn nhà cung cấp/origin tin cậy và kiểm tra chính sách chia sẻ dữ liệu. Trong Network, xem **Request URL** để biết token có hiện diện, tách biệt với **Request Headers → Referer**.

**Bài 7:** Một lời giải:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Học cấu trúc HTML</title>
  </head>
  <body>
    <main>
      <h1>Học cấu trúc HTML</h1>
      <p>Trang HTML gồm metadata trong head và nội dung chính trong body.</p>

      <ol>
        <li>Đặt doctype ở đầu tài liệu.</li>
        <li>Viết head với title và charset.</li>
        <li>Viết body với main và h1.</li>
      </ol>

      <iframe
        src="https://video.example.org/embed/first-html"
        title="Video minh họa tạo trang HTML đầu tiên"
        width="800"
        height="450"
        loading="lazy"
        allow="fullscreen"
        referrerpolicy="no-referrer">
      </iframe>

      <p>
        <a href="https://video.example.org/watch/first-html">
          Mở video tạo trang HTML trên website nhà cung cấp
        </a>
      </p>
    </main>
  </body>
</html>
~~~

Không có iframe, đoạn giới thiệu và `ol` vẫn truyền đạt các bước; liên kết có `href` thật vẫn có thể được kích hoạt (miễn đích còn hoạt động). CSS/JavaScript của trang cha không phải điều kiện để tồn tại heading, danh sách hay liên kết.

## 18. Nguồn tham khảo kỹ thuật

Khi triển khai với trình duyệt hoặc nhà cung cấp mới, đối chiếu tài liệu cập nhật và kiểm thử trên môi trường thật:

- [MDN — phần tử iframe](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe): thuộc tính, sandbox, referrerpolicy và các hạn chế nhúng.
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): cách header HTTP và iframe `allow` phối hợp, cú pháp allowlist.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): ý nghĩa các giá trị và tác động đến header `Referer`.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): cơ chế hạn chế nội dung tải và chính sách từ máy chủ.

## Ghi nhớ

- **`allow`** quy định Permissions Policy cho iframe; chỉ khai báo các tính năng thực sự cần. Nó **không vượt qua** header/chính sách cấp trên, cũng không thay thế quyền do người dùng cấp.
- **`referrerpolicy`** điều chỉnh thông tin trang nguồn có thể được gửi qua header `Referer` khi tải iframe. `no-referrer` không che URL `src`, IP, cookie hoặc mọi hoạt động theo dõi.
- **`sandbox`** giới hạn hành vi tài liệu nhúng; `CSP frame-src` kiểm soát nguồn cha được tải, còn `frame-ancestors`/`X-Frame-Options` giúp trang con quyết định ai được nhúng mình. Các cơ chế này **khác nhiệm vụ**.
- Với camera, microphone, vị trí hoặc quyền clipboard, cần kiểm tra origin, HTTPS, chính sách kế thừa, khả năng trình duyệt, thiết bị và sự chấp thuận của người dùng.
- Iframe cần **`title` cụ thể, kích thước phù hợp, điều hướng bàn phím** và kiểm thử khi nguồn bị chặn. Văn bản quan trọng, cấu trúc nội dung và liên kết dự phòng nên nằm **ngoài iframe** để trang vẫn hữu ích khi tài nguyên tải chậm hoặc gặp lỗi.
