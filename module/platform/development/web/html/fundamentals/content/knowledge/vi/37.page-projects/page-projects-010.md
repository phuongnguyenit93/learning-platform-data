# Thử trang với mạng chậm và tài nguyên bị lỗi

Trong chương **Mẫu trang và thực hành** của học phần **WEB_HTML**, chúng ta sẽ biến một yêu cầu quen thuộc thành bài kiểm thử cụ thể: **trang HTML vẫn có nội dung và đường thao tác quan trọng khi mạng tải chậm, ảnh hỏng, stylesheet không tới, JavaScript lỗi hoặc API không trả dữ liệu**.

Một trang trông hoàn hảo trên máy phát triển kết nối nhanh chưa chắc hoạt động tốt trên điện thoại dùng mạng yếu. Trình duyệt có thể nhận được HTML trước, nhưng ảnh tải dở, CSS chưa có, JavaScript chưa khởi tạo hoặc một request bị chặn. Người dùng có thể bắt đầu đọc, Tab qua liên kết và nhập biểu mẫu **trước khi toàn bộ tài nguyên hoàn tất**. Nếu nội dung cốt lõi bị JavaScript tạo muộn hoặc bị overlay che kín, trải nghiệm có thể thất bại dù server đã gửi phần HTML cần thiết.

**WEB_HTML** hướng tới tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với tiêu đề, cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Bài này tập trung vào **thử nghiệm thực tế và cách sửa nguyên nhân**, không chỉ trình bày lý thuyết về tải mạng.

**Tình huống xuyên suốt:** nhóm phát triển một trang giới thiệu bài học HTML. Trang có tiêu đề, nội dung, mục lục, hình minh họa, liên kết bài kế tiếp, biểu mẫu phản hồi và ô kiểm tra tin cập nhật qua API. Mục tiêu là:

- **Luôn đọc được bài học và dùng được liên kết nội trang** khi HTML đã được nhận, kể cả CSS/JS/ảnh không tải.
- **Biểu mẫu native vẫn có đường gửi** tới endpoint có thật; nếu server hoặc mạng không khả dụng, thông báo/phản hồi phải trung thực, không tuyên bố đã lưu.
- **Tin cập nhật qua API là phần nâng cấp**. Lỗi API không xóa bài học hoặc khiến toàn trang hiện spinner vô hạn.
- **Không gán thời gian tải giả** hoặc “thành công” khi request chưa có kết quả được xác minh.

> Các URL `/api/tin-moi`, `/phan-hoi`, `/bai-hoc/102` và tệp `/media/so-do-dom.png` trong bài là **giao diện/đường dẫn minh họa**. Chúng chỉ hoạt động trọn vẹn khi dự án thử nghiệm triển khai đúng tài nguyên và endpoint tương ứng. Bài học cung cấp mã mẫu, không tự tạo máy chủ, API hoặc tài nguyên ngoài tệp đang soạn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định nội dung và tác vụ **cốt lõi** phải hiện từ HTML ban đầu.
2. Dùng **DevTools Network** để làm chậm kết nối, chặn tài nguyên, phân biệt request thất bại với request chậm.
3. Kiểm tra khác biệt giữa **Disable cache**, **Offline**, **Request blocking**, HTTP 404/500 và lỗi script.
4. Đọc Request URL, Status, Initiator, Timing, Waterfall, Response và lỗi Console để tìm nguyên nhân.
5. Thử riêng các lỗi **CSS, JavaScript, font, ảnh, video/audio, API và tài liệu HTML chính**.
6. Hiểu vai trò của parser, DOM, render-blocking CSS, `defer`, `async` và module scripts đối với thứ tự sẵn sàng.
7. Kiểm tra hình ảnh bằng `alt`, kích thước `width/height`, nội dung chú thích và nội dung không phụ thuộc ảnh.
8. Thiết kế link/form/native controls và trạng thái tải/lỗi/trình tự thử lại có thể nhận biết.
9. Lập **ma trận kiểm thử có đầu vào, thao tác, quan sát và kết quả kỳ vọng**, thay vì chỉ đánh dấu “trang mở được”.
10. Xây một trang HTML mẫu và thực hiện các kịch bản lỗi có chủ đích để phát hiện điểm yếu.
11. Phân biệt bằng chứng trong browser với kết quả backend và giới hạn offline.

## 1. Định nghĩa “trang vẫn dùng được” trước khi kiểm thử

Một trang chịu lỗi không có nghĩa **mọi tính năng luôn hoạt động ngoại tuyến**. Nếu kết nối tới server mất hoàn toàn, trang đích chưa được cache hoặc server chưa xử lý POST, HTML không thể tạo ra dữ liệu hay lưu phản hồi một cách thần kỳ.

Thay vì yêu cầu mơ hồ “trang phải nhanh và không lỗi”, hãy đặt điều kiện kiểm thử được:

| Loại yêu cầu | Câu hỏi kiểm chứng | Dấu hiệu đạt |
| --- | --- | --- |
| **Nội dung** | HTML đã tới thì tiêu đề, đoạn giới thiệu và tài liệu chính có thể đọc không? | Nội dung nằm trong response/DOM ban đầu, không chờ API chỉ để xuất hiện. |
| **Điều hướng** | Khi JS không chạy, liên kết bài tiếp theo còn đường đi không? | Có `<a href>` thật và URL được máy chủ phục vụ khi còn kết nối. |
| **Biểu mẫu** | Nếu script phụ lỗi, có thể kích hoạt luồng gửi HTML không? | Có `form action/method`, trường `name`, label và submitter native. |
| **Ảnh** | Khi ảnh bị chặn, người dùng có hiểu thông tin chính không? | Ảnh có `alt` phù hợp, nội dung thiết yếu vẫn ở dạng chữ/HTML. |
| **CSS** | Khi stylesheet ngoài thất bại, bố cục đọc và thứ tự focus có còn hợp lý không? | Thứ tự DOM, heading, link và form vẫn có ngữ nghĩa. |
| **JavaScript** | Khi module chậm hoặc 404, giao diện có bị che/trống không? | Phần chính còn nguyên; nút chỉ có JS không giả vờ dùng được. |
| **API** | Khi API lỗi, người dùng biết phần nào lỗi và làm gì tiếp? | Thông báo chữ đúng phạm vi; có đường thử lại an toàn/URL dự phòng. |
| **Bàn phím** | Người dùng Tab, Enter, Space và theo skip link được không? | Native controls có thứ tự và tên phù hợp; focus nhìn thấy khi CSS áp dụng. |

**Quan trọng:** “nội dung có thể đọc” và “request hoàn tất” là hai tiêu chí khác nhau. Một hình lớn có thể tải 20 giây, nhưng người dùng vẫn phải đọc được tiêu đề và hướng dẫn ngay khi các phần HTML tương ứng đã có.

## 2. Phân loại lỗi: chậm, không tới, sai nội dung và bị hủy

Khi nhìn màn hình trắng, cần biết nguyên nhân thuộc nhóm nào:

| Nhóm | Ví dụ | Điều nên tìm |
| --- | --- | --- |
| **Độ trễ cao** | Request tồn tại nhưng chưa có response trong vài giây. | Network Timing, Waiting/TTFB, tải ảnh/JS còn pending. |
| **Băng thông thấp** | HTML nhanh nhưng ảnh lớn tải kéo dài. | Transferred/Size, Waterfall, loại tệp, kích thước. |
| **Request bị chặn** | DevTools Request blocking chặn `/assets/app.js`. | Status bị chặn, Console/Network error, tính năng JS không bật. |
| **HTTP lỗi** | URL ảnh trả 404 hoặc API trả 503. | Status, Response và URL thực; không gọi chung là mất mạng. |
| **DNS/TLS/kết nối thất bại** | Trình duyệt không tới được server. | Lỗi mạng, không có HTTP response thành công. |
| **CORS/chính sách bảo mật** | Fetch bị từ chối truy cập response hoặc CSP chặn script. | Console thông báo chính sách, Network và response headers khi có. |
| **Dữ liệu không hợp lệ** | API trả 200 nhưng JSON sai cấu trúc. | Response body, parser error, validation dữ liệu. |
| **JavaScript throw** | Module tải 200 nhưng lỗi trước khi gắn handler. | Console stack trace; trang có giữ baseline không? |
| **Cache/service worker** | Browser lấy bản cũ dù server đã đổi. | Size “from cache”/service worker, cache policy, trạng thái offline. |

**Không đồng nhất** request bị chặn trong DevTools với máy chủ thực sự trả 404. Cũng không đồng nhất `navigator.onLine === true` với API chắc chắn hoạt động.

## 3. Đọc sơ đồ tải tài nguyên của một trang

Một tài liệu có thể tải tài nguyên theo dòng sau:

```text
Navigation GET /bai-hoc/101
          |
          v
   Nhận HTML từng phần
          |
          +--> HTML parser tạo DOM cho nội dung đã đọc
          |
          +--> Phát hiện stylesheet /assets/enhance.css
          |           |
          |           +--> CSS có thể ảnh hưởng thời điểm render
          |
          +--> Phát hiện <img src="/media/so-do-dom.png">
          |           |
          |           +--> Ảnh có thể tải sau nội dung chữ
          |
          +--> Phát hiện <script type="module" ...>
          |           |
          |           +--> Tải module/phụ thuộc và khởi tạo tiện ích
          |
          +--> DOM đã phân tích
                      |
                      +--> Link/form native có cơ chế riêng
                      |
                      +--> JS có thể fetch GET /api/tin-moi
                                   |
                                   +--> Thành công: cập nhật vùng phụ
                                   |
                                   +--> Lỗi: báo lỗi, giữ nội dung
```

Sơ đồ là mô hình khái quát; **trình duyệt có parser, preload scanner, lịch ưu tiên tài nguyên và cơ chế render riêng**. Thứ tự network/request có thể chồng lấn, không phải một chuỗi tuần tự tuyệt đối.

### Phân biệt ba mốc thường gặp

- **HTML response/first bytes:** browser bắt đầu nhận tài liệu; nội dung có thể xuất hiện từng phần khi được phân tích và render.
- **`DOMContentLoaded`:** HTML ban đầu đã được phân tích, các script defer/module cần thiết theo quy tắc đã thực thi; không đồng nghĩa mọi ảnh đã tải.
- **`load`:** thường chờ các tài nguyên phụ thuộc sự kiện load thích hợp, nhưng không có nghĩa mọi request do script khởi tạo trong tương lai đã xong.

Nếu ảnh bị chặn mà bài học vẫn đọc được, đó có thể là **kết quả đạt mục tiêu**, dù Console hoặc Network báo lỗi tài nguyên. Không đánh giá chất lượng chỉ bằng số mục màu đỏ trong DevTools; phải gắn mỗi lỗi với hậu quả tới người dùng.

## 4. Chuẩn bị môi trường kiểm thử có thể lặp lại

Trước khi thử:

1. Dùng một bản **staging/test** hoặc bản chạy tại máy để không ảnh hưởng dữ liệu người dùng thật.
2. Có ít nhất một trang HTML với **nội dung cốt lõi**, một ảnh, một stylesheet hoặc tiện ích JS tùy chọn, một liên kết và một form.
3. Chuẩn bị một địa chỉ API GET hoặc mock server mà bạn có thể tạo response thành công, lỗi và chậm.
4. Dùng **dữ liệu giả**, tránh mật khẩu, token và thông tin cá nhân trong báo cáo Network.
5. Ghi rõ trình duyệt, phiên bản, hệ điều hành, loại thiết bị/viewport và điều kiện mạng mô phỏng.
6. Kiểm tra trước khi test rằng đường link, ảnh và API thật sự tồn tại khi không bị chặn.
7. Nếu muốn thử lần tải đầu, kiểm soát cache; nếu muốn thử người dùng quay lại, giữ cache theo kịch bản.

### Vì sao cần một đường baseline?

Nếu API chưa được triển khai, việc nhận 404 ở chế độ mạng thường **không phải bằng chứng mạng chậm làm ứng dụng hỏng**. Bạn cần:

- Một lần thử **bình thường** với môi trường đầy đủ tài nguyên.
- Một lần thử **được gây lỗi có chủ đích**, chỉ thay đúng yếu tố đang kiểm tra.
- Kết quả trước/sau để xác định lỗi xuất hiện vì yếu tố nào.

Nếu không có backend thật, hãy ghi **“chỉ kiểm tra HTML và đường tạo request”** thay vì đánh dấu thành công tác vụ gửi form.

## 5. DevTools Network: những cột phải biết đọc

Trong trình duyệt Chromium, mở DevTools → **Network** rồi tải lại trang. Các tên cột có thể khác theo phiên bản/client.

| Trường hoặc màn hình | Cần đọc gì? | Cạm bẫy |
| --- | --- | --- |
| **Name / Request URL** | Đúng tài nguyên nào đang được tải? | File cùng tên nhưng ở origin/path khác. |
| **Status** | 200, 304, 404, 429, 500, `(blocked)` hoặc lỗi mạng. | 304 không phải tài nguyên “hỏng”; cache có thể là kết quả hợp lệ. |
| **Type / MIME** | Document, stylesheet, script, image, fetch/XHR… | Browser có thể chặn khi server trả sai MIME và chính sách nghiêm. |
| **Initiator** | HTML parser, CSS, script hay nơi khác yêu cầu? | Không có nghĩa lỗi luôn nằm ở chính file được yêu cầu. |
| **Size / Transferred** | Dữ liệu chuyển qua mạng so với kích thước tài nguyên. | Cache/compression làm số liệu không tương đương trực tiếp. |
| **Timing** | Queueing, DNS, Connection, Waiting/TTFB, Download… khi hiển thị. | Cần kiểm tra từng pha, không lấy một con số làm nguyên nhân chung. |
| **Waterfall** | Request nào chờ, tải song song, kéo dài hoặc chặn giai đoạn quan trọng? | Sắp xếp không chỉ phản ánh quan hệ phụ thuộc. |
| **Headers** | URL/method, cache, content type, CSP, status và hướng redirect. | Không nhầm header request với header response. |
| **Response / Preview** | Body thực nhận được, thông báo lỗi hay JSON hợp lệ? | Response 200 vẫn có thể chứa dữ liệu sai. |

### Bật Preserve log khi điều hướng

Nếu bài có liên kết sang trang khác hoặc form native điều hướng, bật **Preserve log** để request không mất khỏi bảng khi tải tài liệu mới. Dùng tùy chọn giữ log Console nếu cần quan sát lỗi trong quá trình điều hướng.

### Disable cache không phải Offline

**Disable cache** (thường chỉ có hiệu lực khi DevTools mở trong trình duyệt đó) yêu cầu browser không dùng cache theo chế độ kiểm thử. Nó **không tự làm mạng chậm**. **Offline** chặn hoặc mô phỏng mất khả năng dùng mạng; dù vậy service worker hoặc cache có thể cung cấp một số nội dung trong cấu hình cụ thể.

### Chú ý request do extension/service worker

Extension trình duyệt hoặc service worker có thể can thiệp/đáp ứng request, khiến kết quả khác dự tính. Đừng vội xóa dữ liệu hay unregister service worker trên ứng dụng sản xuất; chỉ kiểm soát chúng trong môi trường thử được phép và ghi lại trạng thái.

## 6. Thử mạng chậm: bắt đầu từ tải lại tài liệu

Một quy trình:

1. Mở Network, chọn một preset làm chậm như **Slow 3G** hoặc profile tùy chỉnh.
2. Xác nhận throttling áp dụng cho tab/môi trường đang thử.
3. Nếu muốn thử **lần đầu truy cập**, bật Disable cache theo kịch bản.
4. Reload trang từ đầu thay vì chỉ bấm API trên trang đã tải xong.
5. Quan sát thời điểm xuất hiện **h1, văn bản hướng dẫn, link** và trạng thái ảnh/CSS/JS.
6. Khi phần chữ xuất hiện nhưng tài nguyên khác còn tải, thử Tab tới link và mở `details`.
7. Nếu JS chưa khởi tạo, kiểm tra nút phụ có gây hiểu nhầm hay không.
8. Chụp/ghi lại request kéo dài, Waterfall và những mốc đã quan sát được.
9. Đổi về mạng bình thường để đối chiếu; không thay nhiều yếu tố cùng lúc.

**Không gán cho preset “Slow 3G” một con số tốc độ cố định trong bài học.** Các preset/phiên bản DevTools có thể thay đổi, và kết quả chịu ảnh hưởng CPU, cache, server, TLS, thiết bị và môi trường chạy.

### Mạng chậm không đồng nghĩa CPU chậm

Một trang có thể tải JavaScript nhanh nhưng mất nhiều thời gian parse/execute/hydrate trên điện thoại cũ. Để phân biệt:

- Dùng Network throttling để đánh giá truyền dữ liệu.
- Dùng Performance/CPU throttling riêng khi cần đánh giá xử lý trên thiết bị.
- Ghi rõ hai thông số; đừng nói “mạng chậm làm CPU lag” chỉ vì hiệu ứng nhìn thấy tương tự.

## 7. Phân biệt Request blocking, HTTP lỗi và Offline

| Cách gây lỗi | Bạn thực sự kiểm tra | Kết quả không được tự suy ra |
| --- | --- | --- |
| **Request blocking** một URL JS | Trang phản ứng thế nào khi không tải được tài nguyên đó. | Server có trả 404 hay không. |
| **Thay endpoint trả HTTP 500** trong môi trường test | Code xử lý status lỗi HTTP. | Browser mất kết nối mạng. |
| **Offline** | Không tải được tài nguyên chưa cache; cơ chế offline nếu có. | Mọi thứ đều thất bại nếu service worker/cache đáp ứng được. |
| **Throttling** | Trang phản ứng với độ trễ/băng thông hạn chế. | Request chắc chắn thất bại. |
| **JS disabled** | Baseline không có scripting, không chỉ một module bị 404. | Vùng `noscript` có xuất hiện khi JS bật nhưng module hỏng. |
| **CSS disabled/blocked** | Nội dung và ngữ nghĩa không phụ thuộc style tùy chỉnh. | Backend hay JavaScript có lỗi. |

Khi muốn kiểm tra riêng một tình huống, **chọn công cụ tạo điều kiện tương ứng**. Ví dụ, chặn `/api/tin-moi` bằng Request blocking không giống server trả JSON lỗi 500; code có thể vào những nhánh `catch` khác nhau.

## 8. Gây lỗi một request cụ thể mà không phá toàn trang

Để thử asset cụ thể:

1. Mở Network và xác định URL ảnh/CSS/JS/API.
2. Dùng **Network request blocking** với pattern đủ hẹp (ví dụ chỉ `*/media/so-do-dom.png`).
3. Reload.
4. Xác minh đúng request đó bị chặn.
5. Thử các hành vi còn lại: nội dung, link, form, focus và thông báo.
6. Bỏ chặn và reload để xác nhận hành vi trở lại bình thường.

**Đừng chặn bằng một pattern quá rộng** như `*` rồi dùng kết quả để kết luận riêng ảnh có gây lỗi hay không. Khi tất cả request bị chặn, kết quả sẽ phản ánh nhiều nguyên nhân cùng lúc.

### Kiểm tra URL chính xác

Nếu ảnh có query cache busting:

```text
/media/so-do-dom.png?v=2
```

pattern phải khớp URL thực. Tương tự, asset có thể đến từ CDN khác origin. Hãy dùng cột Request URL trong Network thay vì suy đoán đường dẫn từ tên file.

## 9. Khi tài liệu HTML chính tải lỗi: giới hạn của mọi fallback trong trang

Nếu request **Document** đầu tiên không tới được máy chủ và trình duyệt không có bản cache/offline đã được cung cấp trước đó, **không có nội dung HTML mới để parser phân tích**. Khi đó mã `<main>`, `<noscript>` hoặc `<a>` của tài liệu chưa tải **không thể tự hiển thị**.

Thử:

1. Mở trang thử khi mạng bình thường.
2. Mở Network và phân biệt request **Document** với các request phụ.
3. Chọn Offline rồi mở URL ở tab mới trong điều kiện kiểm soát.
4. Quan sát xem browser hiện trang lỗi mạng, nội dung cache hay offline fallback của service worker nếu hệ thống đã triển khai.
5. Trở lại Online và xác minh trang tải được.

**Không ghi “HTML-first nên dùng được hoàn toàn offline”.** HTML-first giúp trang giảm phụ thuộc tài nguyên phụ và JavaScript **sau khi HTML đã nhận được**; offline hoàn chỉnh cần thêm chiến lược cache/offline riêng.

### HTTP 404 của tài liệu chính

Nếu server trả trang 404 có nội dung HTML:

```html
<main>
  <h1>Không tìm thấy bài học</h1>
  <p>Đường dẫn này không còn tồn tại hoặc đã thay đổi.</p>
  <a href="/bai-hoc">Xem danh sách bài học</a>
</main>
```

thì người dùng vẫn có một đường đi khác. **Trang lỗi cũng là một sản phẩm HTML cần có cấu trúc đúng ngữ nghĩa**. URL `/bai-hoc` cần thực sự tồn tại; đoạn code chỉ là ví dụ, không bảo đảm endpoint.

## 10. Thử CSS tải chậm hoặc bị chặn

CSS có thể ảnh hưởng thời gian hiển thị, nhưng **không nên là nguồn duy nhất của thông tin, thứ tự hoặc khả năng thao tác**.

Phản mẫu:

```html
<button type="button" class="icon-only"></button>
```

Nếu chữ “Gửi” chỉ được thêm bằng CSS `::before` và không có accessible name, người dùng có thể không hiểu nút đang làm gì khi stylesheet lỗi. Phải dùng văn bản/label HTML thích hợp:

```html
<button type="submit">Gửi phản hồi</button>
```

### Bài thử CSS

1. Trong Network, xác định đúng request stylesheet ngoài.
2. Chặn riêng file CSS hoặc bật chế độ không áp dụng stylesheet khi công cụ hỗ trợ.
3. Reload trang.
4. Kiểm tra heading `h1/h2` còn thể hiện thứ tự đọc đúng không.
5. Dùng Tab để đi qua link và form, kiểm tra nhãn/vị trí điều khiển.
6. Đọc nội dung quan trọng mà không dựa vào màu hay biểu tượng.
7. Bỏ chặn CSS, reload, kiểm tra contrast và focus visible ở giao diện đầy đủ.

**Lưu ý:** nếu trang có cả CSS inline và CSS ngoài, chặn file CSS ngoài **không phải kiểm thử “không CSS” hoàn toàn**. Hãy ghi lại rõ bạn đã chặn lớp nào. Có thể dùng chức năng vô hiệu hóa mọi stylesheet hoặc kiểm thử với tài liệu chỉ giữ markup để xem cấu trúc thuần.

### Vì sao CSS ngoài có thể ảnh hưởng thời điểm render?

Stylesheet trong `head` được xem là tài nguyên có thể chặn render trong những ngữ cảnh thông thường. Nếu mạng chậm, CSS có thể làm người dùng đợi lâu mới thấy nội dung. Không kết luận mọi stylesheet đều chặn hoàn toàn trong mọi trường hợp; kiểm tra **lịch tải và thời điểm vẽ** qua DevTools.

## 11. Thử JavaScript chưa tải và module bị lỗi

Đối với chức năng HTML cốt lõi:

```html
<a href="/bai-hoc/102">Đọc bài tiếp theo</a>
```

không cần JavaScript để có hành vi link. Nhưng:

```html
<div onclick="goNext()">Bài tiếp theo</div>
```

phụ thuộc script, có thể không nhận focus/tab hoặc không hoạt động trước khi hàm tồn tại.

### Hai tình huống phải thử riêng

**A. JavaScript bị tắt:**

1. Tắt JavaScript trong môi trường kiểm thử.
2. **Reload lại trang**, vì DOM do script trước đó tạo vẫn có thể đang tồn tại nếu không tải lại.
3. Thử đọc bài, theo mục lục, mở `details` và đi link.
4. Kiểm tra form có `action/method` và submitter native.

**B. JavaScript vẫn bật nhưng một module 404/bị chặn:**

1. Bật JavaScript.
2. Chặn riêng `/assets/enhance.js`.
3. Reload.
4. Xác minh **nút chỉ có JS vẫn ở trạng thái chưa sẵn sàng**, trong khi link/form vẫn tồn tại.
5. Không dựa vào `noscript` để báo lỗi module: scripting vẫn bật.

### Script tải 200 nhưng throw exception

Network có thể hiện request JS thành công, trong khi Console có:

```text
Uncaught TypeError: ...
```

Đó là lỗi **thực thi** chứ không phải mất file. Cần kiểm tra Console stack trace/khởi tạo. Một module có thể lỗi giữa chừng, nên không thể coi status 200 là bằng chứng mọi handler đã được gắn thành công.

## 12. `defer`, `async` và module scripts có ý nghĩa gì khi mạng chậm?

Giả sử trang có:

```html
<head>
  <script src="/assets/a.js" defer></script>
  <script src="/assets/metrics.js" async></script>
  <script type="module" src="/assets/enhance.js"></script>
</head>
```

| Dạng script | Khái quát về tải và chạy | Cần kiểm tra |
| --- | --- | --- |
| Classic script bình thường, không `async/defer` | Có thể dừng parser tại thời điểm gặp script để tải/chạy. | HTML phía sau script có bị trễ không? |
| Classic script `defer` | Tải song song trong khi parser tiếp tục; chạy sau khi HTML đã phân tích theo thứ tự thích hợp. | Handler phụ có sẵn muộn; native link có hoạt động trước không? |
| Classic script `async` | Tải song song rồi chạy khi sẵn, thứ tự chạy có thể không theo thứ tự tài liệu. | Có giả định module/DOM/phụ thuộc đã sẵn không? |
| `type="module"` | Mặc định có hành vi trì hoãn tương tự defer đối với module ngoài bình thường; còn phụ thuộc module. | Nếu module/dependency tải lỗi, phần HTML có tiếp tục hữu ích không? |

**Không phải mọi script có thể gắn `async` một cách tùy ý.** Nếu code phụ thuộc thứ tự tải, các thay đổi này có thể tạo lỗi race condition. Bài thực hành khuyến khích hiểu hành vi HTML và kiểm thử, không dùng các thuộc tính như “mẹo tăng tốc” không kiểm chứng.

### Một phản mẫu dễ hỏng

```html
<script>
  document.querySelector("#bai-tiep").addEventListener("click", goNext);
</script>
<a id="bai-tiep" href="/bai-hoc/102">Bài tiếp theo</a>
```

Script có thể tìm `null` vì phần tử `a` chưa được phân tích. Giải pháp đơn giản nhất **không cần handler** nếu chỉ điều hướng. Nếu cần nâng cấp, đặt mã phù hợp vòng đời DOM hoặc dùng module/defer và xác minh phần tử tồn tại.

## 13. Thử ảnh không tải: `alt`, `figcaption` và thông tin chữ

Một ảnh có thể tải dở, trả 404 hoặc bị chặn vì quyền riêng tư/chính sách. Hãy giữ **thông tin thiết yếu** ngoài ảnh:

```html
<figure>
  <img
    src="/media/so-do-dom.png"
    width="640"
    height="320"
    alt="Sơ đồ DOM: phần tử html chứa head và body">
  <figcaption>
    Cây DOM tối giản: html là phần tử gốc;
    hai con điển hình là head và body.
  </figcaption>
</figure>
```

**Vai trò khác nhau:**

- `alt` cung cấp thay thế văn bản cho ảnh tùy mục đích. Với ảnh mang thông tin, mô tả phải truyền đạt ý nghĩa chính.
- `figcaption` cung cấp chú thích đi cùng hình cho tất cả người đọc; nó **không tự thay thế mọi yêu cầu về alt** trong mọi trường hợp.
- Đoạn văn giải thích nội dung cốt lõi nên nằm trong HTML, không bắt buộc phải giải mã một sơ đồ ảnh.
- `width`/`height` giúp trình duyệt suy ra tỉ lệ khung, giảm rủi ro xê dịch bố cục khi ảnh tải muộn.

### Bài thử ảnh

1. Chặn riêng request `/media/so-do-dom.png`.
2. Reload và xác nhận ảnh không đến.
3. Đọc heading, chú thích, nội dung bài và kiểm tra người dùng còn hiểu ý nghĩa minh họa không.
4. Kiểm tra khu vực ảnh có gây thay đổi layout bất thường không.
5. Kiểm tra với công nghệ hỗ trợ khi có thể để đánh giá văn bản thay thế.
6. Bỏ chặn và kiểm tra ảnh đúng nội dung, không bị méo do CSS.

**Không phải `alt` nào cũng nên viết “Hình ảnh về…”**. Một ảnh trang trí không truyền thông tin có thể cần `alt=""`. Một ảnh chức năng nằm trong link cần tên mô tả đích; một sơ đồ thông tin có thể cần mô tả dài trong HTML kế cận.

## 14. Ảnh tải chậm: vì sao `width`/`height` và `loading` quan trọng?

Khi ảnh ở ngoài viewport, có thể cân nhắc:

```html
<img
  src="/media/vi-du-dai.png"
  width="800"
  height="450"
  loading="lazy"
  alt="Ảnh chụp ví dụ về cấu trúc form HTML">
```

`loading="lazy"` có thể trì hoãn việc lấy ảnh tới khi browser quyết định phù hợp, giúp giảm tải ở nhiều trang. Tuy nhiên:

- **Không nên lazy-load một cách máy móc ảnh quan trọng xuất hiện đầu trang**, vì có thể làm chậm hình chính.
- `loading="lazy"` là gợi ý để trình duyệt quyết định, không phải cam kết thời điểm chính xác.
- Dù ảnh chưa tải, **nội dung chữ/đường đi** vẫn phải đầy đủ.

### Nên đặt kích thước tỉ lệ

```html
<img
  src="/media/so-do-dom.png"
  width="640"
  height="320"
  style="max-width:100%;height:auto;"
  alt="Sơ đồ DOM của tài liệu ví dụ">
```

Tỉ lệ 640:320 giúp browser dành vùng bố cục dự kiến. Dù ảnh cuối cùng có kích thước/tỉ lệ khác, cần kiểm tra tài nguyên thật để tránh méo hoặc xê dịch không mong muốn.

## 15. Thử font web tải lỗi

Nếu giao diện dùng font tải từ ngoài:

```css
@font-face {
  font-family: "HocWeb";
  src: url("/fonts/hoc-web.woff2") format("woff2");
  font-display: swap;
}

body {
  font-family: "HocWeb", system-ui, sans-serif;
}
```

Khi font tải chậm hoặc thất bại, browser có thể dùng font dự phòng. `font-display: swap` là một lựa chọn điều khiển cách hiển thị và thay font, **không bảo đảm không có xê dịch bố cục** vì kích thước ký tự có thể khác.

### Bài thử font

1. Xác định request `.woff2` trong Network.
2. Chặn riêng font.
3. Kiểm tra văn bản có còn xuất hiện, dễ đọc, không tràn/chồng lên nút.
4. Thử thay đổi kích thước chữ/zoom để thấy lỗi phụ thuộc font.
5. Mở lại font và so sánh layout, thời điểm đổi font.

**Không truyền thông tin bằng một glyph/icon nằm trong font mà không có tên chữ phù hợp.** Nếu icon font hỏng, một nút quan trọng vẫn phải có tên như **“Mở tìm kiếm”**.

## 16. Âm thanh/video lỗi: nội dung quan trọng vẫn phải tiếp cận

Video không tải có thể do codec, MIME, URL lỗi, mạng chậm hoặc chính sách autoplay. Ví dụ:

```html
<section aria-labelledby="video-title">
  <h2 id="video-title">Bài giảng về HTML</h2>
  <p>
    Video giới thiệu cấu trúc tài liệu và quan hệ
    giữa phần tử html, head, body.
  </p>

  <video controls preload="metadata" width="640">
    <source src="/media/html-intro.mp4" type="video/mp4">
    <track
      kind="captions"
      src="/media/html-intro.vi.vtt"
      srclang="vi"
      label="Phụ đề tiếng Việt"
      default>
    Trình duyệt không hỗ trợ phát video trong phần tử này.
  </video>

  <p>
    <a href="/bai-hoc/html-intro-ban-chu">
      Đọc bản nội dung bằng chữ của bài giảng
    </a>
  </p>
</section>
```

Trong môi trường thử, **cả video, phụ đề và trang bản chữ đều cần có tệp/route thật**. Chặn video rồi kiểm tra:

- Heading và nội dung giới thiệu có còn đọc được không?
- Link bản chữ có dẫn tới tài nguyên thật không?
- Tệp phụ đề có tải và đồng bộ khi video hoạt động không?
- Player có báo lỗi nhưng phần còn lại của trang có dùng được không?

**Văn bản nằm bên trong `video` thường là fallback khi browser không hỗ trợ phần tử**, không tự bảo đảm hiển thị khi một file video thất bại trong browser vẫn hỗ trợ phần tử đó. Đường transcript nằm **ngoài video** đáng tin hơn để đọc nội dung khi media hỏng.

## 17. Thử API chậm và trả lỗi: giữ nguyên nội dung cốt lõi

Một API phụ có thể cấp tin mới:

```text
GET /api/tin-moi
```

Nếu nó chậm, không nên xóa `article` để hiển thị spinner trên toàn trang. Nếu nó lỗi, chỉ vùng “Tin cập nhật” nên báo lỗi.

### Phân biệt các kết quả

| Điều kiện | Điều gì có thể xảy ra trong `fetch()` | Người dùng cần biết |
| --- | --- | --- |
| 200 với JSON hợp lệ | Promise resolve và parse được. | Tin mới có thể hiển thị sau khi kiểm tra cấu trúc dữ liệu. |
| 200 với JSON không đúng | `response.json()` hoặc validation cấu trúc có thể lỗi. | Chưa thể hiển thị dữ liệu, không nói thành công giả. |
| HTTP 404/500/503 | `fetch()` thường resolve thành Response `ok=false`. | API không trả kết quả dùng được; đề xuất cách tiếp tục. |
| Mạng/CORS thất bại | Promise có thể reject. | Không kết nối/không đọc được phản hồi. |
| Request còn pending | Chưa có kết quả. | Nêu đúng “Đang kiểm tra…”, không treo mãi. |
| Client abort do timeout | Có thể ném AbortError. | Đã dừng chờ, **không tự kết luận server chưa xử lý** với request có tác dụng phụ. |

### Mẫu code kiểm tra HTTP status

```js
async function loadUpdates() {
  const response = await fetch("/api/tin-moi", {
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const data = await response.json();
  if (!data || typeof data.message !== "string") {
    throw new Error("INVALID_DATA");
  }
  return data;
}
```

**Không coi HTTP 200 là bằng chứng nội dung hợp lệ**, và không đưa thông điệp từ nguồn không tin cậy vào `innerHTML`. Khi chỉ cần hiển thị chữ, dùng `textContent`.

## 18. Link và điều hướng phải dùng được trước hydration

Một liên kết thật:

```html
<a href="/bai-hoc/102">Đọc bài 102</a>
```

thường có thể điều hướng native ngay khi đã được parser tạo ra và trang được phép tương tác, **không phải đợi JavaScript router**. Nhưng URL `/bai-hoc/102` chỉ thực sự hữu ích nếu server/hosting phục vụ được nó khi mở trực tiếp.

Để kiểm tra:

1. Tắt JavaScript rồi reload.
2. Tab tới link và bấm Enter.
3. Mở URL đích ở tab riêng hoặc dán trực tiếp.
4. Refresh URL đích để xem server có trả 404 hoặc HTML shell rỗng không.
5. Bật JS và làm chậm module để kiểm tra khi người dùng bấm trước hydration.

**SPA fallback trả `index.html`** có thể tránh 404 nhưng không tự bảo đảm nội dung bài học ở trong HTML nếu toàn bộ nội dung phụ thuộc CSR JavaScript. Cần kiểm tra response thực.

## 19. Form native: kiểm tra khi script lỗi và khi server lỗi

Mẫu form:

```html
<form action="/phan-hoi" method="post">
  <label for="email">Email liên hệ (bắt buộc)</label>
  <input id="email" name="email" type="email" required>

  <label for="noi-dung">Phản hồi (bắt buộc)</label>
  <textarea id="noi-dung"
            name="noi-dung"
            required></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
```

Khi JavaScript không chạy, trình duyệt **vẫn có thuật toán gửi form**. Nhưng backend cần hỗ trợ `POST /phan-hoi`, kiểm tra dữ liệu và trả trang kết quả/lỗi. HTML không thể tự lưu phản hồi.

### Quy trình kiểm thử form

1. Gửi form rỗng: native constraint validation có chặn các trường required không?
2. Nhập email sai dạng: type email có phát hiện theo quy tắc trình duyệt không?
3. Nhập hợp lệ: Network có POST và tên trường `email`, `noi-dung` không?
4. Tắt JS rồi reload: có gửi được request native tới endpoint thử không?
5. Cho server trả lỗi validation: có trang HTML nêu trường sai và giữ lại giá trị không nhạy cảm khi có thể không?
6. Cho server trả 503: có thông điệp rõ, không tuyên bố đã lưu?
7. Mô phỏng mất response sau POST: có cơ chế xác minh trạng thái hoặc bảo vệ gửi trùng không?

### Không retry POST mù quáng

Nếu request đã tới server nhưng response bị mất, browser có thể không biết server đã xử lý hay chưa. Bấm gửi lại ngay có thể tạo bản ghi trùng. Backend có thể cần **idempotency key**, mã tham chiếu hoặc trang kiểm tra trạng thái tùy nghiệp vụ.

**Chỉ tự retry GET đọc dữ liệu ở mức kiểm soát thích hợp**; không coi mọi POST thất bại là an toàn để gửi lại tự động.

## 20. Trạng thái tải/lỗi phải nhìn thấy và nghe được

Một spinner đơn độc:

```html
<div class="spinner"></div>
```

không nêu việc gì đang làm, có lỗi hay không. Dùng văn bản:

```html
<p id="trang-thai" role="status" aria-atomic="true">
  Chưa yêu cầu tin cập nhật.
</p>
```

Khi script nâng cấp:

```js
const status = document.querySelector("#trang-thai");
status.textContent = "Đang tải tin cập nhật…";

// Khi có dữ liệu thật:
status.textContent = "Đã nhận tin cập nhật.";

// Khi lỗi:
status.textContent =
  "Chưa tải được tin mới. Bạn có thể thử lại.";
```

`role="status"` phù hợp với cập nhật **không khẩn**, thường có mức ưu tiên `aria-live="polite"`. Với lỗi nghiêm trọng chặn hoàn tất form, có thể cần tổng hợp lỗi/focus phù hợp hoặc `role="alert"` khi thực sự cần; không phát alert trên từng phím.

### `aria-busy` là trạng thái ngữ nghĩa

```html
<section id="tin-moi" aria-busy="false">
  <h2>Tin cập nhật</h2>
  <p>Chưa có tin cập nhật tải từ API.</p>
</section>
```

Khi đang xử lý, JS có thể đặt `aria-busy="true"` trên vùng đang thay đổi rồi trả về `false` khi hoàn tất hoặc lỗi. **Nó không tự khóa nút, không tự hiển thị spinner và không tải mạng.** Không nên đánh dấu cả tài liệu là busy chỉ vì một tiện ích nhỏ còn đợi.

## 21. Dự án mẫu: trang bài học có lõi HTML và tiện ích nâng cấp

Chúng ta sẽ mô phỏng một cấu trúc thư mục **trong dự án thực hành của người học**:

```text
demo-resilient-page/
├── index.html
├── assets/
│   ├── enhance.css
│   └── enhance.js
└── media/
    └── so-do-dom.png
```

Đây là sơ đồ **đề xuất cho bài thực hành**, không phải những file đã được tạo bởi tác vụ viết bài này. Nếu chưa có ảnh, endpoint API hoặc server xử lý form, bạn vẫn có thể quan sát **đường lỗi**, nhưng chưa thể tuyên bố bài thử “bình thường” thành công.

Trang có:

1. Nội dung bài học trực tiếp trong HTML.
2. Skip link, nav fragment và link bài kế tiếp.
3. Hình minh họa có alt, chú thích và kích thước.
4. `details/summary` cho nội dung mở rộng không cần JS.
5. Form phản hồi `POST` native có action thật **khi backend được triển khai**.
6. Nút **Kiểm tra tin mới** phụ thuộc JS, ban đầu disabled.
7. Link tới trang thông báo do server phục vụ như một đường dự phòng.
8. Vùng cập nhật trạng thái bằng chữ.
9. Stylesheet ngoài **chỉ nâng cấp hình thức**, không chứa thông tin cốt lõi.

### Vì sao giữ CSS nền ngay trong HTML?

Mục tiêu là chặn `/assets/enhance.css` mà trang vẫn còn bố cục dễ đọc. CSS inline cơ bản trong ví dụ giúp chữ và focus tương đối rõ khi **CSS ngoài** lỗi; đồng thời ta sẽ thử **tắt mọi CSS** để kiểm tra ngữ nghĩa HTML thực sự.

## 22. Toàn bộ `index.html` mẫu

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thực hành kiểm thử trang HTML khi mạng chậm và tài nguyên lỗi.">
  <title>Thực hành HTML chịu lỗi</title>

  <style>
    /* Style nền. Trang vẫn có ý nghĩa nếu toàn bộ CSS bị bỏ. */
    * { box-sizing: border-box; }
    body {
      max-width: 58rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #20252b;
      background: #fff;
    }
    nav ul {
      display: flex;
      flex-wrap: wrap;
      gap: 1rem;
      padding-left: 1.2rem;
    }
    main section { margin-block: 1.5rem; }
    img { max-width: 100%; height: auto; }
    label { display: block; margin-top: 0.7rem; }
    textarea, input, button { font: inherit; }
    textarea { width: 100%; min-height: 6rem; }
    button { padding: 0.6rem 0.9rem; margin-top: 0.6rem; }
    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>

  <!-- Lớp nâng cấp: chặn file này để thử CSS lỗi. -->
  <link rel="stylesheet" href="/assets/enhance.css">

  <!-- Script phụ: chặn file này để thử JS lỗi. -->
  <script type="module" src="/assets/enhance.js"></script>
</head>
<body>
  <a href="#noi-dung-chinh">
    Chuyển đến nội dung chính
  </a>

  <header>
    <p>Thực hành WEB_HTML</p>
    <nav aria-label="Mục lục">
      <ul>
        <li><a href="#gioi-thieu">Giới thiệu</a></li>
        <li><a href="#minh-hoa">Minh họa DOM</a></li>
        <li><a href="#cap-nhat">Tin cập nhật</a></li>
        <li><a href="#phan-hoi">Phản hồi</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung-chinh">
    <article id="gioi-thieu">
      <h1>Mạng chậm và tài nguyên lỗi trong HTML</h1>
      <p>
        Trình duyệt phân tích HTML thành DOM, dùng CSS để
        trình bày và có thể dùng JavaScript để nâng cấp.
        Nội dung bài học này có sẵn trong HTML ban đầu.
      </p>
      <p>
        Bạn vẫn có thể đọc hướng dẫn, theo liên kết nội
        trang và mở phần giải thích ngay cả khi script chưa chạy.
      </p>

      <section aria-labelledby="hoc-title">
        <h2 id="hoc-title">Điều cần ghi nhớ</h2>
        <ul>
          <li>Giữ nội dung quan trọng trong HTML.</li>
          <li>Không dựa vào màu hoặc ảnh để truyền tải ý chính.</li>
          <li>Dùng liên kết href cho điều hướng.</li>
          <li>Chỉ thử lại request khi biết điều đó phù hợp.</li>
        </ul>
      </section>
    </article>

    <section id="minh-hoa"
             aria-labelledby="minh-hoa-title">
      <h2 id="minh-hoa-title">Minh họa cây DOM</h2>
      <p>
        Cấu trúc ví dụ: phần tử html là gốc, bao gồm
        hai phần thường gặp là head và body.
      </p>
      <figure>
        <img
          src="/media/so-do-dom.png"
          width="640"
          height="320"
          alt="Cây DOM: phần tử html chứa head và body">
        <figcaption>
          Hình minh họa cấu trúc đơn giản của tài liệu HTML.
          Thông tin chính cũng được viết trong đoạn phía trên.
        </figcaption>
      </figure>

      <details>
        <summary>
          Nếu ảnh bị lỗi, người học cần dựa vào đâu?
        </summary>
        <p>
          Đọc đoạn văn, văn bản thay thế và chú thích.
          Không để bài học chỉ có ảnh mang toàn bộ kiến thức.
        </p>
      </details>
    </section>

    <section id="cap-nhat"
             aria-labelledby="cap-nhat-title">
      <h2 id="cap-nhat-title">Tin cập nhật từ API</h2>
      <p>
        Đây là tiện ích bổ sung.
        Nếu mã JavaScript hoặc API gặp lỗi,
        nội dung bài học vẫn có thể đọc bình thường.
      </p>

      <p>
        <a href="/thong-bao">
          Xem tin cập nhật trên trang riêng
        </a>
        khi chức năng kiểm tra nhanh không khả dụng.
      </p>

      <div id="vung-tin" aria-busy="false">
        <p id="noi-dung-tin">
          Chưa yêu cầu tin mới từ API.
        </p>
      </div>

      <button type="button"
              id="kiem-tra-tin"
              disabled>
        Kiểm tra tin mới
      </button>
      <p id="trang-thai-tin"
         role="status"
         aria-atomic="true">
        Chức năng kiểm tra nhanh cần JavaScript.
        Bạn có thể dùng liên kết tới trang thông báo.
      </p>
    </section>

    <section id="phan-hoi"
             aria-labelledby="phan-hoi-title">
      <h2 id="phan-hoi-title">Phản hồi bài học</h2>
      <p>
        Biểu mẫu này có đường gửi native.
        Máy chủ cần có endpoint POST /phan-hoi
        để lưu và xác nhận kết quả.
      </p>

      <form action="/phan-hoi" method="post">
        <label for="email">
          Email liên hệ (bắt buộc)
        </label>
        <input id="email"
               name="email"
               type="email"
               autocomplete="email"
               required>

        <label for="noi-dung">
          Nội dung phản hồi (bắt buộc)
        </label>
        <textarea id="noi-dung"
                  name="noi-dung"
                  required></textarea>

        <button type="submit">
          Gửi phản hồi
        </button>
      </form>
    </section>

    <p>
      <a href="#gioi-thieu">
        Quay lại phần giới thiệu
      </a>
    </p>
  </main>

  <footer>
    <p>
      Liên kết ngoài trang ví dụ như /thong-bao
      và endpoint /phan-hoi chỉ dùng được
      khi máy chủ cung cấp đường xử lý thực tế.
    </p>
  </footer>
</body>
</html>
```

### Ngay cả khi chỉ có file này, điều gì vẫn hoạt động?

Nếu mở trang được trong browser:

- Tiêu đề, đoạn văn và danh sách hướng dẫn có sẵn.
- Mục lục fragment đưa tới các phần cùng tài liệu.
- `details/summary` có hành vi mở/đóng native.
- Label và input của form được parser tạo từ HTML.
- Nút kiểm tra API không giả vờ sẵn sàng khi JS chưa tải.
- Alt/chú thích giúp truyền đạt ý khi ảnh lỗi.

Các request tới `/media/so-do-dom.png`, `/assets/enhance.css` và `/assets/enhance.js` **sẽ lỗi nếu bạn chưa tạo tài nguyên tương ứng**. Các endpoint khác cần server được cấu hình, không phải chức năng “tự có” của HTML.

## 23. Tạo phần CSS nâng cấp tùy chọn

Nếu muốn thực hành chặn riêng stylesheet ngoài, tạo tệp `assets/enhance.css` trong **dự án demo của người học** với nội dung:

```css
/* Đặc điểm thẩm mỹ bổ sung, không chứa thông tin bắt buộc. */
article, section {
  border: 1px solid #d7dce2;
  border-radius: 0.5rem;
  padding: 1rem;
}

nav a {
  text-decoration-thickness: 0.12em;
  text-underline-offset: 0.18em;
}

figure {
  margin-inline: 0;
}

figcaption {
  color: #374151;
}

button:not(:disabled) {
  cursor: pointer;
}

@media (max-width: 35rem) {
  nav ul {
    display: block;
  }
}
```

Chặn `/assets/enhance.css` sẽ làm mất viền, khoảng cách và một số kiểu phụ, nhưng **không làm tiêu đề, link hay nội dung biến mất**.

### Kiểm thử “không CSS” thật sự

Vì HTML mẫu có khối `<style>` nền, để kiểm tra trường hợp **tất cả CSS** bị bỏ, cần dùng công cụ vô hiệu hóa stylesheet/kiểu nội tuyến tương ứng hoặc tạo một bản kiểm thử chỉ giữ HTML. Không gọi kết quả chặn `enhance.css` là thử toàn bộ CSS bị lỗi.

## 24. Tạo module JavaScript nâng cấp tùy chọn

Tạo tệp `assets/enhance.js` trong **dự án demo của người học**:

```js
const button = document.querySelector("#kiem-tra-tin");
const region = document.querySelector("#vung-tin");
const content = document.querySelector("#noi-dung-tin");
const status = document.querySelector("#trang-thai-tin");

if (button && region && content && status) {
  let pending = false;

  async function refreshNews() {
    if (pending) return;
    pending = true;

    button.disabled = true;
    region.setAttribute("aria-busy", "true");
    status.textContent = "Đang kiểm tra tin mới…";

    const controller = new AbortController();
    const timeoutId = setTimeout(
      () => controller.abort(),
      10000
    );

    try {
      const response = await fetch("/api/tin-moi", {
        signal: controller.signal,
        headers: { Accept: "application/json" }
      });

      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }

      const data = await response.json();
      if (!data ||
          typeof data.message !== "string" ||
          !data.message.trim()) {
        throw new Error("INVALID_DATA");
      }

      // textContent tránh coi dữ liệu API là markup.
      content.textContent = data.message;
      status.textContent = "Đã kiểm tra tin mới.";
    } catch (error) {
      if (error?.name === "AbortError") {
        status.textContent =
          "Quá thời gian chờ. Chưa tải được tin mới; " +
          "bạn có thể kiểm tra kết nối và thử lại.";
      } else {
        status.textContent =
          "Chưa tải được tin mới. Bài học vẫn có thể đọc; " +
          "bạn có thể thử kiểm tra lại.";
      }
      // Giữ nội dung tin cũ thay vì xóa khi một lần tải mới lỗi.
    } finally {
      clearTimeout(timeoutId);
      region.setAttribute("aria-busy", "false");
      pending = false;
      button.disabled = false;
      button.textContent = "Kiểm tra lại tin mới";
    }
  }

  // Chỉ bật sau khi handler đã đăng ký.
  button.addEventListener("click", refreshNews);
  button.disabled = false;
  status.textContent =
    "Có thể kiểm tra tin mới. " +
    "Nếu API không sẵn sàng, hãy dùng đường liên kết.";
}
```

### Vì sao thiết kế này giảm phụ thuộc?

- **Không thay thế nội dung bài học**: mã chỉ cập nhật vùng tin.
- **Nút JS-only bắt đầu disabled**, chỉ bật sau khi module đã gắn listener.
- **Có thông báo trạng thái bằng chữ** đặt sẵn trong HTML.
- **Có timeout minh họa**, tránh spinner hoặc trạng thái chờ vô hạn.
- **Giữ dữ liệu cũ khi request lỗi**, không giả vờ cập nhật đã thành công.
- **Không chặn submit form** và không thay `href` link native.
- **Dùng `textContent`** để hiển thị dữ liệu chữ từ API, không chèn HTML tùy ý.

### Các giới hạn vẫn phải kiểm thử

1. Timeout 10 giây là giá trị **minh họa**, không phải ngưỡng chung cho mọi thiết bị và mạng.
2. `button.disabled = true` khi pending có thể làm focus bị ảnh hưởng; cần thử với bàn phím và trình đọc màn hình. Một thiết kế khác có thể giữ nút focusable và chặn lặp bằng cờ pending.
3. Đoạn code chưa phân biệt 429/503 hoặc đọc `Retry-After`; với API thật cần xử lý theo hợp đồng.
4. Nếu module bị 404, nút vẫn disabled nhưng **liên kết dự phòng vẫn có**.
5. Nếu request đã hoàn tất với dữ liệu cũ rồi lần tiếp theo lỗi, nhãn cần nói rõ **chưa kiểm tra được lần mới**. Sản phẩm thật có thể bổ sung thời gian dữ liệu được xác minh.
6. `AbortController` dừng chờ ở phía client trong phạm vi cho phép; với POST đổi trạng thái, abort **không chứng minh server chưa xử lý**. Demo chỉ dùng GET đọc dữ liệu.

## 25. Hợp đồng API giả định để thử kết quả thành công

Nếu triển khai `GET /api/tin-moi`, một response thử hợp lệ có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "message": "Đã bổ sung phần thực hành về liên kết HTML."
}
```

Code `enhance.js` chỉ sử dụng trường `message` là chuỗi không rỗng. Khi thử:

- 200 với JSON hợp lệ → vùng tin được cập nhật và có trạng thái thành công.
- 200 với `{"message": 123}` → lỗi cấu trúc dữ liệu, giữ nội dung cũ.
- 200 với HTML thay vì JSON → `response.json()` lỗi, phải thông báo thất bại.
- 404/500/503 → `response.ok` là false, vào nhánh lỗi.
- Request bị chặn/offline → `fetch()` có thể reject, vào nhánh lỗi.
- Chậm hơn timeout minh họa → client có thể abort và báo quá thời gian.

**Không được đánh dấu “API đã hoạt động” chỉ từ mã ví dụ trên giấy.** Cần có backend/mock endpoint trả các response tương ứng. DevTools request blocking mô phỏng lỗi tải, **không thay thế** việc tạo HTTP 500 thực trong môi trường thử.

## 26. Chuỗi bài thử dùng trực tiếp với dự án mẫu

Thực hiện từng ca riêng, khôi phục về baseline sau mỗi ca:

| Lần | Can thiệp | Điều quan sát chính |
| --- | --- | --- |
| 1 | Mạng bình thường, tài nguyên triển khai đủ | Nội dung, CSS, ảnh, module, API hoạt động theo hợp đồng. |
| 2 | Throttle mạng, Disable cache cho lần tải đầu | Nội dung chữ/link xuất hiện và dùng được trước khi mọi asset xong. |
| 3 | Chặn `/assets/enhance.css` | Mất style phụ nhưng cấu trúc/link/form còn nghĩa. |
| 4 | Vô hiệu hóa toàn bộ CSS | Thứ tự DOM, heading, label và link vẫn đọc được. |
| 5 | Chặn `/assets/enhance.js` | Nút kiểm tra tin vẫn disabled; nội dung/link/form native còn. |
| 6 | Tắt JavaScript rồi reload | Không dùng tính năng API nhanh, nhưng `details` và link native vẫn dùng. |
| 7 | Chặn `/media/so-do-dom.png` | Chú thích, alt và đoạn giải thích còn ý nghĩa. |
| 8 | Làm chậm tải ảnh | Không mất nội dung chính, khung hình hạn chế layout shift. |
| 9 | Chặn `/api/tin-moi` | Trạng thái lỗi đúng, không xóa bài học. |
| 10 | API trả 200 + JSON đúng | Có tin mới và thông báo đã kiểm tra. |
| 11 | API trả 500 | Không báo thành công giả, có đường thử lại. |
| 12 | API trả 200 + JSON sai | Báo chưa tải được dữ liệu phù hợp. |
| 13 | API phản hồi quá chậm | Không pending vô hạn; timeout được xử lý. |
| 14 | Offline sau khi HTML đã nhận | Trang đang hiển thị có thể vẫn đọc; link mới có thể không tải. |
| 15 | Offline rồi truy cập URL chưa cache | Không được hứa trang vẫn hiển thị từ mạng; ghi nhận browser/offline fallback. |
| 16 | Gửi form sai dữ liệu | Native validation hướng dẫn sửa khi áp dụng. |
| 17 | Gửi form hợp lệ tới backend test | Network có POST; thành công cần response/backend xác nhận. |

Với mỗi lần:

1. **Ghi điều kiện** (mạng, cache, thứ bị chặn, JS/CSS bật/tắt).
2. **Ghi kỳ vọng** theo bảng trước khi thao tác.
3. **Thực hiện hành động người dùng** thật: đọc, Tab, click, Enter, gửi.
4. **Quan sát bằng DevTools**: request, status, timing và Console.
5. **Ghi kết quả thực**, không điền PASS dựa vào mã nguồn.
6. **Bỏ can thiệp** để tránh ca sau bị nhiễu.

## 27. Dùng Performance để xem trải nghiệm, không chỉ trạng thái HTTP

Network trả lời câu hỏi **tài nguyên nào tải, mất bao lâu và kết quả ra sao**. Nhưng trang có thể vẫn có vấn đề khi request đều 200:

- Main thread bận thực thi JavaScript khiến người dùng bấm nút mà không có phản hồi.
- Một ảnh lớn làm bố cục nhảy khi tải xong.
- Text xuất hiện muộn vì CSS chặn render.
- Font đến muộn làm chữ thay đổi kích thước.
- Overlay che nội dung trong khi một request phụ đang tải.

Trong Chrome DevTools, công cụ **Performance** có thể giúp ghi hoạt động tải trang và tương tác, xem các mốc hiển thị, tác vụ dài, layout và các dấu hiệu vấn đề. Tên giao diện hoặc số liệu có thể đổi theo phiên bản.

### Quy trình đo một lần tải

1. Ghi cấu hình thử: tab, viewport, mạng, CPU, cache và tình trạng service worker.
2. Bật ghi **Performance** và reload theo công cụ đang dùng.
3. Quan sát khi nào nội dung chính xuất hiện.
4. Kiểm tra tài nguyên nào liên quan tới hoạt động render và scripting.
5. Xem các khoảng main-thread bận kéo dài nếu giao diện bị trễ.
6. Ghi lại một hoặc hai nguyên nhân có bằng chứng (ví dụ stylesheet 404 hoặc tác vụ JS dài), không chỉ một điểm số tổng hợp.
7. Sửa một nguyên nhân, chạy lại ở điều kiện tương đương.

**Đừng so hai kết quả khi một lần dùng cache ấm còn lần kia tắt cache** rồi kết luận bản thứ hai chậm vì thay đổi code. Kiểm soát điều kiện thí nghiệm để giảm nhiễu.

## 28. Các mốc hiệu năng cần đọc đúng ngữ cảnh

Một số khái niệm hữu ích khi đánh giá trang:

| Khái niệm | Mô tả dễ hiểu | Điều không được suy ra |
| --- | --- | --- |
| **TTFB** | Khoảng thời gian tới byte đầu tiên của response chính theo cách công cụ đo. | Không mô tả đầy đủ thời điểm người dùng đã đọc được nội dung. |
| **FCP** | Mốc nội dung đầu tiên được vẽ theo định nghĩa đo. | Không chứng minh toàn bộ nội dung hoặc các chức năng đã sẵn. |
| **LCP** | Mốc xuất hiện của phần nội dung lớn nhất đủ điều kiện trong viewport. | Không có nghĩa mọi ảnh/tài nguyên đã tải xong. |
| **CLS** | Tổng hợp sự xê dịch bố cục không mong đợi theo định nghĩa đo. | Không chỉ phụ thuộc ảnh; font, nội dung chèn và nhiều yếu tố khác có thể góp phần. |
| **INP** | Chỉ số phản hồi đối với tương tác người dùng theo mô hình đo. | Một lần click thử nhanh không thay thế toàn bộ phép đo tương tác. |
| **DOMContentLoaded** | Tài liệu HTML được phân tích và các điều kiện liên quan đã hoàn thành. | Không phải cam kết ảnh, API và mọi thành phần JS đều sẵn. |
| **load** | Sự kiện tài liệu tải xong theo quy tắc của browser. | Không bảo đảm các yêu cầu fetch về sau đã hoàn tất. |

Trong bài thực hành, **mục tiêu chính là kiểm chứng tính chịu lỗi và khả năng sử dụng**, không phải chạy đua lấy một con số hiệu năng đơn lẻ.

### Ví dụ đọc sai số liệu

Trang có FCP tương đối sớm nhưng HTML chỉ hiện:

```html
<main>
  <p>Đang tải…</p>
</main>
```

Chỉ số “có thứ gì đó được vẽ” không chứng minh người dùng đã nhận **nội dung bài học**. Hãy đọc response Document, kiểm tra heading và nội dung chính ngay trong HTML.

## 29. Tránh layout shift khi tài nguyên đến muộn

Một hình không dành sẵn không gian có thể đẩy đoạn văn/nút xuống khi tải xong:

```html
<!-- Thiếu kích thước, dễ phải đo lại bố cục khi ảnh đến -->
<img src="/media/so-do-dom.png"
     alt="Sơ đồ DOM">
```

Thay bằng:

```html
<img src="/media/so-do-dom.png"
     width="640"
     height="320"
     style="max-width:100%;height:auto;"
     alt="Sơ đồ DOM: html chứa head và body">
```

Khi kiểm thử mạng chậm:

1. Quan sát vị trí văn bản và nút trước khi ảnh đến.
2. Chờ ảnh tải.
3. Xem bố cục có bị đẩy sang vị trí mới bất ngờ không.
4. Chặn ảnh và so sánh vùng dành chỗ/khả năng đọc.
5. Kiểm tra tỉ lệ thật của ảnh; width/height phải phù hợp với tài nguyên.

**Không coi `width` và `height` là cam kết ảnh sẽ tải được.** Chúng giúp trình duyệt dự đoán tỷ lệ hộp ảnh, còn `alt` và nội dung chữ mới giúp truyền đạt khi ảnh không tới.

### Nội dung động cũng có thể gây shift

Nếu một API trả về đoạn thông báo dài và mã JS chèn lên **trên** tiêu đề hoặc nút mà người dùng đang thao tác, bố cục có thể thay đổi đột ngột. Đặt tiện ích ở vùng được xác định trước, chọn kích thước hợp lý khi cần, tránh chèn nội dung bất ngờ vào đầu trang.

## 30. CSS, font và khả năng đọc khi người dùng phóng to

Tải chậm thường đi cùng thiết bị có viewport nhỏ hoặc người dùng phóng to chữ. Một giao diện chỉ có thể nhìn thấy khi font/CSS tải đầy đủ chưa phải thiết kế vững vàng.

### Cần thử

- Phóng to trang hoặc tăng kích thước chữ theo công cụ/thiết bị.
- Dùng viewport nhỏ và xoay ngang/dọc.
- Chặn font ngoài: chữ có bị tràn nút hoặc mất hàng không?
- Chặn CSS ngoài: có phải vì CSS mới có thông tin “Bắt buộc” hay “Lỗi” không?
- Thử focus visible và thứ tự Tab khi style thay đổi.
- Kiểm tra nội dung có bị ẩn bởi `overflow:hidden` hoặc chiều cao cố định không.

### Một nhãn đủ ý nghĩa

```html
<label for="email">
  Email liên hệ (bắt buộc)
</label>
<input id="email"
       name="email"
       type="email"
       required>
```

Khác với:

```html
<!-- Không nên chỉ đánh dấu bắt buộc bằng màu -->
<label for="email-2" class="red">
  Email
</label>
<input id="email-2" name="email" required>
```

Khi CSS bị loại, chữ **“(bắt buộc)”** trong ví dụ đầu vẫn giải thích điều kiện nhập. Người dùng cũng được hỗ trợ bởi `required` theo quy tắc form.

## 31. Đừng preload/prefetch mọi thứ để “chống mạng chậm”

Tài nguyên ưu tiên cao có thể giúp một số trang, nhưng dùng sai có thể tranh băng thông với HTML, CSS hoặc ảnh quan trọng.

Ví dụ:

```html
<link rel="preload"
      href="/fonts/hoc-web.woff2"
      as="font"
      type="font/woff2"
      crossorigin>
```

Đây là một **gợi ý tải tài nguyên quan trọng sớm**, không phải fallback khi font không tồn tại. Nếu URL sai, preload cũng thất bại. Nếu dùng sai `as`, kiểu tài nguyên hoặc điều kiện CORS, trình duyệt có thể tải thừa hoặc không tái sử dụng tài nguyên như mong muốn.

### Quy tắc thực hành

- Bắt đầu từ **bằng chứng trong Waterfall**.
- Chỉ preload tài nguyên thật sự quan trọng và sớm được sử dụng.
- Tránh preload ảnh nằm rất xa viewport không cần thiết.
- Kiểm tra sau thay đổi rằng HTML/CSS/nội dung chính không bị chậm hơn.
- Đừng coi `preload`, `prefetch`, `lazy` và `async` là từ đồng nghĩa.

**Không thể sửa URL 404 chỉ bằng preload.** Ưu tiên tải và độ tin cậy của đường dẫn là hai vấn đề khác nhau.

## 32. Cache và service worker có thể làm sai kết quả thử

Một trang có thể tải bình thường khi Offline **vì đã có bản HTML/asset trong cache hoặc service worker**, chứ không phải vì tài nguyên không cần mạng.

Ngược lại, sau khi sửa một file JS, browser vẫn dùng bản cũ từ cache nên lỗi không biến mất.

### Cách kiểm tra có đối chứng

1. Thử **truy cập lần đầu** bằng profile sạch hoặc trạng thái cache đã kiểm soát trong môi trường test.
2. Thử **người dùng quay lại** khi cache đã ấm.
3. Nếu dùng service worker, ghi rõ nó có active/controlling trang không.
4. Quan sát cột Size/Initiator/Timing và dấu hiệu request lấy từ cache/service worker.
5. So sánh khi Offline ở hai trạng thái có và không có dữ liệu đã cache.
6. Kiểm tra bản cache có quá cũ, vẫn chỉ rõ thời điểm hoặc không giả vờ đang là nội dung mới nhất.

**Không tự xóa cache/service worker của người dùng thật** để tạo kết quả thử. Hãy dùng profile/staging có thể đặt lại và chỉ thử trong phạm vi được phép.

### HTML-first không đồng nghĩa offline-first

- **HTML-first**: phần nội dung chính được cung cấp trong tài liệu HTML để sớm đọc được và giảm phụ thuộc JS.
- **Offline-first**: hệ thống có chiến lược lấy, lưu và phục vụ dữ liệu khi kết nối không có, đồng bộ khi mạng trở lại và xử lý phiên bản/xung đột.

Hai phương pháp có thể bổ sung cho nhau, nhưng **không tự kéo theo nhau**.

## 33. Lỗi API và trải nghiệm thử lại đúng nghĩa

Một nút **Thử lại** chỉ có nghĩa khi:

1. Người dùng biết **tác vụ nào thất bại**.
2. Nút thực sự kích hoạt một yêu cầu mới hoặc dẫn tới một URL thật.
3. Nếu đang pending, code có cơ chế không phát nhiều yêu cầu trùng vô ý.
4. Khi request kết thúc, UI được cập nhật cả ở nhánh thành công và lỗi.
5. Không xóa nội dung đã có, không nói “Đã tải” khi HTTP/JSON chưa hợp lệ.

Ví dụ API GET:

```html
<section aria-labelledby="tin-title">
  <h2 id="tin-title">Tin cập nhật</h2>
  <p id="tin-status" role="status">
    Chưa tải tin mới.
  </p>
  <button type="button" id="retry-tin" disabled>
    Thử tải tin mới
  </button>
  <p>
    <a href="/thong-bao">Xem tin trên trang riêng</a>
  </p>
</section>
```

Nút phụ thuộc JS nên disabled tới khi handler gắn và môi trường hỗ trợ. Còn link dự phòng có hành vi native **nếu server phục vụ đường đích**.

### Khi nào không nên auto retry?

Với POST ghi dữ liệu hoặc giao dịch, một request có thể đã được server xử lý dù client không nhận được response. **Không gửi lại mù quáng** khi trạng thái chưa được xác minh. Với API GET đọc dữ liệu, retry thường có thể phù hợp nhưng vẫn cần giới hạn, backoff và tôn trọng hướng dẫn như HTTP 429/Retry-After khi có.

## 34. Mô phỏng lỗi đúng cách thay vì chỉ sửa chữ giao diện

Chỉ thay:

```js
status.textContent = "Không thể kết nối";
```

không chứng minh code xử lý **request thất bại thật**.

Một bài test đáng tin cần:

- Chặn request API hoặc làm mock endpoint trả lỗi.
- Ghi Network cho thấy request nào đã bị chặn, status nào được trả hoặc promise lỗi do mạng.
- Quan sát code xử lý lỗi thực sự đi vào nhánh tương ứng.
- Kiểm tra trạng thái button/aria-busy và thông báo sau khi kết thúc.
- Xác nhận có thể thử lại khi điều kiện đã được khôi phục.

### Nếu không có mock server

Bạn vẫn có thể kiểm tra một số nhánh bằng cách chặn URL hoặc bật Offline. Tuy nhiên **không thể suy ra nhánh HTTP 500 đã hoạt động** nếu bạn chưa thật sự tạo request nhận HTTP 500. Hãy ghi giới hạn kiểm thử trong biên bản thay vì đánh dấu PASS không có bằng chứng.

## 35. Ma trận kết quả và mức ưu tiên sửa

Một mẫu biên bản:

| Mã | Điều kiện thử | Quan sát cần ghi | Kỳ vọng | Kết quả |
| --- | --- | --- | --- | --- |
| T01 | Slow network, lần tải đầu | Thời điểm h1, link và ảnh xuất hiện | H1/link sớm hơn hoặc không phải chờ ảnh mới có | Chưa thử |
| T02 | Block stylesheet nâng cấp | Heading, DOM order, form | Nội dung và thao tác còn nghĩa | Chưa thử |
| T03 | Disable mọi CSS | Chữ, link, label, focus thứ tự | HTML tự đủ ngữ nghĩa | Chưa thử |
| T04 | Block module JS | Nút JS-only, link, details | Nút chưa sẵn; native còn hoạt động | Chưa thử |
| T05 | Disable JS + reload | Nội dung chính, link, form | Không phụ thuộc script để có lõi HTML | Chưa thử |
| T06 | Block ảnh minh họa | Chú thích/alt, layout | Không mất ý nghĩa bài học | Chưa thử |
| T07 | Block font web | Chữ và nút | Có fallback đọc được | Chưa thử |
| T08 | API GET 500 | Status và vùng tin | Báo lỗi đúng, giữ bài học | Chưa thử |
| T09 | API JSON sai | Status và tin cũ | Không báo thành công giả | Chưa thử |
| T10 | API quá chậm | Pending và timeout | Không kẹt, có hướng thử lại | Chưa thử |
| T11 | Offline sau khi trang đã tải | Nội dung đã hiện và URL mới | Không hứa tải tài nguyên chưa cache | Chưa thử |
| T12 | Mở URL trực tiếp khi Offline | Có cache/service worker? | Kết quả đúng năng lực offline thực tế | Chưa thử |
| T13 | Form validation sai | Error và request | Chặn lỗi native khi áp dụng | Chưa thử |
| T14 | Form POST backend lỗi | Thông báo/thời điểm xác nhận | Không báo đã lưu sai | Chưa thử |
| T15 | Keyboard/zoom | Tab, Enter, Space, focus | Điều hướng native, tên điều khiển rõ | Chưa thử |

**Chưa thử** là trạng thái ban đầu của mẫu, **không phải kết quả đo**. Khi hoàn thành, điền PASS/FAIL/BLOCKED và bằng chứng đúng kịch bản, ví dụ request URL, response status, ảnh chụp vùng lỗi đã ẩn dữ liệu nhạy cảm và mô tả thao tác.

### Xếp mức ưu tiên

| Mức | Ví dụ | Lý do |
| --- | --- | --- |
| **Chặn phát hành** | CSS/JS lỗi khiến toàn bộ nội dung biến mất, form mất đường gửi, link quan trọng sai URL, trang báo đã lưu giả. | Người dùng không hoàn thành tác vụ hoặc nhận thông tin sai. |
| **Cao** | Không có tên lỗi rõ, mất dữ liệu đã nhập sau retry, nút JS-only bấm vô hiệu trước hydration. | Tác động trực tiếp khả năng sử dụng/truy cập. |
| **Trung bình** | Ảnh trang trí tải chậm nhưng bài học còn đầy đủ, font fallback có xê dịch nhẹ. | Chất lượng trải nghiệm cần cải thiện, không nhất thiết mất tác vụ. |
| **Theo bối cảnh** | Video phụ tải lỗi nhưng có transcript phù hợp. | Đánh giá theo mức độ quan trọng của nội dung media. |

**Mức ưu tiên không tự quyết định chỉ từ loại tài nguyên**: một ảnh sơ đồ có thể là nội dung học tập quan trọng; một module JS có thể chỉ dùng cho hiệu ứng trang trí. Hãy xem hậu quả với nhiệm vụ thật.

## 36. Các lỗi thiết kế thường lộ ra khi thử mạng chậm

| Phản mẫu | Vì sao hỏng khi tài nguyên chậm/lỗi? | Hướng sửa |
| --- | --- | --- |
| `<main id="app"></main>` rỗng và chỉ có JS render bài học | Module lỗi khiến nội dung chính không tồn tại. | Server/prerender gửi HTML có ích; JS nâng cấp. |
| Overlay toàn màn hình cho mọi request | API phụ chậm cũng chặn người dùng đọc trang. | Trạng thái chờ theo vùng nhỏ bị ảnh hưởng. |
| Link bằng `<div onclick>` | Không có hyperlink native khi JS chưa sẵn. | Dùng `<a href>` tới URL thật. |
| `href="#"` làm đường đi bài tiếp theo | Khi handler không chạy, link không tới bài. | Dùng URL bài học được server phục vụ. |
| Form chỉ có `button type="button"` gọi `fetch` | JS lỗi làm mất đường gửi. | Dùng form `action/method` và submitter native. |
| Hình chứa toàn bộ kiến thức, không có mô tả | Khi ảnh không tải, nội dung biến mất. | Văn bản HTML, alt, caption và mô tả chi tiết. |
| Toàn bộ nút hiển thị qua background image | CSS/ảnh lỗi làm mất tên/hành động. | Dùng văn bản button/link thật. |
| Màu đỏ là tín hiệu lỗi duy nhất | Không đủ khi không nhìn thấy màu hoặc CSS lỗi. | Thông báo lỗi bằng chữ và mô tả trường sai. |
| Spinner không bao giờ kết thúc | Request lỗi nhưng UI vẫn nói đang chờ. | Xử lý `catch/finally`, timeout khi thích hợp. |
| `aria-busy="true"` trên toàn trang mãi | Vùng có thể bị coi là còn cập nhật. | Chỉ đánh dấu vùng cần thiết, trả `false` khi kết thúc. |
| Nút JS-only bật trước khi listener gắn | Người dùng bấm trong thời điểm chưa hoạt động. | Disabled cho tới khi JS khởi tạo; thêm link dự phòng. |
| Báo “Đã tải” chỉ vì `fetch` resolve | HTTP 500 cũng có thể resolve. | Kiểm tra `response.ok` và dữ liệu. |
| Gắn HTML API qua `innerHTML` không kiểm soát | Có thể chèn markup không tin cậy. | Dùng `textContent` hoặc sanitize đúng ngữ cảnh. |
| Xóa toàn bộ form khi API lỗi | Mất dữ liệu người dùng nhập. | Giữ form và thông báo lỗi tại đúng vùng. |
| Retry POST tự động khi mất response | Có thể tạo giao dịch/bản ghi trùng. | Idempotency, tra trạng thái, hợp đồng backend. |
| Không gắn kích thước cho ảnh lớn | Ảnh tải chậm có thể làm trang nhảy. | `width/height`, bố cục responsive. |
| Lazy-load cả ảnh chính đầu trang | Có thể làm chậm nội dung trực quan quan trọng. | Chỉ dùng lazy khi phù hợp vị trí/ưu tiên. |
| Chỉ kiểm tra trang khi mạng nhanh và cache ấm | Không lộ khoảng chờ trước JS và CSS. | Test lần tải đầu có kiểm soát cache và throttling. |
| Chỉ nhìn HTTP 200 | Không thấy lỗi script, JSON hoặc backend nghiệp vụ. | Kiểm tra Console, UI, response và kết quả thật. |
| Ghi PASS khi API/route chưa triển khai | Không có bằng chứng tích cực. | Báo BLOCKED/Chưa thử, tạo fixture server nếu cần. |
| Thử “no CSS” nhưng chỉ chặn một file phụ | Style inline vẫn còn nên kết luận không đúng. | Vô hiệu toàn bộ CSS hoặc nêu chính xác phạm vi. |
| Thử “offline” sau khi trang đã cache rồi kết luận mọi URL offline | Cache/service worker có thể che mất nhu cầu mạng. | Thử lần đầu và quay lại trong môi trường kiểm soát. |

## 37. Quy trình sửa lỗi sau khi phát hiện FAIL

Một bài thực hành tốt không kết thúc ở chỗ chụp ảnh request màu đỏ.

### Bước 1: Viết lại hiện tượng ở góc nhìn người dùng

Ví dụ:

> Khi chặn `enhance.js`, nút “Kiểm tra tin mới” không hoạt động nhưng người dùng không thấy hướng dẫn nào khác.

Mô tả này hữu ích hơn “JS lỗi” vì nó ghi **tác động và bối cảnh**.

### Bước 2: Xác định tài nguyên hoặc điều kiện bị tác động

- URL nào bị chặn?
- Browser nhận HTTP response hay lỗi mạng?
- HTML chính có còn trong response không?
- Console có lỗi thực thi riêng không?
- Có service worker/cache làm kết quả khác kỳ vọng không?

### Bước 3: Đặt giả thuyết có thể kiểm chứng

Ví dụ: **nút được enable sẵn trong HTML nhưng listener chỉ gắn khi module tải xong**; khi module bị chặn, người dùng có nút nhìn như dùng được nhưng click không làm gì.

### Bước 4: Sửa nhỏ nhất cần thiết

```html
<button id="kiem-tra" type="button" disabled>
  Kiểm tra tin mới
</button>
<p>
  <a href="/thong-bao">
    Xem tin cập nhật trên trang riêng
  </a>
</p>
```

Script chỉ bật nút **sau khi gắn listener**. Với đường dự phòng, phải kiểm tra server thực sự cung cấp trang `/thong-bao`.

### Bước 5: Chạy lại cả FAIL và baseline

- Khi module bị chặn, nút chưa sẵn nhưng người dùng có đường dự phòng.
- Khi module hoạt động, nút thực sự chạy và xử lý lỗi API.
- Khi API lỗi, nội dung bài không biến mất.
- Khi form submit native, đường gửi không phụ thuộc tiện ích JS.

### Bước 6: Ghi bằng chứng

Ghi kết quả sửa bằng điều kiện/thiết bị, hành động và quan sát. Nếu chưa có backend cho link/form, **không tuyên bố đã hoàn tất hành trình**.

## 38. Checklist kiểm thử trước khi bàn giao dự án

### HTML và nội dung chính

- [ ] Response HTML chứa heading `h1`, đoạn nội dung và đường điều hướng cần thiết.
- [ ] Không phải đợi API để dựng toàn bộ `main`.
- [ ] Heading, list và section có cấu trúc ngữ nghĩa hợp lý.
- [ ] Có `<a href>` thật cho các đường điều hướng.
- [ ] Fragment link trỏ tới `id` tồn tại.
- [ ] Mở URL đích trực tiếp và refresh có kết quả đúng khi server online.

### Ảnh, CSS và media

- [ ] Ảnh thông tin có `alt` mang ý nghĩa.
- [ ] Nội dung quan trọng không nằm duy nhất trong ảnh/video.
- [ ] Ảnh có kích thước/tỉ lệ để hạn chế layout shift khi phù hợp.
- [ ] Chặn ảnh không làm mất bài học hoặc thông điệp thiết yếu.
- [ ] Chặn CSS ngoài không làm mất link/label/tác vụ chính.
- [ ] Tắt toàn bộ CSS vẫn đọc được cấu trúc và thứ tự nội dung.
- [ ] Font web bị lỗi vẫn có font dự phòng dễ đọc.
- [ ] Video quan trọng có lựa chọn phụ đề/transcript phù hợp khi có.

### JavaScript, API và trạng thái

- [ ] Tắt JavaScript + reload vẫn đọc được nội dung cốt lõi.
- [ ] Chặn module JS không khiến toàn trang rỗng.
- [ ] Nút chỉ có JS không giả vờ sẵn sàng trước khi listener gắn.
- [ ] API 200 sai dữ liệu không được coi là thành công.
- [ ] API HTTP lỗi và request lỗi mạng có thông điệp phù hợp.
- [ ] Vùng trạng thái có chữ rõ; `role="status"`/ARIA được dùng theo tình huống.
- [ ] Không có spinner vĩnh viễn hoặc `aria-busy` vĩnh viễn.
- [ ] Có cách thử lại GET có giới hạn khi phù hợp.
- [ ] Request phụ lỗi không xóa nội dung/chức năng chính.

### Biểu mẫu, bảo mật và kết quả

- [ ] Form có `action`, `method`, `name`, label, `type="submit"` phù hợp.
- [ ] Native validation và server validation được phân biệt.
- [ ] Có HTML lỗi và trang xác nhận từ backend khi cần.
- [ ] Không báo đã lưu chỉ vì click hoặc vì `fetch` bắt đầu.
- [ ] Không tự gửi lại POST có tác dụng phụ khi kết quả chưa rõ.
- [ ] Không ghi log token, mật khẩu, thông tin cá nhân vào bằng chứng.

### Đo lường và báo cáo

- [ ] Có thử mạng nhanh và mạng chậm theo điều kiện ghi rõ.
- [ ] Có thử cache lạnh/ấm theo mục tiêu, không lẫn hai trường hợp.
- [ ] Có kiểm tra Waterfall/Headers/Timing cho lỗi chính.
- [ ] Có thử bàn phím, zoom và viewport nhỏ.
- [ ] Có bảng PASS/FAIL/BLOCKED/Chưa thử kèm bằng chứng.
- [ ] Mọi can thiệp như request blocking được gỡ sau khi kết thúc.

## 39. Bài tập thực hành

Các bài dưới đây sử dụng **dự án mẫu ở mục 21–25**, trừ khi đề đưa mã khác. Cần nhớ: URL, dữ liệu API và các endpoint là **giả định cho bài học**; nếu chưa có server/mocks thì kết quả mạng chỉ được mô tả như **dự đoán**, không tự ghi PASS.

### Bài 1: Lập tiêu chí đạt cho trang HTML-first

Một trang có h1, đoạn giới thiệu, link nội trang, ảnh sơ đồ, nút kiểm tra tin và form POST. Hãy viết **sáu tiêu chí kiểm chứng** để xác định trang còn dùng được khi CSS/JS/API lỗi, trong đó ít nhất hai tiêu chí liên quan bàn phím và biểu mẫu.

### Bài 2: Mạng chậm và thứ tự xuất hiện

Trong Network, đặt profile làm chậm và Disable cache cho lần tải đầu. Khi HTML đã có h1 và link, ảnh còn tải, module JS còn pending. Người dùng có thể làm những việc gì? Việc gì chưa thể bảo đảm? Giải thích vì sao không nên chỉ nhìn sự kiện `load`.

### Bài 3: CSS ngoài lỗi

Chặn `/assets/enhance.css`. Trong dự án mẫu, những thành phần quan trọng nào phải còn? Vì sao kết quả này **chưa đủ** để kết luận trang hoạt động hoàn toàn không có CSS?

### Bài 4: Module JS bị 404

Chặn `/assets/enhance.js`. Dự đoán trạng thái nút `#kiem-tra-tin`, link `/thong-bao`, `details` và form. Nêu điều kiện để liên kết/form thật sự hoàn thành tác vụ ngoài browser.

### Bài 5: Khác biệt giữa JS disabled và module lỗi

Tắt JavaScript rồi reload và so sánh với việc JavaScript vẫn bật nhưng một module bị 404. Vì sao `noscript` không phải một hệ thống thông báo tự động cho mọi lỗi module?

### Bài 6: Ảnh không tải

Chặn `/media/so-do-dom.png`. Hãy đánh giá `alt`, `figcaption`, đoạn văn giải thích và kích thước ảnh trong mẫu. Nếu ảnh chứa một quy trình gồm nhiều bước không được mô tả ở chỗ khác, bạn sẽ sửa HTML thế nào?

### Bài 7: Thêm ảnh lazy

Một ảnh minh họa lớn nằm cuối bài. Viết thẻ `img` có `src`, `alt`, `width`, `height`, `loading="lazy"`. Khi nào bạn **không nên** áp dụng lazy cho ảnh khác?

### Bài 8: Font web bị chặn

Website dùng font ngoài và fallback system font. Khi chặn `.woff2`, chữ hiển thị nhưng nút quá hẹp, nội dung bị cắt. Hãy nêu ba hướng sửa và một cách kiểm tra lại.

### Bài 9: HTTP lỗi không làm `fetch()` tự reject

Cho:

```js
const response = await fetch("/api/tin-moi");
const data = await response.json();
status.textContent = "Đã tải!";
```

Server trả HTTP 500. Nêu lỗi giả định của code và sửa phần kiểm tra HTTP status và cấu trúc JSON.

### Bài 10: API trả JSON sai

Server trả HTTP 200 với:

```json
{"message": 42}
```

Module mẫu cần `message` là chuỗi không rỗng. Giao diện nên làm gì? Có nên thay nội dung cũ bằng “42” và báo thành công không?

### Bài 11: Request quá chậm

API GET không phản hồi trong khoảng thời gian chờ minh họa. Hãy giải thích nhiệm vụ của `AbortController`, `catch`, `finally`, `aria-busy` và nút thử lại. Vì sao 10 giây không phải thời lượng chuẩn cho mọi trang?

### Bài 12: Đường dự phòng không thật

HTML có `<a href="/thong-bao">Xem tin trên trang riêng</a>`, nhưng backend không phục vụ route này. Link có đúng ngữ nghĩa không? Vì sao chưa đủ để báo PASS cho hành trình người dùng? Đề xuất cách sửa.

### Bài 13: Form và phản hồi phía server

Tắt JavaScript rồi thử submit form `POST /phan-hoi`. Chỉ có HTML, trình duyệt có thể tạo request nào? Nêu ít nhất bốn điều backend cần có để xác nhận tác vụ trọn vẹn.

### Bài 14: Offline với cache

Một người vừa tải bài học khi online, sau đó chuyển Offline và vẫn đọc được trang đang mở. Người khác mở URL mới ở tab chưa có cache và thấy lỗi mạng. Kết quả có mâu thuẫn không? Vì sao không thể suy ra offline support tổng quát chỉ từ lần thử đầu?

### Bài 15: Chỉ số đẹp nhưng trải nghiệm không dùng được

Trang có FCP sớm nhưng chỉ có chữ “Đang tải…”, sau đó API lỗi và không xuất hiện bài học. Điều gì sai với cách đánh giá chỉ dựa trên FCP? Đề xuất một tiêu chí dựa vào HTML thực.

### Bài 16: Phân biệt DevTools Request blocking và HTTP 500

Bạn dùng Network request blocking để chặn `/api/tin-moi` rồi báo rằng đã kiểm thử “server trả 500”. Tại sao kết luận này sai? Muốn kiểm tra nhánh HTTP 500 thực sự, cần điều kiện nào?

### Bài 17: Chống xê dịch khi ảnh tải muộn

Hãy viết một thẻ ảnh `/media/so-do-dom.png` với tỷ lệ 2:1, có alt và CSS responsive. Nêu cách quan sát xê dịch bố cục khi mạng chậm.

### Bài 18: Thử lại GET so với POST

GET tải tin mới bị lỗi mạng, POST gửi phản hồi bị mất response. Tác vụ nào thường dễ cho thử lại hơn? Vì sao không thể mặc định retry POST? Hãy nêu một cơ chế backend để hỗ trợ kiểm tra/khử trùng lặp.

### Bài 19: Tạo biên bản lỗi có căn cứ

Điền một báo cáo ngắn cho tình huống:

> Khi chặn module JS, nút “Kiểm tra tin mới” vẫn hiển thị như hoạt động nhưng click không làm gì, và không có link trang tin.

Báo cáo phải có **điều kiện thử, bước tái hiện, kết quả thực, kỳ vọng, giả thuyết nguyên nhân, hướng sửa và bước kiểm tra lại**.

### Bài 20: Dự án kiểm thử hoàn chỉnh

Thiết kế một kế hoạch gồm ít nhất **12 kịch bản** cho trang học HTML có ảnh, CSS ngoài, module JS, API GET, form POST và liên kết bài tiếp theo. Kế hoạch cần:

- Tách lỗi HTML chính, CSS, JavaScript, ảnh, font và API.
- Có mạng chậm, offline và kiểm soát cache.
- Có bài thử bàn phím, focus và thông báo trạng thái.
- Có trường hợp backend lỗi hoặc route không tồn tại.
- Có tiêu chí đạt/trượt và bằng chứng Network/DOM/kết quả nghiệp vụ.
- Không dùng dữ liệu cá nhân thật và không tuyên bố PASS cho endpoint chưa có.

<details>
<summary>Gợi ý tự đối chiếu và đáp án</summary>

**Bài 1.** Ví dụ sáu tiêu chí: (1) h1/đoạn giới thiệu có sẵn trong HTML response; (2) link fragment hoạt động khi JS tắt; (3) `details/summary` mở/đóng bằng bàn phím; (4) form có label/name/action/method và submit native; (5) ảnh bị chặn vẫn có đoạn văn/alt giúp hiểu ý; (6) API lỗi chỉ báo lỗi vùng tin chứ không xóa bài học. Đường POST chỉ đạt hoàn chỉnh khi server xử lý thật.

**Bài 2.** Khi các phần tử đã tồn tại trong DOM, người dùng có thể đọc h1, đoạn chữ, dùng link, đi bằng Tab và mở `details`. Nút JS-only có thể chưa hoạt động; ảnh/API có thể chưa có. `load` là một mốc tải tài liệu, không phản ánh duy nhất nội dung hữu ích đã sẵn lúc nào.

**Bài 3.** Heading, đoạn, link, details, label, form và chữ trạng thái phải còn. CSS inline trong `<style>` vẫn hoạt động, nên đây mới là bài thử **stylesheet nâng cấp lỗi**. Muốn kiểm tra hoàn toàn không CSS, phải tắt cả CSS inline/ngoài trong môi trường test thích hợp.

**Bài 4.** Nút kiểm tra tin ban đầu disabled; link dự phòng tồn tại và có hành vi hyperlink; details mở/đóng native; form có thể gửi request bằng HTML. Link/form cần route thực ở server để hoàn tất tác vụ.

**Bài 5.** Tắt JS ảnh hưởng toàn bộ scripting; module bị 404 là lỗi một tài nguyên khi scripting vẫn bật. `noscript` không tự hiện chỉ vì module tải lỗi. Baseline phải có nội dung/link/form sẵn, không chỉ một thông báo `noscript`.

**Bài 6.** Mẫu có `alt` mô tả cấu trúc, figcaption và đoạn văn nêu ý chính; ảnh có tỉ lệ dự kiến. Với sơ đồ phức tạp, thêm danh sách các bước hoặc mô tả chi tiết bằng HTML gần ảnh để không mất nội dung khi ảnh lỗi.

**Bài 7.**

```html
<img src="/media/vi-du-cuoi-bai.png"
     width="800" height="450"
     loading="lazy"
     alt="Ảnh chụp ví dụ form HTML có nhãn và nút gửi">
```

Không mặc định lazy-load ảnh quan trọng ngay đầu viewport, nơi trì hoãn có thể làm chậm nội dung chính.

**Bài 8.** Dùng font stack có fallback; tránh nút có width/height cố định quá nhỏ; cho nội dung wrap và bảo đảm khoảng cách/line-height; kiểm tra ở viewport nhỏ và zoom. Sau sửa, chặn font lại và test bàn phím/focus để xem chữ còn nguyên.

**Bài 9.** `fetch()` thường resolve với status 500; `response.json()` có thể còn lỗi nếu server trả HTML. Sửa:

```js
try {
  const response = await fetch("/api/tin-moi");
  if (!response.ok) throw new Error("HTTP " + response.status);
  const data = await response.json();
  if (!data || typeof data.message !== "string") {
    throw new Error("INVALID_DATA");
  }
  status.textContent = "Đã kiểm tra tin mới.";
} catch {
  status.textContent = "Chưa tải được tin mới.";
}
```

Khi dùng thực tế, cần kiểm tra thêm tính hợp lệ của nội dung và không tuyên bố một kết quả nghiệp vụ chưa xác nhận.

**Bài 10.** Không. Giữ nội dung cũ, hiển thị thông báo chưa tải được dữ liệu hợp lệ, cho thử lại hoặc link dự phòng. `42` không đáp ứng hợp đồng chuỗi không rỗng.

**Bài 11.** AbortController có thể hủy yêu cầu/chờ trong phạm vi browser; catch nêu lỗi/timeout, finally dọn timer và trả `aria-busy=false`, khôi phục nút. Giá trị 10 giây phải được điều chỉnh bằng nhu cầu, đo lường, quy mô dữ liệu và điều kiện mạng thực.

**Bài 12.** `a href` có ngữ nghĩa điều hướng đúng nhưng route trả 404 nên hành trình chưa hoàn chỉnh. Cần triển khai GET `/thong-bao` với HTML có ích hoặc sửa `href` sang URL đang phục vụ thật; không thay bằng `onclick` giả.

**Bài 13.** Trình duyệt có thể tạo POST chứa `email` và `noi-dung` sau validation native. Server cần route/method; xác thực/phân quyền/CSRF protection theo nghiệp vụ; server-side validation; phản hồi lỗi có thể sửa và trang xác nhận kết quả; kiểm soát gửi trùng khi cần. HTML không tự lưu.

**Bài 14.** Không mâu thuẫn. Trang đã mở có DOM/nội dung hoặc asset cache; URL mới chưa cache có thể không tải được. Muốn đánh giá offline, thử truy cập lần đầu, cache ấm, service worker và các tài nguyên thực cần cho hành trình.

**Bài 15.** FCP chỉ cho biết có nội dung được vẽ, không chứng minh bài học có mặt. Kiểm tra HTML response/View Source có h1, nội dung chính và link sử dụng được trước API.

**Bài 16.** Request blocking từ DevTools khiến request bị chặn, không phải server đã trả HTTP 500. Muốn thử nhánh 500, dùng backend test/mocks/response override có thể tạo **một response HTTP 500** rồi xác minh status trong Network và thông điệp UI.

**Bài 17.**

```html
<img src="/media/so-do-dom.png"
     width="640" height="320"
     style="max-width:100%;height:auto;"
     alt="Cây DOM: html chứa head và body">
```

Throttle mạng, quan sát bố cục trước/sau ảnh tải, kiểm tra Layout Shifts hoặc vùng tương ứng trong Performance khi công cụ hỗ trợ.

**Bài 18.** GET đọc dữ liệu thường thích hợp retry có kiểm soát; POST có tác dụng phụ có thể đã được server xử lý dù response mất. Có thể dùng idempotency key, mã tham chiếu hoặc endpoint kiểm tra trạng thái để tránh gửi trùng.

**Bài 19.** Ví dụ báo cáo:

```text
Điều kiện: JS bật, request blocking /assets/enhance.js.
Bước: Reload; click nút Kiểm tra tin mới.
Kết quả: Click không có hành vi; không có link dự phòng.
Kỳ vọng: Tiện ích chưa sẵn phải được thông báo,
         nội dung bài và đường xem tin vẫn dùng được.
Giả thuyết: Button enabled từ HTML trước khi listener gắn;
            không có URL dự phòng.
Sửa: Đặt button disabled ban đầu, thêm a href="/thong-bao";
     chỉ enable sau khi gắn listener.
Kiểm tra lại: Chặn module, bỏ chặn module, thử API lỗi;
              xác minh server có GET /thong-bao.
```

**Bài 20.** Có thể dùng ma trận ở mục 26 hoặc 35 làm nền. Tối thiểu: (1) baseline bình thường; (2) Slow network lần đầu; (3) Disable cache/cold load; (4) CSS ngoài bị chặn; (5) toàn bộ CSS vô hiệu; (6) module bị chặn; (7) JS disabled + reload; (8) ảnh 404; (9) font bị chặn; (10) API 500; (11) API JSON sai; (12) API timeout; (13) Offline/cold cache; (14) link đích 404; (15) form sai ràng buộc; (16) POST thành công/lỗi backend; (17) keyboard/zoom. Mỗi ca ghi điều kiện, request thực, điều người dùng làm, kỳ vọng, kết quả và bằng chứng. Nếu endpoint chưa có, trạng thái là BLOCKED/Chưa thử chứ không phải PASS.

</details>

## 40. Tài liệu tham khảo

- [WHATWG HTML Living Standard — Scripting](https://html.spec.whatwg.org/multipage/scripting.html): cách xử lý `script`, `noscript` và module trong tài liệu HTML.
- [WHATWG HTML Living Standard — Links](https://html.spec.whatwg.org/multipage/links.html): tài nguyên liên kết và thuộc tính của link.
- [WHATWG HTML Living Standard — Embedded content](https://html.spec.whatwg.org/multipage/embedded-content.html): `img`, video và tài nguyên nhúng.
- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): biểu mẫu native, dữ liệu và gửi request.
- [MDN — How browsers work](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/How_browsers_work): parsing, DOM, CSSOM và quá trình render.
- [MDN — HTML image element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): `alt`, kích thước, lazy loading.
- [MDN — HTML script element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script): `defer`, `async` và module.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch): request, response, kiểm tra `ok` và lỗi.
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController): điều khiển hủy tác vụ async có hỗ trợ.
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching): cache và sự khác nhau giữa tải lần đầu/quay lại.
- [Chrome DevTools — Network features reference](https://developer.chrome.com/docs/devtools/network/reference/): request headers, timing, waterfall, payload.
- [Chrome DevTools — Network request blocking](https://developer.chrome.com/docs/devtools/network-request-blocking/): mô phỏng việc tài nguyên không tải.
- [Chrome DevTools — Performance panel](https://developer.chrome.com/docs/devtools/performance/): kiểm tra hoạt động tải và tương tác.
- [web.dev — Largest Contentful Paint](https://web.dev/articles/lcp): ý nghĩa của LCP và nguồn đo.
- [web.dev — Optimize Cumulative Layout Shift](https://web.dev/articles/optimize-cls): nguyên nhân xê dịch bố cục.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): alt và nội dung thay thế.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn và lỗi biểu mẫu.
- [MDN — ARIA live regions](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions): cập nhật trạng thái dễ tiếp cận.

## 41. Ghi nhớ

- **Kiểm thử trang với mạng chậm là kiểm thử khả năng sử dụng, không chỉ thời gian hoàn tất tải.** Khi HTML đã tới, người dùng cần đọc được nội dung và theo những liên kết native phù hợp.
- **Thử riêng từng lỗi tài nguyên:** CSS, JavaScript, ảnh, font, media, API và tài liệu HTML chính có hậu quả khác nhau.
- **Network throttling, Offline, Request blocking và HTTP 500 không phải cùng một tình huống.** Chọn đúng cách tạo lỗi và ghi lại điều kiện.
- **HTML-first giảm phụ thuộc tài nguyên phụ**, nhưng không tự mang lại offline đầy đủ hoặc chức năng backend khi server không có.
- **Trình bày nội dung quan trọng bằng HTML thật**, dùng heading/list/link/label; ảnh có alt và không giữ độc quyền kiến thức.
- **CSS lỗi không được làm mất tên hoặc khả năng thao tác.** Hãy thử cả stylesheet ngoài bị chặn lẫn toàn bộ CSS không hoạt động.
- **JS chưa sẵn sàng không được biến nút thành bẫy.** Link/form native có đường đi khi server hỗ trợ; tính năng JS-only nên được đánh dấu chưa sẵn.
- **API lỗi phải được thông báo bằng chữ, đúng phạm vi.** Không xóa nội dung chính, không nói thành công khi `response.ok` hoặc cấu trúc dữ liệu chưa đạt.
- **Không retry POST có tác dụng phụ mù quáng** khi response bị mất; kết quả server có thể chưa rõ.
- **`width/height` của ảnh và layout ổn định** giúp hạn chế xê dịch khi ảnh đến muộn; `loading="lazy"` chỉ dùng khi phù hợp.
- **Đo có đối chứng:** cùng cấu hình cache, mạng, CPU và viewport trước/sau sửa; phân biệt đo trong phòng lab với trải nghiệm người dùng thật.
- **Ghi FAIL/BLOCKED/Chưa thử trung thực**, không coi một URL minh họa hay một code snippet là bằng chứng endpoint hoạt động.

Trong **WEB_HTML**, thực hành tải chậm và tài nguyên lỗi giúp người học nhìn thấy giá trị của **cấu trúc tài liệu đúng ngữ nghĩa, nội dung có sẵn, liên kết thực và biểu mẫu native**. Khi trang giữ được thông tin quan trọng, phản hồi đúng về lỗi và cung cấp đường tiếp theo phù hợp, người dùng vẫn có thể hoàn thành phần cốt lõi của công việc ngay cả khi CSS, JavaScript, ảnh, API hoặc mạng hoạt động không như dự kiến.
