# Dùng bảng bố cục với role presentation khi cần tương thích và phân biệt với bảng dữ liệu có ngữ nghĩa

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **HTML email** có thể phải dùng bảng để dàn trang, dù trang web hiện đại thường dùng CSS Grid hoặc Flexbox.
- Phân biệt **bảng chỉ phục vụ bố cục** (*layout table*) với **bảng biểu diễn dữ liệu có quan hệ hàng–cột** (*data table*) dựa trên ý nghĩa nội dung, không dựa trên hình dáng.
- Dùng `<table role="presentation">` cho bảng bố cục để giảm khả năng công nghệ hỗ trợ công bố một cấu trúc bảng không có ý nghĩa.
- Giữ nguyên ngữ nghĩa của bảng dữ liệu bằng `<table>`, `<caption>`, `<th>`, `scope="col"`, `scope="row"` và tiêu đề dễ hiểu; **không gắn `role="presentation"` lên bảng dữ liệu**.
- Hiểu `role="presentation"` làm thay đổi **ngữ nghĩa được công bố**, không xóa nội dung, không làm bảng mất khả năng dàn trang và không phải giải pháp ẩn toàn bộ nội dung khỏi trình đọc màn hình.
- Tổ chức bảng bố cục lồng nhau có thứ tự đọc hợp lý, giới hạn chiều rộng, sử dụng thuộc tính trình bày và inline CSS ở nơi cần tương thích.
- Thiết kế email vẫn hiểu được khi **ảnh, CSS, web font, media query hoặc một phần thuộc tính ARIA bị ứng dụng email bỏ qua**.
- Tạo email thông báo tiếp nhận yêu cầu xem phòng với **bảng dàn trang bên ngoài** và **bảng khoản phí thật bên trong**.
- Tạo phần `text/plain` tương đương, đặt liên kết có tên rõ ràng và không đặt dữ kiện thiết yếu chỉ trong hình ảnh hoặc mã JavaScript.
- Kiểm thử email ở nhiều ứng dụng đọc thư, trên màn hình nhỏ, chế độ tối và với bàn phím/trình đọc màn hình; nhận diện những sai lầm phổ biến và sửa lại.

## 1. Tại sao HTML email vẫn có bảng dùng để dàn trang?

Trên website thông thường, bố cục nhiều cột có thể tạo bằng CSS Grid hoặc Flexbox:

```css
.container {
  display: grid;
  grid-template-columns: 1fr 2fr;
  gap: 1rem;
}
```

Tuy nhiên, **HTML email không được hiển thị trong một môi trường trình duyệt thống nhất**. Người nhận có thể đọc thư bằng:

- Ứng dụng thư trên điện thoại.
- Giao diện webmail chạy trong một trang web khác.
- Ứng dụng thư trên máy tính sử dụng bộ máy kết xuất đặc thù.
- Chế độ xem trước thông báo, chế độ đọc đơn giản hoặc công nghệ hỗ trợ.

Các ứng dụng đọc thư có thể **loại bỏ, biến đổi hoặc bỏ qua** một số thẻ, thuộc tính hay khai báo CSS vì lý do bảo mật và tương thích. Một số môi trường xử lý CSS hiện đại khác nhau; một số nền tảng cũ có mức hỗ trợ bố cục rất hạn chế. Vì vậy, với email phải hiển thị ổn định trên các client mục tiêu, **bảng HTML có thể là lựa chọn dàn trang thực dụng**.

Điều này không có nghĩa bảng là phương pháp dàn trang tốt nhất cho mọi website hay mọi email. Nếu chỉ cần một thông báo một cột, HTML đơn giản có thể đã đủ. Hãy dùng bảng bố cục **khi có nhu cầu tương thích thật và sau khi xác định các client cần hỗ trợ**.

### Hai vai trò hoàn toàn khác nhau

Một email xác nhận yêu cầu xem phòng có thể cần:

1. Một **khung email** rộng tối đa khoảng 600 px, căn giữa, có nền và padding.
2. Một **bảng khoản phí** thể hiện từng loại phí và mức tiền tương ứng.

Khung thứ nhất là *cách trình bày*. Bảng thứ hai là *thông tin có quan hệ dữ liệu*.

```text
Email HTML
└── BẢNG BỐ CỤC: làm khung, căn giữa, tạo khoảng cách
    └── Nội dung thông báo
        ├── Tiêu đề và trạng thái yêu cầu
        ├── Đoạn văn giải thích
        ├── BẢNG DỮ LIỆU: khoản phí và số tiền/trạng thái
        │   ├── Tiêu đề cột
        │   └── Các hàng có nhãn
        ├── Liên kết kiểm tra trạng thái
        └── Chân thư
```

**Quy tắc trung tâm:** hai thứ đều viết bằng thẻ `table` nhưng **không được gắn cùng vai trò ngữ nghĩa**.

## 2. Phân biệt theo câu hỏi người đọc cần trả lời

Đừng quyết định chỉ vì bảng “trông giống một cái lưới”.

| Câu hỏi | Bảng bố cục (*layout table*) | Bảng dữ liệu (*data table*) |
| --- | --- | --- |
| Vì sao dùng `table`? | Để căn khối, tạo cột, giữ khoảng cách khi client email hỗ trợ CSS hạn chế. | Để diễn đạt quan hệ giữa tiêu đề hàng/cột và các ô dữ liệu. |
| Người đọc có cần hiểu “hàng thứ mấy, cột thứ mấy” không? | **Không.** Những vị trí chỉ phục vụ bố cục. | **Có thể cần.** Hàng/cột mang ý nghĩa. |
| Có tiêu đề hàng/cột thật không? | Không có; không tạo `th` giả cho việc dàn trang. | Có; dùng `th` và `scope` thích hợp. |
| Dùng `role="presentation"`? | **Nên dùng** khi bảng chỉ để dàn trang. | **Không dùng** vì nó có thể làm mất ngữ nghĩa bảng. |
| Dùng `<caption>`? | Không cần: bảng không đại diện cho một tập dữ liệu. | Nên có khi cần tên/ngữ cảnh để hiểu dữ liệu. |
| Khi CSS bị bỏ qua? | Nội dung vẫn cần đọc theo thứ tự hợp lý. | Quan hệ dữ liệu vẫn cần rõ nhờ HTML gốc. |
| Ví dụ | Bảng căn giữa nội dung email hoặc tạo vùng header/body/footer. | Bảng chi phí thuê, hóa đơn, lịch biểu có hàng và cột. |

### Kiểm tra nhanh bằng cách đọc thành tiếng

Nếu muốn mô tả:

- “Đây là khung giúp logo ở trên và nội dung bên dưới” → **bảng bố cục**.
- “Dòng Tiền thuê thuộc cột Khoản phí, giá trị thuộc cột Mức phí” → **bảng dữ liệu**.
- “Chỉ có hai khoản giá–nhãn nhỏ, đọc thành hai câu còn rõ hơn” → có thể **không cần bảng dữ liệu**; dùng đoạn văn hoặc danh sách mô tả.
- “Các hàng là những ngày, các cột là khung giờ” → bảng dữ liệu nếu mối quan hệ ngày–khung giờ thật sự quan trọng.

Một bảng HTML không trở thành bảng dữ liệu chỉ vì có viền, màu xen kẽ hoặc nhiều cột.

## 3. `role="presentation"` làm gì?

Trong HTML/ARIA, `role="presentation"` (đồng nghĩa trong nhiều ngữ cảnh với `role="none"`) nói rằng **ngữ nghĩa cấu trúc của chính phần tử được đánh dấu không được công bố theo vai trò bảng thông thường** trong trường hợp thích hợp.

Với một bảng bố cục:

```html
<table
  role="presentation"
  border="0"
  cellpadding="0"
  cellspacing="0"
  width="100%"
>
  <tr>
    <td>
      <h1>Thông tin yêu cầu xem phòng</h1>
      <p>Đây là nội dung cần người nhận đọc.</p>
    </td>
  </tr>
</table>
```

Ý nghĩa mong muốn:

- Bảng chỉ là **phương tiện tạo khung**.
- Công nghệ hỗ trợ không cần thông báo “bảng có 1 hàng, 1 cột” chỉ để người dùng đọc tiêu đề và đoạn văn.
- `h1` và `p` bên trong vẫn là nội dung thật cần đọc.
- Nếu trong ô có `a href`, liên kết vẫn phải có tên và chức năng điều hướng đúng.

### Những điều `role="presentation"` **không làm**

`role="presentation"` **không**:

1. Xóa phần tử khỏi DOM.
2. Tắt hiển thị của bảng trên màn hình.
3. Tắt CSS hoặc các thuộc tính `width`, `cellpadding`, `cellspacing`.
4. Tự làm nội dung trong ô biến mất khỏi công nghệ hỗ trợ.
5. Tự sửa thứ tự đọc không hợp lý.
6. Biến một bảng dữ liệu thành bảng “đẹp hơn” hay dễ đọc hơn.
7. Bảo đảm mọi ứng dụng email và trình đọc màn hình luôn xử lý ARIA giống nhau.

Đặc biệt, **không thay thế** `role="presentation"` bằng `aria-hidden="true"` trên bảng bố cục có nội dung quan trọng. `aria-hidden="true"` có thể khiến cả nội dung bên trong bị loại khỏi cây trợ năng, bao gồm văn bản, link hoặc nút.

### Vì sao một bảng trang trí cần loại bỏ ngữ nghĩa bảng?

Không có role trình bày, trình đọc màn hình có thể giới thiệu một bảng chỉ dùng để căn layout như một cấu trúc hàng/cột. Với nhiều bảng lồng nhau, người dùng có thể phải nghe các thông báo về “bảng”, “hàng”, “cột” **không giúp hiểu nội dung**.

Việc gắn `role="presentation"` nhằm tránh một lớp nhiễu ngữ nghĩa đó. Tuy nhiên, ứng dụng đọc thư có thể lọc thuộc tính `role` hoặc thay đổi HTML trước khi trình đọc màn hình nhận được. Do đó hãy **giữ bảng bố cục đơn giản và theo thứ tự đọc đúng**, kể cả khi role không có hiệu lực trong một client cụ thể.

## 4. Bảng bố cục cơ bản: một cột là điểm xuất phát tốt

Mẫu đơn giản để tạo khung email:

```html
<table
  role="presentation"
  width="100%"
  border="0"
  cellpadding="0"
  cellspacing="0"
  bgcolor="#f3f5f7"
  style="width:100%;border-collapse:collapse;background-color:#f3f5f7;"
>
  <tr>
    <td align="center" style="padding:24px 12px;">
      <table
        role="presentation"
        width="100%"
        border="0"
        cellpadding="0"
        cellspacing="0"
        style="width:100%;max-width:600px;border-collapse:collapse;"
      >
        <tr>
          <td
            bgcolor="#ffffff"
            style="padding:24px;background-color:#ffffff;"
          >
            <h1 style="margin:0 0 16px;font-size:24px;line-height:1.3;">
              Yêu cầu xem phòng đã được tiếp nhận
            </h1>
            <p style="margin:0;font-size:16px;line-height:1.5;">
              Vui lòng kiểm tra trạng thái trước khi đến địa điểm.
            </p>
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
```

Trong ví dụ:

- Bảng ngoài tạo nền toàn vùng.
- Một ô `td` căn giữa vùng nội dung.
- Bảng trong giới hạn chiều rộng theo CSS có thể được client hỗ trợ.
- Phần tử `h1` và `p` vẫn chứa nội dung.
- **Cả hai bảng đều là bố cục**, nên từng bảng đều có `role="presentation"`.
- Không dùng `th` ở đây vì không có tiêu đề hàng/cột dữ liệu.

### Tại sao có cả thuộc tính HTML và inline CSS?

Các thuộc tính như:

```html
width="100%"
border="0"
cellpadding="0"
cellspacing="0"
align="center"
bgcolor="#ffffff"
```

và các khai báo như:

```css
width: 100%;
border-collapse: collapse;
padding: 24px;
background-color: #ffffff;
```

có thể được kết hợp làm **phương án tương thích** cho môi trường email có hỗ trợ khác nhau. Một số thuộc tính trình bày HTML đã cũ đối với website hiện đại nhưng vẫn được dùng có chủ đích trong mẫu email.

Không có bảo đảm mọi client cùng xử lý mọi thuộc tính hoặc giữ nguyên tất cả inline style. Đừng chỉ kiểm thử một trình duyệt web rồi tuyên bố mẫu email tương thích rộng.

### Một lưu ý về `max-width`

`max-width:600px` hữu ích ở nhiều môi trường, nhưng không phải mọi bộ kết xuất email đều hỗ trợ giống nhau. Trên một số client máy tính, vùng thư có thể rộng hơn dự tính; với những dự án cần độ chính xác cao, có thể cần mẫu *fluid-hybrid* hoặc kỹ thuật dành riêng cho client mục tiêu.

Bài này chọn **một cột và nội dung vẫn đọc được khi `max-width` không có tác dụng**, thay vì hứa giao diện pixel-perfect ở tất cả ứng dụng đọc thư.

## 5. Bảng bố cục lồng nhau: role phải đặt ở đâu?

Nếu email dùng ba bảng chỉ để tạo vùng header, nội dung và nút hành động, những bảng đó đều là **bảng bố cục riêng**.

```html
<table role="presentation" border="0" cellpadding="0" cellspacing="0">
  <tr>
    <td>
      <table role="presentation" border="0" cellpadding="0" cellspacing="0">
        <tr>
          <td>
            <p>Thông báo gửi tới người đăng ký.</p>
          </td>
        </tr>
      </table>

      <table role="presentation" border="0" cellpadding="0" cellspacing="0">
        <tr>
          <td>
            <a href="https://example.org/yeu-cau">
              Xem yêu cầu của bạn
            </a>
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
```

**Không giả định đặt role ở bảng ngoài sẽ tự đặt role ở mọi bảng con.** Mỗi bảng lồng nhau dùng để dàn trang nên được xem xét riêng.

Không cần thêm `role="presentation"` lên từng `td` hoặc `tr` theo thói quen khi role đã được đặt phù hợp ở bảng bố cục. Nhiều khai báo ARIA không cần thiết làm mã khó bảo trì và tăng rủi ro tương thích.

### Tránh lồng bảng chỉ để tạo một khoảng trống

Một số mẫu email cũ tạo nhiều bảng một hàng chỉ làm spacer. Khi có thể dùng `padding` ổn định trên `td`, đó thường là lựa chọn đơn giản hơn.

```html
<!-- Đơn giản: khoảng cách nằm trên ô chứa nội dung -->
<td style="padding:20px 24px;">
  <p style="margin:0;">Nội dung thư.</p>
</td>
```

Đừng thêm một bảng chỉ có ô rỗng rồi buộc người dùng trình đọc màn hình đi qua cấu trúc vô nghĩa nếu không có lý do tương thích đã được kiểm thử.

## 6. Bảng dữ liệu thật: giữ `table`, `caption` và `th`

Giả sử email thông báo **các khoản phí tham khảo của phòng P201**. Người đọc cần biết mỗi khoản phí tương ứng với mức nào.

Đây là **bảng dữ liệu**:

```html
<table
  width="100%"
  border="1"
  cellpadding="8"
  cellspacing="0"
  style="width:100%;border-collapse:collapse;"
>
  <caption style="text-align:left;font-weight:bold;padding:0 0 8px;">
    Các khoản phí tham khảo của phòng P201
  </caption>

  <thead>
    <tr>
      <th scope="col" align="left">Khoản phí</th>
      <th scope="col" align="left">Mức tiền hoặc tình trạng</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row" align="left">Tiền thuê mỗi tháng</th>
      <td>5.000.000 VND</td>
    </tr>
    <tr>
      <th scope="row" align="left">Tiền cọc dự kiến</th>
      <td>5.000.000 VND</td>
    </tr>
    <tr>
      <th scope="row" align="left">Điện và nước</th>
      <td>Tính riêng; cần xác nhận đơn giá</td>
    </tr>
  </tbody>
</table>
```

**Điểm cốt lõi: bảng này không có `role="presentation"`.**

- `caption` cho bảng một **tên/ngữ cảnh**.
- `thead` nhóm hàng tiêu đề cột; `tbody` nhóm dữ liệu.
- `th scope="col"` xác định tiêu đề cho **cột**.
- `th scope="row"` gắn nhãn cho **hàng**.
- `td` chứa giá trị tương ứng.
- `border`/`cellpadding`/`style` chỉ giúp trình bày; quan hệ dữ liệu đến từ **thẻ và thuộc tính ngữ nghĩa**, không đến từ viền.

Trong trình đọc màn hình có hỗ trợ bảng, người dùng có thể điều hướng hàng/cột và hiểu ô “5.000.000 VND” thuộc “Tiền thuê mỗi tháng” hay “Tiền cọc dự kiến”.

### Mỗi ô đều cần bối cảnh

Nếu chỉ đọc riêng `5.000.000 VND`, người dùng chưa biết đó là tiền gì. Tiêu đề hàng và cột tạo bối cảnh. Vì vậy, **không thay các thẻ `th` bằng `td` chỉ để làm tất cả ô có kiểu chữ giống nhau**.

Khi muốn `th` không đậm hoặc không căn giữa theo kiểu mặc định, hãy dùng CSS/thuộc tính trình bày phù hợp:

```html
<th
  scope="row"
  align="left"
  style="text-align:left;font-weight:normal;"
>
  Tiền cọc dự kiến
</th>
```

Ngữ nghĩa `th` vẫn còn dù hình thức thay đổi.

### Khi nào bảng dữ liệu trở nên phức tạp?

Nếu bảng có tiêu đề nhiều cấp, ô ghép `rowspan`/`colspan` hoặc cấu trúc khó hiểu, việc xác định quan hệ tiêu đề–ô dữ liệu phức tạp hơn. Website thông thường có thể cần `id`/`headers` cùng mô hình tiêu đề thích hợp.

**Trong email, hãy ưu tiên bảng dữ liệu đơn giản, ít cột, ít ghép ô** nếu có thể. Các ứng dụng email và tổ hợp trình đọc màn hình có thể không hỗ trợ mọi mô hình ngữ nghĩa phức tạp giống nhau. Với dữ liệu phức tạp, cân nhắc một bản tóm tắt dễ đọc trong email và **liên kết tới trang web truy cập được** chứa bảng đầy đủ.

## 7. Sai lầm đối lập: làm mất ngữ nghĩa bảng dữ liệu

Đây là lỗi phổ biến khi áp dụng máy móc công thức “email phải dùng `role="presentation"` cho mọi bảng”.

```html
<!-- SAI: bảng dữ liệu thực nhưng gắn role presentation -->
<table role="presentation">
  <tr>
    <td>Khoản phí</td>
    <td>Mức tiền</td>
  </tr>
  <tr>
    <td>Tiền cọc</td>
    <td>5.000.000 VND</td>
  </tr>
</table>
```

Có hai vấn đề:

1. `role="presentation"` nói rằng bảng chỉ để trang trí/dàn trang, trong khi hàng và cột **có quan hệ dữ liệu thật**.
2. Hàng đầu không dùng `th`, nên không thể hiện tiêu đề cột bằng ngữ nghĩa HTML.

Mẫu sửa:

```html
<table border="1" cellpadding="8" cellspacing="0">
  <caption>Khoản phí tham khảo</caption>
  <thead>
    <tr>
      <th scope="col">Khoản phí</th>
      <th scope="col">Mức tiền</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Tiền cọc</th>
      <td>5.000.000 VND</td>
    </tr>
  </tbody>
</table>
```

Không phải cứ bỏ `role="presentation"` là bảng đã tốt. **Cần thêm tiêu đề phù hợp và nội dung có thể hiểu được**.

### Có phải bảng hai cột nhãn–giá trị luôn cần `table`?

Không. Với hai dữ kiện ngắn, các đoạn văn có thể rõ và bền vững hơn:

```html
<p>Tiền thuê: <strong>5.000.000 VND/tháng</strong>.</p>
<p>Tiền cọc dự kiến: <strong>5.000.000 VND</strong>.</p>
```

Lựa chọn dựa vào **mối quan hệ và khối lượng dữ liệu**, không phải quy tắc “có hai cột trên màn hình thì phải dùng table”.

## 8. Bảng dữ liệu có thể nằm bên trong bảng bố cục

Một email hoàn chỉnh có thể lồng **bảng dữ liệu** bên trong một ô của **bảng bố cục**:

```text
table[role=presentation]  ← khung thư
└── tr
    └── td
        ├── h1          ← tên thông báo
        ├── p           ← diễn giải
        └── table       ← bảng dữ liệu, KHÔNG role=presentation
            ├── caption
            ├── thead
            │   └── th[scope=col]
            └── tbody
                ├── th[scope=row]
                └── td
```

Trong trường hợp này:

- Bảng ngoài **không có dữ liệu theo hàng/cột**, chỉ căn nội dung.
- Bảng trong có **dữ liệu thực**, phải giữ semantics.
- Vai trò `presentation` của bảng ngoài **không phải lý do để xóa ngữ nghĩa của bảng dữ liệu bên trong**.
- Nội dung cần được kiểm thử trong từng ứng dụng đọc thư, bởi việc xử lý ARIA và HTML có thể khác nhau.

### Không gắn `role="presentation"` vào mọi `table` bằng phép thay chuỗi

Một bộ sinh email có thể có hàm tạo bảng bố cục và hàm tạo bảng dữ liệu riêng:

```text
Tạo khung layout:
  table role="presentation"
  tr / td dành cho bố cục

Tạo dữ liệu:
  table + caption
  thead / tbody
  th scope=col / th scope=row / td
```

Nếu một template engine tự gắn `role="presentation"` vào tất cả bảng sau khi render, bảng dữ liệu sẽ bị ảnh hưởng. Hãy phân biệt **vai trò từ lúc tạo component**, không sửa hàng loạt khi chưa biết bảng dùng cho mục đích gì.

## 9. Thứ tự đọc: bảng bố cục không thể tự sửa DOM sai

Công nghệ hỗ trợ thường xử lý nội dung theo thứ tự tài liệu và ngữ nghĩa mà client cung cấp. Một số bảng tạo bố cục hai cột có thứ tự đọc gây nhầm:

```html
<table role="presentation">
  <tr>
    <td>
      <p>Phòng P201</p>
      <p>Phòng P202</p>
    </td>
    <td>
      <p>5.000.000 VND</p>
      <p>6.000.000 VND</p>
    </td>
  </tr>
</table>
```

Nhìn trên màn hình, hai cột có thể khiến người đọc **tự ghép** tên và giá từng hàng. Nhưng người dùng đọc tuần tự có thể nghe:

```text
Phòng P201
Phòng P202
5.000.000 VND
6.000.000 VND
```

Các mối liên hệ không còn rõ. `role="presentation"` không tạo ra sự gắn kết giữa tên phòng và giá.

### Sửa bằng cấu trúc nội dung đi liền nhau

```html
<table role="presentation" width="100%" border="0"
       cellpadding="0" cellspacing="0">
  <tr>
    <td>
      <p><strong>Phòng P201</strong></p>
      <p>Giá tham khảo: 5.000.000 VND/tháng.</p>
    </td>
  </tr>
  <tr>
    <td>
      <p><strong>Phòng P202</strong></p>
      <p>Giá tham khảo: 6.000.000 VND/tháng.</p>
    </td>
  </tr>
</table>
```

Cách này có thể không giống thiết kế hai cột, nhưng **thứ tự đọc không gây mơ hồ**. Nếu bắt buộc có giao diện hai cột, nên nhóm thông tin mỗi mục trong cùng một ô/khối, sắp DOM theo thứ tự có nghĩa, rồi kiểm thử từng client.

### Một email một cột thường dễ chịu lỗi hơn

Với thông báo giao dịch quan trọng, một cột giúp:

- Ít phụ thuộc vào các media query để xếp lại.
- Dễ đọc khi người dùng tăng cỡ chữ.
- Giảm trường hợp chữ bị cắt trong ô quá hẹp.
- Hạn chế bảng lồng sâu và thông báo hàng/cột không cần thiết.
- Giữ trình tự tiêu đề → thông tin → hành động → chú thích.

Không phải mọi email cần một cột, nhưng **đây là mặc định tốt để bắt đầu và kiểm thử**.

## 10. Bảng bố cục, CSS và độ tương thích của email client

Một mẫu web thông thường có thể sử dụng `div`, CSS Grid, Flexbox, media queries và class. Trong HTML email, mức hỗ trợ những khả năng đó khác nhau. Vì thế các mẫu email tương thích thường kết hợp:

- Bảng đơn giản với `tr`, `td`.
- `role="presentation"` khi bảng **chỉ dàn trang**.
- Thuộc tính trình bày HTML phù hợp như `width`, `align`, `valign`, `cellpadding`, `cellspacing` và `bgcolor`.
- Inline CSS cho các thuộc tính quan trọng như font, màu chữ, khoảng cách, line-height.
- CSS trong `<style>` như **tăng cường có điều kiện** cho responsive hoặc dark mode.
- Nội dung văn bản còn rõ khi các quy tắc kiểu bị loại bỏ.

### Inline CSS và `style` trong `head`

```html
<td
  bgcolor="#ffffff"
  style="background-color:#ffffff;padding:24px;"
>
  <p style="margin:0;color:#242424;font-size:16px;line-height:24px;">
    Nội dung chính của email.
  </p>
</td>
```

Một số môi trường email có thể hỗ trợ phần lớn inline CSS, nhưng không có bảo đảm mọi thuộc tính đều được giữ. Thuộc tính `bgcolor` có thể đóng vai trò phương án tương thích khi client xử lý style hạn chế.

Không nên cho rằng:

```html
<link rel="stylesheet" href="https://example.org/email.css">
```

sẽ được mọi client email tải và áp dụng như một trang web bình thường. Với email có yêu cầu tương thích rộng, **không dựa vào stylesheet ngoài cho bố cục hoặc thông tin thiết yếu**.

### Media query là tăng cường, không phải nền duy nhất

```html
<style>
  @media screen and (max-width: 600px) {
    .email-content {
      padding: 16px !important;
    }
  }
</style>
```

Nếu client hỗ trợ phần tử `style` và media query, padding có thể giảm trên màn hình hẹp. Nếu không, email vẫn phải đọc được với padding/chiều rộng mặc định.

Việc dùng `!important` trong ví dụ không phải một cách “ép mọi client” tuân theo; các ứng dụng có thể bỏ qua style hoặc có quy tắc riêng.

### Dark mode

Một số client tự điều chỉnh màu nền/chữ ở chế độ tối; một số client khác giữ nguyên màu. Đừng vẽ một bảng có chữ sáng chỉ vì giả định nền sẽ luôn tối hoặc ngược lại.

Nên thử:

- Chữ khi client thay màu.
- Link trên nền được client đổi màu.
- Logo tối trên nền tối; dùng ảnh có nền/độ tương phản phù hợp.
- Biểu tượng quan trọng không chỉ thể hiện bằng màu.
- Thông tin cốt lõi không nằm trong một nền ảnh có thể bị chặn.

## 11. Một “nút” email tương thích vẫn phải là liên kết thật

Email thường cần nút hành động như **“Kiểm tra trạng thái yêu cầu”**. Không dùng `button onclick` vì JavaScript thường không được hỗ trợ trong nội dung email theo cách một trang web có thể sử dụng.

Một kỹ thuật thường gặp là **bảng bố cục một ô**, chứa một `a href`:

```html
<table
  role="presentation"
  border="0"
  cellpadding="0"
  cellspacing="0"
>
  <tr>
    <td
      bgcolor="#185d86"
      align="center"
      style="background-color:#185d86;border-radius:4px;"
    >
      <a
        href="https://example.org/yeu-cau/P201"
        style="display:inline-block;padding:14px 22px;
               color:#ffffff;text-decoration:none;
               font-size:16px;line-height:20px;font-weight:bold;"
      >
        Kiểm tra trạng thái yêu cầu xem phòng P201
      </a>
    </td>
  </tr>
</table>
```

**Vì sao role presentation ở đây đúng?**

- Bảng chỉ tạo nền/kích thước cho nút.
- Không có dữ liệu theo hàng/cột.
- `a href` mới là **điều khiển điều hướng thật**.
- Văn bản link nói rõ đích; ngay cả khi nền màu hoặc border-radius không hiện, link vẫn có tên.

### Hạn chế và kiểm thử thực tế

Một số client có thể xử lý `display:inline-block`, padding trên `a` hoặc `border-radius` khác nhau. Không nên đảm bảo rằng toàn bộ vùng nền luôn nhấn được chỉ vì trông như nút: **vùng nhấp thực tế phụ thuộc vào anchor được render**.

Cần kiểm thử:

1. Có thể mở link bằng bàn phím/công nghệ hỗ trợ trong môi trường đọc thư tương ứng không?
2. Văn bản link có còn dễ đọc nếu CSS bị bỏ qua không?
3. Đích là URL HTTPS đúng và người dùng có thể nhận diện mục đích không?
4. Nếu nút trông nhỏ hơn trên một client, link vẫn có thể kích hoạt không?

Nếu triển khai sản phẩm thật, cân nhắc kỹ thuật nút chuyên biệt cho client được hỗ trợ (ví dụ mẫu dành cho một số phiên bản Outlook) **chỉ sau khi kiểm thử**, không sao chép một khối điều kiện phức tạp mà không hiểu nội dung dự phòng.

### Đừng dùng link thiếu ý nghĩa

Kém rõ:

```html
<a href="https://example.org/yeu-cau/P201">Bấm vào đây</a>
```

Tốt hơn:

```html
<a href="https://example.org/yeu-cau/P201">
  Xem trạng thái yêu cầu xem phòng P201
</a>
```

Người dùng trình đọc màn hình có thể duyệt **danh sách liên kết** tách khỏi đoạn văn xung quanh. Vì thế tên link cần tự diễn đạt mục đích.

## 12. Bảng dữ liệu trên màn hình hẹp: giữ quan hệ trước, làm đẹp sau

Màn hình điện thoại và cửa sổ email hẹp có thể khiến một bảng chi phí nhiều cột tràn ngang hoặc khó đọc.

Không nên giải quyết bằng cách:

- Ẩn cột “Mức tiền” bằng `display:none` chỉ để vừa bề rộng.
- Chuyển mọi `tr`/`td` thành khối bằng CSS nhưng xóa ngữ nghĩa bảng hoặc làm mất liên hệ tiêu đề–ô.
- Chỉ giữ bảng trong ảnh chụp; ảnh có thể bị chặn và khó zoom.
- Phụ thuộc hoàn toàn vào một media query mà nhiều client mục tiêu không hỗ trợ.

### Chiến lược đơn giản nhất: ít cột và nội dung rõ

Với email có hai cột:

| Khoản phí | Mức tiền hoặc tình trạng |
| --- | --- |
| Tiền thuê/tháng | 5.000.000 VND |
| Tiền cọc | 5.000.000 VND |
| Điện/nước | Tính riêng |

có thể giữ bằng bảng dữ liệu HTML đơn giản, cho phép văn bản xuống dòng:

```html
<td
  style="padding:8px;overflow-wrap:break-word;
         word-break:normal;"
>
  Tính riêng; cần xác nhận đơn giá
</td>
```

Hãy thử thực tế vì một số client có thể không hỗ trợ cùng quy tắc ngắt chữ. Nếu cần diễn đạt nhiều cột, nhiều cấp hoặc hàng trăm dữ kiện, **tóm tắt vài chỉ số thiết yếu và liên kết tới trang chi tiết trên web** có thể tốt hơn gửi toàn bộ bảng phức tạp qua email.

### Link bản web không thay nội dung thiết yếu của email

```html
<p>
  Các khoản phí trên chỉ là tham khảo. Xem thông tin cập nhật tại
  <a href="https://example.org/phong/P201">
    trang chi tiết phòng P201
  </a>.
</p>
```

Một liên kết web hữu ích khi người nhận cần bảng có chức năng tương tác/zoom tốt hơn. Nhưng nếu email mang nội dung cần cho quyết định tức thì, **không nên viết toàn bộ thư chỉ có một ảnh và câu “Xem bản web”**.

Bản web trong sản phẩm thật phải có quyền truy cập phù hợp, không làm lộ thông tin hợp đồng qua một URL công khai.

## 13. Ảnh, font, biểu tượng và nội dung không phụ thuộc tài nguyên

Trong email, ảnh từ nguồn ngoài thường có thể bị chặn hoặc yêu cầu người dùng cho phép tải. Do đó, một email chịu lỗi cần:

- Văn bản tiêu đề, trạng thái yêu cầu và khoản phí được viết thành **HTML text**.
- Ảnh có thuộc tính `alt` phù hợp với mục đích.
- Kích thước ảnh được khai báo để giảm bố cục nhảy và giúp client sắp xếp.
- Font dự phòng có sẵn trên máy thay vì chỉ dựa vào web font.
- Nút hành động là **anchor có chữ**, không phải một ảnh nút không có text.
- Không đặt thông tin duy nhất trong background image, icon hoặc CSS `content`.

### Ảnh có thông tin và ảnh trang trí

Nếu ảnh phòng giúp người nhận nhận diện đối tượng:

```html
<img
  src="https://example.org/media/phong-P201.jpg"
  width="300"
  height="200"
  alt="Ảnh minh họa phòng P201: giường, bàn và cửa sổ"
  style="display:block;max-width:100%;height:auto;"
>
```

Nếu một hình chỉ để trang trí, chẳng hạn đường kẻ đồ họa:

```html
<img
  src="https://example.org/media/hoa-van.png"
  width="120"
  height="12"
  alt=""
  style="display:block;"
>
```

Trong sản phẩm thật, ảnh và nguồn phải tồn tại thực tế, an toàn, và nội dung `alt` phải đúng với ảnh gửi. Các URL `example.org` là **đường dẫn minh họa**, không bảo đảm tệp ảnh tồn tại.

### Logo không thay thế tên đơn vị gửi

Nếu logo không tải, người nhận vẫn cần biết ai gửi email:

```html
<p style="font-size:18px;font-weight:bold;">
  Dịch vụ tìm phòng — thông báo yêu cầu
</p>
```

Đừng để danh tính hệ thống chỉ được biểu diễn bằng ảnh logo.

## 14. Ví dụ HTML email hoàn chỉnh: layout table + data table

Phần này kết hợp hai vai trò bảng trong **một email giao dịch giả định**. Giả sử người dùng gửi yêu cầu xem **phòng P201**, máy chủ đã **tiếp nhận yêu cầu**, nhưng **chưa xác nhận lịch đã giữ chỗ**.

Dữ kiện học tập:

- Mã phòng: **P201**.
- Trạng thái: **Đã tiếp nhận yêu cầu xem phòng; chờ xác nhận lịch**.
- Tiền thuê tham khảo: **5.000.000 VND/tháng**.
- Tiền cọc dự kiến: **5.000.000 VND**.
- Điện/nước: **tính riêng, cần xác nhận đơn giá**.
- Link xem trạng thái: `https://example.org/yeu-cau/P201` (minh họa).
- Link chi tiết phòng: `https://example.org/phong/P201` (minh họa).

### Tài liệu HTML email

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đã tiếp nhận yêu cầu xem phòng P201</title>

    <!-- Tăng cường tùy client: không phải nơi duy nhất chứa style cốt lõi -->
    <style>
      @media screen and (max-width: 600px) {
        .email-cell {
          padding: 16px !important;
        }
      }
    </style>
  </head>

  <body
    bgcolor="#f2f4f6"
    style="margin:0;padding:0;background-color:#f2f4f6;"
  >
    <!-- BẢNG BỐ CỤC NGOÀI: không có ngữ nghĩa dữ liệu -->
    <table
      role="presentation"
      border="0"
      cellpadding="0"
      cellspacing="0"
      width="100%"
      bgcolor="#f2f4f6"
      style="width:100%;border-collapse:collapse;
             background-color:#f2f4f6;"
    >
      <tr>
        <td
          align="center"
          valign="top"
          style="padding:24px 12px;"
        >
          <!-- BẢNG BỐ CỤC TRONG: khung một cột -->
          <table
            role="presentation"
            border="0"
            cellpadding="0"
            cellspacing="0"
            width="100%"
            style="width:100%;max-width:600px;
                   border-collapse:collapse;"
          >
            <tr>
              <td
                class="email-cell"
                bgcolor="#ffffff"
                style="padding:24px;background-color:#ffffff;
                       color:#222222;font-family:Arial,Helvetica,sans-serif;"
              >
                <p
                  style="margin:0 0 16px;font-size:15px;line-height:22px;
                         font-weight:bold;"
                >
                  Dịch vụ tìm phòng — bản minh họa
                </p>

                <h1
                  style="margin:0 0 16px;font-size:24px;
                         line-height:30px;color:#173d5d;"
                >
                  Đã tiếp nhận yêu cầu xem phòng P201
                </h1>

                <p
                  style="margin:0 0 12px;font-size:16px;line-height:24px;"
                >
                  Yêu cầu của bạn đã được tiếp nhận để xem xét.
                  <strong>Lịch xem phòng chưa được xác nhận</strong>;
                  vui lòng kiểm tra trạng thái trước khi đến.
                </p>

                <p
                  style="margin:0 0 20px;font-size:16px;line-height:24px;"
                >
                  Dưới đây là các khoản phí <strong>tham khảo</strong>.
                  Thông tin có thể thay đổi; cần xác nhận điều kiện thật
                  trước khi quyết định thuê.
                </p>

                <!-- BẢNG DỮ LIỆU: TUYỆT ĐỐI KHÔNG role="presentation" -->
                <table
                  border="1"
                  cellpadding="8"
                  cellspacing="0"
                  width="100%"
                  style="width:100%;border-collapse:collapse;
                         border-color:#8b99a6;
                         font-family:Arial,Helvetica,sans-serif;
                         font-size:15px;line-height:22px;"
                >
                  <caption
                    style="text-align:left;font-weight:bold;
                           padding:0 0 8px;font-size:17px;"
                  >
                    Các khoản phí tham khảo của phòng P201
                  </caption>

                  <thead>
                    <tr>
                      <th
                        scope="col"
                        align="left"
                        bgcolor="#e8eef2"
                        style="text-align:left;background-color:#e8eef2;
                               padding:8px;"
                      >
                        Khoản phí
                      </th>
                      <th
                        scope="col"
                        align="left"
                        bgcolor="#e8eef2"
                        style="text-align:left;background-color:#e8eef2;
                               padding:8px;"
                      >
                        Mức tiền hoặc tình trạng
                      </th>
                    </tr>
                  </thead>

                  <tbody>
                    <tr>
                      <th
                        scope="row"
                        align="left"
                        style="text-align:left;padding:8px;"
                      >
                        Tiền thuê/tháng
                      </th>
                      <td style="padding:8px;">
                        5.000.000 VND
                      </td>
                    </tr>

                    <tr>
                      <th
                        scope="row"
                        align="left"
                        style="text-align:left;padding:8px;"
                      >
                        Tiền cọc dự kiến
                      </th>
                      <td style="padding:8px;">
                        5.000.000 VND
                      </td>
                    </tr>

                    <tr>
                      <th
                        scope="row"
                        align="left"
                        style="text-align:left;padding:8px;"
                      >
                        Điện, nước
                      </th>
                      <td style="padding:8px;">
                        Tính riêng; cần xác nhận đơn giá
                      </td>
                    </tr>
                  </tbody>
                </table>

                <p
                  style="margin:20px 0 12px;
                         font-size:16px;line-height:24px;"
                >
                  Bạn có thể tra cứu trạng thái yêu cầu bằng liên kết:
                </p>

                <!-- BẢNG BỐ CỤC NÚT: không chứa dữ liệu bảng -->
                <table
                  role="presentation"
                  border="0"
                  cellpadding="0"
                  cellspacing="0"
                >
                  <tr>
                    <td
                      align="center"
                      bgcolor="#185d86"
                      style="background-color:#185d86;
                             border-radius:4px;"
                    >
                      <a
                        href="https://example.org/yeu-cau/P201"
                        style="display:inline-block;
                               padding:14px 18px;
                               color:#ffffff;text-decoration:none;
                               font-family:Arial,Helvetica,sans-serif;
                               font-size:16px;line-height:22px;
                               font-weight:bold;"
                      >
                        Xem trạng thái yêu cầu P201
                      </a>
                    </td>
                  </tr>
                </table>

                <p
                  style="margin:16px 0 0;
                         font-size:14px;line-height:22px;"
                >
                  Nếu nút không hiển thị đầy đủ,
                  <a
                    href="https://example.org/yeu-cau/P201"
                    style="color:#145c85;text-decoration:underline;"
                  >
                    mở trang kiểm tra trạng thái yêu cầu P201
                  </a>.
                </p>

                <p
                  style="margin:16px 0 0;
                         font-size:14px;line-height:22px;"
                >
                  Xem
                  <a
                    href="https://example.org/phong/P201"
                    style="color:#145c85;text-decoration:underline;"
                  >
                    thông tin phòng P201 và điều kiện thuê
                  </a>
                  trước khi quyết định.
                </p>

                <p
                  style="margin:24px 0 0;
                         font-size:13px;line-height:20px;
                         color:#4d5962;"
                >
                  Đây là email minh họa phục vụ học HTML,
                  không phải thông báo được gửi từ hệ thống thật.
                  Không thanh toán hoặc cung cấp dữ liệu cá nhân
                  chỉ dựa trên một email chưa được xác minh.
                </p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
```

### Nhận diện ba bảng trong ví dụ

| Bảng | Nhiệm vụ | Role | Vì sao? |
| --- | --- | --- | --- |
| Bảng bao toàn email | Nền chung, căn khung. | `role="presentation"` | Hàng/cột không có ý nghĩa dữ liệu. |
| Bảng khung 600 px | Giới hạn bề rộng, padding. | `role="presentation"` | Chỉ hỗ trợ trình bày. |
| Bảng khoản phí | Phí ↔ mức tiền/tình trạng. | **Không có presentation role.** | Có quan hệ dữ liệu; dùng `caption`/`th`/`scope`. |
| Bảng làm nền nút link | Giúp tạo hình nút hành động. | `role="presentation"` | Một ô chỉ dùng bố cục; link mới là tương tác. |

Bảng này nhắc rằng **số lượng bảng không đồng nghĩa số lượng bảng dữ liệu**. Trong cây DOM/email có thể có bốn bảng, nhưng chỉ một bảng mang ngữ nghĩa dữ liệu thực.

### Vì sao thư vẫn hiểu được khi CSS bị giảm hỗ trợ?

- Trạng thái “đã tiếp nhận, chưa xác nhận lịch” là **văn bản**.
- Các khoản phí xuất hiện trong `th` và `td`; không nằm trong ảnh.
- Link là `a href` có tên rõ; không cần JavaScript.
- Bảng bố cục chỉ một cột, thứ tự đọc phù hợp.
- Thuộc tính `role="presentation"` giúp giảm nhiễu bảng khi được giữ, nhưng khi bị bỏ, nội dung vẫn theo thứ tự có nghĩa.
- Inline CSS chỉ giúp định dạng; nếu style trong `head` bị loại bỏ, phần chính vẫn có cấu trúc.

### Điều gì ví dụ không bảo đảm?

- URL và hình ảnh minh họa không tạo endpoint hoặc tài nguyên thật.
- Các client có thể khác nhau về font, bề rộng, viền, màu nền, caption hoặc thuộc tính ARIA.
- Mẫu không chứng minh mọi phiên bản Outlook, Gmail, Apple Mail hoặc webmail đều render y hệt.
- Màu nền của nút có thể khác hoặc bị thay ở dark mode; link vẫn cần thử.
- Thông báo tiếp nhận không phải một bằng chứng yêu cầu được gửi thật; trong sản phẩm, **chỉ sinh email sau khi có trạng thái backend có thẩm quyền**, với nội dung nhất quán.

## 15. Phần văn bản thuần `text/plain`: không chỉ dành cho client cũ

Một email thường được gửi dưới cấu trúc MIME `multipart/alternative` với ít nhất hai phần:

1. `text/plain`: phiên bản văn bản thuần.
2. `text/html`: phiên bản HTML.

Phần mềm gửi thư (dịch vụ email hoặc thư viện phía máy chủ) tạo cấu trúc MIME phù hợp. Một tệp `.html` đơn lẻ **không tự tạo email MIME** và không tự gửi thư.

Đừng để `text/plain` chỉ có câu “Hãy bật HTML để xem thông báo”. Phần văn bản thuần nên chứa **thông tin cốt lõi và link có nghĩa**, đặc biệt khi email có bảng dữ liệu.

### Mẫu `text/plain` tương đương

```text
DỊCH VỤ TÌM PHÒNG — BẢN MINH HỌA

ĐÃ TIẾP NHẬN YÊU CẦU XEM PHÒNG P201

Yêu cầu xem phòng P201 đã được tiếp nhận để xem xét.
Lịch xem phòng CHƯA được xác nhận.
Vui lòng kiểm tra trạng thái trước khi đến.

CÁC KHOẢN PHÍ THAM KHẢO
- Tiền thuê mỗi tháng: 5.000.000 VND
- Tiền cọc dự kiến: 5.000.000 VND
- Điện, nước: tính riêng; cần xác nhận đơn giá.

Kiểm tra trạng thái:
https://example.org/yeu-cau/P201

Thông tin phòng và điều kiện thuê:
https://example.org/phong/P201

Đây là thông báo minh họa để học HTML email,
không phải email giao dịch thật.
```

### Vì sao không cố vẽ bảng bằng dấu cách trong text/plain?

Một bảng ASCII có thể lệch cột khi người nhận dùng font tỉ lệ hoặc màn hình hẹp. Với ít dòng dữ liệu, mỗi dòng theo dạng **nhãn: giá trị** dễ đọc và tương đối bền vững hơn.

Nếu dữ liệu quá nhiều, nên cung cấp một bản tóm tắt và URL tới trang có bảng truy cập được, thay vì yêu cầu người nhận đọc một khối ASCII hàng trăm ký tự ngang.

### HTML và plain text phải thống nhất

Không được để:

- HTML nói “Yêu cầu đã tiếp nhận”, còn plain text nói “Lịch đã xác nhận”.
- HTML ghi tiền cọc 5.000.000 VND, plain text ghi 500.000 VND.
- HTML có ngày/giờ theo múi giờ địa điểm, plain text bỏ múi giờ và làm lịch mơ hồ.

Sản phẩm thật nên tạo hai phiên bản từ **cùng dữ liệu đã được xác nhận**, tránh nhập tay hai nơi rồi lệch thông tin.

## 16. Khi email client bỏ qua `role="presentation"` thì sao?

Một số ứng dụng email có thể loại bỏ hoặc thay đổi thuộc tính HTML/ARIA. Khi đó bảng dàn trang có thể được một số trình đọc màn hình nhận diện như bảng thường.

**Không có một thuộc tính đơn lẻ nào bù được tất cả biến thể hỗ trợ.** Vì vậy cần thiết kế nhiều lớp:

1. Gắn `role="presentation"` trên đúng bảng bố cục vì đây là ý định ngữ nghĩa.
2. Giữ **số lượng bảng bố cục tối thiểu**, không lồng sâu vô cớ.
3. Giữ **thứ tự DOM hợp lý**: heading → đoạn giải thích → dữ liệu → hành động.
4. Không nhét nội dung khác chủ đề vào các cột chỉ để tạo vị trí.
5. Bảng dữ liệu vẫn phải có `th` và `caption` thích hợp.
6. Cung cấp `text/plain` tương đương.
7. Thử bằng trình đọc màn hình trong các client email thực tế được hỗ trợ.
8. Khi cần dữ liệu phức tạp, thêm URL tới một trang web có khả năng truy cập tốt.

Một câu trả lời sai thường gặp là “Nếu role bị strip thì dùng `aria-hidden=true`”. Cách đó có thể **giấu nội dung cần đọc**, nên không phải biện pháp dự phòng an toàn.

## 17. Vì sao không dùng JavaScript hoặc biểu mẫu tương tác trong email?

Bối cảnh HTML email khác trang web:

- JavaScript trong nội dung email thường bị chặn/loại bỏ và **không phải nền tảng đáng tin** để kích hoạt hành động.
- Form HTML tương tác có thể bị các client hạn chế hoặc xử lý rất khác nhau.
- Cookie, storage, iframe, trình phát media và tài nguyên bên ngoài không hoạt động giống một website bình thường.
- Email có thể được chuyển tiếp, lưu trữ, mở trong chế độ offline hoặc xem qua ứng dụng bảo mật.

Nếu muốn người nhận **chấp nhận lịch hẹn, cập nhật hồ sơ, thanh toán hoặc ký hợp đồng**, thông thường nên dùng **liên kết HTTPS tới trang web có form và xử lý máy chủ thật**.

```html
<p>
  Để chọn lại ngày xem phòng, vui lòng
  <a href="https://example.org/yeu-cau/P201">
    mở trang quản lý yêu cầu P201
  </a>.
</p>
```

Nhưng URL trong email thật cần được thiết kế cẩn thận:

- Không gửi token bí mật dài hạn hoặc dữ liệu nhạy cảm dưới dạng đường dẫn công khai nếu có rủi ro lộ/forward.
- Nếu link có quyền truy cập dựa trên token, cần xác thực/giới hạn thời gian và quyền phù hợp với nghiệp vụ.
- Không coi việc email được mở hoặc pixel theo dõi được tải là bằng chứng người nhận thực sự đã đọc/đồng ý.
- Không thực hiện thay đổi trạng thái nhạy cảm chỉ vì một ứng dụng email hoặc công cụ quét bảo mật **tự truy cập URL GET**. Hành động ghi nên yêu cầu xác nhận phù hợp trên trang đích.

**Bố cục email đẹp không thay thế thiết kế giao dịch và xác thực.**

## 18. Bảo mật nội dung và chống nhầm lẫn trong email

Khi template email được điền từ dữ liệu người dùng hoặc hệ thống, HTML có thể gặp rủi ro nếu chèn chuỗi không đáng tin trực tiếp.

Ví dụ một tên phòng do người dùng đặt có chuỗi:

```text
Phòng <img src=x onerror=alert(1)>
```

Không được ghép chuỗi này thành HTML thô trong template. Hệ thống gửi email cần **escape dữ liệu đúng ngữ cảnh** (text, thuộc tính URL...) trước khi sinh `text/html`, đồng thời kiểm soát URL nào được phép đặt vào `href` và `src`.

Dù ứng dụng email có thể chặn script, đó **không phải cơ chế bảo vệ cho template engine**, vì HTML có thể được xem, chuyển tiếp hoặc xử lý qua những hệ thống khác.

### Đường dẫn phải rõ và đáng tin

Kém rõ:

```html
<a href="https://example.org/yeu-cau/P201">
  https://another.example.org/dang-nhap
</a>
```

Văn bản hiển thị khác đích thật có thể khiến người nhận bị lừa hoặc không biết mình sắp tới đâu. Đừng dùng URL hiển thị cố ý gây nhầm lẫn.

Với email của sản phẩm thật:

- Sử dụng domain và HTTPS chính thức theo chính sách tổ chức.
- Tên liên kết mô tả rõ hành động.
- Tránh URL rút gọn khó kiểm tra nếu không cần.
- Không yêu cầu gửi mật khẩu/OTP qua email trả lời chỉ để “xác nhận”.
- Với hóa đơn/chi phí, thông tin giao dịch và điều kiện cần được đối chiếu tại kênh có thẩm quyền.

## 19. Kiểm thử: HTML email không được đánh giá chỉ bằng một trình duyệt

Mở file `.html` trong trình duyệt giúp phát hiện lỗi cú pháp rõ ràng nhưng **không chứng minh tương thích email**. Các ứng dụng thư có thể thay đổi markup và CSS trước khi render.

### Ma trận kiểm thử tối thiểu

| Tình huống | Thao tác | Kết quả cần xác nhận |
| --- | --- | --- |
| Client webmail | Gửi mẫu tới hộp thư thử nghiệm và mở trong webmail mục tiêu. | Cấu trúc hợp lý, link hoạt động, bảng phí còn rõ. |
| Client desktop | Mở thư trong ứng dụng desktop mục tiêu. | Bảng khung không làm tràn, văn bản không mất. |
| Client di động | Mở trên điện thoại/màn hình hẹp. | Có thể đọc mà không cần kéo ngang dài, hoặc có đường xem thay thế khi bảng phức tạp. |
| CSS bị giảm hỗ trợ | Môi trường thử nghiệm bỏ một số inline/header CSS. | Giá, cọc, trạng thái và CTA vẫn hiểu được. |
| Ảnh bị chặn | Tắt tải ảnh ngoài. | Có văn bản và `alt` phù hợp; thông tin chính không mất. |
| Font khác | Không tải web font/đổi font hệ thống. | Tiếng Việt có dấu đọc được, không bị cắt. |
| Dark mode | Bật chế độ tối trong ứng dụng thư. | Màu chữ và nền vẫn đủ tương phản, link thấy rõ. |
| Trình đọc màn hình | Duyệt bằng công nghệ hỗ trợ được hỗ trợ. | Layout table ít gây nhiễu khi role được giữ; data table có tên/tiêu đề. |
| Chỉ bàn phím | Tab đến link hành động. | Link có tên và đích rõ, có thể kích hoạt. |
| Bảng dữ liệu | Điều hướng qua hàng/cột nếu client hỗ trợ. | Có thể hiểu “Tiền cọc” gắn với “5.000.000 VND”. |
| Role bị loại bỏ | Quan sát HTML đã xử lý trong client hoặc kết quả trợ năng. | Nội dung vẫn theo thứ tự đọc có nghĩa, không phụ thuộc tuyệt đối vào ARIA. |
| `text/plain` | Xem bản thuần văn bản. | Có đủ trạng thái, phí, đơn vị và URL, không lệch HTML. |
| Liên kết URL | Kiểm tra link trước khi gửi thật. | URL HTTPS đúng, không trỏ miền lạ hoặc yêu cầu ghi qua GET. |
| Phóng to/chữ lớn | Tăng kích thước chữ/zoom khi client hỗ trợ. | Không có dữ liệu hoặc nút bị che hoàn toàn. |
| Email được chuyển tiếp | Forward mẫu. | Nội dung trọng yếu không phụ thuộc style/ảnh có thể mất khi chuyển tiếp. |

### Quy trình kiểm tra cụ thể

1. Chuẩn bị **dữ liệu giả**; không gửi thông tin khách thuê thật vào các hộp thư thử nghiệm không được phép.
2. Đảm bảo mẫu HTML có `lang="vi"` và charset phù hợp; nguồn MIME thật cần khai báo charset đúng.
3. Kiểm tra **bảng bố cục**: `role="presentation"` ở đúng từng bảng làm khung/nút, không gắn vào bảng khoản phí.
4. Kiểm tra **bảng dữ liệu**: có `caption`, `th scope="col"` và `th scope="row"`, nội dung không được làm phẳng thành ảnh.
5. Tạo cả `text/plain` từ cùng dữ liệu và so sánh từng khoản tiền/trạng thái.
6. Gửi email thử nghiệm qua đường gửi dự kiến; kiểm tra cả phiên bản sau khi được dịch vụ gửi và client nhận xử lý.
7. Mở trên các client mục tiêu; chụp lại tình huống tràn ngang, mất màu, link khó bấm.
8. Tắt tải ảnh; đọc email khi không còn hình minh họa.
9. Dùng trình đọc màn hình nếu có: nghe thứ tự tiêu đề, nội dung, bảng dữ liệu và tên link.
10. Kiểm tra link bằng chuột/bàn phím; đích phải là trang thử nghiệm hoặc kênh có quyền truy cập phù hợp.
11. Kiểm tra biến thể email dài, tiền lớn, chuỗi không có khoảng trắng, tên người Unicode, ngôn ngữ có chiều viết khác nếu sản phẩm hỗ trợ.
12. Chỉnh mẫu, gửi lại và lặp kiểm tra trước khi triển khai.

### Chỉ xem nguồn HTML chưa đủ

Một file nguồn có `role="presentation"` nhưng client có thể bỏ role. Một bảng dữ liệu có `scope` nhưng công nghệ hỗ trợ trên một tổ hợp client cụ thể có thể không dùng đầy đủ. Vì vậy cần phân biệt:

- **Đúng ý định/ngữ nghĩa HTML đầu vào**.
- **HTML/CSS sau xử lý của client**.
- **Cách nội dung thực sự được người dùng cảm nhận**.

Cả ba tầng đều quan trọng.

## 20. Lỗi thường gặp và cách sửa

| Lỗi | Vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng một bảng cho layout nhưng không phân biệt ngữ nghĩa. | Người dùng trình đọc màn hình có thể nghe bảng hàng/cột vô nghĩa. | Đặt `role="presentation"` trên bảng chỉ dàn trang. |
| Đặt `role="presentation"` lên mọi `table` trong email. | Xóa ý định ngữ nghĩa của bảng dữ liệu thật. | Chỉ đặt role trên bảng layout; giữ bảng phí/biểu dữ liệu có ngữ nghĩa. |
| Dùng `aria-hidden="true"` thay presentation role. | Có thể ẩn cả nội dung/link quan trọng khỏi cây trợ năng. | Không ẩn toàn bộ khung chứa nội dung cần đọc. |
| Dùng `th` để căn chữ đậm trong bảng layout. | Tạo ngữ nghĩa tiêu đề dữ liệu giả. | Dùng `td` và CSS để định dạng. |
| Tạo hàng đầu bằng `td` rồi coi như tiêu đề dữ liệu. | Thiếu liên kết tiêu đề cột. | Dùng `th scope="col"`, `th scope="row"` phù hợp. |
| Bảng dữ liệu không có tên/ngữ cảnh. | Người đọc khó biết bảng nói về điều gì. | Cân nhắc `caption` và giải thích ngắn xung quanh. |
| Lồng quá nhiều bảng chỉ để tạo spacer. | Khó bảo trì, tăng nhiễu khi role bị lọc. | Giảm bảng lồng; dùng padding trên `td` khi được hỗ trợ. |
| Bố cục hai cột tách tên mục khỏi giá trị. | Thứ tự đọc mất quan hệ. | Gom nhãn–giá trị cùng khối hoặc dùng bảng dữ liệu thực. |
| Chỉ dùng CSS Grid/Flexbox làm bố cục cốt lõi của email rộng đối tượng. | Một số client không hỗ trợ như kỳ vọng. | Cân nhắc layout table đơn giản và thử thực tế. |
| Cho rằng `max-width`/media query luôn được tuân thủ. | Tràn ngang hoặc vỡ bố cục trên một số client. | Thiết kế fluid một cột, thử client mục tiêu. |
| Dùng `link rel=stylesheet` như trang web và nghĩ mọi client tải CSS. | CSS ngoài có thể bị bỏ. | Inline các kiểu thiết yếu khi phù hợp; HTML vẫn rõ khi bỏ style. |
| Đặt tiền cọc trong `background-image`/CSS `content`. | Hình ảnh/CSS lỗi là mất dữ liệu. | Viết số tiền bằng văn bản HTML thật. |
| Nút hành động là ảnh hoặc `button onclick`. | JavaScript email không đáng tin; ảnh có thể bị chặn. | Dùng `a href` có tên rõ; bảng nút chỉ để trang trí. |
| Đặt mọi thông tin trong ảnh poster. | Người chặn ảnh không đọc được nội dung. | Văn bản chính, alt có mục đích và phiên bản thuần text. |
| Viết `text/plain` chỉ có “Bật HTML”. | Người dùng chế độ text không nhận được dữ liệu cần thiết. | Đưa trạng thái, phí, liên kết bằng văn bản rõ. |
| `text/plain` và HTML lệch giá/cọc/trạng thái. | Gây hiểu lầm thông tin giao dịch. | Sinh hai phần từ cùng dữ liệu máy chủ đã kiểm tra. |
| Link hiển thị miền A nhưng trỏ miền B. | Dễ tạo nhầm lẫn/phishing. | Tên link và đích minh bạch, HTTPS chính thức. |
| Gắn `role="presentation"` rồi nghĩ đã kiểm thử trợ năng xong. | Client có thể strip role; thứ tự đọc vẫn sai. | Kiểm thử với ứng dụng thư và công nghệ hỗ trợ thực tế. |
| Chỉ mở HTML trong Chrome để đánh giá email. | Chrome không phản ánh mọi client email. | Gửi thư thử nghiệm tới các client mục tiêu. |
| Gửi dữ liệu người dùng trực tiếp vào template không escape. | Có thể hỏng HTML hoặc gây rủi ro XSS trong các ngữ cảnh xử lý. | Escape theo ngữ cảnh; kiểm soát URL. |
| Khẳng định email “đã đặt lịch” ngay khi user nhấn Gửi. | Chưa có xác nhận của backend. | Chỉ gửi trạng thái được server ghi nhận, phân biệt tiếp nhận với giữ chỗ. |

## 21. Bài thực hành: sửa email dùng sai ngữ nghĩa bảng

### Bối cảnh

Hệ thống học tập giả định gửi email cho người đăng ký xem **phòng P305**:

- Trạng thái: **Đã tiếp nhận yêu cầu; lịch xem chưa được xác nhận**.
- Tiền thuê tham khảo: **6.000.000 VND/tháng**.
- Tiền cọc dự kiến: **6.000.000 VND**.
- Điện/nước: **tính riêng, cần xác nhận đơn giá**.
- Link xem trạng thái: `https://example.org/yeu-cau/P305` (minh họa).

Yêu cầu:

1. Email phải có khung một cột dễ đọc.
2. Bảng khoản phí có quan hệ rõ giữa **tên khoản phí** và **mức tiền/tình trạng**.
3. Khi CSS hoặc ảnh lỗi, dữ kiện và link vẫn còn.
4. Không dùng JavaScript để mở link hoặc tạo dữ kiện.
5. Có `text/plain` tương đương.
6. Không coi “tiếp nhận yêu cầu” là “đã giữ lịch”.

### Mã ban đầu chưa tốt

```html
<html>
  <body>
    <table width="600">
      <tr>
        <th>Yêu cầu P305</th>
      </tr>
      <tr>
        <td>
          <table role="presentation">
            <tr>
              <td>Khoản phí</td>
              <td>Giá trị</td>
            </tr>
            <tr>
              <td>Tiền thuê</td>
              <td>6.000.000 VND</td>
            </tr>
            <tr>
              <td>Tiền cọc</td>
              <td>6.000.000 VND</td>
            </tr>
          </table>

          <img src="https://example.org/media/nut-xem.png">

          <div onclick="moTrangTrangThai()">
            Kiểm tra trạng thái
          </div>
        </td>
      </tr>
    </table>
  </body>
</html>
```

### Câu hỏi

1. Bảng `width="600"` ngoài đang đóng vai trò **bố cục hay dữ liệu**? Có nên dùng `th` ở hàng tiêu đề không?
2. Tại sao bảng khoản phí **không nên** có `role="presentation"`?
3. Sửa hàng tiêu đề cột thành `th scope="col"` và từng nhãn khoản phí thành `th scope="row"`.
4. Bổ sung `caption` phù hợp và thêm dòng điện/nước.
5. Thay `div onclick` bằng `a href` có tên liên kết rõ ràng.
6. Viết trạng thái “đã tiếp nhận, chưa xác nhận lịch” bằng văn bản; không chỉ dùng màu hoặc ảnh.
7. Nêu tác động khi client loại bỏ role presentation ở bảng ngoài.
8. Viết nội dung `text/plain` đơn giản đủ giá/cọc/điện nước, trạng thái và URL.
9. Nêu ít nhất **năm ca kiểm thử** cho email này.
10. Nếu cần co giãn trên màn hình nhỏ, ưu tiên phương án nào để tránh phụ thuộc tuyệt đối vào media query?

### Đáp án gợi ý: HTML đã sửa

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đã tiếp nhận yêu cầu P305</title>
  </head>
  <body style="margin:0;padding:0;">

    <!-- Bảng chỉ làm KHUNG: dùng presentation role -->
    <table
      role="presentation"
      border="0"
      cellpadding="0"
      cellspacing="0"
      width="100%"
      style="width:100%;border-collapse:collapse;"
    >
      <tr>
        <td align="center" style="padding:16px;">
          <table
            role="presentation"
            border="0"
            cellpadding="0"
            cellspacing="0"
            width="100%"
            style="width:100%;max-width:600px;
                   border-collapse:collapse;"
          >
            <tr>
              <td style="padding:20px;
                         font-family:Arial,Helvetica,sans-serif;">

                <h1 style="font-size:24px;line-height:30px;">
                  Đã tiếp nhận yêu cầu xem phòng P305
                </h1>

                <p style="font-size:16px;line-height:24px;">
                  Lịch xem phòng <strong>chưa được xác nhận</strong>.
                  Các khoản phí dưới đây chỉ để tham khảo.
                </p>

                <!-- Bảng phí là BẢNG DỮ LIỆU: giữ ngữ nghĩa -->
                <table
                  width="100%"
                  border="1"
                  cellpadding="8"
                  cellspacing="0"
                  style="width:100%;border-collapse:collapse;"
                >
                  <caption
                    style="text-align:left;font-weight:bold;
                           padding-bottom:8px;"
                  >
                    Các khoản phí tham khảo của phòng P305
                  </caption>

                  <thead>
                    <tr>
                      <th scope="col" align="left">Khoản phí</th>
                      <th scope="col" align="left">
                        Mức tiền hoặc tình trạng
                      </th>
                    </tr>
                  </thead>

                  <tbody>
                    <tr>
                      <th scope="row" align="left">Tiền thuê/tháng</th>
                      <td>6.000.000 VND</td>
                    </tr>
                    <tr>
                      <th scope="row" align="left">Tiền cọc dự kiến</th>
                      <td>6.000.000 VND</td>
                    </tr>
                    <tr>
                      <th scope="row" align="left">Điện, nước</th>
                      <td>Tính riêng; cần xác nhận đơn giá</td>
                    </tr>
                  </tbody>
                </table>

                <p>
                  <a href="https://example.org/yeu-cau/P305">
                    Kiểm tra trạng thái yêu cầu P305
                  </a>.
                </p>

                <p>
                  Đây là email minh họa, không phải thông báo thật.
                </p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>
```

### Đáp án gợi ý: `text/plain`

```text
ĐÃ TIẾP NHẬN YÊU CẦU XEM PHÒNG P305

Lịch xem phòng chưa được xác nhận.

Các khoản phí tham khảo:
- Tiền thuê/tháng: 6.000.000 VND
- Tiền cọc dự kiến: 6.000.000 VND
- Điện, nước: tính riêng; cần xác nhận đơn giá.

Kiểm tra trạng thái yêu cầu:
https://example.org/yeu-cau/P305

Đây là thông báo minh họa.
```

### Tự kiểm chứng

1. Đọc sơ đồ DOM: hai bảng ngoài đều phục vụ **layout**; bảng phí mang **dữ liệu**.
2. Tìm trong source đúng hai `role="presentation"` trên bảng khung; không có role đó trên bảng phí.
3. Tìm `caption`, hai `th scope="col"` và các `th scope="row"` của từng khoản.
4. Tắt CSS trong một trang thử nghiệm: tên khoản phí, tiền và trạng thái vẫn đọc được.
5. Xem `text/plain`: có đủ 6.000.000 VND cho thuê/cọc, điện nước tính riêng, và “chưa xác nhận”.
6. Thử giao diện điện thoại; bảng không tràn quá mức làm không thể đọc hết số tiền.
7. Mở bằng ứng dụng thư và trình đọc màn hình mục tiêu; kiểm tra việc đọc tiêu đề và quan hệ bảng dữ liệu.
8. Giả lập việc client bỏ `role="presentation"`: thứ tự `h1` → thông báo → bảng phí → link vẫn hợp lý.
9. Thử link bằng bàn phím; nó phải là `a href` thật, không cần `onclick`.
10. Thử ảnh bị chặn: đáp án không dùng ảnh làm dữ liệu chính nên không mất chi phí hoặc CTA.
11. Kiểm tra URL đích, HTTPS và quyền truy cập; đường dẫn minh họa chưa phải endpoint thật.
12. Nếu sinh email từ dữ liệu động, kiểm tra escape nội dung và bảo đảm HTML/plain-text cùng một trạng thái do server cung cấp.

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Một email dùng bảng `table` để căn logo trên cùng và dòng chữ bên dưới. Nội dung trong các ô không có mối liên hệ hàng–cột. Nên đánh dấu bảng thế nào?

**Gợi ý đáp án:** Đây là **bảng bố cục**; `role="presentation"` phù hợp. Nội dung logo có `alt` đúng mục đích và tên đơn vị nên có văn bản thực.

**Câu 2.** Một email có hàng “Tiền thuê” và cột “Mức tiền”. Nếu gắn `role="presentation"` vào bảng này vì “email phải dùng bảng presentation”, điều gì sai?

**Gợi ý đáp án:** Bảng có **quan hệ dữ liệu thật** nên cần giữ ngữ nghĩa bảng, `th scope` và `caption`; role presentation có thể làm mất thông tin cấu trúc cần cho người dùng công nghệ hỗ trợ.

**Câu 3.** Tại sao chỉ có `<td style="font-weight:bold">Khoản phí</td>` không tương đương `<th scope="col">Khoản phí</th>`?

**Gợi ý đáp án:** Chữ đậm là **trình bày**, còn `th scope` xác định **ô tiêu đề cột** để mô tả quan hệ dữ liệu.

**Câu 4.** Nếu ứng dụng email không giữ thuộc tính `role`, email đã hết cơ hội tiếp cận được chưa?

**Gợi ý đáp án:** Chưa. Cần giữ thứ tự đọc rõ ràng, ít bảng layout, văn bản thật, link có tên, bảng phí có header, phần `text/plain` và kiểm thử thực tế. Role chỉ là một lớp trợ giúp.

**Câu 5.** Có thể dùng JavaScript trong email để tính tiền thuê và bật nút xác nhận không?

**Gợi ý đáp án:** Không nên coi JavaScript email là nền đáng tin. Hãy tính/kiểm tra trên server, gửi dữ liệu đã xác nhận và dùng link HTTPS tới trang có xử lý tương tác thật.

**Câu 6.** Email có bảng dàn trang với ba bảng lồng nhau và bảng phí bên trong. Có nên gắn role presentation lên tất cả?

**Gợi ý đáp án:** Chỉ **các bảng layout** mới cần role presentation. Bảng phí thực phải giữ ngữ nghĩa. Hãy xem lại có thể giảm số bảng lồng nhau không.

## Ghi nhớ

- **Bảng bố cục và bảng dữ liệu đều dùng `table` nhưng mục đích khác nhau.** Dùng bảng layout khi cần tương thích HTML email, không biến mọi bảng thành công cụ dàn trang.
- **`role="presentation"` dành cho bảng chỉ tạo bố cục.** Nó nhằm giảm nhiễu ngữ nghĩa bảng; không ẩn văn bản, không làm mất link và không bảo đảm mọi email client đều giữ thuộc tính.
- **Bảng dữ liệu phải giữ quan hệ hàng/cột.** Dùng `caption`, `th`, `scope="col"`, `scope="row"` và `td` phù hợp; **không gắn presentation role vào bảng dữ liệu thật**.
- Nếu bảng dữ liệu nằm trong một bảng layout, hãy **phân vai theo từng bảng**: bảng ngoài có presentation role, bảng trong giữ ngữ nghĩa.
- HTML email cần chịu lỗi: **ít bảng lồng, thứ tự đọc đúng, nội dung dạng text, link `a href` thật**, inline CSS có chọn lọc và không phụ thuộc tuyệt đối vào media query, ảnh hoặc JavaScript.
- Với dữ liệu phức tạp, cân nhắc **bảng đơn giản trong email và liên kết tới bản web truy cập được**. Không xóa cột quan trọng chỉ để vừa màn hình.
- Gửi `text/plain` có nội dung tương đương `text/html`; định dạng bảng có thể chuyển thành từng dòng **nhãn: giá trị** để dễ đọc.
- **Phải kiểm thử trong email client mục tiêu và với công nghệ hỗ trợ**, không chỉ xem HTML trong trình duyệt. Sự đúng đắn của mã nguồn chưa chứng minh giao diện sau xử lý của client vẫn tiếp cận được.
- Khi gửi thông báo giao dịch, **trạng thái, phí, liên kết và quyền truy cập phải dựa trên dữ liệu có thẩm quyền của máy chủ**; bố cục đẹp không thay thế xác thực, bảo mật hay tính chính xác của nội dung.
