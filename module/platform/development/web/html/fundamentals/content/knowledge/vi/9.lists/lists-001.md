# `ul` cho nhóm mục không có thứ tự

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao `<ul>` là phần tử **danh sách không thứ tự** và cách nó khác với những dòng văn bản chỉ được thêm dấu chấm đầu dòng bằng tay.
- Viết cấu trúc `ul`/`li` đúng, biết mỗi mục có thể chứa liên kết, đoạn văn và các phần tử HTML khác.
- Chọn `ul` thay vì `ol`, `dl` hay các đoạn văn độc lập khi thứ tự các mục không quyết định ý nghĩa.
- Tạo danh sách lồng nhau đúng cấp bậc, biết điều gì xảy ra khi viết sai cấu trúc.
- Dùng danh sách trong điều hướng, nhóm tiện ích, thông tin cần chuẩn bị và kết quả tìm kiếm mà vẫn giữ nội dung dễ tiếp cận.
- Tùy biến dấu đầu dòng bằng CSS mà không đánh mất ý nghĩa của danh sách; kiểm tra trang khi CSS, JavaScript hay tài nguyên mạng gặp lỗi.

## 1. Danh sách không thứ tự là gì?

Trong HTML, `ul` là viết tắt của *unordered list*: một tập hợp các mục có cùng một mối quan hệ chủ đề nhưng **thứ tự không phải điều kiện quyết định cách hiểu nội dung**. Mỗi mục thường được đánh dấu bằng phần tử `li` (*list item*).

Ví dụ, thông tin “Phòng có Wi-Fi, cửa sổ và chỗ để xe” có thể được biểu diễn như sau:

```html
<h2>Tiện ích của phòng</h2>
<ul>
  <li>Wi-Fi</li>
  <li>Cửa sổ đón ánh sáng</li>
  <li>Chỗ để xe</li>
</ul>
```

Người dùng hiểu rằng đây là **ba tiện ích cùng nhóm**. Việc đổi vị trí “Wi-Fi” và “Chỗ để xe” không làm mất ý nghĩa của danh sách. Trình duyệt thường hiển thị mỗi `li` trên một dòng với dấu đầu dòng, nhưng **dấu đầu dòng là kiểu trình bày**, không phải bản chất của cấu trúc.

So sánh với văn bản gõ dấu đầu dòng bằng tay:

```html
<!-- Có vẻ là danh sách, nhưng chỉ là các dòng văn bản -->
<p>• Wi-Fi<br>• Cửa sổ<br>• Chỗ để xe</p>
```

Đoạn mã thứ hai không tạo các phần tử `li`, vì vậy phần mềm đọc tài liệu không có cùng thông tin cấu trúc để nhận biết đây là nhóm ba mục. Nếu cần danh sách thật, viết `ul`/`li` ngay từ đầu.

> Quy tắc chọn: **Dùng `ul` khi các mục thuộc cùng một nhóm và không cần thứ tự để hiểu hoặc thực hiện nội dung.** Nếu trình tự là thành phần thiết yếu, hãy cân nhắc `ol`.

## 2. Cú pháp và cây phần tử

Mẫu cơ bản:

```html
<ul>
  <li>Mục thứ nhất</li>
  <li>Mục thứ hai</li>
  <li>Mục thứ ba</li>
</ul>
```

- `<ul>` mở đầu và `</ul>` kết thúc nhóm mục.
- Mỗi `<li>...</li>` biểu diễn **một mục** riêng của danh sách.
- Nội dung bên trong `li` có thể là văn bản hoặc nhiều phần tử HTML phù hợp: `a`, `p`, `strong`, `img`, danh sách con, v.v.
- Con trực tiếp thông thường của `ul` phải là `li`. HTML cũng cho phép một số phần tử hỗ trợ script như `script` và `template` trong những trường hợp liên quan; chúng không thay thế mục danh sách.
- `li` có thẻ đóng có thể được lược bỏ trong một số trường hợp theo quy tắc HTML, nhưng nên viết `</li>` tường minh để giảm lỗi khi chỉnh sửa và lồng danh sách.

Cây DOM của ví dụ:

```text
ul
├── li
│   └── "Mục thứ nhất"
├── li
│   └── "Mục thứ hai"
└── li
    └── "Mục thứ ba"
```

Trình duyệt phân tích mã HTML thành các nút DOM. JavaScript có thể tìm danh sách và các mục bằng `document.querySelector('ul')` hoặc `querySelectorAll('li')`. Công nghệ hỗ trợ có thể sử dụng cấu trúc danh sách để giúp người nghe biết họ đang ở trong một nhóm nhiều mục.

### Một mục có thể chứa nhiều phần tử

```html
<ul>
  <li>
    <strong>Phòng 101</strong>
    <p>Diện tích 28 m², có cửa sổ.</p>
    <a href="/phong/101">Xem chi tiết phòng 101</a>
  </li>
  <li>
    <strong>Phòng 102</strong>
    <p>Diện tích 32 m², có ban công.</p>
    <a href="/phong/102">Xem chi tiết phòng 102</a>
  </li>
</ul>
```

`li` không chỉ dành cho một từ hoặc một dòng. Nó có thể nhóm tất cả nội dung liên quan đến **một kết quả**; đặt liên kết trong từng mục giúp người dùng biết đích của hành động. Những URL trong bài chỉ là ví dụ và cần có trang đích thực sự để hoạt động trong sản phẩm.

## 3. Khi nào chọn `ul`, `ol` hoặc `dl`?

Ba loại danh sách phổ biến biểu diễn những quan hệ khác nhau:

| Trường hợp | Phần tử | Lý do |
| --- | --- | --- |
| Các tiện ích có sẵn: Wi-Fi, máy lạnh, chỗ để xe. | `ul` | Mỗi tiện ích thuộc cùng nhóm, không có trình tự bắt buộc. |
| Các bước kiểm tra phòng: hẹn lịch, đến xem, xác nhận điều kiện. | `ol` | Có trình tự thực hiện cần giữ rõ. |
| Danh sách các loại giấy tờ cần mang khi đến xem phòng. | `ul` | Là tập hợp cần chuẩn bị, không cần thứ tự. |
| Kết quả xếp hạng ưu tiên số 1, số 2, số 3. | `ol` | Vị trí có ý nghĩa về thứ bậc/xếp hạng. |
| Thuật ngữ và mô tả tương ứng, như “Tiền cọc” → giải thích. | `dl` | Là quan hệ tên/giá trị hoặc thuật ngữ/mô tả, không chỉ nhóm các mục. |
| Những đường dẫn điều hướng trong một khu vực `nav`. | Thường `ul` | Các liên kết là một nhóm lựa chọn, không có số thứ tự. |

Ví dụ `ol` có thứ tự:

```html
<h2>Quy trình xem phòng</h2>
<ol>
  <li>Liên hệ để hẹn lịch.</li>
  <li>Đến xem phòng và kiểm tra thiết bị.</li>
  <li>Xác nhận điều khoản trước khi đặt cọc.</li>
</ol>
```

Đổi thứ tự các mục ở ví dụ này có thể làm quy trình thiếu hợp lý. Vì vậy, dùng `ol` để biểu diễn quan hệ trình tự. **`ul` không mang ý nghĩa “các mục không bao giờ thay đổi vị trí”**: DOM và CSS vẫn hiển thị chúng theo một trình tự nhất định, chỉ là vị trí không truyền đạt thứ hạng hoặc bước bắt buộc.

Ví dụ `dl`:

```html
<dl>
  <dt>Tiền cọc</dt>
  <dd>Khoản tiền đặt trước theo thỏa thuận khi thuê.</dd>
  <dt>Phí dịch vụ</dt>
  <dd>Khoản phí cho một số dịch vụ ngoài tiền thuê, nếu có.</dd>
</dl>
```

Không nên chọn `ul` chỉ vì trình duyệt mặc định vẽ dấu chấm; hãy chọn dựa trên quan hệ dữ liệu.

## 4. Danh sách lồng nhau thể hiện nhóm con

Một mục có thể bao gồm một danh sách `ul` khác. Điều quan trọng là **danh sách con phải nằm bên trong `li` của danh sách cha**.

```html
<h2>Tiện ích của khu nhà</h2>
<ul>
  <li>
    Trong phòng
    <ul>
      <li>Máy lạnh</li>
      <li>Bàn làm việc</li>
    </ul>
  </li>
  <li>
    Khu vực chung
    <ul>
      <li>Chỗ để xe</li>
      <li>Máy giặt</li>
    </ul>
  </li>
</ul>
```

Mô hình:

```text
ul (tiện ích khu nhà)
├── li: Trong phòng
│   └── ul
│       ├── li: Máy lạnh
│       └── li: Bàn làm việc
└── li: Khu vực chung
    └── ul
        ├── li: Chỗ để xe
        └── li: Máy giặt
```

**Viết sai thường gặp:**

```html
<!-- Sai cấu trúc: ul con đứng ngay dưới ul cha -->
<ul>
  <li>Trong phòng</li>
  <ul>
    <li>Máy lạnh</li>
  </ul>
</ul>
```

`ul` con ở đây không nằm trong mục “Trong phòng”. Đây không phải cấu trúc lồng danh sách phù hợp; trình duyệt có thể dựng DOM khác với quan hệ mà người viết muốn diễn đạt. Cách đúng là di chuyển toàn bộ `ul` con vào trong `li` tương ứng.

### Có thể phối hợp `ul` và `ol`

Khi một mục của danh sách không thứ tự chứa một quy trình gồm các bước có thứ tự, danh sách con có thể là `ol`:

```html
<ul>
  <li>
    Hồ sơ cần chuẩn bị
    <ul>
      <li>Giấy tờ xác minh danh tính theo yêu cầu hợp pháp.</li>
      <li>Thông tin liên hệ.</li>
    </ul>
  </li>
  <li>
    Các bước xác nhận lịch
    <ol>
      <li>Chọn ngày xem phòng.</li>
      <li>Nhận xác nhận từ bên cho thuê.</li>
    </ol>
  </li>
</ul>
```

Không cần mọi cấp của một cấu trúc lồng nhau đều là `ul`. Hãy xác định thứ tự có ý nghĩa hay không ở **từng nhóm**.

Tránh lồng quá nhiều cấp trong một trang ngắn. Nếu cấu trúc sâu làm người đọc khó theo dõi, cân nhắc chia thành những mục có tiêu đề rõ ràng.

## 5. Danh sách liên kết trong vùng điều hướng

`nav` đánh dấu khu vực chứa những liên kết điều hướng quan trọng. Một `ul` bên trong có thể nhóm các lựa chọn điều hướng lại với nhau:

```html
<header>
  <a href="/">Trang chủ</a>
  <nav aria-label="Điều hướng chính">
    <ul>
      <li><a href="/phong">Danh sách phòng</a></li>
      <li><a href="/cam-nang">Cẩm nang thuê phòng</a></li>
      <li><a href="/lien-he">Liên hệ</a></li>
    </ul>
  </nav>
</header>
```

Đây là danh sách các **đích điều hướng ngang hàng**. Không cần dùng thứ tự 1, 2, 3. Người dùng vẫn có thể mở liên kết theo cơ chế trình duyệt kể cả khi JavaScript chưa tải.

Một số lưu ý:

- `nav` mô tả **vai trò vùng điều hướng**, `ul` mô tả **nhóm các mục** và `a href` mô tả **đường dẫn có thể truy cập**. Ba phần tử phục vụ những mục đích khác nhau.
- Nếu có nhiều vùng `nav` (ví dụ điều hướng chính và mục lục bài viết), dùng nhãn phân biệt như `aria-label="Điều hướng chính"` và `aria-label="Mục lục bài viết"` khi cần.
- Nếu cần chỉ rõ trang hiện tại, có thể thêm `aria-current="page"` vào liên kết đang ứng với trang đó.
- Một nút mở/đóng menu cần dùng `button` có trạng thái phù hợp; đừng gắn xử lý nhấp lên `li` và bỏ mất khả năng dùng bàn phím.
- Không phải mọi `nav` đều bắt buộc chứa `ul`; dùng `ul` khi việc nhóm các liên kết thành danh sách giúp người đọc hiểu cấu trúc.

Ví dụ trang hiện tại:

```html
<nav aria-label="Điều hướng chính">
  <ul>
    <li><a href="/phong" aria-current="page">Danh sách phòng</a></li>
    <li><a href="/cam-nang">Cẩm nang</a></li>
  </ul>
</nav>
```

Không cần thêm `role="list"` hay `role="listitem"` khi đang dùng `ul`/`li` mặc định. Ngữ nghĩa danh sách đã có sẵn trong HTML.

## 6. Trình bày dấu đầu dòng bằng CSS

Kiểu mặc định của trình duyệt thường đặt dấu đầu dòng trước mỗi `li`. CSS có thể thay đổi dấu, khoảng cách, màu sắc và bố cục mà **không làm thay đổi việc các mục có quan hệ danh sách trong mã HTML**.

```html
<ul class="danh-sach-tien-ich">
  <li>Wi-Fi</li>
  <li>Máy lạnh</li>
  <li>Chỗ để xe</li>
</ul>
```

```css
.danh-sach-tien-ich {
  list-style-type: square;
  padding-inline-start: 1.5rem;
}

.danh-sach-tien-ich li {
  margin-block: 0.35rem;
}

.danh-sach-tien-ich li::marker {
  color: #245b82;
}
```

- `list-style-type` chọn kiểu dấu như `disc`, `circle` hoặc `square`.
- `padding-inline-start` tạo khoảng trống theo đầu dòng trong hướng viết hiện tại; linh hoạt hơn việc cố định luôn ở phía trái.
- `::marker` cho phép định dạng một số thuộc tính của dấu mục, nhưng phạm vi thuộc tính hỗ trợ không giống phần tử thông thường.

Nếu chỉ muốn đổi dấu đầu dòng cho một nhóm, hãy dùng `class` trên `ul` thay vì áp dụng quy tắc CSS toàn cục cho tất cả danh sách.

### Khi muốn bỏ dấu đầu dòng

Trong một thanh điều hướng, người phát triển thường muốn các liên kết nằm cạnh nhau và không có dấu:

```css
.dieu-huong ul {
  display: flex;
  gap: 1rem;
  margin: 0;
  padding: 0;
  list-style: none;
}
```

Việc đặt `display: flex` **không biến danh sách thành một loạt phần tử vô nghĩa** trong mã HTML. Tuy nhiên, trên một số kết hợp trình duyệt và công nghệ hỗ trợ (đặc biệt một số phiên bản Safari/VoiceOver), việc đặt `list-style: none` có thể làm thông tin danh sách không được công bố như mong đợi. Với danh sách nội dung, nên cân nhắc giữ dấu; với danh sách điều hướng, hãy thử nghiệm thực tế bằng bàn phím và trình đọc màn hình. Nếu xác nhận mất ngữ nghĩa danh sách và cần khắc phục, có thể kiểm tra giải pháp `role="list"` trên `ul` trong bối cảnh đó, thay vì thêm ARIA một cách máy móc khắp nơi.

**Không dùng ký tự “•” nhập bằng tay chỉ để thay dấu CSS.** Nếu muốn kiểu dấu khác, dùng CSS để thay đổi hình thức của danh sách thật. Cũng cần tránh dùng màu sắc hoặc biểu tượng đơn lẻ để truyền đạt trạng thái quan trọng, chẳng hạn “đã có” so với “chưa có”; hãy ghi rõ bằng văn bản.

### Những thuộc tính không dành cho `ul`

`ul` không có ý nghĩa đánh số khởi đầu như `start` hoặc đảo chiều như `reversed` của `ol`. Nếu cần danh sách được xếp theo thứ tự và số thứ tự mang ý nghĩa, hãy dùng `ol`. Thuộc tính `type` dùng để chọn kiểu dấu của `ul` là cách cũ không nên dùng trong HTML hiện đại; hãy tùy chỉnh qua CSS.

## 7. Danh sách trong trang thực tế: ví dụ hoàn chỉnh

Trang minh họa dưới đây dùng danh sách để nhóm tiện ích, liên kết điều hướng và những thứ cần chuẩn bị. Nội dung cốt lõi được viết ngay trong HTML, nên có thể đọc được ngay cả khi script tải chậm.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng 101 – Tiện ích và thông tin | Ví dụ</title>
    <style>
      .menu ul {
        display: flex;
        flex-wrap: wrap;
        gap: 1rem;
        list-style: none;
        margin: 0;
        padding: 0;
      }

      .tien-ich {
        list-style-type: square;
        padding-inline-start: 1.5rem;
      }
    </style>
  </head>
  <body>
    <header>
      <h1>Phòng 101</h1>
      <nav class="menu" aria-label="Mục lục trang">
        <ul>
          <li><a href="#gioi-thieu">Giới thiệu</a></li>
          <li><a href="#tien-ich">Tiện ích</a></li>
          <li><a href="#can-chuan-bi">Cần chuẩn bị</a></li>
        </ul>
      </nav>
    </header>

    <main>
      <section id="gioi-thieu" aria-labelledby="tieu-de-gioi-thieu">
        <h2 id="tieu-de-gioi-thieu">Giới thiệu</h2>
        <p>Phòng minh họa có diện tích 28 m².</p>
      </section>

      <section id="tien-ich" aria-labelledby="tieu-de-tien-ich">
        <h2 id="tieu-de-tien-ich">Tiện ích</h2>
        <ul class="tien-ich">
          <li>Wi-Fi</li>
          <li>Máy lạnh</li>
          <li>Chỗ để xe</li>
          <li>
            Khu vực sinh hoạt chung
            <ul>
              <li>Máy giặt</li>
              <li>Không gian phơi đồ</li>
            </ul>
          </li>
        </ul>
      </section>

      <section id="can-chuan-bi" aria-labelledby="tieu-de-chuan-bi">
        <h2 id="tieu-de-chuan-bi">Cần chuẩn bị khi đi xem phòng</h2>
        <p>Những thông tin nên có sẵn:</p>
        <ul>
          <li>Ngân sách tối đa mỗi tháng.</li>
          <li>Khu vực và thời gian muốn thuê.</li>
          <li>Câu hỏi về giá điện, nước và tiền cọc.</li>
        </ul>
        <p><a href="/lien-he?phong=101">Liên hệ để xem phòng 101</a></p>
      </section>
    </main>

    <footer>
      <p>Thông tin chỉ để minh họa cấu trúc HTML.</p>
    </footer>
  </body>
</html>
```

Điều đáng quan sát:

1. `header` và `nav` cho người đọc biết khu vực điều hướng; `ul` gom các liên kết; `a href` đảm bảo liên kết hoạt động không cần JavaScript.
2. Hai `section` chứa các danh sách với tiêu đề rõ ràng. Tiêu đề không nằm trực tiếp trong `ul`, mà đặt trước danh sách để dễ hiểu.
3. Tiện ích chung có danh sách `ul` con **nằm trong `li` “Khu vực sinh hoạt chung”**, giữ đúng quan hệ nhóm con.
4. CSS làm menu nằm ngang và đổi kiểu dấu của danh sách tiện ích; nếu CSS bị chặn, các mục và liên kết vẫn có cấu trúc HTML rõ ràng.
5. `id` của mỗi `section` hỗ trợ liên kết tới vị trí trên trang; các nhãn `aria-labelledby` trỏ đến `h2` tương ứng, không thay thế tiêu đề.
6. Không cần thêm JavaScript chỉ để hiển thị các danh sách tĩnh này.

## 8. Khả năng tiếp cận và hoạt động khi tải chậm

### Danh sách có cấu trúc giúp điều hướng thông tin

Một số trình đọc màn hình có thể công bố một danh sách và số lượng mục, đồng thời hỗ trợ người dùng di chuyển giữa các mục. Việc công bố cụ thể phụ thuộc tổ hợp trình duyệt, công nghệ hỗ trợ và các kiểu CSS. Người dùng thông thường cũng dễ quét nhanh nhóm thông tin hơn khi có dấu đầu dòng, khoảng cách và tiêu đề rõ.

Những cách viết nên ưu tiên:

- Đặt tiêu đề `h2`/`h3` trước danh sách khi nội dung cần một tên nhóm.
- Dùng `li` cho từng mục thật; không gom ba mục vào cùng một `li` rồi phân tách bằng `<br>`.
- Giữ văn bản liên kết mô tả được đích, ví dụ “Xem phòng 101” thay vì ba liên kết đều ghi “Xem thêm”.
- Nếu mỗi mục có điều kiện hoặc giá, đặt thông tin đó cùng trong `li` tương ứng để người đọc không phải đoán mối liên hệ.
- Tránh nhét danh sách vào những cấu trúc không hợp lệ; kiểm tra DOM bằng DevTools.

### Nội dung cốt lõi trong HTML ban đầu

Nếu tiện ích hay liên kết chính đã biết khi tạo trang, có thể trả chúng ngay trong HTML từ máy chủ hoặc bản HTML dựng sẵn. Khi CSS tải chậm, trình duyệt vẫn có thể hiển thị dấu đầu dòng mặc định. Khi JavaScript gặp lỗi, các liên kết thật vẫn hoạt động theo hành vi của HTML.

Tránh xây dựng danh sách thông tin quan trọng chỉ qua JavaScript nếu không có phương án tải hoặc lỗi phù hợp:

```html
<!-- Ví dụ thiếu thông tin nếu script tải thất bại -->
<h2>Tiện ích</h2>
<ul id="tien-ich"></ul>
<script src="/tai-tien-ich.js"></script>
```

Với nội dung có thể cung cấp ngay, nên đưa các mục vào HTML trước:

```html
<h2>Tiện ích</h2>
<ul id="tien-ich">
  <li>Wi-Fi</li>
  <li>Chỗ để xe</li>
</ul>
```

Đối với danh sách thật sự phải tải từ API, hãy hiển thị trạng thái đang tải và thông báo lỗi **bằng văn bản** khi không nhận được dữ liệu. Cần phân biệt “không có mục nào” với “không tải được dữ liệu”; đừng để danh sách trống khiến người dùng đoán.

### Thêm mục bằng DOM khi cần

JavaScript có thể bổ sung một mục vào danh sách đã tồn tại:

```html
<h2>Tiện ích bổ sung</h2>
<ul id="tien-ich-bo-sung">
  <li>Wi-Fi</li>
</ul>
<button id="them-tien-ich" type="button">Thêm máy giặt</button>

<script>
  const danhSach = document.getElementById('tien-ich-bo-sung');
  const nutThem = document.getElementById('them-tien-ich');

  if (danhSach && nutThem) {
    nutThem.addEventListener('click', () => {
      if (danhSach.querySelector('[data-id="may-giat"]')) return;
      const muc = document.createElement('li');
      muc.dataset.id = 'may-giat';
      muc.textContent = 'Máy giặt';
      danhSach.append(muc);
    });
  }
</script>
```

Đoạn mã tạo `li` bằng DOM API và chèn vào `ul`. Dùng `textContent` để đưa văn bản vào an toàn khi không cần HTML động. Đây là cải tiến tương tác; nếu JavaScript tắt thì mục Wi-Fi ban đầu vẫn hiển thị và danh sách vẫn hợp lệ. Với cập nhật cần thông báo cho người dùng trình đọc màn hình, có thể bổ sung cơ chế thông báo trạng thái phù hợp, thay vì mặc định rằng mọi thay đổi DOM đều được đọc.

## 9. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây vấn đề? | Cách sửa |
| --- | --- | --- |
| Dùng dấu “•” và `<br>` trong `p` thay danh sách. | Không tạo cấu trúc mục danh sách trong DOM. | Dùng `ul` và mỗi `li` cho một mục. |
| Đặt `<p>Tiện ích</p>` trực tiếp bên trong `ul`. | `p` không phải mục con trực tiếp hợp lệ của `ul`. | Đặt tiêu đề/đoạn giới thiệu trước `ul` hoặc trong một `li` nếu thuộc mục đó. |
| Đặt `ul` con cạnh `li` cha. | Quan hệ cha–con bị sai. | Đặt danh sách con **trong** `li` của mục cha. |
| Dùng `ul` cho quy trình phải theo bước. | Không thể hiện được ý nghĩa thứ tự. | Dùng `ol`. |
| Dùng `div` với `class="li"` để mô phỏng mục. | Chỉ tạo kiểu, không tạo ngữ nghĩa mục danh sách. | Dùng `li` thật trong `ul`. |
| Dùng `<li>` đứng một mình ngoài `ul`/`ol`. | Không nằm trong ngữ cảnh danh sách phù hợp. | Bọc các mục trong danh sách đúng loại. |
| Thêm `start="5"` hoặc `reversed` lên `ul`. | Đây không phải cách đánh số danh sách không thứ tự. | Nếu cần đánh số có ý nghĩa, dùng `ol` với thuộc tính thích hợp. |
| Xóa toàn bộ dấu đầu dòng chỉ để hợp thiết kế. | Có thể làm danh sách khó quét và gây khác biệt về công bố ngữ nghĩa ở một số công nghệ hỗ trợ. | Xem xét bối cảnh, giữ dấu nếu hữu ích, kiểm tra accessibility thực tế. |
| Liên kết chỉ nằm trong `onclick` của `li`. | Hành vi bàn phím, ngữ nghĩa và fallback có thể kém. | Dùng `a href` cho điều hướng, `button` cho thao tác. |
| Màn hình hiển thị `ul` rỗng khi API lỗi. | Không phân biệt được lỗi tải với danh sách thực sự không có dữ liệu. | Thông báo trạng thái tải/lỗi, có phương án dự phòng. |

## 10. Bài thực hành: sửa danh sách tiện ích

Một trang mô tả phòng hiện có mã:

```html
<h2>Tiện ích</h2>
<p>• Wi-Fi<br>• Máy lạnh<br>• Chỗ để xe</p>

<h2>Khu vực chung</h2>
<ul>
  <li>Chỗ để xe</li>
  <ul>
    <li>Camera an ninh</li>
    <li>Máy giặt</li>
  </ul>
</ul>

<h2>Liên kết</h2>
<div>
  <span onclick="location.href='/phong'">Danh sách phòng</span>
  <span onclick="location.href='/lien-he'">Liên hệ</span>
</div>
```

**Yêu cầu:**

1. Đổi nhóm ba tiện ích thành `ul`/`li` đúng ngữ nghĩa, không dùng ký tự “•” thủ công.
2. Sửa danh sách “Khu vực chung” để “Camera an ninh” và “Máy giặt” là nhóm con thuộc mục “Chỗ để xe”, nếu ý định của trang đúng là hai tiện ích nằm ở khu vực đó.
3. Chuyển nhóm liên kết thành vùng điều hướng với những liên kết `a href` thực sự dùng được khi JavaScript tắt.
4. Thêm kiểu dấu `square` cho danh sách tiện ích bằng CSS mà không đổi cấu trúc HTML.
5. Giải thích trường hợp nào nên đổi một `ul` thành `ol`.

### Đáp án gợi ý để tự đối chiếu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thông tin tiện ích phòng</title>
    <style>
      .tien-ich { list-style-type: square; }
    </style>
  </head>
  <body>
    <main>
      <h1>Thông tin phòng</h1>
      <h2>Tiện ích</h2>
      <ul class="tien-ich">
        <li>Wi-Fi</li>
        <li>Máy lạnh</li>
        <li>Chỗ để xe</li>
      </ul>

      <h2>Khu vực chung</h2>
      <ul>
        <li>
          Chỗ để xe
          <ul>
            <li>Camera an ninh</li>
            <li>Máy giặt</li>
          </ul>
        </li>
      </ul>

      <nav aria-label="Liên kết liên quan">
        <ul>
          <li><a href="/phong">Danh sách phòng</a></li>
          <li><a href="/lien-he">Liên hệ</a></li>
        </ul>
      </nav>
    </main>
  </body>
</html>
```

Các mục tiện ích là những lựa chọn ngang hàng, nên `ul` phù hợp. Danh sách con đã được đặt bên trong `li` cha. Các liên kết có `href` thay cho hành vi `onclick` trên `span`, nên vẫn hoạt động theo cơ chế HTML nếu đường dẫn đích tồn tại. CSS chỉ thay đổi kiểu dấu, không thay đổi quan hệ danh sách.

**Lưu ý về dữ liệu tình huống:** “Camera an ninh” và “Máy giặt” không nhất thiết là **thành phần của chỗ để xe** trên một website thật. Nếu đây là ba tiện ích ngang hàng của khu vực chung, lời giải chính xác hơn sẽ là ba `li` cùng cấp trong `ul`, không lồng chúng dưới “Chỗ để xe”. Cấp bậc phải phản ánh **quan hệ nội dung thực**, không chỉ thỏa mãn hình thức thụt đầu dòng.

Nếu các mục có thứ tự bắt buộc, ví dụ “Chọn phòng → Hẹn lịch → Đến xem”, nên chuyển nhóm đó sang `ol`.

### Tự kiểm tra

1. Mở tệp HTML trong trình duyệt, kiểm tra tên trang, các nhóm tiện ích và liên kết.
2. Trong DevTools → **Elements**, xác nhận mỗi `ul` có các `li` con phù hợp; danh sách con nằm bên trong đúng `li` cha.
3. Tắt CSS hoặc chặn stylesheet: danh sách vẫn được nhóm rõ ràng và hiển thị dấu mặc định không?
4. Tắt JavaScript rồi tải lại: liên kết `/phong` và `/lien-he` có thể được nhấp hoặc mở bằng bàn phím không (giả sử đường dẫn được máy chủ hỗ trợ)?
5. Dùng bàn phím di chuyển qua các liên kết; nếu có công cụ đọc màn hình, kiểm tra các nhóm danh sách được công bố dễ hiểu.

## Ghi nhớ

`ul` mô tả **một nhóm mục không có thứ tự bắt buộc**; `li` mô tả từng mục. Các phần tử này cho trình duyệt và công nghệ hỗ trợ biết **quan hệ danh sách**, còn CSS quyết định cách trình bày dấu đầu dòng và bố cục. Để lồng danh sách, đặt danh sách con bên trong một `li` của cấp cha. Chọn `ol` nếu vị trí hay trình tự có ý nghĩa, `dl` nếu cần quan hệ tên–mô tả. Khi nội dung và liên kết được viết ngay trong HTML, trang vẫn truyền đạt thông tin hữu ích nếu CSS, JavaScript hoặc một số tài nguyên tải chậm hay gặp lỗi.
