# sandbox và giới hạn quyền của tài liệu nhúng

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Giải thích vì sao tài liệu được nhúng bằng `<iframe>` là một **ngữ cảnh duyệt riêng** và hiểu mối quan hệ giữa tài liệu cha, tài liệu con, nguồn gốc (*origin*) và quyền thực thi.
- Phân biệt `sandbox` **không có giá trị/giá trị rỗng** với **không khai báo `sandbox`**, cũng như hiểu nguyên tắc “chỉ mở đúng quyền cần thiết” bằng các token `allow-*`.
- Chọn giới hạn phù hợp đối với tập lệnh, biểu mẫu, cửa sổ bật lên, tải xuống, điều hướng trang trên cùng và quyền truy cập cùng nguồn gốc.
- Nhận ra rủi ro lớn của việc kết hợp **`allow-scripts` + `allow-same-origin`** khi nhúng tài liệu **cùng nguồn gốc** với trang cha.
- Phân biệt phạm vi của `sandbox` với **Same-Origin Policy**, `allow`/Permissions Policy, Content Security Policy (CSP) và cơ chế cho phép trình khác nhúng trang.
- Viết `<iframe>` có `title` mô tả, kích thước phù hợp, liên kết mở trực tiếp và thông tin thay thế khi nhúng không tải được.
- Kiểm thử các tình huống lỗi bằng DevTools mà không lầm tưởng `sandbox` có thể bảo đảm an toàn tuyệt đối.

Bài thuộc chương **Nội dung nhúng** trong module **WEB_HTML**. Module tập trung xây dựng HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và đa phương tiện; đồng thời tìm hiểu cách trình duyệt phân tích tài liệu, tạo DOM, tải tài nguyên để trang vẫn hữu ích khi tải chậm hoặc gặp lỗi. Với tài liệu nhúng, hai mục tiêu ấy giao nhau: **trao đúng quyền cần thiết cho nội dung con** và **không để tính năng nhúng trở thành điều kiện duy nhất để người dùng tiếp cận thông tin**.

## 1. Tài liệu nhúng khác một phần tử nội dung thông thường như thế nào?

Một trang có thể đưa nội dung từ URL khác vào bên trong bằng `<iframe>`:

~~~html
<section aria-labelledby="preview-heading">
  <h2 id="preview-heading">Xem trước hướng dẫn</h2>

  <iframe
    src="https://docs.example.net/guide/preview"
    title="Bản xem trước hướng dẫn HTML"
    width="640"
    height="360">
  </iframe>

  <p>
    <a href="https://docs.example.net/guide/preview">
      Mở hướng dẫn trên trang gốc
    </a>
  </p>
</section>
~~~

Trong ví dụ:

- Trang **cha** chứa `<section>`, tiêu đề, `<iframe>` và liên kết.
- `<iframe>` tạo một **ngữ cảnh duyệt lồng nhau**. Tài liệu tại `src` có DOM riêng, tài nguyên riêng và có thể có JavaScript riêng.
- Trình duyệt xử lý **URL của nội dung nhúng** theo các quy tắc tải tài nguyên, chính sách bảo mật, cookie/quyền lưu trữ và hạn chế của môi trường hiện tại.
- Tên trong `title` giúp người dùng công nghệ hỗ trợ phân biệt khung nhúng; nó không phải tiêu đề hiển thị của nội dung con.
- Liên kết bên ngoài là một phương án mở trực tiếp. Nếu nhà cung cấp từ chối nhúng nhưng cho phép mở URL bình thường, liên kết này đặc biệt hữu ích.

`<iframe>` **không sao chép các phần tử HTML con vào DOM của trang cha**. Hai tài liệu thường có cây DOM khác nhau; JavaScript chỉ có thể tương tác qua ranh giới ấy theo chính sách nguồn gốc và các quyền có hiệu lực.

### Phần tử nhúng nào có `sandbox`?

| Nhu cầu | Phần tử | `sandbox` có tác dụng trực tiếp? |
| --- | --- | --- |
| Nhúng một tài liệu HTML hoặc ứng dụng của nơi khác | `<iframe>` | **Có**, đây là trường hợp trọng tâm. |
| Phát video từ tệp media do website phục vụ | `<video>` | Không phải thuộc tính sandbox của iframe. |
| Phát tệp âm thanh | `<audio>` | Không. |
| Hiển thị hình ảnh | `<img>` | Không. |
| Nhúng tài nguyên qua `<object>` hoặc `<embed>` | `<object>`, `<embed>` | Không dùng `sandbox` của iframe trên các phần tử này. |

Khi muốn giới hạn quyền của **một tài liệu có thể chạy nội dung tương tác**, hãy xem xét `<iframe sandbox>` cùng các chính sách máy chủ và trình duyệt. Không nên tự đặt `sandbox` lên một phần tử khác rồi coi như tài nguyên đã được cô lập.

## 2. `sandbox` bật những giới hạn nào?

`sandbox` là thuộc tính của `<iframe>`. Khi **có mặt**, nó kích hoạt một tập hợp hạn chế mặc định đối với tài liệu nằm trong khung; các token cho phép có thể **gỡ bỏ một số hạn chế cụ thể**.

So sánh ba trường hợp:

~~~html
<!-- A. Không có sandbox: không có các hạn chế do thuộc tính này áp đặt. -->
<iframe
  src="https://example.net/app"
  title="Ứng dụng nhúng">
</iframe>

<!-- B. Có sandbox nhưng không nêu token: áp dụng tập hạn chế mặc định. -->
<iframe
  src="https://example.net/app"
  title="Ứng dụng nhúng có giới hạn"
  sandbox>
</iframe>

<!-- C. Tương đương B về ý định giới hạn. -->
<iframe
  src="https://example.net/app"
  title="Ứng dụng nhúng có giới hạn"
  sandbox="">
</iframe>
~~~

**Điểm cực kỳ quan trọng:**

- **Không có thuộc tính `sandbox`**: không áp các ràng buộc do thuộc tính sandbox tạo ra; nhưng **không** có nghĩa tài liệu được toàn quyền vượt Same-Origin Policy, CSP hay các chính sách khác.
- **`sandbox` hoặc `sandbox=""`**: kích hoạt các hạn chế mặc định của sandbox. Đây là trạng thái được hạn chế mạnh nhất bằng riêng thuộc tính này.
- **`sandbox="allow-scripts"`**: vẫn ở trong sandbox, nhưng cho phép chạy script theo các giới hạn khác còn hiệu lực.
- **`sandbox="false"`** **không phải** cách tắt sandbox. `false` không phải token nới quyền hợp lệ, nên sự xuất hiện của thuộc tính vẫn kích hoạt sandbox.

Nhiều trình duyệt có thể vô hiệu hóa script, chặn gửi biểu mẫu, hạn chế cửa sổ bật lên, chặn điều hướng trang cha và đặt tài liệu nhúng vào một **origin đặc biệt (opaque origin)** nếu chưa được nới quyền tương ứng. Do đó một trang nhúng từng hoạt động khi không có sandbox có thể bị mất chức năng nếu bạn thêm `sandbox=""`.

### Nguyên tắc cấu hình: bắt đầu chặt, chỉ mở điều cần thiết

Thay vì thêm mọi token có thể để “cho ứng dụng chạy”, hãy hỏi:

1. Nội dung nhúng cần **chỉ đọc** hay cần người dùng nhập và gửi biểu mẫu?
2. Có thật sự cần JavaScript của tài liệu nhúng không?
3. Có cần mở cửa sổ mới, tải tệp hay chuyển hướng trang cha không?
4. Có cần dữ liệu lưu trữ/cookie hoặc cùng nguồn gốc không?
5. Nếu quyền cần mở quá rộng, liệu **mở nội dung ở một trang riêng** có phù hợp hơn không?

Một tập quyền tối thiểu có thể khiến một widget phức tạp không hoạt động. Đó là tín hiệu để **đánh giá yêu cầu thật và mức độ tin cậy**, không phải lý do tự động gỡ bỏ toàn bộ hạn chế.

## 3. Các token nới quyền thường gặp

`sandbox` nhận một danh sách token cách nhau bởi khoảng trắng. Mỗi token nới **một nhóm giới hạn**; các giới hạn khác vẫn áp dụng.

| Token | Nới quyền gì? | Lưu ý |
| --- | --- | --- |
| `allow-scripts` | Cho phép thực thi script trong tài liệu nhúng. | **Không** tự cho quyền cùng nguồn gốc hoặc quyền điều hướng trang cha. |
| `allow-same-origin` | Không buộc tài liệu nhúng vào opaque origin chỉ vì sandbox. | Không biến trang **khác origin** thành cùng origin với trang cha. |
| `allow-forms` | Cho phép gửi biểu mẫu. | Không bảo đảm server nhận biểu mẫu, cookie hoặc CSRF sẽ hoạt động. |
| `allow-popups` | Cho phép mở ngữ cảnh duyệt phụ, như popup hoặc tab mới trong các điều kiện được hỗ trợ. | Popup mở ra thông thường còn chịu các hạn chế sandbox kế thừa. |
| `allow-popups-to-escape-sandbox` | Cho phép ngữ cảnh mở ra **không kế thừa** các giới hạn sandbox của iframe. | Cần đánh giá kỹ; không tự thay `allow-popups` để tạo popup. |
| `allow-top-navigation` | Nới hạn chế điều hướng ngữ cảnh duyệt cấp cao nhất. | Rủi ro chuyển người dùng ra khỏi trang cha; không cấp khi không cần. |
| `allow-top-navigation-by-user-activation` | Cho điều hướng trang trên cùng khi có kích hoạt người dùng phù hợp. | Hẹp hơn cho phép điều hướng trang trên cùng không kèm điều kiện tương ứng. |
| `allow-downloads` | Nới hạn chế đối với thao tác tải xuống do iframe khởi tạo. | Không bảo đảm URL tệp tồn tại hoặc trình duyệt luôn tải. |
| `allow-modals` | Cho phép một số hộp thoại kiểu modal như `alert()`, `confirm()`. | Không biến popup/modal thành điều khiển dễ tiếp cận mặc định. |
| `allow-pointer-lock` | Cho phép yêu cầu khóa con trỏ nếu môi trường cho phép. | Chỉ dành cho ứng dụng tương tác thật sự cần. |
| `allow-orientation-lock` | Nới hạn chế khóa hướng màn hình. | Quyền sử dụng còn tùy API, thiết bị và chính sách trình duyệt. |
| `allow-presentation` | Nới hạn chế trình chiếu/presentation ở môi trường hỗ trợ. | Không bảo đảm thiết bị có khả năng trình chiếu. |

Chuẩn và trình duyệt còn có thể có token cho chức năng đặc thù, ví dụ `allow-storage-access-by-user-activation` nhằm cho phép quy trình yêu cầu truy cập lưu trữ trong điều kiện thích hợp, hoặc `allow-top-navigation-to-custom-protocols` cho một số tình huống mở giao thức ngoài. **Không đưa token hiếm hoặc mới vào cấu hình chỉ vì “có thể cần”**; phải kiểm tra yêu cầu chức năng, độ hỗ trợ và chính sách của trình duyệt mục tiêu.

### 3.1. Chỉ cho phép script

~~~html
<iframe
  src="https://widgets.example.net/preview"
  title="Bản xem trước tương tác"
  sandbox="allow-scripts"
  width="600"
  height="360">
</iframe>
~~~

Trong ví dụ, nội dung được phép chạy JavaScript, nhưng **vẫn không được tự động coi là cùng origin** vì token `allow-same-origin` chưa xuất hiện. Cơ chế sandbox cũng vẫn hạn chế gửi biểu mẫu, popup và điều hướng trang trên cùng nếu chưa có token tương ứng.

Một ứng dụng phụ thuộc cookie, Web Storage hoặc nhiều API đòi hỏi origin phù hợp có thể hoạt động không đầy đủ dù `allow-scripts` đã bật. Đừng “chữa” bằng cách thêm tất cả quyền trước khi hiểu nguyên nhân.

### 3.2. Cho phép gửi biểu mẫu nhưng không mở mọi quyền

~~~html
<iframe
  src="https://forms.example.net/feedback"
  title="Biểu mẫu phản hồi"
  sandbox="allow-forms"
  width="640"
  height="420">
</iframe>
~~~

Token `allow-forms` nới hạn chế **gửi biểu mẫu**. Nó không cho phép script nếu chưa có `allow-scripts`, và không miễn các chính sách nguồn gốc, quyền lưu trữ hoặc kiểm tra phía máy chủ. Nếu biểu mẫu dùng JavaScript để gửi dữ liệu hoặc có cơ chế chống giả mạo phụ thuộc phiên đăng nhập, cấu hình này có thể chưa đủ cho ứng dụng thực.

Trang cha vẫn nên có mô tả chức năng và đường dẫn mở biểu mẫu trực tiếp, nhất là khi dịch vụ ngoài có thể chặn nhúng.

### 3.3. Popup và điều hướng trang trên cùng không phải cùng một việc

Một widget có thể cần mở tài liệu ở tab mới mà không được phép đưa **trang cha** tới URL khác:

~~~html
<iframe
  src="https://help.example.net/widget"
  title="Trợ giúp trong khung"
  sandbox="allow-scripts allow-popups"
  width="600"
  height="360">
</iframe>
~~~

`allow-popups` mở khả năng tạo cửa sổ mới khi các điều kiện khác cho phép, nhưng mặc định cửa sổ mới có thể **kế thừa các hạn chế sandbox**. Nếu tài liệu cần mở ở tab độc lập không bị áp các hạn chế này, có trường hợp dùng đồng thời `allow-popups-to-escape-sandbox` — đó là **một quyết định bảo mật rõ ràng**, không phải một tối ưu mặc định.

Tương tự, `allow-top-navigation-by-user-activation` không đồng nghĩa mọi thao tác điều hướng đều thành công: trình duyệt còn xác định hành động nào có kích hoạt người dùng hợp lệ. Nếu một nội dung bên thứ ba yêu cầu `allow-top-navigation` vô điều kiện, cần đánh giá kỹ rủi ro chiếm điều hướng (*navigation hijacking*).

## 4. `allow-same-origin`, origin và rủi ro kết hợp với `allow-scripts`

### 4.1. Same-Origin Policy là gì?

Một **origin** thường được xác định bởi **scheme, host và port**. Ví dụ:

~~~text
https://hoc.example.org/tai-lieu       → origin: https://hoc.example.org
https://hoc.example.org:443/khac        → cùng origin (cổng HTTPS mặc định)
https://media.example.org/video         → khác origin do host khác
http://hoc.example.org/tai-lieu         → khác origin do scheme khác
https://hoc.example.org:8443/tai-lieu   → khác origin do port khác
~~~

*Same-Origin Policy* giới hạn cách script từ một origin đọc/tác động tới tài nguyên, DOM và API của origin khác. Ví dụ, trang cha ở `https://hoc.example.org` không thể tùy ý đọc DOM của iframe `https://media.example.org` chỉ vì nó được hiển thị bên trong.

**Sandbox là một lớp hạn chế bổ sung, không thay thế Same-Origin Policy.** Ngay cả iframe không khai báo `sandbox`, chính sách cùng nguồn gốc vẫn có hiệu lực.

### 4.2. Nếu không có `allow-same-origin` thì sao?

Khi một iframe đang sandbox mà **không có** `allow-same-origin`, tài liệu nhúng thường được xử lý như có một **opaque origin** đặc biệt đối với các quy tắc cùng nguồn gốc. Tài liệu con không thể đơn giản coi mình là cùng origin với trang cha, kể cả nếu URL `src` vốn trỏ tới cùng tên miền.

Điều này có thể ảnh hưởng:

- Quyền truy cập DOM/các API giữa khung cha và khung con.
- Một số API lưu trữ theo origin, chẳng hạn localStorage.
- Các lệnh gọi tài nguyên đòi hỏi quy tắc CORS/nguồn gốc phù hợp.
- Những ứng dụng phụ thuộc thông tin origin/cookie và hành vi xác thực cụ thể.

Không nên diễn giải sai rằng opaque origin **ngăn mọi yêu cầu mạng** hoặc **bảo đảm không gửi/nhận dữ liệu**. Khả năng tải tài nguyên, cookie, CORS, chính sách bên thứ ba và API khác còn phụ thuộc cơ chế trình duyệt, header máy chủ và yêu cầu cụ thể.

### 4.3. `allow-same-origin` không phải “bỏ mọi rào cản”

Giả sử trang cha là:

~~~text
https://hoc.example.org/bai-hoc
~~~

và iframe trỏ tới:

~~~text
https://widgets.example.net/tro-giup
~~~

Thêm `allow-same-origin` không làm `widgets.example.net` trở thành cùng origin với `hoc.example.org`. Trình duyệt chỉ không áp opaque origin do sandbox; ranh giới **khác origin vốn có** vẫn tồn tại.

### 4.4. Cảnh báo quan trọng: `allow-scripts` + `allow-same-origin` cho tài liệu cùng origin

~~~html
<!-- KHÔNG dùng mẫu này để sandbox nội dung cùng origin chưa tin cậy. -->
<iframe
  src="/noi-dung-chua-tin-cay"
  title="Nội dung được gửi bởi người dùng"
  sandbox="allow-scripts allow-same-origin">
</iframe>
~~~

Nếu tài liệu bên trong thực sự **cùng origin** với trang cha và được chạy script, việc đồng thời cho phép `allow-scripts` và `allow-same-origin` có thể làm mất hiệu quả cô lập mà tác giả mong muốn. Một nội dung cùng origin có đủ khả năng tương tác có thể tìm cách **gỡ thuộc tính sandbox từ iframe chứa nó rồi điều hướng lại**, khiến nhiều giới hạn không còn hiệu lực như dự kiến.

Do đó, **không coi cấu hình này là rào chắn an toàn cho HTML/JavaScript không đáng tin cậy cùng origin**.

Các hướng thiết kế tốt hơn:

1. Nếu nội dung không cần script, **đừng cấp `allow-scripts`**.
2. Nếu có script nhưng không cần origin gốc, tránh `allow-same-origin`.
3. Với ứng dụng nhúng thực sự cần cả script lẫn khả năng hoạt động trong origin riêng, cân nhắc phục vụ từ **origin tách biệt** (ví dụ một miền phụ chuyên biệt được cấu hình cô lập), rồi kiểm soát giao tiếp và quyền cho phép theo nhu cầu.
4. Không xem `sandbox` là cơ chế duy nhất để xử lý HTML không đáng tin cậy: cần thêm **kiểm soát nội dung, mã hóa đầu ra, chính sách máy chủ và kiểm tra bảo mật** tương ứng.

Origin tách biệt không phải “bùa hộ mệnh”: một nội dung độc hại vẫn có thể điều hướng trong các quyền được cấp, lừa người dùng, giao tiếp qua các kênh được phép hoặc khai thác điểm yếu hệ thống. Hãy giảm **mức tin cậy và phạm vi quyền** theo nhu cầu sản phẩm.

## 5. `sandbox` khác `allow`, Permissions Policy và CSP thế nào?

Đây là phần dễ nhầm vì nhiều cơ chế đều mang tên “cho phép”.

### 5.1. `allow` trên iframe: cấp quyền cho tính năng trình duyệt

Một số API/khả năng như camera, microphone, geolocation hoặc fullscreen chịu **Permissions Policy**, chính sách trình duyệt và quyền đồng ý của người dùng. Thuộc tính `allow` trên iframe khai báo **phạm vi tính năng mà nội dung nhúng có thể được sử dụng**, chứ không tắt ràng buộc sandbox.

~~~html
<iframe
  src="https://video.example.net/player/intro"
  title="Trình phát video giới thiệu"
  sandbox="allow-scripts"
  allow="fullscreen"
  width="640"
  height="360">
</iframe>
~~~

Ở đây:

- `sandbox="allow-scripts"` quyết định một số ràng buộc sandbox, trong đó có quyền chạy script.
- `allow="fullscreen"` biểu đạt việc cho phép tính năng fullscreen ở lớp Permissions Policy khi các điều kiện khác phù hợp.
- Cấu hình này **không bảo đảm** trình phát ngoài sẽ hoạt động, vì dịch vụ có thể yêu cầu origin, cookie, storage hoặc các chính sách khác.
- Nếu cấp `allow="camera; microphone"` cho một khung không cần chúng, bạn đang mở rộng khả năng của ứng dụng nhúng không cần thiết. Và việc ghi các tên tính năng này **không bỏ qua quyền xin phép người dùng**.

**Không có quan hệ thay thế 1–1 giữa `allow` và các token `allow-*` của `sandbox`.** Chúng thuộc hai cơ chế với mục tiêu và giới hạn khác nhau.

### 5.2. CSP: giới hạn nội dung nào được tải và trang nào được nhúng

**Content Security Policy (CSP)** là một lớp chính sách, thường được máy chủ cung cấp qua HTTP header.

Một website muốn kiểm soát nguồn iframe được phép nhúng có thể cấu hình chính sách trên **trang cha**:

~~~http
Content-Security-Policy: frame-src 'self' https://widgets.example.net
~~~

Chỉ thị `frame-src` giới hạn nguồn nội dung iframe mà trang cha được phép tải. Nhưng đây **không** phải quyền cấp cho script hoặc biểu mẫu bên trong iframe.

Một website không muốn bị các trang tùy ý nhúng có thể cấu hình chính sách trên **trang được nhúng**:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

`frame-ancestors 'self'` quy định những trang tổ tiên được phép nhúng tài liệu. Nếu website khác thử nhúng nó, trình duyệt có thể từ chối, **dù iframe bên ngoài có `sandbox` với nhiều token**.

Bảng phân biệt:

| Cơ chế | Đặt ở đâu? | Câu hỏi chính |
| --- | --- | --- |
| `sandbox` | Thuộc tính của `<iframe>` ở trang cha | **Tài liệu nhúng được nới quyền nào** so với bộ hạn chế sandbox? |
| `allow`/Permissions Policy | Thuộc tính iframe và/hoặc HTTP header | **Tính năng trình duyệt nào** được dùng trong ngữ cảnh con? |
| CSP `frame-src` | Chính sách của trang cha | **Trang cha được tải iframe từ nguồn nào?** |
| CSP `frame-ancestors` | Chính sách của trang được nhúng | **Những trang nào được phép nhúng tài liệu này?** |
| `X-Frame-Options` | Header từ trang được nhúng | Cơ chế cũ hạn chế việc trang khác nhúng tài liệu, thường là `DENY` hoặc `SAMEORIGIN`. |
| Same-Origin Policy | Cơ chế nền của trình duyệt | **Script của hai origin được truy cập lẫn nhau đến đâu?** |

CSP còn có chỉ thị `sandbox` ở cấp **phản hồi HTTP**, áp một tập giới hạn cho tài liệu nhận chính sách. Nó **khác vị trí áp dụng** với thuộc tính `sandbox` trên `<iframe>`, dù dùng những token/hạn chế có liên quan. Một cấu hình bảo mật nghiêm túc có thể phải kết hợp nhiều lớp chính sách, không chỉ một dòng HTML.

### 5.3. Nếu nhà cung cấp không cho nhúng

Ngay cả đoạn iframe hợp lệ vẫn có thể thất bại:

~~~html
<iframe
  src="https://secure.example.net/account"
  title="Trang tài khoản nhúng"
  sandbox>
</iframe>
~~~

Nếu trang đích có CSP `frame-ancestors` hoặc `X-Frame-Options` ngăn việc bị nhúng, trình duyệt có thể chặn hiển thị. **Thêm `allow-same-origin` hay bỏ một số token sandbox không phải cách khắc phục** vì đây là chính sách được đặt bởi trang đích. Hãy tôn trọng ràng buộc và dẫn người dùng **mở trang gốc bằng liên kết bình thường** nếu phù hợp.

## 6. `srcdoc`: nhúng HTML trực tiếp và giới hạn quyền

Ngoài `src` trỏ tới URL, `<iframe>` còn có `srcdoc` chứa tài liệu HTML ngay trong thuộc tính:

~~~html
<h2>Xem trước đoạn giới thiệu</h2>

<iframe
  title="Bản xem trước đoạn giới thiệu"
  sandbox=""
  width="480"
  height="200"
  srcdoc="<h1>Chào bạn!</h1><p>Đây là bản xem trước tĩnh.</p>">
</iframe>
~~~

Ví dụ dùng HTML cố định, không có script. `sandbox=""` đặt bản xem trước trong môi trường bị hạn chế. Với `srcdoc`, trình duyệt xử lý một **tài liệu riêng** bên trong iframe thay vì đưa `<h1>` con vào DOM trực tiếp của trang cha.

### 6.1. Không chèn HTML chưa đáng tin cậy một cách tùy tiện

Đừng lấy chuỗi HTML do người dùng gửi và gán trực tiếp vào `srcdoc` hoặc `innerHTML` của trang mà không đánh giá ngữ cảnh, làm sạch nội dung và áp chính sách cần thiết. Nếu bạn đang hiển thị mã HTML chưa đáng tin cậy:

- Cân nhắc **hiển thị mã như văn bản đã escape** nếu người dùng chỉ cần đọc.
- Nếu cần bản xem trước HTML thực, chọn sandbox đủ chặt; không cấp script/cùng origin chỉ để mọi nội dung “chạy được”.
- Nếu cần chạy script của nội dung chưa tin cậy, cân nhắc **origin riêng** và cơ chế giao tiếp giới hạn.
- Sử dụng cơ chế kiểm soát đầu vào/đầu ra và bảo mật nền tảng phù hợp; sandbox là **lớp giảm rủi ro**, không thay mọi biện pháp khác.

`srcdoc` có URL đặc biệt `about:srcdoc`. Một số liên kết tương đối bên trong có thể được phân giải dựa trên URL cơ sở của tài liệu chứa iframe; không nên giả định mọi đường dẫn trong `srcdoc` đều tự nằm trong một thư mục độc lập. Muốn có kết quả ổn định, hãy cân nhắc URL tuyệt đối thích hợp và kiểm tra `document.baseURI`/đích liên kết trong trình duyệt.

### 6.2. Đừng nhầm `srcdoc` với nội dung dự phòng cho lỗi mạng

`srcdoc` là **một cách cung cấp tài liệu nhúng**, không phải cơ chế tự động hiện ra khi `src` HTTP lỗi. Tương tự, văn bản đặt giữa `<iframe>` và `</iframe>` không phải cơ chế dự phòng đáng tin cậy trong trình duyệt hiện đại có hỗ trợ iframe nhưng bị chặn mạng, CSP hoặc chính sách nhúng.

Hãy cung cấp **văn bản giải thích và liên kết ngoài iframe** nếu người dùng phải tiếp cận được nội dung khi việc nhúng thất bại.

## 7. Ví dụ hoàn chỉnh: nhúng bản xem trước và tài liệu bên ngoài

Tình huống: trang bài học cho phép xem trước một đoạn HTML cố định và xem một tài liệu tham khảo từ nguồn khác. Bản xem trước không cần script. Tài liệu bên ngoài có thể không cho nhúng, nên phải có **liên kết mở trực tiếp**.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Bản xem trước và tài liệu nhúng</title>
    <link rel="stylesheet" href="/assets/embedded.css">
  </head>

  <body>
    <a href="#noi-dung">Bỏ qua điều hướng</a>

    <header>
      <p><a href="/">Thư viện học Web</a></p>

      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/html">HTML</a></li>
          <li><a href="/tai-lieu">Tài liệu</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Sandbox và tài liệu nhúng trong HTML</h1>
      <p>
        Mỗi bản xem trước nằm trong iframe riêng.
        Bạn cũng có thể đọc nội dung bằng văn bản
        hoặc mở nguồn trực tiếp khi khung không tải.
      </p>

      <section aria-labelledby="preview-heading">
        <h2 id="preview-heading">Bản xem trước HTML tĩnh</h2>
        <p>
          Kết quả dự kiến: một tiêu đề “Chào bạn”
          và đoạn văn “Học HTML có ngữ nghĩa”.
        </p>

        <iframe
          title="Bản xem trước: Chào bạn"
          sandbox=""
          width="640"
          height="220"
          loading="lazy"
          srcdoc="<h1>Chào bạn</h1><p>Học HTML có ngữ nghĩa.</p>">
        </iframe>

        <p>
          Bản xem trước chỉ gồm HTML; không cần
          chạy script hoặc gửi biểu mẫu.
        </p>
      </section>

      <section aria-labelledby="reference-heading">
        <h2 id="reference-heading">Tài liệu tham khảo</h2>
        <p>
          Tài liệu có thể từ chối hiển thị nhúng.
          Hãy dùng liên kết bên dưới nếu không thấy nội dung.
        </p>

        <iframe
          src="https://docs.example.net/html/overview"
          title="Khung đọc tổng quan HTML"
          sandbox=""
          loading="lazy"
          referrerpolicy="no-referrer"
          width="640"
          height="360">
        </iframe>

        <p>
          <a href="https://docs.example.net/html/overview">
            Mở tài liệu tổng quan HTML trên trang gốc
          </a>
        </p>
      </section>
    </main>

    <footer>
      <p>Ví dụ minh họa về giới hạn quyền của tài liệu nhúng.</p>
    </footer>
  </body>
</html>
~~~

Trong ví dụ, `docs.example.net` chỉ là tên miền minh họa. Nó có thể không có tài liệu thực hoặc có chính sách từ chối nhúng. Khi triển khai, thay bằng URL **đã xác minh là hợp lệ và được nhà cung cấp cho phép nhúng**.

**Lý do thiết kế:**

1. `<h1>` và hai `<h2>` đặt nội dung trong cấu trúc trang; iframe không thay thế phần giải thích.
2. Mỗi iframe có **`title` mô tả riêng**, hữu ích khi người dùng trình đọc màn hình chọn giữa nhiều khung.
3. `sandbox=""` khóa chặt vì hai khung trong ví dụ không được yêu cầu chạy script, gửi biểu mẫu hay điều hướng trang cha.
4. `srcdoc` chứa ví dụ **tĩnh**; không trông chờ script tạo nội dung.
5. `loading="lazy"` gợi ý tải iframe khi phù hợp; nó **không phải** thuộc tính bảo mật, cũng không bảo đảm mọi trình duyệt hoãn tải giống nhau.
6. `referrerpolicy="no-referrer"` là lựa chọn hạn chế gửi thông tin Referer trong yêu cầu liên quan đến iframe; không phải cách ngăn toàn bộ theo dõi hoặc yêu cầu mạng.
7. Liên kết ngoài iframe vẫn có mặt dù JS/CSS không tải hoặc trang bên ngoài từ chối nhúng.
8. Nếu nội dung nhúng cần tương tác mà sandbox rỗng làm hỏng chức năng, hãy **xác định nhu cầu và điều chỉnh token có chủ đích**, thay vì sao chép một chuỗi token cấp toàn quyền.

### CSS để hiển thị linh hoạt

Có thể tạo stylesheet riêng trong dự án thật:

~~~css
body {
  max-width: 72rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.6 system-ui, sans-serif;
}

iframe {
  display: block;
  width: 100%;
  max-width: 40rem;
  border: 1px solid #777;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
~~~

CSS tăng khả năng hiển thị và độ linh hoạt màn hình. Nhưng **khả năng nhúng và ranh giới bảo mật không được quyết định bởi CSS**. Nếu stylesheet lỗi, khung vẫn có thuộc tính `sandbox` và nội dung trang cha vẫn có tiêu đề, mô tả, liên kết. Nếu nội dung nhúng cần chiều cao tùy động, phải thiết kế giải pháp phù hợp; không mặc nhiên cho trang **khác origin** đọc/đổi DOM của cha để tự điều chỉnh kích thước.

## 8. Giao tiếp giữa trang cha và iframe: giới hạn và `postMessage`

Khi cha và con ở hai origin khác nhau, script thường **không được tùy ý đọc DOM của nhau**. Một cơ chế trao đổi thông điệp thường dùng là `window.postMessage()`, nếu cả hai phía có script được phép chạy.

Ý tưởng:

~~~text
Trang cha (origin A)                         Iframe (origin B)
      │                                            │
      ├──── postMessage(dữ liệu, origin B) ──────>│
      │                                            │
      │<─── postMessage(phản hồi, origin A) ───────┤
      │                                            │
      └── Kiểm tra origin và cấu trúc dữ liệu ─────┘
~~~

Nếu dùng iframe khác origin có script:

~~~html
<iframe
  id="preview-widget"
  src="https://widgets.example.net/preview"
  title="Bản xem trước tương tác"
  sandbox="allow-scripts"
  width="640"
  height="360">
</iframe>
~~~

Trong trường hợp sandbox ép opaque origin, origin mà trình duyệt báo cho thông điệp từ iframe có thể là `"null"`, không còn là origin URL thông thường. Do đó cơ chế giao tiếp cần được **thiết kế và kiểm tra theo cấu hình sandbox cụ thể**, không chỉ dựa vào tên miền trong `src`.

Những nguyên tắc quan trọng khi triển khai:

- Xác định rõ bên gửi và bên nhận, giới hạn loại thông điệp cần thiết.
- Ở bên nhận, kiểm tra `event.origin`, `event.source` và **cấu trúc dữ liệu** theo mô hình tin cậy. Với opaque origin, chỉ kiểm tra `"null"` là **không đủ** để nhận diện duy nhất một iframe.
- Khi gửi thông điệp, ưu tiên `targetOrigin` cụ thể nếu origin đích đã biết. Với opaque origin, một số luồng có thể đòi hỏi `"*"` để gửi được; cần giảm dữ liệu nhạy cảm và giới hạn nghiêm ngặt bên nhận.
- Không coi mọi `message` là đáng tin chỉ vì nó đến từ một iframe nằm trong trang.
- Cần script chạy ở phía nhận/gửi; nếu `sandbox` không có `allow-scripts`, **script của tài liệu con** không hoạt động theo cách thông thường.

`postMessage` **không tự gỡ hạn chế sandbox** hoặc Same-Origin Policy; nó là kênh trao đổi thông tin được kiểm soát bằng chương trình. Với nội dung không đáng tin cậy, có thể phải cân nhắc sâu hơn về xác thực phiên, bí mật thông điệp và rủi ro giả mạo. Bài này không xem `postMessage` là phương án thay thế cho kiểm soát quyền.

## 9. Khả năng tiếp cận và nội dung thay thế

Một khung nhúng “hiện trên màn hình” chưa chắc dễ sử dụng với người dùng công nghệ hỗ trợ. Hãy kiểm tra từ **trang cha** đến **nội dung con**:

### 9.1. Đặt `title` riêng cho từng iframe

Ví dụ chưa tốt:

~~~html
<iframe src="/bieu-do" title="Khung"></iframe>
<iframe src="/video" title="Khung"></iframe>
~~~

Hai khung đều có tên “Khung”, người dùng không thể phân biệt mục đích. Sửa:

~~~html
<iframe src="/bieu-do" title="Biểu đồ tiến độ học tập"></iframe>
<iframe src="/video" title="Video hướng dẫn sử dụng nền tảng"></iframe>
~~~

`title` ở đây **đặt tên cho iframe**. Không nhầm nó với `<title>` trong `<head>` của tài liệu con hoặc với nội dung hướng dẫn nhìn thấy. Nếu iframe nhúng dữ liệu có ý nghĩa, trang cha vẫn nên có tiêu đề, lời giới thiệu và liên kết rõ ràng.

### 9.2. Đừng nhốt toàn bộ thông tin trong iframe

Khi một dịch vụ ngoài lỗi mạng, chặn iframe, tải chậm hoặc yêu cầu đăng nhập, người dùng có thể chỉ thấy vùng trắng. Cần:

- Viết **mô tả ngắn** trong trang cha về nội dung nhúng và lý do nó xuất hiện.
- Đặt **liên kết mở trực tiếp** ngoài khung nếu URL có thể mở bình thường.
- Với biểu đồ, sơ đồ hoặc bảng dữ liệu quan trọng, cung cấp **tóm tắt, số liệu hoặc bản nội dung tương đương bằng HTML** trong trang cha khi có thể.
- Với video/audio, cung cấp **bản chép lời/phụ đề** theo nhu cầu truy cập; chỉ thêm iframe trình phát không tự giải quyết khả năng tiếp cận.
- Không phụ thuộc hoàn toàn vào một script để tạo nội dung cốt lõi và đường dẫn dự phòng.

### 9.3. Bàn phím và kích thước khung

- Dùng Tab để đến iframe và các điều khiển bên trong; hành vi focus phụ thuộc trình duyệt và nội dung con.
- Tránh đặt iframe có chiều cao quá nhỏ khiến người dùng không đọc được nội dung hoặc phải cuộn lồng quá nhiều.
- Kiểm tra trên màn hình hẹp, zoom lớn và khi CSS không tải.
- Không cố dùng `tabindex="-1"` trên mọi iframe chỉ để “bỏ qua” một nội dung mà người dùng có thể cần thao tác; điều này có thể làm khó tiếp cận.
- Nếu nội dung nhúng có popup hoặc điều hướng trang trên cùng, hãy giúp người dùng hiểu rõ chuyện gì sẽ xảy ra.

`sandbox` quyết định các giới hạn nhất định, **không tự bảo đảm giao diện bên trong iframe có nhãn, focus và bàn phím tốt**. Khi dùng widget từ bên thứ ba, cần đánh giá chính trải nghiệm của widget, không chỉ cú pháp HTML bên ngoài.

## 10. Kiểm thử sandbox và gỡ lỗi

Hãy dùng một tài liệu thử nghiệm **do bạn kiểm soát** để kiểm tra quyền. Đừng thử khai thác website ngoài hoặc tự ý thay đổi cấu hình của tài liệu bên thứ ba.

### Quy trình kiểm tra có hệ thống

1. **Quan sát HTML:** iframe có thuộc tính `sandbox` không? Giá trị rỗng hay danh sách token? Có token lạ hoặc sai chính tả không?
2. **Kiểm tra URL:** `src` có được phân giải đúng không? Trang ngoài có hỗ trợ nhúng không? Có `srcdoc` được ưu tiên sử dụng không?
3. **Mở DevTools → Elements:** xác nhận thuộc tính ở DOM và kiểm tra iframe có tải một tài liệu con không.
4. **Mở DevTools → Network:** quan sát Request URL, HTTP status, chuyển hướng, CSS/JS/media của trang con và lỗi kết nối. Lưu ý iframe có thể được tải lười nên cần cuộn đến vùng của nó.
5. **Mở DevTools → Console:** nếu script hoặc API bị giới hạn, trình duyệt có thể ghi thông báo liên quan sandbox, CSP, Permissions Policy hoặc Same-Origin Policy.
6. **Thử chức năng cần thiết:** ví dụ biểu mẫu có gửi được không, một liên kết trong iframe có dẫn đúng vị trí không, popup có mở không.
7. **Thử vô hiệu hóa JavaScript/CSS hoặc làm chậm mạng:** nội dung của trang cha, liên kết dự phòng và mô tả còn có ích không?
8. **Kiểm tra accessibility:** mỗi iframe có title rõ ràng, có thể tiếp cận qua bàn phím và đọc hiểu nội dung cần thiết không?

### Ví dụ bảng kiểm quyền

| Trường hợp | Cấu hình iframe | Điều cần kiểm tra |
| --- | --- | --- |
| Bản xem trước tĩnh | `sandbox=""` | HTML có hiển thị; script và biểu mẫu không được tự nới quyền. |
| Nội dung cần script nhưng không cần origin gốc | `sandbox="allow-scripts"` | Script hoạt động trong giới hạn, API phụ thuộc origin có thể lỗi. |
| Biểu mẫu chỉ dùng HTML | `sandbox="allow-forms"` | Quyền gửi biểu mẫu được nới; kiểm tra chính sách máy chủ, cookie/CSRF và URL đích. |
| Widget mở tài liệu ở tab mới | `sandbox="allow-scripts allow-popups"` | Popup có xuất hiện khi điều kiện cho phép, và hạn chế sandbox có thể theo sang popup. |
| Nội dung cùng origin chưa tin cậy | **Không** cấp bừa `allow-scripts allow-same-origin` | Xem lại mô hình cô lập trước khi cho thực thi mã. |
| Tài liệu ngoài có `frame-ancestors` nghiêm ngặt | Dù sandbox thế nào | Có thể bị chặn nhúng; dùng liên kết mở trên trang gốc. |

### Phân biệt nhóm nguyên nhân lỗi

| Triệu chứng | Nguyên nhân có thể | Hướng khắc phục |
| --- | --- | --- |
| Khung hiển thị trắng, Console báo từ chối frame | CSP `frame-ancestors` hoặc `X-Frame-Options` của trang đích | Xin phép/cấu hình từ nhà cung cấp hoặc mở trang ngoài. |
| Khung được tạo nhưng script không chạy | `sandbox` không có `allow-scripts`, hoặc CSP khác chặn script | Xác minh script có thực sự cần; mở đúng quyền khi chấp nhận rủi ro. |
| Script chạy nhưng localStorage báo lỗi | Opaque origin hoặc chính sách lưu trữ | Xem lại nhu cầu origin và cách tổ chức origin riêng. |
| Form hiển thị nhưng không gửi | Thiếu `allow-forms` hoặc lỗi URL/chính sách server | Xác minh biểu mẫu và nới quyền có mục tiêu. |
| Popup không mở | Thiếu `allow-popups`, bị chặn popup hoặc thiếu tương tác người dùng | Kiểm tra yêu cầu thực; không mở quyền vô hạn. |
| Widget không dùng được camera/fullscreen | Permissions Policy, quyền người dùng, sandbox hay API hỗ trợ | Kiểm tra `allow`, header/chính sách và khả năng hỗ trợ. |
| Iframe không xuất hiện ngay lúc tải | `loading="lazy"`, mạng chậm, URL lỗi | Cuộn tới iframe; xem Network và liên kết dự phòng. |
| URL mở trực tiếp được nhưng không nhúng được | Trang đích cấm nhúng | Không coi URL hợp lệ là đủ điều kiện được nhúng. |

**Chú ý:** Việc thay đổi `sandbox` bằng JavaScript ở trang cha trong lúc iframe đang hiển thị không đồng nghĩa mọi hạn chế của **tài liệu đã tải** lập tức thay đổi. Tùy ngữ cảnh cần điều hướng hoặc tải lại iframe để nhận hiệu lực chính sách mong muốn. Vì vậy nên cấu hình quyền rõ ràng **ngay trong HTML trước khi tải nội dung** và kiểm tra bằng một lần tải mới.

## 11. Các sai lầm thường gặp

**Sai lầm 1 — Nghĩ `sandbox=""` nghĩa là “không giới hạn”.** Thực tế, có thuộc tính sandbox nhưng không có token là tình huống bị hạn chế mạnh nhất bởi thuộc tính này.

**Sai lầm 2 — Viết `sandbox="false"` để tắt.** `false` không phải token hợp lệ; muốn không áp giới hạn do thuộc tính này tạo, phải **bỏ thuộc tính**, sau khi đã đánh giá rủi ro.

**Sai lầm 3 — Cấp mọi token `allow-*` để widget chạy bằng mọi giá.** Như vậy làm mất ý nghĩa của nguyên tắc quyền tối thiểu. Cần hiểu chức năng và mức tin cậy trước khi nới quyền.

**Sai lầm 4 — Gắn `allow-same-origin` cho iframe ngoài rồi nghĩ nó thành cùng origin với trang cha.** Same-Origin Policy vẫn phân biệt các host/scheme/port khác nhau.

**Sai lầm 5 — Kết hợp `allow-scripts` và `allow-same-origin` cho HTML cùng origin chưa tin cậy.** Điều này có thể khiến sandbox không còn là cơ chế cô lập đáng tin như kỳ vọng.

**Sai lầm 6 — Cho rằng `sandbox` ngăn mọi yêu cầu mạng, cookie hoặc theo dõi.** Các lớp bảo mật và quyền riêng tư khác vẫn quyết định hành vi; sandbox không phải công tắc “không có mạng”.

**Sai lầm 7 — Nhầm `allow="fullscreen"` với `sandbox="allow-scripts"`.** Chúng điều khiển những nhóm quyền khác nhau; không thể thay thế nhau.

**Sai lầm 8 — Thấy URL chạy khi mở trực tiếp rồi kết luận iframe phải chạy.** CSP `frame-ancestors` hoặc `X-Frame-Options` có thể từ chối việc nhúng dù trang đích hợp lệ.

**Sai lầm 9 — Chỉ chèn một iframe, không có tiêu đề hoặc liên kết dự phòng.** Khi trang nhúng lỗi, người dùng không biết nội dung cần xem là gì hoặc mở nó ở đâu.

**Sai lầm 10 — Tin rằng `title` của iframe là bản thay thế toàn bộ nội dung.** `title` đặt tên khung, không thay thế biểu đồ, video, biểu mẫu hoặc các bước hướng dẫn bên trong.

**Sai lầm 11 — Đưa HTML chưa đáng tin cậy vào `srcdoc` rồi mở mọi quyền.** Cần xử lý nội dung theo mô hình tin cậy rõ ràng và dùng nhiều lớp phòng vệ.

**Sai lầm 12 — Kiểm tra mỗi giao diện nhìn thấy.** Phải kiểm tra hành vi thật, quyền truy cập, HTTP/CSP, bàn phím và cách hoạt động khi CSS/JS/tài nguyên nhúng bị lỗi.

## 12. Thực hành

### Bài 1 — Phân biệt có và không có `sandbox`

Cho ba iframe:

~~~html
<iframe src="/docs/preview" title="Khung A"></iframe>

<iframe src="/docs/preview" title="Khung B" sandbox></iframe>

<iframe
  src="/docs/preview"
  title="Khung C"
  sandbox="allow-scripts">
</iframe>
~~~

Hãy cho biết:

1. Khung nào **không chịu các hạn chế riêng do thuộc tính `sandbox` áp dụng**?
2. Khung nào bị hạn chế mạnh nhất từ thuộc tính này?
3. Khung nào có thể chạy script trong tài liệu con nhưng vẫn bị hạn chế về origin do sandbox?
4. Liệu khung không sandbox có thể tùy ý đọc DOM từ một origin hoàn toàn khác không? Vì sao?

### Bài 2 — Chọn token tối thiểu

Xét ba tình huống độc lập, chỉ chọn token cần thiết theo mô tả:

- **A:** Bản xem trước HTML tĩnh, không script, không biểu mẫu, không popup.
- **B:** Một widget cần chạy JavaScript để hiển thị biểu đồ, **không** cần gửi biểu mẫu hoặc quyền lưu trữ theo origin.
- **C:** Một biểu mẫu HTML đơn giản, server-side, không JavaScript, cần gửi nội dung đến URL của hệ thống.

Viết `<iframe>` cho từng trường hợp với `sandbox` thích hợp. Nêu ít nhất một hạn chế còn tồn tại và một điều cần thử nghiệm thực tế.

### Bài 3 — Nhận diện cấu hình nguy hiểm

Trang cha có URL `https://hoc.example.org/bai-hoc`. Một đoạn HTML chưa đáng tin được phục vụ tại `https://hoc.example.org/preview` và được nhúng:

~~~html
<iframe
  src="/preview"
  title="Xem trước nội dung do người dùng gửi"
  sandbox="allow-scripts allow-same-origin">
</iframe>
~~~

Giải thích:

1. Vì sao hai token này kết hợp có nguy cơ làm giảm hiệu quả sandbox?
2. Nếu chỉ cần hiển thị HTML tĩnh, nên thay đổi thế nào?
3. Nếu bắt buộc chạy script không đáng tin, cần cân nhắc tách origin và những biện pháp nào khác?

### Bài 4 — Sửa iframe bị chặn nhúng

Bạn muốn nhúng `https://secure.example.net/account` nhưng DevTools ghi một lỗi về chính sách `frame-ancestors` từ trang đích, trong khi URL mở trực tiếp vẫn hoạt động.

- Có nên thêm `allow-same-origin`, `allow-scripts` hoặc xóa toàn bộ sandbox chỉ để vượt lỗi không?
- Nên cung cấp phương án nào cho người dùng?
- Chính sách nào do **trang đích** kiểm soát trường hợp này?

### Bài 5 — Thiết kế trang có phương án dự phòng

Tạo một trang HTML tiếng Việt có:

1. `<h1>` mô tả bài học.
2. `<h2>` đặt tên một ví dụ nhúng.
3. `<iframe>` có `title` rõ ràng, `width`/`height` và `sandbox=""` cho nội dung tĩnh.
4. Một đoạn văn giải thích nội dung người dùng nên thấy.
5. Nếu dùng `src` ngoài, thêm liên kết **mở trực tiếp tài liệu** ngay dưới iframe.

Thử chặn CSS, JavaScript và URL khung trong DevTools. Ghi rõ thành phần nào vẫn dùng được, thành phần nào mất, và vì sao.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Khung A không có sandbox do thuộc tính HTML này; khung B có sandbox rỗng nên các hạn chế mặc định được áp dụng; khung C có thể chạy script theo token cho phép nhưng không được xem là giữ nguyên origin vì thiếu `allow-same-origin`. Cả ba vẫn chịu Same-Origin Policy, CSP và những giới hạn khác khi phù hợp.

**Bài 2:** A dùng `sandbox=""`; B dùng `sandbox="allow-scripts"`; C dùng `sandbox="allow-forms"`. Với C phải kiểm tra URL xử lý, CSRF và cookie nếu có; với B phải kiểm tra script có phụ thuộc lưu trữ, popup hoặc API khác không. Không giả định chỉ thêm token sẽ bảo đảm ứng dụng chạy.

**Bài 3:** Vì nội dung cùng origin vừa có thể chạy script vừa không bị ép opaque origin, nó có thể làm mất hiệu quả cô lập theo những cách mà HTML Standard cảnh báo. Nếu chỉ cần HTML tĩnh, bỏ `allow-scripts` và cân nhắc sandbox rỗng. Nếu bắt buộc chạy script chưa tin cậy, cân nhắc origin tách biệt, giới hạn quyền, CSP và biện pháp kiểm soát/sanitization theo ngữ cảnh.

**Bài 4:** Không. `frame-ancestors` là chính sách của trang được nhúng, không phải hạn chế sandbox mà trang cha có thể tự nới để vượt qua. Nên tôn trọng chính sách của dịch vụ và cung cấp liên kết mở tài khoản trên trang gốc.

**Bài 5 — Một ví dụ:**

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Thực hành sandbox trong HTML</title>
  </head>
  <body>
    <main>
      <h1>Thực hành tài liệu nhúng</h1>
      <section>
        <h2>Xem trước nội dung tĩnh</h2>
        <p>Khung bên dưới hiển thị tiêu đề “Xin chào”.</p>

        <iframe
          title="Bản xem trước: Xin chào"
          sandbox=""
          width="480"
          height="180"
          srcdoc="<h1>Xin chào</h1>">
        </iframe>
      </section>
    </main>
  </body>
</html>
~~~

Vì ví dụ dùng `srcdoc` cố định nên không có URL ngoài để mở. Nếu thay bằng `src="https://docs.example.net/..."`, cần cung cấp liên kết trực tiếp và kiểm tra nguồn có cho phép nhúng không.

</details>

## Ghi nhớ

`<iframe sandbox>` giới hạn một tài liệu nhúng. **Có `sandbox` rỗng là trạng thái giới hạn mạnh; không có thuộc tính mới là không áp lớp giới hạn này.** Mỗi token `allow-*` nới một quyền cụ thể, không miễn các chính sách khác. Đặc biệt, **tránh `allow-scripts allow-same-origin` để cô lập HTML/JavaScript chưa tin cậy cùng origin**. Cần phân biệt sandbox với Same-Origin Policy, Permissions Policy và CSP; đặt tên iframe bằng `title`, có nội dung giải thích và liên kết dự phòng. Kiểm tra quyền bằng chức năng thực, DevTools và tình huống tải lỗi thay vì chỉ nhìn giao diện.

## Tài liệu tham khảo

- [WHATWG HTML Standard — The iframe element](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element)
- [WHATWG HTML Standard — The sandbox attribute](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#attr-iframe-sandbox)
- [MDN — iframe element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP)
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Permissions_Policy)
- [MDN — window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage)
- [W3C WAI — Frames](https://www.w3.org/WAI/legacy/uaag10-techs/#iframe)

