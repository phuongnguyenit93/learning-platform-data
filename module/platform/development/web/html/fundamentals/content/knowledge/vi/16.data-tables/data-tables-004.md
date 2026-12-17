# `<tr>`, `<th>`, `<td>` và phân biệt ô tiêu đề với ô dữ liệu

Một bảng lịch học có các cột “Bài học”, “Thời lượng” và “Hình thức”. Người đọc có thể nhìn hàng đầu tiên để biết con số 45 nghĩa là **45 phút**, không phải 45 học viên. Nhưng nếu bảng chỉ được tạo bằng các ô `<td>` rồi dùng CSS in đậm hàng đầu, trình duyệt và công nghệ hỗ trợ không nhận được thông tin đầy đủ rằng những ô đó là **tiêu đề cột**.

HTML có ba phần tử cốt lõi để mô tả cấu trúc của một bảng dữ liệu:

- **`<tr>`** (*table row*): một hàng.
- **`<th>`** (*table header cell*): một ô **tiêu đề** mô tả hàng, cột hoặc nhóm ô liên quan.
- **`<td>`** (*table data cell*): một ô **dữ liệu** chứa giá trị của bảng.

Trong module **WEB_HTML**, việc dùng đúng ba phần tử này giúp tạo trang có ngữ nghĩa rõ ràng và dễ tiếp cận. Trình duyệt phân tích tài liệu thành DOM, công nghệ hỗ trợ có thể liên hệ ô dữ liệu với ô tiêu đề phù hợp, và người đọc vẫn sử dụng được thông tin khi CSS hoặc JavaScript chưa tải.

Sau bài học, bạn có thể:

1. Nhận biết vai trò của `<tr>`, `<th>`, `<td>` trong `<table>`.
2. Tự quyết định ô nào là tiêu đề, ô nào là dữ liệu **dựa trên ý nghĩa**, không dựa trên vị trí hay kiểu chữ.
3. Dùng `scope="col"` và `scope="row"` để chỉ rõ quan hệ tiêu đề.
4. Kết hợp `<caption>`, `<thead>`, `<tbody>`, `<tfoot>` đúng mục đích.
5. Hiểu giới hạn của `colspan`, `rowspan` và cách mô tả bảng phức tạp.
6. Kiểm tra cấu trúc bằng DOM, bàn phím và các tình huống tải lỗi.

## 1. Bảng dữ liệu là gì?

Bảng dữ liệu thể hiện những giá trị có **quan hệ theo hàng và cột**. Một hàng thường đại diện cho một bản ghi; mỗi cột thể hiện cùng loại thông tin qua các bản ghi.

Ví dụ, dữ liệu giả định về ba bài thực hành:

| Bài học | Thời lượng (phút) | Hình thức |
| --- | ---: | --- |
| Cấu trúc HTML | 45 | Thực hành |
| Liên kết | 30 | Thực hành |
| Bảng dữ liệu | 60 | Thảo luận |

Người đọc hiểu “60” là **thời lượng tính bằng phút** vì ô tiêu đề cột cho biết đơn vị và ý nghĩa. Tương tự, “Bảng dữ liệu” là tên một bài học vì nó nằm dưới tiêu đề “Bài học”.

Đây là dữ liệu bảng thực sự, phù hợp với `<table>`. Ngược lại, ba thẻ giới thiệu khóa học xếp cạnh nhau chỉ để tạo bố cục nhiều cột không nhất thiết là một bảng. Với bố cục trang, nên dùng CSS Grid hoặc Flexbox, không dùng `<table>` như công cụ căn chỉnh chung.

## 2. Cấu trúc tối thiểu của `<table>`

Để viết lại ví dụ trên thành HTML:

```html
<table>
  <tr>
    <th>Bài học</th>
    <th>Thời lượng (phút)</th>
    <th>Hình thức</th>
  </tr>
  <tr>
    <td>Cấu trúc HTML</td>
    <td>45</td>
    <td>Thực hành</td>
  </tr>
  <tr>
    <td>Liên kết</td>
    <td>30</td>
    <td>Thực hành</td>
  </tr>
  <tr>
    <td>Bảng dữ liệu</td>
    <td>60</td>
    <td>Thảo luận</td>
  </tr>
</table>
```

Cấu trúc đọc từ ngoài vào trong:

```text
table
├── tr (hàng tiêu đề)
│   ├── th: Bài học
│   ├── th: Thời lượng (phút)
│   └── th: Hình thức
├── tr (hàng dữ liệu 1)
│   ├── td: Cấu trúc HTML
│   ├── td: 45
│   └── td: Thực hành
├── tr (hàng dữ liệu 2)
│   ├── td: Liên kết
│   ├── td: 30
│   └── td: Thực hành
└── tr (hàng dữ liệu 3)
    ├── td: Bảng dữ liệu
    ├── td: 60
    └── td: Thảo luận
```

**`<tr>` tạo ra hàng, không tự phân loại hàng đó là tiêu đề hay dữ liệu.** Chính những ô nằm trong hàng — `<th>` hoặc `<td>` — cho biết vai trò của từng vị trí.

Trong thực tế, nên bổ sung `<caption>` và `scope` cho bảng dữ liệu; các phần tiếp theo sẽ hoàn thiện ví dụ này.

## 3. `<tr>`: hàng của bảng

`<tr>` nhóm những ô cùng nằm trên một hàng trong cấu trúc bảng. Các ô là `<th>` hoặc `<td>`; `<tr>` không phải nơi để đặt một đoạn văn trực tiếp.

Đúng:

```html
<table>
  <tr>
    <th scope="col">Tên</th>
    <th scope="col">Điểm</th>
  </tr>
  <tr>
    <td>Lan</td>
    <td>9</td>
  </tr>
</table>
```

Sai cấu trúc mong muốn:

```html
<table>
  <tr>
    <p>Lan đạt 9 điểm.</p>
  </tr>
</table>
```

Trong ví dụ sai, `<p>` không phải ô của hàng. Trình phân tích HTML có quy tắc sửa cấu trúc bảng không hợp lệ, vì vậy kết quả DOM có thể khác điều người viết dự đoán. Nếu cần đoạn văn trong một ô, hãy đặt nó bên trong `<td>` hoặc `<th>` phù hợp:

```html
<tr>
  <td>
    <p>Lan đạt 9 điểm.</p>
  </td>
</tr>
```

Một `<tr>` có thể chứa **cả `<th>` lẫn `<td>`**. Đặc biệt, hàng dữ liệu thường có `<th>` ở đầu để mô tả bản ghi, rồi các `<td>` chứa giá trị.

## 4. `<th>`: ô tiêu đề xác định ý nghĩa dữ liệu

`<th>` là ô làm **tiêu đề cho một cột, một hàng hoặc một nhóm ô**. Nó không chỉ đơn giản là ô được in đậm.

Ví dụ bảng điểm có tiêu đề cột:

```html
<table>
  <caption>Kết quả bài kiểm tra HTML</caption>
  <tr>
    <th scope="col">Học viên</th>
    <th scope="col">Điểm</th>
    <th scope="col">Trạng thái</th>
  </tr>
  <tr>
    <td>Lan</td>
    <td>9</td>
    <td>Đạt</td>
  </tr>
  <tr>
    <td>Minh</td>
    <td>7</td>
    <td>Đạt</td>
  </tr>
</table>
```

Các ô `Học viên`, `Điểm` và `Trạng thái` mô tả loại dữ liệu tương ứng, nên dùng `<th>`.

Trình duyệt mặc định thường hiển thị `<th>` bằng chữ đậm và căn giữa, nhưng **đó chỉ là kiểu trình bày mặc định**, không phải định nghĩa của phần tử. Dù đổi CSS thành chữ thường và căn trái, chúng vẫn là ô tiêu đề trong HTML.

Ngược lại:

```html
<!-- Nhìn giống tiêu đề, nhưng đây vẫn là ô dữ liệu -->
<td class="chu-dam">Điểm</td>
```

Nếu ô này thực sự là tên cột, CSS `font-weight: bold` không biến `<td>` thành `<th>`. Hãy dùng đúng phần tử ngữ nghĩa:

```html
<th scope="col">Điểm</th>
```

### Tiêu đề không bắt buộc nằm ở hàng đầu

Một bảng có thể dùng **tiêu đề hàng** ở cột đầu tiên:

```html
<table>
  <caption>Thời lượng các bài thực hành</caption>
  <tr>
    <th scope="col">Bài</th>
    <th scope="col">Thời lượng (phút)</th>
  </tr>
  <tr>
    <th scope="row">Cấu trúc HTML</th>
    <td>45</td>
  </tr>
  <tr>
    <th scope="row">Liên kết</th>
    <td>30</td>
  </tr>
</table>
```

Ở hàng thứ hai, `Cấu trúc HTML` là tiêu đề mô tả hàng; `45` là giá trị dữ liệu. Vì thế, **không phải cứ nằm trong `<tbody>` hoặc phía dưới hàng đầu là phải dùng `<td>`**.

## 5. `<td>`: ô chứa dữ liệu

`<td>` chứa một giá trị hoặc một phần nội dung của bản ghi. Nó có thể chứa:

- Văn bản hoặc số liệu.
- Liên kết dẫn đến chi tiết của bản ghi.
- Ký hiệu trạng thái được giải thích bằng chữ.
- Một hình ảnh có `alt` phù hợp.
- Nhiều đoạn văn hoặc danh sách nếu yêu cầu dữ liệu thực sự cần như vậy.

Ví dụ:

```html
<table>
  <caption>Tài liệu thực hành</caption>
  <tr>
    <th scope="col">Bài học</th>
    <th scope="col">Tài liệu</th>
  </tr>
  <tr>
    <th scope="row">Liên kết trong HTML</th>
    <td>
      <a href="/html/lien-ket/">
        Đọc hướng dẫn về liên kết
      </a>
    </td>
  </tr>
</table>
```

Tên liên kết rõ ràng hơn “Xem thêm”; dù người dùng điều hướng lần lượt qua các liên kết, họ vẫn hiểu đích của từng ô.

Một ô chứa số `0`, dấu gạch ngang hoặc văn bản “Chưa có dữ liệu” vẫn có thể là **ô dữ liệu**. Đừng dùng `<th>` chỉ vì giá trị cần nổi bật hoặc vì ô nằm ở vị trí đầu hàng.

### Phân biệt dữ liệu thiếu với số 0

Giả sử cột “Lượt truy cập”:

- `0` nghĩa là **đã đo và không có lượt truy cập**.
- “Chưa có dữ liệu” nghĩa là **chưa có số đo**.
- Ô trống có thể không rõ ý nghĩa nếu không được giải thích.

```html
<tr>
  <th scope="row">Bài A</th>
  <td>0</td>
</tr>
<tr>
  <th scope="row">Bài B</th>
  <td>Chưa có dữ liệu</td>
</tr>
```

Viết rõ dữ liệu còn thiếu sẽ giúp người đọc và công nghệ hỗ trợ không phải suy đoán từ khoảng trắng.

## 6. Phân biệt tiêu đề cột và tiêu đề hàng bằng `scope`

Thuộc tính `scope` trên `<th>` giúp xác định **những ô nào được ô tiêu đề mô tả**. Với bảng đơn giản, hai giá trị quan trọng nhất là:

| Thuộc tính | Vai trò | Ví dụ |
| --- | --- | --- |
| `scope="col"` | Tiêu đề cho các ô thuộc **cột**. | “Thời lượng (phút)” ở hàng đầu. |
| `scope="row"` | Tiêu đề cho các ô thuộc **hàng**. | “Bài Cấu trúc HTML” ở đầu hàng dữ liệu. |

Ví dụ có cả hai chiều tiêu đề:

```html
<table>
  <caption>Tiến độ hoàn thành bài học</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Bài đã giao</th>
      <th scope="col">Bài đã hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>8</td>
      <td>7</td>
    </tr>
    <tr>
      <th scope="row">Liên kết và URL</th>
      <td>6</td>
      <td>6</td>
    </tr>
  </tbody>
</table>
```

Đối với ô dữ liệu `7`, các tiêu đề liên quan là:

- **Cấu trúc HTML** — bản ghi/hàng nào?
- **Bài đã hoàn thành** — giá trị thuộc cột nào?

Công nghệ hỗ trợ có thể dùng những liên kết ngữ nghĩa này để cung cấp ngữ cảnh khi người dùng di chuyển giữa các ô. Cách thông báo thực tế còn tùy trình duyệt và trình đọc màn hình.

### `scope` không phải thuộc tính dùng cho `<td>`

Sai ý định:

```html
<td scope="col">Thời lượng</td>
```

Một ô dữ liệu không trở thành tiêu đề chỉ nhờ thêm `scope`. Muốn xác định tiêu đề, đổi phần tử thành:

```html
<th scope="col">Thời lượng</th>
```

HTML có thể suy luận quan hệ tiêu đề trong nhiều bảng rất đơn giản, nhưng khai báo `scope` rõ ràng giúp mã dễ đọc và giảm mơ hồ, nhất là khi bảng có cả tiêu đề hàng và cột.

## 7. Tiêu đề của cả bảng khác tiêu đề của một ô

`<caption>` và `<th>` đều liên quan đến tiêu đề, nhưng không thay thế nhau:

| Phần tử | Mô tả cái gì? | Ví dụ |
| --- | --- | --- |
| `<caption>` | **Toàn bộ bảng**: chủ đề, nội dung hoặc tiêu chí tổng quát. | “Thời lượng ba bài thực hành”. |
| `<th scope="col">` | **Cột** cụ thể. | “Thời lượng (phút)”. |
| `<th scope="row">` | **Hàng** cụ thể. | “Liên kết và URL”. |

```html
<table>
  <caption>Thời lượng ba bài thực hành (đơn vị: phút)</caption>
  <tr>
    <th scope="col">Bài học</th>
    <th scope="col">Thời lượng</th>
  </tr>
  <tr>
    <th scope="row">Cấu trúc HTML</th>
    <td>45</td>
  </tr>
  <tr>
    <th scope="row">Liên kết và URL</th>
    <td>30</td>
  </tr>
  <tr>
    <th scope="row">Bảng dữ liệu</th>
    <td>60</td>
  </tr>
</table>
```

`<caption>` thường là phần tử đầu tiên **bên trong `<table>`**. Viết caption ngắn nhưng đủ phân biệt bảng với những bảng khác trên cùng trang.

Heading bên ngoài bảng vẫn có thể cần để tổ chức bài viết thành các phần; caption mô tả **đối tượng bảng cụ thể**, không thay thế toàn bộ cấu trúc heading của trang.

## 8. Nhóm hàng với `<thead>`, `<tbody>` và `<tfoot>`

Ba phần tử này nhóm các hàng theo vai trò:

- `<thead>`: nhóm hàng tiêu đề của bảng.
- `<tbody>`: nhóm hàng thể hiện phần dữ liệu chính.
- `<tfoot>`: nhóm hàng tổng kết hoặc phần chân bảng, chẳng hạn tổng số.

Ví dụ:

```html
<table>
  <caption>Số bài đã hoàn thành trong một buổi học</caption>
  <thead>
    <tr>
      <th scope="col">Nhóm</th>
      <th scope="col">Số bài</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Nhóm A</th>
      <td>4</td>
    </tr>
    <tr>
      <th scope="row">Nhóm B</th>
      <td>3</td>
    </tr>
  </tbody>
  <tfoot>
    <tr>
      <th scope="row">Tổng</th>
      <td>7</td>
    </tr>
  </tfoot>
</table>
```

Lưu ý:

1. `<thead>`, `<tbody>` và `<tfoot>` nhóm **hàng**; chính `<th>` mới tạo ô tiêu đề.
2. `<tbody>` **vẫn có thể chứa `<th scope="row">`**; không phải toàn bộ ô trong tbody đều là dữ liệu.
3. `<tfoot>` có thể dùng `<th>` cho nhãn “Tổng” vì nó mô tả hàng tổng kết.
4. Không cần một `<tfoot>` nếu bảng không có phần tổng kết phù hợp.
5. Trình phân tích HTML có thể **tự tạo `<tbody>` trong DOM** khi bạn viết các hàng `<tr>` trực tiếp dưới `<table>`. Vì vậy, tab Elements đôi khi có `tbody` dù “View Page Source” không có thẻ này.

### Trang HTML hoàn chỉnh với bảng dễ tiếp cận

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tiến độ học HTML | Học Web</title>
</head>
<body>
  <main>
    <h1>Tiến độ lớp học</h1>
    <p>Bảng minh họa dữ liệu của hai nhóm học viên.</p>

    <table>
      <caption>Tiến độ bài thực hành, tính theo số bài</caption>
      <thead>
        <tr>
          <th scope="col">Nhóm</th>
          <th scope="col">Đã giao</th>
          <th scope="col">Hoàn thành</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">Nhóm A</th>
          <td>5</td>
          <td>4</td>
        </tr>
        <tr>
          <th scope="row">Nhóm B</th>
          <td>5</td>
          <td>3</td>
        </tr>
      </tbody>
    </table>
  </main>
</body>
</html>
```

Tài liệu này chứa các tiêu đề và giá trị ngay trong HTML nên vẫn đọc được khi JavaScript chưa chạy. Kiểu đường viền và khoảng cách có thể bổ sung sau bằng CSS.

## 9. Có phải ô đầu tiên của mọi hàng đều là `<th>`?

**Không.** Vai trò của một ô phụ thuộc vào dữ liệu và cách người đọc dùng bảng.

Tình huống A — ô đầu tiên là **tên bản ghi**, dùng để nhận diện cả hàng:

```html
<tr>
  <th scope="row">Nhóm A</th>
  <td>5</td>
  <td>4</td>
</tr>
```

`Nhóm A` phù hợp với `<th>` vì nó đặt tên hàng chứa các giá trị phía sau.

Tình huống B — ô đầu tiên là một **giá trị dữ liệu**, không đóng vai trò nhãn cho hàng:

```html
<table>
  <caption>Ba lượt truy cập gần nhất</caption>
  <thead>
    <tr>
      <th scope="col">Thời điểm</th>
      <th scope="col">Trang</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><time datetime="09:00">09:00</time></td>
      <td>/html/gioi-thieu/</td>
    </tr>
    <tr>
      <td><time datetime="09:05">09:05</time></td>
      <td>/html/lien-ket/</td>
    </tr>
    <tr>
      <td><time datetime="09:10">09:10</time></td>
      <td>/html/bang/</td>
    </tr>
  </tbody>
</table>
```

Trong thiết kế này, cột “Thời điểm” được coi là **dữ liệu** của từng sự kiện; không phải một bộ nhãn được tác giả dùng làm tiêu đề cho hàng. Cả hai ô của mỗi bản ghi dùng `<td>` là lựa chọn có thể hợp lý.

Hãy hỏi: **Nếu người dùng đang đọc một ô khác trong hàng này, giá trị ở ô đầu có phải thông tin nhận dạng/tiêu đề hữu ích cho ô đó không?** Nếu có, `<th scope="row">` có thể phù hợp. Không có quy tắc “mọi ô đầu hàng đều phải là `<th>`”.

## 10. Khi ô tiêu đề kéo dài qua nhiều hàng hoặc cột

Bảng phức tạp đôi khi có tiêu đề nhóm, ví dụ một học kỳ gồm hai chỉ số “Đã giao” và “Hoàn thành”. Khi đó, có thể cần `colspan` hoặc `rowspan`:

- `colspan`: số **cột** mà một ô chiếm.
- `rowspan`: số **hàng** mà một ô chiếm.

Ví dụ tiêu đề nhóm:

```html
<table>
  <caption>Kết quả của hai nhóm trong hai kỳ học</caption>
  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>
  <thead>
    <tr>
      <th rowspan="2" scope="col">Nhóm</th>
      <th colspan="2" scope="colgroup">Kỳ 1</th>
      <th colspan="2" scope="colgroup">Kỳ 2</th>
    </tr>
    <tr>
      <th scope="col">Đã giao</th>
      <th scope="col">Hoàn thành</th>
      <th scope="col">Đã giao</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Nhóm A</th>
      <td>5</td>
      <td>4</td>
      <td>6</td>
      <td>5</td>
    </tr>
    <tr>
      <th scope="row">Nhóm B</th>
      <td>5</td>
      <td>3</td>
      <td>6</td>
      <td>6</td>
    </tr>
  </tbody>
</table>
```

Ở đây, hai ô `Kỳ 1` và `Kỳ 2` mô tả **nhóm hai cột**. Ba phần tử `colgroup` định nghĩa lần lượt nhóm cột tên nhóm, hai cột kỳ 1 và hai cột kỳ 2; chúng giúp quan hệ `scope="colgroup"` có cấu trúc nhóm cột rõ ràng. `scope="rowgroup"` có thể dùng cho tiêu đề nhóm hàng ở bảng có cấu trúc nhóm hàng tương ứng.

Ví dụ này đòi hỏi người đọc kết hợp nhiều tầng nhãn: “Nhóm B” + “Kỳ 2” + “Hoàn thành” → 6. Với bảng chỉ có một tầng tiêu đề, `scope="col"` và `scope="row"` thường dễ duy trì hơn.

**Chú ý:** `rowspan` và `colspan` thay đổi lưới ô logic. Một hàng có ít thẻ `<td>` vẫn có thể chiếm nhiều cột nhờ ô kéo dài; đừng đếm số thẻ đơn thuần để kết luận bảng có cùng số cột ở mỗi hàng.

### Trường hợp quan hệ tiêu đề phức tạp hơn

Khi bảng có nhiều tầng tiêu đề, ô ghép bất thường hoặc quan hệ không thể diễn đạt rõ bằng `scope` đơn giản, có thể dùng **`id` trên `<th>` và `headers` trên `<td>`** để chỉ định các ô tiêu đề liên quan:

```html
<table>
  <caption>Kết quả bài học, ví dụ quan hệ tiêu đề tường minh</caption>
  <thead>
    <tr>
      <th id="cot-nhom" scope="col">Nhóm</th>
      <th id="cot-hoan-thanh" scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th id="hang-a" scope="row">Nhóm A</th>
      <td headers="hang-a cot-hoan-thanh">4</td>
    </tr>
  </tbody>
</table>
```

`headers="hang-a cot-hoan-thanh"` tham chiếu danh sách ID của các ô `<th>` mô tả ô `4`. Trong bảng đơn giản này, `scope` đã đủ; cách viết `headers` chỉ minh họa cơ chế dùng khi quan hệ khó suy ra. Nếu sử dụng `headers`, ID phải hợp lệ, duy nhất trong tài liệu và chỉ đến các ô tiêu đề thích hợp.

Đừng gắn `headers` thủ công lên hàng trăm ô một cách máy móc nếu một cấu trúc đơn giản hơn có thể biểu diễn cùng dữ liệu chính xác.

## 11. HTML ngữ nghĩa khác bảng được dựng chỉ bằng CSS

Dùng CSS Grid có thể tạo hình ảnh giống bảng, nhưng một dãy `<div>` không tự có ngữ nghĩa bảng dữ liệu:

```html
<!-- Chỉ là bố cục, chưa có cấu trúc bảng HTML -->
<div class="hang">
  <div class="tieu-de">Bài học</div>
  <div class="tieu-de">Điểm</div>
</div>
<div class="hang">
  <div>HTML cơ bản</div>
  <div>9</div>
</div>
```

Đối với **dữ liệu theo hàng/cột**, nên sử dụng `<table>` và các phần tử ô chuyên dụng để trình duyệt, công nghệ hỗ trợ và người đọc hiểu quan hệ.

Ngược lại, **đừng dùng `<table>` chỉ vì muốn bố cục hai cột** cho một form hoặc phần giới thiệu. Hai vùng nội dung độc lập đặt cạnh nhau không tự trở thành quan hệ dữ liệu.

CSS có thể tạo kiểu cho bảng HTML thật mà không làm mất ngữ nghĩa:

```html
<table class="bang-tien-do">
  <caption>Tiến độ một bài thực hành</caption>
  <thead>
    <tr>
      <th scope="col">Nhóm</th>
      <th scope="col">Đã giao</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Nhóm A</th>
      <td>5</td>
      <td>4</td>
    </tr>
  </tbody>
</table>
```

```css
.bang-tien-do {
  border-collapse: collapse;
  width: 100%;
}

.bang-tien-do th,
.bang-tien-do td {
  border: 1px solid #888;
  padding: 0.6rem;
  text-align: left;
}

.bang-tien-do thead th {
  background-color: #f1f1f1;
}
```

Đường viền, căn lề và màu nền chỉ giúp đọc bảng dễ hơn; việc xác định ô nào là `<th>` hay `<td>` phải được quyết định trong HTML dựa trên ý nghĩa dữ liệu.

## 12. Khả năng tiếp cận của bảng dữ liệu

Một bảng dễ tiếp cận không nhất thiết phải có thật nhiều thuộc tính ARIA. **HTML gốc đúng ngữ nghĩa** đã cung cấp nhiều thông tin hữu ích.

Checklist cơ bản:

1. Dùng `<table>` cho dữ liệu có quan hệ hàng/cột, không dùng để dàn trang.
2. Dùng `<th>` cho ô tiêu đề, `<td>` cho ô dữ liệu; cân nhắc `scope="col"` và `scope="row"`.
3. Dùng `<caption>` ngắn gọn để mô tả toàn bảng.
4. Đưa tên cột và **đơn vị** vào tiêu đề phù hợp, ví dụ “Thời lượng (phút)”.
5. Giữ thứ tự cột/hàng trong DOM khớp với cách người dùng cần đọc và so sánh.
6. Không sử dụng duy nhất màu sắc để biểu thị “Đạt” hoặc “Không đạt”; cần có chữ hoặc thông tin tương đương.
7. Hạn chế lồng bảng trong bảng hoặc ghép nhiều ô khi dữ liệu không thật sự cần.
8. Kiểm tra bằng bàn phím và ít nhất một tổ hợp trình duyệt–trình đọc màn hình phù hợp với sản phẩm.

Ví dụ trạng thái được thể hiện bằng chữ:

```html
<tr>
  <th scope="row">Bài về liên kết</th>
  <td>Đạt</td>
</tr>
<tr>
  <th scope="row">Bài về biểu mẫu</th>
  <td>Chưa đạt</td>
</tr>
```

Nếu chỉ dùng hai màu xanh/đỏ mà không có chữ, người dùng bị hạn chế nhận biết màu, dùng thiết bị trắng đen hoặc trình đọc màn hình có thể không hiểu trạng thái.

### Không lạm dụng ARIA

Không cần thêm `role="table"`, `role="row"`, `role="cell"` vào một bảng HTML chuẩn đã có `<table>`/`<tr>`/`<td>`; vai trò ngữ nghĩa đã có sẵn.

Đối với bảng tương tác lớn có hành vi bàn phím riêng (ví dụ lưới dữ liệu có khả năng chỉnh sửa từng ô), có thể cần thiết kế `grid` và quy tắc ARIA đặc thù. Đó là bài toán **tương tác** khác với bảng dữ liệu HTML thông thường.

## 13. Bảng rộng và màn hình nhỏ

Trên điện thoại, bảng nhiều cột có thể tràn khỏi viewport. Không nên phá cấu trúc bảng chỉ để ép mọi dữ liệu nằm vừa một dòng, vì điều này có thể làm tiêu đề và giá trị mất liên hệ.

Một cách phổ biến là cho phép vùng chứa **cuộn ngang**:

```html
<h2 id="tieu-de-bang">Tiến độ các nhóm</h2>
<p id="huong-dan-cuon">Bảng có thể cuộn ngang trên màn hình hẹp.</p>

<div class="vung-bang"
     role="region"
     aria-labelledby="tieu-de-bang"
     aria-describedby="huong-dan-cuon"
     tabindex="0">
  <table>
    <caption>Tiến độ các nhóm (đơn vị: số bài)</caption>
    <thead>
      <tr>
        <th scope="col">Nhóm</th>
        <th scope="col">Đã giao</th>
        <th scope="col">Hoàn thành</th>
        <th scope="col">Cần làm thêm</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Nhóm A</th>
        <td>8</td>
        <td>7</td>
        <td>1</td>
      </tr>
      <tr>
        <th scope="row">Nhóm B</th>
        <td>8</td>
        <td>6</td>
        <td>2</td>
      </tr>
    </tbody>
  </table>
</div>
```

```css
.vung-bang {
  max-width: 100%;
  overflow-x: auto;
}

.vung-bang table {
  min-width: 36rem;
  border-collapse: collapse;
}
```

Khi vùng cuộn không thể thao tác bằng bàn phím trong một số môi trường, `tabindex="0"` giúp người dùng đưa focus vào vùng chứa để thao tác cuộn. Kết hợp `role="region"` và tên dễ hiểu tránh tạo một vùng focus không có thông tin. Không cần thêm vùng landmark/focus cho **mọi** bảng nhỏ; dùng khi có nhu cầu cuộn và kiểm tra trong sản phẩm thực tế.

`<table>`, `<tr>`, `<th>` và `<td>` vẫn giữ nguyên ngữ nghĩa. Nếu chọn cách chuyển bảng thành các thẻ thông tin trên mobile, phải bảo đảm mỗi giá trị vẫn có nhãn rõ ràng và thứ tự đọc chính xác; không đơn giản là `display: block` rồi bỏ hết tiêu đề.

## 14. DOM: trình duyệt nhìn thấy hàng và ô như thế nào?

Khi trình duyệt phân tích HTML, nó tạo các phần tử bảng tương ứng trong DOM. Với cấu trúc:

```html
<table id="bang-ket-qua">
  <caption>Điểm thực hành HTML</caption>
  <thead>
    <tr>
      <th scope="col">Học viên</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Lan</th>
      <td>9</td>
    </tr>
    <tr>
      <th scope="row">Minh</th>
      <td>7</td>
    </tr>
  </tbody>
</table>
```

Có thể kiểm tra trong Console:

```javascript
const bang = document.querySelector("#bang-ket-qua");

bang.caption.textContent.trim();
// "Điểm thực hành HTML"

bang.tHead.rows.length;
// 1

bang.tBodies[0].rows.length;
// 2

const hangLan = bang.tBodies[0].rows[0];

hangLan.cells.length;
// 2

hangLan.cells[0].tagName;
// "TH"

hangLan.cells[0].scope;
// "row"

hangLan.cells[1].tagName;
// "TD"

hangLan.cells[1].textContent.trim();
// "9"
```

Thuộc tính `cells` của một hàng gồm **cả `<th>` và `<td>`**, theo thứ tự ô trong DOM. Nó không có nghĩa mọi ô được trả về đều là `<td>`.

Đặc biệt, khi HTML nguồn có `<tr>` trực tiếp trong `<table>` nhưng không viết `<tbody>`, DOM có thể chứa `tbody` do trình phân tích tự bổ sung. Điều này không phải lỗi; nó cho thấy nguồn HTML và DOM cuối cùng có thể khác về một số phần tử được tự tạo.

### Thêm dữ liệu động đúng cấu trúc

Khi muốn thêm một hàng bằng JavaScript:

```javascript
const bang = document.querySelector("#bang-ket-qua");
const body = bang.tBodies[0];

const row = document.createElement("tr");

const labelCell = document.createElement("th");
labelCell.scope = "row";
labelCell.textContent = "Hà";

const scoreCell = document.createElement("td");
scoreCell.textContent = "8";

row.append(labelCell, scoreCell);
body.append(row);
```

Đoạn mã tạo đúng phần tử tiêu đề hàng và ô dữ liệu, nên DOM mới vẫn duy trì quan hệ có ý nghĩa. `textContent` giúp chèn dữ liệu dạng văn bản mà không phân tích nó thành markup. Nếu dữ liệu từ người dùng hoặc API không đáng tin, không đưa thẳng chuỗi vào `innerHTML`.

Với dữ liệu chính của trang học, nên có HTML ban đầu đủ thông tin khi JavaScript lỗi hoặc mạng chậm. Nội dung chỉ sinh ra sau khi gọi API có thể cần trạng thái tải và thông báo lỗi riêng nếu dữ liệu không đến được.

## 15. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `<td>` cho hàng tiêu đề rồi tô đậm bằng CSS. | Mất ý nghĩa ô tiêu đề trong HTML. | Dùng `<th scope="col">`. |
| Đặt mọi ô đầu hàng thành `<th>` theo thói quen. | Có thể gắn vai trò tiêu đề cho dữ liệu thuần túy. | Xác định ô đó có thực sự đặt tên/mô tả hàng không. |
| Cho `<p>` trực tiếp vào `<tr>`. | Cấu trúc bảng không hợp lệ, DOM có thể bị trình duyệt sửa. | Đặt nội dung vào `<td>` hoặc `<th>`. |
| Dùng `scope="col"` trên `<td>`. | Ô không trở thành tiêu đề. | Dùng `<th>` với `scope` phù hợp. |
| Bỏ tên cột hoặc đơn vị. | Người dùng không biết ý nghĩa số liệu. | Thêm ô tiêu đề như “Thời lượng (phút)”. |
| Đổi thứ tự cột bằng CSS nhưng không đổi DOM tương ứng. | Thứ tự nhìn và thứ tự đọc có thể không khớp. | Giữ cấu trúc và thứ tự nội dung nhất quán. |
| Dùng bảng HTML để chia bố cục thành hai cột không có quan hệ dữ liệu. | Ngữ nghĩa sai, gây khó khăn cho công nghệ hỗ trợ. | Dùng cấu trúc nội dung và CSS Grid/Flexbox. |
| Ghép nhiều ô bằng `rowspan`/`colspan` chỉ để tạo hiệu ứng đồ họa. | Quan hệ ô trở nên khó đọc và dễ bảo trì sai. | Chỉ ghép khi cấu trúc dữ liệu thực sự yêu cầu. |
| Dùng màu đỏ/xanh mà không có chữ cho trạng thái. | Người dùng không thể suy ra trạng thái qua nội dung văn bản. | Viết “Đạt”, “Chưa đạt”, hoặc giá trị tương đương. |
| Gán dữ liệu API qua `innerHTML` không kiểm soát. | Có thể tạo markup không mong muốn hoặc rủi ro bảo mật. | Dùng `textContent` hoặc API DOM phù hợp. |
| Bảng rộng tràn màn hình mà không có cách truy cập cột cuối. | Mất thông tin trên màn hình nhỏ. | Dùng vùng cuộn ngang có thể thao tác và có tên rõ ràng khi cần. |

## 16. Bài thực hành: nhận diện hàng, ô tiêu đề và ô dữ liệu

Giả sử một trang của khóa **WEB_HTML** cần hiển thị dữ liệu minh họa sau:

| Bài học | Số bài đã giao | Số bài hoàn thành |
| --- | ---: | ---: |
| Cấu trúc tài liệu | 6 | 5 |
| Liên kết và URL | 4 | 4 |
| Bảng dữ liệu | 5 | 3 |

Dữ liệu này là **ba bản ghi độc lập**. Mục tiêu là viết bảng có ngữ nghĩa rõ ràng và đọc được cả khi CSS không tải.

**Bài A — Viết HTML:** Tạo `<table>` có `<caption>`, `<thead>`, `<tbody>`, ba tiêu đề cột dùng `<th scope="col">` và tên bài ở mỗi hàng dùng `<th scope="row">`. Các số còn lại là `<td>`.

**Bài B — Phân biệt vai trò:** Giải thích vì sao “Số bài hoàn thành” dùng `<th>`, còn giá trị `5` ở hàng “Cấu trúc tài liệu” dùng `<td>`. Nếu đặt `<strong>` quanh số `5`, nó có trở thành tiêu đề cột không?

**Bài C — Sửa cấu trúc:** Đoạn sau có hai vấn đề ngữ nghĩa/cấu trúc nào?

```html
<table>
  <tr>
    <td class="in-dam">Bài học</td>
    <td class="in-dam">Số bài</td>
  </tr>
  <tr>
    <p>Cấu trúc tài liệu</p>
    <td>6</td>
  </tr>
</table>
```

**Bài D — Nhận diện tiêu đề hàng:** Trong một bảng khác, cột đầu chứa **thời điểm ghi log** của từng bản ghi, ví dụ `09:00` và `09:05`. Cột đó có bắt buộc dùng `<th scope="row">` chỉ vì nằm đầu hàng không? Hãy giải thích.

**Bài E — Hàng tổng kết:** Thêm một hàng tổng kết cho bảng minh họa gồm tổng `15` bài đã giao và `12` bài hoàn thành. Nêu phần tử phù hợp cho nhãn “Tổng” và hai giá trị.

**Bài F — DOM:** Khi chọn một hàng `<tr>` có một `<th>` và hai `<td>`, `row.cells.length` bằng bao nhiêu? `row.cells[0].tagName` trả về gì?

### Đáp án tự đối chiếu

**Bài A:**

```html
<table>
  <caption>Tiến độ các bài thực hành HTML (đơn vị: số bài)</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Đã giao</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc tài liệu</th>
      <td>6</td>
      <td>5</td>
    </tr>
    <tr>
      <th scope="row">Liên kết và URL</th>
      <td>4</td>
      <td>4</td>
    </tr>
    <tr>
      <th scope="row">Bảng dữ liệu</th>
      <td>5</td>
      <td>3</td>
    </tr>
  </tbody>
</table>
```

**Bài B:** “Số bài hoàn thành” giải thích ý nghĩa của cả cột, còn `5` là một giá trị cụ thể ở giao điểm giữa hàng “Cấu trúc tài liệu” và cột “Hoàn thành”. `<strong>` có thể nhấn mạnh giá trị nhưng **không biến `<td>` thành `<th>`**.

**Bài C:** Hai ô `Bài học` và `Số bài` làm tiêu đề cột nhưng đang dùng `<td>`; phải đổi thành `<th scope="col">`. Ngoài ra, `<p>` đặt trực tiếp trong `<tr>` là sai cấu trúc; nó phải nằm trong một `<td>` hay `<th>` phù hợp.

```html
<table>
  <tr>
    <th scope="col">Bài học</th>
    <th scope="col">Số bài</th>
  </tr>
  <tr>
    <th scope="row">Cấu trúc tài liệu</th>
    <td>6</td>
  </tr>
</table>
```

**Bài D:** Không bắt buộc. Nếu thời điểm chỉ là một **trường dữ liệu** của sự kiện, `<td>` là hợp lý. Nếu tác giả dùng thời điểm như nhãn có vai trò xác định từng hàng cho các giá trị khác, có thể cân nhắc `<th scope="row">`. Quyết định dựa vào ý nghĩa, không chỉ vị trí.

**Bài E:** Tổng ba hàng: đã giao `6 + 4 + 5 = 15`; hoàn thành `5 + 4 + 3 = 12`. Dùng `<tfoot>` chứa hàng với nhãn tổng là tiêu đề hàng và hai giá trị là dữ liệu:

```html
<tfoot>
  <tr>
    <th scope="row">Tổng</th>
    <td>15</td>
    <td>12</td>
  </tr>
</tfoot>
```

**Bài F:** `row.cells.length` bằng `3`, vì `cells` gồm cả `<th>` và `<td>`. `row.cells[0].tagName` trả về `"TH"` trong tài liệu HTML.

## 17. Checklist trước khi xuất bản bảng

- Thông tin có thực sự là **dữ liệu theo hàng và cột**, chứ không chỉ là bố cục giao diện?
- Mỗi hàng dùng `<tr>`; mỗi ô trực tiếp trong hàng là `<th>` hoặc `<td>` phù hợp?
- Các ô đóng vai trò nhãn cho cột/hàng đã dùng `<th>`, không chỉ in đậm `<td>`?
- `scope="col"` và `scope="row"` đã phản ánh đúng quan hệ tiêu đề?
- `<caption>` đã cho biết bảng nói về điều gì?
- `<thead>`, `<tbody>`, `<tfoot>` được dùng đúng mục đích; bảng có thật sự cần mọi nhóm này không?
- Tên cột, đơn vị, dữ liệu thiếu và hàng tổng đã được diễn đạt rõ?
- Nếu có `rowspan`/`colspan`, quan hệ ô sau khi ghép vẫn rõ ràng và đúng dữ liệu?
- Bảng rộng có thể xem đủ trên điện thoại và thao tác bằng bàn phím không?
- Nội dung vẫn có thể đọc được nếu CSS hoặc JavaScript chưa tải?
- Với bảng sinh động từ dữ liệu ngoài, các ô được tạo bằng API DOM phù hợp và có thông báo khi tải dữ liệu lỗi?
- Đã xem bảng trong tab Elements và thử duyệt các hàng/ô bằng công nghệ hỗ trợ khi cần?

**Ghi nhớ:** `<tr>` tạo **hàng**, `<th>` tạo **ô tiêu đề**, `<td>` tạo **ô dữ liệu**. Vai trò của ô được quyết định bởi quan hệ với dữ liệu, **không phải vị trí hay kiểu chữ**. Dùng `scope` để làm rõ tiêu đề hàng/cột, thêm `<caption>` cho toàn bảng và giữ dữ liệu quan trọng ngay trong HTML để bảng vẫn có nghĩa khi trang tải chậm hoặc gặp lỗi.
