# start, reversed và value khi thứ tự đánh số có ý nghĩa

Một danh sách có thể chỉ tập hợp các mục liên quan, nhưng cũng có trường hợp **thứ tự và con số của từng mục mang thông tin quan trọng**: các bước thao tác, vị trí trong bảng xếp hạng, thứ tự câu hỏi hoặc một đoạn của quy trình dài. Trong HTML, `<ol>` biểu diễn danh sách có thứ tự (*ordered list*); các thuộc tính `start` và `reversed` trên `<ol>`, cùng `value` trên `<li>`, giúp thể hiện **giá trị đánh số có chủ đích** thay vì chỉ dựa vào hình thức bên ngoài.

Đây là nội dung thuộc chương **Danh sách** của module **WEB_HTML**. Mục tiêu là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu cách trình duyệt phân tích tài liệu thành DOM và giữ nội dung hữu ích khi CSS, JavaScript hoặc tài nguyên ngoài tải chậm hay gặp lỗi. Một danh sách HTML được đánh dấu đúng sẽ giữ được trình tự của các bước ngay cả khi trang mất kiểu dáng.

Sau bài này, bạn có thể:

- Chọn `<ol>` thay vì `<ul>` khi **thứ tự có ý nghĩa**, và đặt mỗi mục trong một `<li>`.
- Dùng `start` để bắt đầu từ một số khác 1; dùng `reversed` để đánh số giảm dần.
- Dùng `value` trên một `<li>` để gán số riêng cho mục đó và hiểu ảnh hưởng lên các mục theo sau.
- Kết hợp ba thuộc tính mà vẫn tính đúng số thứ tự của từng mục.
- Phân biệt **thứ tự các phần tử trong DOM**, **giá trị số của danh sách** và **cách CSS vẽ dấu đánh số**.
- Kiểm tra các tình huống danh sách lồng nhau, chia thành nhiều phần, cập nhật bằng JavaScript và khả năng tiếp cận.

## 1. Trước hết, chọn đúng loại danh sách

HTML có ba nhóm cấu trúc danh sách phổ biến:

| Phần tử | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| `<ol>` | Danh sách mà thứ tự các mục mang ý nghĩa. | Các bước cài đặt, hạng nhất–nhì–ba, chuỗi sự kiện theo trình tự. |
| `<ul>` | Tập hợp các mục mà thứ tự không mang ý nghĩa chủ yếu. | Các tính năng, nguyên liệu không yêu cầu trình tự, nhóm liên kết cùng cấp. |
| `<dl>` | Danh sách các nhóm thuật ngữ/tên và phần mô tả/giá trị tương ứng. | Thuật ngữ–định nghĩa, nhãn–giải thích. |

Ví dụ một quy trình:

~~~html
<h2>Các bước đăng ký khóa học</h2>
<ol>
  <li>Chọn khóa học.</li>
  <li>Điền thông tin đăng ký.</li>
  <li>Xác nhận thông tin.</li>
  <li>Hoàn tất đăng ký.</li>
</ol>
~~~

Nếu đổi vị trí bước “Xác nhận thông tin” lên trước “Điền thông tin”, ý nghĩa quy trình bị sai. Đây là lý do nên dùng `ol`, kể cả khi CSS có thể làm một `ul` trông giống danh sách đánh số.

Ngược lại, với nhóm tùy chọn độc lập:

~~~html
<h2>Nội dung sẽ được học</h2>
<ul>
  <li>Cấu trúc tài liệu HTML</li>
  <li>Liên kết và hình ảnh</li>
  <li>Bảng và biểu mẫu</li>
</ul>
~~~

Nếu việc đảo thứ tự các mục không thay đổi ý nghĩa của nhóm, `ul` thường thích hợp hơn.

**Lưu ý về cấu trúc:** một `<ol>` phải chứa các mục danh sách `<li>` làm con (ngoài các phần tử hỗ trợ script theo quy tắc nội dung HTML). Văn bản của từng mục và các phần tử như `p`, `a`, `strong` hay danh sách con có thể nằm **bên trong `li`**.

## 2. Cách đánh số mặc định của `<ol>`

Một danh sách có thứ tự thông thường bắt đầu ở **1** và tăng dần từng đơn vị:

~~~html
<ol>
  <li>Đọc yêu cầu.</li>
  <li>Chuẩn bị tài liệu.</li>
  <li>Nộp bài thực hành.</li>
</ol>
~~~

Kết quả đánh số mặc định, nếu trình duyệt dùng dấu số thập phân:

~~~text
1. Đọc yêu cầu.
2. Chuẩn bị tài liệu.
3. Nộp bài thực hành.
~~~

Mỗi mục `li` là một phần tử trong DOM. Số đánh dấu được trình duyệt tính và trình bày dựa trên loại danh sách, các thuộc tính đánh số và CSS. Bạn **không cần tự gõ chuỗi “1.”, “2.”** vào nội dung từng mục:

~~~html
<!-- Tránh: dễ gây lặp số và sai khi đổi thứ tự -->
<ol>
  <li>1. Đọc yêu cầu.</li>
  <li>2. Chuẩn bị tài liệu.</li>
</ol>

<!-- Đúng: trình duyệt quản lý dấu số -->
<ol>
  <li>Đọc yêu cầu.</li>
  <li>Chuẩn bị tài liệu.</li>
</ol>
~~~

Người dùng trình đọc màn hình có thể được thông báo rằng họ đang ở trong một danh sách và di chuyển theo các mục. Cách công cụ hỗ trợ đọc **con số cụ thể** thay đổi theo trình duyệt, công nghệ hỗ trợ và kiểu đánh dấu; vì vậy, nếu một số là dữ kiện nghiệp vụ bắt buộc phải nghe hoặc nhìn thấy, đừng phụ thuộc hoàn toàn vào dấu đánh số được vẽ.

## 3. `start`: tiếp tục đánh số từ một mốc khác 1

`start` là thuộc tính của **`<ol>`** để xác định giá trị thứ tự ban đầu của danh sách.

Ví dụ một quy trình được chia thành hai trang nhưng vẫn giữ số bước:

~~~html
<h1>Hướng dẫn cài đặt — phần 2</h1>
<p>Tiếp tục sau bước 1 đến 3 ở phần trước.</p>

<ol start="4">
  <li>Kiểm tra cấu hình.</li>
  <li>Chạy ứng dụng.</li>
  <li>Xác minh kết quả.</li>
</ol>
~~~

Kết quả:

~~~text
4. Kiểm tra cấu hình.
5. Chạy ứng dụng.
6. Xác minh kết quả.
~~~

Điểm cần nhớ:

- `start` áp dụng cho **danh sách `ol`**, không phải cho `ul` hoặc từng `li`.
- Giá trị là **một số nguyên**, không phải số thập phân có phần lẻ hay chuỗi như `"bốn"`. Các số như `0` hoặc số âm cũng có thể là giá trị thứ tự HTML hợp lệ nếu có ý nghĩa với nội dung.
- Khi không có `start` và không có `reversed`, mục đầu tiên mặc định có giá trị **1**.
- `start` đặt con số cho **mục đầu tiên của danh sách**, không chèn các mục còn thiếu và không tự tạo liên kết đến phần trước.
- Nếu người dùng phải thực hiện bước 1 đến bước 3 trước, cần **giải thích hoặc dẫn liên kết** đến phần trước; số `4` tự nó không cung cấp toàn bộ bối cảnh.

Ví dụ khác về phần tiếp theo của bảng xếp hạng:

~~~html
<h2>Các vị trí từ 11 đến 13</h2>
<ol start="11">
  <li>Đội A</li>
  <li>Đội B</li>
  <li>Đội C</li>
</ol>
~~~

Kết quả là các hạng 11, 12, 13. Nên ghi rõ tiêu đề “Các vị trí từ 11 đến 13” để người đọc hiểu đây là một đoạn của danh sách lớn hơn.

### `start` không thay đổi thứ tự đọc

Thuộc tính `start` chỉ đặt **giá trị số**. Dù `start="11"`, phần tử `li` thứ nhất vẫn là mục đầu tiên trong DOM, đứng trước các mục khác trong thứ tự đọc và điều hướng. Điều này hữu ích khi hiển thị một trang con của danh sách xếp hạng mà không cần tự viết con số vào tên từng đội.

## 4. `reversed`: đánh số giảm dần

Khi `<ol>` có thuộc tính Boolean `reversed`, các mục sẽ được **đánh số giảm dần**, thay vì tăng dần.

~~~html
<h2>Đếm ngược ba giai đoạn</h2>
<ol reversed>
  <li>Chuẩn bị phát hành.</li>
  <li>Kiểm thử lần cuối.</li>
  <li>Phát hành.</li>
</ol>
~~~

Với ba mục `li` trực tiếp và không khai báo `start`, trình duyệt đánh số:

~~~text
3. Chuẩn bị phát hành.
2. Kiểm thử lần cuối.
1. Phát hành.
~~~

**Khi có `reversed` mà không có `start`**, giá trị bắt đầu mặc định thường bằng **số mục `li` trực tiếp của `ol`**; mỗi mục sau giảm một đơn vị. Danh sách con lồng bên trong một mục có bộ đếm riêng, không cộng số lượng mục con vào danh sách cha.

Nếu muốn đếm ngược từ con số khác, dùng `start` cùng `reversed`:

~~~html
<ol start="10" reversed>
  <li>Mốc 10</li>
  <li>Mốc 9</li>
  <li>Mốc 8</li>
</ol>
~~~

Kết quả là **10, 9, 8**, vì `start="10"` đặt giá trị đầu, còn `reversed` quy định chiều giảm dần.

### `reversed` là thuộc tính Boolean

Trong HTML, **sự hiện diện** của thuộc tính Boolean mới quyết định nó được bật:

~~~html
<!-- Đúng: đánh số giảm -->
<ol reversed>
  <li>Hạng ba</li>
  <li>Hạng hai</li>
  <li>Hạng nhất</li>
</ol>

<!-- Sai nếu muốn đánh số tăng: vẫn là reversed -->
<ol reversed="false">
  <li>Mục đầu</li>
  <li>Mục sau</li>
</ol>
~~~

`reversed="false"` **vẫn kích hoạt chiều giảm**, vì giá trị văn bản `"false"` không tắt thuộc tính Boolean. Muốn trở về đánh số tăng dần, **bỏ hẳn thuộc tính `reversed`**.

### `reversed` không đảo vị trí các mục

Một nhầm lẫn phổ biến là cho rằng `reversed` làm phần tử `li` cuối chuyển lên đầu:

~~~html
<ol reversed>
  <li>Hạng ba</li>
  <li>Hạng hai</li>
  <li>Hạng nhất</li>
</ol>
~~~

Nội dung vẫn xuất hiện theo thứ tự DOM: **Hạng ba → Hạng hai → Hạng nhất**. Chỉ các con số đánh dấu là **3 → 2 → 1**. Nếu cần thứ tự đọc ngược, bạn phải tổ chức lại thứ tự nội dung trong HTML hoặc dữ liệu, chứ `reversed` không thực hiện việc đó.

## 5. `value`: gán số cho một mục `<li>` cụ thể

`value` là thuộc tính của **`<li>` khi mục nằm trong danh sách `<ol>`**. Nó gán **giá trị số thứ tự** cho chính mục đó. Các mục tiếp theo sẽ tiếp tục tăng hoặc giảm từ giá trị được chỉ định, tùy chiều của danh sách.

~~~html
<h2>Những mốc của quy trình</h2>
<ol>
  <li>Bước mở đầu.</li>
  <li>Bước tiếp theo.</li>
  <li value="5">Bước 5, chuyển sang giai đoạn mới.</li>
  <li>Bước 6.</li>
</ol>
~~~

Các giá trị là:

~~~text
1. Bước mở đầu.
2. Bước tiếp theo.
5. Bước 5, chuyển sang giai đoạn mới.
6. Bước 6.
~~~

**Điểm cốt lõi:** `value="5"` không chỉ đổi số ở mục thứ ba. Nó còn làm mục thứ tư **tiếp tục từ 5 thành 6**, trừ khi mục thứ tư cũng được gán `value` riêng.

Một ví dụ tương tự trong danh sách ngược:

~~~html
<ol start="8" reversed>
  <li>Vị trí 8</li>
  <li value="5">Vị trí 5</li>
  <li>Vị trí 4</li>
</ol>
~~~

Các giá trị lần lượt là **8, 5, 4**. Tại mục thứ hai, `value="5"` thay mốc tự động (đáng lẽ là 7), và mục thứ ba tiếp tục giảm từ 5 còn 4.

### Khi nào nên dùng `value`?

`value` hữu ích khi **có một khoảng trống đánh số cần giữ nguyên về mặt dữ liệu**:

- Danh sách mục được trích từ tài liệu gốc, cố ý bỏ qua những mục không liên quan.
- Bảng xếp hạng chỉ hiển thị một số vị trí (ví dụ hạng 1, hạng 3), còn các hạng khác không hiển thị.
- Quy trình có những mã bước được quy định sẵn; tác giả không muốn tự renumber vì một số bước đã có số chuẩn.

Ví dụ chỉ trích hai mục từ một danh sách thứ tự:

~~~html
<p>Hai bước cần kiểm tra lại từ tài liệu quy trình:</p>
<ol>
  <li value="2">Xác minh dữ liệu đầu vào.</li>
  <li value="7">Đối chiếu kết quả xuất ra.</li>
</ol>
~~~

Ở đây mỗi `value` mang ý nghĩa **số bước trong quy trình gốc**, không phải số mục liên tiếp trong đoạn trích. Nếu người đọc cần biết các bước 3 đến 6 là gì, nên dẫn đến tài liệu đầy đủ hoặc giải thích vì sao các bước đó không xuất hiện.

### `value` trên `li` khác `value` trên `input`

~~~html
<ol>
  <li value="4">Bước thứ tư.</li>
</ol>

<label for="quantity">Số lượng</label>
<input id="quantity" type="number" name="quantity" value="4">
~~~

`li value="4"` quy định **số thứ tự**. `input value="4"` quy định **giá trị ban đầu** của một điều khiển biểu mẫu. Hai thuộc tính cùng tên nhưng có vai trò và cách xử lý riêng theo **phần tử chứa chúng**.

## 6. Kết hợp `start`, `reversed` và `value`

Ba thuộc tính có thể dùng cùng nhau, nhưng nên tính rõ từng mốc:

~~~html
<ol start="12" reversed>
  <li>Mục A</li>
  <li>Mục B</li>
  <li value="6">Mục C</li>
  <li>Mục D</li>
  <li value="2">Mục E</li>
  <li>Mục F</li>
</ol>
~~~

Bảng phân tích:

| Mục | Dữ kiện ảnh hưởng | Số thứ tự |
| --- | --- | ---: |
| A | `start="12"` là mốc đầu. | 12 |
| B | `reversed` nên giảm từ 12 một đơn vị. | 11 |
| C | `value="6"` ghi đè số tự tính là 10. | 6 |
| D | Giảm từ số đã gán cho C. | 5 |
| E | `value="2"` ghi đè số tự tính là 4. | 2 |
| F | Giảm từ số đã gán cho E. | 1 |

Vì vậy, dãy số là **12, 11, 6, 5, 2, 1**. Việc thiếu các số 10–7, 4–3 chỉ hợp lý nếu nội dung thật sự yêu cầu bỏ qua những vị trí ấy; đừng tạo bước nhảy số để trang trông “đẹp” hơn.

Có thể ghi nhớ cách tính:

1. Xác định hướng: bình thường **tăng 1**, có `reversed` thì **giảm 1**.
2. Xác định số đầu: lấy từ `start` nếu có; nếu không, danh sách thường bắt đầu từ 1, danh sách ngược bắt đầu từ số mục trực tiếp.
3. Duyệt các mục `li` theo **thứ tự tài liệu**.
4. Nếu mục có `value`, dùng số này cho mục đó; nếu không, tiếp tục từ số của mục trước theo hướng đã chọn.

**Ví dụ kiểm tra:** `<ol start="4"><li>A</li><li value="9">B</li><li>C</li></ol>` cho kết quả **4, 9, 10**. Còn `<ol start="4" reversed><li>A</li><li value="9">B</li><li>C</li></ol>` cho **4, 9, 8**.

## 7. Danh sách lồng nhau có bộ đếm riêng

Một `li` có thể chứa **danh sách con**, ví dụ phần B của quy trình gồm ba việc nhỏ:

~~~html
<h2>Chuẩn bị một tài liệu</h2>
<ol>
  <li>
    Viết nội dung.
    <ol>
      <li>Đặt tiêu đề trang.</li>
      <li>Viết các đoạn văn.</li>
    </ol>
  </li>
  <li>
    Kiểm tra trang.
    <ol>
      <li>Kiểm tra liên kết.</li>
      <li>Kiểm tra bàn phím và văn bản thay thế.</li>
    </ol>
  </li>
</ol>
~~~

Danh sách ngoài có số **1, 2**; mỗi danh sách trong mặc định bắt đầu lại ở **1, 2**. Các mục bên trong **không được tính thành mục trực tiếp của danh sách ngoài**.

Khi thật sự cần tiếp tục số của danh sách con, khai báo `start` cho danh sách con tương ứng:

~~~html
<ol>
  <li>
    Giai đoạn một
    <ol start="4">
      <li>Kiểm tra cấu trúc.</li>
      <li>Kiểm tra ngữ nghĩa.</li>
    </ol>
  </li>
</ol>
~~~

Ở đây `ol` ngoài có mục số 1; `ol` trong có các mục 4 và 5. **Không dùng `value` trên mục cha để bắt danh sách con tự kế thừa một mốc số**: mỗi `ol` là một danh sách đánh số riêng.

### Đừng làm hỏng cấu trúc khi lồng danh sách

Ví dụ sai:

~~~html
<!-- Sai cấu trúc: ol con nằm trực tiếp dưới ol cha -->
<ol>
  <li>Giai đoạn một</li>
  <ol>
    <li>Việc A</li>
  </ol>
</ol>
~~~

Ví dụ đúng:

~~~html
<ol>
  <li>
    Giai đoạn một
    <ol>
      <li>Việc A</li>
    </ol>
  </li>
</ol>
~~~

Danh sách lồng phải nằm **bên trong một `li` của danh sách cha**. Trình duyệt có thể cố phục hồi khi nguồn sai nhưng DOM có thể khác kỳ vọng. Viết đúng cấu trúc giúp công nghệ hỗ trợ nhận diện danh sách và các nhóm mục.

## 8. Định dạng dấu số bằng CSS: khác với thứ tự mang ý nghĩa

CSS có thể thay đổi cách **hiển thị** dấu đầu mục:

~~~html
<ol start="4" class="roman-list">
  <li>Phương pháp</li>
  <li>Kết quả</li>
  <li>Đánh giá</li>
</ol>
~~~

~~~css
.roman-list {
  list-style-type: upper-roman;
}
~~~

Danh sách có các giá trị thứ tự **4, 5, 6**, nhưng dấu số có thể được vẽ thành **IV, V, VI** theo kiểu La Mã. Tương tự, `list-style-type: lower-alpha` có thể vẽ bằng chữ thường. **Giá trị số thực của danh sách vẫn do HTML quy định**; CSS chỉ đổi hình thức.

Bạn có thể gặp thuộc tính `type` của `ol` như `<ol type="A">` để chọn kiểu ký hiệu. Khi chủ đề là **mối quan hệ thứ tự**, nên ưu tiên `ol`, `start`, `reversed` và `li value` để diễn đạt cấu trúc; dùng CSS cho lựa chọn hình thức nếu không có yêu cầu thể hiện nào đặc biệt từ nội dung.

### Tránh đánh số bằng chữ được vẽ riêng

Một giải pháp dễ sai:

~~~html
<!-- Chỉ là hai khối văn bản, không có danh sách có thứ tự -->
<div class="fake-item">1. Đăng ký tài khoản</div>
<div class="fake-item">2. Xác nhận email</div>
~~~

Ngay cả khi CSS làm hai khối này trông giống một danh sách, phần tử `div` không mang ý nghĩa là **mục trong danh sách có thứ tự**. Khi thêm mục ở đầu, các số gõ tay dễ bị sai. Nên dùng `ol` và `li`.

Cũng không nên chỉ dùng `::before` với CSS counter để tạo những con số **bắt buộc về mặt nội dung** trong một loạt `div`: khi CSS lỗi hoặc công nghệ hỗ trợ xử lý generated content khác nhau, thông tin có thể bị mất. CSS counter có thể hữu ích cho trình bày, nhưng không thay thế cấu trúc HTML.

### CSS đảo bố cục không tự đảo thứ tự đọc

Trong Flexbox và Grid, thuộc tính CSS như `order` có thể đổi vị trí nhìn thấy của các mục. Nhưng **thứ tự trong DOM và thứ tự di chuyển bằng bàn phím có thể vẫn theo nguồn**. Với quy trình hoặc xếp hạng, hãy giữ thứ tự `li` trong HTML phù hợp với ý nghĩa của nội dung, và tránh tạo thứ tự hiển thị trái ngược gây khó hiểu.

## 9. JavaScript, DOM và đánh số khi dữ liệu thay đổi

Các thuộc tính này tồn tại trong DOM và có thể được đọc, chỉnh sửa:

~~~html
<ol id="steps" start="4">
  <li>Kiểm tra HTML.</li>
  <li>Kiểm tra CSS.</li>
  <li>Kiểm tra JavaScript.</li>
</ol>
~~~

~~~javascript
const steps = document.querySelector("#steps");

if (steps) {
  console.log(steps.start);      // 4
  console.log(steps.reversed);   // false

  steps.start = 8;               // Bắt đầu từ 8
  steps.reversed = true;         // Giảm dần: 8, 7, 6

  const secondItem = steps.querySelectorAll(":scope > li")[1];
  if (secondItem) {
    secondItem.value = 4;        // Kết quả: 8, 4, 3
  }
}
~~~

`HTMLOListElement.start` và `HTMLOListElement.reversed` là các thuộc tính DOM phản ánh `start` và `reversed` của danh sách; `HTMLLIElement.value` điều khiển `value` của một mục. Trong JavaScript, `reversed` là giá trị **Boolean**; trong cú pháp HTML, chỉ sự có mặt của thuộc tính Boolean đã đủ để bật nó.

Nếu chỉ muốn kiểm tra các thuộc tính đã viết trong mã nguồn:

~~~javascript
const list = document.querySelector("#steps");

if (list) {
  console.log(list.getAttribute("start")); // Chuỗi hoặc null
  console.log(list.hasAttribute("reversed")); // true hoặc false
}
~~~

### Khi thêm hoặc xóa mục

Giả sử danh sách ngược không có `start`:

~~~html
<ol id="ranking" reversed>
  <li>Hạng ba</li>
  <li>Hạng hai</li>
  <li>Hạng nhất</li>
</ol>
~~~

Ban đầu có ba mục trực tiếp nên đánh số **3, 2, 1**. Nếu script thêm một `li` mới vào danh sách mà vẫn không khai báo `start`, mốc mặc định có thể được tính lại theo số lượng mục hiện có. Nếu các vị trí trong bảng xếp hạng là dữ liệu **cố định**, hãy chọn mốc `start` hoặc `value` đúng ý nghĩa, thay vì giả định số thứ tự không đổi khi danh sách cập nhật.

**Một nguyên tắc về độ bền:** nếu các bước hoặc kết quả có ý nghĩa quan trọng, hãy để HTML ban đầu do máy chủ cung cấp chứa **danh sách và thứ tự đúng**. JavaScript có thể bổ sung lọc, cập nhật hoặc phân trang, nhưng nếu script lỗi, người dùng vẫn đọc được dữ liệu chính. Không cần JavaScript để `start`, `reversed` hay `value` có hiệu lực.

## 10. Khả năng tiếp cận và trải nghiệm khi tải chậm

Danh sách có thứ tự có thể cung cấp thông tin về **nhóm mục**, **tính có thứ tự** và, tùy công cụ hỗ trợ, **thứ tự/giá trị các mục**. Cách thông báo cụ thể khác nhau giữa trình duyệt và trình đọc màn hình, vì vậy cấu trúc tốt cần đi cùng nội dung tự mô tả.

Ví dụ:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Quy trình nộp bài — phần hai</title>
    <link rel="stylesheet" href="/assets/lesson.css">
    <script src="/assets/lesson.js" defer></script>
  </head>
  <body>
    <main>
      <h1>Quy trình nộp bài — phần hai</h1>
      <p>
        Tiếp tục sau bước 1 đến 3.
        <a href="/quy-trinh/phan-mot">Xem phần một</a>.
      </p>
      <ol start="4">
        <li>Đọc lại nội dung bài.</li>
        <li>Kiểm tra các liên kết và hình ảnh.</li>
        <li>Nộp bài theo hướng dẫn của khóa học.</li>
      </ol>
    </main>
  </body>
</html>
~~~

Trong ví dụ:

- **CSS lỗi:** `ol` và `li` vẫn tạo cấu trúc danh sách; `start="4"` vẫn là mốc của các bước.
- **JavaScript lỗi:** nội dung đã có trong HTML ban đầu, liên kết phần một là liên kết `a href` hoạt động theo cơ chế gốc.
- **Mạng chậm:** trình duyệt có thể phân tích và tạo DOM từ HTML nhận được dần dần; danh sách không cần chờ script để tính các giá trị thứ tự.
- **Trình đọc màn hình:** tiêu đề `h1`, đoạn giới thiệu và danh sách giúp người dùng hiểu đây là phần tiếp theo. Đừng chỉ dựa vào việc công cụ hỗ trợ nhất định sẽ đọc “4, 5, 6” theo cùng một cách.
- **Người dùng bàn phím:** liên kết phần một sử dụng cơ chế điều hướng gốc. Không cần dựng một `div` có handler click thay cho liên kết.

Nếu con số là **mã pháp lý, số điều khoản, mã bước được trích dẫn từ tài liệu bên ngoài hoặc số hạng phải được đọc chính xác**, hãy cân nhắc viết con số ấy **trong nội dung văn bản** hoặc trong ngữ cảnh mô tả đủ rõ, đồng thời kiểm thử tránh đọc lặp với dấu số tự động. Ví dụ tiêu đề “Các điều khoản được trích: 5, 8 và 12” giúp người đọc hiểu ý nghĩa đoạn trích ngay cả khi cách đọc marker không đồng nhất.

### Không xóa dấu đầu mục một cách tùy tiện

Một số tổ hợp trình duyệt và công nghệ hỗ trợ có thể xử lý danh sách không còn dấu đầu mục CSS theo cách khác nhau. Nếu thứ tự có ý nghĩa, nên giữ marker dễ nhận biết hoặc kiểm thử cẩn thận khi dùng `list-style: none` và tự vẽ dấu thay thế. Bảo đảm danh sách vẫn dễ hiểu khi CSS tắt.

## 11. Các lỗi thường gặp

| Lỗi | Vì sao không đúng hoặc khó hiểu | Cách làm tốt hơn |
| --- | --- | --- |
| Dùng `ul` rồi thêm `1.`, `2.` bằng CSS cho các bước bắt buộc theo trình tự. | Không diễn đạt đúng ngữ nghĩa danh sách có thứ tự. | Dùng `ol` và `li`. |
| Dùng `start="4"` trên `li`. | `start` áp dụng cho `ol`. | Viết `<ol start="4">`. |
| Dùng `value="7"` trên `ol`. | `value` dùng để đặt số cho một `li` trong `ol`. | Dùng `start` nếu muốn đổi số đầu; dùng `li value` cho mục cụ thể. |
| Ghi `reversed="false"` để tắt đếm ngược. | Thuộc tính Boolean vẫn được bật khi hiện diện. | Bỏ `reversed` hoàn toàn. |
| Cho rằng `reversed` đảo vị trí các mục trong DOM. | Thuộc tính chỉ ảnh hưởng chiều đánh số. | Đặt `li` đúng thứ tự nội dung muốn người dùng đọc. |
| Gán `value` cho một mục rồi quên các mục sau tiếp tục từ số đó. | Dãy số có thể thay đổi ngoài dự kiến. | Tính lại mọi giá trị hoặc đặt `value` ở các mốc cần cố định. |
| Viết `start="3.5"` hoặc `value="thứ ba"`. | Giá trị đánh số yêu cầu số nguyên hợp lệ. | Dùng chuỗi số nguyên như `"3"`. |
| Đặt `ol` con trực tiếp bên trong `ol` cha. | Sai cấu trúc danh sách lồng nhau. | Đặt `ol` con trong `li` của danh sách cha. |
| Dùng CSS `order` để thay đổi thứ tự nhìn thấy mà không đổi thứ tự DOM. | Thứ tự đọc, focus và đánh số có thể lệch với bố cục. | Giữ thứ tự nguồn phản ánh đúng quy trình. |
| Chỉ tạo danh sách bằng JavaScript, HTML ban đầu trống. | Không có danh sách khi script lỗi. | Cung cấp danh sách cơ bản trong HTML/SSR và chỉ tăng cường bằng script. |

## 12. Bài tập thực hành

### Bài 1 — Tính đúng dãy số

Cho:

~~~html
<ol start="6">
  <li>Mục A</li>
  <li>Mục B</li>
  <li value="10">Mục C</li>
  <li>Mục D</li>
</ol>
~~~

Hãy nêu số thứ tự của bốn mục, giải thích tại sao mục D có số như vậy, và viết lại số thứ tự trong trường hợp đổi `<ol start="6">` thành `<ol start="6" reversed>` mà giữ nguyên `li value="10"`.

### Bài 2 — Đếm ngược không có `start`

Cho:

~~~html
<ol reversed>
  <li>Hạng tư</li>
  <li>Hạng ba</li>
  <li>Hạng nhì</li>
  <li>Hạng nhất</li>
</ol>
~~~

Hãy xác định dãy số xuất hiện. Nếu thêm một mục `li` mới lên đầu danh sách mà không khai báo `start`, mốc số đầu tiên có thể thay đổi thế nào? Nếu muốn dãy số bắt đầu ở **10**, bạn cần bổ sung thuộc tính nào?

### Bài 3 — Chọn kiểu danh sách theo ý nghĩa

Ba trường hợp:

1. Danh sách ba ngôn ngữ mà người học có thể chọn theo sở thích.
2. Năm bước khôi phục mật khẩu bắt buộc thực hiện lần lượt, nhưng trang hiện tại chỉ hiển thị bước 3 đến 5.
3. Bảng xếp hạng thể hiện hạng 3, hạng 2, hạng 1 theo thứ tự đọc từ trên xuống.

Hãy chọn `ul` hay `ol` cho từng trường hợp; nếu chọn `ol`, nêu cách dùng `start` hoặc `reversed` phù hợp và lý do.

### Bài 4 — Sửa đoạn HTML sai

Cho:

~~~html
<ul start="5" reversed="false">
  <li>Kiểm tra thẻ HTML.</li>
  <li value="8">Kiểm tra thuộc tính.</li>
</ul>
~~~

Giả sử hai mục này là **bước 5 và bước 8 của một quy trình**, và cần hiển thị đúng các số 5 và 8. Hãy viết lại HTML hợp lý; giải thích vì sao cần đổi loại danh sách và vì sao không nên dựa vào `reversed="false"`.

### Bài 5 — Tạo trang có phương án dự phòng

Hãy tạo một tài liệu HTML ngắn bằng tiếng Việt giới thiệu “Quy trình xuất bản — phần hai”. Trang có:

- `<!doctype html>`, `<html lang="vi">`, `<head>` và tiêu đề tài liệu.
- Một `h1` và đoạn giới thiệu có liên kết về `/quy-trinh/phan-mot`.
- Một danh sách có thứ tự gồm “Kiểm tra ngữ nghĩa”, “Kiểm tra liên kết”, “Xuất bản”, được đánh số lần lượt **4, 5, 6**.
- Nội dung và liên kết dùng được ngay cả khi JavaScript hoặc CSS không tải.

Viết mã và nêu rõ thuộc tính nào điều khiển số đầu tiên.

### Đáp án tự đối chiếu

**Bài 1:** Với danh sách tăng dần, các mục có số **6, 7, 10, 11**. `li value="10"` thay số tự động tại C, khiến D tiếp tục từ 10 thành 11. Với `reversed`, dãy là **6, 5, 10, 9**: chiều giảm nhưng giá trị của C vẫn ghi đè được mốc.

**Bài 2:** Dãy ban đầu là **4, 3, 2, 1**, vì có bốn mục trực tiếp và `reversed` không kèm `start`. Khi thêm một `li` trực tiếp mới, mốc mặc định có thể thành **5**, cho dãy 5 đến 1 nếu có tổng cộng năm mục. Muốn bắt đầu từ 10, viết `<ol start="10" reversed>`.

**Bài 3:** (1) Dùng `ul` vì thứ tự không ảnh hưởng lựa chọn. (2) Dùng `<ol start="3">` với ba `li` để giữ số 3, 4, 5; có liên kết về phần trước nếu cần. (3) Dùng `<ol reversed>` với ba mục theo thứ tự “Hạng ba”, “Hạng hai”, “Hạng nhất”, tạo 3, 2, 1; có thể viết `start="3"` tường minh nếu muốn nhấn mạnh mốc.

**Bài 4:**

~~~html
<ol start="5">
  <li>Kiểm tra thẻ HTML.</li>
  <li value="8">Kiểm tra thuộc tính.</li>
</ol>
~~~

`ol` diễn đạt trình tự có ý nghĩa. `start="5"` đặt số mục đầu, `li value="8"` đặt số mục thứ hai. Không cần `reversed` vì đây không phải danh sách đánh số giảm; `reversed="false"` vẫn bật chiều giảm nếu được đặt trên `ol`.

**Bài 5:** Một đáp án:

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Quy trình xuất bản — phần hai</title>
  </head>
  <body>
    <main>
      <h1>Quy trình xuất bản — phần hai</h1>
      <p>
        Tiếp tục sau bước 1 đến 3.
        <a href="/quy-trinh/phan-mot">Xem phần một</a>.
      </p>
      <ol start="4">
        <li>Kiểm tra ngữ nghĩa.</li>
        <li>Kiểm tra liên kết.</li>
        <li>Xuất bản.</li>
      </ol>
    </main>
  </body>
</html>
~~~

`start="4"` đặt số đầu tiên, các mục sau tăng thành 5 và 6. Cấu trúc `h1`, `p`, `a`, `ol` và `li` đã có trong HTML, nên trang không cần CSS/JavaScript để cung cấp thông tin và điều hướng cơ bản. Đường dẫn ví dụ phải được máy chủ thật phục vụ nếu muốn liên kết hoạt động trong môi trường sản phẩm.

## Ghi nhớ

- Dùng **`<ol>`** khi thứ tự là một phần **ý nghĩa của nội dung**; dùng **`<ul>`** khi các mục không cần giữ trình tự cụ thể.
- `start` trên `ol` đặt **số bắt đầu**, mặc định là 1 khi danh sách tăng dần thông thường.
- `reversed` trên `ol` là **Boolean**: có mặt thì đánh số giảm dần. Không có `start`, danh sách ngược thường bắt đầu từ **số mục `li` trực tiếp**; `reversed="false"` vẫn là bật.
- `value` trên một `li` trong `ol` đặt số cho **mục đó** và ảnh hưởng đến số của **các mục theo sau**, tăng hoặc giảm theo chiều danh sách.
- **Thứ tự DOM**, **giá trị đánh số** và **kiểu marker CSS** là ba khía cạnh khác nhau. `reversed` không đảo nội dung; CSS không thay thế ngữ nghĩa của danh sách.
- Viết danh sách trong HTML ban đầu, đặt mục con đúng trong `li` và cung cấp bối cảnh khi đánh số không liên tục. Nhờ vậy người dùng vẫn đọc được trình tự dù CSS, JavaScript hoặc tài nguyên ngoài tải lỗi.
