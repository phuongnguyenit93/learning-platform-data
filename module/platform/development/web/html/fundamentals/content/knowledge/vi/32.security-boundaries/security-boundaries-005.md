# Liên kết mở trang khác và các quan hệ bảo vệ ngữ cảnh

> **Chương:** Ranh giới bảo mật  
> **Trọng tâm:** Khi một liên kết HTML đưa người dùng sang tài liệu khác — đặc biệt là `target="_blank"` — cần phân biệt **đích điều hướng**, **quan hệ giữa cửa sổ mới và trang mở nó**, **thông tin referrer gửi qua mạng**, cùng các nhãn `rel` chỉ mô tả quan hệ của liên kết. Bài học tập trung vào cách dùng đúng `<a>`, `target`, `rel="noopener"`, `rel="noreferrer"`, `rel="opener"` và `referrerpolicy`, sao cho trang có ngữ nghĩa, dễ tiếp cận và an toàn hơn ngay cả khi JavaScript không tải.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt `href`, `target` và `rel` trong một liên kết HTML.
2. Giải thích tại sao mở trang bằng `target="_blank"` không đơn giản là “chuyển sang URL khác”; trình duyệt có thể tạo một **browsing context** mới.
3. Hiểu `window.opener` và mô hình rủi ro **reverse tabnabbing** mà không nhầm với việc đọc DOM xuyên origin.
4. Dùng `rel="noopener"` để tách quan hệ opener; hiểu `_blank` hiện có **noopener ngầm định** trên trình duyệt tuân theo HTML hiện đại.
5. Dùng `rel="noreferrer"` khi **chủ động không gửi referrer**, biết rằng nó cũng có hiệu ứng `noopener`.
6. Biết `rel="opener"` là một lựa chọn **chủ động cấp lại quan hệ** khi thật sự cần, không phải từ khóa bảo vệ.
7. Phân biệt các từ khóa `external`, `nofollow`, `ugc` và `sponsored` với cơ chế bảo mật opener/referrer.
8. Giải thích vì sao `referrerpolicy="no-referrer"` khác `noopener`; biết khi nào giữ referrer cho phép đo lường nguồn truy cập.
9. Nhận diện giới hạn của Same-Origin Policy, HTTPS, COOP, `window.open()` và các đường dẫn do dữ liệu người dùng kiểm soát.
10. Thiết kế liên kết có tên rõ, cảnh báo mở ngữ cảnh mới khi cần, điều hướng bằng bàn phím và **fallback HTML độc lập với JavaScript**.
11. Kiểm thử riêng **đích điều hướng**, **opener**, **Referer**, **cơ chế popup**, **URL không tin cậy** và hành vi khi CSS/JavaScript lỗi.

## 2. Ví dụ đầu tiên: người dùng rời trang học HTML để mở tài liệu ngoài

Một trang khóa học tiếng Việt muốn liên kết tới tài liệu tham khảo độc lập:

~~~html
<p>
  Đọc thêm tại
  <a href="https://developer.mozilla.org/en-US/docs/Web/HTML">
    tài liệu HTML trên MDN
  </a>.
</p>
~~~

Đây là liên kết HTML đúng ngữ nghĩa. Theo mặc định thông thường, khi kích hoạt, người dùng **điều hướng trong ngữ cảnh hiện tại**; họ có thể dùng nút Back của trình duyệt để quay lại.

Nếu yêu cầu sản phẩm là giữ nguyên trang bài học trong khi mở tài liệu tham khảo ở một ngữ cảnh mới:

~~~html
<a
  href="https://developer.mozilla.org/en-US/docs/Web/HTML"
  target="_blank"
  rel="noopener">
  Mở tài liệu HTML trên MDN (mở trong tab mới)
</a>
~~~

Ở đây:

- `href`: URL đích.
- `target="_blank"`: yêu cầu mở tài liệu trong **một browsing context mới**; trình duyệt hoặc thiết lập người dùng quyết định giao diện cuối cùng là tab, cửa sổ hay dạng tương đương.
- `rel="noopener"`: bảo đảm **không trao quan hệ `window.opener`** cho trang đích trong ngữ cảnh áp dụng.
- Phần chữ “mở trong tab mới” là **thông tin giúp người dùng dự đoán tương tác**, không phải một thuộc tính bảo mật.

**Không phải mọi liên kết ngoài đều cần `target="_blank"`.** Nếu mở trong cùng tab đã phù hợp với nhiệm vụ, chỉ dùng `href` thường đơn giản, dễ dự đoán và không phát sinh quan hệ opener của một cửa sổ mới.

### 2.1. Một sơ đồ khái niệm

~~~text
Trang A — bài học HTML
│
├── <a href="...">                 → Điều hướng A sang trang B
│
└── <a target="_blank" ...>       → Tạo/mở ngữ cảnh B
                                     │
                                     ├── Có opener? Phụ thuộc cơ chế mở
                                     │   và chính sách liên quan.
                                     │
                                     └── Có gửi Referer? Phụ thuộc
                                         chính sách referrer, rel, URL.
~~~

Hai câu hỏi “B có `window.opener` không?” và “Request sang B có header `Referer` không?” **khác nhau**. Một liên kết có thể **không có opener nhưng vẫn gửi thông tin referrer** tùy chính sách.

## 3. Nền tảng: URL, browsing context và origin

### 3.1. `href` xác định nơi sẽ điều hướng tới

~~~html
<a href="/bai-hoc/html">Bài học trong cùng website</a>
<a href="https://example.org/guide">Tài liệu ngoài website</a>
<a href="#cau-hoi">Đi tới phần câu hỏi trên trang</a>
~~~

Trình duyệt phân giải URL tương đối dựa vào **base URL** của tài liệu. Một liên kết có thể tới cùng trang, cùng origin, origin khác hoặc một scheme khác như `mailto:`.

Hãy tách riêng:

- **URL đích**: tài nguyên nào người dùng định mở.
- **Cách mở**: trong trang hiện tại hay ngữ cảnh mới.
- **Quan hệ bảo mật**: ngữ cảnh mới có liên kết opener hay không.
- **Thông tin mạng**: referrer có được gửi hay không.

### 3.2. Browsing context không nhất thiết là một tab cụ thể

Trong tài liệu HTML, các khái niệm **top-level traversable**, **browsing context** và **auxiliary browsing context** giúp mô tả nơi tài liệu được điều hướng. Đối với người dùng, trình duyệt có thể biểu diễn ngữ cảnh mới dưới dạng tab hoặc cửa sổ tùy thiết lập.

Vì thế nên viết “mở trong tab/cửa sổ mới” hoặc “mở ở ngữ cảnh mới” khi cần chính xác. Đừng hứa `target="_blank"` **luôn** mở một tab và không bao giờ mở cửa sổ.

### 3.3. Origin là ranh giới quan trọng

Một **origin** của URL HTTP(S) có ba thành phần chủ yếu:

~~~text
scheme + hostname + port
~~~

Ví dụ:

| URL | Quan hệ với `https://hoc.example.test` |
| --- | --- |
| `https://hoc.example.test/bai-2` | Cùng origin (nếu dùng cổng mặc định tương ứng). |
| `https://hoc.example.test:443/huong-dan` | Cùng origin với HTTPS cổng mặc định 443. |
| `http://hoc.example.test` | **Khác origin** vì scheme khác. |
| `https://tai-lieu.example.test` | **Khác origin** vì hostname khác. |
| `https://hoc.example.test:8443` | **Khác origin** vì cổng khác. |
| `https://example.org` | Khác origin. |

Tên `example.test` trong bảng là tên giả định dành cho giải thích, **không phải dịch vụ được xác nhận đang tồn tại**.

**Same-Origin Policy** hạn chế việc script trong các tài liệu khác origin đọc/ghi tùy ý nội dung DOM hoặc dữ liệu được bảo vệ của nhau. Nhưng chính sách này **không đồng nghĩa** một trang có `window.opener` sẽ không thể ảnh hưởng gì tới cửa sổ đã mở nó.

### 3.4. Cùng origin, cùng site và “cùng công ty” không giống nhau

Hai hostname khác nhau thuộc một doanh nghiệp chưa chắc là cùng origin. Khái niệm **site** dùng trong một số cơ chế cookie/chính sách web khác với **origin** dùng trong Same-Origin Policy.

Đừng viết logic kiểu “URL có chữ tên công ty thì đáng tin” rồi cho phép `opener` hoặc dữ liệu nhạy cảm. Ranh giới kỹ thuật phải dựa trên origin, chính sách, tính toàn vẹn của nội dung và nhu cầu thực tế.

## 4. `target` quyết định ngữ cảnh điều hướng

Một số giá trị đặc biệt:

| Giá trị | Ý nghĩa thông thường | Lưu ý bảo mật |
| --- | --- | --- |
| Không có `target` hoặc `_self` | Điều hướng trong ngữ cảnh hiện tại | Không tạo một cửa sổ mới chỉ vì `href` nằm ngoài origin. |
| `_blank` | Yêu cầu ngữ cảnh mới | Chuẩn hiện đại có hành vi `noopener` ngầm định. |
| `_parent` | Điều hướng ngữ cảnh cha khi có | Có quy tắc iframe/sandbox và hạn chế điều hướng liên quan. |
| `_top` | Điều hướng ngữ cảnh top-level | Không phải cơ chế bỏ qua sandbox hay chính sách bảo mật. |
| Tên đích như `taiLieu` | Nhắm ngữ cảnh được đặt tên theo cơ chế điều hướng | Cần xem quan hệ opener, reuse và chính sách; không tự bảo đảm an toàn. |

### 4.1. Dùng liên kết bình thường khi không cần ngữ cảnh mới

~~~html
<a href="/vi/faq">Đọc câu hỏi thường gặp</a>
~~~

Người dùng kiểm soát điều hướng bằng nút Back, menu trình duyệt và thao tác mở tab/cửa sổ riêng nếu muốn.

### 4.2. Dùng `target="_blank"` khi có lý do rõ

~~~html
<a
  href="https://www.w3.org/WAI/"
  target="_blank"
  rel="noopener">
  Mở W3C WAI trong tab hoặc cửa sổ mới
</a>
~~~

Một số trường hợp hợp lý: đọc tài liệu tham khảo mà vẫn giữ nguyên trạng thái form/bài đang làm. Nhưng không nên **ép mọi liên kết** mở mới. Việc thay ngữ cảnh bất ngờ có thể gây khó khăn với người dùng bàn phím, trình đọc màn hình hoặc thiết bị di động.

### 4.3. `target="ten-cua-so"` không đồng nghĩa `_blank`

~~~html
<a href="/tai-lieu/1" target="cuaSoTaiLieu">Tài liệu 1</a>
<a href="/tai-lieu/2" target="cuaSoTaiLieu">Tài liệu 2</a>
~~~

Trong một số điều kiện, hai liên kết có thể dùng lại **ngữ cảnh đã đặt tên**. Điều này có thể hữu ích với một công cụ nội bộ có chủ đích, nhưng làm tăng độ phức tạp:

- Có thể tái sử dụng cửa sổ không như người dùng mong đợi.
- Quan hệ opener và khả năng tương tác cần kiểm soát.
- Điều hướng cũ có thể bị thay bằng tài liệu mới.

Đặc biệt, theo hành vi `noopener`, **tên `target` không rỗng ngoài `_self`, `_parent` và `_top` được xử lý như `_blank` khi quyết định tạo ngữ cảnh mới**. Vì thế **không được hứa** rằng `target="cuaSoTaiLieu" rel="noopener"` luôn tái sử dụng cửa sổ tên đó.

### 4.4. `target` không phải chỉ thị cấp quyền

`target="_top"` không giúp một tài liệu trong iframe tùy ý phá chính sách sandbox để điều hướng top-level. `target="_blank"` cũng không cấp quyền đọc DOM của một origin khác.

**Tách bạch:** đích điều hướng ≠ quyền truy cập DOM ≠ quyền gửi dữ liệu nhạy cảm.

## 5. `window.opener` và rủi ro reverse tabnabbing

Khi một trang A mở trang B theo cơ chế có **quan hệ opener**, phía B có thể có tham chiếu:

~~~js
console.log(window.opener);
~~~

Nếu không có opener:

~~~js
console.log(window.opener === null); // true trong trường hợp không có opener.
~~~

### 5.1. Rủi ro diễn ra như thế nào?

Một chuỗi sự kiện minh họa:

1. Người dùng đang đọc trang A mà họ tin cậy.
2. Trang A mở trang B từ nguồn không tin cậy trong ngữ cảnh mới.
3. Nếu B được cấp **opener**, B giữ tham chiếu tới ngữ cảnh A.
4. Người dùng tập trung đọc B, không quan sát liên tục A.
5. B có thể cố **điều hướng A** đến một trang trông giống trang đăng nhập hoặc một đích khác trong những trường hợp được phép.
6. Khi người dùng trở lại A, họ tưởng đang ở trang ban đầu và có thể bị đánh lừa.

Kiểu thao túng ngữ cảnh đã mở này thường được gọi là **reverse tabnabbing**.

### 5.2. Same-Origin Policy không phải lời giải đầy đủ

Khi B ở origin khác A, B nhìn chung **không được đọc DOM bí mật** của A một cách tùy ý do Same-Origin Policy. Tuy nhiên, khi B có tham chiếu opener, khả năng **điều hướng opener** vẫn là một lớp hành vi có thể tồn tại. Xem [MDN — Window.opener](https://developer.mozilla.org/en-US/docs/Web/API/Window/opener).

Không nên giải thích quá mức rằng cross-origin B có toàn quyền đọc cookie hoặc truy cập mọi biến của A; như vậy là sai. Rủi ro chính đang học là **quan hệ điều hướng/ngữ cảnh**, không phải tự động phá toàn bộ Same-Origin Policy.

### 5.3. Bảo vệ bằng cách không trao opener

~~~html
<a
  href="https://example.org/guide"
  target="_blank"
  rel="noopener">
  Xem tài liệu tham khảo
</a>
~~~

Khi cơ chế `noopener` có hiệu lực, trang được mở **không có `window.opener` trỏ ngược về trang mở**. Như vậy chặn con đường thao tác qua opener cho tình huống này.

**Không phải bảo đảm tuyệt đối về mọi rủi ro của trang B**: B vẫn có thể hiển thị nội dung giả, đưa liên kết lừa đảo, tải tài nguyên của chính nó hoặc yêu cầu người dùng làm điều nguy hiểm. `noopener` là một biện pháp **cô lập quan hệ giữa hai ngữ cảnh**, không phải hệ thống kiểm duyệt nội dung trang đích.

### 5.4. Một lưu ý hiện đại rất quan trọng

Theo HTML hiện đại, `target="_blank"` trên những phần tử hỗ trợ tương ứng đã mang hành vi **ngầm định tương đương `rel="noopener"`**, trừ khi có lựa chọn cấp opener rõ ràng như `rel="opener"`. Xem [MDN — rel=noopener](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noopener).

Vì vậy, phát biểu “**mọi** `target="_blank"` không viết `rel="noopener"` đều mặc nhiên dính reverse tabnabbing trên trình duyệt hiện đại” là **không chính xác**.

Tuy nhiên, việc viết `rel="noopener"` **tường minh** vẫn có lợi khi:

- Thể hiện rõ chính sách bảo vệ trong mã nguồn để người đọc và công cụ rà soát nhận ra.
- Tránh phụ thuộc ngoài ý muốn vào môi trường/trình duyệt hoặc hệ thống nhúng cũ.
- Phù hợp với quy định mã hóa nội bộ nếu tổ chức yêu cầu khai báo rõ.

Không cần thêm `noreferrer` chỉ để có `noopener` nếu bạn vẫn muốn giữ referrer cho các mục đích phù hợp.

## 6. Ba từ khóa chính: `noopener`, `noreferrer` và `opener`

### 6.1. `rel="noopener"` — tách quan hệ với trang mở

~~~html
<a
  href="https://example.org/huong-dan"
  target="_blank"
  rel="noopener">
  Đọc hướng dẫn ở trang khác (mở ngữ cảnh mới)
</a>
~~~

Hành vi chính:

- Không cung cấp `window.opener` từ trang đích trở lại trang nguồn khi một ngữ cảnh mới được mở với hiệu ứng này.
- Không tự cấm trang đích tải, không chặn nội dung không đáng tin và **không tự tắt header `Referer`**.
- Trên trình duyệt hiện đại, `target="_blank"` đã ngầm có hiệu ứng tương tự; thêm từ khóa tường minh giúp chính sách dễ đọc.

**Câu thường gặp:** “Dùng `noopener` có làm mất khả năng đếm lượt truy cập từ liên kết?” — Không nhất thiết. Nếu referrer policy cho phép, request vẫn có thể gửi `Referer`; sự kiện analytics của hai bên còn phụ thuộc những cơ chế khác.

### 6.2. `rel="noreferrer"` — không gửi thông tin referrer và cũng tách opener

~~~html
<a
  href="https://example.org/huong-dan"
  target="_blank"
  rel="noreferrer">
  Mở tài liệu không gửi referrer
</a>
~~~

Hành vi chính:

- Trình duyệt không gửi thông tin referrer trong request mở liên kết đó theo cơ chế `noreferrer`.
- `noreferrer` **bao hàm hiệu ứng `noopener`**; ngữ cảnh mới không có opener theo cơ chế này.
- Nó **không ngăn** trang đích biết IP của người dùng, URL mà họ đã yêu cầu, cookie của chính trang đích hoặc thông tin do người dùng tự điền.

Đây là lựa chọn khi **không muốn tiết lộ nơi người dùng vừa xuất phát**, ví dụ một đường dẫn từ trang chứa thông tin có tính riêng tư tới bên thứ ba.

### 6.3. `rel="noopener noreferrer"` — viết tường minh cả hai chính sách

~~~html
<a
  href="https://example.org/huong-dan"
  target="_blank"
  rel="noopener noreferrer">
  Mở tài liệu (ngữ cảnh mới, không gửi referrer)
</a>
~~~

Theo chuẩn, riêng `noreferrer` đã bao hàm `noopener` trong trường hợp tương ứng, nên hai từ khóa **không bắt buộc phải cùng xuất hiện** để đạt cả hai hiệu ứng. Tuy nhiên viết cả hai thường gặp trong codebase vì muốn:

- Làm rõ **hai ý định độc lập** với người đọc mã.
- Duy trì nhất quán với quy ước hoặc công cụ kiểm tra nội bộ.
- Tương thích với hệ sinh thái cũ khi dự án yêu cầu.

**Không đánh đổi quyền riêng tư mà không suy xét:** nếu website đích cần referrer hợp lý để phân tích nguồn truy cập, `noreferrer` có thể khiến dữ liệu đó không được truyền. Quyết định là vấn đề chính sách sản phẩm, không phải chỉ thêm “cho an toàn”.

### 6.4. `rel="opener"` — yêu cầu giữ quan hệ opener

~~~html
<!-- Chỉ dùng khi chức năng thực sự yêu cầu quan hệ opener
     và hai ngữ cảnh đều nằm trong mô hình tin cậy đã được thiết kế. -->
<a
  href="/tro-giup-tuong-tac"
  target="_blank"
  rel="opener">
  Mở cửa sổ trợ giúp tương tác
</a>
~~~

`opener` là một **opt-in** với ngữ cảnh được mở mới trong điều kiện phù hợp. Nó có thể cho phép ứng dụng chủ động liên kết một cửa sổ con với trang nguồn, ví dụ một workflow cũ cần trao đổi qua một ngữ cảnh được tin cậy.

Điều này **tăng bề mặt tương tác và rủi ro**, không phải biện pháp bảo vệ. Cần tự hỏi:

- Trang đích có do cùng nhóm kiểm soát và được rà soát không?
- Có thật sự cần quan hệ opener không, hay có thể truyền kết quả qua URL callback hoặc cơ chế được thiết kế riêng?
- Có liên kết tới origin khác hoặc redirect tới bên ngoài không?
- COOP, popup blockers và các policy của cả hai trang có cho phép workflow mong đợi không?
- Nếu cần gửi thông điệp giữa hai ngữ cảnh, đã xác thực origin và schema của `postMessage` chưa?

**Không gắn `rel="opener"` trên liên kết tới tài liệu không tin cậy** chỉ để “khôi phục hành vi cũ”.

### 6.5. Bảng so sánh nhanh

| Cấu hình | Ngữ cảnh mới | Opener ở trang đích | Gửi `Referer`? |
| --- | --- | --- | --- |
| `<a href="...">` | Mặc định cùng ngữ cảnh | Không tạo opener mới | Theo referrer policy |
| `target="_blank"` | Yêu cầu mới | **Không** theo chuẩn hiện đại (implicit noopener) | Theo referrer policy |
| `target="_blank" rel="noopener"` | Yêu cầu mới | Không | Theo referrer policy |
| `target="_blank" rel="noreferrer"` | Yêu cầu mới | Không | **Không** |
| `target="_blank" rel="noopener noreferrer"` | Yêu cầu mới | Không | **Không** |
| `target="_blank" rel="opener"` | Yêu cầu mới | Có thể có theo chính sách/điều kiện áp dụng | Theo referrer policy |
| `target="_blank" referrerpolicy="no-referrer"` | Yêu cầu mới | Không do `_blank` ngầm `noopener` trong chuẩn hiện đại | Không |

Các cột mô tả **hành vi dự kiến của trình duyệt hiện đại tuân chuẩn**. Browser policy, COOP, môi trường nhúng, redirect và cấu hình chuyên biệt có thể ảnh hưởng kết quả thực tế. Để xác định, kiểm tra bằng một cặp trang **bạn kiểm soát** và Network/Console.

### 6.6. Khi nào chọn kiểu nào?

**Trường hợp A — đọc tài liệu ngoài nhưng vẫn muốn đo nguồn giới thiệu**

~~~html
<a
  href="https://www.w3.org/TR/html52/"
  target="_blank"
  rel="noopener">
  Xem tài liệu tham khảo (mở ngữ cảnh mới)
</a>
~~~

Ý định: tách opener, referrer vẫn do policy chi phối. Không tự gắn `noreferrer` nếu không cần cấm truyền referrer.

**Trường hợp B — đi tới website không tin cậy từ trang có tính riêng tư**

~~~html
<a
  href="https://example.org/tham-khao"
  target="_blank"
  rel="noopener noreferrer">
  Mở website tham khảo (ngữ cảnh mới)
</a>
~~~

Ý định: không trao opener, đồng thời không gửi referrer. Để bảo vệ riêng tư hơn nữa, cần tránh đưa mã truy cập hoặc dữ liệu nhạy cảm trực tiếp vào URL đích.

**Trường hợp C — trang bình thường trong website**

~~~html
<a href="/bai-hoc/tiep-theo">Sang bài học tiếp theo</a>
~~~

Không cần `target="_blank"` hay `rel="noopener"` nếu người dùng nên đi tiếp trong cùng ngữ cảnh.

## 7. `rel` là danh sách từ khóa, nhưng không phải từ khóa nào cũng bảo vệ opener

`rel` khai báo **quan hệ** giữa tài liệu hiện tại và tài nguyên liên kết. Nó thường chứa nhiều token cách nhau bằng khoảng trắng:

~~~html
<a
  href="https://example.org/bai-viet"
  target="_blank"
  rel="noopener noreferrer external">
  Đọc bài viết ngoài
</a>
~~~

Không phải mọi token đều có tác dụng bảo mật. Đọc ý nghĩa từng loại:

| Từ khóa `rel` | Mục đích chính | Có tự tách `window.opener`? | Có tự cấm `Referer`? |
| --- | --- | --- | --- |
| `noopener` | Ngăn trao opener cho ngữ cảnh mới | **Có** | Không |
| `noreferrer` | Ngăn gửi referrer và có hiệu ứng noopener | **Có** | **Có** |
| `opener` | Chủ động cho phép quan hệ opener khi phù hợp | **Ngược lại** | Không |
| `external` | Ghi chú liên kết dẫn tới tài nguyên bên ngoài | Không | Không |
| `nofollow` | Tín hiệu liên quan cách công cụ tìm kiếm đánh giá liên kết | Không | Không |
| `ugc` | Ghi chú liên kết thuộc nội dung do người dùng tạo | Không | Không |
| `sponsored` | Ghi chú liên kết được tài trợ/quảng cáo | Không | Không |

### 7.1. `external` không phải một tường lửa

~~~html
<a
  href="https://example.org"
  target="_blank"
  rel="external">
  Tài nguyên ngoài
</a>
~~~

`rel="external"` cung cấp **thông tin về quan hệ**. Nó **không phải** cơ chế ngăn opener hoặc referrer. Với `target="_blank"` trên trình duyệt hiện đại, implicit noopener vẫn có hiệu ứng riêng, **không phải vì token `external`**.

Nếu cần thể hiện chính sách độc lập rõ ràng:

~~~html
<a
  href="https://example.org"
  target="_blank"
  rel="external noopener">
  Tài nguyên ngoài (mở ngữ cảnh mới)
</a>
~~~

### 7.2. `nofollow` không chặn người dùng hay trình duyệt mở URL

~~~html
<a
  href="https://example.org/binh-luan"
  rel="ugc nofollow">
  Liên kết từ bình luận
</a>
~~~

Một số token như `nofollow` hoặc `ugc` được các công cụ tìm kiếm diễn giải như **tín hiệu** trong những chính sách cụ thể. Chúng không:

- Xác minh nội dung đích an toàn.
- Ngăn trình duyệt tải tài nguyên khi người dùng kích hoạt.
- Cô lập opener.
- Tự động ẩn lịch sử điều hướng hoặc IP.

### 7.3. `sponsored` không thay `noopener` hoặc `noreferrer`

~~~html
<a
  href="https://example.org/doi-tac"
  target="_blank"
  rel="sponsored noopener">
  Tham khảo nhà cung cấp (mở ngữ cảnh mới)
</a>
~~~

Trong ví dụ, `sponsored` thể hiện **quan hệ tài trợ**, còn `noopener` thể hiện **chính sách opener**. Hai mục đích hoàn toàn khác nhau.

### 7.4. Không dùng `rel` như một danh sách “thêm càng nhiều càng an toàn”

Khi bạn ghi:

~~~html
rel="nofollow ugc sponsored external noopener noreferrer"
~~~

mọi token đều có ý nghĩa riêng; không nhất thiết thích hợp cùng lúc. Ví dụ:

- `ugc` chỉ phù hợp khi liên kết thực sự do người dùng đóng góp.
- `sponsored` cần đúng quan hệ tài trợ.
- `noreferrer` có tác động tới quyền riêng tư và phân tích nguồn truy cập.
- `opener` thậm chí có ý nghĩa **ngược** với `noopener`.

Lựa chọn dựa trên **ngữ cảnh thật** và chính sách của ứng dụng, không phải “cộng dồn cho chắc”.

## 8. `Referer`, `Referrer-Policy` và `referrerpolicy`

Một request điều hướng đến website khác **có thể** kèm header:

~~~http
Referer: https://hoc.example.test/khoa-hoc/html
~~~

Tên header HTTP có cách viết lịch sử là **`Referer`** (một chữ r sau `Refe` trong tên gốc bị viết thiếu so với “referrer”); còn tên chính sách là **`Referrer-Policy`** và tên thuộc tính HTML là **`referrerpolicy`**.

Header này giúp website đích biết người dùng đến từ nguồn nào **theo mức độ mà policy cho phép**. Không phải mọi điều hướng đều gửi toàn bộ URL nguồn.

### 8.1. Khi nào có thể lộ path hoặc query?

Giả sử trang nguồn:

~~~text
https://hoc.example.test/ket-qua?lop=co-ban&buoi=3
~~~

Địa chỉ chứa path và query. Nếu policy cho phép gửi URL nguồn đầy đủ tới một đích nhất định, bên nhận có thể biết các thành phần đó. Vì vậy:

- **Không** đặt token xác thực, mật khẩu, dữ liệu y tế hoặc thông tin rất nhạy cảm vào query string nếu có thể tránh.
- Áp dụng referrer policy phù hợp.
- Cần thiết kế URL, logging, redirect và cache sao cho không vô tình tiết lộ dữ liệu.

**Lưu ý:** phần fragment `#muc` của URL không được truyền trong header `Referer` theo cơ chế chuẩn. Điều đó **không đồng nghĩa fragment có thể dùng để lưu mọi bí mật**; JavaScript của trang, lịch sử/trạng thái trình duyệt và cách chia sẻ URL còn là các bề mặt khác.

### 8.2. Chính sách mặc định hiện đại: `strict-origin-when-cross-origin`

Trong các trình duyệt hiện đại tuân theo mặc định hiện hành, policy thường là **`strict-origin-when-cross-origin`** khi không có cấu hình khác.

Giả sử trang nguồn:

~~~text
https://hoc.example.test/khoa-hoc/html?q=meta
~~~

| Đích điều hướng | Referrer dự kiến theo policy mặc định này |
| --- | --- |
| `https://hoc.example.test/bai-2` (cùng origin) | URL nguồn có path và query, không có fragment |
| `https://tai-lieu.example.test/` (khác origin, HTTPS→HTTPS) | Chỉ origin: `https://hoc.example.test/` |
| `http://example.org/` (HTTPS→HTTP) | Không gửi `Referer` |

Đây là hành vi **của policy được nêu**, không phải cam kết mọi trình duyệt/chế độ riêng tư/cấu hình sẽ luôn gửi đúng dữ liệu như nhau. Policy có thể bị đặt ở HTTP header, HTML hoặc liên kết cụ thể. Xem [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy).

### 8.3. Đặt policy trên từng liên kết

~~~html
<a
  href="https://example.org/guide"
  referrerpolicy="no-referrer">
  Đọc hướng dẫn ngoài
</a>
~~~

`referrerpolicy="no-referrer"` yêu cầu **không gửi referrer** khi điều hướng bằng liên kết đó. Nó **không phải từ khóa `noopener`**, dù với `target="_blank"` hiện đại bạn còn được hưởng implicit noopener từ cơ chế `_blank`.

Một ví dụ tường minh cả hai:

~~~html
<a
  href="https://example.org/guide"
  target="_blank"
  rel="noopener"
  referrerpolicy="no-referrer">
  Mở hướng dẫn (ngữ cảnh mới, không gửi referrer)
</a>
~~~

Trong đó:

- `rel="noopener"` chi phối **opener**.
- `referrerpolicy="no-referrer"` chi phối **referrer**.
- Không cần dùng `rel="noreferrer"` cùng lúc nếu bạn đã cố ý tách bạch hai cơ chế, nhưng đây vẫn là một lựa chọn hợp lệ nếu chính sách tổ chức yêu cầu.

### 8.4. Những giá trị `referrerpolicy` thường gặp

| Giá trị | Ý định |
| --- | --- |
| `no-referrer` | Không gửi `Referer`. |
| `same-origin` | Chỉ gửi referrer với yêu cầu cùng origin. |
| `origin` | Giới hạn referrer ở phần origin khi có gửi. |
| `strict-origin` | Gửi origin khi không hạ mức bảo mật; không gửi HTTPS→HTTP. |
| `strict-origin-when-cross-origin` | Cùng origin có thể gửi đầy đủ path/query; khác origin HTTPS→HTTPS chỉ gửi origin; HTTPS→HTTP không gửi. |
| `unsafe-url` | Có thể gửi cả path/query qua cross-origin và xuống HTTP; **không nên chọn chỉ để “analytics nhiều hơn”** khi không có đánh giá rủi ro. |

**Nên chọn chính sách ít tiết lộ nhất mà vẫn đáp ứng nghiệp vụ**. Referrer policy không phải cơ chế che IP, cookie đích hoặc mọi nguồn nhận diện người dùng.

### 8.5. Đặt policy cho toàn tài liệu

Máy chủ có thể gửi HTTP header:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

Hoặc khi phù hợp, tài liệu có thể dùng:

~~~html
<head>
  <meta name="referrer" content="strict-origin-when-cross-origin">
</head>
~~~

Một liên kết có thể có `referrerpolicy` riêng. Đối với dự án thật, cần hiểu thứ tự áp dụng/chính sách hiệu lực và kiểm thử với response headers của trang, không đoán chỉ từ một dòng HTML.

### 8.6. `rel="noreferrer"` khác gì `referrerpolicy="no-referrer"`?

Hai cách đều có thể tránh gửi referrer khi điều hướng liên kết:

~~~html
<a href="https://example.org" rel="noreferrer">A</a>
<a href="https://example.org" referrerpolicy="no-referrer">B</a>
~~~

Nhưng:

- `noreferrer` **còn có hiệu ứng noopener** cho ngữ cảnh mới.
- `referrerpolicy="no-referrer"` là một điều khiển **chính sách referrer**, không được thiết kế để cấp hoặc cắt `window.opener`.
- Nếu cần đảm bảo không có opener ở một ngữ cảnh mới và muốn viết chính sách riêng tư bằng thuộc tính, hãy khai báo rõ cả hai.

### 8.7. Không gửi referrer không có nghĩa “người dùng hoàn toàn ẩn danh”

Trang đích vẫn nhận request tới URL của nó và có thể có:

- IP kết nối và metadata ở tầng mạng.
- Cookie/token mà **trang đích** có quyền nhận.
- Thông tin trình duyệt do chính request hoặc script trên trang đích xử lý theo chính sách áp dụng.
- Dữ liệu người dùng tự nhập, gửi hoặc chia sẻ.

**Kết luận:** `noreferrer` giải quyết một ranh giới truyền **nguồn giới thiệu**; nó không phải công cụ bảo đảm ẩn danh tuyệt đối.

## 9. Bài toán lựa chọn: mở cùng trang hay mở ngữ cảnh mới?

Trước khi thêm `target="_blank"`, hãy hỏi người dùng đang làm gì:

1. **Sang bài học tiếp theo** trong cùng chuỗi: điều hướng thông thường thường phù hợp hơn.
2. **Xem một tài liệu tham khảo** khi đang điền biểu mẫu dài: ngữ cảnh mới có thể hữu ích để giữ trạng thái.
3. **Mở đường dẫn do người dùng bình luận**: cần xem xét nội dung không tin cậy và chính sách opener/referrer.
4. **Mở trang đăng nhập hoặc thanh toán bên thứ ba**: đó có thể là workflow nhiều ngữ cảnh có yêu cầu giao tiếp và kiểm tra callback riêng, không giải quyết chỉ bằng một từ khóa `rel`.
5. **Mở liên kết trên di động**: cách browser tạo tab, phục hồi trang và chuyển focus có thể khác desktop.

### 9.1. Cùng ngữ cảnh có những ưu điểm gì?

~~~html
<a href="/bai-hoc/2">Chuyển sang bài học 2</a>
~~~

- Điều hướng thường dễ dự đoán.
- Người dùng có thể quay lại bằng Back.
- Không có cửa sổ con mới phải quản lý.
- Không có “opener của trang mới” phát sinh chỉ từ liên kết này.
- Không cần chú thích “mở tab mới”.

**Không đồng nghĩa:** mọi liên kết cùng tab đều an toàn. Trang đích vẫn có thể chứa nội dung lừa đảo, URL có thể không tin cậy và việc điều hướng tới một đích không mong đợi vẫn là lỗi.

### 9.2. Mở ngữ cảnh mới nên là quyết định có chủ đích

~~~html
<p>
  Bạn có thể tiếp tục làm bài trên trang này.
  <a
    href="https://www.w3.org/WAI/tutorials/"
    target="_blank"
    rel="noopener">
    Mở hướng dẫn WAI (tab hoặc cửa sổ mới)
  </a>
  để tham khảo thêm.
</p>
~~~

Thay ngữ cảnh có thể khiến người dùng nghĩ Back sẽ đưa họ về trang ban đầu, trong khi trang ban đầu nằm ở tab/cửa sổ khác. Vì vậy, **thông báo trước trong nhãn hoặc mô tả liên kết** thường hữu ích.

W3C WAI có kỹ thuật tư vấn **G201** về cảnh báo khi mở cửa sổ mới. Đây là một **kỹ thuật gợi ý**, không phải yêu cầu rằng mọi link mở mới bắt buộc phải có đúng cụm “tab mới” mới đạt WCAG. Nội dung cần rõ ràng, nhất quán và có thể được tiếp cận bởi người dùng công nghệ hỗ trợ.

### 9.3. Đừng dùng `target="_blank"` như “một cách bảo vệ trang nguồn”

Việc mở ngoài tab **không tự thay thế**:

- Bảo vệ `window.opener`.
- Kiểm soát referrer.
- Kiểm tra URL do người dùng cung cấp.
- Xác thực redirect/callback.
- Bảo vệ khỏi trang đích độc hại.

Chọn `_blank` vì **luồng tương tác**, còn chọn chính sách `rel`/referrer vì **ranh giới bảo mật**.

## 10. HTML và khả năng tiếp cận: liên kết phải giúp người dùng hiểu hành động

### 10.1. Nhãn liên kết phải nói lên đích hoặc mục đích

Không tốt:

~~~html
<p>
  Tham khảo tài liệu về bảo mật liên kết:
  <a href="https://developer.mozilla.org/">Bấm vào đây</a>.
</p>
~~~

Nếu người dùng công nghệ hỗ trợ duyệt **danh sách các link** ngoài ngữ cảnh, “Bấm vào đây” ít thông tin.

Tốt hơn:

~~~html
<p>
  Tham khảo
  <a
    href="https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a"
    target="_blank"
    rel="noopener">
    tài liệu phần tử a của MDN (mở ngữ cảnh mới)
  </a>.
</p>
~~~

Tên liên kết giúp người dùng biết sẽ đến tài nguyên nào, còn phần bổ sung trong ngoặc cho biết tương tác sẽ chuyển ngữ cảnh.

### 10.2. Không chỉ dùng biểu tượng để báo “mở tab mới”

~~~html
<!-- Người nhìn bằng mắt có thể hiểu icon, nhưng tên link chưa đủ rõ. -->
<a href="https://example.org" target="_blank" rel="noopener">
  Tài liệu <span aria-hidden="true">↗</span>
</a>
~~~

Nếu dùng icon chỉ để trang trí, hãy giữ nhãn hoặc mô tả bằng chữ có ích:

~~~html
<a href="https://example.org" target="_blank" rel="noopener">
  Mở tài liệu tham khảo (tab hoặc cửa sổ mới)
  <span aria-hidden="true">↗</span>
</a>
~~~

Lưu ý: ký hiệu `↗` là gợi ý thị giác, **không phải từ khóa bảo mật**. Thêm icon không có tác dụng tương đương `noopener`.

### 10.3. Có thể dùng `aria-describedby` để tránh lặp văn bản dài

Khi nhiều liên kết mở mới, một mô tả chung có thể giảm sự lặp trên giao diện:

~~~html
<p id="ghi-chu-cua-so">
  Các liên kết được đánh dấu sẽ mở trong ngữ cảnh mới.
</p>

<ul>
  <li>
    <a
      href="https://www.w3.org/WAI/"
      target="_blank"
      rel="noopener"
      aria-describedby="ghi-chu-cua-so">
      Hướng dẫn WAI
    </a>
  </li>
  <li>
    <a
      href="https://developer.mozilla.org/"
      target="_blank"
      rel="noopener"
      aria-describedby="ghi-chu-cua-so">
      Tài liệu MDN
    </a>
  </li>
</ul>
~~~

Mô tả là văn bản **có sẵn trong DOM** và có thể được công bố như phần bổ sung của liên kết khi công nghệ hỗ trợ phù hợp. Kiểm thử thực tế để bảo đảm người dùng không bị nghe nội dung dài lặp lại quá mức.

### 10.4. `title` không đủ làm cảnh báo duy nhất

~~~html
<a
  href="https://example.org"
  target="_blank"
  rel="noopener"
  title="Mở tab mới">
  Xem tại đây
</a>
~~~

Tooltip `title` không phải phương tiện đáng tin để truyền toàn bộ cảnh báo tới người dùng cảm ứng, bàn phím hay mọi công nghệ hỗ trợ. Hãy dùng **nhãn rõ ràng** và mô tả liên kết có mặt trong nội dung.

### 10.5. Đừng vô hiệu hóa cách mở tab do người dùng tự chọn

Người dùng có thể:

- Nhấn Ctrl/Cmd + click.
- Dùng chuột giữa.
- Mở link trong tab mới từ menu ngữ cảnh.
- Dùng Back/Forward theo thói quen.

Trừ khi chức năng thật sự cần, đừng chặn mặc định mọi click bằng JavaScript và thay bằng `window.open()`. Link HTML native thường cho người dùng quyền kiểm soát tốt hơn.

### 10.6. Tình huống không cần ép mở mới

Một website có danh sách bài trong cùng chương:

~~~html
<nav aria-label="Các bài trong chương">
  <ul>
    <li><a href="/bai-hoc/1">Giới thiệu HTML</a></li>
    <li><a href="/bai-hoc/2">Liên kết và URL</a></li>
    <li><a href="/bai-hoc/3">Biểu mẫu cơ bản</a></li>
  </ul>
</nav>
~~~

Đây thường là ví dụ tốt để **không thêm `target="_blank"`**. Người dùng vẫn có thể mở tab riêng theo thao tác của mình.

## 11. JavaScript `window.open()` và quan hệ với `rel`

Một link HTML thực sự có nhiều ưu điểm: có `href`, tên truy cập, hoạt động không cần JavaScript và tương tác phù hợp với bàn phím. Tuy nhiên, một số ứng dụng còn dùng API:

~~~js
window.open(url, target, windowFeatures);
~~~

Không nên xem API này là cách “tương đương hoàn toàn” với một anchor trong mọi trường hợp.

### 11.1. Khi cần mở có chủ đích bằng JavaScript

Giả sử một chức năng chỉ được kích hoạt bằng thao tác người dùng:

~~~html
<button id="mo-tai-lieu" type="button">
  Mở tài liệu tham khảo
</button>
~~~

~~~js
const nut = document.getElementById("mo-tai-lieu");

nut.addEventListener("click", () => {
  window.open(
    "https://example.org/huong-dan",
    "_blank",
    "noopener,noreferrer"
  );
});
~~~

Danh sách `windowFeatures` có `noopener` và `noreferrer`; trong ngữ cảnh hỗ trợ, nó yêu cầu mở mà không có opener và không gửi referrer.

**Giới hạn:**

- Trình duyệt có thể chặn popup theo thiết lập hoặc thiếu **user activation** phù hợp.
- Khi dùng `noopener`, giá trị trả về của `window.open()` có thể là `null` **ngay cả khi cửa sổ mở thành công** theo ngữ nghĩa API/implementation. Không dùng `null` như bằng chứng duy nhất rằng popup bị chặn.
- Nút trên **không có hành vi nền tảng nếu JS tắt**. Nếu chỉ cần mở một URL cố định, nên ưu tiên link HTML bên dưới.

### 11.2. Phương án HTML thường tốt hơn

~~~html
<a
  href="https://example.org/huong-dan"
  target="_blank"
  rel="noopener noreferrer">
  Mở tài liệu tham khảo (ngữ cảnh mới)
</a>
~~~

Ngay khi CSS/JS lỗi, người dùng vẫn có thể kích hoạt liên kết. Không phải tạo cửa sổ bằng mã.

### 11.3. Tránh mở cửa sổ ngoài thao tác người dùng

Không tốt:

~~~js
// Dễ bị chặn và tạo trải nghiệm bất ngờ nếu tự chạy lúc trang tải.
window.open("https://example.org", "_blank");
~~~

trong top-level script tự chạy hoặc sau một request bất đồng bộ không còn user activation phù hợp.

Nếu người dùng phải tự quyết định, đưa một anchor có `href` hợp lệ và để họ lựa chọn.

### 11.4. Đừng mở với `opener` rồi mới cố “xóa”

Một mẫu yếu:

~~~js
const moi = window.open("https://example.org", "_blank");
if (moi) {
  moi.opener = null;
}
~~~

Việc tạo ngữ cảnh có opener rồi mới cố cắt quan hệ **không phải lựa chọn mặc định tốt**. Có thể có khoảng thời gian hoặc giới hạn truy cập khiến cách làm không đảm bảo như mong đợi, và còn khác nhau theo chính sách.

Ưu tiên yêu cầu `noopener` **ngay trong lệnh mở**:

~~~js
window.open("https://example.org", "_blank", "noopener");
~~~

hoặc tốt hơn là dùng anchor native với `rel="noopener"`.

### 11.5. Nếu workflow thật sự cần giao tiếp giữa các cửa sổ

Một số tích hợp (ví dụ luồng xác thực hoặc thanh toán) có thể được thiết kế quanh popup/callback. Trong trường hợp này:

- `rel="opener"` hoặc quan hệ do `window.open()` tạo phải là **quyết định có chủ đích**.
- Cần hiểu Same-Origin Policy và chính sách COOP của cả hai phía.
- Nếu sử dụng `postMessage`, phải kiểm tra chính xác `event.origin`, `event.source` khi phù hợp và định dạng thông điệp.
- Không truyền access token, mật khẩu hoặc dữ liệu nhạy cảm một cách tùy tiện qua URL, global variable hoặc wildcard target origin.
- Không giả định popup luôn mở được trên mọi thiết bị/trình duyệt.
- Cần đường phục hồi khi người dùng đóng popup, từ chối quyền hoặc mạng thất bại.

Ví dụ nhận message để giải thích **kiểm tra origin**, không phải hệ thống xác thực hoàn chỉnh:

~~~js
const TRUSTED_ORIGIN = "https://auth.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== TRUSTED_ORIGIN) {
    return;
  }

  const data = event.data;
  if (
    !data ||
    typeof data !== "object" ||
    data.type !== "AUTH_FLOW_STATUS"
  ) {
    return;
  }

  // Chỉ cập nhật trạng thái UI; không đăng nhập dựa vào
  // một thông điệp chưa được backend xác thực.
  console.log("Tích hợp báo trạng thái:", data.type);
});
~~~

**Quan trọng:** origin kiểm tra ở trên là giả định minh họa; một workflow thật cần giao thức, phiên, nonce/state, callback và xác minh ở server. Kiểm tra `event.origin` **không thay thế xác thực người dùng**.

### 11.6. Khi JavaScript bị chặn

Nếu toàn bộ chức năng mở tài liệu được đặt sau `onclick`, người dùng có thể không đến được URL. Một anchor có `href` thật là **fallback đơn giản nhất**, không cần cơ chế phát hiện script.

## 12. URL bên ngoài và dữ liệu không tin cậy: bảo vệ opener chưa đủ

Cho người dùng hoặc hệ thống bên ngoài cung cấp một URL là một **ranh giới tin cậy riêng**.

### 12.1. Không đưa chuỗi URL tùy ý vào `href`

Ví dụ thiếu kiểm soát:

~~~js
// duongDan lấy từ dữ liệu bên ngoài chưa kiểm tra.
link.href = duongDan;
~~~

Nếu ứng dụng nhận một scheme không mong muốn hoặc redirect tới trang giả mạo, việc dùng `rel="noopener"` **không tự xác thực nội dung URL**.

### 12.2. Khi chỉ cho phép một nguồn tài liệu cố định

Ví dụ ứng dụng chỉ cho phép tài liệu từ một origin đã biết:

~~~js
function chuanHoaTaiLieu(value) {
  const url = new URL(value);
  const ALLOWED_ORIGIN = "https://docs.example.test";

  if (
    url.protocol !== "https:" ||
    url.origin !== ALLOWED_ORIGIN ||
    url.username ||
    url.password
  ) {
    throw new Error("Đường dẫn tài liệu không được chấp nhận");
  }

  return url.href;
}

const link = document.createElement("a");
link.href = chuanHoaTaiLieu("https://docs.example.test/html");
link.target = "_blank";
link.rel = "noopener";
link.textContent = "Đọc tài liệu (mở ngữ cảnh mới)";
~~~

Điểm tốt của mẫu:

- Dùng bộ phân tích URL thay vì kiểm tra tiền tố chuỗi thô.
- Chỉ cho phép scheme HTTPS và origin cụ thể.
- Không tự chấp nhận username/password nhúng trong URL.
- Gán URL và tên link qua DOM API; không nối HTML từ dữ liệu không tin cậy.

**Giới hạn:** đây chỉ là **ví dụ allowlist ở client**, không thay việc kiểm soát URL/redirect ở server. Nếu origin được phép có redirect tới nơi khác, URL cuối còn phụ thuộc chính sách của máy chủ đó. `docs.example.test` là tên minh họa; cần thay bằng origin thật do ứng dụng kiểm soát.

### 12.3. Vì sao kiểm tra bằng `startsWith()` dễ sai?

Không an toàn nếu chỉ làm:

~~~js
if (value.startsWith("https://docs.example.test")) {
  // Cho rằng URL chắc chắn thuộc docs.example.test.
}
~~~

Một chuỗi có hostname khác nhưng mở đầu bằng những ký tự đó vẫn có thể đánh lừa kiểm tra tiền tố. Hãy dùng `new URL()` và so sánh chính xác `origin` hoặc `hostname` theo chính sách.

### 12.4. Scheme `javascript:` và `data:` không phải website HTTPS bình thường

Đối với một danh sách link bên ngoài do người dùng cung cấp, nên xác định rõ scheme nào được phép. Nếu chỉ cần website, thường giới hạn vào `https:` (hoặc `http:` khi ứng dụng có lý do hỗ trợ).

Không coi một giá trị `href` bất kỳ là an toàn chỉ vì nó được đặt trên thẻ `<a>`. Quy tắc này áp dụng cả khi có `target="_blank"`, `noopener` hoặc `noreferrer`.

### 12.5. HTTPS là cần thiết nhưng không xác minh toàn bộ đích

~~~html
<a href="https://example.org" rel="noopener">Tài liệu</a>
~~~

HTTPS bảo vệ truyền tải giữa trình duyệt và host tương ứng theo mô hình TLS; nó **không khẳng định nội dung trên host là trung thực**, không tự xác thực lời quảng cáo của trang đích và không thay kiểm tra redirect.

Người dùng vẫn có thể bị dẫn tới một website giả mạo được phục vụ qua HTTPS.

### 12.6. Không dùng link GET cho thao tác thay đổi dữ liệu nhạy cảm

Ví dụ không nên thiết kế:

~~~html
<!-- Đừng dùng GET navigation làm thao tác xóa tài nguyên. -->
<a href="/xoa-tai-khoan">Xóa tài khoản</a>
~~~

Các liên kết có thể được trình duyệt, bot, previewer hoặc người dùng kích hoạt theo nhiều cách. Hành động thay đổi trạng thái quan trọng phải có **giao thức server phù hợp**, xác thực, phân quyền, CSRF protection và xác nhận người dùng khi cần.

Một biểu mẫu POST có thể là lựa chọn phù hợp:

~~~html
<form action="/tai-khoan/xoa" method="post">
  <p>Bạn có chắc muốn yêu cầu xóa tài khoản?</p>
  <button type="submit">Gửi yêu cầu xóa</button>
</form>
~~~

**Không đủ chỉ đổi GET thành POST.** Backend phải thực thi phân quyền, chống CSRF và kiểm tra trạng thái; URL/biểu mẫu trên chỉ minh họa và không tự có dịch vụ xử lý.

### 12.7. Link đến trang không tin cậy có thể vẫn gây vấn đề khác

Ngay cả khi opener bị tách và referrer không gửi, trang đích vẫn có thể:

- Hiển thị trang đăng nhập giả.
- Yêu cầu người dùng tải tệp nguy hiểm.
- Theo dõi lượt truy cập trong phạm vi được phép.
- Tạo redirect hoặc nội dung gây hiểu nhầm.

Rủi ro của nội dung bên thứ ba cần quản lý qua chính sách sản phẩm, kiểm duyệt/link reputation khi phù hợp, cảnh báo rõ và hướng dẫn người dùng — **không chỉ qua một thuộc tính HTML**.

## 13. COOP là ranh giới khác với `rel="noopener"`

**Cross-Origin-Opener-Policy (COOP)** là một **HTTP response header** có thể kiểm soát quan hệ giữa các tài liệu top-level thông qua **browsing context groups**.

Ví dụ header:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

Ở cấu hình phù hợp, tài liệu có thể được tách sang browsing context group khác khi điều hướng/mở trang, giúp cắt những tham chiếu không mong muốn giữa các cửa sổ và hỗ trợ một số biện pháp cô lập.

### 13.1. Vì sao COOP không phải `rel`?

| Cơ chế | Nơi thiết lập | Phạm vi ý nghĩa |
| --- | --- | --- |
| `rel="noopener"` | Trên một liên kết/form liên quan | Ngăn trao opener trong điều hướng/ngữ cảnh mới đó. |
| `rel="noreferrer"` | Trên liên kết/form liên quan | Ngăn referrer và có hiệu ứng noopener. |
| `referrerpolicy` | Trên liên kết hoặc chính sách trang | Kiểm soát lượng referrer được gửi. |
| HTTP `Cross-Origin-Opener-Policy` | Phản hồi của tài liệu | Kiểm soát phân nhóm/cô lập ngữ cảnh top-level theo policy của tài liệu và tài liệu liên quan. |

Một trang có thể dùng **cả hai lớp bảo vệ**: link không trao opener, còn server dùng COOP theo nhu cầu cô lập. Không nên coi COOP là lý do **bỏ đánh giá** thuộc tính link.

### 13.2. COOP có thể ảnh hưởng workflow popup hợp pháp

Một workflow cần cửa sổ đăng nhập/thanh toán trả kết quả qua tham chiếu cửa sổ có thể bị ảnh hưởng bởi policy COOP. Các giá trị như `same-origin`, `same-origin-allow-popups` và `noopener-allow-popups` có mục đích khác nhau; cách hoạt động phụ thuộc policy **của cả hai tài liệu** và cách mở.

**Không tùy tiện chọn một giá trị COOP chỉ vì tên nghe an toàn.** Khi cần tương tác giữa cửa sổ:

1. Xác định rõ yêu cầu giao thức.
2. Rà HTTP headers của cả hai bên.
3. Kiểm tra đối tượng `window.opener`/handle trong từng trạng thái.
4. Kiểm tra popup trên trình duyệt mục tiêu.
5. Giữ đường fallback phù hợp nếu popup hoặc giao tiếp thất bại.

### 13.3. COOP không cho phép đọc cross-origin DOM

COOP là một cơ chế **cô lập quan hệ và browsing context groups**, không phải cách cấp quyền đọc DOM của origin khác. Dù bạn chọn giá trị nào, vẫn cần tôn trọng Same-Origin Policy và kiểm tra nguồn message.

### 13.4. Không thể bật COOP đầy đủ chỉ bằng một `rel` trong HTML

Vì là response header, COOP thuộc cấu hình **máy chủ/phản hồi tài liệu**. Một đoạn HTML tĩnh không thể đơn giản gắn `rel="coop"` vào link rồi tạo cùng cơ chế.

### 13.5. Khi nào cần học sâu COOP?

Khi ứng dụng:

- Có workflow popup đăng nhập/thanh toán.
- Có nhiều tài liệu top-level cần tách nhau rõ.
- Xây dựng chiến lược cross-origin isolation/XS-Leaks protection.
- Có một số quyền hoặc API liên quan tới cross-origin isolation.

Đây là tầng kiến trúc sâu hơn bài học liên kết. Với một trang nội dung thông thường, **bắt đầu từ các link HTML đúng ngữ nghĩa với chính sách opener/referrer rõ**.

## 14. Ví dụ HTML hoàn chỉnh: trang tài liệu có liên kết nội bộ và bên ngoài

Ví dụ sau cố ý **không cần JavaScript**. Khi lưu thành một tệp `.html`, các liên kết fragment trong tài liệu vẫn hoạt động; liên kết tới tài liệu ngoài cần kết nối mạng và phụ thuộc URL đích thực sự phục vụ nội dung.

Nó minh họa:

1. Ngữ cảnh hiện tại cho điều hướng nội bộ.
2. `target="_blank" rel="noopener"` cho tài liệu tham khảo.
3. `target="_blank" rel="noopener noreferrer"` cho đường dẫn chủ động không gửi referrer.
4. Tên link có thông báo mở ngữ cảnh mới.
5. Một `<details>` hoạt động không cần JS.
6. CSS có thể mất nhưng cấu trúc HTML, liên kết, tên và quan hệ `rel` vẫn có.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Ví dụ liên kết HTML bảo vệ opener và referrer.">
    <title>Liên kết an toàn trong HTML</title>
    <style>
      body {
        font-family: system-ui, sans-serif;
        line-height: 1.6;
        max-width: 56rem;
        margin-inline: auto;
        padding: 1rem;
      }

      nav ul {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
        padding-inline-start: 1.5rem;
      }

      article, aside {
        margin-block: 1.5rem;
      }

      code {
        overflow-wrap: anywhere;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <header id="dau-trang">
      <a href="#noi-dung">Bỏ qua điều hướng</a>

      <p>Học HTML</p>

      <nav aria-label="Điều hướng trong bài">
        <ul>
          <li><a href="#co-ban">Liên kết cơ bản</a></li>
          <li><a href="#bao-ve">Bảo vệ ngữ cảnh mới</a></li>
          <li><a href="#cau-hoi">Câu hỏi thường gặp</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Liên kết mở trang khác</h1>
      <p>
        Hãy chọn liên kết theo mục đích:
        điều hướng trong trang, mở tài liệu tham khảo
        hoặc chủ động hạn chế thông tin referrer.
      </p>

      <article id="co-ban">
        <h2>1. Liên kết cơ bản</h2>
        <p>
          Liên kết sau đưa bạn đến phần câu hỏi
          ngay trong tài liệu hiện tại:
          <a href="#cau-hoi">Đến câu hỏi thường gặp</a>.
        </p>
        <p>
          Không cần mở tab mới chỉ để đi tới một
          phần khác của cùng trang.
        </p>
      </article>

      <article id="bao-ve">
        <h2>2. Mở tài liệu ngoài với chính sách rõ</h2>

        <h3>Giữ thông tin referrer theo chính sách</h3>
        <p>
          <a
            href="https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a"
            target="_blank"
            rel="noopener">
            Mở tài liệu phần tử a trên MDN (tab/cửa sổ mới)
          </a>
        </p>
        <p>
          <code>noopener</code> tách opener.
          Referrer vẫn tuân theo chính sách đang áp dụng.
        </p>

        <h3>Chủ động không gửi referrer</h3>
        <p>
          <a
            href="https://www.w3.org/WAI/tutorials/"
            target="_blank"
            rel="noopener noreferrer">
            Mở hướng dẫn W3C WAI
            (tab/cửa sổ mới, không gửi referrer)
          </a>
        </p>
        <p>
          <code>noreferrer</code> ngăn truyền thông tin nguồn
          qua cơ chế referrer và cũng có hiệu ứng
          <code>noopener</code>.
        </p>

        <h3>Điều hướng cùng ngữ cảnh</h3>
        <p>
          Bạn có thể
          <a href="#cau-hoi">tiếp tục xem phần câu hỏi</a>
          mà không cần tạo cửa sổ mới.
        </p>
      </article>

      <aside aria-labelledby="luu-y-heading">
        <h2 id="luu-y-heading">Ghi nhớ</h2>
        <p>
          Thuộc tính <code>rel</code> không xác minh
          nội dung trên website đích. Hãy kiểm tra URL,
          nguồn tài liệu và cảnh báo tải tệp khi cần.
        </p>
      </aside>

      <section id="cau-hoi" aria-labelledby="faq-heading">
        <h2 id="faq-heading">3. Câu hỏi thường gặp</h2>

        <details>
          <summary>Mọi liên kết ngoài có cần mở tab mới không?</summary>
          <p>
            Không. Chỉ mở ngữ cảnh mới khi luồng người dùng
            thật sự cần. Liên kết thông thường đã có thể dùng
            nút Back hoặc mở tab theo lựa chọn của người dùng.
          </p>
        </details>

        <details>
          <summary>noopener có đồng nghĩa noreferrer không?</summary>
          <p>
            Không. noopener tách quan hệ opener.
            noreferrer ngăn gửi referrer và đồng thời
            mang hiệu ứng noopener khi phù hợp.
          </p>
        </details>

        <details>
          <summary>JavaScript bị chặn thì còn mở link được không?</summary>
          <p>
            Có, nếu liên kết dùng href thực và người dùng
            có thể kích hoạt nó theo cơ chế HTML của trình duyệt.
          </p>
        </details>
      </section>
    </main>

    <footer>
      <a href="#dau-trang">Quay lại đầu trang</a>
    </footer>
  </body>
</html>
~~~

### 14.1. Khi người dùng không có JavaScript

Không có mã JS nào bắt buộc để mở các liên kết. Việc dùng `<a href>` cho điều hướng và `<details>` cho phần giải thích giúp trang **hoạt động trực tiếp bằng HTML**.

Khi một link ngoài không tải được, nguyên nhân có thể là mạng hoặc website đích; việc có `noopener` **không bảo đảm website đích luôn khả dụng**. Tuy nhiên người dùng vẫn có thể quay lại và tiếp tục đọc trang học.

### 14.2. Khi CSS bị chặn

Tất cả heading, danh sách, link, mô tả cảnh báo, `details` và footer vẫn có trong DOM theo trình tự có ý nghĩa.

Đặc biệt:

- `target` không phụ thuộc class CSS.
- `rel` không phụ thuộc kiểu chữ hoặc icon.
- Nút focus mặc định và hành vi bàn phím của anchor vẫn là cơ chế native (cách vẽ focus có thể khác khi stylesheet mất).

### 14.3. Khi trang tham khảo được mở

Người dùng có thể chuyển sang tab/cửa sổ mới. Với liên kết đầu:

- Opener bị tách.
- Referrer được quyết định theo chính sách hiện hành.

Với liên kết thứ hai:

- Opener bị tách.
- Referrer bị yêu cầu không gửi.

Người dùng phải quay lại **ngữ cảnh ban đầu** thay vì mặc định dùng Back trong ngữ cảnh mới — vì vậy nhãn đã báo trước việc mở mới.

### 14.4. Tại sao không dùng `onclick="window.open(...)"`?

Liên kết đến một URL đã biết **không cần script**. Dùng `onclick` sẽ làm mất fallback native, có thêm vấn đề popup-blocker và tự tạo nghĩa vụ quản lý focus/ngữ cảnh.

Nếu giao diện cần một hành động phức tạp trước khi điều hướng, cân nhắc vẫn giữ `href` làm fallback và chỉ tăng cường khi mã thật sự khởi tạo được.

### 14.5. Những việc ví dụ **không** chứng minh

Tệp HTML tự chứa trên không thể:

- Đo chính xác header `Referer` mà website ngoài nhận được trong mọi trình duyệt.
- Đọc `window.opener` của một website bên ngoài do bạn không kiểm soát.
- Kiểm tra hoàn chỉnh COOP/redirect của máy chủ website đích.
- Bảo đảm trang đích tuyệt đối không có mã hoặc nội dung nguy hiểm.

Muốn kiểm tra các chi tiết này, cần **một môi trường thí nghiệm có hai tài liệu/endpoint bạn kiểm soát**, xem hướng dẫn ở mục kế tiếp.

## 15. Phòng thí nghiệm an toàn: kiểm tra `window.opener` với hai trang do bạn kiểm soát

Phần này mô tả một **bài kiểm tra có thể tự triển khai trong môi trường phát triển**; không thực hiện trên website của người khác. Hai tệp `a.html` và `b.html` bên dưới là **mẫu nội dung**; chúng **không được tạo tự động** bởi bài học.

### 15.1. Trang A — tạo ba liên kết với ba policy

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>A — Trang nguồn</title>
  </head>
  <body>
    <h1>Trang A</h1>
    <p>Chọn từng trường hợp để mở trang B.</p>

    <ul>
      <li>
        <a href="/b.html" target="_blank" rel="noopener">
          B — không có opener
        </a>
      </li>
      <li>
        <a href="/b.html" target="_blank" rel="noreferrer">
          B — không có referrer và opener
        </a>
      </li>
      <li>
        <a href="/b.html" target="_blank" rel="opener">
          B — yêu cầu opener (chỉ để thí nghiệm)
        </a>
      </li>
    </ul>
  </body>
</html>
~~~

### 15.2. Trang B — chỉ hiển thị thông tin, không điều khiển trang A

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>B — Trang đích</title>
  </head>
  <body>
    <h1>Trang B</h1>
    <p id="opener-status">Đang kiểm tra opener.</p>
    <p id="referrer-status">Đang kiểm tra referrer.</p>

    <script>
      document.getElementById("opener-status").textContent =
        "Có opener? " + (window.opener !== null);

      document.getElementById("referrer-status").textContent =
        "document.referrer: " +
        (document.referrer || "(rỗng)");
    </script>
  </body>
</html>
~~~

**Phần kiểm tra chỉ đọc và hiển thị dữ liệu.** Nó không điều hướng, sửa DOM hoặc truy cập trang A. Dùng cách này để tránh biến bài học thành một demo giả mạo/phá ngữ cảnh.

### 15.3. Cách chạy đúng để tránh suy luận từ `file://`

Phục vụ cả hai tệp trên **cùng một origin HTTPS hoặc localhost test server** mà bạn kiểm soát. Ví dụ URL giả định:

~~~text
http://localhost:8080/a.html
http://localhost:8080/b.html
~~~

Bạn cần một server cục bộ đã được cấu hình để phục vụ đúng hai tệp đó; đoạn URL trên không tự khởi động server. Nếu môi trường của bạn dùng cổng khác, điều chỉnh URL tương ứng.

**Không dùng** một website bên ngoài ngẫu nhiên để “kiểm tra opener” bằng cách yêu cầu nó chạy đoạn mã bạn cung cấp.

### 15.4. Dự đoán kết quả

| Link từ A sang B | `window.opener !== null` ở B | `document.referrer` ở B |
| --- | --- | --- |
| `rel="noopener"` | `false` theo cơ chế | Có thể có URL nguồn theo referrer policy |
| `rel="noreferrer"` | `false` | Thường là chuỗi rỗng |
| `rel="opener"` | Có thể là `true` nếu policy cho phép | Theo referrer policy |

Với `rel="opener"`, nếu kết quả khác dự kiến, cần xem **COOP**, cờ hỗ trợ, chính sách và môi trường trình duyệt trước khi kết luận demo sai.

### 15.5. Vì sao `document.referrer` không phải toàn bộ yêu cầu HTTP?

`document.referrer` là thông tin trang đích nhìn thấy theo cách browser cung cấp. Để xác minh chính xác header `Referer` trong request, nên dùng **DevTools Network với Preserve log** hoặc **log của server do bạn kiểm soát**.

Không có lý do dùng một máy chủ bên thứ ba chỉ để thu thập URL nguồn của người học.

### 15.6. Thêm một trường hợp hiện đại: bỏ `rel` trên `_blank`

Một link thử khác:

~~~html
<a href="/b.html" target="_blank">
  B — target blank, không ghi rel
</a>
~~~

Theo HTML hiện đại, `_blank` **ngầm xử lý như noopener**. Trong môi trường trình duyệt tuân chuẩn, kết quả `window.opener` ở B dự kiến là `null`, không phải một rủi ro mặc định chỉ vì thiếu văn bản `rel="noopener"` trong source.

### 15.7. Thử trên ngữ cảnh tên riêng và điều chỉnh kỳ vọng

Nếu link có `target="hoTro" rel="noopener"`, hành vi xử lý tên đích đối với việc tạo ngữ cảnh mới có thể giống `_blank` như quy tắc đã trình bày. Không nên suy rằng nó **luôn** tìm lại cửa sổ tên `hoTro` bất kể policy.

Nếu thực sự cần tái sử dụng cửa sổ, đây là một workflow đặc biệt phải thiết kế tách biệt, không phải kiểu mặc định cho mọi link ngoài.

### 15.8. Nếu JS bị tắt, ta kiểm tra bằng gì?

Trang B ở trên dùng JavaScript để **hiển thị kết quả**. Khi scripting disabled, hai đoạn trạng thái sẽ không được cập nhật. Điều này **không ngăn các liên kết HTML từ A mở B**, nhưng không có dữ liệu JS để đọc `window.opener`.

Không coi việc không thấy kết quả là bằng chứng “opener đã tách”. Có thể dùng DevTools và công cụ kiểm thử được thiết kế riêng nếu cần quan sát cơ chế khi scripting disabled; việc đo quan hệ opener bằng mã tự chạy **đòi hỏi scripting ở trang kiểm thử**.

## 16. Kiểm thử referrer bằng môi trường phát triển

Để so sánh `noopener` và `noreferrer`, dùng một server/endpoint mà bạn **kiểm soát** và không ghi dữ liệu nhạy cảm. Có thể thử với:

~~~html
<a
  href="/nhan-lien-ket"
  target="_blank"
  rel="noopener">
  Thử chính sách opener
</a>

<a
  href="/nhan-lien-ket"
  target="_blank"
  rel="noreferrer">
  Thử không gửi referrer
</a>

<a
  href="/nhan-lien-ket"
  target="_blank"
  rel="noopener"
  referrerpolicy="no-referrer">
  Thử policy no-referrer
</a>
~~~

Đảm bảo URL `/nhan-lien-ket` trả về **trang HTML hợp lệ** trong server thí nghiệm. Nếu endpoint không tồn tại, lỗi 404 là lỗi triển khai demo, không phải bằng chứng một policy đã hoạt động.

### 16.1. Các bước kiểm tra

1. Mở trang nguồn bằng HTTPS hoặc localhost server test.
2. Mở DevTools và chọn **Network**.
3. Bật **Preserve log** để giữ request sau điều hướng theo tính năng công cụ.
4. Kích hoạt link thứ nhất; kiểm tra request tới `/nhan-lien-ket` và header `Referer` nếu có.
5. Quay lại trang nguồn; kích hoạt link thứ hai.
6. So sánh header. Khi `noreferrer` có hiệu lực, request mới không nên chứa `Referer`.
7. Thử link thứ ba với `referrerpolicy="no-referrer"`.
8. Kiểm tra thêm `document.referrer` tại trang đích nếu bạn kiểm soát nó.

### 16.2. Vì sao nên thử cùng origin và khác origin?

Chính sách `strict-origin-when-cross-origin` không gửi cùng lượng referrer cho mọi trường hợp. Trong bài thực hành, có thể kiểm tra riêng:

- Cùng origin HTTPS→HTTPS.
- Khác origin nhưng HTTPS→HTTPS.
- HTTPS→HTTP khi có môi trường test phù hợp và không truyền dữ liệu thật.

**Không cần** dựng một endpoint HTTP không an toàn chỉ để đạt mục tiêu học tập; có thể bắt đầu bằng hai origin HTTPS kiểm soát và đối chiếu bảng chính sách theo đặc tả.

### 16.3. Chú ý redirect

Nếu `/nhan-lien-ket` redirect tiếp tới URL khác, lượng thông tin được gửi ở từng chặng phải được kiểm tra theo **chính sách có hiệu lực và thuật toán của trình duyệt**. Đừng đọc mỗi header của request cuối rồi kết luận đầy đủ về mọi chặng.

### 16.4. Chú ý cache và môi trường công cụ

Một request có thể được phục vụ từ cache hoặc service worker. Điều đó làm cách Network biểu diễn request/response khác với một lần tải mạng hoàn toàn mới. Nếu cần so sánh, giữ các biến còn lại giống nhau và nêu rõ cache/service worker đang hoạt động hay không.

### 16.5. Không dùng dữ liệu thật trong thí nghiệm

Tránh thử bằng URL có:

- Token đăng nhập.
- Dữ liệu tài khoản cá nhân.
- Mã thanh toán hoặc phiên hoạt động.
- Thông tin học viên chưa được phép chia sẻ.

Dùng các URL mô phỏng và tài khoản test. Referrer test là phép kiểm tra **chính sách truyền dữ liệu**, không phải lý do thu thập thông tin nhạy cảm.

## 17. Ma trận kiểm thử: liên kết, opener, referrer và khả năng chịu lỗi

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| SEC-01 | `<a href="/bai">` không có `target` | Điều hướng theo ngữ cảnh hiện tại; không yêu cầu cửa sổ mới. |
| SEC-02 | `target="_self"` | Điều hướng cùng ngữ cảnh. |
| SEC-03 | `target="_blank"` không ghi `rel` | Theo chuẩn hiện đại, mang hiệu ứng noopener ngầm định. |
| SEC-04 | `target="_blank" rel="noopener"` | Trang mới không có opener về trang nguồn. |
| SEC-05 | `target="_blank" rel="noreferrer"` | Không trao opener; không gửi referrer. |
| SEC-06 | `rel="noopener noreferrer"` | Tách opener và chủ động không gửi referrer. |
| SEC-07 | `rel="opener" target="_blank"` | Có chủ đích yêu cầu quan hệ opener; kiểm tra COOP/policy và tin cậy. |
| SEC-08 | `target="taiLieu" rel="noopener"` | Tên ngữ cảnh có thể được xử lý như `_blank` cho quyết định tạo mới. |
| SEC-09 | `target="_parent"` trong iframe | Điều hướng ngữ cảnh cha nếu được phép; sandbox vẫn có hiệu lực. |
| SEC-10 | `target="_top"` trong iframe | Không tự vượt qua chính sách điều hướng top-level. |
| SEC-11 | `rel="external"` mà không có token bảo vệ | Token ghi chú quan hệ ngoài; không tự là cơ chế noopener/noreferrer. |
| SEC-12 | `rel="nofollow"` | Không phải chính sách bảo vệ DOM/opener. |
| SEC-13 | `rel="ugc"` cho link từ bình luận | Ghi chú quan hệ UGC, không tự xác thực nội dung đích. |
| SEC-14 | `rel="sponsored"` | Ghi chú liên kết tài trợ, không chặn referrer/opener. |
| SEC-15 | `rel="noopener"` không có `noreferrer` | Referrer có thể vẫn được gửi theo policy. |
| SEC-16 | `referrerpolicy="no-referrer"` | Không gửi referrer; không dựa vào thuộc tính này để tạo noopener. |
| SEC-17 | `rel="noreferrer"` ở link cùng ngữ cảnh | Không gửi referrer khi điều hướng, dù không có cửa sổ mới. |
| SEC-18 | Policy `strict-origin-when-cross-origin`, cùng origin | Có thể gửi URL nguồn với path/query, không có fragment. |
| SEC-19 | Cùng policy, khác origin HTTPS→HTTPS | Chỉ gửi origin. |
| SEC-20 | Cùng policy, HTTPS→HTTP | Không gửi referrer. |
| SEC-21 | `referrerpolicy="same-origin"`, điều hướng cross-origin | Không gửi referrer. |
| SEC-22 | Mở từ URL có fragment | Fragment không được đưa vào header `Referer` theo chuẩn. |
| SEC-23 | `window.open(..., "noopener")` trong click | Yêu cầu mở không trao opener; popup có thể bị hạn chế. |
| SEC-24 | Gọi `window.open()` tự động khi tải trang | Có thể bị popup blocker chặn; không thay thế link native. |
| SEC-25 | Tạo link bằng JS từ chuỗi ngoài chưa kiểm tra | Cần kiểm soát scheme/origin và tên link, không chỉ thêm `noopener`. |
| SEC-26 | Kiểm tra URL bằng `startsWith()` | Phát hiện cách làm yếu; so sánh parsed origin chính xác hơn. |
| SEC-27 | `href` trỏ tới HTTPS nhưng website đích lừa đảo | `noopener` và HTTPS không xác thực tính trung thực của nội dung. |
| SEC-28 | Link mở tab mới không có mô tả | Nên cân nhắc thông báo người dùng; kiểm tra bàn phím và công nghệ hỗ trợ. |
| SEC-29 | Tắt JavaScript | Link native có `href` vẫn điều hướng; nút dùng JS-only thì không. |
| SEC-30 | Tắt CSS | Link/target/rel vẫn là ngữ nghĩa HTML; nhãn link vẫn đọc được. |
| SEC-31 | COOP `same-origin` trên tài liệu | Có thể tách browsing context group; kiểm tra policy của cả hai phía. |
| SEC-32 | Popup xác thực cần giao tiếp với opener | Phải thiết kế luồng tin cậy và fallback; không bật `opener` bừa bãi. |
| SEC-33 | Trang đích chỉ hiển thị kết quả `window.opener===null` | Kiểm tra bằng trang đích bạn kiểm soát và scripting đang bật. |
| SEC-34 | So sánh `document.referrer` và request `Referer` | Có liên quan nhưng cần Network/server logs để xác minh header thật. |
| SEC-35 | Link GET thực hiện xóa tài khoản | Lỗi thiết kế nghiệp vụ; cần server kiểm tra quyền/phương thức/CSRF. |
| SEC-36 | Trang nguồn bật `noreferrer` nhưng URL đích chứa mã nhạy cảm | Mã trong **URL đích** vẫn có thể lộ cho bên nhận; phải sửa thiết kế URL. |

### 17.1. Không chỉ kiểm tra HTML source

Một liên kết có thể được thay đổi bằng JavaScript sau khi parser tạo DOM:

~~~js
const link = document.querySelector("#tai-lieu");

console.log(link?.href);
console.log(link?.target);
console.log(link?.rel);
console.log(link?.referrerPolicy);
~~~

Vì vậy, khi phân tích một trang chạy thật, hãy xem cả:

- HTML ban đầu từ server.
- DOM cuối trong **Elements**.
- Các thuộc tính của anchor sau khi script xử lý.
- Chính sách HTTP/COOP/referrer từ **Network**.
- Hành vi thật của cửa sổ được mở và trải nghiệm người dùng.

### 17.2. Thử Tab, Enter và chuyển ngữ cảnh

Hãy dùng chỉ bàn phím:

1. Tab tới liên kết đầu tiên.
2. Kiểm tra tên/đích có thể hiểu và dấu hiệu focus nhìn thấy.
3. Nhấn Enter.
4. Nếu link mở ngữ cảnh mới, xác nhận cách quay lại trang nguồn.
5. Thử Shift+Tab khi đã quay về.
6. Kiểm tra các liên kết trong `details` khi nó mở hoặc đóng.
7. Tắt CSS và thử lại.
8. Tắt JavaScript và thử lại.

Chỉ đạt kết quả “link mở được” chưa đủ nếu người dùng không biết **đã mở ở đâu** hoặc không tìm được đường trở lại.

### 17.3. Kiểm thử policy hiện hành, không chỉ thuộc tính mong muốn

Một request đến đích có thể chịu ảnh hưởng từ:

- Chính sách referrer của tài liệu.
- `referrerpolicy` trên phần tử.
- `noreferrer` nếu có.
- Chính sách bảo mật và hành vi trình duyệt.
- Chuyển hướng và các bước mạng.
- COOP ở các tài liệu có liên quan.

Do đó, lời giải thích trong bài là **mô hình để dự đoán**; hãy kiểm chứng sản phẩm với môi trường mà bạn dự định hỗ trợ.

## 18. Những lỗi thường gặp và cách sửa

### Lỗi A — Tuyên bố thiếu `rel="noopener"` trên `_blank` là lỗ hổng chắc chắn

Đây là cách diễn đạt lỗi thời nếu áp vào mọi trình duyệt hiện đại. Chuẩn HTML hiện tại quy định **implicit noopener** cho `_blank` theo trường hợp áp dụng. Vẫn có thể viết `rel="noopener"` tường minh để thể hiện chính sách hoặc hỗ trợ môi trường cũ, nhưng không nên dạy người học một quy tắc tuyệt đối sai.

### Lỗi B — Gắn `noreferrer` khi chỉ muốn tách opener

~~~html
<a href="https://example.org" target="_blank" rel="noreferrer">
  Xem bài viết
</a>
~~~

Khi chỉ cần bảo vệ opener nhưng vẫn muốn referrer theo policy, dùng:

~~~html
<a href="https://example.org" target="_blank" rel="noopener">
  Xem bài viết (ngữ cảnh mới)
</a>
~~~

`noreferrer` không “tốt hơn trong mọi trường hợp”; nó thay đổi cách truyền thông tin nguồn.

### Lỗi C — Dùng `referrerpolicy="no-referrer"` rồi tuyên bố thuộc tính đó luôn tách opener

Đây là **cơ chế referrer**, không phải tên khác của `noopener`. Nếu link mở ngữ cảnh mới và muốn chính sách tường minh cả hai:

~~~html
<a
  href="https://example.org"
  target="_blank"
  rel="noopener"
  referrerpolicy="no-referrer">
  Mở trang
</a>
~~~

### Lỗi D — Dùng `rel="external"` thay `noopener`

~~~html
<a href="https://example.org" target="_blank" rel="external">
  Tài liệu ngoài
</a>
~~~

Token `external` mô tả quan hệ, không trực tiếp ngăn opener. Với `_blank` hiện đại, implicit noopener vẫn áp dụng **vì `_blank`**, không phải nhờ `external`.

### Lỗi E — Dùng `nofollow` để “chặn truy cập trang không tin cậy”

`nofollow` không phải URL filter, không thay popup policy, không ngăn click và không làm website đích biến mất. Muốn kiểm soát đích, cần xác thực/allowlist URL theo chính sách.

### Lỗi F — Gắn `rel="opener"` cho mọi link hỗ trợ

`opener` có thể tạo lại quan hệ mà bạn muốn tránh. Chỉ dùng khi ứng dụng thực sự cần tương tác giữa hai ngữ cảnh và đã rà kiến trúc, origin, COOP, callback và thông tin được trao đổi.

### Lỗi G — Nhầm “khác origin” với “khác site”

Hai subdomain hoặc hai cổng có thể khác origin. Không chọn quyền truy cập hay chính sách link chỉ bằng cách so một phần tên miền.

### Lỗi H — Nghĩ Same-Origin Policy cấm mọi thao tác qua opener

SOP hạn chế quyền đọc/ghi tùy ý xuyên origin, nhưng một số khả năng điều hướng opener vẫn có thể tồn tại. Đó là động cơ dùng `noopener` khi ngữ cảnh mới không cần quan hệ.

### Lỗi I — Coi `target="_blank"` luôn bắt buộc mở tab

Trình duyệt hoặc người dùng có thể chọn cửa sổ, tab hay cơ chế khác. Đừng viết logic cần một loại UI cụ thể mới hoạt động.

### Lỗi J — Để ngữ cảnh mới mở bất ngờ mà không giải thích

~~~html
<a href="https://example.org" target="_blank" rel="noopener">
  Bấm vào đây
</a>
~~~

Nên có nhãn cụ thể:

~~~html
<a href="https://example.org" target="_blank" rel="noopener">
  Xem tài liệu liên quan (mở ngữ cảnh mới)
</a>
~~~

### Lỗi K — Dùng biểu tượng CSS là thông tin duy nhất

Một icon xuất hiện từ `::after` hoặc background image có thể mất khi CSS lỗi và không luôn được công nghệ hỗ trợ đọc như bạn dự định. Hãy đặt thông tin quan trọng trong nội dung hoặc mô tả trợ năng có sẵn.

### Lỗi L — Dùng `onclick` và `href="#"` thay một URL thật

~~~html
<a href="#" onclick="window.open('/bai-hoc', '_blank')">
  Bài học
</a>
~~~

Không tốt khi JS lỗi, và cách mở popup có vấn đề riêng. Nếu chỉ cần điều hướng:

~~~html
<a href="/bai-hoc" target="_blank" rel="noopener">
  Mở bài học (ngữ cảnh mới)
</a>
~~~

### Lỗi M — Dùng kết quả `window.open() === null` làm bằng chứng chắc chắn popup bị chặn

Với tính năng `noopener`, giá trị trả về có thể là `null` ngay cả khi mở thành công tùy semantics/hỗ trợ. Không thiết kế trạng thái thành công/thất bại chỉ dựa vào một kết quả này.

### Lỗi N — Mở ngữ cảnh mới rồi mới cố xóa opener

Đừng ưu tiên mẫu tạo cửa sổ có opener trước rồi mới gán `opener = null`. Yêu cầu `noopener` ngay từ lệnh mở, hoặc dùng anchor native.

### Lỗi O — Coi `noreferrer` là phương tiện ẩn danh hoàn toàn

Nó không loại bỏ IP, cookie đích, nội dung URL đích hoặc thông tin do người dùng nhập. Chính sách riêng tư cần đánh giá nhiều kênh dữ liệu.

### Lỗi P — Đưa token vào query rồi nghĩ `noreferrer` giấu được mọi thứ

~~~text
https://doi-tac.example.test/tai-lieu?access_token=SECRET
~~~

Token trong **đường dẫn URL tới trang đích** vẫn được gửi tới chính đích và có thể xuất hiện ở log/hệ thống liên quan. `noreferrer` chỉ kiểm soát nguồn tham chiếu, không xóa query của URL đích.

### Lỗi Q — Tin rằng HTTPS chứng minh website không độc hại

HTTPS bảo vệ kênh truyền với host nhưng không xác nhận nội dung hoặc mục đích website. Link phishing vẫn có thể dùng HTTPS.

### Lỗi R — Kiểm tra `startsWith("https://trusted.example")` để xác thực đích

Kiểm tra chuỗi tiền tố có thể bị đánh lừa bởi hostname khác chứa cùng tiền tố. Dùng URL parser và allowlist origin chính xác, đồng thời rà redirect/callback ở server.

### Lỗi S — Dùng `target="_top"` để né sandbox

Ngữ cảnh bị sandbox vẫn chịu hạn chế tương ứng. `target` chọn đích điều hướng, không tự cấp quyền vượt qua chính sách.

### Lỗi T — Không kiểm tra popup của luồng đăng nhập

Một luồng nhiều cửa sổ có thể gặp COOP, popup blocking, lỗi callback hoặc đóng cửa sổ sớm. Phải thử các trạng thái thực tế và bảo đảm không bỏ người dùng ở trạng thái chờ không kết thúc.

### Lỗi U — Dùng link GET cho thao tác xóa/cập nhật dữ liệu

Link chỉ nên biểu thị điều hướng an toàn trong ngữ cảnh GET. Hành động có thay đổi trạng thái cần cơ chế server tương ứng, phương thức và chống CSRF phù hợp.

### Lỗi V — Chỉ kiểm thử `window.opener` bằng trang đích người khác

Không phải website nào cũng cho bạn chạy mã đo opener; không nên tự thêm mã vào tài liệu bên thứ ba để kiểm tra. Dùng hai trang **do bạn kiểm soát**.

### Lỗi W — Nhầm `Referrer-Policy` với header HTTP `Referer`

`Referrer-Policy` là **chỉ thị chính sách**. `Referer` là **header request** có thể gửi URL nguồn. Chúng liên quan nhưng khác vai trò và cách viết.

### Lỗi X — Kiểm tra tab mới nhưng không kiểm tra CSS/JS-disabled

Một liên kết chỉ có `onclick` hoặc nhãn chỉ sinh từ CSS có thể mất khả năng sử dụng khi tài nguyên lỗi. Giữ `href` và tên link trong HTML nền tảng; kiểm thử với trình duyệt thực tế.

## 19. Bài tập thực hành

### Bài A — Đọc chính xác một liên kết

Cho:

~~~html
<a
  href="https://example.org/huong-dan"
  target="_blank"
  rel="noopener">
  Xem hướng dẫn (mở ngữ cảnh mới)
</a>
~~~

Trả lời:

1. `href` quyết định điều gì?
2. `target="_blank"` có bảo đảm **luôn mở tab**, không bao giờ mở cửa sổ không?
3. `noopener` bảo vệ quan hệ nào?
4. Nó có tự ngăn gửi referrer không?
5. Nếu CSS và JavaScript không tải, liên kết có còn cơ chế điều hướng HTML không?

### Bài B — Xử lý phát biểu lỗi thời về `_blank`

Một đồng nghiệp nói:

> “Chỉ cần có `target="_blank"` mà không ghi `rel="noopener"` là chắc chắn có lỗ hổng reverse tabnabbing trên mọi trình duyệt.”

Hãy:

1. Xác định phần nào của phát biểu không còn chính xác theo chuẩn HTML hiện đại.
2. Giải thích **implicit noopener**.
3. Nêu lý do vẫn có thể dùng `rel="noopener"` tường minh.
4. Chỉ ra từ khóa có thể **yêu cầu tạo quan hệ opener**.
5. Đề xuất một thử nghiệm nhỏ trên hai trang do bạn kiểm soát.

### Bài C — Lựa chọn riêng tư hay giữ nguồn giới thiệu

Một trang hướng dẫn có hai liên kết:

- Liên kết **A**: đưa người đọc tới tài liệu tham khảo ngoài, sản phẩm muốn giữ referrer theo policy để đo nguồn truy cập.
- Liên kết **B**: đưa người đọc từ trang có tính riêng tư tới trang ngoài, sản phẩm chủ động muốn **không gửi referrer**.

Cả hai cần mở ngữ cảnh mới và không trao opener.

Hãy viết HTML cho từng liên kết và giải thích khi nào dùng `noopener`, `noreferrer`, hoặc kết hợp `noopener` với `referrerpolicy="no-referrer"`.

### Bài D — `rel="external"` có đủ không?

Cho:

~~~html
<a
  href="https://example.org"
  target="_blank"
  rel="external sponsored">
  Tài liệu nhà tài trợ
</a>
~~~

Hãy:

1. Giải thích tác dụng của `external` và `sponsored`.
2. Hai token này có trực tiếp cắt opener không?
3. Vì sao trên trình duyệt hiện đại liên kết vẫn có thể **không có opener**?
4. Nếu nhóm lập trình muốn chính sách tường minh, sửa `rel` ra sao?
5. Nếu trang này không có quan hệ tài trợ thật, nên làm gì với `sponsored`?

### Bài E — Referrer policy theo ba đích

Nguồn là:

~~~text
https://hoc.example.test/khoa-hoc/html?q=link#phan-2
~~~

Giả sử policy **`strict-origin-when-cross-origin`** có hiệu lực, không có override khác. Dự đoán referrer cho:

1. `https://hoc.example.test/bai-2`.
2. `https://docs.example.test/guide`.
3. `http://docs.example.test/guide`.

Giải thích fragment `#phan-2` có được gửi không, và vì sao **không thể suy ra kết quả này trong mọi cấu hình trình duyệt**.

### Bài F — Tách `noopener` và `noreferrer`

Cho:

~~~html
<a
  href="https://example.org"
  target="_blank"
  rel="noopener"
  referrerpolicy="no-referrer">
  Xem tài liệu
</a>
~~~

Hãy:

1. Chỉ rõ cơ chế nào xử lý opener.
2. Cơ chế nào xử lý referrer.
3. Nếu đổi `referrerpolicy="no-referrer"` thành `rel="noreferrer"`, còn cần `noopener` để đạt hiệu ứng tương ứng không?
4. Có nên thêm `noreferrer` vào mọi liên kết chỉ để “chắc chắn an toàn” không?

### Bài G — Cải thiện tên liên kết cho khả năng tiếp cận

Giao diện:

~~~html
<a href="https://developer.mozilla.org" target="_blank" rel="noopener">
  Bấm vào đây ↗
</a>
~~~

Yêu cầu:

1. Thay “Bấm vào đây” bằng tên liên kết có ý nghĩa khi đứng riêng.
2. Thông báo việc mở ngữ cảnh mới.
3. Nếu dùng biểu tượng `↗`, xử lý vai trò trang trí phù hợp.
4. Không phụ thuộc CSS/JS để cung cấp tên truy cập.
5. Giải thích vì sao `title="Mở tab mới"` không đủ làm phương án duy nhất.

### Bài H — Tên `target` và `noopener`

Cho:

~~~html
<a href="/tai-lieu/a" target="taiLieu" rel="noopener">
  Mở A
</a>
<a href="/tai-lieu/b" target="taiLieu" rel="noopener">
  Mở B
</a>
~~~

Hãy:

1. Giải thích vì sao không thể hứa hai link luôn tái sử dụng cùng cửa sổ.
2. Quy tắc nào về target tên riêng kết hợp `noopener` làm thay đổi kỳ vọng?
3. Nếu ứng dụng cần tái sử dụng đúng một cửa sổ, phải thiết kế và kiểm thử những điều gì?
4. Nếu chỉ muốn hai tài liệu dễ mở, có thể đơn giản hóa bằng cách nào?

### Bài I — Dữ liệu URL không tin cậy

Một hệ thống nhận URL từ học viên rồi tạo link:

~~~js
const a = document.createElement("a");
a.href = inputUrl;
a.target = "_blank";
a.rel = "noopener noreferrer";
a.textContent = "Tài liệu của học viên";
~~~

Hãy:

1. Nêu vì sao `noopener noreferrer` chưa đủ xác thực `inputUrl`.
2. Nếu chỉ cho phép một origin HTTPS, đề xuất cách kiểm tra bằng `new URL()`.
3. Giải thích rủi ro của kiểm tra `startsWith("https://docs.example.test")`.
4. Nêu một giới hạn của allowlist khi server đích có redirect.
5. Vì sao `textContent` được chọn thay `innerHTML` cho nhãn?

### Bài J — Có nhất thiết dùng `window.open()` không?

Bạn chỉ cần mở:

~~~text
https://www.w3.org/WAI/
~~~

từ một trang học HTML.

1. Viết một anchor HTML hoạt động không cần JavaScript.
2. Thêm cảnh báo mở tab/cửa sổ mới.
3. Chỉ ra policy opener phù hợp.
4. Khi nào `window.open()` có thể cần và có những giới hạn gì?
5. Vì sao `window.open()` trả về `null` không phải lúc nào cũng chứng minh đã bị popup blocker chặn?

### Bài K — Kiểm tra hai trang A/B

Thiết kế một bài thử với:

- A có `target="_blank" rel="noopener"` trỏ tới B.
- A có `target="_blank" rel="noreferrer"` trỏ tới B.
- A có `target="_blank" rel="opener"` trỏ tới B.
- B chỉ in `window.opener !== null` và `document.referrer`.

Hãy ghi kỳ vọng cho ba trường hợp, giải thích vì sao **không nên** chạy thử trên website không do bạn kiểm soát và nêu vai trò của COOP nếu `opener` không có như kỳ vọng.

### Bài L — COOP và workflow popup

Một ứng dụng muốn mở popup đăng nhập bằng bên thứ ba và nhận kết quả về trang ban đầu.

Hãy:

1. Giải thích vì sao `rel="noopener"` có thể mâu thuẫn với cách giao tiếp dựa trên `window.opener`.
2. COOP trên hai tài liệu có thể ảnh hưởng ngữ cảnh như thế nào?
3. Nếu dùng `postMessage`, cần kiểm tra điều gì ngoài việc nhận được một object?
4. Vì sao phải có fallback khi popup bị chặn hoặc bị người dùng đóng?
5. Nêu một hướng giải pháp không phụ thuộc việc popup giữ được opener.

### Bài M — Thiết kế một liên kết có khả năng chịu lỗi

Cho phiên bản không tốt:

~~~html
<a href="#" onclick="window.open('/bai-hoc/2', '_blank')">
  Mở
</a>
~~~

Hãy viết lại để:

- URL là `href` thật.
- Không cần JavaScript để mở.
- Người dùng hiểu nội dung của trang đích.
- Có chính sách opener tường minh.
- Có thông báo nếu luồng mặc định mở ở ngữ cảnh mới.
- CSS tải lỗi không làm mất nhãn.

### Bài N — Phân biệt an toàn link với an toàn hành động

Một ứng dụng dùng:

~~~html
<a href="/tai-khoan/xoa" target="_blank" rel="noopener">
  Xóa tài khoản
</a>
~~~

Hãy chỉ ra:

1. Vì sao `noopener` không sửa được lỗi thiết kế này.
2. Tại sao không nên dùng GET navigation trực tiếp làm thao tác xóa tài khoản.
3. Một cơ chế HTML phù hợp hơn để gửi yêu cầu thay đổi trạng thái.
4. Những biện pháp phải có phía máy chủ.
5. Nếu thao tác cần xác nhận, thiết kế đó cần hỗ trợ người dùng bàn phím như thế nào?

### Bài O — Viết ma trận kiểm thử tổng hợp

Hãy lập **ít nhất mười** test case, bắt buộc có:

- `_self`, `_blank` với/không có `noopener`.
- `noreferrer` và `referrerpolicy="no-referrer"`.
- Một link có `rel="external"`.
- Một target tên riêng.
- Một URL từ dữ liệu người dùng.
- Một link native với JavaScript tắt.
- Một link khi CSS bị chặn.
- Một popup/COOP workflow hoặc một thử nghiệm kiểm tra `window.opener`.

Với mỗi ca, ghi **source**, **hành vi mong đợi**, **công cụ kiểm tra** và **điều kiện có thể khiến kết quả khác**.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý và đáp án sau khi đã tự thực hành</summary>

**Bài A:** `href` cho biết URL đích. `target="_blank"` yêu cầu ngữ cảnh mới, nhưng tab hay cửa sổ là lựa chọn của browser/người dùng. `noopener` tránh trao `window.opener` cho ngữ cảnh được mở; nó không cấm gửi referrer. Vì dùng anchor native có `href` thật, trình duyệt vẫn có thể điều hướng khi CSS/JS không tải, miễn là URL đích có thể truy cập.

**Bài B:** HTML hiện đại quy định `target="_blank"` có hành vi **noopener ngầm định** ở các phần tử liên quan. Viết `rel="noopener"` rõ ràng vẫn có lợi về tính minh bạch/chính sách và một số môi trường cũ. `rel="opener"` là token yêu cầu quan hệ opener khi áp dụng. Để kiểm thử, dùng hai trang A/B do bạn kiểm soát; B in `window.opener === null`, thử link `_blank` có/không có token rồi so sánh.

**Bài C — Hai mẫu:**

~~~html
<!-- A: tách opener, không chủ động cấm referrer. -->
<a
  href="https://www.w3.org/WAI/"
  target="_blank"
  rel="noopener">
  Xem WAI (ngữ cảnh mới)
</a>

<!-- B: tách opener và không gửi referrer. -->
<a
  href="https://example.org"
  target="_blank"
  rel="noopener noreferrer">
  Mở tài liệu ngoài (ngữ cảnh mới)
</a>
~~~

Với B, có thể dùng `rel="noopener" referrerpolicy="no-referrer"` để mô tả hai cơ chế độc lập. Không thêm `noreferrer` vô điều kiện cho A nếu muốn giữ referrer theo policy hợp lý.

**Bài D:** `external` ghi chú tài nguyên ngoài, `sponsored` ghi chú quan hệ tài trợ. Chúng không trực tiếp tách opener. Link `_blank` có noopener ngầm định theo HTML hiện đại. Nếu muốn chính sách tường minh:

~~~html
<a
  href="https://example.org"
  target="_blank"
  rel="external sponsored noopener">
  Tài liệu nhà tài trợ (ngữ cảnh mới)
</a>
~~~

Nếu không có quan hệ tài trợ, **bỏ `sponsored`**; không dùng token sai mục đích.

**Bài E:** Với `strict-origin-when-cross-origin`:

1. Cùng origin: `https://hoc.example.test/khoa-hoc/html?q=link`.
2. Khác origin HTTPS→HTTPS: `https://hoc.example.test/`.
3. HTTPS→HTTP: **không gửi `Referer`**.

Fragment `#phan-2` không nằm trong header referrer theo cơ chế chuẩn. Kết quả có thể khác nếu tài liệu/link đặt policy khác, browser có tùy chỉnh hoặc có các yếu tố triển khai liên quan.

**Bài F:** `rel="noopener"` xử lý opener; `referrerpolicy="no-referrer"` xử lý referrer. `rel="noreferrer"` bao hàm noopener trong trường hợp tương ứng, nên không cần token noopener thứ hai chỉ để đạt hiệu ứng đó. Tuy nhiên việc có/không gửi referrer là quyết định riêng tư và nghiệp vụ, không phải thuộc tính càng nhiều càng tốt.

**Bài G — Một mẫu:**

~~~html
<a
  href="https://developer.mozilla.org/en-US/docs/Web/HTML"
  target="_blank"
  rel="noopener">
  Tài liệu HTML trên MDN (mở ngữ cảnh mới)
  <span aria-hidden="true">↗</span>
</a>
~~~

Nhãn nói rõ đích, có chữ báo ngữ cảnh mới, icon chỉ trang trí. `title` không đủ vì người dùng cảm ứng/bàn phím/công nghệ hỗ trợ không phải lúc nào cũng nhận được tooltip.

**Bài H:** Khi `noopener` có hiệu lực, các target tên riêng không rỗng ngoài một số tên đặc biệt như `_self`, `_top` và `_parent` được xử lý như `_blank` ở bước quyết định mở ngữ cảnh. Vì thế không hứa reuse. Nếu cần một cửa sổ tương tác cố định, thiết kế rõ lifecycle, named-context, opener, popup blocker, COOP và chính sách tin cậy. Nếu chỉ cần mở tài liệu, cân nhắc link cùng tab hoặc `target="_blank" rel="noopener"`.

**Bài I — Một hướng kiểm tra URL:**

~~~js
function taoUrlTaiLieu(raw) {
  const url = new URL(raw);
  if (
    url.protocol !== "https:" ||
    url.origin !== "https://docs.example.test" ||
    url.username ||
    url.password
  ) {
    throw new Error("URL không thuộc nguồn được phép");
  }
  return url.href;
}
~~~

Tiền tố chuỗi có thể bị đánh lừa bởi hostname khác. Origin allowlist chưa kiểm soát nội dung được redirect hoặc website được phép nhưng đã bị chiếm quyền. `textContent` hiển thị tên link như text thay vì phân tích HTML ngoài ý muốn. `docs.example.test` là origin giả định trong bài; thay bằng origin đã được duyệt trong ứng dụng thật.

**Bài J:**

~~~html
<a
  href="https://www.w3.org/WAI/"
  target="_blank"
  rel="noopener">
  Mở hướng dẫn W3C WAI (tab/cửa sổ mới)
</a>
~~~

Nếu chỉ mở URL, link native là lựa chọn tốt. `window.open()` có thể cần khi workflow phức tạp do người dùng kích hoạt, nhưng có popup blocking, user activation, quan hệ opener và khác biệt giao diện. Với feature `noopener`, handle trả về có thể không dùng như cách đo thành công duy nhất.

**Bài K:** `noopener` → B thường có `window.opener === null`, referrer theo policy; `noreferrer` → B không có opener và referrer rỗng; `opener` → B có thể có opener nếu COOP và chính sách cho phép, còn referrer theo policy. Dùng tài liệu A/B trên server của bạn, vì chỉ ở đó bạn có quyền kiểm soát code, network logs và chính sách đầu ra.

**Bài L:** Workflow lệ thuộc `window.opener` sẽ không hoạt động nếu quan hệ đã bị tách bằng `noopener` hoặc COOP phù hợp. Khi dùng `postMessage`, phải xác nhận origin, source phù hợp và schema; thông báo không tự xác thực phiên đăng nhập. Popup có thể bị chặn/đóng, nên cần lỗi và phương án điều hướng hoàn toàn trong cùng tab hoặc callback về ứng dụng. Giao thức chính xác cần thiết kế cùng hệ thống xác thực, không tự suy từ tên thuộc tính.

**Bài M:**

~~~html
<a
  href="/bai-hoc/2"
  target="_blank"
  rel="noopener">
  Mở bài học 2 (tab/cửa sổ mới)
</a>
~~~

Liên kết hoạt động khi JS tắt; khi CSS mất, tên vẫn ở HTML. Nếu không có lý do yêu cầu mở tab mới, có thể đơn giản hóa hơn:

~~~html
<a href="/bai-hoc/2">Chuyển sang bài học 2</a>
~~~

Các URL cần được server cung cấp thật.

**Bài N:** `noopener` không làm thao tác xóa tài khoản trở nên an toàn. Một link GET có thể bị kích hoạt ngoài ý định và không mang các yêu cầu bảo vệ nghiệp vụ cần thiết. Ví dụ ở mức HTML:

~~~html
<form action="/tai-khoan/xoa" method="post">
  <p>Việc này sẽ ảnh hưởng tới tài khoản của bạn.</p>
  <button type="submit">Gửi yêu cầu xóa tài khoản</button>
</form>
~~~

Backend cần xác thực, phân quyền, chống CSRF, kiểm tra nghiệp vụ, ghi nhận kết quả và cung cấp cơ chế xác nhận khi phù hợp. Form phải có đường xử lý lỗi/feedback dễ hiểu cho người dùng bàn phím và trình đọc màn hình.

**Bài O:** Có thể chọn các ca SEC-01, SEC-03, SEC-04, SEC-05, SEC-07, SEC-08, SEC-11, SEC-16, SEC-23, SEC-25, SEC-29, SEC-30, SEC-31. Với mỗi ca, quan sát **đúng lớp**: HTML source/DOM, `window.opener` trong trang kiểm soát, request `Referer`, Console/Network, focus/keyboard và URL cuối. Ghi rõ môi trường nếu kết quả phụ thuộc popup blockers, policy hoặc cache.

</details>

## 20. Câu hỏi tự kiểm tra

1. `href`, `target` và `rel` biểu diễn ba khía cạnh nào của liên kết?
2. Vì sao `target="_blank"` không đồng nghĩa “luôn tạo một tab” theo giao diện?
3. Khi nào nên giữ điều hướng trong cùng ngữ cảnh thay vì ép mở mới?
4. `window.opener` là gì?
5. Reverse tabnabbing có thể xảy ra bằng cách thao túng phần nào của ngữ cảnh mở?
6. Same-Origin Policy có bảo đảm một trang cross-origin không thể điều hướng opener trong mọi trường hợp không?
7. `rel="noopener"` bảo vệ ranh giới nào?
8. Theo HTML hiện đại, `_blank` có hành vi noopener ngầm định hay không?
9. Tại sao vẫn có thể viết `rel="noopener"` tường minh?
10. `rel="noreferrer"` khác `noopener` thế nào?
11. `noreferrer` có bao hàm `noopener` theo trường hợp thích hợp không?
12. `rel="opener"` nên dùng trong tình huống nào và có rủi ro gì?
13. Tên target như `taiLieu` có luôn tái sử dụng cửa sổ nếu dùng `noopener` không?
14. Vì sao `rel="external"` không có chức năng bảo vệ giống `noopener`?
15. `nofollow`, `ugc` và `sponsored` có tự ngăn người dùng mở URL không?
16. Tên header HTTP nào truyền nguồn giới thiệu, và vì sao nó viết khác `Referrer-Policy`?
17. Chính sách `strict-origin-when-cross-origin` gửi referrer ra sao khi cùng origin?
18. Với HTTPS→HTTPS khác origin, referrer theo policy đó là toàn URL hay chỉ origin?
19. Khi HTTPS→HTTP, policy đó gửi referrer không?
20. Fragment `#phan` có được gửi trong header `Referer` không?
21. `referrerpolicy="no-referrer"` có tự được định nghĩa là cơ chế cắt opener không?
22. Khi nào nên tránh `noreferrer` để giữ một mức thông tin referrer hợp lý?
23. Vì sao `noreferrer` không phải phương tiện ẩn danh toàn diện?
24. W3C WAI G201 tư vấn điều gì cho liên kết mở cửa sổ mới?
25. Vì sao nên tránh tên link “Bấm vào đây”?
26. Chỉ dùng biểu tượng `↗` do CSS tạo có phải cảnh báo đầy đủ không?
27. `window.open()` có luôn chạy thành công khi gọi tự động lúc tải trang không?
28. Khi dùng `noopener` trong `window.open()`, trả về `null` có luôn chứng minh popup bị chặn không?
29. Vì sao nên ưu tiên link HTML native nếu chỉ cần điều hướng?
30. Vì sao kiểm tra URL bằng tiền tố chuỗi không đáng tin bằng kiểm tra parsed origin?
31. HTTPS bảo đảm điều gì và **không** bảo đảm điều gì về website đích?
32. COOP khác `rel="noopener"` ở vị trí cấu hình và phạm vi ra sao?
33. Vì sao một popup đăng nhập có thể cần kiểm thử COOP của cả hai bên?
34. Khi nhận `postMessage`, vì sao cần xác minh origin, source và schema?
35. Vì sao đường dẫn GET không thích hợp làm hành động xóa tài khoản?
36. Dựa vào đâu để kiểm tra `window.opener` một cách hợp lệ và có thể lặp lại?
37. Header `Referer` và `document.referrer` có luôn phải bằng nhau từng ký tự không?
38. Vì sao nên kiểm thử khi CSS hoặc JavaScript bị chặn?
39. Có thể dùng `noopener` thay cho việc validate URL không?
40. Một trang dùng `target="_blank" rel="noopener noreferrer"` có chắc chắn bảo vệ người dùng khỏi mọi nội dung lừa đảo ở đích không?

## 21. Ghi nhớ và checklist

**Quy tắc chọn liên kết:**

> Bắt đầu với **`<a href="URL">tên đích rõ ràng</a>`**. Chỉ mở ngữ cảnh mới nếu luồng người dùng cần. Khi đó hiểu rõ sự khác nhau giữa **opener**, **referrer** và **quan hệ mô tả**: `noopener` tách opener; `noreferrer` không gửi referrer và cũng tách opener; `opener` chủ động cấp quan hệ. Chuẩn hiện đại đã có noopener ngầm định cho `_blank`, nhưng ý định bảo vệ vẫn có thể được ghi tường minh.

### 21.1. Checklist cấu trúc liên kết

- Link dùng `href` thật và nhãn mô tả đích/mục đích, không chỉ `href="#"` và `onclick` không?
- Đã xem xét có **thật sự cần `target="_blank"`** không?
- Nếu mở ngữ cảnh mới, người dùng có biết điều đó không?
- Có dùng `rel="noopener"` tường minh khi chính sách dự án yêu cầu không?
- Có biết `_blank` đã ngầm có noopener trên trình duyệt chuẩn hiện đại không?
- Có chỉ dùng `rel="opener"` khi thật sự cần quan hệ tin cậy không?
- Các target tên riêng có được kiểm thử với `noopener` và khả năng reuse không?
- Tên link và thông báo có còn trong HTML khi CSS/JavaScript lỗi không?

### 21.2. Checklist referrer và quyền riêng tư

- Đã phân biệt `noopener` và `noreferrer` chưa?
- Khi cần riêng tư hơn, có cân nhắc `noreferrer` hoặc `referrerpolicy="no-referrer"` không?
- Khi muốn giữ referrer hợp lý, có tránh dùng `noreferrer` vô cớ không?
- Có biết policy mặc định hiện đại thường là `strict-origin-when-cross-origin` không?
- Có kiểm tra HTTP `Referrer-Policy`, HTML `referrerpolicy` và policy hiệu lực không?
- URL nguồn/đích có chứa token hoặc dữ liệu nhạy cảm không nên đưa vào URL không?
- Có nhớ `noreferrer` không giấu IP, cookie đích hoặc chính URL đích không?
- Khi cần xác minh, có xem request `Referer` bằng Network/server logs do mình kiểm soát không?

### 21.3. Checklist ranh giới bảo mật

- Các link do người dùng cung cấp có được kiểm tra scheme/origin theo chính sách không?
- Có tránh kiểm tra URL bằng `startsWith()` trên chuỗi thô không?
- Có xem xét redirect từ origin được phép tới đích cuối không?
- Có hiểu Same-Origin Policy không đồng nghĩa vô hiệu hóa mọi khả năng điều hướng opener không?
- Có nhớ `rel="external"`, `nofollow`, `ugc`, `sponsored` không thay `noopener` không?
- Nếu có popup/`window.open()`, đã kiểm thử popup blocking và user activation không?
- Nếu có COOP, đã rà chính sách của cả hai tài liệu và ảnh hưởng tới workflow chưa?
- Nếu dùng `postMessage`, đã xác minh origin/source/schema và xác thực nghiệp vụ chưa?
- Có tránh dùng GET link cho hành động thay đổi dữ liệu quan trọng không?
- Có xem xét cảnh báo, điều hướng thay thế hoặc phục hồi khi website đích không tải không?

### 21.4. Checklist kiểm thử và khả năng tiếp cận

- Đã Tab/Shift+Tab và nhấn Enter trên các link chưa?
- Có dấu hiệu focus và mô tả rõ khi mở ngữ cảnh mới không?
- Người dùng có biết cách quay lại tab/cửa sổ nguồn không?
- Đã thử trường hợp CSS bị chặn chưa?
- Đã thử JavaScript bị chặn chưa?
- Nếu kiểm tra opener, đã dùng **hai trang kiểm soát được** thay vì một website bên thứ ba chưa?
- Nếu kiểm tra referrer, đã dùng URL test không nhạy cảm và đọc đúng header chưa?
- Có ghi rõ phiên bản/môi trường trình duyệt khi kiểm tra hành vi popup/COOP không?

**Kết luận:** bảo vệ liên kết không chỉ là thêm thật nhiều token vào `rel`. Bạn cần hiểu **tài liệu sẽ mở ở đâu**, **trang đích có tham chiếu về trang nguồn không**, **thông tin nguồn nào được gửi qua mạng**, **URL đích có đáng tin không**, và **người dùng có biết cách tiếp tục thao tác không**. Bắt đầu từ anchor HTML có ngữ nghĩa giúp các lớp bảo vệ và điều hướng cơ bản vẫn hoạt động khi CSS/JavaScript tải chậm hoặc gặp lỗi.

### Tài liệu tham khảo

- [HTML Living Standard — Links](https://html.spec.whatwg.org/multipage/links.html)
- [HTML Living Standard — The `a` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-a-element)
- [HTML Living Standard — Link type `noopener`](https://html.spec.whatwg.org/multipage/links.html#link-type-noopener)
- [HTML Living Standard — Link type `noreferrer`](https://html.spec.whatwg.org/multipage/links.html#link-type-noreferrer)
- [HTML Living Standard — Link type `opener`](https://html.spec.whatwg.org/multipage/links.html#link-type-opener)
- [MDN — `<a>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/a)
- [MDN — `rel=noopener`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noopener)
- [MDN — `rel=noreferrer`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/noreferrer)
- [MDN — `window.opener`](https://developer.mozilla.org/en-US/docs/Web/API/Window/opener)
- [MDN — `window.open()`](https://developer.mozilla.org/en-US/docs/Web/API/Window/open)
- [MDN — Referrer-Policy HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy)
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy)
- [MDN — URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [W3C WAI — G201: Giving users advanced warning when opening a new window](https://www.w3.org/WAI/WCAG21/Techniques/general/G201)
- [W3C WAI — Links Tutorial](https://www.w3.org/WAI/tutorials/links/)
- [W3C WAI — Page structure](https://www.w3.org/WAI/tutorials/page-structure/)
