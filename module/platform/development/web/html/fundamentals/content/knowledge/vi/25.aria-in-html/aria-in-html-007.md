# Live region và thông báo thay đổi mà không gây gián đoạn quá mức

Một trang học HTML có thể tải thêm kết quả tìm kiếm, lưu bản nháp, kiểm tra biểu mẫu hoặc tiếp nhận tin nhắn **mà không điều hướng sang trang khác**. Người nhìn thấy màn hình thường nhận ra một dòng trạng thái mới. Nhưng người dùng trình đọc màn hình đang tập trung vào ô nhập hoặc một đoạn nội dung khác có thể **không biết gì đã thay đổi**.

**ARIA live region** giúp công nghệ hỗ trợ nhận biết những cập nhật trong DOM. Tuy nhiên, dùng quá nhiều vùng sống (*live region*) hoặc đặt mọi thông báo thành mức khẩn cấp sẽ gây tác dụng ngược: phần mềm đọc màn hình có thể liên tục ngắt lời, đọc lại cả vùng dài hoặc bỏ qua thông tin thật sự quan trọng.

Mục tiêu của bài này là thiết kế một thông báo **đúng nội dung, đúng mức ưu tiên, đúng thời điểm** mà vẫn giữ người dùng kiểm soát công việc của họ.

Bài thuộc chương **ARIA trong HTML** của module **WEB_HTML**. Kiến thức kết hợp ngữ nghĩa HTML, DOM, kiểm tra và gửi form, khả năng tiếp cận và *progressive enhancement*: trang vẫn phải có nội dung chính và hành vi dự phòng khi CSS, JavaScript hoặc mạng tải chậm hay gặp lỗi.

Sau bài học, bạn có thể:

1. Nhận ra cập nhật nào cần live region và cập nhật nào chỉ cần HTML bình thường.
2. Phân biệt `aria-live="off"`, `polite`, `assertive` và các role `status`, `alert`, `log`, `timer`.
3. Dùng `aria-atomic`, `aria-relevant` và `aria-busy` đúng chức năng.
4. Viết JavaScript cập nhật văn bản trạng thái mà không cướp focus, đọc lặp hoặc phát thông báo cho từng phím gõ.
5. Thiết kế thông báo lỗi biểu mẫu, kết quả tìm kiếm, tiến độ tải và nội dung mới theo mức độ quan trọng.
6. Phân biệt **thông báo bằng live region** với **điều hướng focus** khi xuất hiện một ngữ cảnh tương tác mới.
7. Kiểm thử bằng trình đọc màn hình, bàn phím và điều kiện mạng không ổn định.
8. Giữ đường thực hiện HTML gốc khi JavaScript không tải, đồng thời xác thực kết quả thật từ máy chủ.

## 1. Vấn đề: có thay đổi trên màn hình nhưng không có thay đổi ngữ cảnh

Giả sử người học nhập từ khóa “biểu mẫu”, sau đó ứng dụng lọc danh sách bài học mà không tải lại trang:

~~~html
<label for="keyword">Tìm bài học</label>
<input id="keyword" type="search" name="q">

<p id="result-count">Có 8 bài học phù hợp.</p>
<ul id="results">
  <li><a href="/html/forms">Tạo biểu mẫu HTML</a></li>
  <li><a href="/html/validation">Kiểm tra dữ liệu biểu mẫu</a></li>
</ul>
~~~

Nếu script thay dòng `#result-count` thành “Có 2 bài học phù hợp”, người nhìn thấy giao diện dễ nhận ra. Người đang nghe trình đọc màn hình tại ô tìm kiếm có thể **không được thông báo** chỉ vì chữ ở nơi khác thay đổi.

Đánh dấu trạng thái thích hợp:

~~~html
<p id="result-count" role="status"></p>
~~~

Sau đó script cập nhật nội dung, chẳng hạn:

~~~javascript
const count = document.querySelector("#result-count");

if (count) {
  count.textContent = "Có 2 bài học phù hợp.";
}
~~~

`role="status"` cho biết đây là **thông tin trạng thái có thể thay đổi**. Công nghệ hỗ trợ có thể công bố nó khi thuận tiện **mà không yêu cầu focus rời ô tìm kiếm**.

### Hai hướng sai thường gặp

- **Không phát tín hiệu:** chỉ thay chữ ngoài vùng focus và mong trình đọc màn hình tự nhận biết.
- **Phát tín hiệu quá mức:** đưa focus tới bộ đếm, dùng `alert()` của JavaScript hoặc `role="alert"` cho mỗi ký tự người dùng nhập.

Thiết kế đúng thường là **một thông báo ngắn, có thể được nhận biết bằng máy, ở mức `polite`** sau khi kết quả đã ổn định.

## 2. Khi nào một thay đổi được coi là thông báo trạng thái?

Không phải mọi thành phần DOM vừa được thêm vào đều cần live region. Xem sự khác biệt:

| Thay đổi | Có thường cần thông báo không? | Cách phù hợp |
| --- | --- | --- |
| Tìm kiếm trả 12 kết quả mới | **Có**, nếu danh sách được thay trong cùng trang mà không điều hướng. | Thông báo ngắn “Đã tìm thấy 12 bài học” trong `status`. |
| Nội dung danh sách có 12 liên kết | Không cần đọc toàn bộ như một thông báo. | Danh sách `<ul>`/`<ol>` có ngữ nghĩa và điều hướng bình thường. |
| Bản nháp được máy chủ xác nhận đã lưu | **Có**, nếu trạng thái thay đổi mà không chuyển trang. | “Đã lưu bản nháp” với `status`. |
| Một nút nhận focus khi người dùng Tab | Thường không cần live region. | Tên/trạng thái native và quản lý focus bình thường. |
| Một trang mới mở sau khi gửi form | Không tự động cần live region. | Trang có `<title>`, `<h1>` và thông báo kết quả rõ ràng. |
| Thêm tin nhắn mới vào luồng hội thoại | Có thể cần khi người dùng đang theo dõi. | `role="log"` hoặc thông báo tóm tắt tùy ngữ cảnh. |
| Bật/tắt checkbox | Không cần đọc lại toàn form. | Checkbox native công bố trạng thái checked. |
| Đồng hồ cập nhật từng giây | Thường **không nên** thông báo từng giây. | `role="timer"` hoặc hiển thị thời gian, thông báo mốc quan trọng riêng. |
| Xuất hiện lỗi ngăn hoàn thành biểu mẫu | **Có**, hoặc cần focus đến tổng quan lỗi. | Chọn phương án thông báo phù hợp, tránh vừa alert vừa chuyển focus lặp. |

Đối với **WCAG 2.2, tiêu chí 4.1.3 Status Messages (mức AA)**, các thông báo trạng thái trong nội dung dùng markup cần được xác định bằng vai trò hoặc thuộc tính để công nghệ hỗ trợ có thể trình bày **mà không buộc focus tới chúng**. Tiêu chí nói về **thông báo trạng thái**, không yêu cầu mọi thay đổi nội dung phải là một live region.

Quan trọng: một bảng kết quả mới có thể chứa nhiều hàng, nhưng thông báo cần thiết thường chỉ là **“Đã tìm thấy 12 kết quả”**, không phải đọc toàn bộ bảng từ đầu.

## 3. `aria-live`: ba mức ưu tiên

Thuộc tính `aria-live` nói với công nghệ hỗ trợ cách ưu tiên **các thay đổi nội dung trong một vùng**.

| Giá trị | Ý nghĩa | Dùng khi nào? |
| --- | --- | --- |
| `off` | Không yêu cầu thông báo thay đổi trong nền theo mô hình live region; người dùng vẫn có thể đọc nội dung khi điều hướng đến. | Nội dung động không cần thông báo tự động, hoặc vùng mà việc đọc liên tục gây phiền. |
| `polite` | Yêu cầu thông báo ở **thời điểm thuận tiện**, thường sau khi lời đang đọc kết thúc hoặc người dùng tạm dừng. | Kết quả tìm kiếm, lưu nháp, thay đổi bộ lọc, cập nhật không khẩn cấp. |
| `assertive` | Yêu cầu thông báo **sớm**, có thể cắt hàng đợi đọc hoặc ngắt lời. | Thông tin **thật sự cấp bách**, nếu chậm thông báo sẽ ảnh hưởng quyết định hoặc an toàn của người dùng. |

### Ví dụ `polite`

~~~html
<p id="save-status" aria-live="polite"></p>
~~~

~~~javascript
const saveStatus = document.querySelector("#save-status");
if (saveStatus) {
  saveStatus.textContent = "Bản nháp đã được lưu.";
}
~~~

Thông báo không nên giật focus khỏi người dùng đang gõ. Khi cần giữ thông tin lâu để họ tự xem lại, **đoạn văn bản vẫn nên hiển thị trên màn hình**, thay vì chỉ có tiếng nói.

### Ví dụ `assertive`

~~~html
<p id="urgent-message" aria-live="assertive"></p>
~~~

~~~javascript
const urgent = document.querySelector("#urgent-message");
if (urgent) {
  urgent.textContent =
    "Phiên làm bài đã kết thúc. Bạn không thể tiếp tục nộp đáp án.";
}
~~~

Chỉ dùng mức này nếu tình huống **thực sự đòi hỏi chú ý ngay**. Không nên phát thông báo khẩn cấp cho những việc thường gặp như “Đã chọn danh mục”, “Tìm thấy 3 kết quả” hay “Đã gõ thêm một ký tự”.

### `assertive` không phải lệnh tuyệt đối

WAI-ARIA quy định mức ưu tiên như một **gợi ý mạnh** cho trình duyệt và công nghệ hỗ trợ. Hành vi thực tế phụ thuộc phần mềm đọc màn hình, hệ điều hành, cách cấu hình và hoạt động hiện tại. Một số thông báo `polite` có thể được đọc sớm hơn, một số `assertive` có thể ngắt lời; **không bảo đảm chính xác giây hay thứ tự phát âm**.

### `off` không phải `hidden`

~~~html
<p aria-live="off">Đồng hồ đang chạy: 01:23</p>
~~~

Nội dung vẫn có thể **nhìn thấy và đọc khi điều hướng tới**. `off` không phải lệnh ẩn khỏi DOM hay accessibility tree; nó chỉ nói rằng cập nhật **không cần thông báo tự động theo cơ chế live region trong trạng thái thông thường**.

Không cần thêm `aria-live="off"` vào mọi đoạn văn tĩnh. Thuộc tính chỉ có ý nghĩa khi bạn đang quản lý vùng có nội dung cập nhật.

## 4. `role="status"`: lựa chọn mặc định cho cập nhật ít khẩn cấp

Với các thông báo thông thường, dùng:

~~~html
<p id="filter-status" role="status"></p>
~~~

Theo WAI-ARIA:

- `role="status"` có **`aria-live="polite"` ngầm định**.
- `role="status"` có **`aria-atomic="true"` ngầm định**.
- Mục đích là cung cấp thông tin tư vấn/trạng thái, **không quan trọng tới mức phải dùng alert**.
- **Không đưa focus tới status chỉ vì văn bản của nó thay đổi.**

Do đó, hai mẫu sau có ý nghĩa gần nhau khi mục đích chỉ là một câu trạng thái:

~~~html
<p id="status-a" role="status"></p>

<p id="status-b" aria-live="polite" aria-atomic="true"></p>
~~~

Ưu tiên `role="status"` khi nó diễn tả đúng **bản chất của vùng**. Không bắt buộc lặp:

~~~html
<p role="status" aria-live="polite" aria-atomic="true"></p>
~~~

Việc lặp thuộc tính cùng giá trị đôi khi được dùng để tương thích với các kết hợp trình duyệt/trình đọc màn hình cụ thể, nhưng không phải “càng nhiều ARIA càng tốt”. Đặc biệt tránh ghép vai trò alert với thuộc tính live lặp một cách tùy tiện vì có thể dẫn tới **đọc hai lần** ở một số môi trường.

### Đặt tên status có cần thiết?

~~~html
<h2 id="sync-title">Đồng bộ dữ liệu</h2>
<p role="status" aria-labelledby="sync-title"></p>
~~~

Khi nhiều vùng trạng thái có vai trò khác nhau, tên có thể giúp xác định nguồn cập nhật. Nhưng với một thông báo ngắn, rõ ngữ cảnh, **không bắt buộc** thêm `aria-label`; một số screen reader có thể đọc cả tên và nội dung, gây dài dòng.

**Giữ vùng sống nhỏ** là cách thiết kế tốt hơn gắn `role="status"` lên cả một trang hoặc một panel dài.

## 5. `role="alert"`: chỉ dùng khi gián đoạn là cần thiết

`role="alert"` phù hợp với một thông điệp **quan trọng, có tính thời điểm**, khi người dùng cần biết sớm mà không nhất thiết chuyển focus.

~~~html
<p id="critical-error" role="alert"></p>
~~~

Theo WAI-ARIA:

- `role="alert"` có **`aria-live="assertive"` ngầm định**.
- `role="alert"` có **`aria-atomic="true"` ngầm định**.
- Nó **không phải hộp thoại** và không yêu cầu người dùng bấm đóng.
- Thông báo không tự trở thành nơi nhận focus.

Ví dụ ứng dụng đang cho phép người dùng nộp bài, nhưng máy chủ vừa xác nhận khóa nộp trước hạn và yêu cầu này **ngay lập tức thay đổi khả năng thao tác**:

~~~javascript
const alertRegion = document.querySelector("#critical-error");

if (alertRegion) {
  alertRegion.textContent =
    "Cổng nộp bài đã đóng. Không thể nộp thêm bài làm.";
}
~~~

Điều kiện “máy chủ vừa xác nhận” quan trọng: không tự phát cảnh báo cấp bách dựa trên suy đoán. Với lỗi nhập dữ liệu có thể sửa bình thường, đa số trường hợp **không cần** alert mức cao.

### Không dùng alert cho trạng thái chờ hoặc kết quả lọc

~~~html
<!-- Dễ làm gián đoạn quá mức -->
<div role="alert" id="search-notice"></div>
~~~

Nếu cứ sau mỗi phím nhập lại cập nhật `#search-notice` thành “Tìm thấy 8 kết quả”, “Tìm thấy 7 kết quả”… screen reader có thể liên tục ngắt việc người dùng đang nhập. Hãy dùng một `status`, gộp hoặc chờ thao tác ổn định.

### Alert khác alertdialog

| Vai trò | Ý nghĩa | Focus và tương tác |
| --- | --- | --- |
| `alert` | Thông báo khẩn, **không đòi hỏi tương tác trực tiếp**. | Thường không chuyển focus chỉ để công bố. |
| `alertdialog` | Hộp thoại cảnh báo **cần người dùng đưa ra phản hồi**. | Phải thiết kế mô hình dialog, focus và cách đóng phù hợp. |
| `status` | Cập nhật thông thường, không khẩn. | Giữ focus ở công việc đang làm. |

Nếu cần “Bạn có chắc muốn xóa vĩnh viễn?” và yêu cầu người dùng lựa chọn, **một modal `<dialog>` đúng cấu trúc** thường phù hợp hơn một `<div role="alert">` đơn thuần.

## 6. Những role khác: `log`, `timer`, `progressbar` và `output`

Không phải mọi dữ liệu thay đổi đều cần `role="status"`. Chọn HTML/ARIA theo ngữ nghĩa.

| Trường hợp | Gợi ý | Điều phải tránh |
| --- | --- | --- |
| Danh sách tin nhắn/bản ghi mới theo thứ tự | `role="log"`, có tên dễ tiếp cận, thông báo phần mới. | Đọc lại toàn bộ lịch sử mỗi lần thêm một dòng. |
| Đồng hồ đếm ngược cập nhật mỗi giây | `role="timer"`, live mặc định `off`. | `aria-live="assertive"` cho từng giây. |
| Tỷ lệ tiến độ một công việc | `<progress>` với `<label>`, hoặc `role="progressbar"` cho widget tùy chỉnh. | Nghĩ 1% thay đổi phải thành một câu thông báo. |
| Kết quả phép tính hiển thị ở form | `<output>` có ngữ nghĩa đầu ra, tùy tình huống. | Lặp thêm nhiều live region trên cùng kết quả gây đọc hai lần. |
| Nội dung tĩnh giải thích hình thức nhập | `<p>`, `<small>` gắn `aria-describedby` khi cần. | Dùng live region dù nội dung không thay đổi. |

### `role="log"`

`log` mô tả một chuỗi mục có thứ tự thời gian hoặc thứ tự xuất hiện, ví dụ cuộc hội thoại. Nó có mức `polite` ngầm định; `aria-atomic` thường là `false` để **không đọc lại toàn bộ log** khi có tin mới.

~~~html
<h2 id="messages-heading">Tin nhắn của nhóm học</h2>
<div id="messages"
     role="log"
     aria-labelledby="messages-heading"
     aria-relevant="additions"
     aria-atomic="false">
  <ol id="message-list">
    <li>Huyền: Mình đã hoàn thành phần form.</li>
  </ol>
</div>
~~~

Khi script thêm một `li` mới, chỉ phần mới nên được ưu tiên công bố. Người dùng vẫn có thể đi tới danh sách và đọc lịch sử theo cách thông thường.

### `role="timer"`

~~~html
<p>
  Thời gian còn lại:
  <span id="remaining-time" role="timer">05:00</span>
</p>
~~~

`role="timer"` có mức `aria-live="off"` ngầm định: **không thông báo từng giây**. Nếu sắp hết giờ và tình trạng này thật sự quan trọng, bạn có thể dùng **một vùng status/alert riêng** để báo mốc phù hợp (ví dụ còn 1 phút), không làm chính timer liên tục cắt lời.

### `<progress>`

~~~html
<label for="upload-progress">Tiến độ truyền tệp</label>
<progress id="upload-progress" max="100" value="40">40%</progress>

<p id="upload-message" role="status"></p>
~~~

Thanh tiến độ mang ngữ nghĩa tiến độ; chỉ cập nhật `#upload-message` khi có mốc đáng kể như **bắt đầu gửi**, **đã gửi đủ byte** hoặc **máy chủ xác nhận đã xử lý**. Gửi đủ byte **không đồng nghĩa** máy chủ đã lưu/kiểm tra thành công. Không hứa phần trăm thật nếu ứng dụng không đo được dữ liệu.

### `<output>`

~~~html
<form action="/du-toan" method="get">
  <label for="hours">Số giờ học</label>
  <input id="hours" name="hours" type="number" min="1" value="2">
  <output id="estimate" for="hours">2 giờ</output>
  <button type="submit">Xem chi tiết</button>
</form>
~~~

`<output>` là phần tử kết quả tính toán có liên hệ với điều khiển. Nó được ánh xạ thành một dạng status trong một số ngữ cảnh, nhưng mức độ công bố thay đổi **có thể khác giữa trình duyệt/trình đọc màn hình**. Khi kết quả là thông tin cần thông báo, hãy kiểm thử thực tế và **tránh thêm role/aria-live chồng lặp** không cần thiết.

## 7. Đặt live region vào DOM trước khi thay nội dung

Một live region thường được nhận biết tốt nhất khi **vùng chứa đã tồn tại trong DOM và accessibility tree trước khi nội dung thay đổi**:

~~~html
<p id="request-status" role="status"></p>
~~~

Sau khi có phản hồi:

~~~javascript
const requestStatus = document.querySelector("#request-status");
if (requestStatus) {
  requestStatus.textContent = "Đã tìm thấy 12 bài học phù hợp.";
}
~~~

Vì trình duyệt và công nghệ hỗ trợ đã có cơ hội biết về `role="status"`, việc cập nhật con của nó dễ được công bố hơn so với thêm cả phần tử và nội dung **trong cùng một lần thao tác DOM**.

### Mẫu kém ổn định: tạo cả vùng và thông báo cùng lúc

~~~javascript
const region = document.createElement("p");
region.setAttribute("role", "status");
region.textContent = "Đã tìm thấy 12 bài học.";
document.body.append(region);
~~~

Mã này **có thể tạo thông báo nhìn thấy**, nhưng **không đáng tin** để bảo đảm screen reader sẽ đọc ở mọi môi trường. Chưa chắc vùng sống đã được đăng ký trước lúc nội dung xuất hiện.

### Nếu bắt buộc tạo live region bằng JavaScript

Hãy tạo vùng rỗng **trước**, đưa nó vào DOM rồi cập nhật ở một tác vụ sau:

~~~javascript
const region = document.createElement("p");
region.setAttribute("role", "status");
document.body.append(region);

// Minh họa phân tách thời điểm tạo và thời điểm cập nhật.
setTimeout(() => {
  region.textContent = "Đã tìm thấy 12 bài học.";
}, 0);
~~~

Phương án này có thể tăng khả năng vùng đã được nhận diện, **không phải lời bảo đảm tuyệt đối**. Với ứng dụng có thể render vùng rỗng ngay trong HTML ban đầu, đó thường là lựa chọn bền vững hơn.

### Cẩn trọng với `hidden`, `display:none` và `aria-hidden`

~~~html
<!-- Không nên dùng vùng đang bị loại khỏi accessibility tree
     rồi kỳ vọng thay text sẽ được thông báo ngay. -->
<p id="hidden-status" role="status" hidden></p>
~~~

Nếu một vùng bị `hidden`, `display: none` hoặc `aria-hidden="true"`, nó có thể **không tồn tại trong accessibility tree** ở thời điểm bạn cập nhật. Chỉ bỏ hidden và thêm text cùng lúc cũng có thể gặp vấn đề như tạo mới cả vùng.

Muốn trạng thái thông báo đáng tin:

- Để vùng rỗng có role đúng **hiện diện ngay từ đầu**.
- Có thể đặt nó ở vị trí hiển thị trên màn hình để cả người nhìn thấy cũng nắm tình trạng.
- Nếu thiết kế chỉ muốn âm thầm công bố bằng screen reader, dùng kỹ thuật **visually hidden nhưng không ẩn khỏi accessibility tree**, có kiểm thử; không dùng `display:none`.
- Nội dung quan trọng, đặc biệt thông báo lỗi, thường nên **hiển thị bằng chữ thật**, không chỉ nói qua trình đọc màn hình.

### Ngoại lệ đặc thù của `alert`

Một số trình duyệt/trình đọc màn hình có xử lý riêng cho `role="alert"` khi phần tử chứa sẵn thông báo mới được thêm vào DOM. Tuy nhiên, mức độ hỗ trợ **không đồng nhất**. Đừng dựa vào ngoại lệ này để bỏ thiết kế vùng có sẵn và đừng tạo nhiều alert ngay lúc tải trang.

## 8. `aria-atomic`: đọc phần thay đổi hay cả thông điệp?

`aria-atomic` cho biết khi một phần nội dung đổi, công nghệ hỗ trợ nên ưu tiên thông báo **toàn bộ vùng** hay **phần con vừa thay đổi**:

| Giá trị | Ý nghĩa |
| --- | --- |
| `true` | Cố gắng trình bày **toàn bộ nội dung** của live region khi có thay đổi liên quan. |
| `false` | Có thể chỉ trình bày **nút/phần nội dung được cập nhật** thay vì lặp toàn vùng. |

### Vì sao `atomic=true` hữu ích cho câu trạng thái?

~~~html
<p id="quantity-message" aria-live="polite" aria-atomic="true">
  <span id="quantity-prefix">Giỏ tài liệu có </span>
  <strong id="quantity-value">2</strong>
  <span> bài học.</span>
</p>
~~~

Script chỉ thay số:

~~~javascript
const value = document.querySelector("#quantity-value");
if (value) value.textContent = "3";
~~~

Nếu cả vùng được công bố, người dùng có thể nghe một câu có nghĩa: **“Giỏ tài liệu có 3 bài học.”** Không chỉ một số “3” tách khỏi ngữ cảnh.

Tuy nhiên, nếu chỉ cần thông điệp ngắn, một cách đơn giản hơn là cập nhật trọn câu vào `<p role="status">`:

~~~javascript
const status = document.querySelector("#quantity-message");
if (status) status.textContent = "Giỏ tài liệu có 3 bài học.";
~~~

`role="status"` vốn ngầm định atomic true. Đừng gắn `aria-atomic="true"` lên cả một bảng dài rồi thay một ô liên tục; có thể khiến screen reader **đọc lại hàng trăm từ**.

### Log thường dùng `atomic=false`

~~~html
<div role="log"
     aria-label="Tin nhắn nhóm học"
     aria-live="polite"
     aria-atomic="false"></div>
~~~

Khi thêm một tin nhắn vào log, mục tiêu là nghe **tin vừa đến**, không phải nghe lại toàn bộ lịch sử cuộc hội thoại. Người dùng vẫn có thể đi vào log để tự đọc các tin cũ.

## 9. `aria-relevant`: loại thay đổi nào đáng thông báo?

Thuộc tính `aria-relevant` cho phép chỉ định loại thay đổi DOM có liên quan:

| Giá trị | Ý nghĩa |
| --- | --- |
| `additions` | Nội dung/nút mới được thêm vào vùng. |
| `text` | Văn bản đã thay đổi. |
| `removals` | Nội dung/nút bị xóa. |
| `all` | Bao gồm additions, text và removals. |

Mặc định thường tương đương **`additions text`**.

~~~html
<div id="history"
     role="log"
     aria-label="Hoạt động gần đây"
     aria-relevant="additions"
     aria-atomic="false">
  <ul id="activity-list"></ul>
</div>
~~~

Khi một `<li>` mới được nối vào `#activity-list`, thông điệp của mục ấy có thể được công bố. Khi dọn những mục cũ để giữ giao diện gọn, `aria-relevant="additions"` giúp tránh yêu cầu đọc **mọi lần xóa**.

### Không dùng `aria-relevant="all"` theo quán tính

Nếu ứng dụng vừa lọc, vừa sắp xếp, vừa xóa và thêm hàng chục hàng, `all` có thể khiến quá nhiều thay đổi cạnh tranh nhau trong hàng đợi đọc. Hãy hỏi: **người dùng cần biết điều gì để tiếp tục?**

Ví dụ với bộ lọc bài học, câu “Đã tìm thấy 8 bài học phù hợp” thường tốt hơn việc thông báo từng hàng được thêm/xóa trong danh sách.

### `aria-relevant` không phải cơ chế ghi log chính xác

Các giá trị ARIA gợi ý cho công nghệ hỗ trợ. Chúng **không bảo đảm mọi phép thêm/xóa sẽ được phát âm đúng từng mục** trên tất cả thiết bị, cũng không thay thế việc duy trì log có cấu trúc và thứ tự đọc hợp lý trong DOM.

## 10. `aria-busy`: đừng công bố vùng khi còn đang cập nhật dở

Giả sử ứng dụng tải một bộ dữ liệu mới rồi cập nhật **ba ô** trong một bảng. Nếu screen reader nhận thông báo sau mỗi ô, người dùng nghe dữ liệu **chưa hoàn chỉnh**.

`aria-busy="true"` đánh dấu rằng một vùng đang được cập nhật, để công nghệ hỗ trợ có thể **hoãn thông báo** tới khi thay đổi hoàn tất.

~~~html
<section id="summary-panel" aria-busy="false">
  <h2>Tổng kết bài học</h2>
  <p id="finished-count">Đã hoàn thành: 2 bài</p>
  <p id="pending-count">Chưa hoàn thành: 5 bài</p>
</section>

<p id="summary-status" role="status"></p>
~~~

~~~javascript
const panel = document.querySelector("#summary-panel");
const finished = document.querySelector("#finished-count");
const pending = document.querySelector("#pending-count");
const status = document.querySelector("#summary-status");

if (panel && finished && pending && status) {
  panel.setAttribute("aria-busy", "true");

  try {
    finished.textContent = "Đã hoàn thành: 3 bài";
    pending.textContent = "Chưa hoàn thành: 4 bài";
  } finally {
    panel.setAttribute("aria-busy", "false");
  }

  status.textContent = "Tiến độ đã được cập nhật.";
}
~~~

Hai ý:

1. `aria-busy` **không phải spinner**, không tự tạo câu “Đang tải”, cũng không tự vô hiệu hóa nút.
2. Vùng `summary-status` nằm **ngoài panel đang busy**, để thông báo trạng thái không bị chặn/hoãn bởi chính thuộc tính trên vùng dữ liệu.

### Nhớ đưa busy về false

Nếu vùng mãi ở `aria-busy="true"`, công nghệ hỗ trợ có thể tiếp tục chờ và **không thông báo cập nhật như mong đợi**. Dùng `finally` hoặc một luồng trạng thái rõ ràng để trở về false cả khi có lỗi.

Với việc cập nhật đồng bộ chỉ vài phép gán, lợi ích của busy có thể nhỏ. Dùng nó khi thay đổi gồm nhiều bước đủ lớn để ảnh hưởng cách đọc, không phải cứ sửa `textContent` là thêm busy.

## 11. Thông điệp nên ngắn, chính xác và không lặp quá mức

Chất lượng thông báo không chỉ phụ thuộc ARIA. Một câu ngắn, có tác dụng thực tế tốt hơn một chuỗi được phát với mức ưu tiên cao nhưng vô nghĩa.

| Tình huống | Thông báo không tốt | Thông báo tốt hơn |
| --- | --- | --- |
| Người dùng bấm tìm kiếm | “Loading… Loading… Loading…” mỗi 100 ms | “Đang tìm bài học…” một lần, rồi “Tìm thấy 12 bài học.” |
| Lưu bản nháp | “Đã lưu!” ngay khi click | “Đang lưu…”; chỉ nói “Đã lưu bản nháp” sau xác nhận server. |
| Không có kết quả | “0” | “Không tìm thấy bài học phù hợp.” |
| Đổi lựa chọn | “Đã chọn: Tất cả” liên tục khi phím mũi tên di chuyển | Chỉ thông báo khi bộ lọc thực sự áp dụng hoặc kết quả thay đổi có ý nghĩa. |
| Nhập email sai | “Sai! Sai! Sai!” mỗi ký tự | Gợi ý tĩnh về định dạng; báo lỗi khi người dùng rời trường hoặc submit. |
| Kết nối bị ngắt | “Gửi thất bại chắc chắn” | “Chưa nhận được xác nhận. Hãy kiểm tra trạng thái trước khi thử lại.” |
| Tin nhắn vừa đến | Đọc lại toàn bộ lịch sử | Công bố tin mới hoặc số tin mới theo ngữ cảnh. |

### Dùng `textContent` cho thông điệp dạng văn bản

~~~javascript
const status = document.querySelector("#operation-status");

function announce(message) {
  if (!status || status.textContent === message) return;
  status.textContent = message;
}
~~~

`textContent` không phân tích chuỗi thành HTML. Nếu máy chủ trả một chuỗi lỗi có dấu `<` hoặc dấu nháy, nó được hiển thị như văn bản thay vì một thẻ mới. **Không ghép thông điệp chưa được tin cậy trực tiếp vào `innerHTML`** để tránh lỗi nội dung và nguy cơ chèn mã.

Hàm tránh cập nhật cùng chuỗi lặp vô nghĩa. Khi có thay đổi thực sự giống nhau nhưng người dùng cần biết là một **sự kiện mới**, hãy cung cấp ngữ cảnh có nghĩa, ví dụ “Có 2 thông báo mới” hoặc thời điểm thực tế, thay vì cố xóa rồi điền lại câu giống hệt để ép trình đọc màn hình phát âm.

### Đừng phát thông báo cho mọi phím gõ

Một ô tìm kiếm có thể phát `input` mỗi lần gõ hoặc khi người dùng sử dụng bàn phím ảo. Đưa ngay toàn bộ danh sách kết quả vào `aria-live="assertive"` khiến tác vụ nhập bị gián đoạn.

Hướng thiết kế thực tế:

- Tìm kiếm **theo nút submit**: thông báo kết quả sau submit.
- Tìm kiếm **tức thời**: chờ khoảng thời gian ổn định hợp lý, hoặc thông báo sau khi dữ liệu trả về và đã có kết quả cuối.
- Nếu nhiều request nối tiếp, chỉ công bố **kết quả mới nhất**, không công bố kết quả cũ tới muộn.
- Cân nhắc không phát lại nếu số kết quả và nội dung không đổi.
- Không thông báo những thay đổi thuần trang trí như icon quay, số frame hoạt ảnh hoặc hiệu ứng hover.

Các kỹ thuật hoãn/gộp thuộc cách triển khai JS; nội dung và mức ưu tiên phải được chọn theo nhu cầu người dùng, không theo tần suất event.

## 12. Ví dụ bộ lọc bài học: thông báo một kết quả tổng hợp

Mẫu sau có một danh sách bài học **đã nằm sẵn trong HTML nguồn**. JavaScript, nếu hoạt động, chỉ lọc danh sách tại chỗ và thông báo số bài còn phù hợp.

### HTML

~~~html
<main>
  <h1>Danh sách bài học HTML</h1>

  <form action="/tim-bai" method="get">
    <label for="lesson-query">Từ khóa bài học</label>
    <input id="lesson-query"
           name="q"
           type="search"
           autocomplete="off">
    <button type="submit">Tìm bài học</button>
  </form>

  <p id="lesson-search-status" role="status"></p>

  <ul id="lesson-list">
    <li data-title="html co ban">
      <a href="/html/co-ban">HTML cơ bản</a>
    </li>
    <li data-title="bieu mau html">
      <a href="/html/bieu-mau">Biểu mẫu HTML</a>
    </li>
    <li data-title="aria trong html">
      <a href="/html/aria">ARIA trong HTML</a>
    </li>
    <li data-title="lien ket va url">
      <a href="/html/lien-ket">Liên kết và URL</a>
    </li>
  </ul>

  <p id="lesson-empty" hidden>
    Không có bài học nào phù hợp với từ khóa đã nhập.
  </p>
</main>
~~~

Các thuộc tính `data-title` là **chuỗi khóa tìm kiếm minh họa** đã được chuẩn hóa không dấu, không phải kỹ thuật tìm kiếm đa ngôn ngữ hoàn chỉnh. Trong sản phẩm thật, nên có logic tìm kiếm tiếng Việt có dấu/không dấu nhất quán.

### JavaScript tăng cường

~~~javascript
const query = document.querySelector("#lesson-query");
const items = [...document.querySelectorAll("#lesson-list > li")];
const status = document.querySelector("#lesson-search-status");
const empty = document.querySelector("#lesson-empty");

if (query && status && empty && items.length > 0) {
  let pending;

  function applyFilter() {
    // Minh họa: chuỗi data-title đã chuẩn hóa không dấu.
    const keyword = query.value.trim().toLowerCase();
    let shown = 0;

    for (const item of items) {
      const matches = (item.dataset.title || "").includes(keyword);
      item.hidden = !matches;
      if (matches) shown++;
    }

    empty.hidden = shown !== 0;

    const message = shown === 0
      ? "Không tìm thấy bài học phù hợp."
      : "Có " + shown + " bài học phù hợp.";

    if (status.textContent !== message) {
      status.textContent = message;
    }
  }

  query.addEventListener("input", () => {
    clearTimeout(pending);
    pending = setTimeout(applyFilter, 500);
  });
}
~~~

**Tại sao đây là mẫu ít gây gián đoạn?**

1. `role="status"` tồn tại trong HTML trước khi script cập nhật.
2. Focus **ở lại ô tìm kiếm**; không nhảy tới bộ đếm hoặc danh sách.
3. Khi người dùng gõ liên tiếp, script **chờ 500 ms** từ lần nhập cuối rồi mới lọc.
4. Một câu trạng thái ngắn thay cho việc đọc tất cả `li` được thêm/xóa.
5. Khi không có kết quả, người dùng thấy cả câu thông báo trong status lẫn đoạn `lesson-empty`. Đoạn `lesson-empty` không có live role riêng, nên không tạo một luồng đọc khẩn cấp thứ hai.
6. Khi JavaScript không hoạt động, **danh sách đầy đủ vẫn hiển thị** và form GET vẫn có thể gửi tới `/tim-bai`, nếu máy chủ có tuyến xử lý.

**Giới hạn:** 500 ms là con số ví dụ về *debounce*, không phải yêu cầu của WCAG. Trong sản phẩm thật hãy điều chỉnh theo độ trễ và kiểu nhập, đồng thời kiểm thử với bàn phím/trình đọc màn hình. Nếu muốn cho người dùng lựa chọn giữa tìm kiếm tức thời và theo nút, giữ nút submit/native form như mẫu.

### Không làm cả danh sách thành một live region

~~~html
<!-- Tránh nếu mỗi lần lọc thay cả danh sách dài -->
<ul id="large-results" aria-live="assertive">
  <!-- Hàng trăm dòng kết quả -->
</ul>
~~~

Khi script liên tục cập nhật danh sách, screen reader có thể cố đọc hàng loạt nội dung hoặc ngắt lời. Thay vào đó, **cập nhật danh sách ngữ nghĩa bình thường** và dùng **một status riêng** tóm tắt thay đổi.

## 13. Lỗi biểu mẫu: thông báo hay chuyển focus?

Thông báo lỗi sau khi gửi form khác với một câu “Đã lưu thành công”. Người dùng thường cần **sửa đúng trường**, không chỉ biết rằng “có lỗi”.

### Lỗi có thể xử lý tại trường

~~~html
<label for="contact-email">Email liên hệ</label>
<input id="contact-email"
       name="email"
       type="email"
       required
       aria-describedby="email-hint email-error">
<p id="email-hint">Nhập email dùng để nhận thông báo khóa học.</p>
<p id="email-error"></p>
~~~

Nếu máy chủ trả lỗi cụ thể:

~~~javascript
const emailInput = document.querySelector("#contact-email");
const emailError = document.querySelector("#email-error");

if (emailInput && emailError) {
  emailInput.setAttribute("aria-invalid", "true");
  emailError.textContent =
    "Email này không được chấp nhận. Hãy kiểm tra hoặc nhập email khác.";
}
~~~

- `aria-invalid="true"` cho biết **trường hiện có lỗi**; không đặt true từ khi trang mới tải nếu chưa kiểm tra.
- `aria-describedby` nối lời hướng dẫn và lời lỗi với input.
- Lỗi được hiển thị bằng **văn bản thật**, không chỉ màu đỏ.
- Khi người dùng sửa thành công hoặc gửi lại, cập nhật trạng thái lỗi cho đúng, tránh để một trường đã hợp lệ vẫn bị báo sai.

`aria-errormessage` cũng có thể gắn thông điệp lỗi riêng với trường, thường dùng khi `aria-invalid="true"`. Tuy nhiên, hỗ trợ và cách công bố có khác nhau, nên `aria-describedby` với thông điệp rõ là lựa chọn thực dụng; **không nối cùng câu lỗi theo nhiều cách** nếu gây đọc lặp trên công nghệ hỗ trợ mục tiêu.

### Với nhiều lỗi, một tổng quan có focus có thể tốt hơn nhiều alert

~~~html
<section id="form-errors"
         tabindex="-1"
         aria-labelledby="form-errors-title"
         hidden>
  <h2 id="form-errors-title">Chưa thể gửi biểu mẫu</h2>
  <p id="form-errors-summary"></p>
  <ul id="form-errors-list"></ul>
</section>
~~~

Sau khi nhận lỗi từ máy chủ:

~~~javascript
const summary = document.querySelector("#form-errors");
const summaryText = document.querySelector("#form-errors-summary");

if (summary && summaryText) {
  summaryText.textContent =
    "Có 2 trường cần sửa. Hãy xem chi tiết ở từng trường.";
  summary.hidden = false;
  summary.focus();
}
~~~

**Trong mẫu này, không thêm `role="alert"` cho chính vùng được focus.** Focus đã giúp người dùng nhận ra phần tổng quan và có đường quay lại form. Nếu đồng thời dùng alert assertive, screen reader có thể **đọc lặp** cùng nội dung.

### Cách phân biệt hai phương án

| Tình huống | Hướng xử lý |
| --- | --- |
| Một lỗi nhẹ xuất hiện khi người dùng rời trường | Lỗi cạnh trường, có `aria-describedby`, có thể không cần live alert. |
| Nhiều lỗi sau khi submit form trong cùng trang | Hiện tổng quan lỗi có tiêu đề, đưa focus tới tổng quan **hoặc** thiết kế thông báo được đọc phù hợp, tránh hai cơ chế chồng nhau. |
| Máy chủ trả trang HTML lỗi mới sau POST | Nội dung và tiêu đề trang rõ; focus/điều hướng trang mới xử lý theo ngữ cảnh. |
| Thao tác thất bại nghiêm trọng cần biết ngay, không đổi focus | Có thể cân nhắc một `role="alert"`, kiểm thử không gây gián đoạn quá mức. |
| Lỗi chỉ làm một trường chưa đúng khi người dùng đang gõ | Thường để họ hoàn thành nhập rồi mới báo; không phát assertive mỗi ký tự. |

Không có quy tắc rằng **mọi lỗi đều phải là alert**. Mục tiêu là giúp người dùng nhận ra và sửa lỗi với **ít gián đoạn cần thiết nhất**.

## 14. Ví dụ đầy đủ: gửi biểu mẫu, chờ phản hồi rồi công bố kết quả

Một biểu mẫu có thể vừa hỗ trợ **HTML POST gốc**, vừa bổ sung trải nghiệm động khi JavaScript chạy. Mẫu dưới giả định máy chủ `POST /dang-ky-buoi-hoc`:

- Khi trình duyệt gửi form bình thường: trả **trang HTML lỗi hoặc xác nhận**, có thể redirect sau thành công.
- Khi JavaScript gửi `Accept: application/json`: trả JSON theo một **hợp đồng đã triển khai**.
- HTTP `201` cùng `{"ok":true,"state":"confirmed"}` có nghĩa **đăng ký thật sự đã được ghi nhận**.
- HTTP `202` có thể biểu thị **mới tiếp nhận để xử lý sau**, chưa phải hoàn tất.
- HTTP `422` cùng thông điệp công khai là lỗi dữ liệu; client hiển thị tổng quan lỗi.

Đây là **giả định của ví dụ**, không phải định dạng phản hồi mặc định của mọi server.

### HTML: vùng trạng thái có từ đầu

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký buổi học HTML</title>
    <script src="/js/registration.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Đăng ký buổi học HTML</h1>
      <p>Điền họ tên và email để gửi yêu cầu đăng ký.</p>

      <section id="registration-errors"
               tabindex="-1"
               aria-labelledby="registration-errors-title"
               hidden>
        <h2 id="registration-errors-title">
          Chưa thể hoàn tất đăng ký
        </h2>
        <p id="registration-error-text"></p>
      </section>

      <form id="registration-form"
            action="/dang-ky-buoi-hoc"
            method="post">
        <div>
          <label for="registration-name">Họ và tên</label>
          <input id="registration-name"
                 type="text"
                 name="full_name"
                 autocomplete="name"
                 required>
        </div>

        <div>
          <label for="registration-email">Email liên hệ</label>
          <input id="registration-email"
                 type="email"
                 name="email"
                 autocomplete="email"
                 required>
        </div>

        <button id="registration-submit" type="submit">
          Gửi đăng ký
        </button>
      </form>

      <!-- Đặt ngoài form, không bị trì hoãn bởi aria-busy của form. -->
      <p id="registration-status" role="status"></p>
    </main>
  </body>
</html>
~~~

`/js/registration.js` và `/dang-ky-buoi-hoc` là **đường dẫn ví dụ**. Nếu không có các tài nguyên/tuyến thực, mã không thể hoàn thành đăng ký.

### JavaScript: cập nhật nhẹ nhàng, phân biệt trạng thái thật

~~~javascript
const form = document.querySelector("#registration-form");
const button = document.querySelector("#registration-submit");
const status = document.querySelector("#registration-status");
const errorBox = document.querySelector("#registration-errors");
const errorText = document.querySelector("#registration-error-text");

if (
  form && button && status && errorBox && errorText &&
  typeof fetch === "function"
) {
  let inFlight = false;

  function showError(message) {
    status.textContent = "";
    errorText.textContent = message;
    errorBox.hidden = false;
    // Tổng quan lỗi tự nhận focus; không cần role=alert.
    errorBox.focus();
  }

  form.addEventListener("submit", async (event) => {
    // Kiểm tra native thường chạy trước sự kiện submit.
    event.preventDefault();
    if (inFlight) return;

    const body = new FormData(form);
    inFlight = true;
    errorBox.hidden = true;
    errorText.textContent = "";
    button.setAttribute("aria-disabled", "true");
    form.setAttribute("aria-busy", "true");
    status.textContent = "Đang gửi yêu cầu đăng ký…";

    try {
      const response = await fetch(form.action, {
        method: "POST",
        body,
        headers: { Accept: "application/json" },
        credentials: "same-origin"
      });

      const contentType = response.headers.get("content-type") || "";
      if (!contentType.includes("application/json")) {
        throw new Error("Unexpected response format");
      }

      const data = await response.json();

      if (response.status === 202) {
        status.textContent =
          "Yêu cầu đã được tiếp nhận và đang chờ xử lý.";
      } else if (
        response.ok &&
        data?.ok === true &&
        data?.state === "confirmed"
      ) {
        status.textContent = "Đăng ký đã được ghi nhận.";
      } else {
        const fallback = response.status === 422
          ? "Dữ liệu chưa được chấp nhận. Hãy kiểm tra lại."
          : "Chưa thể hoàn tất yêu cầu. Hãy kiểm tra trạng thái.";

        const message =
          typeof data?.message === "string" && data.message
            ? data.message
            : fallback;

        showError(message);
      }
    } catch (error) {
      console.error("Không nhận được xác nhận mong đợi:", error);
      showError(
        "Chưa nhận được xác nhận đáng tin cậy. " +
        "Hãy kiểm tra tình trạng đăng ký trước khi gửi lại."
      );
    } finally {
      inFlight = false;
      form.setAttribute("aria-busy", "false");
      button.removeAttribute("aria-disabled");
    }
  });
}
~~~

### Vì sao ví dụ này ít gây gián đoạn?

1. **`role="status"` tồn tại sẵn** trong HTML và được dùng cho “Đang gửi”, “Đã tiếp nhận” hoặc “Đã ghi nhận”, ở mức `polite`.
2. Khi quá trình gửi diễn ra bình thường, **không đưa focus vào status**. Người dùng có thể tiếp tục đọc theo luồng.
3. Khi lỗi cần sửa hoặc kiểm tra, script **chuyển focus một lần vào tổng quan lỗi**, thay vì phát đồng thời alert assertive.
4. `aria-busy` được đặt trên form, nhưng status **nằm bên ngoài**, và finally đưa busy về false.
5. `aria-disabled` giúp thông báo nút bận nhưng **không tự chặn click**; cờ `inFlight` ngăn request lặp trong cùng một trang.
6. `fetch()` có thể resolve ngay cả với HTTP `422` hoặc `500`; mã kiểm tra `response.ok`, status và payload theo hợp đồng.
7. `textContent` giữ thông điệp lỗi dạng văn bản, không chạy HTML từ server.
8. **Chỉ báo thành công sau khi server xác nhận đúng trạng thái nghiệp vụ**. HTTP `202` chỉ có nghĩa được tiếp nhận để xử lý.
9. Khi lỗi mạng hoặc JSON sai định dạng, client **không biết chắc request đã được xử lý hay chưa**, vì vậy nói “chưa nhận được xác nhận”, không khẳng định thất bại.
10. Khi script không tải, form vẫn có `action`, `method`, `name`, `label`, `required` và nút submit để **gửi POST theo cơ chế HTML gốc**.

**Lưu ý bảo mật và triển khai:** máy chủ thật cần xác thực dữ liệu và quyền truy cập, dùng HTTPS, có bảo vệ CSRF phù hợp, phòng gửi trùng/idempotency khi nghiệp vụ yêu cầu và trả phản hồi an toàn. `FormData` không nên được gửi với `Content-Type: multipart/form-data` đặt thủ công vì browser cần tự tạo boundary.

### Tránh phát hai thông báo cho cùng lỗi

Trong ví dụ, status dùng cho trạng thái thường, còn errorBox **được focus** khi lỗi. Không đồng thời làm:

~~~javascript
// Không nên nếu đã chuyển focus vào tổng quan lỗi:
// status.textContent = "Có lỗi!";
// errorBox.setAttribute("role", "alert");
// errorBox.focus();
~~~

Cùng một thông điệp có thể bị công bố qua status, alert và focus **ba lần**. Chọn một cơ chế chính để thông báo lỗi, rồi cung cấp các lỗi chi tiết cạnh trường khi có.

## 15. Tin nhắn mới: dùng `log` và không cướp focus

Một luồng tin nhắn khác với thông báo “Đã lưu”. Người dùng có thể cần đọc lịch sử, đồng thời đôi khi muốn được báo khi có mục mới.

~~~html
<section aria-labelledby="discussion-title">
  <h2 id="discussion-title">Thảo luận bài học</h2>

  <div id="discussion-log"
       role="log"
       aria-label="Tin nhắn thảo luận"
       aria-relevant="additions"
       aria-atomic="false">
    <ol id="discussion-messages">
      <li>Minh: Mình đã hoàn thành phần semantic HTML.</li>
    </ol>
  </div>

  <form action="/gui-tin" method="post">
    <label for="message-text">Tin nhắn</label>
    <textarea id="message-text" name="message" required></textarea>
    <button type="submit">Gửi tin nhắn</button>
  </form>
</section>
~~~

### Thêm tin có nội dung văn bản một cách an toàn

~~~javascript
const list = document.querySelector("#discussion-messages");

function addMessage(author, message) {
  if (!list) return;

  const item = document.createElement("li");
  item.textContent = author + ": " + message;
  list.append(item);
}

addMessage("Lan", "Cảm ơn phần giải thích về heading.");
~~~

Vì vùng `log` bao quanh danh sách và dùng `aria-atomic="false"`, mục tiêu là **công bố mục vừa thêm** chứ không phát lại toàn bộ danh sách. `textContent` không phân tích HTML do người dùng gửi, giảm nguy cơ chèn mã qua nội dung tin nhắn.

### Khi nào không nên phát từng tin?

- Người dùng đang mở trang khác hoặc đã tắt thông báo; sản phẩm có thể chọn **tổng số tin chưa đọc** thay vì thông báo từng tin.
- Một luồng nhiều tin trong vài giây có thể cần **gộp** thay vì đọc liên tục.
- Nếu có hàng nghìn tin, đừng nhét tất cả vào một `aria-atomic="true"`.
- Không đưa focus vào từng tin mới khi người dùng đang gõ phản hồi.
- Nếu tin có nút, liên kết hoặc nội dung tương tác, chỉ **thông báo ngắn** không có nghĩa người dùng đã được cung cấp cách thao tác; DOM và thứ tự focus phải vẫn điều hướng được.

`role="log"` không tự quyết định chính sách thông báo sản phẩm. Thiết kế cần cân nhắc quyền điều chỉnh âm thanh, tần suất và mức ưu tiên theo ngữ cảnh thực tế.

## 16. Đồng hồ, tiến độ và hoạt ảnh: không đọc liên tục

### Đồng hồ đếm ngược

~~~html
<section aria-labelledby="timer-heading">
  <h2 id="timer-heading">Thời gian làm bài</h2>
  <p>
    Còn lại:
    <span id="countdown" role="timer">05:00</span>
  </p>
  <p id="timer-announcement" role="status"></p>
</section>
~~~

Script có thể cập nhật `#countdown` theo từng giây nhưng **không cần cập nhật live status từng giây**. Khi còn 1 phút, nếu mốc này có ý nghĩa, báo một lần:

~~~javascript
const timerMessage = document.querySelector("#timer-announcement");
if (timerMessage) {
  timerMessage.textContent = "Còn 1 phút để hoàn thành bài.";
}
~~~

Nếu hết giờ có hậu quả lớn, tùy ứng dụng có thể cần một thông báo cấp bách hơn. Nhưng đừng dùng `role="alert"` cho mọi giây trôi qua.

### Tiến độ tải

~~~html
<label for="file-progress">Tiến độ truyền tệp</label>
<progress id="file-progress" value="0" max="100">0%</progress>
<p id="file-progress-status" role="status"></p>
~~~

Sự khác nhau:

- `<progress>` cho người dùng biết **tỷ lệ/tiến độ** với ngữ nghĩa tương ứng.
- `role="status"` tóm tắt **các mốc có ý nghĩa**, như “Bắt đầu gửi tệp”, “Đã truyền đủ dữ liệu, đang chờ máy chủ kiểm tra”, “Tệp được máy chủ ghi nhận”.
- Không cần phát câu mới khi tiến độ đổi từ **38% sang 39%**.
- Đừng gắn `aria-live="assertive"` trực tiếp lên một thanh progress thay đổi liên tục.

**Lưu ý kỹ thuật:** Fetch API thông thường không cung cấp sự kiện upload progress đơn giản tương đương `XMLHttpRequest.upload.onprogress` trong mọi môi trường; đừng tạo “phần trăm truyền thật” giả bằng cách tự tăng theo đồng hồ. Thậm chí **100% byte đã gửi** cũng chưa chứng minh máy chủ đã xử lý xong.

### Hoạt ảnh và vùng tải

Một spinner CSS chỉ mang tính thị giác:

~~~html
<div class="spinner"></div>
~~~

không giải thích người dùng đang chờ gì. Thêm **câu trạng thái thật**:

~~~html
<div class="spinner" aria-hidden="true"></div>
<p role="status" id="load-status">Đang tải danh sách bài học…</p>
~~~

Nếu trạng thái có sẵn từ khi trang mới tải, người dùng có thể đọc như văn bản bình thường; việc **công bố tự động khi trang vừa load** không phải bảo đảm của mọi live region. Nếu đây là trạng thái xuất hiện sau một hành động, một live region đã có sẵn rồi được cập nhật thường đáng tin hơn.

## 17. Focus và live region là hai công cụ khác nhau

Đây là phần quan trọng để tránh làm gián đoạn quá mức.

| Nhu cầu | Công cụ chính |
| --- | --- |
| Báo có 8 kết quả sau tìm kiếm trong cùng trang | `role="status"`, giữ focus ô tìm kiếm. |
| Nói bản nháp đã lưu | `role="status"`, giữ focus ở trường đang soạn. |
| Báo lỗi sau submit và dẫn người dùng tới nơi sửa | Tổng quan lỗi có heading, liên kết tới trường và **focus có chủ đích**. |
| Mở hộp thoại xác nhận bắt buộc | `<dialog>` modal với cấu trúc và focus phù hợp, không chỉ một live region. |
| Nút bật/tắt một chức năng | Native button + trạng thái như `aria-pressed` khi phù hợp, không thông báo lặp bằng alert. |
| Thêm nội dung đọc tiếp trong cùng trang | Cập nhật DOM có cấu trúc; status tóm tắt nếu cần. |

### Vì sao không nên focus vào status?

~~~javascript
// Tránh với một câu trạng thái không tương tác:
const status = document.querySelector("#save-status");
if (status) {
  status.textContent = "Đã lưu.";
  // status.focus(); // Không nên làm chỉ để phát thông báo.
}
~~~

Người dùng đang điền biểu mẫu có thể bị mất vị trí và ngữ cảnh nhập. `role="status"` có mục đích **thông báo mà không cần focus**.

### Khi nào đưa focus là cần thiết?

Sau khi submit một form dài và có nhiều lỗi, người dùng cần **một điểm bắt đầu để sửa**. Chuyển focus tới tổng quan lỗi là hành động có chủ đích, khác hẳn việc focus tới mỗi dòng status.

Khi một modal dialog xuất hiện, người dùng cần có thể tương tác với nội dung dialog và thoát phù hợp. Khi đó dùng cơ chế focus của dialog, không thay bằng `aria-live="assertive"` cho cả hộp.

### Tránh thông báo trùng qua focus và live region

Một thao tác có thể đã được công bố bằng:

1. Tên/trạng thái của điều khiển đang focus.
2. Một live region.
3. Một phần tử mới được focus.

Nếu cả ba nói cùng một câu, người dùng có thể nghe nhiều lần. Hãy xác định **nguồn thông tin chính**; chỉ bổ sung cơ chế khác khi người dùng còn thiếu thông tin.

## 18. CSS, JavaScript và mạng chậm: giữ nội dung chính còn hoạt động

ARIA không phải công cụ sửa lỗi khi trang phụ thuộc hoàn toàn vào script. Hãy giữ **HTML ngữ nghĩa làm nền**.

### Form gốc không cần JavaScript để gửi

~~~html
<form action="/tim-bai" method="get">
  <label for="fallback-query">Tìm bài học HTML</label>
  <input id="fallback-query" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Ngay cả khi JavaScript không tải, trình duyệt vẫn có thể gửi truy vấn GET và nhận một **trang kết quả mới** nếu máy chủ triển khai tuyến. Trang kết quả cần:

- `<title>` chính xác.
- `<main>` và `<h1>` rõ ràng.
- Dòng “Đã tìm thấy N bài học” trong **HTML trả về**.
- Danh sách liên kết đúng ngữ nghĩa, có tên liên kết rõ.

Vì đây là **điều hướng sang trang mới**, không phải cập nhật động trong cùng trang, không bắt buộc tạo một live region cho dòng kết quả để người dùng biết trang đã đổi.

### Khi CSS không tải

Một đoạn status có văn bản thật vẫn có thể đọc được:

~~~html
<p role="status" id="connection-status">
  Đang chờ kết nối với máy chủ.
</p>
~~~

Không chỉ dùng vòng tròn quay, màu xanh/đỏ hoặc nội dung CSS `::before`/`::after` để truyền ý nghĩa quan trọng. CSS có thể hỗ trợ phân cấp thị giác, nhưng không phải nguồn duy nhất chứa lời trạng thái.

### Khi JavaScript không chạy

Một vùng rỗng như:

~~~html
<p role="status" id="search-status"></p>
~~~

không tự nhận dữ liệu khi không có script. Vì thế **đừng đặt thông tin thiết yếu chỉ trong một vùng status mà toàn bộ chữ được JS tạo**. Máy chủ phải cung cấp câu trạng thái cần thiết trong HTML, hoặc form gốc phải chuyển tới trang có nội dung tương đương.

### Khi mạng bị ngắt

Nếu browser không nhận được response từ server, ứng dụng không được khẳng định tác vụ đã thất bại hay thành công, đặc biệt với việc ghi dữ liệu. Thông điệp phù hợp hơn:

~~~text
Chưa nhận được xác nhận từ máy chủ.
Hãy kiểm tra trạng thái yêu cầu trước khi gửi lại.
~~~

Không dùng `role="alert"` chỉ để tạo cảm giác mọi lỗi mạng đều khẩn cấp. Chọn cách thông báo theo **mức ảnh hưởng** và nhu cầu hành động của người dùng.

## 19. Sơ đồ quyết định trước khi thêm một live region

~~~text
Có một thay đổi nội dung hoặc trạng thái
                  |
                  v
 Người dùng đang nhận biết qua focus / điều hướng trang mới?
              /          \
            Có           Không
            |              |
            v              v
   Có thể không cần   Cần báo một kết quả/trạng thái
   live region        mà không đổi focus?
                         /       \
                       Có        Không
                       |           |
                       v           v
               Trạng thái gấp?  Cần tương tác mới?
                 /       \         |
               Có        Không      v
               |           |    Điều hướng focus,
               v           v    dialog, native control
             alert        status
               |           |
               +-----+-----+
                     |
                     v
      Tóm tắt ngắn, vùng tồn tại sẵn,
      chỉ cập nhật khi dữ liệu có ý nghĩa,
      kiểm thử bằng công nghệ hỗ trợ
~~~

Sơ đồ trên là **hướng dẫn chọn công cụ**, không thay đánh giá tình huống thực tế. Một giao diện có thể dùng `log` cho luồng tin mới, `timer` cho đồng hồ hoặc `<progress>` cho tiến độ thay vì ép mọi thành phần thành status/alert.

Khi phân vân giữa `polite` và `assertive`, câu hỏi quan trọng là: **“Nếu người dùng nghe câu này sau khi đang đọc xong một đoạn, có gây hậu quả đáng kể không?”** Nếu không, ưu tiên `polite` hoặc không tự thông báo.

## 20. Kiểm thử live region bằng bàn phím và trình đọc màn hình

Không thể xác nhận khả năng tiếp cận của live region chỉ bằng việc nhìn thấy `role="status"` trong DevTools. Cần kiểm tra **nội dung thực sự được công bố**, thời điểm và mức gián đoạn trong môi trường mục tiêu.

### Ma trận thử nghiệm tối thiểu

| Ca kiểm thử | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Cập nhật polite | Đặt focus trong ô tìm kiếm, áp dụng bộ lọc. | Có thông báo “Tìm thấy N kết quả”; không giật focus khỏi ô. |
| Cập nhật liên tục | Gõ nhanh một cụm từ. | Không nghe mỗi ký tự một thông báo; kết quả có ý nghĩa sau khi dừng nhập. |
| Một câu ngắn đổi số | Thay 2 thành 3 trong vùng atomic. | Nghe được ngữ cảnh, không chỉ số “3” cô lập. |
| Alert cần thiết | Giả lập thông báo cấp bách đã được xác nhận. | Được công bố tương đối sớm, không khiến luồng điều hướng bị mắc kẹt. |
| Nhiều lỗi sau submit | Gửi form với hai lỗi. | Tổng quan lỗi nhận focus **hoặc** thông báo phù hợp; người dùng có thể tới từng trường sửa. |
| Danh sách tin mới | Thêm một mục vào `log`. | Không phải nghe lại toàn bộ lịch sử tin nhắn. |
| Đồng hồ | Quan sát đếm ngược 30 giây. | Không bị đọc lại mỗi giây; mốc quan trọng được thông báo hợp lý. |
| Tiến độ | Cập nhật 1% liên tiếp. | Không bị đọc 100 lần; người dùng vẫn biết tiến độ khi điều hướng tới control. |
| Xử lý busy | Đặt busy rồi thay một nhóm số; trả về false. | Không nhận thông báo giữa chừng về dữ liệu chưa hoàn chỉnh. |
| Tắt JavaScript | Mở lại trang, thực hiện form/tìm kiếm native. | Vẫn có chức năng và trang kết quả/máy chủ trả lời rõ ràng. |
| Tắt CSS | Chặn stylesheet, gây một lỗi. | Thông báo vẫn có **chữ thật**, không chỉ còn icon. |
| Lỗi mạng | Chặn phản hồi trước khi nhận xác nhận. | Không tự nói “thành công” hoặc “thất bại chắc chắn”; có cách kiểm tra trạng thái. |

### Bước 1 — Thử bằng bàn phím

1. Dùng **Tab** để tới điều khiển đang thử.
2. Dùng **Enter**, **Space** hoặc phím tương ứng với điều khiển native.
3. Quan sát focus trước và sau khi thông điệp đổi.
4. Nếu dùng `role="status"`, focus thông thường **không cần chuyển** tới vùng đó.
5. Với lỗi tổng quan, nếu cố ý focus tới phần tổng quan, kiểm tra khả năng **Tab về các trường** và sửa lỗi.
6. Lặp lại khi phóng to, thu hẹp cửa sổ và khi dùng bàn phím ảo nếu có.

### Bước 2 — Thử bằng trình đọc màn hình

Nên thử những tổ hợp có ý nghĩa với sản phẩm, ví dụ **NVDA + Firefox/Chrome**, **VoiceOver + Safari**, **TalkBack + Chrome** nếu được hỗ trợ. Các tổ hợp này không nhất thiết phát âm live region cùng một cách.

Câu hỏi quan trọng:

- Trước khi cập nhật, region đã hiện diện trong accessibility tree chưa?
- Khi cập nhật một câu ngắn, người dùng có **nghe được câu đầy đủ**?
- Khi gõ liên tiếp, ứng dụng có gây **ngắt lời** không?
- Có hiện tượng **đọc lặp** do cả focus và alert/live region không?
- Thông điệp có còn hữu ích nếu người dùng nghe sau một khoảng trễ?
- Nếu thông báo bị bỏ lỡ hoặc người dùng tắt âm, họ có thể **đọc lại nội dung trên màn hình** không?

Không kết luận một sản phẩm đạt khả năng tiếp cận chỉ vì một tổ hợp đã phát âm đúng. Hành vi thật có thể bị ảnh hưởng bởi chế độ đọc, cài đặt của người dùng, phiên bản hệ điều hành và tốc độ cập nhật.

### Bước 3 — Dùng Developer Tools

Kiểm tra trong **Elements** và **Accessibility**:

- `role` phản ánh `status`, `alert`, `log` hay role khác như bạn mong muốn.
- `aria-live` ngầm định/khai báo có mức ưu tiên phù hợp.
- `aria-atomic` không khiến vùng dài bị đọc lại.
- `aria-relevant` chỉ thông báo loại thay đổi thực sự cần.
- `aria-busy` được trả về `false` sau khi cập nhật xong.
- Các ID trong `aria-describedby`/`aria-labelledby` trỏ đúng phần tử.
- Một đoạn bị `hidden`/`display:none`/`aria-hidden=true` không bị hiểu lầm là vùng đang được công bố.

Trong Console, có thể quan sát:

~~~javascript
const status = document.querySelector("#lesson-search-status");

if (status) {
  console.log("Role:", status.getAttribute("role"));
  console.log("aria-live tường minh:", status.getAttribute("aria-live"));
  console.log("Nội dung:", status.textContent);
}
~~~

`getAttribute("aria-live")` trả `null` trên `role="status"` nếu bạn không viết thuộc tính đó tường minh. **Đây không phải lỗi**: role đã có mức `polite` ngầm định. Hãy xem công cụ Accessibility và kiểm thử thực tế thay vì chỉ kiểm tra raw attribute.

### Bước 4 — Thử khi quá nhiều sự kiện xảy ra

Một mẫu hoạt động tốt khi chỉ có một thông báo có thể gây rối khi:

- Người dùng gõ và bộ lọc thay đổi mỗi 200 ms.
- Ba yêu cầu mạng chạy đồng thời; response cũ đến sau response mới.
- Đồng hồ và thanh tiến độ cùng cập nhật liên tục.
- Một lỗi form khiến ba vùng `alert` và một vùng `status` công bố cùng lúc.
- Một danh sách tin nhắn nhận 50 tin mới trong thời gian ngắn.

Trong các tình huống này, cần **đếm/gộp**, **loại kết quả cũ**, **giảm thông báo lặp** hoặc **chọn một thông điệp ưu tiên**. Đừng giải quyết bằng cách nâng tất cả thành `assertive`.

## 21. Các lỗi thường gặp

| Sai lầm | Tác hại | Cách sửa |
| --- | --- | --- |
| Gắn `aria-live="assertive"` lên toàn trang. | Thay đổi nhỏ cũng có thể ngắt lời liên tục. | Tạo vùng nhỏ, chọn `polite` cho trạng thái thường. |
| Dùng `role="alert"` cho bộ đếm kết quả tìm kiếm. | Phát thông báo khẩn khi không cần. | Dùng `role="status"` và cập nhật sau khi kết quả ổn định. |
| Dùng `role="status"` cho một panel hàng trăm hàng, atomic true. | Có thể đọc lại nội dung dài. | Tách vùng status tóm tắt khỏi danh sách. |
| Tạo `<p role="status">` cùng lúc với nội dung cần đọc. | Một số screen reader bỏ qua cập nhật đầu. | Đưa vùng rỗng vào DOM trước rồi cập nhật text. |
| Đặt status là `hidden` rồi thay `textContent`. | Vùng có thể bị loại khỏi accessibility tree. | Giữ vùng sống hiện diện; ẩn thị giác bằng kỹ thuật phù hợp nếu cần. |
| Hiểu `aria-live="off"` là ẩn nội dung. | Nhầm hành vi công bố với hiển thị. | Phân biệt live level với `hidden`/`aria-hidden`. |
| Thay một số trong atomic false rồi kỳ vọng nghe cả câu. | Người dùng chỉ nghe số rời ngữ cảnh. | Dùng atomic true với vùng nhỏ hoặc cập nhật nguyên câu. |
| Đặt `aria-atomic="true"` lên log nhiều trang. | Đọc lại toàn bộ lịch sử. | Dùng `role="log"`/atomic false cho mục mới. |
| Dùng `aria-relevant="all"` cho danh sách lọc liên tục. | Phát cả thêm, sửa và xóa hàng loạt. | Dùng status đếm kết quả hoặc additions khi thích hợp. |
| Quên trả `aria-busy="false"` sau khi lỗi. | Thông báo có thể tiếp tục bị trì hoãn. | Dùng `finally` hoặc luồng trạng thái đảm bảo hoàn tất. |
| Đặt vùng status **bên trong vùng đang busy**. | Thông báo chờ có thể bị hoãn đúng lúc cần. | Đặt status ngoài vùng busy khi hợp lý. |
| Đưa focus vào status “Đã lưu”. | Người dùng mất vị trí gõ. | Giữ focus; live region tự công bố khi thuận tiện. |
| Focus tổng quan lỗi **và** thêm role alert cùng câu. | Nguy cơ thông báo lặp. | Chọn một đường công bố chính, có lỗi chi tiết tại trường. |
| Cứ bấm phím là cập nhật live region. | Ngắt lời và tạo hàng đợi thông báo dài. | Debounce/gộp, chỉ công bố trạng thái có ý nghĩa. |
| Tưởng JavaScript `alert()` luôn là cách tốt nhất để báo lỗi. | Popup buộc tương tác, làm gián đoạn không cần thiết. | Dùng thông điệp HTML với role/focus phù hợp. |
| Chỉ có spinner CSS không có chữ. | Không biết đang chờ việc gì. | Hiển thị “Đang gửi…”, “Đang tải…” bằng văn bản. |
| Đọc lại toàn bộ tin nhắn khi có tin mới. | Người dùng mất ngữ cảnh và thời gian. | Log với additions/atomic false, hoặc gộp số tin mới. |
| Báo “Thành công” ngay khi bắt đầu `fetch()`. | Server có thể từ chối hoặc mạng ngắt. | Chờ kết quả nghiệp vụ thật từ máy chủ. |
| Nghĩ HTTP `202` có nghĩa tác vụ đã hoàn tất. | Có thể mới tiếp nhận để xử lý tiếp. | Nói “Đã tiếp nhận, đang xử lý” nếu hợp đồng đúng như vậy. |
| Tự động retry khi không nhận response. | Có thể tạo hai tác vụ ghi dữ liệu. | Kiểm tra trạng thái và dùng idempotency khi cần. |
| Chèn phản hồi máy chủ vào `innerHTML` không kiểm soát. | Có nguy cơ chèn nội dung nguy hiểm. | Dùng `textContent` cho thông điệp dạng chữ. |
| Tin một thuộc tính ARIA bảo đảm tương thích mọi thiết bị. | Hành vi đọc khác nhau giữa browser/screen reader. | Kiểm thử cặp công nghệ hỗ trợ mà sản phẩm phục vụ. |
| Bỏ hết HTML gốc, chỉ tạo nút/biểu mẫu bằng script. | JS tải hỏng thì mất chức năng. | Dùng native HTML làm nền, nâng cao bằng JS khi có. |

## 22. Bài tập thực hành

### Bài 1 — Chọn cách công bố phù hợp

Với từng tình huống, hãy chọn **`role="status"`, `role="alert"`, `role="log"`, `role="timer"`, thành phần HTML native hoặc không cần live region**, và giải thích:

1. Người dùng lọc danh sách bài học và có 12 kết quả.
2. Người dùng di chuyển giữa các option của select.
3. Máy chủ xác nhận đã lưu bản nháp.
4. Hệ thống nhận thêm tin nhắn vào hội thoại đang mở.
5. Đồng hồ đếm ngược thay đổi mỗi giây.
6. Máy chủ xác nhận tài khoản bị khóa ngay trong tác vụ đang thực hiện và cần thông báo tức thì.
7. Người dùng chuyển sang trang kết quả tìm kiếm mới qua HTTP GET.
8. Thanh tiến độ thay đổi từ 40% sang 41%.

### Bài 2 — Phân biệt `polite`, `assertive` và `off`

Giải thích các giá trị:

~~~html
<p aria-live="polite" id="a"></p>
<p aria-live="assertive" id="b"></p>
<p aria-live="off" id="c"></p>
~~~

Trả lời: vùng nào có thể cắt lời đang đọc? Vùng nào thường chờ thời điểm thích hợp? `off` có làm nội dung biến mất không? Vì sao không được suy rằng các mức này bảo đảm thời gian phát âm chính xác?

### Bài 3 — Sửa mẫu live region không đáng tin

Mã sau chỉ chạy sau khi người dùng nhấn Tìm kiếm:

~~~javascript
const p = document.createElement("p");
p.setAttribute("role", "status");
p.textContent = "Tìm thấy 5 bài học.";
document.body.append(p);
~~~

Hãy nêu vấn đề và sửa theo **mẫu HTML có một vùng status rỗng từ trước**. Không chuyển focus chỉ để phát thông báo.

### Bài 4 — `aria-atomic` và `aria-relevant`

Một bảng tin có 100 mục. Mỗi giây thêm một mục, đồng thời xóa mục cũ nhất. Người phát triển dùng:

~~~html
<div id="feed"
     aria-live="assertive"
     aria-atomic="true"
     aria-relevant="all">
  <!-- Hàng trăm mục -->
</div>
~~~

Hãy chỉ ra tối thiểu ba vấn đề và viết lại vùng chứa theo một hướng phù hợp hơn cho **log có thứ tự**, để không đọc lại toàn bộ lịch sử.

### Bài 5 — Bộ lọc có thông báo không quá nhiều

Cho HTML:

~~~html
<label for="search">Lọc bài học</label>
<input id="search" type="search">
<p id="search-summary" role="status"></p>
~~~

Hãy viết hàm JavaScript:

1. Lắng nghe sự kiện `input`.
2. Chờ người dùng ngừng gõ khoảng 400–600 ms rồi mới thông báo.
3. Nếu chuỗi trạng thái mới giống chuỗi hiện tại, **không cập nhật lại**.
4. Giữ focus ở `#search`.

Bạn có thể giả định số kết quả được tính từ một danh sách dữ liệu sẵn có.

### Bài 6 — Tránh thông báo lỗi hai lần

Ứng dụng sau submit nhận hai lỗi từ máy chủ. Người phát triển viết:

~~~javascript
status.textContent = "Có hai lỗi trong biểu mẫu.";
summary.setAttribute("role", "alert");
summary.textContent = "Có hai lỗi trong biểu mẫu.";
summary.focus();
~~~

Hãy chỉ ra vấn đề và đề xuất một thiết kế có **tổng quan lỗi**, `tabindex="-1"`, liên kết hoặc hướng dẫn đến từng trường sai, `aria-invalid`/`aria-describedby` và **một cơ chế công bố chính**.

### Bài 7 — `aria-busy` khi cập nhật nhiều phần

Trong một panel hiển thị tổng số bài đã hoàn thành, bài còn lại và phần trăm, script cập nhật ba con số bằng các thao tác nối tiếp. Hãy viết ví dụ dùng `aria-busy` để không phát dữ liệu chưa hoàn chỉnh và **đảm bảo trả về false**. Thông báo “Tiến độ đã cập nhật” nên đặt ở đâu nếu muốn tránh nó bị busy làm trì hoãn?

### Bài 8 — Bài tập về gửi biểu mẫu và lỗi mạng

Một form đăng ký POST:

- Khi bấm gửi, JavaScript gọi `fetch()`.
- Máy chủ có thể trả HTTP 201 xác nhận ghi nhận, HTTP 202 tiếp nhận để xử lý sau, HTTP 422 báo dữ liệu sai hoặc không nhận được response.

Hãy viết **bốn câu trạng thái tương ứng**. Nêu trường hợp nào dùng status polite, trường hợp nào nên đưa focus tới tổng quan lỗi, và vì sao không nói “Đăng ký thất bại chắc chắn” khi mất mạng.

### Bài 9 — Chat log và timer

Viết HTML tối thiểu cho:

1. Một luồng tin nhắn `role="log"` có tên dễ tiếp cận, `aria-relevant="additions"` và `aria-atomic="false"`.
2. Một đồng hồ đếm ngược `role="timer"`.
3. Một `role="status"` riêng để công bố **duy nhất** mốc còn một phút.

Giải thích vì sao không đặt `aria-live="assertive"` cho đồng hồ thay đổi mỗi giây.

### Bài 10 — Kiểm thử và phương án không JavaScript

Thiết kế form tìm bài học HTML:

- Có `<form action="/tim-bai" method="get">`, một `<input type="search" name="q">` với `label`, nút submit và danh sách liên kết ngữ nghĩa.
- Khi JavaScript chạy, có thể lọc tại chỗ và cập nhật một status polite.
- Khi JavaScript **không chạy**, người dùng vẫn gửi GET và nhận trang kết quả từ máy chủ.

Hãy nêu tối thiểu **sáu ca kiểm thử**, gồm focus, trình đọc màn hình, cập nhật nhanh, CSS/JS bị chặn và tình huống không có kết quả.

### Bài 11 — Phát hiện lỗi ARIA từ mã HTML

Đoạn mã:

~~~html
<main aria-live="assertive" aria-atomic="true">
  <h1>Khóa học HTML</h1>
  <form>
    <input id="q" placeholder="Tìm kiếm">
    <button>Tìm</button>
  </form>
  <p id="status" role="alert" hidden>Đang tìm…</p>
  <div id="results">
    <!-- JavaScript thay toàn bộ danh sách ở đây -->
  </div>
</main>
~~~

Hãy nêu tối thiểu **sáu vấn đề** về ARIA, HTML ngữ nghĩa hoặc dự phòng khi JavaScript hỏng; viết lại một khung HTML hợp lý để script chỉ cần cập nhật status và danh sách kết quả.

## 23. Đáp án tự đối chiếu

### Bài 1

1. **`role="status"`**: kết quả tìm kiếm không cần ngắt lời.
2. **Native `<select>`**: trạng thái chọn được công bố qua điều khiển, không cần live region lặp.
3. **`role="status"`**: sau khi server xác nhận lưu thành công.
4. **`role="log"`**: tin mới theo thứ tự; có thể gộp thông báo tùy tần suất.
5. **`role="timer"`**: không công bố mỗi giây.
6. Có thể cân nhắc **`role="alert"`** nếu thông tin đủ khẩn để gián đoạn; vẫn phải bảo đảm nội dung đúng và cách xử lý rõ.
7. **Không bắt buộc live region**: trang mới có tiêu đề và nội dung kết quả rõ.
8. **`<progress>` native** hoặc progressbar đúng ngữ nghĩa; không cần phát status cho mỗi 1%.

### Bài 2

`polite` yêu cầu thông báo ở thời điểm thuận tiện, thường không cắt lời; `assertive` yêu cầu sớm và **có thể** ngắt hàng đợi đọc. `off` không yêu cầu thông báo thay đổi tự động trong nền nhưng **không ẩn nội dung**. Các giá trị là mức ưu tiên được trình duyệt/công nghệ hỗ trợ diễn giải; cài đặt người dùng và phần mềm quyết định hành vi cuối cùng.

### Bài 3

Khi tạo region và nội dung cùng lúc, công nghệ hỗ trợ có thể chưa kịp nhận biết đó là vùng sống. HTML nên chứa:

~~~html
<button id="search-button" type="button">Tìm kiếm</button>
<p id="search-status" role="status"></p>
~~~

~~~javascript
const button = document.querySelector("#search-button");
const status = document.querySelector("#search-status");

if (button && status) {
  button.addEventListener("click", () => {
    // Chỉ là ví dụ dữ liệu đã có; sản phẩm thật cần kết quả thực tế.
    status.textContent = "Tìm thấy 5 bài học.";
  });
}
~~~

Vùng đã có trước khi cập nhật, không cần focus tới `status`.

### Bài 4

Ba vấn đề: `assertive` gây ngắt lời; `aria-atomic="true"` có thể đọc lại toàn vùng dài; `aria-relevant="all"` yêu cầu thông báo cả việc xóa mục cũ. Mẫu tốt hơn:

~~~html
<h2 id="feed-heading">Hoạt động gần đây</h2>
<div role="log"
     aria-labelledby="feed-heading"
     aria-relevant="additions"
     aria-atomic="false">
  <ol id="feed-items">
    <li>Minh đã hoàn thành bài 1.</li>
  </ol>
</div>
~~~

`log` ngầm định `polite`. Khi có nhiều mục đến quá nhanh, sản phẩm vẫn nên **gộp hoặc giới hạn thông báo** để người dùng không nghe liên tục.

### Bài 5

Giả định có sẵn `lessons` gồm các tiêu đề:

~~~javascript
const input = document.querySelector("#search");
const status = document.querySelector("#search-summary");
const lessons = [
  "HTML cơ bản",
  "Biểu mẫu HTML",
  "ARIA trong HTML",
  "Liên kết và URL"
];

if (input && status) {
  let pending;

  input.addEventListener("input", () => {
    clearTimeout(pending);

    pending = setTimeout(() => {
      const keyword = input.value.trim().toLocaleLowerCase("vi");
      const count = lessons.filter((title) =>
        title.toLocaleLowerCase("vi").includes(keyword)
      ).length;

      const message = count === 0
        ? "Không tìm thấy bài học phù hợp."
        : "Có " + count + " bài học phù hợp.";

      if (status.textContent !== message) {
        status.textContent = message;
      }
    }, 500);
  });
}
~~~

Script không gọi `focus()`, nên focus vẫn ở ô tìm kiếm. Độ trễ 500 ms là ví dụ, cần kiểm thử theo bối cảnh người dùng. Đoạn mã chỉ **thông báo số kết quả**, chưa tự cập nhật danh sách hiển thị; trong ứng dụng thật phải đồng bộ cả dữ liệu và UI.

### Bài 6

Mã ban đầu có nguy cơ **thông báo cùng một lỗi qua status, alert và focus**. Hướng sửa:

~~~html
<section id="error-summary"
         tabindex="-1"
         aria-labelledby="error-title"
         hidden>
  <h2 id="error-title">Chưa thể gửi biểu mẫu</h2>
  <p>Có hai trường cần sửa:</p>
  <ul>
    <li><a href="#name-error-field">Họ và tên không được để trống.</a></li>
    <li><a href="#email-error-field">Email không hợp lệ.</a></li>
  </ul>
</section>

<label for="name-error-field">Họ và tên</label>
<input id="name-error-field" name="full_name"
       aria-invalid="true"
       aria-describedby="name-error-text">
<p id="name-error-text">Hãy nhập họ và tên.</p>

<label for="email-error-field">Email</label>
<input id="email-error-field" name="email"
       type="email"
       aria-invalid="true"
       aria-describedby="email-error-text">
<p id="email-error-text">Hãy nhập email đúng định dạng.</p>
~~~

Sau khi nhận lỗi và đưa nội dung vào DOM:

~~~javascript
const summary = document.querySelector("#error-summary");
if (summary) {
  summary.hidden = false;
  summary.focus();
}
~~~

Ở đây **focus vào tổng quan** là phương án công bố chính; không cần thêm `role="alert"` lên vùng ấy. Trong sản phẩm thật cần cập nhật `aria-invalid`/lỗi khi người dùng sửa, không để thông báo sai vĩnh viễn.

### Bài 7

~~~html
<section id="stats" aria-busy="false">
  <h2>Tổng kết</h2>
  <p id="done">Đã hoàn thành: 2</p>
  <p id="todo">Chưa hoàn thành: 5</p>
  <p id="percent">Tiến độ: 29%</p>
</section>
<p id="stats-status" role="status"></p>
~~~

~~~javascript
const panel = document.querySelector("#stats");
const done = document.querySelector("#done");
const todo = document.querySelector("#todo");
const percent = document.querySelector("#percent");
const status = document.querySelector("#stats-status");

if (panel && done && todo && percent && status) {
  panel.setAttribute("aria-busy", "true");

  try {
    done.textContent = "Đã hoàn thành: 3";
    todo.textContent = "Chưa hoàn thành: 4";
    percent.textContent = "Tiến độ: 43%";
  } finally {
    panel.setAttribute("aria-busy", "false");
  }

  status.textContent = "Tiến độ học đã được cập nhật.";
}
~~~

`status` nằm **ngoài vùng đang busy** để tránh trì hoãn lời thông báo. Các số tính theo tổng 7 bài: 3/7 xấp xỉ **43%**.

### Bài 8

| Kết quả | Thông điệp |
| --- | --- |
| Đang chờ request | “Đang gửi yêu cầu đăng ký…” |
| HTTP 201 và server xác nhận bản ghi đã tạo | “Đăng ký đã được ghi nhận.” |
| HTTP 202 mới tiếp nhận để xử lý sau | “Yêu cầu đã được tiếp nhận và đang chờ xử lý.” |
| HTTP 422 báo dữ liệu sai | “Chưa thể gửi đăng ký. Hãy sửa các trường được đánh dấu.” |
| Mất mạng trước response | “Chưa nhận được xác nhận. Hãy kiểm tra tình trạng đăng ký trước khi thử lại.” |

Đề bài nêu bốn **loại kết quả** (201, 202, 422, không có response) và thêm trạng thái chờ để hoàn thiện luồng. Dùng `status polite` cho đang gửi/đã xác nhận/đã tiếp nhận; với 422 có thể đưa focus tới **tổng quan lỗi** và gắn lỗi cụ thể cạnh trường. Mất mạng không chứng minh server chưa nhận request; retry có thể tạo bản ghi trùng.

### Bài 9

~~~html
<h2 id="chat-title">Thảo luận bài học</h2>
<div id="chat-log"
     role="log"
     aria-labelledby="chat-title"
     aria-relevant="additions"
     aria-atomic="false">
  <ol id="chat-items">
    <li>Lan: Chào cả nhóm!</li>
  </ol>
</div>

<p>
  Còn lại: <span id="clock" role="timer">01:30</span>
</p>

<p id="one-minute-warning" role="status"></p>
~~~

Khi đồng hồ thực sự còn đúng một phút:

~~~javascript
const warning = document.querySelector("#one-minute-warning");
if (warning) {
  warning.textContent = "Còn 1 phút để gửi bài.";
}
~~~

`timer` mặc định có live level `off`; nếu dùng assertive cho từng giây, trình đọc màn hình có thể cắt lời tới **60 lần trong một phút**. Một thông điệp mốc phù hợp hơn; log giữ `atomic=false` để tránh đọc lại lịch sử.

### Bài 10

Khung HTML:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Tìm bài học HTML</title>
  </head>
  <body>
    <main>
      <h1>Tìm bài học HTML</h1>

      <form action="/tim-bai" method="get">
        <label for="q-answer">Từ khóa bài học</label>
        <input id="q-answer" name="q" type="search" required>
        <button type="submit">Tìm bài học</button>
      </form>

      <p id="search-status-answer" role="status"></p>

      <ul id="search-list-answer">
        <li><a href="/html/co-ban">HTML cơ bản</a></li>
        <li><a href="/html/aria">ARIA trong HTML</a></li>
      </ul>
    </main>
  </body>
</html>
~~~

Kiểm thử ít nhất sáu trường hợp:

1. Nhấn Tab tới input/nút: tên dễ tiếp cận rõ, focus không bị mất khi status thay đổi.
2. Nhập từ khóa rồi tìm trong JS: nghe status polite nhưng **không bị gián đoạn**.
3. Gõ nhiều ký tự nhanh: không phát câu mới mỗi phím; chỉ nói kết quả sau khi ổn định.
4. Tìm không có kết quả: thấy và nghe “Không tìm thấy bài học phù hợp”.
5. Tắt JavaScript: form GET gửi tới `/tim-bai` và server trả trang kết quả HTML có heading và danh sách.
6. Tắt CSS: nhãn, input, status và liên kết vẫn đọc được.
7. Dùng screen reader trên các trình duyệt mục tiêu: kiểm tra thông báo một lần và không đọc lại cả danh sách.
8. Tải mạng chậm: không báo thành công/kết quả mới trước khi dữ liệu thực sự sẵn sàng.

### Bài 11

Các vấn đề:

1. `aria-live="assertive"` trên cả `main` có thể khiến **mọi cập nhật lớn** trở thành thông báo ưu tiên cao.
2. `aria-atomic="true"` trên cả `main` có thể khiến đọc lại **toàn trang** khi một dòng thay đổi.
3. `role="alert"` không phù hợp cho “Đang tìm…” thông thường.
4. Vùng status có `hidden` nên có thể không được accessibility tree nhận diện khi update.
5. Input chỉ có placeholder, **thiếu `label`** thật.
6. Input thiếu `name` nên form GET không gửi tên trường truy vấn mong đợi.
7. Form thiếu `action`/`method` rõ ràng và hợp đồng server; phương án fallback chưa được xác định.
8. Danh sách kết quả nếu sinh hoàn toàn bằng script có thể biến mất khi JS không chạy.
9. Nút không có `type="submit"` tường minh, làm ý định khó đọc dù trong form mặc định thường là submit.

Một khung sửa:

~~~html
<main>
  <h1>Khóa học HTML</h1>

  <form action="/tim-bai" method="get">
    <label for="q">Tìm bài học</label>
    <input id="q" name="q" type="search">
    <button type="submit">Tìm bài học</button>
  </form>

  <p id="search-status" role="status"></p>

  <ul id="results">
    <li><a href="/html/co-ban">HTML cơ bản</a></li>
    <li><a href="/html/aria">ARIA trong HTML</a></li>
  </ul>
</main>
~~~

Nếu script chạy, cập nhật **một câu** trong `#search-status` khi kết quả ổn định và cập nhật danh sách theo nhu cầu. Nếu script không chạy, form GET vẫn có thể tới trang kết quả do server trả.

## 24. Nguồn tham khảo kỹ thuật

Các hành vi thông báo phụ thuộc tiêu chuẩn WAI-ARIA và sự phối hợp trình duyệt/công nghệ hỗ trợ. Khi triển khai sản phẩm thực tế, nên đối chiếu:

- [W3C — WAI-ARIA 1.2, trạng thái và thuộc tính](https://www.w3.org/TR/wai-aria-1.2/#state_prop_def): `aria-live`, `aria-atomic`, `aria-relevant`, `aria-busy`, role `status`/`alert`/`log`/`timer`.
- [W3C — WCAG 2.2, SC 4.1.3 Status Messages](https://www.w3.org/TR/WCAG22/#status-messages): thông báo trạng thái có thể được công nghệ hỗ trợ xác định mà không cần focus, mức AA.
- [W3C WAI — Understanding SC 4.1.3 Status Messages](https://www.w3.org/WAI/WCAG21/Understanding/status-messages.html): phạm vi của status message, các ví dụ và sự khác biệt với thay đổi ngữ cảnh.
- [MDN — ARIA live regions](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions): khởi tạo vùng trước cập nhật, mức live và khả năng tương thích.
- [MDN — Status role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role): polite, atomic, không chuyển focus chỉ để công bố.
- [MDN — Alert role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/alert_role): assertive và cảnh báo tránh lạm dụng.
- [MDN — Log role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/log_role): thêm mục có thứ tự và không đọc lại toàn bộ log.
- [MDN — aria-busy](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-busy): trì hoãn thông báo trong khi vùng đang cập nhật.
- [MDN — Timer role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/timer_role): bộ đếm thời gian có live level mặc định off.

Các endpoint như `/tim-bai` và `/dang-ky-buoi-hoc` trong mã đều là **đường dẫn minh họa**. Để chúng hoạt động, máy chủ phải triển khai đúng tuyến, kiểm tra dữ liệu và trả phản hồi phù hợp. Các ví dụ không thay thế thử nghiệm trên tổ hợp browser/screen reader mà sản phẩm hỗ trợ.

## Ghi nhớ

- **Live region giúp thông báo thay đổi trong DOM mà không cần chuyển focus.** Không phải mọi thay đổi nội dung đều cần công bố; ưu tiên câu tóm tắt có ý nghĩa thay vì đọc lại cả danh sách.
- **`role="status"`** ngầm định `aria-live="polite"` và `aria-atomic="true"`, thích hợp cho trạng thái thông thường. **`role="alert"`** ngầm định `assertive`, chỉ dùng khi nội dung thực sự cần chú ý ngay.
- **`aria-live="off"` không ẩn nội dung**. `role="log"` phù hợp với mục mới có thứ tự; `role="timer"` tránh đọc từng giây; `<progress>` biểu diễn tiến độ thay vì phát lời từng phần trăm.
- Đặt **vùng sống rỗng có sẵn trong DOM** trước khi cập nhật `textContent`; đừng kỳ vọng vùng đang `hidden` hoặc vừa được tạo cùng nội dung sẽ luôn được đọc.
- **`aria-atomic`** kiểm soát đọc cả vùng hay phần đổi; **`aria-relevant`** mô tả loại thay đổi; **`aria-busy`** báo vùng cập nhật dở và phải được đưa về false.
- **Tránh cập nhật liên tục** cho từng ký tự, từng giây, từng phần trăm. Gộp kết quả, giảm thông báo lặp, chỉ phát khi có thông tin mới quan trọng.
- Với lỗi form cần hành động, **chuyển focus tới tổng quan lỗi** có thể tốt hơn bật alert đồng thời. Không cướp focus khi chỉ báo “Đang tải” hoặc “Đã lưu”.
- **Chỉ báo thành công sau xác nhận máy chủ.** HTTP `202`, lỗi mạng và kết quả chưa rõ phải được mô tả chính xác; tránh gửi trùng hoặc hứa quá mức.
- Giữ **HTML form, nhãn, danh sách và thông báo chữ thật** làm nền để trang còn dùng được khi CSS/JavaScript lỗi; kiểm thử bàn phím, trình đọc màn hình và điều kiện mạng chậm trước khi sử dụng trong sản phẩm.
