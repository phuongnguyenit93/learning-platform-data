# noscript và phạm vi sử dụng khi scripting bị tắt

Một trang có thể tải được HTML nhưng JavaScript không chạy: người dùng đã tắt scripting, môi trường duyệt không hỗ trợ hoặc chính sách của môi trường không cho thực thi script. Khi đó, nội dung quan trọng vẫn cần đọc được, liên kết vẫn có thể mở và những thao tác thiết yếu nên có phương án thực hiện bằng HTML thông thường. Phần tử `<noscript>` giúp cung cấp **nội dung thay thế trong trường hợp scripting bị vô hiệu hóa**. Tuy nhiên, nó không phải cơ chế dự phòng cho *mọi* lỗi JavaScript.

Bài thuộc chương **CSS và JavaScript trong HTML** của mô-đun **WEB_HTML**. Trọng tâm là ngữ nghĩa và điều kiện hoạt động của `noscript`, cách dùng trong `head` và `body`, các giới hạn khi script tải lỗi hoặc API thất bại, cùng chiến lược **nâng cấp dần (progressive enhancement)**. Mục tiêu là xây dựng trang HTML đúng ngữ nghĩa, dễ tiếp cận và vẫn sử dụng được khi tài nguyên tải chậm hay gặp sự cố.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích điều kiện trình duyệt xử lý nội dung của `<noscript>` và sự khác nhau giữa **scripting bị tắt** với **JavaScript được bật nhưng chạy lỗi**.
- Đặt `noscript` đúng chỗ trong `body` và biết các giới hạn đặc biệt khi đặt nó trong `head`.
- Viết nội dung thay thế bằng liên kết, biểu mẫu và văn bản HTML có ý nghĩa, không chỉ là thông báo “hãy bật JavaScript”.
- Hiểu vì sao `noscript` không phải cách phát hiện file `.js` tải lỗi, ngoại lệ khi thực thi hoặc yêu cầu `fetch` thất bại.
- Dùng HTML có sẵn làm nền tảng, rồi chỉ hiện điều khiển nâng cao khi script đã gắn xử lý thành công.
- Thiết kế trạng thái tải, lỗi và đường dự phòng cho chức năng động khi scripting **vẫn bật**.
- Kiểm tra trang với scripting bật/tắt, mạng chậm, lỗi tài nguyên và thao tác bằng bàn phím.

## 2. noscript thực sự làm gì?

### 2.1. Ví dụ tối thiểu

~~~html
<p>Danh sách hoạt động có thể được đọc ngay trên trang.</p>

<noscript>
  <p>
    Chức năng lọc nhanh cần JavaScript.
    Bạn vẫn có thể xem toàn bộ danh sách ở bên dưới.
  </p>
</noscript>
~~~

Trong một tài liệu **HTML** được xử lý bởi trình duyệt có hỗ trợ `noscript`:

- **Khi scripting bị vô hiệu hóa cho tài liệu:** nội dung bên trong `noscript` được phân tích và trình bày như nội dung HTML phù hợp.
- **Khi scripting đang được bật:** nội dung dự phòng không được đưa ra như các phần tử HTML thông thường để người dùng xem hoặc tương tác. Với tài liệu `text/html`, bộ phân tích có cách xử lý `noscript` riêng tùy trạng thái scripting.
- Nội dung ngoài `noscript` vẫn được xử lý bình thường trong cả hai trường hợp.

`noscript` không tự kiểm tra một hàm JavaScript có chạy thành công hay không. Nó cũng không tự sửa nội dung, khởi động lại script hoặc tải một thư viện thay thế.

### 2.2. Bảng các tình huống dễ nhầm

| Tình huống | Nội dung `noscript` có phải phương án được kích hoạt không? | Điều cần làm với chức năng quan trọng |
| --- | --- | --- |
| Người dùng tắt JavaScript/scripting rồi tải trang. | **Có**, trong môi trường xử lý HTML hỗ trợ `noscript`. | Cung cấp nội dung và thao tác HTML thay thế thực sự. |
| Trình duyệt không hỗ trợ scripting. | **Có**, theo cơ chế HTML tương ứng. | Giữ liên kết, văn bản và biểu mẫu hoạt động mà không cần script. |
| Scripting bật nhưng file `app.js` trả lỗi 404. | **Không nên kỳ vọng.** Trạng thái scripting của trang thường vẫn là bật. | Giữ nội dung cơ bản trong HTML, không hiện nút chưa gắn hành vi. |
| Scripting bật nhưng mã gặp `TypeError`. | **Không** phải cơ chế phát hiện lỗi này. | Sửa mã, xử lý lỗi và giữ phương án sử dụng không phụ thuộc script. |
| Scripting bật nhưng API `fetch` trả 500 hoặc mất mạng. | **Không**. | Có thông báo lỗi và phương án truy cập dữ liệu/đường dự phòng. |
| Scripting bật nhưng CSS không tải. | Không; đây không phải lỗi scripting. | Để HTML có thứ tự đọc và ý nghĩa ngay cả khi mất kiểu dáng. |
| Ảnh không tải được nhưng script vẫn hoạt động. | Không. | Viết `alt` và giữ thông tin quan trọng ngoài hình ảnh. |
| Một script cụ thể bị CSP chặn trong trang vẫn được xem là có scripting. | Không nên dựa vào `noscript` để phát hiện lỗi chặn từng script. | Kiểm tra Console, CSP và thiết kế dự phòng độc lập với script đó. |

**Kết luận trọng tâm:** `noscript` phù hợp với trường hợp **scripting không được thực thi theo chế độ của môi trường**, chứ không phải một khối `catch` cho mọi sự cố JavaScript. Khi chính sách trình duyệt hoặc môi trường thực thi có những khác biệt cụ thể, hãy kiểm tra hành vi trên môi trường đích; tuyệt đối không lấy `noscript` làm cơ chế duy nhất để bảo vệ nội dung cốt lõi.

### 2.3. noscript không đồng nghĩa với “trang không có JavaScript”

Một trang không dùng JavaScript vẫn có thể có `noscript`, nhưng thường **không cần** nếu không có tính năng nào cần giải thích khi scripting tắt. Ngược lại, có những trang dùng JavaScript chỉ để thêm hiệu ứng hoặc bộ lọc; nếu văn bản, liên kết và biểu mẫu đã hoạt động bằng HTML, người dùng không phải nhìn một thông điệp cảnh báo lớn mỗi khi không có script.

Một câu như “Trang không hỗ trợ JavaScript” cũng không chính xác nếu nguyên nhân là người dùng chủ động tắt scripting. Nên mô tả **tính năng cụ thể bị ảnh hưởng** và **đường tiếp tục có thật** thay vì đoán nguyên nhân.

## 3. Vị trí của noscript trong tài liệu HTML

### 3.1. Trong body: nội dung HTML thay thế

Đây là trường hợp phổ biến và dễ đọc:

~~~html
<main>
  <h1>Danh sách bài học</h1>

  <p>Bạn có thể đọc các bài học bằng liên kết thông thường.</p>

  <noscript>
    <p>
      Tìm kiếm tức thời không khả dụng khi scripting tắt.
      Hãy dùng <a href="/bai-hoc">trang danh sách đầy đủ</a>.
    </p>
  </noscript>
</main>
~~~

Liên kết `/bai-hoc` là URL minh họa; khi xuất bản nó phải trỏ đến trang thực sự tồn tại. Nội dung trong `noscript` ở `body` có thể gồm đoạn văn, danh sách, liên kết, biểu mẫu và các cấu trúc HTML phù hợp với **vị trí đặt**.

Không dùng `noscript` để tạo một cấu trúc mà vị trí cha vốn không cho phép. Ví dụ, tránh nhét phần tử `div` trực tiếp trong `p` chỉ vì nó nằm bên trong `noscript`.

### 3.2. Trong head: quy tắc đặc biệt

`<noscript>` có thể xuất hiện trong `head`, nhưng **nội dung được phép khác** so với trong `body`. Trong bối cảnh `head` của tài liệu HTML, nội dung thay thế chỉ phù hợp với các phần tử như `link`, `style` và `meta` theo các ràng buộc của HTML.

Ví dụ có thể áp dụng stylesheet riêng trong chế độ scripting tắt:

~~~html
<head>
  <meta charset="utf-8">
  <title>Trang học HTML</title>

  <noscript>
    <style>
      .goi-y-khi-khong-co-script {
        border: 1px solid currentColor;
        padding: 0.75rem;
      }
    </style>
  </noscript>
</head>
~~~

Không đặt `p`, `h1` hoặc `a` làm nội dung của `noscript` trong `head` rồi mong nó được hiển thị như nội dung trang. Văn bản và thao tác dành cho người đọc phải nằm trong `body`.

Cũng không nên dùng một chuyển hướng tự động trong `noscript` của `head` để đưa toàn bộ người dùng sang trang khác nếu nội dung hiện tại có thể sử dụng mà không cần script. Chuyển hướng có thể làm mất bối cảnh và gây khó hiểu; một liên kết tự chọn trong `body` thường minh bạch hơn.

### 3.3. Không lồng noscript vào noscript

Không dùng `noscript` bên trong một `noscript` khác. Cấu trúc này không có ý nghĩa phân tầng điều kiện: hai lớp không tương ứng với hai kiểu lỗi khác nhau. Nếu có nhiều phương án dự phòng, hãy trình bày chúng bằng cấu trúc HTML thông thường trong một `noscript` khi cần.

### 3.4. Phạm vi áp dụng: tài liệu HTML, không phải cú pháp XML tùy ý

Cơ chế phân tích có điều kiện của `noscript` được định nghĩa cho tài liệu **HTML**. Với tài liệu được phân tích như XML/XHTML, quy tắc phân tích khác và không nên cho rằng `noscript` có cùng hành vi. Để học và thực hành, dùng tài liệu `<!doctype html>` được phục vụ như `text/html`.

## 4. Dự phòng có ích là một chức năng thực, không chỉ là lời cảnh báo

### 4.1. Tránh thông báo bế tắc

~~~html
<!-- Chưa hữu ích: người đọc không biết phải làm gì tiếp -->
<noscript>
  <p>Vui lòng bật JavaScript để sử dụng website.</p>
</noscript>
~~~

Đoạn này có thể đúng đối với một ứng dụng hoàn toàn phụ thuộc JavaScript, nhưng tự nó **không giúp người đọc hoàn thành mục tiêu**. Nếu có khả năng xây dựng một đường thay thế, hãy nêu cụ thể.

Ví dụ, khi bộ lọc tức thời không chạy:

~~~html
<h2>Các hoạt động trong tuần</h2>

<ul>
  <li>Thứ Bảy: đọc sách cùng nhau.</li>
  <li>Chủ nhật: trao đổi sách cũ.</li>
</ul>

<noscript>
  <p>
    Không có bộ lọc tức thời. Hai hoạt động vẫn được
    liệt kê đầy đủ ở trên.
  </p>
</noscript>
~~~

Với danh sách chỉ có hai mục, thậm chí không nhất thiết cần `noscript`: nội dung đã đủ để người dùng tiếp tục. Dùng nó khi việc giải thích về chức năng bổ sung thật sự tạo giá trị.

### 4.2. Liên kết dự phòng phải có đích thật

~~~html
<noscript>
  <p>
    Không thể mở trình xem tài liệu nâng cao khi scripting tắt.
    Bạn có thể <a href="/tai-lieu/noi-dung">đọc bản HTML của tài liệu</a>.
  </p>
</noscript>
~~~

Chỉ dùng ví dụ này nếu `/tai-lieu/noi-dung` có trang HTML thật, có nội dung tương đương. Nếu đích chỉ là `href="#"` hoặc trang đích lại bắt buộc JavaScript để hiển thị, đây không phải phương án dự phòng hoạt động.

Tránh những nhãn liên kết như “Bấm vào đây”. Cụm “đọc bản HTML của tài liệu” cung cấp mục đích ngay cả khi liên kết được đọc riêng bằng trình đọc màn hình.

### 4.3. Biểu mẫu HTML có thể thay bộ lọc dùng JavaScript

Một website có thể có bộ lọc tức thời bằng JavaScript, nhưng người dùng không có script vẫn dùng biểu mẫu `GET` gửi tới máy chủ:

~~~html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Tìm bài học</label>
  <input id="tu-khoa" name="q" type="search">
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Mẫu này hoạt động **nếu máy chủ thực sự triển khai `/tim-kiem` và trả về kết quả HTML**. JavaScript có thể chặn thao tác để cập nhật kết quả ngay trên trang, nhưng nếu mã không chạy, biểu mẫu vẫn gửi một yêu cầu trình duyệt bình thường.

Không cần bọc biểu mẫu trong `noscript` nếu nó hữu ích trong **cả hai chế độ**. Đặt nó trong HTML thông thường và dùng script để cải thiện trải nghiệm: cách này giúp tránh duy trì hai bộ điều khiển giống nhau, dễ bị lệch tên trường hoặc hành vi.

### 4.4. Những thứ không tự được thay thế bởi noscript

- Một `button` chỉ có `onclick` không tự trở thành liên kết nếu không chạy JavaScript.
- Một vùng nội dung rỗng chờ `fetch` không tự có dữ liệu khi scripting tắt.
- Một `canvas` dùng để vẽ thông tin không tự biến thành bảng HTML chỉ vì bạn thêm một câu trong `noscript`.
- Một đường dẫn lỗi, biểu mẫu không có endpoint hoặc liên kết giả không được chữa khỏi bằng `noscript`.
- Một bộ lọc chỉ thay đổi màu sắc hoặc dấu hiệu trực quan không tự trở nên dễ tiếp cận nếu thiếu văn bản và trạng thái có ý nghĩa.

Hãy thiết kế **đường thao tác HTML thật** trước, sau đó cân nhắc nội dung `noscript` để giải thích những khả năng tăng cường không còn sẵn có.

## 5. Progressive enhancement: HTML trước, script sau

**Nâng cấp dần** có nghĩa nội dung và hành vi căn bản đã sẵn trong HTML; CSS cải thiện trình bày và JavaScript tăng cường khả năng tương tác. Nếu JavaScript không chạy, nền tảng vẫn dùng được.

### 5.1. Tránh trang chỉ có khung rỗng

~~~html
<!-- Mẫu phụ thuộc hoàn toàn vào script -->
<main id="app"></main>
<script src="/assets/app.js"></script>
~~~

Nếu script không được thực thi, người đọc chỉ có một vùng rỗng. Thêm:

~~~html
<noscript><p>Bạn cần bật JavaScript.</p></noscript>
~~~

giúp người đọc biết có vấn đề, nhưng chưa thể xem dữ liệu hay thao tác. Khi mục tiêu là cung cấp thông tin quan trọng, ưu tiên xuất bản **tiêu đề, đoạn văn, danh sách và liên kết** ngay trong HTML hoặc từ máy chủ thông qua server-side rendering.

### 5.2. Chỉ hiện điều khiển nâng cao khi đã gắn hành vi

~~~html
<ul id="lich">
  <li>Thứ Bảy: đọc sách.</li>
  <li>Chủ nhật: trao đổi sách.</li>
</ul>

<button id="nut-thu-gon" type="button" hidden>
  Chỉ hiện hoạt động thứ Bảy
</button>

<script>
  const nut = document.getElementById("nut-thu-gon");
  const cacMuc = document.querySelectorAll("#lich > li");

  nut.addEventListener("click", () => {
    cacMuc[1].hidden = true;
  });

  // Chỉ đưa nút ra giao diện khi listener đã gắn thành công.
  nut.hidden = false;
</script>
~~~

Ở ví dụ, danh sách đã có sẵn hai mục. `button` dùng thuộc tính `hidden` ở HTML đầu tiên, vì vậy khi scripting tắt hoặc đoạn script chưa thực hiện, nút không xuất hiện như một điều khiển vô dụng. Script được đặt sau phần tử cần truy cập và chỉ bỏ `hidden` sau khi đã gắn listener.

Mẫu chỉ minh họa **việc hiện một điều khiển**; sản phẩm thật còn cần khả năng khôi phục danh sách, hướng dẫn rõ trạng thái và hỗ trợ bàn phím. Một ví dụ hoàn chỉnh hơn sẽ được trình bày ở mục 8.

### 5.3. Nút và liên kết có vai trò khác nhau

- **Liên kết `<a href="...">`** phù hợp để đến một URL hoặc phần khác của tài liệu.
- **Nút `<button type="button">`** phù hợp khi người dùng thực hiện một hành động tại trang, ví dụ lọc, mở/đóng một vùng hoặc cập nhật trạng thái.
- Nếu thao tác chỉ có JavaScript, đừng thay bằng `<a href="#">` rồi để việc nhấp chuột không có đích khi script tắt.
- Nếu một thao tác có thể thực hiện bằng HTML tiêu chuẩn như `details/summary`, liên kết hoặc biểu mẫu, hãy cân nhắc dùng ngay phần tử gốc thay vì xây dựng widget tùy biến.

Ví dụ nội dung thu gọn bằng HTML không cần JavaScript:

~~~html
<details>
  <summary>Xem hướng dẫn tham gia</summary>
  <p>Đến sớm 15 phút và đăng ký trực tiếp tại quầy.</p>
</details>
~~~

`details` và `summary` cung cấp tương tác mở/đóng theo cơ chế của trình duyệt hỗ trợ. Không cần tạo phiên bản `noscript` riêng chỉ để người dùng xem hướng dẫn này.

## 6. Khi scripting bật nhưng script, mạng hoặc API bị lỗi

Đây là giới hạn quan trọng nhất của `noscript`. Trình duyệt có thể đang trong **chế độ scripting bật** nhưng chức năng JavaScript không khả dụng do lỗi cụ thể. Nội dung `noscript` lúc ấy **không phải** một bộ phát hiện lỗi tương ứng.

### 6.1. Script ngoài tải lỗi

~~~html
<h1>Thông báo thư viện</h1>
<p>Thư viện mở cửa từ 8 giờ đến 17 giờ.</p>
<a href="/lich">Xem lịch đầy đủ</a>

<script src="/assets/bo-loc.js" defer></script>

<noscript>
  <p>Bộ lọc nhanh không sẵn có khi scripting tắt.</p>
</noscript>
~~~

Nếu `/assets/bo-loc.js` trả 404 nhưng trình duyệt vẫn bật scripting, không nên kỳ vọng thông báo trong `noscript` được hiện. Tuy vậy, tiêu đề, giờ mở cửa và liên kết `/lich` **vẫn có trong HTML**; nếu URL đích thực sự hoạt động, người dùng có thể tiếp tục.

Điều này cho thấy **giữ nội dung quan trọng sẵn trong HTML** mạnh hơn việc chỉ trông chờ vào `noscript`.

### 6.2. Lỗi JavaScript khi thực thi

~~~html
<p>Địa chỉ: Phòng sinh hoạt cộng đồng.</p>
<button id="nut-bo-sung" type="button" hidden>
  Xem dữ liệu bổ sung
</button>

<script>
  const nut = document.getElementById("nut-bo-sung");

  try {
    // Chỉ giả lập bước chuẩn bị chức năng.
    if (!nut) throw new Error("Không tìm thấy nút.");

    nut.addEventListener("click", () => {
      alert("Đây là chức năng minh họa.");
    });

    nut.hidden = false;
  } catch (loi) {
    console.error("Không bật được chức năng bổ sung:", loi);
  }
</script>
~~~

Trong một ứng dụng thật, cần thay `alert` bằng tương tác hoặc thông báo phù hợp với mục đích của ứng dụng; ở đây chỉ minh họa thứ tự gắn hành vi trước khi hiện nút. Nếu script lỗi, thông tin địa chỉ vẫn còn. `noscript` không được kích hoạt chỉ vì một câu lệnh ném lỗi.

### 6.3. API thất bại: thông báo trạng thái khi scripting vẫn bật

Giả sử có máy chủ cung cấp `/api/hoat-dong`. Có thể viết:

~~~html
<h2>Hoạt động đã công bố</h2>
<ul>
  <li>Thứ Bảy: đọc sách.</li>
  <li>Chủ nhật: trao đổi sách.</li>
</ul>

<h2>Thông báo bổ sung</h2>
<p id="trang-thai-api" role="status">
  Thông báo bổ sung chưa được tải.
</p>
<ul id="noi-dung-api"></ul>
~~~

~~~js
async function taiThongBao() {
  const trangThai = document.getElementById("trang-thai-api");
  const danhSach = document.getElementById("noi-dung-api");

  trangThai.textContent = "Đang tải thông báo bổ sung…";

  try {
    const phanHoi = await fetch("/api/hoat-dong");

    if (!phanHoi.ok) {
      throw new Error("Phản hồi HTTP không thành công.");
    }

    const duLieu = await phanHoi.json();
    if (!Array.isArray(duLieu)) {
      throw new Error("Dữ liệu không phải danh sách.");
    }

    const fragment = document.createDocumentFragment();

    for (const item of duLieu) {
      if (typeof item !== "string") continue;
      const li = document.createElement("li");
      li.textContent = item;
      fragment.append(li);
    }

    danhSach.replaceChildren(fragment);
    trangThai.textContent =
      "Đã tải " + danhSach.children.length + " thông báo bổ sung.";
  } catch (loi) {
    trangThai.textContent =
      "Không tải được thông báo bổ sung. Lịch chính vẫn ở phía trên.";
    console.error(loi);
  }
}

// Chỉ gọi sau khi các phần tử HTML ở trên đã được phân tích.
~~~

Đây là mẫu có **endpoint giả định**; mã sẽ không lấy được dữ liệu nếu máy chủ không có `/api/hoat-dong`. Nó minh họa các nguyên tắc:

1. **Lịch chính có sẵn trong HTML**, không phụ thuộc API.
2. Cập nhật một vùng `role="status"` để người dùng biết tác vụ đang tải, hoàn tất hay thất bại.
3. Kiểm tra `response.ok`, vì `fetch` không tự ném lỗi chỉ vì phản hồi HTTP là 404 hoặc 500.
4. Dùng `textContent` cho chuỗi dữ liệu không tin cậy; không ghép dữ liệu tùy ý vào `innerHTML`.
5. Chỉ thay nội dung sau khi nhận kết quả phù hợp, tránh để trang trống khi gặp lỗi.
6. Không mong `noscript` hiển thị cho trường hợp lỗi API này.

### 6.4. CSS, ảnh và thư viện bên ngoài

`noscript` không phải cách sửa trang khi CSS không tải hoặc ảnh thiếu. Tên, địa chỉ, giá, hướng dẫn và điều khiển cơ bản cần có trong **HTML có ngữ nghĩa**. Ảnh thông tin cần `alt` phù hợp; biểu mẫu cần `label`; menu cần liên kết thật. Nếu thứ tự DOM đã hợp lý, trang vẫn dễ đọc khi CSS không hoạt động.

## 7. Khả năng tiếp cận, tìm kiếm và bảo mật

### 7.1. Nội dung trong noscript vẫn phải dễ đọc, có cấu trúc

Khi nội dung thay thế được kích hoạt, nó phải sử dụng HTML hợp lệ:

~~~html
<noscript>
  <section aria-labelledby="huong-dan-khong-js">
    <h2 id="huong-dan-khong-js">Cách sử dụng khi scripting tắt</h2>
    <p>Vui lòng chọn một mục có sẵn từ danh sách.</p>
    <ul>
      <li><a href="/huong-dan">Đọc hướng dẫn</a></li>
      <li><a href="/lien-he">Thông tin liên hệ</a></li>
    </ul>
  </section>
</noscript>
~~~

Các URL trong ví dụ chỉ có ích khi website thực sự cung cấp những trang đó. Sử dụng tiêu đề, danh sách và liên kết rõ ràng; không chèn một ảnh ghi “Bật JavaScript” làm phương án duy nhất.

### 7.2. Không đưa nội dung bí mật vào noscript

`noscript` không phải vùng chứa bảo mật. Mã nguồn tài liệu có thể được xem ngay cả khi nội dung này không được trình bày trong chế độ scripting bật. **Không** đặt mật khẩu, token, dữ liệu cá nhân cần bảo vệ hoặc nội dung chưa được phép công bố bên trong `noscript` với hy vọng chúng sẽ “bị ẩn”.

### 7.3. Không dựa vào noscript để cam kết SEO

Một số hệ thống lập chỉ mục có thể phân tích HTML, một số có thể chạy JavaScript và cách chúng xử lý `noscript` không giống nhau. Vì vậy:

- Không coi việc thêm `noscript` chứa nhiều từ khóa là một phương pháp bảo đảm trang được lập chỉ mục.
- Không đưa nội dung khác hẳn giữa bản hiển thị và bản dự phòng chỉ để tác động kết quả tìm kiếm.
- Nếu nội dung là cốt lõi, xuất bản nó trong HTML có cấu trúc và liên kết điều hướng rõ ràng.
- Đánh giá khả năng tìm kiếm và truy cập bằng các công cụ kiểm tra phù hợp với hệ thống triển khai, không chỉ bằng View Source.

### 7.4. Cẩn trọng với nội dung trùng lặp

Đôi khi người viết tạo cả danh sách chính bằng JavaScript và một danh sách giống hệt trong `noscript`. Cách này có thể dẫn đến hai nguồn dữ liệu phải đồng bộ. Nếu nội dung cốt lõi có thể render sẵn bằng HTML, hãy **dùng cùng danh sách ấy trong cả hai chế độ**; script chỉ lọc, sắp xếp hoặc bổ sung.

### 7.5. Cây DOM và View Source có thể khác

Trong tài liệu `text/html`, cách trình duyệt phân tích nội dung `noscript` phụ thuộc vào trạng thái scripting. Khi scripting bật, phần nội dung trong `noscript` thường được xử lý như văn bản trong bước phân tích thích hợp thay vì tạo ra các phần tử con hoạt động như khi scripting bị tắt. Vì vậy, kiểm tra bằng **Elements** trong một phiên bật JavaScript không nhất thiết cho thấy cây DOM giống phiên tắt JavaScript.

Một cách kiểm tra đáng tin cậy là **tắt JavaScript, tải lại trang rồi quan sát**. Việc tắt JavaScript sau khi trang đã được phân tích mà không tải lại không làm trình duyệt tự phân tích lại cấu trúc `noscript` đã đi qua.

## 8. Ví dụ HTML hoàn chỉnh: danh sách hoạt động luôn sử dụng được

Trang này minh họa một danh sách lịch hoạt động. Nội dung **đã có sẵn trong HTML**: tiêu đề, các mục lịch, hướng dẫn và liên kết đi đến đúng phần trong trang. Nếu JavaScript hoạt động, hai nút lọc nhanh được hiện sau khi gắn xử lý sự kiện. Nếu scripting bị tắt, danh sách vẫn đủ ba mục; nội dung `noscript` giải thích rằng bộ lọc nhanh không khả dụng.

Ví dụ **không cần mạng, API, ảnh hoặc thư viện ngoài**. Lưu thành `index.html` với bộ mã UTF-8 và mở bằng trình duyệt.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Ví dụ dùng noscript và nâng cấp dần cho danh sách hoạt động."
    >
    <title>Lịch hoạt động - Thực hành noscript</title>
    <style>
      body {
        max-width: 52rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }

      .bo-loc {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin-block: 1rem;
      }

      button {
        font: inherit;
        padding: 0.5rem 0.75rem;
      }

      li {
        margin-block: 0.4rem;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung">Đến nội dung chính</a>

    <header>
      <p><strong>Thư viện cộng đồng</strong></p>
      <nav aria-label="Điều hướng trang">
        <ul>
          <li><a href="#lich">Xem lịch hoạt động</a></li>
          <li><a href="#tham-gia">Cách tham gia</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung">
      <h1>Lịch hoạt động trong tuần</h1>
      <p>
        Tất cả hoạt động đều miễn phí.
        Bạn không cần JavaScript để đọc lịch hoặc hướng dẫn.
      </p>

      <section aria-labelledby="tieu-de-lich">
        <h2 id="tieu-de-lich">Các hoạt động</h2>

        <div class="bo-loc">
          <button id="loc-thu-bay" type="button" hidden>
            Chỉ xem thứ Bảy
          </button>
          <button id="hien-tat-ca" type="button" hidden>
            Hiện tất cả
          </button>
        </div>

        <noscript>
          <p>
            Bộ lọc nhanh không khả dụng khi scripting tắt.
            Danh sách bên dưới vẫn hiển thị đầy đủ.
          </p>
        </noscript>

        <ul id="lich">
          <li data-ngay="thu-bay">Thứ Bảy, 9 giờ: Đọc sách cùng nhau.</li>
          <li data-ngay="thu-bay">Thứ Bảy, 14 giờ: Thảo luận nhóm.</li>
          <li data-ngay="chu-nhat">Chủ nhật, 9 giờ: Trao đổi sách.</li>
        </ul>

        <p id="trang-thai" role="status">Có 3 hoạt động trong tuần.</p>
      </section>

      <section id="tham-gia" aria-labelledby="tieu-de-tham-gia">
        <h2 id="tieu-de-tham-gia">Cách tham gia</h2>
        <ol>
          <li>Đến thư viện trước giờ bắt đầu 15 phút.</li>
          <li>Đăng ký tại quầy hướng dẫn.</li>
          <li>Tham gia buổi sinh hoạt đã chọn.</li>
        </ol>
        <p><a href="#lich">Quay lại danh sách hoạt động</a></p>
      </section>
    </main>

    <footer>
      <p>Dữ liệu minh họa phục vụ bài học về HTML.</p>
    </footer>

    <script>
      const cacMuc = Array.from(document.querySelectorAll("#lich > li"));
      const nutThuBay = document.getElementById("loc-thu-bay");
      const nutTatCa = document.getElementById("hien-tat-ca");
      const trangThai = document.getElementById("trang-thai");

      function hienTheoNgay(ngay) {
        let soMucHien = 0;

        for (const muc of cacMuc) {
          const hien = ngay === "tat-ca" || muc.dataset.ngay === ngay;
          muc.hidden = !hien;

          if (hien) soMucHien += 1;
        }

        trangThai.textContent =
          "Đang hiển thị " + soMucHien +
          " trên " + cacMuc.length + " hoạt động.";
      }

      // Đăng ký hành vi trước khi đưa các nút ra giao diện.
      nutThuBay.addEventListener("click", () => hienTheoNgay("thu-bay"));
      nutTatCa.addEventListener("click", () => hienTheoNgay("tat-ca"));

      nutThuBay.hidden = false;
      nutTatCa.hidden = false;
    </script>
  </body>
</html>
~~~

### 8.1. Kết quả theo từng chế độ

| Điều kiện thử | Nội dung nhìn thấy và dùng được |
| --- | --- |
| **Scripting bật, script chạy thành công:** | Ba hoạt động ban đầu, hai nút lọc và hướng dẫn; `noscript` không trình bày. Bấm “Chỉ xem thứ Bảy” còn hai mục và thông báo trạng thái cập nhật. |
| **Scripting bị tắt rồi tải lại:** | Ba hoạt động, hướng dẫn tham gia, liên kết điều hướng và câu giải thích trong `noscript`; hai nút vẫn ẩn. |
| **Scripting bật nhưng script gặp lỗi trước khi gắn listener:** | Lịch gốc và hướng dẫn vẫn có mặt. Nếu chưa đến bước hiện nút, hai nút vẫn ẩn. `noscript` không phải bộ phát hiện lỗi. |
| **CSS không tải:** | Các phần tử HTML vẫn có cấu trúc; liên kết, danh sách, nút đã bật và phần chữ không phụ thuộc vào bố cục CSS. |
| **Mất mạng khi mở tệp local:** | Ví dụ không phụ thuộc tài nguyên bên ngoài; nội dung chính vẫn có sẵn. |

### 8.2. Vì sao ví dụ này có khả năng hoạt động khi lỗi?

- **Thông tin có trước:** ba mục lịch, cách tham gia và các đích liên kết đều có trong HTML, không cần chờ script tạo.
- **Điều khiển chỉ hiện sau khi sẵn sàng:** nút lọc dùng `hidden` từ đầu, rồi script gắn listener và bỏ `hidden`. Khi scripting tắt, không có nút vô tác dụng.
- **Thông báo trạng thái bằng chữ:** `p#trang-thai` ghi rõ số mục, hữu ích khi CSS hoặc các hiệu ứng thị giác không có.
- **Cấu trúc đúng ngữ nghĩa:** `nav`, `main`, `section`, `ul`/`li`, `ol`/`li` và `button` thể hiện đúng chức năng.
- **Liên kết có đích thật:** `#lich`, `#tham-gia` và `#noi-dung` đều có phần tử `id` tương ứng.
- **Không nhầm điều kiện:** `noscript` chỉ giải thích trường hợp scripting tắt; độ bền khi file JS lỗi đến từ HTML có sẵn và các nút được ẩn trước.

### 8.3. Kiểm thử thủ công

1. Mở `index.html`, xác nhận có ba hoạt động và hai nút.
2. Nhấn Tab đến “Chỉ xem thứ Bảy”, nhấn Enter hoặc Space. Lịch còn hai mục và vùng trạng thái nêu “2 trên 3”.
3. Nhấn “Hiện tất cả”. Cả ba mục xuất hiện; thứ tự DOM không thay đổi.
4. Mở **View Source**, quan sát ba `li` và hai nút có `hidden` trong mã nguồn. Trong **Elements** khi script đã chạy, các nút không còn trạng thái `hidden`.
5. **Vô hiệu hóa JavaScript rồi tải lại trang**. Kiểm tra đoạn trong `noscript` được trình bày, ba mục lịch vẫn còn và hai nút không hiện.
6. Mở lại JavaScript và tải lại. Kiểm tra phần `noscript` không còn được trình bày.
7. Thử ngăn script chạy trong khi trình duyệt vẫn ở chế độ scripting bật, chẳng hạn mô phỏng lỗi file JS trong một phiên bản có script ngoài. Kiểm tra nội dung `noscript` **không nên được coi là thông báo lỗi script**, còn lịch HTML vẫn đọc được.
8. Tắt CSS hoặc dùng chế độ mô phỏng mạng chậm; xác nhận nội dung và các thao tác thiết yếu còn dùng được.

## 9. Các lỗi thường gặp

| Lỗi | Vì sao là vấn đề? | Cách sửa |
| --- | --- | --- |
| Chỉ có `<main id="app"></main>`, mọi nội dung do JS tạo rồi thêm một `noscript` cảnh báo. | Trang vẫn không cung cấp thông tin hay tác vụ thay thế. | Xuất nội dung cốt lõi bằng HTML/SSR và có đường sử dụng không cần script. |
| Kỳ vọng `noscript` sẽ hiện khi `app.js` trả 404. | File JS hỏng không đồng nghĩa trình duyệt đã tắt scripting. | Giữ HTML nền tảng; gắn hành vi trước khi hiện điều khiển tăng cường. |
| Dùng `noscript` như `catch` cho lỗi `fetch`. | Lỗi API có thể xảy ra khi scripting vẫn bật. | Dùng xử lý lỗi trong JS, thông báo trạng thái và nội dung HTML dự phòng. |
| Chỉ hiển thị “Hãy bật JavaScript”. | Không giúp người dùng tiếp tục nếu không thể hoặc không muốn bật. | Giải thích tính năng bị ảnh hưởng và cung cấp liên kết/biểu mẫu thật khi có thể. |
| Đặt `<p>` hoặc `<a>` trong `noscript` ở `head`. | Không tuân thủ mô hình nội dung đặc biệt của `head`. | Đưa văn bản và liên kết vào `body`. |
| Lồng nhiều `noscript` như thể có nhiều mức lỗi. | Không đúng cách biểu diễn điều kiện và gây cấu trúc khó hiểu. | Dùng một khối có nội dung thay thế phù hợp; xử lý lỗi chạy bằng JS riêng. |
| Đặt thông tin chính chỉ trong `noscript`. | Người dùng khi scripting bật không thấy thông tin ấy. | Nội dung chính phải ở HTML bình thường cho cả hai chế độ. |
| Đặt tên nguồn, token hoặc dữ liệu nhạy cảm trong `noscript` để “ẩn”. | Mã nguồn có thể được xem. | Không gửi bí mật cần bảo vệ tới trình duyệt. |
| Tạo `<a href="#">` làm nút giả. | Khi không có script, liên kết không dẫn tới chức năng mong muốn. | Dùng `button` cho hành động; dùng `a href` tới URL thật khi điều hướng. |
| Hiện nút lọc trước khi gắn handler. | Người dùng có thể bấm điều khiển vô tác dụng nếu script tải chậm/lỗi. | Ẩn ban đầu rồi chỉ hiện sau khi đã gắn xử lý thành công. |
| Dùng ảnh hoặc màu làm phương án duy nhất để thông báo trạng thái. | Khi hình ảnh/CSS mất, người dùng không hiểu kết quả. | Cung cấp văn bản trạng thái và HTML có ngữ nghĩa. |
| Nghĩ bật/tắt JavaScript trong DevTools là đủ mà không tải lại. | `noscript` được phân tích theo chế độ tại thời điểm tải/parsing. | Thay đổi thiết lập và **reload**, sau đó mới so sánh. |
| Tạo nội dung khác hẳn trong `noscript` để thu hút công cụ tìm kiếm. | Không bảo đảm cách lập chỉ mục và gây thiếu nhất quán. | Giữ thông tin cốt lõi minh bạch, đồng nhất trong HTML. |

## 10. Bài tập thực hành

### Bài A — Phân loại trường hợp noscript có tác dụng

Đánh dấu từng tình huống là **scripting bị tắt**, **lỗi khi scripting vẫn bật** hoặc **lỗi tài nguyên khác**. Nêu `noscript` có phải cơ chế dự phòng được kích hoạt theo trường hợp đó hay không.

1. Người dùng tắt JavaScript trong trình duyệt rồi tải lại trang.
2. Trình duyệt bật JavaScript nhưng yêu cầu `app.js` trả 404.
3. Trang bật JavaScript, `fetch` đến API trả HTTP 500.
4. Trình duyệt bật JavaScript, CSS không tải nên layout mất kiểu dáng.
5. Một script được tải nhưng khi chạy gọi `null.textContent` nên ném `TypeError`.
6. Người dùng không bật scripting, nhưng vẫn có thể mở một liên kết `<a href="/bai-hoc">` tới trang HTML tĩnh.
7. Ảnh trang chủ trả lỗi 404 dù mã JavaScript đang chạy.

### Bài B — Chọn vị trí đặt noscript

Hãy xem mã:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Tra cứu hoạt động</title>
    <noscript>
      <p>Vui lòng đọc <a href="/danh-sach">danh sách hoạt động</a>.</p>
    </noscript>
  </head>
  <body>
    <h1>Tra cứu hoạt động</h1>
  </body>
</html>
~~~

Yêu cầu:

1. Chỉ ra phần đặt sai vị trí và lý do.
2. Sửa để hướng dẫn có thể hiển thị đúng khi scripting tắt.
3. Đặt thêm một `link` hoặc `style` hợp lệ trong `head` nếu muốn, nhưng phân biệt rõ đó là hỗ trợ kiểu dáng, không phải nội dung chính.
4. Giải thích vì sao liên kết `/danh-sach` phải dẫn đến một trang có nội dung thật.

### Bài C — Sửa giao diện phụ thuộc JavaScript

Mã ban đầu:

~~~html
<main>
  <h1>Lịch sinh hoạt</h1>
  <div id="lich"></div>
  <button onclick="taiLich()">Tải lịch</button>
  <noscript><p>Bật JavaScript để xem lịch.</p></noscript>
</main>
~~~

Dữ kiện cần hiển thị là:

- Thứ Bảy, 9 giờ: Đọc sách cùng nhau.
- Chủ nhật, 9 giờ: Trao đổi sách.
- Đăng ký trực tiếp tại quầy hướng dẫn.

Hãy viết lại sao cho **thông tin trên luôn có trong HTML**, dùng danh sách `ul/li` và một liên kết nội bộ đến phần “Cách tham gia”. Nếu còn cần nút **Lọc nhanh**, đặt nút ở trạng thái `hidden` cho đến khi script gắn xử lý. Nội dung trong `noscript` chỉ nên giải thích tính năng phụ bị mất.

### Bài D — Thử nghiệm trình duyệt

Lấy trang hoàn chỉnh ở mục 8:

1. Trong chế độ bình thường, bấm “Chỉ xem thứ Bảy” và kiểm tra số mục cùng trạng thái.
2. Tắt JavaScript, tải lại, xác định **ba** hoạt động còn hiện hay không.
3. Kiểm tra `noscript` được hiển thị vào lúc nào và hai nút lọc có xuất hiện khi scripting tắt hay không.
4. Bật JavaScript và tải lại, dùng Elements so sánh thuộc tính `hidden` của hai nút với View Source.
5. Giải thích vì sao nếu đoạn script gặp lỗi trước khi gắn listener, danh sách gốc vẫn còn mà `noscript` không nhất thiết hiện.
6. Tắt CSS và kiểm tra thứ tự đọc, liên kết nội bộ, thông tin tham gia.
7. Đề xuất cách bổ sung một biểu mẫu HTML gửi lên server để người dùng tra cứu nếu bộ lọc nhanh thực sự là tính năng bắt buộc.

### Bài E — Chọn đường dự phòng cho ứng dụng thực

Một cổng thông tin có ba chức năng:

- **Thông tin bắt buộc:** giờ mở cửa và địa chỉ.
- **Tính năng tăng cường:** lọc tin tức tức thời.
- **Tính năng phụ thuộc backend:** xem dữ liệu thống kê mới nhất, có thể bị timeout.

Hãy quyết định:

1. Nội dung nào phải có trong HTML đầu tiên?
2. Khi scripting tắt, `noscript` nên giải thích điều gì?
3. Khi scripting bật nhưng API lỗi, nơi nào phải hiển thị thông báo và tại sao `noscript` không đủ?
4. Điều khiển nào là liên kết, điều khiển nào là nút, và khi nào cần biểu mẫu?
5. Làm sao tránh tạo hai nguồn dữ liệu phải cập nhật riêng giữa giao diện có script và không có script?

### Gợi ý tự đối chiếu

**Bài A:** (1) scripting tắt, `noscript` có thể hiển thị; (2) lỗi tải script khi scripting vẫn bật, không dựa vào `noscript`; (3) lỗi API khi scripting vẫn bật, xử lý bằng JS và nội dung nền tảng; (4) lỗi CSS, không phải điều kiện kích hoạt `noscript`; (5) ngoại lệ JavaScript, không phải cơ chế `noscript`; (6) scripting tắt nhưng liên kết HTML vẫn có thể hoạt động nếu đích thật tồn tại; (7) lỗi ảnh, dùng `alt` và nội dung HTML thay thế.

**Bài B — Sửa vị trí:** Đưa khối nội dung có `p` và `a` xuống `body`:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Tra cứu hoạt động</title>
  </head>
  <body>
    <main>
      <h1>Tra cứu hoạt động</h1>
      <noscript>
        <p>
          Bộ lọc nhanh không khả dụng.
          Bạn có thể <a href="/danh-sach">đọc danh sách hoạt động</a>.
        </p>
      </noscript>
    </main>
  </body>
</html>
~~~

`/danh-sach` trong bài thực hành là một tuyến **giả định**; triển khai nó bằng trang HTML thực nếu sử dụng trên website.

**Bài C — Mẫu lời giải:**

~~~html
<main>
  <h1>Lịch sinh hoạt</h1>
  <ul id="lich">
    <li>Thứ Bảy, 9 giờ: Đọc sách cùng nhau.</li>
    <li>Chủ nhật, 9 giờ: Trao đổi sách.</li>
  </ul>

  <button id="loc-nhanh" type="button" hidden>Lọc nhanh</button>

  <noscript>
    <p>Bộ lọc nhanh không khả dụng; lịch đầy đủ đã hiển thị ở trên.</p>
  </noscript>

  <section id="tham-gia">
    <h2>Cách tham gia</h2>
    <p>Đăng ký trực tiếp tại quầy hướng dẫn.</p>
  </section>

  <p><a href="#tham-gia">Xem cách tham gia</a></p>
</main>
~~~

Đáp án để nút ẩn; chỉ được hiện nút sau khi có mã xử lý thực sự được gắn. Dữ liệu thiết yếu vẫn có đủ khi script không hoạt động.

**Bài D:** Khi scripting bật và script chạy, ban đầu có ba mục, lọc thứ Bảy còn hai, trở về “Hiện tất cả” có ba. Khi scripting tắt và tải lại, ba mục và hướng dẫn vẫn có sẵn; `noscript` hiện và hai nút ở trạng thái ẩn. Nếu script lỗi trong chế độ bật, lịch nền tảng vẫn còn nhưng `noscript` không phải bộ nhận biết lỗi; muốn có tra cứu không cần script, thiết kế biểu mẫu `GET` với `action` được máy chủ hỗ trợ.

**Bài E:** Giờ mở cửa, địa chỉ và tin cơ bản nằm sẵn trong HTML phản hồi. Lọc tức thời là tính năng tăng cường; `noscript` có thể hướng dẫn dùng danh sách hoặc biểu mẫu `GET` nếu có endpoint thật. Khi API timeout trong chế độ scripting bật, cập nhật một thông báo trạng thái bằng chữ, ví dụ vùng `role="status"`, mà không xóa thông tin cốt lõi. Liên kết dùng cho điều hướng tới URL, nút dùng để lọc nội dung trên trang; biểu mẫu dùng khi nhập và gửi tiêu chí. Nên giữ **một nguồn dữ liệu chuẩn** để server render nội dung nền tảng và script chỉ cập nhật nó.

## 11. Danh sách tự kiểm tra trước khi hoàn thành

- [ ] Tôi biết `noscript` phản ứng với **scripting bị tắt**, không phải mọi lỗi file JS hoặc API.
- [ ] Nội dung cốt lõi có trong HTML bình thường, không bị giấu riêng trong `noscript`.
- [ ] Các đoạn văn, liên kết và biểu mẫu thay thế được đặt đúng trong `body`.
- [ ] Nếu dùng `noscript` trong `head`, tôi chỉ đưa nội dung được phép như `link`, `style` hoặc `meta`.
- [ ] Nội dung dự phòng nói rõ chức năng nào bị thiếu và đường tiếp tục nào có thật.
- [ ] Liên kết `href` có URL hoặc `id` đích hợp lệ; biểu mẫu có endpoint được triển khai.
- [ ] Điều khiển phụ thuộc script không hiện như một nút vô dụng khi chưa gắn hành vi.
- [ ] Lỗi tải script, ngoại lệ và lỗi API có chiến lược xử lý khác, không trông chờ `noscript`.
- [ ] Văn bản trạng thái, nhãn điều khiển và thứ tự DOM có nghĩa với người dùng bàn phím và công nghệ hỗ trợ.
- [ ] Tôi không đặt thông tin nhạy cảm trong `noscript` và không dựa vào nó để bảo đảm lập chỉ mục.
- [ ] Tôi đã **tắt scripting rồi tải lại trang**, so sánh với chế độ bật và thử tình huống JS/CSS/tài nguyên thất bại.

**Ghi nhớ:** `noscript` là một công cụ HTML cho tình huống **scripting không hoạt động theo chế độ của môi trường**, chứ không phải cơ chế tự cứu mọi lỗi JavaScript. Một website bền vững cần **HTML có ngữ nghĩa và chức năng thiết yếu ngay từ đầu**, sau đó dùng CSS để trình bày, JavaScript để nâng cấp và xử lý lỗi động bằng thông báo, liên kết hoặc biểu mẫu thích hợp.
