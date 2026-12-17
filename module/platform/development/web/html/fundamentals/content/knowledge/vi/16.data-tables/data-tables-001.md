# `table` để biểu diễn quan hệ dữ liệu theo hàng và cột

Trong chương **Bảng dữ liệu** của học phần **WEB_HTML**, chúng ta học cách dùng phần tử `<table>` để diễn đạt **dữ liệu có quan hệ theo hai chiều: hàng và cột**. Người đọc không chỉ cần nhìn thấy các ô xếp thành lưới; họ còn cần hiểu mỗi giá trị thuộc **đối tượng nào** và **thuộc tính nào**. HTML có các phần tử riêng như `<caption>`, `<th>`, `<tr>` và `<td>` để thể hiện những quan hệ ấy.

Bảng dữ liệu là một ví dụ quan trọng của HTML có ngữ nghĩa và dễ tiếp cận. Nếu chỉ vẽ các ô bằng `<div>` và CSS, trang có thể trông giống bảng nhưng không tự có các quan hệ tiêu đề hàng/cột để công nghệ hỗ trợ đọc. Khi CSS tải chậm, cấu trúc bảng HTML vẫn có ý nghĩa; khi JavaScript thất bại, một bảng có nội dung ban đầu vẫn giúp người đọc tiếp cận số liệu.

Sau bài học, bạn có thể:

- Nhận ra khi nào thông tin thật sự phù hợp với `<table>`, thay vì danh sách, các đoạn văn hoặc CSS Grid.
- Viết bảng đơn giản bằng `table`, `caption`, `tr`, `th`, `td` và `scope`.
- Đọc một ô dữ liệu bằng cách ghép **tiêu đề hàng** và **tiêu đề cột** tương ứng.
- Dùng `thead`, `tbody`, `tfoot`, `colspan`, `rowspan` và `headers` khi cần mà không làm sai quan hệ dữ liệu.
- Giữ bảng dễ sử dụng trên màn hình nhỏ, với bàn phím và trình đọc màn hình.
- Kiểm tra cấu trúc DOM và nội dung dự phòng khi tài nguyên trình bày hoặc script không hoạt động.

## 1. Thế nào là dữ liệu có quan hệ theo hàng và cột?

Xét một bảng ghi **số bài học đã hoàn thành** của ba học viên:

| Học viên | Tuần 1 | Tuần 2 |
| --- | ---: | ---: |
| An | 4 | 6 |
| Bình | 3 | 5 |
| Chi | 5 | 7 |

Để hiểu số **5** ở hàng của Bình, người đọc phải biết:

1. Nó nằm trong hàng **Bình**.
2. Nó nằm dưới cột **Tuần 2**.
3. Do đó, nó có nghĩa là **Bình hoàn thành 5 bài trong tuần 2**.

Giá trị `5` đứng một mình không đủ nghĩa. Trong bảng, **vị trí giao giữa hàng và cột** cung cấp ngữ cảnh cho ô dữ liệu.

```text
                         CỘT
                Tuần 1        Tuần 2
HÀNG   An          4             6
       Bình        3          [  5  ]  ← Bình, tuần 2
       Chi         5             7
```

Chính quan hệ này là lý do chọn `table`. Phần tử bảng không chỉ tạo hình dạng lưới; nó cho phép đánh dấu các ô **tiêu đề** để người đọc và công nghệ hỗ trợ có cơ sở xác định ý nghĩa của từng giá trị.

### Khi nào bảng là lựa chọn đúng?

Dùng bảng khi nội dung có những đặc điểm như:

- **Dữ liệu cần so sánh theo nhiều chiều**: học viên và tuần, sản phẩm và giá, bộ phận và chỉ số.
- **Hàng đại diện cho các mục**, còn cột đại diện cho thuộc tính hoặc các kỳ đo.
- **Mỗi ô nhận ý nghĩa từ tiêu đề liên quan**; việc chỉ đọc riêng giá trị sẽ gây thiếu ngữ cảnh.

Ví dụ phù hợp: bảng điểm, lịch ca trực theo nhân viên và ngày, báo cáo doanh số theo sản phẩm và tháng, bảng thông số kỹ thuật theo mẫu thiết bị.

Nếu chỉ cần liệt kê ba thao tác theo thứ tự, dùng `<ol>`, không cần bảng. Nếu chỉ cần nhóm vài liên kết để điều hướng, dùng `<nav>` và danh sách. **Không dùng bảng chỉ để đặt một hình ảnh bên trái và một đoạn văn bên phải**.

## 2. Các phần tử tạo nên bảng HTML

Một bảng cơ bản có cấu trúc:

```html
<table>
  <caption>Số bài hoàn thành trong hai tuần</caption>
  <thead>
    <tr>
      <th scope="col">Học viên</th>
      <th scope="col">Tuần 1</th>
      <th scope="col">Tuần 2</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">An</th>
      <td>4</td>
      <td>6</td>
    </tr>
    <tr>
      <th scope="row">Bình</th>
      <td>3</td>
      <td>5</td>
    </tr>
    <tr>
      <th scope="row">Chi</th>
      <td>5</td>
      <td>7</td>
    </tr>
  </tbody>
</table>
```

| Thành phần | Nhiệm vụ |
| --- | --- |
| `<table>` | Bao toàn bộ bảng dữ liệu. |
| `<caption>` | Đặt tên hoặc mô tả ngắn bảng; giúp người đọc biết bảng đang nói về điều gì. |
| `<thead>` | Nhóm các hàng thuộc phần tiêu đề cột. |
| `<tbody>` | Nhóm các hàng dữ liệu chính. |
| `<tfoot>` | Nhóm hàng tổng kết hoặc phần chân bảng khi cần. |
| `<tr>` | Tạo **một hàng** (*table row*). |
| `<th>` | Tạo **ô tiêu đề** (*header cell*) dùng để mô tả các ô dữ liệu có liên quan. |
| `<td>` | Tạo **ô dữ liệu** (*data cell*). |
| `scope` trên `th` | Chỉ rõ hướng các ô mà tiêu đề áp dụng, ví dụ `row` hoặc `col`. |

Trong bảng mẫu, tiêu đề `Tuần 2` có `scope="col"`, nghĩa là nó mô tả các ô thuộc cột tương ứng. Ô `Bình` có `scope="row"`, nghĩa là nó mô tả các dữ liệu nằm trong hàng Bình. Nhờ vậy, giá trị `5` có hai tiêu đề liên quan: **Bình** và **Tuần 2**.

### `tr`, `th` và `td` không hoán đổi tùy ý

So sánh:

```html
<tr>
  <th scope="row">Bình</th>
  <td>3</td>
  <td>5</td>
</tr>
```

Ở đây **Bình** là tiêu đề hàng; hai số là dữ liệu. Đừng thay `th` bằng `td` chỉ vì muốn mọi ô có cùng kiểu chữ. Bạn có thể điều chỉnh giao diện bằng CSS, còn HTML vẫn cần thể hiện chính xác **ô nào đặt tên cho ô nào**.

`th` thường được trình duyệt hiển thị chữ đậm và căn giữa mặc định, nhưng **độ đậm không tạo ra quan hệ tiêu đề**. Một `td` chứa `<strong>` vẫn là ô dữ liệu, không trở thành `th`.

## 3. `caption`: tên bảng không phải một hàng dữ liệu

`<caption>` là tiêu đề hoặc mô tả ngắn của **toàn bộ bảng**, giúp người đọc nhận biết mục đích trước khi đi vào các hàng và cột.

```html
<table>
  <caption>Học viên và số bài hoàn thành, đơn vị: bài</caption>
  <tr>
    <th scope="col">Học viên</th>
    <th scope="col">Tuần 1</th>
    <th scope="col">Tuần 2</th>
  </tr>
  <tr>
    <th scope="row">An</th>
    <td>4</td>
    <td>6</td>
  </tr>
</table>
```

Điểm cần nhớ:

- Một bảng HTML có thể có **một** `caption`, và nếu có thì nó phải nằm ở vị trí thích hợp **đầu phần nội dung của `table`**, trước các nhóm hàng.
- `caption` không tạo thêm một hàng hay một cột dữ liệu.
- `caption` nói **bảng này là bảng gì**; `th` nói **một tập ô cụ thể có ý nghĩa gì**.
- Một tiêu đề phần `<h2>` đặt bên ngoài bảng không tự thay thế hoàn toàn quan hệ gắn tên trực tiếp bằng `caption`.

Nếu phần nội dung bên ngoài đã giới thiệu bảng rất rõ, vẫn cần cân nhắc đưa tên ngắn vào `caption` để người dùng công nghệ hỗ trợ nhận biết bảng khi chuyển giữa nhiều bảng. Tránh dùng một `caption` dài như cả bài báo; phần giải thích chi tiết nên ở văn bản quanh bảng.

**Không dùng thuộc tính `summary` cũ của `table`** thay cho `caption` và hướng dẫn hiển thị. Với bảng phức tạp, có thể thêm một đoạn giải thích cách đọc bảng trước nó, và dùng `caption` làm tên ngắn gọn.

## 4. Gắn tiêu đề cột và tiêu đề hàng bằng `scope`

Phân biệt hai cách liên hệ cơ bản:

```html
<th scope="col">Tuần 2</th>
```

Tiêu đề này áp dụng theo **cột**. Còn:

```html
<th scope="row">Bình</th>
```

Tiêu đề này áp dụng theo **hàng**.

Trong một bảng đơn giản, trình duyệt và công nghệ hỗ trợ đôi khi có thể suy ra quan hệ từ vị trí các `th`. Tuy nhiên, khai báo `scope` giúp ý định rõ ràng hơn, nhất là khi bảng có cả tiêu đề hàng lẫn tiêu đề cột.

### Bảng lịch học theo ngày

```html
<table>
  <caption>Chủ đề học theo ngày và nhóm</caption>
  <thead>
    <tr>
      <th scope="col">Nhóm</th>
      <th scope="col">Thứ Hai</th>
      <th scope="col">Thứ Ba</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Nhóm A</th>
      <td>Tiêu đề HTML</td>
      <td>Đoạn văn</td>
    </tr>
    <tr>
      <th scope="row">Nhóm B</th>
      <td>Liên kết</td>
      <td>Hình ảnh</td>
    </tr>
  </tbody>
</table>
```

Ô **Hình ảnh** có quan hệ với tiêu đề hàng **Nhóm B** và tiêu đề cột **Thứ Ba**. Nếu chỉ dùng CSS Grid để xếp bốn chủ đề mà không đánh dấu bảng, những quan hệ này không tự có trong HTML.

### Khi ô góc trên bên trái không có tên

Đôi khi bảng chỉ muốn đặt tên các cột dữ liệu nhưng không đặt tiêu đề cho cột đầu tiên. Nếu cột đầu tiên thực ra chứa tên học viên, nên **đặt `<th scope="col">Học viên</th>`** thay vì bỏ trống:

```html
<tr>
  <th scope="col">Học viên</th>
  <th scope="col">Tuần 1</th>
  <th scope="col">Tuần 2</th>
</tr>
```

Ô tiêu đề trống có thể hợp lệ trong một số cấu trúc, nhưng nếu có thể nêu rõ loại dữ liệu của cột đầu thì làm như vậy giúp người đọc định hướng tốt hơn.

## 5. `thead`, `tbody`, `tfoot`: nhóm hàng theo chức năng

Ba phần tử này tổ chức bảng thành những **nhóm hàng** theo chức năng, không phải ba loại ô khác nhau.

Ví dụ dữ liệu giả định:

```html
<table>
  <caption>Số lượt đăng ký theo gói, tháng 5</caption>
  <thead>
    <tr>
      <th scope="col">Gói</th>
      <th scope="col">Số lượt đăng ký</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cơ bản</th>
      <td>18</td>
    </tr>
    <tr>
      <th scope="row">Nâng cao</th>
      <td>12</td>
    </tr>
  </tbody>
  <tfoot>
    <tr>
      <th scope="row">Tổng</th>
      <td>30</td>
    </tr>
  </tfoot>
</table>
```

Tổng `30` được tính từ hai hàng `18 + 12`, vì vậy dữ liệu ví dụ có thể tự kiểm tra. `tfoot` giúp nhận diện phần tổng kết; nó không tự động cộng số hay tạo công thức. Nếu dữ liệu thay đổi, ứng dụng phải cập nhật cả các ô và phép tổng cho nhất quán.

| Nhóm hàng | Để làm gì? |
| --- | --- |
| `thead` | Chứa phần đầu bảng, thường có các `th scope="col"`. |
| `tbody` | Chứa các hàng chính, có thể có nhiều nhóm `tbody` nếu dữ liệu được chia nhóm. |
| `tfoot` | Chứa tổng cộng, tổng kết hoặc ghi chú ở dạng hàng của bảng. |

**Không bắt buộc** một bảng đơn giản phải có cả `thead`, `tbody`, `tfoot`. Tuy nhiên, với bảng có tiêu đề và nhiều hàng, cách nhóm này thường giúp mã dễ đọc và dễ bảo trì. Trong DOM, trình duyệt có thể tự thêm `tbody` khi bạn viết các `tr` trực tiếp dưới `table`. Do đó, nếu JavaScript cần lấy `tr`, hãy xem **DOM sau khi HTML được phân tích**, đừng giả định mọi cấu trúc đều giống hệt chuỗi mã nguồn.

### Không nhầm `thead` với ô tiêu đề

Viết:

```html
<thead>
  <tr><td>Gói</td><td>Số lượt</td></tr>
</thead>
```

vẫn có hai **ô dữ liệu** vì bạn đã dùng `td`. Việc đặt hàng vào `thead` **không biến `td` thành `th`**. Khi hai ô thực sự là tiêu đề cột, hãy dùng `th scope="col"`.

## 6. Bảng có ô gộp: `colspan` và `rowspan`

Đôi khi một tiêu đề mô tả **nhiều cột** hoặc **nhiều hàng**. HTML có:

- `colspan`: số **cột** mà một ô trải qua.
- `rowspan`: số **hàng** mà một ô trải qua.

Ví dụ, một báo cáo có hai quý, mỗi quý có hai tháng:

```html
<table>
  <caption>Số bài hoàn thành theo nhóm và tháng</caption>
  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>
  <thead>
    <tr>
      <th scope="col" rowspan="2">Nhóm</th>
      <th scope="colgroup" colspan="2">Quý I</th>
      <th scope="colgroup" colspan="2">Quý II</th>
    </tr>
    <tr>
      <th scope="col">Tháng 1</th>
      <th scope="col">Tháng 2</th>
      <th scope="col">Tháng 4</th>
      <th scope="col">Tháng 5</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Nhóm A</th>
      <td>5</td>
      <td>7</td>
      <td>9</td>
      <td>10</td>
    </tr>
    <tr>
      <th scope="row">Nhóm B</th>
      <td>4</td>
      <td>6</td>
      <td>8</td>
      <td>11</td>
    </tr>
  </tbody>
</table>
```

Hàng tiêu đề đầu có ba ô vật lý nhưng mô tả **năm cột logic**: một cột Nhóm, hai cột của Quý I và hai cột của Quý II. Hàng tiêu đề thứ hai không cần thêm một ô giữ chỗ dưới Nhóm, vì ô Nhóm đã `rowspan="2"`.

`colgroup` đầu bao cột Nhóm; hai `colgroup span="2"` tiếp theo lần lượt bao các cột của Quý I và Quý II. `scope="colgroup"` ở các tiêu đề quý cho biết mỗi tiêu đề áp dụng cho **nhóm cột** tương ứng. `scope="col"` ở từng tháng định danh cột cụ thể; `scope="row"` ở Nhóm A/B định danh hàng. Cách tổ chức này giúp diễn đạt các nhóm tiêu đề rõ hơn, nhưng với bảng nhiều cấp lồng phức tạp, cần kiểm thử công nghệ hỗ trợ và có thể cần quan hệ `headers` tường minh.

### Kiểm tra ô gộp bằng lưới logic

```text
Hàng 1: [Nhóm     ] [Quý I             ] [Quý II            ]
Hàng 2: [rowspan↑ ] [Tháng 1] [Tháng 2]  [Tháng 4] [Tháng 5]
Hàng 3: [Nhóm A   ] [5      ] [7      ]  [9      ] [10     ]
Hàng 4: [Nhóm B   ] [4      ] [6      ]  [8      ] [11     ]
```

Khi gộp ô, cần:

1. Tính số cột logic của mỗi hàng sau khi xét `colspan` và `rowspan`.
2. Không tạo thêm `td` cho vị trí đã được một ô trải qua.
3. Đảm bảo dữ liệu trong các ô vẫn có tiêu đề hàng/cột rõ ràng.
4. Không gộp ô chỉ vì muốn làm đẹp khối trình bày; ưu tiên bố cục CSS cho những phần không phải dữ liệu bảng.

Một lỗi dễ gặp là `colspan="2"` nhưng vẫn thêm đủ hai ô dữ liệu khác ở vị trí đã bị chiếm, khiến lưới bảng không như dự kiến. Trình duyệt có thể hiển thị một bảng nhìn tạm ổn, nhưng quan hệ ô và tiêu đề có thể bị sai.

## 7. Bảng phức tạp: liên kết trực tiếp bằng `id` và `headers`

Với một số bảng có **nhiều tầng tiêu đề không đều**, cách suy luận tự động hoặc chỉ dùng `scope` có thể khó diễn đạt hết những quan hệ cần thiết. HTML cho phép:

- Gán `id` duy nhất cho từng ô `th`.
- Trên ô `td` (và cả `th` khi thích hợp), dùng `headers` chứa danh sách các `id` của những ô tiêu đề liên quan, phân cách bằng khoảng trắng.

Ví dụ đơn giản hóa bảng nhiều tầng để thấy cơ chế:

```html
<table>
  <caption>Kết quả của nhóm A trong quý I</caption>
  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <thead>
    <tr>
      <th id="h-nhom" rowspan="2" scope="col">Nhóm</th>
      <th id="h-quy1" colspan="2" scope="colgroup">Quý I</th>
    </tr>
    <tr>
      <th id="h-thang1" scope="col">Tháng 1</th>
      <th id="h-thang2" scope="col">Tháng 2</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th id="h-nhoma" scope="row">Nhóm A</th>
      <td headers="h-nhoma h-quy1 h-thang1">5</td>
      <td headers="h-nhoma h-quy1 h-thang2">7</td>
    </tr>
  </tbody>
</table>
```

Ví dụ: ô `5` có `headers="h-nhoma h-quy1 h-thang1"`, nghĩa là **Nhóm A – Quý I – Tháng 1**. Các `id` đó phải thật sự thuộc những ô `th` trong **cùng bảng**; không tùy tiện tham chiếu tới một tiêu đề ngoài bảng hoặc dùng `id` trùng nhau.

**Không cần gắn `headers` cho mọi ô của bảng đơn giản.** Với một hàng tiêu đề cột và một cột tiêu đề hàng, `th scope="col"` và `th scope="row"` thường dễ viết, dễ bảo trì hơn. Càng nhiều quan hệ khai báo thủ công, bạn càng phải cập nhật các `id` và `headers` khi thêm/xóa/cấu trúc lại cột.

Nếu bảng trở nên quá phức tạp để một người đọc hiểu, hãy cân nhắc chia bảng thành các bảng nhỏ có `caption` rõ ràng, hoặc cung cấp cách xem dữ liệu theo từng nhóm. Không phải mọi sơ đồ phân cấp đều nên ép thành một bảng duy nhất.

## 8. `colgroup`, kiểu trình bày và ngữ nghĩa tiêu đề

Ngoài nhóm **hàng**, HTML có `<colgroup>` và `<col>` để mô tả một hoặc nhiều **cột** và hỗ trợ một số kiểu trình bày cột:

```html
<table>
  <caption>Chi phí tham khảo theo gói (đơn vị: nghìn đồng)</caption>
  <colgroup>
    <col>
    <col span="2">
  </colgroup>
  <thead>
    <tr>
      <th scope="col">Gói</th>
      <th scope="col">Phí tháng</th>
      <th scope="col">Phí năm</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Cơ bản</th><td>50</td><td>500</td></tr>
    <tr><th scope="row">Nâng cao</th><td>90</td><td>900</td></tr>
  </tbody>
</table>
```

Ở đây nhóm `colgroup` thứ hai biểu diễn hai cột chi phí; dữ liệu và mức giá chỉ để minh họa, không phải báo giá thực tế. Không nhầm:

- `<colgroup>` / `<col>`: nhóm hoặc khai báo cấu trúc **cột**.
- `scope="colgroup"`: khai báo ô `th` là **tiêu đề của một nhóm cột**.
- `<thead>`, `<tbody>`, `<tfoot>`: nhóm **hàng**.

Việc có `colgroup` không tự biến các giá trị trong cột thành tiêu đề; vẫn cần `th`, `scope` hoặc `headers` theo quan hệ thực tế. CSS trên `col` cũng bị giới hạn bởi mô hình hiển thị bảng; nếu chỉ cần căn số sang phải, có thể áp dụng lớp trực tiếp cho ô:

```css
td.so {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
```

Không dùng CSS để thay thế ngữ nghĩa của hàng/cột. Trình bày và quan hệ dữ liệu là hai nhiệm vụ khác nhau.

## 9. Bảng dữ liệu khác bảng dàn trang như thế nào?

Trong những trang web cũ, người ta thường dùng `table` để đặt các phần giao diện thành cột. Ví dụ không phù hợp:

```html
<!-- Không nên dùng bảng để dàn trang -->
<table>
  <tr>
    <td>
      <nav><a href="/bai-hoc">Bài học</a></nav>
    </td>
    <td>
      <main><h1>Giới thiệu HTML</h1></main>
    </td>
  </tr>
</table>
```

Hai ô bên trên không phải các giá trị cùng thuộc một **hệ dữ liệu hàng/cột**; chúng là những **vùng bố cục trang**. Dùng bảng sẽ tạo cấu trúc tabular không cần thiết và có thể khiến công nghệ hỗ trợ báo một bảng dữ liệu giả.

Thay bằng các vùng HTML có ngữ nghĩa và CSS để dàn trang:

```html
<div class="bo-cuc">
  <nav aria-label="Điều hướng bài học">
    <a href="/bai-hoc">Bài học</a>
  </nav>
  <main>
    <h1>Giới thiệu HTML</h1>
    <p>Nội dung của trang.</p>
  </main>
</div>
```

```css
.bo-cuc {
  display: grid;
  grid-template-columns: minmax(10rem, 14rem) minmax(0, 1fr);
  gap: 1rem;
}

@media (max-width: 40rem) {
  .bo-cuc { grid-template-columns: 1fr; }
}
```

CSS Grid phù hợp với **cách sắp xếp giao diện**, còn `table` phù hợp với **cấu trúc dữ liệu**. Một `table` vẫn có thể được CSS trang trí bằng màu hoặc viền, nhưng không vì có CSS Grid mà một danh sách ô `div` tự trở thành bảng dữ liệu có tiêu đề.

### Khi thông tin chỉ có một chiều

Nếu trang chỉ trình bày các nội dung:

```text
1. Mở trang.
2. Chọn bài học.
3. Hoàn thành bài tập.
```

thì một danh sách có thứ tự là lựa chọn đúng:

```html
<ol>
  <li>Mở trang.</li>
  <li>Chọn bài học.</li>
  <li>Hoàn thành bài tập.</li>
</ol>
```

Đừng tạo một bảng với một cột chỉ để nó có viền; nếu nội dung không có quan hệ hàng/cột thực sự, dùng các phần tử văn bản, danh sách hoặc nhóm có nghĩa khác.

## 10. Bảng trên màn hình nhỏ: cuộn ngang thay vì phá cấu trúc

Bảng nhiều cột rất dễ bị tràn ở điện thoại. Một cách tiếp cận phổ biến là **giữ nguyên cấu trúc HTML của bảng** và cho vùng chứa cuộn ngang khi cần:

```html
<div class="vung-bang"
     role="region"
     aria-label="Bảng số bài đã hoàn thành, cuộn ngang khi cần"
     tabindex="0">
  <table>
    <caption>Kết quả học tập theo tuần</caption>
    <thead>
      <tr>
        <th scope="col">Học viên</th>
        <th scope="col">Tuần 1</th>
        <th scope="col">Tuần 2</th>
        <th scope="col">Tuần 3</th>
        <th scope="col">Tuần 4</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">An</th>
        <td>4</td><td>6</td><td>7</td><td>9</td>
      </tr>
      <tr>
        <th scope="row">Bình</th>
        <td>3</td><td>5</td><td>6</td><td>8</td>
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
  border-collapse: collapse;
  min-width: 36rem;
  width: 100%;
}

.vung-bang th,
.vung-bang td {
  border: 1px solid #888;
  padding: 0.5rem 0.75rem;
}

.vung-bang th { text-align: left; }
.vung-bang td { text-align: right; }
.vung-bang caption {
  text-align: left;
  font-weight: 700;
  margin-block-end: 0.5rem;
}

.vung-bang:focus-visible {
  outline: 3px solid #005fcc;
  outline-offset: 2px;
}
```

Giải thích:

- `overflow-x: auto` tạo khả năng cuộn ngang khi bảng rộng hơn vùng nhìn; các ô vẫn giữ quan hệ HTML.
- `min-width` tránh ép dữ liệu thành những cột quá hẹp làm khó đọc.
- `tabindex="0"` cho phép vùng cuộn nhận focus để thử điều khiển bằng bàn phím; `role="region"` và tên riêng giúp người dùng hiểu vùng đang tập trung. **Không cần thêm vùng focus cho mọi bảng nhỏ** vì nó tăng một điểm Tab; dùng khi cuộn ngang thực sự cần thao tác.
- `caption`, `th` và `scope` vẫn có ngữ nghĩa khi CSS đổi viền, khoảng cách hoặc căn lề.

Không phải tất cả thiết bị đều hỗ trợ thao tác cuộn ngang bằng cùng tổ hợp phím. Kiểm tra bàn phím, màn hình cảm ứng, khả năng phóng to và trình đọc màn hình trên các môi trường mục tiêu. Nếu dữ liệu quá nhiều cột, cân nhắc cung cấp một cách xem phụ theo từng bản ghi hoặc bộ lọc, **nhưng đừng xóa nhãn hàng/cột trong quá trình chuyển đổi**.

### Không biến ô thành khối chỉ vì muốn xếp dọc

Một số CSS đặt `display: block` lên từng `tr`, `td` và tạo nhãn bằng `::before { content: attr(data-label) }`. Cách này có thể trông như các thẻ card trên điện thoại, nhưng hành vi và ngữ nghĩa bảng đối với công nghệ hỗ trợ không ổn định trong mọi môi trường; nội dung tạo bằng CSS cũng không thay thế chắc chắn cho nhãn HTML. Nếu chọn kiểu trình bày đó, phải kiểm tra tên ô, thứ tự đọc và quan hệ dữ liệu; cuộn ngang với bảng HTML gốc thường là điểm bắt đầu an toàn hơn.

## 11. Hiểu DOM và tránh lỗi cấu trúc bảng

Trình duyệt phân tích các thẻ bảng theo **quy tắc phân tích HTML riêng**. Nếu cấu trúc không hợp lệ, DOM có thể khác với cách bạn thụt lề mã nguồn.

Ví dụ:

```html
<table>
  <tr><td>Giá trị</td></tr>
</table>
```

Trong nhiều trình duyệt, khi xem bảng ở DevTools bạn sẽ thấy một `tbody` được **tự chèn** quanh `tr` dù mã nguồn không viết. Nếu ứng dụng dùng JavaScript để duyệt cây, nên kiểm tra `table.tBodies`, `table.rows` hoặc các ô trong DOM thực tế.

### Đừng đặt văn bản tùy ý trực tiếp vào `table`

Ví dụ lỗi:

```html
<!-- Sai mô hình nội dung -->
<table>
  <p>Kết quả học tập</p>
  <tr><td>4</td></tr>
</table>
```

Trong HTML, `p` không phải phần tử con trực tiếp hợp lệ của `table`. Trình duyệt có thể **chuyển phần tử ra ngoài bảng** trong quá trình phân tích (*foster parenting*), làm DOM khác với kỳ vọng. Đặt mô tả bảng trong `caption` hoặc trong đoạn văn **bên ngoài**:

```html
<p>Số liệu minh họa cho một học viên.</p>
<table>
  <caption>Kết quả tuần 1</caption>
  <tbody>
    <tr>
      <th scope="row">An</th>
      <td>4 bài</td>
    </tr>
  </tbody>
</table>
```

### Không đặt `td` trực tiếp dưới `table`

```html
<!-- Sai: thiếu một hàng tr -->
<table>
  <td>4</td>
</table>
```

`td` và `th` là **ô nằm trong một `tr`**. Cấu trúc rõ ràng nên là `table > tbody > tr > th/td` (hoặc `thead`/`tfoot` thích hợp). Viết đủ phần tử cần thiết giúp mã dễ bảo trì và tránh phụ thuộc vào thuật toán sửa lỗi của trình duyệt.

### Không dùng dữ liệu bị thiếu để dịch chuyển các cột

Ví dụ:

```html
<!-- Dễ sai: ô tuần 1 của Bình bị thiếu hẳn -->
<tr>
  <th scope="row">Bình</th>
  <td>5</td>
</tr>
```

Nếu bảng có hai cột `Tuần 1` và `Tuần 2`, ô `5` phía trên sẽ nằm ở cột `Tuần 1`, dù ý định của người viết có thể là `Tuần 2`. Cần giữ vị trí ô:

```html
<tr>
  <th scope="row">Bình</th>
  <td>Chưa có dữ liệu</td>
  <td>5</td>
</tr>
```

“Chưa có dữ liệu”, “0”, “Không áp dụng” là những khái niệm khác nhau. Hãy ghi đúng ý nghĩa thay vì dùng một dấu gạch ngang mơ hồ mà không giải thích.

## 12. Khả năng truy cập và kiểm thử bảng

Một bảng có ngữ nghĩa đúng là điều kiện quan trọng, nhưng chưa đủ nếu dữ liệu bị thiếu, hàng/cột không khớp hoặc không thể cuộn đến phần bị che.

### Checklist tự kiểm tra

1. **Mục đích:** thông tin có thật sự là quan hệ dữ liệu theo hàng/cột không, hay chỉ là bố cục?
2. **Tên bảng:** `caption` có tóm tắt bảng rõ ràng và khác các bảng khác trong cùng trang không?
3. **Tiêu đề:** các ô đặt tên cột/hàng có dùng `th` thay vì `td` tô đậm không?
4. **Quan hệ:** `scope="col"` và `scope="row"` có phù hợp với ô được mô tả không? Các bảng đa cấp đã xác định đủ tiêu đề chưa?
5. **Ô gộp:** với `rowspan`/`colspan`, các hàng có khớp lưới cột logic không?
6. **Giá trị:** đơn vị, thời kỳ, trường hợp không có dữ liệu và tổng cộng đã rõ chưa?
7. **Bàn phím và màn hình hẹp:** có thể xem hết cột và thao tác với các liên kết/nút trong ô không?
8. **Trình đọc màn hình:** khi chuyển giữa các ô, có thể nghe/nhận đúng tiêu đề hàng và cột tương ứng không?
9. **Tắt CSS hoặc JavaScript:** bảng vẫn chứa dữ liệu quan trọng và đọc theo thứ tự có nghĩa không?
10. **DOM:** kiểm tra cây `table`/`thead`/`tbody`/`tr`/`th`/`td` thật sau khi trình duyệt phân tích, không chỉ xem mã nguồn.

Trong nhiều trình đọc màn hình, người dùng có thể điều hướng bảng bằng các lệnh chuyên dụng để đọc hàng, cột hoặc ô. Các phím cụ thể phụ thuộc công nghệ hỗ trợ; **không nên giả định phím Tab sẽ đi qua mọi ô**, vì Tab chủ yếu chuyển giữa các phần tử có thể nhận focus như liên kết và nút. Với bảng không có điều khiển tương tác, việc di chuyển giữa các ô thường sử dụng chế độ đọc/điều hướng bảng của công nghệ hỗ trợ.

### Ý nghĩa đối với WCAG

Bảng có `th`, `scope` và các nhóm hàng hợp lý giúp thể hiện **thông tin và quan hệ** một cách có thể xác định bằng chương trình, liên quan tới **WCAG 1.3.1 Info and Relationships**. Bảng nhiều cột còn cần xem xét khả năng hiển thị khi phóng to và trên màn hình nhỏ; dữ liệu dạng bảng có ngoại lệ nhất định đối với việc tránh cuộn hai chiều vì bản chất nội dung cần bố cục hai chiều, nhưng vẫn phải cố gắng giữ bảng sử dụng được và không che khuất thông tin quan trọng.

Tài liệu tham khảo:

- [W3C WAI — Tables Tutorial](https://www.w3.org/WAI/tutorials/tables/): các kiểu bảng, tiêu đề và cách gắn quan hệ giữa ô.
- [MDN — `<table>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/table): cấu trúc phần tử và các ví dụ HTML.
- [MDN — `<th>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/th): ô tiêu đề, `scope` và `headers`.

## 13. Ví dụ trang HTML hoàn chỉnh

Trang dưới đây hiển thị kết quả học tập giả định bằng bảng HTML thật. Bạn có thể lưu thành `index.html` để thử ở trình duyệt; ví dụ không yêu cầu thư viện CSS, JavaScript hay dịch vụ mạng ngoài.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bảng kết quả học tập</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 54rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    .bang-cuon {
      max-width: 100%;
      overflow-x: auto;
    }

    .bang-cuon:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }

    table {
      border-collapse: collapse;
      width: 100%;
      min-width: 32rem;
    }

    caption {
      text-align: left;
      font-weight: 700;
      margin-bottom: 0.5rem;
    }

    th, td {
      border: 1px solid #777;
      padding: 0.5rem 0.75rem;
    }

    th { text-align: left; }
    td { text-align: right; }
    thead { background: #f2f2f2; }
    tfoot { background: #f2f2f2; }
  </style>
</head>
<body>
  <header>
    <h1>Báo cáo tiến độ học tập</h1>
    <p>Dữ liệu minh họa số bài hoàn thành trong hai tuần.</p>
  </header>

  <main>
    <section aria-labelledby="bao-cao">
      <h2 id="bao-cao">Kết quả theo học viên</h2>

      <div class="bang-cuon" role="region"
           aria-label="Bảng kết quả học tập, cuộn ngang khi cần"
           tabindex="0">
        <table>
          <caption>Số bài học hoàn thành, đơn vị: bài</caption>

          <thead>
            <tr>
              <th scope="col">Học viên</th>
              <th scope="col">Tuần 1</th>
              <th scope="col">Tuần 2</th>
              <th scope="col">Tổng</th>
            </tr>
          </thead>

          <tbody>
            <tr>
              <th scope="row">An</th>
              <td>4</td>
              <td>6</td>
              <td>10</td>
            </tr>
            <tr>
              <th scope="row">Bình</th>
              <td>3</td>
              <td>5</td>
              <td>8</td>
            </tr>
            <tr>
              <th scope="row">Chi</th>
              <td>5</td>
              <td>7</td>
              <td>12</td>
            </tr>
          </tbody>

          <tfoot>
            <tr>
              <th scope="row">Tổng cộng</th>
              <td>12</td>
              <td>18</td>
              <td>30</td>
            </tr>
          </tfoot>
        </table>
      </div>

      <p>
        Các ô “Tổng” của từng học viên là tổng hai tuần.
        Hàng “Tổng cộng” cộng tất cả học viên.
      </p>
    </section>
  </main>
</body>
</html>
```

Kiểm tra số liệu: An `4+6=10`, Bình `3+5=8`, Chi `5+7=12`; tuần 1 `4+3+5=12`, tuần 2 `6+5+7=18`; tổng cuối cùng `12+18=30`, khớp `10+8+12=30`.

Điểm đáng chú ý:

1. `caption` mô tả bảng và đơn vị đo; `thead`, `tbody`, `tfoot` phân chia các phần rõ ràng.
2. Các tên học viên là `th scope="row"` và các tên tuần là `th scope="col"`, vì thế một giá trị như `7` có ngữ cảnh **Chi – Tuần 2**.
3. `th scope="row">Tổng cộng</th>` nêu ý nghĩa của hàng tổng kết; không dùng cách căn đậm đơn thuần để tạo ngữ nghĩa tổng cộng.
4. CSS cho phép cuộn ngang ở màn hình hẹp nhưng không thay cấu trúc bảng.
5. Không cần JavaScript để người dùng đọc bảng; nếu CSS không tải, cấu trúc hàng/cột vẫn được trình duyệt phân tích bằng phần tử HTML gốc.

## 14. Bài tập thực hành

### Bài 1: Nhận ra bảng dữ liệu

Với bốn trường hợp sau, hãy chọn **`table`** hoặc một phần tử có ngữ nghĩa khác:

1. So sánh giá và dung lượng lưu trữ giữa ba gói dịch vụ.
2. Ba bước thực hiện theo thứ tự: mở tài liệu, chỉnh sửa, lưu.
3. Đặt thanh điều hướng bên trái và nội dung bài học bên phải.
4. Lịch học thể hiện nhóm A/B theo các ngày trong tuần.

Giải thích ở những trường hợp nào **giá trị của một ô cần cả tiêu đề hàng lẫn tiêu đề cột**.

### Bài 2: Viết bảng đơn giản

Hãy biểu diễn dữ liệu dưới đây bằng `table`, có `caption`, tiêu đề cột và tiêu đề hàng:

| Sản phẩm | Tháng 1 | Tháng 2 |
| --- | ---: | ---: |
| Sổ tay | 10 | 12 |
| Bút | 8 | 9 |

Yêu cầu dùng `scope="col"` và `scope="row"`. Dữ liệu chỉ nhằm thực hành, không gắn với một cửa hàng thực tế.

### Bài 3: Sửa cấu trúc HTML

Đoạn sau hiển thị một hàng tiêu đề bằng chữ đậm nhưng chưa đúng ngữ nghĩa:

```html
<table>
  <tr>
    <td><strong>Tên</strong></td>
    <td><strong>Điểm</strong></td>
  </tr>
  <tr>
    <td>An</td>
    <td>9</td>
  </tr>
</table>
```

Hãy sửa để người dùng có thể nhận biết **An là tiêu đề hàng** và **9 là điểm của An**. Bổ sung tên bảng nếu phù hợp.

### Bài 4: Phát hiện ô bị dịch cột

Một bảng có ba cột: Học viên, Tuần 1, Tuần 2. Dòng của Bình chưa có dữ liệu tuần 1 nhưng đã có `5` ở tuần 2. Hãy sửa:

```html
<tr>
  <th scope="row">Bình</th>
  <td>5</td>
</tr>
```

Giải thích tại sao không nên bỏ hẳn ô tuần 1.

### Bài 5: Đọc tiêu đề nhiều cấp

Cho bảng có `Quý I` trải qua hai cột `Tháng 1` và `Tháng 2`, với hàng `Nhóm A` chứa hai giá trị `5` và `7`. Hãy viết hàng tiêu đề dùng `colspan`, đặt tiêu đề nhóm cột phù hợp, rồi xác định quan hệ của ô `7`.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) và (4) là dữ liệu theo hai chiều, phù hợp với `table`. (2) dùng `ol`. (3) dùng các vùng `nav`/`main` và CSS Grid/Flexbox để dàn trang.

**Bài 2:** Một cách viết:

```html
<table>
  <caption>Số lượng sản phẩm theo tháng</caption>
  <thead>
    <tr>
      <th scope="col">Sản phẩm</th>
      <th scope="col">Tháng 1</th>
      <th scope="col">Tháng 2</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Sổ tay</th><td>10</td><td>12</td></tr>
    <tr><th scope="row">Bút</th><td>8</td><td>9</td></tr>
  </tbody>
</table>
```

**Bài 3:** Thay hàng `td` bôi đậm bằng các `th scope="col"`, thay `td>An</td>` bằng `th scope="row">An</th>` và có thể bổ sung `caption`:

```html
<table>
  <caption>Điểm của học viên</caption>
  <thead>
    <tr>
      <th scope="col">Tên</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">An</th>
      <td>9</td>
    </tr>
  </tbody>
</table>
```

**Bài 4:** Giữ ô trống thông tin nhưng có giải thích:

```html
<tr>
  <th scope="row">Bình</th>
  <td>Chưa có dữ liệu</td>
  <td>5</td>
</tr>
```

Nếu bỏ ô tuần 1, giá trị `5` sẽ đứng trong cột đầu tiên sau tên học viên và bị đọc thành **Tuần 1**, sai dữ kiện ban đầu.

**Bài 5:** Hàng đầu có ô `<th scope="colgroup" colspan="2">Quý I</th>`; hàng thứ hai có hai ô `<th scope="col">Tháng 1</th>` và `<th scope="col">Tháng 2</th>`. Thêm `<th scope="row">Nhóm A</th>` vào hàng dữ liệu. Ô `7` mang nghĩa **Nhóm A – Quý I – Tháng 2**. Khi thiết kế đầy đủ, nhớ cân đối cột tên nhóm và các ô gộp ở những hàng tiêu đề.

</details>

## Ghi nhớ

- **Dùng `table` cho dữ liệu có quan hệ theo hàng và cột**, không phải để dàn trang.
- **`tr` tạo hàng, `th` là ô tiêu đề, `td` là ô dữ liệu**. Một `td` tô đậm vẫn là ô dữ liệu.
- **`caption` đặt tên toàn bảng**, `scope="row"` và `scope="col"` giúp xác định quan hệ giữa tiêu đề và các giá trị.
- **`thead`, `tbody`, `tfoot`** nhóm các hàng; **`rowspan`/`colspan`** thay đổi số ô mà một phần tử trải qua; **`headers`** hữu ích khi phải khai báo quan hệ tiêu đề phức tạp.
- Bảng thích ứng nên giữ cấu trúc HTML thật, có thể cuộn ngang và vẫn đọc được khi CSS/JavaScript gặp lỗi.

Trong **WEB_HTML**, một bảng chất lượng không chỉ là một lưới có viền: **mỗi ô dữ liệu phải có ngữ cảnh rõ ràng từ hàng và cột của nó**. Viết đúng quan hệ ngay trong HTML giúp nội dung dễ hiểu, dễ tiếp cận và bền vững khi giao diện hoặc tài nguyên tải không thuận lợi.
