# headers, id và liên kết ô trong bảng phức tạp

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **bảng dữ liệu** với bảng chỉ dùng để dàn trang, và giải thích vì sao các ô phải được liên kết với đúng tiêu đề hàng/cột.
- Xác định vai trò của `<table>`, `<caption>`, `<thead>`, `<tbody>`, `<tfoot>`, `<tr>`, `<th>` và `<td>` trong mô hình bảng HTML.
- Dùng `scope="col"`, `scope="row"`, `scope="colgroup"`, `scope="rowgroup"` đúng ngữ cảnh và biết **khi nào quan hệ tiêu đề trở nên quá phức tạp để chỉ dùng `scope`**.
- Gán `id` duy nhất cho các ô `<th>` và dùng `headers` trên `<td>` hoặc `<th>` để liên kết một ô với **một hoặc nhiều tiêu đề phù hợp**.
- Viết và đọc được bảng có tiêu đề nhiều cấp, `rowspan`/`colspan`, hoặc nhiều nhóm hàng/cột mà không đánh mất ngữ nghĩa.
- Kiểm tra liên kết tiêu đề bằng DevTools, bàn phím và công nghệ hỗ trợ, phát hiện lỗi `id` trùng, tham chiếu sai, tiêu đề không cùng bảng, hoặc danh sách `headers` thiếu một cấp.
- Thiết kế trang có dữ liệu bảng **vẫn đọc được khi CSS/JavaScript tải chậm hoặc gặp lỗi**, và biết lúc nào nên chia một bảng phức tạp thành nhiều bảng nhỏ.

Bài thuộc chương **Bảng dữ liệu** của module **WEB_HTML**. Phạm vi module là xây dựng tài liệu HTML có cấu trúc, siêu dữ liệu, liên kết, bảng, biểu mẫu, đa phương tiện đúng ngữ nghĩa và dễ tiếp cận; đồng thời tìm hiểu cách trình duyệt phân tích tài liệu thành DOM và tải tài nguyên để trang vẫn dùng được khi gặp lỗi. Với bảng, ngữ nghĩa quan trọng nhất không phải số đường kẻ mà là câu hỏi: **“Con số này thuộc hàng nào, cột nào và cấp nhóm nào?”**

## 1. Vì sao bảng phức tạp cần liên kết ô với tiêu đề?

Hãy nhìn bảng dữ liệu đơn giản:

| Kênh | Đơn hàng | Doanh thu |
| --- | ---: | ---: |
| Website | 120 | 36 triệu đồng |
| Ứng dụng | 95 | 28 triệu đồng |

Khi nhìn toàn bảng, bạn dễ nhận ra **95** nằm ở hàng “Ứng dụng”, cột “Đơn hàng”. Nhưng người dùng trình đọc màn hình có thể duyệt **từng ô** và không nhìn thấy đồng thời toàn bộ bảng. Khi đó, cần có thông tin máy có thể xác định được rằng ô chứa “95” liên quan đến hai tiêu đề ấy.

HTML có phần tử ngữ nghĩa riêng:

~~~html
<table>
  <caption>Kết quả bán hàng tháng 1</caption>

  <thead>
    <tr>
      <th scope="col">Kênh</th>
      <th scope="col">Đơn hàng</th>
      <th scope="col">Doanh thu</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Website</th>
      <td>120</td>
      <td>36 triệu đồng</td>
    </tr>
    <tr>
      <th scope="row">Ứng dụng</th>
      <td>95</td>
      <td>28 triệu đồng</td>
    </tr>
  </tbody>
</table>
~~~

Trong ví dụ này:

- `<caption>` đặt **tên và ngữ cảnh của toàn bảng**.
- `<th>` đánh dấu một ô **tiêu đề**; `<td>` đánh dấu một ô **dữ liệu**.
- `scope="col"` cho biết tiêu đề áp dụng theo cột; `scope="row"` cho biết tiêu đề áp dụng theo hàng.
- `<thead>` và `<tbody>` nhóm các hàng theo vai trò nội dung.
- Trình duyệt phân tích các phần tử thành cấu trúc DOM; công nghệ hỗ trợ có thể dùng ngữ nghĩa và quan hệ tiêu đề để giúp người dùng định vị từng ô.

**Đối với bảng đơn giản, `<th>` và `scope` thường là đủ.** Việc gán `id` và `headers` cho mọi ô không phải quy tắc bắt buộc trong tất cả bảng.

### Khi nào bảng trở thành phức tạp?

Một bảng có thể có:

1. **Tiêu đề cột nhiều tầng**, ví dụ “Quý I” bao gồm “Đơn hàng” và “Doanh thu”.
2. **Tiêu đề hàng nhiều tầng**, ví dụ “Miền Bắc” gồm hai kênh “Website” và “Ứng dụng”.
3. **Nhóm cột hoặc nhóm hàng không đều**, hoặc tiêu đề thay đổi ở giữa bảng.
4. Một ô số liệu liên quan đồng thời đến **ba hoặc nhiều tiêu đề**, không thể suy ra dễ dàng chỉ qua vị trí.

Khi đó, viết đủ thông tin trong các ô `<th>` vẫn chưa chắc làm quan hệ rõ ràng. Thuộc tính **`headers` kết hợp `id`** cho phép tác giả chỉ định trực tiếp những ô tiêu đề nào giải thích một ô dữ liệu.

## 2. Cú pháp chính xác của `id` và `headers`

### 2.1. `id` đánh dấu ô tiêu đề để được tham chiếu

`id` là thuộc tính toàn cục của HTML. Một giá trị `id` phải **duy nhất trong toàn tài liệu** khi được sử dụng làm định danh. Trong bảng, hãy gắn `id` vào từng `<th>` mà các ô khác cần tham chiếu:

~~~html
<table>
  <caption>Ví dụ liên kết tiêu đề</caption>
  <tr>
    <th id="example-channel">Kênh</th>
    <th id="example-orders">Đơn hàng</th>
  </tr>
  <tr>
    <th id="example-website">Website</th>
    <td headers="example-website example-orders">120</td>
  </tr>
</table>
~~~

Ô “120” có hai tham chiếu:

- `example-website` → ô `<th>Website</th>`, cho biết **hàng**;
- `example-orders` → ô `<th>Đơn hàng</th>`, cho biết **cột**.

Các ID trong ví dụ có tiền tố `example-` để giảm nguy cơ trùng với phần tử khác. Trong một tài liệu có nhiều bảng, nên áp dụng quy ước đặt tên đủ rõ, chẳng hạn `sales-q1-orders` thay vì các ID chung chung như `a`, `b`.

### 2.2. `headers` là danh sách ID cách nhau bằng khoảng trắng

Thuộc tính `headers` có thể đặt trên **`<td>` hoặc `<th>`**. Giá trị hợp lệ là một tập các token ID **không trùng nhau**, được phân tách bằng khoảng trắng. Mỗi token phải tham chiếu đến `id` của một **ô `<th>` thuộc cùng bảng**.

Ví dụ:

~~~html
<td headers="region-north channel-web metric-orders">125</td>
~~~

Diễn giải: số `125` cần được hiểu trong ngữ cảnh của **ba tiêu đề** có ID tương ứng.

**Không** viết:

~~~html
<!-- Sai: dấu phẩy không phân tách các ID trong headers -->
<td headers="region-north, channel-web, metric-orders">125</td>
~~~

Và không viết:

~~~html
<!-- Sai: tham chiếu đến ID của một phần tử không phải th -->
<p id="metric-orders">Đơn hàng</p>
<table>
  <tr><td headers="metric-orders">125</td></tr>
</table>
~~~

Mặc dù `id="metric-orders"` tồn tại trong DOM, nó **không** nằm trên một ô `<th>` của cùng bảng. Vì vậy đây không phải liên kết tiêu đề dữ liệu hợp lệ theo quy tắc của `headers`.

### 2.3. Điều kiện cần đối với một tham chiếu

Một token trong `headers` phải thỏa các yêu cầu:

| Kiểm tra | Đúng | Sai |
| --- | --- | --- |
| ID tồn tại | `headers="orders"` và có `<th id="orders">`. | `headers="orders"` nhưng không có ô tiêu đề tương ứng. |
| ID định danh ô tiêu đề | Tham chiếu `<th id="orders">`. | Tham chiếu `<td id="orders">` hoặc `<div id="orders">`. |
| Thuộc **cùng bảng** | Ô dữ liệu và `<th>` thuộc một `<table>`. | Tham chiếu `<th>` của bảng kế bên. |
| Không lặp token | `headers="web orders"`. | `headers="web web orders"`. |
| ID duy nhất trong tài liệu | Mỗi `id` chỉ có một chủ sở hữu. | Hai bảng đều có `<th id="orders">`. |
| Không tự tham chiếu | Ô tiêu đề không trỏ đến chính nó qua `headers`. | `<th id="a" headers="a">`. |

Không phải cứ thêm càng nhiều ID là càng tốt. Chỉ liệt kê những **tiêu đề thật sự cần thiết** để giải thích ô. Các tham chiếu thừa có thể làm trình đọc màn hình đọc dài và gây nhầm.

### 2.4. Quan hệ giữa `headers` và `scope`

- `scope` nói **phạm vi một ô tiêu đề** theo hàng, cột hoặc nhóm.
- `headers` nói **chính xác ô dữ liệu/ô tiêu đề này liên quan những tiêu đề nào**.

Với quan hệ đều đặn, `scope` thường đơn giản và dễ bảo trì hơn. Với cấu trúc nhiều tầng, không đều hoặc có tiêu đề thay đổi giữa bảng, **`id` + `headers` là cách chỉ định tường minh**.

Hai cơ chế không phải lệnh thay đổi vị trí ô và không làm số liệu tự chuyển sang nhóm khác. Chúng bổ sung quan hệ ngữ nghĩa cho bảng dữ liệu.

## 3. Phân biệt `scope` trước khi dùng `headers`

`scope` là thuộc tính của `<th>`, có các giá trị cơ bản:

| Giá trị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `row` | Tiêu đề cho các ô trong hàng tương ứng. | Tên sản phẩm ở đầu hàng. |
| `col` | Tiêu đề cho các ô trong cột tương ứng. | “Số lượng”, “Giá”. |
| `rowgroup` | Tiêu đề cho một **nhóm hàng**. | Một vùng địa lý gồm nhiều hàng kênh bán. |
| `colgroup` | Tiêu đề cho một **nhóm cột**. | “Quý I” gồm cột đơn hàng và doanh thu. |

Khi thiếu `scope`, trình duyệt có thể suy luận phạm vi tiêu đề theo vị trí và cấu trúc bảng. Dù vậy, **khai báo `scope` trong bảng có hơn một loại tiêu đề** thường giúp ý định rõ ràng và dễ kiểm tra.

### 3.1. `colspan`/`rowspan` không thay `scope`

~~~html
<table>
  <caption>Chỉ số theo quý</caption>
  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <thead>
    <tr>
      <th rowspan="2" scope="col">Kênh</th>
      <th colspan="2" scope="colgroup">Quý I</th>
    </tr>
    <tr>
      <th scope="col">Đơn hàng</th>
      <th scope="col">Doanh thu</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Website</th>
      <td>120</td>
      <td>36 triệu đồng</td>
    </tr>
  </tbody>
</table>
~~~

`colspan="2"` làm ô “Quý I” **trải qua hai cột**. `rowspan="2"` làm ô “Kênh” **trải qua hai hàng**. Chúng mô tả **hình học của bảng**, không phải danh sách ID tiêu đề áp dụng cho một ô.

Với `scope="colgroup"`, cấu trúc nhóm cột cần phù hợp với mô hình bảng; đặc biệt ở bảng phức tạp, nên định nghĩa ranh giới `<colgroup>` thay vì chỉ giả định rằng một ô có `colspan` sẽ tự tạo nhóm cột chính xác. Ví dụ ở mục 4 sẽ có `<colgroup>` đầy đủ.

### 3.2. Nhóm hàng và nhóm cột không phải một loại

- `<thead>`, `<tbody>`, `<tfoot>` là những phần của **nhóm hàng** trong mô hình bảng.
- `<colgroup>` nhóm **các cột**; có thể khai báo số cột qua `span` hoặc bằng các phần tử `<col>`.
- `scope="rowgroup"` và `scope="colgroup"` chỉ có ý nghĩa khi ô tiêu đề thực sự nằm trong nhóm tương ứng.
- Không có phần tử HTML tên `<rowgroup>`. Đó là **giá trị của `scope`**, không phải tên thẻ.

Khi một bảng có nhiều `<tbody>`, mỗi `<tbody>` có thể đại diện một nhóm hàng độc lập. Điều này phù hợp để tổ chức dữ liệu theo khu vực hoặc nhóm đối tượng, miễn cấu trúc và thứ tự đọc rõ ràng.

## 4. Ví dụ trọng tâm: bảng nhiều cấp “Quý → chỉ số → kênh”

Giả sử báo cáo bán hàng có dữ liệu minh họa:

| Kênh | Quý I — Đơn hàng | Quý I — Doanh thu (triệu đồng) | Quý II — Đơn hàng | Quý II — Doanh thu (triệu đồng) |
| --- | ---: | ---: | ---: | ---: |
| Website | 120 | 36 | 150 | 45 |
| Ứng dụng | 95 | 28 | 110 | 33 |

Khi trình bày, người thiết kế thường nhóm hai chỉ số **Đơn hàng** và **Doanh thu** trong từng quý. Một ô `36` có **ba tiêu đề cần biết**:

1. **Website** — kênh;
2. **Quý I** — nhóm cột;
3. **Doanh thu (triệu đồng)** — chỉ số cụ thể.

Dưới đây là markup thể hiện đầy đủ các quan hệ. Các `id` được đặt riêng cho từng cấp và mọi `<td>` đều liệt kê đúng ba ID:

~~~html
<table id="sales-report">
  <caption>Đơn hàng và doanh thu theo kênh trong hai quý</caption>

  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>

  <thead>
    <tr>
      <th id="sales-channel" rowspan="2" scope="col">
        Kênh
      </th>
      <th id="sales-q1" colspan="2" scope="colgroup">
        Quý I
      </th>
      <th id="sales-q2" colspan="2" scope="colgroup">
        Quý II
      </th>
    </tr>
    <tr>
      <th id="sales-q1-orders" scope="col">Đơn hàng</th>
      <th id="sales-q1-revenue" scope="col">
        Doanh thu (triệu đồng)
      </th>
      <th id="sales-q2-orders" scope="col">Đơn hàng</th>
      <th id="sales-q2-revenue" scope="col">
        Doanh thu (triệu đồng)
      </th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th id="sales-website" scope="row">Website</th>
      <td headers="sales-website sales-q1 sales-q1-orders">120</td>
      <td headers="sales-website sales-q1 sales-q1-revenue">36</td>
      <td headers="sales-website sales-q2 sales-q2-orders">150</td>
      <td headers="sales-website sales-q2 sales-q2-revenue">45</td>
    </tr>
    <tr>
      <th id="sales-app" scope="row">Ứng dụng</th>
      <td headers="sales-app sales-q1 sales-q1-orders">95</td>
      <td headers="sales-app sales-q1 sales-q1-revenue">28</td>
      <td headers="sales-app sales-q2 sales-q2-orders">110</td>
      <td headers="sales-app sales-q2 sales-q2-revenue">33</td>
    </tr>
  </tbody>
</table>
~~~

### Đọc từng ô và kiểm tra ID

| Giá trị ô | `headers` | Cách hiểu |
| --- | --- | --- |
| `120` | `sales-website sales-q1 sales-q1-orders` | Website, Quý I, Đơn hàng. |
| `36` | `sales-website sales-q1 sales-q1-revenue` | Website, Quý I, Doanh thu (triệu đồng). |
| `150` | `sales-website sales-q2 sales-q2-orders` | Website, Quý II, Đơn hàng. |
| `33` | `sales-app sales-q2 sales-q2-revenue` | Ứng dụng, Quý II, Doanh thu (triệu đồng). |

Mỗi chuỗi `headers` có các token cách nhau **bằng khoảng trắng**, không có dấu phẩy; mọi token tham chiếu đến `id` của một `<th>` trong **cùng** bảng.

### Vai trò của `<colgroup>` trong ví dụ

Bảng có năm cột:

~~~text
Cột 1        | Cột 2             Cột 3              | Cột 4             Cột 5
Kênh         | Quý I: Đơn hàng   Quý I: Doanh thu    | Quý II: Đơn hàng  Quý II: Doanh thu
colgroup 1   | <---- colgroup 2 ---------------->    | <---- colgroup 3 --------------->
~~~

Ba `<colgroup>` lần lượt mô tả ranh giới `1 + 2 + 2` cột. Tiêu đề `Quý I` và `Quý II` có `scope="colgroup"`, còn các tên chỉ số bên dưới có `scope="col"`.

**Điểm học thuật quan trọng:** `<colgroup>` cung cấp cấu trúc nhóm cột, còn `headers` chỉ định cụ thể liên kết của từng ô dữ liệu. Không đặt `headers` lên `<colgroup>`; đây không phải phần tử ô và không thay các `<th>`.

### Có cần gắn `sales-channel` vào mọi `headers`?

Trong ví dụ này, các ô số liệu được giải thích bởi tiêu đề hàng “Website/Ứng dụng” và các tiêu đề quý/chỉ số; `sales-channel` đặt tên cho **cột chứa nhãn kênh**, không cần lặp nó trong mọi ô `td`. Khi quyết định tiêu đề cần tham chiếu, hãy hỏi **người chỉ nghe ô dữ liệu sẽ cần những nhãn nào để hiểu số liệu**. Tránh thêm những ID không thực sự mô tả ô số.

### Nếu sau này thêm Quý III?

Bạn phải cập nhật đồng bộ:

1. Thêm `<colgroup span="2">`.
2. Thêm `<th id="sales-q3" colspan="2" scope="colgroup">Quý III</th>`.
3. Thêm hai ô tiêu đề chỉ số có ID duy nhất.
4. Thêm hai ô dữ liệu ở **mỗi hàng** và `headers` đúng các ID của Quý III.
5. Kiểm tra tổng số cột hình học và tính nhất quán của bảng.

Đây là lý do `headers` rất mạnh nhưng cũng cần bảo trì cẩn thận: thay đổi cấu trúc bảng mà quên cập nhật một ID có thể làm quan hệ ngữ nghĩa sai dù bảng vẫn **trông đẹp**.

## 5. Trường hợp nhiều nhóm hàng: `scope="rowgroup"` và `headers`

Một báo cáo khác nhóm kênh theo vùng miền:

| Vùng | Kênh | Đơn hàng |
| --- | --- | ---: |
| Miền Bắc | Website | 80 |
| Miền Bắc | Ứng dụng | 60 |
| Miền Nam | Website | 95 |
| Miền Nam | Ứng dụng | 70 |

Ở cách trình bày gọn, tên vùng có thể **trải qua hai hàng**. Mỗi con số phải được hiểu theo **vùng**, **kênh** và **chỉ số**.

~~~html
<table>
  <caption>Số đơn hàng theo miền và kênh</caption>
  <thead>
    <tr>
      <th scope="col">Miền</th>
      <th scope="col">Kênh</th>
      <th id="regional-orders" scope="col">Đơn hàng</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th id="region-north"
          scope="rowgroup"
          rowspan="2">Miền Bắc</th>
      <th id="north-web" scope="row">Website</th>
      <td headers="region-north north-web regional-orders">80</td>
    </tr>
    <tr>
      <th id="north-app" scope="row">Ứng dụng</th>
      <td headers="region-north north-app regional-orders">60</td>
    </tr>
  </tbody>

  <tbody>
    <tr>
      <th id="region-south"
          scope="rowgroup"
          rowspan="2">Miền Nam</th>
      <th id="south-web" scope="row">Website</th>
      <td headers="region-south south-web regional-orders">95</td>
    </tr>
    <tr>
      <th id="south-app" scope="row">Ứng dụng</th>
      <td headers="region-south south-app regional-orders">70</td>
    </tr>
  </tbody>
</table>
~~~

Trong ví dụ này:

- Hai `<tbody>` xác định **hai nhóm hàng** độc lập.
- `<th scope="rowgroup" rowspan="2">` xác định tiêu đề vùng cho nhóm hai hàng, thay vì lặp lại chữ “Miền Bắc” hai lần.
- `<th scope="row">` cho biết tên kênh của từng hàng.
- `<th id="regional-orders" scope="col">` là tiêu đề chỉ số của cột số liệu.
- `<td headers="region-north north-app regional-orders">60</td>` có nghĩa **Miền Bắc – Ứng dụng – Đơn hàng: 60**.

**Không tự tạo thẻ `<rowgroup>`** vì HTML không có phần tử đó. “rowgroup” là một giá trị `scope`, còn nhóm hàng trong bảng được tổ chức bằng `<thead>`, `<tbody>` hoặc `<tfoot>` theo mô hình phù hợp.

### Có nhất thiết phải dùng bảng nhiều tầng như vậy?

Không. Nếu có thể chuyển báo cáo thành một bảng phẳng với một cột “Miền” được lặp lại ở mỗi hàng, hoặc tách thành hai bảng “Miền Bắc” và “Miền Nam”, cấu trúc có thể dễ đọc và dễ bảo trì hơn. Đôi khi **giảm độ phức tạp của dữ liệu trình bày** tốt hơn tăng số ID và tham chiếu.

## 6. Khi nào cần liên kết tiêu đề cho chính ô `<th>`?

Không chỉ `<td>` được phép có `headers`. Một ô `<th>` có thể **tham chiếu một ô tiêu đề cấp cao hơn**. Điều này cho phép biểu diễn quan hệ tiêu đề phân cấp.

Ví dụ rút gọn:

~~~html
<table>
  <caption>Chi phí theo kỳ</caption>
  <thead>
    <tr>
      <th rowspan="2" scope="col">Hạng mục</th>
      <th id="period-q1" colspan="2">Quý I</th>
    </tr>
    <tr>
      <th id="cost-fixed"
          headers="period-q1">Chi phí cố định</th>
      <th id="cost-variable"
          headers="period-q1">Chi phí biến đổi</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th id="item-hosting" scope="row">Hạ tầng</th>
      <td headers="item-hosting cost-fixed">12</td>
      <td headers="item-hosting cost-variable">8</td>
    </tr>
  </tbody>
</table>
~~~

Ở đây, ô tiêu đề “Chi phí cố định” có `headers="period-q1"` để liên kết với “Quý I”. Theo mô hình HTML, các liên kết tiêu đề có thể được **theo dõi qua ô tiêu đề trung gian**.

Tuy vậy, để tài liệu học tập và các bảng số liệu dễ **kiểm tra thủ công**, bạn có thể viết **tường minh tất cả tiêu đề cần thiết trên `<td>`** như mục 4:

~~~html
<td headers="item-hosting period-q1 cost-fixed">12</td>
~~~

Không nên phụ thuộc vào việc mọi tổ hợp trình duyệt và trình đọc màn hình sẽ phát âm **chính xác cùng thứ tự và cùng số lần** khi có liên kết tiêu đề nhiều tầng. Với bảng thật, hãy thử công nghệ hỗ trợ mục tiêu và tránh tạo các chuỗi tham chiếu vòng hoặc lặp dư thừa. Một ô `<th>` **không được tự trỏ đến chính nó** trong `headers`.

## 7. Phân biệt `headers` với các thuộc tính có tên gần giống

### 7.1. `headers` khác `header`, `<header>` và `<th>`

- `headers` (số nhiều) là thuộc tính **liệt kê các ID tiêu đề** của ô `<td>` hoặc `<th>`.
- `<th>` là một **ô tiêu đề trong bảng**.
- `<header>` là phần tử **giới thiệu** của trang hoặc vùng nội dung, **không phải** ô tiêu đề dữ liệu.
- HTML không có thuộc tính chuẩn `header="..."` dùng thay `headers` cho bảng.

Đừng viết:

~~~html
<!-- Sai: <header> không thay được <th> trong hàng bảng -->
<table>
  <tr>
    <header id="sales-orders">Đơn hàng</header>
    <td headers="sales-orders">120</td>
  </tr>
</table>
~~~

Trình duyệt có thể sửa cây DOM khi gặp cấu trúc bảng không hợp lệ, khiến `<header>` xuất hiện ở vị trí khác với tác giả tưởng. Phải dùng `<th>`:

~~~html
<table>
  <tr>
    <th id="sales-orders">Đơn hàng</th>
    <td headers="sales-orders">120</td>
  </tr>
</table>
~~~

### 7.2. `id` không có nghĩa ô tự thành tiêu đề

~~~html
<td id="units">120</td>
~~~

Dù ô này có ID, nó vẫn là **ô dữ liệu**. Để đặt một tiêu đề tham chiếu được, phải dùng đúng `<th id="...">`.

### 7.3. `headers` khác `aria-labelledby`

ARIA có thể liên kết một phần tử với tên truy cập được tạo từ các phần tử khác, nhưng trong **bảng HTML gốc**, `headers` là cơ chế chuyên dùng để diễn đạt **quan hệ giữa ô dữ liệu và ô tiêu đề**.

Đừng thay hàng loạt `headers` bằng `aria-labelledby` trên từng `td` mà chưa có lý do và thử nghiệm cụ thể: việc đặt tên cho một ô không đồng nghĩa mã hóa đúng **cấu trúc bảng**. Ưu tiên phần tử và thuộc tính HTML gốc.

### 7.4. `<caption>` khác `headers`

~~~html
<table>
  <caption>Đơn hàng theo quý — dữ liệu minh họa</caption>
  <!-- Các hàng và ô dữ liệu -->
</table>
~~~

`<caption>` giúp người đọc biết **bảng này nói về gì**. Nó không tự giải thích từng ô `120` thuộc quý, kênh hoặc chỉ số nào. Cần giữ cả **tên bảng** và **quan hệ tiêu đề ô**.

Một đoạn giải thích bên ngoài bảng có thể giúp người dùng hiểu cách tổ chức một bảng rất phức tạp:

~~~html
<p id="table-guide">
  Mỗi hàng là một kênh. Mỗi quý có hai cột:
  số đơn hàng và doanh thu tính bằng triệu đồng.
</p>

<table aria-describedby="table-guide">
  <caption>Báo cáo theo quý</caption>
  <!-- Phần dữ liệu và tiêu đề thực tế -->
</table>
~~~

`aria-describedby` trong ví dụ nối một mô tả ngắn với bảng; **không thay thế** các `<th>`, `scope` hay `headers`. Không dùng thuộc tính `summary` cũ của `<table>` để viết mới: thuộc tính này đã lỗi thời; nên cung cấp caption và mô tả HTML phù hợp.

## 8. Những lỗi thường gặp trong bảng phức tạp

### Lỗi 1 — Dùng `<td>` làm tiêu đề chỉ vì chữ được in đậm

~~~html
<tr>
  <td><strong>Quý I</strong></td>
  <td>120</td>
</tr>
~~~

`<strong>` nêu mức quan trọng của văn bản, **không tự biến ô thành `<th>`**. Nếu “Quý I” là tiêu đề thực sự, hãy dùng `<th>` và quan hệ phù hợp.

### Lỗi 2 — Trỏ đến ID không tồn tại hoặc sai chính tả

~~~html
<th id="q1-orders">Đơn hàng</th>
<td headers="q1-order">120</td>
~~~

Ở ví dụ, `q1-order` và `q1-orders` khác nhau. Bảng vẫn có thể hiển thị bình thường nhưng quan hệ tiêu đề không được tham chiếu đúng.

### Lỗi 3 — Trùng `id` giữa nhiều bảng

~~~html
<table>
  <tr><th id="orders">Đơn hàng tháng 1</th></tr>
</table>

<table>
  <tr><th id="orders">Đơn hàng tháng 2</th></tr>
</table>
~~~

ID phải duy nhất trong toàn tài liệu, kể cả khi các ô nằm ở hai bảng riêng. Tạo ID có tiền tố bảng như `jan-orders` và `feb-orders`.

### Lỗi 4 — Tham chiếu tiêu đề ở bảng khác

~~~html
<table>
  <tr><th id="table-one-price">Giá</th></tr>
</table>

<table>
  <tr><td headers="table-one-price">250</td></tr>
</table>
~~~

Ô `250` không được tham chiếu đến `<th>` của **bảng khác** qua `headers`. Hãy tạo tiêu đề thích hợp trong bảng thứ hai.

### Lỗi 5 — Cho rằng `rowspan`/`colspan` là đủ

Một ô tiêu đề nhóm kéo dài qua nhiều ô có thể giúp người nhìn thấy cấu trúc. Nhưng trong bảng nhiều mức, các quan hệ hàng/cột có thể chưa rõ ràng với công nghệ hỗ trợ. Dùng `scope` phù hợp hoặc `headers` để chỉ định tường minh.

### Lỗi 6 — Sao chép `headers` từ hàng này sang hàng khác

~~~html
<tr>
  <th id="channel-web">Website</th>
  <td headers="channel-web orders">120</td>
</tr>
<tr>
  <th id="channel-app">Ứng dụng</th>
  <td headers="channel-web orders">95</td>
</tr>
~~~

Ô `95` bị gắn với **Website** thay vì **Ứng dụng**. Khi tạo bảng động, đây là lỗi rất phổ biến vì sao chép mã hoặc tạo ID sai theo chỉ số.

### Lỗi 7 — Ghi danh sách `headers` có dấu phẩy

`headers="web, q1, revenue"` không có nghĩa là ba ID. Các token được phân cách bằng **khoảng trắng**.

### Lỗi 8 — Lạm dụng bảng để căn trang

Dùng `<table>` chỉ để dàn hai cột hình ảnh và văn bản có thể làm công nghệ hỗ trợ thông báo cấu trúc bảng không tồn tại trong dữ liệu. Bố cục thuần trình bày nên được thực hiện bằng CSS như Grid hoặc Flexbox, với cấu trúc HTML đúng ngữ nghĩa.

### Lỗi 9 — Thay bảng nhiều tầng bằng một ảnh

Ảnh có thể giúp minh họa, nhưng bảng số liệu quan trọng cần các ô và tiêu đề ở dạng HTML để người dùng **đọc từng giá trị, sao chép, tìm kiếm và hiểu quan hệ**. Nếu phải có ảnh chụp bảng, hãy cung cấp dữ liệu tương đương bằng HTML bên cạnh.

## 9. Ví dụ hoàn chỉnh: một trang báo cáo có bảng dễ tiếp cận

Đoạn dưới là một tài liệu HTML tự chứa về mặt cấu trúc, gồm tiêu đề, giới thiệu, mô tả cách đọc, bảng nhiều tầng, chú thích và liên kết đến hướng dẫn. CSS và JavaScript **không bắt buộc** để số liệu có nghĩa.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Báo cáo đơn hàng theo quý</title>
    <link rel="stylesheet" href="/assets/report.css">
  </head>

  <body>
    <header>
      <p><a href="/">Học phân tích dữ liệu</a></p>
    </header>

    <main>
      <h1>Báo cáo đơn hàng theo quý</h1>
      <p>
        Dữ liệu minh họa của hai kênh bán trong
        Quý I và Quý II, không phải kết quả kinh doanh thực.
      </p>

      <p id="report-description">
        Mỗi quý gồm hai chỉ số: số đơn hàng và doanh thu
        tính bằng triệu đồng. Đọc tên kênh, tên quý
        và tên chỉ số để hiểu từng giá trị.
      </p>

      <div class="table-scroll">
        <table aria-describedby="report-description">
          <caption>So sánh hai kênh bán theo quý</caption>

          <colgroup span="1"></colgroup>
          <colgroup span="2"></colgroup>
          <colgroup span="2"></colgroup>

          <thead>
            <tr>
              <th id="rep-channel" rowspan="2" scope="col">
                Kênh
              </th>
              <th id="rep-q1" colspan="2" scope="colgroup">
                Quý I
              </th>
              <th id="rep-q2" colspan="2" scope="colgroup">
                Quý II
              </th>
            </tr>
            <tr>
              <th id="rep-q1-orders" scope="col">Đơn hàng</th>
              <th id="rep-q1-revenue" scope="col">
                Doanh thu (triệu đồng)
              </th>
              <th id="rep-q2-orders" scope="col">Đơn hàng</th>
              <th id="rep-q2-revenue" scope="col">
                Doanh thu (triệu đồng)
              </th>
            </tr>
          </thead>

          <tbody>
            <tr>
              <th id="rep-web" scope="row">Website</th>
              <td headers="rep-web rep-q1 rep-q1-orders">120</td>
              <td headers="rep-web rep-q1 rep-q1-revenue">36</td>
              <td headers="rep-web rep-q2 rep-q2-orders">150</td>
              <td headers="rep-web rep-q2 rep-q2-revenue">45</td>
            </tr>
            <tr>
              <th id="rep-app" scope="row">Ứng dụng</th>
              <td headers="rep-app rep-q1 rep-q1-orders">95</td>
              <td headers="rep-app rep-q1 rep-q1-revenue">28</td>
              <td headers="rep-app rep-q2 rep-q2-orders">110</td>
              <td headers="rep-app rep-q2 rep-q2-revenue">33</td>
            </tr>
          </tbody>
        </table>
      </div>

      <p>
        Bạn có thể xem thêm
        <a href="/huong-dan/bang-html">
          hướng dẫn về bảng dữ liệu HTML
        </a>.
      </p>
    </main>

    <footer>
      <p>Dữ liệu chỉ phục vụ mục đích thực hành.</p>
    </footer>
  </body>
</html>
~~~

### Những điều cần quan sát

1. `<caption>` mô tả chính **bảng**, `<h1>` mô tả **trang**, `<p>` giải thích cách đọc. Mỗi thành phần có vai trò khác nhau.
2. Mọi ô `<th>` được tham chiếu đều có **ID duy nhất trong tài liệu**.
3. `<td>` gắn đúng **kênh – quý – chỉ số**, không phụ thuộc vào vị trí trực quan của đường kẻ.
4. `<colgroup>` xác định ranh giới hai cặp cột cho hai quý.
5. `aria-describedby` đưa lời giải thích cấu trúc cho bảng, nhưng **không thay các quan hệ tiêu đề**.
6. `<div class="table-scroll">` chỉ là phần bao trình bày để cuộn ngang khi bảng rộng; không mang nghĩa dữ liệu thay `<table>`.
7. Nếu `/assets/report.css` lỗi mạng, trình duyệt vẫn có DOM chứa caption, headers và các giá trị.
8. Đường dẫn `/huong-dan/bang-html` là minh họa; hệ thống thật cần cung cấp URL đích hoặc sửa liên kết.

### CSS cải thiện trình bày nhưng không tạo ra quan hệ dữ liệu

Một stylesheet có thể chứa:

~~~css
body {
  max-width: 74rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.5 system-ui, sans-serif;
}

.table-scroll {
  max-width: 100%;
  overflow-x: auto;
}

table {
  border-collapse: collapse;
  min-width: 42rem;
}

caption {
  font-weight: 700;
  text-align: left;
  margin-bottom: 0.5rem;
}

th,
td {
  border: 1px solid #777;
  padding: 0.5rem;
  text-align: left;
  vertical-align: top;
}

th {
  background: #eee;
}
~~~

CSS không thể tự biến một ô `<td>` thành một ô `<th>` hoặc sửa một ID tham chiếu sai. Nó chỉ điều khiển cách hiển thị. Khi không có stylesheet tác giả, trình duyệt dùng kiểu mặc định; **cấu trúc và thứ tự ô vẫn phải đúng ngay từ HTML**.

Khi bảng rộng, ưu tiên cuộn ngang trong vùng bảng thay vì ép các giá trị hoặc tiêu đề bị cắt. Không đổi thứ tự đọc của bảng bằng CSS chỉ để các cột trông cân đối.

## 10. Kiểm tra `headers` và `id` trong trình duyệt

### 10.1. Kiểm tra bằng mắt và DOM

1. Mở trang trong trình duyệt. Đọc `<caption>` và xác định **hàng, cột và nhóm** của từng giá trị.
2. Mở DevTools → **Elements/Inspector**. Kiểm tra xem các `<thead>`, `<tbody>`, `<tr>`, `<th>` và `<td>` có nằm đúng vị trí trong DOM không.
3. Chọn ô chứa `36` và kiểm tra thuộc tính `headers` có đúng ba ID của “Website”, “Quý I”, “Doanh thu” không.
4. Dùng tính năng tìm kiếm trong Elements để xác nhận mỗi ID xuất hiện đúng trên ô `<th>` mà bạn dự kiến.
5. Tắt/chặn stylesheet từ trang, đọc lại dữ liệu theo thứ tự. Các tiêu đề và giá trị có còn hợp lý không?
6. Nếu công nghệ hỗ trợ có chế độ đọc bảng, thử di chuyển từng ô và nghe thông tin hàng/cột được công bố. Cách đọc cụ thể có thể khác theo trình duyệt và trình đọc màn hình.

Lưu ý: khi HTML sai quy tắc lồng thẻ, thuật toán phân tích tài liệu của trình duyệt có thể **sửa cây DOM**. Vì vậy, kiểm tra trực tiếp ở DOM sẽ phát hiện những tình huống không thể thấy chỉ từ việc đọc file HTML.

### 10.2. Kiểm tra tham chiếu `headers` bằng Console

Nếu trang có bảng `id="sales-report"` như mục 4, bạn có thể chạy mã sau để tìm các tham chiếu `headers` không trỏ đúng `<th>` trong **chính bảng đó**:

~~~js
const table = document.getElementById("sales-report");

if (!table) {
  console.warn("Không tìm thấy bảng cần kiểm tra.");
} else {
  const issues = [];

  for (const cell of table.querySelectorAll("td[headers], th[headers]")) {
    if (cell.closest("table") !== table) continue;

    const raw = cell.getAttribute("headers").trim();
    const ids = raw ? raw.split(/\s+/) : [];
    const seen = new Set();

    if (ids.length === 0) {
      issues.push({
        cell: cell.textContent.trim(),
        issue: "headers rỗng"
      });
    }

    for (const id of ids) {
      if (seen.has(id)) {
        issues.push({
          cell: cell.textContent.trim(),
          issue: "ID lặp trong headers: " + id
        });
      }
      seen.add(id);

      const matching = [...table.querySelectorAll("th[id]")]
        .filter((th) => th.id === id && th.closest("table") === table);

      if (matching.length !== 1) {
        issues.push({
          cell: cell.textContent.trim(),
          issue: "Cần đúng một th có ID: " + id
        });
      }

      if (cell.id === id) {
        issues.push({
          cell: cell.textContent.trim(),
          issue: "Ô tự tham chiếu: " + id
        });
      }
    }
  }

  console.table(issues);
}
~~~

Mã này dùng API DOM để phát hiện một số **lỗi cấu trúc**:

- `headers` rỗng;
- ID lặp trong cùng danh sách;
- token không khớp **đúng một** `<th>` của bảng;
- ô tự tham chiếu.

Nhưng nó **không thể tự kết luận các tiêu đề đã đúng về mặt ý nghĩa**. Ví dụ: một ô “95” tham chiếu `sales-website` thay vì `sales-app` vẫn có thể vượt qua kiểm tra kỹ thuật nếu cả hai ID tồn tại. Tác giả cần đối chiếu **nội dung và mô hình dữ liệu**.

### 10.3. Kiểm tra ID trùng trong toàn tài liệu

ID là thuộc tính định danh toàn cục. Mã sau rà các giá trị trùng trên trang:

~~~js
const counts = new Map();

for (const element of document.querySelectorAll("[id]")) {
  counts.set(element.id, (counts.get(element.id) || 0) + 1);
}

const duplicateIds = [...counts.entries()]
  .filter(([, count]) => count > 1)
  .map(([id, count]) => ({ id, count }));

console.table(duplicateIds);
~~~

Nếu `rep-q1` xuất hiện ở hai bảng, cần sửa cho duy nhất. Script này chỉ hỗ trợ kiểm tra trong DOM hiện tại. Nội dung được tạo hoặc thay đổi động sau đó vẫn cần kiểm tra lại.

### 10.4. Trình đọc màn hình và kiểm thử thực tế

Công nghệ hỗ trợ có thể dùng cấu trúc bảng HTML để hỗ trợ di chuyển theo hàng/cột, nhưng:

- Giao diện và cách đọc `headers` khác nhau giữa phần mềm/trình duyệt.
- Một số trình đọc màn hình có cách công bố tiêu đề gọn hơn hoặc dài hơn.
- Một bảng hợp lệ về cú pháp **vẫn có thể khó đọc** nếu quá nhiều cấp tiêu đề hoặc nhãn mơ hồ.
- `headers` không tự sắp xếp thứ tự dữ liệu; cần giữ thứ tự ô hợp lý trong HTML.
- Nếu các ô chứa điều khiển như nút hoặc liên kết, phải kiểm tra cả **tên, chức năng và thứ tự bàn phím** của điều khiển.

Dùng `<caption>` ngắn, tên tiêu đề rõ ràng, đơn vị đo hợp lý và một bảng không quá lớn để giảm gánh nặng ghi nhớ cho người học.

## 11. Khi nào nên chia bảng phức tạp thành nhiều bảng nhỏ?

Không có mục tiêu nào yêu cầu tác giả phải dùng `headers` bằng mọi giá. Khi một bảng có hàng chục cột, nhóm chồng chéo và nhiều cấp tiêu đề:

- Người đọc màn hình phải nghe quá nhiều tên trước mỗi giá trị.
- Người dùng trên điện thoại phải cuộn ngang xa để đối chiếu các cột.
- Đội nội dung khó bảo trì tất cả ID khi thêm hàng/cột.
- Việc kiểm tra tự động không bắt hết lỗi quan hệ mang tính ngữ nghĩa.

Có thể **tách bảng** theo quý hoặc theo vùng:

~~~html
<section aria-labelledby="q1-title">
  <h2 id="q1-title">Quý I</h2>
  <table>
    <caption>Đơn hàng và doanh thu Quý I</caption>
    <thead>
      <tr>
        <th scope="col">Kênh</th>
        <th scope="col">Đơn hàng</th>
        <th scope="col">Doanh thu (triệu đồng)</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Website</th>
        <td>120</td>
        <td>36</td>
      </tr>
      <tr>
        <th scope="row">Ứng dụng</th>
        <td>95</td>
        <td>28</td>
      </tr>
    </tbody>
  </table>
</section>

<section aria-labelledby="q2-title">
  <h2 id="q2-title">Quý II</h2>
  <table>
    <caption>Đơn hàng và doanh thu Quý II</caption>
    <thead>
      <tr>
        <th scope="col">Kênh</th>
        <th scope="col">Đơn hàng</th>
        <th scope="col">Doanh thu (triệu đồng)</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Website</th>
        <td>150</td>
        <td>45</td>
      </tr>
      <tr>
        <th scope="row">Ứng dụng</th>
        <td>110</td>
        <td>33</td>
      </tr>
    </tbody>
  </table>
</section>
~~~

Hai bảng riêng có thể dùng `scope` mà không cần liệt kê `headers` cho từng ô. Tuy nhiên, nếu người dùng cần so sánh nhanh **hai quý trên cùng một hàng**, bảng nhiều tầng vẫn có thể hữu ích. Chọn cách trình bày theo **nhiệm vụ so sánh thực tế** của người dùng và kiểm thử với dữ liệu thật.

## 12. Thực hành và tự đối chiếu

### Bài 1 — Chọn `scope` hay `headers`

Hãy xác định cách đánh dấu phù hợp với từng tình huống:

1. Bảng 3 cột: “Sản phẩm”, “Số lượng”, “Giá”; mỗi hàng là một sản phẩm.
2. Bảng báo cáo gồm hai quý, mỗi quý có hai chỉ số “Đơn hàng” và “Doanh thu”.
3. Bảng một cột “Miền Bắc” bao phủ hai hàng “Website” và “Ứng dụng”.
4. Một bảng có tiêu đề cột thay đổi giữa chừng và giá trị cần phân biệt các bộ tiêu đề khác nhau.
5. Một bảng quá phức tạp có 20 cột và nhiều nhóm chỉ số, nhưng người dùng chỉ cần xem riêng từng tháng.

Giải thích vì sao giải pháp tối ưu không luôn là đặt `headers` lên mọi `td`.

### Bài 2 — Sửa các ID sai

Đoạn sau có lỗi:

~~~html
<table>
  <caption>Số lượng bài học</caption>
  <tr>
    <th id="topic">Chủ đề</th>
    <th id="count">Số bài</th>
  </tr>
  <tr>
    <th id="html">HTML</th>
    <td headers="html, count">12</td>
  </tr>
  <tr>
    <th id="css">CSS</th>
    <td headers="html count">8</td>
  </tr>
</table>
~~~

Hãy xác định:

1. Vì sao `headers="html, count"` sai?
2. Vì sao ô chứa `8` không nên có `headers="html count"`?
3. Hãy sửa đúng hai thuộc tính `headers` và thêm `scope` phù hợp cho tiêu đề hàng/cột.

### Bài 3 — Liên kết ba cấp tiêu đề

Cho các tiêu đề và ID đã khai báo trong một bảng:

~~~html
<th id="north" scope="rowgroup">Miền Bắc</th>
<th id="web" scope="row">Website</th>
<th id="q2" scope="colgroup">Quý II</th>
<th id="revenue-q2" scope="col">Doanh thu (triệu đồng)</th>
~~~

Một ô chứa `42` được mô tả là: **Miền Bắc – Website – Quý II – Doanh thu**.

Hãy viết thẻ `<td>` với `headers` có đủ bốn ID liên quan. Nếu ID `north` nằm trong bảng A còn ô dữ liệu nằm ở bảng B, quan hệ đó có hợp lệ không? Vì sao?

### Bài 4 — Tự tạo bảng nhiều tầng

Viết một bảng cho bộ dữ liệu minh họa:

| Loại khách | Tháng 1 – Lượt truy cập | Tháng 1 – Đăng ký | Tháng 2 – Lượt truy cập | Tháng 2 – Đăng ký |
| --- | ---: | ---: | ---: | ---: |
| Mới | 500 | 40 | 620 | 51 |
| Quay lại | 300 | 65 | 340 | 72 |

Yêu cầu:

1. Dùng `<table>` và `<caption>`.
2. Tạo hai tiêu đề nhóm “Tháng 1”/“Tháng 2”, mỗi nhóm bao phủ hai cột.
3. Tạo tiêu đề con “Lượt truy cập” và “Đăng ký” cho từng tháng.
4. Đặt `id` duy nhất cho tất cả tiêu đề cần tham chiếu.
5. Gắn `headers` phù hợp cho **tám ô số**.
6. Thêm `<colgroup>` nếu sử dụng `scope="colgroup"`, và kiểm tra bố cục khi CSS không tải.

### Bài 5 — Kiểm thử theo tình huống lỗi

Dùng bảng trong mục 4 hoặc mục 9, thực hiện:

1. Mở DOM trong Elements để xác nhận `<th>` và `<td>` nằm đúng hàng.
2. Chạy mã kiểm tra `headers` ở mục 10, sau đó cố tình đổi `sales-q1-orders` thành một ID không tồn tại và kiểm tra lỗi được báo.
3. Sửa lại ID và kiểm tra một ô `headers` vẫn tham chiếu **đúng ý nghĩa**, không chỉ đúng sự tồn tại.
4. Chặn CSS và JavaScript: giá trị, caption và quan hệ tiêu đề còn trong HTML không?
5. Nếu có công nghệ hỗ trợ, thử nghe ô “36” và “33”. Nó có được công bố với đúng kênh, quý, chỉ số không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Bảng đơn giản thường dùng `<th scope="col">` cho tiêu đề cột và `<th scope="row">` cho tên hàng. Bảng nhiều quý/chỉ số có thể dùng `scope="colgroup"` kết hợp cấu trúc nhóm cột và `id`/`headers` khi quan hệ nhiều cấp cần chỉ định rõ. Nhóm nhiều hàng có thể dùng `<tbody>` và `scope="rowgroup"`. Tiêu đề thay đổi giữa bảng thường là trường hợp nên dùng `headers`; bảng quá rộng có thể cân nhắc tách nhỏ.

**Bài 2:** Dấu phẩy khiến token khác ID thật; ô `8` trỏ sai sang hàng HTML. Một cách sửa phần tiêu đề và giá trị:

~~~html
<tr>
  <th id="topic" scope="col">Chủ đề</th>
  <th id="count" scope="col">Số bài</th>
</tr>
<tr>
  <th id="html" scope="row">HTML</th>
  <td headers="html count">12</td>
</tr>
<tr>
  <th id="css" scope="row">CSS</th>
  <td headers="css count">8</td>
</tr>
~~~

**Bài 3:**

~~~html
<td headers="north web q2 revenue-q2">42</td>
~~~

Điều kiện: tất cả ID phải trỏ đến `<th>` thuộc **cùng một `<table>`** với ô dữ liệu và không trùng ID trong tài liệu. Nếu `north` thuộc bảng khác, tham chiếu đó không hợp lệ.

**Bài 4 — Khung tham khảo rút gọn:**

~~~html
<table>
  <caption>Lượt truy cập và đăng ký theo tháng</caption>
  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>
  <thead>
    <tr>
      <th rowspan="2" scope="col">Loại khách</th>
      <th id="m1" colspan="2" scope="colgroup">Tháng 1</th>
      <th id="m2" colspan="2" scope="colgroup">Tháng 2</th>
    </tr>
    <tr>
      <th id="m1-visits" scope="col">Lượt truy cập</th>
      <th id="m1-signups" scope="col">Đăng ký</th>
      <th id="m2-visits" scope="col">Lượt truy cập</th>
      <th id="m2-signups" scope="col">Đăng ký</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th id="new-user" scope="row">Mới</th>
      <td headers="new-user m1 m1-visits">500</td>
      <td headers="new-user m1 m1-signups">40</td>
      <td headers="new-user m2 m2-visits">620</td>
      <td headers="new-user m2 m2-signups">51</td>
    </tr>
    <tr>
      <th id="return-user" scope="row">Quay lại</th>
      <td headers="return-user m1 m1-visits">300</td>
      <td headers="return-user m1 m1-signups">65</td>
      <td headers="return-user m2 m2-visits">340</td>
      <td headers="return-user m2 m2-signups">72</td>
    </tr>
  </tbody>
</table>
~~~

**Bài 5:** Kết quả mong đợi là mọi tham chiếu tồn tại đúng trên `<th>` của bảng và **đúng ý nghĩa dữ liệu**; khi CSS hoặc JS không tải, HTML vẫn chứa bảng và các quan hệ tiêu đề. Không dùng kết quả kiểm tra tự động để khẳng định trải nghiệm trình đọc màn hình chắc chắn giống nhau.

</details>

## Ghi nhớ

- Bảng đơn giản: bắt đầu bằng `<caption>`, `<th>`, `<td>` và `scope="row"/"col"`.
- Bảng có nhóm hàng/cột: dùng cấu trúc `<tbody>`/`<colgroup>` và `scope="rowgroup"/"colgroup"` khi phù hợp.
- Bảng nhiều cấp/không đều: gán `id` **duy nhất** cho ô `<th>`, rồi đặt `headers` với **các ID cách nhau bằng khoảng trắng** trên `<td>` hoặc `<th>` cần liên kết.
- Từng ID trong `headers` phải trỏ đúng ô `<th>` **trong cùng bảng**, không trùng, không tự tham chiếu.
- `rowspan` và `colspan` mô tả kích thước ô, **không thay thế quan hệ ngữ nghĩa**.
- Kiểm tra cả **cú pháp, DOM, nội dung thực tế và công nghệ hỗ trợ**. Nếu bảng quá phức tạp, cân nhắc chia thành các bảng nhỏ hơn.
- Giữ tiêu đề, giá trị, đơn vị và liên kết trong HTML. CSS/JavaScript là lớp bổ sung; khi tải lỗi, bảng vẫn phải có thể đọc và hiểu được.

## Tài liệu tham khảo

- [WHATWG HTML Standard — Tables](https://html.spec.whatwg.org/multipage/tables.html)
- [WHATWG HTML Standard — Attributes common to td and th](https://html.spec.whatwg.org/multipage/tables.html#attributes-common-to-td-and-th-elements)
- [W3C WAI — Tables Tutorial](https://www.w3.org/WAI/tutorials/tables/)
- [W3C WAI — Tables with irregular headers](https://www.w3.org/WAI/tutorials/tables/irregular/)
- [W3C WAI — Tables with multi-level headers](https://www.w3.org/WAI/tutorials/tables/multi-level/)
- [W3C WAI — Technique H43: Using id and headers](https://www.w3.org/WAI/WCAG22/Techniques/html/H43)
- [MDN — th: The Table Header element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/th)
- [MDN — td: The Table Data Cell element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/td)

