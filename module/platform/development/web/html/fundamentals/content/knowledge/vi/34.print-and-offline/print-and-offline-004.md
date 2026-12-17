# Kiểm tra liên kết, điều hướng và tài nguyên của trang trợ giúp trong WebView hoặc kiosk

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Phân biệt việc mở trang trợ giúp trong **trình duyệt thông thường**, **WebView nhúng trong ứng dụng** và **kiosk** có giới hạn điều hướng, mạng hoặc phần cứng.
2. Xác định đường đi hợp lệ từ trang chính đến từng mục trợ giúp, các liên kết nội bộ, liên kết ngoài và liên kết quay lại; kiểm tra được chúng trong cả trạng thái trực tuyến và ngoại tuyến.
3. Hiểu cách `href`, URL tương đối/tuyệt đối, `#fragment`, `<base>`, lịch sử điều hướng và URL scheme ảnh hưởng tới một trang được đóng gói hoặc phục vụ bởi ứng dụng.
4. Lập danh sách phụ thuộc của trang: **HTML, CSS, JavaScript, ảnh, biểu tượng, font, tệp tải xuống và nội dung nhúng**, từ đó nhận diện tài nguyên có thể thiếu khi mất mạng.
5. Thiết kế HTML-first: heading, danh sách, bảng, liên kết và hướng dẫn thiết yếu vẫn đọc/điều hướng được khi CSS/JavaScript không tải hoặc bị vô hiệu hóa.
6. Kiểm tra các trường hợp đặc biệt như `target="_blank"`, `mailto:`, `tel:`, liên kết ra trình duyệt ngoài, tab mới không được phép, phím Back/Escape, phiên kiosk không có nút Back và điều hướng bằng bàn phím/cảm ứng.
7. Phân biệt **bộ nhớ đệm**, **gói tài nguyên đi kèm ứng dụng**, **service worker** và **offline fallback**; không coi việc một trang từng tải thành công là bảo đảm sẽ chạy ngoại tuyến.
8. Xây dựng bảng kiểm thử đa trạng thái: mạng chậm, mất mạng từ trước, mất mạng giữa chừng, link sai, tài nguyên 404, trình duyệt/WebView khác nhau, kiosk bị khóa và tài liệu in.
9. Dùng DevTools, Network, Console cùng kiểm tra thủ công để tìm request bị lỗi, URL sai, bất thường về focus, khả năng tiếp cận và hành vi điều hướng.
10. Diễn đạt kết quả kiểm thử cụ thể: **hành động nào thành công, ở môi trường nào, dựa trên bằng chứng gì**; không suy từ việc HTML có mặt rằng toàn bộ tính năng đã hoạt động.

Đây là bài của chương **In và đọc ngoại tuyến** trong module **WEB_HTML**. Mục tiêu của module là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, bao gồm cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi tải chậm hoặc gặp lỗi. Trang trợ giúp trong WebView/kiosk là một bài kiểm tra thực tế của toàn bộ những năng lực đó.

## 1. Tình huống: trang trợ giúp mở được nhưng người dùng vẫn mắc kẹt

Một kiosk tự phục vụ tại sảnh có nút **Trợ giúp**. Người dùng bấm nút và thấy:

~~~text
TRỢ GIÚP SỬ DỤNG KIOSK
  1. Bắt đầu giao dịch
  2. Sửa thông tin
  3. Nhận biên nhận
  4. Liên hệ hỗ trợ
~~~

Lần thử trên máy lập trình với Internet hoạt động hoàn hảo. Tuy nhiên, khi chuyển sang kiosk thật:

- Nút “Đọc cách in biên nhận” mở tab mới nhưng WebView không có giao diện tab.
- Ảnh hướng dẫn nằm ở CDN nên không xuất hiện khi đường truyền mất.
- Link `/help/receipt` dẫn đến màn hình trắng vì ứng dụng chỉ đóng gói một tệp `help/index.html`.
- Nút “Quay lại” dùng `history.back()` nhưng cửa sổ WebView vừa được mở nên không có trang trước trong history.
- Link `mailto:` không có ứng dụng email nào xử lý trên thiết bị kiosk.
- Phần hướng dẫn duy nhất nằm trong một vùng JavaScript dựng từ API và không tải được khi ngoại tuyến.
- Trên máy cảm ứng không có bàn phím, hướng dẫn chỉ nói “Nhấn phím Esc”.

**Trang tải được không đồng nghĩa trang trợ giúp dùng được.** Tiêu chí đạt cần xét **nội dung, điều hướng, nguồn tài nguyên và lối thoát** trong môi trường cuối cùng, không chỉ nhìn ảnh chụp màn hình.

### Mục tiêu tối thiểu của trang trợ giúp

Một người dùng cần có khả năng:

1. **Đến** trang trợ giúp từ luồng chính.
2. **Biết mình đang ở đâu** nhờ tiêu đề và cấu trúc rõ ràng.
3. **Tìm** mục liên quan bằng mục lục và liên kết có tên dễ hiểu.
4. **Đọc** hướng dẫn quan trọng khi mất mạng hoặc tài nguyên phụ hỏng.
5. **Quay lại** ứng dụng hoặc màn hình chính bằng một đường thao tác đáng tin.
6. **Biết phải làm gì** khi một tính năng cần mạng, email, điện thoại, in hoặc trợ giúp trực tiếp không khả dụng.

## 2. WebView, kiosk và trình duyệt thường khác nhau ở điểm nào?

**WebView** là thành phần trình bày nội dung web bên trong một ứng dụng chủ. Nó có khả năng xử lý HTML, CSS và JavaScript, nhưng **quy tắc điều hướng, quyền truy cập thiết bị, xử lý URL và vòng đời** còn chịu ảnh hưởng ứng dụng chủ, nền tảng và cấu hình.

**Kiosk** là một cách triển khai thiết bị hoặc ứng dụng ở chế độ phục vụ mục đích hẹp, thường giới hạn ứng dụng được mở, thanh địa chỉ, chuyển cửa sổ, bàn phím hoặc khả năng truy cập trang ngoài.

Không nên giả định **mọi WebView** đều có cùng hành vi trên Android, iOS, Windows hoặc hệ điều hành kiosk chuyên dụng.

| Điều cần xét | Trình duyệt đầy đủ | WebView ứng dụng | Kiosk khóa |
| --- | --- | --- | --- |
| Thanh địa chỉ/Back | Thường có giao diện riêng. | Tùy ứng dụng chủ cung cấp. | Có thể bị ẩn/khóa. |
| `target="_blank"` | Thường có tab hoặc cửa sổ mới. | Có thể cần app host xử lý; có thể bị bỏ qua. | Có thể bị chặn hoàn toàn. |
| Liên kết sang app khác | Tùy handler đã đăng ký và quyền. | App chủ thường quyết định có chuyển không. | Có thể không được phép. |
| Truy cập file cục bộ | Phụ thuộc URL/policy trình duyệt. | Có thể có asset bundle và quy tắc riêng. | Thường theo cấu hình quản trị. |
| Mạng và offline | Phụ thuộc cache/SW/lưu trữ. | Phụ thuộc WebView, host, cách gói dữ liệu. | Có thể mất mạng hoặc chỉ cho domain nhất định. |
| DevTools | Thường dễ mở. | Có thể cần bật debugging của host. | Có thể không thể mở tại thiết bị cuối. |
| In hoặc chia sẻ | Có giao diện hệ điều hành tùy thiết bị. | Thường cần host hỗ trợ. | Có thể không có máy in/giao diện in. |
| Focus/keyboard | Theo browser và thiết bị. | Có thể chịu ảnh hưởng bàn phím ảo. | Có thể chỉ có cảm ứng hoặc phím vật lý hạn chế. |

**Kết luận thực hành:** Kiểm thử trên browser máy phát triển là **bước đầu**, còn nghiệm thu phải bao gồm **chính WebView/kiosk và cấu hình được giao cho người dùng**.

### Bốn câu hỏi phải biết trước khi test

1. **Trang trợ giúp được mở từ đâu?** URL HTTPS, domain nội bộ, route trong app, gói asset hay tệp file cục bộ?
2. **Thiết bị có mạng ở mức nào?** Có Internet, chỉ có mạng nội bộ, có proxy, thỉnh thoảng mất kết nối, hay luôn offline?
3. **Điều hướng ra ngoài được xử lý bởi ai?** WebView, ứng dụng chủ, trình duyệt hệ thống hoặc bị khóa?
4. **Người dùng có cách quay về không?** Nút hiển thị trong HTML, phím Back của thiết bị, nút trong app host hay một điều khiển phần cứng?

Nếu chưa có thông tin, hãy lập ma trận cần xác minh. Đừng ghi “đã hỗ trợ” chỉ vì browser mặc định làm được.

## 3. Xây dựng bản đồ liên kết của trang trợ giúp

Trước khi viết mã hoặc sửa CSS, hãy xác định **các điểm đến và đường đi**.

Ví dụ một trang trợ giúp gồm bốn mục:

~~~text
Ứng dụng chủ / Màn hình chính
          |
          v
      Trang trợ giúp
          |
          +----> #start       Bắt đầu giao dịch
          |
          +----> #edit        Sửa thông tin
          |
          +----> #receipt     Xem/in biên nhận
          |
          +----> #contact     Liên hệ hỗ trợ
          |
          +----> Link quay về app
          |
          +----> Tài liệu ngoài (nếu host cho phép)
~~~

Đối với từng liên kết, ghi:

| Liên kết | Loại | Đích cần có | Khi ngoại tuyến | Khi kiosk chặn điều hướng |
| --- | --- | --- | --- | --- |
| “Bắt đầu giao dịch” | Fragment cùng trang | `#start` | Vẫn hoạt động nếu HTML hiện có. | Thường không cần mở ứng dụng khác. |
| “Sửa thông tin” | Fragment cùng trang | `#edit` | Vẫn hoạt động nếu HTML hiện có. | Thường vẫn ở trong trang trợ giúp. |
| “Xem/in biên nhận” | Fragment cùng trang | `#receipt` | Đọc hướng dẫn được. | Hành động in thật cần kiểm tra thiết bị. |
| “Tài liệu chi tiết” | Trang HTML khác | URL/asset thật | Chỉ hoạt động offline nếu dữ liệu được cung cấp. | Có thể chặn nếu ngoài phạm vi. |
| “Mở nhà cung cấp” | HTTPS ngoài | Trang mạng | Không bảo đảm. | Có thể bị chặn/chuyển ra hệ thống. |
| “Gửi email hỗ trợ” | `mailto:` | Ứng dụng mail handler | Không đảm bảo gửi được. | Có thể không có app mail. |
| “Quay về ứng dụng” | Hành động app host/đường HTML cụ thể | Màn hình chính | Phải được thiết kế. | Không dựa vào browser Back giả định. |

### Một link “đúng” phải đạt bốn điều kiện

- **Đúng đích:** URL giải quyết đến nơi dự định, không 404/không trắng màn hình.
- **Đúng ngữ nghĩa:** văn bản link nói rõ hành động hoặc điểm đến, không chỉ “nhấn đây”.
- **Đúng môi trường:** host cho phép điều hướng và có handler phù hợp.
- **Có lối thoát:** người dùng không bị kẹt sau khi mở link.

## 4. Liên kết fragment trong một trang trợ giúp

Với nội dung trợ giúp không quá dài, **một tệp HTML có mục lục fragment** là lựa chọn bền vững khi triển khai offline.

~~~html
<nav aria-label="Mục lục trợ giúp">
  <ol>
    <li><a href="#start">Bắt đầu giao dịch</a></li>
    <li><a href="#edit">Sửa thông tin</a></li>
    <li><a href="#receipt">Biên nhận</a></li>
    <li><a href="#contact">Liên hệ hỗ trợ</a></li>
  </ol>
</nav>

<main>
  <h1>Hướng dẫn sử dụng kiosk</h1>

  <section aria-labelledby="start">
    <h2 id="start">Bắt đầu giao dịch</h2>
    <p>Chọn chức năng mong muốn từ màn hình chính.</p>
  </section>

  <section aria-labelledby="edit">
    <h2 id="edit">Sửa thông tin</h2>
    <p>Kiểm tra các trường cần sửa trước khi xác nhận.</p>
  </section>

  <section aria-labelledby="receipt">
    <h2 id="receipt">Biên nhận</h2>
    <p>Kiểm tra trạng thái giao dịch trước khi yêu cầu in.</p>
  </section>

  <section aria-labelledby="contact">
    <h2 id="contact">Liên hệ hỗ trợ</h2>
    <p>Đọc thông tin hỗ trợ được hiển thị tại thiết bị.</p>
  </section>
</main>
~~~

### Vì sao fragment thường phù hợp offline?

`href="#receipt"` nhắm đến một phần tử `id="receipt"` trong **tài liệu hiện tại**; trình duyệt không cần tải một HTML document mới chỉ để tìm mục ấy.

Điều kiện:

1. `id` phải **tồn tại**, viết đúng ký tự.
2. `id` phải **duy nhất** trong tài liệu để đích không mơ hồ.
3. Phần nội dung đích phải có sẵn hoặc được tạo đáng tin trước khi cần điều hướng.
4. Không có script/router của app chủ chặn hoặc xử lý sai fragment.
5. Cách cuộn, focus, tiêu đề và nút quay về đầu phải dùng được trên thiết bị mục tiêu.

### Fragment không tự bảo đảm mọi trải nghiệm focus

Khi người dùng nhấn link fragment, browser thường cuộn đến đích, nhưng thứ tự focus, thông báo của trình đọc màn hình và cách xử lý trong WebView có thể khác theo ngữ cảnh. Hãy kiểm tra **thực tế** bằng Tab, công nghệ hỗ trợ và thao tác cảm ứng.

Không cần tạo nút JavaScript để mô phỏng fragment nếu một liên kết HTML gốc đã làm việc.

### Một đoạn kiểm tra fragment bằng Console

~~~js
const fragmentLinks = [
  ...document.querySelectorAll('a[href^="#"]')
];

const results = fragmentLinks.map((link) => {
  const hash = link.getAttribute("href");
  const id = hash.slice(1);
  return {
    label: link.textContent.trim(),
    hash,
    found: id === "" ||
      document.getElementById(decodeURIComponent(id)) !== null
  };
});

console.table(results);
~~~

Đây là **kiểm tra sơ bộ**, chỉ áp dụng cho trường hợp fragment đơn giản và giả định `decodeURIComponent` nhận chuỗi phần trăm hợp lệ. Một liên kết có fragment chứa dấu phần trăm không hợp lệ có thể ném lỗi nếu đưa thẳng qua decoder; công cụ test thật cần `try/catch`. Liên kết `href="#"` cũng có ý nghĩa khác liên kết đến một ID cụ thể.

### Link quay về đầu trang

~~~html
<a href="#top">Trở về đầu trang trợ giúp</a>
~~~

với:

~~~html
<body id="top">
~~~

hoặc một phần tử tiêu đề/id phù hợp ở đầu nội dung. Không chỉ dùng một biểu tượng mũi tên mà không có tên truy cập.

## 5. URL tương đối, URL tuyệt đối và đường dẫn khi đóng gói trang

Đường dẫn là một nguyên nhân chính khiến trang trông đúng trên máy phát triển nhưng lỗi trong kiosk.

Giả sử trang đang mở từ:

~~~text
https://help.example.org/app/help/index.html
~~~

Các ví dụ:

| `href` hoặc `src` | URL được giải quyết (minh họa) | Điều cần cân nhắc |
| --- | --- | --- |
| `#receipt` | Cùng tài liệu + fragment | Không yêu cầu document khác nếu đích đã có. |
| `images/receipt.webp` | `https://help.example.org/app/help/images/receipt.webp` | Tương đối với thư mục chứa document. |
| `../shared/logo.svg` | `https://help.example.org/app/shared/logo.svg` | Phụ thuộc vị trí thư mục. |
| `/images/logo.svg` | `https://help.example.org/images/logo.svg` | **Root-relative**, không theo thư mục help. |
| `https://cdn.example.org/help.css` | Domain ngoài | Ngoại tuyến/kiosk firewall có thể chặn. |
| `help.html` | `https://help.example.org/app/help/help.html` | Phải có file/route thật. |

### Phân biệt đường dẫn thư mục với document path

Nếu trang được mở dưới route:

~~~text
https://help.example.org/app/help/
~~~

thì `images/receipt.webp` có thể trỏ vào thư mục help như mong muốn.

Nhưng nếu route không có dấu slash cuối:

~~~text
https://help.example.org/app/help
~~~

quy tắc giải URL tương đối có thể coi `help` như một **segment tài liệu**, nên `images/receipt.webp` được giải theo thư mục `/app/`. Đây là lý do route, redirect slash và `<base>` phải được kiểm tra thay vì suy từ mắt nhìn.

### `<base href>` thay đổi tất cả URL tương đối

~~~html
<head>
  <base href="https://help.example.org/app/help/">
</head>
~~~

Thẻ `base` có thể thay đổi cách giải quyết `href` và `src` tương đối, **bao gồm hành vi của link fragment như `href="#receipt"`**: thay vì bảo đảm ở chính document hiện tại, nó có thể được giải thành một URL dựa trên base và kích hoạt điều hướng ngoài ý định.

**Khuyến nghị:** Trong một trang offline/kiosk đơn giản, **tránh khai báo base nếu không cần**. Nếu app host bắt buộc phải có base, kiểm tra **từng URL và fragment** với base đó.

### Không mặc định dùng đường dẫn bắt đầu bằng slash

Trong bản build web chạy tại domain root, `/css/help.css` có thể đúng. Nhưng trong một WebView tải nội dung từ:

~~~text
https://appassets.example/help/index.html
~~~

hoặc từ một URL do host ánh xạ sang asset nội bộ, `/css/help.css` chỉ đúng nếu host **có mapping root tương ứng**. Nếu gói file nằm trong `help/css/help.css`, dùng `./css/help.css` hoặc đường dẫn do host quy định có thể phù hợp hơn.

### Khi cần xác minh URL thật

~~~js
const img = document.querySelector("#receipt-image");
console.log("URL khai báo:", img?.getAttribute("src"));
console.log("URL đã resolve:", img?.src);
console.log("Base của document:", document.baseURI);
console.log("Document URL:", document.URL);
~~~

Không coi chuỗi `getAttribute("src")` là URL cuối cùng browser gửi request. Thuộc tính đó có thể là tương đối; property `img.src` phản ánh URL đã được giải quyết theo ngữ cảnh tài liệu.

## 6. Các URL scheme và việc mở ứng dụng khác

Một trang trợ giúp có thể chứa:

~~~html
<a href="https://example.org/docs">Tài liệu trực tuyến</a>
<a href="mailto:support@example.org">Gửi email hỗ trợ</a>
<a href="tel:+84000000000">Gọi số hỗ trợ minh họa</a>
~~~

**Chú ý:** `support@example.org` và số điện thoại trong ví dụ **không phải thông tin hỗ trợ thật**. Chúng được dùng để minh họa URL scheme; khi triển khai phải thay bằng dữ liệu đã xác minh.

### Khác biệt theo scheme

| Scheme/loại URL | Chức năng | Rủi ro khi trong WebView/kiosk |
| --- | --- | --- |
| `https:` | Điều hướng web qua HTTPS. | Mất mạng, chặn domain, yêu cầu đăng nhập, host không cho mở ngoài. |
| `http:` | Web không mã hóa kết nối. | Có thể bị chính sách chặn; không phù hợp khi truyền dữ liệu nhạy cảm. |
| `mailto:` | Yêu cầu mở app email phù hợp. | Không có mail client, kiosk không cho mở app ngoài hoặc không có kết nối gửi. |
| `tel:` | Yêu cầu handler điện thoại. | Máy không có chức năng gọi, thiếu SIM/permission/handler. |
| `file:` | Truy cập tài nguyên cục bộ theo môi trường. | Khác nhau về quyền, phạm vi truy cập, CORS và bảo mật. |
| Custom app scheme | Điều hướng tới route native cụ thể. | Chỉ hoạt động nếu app host đã đăng ký và xử lý đúng, cần chính sách cho phép. |
| `javascript:` | Có thể chạy code khi được dùng làm URL. | **Không** được dùng cho liên kết trợ giúp; không chấp nhận từ dữ liệu người dùng. |

### Nguyên tắc xử lý liên kết ngoài

1. **Nêu rõ** nếu hành động cần Internet hoặc rời ứng dụng.
2. **Không mặc định** WebView sẽ mở app phù hợp.
3. Đảm bảo host xử lý scheme **theo allowlist**, không chuyển tiếp tùy ý chuỗi bất kỳ thành intent/hành động hệ thống.
4. Có phương án offline: thông tin văn bản, hướng dẫn liên hệ trực tiếp, hoặc đường trở lại trang trợ giúp.
5. Không nhúng URL có token/định danh nhạy cảm vào link mở ra ngoài nếu không có thiết kế bảo mật tương ứng.

### Nếu kiosk không thể mở email

Thay vì chỉ hiển thị một nút mail:

~~~html
<section aria-labelledby="contact-title">
  <h2 id="contact-title">Nhận hỗ trợ</h2>
  <p>
    Nếu thiết bị không mở được ứng dụng email, vui lòng liên hệ
    nhân viên tại quầy trợ giúp của địa điểm này.
  </p>
  <p>
    <a href="mailto:support@example.org">
      Mở ứng dụng email nếu thiết bị cho phép
    </a>
  </p>
</section>
~~~

Khi sản phẩm thực sự có địa chỉ hoặc số hỗ trợ, cung cấp **thông tin xác minh được** dưới dạng văn bản cùng đường liên hệ phù hợp. Không invent số điện thoại hay email thật trong tài liệu xuất bản.

## 7. `target="_blank"` và cửa sổ mới trong môi trường nhúng

Một liên kết:

~~~html
<a
  href="https://example.org/docs"
  target="_blank"
  rel="noopener noreferrer">
  Mở tài liệu trực tuyến trong cửa sổ mới
</a>
~~~

Trong trình duyệt đầy đủ, giá trị `_blank` thường yêu cầu một context mới. Nhưng trong **WebView hoặc kiosk**, app host có thể:

- Cho phép cửa sổ mới.
- Chuyển sang browser ngoài.
- Mở trong cùng WebView.
- Chặn hành động hoặc không triển khai callback tạo cửa sổ.

**Không thể kết luận bằng HTML thuần rằng `target="_blank"` luôn hoạt động.**

### Khi link phải giữ người dùng ở kiosk

Nếu tài liệu thuộc phạm vi app và cần hoạt động offline, thường ưu tiên **điều hướng trong cùng view** hoặc fragment thay vì dựa vào tab mới.

~~~html
<a href="#receipt">Đọc hướng dẫn biên nhận trong trang này</a>
~~~

### Khi thật sự mở nguồn ngoài

Văn bản liên kết nên báo trước:

~~~html
<a
  href="https://example.org/docs"
  target="_blank"
  rel="noopener noreferrer">
  Mở tài liệu trực tuyến bên ngoài kiosk (cần mạng)
</a>
~~~

Host phải có hành vi rõ ràng: cho phép, cảnh báo, chuyển qua browser được quản lý, hoặc từ chối có thông báo hữu ích. Dùng `rel="noopener"` để hạn chế tham chiếu tới cửa sổ mở; `noreferrer` điều chỉnh thông tin referrer. Các thuộc tính này **không thay thế** chính sách điều hướng của ứng dụng chủ.

### Không giả lập tab bằng JavaScript khi không cần

~~~js
// Không phải giải pháp chung cho WebView/kiosk.
window.open("https://example.org/docs", "_blank");
~~~

Hàm này vẫn phụ thuộc policy popup/cửa sổ và host; có thể bị chặn hoặc mở sai môi trường. Nếu chức năng “mở ngoài” là bắt buộc, cần hợp đồng điều hướng giữa web content và app host, có thử nghiệm trên thiết bị thực tế.

## 8. Quay lại, thoát trợ giúp và lịch sử điều hướng

Trong trang web thông thường, nút Back của trình duyệt là một tiện ích sẵn có. Nhưng kiosk có thể **không hiển thị Back**, còn WebView có thể được mở như một màn hình mới với history riêng.

### Vì sao `history.back()` không phải đường thoát chắc chắn?

~~~js
document.getElementById("back-button").addEventListener("click", () => {
  history.back();
});
~~~

Đoạn mã có thể không đưa người dùng về màn hình chính nếu:

- Trang trợ giúp là mục đầu tiên trong session history của WebView.
- History gồm các fragment trong cùng một trang; Back chỉ quay về fragment trước.
- Ứng dụng chủ đã điều hướng/đặt lại history.
- Kiosk chặn hoặc thay đổi hành vi phần cứng.
- Trang được mở trực tiếp từ một URL/deep link thay vì từ màn hình chính.

**Quy tắc:** “Quay lại” là một **hợp đồng điều hướng cần xác định**, không chỉ là một lệnh JavaScript.

### Ba phương án có mục đích khác nhau

| Phương án | Ví dụ | Phù hợp khi | Giới hạn |
| --- | --- | --- | --- |
| Liên kết HTML đến route rõ ràng | `<a href="/home">Về trang chính</a>` | Route này có thật và host cho phép. | Có thể lỗi offline nếu route không được đóng gói. |
| Liên kết tới điểm đầu trợ giúp | `<a href="#top">Đầu trang trợ giúp</a>` | Cần quay về mục lục cùng document. | **Không** thoát ứng dụng trợ giúp. |
| App host đóng màn hình WebView | Nút native hoặc bridge riêng | App mở trợ giúp trong một màn hình/modal riêng. | Cần triển khai, xác thực và kiểm thử ở phía ứng dụng chủ. |

### Không làm giả một API native chung

Không có một hàm HTML chuẩn nào tên `closeHelpAndGoHome()` hoạt động trên mọi WebView/kiosk. Nếu ứng dụng có bridge như vậy, tên hàm, quyền, dữ liệu gửi và cơ chế trả lỗi phải do **hợp đồng ứng dụng chủ** quy định.

Ví dụ giao diện HTML an toàn khi có route home được đóng gói:

~~~html
<nav aria-label="Điều hướng trang trợ giúp">
  <a href="#top">Về đầu trang</a>
  <a href="./home.html">Về màn hình chính của gói trợ giúp</a>
</nav>
~~~

Chỉ sử dụng `./home.html` nếu **tệp đó thực sự tồn tại** trong gói và được host cho phép. Không giả định route HTML tồn tại nhờ việc đặt link.

### Kiểm thử bốn cách vào trang

1. Mở trợ giúp từ màn hình chính theo luồng bình thường.
2. Mở trực tiếp một fragment như `help.html#contact`.
3. Khởi động lại WebView khi trợ giúp đang mở, nếu ứng dụng hỗ trợ khôi phục state.
4. Mở trợ giúp khi không có mạng hoặc cache.

Mỗi cách vào phải có **đường kết thúc có thể dự đoán**, kể cả khi history rỗng.

### History API không phải bộ định tuyến ngoại tuyến

`history.pushState()` và `history.replaceState()` có thể thay state/URL trong các giới hạn hiện hành, nhưng không tự tạo **route thật trên server** hay file nằm trong gói ứng dụng.

Một trang SPA có thể điều hướng client-side thành:

~~~text
/help/receipt
~~~

và hiển thị đúng lúc đang chạy. Nhưng nếu reload ở URL đó hoặc mở trực tiếp khi offline, server/host có thể không tìm được route. Phải kiểm tra **entry URL**, **rewrite/fallback** và khả năng truy cập khi mở trực tiếp, không chỉ thử một lần click từ màn hình đã khởi tạo.

## 9. Deep link và điều hướng từ màn hình khác của app

Một ứng dụng chủ có thể mở trang trợ giúp ở một mục cụ thể bằng URL:

~~~text
https://help.example.org/help/index.html#receipt
~~~

hoặc URL asset do host ánh xạ:

~~~text
https://appassets.example/help/index.html#receipt
~~~

**Các tên host ở đây chỉ minh họa.** Một app có thể sử dụng origin, scheme hoặc mapping khác theo nền tảng.

### Cần kiểm tra điều gì?

1. URL được host chấp nhận và mở đúng document.
2. Phần `#receipt` được giữ nguyên sau redirect/mapping.
3. ID `receipt` tồn tại và duy nhất.
4. Màn hình cuộn đến đúng vị trí, không bị header cố định che khuất.
5. Khi bấm “Về đầu trang” người dùng đến đúng nội dung.
6. Khi thoát trợ giúp, app quay lại màn hình gọi trợ giúp theo chính sách đã chọn.
7. Sau khi reload/khôi phục màn hình, trạng thái không trở thành một URL mà host không phục vụ được.

### Header dính có thể che tiêu đề đích

Ví dụ CSS:

~~~css
h2[id] {
  scroll-margin-top: 5rem;
}
~~~

`scroll-margin-top` có thể giúp vị trí cuộn đến fragment không bị một header cố định che khuất. Giá trị `5rem` là minh họa; cần đo đúng chiều cao header, phóng to, bàn phím ảo và bố cục thực.

### Không đặt đường dẫn deep link trong thuộc tính `onclick` thay cho link

Hạn chế:

~~~html
<button onclick="goToReceipt()">Hướng dẫn biên nhận</button>
~~~

Nếu công việc chỉ là nhảy tới mục trong cùng tài liệu, dùng:

~~~html
<a href="#receipt">Hướng dẫn biên nhận</a>
~~~

Thẻ anchor hoạt động mà không đòi script và có ngữ nghĩa điều hướng. Chỉ dùng code điều hướng native khi thật sự cần rời WebView, theo API/hợp đồng của app host.

## 10. Kiểm kê tài nguyên: không chỉ kiểm tra file HTML

Một trang trợ giúp có thể mở được offline nhưng thiếu nhiều thành phần phụ:

~~~html
<link rel="stylesheet" href="./assets/help.css">
<script src="./assets/help.js" defer></script>
<img
  src="./assets/receipt-step.webp"
  alt="Hình minh họa vị trí nút in biên nhận"
  width="960"
  height="540">
~~~

### Ma trận phụ thuộc cần ghi trước khi release

| Loại tài nguyên | Cách tham chiếu | Hỏng khi offline có thể gây | Phương án |
| --- | --- | --- | --- |
| HTML gốc | Document URL | Không mở được trợ giúp. | Đóng gói hoặc cung cấp fallback offline có kiểm chứng. |
| CSS cốt lõi | `<link rel="stylesheet">` | Mất bố cục, header che chữ, nội dung khó đọc. | CSS nội bộ/đóng gói và HTML có thứ tự hợp lý. |
| JavaScript phụ | `<script src>` | Nút tìm kiếm/accordion tự viết không hoạt động. | HTML-first; dùng `<details>` và liên kết native khi thích hợp. |
| Ảnh minh họa | `<img src>` | Mất chỉ dẫn trực quan. | Ảnh nội bộ, `alt` có nghĩa và hướng dẫn bằng chữ. |
| Font web | `@font-face src` | Chữ thay font hoặc thiếu glyph. | Font hệ thống/fallback hỗ trợ tiếng Việt. |
| Icon font | CSS font riêng | Biểu tượng mất, nút trống. | Nhãn chữ, icon nội bộ có text thay thế. |
| Video | `<video>`, `<source>` hoặc iframe | Video không phát. | Bản tóm tắt bằng chữ; link khi online. |
| Iframe bên ngoài | `<iframe src>` | Khung trắng/bị chặn, mất nội dung. | Không đặt hướng dẫn cốt lõi trong iframe bên ngoài. |
| API/JSON | `fetch()` | Danh sách hoặc trạng thái không hiện. | Nội dung cốt lõi trong HTML; thông báo offline rõ. |
| Tệp tải xuống | `<a download>` hoặc link PDF | Không tải được tệp. | Đóng gói tài liệu, bản HTML có thể đọc/in nếu cần. |
| CSS background | `background-image: url(...)` | Mất hình, có thể mất chỉ báo hành động. | Không đặt thông tin duy nhất vào background image. |

### Một quy tắc quyết định

**Tài nguyên nào cần để hoàn thành một thao tác trợ giúp thiết yếu thì phải có chiến lược hoạt động hoặc fallback phù hợp với môi trường offline dự kiến.**

Không phải mọi video/ảnh tham khảo đều phải được gói offline. Nhưng nếu hướng dẫn “nhấn nút ở vị trí tô đỏ trong ảnh” mà ảnh không tải, người dùng có thể không thực hiện được tác vụ. Cần mô tả vị trí bằng văn bản hoặc đóng gói ảnh thiết yếu.

### Font tiếng Việt

Trang có thể dùng:

~~~css
body {
  font-family: system-ui, "Segoe UI", Arial, sans-serif;
  line-height: 1.6;
}
~~~

Danh sách font chỉ minh họa fallback; không bảo đảm mọi thiết bị có đủ glyph cho mọi ngôn ngữ. Hãy thử **tiếng Việt có dấu**, ký tự số, dấu câu và font hệ thống thực tế trên kiosk. Nếu font từ CDN không có khi offline, văn bản vẫn cần dễ đọc.

## 11. Tải tài nguyên cục bộ: `file://`, asset mapping và origin

Một lựa chọn phổ biến khi đóng gói trang trợ giúp là để HTML/CSS/JS/ảnh đi cùng ứng dụng. Tuy nhiên, **URL của các file và origin** rất quan trọng.

### Ví dụ cấu trúc gói dự kiến

~~~text
help/
├── index.html
├── css/
│   └── help.css
├── js/
│   └── enhancements.js
└── images/
    ├── start.webp
    └── receipt.webp
~~~

Từ `help/index.html` có thể tham chiếu tương đối:

~~~html
<link rel="stylesheet" href="./css/help.css">
<script src="./js/enhancements.js" defer></script>
<img
  src="./images/receipt.webp"
  alt="Vị trí nhận biên nhận trên máy"
  width="960"
  height="540">
~~~

Các đường dẫn trên chỉ đúng **nếu** app host ánh xạ/tải bundle theo một URL base tương ứng.

### Vì sao `file://` không phải giải pháp chung?

Một trang mở trực tiếp bằng:

~~~text
file:///.../help/index.html
~~~

có thể khác trang phục vụ qua HTTPS về **origin**, quyền truy cập nội dung, khả năng `fetch()`, module scripts, CORS và chính sách bảo mật. Hành vi file-origin **khác nhau giữa các engine/host**.

Không nên tắt các biện pháp bảo mật chung, bật quyền truy cập file tùy ý hoặc nới origin policy chỉ để “làm ví dụ chạy được”.

### Phương án host ánh xạ asset tới một origin được quản lý

Một ứng dụng có thể dùng cơ chế host-provided asset loading để trình bày file đóng gói dưới một origin HTTPS nội bộ/được quản lý. Cách này có thể giúp ứng dụng sử dụng các cơ chế web nhất quán hơn, nhưng **cơ chế cụ thể tùy nền tảng và API WebView**.

Đây không phải hướng dẫn mặc định buộc mọi nền tảng dùng một URL cố định. Khi kiểm thử, yêu cầu nhóm phát triển ứng dụng chủ cung cấp:

- **Entry URL** chính xác của trang trợ giúp.
- **Origin/scheme** mà WebView nhìn thấy.
- **Root asset mapping** cho các đường dẫn `/` và `./`.
- Quy tắc tải **nhiều tài liệu HTML**, nếu có.
- Cấu hình cho phép điều hướng nội bộ/ngoại bộ.
- Hỗ trợ/tùy chọn cho service worker, cache và storage.
- Cách bật remote debugging và xem log khi thiết bị bị khóa.

### Không nhầm “đã copy file vào ứng dụng” với “URL giải quyết đúng”

Bạn có thể đóng gói `receipt.webp` trong bundle nhưng `src="/images/receipt.webp"` lại trỏ tới một root khác với cấu trúc bundle. Kết quả vẫn là **404 hoặc resource not found**. Phải quan sát URL sau khi resolve và response thực tế.

## 12. Offline thực sự: bundle, cache, service worker và fallback

Các giải pháp có mục tiêu khác nhau:

| Cơ chế | Nó cung cấp điều gì? | Điều không tự bảo đảm |
| --- | --- | --- |
| Tệp HTML/asset đóng gói trong ứng dụng | Nội dung có mặt trước khi người dùng kết nối mạng, nếu host phục vụ được. | Không tự bảo đảm mọi URL và điều hướng được map đúng. |
| HTTP cache của trình duyệt | Có thể dùng lại những response theo chính sách cache. | Không bảo đảm chưa từng tải vẫn có dữ liệu; cache có thể bị xóa/hết hạn. |
| Service worker + Cache Storage | Có thể lập trình chiến lược đáp ứng request/offline trên những origin được hỗ trợ. | Không tự chạy ở mọi custom scheme/file WebView; không tự cache mọi URL. |
| Offline fallback HTML | Trang giải thích tình trạng mất mạng và hướng dẫn tiếp tục. | Không thể tự phục hồi video/API chưa được cung cấp. |
| Tài liệu print/PDF được đóng gói | Đọc hướng dẫn tĩnh khi không có mạng. | Không thay thế hành động tương tác thật hoặc API server. |

### Service worker cần điều kiện môi trường

Service worker thường cần **secure context**, phạm vi URL/scope hợp lệ và hỗ trợ từ engine/ứng dụng chủ. Một số localhost origin được xử lý đặc biệt trong môi trường phát triển; điều này **không chứng minh** một URL `file://` hay custom app scheme bất kỳ có thể đăng ký service worker.

Ví dụ khái niệm:

~~~js
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./service-worker.js")
    .then(() => {
      console.log("Đã đăng ký service worker.");
    })
    .catch((error) => {
      console.error("Không đăng ký được:", error);
    });
}
~~~

Đoạn này **chỉ minh họa việc đăng ký**, không tạo file service worker, không cấu hình precache và **không khiến trang tự hoạt động offline**.

### “Đăng ký thành công” chưa phải “offline đã sẵn sàng”

Một chiến lược offline cần xét:

1. Những URL nào được lưu (document, CSS, JS, ảnh, font)?
2. Chúng được lưu **khi nào**? Trước khi mất mạng hay sau khi người dùng đã cuộn đến?
3. Service worker có **đang kiểm soát** trang/request hiện tại không?
4. Phiên bản tài nguyên nào được dùng khi cập nhật ứng dụng?
5. Cache có giới hạn dung lượng, bị xóa hoặc mismatch URL không?
6. Có fallback khi request không có trong cache không?
7. Trong WebView/kiosk được giao, service worker/Cache Storage có được host hỗ trợ và cho phép không?

**Không xác nhận “offline pass” bằng một lần reload khi thiết bị vẫn còn Internet.**

### Hai ca bắt buộc tách riêng

- **Fresh offline:** cài/mở ứng dụng mới, hoặc làm sạch dữ liệu WebView theo kế hoạch kiểm thử, rồi tắt mạng **trước** khi mở trợ giúp. Ca này xác định gói offline có đủ độc lập với cache do lần online trước tạo ra không.
- **Warm offline:** mở trợ giúp khi online, tải những mục dự kiến, sau đó tắt mạng và quay lại/refresh. Ca này kiểm tra cache/service worker và hành vi khi chuyển trạng thái.

Nếu chỉ ca warm offline thành công, đừng ghi sản phẩm “hoạt động đầy đủ khi cài mới không có mạng”.

## 13. Mạng chậm, mất giữa chừng và tài nguyên bị chặn

Một trang tốt không chỉ làm việc với hai trạng thái “có mạng” và “không mạng”.

### Ma trận trạng thái mạng

| Kịch bản | Kiểm tra chính | Kết quả người dùng cần |
| --- | --- | --- |
| Online bình thường | Tất cả URL chính có response đúng. | Trang trợ giúp đầy đủ. |
| Mạng rất chậm | HTML có xuất hiện trước ảnh/JS/API không? | Có thể đọc hướng dẫn cốt lõi sớm. |
| Offline trước khi mở | Bundle/cache/fallback có sẵn không? | Không trắng màn hình; có hướng dẫn tối thiểu. |
| Mất mạng sau khi mở | Điều hướng fragment có hoạt động không? | Đọc nội dung đã có; không khóa app. |
| Mất mạng khi click link ngoài | Có báo cần mạng hay mở trắng màn hình không? | Có giải thích và lối quay về. |
| CSS 404 | Thứ tự DOM và nội dung còn hiểu được không? | Văn bản, heading, link vẫn có nghĩa. |
| JS 404 hoặc script lỗi | Link native còn hoạt động không? | Nội dung chính không biến mất. |
| Ảnh 404 | `alt` và mô tả bằng chữ có đủ không? | Người dùng vẫn hiểu bước làm. |
| Font bị chặn | Font fallback có hiển thị tiếng Việt không? | Đọc được nội dung, không thành ô vuông. |
| API lỗi | Có lỗi được giải thích không? | Không spinner vô tận hoặc thông báo thành công sai. |
| CDN không truy cập | Có phụ thuộc cốt lõi vào CDN không? | Không mất bố cục/hướng dẫn chính. |

### Không cố chứng minh đã offline bằng `navigator.onLine`

~~~js
console.log(navigator.onLine);
~~~

Property này có thể phản ánh **một tín hiệu kết nối** nhưng không bảo đảm request cụ thể tới API/host sẽ thành công. Một thiết bị có Wi-Fi nhưng DNS sai, captive portal, proxy hoặc firewall chặn domain vẫn có thể không tải được tài nguyên cần dùng.

**Tiêu chí đáng tin hơn:** thực hiện những thao tác phù hợp và kiểm tra kết quả request/điều hướng thực tế, kèm trạng thái lỗi rõ ràng.

### Tránh giấu tất cả nội dung sau một spinner

Không nên:

~~~html
<main id="help">
  <p>Đang tải hướng dẫn…</p>
</main>
<script src="https://cdn.example.org/help-renderer.js"></script>
~~~

Nếu script không tải, trang chỉ còn trạng thái chờ. Tốt hơn là có:

~~~html
<main>
  <h1>Hướng dẫn sử dụng thiết bị</h1>
  <p>Kiểm tra thông tin trước khi xác nhận giao dịch.</p>
  <a href="#contact">Cách liên hệ hỗ trợ tại địa điểm</a>

  <section aria-labelledby="contact">
    <h2 id="contact">Khi thiết bị gặp lỗi</h2>
    <p>Vui lòng báo nhân viên phụ trách tại quầy.</p>
  </section>
</main>
~~~

JavaScript, nếu có, chỉ nên **tăng cường** những chức năng phụ. Những bước cứu hộ quan trọng phải đọc được từ HTML được đóng gói/phục vụ.

## 14. Khả năng tiếp cận trong kiosk và WebView

Một kiosk có thể chỉ có cảm ứng; kiosk khác có nút vật lý, bàn phím, thiết bị đọc mã hoặc tính năng đọc màn hình. **Cùng HTML có ngữ nghĩa** giúp giữ khả năng tương tác trong nhiều cấu hình.

### 14.1. Dùng link cho điều hướng, button cho hành động

~~~html
<a href="#receipt">Đến hướng dẫn biên nhận</a>
<button type="button" id="increase-text">Phóng to chữ</button>
~~~

Anchor với `href` diễn đạt **đi đến tài liệu/vị trí**; button diễn đạt **thực hiện hành động trong giao diện**. Nếu nút phóng to chỉ có JS, cần kiểm tra khi JS không chạy và cân nhắc cơ chế zoom hệ thống/host.

### 14.2. Kích thước và vùng chạm

Một liên kết quá nhỏ hoặc hai liên kết sát nhau khó dùng trên màn hình cảm ứng. Thử nghiệm trực tiếp với:

- Cỡ chữ lớn.
- Độ phân giải màn hình thật.
- Ngón tay, găng tay hoặc stylus nếu thiết bị yêu cầu.
- Chế độ xoay ngang/dọc, nếu app cho phép.
- Người dùng có vận động tinh hạn chế.

Đừng đặt một giá trị px “chuẩn cho mọi kiosk” mà không đo màn hình và tiêu chí accessibility cụ thể. Ưu tiên link có tên đầy đủ và khoảng cách/bề mặt chạm phù hợp.

### 14.3. Luồng đọc và heading

~~~html
<main id="content">
  <h1>Trợ giúp sử dụng kiosk</h1>
  <section aria-labelledby="payment-title">
    <h2 id="payment-title">Xử lý thanh toán</h2>
    <h3>Khi chưa nhận được biên nhận</h3>
    <p>Kiểm tra thông báo trên màn hình trước khi thử lại.</p>
  </section>
</main>
~~~

Không tạo toàn bộ mục lục chỉ bằng hình ảnh có chữ nhỏ hoặc một ảnh canvas; người đọc màn hình và người cần phóng to phải có nội dung văn bản thật.

### 14.4. Bỏ qua điều hướng và quay về mục lục

~~~html
<a href="#main-content">Đến nội dung trợ giúp</a>
<nav aria-label="Mục lục trợ giúp">...</nav>
<main id="main-content">...</main>
~~~

Trong bài thực hành hoàn chỉnh, hãy thay dấu `...` bằng markup thật. Người dùng bàn phím không nên phải Tab qua hàng chục liên kết mỗi lần cần đọc một đoạn.

### 14.5. Không dựa vào hover

Máy cảm ứng không nhất thiết có trạng thái hover. Các mục chỉ hiện khi rê chuột có thể không dùng được. Ưu tiên nhãn hiển thị, trạng thái focus rõ và phần tử HTML native như `<details>` cho nội dung mở/thu gọn.

### 14.6. Không phụ thuộc vào một phím hoặc gesture duy nhất

Hướng dẫn kiểu “Nhấn Esc để thoát” không phù hợp nếu kiosk không có bàn phím. Nếu ứng dụng yêu cầu thoát bằng nút trên màn hình hoặc nút vật lý, phải mô tả **đúng thiết bị** và kiểm tra một lần trên phần cứng thật.

### 14.7. Phóng to và văn bản

CSS minh họa:

~~~css
html { font-size: 100%; }
body {
  line-height: 1.6;
  overflow-wrap: anywhere;
}
img {
  max-width: 100%;
  height: auto;
}
~~~

Đừng khóa mọi cỡ chữ ở giá trị cố định không thể tăng, ép `user-scalable=no` hay che nội dung khi phóng to nếu không có lý do rất đặc biệt. Trên WebView/kiosk, khả năng zoom còn chịu ảnh hưởng ứng dụng chủ; cần kiểm tra chính sách thiết bị và khả năng đọc nội dung.

## 15. Bảo mật khi mở liên kết trong WebView và kiosk

Điều hướng không chỉ là chuyện tiện dụng. Nếu nội dung trợ giúp cho phép điều hướng tới các URL tùy ý, kiosk có thể rời khỏi luồng nghiệp vụ, mở trang giả mạo hoặc kích hoạt hành động ứng dụng khác ngoài dự tính.

### 15.1. Không xem mọi href là một đích được phép

Một policy ví dụ:

~~~text
ĐIỀU HƯỚNG TRONG WEBVIEW

Cho phép ở lại WebView:
  - URL của tài liệu trợ giúp do app kiểm soát.
  - Fragment (#start, #receipt...) thuộc tài liệu đã mở.

Chỉ cho phép qua hành động được xác nhận ở app chủ:
  - HTTPS thuộc danh sách domain hỗ trợ đã duyệt.
  - Liên kết ra trình duyệt hệ thống nếu kiosk được cấu hình cho phép.

Từ chối hoặc hiện thông báo:
  - Scheme không được công nhận.
  - Chuyển hướng sang trang ngoài phạm vi.
  - URL không an toàn hoặc có dữ liệu nhạy cảm không được phép rò rỉ.
~~~

Đây là **một ví dụ policy**, không phải quy tắc bắt buộc cho mọi ứng dụng. Với thiết bị kiosk hoàn toàn offline, có thể không cần cho phép bất kỳ domain ngoài nào.

### 15.2. Chính sách phải được thực thi bởi ứng dụng chủ

HTML có thể hiển thị thông báo:

~~~html
<p>Liên kết này cần kết nối mạng và có thể mở ngoài kiosk.</p>
~~~

Nhưng **chính ứng dụng chủ** phải quyết định có cho phép request/điều hướng và mở app ngoài hay không. Một dòng chú thích không ngăn được người dùng hay mã khác điều hướng.

Khi kiểm tra WebView, cần thống nhất với nhóm app:

- Phạm vi origin/path được phép ở lại WebView.
- Chính sách URL scheme (HTTPS, mailto, tel, custom scheme).
- Hành vi khi tài liệu chuyển hướng HTTP 30x sang domain khác.
- Điều gì xảy ra khi liên kết cố mở cửa sổ mới.
- Cách gửi thông báo lỗi/không cho phép về trang trợ giúp.
- Cách thoát hoặc quay về ứng dụng sau một điều hướng thành công/thất bại.

### 15.3. Không dùng JavaScript bridge tùy ý cho link trợ giúp

Một số WebView có bridge gọi chức năng native. Bridge là **ranh giới bảo mật quan trọng** và có thể có quyền lớn hơn nội dung web.

Không nên tạo một giao diện chung kiểu:

~~~text
nativeBridge.execute(userProvidedCommand)
~~~

để một liên kết tùy ý gọi phương thức native. Nếu ứng dụng thật cần nút “Đóng trợ giúp”, nên có **API host hẹp, được xác thực, dữ liệu đầu vào giới hạn**, chỉ cấp chức năng cần thiết cho nguồn/trang được tin cậy.

Trang HTML trong bài này **không định nghĩa hoặc giả định tồn tại bất kỳ bridge native nào**.

### 15.4. Liên kết đến file riêng hoặc thông tin nhạy cảm

Không để link trợ giúp vô tình trỏ đến file riêng của hệ thống, bộ nhớ thiết bị, token trong query string hoặc URL quản trị. Đường dẫn asset phải được mapping trong phạm vi nội dung trợ giúp được phép.

Nếu sử dụng URL cá nhân hóa, kiểm tra rằng việc chụp ảnh màn hình, in, copy URL, lưu lịch sử hay gửi sang trình duyệt ngoài không làm lộ dữ liệu nhạy cảm.

### 15.5. CSP, sandbox và nội dung ngoài

Một trang có thể dùng **Content Security Policy (CSP)** để hạn chế nguồn script, style, ảnh, frame và các nguồn khác theo cấu hình. Nhưng CSP không thay **host navigation allowlist**, cũng không tự làm WebView có tài nguyên offline.

Ví dụ định hướng cho một trang trợ giúp chỉ có nội dung cục bộ:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'
~~~

Đoạn trên **không phải chính sách triển khai hoàn chỉnh**: áp dụng nguyên văn có thể ảnh hưởng CSS inline, font, script hoặc asset mapping của chính demo. Cần thiết kế CSP dựa trên origin và nguồn tài nguyên thật.

Nếu nhúng iframe, `sandbox` và `allow` có tác dụng riêng; không coi việc thêm `loading="lazy"` là đủ để kiểm soát quyền khung. Với trang trợ giúp offline, thường không nên để thông tin thiết yếu nằm hoàn toàn trong iframe ngoài.

### 15.6. Dữ liệu trợ giúp có thể bị thay đổi

Nếu mô tả trợ giúp đến từ CMS/API, không đưa raw HTML do người dùng nhập vào `innerHTML` mà không có kiểm soát. Dùng text/escaping cho dữ liệu không cần định dạng, hoặc sanitizer được duy trì và policy allowlist khi thật sự cần rich text.

Một iframe trang ngoài hoặc một đoạn script CDN có thể mang nội dung thay đổi mà gói ứng dụng không kiểm soát. Khi yêu cầu **kiosk offline/dự đoán được**, ưu tiên tài nguyên được quản lý và thử đúng bản phát hành.

## 16. Trang trợ giúp khi in: điều gì giữ được và điều gì bị mất?

Chương này bao gồm **in và đọc ngoại tuyến**, vì một trang trợ giúp có thể cần được in ra để đặt cạnh thiết bị hoặc xuất thành PDF làm hướng dẫn dự phòng.

### 16.1. HTML trên màn hình và bản in có mục tiêu khác nhau

Trên màn hình, các mục lục link, nút quay về và nội dung tương tác hữu ích. Khi in:

- Nút “Quay về đầu” không còn tác dụng.
- Link fragment có thể không hữu ích như đường dẫn trên giấy.
- Liên kết ngoài nên có một cách nhận biết đích nếu người đọc cần tra cứu.
- Hình ảnh, màu và nền có thể không được in theo đúng cấu hình.
- Các khối nội dung quan trọng cần tránh bị cắt ở chỗ khó đọc.
- Nội dung trong `<details>` đang đóng có thể không hiển thị đầy đủ trên bản in tùy browser/CSS.

**Đừng chỉ nhấn Print rồi coi kết quả đủ.** Phải xem bản **print preview/PDF** và kiểm tra mọi bước trợ giúp thiết yếu.

### 16.2. Ví dụ CSS cho bản in

~~~css
@media print {
  nav,
  .screen-only {
    display: none;
  }

  body {
    margin: 0;
    color: #000;
    background: #fff;
    font-size: 11pt;
  }

  h1, h2, h3 {
    break-after: avoid;
  }

  figure, table, .help-step {
    break-inside: avoid;
  }

  a[href^="https://"]::after {
    content: " (" attr(href) ")";
    font-size: 9pt;
    overflow-wrap: anywhere;
  }
}
~~~

Đây là **bản minh họa**, không phải CSS in hoàn hảo trên mọi browser. Các quy tắc chia trang có thể bị bỏ qua khi khối quá lớn. Phần thêm URL chỉ áp dụng HTTPS URL trực tiếp trong `href`; các đường dẫn nội bộ/query có dữ liệu nhạy cảm **không nên in ra** theo cách này.

### 16.3. In và PDF không tự hoạt động trong mọi kiosk

`window.print()` yêu cầu browser/WebView thực hiện luồng in, nhưng:

- Kiosk có thể không có giao diện in.
- WebView cần app host tích hợp chức năng in.
- Thiết bị có thể không có máy in/driver.
- Chính sách quản lý có thể chặn hộp thoại hệ thống.
- In ra giấy và xuất PDF có quy trình khác nhau theo nền tảng.

Vì thế, **có mã gọi `window.print()` không đồng nghĩa đã in thành công**. Nếu “In hướng dẫn” là chức năng bắt buộc, nghiệm thu trên thiết bị thực với máy in/cấu hình thật, hoặc sử dụng quy trình xuất tài liệu do app chủ hỗ trợ.

### 16.4. Mẫu fallback khi không in được

Có thể chuẩn bị một bản HTML ngoại tuyến hoặc PDF đã được đóng gói, cùng hướng dẫn sử dụng trên màn hình. Đối với kiosk không cho truy cập file tải xuống, cần có cách người quản trị **lấy bản in từ hệ thống quản lý** thay vì đòi người dùng cuối tự tải tài liệu.

Không yêu cầu người dùng tự mở công cụ không được kiosk cho phép chỉ để hoàn thành một bước hỗ trợ.

## 17. Ví dụ HTML hoàn chỉnh: một trang trợ giúp đọc được khi mất mạng

Ví dụ dưới đây dùng **một file HTML**, CSS inline và các liên kết fragment. Không có yêu cầu tải API, CDN, font web hoặc script ngoài để đọc những hướng dẫn thiết yếu.

Mục tiêu:

- Trang vẫn chứa nội dung ngay cả khi JavaScript hoàn toàn bị tắt.
- Mục lục fragment hoạt động mà không cần script.
- Có hướng dẫn “quay về đầu”, không giả định `history.back()` là lối thoát khỏi app.
- Hướng dẫn có thể in hoặc xuất PDF **nếu browser/host cho phép**.
- Các bước quan trọng có nội dung văn bản và không phụ thuộc vào ảnh ngoài.
- Có ghi chú về hành vi bị giới hạn bởi ứng dụng kiosk.

Lưu văn bản sau dưới dạng **UTF-8** với tên `help.html`:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Hướng dẫn sử dụng và xử lý sự cố tại kiosk.">
  <title>Trợ giúp sử dụng kiosk</title>
  <style>
    :root {
      color-scheme: light;
      font-family: system-ui, sans-serif;
    }

    body {
      max-width: 54rem;
      margin: 0 auto;
      padding: 1rem;
      color: #222;
      background: #fff;
      line-height: 1.65;
    }

    nav ul {
      padding-left: 1.5rem;
    }

    a {
      text-underline-offset: 0.15em;
      overflow-wrap: anywhere;
    }

    nav a {
      display: inline-block;
      padding: 0.4rem 0;
    }

    section {
      border-top: 1px solid #aaa;
      padding-top: 1rem;
      margin-top: 2rem;
    }

    h2 {
      scroll-margin-top: 1rem;
    }

    .note {
      border-left: 4px solid #444;
      padding: 0.5rem 1rem;
      background: #f4f4f4;
    }

    :focus-visible {
      outline: 3px solid #2459a6;
      outline-offset: 4px;
    }

    @media print {
      body {
        max-width: none;
        margin: 0;
        padding: 0;
        font: 11pt/1.45 serif;
        color: #000;
      }

      nav, .screen-only {
        display: none;
      }

      h1, h2, h3 {
        break-after: avoid;
      }

      section {
        break-inside: auto;
        border-top: none;
      }

      .note {
        border: 1px solid #777;
        background: #fff;
      }
    }
  </style>
</head>
<body id="top">
  <a class="screen-only" href="#main-content">
    Bỏ qua mục lục
  </a>

  <header>
    <p>Hướng dẫn sử dụng tại điểm phục vụ</p>
  </header>

  <nav class="screen-only" aria-label="Mục lục trợ giúp">
    <p><strong>Mục lục</strong></p>
    <ul>
      <li><a href="#start">Bắt đầu thao tác</a></li>
      <li><a href="#edit">Kiểm tra và sửa thông tin</a></li>
      <li><a href="#receipt">Xử lý biên nhận</a></li>
      <li><a href="#offline">Khi thiết bị mất kết nối</a></li>
      <li><a href="#contact">Nhận hỗ trợ trực tiếp</a></li>
    </ul>
  </nav>

  <main id="main-content">
    <h1>Trợ giúp sử dụng kiosk</h1>
    <p>
      Hướng dẫn cơ bản này được lưu trong chính tài liệu HTML.
      Bạn có thể đọc ngay cả khi nội dung trực tuyến không có sẵn.
    </p>

    <section aria-labelledby="start">
      <h2 id="start">Bắt đầu thao tác</h2>
      <ol>
        <li>Kiểm tra tên chức năng ở màn hình chính.</li>
        <li>Chọn chức năng bạn muốn thực hiện.</li>
        <li>Đọc chỉ dẫn trên màn hình trước khi xác nhận.</li>
      </ol>
    </section>

    <section aria-labelledby="edit">
      <h2 id="edit">Kiểm tra và sửa thông tin</h2>
      <ol>
        <li>Đối chiếu thông tin được hiển thị.</li>
        <li>
          Nếu còn có thể sửa, dùng điều khiển sửa được
          ứng dụng cung cấp và kiểm tra lại.
        </li>
        <li>
          Nếu không thấy điều khiển sửa, đừng xác nhận
          dữ liệu chưa đúng; hãy yêu cầu nhân viên hỗ trợ.
        </li>
      </ol>
    </section>

    <section aria-labelledby="receipt">
      <h2 id="receipt">Xử lý biên nhận</h2>
      <ol>
        <li>Đợi thông báo kết quả thao tác trên màn hình.</li>
        <li>Chỉ lấy biên nhận khi ứng dụng báo đã hoàn tất.</li>
        <li>
          Nếu không có biên nhận, đọc thông báo của thiết bị
          và liên hệ nhân viên thay vì thử lại liên tục.
        </li>
      </ol>
      <p class="note">
        Biên nhận thật và thao tác in phụ thuộc vào
        tính năng được trang bị trên kiosk cụ thể.
      </p>
    </section>

    <section aria-labelledby="offline">
      <h2 id="offline">Khi thiết bị mất kết nối</h2>
      <ul>
        <li>Đừng coi màn hình chưa phản hồi là thao tác đã thành công.</li>
        <li>Không nhập lại hoặc gửi lại dữ liệu nhạy cảm liên tục.</li>
        <li>
          Nếu ứng dụng hiển thị lỗi kết nối,
          làm theo chỉ dẫn an toàn trên màn hình.
        </li>
        <li>
          Khi không thể tiếp tục, liên hệ nhân viên tại địa điểm.
        </li>
      </ul>
    </section>

    <section aria-labelledby="contact">
      <h2 id="contact">Nhận hỗ trợ trực tiếp</h2>
      <p>
        Liên hệ nhân viên phụ trách tại điểm phục vụ
        nếu không thể tiếp tục bằng các bước trên.
      </p>
      <p>
        Trang này không giả định kiosk có ứng dụng email,
        khả năng gọi điện hoặc trình duyệt ngoài.
      </p>
    </section>

    <p class="screen-only">
      <a href="#top">Trở về đầu trang trợ giúp</a>
    </p>

    <p class="note">
      Để quay về ứng dụng chính, dùng điều khiển
      <strong>Đóng trợ giúp</strong> do ứng dụng chủ cung cấp.
      Nếu trên thiết bị của bạn không có điều khiển đó,
      hãy liên hệ nhân viên; trang HTML này không thể
      tự bảo đảm thoát khỏi WebView.
    </p>
  </main>

  <footer>
    <p>Hướng dẫn tĩnh không phụ thuộc tài nguyên từ Internet.</p>
  </footer>
</body>
</html>
~~~

### Phạm vi đúng của ví dụ

Đây là **một mẫu HTML độc lập để học**, không phải giao diện đã được tích hợp vào ứng dụng kiosk cụ thể. Những câu như “dùng điều khiển Đóng trợ giúp” là **yêu cầu giao diện mong đợi của app chủ**; nếu thiết bị thực không có điều khiển đó, không thể tuyên bố ca kiểm thử đã đạt. Phải sửa thiết kế/điều phối với nhóm ứng dụng chủ.

Các bước giao dịch và biên nhận là **tình huống minh họa tổng quát**. Một kiosk thật phải có hướng dẫn phản ánh chính xác quy trình và trạng thái nghiệp vụ của mình; không thay tài liệu hỗ trợ đã được phê duyệt bằng câu chữ mẫu.

### Đặc điểm offline của ví dụ

- **Không có request** tới CSS, JS, ảnh, font hay API bên ngoài trong chính HTML này.
- Mục lục dùng `#fragment`, không yêu cầu tải document mới.
- Font dùng hệ thống/fallback có sẵn thay vì CDN.
- Cấu trúc HTML đầy đủ nếu CSS inline bị bỏ qua.
- Nếu gói/host không phục vụ được chính file `help.html`, ứng dụng vẫn phải có cơ chế mở file/fallback; HTML không tự giải quyết lỗi entry URL.
- `@media print` hỗ trợ cách trình bày khi in, nhưng **không buộc** kiosk có hộp thoại in hay máy in.

### Thử ít nhất sáu thao tác

1. Mở `help.html` khi còn mạng, đọc từ đầu đến cuối.
2. Mở lại từ một phiên mới khi đã ngắt mạng, kiểm tra nội dung còn hiển thị.
3. Bấm từng mục lục, xác nhận đến đúng heading.
4. Thử dùng bàn phím/cảm ứng/zoom với thiết bị thực.
5. Kiểm tra nút thoát do app host cung cấp, không dùng riêng `#top` làm “quay lại ứng dụng”.
6. Xem bản in/PDF trong môi trường có hỗ trợ, kiểm tra không mất nội dung quan trọng.

**Một ưu điểm của HTML-first:** bạn có thể tiếp tục đọc những hướng dẫn này ngay cả khi ảnh minh họa bổ sung, dữ liệu online hoặc script khác của ứng dụng gặp lỗi. Nhưng chỉ phần **nội dung tĩnh đã được đóng gói** là có bảo đảm trong phạm vi của ví dụ.

## 18. Dùng DevTools và Console để kiểm tra liên kết, fragment và tài nguyên

### 18.1. Quan sát đúng URL của tài liệu

Mở Console trong môi trường có hỗ trợ debugging:

~~~js
console.table({
  documentURL: document.URL,
  baseURI: document.baseURI,
  origin: location.origin,
  pathname: location.pathname,
  hash: location.hash,
  readyState: document.readyState
});
~~~

**Điểm cần đọc:**

- `document.URL` là URL của tài liệu đang mở.
- `document.baseURI` là URL cơ sở để giải các URL tương đối.
- `location.pathname` giúp xác nhận entry path và route.
- `location.hash` cho biết fragment hiện tại.
- `readyState` chỉ mô tả giai đoạn tải tài liệu, **không chứng minh** mọi ảnh/API đã thành công.

Nếu `baseURI` khác dự đoán, kiểm tra `<base href>`, redirect và cách app host tạo document.

### 18.2. Liệt kê mọi liên kết và URL cuối cùng

~~~js
const allLinks = [...document.querySelectorAll("a[href]")];

console.table(allLinks.map((link) => ({
  label: link.textContent.trim(),
  rawHref: link.getAttribute("href"),
  resolvedHref: link.href,
  target: link.getAttribute("target") || "(same context)",
  rel: link.getAttribute("rel") || "(none)"
})));
~~~

Các câu hỏi:

1. Có link nào vô tình trỏ ra Internet dù đáng lẽ phải ở trong bundle không?
2. Có link nào dùng `target="_blank"` mà host không xử lý?
3. Có link nào thiếu tên dễ hiểu hoặc chỉ dùng biểu tượng?
4. Có route nào chỉ đúng nếu server thực hiện redirect mà kiosk không có?
5. Link email/điện thoại có được ứng dụng host cho phép không?

### 18.3. Kiểm tra fragment có ID đích và không trùng

Một đoạn kiểm tra **fragment cùng tài liệu**:

~~~js
function auditFragmentLinks() {
  const links = document.querySelectorAll('a[href^="#"]');
  const rows = [];

  for (const link of links) {
    const raw = link.getAttribute("href");
    let id = raw.slice(1);
    let validEncoding = true;

    try {
      id = decodeURIComponent(id);
    } catch {
      validEncoding = false;
    }

    const matches = validEncoding && id
      ? [...document.querySelectorAll("[id]")]
        .filter((element) => element.id === id)
      : [];

    rows.push({
      label: link.textContent.trim(),
      fragment: raw,
      validEncoding,
      matchingIds: matches.length,
      found: id === "" || matches.length === 1
    });
  }

  console.table(rows);
}

auditFragmentLinks();
~~~

Đây là một **tiện ích đọc và báo cáo**, không sửa DOM. Nó tập trung vào `href` bắt đầu bằng `#` và dùng cách giải mã thông thường; URL có cú pháp phức tạp có thể cần kiểm tra theo URL parser chính xác của browser.

Nếu `matchingIds` là 0, có thể thiếu đích. Nếu lớn hơn 1, HTML có ID trùng, khiến điều hướng mơ hồ. `href="#"` được dùng với ý nghĩa điều hướng riêng; trong sản phẩm thật tránh dùng nó làm “nút” không có tác dụng hữu ích.

### 18.4. Kiểm tra ảnh hỏng và thông tin alt

~~~js
const imageRows = [...document.images].map((image) => ({
  declared: image.getAttribute("src"),
  resolved: image.currentSrc || image.src,
  complete: image.complete,
  naturalWidth: image.naturalWidth,
  altPresent: image.hasAttribute("alt"),
  altText: image.getAttribute("alt")
}));

console.table(imageRows);
~~~

**Không dùng `complete === true` đơn lẻ** làm bằng chứng ảnh tải thành công: một ảnh lỗi cũng có thể ở trạng thái complete. Đối chiếu `naturalWidth` với Network và hiển thị thực tế. Với ảnh trang trí, `alt=""` có thể đúng; với ảnh hướng dẫn thao tác, `alt` phải diễn tả thông tin hữu ích.

### 18.5. Quan sát request trong Network

Quy trình:

1. Mở **Network** trước khi reload.
2. Chọn chế độ ghi request và, nếu có thể, tắt cache trong lần thử riêng.
3. Reload trang trợ giúp từ **entry URL thật**.
4. Ghi các response thất bại: HTML 404, CSS/JS/ảnh/font 404, CORS, CSP, DNS/connection errors.
5. So sánh **Request URL cuối** với URL đã resolve trong Console.
6. Mô phỏng mạng chậm và kiểm tra nội dung HTML có đọc được trước ảnh/API không.
7. Tắt mạng và reload: xem request nào được trả từ bundle/cache/service worker và request nào thất bại.
8. Mở từng link, ghi URL/đường trở lại thực tế.

Một log Network sạch trong lần **warm online** không chứng minh app đã được đóng gói đầy đủ. Phải kiểm thử **fresh offline**.

### 18.6. Console errors, CSP và lỗi WebView host

Nếu một link được click nhưng không xảy ra điều hướng, nguyên nhân có thể nằm ngoài HTML:

- App host callback điều hướng chặn URL.
- Môi trường không có handler `mailto:`/`tel:`.
- Tạo cửa sổ/tab mới chưa được triển khai.
- Trang ngoài yêu cầu chứng thực hoặc bị firewall chặn.
- Có CSP, mixed content hoặc chính sách mạng.
- URL asset được map sai theo scheme/origin của host.

Nhiều lỗi xuất hiện trong **log native của app host** chứ không chỉ Console JavaScript. Khi browser DevTools không đủ, cần nhóm triển khai WebView cung cấp log điều hướng/request và bản cấu hình để xác định nguyên nhân.

### 18.7. Performance resource entries chỉ hỗ trợ chẩn đoán

~~~js
console.table(
  performance.getEntriesByType("resource").map((entry) => ({
    name: entry.name,
    startTime: Math.round(entry.startTime),
    duration: Math.round(entry.duration)
  }))
);
~~~

API này có thể cho biết một số tài nguyên đã được ghi trong performance timeline. Tuy nhiên danh sách có giới hạn và có thể thiếu entry; thông tin một số request khác origin bị hạn chế. Không coi dữ liệu từ API này là bằng chứng mọi tài nguyên đang offline đã được nạp thành công.

### 18.8. Với kiosk không mở được DevTools

Có thể dùng **bản debug cùng cấu hình host**, logging được app chủ cho phép, hoặc nghiệm thu thủ công có chứng cứ:

- Phiên bản app/WebView và hệ điều hành.
- Entry URL hoặc asset path.
- Kết quả từng liên kết.
- Ảnh chụp màn hình/video thao tác nếu chính sách cho phép.
- Network/request/host logs có thể xuất.
- Mạng ở trạng thái nào.
- Nút hoặc thao tác quay về có hoạt động.

Đừng bật một chế độ debug không bảo mật trên kiosk sản xuất chỉ để kiểm tra nếu nó làm lộ quyền hoặc dữ liệu; dùng quy trình kiểm thử do đội triển khai phê duyệt.

## 19. Ma trận nghiệm thu WebView/kiosk: không bỏ qua môi trường cuối

### 19.1. Ghi rõ cấu hình kiểm thử

Một bản ghi nghiệm thu cần tối thiểu:

~~~text
ID ca: WV-OFFLINE-001
Phiên bản ứng dụng chủ: <giá trị thực>
Hệ điều hành / phiên bản WebView: <giá trị thực>
Thiết bị / loại màn hình: <giá trị thực>
Entry URL/asset path: <giá trị thực>
Mạng: fresh offline / warm offline / online / chậm
Quyền điều hướng ngoài: cho phép / chặn / cần xác nhận
Phương thức nhập: cảm ứng / bàn phím / phần cứng
Hành động: mở trợ giúp, nhảy tới #receipt, trở về app
Kỳ vọng: <kết quả đã được thống nhất>
Thực tế: <kết quả quan sát được>
Bằng chứng: <ảnh/log/video/ID theo quy định>
Kết luận: PASS / FAIL / BLOCKED
~~~

Những dấu `<giá trị thực>` trong mẫu là trường cần người thử điền, **không phải số liệu đã được đo**.

### 19.2. Ma trận cốt lõi

| Ca | Thiết lập | Hành động | Tiêu chí đạt |
| --- | --- | --- | --- |
| W01 | WebView online | Mở trang trợ giúp từ app | Nội dung chính có mặt; tên trang rõ. |
| W02 | Kiosk fresh offline | Mở trợ giúp ngay sau khi cài/khởi tạo sạch | Trang offline được đóng gói hoặc fallback xuất hiện. |
| W03 | Kiosk warm offline | Mở khi online rồi ngắt mạng | Fragment và nội dung đã có vẫn đọc được. |
| W04 | Mạng chậm | Mở trợ giúp | Không bị chặn bởi API/script bổ sung. |
| W05 | Online/offline | Nhấn từng link `#fragment` | Đến đúng heading, không mất trang. |
| W06 | Online/offline | Mở trực tiếp URL `#receipt` | Đích có sẵn, không bị che khuất quá mức. |
| W07 | Online | Nhấn liên kết HTTPS ngoài | Host xử lý theo chính sách đã thống nhất. |
| W08 | Offline | Nhấn liên kết HTTPS ngoài | Có thông báo/fallback hoặc chính sách chặn rõ; không kẹt. |
| W09 | Kiosk khóa tab | Nhấn link `target="_blank"` nếu được phép | Không rơi vào màn hình vô hình hoặc trạng thái không quay lại. |
| W10 | Không có mail/phone handler | Nhấn `mailto:`/`tel:` | Có đường liên hệ bằng chữ; không buộc app ngoài. |
| W11 | Script bị chặn | Đọc hướng dẫn và nhảy mục | HTML chính và fragment vẫn hoạt động. |
| W12 | CSS bị chặn | Duyệt trang | Heading, nội dung và link vẫn theo thứ tự dễ hiểu. |
| W13 | Ảnh hướng dẫn 404 | Đọc bước cần ảnh | Có alt/mô tả đủ ý, không phụ thuộc hoàn toàn vào ảnh. |
| W14 | Font CDN không tải | Đọc tiếng Việt có dấu | Font fallback hiển thị được nội dung. |
| W15 | API từ xa lỗi | Xem phần liên quan | Không có spinner vô tận hoặc báo thành công sai. |
| W16 | Không có Back trong browser | Rời trợ giúp | Có thao tác host rõ ràng đã được thử. |
| W17 | Entry trực tiếp/history rỗng | Nhấn “Quay lại” | Không mắc kẹt vì `history.back()` vô hiệu. |
| W18 | Bàn phím có sẵn | Tab/Enter/Space trên UI | Focus có thể thấy; link và button native hoạt động. |
| W19 | Chỉ có cảm ứng | Chọn mục lục, trở lại | Có vùng chạm và điều khiển phù hợp; không đòi hover/Esc. |
| W20 | Màn hình nhỏ/zoom | Mở đoạn dài, bảng, code | Không che mất thông tin hoặc nút. |
| W21 | Thiết bị có in | In/xuất PDF bài trợ giúp | Bản in chứa đầy đủ các bước quan trọng. |
| W22 | Kiosk không có in | Tìm hướng dẫn in | Không hiển thị nút bắt buộc không hoạt động; có hướng dự phòng. |
| W23 | Route không tồn tại | Mở link nội bộ bị sai | Lỗi được nhận diện, không thông báo thành công. |
| W24 | Host khởi động lại | Khôi phục/mở lại trợ giúp | Không chuyển tới route lỗi hoặc mất khả năng thoát. |

### 19.3. Đừng đánh dấu PASS khi chưa xác minh điều kiện phụ

Ví dụ:

- “Link mail đã có `href`” **không phải PASS** cho ca “mở email trên kiosk”.
- “Có SW registration” **không phải PASS** cho “fresh offline mở được HTML”.
- “Có link `#receipt`” **không phải PASS** nếu ID đích không tồn tại.
- “Có `target="_blank"`” **không phải PASS** nếu WebView không có cửa sổ mới.
- “Có CSS `@media print`” **không phải PASS** nếu máy in/cơ chế print của host không hoạt động.
- “Image có alt” **không phải PASS** nếu chỉ dẫn bằng chữ vẫn thiếu thông tin cốt lõi khi ảnh mất.

Mỗi tiêu chí phải có kết quả thao tác đúng môi trường, không chỉ sự hiện diện của thuộc tính.

### 19.4. Ghi mức độ lỗi

Có thể phân thành:

| Mức | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Blocker** | Trợ giúp không mở offline ở thiết bị yêu cầu offline; không có lối thoát khỏi màn hình. | Không nghiệm thu luồng đó; sửa host/bundle/navigation. |
| **Nghiêm trọng** | Hướng dẫn thiết yếu chỉ có trong ảnh ngoài mạng; link quan trọng 404. | Bổ sung HTML/asset và kiểm tra lại. |
| **Trung bình** | Focus khó nhìn, phân cấp heading chưa tốt, link ngoài chưa có giải thích. | Cải thiện UX/trợ năng và kiểm thử tương tác. |
| **Nhẹ** | Chênh lệch khoảng cách/kiểu trình bày không ảnh hưởng tác vụ. | Điều chỉnh theo ưu tiên thiết kế. |

Đây là cách phân loại **minh họa**; mỗi sản phẩm có quy định severity và tiêu chí release riêng.

## 20. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Vì sao không đúng? | Cách kiểm tra/sửa |
| --- | --- | --- |
| Chỉ thử trang trong Chrome trên máy lập trình. | WebView/kiosk có policy và UI khác. | Thử trên thiết bị và app host thật. |
| Coi `href` hợp lệ là liên kết đã hoạt động. | URL có thể 404, bị chặn hoặc cần app ngoài. | Nhấn link ở mỗi trạng thái mạng/host. |
| Dùng `href="#"` cho mọi nút. | Không mô tả đích thật, có thể chỉ nhảy đầu trang. | Dùng link có đích hoặc button cho hành động. |
| Để nhiều `id` trùng nhau. | Fragment có thể nhảy sai đích. | Kiểm tra ID duy nhất. |
| Xóa ID khi thay đổi template nhưng không sửa mục lục. | Link fragment chết. | Audit fragment và thử click. |
| Dùng `/css/help.css` trong gói con mà không có root mapping. | Resource URL trỏ sai thư mục. | Kiểm tra resolved URL và file bundle. |
| Giả định URL không có slash cuối giống URL thư mục. | URL tương đối có thể resolve khác. | Thử cả entry path có/không trailing slash. |
| Đặt `<base>` mà không thử link `#fragment`. | Fragment có thể bị resolve sang document khác. | So sánh `baseURI`, `link.href` và thao tác thật. |
| Coi `target="_blank"` luôn mở được tab. | Host có thể không hỗ trợ context mới. | Hợp đồng popup/external navigation rõ. |
| Dùng `history.back()` làm cách thoát duy nhất. | History có thể rỗng hoặc chỉ có fragment. | Có nút/route app host rõ ràng. |
| Dùng custom scheme không có host handler. | Link không xử lý hoặc bị từ chối. | Kiểm thử handler và policy scheme. |
| Dùng `mailto:` làm đường hỗ trợ duy nhất. | Kiosk có thể không có email app. | Văn bản hướng dẫn hoặc kênh hỗ trợ tại chỗ. |
| Dùng `tel:` trên kiosk không có gọi điện. | Không có handler hoặc phần cứng. | Nêu thông tin cần thiết theo thiết bị thực. |
| Đặt ảnh quan trọng ở CDN. | Mất ảnh khi offline/firewall. | Đóng gói ảnh hoặc mô tả đủ bằng chữ. |
| Dùng icon font không có chữ. | Font lỗi thì nút không có tên. | Dùng nhãn text/ARIA phù hợp. |
| Dùng font web ngoài để hiển thị toàn bộ tiếng Việt. | Mất mạng có thể thay font hoặc thiếu glyph. | Font fallback có kiểm chứng. |
| Dựng tất cả nội dung từ API bằng JS. | Offline/script lỗi khiến trang trắng. | HTML-first và fallback. |
| Cho rằng HTTP cache sẽ luôn tồn tại. | Cache có thể trống/bị xóa. | Test fresh offline. |
| Coi service worker đăng ký là hoàn thành offline. | Chưa chắc có cache, scope hoặc controller. | Test request offline và điều kiện host. |
| Mở `file://` rồi tắt cơ chế bảo mật để fetch chạy. | Có thể mở rộng quyền không cần thiết. | Dùng asset mapping/secure origin theo nền tảng. |
| Dùng `navigator.onLine` làm kết luận API dùng được. | Có mạng vật lý nhưng request vẫn có thể fail. | Kiểm tra request thực và xử lý lỗi. |
| Dùng `window.open()` để “vá” link ngoài. | Popup policy và host vẫn có thể chặn. | Phối hợp app host, có fallback. |
| Dùng bridge native chung cho URL không tin cậy. | Có thể vượt quyền của nội dung HTML. | Host kiểm tra origin, scheme và quyền; API hẹp. |
| Chỉ hướng dẫn bằng màu hoặc hình. | Người dùng mù màu/ảnh lỗi khó thực hiện. | Văn bản, nhãn và alt đầy đủ. |
| Thiết kế chỉ dùng chuột hover. | Màn hình cảm ứng/keyboard không có hover. | UI native, focus, vùng chạm phù hợp. |
| Yêu cầu Esc/Back nhưng kiosk không có phím. | Người dùng mắc kẹt. | Nút quay về/đóng từ app host. |
| Có `@media print` rồi coi kiosk đã in được. | Có thể không có print service/máy in. | Test phần cứng và host. |
| Ẩn hướng dẫn quan trọng trong `<details>` đóng khi in. | Bản in có thể thiếu nội dung. | In preview đầy đủ, đưa nội dung thiết yếu ra ngoài. |
| Báo “đã hoàn tất” khi mạng/API lỗi. | Có thể khiến người dùng lặp thao tác không an toàn. | Chỉ xác nhận sau kết quả nghiệp vụ thực. |
| Tắt chặn domain/permission để kiểm thử cho tiện rồi quên bật lại. | Cấu hình test khác kiosk thật và tăng rủi ro. | Dùng cấu hình release, ghi version rõ. |

## 21. Bài tập thực hành

### Bài 1: Phân loại liên kết

Trang đang ở:

~~~text
https://help.example.org/help/index.html
~~~

Với các link:

~~~html
<a href="#receipt">Biên nhận</a>
<a href="./pages/receipt.html">Bản chi tiết</a>
<a href="/help/receipt.html">Bản tại root</a>
<a href="https://example.org/support">Trang hỗ trợ ngoài</a>
<a href="mailto:support@example.org">Email</a>
~~~

**Yêu cầu:** Phân loại fragment, URL tương đối, root-relative, HTTPS ngoài và app scheme. Với mỗi loại, nêu một điều kiện để hoạt động khi kiosk offline hoặc khóa app ngoài.

### Bài 2: Kiểm tra fragment hỏng

~~~html
<a href="#printer-help">Hướng dẫn máy in</a>
<section>
  <h2 id="print-help">Hướng dẫn máy in</h2>
  <p>Kiểm tra trạng thái máy trước khi in.</p>
</section>
~~~

**Yêu cầu:** Chỉ ra lý do link chưa tới đúng mục. Sửa bằng cách thay đổi một giá trị mà không cần JavaScript.

### Bài 3: ID trùng

~~~html
<h2 id="receipt">Biên nhận cơ bản</h2>
<h2 id="receipt">Biên nhận lỗi</h2>
~~~

**Yêu cầu:** Vì sao cấu trúc này không hợp lệ cho điều hướng fragment rõ ràng? Đề xuất ID và link tương ứng.

### Bài 4: Cơ chế Back

Một WebView mở trợ giúp trực tiếp ở `help.html#contact` và không có history trước đó.

**Yêu cầu:** Có thể tin rằng `history.back()` sẽ đóng trợ giúp không? Cần yêu cầu nào từ app host để người dùng thoát được?

### Bài 5: Thư mục asset

Bundle:

~~~text
help/
├── index.html
├── images/
│   └── receipt.webp
└── css/
    └── help.css
~~~

**Yêu cầu:** Viết các thuộc tính `href`/`src` tương đối từ `help/index.html` tới hai tài nguyên. Vì sao `/images/receipt.webp` có thể sai trong một host mapping theo subpath?

### Bài 6: `<base>` và fragment

Trang `https://help.example.org/help/detail.html` khai báo:

~~~html
<base href="https://help.example.org/help/index.html">
<a href="#contact">Liên hệ hỗ trợ</a>
~~~

**Yêu cầu:** Link có chắc nhảy tới ID trong `detail.html` không? Cần kiểm tra giá trị nào để xác định URL cuối?

### Bài 7: External link ở kiosk khóa

Một link có:

~~~html
<a href="https://example.org/docs"
   target="_blank">Mở hướng dẫn ngoài</a>
~~~

Nhưng host không cho tạo tab mới.

**Yêu cầu:** Nêu hai phương án thiết kế phù hợp và cách thông báo cho người dùng khi mạng hoặc external navigation không cho phép.

### Bài 8: Email/điện thoại

Trang chỉ có hai nút “Gửi email” và “Gọi điện”, tương ứng `mailto:` và `tel:`. Kiosk không có mail client và chức năng gọi.

**Yêu cầu:** Thiết kế nội dung HTML dự phòng để người dùng vẫn biết cách được trợ giúp. Tại sao không nên đưa số/email bất kỳ chưa được xác minh vào sản phẩm?

### Bài 9: HTML-first khi JavaScript lỗi

~~~html
<main id="help"></main>
<script src="https://cdn.example.org/help-renderer.js"></script>
~~~

**Yêu cầu:** Viết lại HTML gốc gồm h1, đoạn hướng dẫn và fragment tới mục hỗ trợ; trình bày một cải tiến chỉ cần JavaScript mà khi không có JS nội dung vẫn đọc được.

### Bài 10: Tại sao cache không đủ?

Một người thử mở trợ giúp online, sau đó tắt mạng và reload thành công. Họ kết luận “kiosk mới cài không mạng vẫn chạy”.

**Yêu cầu:** Giải thích lỗ hổng của kết luận và thiết kế thêm ca kiểm thử nào.

### Bài 11: Service worker có nghĩa gì?

Ứng dụng hiển thị log:

~~~text
Service worker registration succeeded
~~~

**Yêu cầu:** Kết quả này đã chứng minh HTML/CSS/ảnh sẽ được phục vụ offline chưa? Cần thêm những kiểm tra nào về scope, cache và môi trường WebView?

### Bài 12: Thử lỗi ảnh hướng dẫn

Một bước ghi “Nhấn nút màu đỏ trong ảnh bên dưới”. Ảnh được lấy từ Internet, không có alt.

**Yêu cầu:** Viết lại hướng dẫn để vẫn hiểu được khi ảnh lỗi; đề xuất thuộc tính ảnh và chiến lược đóng gói phù hợp.

### Bài 13: Mất mạng giữa giao dịch

Người dùng đang đọc trợ giúp, sau đó mạng mất đúng khi ứng dụng gửi một thao tác. Trang trợ giúp hiển thị nút “Gửi lại” mà không biết yêu cầu đầu có thành công hay chưa.

**Yêu cầu:** Vì sao việc tự động gửi lại có thể gây vấn đề? Trong trang trợ giúp nên viết thông báo trạng thái nào trung thực hơn?

### Bài 14: Bản in

Trang chứa mục lục nhiều link, ba phần hướng dẫn và một `<details>` đang đóng chứa bước quan trọng.

**Yêu cầu:** Khi in, cần kiểm tra những gì? Vì sao chỉ có `@media print` không đủ chứng minh kiosk thực hiện in được?

### Bài 15: Ma trận kiểm thử

Hãy lập ít nhất **10 ca test** cho trang trợ giúp của một kiosk không có browser Back, có mạng không ổn định và đôi khi bị chặn CDN. Mỗi ca cần: thiết lập, thao tác, kỳ vọng.

### Bài 16: Audit DOM

Viết một đoạn JavaScript chỉ đọc để:

1. Liệt kê những anchor có `href`.
2. In giá trị URL thô và URL đã resolve.
3. In số lượng phần tử `img` thiếu thuộc tính `alt`.

**Yêu cầu:** Giải thích tại sao kết quả chưa chứng minh mọi link hoạt động hoặc mọi ảnh tải thành công.

### Bài 17: File asset được đóng gói nhưng không tải

Nhóm phát triển xác nhận `receipt.webp` có trong bundle, nhưng Network báo 404 khi trang `help/index.html` tải `/images/receipt.webp`.

**Yêu cầu:** Nêu các bước chẩn đoán URL/root mapping, không kết luận file đã mất chỉ từ một response 404.

### Bài 18: Luồng người dùng không thể quay về

Kiosk có nút **Trợ giúp** mở một WebView mới. Trang có nút `history.back()`, nhưng người dùng không về được màn hình chính.

**Yêu cầu:** Đề xuất một hợp đồng ngắn giữa trang HTML và ứng dụng chủ để xử lý việc đóng trợ giúp an toàn, có hành vi khi API native không khả dụng.

## 22. Tự đối chiếu và đáp án

### Đáp án bài 1: Nhận diện loại liên kết

| Link | Loại | Câu hỏi phải kiểm tra |
| --- | --- | --- |
| `#receipt` | Fragment trong tài liệu | Có ID `receipt` không, browser/host có giữ fragment? |
| `./pages/receipt.html` | Tương đối theo vị trí document | File/route có được đóng gói, mapping đúng không? |
| `/help/receipt.html` | Root-relative | Root URL của host có chứa route này không? |
| `https://example.org/support` | HTTPS bên ngoài | Có mạng, domain được phép, host cho mở và có đường quay về không? |
| `mailto:support@example.org` | URL scheme gửi tới mail handler | Kiosk có email client/permission không, có fallback không? |

`mailto:` là một scheme để yêu cầu hệ thống xử lý email, **không phải** bằng chứng trang có một mail app hoặc custom app scheme riêng. Nếu host không có handler, link có thể không thực hiện được tác vụ. Fragment trong cùng HTML đã có là lựa chọn ít phụ thuộc mạng nhất trong bảng.

### Đáp án bài 2: Sửa fragment hỏng

Đích có `id="print-help"` nhưng link dùng `#printer-help`. Có thể sửa:

~~~html
<a href="#print-help">Hướng dẫn máy in</a>
<section>
  <h2 id="print-help">Hướng dẫn máy in</h2>
  <p>Kiểm tra trạng thái máy trước khi in.</p>
</section>
~~~

Không cần JavaScript. Ngoài ra nên kiểm tra ID là duy nhất và tiêu đề không bị header cố định che.

### Đáp án bài 3: Hai ID phải khác nhau

~~~html
<nav aria-label="Các trường hợp biên nhận">
  <a href="#receipt-normal">Biên nhận thông thường</a>
  <a href="#receipt-error">Lỗi biên nhận</a>
</nav>

<h2 id="receipt-normal">Biên nhận thông thường</h2>
<h2 id="receipt-error">Lỗi biên nhận</h2>
~~~

ID duy nhất giúp fragment có một đích rõ ràng. ID trùng không phải cách tạo hai lựa chọn cùng tên.

### Đáp án bài 4: History không thay thế lối thoát

Không bảo đảm. Nếu WebView vừa mở trực tiếp trang trợ giúp, history có thể không có màn hình trước; `history.back()` không phải lệnh đóng native screen.

Cần thống nhất một **nút Đóng trợ giúp** do app chủ cung cấp hoặc một API hẹp để yêu cầu host đóng màn hình, chỉ được gọi từ trang/origin được tin cậy. Khi host không hỗ trợ, giao diện phải thông báo rõ hoặc có một đường về app được triển khai thật. Không tự chuyển sang một custom scheme tùy ý chưa được ứng dụng xác nhận.

### Đáp án bài 5: Đường dẫn theo bundle

Từ `help/index.html`:

~~~html
<link rel="stylesheet" href="./css/help.css">
<img
  src="./images/receipt.webp"
  alt="Hình vị trí nhận biên nhận"
  width="960"
  height="540">
~~~

`/images/receipt.webp` trỏ vào root URL của origin/scheme, không mặc định là `help/images/receipt.webp`. Khi host map root khác với cấu trúc package, request có thể 404 dù file thật tồn tại.

### Đáp án bài 6: `base` có thể khiến fragment sang trang khác

Trang hiện tại là `detail.html` nhưng `<base href=".../index.html">` đổi base URI. Do đó `href="#contact"` có thể được resolve thành `.../index.html#contact`, **không** chắc nhảy vào `detail.html`.

Kiểm tra:

~~~js
console.log(document.URL);
console.log(document.baseURI);
console.log(document.querySelector('a[href="#contact"]').href);
~~~

Và thử hành vi trên host thực. Nếu trang trợ giúp không cần base, cân nhắc bỏ nó để tránh tác động lên fragment.

### Đáp án bài 7: Kiosk khóa tab

Hai lựa chọn có thể phù hợp:

1. **Nếu tài liệu là nội dung trong app:** tạo bản HTML đã đóng gói, dùng liên kết cùng context hoặc fragment, không cần tab mới.
2. **Nếu tài liệu là nguồn ngoài:** app host xử lý theo policy; có thể cho mở browser được quản lý hoặc chặn và hiện thông báo “Tài liệu này cần Internet và không mở trong chế độ kiosk”.

Nếu link ngoài là tùy chọn, giữ hướng dẫn cốt lõi ngay trong trang. Không dùng `window.open()` như một “cách sửa” mặc định cho vấn đề thiếu window manager.

### Đáp án bài 8: Hỗ trợ khi không có mail/phone handler

Một ví dụ HTML không lệ thuộc ứng dụng ngoài:

~~~html
<section aria-labelledby="support-title">
  <h2 id="support-title">Nhận hỗ trợ</h2>
  <p>
    Nếu không thể tiếp tục tại kiosk, vui lòng liên hệ
    nhân viên phụ trách ở khu vực hỗ trợ của địa điểm này.
  </p>
  <p>
    Thiết bị có thể không hỗ trợ gọi điện hoặc gửi email trực tiếp.
  </p>
</section>
~~~

Nếu cần số điện thoại/email cụ thể, phải lấy **dữ liệu thật đã được đơn vị vận hành phê duyệt**; không tự invent địa chỉ, số hoặc vị trí quầy trong sản phẩm thực tế.

### Đáp án bài 9: Nội dung phải có sẵn trong HTML

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Trợ giúp kiosk</title>
</head>
<body>
  <main>
    <h1>Trợ giúp sử dụng kiosk</h1>
    <p>Đọc trạng thái trên màn hình trước khi xác nhận.</p>
    <a href="#support">Cách nhận hỗ trợ</a>

    <section aria-labelledby="support">
      <h2 id="support">Nhận hỗ trợ</h2>
      <p>Liên hệ nhân viên tại điểm phục vụ khi thiết bị báo lỗi.</p>
    </section>
  </main>
</body>
</html>
~~~

JavaScript có thể tăng cường tìm kiếm trong trang, đánh dấu mục đã đọc hoặc hiển thị trạng thái kết nối. Nếu nó không tải, tiêu đề, nội dung và fragment vẫn đọc/dùng được.

### Đáp án bài 10: Warm offline không phải fresh offline

Lần chạy đã vào trang online trước, nên tài nguyên có thể nằm trong HTTP cache hoặc Cache Storage. Khi cài mới/làm sạch dữ liệu WebView, cache chưa có.

Phải thêm ca **fresh offline**: chuẩn bị đúng bản build, làm sạch trạng thái theo quy trình thử nghiệm, ngắt mạng trước khi mở và kiểm tra tài liệu/asset đóng gói. Ghi phiên bản app, WebView, cấu hình mạng và nguồn nội dung. Chỉ kết luận “khởi chạy offline được” nếu chính ca đó đạt.

### Đáp án bài 11: Service worker đăng ký chưa đủ

Registration thành công không chứng minh:

- Service worker đang kiểm soát document.
- HTML/CSS/ảnh đã được cache.
- URL request khớp cache key.
- Browser/host đã cho phép scope và storage cần thiết.
- Nội dung vẫn sẵn có sau khi dữ liệu lưu trữ bị xóa.

Cần kiểm tra **controller, scope, cache/fallback, nguồn request** và fresh/warm offline trên WebView đã chọn. Với môi trường file/custom scheme không hỗ trợ service worker, dùng cơ chế asset bundle/fallback khác thay vì giả định registration phổ quát.

### Đáp án bài 12: Không chỉ dựa vào màu hoặc hình

Hướng dẫn thay thế nên nêu **nhãn hoặc vị trí chức năng xác thực từ sản phẩm**:

~~~html
<p>
  Chọn nút có nhãn <strong>In biên nhận</strong>
  nếu màn hình của thiết bị có cung cấp chức năng này.
  Kiểm tra thông báo hoàn tất trước khi nhận bản in.
</p>
<img
  src="./images/receipt.webp"
  alt="Minh họa nút In biên nhận trong màn hình thao tác"
  width="960"
  height="540">
~~~

Ví dụ giả định chức năng có **nhãn “In biên nhận”**; phải kiểm tra giao diện thật trước khi xuất bản. Nếu hình bắt buộc để người dùng hiểu, đóng gói nội bộ hoặc có bản hướng dẫn bằng chữ đủ chi tiết; alt không nên chỉ viết “ảnh”.

### Đáp án bài 13: Trạng thái giao dịch phải trung thực

Khi mất mạng, request có thể **đã tới server nhưng response chưa tới client**. Tự động gửi lại một tác vụ không idempotent có thể gây thao tác lặp.

Trang trợ giúp nên nói:

> “Chưa xác nhận được kết quả. Vui lòng kiểm tra trạng thái giao dịch trong ứng dụng hoặc liên hệ nhân viên trước khi thử lại.”

Nếu ứng dụng hỗ trợ kiểm tra trạng thái hoặc gửi lại an toàn nhờ idempotency key/logic server, điều đó phải được triển khai và xác minh riêng. Trang trợ giúp không tự quyết định một giao dịch đã thành công chỉ vì có hoặc không có mạng.

### Đáp án bài 14: In là một luồng riêng

Cần xem:

1. Nội dung thiết yếu có ở bản in không, nhất là phần đang trong `details`.
2. Heading, bảng và ảnh có bị cắt ngang gây mất thông tin không.
3. Nút/trang trí không cần thiết có bị bỏ khỏi bản in không.
4. Link quan trọng có cách nhận biết đích khi đọc giấy không.
5. Font tiếng Việt, cỡ chữ, độ tương phản và số trang có đọc được không.
6. PDF/print preview có hiện đúng phần hướng dẫn không.
7. Host/máy in có thực hiện được thao tác in thật không.

`@media print` chỉ là **quy tắc CSS khi in**, không đảm bảo kiosk có printer service, dialog, quyền hoặc thiết bị in.

### Đáp án bài 15: Ma trận tối thiểu

| Ca | Thiết lập | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| 1 | Online | Mở trợ giúp | Nội dung chính hiện. |
| 2 | Fresh offline | Mở trợ giúp | Bundle/fallback hoạt động. |
| 3 | Warm offline | Reload sau đã mở online | Nội dung cache/bundle có thể được phục vụ. |
| 4 | Mạng chậm | Mở trợ giúp | Text chính không chờ CDN. |
| 5 | CDN bị chặn | Đọc hướng dẫn | Không mất thông tin thiết yếu. |
| 6 | Offline | Nhấn link `#contact` | Đến đúng đích cùng trang. |
| 7 | History rỗng | Thoát trợ giúp | Có phương án host không dùng history.back duy nhất. |
| 8 | Không mail app | Nhấn kênh email nếu có | Không mắc kẹt; có hỗ trợ văn bản. |
| 9 | Link HTTPS ngoài bị chặn | Nhấn link | Policy và thông báo có nghĩa. |
| 10 | Ảnh offline lỗi | Xem bước minh họa | Có alt/mô tả đủ thông tin. |
| 11 | CSS lỗi | Đọc theo DOM | Heading, mục lục, link có nghĩa. |
| 12 | Cảm ứng/zoom | Duyệt toàn trang | Không cần hover/Esc, nội dung không bị che. |

Cần chạy thực tế để đánh dấu PASS/FAIL; bảng trên là **thiết kế ca**, không phải báo cáo đã kiểm thử thiết bị.

### Đáp án bài 16: Audit bằng Console

~~~js
const links = [...document.querySelectorAll("a[href]")].map((a) => ({
  label: a.textContent.trim(),
  raw: a.getAttribute("href"),
  resolved: a.href
}));

const missingAlt = [...document.images]
  .filter((image) => !image.hasAttribute("alt"))
  .length;

console.table(links);
console.log("Số ảnh không có thuộc tính alt:", missingAlt);
~~~

Những lệnh này không gửi request để kiểm tra HTTP response, không biết host có mở URL ngoài và không xác nhận ảnh tải được. Cần kết hợp Network, thao tác link, kiểm tra `naturalWidth`/hiển thị và thử trên kiosk thật.

### Đáp án bài 17: File có trong bundle nhưng URL sai

Lộ trình:

1. Xem HTML thực tế dùng `src="/images/receipt.webp"` hay một URL khác sau build.
2. Xem `document.URL` và `document.baseURI`.
3. Đọc `image.src` để thấy URL đã resolve.
4. Xem Network request URL, response/error và host asset mapping.
5. Đối chiếu cấu trúc bundle: `help/images/receipt.webp` hay `images/receipt.webp`.
6. Nếu mapping chỉ ở subpath, đổi thành `./images/receipt.webp` hoặc đường dẫn đúng do host công bố.
7. Kiểm tra lại trên bản build/thiết bị thật.

Một response 404 xác nhận **URL không được phục vụ ở nơi được hỏi**, chứ không chứng minh file nguồn đã bị xóa khỏi package.

### Đáp án bài 18: Hợp đồng thoát trợ giúp an toàn

Một hợp đồng có thể nêu:

~~~text
Tính năng: CLOSE_HELP
Chỉ trang trợ giúp từ origin/asset mapping được duyệt mới được yêu cầu.
Không nhận command hoặc URL tùy ý từ rich text/người dùng.
Host đóng đúng màn hình WebView trợ giúp và trở về luồng gọi.
Nếu đang có thao tác chưa lưu: host áp dụng quy tắc xác nhận riêng.
Nếu không thể đóng: hiện thông báo dễ hiểu và lối trợ giúp tại chỗ.
Mọi trường hợp đều được kiểm thử ở history rỗng và offline.
~~~

Đây là **mô tả hợp đồng**, không phải API JavaScript tiêu chuẩn đã tồn tại. Nhóm phát triển ứng dụng chủ phải chọn cơ chế cụ thể, giới hạn quyền và bảo vệ origin/message. Không nên thay bằng `history.back()` rồi giả định browser đóng được một native screen.

## 23. Checklist trước khi phát hành

### Cấu trúc và nội dung

- [ ] Trang trợ giúp có `<!doctype html>`, `lang="vi"`, `meta charset="utf-8"`, `title` và viewport hợp lý.
- [ ] Có một `h1` diễn đạt đúng mục đích; heading tiếp theo theo thứ tự dễ hiểu.
- [ ] Có phần hướng dẫn bằng chữ, không chỉ ảnh, video hoặc icon.
- [ ] Nội dung cốt lõi có mặt từ HTML ban đầu, không phụ thuộc hoàn toàn vào API/script.
- [ ] Có mục lục hoặc điều hướng rõ cho trang dài.
- [ ] Các bước hướng dẫn phản ánh đúng nghiệp vụ và giao diện của thiết bị thực tế.
- [ ] Có trạng thái hữu ích khi không thể tiếp tục, không tuyên bố thành công sai.

### Liên kết và điều hướng

- [ ] Mỗi anchor có tên dễ hiểu và một `href` thật nếu là thao tác điều hướng.
- [ ] Mỗi fragment trong mục lục có ID tồn tại, duy nhất.
- [ ] Đã thử click từng fragment, bao gồm mở trực tiếp URL có hash.
- [ ] Không có link nội bộ dẫn 404 hoặc màn hình trắng trong trạng thái hỗ trợ offline.
- [ ] Đã kiểm tra URL tương đối/root-relative theo entry URL và asset mapping thực.
- [ ] Đã kiểm tra `document.baseURI` và tác động của `<base>` nếu được dùng.
- [ ] Đã thử route có/không trailing slash khi ứng dụng có các route đó.
- [ ] Đã kiểm tra liên kết HTTPS ra ngoài theo navigation policy của host.
- [ ] Đã kiểm tra `target="_blank"` trong WebView/kiosk thay vì giả định có tab.
- [ ] `mailto:`/`tel:` hoặc custom scheme có handler/fallback theo thiết bị thực.
- [ ] Không dùng `javascript:` hoặc bridge native tùy ý làm liên kết trợ giúp.
- [ ] Có đường quay về/đóng trợ giúp đáng tin khi history rỗng.
- [ ] Không dùng `history.back()` như đường thoát duy nhất.
- [ ] Không có nút điều hướng bắt buộc chỉ hoạt động khi JavaScript chạy.

### Tài nguyên và offline

- [ ] Đã lập danh sách tất cả HTML/CSS/JS/ảnh/font/iframe/API/tệp tải xuống cần thiết.
- [ ] Biết tài nguyên nào nằm trong bundle, cache và nguồn Internet nào.
- [ ] File asset được phục vụ đúng URL sau khi WebView áp dụng host mapping.
- [ ] Không có phụ thuộc cốt lõi vào CDN/font/iframe mà không có fallback.
- [ ] Ảnh hướng dẫn có `alt` hữu ích và mô tả bằng chữ đủ để hiểu bước quan trọng.
- [ ] Font fallback hiển thị đúng tiếng Việt có dấu trên thiết bị thật.
- [ ] Đã thử CSS lỗi, JS lỗi, ảnh lỗi và API lỗi riêng biệt.
- [ ] Không coi việc một trang tải khi online là chứng cứ nó chạy offline.
- [ ] Đã thử **fresh offline** trước khi mở trang và **warm offline** sau khi từng online.
- [ ] Nếu dùng service worker, đã kiểm tra secure context, support của host, scope, controller, cache, fallback và update.
- [ ] Không dựa vào `navigator.onLine` làm bằng chứng mọi request được phép.
- [ ] Không nới file-origin/CORS/security settings bừa bãi để che lỗi asset.
- [ ] Khi dữ liệu server chưa xác định thành công, trang trợ giúp không gợi ý gửi lại mù quáng.

### Thiết bị, bảo mật và trợ năng

- [ ] Đã thử trên đúng phiên bản app chủ, WebView engine, hệ điều hành và cấu hình kiosk phát hành.
- [ ] Đã thử cảm ứng, bàn phím, focus, Tab/Enter/Space nếu thiết bị hỗ trợ.
- [ ] Không đòi phím Esc, hover hay browser Back nếu thiết bị không cung cấp.
- [ ] Các nút/link có vùng chạm và cỡ chữ phù hợp với thiết bị được giao.
- [ ] Đã thử phóng to/thu nhỏ, màn hình dọc/ngang và văn bản dài khi áp dụng.
- [ ] Không để link ngoài thoát khỏi phạm vi kiosk ngoài chính sách.
- [ ] Ứng dụng chủ có allowlist scheme/origin và xử lý redirect/tab mới phù hợp.
- [ ] Nếu có bridge native, quyền được giới hạn, nguồn và thông điệp được kiểm soát.
- [ ] Không để URL, log, bản in hoặc link ngoài lộ thông tin nhạy cảm.
- [ ] Có phương án khi iframe, mail client, phone app hoặc printer không có.

### Bản in và nghiệm thu

- [ ] Đã xem print preview/PDF và kiểm tra đủ các bước cốt lõi.
- [ ] Không giấu mất hướng dẫn quan trọng trong vùng mở/thu gọn ở bản in.
- [ ] Nếu kiosk bắt buộc in thật, đã thử chức năng in do host/thiết bị hỗ trợ.
- [ ] Có nguồn tài liệu dự phòng cho nhân viên khi kiosk không có printer.
- [ ] Đã lưu ma trận test với **kết quả thực**, không chỉ danh sách kỳ vọng.
- [ ] Đã ghi app version, entry URL, trạng thái mạng, hành động, kết quả và bằng chứng.
- [ ] Những ca thất bại về không thể mở trợ giúp/không thể thoát đã được sửa trước khi nghiệm thu.

## 24. Ghi nhớ trọng tâm

**Kiểm tra trang trợ giúp trong WebView/kiosk là kiểm tra một đường đi hoàn chỉnh, không chỉ mở một HTML document.** Người dùng cần đến được trang, tìm đúng mục, đọc được hướng dẫn khi tài nguyên lỗi, biết lúc nào phải có mạng và có đường trở lại ứng dụng.

Hãy ưu tiên **liên kết HTML native với đích thật**, fragment và ID duy nhất, URL tương đối phù hợp với asset mapping, nội dung quan trọng có sẵn trong HTML và mô tả bằng chữ ngay cả khi ảnh/video không tải. Không giả định `target="_blank"`, `mailto:`, `tel:`, `history.back()` hay `window.print()` luôn hoạt động trong môi trường nhúng. Những chức năng rời WebView, mở ứng dụng khác, in và đóng màn hình phải có **chính sách/hợp đồng của ứng dụng chủ**.

Cuối cùng, phân biệt **gói offline**, **cache**, **service worker** và **fallback**, thử cả fresh/warm offline, mạng chậm, lỗi CDN, JS/CSS/ảnh/API và thao tác thực trên kiosk. Cấu trúc HTML có ngữ nghĩa, dễ tiếp cận và có thứ tự điều hướng rõ ràng giúp tài liệu WEB_HTML vẫn hữu ích khi tải chậm hoặc gặp lỗi.
