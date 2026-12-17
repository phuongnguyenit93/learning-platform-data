# Thứ tự đọc, thứ tự DOM và thứ tự focus

> **Chương:** Khả năng tiếp cận  
> **Trọng tâm:** Thiết kế HTML sao cho người đọc nội dung, người dùng trình đọc màn hình và người điều hướng bằng bàn phím đều gặp thông tin và điều khiển theo một trình tự có ý nghĩa. Hiểu quan hệ — nhưng **không đánh đồng** — giữa thứ tự các nút trong DOM, cách nội dung được đọc và thứ tự các phần tử nhận focus. Hạn chế dùng CSS hoặc `tabindex` để che giấu một cấu trúc HTML sai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thứ tự DOM**, **thứ tự đọc**, **thứ tự focus tuần tự** và **thứ tự nhìn thấy** trong bố cục.
2. Giải thích vì sao CSS Flexbox, Grid, định vị tuyệt đối hoặc giao diện nhiều cột có thể hiển thị thứ tự khác với thứ tự DOM mà **không tự sửa** cách đọc hoặc Tab.
3. Thiết kế một DOM có thứ tự hợp lý kể cả khi CSS không tải, màn hình hẹp hoặc người dùng chuyển sang trình đọc màn hình.
4. Dự đoán tác động của `tabindex="0"`, `tabindex="-1"` và `tabindex` dương; biết khi nào không cần khai báo `tabindex`.
5. Phân biệt phần tử tương tác tự nhiên với văn bản không nhận Tab; giải thích vai trò của `disabled`, `readonly`, `hidden`, `inert` và `aria-hidden`.
6. Thiết kế thứ tự focus trong biểu mẫu, vùng điều hướng, hộp thoại và nội dung được cập nhật động.
7. Kiểm thử bằng **Tab**, **Shift+Tab**, **Enter**, **Space**, trình đọc màn hình, Accessibility Tree và CSS-disabled view.
8. Liên hệ hai tiêu chí WCAG: **1.3.2 Meaningful Sequence** và **2.4.3 Focus Order** mà không kết luận sai rằng mọi khác biệt giữa hai thứ tự đều tự động là lỗi.
9. Hoàn thiện một trang HTML tự chứa, giữ được nội dung thiết yếu và luồng điều hướng khi JavaScript hoặc CSS tải chậm, bị chặn hay gặp lỗi.

## 1. Ba khái niệm chính và một thứ tự thường gây nhầm

Hãy tưởng tượng một trang học HTML có tiêu đề, lời giới thiệu và biểu mẫu đăng ký. Người dùng khác nhau tiếp cận cùng trang theo những cách khác nhau:

- Người dùng chuột **nhìn bố cục** và nhấn trực tiếp vào điều khiển.
- Người dùng bàn phím nhấn **Tab** để đi qua các phần tử tương tác.
- Người dùng trình đọc màn hình có thể duyệt **tiêu đề, đoạn văn, danh sách** theo trình tự đọc, hoặc dùng **Tab** để tới các điều khiển.
- Người dùng tắt CSS có thể nhìn thấy nội dung theo thứ tự cấu trúc của tài liệu.

Trang dễ sử dụng khi các trình tự này **cùng kể một câu chuyện hợp lý**.

| Khái niệm | Là gì? | Điều cần nhớ |
| --- | --- | --- |
| **Thứ tự DOM** (*DOM order*) | Quan hệ cha–con và thứ tự nút trong cây DOM mà trình duyệt đang có. | Do HTML parser tạo và có thể bị JavaScript thay đổi. |
| **Thứ tự đọc** (*reading order*) | Trình tự trình bày nội dung khi được đọc tuần tự, đặc biệt qua công nghệ hỗ trợ. | Thường dựa mạnh vào DOM và ngữ nghĩa HTML; không đồng nhất với thao tác Tab. |
| **Thứ tự focus** (*focus order*) | Trình tự các điều khiển nhận keyboard focus khi điều hướng tuần tự, thường bằng Tab/Shift+Tab. | Phụ thuộc DOM, khả năng nhận focus, `tabindex` và ngữ cảnh tương tác. |
| **Thứ tự hiển thị** (*visual order*) | Vị trí và trình tự mắt nhìn thấy trên màn hình. | CSS có thể đổi mà **không** đổi cây DOM hoặc thứ tự Tab. |

**Quy tắc thực hành tốt:** bắt đầu bằng một **thứ tự HTML/DOM có ý nghĩa**; sau đó dùng CSS để trình bày, tránh đảo thứ tự có ý nghĩa chỉ nhằm tạo bố cục đẹp.

### 1.1. Một ví dụ ban đầu

~~~html
<main>
  <h1>Đăng ký lớp HTML</h1>
  <p>Đọc hướng dẫn rồi điền thông tin bên dưới.</p>

  <form action="/dang-ky" method="post">
    <label for="ho-ten">Họ và tên</label>
    <input id="ho-ten" name="hoTen" autocomplete="name" required>

    <label for="email">Email</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      required>

    <button type="submit">Gửi đăng ký</button>
  </form>
</main>
~~~

Nhìn theo luồng nội dung:

~~~text
Tiêu đề
  ↓
Hướng dẫn
  ↓
Nhãn Họ và tên → Ô nhập họ tên
  ↓
Nhãn Email → Ô nhập email
  ↓
Nút Gửi đăng ký
~~~

Nhưng khi **nhấn Tab** từ trước biểu mẫu, thứ tự focus thường là:

~~~text
Ô nhập họ tên
     ↓ Tab
Ô nhập email
     ↓ Tab
Nút Gửi đăng ký
~~~

Tiêu đề, đoạn văn và nhãn **không tự nhận Tab** chỉ vì chúng có trong DOM. Chúng là nội dung để đọc, không phải các điều khiển cần kích hoạt.

## 2. Thứ tự nguồn HTML và thứ tự DOM

### 2.1. DOM là cây, không chỉ là những dòng văn bản

Cho mã:

~~~html
<body>
  <header>
    <h1>Học HTML</h1>
  </header>
  <main>
    <h2>Bài 1</h2>
    <p>Đọc nội dung trước khi làm bài.</p>
    <a href="/bai-tap/1">Mở bài tập</a>
  </main>
</body>
~~~

Một biểu diễn khái quát:

~~~text
body
├── header
│   └── h1: "Học HTML"
└── main
    ├── h2: "Bài 1"
    ├── p: "Đọc nội dung trước khi làm bài."
    └── a: "Mở bài tập"
~~~

Thứ tự DOM phản ánh các nút ở đúng quan hệ cha–con. Với HTML hợp lệ và không có script thay đổi, trình tự thường gần với thứ tự thẻ trong mã nguồn.

Tuy nhiên, **thứ tự nguồn không phải lúc nào cũng giống tuyệt đối thứ tự DOM cuối cùng**:

- HTML parser có thể tự sửa cấu trúc markup không hợp lệ.
- Trình duyệt có thể tạo các nút cần thiết khi phân tích một số cấu trúc HTML.
- JavaScript có thể `append()`, `prepend()`, `insertBefore()` hoặc `replaceChildren()` để thay đổi vị trí node.
- Các vùng Shadow DOM hoặc nội dung động cần được kiểm tra theo cây thực tế.

**Khi tìm lỗi**, hãy quan sát DOM tại DevTools **Elements**, không chỉ dựa vào cách thẻ xuất hiện trong View Source.

### 2.2. DOM thay đổi thì trình tự có thể thay đổi

~~~html
<ol id="cac-buoc">
  <li id="buoc-a">Đọc đề</li>
  <li id="buoc-b">Viết HTML</li>
  <li id="buoc-c">Kiểm tra kết quả</li>
</ol>
~~~

~~~js
const ds = document.getElementById("cac-buoc");
const buocC = document.getElementById("buoc-c");

// Chuyển node thật, không chỉ chuyển vị trí hiển thị.
ds.prepend(buocC);
~~~

Sau lệnh này, thứ tự DOM là:

~~~text
1. Kiểm tra kết quả
2. Đọc đề
3. Viết HTML
~~~

Đây là một **thứ tự sai về ý nghĩa bài tập**, dù cấu trúc HTML vẫn có thể được trình duyệt render. JavaScript di chuyển node có khả năng làm thay đổi cách đọc và thứ tự Tab của các nút tương tác bên trong nó.

### 2.3. Thứ tự DOM tốt cần đứng vững khi tuyến tính hóa

**Tuyến tính hóa** nghĩa là xem nội dung lần lượt theo một trình tự, thay vì dựa vào vị trí hai chiều trên màn hình.

Ví dụ biểu mẫu:

~~~text
Họ và tên
[ô họ tên]
Email
[ô email]
[Gửi]
~~~

Thứ tự trên rõ ràng dù trình duyệt không hiển thị bảng, lưới hay cột. Một quy tắc kiểm thử hữu ích là **tắt CSS**: nếu phải đọc các đoạn theo cách bất thường mới hiểu, cần xem lại cấu trúc HTML.

## 3. Thứ tự đọc: không phải là thứ tự Tab

### 3.1. Đọc tuần tự bao gồm cả nội dung không tương tác

Trang:

~~~html
<article>
  <h1>Chọn cấu trúc trang HTML</h1>
  <p>Trước hết, đọc yêu cầu của bài học.</p>
  <h2>Yêu cầu</h2>
  <ol>
    <li>Đặt tiêu đề chính.</li>
    <li>Chia nội dung thành các phần.</li>
    <li>Kiểm tra liên kết.</li>
  </ol>
  <a href="/luyen-tap">Mở phần luyện tập</a>
</article>
~~~

Trình đọc màn hình có thể đọc tiêu đề, đoạn văn, danh sách theo thứ tự nội dung, cung cấp các phím duyệt tiêu đề hoặc danh sách. Trong khi đó, Tab thường chỉ dừng ở **liên kết** “Mở phần luyện tập”, không dừng ở từng dòng văn bản.

Vì vậy, câu “người dùng Tab từ tiêu đề đến đoạn văn” **không phải mô tả đúng của luồng focus mặc định**. Cần kiểm tra cả **reading navigation** và **keyboard focus navigation**.

### 3.2. Thứ tự đọc thường dựa trên DOM nhưng không phải bản sao từng node

Trình duyệt xây dựng một **cây trợ năng** (*accessibility tree*) từ DOM, trạng thái hiển thị, ngữ nghĩa HTML và thông tin trợ năng liên quan. Công nghệ hỗ trợ dùng thông tin này để công bố nội dung.

Vì vậy:

- Cấu trúc DOM **rất quan trọng** đối với thứ tự đọc.
- Những nút chỉ dùng trang trí hoặc bị ẩn đúng cách có thể không xuất hiện trong cây trợ năng.
- Nội dung từ CSS pseudo-element, Shadow DOM hoặc một số thuộc tính ARIA có thể khiến kết quả phụ thuộc môi trường.
- Trình đọc màn hình còn có các chế độ duyệt riêng: đọc liên tục, duyệt từng heading, bảng, landmark, form control...

**Không kết luận cứng rằng mọi trình đọc màn hình lúc nào cũng đọc đúng từng node DOM theo cùng một quy tắc duy nhất.** Nhưng xây dựng DOM có ý nghĩa là nền tảng đáng tin cậy nhất.

### 3.3. Ngữ nghĩa HTML giúp người dùng tự định hướng

~~~html
<header>
  <h1>Học HTML</h1>
</header>

<nav aria-label="Bài học">
  <ul>
    <li><a href="/html/nen-tang">Nền tảng</a></li>
    <li><a href="/html/bieu-mau">Biểu mẫu</a></li>
  </ul>
</nav>

<main>
  <h2>Nội dung đang học</h2>
  <p>Đọc nội dung rồi chuyển đến bài tập.</p>
</main>
~~~

Các thẻ `<nav>`, `<main>`, heading, danh sách và liên kết giúp người dùng nhận biết **những vùng nội dung** khi duyệt bằng công nghệ hỗ trợ.

Không cần đặt `tabindex="0"` lên từng heading hoặc đoạn văn chỉ để khiến chúng “được đọc”: như vậy làm Tab dừng ở những nơi không phải điều khiển, khiến điều hướng khó hơn.

### 3.4. Thứ tự phải bảo toàn mối quan hệ có ý nghĩa

Ví dụ xấu:

~~~html
<p>Chọn một phương án rồi xem đáp án.</p>
<p id="dap-an">Đáp án: B.</p>
<h2>Câu hỏi 1</h2>
<p>Phần tử HTML nào biểu thị điều hướng?</p>
~~~

Nếu chủ đích là **đọc câu hỏi trước rồi mới tới đáp án**, thứ tự DOM trên không kể đúng câu chuyện. Di chuyển các nội dung theo thứ tự:

~~~html
<section aria-labelledby="cau-hoi-1">
  <h2 id="cau-hoi-1">Câu hỏi 1</h2>
  <p>Phần tử HTML nào biểu thị điều hướng?</p>
  <p>Chọn một phương án rồi xem đáp án.</p>
  <details>
    <summary>Hiển thị đáp án</summary>
    <p>Đáp án: phần tử nav.</p>
  </details>
</section>
~~~

`<details>` giữ đáp án trong một tương tác có ngữ nghĩa, thay vì dựa vào việc đặt một đoạn đáp án lên vị trí nào đó bằng CSS.

## 4. Thứ tự focus: trình tự người dùng bàn phím đi qua điều khiển

**Keyboard focus** là trạng thái một phần tử nhận tương tác bàn phím, ví dụ ô nhập đang có con trỏ hoặc nút đang nhận Enter/Space.

### 4.1. Những phần tử thường nằm trong chuỗi Tab mặc định

| Phần tử | Thường nhận Tab khi khả dụng? | Ghi chú |
| --- | --- | --- |
| `<a href="/bai">` | Có | Liên kết có `href` hợp lệ. |
| `<a>` không có `href` | Không theo mặc định như một liên kết tương tác | Nên có `href` nếu thực sự điều hướng. |
| `<button>` | Có | Nếu không bị `disabled` và ở trạng thái hiển thị phù hợp. |
| `<input>`, `<select>`, `<textarea>` | Thường có | Có ngoại lệ theo loại, trạng thái và nền tảng. |
| `<summary>` trong `<details>` | Thường có | Có hành vi mở/đóng bằng bàn phím. |
| `<h2>`, `<p>`, `<li>` | Không theo mặc định | Nội dung đọc được nhưng không phải điều khiển Tab. |
| `<div>`, `<span>` | Không theo mặc định | Không tự có chức năng nút/link. |
| `<div tabindex="0">` | Có thể được thêm vào Tab | **Không tự có** hành vi kích hoạt như button. |

Lưu ý: trình duyệt, hệ điều hành và thiết lập bàn phím có thể ảnh hưởng các phần tử nào được Tab dừng; các widget phức tạp như nhóm radio còn dùng phím mũi tên để đổi lựa chọn.

### 4.2. Ví dụ thứ tự focus tự nhiên

~~~html
<nav aria-label="Điều hướng khóa học">
  <a href="/khoa-hoc">Khóa học</a>
  <a href="/bai-tap">Bài tập</a>
  <a href="/ho-tro">Hỗ trợ</a>
</nav>

<main>
  <h1>Đăng ký học HTML</h1>
  <form id="form-dang-ky" action="/dang-ky" method="post">
    <label for="ten">Tên học viên</label>
    <input id="ten" name="hoTen">
    <details>
      <summary>Xem gợi ý</summary>
      <p>Điền họ và tên bạn muốn dùng khi đăng ký.</p>
    </details>
    <button type="submit">Gửi</button>
  </form>
</main>
~~~

Thứ tự Tab thông thường khi trang có các điều khiển hiển thị là:

~~~text
Khóa học → Bài tập → Hỗ trợ → Ô tên → Xem gợi ý → Gửi
~~~

Trong ví dụ này, ô tên và nút Gửi đều nằm **trong** `<form>`; nhờ đó, tên trường có thể tham gia dữ liệu gửi bình thường. `<summary>` của `<details>` là một điểm Tab có hành vi đóng/mở bằng bàn phím mà không cần JavaScript. **Thứ tự focus hợp lý vẫn không thay thế việc kiểm tra dữ liệu ở máy chủ.**

### 4.3. Đi theo chiều ngược

- **Tab:** thường chuyển tới phần tử focusable tiếp theo.
- **Shift+Tab:** thường chuyển tới phần tử focusable trước đó.
- **Enter/Space:** kích hoạt một số điều khiển theo ngữ nghĩa của chúng.
- **Mũi tên:** có vai trò trong các widget như radio group, menu hoặc tab interface khi được triển khai đúng.

Thử cả đi tới và đi lui. Một giao diện có thể có thứ tự Tab tiến hợp lý nhưng khi nội dung động bị xóa hoặc ẩn, focus có thể mất vị trí mà người dùng mong đợi.

### 4.4. Đừng đặt Tab vào mọi nội dung tĩnh

~~~html
<!-- Không cần thiết cho một đoạn văn chỉ để đọc. -->
<p tabindex="0">Đọc hướng dẫn trước khi đăng ký.</p>
~~~

Đoạn văn này trở thành một điểm dừng Tab mới nhưng không có hành động cần thực hiện. Khi lặp hàng chục lần, người dùng bàn phím phải Tab qua nhiều nội dung không tương tác. Nếu mục tiêu là đọc hướng dẫn, dùng HTML có ngữ nghĩa và trình tự đọc hợp lý.

## 5. `tabindex`: ba nhóm giá trị và tác động tới thứ tự focus

`tabindex` là thuộc tính HTML toàn cục, thường dùng để ảnh hưởng khả năng nhận focus và điều hướng bằng bàn phím. Dùng nó **có chủ đích**, không dùng để vá mọi lỗi bố cục.

### 5.1. `tabindex="0"`: tham gia thứ tự Tab

~~~html
<div tabindex="0">
  Vùng có thể nhận focus.
</div>
~~~

Điều này khiến phần tử có thể tham gia thứ tự Tab thông thường trong phạm vi focus navigation phù hợp.

Nhưng **focusable ≠ interactive**. `<div tabindex="0">` không tự thành nút, không tự có tên, vai trò và hành vi Enter/Space như `<button>`.

Nếu muốn một nút, dùng:

~~~html
<button type="button">Mở gợi ý</button>
~~~

**Không** thay `<button>` bằng `<div tabindex="0">` chỉ vì có thể làm nó nhận Tab.

### 5.2. `tabindex="-1"`: focus bằng mã khi cần, không thêm vào chuỗi Tab thường

Ví dụ một tiêu đề cần nhận focus **sau khi ứng dụng chuyển trang bằng JavaScript**:

~~~html
<main>
  <h1 id="tieu-de-trang" tabindex="-1">Bài học đang xem</h1>
  <p>Nội dung mới đã sẵn sàng.</p>
</main>
~~~

~~~js
const tieuDe = document.getElementById("tieu-de-trang");
tieuDe.focus();
~~~

`tabindex="-1"` cho phép phần tử **thường có thể nhận focus qua API** mà **không trở thành một điểm Tab mới** trong điều hướng tuần tự.

Các tình huống có thể phù hợp:

- Đưa focus đến tiêu đề nội dung sau điều hướng phía client.
- Đưa focus vào phần tử mô tả lỗi sau một thao tác cần chuyển ngữ cảnh.
- Cho phép một đích **skip link** nhận focus khi điều hướng tới đó.

**Không** dùng `tabindex="-1"` để cố làm một điều khiển cần Tab biến mất khỏi luồng bàn phím mà vẫn buộc người dùng phải sử dụng nó; làm vậy có thể khiến chức năng không thể truy cập.

### 5.3. `tabindex` dương: ưu tiên trước thứ tự tự nhiên, thường nên tránh

~~~html
<button type="button" tabindex="2">Nút A</button>
<button type="button" tabindex="1">Nút B</button>
<button type="button">Nút C</button>
~~~

Trong một phạm vi điều hướng Tab đơn giản, trình tự có thể là:

~~~text
Nút B (tabindex=1)
  → Nút A (tabindex=2)
  → Nút C (thứ tự tự nhiên)
~~~

Các giá trị dương được ưu tiên theo **thứ tự tăng dần**, trước những phần tử có thứ tự Tab thông thường (bao gồm giá trị `0`). Những phần tử có cùng giá trị dương được sắp theo thứ tự tương đối trong phạm vi điều hướng tương ứng.

Rủi ro:

- Thêm một điều khiển mới phải chỉnh lại nhiều số.
- Thứ tự focus có thể nhảy qua khu vực chưa được đọc.
- CSS responsive thay bố cục nhưng dãy số không tự điều chỉnh.
- Đối với trang có iframe, Shadow DOM hay nhiều vùng tương tác, tự điều khiển thứ tự bằng số rất khó bảo trì.

**Khuyến nghị:** gần như luôn dùng **thứ tự DOM hợp lý**, chỉ thêm `tabindex="0"` hoặc `tabindex="-1"` khi thật sự cần. Tránh các giá trị lớn hơn 0.

### 5.4. Không cần `tabindex="0"` trên phần tử tương tác tự nhiên

~~~html
<!-- Dư thừa: button vốn có thể nhận focus. -->
<button type="button" tabindex="0">Xem bài</button>

<!-- Thông thường chỉ cần: -->
<button type="button">Xem bài</button>
~~~

Tương tự, `<a href="...">`, `<input>` và `<select>` thường đã có xử lý bàn phím thích hợp. Lợi ích của HTML ngữ nghĩa là **không phải tự viết lại** mọi hành vi.

## 6. CSS có thể thay đổi thứ tự nhìn thấy nhưng không tự đổi thứ tự DOM/Tab

Đây là một nguyên nhân phổ biến của trải nghiệm khó dùng với bàn phím.

### 6.1. Flexbox với `order`

~~~html
<nav class="dieu-huong-nguoc" aria-label="Ví dụ CSS reorder">
  <a href="/bai-1">Bài 1</a>
  <a href="/bai-2">Bài 2</a>
  <a href="/bai-3">Bài 3</a>
</nav>
~~~

~~~css
.dieu-huong-nguoc {
  display: flex;
}

.dieu-huong-nguoc a:nth-child(1) { order: 3; }
.dieu-huong-nguoc a:nth-child(2) { order: 1; }
.dieu-huong-nguoc a:nth-child(3) { order: 2; }
~~~

Khi CSS chạy, màn hình có thể hiển thị:

~~~text
Bài 2    Bài 3    Bài 1
~~~

Nhưng thứ tự HTML/DOM vẫn là:

~~~text
Bài 1 → Bài 2 → Bài 3
~~~

Và thứ tự Tab tuần tự mặc định của các liên kết trong ví dụ vẫn theo DOM:

~~~text
Bài 1 → Bài 2 → Bài 3
~~~

Người dùng bàn phím nhìn thấy focus nhảy từ **phải sang trái rồi trở về giữa**, thay vì đi theo trình tự thị giác được trình bày.

### 6.2. Cách sửa ưu tiên: đặt HTML theo thứ tự mong muốn

Nếu muốn thứ tự nghiệp vụ là Bài 2 → Bài 3 → Bài 1, đặt nó **ngay trong DOM**:

~~~html
<nav aria-label="Bài học theo thứ tự ưu tiên">
  <a href="/bai-2">Bài 2</a>
  <a href="/bai-3">Bài 3</a>
  <a href="/bai-1">Bài 1</a>
</nav>
~~~

Sau đó dùng Flexbox để tạo khoảng cách, wrap hoặc căn chỉnh, **không cần đảo thứ tự các mục quan trọng**.

### 6.3. `flex-direction: row-reverse` cũng có rủi ro tương tự

~~~css
.menu {
  display: flex;
  flex-direction: row-reverse;
}
~~~

Quy tắc này đảo **cách đặt các item trên một trục hiển thị**, không đảo thứ tự DOM. Nếu các item tương tác có trình tự có ý nghĩa, thứ tự Tab/đọc vẫn theo DOM có thể trở nên khó hiểu so với bố cục.

**Không nên** dùng `row-reverse` hoặc `column-reverse` để sửa một thứ tự mã nguồn không hợp lý. Tương tự, `direction: rtl` hoặc chế độ viết khác có thể làm đổi hướng nhìn nhưng không phải một cơ chế viết lại trình tự ngữ nghĩa.

### 6.4. CSS Grid có thể tạo cùng vấn đề

~~~html
<div class="bo-cuc-sai">
  <a class="nut-hai" href="/buoc-2">Bước 2</a>
  <a class="nut-mot" href="/buoc-1">Bước 1</a>
  <a class="nut-ba" href="/buoc-3">Bước 3</a>
</div>
~~~

~~~css
.bo-cuc-sai {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
}
.nut-mot { grid-column: 1; grid-row: 1; }
.nut-hai { grid-column: 2; grid-row: 1; }
.nut-ba  { grid-column: 3; grid-row: 1; }
~~~

**Thứ tự nhìn thấy**: Bước 1 → Bước 2 → Bước 3.  
**Thứ tự DOM và Tab thông thường**: Bước 2 → Bước 1 → Bước 3.

Nếu đây là **quy trình ba bước**, thứ tự rất quan trọng; nên sửa HTML thành Bước 1 → Bước 2 → Bước 3 trước khi tạo lưới.

### 6.5. Bố cục nhiều cột không phải lúc nào cũng là lỗi

Ví dụ trang có **nội dung chính** và **thông tin phụ độc lập**:

~~~html
<div class="bo-cuc">
  <main>
    <h1>Học HTML</h1>
    <p>Nội dung chính của bài học.</p>
  </main>

  <aside>
    <h2>Tài liệu tham khảo</h2>
    <p>Thông tin bổ sung độc lập.</p>
  </aside>
</div>
~~~

~~~css
.bo-cuc {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(15rem, 1fr);
  gap: 1rem;
}

@media (max-width: 42rem) {
  .bo-cuc {
    display: block;
  }
}
~~~

Vì phần chính và phần phụ độc lập về nghĩa, một số thứ tự trình bày có thể đều hợp lý. **WCAG không yêu cầu mọi thứ tự đọc, Tab và bố cục phải trùng khớp từng pixel.** Yêu cầu quan trọng là trình tự **bảo toàn ý nghĩa và khả năng thao tác**.

Tuy vậy, khi thiết kế bố cục nhiều cột, nên kiểm tra bằng bàn phím ở **cả desktop và mobile** để bảo đảm focus không nhảy khó hiểu.

### 6.6. Định vị tuyệt đối không sửa trình tự ngữ nghĩa

~~~css
.nut-quan-trong {
  position: absolute;
  top: 0;
  right: 0;
}
~~~

Một nút được đẩy lên đầu màn hình bằng `position: absolute` không tự chuyển lên đầu DOM hoặc trình tự focus. Nếu nút phải xuất hiện trong luồng thao tác trước các nút khác, cân nhắc đặt lại vị trí trong HTML.

## 7. Khi nào các thứ tự **khác nhau** vẫn chấp nhận được?

Đây là điểm cần hiểu đúng để không biến kiểm tra khả năng tiếp cận thành một công thức máy móc.

### 7.1. Thứ tự có ý nghĩa và thứ tự không quyết định ý nghĩa

Các bước làm bài:

~~~html
<ol>
  <li>Đọc đề bài.</li>
  <li>Viết mã HTML.</li>
  <li>Kiểm thử kết quả.</li>
</ol>
~~~

Đảo thành Kiểm thử → Đọc đề → Viết mã sẽ **thay đổi ý nghĩa của quy trình**. Phải giữ thứ tự.

Ngược lại, hai thẻ bài **không phụ thuộc nhau** có thể được đặt ở các cột khác nhau; nếu đọc thẻ bên phải trước thẻ bên trái vẫn hiểu đầy đủ, có thể có hơn một trình tự hợp lý.

### 7.2. WCAG 1.3.2 — Meaningful Sequence

Tiêu chí này (mức A) yêu cầu rằng **khi thứ tự trình bày ảnh hưởng tới ý nghĩa, phải xác định được bằng chương trình ít nhất một thứ tự đọc đúng**.

Điểm cần nhớ:

- Không phải mọi vùng trang đều có **một** thứ tự duy nhất hợp lệ.
- Tuyến tính hóa không được biến một câu chuyện hoặc quy trình thành nội dung gây hiểu sai.
- DOM có ý nghĩa, danh sách có thứ tự, heading và bảng đúng cấu trúc giúp người dùng nhận được trình tự phù hợp.
- Chỉ di chuyển nội dung bằng CSS **không tự bảo đảm** thứ tự đọc đúng.

### 7.3. WCAG 2.4.3 — Focus Order

Tiêu chí này (mức A) yêu cầu rằng **nếu điều hướng focus tuần tự ảnh hưởng tới ý nghĩa hoặc thao tác, các phần tử nhận focus phải theo thứ tự bảo toàn ý nghĩa và khả năng sử dụng**.

Nó **không nói** focus luôn phải đi qua **mọi đoạn văn** hoặc phải bằng đúng thứ tự đọc. Nhưng focus phải đủ hợp lý để người dùng làm việc.

Ví dụ rõ ràng:

~~~text
Chọn gói học
   ↓
Nhập email
   ↓
Xem điều khoản
   ↓
Gửi đăng ký
~~~

Nếu Tab bị ép từ “Gửi đăng ký” quay lại “Chọn gói học” rồi mới tới “Nhập email” mà không có lý do, người dùng có thể mất phương hướng.

### 7.4. Focus và reading order không bắt buộc giống từng bước

Một đoạn giải thích chỉ để đọc **không cần là điểm dừng Tab**. Người dùng trình đọc màn hình có thể đọc nó theo cách duyệt nội dung; người dùng bàn phím có thể Tab trực tiếp tới điều khiển sau đó.

Do đó, kiểm thử cần trả lời **hai câu hỏi riêng**:

1. Nội dung được đọc theo trình tự có ý nghĩa không?
2. Các điều khiển nhận Tab theo trình tự thao tác có ý nghĩa không?

Chỉ khi **cả hai** hợp lý, giao diện mới tránh được các vấn đề thường gặp của việc đảo CSS hoặc chắp vá `tabindex`.

## 8. Những trạng thái nào làm phần tử tham gia hoặc rời khỏi thứ tự focus?

Thứ tự focus không chỉ phụ thuộc vị trí node. Trạng thái của phần tử và ancestor cũng quan trọng.

| Trạng thái | Ảnh hưởng thông thường tới focus/đọc | Lưu ý |
| --- | --- | --- |
| `disabled` trên điều khiển được hỗ trợ | Thường loại điều khiển khỏi thao tác và thứ tự Tab | Không đồng nghĩa với việc tạo thông báo giải thích lý do. |
| `readonly` trên trường hỗ trợ | Thường vẫn có thể nhận focus và đọc giá trị | Không phải `disabled`; thường vẫn tham gia gửi dữ liệu. |
| `hidden` | Nội dung bị ẩn, thường không tham gia trình tự đọc/Tab | Không dùng làm cách chứa nội dung người dùng buộc phải đọc ngay. |
| CSS `display: none` | Không được render, không nằm trong chuỗi Tab thông thường | CSS đổi trạng thái có thể ảnh hưởng focus. |
| CSS `visibility: hidden` | Không hiển thị và không tham gia Tab như nội dung bình thường | Khác với `opacity: 0`. |
| CSS `opacity: 0` | Có thể vẫn nhận focus dù trong suốt | Nguy cơ focus “biến mất” khỏi tầm nhìn. |
| `inert` trên container | Loại vùng khỏi tương tác/focus thường và cây trợ năng | Phù hợp khi vùng phải tạm không tương tác. |
| `aria-hidden="true"` | Ẩn khỏi cây trợ năng | **Không tự ngăn focus bằng bàn phím.** Không đặt trên phần tử focusable hoặc ancestor có hậu duệ focusable. |
| `aria-disabled="true"` | Thông báo trạng thái không khả dụng cho công nghệ hỗ trợ | **Không tự** vô hiệu hóa hành vi, focus hoặc gửi form. |
| `tabindex="-1"` | Loại khỏi Tab tuần tự trong tình huống thông thường | Có thể nhận focus qua script; không ẩn khỏi cây trợ năng. |

### 8.1. `disabled` và `readonly` không tương đương

~~~html
<label for="ma-da-khoa">Mã học viên đã cấp</label>
<input id="ma-da-khoa" name="maHocVien" value="HT-2048" readonly>

<label for="ma-vo-hieu">Trường chưa được hỗ trợ</label>
<input id="ma-vo-hieu" name="maKhac" value="..." disabled>
~~~

Trường `readonly` vẫn có thể được focus để xem/copy giá trị và thường tham gia dữ liệu gửi theo quy tắc. Trường `disabled` thường không nhận focus tuần tự và không được gửi như một điều khiển thành công.

Nếu người dùng cần hiểu **vì sao** một lựa chọn bị khóa, dùng văn bản giải thích thay vì chỉ thay đổi trạng thái.

### 8.2. `aria-hidden` không phải công tắc ẩn focus

~~~html
<!-- Sai: nút vẫn có thể Tab tới, nhưng bị ẩn khỏi cây trợ năng. -->
<div aria-hidden="true">
  <button type="button">Thao tác bí ẩn</button>
</div>
~~~

Khi nút nhận focus nhưng công nghệ hỗ trợ không có tên/đối tượng tương ứng, người dùng có thể gặp trải nghiệm khó hiểu. `aria-hidden="true"` chỉ điều chỉnh việc hiển thị trong cây trợ năng; **nó không thay thế `hidden`, `disabled` hoặc `inert`**.

Nếu cả vùng thực sự chưa được dùng:

~~~html
<section id="khu-chua-mo" hidden>
  <h2>Thông tin bổ sung</h2>
  <button type="button">Thao tác trong vùng bổ sung</button>
</section>
~~~

Khi thích hợp để hiện, bỏ `hidden`. Đừng vừa ẩn vùng vừa để focus bên trong vùng đó.

### 8.3. `inert` cho vùng tạm không tương tác

~~~html
<div id="nen-ung-dung" inert>
  <a href="/trang-chu">Trang chủ</a>
  <button type="button">Gửi</button>
</div>
~~~

Vùng được đánh dấu `inert` không nên nhận tương tác bàn phím thông thường hoặc bị công nghệ hỗ trợ đọc như nội dung đang hoạt động. Đây là tính năng HTML phù hợp khi vùng phải tạm không tương tác, ví dụ nội dung nền phía sau một modal — nhưng không nên tự gắn `inert` cho cả trang mà không có kế hoạch bật lại.

**Lưu ý:** modal được mở bằng `<dialog>.showModal()` có cơ chế xử lý tính không tương tác của nội dung ngoài hộp thoại ở mức trình duyệt. Không cần tự tạo bẫy focus bằng hàng loạt `tabindex` dương.

### 8.4. `tabindex="-1"` trên container không vô hiệu hóa các nút con

~~~html
<section tabindex="-1">
  <h2>Vùng ví dụ</h2>
  <button type="button">Vẫn có thể nhận Tab</button>
</section>
~~~

Việc đặt `tabindex="-1"` trên `section` **không** khiến tất cả nút bên trong bị loại khỏi chuỗi Tab. Nếu cần ẩn hoặc ngăn tương tác cả vùng, sử dụng cơ chế phù hợp như `hidden` hoặc `inert` và đồng bộ với trạng thái hiển thị.

## 9. Thiết kế thứ tự focus cho biểu mẫu

Biểu mẫu là nơi thứ tự thao tác ảnh hưởng trực tiếp tới việc hoàn thành nhiệm vụ.

### 9.1. Hướng dẫn phải xuất hiện trước điều khiển cần dùng

~~~html
<form action="/dang-ky-hoc" method="post">
  <fieldset>
    <legend>Thông tin đăng ký</legend>

    <label for="email-hoc">Email</label>
    <p id="goi-y-email">
      Nhập email bạn đang sử dụng để nhận phản hồi.
    </p>
    <input
      id="email-hoc"
      name="email"
      type="email"
      autocomplete="email"
      aria-describedby="goi-y-email"
      required>

    <label for="ngay-hoc">Ngày bắt đầu</label>
    <input
      id="ngay-hoc"
      name="ngayBatDau"
      type="date"
      required>
  </fieldset>

  <button type="submit">Gửi đăng ký</button>
</form>
~~~

Trình tự DOM đưa:

1. Câu hỏi của nhóm (`legend`).
2. Tên trường Email và hướng dẫn.
3. Ô Email.
4. Tên trường Ngày bắt đầu.
5. Ô ngày.
6. Nút Gửi.

Người dùng Tab thường tới Email → Ngày → Gửi. Khi có thông báo lỗi, cần mô tả lỗi gắn với trường và bảo đảm người dùng biết cách sửa.

### 9.2. Đừng đặt nhãn sai thứ tự chỉ vì CSS đặt nó đẹp

Mã không tốt:

~~~html
<input id="ma" name="ma">
<label for="ma">Mã học viên</label>
~~~

Có thể dùng CSS đặt label “trông như ở trên”, nhưng trình tự DOM vẫn là input trước rồi mới label. Trong nhiều trường hợp người dùng công nghệ hỗ trợ vẫn nhận được accessible name nhờ `for`, nhưng cấu trúc đọc trực tiếp không phải tối ưu khi hướng dẫn chỉ xuất hiện sau trường.

Ưu tiên:

~~~html
<label for="ma">Mã học viên</label>
<input id="ma" name="ma">
~~~

Và dùng CSS thông thường để tạo khoảng cách, không cần đảo hai nút bằng Grid/Flexbox.

### 9.3. Focus khi biểu mẫu có lỗi

Nếu máy chủ trả về lỗi và render lại trang:

~~~html
<label for="email-loi">Email</label>
<p id="mo-ta-email">Nhập email bạn có thể nhận thư.</p>
<p id="loi-email">Email chưa đúng định dạng; hãy kiểm tra lại.</p>
<input
  id="email-loi"
  name="email"
  type="email"
  aria-describedby="mo-ta-email loi-email"
  aria-invalid="true"
  value="sai-email">
~~~

Hướng dẫn và lỗi nằm gần trường, có thể được tham chiếu bằng `aria-describedby`. Nếu ứng dụng điều hướng client-side hoặc hiển thị lỗi động, có thể đưa focus tới **tóm tắt lỗi** hoặc **trường lỗi đầu tiên** khi phù hợp, nhưng cần:

- Không tự di chuyển focus bất ngờ trong lúc người dùng đang gõ.
- Không xóa mọi giá trị họ đã nhập.
- Không đặt `tabindex="1"` để “đưa lỗi lên đầu”.
- Cung cấp thông báo bằng chữ và xác định lại vị trí focus sau khi render.

**Quan trọng:** ví dụ trên là trạng thái lỗi minh họa. Trong ứng dụng thật, giá trị do người dùng nhập phải được escape an toàn theo ngữ cảnh HTML trước khi đưa lại vào `value`.

### 9.4. Có dùng Tab để tới từng nhãn không?

Không. `<label>` không cần nhận Tab theo mặc định. Liên kết giữa `label` và trường thông qua `for`/`id` giúp tên trường được công bố cùng điều khiển khi focus tới nó.

Thêm `tabindex="0"` vào label thường tạo một điểm dừng không cần thiết và làm luồng Tab dài ra.

## 10. Liên kết bỏ qua nội dung lặp (*skip link*) và trình tự đầu trang

Một trang có logo, menu và nhiều liên kết ở đầu. Người dùng Tab qua hàng chục liên kết điều hướng trước khi tới nội dung chính có thể rất mất công.

### 10.1. Cấu trúc đơn giản

~~~html
<a class="bo-qua" href="#noi-dung-chinh">
  Bỏ qua điều hướng, tới nội dung chính
</a>

<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/khoa-hoc">Khóa học</a>
    <a href="/ho-tro">Hỗ trợ</a>
  </nav>
</header>

<main id="noi-dung-chinh" tabindex="-1">
  <h1>Học HTML</h1>
  <p>Nội dung chính bắt đầu ở đây.</p>
</main>
~~~

Khi người dùng kích hoạt liên kết, trình duyệt chuyển tới fragment target `#noi-dung-chinh`. `tabindex="-1"` trên main có thể giúp đích nhận focus theo cơ chế điều hướng/focus phù hợp, nhưng không làm main trở thành một điểm Tab thường.

**Cần kiểm thử thực tế:** hành vi cuộn và chuyển focus khi kích hoạt liên kết fragment có thể khác giữa trình duyệt và công nghệ hỗ trợ; không chỉ kiểm tra xem trang đã cuộn đúng hay chưa.

### 10.2. Chỉ hiện skip link khi nhận focus bằng bàn phím

~~~css
.bo-qua {
  position: absolute;
  left: -10000px;
  top: 0;
}

.bo-qua:focus {
  position: static;
}
~~~

Khi CSS chạy, liên kết có thể xuất hiện rõ khi nhận focus. Khi CSS không tải, liên kết vẫn là **một liên kết HTML thật** và có thể hiển thị bình thường. Không dùng `display:none` cho skip link ở trạng thái không focus, vì nó có thể bị loại khỏi thứ tự Tab.

### 10.3. Mối quan hệ với WCAG 2.4.1

Skip link là một trong những cách hỗ trợ người dùng **bỏ qua khối nội dung lặp**. Nó không thay thế việc tổ chức trang bằng landmarks `<nav>`, `<main>`, `<header>` hoặc headings có ý nghĩa.

## 11. Nội dung động: focus phải được thiết kế theo ngữ cảnh

Khi JavaScript thêm, ẩn, xóa hoặc thay thế nội dung, DOM thay đổi. Focus không tự biết đâu là vị trí “hợp lý nhất” trong mọi nghiệp vụ.

### 11.1. Thêm kết quả **sau** nút “Xem thêm”

~~~html
<section aria-labelledby="bai-bo-sung-heading">
  <h2 id="bai-bo-sung-heading">Bài học bổ sung</h2>

  <button id="xem-them" type="button">
    Xem thêm bài học
  </button>

  <p id="trang-thai-them" role="status"></p>
  <ul id="danh-sach-them"></ul>
</section>
~~~

~~~js
const button = document.getElementById("xem-them");
const danhSach = document.getElementById("danh-sach-them");
const status = document.getElementById("trang-thai-them");

button.addEventListener("click", () => {
  const li = document.createElement("li");
  const link = document.createElement("a");

  link.href = "/bai-hoc/html-ngu-nghia";
  link.textContent = "HTML ngữ nghĩa";
  li.append(link);
  danhSach.append(li);

  status.textContent = "Đã thêm một bài học phía dưới nút.";
  button.disabled = true;
});
~~~

Điểm tốt của ví dụ:

- Nội dung mới được tạo **sau nút kích hoạt**, nên hướng Tab tiếp theo có thể dẫn tới liên kết vừa thêm theo trình tự DOM.
- Vùng `role="status"` thông báo ngắn rằng nội dung đã thay đổi.
- Không đẩy focus sang phần tử bất kỳ chỉ vì nó mới xuất hiện.

**Lưu ý nâng cao:** ví dụ vô hiệu hóa nút sau khi thêm một lần. Việc vô hiệu hóa **chính phần tử đang giữ focus** có thể làm focus thay đổi tùy trình duyệt. Trong ứng dụng thật, cần quản lý trạng thái focus sau thao tác: chẳng hạn giữ nút ở trạng thái khả dụng với nhãn mới, thay bằng văn bản thông báo rồi đưa focus tới phần tử phù hợp, hoặc kiểm tra hành vi trên nền tảng mục tiêu. Không được giả định focus luôn ở nguyên trên nút `disabled`.

### 11.2. Tại sao thêm nội dung **trước** vị trí focus lại khó?

Giả sử nút “Xem thêm” nằm **sau cùng một danh sách**. Khi người dùng nhấn nút, ứng dụng append thêm nhiều liên kết **vào cuối danh sách phía trên nút**. Khi đó:

~~~text
DOM trước:
  Link A → Link B → [Nút Xem thêm]

DOM sau:
  Link A → Link B → Link C mới → Link D mới → [Nút Xem thêm]
                                              ^ focus hiện tại
~~~

Người dùng tiếp tục nhấn Tab từ nút có thể **bỏ qua Link C/D** vì chúng được thêm vào **trước** vị trí focus hiện tại.

Giải pháp tùy ngữ cảnh:

- Đặt vùng nội dung bổ sung **sau nút**, nếu cấu trúc và ngữ nghĩa phù hợp.
- Cung cấp một liên kết hoặc nút điều hướng tới kết quả mới.
- Trong một số luồng, đưa focus tới mục đầu của phần mới với thông báo rõ; nhưng tránh chuyển focus đột ngột không có lý do.

Không có một quy tắc “mọi lần thêm DOM phải focus phần tử vừa thêm”.

### 11.3. Điều hướng client-side

Khi ứng dụng thay toàn bộ nội dung chính nhưng URL có thể đổi mà trang không tải lại, focus đôi khi vẫn ở nút điều hướng cũ. Người dùng có thể không nhận ra nội dung mới.

Một chiến lược phù hợp:

1. Cập nhật nội dung `<main>`.
2. Cập nhật tiêu đề tài liệu `document.title` khi ngữ cảnh trang đổi.
3. Đặt `tabindex="-1"` trên heading hoặc main target.
4. Đưa focus tới heading/main theo cách có chủ đích, không làm người dùng mất kiểm soát.
5. Kiểm tra trạng thái đọc và focus với công nghệ hỗ trợ.

Không đơn giản gán `tabindex="1"` cho heading mới.

### 11.4. Xóa phần tử đang nhận focus

~~~js
const dangFocus = document.activeElement;
console.log(dangFocus);
~~~

Nếu đoạn mã xóa chính nút hoặc trường đang nhận focus, trình duyệt có thể chuyển focus về `body` hoặc vị trí ít hữu ích khác. Hãy xác định một **đích focus hợp lý** trước/sau khi thay đổi, ví dụ nút mở lại vùng, heading kết quả hoặc điều khiển tiếp theo trong quy trình.

### 11.5. Thứ tự DOM khi mở rộng nội dung tương tác

Một disclosure đơn giản có thể dùng HTML gốc:

~~~html
<details>
  <summary>Xem hướng dẫn làm bài</summary>
  <p>Đọc yêu cầu, viết mã HTML rồi kiểm thử.</p>
  <a href="/vi-du">Xem ví dụ</a>
</details>
~~~

Trình duyệt quản lý hành vi mở/đóng của `<details>` và cách nội dung bên trong xuất hiện. Đây thường là lựa chọn đơn giản hơn tự xây `<div>` với hàng loạt `tabindex`, xử lý phím và trạng thái ARIA.

## 12. Hộp thoại: phạm vi focus thay đổi theo trạng thái

Hộp thoại là ví dụ quan trọng vì người dùng cần thao tác trong một **ngữ cảnh riêng** rồi quay về trang.

### 12.1. Dùng `<dialog>` với API modal

~~~html
<button id="mo-hop-thoai" type="button">Xem thông báo</button>

<dialog id="hop-thoai">
  <h2>Thông báo đăng ký</h2>
  <p>Bạn có thể tiếp tục nhập thông tin ở biểu mẫu.</p>
  <button id="dong-hop-thoai" type="button">Đóng</button>
</dialog>
~~~

~~~js
const mo = document.getElementById("mo-hop-thoai");
const dialog = document.getElementById("hop-thoai");
const dong = document.getElementById("dong-hop-thoai");

mo.addEventListener("click", () => {
  dialog.showModal();
});

dong.addEventListener("click", () => {
  dialog.close();
});

dialog.addEventListener("close", () => {
  // Trả focus về ngữ cảnh đã kích hoạt hộp thoại.
  mo.focus();
});
~~~

Khi được mở bằng `showModal()`, phần tử `<dialog>` được trình duyệt xử lý như hộp thoại modal, với cơ chế tương tác và giới hạn focus phù hợp. Khi đóng, người dùng cần được đưa về một vị trí hợp lý, thường là nút đã mở hộp thoại.

**Giới hạn ví dụ:** nút mở chỉ hoạt động khi JavaScript chạy. Nếu thông tin trong dialog là **thông tin bắt buộc**, đừng đặt nó **duy nhất** trong dialog mà không có phương án đọc khi script lỗi. Với nội dung không bắt buộc, có thể dùng `<details>` để hoạt động không cần script.

### 12.2. Không tự tạo “focus trap” bằng `tabindex` dương

Cố đặt `tabindex="1"` cho nút Đóng và `tabindex="2"` cho phần còn lại không tạo một hệ thống modal đúng. Focus còn liên quan tới:

- Phần tử nào được mở và hiển thị.
- Những phần tử nào ở ngoài modal phải tạm không tương tác.
- Nơi focus bắt đầu và quay lại sau khi đóng.
- Điều hướng bằng Tab/Shift+Tab và phím Escape theo ngữ cảnh.

Ưu tiên cơ chế HTML native khi đáp ứng nhu cầu; nếu xây dialog tùy biến thì cần thiết kế theo mẫu tương tác có khả năng tiếp cận.

### 12.3. Không để focus ở một phần tử vừa bị ẩn

Nếu đóng popup bằng cách đặt `hidden` hoặc `display:none` nhưng không xử lý focus, phần tử đang nhận focus có thể biến mất khỏi giao diện. Kết quả Tab tiếp theo khó dự đoán.

Trước/sau thao tác đóng, xác định **nút kích hoạt hoặc điều khiển kế tiếp** để trả focus, rồi kiểm thử trên trình duyệt mục tiêu.

## 13. Thứ tự đọc trong bảng, danh sách và nội dung nhiều cột

### 13.1. Danh sách có thứ tự phải được viết đúng cấu trúc

~~~html
<ol>
  <li>Đăng nhập.</li>
  <li>Mở trang bài tập.</li>
  <li>Nộp tệp HTML.</li>
</ol>
~~~

Thứ tự của ba mục làm thay đổi ý nghĩa quy trình. Nếu CSS đảo mục 3 lên đầu nhưng DOM vẫn bắt đầu bằng mục 1, người dùng có thể gặp **hai trình tự trái nhau**.

Ngược lại, danh sách các tài liệu tham khảo độc lập có thể không cần một trình tự tuyệt đối, miễn là mỗi mục vẫn đủ ngữ cảnh.

### 13.2. Bảng phải có dữ liệu và tiêu đề hàng/cột đúng quan hệ

~~~html
<table>
  <caption>Tiến độ hoàn thành bài tập</caption>
  <thead>
    <tr>
      <th scope="col">Bài tập</th>
      <th scope="col">Trạng thái</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc trang</th>
      <td>Đã hoàn thành</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>Đang thực hiện</td>
    </tr>
  </tbody>
</table>
~~~

Thẻ `<th>`, `scope` và `<caption>` giúp công nghệ hỗ trợ xác định mối quan hệ của dữ liệu. Đừng dùng một bảng bố cục giả có thứ tự đọc không hợp lý rồi mong trình đọc màn hình “đọc theo cột như mắt nhìn”.

### 13.3. Văn bản chỉ nằm trong CSS không đáng tin để mang ý nghĩa bắt buộc

~~~css
.buoc::before {
  content: "Bước quan trọng: ";
}
~~~

Trình duyệt và công nghệ hỗ trợ có thể xử lý nội dung sinh từ CSS khác nhau. Nếu cụm “Bước quan trọng” ảnh hưởng ý nghĩa hoặc thứ tự, đặt nó trong HTML:

~~~html
<p class="buoc">
  <strong>Bước quan trọng:</strong>
  Kiểm tra thông tin trước khi gửi.
</p>
~~~

CSS nên điều khiển trình bày chứ không là **nguồn duy nhất** cung cấp thông tin thiết yếu.

## 14. Ví dụ hoàn chỉnh: một trang HTML có thứ tự đọc và focus hợp lý

Ví dụ này kết hợp:

- **Skip link** ở đầu trang.
- Điều hướng và nội dung chính có ngữ nghĩa.
- Bố cục hai cột bằng Grid **không đảo DOM**.
- Một biểu mẫu với nhãn, hướng dẫn, nhóm trường và nút Gửi theo thứ tự hợp lý.
- FAQ dùng `<details>` nên hoạt động **không cần JavaScript**.
- Một nút “Xem thêm bài học” với khu nội dung thêm **sau vị trí nút**, để thứ tự Tab còn hợp lý.
- CSS `:focus-visible` không xóa outline mặc định một cách mù quáng.
- Nội dung thiết yếu vẫn có sẵn ngay trong HTML khi tài nguyên bổ trợ không tải.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description"
          content="Minh họa thứ tự đọc, DOM và focus trong trang học HTML.">
    <title>Đăng ký và học HTML dễ tiếp cận</title>
    <style>
      body {
        margin: 0;
        line-height: 1.6;
        font-family: system-ui, sans-serif;
      }

      .bo-qua {
        position: absolute;
        left: -10000px;
        top: 0;
      }

      .bo-qua:focus {
        position: static;
        display: inline-block;
        padding: 0.75rem;
      }

      header, footer {
        padding: 1rem;
      }

      nav ul {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
        list-style: none;
        padding: 0;
      }

      .bo-cuc {
        display: grid;
        grid-template-columns: minmax(0, 2fr) minmax(15rem, 1fr);
        gap: 1.5rem;
        max-width: 72rem;
        margin-inline: auto;
        padding: 1rem;
      }

      label {
        display: block;
        margin-block-start: 0.75rem;
      }

      input, button {
        max-width: 100%;
        font: inherit;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }

      @media (max-width: 44rem) {
        .bo-cuc {
          display: block;
        }
      }
    </style>
  </head>

  <body>
    <a class="bo-qua" href="#noi-dung-chinh">
      Bỏ qua điều hướng, tới nội dung chính
    </a>

    <header>
      <p>Nền tảng học HTML</p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="/">Trang chủ</a></li>
          <li><a href="/bai-hoc">Bài học</a></li>
          <li><a href="/ho-tro">Hỗ trợ</a></li>
        </ul>
      </nav>
    </header>

    <div class="bo-cuc">
      <main id="noi-dung-chinh" tabindex="-1">
        <h1>Đăng ký học HTML</h1>
        <p>
          Đọc yêu cầu rồi điền thông tin.
          Bạn có thể dùng bàn phím để thao tác.
        </p>

        <section aria-labelledby="danh-sach-heading">
          <h2 id="danh-sach-heading">Bài học đang có</h2>
          <ul>
            <li>
              <a href="/bai-hoc/nen-tang">Nền tảng HTML</a>
            </li>
            <li>
              <a href="/bai-hoc/lien-ket">Liên kết HTML</a>
            </li>
          </ul>

          <button id="xem-them" type="button">
            Xem thêm bài học
          </button>

          <p id="thong-bao-them" role="status"></p>
          <ul id="ds-them"></ul>
        </section>

        <section aria-labelledby="dang-ky-heading">
          <h2 id="dang-ky-heading">Thông tin đăng ký</h2>

          <form action="/dang-ky" method="post">
            <fieldset>
              <legend>Thông tin học viên</legend>

              <label for="ten-hv">Họ và tên (bắt buộc)</label>
              <input
                id="ten-hv"
                name="hoTen"
                type="text"
                autocomplete="name"
                required>

              <label for="email-hv">Email (bắt buộc)</label>
              <p id="goi-y-email">
                Hệ thống dùng email này để phản hồi đăng ký.
              </p>
              <input
                id="email-hv"
                name="email"
                type="email"
                autocomplete="email"
                aria-describedby="goi-y-email"
                required>
            </fieldset>

            <button type="submit">Gửi đăng ký</button>
          </form>
        </section>

        <section aria-labelledby="huong-dan-heading">
          <h2 id="huong-dan-heading">Câu hỏi thường gặp</h2>
          <details>
            <summary>Tôi có thể học bằng bàn phím không?</summary>
            <p>
              Bạn có thể dùng Tab để tới các điều khiển.
              Hãy dùng Enter hoặc Space theo loại điều khiển.
            </p>
          </details>
        </section>
      </main>

      <aside aria-labelledby="tai-lieu-heading">
        <h2 id="tai-lieu-heading">Tài liệu bổ sung</h2>
        <p>Nội dung phụ không ngắt trình tự làm biểu mẫu.</p>
        <a href="/huong-dan">Xem hướng dẫn</a>
      </aside>
    </div>

    <footer>
      <p>Thông tin tổng quát về khóa học HTML.</p>
    </footer>

    <script>
      const button = document.getElementById("xem-them");
      const danhSach = document.getElementById("ds-them");
      const status = document.getElementById("thong-bao-them");

      button.addEventListener("click", () => {
        // aria-disabled không tự ngăn click/Enter/Space.
        if (button.getAttribute("aria-disabled") === "true") return;

        const li = document.createElement("li");
        const link = document.createElement("a");

        link.href = "/bai-hoc/bieu-mau";
        link.textContent = "Biểu mẫu HTML";
        li.append(link);
        danhSach.append(li);

        status.textContent =
          "Đã thêm liên kết Biểu mẫu HTML ở phía dưới.";

        // Giữ nút trong trình tự focus; tránh vô hiệu hóa
        // ngay phần tử đang nhận focus.
        button.textContent = "Đã hiển thị thêm bài học";
        button.setAttribute("aria-disabled", "true");
      });
    </script>
  </body>
</html>
~~~

### 14.1. Đọc theo DOM của ví dụ

Một trình tự nội dung hợp lý:

~~~text
Skip link
  → Header và điều hướng
  → Tiêu đề Đăng ký học HTML
  → Lời giới thiệu
  → Danh sách bài học
  → Phần Đăng ký và các trường theo thứ tự
  → FAQ
  → Tài liệu bổ sung
  → Footer
~~~

CSS Grid tạo hai cột **không phải để đảo** các phần này. Khi màn hình nhỏ, CSS chuyển sang dạng khối nhưng thứ tự DOM không đổi.

### 14.2. Luồng Tab trong trạng thái ban đầu

Một phần đường Tab điển hình (có thể khác đôi chút theo nền tảng):

~~~text
Skip link
  → Trang chủ
  → Bài học
  → Hỗ trợ
  → Nền tảng HTML
  → Liên kết HTML
  → Xem thêm bài học
  → Họ và tên
  → Email
  → Gửi đăng ký
  → Summary câu hỏi thường gặp
  → Xem hướng dẫn
~~~

Sau khi nhấn “Xem thêm bài học”, liên kết mới được chèn **bên dưới nút**, nên từ vị trí nút người dùng có thể Tab tới liên kết mới trước khi tới biểu mẫu. Không cần `tabindex` dương.

### 14.3. Một lưu ý thực hành về `aria-disabled`

Trong ví dụ, `aria-disabled="true"` thông báo thao tác không còn khả dụng **nhưng vẫn giữ nút trong thứ tự Tab**. Thuộc tính này **không tự vô hiệu hóa click/keyboard activation**, vì thế handler kiểm tra trạng thái **ngay ở đầu** và không thêm liên kết lặp. Đây là khác biệt có chủ đích so với `button.disabled = true`, vốn thường loại nút khỏi thứ tự Tab và có thể khiến focus đang ở nút chuyển sang chỗ khác.

Trong ứng dụng thật, cũng có thể thay nút bằng một đoạn thông báo hoặc điều hướng tới các kết quả mới. Nếu không có lợi ích rõ ràng từ việc giữ một nút không còn thao tác trong Tab, hãy cân nhắc phương án đơn giản hơn; nếu giữ `aria-disabled`, cần cung cấp cách trình bày trực quan dễ nhận biết và đảm bảo hành động thực sự bị chặn.

### 14.4. Khi CSS hoặc JavaScript lỗi

- **CSS lỗi:** headings, danh sách, form và links vẫn là HTML theo thứ tự có ý nghĩa.
- **JavaScript lỗi:** danh sách hai bài đầu tiên, form, FAQ và điều hướng vẫn hoạt động theo cơ chế HTML. Chỉ chức năng “Xem thêm” không hoạt động; đây là phần tăng cường.
- **Máy chủ không có endpoint:** nút submit vẫn tạo yêu cầu khi form hợp lệ, nhưng **không có bảo đảm đăng ký thành công**. Các URL `/dang-ky`, `/bai-hoc/...` chỉ là đường dẫn minh họa, phải được máy chủ thực sự hỗ trợ.

Nếu “Xem thêm bài học” là chức năng bắt buộc, không nên chỉ có một nút phụ thuộc JavaScript; cần đường dẫn HTML tới danh sách đầy đủ hoặc giải pháp render từ máy chủ.

## 15. Kiểm thử thứ tự thực tế bằng trình duyệt

### 15.1. Bài kiểm tra Tab không cần công cụ đặc biệt

1. Tải trang từ đầu, **không dùng chuột**.
2. Nhấn Tab từng lần và ghi lại tên điều khiển đang nhận focus.
3. Quan sát **vòng focus** có nhìn thấy không và có nhảy bất ngờ giữa các cột không.
4. Nhấn Shift+Tab để đi ngược; xem có bị mắc kẹt hoặc mất focus không.
5. Thử Enter/Space với button, `<summary>` và các điều khiển phù hợp.
6. Thử skip link để tới nội dung chính.
7. Mở/đóng một vùng tương tác rồi kiểm tra focus.
8. Thử gửi form thiếu dữ liệu; xác nhận thông báo lỗi có thể hiểu và focus hợp lý.
9. Thu nhỏ màn hình đến kích thước điện thoại; kiểm tra lại thứ tự Tab.
10. Phóng to tới mức cao theo nhu cầu người dùng; xác nhận focus không bị khuất dưới header cố định.

### 15.2. Kiểm tra đọc nội dung

1. Duyệt trang theo trình tự đọc với trình đọc màn hình có sẵn.
2. Dùng lệnh chuyển tới heading, landmark, danh sách và biểu mẫu.
3. Kiểm tra mô tả trường có được công bố đúng sau nhãn không.
4. Kiểm tra thứ tự các bước và các bảng có bảo toàn mối quan hệ ý nghĩa không.
5. So sánh với trạng thái **không CSS**.
6. Kiểm tra nội dung bị ẩn không vô tình còn nhận Tab hoặc không bị `aria-hidden` sai.

Một số lựa chọn công cụ:

- Windows: NVDA với Firefox hoặc Chrome/Edge, tùy môi trường kiểm thử.
- macOS/iOS: VoiceOver với Safari.
- Android: TalkBack với trình duyệt được hỗ trợ.

**Không giả định** chỉ thử một bộ trình duyệt + trình đọc màn hình sẽ phát hiện mọi vấn đề. Tối thiểu cần kết hợp đọc nội dung, Tab, kiểm thử trên bố cục và rà DOM.

### 15.3. Dùng DevTools để xem focus thật

Trong Console:

~~~js
// Xem phần tử đang nhận focus:
console.log(document.activeElement);

// Quan sát những lần focus đổi trong phạm vi document:
document.addEventListener("focusin", (event) => {
  console.log("FOCUS:", event.target);
});
~~~

Sau đó nhấn Tab và Shift+Tab. Nhật ký `focusin` giúp thấy thứ tự **thực sự** thay vì suy đoán từ CSS.

Đoạn trên chỉ có tác dụng trên document hiện tại. Khi có iframe hoặc Shadow DOM, `document.activeElement` có thể là host/iframe thay vì phần tử sâu bên trong; cần kiểm tra đúng ngữ cảnh.

### 15.4. Danh sách phần tử focusable từ selector chỉ là xấp xỉ

~~~js
const ungVien = document.querySelectorAll(
  'a[href], button, input, select, textarea, summary, [tabindex]'
);

console.log([...ungVien].map((element) => ({
  tag: element.tagName,
  text: element.textContent.trim().slice(0, 30),
  tabindex: element.getAttribute("tabindex")
})));
~~~

**Đừng dùng kết quả selector này làm “thứ tự Tab chính xác”**. Nó có thể bao gồm phần tử:

- Bị `disabled`, `hidden`, `inert` hoặc ancestor không hiển thị.
- Có `tabindex="-1"` và không nằm trong Tab thông thường.
- Thuộc widget có cơ chế bàn phím riêng.
- Nằm trong ngữ cảnh không hoạt động.

Để xác minh, cần **nhấn Tab thật**, xem trạng thái render, accessibility tree và event focus.

### 15.5. Kiểm tra Accessibility Tree

DevTools của nhiều trình duyệt cung cấp panel **Accessibility**. Hãy kiểm tra:

- Tên truy cập của liên kết/nút/trường.
- Vai trò landmark, heading, danh sách, form control.
- Phần tử bị ẩn khỏi cây trợ năng.
- Cấu trúc và thứ tự đọc được công nghệ hỗ trợ nhận diện.

DOM tree và Accessibility Tree **có liên quan nhưng không đồng nhất**; việc một phần tử tồn tại trong DOM không bảo đảm nó sẽ được công bố cho người dùng công nghệ hỗ trợ ở mọi trạng thái.

## 16. Ma trận kiểm thử

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| ACC-01 | HTML có heading, đoạn văn, link | Thứ tự đọc đi qua nội dung có ý nghĩa; Tab chủ yếu dừng ở link. |
| ACC-02 | Form có label trước input | Tên trường và hướng dẫn rõ; Tab qua input theo trình tự làm việc. |
| ACC-03 | Flex `order` đảo các liên kết | Visual đổi nhưng DOM/Tab thông thường không đổi; phát hiện nguy cơ nhảy focus. |
| ACC-04 | Grid đặt bước 2 nhìn trước bước 1 | Kiểm tra lại DOM và trình tự thao tác; không dùng bố cục để vá quy trình sai. |
| ACC-05 | `tabindex="0"` trên `div` | Có thể thêm điểm Tab, nhưng không tự có hành vi như button. |
| ACC-06 | `tabindex="-1"` trên heading | Có thể focus bằng script, không tạo điểm Tab tuần tự. |
| ACC-07 | Hai nút có `tabindex="1"` và `"2"` | Nút dương có thể được Tab trước nhóm tự nhiên theo thứ tự số. |
| ACC-08 | Nút `disabled` | Thường không nhận Tab và không kích hoạt. |
| ACC-09 | Input `readonly` | Vẫn có thể nhận focus để xem dữ liệu. |
| ACC-10 | Vùng `hidden` chứa nút | Nút không tham gia luồng Tab khi vùng còn ẩn. |
| ACC-11 | Vùng `aria-hidden="true"` chứa nút | Phát hiện cấu hình nguy hiểm: nút có thể Tab nhưng ẩn khỏi cây trợ năng. |
| ACC-12 | Vùng `inert` | Không nhận tương tác/focus thông thường khi inert. |
| ACC-13 | Bật `opacity:0` cho nút | Nút có thể vẫn nhận focus dù không nhìn thấy. |
| ACC-14 | Trang có skip link | Người dùng có thể bỏ qua menu và tới nội dung chính, focus/scroll đúng. |
| ACC-15 | Mở modal bằng `showModal()` | Focus chuyển vào ngữ cảnh dialog; nội dung nền không nhận tương tác như thường. |
| ACC-16 | Đóng modal | Focus được phục hồi tới vị trí hợp lý. |
| ACC-17 | Thêm link mới phía sau nút “Xem thêm” | Người dùng nhận thông báo và có thể Tab tới link mới. |
| ACC-18 | Thêm link phía trước vị trí focus hiện tại | Nhận biết nguy cơ người dùng Tab tiếp bỏ lỡ link mới. |
| ACC-19 | Xóa node đang được focus | Ứng dụng cần xác định đích focus tiếp theo có nghĩa. |
| ACC-20 | CSS bị chặn | HTML vẫn đọc đúng trình tự và giữ các chức năng nền tảng. |
| ACC-21 | JavaScript bị chặn | Nội dung và biểu mẫu cốt lõi vẫn có mặt trong HTML. |
| ACC-22 | Màn hình hẹp/zoom lớn | Thứ tự thao tác vẫn hợp lý; focus không bị khuất. |
| ACC-23 | Duyệt bằng trình đọc màn hình | Heading, landmarks, danh sách và nội dung được đọc có nghĩa. |
| ACC-24 | Form có thông báo lỗi | Lỗi gần trường, có lời hướng dẫn và thứ tự focus cho phép sửa. |

Các kết luận trên là **kỳ vọng thiết kế** trong ngữ cảnh chuẩn. Với widget phức tạp, Shadow DOM, môi trường trình duyệt đặc thù hoặc nội dung động, cần kiểm thử thực tế thay vì suy ra mọi thứ chỉ từ thuộc tính.

## 17. Những lỗi thường gặp và cách sửa

### Lỗi A — Dùng CSS `order` để sửa thứ tự nội dung sai

~~~html
<div class="cac-buoc">
  <a class="b2" href="/buoc-2">Bước 2</a>
  <a class="b1" href="/buoc-1">Bước 1</a>
</div>
~~~

~~~css
.cac-buoc { display: flex; }
.b1 { order: 1; }
.b2 { order: 2; }
~~~

Nếu Bước 1 phải đi trước Bước 2, sửa thứ tự **trong HTML**, không chỉ CSS.

### Lỗi B — Đánh số `tabindex` dương cho mọi nút

~~~html
<button tabindex="3">Một</button>
<button tabindex="1">Hai</button>
<button tabindex="2">Ba</button>
~~~

Điều này khiến thứ tự Tab phụ thuộc vào các con số và khó bảo trì. Sửa bằng cách đặt lại DOM và bỏ `tabindex` không cần thiết.

### Lỗi C — Dùng `div tabindex="0"` thay nút thật

~~~html
<div tabindex="0" onclick="moGoiY()">Xem gợi ý</div>
~~~

Phần tử này có thể nhận focus nhưng chưa có hành vi kích hoạt bằng bàn phím như button. Sửa:

~~~html
<button type="button">Xem gợi ý</button>
~~~

Khi cần tương tác, gắn logic click theo cách phù hợp cho button; sự kiện click của button native có cơ chế hỗ trợ bàn phím.

### Lỗi D — Đặt `aria-hidden="true"` lên container vẫn có nút

~~~html
<section aria-hidden="true">
  <button type="button">Tiếp tục</button>
</section>
~~~

Sửa bằng cơ chế `hidden` hoặc `inert` nếu thực sự cần vùng không tương tác. Nếu cần hiển thị và tương tác, **không** ẩn nút khỏi cây trợ năng.

### Lỗi E — Cho một nút không hiển thị vẫn nhận Tab

~~~css
.nut-an {
  opacity: 0;
}
~~~

`opacity:0` chỉ làm trong suốt, **không bảo đảm** nút rời khỏi thứ tự focus. Đối với nút chưa được sử dụng, xử lý trạng thái bằng `hidden`, `inert` hoặc thiết kế phù hợp hơn.

### Lỗi F — Tự focus vào nội dung mới trong mọi lần thêm

~~~js
container.append(phanTuMoi);
phanTuMoi.focus();
~~~

Nếu phần tử mới không focusable, `focus()` có thể không hiệu quả; nếu có thể focus, việc di chuyển bất ngờ có thể làm người dùng mất ngữ cảnh. Chỉ quản lý focus khi **có lý do tương tác rõ ràng**, ví dụ điều hướng trang mới hoặc mở hộp thoại.

### Lỗi G — Xóa nút đang focus mà không có kế hoạch

~~~js
nutDangFocus.remove();
~~~

Focus có thể rơi về `body` hoặc vị trí không hữu ích. Sửa bằng việc xác định phần tử đích sau thao tác, ví dụ nút mở lại, heading thông báo hoặc trường tiếp theo.

### Lỗi H — Dùng `tabindex="-1"` để giấu một điều khiển bắt buộc

~~~html
<button type="submit" tabindex="-1">Gửi bài</button>
~~~

Nếu không còn cách điều hướng bàn phím tới nút này mà người dùng cần, thao tác có thể trở nên khó hoặc không thể thực hiện. Đừng dùng `tabindex="-1"` thay một thiết kế tương tác có thể truy cập.

### Lỗi I — Chỉ kiểm tra “đẹp trên desktop”

Bố cục hai cột có thể trông đúng trên màn hình lớn nhưng khi responsive, các mục di chuyển tới vị trí khác mà Tab vẫn theo DOM. Kiểm tra cả **màn hình nhỏ, zoom lớn và không CSS**.

### Lỗi J — Cho thông tin thiết yếu chỉ xuất hiện qua JavaScript

~~~html
<main id="app"></main>
<script src="/assets/app.js"></script>
~~~

Nếu script lỗi, trang có thể không có nội dung để đọc. Với bài học và biểu mẫu quan trọng, cần HTML nền tảng từ máy chủ hoặc một phương án không phụ thuộc script.

### Lỗi K — Nhầm thứ tự đọc với thứ tự focus

“Trình đọc màn hình đọc được tiêu đề trước nút nên Tab phải dừng ở tiêu đề” là kết luận sai. Tiêu đề là nội dung để đọc; Tab phục vụ **điều hướng các điểm focus**. Nếu muốn chuyển focus tới heading trong một tương tác đặc biệt, có thể dùng `tabindex="-1"` và mã tập trung có chủ đích.

### Lỗi L — Xóa outline focus vì không đẹp

~~~css
button:focus {
  outline: none;
}
~~~

Nếu không cung cấp dấu hiệu focus thay thế rõ ràng, người dùng bàn phím không biết đang ở đâu. Sửa bằng kiểu focus có thể nhìn thấy, ví dụ:

~~~css
:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
~~~

### Lỗi M — Coi cảnh báo của công cụ tự động là toàn bộ kiểm thử

Một công cụ tự động có thể phát hiện `tabindex` dương hoặc nút không có tên, nhưng không chắc nhận biết **câu chuyện nội dung có còn ý nghĩa khi đọc theo thứ tự** hoặc **focus có nhảy khó hiểu khi CSS đổi bố cục**.

Kết hợp kiểm tra tự động với Tab thật, trình đọc màn hình, CSS-disabled view và người dùng thực khi có thể.

## 18. Bài tập thực hành

### Bài A — Phân biệt ba thứ tự

Cho HTML:

~~~html
<main>
  <h1>Đăng ký</h1>
  <p>Điền thông tin sau khi đọc hướng dẫn.</p>
  <a href="/huong-dan">Xem hướng dẫn</a>
  <label for="email-a">Email</label>
  <input id="email-a" name="email" type="email">
  <button type="submit">Gửi</button>
</main>
~~~

Hãy:

1. Viết thứ tự DOM của các phần tử chính.
2. Dự đoán thứ tự Tab mặc định, không có `tabindex` và mọi điều khiển đều khả dụng.
3. Giải thích vì sao không Tab tới từng đoạn `<p>` và `<h1>`.
4. Cho biết thứ tự đọc của nội dung có thể khác thứ tự Tab ở điểm nào.

### Bài B — CSS đảo thứ tự nhưng DOM không đổi

~~~html
<nav class="menu-b">
  <a href="/mot">Một</a>
  <a href="/hai">Hai</a>
  <a href="/ba">Ba</a>
</nav>
~~~

~~~css
.menu-b { display: flex; }
.menu-b a:nth-child(1) { order: 3; }
.menu-b a:nth-child(2) { order: 1; }
.menu-b a:nth-child(3) { order: 2; }
~~~

Hãy viết **thứ tự nhìn thấy** và **thứ tự Tab**; sau đó đề xuất một phiên bản HTML/CSS không gây chênh lệch giữa hai thứ tự nếu ứng dụng thật muốn menu trình tự Hai → Ba → Một.

### Bài C — `tabindex` dương

Cho:

~~~html
<button type="button" tabindex="2">A</button>
<button type="button">B</button>
<button type="button" tabindex="1">C</button>
<button type="button" tabindex="-1">D</button>
~~~

Hãy xác định:

1. Thứ tự Tab dự kiến trong một phạm vi điều hướng đơn giản.
2. Nút D có thể nhận focus bằng JavaScript không?
3. Vì sao cách thiết kế bằng số này không nên được dùng cho biểu mẫu thông thường?
4. Viết lại HTML theo thứ tự mong muốn C → A → B mà không cần `tabindex` dương.

### Bài D — Trạng thái ẩn và điều khiển không khả dụng

Cho:

~~~html
<section aria-hidden="true">
  <button type="button">Tải thêm</button>
</section>

<button type="button" disabled>Lưu</button>

<label for="ma-d">Mã đã cấp</label>
<input id="ma-d" value="HT-2048" readonly>
~~~

Hãy:

1. Chỉ ra vấn đề ở vùng có `aria-hidden="true"`.
2. Phân biệt `disabled` và `readonly` về focus.
3. Viết lại vùng “Tải thêm” nếu nó thật sự phải **ẩn và không tương tác**.
4. Giải thích vì sao `aria-disabled` không thay thế `disabled`.

### Bài E — Biểu mẫu bị đảo bằng Grid

Một giao diện thiết kế HTML theo thứ tự **Email → Họ tên → Gửi**, nhưng CSS Grid đặt Họ tên ở hàng 1, Email ở hàng 2, Gửi ở hàng 3.

Hãy sửa sao cho:

- Thứ tự DOM hợp lý theo cách người dùng được hướng dẫn.
- Thứ tự nhìn thấy trên desktop và mobile khớp thứ tự thao tác.
- Mỗi trường có label gắn với input.
- Không dùng `tabindex="1"`, `tabindex="2"` để sửa.

### Bài F — Nội dung được thêm động

Nút “Xem thêm” nằm **sau danh sách**. Khi nhấn, ứng dụng thêm ba liên kết **vào phía trên nút**.

1. Vì sao tiếp tục nhấn Tab từ nút có thể bỏ lỡ ba liên kết?
2. Hãy đưa ra hai cách xử lý có lý do.
3. Khi nào nên giữ focus ở nút, khi nào nên chuyển tới nội dung mới?
4. Làm sao thông báo nội dung mới cho trình đọc màn hình mà không làm nhiễu?

### Bài G — Skip link

Hãy viết:

1. Một skip link ở đầu trang trỏ tới `<main id="noi-dung">`.
2. Một `<nav>` có ba liên kết.
3. CSS để skip link hiện rõ khi nhận focus.
4. Giải thích tác dụng và giới hạn của `tabindex="-1"` trên `main`.

### Bài H — Hộp thoại và focus

Bạn có nút “Xóa bài nộp” mở hộp thoại xác nhận:

1. Thứ tự focus cần thay đổi ra sao khi modal mở?
2. Khi đóng, focus nên quay về đâu?
3. Vì sao không tự thiết kế focus trap bằng `tabindex` dương?
4. Nếu JavaScript lỗi, nội dung xác nhận này có phải đường duy nhất để thực hiện tác vụ quan trọng không?

### Bài I — Kiểm thử khả năng tiếp cận

Hãy lập **ít nhất tám trường hợp kiểm thử**, trong đó bao gồm:

- Tab và Shift+Tab trên desktop.
- Tab trên mobile/layout responsive hoặc trình duyệt với phóng to.
- Tắt CSS.
- Tắt JavaScript.
- Mở/đóng dialog.
- Thêm nội dung động trước hoặc sau vị trí focus.
- Một điều khiển `hidden`/`inert` và một trường `readonly`.
- Đọc heading và danh sách bằng trình đọc màn hình.

Với mỗi ca, ghi **thao tác**, **điểm focus hoặc nội dung đang đọc**, **kết quả mong đợi**.

### Đáp án tự đối chiếu

<details>
<summary>Mở gợi ý và đáp án sau khi tự làm</summary>

**Bài A:** Thứ tự DOM của nội dung chính là h1 → p → a → label → input → button. Tab thường đi qua **liên kết hướng dẫn → ô Email → nút Gửi**; heading và đoạn văn không là điều khiển Tab mặc định. Trình tự đọc có thể công bố cả heading, đoạn văn, nhãn và điều khiển.

**Bài B:** Thứ tự nhìn thấy: Hai → Ba → Một. Thứ tự DOM/Tab thường: Một → Hai → Ba. Nếu muốn Hai → Ba → Một, đặt HTML theo chính thứ tự đó, dùng Flexbox chỉ để tạo khoảng cách, không `order` đảo mục.

**Bài C:** Thứ tự Tab dự kiến: C (1) → A (2) → B (tự nhiên); D có `-1` không nằm trong chuỗi Tab bình thường nhưng có thể gọi `D.focus()`. Nếu muốn C → A → B, đặt các button theo thứ tự C, A, B trong DOM và bỏ các `tabindex` dương; không cần Tab vào D nếu đó chỉ là đích focus đặc biệt.

**Bài D:** `aria-hidden="true"` không ngăn nút nhận Tab, nên có thể tạo focus không được công bố cho công nghệ hỗ trợ. Nếu vùng phải ẩn, có thể dùng:

~~~html
<section hidden>
  <button type="button">Tải thêm</button>
</section>
~~~

`disabled` loại điều khiển khỏi thao tác/Tab thường; `readonly` cho phép focus và xem/copy trong trường hợp thích hợp. `aria-disabled` chỉ mô tả trạng thái, không tự ngăn hành động hay gửi form.

**Bài E — Một mẫu HTML:**

~~~html
<form action="/dang-ky" method="post">
  <label for="ten-e">Họ và tên</label>
  <input id="ten-e" name="hoTen" autocomplete="name" required>

  <label for="email-e">Email</label>
  <input
    id="email-e"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Gửi</button>
</form>
~~~

Điều chỉnh CSS bằng khoảng cách hoặc lưới **không đảo** thứ tự field. Thứ tự DOM/Tab là Họ tên → Email → Gửi.

**Bài F:** Nếu link mới xuất hiện **trước** nút đang giữ focus, Tab tiếp theo có thể đi qua phần tử sau nút mà không quay lại link mới. Có thể đặt vùng kết quả bổ sung sau nút, hoặc đưa focus tới heading/liên kết đầu tiên của phần mới khi điều đó phù hợp ngữ cảnh và được thông báo. Với nội dung chỉ tăng nhẹ, thường giữ focus ở nút và thông báo ngắn bằng `role="status"`; với điều hướng sang một màn hình nội dung mới, chủ động chuyển focus có thể phù hợp hơn. Không có quy tắc “lúc nào cũng focus phần tử mới”.

**Bài G — Một cách làm:**

~~~html
<a class="skip" href="#noi-dung">Bỏ qua điều hướng</a>
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
  <a href="/ho-tro">Hỗ trợ</a>
</nav>
<main id="noi-dung" tabindex="-1">
  <h1>Học HTML</h1>
  <p>Nội dung chính.</p>
</main>
~~~

~~~css
.skip {
  position: absolute;
  left: -10000px;
}
.skip:focus {
  position: static;
}
~~~

`tabindex="-1"` hỗ trợ khả năng nhận focus của vùng đích khi điều hướng phù hợp, nhưng không thêm `main` vào chuỗi Tab thường. Cần thử focus/scroll trên trình duyệt thực.

**Bài H:** Khi modal mở, người dùng cần được dẫn vào ngữ cảnh dialog và không Tab lang thang ra nền trang như bình thường. Khi đóng, focus nên quay về nút “Xóa bài nộp” hoặc đích hợp lý nếu nút đã bị xóa/thay đổi. Dùng `<dialog>.showModal()` phù hợp hơn tự dựng bằng số thứ tự `tabindex`; với chức năng quan trọng, cần đường sử dụng có thể truy cập khi script lỗi hoặc fallback thực sự.

**Bài I:** Có thể bắt đầu từ các ca ACC-01, ACC-03, ACC-10, ACC-14, ACC-15, ACC-16, ACC-17, ACC-20, ACC-21, ACC-22, ACC-23 trong ma trận mục 16. Không chỉ ghi “pass” theo màu sắc, mà quan sát tên phần tử, vị trí focus, nội dung được đọc và khả năng thao tác.

</details>

## 19. Câu hỏi tự kiểm tra

1. Thứ tự DOM, thứ tự đọc và thứ tự focus khác nhau như thế nào?
2. Vì sao thứ tự HTML thường là điểm khởi đầu tốt hơn CSS reorder?
3. `document.querySelector()` và DOM tại DevTools có thể cho thấy điều gì mà View Source chưa phản ánh sau khi JavaScript chạy?
4. Tab có mặc định dừng ở từng `<p>` và `<h2>` không?
5. Một trình đọc màn hình có thể đọc đoạn văn không nhận Tab bằng cách nào?
6. CSS `order` và `flex-direction: row-reverse` có thay đổi thứ tự DOM không?
7. Vì sao Grid đặt lại vị trí các bước làm việc có thể gây rối cho người dùng bàn phím?
8. Mọi khác biệt giữa thứ tự nhìn thấy và thứ tự DOM có tự động vi phạm WCAG không?
9. WCAG 1.3.2 yêu cầu gì khi thứ tự nội dung ảnh hưởng ý nghĩa?
10. WCAG 2.4.3 yêu cầu gì đối với điều hướng focus tuần tự?
11. `tabindex="0"` khác `tabindex="-1"` như thế nào?
12. Vì sao nên tránh các giá trị `tabindex` dương?
13. Một `<div tabindex="0">` có tự có hành vi của `<button>` không?
14. `aria-hidden="true"` có làm một nút biến mất khỏi thứ tự Tab không?
15. `inert` khác `aria-hidden` ở những điểm quan trọng nào?
16. `disabled` và `readonly` khác nhau về focus ra sao?
17. Đặt `tabindex="-1"` trên container có làm mọi nút con mất Tab không?
18. Vì sao skip link hữu ích với trang có nhiều liên kết lặp ở đầu?
19. Vì sao việc thêm liên kết mới **trước** nút đang focus có thể khiến người dùng bỏ lỡ?
20. Khi đóng modal, vì sao cần xử lý focus trở lại ngữ cảnh?
21. Tại sao không nên dùng CSS `opacity:0` như cách ẩn mọi điều khiển?
22. Một test script tự động có thể xác minh toàn bộ thứ tự đọc có ý nghĩa không?
23. Tại sao cần kiểm tra khi CSS/JavaScript không tải?
24. Khi đổi từ desktop hai cột sang mobile một cột, bạn cần kiểm tra lại điều gì?

## 20. Ghi nhớ và checklist

**Thứ tự đọc ≠ thứ tự DOM ≠ thứ tự focus ≠ thứ tự trình bày**, nhưng chúng cần **phối hợp để bảo toàn ý nghĩa và khả năng thao tác**. DOM thường là nền tảng tốt nhất để bảo đảm chúng không mâu thuẫn.

Checklist khi phát triển trang HTML:

- Nội dung và các bước quan trọng có **thứ tự DOM có nghĩa** ngay khi không có CSS không?
- Heading, đoạn văn, danh sách, bảng và biểu mẫu có ngữ nghĩa đúng không?
- Thứ tự đọc qua công nghệ hỗ trợ có duy trì các quan hệ trước–sau thiết yếu không?
- Thứ tự Tab và Shift+Tab có đi qua các điều khiển theo luồng công việc hợp lý không?
- Các điều khiển native có tránh `tabindex` dư thừa không?
- Có tránh `tabindex` lớn hơn 0 và sửa DOM thay vì vá bằng các con số không?
- CSS Flexbox/Grid/absolute có làm thứ tự nhìn thấy khác cách focus theo hướng gây mất phương hướng không?
- Có bảo đảm keyboard focus **nhìn thấy được**, kể cả khi phóng to hoặc có header cố định không?
- Các trường `label`/`input` có thứ tự rõ, kèm hướng dẫn và lỗi gần đúng vị trí không?
- `hidden`, `inert`, `disabled` và `aria-hidden` có được dùng đúng mục đích không?
- Có tránh để điều khiển focusable nằm trong vùng `aria-hidden="true"` không?
- Khi mở/đóng dialog hoặc cập nhật trang, focus có điểm đến và điểm quay lại hợp lý không?
- Khi thêm nội dung mới, người dùng có cách tiếp cận phần được thêm mà không phải đoán không?
- Có skip link hoặc cách bỏ qua nội dung lặp phù hợp không?
- Khi CSS không tải, nội dung vẫn có trình tự hợp lý không?
- Khi JavaScript không chạy, nội dung và biểu mẫu cốt lõi vẫn có trong HTML không?
- Đã thử bằng Tab/Shift+Tab, DevTools và trình đọc màn hình, không chỉ dựa vào ảnh chụp bố cục không?
- Đã kiểm tra bản desktop, mobile, zoom và một số trạng thái tương tác đặc biệt không?

**Kết luận:** một giao diện dễ tiếp cận không phải nơi mọi người đều buộc đi đúng một đường duy nhất, mà là nơi **mỗi cách tiếp cận đều giữ được ý nghĩa và khả năng hoàn thành nhiệm vụ**. Bắt đầu từ HTML có ngữ nghĩa, giữ DOM có thứ tự hợp lý, để trình duyệt đảm nhiệm focus tự nhiên và chỉ điều khiển focus bằng JavaScript ở những chuyển trạng thái thật sự cần thiết.

### Tài liệu tham khảo

- [W3C WAI — WCAG 2.2, Understanding 1.3.2 Meaningful Sequence](https://www.w3.org/WAI/WCAG22/Understanding/meaningful-sequence)
- [W3C WAI — WCAG 2.2, Understanding 2.4.3 Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order)
- [W3C WAI — WCAG 2.2, Understanding 2.1.1 Keyboard](https://www.w3.org/WAI/WCAG22/Understanding/keyboard)
- [W3C WAI — WCAG 2.2, Understanding 2.4.1 Bypass Blocks](https://www.w3.org/WAI/WCAG22/Understanding/bypass-blocks)
- [W3C WAI — WCAG 2.2, Understanding 2.4.7 Focus Visible](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible)
- [W3C WAI — WCAG 2.2, Understanding 2.4.11 Focus Not Obscured (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum)
- [MDN — HTML `tabindex` global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/tabindex)
- [MDN — Ordering flex items and accessibility](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Flexible_box_layout/Ordering_items)
- [MDN — `aria-hidden`](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-hidden)
- [MDN — HTML `inert` global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert)
- [MDN — HTMLElement.focus()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/focus)
- [MDN — HTML `<dialog>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog)
- [W3C WAI — Page structure and headings](https://www.w3.org/WAI/tutorials/page-structure/)
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/)
