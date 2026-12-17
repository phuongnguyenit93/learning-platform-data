# `scope` cho tiêu đề hàng, cột và nhóm tương ứng

**Chương:** Bảng dữ liệu  
**Học phần:** WEB_HTML

Một bảng điểm có cột **Chủ đề**, **Lý thuyết** và **Thực hành**. Nếu người học dùng trình đọc màn hình và đi đến ô có giá trị **9**, làm sao biết đó là điểm của **chủ đề nào**, thuộc **cột nào**? Khi bảng còn chia thành các **nhóm hàng** hoặc **nhóm cột**, câu hỏi khó hơn: ô đó thuộc giai đoạn hoặc nhóm nội dung nào?

HTML cung cấp phần tử `<th>` để đánh dấu **ô tiêu đề** và thuộc tính `scope` để xác định **phạm vi các ô dữ liệu mà tiêu đề áp dụng**. Bốn giá trị cần nắm là:

- `scope="col"`: tiêu đề cột.
- `scope="row"`: tiêu đề hàng.
- `scope="colgroup"`: tiêu đề của một **nhóm cột**.
- `scope="rowgroup"`: tiêu đề của một **nhóm hàng**.

Dùng đúng `scope` giúp tạo quan hệ tiêu đề–dữ liệu trong bảng, thay vì chỉ trình bày hàng đầu tiên bằng chữ đậm. Bài học thuộc WEB_HTML: xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận; hiểu cách trình duyệt phân tích bảng thành DOM và giữ được dữ liệu có cấu trúc khi CSS, JavaScript hoặc tài nguyên khác tải chậm hay gặp lỗi.

**Mục tiêu sau bài học**

1. Phân biệt `<th>` với `<td>` và vai trò của `<caption>`.
2. Sử dụng đúng bốn giá trị `scope` cho hàng, cột, nhóm hàng và nhóm cột.
3. Hiểu quan hệ giữa `rowgroup` với `<thead>`, `<tbody>`, `<tfoot>`, giữa `colgroup` với `<colgroup>`, và vai trò của `rowspan`/`colspan`.
4. Tạo bảng có hai lớp tiêu đề, nhiều nhóm dữ liệu, vẫn có ý nghĩa khi bỏ CSS.
5. Biết khi nào `scope` là đủ và khi nào cần liên kết tường minh bằng `id`/`headers`.
6. Kiểm tra DOM, khả năng truy cập bằng bàn phím và công nghệ hỗ trợ.

## 1. Trước khi nói về `scope`: bảng dữ liệu có những gì?

Ví dụ đơn giản:

| Chủ đề | Lý thuyết | Thực hành |
| --- | ---: | ---: |
| Cấu trúc HTML | 8 | 9 |
| Liên kết | 7 | 8 |

Đây là **bảng dữ liệu**, vì thông tin cần được hiểu theo giao điểm giữa hàng và cột. Giá trị **9** có nghĩa là điểm **Thực hành** của **Cấu trúc HTML**. Nếu chỉ ghi ra các con số mà không gắn với tiêu đề hàng/cột, người dùng sẽ khó biết 9 thuộc nội dung nào.

Một phiên bản HTML có cấu trúc:

```html
<table>
  <caption>Kết quả thực hành HTML, thang điểm 10</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Lý thuyết</th>
      <th scope="col">Thực hành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>8</td>
      <td>9</td>
    </tr>
    <tr>
      <th scope="row">Liên kết</th>
      <td>7</td>
      <td>8</td>
    </tr>
  </tbody>
</table>
```

Trong ví dụ:

- `<table>` đánh dấu một bảng dữ liệu.
- `<caption>` đặt **tên/mô tả ngắn cho toàn bảng**.
- `<thead>` nhóm hàng tiêu đề; `<tbody>` nhóm các hàng nội dung.
- `<tr>` biểu diễn một hàng.
- `<th>` biểu diễn ô tiêu đề; `scope` nói ô tiêu đề đó áp dụng theo hướng nào.
- `<td>` biểu diễn ô dữ liệu thông thường.

Khi người đọc đi đến `<td>9</td>`, các tiêu đề liên quan là **Cấu trúc HTML** (hàng) và **Thực hành** (cột). Thuộc tính `scope` làm mối quan hệ này rõ ràng hơn cho thuật toán xác định tiêu đề và công nghệ hỗ trợ.

**Lưu ý:** Số liệu trong bài là **dữ liệu giả định** để học HTML, không phải kết quả kiểm tra thực tế.

## 2. `<th>` khác `<td>` như thế nào?

### 2.1. Ô tiêu đề là vai trò, không chỉ là kiểu chữ

Xem hai cách viết:

```html
<!-- Chỉ làm chữ đậm; không biến ô thành tiêu đề -->
<td><strong>Lý thuyết</strong></td>

<!-- Ô tiêu đề đúng ngữ nghĩa -->
<th scope="col">Lý thuyết</th>
```

`<strong>` có ngữ nghĩa nhấn mạnh mức độ quan trọng, nhưng **không thay thế** vai trò ô tiêu đề trong bảng. Để gắn nhãn cho các ô dữ liệu, dùng `<th>`.

Trình duyệt thường có kiểu mặc định cho `<th>` như chữ đậm và căn giữa. Đó là **cách hiển thị**, không phải cơ sở để xác định một ô có phải tiêu đề hay không. Dù CSS làm `<th>` trông giống `<td>`, ngữ nghĩa của nó vẫn là ô tiêu đề.

### 2.2. `<th>` không nhất thiết ở hàng đầu

Trong một bảng, ô tiêu đề có thể nằm:

- **Ở hàng đầu** để đặt tên cột.
- **Ở cột đầu** để đặt tên từng hàng.
- **Ở những hàng hoặc cột khác** nếu cấu trúc dữ liệu đòi hỏi.
- **Ở vị trí đại diện một nhóm** nhiều hàng hoặc nhiều cột.

Vì vậy, không nên dùng một mẹo đơn giản như “mọi ô hàng đầu đều là `<th>`, còn tất cả ô khác là `<td>`”. Hãy xác định mỗi ô đang là **nhãn cho dữ liệu** hay là **giá trị dữ liệu**.

### 2.3. `<caption>` không phải một ô `<th>`

```html
<table>
  <caption>Điểm đánh giá theo chủ đề</caption>
  ...
</table>
```

`<caption>` mô tả **toàn bảng**, không thay thế các ô tiêu đề của hàng/cột. Một bảng có caption vẫn cần các `<th>` tương ứng nếu dữ liệu cần tiêu đề để hiểu được.

Thông thường mỗi bảng nên có một caption ngắn, chính xác, nhất là khi trang có nhiều bảng tương tự. Không dùng caption chỉ để tạo một dòng tiêu đề trang trí không liên quan đến dữ liệu.

## 3. Thuộc tính `scope` của `<th>`

Cú pháp chung:

```html
<th scope="col">Tên cột</th>
<th scope="row">Tên hàng</th>
```

`scope` là thuộc tính dành cho ô tiêu đề `<th>`. Nó xác định **tập các ô mà tiêu đề này hướng đến**. Không đặt `scope` trên `<td>`, `<tr>` hay `<table>` rồi mong các ô dữ liệu tự có tiêu đề.

### 3.1. Bảng giá trị

| Giá trị | Ý nghĩa | Tình huống thường gặp |
| --- | --- | --- |
| `col` | Tiêu đề cho cột chứa `<th>` | Tên tháng, loại điểm, số lượng |
| `row` | Tiêu đề cho hàng chứa `<th>` | Tên sản phẩm, học viên, chủ đề |
| `colgroup` | Tiêu đề cho nhóm cột mà ô tiêu đề bao phủ | “Giữa kỳ” bao gồm “Lý thuyết” và “Thực hành” |
| `rowgroup` | Tiêu đề cho nhóm hàng tương ứng | “Nền tảng” bao gồm các hàng “Cấu trúc” và “Liên kết” |
| `auto` | Để thuật toán xác định phạm vi dựa trên cấu trúc | Trạng thái mặc định khi không khai báo `scope` hợp lệ |

Đối với phần lớn bảng đơn giản, `row` và `col` là đủ. Khi dữ liệu có **nhóm thật sự**, `rowgroup` và `colgroup` giúp biểu diễn tầng tiêu đề bổ sung.

### 3.2. `scope` không phải thuộc tính Boolean

Không viết:

```html
<!-- Không xác định được hướng tiêu đề một cách tường minh -->
<th scope>Lý thuyết</th>
```

Hãy khai báo đúng một giá trị được hỗ trợ:

```html
<th scope="col">Lý thuyết</th>
```

Tương tự, `scope="rowgroup"` và `scope="colgroup"` là các chuỗi có ý nghĩa cụ thể, không phải tên class CSS và không phải một lệnh làm ô tự mở rộng.

### 3.3. Nếu không ghi `scope` thì sao?

`<th>` vẫn là ô tiêu đề. Trình duyệt có thể dùng thuật toán xác định quan hệ tiêu đề khi `scope` ở trạng thái mặc định (`auto`); công nghệ hỗ trợ cũng có thể suy ra quan hệ trong bảng rất đơn giản.

Tuy nhiên, với một bảng cần dạy rõ ranh giới hàng/cột hoặc có nhóm, khai báo `scope` tường minh giúp **người đọc mã, công cụ và quy trình kiểm thử** xác định ý định dễ hơn. Không nên trông chờ vào kiểu chữ đậm hoặc vào suy luận của mọi trình đọc màn hình.

## 4. `scope="col"`: tiêu đề theo cột

Ví dụ:

```html
<table>
  <caption>Số bài học hoàn thành theo tháng</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Tháng 1</th>
      <th scope="col">Tháng 2</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>12</td>
      <td>15</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>7</td>
      <td>10</td>
    </tr>
  </tbody>
</table>
```

`<th scope="col">Tháng 2</th>` là tiêu đề cho các ô trong cột **Tháng 2**, như **15** ở hàng HTML và **10** ở hàng CSS.

Sơ đồ:

```text
            Chủ đề        Tháng 1          Tháng 2
                              |               |
HTML            12            15           ← các tiêu đề cột áp dụng theo cột
CSS              7            10
```

Hãy hiểu sơ đồ theo đúng HTML: “HTML” và “CSS” là tiêu đề hàng; “Tháng 1” và “Tháng 2” là tiêu đề cột. Với ô **15**, cặp nhãn đúng là **HTML – Tháng 2**.

`scope="col"` **không bắt buộc** chỉ xuất hiện trong `<thead>`; đó là vị trí thường gặp và dễ hiểu. Quyết định dùng `scope` vẫn phải theo phạm vi của ô tiêu đề thật.

## 5. `scope="row"`: tiêu đề theo hàng

Dùng một ô `<th scope="row">` khi nó đặt tên cho các dữ liệu trên cùng một hàng:

```html
<tbody>
  <tr>
    <th scope="row">Cấu trúc HTML</th>
    <td>8</td>
    <td>9</td>
  </tr>
  <tr>
    <th scope="row">Liên kết</th>
    <td>7</td>
    <td>8</td>
  </tr>
</tbody>
```

Trong hàng thứ nhất, “Cấu trúc HTML” là tên của **cả hàng** chứ không phải một điểm số bình thường.

So sánh:

```html
<!-- Chỉ là một ô dữ liệu chữ -->
<td>Cấu trúc HTML</td>

<!-- Là tiêu đề cho dữ liệu của hàng -->
<th scope="row">Cấu trúc HTML</th>
```

Việc dùng `<th scope="row">` đặc biệt hữu ích cho bảng mà mỗi hàng đại diện một đối tượng: một người, một chủ đề, một sản phẩm hoặc một khoảng thời gian.

### 5.1. Không phải mọi ô đầu hàng đều là tiêu đề

Ví dụ bảng liệt kê các dòng log có cột “Mã”, “Thời điểm”, “Nội dung”. Nếu **mã log** là dữ liệu bản thân người dùng cần đọc, ô đầu tiên có thể là `<td>`, không nhất thiết là tiêu đề hàng.

Hãy hỏi: **“Nếu bỏ chữ ở ô này, các ô còn lại trong hàng có mất thông tin định danh quan trọng không?”** Nếu có, đó là dấu hiệu nên dùng `<th scope="row">`. Quyết định cuối cùng dựa trên ý nghĩa dữ liệu, không chỉ vị trí.

## 6. Nhóm hàng và `scope="rowgroup"`

Một bảng có thể chia thành các **nhóm hàng** có ý nghĩa riêng. Ví dụ báo cáo học tập chia nội dung thành hai nhóm:

- **Nền tảng:** Cấu trúc HTML, Liên kết.
- **Thành phần:** Biểu mẫu, Bảng dữ liệu.

Nếu mỗi nhóm có tiêu đề bao quát nhiều hàng, `scope="rowgroup"` thể hiện tiêu đề **thuộc nhóm hàng**, chứ không chỉ một hàng.

### 6.1. Dùng nhiều `<tbody>` để tạo nhóm hàng

```html
<table>
  <caption>Điểm học tập theo nhóm nội dung, thang điểm 10</caption>
  <thead>
    <tr>
      <th scope="col">Nhóm nội dung</th>
      <th scope="col">Chủ đề</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Nền tảng</th>
      <th scope="row">Cấu trúc HTML</th>
      <td>8</td>
    </tr>
    <tr>
      <th scope="row">Liên kết</th>
      <td>7</td>
    </tr>
  </tbody>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Thành phần</th>
      <th scope="row">Biểu mẫu</th>
      <td>9</td>
    </tr>
    <tr>
      <th scope="row">Bảng dữ liệu</th>
      <td>8</td>
    </tr>
  </tbody>
</table>
```

Giải thích:

1. Mỗi `<tbody>` chứa **hai hàng** và tạo một nhóm hàng tương ứng.
2. `th scope="rowgroup"` đánh dấu tiêu đề của toàn nhóm: **Nền tảng** hoặc **Thành phần**.
3. `rowspan="2"` cho biết ô tiêu đề chiếm **hai vị trí hàng** của nhóm trong lưới bảng.
4. Mỗi hàng vẫn có `th scope="row"` riêng: “Cấu trúc HTML”, “Liên kết”, “Biểu mẫu”, “Bảng dữ liệu”.
5. Ô số **7** liên quan đến tiêu đề cột “Điểm”, tiêu đề hàng “Liên kết” và tiêu đề nhóm hàng “Nền tảng”.

### 6.2. `rowspan` và `scope` không đồng nghĩa

Hai thuộc tính làm hai việc khác nhau:

| Thuộc tính | Nhiệm vụ |
| --- | --- |
| `rowspan="2"` | Ảnh hưởng **hình học bảng**: ô chiếm vị trí trải qua hai hàng. |
| `scope="rowgroup"` | Diễn đạt **ngữ nghĩa tiêu đề**: tiêu đề áp dụng cho nhóm hàng. |

Chỉ có `rowspan="2"` không tự khẳng định đây là tiêu đề của nhóm hàng. Chỉ có `scope="rowgroup"` cũng không tự làm ô kéo dài qua hai hàng. Khi muốn một ô tiêu đề nhóm hiển thị trải qua toàn nhóm, hai thuộc tính thường **được dùng cùng nhau**, như trong ví dụ.

### 6.3. Có phải lúc nào cũng cần nhiều `<tbody>`?

Không. Nếu bảng chỉ có một tập hàng không chia nhóm, một `<tbody>` là đủ. Chia nhiều `<tbody>` có ích khi các nhóm hàng là **một phần ý nghĩa của dữ liệu**.

Không dùng nhiều `<tbody>` chỉ để tạo những khoảng cách CSS tùy ý. Nếu đang tạo nhóm theo chủ đề, cần có tiêu đề nhóm và mối quan hệ ô rõ ràng.

Ngoài `<tbody>`, `<thead>` và `<tfoot>` cũng là các **nhóm hàng** trong cấu trúc bảng. Tuy nhiên, `scope="rowgroup"` thường được minh họa dễ nhất với các nhóm dữ liệu `<tbody>` được đặt tên riêng.

### 6.4. Giữ `rowspan` trong đúng phạm vi nhóm

Không nên dùng một ô tiêu đề nhóm với `rowspan` đi qua các `<tbody>` có nghĩa khác nhau. Mô hình bảng HTML không dành để một ô bao phủ tùy tiện nhiều nhóm hàng độc lập; nó có thể làm hỏng lưới ô hoặc quan hệ tiêu đề.

Hãy đảm bảo số hàng được bao phủ nằm **trong nhóm hàng thích hợp**. Trong ví dụ, “Nền tảng” bao phủ đúng hai hàng của `<tbody>` thứ nhất, không bao phủ hàng “Biểu mẫu” của `<tbody>` thứ hai.

## 7. Nhóm cột và `scope="colgroup"`

Nhóm cột dùng khi nhiều cột cùng thuộc một khái niệm cấp cao hơn. Ví dụ bảng kết quả có:

- **Bài kiểm tra 1**, gồm **Lý thuyết** và **Thực hành**.
- **Bài kiểm tra 2**, cũng gồm **Lý thuyết** và **Thực hành**.

“Bài kiểm tra 1” và “Bài kiểm tra 2” là hai **tiêu đề nhóm cột**. Các tên “Lý thuyết” và “Thực hành” bên dưới là **tiêu đề cột thành viên**.

### 7.1. `<colgroup>` xác định ranh giới các nhóm cột

```html
<table>
  <caption>Điểm theo hai bài kiểm tra</caption>

  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>

  <thead>
    <tr>
      <th scope="col" rowspan="2">Chủ đề</th>
      <th scope="colgroup" colspan="2">Bài kiểm tra 1</th>
      <th scope="colgroup" colspan="2">Bài kiểm tra 2</th>
    </tr>
    <tr>
      <th scope="col">Lý thuyết</th>
      <th scope="col">Thực hành</th>
      <th scope="col">Lý thuyết</th>
      <th scope="col">Thực hành</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>8</td><td>9</td><td>9</td><td>10</td>
    </tr>
    <tr>
      <th scope="row">Liên kết</th>
      <td>7</td><td>8</td><td>8</td><td>9</td>
    </tr>
  </tbody>
</table>
```

**Đếm cột:** bảng có **5 cột**. `<colgroup span="1">` là cột “Chủ đề”; hai `<colgroup span="2">` tiếp theo lần lượt chứa hai cột điểm của bài kiểm tra 1 và hai cột điểm của bài kiểm tra 2. Tổng `1 + 2 + 2 = 5` khớp lưới dữ liệu.

`<th scope="colgroup" colspan="2">Bài kiểm tra 1</th>` có hai ý nghĩa:

- `colspan="2"`: ô tiêu đề chiếm **hai cột trên lưới bảng**.
- `scope="colgroup"`: ô ấy là **tiêu đề của một nhóm cột**.

`<th scope="col">Lý thuyết</th>` dưới nó chỉ là tiêu đề của **một cột con**. Với điểm **9** trong cột thực hành của bài kiểm tra 1 ở hàng Cấu trúc HTML, người đọc cần hiểu cả ba cấp: **Cấu trúc HTML → Bài kiểm tra 1 → Thực hành**.

### 7.2. `<colgroup>` khác `<th scope="colgroup">`

| Thành phần | Ý nghĩa |
| --- | --- |
| `<colgroup span="2">` | Xác định **nhóm gồm hai cột** trong cấu trúc bảng. |
| `<th scope="colgroup" colspan="2">` | Cung cấp **nhãn tiêu đề** cho một nhóm cột tương ứng. |
| `<th scope="col">` | Cung cấp tiêu đề cho từng cột con. |

**`<colgroup>` không tự hiển thị chữ “Bài kiểm tra 1”**, cũng không tự gán nhãn cho các ô. Ngược lại, chỉ viết `<th colspan="2">Bài kiểm tra 1</th>` mà không thiết kế ranh giới nhóm cột hợp lý **không làm rõ tất cả ngữ nghĩa `colgroup`**.

Viết `<colgroup>` phù hợp và đặt `scope="colgroup"` trên ô `<th>` tương ứng là cách làm có ý định rõ ràng.

### 7.3. Thứ tự và `span` phải khớp lưới

Các `<colgroup>` được khai báo trước các nhóm hàng như `<thead>` và `<tbody>`. Số cột mà chúng đại diện cần khớp với số cột thực của bảng và vị trí các ô tiêu đề:

```text
Cột 1       | Cột 2       Cột 3        | Cột 4       Cột 5
Chủ đề      | Bài kiểm tra 1           | Bài kiểm tra 2
            | Lý thuyết   Thực hành    | Lý thuyết   Thực hành
```

Nếu đặt `<colgroup span="3">` cho “Bài kiểm tra 1” nhưng thực tế chỉ có hai cột con, hoặc đặt tiêu đề `colgroup` lệch vị trí, ý nghĩa nhóm sẽ sai dù CSS có thể khiến bảng trông đẹp.

Khi dùng thuộc tính `span` trên `<colgroup>`, không đồng thời khai báo các `<col>` con tùy ý theo mô hình khác. Một dạng tương đương khi cần mô tả cột riêng là dùng các `<col>` bên trong `<colgroup>`:

```html
<colgroup>
  <col>
  <col>
</colgroup>
```

Ví dụ đó tạo nhóm hai cột; sử dụng **một trong hai cách xác định số cột** cho từng nhóm, thay vì pha trộn không kiểm soát.

### 7.4. Không phải mọi bảng có `colspan` đều cần `colgroup`

`colspan` chỉ nói một ô **chiếm nhiều cột**. Một ô tiêu đề gộp cột có thể phục vụ bố cục hoặc tiêu đề đa cấp; hãy xác định xem có **nhóm cột mang ý nghĩa thực sự** hay không.

Nếu bảng chỉ có ba cột “Tên”, “Số lượng”, “Giá”, không cần tạo `<colgroup>` và `scope="colgroup"` phức tạp. Dùng `scope="col"` là đủ.

## 8. Ví dụ hoàn chỉnh: nhóm hàng và nhóm cột cùng lúc

Đây là ví dụ tổng hợp để thấy **cả bốn giá trị** `scope` hoạt động trong một bảng. Số liệu đều là giả định, tính theo thang điểm 10.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bảng kết quả học HTML theo nhóm</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 70rem;
      margin: 2rem auto;
      padding: 0 1rem;
    }

    .bang-cuon {
      max-width: 100%;
      overflow-x: auto;
    }

    table {
      border-collapse: collapse;
      width: 100%;
      min-width: 45rem;
    }

    caption {
      font-weight: 700;
      text-align: left;
      margin-bottom: 0.5rem;
    }

    th, td {
      border: 1px solid #888;
      padding: 0.5rem;
      text-align: left;
    }

    thead th {
      background: #eee;
    }
  </style>
</head>
<body>
  <main>
    <h1>Kết quả học tập HTML</h1>

    <p>
      Bảng minh họa điểm của bốn chủ đề, chia theo nhóm nội dung
      và theo hai lần kiểm tra. Mỗi lần kiểm tra có hai cột điểm.
    </p>

    <div class="bang-cuon" role="region" aria-label="Bảng điểm có thể cuộn ngang" tabindex="0">
      <table id="bang-ket-qua">
        <caption>Kết quả theo nhóm nội dung và bài kiểm tra, thang điểm 10</caption>

        <colgroup span="1"></colgroup>
        <colgroup span="1"></colgroup>
        <colgroup span="2"></colgroup>
        <colgroup span="2"></colgroup>

        <thead>
          <tr>
            <th scope="col" rowspan="2">Nhóm nội dung</th>
            <th scope="col" rowspan="2">Chủ đề</th>
            <th scope="colgroup" colspan="2">Bài kiểm tra 1</th>
            <th scope="colgroup" colspan="2">Bài kiểm tra 2</th>
          </tr>
          <tr>
            <th scope="col">Lý thuyết</th>
            <th scope="col">Thực hành</th>
            <th scope="col">Lý thuyết</th>
            <th scope="col">Thực hành</th>
          </tr>
        </thead>

        <tbody>
          <tr>
            <th scope="rowgroup" rowspan="2">Nền tảng</th>
            <th scope="row">Cấu trúc HTML</th>
            <td>8</td><td>9</td><td>9</td><td>9</td>
          </tr>
          <tr>
            <th scope="row">Liên kết</th>
            <td>7</td><td>8</td><td>8</td><td>9</td>
          </tr>
        </tbody>

        <tbody>
          <tr>
            <th scope="rowgroup" rowspan="2">Thành phần</th>
            <th scope="row">Biểu mẫu</th>
            <td>8</td><td>8</td><td>9</td><td>10</td>
          </tr>
          <tr>
            <th scope="row">Bảng dữ liệu</th>
            <td>7</td><td>9</td><td>8</td><td>9</td>
          </tr>
        </tbody>
      </table>
    </div>

    <p>
      Các nhóm hàng là Nền tảng và Thành phần.
      Các nhóm cột là Bài kiểm tra 1 và Bài kiểm tra 2.
    </p>
  </main>
</body>
</html>
```

### 8.1. Đếm sáu cột

Bảng này có sáu cột theo thứ tự:

1. Nhóm nội dung.
2. Chủ đề.
3. Bài kiểm tra 1 – Lý thuyết.
4. Bài kiểm tra 1 – Thực hành.
5. Bài kiểm tra 2 – Lý thuyết.
6. Bài kiểm tra 2 – Thực hành.

Phần `<colgroup>` khai báo `1 + 1 + 2 + 2 = 6` cột, khớp với lưới tiêu đề và dữ liệu. Các ô tiêu đề “Bài kiểm tra 1” và “Bài kiểm tra 2” có `colspan="2"` tương ứng với hai nhóm cột cuối.

### 8.2. Đếm các nhóm hàng

Có hai `<tbody>`:

- `<tbody>` đầu: “Nền tảng”, với hai hàng Cấu trúc HTML và Liên kết.
- `<tbody>` sau: “Thành phần”, với hai hàng Biểu mẫu và Bảng dữ liệu.

Mỗi ô tiêu đề nhóm có `scope="rowgroup"` và `rowspan="2"`, đúng số hàng của nhóm. Các tiêu đề chủ đề vẫn dùng `scope="row"`.

### 8.3. Phân tích một ô cụ thể

Lấy ô **10** ở hàng **Biểu mẫu**, cột **Thực hành** của **Bài kiểm tra 2**.

Các thông tin cần kết hợp:

```text
Nhóm hàng       = Thành phần
Hàng            = Biểu mẫu
Nhóm cột        = Bài kiểm tra 2
Cột trong nhóm  = Thực hành
Dữ liệu         = 10
```

Đây là lý do cần phân biệt hai tầng tiêu đề:

- “Biểu mẫu” (`scope="row"`) không thay thế “Thành phần” (`scope="rowgroup"`).
- “Thực hành” (`scope="col"`) không thay thế “Bài kiểm tra 2” (`scope="colgroup"`).

Một trình đọc màn hình có thể dùng quan hệ tiêu đề để cung cấp thêm ngữ cảnh khi duyệt ô. **Cách và thứ tự đọc cụ thể có thể khác** theo trình duyệt, công nghệ hỗ trợ và chế độ duyệt bảng, vì vậy cần kiểm thử thay vì khẳng định mọi môi trường đọc đúng cùng một câu.

### 8.4. Tại sao có vùng cuộn ngang?

Bảng sáu cột có thể rộng hơn màn hình điện thoại. Ví dụ bao nó trong một vùng `overflow-x: auto` để **giữ nguyên cấu trúc bảng** và cho phép cuộn ngang, thay vì đổi dữ liệu thành các hộp `<div>` không còn quan hệ ô.

`role="region"`, `aria-label` và `tabindex="0"` trong ví dụ dành cho **vùng cuộn có mục đích rõ**, giúp người dùng bàn phím có thể focus vào vùng để cuộn trong môi trường hỗ trợ. Không nên tự động đặt một vùng có thể focus và một landmark mới quanh **mọi** bảng ngắn không cần cuộn; điều đó tạo thêm điểm dừng và landmark không cần thiết.

Dù CSS không tải, trình duyệt vẫn hiển thị một bảng HTML có `<caption>`, `<th>` và các nhóm cấu trúc; dữ liệu chính không phụ thuộc JavaScript.

## 9. Đọc lưới ô: `rowspan`, `colspan` và tên nhóm

`scope` và hình học bảng cần phù hợp nhau.

### 9.1. `colspan` không tự tạo nhãn cột

```html
<th colspan="2">Bài kiểm tra 1</th>
```

Ô này chiếm hai cột trong lưới, nhưng chưa diễn đạt **tường minh** đây là tiêu đề nhóm. Khi nhóm cột có cấu trúc thật, thêm:

```html
<th scope="colgroup" colspan="2">Bài kiểm tra 1</th>
```

và bảo đảm các `<colgroup>` tương ứng được tổ chức chính xác.

### 9.2. `rowspan` không tự tạo nhãn nhóm hàng

```html
<th rowspan="2">Nền tảng</th>
```

Ô chiếm hai hàng. Nếu nó đang đặt tên cho **toàn bộ nhóm hàng**, hãy dùng:

```html
<th scope="rowgroup" rowspan="2">Nền tảng</th>
```

và đặt nó trong `<tbody>` gồm những hàng mà nhóm ấy bao quát.

### 9.3. Số cột phải khớp trong các hàng

Một ô có `colspan="2"` chiếm hai vị trí cột. Một ô có `rowspan="2"` chiếm vị trí tương ứng trong hàng kế tiếp. Khi đếm số ô từng hàng, phải **tính cả các vị trí đã bị ô trải qua chiếm**.

Ví dụ ở mục 8: hàng đầu của `<tbody>` có hai `<th>` (nhóm và tên hàng) rồi bốn `<td>`. Hàng kế tiếp chỉ cần một `<th>` (tên hàng) rồi bốn `<td>`, vì vị trí cột nhóm đã được ô `rowspan="2"` của hàng trước chiếm.

Nếu thêm một `<td>` ở đầu hàng thứ hai, các cột sẽ bị lệch và dữ liệu có thể gắn sai tiêu đề dù nhìn bằng CSS đôi khi khó nhận biết.

## 10. Khi nào cần `id` và `headers`?

Với phần lớn bảng có lưới đều, `scope="row"` và `scope="col"` là đủ. Khi nhóm phức tạp nhưng có cấu trúc rõ, có thể dùng `rowgroup`/`colgroup` như các ví dụ trên.

Một số bảng phức tạp có **quan hệ tiêu đề không thể diễn đạt rõ chỉ bằng hướng hàng/cột**. Khi đó, HTML cho phép khai báo liên kết tiêu đề tường minh: đặt `id` trên các ô `<th>` và dùng `headers` trên ô dữ liệu `<td>`.

### 10.1. Ví dụ liên kết tiêu đề tường minh

```html
<table>
  <caption>Điểm HTML của hai học viên</caption>
  <thead>
    <tr>
      <th id="cot-hoc-vien" scope="col">Học viên</th>
      <th id="cot-ly-thuyet" scope="col">Lý thuyết</th>
      <th id="cot-thuc-hanh" scope="col">Thực hành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th id="hang-an" scope="row">An</th>
      <td headers="hang-an cot-ly-thuyet">8</td>
      <td headers="hang-an cot-thuc-hanh">9</td>
    </tr>
    <tr>
      <th id="hang-binh" scope="row">Bình</th>
      <td headers="hang-binh cot-ly-thuyet">7</td>
      <td headers="hang-binh cot-thuc-hanh">8</td>
    </tr>
  </tbody>
</table>
```

Trong ví dụ này, `headers="hang-an cot-thuc-hanh"` nói ô **9** liên quan đến hai ô tiêu đề có `id` tương ứng: **An** và **Thực hành**.

**Không cần áp dụng cả `scope` và `headers` cho mọi bảng đơn giản.** Ví dụ chỉ minh họa cơ chế; bảng này hoàn toàn có thể chỉ dùng `scope`. Việc thêm nhiều mã `id`/`headers` bằng tay làm tăng nguy cơ liên kết sai khi chỉnh sửa bảng.

### 10.2. Cần kiểm tra điều gì khi dùng `headers`?

1. Các `id` được tham chiếu phải **tồn tại** và duy nhất trong tài liệu.
2. Các giá trị trong `headers` là **danh sách token cách nhau bằng khoảng trắng**, không phải URL fragment với dấu `#`.
3. Mỗi token phải trỏ đến **ô tiêu đề có ý nghĩa thực sự** cho ô dữ liệu đó.
4. Sau khi thêm, bỏ hoặc sắp xếp cột/hàng, cập nhật những liên kết bị ảnh hưởng.
5. Kiểm thử bằng công nghệ hỗ trợ vì bảng phức tạp có thể làm thuật toán liên kết tiêu đề khó suy đoán.

Ví dụ **sai**:

```html
<td headers="#hang-an #cot-thuc-hanh">9</td>
```

`headers` không dùng dấu `#`. Giá trị đúng:

```html
<td headers="hang-an cot-thuc-hanh">9</td>
```

### 10.3. Có thể tham chiếu cả nhóm

Với một bảng nhóm thật phức tạp, tác giả có thể đặt `id` trên tiêu đề nhóm hàng, tiêu đề hàng, tiêu đề nhóm cột và tiêu đề cột, sau đó khai báo các tiêu đề liên quan trên ô dữ liệu.

Ví dụ ý tưởng:

```html
<th id="nhom-nen-tang" scope="rowgroup" rowspan="2">Nền tảng</th>
<th id="hang-cau-truc" scope="row">Cấu trúc HTML</th>
```

Ở hàng tiêu đề cột tương ứng:

```html
<th id="dot-1" scope="colgroup" colspan="2">Bài kiểm tra 1</th>
<th id="dot-1-ly-thuyet" scope="col">Lý thuyết</th>
```

Một ô dữ liệu thuộc đúng các tiêu đề đó có thể được khai báo:

```html
<td headers="nhom-nen-tang hang-cau-truc dot-1 dot-1-ly-thuyet">8</td>
```

Các đoạn rời ở trên **minh họa mối quan hệ**, không phải một bảng HTML hoàn chỉnh để sao chép nguyên văn. Khi triển khai, các `<th>` phải nằm trong những `<tr>` thực sự của cùng một `<table>`, với `<tbody>` và `<colgroup>` nhất quán.

Nếu cần liên kết tường minh cho toàn bộ bảng, phải lập một ma trận các ô/tiêu đề rồi kiểm tra đầy đủ; không nên chỉ “chữa” một vài ô khi phần còn lại vẫn mơ hồ.

## 11. Khả năng tiếp cận: mục tiêu thật của `scope`

`scope` không làm bảng đẹp hơn theo nghĩa thị giác. Nó cung cấp **dữ liệu ngữ nghĩa** để người dùng và công cụ hiểu quan hệ giữa các ô.

### 11.1. Điều hướng bảng bằng trình đọc màn hình

Người dùng công nghệ hỗ trợ có thể chuyển qua các ô trong bảng. Thông tin tiêu đề hàng/cột giúp người dùng hiểu một giá trị riêng lẻ mà không cần nhìn toàn lưới.

Ví dụ tại ô **9** trong bảng đơn giản:

- Tên hàng: **Cấu trúc HTML**.
- Tên cột: **Thực hành**.
- Giá trị: **9**.

Trong bảng nhóm, người dùng có thể cần cả **nhóm hàng** và **nhóm cột** để hiểu một ô. Đó là lý do thiết kế ngữ nghĩa quan trọng hơn việc chỉ tô nền màu để phân tách nhóm.

Không bảo đảm trình đọc màn hình nào cũng công bố tất cả tiêu đề với cùng thứ tự hoặc cách phát âm. Hãy kiểm thử thực tế trên những tổ hợp trình duyệt và công nghệ hỗ trợ mà dự án hướng đến.

### 11.2. Màu sắc hoặc đường viền không thay thế tiêu đề

Ví dụ:

```html
<td class="chu-de">Cấu trúc HTML</td>
```

Nếu CSS làm `.chu-de` có nền xám và chữ đậm, nó vẫn là **ô dữ liệu**, không tự trở thành tiêu đề hàng. Nên dùng:

```html
<th scope="row">Cấu trúc HTML</th>
```

CSS sau đó có thể tạo kiểu cho `<th>` mà không cần bịa ra ngữ nghĩa.

### 11.3. Tránh dùng bảng để bố cục trang

Không dùng `<table>` chỉ để đặt thanh menu bên trái, nội dung bên phải, hoặc xếp các nút theo cột. Bảng dữ liệu nên biểu diễn thông tin có **quan hệ hàng và cột thật**. Các bố cục giao diện nên dùng CSS layout với những phần tử HTML ngữ nghĩa phù hợp.

### 11.4. Giữ tiêu đề và nội dung ngắn gọn, rõ nghĩa

Thay vì đặt tiêu đề cột là “A”, “B”, “C” rồi yêu cầu người đọc nhớ chú giải, hãy dùng nhãn cụ thể: “Lý thuyết”, “Thực hành”, “Tổng điểm” nếu phù hợp.

Nếu tiêu đề dài, có thể cân nhắc văn bản ngắn có nghĩa và phần giải thích trong caption hoặc nội dung gần bảng. Không nên cắt tiêu đề chỉ vì ô nhìn quá hẹp; vấn đề hiển thị nên được giải quyết bằng bố cục và khả năng cuộn.

## 12. Bảng dữ liệu khi CSS/JavaScript tải chậm

Một bảng HTML có `<caption>`, `<th scope>` và các nhóm hợp lệ vẫn giữ được **cấu trúc dữ liệu cơ bản** dù stylesheet chưa tải.

```html
<table>
  <caption>Ví dụ không phụ thuộc JavaScript</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Số bài</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>12</td>
    </tr>
  </tbody>
</table>
```

Không cần JavaScript để biến ô “Số bài” thành tiêu đề cột. Trình duyệt phân tích các phần tử thành DOM, nơi những quan hệ bảng có thể được công nghệ hỗ trợ sử dụng.

### 12.1. Trên màn hình hẹp

Nếu bảng rộng, nên ưu tiên giữ ngữ nghĩa bảng và cung cấp **cuộn ngang** hoặc một cách trình bày thay thế vẫn bảo toàn tiêu đề:

```html
<div class="bang-cuon" role="region" aria-label="Bảng dữ liệu cuộn ngang" tabindex="0">
  <table>
    <caption>Điểm thực hành HTML</caption>
    ...
  </table>
</div>
```

```css
.bang-cuon {
  max-width: 100%;
  overflow-x: auto;
}
```

Vùng có thể focus hữu ích **khi thực sự cần cuộn bằng bàn phím**, nhưng tạo một điểm dừng Tab mới; cần kiểm tra trải nghiệm và chỉ dùng khi có ích. Đừng đặt `role="region"` tùy tiện quanh mọi bảng.

### 12.2. Chuyển bảng thành card cần cẩn trọng

Một giao diện mobile có thể hiển thị mỗi hàng dưới dạng card. Nếu chỉ dùng CSS `display: block` cho các ô hoặc ẩn tiêu đề để “bảng thành card”, người dùng có thể mất quan hệ tiêu đề–dữ liệu, hoặc thứ tự đọc trở nên khó theo dõi.

Nếu muốn thay đổi hoàn toàn mô hình giao diện, hãy bảo đảm **tên trường xuất hiện rõ bên mỗi giá trị** và kiểm thử công nghệ hỗ trợ. Khi không có yêu cầu đặc biệt, bảng có cuộn ngang thường đơn giản và giữ ngữ nghĩa tốt hơn.

### 12.3. Dữ liệu cập nhật bằng JavaScript

Nếu JavaScript thêm hàng, thay điểm hoặc đổi thứ tự, phải bảo đảm:

- Hàng mới được thêm vào đúng `<tbody>` hoặc nhóm hàng phù hợp.
- `rowspan`, `colspan` và `<colgroup>` vẫn phản ánh đúng lưới sau cập nhật.
- Mọi `id`/`headers` vẫn chính xác nếu dùng liên kết tường minh.
- Người dùng được thông báo về thay đổi quan trọng theo ngữ cảnh, không chỉ thấy màu ô đổi.
- Nếu chức năng quan trọng cần hoạt động khi JS lỗi, máy chủ có thể trả về **bảng HTML ban đầu có dữ liệu đủ dùng** thay vì một khung trống đợi script.

## 13. Quan sát và kiểm thử bằng DevTools

### 13.1. Kiểm tra các ô `<th>` và thuộc tính `scope`

Mở bảng ví dụ mục 8, rồi chạy:

```js
const bang = document.querySelector("#bang-ket-qua");

const danhSachTieuDe = [...bang.querySelectorAll("th")].map((th) => ({
  noiDung: th.textContent.trim(),
  scope: th.getAttribute("scope"),
  rowSpan: th.rowSpan,
  colSpan: th.colSpan
}));

console.table(danhSachTieuDe);
```

Trong bảng ví dụ, bạn sẽ thấy các giá trị `col`, `row`, `colgroup`, `rowgroup`. `rowSpan` và `colSpan` là thông tin hình học; `scope` là hướng liên kết ngữ nghĩa.

### 13.2. Đếm nhóm hàng và nhóm cột

```js
const bang = document.querySelector("#bang-ket-qua");

console.log("Số tbody:", bang.tBodies.length); // 2
console.log(
  "Số colgroup:",
  bang.querySelectorAll(":scope > colgroup").length
); // 4
```

Kết quả `2` và `4` chỉ đúng với **ví dụ mục 8**. `tbody` và `colgroup` không phải số lượng ô dữ liệu: chúng là các vùng nhóm trong cấu trúc bảng.

### 13.3. Phát hiện tiêu đề không khai báo `scope`

```js
const bang = document.querySelector("#bang-ket-qua");

const thKhongScope = [
  ...bang.querySelectorAll("th:not([scope])")
];

console.log("Tiêu đề thiếu scope:", thKhongScope.length);
```

Kết quả mong đợi là `0` trong bảng ví dụ. Tuy nhiên, **không phải mọi `<th>` không có `scope` đều là HTML sai**; đây là kiểm tra theo **quy ước của bài học** muốn dùng phạm vi tường minh. Không nên dùng số `0` như bằng chứng tuyệt đối rằng mọi quan hệ tiêu đề đã đúng.

### 13.4. Kiểm tra cây tiếp cận và trình đọc màn hình

Dùng DevTools → Elements và bảng Accessibility nếu trình duyệt có hỗ trợ:

1. Xác nhận các ô tên cột/hàng là `<th>`, không phải `<td>` được CSS làm đậm.
2. Xem bảng có caption đúng không.
3. Kiểm tra trình duyệt nhận các vùng nhóm hàng/cột như mong muốn hay không.
4. Dùng trình đọc màn hình để duyệt một ô ở nhóm “Nền tảng” và một ô ở nhóm “Thành phần”.
5. Thử các ô ở “Bài kiểm tra 1” và “Bài kiểm tra 2”, vì các nhãn con “Lý thuyết”, “Thực hành” lặp lại.
6. Nếu quan hệ tiêu đề bị thiếu hoặc mơ hồ, kiểm tra lại lưới, nhóm và cân nhắc `id`/`headers`.

Không dùng `element.getAttribute("role")` để kết luận ô `<th>` không có vai trò bảng khi không thấy thuộc tính ARIA tường minh. HTML có thể có **ngữ nghĩa ngầm định** trong cây tiếp cận.

### 13.5. Kiểm tra khi không có CSS

Tạm tắt CSS và đọc bảng theo thứ tự văn bản/DOM. Nếu ý nghĩa của bảng chỉ dựa vào tô màu một nhóm, hoặc nếu nhóm hàng không có tên thật trong `<th>`, thiết kế đang thiếu cấu trúc ngữ nghĩa.

## 14. Các lỗi phổ biến và cách sửa

| Cách làm | Vấn đề | Cách sửa |
| --- | --- | --- |
| Dùng `<td><b>Tháng 1</b></td>` làm tiêu đề cột | Chỉ thay cách hiển thị. | Dùng `<th scope="col">Tháng 1</th>`. |
| Đặt `scope="col"` lên `<td>` | `scope` không dành để biến ô dữ liệu thành tiêu đề. | Chọn `<th>` nếu đó là ô tiêu đề. |
| Mọi `<th>` đều `scope="col"` kể cả tên hàng | Hướng liên kết sai. | Dùng `scope="row"` cho tên hàng. |
| Viết `<th scope>` | Không khai báo phạm vi cụ thể. | Chọn `row`, `col`, `rowgroup` hoặc `colgroup`. |
| Dùng `scope="rowgroup"` cho ô chỉ nhãn một hàng | Gắn nhãn rộng hơn ý nghĩa thật. | Dùng `scope="row"` nếu chỉ là hàng hiện tại. |
| Dùng `scope="colgroup"` cho cột đơn bình thường | Tạo ngữ nghĩa nhóm không cần thiết. | Dùng `scope="col"`. |
| Nghĩ `rowspan="2"` đồng nghĩa `scope="rowgroup"` | Hình học ô không tự định nghĩa nhãn nhóm. | Dùng cả hai khi cần, với nhóm hàng đúng. |
| Nghĩ `colspan="2"` đồng nghĩa `scope="colgroup"` | Ô trải cột không tự xác lập ranh giới nhóm. | Thiết kế `<colgroup>` và tiêu đề nhóm hợp lý. |
| Khai báo `<colgroup>` lệch số cột thực | Nhóm cột và tiêu đề không khớp dữ liệu. | Đếm cột, tính cả `colspan`/`rowspan`. |
| `rowspan` tràn qua ranh giới `<tbody>` | Làm rối lưới và phạm vi nhóm hàng. | Giữ các ô trải hàng trong nhóm thích hợp. |
| Dùng `<caption>` thay cho tên các cột | Người đọc không biết dữ liệu từng ô thuộc cột nào. | Caption đặt tên bảng; `<th>` đặt tên hàng/cột. |
| `headers="#id"` | Sai cú pháp token tham chiếu tiêu đề. | Dùng `headers="id"` không có `#`. |
| `headers` trỏ tới `id` không tồn tại | Mất liên kết tiêu đề tường minh. | Đồng bộ mọi `id`/`headers`. |
| Chuyển bảng thành `<div>` chỉ để responsive | Có thể mất ngữ nghĩa hàng–cột. | Giữ bảng và cung cấp cuộn ngang khi phù hợp. |
| Chỉ kiểm tra hình thức trong trình duyệt | Bỏ sót quan hệ tiêu đề hoặc lỗi bàn phím. | Kiểm tra DOM, cây tiếp cận và trình đọc màn hình. |

## 15. Bài tập thực hành

### Bài 1 — Chọn `scope="row"` và `scope="col"`

Cho bảng HTML chưa có `scope`:

```html
<table>
  <caption>Số bài hoàn thành</caption>
  <thead>
    <tr>
      <th>Chủ đề</th>
      <th>Tuần 1</th>
      <th>Tuần 2</th>
    </tr>
  </thead>
  <tbody>
    <tr><th>HTML</th><td>5</td><td>7</td></tr>
    <tr><th>CSS</th><td>3</td><td>4</td></tr>
  </tbody>
</table>
```

Hãy bổ sung `scope` cho các `<th>`, giải thích hai tiêu đề áp dụng cho ô **7** là gì.

### Bài 2 — Nhóm hàng

Một bảng có hai nhóm nội dung:

- **Kiến thức cơ bản:** “Cấu trúc”, “Liên kết”.
- **Thành phần giao diện:** “Biểu mẫu”, “Bảng”.

Mỗi chủ đề có một điểm số. Hãy dùng **hai `<tbody>`**, `scope="rowgroup"` cho tên nhóm và `scope="row"` cho tên chủ đề. Khi nhóm có hai hàng, hãy làm ô tên nhóm trải đúng hai hàng.

### Bài 3 — Nhóm cột

Bảng có cột đầu là “Chủ đề”, sau đó là:

- **Đợt A:** “Lý thuyết”, “Thực hành”.
- **Đợt B:** “Lý thuyết”, “Thực hành”.

Hãy dùng `<colgroup>` để xác định nhóm cột, `scope="colgroup"` cho tên hai đợt, `scope="col"` cho các cột con. Ít nhất một hàng dữ liệu phải có đủ bốn giá trị.

### Bài 4 — Phân tích bảng tổng hợp

Trong bảng mục 8, hãy xác định tất cả tiêu đề liên quan đến ô có điểm **10** của chủ đề **Biểu mẫu**. Vì sao chỉ dùng `scope="col"` trên ô “Thực hành” chưa truyền đạt đầy đủ ngữ cảnh?

### Bài 5 — Sửa lưới bị lệch

```html
<tbody>
  <tr>
    <th scope="rowgroup" rowspan="2">Nền tảng</th>
    <th scope="row">Cấu trúc</th>
    <td>8</td>
  </tr>
  <tr>
    <td>Giá trị thừa</td>
    <th scope="row">Liên kết</th>
    <td>9</td>
  </tr>
</tbody>
```

Giả sử bảng chỉ có ba cột “Nhóm”, “Chủ đề”, “Điểm”. Hãy chỉ ra ô gây lệch lưới và sửa hàng thứ hai.

### Bài 6 — Khi nào dùng `headers`?

Một bảng có tiêu đề cột `id="cot-diem"` và tiêu đề hàng `id="hang-html"`. Hãy viết một `<td>` giá trị `9` tham chiếu cả hai tiêu đề. Nêu lý do tại sao trong bảng đơn giản vẫn nên ưu tiên `scope` thay vì gắn thủ công `headers` cho mọi ô.

### Bài 7 — Kiểm tra bằng DevTools

Viết đoạn JavaScript đọc tất cả `<th>` của bảng `id="bang-ket-qua"` và in ra **văn bản tiêu đề**, **giá trị `scope`**, **`rowSpan`** và **`colSpan`**. Dự đoán số `<tbody>` trong ví dụ tổng hợp mục 8.

---

## 16. Đáp án tự đối chiếu

### Đáp án bài 1

```html
<table>
  <caption>Số bài hoàn thành</caption>
  <thead>
    <tr>
      <th scope="col">Chủ đề</th>
      <th scope="col">Tuần 1</th>
      <th scope="col">Tuần 2</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>5</td>
      <td>7</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>3</td>
      <td>4</td>
    </tr>
  </tbody>
</table>
```

Ô **7** gắn với **HTML** (`scope="row"`) và **Tuần 2** (`scope="col"`).

### Đáp án bài 2

```html
<table>
  <caption>Điểm theo nhóm chủ đề, thang điểm 10</caption>
  <thead>
    <tr>
      <th scope="col">Nhóm</th>
      <th scope="col">Chủ đề</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Kiến thức cơ bản</th>
      <th scope="row">Cấu trúc</th>
      <td>8</td>
    </tr>
    <tr>
      <th scope="row">Liên kết</th>
      <td>7</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Thành phần giao diện</th>
      <th scope="row">Biểu mẫu</th>
      <td>9</td>
    </tr>
    <tr>
      <th scope="row">Bảng</th>
      <td>8</td>
    </tr>
  </tbody>
</table>
```

Hai `<tbody>` là hai nhóm hàng. Tên nhóm dùng `scope="rowgroup"`, tên từng chủ đề dùng `scope="row"`, còn `rowspan="2"` làm ô nhóm trải qua hai hàng.

### Đáp án bài 3

```html
<table>
  <caption>Kết quả của hai đợt đánh giá</caption>
  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>

  <thead>
    <tr>
      <th scope="col" rowspan="2">Chủ đề</th>
      <th scope="colgroup" colspan="2">Đợt A</th>
      <th scope="colgroup" colspan="2">Đợt B</th>
    </tr>
    <tr>
      <th scope="col">Lý thuyết</th>
      <th scope="col">Thực hành</th>
      <th scope="col">Lý thuyết</th>
      <th scope="col">Thực hành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc HTML</th>
      <td>8</td><td>9</td><td>9</td><td>10</td>
    </tr>
  </tbody>
</table>
```

Bảng có tổng `1 + 2 + 2 = 5` cột. `scope="colgroup"` đặt trên hai ô tiêu đề nhóm; mỗi ô có `colspan="2"` khớp nhóm tương ứng.

### Đáp án bài 4

Ô **10** có bốn nhãn cần hiểu:

- Nhóm hàng **Thành phần** (`scope="rowgroup"`).
- Hàng **Biểu mẫu** (`scope="row"`).
- Nhóm cột **Bài kiểm tra 2** (`scope="colgroup"`).
- Cột **Thực hành** (`scope="col"`).

Nếu chỉ có nhãn “Thực hành”, người đọc không biết đó là **bài kiểm tra nào** vì tên cột con được lặp lại ở hai nhóm cột.

### Đáp án bài 5

Ở hàng thứ hai, vị trí cột nhóm đã bị ô `rowspan="2"` từ hàng đầu chiếm. Ô `<td>Giá trị thừa</td>` làm hàng có thêm một vị trí và khiến các ô sau lệch khỏi cột tương ứng.

Hàng thứ hai đúng:

```html
<tr>
  <th scope="row">Liên kết</th>
  <td>9</td>
</tr>
```

### Đáp án bài 6

```html
<td headers="hang-html cot-diem">9</td>
```

`headers` chứa hai **ID**, cách nhau bằng khoảng trắng, không có dấu `#`. Mỗi ID phải trỏ đến một `<th>` thích hợp trong cùng bảng. Với bảng đơn giản, dùng `scope` trên tiêu đề hàng/cột giúp ít mã hơn và tránh phải duy trì nhiều quan hệ thủ công khi thay đổi dữ liệu.

### Đáp án bài 7

```js
const bang = document.querySelector("#bang-ket-qua");

console.table(
  [...bang.querySelectorAll("th")].map((th) => ({
    ten: th.textContent.trim(),
    scope: th.getAttribute("scope"),
    rowSpan: th.rowSpan,
    colSpan: th.colSpan
  }))
);

console.log(bang.tBodies.length); // 2
```

Bảng tổng hợp mục 8 có đúng **hai `<tbody>`**. Thuộc tính `rowSpan`/`colSpan` thể hiện kích thước ô theo lưới; thuộc tính `scope` diễn đạt phạm vi ngữ nghĩa.

## 17. Checklist cho bài học và dự án

Khi tạo hoặc kiểm tra bảng dữ liệu:

1. **Dữ liệu có quan hệ hàng–cột thật không?** Nếu chỉ xếp bố cục trang, không dùng `<table>`.
2. **Bảng có tên rõ ràng chưa?** Dùng `<caption>` phù hợp với dữ liệu.
3. **Tiêu đề có phải `<th>` không?** Không thay bằng `<td>` và CSS chữ đậm.
4. **`scope="col"` và `scope="row"` có đúng hướng không?** Đọc thử một ô dữ liệu và nêu tên cột, tên hàng.
5. **Có nhóm hàng thật không?** Nếu có, tổ chức `<tbody>` thích hợp, dùng `scope="rowgroup"` và `rowspan` đúng.
6. **Có nhóm cột thật không?** Nếu có, tổ chức `<colgroup>` nhất quán, dùng `scope="colgroup"` cùng `colspan` đúng.
7. **Lưới ô có khớp không?** Đếm vị trí cột/hàng kể cả những ô trải qua nhiều vị trí.
8. **Có cần `id`/`headers` không?** Chỉ dùng khi quan hệ phức tạp không được mô tả rõ bằng `scope` hoặc khi cần liên kết tường minh.
9. **Trên thiết bị hẹp, cấu trúc có còn đọc được không?** Ưu tiên cuộn ngang hợp lý thay vì làm mất quan hệ tiêu đề.
10. **Đã thử DOM và công nghệ hỗ trợ chưa?** Kiểm tra cả khi CSS/JavaScript lỗi hoặc tải chậm.

**Ghi nhớ cốt lõi:** `scope` trả lời câu hỏi **“Ô `<th>` này là tiêu đề cho những ô nào?”**. `row` và `col` xác định hàng/cột, còn `rowgroup` và `colgroup` diễn đạt các **nhóm có nghĩa thật**. Kết hợp đúng với `<tbody>`, `<colgroup>`, `rowspan`, `colspan` và `<caption>` giúp bảng HTML vừa dễ nhìn, vừa duy trì quan hệ dữ liệu đáng tin cậy cho người sử dụng công nghệ hỗ trợ — ngay cả khi tài nguyên trình bày hoặc mã JavaScript chưa tải xong.
