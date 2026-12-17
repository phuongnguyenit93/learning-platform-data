# Đơn giản hóa bảng nhiều tầng và cung cấp giải thích cần thiết

Một bảng dữ liệu có thể bắt đầu bằng vài cột đơn giản rồi dần phức tạp: **tiêu đề cột chia thành nhiều tầng**, tên nhóm kéo dài qua nhiều hàng, ô được gộp bằng `colspan` hoặc `rowspan`, đơn vị đo nằm trong một góc bảng, còn các ký hiệu “—”, “*”, “(1)” không được giải thích. Người nhìn trên màn hình rộng có thể dựa vào đường kẻ và vị trí để suy đoán, nhưng người dùng trình đọc màn hình, màn hình nhỏ hoặc người chỉ đọc nội dung khi CSS không tải sẽ gặp nhiều khó khăn.

Giải pháp tốt không phải mặc định thêm thật nhiều thuộc tính ARIA. **Trước tiên hãy đơn giản hóa cấu trúc dữ liệu**, chỉ giữ các tầng tiêu đề thật sự cần thiết. Sau đó đánh dấu quan hệ hàng–cột bằng HTML gốc và **viết rõ bối cảnh, đơn vị, cách tính cùng ý nghĩa các ký hiệu**.

Bài học thuộc chương **Bảng dữ liệu** trong module **WEB_HTML**. Mục tiêu là tạo tài liệu HTML có ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích HTML thành DOM, đồng thời bảo đảm số liệu và lời giải thích vẫn đọc được khi CSS, JavaScript hoặc tài nguyên ngoài tải chậm hay gặp lỗi.

Sau bài này, bạn có thể:

1. Nhận biết một bảng nhiều tầng và phân biệt **độ phức tạp của dữ liệu** với **độ phức tạp do bố cục**.
2. Chọn cách đơn giản hóa: chia thành nhiều bảng, chuyển nhóm cột thành các hàng, lặp tên nhóm hoặc tách tổng quan khỏi chi tiết.
3. Dùng `caption`, `th`, `scope="col"`, `scope="row"`, `thead`, `tbody` và `tfoot` cho bảng dễ hiểu.
4. Giải thích khi nào cần `colspan`, `rowspan`, `id`/`headers`, và giới hạn của chúng đối với bảng phức tạp.
5. Viết chú giải về **đơn vị, kỳ đo, nguồn dữ liệu, giá trị thiếu, tổng và ngoại lệ** bên ngoài hoặc trong bảng.
6. Kiểm thử bảng trên màn hình hẹp, với bàn phím và trình đọc màn hình, kể cả khi kiểu dáng/script không có.

## 1. Khi nào một bảng trở thành “nhiều tầng”?

Xét báo cáo giả định về số học viên của hai khóa học, qua hai quý. Mỗi quý có hai chỉ số: **Đăng ký** và **Hoàn thành**.

| Khóa học | Quý I — Đăng ký | Quý I — Hoàn thành | Quý II — Đăng ký | Quý II — Hoàn thành |
| --- | ---: | ---: | ---: | ---: |
| HTML | 120 | 90 | 150 | 125 |
| CSS | 100 | 70 | 130 | 95 |

Các con số là **dữ liệu minh họa**, không phải kết quả thực tế của một đơn vị đào tạo.

Người thiết kế có thể muốn gộp tiêu đề cho gọn:

~~~html
<table>
  <caption>Số học viên theo khóa học và quý</caption>
  <thead>
    <tr>
      <th rowspan="2">Khóa học</th>
      <th colspan="2">Quý I</th>
      <th colspan="2">Quý II</th>
    </tr>
    <tr>
      <th>Đăng ký</th>
      <th>Hoàn thành</th>
      <th>Đăng ký</th>
      <th>Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>HTML</th>
      <td>120</td><td>90</td><td>150</td><td>125</td>
    </tr>
    <tr>
      <th>CSS</th>
      <td>100</td><td>70</td><td>130</td><td>95</td>
    </tr>
  </tbody>
</table>
~~~

Ví dụ này **có hai tầng tiêu đề cột**:

~~~text
                     ┌────────── Quý I ──────────┐ ┌───────── Quý II ──────────┐
Khóa học             Đăng ký          Hoàn thành    Đăng ký          Hoàn thành
HTML                    120                90         150               125
CSS                     100                70         130                95
~~~

Khi nhìn vào số **125**, người dùng cần kết hợp ít nhất ba thông tin:

- Hàng: khóa học **HTML**.
- Nhóm cột: **Quý II**.
- Chỉ số thuộc nhóm: **Hoàn thành**.

Nếu công nghệ hỗ trợ không xác định được cả ba mối liên hệ, việc nghe riêng “125” sẽ không đủ. Việc có `colspan` và `rowspan` cũng **không tự bảo đảm** mọi công nghệ hỗ trợ đọc đúng toàn bộ quan hệ.

### Bảng nhiều tầng không phải lúc nào cũng sai

Các nhóm cột có thể giúp người nhìn so sánh nhanh trên màn hình rộng. Nhưng trước khi giữ chúng, hãy hỏi: **người dùng thực sự muốn so sánh điều gì?** Nếu có cách biểu diễn số liệu với tiêu đề một tầng mà vẫn trả lời được câu hỏi chính, cấu trúc đơn giản thường dễ đọc, dễ kiểm thử và dễ duy trì hơn.

## 2. Vì sao bảng nhiều tầng khó dùng hơn?

Một bảng phức tạp tạo ra một số loại khó khăn khác nhau:

| Tình huống | Khó khăn thường gặp |
| --- | --- |
| **Trình đọc màn hình** | Cần xác định nhiều tiêu đề ứng với mỗi ô; bảng nhiều ô gộp có thể tạo quan hệ khó nhận diện. |
| **Màn hình hẹp** | Nhiều cột buộc người dùng cuộn ngang và khó giữ thông tin hàng/cột đang xem. |
| **Phóng to chữ** | Tiêu đề dài xuống dòng, làm tăng chiều cao hàng và khó đối chiếu các nhóm. |
| **Tắt CSS** | Màu nền, đường viền hoặc canh lề dùng để biểu thị nhóm biến mất; cấu trúc HTML phải còn thể hiện được ý nghĩa. |
| **Sao chép/xuất dữ liệu** | Ô gộp khiến mỗi dòng dữ liệu không có nhãn hoàn chỉnh khi chuyển sang định dạng phẳng. |
| **Lọc/sắp xếp bằng JavaScript** | Khi nội dung thay đổi, tiêu đề gộp và hàng dữ liệu có thể không còn khớp. |
| **Bảo trì** | Thêm một quý hoặc một chỉ số có thể buộc sửa đồng thời `colspan`, `rowspan`, độ rộng và quan hệ header. |

Nội dung chính của một bảng dữ liệu là **quan hệ giữa các giá trị**, không phải màu sắc hay vị trí của đường kẻ. Đánh dấu HTML phải đủ rõ để các mối quan hệ ấy vẫn có thể được xác định khi cách hiển thị thay đổi.

### Đừng dùng bảng chỉ để dàn trang

~~~html
<!-- Không phù hợp khi chỉ muốn ảnh ở trái và văn bản ở phải -->
<table>
  <tr>
    <td><img src="/images/course.jpg" alt=""></td>
    <td><h2>Giới thiệu khóa học</h2><p>Nội dung...</p></td>
  </tr>
</table>
~~~

Đây là **bố cục giao diện**, không phải dữ liệu hàng–cột cần so sánh. Với trường hợp ấy, sử dụng cấu trúc `article`/`section` và CSS Grid hoặc Flexbox sẽ phù hợp hơn. Các kỹ thuật đơn giản hóa trong bài dành cho **bảng dữ liệu thật**.

## 3. Quy trình quyết định trước khi sửa bảng

Hãy làm việc với **câu hỏi người dùng muốn trả lời** trước khi đụng vào mã HTML.

1. **Liệt kê các chiều dữ liệu:** trong ví dụ là khóa học, quý, chỉ số và giá trị.
2. **Liệt kê các phép so sánh quan trọng:** so sánh HTML với CSS trong cùng quý; so sánh Quý I với Quý II; so sánh đăng ký và hoàn thành.
3. **Xác định phần có thể tách:** có cần nhìn hai quý cạnh nhau hay có thể xem lần lượt từng quý?
4. **Xác định thông tin phải giữ nguyên:** số liệu, đơn vị, kỳ đo, tổng, chú thích, tên nhóm và các ngoại lệ.
5. **Thử một dạng bảng một tầng:** mỗi cột có một tên đầy đủ, mỗi hàng là một bản ghi có đủ thông tin.
6. **Chỉ giữ ô gộp khi nó có giá trị phân tích rõ ràng** và quan hệ header có thể được đánh dấu, kiểm thử phù hợp.

Có ba cách tiếp cận nổi bật:

| Cách | Hợp khi | Đánh đổi |
| --- | --- | --- |
| **Chia nhiều bảng nhỏ** | Người dùng xem từng quý hoặc từng loại dữ liệu riêng. | Không còn so sánh ngang trực tiếp giữa các quý trong một hàng. |
| **Chuyển nhóm cột thành hàng dữ liệu** | Cần lọc, sắp xếp, xuất dữ liệu hoặc xem trên thiết bị nhỏ. | Một khóa học xuất hiện ở nhiều hàng, nhưng mỗi hàng rõ nghĩa. |
| **Giữ một bảng với tiêu đề đầy đủ một tầng** | Chỉ có ít cột, tên cột đủ ngắn và so sánh ngang là chính. | Có thể hơi rộng, tiêu đề lặp nhiều chữ. |

**Không được đơn giản hóa bằng cách xóa dữ liệu quan trọng.** Mục tiêu là biểu diễn lại, không phải làm mất một chỉ số vì nó khó đặt vào bố cục.

## 4. Cách A — Chia bảng lớn thành các bảng nhỏ có cùng cấu trúc

Nếu người dùng thường xem từng quý, có thể dùng **hai bảng**, mỗi bảng chỉ có một tầng tiêu đề cột:

~~~html
<section aria-labelledby="quarter-one">
  <h2 id="quarter-one">Quý I</h2>
  <table>
    <caption>Học viên Quý I theo khóa học (người)</caption>
    <thead>
      <tr>
        <th scope="col">Khóa học</th>
        <th scope="col">Đăng ký</th>
        <th scope="col">Hoàn thành</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">HTML</th>
        <td>120</td>
        <td>90</td>
      </tr>
      <tr>
        <th scope="row">CSS</th>
        <td>100</td>
        <td>70</td>
      </tr>
    </tbody>
  </table>
</section>

<section aria-labelledby="quarter-two">
  <h2 id="quarter-two">Quý II</h2>
  <table>
    <caption>Học viên Quý II theo khóa học (người)</caption>
    <thead>
      <tr>
        <th scope="col">Khóa học</th>
        <th scope="col">Đăng ký</th>
        <th scope="col">Hoàn thành</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">HTML</th>
        <td>150</td>
        <td>125</td>
      </tr>
      <tr>
        <th scope="row">CSS</th>
        <td>130</td>
        <td>95</td>
      </tr>
    </tbody>
  </table>
</section>
~~~

Ở mỗi bảng:

- `caption` mô tả **dữ liệu riêng của bảng đó**, gồm quý và đơn vị.
- `th scope="col"` xác định ba tiêu đề cột.
- `th scope="row"` xác định tên khóa học của mỗi hàng.
- Không cần `colspan`, `rowspan` hoặc ghép tiêu đề hai tầng.
- Con số **90** có thể hiểu là **90 người hoàn thành khóa HTML trong Quý I**.

**Hạn chế:** người dùng muốn so sánh HTML Quý I với Quý II phải di chuyển giữa hai bảng. Nếu so sánh qua quý là tác vụ chính, dùng cách B dưới đây có thể thuận tiện hơn.

### Có cần lặp lại `caption` khi đã có `h2`?

Có thể có sự trùng lặp nhẹ giữa `h2` và `caption`. Nhưng `caption` là **tên bảng gắn trực tiếp với bảng**, hữu ích khi người dùng điều hướng riêng đến bảng. Hãy viết chúng bổ trợ nhau, ví dụ `h2` “Quý I” và `caption` “Học viên Quý I theo khóa học (người)”; tránh cùng một câu dài lặp nguyên văn không cần thiết.

## 5. Cách B — Chuyển các nhóm cột thành từng hàng dữ liệu

Nếu cần giữ cả hai quý trong **một bảng** nhưng không cần hai tầng tiêu đề, hãy chuyển “Quý” thành một cột riêng:

~~~html
<table>
  <caption>Số học viên theo khóa học và quý (người)</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Quý</th>
      <th scope="col">Đăng ký</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>I</td>
      <td>120</td>
      <td>90</td>
    </tr>
    <tr>
      <th scope="row">HTML</th>
      <td>II</td>
      <td>150</td>
      <td>125</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>I</td>
      <td>100</td>
      <td>70</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>II</td>
      <td>130</td>
      <td>95</td>
    </tr>
  </tbody>
</table>
~~~

Nội dung của từng hàng có dạng:

~~~text
Khóa học | Quý | Đăng ký | Hoàn thành
HTML     | I   | 120     | 90
HTML     | II  | 150     | 125
CSS      | I   | 100     | 70
CSS      | II  | 130     | 95
~~~

Ưu điểm:

- **Mỗi cột chỉ có một tiêu đề trực tiếp**, thuận lợi để kiểm tra quan hệ với ô dữ liệu.
- Mỗi hàng chứa đủ **khóa học + quý + hai giá trị**, dễ chuyển sang CSV hoặc xử lý có kiểm soát.
- Không cần gộp hai nhóm cột.
- Khi bổ sung Quý III, có thể thêm hàng thay vì phải thêm nhóm tiêu đề phức tạp.
- Người dùng có thể đọc theo từng bản ghi, phù hợp với nhiều cách hiển thị màn hình nhỏ.

Hạn chế: tên khóa học được **lặp lại**. Trong bảng dữ liệu, lặp thông tin nhận diện ở các hàng khác nhau thường **tốt hơn** để giá trị không phụ thuộc hoàn toàn vào vị trí của ô gộp.

### Nếu muốn so sánh qua các quý

Một giải pháp khác là chỉ giữ một chỉ số mỗi bảng:

| Khóa học | Quý I hoàn thành | Quý II hoàn thành |
| --- | ---: | ---: |
| HTML | 90 | 125 |
| CSS | 70 | 95 |

Sau đó có một bảng khác cho số đăng ký. Cách này hợp khi câu hỏi chính là **“số hoàn thành thay đổi thế nào qua hai quý?”**. Nhưng nếu muốn người đọc đối chiếu đăng ký với hoàn thành ngay trong một hàng, bảng dạng dài ở trên có thể tốt hơn.

**Quyết định dựa trên nhu cầu so sánh**, không phải dựa trên một mẫu HTML cứng nhắc.

## 6. Cách C — Giữ một bảng, nhưng đặt tên cột rõ ràng ở một tầng

Với số cột còn ít, có thể giữ bố cục so sánh ngang mà **không gộp đầu cột**:

~~~html
<table>
  <caption>Học viên theo khóa học, Quý I và Quý II (người)</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Quý I: đăng ký</th>
      <th scope="col">Quý I: hoàn thành</th>
      <th scope="col">Quý II: đăng ký</th>
      <th scope="col">Quý II: hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>120</td><td>90</td><td>150</td><td>125</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>100</td><td>70</td><td>130</td><td>95</td>
    </tr>
  </tbody>
</table>
~~~

Thay vì tìm “Quý II” ở tầng đầu rồi “Hoàn thành” ở tầng hai, người đọc chỉ gặp một tiêu đề **“Quý II: hoàn thành”** cho cột 125. Cách này có thể đặc biệt tốt nếu báo cáo không có quá nhiều quý hoặc chỉ số.

Tuy nhiên, nếu có **12 tháng × 6 chỉ số**, việc gộp tên thành 72 cột vẫn khó dùng. Khi đó, hãy quay lại cách chia bảng, đưa thời gian thành hàng, hoặc thiết kế **một chế độ tổng quan và một chế độ chi tiết**.

## 7. Cấu trúc HTML nền tảng của một bảng dễ tiếp cận

Dù chọn cách A, B hay C, bảng dữ liệu nên thể hiện rõ:

~~~html
<table>
  <caption>Số bài học hoàn thành theo tuần</caption>
  <thead>
    <tr>
      <th scope="col">Tuần</th>
      <th scope="col">Số bài hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Tuần 1</th>
      <td>4</td>
    </tr>
    <tr>
      <th scope="row">Tuần 2</th>
      <td>7</td>
    </tr>
    <tr>
      <th scope="row">Tuần 3</th>
      <td>9</td>
    </tr>
  </tbody>
</table>
~~~

| Phần tử/thuộc tính | Vai trò |
| --- | --- |
| `table` | Biểu diễn dữ liệu có quan hệ hàng–cột. |
| `caption` | Đặt tên hoặc mô tả chủ đề toàn bảng; thường nằm ngay sau thẻ mở `table`. |
| `thead` | Nhóm các hàng tiêu đề cột. |
| `tbody` | Nhóm các hàng dữ liệu. Có thể có nhiều `tbody` khi nhóm hàng thực sự có ý nghĩa. |
| `tfoot` | Nhóm hàng kết luận/tổng khi cần. |
| `tr` | Một hàng trong bảng. |
| `th` | Ô tiêu đề cho hàng, cột hoặc nhóm tương ứng. |
| `td` | Ô dữ liệu thông thường. |
| `scope="col"` | Xác định `th` là tiêu đề của cột. |
| `scope="row"` | Xác định `th` là tiêu đề của hàng. |

`thead`, `tbody` và `tfoot` giúp nhóm cấu trúc, nhưng **không tự thay thế** việc đánh dấu `th` và quan hệ tiêu đề. `caption` không phải ô đầu tiên trong `tr`, và **không phải** giải pháp tương đương một tiêu đề lớn viết trong `td colspan="..."`.

### Khi nào dùng `th` thay vì `td`?

Nếu ô nêu **khóa học “HTML”** và mọi giá trị còn lại trong cùng hàng thuộc khóa đó, `<th scope="row">HTML</th>` phù hợp. Nếu ô chỉ là giá trị **90**, hãy dùng `td`. Không dùng `th` cho một ô số chỉ vì muốn chữ in đậm; độ đậm là công việc của CSS.

Nếu hàng là một bản ghi có **hai thuộc tính nhận diện** (ví dụ khóa học + quý), có thể để một thuộc tính là tiêu đề hàng và thuộc tính còn lại là `td`, miễn ngữ cảnh bảng và tiêu đề cột đủ rõ. Với bảng phức tạp hơn, hãy xem xét bổ sung tiêu đề hàng rõ ràng hoặc thay đổi cách nhóm để người dùng không phải suy đoán bản ghi đang thuộc nhóm nào.

## 8. Khi bắt buộc giữ tiêu đề nhiều tầng: `colspan` và `rowspan`

Đôi khi so sánh giữa các cột đòi hỏi giữ đúng hai tầng tiêu đề. Lúc ấy, cần hiểu hai thuộc tính:

- `colspan="2"`: một ô chiếm **hai cột** trong lưới bảng.
- `rowspan="2"`: một ô chiếm **hai hàng** trong lưới bảng.

~~~html
<table>
  <caption>Học viên theo quý và chỉ số</caption>
  <thead>
    <tr>
      <th rowspan="2">Khóa học</th>
      <th colspan="2">Quý I</th>
      <th colspan="2">Quý II</th>
    </tr>
    <tr>
      <th>Đăng ký</th>
      <th>Hoàn thành</th>
      <th>Đăng ký</th>
      <th>Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>HTML</th>
      <td>120</td><td>90</td><td>150</td><td>125</td>
    </tr>
  </tbody>
</table>
~~~

Trình duyệt tính ra lưới logic có **5 cột**, dù hàng tiêu đề đầu chỉ có ba phần tử `th`. Nếu tính sai `colspan`, các tiêu đề và dữ liệu có thể lệch nhau dù CSS làm bảng trông gần đúng.

### `scope="colgroup"` và `scope="rowgroup"`

HTML có thêm `scope="colgroup"` và `scope="rowgroup"` để diễn đạt tiêu đề của **nhóm cột** hoặc **nhóm hàng** khi cấu trúc nhóm phù hợp. Những cơ chế này có liên hệ với `colgroup` và `tbody` trong các bảng dùng nhóm rõ ràng:

~~~html
<table>
  <caption>Ví dụ nhóm cột cho hai quý</caption>
  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>
  <thead>
    <tr>
      <th scope="col" rowspan="2">Khóa học</th>
      <th scope="colgroup" colspan="2">Quý I</th>
      <th scope="colgroup" colspan="2">Quý II</th>
    </tr>
    <tr>
      <th scope="col">Đăng ký</th>
      <th scope="col">Hoàn thành</th>
      <th scope="col">Đăng ký</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML</th>
      <td>120</td><td>90</td><td>150</td><td>125</td>
    </tr>
  </tbody>
</table>
~~~

Tuy vậy, **mức hỗ trợ thực tế của các cách liên kết header phức tạp có thể khác nhau** giữa trình duyệt và công nghệ hỗ trợ. Với bảng không đều, có nhiều nhóm lồng và ô gộp chéo nhau, `scope` đơn giản có thể chưa làm mọi mối quan hệ rõ ràng. Lúc đó hãy cân nhắc **`id`/`headers`** và kiểm thử thật, hoặc ưu tiên tái cấu trúc thành bảng đơn giản hơn.

## 9. `id` và `headers`: liên kết tường minh khi bảng thực sự phức tạp

Với bảng có nhiều tầng không thể bỏ, thuộc tính `headers` trên `td`/`th` có thể liệt kê **ID của các ô `th` liên quan**. Đây là cách ghi rõ quan hệ mà không chỉ trông chờ việc suy luận từ vị trí.

Ví dụ đầy đủ cho hai quý:

~~~html
<table>
  <caption>Học viên theo khóa học và quý (người)</caption>
  <thead>
    <tr>
      <th id="h-course" rowspan="2">Khóa học</th>
      <th id="h-q1" colspan="2">Quý I</th>
      <th id="h-q2" colspan="2">Quý II</th>
    </tr>
    <tr>
      <th id="h-q1-register" headers="h-q1">Đăng ký</th>
      <th id="h-q1-complete" headers="h-q1">Hoàn thành</th>
      <th id="h-q2-register" headers="h-q2">Đăng ký</th>
      <th id="h-q2-complete" headers="h-q2">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th id="r-html" headers="h-course">HTML</th>
      <td headers="r-html h-q1 h-q1-register">120</td>
      <td headers="r-html h-q1 h-q1-complete">90</td>
      <td headers="r-html h-q2 h-q2-register">150</td>
      <td headers="r-html h-q2 h-q2-complete">125</td>
    </tr>
    <tr>
      <th id="r-css" headers="h-course">CSS</th>
      <td headers="r-css h-q1 h-q1-register">100</td>
      <td headers="r-css h-q1 h-q1-complete">70</td>
      <td headers="r-css h-q2 h-q2-register">130</td>
      <td headers="r-css h-q2 h-q2-complete">95</td>
    </tr>
  </tbody>
</table>
~~~

Đối với ô `125`, chuỗi:

~~~html
<td headers="r-html h-q2 h-q2-complete">125</td>
~~~

liên kết nó với ba ô tiêu đề:

- `r-html` → HTML.
- `h-q2` → Quý II.
- `h-q2-complete` → Hoàn thành.

**Yêu cầu quan trọng:** mỗi ID phải **duy nhất trong tài liệu**, tên trong `headers` phải khớp với ID thật của các ô `th` liên quan, và không được bỏ sót tầng ý nghĩa. Khi sao chép bảng sang một trang có bảng khác, tránh trùng ID.

### `headers` không phải thuốc chữa mọi bảng khó hiểu

Mã trên dài hơn đáng kể so với một bảng bốn cột đơn giản. Việc bảo trì ID trở nên dễ lỗi khi thêm hàng, xóa quý hoặc sinh bảng từ dữ liệu. Nếu có thể dùng bảng một tầng mà không mất khả năng so sánh thiết yếu, **hãy ưu tiên cách đơn giản hơn**.

Ngoài ra, `headers` giúp mô tả mối liên hệ **trong dữ liệu có cấu trúc**, nhưng không tự giải thích ý nghĩa đơn vị, ký hiệu, tỷ lệ hay phương pháp tính. Những điều đó cần văn bản rõ ràng.

## 10. Nhóm hàng: có nên dùng `rowspan` và nhiều `tbody`?

Giả sử các khóa học chia theo hình thức **Trực tuyến** và **Tại lớp**. Một thiết kế thường dùng ô “Trực tuyến” kéo dài qua nhiều hàng:

~~~html
<table>
  <caption>Số đăng ký theo hình thức và khóa học</caption>
  <thead>
    <tr>
      <th scope="col">Hình thức</th>
      <th scope="col">Khóa học</th>
      <th scope="col">Đăng ký (người)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Trực tuyến</th>
      <th scope="row">HTML</th>
      <td>120</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>100</td>
    </tr>
  </tbody>
  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Tại lớp</th>
      <th scope="row">HTML</th>
      <td>80</td>
    </tr>
    <tr>
      <th scope="row">CSS</th>
      <td>60</td>
    </tr>
  </tbody>
</table>
~~~

Mỗi `tbody` tạo một nhóm hàng thích hợp cho một hình thức; `scope="rowgroup"` cho biết tiêu đề áp dụng cho nhóm hàng đó. Tuy vậy, đây vẫn là bảng cần người dùng và công nghệ hỗ trợ hiểu **tiêu đề nhóm hàng và tiêu đề hàng** cùng lúc.

Đơn giản hơn, có thể lặp “Hình thức” trên từng hàng:

~~~html
<table>
  <caption>Số đăng ký theo hình thức và khóa học</caption>
  <thead>
    <tr>
      <th scope="col">Hình thức</th>
      <th scope="col">Khóa học</th>
      <th scope="col">Đăng ký (người)</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Trực tuyến</th><td>HTML</td><td>120</td></tr>
    <tr><th scope="row">Trực tuyến</th><td>CSS</td><td>100</td></tr>
    <tr><th scope="row">Tại lớp</th><td>HTML</td><td>80</td></tr>
    <tr><th scope="row">Tại lớp</th><td>CSS</td><td>60</td></tr>
  </tbody>
</table>
~~~

Bảng thứ hai có một số chữ lặp, nhưng **mỗi hàng chứa giá trị hình thức đầy đủ**. Nếu người dùng cần lọc theo hình thức hoặc xuất dữ liệu, dạng lặp có thể dễ xử lý hơn. Trong ứng dụng thật, hãy kiểm tra xem người dùng thường tra cứu theo khóa học hay hình thức để quyết định cột nào làm tiêu đề hàng.

## 11. Giải thích điều mà các ô số không tự nói lên

Một bảng được đánh dấu ngữ nghĩa tốt vẫn chưa đủ nếu **không rõ số đang đo cái gì**. Trước hoặc sau bảng, hãy cung cấp bối cảnh cần thiết:

| Loại thông tin | Câu hỏi cần trả lời | Ví dụ ghi rõ |
| --- | --- | --- |
| **Đối tượng** | Đếm người, lượt đăng ký hay hồ sơ? | “Mỗi giá trị là số người, không phải số lượt truy cập.” |
| **Đơn vị** | Người, phút, triệu đồng, phần trăm? | “Đơn vị: người.” |
| **Kỳ đo** | Quý I của năm nào, ngày bắt đầu/kết thúc? | “Số liệu giả định theo quý của cùng một năm học.” |
| **Phạm vi** | Tất cả khóa hay chỉ khóa có dữ liệu? | “Chỉ gồm hai khóa HTML và CSS trong ví dụ.” |
| **Định nghĩa chỉ số** | “Hoàn thành” là gì? | “Hoàn thành = đã đáp ứng điều kiện kết thúc khóa.” |
| **Nguồn dữ liệu** | Giá trị được lấy từ đâu? | “Dữ liệu minh họa, không phải báo cáo thật.” |
| **Ký hiệu** | “—”, “N/A”, “*” nghĩa gì? | “—: chưa có số liệu; không đồng nghĩa 0.” |
| **Cách tính** | Tỷ lệ, tổng, trung bình tính thế nào? | “Tỷ lệ hoàn thành = hoàn thành / đăng ký × 100%.” |

Đừng buộc người dùng phải suy ra “120” là 120 **người đăng ký**, hoặc “90” là 90 **phần trăm**. Nếu cùng một bảng có nhiều đơn vị, nên ghi đơn vị ngay trong tiêu đề cột hoặc ô tương ứng, hoặc tách bảng nếu việc so sánh trở nên khó hiểu.

### Mô tả ngắn trước bảng, ghi chú sau bảng

~~~html
<section aria-labelledby="report-heading">
  <h2 id="report-heading">Kết quả học tập theo quý</h2>
  <p>
    Bảng thống kê số người đăng ký và hoàn thành của hai khóa học.
    Các số liệu bên dưới chỉ để minh họa.
  </p>

  <table aria-describedby="report-notes">
    <caption>Đăng ký và hoàn thành theo quý (người)</caption>
    <thead>
      <tr>
        <th scope="col">Khóa học</th>
        <th scope="col">Quý</th>
        <th scope="col">Đăng ký</th>
        <th scope="col">Hoàn thành</th>
      </tr>
    </thead>
    <tbody>
      <tr><th scope="row">HTML</th><td>I</td><td>120</td><td>90</td></tr>
      <tr><th scope="row">HTML</th><td>II</td><td>150</td><td>125</td></tr>
    </tbody>
  </table>

  <p id="report-notes">
    Ghi chú: “Hoàn thành” là số người đã đáp ứng điều kiện kết thúc
    khóa học. Dữ liệu và tên khóa chỉ mang tính minh họa.
  </p>
</section>
~~~

`aria-describedby="report-notes"` cung cấp quan hệ mô tả bổ sung từ bảng đến đoạn ghi chú có `id` tương ứng. **Đừng thay `caption` bằng `aria-describedby`**: hai cơ chế có vai trò khác nhau. Không cần thêm ARIA khi tên và ghi chú của bảng đã đủ rõ trong ngữ cảnh; nếu dùng, hãy kiểm tra cách công nghệ hỗ trợ thông báo và tránh lặp quá dài.

## 12. Tổng, tỷ lệ và số liệu thiếu phải minh bạch

### Không trộn số lượng với phần trăm

Từ dữ liệu Quý I:

- HTML: đăng ký **120**, hoàn thành **90** → tỷ lệ hoàn thành **90 / 120 × 100% = 75%**.
- CSS: đăng ký **100**, hoàn thành **70** → tỷ lệ hoàn thành **70 / 100 × 100% = 70%**.

Nếu cần hiển thị cả ba chỉ số, hãy đặt tên cột:

~~~html
<table>
  <caption>Khóa học Quý I: số lượng và tỷ lệ hoàn thành</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Đăng ký (người)</th>
      <th scope="col">Hoàn thành (người)</th>
      <th scope="col">Tỷ lệ hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>120</td><td>90</td><td>75%</td></tr>
    <tr><th scope="row">CSS</th><td>100</td><td>70</td><td>70%</td></tr>
  </tbody>
</table>
~~~

Nếu không định nghĩa “tỷ lệ hoàn thành”, người đọc có thể hiểu nhầm tỷ lệ này là phần trăm học viên đạt điểm giỏi hoặc tỷ lệ sử dụng sản phẩm. Nên ghi công thức bằng lời hoặc ký hiệu ở phần giải thích.

### Hàng tổng và `tfoot`

Khi tổng có ý nghĩa, có thể đặt trong `tfoot`:

~~~html
<table>
  <caption>Tổng số người Quý I của hai khóa học</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Đăng ký</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>120</td><td>90</td></tr>
    <tr><th scope="row">CSS</th><td>100</td><td>70</td></tr>
  </tbody>
  <tfoot>
    <tr>
      <th scope="row">Tổng hai khóa</th>
      <td>220</td>
      <td>160</td>
    </tr>
  </tfoot>
</table>
~~~

Ở đây, **120 + 100 = 220** đăng ký và **90 + 70 = 160** hoàn thành. Đừng cộng các phần trăm trực tiếp để ra “tỷ lệ tổng”; nếu cần tỷ lệ chung của hai khóa, tính **160 / 220 × 100% ≈ 72,7%**, thay vì **75% + 70%**.

### Phân biệt 0, thiếu dữ liệu và không áp dụng

| Giá trị trình bày | Ý nghĩa giả định | Ghi chú nên công khai |
| --- | --- | --- |
| `0` | Đã đo, kết quả bằng không. | Không tự suy ra “chưa đo”. |
| `—` | Chưa có dữ liệu. | Cần giải thích rõ trong chú giải. |
| `Không áp dụng` | Chỉ số không có nghĩa cho trường hợp này. | Không đồng nghĩa dữ liệu bị thiếu. |
| `< 5` | Giá trị nhỏ hơn 5, nếu được phép công bố theo quy định dữ liệu. | Nêu cách hiểu và lý do làm tròn/che nếu có. |

Không được biến một ô thiếu dữ liệu thành `0` chỉ để dễ sắp xếp hoặc vẽ biểu đồ. Người học và người ra quyết định phải biết sự khác nhau giữa **“không có”** và **“chưa biết”**.

Ví dụ ghi chú:

~~~html
<p id="missing-note">
  Chú giải: dấu “—” nghĩa là chưa có số liệu; “Không áp dụng”
  nghĩa là chỉ số không phù hợp với trường hợp đó.
</p>
~~~

## 13. Bảng rộng trên màn hình nhỏ: giữ nguyên quan hệ dữ liệu

Một bảng nhiều cột dễ vượt chiều rộng màn hình. Trước khi thêm CSS, hãy xem có thể **giảm số cột bằng cách B** hoặc **chia bảng bằng cách A** không. Khi vẫn cần cuộn ngang, tạo vùng cuộn sao cho người dùng bàn phím hiểu và thao tác được:

~~~html
<p id="scroll-help">
  Bảng có nhiều cột. Có thể cuộn ngang vùng bảng để xem các cột khác.
</p>
<div class="table-scroll"
     role="region"
     aria-label="Bảng thống kê theo quý"
     aria-describedby="scroll-help"
     tabindex="0">
  <table>
    <caption>Học viên theo quý và chỉ số (người)</caption>
    <thead>
      <tr>
        <th scope="col">Khóa học</th>
        <th scope="col">Quý I: đăng ký</th>
        <th scope="col">Quý I: hoàn thành</th>
        <th scope="col">Quý II: đăng ký</th>
        <th scope="col">Quý II: hoàn thành</th>
      </tr>
    </thead>
    <tbody>
      <tr><th scope="row">HTML</th><td>120</td><td>90</td><td>150</td><td>125</td></tr>
      <tr><th scope="row">CSS</th><td>100</td><td>70</td><td>130</td><td>95</td></tr>
    </tbody>
  </table>
</div>
~~~

~~~css
.table-scroll {
  max-width: 100%;
  overflow-x: auto;
  border: 1px solid #777;
}

.table-scroll:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}

.table-scroll table {
  border-collapse: collapse;
  min-width: 42rem;
}

.table-scroll th,
.table-scroll td {
  border: 1px solid #999;
  padding: 0.5rem 0.75rem;
  text-align: left;
}
~~~

Lưu ý:

- `overflow-x: auto` cho phép cuộn khi bảng vượt chiều rộng; **không thay đổi** các quan hệ header trong HTML.
- `tabindex="0"` có thể hữu ích để vùng cuộn nhận focus bằng bàn phím, nhưng **thêm một điểm dừng Tab**; chỉ dùng khi cần, tránh gắn lên mọi container.
- `role="region"` và `aria-label` nên dùng có chủ đích cho vùng cuộn quan trọng, không tạo quá nhiều landmark. `caption` vẫn đặt tên **bảng**, còn tên region đặt tên **vùng cuộn**.
- Khi CSS không tải, nội dung HTML bảng vẫn còn, nhưng bố cục có thể rộng. Hãy kiểm tra thực tế trên màn hình nhỏ và khi phóng to.
- Đừng ẩn bớt cột chỉ vì chúng không vừa màn hình nếu đó là dữ liệu cần thiết; nếu tạo giao diện thay thế, đảm bảo vẫn truy cập được **đầy đủ thông tin**.

### Tránh “đập bảng thành thẻ bài” mà mất tiêu đề

Một số thiết kế di động dùng CSS `display: block` cho từng `tr`/`td`, sau đó chèn tên cột bằng `data-label` và `::before`. Cách đó có thể làm thay đổi cách trình duyệt/công nghệ hỗ trợ diễn giải cấu trúc bảng, và thông tin được tạo bằng CSS có thể biến mất khi stylesheet lỗi.

Nếu cần giao diện thẻ bài, hãy cân nhắc:

1. Giữ bảng HTML đầy đủ, có quan hệ header đúng; sử dụng bảng cuộn ngang khi phù hợp.
2. Hoặc cung cấp một **bản trình bày thay thế bằng HTML có ngữ nghĩa** (danh sách các bản ghi với `dl`, heading và số liệu), nhưng tránh hiển thị trùng toàn bộ dữ liệu theo cách làm người dùng công nghệ hỗ trợ phải đọc hai lần.

Đừng coi CSS là nguồn duy nhất để gắn nhãn “Quý II” hoặc “Hoàn thành” cho một giá trị.

## 14. JavaScript, sắp xếp dữ liệu và tính nhất quán

Một bảng thường được dùng cùng JavaScript để lọc, sắp xếp hoặc cập nhật số liệu. Cần phân biệt:

- **Đánh dấu đúng ban đầu:** HTML đã có `caption`, `th` và tiêu đề hàng/cột hợp lý.
- **Thay đổi dữ liệu:** script thêm/bớt hàng mà không làm mất quan hệ giữa tiêu đề và các giá trị.
- **Trạng thái tương tác:** nếu giao diện cho phép sắp xếp, người dùng cần biết cột nào đang sắp xếp và theo chiều nào.

Khi thêm khả năng sắp xếp bằng nút trong `th`, đừng dùng một ô tiêu đề trần có `onclick` mà không có điều khiển bàn phím. Ví dụ cấu trúc có thể dùng:

~~~html
<table>
  <caption>Học viên theo khóa học</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col" aria-sort="none">
        <button type="button">Sắp xếp theo số đăng ký</button>
      </th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>120</td></tr>
    <tr><th scope="row">CSS</th><td>100</td></tr>
  </tbody>
</table>
~~~

Đoạn trên mới có **bộ điều khiển và trạng thái ban đầu**, chưa tự sắp xếp. Khi triển khai, JavaScript phải thực sự sắp xếp các hàng theo số đăng ký rồi cập nhật `aria-sort` trên `th` thích hợp, ví dụ `ascending` hoặc `descending`. Không được tuyên bố chức năng đang hoạt động nếu chỉ có nút mà không có logic.

### Có cần JavaScript để bảng có ngữ nghĩa?

**Không.** Bảng có cấu trúc đúng và dữ liệu được xuất từ máy chủ vẫn đọc được bằng HTML gốc. JavaScript chỉ nên bổ sung những tính năng như sắp xếp, lọc, phân trang hoặc biểu đồ. Với những tác vụ quan trọng, cân nhắc có URL, biểu mẫu hoặc phản hồi từ máy chủ để người dùng vẫn đọc và lấy dữ liệu khi script bị lỗi.

### Kiểm tra số liệu trước và sau khi chuyển đổi

Nếu bạn chuyển bảng hai tầng thành bảng dài, có thể lập bảng đối chiếu:

| Dữ liệu gốc | Dữ liệu sau đơn giản hóa |
| --- | --- |
| HTML / Quý I / Đăng ký = 120 | HTML, I, 120, 90 |
| HTML / Quý I / Hoàn thành = 90 | Cùng hàng HTML, I, 120, 90 |
| HTML / Quý II / Đăng ký = 150 | HTML, II, 150, 125 |
| HTML / Quý II / Hoàn thành = 125 | Cùng hàng HTML, II, 150, 125 |
| CSS / Quý I / Đăng ký = 100 | CSS, I, 100, 70 |
| CSS / Quý I / Hoàn thành = 70 | Cùng hàng CSS, I, 100, 70 |
| CSS / Quý II / Đăng ký = 130 | CSS, II, 130, 95 |
| CSS / Quý II / Hoàn thành = 95 | Cùng hàng CSS, II, 130, 95 |

Đây là **kiểm tra bảo toàn dữ liệu**. Sau khi đổi cấu trúc bảng, dữ liệu vẫn phải trả lời được mọi câu hỏi quan trọng của bảng ban đầu. Đừng chỉ dựa vào việc hai giao diện “trông giống” nhau.

## 15. Kiểm thử với trình đọc màn hình và Developer Tools

### Bước 1 — Đọc bảng như một người không nhìn được đường kẻ

Với mỗi ô dữ liệu, thử diễn đạt một câu hoàn chỉnh:

- Ô `125` → “**HTML — Quý II — Hoàn thành — 125 người**”.
- Ô `70` → “**CSS — Quý I — Hoàn thành — 70 người**”.

Nếu bạn không thể xác định câu đó từ cấu trúc và lời giải thích, bảng còn thiếu ngữ nghĩa hoặc bối cảnh.

### Bước 2 — Kiểm tra cấu trúc DOM

Mở **Developer Tools → Elements**, kiểm tra:

- `table` có `caption` mô tả đúng nội dung không?
- Các ô tiêu đề có dùng `th` thay vì `td` in đậm không?
- Các bảng đơn giản có `scope="col"` và `scope="row"` phù hợp không?
- Với bảng nhiều tầng, `colspan`/`rowspan` có tạo đúng số cột logic không?
- Nếu dùng `headers`, mọi token có tham chiếu đến một `th id` tồn tại và đúng không?
- Ghi chú/đơn vị có nằm trong HTML, không chỉ được vẽ bằng CSS không?

### Bước 3 — Liệt kê tiêu đề và tham chiếu bằng Console

Để phát hiện nhanh ID header bị thiếu:

~~~javascript
const table = document.querySelector("table");

if (table) {
  const cells = [...table.querySelectorAll("td[headers], th[headers]")];
  const errors = [];

  for (const cell of cells) {
    const ids = cell.getAttribute("headers").trim().split(/\s+/);

    for (const id of ids) {
      if (!id) continue;

      const targets = [...document.querySelectorAll("[id]")]
        .filter((element) => element.id === id);

      if (targets.length !== 1 || targets[0].tagName !== "TH") {
        errors.push({ cell: cell.textContent.trim(), id });
      }
    }
  }

  console.table(errors);
}
~~~

Nếu bảng của bạn dùng `headers` tường minh, đoạn script sẽ tìm những ID tham chiếu **không tồn tại**, **trùng lặp** hoặc **không trỏ đến `th`**. Nó là **kiểm tra kỹ thuật đơn giản**, không thể đánh giá xem tập ID đã phản ánh đúng mọi quan hệ cột/hàng, và không thay thế việc thử công nghệ hỗ trợ.

Nếu bảng không có `headers` vì đã đơn giản hóa thành dạng `scope`, danh sách lỗi rỗng **không có nghĩa** bảng đã đạt mọi tiêu chí tiếp cận.

### Bước 4 — Kiểm tra trải nghiệm thực

Khi có điều kiện:

1. Dùng trình đọc màn hình để điều hướng **theo hàng và cột**, quan sát tiêu đề được thông báo với các giá trị.
2. Thử bảng với **phóng to chữ**, thiết bị nhỏ và thứ tự Tab nếu có liên kết/nút trong bảng.
3. Tắt CSS và JavaScript để xác định số liệu, tên cột, đơn vị và ghi chú vẫn hiện trong HTML.
4. Với dữ liệu cập nhật động, thử trạng thái **không có dữ liệu**, tải lỗi, phân trang và sắp xếp; không để lại dòng số cũ đi với tiêu đề mới.
5. Kiểm tra bản sao chép/xuất dữ liệu nếu đó là chức năng quan trọng của sản phẩm.

**Lưu ý:** hỗ trợ các bảng có `rowspan`, `colspan`, `scope="rowgroup"`/`colgroup"` hoặc `headers` có thể khác nhau giữa trình duyệt và công nghệ hỗ trợ. Vì thế, chỉ thêm thuộc tính là chưa đủ; còn cần chọn cấu trúc đơn giản và kiểm thử hành vi thật.

## 16. Trang ví dụ hoàn chỉnh: bảng rõ nghĩa ngay cả khi CSS/JS lỗi

Mã dưới đây dùng cách **chuyển quý thành hàng**, giữ đầy đủ dữ liệu và cung cấp giải thích:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Báo cáo học viên theo quý</title>
    <style>
      .table-wrapper {
        max-width: 100%;
        overflow-x: auto;
      }
      table {
        border-collapse: collapse;
        width: 100%;
      }
      th, td {
        border: 1px solid #777;
        padding: 0.5rem;
        text-align: left;
      }
    </style>
  </head>
  <body>
    <main>
      <article>
        <h1>Báo cáo học viên theo quý</h1>
        <p>
          Số liệu minh họa cho hai khóa HTML và CSS trong Quý I, Quý II.
          Đơn vị của hai chỉ số là người.
        </p>

        <div class="table-wrapper">
          <table>
            <caption>Đăng ký và hoàn thành theo khóa học, quý (người)</caption>
            <thead>
              <tr>
                <th scope="col">Khóa học</th>
                <th scope="col">Quý</th>
                <th scope="col">Đăng ký</th>
                <th scope="col">Hoàn thành</th>
              </tr>
            </thead>
            <tbody>
              <tr><th scope="row">HTML</th><td>I</td><td>120</td><td>90</td></tr>
              <tr><th scope="row">HTML</th><td>II</td><td>150</td><td>125</td></tr>
              <tr><th scope="row">CSS</th><td>I</td><td>100</td><td>70</td></tr>
              <tr><th scope="row">CSS</th><td>II</td><td>130</td><td>95</td></tr>
            </tbody>
          </table>
        </div>

        <h2>Giải thích số liệu</h2>
        <p>
          “Đăng ký” là số người ghi danh.
          “Hoàn thành” là số người đã đáp ứng điều kiện kết thúc khóa.
          Đây là dữ liệu minh họa, không phải báo cáo từ một nguồn thực.
        </p>
        <p>
          Tỷ lệ hoàn thành được tính bằng số hoàn thành chia cho
          số đăng ký, nhân 100%.
        </p>
      </article>
    </main>
  </body>
</html>
~~~

**Khi CSS không tải**, bảng vẫn có `caption`, tiêu đề, hàng và dữ liệu đúng. Khi **JavaScript không chạy**, không có thay đổi gì vì nội dung cốt lõi đã nằm sẵn trong HTML. Trình duyệt có thể phân tích và tạo DOM từ tài liệu HTML nhận được mà không cần script sinh ra các hàng; tuy nhiên, tốc độ vẽ thực tế vẫn phụ thuộc nguồn tài nguyên và cách trình duyệt tải trang.

Với dữ liệu quan trọng, đường dẫn xuất dữ liệu hoặc trang chi tiết cũng nên dùng liên kết `a href` thật, không chỉ handler JavaScript trên `div`. Nếu biểu đồ hoặc hình minh họa bổ sung bị lỗi, bảng và phần giải thích bằng chữ vẫn phải truyền đạt các giá trị chính.

## 17. Sai lầm thường gặp

| Sai lầm | Tác động | Cách sửa |
| --- | --- | --- |
| Gộp nhiều ô `colspan` chỉ vì muốn tiêu đề trông đẹp. | Làm cấu trúc header phức tạp không cần thiết. | Dùng tên cột một tầng hoặc CSS cho hình thức. |
| Gộp mọi tên nhóm hàng bằng `rowspan`. | Bản ghi bên dưới phải suy đoán nhóm; khó xuất dữ liệu. | Cân nhắc lặp tên nhóm trong từng hàng. |
| Dùng `td` in đậm thay vì `th`. | Thiếu vai trò tiêu đề của ô dữ liệu. | Dùng `th` và `scope` phù hợp. |
| Dùng hàng `td colspan="5"` thay `caption`. | Chủ đề bảng bị lẫn với dữ liệu. | Đặt tên bảng bằng `caption`. |
| Chỉ dùng màu nền để phân biệt các quý. | Khi không phân biệt màu hoặc CSS lỗi, quan hệ biến mất. | Ghi rõ “Quý I”, “Quý II” bằng chữ trong HTML. |
| Viết `headers` trỏ đến ID không tồn tại/trùng lặp. | Quan hệ header có thể sai hoặc bị mất. | Đảm bảo ID duy nhất và kiểm tra các tham chiếu. |
| Giữ 30 cột trên điện thoại mà không có cách đọc phù hợp. | Cuộn/so sánh khó khăn. | Chia bảng, chuyển nhóm cột thành hàng hoặc tạo vùng cuộn dùng được. |
| Ẩn cột quan trọng bằng CSS chỉ để vừa màn hình. | Mất dữ liệu cần đọc. | Cung cấp bố cục khác nhưng giữ đủ thông tin. |
| Đặt đơn vị trong một ảnh biểu tượng. | Khi ảnh lỗi hoặc không thấy ảnh, con số mất ngữ cảnh. | Viết đơn vị trong header, caption hoặc ghi chú bằng chữ. |
| Coi “—” và “0” là một. | Sai ý nghĩa phân tích dữ liệu. | Giải thích giá trị thiếu và giữ số 0 đúng bản chất. |
| Cộng các phần trăm để ra tỷ lệ chung. | Kết quả thống kê sai. | Tính từ tổng tử số và tổng mẫu số. |
| Dùng `aria-label` thay vì sửa tiêu đề cột không rõ. | Có thể che đi vấn đề văn bản hiển thị vẫn mơ hồ. | Ưu tiên tiêu đề rõ ràng trong HTML, thêm ARIA có mục đích. |
| Chỉ dựng bảng bằng JavaScript sau khi tải. | Khi script lỗi, người dùng không đọc được dữ liệu. | Trả HTML bảng cơ bản từ máy chủ hoặc cung cấp phương án dự phòng. |

## 18. Bài tập thực hành

### Bài 1 — Chọn cách đơn giản hóa

Một bảng có các cột: “Khóa học”, nhóm “Quý I” gồm “Đăng ký” và “Hoàn thành”, nhóm “Quý II” gồm “Đăng ký” và “Hoàn thành”. Dữ liệu:

| Khóa học | QI đăng ký | QI hoàn thành | QII đăng ký | QII hoàn thành |
| --- | ---: | ---: | ---: | ---: |
| HTML | 120 | 90 | 150 | 125 |
| CSS | 100 | 70 | 130 | 95 |

Hãy viết một bảng HTML **không dùng `colspan`/`rowspan`** nhưng vẫn giữ đủ tám số và cho phép người đọc xác định khóa học, quý, chỉ số của từng ô. Chọn giữa cách B (đưa quý thành hàng) hoặc C (ghi tên cột đầy đủ), giải thích lý do.

### Bài 2 — Chia thành hai bảng nhỏ

Từ dữ liệu của Bài 1, hãy tạo **hai bảng** Quý I và Quý II. Mỗi bảng phải có `caption`, tiêu đề cột bằng `th scope="col"` và tiêu đề hàng bằng `th scope="row"`. Cho biết điều gì trở nên đơn giản hơn, và tác vụ so sánh nào có thể kém thuận tiện hơn.

### Bài 3 — Xác định quan hệ trong bảng nhiều tầng

Giả sử buộc phải giữ một bảng hai tầng, có các ID header: `r-html`, `h-q2` và `h-q2-complete`. Một ô dữ liệu chứa `125`. Hãy viết `td` với `headers` đúng, giải thích ba phần tử `th` mà nó liên kết tới. Nếu `h-q2-complete` bị đổi tên ID nhưng `headers` không cập nhật, hậu quả là gì?

### Bài 4 — Viết chú giải và tính tổng

Trong Quý I, HTML có 120 đăng ký và 90 hoàn thành; CSS có 100 đăng ký và 70 hoàn thành. Hãy:

1. Tính tổng đăng ký và hoàn thành của hai khóa.
2. Tính tỷ lệ hoàn thành chung, làm tròn đến một chữ số thập phân.
3. Viết một câu giải thích “hoàn thành” và “đơn vị: người”.
4. Nêu vì sao lấy `75% + 70%` sẽ không ra tỷ lệ chung.

### Bài 5 — Phân biệt dữ liệu 0 và dữ liệu thiếu

Một bảng có ba giá trị: “0”, “—”, “Không áp dụng”. Hãy tạo HTML gồm bảng hai cột “Trạng thái” và “Số hồ sơ”, với ba hàng minh họa rõ nghĩa, rồi thêm chú giải giải thích ba kiểu giá trị. Tại sao không nên thay “—” thành “0” để các ô đều là số?

### Bài 6 — Kiểm tra giao diện di động và công nghệ hỗ trợ

Một bảng 12 cột đang bị cắt bớt sáu cột bằng CSS `display: none` khi màn hình nhỏ. Một người dùng cần xem chỉ số ở cột thứ mười. Hãy đề xuất **hai phương án** không làm mất dữ liệu, nêu cách kiểm tra bằng bàn phím và cách kiểm tra quan hệ header khi dùng trình đọc màn hình.

### Bài 7 — Xây dựng trang HTML đầy đủ

Hãy tạo một trang tiếng Việt có `<!doctype html>`, `html lang="vi"`, `head` với `charset`/`title`, `main`/`h1`, một đoạn giới thiệu và bảng thống kê. Bảng cần:

- Tên bảng bằng `caption`.
- Dạng dữ liệu dài có bốn cột: **Khóa học, Quý, Đăng ký, Hoàn thành**.
- Bốn hàng dữ liệu của Bài 1.
- `thead`, `tbody`, `th scope="col"`, `th scope="row"`.
- Ghi chú đơn vị và định nghĩa “Hoàn thành” bằng HTML bên ngoài bảng.
- Không yêu cầu JavaScript để hiển thị số liệu.

Giải thích vì sao trang vẫn cung cấp đủ ngữ nghĩa khi CSS hoặc JavaScript tải lỗi.

### Đáp án tự đối chiếu

**Bài 1:** Ví dụ chọn cách B:

~~~html
<table>
  <caption>Học viên theo khóa học và quý (người)</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Quý</th>
      <th scope="col">Đăng ký</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>I</td><td>120</td><td>90</td></tr>
    <tr><th scope="row">HTML</th><td>II</td><td>150</td><td>125</td></tr>
    <tr><th scope="row">CSS</th><td>I</td><td>100</td><td>70</td></tr>
    <tr><th scope="row">CSS</th><td>II</td><td>130</td><td>95</td></tr>
  </tbody>
</table>
~~~

Mỗi hàng có đủ quý và khóa học, mỗi cột có tiêu đề một tầng. Cách C cũng đúng nếu dùng tên cột đầy đủ “Quý I: đăng ký”, “Quý I: hoàn thành”, “Quý II: đăng ký”, “Quý II: hoàn thành” và giữ số liệu tương ứng.

**Bài 2:** Một đáp án:

~~~html
<table>
  <caption>Quý I: số học viên theo khóa học (người)</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Đăng ký</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>120</td><td>90</td></tr>
    <tr><th scope="row">CSS</th><td>100</td><td>70</td></tr>
  </tbody>
</table>

<table>
  <caption>Quý II: số học viên theo khóa học (người)</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Đăng ký</th>
      <th scope="col">Hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>150</td><td>125</td></tr>
    <tr><th scope="row">CSS</th><td>130</td><td>95</td></tr>
  </tbody>
</table>
~~~

Mỗi bảng đơn giản với ba cột; không có ô gộp. Việc so sánh ngang “HTML Quý I so với Quý II” cần chuyển giữa hai bảng, nên đây không nhất thiết là lựa chọn tốt nhất nếu phép so sánh đó là ưu tiên hàng đầu.

**Bài 3:** Ô đúng:

~~~html
<td headers="r-html h-q2 h-q2-complete">125</td>
~~~

`r-html` là tiêu đề hàng khóa HTML, `h-q2` là nhóm cột Quý II, `h-q2-complete` là chỉ số Hoàn thành. Nếu ID ở `th` đổi mà `headers` không đổi theo, mối liên hệ tường minh đến chỉ số có thể bị hỏng. Phải đảm bảo ba ID tồn tại, duy nhất và đúng mục đích.

**Bài 4:** Tổng đăng ký **120 + 100 = 220 người**; tổng hoàn thành **90 + 70 = 160 người**. Tỷ lệ chung = `160 / 220 × 100% ≈ 72,7%`. Ví dụ lời giải thích: “Đơn vị các cột số lượng là người; Hoàn thành là số người đã đáp ứng điều kiện kết thúc khóa.” Hai tỷ lệ **75%** và **70%** thuộc hai nhóm có mẫu số khác nhau, không thể cộng để ra tỷ lệ chung. Cần dùng tổng số hoàn thành chia tổng số đăng ký.

**Bài 5:**

~~~html
<table>
  <caption>Số hồ sơ theo trạng thái</caption>
  <thead>
    <tr>
      <th scope="col">Trạng thái</th>
      <th scope="col">Số hồ sơ</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">Đã kiểm tra</th><td>0</td></tr>
    <tr><th scope="row">Đang tổng hợp</th><td>—</td></tr>
    <tr><th scope="row">Không cần báo cáo</th><td>Không áp dụng</td></tr>
  </tbody>
</table>
<p>
  Chú giải: 0 nghĩa là đã đo nhưng không có hồ sơ;
  “—” nghĩa là chưa có số liệu; “Không áp dụng” nghĩa là
  chỉ số không phù hợp với trường hợp đó.
</p>
~~~

Đổi “—” thành 0 sẽ biến **chưa biết kết quả** thành **kết quả bằng không**, gây sai thông tin.

**Bài 6:** Có thể (1) chuyển nhóm cột thành các hàng để thu hẹp bảng, hoặc (2) giữ đủ 12 cột trong một vùng cuộn ngang có hướng dẫn và khả năng focus bằng bàn phím khi cần. Kiểm tra Tab, phóng to màn hình, cuộn ngang đến cột mười và dùng trình đọc màn hình để xác định tên hàng/cột được đọc đúng. Nếu dùng các bảng nhỏ thay thế, phải giữ đủ dữ liệu của mọi cột.

**Bài 7:** Một trang hoàn chỉnh:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thống kê học viên theo quý</title>
  </head>
  <body>
    <main>
      <h1>Thống kê học viên theo quý</h1>
      <p>Ví dụ số người đăng ký và hoàn thành của hai khóa HTML, CSS.</p>
      <table>
        <caption>Học viên theo khóa và quý (người)</caption>
        <thead>
          <tr>
            <th scope="col">Khóa học</th>
            <th scope="col">Quý</th>
            <th scope="col">Đăng ký</th>
            <th scope="col">Hoàn thành</th>
          </tr>
        </thead>
        <tbody>
          <tr><th scope="row">HTML</th><td>I</td><td>120</td><td>90</td></tr>
          <tr><th scope="row">HTML</th><td>II</td><td>150</td><td>125</td></tr>
          <tr><th scope="row">CSS</th><td>I</td><td>100</td><td>70</td></tr>
          <tr><th scope="row">CSS</th><td>II</td><td>130</td><td>95</td></tr>
        </tbody>
      </table>
      <p>
        Đơn vị: người. “Hoàn thành” là số người đáp ứng điều kiện
        kết thúc khóa. Số liệu chỉ mang tính minh họa.
      </p>
    </main>
  </body>
</html>
~~~

Trang có tiêu đề, lời dẫn, bảng và ghi chú trong **HTML gốc**. CSS có thể thay đổi hình thức, JavaScript có thể thêm chức năng, nhưng không phải điều kiện để biết số nào ứng với khóa học/quý/chỉ số nào.

## Ghi nhớ

- **Đơn giản hóa bảng nhiều tầng trước khi thêm thuộc tính phức tạp:** chia bảng, chuyển nhóm cột thành hàng, lặp tên nhóm hoặc dùng tiêu đề một tầng đầy đủ.
- **`caption`, `th`, `scope="row"` và `scope="col"`** là nền tảng để người dùng hiểu tên bảng, tiêu đề hàng/cột. `thead`, `tbody`, `tfoot` giúp nhóm cấu trúc.
- `colspan`/`rowspan` chỉ nên dùng khi có lý do dữ liệu rõ ràng. Khi quan hệ nhiều tầng không thể suy ra đơn giản, cân nhắc `id`/`headers` và kiểm thử với công nghệ hỗ trợ.
- **Giải thích đơn vị, kỳ đo, định nghĩa chỉ số, công thức, nguồn, tổng và giá trị thiếu** bằng chữ; không trông chờ màu sắc, vị trí hoặc ký hiệu không có chú giải.
- Không xóa dữ liệu cần thiết để bảng vừa màn hình. Ưu tiên cấu trúc ít cột hoặc vùng cuộn có thể sử dụng; tránh lệ thuộc vào CSS generated content để đặt tên cột.
- Để bảng và phần giải thích quan trọng có trong **HTML ban đầu**, giữ quan hệ dữ liệu đúng trong DOM và khi cập nhật. Nhờ vậy trang vẫn đọc được khi CSS, JavaScript hoặc tài nguyên khác tải chậm hay gặp lỗi.
