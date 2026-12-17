# `br`, `wbr`, `hr` và mục đích ngắt dòng, chuyển chủ đề

> **Chương:** Tiêu đề và văn bản  
> **Trọng tâm:** Phân biệt **xuống dòng bắt buộc**, **điểm cho phép xuống dòng khi cần** và **chuyển chủ đề** để tài liệu HTML truyền đạt đúng ý nghĩa, dễ đọc, dễ tiếp cận và có thể thích ứng với kích thước màn hình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chức năng của ba phần tử HTML `<br>`, `<wbr>` và `<hr>`.
2. Chọn `<br>` khi ngắt dòng là một phần có ý nghĩa của nội dung; tránh dùng nhiều `<br>` để dàn trang.
3. Dùng `<wbr>` để đánh dấu một vị trí **có thể** ngắt dòng trong một chuỗi dài, đặc biệt trên màn hình hẹp.
4. Dùng `<hr>` để đánh dấu **chuyển chủ đề** trong một đoạn mạch nội dung, thay vì chỉ thêm một đường kẻ trang trí.
5. So sánh các phần tử trên với `<p>`, `<section>` và các thuộc tính CSS như `margin`, `white-space`, `overflow-wrap`.
6. Đọc và sửa mã HTML có lỗi về ngắt dòng, cấu trúc văn bản và khả năng tiếp cận.
7. Kiểm tra nội dung trên màn hình rộng, màn hình hẹp và trong trường hợp CSS tải chậm hoặc lỗi.

## 1. Một “chỗ ngắt” có thể mang ba ý nghĩa khác nhau

Giả sử trang học HTML có một bài thơ ngắn, một mã tài liệu rất dài và hai nhóm thông báo không cùng chủ đề. Cả ba đều có thể trông như “cần ngắt” trên màn hình, nhưng **mục đích của chúng khác nhau**:

| Nhu cầu của nội dung | Phần tử phù hợp | Điều trình duyệt cần hiểu |
| --- | --- | --- |
| Kết thúc dòng thơ hoặc dòng trong địa chỉ, trong khi vẫn cùng một khối nội dung | `<br>` | **Phải** xuống dòng tại đây. |
| Một chuỗi dài có thể vượt khỏi vùng hiển thị; cho phép ngắt ở vị trí được chọn | `<wbr>` | **Có thể** xuống dòng tại đây nếu cần. |
| Luồng nội dung chuyển sang một chủ đề, cảnh hoặc phần thảo luận khác | `<hr>` | Có **ranh giới chủ đề**, không đơn thuần là xuống dòng. |
| Kết thúc một đoạn văn để bắt đầu đoạn văn mới | `</p>` và `<p>` | Đây là **hai đoạn văn** riêng. |
| Chia nội dung thành những nhóm có tiêu đề | `<section>`, `<h2>` | Có **cấu trúc theo chủ đề**, không chỉ khoảng trống. |
| Chỉ muốn có khoảng cách hoặc viền trang trí | CSS | Thay đổi **cách trình bày** mà không tạo ngữ nghĩa mới. |

Điều cần quyết định trước tiên không phải “tôi muốn nhìn thấy đường kẻ hay xuống dòng”, mà là **sự phân tách đó có ý nghĩa gì đối với người đọc**.

Trong module `WEB_HTML`, việc chọn đúng phần tử là một phần của xây dựng tài liệu có ngữ nghĩa, dễ tiếp cận. Cấu trúc HTML chuẩn cũng giúp nội dung còn hiểu được nếu kiểu trình bày CSS chưa tải.

## 2. `<br>`: ngắt dòng bắt buộc bên trong nội dung

`<br>` (*line break*) biểu thị một điểm **xuống dòng bắt buộc** trong nội dung. Nó phù hợp khi vị trí xuống dòng là một phần của cách đọc hoặc ý nghĩa của chính nội dung, chẳng hạn các dòng thơ, lời bài hát hoặc một địa chỉ cần giữ trên các dòng cụ thể.

### 2.1. Ví dụ với thơ

~~~html
<figure>
  <blockquote>
    <p>
      Dòng đầu của một bài thơ<br>
      Dòng thứ hai tiếp nối<br>
      Dòng cuối khép lại ý thơ
    </p>
  </blockquote>
  <figcaption>Ví dụ minh họa ngắt dòng trong thơ.</figcaption>
</figure>
~~~

Ba dòng vẫn thuộc một khổ thơ; việc tách chúng thành ba đoạn `<p>` riêng có thể làm thay đổi cách nhóm nội dung. `<br>` ở đây giữ đúng ranh giới dòng do tác giả xác định.

Nếu một bài thơ có nhiều **khổ**, bạn có thể dùng nhiều đoạn `<p>` — mỗi đoạn chứa các dòng ngắt bằng `<br>` — để thể hiện rõ quan hệ giữa **khổ** và **dòng**:

~~~html
<article>
  <h2>Một bài thơ minh họa</h2>
  <p>
    Dòng thứ nhất của khổ đầu<br>
    Dòng thứ hai của khổ đầu
  </p>
  <p>
    Dòng thứ nhất của khổ tiếp<br>
    Dòng thứ hai của khổ tiếp
  </p>
</article>
~~~

Phần tử `<p>` tạo hai khối đoạn văn; `<br>` chỉ ngắt dòng **bên trong** mỗi khối. Đây là hai mức cấu trúc khác nhau.

### 2.2. Ví dụ với địa chỉ liên hệ

~~~html
<footer>
  <address>
    Bộ phận hỗ trợ học viên<br>
    Tòa nhà A, tầng 2<br>
    Thành phố Hồ Chí Minh, Việt Nam<br>
    <a href="mailto:hotro@example.org">hotro@example.org</a>
  </address>
</footer>
~~~

Ở ví dụ này, `<address>` cung cấp ngữ nghĩa **thông tin liên hệ** của nội dung bao quanh; các `<br>` thể hiện vị trí ngắt dòng mong muốn trong khối liên hệ. Không dùng `<address>` cho mọi địa chỉ vật lý bất kỳ: phần tử này dành cho **thông tin liên hệ** của bài viết hoặc tài liệu.

Một email trong nội dung như trên vẫn nên là liên kết thực `<a href="mailto:...">`, để người dùng có thể kích hoạt bằng bàn phím; `<br>` không thay thế chức năng liên kết.

### 2.3. Cú pháp và vị trí sử dụng

`<br>` là **void element** của HTML. Nó không có nội dung con và không có thẻ đóng:

~~~html
<!-- Cách viết HTML thông dụng -->
<p>Dòng một<br>Dòng hai</p>

<!-- Dấu gạch chéo cuối cũng có thể xuất hiện trong HTML -->
<p>Dòng một<br />Dòng hai</p>
~~~

Trong tài liệu được phân tích theo cú pháp HTML, `<br>` là cách viết ngắn gọn; `<br />` cũng được trình phân tích chấp nhận, nhưng dấu `/` không mang ý nghĩa tạo một thẻ đóng riêng. Trong XHTML/XML, quy tắc đóng phần tử được xử lý theo cú pháp XML.

Để tránh gây khó hiểu, không viết `</br>` như một cặp thẻ đóng thông thường; luôn coi `<br>` là phần tử không có nội dung con.

### 2.4. Không dùng `<br>` để tạo khoảng cách giữa các đoạn

Ví dụ dễ gặp:

~~~html
<!-- Không phù hợp: dùng nhiều br để giả lập khoảng cách -->
<h1>Học HTML</h1>
<br>
<br>
<p>HTML giúp mô tả cấu trúc tài liệu.</p>
<br>
<br>
<p>CSS kiểm soát cách trình bày.</p>
~~~

Các dấu `<br>` ở đây không truyền đạt dòng thơ, địa chỉ hay ngắt dòng có nghĩa; chúng chỉ tạo khoảng trống. Cách dùng này khiến cấu trúc khó hiểu và dễ mất kiểm soát khi cỡ chữ, thiết bị hoặc CSS thay đổi.

Cách viết phù hợp hơn:

~~~html
<h1>Học HTML</h1>
<p>HTML giúp mô tả cấu trúc tài liệu.</p>
<p>CSS kiểm soát cách trình bày.</p>
~~~

~~~css
h1 {
  margin-block-end: 1rem;
}

p {
  margin-block: 0 0 1.25rem;
}
~~~

`<p>` diễn tả hai đoạn văn; CSS tạo khoảng cách trình bày. Khi CSS không tải, tài liệu vẫn có cấu trúc đoạn hợp lý.

Không dùng `<br>` để thay thế `<li>` trong danh sách, `<tr>` trong bảng hoặc `<label>` và `<input>` trong biểu mẫu. Mỗi nhóm nội dung có phần tử đúng chức năng.

## 3. `<wbr>`: một cơ hội xuống dòng, không bắt buộc xuống dòng

`<wbr>` là viết tắt của *word break opportunity*: đánh dấu vị trí trong chuỗi văn bản nơi trình duyệt **được phép** ngắt dòng nếu cần để phù hợp với chiều rộng vùng hiển thị.

Khác biệt chính:

- `<br>`: ở vị trí này **phải ngắt dòng**, dù còn rất nhiều chỗ trống.
- `<wbr>`: ở vị trí này **có thể ngắt dòng**, nếu thuật toán bố trí dòng cần đến nó.

### 3.1. Ví dụ với chuỗi kỹ thuật dài

Giả sử một bài HTML giới thiệu định danh dài:

~~~html
<p>
  Mã định danh:
  <code>HTML_NGU_NGHIA<wbr>_VA_KHA_NANG_TIEP_CAN<wbr>_CHUONG_07</code>
</p>
~~~

Khi màn hình đủ rộng, chuỗi có thể nằm trên một dòng. Khi màn hình hẹp, trình duyệt có thêm hai vị trí cho phép xuống dòng trong chính chuỗi mã đó.

`<wbr>` **không thêm dấu gạch nối**, ký tự khoảng trắng hay dấu ngắt dòng bắt buộc vào văn bản. Nó cũng không thay đổi giá trị định danh được hiển thị thành ba định danh riêng.

### 3.2. Ví dụ với URL dài được hiển thị thành văn bản liên kết

~~~html
<p>
  Đọc tài liệu:
  <a href="https://example.org/learning/html/fundamentals/semantic-elements">
    https://example.org/<wbr>learning/<wbr>html/<wbr>fundamentals/<wbr>semantic-elements
  </a>
</p>
~~~

Những `<wbr>` trong **văn bản hiển thị** tạo cơ hội xuống dòng. Địa chỉ ở `href` vẫn là một chuỗi URL liên tục để trình duyệt điều hướng đến đúng tài nguyên. Bạn có thể dùng một tên liên kết ngắn và có ý nghĩa như “Đọc tài liệu về HTML ngữ nghĩa” nếu không bắt buộc phải hiển thị nguyên URL.

**Lưu ý:** Thông thường nên ưu tiên tên liên kết mô tả đích đến; người dùng trình đọc màn hình không cần nghe một URL dài nếu tên liên kết ngắn đã truyền đạt đủ mục đích.

### 3.3. `<wbr>` không dùng để thay dấu phân cách có ý nghĩa

Nếu nội dung là **danh sách các mục**, hãy dùng `<ul>` hoặc `<ol>` thay vì chèn `<wbr>` giữa các mục.

~~~html
<!-- Ba mục độc lập: dùng danh sách, không phải wbr. -->
<ul>
  <li>Cấu trúc HTML</li>
  <li>Ngữ nghĩa phần tử</li>
  <li>Khả năng tiếp cận</li>
</ul>
~~~

Nếu nội dung là nhiều câu hoặc nhiều đoạn văn, dùng `<p>` thích hợp. `<wbr>` chỉ đưa ra **điểm ngắt tùy chọn bên trong một chuỗi văn bản**, không tạo cấu trúc danh sách hay đoạn văn.

### 3.4. Khi nào nên dùng CSS thay vì `<wbr>`?

Nếu cần xử lý **nhiều chuỗi động không biết trước nội dung**, bạn có thể kiểm soát việc xuống dòng bằng CSS:

~~~html
<p class="chuoi-dai">
  HTML_NGU_NGHIA_VA_KHA_NANG_TIEP_CAN_CHUONG_07
</p>
~~~

~~~css
.chuoi-dai {
  overflow-wrap: anywhere;
}
~~~

`overflow-wrap: anywhere` cho phép trình duyệt thêm các cơ hội ngắt khi một chuỗi dài có nguy cơ tràn vùng chứa. Đây là giải pháp bao quát cho các chuỗi dài khó dự đoán, trong khi `<wbr>` cho phép tác giả **chỉ định điểm ngắt cụ thể** trong nội dung.

Hai kỹ thuật có thể bổ sung cho nhau, nhưng không cần dùng cả hai cho mọi đoạn chữ. Hãy thử bố cục trên màn hình nhỏ trước khi thêm các điểm ngắt thủ công.

### 3.5. `<wbr>` so với `&shy;` (*soft hyphen*)

`&shy;` biểu thị *soft hyphen*: vị trí được phép ngắt từ và có thể làm xuất hiện **dấu gạch nối** tại điểm ngắt tùy cách hiển thị. `<wbr>` tạo cơ hội ngắt nhưng **không chủ ý hiển thị dấu nối**.

~~~html
<!-- Có thể ngắt mà không thêm dấu nối -->
<p>Super<wbr>Long<wbr>Identifier</p>

<!-- Có thể hiển thị gạch nối ở điểm ngắt -->
<p>inter&shy;national&shy;ization</p>
~~~

`&shy;` phù hợp với ngắt từ theo quy tắc chính tả/hyphenation; `<wbr>` phù hợp với chuỗi kỹ thuật, URL, mã định danh hoặc vị trí bạn muốn cho phép ngắt mà không thêm dấu gạch nối.

Không nên rải `<wbr>` hoặc `&shy;` tùy tiện vào từng từ tiếng Việt: việc ngắt từ không hợp lý có thể làm nội dung khó đọc hoặc sao chép, và từng ngôn ngữ có quy tắc trình bày riêng.

### 3.6. Cú pháp

`<wbr>` là **void element** trong HTML:

~~~html
<span>ChuoiRatDai<wbr>CoTheNgatDong</span>
~~~

Không dùng `</wbr>` như thẻ đóng. Vị trí của `<wbr>` cần nằm nơi ngắt dòng tùy chọn có ý nghĩa trong dòng văn bản.

## 4. `<hr>`: ranh giới chuyển chủ đề, không chỉ là một đường kẻ

`<hr>` thể hiện một **thematic break**: sự chuyển chủ đề giữa các đoạn hoặc nhóm nội dung trong cùng một mạch nội dung. Trong các trình duyệt phổ biến, phần tử này mặc định thường trông như một đường kẻ ngang; tuy nhiên, **đường kẻ chỉ là cách trình bày mặc định**, không phải toàn bộ ý nghĩa của `<hr>`.

Ví dụ, một trang kể về quá trình học HTML có hai đoạn độc lập theo chủ đề:

~~~html
<article>
  <h1>Nhật ký học HTML</h1>

  <p>
    Buổi sáng, lớp ôn lại cách dùng tiêu đề, đoạn văn
    và danh sách có ngữ nghĩa.
  </p>

  <hr>

  <p>
    Buổi chiều, cả lớp chuyển sang tìm hiểu cách
    trình duyệt tải tài nguyên và tạo DOM.
  </p>
</article>
~~~

`<hr>` ở đây đánh dấu chuyển từ một phần mạch kể sang phần khác. Việc **có chuyển chủ đề thật** giúp biện minh cho phần tử, thay vì chỉ “muốn thêm vạch ngăn cho đẹp”.

### 4.1. `<hr>` là phần tử ngữ nghĩa

Trong HTML hiện đại, `<hr>` được hiểu là **dấu ngắt theo chủ đề ở cấp đoạn văn**; nó không tự tạo tiêu đề hoặc vùng điều hướng mới. Công nghệ hỗ trợ có thể công bố phần tử này như một **separator** (dấu phân tách), tùy trình duyệt và phần mềm hỗ trợ.

Vì vậy, lạm dụng `<hr>` để vẽ nhiều đường trang trí có thể làm luồng đọc có thêm những dấu phân tách không mang ý nghĩa nội dung.

### 4.2. Phân biệt `<hr>` với `<section>` và tiêu đề

`<section>` dùng khi một nhóm nội dung có **chủ đề riêng**, thường có tiêu đề. `<hr>` đánh dấu điểm chuyển tiếp giữa các chủ đề trong một mạch nội dung, nhưng **không thay thế tiêu đề**.

~~~html
<main>
  <h1>Hướng dẫn học HTML</h1>

  <section aria-labelledby="phan-ly-thuyet">
    <h2 id="phan-ly-thuyet">Lý thuyết</h2>
    <p>Tìm hiểu các phần tử văn bản cơ bản.</p>
  </section>

  <section aria-labelledby="phan-thuc-hanh">
    <h2 id="phan-thuc-hanh">Thực hành</h2>
    <p>Tạo một trang HTML có nội dung dễ đọc.</p>
  </section>
</main>
~~~

Ở ví dụ này, **các tiêu đề cấp hai và `<section>` đã nêu rõ** hai nhóm nội dung. Không cần tự động đặt `<hr>` giữa chúng. Chỉ thêm `<hr>` nếu thật sự có một sự chuyển mạch chủ đề mà nội dung muốn biểu đạt.

### 4.3. Khi chỉ muốn một đường viền để trang trí

Nếu bạn chỉ cần gạch dưới tiêu đề hoặc vẽ đường ngăn giữa các thẻ giao diện, dùng CSS:

~~~html
<h2 class="tieu-de-co-vien">Tài liệu tham khảo</h2>
~~~

~~~css
.tieu-de-co-vien {
  border-block-end: 1px solid currentColor;
  padding-block-end: 0.5rem;
}
~~~

Đường viền này không ngụ ý một dấu ngắt chủ đề độc lập trong HTML. Nó chỉ là kiểu trình bày gắn với tiêu đề.

### 4.4. Cú pháp và cách tạo kiểu

`<hr>` là void element của HTML; không có nội dung con:

~~~html
<p>Phần đầu của câu chuyện.</p>
<hr>
<p>Phần tiếp theo của câu chuyện.</p>
~~~

Có thể dùng CSS để điều chỉnh kiểu dáng mà vẫn giữ ý nghĩa:

~~~css
hr {
  border: 0;
  border-block-start: 1px solid #777;
  margin-block: 1.5rem;
}
~~~

Khi CSS không tải, `<hr>` vẫn giữ ngữ nghĩa đánh dấu chuyển chủ đề; trình duyệt có thể dùng kiểu mặc định của nó.

**Không** đặt `<hr>` trong `<p>` chỉ để chia đôi đoạn văn. `<hr>` không hợp lệ như nội dung bên trong một đoạn `<p>` theo mô hình nội dung HTML; bộ phân tích có thể tự kết thúc đoạn trước đó và tạo DOM khác với cách bạn hình dung.

## 5. Bảng so sánh đầy đủ: `<br>`, `<wbr>` và `<hr>`

| Tiêu chí | `<br>` | `<wbr>` | `<hr>` |
| --- | --- | --- | --- |
| Ngữ nghĩa chính | Ngắt dòng bắt buộc | Cơ hội ngắt dòng | Chuyển chủ đề |
| Có buộc xuống dòng không? | Có | Không, chỉ khi cần | Tạo dấu phân tách chủ đề; hình thức phụ thuộc trình bày |
| Khi màn hình rộng | Vẫn xuống dòng | Có thể không ngắt | Vẫn đánh dấu chuyển chủ đề |
| Có thêm dấu gạch nối không? | Không | Không | Không liên quan |
| Vị trí điển hình | Giữa các dòng thơ/địa chỉ trong một khối | Bên trong chuỗi dài khó xuống dòng | Giữa các đoạn hoặc chặng kể khác chủ đề |
| Thuộc tính nội dung con | Không có | Không có | Không có |
| Là void element? | Có | Có | Có |
| Thay thế CSS khoảng cách/viền? | Không | Không | Không |
| Nếu CSS lỗi | Vẫn giữ chỗ ngắt dòng | Vẫn cho phép cơ hội ngắt khi bố trí dòng | Vẫn giữ ngữ nghĩa chuyển chủ đề |

**Mẹo ghi nhớ:** `br` = *break line now*; `wbr` = *word break opportunity*; `hr` = *thematic break*. Đây là lời nhắc ý nghĩa để chọn phần tử, không phải quy tắc đặt tên HTML chính thức.

## 6. Khả năng tiếp cận và nội dung dễ đọc

Việc “trông ổn trên màn hình của người viết” chưa đủ để kết luận cấu trúc HTML đúng. Các phần tử ngắt và phân tách ảnh hưởng đến người dùng đọc màn hình, phóng to trang, dùng thiết bị di động hoặc tắt CSS.

### 6.1. `<br>` không thay cho cấu trúc thông tin

~~~html
<!-- Sai ý định: bốn mục đáng lẽ là một danh sách -->
<p>
  HTML<br>
  CSS<br>
  JavaScript<br>
  Công cụ kiểm thử
</p>
~~~

~~~html
<!-- Tốt hơn: trình bày các mục như danh sách -->
<ul>
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
  <li>Công cụ kiểm thử</li>
</ul>
~~~

Với danh sách thật, công nghệ hỗ trợ có thể cung cấp thông tin về số lượng phần tử và cho phép người dùng điều hướng theo từng mục. Một đoạn văn có nhiều `<br>` không cung cấp cấu trúc danh sách đó.

Tương tự, đối với nhãn và ô nhập:

~~~html
<!-- Đúng: nhãn liên kết với điều khiển -->
<label for="email">Email nhận tài liệu</label>
<input id="email" name="email" type="email">
~~~

Dùng CSS để bố trí nhãn nằm trên hoặc bên cạnh ô nhập. Không dùng liên tiếp nhiều `<br>` để giả lập bố cục biểu mẫu; ngữ nghĩa của `<label>` mới giúp người dùng hiểu và thao tác.

### 6.2. Lạm dụng `<br>` có thể làm nội dung khó hiểu

Trình đọc màn hình có thể xử lý ngắt dòng khác nhau theo phần mềm, chế độ và ngữ cảnh. Nhiều ngắt dòng liên tiếp không phải công cụ đáng tin cậy để tạo “khoảng nghỉ” trong nội dung nghe. Nếu cần phân đoạn ý, hãy sử dụng `<p>` hoặc heading phù hợp.

### 6.3. `<wbr>` giúp chuỗi dài không làm hỏng bố cục

Trên màn hình nhỏ hoặc khi người dùng phóng to, một mã dài có thể làm thanh cuộn ngang xuất hiện ngoài ý muốn. `<wbr>` tạo điểm ngắt hợp lý để giảm tình huống đó mà **không buộc ngắt khi còn đủ chỗ**.

Với chuỗi sinh tự động, CSS `overflow-wrap: anywhere` có thể cần thiết. Hãy kiểm tra kết quả sau khi tăng mức phóng to và khi chiều rộng vùng nội dung giảm; tránh tùy tiện làm vỡ những chuỗi mà người đọc cần sao chép chính xác.

### 6.4. `<hr>` không được dùng làm “tiêu đề giả”

Khi chuyển sang phần nội dung mới có nhãn riêng, tiêu đề `<h2>` giúp người dùng nhận biết nội dung của phần đó. Nếu chỉ có `<hr>` rồi một dòng chữ được CSS làm đậm, trình đọc màn hình không tự nhận ra dòng ấy là heading.

~~~html
<h1>Tài liệu học HTML</h1>
<h2>Kiến thức cơ bản</h2>
<p>Tìm hiểu cấu trúc tài liệu và các phần tử.</p>
<h2>Thực hành</h2>
<p>Viết mã HTML và tự kiểm tra.</p>
~~~

Ở đây, hai mục được phân cấp bởi heading; không cần thêm `<hr>` nếu không có lý do chuyển mạch nội dung độc lập.

## 7. Ví dụ ứng dụng trên một trang bài học

Ví dụ dưới đây phối hợp ba phần tử đúng mục đích nhưng **không bắt buộc dùng cả ba trong mọi trang**. Tình huống: một trang giới thiệu cách trình bày văn bản, có khổ thơ minh họa, mã bài học dài và một đoạn ghi chép chuyển từ nội dung học sang câu chuyện sau giờ học.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Ngắt dòng và chuyển chủ đề trong HTML</title>
    <style>
      body {
        max-width: 44rem;
        margin-inline: auto;
        padding: 1rem;
        line-height: 1.6;
      }

      .ma-bai {
        overflow-wrap: anywhere;
      }

      hr {
        margin-block: 1.75rem;
      }
    </style>
  </head>
  <body>
    <main>
      <h1>Ngắt dòng và chuyển chủ đề</h1>
      <p>
        HTML có phần tử cho ngắt dòng bắt buộc, cơ hội ngắt dòng
        và chuyển mạch chủ đề.
      </p>

      <section aria-labelledby="tho">
        <h2 id="tho">Ví dụ dòng thơ</h2>
        <p>
          Buổi sáng mở trang học<br>
          Từng dòng mang một ý<br>
          Viết HTML có nghĩa
        </p>
      </section>

      <section aria-labelledby="ma">
        <h2 id="ma">Ví dụ mã tài liệu</h2>
        <p>
          Mã:
          <code class="ma-bai">
            HTML_CAU_TRUC<wbr>_NGON_NGU<wbr>_DANH_DAU<wbr>_B07
          </code>
        </p>
      </section>

      <article>
        <h2>Nhật ký học tập</h2>
        <p>
          Trong lớp, chúng tôi tìm hiểu cách chọn phần tử phù hợp
          với ý nghĩa của nội dung.
        </p>
        <hr>
        <p>
          Sau giờ học, cả nhóm chuyển sang thảo luận
          kế hoạch thực hành tuần tới.
        </p>
      </article>
    </main>
  </body>
</html>
~~~

Giải thích:

- `<h1>` và `<h2>` tạo dàn ý nội dung; không dùng `<br>` để giả lập heading.
- `<br>` giữ ngắt dòng bắt buộc của khổ thơ.
- `<wbr>` chỉ định các vị trí có thể xuống dòng bên trong mã bài dài.
- `<hr>` biểu thị chỗ chuyển mạch trong nhật ký, giữa nội dung trong lớp và phần trao đổi sau giờ học.
- CSS chỉ kiểm soát chiều rộng, khoảng cách và khả năng ngắt khi cần; nếu CSS không tải, ý nghĩa của các phần tử HTML vẫn còn.
- Không có JavaScript; người dùng đọc được toàn bộ nội dung ngay từ HTML.

### Kiểm tra trong trình duyệt

1. Mở tệp HTML và quan sát ba dòng thơ: vị trí xuống dòng không đổi khi thay đổi chiều rộng màn hình.
2. Thu nhỏ cửa sổ hoặc tăng độ phóng to: mã bài dài được phép ngắt ở vị trí `<wbr>`; các chỗ đó có thể không được sử dụng khi màn hình rộng.
3. Tạm bỏ CSS: tiêu đề, đoạn văn, chỗ ngắt dòng và dấu chuyển chủ đề vẫn được trình duyệt hiểu.
4. Kiểm tra thứ bậc heading và thử đọc nội dung bằng công nghệ hỗ trợ nếu có.
5. Sao chép mã định danh hoặc URL từ giao diện và đối chiếu chuỗi thực tế; các vị trí ngắt không nên làm thay đổi ý nghĩa của dữ liệu.

## 8. Các lỗi thường gặp và cách sửa

### Lỗi 1: Dùng `<br>` để ép từng đoạn xuống dòng

~~~html
<!-- Không phù hợp: hai đoạn ý nhưng chỉ có một đoạn HTML -->
<p>
  HTML tạo cấu trúc cho nội dung.
  <br><br>
  CSS giúp trình bày nội dung đẹp hơn.
</p>
~~~

Sửa:

~~~html
<p>HTML tạo cấu trúc cho nội dung.</p>
<p>CSS giúp trình bày nội dung đẹp hơn.</p>
~~~

### Lỗi 2: Dùng `<br>` để ngắt chuỗi dài trên mọi màn hình

~~~html
<!-- Ngắt bắt buộc ngay cả trên màn hình rất rộng -->
<code>HTML_NGU_NGHIA<br>_VA_TIEP_CAN</code>
~~~

Nếu đây là **một định danh liên tục**, sửa:

~~~html
<code>HTML_NGU_NGHIA<wbr>_VA_TIEP_CAN</code>
~~~

Với một định danh kỹ thuật có yêu cầu sao chép chính xác, hãy kiểm tra cách hiển thị và sao chép trên các trình duyệt mục tiêu. Không thay một chuỗi liên tục thành hai định danh chỉ để làm đẹp.

### Lỗi 3: Dùng `<hr>` như viền của mọi thẻ giao diện

~~~html
<article>
  <h2>Bài học 1</h2>
  <p>Giới thiệu HTML.</p>
</article>
<hr>
<article>
  <h2>Bài học 2</h2>
  <p>Giới thiệu CSS.</p>
</article>
~~~

Nếu mục đích chỉ là **viền trang trí** giữa hai thẻ bài học trong danh sách, dùng CSS cho các phần tử:

~~~html
<section class="danh-sach-bai" aria-label="Các bài học">
  <article>
    <h2>Bài học 1</h2>
    <p>Giới thiệu HTML.</p>
  </article>
  <article>
    <h2>Bài học 2</h2>
    <p>Giới thiệu CSS.</p>
  </article>
</section>
~~~

~~~css
.danh-sach-bai article + article {
  border-block-start: 1px solid #999;
  padding-block-start: 1rem;
  margin-block-start: 1rem;
}
~~~

Nếu hai đoạn văn **thật sự cần dấu chuyển mạch chủ đề trong nội dung**, `<hr>` vẫn đúng. Quyết định phụ thuộc ý nghĩa chứ không chỉ hình thức.

### Lỗi 4: Dùng `<hr>` bên trong đoạn `<p>`

~~~html
<!-- Sai cấu trúc: hr không nằm trong p. -->
<p>Nội dung buổi sáng<hr>Nội dung buổi chiều</p>
~~~

Sửa:

~~~html
<p>Nội dung buổi sáng.</p>
<hr>
<p>Nội dung buổi chiều.</p>
~~~

Trình phân tích HTML có thể tự sửa cấu trúc không hợp lệ; đừng dựa vào khả năng sửa lỗi để tạo DOM đúng ý định.

## 9. Bài tập thực hành

### Bài A — Chọn phần tử phù hợp

Với mỗi tình huống, hãy chọn **một** trong `<br>`, `<wbr>`, `<hr>`, `<p>`, `<section>` hoặc CSS, và giải thích lý do:

1. Bốn dòng trong một khổ thơ phải giữ đúng vị trí xuống dòng.
2. Mã nhận dạng dài có thể làm vỡ bố cục trên điện thoại, nhưng không muốn buộc xuống dòng khi màn hình rộng.
3. Một trang bài học có đoạn giải thích HTML và một đoạn giải thích CSS.
4. Sau một đoạn nhật ký buổi sáng, câu chuyện chuyển đến buổi chiều.
5. Muốn đường viền dưới tiêu đề “Tài liệu tham khảo” nhưng không có chuyển chủ đề.
6. Muốn tạo khoảng cách 24 px giữa hai khối văn bản trên giao diện.
7. Muốn phân hai nhóm “Mục tiêu” và “Thực hành”, mỗi nhóm có tiêu đề riêng.

### Bài B — Sửa mã

Mã ban đầu:

~~~html
<main>
  <div class="tieu-de">Bài học về HTML</div>
  <br><br>
  <p>HTML xác định cấu trúc.<br><br>CSS kiểm soát giao diện.</p>

  <p>Mã bài: HTML_NGU_NGHIA_VA_KHA_NANG_TIEP_CAN_CHUONG_07</p>
  <hr>
  <hr>
  <p>Bạn có thể ôn bài sau giờ học.</p>
</main>
~~~

Hãy:

- Thay tiêu đề giả bằng một heading có ngữ nghĩa.
- Phân tách hai ý độc lập thành hai đoạn văn.
- Bổ sung một hoặc nhiều cơ hội xuống dòng vào mã dài nhưng không bắt buộc xuống dòng.
- Giữ nhiều nhất một `<hr>` **nếu** nội dung thật sự chuyển chủ đề; nếu chỉ để trang trí, dùng CSS.
- Giải thích điều gì xảy ra khi trang không tải được CSS.

### Bài C — Dự đoán hiển thị

Cho hai đoạn:

~~~html
<p>A<br>B</p>
<p>A<wbr>B</p>
~~~

Trên màn hình rất rộng và một màn hình hẹp, hai đoạn có nhất thiết xuống dòng giống nhau không? Vì sao? Nếu muốn hiển thị “A-B” với dấu gạch nối khi xuống dòng theo đúng vị trí, `<wbr>` có tự thêm dấu `-` không?

### Gợi ý tự đối chiếu

<details>
<summary>Mở đáp án sau khi bạn đã tự làm</summary>

**Bài A:**

1. `<br>` vì đây là ngắt dòng bắt buộc của khổ thơ.
2. `<wbr>` vì đây là cơ hội ngắt dòng tùy theo độ rộng.
3. Hai phần tử `<p>` vì đây là hai đoạn văn độc lập.
4. `<hr>` nếu chuyển mạch theo chủ đề của câu chuyện thật sự cần được biểu thị.
5. CSS `border-block-end` vì đó chỉ là đường trang trí.
6. CSS `margin`/`padding`, không dùng lặp `<br>`.
7. Các `<section>` có heading phù hợp vì đây là hai nhóm nội dung có chủ đề.

**Bài B — Một cách sửa hợp lệ:**

~~~html
<main>
  <h1>Bài học về HTML</h1>
  <p>HTML xác định cấu trúc.</p>
  <p>CSS kiểm soát giao diện.</p>

  <p>
    Mã bài:
    <code>HTML_NGU_NGHIA<wbr>_VA_KHA_NANG_TIEP_CAN<wbr>_CHUONG_07</code>
  </p>

  <hr>

  <p>Bạn có thể ôn bài sau giờ học.</p>
</main>
~~~

Trong bản sửa này, `<hr>` chỉ phù hợp nếu câu “Bạn có thể ôn bài sau giờ học” thực sự bắt đầu một phần mạch nội dung mới; nếu chỉ là đoạn tiếp theo cùng chủ đề, nên bỏ `<hr>`. Khi CSS không tải, `<h1>` và `<p>` vẫn giữ ngữ nghĩa; `<wbr>` vẫn đánh dấu cơ hội xuống dòng, còn `<hr>` vẫn thể hiện chuyển chủ đề.

**Bài C:** `<br>` luôn buộc xuống dòng giữa A và B. `<wbr>` chỉ cung cấp một vị trí có thể ngắt; trên vùng rộng, A và B có thể ở cùng một dòng. `<wbr>` không tự thêm dấu gạch nối; `&shy;` là công cụ khác có thể hiển thị dấu nối khi ngắt từ.

</details>

## 10. Câu hỏi tự kiểm tra

1. Cùng là một “chỗ ngắt”, khác biệt ngữ nghĩa quan trọng nhất giữa `<br>`, `<wbr>` và `<hr>` là gì?
2. Nếu đã có hai đoạn `<p>`, có cần thêm `<br><br>` để tạo khoảng cách không? Vì sao?
3. `<wbr>` có buộc ngắt dòng trên màn hình rộng không?
4. Khi nào nên ưu tiên `overflow-wrap: anywhere` thay vì chèn `<wbr>` vào từng chuỗi?
5. Khác nhau giữa `<wbr>` và `&shy;` ở hành vi hiển thị dấu gạch nối là gì?
6. `<hr>` có tự tạo heading hoặc một section mới không?
7. Khi nào một đường viền CSS thích hợp hơn `<hr>`?
8. Tại sao không nên dùng `<br>` để biểu diễn các mục của một danh sách?
9. Cả ba phần tử này có nội dung con hoặc thẻ đóng hay không?
10. Khi CSS không tải, thành phần ngữ nghĩa nào vẫn giúp người dùng hiểu nội dung?

## 11. Ghi nhớ và checklist

**`<br>` = xuống dòng bắt buộc** khi dòng là một phần nội dung, chẳng hạn thơ hoặc khối liên hệ. **`<wbr>` = cơ hội xuống dòng** bên trong chuỗi dài, giúp thích ứng màn hình hẹp mà không buộc ngắt khi còn đủ chỗ. **`<hr>` = chuyển chủ đề** trong cùng một luồng nội dung; đường kẻ mặc định chỉ là cách thể hiện trực quan.

Trước khi lưu một trang HTML, hãy tự hỏi:

- Ngắt dòng này có phải **yêu cầu của chính văn bản** không? Nếu có, cân nhắc `<br>`.
- Đây có phải **một chuỗi rất dài** chỉ cần được phép ngắt khi thiếu chỗ không? Nếu có, cân nhắc `<wbr>` hoặc CSS phù hợp.
- Nội dung có thực sự **chuyển mạch chủ đề** không? Nếu có, cân nhắc `<hr>`.
- Nếu đó là hai đoạn, hai mục danh sách hoặc hai section, đã dùng `<p>`, `<li>` hay `<section>` phù hợp chưa?
- Nếu chỉ cần khoảng cách hoặc viền, đã dùng CSS thay cho các phần tử ngữ nghĩa chưa?
- Khi tắt CSS, thu nhỏ màn hình hoặc dùng công nghệ hỗ trợ, tài liệu có còn dễ hiểu không?

Lựa chọn đúng giữa `<br>`, `<wbr>` và `<hr>` giúp mã HTML phản ánh **điều văn bản muốn nói**, giữ nội dung rõ ràng khi trình duyệt dựng DOM và làm trang dễ đọc hơn trên các thiết bị khác nhau.

### Tài liệu tham khảo

- [HTML Living Standard — The `br` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-br-element)
- [HTML Living Standard — The `wbr` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-wbr-element)
- [HTML Living Standard — The `hr` element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-hr-element)
- [MDN — `<br>`: The Line Break element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/br)
- [MDN — `<wbr>`: The Line Break Opportunity element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/wbr)
- [MDN — `<hr>`: The Thematic Break element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/hr)
