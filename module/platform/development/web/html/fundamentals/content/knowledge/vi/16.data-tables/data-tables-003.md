# `thead`, `tbody`, `tfoot` và nhóm hàng

Trong chương **Bảng dữ liệu** của **WEB_HTML**, một bảng có thể chứa hàng chục hoặc hàng trăm dòng. Nếu chỉ đặt liên tiếp các hàng `<tr>`, người đọc khó nhận ra đâu là phần tiêu đề, đâu là dữ liệu và đâu là kết quả tổng hợp. HTML cung cấp ba phần tử để tổ chức bảng theo **nhóm hàng**: `<thead>` cho các hàng tiêu đề, `<tbody>` cho các hàng dữ liệu và `<tfoot>` cho các hàng chân bảng, thường là phần tổng kết.

Đây là cấu trúc **ngữ nghĩa**, không chỉ là cách tô màu từng vùng. Trình duyệt phân tích HTML để tạo cây DOM, công nghệ hỗ trợ có thể khai thác các nhóm hàng, và người đọc vẫn hiểu bảng khi CSS hoặc JavaScript tải chậm hay gặp lỗi. Bài học sẽ giúp bạn sử dụng đúng các phần tử trên, tạo nhiều nhóm `<tbody>` khi cần, liên kết ô tiêu đề với dữ liệu và kiểm tra kết quả trong Developer Tools.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `<thead>`, `<tbody>` và `<tfoot>` theo vai trò ngữ nghĩa, vị trí và số lượng.
- Viết bảng có `<caption>`, các hàng `<tr>`, ô tiêu đề `<th>` và ô dữ liệu `<td>` hợp lý.
- Dùng **nhiều `<tbody>` liền nhau** để nhóm hàng theo tháng, chủ đề hoặc loại dữ liệu.
- Xác định khi nào cần `scope="col"`, `scope="row"` và `scope="rowgroup"`.
- Giải thích vì sao DOM có thể xuất hiện `<tbody>` dù mã HTML không viết rõ phần tử đó.
- Kiểm tra cấu trúc nhóm hàng, hỗ trợ bàn phím, khả năng đọc trên màn hình hẹp và cách bảng hoạt động khi không có CSS/JavaScript.

## 2. Bảng dữ liệu cần cấu trúc gì?

Bảng phù hợp với thông tin có **quan hệ hàng – cột**. Ví dụ: số bài hoàn thành theo lớp, thống kê theo tháng hoặc danh sách bài học có thời lượng và trạng thái. Không nên sử dụng `<table>` chỉ để tạo bố cục nhiều cột cho toàn trang; mục đích đó thuộc về CSS Grid, Flexbox hoặc các cấu trúc HTML phù hợp khác.

Các phần tử quan trọng:

| Phần tử | Ý nghĩa | Bên trong thường có |
|---|---|---|
| `<table>` | Toàn bộ bảng dữ liệu. | `<caption>`, các nhóm hàng và khi cần `<colgroup>`. |
| `<caption>` | Tên hoặc mô tả ngắn của **toàn bộ bảng**. | Văn bản mô tả bảng. |
| `<thead>` | Nhóm các hàng tiêu đề của bảng. | Một hoặc nhiều `<tr>`. |
| `<tbody>` | Nhóm các hàng dữ liệu. | Không hoặc nhiều `<tr>`; thực tế nên chứa các hàng có ý nghĩa. |
| `<tfoot>` | Nhóm hàng cuối, thường chứa tổng, trung bình hoặc ghi chú tổng kết theo cột. | Một hoặc nhiều `<tr>` khi có nội dung. |
| `<tr>` | Một hàng trong bảng. | Các ô `<th>` hoặc `<td>`. |
| `<th>` | Ô **tiêu đề**, định danh hàng, cột hoặc nhóm hàng/cột. | Văn bản, có thể thêm `scope`. |
| `<td>` | Ô **dữ liệu** thông thường. | Văn bản, số liệu, liên kết hoặc nội dung thích hợp. |

Ba phần tử `<thead>`, `<tbody>` và `<tfoot>` đều đóng vai trò **nhóm hàng** (*row group*). Chúng không phải ô, không thay thế `<tr>`, cũng không tự tạo ra số liệu hoặc công thức.

### Cấu trúc thường dùng

```text
table
├── caption                 Tên bảng
├── thead                   Nhóm tiêu đề (0 hoặc 1)
│   └── tr
│       ├── th
│       └── th
├── tbody                   Nhóm dữ liệu thứ nhất
│   ├── tr
│   │   ├── th / td
│   │   └── td
│   └── tr
├── tbody                   Nhóm dữ liệu thứ hai (nếu cần)
│   └── tr
└── tfoot                   Nhóm tổng kết (0 hoặc 1)
    └── tr
        ├── th
        └── td
```

Theo cấu trúc bảng HTML hiện hành, thứ tự nên tuân theo:

1. `<caption>` nếu có, ở đầu `<table>`.
2. Các `<colgroup>` nếu sử dụng, sau caption.
3. **Tối đa một `<thead>`**, trước các nhóm dữ liệu.
4. **Các `<tbody>` liền nhau**; có thể có một hoặc nhiều nhóm.
5. **Tối đa một `<tfoot>`**, nằm sau các hàng hoặc nhóm dữ liệu.

Một số bảng đơn giản có thể viết `<tr>` trực tiếp bên trong `<table>` thay cho khai báo `<tbody>` tường minh. Khi phân tích chuỗi HTML, trình duyệt thường **tự tạo phần tử `<tbody>` trong DOM** để chứa những hàng này. Nếu đã viết nhóm `<tbody>` tường minh, đừng xen các hàng `<tr>` trực tiếp giữa những nhóm đó.

## 3. `<thead>`: nhóm các hàng tiêu đề

`<thead>` chứa các hàng giúp người đọc hiểu ý nghĩa **các cột** hoặc cấu trúc tiêu đề phía trên bảng. Bên trong mỗi hàng, dùng `<th>` khi nội dung thực sự là ô tiêu đề.

```html
<table>
  <caption>Số bài thực hành đã hoàn thành</caption>
  <thead>
    <tr>
      <th scope="col">Học viên</th>
      <th scope="col">HTML</th>
      <th scope="col">CSS</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Lan</th>
      <td>8</td>
      <td>6</td>
    </tr>
    <tr>
      <th scope="row">Minh</th>
      <td>7</td>
      <td>9</td>
    </tr>
  </tbody>
</table>
```

Trong bảng này:

- `<caption>` đặt **tên cho toàn bảng**; tên đó hữu ích khi có nhiều bảng trong cùng một tài liệu.
- `<thead>` có một hàng `<tr>` chứa ba ô tiêu đề cột.
- `scope="col"` nói rằng ô tiêu đề áp dụng cho các ô **cùng cột**.
- Tên Lan và Minh là tiêu đề của **hàng** tương ứng nên dùng `<th scope="row">`, không dùng `<td>` chỉ vì muốn chúng có kiểu chữ giống dữ liệu.

### Có thể có nhiều hàng tiêu đề trong một `<thead>` không?

Có. Chẳng hạn báo cáo so sánh kết quả qua hai tuần có một hàng tiêu đề nhóm và một hàng tiêu đề con:

```html
<table>
  <caption>Bài tập hoàn thành theo tuần</caption>
  <thead>
    <tr>
      <th rowspan="2" scope="col">Lớp</th>
      <th colspan="2">Số bài hoàn thành</th>
    </tr>
    <tr>
      <th scope="col">Tuần 1</th>
      <th scope="col">Tuần 2</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">A</th>
      <td>12</td>
      <td>16</td>
    </tr>
    <tr>
      <th scope="row">B</th>
      <td>10</td>
      <td>14</td>
    </tr>
  </tbody>
</table>
```

`rowspan="2"` giúp tiêu đề “Lớp” chiếm hai hàng; `colspan="2"` giúp “Số bài hoàn thành” phủ hai cột con. Với bảng có nhiều tầng tiêu đề phức tạp, việc kết hợp các ô tiêu đề có thể cần `scope` thích hợp hoặc mối liên hệ `id`/`headers`; hãy kiểm tra với công nghệ hỗ trợ thay vì dựa hoàn toàn vào vẻ ngoài.

**Lưu ý:** Bảng chỉ có **một `<thead>`**, dù bên trong có thể có nhiều hàng. Không tạo một thead mới ở giữa bảng để mở đầu từng nhóm dữ liệu; đó thường là việc của các `<tbody>` hoặc các hàng tiêu đề nhóm bên trong tbody.

## 4. `<tbody>`: nhóm hàng dữ liệu

`<tbody>` chứa các hàng dữ liệu thông thường. Với bảng đơn giản, một tbody là đủ. Khi bảng có những tập hàng rõ ràng, có thể dùng **nhiều tbody liên tiếp** để chia dữ liệu thành các nhóm có cùng cấu trúc cột.

Ví dụ: một bảng tiến độ gồm hai nhóm chủ đề, mỗi nhóm có hai hàng.

```html
<table>
  <caption>Tiến độ hoàn thành bài thực hành</caption>
  <thead>
    <tr>
      <th scope="col">Nhóm chủ đề</th>
      <th scope="col">Nội dung</th>
      <th scope="col">Số bài hoàn thành</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Nền tảng</th>
      <th scope="row">Cấu trúc HTML</th>
      <td>6</td>
    </tr>
    <tr>
      <th scope="row">Văn bản và liên kết</th>
      <td>4</td>
    </tr>
  </tbody>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Thực hành</th>
      <th scope="row">Biểu mẫu</th>
      <td>5</td>
    </tr>
    <tr>
      <th scope="row">Bảng dữ liệu</th>
      <td>3</td>
    </tr>
  </tbody>

  <tfoot>
    <tr>
      <th scope="row" colspan="2">Tổng cộng</th>
      <td>18</td>
    </tr>
  </tfoot>
</table>
```

Từ ví dụ trên, có thể nhận thấy:

1. Hai `<tbody>` là **hai nhóm hàng riêng** nhưng vẫn thuộc cùng một bảng và dùng chung ba cột.
2. Ô `<th scope="rowgroup" rowspan="2">` đặt tên cho **một nhóm hàng**. `rowspan="2"` cho ô tên nhóm trải qua đúng hai hàng trong tbody tương ứng.
3. Các ô `<th scope="row">` đặt tên cho từng dòng nội dung trong nhóm.
4. `<tfoot>` tổng kết 6 + 4 + 5 + 3 = **18** bài; con số phải được tính từ dữ liệu, không phải do phần tử tfoot tự tính.

### Vì sao nhóm hàng có ích?

- **Ngữ nghĩa:** trình duyệt và công nghệ hỗ trợ có thông tin về ranh giới các nhóm.
- **Bảo trì:** lập trình viên hoặc hệ thống xuất bản có thể thêm, bớt các hàng vào đúng nhóm.
- **Trình bày:** CSS có thể tạo khoảng cách hoặc đường phân cách giữa các tbody mà không phải gắn class cho từng hàng.
- **Kiểm tra:** JavaScript có thể chọn từng nhóm riêng và đếm số hàng trong nhóm.

`<tbody>` là **nhóm cấu trúc**, không tự sinh tên nhóm dễ đọc. Nếu người đọc cần nhận diện hai nhóm “Nền tảng” và “Thực hành”, hãy cung cấp **nhãn dưới dạng ô tiêu đề thật** như ví dụ, hoặc một cách trình bày có nghĩa tương đương. Chỉ tạo hai tbody trống tên là chưa đủ để người dùng hiểu ranh giới.

### Khi nào không cần nhiều tbody?

Nếu bảng chỉ có năm hàng kết quả cùng loại và không có ranh giới chủ đề, một tbody đơn giản giúp mã rõ hơn. Đừng tách mỗi hàng thành một tbody chỉ để tạo màu nền khác nhau. Có thể xử lý kiểu xen kẽ bằng CSS trong một nhóm duy nhất.

Nếu hai tập dữ liệu có **bộ cột khác nhau hoặc ý nghĩa khác nhau hoàn toàn**, hai bảng với hai caption riêng thường dễ hiểu hơn so với ép chúng vào một bảng và dùng nhiều tbody.

## 5. `<tfoot>`: nhóm hàng tổng kết

`<tfoot>` dành cho phần cuối của bảng, thường là **tổng cộng, trung bình, số dư hoặc kết luận ngắn dựa trên các cột**. Nó là nhóm hàng, nên vẫn chứa `<tr>` và các ô `<th>`/`<td>`.

```html
<table>
  <caption>Số lượt đăng ký theo kênh</caption>
  <thead>
    <tr>
      <th scope="col">Kênh</th>
      <th scope="col">Lượt đăng ký</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Website</th>
      <td>20</td>
    </tr>
    <tr>
      <th scope="row">Giới thiệu</th>
      <td>12</td>
    </tr>
  </tbody>
  <tfoot>
    <tr>
      <th scope="row">Tổng</th>
      <td>32</td>
    </tr>
  </tfoot>
</table>
```

Hàng tổng kết được đặt trong `<tfoot>` thay vì `<tbody>` vì nó **không phải một dòng dữ liệu cùng loại** với “Website” và “Giới thiệu”. Tuy nhiên, không phải bảng nào cũng cần footer: bảng danh sách học viên thuần túy có thể không có phép tổng hợp hữu ích.

Trong HTML hiện hành, **`<tfoot>` phải đứng sau các nhóm `<tbody>` hoặc hàng dữ liệu trực tiếp**. Một số tài liệu HTML rất cũ hướng dẫn đặt tfoot trước tbody; hãy ưu tiên cấu trúc hiện tại để mã nguồn dễ hiểu và đúng mô hình nội dung hiện hành.

**Phần tử tfoot không tự cộng số.** Nếu dữ liệu được cập nhật từ server hoặc bằng JavaScript, ứng dụng cần cập nhật nội dung ô tổng một cách nhất quán. Việc chỉ di chuyển một hàng vào tfoot không khiến trình duyệt tính lại tổng.

### Phân biệt tfoot với footer của trang

`<tfoot>` thuộc **một bảng**; `<footer>` thuộc phạm vi trang hoặc một phần nội dung như article. Không dùng `<footer>` để chứa hàng tổng trong bảng, và không dùng `<tfoot>` cho chân trang toàn website.

```html
<main>
  <h1>Báo cáo hoạt động</h1>
  <table>
    <caption>Số lượt đăng ký</caption>
    <thead>
      <tr><th scope="col">Kênh</th><th scope="col">Lượt</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">Website</th><td>20</td></tr>
    </tbody>
    <tfoot>
      <tr><th scope="row">Tổng</th><td>20</td></tr>
    </tfoot>
  </table>
</main>
<footer>
  <p>© Trang học HTML. Nội dung minh họa.</p>
</footer>
```

Khi in bảng dài trên nhiều trang, một số trình duyệt có thể lặp lại các hàng thead/tfoot để giúp người đọc theo dõi. **Không coi việc lặp đó là bảo đảm**: nó phụ thuộc trình duyệt và cấu hình in, cần kiểm tra trước khi xuất PDF hoặc in thực tế.

## 6. Ô tiêu đề `<th>` và thuộc tính `scope`

Nhóm hàng không thể tự xác định tất cả quan hệ giữa **từng ô dữ liệu** và nhãn của nó. Để bảng dễ hiểu khi đọc theo hàng, cột hoặc bằng trình đọc màn hình, hãy đánh dấu tiêu đề thật bằng `<th>` và xác định phạm vi phù hợp.

| Thuộc tính | Ý nghĩa chính | Ví dụ dùng |
|---|---|---|
| `scope="col"` | Header cho **cột**. | “Học viên”, “Điểm”, “Ngày học” trong thead. |
| `scope="row"` | Header cho **hàng**. | Tên học viên hoặc tên mặt hàng ở đầu mỗi hàng. |
| `scope="rowgroup"` | Header cho **nhóm hàng** mà ô nằm trong đó. | “Tháng 1”, “Nhóm Nền tảng” trong tbody tương ứng. |
| `scope="colgroup"` | Header cho **nhóm cột** trong các bảng có cấu trúc nhóm cột phù hợp. | Bảng nhiều tầng tiêu đề với các nhóm cột rõ ràng. |

Trong bảng đơn giản, `scope="col"` và `scope="row"` thường đã đủ. Khi dùng `scope="rowgroup"`, ô tiêu đề cần thực sự mang tên nhóm và nằm trong **đúng tbody**. Không áp dụng thuộc tính này chỉ vì muốn chữ đậm.

Một ví dụ tên nhóm hàng ở đầu mỗi tbody:

```html
<table>
  <caption>Danh sách chủ đề theo giai đoạn</caption>
  <thead>
    <tr>
      <th scope="col">Nội dung</th>
      <th scope="col">Số tiết</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th colspan="2" scope="rowgroup">Giai đoạn 1: Cơ bản</th>
    </tr>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>3</td>
    </tr>
    <tr>
      <th scope="row">Văn bản ngữ nghĩa</th>
      <td>2</td>
    </tr>
  </tbody>

  <tbody>
    <tr>
      <th colspan="2" scope="rowgroup">Giai đoạn 2: Thực hành</th>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>4</td>
    </tr>
  </tbody>
</table>
```

Mỗi hàng tiêu đề giai đoạn nằm **bên trong tbody được đặt tên** và dùng `colspan="2"` để chiếm toàn chiều ngang bảng. Tuy nhiên, mức độ công nghệ hỗ trợ đọc rõ quan hệ nhóm hàng có thể khác nhau, nhất là với bảng nhiều mức lồng ghép. Với bảng phức tạp hơn, có thể cần mối quan hệ `id` và `headers` để khai báo tường minh những ô tiêu đề liên quan; ưu tiên cấu trúc càng đơn giản càng tốt và kiểm thử thật.

### Caption khác với hàng tiêu đề và nhóm hàng

`<caption>` trả lời câu hỏi **“Đây là bảng gì?”**, trong khi ô `<th>` trả lời **“Giá trị này thuộc hàng/cột/nhóm nào?”**. Ví dụ caption “Tiến độ hoàn thành bài thực hành” không thể thay cho các tiêu đề “Nội dung” và “Số bài hoàn thành”.

Đừng biến caption thành hàng đầu tiên dùng `<td colspan="3">` chỉ để tạo kiểu. Một caption thật giúp bảng có tên rõ ràng và quan hệ ngữ nghĩa phù hợp hơn.

## 7. Trình duyệt tự tạo `<tbody>` khi phân tích HTML

Đây là hành vi quan trọng để hiểu **DOM thực tế**. Xét đoạn HTML tối giản sau:

```html
<table id="bang-ngan">
  <tr>
    <th scope="col">Bài</th>
    <th scope="col">Điểm</th>
  </tr>
  <tr>
    <th scope="row">HTML</th>
    <td>9</td>
  </tr>
</table>
```

Bạn không viết `<tbody>`; tuy vậy, khi **trình duyệt phân tích tài liệu `text/html`**, nó thường tạo `<tbody>` và đặt cả hai hàng vào đó. Vì vậy, cây DOM có thể gần với:

```text
table#bang-ngan
└── tbody
    ├── tr
    │   ├── th
    │   └── th
    └── tr
        ├── th
        └── td
```

Hệ quả kỹ thuật:

```js
const table = document.querySelector("#bang-ngan");

console.log("Số tbody trong DOM:", table.tBodies.length); // thường là 1
console.log("TR con trực tiếp:", table.querySelectorAll(":scope > tr").length); // 0
console.log("TR trong tbody:", table.querySelectorAll("tbody > tr").length); // 2
```

Không viết CSS chọn trực tiếp `table > tr` rồi ngạc nhiên vì không hoạt động sau khi DOM được tạo từ mã HTML. Hãy chọn theo cấu trúc thực tế, chẳng hạn `tbody > tr`, và **ưu tiên viết tbody tường minh** trong tài liệu học hoặc mã cần dễ bảo trì.

Đoạn mã ví dụ trên cũng cho thấy: hai hàng không mặc nhiên được tách thành thead và tbody. Trình duyệt không suy luận rằng hàng đầu tiên chứa `<th>` phải là `<thead>`. Nếu muốn hàng tiêu đề riêng, **bạn phải viết `<thead>`**.

Lưu ý: DOM có thể khác nếu bạn xây dựng bảng bằng các API JavaScript, thao tác DOM thủ công hoặc phân tích tài liệu theo định dạng khác với `text/html`. Kết luận trên tập trung vào cách trình duyệt phân tích **mã HTML thường gặp**.

## 8. Kiểm tra các nhóm hàng trong Developer Tools

Hãy mở trang có bảng nhiều tbody ở mục 4, thêm `id="bang-tien-do"` cho `<table>`, rồi chọn **Developer Tools → Elements** để quan sát ba loại phần tử.

Trong Console:

```js
const table = document.getElementById("bang-tien-do");

console.log("Có thead?", Boolean(table.tHead));
console.log("Số hàng thead:", table.tHead?.rows.length ?? 0);
console.log("Số nhóm tbody:", table.tBodies.length);
console.log("Có tfoot?", Boolean(table.tFoot));
console.log("Số hàng tfoot:", table.tFoot?.rows.length ?? 0);

console.table([...table.tBodies].map((group, index) => ({
  nhom: index + 1,
  soHang: group.rows.length,
  oTieuDeDau: group.querySelector("th")?.textContent.trim() ?? ""
})));
```

Với ví dụ ở mục 4, kết quả kỳ vọng là:

- `table.tHead` tồn tại, có **1 hàng**.
- `table.tBodies.length === 2`.
- Mỗi tbody có **2 hàng**.
- `table.tFoot` tồn tại, có **1 hàng**.
- Nội dung tổng cuối là **18**, do mã HTML cung cấp.

Các thuộc tính `tHead`, `tBodies` và `tFoot` thuộc API DOM của bảng, hữu ích khi cần kiểm tra cấu trúc đã được trình duyệt tạo. Chúng không tự đánh giá bảng có dễ hiểu hay không; vẫn phải kiểm tra caption, header và dữ liệu.

### Phân biệt thứ tự nguồn, DOM và giao diện

1. **View Source:** xem chuỗi HTML ban đầu.
2. **Elements:** xem DOM sau khi trình duyệt phân tích và sau các thao tác JavaScript.
3. **Giao diện:** chịu ảnh hưởng của CSS, kích thước cửa sổ, font và cơ chế hiển thị bảng.

Không nên suy ra quan hệ nhóm hàng chỉ bằng màu nền hoặc vị trí nhìn thấy: CSS có thể đổi màu hoặc thậm chí thay đổi thứ tự hiển thị mà không thay đổi thứ tự logic của DOM. Hãy để **thứ tự DOM khớp thứ tự đọc mong muốn**.

## 9. Trình bày và khả năng tiếp cận khi CSS hoặc JavaScript không có

### 9.1. CSS dành cho hình thức, HTML dành cho ngữ nghĩa

```css
table {
  width: 100%;
  border-collapse: collapse;
}

caption {
  text-align: left;
  font-weight: 700;
  padding: 0.5rem 0;
}

th, td {
  border: 1px solid #888;
  padding: 0.5rem;
  text-align: left;
}

thead {
  background: #e4edf8;
}

tfoot {
  border-top: 2px solid #333;
  font-weight: 700;
}

tbody + tbody {
  border-top: 3px solid #aaa;
}
```

CSS làm rõ ranh giới giữa các tbody nhưng **không tạo ra quan hệ tiêu đề**. Khi stylesheet không tải, các phần tử thead/tbody/tfoot vẫn nằm trong DOM; caption, th và các ô dữ liệu vẫn có ý nghĩa và có thể đọc.

Không dùng `<th>` chỉ để làm chữ đậm, hoặc `<tfoot>` chỉ để tạo màu nền. Nếu một hàng không phải kết quả tổng hợp, việc cho nó màu đặc biệt chưa đủ lý do để đưa vào tfoot.

### 9.2. Màn hình hẹp và bảng nhiều cột

Không nên phá cấu trúc bảng chỉ để làm responsive. Một giải pháp thực dụng với bảng nhiều cột là đặt bảng vào vùng có thể cuộn ngang:

```html
<div class="bang-co-the-cuon"
     role="region"
     aria-label="Bảng tiến độ bài thực hành"
     tabindex="0">
  <table>
    <caption>Tiến độ bài thực hành</caption>
    <thead>
      <tr><th scope="col">Chủ đề</th><th scope="col">Số bài</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">HTML</th><td>6</td></tr>
      <tr><th scope="row">Biểu mẫu</th><td>5</td></tr>
    </tbody>
  </table>
</div>
```

```css
.bang-co-the-cuon {
  max-width: 100%;
  overflow-x: auto;
}

.bang-co-the-cuon:focus-visible {
  outline: 3px solid currentColor;
}

.bang-co-the-cuon table {
  min-width: 32rem;
}
```

Vùng `tabindex="0"` có thể giúp người dùng bàn phím focus để cuộn ngang trong các môi trường hỗ trợ, và `aria-label` giúp nhận diện vùng cuộn. Nhưng không cần tự thêm vùng focus cho mọi bảng nhỏ vốn không tràn màn hình: chỉ dùng khi có nhu cầu thực tế, tránh tạo quá nhiều điểm Tab. Cũng cần kiểm tra xem bảng có cuộn được bằng bàn phím, cảm ứng và thiết bị hỗ trợ đang sử dụng hay không.

### 9.3. Khi dữ liệu cập nhật động

Nếu server trả HTML có bảng đầy đủ, người dùng vẫn đọc được bảng khi JavaScript không chạy. Nếu ứng dụng tải dữ liệu bằng JavaScript, hãy bảo đảm chức năng cần thiết có đường dự phòng, trạng thái chờ/lỗi rõ ràng và kết quả tổng được cập nhật đồng bộ.

Ví dụ thêm một hàng vào tbody bằng DOM API:

```js
const table = document.querySelector("#bang-dong");
const body = table.tBodies[0];

if (body) {
  const row = body.insertRow();

  const header = document.createElement("th");
  header.scope = "row";
  header.textContent = "Liên kết HTML";
  row.append(header);

  const cell = row.insertCell();
  cell.textContent = "7";
}
```

Đoạn mã giả định bảng `#bang-dong` đã có tbody và có **hai cột** tương ứng “Chủ đề”, “Số bài”. Các giá trị được đưa vào bằng `textContent` để biểu diễn dưới dạng văn bản, không diễn giải thành HTML. Nếu bảng có tfoot tính tổng, ứng dụng phải **tính lại giá trị đó** sau khi thêm hàng; API `insertRow()` không tự tính toán.

## 10. Những lỗi thường gặp

| Lỗi | Vì sao gây vấn đề? | Cách sửa |
|---|---|---|
| Dùng bảng để chia cột bố cục toàn trang | Mối quan hệ hàng/cột không đại diện dữ liệu. | Dùng HTML ngữ nghĩa và CSS Grid/Flexbox cho bố cục. |
| Quên caption ở bảng cần được phân biệt với bảng khác | Người đọc khó biết bảng nói về gì. | Thêm `<caption>` rõ nghĩa hoặc tên truy cập phù hợp khi có lý do. |
| Đặt `<thead>` giữa hai nhóm tbody | Sai cấu trúc bảng và có thể bị trình duyệt sửa DOM. | Đặt một thead trước tất cả các nhóm dữ liệu. |
| Tạo nhiều `<thead>` để làm tiêu đề cho từng nhóm | Không phù hợp với mô hình một thead mỗi bảng. | Dùng nhiều tbody và ô tiêu đề nhóm bên trong. |
| Đặt `<tfoot>` trước tbody theo ví dụ HTML cũ | Không đúng thứ tự nội dung của HTML hiện hành. | Đặt tfoot sau các tbody hoặc hàng dữ liệu. |
| Tạo nhiều `<tfoot>` để đặt các tổng trung gian | Không phù hợp với mô hình tối đa một tfoot. | Đưa tổng trung gian vào nhóm dữ liệu thích hợp; giữ một footer tổng kết. |
| Đặt `<td>` cho tên cột/hàng vì muốn tự tạo kiểu | Bỏ lỡ ngữ nghĩa ô tiêu đề. | Dùng `<th>` và `scope` phù hợp. |
| Chia nhiều tbody nhưng không có nhãn nhóm dễ hiểu | Người dùng không nhận biết được ý nghĩa từng nhóm. | Thêm ô tiêu đề nhóm, ví dụ `scope="rowgroup"`. |
| Dùng `rowspan` vượt quá số hàng trong nhóm | Dễ gây lỗi mô hình bảng hoặc bố cục bất ngờ. | Chỉ cho ô trải qua các hàng có ý nghĩa trong cùng nhóm; kiểm tra HTML. |
| Viết CSS `table > tr` nhưng không thấy tác dụng | Trình duyệt có thể tự tạo tbody trong DOM. | Viết tbody tường minh và chọn `tbody > tr`. |
| Đặt ô tổng trong tfoot rồi nghĩ trình duyệt tự tính | Tfoot chỉ có ngữ nghĩa, không phải bảng tính. | Tính tổng ở server hoặc logic ứng dụng, cập nhật khi dữ liệu đổi. |
| Dùng CSS sắp xếp lại thứ tự đọc | Giao diện có thể khác thứ tự DOM/công nghệ hỗ trợ. | Giữ thứ tự HTML hợp lý trước, dùng CSS chỉ để trình bày. |

## 11. Bài tập thực hành

### Bài 1 — Tạo bảng có đủ ba nhóm

Một báo cáo tiến độ học có ba học viên và số bài hoàn thành:

| Học viên | Số bài |
|---|---:|
| An | 4 |
| Bình | 6 |
| Chi | 5 |

Hãy tạo bảng có:

1. `<caption>` là “Tiến độ học tập tuần này”.
2. `<thead>` chứa hai tiêu đề cột “Học viên” và “Số bài”.
3. `<tbody>` chứa ba hàng dữ liệu, tên học viên là ô tiêu đề hàng.
4. `<tfoot>` có hàng “Tổng cộng” và tổng chính xác.

### Bài 2 — Chia hai nhóm tbody

Một bảng danh sách nội dung có cùng hai cột **Chủ đề** và **Số tiết**:

- Nhóm **Nền tảng**: HTML (3 tiết), CSS (2 tiết).
- Nhóm **Thực hành**: Biểu mẫu (4 tiết), Bảng dữ liệu (3 tiết).

Hãy tạo **hai `<tbody>` liền nhau**, mỗi nhóm có một ô tiêu đề nhóm phù hợp, và một tfoot tổng hợp tổng số tiết. Giải thích vì sao không cần thêm thead thứ hai.

### Bài 3 — Sửa cấu trúc chưa đúng

Đoạn mã dưới có gì cần sửa?

```html
<table>
  <tbody>
    <tr><td>Chủ đề</td><td>Số tiết</td></tr>
    <tr><td>HTML</td><td>3</td></tr>
  </tbody>
  <thead>
    <tr><td>Chủ đề</td><td>Số tiết</td></tr>
  </thead>
  <tfoot>
    <tr><td>Tổng</td><td>3</td></tr>
  </tfoot>
</table>
```

Yêu cầu: bỏ hàng tiêu đề lặp, chuyển thead lên đúng vị trí, thay những ô cần là tiêu đề bằng th và đặt caption. Giữ tổng 3 ở tfoot.

### Bài 4 — Quan sát DOM khi thiếu tbody

Tạo trang HTML chứa:

```html
<table id="kiem-tra">
  <tr><th>Bài</th><th>Số lượng</th></tr>
  <tr><td>HTML</td><td>5</td></tr>
</table>
```

Trong DevTools, thực hiện:

1. So sánh **View Source** với cấu trúc trong **Elements**.
2. Kiểm tra `document.querySelector("#kiem-tra").tBodies.length`.
3. Thử `document.querySelectorAll("#kiem-tra > tr").length` và `document.querySelectorAll("#kiem-tra tbody tr").length`.
4. Giải thích tại sao DOM xuất hiện tbody nhưng không tự có thead.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Tổng là **4 + 6 + 5 = 15**. Một cách viết:

```html
<table>
  <caption>Tiến độ học tập tuần này</caption>
  <thead>
    <tr>
      <th scope="col">Học viên</th>
      <th scope="col">Số bài</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">An</th><td>4</td></tr>
    <tr><th scope="row">Bình</th><td>6</td></tr>
    <tr><th scope="row">Chi</th><td>5</td></tr>
  </tbody>
  <tfoot>
    <tr><th scope="row">Tổng cộng</th><td>15</td></tr>
  </tfoot>
</table>
```

**Bài 2:** Tổng là **3 + 2 + 4 + 3 = 12 tiết**. Có một thead chung vì cả hai nhóm dùng chung cột “Chủ đề” và “Số tiết”. Hai tbody có thể được đặt tên bằng hàng `<th colspan="2" scope="rowgroup">Nền tảng</th>` và tương tự cho “Thực hành”, hoặc bằng ô `<th scope="rowgroup" rowspan="2">` nếu thiết kế thêm cột nhóm và nhóm có hai hàng. Cần giữ số cột logic nhất quán.

**Bài 3:** Có thể sửa thành:

```html
<table>
  <caption>Số tiết theo chủ đề</caption>
  <thead>
    <tr><th scope="col">Chủ đề</th><th scope="col">Số tiết</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>3</td></tr>
  </tbody>
  <tfoot>
    <tr><th scope="row">Tổng</th><td>3</td></tr>
  </tfoot>
</table>
```

**Bài 4:** Khi trình duyệt phân tích HTML, DOM thường có **một tbody**, **hai tr trong tbody** và **không có tr con trực tiếp của table**. Trình duyệt không đoán hàng đầu là thead chỉ vì có th. Nếu muốn nhóm tiêu đề riêng, hãy khai báo rõ `<thead>`.

</details>

## 12. Ghi nhớ và tài liệu tham khảo

- `<thead>`, `<tbody>` và `<tfoot>` tạo **các nhóm hàng có ngữ nghĩa** trong một bảng dữ liệu.
- Bảng thường có **tối đa một thead**, **một hoặc nhiều tbody liền nhau** và **tối đa một tfoot** ở cuối. Một số bảng ngắn có thể không cần thead hoặc tfoot.
- Dùng `<caption>` để đặt tên bảng; dùng `<th>` với `scope="col"`, `scope="row"` và khi phù hợp `scope="rowgroup"` để biểu thị quan hệ tiêu đề.
- Khi viết `<tr>` trực tiếp trong `<table>` bằng cú pháp HTML, trình duyệt có thể tự sinh tbody trong DOM. Muốn thead/tfoot đúng nghĩa, phải khai báo rõ.
- Các nhóm hàng **không tự tính tổng, sắp xếp hoặc lọc dữ liệu**. Hãy cung cấp nội dung bảng hữu ích ngay từ HTML khi có thể, kiểm tra trên màn hình hẹp và với công nghệ hỗ trợ.

Tài liệu tham khảo:

- [HTML Standard — Tabular data](https://html.spec.whatwg.org/multipage/tables.html)
- [MDN — `<thead>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/thead)
- [MDN — `<tbody>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/tbody)
- [MDN — `<tfoot>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/tfoot)
- [W3C WAI — Tables Tutorial](https://www.w3.org/WAI/tutorials/tables/)
