# caption và mô tả mục đích của bảng

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

1. Giải thích vì sao một **bảng dữ liệu** cần tên/mục đích rõ ràng và phần tử `<caption>` cung cấp thông tin đó như thế nào.
2. Viết `<caption>` đúng vị trí trong `<table>`, với nội dung phản ánh chủ đề, phạm vi và đơn vị của dữ liệu.
3. Phân biệt **caption của bảng**, tiêu đề hàng/cột dùng `<th>`, tiêu đề phần nội dung dùng `<h1>`–`<h6>` và chú giải dài cho bảng.
4. Bổ sung phần mô tả khi một tên bảng ngắn chưa đủ giải thích cách đọc, nguồn dữ liệu hoặc những ngoại lệ quan trọng.
5. Tránh các cách gây nhầm lẫn như đặt tên bảng chung chung, dùng bảng để dàn trang, ẩn caption bằng cách loại bỏ nó khỏi cây trợ năng hoặc lạm dụng ARIA.
6. Kiểm tra HTML nguồn, DOM và tên truy cập của bảng bằng DevTools; đánh giá trang khi CSS, JavaScript hoặc dữ liệu tải chậm.

Đây là bài trong chương **Bảng dữ liệu** thuộc module **WEB_HTML**. Mục tiêu của module là xây dựng HTML có ngữ nghĩa, dễ tiếp cận, đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên. Khi thông tin được trình bày theo hàng và cột, một bảng có tên rõ ràng giúp người đọc nhận biết dữ liệu trước khi khám phá từng ô, kể cả khi giao diện chưa có CSS hoặc khi người dùng điều hướng bằng công nghệ hỗ trợ.

## 1. Vì sao bảng cần được giới thiệu?

Hãy tưởng tượng trang danh sách khóa học có ba bảng:

- Lịch học của lớp HTML cơ bản.
- Mức học phí của các khóa học.
- Kết quả các bài kiểm tra thực hành.

Nếu mỗi bảng chỉ hiển thị các hàng, cột mà không có tên riêng, người dùng phải **đọc dữ liệu để đoán** bảng đang nói về điều gì. Người sử dụng trình đọc màn hình có thể điều hướng trực tiếp đến bảng mà không đi qua đoạn văn giới thiệu ngay phía trên. Khi đó, tên bảng giúp họ định hướng nhanh hơn.

Một bảng dữ liệu tốt thường trả lời những câu hỏi:

1. **Bảng này cung cấp thông tin gì?**
2. **Thông tin thuộc đối tượng, thời điểm hoặc phạm vi nào?**
3. **Các cột biểu diễn đại lượng/đơn vị nào?**
4. **Có cách đọc đặc biệt hoặc lưu ý nào không?**

Không phải tất cả câu trả lời đều nằm trong `<caption>`. Caption nên đưa ra **tên và mục đích chính**; tiêu đề hàng/cột, chú thích đơn vị và đoạn mô tả đi kèm làm rõ phần còn lại.

Ví dụ tên bảng hữu ích:

~~~html
<caption>Lịch học HTML cơ bản – 3 buổi đầu tháng 4</caption>
~~~

So với:

~~~html
<caption>Bảng 1</caption>
~~~

Cụm “Bảng 1” chỉ cho biết số thứ tự, không nói người dùng sẽ tìm thấy nội dung gì. Nếu cần đánh số trong báo cáo, hãy kết hợp số thứ tự **với tên mô tả**: “Bảng 1. Lịch học HTML cơ bản – 3 buổi đầu tháng 4”.

## 2. Phần tử `<caption>`: tên của một bảng HTML

Cú pháp cơ bản:

~~~html
<table>
  <caption>Danh sách các khóa học nền tảng</caption>
  <tr>
    <th scope="col">Khóa học</th>
    <th scope="col">Thời lượng</th>
  </tr>
  <tr>
    <td>HTML cơ bản</td>
    <td>8 giờ</td>
  </tr>
  <tr>
    <td>CSS cơ bản</td>
    <td>10 giờ</td>
  </tr>
</table>
~~~

Đọc cấu trúc:

| Phần tử | Vai trò |
| --- | --- |
| `<table>` | Đánh dấu dữ liệu có quan hệ theo hàng và cột. |
| `<caption>` | Cung cấp tên/chú thích mô tả **toàn bộ bảng**. |
| `<tr>` | Một hàng của bảng. |
| `<th>` | Ô tiêu đề để xác định ý nghĩa của hàng/cột hoặc nhóm ô. |
| `<td>` | Ô dữ liệu. |
| `scope="col"` | Làm rõ ô tiêu đề áp dụng cho cột. |

`<caption>` được đặt **ngay trong `<table>`**, ở **đầu phần tử table, trước các phần tử cấu trúc khác** như `<colgroup>`, `<thead>`, `<tbody>` và `<tr>`. Một bảng chỉ nên có **một `<caption>`**.

Ví dụ đúng:

~~~html
<table>
  <caption>Lịch học tuần đầu</caption>
  <thead>
    <tr>
      <th scope="col">Buổi</th>
      <th scope="col">Nội dung</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">1</th>
      <td>Cấu trúc tài liệu HTML</td>
    </tr>
  </tbody>
</table>
~~~

Ví dụ sai vị trí:

~~~html
<!-- KHÔNG ĐÚNG CẤU TRÚC: caption được viết sau thead -->
<table>
  <thead>
    <tr>
      <th>Buổi</th>
      <th>Nội dung</th>
    </tr>
  </thead>
  <caption>Lịch học tuần đầu</caption>
</table>
~~~

Trình duyệt có cơ chế phân tích và sửa một số cấu trúc bảng không hợp lệ. Vì vậy, bảng **trông vẫn bình thường** không phải bằng chứng rằng mã HTML đã đúng cấu trúc. Hãy viết caption ở vị trí chuẩn ngay từ đầu và so sánh nguồn với DOM khi cần.

### Caption không phải một hàng dữ liệu

Đừng tạo một hàng giả để làm tên bảng:

~~~html
<!-- Không nên: tên bảng được giả lập bằng ô trải nhiều cột -->
<table>
  <tr><td colspan="2">Danh sách khóa học</td></tr>
  <tr><th>Khóa học</th><th>Thời lượng</th></tr>
  <tr><td>HTML</td><td>8 giờ</td></tr>
</table>
~~~

Hàng đầu đã chiếm một vị trí dữ liệu mà không thực sự mang dữ liệu; tên bảng cũng không có ngữ nghĩa caption. Viết lại:

~~~html
<table>
  <caption>Danh sách khóa học</caption>
  <tr>
    <th scope="col">Khóa học</th>
    <th scope="col">Thời lượng</th>
  </tr>
  <tr>
    <td>HTML</td>
    <td>8 giờ</td>
  </tr>
</table>
~~~

## 3. Caption nên mô tả những gì?

Không có một công thức duy nhất về số chữ hoặc độ dài. Tuy nhiên, với dữ liệu có ngữ cảnh rõ ràng, caption thường hiệu quả khi bao gồm:

~~~text
[Loại/thông tin chính] + [đối tượng hoặc phạm vi] + [thời điểm nếu cần]
~~~

Chẳng hạn:

| Caption quá chung | Caption có ích hơn | Thông tin được làm rõ |
| --- | --- | --- |
| `Bảng 1` | `Lịch học HTML cơ bản – ba buổi đầu` | Chủ đề và phạm vi. |
| `Kết quả` | `Điểm thực hành HTML của lớp A – học kỳ 1` | Loại kết quả, nhóm và thời gian. |
| `So sánh` | `So sánh học phí các khóa học nền tảng` | Các đối tượng được so sánh. |
| `Thống kê` | `Số bài học đã hoàn thành theo tháng trong năm 2026` | Đại lượng và thời điểm. |
| `Bảng khóa học` | `Thời lượng khóa học HTML, CSS và JavaScript` | Phạm vi dữ liệu cụ thể. |

Caption phải **đúng với dữ liệu thật**. Nếu bảng chỉ có kết quả của **tháng 3**, caption “Tổng kết cả năm” sẽ gây hiểu nhầm dù cú pháp HTML hoàn toàn hợp lệ.

### Tránh nhồi hết nội dung bảng vào caption

Caption có nhiệm vụ **đặt tên và giải thích mục đích**, không phải đọc lại từng ô:

~~~html
<!-- Quá dài, lặp dữ liệu; khó quét nhanh -->
<caption>
  Khóa HTML có 8 giờ, khóa CSS có 10 giờ, khóa JavaScript
  có 14 giờ và cả ba đều dành cho người mới bắt đầu
</caption>
~~~

Cải thiện:

~~~html
<caption>Thời lượng các khóa học nền tảng</caption>
~~~

Để số giờ nằm trong các ô; mô tả thêm đối tượng học hoặc cách tính trong đoạn văn gần bảng khi cần.

### Caption có thể chứa văn bản được định dạng

Caption hỗ trợ nội dung thích hợp để diễn đạt tên bảng:

~~~html
<table>
  <caption>
    <strong>Học phí dự kiến</strong> cho các khóa học cơ bản
  </caption>
  <tr>
    <th scope="col">Khóa học</th>
    <th scope="col">Học phí (VNĐ)</th>
  </tr>
  <tr>
    <th scope="row">HTML</th>
    <td>500.000</td>
  </tr>
</table>
~~~

Lựa chọn chữ đậm hoặc CSS có thể giúp trình bày, nhưng **điều làm đây trở thành caption là thẻ `<caption>`**, không phải mức độ nhấn mạnh của chữ.

## 4. Caption khác tiêu đề hàng/cột như thế nào?

Đây là phân biệt quan trọng nhất khi viết bảng dữ liệu.

**Caption trả lời:** “Bảng này là bảng gì?”

**Header `<th>` trả lời:** “Hàng này/cột này có ý nghĩa gì?”

Ví dụ hoàn chỉnh:

~~~html
<table>
  <caption>Lịch học HTML cơ bản – ba buổi đầu</caption>
  <thead>
    <tr>
      <th scope="col">Buổi</th>
      <th scope="col">Chủ đề</th>
      <th scope="col">Thời lượng</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Buổi 1</th>
      <td>Cấu trúc tài liệu</td>
      <td>90 phút</td>
    </tr>
    <tr>
      <th scope="row">Buổi 2</th>
      <td>Tiêu đề và đoạn văn</td>
      <td>90 phút</td>
    </tr>
    <tr>
      <th scope="row">Buổi 3</th>
      <td>Liên kết và URL</td>
      <td>120 phút</td>
    </tr>
  </tbody>
</table>
~~~

Người đọc hiểu:

1. **Tên bảng:** lịch học HTML cơ bản trong ba buổi đầu.
2. **Tên cột:** buổi học, chủ đề, thời lượng.
3. **Tên hàng:** Buổi 1, Buổi 2, Buổi 3.
4. **Giá trị dữ liệu:** các chủ đề và số phút cụ thể.

Nếu chỉ có `<caption>` nhưng không có các ô `<th>` phù hợp, người dùng công nghệ hỗ trợ có thể biết tên bảng nhưng vẫn khó nhận ra **mối quan hệ của từng ô với hàng/cột**.

Nếu chỉ có `<th>` mà không có caption, người đọc có thể hiểu tên các cột nhưng **chưa biết bảng thuộc lớp học, giai đoạn hoặc mục đích nào**.

### Vai trò của `scope`

Với bảng đơn giản:

~~~html
<th scope="col">Thời lượng</th>
<th scope="row">Buổi 1</th>
~~~

- `scope="col"` chỉ định ô tiêu đề áp dụng cho **cột**.
- `scope="row"` chỉ định ô tiêu đề áp dụng cho **hàng**.

Việc liên kết dữ liệu với header giúp trình duyệt và công nghệ hỗ trợ cung cấp ngữ cảnh khi người dùng đi đến từng ô. Bảng phức tạp có nhiều tầng tiêu đề, ô ghép hoặc nhóm cột có thể cần kết hợp `scope` phù hợp, hoặc trong một số tình huống sử dụng `id`/`headers` để xác định rõ quan hệ. **Đừng dùng caption làm cách sửa thay cho header đang thiếu.**

## 5. Caption, h2, figcaption và mô tả dài: bốn vai trò khác nhau

Một trang có thể cần cả tiêu đề phần nội dung, caption và đoạn giải thích.

| Thành phần | Nói về điều gì? | Vị trí thông thường |
| --- | --- | --- |
| `<h2>` hoặc heading cấp phù hợp | Một **phần** trong dàn ý của bài/trang | Bên ngoài bảng, giới thiệu phần nội dung. |
| `<caption>` | **Tên/chủ đề của bảng dữ liệu** | Bên trong `<table>`, ở đầu bảng. |
| `<th>` | Ý nghĩa hàng, cột hoặc nhóm ô | Trong hàng/cấu trúc bảng. |
| Đoạn `<p>` giải thích | Cách đọc, điều kiện, đơn vị, nguồn hoặc ngoại lệ | Gần bảng, trước hoặc sau bảng. |
| `<figcaption>` | Chú thích cho một `<figure>` | Bên trong `<figure>`, trực tiếp gắn với figure. |

### Không dùng heading để thay caption

~~~html
<h2>Lịch học HTML cơ bản</h2>
<table>
  <tr><th>Buổi</th><th>Nội dung</th></tr>
  <tr><td>1</td><td>Cấu trúc HTML</td></tr>
</table>
~~~

Đoạn trên có một heading hợp lệ trước bảng, nhưng **không có caption gắn trực tiếp với bảng**. Nếu người dùng điều hướng theo bảng, mối liên hệ với heading nằm trước đó có thể không được công bố theo cách họ mong đợi.

Một phương án rõ ràng:

~~~html
<section aria-labelledby="schedule-section-title">
  <h2 id="schedule-section-title">Kế hoạch học tập</h2>
  <p>Phần này giới thiệu nội dung của những buổi học đầu tiên.</p>

  <table>
    <caption>Lịch học HTML cơ bản – ba buổi đầu</caption>
    <tr>
      <th scope="col">Buổi</th>
      <th scope="col">Nội dung</th>
    </tr>
    <tr>
      <th scope="row">Buổi 1</th>
      <td>Cấu trúc tài liệu HTML</td>
    </tr>
  </table>
</section>
~~~

Heading cho biết **phần lớn của bài**, caption cho biết **bảng cụ thể trong phần**.

### `<figcaption>` không phải `<caption>`

`<figure>` và `<figcaption>` dùng để nhóm hình, sơ đồ, ví dụ, đoạn mã hoặc nội dung tự chứa khác với phần chú thích tương ứng. Nếu bảng đã có `<caption>`, **không cần** thêm `<figcaption>` chỉ để đặt lại tên bảng.

Ví dụ không cần thiết:

~~~html
<figure>
  <table>
    <caption>Học phí khóa HTML</caption>
    <tr><th scope="col">Khóa</th><th scope="col">Giá</th></tr>
    <tr><td>HTML</td><td>500.000 VNĐ</td></tr>
  </table>
  <figcaption>Học phí khóa HTML</figcaption>
</figure>
~~~

Đây là **thông tin bị lặp** không thêm giá trị. Nếu có một lý do biên tập cụ thể để bọc bảng trong `<figure>`, hãy bảo đảm caption của bảng và chú thích figure không gây thông báo trùng lặp hoặc mâu thuẫn. Với đa số bảng dữ liệu đơn lẻ, dùng `<table>` + `<caption>` là đủ.

### Có nên dùng `title` hoặc `aria-label` để đặt tên bảng?

Ưu tiên phần tử **`<caption>` gốc của HTML** vì nó vừa tạo tên của bảng vừa có văn bản hiển thị cho người dùng.

~~~html
<!-- Nên: tên bảng hiện trong nội dung HTML -->
<table>
  <caption>Thời lượng các khóa học cơ bản</caption>
  ...
</table>
~~~

Nếu bảng có caption phù hợp, thường **không cần lặp tên** bằng `aria-label` hoặc `title` trên `<table>`. Thêm một tên khác có thể khiến **tên truy cập không khớp với caption đang hiển thị**, làm người dùng khó hiểu và người bảo trì khó sửa. Trong trường hợp đặc biệt không thể dùng caption, thuộc tính ARIA có thể tham gia vào việc đặt tên; nhưng bài này khuyến khích **giữ ngữ nghĩa HTML sẵn có**.

## 6. Khi nào cần mô tả thêm ngoài caption?

Tên bảng phải **ngắn gọn để định hướng**, nhưng dữ liệu đôi khi có quy ước cần giải thích:

- Mức học phí đã hay chưa gồm tài liệu học.
- Thời lượng tính theo phút hay giờ.
- Số liệu cập nhật vào thời điểm nào.
- Dấu gạch ngang có nghĩa “chưa có dữ liệu” hay “không áp dụng”.
- Một số cột được tính từ các cột khác như thế nào.

Những điều đó không nhất thiết phải nhồi vào caption. Có thể đặt **đoạn văn rõ nghĩa ngay trước hoặc sau bảng**, và liên kết đoạn giải thích với bảng bằng `aria-describedby` nếu phù hợp.

### Ví dụ: caption ngắn + mô tả cách đọc

~~~html
<p id="fees-description">
  Học phí được ghi bằng đồng Việt Nam (VNĐ), áp dụng cho
  một người học và chưa bao gồm tài liệu in. Dấu “—” nghĩa
  là chưa có mức phí được công bố.
</p>

<table aria-describedby="fees-description">
  <caption>Học phí dự kiến của các khóa học nền tảng</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Thời lượng</th>
      <th scope="col">Học phí (VNĐ)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">HTML cơ bản</th>
      <td>8 giờ</td>
      <td>500.000</td>
    </tr>
    <tr>
      <th scope="row">CSS cơ bản</th>
      <td>10 giờ</td>
      <td>600.000</td>
    </tr>
    <tr>
      <th scope="row">JavaScript cơ bản</th>
      <td>14 giờ</td>
      <td>—</td>
    </tr>
  </tbody>
</table>
~~~

Trong ví dụ:

1. `<caption>` đặt **tên bảng**.
2. Đoạn `<p id="fees-description">` mô tả cách hiểu **đơn vị, phạm vi áp dụng và ký hiệu**.
3. `aria-describedby="fees-description"` tham chiếu đoạn văn để cung cấp **mô tả bổ sung** trong ngữ cảnh công nghệ hỗ trợ.
4. Các ô `<th>` xác định ý nghĩa của hàng và cột; chúng không bị thay thế bởi caption hay đoạn giải thích.
5. Đoạn `<p>` vẫn được nhìn thấy bằng mắt ngay cả khi ARIA hoặc công nghệ hỗ trợ không được sử dụng.

**Lưu ý:** `aria-describedby` không tự làm đoạn văn xuất hiện trên trang; nó chỉ tham chiếu đến nội dung đã tồn tại. Cách công nghệ hỗ trợ công bố mô tả và thời điểm công bố có thể khác nhau. Đừng đưa toàn bộ nội dung dài vào một thuộc tính ARIA hoặc kỳ vọng mọi trình đọc màn hình sẽ đọc cùng một chuỗi theo cùng cách.

### Đặt đoạn giải thích ở đâu?

Có thể đặt trước bảng để người đọc biết **cách đọc** ngay khi bắt đầu; cũng có thể đặt sau bảng nếu đó là ghi chú hoặc nguồn dữ liệu không cản trở việc đọc. Chọn vị trí theo luồng nội dung và xác định liên hệ rõ ràng.

Ví dụ một ghi chú sau bảng:

~~~html
<table aria-describedby="result-note">
  <caption>Kết quả ba bài thực hành HTML</caption>
  <thead>
    <tr><th scope="col">Bài</th><th scope="col">Điểm</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">Bài 1</th><td>8/10</td></tr>
    <tr><th scope="row">Bài 2</th><td>9/10</td></tr>
    <tr><th scope="row">Bài 3</th><td>10/10</td></tr>
  </tbody>
</table>
<p id="result-note">
  Mỗi bài được chấm theo thang điểm 10; đây là dữ liệu minh họa,
  không phải kết quả của học viên thực tế.
</p>
~~~

Đặt mô tả bằng HTML hiển thị gần bảng sẽ hữu ích hơn khi chỉ chèn một ghi chú vào tooltip hoặc mã JavaScript vốn có thể không tải.

## 7. Không dùng thuộc tính `summary` lỗi thời để giải thích bảng

Một số tài liệu HTML cũ có ví dụ như:

~~~html
<!-- Không dùng cho HTML hiện đại -->
<table summary="Bảng có ba hàng dữ liệu về học phí khóa học">
  ...
</table>
~~~

Thuộc tính `summary` trên `<table>` là **tính năng lỗi thời/không phù hợp trong HTML hiện đại**. Không nên sử dụng nó như cách mặc định để mô tả mục đích bảng.

Thay vào đó:

1. Dùng `<caption>` để đặt tên bảng.
2. Dùng `<th>`, `scope` và cấu trúc bảng phù hợp để xác định quan hệ dữ liệu.
3. Giải thích những quy ước đặc biệt bằng **văn bản hiển thị** gần bảng.
4. Cân nhắc `aria-describedby` tham chiếu đoạn mô tả khi cần kết nối rõ với bảng cho công nghệ hỗ trợ.

Tránh thói quen “bảng càng phức tạp thì caption càng dài”. Caption ngắn, rõ ràng kết hợp cấu trúc header chính xác và giải thích phù hợp thường dễ sử dụng hơn.

## 8. Bảng đơn giản, bảng phức tạp và giới hạn của caption

Một bảng hai cột đôi khi có thể hiểu ngay từ caption và header:

~~~html
<table>
  <caption>Thời lượng các khóa học nhập môn</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Số giờ</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>8</td></tr>
    <tr><th scope="row">CSS</th><td>10</td></tr>
  </tbody>
</table>
~~~

Với bảng có nhiều tầng cột như **Học phí theo quý và cấp độ**, caption vẫn chỉ tên **toàn bộ bảng**:

~~~html
<table>
  <caption>Học phí tham khảo theo cấp độ và quý (nghìn VNĐ)</caption>
  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="2"></colgroup>
  <thead>
    <tr>
      <th scope="col" rowspan="2">Cấp độ</th>
      <th scope="colgroup" colspan="2">Quý I</th>
      <th scope="colgroup" colspan="2">Quý II</th>
    </tr>
    <tr>
      <th scope="col">Online</th>
      <th scope="col">Trực tiếp</th>
      <th scope="col">Online</th>
      <th scope="col">Trực tiếp</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cơ bản</th>
      <td>500</td>
      <td>650</td>
      <td>550</td>
      <td>700</td>
    </tr>
    <tr>
      <th scope="row">Nâng cao</th>
      <td>800</td>
      <td>950</td>
      <td>850</td>
      <td>1.000</td>
    </tr>
  </tbody>
</table>
~~~

Caption giúp biết chủ đề, phạm vi và đơn vị tiền của bảng. Nhưng để hiểu ô **700** là gì, người dùng còn cần quan hệ:

~~~text
Hàng: Cơ bản
Nhóm cột: Quý II
Cột con: Trực tiếp
Giá trị: 700 nghìn VNĐ
~~~

Đó là công việc của **cấu trúc tiêu đề bảng**, không phải chỉ của caption. Những bảng phức tạp có thể cần kiểm tra thêm quan hệ `scope`, `rowspan`, `colspan` hoặc mô hình `id`/`headers` tùy cấu trúc. Nếu bảng quá khó hiểu, đôi khi chia thành các bảng đơn giản hơn sẽ tốt hơn một bảng duy nhất có caption rất dài.

**Chú ý học thuật:** Đoạn mã minh họa nhóm cột, không phải bài hướng dẫn đầy đủ về mọi quy tắc liên kết header trong bảng phức tạp. Hãy kiểm tra cây trợ năng và cách đọc ô bằng trình đọc màn hình khi dữ liệu quan trọng.

## 9. Caption nên hiện ra hay được ẩn bằng CSS?

### Mặc định: hiển thị caption

Theo kiểu mặc định của nhiều trình duyệt, caption thường ở **phía trên bảng**. Bạn có thể điều chỉnh cách trình bày:

~~~html
<table class="course-table">
  <caption>Danh sách các bài học HTML cơ bản</caption>
  <thead>
    <tr>
      <th scope="col">Bài</th>
      <th scope="col">Chủ đề</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">1</th><td>Cấu trúc HTML</td></tr>
  </tbody>
</table>
~~~

~~~css
.course-table {
  border-collapse: collapse;
}

.course-table caption {
  caption-side: top;
  text-align: left;
  font-weight: 700;
  margin-bottom: 0.5rem;
}

.course-table th,
.course-table td {
  border: 1px solid #aaa;
  padding: 0.5rem;
}
~~~

`caption-side` ảnh hưởng **vị trí trình bày** của caption (thường là `top` hoặc `bottom` trong các triển khai phổ biến), không thay đổi ý nghĩa HTML và không phải cách thay thứ tự đọc có ý nghĩa. CSS được viết riêng, nên khi stylesheet không tải, caption vẫn là một phần của tài liệu.

### Khi thiết kế không muốn hiển thị caption

Đôi khi một bảng nằm ngay sau một tiêu đề trực quan đã nêu đủ chủ đề, và người thiết kế muốn tránh **lặp chữ** trên giao diện. Trước khi ẩn caption, cân nhắc chỉnh lại tiêu đề phần và caption để chúng bổ sung cho nhau; ví dụ:

~~~html
<h2>Khóa học tháng 4</h2>
<table>
  <caption>Lịch học theo buổi</caption>
  ...
</table>
~~~

Nếu thực sự cần ẩn caption khỏi giao diện nhưng vẫn giữ nó trong nội dung phục vụ công nghệ hỗ trợ, có thể cân nhắc kỹ thuật **visually hidden** đã được kiểm thử:

~~~html
<table>
  <caption class="visually-hidden">Lịch học HTML – tháng 4</caption>
  <tr>
    <th scope="col">Buổi</th>
    <th scope="col">Chủ đề</th>
  </tr>
  <tr>
    <th scope="row">Buổi 1</th>
    <td>Cấu trúc HTML</td>
  </tr>
</table>
~~~

~~~css
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
~~~

**Cảnh báo:** Cách ẩn bằng CSS có thể có khác biệt tương tác/bố cục khi áp dụng cho `<caption>` trên các trình duyệt. Hãy kiểm tra trong Accessibility Tree và bằng công nghệ hỗ trợ mục tiêu. Không coi đoạn CSS là một bảo đảm tuyệt đối.

Tránh:

~~~css
/* Không phù hợp nếu vẫn muốn caption có thể được đọc theo cây trợ năng */
caption {
  display: none;
}
~~~

`display: none` thường loại nội dung khỏi cây tiếp cận, khiến người dùng không nhận được tên bảng như dự định. Tương tự, `hidden` hoặc `aria-hidden="true"` trên caption có thể xóa đi thông tin cần thiết. **Ưu tiên caption nhìn thấy được** vì dễ sử dụng, dễ kiểm tra và ít phụ thuộc kỹ thuật đặc biệt.

## 10. Bảng trên màn hình nhỏ và khi dữ liệu tải chậm

### 10.1. Giữ bảng dữ liệu đúng ngữ nghĩa khi điều chỉnh bố cục

Một bảng nhiều cột có thể rộng hơn màn hình di động. Đừng vì vậy mà chuyển dữ liệu thành hàng loạt `<div>` không còn quan hệ header–data, nếu không có giải pháp trợ năng phù hợp.

Ví dụ bọc bảng trong vùng có thể cuộn ngang:

~~~html
<div class="table-scroll">
  <table>
    <caption>Thống kê bài học HTML theo tháng</caption>
    <thead>
      <tr>
        <th scope="col">Tháng</th>
        <th scope="col">Số bài đã xuất bản</th>
        <th scope="col">Số bài đang biên tập</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Tháng 1</th>
        <td>6</td>
        <td>2</td>
      </tr>
      <tr>
        <th scope="row">Tháng 2</th>
        <td>8</td>
        <td>1</td>
      </tr>
    </tbody>
  </table>
</div>
~~~

~~~css
.table-scroll {
  overflow-x: auto;
  max-width: 100%;
}
~~~

Caption vẫn là con của `<table>` và giữ ngữ nghĩa. Khi xây dựng thật, phải thử **bàn phím, phóng to trang và thiết bị cảm ứng** để bảo đảm người dùng có thể tiếp cận tất cả cột. Trong một số trình duyệt, vùng cuộn cần giải pháp điều hướng bàn phím riêng; nếu thêm `tabindex`/`role` cho wrapper, hãy đặt tên rõ và kiểm tra để không tạo điểm dừng hoặc landmark dư thừa.

### 10.2. Nếu dữ liệu được tải bằng JavaScript

Nếu trang cần tải số liệu từ API, có thể đặt **tên bảng và header trong HTML ban đầu** để người dùng biết phần nào đang chờ dữ liệu:

~~~html
<section aria-labelledby="completion-heading">
  <h2 id="completion-heading">Tiến độ học tập</h2>
  <p id="load-status" role="status">Đang tải số liệu...</p>

  <table>
    <caption>Tổng số bài học đã hoàn thành theo khóa học</caption>
    <thead>
      <tr>
        <th scope="col">Khóa học</th>
        <th scope="col">Số bài hoàn thành</th>
      </tr>
    </thead>
    <tbody id="completion-rows"></tbody>
  </table>
</section>
~~~

Khi dữ liệu đến, JavaScript có thể thêm các hàng `<tr>` và ô `<th>`/`<td>` bằng phương pháp tạo DOM an toàn; cập nhật trạng thái “Đã tải số liệu” hoặc thông báo lỗi. **Không đưa dữ liệu chưa được escape vào `innerHTML` từ nguồn không tin cậy.**

Nếu JavaScript không hoạt động, một bảng rỗng vẫn có tên nhưng **chưa có dữ liệu hữu ích**. Trang nên cung cấp thông báo về giới hạn và, khi có thể, một đường dẫn đến bản thông tin do máy chủ dựng sẵn. Chẳng hạn, bạn có thể dùng:

~~~html
<noscript>
  <p>
    Trang cần JavaScript để tải thống kê mới nhất.
    <a href="/bao-cao-tinh">Xem bản báo cáo tĩnh</a>.
  </p>
</noscript>
~~~

URL `/bao-cao-tinh` chỉ là ví dụ; để hoạt động thật phải có trang báo cáo tĩnh tồn tại. **Không đưa caption cập nhật từ dữ liệu chưa tải thành thông tin sai** như “Kết quả học kỳ 2” khi bảng đang hiển thị dữ liệu học kỳ 1.

## 11. Kiểm tra caption bằng trình duyệt và DevTools

### 11.1. Xác nhận HTML nguồn và DOM

1. Tạo tệp `index.html` từ một trong các ví dụ hợp lệ, lưu bằng UTF-8 rồi mở trong trình duyệt.
2. Dùng **View Page Source / Xem nguồn trang** để xác định `<caption>` xuất hiện trong `<table>` và trước `<thead>`/`<tbody>`.
3. Mở **DevTools → Elements/Inspector**, mở cây của `<table>`, so sánh thứ tự phần tử trong DOM với mã nguồn.
4. Kiểm tra xem caption có đúng nội dung bảng và có bị CSS/JS làm ẩn hoặc thay đổi không.
5. Khi có nhiều bảng, đọc tên từng caption như một danh sách để xem các bảng có dễ phân biệt với nhau không.

### 11.2. Liệt kê bảng và caption trong Console

Chạy đoạn JavaScript **chỉ đọc** sau trên trang thử nghiệm:

~~~js
const tables = [...document.querySelectorAll("table")];

console.table(tables.map((table, index) => ({
  number: index + 1,
  caption: table.caption?.textContent.trim() || "(không có caption)",
  rowCount: table.rows.length,
  headerCount: table.querySelectorAll("th").length,
  descriptionId: table.getAttribute("aria-describedby") || "(không có)"
})));
~~~

`HTMLTableElement.caption` cung cấp phần tử caption trực tiếp của bảng nếu có. Trường `rowCount` gồm những hàng được trình duyệt nhận diện trong bảng; `headerCount` đếm thẻ `<th>`, nhưng **không xác minh** quan hệ header với dữ liệu đã đúng.

Bạn có thể phát hiện những trường hợp **đáng rà soát**, không phải lỗi chắc chắn:

~~~js
const needsReview = tables.filter((table) => {
  const caption = table.caption?.textContent.trim() ?? "";
  return !caption || caption.toLowerCase() === "bảng 1";
});

console.log("Số bảng cần xem lại caption:", needsReview.length);
~~~

Ví dụ có thể có bảng không dùng caption trong một trường hợp đặc biệt được thiết kế khác, vì thế **không phải mọi bảng không có caption đều chắc chắn sai chuẩn**. Việc xác định có đáp ứng nhu cầu người dùng hay không cần dựa trên mục đích tài liệu và tên truy cập thực tế của bảng.

### 11.3. Xem tên trong Accessibility Tree

Trong DevTools của Chrome/Edge hoặc công cụ Accessibility của Firefox, chọn phần tử `<table>` rồi tìm thông tin về:

- Vai trò tương ứng với bảng dữ liệu (thường là `table`).
- **Accessible name**, thường được lấy từ caption của bảng khi không có nguồn tên khác ghi đè.
- **Accessible description** khi có `aria-describedby` tham chiếu đúng tới đoạn mô tả.
- Quan hệ tiêu đề cột/hàng với ô dữ liệu trong các công cụ có thể kiểm tra được.

Cách công cụ hiển thị role/name/description có thể khác nhau theo phiên bản. Nếu kiểm tra với trình đọc màn hình, hãy thử **đi thẳng đến bảng** thay vì luôn đọc đoạn trước bảng; đây là cách kiểm nghiệm caption có giúp định hướng độc lập không.

### 11.4. Thử khi CSS hoặc dữ liệu không sẵn sàng

1. Tạm vô hiệu stylesheet trong môi trường thử nghiệm: caption có còn được trình bày cùng bảng không?
2. Thu nhỏ viewport: tên bảng có còn liên quan tới dữ liệu khi phải cuộn ngang không?
3. Giả lập kết nối chậm: caption và header có xuất hiện từ HTML ban đầu không?
4. Nếu JavaScript tải dữ liệu thất bại, người dùng có nhận được trạng thái rõ ràng và phương án tiếp tục không?
5. Nếu một đoạn mô tả được gắn bằng `aria-describedby`, kiểm tra `id` tham chiếu vẫn tồn tại trong DOM.

## 12. Những lỗi thường gặp và cách xử lý

| Hiện tượng | Vấn đề | Cách sửa |
| --- | --- | --- |
| `<caption>Bảng 1</caption>` | Không cho biết chủ đề bảng. | Đặt tên theo dữ liệu, phạm vi và thời điểm khi cần. |
| Không có `<caption>` nhưng có `<h2>` đứng trước | Tên phần nội dung chưa chắc là tên gắn trực tiếp với bảng. | Thêm caption thích hợp hoặc thiết kế tên truy cập rõ ràng. |
| Caption được viết sau `<thead>` | Sai thứ tự cấu trúc con của table. | Đặt caption làm phần tử đầu trong table. |
| Dùng `<tr><td colspan="…">` làm tên bảng | Biến tên bảng thành một hàng dữ liệu giả. | Dùng `<caption>`. |
| Có caption nhưng các cột chỉ chứa `<td>` | Thiếu ngữ nghĩa tiêu đề cột/hàng. | Dùng `<th>` với quan hệ phù hợp. |
| Caption mô tả “năm 2026” nhưng dữ liệu chỉ thuộc tháng 1 | Nội dung sai ngữ cảnh. | Viết phạm vi chính xác và cập nhật cùng dữ liệu. |
| Caption ghi lại tất cả số liệu trong bảng | Quá dài, lặp dữ liệu, khó quét. | Đặt tên ngắn, để số liệu trong ô; dùng đoạn văn để giải thích quy tắc. |
| Bảng có mô tả dài chỉ đặt trong `title`/tooltip | Người dùng bàn phím/cảm ứng không chắc nhận được. | Viết văn bản hiển thị gần bảng; tham chiếu bằng `aria-describedby` khi phù hợp. |
| Dùng `summary` trên `<table>` | Thuộc tính lỗi thời. | Dùng caption, header và văn bản mô tả. |
| `aria-label` trùng hoặc mâu thuẫn caption | Tên truy cập có thể khác nội dung người dùng thấy. | Ưu tiên caption gốc; tránh nguồn tên mâu thuẫn. |
| CSS `display:none` cho caption | Có thể làm mất tên bảng trong cây trợ năng. | Ưu tiên hiện caption; nếu ẩn trực quan, dùng kỹ thuật đã kiểm thử. |
| Dùng bảng chỉ để dàn hai cột nội dung | Không có quan hệ dữ liệu hàng/cột thật. | Dùng CSS Grid/Flexbox và cấu trúc ngữ nghĩa phù hợp. |
| Bảng sinh sau khi JS tải, không có thông tin khi lỗi | Người dùng không biết bảng lẽ ra nói gì. | Giữ caption/header và trạng thái trong HTML ban đầu; có phương án dự phòng. |

## 13. Bài tập thực hành

### Bài 1: Thêm caption cho bảng lịch học

Đầu vào:

~~~html
<table>
  <thead>
    <tr>
      <th scope="col">Buổi</th>
      <th scope="col">Chủ đề</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>1</td><td>Cấu trúc HTML</td></tr>
    <tr><td>2</td><td>Liên kết</td></tr>
    <tr><td>3</td><td>Biểu mẫu</td></tr>
  </tbody>
</table>
~~~

Giả sử bảng ghi ba buổi đầu của lớp **HTML cơ bản**. Hãy:

1. Thêm caption rõ nghĩa đúng vị trí.
2. Giữ tiêu đề cột.
3. Cân nhắc làm rõ số buổi như tiêu đề hàng nếu muốn người đọc dễ theo dõi hàng.

### Bài 2: Sửa một caption quá chung

Trang có ba bảng:

~~~text
Bảng 1: các khóa HTML, CSS, JavaScript và tổng số giờ học
Bảng 2: học phí tương ứng theo VNĐ
Bảng 3: số bài học đã hoàn thành trong tháng 1, 2, 3 của năm 2026
~~~

Hiện cả ba đều có caption `Dữ liệu`.

**Yêu cầu:** Đặt ba tên bảng khác nhau, vừa đủ cụ thể và không nhồi toàn bộ số liệu vào caption.

### Bài 3: Tách caption và mô tả dài

Bạn có bảng học phí:

~~~text
Khóa học      Học phí
HTML          500.000
CSS           600.000
JavaScript    —
~~~

Giả định: mức tiền bằng **VNĐ**, chưa bao gồm tài liệu in; `—` nghĩa là chưa công bố học phí. Hãy viết:

1. Caption đặt tên bảng.
2. Các `<th>` cho cột và hàng thích hợp.
3. Một đoạn mô tả **hiển thị**, có `id`.
4. `aria-describedby` trên bảng liên kết đến đoạn mô tả.

### Bài 4: Phân biệt caption và heading

Trang bài học có heading `<h2>Tiến độ học tập</h2>`. Dưới đó có **hai bảng**: số bài đã hoàn thành và số bài chưa hoàn thành của ba khóa học.

**Yêu cầu:** Giữ heading phần, thêm hai caption **phân biệt rõ** hai bảng. Giải thích vì sao chỉ dùng một heading chung chưa đủ cho hai bảng.

### Bài 5: Kiểm tra trong trình duyệt

Chọn bảng ở bài 1 hoặc bài 3 rồi:

1. Lưu thành tài liệu HTML có `<!doctype html>`, `<html lang="vi">`, `<head>` và `<body>`.
2. Mở bằng trình duyệt, xem caption ở giao diện.
3. Mở DevTools → Elements, kiểm tra caption đứng trước các phần tử cấu trúc khác.
4. Chạy mã phần 11.2 để lấy danh sách tên bảng.
5. Bật/tắt stylesheet trong bản thử nghiệm; ghi lại điều gì vẫn đọc được.

### Tự đối chiếu

**Bài 1 – một cách sửa hợp lệ:**

~~~html
<table>
  <caption>Lịch học HTML cơ bản – ba buổi đầu</caption>
  <thead>
    <tr>
      <th scope="col">Buổi</th>
      <th scope="col">Chủ đề</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">1</th><td>Cấu trúc HTML</td></tr>
    <tr><th scope="row">2</th><td>Liên kết</td></tr>
    <tr><th scope="row">3</th><td>Biểu mẫu</td></tr>
  </tbody>
</table>
~~~

**Bài 2:** Ba caption có thể lần lượt là **“Thời lượng các khóa học HTML, CSS và JavaScript”**, **“Học phí các khóa học nền tảng (VNĐ)”** và **“Số bài học đã hoàn thành theo tháng, quý I năm 2026”**. Độ dài phù hợp vì mỗi tên cho biết **nội dung và phạm vi**, không liệt kê lại dữ liệu.

**Bài 3 – ví dụ đáp án:**

~~~html
<p id="tuition-note">
  Học phí tính theo VNĐ và chưa gồm tài liệu in;
  dấu “—” nghĩa là chưa công bố.
</p>

<table aria-describedby="tuition-note">
  <caption>Học phí dự kiến của các khóa học nền tảng</caption>
  <thead>
    <tr>
      <th scope="col">Khóa học</th>
      <th scope="col">Học phí (VNĐ)</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">HTML</th><td>500.000</td></tr>
    <tr><th scope="row">CSS</th><td>600.000</td></tr>
    <tr><th scope="row">JavaScript</th><td>—</td></tr>
  </tbody>
</table>
~~~

Ở đây caption và đoạn mô tả cùng góp phần giải thích bảng nhưng **không thay thế nhau**.

**Bài 4:** Heading của phần có thể giữ là **“Tiến độ học tập”**. Hai caption gợi ý: **“Số bài học đã hoàn thành theo khóa học”** và **“Số bài học chưa hoàn thành theo khóa học”**. Khi đi thẳng đến bảng thứ hai, người dùng vẫn biết nó nói về dữ liệu chưa hoàn thành mà không phải tìm lại heading chung.

**Bài 5:** Kết quả chính xác phụ thuộc tài liệu và trình duyệt bạn dùng. Điều cần xác nhận là `table.caption` trả về nội dung mong muốn, HTML nguồn/DOM có cấu trúc đúng, và nội dung vẫn hiểu được khi không có CSS. Nếu có `aria-describedby`, kiểm tra đoạn mô tả tồn tại và khả năng công nghệ hỗ trợ nhận nó.

## 14. Checklist trước khi xuất bản

- [ ] Bảng thực sự là **bảng dữ liệu**, không phải công cụ dàn trang.
- [ ] Caption mô tả rõ chủ đề và phạm vi của bảng, không chỉ ghi “Bảng 1” hoặc “Dữ liệu”.
- [ ] `<caption>` nằm trong `<table>` và là phần tử đầu của cấu trúc bảng.
- [ ] Không có hai caption hoặc các tên truy cập mâu thuẫn cho cùng một bảng.
- [ ] Tiêu đề phần `<h2>` và caption của bảng có vai trò riêng, không gây lặp vô nghĩa.
- [ ] Những cột/hàng cần tiêu đề đã dùng `<th>` và quan hệ `scope` phù hợp.
- [ ] Đơn vị, thời điểm, nguồn dữ liệu và ngoại lệ được giải thích đủ trong caption/header hoặc văn bản gần bảng.
- [ ] Khi cần mô tả thêm, đoạn văn hiển thị có thể được tham chiếu bởi `aria-describedby`.
- [ ] Không dùng `summary` lỗi thời làm phương án mô tả bảng.
- [ ] Caption không bị xóa khỏi cây trợ năng chỉ để đáp ứng kiểu dáng; ưu tiên hiện trực quan.
- [ ] Bảng vẫn đọc/điều hướng được ở màn hình nhỏ, khi phóng to và bằng bàn phím.
- [ ] HTML ban đầu có tên bảng/cấu trúc cần thiết; lỗi tải CSS/JavaScript không làm mất toàn bộ ngữ cảnh.
- [ ] Đã kiểm tra HTML nguồn, DOM, danh sách bảng và tên/mô tả trợ năng bằng công cụ phù hợp.

**Ghi nhớ:** `<caption>` trả lời **“Bảng này nói về điều gì?”**; `<th>` trả lời **“Hàng hoặc cột này có ý nghĩa gì?”**; đoạn mô tả bổ sung trả lời **“Cần biết điều kiện nào để hiểu đúng dữ liệu?”**. Phối hợp ba lớp thông tin ấy tạo ra bảng HTML có ngữ nghĩa, dễ tiếp cận và có thể hiểu ngay cả khi giao diện chưa được trang trí hoặc dữ liệu đến chậm.
