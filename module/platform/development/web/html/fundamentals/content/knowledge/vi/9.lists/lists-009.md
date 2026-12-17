# Giữ ý nghĩa danh sách khi cách trình bày thay đổi

Một danh sách sản phẩm có thể được hiển thị theo cột trên điện thoại và theo dạng lưới thẻ trên máy tính. Một danh sách bước thực hiện có thể đổi màu số thứ tự hoặc khoảng cách giữa các bước. Những thay đổi về **cách trình bày** không nên làm mất thông tin rằng các mục thuộc **cùng một tập hợp**, có **thứ tự cần thực hiện** hoặc tạo thành các **cặp thuật ngữ – mô tả**.

Trong chương **Danh sách** của học phần **WEB_HTML**, bài này giải thích cách duy trì ngữ nghĩa của các phần tử `ul`, `ol`, `li`, `dl`, `dt` và `dd` khi áp dụng CSS, bố cục responsive hoặc JavaScript. Mục tiêu là tạo tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận: trình duyệt dựng DOM có cấu trúc rõ ràng, công nghệ hỗ trợ nhận biết danh sách, và nội dung vẫn sử dụng được khi tài nguyên tải chậm hoặc xảy ra lỗi.

Sau bài học, bạn có thể phân biệt **cấu trúc danh sách** với **dấu đầu dòng và vị trí hiển thị**, giữ đúng thứ tự đọc khi đổi bố cục, tránh vô tình che mất ngữ nghĩa danh sách, và kiểm tra kết quả bằng cả DevTools lẫn thao tác thực tế.

## 1. Ý nghĩa của danh sách nằm ở HTML

HTML phân biệt ba kiểu danh sách phổ biến:

| Loại | Cấu trúc HTML | Khi sử dụng | Điều người đọc cần hiểu |
| --- | --- | --- | --- |
| Không có thứ tự | `ul` chứa `li` | Các tính năng, nguyên liệu, nhóm liên kết không cần thứ tự | Các mục thuộc cùng một tập hợp |
| Có thứ tự | `ol` chứa `li` | Các bước, thứ hạng, chuỗi thao tác phải theo trình tự | **Vị trí/thứ tự** các mục có ý nghĩa |
| Mô tả | `dl` chứa các nhóm `dt` và `dd` | Thuật ngữ và định nghĩa, tên thuộc tính và giá trị | Mối quan hệ giữa **tên/thuật ngữ** và **phần mô tả** |

Ví dụ ba cách mô tả thông tin khác nhau:

```html
<h2>Những thành phần cơ bản</h2>
<ul>
  <li>Tiêu đề</li>
  <li>Đoạn văn</li>
  <li>Liên kết</li>
</ul>

<h2>Các bước xuất bản</h2>
<ol>
  <li>Kiểm tra nội dung.</li>
  <li>Kiểm tra liên kết.</li>
  <li>Đưa trang lên máy chủ.</li>
</ol>

<h2>Thuật ngữ</h2>
<dl>
  <dt>DOM</dt>
  <dd>Mô hình đối tượng của tài liệu.</dd>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu cấu trúc nội dung web.</dd>
</dl>
```

Nếu chỉ nhìn CSS, cả ba có thể được làm cho giống nhau. Nhưng về ngữ nghĩa, **không được thay `ol` bằng `ul` chỉ vì muốn bỏ số**, và **không được dùng `dl` cho hai cột bất kỳ chỉ vì thích bố cục “nhãn – giá trị”**. Trước khi chọn thẻ, hãy hỏi quan hệ thực tế giữa các mục là gì.

### Vì sao dùng phần tử danh sách thay cho `div`?

Giả sử giao diện có ba thẻ lợi ích:

```html
<div class="benefit">Dễ đọc</div>
<div class="benefit">Dễ bảo trì</div>
<div class="benefit">Dễ tiếp cận</div>
```

Dù có thể dàn thành ba ô đẹp bằng CSS, cấu trúc này không biểu diễn rõ rằng ba thông tin tạo thành **một danh sách**. Khi đó nên dùng:

```html
<ul class="benefits">
  <li>Dễ đọc</li>
  <li>Dễ bảo trì</li>
  <li>Dễ tiếp cận</li>
</ul>
```

Người dùng công nghệ hỗ trợ có thể nhận diện vai trò danh sách và các mục (tùy tổ hợp trình duyệt – công nghệ hỗ trợ). JavaScript cũng truy vấn các mục trong cùng một `ul` rõ ràng hơn. Lớp CSS chỉ quyết định hình thức; HTML quyết định mối quan hệ dữ liệu.

## 2. Trình duyệt tạo DOM và vai trò danh sách ra sao?

Xét mã nguồn:

```html
<section aria-labelledby="topics-title">
  <h2 id="topics-title">Chủ đề</h2>
  <ul id="topics">
    <li>HTML</li>
    <li>CSS</li>
    <li>JavaScript</li>
  </ul>
</section>
```

Cây DOM rút gọn:

```text
section
├── h2#topics-title
│   └── Text("Chủ đề")
└── ul#topics
    ├── li → Text("HTML")
    ├── li → Text("CSS")
    └── li → Text("JavaScript")
```

Trong DOM thật, các dấu xuống dòng và khoảng trắng giữa các thẻ có thể trở thành nút `Text`. Sơ đồ đã lược bỏ chúng để tập trung vào các phần tử.

Theo cách ánh xạ ngữ nghĩa thông thường, `ul` và `ol` tương ứng vai trò danh sách, `li` tương ứng mục danh sách. `dl` có cơ chế ánh xạ khác và mức hỗ trợ của các công nghệ hỗ trợ có thể khác nhau; đừng giả định mọi kiểu danh sách đều được đọc cùng một cách.

Bạn có thể kiểm tra bằng Console:

```js
const topics = document.querySelector("#topics");

console.log(topics.tagName);                       // "UL"
console.log(topics.querySelectorAll(":scope > li").length); // 3
console.log([...topics.children].map(li => li.textContent.trim()));
// ["HTML", "CSS", "JavaScript"]
```

Đổi màu, khoảng cách, kiểu lưới hoặc cột bằng CSS thường **không đổi các nút DOM** ở ví dụ này. Tuy nhiên, việc phần tử vẫn tồn tại trong DOM **không bảo đảm** công nghệ hỗ trợ sẽ công bố nó giống hệt trong mọi trường hợp: CSS có thể ảnh hưởng đến accessibility tree và cách trình đọc màn hình nhận diện danh sách. Vì thế cần kết hợp kiểm tra DOM với kiểm tra trợ năng.

## 3. Đổi dấu đầu dòng mà không đổi cấu trúc danh sách

### 3.1. Đổi kiểu dấu bằng CSS

HTML:

```html
<h2>Kiến thức cần nắm</h2>
<ul class="learning-topics">
  <li>Cấu trúc tài liệu HTML</li>
  <li>Liên kết điều hướng</li>
  <li>Biểu mẫu có nhãn</li>
</ul>
```

CSS:

```css
.learning-topics {
  list-style-type: square;
  padding-inline-start: 1.5rem;
}

.learning-topics li {
  margin-block: 0.5rem;
}

.learning-topics li::marker {
  color: #385e9d;
}
```

Bộ chọn `::marker` tùy biến dấu đầu dòng; không thay đổi mối quan hệ cha – con giữa `ul` và `li`. Người dùng vẫn đọc được văn bản và nhận biết tập hợp các mục khi CSS không tải.

Bạn có thể chọn `disc`, `circle`, `square` hoặc kiểu khác phù hợp. Việc một dấu đầu dòng hiển thị tròn hay vuông **không làm danh sách biến thành một loại HTML khác**.

### 3.2. Khi bỏ hoàn toàn dấu đầu dòng cần lưu ý điều gì?

Một CSS reset thường dùng:

```css
ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
```

Mục tiêu là bỏ marker mặc định. Về mặt DOM, phần tử `ul` vẫn ở đó. Nhưng trong **một số tổ hợp trình duyệt và trình đọc màn hình, đặc biệt từng được ghi nhận với Safari/VoiceOver**, việc bỏ `list-style` có thể khiến ngữ nghĩa danh sách không được công bố như mong đợi.

Do đó:

- Nếu các dấu đầu dòng không gây vấn đề thiết kế, hãy cân nhắc **giữ chúng** và tùy biến bằng CSS.
- Nếu UI thực sự cần danh sách không có marker, hãy **kiểm tra accessibility tree và trình đọc màn hình** trên các nền tảng mục tiêu.
- Trong một số trường hợp, thêm `role="list"` cho `ul` có thể giúp khôi phục việc công bố vai trò danh sách sau khi bỏ marker. Đây là giải pháp tương thích theo kết quả kiểm tra, không phải thuộc tính bắt buộc cho mọi `ul`.

Ví dụ chỉ áp dụng khi thiết kế thực sự cần bỏ marker và đã xác nhận phù hợp:

```html
<ul class="card-list" role="list">
  <li>Khóa học HTML</li>
  <li>Khóa học CSS</li>
</ul>
```

`role="list"` nhắc lại ngữ nghĩa của `ul`, nên tránh áp dụng máy móc toàn website. Chọn phần tử HTML chuẩn trước; thêm ARIA khi cần giải quyết vấn đề có thật và xác minh kết quả.

### 3.3. Không thay marker bằng ký tự văn bản tùy ý

Một cách viết kém:

```html
<p>• HTML</p>
<p>• CSS</p>
<p>• JavaScript</p>
```

Dấu `•` là ký tự văn bản, không biến ba đoạn thành một danh sách có cấu trúc. Tương tự, viết dấu “1.”, “2.” trước các `div` không làm chúng có ngữ nghĩa danh sách có thứ tự. Khi muốn dữ liệu là danh sách, nên dùng phần tử danh sách thật; CSS và `::marker` sẽ phụ trách hình thức.

## 4. Chuyển danh sách thành thẻ, lưới hoặc cột

Một yêu cầu giao diện thường gặp: trên điện thoại, các mục xếp dọc; trên máy tính, chúng trở thành thẻ ở ba cột.

### HTML: danh sách có ngữ nghĩa ngay từ đầu

```html
<section aria-labelledby="benefits-title">
  <h2 id="benefits-title">Lợi ích khi học HTML ngữ nghĩa</h2>

  <ul class="benefit-grid">
    <li>
      <h3>Đọc hiểu cấu trúc</h3>
      <p>Tiêu đề và các nhóm nội dung có vai trò rõ ràng.</p>
    </li>
    <li>
      <h3>Hỗ trợ bàn phím</h3>
      <p>Liên kết và biểu mẫu dùng hành vi HTML chuẩn.</p>
    </li>
    <li>
      <h3>Chịu lỗi tốt hơn</h3>
      <p>Nội dung chính vẫn có nghĩa khi script chưa tải.</p>
    </li>
  </ul>
</section>
```

### CSS: thay đổi cách hiển thị

```css
.benefit-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
  padding-inline-start: 1.5rem;
  list-style: disc;
}

.benefit-grid > li {
  border: 1px solid #999;
  border-radius: 0.5rem;
  padding: 1rem;
}

@media (min-width: 50rem) {
  .benefit-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
```

Danh sách vẫn là `ul`, mỗi thẻ vẫn là `li`. Số cột thay đổi qua media query; thứ tự mục trong HTML giữ nguyên. Nếu thiết kế cần bỏ marker cho giao diện thẻ, hãy áp dụng kiểm tra đã nêu ở mục 3.2.

Có thể dùng `display: flex` và `flex-wrap: wrap` thay cho Grid. Cả Grid và Flexbox đều là công cụ dàn trang; chúng không yêu cầu đổi danh sách thành các `div`.

### Không đánh đồng thứ tự hiển thị với thứ tự đọc

CSS Grid có thể đặt một mục vào ô bất kỳ; Flexbox có thuộc tính `order`. Ví dụ:

```css
/* Ví dụ cần tránh nếu thay đổi ý nghĩa/trật tự đọc. */
.cards li:nth-child(3) {
  order: -1;
}
```

Điều này **có thể đổi vị trí nhìn thấy** mà **không đổi thứ tự DOM**. Công nghệ hỗ trợ và phần lớn thao tác bàn phím vẫn dựa vào thứ tự DOM; người dùng có thể nghe hoặc Tab theo một thứ tự khác với thứ tự trên màn hình.

Nếu thứ tự hiển thị thật sự có ý nghĩa, hãy **sắp xếp dữ liệu/HTML theo thứ tự mong muốn** thay vì chỉ thay đổi `order` hoặc vị trí Grid. CSS có thể đổi số cột, khoảng cách và kích thước mà vẫn giữ trình tự nguồn hợp lý.

## 5. Danh sách có thứ tự: ý nghĩa của số không nằm ở CSS

### 5.1. Khi nào cần `ol`?

Sử dụng `ol` nếu **đổi vị trí hai mục sẽ đổi ý nghĩa**: công thức từng bước, quy trình cài đặt, thứ hạng, thủ tục đăng ký hoặc các giai đoạn giải quyết sự cố.

```html
<h2>Đăng ký nhận tài liệu</h2>
<ol>
  <li>Nhập địa chỉ email.</li>
  <li>Kiểm tra lại thông tin.</li>
  <li>Gửi biểu mẫu.</li>
</ol>
```

Nếu bỏ số bằng CSS để tạo giao diện dạng “timeline”, cấu trúc vẫn cần là `ol` vì **trình tự thực hiện vẫn quan trọng**. Không nên đổi `ol` thành `ul` chỉ để dùng dấu tròn hay biểu tượng khác.

### 5.2. Cách đánh số bằng HTML và CSS

HTML cung cấp một số thuộc tính thể hiện thứ tự:

```html
<h2>Các bước tiếp theo</h2>
<ol start="3">
  <li>Kiểm tra nội dung.</li>
  <li>Xuất bản tài liệu.</li>
  <li>Gửi liên kết cho người đọc.</li>
</ol>
```

Danh sách bắt đầu từ số 3 vì `start="3"` là thông tin cấu trúc. Một ví dụ khác:

```html
<ol reversed>
  <li>Hạng ba</li>
  <li>Hạng hai</li>
  <li>Hạng nhất</li>
</ol>
```

`reversed` yêu cầu đánh số giảm dần; giá trị bắt đầu được xác định theo quy tắc HTML nếu không khai báo `start`. Lưu ý: thứ tự các mục trong DOM vẫn là thứ tự viết trong tài liệu, còn giá trị số có thể giảm dần.

Có thể thay đổi số tại một mục:

```html
<ol>
  <li>Bước đầu</li>
  <li value="5">Bước được đánh số 5</li>
  <li>Bước tiếp theo</li>
</ol>
```

`value` trên `li` điều chỉnh giá trị thứ tự cho mục trong `ol` và ảnh hưởng việc đánh số mục kế tiếp theo quy tắc HTML. Hãy dùng khi có ý nghĩa dữ liệu thật, chẳng hạn danh sách trích một phần từ tài liệu dài.

CSS có thể thay đổi kiểu marker:

```css
.steps {
  list-style-type: upper-roman;
}

.steps li::marker {
  font-weight: bold;
}
```

Ví dụ `upper-roman` thay cách viết số (I, II, III) nhưng vẫn giữ cấu trúc `ol`. Khi cần giữ nội dung thứ tự, ưu tiên `ol` và thuộc tính HTML phù hợp thay vì tạo số bằng `::before` hoặc CSS counter chỉ vì thuận tiện trình bày.

### 5.3. Vì sao “số giả” có thể gây hiểu nhầm?

Xét:

```html
<div class="step">1. Đăng ký</div>
<div class="step">2. Xác thực</div>
<div class="step">3. Hoàn tất</div>
```

Cấu trúc trên chỉ là ba phần tử trung tính về ngữ nghĩa. Người dùng có thể nhìn thấy số, nhưng công nghệ hỗ trợ không nhận được quan hệ danh sách có thứ tự như khi dùng `ol`. Nếu JavaScript chèn hoặc xóa một bước, số viết tay cũng dễ bị lệch.

Sửa:

```html
<ol>
  <li>Đăng ký</li>
  <li>Xác thực</li>
  <li>Hoàn tất</li>
</ol>
```

Không cần phải viết các số vào nội dung từng `li`; trình duyệt có cơ chế tạo marker và tính giá trị danh sách.

## 6. Danh sách mô tả không chỉ là hai cột trình bày

`dl` biểu diễn các nhóm **tên/thuật ngữ (`dt`)** gắn với **mô tả/giá trị (`dd`)**.

```html
<h2>Thông tin tệp</h2>
<dl class="file-info">
  <dt>Tên tệp</dt>
  <dd>guide.html</dd>

  <dt>Định dạng</dt>
  <dd>HTML</dd>

  <dt>Ngôn ngữ</dt>
  <dd>Tiếng Việt</dd>
</dl>
```

Bạn có thể hiển thị theo hàng dọc, thành cặp hai cột hoặc dạng thẻ. Ý nghĩa **tên–giá trị** phải giữ nguyên. CSS không nên làm người đọc nhầm “Định dạng” với giá trị của “Tên tệp”.

### 6.1. Cách dùng CSS đơn giản

Để đặt thuật ngữ và mô tả theo kiểu tiêu đề – nội dung:

```css
.file-info {
  margin: 0;
}

.file-info dt {
  font-weight: 700;
  margin-block-start: 0.75rem;
}

.file-info dd {
  margin-inline-start: 1.5rem;
}
```

Cách này giữ thứ tự tự nhiên trên màn hình nhỏ. Nếu cần bố cục phức tạp theo cặp, HTML cho phép nhóm từng cụm `dt`/`dd` bằng `div` trực tiếp trong `dl` ở ngữ cảnh hợp lệ, từ đó dàn từng hàng bằng CSS:

```html
<dl class="details">
  <div class="detail-row">
    <dt>Tình trạng</dt>
    <dd>Đã xuất bản</dd>
  </div>
  <div class="detail-row">
    <dt>Ngôn ngữ</dt>
    <dd>Tiếng Việt</dd>
  </div>
</dl>
```

```css
.detail-row {
  display: grid;
  grid-template-columns: minmax(8rem, 1fr) minmax(0, 2fr);
  gap: 0.75rem;
}

@media (max-width: 36rem) {
  .detail-row {
    grid-template-columns: 1fr;
  }
}
```

HTML vẫn truyền đạt mối quan hệ tên–mô tả; các `div` đóng vai trò nhóm để CSS dàn bố cục. Không nên dùng `dl` chỉ vì muốn dàn một form hai cột: biểu mẫu cần `label` và các điều khiển `input`, `select`, `button` có mối quan hệ riêng.

### 6.2. Một thuật ngữ có nhiều mô tả

Một nhóm `dl` có thể có nhiều `dt` cho cùng nhóm hoặc nhiều `dd` cho cùng thuật ngữ, khi điều đó phản ánh đúng nội dung. Ví dụ:

```html
<dl>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu để tổ chức nội dung web.</dd>
  <dd>Được trình duyệt phân tích thành DOM.</dd>
</dl>
```

Không cần tạo một `dl` mới cho mỗi dòng nếu chúng cùng thuộc một tập hợp định nghĩa. Nhưng cũng không nhồi các phần không có quan hệ tên–mô tả vào `dl` chỉ để nhận kiểu CSS có sẵn.

## 7. Danh sách lồng nhau: giữ đúng quan hệ cấp bậc

Một danh sách con phải **nằm trong phần tử `li` của mục cha**, không trở thành một mục cùng cấp ngẫu nhiên.

Cấu trúc đúng:

```html
<ul>
  <li>
    HTML
    <ul>
      <li>Phần tử</li>
      <li>Thuộc tính</li>
    </ul>
  </li>
  <li>
    CSS
    <ul>
      <li>Selector</li>
      <li>Bố cục</li>
    </ul>
  </li>
</ul>
```

Cấu trúc sai về lồng phần tử:

```html
<ul>
  <li>HTML</li>
  <ul>
    <li>Phần tử</li>
  </ul>
</ul>
```

`ul` ngoài cần các `li` trực tiếp làm mục danh sách (ngoài một số phần tử hỗ trợ script được chuẩn cho phép trong các ngữ cảnh nhất định). Danh sách `ul` con phải nằm **bên trong `li` cha**. Trình duyệt có thể vẫn hiển thị đoạn sai, nhưng đó không chứng minh nội dung tuân theo cấu trúc HTML đúng.

### Đổi kiểu ở danh sách con

```css
ul ul {
  list-style-type: circle;
  margin-block-start: 0.5rem;
}
```

Cách thay dấu này không đổi quan hệ cha–con. Người đọc thấy các mức phân cấp; khi CSS không tải, phần tử lồng nhau vẫn cung cấp cấu trúc cơ bản. Đừng dựa hoàn toàn vào độ thụt lề để biểu diễn quan hệ, vì CSS có thể bị tắt hoặc bị thay bởi chế độ hiển thị của người dùng.

## 8. Danh sách trong điều hướng và biểu mẫu

### 8.1. Menu điều hướng có thể là danh sách liên kết

Ví dụ:

```html
<nav aria-label="Chính">
  <ul class="site-menu">
    <li><a href="/">Trang chủ</a></li>
    <li><a href="/khoa-hoc">Khóa học</a></li>
    <li><a href="/ho-tro">Hỗ trợ</a></li>
  </ul>
</nav>
```

`nav` biểu thị **vùng điều hướng**; `ul` biểu thị **tập hợp liên kết**; mỗi `a href` là liên kết thật. Khi CSS dàn các `li` thành hàng ngang, chúng vẫn tạo một danh sách liên kết.

```css
.site-menu {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  padding-inline-start: 1.25rem;
}

@media (max-width: 35rem) {
  .site-menu {
    display: block;
  }
}
```

Không nhất thiết mọi nhóm liên kết đều cần `ul`. Nếu chỉ có một liên kết độc lập trong đoạn văn, `p` và `a` là đủ. Nhưng khi các liên kết thực sự tạo thành menu/tập hợp cùng mục đích, danh sách là lựa chọn rõ ràng.

### 8.2. Danh sách lỗi biểu mẫu

Một biểu mẫu có thể hiển thị nhiều thông báo lỗi như một tập hợp:

```html
<section aria-labelledby="error-heading">
  <h2 id="error-heading">Cần kiểm tra lại</h2>
  <ul>
    <li><a href="#email">Nhập địa chỉ email hợp lệ.</a></li>
    <li><a href="#password">Mật khẩu chưa được nhập.</a></li>
  </ul>
</section>

<form action="/dang-nhap" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <label for="password">Mật khẩu</label>
  <input id="password" name="password" type="password" required>

  <button type="submit">Đăng nhập</button>
</form>
```

Đây là mẫu **trạng thái có lỗi** để minh họa; trong sản phẩm thật, chỉ hiển thị danh sách lỗi khi đã có lỗi tương ứng, đồng thời đánh dấu và mô tả lỗi ở từng trường. Các liên kết đến `id` giúp người dùng chuyển đến trường cần sửa. Không dùng danh sách thay nhãn `label` hoặc thông báo kiểm tra dữ liệu của form.

Nếu lỗi được thêm động bằng JavaScript, cần thiết kế cơ chế thông báo và quản lý focus phù hợp; chỉ việc chèn `ul` vào DOM chưa bảo đảm người dùng trình đọc màn hình sẽ được thông báo ngay.

## 9. Những thay đổi CSS và JavaScript có thể làm sai ý nghĩa

### 9.1. `display: none`, `visibility: hidden` và nội dung bị bỏ khỏi khả năng tiếp cận

Giả sử có bốn mục, nhưng chỉ ba mục cần hiển thị. Nếu CSS đặt `display: none` cho một `li`, mục đó vẫn có thể tồn tại trong DOM nhưng thường bị loại khỏi **cây hiển thị** và **accessibility tree**. Danh sách mà người dùng có thể tiếp cận lúc đó sẽ khác danh sách gốc.

Không nên đếm tất cả `li` trong DOM rồi mặc định đó cũng là số mục người đọc hiện thấy. Cần xác định mục nào đang hiển thị, mục nào bị lọc và cách trạng thái này được thông báo.

Một số quy tắc khác:

- `visibility: hidden` thường cũng làm nội dung không được công bố cho công nghệ hỗ trợ.
- `opacity: 0` chỉ làm phần tử trong suốt về hình ảnh; nó không đồng nghĩa với ẩn khỏi thứ tự Tab hay cây trợ năng.
- `aria-hidden="true"` có thể loại nội dung khỏi cây trợ năng; không dùng nó tùy tiện trên một mục chứa liên kết/nút vẫn có thể nhận focus.
- CSS `display: contents` có thể gây khác biệt về biểu diễn cây trợ năng trong một số môi trường. Không dùng nó chỉ để phá vỡ hộp bố cục của `li` mà chưa kiểm tra ngữ nghĩa sau khi áp dụng.

Nếu yêu cầu là **lọc danh sách**, hãy làm rõ đó là danh sách kết quả mới và bảo đảm cả nội dung trực quan lẫn trải nghiệm công nghệ hỗ trợ phản ánh đúng trạng thái đang hiển thị.

### 9.2. Thay danh sách bằng `div` khi render JavaScript

Giả sử trang ban đầu chứa:

```html
<ul id="results">
  <li>Kết quả A</li>
  <li>Kết quả B</li>
</ul>
```

Sau đó một đoạn script dựng lại nội dung như:

```html
<div class="result">Kết quả C</div>
<div class="result">Kết quả D</div>
```

Nếu script thay cả `ul` bằng các `div`, trang đã **mất cấu trúc danh sách** dù giao diện CSS vẫn giống. Khi cập nhật động, giữ cấu trúc `ul` và tạo `li` cho từng mục:

```js
const list = document.querySelector("#results");
const values = ["Kết quả C", "Kết quả D"];

if (list) {
  const items = values.map((value) => {
    const li = document.createElement("li");
    li.textContent = value;
    return li;
  });

  list.replaceChildren(...items);
}
```

Ví dụ dùng `textContent` để biểu diễn văn bản đầu vào như văn bản, tránh vô tình đưa HTML không tin cậy vào `innerHTML`. Tính năng cập nhật này vẫn phụ thuộc JavaScript; vì thế nếu kết quả ban đầu là nội dung quan trọng, cần đưa nó vào HTML được trả về khi khả thi.

### 9.3. Sắp xếp và lọc phải phản ánh dữ liệu thật

Nếu người dùng chọn “Sắp xếp A–Z”, hãy sắp xếp **dữ liệu** rồi cập nhật **thứ tự `li` trong DOM**. Chỉ đặt `order` trong CSS để nhìn giống A–Z là chưa đủ, bởi thứ tự đọc và focus có thể không thay đổi.

Khi lọc danh sách kết quả, có thể bổ sung một thông điệp như “Còn 4 kết quả” để người dùng hiểu trạng thái. Nếu kết quả đổi do tương tác động, có thể cần một vùng cập nhật trạng thái có cơ chế thông báo phù hợp với công nghệ hỗ trợ; không cần thêm `role="alert"` cho mọi thay đổi bình thường.

## 10. Ví dụ hoàn chỉnh: một danh sách bài học responsive

Yêu cầu: có tiêu đề rõ ràng, ba bài học được nhóm thành danh sách, trên màn hình rộng hiển thị thành các thẻ, trên màn hình nhỏ xếp dọc, và liên kết vẫn dùng được khi CSS hay JavaScript tải lỗi.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh sách bài học HTML | WEB_HTML</title>
  <meta
    name="description"
    content="Các bài học về cấu trúc trang, liên kết và biểu mẫu HTML.">
  <style>
    .lesson-list {
      display: grid;
      grid-template-columns: 1fr;
      gap: 1rem;
      list-style-type: disc;
      padding-inline-start: 1.5rem;
    }

    .lesson-list > li {
      border: 1px solid #888;
      border-radius: 0.5rem;
      padding: 0.75rem 1rem;
    }

    .lesson-list h3 {
      margin-block: 0 0.5rem;
    }

    @media (min-width: 48rem) {
      .lesson-list {
        grid-template-columns: repeat(3, minmax(0, 1fr));
      }
    }
  </style>
</head>
<body>
  <main>
    <h1>Lộ trình học HTML</h1>
    <p>Chọn bài học phù hợp với nội dung bạn đang tìm hiểu.</p>

    <section aria-labelledby="lessons-heading">
      <h2 id="lessons-heading">Các bài học hiện có</h2>

      <ul class="lesson-list">
        <li>
          <h3><a href="/html/cau-truc">Cấu trúc HTML</a></h3>
          <p>Tìm hiểu head, body và các phần tử ngữ nghĩa.</p>
        </li>
        <li>
          <h3><a href="/html/lien-ket">Liên kết</a></h3>
          <p>Tạo đường dẫn và tổ chức điều hướng.</p>
        </li>
        <li>
          <h3><a href="/html/bieu-mau">Biểu mẫu</a></h3>
          <p>Gắn nhãn trường nhập và gửi dữ liệu.</p>
        </li>
      </ul>
    </section>
  </main>
</body>
</html>
```

**Điểm cần quan sát:**

1. `ul` thể hiện ba bài học là một tập hợp; mỗi mục `li` chứa tiêu đề và đoạn mô tả của riêng nó.
2. CSS Grid đổi số cột nhưng không sắp xếp lại DOM. Thứ tự các liên kết vẫn theo trình tự HTML.
3. `h1`, `h2` và `h3` tạo cấu trúc tiêu đề, bổ sung cho ngữ nghĩa danh sách.
4. Liên kết `a href` điều hướng được mà không cần JavaScript tùy chỉnh; các URL chỉ là minh họa và cần triển khai thực tế.
5. Giữ marker trong mẫu giúp dễ nhận diện danh sách khi CSS hoạt động; nếu bỏ marker để theo thiết kế thẻ, cần kiểm tra ngữ nghĩa với công nghệ hỗ trợ.
6. Khi CSS bị lỗi, danh sách trở về cách hiển thị cơ bản theo chiều dọc nhưng **nội dung và quan hệ danh sách vẫn đọc được**.

Không cần dùng JavaScript để dựng lại danh sách theo kích thước màn hình. Media query đã đủ cho việc thay đổi cách bố trí; việc giữ cùng một HTML cũng hạn chế tình huống các bản desktop/mobile khác nhau về nội dung hoặc thứ tự.

## 11. Cách kiểm tra danh sách khi đổi giao diện

### 11.1. So sánh nguồn HTML và DOM

1. Mở **View Page Source** để xác nhận các phần tử `ul`/`ol`/`dl` có trong HTML đầu vào.
2. Mở **DevTools → Elements**, kiểm tra `li` có nằm trực tiếp trong `ul` hoặc `ol` đúng chỗ và các danh sách con có nằm trong `li` cha không.
3. Thay đổi kích thước viewport, áp dụng CSS responsive và quan sát liệu thứ tự các mục vẫn hợp lý.
4. Nếu JavaScript lọc hoặc sắp xếp, kiểm tra **DOM sau tương tác**, không chỉ nhìn ảnh chụp của trang.
5. Xem **Accessibility tree** hoặc công cụ kiểm tra trợ năng trong DevTools: vai trò danh sách và các mục có còn được thể hiện theo cách mong đợi không?

### 11.2. Thử với bàn phím và trình đọc màn hình

- Dùng **Tab** để đi qua các liên kết/nút trong danh sách. Thứ tự focus có khớp trật tự nhìn thấy và ý định thao tác không?
- Thử thay đổi kích thước màn hình và phóng to. Có mục nào bị cắt hoặc xuất hiện ở vị trí gây nhầm lẫn không?
- Với trình đọc màn hình có hỗ trợ điều hướng danh sách, kiểm tra xem danh sách có được công bố, các mục có được nhóm đúng và danh sách có thứ tự có được nhận diện phù hợp không.
- Nếu CSS đặt `list-style: none`, kiểm tra đặc biệt việc công bố vai trò danh sách ở những tổ hợp công nghệ mục tiêu. Không suy luận kết quả chỉ từ việc thẻ `ul` vẫn nằm trong DOM.

Lưu ý: tổ hợp trình duyệt và trình đọc màn hình khác nhau có thể công bố số mục, marker hoặc vai trò danh sách theo cách khác nhau. Mục tiêu là bảo đảm **mối quan hệ và thứ tự thông tin có thể hiểu được**, không ép mọi thiết bị đọc đúng cùng một câu.

### 11.3. Thử khi tài nguyên gặp lỗi

Tạm tắt CSS hoặc mô phỏng kết nối chậm:

- `ol` vẫn cho biết các bước có thứ tự?
- `ul` vẫn nhóm được các mục liên quan?
- `dl` vẫn biểu diễn rõ tên và mô tả?
- Liên kết trong từng `li` vẫn có `href` và đi đến đích?
- Khi ảnh minh họa nằm trong `li` bị lỗi, thuộc tính `alt` hoặc phần mô tả văn bản có đủ thông tin không?

Việc lập danh sách đúng ngay trong HTML giúp nội dung vẫn có cấu trúc khi các tài nguyên bên ngoài chưa tải xong.

## 12. Các ngộ nhận thường gặp

**“Bỏ dấu đầu dòng thì danh sách trở thành các đoạn văn.”** Về DOM, `ul` vẫn là `ul`. Tuy nhiên, một số tổ hợp trình duyệt – công nghệ hỗ trợ có thể không công bố danh sách như mong đợi nếu CSS bỏ marker; vì vậy cần kiểm tra.

**“Muốn giao diện thẻ thì phải đổi `li` thành `div`.”** Không. CSS Grid và Flexbox có thể dàn các `li` thành thẻ mà vẫn giữ cấu trúc danh sách.

**“`ol` chỉ khác `ul` ở kiểu dấu chấm hay con số.”** Khác biệt quan trọng là **thứ tự có ý nghĩa** hay không. Đây là quyết định nội dung, không phải quyết định kiểu chữ.

**“Dùng CSS `order` là đã sắp xếp lại danh sách.”** CSS có thể đổi vị trí nhìn thấy mà không đổi DOM hoặc thứ tự bàn phím; nếu thứ tự quan trọng, nên đổi dữ liệu và DOM.

**“Dùng `dl` là cách ngắn nhất để có hai cột.”** Chỉ dùng `dl` khi có quan hệ **thuật ngữ/tên – mô tả/giá trị**. Với bố cục chung, dùng CSS trên phần tử đúng ngữ nghĩa khác.

**“Có thể đặt `ul` con ngay dưới `ul` cha, không cần `li`.”** Cấu trúc lồng đúng là đặt danh sách con **bên trong mục `li`** tương ứng.

**“Thẻ trong DOM nghĩa là ai cũng sẽ thấy nó.”** CSS, trạng thái ẩn và accessibility tree có thể làm một mục không hiển thị hoặc không được công bố cho công nghệ hỗ trợ.

**“ARIA sửa được thứ tự đọc sai.”** ARIA không thay thế việc sắp xếp DOM hợp lý. Trước tiên hãy dùng HTML đúng, rồi mới bổ sung thuộc tính ARIA có mục đích rõ ràng khi cần.

## 13. Tự luyện tập

### Bài 1: Chọn danh sách theo ý nghĩa

Cho ba tình huống:

1. Danh sách công nghệ website sử dụng: HTML, CSS, JavaScript.
2. Quy trình tạo tài khoản: nhập email, đặt mật khẩu, xác nhận.
3. Thông tin sản phẩm: tên, giá, tình trạng.

Hãy chọn `ul`, `ol` hay `dl` cho từng trường hợp, giải thích tại sao. Sau đó cho biết nếu thiết kế đổi sang dạng thẻ hai cột, có cần đổi loại phần tử không.

### Bài 2: Sửa HTML chỉ có hình thức danh sách

Đoạn sau mô tả các bước thanh toán:

```html
<div>1. Kiểm tra giỏ hàng</div>
<div>2. Chọn cách thanh toán</div>
<div>3. Xác nhận đơn hàng</div>
```

Hãy viết lại bằng phần tử phù hợp và chỉ rõ vì sao không cần đưa số thủ công vào văn bản.

### Bài 3: Giữ cấu trúc khi đổi bố cục

Bạn có một `ul` gồm bốn `li` mô tả bốn lợi ích. Hãy viết CSS để chúng thành một cột khi màn hình hẹp và hai cột khi màn hình rộng. Không dùng `order` hoặc đổi thứ tự DOM.

### Bài 4: Phát hiện lỗi danh sách lồng

```html
<ul>
  <li>Frontend</li>
  <ul>
    <li>HTML</li>
    <li>CSS</li>
  </ul>
  <li>Backend</li>
</ul>
```

Hãy sửa cấu trúc để HTML và CSS thật sự là hai mục con của “Frontend”.

### Bài 5: Đánh giá khả năng tiếp cận

Một nhóm dùng `ul` cho menu, nhưng CSS đặt `list-style: none`, rồi sắp mục cuối lên đầu bằng `order: -1`. Hãy nêu hai nhóm rủi ro và hai cách kiểm tra cần làm.

### Bài 6: Chọn cấu trúc cho tên – giá trị

Bạn muốn hiển thị thông tin của tệp: “Tên: index.html”, “Ngôn ngữ: HTML”, “Trạng thái: Đã xuất bản”. Viết HTML có ý nghĩa và mô tả cách đặt từng cặp trên một hàng bằng CSS mà không đổi ngữ nghĩa.

### Đáp án tham khảo

**Bài 1:** (1) `ul` vì nhóm công nghệ không bắt buộc theo thứ tự; (2) `ol` vì thứ tự bước quan trọng; (3) `dl` nếu thực sự trình bày các cặp tên–giá trị. Đổi bố cục thành thẻ không thay đổi ý nghĩa dữ liệu, nên **giữ nguyên loại danh sách**.

**Bài 2:**

```html
<ol>
  <li>Kiểm tra giỏ hàng</li>
  <li>Chọn cách thanh toán</li>
  <li>Xác nhận đơn hàng</li>
</ol>
```

`ol` mang ngữ nghĩa có thứ tự; trình duyệt và CSS có thể trình bày marker phù hợp. Nếu thêm hoặc bớt bước, không phải tự sửa chuỗi “1.”, “2.”, “3.”.

**Bài 3:**

```css
.benefits {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1rem;
}

@media (min-width: 48rem) {
  .benefits {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
```

Giả sử HTML là `<ul class="benefits"><li>...</li>...</ul>`, CSS này chỉ đổi bố cục, giữ trật tự nguồn.

**Bài 4:**

```html
<ul>
  <li>
    Frontend
    <ul>
      <li>HTML</li>
      <li>CSS</li>
    </ul>
  </li>
  <li>Backend</li>
</ul>
```

`ul` con phải nằm trong `li` “Frontend”, đúng quan hệ phân cấp.

**Bài 5:** Rủi ro thứ nhất là một số công nghệ hỗ trợ có thể không công bố vai trò danh sách khi marker bị bỏ. Rủi ro thứ hai là `order` làm vị trí trực quan lệch thứ tự DOM/focus. Kiểm tra vai trò danh sách trong accessibility tree và trình đọc màn hình; đồng thời thử Tab và so sánh thứ tự trực quan với thứ tự đọc. Nếu thứ tự thực sự thay đổi, sửa **HTML/DOM**, không chỉ CSS.

**Bài 6:**

```html
<dl class="details">
  <div class="detail-row">
    <dt>Tên</dt>
    <dd>index.html</dd>
  </div>
  <div class="detail-row">
    <dt>Ngôn ngữ</dt>
    <dd>HTML</dd>
  </div>
  <div class="detail-row">
    <dt>Trạng thái</dt>
    <dd>Đã xuất bản</dd>
  </div>
</dl>
```

Áp dụng `.detail-row { display: grid; grid-template-columns: 1fr 2fr; }` để đặt tên và mô tả trong cùng hàng, có thể đổi thành một cột ở màn hình nhỏ. Nhờ mỗi cặp `dt`/`dd` vẫn nằm trong `dl`, mối quan hệ dữ liệu được giữ lại.

## 14. Checklist trước khi hoàn thiện giao diện

1. **Chọn đúng loại:** có cần thứ tự (`ol`), tập hợp không thứ tự (`ul`) hay cặp tên–mô tả (`dl`) không?
2. **Lồng đúng:** mọi `li` có thuộc danh sách phù hợp; danh sách con có nằm trong `li` cha không?
3. **Không giả danh sách:** các dấu chấm hoặc số thủ công có được thay bằng phần tử HTML đúng ý nghĩa không?
4. **Responsive:** thay đổi số cột và kiểu thẻ có giữ nguyên quan hệ danh sách không?
5. **Thứ tự đọc:** CSS `order`, vị trí Grid hoặc JavaScript có làm người đọc gặp trật tự bất nhất không?
6. **Marker:** nếu bỏ `list-style`, đã kiểm tra công bố danh sách trên công nghệ hỗ trợ mục tiêu chưa?
7. **Ẩn/hiện:** mục bị lọc hoặc ẩn có tạo khác biệt khó hiểu giữa giao diện và cây trợ năng không?
8. **Tương tác:** liên kết/nút trong mục danh sách có hành vi bàn phím chuẩn và tên dễ hiểu không?
9. **Tải lỗi:** khi CSS/JavaScript không hoạt động, người đọc vẫn thấy tập hợp và thứ tự nội dung chứ?
10. **Dữ liệu động:** khi mục được thêm/xóa/sắp xếp, DOM có tiếp tục giữ cấu trúc danh sách đúng không?

**Nguyên tắc cốt lõi:** HTML mô tả **các mục liên quan với nhau như thế nào**; CSS quyết định **chúng trông ra sao**. Khi xuất phát từ `ul`, `ol` hoặc `dl` đúng ý nghĩa rồi chỉ thay bố cục, màu và khoảng cách một cách có kiểm soát, trang vừa thích ứng với nhiều màn hình vừa duy trì cấu trúc rõ ràng cho trình duyệt và người dùng công nghệ hỗ trợ.
