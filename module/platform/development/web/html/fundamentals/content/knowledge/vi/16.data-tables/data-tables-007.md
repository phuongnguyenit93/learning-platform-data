# rowspan, colspan và ảnh hưởng đến cách hiểu cấu trúc

Một bảng dữ liệu có thể có tiêu đề nhóm trải qua nhiều cột, hoặc một nhãn chung áp dụng cho nhiều hàng. HTML cung cấp thuộc tính `colspan` và `rowspan` trên ô `<td>` hoặc `<th>` để biểu đạt những trường hợp này. Tuy nhiên, **ô nhìn như đã được gộp** không chỉ là vấn đề trang trí: số cột/hàng mà ô chiếm sẽ tác động đến cách trình duyệt dựng lưới bảng và cách người dùng công nghệ hỗ trợ hiểu mối quan hệ giữa tiêu đề với dữ liệu.

Bài này thuộc chương **Bảng dữ liệu** của module **WEB_HTML**. Mục tiêu của module là viết tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, gồm cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời hiểu trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi tải chậm hoặc lỗi. Trong phạm vi bài này, chúng ta tập trung vào **lưới logic của bảng và các quan hệ tiêu đề–ô dữ liệu** khi dùng rowspan/colspan, thay vì chỉ học cách “gộp ô cho đẹp”.

Sau bài học, bạn có thể:

- Giải thích `rowspan` và `colspan` bằng tọa độ hàng/cột của một bảng logic.
- Viết bảng HTML với tiêu đề nhóm cột hoặc nhóm hàng mà **không bỏ sót, chồng lấn hay thêm ô dư**.
- Phân biệt việc gộp ô với ngữ nghĩa của `<th>`, `<td>`, `<caption>`, `scope` và `headers`.
- Dùng `scope="row"`, `scope="col"`, `scope="rowgroup"` và `scope="colgroup"` trong những tình huống phù hợp.
- Biết khi nào phải xây dựng mối liên hệ tiêu đề rõ ràng bằng `id` và `headers` ở bảng phức tạp.
- Kiểm tra bảng bằng trình duyệt và công nghệ hỗ trợ, duy trì nội dung HTML khi CSS/JavaScript hoặc tài nguyên khác không tải được.

## 1. Bảng dữ liệu là một lưới có ý nghĩa, không chỉ là các đường kẻ

Một bảng dữ liệu chuẩn thường gồm:

- `<table>`: toàn bộ bảng.
- `<caption>`: tên hoặc chú thích ngắn giúp người đọc biết bảng nói về gì.
- `<thead>`, `<tbody>`, `<tfoot>`: các nhóm hàng có ý nghĩa khi cần.
- `<tr>`: một hàng trong cấu trúc bảng.
- `<th>`: ô **tiêu đề**, có thể là tiêu đề cột, hàng hoặc nhóm.
- `<td>`: ô **dữ liệu**.

Ví dụ đơn giản, chưa có gộp ô:

```html
<table>
  <caption>Thời lượng ba bài học</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Thời lượng (phút)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc trang</th>
      <td>60</td>
    </tr>
    <tr>
      <th scope="row">Liên kết</th>
      <td>45</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>90</td>
    </tr>
  </tbody>
</table>
```

Mô hình logic:

```text
                  Cột 1                Cột 2
Hàng tiêu đề  | Bài học          | Thời lượng (phút) |
Hàng 1        | Cấu trúc trang   | 60                |
Hàng 2        | Liên kết         | 45                |
Hàng 3        | Biểu mẫu         | 90                |
```

Một trình đọc màn hình hỗ trợ điều hướng bảng có thể cung cấp ngữ cảnh về hàng/cột và các ô tiêu đề liên quan. CSS có thể thêm đường viền, màu nền và khoảng cách; **những kiểu dáng này không thay thế cấu trúc ô và các quan hệ tiêu đề trong HTML**.

## 2. colspan: một ô chiếm nhiều cột

Thuộc tính `colspan` trên `<td>` hoặc `<th>` xác định **số cột mà ô trải qua** trong lưới bảng.

```html
<table>
  <caption>Lịch học theo ngày</caption>
  <thead>
    <tr>
      <th scope="col">Ngày</th>
      <th scope="col">Buổi sáng</th>
      <th scope="col">Buổi chiều</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Thứ Hai</th>
      <td>HTML</td>
      <td>CSS</td>
    </tr>
    <tr>
      <th scope="row">Thứ Ba</th>
      <td colspan="2">Thực hành dự án cả ngày</td>
    </tr>
  </tbody>
</table>
```

Lưới tương ứng:

```text
                   Cột 1        Cột 2                   Cột 3
Hàng tiêu đề   | Ngày     | Buổi sáng             | Buổi chiều  |
Hàng Thứ Hai   | Thứ Hai  | HTML                  | CSS         |
Hàng Thứ Ba    | Thứ Ba   | Thực hành dự án cả ngày (trải 2 cột) |
```

Ở hàng Thứ Ba, `<td colspan="2">` đã chiếm **hai vị trí cột**. Vì vậy, hàng này có **hai phần tử ô trong DOM** (một `<th>` và một `<td>`), nhưng vẫn chiếm **ba cột logic**.

Không thêm một `<td>` rỗng vào cuối hàng Thứ Ba để “đủ ba ô”; làm vậy có thể khiến trình duyệt dựng thêm cột ngoài ý định.

### 2.1. colspan không tự biến ô dữ liệu thành tiêu đề

```html
<!-- Đây vẫn là ô dữ liệu, dù trải qua hai cột. -->
<td colspan="2">Không có buổi học</td>

<!-- Đây là một ô tiêu đề nhóm, trải qua hai cột. -->
<th colspan="2" scope="colgroup">Tuần 1</th>
```

- `colspan` chỉ mô tả **phạm vi cột**.
- `<td>` và `<th>` xác định **vai trò dữ liệu/tiêu đề**.
- `scope="colgroup"` là một cơ chế biểu thị tiêu đề áp dụng cho nhóm cột, cần sử dụng nhất quán với cấu trúc nhóm cột thực tế của bảng.

Đổi `<td>` thành `<th>` chỉ vì muốn chữ đậm là sai mục đích. Nếu cần chữ đậm hoặc căn giữa, hãy dùng CSS.

### 2.2. Giá trị của colspan

Giá trị thông dụng là số nguyên dương, ví dụ `colspan="2"`, `colspan="3"`. Không dùng `colspan="0"` để biểu thị “chiếm tất cả cột còn lại”: đây **không phải cú pháp hợp lệ cho mục đích đó**. Nếu cần trải qua bốn cột thì khai báo rõ `colspan="4"` và kiểm tra lại số cột logic.

Đừng dùng `colspan` để né việc cung cấp dữ liệu: một ô gộp kiểu “Không có dữ liệu cho hai buổi” phải thực sự có ý nghĩa cho cả hai cột; nếu mỗi buổi có trạng thái riêng, giữ các ô riêng sẽ dễ đọc và dễ xử lý hơn.

## 3. rowspan: một ô chiếm nhiều hàng

Thuộc tính `rowspan` trên `<td>` hoặc `<th>` xác định **số hàng mà ô trải qua**.

Ví dụ nhóm hai buổi học theo một ngày:

```html
<table>
  <caption>Chương trình học theo ngày và buổi</caption>
  <thead>
    <tr>
      <th scope="col">Ngày</th>
      <th scope="col">Buổi</th>
      <th scope="col">Chủ đề</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th rowspan="2" scope="rowgroup">Thứ Hai</th>
      <th scope="row">Sáng</th>
      <td>HTML ngữ nghĩa</td>
    </tr>
    <tr>
      <th scope="row">Chiều</th>
      <td>Biểu mẫu</td>
    </tr>
  </tbody>
</table>
```

Trong lưới:

```text
                        Cột 1        Cột 2     Cột 3
Hàng 1 (sáng)        | Thứ Hai ┐   | Sáng   | HTML ngữ nghĩa |
Hàng 2 (chiều)       |        ┘   | Chiều | Biểu mẫu      |
                     ^ một ô rowspan="2"
```

Ở hàng thứ hai trong `<tbody>`, **không có ô mới cho cột “Ngày”** vì cột đó đã bị ô `rowspan="2"` của hàng trước chiếm chỗ.

Nếu viết thêm ô “Thứ Hai” trong hàng Chiều, hàng có thể bị dồn sang phải, làm mất tương ứng giữa tiêu đề cột và dữ liệu.

### 3.1. rowspan với th và td khác nhau thế nào?

```html
<!-- Một ô nhãn chung cho nhóm hàng. -->
<th scope="rowgroup" rowspan="2">Thứ Hai</th>

<!-- Một giá trị dữ liệu áp dụng cho hai hàng. -->
<td rowspan="2">Phòng A</td>
```

Hai ô đều trải qua hai hàng, nhưng một ô là **tiêu đề nhóm hàng**, còn ô kia là **giá trị dữ liệu**. Nếu dùng `<td rowspan="2">` cho tên nhóm hàng, công nghệ hỗ trợ không tự hiểu nó là nhãn tiêu đề chỉ vì nội dung được in đậm bằng CSS.

### 3.2. rowspan="0" nghĩa là gì?

Theo mô hình bảng HTML, `rowspan="0"` có ý nghĩa đặc biệt: ô trải từ hàng hiện tại **đến hết nhóm hàng mà nó thuộc về** (row group), chẳng hạn đến hết `<tbody>` hiện tại. Giá trị này **khác hoàn toàn với `colspan="0"`.

Ví dụ minh họa:

```html
<table>
  <caption>Bài học của một tuần</caption>
  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="0">Tuần 1</th>
      <td>Buổi 1</td>
      <td>HTML</td>
    </tr>
    <tr>
      <td>Buổi 2</td>
      <td>CSS</td>
    </tr>
    <tr>
      <td>Buổi 3</td>
      <td>Biểu mẫu</td>
    </tr>
  </tbody>
</table>
```

Ở ví dụ, `Tuần 1` trải đến hết ba hàng của `<tbody>`. Với bảng nhỏ, ổn định, khai báo `rowspan="3"` cũng dễ kiểm tra. Khi dùng `rowspan="0"`, cần hiểu đúng ranh giới nhóm và **kiểm tra trên các trình duyệt mục tiêu**, nhất là với bảng động.

Lưu ý: các ô rowspan không được dùng để tự ý trải xuyên qua ranh giới các nhóm hàng độc lập như `<thead>` và `<tbody>`; hãy tổ chức nhóm hàng và phạm vi ô một cách nhất quán.

## 4. Lưới logic khác số phần tử trong DOM

Đây là điều quan trọng nhất khi kiểm tra bảng gộp ô: **DOM lưu các phần tử ô theo hàng, còn trình duyệt ánh xạ chúng vào một lưới hai chiều**. Một ô có thể chiếm nhiều “slot” trong lưới mà vẫn chỉ là một phần tử DOM.

Giả sử bảng có ba cột và ba hàng dữ liệu:

```html
<table>
  <caption>Phân công giảng viên</caption>
  <thead>
    <tr>
      <th scope="col">Giảng viên</th>
      <th scope="col">Buổi</th>
      <th scope="col">Chủ đề</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row" rowspan="2">Cô An</th>
      <td>Sáng</td>
      <td>HTML</td>
    </tr>
    <tr>
      <td>Chiều</td>
      <td>CSS</td>
    </tr>
    <tr>
      <th scope="row">Thầy Bình</th>
      <td>Sáng</td>
      <td>Biểu mẫu</td>
    </tr>
  </tbody>
</table>
```

Biểu diễn vị trí logic:

```text
                        Cột 1          Cột 2       Cột 3
Hàng dữ liệu 1      | Cô An (bắt đầu) | Sáng     | HTML     |
Hàng dữ liệu 2      | Cô An (tiếp)    | Chiều    | CSS      |
Hàng dữ liệu 3      | Thầy Bình       | Sáng     | Biểu mẫu |
```

Ở hàng dữ liệu 2, DOM chỉ có hai ô:

```html
<tr>
  <td>Chiều</td>
  <td>CSS</td>
</tr>
```

Vì cột 1 đang bị ô “Cô An” của hàng trước chiếm, ô “Chiều” sẽ nằm ở **cột 2**, không phải cột 1. Nếu một script đếm số con `children` của `<tr>`, kết quả là 2, **không phải số cột logic 3**.

### 4.1. Cách tự kiểm tra một bảng có gộp ô

Khi soạn bảng, có thể lập sơ đồ bằng tay:

1. Xác định **số cột logic** toàn bảng.
2. Đi theo từng hàng từ trái sang phải.
3. Đánh dấu những slot đã bị rowspan từ hàng trước chiếm.
4. Với ô mới, tìm slot còn trống tiếp theo; nếu có colspan, đánh dấu đủ số slot ngang.
5. Với rowspan, đánh dấu các slot cùng cột ở những hàng tiếp theo trong phạm vi hợp lệ.
6. Sau mỗi hàng, kiểm tra không có ô chồng lấn, không có ô thừa làm nở số cột và không bỏ lỗ hổng ngoài ý muốn.

Phương pháp này quan trọng hơn việc chỉ đếm số thẻ `<td>` trên mỗi hàng. **Số phần tử ô trong từng hàng có thể khác nhau mà bảng vẫn có cùng số cột logic**.

## 5. Gộp tiêu đề cột hai tầng bằng colspan và rowspan

Một ứng dụng phổ biến là bảng có tiêu đề **hai tầng**: tầng trên là nhóm “Tuần 1” và “Tuần 2”; tầng dưới là “Sáng” và “Chiều” của từng tuần.

```html
<table>
  <caption>Thời lượng học theo tuần và buổi (phút)</caption>

  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>

  <thead>
    <tr>
      <th scope="col" rowspan="2">Học phần</th>
      <th scope="colgroup" colspan="2">Tuần 1</th>
      <th scope="colgroup" colspan="2">Tuần 2</th>
    </tr>
    <tr>
      <th scope="col">Sáng</th>
      <th scope="col">Chiều</th>
      <th scope="col">Sáng</th>
      <th scope="col">Chiều</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>60</td>
      <td>45</td>
      <td>30</td>
      <td>30</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>45</td>
      <td>60</td>
      <td>45</td>
      <td>30</td>
    </tr>
  </tbody>
</table>
```

Bảng có **năm cột logic**:

```text
                    C1            C2       C3       C4       C5
Tiêu đề tầng 1 | Học phần ┐ |   Tuần 1       |    Tuần 2       |
Tiêu đề tầng 2 |         ┘ | Sáng   | Chiều  | Sáng   | Chiều  |
HTML           | HTML      | 60     | 45     | 30     | 30     |
CSS            | CSS       | 45     | 60     | 45     | 30     |
```

Trong ví dụ:

- `rowspan="2"` trên “Học phần” chiếm cả hai hàng tiêu đề.
- Mỗi `colspan="2"` trên “Tuần 1”/“Tuần 2” chiếm hai cột thuộc nhóm đó.
- `<colgroup span="2">` mô tả từng **nhóm cột**, phối hợp với `scope="colgroup"` ở tiêu đề nhóm.
- `scope="col"` dùng cho các tiêu đề “Sáng”/“Chiều” của từng cột.
- `scope="row"` dùng cho tiêu đề “HTML” và “CSS” của mỗi hàng dữ liệu.

### 5.1. Tại sao cần cả colgroup và scope?

`colspan` xác định kích thước ô trên lưới, nhưng tự nó **không nói rằng ô đó là tiêu đề cho cả một nhóm cột**. `<colgroup>` nêu nhóm cột ở cấp cấu trúc bảng, còn `scope="colgroup"` biểu đạt mối liên hệ của ô tiêu đề với nhóm cột tương ứng.

`<colgroup>` cũng có thể được dùng để định dạng nhóm cột thông qua CSS, nhưng trong ví dụ này mục đích chính là làm cấu trúc nhóm rõ ràng. Cần bảo đảm các nhóm khai báo **khớp với vị trí thực tế của các ô**.

Một lưu ý thực tiễn: cách công nghệ hỗ trợ công bố các mức tiêu đề phức tạp có thể khác nhau. Với bảng nhiều tầng cần độ chính xác cao, hãy thử trình đọc màn hình; nếu cơ chế tự động và `scope` không đủ rõ, cân nhắc giải pháp `headers`/`id` như mục 7.

## 6. Gộp nhãn nhóm hàng bằng rowspan và rowgroup

Khi bảng chia các hàng thành nhóm, dùng các `<tbody>` riêng để biểu đạt ranh giới nhóm. Nếu tên nhóm hàng cần áp dụng cho nhiều dòng, có thể dùng `<th scope="rowgroup" rowspan="...">`.

```html
<table>
  <caption>Lộ trình học theo tuần</caption>
  <thead>
    <tr>
      <th scope="col">Tuần</th>
      <th scope="col">Buổi</th>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời lượng (phút)</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Tuần 1</th>
      <th scope="row">Buổi 1</th>
      <td>Cấu trúc HTML</td>
      <td>60</td>
    </tr>
    <tr>
      <th scope="row">Buổi 2</th>
      <td>Liên kết và hình ảnh</td>
      <td>90</td>
    </tr>
  </tbody>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Tuần 2</th>
      <th scope="row">Buổi 3</th>
      <td>Biểu mẫu</td>
      <td>60</td>
    </tr>
    <tr>
      <th scope="row">Buổi 4</th>
      <td>Bảng dữ liệu</td>
      <td>90</td>
    </tr>
  </tbody>
</table>
```

Hai `<tbody>` là **hai nhóm hàng độc lập**. Ô “Tuần 1” chỉ trải hai hàng của nhóm đầu, và “Tuần 2” chỉ trải hai hàng của nhóm thứ hai. Các nhãn Buổi 1–4 sử dụng `scope="row"` để đặt tên từng hàng cụ thể.

### 6.1. Đừng nhầm nhóm hàng với dữ liệu bị lặp

Đôi khi bảng có hai hàng đều ghi “Tuần 1”. Nếu việc lặp tên khiến bảng dài và nhóm hàng thật sự chung một chủ đề, rowspan có thể giúp bố cục gọn. Nhưng **không phải lúc nào gộp cũng tốt hơn**.

Ví dụ khi bảng cần sắp xếp độc lập từng dòng theo điểm số, một ô “Tuần 1” trải nhiều hàng có thể làm logic sắp xếp phức tạp. Khi các bản ghi sẽ được lọc, sắp xếp hoặc xuất CSV, **lặp lại giá trị nhóm trong từng hàng dữ liệu** đôi khi đơn giản và ít gây hiểu nhầm hơn.

Chọn gộp ô khi nó phản ánh mối quan hệ dữ liệu thật, không chỉ để giảm số chữ nhìn thấy.

## 7. Khi scope chưa đủ: liên kết tiêu đề bằng id và headers

Với bảng hai tầng đơn giản, `scope` thường đủ để biểu đạt nhiều quan hệ tiêu đề. Nhưng có những bảng **nhiều chiều, tiêu đề không đều, nhóm chồng nhau hoặc cách tổ chức khó suy luận**. Trong các tình huống này, HTML hỗ trợ liên kết tường minh bằng:

- `id` trên các ô `<th>` để đặt định danh duy nhất.
- `headers` trên `<td>` (và khi cần trên `<th>`) chứa **danh sách các ID của ô tiêu đề liên quan**, cách nhau bằng dấu cách.

Ví dụ bảng kết quả với hai nhóm kỳ và hai kỹ năng:

```html
<table>
  <caption>Điểm kỹ năng theo kỳ (thang điểm 10)</caption>

  <thead>
    <tr>
      <th id="h-hoc-vien" rowspan="2" scope="col">Học viên</th>
      <th id="h-ky-1" colspan="2">Kỳ 1</th>
      <th id="h-ky-2" colspan="2">Kỳ 2</th>
    </tr>
    <tr>
      <th id="h-k1-doc">Đọc</th>
      <th id="h-k1-viet">Viết</th>
      <th id="h-k2-doc">Đọc</th>
      <th id="h-k2-viet">Viết</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th id="r-lan" scope="row">Lan</th>
      <td headers="r-lan h-ky-1 h-k1-doc">8</td>
      <td headers="r-lan h-ky-1 h-k1-viet">7</td>
      <td headers="r-lan h-ky-2 h-k2-doc">9</td>
      <td headers="r-lan h-ky-2 h-k2-viet">8</td>
    </tr>
    <tr>
      <th id="r-minh" scope="row">Minh</th>
      <td headers="r-minh h-ky-1 h-k1-doc">7</td>
      <td headers="r-minh h-ky-1 h-k1-viet">8</td>
      <td headers="r-minh h-ky-2 h-k2-doc">8</td>
      <td headers="r-minh h-ky-2 h-k2-viet">9</td>
    </tr>
  </tbody>
</table>
```

Ví dụ ô điểm `8` ở hàng Lan, cột Đọc của Kỳ 1:

```html
<td headers="r-lan h-ky-1 h-k1-doc">8</td>
```

Quan hệ được chỉ định tường minh là: **Lan → Kỳ 1 → Đọc → 8**. Người dùng công nghệ hỗ trợ có thể nhận được ngữ cảnh phù hợp ngay cả khi tiêu đề nhiều tầng khó suy luận. Mức độ đọc và thứ tự công bố còn phụ thuộc công nghệ hỗ trợ, nên cần kiểm thử.

**Quy tắc dùng headers:**

1. Mỗi token trong `headers` phải trỏ tới một ID **có thật và duy nhất**, thường là một ô `<th>` liên quan.
2. Dùng **dấu cách** giữa các ID, không dùng dấu phẩy.
3. Không tham chiếu nhầm `id` của một phần tử khác không phải tiêu đề bảng chỉ vì tên trùng.
4. Duy trì liên kết khi dữ liệu hoặc cột thay đổi. Nếu script xóa/đổi ID của tiêu đề nhưng quên sửa `headers`, ngữ cảnh sẽ sai.
5. Không cần thêm `headers` dài dòng cho mọi ô trong bảng hai cột đơn giản đã có `scope` rõ ràng.

### 7.1. headers có làm bảng “thông minh” tự động không?

Không. `headers` chỉ cung cấp **quan hệ tiêu đề** cho ô. Nó không tính tổng, không tự phân loại dữ liệu, không thay đổi colspan/rowspan, và không tạo tính năng sắp xếp hay lọc. Những chức năng này cần được thiết kế riêng; nếu dùng JavaScript, vẫn phải cập nhật đúng cấu trúc và quan hệ tiêu đề.

## 8. Caption, tiêu đề, chú thích và nội dung có ý nghĩa

Một bảng phức tạp sẽ khó hiểu nếu chỉ có các số, dù rowspan/colspan hoàn toàn đúng. Người đọc cần biết:

- Bảng dùng để trả lời câu hỏi gì?
- Các giá trị đo theo đơn vị nào?
- Có các nhóm cột/hàng nào?
- Dấu “—”, ô trống hoặc số 0 mang nghĩa gì?
- Có nguồn, thời điểm hoặc giả định nào ảnh hưởng cách diễn giải không?

`<caption>` cung cấp tên bảng:

```html
<table>
  <caption>
    Kết quả học tập theo tuần, đơn vị điểm trên thang 10
  </caption>
  <thead>
    <tr>
      <th scope="col">Tuần</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Tuần 1</th><td>7</td></tr>
    <tr><th scope="row">Tuần 2</th><td>9</td></tr>
  </tbody>
</table>
```

Một đoạn mô tả ngay trước hoặc sau bảng có thể giải thích quy ước “—” là không áp dụng chứ không phải số 0. Nếu bảng quá phức tạp, có thể **tách thành nhiều bảng nhỏ** với caption riêng thay vì cố gộp quá nhiều tiêu đề. Đừng dùng `colspan` chỉ để tạo một dòng văn bản giả làm caption; dùng `<caption>` đúng ngữ nghĩa sẽ rõ hơn.

### 8.1. Tránh dùng bảng để căn bố cục trang

Một bảng có rowspan/colspan để đặt thanh điều hướng bên trái, ảnh bên phải và footer trải ngang **không phải bảng dữ liệu**. Dùng CSS Grid hoặc Flexbox cho bố cục, và dùng HTML ngữ nghĩa phù hợp như `<main>`, `<nav>`, `<section>`.

Chỉ sử dụng `<table>` khi nội dung có quan hệ **hàng–cột** thật; dùng `<th>` để đánh dấu tiêu đề, chứ không phải để tạo chữ đậm.

## 9. Bảng gộp ô trên màn hình hẹp

Bảng nhiều cột hoặc nhiều ô gộp có thể rộng hơn màn hình điện thoại. Cách đơn giản để giữ cấu trúc bảng là cho phép **cuộn ngang vùng chứa**, thay vì ép các ô thành thẻ riêng và làm mất quan hệ hàng/cột.

```html
<div class="bang-cuon">
  <table>
    <caption>Thời lượng học theo tuần và buổi (phút)</caption>
    <thead>
      <tr>
        <th scope="col" rowspan="2">Chủ đề</th>
        <th colspan="2">Tuần 1</th>
        <th colspan="2">Tuần 2</th>
      </tr>
      <tr>
        <th scope="col">Sáng</th>
        <th scope="col">Chiều</th>
        <th scope="col">Sáng</th>
        <th scope="col">Chiều</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">HTML</th>
        <td>60</td><td>45</td><td>30</td><td>30</td>
      </tr>
    </tbody>
  </table>
</div>
```

```css
.bang-cuon {
  max-width: 100%;
  overflow-x: auto;
}

.bang-cuon table {
  border-collapse: collapse;
  min-width: 38rem;
}

.bang-cuon th,
.bang-cuon td {
  border: 1px solid #777;
  padding: 0.5rem 0.75rem;
  text-align: left;
  vertical-align: top;
}
```

Lưu ý:

- CSS không thay đổi các quan hệ colspan/rowspan hoặc các phần tử `<th>`/`<td>`.
- Vùng cuộn cần **có thể thao tác bằng bàn phím** khi bảng rộng hơn khung. Hành vi mặc định khác nhau giữa trình duyệt; nếu cần làm vùng cuộn nhận focus, thử `tabindex="0"` trên vùng chứa và đặt tên rõ cho vùng, nhưng tránh tạo điểm dừng Tab thừa khi bảng không cần cuộn.
- Không tự ý dùng CSS `display: block` lên mọi `<tr>` hoặc biến mọi `<td>` thành thẻ trình bày riêng mà không đánh giá ảnh hưởng đến cấu trúc bảng trong cây tiếp cận.
- Không ẩn các ô tiêu đề `<th>` bằng `display: none` chỉ để tiết kiệm diện tích; việc này có thể làm mất ngữ cảnh dữ liệu.
- Khi nội dung quá nhiều cột, có thể thiết kế một phiên bản tóm tắt riêng nhưng phải giữ dữ liệu, nhãn và quan hệ cần thiết.

## 10. Browser phân tích bảng như thế nào và điều gì xảy ra khi tài nguyên lỗi?

Trình duyệt nhận HTML, phân tích các thẻ và xây dựng **DOM**. Trong DOM, `<tr>` vẫn chứa các phần tử `<th>`/`<td>` theo thứ tự mã nguồn; các thuộc tính `rowspan`/`colspan` được gắn với từng ô. Trình duyệt sau đó xây dựng mô hình lưới bảng phục vụ layout và xác định quan hệ tiêu đề.

Ví dụ, với:

```html
<tr>
  <th rowspan="2">Nhóm A</th>
  <td>Giá trị 1</td>
</tr>
<tr>
  <td>Giá trị 2</td>
</tr>
```

DOM không “sinh thêm” một `<th>` thứ hai trong hàng dưới. Vị trí của “Nhóm A” ở hàng dưới là **ô logic được bao phủ** bởi rowspan của phần tử `<th>` ở hàng trước.

Nếu JavaScript đọc `row.cells.length` để suy ra số cột logic, nó sẽ cho kết quả dễ gây nhầm. Ví dụ `row.cells.length` trả số phần tử ô trực tiếp trong hàng, không tính những vị trí bị ô từ hàng khác chiếm.

### 10.1. Câu chuyện khi tải chậm hoặc lỗi

| Tình huống | Điều vẫn có thể dùng được | Việc nên làm |
| --- | --- | --- |
| CSS không tải | HTML bảng có caption, các hàng, ô và thuộc tính span vẫn mang ngữ nghĩa. | Bảo đảm thứ tự ô trong mã nguồn hợp lý, không dựa vào màu để phân biệt nhóm. |
| JavaScript không chạy | Bảng dữ liệu viết sẵn trong HTML vẫn có nội dung và quan hệ tiêu đề. | Đừng phụ thuộc script để tạo mọi dữ liệu quan trọng nếu có thể cung cấp HTML ban đầu. |
| Phông chữ hoặc biểu tượng tải chậm | Văn bản và ô bảng vẫn tồn tại; bố cục có thể điều chỉnh theo độ rộng chữ. | Tránh kích thước ô quá cứng; kiểm tra cuộn ngang và xê dịch bố cục. |
| Hình ảnh trong ô không tải | Nội dung bằng chữ, caption và tiêu đề bảng vẫn có. | Thêm `alt` thích hợp cho hình mang thông tin, không dùng hình thay cho nhãn quan trọng. |
| Dữ liệu cần gọi API nhưng API lỗi | Những hàng chưa tải sẽ thiếu nếu không có dự phòng. | Có thông báo lỗi rõ, trạng thái tải và lối xem/tải dữ liệu khác khi phù hợp. |
| Người dùng phóng to và màn hình hẹp | Mối quan hệ HTML không thay đổi, nhưng bảng có thể rộng. | Dùng vùng cuộn ngang và kiểm tra bằng bàn phím/trình đọc màn hình. |

Nếu bảng chỉ được tạo sau khi một script chạy và script bị lỗi, toàn bộ cấu trúc có thể không xuất hiện. Với dữ liệu cốt lõi của bài học, cung cấp bảng HTML thực tế trong phản hồi hoặc một phương án nội dung HTML dự phòng là cách bền vững hơn.

## 11. Những vấn đề đặc biệt của bảng động, sắp xếp và xuất dữ liệu

Thuộc tính span làm lưới phức tạp hơn khi dữ liệu thay đổi.

### 11.1. Thêm hoặc xóa hàng trong một nhóm rowspan

Giả sử ô “Tuần 1” có `rowspan="2"` và nhóm có đúng hai hàng. Nếu người dùng thêm một buổi thứ ba:

- Nếu vẫn giữ rowspan=2, nhãn “Tuần 1” có thể không còn áp dụng cho hàng thứ ba theo lưới.
- Nếu thêm ô nhóm mới không đúng vị trí, bảng có thể có cột thừa.
- Nếu nhóm dùng một `<tbody>` riêng, có thể cân nhắc `rowspan="0"` trong trường hợp phù hợp, nhưng vẫn cần kiểm tra lưới và hỗ trợ trình duyệt.

Khi script thay đổi bảng, hãy cập nhật **số span**, vị trí các ô và **liên kết headers/id** đồng bộ; không chỉ thay nội dung chữ.

### 11.2. Sắp xếp có thể phá nhóm

Một bảng có rowspan cho "Tuần 1" rồi "Tuần 2" sẽ dễ bị sai khi script sắp xếp từng `<tr>` độc lập theo thời lượng. Hàng đầu trong nhóm mới có thể không còn đúng với ô rowspan, và những hàng còn lại có thể bị kéo ra khỏi nhóm.

Hai hướng xử lý:

1. **Sắp xếp theo nhóm**: giữ các hàng cùng tuần là một đơn vị và tái tạo bảng/span đúng khi đổi thứ tự.
2. **Tránh rowspan ở dữ liệu cần sắp xếp độc lập**: lặp lại cột "Tuần" trên từng hàng để mỗi bản ghi có ý nghĩa riêng.

Đừng hy sinh khả năng đọc dữ liệu chỉ để giảm các giá trị lặp nhìn thấy.

### 11.3. Xuất CSV và đọc dữ liệu bằng script

CSV là định dạng các hàng và trường tuyến tính, **không có khái niệm rowspan/colspan HTML**. Nếu xuất bảng có ô gộp, cần quyết định cách trải dữ liệu:

- Lặp lại giá trị nhóm cho mỗi bản ghi, ví dụ "Tuần 1" xuất hiện trên hai hàng.
- Với tiêu đề nhóm “Tuần 1 → Sáng”, tạo tên cột rõ như `tuan_1_sang`.
- Bảo đảm dữ liệu trống/không áp dụng được phân biệt với giá trị 0.

Với JS, các API như `HTMLTableCellElement.colSpan` và `rowSpan` cho biết giá trị span đã phân tích của ô, nhưng không thay thế việc tính lưới có các vị trí bị chiếm bởi span từ hàng khác. Khi bài toán cần xuất hoặc xử lý dữ liệu phức tạp, thường nên lưu **mô hình dữ liệu có cấu trúc độc lập với DOM**, rồi dựng bảng từ mô hình đó.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Ghi `colspan="2"` nhưng vẫn thêm đủ các ô như chưa gộp | Hàng có thể vượt số cột logic | Trừ các slot đã bị ô gộp chiếm. |
| Quên rằng rowspan đã chiếm cột trong hàng sau | Các ô phía sau có thể lệch sang cột khác | Vẽ lưới, đánh dấu slot bị chiếm trước khi thêm ô. |
| Dùng `colspan="0"` để “lấy tất cả cột” | Không đúng cách khai báo span cột | Dùng số nguyên dương đúng số cột. |
| Nhầm `rowspan="0"` với “không gộp” | Ô có thể trải đến cuối nhóm hàng | Chỉ dùng khi thực sự muốn bao trùm phần còn lại của row group. |
| Dùng `<td rowspan>` cho nhãn nhóm hàng | Ngữ nghĩa tiêu đề không được biểu đạt rõ | Dùng `<th>` với `scope` phù hợp. |
| Dùng `<th>` chỉ để chữ đậm | Công nghệ hỗ trợ có thể hiểu dữ liệu như tiêu đề | Giữ `<td>` và định dạng bằng CSS. |
| Gộp quá nhiều cột mà không có caption/nhãn nhóm | Người đọc khó hiểu ô số thuộc kỳ, buổi nào | Thêm caption, tiêu đề nhóm; cân nhắc chia bảng. |
| `headers` tham chiếu ID sai hoặc trùng | Mối liên hệ tiêu đề không rõ/sai | Kiểm tra ID duy nhất, được cập nhật cùng dữ liệu. |
| Rowspan vượt ranh giới nhóm hàng dự kiến | Lưới có thể bị xử lý không như ý | Tổ chức `<tbody>` và phạm vi ô nhất quán. |
| Sắp xếp hàng có rowspan như các hàng độc lập | Ô nhóm không còn tương ứng với dữ liệu | Sắp xếp theo nhóm hoặc bỏ rowspan. |
| Đếm số `<td>` trên hàng để suy số cột | Không tính các slot do span chiếm | Dùng lưới logic khi cần xử lý dữ liệu. |
| Dùng bảng chỉ để dàn trang | Thông báo quan hệ hàng/cột sai với công nghệ hỗ trợ | Dùng CSS Grid/Flexbox và phần tử ngữ nghĩa khác. |
| Ẩn header để vừa màn hình | Mất nhãn dữ liệu cần thiết | Giữ header, dùng vùng cuộn ngang hoặc phương án bố cục dễ tiếp cận. |

## 13. Thực hành: sửa bảng gộp ô và giải thích lưới

**Bối cảnh:** Website học HTML cần một bảng lịch thực hành gồm **hai tuần**, mỗi tuần có **hai buổi**. Bảng gồm bốn cột logic: **Tuần**, **Buổi**, **Chủ đề**, **Thời lượng (phút)**. Dữ liệu cho bài tập:

| Tuần | Buổi | Chủ đề | Thời lượng |
| --- | --- | --- | ---: |
| Tuần 1 | Buổi 1 | Cấu trúc HTML | 60 |
| Tuần 1 | Buổi 2 | Liên kết và URL | 45 |
| Tuần 2 | Buổi 3 | Biểu mẫu | 90 |
| Tuần 2 | Buổi 4 | Bảng dữ liệu | 60 |

**Yêu cầu A — Bảng nhóm hàng:**

1. Tạo `<table>` có caption "Lịch thực hành HTML trong hai tuần".
2. Tạo `<thead>` chứa bốn `<th scope="col">` đúng tên và đơn vị.
3. Tạo **hai `<tbody>`**, mỗi nhóm tương ứng một tuần.
4. Trong hàng đầu của mỗi nhóm, tạo `<th scope="rowgroup" rowspan="2">` chứa tên tuần.
5. Tạo `<th scope="row">` cho các nhãn Buổi 1–4; dữ liệu chủ đề và thời lượng dùng `<td>`.
6. Đảm bảo hàng thứ hai của mỗi tuần **không chứa ô Tuần thứ hai**, vì đã được rowspan bao phủ.

**Yêu cầu B — Bảng nhóm cột:**

Thực hiện một bảng thứ hai với năm cột logic: **Học phần**, **Tuần 1 Sáng**, **Tuần 1 Chiều**, **Tuần 2 Sáng**, **Tuần 2 Chiều**. Dữ liệu:

| Học phần | Tuần 1 Sáng | Tuần 1 Chiều | Tuần 2 Sáng | Tuần 2 Chiều |
| --- | ---: | ---: | ---: | ---: |
| HTML | 60 | 45 | 30 | 30 |
| CSS | 30 | 45 | 60 | 45 |

Hãy dựng phần tiêu đề **hai tầng** bằng một `<th rowspan="2">` cho "Học phần", hai `<th colspan="2">` cho "Tuần 1"/"Tuần 2", và bốn `<th scope="col">` cho “Sáng”/“Chiều”. Nếu dùng `scope="colgroup"`, khai báo `<colgroup>` tương ứng.

**Yêu cầu C — Kiểm thử:**

1. Vẽ lưới logic của hai bảng trước khi mở trình duyệt; đánh dấu slot nào đã bị gộp.
2. Tạm thời thêm một `<td>` rỗng vào hàng thứ hai của Tuần 1 trong bản thử nghiệm; giải thích sự lệch lưới rồi xóa nó.
3. Xem bảng khi tắt CSS; xác minh tiêu đề và thứ tự dữ liệu vẫn hiểu được.
4. Dùng bàn phím và, nếu có, trình đọc màn hình để kiểm tra quan hệ hàng/cột.
5. Thu nhỏ viewport; dùng CSS cuộn ngang nếu cần, không xóa các ô tiêu đề quan trọng.
6. Giả định cần xuất dữ liệu bảng A thành CSV: mô tả vì sao cần ghi lại "Tuần 1" và "Tuần 2" trong các bản ghi tương ứng.

### Gợi ý tự đối chiếu sau khi làm bài

Trong bảng A, hàng đầu mỗi nhóm `<tbody>` chứa bốn phần tử ô (Tuần, Buổi, Chủ đề, Thời lượng). Hàng thứ hai chứa **ba** phần tử ô mới (Buổi, Chủ đề, Thời lượng), nhưng lưới vẫn có **bốn cột** vì ô Tuần từ hàng trước đã chiếm cột đầu.

Mẫu nhóm Tuần 1:

```html
<tbody>
  <tr>
    <th scope="rowgroup" rowspan="2">Tuần 1</th>
    <th scope="row">Buổi 1</th>
    <td>Cấu trúc HTML</td>
    <td>60</td>
  </tr>
  <tr>
    <th scope="row">Buổi 2</th>
    <td>Liên kết và URL</td>
    <td>45</td>
  </tr>
</tbody>
```

Bảng B có **năm cột logic** mặc dù hàng tiêu đề tầng trên chỉ có ba phần tử `<th>` (một ô rowspan và hai ô colspan). Hàng tiêu đề tầng dưới có **bốn** ô mới vì slot của cột Học phần đã được rowspan chiếm.

### Câu hỏi kiểm tra hiểu biết

1. `colspan="3"` nghĩa là có ba phần tử `<td>` mới trong DOM hay một ô chiếm ba cột?
2. Vì sao hàng thứ hai của bảng có ô `rowspan="2"` thường có ít phần tử ô hơn hàng thứ nhất?
3. `<td colspan="2">` và `<th colspan="2">` khác nhau về ý nghĩa gì?
4. Khi nào `scope="rowgroup"` phù hợp hơn `scope="row"`?
5. `rowspan="0"` và `colspan="0"` có giống nhau không?
6. Một bảng có hai tầng tiêu đề và nhiều nhóm phức tạp có thể cần thuộc tính nào để chỉ rõ những tiêu đề liên quan trực tiếp đến mỗi ô?
7. Việc dùng `display: none` để giấu tất cả `<th>` trên điện thoại có rủi ro gì?
8. Nếu mỗi hàng dữ liệu phải được sắp xếp độc lập theo điểm, có nên gộp ô nhãn nhóm bằng rowspan không?
9. Trong ví dụ bảng A, khi xuất CSV nên ghi ô “Tuần” ở hàng thứ hai như thế nào?
10. Vì sao một bảng HTML được viết đầy đủ vẫn hữu ích khi JavaScript bị lỗi?

**Đối chiếu nhanh:** (1) Một phần tử ô chiếm ba cột logic. (2) Slot đã được rowspan từ hàng trước bao phủ. (3) `td` là dữ liệu, `th` là tiêu đề. (4) Khi nhãn áp dụng cho cả nhóm hàng, thường có `<tbody>` tương ứng. (5) Không: rowspan=0 trải đến cuối nhóm hàng, còn colspan=0 không phải cú pháp dùng để trải hết cột. (6) `id` trên `<th>` và `headers` trên ô liên quan. (7) Có thể làm mất quan hệ ngữ nghĩa/khả năng tiếp cận. (8) Thường nên cân nhắc lặp lại giá trị nhóm để các hàng độc lập. (9) Lặp lại giá trị tuần tương ứng trong mỗi bản ghi CSV. (10) DOM và nội dung bảng có sẵn, không phụ thuộc script để hiển thị dữ liệu cốt lõi.

## 14. Tổng kết

- `colspan` và `rowspan` làm **một ô chiếm nhiều slot lưới** nhưng không tạo thêm phần tử ô trong DOM; số ô của mỗi hàng có thể khác số cột logic.
- `colspan` dùng số nguyên dương, còn `rowspan="0"` có ý nghĩa đặc biệt là trải đến hết nhóm hàng.
- **Gộp ô không tự gắn quan hệ tiêu đề**: hãy dùng `<th>`, `scope`, `<thead>`, `<tbody>`, `<colgroup>` và khi cần `headers`/`id` để diễn đạt cấu trúc thực.
- Caption, nhãn, đơn vị, dữ liệu và thứ tự DOM rõ ràng giúp bảng đọc được bằng công nghệ hỗ trợ và khi CSS/JavaScript không hoạt động.
- Chỉ dùng gộp ô khi phản ánh quan hệ dữ liệu thật; luôn kiểm tra bảng ở chế độ màn hình hẹp, thử bàn phím và cân nhắc ảnh hưởng đến việc sắp xếp, lọc, xuất dữ liệu.

