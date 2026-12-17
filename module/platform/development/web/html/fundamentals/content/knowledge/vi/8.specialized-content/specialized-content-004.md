# abbr và giải thích chữ viết tắt trong ngữ cảnh

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Giải thích ý nghĩa của phần tử `<abbr>` và phân biệt **chữ viết tắt** với phần diễn giải đầy đủ của nó.
2. Sử dụng `<abbr title="…">…</abbr>` đúng cú pháp, đúng ngữ cảnh và tránh gán nội dung không phải phần mở rộng vào `title`.
3. Đưa lời giải thích rõ ràng vào **văn bản hiển thị**, để người đọc vẫn hiểu khi không có tooltip, JavaScript hoặc công cụ hỗ trợ đặc biệt.
4. Xử lý chữ viết tắt có nhiều nghĩa, thuật ngữ tiếng nước ngoài, bảng và biểu mẫu sao cho dễ đọc, dễ tiếp cận.
5. Kiểm tra nội dung `<abbr>` và trải nghiệm đọc bằng trình duyệt, DevTools và các tình huống khi tải tài nguyên lỗi.

Bài thuộc chương **Nội dung chuyên biệt** của module **WEB_HTML**. Trong một tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, các phần tử văn bản không chỉ mang hình thức: chúng còn cho biết một chuỗi ký tự có vai trò gì. Phần tử `<abbr>` là cách đánh dấu chữ viết tắt có ngữ nghĩa, nhưng **việc đánh dấu không thay thế trách nhiệm giải thích thuật ngữ cho người đọc**.

## 1. Chữ viết tắt là gì và tại sao cần giải thích?

Chữ viết tắt thường được tạo từ chữ cái đầu, một phần của từ hoặc cụm từ, hoặc một quy ước rút gọn được dùng trong một lĩnh vực.

| Chữ viết tắt | Cách hiểu trong ngữ cảnh học web | Người mới có thể gặp khó khăn gì? |
| --- | --- | --- |
| HTML | HyperText Markup Language – ngôn ngữ đánh dấu siêu văn bản | Không biết đây là một loại ngôn ngữ dùng để cấu trúc nội dung. |
| CSS | Cascading Style Sheets – tập tin/bảng định kiểu theo tầng | Không biết nó đảm nhiệm cách trình bày giao diện. |
| DOM | Document Object Model – mô hình đối tượng tài liệu | Không hiểu đó là cấu trúc nút mà trình duyệt tạo từ tài liệu. |
| API | Application Programming Interface – giao diện lập trình ứng dụng | Nhầm với một ứng dụng cụ thể thay vì cách các thành phần giao tiếp. |
| TP. | Thành phố, trong địa chỉ tiếng Việt | Có thể hiểu được ở địa chỉ nhưng không rõ khi đứng riêng. |

Một người đã học lập trình có thể hiểu ngay chữ “DOM”, trong khi người mới sẽ phải đoán. Tương tự, một chữ viết tắt có thể mang **nhiều nghĩa** tùy bối cảnh. Việc người viết quen với thuật ngữ không có nghĩa mọi người đọc đều quen.

Ví dụ chưa tốt:

~~~html
<p>API trả về HTML, sau đó DOM được cập nhật.</p>
~~~

Với người mới, câu này đưa ra ba thuật ngữ chưa được giải thích. Có thể cải thiện:

~~~html
<p>
  Giao diện lập trình ứng dụng
  (<abbr title="Application Programming Interface">API</abbr>)
  trả dữ liệu về cho trang. Trình duyệt dùng tài liệu
  <abbr title="HyperText Markup Language">HTML</abbr>
  (ngôn ngữ đánh dấu siêu văn bản) để tạo
  <abbr title="Document Object Model">DOM</abbr>
  (mô hình đối tượng tài liệu).
</p>
~~~

Người đọc nhìn thấy các phần diễn giải ngay trong đoạn văn. Các `title` bổ sung tên đầy đủ bằng tiếng Anh cho chữ viết tắt tương ứng, nhưng **không phải điều kiện để hiểu ý chính của đoạn văn**.

## 2. Phần tử `<abbr>` trong HTML

`<abbr>` đại diện cho một **chữ viết tắt hoặc tên viết tắt** (abbreviation/acronym). Đây là phần tử **nội dung trong dòng (phrasing content)**, thường được đặt trong đoạn văn, tiêu đề, ô bảng, nhãn hoặc liên kết khi ngữ cảnh cho phép.

Cú pháp cơ bản:

~~~html
<abbr>HTML</abbr>
~~~

Khi cần cung cấp dạng đầy đủ:

~~~html
<abbr title="HyperText Markup Language">HTML</abbr>
~~~

Giải thích:

- `<abbr>` mở phần tử đánh dấu chữ viết tắt.
- `HTML` là **chữ viết tắt mà người đọc nhìn thấy**.
- `title="HyperText Markup Language"` cung cấp **dạng đầy đủ** của chữ viết tắt đó.
- `</abbr>` đóng phần tử.

Thẻ `<abbr>` **không bắt buộc** phải có thuộc tính `title`. Không nên coi thiếu `title` là một lỗi HTML trong mọi trường hợp. Điều quan trọng là người đọc hiểu từ viết tắt, nhờ ngữ cảnh và phần giải thích phù hợp.

### Quy tắc quan trọng cho thuộc tính `title`

Khi sử dụng `title` trên `<abbr>`, giá trị của nó phải chứa **phần mở rộng đầy đủ của chữ viết tắt**, không phải một lời chú thích tùy ý.

~~~html
<!-- Đúng: title là phần mở rộng -->
<abbr title="Cascading Style Sheets">CSS</abbr>

<!-- Không phù hợp: title chỉ là lời giới thiệu -->
<abbr title="Bấm vào đây để tìm hiểu thêm">CSS</abbr>

<!-- Không phù hợp: title chỉ là nhận xét -->
<abbr title="Công nghệ rất hữu ích">CSS</abbr>
~~~

Nếu cần giải thích ý nghĩa, cách dùng, lịch sử hoặc dẫn tới một trang học thêm, hãy dùng **câu văn hiển thị** hoặc một **liên kết riêng**:

~~~html
<p>
  <abbr title="Cascading Style Sheets">CSS</abbr>
  là ngôn ngữ định kiểu để trình bày trang web.
  <a href="/hoc-css">Đọc bài giới thiệu CSS</a>.
</p>
~~~

Ở đây, tên đầy đủ nằm trong `title`; ý nghĩa, tác dụng và hành động đọc thêm nằm trong nội dung hoặc liên kết có thể thao tác.

### Trình duyệt hiển thị `<abbr>` như thế nào?

Một số trình duyệt áp dụng kiểu mặc định, ví dụ gạch dưới nét chấm cho `<abbr>` có `title`, và có thể hiển thị tooltip khi di chuột. Tuy nhiên:

- Không có một kiểu trang trí giống nhau được bảo đảm ở mọi trình duyệt.
- Tooltip gốc của `title` thường khó hoặc không thể dùng ổn định trên thiết bị cảm ứng và bằng bàn phím.
- Trình đọc màn hình có thể thông báo khác nhau tùy trình duyệt, phần mềm đọc và cài đặt.
- `<abbr>` tự nó **không phải điều khiển tương tác** và thường không nhận tiêu điểm Tab.

Vì vậy, **không đặt thông tin thiết yếu chỉ trong `title`**. Người học và người dùng cuối phải hiểu tài liệu ngay từ văn bản hiển thị.

## 3. Quy trình giải thích chữ viết tắt trong ngữ cảnh

### Bước 1: Xác định đối tượng đọc

Một bài nhập môn HTML dành cho người mới cần giải thích các thuật ngữ như DOM, API hoặc W3C trước khi sử dụng dày đặc. Tài liệu chuyên môn dành cho nhóm đã quen lĩnh vực có thể không cần mở rộng mọi từ rất phổ biến.

Hãy đặt câu hỏi:

1. Người đọc dự kiến có biết chữ này chưa?
2. Chữ viết tắt có nhiều nghĩa có thể gây hiểu nhầm không?
3. Tài liệu có được đọc rời một phần, qua tìm kiếm hoặc bằng mục lục không?
4. Phần mở rộng có quá dài, hoặc viết bằng ngôn ngữ khác với nội dung chính không?

### Bước 2: Nêu dạng đầy đủ ở lần xuất hiện quan trọng

Một mẫu dễ đọc:

~~~html
<p>
  Mô hình đối tượng tài liệu
  (<abbr title="Document Object Model">DOM</abbr>)
  là cấu trúc dạng cây mà trình duyệt tạo ra khi phân tích HTML.
</p>
~~~

Người đọc nhìn thấy **Mô hình đối tượng tài liệu (DOM)** ngay trên trang. Sau đoạn giới thiệu, bài có thể dùng “DOM” ngắn gọn trong các đoạn tiếp theo.

Với thuật ngữ có tên chính thức bằng tiếng Anh, có thể trình bày cả tên dịch và tên gốc:

~~~html
<p>
  <span lang="en">Document Object Model</span>
  (mô hình đối tượng tài liệu, viết tắt là
  <abbr title="Document Object Model">DOM</abbr>)
  biểu diễn tài liệu thành các nút có quan hệ cha và con.
</p>
~~~

`lang="en"` trên đoạn văn bản **hiển thị bằng tiếng Anh** giúp khai báo ngôn ngữ cho công nghệ xử lý tiếng nói và đọc màn hình. Trang tiếng Việt nên có `<html lang="vi">`; chỉ dùng `lang` khác cho đoạn thực sự viết bằng ngôn ngữ khác. Phần ngôn ngữ của tooltip `title` có thể không được diễn giải nhất quán bằng công nghệ hỗ trợ, nên cách giải thích bằng **văn bản hiển thị** càng quan trọng.

### Bước 3: Dùng cách gọi nhất quán

Nếu đã giới thiệu “mô hình đối tượng tài liệu (DOM)”, các đoạn sau có thể dùng “DOM” nhất quán:

~~~html
<p>DOM chứa các nút biểu diễn phần tử và văn bản.</p>
<p>JavaScript có thể đọc và thay đổi DOM.</p>
~~~

Không bắt buộc đánh dấu mỗi “DOM” bằng `<abbr>`. Cân nhắc mức độ hữu ích khi văn bản xuất hiện riêng lẻ, chẳng hạn trong bảng, hộp thông tin, phần FAQ hoặc một trang được đọc độc lập. Đánh dấu lại trong một vùng độc lập **có thể** giúp người dùng, nhưng tránh tạo mã rườm rà mà không thêm thông tin.

### Bước 4: Đặt giải thích ngay nơi người đọc cần

Ví dụ kém rõ:

~~~html
<p>CMS và CDN giúp xuất bản website.</p>
<!-- Giải thích nằm rất xa ở cuối tài liệu -->
~~~

Ví dụ dễ hiểu hơn:

~~~html
<p>
  Hệ quản trị nội dung
  (<abbr title="Content Management System">CMS</abbr>)
  giúp biên tập bài viết. Mạng phân phối nội dung
  (<abbr title="Content Delivery Network">CDN</abbr>)
  giúp phân phối tài nguyên từ những vị trí phù hợp với người truy cập.
</p>
~~~

Nếu nhiều thuật ngữ xuất hiện, có thể bổ sung **bảng thuật ngữ** hoặc liên kết đến phần giải thích, nhưng những thông tin cốt lõi vẫn nên nằm gần lần xuất hiện đầu tiên.

## 4. Chữ viết tắt có nhiều nghĩa: tránh giải thích sai

Một chuỗi ký tự có thể đại diện cho những khái niệm khác nhau. Ví dụ “ML” có thể được dùng để chỉ **Machine Learning** (học máy) trong tài liệu về trí tuệ nhân tạo, hoặc **Markup Language** (ngôn ngữ đánh dấu) trong một ngữ cảnh khác.

~~~html
<section aria-labelledby="ai-topic">
  <h2 id="ai-topic">Ứng dụng học máy</h2>
  <p>
    <abbr title="Machine Learning">ML</abbr>
    (học máy) giúp xây dựng mô hình từ dữ liệu.
  </p>
</section>

<section aria-labelledby="markup-topic">
  <h2 id="markup-topic">Ngôn ngữ đánh dấu</h2>
  <p>
    Trong tài liệu này, cụm
    <abbr title="Markup Language">ML</abbr>
    được dùng trong tên của một họ ngôn ngữ đánh dấu.
  </p>
</section>
~~~

Hai thẻ `<abbr>` có cùng nội dung nhìn thấy nhưng `title` khác nhau vì **ngữ cảnh khác nhau**. Tuy nhiên, để tránh người đọc phải đoán, ví dụ đã viết rõ “học máy” hoặc “ngôn ngữ đánh dấu” trong câu.

Nếu có hai nghĩa trong **cùng một tài liệu**, hãy cân nhắc:

- Viết đầy đủ thuật ngữ ở những lần dễ gây nhầm lẫn.
- Dùng tên gọi dài hơn hoặc cách gọi tiếng Việt để phân biệt.
- Đặt các định nghĩa tại từng phần liên quan.
- Không gắn một nghĩa mặc định cho mọi trường hợp chỉ vì hai từ có cùng chữ cái.

Ví dụ thuật ngữ trong các lĩnh vực khác cũng có thể dùng chung chữ cái. Khi không chắc dạng mở rộng, **kiểm tra từ nguồn chuyên môn hoặc người chịu trách nhiệm nội dung trước khi đánh dấu**; không tự suy đoán.

## 5. Khi nào dùng `<abbr>`, khi nào không?

| Tình huống | Hướng xử lý |
| --- | --- |
| Một từ viết tắt mang ý nghĩa đã biết, xuất hiện trong tài liệu | Có thể dùng `<abbr>`; giải thích đầy đủ ở vị trí thích hợp. |
| Viết tắt chưa được giới thiệu cho người mới | Nên đưa dạng đầy đủ **trong văn bản hiển thị** ở lần xuất hiện đầu tiên. |
| Viết tắt quen thuộc với tất cả người đọc mục tiêu | Không nhất thiết mở rộng và đánh dấu trong mọi lần sử dụng. |
| Một từ ngắn **không phải chữ viết tắt** | Không đánh dấu `<abbr>` chỉ vì từ ngắn. |
| Số, phiên bản hoặc mã định danh sản phẩm | Không tự động coi là chữ viết tắt; cân nhắc mô tả bằng văn bản khi cần. |
| Ký hiệu đơn vị chuẩn như `km`, `cm` | Thường viết theo quy ước đơn vị, có thể giải thích trong ngữ cảnh; không bắt buộc gắn `<abbr>`. |
| Tên thuật ngữ mới cần định nghĩa | Có thể dùng `<dfn>` cho lần định nghĩa; `<abbr>` chỉ đánh dấu dạng viết tắt. |
| Cần tạo phần điều khiển mở giải thích | Dùng liên kết, nút hoặc cơ chế phù hợp; `<abbr>` không phải nút. |

### `<abbr>` khác `<dfn>`

`<abbr>` nói rằng **chuỗi ký tự là chữ viết tắt**. `<dfn>` đánh dấu **thuật ngữ đang được định nghĩa** trong ngữ cảnh gần đó. Hai ý nghĩa khác nhau:

~~~html
<p>
  <dfn>DOM</dfn> là cấu trúc dạng cây đại diện cho một tài liệu.
</p>
~~~

Đoạn trên đánh dấu từ “DOM” như thuật ngữ được định nghĩa nhưng chưa thể hiện rõ đây là một chữ viết tắt. Nếu vừa cần đánh dấu phần định nghĩa vừa cần đưa dạng đầy đủ, có thể kết hợp hai phần tử:

~~~html
<p>
  <dfn>
    <abbr title="Document Object Model">DOM</abbr>
  </dfn>
  (mô hình đối tượng tài liệu) là cấu trúc nút biểu diễn tài liệu HTML.
</p>
~~~

Không cần dùng `<dfn>` trong mọi bài chỉ vì có phần giải thích; hãy dùng nó khi thực sự trình bày **một định nghĩa**. Trong nhiều trường hợp, một câu giải thích thông thường với `<abbr>` là đủ.

### Tránh thẻ `<acronym>` cũ

Trên một số trang HTML lâu năm, bạn có thể thấy:

~~~html
<!-- Không dùng trong HTML hiện đại -->
<acronym title="HyperText Markup Language">HTML</acronym>
~~~

`<acronym>` đã lỗi thời và không còn là phần tử phù hợp trong HTML hiện đại. Dùng `<abbr>` cho chữ viết tắt, kể cả loại được tạo từ các chữ cái đầu và đọc thành một từ.

## 6. Đặt `<abbr>` trong đoạn văn, tiêu đề, bảng và biểu mẫu

### 6.1. Trong đoạn văn thường

~~~html
<p>
  Ngôn ngữ đánh dấu siêu văn bản
  (<abbr title="HyperText Markup Language">HTML</abbr>)
  mô tả cấu trúc nội dung; các quy tắc
  <abbr title="Cascading Style Sheets">CSS</abbr>
  (bảng định kiểu theo tầng) quyết định cách trình bày.
</p>
~~~

`<abbr>` nằm trong `<p>` vì nó là nội dung trong dòng. Phần giải thích bằng tiếng Việt cũng nằm ngay trong đoạn văn, không phụ thuộc vào cách trình duyệt hiển thị `title`.

### 6.2. Trong tiêu đề nội dung

~~~html
<section>
  <h2>
    Tìm hiểu <abbr title="Document Object Model">DOM</abbr>
  </h2>
  <p>
    Mô hình đối tượng tài liệu (DOM) là cấu trúc cây
    mà trình duyệt tạo ra từ tài liệu HTML.
  </p>
</section>
~~~

Tiêu đề ngắn “Tìm hiểu DOM” giúp người đã quen thuật ngữ quét nhanh; **đoạn đầu ngay sau tiêu đề** giúp người mới hiểu. Nếu độc giả dự kiến hoàn toàn chưa biết chữ viết tắt, một tiêu đề như “Tìm hiểu mô hình đối tượng tài liệu (DOM)” có thể rõ ràng hơn.

Không nên tạo một tiêu đề quá dài chỉ để liệt kê mọi dạng viết tắt; hãy cân đối khả năng quét nhanh với thông tin cần thiết.

### 6.3. Trong bảng thuật ngữ

Một bảng có thể hữu ích khi tài liệu chứa nhiều thuật ngữ:

~~~html
<table>
  <caption>Thuật ngữ thường gặp khi học web</caption>
  <thead>
    <tr>
      <th scope="col">Viết tắt</th>
      <th scope="col">Dạng đầy đủ</th>
      <th scope="col">Ý nghĩa</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">
        <abbr title="HyperText Markup Language">HTML</abbr>
      </th>
      <td>HyperText Markup Language</td>
      <td>Ngôn ngữ đánh dấu siêu văn bản.</td>
    </tr>
    <tr>
      <th scope="row">
        <abbr title="Document Object Model">DOM</abbr>
      </th>
      <td>Document Object Model</td>
      <td>Mô hình cây biểu diễn tài liệu.</td>
    </tr>
  </tbody>
</table>
~~~

Trong bảng, `<caption>` mô tả bảng, `<th>` cùng `scope` xác định tiêu đề hàng/cột. Dạng đầy đủ đã có trong một cột **đọc được trực tiếp**, không yêu cầu người xem phải rê chuột lên từ viết tắt để biết nghĩa. Cột dạng đầy đủ và thuộc tính `title` có thông tin trùng nhau nhưng phục vụ các cách đọc khác nhau; nếu dữ liệu quá nhiều, bạn có thể bỏ `title` mà vẫn giữ phần mở rộng hiển thị.

### 6.4. Trong biểu mẫu

Ví dụ nhãn khó hiểu:

~~~html
<label for="mst">MST</label>
<input id="mst" name="mst" type="text">
~~~

Người dùng mới có thể không biết **MST** nghĩa là gì. Thay bằng:

~~~html
<label for="mst">
  Mã số thuế
  (<abbr title="Mã số thuế">MST</abbr>)
</label>
<input id="mst" name="mst" type="text"
       autocomplete="off">
~~~

Từ **Mã số thuế** hiển thị ngay trong nhãn và gắn với `<input>` qua `for="mst"` và `id="mst"`. `<abbr>` chỉ giúp đánh dấu chữ viết tắt nếu bạn còn muốn giữ cách gọi “MST”. Nếu không cần ký hiệu rút gọn, nhãn **“Mã số thuế”** trực tiếp cũng là lựa chọn tốt.

Không đặt nội dung giải thích quan trọng chỉ trong `placeholder`: placeholder có thể biến mất khi nhập và không thay cho nhãn điều khiển.

### 6.5. Trong liên kết

~~~html
<p>
  <a href="/kien-thuc/dom">
    Đọc thêm về <abbr title="Document Object Model">DOM</abbr>
  </a>
</p>
~~~

Liên kết có tên hiển thị “Đọc thêm về DOM”. Câu chữ này mô tả đích rõ hơn một liên kết chỉ ghi “Xem”. Khi người đọc chưa biết DOM, cần giải thích trong đoạn văn gần đó hoặc trong nội dung đích; `title` của `<abbr>` không bảo đảm mọi người đều đọc được dạng đầy đủ.

## 7. Khả năng tiếp cận và giới hạn của tooltip

### Vì sao chỉ có `title` là chưa đủ?

Ví dụ:

~~~html
<p>
  <abbr title="Application Programming Interface">API</abbr>
  kết nối các thành phần.
</p>
~~~

Người dùng chuột có thể thấy tooltip, nhưng người dùng cảm ứng hoặc bàn phím không chắc nhận được thông tin đó. Công nghệ đọc màn hình có thể đọc “API”, đọc dạng đầy đủ, hoặc cung cấp thông tin theo một cách khác tùy phần mềm và cài đặt. **Không nên giả định một hành vi duy nhất**.

Phiên bản tự giải thích tốt hơn:

~~~html
<p>
  Giao diện lập trình ứng dụng
  (<abbr title="Application Programming Interface">API</abbr>)
  là cách các thành phần phần mềm trao đổi yêu cầu và dữ liệu.
</p>
~~~

Giờ đây, một người đọc văn bản thông thường, một người đọc qua công nghệ hỗ trợ hoặc một người in tài liệu vẫn nhận được nội dung giải thích trong dòng chữ.

### Có nên thêm `tabindex="0"` để bật tooltip?

Không nên biến mọi `<abbr>` thành điểm dừng Tab chỉ để mong `title` xuất hiện:

~~~html
<!-- Tránh cách làm này chỉ để mở tooltip -->
<abbr tabindex="0" title="Document Object Model">DOM</abbr>
~~~

`tabindex="0"` làm phần tử tham gia thứ tự điều hướng bàn phím, nhưng không bảo đảm tooltip được hiển thị hoặc đọc trong mọi trình duyệt. Nhiều điểm dừng không cần thiết có thể khiến việc điều hướng mệt mỏi. Cách phù hợp hơn là **đặt định nghĩa trực tiếp trong văn bản**.

### Có nên gán `aria-label`?

Thông thường **không cần** `aria-label` chỉ để đọc dạng đầy đủ của một chữ viết tắt. Tên được cung cấp qua ARIA có thể được công nghệ hỗ trợ xử lý khác nhau, đôi khi làm mất hoặc thay đổi cách đọc nguyên văn chữ viết tắt. Với nội dung thông thường, ưu tiên:

1. Chữ viết tắt được đánh dấu bằng `<abbr>` khi hữu ích.
2. Dạng đầy đủ và cách giải thích **hiển thị trong câu**.
3. Ngôn ngữ tài liệu và những đoạn ngoại ngữ được khai báo phù hợp.

Nếu giao diện có nhu cầu tương tác đặc biệt như bật giải thích khi nhấp, hãy xây một **nút hoặc liên kết riêng** có tên, phản hồi và hỗ trợ bàn phím rõ ràng; đừng biến `<abbr>` thành điều khiển không cần thiết.

## 8. Ngữ cảnh tiếng Việt, tiếng Anh và các bản dịch

Một website dạy HTML thường vừa có chữ viết tắt tiếng Anh vừa có phần giải thích tiếng Việt. Ví dụ:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thuật ngữ web cơ bản</title>
  <meta name="description"
        content="Giải thích HTML, CSS và DOM bằng ngôn ngữ dễ hiểu.">
</head>
<body>
  <main>
    <h1>Thuật ngữ web cơ bản</h1>
    <p>
      <span lang="en">Cascading Style Sheets</span>,
      viết tắt là
      <abbr title="Cascading Style Sheets">CSS</abbr>,
      là công nghệ dùng để mô tả cách trình bày tài liệu HTML.
    </p>
  </main>
</body>
</html>
~~~

Ở đây:

- `lang="vi"` cho biết tài liệu có ngôn ngữ chính là tiếng Việt.
- `lang="en"` đánh dấu chính phần **tên đầy đủ hiển thị bằng tiếng Anh**.
- `<abbr>` đánh dấu CSS là tên viết tắt; `title` cung cấp dạng mở rộng.
- Toàn bộ nội dung chính vẫn hiểu được bằng văn bản có sẵn trong HTML.

Nếu tạo bản tiếng Anh của cùng một bài, hãy dịch câu giải thích và khai báo ngôn ngữ phù hợp. Không tự động gán `lang="en"` cho mọi chữ viết tắt của tiếng Anh khi nó được dùng như một thuật ngữ quen thuộc trong câu tiếng Việt; cách phát âm và giải thích cần xét ngữ cảnh thực tế.

### Khi dịch phần mở rộng của chữ viết tắt

Ví dụ “HTML” được tạo từ từ tiếng Anh **HyperText Markup Language**. Phần dịch tiếng Việt **“ngôn ngữ đánh dấu siêu văn bản”** giúp hiểu khái niệm nhưng không phải chuỗi từ tạo ra các chữ cái H-T-M-L trong tiếng Anh.

Cách rõ ràng:

~~~html
<p>
  <abbr title="HyperText Markup Language">HTML</abbr>
  là tên viết tắt tiếng Anh của “HyperText Markup Language”,
  nghĩa là “ngôn ngữ đánh dấu siêu văn bản”.
</p>
~~~

Với các từ viết tắt hình thành trong tiếng Việt, chẳng hạn **MST = mã số thuế**, dùng phần mở rộng tiếng Việt tương ứng trong `title`.

## 9. CSS có thể hỗ trợ nhận biết, nhưng không thay thế ngữ nghĩa

Một số giao diện muốn làm nổi bật từ có phần mở rộng:

~~~css
abbr[title] {
  text-decoration-line: underline;
  text-decoration-style: dotted;
  text-underline-offset: 0.15em;
}
~~~

Bạn có thể áp dụng CSS này để gợi ý rằng một chữ viết tắt có thông tin mở rộng. Nhưng hãy nhớ:

- Kiểu gạch dưới có thể bị nhầm với liên kết nếu thiết kế không phân biệt đủ rõ.
- Khi CSS không tải, `<abbr>` và câu giải thích trong HTML vẫn phải có ý nghĩa.
- Gạch dưới không bảo đảm tooltip có thể truy cập.
- CSS không tự tạo nội dung giải thích cho người đọc chỉ vì có selector `abbr[title]`.

Trong một thiết kế tối giản, chỉ dùng `<abbr>` và câu giải thích nhìn thấy cũng hoàn toàn phù hợp.

## 10. Kiểm tra thực tế trong trình duyệt

### Bước 1: Viết và mở trang

Tạo tệp `index.html` bằng ví dụ đầy đủ ở phần 8. Lưu UTF-8 rồi mở trực tiếp trong Chrome, Edge hoặc Firefox. Quan sát:

1. Người xem có hiểu CSS là gì **khi không rê chuột** hay không?
2. Di chuột lên chữ “CSS” có tooltip không? Ghi nhận đây chỉ là một khả năng, không phải yêu cầu để trang dùng được.
3. Thu nhỏ cửa sổ hoặc thử trên thiết bị cảm ứng: lời giải thích trong đoạn văn có còn đọc được không?

### Bước 2: Quan sát DOM

Mở DevTools → **Elements / Inspector**. Tìm phần tử `<abbr>` và kiểm tra nội dung chữ cùng thuộc tính `title`. Ví dụ, với:

~~~html
<abbr title="Document Object Model">DOM</abbr>
~~~

thì trong DOM phần tử sẽ có tên thẻ `ABBR`, nội dung chữ `DOM` và thuộc tính `title` chứa dạng đầy đủ. **DOM chỉ phản ánh phần tử hiện tại**; nếu JavaScript sửa nội dung hoặc thuộc tính, giá trị có thể khác HTML gốc.

### Bước 3: Kiểm tra bằng Console

Chạy đoạn mã chỉ đọc sau trong Console của trang **bạn sở hữu hoặc được phép kiểm tra**:

~~~js
const abbreviations = [...document.querySelectorAll("abbr")].map(
  (element) => ({
    shortForm: element.textContent.trim(),
    expansion: element.getAttribute("title") ?? "(không có title)",
    language: element.lang || "(kế thừa từ phần tử cha)"
  })
);

console.table(abbreviations);
~~~

Kết quả giúp rà soát:

- Chữ viết tắt nào đã được đánh dấu.
- Những phần tử nào có `title` và giá trị có đúng là dạng mở rộng không.
- Phần tử có khai báo ngôn ngữ riêng hay đang kế thừa ngôn ngữ.

**Đây không phải trình kiểm tra khả năng tiếp cận hoàn chỉnh.** Nó không tự biết nghĩa của chữ viết tắt, không đọc được trải nghiệm của tất cả trình đọc màn hình và không xác định liệu văn bản hiển thị đã giải thích đủ hay chưa.

Đoạn kiểm tra gợi ý thêm các mục cần xem xét:

~~~js
const review = [...document.querySelectorAll("abbr")].filter(
  (element) => {
    const text = element.textContent.trim();
    const title = element.getAttribute("title");
    return !text || (title !== null && !title.trim());
  }
);

console.log("Số mục cần rà soát:", review.length);
~~~

`review.length === 0` **không đồng nghĩa toàn bộ chữ viết tắt đã đúng**. Ví dụ `title="Bấm vào đây"` không rỗng nhưng vẫn sai ý nghĩa; kiểm tra nội dung bằng con người là bắt buộc.

### Bước 4: So sánh khi CSS hoặc JavaScript không hoạt động

Ngắt tải stylesheet hoặc tắt JavaScript trong môi trường thử nghiệm khi phù hợp. Nếu phần giải thích nằm trong đoạn văn HTML, người dùng vẫn đọc được dù kiểu trình bày, tooltip tùy biến hoặc mã hỗ trợ chưa tải xong. Đây là lợi ích của cách viết HTML mang đầy đủ **nội dung cốt lõi** ngay từ đầu.

### Bước 5: Thử đọc bằng công nghệ hỗ trợ nếu có thể

Với trình đọc màn hình sẵn có, đọc một đoạn có `<abbr>` và một đoạn có **dạng đầy đủ hiển thị**. Ghi lại sự khác nhau, nhưng không khái quát một kết quả cho tất cả trình duyệt, phần mềm hay cấu hình. Mục tiêu kiểm tra là bảo đảm **phần giải thích trong văn bản có thể nhận được**, kể cả khi công cụ không đọc phần `title`.

## 11. Các lỗi thường gặp

| Hiện tượng | Vì sao chưa tốt? | Hướng sửa |
| --- | --- | --- |
| Chỉ viết `<abbr title="Application Programming Interface">API</abbr>`, không có câu giải thích trong bài nhập môn | Người dùng không xem được tooltip có thể không hiểu. | Viết “giao diện lập trình ứng dụng (API)” trong văn bản. |
| `title="Nhấn để xem thêm"` | `title` không phải dạng đầy đủ của chữ viết tắt. | Dùng phần mở rộng trong `title`; dùng liên kết riêng để đọc thêm. |
| Dùng `<acronym>` | Thẻ lỗi thời trong HTML hiện đại. | Thay bằng `<abbr>`. |
| Thêm `tabindex="0"` cho mọi `<abbr>` | Tạo nhiều điểm dừng bàn phím không cần thiết, tooltip vẫn không bảo đảm. | Để giải thích trực tiếp trong nội dung, chỉ thêm tương tác khi có nhu cầu thật. |
| Một từ viết tắt có hai nghĩa, nhưng đều gắn cùng một `title` | Làm sai ý nghĩa ở một số chỗ. | Xác định nghĩa theo từng ngữ cảnh. |
| Chỉ viết “HTML/CSS/DOM/API” ngay đầu bài | Người mới phải tự giải mã nhiều thuật ngữ. | Giới thiệu từng từ, rồi dùng dạng ngắn sau. |
| Dùng `<abbr>` thay cho mọi từ viết hoa hoặc mã định danh | Làm mờ mục đích ngữ nghĩa. | Chỉ dùng khi chuỗi thực sự là chữ viết tắt cần đánh dấu. |
| Đặt định nghĩa trong ảnh hoặc tooltip JavaScript duy nhất | Khi ảnh hay script lỗi, phần giải thích biến mất. | Viết chữ giải thích thật trong HTML. |
| Viết tên đầy đủ sai hoặc không khớp chữ viết tắt | Người đọc nhận thông tin sai. | Xác minh thuật ngữ trước khi xuất bản; sửa nguồn dữ liệu. |

## 12. Bài tập thực hành

### Bài 1: Viết lại đoạn giới thiệu HTML

Đầu vào:

~~~html
<p>HTML tạo nội dung, CSS định kiểu và DOM cho phép thao tác trang.</p>
~~~

**Yêu cầu:** Viết lại cho người mới học bằng cách:

1. Nêu tên đầy đủ hoặc cách giải thích tiếng Việt của HTML, CSS và DOM trong văn bản hiển thị.
2. Đánh dấu ba chữ viết tắt bằng `<abbr>`.
3. Nếu dùng `title`, chỉ đặt vào đó dạng mở rộng của từ viết tắt.
4. Bảo đảm nội dung vẫn hiểu được khi không dùng chuột.

### Bài 2: Sửa thuộc tính `title` sai ý nghĩa

~~~html
<p>
  <abbr title="Công cụ quan trọng để lập trình">API</abbr>
  hỗ trợ trao đổi dữ liệu.
</p>
~~~

**Yêu cầu:** Sửa `title` thành dạng mở rộng chính xác và bổ sung một câu giải thích API là gì.

### Bài 3: Chữ viết tắt trong biểu mẫu

~~~html
<form action="/dang-ky" method="post">
  <label for="mst">MST</label>
  <input id="mst" name="mst" type="text">
  <button type="submit">Gửi</button>
</form>
~~~

**Yêu cầu:** Thay nhãn bằng cách viết dễ hiểu cho người lần đầu gặp “MST”. Giữ nhãn liên kết với trường nhập, không dựa vào placeholder làm lời giải thích.

### Bài 4: Kiểm tra bảng thuật ngữ

Tạo một bảng hai cột **Viết tắt** và **Giải thích**, gồm HTML, CSS và DOM. Bảng cần:

- Có `<caption>`.
- Dùng `<th scope="col">` cho tiêu đề cột và `<th scope="row">` cho tên viết tắt của từng hàng nếu phù hợp.
- Có phần diễn giải **hiển thị** cho từng từ; không chỉ đặt trong `title`.

### Bài 5: Kiểm tra hành vi

Mở trang mẫu bằng trình duyệt; xem `<abbr>` trong Elements, thử di chuột, thử không dùng chuột và thử khi CSS không tải. Ghi lại:

1. Thông tin nào luôn đọc được?
2. Thông tin nào chỉ có thể xuất hiện trong tooltip?
3. Bạn sẽ sửa gì để nội dung tự giải thích tốt hơn?

### Tự đối chiếu

**Bài 1 – một cách viết phù hợp:**

~~~html
<p>
  Ngôn ngữ đánh dấu siêu văn bản
  (<abbr title="HyperText Markup Language">HTML</abbr>)
  xác định cấu trúc nội dung. Bảng định kiểu theo tầng
  (<abbr title="Cascading Style Sheets">CSS</abbr>)
  xác định cách trình bày. Mô hình đối tượng tài liệu
  (<abbr title="Document Object Model">DOM</abbr>)
  là cấu trúc cây biểu diễn các phần của tài liệu.
</p>
~~~

**Bài 2:**

~~~html
<p>
  Giao diện lập trình ứng dụng
  (<abbr title="Application Programming Interface">API</abbr>)
  là một tập hợp quy tắc hoặc giao diện để các thành phần phần mềm
  trao đổi yêu cầu và dữ liệu.
</p>
~~~

**Bài 3:**

~~~html
<form action="/dang-ky" method="post">
  <label for="mst">
    Mã số thuế (<abbr title="Mã số thuế">MST</abbr>)
  </label>
  <input id="mst" name="mst" type="text">
  <button type="submit">Gửi</button>
</form>
~~~

**Bài 4 – mẫu bảng tham khảo:**

~~~html
<table>
  <caption>Thuật ngữ cơ bản</caption>
  <thead>
    <tr>
      <th scope="col">Viết tắt</th>
      <th scope="col">Giải thích</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row"><abbr title="HyperText Markup Language">HTML</abbr></th>
      <td>Ngôn ngữ đánh dấu siêu văn bản.</td>
    </tr>
    <tr>
      <th scope="row"><abbr title="Cascading Style Sheets">CSS</abbr></th>
      <td>Bảng định kiểu theo tầng.</td>
    </tr>
    <tr>
      <th scope="row"><abbr title="Document Object Model">DOM</abbr></th>
      <td>Mô hình đối tượng tài liệu.</td>
    </tr>
  </tbody>
</table>
~~~

**Bài 5:** Phần giải thích viết **trực tiếp trong nội dung HTML** thường có thể được đọc ngay cả khi tooltip hoặc stylesheet không hoạt động. Tooltip có thể hiển thị khi dùng chuột ở một số trình duyệt nhưng không phải nguồn thông tin duy nhất đáng tin cậy cho mọi người dùng. Cần tự kiểm tra theo thiết bị và trình duyệt đang sử dụng.

## 13. Danh sách kiểm tra trước khi xuất bản

- [ ] Chữ viết tắt được đánh dấu bằng `<abbr>` khi điều đó giúp làm rõ ý nghĩa.
- [ ] Mọi `title` trên `<abbr>`, nếu có, đều chứa dạng mở rộng chính xác của chữ viết tắt, không phải lời chú thích tùy ý.
- [ ] Người đọc mới có thể hiểu thuật ngữ quan trọng qua **văn bản hiển thị** mà không phải mở tooltip.
- [ ] Cách giải thích phù hợp với chủ đề, đối tượng và ngữ cảnh xuất hiện.
- [ ] Những chữ viết tắt có nhiều nghĩa được xác định lại ở các phần dễ gây nhầm lẫn.
- [ ] Nội dung tiếng Anh, tiếng Việt được trình bày và khai báo ngôn ngữ phù hợp khi cần.
- [ ] Các nhãn biểu mẫu, tiêu đề, ô bảng và liên kết vẫn có tên rõ nghĩa khi không đọc `title`.
- [ ] Không dùng `<acronym>` lỗi thời hoặc biến `<abbr>` thành điểm dừng bàn phím không cần thiết.
- [ ] Bài vẫn có thể hiểu khi CSS, JavaScript hoặc tooltip không hoạt động.
- [ ] Đã kiểm tra HTML nguồn, DOM và trải nghiệm đọc thực tế, không chỉ dựa vào một đoạn Console.

**Ghi nhớ:** `<abbr>` cho biết một chuỗi là chữ viết tắt; `title` có thể cung cấp tên đầy đủ nhưng không bảo đảm xuất hiện trước mọi người dùng. Hãy ưu tiên **giải thích trong ngữ cảnh bằng văn bản hiển thị**, rồi dùng ngữ nghĩa HTML để bổ sung cấu trúc. Đó là cách viết tài liệu dễ học, dễ tiếp cận và bền vững khi điều kiện tải trang không hoàn hảo.
