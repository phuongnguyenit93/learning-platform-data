# Giữ bảng có thể đọc khi màn hình nhỏ hoặc cách trình bày thay đổi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một bảng dữ liệu vẫn phải thể hiện đúng **quan hệ giữa ô dữ liệu, hàng và cột** khi được mở trên điện thoại, phóng to, in ra hoặc hiển thị khi CSS chưa tải.
- Dùng `table`, `caption`, `thead`, `tbody`, `tr`, `th`, `td` và `scope` để tạo cấu trúc dữ liệu dễ hiểu cho cả người nhìn và công nghệ hỗ trợ.
- Chọn phương án hiển thị phù hợp với bảng rộng: cho chữ xuống dòng, giảm khoảng đệm có kiểm soát, tạo **vùng cuộn ngang riêng** hoặc trình bày dữ liệu theo cấu trúc khác khi có lý do.
- Thiết kế vùng cuộn ngang có chỉ dẫn rõ, có thể sử dụng bằng bàn phím và không làm mất tiêu đề cột.
- Tránh những cách xử lý gây mất nghĩa: ẩn cột quan trọng, xóa tiêu đề, cắt nội dung bằng dấu ba chấm hoặc biến tất cả ô thành những khối không còn quan hệ rõ ràng.
- Kiểm tra khi màn hình nhỏ, phóng to, tăng cỡ chữ, tắt CSS/JavaScript hoặc có dữ liệu dài và tài nguyên tải chậm.

## 1. Vấn đề: bảng rộng hơn vùng nhìn

Giả sử trang tìm phòng của ứng dụng cho thuê hiển thị một bảng so sánh gồm **mã phòng, khu vực, diện tích, giá thuê, tiền cọc và phí dịch vụ**. Trên màn hình lớn, người dùng nhìn thấy các cột cạnh nhau. Nhưng trên điện thoại, tổng chiều rộng của sáu cột có thể vượt quá khung nhìn:

```text
Màn hình rộng:
┌────────┬──────────┬─────────┬───────────┬───────────┬───────────┐
│ Phòng  │ Khu vực  │ Diện tích│ Giá thuê  │ Tiền cọc  │ Phí khác   │
├────────┼──────────┼─────────┼───────────┼───────────┼───────────┤
│ 201    │ Quận 3   │ 24 m²   │ 4.500.000 │ 4.500.000 │ Theo thực tế│
└────────┴──────────┴─────────┴───────────┴───────────┴───────────┘

Màn hình hẹp (minh họa):
┌──────────────────────┐
│ Phòng  Khu vực  Diện…│ → còn các cột ở bên phải
└──────────────────────┘
```

Nếu lập trình viên chỉ đặt một chiều rộng cố định cho bảng, có thể xảy ra:

- Toàn bộ trang xuất hiện thanh cuộn ngang, khiến cả tiêu đề và nút liên hệ trôi khỏi màn hình.
- Một số ô bị cắt hoặc che; người dùng thấy giá tiền nhưng không biết giá đó thuộc cột **Giá thuê** hay **Tiền cọc**.
- Văn bản bị ép quá hẹp thành những dòng khó đọc.
- Các cột bị ẩn theo CSS dù chứa thông tin quan trọng cho quyết định của người dùng.
- Công nghệ hỗ trợ khó xác định hàng/cột nếu tác giả thay cấu trúc bảng bằng những khối `div` không có quan hệ dữ liệu.

**Mục tiêu không phải nhét bằng được mọi cột vào một dòng màn hình.** Mục tiêu là giữ thông tin đầy đủ, có thể định hướng và đọc đúng quan hệ hàng–cột trên các cách trình bày khác nhau.

## 2. Cấu trúc ngữ nghĩa là nền tảng của bảng linh hoạt

Bắt đầu từ một bảng HTML hợp lệ trước khi dùng CSS:

```html
<table>
  <caption>So sánh ba phòng đang được giới thiệu</caption>
  <thead>
    <tr>
      <th scope="col">Phòng</th>
      <th scope="col">Diện tích</th>
      <th scope="col">Giá thuê mỗi tháng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Phòng 201</th>
      <td>24 m²</td>
      <td>4.500.000 đồng</td>
    </tr>
    <tr>
      <th scope="row">Phòng 202</th>
      <td>30 m²</td>
      <td>5.200.000 đồng</td>
    </tr>
    <tr>
      <th scope="row">Phòng 203</th>
      <td>28 m²</td>
      <td>4.900.000 đồng</td>
    </tr>
  </tbody>
</table>
```

Các phần tử có vai trò khác nhau:

| Phần tử/thuộc tính | Ý nghĩa |
| --- | --- |
| `table` | Một tập dữ liệu có các quan hệ theo hàng và cột. |
| `caption` | Tên hoặc mô tả ngắn về toàn bộ bảng; nên là con đầu tiên của `table`. |
| `thead` | Nhóm những hàng chứa tiêu đề cột. |
| `tbody` | Nhóm các hàng dữ liệu chính. |
| `tr` | Một hàng trong bảng. |
| `th` | Ô tiêu đề, cung cấp ngữ cảnh cho những ô dữ liệu liên quan. |
| `td` | Ô chứa dữ liệu. |
| `scope="col"` | Ô `th` là tiêu đề của cột. |
| `scope="row"` | Ô `th` là tiêu đề của hàng. |

Các tiêu đề giúp người đọc hiểu **4.900.000 đồng** trong hàng “Phòng 203” là **giá thuê mỗi tháng**, không phải diện tích hoặc tiền cọc. Trình đọc màn hình có thể dùng cấu trúc bảng và quan hệ tiêu đề để công bố ngữ cảnh ô, trong khi người nhìn cần vị trí, kiểu chữ và đường kẻ hợp lý để đối chiếu.

### `caption` không chỉ là dòng trang trí

`caption` đặt tên cho tập dữ liệu, thay vì chỉ là một đoạn văn có vẻ nằm phía trên. Tên bảng có thể mô tả bộ lọc hoặc thời điểm áp dụng:

```html
<table>
  <caption>
    Các khoản phí minh họa của phòng 201, tính bằng đồng Việt Nam
  </caption>
  <!-- Hàng tiêu đề và dữ liệu -->
</table>
```

Nếu trang có nhiều bảng, mỗi bảng nên có tên phân biệt được, chẳng hạn “So sánh giá thuê” và “Các phí dịch vụ”. Không cần nhồi mọi hướng dẫn dài vào `caption`; phần giải thích chi tiết có thể đặt trong đoạn `p` liền trước hoặc sau bảng.

### Tránh dùng bảng chỉ để chia cột bố cục

Một khu vực gồm ảnh bên trái, mô tả bên phải thường là **bố cục**, không phải bảng dữ liệu. Dùng CSS Grid/Flexbox và các phần tử ngữ nghĩa phù hợp. `table` nên biểu diễn **dữ liệu có thể đối chiếu theo hàng/cột**. Khi bảng thực sự chứa dữ liệu, giữ `table` ngay cả khi bố cục ở điện thoại không còn giống desktop.

## 3. Tại sao bảng bị khó đọc trên màn hình nhỏ?

Chiều rộng màn hình chỉ là một trong nhiều biến:

1. **Viewport hẹp:** điện thoại ở chế độ dọc có ít không gian ngang.
2. **Người dùng phóng to:** cùng một thiết bị có thể chỉ còn một vùng CSS pixel nhỏ để bố trí nội dung.
3. **Tăng kích thước chữ:** chữ to cần nhiều chiều ngang và cao hơn.
4. **Ngôn ngữ và dữ liệu thay đổi:** tên địa điểm, tên người hoặc chú thích bằng tiếng Việt có thể dài hơn nhãn mẫu.
5. **Chuỗi khó ngắt:** URL, mã tham chiếu dài hoặc tên sản phẩm không có khoảng trắng dễ đẩy rộng cột.
6. **Thanh bên/khung chứa:** bảng nằm trong một cột của layout có thể hẹp hơn nhiều so với toàn bộ viewport.
7. **CSS chưa tải hoặc bị ghi đè:** thiết kế phụ thuộc quá nhiều vào kiểu tùy biến có thể mất khả năng đọc.
8. **Chế độ in:** trang giấy có kích thước cố định và có thể phân trang theo chiều dọc.

Một giải pháp chỉ được thử ở độ rộng 375 px với nội dung mẫu ngắn **chưa đủ**. Nên kiểm tra thêm văn bản dài, phóng to 200%/400%, bố cục desktop có thanh bên, màn hình xoay ngang và trường hợp không có CSS tùy biến.

### Không thể đánh đổi sự đầy đủ bằng việc giấu dữ liệu

Ví dụ bảng có các cột “Giá thuê”, “Tiền cọc”, “Phí dịch vụ”. Nếu trên điện thoại chỉ giữ cột giá thuê và dùng CSS `display: none` cho tiền cọc, người dùng có thể hiểu lầm mức tiền phải trả ban đầu. Tùy chọn xem thêm chỉ phù hợp khi **có cơ chế truy cập thực sự rõ ràng**, không phải khi dữ liệu bị xóa khỏi cây truy cập.

## 4. Phương án nền tảng: cho phép xuống dòng hợp lý

Trước khi thêm cuộn ngang, hãy tránh những quy tắc CSS ngăn chữ xuống dòng một cách máy móc:

```css
/* Dễ gây tràn nếu áp dụng cho mọi ô */
table th,
table td {
  white-space: nowrap;
}
```

Quy tắc `white-space: nowrap` khiến văn bản giữ trên một dòng, có thể làm bảng rộng không cần thiết. Nếu tên phòng và mô tả được phép ngắt dòng, bảng có thể vừa với nhiều khung nhìn hơn.

```css
.bang-so-sanh th,
.bang-so-sanh td {
  padding: 0.6rem 0.75rem;
  text-align: start;
  vertical-align: top;
  white-space: normal;
  overflow-wrap: break-word;
}
```

Giải thích:

- `white-space: normal` cho phép xuống dòng tại những điểm ngắt phù hợp.
- `overflow-wrap: break-word` có thể ngắt các chuỗi rất dài khi cần để tránh tràn vùng.
- `text-align: start` căn chữ theo hướng viết thay vì mặc định mọi ngôn ngữ đều căn trái.
- `vertical-align: top` giúp người đọc đối chiếu các hàng cao khác nhau từ cùng vị trí đầu dòng.
- Dùng đơn vị `rem` cho khoảng đệm có thể hỗ trợ thay đổi theo cỡ chữ gốc.

Không nên dùng `word-break: break-all` trên toàn bộ bảng nếu nó cắt từ, mã tiền hoặc đơn vị thành những mảnh khó hiểu. Với giá tiền, số điện thoại hay mã định danh, có thể cân nhắc **ngắt dòng theo phần có nghĩa** hoặc cho bảng cuộn ngang thay vì phá vỡ ký tự tùy tiện.

### Giảm khoảng đệm có giới hạn

Với một số bảng, giảm nhẹ padding trên viewport hẹp giúp tiết kiệm chỗ:

```css
@media (max-width: 40rem) {
  .bang-so-sanh th,
  .bang-so-sanh td {
    padding: 0.45rem 0.5rem;
  }
}
```

Không thu chữ xuống quá nhỏ, không dồn các ô đến mức người đọc không phân biệt được cột. Mục tiêu là **giảm khoảng trống không cần thiết**, không giảm khả năng đọc.

## 5. Phương án an toàn cho bảng rộng: cuộn ngang trong vùng riêng

Khi các cột thật sự cần không gian ngang, cách đơn giản và thường dễ bảo trì là giữ nguyên `table`, đặt nó trong **một vùng chứa có thể cuộn theo trục ngang**.

```html
<section aria-labelledby="tieu-de-so-sanh">
  <h2 id="tieu-de-so-sanh">So sánh phòng</h2>
  <p id="goi-y-cuon">
    Bảng có nhiều cột. Trên màn hình hẹp, cuộn ngang trong vùng bảng
    để xem đầy đủ các khoản phí.
  </p>

  <div
    class="bang-cuon"
    role="region"
    aria-labelledby="tieu-de-so-sanh"
    aria-describedby="goi-y-cuon"
    tabindex="0"
  >
    <table class="bang-so-sanh">
      <caption>Thông tin minh họa của hai phòng</caption>
      <thead>
        <tr>
          <th scope="col">Phòng</th>
          <th scope="col">Diện tích</th>
          <th scope="col">Giá thuê (đồng/tháng)</th>
          <th scope="col">Tiền cọc (đồng)</th>
          <th scope="col">Phí dịch vụ</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">Phòng 201</th>
          <td>24 m²</td>
          <td>4.500.000</td>
          <td>4.500.000</td>
          <td>Chưa bao gồm điện và nước</td>
        </tr>
        <tr>
          <th scope="row">Phòng 202</th>
          <td>30 m²</td>
          <td>5.200.000</td>
          <td>5.200.000</td>
          <td>Chưa bao gồm điện, nước và gửi xe</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>
```

```css
.bang-cuon {
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
}

.bang-cuon:focus-visible {
  outline: 3px solid #1c567e;
  outline-offset: 2px;
}

.bang-so-sanh {
  width: 100%;
  min-width: 42rem;
  border-collapse: collapse;
}

.bang-so-sanh caption {
  text-align: start;
  font-weight: 700;
  padding-block: 0.75rem;
}

.bang-so-sanh th,
.bang-so-sanh td {
  border: 1px solid #8b939b;
  padding: 0.65rem 0.75rem;
  text-align: start;
  vertical-align: top;
  white-space: normal;
  overflow-wrap: break-word;
}

.bang-so-sanh thead th {
  background: #ebf2f8;
}
```

Ở đây:

1. `max-width: 100%` giới hạn vùng cuộn trong chiều ngang có thể dùng.
2. `overflow-x: auto` chỉ tạo cuộn ngang khi bảng rộng hơn vùng chứa. **Phần còn lại của trang** không phải cuộn ngang theo bảng nếu layout cha được thiết kế đúng.
3. `min-width: 42rem` giữ cho năm cột không bị ép đến mức khó đọc. Đây là một con số minh họa, phải điều chỉnh theo dữ liệu và cỡ chữ thật.
4. `role="region"` cùng tên `aria-labelledby` giúp nhận diện một vùng cuộn có ý nghĩa. `aria-describedby` tham chiếu phần hướng dẫn nhìn thấy được.
5. `tabindex="0"` cho phép vùng cuộn nhận focus bằng Tab trong những môi trường cần tập trung vào vùng cuộn rồi dùng bàn phím để cuộn. **Không thêm tabindex vào mọi vùng theo thói quen**: quá nhiều điểm dừng Tab làm điều hướng rườm rà. Một số trình duyệt mới cũng có thể tự cho phép cuộn bằng bàn phím; cần kiểm tra trên các trình duyệt mục tiêu.
6. Kiểu `:focus-visible` giữ dấu hiệu focus khi người dùng điều hướng bàn phím.
7. Mã HTML của bảng vẫn là `table`, `th` và `td` thật. CSS không làm mất quan hệ dữ liệu.

**Điều kiện quan trọng:** nếu vùng bảng nằm trong một bố cục `flex` hoặc `grid`, phần tử cha có thể không co lại như dự kiến. Có thể cần khai báo `min-width: 0` cho phần tử chứa để vùng cuộn không đẩy tràn toàn bộ trang.

```css
.cot-noi-dung {
  min-width: 0;
}

.cot-noi-dung .bang-cuon {
  max-width: 100%;
}
```

### Chỉ dẫn cuộn phải có thể nhận ra

Một vùng cuộn đôi khi không hiện thanh cuộn rõ ràng, nhất là trên thiết bị cảm ứng hoặc hệ điều hành tự ẩn scrollbar. Vì vậy, câu “Bảng có nhiều cột, cuộn ngang để xem đầy đủ” giúp người đọc biết còn dữ liệu ngoài khung nhìn.

Không nên chỉ tạo hiệu ứng mờ bên phải bảng mà không có lời giải thích. Hiệu ứng thị giác có thể biến mất ở chế độ tương phản cao hoặc khi CSS không tải. Chỉ dẫn bằng văn bản vẫn có ý nghĩa trong các trường hợp đó.

### Điều gì xảy ra khi CSS không tải?

Nếu stylesheet lỗi, trình duyệt vẫn nhận được bảng HTML với tiêu đề hàng, cột và dữ liệu. Bảng có thể tràn ngang hoặc thay đổi cách trình bày, nhưng **các ô không tự biến mất**. Vì vậy, nội dung cơ bản và quan hệ dữ liệu cần nằm trong HTML, không chỉ trong lớp CSS hoặc pseudo-element.

## 6. Bảng với tiêu đề phức tạp: không được làm mất quan hệ dữ liệu

Một bảng có hai hoặc nhiều tầng tiêu đề cần ngữ nghĩa rõ ràng. Ví dụ cột “Chi phí” gồm “Giá thuê” và “Tiền cọc”:

```html
<table>
  <caption>Chi phí minh họa của hai phòng</caption>
  <thead>
    <tr>
      <th scope="col" rowspan="2">Phòng</th>
      <th scope="colgroup" colspan="2">Chi phí (đồng)</th>
    </tr>
    <tr>
      <th scope="col">Thuê mỗi tháng</th>
      <th scope="col">Tiền cọc</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Phòng 201</th>
      <td>4.500.000</td>
      <td>4.500.000</td>
    </tr>
    <tr>
      <th scope="row">Phòng 202</th>
      <td>5.200.000</td>
      <td>5.200.000</td>
    </tr>
  </tbody>
</table>
```

`rowspan` và `colspan` giúp mô tả vị trí/tầm bao phủ của các ô tiêu đề. `scope="colgroup"` biểu thị tiêu đề cho nhóm cột, còn `scope="col"` chỉ tiêu đề từng cột.

Khi bảng có quan hệ phức tạp hơn, có thể cần gán `id` cho các `th` và dùng thuộc tính `headers` trên các `td` để liên kết tường minh với một hoặc nhiều ô tiêu đề. Đừng thêm `headers` máy móc cho bảng đơn giản nếu `scope` đã diễn đạt rõ ràng.

**Khi chuyển sang màn hình nhỏ, không được xóa dòng tiêu đề nhóm chỉ để tiết kiệm chiều cao** nếu điều đó khiến “Giá thuê” và “Tiền cọc” không còn được hiểu là hai loại chi phí. Giữ quan hệ bảng trước rồi mới tối ưu trình bày.

## 7. Có nên biến bảng thành các thẻ card trên điện thoại?

Một kiểu thiết kế phổ biến là biến mỗi hàng thành một *card* xếp dọc. Ví dụ:

```text
┌─────────────────────────────┐
│ Phòng 201                   │
│ Diện tích: 24 m²            │
│ Giá thuê: 4.500.000 đồng    │
│ Tiền cọc: 4.500.000 đồng    │
└─────────────────────────────┘
┌─────────────────────────────┐
│ Phòng 202                   │
│ Diện tích: 30 m²            │
│ Giá thuê: 5.200.000 đồng    │
│ Tiền cọc: 5.200.000 đồng    │
└─────────────────────────────┘
```

Kiểu này có thể dễ đọc **từng bản ghi**, nhưng sẽ làm khó việc so sánh giá giữa nhiều hàng vì người dùng phải cuộn qua từng card. Nó cũng có những rủi ro kỹ thuật:

- Chuyển `tr`, `th` và `td` thành `display: block` có thể khiến **một số tổ hợp trình duyệt và công nghệ hỗ trợ** không còn công bố quan hệ bảng như mong đợi.
- Một số ví dụ CSS lấy tên cột bằng `td::before { content: attr(data-label) }`. Nội dung sinh bởi CSS không phải thay thế đáng tin cậy cho **ô tiêu đề `th` thật**, đặc biệt khi CSS bị tắt hoặc được công nghệ hỗ trợ diễn giải khác nhau.
- Dùng `display: none` để ẩn toàn bộ `thead` có thể xóa tiêu đề khỏi khả năng truy cập theo cây hỗ trợ trong những môi trường nhất định.
- Nếu dựng hai phiên bản riêng — bảng trên desktop, card trên mobile — người phát triển phải bảo đảm **không lặp nội dung gây nhiễu**, dữ liệu luôn đồng bộ và phiên bản không hiển thị không gây thêm điểm focus không mong muốn.

### Khi nào card thực sự phù hợp?

Nếu người dùng chủ yếu đọc **từng phòng riêng**, không cần đối chiếu cột giữa nhiều phòng, một danh sách `ul` gồm các `article` hoặc các `dl` chứa cặp tên–giá trị có thể phù hợp **ngay từ mô hình nội dung**, không cần giả vờ đó là một bảng rồi dùng CSS để phá cấu trúc.

```html
<section aria-labelledby="danh-sach-phong">
  <h2 id="danh-sach-phong">Thông tin các phòng</h2>
  <ul>
    <li>
      <article>
        <h3>Phòng 201</h3>
        <dl>
          <dt>Diện tích</dt><dd>24 m²</dd>
          <dt>Giá thuê mỗi tháng</dt><dd>4.500.000 đồng</dd>
        </dl>
      </article>
    </li>
    <li>
      <article>
        <h3>Phòng 202</h3>
        <dl>
          <dt>Diện tích</dt><dd>30 m²</dd>
          <dt>Giá thuê mỗi tháng</dt><dd>5.200.000 đồng</dd>
        </dl>
      </article>
    </li>
  </ul>
</section>
```

Đây là một **cấu trúc khác với bảng so sánh**, có điểm mạnh riêng. Nếu mục tiêu là so sánh các phòng theo cột, hãy giữ bảng ngữ nghĩa và thử phương án cuộn ngang trước. Nếu mục tiêu là duyệt các bản ghi độc lập, danh sách/card có thể thích hợp.

### Nếu bắt buộc có hai kiểu xem

Khi sản phẩm cung cấp lựa chọn **“Xem dạng bảng”** và **“Xem dạng thẻ”**, nên lấy cả hai từ cùng nguồn dữ liệu và có điều khiển chuyển đổi rõ ràng. Cần kiểm tra trạng thái focus, thứ tự đọc và bảo đảm thông tin không bị bỏ sót. Không coi việc đổi layout bằng CSS là bằng chứng rằng ngữ nghĩa bảng vẫn được giữ nguyên trên mọi công nghệ hỗ trợ.

## 8. Đọc dữ liệu, số và đơn vị sao cho không gây hiểu lầm

Bảng dễ đọc không chỉ là vấn đề kích thước. Tiêu đề phải cho biết **đơn vị**, trạng thái dữ liệu và ý nghĩa của các ô.

### Ghi rõ đơn vị đo

```html
<table>
  <caption>Thông tin minh họa tại thời điểm cập nhật</caption>
  <thead>
    <tr>
      <th scope="col">Phòng</th>
      <th scope="col">Diện tích (m²)</th>
      <th scope="col">Giá thuê (đồng/tháng)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Phòng 201</th>
      <td>24</td>
      <td>4.500.000</td>
    </tr>
  </tbody>
</table>
```

Đơn vị đặt ở tiêu đề cột giúp các ô ngắn gọn mà vẫn rõ ràng. Nếu có những hàng dùng đơn vị khác nhau, đừng để người đọc tự suy đoán; hãy ghi đơn vị riêng ở từng ô hoặc đổi cấu trúc bảng cho phù hợp.

### Phân biệt ô trống, số 0 và “chưa có dữ liệu”

Giả sử phí gửi xe chưa được xác nhận. Đặt một ô trống dễ bị hiểu nhầm là bằng 0:

```html
<!-- Nên ghi rõ tình trạng -->
<td>Chưa xác nhận</td>

<!-- Chỉ ghi 0 khi thực sự bằng không -->
<td>0 đồng</td>
```

Không dùng màu đỏ/xanh hoặc biểu tượng đơn độc để cho biết “đã bao gồm” và “chưa bao gồm”. Viết thêm văn bản có nghĩa như **“Đã bao gồm”**, **“Tính riêng”**, **“Chưa xác nhận”**.

### Nội dung dài nên có điểm ngắt phù hợp

Mô tả “Chưa bao gồm điện, nước và phí gửi xe” có thể xuống hai hoặc ba dòng; điều đó thường tốt hơn việc thu nhỏ font đến mức khó đọc. Với một URL dài không ngắt được, có thể áp dụng `overflow-wrap: anywhere` cho **riêng cột chứa chuỗi đó** nếu cần, thay vì cho mọi ô:

```css
.bang-so-sanh .gia-tri-dai {
  overflow-wrap: anywhere;
}
```

Với số tiền, nên giữ nhóm chữ số và đơn vị rõ ràng. Nếu muốn căn phải các số cho dễ đối chiếu, dùng lớp CSS đúng loại dữ liệu thay vì dựa vào vị trí cột ngầm:

```css
.bang-so-sanh .so-tien {
  text-align: end;
  font-variant-numeric: tabular-nums;
}
```

`font-variant-numeric: tabular-nums` có thể giúp các chữ số có chiều rộng đều hơn khi font hỗ trợ; nó **không thay thế tiêu đề cột, đơn vị và định dạng số chính xác**.

## 9. Những kỹ thuật trình bày bổ sung và giới hạn

### Giữ tiêu đề cột ở đầu vùng cuộn

Với bảng có nhiều hàng, có thể cân nhắc giữ phần tiêu đề khi cuộn dọc:

```css
.bang-so-sanh thead th {
  position: sticky;
  top: 0;
  background: #fff;
  z-index: 1;
}
```

Tuy nhiên, `position: sticky` phụ thuộc vùng cuộn, cấu trúc chứa và cách trình duyệt xử lý; một vùng chỉ có `overflow-x: auto` có thể ảnh hưởng hành vi sticky theo trục dọc. Cần kiểm tra thực tế. **Không ưu tiên hiệu ứng sticky hơn khả năng đọc**; khi nó che nội dung hoặc trục trặc trên điện thoại, hãy bỏ.

### Dấu đường kẻ và hàng xen kẽ

```css
.bang-so-sanh tbody tr:nth-child(even) {
  background: #f5f7fa;
}
```

Màu xen kẽ có thể giúp mắt theo hàng, nhưng cần giữ tương phản chữ, nhất là khi người dùng bật chế độ tương phản cao. Quan hệ tiêu đề và dữ liệu phải tồn tại ngay cả khi mọi màu nền bị bỏ.

### Chế độ in

Một bảng có thể được in hoặc lưu thành PDF. Với bảng dài, trình duyệt có thể lặp lại phần `thead` trên các trang in trong một số cấu hình, nhưng không nên xem đó là hành vi bảo đảm ở mọi trình duyệt. Cần xem **Print Preview** để kiểm tra:

- Tên bảng và tiêu đề cột có dễ nhận ra ở mỗi trang không?
- Hàng dữ liệu có bị cắt khó hiểu qua hai trang không?
- Các cột có bị thu nhỏ tới mức không đọc được không?
- Những liên kết trong bảng có cần thể hiện URL hoặc phần mô tả đi kèm cho bản in không?

Không nên xây dựng một phiên bản bảng in khác nhưng quên cập nhật dữ liệu; tốt hơn là dùng một cấu trúc HTML làm nguồn rồi áp dụng `@media print` nếu cần.

## 10. Ví dụ hoàn chỉnh: bảng so sánh phòng co giãn

Ví dụ sau có **năm cột** và ba hàng dữ liệu giả định. Các liên kết chi tiết là URL minh họa, chỉ hoạt động khi ứng dụng cung cấp trang đích. Bảng có tên, hướng dẫn cuộn, vùng cuộn có thể focus, dữ liệu vẫn hiện diện trong HTML gốc và CSS giúp hiển thị dễ đọc trên màn hình khác nhau.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>So sánh thông tin phòng | Ví dụ HTML</title>
    <style>
      * {
        box-sizing: border-box;
      }

      body {
        margin: 0 auto;
        max-width: 76rem;
        padding: 1rem;
        font: 1rem/1.5 system-ui, sans-serif;
      }

      main,
      .khu-so-sanh {
        min-width: 0;
      }

      .vung-cuon-bang {
        max-width: 100%;
        overflow-x: auto;
      }

      .vung-cuon-bang:focus-visible {
        outline: 3px solid #225c84;
        outline-offset: 2px;
      }

      .bang-phong {
        width: 100%;
        min-width: 44rem;
        border-collapse: collapse;
      }

      .bang-phong caption {
        caption-side: top;
        text-align: start;
        font-weight: 700;
        padding-block: 0.75rem;
      }

      .bang-phong th,
      .bang-phong td {
        padding: 0.65rem 0.75rem;
        border: 1px solid #9ca6ae;
        text-align: start;
        vertical-align: top;
        overflow-wrap: break-word;
      }

      .bang-phong thead th {
        background: #e9f2f9;
      }

      .bang-phong tbody tr:nth-child(even) {
        background: #f5f7fa;
      }

      .bang-phong .so-tien {
        text-align: end;
        font-variant-numeric: tabular-nums;
      }

      @media (max-width: 40rem) {
        .bang-phong th,
        .bang-phong td {
          padding: 0.45rem 0.55rem;
        }
      }
    </style>
  </head>
  <body>
    <header>
      <h1>So sánh phòng</h1>
      <p>Dữ liệu dưới đây chỉ để minh họa kỹ thuật HTML.</p>
    </header>

    <main>
      <section class="khu-so-sanh" aria-labelledby="tieu-de-bang">
        <h2 id="tieu-de-bang">Bảng giá và điều kiện</h2>
        <p id="huong-dan-bang">
          Nếu bảng rộng hơn màn hình, hãy cuộn ngang trong vùng bảng
          để xem đủ các cột, bao gồm tiền cọc và phí dịch vụ.
        </p>

        <div
          class="vung-cuon-bang"
          role="region"
          aria-labelledby="tieu-de-bang"
          aria-describedby="huong-dan-bang"
          tabindex="0"
        >
          <table class="bang-phong">
            <caption>Thông tin so sánh ba phòng, đơn vị đồng Việt Nam</caption>
            <thead>
              <tr>
                <th scope="col">Phòng</th>
                <th scope="col">Diện tích (m²)</th>
                <th scope="col">Giá thuê (đồng/tháng)</th>
                <th scope="col">Tiền cọc (đồng)</th>
                <th scope="col">Phí khác</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">
                  <a href="/phong/201">Phòng 201</a>
                </th>
                <td>24</td>
                <td class="so-tien">4.500.000</td>
                <td class="so-tien">4.500.000</td>
                <td>Điện, nước tính riêng</td>
              </tr>
              <tr>
                <th scope="row">
                  <a href="/phong/202">Phòng 202</a>
                </th>
                <td>30</td>
                <td class="so-tien">5.200.000</td>
                <td class="so-tien">5.200.000</td>
                <td>Điện, nước và gửi xe tính riêng</td>
              </tr>
              <tr>
                <th scope="row">
                  <a href="/phong/203">Phòng 203</a>
                </th>
                <td>28</td>
                <td class="so-tien">4.900.000</td>
                <td>Chưa xác nhận</td>
                <td>Vui lòng hỏi trước khi đặt cọc</td>
              </tr>
            </tbody>
          </table>
        </div>

        <p>
          Giá và điều kiện chỉ là ví dụ; hãy xác minh số liệu
          và ngày cập nhật trước khi sử dụng trong sản phẩm thật.
        </p>
      </section>
    </main>

    <footer>
      <p>Trang học về bảng HTML có thể đọc trên nhiều màn hình.</p>
    </footer>
  </body>
</html>
```

### Vì sao ví dụ này phù hợp?

1. **HTML có ngữ nghĩa:** `table` và `caption` thể hiện bảng dữ liệu; `th scope="col"`/`th scope="row"` diễn đạt hàng, cột; không cần script để tạo bảng.
2. **Dữ liệu không bị ẩn:** cả năm cột vẫn có mặt trên điện thoại. Khi không vừa, người dùng cuộn ngang **bên trong vùng bảng**.
3. **Vùng cuộn có hướng dẫn:** `p` giải thích còn cột ngoài khung nhìn; `aria-describedby` tham chiếu cùng lời hướng dẫn.
4. **Có thể nhận focus:** `tabindex="0"` và `:focus-visible` giúp người dùng nhận ra vùng cuộn bằng bàn phím trong những môi trường phù hợp.
5. **Giá và cọc tách biệt:** tiêu đề nêu đơn vị; dòng Phòng 203 nói “Chưa xác nhận” thay vì để trống hoặc tự đặt số tiền.
6. **Liên kết thật:** `a href` trong tên phòng vẫn có thể mở trực tiếp không cần JavaScript, nếu URL đích được máy chủ cung cấp.
7. **CSS chỉ để trình bày:** nếu CSS tải chậm hoặc bị chặn, tên phòng, các con số và quan hệ bảng vẫn nằm trong DOM và có thể đọc.

### Những điều cần kiểm chứng ở ứng dụng thật

- `min-width: 44rem` có hợp với độ dài nội dung và phông chữ đang dùng không?
- Khi tăng chữ lên 200% hoặc phóng to 400%, vùng cuộn có còn dùng được bằng bàn phím không?
- Nếu bảng nằm trong Grid/Flex layout phức tạp, có phần tử cha nào cần `min-width: 0` để không đẩy tràn trang?
- Trình đọc màn hình có công bố caption, tiêu đề hàng/cột và vùng cuộn theo cách dễ hiểu không?
- Dữ liệu giá, tiền cọc, điều kiện có được cập nhật nhất quán từ cùng nguồn dữ liệu, hay một số cột đang là thông tin cũ?

## 11. Thay đổi trình bày không được làm đổi nghĩa dữ liệu

### Khi CSS đổi kiểu hoặc không tải

Trình duyệt đọc HTML, xây dựng DOM rồi áp dụng CSS để tính cách hiển thị. Một bảng đúng ngữ nghĩa **không cần CSS để tồn tại**. Việc đổi padding, font, màu nền hoặc cho bảng cuộn trong wrapper không nên thay đổi bản chất “ô này thuộc hàng Phòng 201, cột Tiền cọc”.

Tuy nhiên, một số thay đổi CSS có thể ảnh hưởng tới cách công nghệ hỗ trợ nhận diện cấu trúc. Đặc biệt cần cẩn trọng khi đổi `display` của `table`, `tr`, `td` hoặc dùng `display: contents` trên phần tử bảng. Không xem việc bảng *trông* giống bảng là bằng chứng rằng mọi quan hệ ngữ nghĩa vẫn có mặt.

### Khi dữ liệu tải chậm

Trong ứng dụng hiển thị bảng dựa trên API, không nên trình bày một bảng trắng mà không có trạng thái. Phân biệt:

- **Đang tải:** chưa nhận được dữ liệu.
- **Không có kết quả:** truy vấn thành công nhưng tập kết quả rỗng.
- **Lỗi tải:** không thể lấy dữ liệu.
- **Đã có dữ liệu:** có các hàng đúng với bộ lọc hiện tại.

Một mẫu HTML hiển thị khi không có kết quả:

```html
<section aria-labelledby="ket-qua">
  <h2 id="ket-qua">Kết quả tìm phòng</h2>
  <p>Không tìm thấy phòng phù hợp với các bộ lọc hiện tại.</p>
  <a href="/tim-phong">Thay đổi bộ lọc</a>
</section>
```

Nếu truy vấn chưa hoàn tất, dùng thông báo “Đang tải kết quả…” phù hợp, và khi lỗi dùng thông báo “Không tải được danh sách phòng, vui lòng thử lại”. Đừng tự suy ra “0 phòng” chỉ vì API không phản hồi.

### Khi bảng được cập nhật bằng JavaScript

Khi có tương tác sắp xếp, nút lọc hoặc phân trang, nên giữ:

- Tiêu đề cột và đơn vị rõ ràng sau khi cập nhật.
- Số hàng/tổng số kết quả nhất quán với dữ liệu.
- Vị trí focus hợp lý khi người dùng kích hoạt thao tác.
- Cách công bố trạng thái mới, ví dụ “Đã sắp xếp theo giá tăng dần” nếu cập nhật không làm điều hướng sang trang khác.
- Liên kết hoặc biểu mẫu cơ bản có phương án không phụ thuộc JavaScript khi chức năng đòi hỏi tính sẵn sàng cao.

Nếu có điều khiển sắp xếp theo cột, `aria-sort` nằm ở **ô tiêu đề `th` tương ứng** và phải được cập nhật cùng thứ tự hàng. Chỉ dùng `aria-sort` khi ứng dụng thực sự triển khai sắp xếp; không đặt thuộc tính để trang trông đầy đủ về mặt ARIA.

## 12. Các lỗi thường gặp khi làm bảng responsive

| Lỗi | Tác hại | Cách cải thiện |
| --- | --- | --- |
| Dùng `div` để tạo lưới có vẻ giống bảng dữ liệu. | Quan hệ hàng/cột không được thể hiện bằng ngữ nghĩa bảng HTML. | Dùng `table`/`th`/`td` cho dữ liệu đối chiếu. |
| Viết tất cả ô tiêu đề bằng `td`. | Thiếu quan hệ tiêu đề cột/hàng. | Dùng `th` với `scope` phù hợp. |
| Bỏ `caption` và không có tên nhóm nào khác. | Người đọc khó biết bảng mô tả dữ liệu gì. | Đặt `caption` và tiêu đề khu vực rõ ràng. |
| Đặt `width: 900px` nhưng không có wrapper cuộn. | Cả trang có thể tràn ngang ở điện thoại. | Bọc bảng trong vùng `overflow-x: auto`. |
| Dùng `overflow: hidden` để che phần vượt quá. | Dữ liệu ngoài khung nhìn có thể không tiếp cận được. | Cho phép cuộn và có hướng dẫn rõ ràng. |
| `white-space: nowrap` cho mọi ô. | Bảng rộng không cần thiết, nhất là với mô tả dài. | Cho phép xuống dòng hợp lý. |
| Thu phông chữ xuống rất nhỏ. | Người dùng phải zoom và khó đọc hơn. | Giữ cỡ chữ dễ đọc, dùng cuộn riêng khi cần. |
| Ẩn cột “Tiền cọc” trên điện thoại. | Người dùng thiếu dữ liệu quan trọng khi quyết định. | Giữ đầy đủ cột hoặc cung cấp chế độ xem khác rõ ràng. |
| Ẩn `thead` bằng `display: none` khi chuyển thành card. | Tiêu đề có thể biến mất khỏi cây tiếp cận. | Giữ cấu trúc bảng và thử cuộn; chỉ đổi mô hình nếu có lý do. |
| Dùng `data-label`/`::before` thay cho `th`. | Nhãn chỉ được tạo từ CSS, không bảo đảm quan hệ dữ liệu. | Dùng `th`/`scope` trong HTML. |
| Thêm `tabindex="0"` vào mọi ô. | Người dùng phải đi qua rất nhiều điểm Tab. | Chỉ cho vùng cuộn nhận focus khi cần; giữ ô dữ liệu bình thường. |
| Chỉ dùng màu đỏ/xanh để thể hiện trạng thái. | Không rõ với một số người dùng hoặc khi CSS bị tắt. | Ghi “Tính riêng”, “Đã bao gồm”, “Chưa xác nhận” bằng chữ. |
| Để ô trống thay cho giá trị chưa có. | Khó phân biệt thiếu dữ liệu và số 0. | Ghi rõ “Chưa xác nhận” hoặc giá trị thật. |
| Làm bảng dùng JavaScript mới sinh toàn bộ và không có fallback. | Khi script lỗi, người dùng không biết có kết quả hay không. | Kết xuất HTML ban đầu khi có thể; quản lý trạng thái tải/lỗi. |

## 13. Bài thực hành: sửa bảng bị cắt mất thông tin

Trang tìm phòng sau có dữ liệu giả định: hai phòng có diện tích, giá thuê và tiền cọc. Ở màn hình nhỏ, bảng hiện bị **cắt ngang**, không có tên và người dùng không được hướng dẫn xem các cột ngoài khung.

```html
<h2>So sánh phòng</h2>
<div class="khung-bang">
  <table>
    <tr>
      <td>Phòng</td>
      <td>Diện tích</td>
      <td>Giá thuê</td>
      <td>Tiền cọc</td>
    </tr>
    <tr>
      <td>201</td>
      <td>24 m²</td>
      <td>4.500.000 đồng/tháng</td>
      <td>4.500.000 đồng</td>
    </tr>
    <tr>
      <td>202</td>
      <td>30 m²</td>
      <td>5.200.000 đồng/tháng</td>
      <td>Chưa xác nhận</td>
    </tr>
  </table>
</div>
```

```css
.khung-bang {
  width: 320px;
  overflow: hidden;
}

.khung-bang table {
  width: 900px;
}

.khung-bang td {
  white-space: nowrap;
}
```

**Yêu cầu:**

1. Giải thích vì sao `overflow: hidden` và `width: 900px` khiến người dùng màn hình nhỏ mất khả năng xem toàn bộ bảng.
2. Sửa HTML để có `caption`, `thead`, `tbody` và `th scope="col"`; dùng `th scope="row"` cho tên phòng.
3. Giữ nguyên **cả hai hàng và bốn cột**, đặc biệt tiền cọc của Phòng 202 là “Chưa xác nhận” chứ không phải 0.
4. Tạo vùng cuộn ngang linh hoạt theo chiều rộng cha, có chỉ dẫn văn bản và có thể nhận focus bằng bàn phím khi cần.
5. Cho văn bản được xuống dòng, giữ cỡ chữ dễ đọc và dùng CSS thay vì thay đổi dữ liệu.
6. Giải thích cách kiểm tra khi CSS không tải, khi zoom và khi dùng bàn phím.

### Đáp án gợi ý

```html
<section aria-labelledby="tieu-de-so-sanh">
  <h2 id="tieu-de-so-sanh">So sánh phòng</h2>
  <p id="goi-y-so-sanh">
    Trên màn hình hẹp, cuộn ngang trong bảng để xem tất cả cột.
  </p>

  <div
    class="khung-bang"
    role="region"
    aria-labelledby="tieu-de-so-sanh"
    aria-describedby="goi-y-so-sanh"
    tabindex="0"
  >
    <table class="bang-phong">
      <caption>So sánh diện tích, giá thuê và tiền cọc</caption>
      <thead>
        <tr>
          <th scope="col">Phòng</th>
          <th scope="col">Diện tích</th>
          <th scope="col">Giá thuê</th>
          <th scope="col">Tiền cọc</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">201</th>
          <td>24 m²</td>
          <td>4.500.000 đồng/tháng</td>
          <td>4.500.000 đồng</td>
        </tr>
        <tr>
          <th scope="row">202</th>
          <td>30 m²</td>
          <td>5.200.000 đồng/tháng</td>
          <td>Chưa xác nhận</td>
        </tr>
      </tbody>
    </table>
  </div>
</section>
```

```css
.khung-bang {
  max-width: 100%;
  overflow-x: auto;
}

.khung-bang:focus-visible {
  outline: 3px solid #1c567e;
}

.bang-phong {
  width: 100%;
  min-width: 38rem;
  border-collapse: collapse;
}

.bang-phong caption {
  font-weight: 700;
  text-align: start;
  padding-block: 0.75rem;
}

.bang-phong th,
.bang-phong td {
  border: 1px solid #8c949b;
  padding: 0.6rem;
  text-align: start;
  vertical-align: top;
  white-space: normal;
  overflow-wrap: break-word;
}
```

**Giải thích:** `overflow-x: auto` giữ các cột đầy đủ và cho phép cuộn trong vùng bảng, thay vì ẩn chúng. `max-width: 100%` giúp vùng chứa không cố định ở 320px. `min-width: 38rem` tạo không gian tương đối đủ cho các cột; cần chỉnh theo phông chữ và dữ liệu thật. Các tiêu đề đã chuyển thành `th` với `scope`, còn `caption` nêu chủ đề bảng. `tabindex="0"` và kiểu focus giúp kiểm tra thao tác bàn phím trên trình duyệt cần focus vùng cuộn. Không có thông tin nào bị thay đổi hoặc mất.

### Các bước tự kiểm chứng

1. Đặt HTML vào tài liệu có `<!doctype html>`, `html lang="vi"`, `head` chứa `meta charset="utf-8"` và `meta name="viewport" content="width=device-width, initial-scale=1"`.
2. Mở DevTools → chế độ thiết bị, thử độ rộng gần 320px và các độ rộng lớn hơn. Kiểm tra xem **chỉ vùng bảng** cuộn ngang, không phải toàn bộ trang.
3. Dùng Tab tới vùng bảng; kiểm tra dấu focus, thử phím điều hướng/thiết bị đầu vào phù hợp để cuộn ngang và xem được cột Tiền cọc.
4. Phóng to hoặc tăng cỡ chữ. Đảm bảo văn bản vẫn đọc được; không có ô quan trọng nào bị cắt vĩnh viễn.
5. Tắt CSS tùy biến và tải lại: HTML vẫn có caption, tiêu đề hàng/cột và toàn bộ các giá trị.
6. Nếu có trình đọc màn hình, duyệt bảng theo hàng/cột và kiểm tra phần mềm có đọc đúng “Phòng 202”, “Tiền cọc”, “Chưa xác nhận” hay không.
7. Đổi nội dung một ô thành chuỗi dài và kiểm tra xuống dòng; nếu chuỗi không có khoảng trắng, điều chỉnh riêng cột đó thay vì cắt dữ liệu bằng dấu ba chấm.

## Ghi nhớ

- **Cấu trúc bảng đúng trước, CSS responsive sau.** `caption`, `th`, `scope`, `tr` và `td` giúp giữ quan hệ dữ liệu khi hình thức hiển thị thay đổi.
- Khi bảng có nhiều cột, **cho phép xuống dòng hợp lý**; nếu vẫn quá rộng, đặt bảng trong một **vùng cuộn ngang riêng**, có chỉ dẫn và khả năng thao tác bằng bàn phím.
- Không giấu cột quan trọng, xóa tiêu đề, ép chữ nhỏ hoặc dựa vào nhãn CSS `::before` để thay quan hệ hàng–cột.
- Chế độ card/danh sách là một mô hình trình bày khác có thể phù hợp với việc đọc từng bản ghi, nhưng không tự thay thế được nhu cầu **so sánh theo cột**.
- Hãy kiểm tra với màn hình hẹp, zoom, dữ liệu dài, bàn phím, công nghệ hỗ trợ và khi CSS/JavaScript hoặc mạng bị lỗi. Nội dung đầy đủ phải còn trong HTML và có ý nghĩa ngay cả khi trình bày chưa hoàn hảo.
