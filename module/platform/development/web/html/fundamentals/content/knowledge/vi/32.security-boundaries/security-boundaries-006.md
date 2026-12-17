# Sandbox iframe và cấp quyền tối thiểu cho nội dung nhúng

Một trang web có thể nhúng biểu đồ của đối tác, bản xem trước tài liệu, video hoặc nội dung do người dùng tạo bằng `<iframe>`. Nội dung đó được hiển thị **bên trong trang của bạn**, nhưng không có nghĩa tác giả trang chủ và tác giả nội dung nhúng có cùng mức tin cậy. Nếu cấp quyền quá rộng, mã trong iframe có thể chạy script, gửi biểu mẫu, mở cửa sổ, điều hướng hoặc truy cập một số API nhạy cảm ngoài nhu cầu thực tế.

Thuộc tính **`sandbox`** của `iframe` cho phép bắt đầu từ một tập hạn chế, sau đó **chỉ nới đúng những khả năng cần thiết**. Nguyên tắc này gọi là **cấp quyền tối thiểu** (*principle of least privilege*). Tuy nhiên, sandbox không thay thế cho chính sách nguồn gốc (*same-origin policy*), kiểm tra nội dung, xác thực phía máy chủ, Content Security Policy (CSP) hay sự đồng ý của người dùng.

Bài thuộc chương **Ranh giới bảo mật** của mô-đun **WEB_HTML**. Ngoài lựa chọn token sandbox, ta sẽ xem xét cách trình duyệt phân tích iframe, ranh giới DOM và nguồn gốc, thông điệp `postMessage`, Permissions Policy, nội dung và liên kết dự phòng để trang vẫn hữu dụng khi iframe tải chậm hoặc bị chặn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nêu rủi ro khi nhúng tài nguyên khác mức tin cậy, phân biệt **trang cha**, **tài liệu con trong iframe** và **nguồn gốc** của từng bên.
- Giải thích vì sao `sandbox` không có giá trị và `sandbox=""` đều áp dụng tập hạn chế mặc định, còn **không khai báo `sandbox`** thì không áp dụng các hạn chế sandbox đó.
- Chọn các token như `allow-scripts`, `allow-forms`, `allow-popups` hoặc `allow-top-navigation-by-user-activation` theo nhu cầu có thể chứng minh.
- Giải thích cảnh báo quan trọng khi dùng **`allow-scripts` cùng `allow-same-origin` cho iframe cùng nguồn gốc với trang cha**.
- Phân biệt **`sandbox`** với `allow="..."` (Permissions Policy), `referrerpolicy`, chính sách CSP và ranh giới same-origin.
- Biết khi nào giao tiếp giữa trang cha và iframe dùng `postMessage`, cách kiểm tra `origin`, `source` và cấu trúc dữ liệu.
- Viết iframe có `title` dễ hiểu, kích thước hợp lý và thông tin dự phòng ở HTML của trang cha.
- Thực hành kiểm thử khi JavaScript tắt, biểu mẫu bị chặn, URL lỗi, iframe không được phép nhúng hoặc tải chậm.

## 2. iframe là ranh giới tài liệu, không phải một div

### 2.1. Một iframe chứa tài liệu riêng

~~~html
<section aria-labelledby="tieu-de-khung">
  <h2 id="tieu-de-khung">Bản xem trước tài liệu</h2>

  <iframe
    src="/xem-truoc/tai-lieu.html"
    title="Bản xem trước tài liệu hướng dẫn"
    width="640"
    height="360"
  ></iframe>
</section>
~~~

`iframe` tạo một **ngữ cảnh duyệt lồng nhau** (*nested browsing context*). Nội dung iframe có tài liệu, DOM, trạng thái tải và lịch sử điều hướng riêng. Nó không chỉ là `div` mà trang cha có thể tùy tiện điều khiển; truy cập hai chiều còn phụ thuộc vào ranh giới nguồn gốc và cơ chế bảo mật khác.

Trong ví dụ, `/xem-truoc/tai-lieu.html` là đường dẫn minh họa: chỉ hoạt động nếu website có trang thật. `width`/`height` giúp dành không gian, nhưng không bảo đảm iframe tải được nội dung.

### 2.2. Same-origin policy không phải sandbox

Một **nguồn gốc** (*origin*) của URL thông thường được xác định bằng bộ ba **scheme, host và port**. Ví dụ:

| Trang | So với `https://hoc.example.test:443` | Lý do |
| --- | --- | --- |
| `https://hoc.example.test/bai-hoc` | Cùng origin | Cùng scheme, host và cổng hiệu dụng. |
| `http://hoc.example.test` | Khác origin | Khác scheme (`http` so với `https`). |
| `https://cdn.example.test` | Khác origin | Khác hostname dù có thể cùng tổ chức vận hành. |
| `https://hoc.example.test:8443` | Khác origin | Khác cổng. |

Các domain `example.test` chỉ phục vụ ví dụ, không phải trang dịch vụ thực.

**Same-origin policy (SOP)** giới hạn khả năng script đọc hoặc điều khiển một số dữ liệu/DOM của tài liệu khác origin. Nó **không tự tắt JavaScript** chạy trong iframe khác origin và không đồng nghĩa với việc iframe không thể gửi yêu cầu mạng, hiển thị biểu mẫu hoặc tác động đến người dùng.

**Sandbox** là một lớp hạn chế khác: có thể cấm script, form, pop-up, điều hướng cấp trên và một số hành vi dù iframe nằm **cùng origin** với trang cha. Ngược lại, iframe **không có sandbox** nhưng khác origin vẫn chịu SOP; hai cơ chế không nên dùng thay thế cho nhau.

### 2.3. Mô hình tin cậy để chọn quyền

Hãy tự trả lời trước khi viết thuộc tính:

1. **Ai kiểm soát nội dung?** Nhóm của bạn, một nhà cung cấp đáng tin cậy, hay người dùng không xác định?
2. **Nội dung cần làm gì?** Chỉ xem văn bản/ảnh, chạy script để tương tác, gửi biểu mẫu hay mở trang mới?
3. **Dữ liệu nào có thể lộ?** Token, cookie, URL chứa thông tin riêng, tên tài khoản, dữ liệu từ trang cha hoặc thông điệp liên trang?
4. **Nếu nội dung bị thay bằng mã độc thì sao?** Nó có thể yêu cầu quyền nhạy cảm, lừa người đọc, điều hướng, tải tệp hay gửi dữ liệu đi đâu?
5. **Có phương án đơn giản hơn không?** Render nội dung đã kiểm tra thành HTML thông thường, dùng ảnh tĩnh, liên kết tới trang riêng hoặc cung cấp bản đọc không cần iframe?

Nếu không có nhu cầu nhúng tương tác, **liên kết thông thường hoặc HTML tĩnh** đôi khi là lựa chọn dễ bảo trì và ít quyền hơn.

## 3. sandbox: từ mặc định hạn chế đến nới từng quyền

### 3.1. Ba cấu hình cần phân biệt

~~~html
<!-- (A) Không khai báo sandbox: không có hạn chế sandbox iframe -->
<iframe src="/noi-dung.html" title="Nội dung A"></iframe>

<!-- (B) sandbox không giá trị: áp dụng các hạn chế sandbox -->
<iframe src="/noi-dung.html" title="Nội dung B" sandbox></iframe>

<!-- (C) sandbox chuỗi rỗng: tương đương trường hợp (B) -->
<iframe src="/noi-dung.html" title="Nội dung C" sandbox=""></iframe>
~~~

Trường hợp (B) và (C) đều là **sandbox áp dụng đầy đủ các hạn chế mặc định**. Trong cấu hình đó, script thông thường không được thực thi, biểu mẫu không được gửi, cửa sổ bật lên bị hạn chế, iframe không được tự do điều hướng trang cha và tài liệu con được đặt trong **nguồn gốc opaque** trừ khi có nới quyền tương ứng.

**Không khai báo `sandbox`** ở trường hợp (A) không có nghĩa “mọi thứ đều tự do”: SOP, chính sách CSP, Permissions Policy, các điều kiện về user activation và quyền của trình duyệt vẫn có thể giới hạn hành vi. Nhưng **các hạn chế sandbox đặc thù không được áp dụng**.

### 3.2. Token là sự nới hạn chế, không phải tính năng tự bật

~~~html
<iframe
  src="/bai-tuong-tac.html"
  title="Bài thực hành tương tác"
  sandbox="allow-scripts"
  width="640"
  height="360"
></iframe>
~~~

`sandbox="allow-scripts"` cho phép script thực thi trong phạm vi điều kiện khác cho phép, nhưng **không tự cấp cùng origin**, không cho phép gửi biểu mẫu nếu không có `allow-forms`, không mở pop-up nếu thiếu `allow-popups` và không tự cấp camera hay vị trí.

Mỗi token `allow-*` chỉ **gỡ một loại hạn chế sandbox tương ứng**. Đó không phải quyền tuyệt đối; một chính sách khác vẫn có thể cấm hành vi. Đừng xem các token là “bật tất cả tính năng sẽ chạy ngay”.

### 3.3. Bảng token sandbox và quyết định sử dụng

| Token của `sandbox` | Nới hạn chế gì? | Khi nào nên cân nhắc? |
| --- | --- | --- |
| *(Không có token: `sandbox=""`)* | Không nới hạn chế mặc định. | Bản xem trước tĩnh hoặc nội dung chỉ đọc, không cần script/form/popup. |
| `allow-scripts` | Cho phép thực thi script trong iframe. | Widget có mã tương tác đã được đánh giá cần JS. |
| `allow-same-origin` | Gỡ hạn chế *forced opaque origin*, để tài liệu giữ cách xác định origin thông thường. | Chỉ khi thực sự cần hành vi phụ thuộc origin và đã đánh giá nguy cơ. |
| `allow-forms` | Cho phép gửi biểu mẫu từ iframe. | Form nhúng có mục đích và đích gửi rõ ràng. |
| `allow-popups` | Cho phép mở browsing context mới, tùy các điều kiện còn lại. | Luồng mở tài liệu/hỗ trợ trong cửa sổ hoặc tab mới. |
| `allow-popups-to-escape-sandbox` | Cho phép các trang mới được mở không kế thừa một số hạn chế sandbox từ iframe gốc. | Chỉ khi luồng thật sự cần và đích mở được kiểm soát; thường tăng rủi ro. |
| `allow-modals` | Nới hạn chế với các hộp thoại như `alert`, `confirm`, `prompt` và hành vi liên quan. | Rất hiếm khi cần; tránh lạm dụng hộp thoại chặn. |
| `allow-downloads` | Nới hạn chế tải xuống qua điều hướng/hành động tương ứng. | Khi chức năng tải tệp là yêu cầu thực; vẫn cần các quy tắc trình duyệt khác. |
| `allow-top-navigation` | Nới hạn chế điều hướng ngữ cảnh duyệt cấp trên. | Thường **không nên cấp** cho nội dung khác mức tin cậy. |
| `allow-top-navigation-by-user-activation` | Nới hạn chế điều hướng cấp trên khi có kích hoạt phù hợp từ người dùng. | Một số luồng cần người dùng chủ động rời trang; vẫn phải đánh giá nguy cơ. |
| `allow-top-navigation-to-custom-protocols` | Nới hạn chế liên quan việc điều hướng top đến giao thức tùy biến. | Trường hợp tích hợp đặc biệt; không bật mặc định. |
| `allow-pointer-lock` | Nới hạn chế sử dụng Pointer Lock API. | Trò chơi/ứng dụng tương tác yêu cầu khóa con trỏ. |
| `allow-orientation-lock` | Nới hạn chế khóa hướng màn hình. | Ứng dụng chuyên biệt có lý do rõ ràng. |
| `allow-presentation` | Nới hạn chế Presentation API. | Luồng trình chiếu phù hợp, không phải quyền fullscreen thông thường. |
| `allow-storage-access-by-user-activation` | Nới hạn chế để một số cơ chế xin quyền truy cập lưu trữ được sử dụng khi có kích hoạt người dùng. | Tích hợp cần lưu trữ và được kiểm soát cẩn thận; không bảo đảm trình duyệt sẽ cấp quyền. |

Tên token và mức hỗ trợ có thể khác nhau theo trình duyệt, phiên bản, nền tảng. Không nên sao chép toàn bộ bảng vào một thuộc tính `sandbox` “để chắc chắn mọi tính năng hoạt động”. Hãy **khởi đầu từ rỗng rồi thêm từng token dựa trên bằng chứng thử nghiệm**.

### 3.4. Minh họa chọn quyền theo mục tiêu

~~~html
<!-- Chỉ xem nội dung tĩnh -->
<iframe
  src="/preview/thong-bao.html"
  title="Xem trước thông báo"
  sandbox=""
></iframe>

<!-- Widget có JavaScript nhưng không cần form, popup hay origin thông thường -->
<iframe
  src="https://widgets.example.test/bo-dem"
  title="Bộ đếm tương tác"
  sandbox="allow-scripts"
></iframe>

<!-- Form nhúng cần gửi dữ liệu: vẫn không cho script/popup/top navigation -->
<iframe
  src="https://forms.example.test/dang-ky"
  title="Biểu mẫu đăng ký nhúng"
  sandbox="allow-forms"
></iframe>
~~~

Các URL đều là **địa chỉ minh họa**, không phải ví dụ mạng có thể chạy ngay. Form chỉ gửi thành công nếu endpoint thực sự tồn tại và các chính sách khác cho phép; một số dịch vụ biểu mẫu còn yêu cầu script hoặc origin ổn định. Nếu nhà cung cấp yêu cầu nhiều quyền, cần hiểu nhu cầu và mức tin cậy trước khi nới tiếp, không giả định rằng thêm `allow-forms` là đủ cho mọi dịch vụ.

## 4. Cảnh báo trọng yếu: allow-scripts và allow-same-origin

### 4.1. Vì sao kết hợp này đặc biệt nguy hiểm cho nội dung cùng origin?

~~~html
<!-- Không nên dùng cho nội dung không tin cậy cùng origin với trang cha -->
<iframe
  src="/noi-dung-nguoi-dung.html"
  title="Nội dung người dùng"
  sandbox="allow-scripts allow-same-origin"
></iframe>
~~~

Trong trường hợp `src` là tài liệu **cùng origin** với trang cha:

- `allow-scripts` cho phép script trong iframe hoạt động.
- `allow-same-origin` bỏ cách ly bằng opaque origin, trả lại origin thông thường của tài liệu.
- Script cùng origin có thể có khả năng truy cập DOM của trang cha và tương tác với phần tử iframe, bao gồm **tháo thuộc tính sandbox rồi điều hướng/tải lại iframe**, khiến sandbox không còn là ranh giới đáng tin cậy cho nội dung đó.

Vì thế, **không kết hợp `allow-scripts` và `allow-same-origin` đối với nội dung không tin cậy cùng origin với trang nhúng**. Đây là một trong những lỗi cấu hình nổi bật nhất của iframe sandbox.

Không nên chỉ thay `/noi-dung-nguoi-dung.html` thành một đường dẫn khác dưới cùng hostname rồi nghĩ đã cách ly nguồn gốc. **Thư mục URL không tạo origin riêng.**

### 4.2. Khi nội dung iframe khác origin thì sao?

Một iframe ở `https://widgets.example.test` được nhúng bởi `https://app.example.test` là **khác origin**. Khi có `allow-scripts allow-same-origin`, script của iframe giữ origin riêng của nó, **không tự trở thành cùng origin với trang cha**. SOP tiếp tục giới hạn truy cập DOM qua ranh giới hai origin.

Tuy vậy, cấu hình này **vẫn trao nhiều quyền hơn** sandbox mặc định: widget có thể sử dụng các khả năng gắn với origin của nó tùy chính sách và trình duyệt. Nếu widget bị xâm nhập, nội dung đó có thể khai thác những quyền bạn đã nới. Đừng dùng cặp token này nếu chỉ cần hiển thị văn bản tĩnh hoặc chạy script mà không cần origin thông thường.

Với nội dung có nguy cơ cao, nên cân nhắc **tách sang origin chuyên biệt** không chia sẻ cookie xác thực và không có quyền truy cập nội bộ không cần thiết; trong một số kiến trúc, tách cả *site* giúp giảm rủi ro do cookie dùng chung theo domain. Một subdomain khác **không tự bảo đảm** đã cách ly mọi cookie hoặc chính sách hệ thống.

### 4.3. So sánh ba cách nhúng một widget có script

| Cấu hình | Hệ quả chính | Nhận xét |
| --- | --- | --- |
| `sandbox=""` | Script bị hạn chế; origin bị cách ly. | Mặc định an toàn hơn cho nội dung chỉ đọc. |
| `sandbox="allow-scripts"` | Script được phép chạy; tài liệu vẫn thường ở origin opaque do sandbox. | Có thể làm hỏng tính năng cần cookie, storage hay truy cập origin bình thường. |
| `sandbox="allow-scripts allow-same-origin"` | Script chạy và origin thông thường được giữ. | Nguy hiểm khi cùng origin với trang cha; chỉ cân nhắc khi khác origin thật sự và có nhu cầu xác minh được. |

**Nguyên tắc:** Nếu widget không hoạt động vì bị sandbox chặn, đó là **tín hiệu cần phân tích quyền**, không phải lời mời xóa toàn bộ thuộc tính sandbox.

## 5. sandbox không thay thế các cơ chế bảo mật khác

### 5.1. Thuộc tính allow và Permissions Policy

`iframe allow="..."` liên quan đến **Permissions Policy**, ví dụ các tính năng camera, microphone, vị trí hoặc fullscreen. Đây **không phải** danh sách token sandbox.

~~~html
<iframe
  src="https://media.example.test/khung-xem"
  title="Khung nội dung đa phương tiện"
  sandbox="allow-scripts"
  allow="fullscreen"
  width="640"
  height="360"
></iframe>
~~~

Ví dụ này chỉ mô tả cách phân biệt thuộc tính:

- `sandbox="allow-scripts"` nới hạn chế sandbox liên quan script.
- `allow="fullscreen"` khai báo việc cho phép/ủy quyền theo Permissions Policy đối với tính năng fullscreen trong phạm vi được áp dụng.
- Việc tính năng thực sự hoạt động còn phụ thuộc **chính sách trang cha, chính sách tài liệu con, trạng thái trình duyệt, quyền của người dùng** và những ràng buộc khác; không phải cứ có `allow` là chắc chắn fullscreen được bật.

Không viết `sandbox="allow-camera"` với kỳ vọng cấp camera: đó không phải token sandbox hợp lệ. Ngược lại, không viết `allow="allow-scripts"` rồi nghĩ script đã được gỡ hạn chế sandbox.

Ví dụ rõ hơn với tính năng nhạy cảm:

~~~html
<!-- Chỉ dùng khi ứng dụng gọi video thật sự cần hai tính năng này -->
<iframe
  src="https://call.example.test/phong-hop"
  title="Phòng họp video"
  sandbox="allow-scripts"
  allow="camera; microphone"
></iframe>
~~~

Đây là **mẫu phân quyền mang tính khái niệm**, không phải cam kết một dịch vụ gọi video sẽ hoạt động với đúng các thuộc tính trên. Dịch vụ có thể cần origin bình thường, quyền khác, tương tác người dùng và sự chấp thuận của trình duyệt. Với nội dung không cần ghi hình, **không cấp camera hoặc microphone**.

### 5.2. Content Security Policy của trang cha và trang nhúng

CSP là chính sách trình duyệt thường được gửi bằng HTTP header. Hai chỉ thị thường gặp:

- **`frame-src`**: trong CSP của **trang cha**, kiểm soát những nguồn iframe mà trang có thể tải.
- **`frame-ancestors`**: trong CSP của **tài liệu muốn được nhúng**, kiểm soát những nguồn trang cha nào được phép nhúng nó.

Ví dụ minh họa **cú pháp header HTTP**, không phải mã viết trực tiếp trong thân HTML:

~~~http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://widgets.example.test
~~~

~~~http
Content-Security-Policy: frame-ancestors 'self' https://app.example.test
~~~

Đây là hai phản hồi **khác nhau cho những trang có vai trò khác nhau**. `frame-ancestors` cần được thiết lập qua **HTTP response header**, không thể thay bằng thẻ `meta http-equiv="Content-Security-Policy"` rồi mong có cùng tác dụng. Một website bên ngoài từ chối được nhúng qua `frame-ancestors` hoặc `X-Frame-Options` thì bạn **không thể hợp lệ hóa việc nhúng chỉ bằng cách thêm `sandbox`**.

CSP còn có chỉ thị `sandbox` áp dụng cho tài liệu theo chính sách phản hồi. Không nhầm **CSP sandbox** với thuộc tính `sandbox` đặt trên iframe; các hạn chế có thể cộng hưởng, và việc nới quyền ở một chỗ không tự vô hiệu hóa chính sách chặt hơn ở nơi khác.

### 5.3. Same-origin, CSP, sandbox và allow: sơ đồ tư duy

~~~text
Trang cha
  |
  +-- CSP frame-src: có cho tải iframe từ nguồn này?
  |
  +-- <iframe src=... sandbox=... allow=...>
        |
        +-- sandbox: hạn chế script, form, popup, navigation, origin...
        |
        +-- Permissions Policy / allow: tính năng nền tảng nào được ủy quyền?
        |
        +-- Same-origin policy: script ở hai origin được đọc DOM của nhau không?
        |
        +-- CSP/headers của tài liệu con: script, embedding và tài nguyên có được phép?
        |
        +-- Quyền và điều kiện của trình duyệt: user activation, permission prompt...
~~~

Không có một thuộc tính duy nhất bao phủ toàn bộ các tầng. Muốn xác định lý do một iframe không hoạt động, cần xem **nguồn tài nguyên**, **Console**, **Network**, **policy**, **token sandbox** và nhu cầu nghiệp vụ.

### 5.4. referrerpolicy và nguy cơ lộ URL

~~~html
<iframe
  src="https://reports.example.test/bao-cao"
  title="Báo cáo tổng hợp"
  sandbox=""
  referrerpolicy="no-referrer"
></iframe>
~~~

`referrerpolicy="no-referrer"` yêu cầu trình duyệt không gửi thông tin referrer với yêu cầu tải iframe theo chính sách đó; nó **không** mã hóa URL, không làm đối tác đáng tin cậy hơn và không chặn mọi loại gửi dữ liệu về sau. Tránh nhúng token bí mật hoặc dữ liệu cá nhân trong URL `src` ngay từ đầu. Tùy nhu cầu, có thể dùng chính sách ít nghiêm ngặt hơn, nhưng nên quyết định rõ ràng.

## 6. Các hành vi đặc biệt: form, popup, điều hướng và tải tệp

### 6.1. Form trong iframe

~~~html
<iframe
  src="/bieu-mau/khao-sat.html"
  title="Khảo sát nhúng"
  sandbox="allow-forms"
></iframe>
~~~

Token `allow-forms` gỡ hạn chế sandbox đối với **gửi biểu mẫu**. Nó không tự làm cho endpoint xử lý form tồn tại và không tự cấp quyền đọc/cookie của origin nếu thiếu điều kiện khác.

Nếu form thật sự cần JavaScript, có thể phải thêm `allow-scripts`. Tuy nhiên, mỗi quyền bổ sung đều cần một lý do và phép thử; không cho `allow-same-origin` chỉ vì “form không gửi được” khi chưa xác định lỗi đến từ form submission, origin, API hay CSP.

### 6.2. Popup và cửa sổ mới

~~~html
<iframe
  src="https://support.example.test/widget"
  title="Hỗ trợ trực tuyến"
  sandbox="allow-scripts allow-popups"
></iframe>
~~~

`allow-popups` cho phép mở browsing context mới theo các điều kiện trình duyệt khác; nhưng cửa sổ mới có thể **kế thừa một số hạn chế sandbox**. Token `allow-popups-to-escape-sandbox` nới hạn chế kế thừa này, nghĩa là trang đích có thể hoạt động với ít hạn chế hơn.

Không thêm `allow-popups-to-escape-sandbox` chỉ để sửa mọi lỗi của trang đăng nhập hoặc trang đối tác. Việc mở một trang mới với quyền rộng hơn là quyết định có tác động bảo mật, cần đánh giá đích, nguồn nội dung và hành vi dự kiến. Dù dùng `target="_blank"`, nội dung nhúng vẫn cần quản lý đúng các ranh giới điều hướng.

### 6.3. Điều hướng trang cha

Một iframe sandbox mặc định không được tự do điều hướng **top-level browsing context**. Với nội dung chỉ đọc hoặc quảng cáo, đó thường là hạn chế nên giữ lại.

Nếu chức năng thực sự cần người dùng chủ động chuyển sang trang khác, `allow-top-navigation-by-user-activation` có phạm vi hẹp hơn `allow-top-navigation`. Nhưng **không nên cấp nếu iframe có thể thực hiện cùng mục tiêu bằng cách hiển thị một liên kết để người dùng tự chọn trong trang cha**.

### 6.4. Tải xuống

`allow-downloads` có thể nới hạn chế sandbox với thao tác tải xuống, nhưng vẫn chịu các biện pháp bảo vệ tải tệp của trình duyệt, chính sách trang và hành vi người dùng. Nếu tài liệu cần tải có địa chỉ rõ, cân nhắc đặt **liên kết tải tệp ở trang cha** để iframe không phải tự nhận quyền tải xuống.

## 7. postMessage: giao tiếp qua ranh giới nguồn gốc

### 7.1. Vì sao không đọc DOM của iframe khác origin?

~~~js
const khung = document.getElementById("khung-doi-tac");

// Khi iframe khác origin, thao tác kiểu này thường bị SOP chặn:
const noiDung = khung.contentWindow.document.body.textContent;
~~~

`contentWindow` có thể được truy cập như một tham chiếu cửa sổ, nhưng **đọc DOM bên trong** của tài liệu khác origin thông thường bị SOP hạn chế. Không thêm `allow-same-origin` với suy nghĩ rằng nó làm hai origin khác nhau trở thành một; token đó không thay đổi hostname của widget thành hostname của trang cha.

Khi hai tài liệu thực sự cần trao đổi dữ liệu, dùng **`window.postMessage`** với giao thức thông điệp đã thiết kế, kiểm tra phía gửi lẫn phía nhận.

### 7.2. Mẫu kiểm tra thông điệp an toàn hơn

Ví dụ sau giả định trang cha ở `https://app.example.test`, iframe là dịch vụ hợp tác trên **origin khác** `https://widgets.example.test`, đã được đánh giá cần script và origin riêng. Đây là mẫu minh họa, không phải đường dẫn có dịch vụ thực.

~~~html
<iframe
  id="khung-doi-tac"
  src="https://widgets.example.test/tong-quan"
  title="Bảng tổng quan do đối tác cung cấp"
  sandbox="allow-scripts allow-same-origin"
  width="640"
  height="360"
></iframe>
~~~

~~~js
const frame = document.getElementById("khung-doi-tac");
const originDoiTac = "https://widgets.example.test";

window.addEventListener("message", (event) => {
  // Xác thực nguồn phát và đúng cửa sổ iframe được mong đợi.
  if (event.origin !== originDoiTac) return;
  if (event.source !== frame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object") return;
  if (data.type !== "widget:resize") return;

  // Kiểm tra dữ liệu, không sử dụng trực tiếp mọi giá trị nhận được.
  const chieuCao = data.height;
  if (!Number.isFinite(chieuCao)) return;
  if (chieuCao < 180 || chieuCao > 900) return;

  frame.style.height = Math.round(chieuCao) + "px";
});
~~~

Mẫu này chỉ chấp nhận thông điệp đến từ **đúng origin và đúng cửa sổ iframe**, có kiểu `widget:resize` và chiều cao số trong giới hạn hợp lý. Nó **không** dùng `innerHTML` với dữ liệu gửi từ bên ngoài, và không nhận lệnh chuyển hướng, nạp script hay gửi dữ liệu nhạy cảm theo yêu cầu tùy ý của widget.

Một số điểm quan trọng:

- `event.origin` phản ánh origin của bên gửi khi thông điệp được gửi; `event.source` giúp ràng buộc với cửa sổ đã mong đợi.
- Không dùng kiểm tra chuỗi lỏng lẻo như `event.origin.includes("example.test")`, vì có thể nhận nhầm domain có tên tương tự.
- Cần **kiểm tra cấu trúc và giá trị thông điệp**, không chỉ dựa vào origin. Ngay cả bên gửi đúng origin cũng có thể bị lỗi hoặc bị xâm nhập.
- Khi **gửi** dữ liệu nhạy cảm tới iframe có origin thông thường đã biết, hãy dùng `postMessage(message, "https://widgets.example.test")` với **`targetOrigin` cụ thể** thay vì `"*"`.
- Nếu iframe bị sandbox vào **opaque origin**, phía nhận có thể quan sát `event.origin` là chuỗi `"null"`. **Không coi `"null"` là danh tính đáng tin cậy** và không dùng nó như phương thức xác thực. Trong một số tình huống gửi đến opaque-origin iframe buộc phải dùng `targetOrigin="*"`; khi đó không gửi thông tin bí mật và dùng cơ chế ràng buộc/kiểm tra bổ sung theo mô hình đe dọa.

Ví dụ này dùng `allow-scripts allow-same-origin` **chỉ vì giả định widget được lưu trên origin tách biệt**, cần script và origin thông thường. **Không sao chép cấu hình đó cho `srcdoc` hoặc tài liệu không tin cậy cùng origin với trang cha.**

### 7.3. Sandbox không tự ngăn mọi trao đổi qua mạng

Hạn chế truy cập DOM bởi SOP hoặc opaque origin không có nghĩa tài liệu iframe **không thể tải ảnh, yêu cầu tài nguyên hoặc gửi dữ liệu ra mạng** trong mọi điều kiện. Sandbox có những hạn chế cụ thể, không phải tường lửa chặn mọi yêu cầu. Đặc biệt, HTML do người dùng gửi có thể chứa ảnh từ máy chủ theo dõi, liên kết hoặc tài nguyên bên ngoài ngay cả khi script bị tắt.

Với nội dung do người dùng cung cấp, nên cân nhắc thêm **lọc/sanitization**, chính sách tài nguyên của tài liệu con, giới hạn nơi được phép tải tài nguyên và cách ly origin. Sandbox chỉ là **một lớp phòng vệ**.

## 8. Nội dung nhúng vẫn cần dễ tiếp cận và có đường dự phòng

### 8.1. title mô tả đúng mục đích iframe

~~~html
<iframe
  src="/bao-cao/tong-quan.html"
  title="Biểu đồ số người tham dự theo tháng"
  sandbox=""
  width="720"
  height="420"
></iframe>
~~~

`title` giúp công nghệ hỗ trợ nhận biết nội dung của iframe và phân biệt giữa nhiều iframe trên cùng trang. Tránh nhãn chung chung như “iframe 1”, “khung”, “click here”. Nếu bạn kiểm soát tài liệu bên trong iframe, hãy bảo đảm **chính tài liệu con** cũng có tiêu đề, heading, văn bản thay thế ảnh và điều khiển có nhãn phù hợp.

`width`/`height` giúp dự trữ không gian nhưng không bảo đảm giao diện con thích ứng. Hãy kiểm thử trên màn hình hẹp, phóng to, điều hướng bằng bàn phím và trường hợp iframe có thanh cuộn.

### 8.2. loading và trạng thái chờ

~~~html
<iframe
  src="https://reports.example.test/tom-tat"
  title="Bản xem báo cáo"
  sandbox=""
  loading="lazy"
  width="640"
  height="360"
></iframe>
~~~

`loading="lazy"` gợi ý trì hoãn tải iframe khi phù hợp; **chưa có yêu cầu tải ngay** không nhất thiết là URL lỗi. Đừng áp dụng máy móc cho nội dung thiết yếu ở đầu trang. Với nội dung có thể tải lâu, hãy đưa tóm tắt hoặc trạng thái dễ hiểu **trong HTML của trang cha**, thay vì để một ô trống vô thời hạn.

Không dùng sự kiện `load` của iframe để khẳng định rằng nội dung nhúng chắc chắn thành công: cách trình duyệt báo hoàn tất tải của iframe không cung cấp một tín hiệu HTTP-success đáng tin cậy cho mọi trường hợp. Nếu bạn cần trạng thái chính xác, thiết kế giao thức xác nhận từ nội dung do mình kiểm soát hoặc cung cấp phương án truy cập độc lập.

### 8.3. Nội dung dự phòng nên nằm cạnh iframe

~~~html
<section aria-labelledby="tieu-de-tai-lieu">
  <h2 id="tieu-de-tai-lieu">Tài liệu tham khảo</h2>
  <p>
    Bản xem trước chỉ có mục đích hỗ trợ.
    <a href="/tai-lieu/ban-html">Đọc bản HTML đầy đủ</a>.
  </p>

  <iframe
    src="/tai-lieu/ban-xem-truoc"
    title="Xem trước tài liệu tham khảo"
    sandbox=""
    width="640"
    height="360"
  ></iframe>
</section>
~~~

Cả hai URL là minh họa và cần được triển khai thật trên website. Liên kết **ngoài iframe** vẫn có thể dùng nếu nội dung iframe tải chậm hoặc bị chặn, miễn trang đích không phụ thuộc chính iframe lỗi.

**Không trông chờ văn bản đặt giữa `<iframe>... </iframe>` sẽ xuất hiện mỗi khi iframe trả 404/403 hoặc bị chặn CSP.** Nội dung fallback trong cú pháp iframe không phải một bộ phát hiện lỗi HTTP hiện đại có thể tin cậy. Hãy cung cấp đoạn văn/liên kết rõ ràng **ở bên ngoài** iframe.

### 8.4. Không cấp quyền chỉ để sửa vấn đề bố cục

Nếu iframe hiển thị vùng cuộn không đẹp hoặc nội dung bị cắt, đừng lập tức thêm `allow-scripts allow-same-origin`. Hãy sửa kích thước, responsive layout hoặc chọn cách tích hợp khác. Cấp quyền rộng hơn chỉ để cải thiện CSS là đánh đổi không tương xứng.

## 9. Ví dụ hoàn chỉnh: trang HTML tự chứa nhúng nội dung tĩnh với sandbox chặt

Mẫu dưới đây là **một tệp `index.html` độc lập**. Nội dung chính (lịch hoạt động, hướng dẫn, liên kết nội bộ) nằm trong trang cha. `iframe` chỉ chứa **bản tóm tắt minh họa** thông qua `srcdoc` và dùng `sandbox=""`: không cấp script, form, popup, top-navigation hay quyền same-origin. Trang không cần ảnh, JavaScript hay tài nguyên ngoài.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Trang minh họa sandbox iframe và quyền tối thiểu."
    >
    <title>Thư viện - Nội dung nhúng an toàn</title>
    <style>
      body {
        max-width: 58rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }

      iframe {
        display: block;
        max-width: 100%;
        border: 2px solid currentColor;
      }

      a:focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung">Đến nội dung chính</a>

    <header>
      <p><strong>Thư viện học tập</strong></p>
      <nav aria-label="Điều hướng trang">
        <ul>
          <li><a href="#lich">Lịch hoạt động</a></li>
          <li><a href="#ban-nhung">Bản tóm tắt nhúng</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Hoạt động của thư viện</h1>

      <section id="lich" aria-labelledby="tieu-de-lich">
        <h2 id="tieu-de-lich">Lịch chính thức trên trang</h2>
        <ul>
          <li>Thứ Bảy, 9 giờ: Đọc sách nhóm.</li>
          <li>Chủ nhật, 14 giờ: Trao đổi sách.</li>
        </ul>
        <p>Đăng ký trực tiếp tại quầy hướng dẫn.</p>
      </section>

      <section id="ban-nhung" aria-labelledby="tieu-de-nhung">
        <h2 id="tieu-de-nhung">Bản tóm tắt nhúng</h2>
        <p>
          Khung bên dưới chỉ minh họa giao diện nhúng.
          Nếu không xem được, lịch đầy đủ đã nằm ở mục
          <a href="#lich">Lịch hoạt động</a> phía trên.
        </p>

        <iframe
          title="Tóm tắt hoạt động trong khung cách ly"
          sandbox=""
          width="520"
          height="220"
          srcdoc="<html lang='vi'><head><meta charset='utf-8'><title>Tóm tắt hoạt động</title></head><body><h2>Tóm tắt</h2><p>Thứ Bảy: đọc sách nhóm.</p><p>Chủ nhật: trao đổi sách.</p><p>Không cần thao tác trong khung.</p></body></html>"
        ></iframe>
      </section>

      <section aria-labelledby="tieu-de-luu-y">
        <h2 id="tieu-de-luu-y">Nguyên tắc an toàn</h2>
        <p>
          Khung nhúng không cần chạy JavaScript.
          Vì vậy trang không cấp token allow-scripts.
        </p>
      </section>
    </main>

    <footer>
      <p>Dữ liệu là minh họa cho bài học HTML.</p>
    </footer>
  </body>
</html>
~~~

### 9.1. Vì sao ví dụ này có ranh giới hợp lý?

1. **`srcdoc`** đưa một tài liệu HTML nhỏ vào iframe; không cần URL ngoài.
2. **`sandbox=""`** yêu cầu hạn chế mặc định; vì nội dung tĩnh nên không có lý do cấp `allow-scripts` hay `allow-forms`.
3. **Không dùng `allow-same-origin`**: tài liệu `srcdoc` thông thường có quan hệ nguồn gốc với trang cha, nên việc giữ sandbox opaque origin giúp tạo thêm ranh giới.
4. **`title`** mô tả mục đích khung cho người dùng công nghệ hỗ trợ.
5. **Nội dung cốt lõi đã nằm ở trang cha**, nên iframe không tải cũng không làm mất lịch và cách đăng ký.
6. Các liên kết `#lich` và `#ban-nhung` có mục tiêu thật trên cùng trang.
7. CSS chỉ bố trí khung; không quyết định nội dung nào là thiết yếu.

**Lưu ý:** `srcdoc` trong ví dụ là HTML do tác giả trang viết và kiểm soát. Nếu chèn trực tiếp nội dung người dùng không tin cậy vào chuỗi `srcdoc`, còn cần xử lý đầu vào, escaping/sanitization và giới hạn tài nguyên thích hợp. Sandbox không biến dữ liệu chưa tin cậy thành nội dung an toàn tuyệt đối.

### 9.2. Kiểm thử bằng trình duyệt

1. Lưu tệp thành `index.html` với UTF-8, mở bằng trình duyệt.
2. Quan sát lịch ở trang cha và bản tóm tắt trong iframe. Nếu iframe không hiển thị, trang cha vẫn cho biết đủ hai hoạt động.
3. Mở **Elements**; tìm `iframe[sandbox]` và xác nhận chuỗi sandbox rỗng. Mở tài liệu con để xem `h2`, `p` và title riêng.
4. Dùng Tab/Enter để truy cập các liên kết trên trang cha. Kiểm tra tên iframe khi dùng công cụ trợ năng nếu có.
5. Thử tắt JavaScript và tải lại. Trang và bản tóm tắt tĩnh vẫn không cần script.
6. Tắt CSS và kiểm tra thứ tự đọc, nội dung chính và liên kết dự phòng.
7. Trong một bản thử riêng, thêm một biểu mẫu vào nội dung `srcdoc`; quan sát việc gửi form bị hạn chế khi không có `allow-forms`. **Không dùng tài khoản hay dữ liệu nhạy cảm thật** để thử.
8. Trong bản thử khác, thêm script đơn giản vào `srcdoc`, quan sát script không thực thi khi thiếu `allow-scripts`. Đừng thêm `allow-same-origin` chỉ để thử chạy script.
9. Trở lại mã gốc `sandbox=""` sau thử nghiệm để giữ nguyên phạm vi quyền tối thiểu.

## 10. Tình huống triển khai thực tế và cách quyết định

### 10.1. Trường hợp A — Bản xem trước HTML do người dùng gửi

**Nhu cầu:** hiển thị bản xem trước gồm tiêu đề, đoạn văn, danh sách; không cần script hoặc gửi form.

**Quyết định:** dùng iframe sandbox chặt, loại bỏ script/điều khiển không cần thiết khỏi nội dung, hạn chế tài nguyên ngoài và đặt bản xem trước trên origin cách ly nếu phù hợp. Dù sandbox cấm script, không bỏ qua bước xử lý nội dung do người dùng cung cấp: URL tài nguyên, nội dung lừa đảo và liên kết có thể còn rủi ro.

~~~html
<iframe
  title="Bản xem trước nội dung do người dùng cung cấp"
  src="/preview/noi-dung"
  sandbox=""
  width="640"
  height="380"
></iframe>
~~~

`/preview/noi-dung` là endpoint giả định. Nếu trang đó cùng origin với ứng dụng và nội dung đến từ người dùng, cần đánh giá phương án phân phối trên origin riêng để tăng khả năng cách ly, không chỉ dựa vào đường dẫn `/preview/...`.

### 10.2. Trường hợp B — Biểu đồ đối tác tương tác

**Nhu cầu:** biểu đồ cần JavaScript nhưng không gửi biểu mẫu, mở popup hay điều hướng trang cha.

**Quyết định ban đầu:** thử `sandbox="allow-scripts"`; xác minh đối tác có thể vận hành với opaque origin không. Nếu không, thảo luận yêu cầu origin/cookie và lựa chọn nền tảng trước khi cấp `allow-same-origin`. Chỉ cân nhắc quyền rộng hơn khi widget nằm trên origin thật sự tách biệt và đã được đánh giá.

### 10.3. Trường hợp C — Đăng ký qua dịch vụ ngoài

**Nhu cầu:** iframe chứa form, có thể cần gửi dữ liệu và chuyển sang trang xác nhận.

**Quyết định:** đánh giá `allow-forms` trước, sau đó cân nhắc xem thật sự cần script, điều hướng trong iframe hay mở trang mới. Nếu dịch vụ yêu cầu quá nhiều quyền hoặc không cho nhúng, cung cấp **liên kết tới trang đăng ký độc lập** có nhãn rõ ràng là phương án hợp lý hơn. Không dùng iframe để vượt `frame-ancestors` của nhà cung cấp.

### 10.4. Trường hợp D — Trang hướng dẫn có video

**Nhu cầu:** hiển thị video; một số trình phát bên ngoài cần JavaScript, media và khả năng fullscreen.

**Quyết định:** dùng cấu hình được nhà cung cấp hỗ trợ nhưng kiểm tra từng quyền `sandbox`/`allow`; **không cấp camera hoặc microphone** nếu người dùng chỉ xem video. Đặt tiêu đề iframe, văn bản tóm tắt và liên kết xem trên trang gốc ngoài iframe. Với video là nội dung cốt lõi, cung cấp phụ đề hoặc bản chép lời phù hợp.

### Ma trận quyết định rút gọn

| Loại nội dung | Bắt đầu từ đâu? | Điều nên tránh |
| --- | --- | --- |
| Bản xem trước tĩnh | `sandbox=""` | Cấp `allow-scripts` không cần thiết. |
| Công cụ JS nhẹ | `sandbox="allow-scripts"` | Cấp origin và popup theo thói quen. |
| Form nhúng | `sandbox="allow-forms"`, thêm quyền khi được chứng minh cần | Cho top-navigation vô điều kiện. |
| Widget thứ ba cần origin thông thường | Origin riêng; xét `allow-scripts allow-same-origin` sau đánh giá | Đặt nội dung không tin cậy cùng origin với trang cha. |
| Video | Quyền media/fullscreen tối thiểu theo tính năng | Cấp camera/microphone cho trình phát chỉ xem. |
| Nội dung không được phép nhúng | Liên kết tới URL hợp lệ, nội dung tóm tắt ngoài iframe | Cố vượt CSP/X-Frame-Options của bên cung cấp. |

## 11. Những lỗi thường gặp

| Cách làm sai | Vấn đề | Cách khắc phục |
| --- | --- | --- |
| Bỏ `sandbox` vì iframe khác origin. | SOP không cấm mọi script, form hay popup của iframe. | Đánh giá sandbox độc lập với SOP. |
| Dùng `sandbox="allow-scripts allow-same-origin"` cho HTML không tin cậy cùng origin. | Có thể làm mất ranh giới sandbox khi script tiếp cận trang cha/iframe. | Tách origin thật sự và chỉ cấp quyền cần thiết; không dùng cặp token này cho nội dung cùng origin không tin cậy. |
| Sao chép tất cả `allow-*` để “chắc chạy”. | Mở nhiều khả năng ngoài nhu cầu. | Thêm từng token sau khi xác định tính năng và kiểm thử. |
| Nghĩ `allow-same-origin` biến mọi iframe thành cùng origin với trang cha. | Token chỉ bỏ forced opaque origin, không đổi URL/origin thực. | Hiểu nguyên tắc scheme–host–port. |
| Dùng `allow="allow-scripts"`. | Nhầm Permissions Policy với sandbox. | Dùng `sandbox="allow-scripts"` khi cần nới hạn chế script. |
| Dùng `sandbox="allow-camera"`. | Không phải token sandbox phù hợp. | Kiểm tra Permissions Policy và `allow="camera"` khi có nhu cầu thật. |
| Coi `allow-forms` là xác nhận form luôn gửi thành công. | Server, CSP, origin và mạng còn có thể chặn. | Kiểm tra endpoint và policy; có liên kết phương án khác. |
| Cấp `allow-top-navigation` cho nội dung quảng cáo. | Nội dung nhúng có thể cố điều hướng người dùng khỏi trang cha. | Giữ hạn chế điều hướng; chỉ nới theo nhu cầu có xác minh. |
| Cấp `allow-popups-to-escape-sandbox` để tiện đăng nhập. | Popup có thể thoát hạn chế sandbox kế thừa. | Đánh giá luồng, đích, nguồn tin cậy; ưu tiên trang ngoài độc lập. |
| Bỏ qua `title` hoặc đặt `title="iframe"`. | Người dùng công nghệ hỗ trợ không biết mục đích khung. | Đặt tên đúng nội dung/chức năng của từng iframe. |
| Đặt nội dung quan trọng chỉ trong iframe bên ngoài. | Mất nội dung nếu bị chặn hoặc tải chậm. | Viết tóm tắt/đường dự phòng trong trang cha. |
| Tin rằng fallback giữa hai thẻ iframe sẽ hiện khi 404. | Không phải cơ chế phát hiện lỗi HTTP đáng tin cậy. | Đặt liên kết và thông tin thay thế bên ngoài iframe. |
| Tin `load` của iframe có nghĩa HTTP 200. | Không phải tín hiệu thành công đáng tin cậy. | Kiểm tra Network/cơ chế xác nhận ứng dụng riêng. |
| Nhận mọi message có `event.origin === "null"`. | Opaque origin không phải danh tính xác thực. | Thiết kế giao thức tin cậy, ràng buộc source/type và không trao bí mật cho nguồn không xác thực. |
| Dùng `postMessage(..., "*")` gửi token cá nhân. | Có thể gửi dữ liệu sang đích không mong muốn. | Dùng targetOrigin chính xác khi có origin ổn định; không gửi bí mật khi không xác minh được. |
| Thấy website bị chặn nhúng rồi bỏ CSP ở phía mình. | Chính sách `frame-ancestors`/`X-Frame-Options` do trang con sở hữu. | Tôn trọng chính sách nhà cung cấp, dùng liên kết thay thế. |
| Nghĩ sandbox là bộ lọc XSS tuyệt đối. | HTML vẫn có URL/tài nguyên và các rủi ro khác. | Sanitization, CSP, origin cách ly và kiểm soát dữ liệu song song. |

## 12. Thực hành và tự đối chiếu

### Bài A — Chọn sandbox tối thiểu

Đề bài gồm các tình huống **độc lập** sau; không cộng gộp quyền giữa các tình huống:

1. Bản xem trước nội dung tĩnh gồm ba đoạn văn, không dùng script.
2. Công cụ vẽ biểu đồ cần chạy JavaScript nhưng không cần gửi form, mở popup hay cookie.
3. Một form HTML cần gửi dữ liệu tới endpoint bên ngoài nhưng không yêu cầu script.
4. Widget hỗ trợ mở một tab mới khi người dùng bấm liên kết; không cần top-navigation.
5. Một nội dung do người dùng gửi nằm **cùng origin** với trang cha và muốn chạy script lẫn đọc storage theo origin.
6. Trình xem video chỉ cần fullscreen nhưng không có lý do dùng camera/microphone.

Hãy chọn thuộc tính `sandbox` phù hợp, hoặc giải thích vì sao **không nên cấp quyền theo yêu cầu**. Với trường hợp 6, phân biệt quyền sandbox và Permissions Policy.

### Bài B — Tìm vấn đề trong iframe quá nhiều quyền

~~~html
<iframe
  src="/noi-dung-nguoi-dung.html"
  title="Nội dung"
  sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-top-navigation allow-downloads"
  allow="camera; microphone; geolocation"
></iframe>
~~~

Giả sử `/noi-dung-nguoi-dung.html` là HTML chưa tin cậy trên **cùng origin** với trang cha, chức năng chỉ cần hiển thị đoạn văn và vài ảnh. Hãy:

1. Chỉ ra ít nhất năm quyền đang rộng hơn nhu cầu.
2. Giải thích vì sao cặp `allow-scripts` và `allow-same-origin` đặc biệt nguy hiểm ở đây.
3. Viết lại iframe theo nguyên tắc cấp quyền tối thiểu, thêm `title` cụ thể.
4. Nêu tối thiểu hai biện pháp khác ngoài sandbox có thể cần.
5. Đề xuất phương án khi ảnh, CSS hoặc chính iframe tải lỗi.

### Bài C — Phân biệt ranh giới chính sách

Ghép mỗi phát biểu với đúng cơ chế: **SOP**, **sandbox**, **Permissions Policy (`allow`)**, **CSP `frame-src`**, **CSP `frame-ancestors`** hoặc **kiểm soát ứng dụng**:

1. Trang cha quy định chỉ tải iframe từ miền của đối tác đã duyệt.
2. Trang dịch vụ quy định chỉ cổng học tập của đơn vị A được phép nhúng nó.
3. Trang cha không được đọc `document.body` của iframe khác origin.
4. iframe không được gửi biểu mẫu nếu chưa nới hạn chế tương ứng.
5. Khung gọi video xin dùng microphone theo chính sách tính năng.
6. Ứng dụng kiểm tra dữ liệu nhận từ `postMessage` có đúng loại `widget:resize` và chiều cao hợp lệ.
7. Trang muốn chặn script hoạt động trong iframe không tin cậy bằng cấu hình sandbox mặc định.

### Bài D — Kiểm thử bản HTML tự chứa

Lấy `index.html` ở mục 9 và thực hiện:

1. Xác định nơi có `sandbox=""`, `title`, `srcdoc` và nội dung dự phòng ở trang cha.
2. Tắt JavaScript và tải lại; giải thích vì sao lịch vẫn đọc được.
3. Tắt CSS; xác nhận tiêu đề, danh sách và liên kết không mất.
4. Thử thêm một script thay chữ vào `srcdoc`, quan sát khi `sandbox=""` không cho thực thi.
5. Chỉ thêm `allow-scripts` trong bản thử, quan sát khác biệt; **không thêm `allow-same-origin`** cho `srcdoc` cùng origin.
6. Thử thêm form vào `srcdoc` và quan sát việc gửi bị hạn chế nếu không có `allow-forms`; không dùng thông tin thật.
7. Nêu kết quả khi iframe không hiển thị: người dùng vẫn tìm được lịch ở đâu?

### Bài E — Kiểm tra postMessage

Giả sử trang cha chạy ở `https://app.example.test` và widget được đặt tại `https://widgets.example.test`. Một thông điệp đến có:

~~~js
{
  type: "widget:resize",
  height: 1200
}
~~~

Để iframe không cao quá 900 px và không nhận thông điệp từ bên thứ ba khác:

1. Nêu ít nhất ba kiểm tra cần thực hiện trước khi dùng `height`.
2. Nếu `event.origin` là `https://widgets.example.test.attacker.test`, có chấp nhận không? Vì sao?
3. Nếu `event.origin` đúng nhưng `event.source` không phải `iframe.contentWindow`, xử lý thế nào?
4. Nếu iframe sandbox vào opaque origin làm `event.origin === "null"`, có dùng “null” làm xác thực không?
5. Có nên gửi mã token bí mật bằng `postMessage(data, "*")` cho khung đó không?

### Gợi ý tự đối chiếu

**Bài A:** (1) `sandbox=""`; (2) thử `sandbox="allow-scripts"`; (3) `sandbox="allow-forms"` là điểm bắt đầu, endpoint phải thật; (4) cân nhắc `allow-popups`, vẫn cần xem hành vi kế thừa hạn chế và user activation; (5) **không** cấp cặp `allow-scripts allow-same-origin` cho nội dung không tin cậy cùng origin, cần thiết kế lại hoặc tách origin; (6) fullscreen liên quan Permissions Policy, chẳng hạn `allow="fullscreen"` tùy nền tảng, không phải token `allow-camera`/`allow-microphone` của sandbox.

**Bài B — Mẫu cấu hình phù hợp hơn:**

~~~html
<section aria-labelledby="tieu-de-xem-truoc">
  <h2 id="tieu-de-xem-truoc">Bản xem trước nội dung</h2>
  <p>Nếu không thấy bản xem trước, hãy xem mô tả nội dung ở trang chính.</p>

  <iframe
    src="/noi-dung-nguoi-dung.html"
    title="Bản xem trước bài viết do người dùng cung cấp"
    sandbox=""
    width="640"
    height="360"
  ></iframe>
</section>
~~~

Các token `allow-scripts`, `allow-same-origin`, `allow-forms`, `allow-popups`, `allow-top-navigation`, `allow-downloads` và các quyền camera/microphone/geolocation đều không có lý do trong tình huống chỉ đọc. Còn cần **lọc nội dung, giới hạn tải tài nguyên, xem xét phục vụ trên origin cách ly** và có nội dung thay thế bên ngoài iframe.

**Bài C:** (1) CSP `frame-src` của trang cha; (2) CSP `frame-ancestors` của tài liệu con; (3) SOP; (4) sandbox, cụ thể `allow-forms`; (5) Permissions Policy/`allow` cùng sự đồng ý và điều kiện trình duyệt; (6) kiểm soát ứng dụng khi nhận message; (7) sandbox mặc định.

**Bài D:** `srcdoc` chỉ có nội dung tĩnh; `sandbox=""` giữ hạn chế đầy đủ. Khi không có JavaScript hoặc CSS, lịch chính ở trang cha vẫn có. `allow-scripts` chỉ nên thử trong bản sao và không cần triển khai cho tài liệu tĩnh. Nếu iframe trống hay lỗi, người đọc quay lại `#lich` bằng liên kết có sẵn.

**Bài E:** Kiểm tra `event.origin` **khớp chính xác**, `event.source` là đúng cửa sổ iframe, `data.type` đúng tên, `height` là số hữu hạn trong giới hạn 180–900. Giá trị 1200 **bị từ chối**. Origin có hậu tố `.attacker.test` khác origin tin cậy dù chứa chuỗi `widgets.example.test`. Thông điệp từ cửa sổ khác bị bỏ qua. Opaque origin `"null"` không phải danh tính đáng tin cậy; không gửi token bằng targetOrigin `"*"`.

## 13. Danh sách tự kiểm tra trước khi xuất bản

- [ ] Tôi biết bên nào **kiểm soát nội dung nhúng** và xác định rõ mức tin cậy.
- [ ] Tôi phân biệt **iframe không có sandbox** với `sandbox` hoặc `sandbox=""`.
- [ ] Tôi bắt đầu với tập hạn chế chặt, chỉ thêm token `allow-*` khi tính năng thật sự cần.
- [ ] Tôi không kết hợp `allow-scripts` + `allow-same-origin` với nội dung không tin cậy cùng origin với trang cha.
- [ ] Tôi không nhầm `sandbox`, `allow`/Permissions Policy, SOP và CSP.
- [ ] Tôi đã kiểm tra `frame-src` và `frame-ancestors` đúng phía áp dụng khi iframe bị chặn.
- [ ] Tôi không cấp camera, microphone, geolocation hoặc điều hướng top-level cho nội dung không có nhu cầu.
- [ ] Tôi không gửi dữ liệu nhạy cảm trong `src` hoặc message không xác thực.
- [ ] Nếu dùng `postMessage`, tôi kiểm tra origin chính xác, source và nội dung thông điệp.
- [ ] Iframe có `title` có ý nghĩa, kích thước phù hợp và thứ tự focus có thể sử dụng.
- [ ] Thông tin chính, đường dẫn thay thế hoặc bản HTML đủ nghĩa nằm **ngoài iframe**.
- [ ] Tôi thử khi iframe tải chậm, bị chặn, JavaScript không chạy và CSS không tải.
- [ ] Nội dung người dùng cung cấp được xử lý ở nhiều lớp: lọc, nguồn gốc cách ly, chính sách tài nguyên, sandbox và quyền backend.

**Ghi nhớ:** `iframe sandbox` là một **ranh giới hạn chế năng lực**, còn cấp quyền tối thiểu là **quy trình ra quyết định**: bắt đầu bằng `sandbox=""`, hiểu rõ chức năng, chỉ nới từng quyền cần thiết và kiểm thử chính xác. Sandbox không thay thế SOP, CSP, Permissions Policy, xác thực hoặc kiểm tra nội dung. Khi kết hợp HTML có ngữ nghĩa, iframe được đặt tên rõ, chính sách phù hợp và nội dung dự phòng ở trang cha, website có thể nhúng tài nguyên hữu ích mà vẫn hạn chế tác động khi bên nhúng gặp sự cố.
