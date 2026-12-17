# So sánh `<menu>` và `<ul>` khi nhóm các nút lệnh, phân biệt với thanh công cụ điều hướng bằng phím mũi tên

**Chương:** Danh sách  
**Học phần:** WEB_HTML

Một trình soạn thảo có ba thao tác: **Xem trước**, **Lưu bản nháp** và **Xuất HTML**. Nếu ba nút được đặt cạnh nhau, liệu nên nhóm bằng `<ul>`, `<menu>` hay một vùng `role="toolbar"`? Liệu chỉ cần đổi `<ul>` thành `<menu>` là người dùng có thể chuyển giữa các nút bằng phím mũi tên?

Đây là ba quyết định liên quan nhưng khác nhau:

1. **Danh sách ngữ nghĩa:** `<ul>` là danh sách không có thứ tự; `<menu>` cũng tổ chức các mục dạng danh sách, với mục đích biểu diễn một tập hợp lệnh hoặc thao tác.
2. **Điều khiển tương tác:** `<button>` mới là phần tử thực thi lệnh bằng chuột, bàn phím hoặc cảm ứng. Thẻ bao ngoài không tự viết hành vi cho nút.
3. **Mô hình bàn phím của toolbar:** `role="toolbar"` mô tả một nhóm điều khiển có mô hình tương tác riêng. Nếu muốn phím mũi tên di chuyển focus giữa các nút và chỉ có một điểm dừng Tab trong nhóm, ứng dụng phải **triển khai JavaScript và quản lý focus**.

Trong WEB_HTML, mục tiêu là xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, có cấu trúc rõ ràng và tiếp tục hữu ích khi trình duyệt tải tài nguyên chậm hoặc xảy ra lỗi. Vì vậy, bài học không chỉ xét **tên thẻ**, mà còn xem DOM, hành vi bàn phím, công nghệ hỗ trợ và khả năng thao tác khi JavaScript không sẵn sàng.

Sau bài này, bạn có thể:

- Nhận biết khi nào `<menu>` là lựa chọn diễn đạt các **nút lệnh**, và khi nào `<ul>` hợp lý hơn.
- Giải thích vì sao `<menu>` **không** tự tạo menu bật lên, không tự gán phím mũi tên và không đồng nghĩa với ARIA `role="menu"`.
- Tổ chức danh sách nút bằng `<li>` và `<button>` đúng cấu trúc.
- Phân biệt nhóm nút thông thường với **toolbar** có `role="toolbar"`, tên truy cập và quy tắc focus.
- Viết cơ chế **roving `tabindex`** cho toolbar ngang, hỗ trợ `ArrowLeft`, `ArrowRight`, `Home`, `End`, `Tab`, `Enter` và `Space`.
- Giữ một đường sử dụng hợp lệ khi JavaScript chưa tải hoặc bị lỗi, rồi kiểm tra hành vi trong DOM và bằng bàn phím.

## 1. `<ul>` và `<menu>` có điểm chung nào?

`<ul>` là viết tắt của *unordered list* — một danh sách mà **thứ tự trình bày không mang ý nghĩa thứ bậc hoặc trình tự bắt buộc**. Mỗi mục thường được biểu diễn bằng `<li>`.

```html
<ul>
  <li>Xem trước</li>
  <li>Lưu bản nháp</li>
  <li>Xuất HTML</li>
</ul>
```

Ở đây chỉ có **ba dòng văn bản**. Người dùng chưa thể kích hoạt một hành động, vì chưa có điều khiển.

Đổi nội dung mỗi `<li>` thành một `<button>`:

```html
<ul>
  <li><button type="button">Xem trước</button></li>
  <li><button type="button">Lưu bản nháp</button></li>
  <li><button type="button">Xuất HTML</button></li>
</ul>
```

Bây giờ các phần tử con là **nút HTML gốc**: mỗi nút có thể nhận focus bằng phím `Tab`, và mặc định hỗ trợ kích hoạt bằng `Enter` hoặc `Space`. Tuy nhiên, chức năng thực sự của các nút vẫn phải được triển khai: `type="button"` không tự tạo logic xem trước, lưu hoặc xuất tệp.

`<menu>` cũng có các mục `<li>` và có thể chứa những điều khiển tương tự:

```html
<menu>
  <li><button type="button">Xem trước</button></li>
  <li><button type="button">Lưu bản nháp</button></li>
  <li><button type="button">Xuất HTML</button></li>
</menu>
```

Trong HTML hiện đại, `<menu>` được mô tả như một **lựa chọn mang ý nghĩa riêng cho danh sách các lệnh hoặc thao tác**. Về hành vi mặc định phổ biến của trình duyệt và ngữ nghĩa tiếp cận cơ bản, nó gần với `<ul>`: nội dung vẫn là các mục danh sách. Bản thân `<menu>` **không** tạo một menu tương tác đặc biệt.

### 1.1. Cấu trúc phần tử con

Với những ví dụ thông thường, nội dung trực tiếp của `<ul>` và `<menu>` là các `<li>`; phần tử hỗ trợ script được phép ở một số vị trí theo mô hình nội dung HTML. Đặt nút **bên trong** `<li>`:

```html
<!-- Đúng: mỗi lệnh là một mục danh sách -->
<menu>
  <li><button type="button">Tạo mới</button></li>
  <li><button type="button">Sao chép</button></li>
</menu>
```

Không viết nút trực tiếp như mục danh sách:

```html
<!-- Không đúng mô hình nội dung trực tiếp của menu -->
<menu>
  <button type="button">Tạo mới</button>
  <button type="button">Sao chép</button>
</menu>
```

Điều tương tự áp dụng khi dùng `<ul>`. Trình duyệt đôi khi vẫn hiển thị mã viết sai, nhưng việc hiển thị không xác nhận cấu trúc HTML hợp lệ.

### 1.2. Hai cách viết cho cùng nhóm lệnh

| Tiêu chí | `<ul>` | `<menu>` |
| --- | --- | --- |
| Mục đích chính | Danh sách không có thứ tự nói chung | Danh sách các lệnh/thao tác, với cách diễn đạt chuyên biệt hơn |
| Phần tử mục | `<li>` | `<li>` |
| Có thể chứa `<button>` trong từng `<li>`? | Có | Có |
| Trình duyệt tự kích hoạt lệnh? | Không | Không |
| Mặc định chuyển focus bằng mũi tên trái/phải? | Không | Không |
| Tự có vai trò ARIA `menu` hoặc `toolbar`? | Không | Không |
| Tự tạo menu xổ xuống hay menu ngữ cảnh? | Không | Không |
| Có thể được dùng làm nhóm nút trong một toolbar? | Có, nếu bố cục và cấu trúc phù hợp | Có, nếu bố cục và cấu trúc phù hợp |

Với một nhóm nút lệnh, `<menu>` có thể diễn đạt ý định rõ hơn cho người đọc mã. Nếu dự án vốn dùng `<ul>` cho các nhóm điều khiển và có quy ước nhất quán, `<ul>` vẫn là HTML hợp lệ và có thể tiếp cận tốt khi các nút được thiết kế đúng. Không cần thay đổi thẻ chỉ để mong có thêm hành vi bàn phím mà trình duyệt không cung cấp.

## 2. Khi nào chọn `<ul>`, khi nào chọn `<menu>`?

Chọn theo **vai trò của nội dung**, rồi mới quyết định cách trình bày.

### 2.1. Danh sách thông tin: chọn `<ul>`

```html
<section aria-labelledby="yeu-cau">
  <h2 id="yeu-cau">Điều kiện trước khi xuất bản</h2>
  <ul>
    <li>Có tiêu đề mô tả đúng nội dung.</li>
    <li>Mỗi hình quan trọng có văn bản thay thế.</li>
    <li>Liên kết có tên dễ hiểu.</li>
  </ul>
</section>
```

Ba mục là **thông tin để đọc**, không phải ba lệnh người dùng có thể kích hoạt. `<ul>` phù hợp.

### 2.2. Các thao tác cùng nhóm: có thể chọn `<menu>`

```html
<section aria-labelledby="thao-tac">
  <h2 id="thao-tac">Thao tác với tài liệu</h2>

  <menu>
    <li><button type="button">Xem trước</button></li>
    <li><button type="button">Lưu bản nháp</button></li>
    <li><button type="button">Xuất HTML</button></li>
  </menu>
</section>
```

Ba mục là **lệnh**. `<menu>` thể hiện chủ đích nhóm thao tác; các nút `<button>` mới là điều khiển. Nếu ứng dụng chưa gắn xử lý, nút sẽ chưa thực hiện hành động.

### 2.3. Danh sách liên kết điều hướng: chọn `<nav>` với danh sách phù hợp

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/bai-hoc">Bài học</a></li>
    <li><a href="/thuc-hanh">Thực hành</a></li>
    <li><a href="/tai-lieu">Tài liệu</a></li>
  </ul>
</nav>
```

Ở đây mục tiêu là **chuyển trang hoặc đi đến vị trí khác**. Dùng `<a href="...">` cho liên kết, không thay bằng nút chỉ vì muốn các mục trông giống thanh công cụ.

`<nav>` tạo một vùng điều hướng; `aria-label` giúp phân biệt vùng này nếu trang có nhiều khu vực điều hướng. Thông thường người dùng dùng **Tab** để đi qua các liên kết. Không nên áp dụng mô hình phím mũi tên của ARIA menu/toolbar cho điều hướng website thông thường khi không có yêu cầu tương tác tương ứng.

### 2.4. Thứ tự là dữ liệu quan trọng: cân nhắc `<ol>`

Nếu đang mô tả **các bước phải làm theo thứ tự** — “1. Viết, 2. Kiểm tra, 3. Xuất bản” — hãy cân nhắc `<ol>` thay vì chọn giữa `<menu>` và `<ul>`. Đây là vấn đề ý nghĩa danh sách, không phải bố cục hiển thị.

## 3. `<menu>` không phải ARIA `role="menu"` hoặc menu ngữ cảnh

Ba khái niệm có tên giống nhau nhưng phục vụ ba mục tiêu khác nhau:

| Khái niệm | Công dụng | Hành vi bàn phím |
| --- | --- | --- |
| HTML `<menu>` | Nhóm các mục danh sách mang ý nghĩa lệnh/thao tác | Không tự sinh điều hướng mũi tên |
| ARIA `role="menu"` | Một dạng **widget menu ứng dụng** với phần tử menuitem và quy tắc tương tác được định nghĩa | Tác giả phải triển khai mô hình phím của menu |
| ARIA `role="toolbar"` | Nhóm nhiều điều khiển liên quan, thường có một điểm dừng Tab và điều hướng bằng mũi tên | Tác giả phải triển khai quản lý focus/phím của toolbar |

**Không dùng `role="menu"` chỉ vì bạn sử dụng thẻ `<menu>`.** Một menu ứng dụng ARIA thường có các mục `menuitem`, `menuitemcheckbox` hoặc `menuitemradio`, xử lý mở/đóng, di chuyển giữa mục, và những quy tắc khác tùy kiểu menu. Một nhóm nút hiển thị liên tục trên trang thường không cần mô hình đó.

Ví dụ dễ nhầm:

```html
<!-- Không tự động tạo trải nghiệm menu ứng dụng đúng chuẩn -->
<menu role="menu">
  <li><button type="button">Lưu</button></li>
  <li><button type="button">Xuất</button></li>
</menu>
```

Chỉ thêm `role="menu"` không làm phím mũi tên hoạt động, không tự chuyển các nút thành các menuitem hợp lệ và có thể khiến cây tiếp cận không phù hợp với hành vi thực tế. Với nhóm nút đơn giản, để `<menu>`/`<ul>` giữ ngữ nghĩa danh sách và dùng `<button>` là đủ.

Các mẫu HTML cũ dựa vào thuộc tính như `type="context"` của `<menu>` hoặc phần tử `<menuitem>` không nên được dùng để giả định trình duyệt hiện đại sẽ tự cung cấp menu ngữ cảnh. Hãy xem đây là những cơ chế lịch sử không phù hợp để triển khai mới; nếu cần menu bật lên, phải lựa chọn một mẫu giao diện và cách hỗ trợ trình duyệt phù hợp riêng.

## 4. Điều gì làm một nhóm nút trở thành toolbar?

Một **toolbar** gom các điều khiển liên quan, chẳng hạn “Căn trái”, “Căn giữa”, “Căn phải” của trình soạn thảo. `role="toolbar"` giúp công nghệ hỗ trợ nhận biết vùng đó là một thanh công cụ.

```html
<div role="toolbar" aria-label="Căn lề văn bản">
  <button type="button">Căn trái</button>
  <button type="button">Căn giữa</button>
  <button type="button">Căn phải</button>
</div>
```

Đoạn mã trên **mới đặt vai trò ngữ nghĩa**, chưa tạo mô hình điều hướng bằng phím mũi tên. Với các nút HTML mặc định, `Tab` vẫn đi qua từng nút. Nếu giao diện quảng bá mình là toolbar với quy ước bàn phím đặc thù, cần hiện thực quy ước đó đầy đủ.

### 4.1. Mô hình bàn phím thường dùng cho toolbar ngang

Trong một toolbar ngang chuẩn mực:

- **`Tab`**: vào toolbar tại nút hiện đang tham gia thứ tự Tab; nhấn `Tab` tiếp để ra khỏi toolbar đến điều khiển tiếp theo. **`Shift+Tab`** đi ngược lại.
- **`ArrowRight`**: chuyển focus đến điều khiển tiếp theo trong nhóm.
- **`ArrowLeft`**: chuyển focus đến điều khiển trước.
- **`Home`**: có thể chuyển đến nút đầu nhóm.
- **`End`**: có thể chuyển đến nút cuối nhóm.
- **`Enter` hoặc `Space`**: kích hoạt nút đang nhận focus, theo hành vi gốc của `<button>`.

Với toolbar dọc, thường dùng **`ArrowUp`** và **`ArrowDown`** theo hướng sắp xếp điều khiển, và khai báo `aria-orientation="vertical"` khi thích hợp. Trong một toolbar ngang, không nhất thiết phải chiếm các phím lên/xuống vì các nút con có thể là điều khiển phức tạp cần chúng.

Một số toolbar có thể hỗ trợ vòng từ cuối về đầu; đây là **lựa chọn thiết kế của mẫu điều hướng** và phải nhất quán. Ví dụ trong bài sử dụng quy tắc vòng để người dùng không bị kẹt ở hai đầu.

### 4.2. Vì sao không để tất cả nút trong thứ tự Tab?

Nếu toolbar chứa rất nhiều nút, người dùng bàn phím phải nhấn `Tab` qua từng nút mới đến vùng soạn thảo. Mô hình toolbar thường dành **một điểm dừng Tab** cho cả nhóm, rồi dùng phím mũi tên để di chuyển bên trong. Điều này gọi là **roving `tabindex`**.

Giả sử có ba nút:

```text
Trước khi dùng mũi tên:
[Xem trước: tabindex=0] [Lưu: tabindex=-1] [Xuất: tabindex=-1]
      ↑ Tab đưa focus vào đây

Nhấn ArrowRight:
[Xem trước: -1] [Lưu: 0] [Xuất: -1]
                        ↑ Focus đến nút Lưu

Nhấn Tab:
Focus rời toolbar, chuyển đến điều khiển tiếp theo.
```

`tabindex="0"` đưa phần tử vào thứ tự Tab tự nhiên; `tabindex="-1"` loại phần tử khỏi thứ tự Tab tuần tự **nhưng vẫn cho phép tập trung bằng JavaScript** qua `.focus()`. Trong cùng một nhóm roving thường chỉ có **một** điều khiển con có `tabIndex = 0` tại một thời điểm.

Đừng dùng `tabindex` số dương để tạo thứ tự ưu tiên, vì nó dễ gây ra đường đi bàn phím khó dự đoán.

### 4.3. Khác biệt với danh sách nút thông thường

**Danh sách nút bình thường:**

```html
<menu>
  <li><button type="button">Xem trước</button></li>
  <li><button type="button">Lưu</button></li>
  <li><button type="button">Xuất</button></li>
</menu>
```

Cả ba nút có thể được Tab tới; không có điều hướng mũi tên được tự thêm. Đây là cách dùng hoàn toàn hợp lý nếu ít nút, dễ tìm và không cần mô hình toolbar.

**Toolbar có mô hình bàn phím:**

```text
Một vùng có tên (role="toolbar")
    └── Các nút gốc <button>
         ├── Một nút tabindex=0
         ├── Các nút còn lại tabindex=-1
         └── JS xử lý mũi tên và chuyển focus
```

Như vậy, “toolbar” nói về **vai trò và cách tương tác của nhóm**, còn `<menu>`/`<ul>` nói về **cách tổ chức các mục danh sách**. Hai khái niệm có thể kết hợp, nhưng không thay thế nhau.

## 5. Ví dụ hoàn chỉnh: danh sách lệnh được nâng cấp thành toolbar

Ta xây dựng một trang xử lý tài liệu có ba lệnh: **Xem trước**, **Lưu bản nháp**, **Xuất HTML**.

Thiết kế gồm hai lớp:

1. **HTML ban đầu:** có `<form>`, `<textarea>`, `<menu>`, `<li>` và `<button type="submit">`; mỗi lệnh gửi biểu mẫu đến máy chủ với `name="lenh"` và `value` khác nhau. Khi JavaScript không tải, người dùng vẫn đi qua từng nút bằng `Tab` và có thể gửi biểu mẫu nếu máy chủ đã triển khai đường dẫn xử lý.
2. **JavaScript nâng cấp:** chỉ khi script chạy, vùng nhóm nút mới nhận `role="toolbar"` và mô hình roving `tabindex`. Mỗi nút vẫn giữ hành vi submit gốc bằng `Enter` hoặc `Space`.

Ví dụ HTML độc lập:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nhóm lệnh tài liệu</title>
</head>
<body>
  <main>
    <h1>Xử lý tài liệu</h1>
    <p>
      Viết nội dung, sau đó chọn một thao tác.
      Các nút hoạt động bằng Tab, Enter và Space.
    </p>

    <form action="/tai-lieu/thao-tac" method="post">
      <label for="noi-dung">Nội dung tài liệu</label>
      <textarea id="noi-dung" name="noiDung" rows="5">Bản nháp đầu tiên.</textarea>

      <p id="huong-dan-phim">
        Dùng Tab để đi đến từng nút, Enter hoặc Space để kích hoạt.
      </p>

      <div id="thanh-cong-cu">
        <menu id="cac-lenh">
          <li>
            <button type="submit" name="lenh" value="xem-truoc">
              Xem trước
            </button>
          </li>
          <li>
            <button type="submit" name="lenh" value="luu">
              Lưu bản nháp
            </button>
          </li>
          <li>
            <button type="submit" name="lenh" value="xuat-html">
              Xuất HTML
            </button>
          </li>
        </menu>
      </div>
    </form>

    <p>
      Thứ tự nút là Xem trước, Lưu bản nháp và Xuất HTML.
    </p>
  </main>

  <script>
    const thanhCongCu = document.querySelector("#thanh-cong-cu");
    const huongDan = document.querySelector("#huong-dan-phim");

    const cacNut = [
      ...thanhCongCu.querySelectorAll("button")
    ];

    // Chỉ bật vai trò toolbar sau khi có mã xử lý bàn phím.
    thanhCongCu.setAttribute("role", "toolbar");
    thanhCongCu.setAttribute("aria-label", "Thao tác với tài liệu");
    thanhCongCu.setAttribute("aria-orientation", "horizontal");
    thanhCongCu.setAttribute("aria-describedby", "huong-dan-phim");

    huongDan.textContent =
      "Dùng Tab để vào hoặc ra thanh công cụ; " +
      "phím mũi tên trái/phải để chọn nút; " +
      "Home/End để đến đầu/cuối; Enter hoặc Space để kích hoạt.";

    // Chỉ một nút thuộc thứ tự Tab; các nút khác vẫn .focus() được.
    function datNutHienHanh(nutCanChon, coChuyenFocus = true) {
      cacNut.forEach((nut) => {
        nut.tabIndex = nut === nutCanChon ? 0 : -1;
      });

      if (coChuyenFocus) nutCanChon.focus();
    }

    datNutHienHanh(cacNut[0], false);

    thanhCongCu.addEventListener("keydown", (event) => {
      if (!cacNut.includes(event.target)) return;

      const hienTai = cacNut.indexOf(event.target);
      let tiepTheo;

      switch (event.key) {
        case "ArrowRight":
          tiepTheo = (hienTai + 1) % cacNut.length;
          break;
        case "ArrowLeft":
          tiepTheo = (hienTai - 1 + cacNut.length) % cacNut.length;
          break;
        case "Home":
          tiepTheo = 0;
          break;
        case "End":
          tiepTheo = cacNut.length - 1;
          break;
        default:
          return; // Tab, Enter, Space giữ hành vi tự nhiên.
      }

      event.preventDefault();
      datNutHienHanh(cacNut[tiepTheo]);
    });

    // Nếu người dùng nhấp chuột vào nút khác,
    // đặt nút ấy làm điểm dừng Tab hiện hành.
    thanhCongCu.addEventListener("focusin", (event) => {
      if (cacNut.includes(event.target)) {
        datNutHienHanh(event.target, false);
      }
    });
  </script>
</body>
</html>
```

**Quan trọng:** `/tai-lieu/thao-tac` là đường dẫn minh họa. Để nút **Xem trước**, **Lưu bản nháp** hoặc **Xuất HTML** thực sự xử lý tài liệu, máy chủ phải có endpoint nhận `POST`, đọc trường `noiDung` và giá trị `lenh`, kiểm tra quyền/đầu vào và trả kết quả phù hợp. Nếu mở tệp HTML đơn lẻ trên máy, bạn có thể quan sát việc di chuyển focus, nhưng không thể yêu cầu các lệnh phía máy chủ hoạt động khi chưa có dịch vụ đó.

### 5.1. Vì sao dùng `form` thay vì ba nút trống?

Ba nút `type="button"` không có JavaScript thường chỉ là điều khiển **không có tác dụng**. Trong ví dụ này, dùng nút submit giúp HTML có thể gửi các thao tác đã đặt tên về máy chủ ngay cả khi script lỗi.

Khi nhấn một trong các nút submit, biểu mẫu gửi `noiDung` và cặp **`lenh`/giá trị** của nút được kích hoạt. Chẳng hạn nhấn **Lưu bản nháp** tương ứng với:

```text
noiDung = "Bản nháp đầu tiên."
lenh    = "luu"
```

Đây là mô hình **progressive enhancement**: HTML xây dựng đường thao tác cơ bản; JavaScript bổ sung khả năng điều hướng nhanh bằng mũi tên. Nếu cần xử lý lệnh ngay trong trang mà không tải lại, có thể triển khai một lớp JavaScript riêng, nhưng phải cân nhắc đường dự phòng để chức năng cốt lõi không bị mất.

### 5.2. Vì sao bao `<menu>` bằng `<div role="toolbar">`?

Trong ví dụ, `<menu>` tiếp tục làm nhiệm vụ **danh sách mục lệnh**. `<div>` cha được gắn vai trò `toolbar` sau khi có JavaScript xử lý bàn phím. Cách này tách rõ **ngữ nghĩa danh sách** và **mô hình điều khiển**; nó tránh ngộ nhận rằng tự thân `<menu>` có sẵn quy tắc toolbar.

Một toolbar **không bắt buộc** phải có `<menu>` bên trong. Bạn cũng có thể đặt trực tiếp các nút vào `<div role="toolbar">` nếu nhóm nút không cần diễn đạt theo dạng danh sách. Mục đích của ví dụ là so sánh hai lớp ngữ nghĩa, không đặt ra một cấu trúc bắt buộc cho mọi toolbar.

### 5.3. Đọc cơ chế roving `tabindex`

Sau khi script chạy:

```text
Button "Xem trước"    → tabIndex = 0
Button "Lưu bản nháp" → tabIndex = -1
Button "Xuất HTML"    → tabIndex = -1
```

Người dùng nhấn `Tab` từ `<textarea>` sẽ đi tới **Xem trước** (điểm dừng Tab đang được chọn). Nhấn `ArrowRight`:

```text
Button "Xem trước"    → tabIndex = -1
Button "Lưu bản nháp" → tabIndex = 0    ← đang có focus
Button "Xuất HTML"    → tabIndex = -1
```

Hàm `datNutHienHanh()` vừa cập nhật `tabIndex` vừa gọi `.focus()` để di chuyển focus thật. Chỉ đổi `tabIndex` mà không gọi `.focus()` **không đồng nghĩa** với việc focus đã chuyển. Sau đó nhấn `Tab` sẽ đi đến điều khiển tiếp theo **ngoài toolbar**, thay vì tuần tự qua các nút còn lại.

Nếu nút cuối đang có focus và người dùng nhấn `ArrowRight`, phép `% cacNut.length` đưa focus về nút đầu. Tương tự `ArrowLeft` từ nút đầu đi đến nút cuối.

### 5.4. Vì sao không bắt `Enter` và `Space`?

Một `<button type="submit">` đã có hành vi kích hoạt bằng bàn phím. Nếu tự viết thêm xử lý `keydown` cho `Enter` hoặc `Space` rồi lại gọi `.click()` mà không kiểm soát, ứng dụng có thể kích hoạt thao tác hai lần.

Ví dụ chỉ bắt **phím điều hướng** (`ArrowLeft`, `ArrowRight`, `Home`, `End`). Với `Enter`, `Space`, `Tab` và `Shift+Tab`, code trả về mà không hủy mặc định; trình duyệt tiếp tục dùng hành vi gốc của nút và chuỗi focus.

### 5.5. Vì sao phải xử lý `focusin`?

Nếu người dùng nhấp chuột vào **Xuất HTML**, nút này có thể nhận focus dù trước đó có `tabIndex=-1`. `focusin` cập nhật nó thành nút hiện hành có `tabIndex=0`. Khi người dùng quay lại bằng bàn phím, điểm dừng Tab phản ánh lựa chọn gần nhất.

Với toolbar có điều khiển **bị vô hiệu hóa**, có nút ẩn hoặc có phần tử được thêm/xóa động, phải mở rộng thuật toán để quản lý danh sách điều khiển có thể focus; ví dụ này giả định ba nút luôn tồn tại và đều dùng được.

### 5.6. Khi JavaScript chưa tải hoặc thất bại

Trước khi script chạy, HTML không chứa `role="toolbar"` và không đặt `tabindex="-1"` lên các nút:

- `<menu>` vẫn là một danh sách mục lệnh.
- Cả ba `<button>` vẫn nằm trong thứ tự Tab theo cấu trúc HTML.
- Người dùng có thể kích hoạt bằng `Enter` hoặc `Space`.
- Biểu mẫu vẫn gửi yêu cầu, **nếu endpoint máy chủ có thật và xử lý đúng**.

Nếu ngay từ HTML nguồn bạn đặt hai trong ba nút ở `tabindex="-1"` rồi script bị lỗi tải, người dùng chỉ dùng Tab có thể không tìm thấy các nút đó. Vì vậy, **chỉ áp dụng roving `tabindex` khi có mã điều hướng hoạt động** là một quyết định quan trọng để giữ đường thao tác cơ bản.

## 6. Bàn phím, công nghệ hỗ trợ và lựa chọn focus

### 6.1. Chọn tên toolbar và tên nút

`role="toolbar"` nên có **tên truy cập (accessible name)** rõ, nhất là khi trên trang có nhiều thanh công cụ:

```html
<div role="toolbar" aria-label="Định dạng đoạn văn">
  ...
</div>
```

Các nút có văn bản nhìn thấy như “Căn trái”, “Căn giữa”, “Căn phải” thường đã có tên truy cập. Nếu chỉ dùng biểu tượng, cần cung cấp tên phù hợp, ví dụ `aria-label="Căn trái"`, và kiểm tra sự tương ứng giữa tên nút và chức năng thật.

### 6.2. Tên vùng không thay thế mô hình phím

`aria-label` thông báo tên của vùng; `aria-orientation` mô tả hướng; `role="toolbar"` biểu diễn vai trò. **Không thuộc tính nào trong ba thứ đó làm phím mũi tên hoạt động.** Muốn điều khiển focus phải có logic phím hoặc một thành phần thư viện đã triển khai chuẩn và được kiểm tra.

ARIA mô tả giao diện cho công nghệ hỗ trợ, không tự triển khai hành vi tương tác.

### 6.3. Tránh thay đổi thứ tự DOM chỉ bằng CSS

Dùng CSS để xếp nút theo hàng ngang:

```css
#cac-lenh {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  list-style: none;
  padding: 0;
}
```

Đây là ví dụ trình bày. Với toolbar ngang, thứ tự nút từ trái sang phải nên tương ứng thứ tự trong **DOM** và thứ tự mũi tên mà JavaScript triển khai. Không dùng CSS `order` để đảo thứ tự hiển thị trong khi logic focus vẫn dựa trên thứ tự DOM cũ, vì điều đó dễ gây bất ngờ cho người dùng.

Nếu giao diện tự đổi thành **dọc** trên màn hình nhỏ, cần xem lại hướng của toolbar, hướng phím và hướng dẫn tương tác; đừng giữ quy tắc trái/phải nếu bố cục thực tế yêu cầu lên/xuống.

### 6.4. Toolbar có các điều khiển phức tạp

Nếu toolbar chứa ô nhập, combobox, slider, menu bật lên hoặc điều khiển cần dùng phím mũi tên để chỉnh giá trị, việc giữ tất cả phím mũi tên cho toolbar có thể gây xung đột. Tác giả cần xác định quy tắc riêng cho từng điều khiển, khi nào điều hướng focus và khi nào chỉnh giá trị. **Ví dụ bài này chỉ gồm các nút đơn giản**, vì vậy có thể dùng mũi tên trái/phải để đổi focus rõ ràng.

### 6.5. Về nút `disabled`

Một nút `disabled` thông thường không thể nhận focus bằng bàn phím. Toolbar có cả điều khiển đang tắt cần chính sách nhất quán: bỏ qua mục vô hiệu hóa khi điều hướng, hoặc dùng một thiết kế trạng thái khác nếu người dùng cần biết nó vẫn là một lệnh đang không khả dụng. Không đưa một nút không thể focus vào mảng roving mà vẫn gọi `.focus()` như thể nó luôn nhận focus được.

Việc sử dụng `aria-disabled="true"` **không tự vô hiệu hóa hành vi**; nếu dùng, ứng dụng phải ngăn thao tác thật và giải thích tình trạng, trong khi có thể vẫn giữ nút trong thứ tự điều hướng theo thiết kế.

## 7. Tránh nhầm liên kết điều hướng với lệnh

Sự khác biệt quan trọng là **ý định của người dùng**, không phải kiểu dáng.

| Người dùng muốn làm gì? | Thành phần thích hợp | Ví dụ |
| --- | --- | --- |
| Mở một trang bài học khác | `<a href="...">` | `<a href="/html">Học HTML</a>` |
| Gửi biểu mẫu lưu dữ liệu | `<button type="submit">` trong `<form>` | `<button type="submit">Lưu</button>` |
| Bật/tắt một trạng thái ngay trong trang | `<button type="button">` và logic trạng thái | `<button type="button" aria-pressed="false">In đậm</button>` |
| Đọc ba lợi ích của sản phẩm | `<ul>` và `<li>` | `<li>Dễ đọc</li>` |
| Chọn một mục trong danh sách có thứ tự | `<ol>` và `<li>` | `<li>Kiểm tra dữ liệu</li>` |
| Chuyển focus nhanh giữa nhiều lệnh liên quan | Toolbar có xử lý phím | `role="toolbar"` cùng roving `tabindex` |

Ví dụ một nút chuyển trạng thái:

```html
<button type="button" aria-pressed="false">In đậm</button>
```

`aria-pressed="false"` chỉ mô tả trạng thái **chưa bật** của một nút chuyển đổi. Nếu ứng dụng triển khai việc bật/tắt định dạng, nó phải cập nhật `aria-pressed` khi trạng thái đổi. Chỉ thêm thuộc tính này không làm chữ đậm và không cung cấp hành vi toolbar.

Với điều hướng website, cấu trúc `<nav><ul>...<a>...</a>...</ul></nav>` thường tự đủ và rõ. Đừng đưa cả thanh điều hướng vào `role="menu"` hoặc toolbar chỉ để người dùng có thể nhấn mũi tên, vì việc đó làm thay đổi kỳ vọng điều hướng và đòi hỏi triển khai mẫu tương tác khác.

## 8. Xem DOM và tự kiểm tra bàn phím

### 8.1. Kiểm tra cấu trúc danh sách

Mở ví dụ hoàn chỉnh trong trình duyệt, vào DevTools → **Elements**, tìm:

```text
main
└── form
    ├── label
    ├── textarea
    ├── p#huong-dan-phim
    └── div#thanh-cong-cu
        └── menu#cac-lenh
            ├── li → button "Xem trước"
            ├── li → button "Lưu bản nháp"
            └── li → button "Xuất HTML"
```

Khi JavaScript chạy, `div#thanh-cong-cu` sẽ có thêm `role`, `aria-label`, `aria-orientation`, `aria-describedby`; mỗi nút có `tabindex` được điều chỉnh qua DOM property. Phần tử `<menu>` vẫn được giữ nguyên.

Kiểm tra Console:

```js
const cacNut = [...document.querySelectorAll("#cac-lenh button")];

console.log(cacNut.length); // 3
console.log(cacNut.map((nut) => nut.tabIndex)); // [0, -1, -1] khi vừa khởi tạo
```

Nhấn `ArrowRight` khi nút đầu đang được focus, rồi kiểm tra lại:

```js
console.log(cacNut.map((nut) => nut.tabIndex)); // [-1, 0, -1]
console.log(document.activeElement.textContent.trim()); // "Lưu bản nháp"
```

**Lưu ý:** Kết quả trên áp dụng khi bạn chưa dùng chuột hoặc phím khác thay đổi nút hiện hành.

### 8.2. Bảng kiểm thử từng bước

| Thao tác | Kết quả mong đợi khi script chạy |
| --- | --- |
| `Tab` từ textarea vào nhóm | Focus đến nút hiện hành của toolbar. |
| `ArrowRight` từ nút đầu | Focus sang nút thứ hai, không gửi biểu mẫu. |
| `ArrowLeft` từ nút đầu | Focus chuyển đến nút cuối theo quy tắc vòng của ví dụ. |
| `Home` từ nút bất kỳ | Focus đến nút đầu. |
| `End` từ nút bất kỳ | Focus đến nút cuối. |
| `Tab` khi đang ở một nút | Rời nhóm đến vị trí Tab tiếp theo. |
| `Shift+Tab` khi ở nút đầu | Lùi đến điều khiển trước toolbar. |
| `Enter` hoặc `Space` trên nút | Kích hoạt nút theo hành vi HTML gốc; submit nếu thuộc form như ví dụ. |
| Nhấp chuột vào nút thứ ba | Nút thứ ba trở thành nút hiện hành cho lần quay lại toolbar. |

Kiểm thử bằng **chỉ bàn phím**, sau đó kiểm thử thêm cùng trình đọc màn hình phù hợp với thiết bị dự án. Xem phần *Accessibility* của DevTools để xác nhận tên và vai trò vùng toolbar khi script đã nâng cấp.

### 8.3. Kiểm tra khi JavaScript bị chặn

Tắt JavaScript hoặc mô phỏng tệp script không tải được. Kiểm tra rằng:

1. Danh sách ba lệnh vẫn hiện trong HTML.
2. Cả ba nút có thể được đến bằng phím `Tab`.
3. `Enter`/`Space` vẫn thực hiện hành vi submit tự nhiên.
4. Không có thuộc tính `tabindex="-1"` khiến hai nút trở nên khó tìm bằng Tab.
5. Các lệnh gửi được về máy chủ **nếu** endpoint đã được xây dựng; nếu không, yêu cầu sẽ thất bại vì thiếu backend, không phải do `<menu>`.

**Không đặt toàn bộ chức năng dự phòng vào `<noscript>`**: JavaScript có thể đang được bật nhưng tệp script lại tải lỗi; một HTML gốc dùng được vẫn là nền tảng ổn định hơn.

### 8.4. Quan sát bản thân `<menu>` có làm gì

Tạo thêm trang nhỏ:

```html
<menu>
  <li><button type="button">Một</button></li>
  <li><button type="button">Hai</button></li>
  <li><button type="button">Ba</button></li>
</menu>
```

Không thêm JavaScript hay ARIA. Dùng `Tab` để lần lượt đi qua các nút, rồi thử mũi tên trái/phải. Bạn sẽ thấy việc **chuyển focus bằng phím mũi tên không được `<menu>` tự triển khai**. Đây là kiểm chứng trực tiếp cho khác biệt giữa **danh sách lệnh HTML** và **toolbar có mô hình bàn phím**.

## 9. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách làm phù hợp |
| --- | --- | --- |
| Nghĩ `<menu>` tự tạo menu xổ xuống | Không có widget xổ xuống như dự kiến. | Chọn mẫu menu riêng khi thật sự cần; `<menu>` chỉ tổ chức danh sách lệnh. |
| Gắn `role="menu"` lên mọi `<menu>` | Ngữ nghĩa và kỳ vọng phím menu có thể lệch hành vi của các nút. | Dùng `<menu>`/`<ul>` bình thường; chỉ tạo ARIA menu khi triển khai đúng mẫu. |
| Thêm `role="toolbar"` rồi không xử lý mũi tên | Vùng được công bố là toolbar nhưng không có cách tương tác thường mong đợi. | Triển khai phím và quản lý focus, hoặc giữ nhóm nút bình thường. |
| Cho ba nút cùng `tabindex="0"` trong toolbar đã thiết kế một điểm Tab | Phải Tab qua nhiều nút, không đạt mục tiêu roving. | Duy trì một nút `0`, các nút còn lại `-1` khi có script. |
| Đặt hai nút `tabindex="-1"` trong HTML nguồn mà chỉ script mới điều hướng được | Khi script lỗi, người dùng chỉ dùng Tab khó đến hai nút đó. | Chỉ thiết lập roving sau khi script đã hoạt động. |
| Chỉ cập nhật `tabindex` mà không gọi `.focus()` | Con trỏ bàn phím không di chuyển theo mũi tên. | Đổi tabindex và focus đến nút đích. |
| Bắt `Enter`/`Space` rồi gọi `.click()` lần nữa | Có nguy cơ thực hiện một lệnh hai lần. | Giữ hành vi gốc của `<button>` nếu không có lý do điều khiển riêng. |
| Đổi thứ tự nhìn thấy bằng CSS `order` nhưng phím theo DOM cũ | Focus có thể chạy ngược với vị trí hiển thị. | Đồng bộ thứ tự trực quan, DOM và logic bàn phím. |
| Dùng `<div onclick="luu()">Lưu</div>` làm nút | Thiếu ngữ nghĩa và hỗ trợ bàn phím gốc. | Dùng `<button>` có tên rõ và hành vi phù hợp. |
| Dùng `<button>` để đi đến trang khác trong thanh điều hướng | Mất ngữ nghĩa liên kết và các khả năng trình duyệt cung cấp cho `<a>`. | Dùng `<a href="...">` trong `<nav>`. |
| Quên tên cho nhiều toolbar khác nhau | Người dùng công nghệ hỗ trợ khó phân biệt vùng công cụ. | Dùng `aria-label` hoặc `aria-labelledby` có nội dung cụ thể. |
| Nút trông hoạt động nhưng `type="button"` không gắn logic | Người dùng kích hoạt mà không có kết quả. | Kết nối với hành vi thật hoặc dùng submit + máy chủ. |

## 10. Bài thực hành

### Bài 1 — Chọn thẻ và lý do

Với từng tình huống, chọn một cách tổ chức phù hợp và giải thích ngắn:

1. Danh sách ba lợi ích của việc dùng HTML có ngữ nghĩa.
2. Ba nút “Sao chép”, “Dán”, “Xóa” trong một trình biên tập, chưa có yêu cầu điều hướng mũi tên.
3. Ba liên kết “Trang chủ”, “Khóa học”, “Liên hệ” để chuyển trang.
4. Một thanh 12 nút chỉnh sửa cần một điểm dừng Tab và di chuyển bằng phím mũi tên.
5. Ba bước bắt buộc theo trình tự khi kiểm thử biểu mẫu.

### Bài 2 — Phân biệt ngữ nghĩa và hành vi

Quan sát đoạn:

```html
<menu>
  <li><button type="button">In đậm</button></li>
  <li><button type="button">In nghiêng</button></li>
</menu>
```

Trả lời:

- Có bao nhiêu mục danh sách và bao nhiêu nút?
- Tên thẻ `<menu>` có tự cho phép dùng `ArrowLeft`/`ArrowRight` để đổi focus không?
- Nếu cần nút hoạt động, ngoài HTML còn cần gì?
- Nếu muốn một toolbar với một điểm dừng Tab, cần thêm những thay đổi nào?

### Bài 3 — Sửa cấu trúc không hợp lệ

Đoạn sau có lỗi về nội dung trực tiếp của `<menu>`:

```html
<menu>
  <button type="button">Lưu</button>
  <button type="button">Xuất</button>
</menu>
```

Hãy sửa bằng các phần tử phù hợp; nếu các nút cần gửi biểu mẫu đến máy chủ, thay `type="button"` thành kiểu và thuộc tính thích hợp cho từng lệnh.

### Bài 4 — Dự đoán roving `tabindex`

Một toolbar có ba nút theo thứ tự `A`, `B`, `C`. Ban đầu:

```text
A: 0
B: -1
C: -1
```

Giả sử toolbar được triển khai giống ví dụ mục 5:

1. Focus ở `A`, nhấn `ArrowRight`: `tabIndex` và focus ở đâu?
2. Nhấn `End`: trạng thái ra sao?
3. Nhấn `ArrowRight` từ `C`: điều gì xảy ra?
4. Nhấn `Tab` khi focus ở `A`: phím này có được JavaScript dùng để đi tới `B` không?
5. Vì sao khi chỉ cập nhật `tabIndex` mà không `.focus()` thì vẫn sai?

### Bài 5 — Khi script lỗi

Có đoạn HTML:

```html
<div role="toolbar" aria-label="Lệnh">
  <button type="button" tabindex="0">A</button>
  <button type="button" tabindex="-1">B</button>
  <button type="button" tabindex="-1">C</button>
</div>
```

Giả định file JavaScript chịu trách nhiệm xử lý mũi tên bị lỗi tải. Hãy chỉ ra ít nhất hai vấn đề và đề xuất cách dựng HTML gốc phù hợp hơn với *progressive enhancement*. Nếu ba lệnh thiết yếu có thể được xử lý tại máy chủ, bạn sẽ dùng thành phần HTML nào?

---

## 11. Đáp án tự đối chiếu

### Đáp án bài 1

1. **`<ul>`** cho danh sách lợi ích vì đó là thông tin không có thứ tự bắt buộc.
2. **`<menu>`** với các `<li>` chứa `<button>` phù hợp vì đó là các lệnh; `<ul>` cũng hợp lệ nếu dự án chọn dùng danh sách chung.
3. **`<nav>` với `<ul>` và `<a href>`** vì đó là điều hướng trang, không phải lệnh chỉnh sửa.
4. **Toolbar có mô hình bàn phím**: dùng vùng có tên `role="toolbar"` và JavaScript roving `tabindex` để mũi tên điều hướng focus. Có thể dùng `<menu>` hoặc `<ul>` bên trong khi muốn giữ cấu trúc danh sách.
5. **`<ol>`** vì số thứ tự các bước có ý nghĩa.

### Đáp án bài 2

Có **hai `<li>` và hai `<button>`**. `<menu>` không tự triển khai chuyển focus bằng mũi tên. Để nút thực hiện công việc, cần xử lý JavaScript tương ứng hoặc chuyển sang mô hình biểu mẫu gửi tới máy chủ. Để có toolbar, cần xác định vùng và tên, triển khai quy tắc phím, thiết lập một nút `tabindex=0` và các nút khác `-1` khi script sẵn sàng, rồi cập nhật focus ở mỗi lần nhấn phím điều hướng.

### Đáp án bài 3

Cấu trúc danh sách lệnh hợp lệ:

```html
<menu>
  <li><button type="button">Lưu</button></li>
  <li><button type="button">Xuất</button></li>
</menu>
```

Nếu máy chủ cung cấp chức năng lưu/xuất, có thể dùng:

```html
<form action="/tai-lieu/thao-tac" method="post">
  <menu>
    <li>
      <button type="submit" name="lenh" value="luu">Lưu</button>
    </li>
    <li>
      <button type="submit" name="lenh" value="xuat">Xuất</button>
    </li>
  </menu>
</form>
```

Máy chủ phải xử lý `POST`, kiểm tra dữ liệu và xác thực quyền phù hợp; không thể chỉ dựa vào HTML để lưu hoặc xuất dữ liệu.

### Đáp án bài 4

1. Sau `ArrowRight` từ `A`: `A=-1`, `B=0`, `C=-1`; focus ở `B`.
2. Sau `End`: `A=-1`, `B=-1`, `C=0`; focus ở `C`.
3. `ArrowRight` từ `C` quay về `A` theo quy tắc vòng của ví dụ.
4. `Tab` **rời toolbar** đến điều khiển ngoài nhóm theo thứ tự Tab; JavaScript không chiếm phím `Tab` để chuyển qua `B`.
5. `tabIndex` chỉ thay đổi **khả năng tham gia thứ tự Tab**, không phải thao tác tập trung tức thời. Cần `.focus()` để chuyển focus thực.

### Đáp án bài 5

Hai vấn đề chính:

- Hai nút `B` và `C` đã bị loại khỏi Tab ngay trong HTML nguồn; khi script xử lý mũi tên không chạy, người dùng chỉ dùng Tab khó tiếp cận chúng.
- Vùng đã được khai báo `role="toolbar"` dù mô hình phím của toolbar chưa hoạt động, tạo kỳ vọng tương tác không được đáp ứng.

Cách khắc phục: giữ tất cả nút có thể Tab được trong HTML nguồn và đặt chúng trong một danh sách `<menu>`/`<ul>` thông thường nếu cần. Sau khi script chạy, mới gán vai trò toolbar cho vùng, đặt `tabIndex` theo cơ chế roving và gắn xử lý phím. Với lệnh cần máy chủ xử lý, dùng `<form>` với các nút `type="submit"` mang `name`/`value` khác nhau, đồng thời triển khai endpoint thật.

## 12. Ghi nhớ

- **`<ul>`**: danh sách không có thứ tự nói chung.
- **`<menu>`**: danh sách những lệnh/thao tác; gần với `<ul>` về cấu trúc và hành vi mặc định, không tự biến thành menu tương tác.
- **`<button>`**: phần tử thực thi thao tác và có hỗ trợ bàn phím gốc; nút cần gắn vào một hành vi thực tế.
- **`role="menu"`**: mẫu menu ứng dụng riêng, không phải vai trò cần tự động gán cho HTML `<menu>`.
- **`role="toolbar"`**: nhóm công cụ có mô hình focus riêng; muốn dùng mũi tên phải triển khai quản lý bàn phím và roving `tabindex`.
- **Progressive enhancement**: HTML gốc giữ tất cả điều khiển có thể dùng bằng `Tab`; chỉ bật một điểm dừng Tab và mô hình mũi tên sau khi JavaScript xử lý chúng có thể chạy.

Khi thiết kế một nhóm nút, hãy tự hỏi: **Đây là danh sách thông tin, danh sách lệnh hay một toolbar có quy tắc bàn phím đặc biệt?** Chọn cấu trúc HTML đúng trước, rồi thêm hành vi cần thiết và kiểm tra cả khi CSS, JavaScript hoặc dịch vụ phía máy chủ gặp sự cố. Sự khác biệt nằm ở **ngữ nghĩa, khả năng tương tác và cơ chế focus thực tế**, không chỉ ở tên thẻ hoặc cách các nút được đặt ngang hàng.
