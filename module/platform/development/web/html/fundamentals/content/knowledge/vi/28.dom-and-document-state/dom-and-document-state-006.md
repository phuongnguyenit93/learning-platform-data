# Nội dung được script bổ sung và khác biệt với View Source

Khi mở một trang web, bạn có thể thấy ba bài viết trên màn hình nhưng trong **View Source** chỉ có hai phần tử `<li>` tương ứng. Điều đó không nhất thiết là lỗi. Tài liệu có thể được máy chủ gửi kèm hai mục ban đầu, sau đó JavaScript tạo thêm mục thứ ba vào **DOM đang hoạt động**. Ngược lại, có những phần tử đã nằm trong mã HTML nhưng tạm thời bị ẩn bởi CSS; chúng vẫn ở trong DOM dù không xuất hiện trên màn hình.

Bài học thuộc chương **DOM và trạng thái tài liệu** của mô-đun **WEB_HTML**. Mục tiêu là phân biệt **HTML nhận được từ phản hồi**, **cây DOM do trình duyệt tạo và cập nhật**, **trạng thái hiện tại của giao diện**, cùng cách kiểm tra bằng **View Source**, **Network** và **Elements** trong Developer Tools. Từ đó, bạn sẽ xây dựng trang đúng ngữ nghĩa và dễ tiếp cận, không đánh mất nội dung quan trọng khi script hoặc tài nguyên mạng tải chậm, thất bại.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích sự khác biệt giữa mã HTML của phản hồi, DOM sống (*live DOM*) và nội dung đang được vẽ trên màn hình.
- Nói đúng View Source thường hiển thị điều gì và vì sao nó không phản ánh các nút mới được JavaScript thêm sau khi tải.
- Dùng `document.createElement`, `textContent`, `append` và `replaceChildren` để cập nhật nội dung an toàn trong DOM.
- Phân biệt phần tử mới được tạo, văn bản được sửa, phần tử bị ẩn bằng CSS và trạng thái thuộc tính/thuộc tính đối tượng thay đổi.
- Xác định vai trò của vị trí đặt `script`, `defer`, `async`, `DOMContentLoaded` và `load` khi một đoạn mã cần truy cập DOM.
- Kiểm tra khác biệt qua **View Source**, **Elements**, **Network** và Console, không nhầm trình phân tích HTML tự sửa lỗi với JavaScript can thiệp.
- Tạo trang có nội dung cốt lõi sẵn trong HTML, bổ sung tính năng bằng script và cung cấp trạng thái tải/lỗi rõ ràng.
- Nhận biết các rủi ro về bảo mật, trợ năng và khả năng hoạt động khi JavaScript bị tắt.

## 2. Một trang HTML có nhiều “phiên bản” để quan sát

Trước hết cần tách bốn khái niệm:

1. **Văn bản HTML từ phản hồi:** các byte của tài liệu mà máy chủ gửi cho một yêu cầu cụ thể. Nếu mở tệp cục bộ, đó là nội dung tệp `.html`. Với website có xử lý máy chủ, HTML trả về có thể đã được sinh ra hoặc lắp ghép trước khi đến trình duyệt.
2. **DOM ban đầu do trình duyệt phân tích:** cấu trúc nút được xây dựng từ HTML. Cây DOM không nhất thiết trùng từng ký tự với mã nguồn: bộ phân tích có thể tự tạo một số phần tử hoặc sửa cấu trúc lồng thẻ không hợp lệ.
3. **DOM ở thời điểm đang xem:** cây DOM sau khi script, thao tác người dùng và các tiến trình bất đồng bộ có thể thêm, bỏ, đổi nội dung hoặc thuộc tính. Đây là đối tượng mà phần lớn thao tác trong tab **Elements** đang kiểm tra.
4. **Giao diện được trình bày:** nội dung mà người dùng nhìn thấy hoặc tương tác, còn chịu ảnh hưởng của CSS, kích thước màn hình, trạng thái focus, hình ảnh và các chính sách hiển thị.

Ví dụ nhận được HTML:

~~~html
<ul id="chu-de">
  <li>HTML</li>
  <li>CSS</li>
</ul>
~~~

Sau khi trình duyệt phân tích, script chạy:

~~~js
const danhSach = document.querySelector("#chu-de");
const mucMoi = document.createElement("li");
mucMoi.textContent = "JavaScript";
danhSach.append(mucMoi);
~~~

Ở thời điểm sau khi script chạy, cây DOM có thể tương đương:

~~~html
<ul id="chu-de">
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
~~~

Nhưng **phản hồi HTML ban đầu không tự thay đổi**. Trong nguồn phản hồi, có thể nhìn thấy đoạn **mã JavaScript chứa chuỗi "JavaScript"**, song đó chưa phải một phần tử `li` có sẵn trong danh sách. Chỉ sau khi script thực hiện `createElement` và `append`, nút `li` mới được đưa vào cây DOM.

### Bảng đối chiếu công cụ quan sát

| Công cụ / cách nhìn | Cho bạn thấy điều gì? | Điều cần lưu ý |
| --- | --- | --- |
| **View Page Source / View Source** | Mã HTML nguồn được trình duyệt truy xuất cho trang, thường là HTML của phản hồi. | Không phải bản ghi trực tiếp của DOM sau khi JavaScript cập nhật. Tùy trình duyệt, việc mở nguồn có thể tạo yêu cầu mới nên nội dung máy chủ sinh theo thời điểm có thể khác phản hồi trước đó. |
| **Network → Document → Response** | Nội dung của phản hồi tài liệu đã được ghi nhận trong phiên tải tương ứng. | Phù hợp để đối chiếu chính xác với yêu cầu đang kiểm tra; thông tin có thể khác View Source nếu có lần yêu cầu mới. |
| **Elements / Inspector** | Cây DOM ở thời điểm quan sát, thường gồm thay đổi do script và sửa lỗi cú pháp của HTML parser. | Không phải bản sao nguyên văn phản hồi; một số thuộc tính JavaScript và trạng thái giao diện cũng không hiện đầy đủ dưới dạng thuộc tính HTML. |
| **Console → DOM API** | Có thể truy vấn nút, thuộc tính đối tượng và thực thi truy vấn tại thời điểm hiện tại. | Kết quả phản ánh thời điểm gọi lệnh, có thể đổi sau một tác vụ bất đồng bộ. |
| **Màn hình đang hiển thị** | Kết quả kết hợp DOM, CSS, tài nguyên, kích thước thiết bị và nhiều trạng thái. | Một phần tử nằm trong DOM có thể bị ẩn, và chữ do CSS tạo cũng không nhất thiết là nút văn bản DOM. |

**Quy tắc gỡ lỗi:** muốn biết **server đã gửi gì**, xem phản hồi trong **Network**; muốn biết **script đã làm gì với tài liệu**, xem **Elements** hoặc truy vấn DOM; muốn biết **người dùng nhìn thấy gì**, kiểm tra bố cục, CSS và khả năng tương tác.

## 3. Khi JavaScript bổ sung nội dung vào DOM

### 3.1. Thêm một phần tử bằng DOM API

~~~html
<section aria-labelledby="tieu-de-tin">
  <h2 id="tieu-de-tin">Tin mới</h2>
  <ul id="danh-sach-tin">
    <li>Thư viện mở cửa vào thứ Bảy.</li>
  </ul>
</section>

<script>
  const danhSachTin = document.getElementById("danh-sach-tin");
  const muc = document.createElement("li");
  muc.textContent = "Có thêm buổi trao đổi sách vào Chủ nhật.";
  danhSachTin.append(muc);
</script>
~~~

Vì `script` nằm **sau danh sách**, phần tử có `id="danh-sach-tin"` đã được phân tích khi đoạn mã chạy trong cách tải HTML thông thường. Script tạo nút `li`, đặt văn bản và nối vào `ul` có sẵn.

Đây là **bổ sung DOM**; nó không ghi thêm nội dung vào tệp HTML ở máy chủ. Nếu tải lại trang, DOM thường được xây dựng lại từ phản hồi, sau đó script có thể tạo nút mới một lần nữa.

Nếu mã chạy lại nhiều lần mà không kiểm soát, bạn có thể thấy các mục trùng lặp. Cần thiết kế tính **không lặp ngoài ý muốn** (*idempotence*) hoặc xác định rõ việc chạy lại có phải là chức năng mong muốn hay không.

### 3.2. Thay văn bản của phần tử có sẵn

~~~html
<p id="so-ket-qua">Chưa có kết quả bổ sung.</p>

<script>
  const thongKe = document.getElementById("so-ket-qua");
  thongKe.textContent = "Đang hiển thị 3 kết quả.";
</script>
~~~

Trường hợp này không nhất thiết tạo thêm phần tử HTML mới. Nó **thay nội dung văn bản** của một nút đã có, nên:

- View Source vẫn chứa câu ban đầu “Chưa có kết quả bổ sung”.
- Elements có thể cho thấy câu mới “Đang hiển thị 3 kết quả”.
- Nếu JavaScript không chạy, câu mặc định từ HTML vẫn xuất hiện.

Khi thông tin quan trọng phụ thuộc vào dữ liệu động, câu mặc định không nên cung cấp thông tin sai. Ví dụ “Chưa có dữ liệu bổ sung” có thể phù hợp hơn “Đã có 3 kết quả” nếu chưa biết kết quả thực.

### 3.3. Thay toàn bộ nhóm nút

~~~js
const danhSach = document.getElementById("danh-sach-tin");

const mucA = document.createElement("li");
mucA.textContent = "Hoạt động A";

const mucB = document.createElement("li");
mucB.textContent = "Hoạt động B";

danhSach.replaceChildren(mucA, mucB);
~~~

`replaceChildren` thay thế toàn bộ các nút con của danh sách. Phương pháp này hữu ích nếu cần vẽ lại một danh sách kết quả mới nhưng cũng **xóa các nút con cũ**. Nếu nội dung cũ là thông tin quan trọng để sử dụng khi lỗi mạng, đừng xóa trước khi đã có dữ liệu thay thế hợp lệ.

Với số lượng lớn mục, có thể dùng `DocumentFragment` để nhóm những nút mới trước khi đưa vào cây DOM, nhưng vẫn phải bảo đảm cấu trúc HTML đúng: các mục trực tiếp của `ul` và `ol` phải là `li` phù hợp.

### 3.4. Bổ sung vào DOM không đồng nghĩa với việc hiện lên màn hình

~~~html
<p id="ghi-chu" hidden>Đây là ghi chú có sẵn nhưng đang bị ẩn.</p>
~~~

Ghi chú đã nằm trong **HTML nguồn lẫn DOM**. Thuộc tính `hidden` khiến nó không được hiển thị theo hành vi HTML mặc định. Nếu script chạy:

~~~js
document.getElementById("ghi-chu").hidden = false;
~~~

thì nội dung có thể xuất hiện mà **không có đoạn văn mới nào được tạo**. Ở trường hợp này script chỉ thay đổi trạng thái hiển thị của phần tử đã tồn tại.

Ngược lại, CSS có thể tạo ký tự trang trí bằng `::before`/`::after`; những ký tự đó thuộc phần trình bày do CSS tạo ra, không phải nút `Text` thông thường mà `textContent` của phần tử trả về. Phân biệt **có trong DOM**, **được hiển thị** và **có thể truy cập được** trước khi kết luận “nội dung không tồn tại”.

## 4. View Source khác Elements: so sánh từng tình huống

### 4.1. Trường hợp script thêm một li

HTML nguồn:

~~~html
<ul id="ds">
  <li>Mục ban đầu</li>
</ul>
<script>
  document.querySelector("#ds").append(
    Object.assign(document.createElement("li"), {
      textContent: "Mục do script tạo"
    })
  );
</script>
~~~

Sau khi script chạy, Elements sẽ có hai `li` trong `ul#ds`, nhưng **HTML trong View Source vẫn chỉ khai báo trực tiếp một `li` trong danh sách**. Nội dung của mục thứ hai được tạo từ lệnh JavaScript.

### 4.2. Trường hợp parser tự sửa HTML

HTML không hợp lệ có thể cho kết quả DOM khác nguồn **ngay cả khi không có JavaScript**:

~~~html
<!-- Sai: p không được chứa div -->
<p>Đoạn mở <div>Khối bên trong</div> đoạn cuối.</p>
~~~

Khi phân tích, trình duyệt có thể đóng `p` trước `div`, rồi tạo các nút khác để xử lý phần kết. Nếu Elements khác View Source, không được kết luận ngay rằng JavaScript đã sửa trang; **HTML parser** cũng có quy tắc tạo cây và sửa lỗi.

Đây là lý do cần viết HTML đúng mô hình nội dung và kiểm tra DOM thực, đặc biệt khi đoạn script dùng `parentElement`, `children` hoặc bộ chọn CSS dựa vào cấu trúc cha–con.

### 4.3. Trường hợp CSS làm ảnh hưởng hình thức

~~~html
<p class="an-noi-dung">Nội dung có mặt trong HTML.</p>
~~~

~~~css
.an-noi-dung {
  display: none;
}
~~~

Phần tử `p` vẫn có trong View Source và DOM. Nó không hiển thị trên màn hình do CSS, và trong tình huống thông thường cũng không có mặt trong cây trợ năng khi `display: none` đang có hiệu lực. Đổi `display` không phải thêm hoặc xóa một `p` trong DOM.

Nếu một nút không nhìn thấy, kiểm tra thêm `visibility`, `opacity`, vị trí, kích thước, phần tử cha và điều kiện responsive thay vì chỉ tìm URL hoặc script.

### 4.4. Trường hợp cập nhật thuộc tính đối tượng (property), không phải thuộc tính HTML (attribute)

~~~html
<label for="ten">Tên người tham dự</label>
<input id="ten" name="ten" value="Chưa nhập">

<script>
  document.getElementById("ten").value = "Lan";
</script>
~~~

Ở đây `input.value` là **giá trị hiện thời của điều khiển**. Thuộc tính HTML `value="Chưa nhập"` ban đầu thể hiện **giá trị mặc định**; khi script gán property `value`, nó không nhất thiết sửa chuỗi thuộc tính `value` mà bạn nhìn thấy trong Elements. Người dùng cũng có thể gõ vào ô nhập làm property thay đổi mà DOM attribute vẫn giữ nguyên.

Vì vậy, **Elements không cho thấy mọi trạng thái JavaScript chỉ bằng cách đọc thuộc tính của thẻ**. Với biểu mẫu, cần kiểm tra `element.value`, `element.checked`, focus và trạng thái tương ứng trong Console/Properties. Tương tự, một listener được gắn bằng `addEventListener` không tự thành một thuộc tính `onclick` trong HTML.

### 4.5. Trường hợp máy chủ sinh HTML

Giả sử máy chủ dùng một template để tạo phần tử `li` trước khi gửi phản hồi:

~~~html
<ul>
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
~~~

Nếu cả ba mục đã nằm trong **phản hồi Document**, View Source có thể hiển thị đủ ba. Điều đó không có nghĩa nội dung “không động” trong quá trình xây dựng website: **máy chủ đã tạo HTML động trước khi gửi**. Với trang được render phía máy khách, một phần nội dung có thể chỉ xuất hiện sau khi script chạy.

Phân biệt:

| Cách tạo nội dung | HTML phản hồi thường có gì? | Khi nào DOM được bổ sung? |
| --- | --- | --- |
| HTML tĩnh | Nội dung đã viết sẵn. | Trình duyệt phân tích; script có thể không cần thiết. |
| Server-side rendering (SSR) | Nội dung đã được server dựng vào HTML. | DOM hình thành từ nội dung đó; script có thể bổ sung về sau. |
| Client-side rendering (CSR) | Có thể chỉ là khung ứng dụng hoặc một số nội dung ban đầu. | Script chạy rồi tạo/điền phần còn thiếu. |
| Hydration trên HTML dựng từ server | Nội dung ban đầu thường đã có trong phản hồi. | Script gắn tương tác và có thể cập nhật/đối chiếu DOM. |

Không thể xác định tuyệt đối phương pháp triển khai chỉ từ một ảnh chụp màn hình. Hãy kiểm tra **Network → Response**, HTML nguồn và DOM sau khi trang hoạt động.

## 5. Khi nào script có thể chạy so với lúc DOM sẵn sàng?

Một lỗi phổ biến:

~~~html
<head>
  <script>
    // Khi chạy đến đây, body phía dưới có thể chưa được phân tích.
    const tieuDe = document.getElementById("tieu-de");
    tieuDe.textContent = "Đã cập nhật"; // Có thể gây lỗi nếu tieuDe là null.
  </script>
</head>
<body>
  <h1 id="tieu-de">Tiêu đề</h1>
</body>
~~~

Đoạn `script` cổ điển nằm sớm trong `head` có thể chạy trước khi bộ phân tích đi đến `h1`. Vì vậy, `getElementById` có thể trả về `null`. Không nên diễn giải lỗi ấy thành “View Source không có h1”; phần tử vẫn nằm ở phía sau trong tài liệu nguồn, chỉ là **chưa được tạo thành nút DOM tại thời điểm script chạy**.

### 5.1. Đặt script ở cuối body

~~~html
<body>
  <h1 id="tieu-de">Tiêu đề gốc</h1>
  <script>
    document.getElementById("tieu-de").textContent = "Tiêu đề mới";
  </script>
</body>
~~~

Trong ví dụ này, `h1` đã được phân tích trước đoạn script, nên bạn có thể truy cập nó ngay.

### 5.2. Dùng defer cho script ngoài

~~~html
<head>
  <script src="/js/trang.js" defer></script>
</head>
~~~

Với **classic script bên ngoài**, `defer` cho phép phân tích HTML tiếp tục và trì hoãn thực thi script đến khi tài liệu được phân tích xong; các script defer có thứ tự thực thi phù hợp với thứ tự xuất hiện. Đừng áp dụng kết luận này một cách máy móc cho mọi kiểu script. Thuộc tính `defer` trên script inline cổ điển không có cùng tác dụng như với script có `src`.

### 5.3. async khác defer

~~~html
<head>
  <script src="/js/phan-tich-truy-cap.js" async></script>
</head>
~~~

Script cổ điển bên ngoài có `async` có thể thực thi khi tải xong, **không bảo đảm đợi toàn bộ DOM đã phân tích** và không giữ thứ tự với các async script khác. Nó phù hợp hơn cho tác vụ tương đối độc lập với cấu trúc tài liệu. Nếu script async cần một nút DOM cụ thể, phải kiểm tra thời điểm sẵn sàng và thiết kế logic tương ứng.

Các script module có hành vi tải và thực thi khác classic script; module thông thường được xử lý theo kiểu trì hoãn nếu không dùng `async`. Không suy ra quy tắc thời điểm chạy từ một thuộc tính mà bỏ qua `type="module"`.

### 5.4. DOMContentLoaded, load và readyState

~~~html
<script>
  document.addEventListener("DOMContentLoaded", () => {
    const noiDung = document.getElementById("noi-dung-chinh");
    if (noiDung) {
      console.log("Đã có vùng nội dung chính trong DOM:", noiDung.id);
    }
  });
</script>
~~~

`DOMContentLoaded` được phát khi HTML đã được phân tích và các script defer/module cần thiết đã thực thi; sự kiện **không chờ mọi ảnh tải xong**. `window.load` xảy ra muộn hơn, sau khi các tài nguyên phụ thuộc thuộc phạm vi sự kiện load đã hoàn tất tải hoặc kết thúc; nó không phải điều kiện cần để thao tác với một đoạn văn có sẵn.

`document.readyState` thường đi qua các trạng thái:

| Giá trị | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| `loading` | Bộ phân tích vẫn đang xử lý tài liệu. | Một số nút ở phía sau có thể chưa tồn tại. |
| `interactive` | Phân tích HTML đã hoàn tất. | Một số script trì hoãn/module vẫn có thể đang thực thi; `DOMContentLoaded` chưa chắc đã phát. |
| `complete` | Tài liệu và các tài nguyên thuộc giai đoạn tải đã hoàn tất. | Không có nghĩa mọi yêu cầu fetch hoặc cập nhật động về sau đều xong. |

Nếu một script được tải bất đồng bộ **sau khi DOMContentLoaded đã phát**, việc chỉ gắn listener mới có thể bỏ lỡ sự kiện. Mẫu khởi tạo an toàn hơn cho nhiều trường hợp là:

~~~js
function khoiTao() {
  const muc = document.getElementById("noi-dung-chinh");
  if (!muc) return;

  // Các thao tác cần DOM đã phân tích nằm ở đây.
  console.log("Đã sẵn sàng:", muc.tagName);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", khoiTao, { once: true });
} else {
  khoiTao();
}
~~~

Khi dùng `khoiTao`, cũng cần tránh gắn listener trùng hoặc tạo thêm DOM lặp lại nếu logic khởi tạo được gọi từ nhiều nơi.

## 6. Ví dụ hoàn chỉnh: nhìn thấy sự khác biệt sau khi script chạy

Ví dụ là một trang `index.html` tự chứa, không phụ thuộc ảnh, thư viện JavaScript hoặc máy chủ. Nội dung **thiết yếu** được viết sẵn bằng HTML: tiêu đề, hai hoạt động, hướng dẫn tham gia và liên kết điều hướng nội bộ. JavaScript chỉ **bổ sung** một mục thứ ba; người dùng có thể chọn một nút để bổ sung mục thứ tư.

Lưu tệp UTF-8 và mở bằng trình duyệt. Sau đó, so sánh **View Source** với **Elements**.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Bài thực hành quan sát sự khác nhau giữa HTML nguồn và DOM."
    >
    <title>Lịch thư viện - HTML nguồn và DOM</title>
    <style>
      body {
        max-width: 48rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }

      li {
        margin-block: 0.45rem;
      }

      button {
        padding: 0.5rem 0.75rem;
        font: inherit;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung-chinh">Đến nội dung chính</a>

    <header>
      <p><strong>Thư viện minh họa</strong></p>
      <nav aria-label="Điều hướng trang">
        <ul>
          <li><a href="#lich">Lịch hoạt động</a></li>
          <li><a href="#huong-dan">Cách tham gia</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <h1>Hoạt động tại thư viện</h1>

      <section aria-labelledby="tieu-de-lich">
        <h2 id="tieu-de-lich">Lịch hoạt động</h2>

        <!-- View Source có sẵn đúng hai mục li trong danh sách này. -->
        <ul id="lich">
          <li>Thứ Bảy, 9 giờ: Cùng đọc sách.</li>
          <li>Thứ Bảy, 14 giờ: Thảo luận theo nhóm.</li>
        </ul>

        <p id="trang-thai" role="status">
          Lịch cơ bản gồm hai hoạt động.
        </p>

        <!-- Chỉ hiện nút khi JavaScript đã gắn xử lý sự kiện. -->
        <button id="nut-them" type="button" hidden>
          Hiện thêm một hoạt động
        </button>

        <noscript>
          <p>
            Trang không cần JavaScript để đọc lịch cơ bản.
            Các hoạt động bổ sung có thể không xuất hiện.
          </p>
        </noscript>
      </section>

      <section id="huong-dan" aria-labelledby="tieu-de-huong-dan">
        <h2 id="tieu-de-huong-dan">Cách tham gia</h2>
        <p>
          Đến thư viện trước giờ sinh hoạt 15 phút
          và đăng ký tại quầy hướng dẫn.
        </p>
      </section>
    </main>

    <footer>
      <p>Dữ liệu hoạt động là ví dụ giả định phục vụ học HTML.</p>
    </footer>

    <script>
      const lich = document.getElementById("lich");
      const trangThai = document.getElementById("trang-thai");
      const nutThem = document.getElementById("nut-them");

      function themHoatDong(noiDung) {
        const mucMoi = document.createElement("li");
        mucMoi.textContent = noiDung;
        lich.append(mucMoi);
      }

      // Tự bổ sung mục thứ ba sau khi hai mục gốc đã có trong DOM.
      themHoatDong("Chủ nhật, 9 giờ: Giới thiệu sách mới.");
      trangThai.textContent = "Lịch hiện có 3 hoạt động.";

      // Chỉ công bố nút khi đã đăng ký xong hành vi nhấp.
      nutThem.addEventListener("click", () => {
        themHoatDong("Chủ nhật, 14 giờ: Trao đổi sách cũ.");
        trangThai.textContent = "Lịch hiện có 4 hoạt động.";
        nutThem.disabled = true;
      });

      nutThem.hidden = false;
    </script>
  </body>
</html>
~~~

### Kết quả quan sát dự kiến

| Thời điểm hoặc công cụ | Số `li` trong riêng `ul#lich` | Trạng thái khác |
| --- | --- | --- |
| HTML nguồn trước khi script chạy | 2 | `button` có thuộc tính `hidden`; `p#trang-thai` nói có hai hoạt động. |
| DOM sau khi script chạy lần đầu | 3 | Mục “Giới thiệu sách mới” có thêm trong DOM; nút đã được hiện; thông báo có ba hoạt động. |
| DOM sau khi nhấp nút một lần | 4 | Thêm mục “Trao đổi sách cũ”; nút bị vô hiệu hóa để tránh thêm trùng; thông báo có bốn hoạt động. |
| Trang khi tắt JavaScript và tải lại | 2 | Nội dung gốc, liên kết và hướng dẫn vẫn dùng được; nút tiếp tục ẩn; phần `noscript` xuất hiện. |

Chú ý số lượng được tính **chỉ trong `ul#lich`**, không tính hai `li` của thanh điều hướng. Sau khi nhấp nút, View Source vẫn thể hiện **hai mục viết trực tiếp trong danh sách ở nguồn HTML** dù trong mã `script` cũng có những chuỗi văn bản để tạo hai mục bổ sung. Đếm thẻ `li` trong danh sách, không chỉ tìm kiếm từ khóa của hoạt động, để tránh hiểu nhầm mã nguồn script là nội dung HTML đã tồn tại.

### Các bước thử nghiệm

1. Mở `index.html`, nhìn danh sách hoạt động. Khi script chạy, bạn thường thấy ba mục ngay sau khi tải; mục thứ ba không được viết trực tiếp trong danh sách ở HTML nguồn.
2. Mở **View Source** và tìm `<ul id="lich">`; đếm hai phần tử `li` đã viết trong danh sách.
3. Mở **Developer Tools → Elements**, chọn `ul#lich` và đếm ba phần tử `li`. Kiểm tra `button#nut-them` đã không còn trạng thái `hidden`.
4. Nhấp nút “Hiện thêm một hoạt động”; kiểm tra mục thứ tư xuất hiện và `button` trở thành `disabled`.
5. Trong **Console**, thử `document.querySelectorAll("#lich > li").length`. Sau khi nhấp một lần, giá trị dự kiến là `4`.
6. Tải lại trang, xem số mục trở về ba nếu script chạy bình thường. Không có lưu dữ liệu trên server/local storage trong ví dụ; mục do người dùng thêm không được giữ qua lần tải lại.
7. Tắt JavaScript hoặc dùng cơ chế chặn script của trình duyệt, tải lại. Xác nhận hai mục gốc và liên kết đến “Cách tham gia” vẫn sử dụng được.
8. Tắt CSS, kiểm tra thứ tự DOM vẫn là thứ tự đọc hợp lý và nút/lịch không cần bố cục phức tạp để hiểu được.

### Điều gì xảy ra nếu script lỗi giữa chừng?

Giả sử đoạn script bị vô hiệu hóa hoặc dừng trước khi chạy `themHoatDong`: danh sách gốc vẫn còn hai mục, người dùng vẫn đọc được lịch và hướng dẫn. Nút được đặt `hidden` sẵn nên không tạo một điều khiển bấm được nhưng vô tác dụng.

Nếu script dừng sau khi thêm mục thứ ba nhưng trước khi gắn xử lý nút, nút vẫn ẩn. Đó là một tính chất có chủ đích của **nâng cấp dần (progressive enhancement)**: nội dung thiết yếu và hành vi cơ bản không dựa vào JavaScript. Không nên suy luận mọi trang CSR sẽ có tính chất này nếu ban đầu nó chỉ có một khung rỗng.

## 7. Nội dung tải bất đồng bộ: fetch và thời điểm thay đổi DOM

Trên website thực, script có thể gọi API và **bổ sung nội dung sau vài giây**. Khoảng trễ này khiến View Source, Elements ở giây đầu và Elements sau khi dữ liệu về có những kết quả khác nhau.

Mẫu sau chỉ minh họa cách tổ chức khi có endpoint `/api/thong-bao` thật. Nó **không hoạt động độc lập** nếu máy chủ không triển khai API này và không nên dùng để thay thế dữ liệu quan trọng đã có sẵn trong HTML.

~~~html
<section aria-labelledby="tieu-de-thong-bao">
  <h2 id="tieu-de-thong-bao">Thông báo bổ sung</h2>
  <p id="trang-thai-tai" role="status">Chưa có thông báo bổ sung.</p>
  <ul id="thong-bao-bo-sung"></ul>
</section>
~~~

~~~js
async function taiThongBao() {
  const trangThai = document.getElementById("trang-thai-tai");
  const danhSach = document.getElementById("thong-bao-bo-sung");

  trangThai.textContent = "Đang tải thông báo bổ sung…";

  try {
    const phanHoi = await fetch("/api/thong-bao");

    if (!phanHoi.ok) {
      throw new Error("Máy chủ không trả về dữ liệu hợp lệ.");
    }

    const duLieu = await phanHoi.json();

    if (!Array.isArray(duLieu)) {
      throw new Error("Cấu trúc dữ liệu không đúng dự kiến.");
    }

    const danhSachMoi = document.createDocumentFragment();

    for (const dong of duLieu) {
      if (typeof dong !== "string") continue;
      const li = document.createElement("li");
      li.textContent = dong;
      danhSachMoi.append(li);
    }

    danhSach.replaceChildren(danhSachMoi);
    trangThai.textContent =
      "Đã tải " + danhSach.children.length + " thông báo bổ sung.";
  } catch (loi) {
    trangThai.textContent =
      "Không tải được thông báo bổ sung. Nội dung chính vẫn có sẵn.";
    console.error(loi);
  }
}

// Gọi taiThongBao() sau khi DOM của khu vực trên đã được tạo.
~~~

Một số quyết định quan trọng:

- Thông tin **thiết yếu** vẫn được xuất bản bằng HTML gốc. Vùng API ở trên dành cho **thông báo bổ sung**, không phải nơi duy nhất để hiển thị lịch/địa chỉ/đường dẫn quan trọng.
- `fetch` là bất đồng bộ; trạng thái DOM có thể khác nhau giữa lúc chưa gửi yêu cầu, đang tải, tải xong và tải thất bại. `DOMContentLoaded` không có nghĩa mọi yêu cầu fetch về sau đã hoàn tất.
- `response.ok` cần được kiểm tra: `fetch` thường không tự từ chối promise chỉ vì server trả HTTP 404/500.
- Xử lý dữ liệu theo cấu trúc dự kiến và dùng `textContent` để hiển thị chuỗi dưới dạng văn bản; không ghép dữ liệu không tin cậy vào `innerHTML`.
- Chỉ thay danh sách sau khi đã có kết quả được kiểm tra, tránh xóa dữ liệu hiện tại rồi để một vùng trống nếu mạng lỗi.
- Nếu yêu cầu có thể hoàn thành ngoài thứ tự (ví dụ người dùng tìm kiếm liên tiếp), ứng dụng cần kiểm soát kết quả cũ bằng token yêu cầu hoặc `AbortController` để không ghi đè dữ liệu mới hơn.
- Với cập nhật động, thông báo `role="status"` giúp công nghệ hỗ trợ có cơ hội nhận biết trạng thái. Việc một thông báo cụ thể được đọc ra còn phụ thuộc trình đọc màn hình và cách triển khai.

### Trường hợp không có JavaScript

Nếu các kết quả là nội dung cốt lõi của trang, cân nhắc xuất chúng ngay trong HTML từ máy chủ, có đường phân trang/biểu mẫu `GET` hoạt động bằng liên kết thông thường. JavaScript có thể tăng tốc thao tác, nhưng không nên buộc người đọc phải đợi API chỉ để thấy tiêu đề và thông tin cơ bản.

`<noscript>` có thể đưa ra một thông báo hoặc liên kết thay thế, nhưng **không thể tự cứu** một giao diện mà toàn bộ dữ liệu cần thiết chỉ được dựng bởi script và không có endpoint/trang thay thế.

## 8. Bảo mật: tạo nội dung động đúng cách

### 8.1. textContent cho văn bản không tin cậy

~~~js
const tenNguoiDung = '<img src=x onerror=alert(1)>';

const p = document.createElement("p");
p.textContent = tenNguoiDung;
document.body.append(p);
~~~

Nếu dữ liệu là chuỗi như trên, `textContent` đưa nó vào dưới dạng **văn bản**, không phân tích như HTML. Người đọc thấy các ký tự của chuỗi, thay vì trình duyệt cố tạo một ảnh và thực thi mã gắn với thuộc tính sự kiện. Trong ví dụ này, nội dung chuỗi chỉ minh họa sự khác nhau giữa dữ liệu và mã HTML.

Cách nguy hiểm khi nối trực tiếp dữ liệu ngoài:

~~~js
// Không dùng khi tenNguoiDung là dữ liệu không tin cậy:
document.body.innerHTML += "<p>" + tenNguoiDung + "</p>";
~~~

`innerHTML` phân tích chuỗi thành cấu trúc HTML. Khi ghép nội dung chưa được xác minh, ứng dụng có nguy cơ **DOM-based XSS**. Nếu thực sự cần hiển thị HTML đã cho phép từ nguồn ngoài, hãy sử dụng cơ chế khử mã độc (*sanitization*) được thiết kế phù hợp, chính sách bảo mật và quy trình kiểm thử; không tự giả định rằng thay vài dấu ký tự là đủ.

### 8.2. Không dùng document.write để dựng giao diện hiện đại

`document.write()` có các hành vi phụ thuộc giai đoạn phân tích tài liệu và có thể gây hậu quả khó dự đoán; khi gọi vào tài liệu đã tải, nó có thể làm thay thế nội dung trang. Nó cũng không phải giải pháp để “cập nhật View Source”.

Thay vì ghi vào luồng HTML bằng `document.write`, dùng `createElement`, `append`, `replaceChildren` hoặc API DOM thích hợp; với trang cốt lõi, ưu tiên HTML được server hoặc bộ tạo trang tĩnh cung cấp từ đầu.

### 8.3. Truy cập DOM có thể thất bại

Nếu bộ chọn không tìm thấy nút, lời gọi sẽ trả về `null`:

~~~js
const danhSach = document.getElementById("khong-ton-tai");

if (!danhSach) {
  console.warn("Không tìm thấy danh sách để cập nhật.");
} else {
  const li = document.createElement("li");
  li.textContent = "Nội dung hợp lệ";
  danhSach.append(li);
}
~~~

Lỗi có thể xảy ra do chạy script quá sớm, `id` sai hoặc tài liệu đã đổi giao diện. Cần kiểm tra DOM hiện tại trước khi kết luận tài nguyên tải hỏng.

## 9. Trợ năng và tính bền vững khi DOM thay đổi

### 9.1. Giữ HTML ngữ nghĩa khi tạo nút mới

Nếu một danh sách có mục mới, tạo `li` thật chứ không dùng ba đoạn `div` rồi trang trí thành dấu đầu dòng:

~~~js
const li = document.createElement("li");
li.textContent = "Hoạt động bổ sung";
document.getElementById("lich").append(li);
~~~

Đồng thời, giữ `h1`, `h2`, `nav`, `main`, `a href`, `button` và `label` đúng chức năng. Script không nên biến vùng tương tác thành một `span` có `onclick` nhưng thiếu khả năng kích hoạt bằng bàn phím.

### 9.2. Thay đổi DOM không đồng nghĩa tự thông báo cho mọi người

Nếu thêm kết quả mới ở một vùng nằm xa vị trí focus, người dùng trình đọc màn hình có thể chưa biết có thay đổi. Có thể cập nhật một vùng thông báo:

~~~html
<p id="ket-qua-trang-thai" role="status">
  Đang hiển thị hai kết quả.
</p>
~~~

~~~js
document.getElementById("ket-qua-trang-thai").textContent =
  "Đang hiển thị ba kết quả.";
~~~

`role="status"` thường mang hành vi live region lịch sự, nhưng không đảm bảo tất cả tổ hợp trình duyệt/công nghệ hỗ trợ sẽ đọc thông báo giống nhau. Không dùng `role="alert"` cho mọi biến đổi nhỏ; chỉ nên gây ngắt quãng khi thực sự cần.

Khi một cập nhật khiến các mục tương tác biến mất, chú ý tới **focus**: không xóa nút đang nhận focus rồi bỏ người dùng không biết đang ở đâu. Nếu điều hướng sang một “trang” mới trong SPA, cần cân nhắc đồng bộ tiêu đề tài liệu, heading và focus theo thiết kế ứng dụng.

### 9.3. Sẵn có trước khi script chạy là một lợi thế

Một trang có nội dung quan trọng ở HTML đầu tiên đem lại lợi ích khi:

- JavaScript tải chậm, lỗi kết nối hoặc bị người dùng tắt.
- API trả dữ liệu muộn hoặc thất bại.
- Trình duyệt đang phân tích HTML và chưa đến thời điểm thực thi script.
- Trình đọc màn hình, công cụ kiểm thử hoặc bot lập chỉ mục kiểm tra phần nội dung ban đầu.

Một số công cụ tìm kiếm **có thể thực thi JavaScript**, nhưng khả năng, thời điểm và mức độ hỗ trợ khác nhau. Không nên khẳng định mọi bot chỉ đọc View Source hoặc mọi bot đều render được tất cả ứng dụng. Với thông tin quan trọng cần truy cập và dễ khám phá, xuất bản HTML ban đầu có cấu trúc vẫn là lựa chọn bền vững.

### 9.4. Script không thay thế chức năng gốc của liên kết và biểu mẫu

Một liên kết như:

~~~html
<a href="/lich">Xem lịch đầy đủ</a>
~~~

có thể hoạt động nhờ điều hướng HTML thông thường nếu máy chủ có đường dẫn `/lich`. Một script có thể bắt sự kiện để điều hướng mượt hơn, nhưng nếu không có URL/đích thật, người dùng sẽ mất khả năng điều hướng khi script không chạy.

Tương tự, một biểu mẫu `method="get"` có `action` được triển khai thực sự có thể hoạt động mà không cần JavaScript. Thiết kế kiểu “HTML có sẵn trước, script cải thiện sau” gọi là **progressive enhancement**.

## 10. Gỡ lỗi từng bước bằng Developer Tools

Khi gặp câu hỏi “Tại sao View Source khác giao diện?”, làm theo trình tự:

1. **Chọn đúng yêu cầu tài liệu.** Mở tab **Network**, bật giữ log nếu cần, tải lại trang và chọn yêu cầu loại **Document**; xem URL, mã trạng thái và nội dung **Response**.
2. **Đối chiếu HTML nguồn.** Mở **View Source** để xem các phần tử viết trong HTML. Nếu trang được máy chủ sinh theo phiên/người dùng, nhớ rằng View Source có thể không cùng một lần yêu cầu với Response bạn vừa xem.
3. **Quan sát DOM hiện tại.** Trong **Elements**, tìm `id` hoặc `class` của vùng cần kiểm tra. Xem số nút con, nội dung, thuộc tính `hidden`/`disabled` và mối quan hệ cha–con.
4. **Truy vấn bằng Console.** Ví dụ `document.querySelectorAll("#lich > li").length`; kiểm tra các property quan trọng như `input.value`, `element.hidden` hoặc `document.readyState`.
5. **Kiểm tra thời điểm.** Tải lại với mạng chậm, quan sát trước/sau khi script chạy hoặc sau khi yêu cầu API hoàn thành. Với nội dung động, có thể thấy nhiều trạng thái DOM nối tiếp.
6. **Tìm lỗi script.** Xem **Console** có `TypeError` (ví dụ `null`), lỗi cú pháp hay lỗi do CSP chặn script. Kiểm tra Network có lỗi tải file JS hoặc API không.
7. **Kiểm tra CSS và DOM khác nhau.** Phần tử tồn tại nhưng không hiển thị? Xem `display`, `visibility`, `hidden`, kích thước, vị trí và quy tắc media.
8. **Thử tắt JavaScript.** Tải lại và xem những thông tin, liên kết, biểu mẫu nào còn hoạt động. Đây là phép thử quan trọng cho mục tiêu nội dung bền vững.
9. **Thử bàn phím và trợ năng.** Đi bằng Tab và Enter, kiểm tra nút có tên, trạng thái báo bổ sung và focus không bị mất sau khi DOM cập nhật.

### Những lệnh Console hữu ích

~~~js
// Cây DOM đang có bao nhiêu li trực tiếp trong danh sách?
document.querySelectorAll("#lich > li").length;

// Văn bản hiện tại trong vùng trạng thái là gì?
document.getElementById("trang-thai")?.textContent?.trim();

// Script đã bỏ thuộc tính hidden của nút chưa?
document.getElementById("nut-them")?.hidden;

// HTML hiện tại dưới dạng chuỗi tuần tự hóa:
document.getElementById("lich")?.outerHTML;

// Tài liệu đang ở giai đoạn tải nào?
document.readyState;
~~~

`outerHTML` tạo ra chuỗi HTML từ **cấu trúc DOM hiện tại của phần tử**. Nó không đồng nghĩa với HTML server đã gửi, và cũng không phải bản chụp đầy đủ mọi trạng thái nội bộ (chẳng hạn listener được gắn bởi `addEventListener`, một số property hay nội dung shadow DOM). Đừng dùng `outerHTML` thay cho Network Response khi cần điều tra nguồn gốc dữ liệu.

Nếu một ứng dụng tự cập nhật nhiều lần, có thể đặt breakpoint tại mã bổ sung nút hoặc dùng DOM breakpoint trong Elements. `MutationObserver` cũng quan sát được biến đổi nút/thuộc tính, nhưng thường chưa cần đến nó cho bài kiểm tra đầu tiên; hãy bắt đầu với HTML nguồn, DOM hiện tại và thời điểm script chạy.

## 11. Những nhầm lẫn thường gặp

| Nhận định hoặc thao tác sai | Vấn đề | Cách hiểu/sửa đúng |
| --- | --- | --- |
| “View Source không có nút mới, vậy trang đang bị lỗi.” | Script có thể bổ sung nút sau khi DOM được tạo. | So sánh Document Response với Elements và thời điểm thực thi. |
| “Elements khác nguồn tức chắc chắn JavaScript đã thay đổi.” | HTML parser cũng có thể tự sửa cấu trúc không hợp lệ. | Kiểm tra mô hình lồng thẻ và DOM khi tắt script. |
| “Đổi `innerHTML` là sửa HTML server trả về.” | Chỉ thay đổi DOM phía trình duyệt; phản hồi gốc không đổi. | Phân biệt thao tác client với sinh HTML ở server. |
| “Không thấy phần tử trên màn hình thì phần tử không nằm trong DOM.” | CSS/`hidden` có thể che phần tử đã tồn tại. | Kiểm tra Elements và Computed styles. |
| “DOMContentLoaded nghĩa là ảnh và API đều tải xong.” | Sự kiện không chờ mọi tài nguyên hoặc fetch về sau. | Phân biệt các giai đoạn và tự quản lý trạng thái API. |
| “Script trong `head` luôn tìm được các nút ở `body`.” | Có thể chạy khi nút còn chưa được phân tích. | Đặt script cuối body, dùng defer đúng loại hoặc lắng nghe trạng thái DOM. |
| “`async` cũng giữ thứ tự và chờ parse HTML như `defer`.” | Hành vi thực thi khác nhau. | Chọn chiến lược tải script theo phụ thuộc vào DOM. |
| “Giá trị hiện trong input luôn khớp HTML attribute `value`.” | Property hiện thời có thể khác attribute mặc định. | Truy vấn `input.value` để xem giá trị hiện tại. |
| “Gắn listener thì Elements sẽ có thuộc tính `onclick`.” | `addEventListener` không sửa attribute sự kiện. | Kiểm tra listener qua công cụ gỡ lỗi hoặc hành vi thực. |
| “Không cần trạng thái tải/lỗi, chỉ cần chờ fetch.” | Người dùng khó biết có nội dung sắp đến hay đang lỗi. | Giữ nội dung cơ bản và thông báo rõ trạng thái bổ sung. |
| “Mọi nội dung động đều nên đưa vào `innerHTML`.” | Có thể gây XSS và khó kiểm soát cấu trúc. | Ưu tiên DOM API và `textContent` cho chuỗi không tin cậy. |
| “Trình đọc màn hình tự thông báo mọi nút li vừa thêm.” | Không phải mọi biến đổi DOM đều được thông báo. | Dùng status thích hợp và quản lý focus khi cần. |
| “Tắt JavaScript mà trang trắng là bình thường, không cần xem xét.” | Nội dung quan trọng có thể bị khóa sau script. | Cân nhắc SSR/HTML cơ bản và progressive enhancement. |

## 12. Bài tập thực hành

### Bài A — Dự đoán View Source và DOM

Cho tài liệu:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Bài kiểm tra</title>
  </head>
  <body>
    <ul id="ket-qua">
      <li>Bài 1</li>
    </ul>

    <script>
      const ul = document.getElementById("ket-qua");
      const li = document.createElement("li");
      li.textContent = "Bài 2";
      ul.append(li);
    </script>
  </body>
</html>
~~~

Hãy trả lời:

1. Trong HTML nguồn, có bao nhiêu `li` được viết trực tiếp trong `ul#ket-qua`?
2. Sau khi script chạy thành công, `ul#ket-qua` có bao nhiêu nút `li` trong DOM?
3. Tải lại với JavaScript bị tắt, người dùng nhìn thấy những mục nào?
4. Chuỗi “Bài 2” có thể vẫn xuất hiện khi tìm kiếm văn bản trong View Source không? Vì sao điều đó **không** chứng minh đã có nút `li` thứ hai trong mã HTML ban đầu?

### Bài B — Phân biệt lỗi phân tích và lỗi script

Cho mã:

~~~html
<p>Xin chào <div id="hop">Nội dung riêng</div> bạn đọc.</p>
~~~

1. Mã có hợp lệ không? Vì sao?
2. Nếu Elements tạo cây khác cách thụt lề của đoạn trên, có cần JavaScript mới xảy ra không?
3. Hãy viết lại thành HTML hợp lệ nếu cụm “Nội dung riêng” chỉ là một phần nằm trong câu.

### Bài C — Tự thêm mục mà không dùng innerHTML

Từ HTML:

~~~html
<section>
  <h2>Thông báo</h2>
  <ul id="thong-bao">
    <li>Ngày mai thư viện mở cửa.</li>
  </ul>
  <p id="trang-thai" role="status">Có 1 thông báo.</p>
</section>
~~~

Hãy viết JavaScript để:

1. Tạo `li` mới chứa văn bản **“Thứ Bảy có buổi sinh hoạt nhóm.”**.
2. Nối nó vào cuối `ul#thong-bao`.
3. Đổi trạng thái thành **“Có 2 thông báo.”**.
4. Không dùng `innerHTML` hoặc `document.write`.
5. Chọn vị trí đặt script phù hợp để các nút DOM đã tồn tại trước khi script chạy.

### Bài D — Kiểm tra trường hợp lỗi script

Mở `index.html` ở mục 6 rồi:

1. Xem trong **View Source** có mấy `li` ở `ul#lich`; xem trong **Elements** sau khi tải có mấy.
2. Nhấp “Hiện thêm một hoạt động”, rồi kiểm tra số mục và `disabled` trong Elements.
3. Tải lại và dự đoán số mục. Vì sao mục bổ sung khi nhấp không được giữ?
4. Tắt JavaScript rồi tải lại: lịch còn bao nhiêu mục? Nút có hiện không? Người dùng còn biết cách tham gia không?
5. Thử tắt CSS để xác nhận nút, danh sách và thông báo vẫn được đọc theo thứ tự có nghĩa.
6. Giải thích vì sao View Source không phải công cụ duy nhất để kiểm tra ứng dụng render phía client.

### Bài E — Chọn phương án triển khai

Bạn xây trang thông báo thư viện có:

- Giờ mở cửa và địa chỉ: thông tin bắt buộc.
- Danh sách hoạt động đã công bố: người đọc cần xem ngay.
- Lượt người đang xem trang: thông tin bổ sung, có thể không tải được.
- Nút “Xem thêm thông báo”: tính năng tăng cường bằng JavaScript.

Hãy phân loại nội dung nào phải có ngay trong HTML, nội dung nào có thể lấy qua API, và cách xử lý nếu JavaScript hoặc API thất bại. Đề xuất một vùng thông báo trạng thái để người dùng hiểu khi nội dung bổ sung được tải xong.

### Gợi ý tự đối chiếu

**Bài A:** (1) Nguồn có **1** `li` trực tiếp trong danh sách; (2) DOM sau script có **2**; (3) JavaScript tắt chỉ còn “Bài 1”; (4) chuỗi “Bài 2” có trong mã JavaScript của View Source, nhưng **không phải** thẻ `li` trong danh sách trước khi chạy.

**Bài B:** `p` không chứa được `div` nên cấu trúc không hợp lệ; HTML parser có thể tự đóng `p`, không cần script. Nếu chỉ cần định dạng cụm chữ nội dòng, sửa thành:

~~~html
<p>Xin chào <span id="hop">Nội dung riêng</span> bạn đọc.</p>
~~~

**Bài C — Một đáp án:**

~~~html
<script>
  const ds = document.getElementById("thong-bao");
  const mucMoi = document.createElement("li");
  mucMoi.textContent = "Thứ Bảy có buổi sinh hoạt nhóm.";
  ds.append(mucMoi);

  document.getElementById("trang-thai").textContent =
    "Có 2 thông báo.";
</script>
~~~

Đặt script này sau `section` trong body, hoặc chạy nó khi DOM đã sẵn sàng. Nội dung mặc định vẫn tồn tại khi JavaScript không chạy.

**Bài D:** View Source có hai mục viết sẵn, DOM sau script có ba, sau khi nhấp có bốn. Tải lại trang không lưu thao tác click vì mẫu không có lưu trạng thái; script tự thêm lại mục thứ ba. JavaScript tắt thì có hai mục gốc, nút ẩn, phần `noscript` và hướng dẫn tham gia vẫn dùng được. Elements phản ánh những thay đổi mà View Source không thể hiện.

**Bài E:** Giờ mở cửa, địa chỉ và danh sách đã công bố nên nằm trong HTML ban đầu (hoặc phản hồi render từ server). Lượt người đang xem có thể tải qua API; thất bại thì ghi “Chưa có dữ liệu lượt xem” hoặc bỏ thông tin phụ mà không ảnh hưởng hoạt động chính. Nút chỉ xuất hiện khi đã gắn sự kiện thật; sau khi tải thêm, cập nhật danh sách đúng cấu trúc và thông báo trong `role="status"`. Nếu thao tác cần tồn tại qua lần tải lại, phải có cơ chế lưu dữ liệu riêng ở backend hoặc nơi lưu phù hợp, không phải chỉ thao tác DOM.

## 13. Danh sách tự kiểm tra trước khi hoàn thành

- [ ] Tôi phân biệt rõ **HTML phản hồi**, **DOM sau phân tích**, **DOM sau script** và **giao diện đang hiển thị**.
- [ ] Tôi dùng **Network → Response** để xem dữ liệu phản hồi, **View Source** để xem HTML nguồn, **Elements** để kiểm tra DOM hiện tại.
- [ ] Tôi không kết luận mọi khác biệt giữa View Source và Elements đều do JavaScript; parser cũng có thể sửa cây.
- [ ] Tôi biết `createElement`/`append` tạo và thêm nút DOM chứ không sửa tệp HTML trên máy chủ.
- [ ] Tôi phân biệt phần tử mới được tạo với phần tử có sẵn chỉ bị ẩn hoặc được thay text.
- [ ] Tôi kiểm tra thứ tự chạy script, `defer`/`async` và `DOMContentLoaded` khi dùng DOM API.
- [ ] Tôi không nhầm dữ liệu hiện thời như `input.value` với một HTML attribute bất biến.
- [ ] Tôi ưu tiên `textContent` cho văn bản không tin cậy và tránh `innerHTML` nối dữ liệu tùy ý.
- [ ] Tôi giữ nội dung cốt lõi và liên kết quan trọng trong HTML cơ bản để vẫn dùng được khi script hoặc API thất bại.
- [ ] Khi DOM thay đổi, tôi giữ cấu trúc đúng ngữ nghĩa, trạng thái dễ hiểu, focus hợp lý và khả năng dùng bàn phím.
- [ ] Tôi đã thử View Source, Elements, Console, mạng chậm và chế độ JavaScript tắt.

**Ghi nhớ:** **View Source** chủ yếu cho biết **HTML mà trình duyệt nhận được**, trong khi **Elements** cho biết **cây DOM ở thời điểm bạn đang kiểm tra**. Script có thể thêm, xóa hoặc thay nội dung DOM mà không sửa phản hồi nguồn; trình phân tích HTML và CSS cũng có thể tạo khác biệt giữa mã nguồn, cây DOM và màn hình. Viết nội dung cốt lõi trong HTML, dùng JavaScript để bổ sung và kiểm tra cả hai lớp sẽ giúp trang dễ hiểu, dễ tiếp cận và bền vững hơn trước lỗi tải tài nguyên.
