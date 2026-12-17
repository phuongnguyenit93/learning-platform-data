# contenteditable, spellcheck và các đặc điểm của vùng chỉnh sửa

Một trang HTML có thể cho phép người dùng sửa văn bản ngay tại vị trí đang đọc, chẳng hạn ghi chú trong tài liệu, thay tên mục hoặc soạn phần mô tả. Thuộc tính toàn cục `contenteditable` xác định phần tử có thể chỉnh sửa trực tiếp; `spellcheck` cho trình duyệt biết có nên kiểm tra chính tả của nội dung hay không. Hai thuộc tính liên quan đến trải nghiệm nhập văn bản, nhưng **không thay thế nhau**: cho phép chỉnh sửa không đồng nghĩa với bật kiểm tra chính tả, và kiểm tra chính tả không tự tạo vùng chỉnh sửa.

Bài này thuộc chương **Thuộc tính toàn cục** của mô-đun **WEB_HTML**, nơi chúng ta học cách tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn sử dụng được khi tải tài nguyên chậm hoặc gặp lỗi. Trọng tâm là hiểu đúng giá trị thuộc tính, hành vi kế thừa, nhập liệu bằng bàn phím, khả năng tiếp cận, cách lấy dữ liệu và giới hạn của các trình soạn thảo tạo bằng HTML.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Dùng đúng `contenteditable="true"`, `contenteditable="false"` và `contenteditable="plaintext-only"`; phân biệt thuộc tính liệt kê giá trị với thuộc tính Boolean.
- Giải thích vùng chỉnh sửa được kế thừa như thế nào, vì sao vùng chỉnh sửa lồng nhau có cách nhận focus khác nhau và khi nào cần `tabindex="0"`.
- Dùng `spellcheck` có chủ đích; hiểu tác động của `lang`, cài đặt trình duyệt và từ điển.
- Tạo một vùng ghi chú có tên truy cập được bằng trình đọc màn hình và có thể dùng bằng bàn phím.
- Phân biệt chỉnh sửa trên trang với gửi biểu mẫu, lưu bền vững dữ liệu và kiểm tra hợp lệ ở phía máy chủ.
- Nhận ra rủi ro khi lấy nội dung HTML do người dùng sửa rồi chèn lại bằng `innerHTML`.

## 2. Hai thuộc tính toàn cục giải quyết hai việc khác nhau

Cả `contenteditable` và `spellcheck` là **thuộc tính toàn cục** (global attributes), có thể xuất hiện trên nhiều loại phần tử HTML. Tuy nhiên, việc đặt thuộc tính chưa bảo đảm mọi phần tử sẽ có trải nghiệm giống nhau; điều đó còn phụ thuộc loại phần tử, trình duyệt và hoàn cảnh sử dụng.

~~~html
<p contenteditable="true" spellcheck="true">
  Bạn có thể nhấp vào đây và sửa câu này.
</p>

<p spellcheck="true">
  Đây là văn bản thông thường, không tự trở thành vùng chỉnh sửa.
</p>
~~~

Ở đoạn đầu, người dùng có thể đặt con trỏ và sửa văn bản trong phần tử `p`. Đoạn thứ hai vẫn là nội dung đọc thông thường; `spellcheck="true"` không trao khả năng chỉnh sửa cho nó.

| Thuộc tính | Kiểm soát điều gì? | Không tự thực hiện điều gì? |
| --- | --- | --- |
| `contenteditable` | Cho phép hoặc không cho phép người dùng chỉnh sửa nội dung trực tiếp trong phần tử. | Không tự tạo nút **Lưu**, không gửi giá trị vào biểu mẫu, không kiểm tra dữ liệu trước khi lưu. |
| `spellcheck` | Cho biết văn bản có thể được trình duyệt kiểm tra lỗi chính tả/ngôn ngữ theo điều kiện hỗ trợ. | Không bảo đảm phát hiện mọi lỗi, không tự sửa tất cả lỗi, không biến phần tử thành vùng nhập liệu. |

Khi cần nhập dữ liệu chuẩn của biểu mẫu (tên, email, mô tả ngắn), hãy ưu tiên `<input>` hoặc `<textarea>` vì chúng có ngữ nghĩa và cơ chế gửi dữ liệu sẵn có. `contenteditable` phù hợp hơn khi yêu cầu người dùng **sửa trực tiếp một vùng nội dung trong trang** hoặc xây dựng trình biên tập riêng.

## 3. Giá trị và cách diễn giải của contenteditable

### 3.1. Đây là thuộc tính liệt kê, không phải thuộc tính Boolean

`contenteditable` là thuộc tính **liệt kê giá trị** (*enumerated attribute*). Các giá trị quan trọng là:

| Cách viết | Ý nghĩa |
| --- | --- |
| `contenteditable` hoặc `contenteditable=""` | Có hiệu lực như `contenteditable="true"`: cho phép chỉnh sửa. |
| `contenteditable="true"` | Nội dung có thể chỉnh sửa, bao gồm khả năng chỉnh sửa định dạng/HTML tùy trình duyệt. |
| `contenteditable="false"` | Phần tử không kế thừa khả năng chỉnh sửa của vùng cha. |
| `contenteditable="plaintext-only"` | Vùng chỉ nhận thao tác chỉnh sửa **văn bản thuần**; khi dán nội dung, định dạng văn bản phong phú được loại bỏ. |
| Không có thuộc tính | Khả năng chỉnh sửa thường được **kế thừa từ phần tử cha**; nếu không có vùng cha chỉnh sửa thì mặc định không chỉnh sửa được. |
| Giá trị không hợp lệ, ví dụ `contenteditable="yes"` | Không phải cách bật chỉnh sửa hợp lệ; được xử lý theo trạng thái mặc định/kế thừa, có thể gây kết quả ngoài ý muốn. |

Ví dụ so sánh:

~~~html
<p contenteditable="true">Có thể sửa nội dung này.</p>
<p contenteditable="false">Không sửa trực tiếp đoạn này.</p>
<p contenteditable>Viết tắt hợp lệ của trạng thái true.</p>
<p contenteditable="plaintext-only">
  Nhập ghi chú chỉ gồm văn bản thuần.
</p>
~~~

Đừng dùng cách suy luận “có thuộc tính tức là bật” như ở các thuộc tính Boolean. Viết `contenteditable="false"` **thật sự tắt** tính chỉnh sửa ở vùng đó.

Giá trị `plaintext-only` được các trình duyệt hiện đại hỗ trợ, nhưng chi tiết thao tác nhập, dán và cách xử lý nội dung có thể khác nhau theo trình duyệt/phiên bản. Nếu sản phẩm bắt buộc giới hạn văn bản thuần, hãy kiểm thử môi trường mục tiêu và kiểm tra lại dữ liệu trước khi lưu; không chỉ dựa vào hành vi trên trình duyệt.

### 3.2. Kế thừa và vùng chỉnh sửa lồng nhau

~~~html
<section contenteditable="true">
  <h2>Biên bản cuộc họp</h2>
  <p>Đoạn này được sửa vì nằm trong vùng cha có thể chỉnh sửa.</p>

  <p contenteditable="false">
    Đoạn này được đánh dấu không cho sửa trực tiếp.
  </p>
</section>
~~~

Trong ví dụ, `section` là **vùng chỉnh sửa gốc** (*editing host*) vì chính nó được bật chỉnh sửa và không nằm trong một vùng cha đã chỉnh sửa. Nội dung con thông thường thừa hưởng trạng thái cho phép sửa; `p contenteditable="false"` làm rõ một ngoại lệ.

Với vùng chỉnh sửa nằm bên trong vùng chỉnh sửa khác, cần phân biệt hai khái niệm:

- **Có thể sửa**: phần tử có trạng thái cho phép thao tác chỉnh sửa trong ngữ cảnh của nó.
- **Có thể đến bằng phím Tab**: phần tử có nằm trong thứ tự focus tuần tự của tài liệu hay không.

Một vùng `contenteditable` đứng độc lập thường tham gia thứ tự Tab. Một phần tử `contenteditable` lồng trong vùng đã chỉnh sửa **thường không tự thành một điểm Tab riêng**. Nếu thực sự cần người dùng Tab đến vùng con, có thể đặt `tabindex="0"`:

~~~html
<div contenteditable="true">
  <p>Ghi chú chung có thể sửa.</p>

  <div
    contenteditable="true"
    tabindex="0"
    role="textbox"
    aria-label="Ghi chú bổ sung"
    aria-multiline="true"
  >
    Phần ghi chú bổ sung cần được focus riêng.
  </div>
</div>
~~~

Tuy nhiên, vùng chỉnh sửa lồng nhau thường gây khó dự đoán khi lựa chọn văn bản, dán, nhấn Enter và di chuyển con trỏ. Với giao diện đơn giản, tốt hơn nên dùng **các vùng chỉnh sửa độc lập**, mỗi vùng có tên và mục đích rõ ràng. Đừng gắn `tabindex="0"` bừa bãi cho mọi phần tử; nó chỉ phù hợp nếu cần thêm một điểm dừng bàn phím.

### 3.3. Nội dung người dùng sửa làm thay đổi DOM

Khi người dùng nhập vào vùng `contenteditable`, trình duyệt có thể thay đổi các nút văn bản và phần tử con trong DOM. Ví dụ, gõ Enter trong vùng chỉnh sửa phong phú có thể sinh thêm `div`, `p` hoặc `br`, tùy trình duyệt và ngữ cảnh. Dán văn bản từ một trang khác cũng có thể đem theo định dạng.

~~~html
<div contenteditable="true">
  <p>Tên sự kiện: <strong>Ngày hội sách</strong></p>
  <p>Giờ bắt đầu: 9 giờ.</p>
</div>
~~~

Ở đây, người dùng có thể sửa cả văn bản và một phần định dạng. Nếu muốn vùng nhập đơn giản hơn, hãy xem xét:

~~~html
<div contenteditable="plaintext-only" lang="vi">
  Ghi chú không cần định dạng đậm, nghiêng hay liên kết.
</div>
~~~

**Lưu ý:** `plaintext-only` tác động đến cách người dùng chỉnh sửa, không biến mọi nội dung do ứng dụng chèn vào vùng đó thành dữ liệu đã được kiểm tra an toàn. Nếu ứng dụng tiếp nhận HTML từ nguồn khác, vẫn cần xử lý dữ liệu đúng cách.

## 4. spellcheck và vai trò của ngôn ngữ

### 4.1. Giá trị của spellcheck

`spellcheck` cũng là thuộc tính liệt kê, với các trạng thái chủ yếu:

- `spellcheck="true"` hoặc `spellcheck=""`: cho phép trình duyệt kiểm tra văn bản theo các điều kiện hỗ trợ.
- `spellcheck="false"`: yêu cầu không kiểm tra chính tả tại phần tử đó.
- Khi **thiếu thuộc tính** hoặc giá trị không hợp lệ: trình duyệt xác định trạng thái mặc định, có thể dựa vào phần tử, nội dung cha và cài đặt.

~~~html
<label for="ten-bai-viet">Tiêu đề bài viết</label>
<input
  id="ten-bai-viet"
  name="tieuDe"
  type="text"
  spellcheck="true"
  lang="vi"
>

<label for="ma-truy-cap">Mã tham chiếu</label>
<input
  id="ma-truy-cap"
  name="maThamChieu"
  type="text"
  spellcheck="false"
>
~~~

Tiêu đề tiếng Việt là nội dung ngôn ngữ tự nhiên nên có thể cần gợi ý chính tả; mã tham chiếu gồm ký hiệu hoặc chuỗi kỹ thuật không nên bị đánh dấu như từ viết sai. Đây là lựa chọn theo **bản chất dữ liệu**, không phải quy tắc bắt buộc cho mọi ô nhập.

### 4.2. spellcheck không bảo đảm kết quả giống nhau ở mọi máy

~~~html
<p contenteditable="true" spellcheck="true" lang="vi">
  Hãy sửa đoạn mô tả sự kiện này.
</p>

<p contenteditable="true" spellcheck="true" lang="en">
  Please check the spelling in this short paragraph.
</p>
~~~

`lang="vi"` hoặc `lang="en"` khai báo ngôn ngữ nội dung, giúp công nghệ hỗ trợ và các công cụ xử lý ngôn ngữ. Nhưng việc gạch chân từ sai còn phụ thuộc trình duyệt, hệ điều hành, bộ từ điển, quyền/cài đặt kiểm tra chính tả và ngôn ngữ thực sự được hỗ trợ. Có máy không hiện dấu gạch chân nào, dù thuộc tính đã là `true`.

**Phân biệt rõ:**

1. **Kiểm tra chính tả**: gợi ý từ có thể bị viết sai; không phải kiểm tra tính đúng đắn về nội dung, ngữ pháp hoặc sự thật.
2. **Xác thực biểu mẫu**: kiểm tra ràng buộc như `required`, `type="email"`, `minlength` hay quy tắc máy chủ; `spellcheck` không thay thế việc này.
3. **Tự sửa**: một số bàn phím/trình duyệt có cơ chế tự thay từ; bật `spellcheck` không đảm bảo tự sửa và không đồng nghĩa người dùng đã đồng ý mọi thay đổi.

Đừng dùng cách xác định “không bị gạch chân nên dữ liệu hợp lệ”. Ứng dụng vẫn phải tự xác nhận dữ liệu đáp ứng yêu cầu nghiệp vụ.

## 5. Những đặc điểm cần lưu ý khi tạo vùng chỉnh sửa

### 5.1. Focus, bàn phím và khả năng tiếp cận

Một vùng `div contenteditable` có thể sửa được bằng chuột nhưng chỉ có khả năng tiếp cận tốt khi người dùng hiểu nó là vùng gì và có thể điều khiển bằng bàn phím. Với vùng nhập ghi chú đơn giản, nên cung cấp:

- **Tên có nghĩa** cho công nghệ hỗ trợ, ví dụ văn bản nhãn và `aria-labelledby` hoặc `aria-label`.
- **Vai trò phù hợp**, ví dụ `role="textbox"` cho vùng chỉnh sửa văn bản có giao diện như hộp nhập.
- **Thông tin nhiều dòng** bằng `aria-multiline="true"` nếu người dùng có thể nhập nhiều dòng.
- **Hướng dẫn rõ ràng**, có thể liên kết bằng `aria-describedby`. Không dùng placeholder làm nhãn duy nhất.
- **Dấu focus nhìn thấy được** khi người dùng dùng bàn phím. Không vô hiệu hóa outline nếu không thay bằng dấu focus đủ rõ.

Ví dụ vùng ghi chú có tên và hướng dẫn:

~~~html
<p id="nhan-ghi-chu"><strong>Ghi chú buổi học</strong></p>
<p id="huong-dan-ghi-chu">
  Chọn vùng bên dưới rồi nhập nội dung. Bản nháp chưa được lưu tự động.
</p>
<div
  id="vung-ghi-chu"
  contenteditable="true"
  spellcheck="true"
  lang="vi"
  role="textbox"
  aria-multiline="true"
  aria-labelledby="nhan-ghi-chu"
  aria-describedby="huong-dan-ghi-chu"
  tabindex="0"
>
  Nội dung ghi chú ban đầu.
</div>
~~~

`tabindex="0"` ở đây diễn đạt rõ rằng vùng phải nhận focus tuần tự; đối với vùng chỉnh sửa độc lập, trình duyệt thường đã cung cấp khả năng đó. Đặt giá trị `0` thay vì số dương để giữ thứ tự Tab tự nhiên. Các thuộc tính ARIA giúp thông báo ý nghĩa cho công nghệ hỗ trợ, nhưng không tự cung cấp cơ chế lưu, phím tắt hay thanh công cụ chỉnh sửa.

### 5.2. Nhập, dán, Enter và Tab

Thử thao tác trên một vùng `contenteditable` ở trình duyệt:

| Thao tác | Điều thường xảy ra | Điều cần kiểm tra |
| --- | --- | --- |
| Nhấp chuột hoặc dùng Tab để focus | Con trỏ nhập xuất hiện trong vùng chỉnh sửa. | Vùng có tên dễ hiểu và dấu focus rõ hay không. |
| Gõ chữ | Văn bản/DOM được cập nhật tại vị trí con trỏ. | Nội dung dài có làm vỡ bố cục không. |
| Nhấn Enter | Có thể tạo dòng mới hoặc phần tử con tùy trình duyệt và chế độ chỉnh sửa. | Cấu trúc sau Enter, cách lưu xuống dòng. |
| Dán văn bản có định dạng | `contenteditable="true"` có thể nhận định dạng; `plaintext-only` hướng tới chỉ văn bản thuần. | Dữ liệu được chèn vào DOM thực tế và yêu cầu làm sạch. |
| Nhấn Tab | Thường chuyển focus sang đối tượng tiếp theo. | Thứ tự focus có hợp lý không, đặc biệt với vùng lồng nhau. |
| Hoàn tác/làm lại | Trình duyệt có thể hỗ trợ lịch sử chỉnh sửa trong vùng. | Hành vi phím tắt trong các trình duyệt mục tiêu. |

Trải nghiệm có thể khác nhau theo hệ điều hành và trình duyệt. Khi xây dựng trình soạn thảo thực tế, phải kiểm thử cả chuột, bàn phím, nhập tiếng Việt có dấu, dán văn bản và trình đọc màn hình. Đừng giả định một lần thử trên một máy phản ánh mọi môi trường.

### 5.3. Vùng chỉnh sửa không tự trở thành trường biểu mẫu

~~~html
<form action="/luu-ghi-chu" method="post">
  <label for="tieu-de">Tiêu đề</label>
  <input id="tieu-de" name="tieuDe">

  <p>Nội dung ghi chú</p>
  <div contenteditable="true" id="ghi-chu">
    Nhập nội dung trực tiếp ở đây.
  </div>

  <button type="submit">Gửi</button>
</form>
~~~

Trong ví dụ, `input name="tieuDe"` là điều khiển biểu mẫu nên có thể được gửi. Ngược lại, `div contenteditable` **không tự có giá trị gửi cùng biểu mẫu** chỉ nhờ thuộc tính `contenteditable`. Đường dẫn `/luu-ghi-chu` cũng chỉ là ví dụ; nó cần một máy chủ xử lý nếu muốn gửi thật.

Nếu một ứng dụng quyết định dùng `contenteditable` làm trình soạn thảo và cần gửi dữ liệu, phải tự đồng bộ nội dung sang trường biểu mẫu hoặc gửi qua cơ chế JavaScript khác. Ví dụ đồng bộ **văn bản thuần** trước khi biểu mẫu gửi đi:

~~~html
<form id="bieu-mau" action="/luu-ghi-chu" method="post">
  <p id="nhan-noi-dung">Nội dung</p>
  <div id="soan-thao"
       contenteditable="plaintext-only"
       role="textbox"
       aria-labelledby="nhan-noi-dung"
       aria-multiline="true">
    Ghi chú mẫu.
  </div>

  <input type="hidden" id="du-lieu" name="noiDung">
  <button type="submit">Lưu ghi chú</button>
</form>

<script>
  const form = document.getElementById("bieu-mau");
  const vungNhap = document.getElementById("soan-thao");
  const truongAn = document.getElementById("du-lieu");

  form.addEventListener("submit", function () {
    truongAn.value = vungNhap.innerText;
  });
</script>
~~~

Đoạn mã minh họa cách lấy nội dung để gửi, **không tự tạo hệ thống lưu**. `innerText` lấy văn bản theo cách gần với nội dung được hiển thị, nhưng việc phân tách dòng có thể khác nhau theo cấu trúc và trình duyệt. Nếu cần định dạng dữ liệu cố định, ứng dụng phải quy định rõ cách chuẩn hóa xuống dòng, khoảng trắng và độ dài. Biểu mẫu minh họa vẫn có thể được gửi khi không chạy JavaScript, nhưng lúc đó trường ẩn không tự được điền; trong sản phẩm cần có phương án dự phòng hoặc ưu tiên `textarea` nếu việc gửi dữ liệu phải hoạt động không phụ thuộc JavaScript.

### 5.4. Chỉnh sửa hiện tại chưa phải là lưu dữ liệu

Khi người dùng sửa nội dung trong DOM, những thay đổi đó chỉ nằm trong trạng thái trang ở thời điểm hiện tại, trừ khi ứng dụng chủ động lưu. Tải lại trang có thể làm mất nội dung mới. Cần phân biệt:

| Hành động | Kết quả |
| --- | --- |
| Chỉnh sửa trực tiếp bằng `contenteditable` | Thay đổi nội dung hiển thị và DOM hiện tại. |
| Đọc nội dung bằng JavaScript | Ứng dụng có bản sao dữ liệu để tiếp tục xử lý. |
| Đưa nội dung vào trường biểu mẫu rồi gửi | Dữ liệu được gửi theo cơ chế biểu mẫu, nếu có đích nhận. |
| Máy chủ xác thực và lưu | Dữ liệu mới có thể được lưu bền vững tùy thiết kế hệ thống. |

Cũng cần cân nhắc việc thông báo trạng thái “Chưa lưu”, “Đã lưu”, xử lý mất kết nối và tránh mất nội dung khi rời trang. Đây là **hành vi ứng dụng**, không được HTML tự động cung cấp chỉ nhờ hai thuộc tính toàn cục.

### 5.5. An toàn dữ liệu khi chấp nhận nội dung có định dạng

Với `contenteditable="true"`, HTML bên trong vùng có thể chứa thẻ, thuộc tính và nội dung được dán hoặc chỉnh sửa. Không nên lấy nội dung đó rồi đưa thẳng vào trang hoặc lưu để hiển thị lại mà thiếu kiểm tra:

~~~js
const vungNhap = document.getElementById("soan-thao");
const vungXem = document.getElementById("xem-truoc");

// Nếu mục tiêu là hiển thị văn bản, hãy dùng textContent.
vungXem.textContent = vungNhap.innerText;

// Không đưa HTML chưa tin cậy vào innerHTML.
// vungXem.innerHTML = vungNhap.innerHTML;
~~~

`textContent` hiển thị dữ liệu nhận vào như văn bản, không phân tích nó thành thẻ HTML mới. Nếu ứng dụng thật sự cần giữ định dạng phong phú, hãy xây quy tắc thẻ/thuộc tính được phép, xử lý làm sạch HTML đúng cách và **kiểm tra lại ở phía máy chủ** trước khi lưu hoặc hiển thị cho người khác. Không coi `contenteditable="plaintext-only"`, `spellcheck` hay kiểm tra trên trình duyệt là hàng rào an toàn.

## 6. Ví dụ hoàn chỉnh: vùng ghi chú chỉnh sửa tại chỗ

Ví dụ dưới đây thể hiện một vùng `contenteditable`, bật gợi ý chính tả, có nhãn cho công nghệ hỗ trợ và nút xem văn bản đang nhập. Trang tự chứa, không tải thư viện, CSS hay phông chữ bên ngoài. Nội dung giới thiệu vẫn đọc được khi JavaScript không chạy; riêng nút **Xem nội dung hiện tại** cần JavaScript để cập nhật kết quả.

Lưu toàn bộ vào `index.html` với mã hóa UTF-8, sau đó mở bằng trình duyệt:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ghi chú học tập - Vùng chỉnh sửa HTML</title>
    <style>
      .vung-nhap {
        border: 1px solid #666;
        border-radius: 0.25rem;
        min-height: 6rem;
        padding: 0.75rem;
      }

      .vung-nhap:focus-visible {
        outline: 3px solid #245fc7;
        outline-offset: 2px;
      }

      pre {
        white-space: pre-wrap;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Ghi chú sau buổi học</h1>
      <p id="ten-vung"><strong>Nội dung ghi chú</strong></p>
      <p id="huong-dan">
        Nhấp vào vùng bên dưới hoặc dùng phím Tab để sửa.
        Nội dung chưa được lưu.
      </p>

      <div
        id="vung-nhap"
        class="vung-nhap"
        contenteditable="true"
        spellcheck="true"
        lang="vi"
        role="textbox"
        aria-multiline="true"
        aria-labelledby="ten-vung"
        aria-describedby="huong-dan"
      >
        <p>Hôm nay tôi học cách dùng thuộc tính toàn cục.</p>
        <p>Tôi sẽ kiểm tra khả năng nhập và dán văn bản.</p>
      </div>

      <p>
        <button id="xem-noi-dung" type="button">
          Xem nội dung hiện tại
        </button>
      </p>
      <p id="trang-thai" role="status">
        Bản ghi chú đang được chỉnh sửa, chưa lưu.
      </p>
      <pre id="ket-qua"></pre>

      <noscript>
        <p>
          JavaScript đang tắt: bạn vẫn đọc và sửa nội dung ghi chú,
          nhưng nút xem nội dung hiện tại không cập nhật được.
        </p>
      </noscript>
    </main>

    <script>
      const vungNhap = document.getElementById("vung-nhap");
      const nutXem = document.getElementById("xem-noi-dung");
      const ketQua = document.getElementById("ket-qua");
      const trangThai = document.getElementById("trang-thai");

      nutXem.addEventListener("click", function () {
        ketQua.textContent = vungNhap.innerText;
        trangThai.textContent =
          "Đang hiển thị nội dung trong phiên này; chưa lưu vào máy chủ.";
      });
    </script>
  </body>
</html>
~~~

**Kiểm tra kết quả:**

1. Đặt con trỏ vào vùng ghi chú; sửa câu, nhấn Enter và thử dán văn bản có định dạng. Dạng HTML bên trong vùng có thể thay đổi.
2. Nếu trình duyệt hỗ trợ kiểm tra chính tả tiếng Việt, từ viết sai có thể được đánh dấu. Nếu không có dấu gạch chân, đó không đủ để kết luận `spellcheck` không hoạt động.
3. Nhấn **Xem nội dung hiện tại**. Văn bản hiện tại được đưa vào `pre` qua `textContent`; vùng này không tạo HTML mới từ nội dung do người dùng nhập.
4. Nhấn Tab để xem thứ tự nhận focus và quan sát dấu viền focus ở vùng nhập.
5. Tạm tắt JavaScript rồi tải lại: nội dung HTML gốc vẫn có thể đọc và sửa; nút xem không cập nhật được kết quả và thông báo `noscript` có thể xuất hiện. Khi tắt CSS, vùng vẫn có thể nhập dù mất viền trang trí.
6. Tải lại sau khi vừa sửa: những thay đổi chưa được lưu có thể biến mất. Ví dụ này không có cơ chế lưu và phục hồi.

## 7. Lỗi thường gặp và hướng khắc phục

| Hiện tượng hoặc cách hiểu sai | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Viết `contenteditable="false"` nhưng tưởng rằng chỉ cần có thuộc tính thì vẫn chỉnh sửa được. | Đây là thuộc tính liệt kê, không phải Boolean. | Dùng `true`, `false` hoặc `plaintext-only` đúng ý định. |
| Một đoạn con bỗng sửa được dù không ghi `contenteditable`. | Trạng thái chỉnh sửa có thể kế thừa từ phần tử cha. | Kiểm tra vùng cha; đặt `contenteditable="false"` nếu cần loại trừ. |
| Không Tab được vào vùng chỉnh sửa lồng nhau. | Vùng lồng không tự tham gia thứ tự focus tuần tự như vùng gốc. | Cân nhắc tách vùng; dùng `tabindex="0"` khi cần vùng con nhận focus riêng. |
| Gõ Enter hoặc dán làm thay đổi thẻ HTML ngoài dự kiến. | Trình duyệt quản lý DOM của vùng chỉnh sửa phong phú. | Kiểm thử theo trình duyệt; xem xét `plaintext-only` và chuẩn hóa dữ liệu. |
| `spellcheck="true"` nhưng không thấy gạch chân lỗi. | Tùy trình duyệt, cấu hình và ngôn ngữ được hỗ trợ. | Khai báo `lang` đúng, kiểm tra cài đặt; không dựa vào dấu gạch chân để xác thực. |
| Đặt `spellcheck="true"` trên đoạn văn thường và nghĩ rằng nó sửa được. | `spellcheck` không bật khả năng chỉnh sửa. | Dùng vùng nhập thích hợp: `input`, `textarea` hoặc `contenteditable`. |
| Người dùng không biết vùng `div` đang cho phép gõ. | Thiếu nhãn, hướng dẫn và trạng thái focus. | Thêm nhãn, vai trò thích hợp, hướng dẫn và style focus rõ ràng. |
| Nhấn **Gửi** nhưng nội dung trong `div contenteditable` không tới máy chủ. | Nó không phải điều khiển biểu mẫu có giá trị tự gửi. | Ưu tiên `textarea` hoặc tự đồng bộ vào trường có `name`. |
| Người dùng mất nội dung sau khi tải lại trang. | Chỉ thay đổi DOM, chưa lưu dữ liệu. | Thiết kế cách lưu, thông báo trạng thái và xử lý phục hồi. |
| Xem trước nội dung người dùng bằng `innerHTML` trực tiếp. | HTML chưa tin cậy có thể bị phân tích như mã đánh dấu. | Dùng `textContent` cho văn bản; xử lý làm sạch và xác thực nếu cần HTML. |

## 8. Thực hành và tự đối chiếu

### Bài A: Dự đoán khả năng chỉnh sửa

Đọc đoạn HTML sau trước khi chạy:

~~~html
<section contenteditable="true" lang="vi">
  <h2>Nhật ký nhóm</h2>
  <p>Mục tiêu trong tuần này.</p>
  <p contenteditable="false">Mã nhóm: A-01.</p>
  <p spellcheck="false">Ký hiệu: XRT-209.</p>
</section>

<div contenteditable="plaintext-only" spellcheck="true" lang="vi">
  Ghi chú nhanh.
</div>
~~~

Trả lời:

1. Đoạn nào kế thừa khả năng sửa từ `section`? Đoạn nào cố ý không cho sửa?
2. `spellcheck="false"` ở đoạn ký hiệu có làm đoạn đó không thể sửa không?
3. Khi dán một đoạn chữ có chữ đậm từ tài liệu khác vào vùng `plaintext-only`, bạn mong đợi gì?
4. Nếu không nhìn thấy gạch chân lỗi ở vùng `spellcheck="true"`, có thể kết luận chắc chắn dữ liệu không sai chính tả không?

### Bài B: Sửa vùng nhập khó dùng

Đoạn sau được người mới viết:

~~~html
<div contenteditable="true">
  Gõ nội dung ở đây...
</div>
<button type="button">Lưu</button>
~~~

Hãy bổ sung tên có nghĩa, hướng dẫn, dấu focus và cơ chế đọc nội dung. Giải thích rõ nút **Lưu** đã thật sự ghi dữ liệu vào đâu, hoặc đổi tên nút theo chức năng mà bạn đã triển khai. Nếu yêu cầu nội dung bắt buộc phải được gửi mà không cần JavaScript, hãy nêu một phần tử HTML phù hợp hơn.

### Bài C: Kiểm thử nhập liệu

Dựa trên ví dụ hoàn chỉnh ở mục 6:

1. Đổi `spellcheck="true"` thành `spellcheck="false"`, sau đó quan sát sự thay đổi trên trình duyệt đang dùng.
2. Đổi `contenteditable="true"` thành `contenteditable="plaintext-only"` rồi thử dán một đoạn có chữ đậm. So sánh hành vi hai chế độ.
3. Bỏ tạm thuộc tính `aria-labelledby` và kiểm tra ý nghĩa vùng chỉnh sửa đối với công nghệ hỗ trợ (nếu có). Khôi phục lại thuộc tính sau khi thử.
4. Tải lại trang và quan sát điều gì xảy ra với nội dung vừa sửa; giải thích vì sao kết quả không liên quan đến `spellcheck`.

### Gợi ý tự đối chiếu

- **Bài A:** `h2`, đoạn “Mục tiêu trong tuần này” và đoạn ký hiệu được đặt trong vùng cha có khả năng chỉnh sửa; đoạn “Mã nhóm: A-01” bị loại trừ nhờ `contenteditable="false"`. `spellcheck="false"` chỉ tắt kiểm tra chính tả, không tắt sửa. `plaintext-only` có mục tiêu dán văn bản không giữ định dạng; kết quả cụ thể cần kiểm tra ở trình duyệt. Không có gạch chân lỗi không chứng minh văn bản đúng.
- **Bài B:** Một lời giải hợp lý là dùng văn bản nhãn `p id="nhan"`, vùng `div contenteditable="true" role="textbox" aria-labelledby="nhan" aria-multiline="true"`, hướng dẫn `aria-describedby` và dấu focus CSS. Nếu nút chỉ hiển thị lại nội dung, hãy đặt tên **Xem nội dung hiện tại** và sử dụng `textContent`. Với dữ liệu biểu mẫu nhiều dòng cần hoạt động khi không có JavaScript, `<textarea name="noiDung">` thường phù hợp hơn.
- **Bài C:** Việc đánh dấu chính tả phụ thuộc hỗ trợ trình duyệt; chế độ văn bản thuần thường bỏ định dạng khi dán; vùng thiếu tên có thể trở nên khó nhận diện với công nghệ hỗ trợ; và nội dung mất sau khi tải lại vì chưa có cơ chế lưu.

## 9. Danh sách tự kiểm tra

- [ ] Chọn `input`/`textarea` cho nhu cầu nhập biểu mẫu thông thường, chỉ dùng `contenteditable` khi thực sự cần sửa nội dung trực tiếp.
- [ ] Viết đúng các giá trị của `contenteditable`; nhớ rằng có tính kế thừa và `false` thật sự mang ý nghĩa.
- [ ] Hiểu sự khác nhau giữa **có thể chỉnh sửa** và **có thể đến bằng Tab**, đặc biệt với vùng lồng nhau.
- [ ] Dùng `spellcheck` theo loại nội dung, có `lang` phù hợp và không xem gợi ý chính tả là kiểm tra dữ liệu.
- [ ] Cung cấp tên, hướng dẫn, dấu focus và thao tác bàn phím cho vùng nhập tùy biến.
- [ ] Quyết định rõ cách đọc, chuẩn hóa, gửi và lưu dữ liệu; không coi thay đổi DOM là đã lưu.
- [ ] Không hiển thị lại HTML từ nguồn chưa tin cậy bằng `innerHTML` nếu chưa có cơ chế xử lý an toàn.
- [ ] Kiểm tra khả năng đọc nội dung gốc khi CSS, JavaScript hoặc tài nguyên mạng không sẵn sàng.

**Điểm cốt lõi:** `contenteditable` điều khiển khả năng **sửa tại chỗ**, còn `spellcheck` chỉ hỗ trợ **gợi ý chính tả**. Một vùng soạn thảo đáng dùng còn phải có tên rõ ràng, thao tác bàn phím, cách xử lý dữ liệu nhất quán, trạng thái lưu minh bạch và hành vi dự phòng khi chức năng bổ sung không hoạt động.
