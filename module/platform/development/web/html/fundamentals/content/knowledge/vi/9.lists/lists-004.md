# `li` và quy tắc lồng danh sách đúng cấu trúc

> **Chương:** Danh sách  
> **Trọng tâm:** Phần tử `<li>` biểu diễn **một mục** trong danh sách HTML. Khi có danh sách nhiều cấp, danh sách con phải thuộc về một mục `<li>` của danh sách cha, để cấu trúc và quan hệ nội dung vẫn rõ ràng khi CSS, JavaScript hoặc tài nguyên khác tải chậm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `<li>` và phân biệt nó với các phần tử chứa danh sách `<ul>`, `<ol>` và `<menu>`.
2. Viết danh sách phẳng có cấu trúc hợp lệ, biết khi nào dùng danh sách có thứ tự và không có thứ tự.
3. Lồng danh sách con **bên trong** `<li>` của danh sách cha, xác định được cấp cha – con trong DOM.
4. Dùng `<li>` để chứa văn bản, đoạn văn hoặc những khối nội dung có liên quan mà không phá vỡ cấu trúc danh sách.
5. Nhận biết những lỗi phổ biến: `<li>` không có danh sách cha, danh sách con là con trực tiếp của `<ul>`/`<ol>`, danh sách nằm trong `<p>`, hoặc dùng CSS để giả tạo dấu đầu dòng.
6. Mô tả ảnh hưởng của danh sách đúng ngữ nghĩa đến điều hướng bằng trình đọc màn hình và khả năng đọc trang khi tài nguyên chưa tải.
7. Tự kiểm tra và sửa một danh sách nhiều cấp trong tài liệu HTML thực tế.

## 1. `<li>` biểu thị một mục, không phải toàn bộ danh sách

HTML cung cấp những phần tử khác nhau để nói rõ **các mục có quan hệ gì với nhau**:

| Phần tử | Vai trò | Tình huống điển hình |
| --- | --- | --- |
| `<ul>` | Danh sách không có thứ tự bắt buộc (*unordered list*) | Các kỹ năng cần học, tài liệu cần chuẩn bị |
| `<ol>` | Danh sách có thứ tự quan trọng (*ordered list*) | Các bước thực hành phải làm tuần tự |
| `<menu>` | Danh sách không có thứ tự cho các lệnh hoặc mục tương tác, theo ngữ nghĩa menu HTML | Nhóm thao tác, trong ngữ cảnh phù hợp |
| `<li>` | Một mục (*list item*) thuộc danh sách kể trên | Mỗi kỹ năng, bước hoặc lệnh |

Ví dụ danh sách tài liệu học:

~~~html
<ul>
  <li>Tài liệu HTML cơ bản</li>
  <li>Tài liệu CSS cơ bản</li>
  <li>Bài tập thực hành</li>
</ul>
~~~

Ở đây, `<ul>` tạo **danh sách**, còn ba phần tử `<li>` tạo **ba mục ngang hàng**. Không có quy định ba mục phải làm theo trình tự. Trình duyệt thường hiển thị dấu đầu dòng, nhưng **dấu chấm chỉ là kiểu trình bày mặc định**.

Với các bước phải làm đúng thứ tự, dùng `<ol>`:

~~~html
<ol>
  <li>Tạo tệp index.html.</li>
  <li>Viết cấu trúc HTML.</li>
  <li>Mở tệp trên trình duyệt để kiểm tra.</li>
</ol>
~~~

Nếu đảo bước 2 và bước 3, quy trình có thể không còn hợp lý; đó là dấu hiệu thứ tự mang ý nghĩa và `<ol>` phù hợp. Một danh sách `<ol>` có thể được CSS trình bày với dấu khác số, nhưng ngữ nghĩa của nó vẫn là **danh sách có thứ tự**.

### Một phần tử `<li>` gồm những gì?

Ví dụ:

~~~html
<li>
  <strong>Bước 1:</strong> Chuẩn bị tài liệu HTML.
</li>
~~~

- `<li>` là **thẻ mở** cho mục danh sách.
- Nội dung nằm bên trong có thể gồm văn bản và các phần tử phù hợp.
- `</li>` kết thúc mục.
- Phần tử cha phải là danh sách thích hợp, chẳng hạn `<ol>` hoặc `<ul>`.

`<li>` không có nghĩa là “một dòng chữ có dấu chấm”. Nó thể hiện **quan hệ thành viên của danh sách** trong DOM và trong thông tin truy cập dành cho công nghệ hỗ trợ.

## 2. Quy tắc cha – con của danh sách HTML

Trong mã HTML phù hợp, những phần tử **con trực tiếp** tạo mục của `<ul>`, `<ol>` hoặc `<menu>` là `<li>`. Các phần tử hỗ trợ script như `<script>` và `<template>` là ngoại lệ kỹ thuật được phép trong mô hình nội dung của danh sách; chúng không tạo mục hiển thị.

Quan hệ chuẩn:

~~~text
ul / ol / menu
├── li
├── li
└── li
~~~

Ví dụ:

~~~html
<ul>
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
~~~

**Không được đặt `<li>` đứng riêng lẻ** bên ngoài một danh sách:

~~~html
<!-- Sai: li không có phần tử danh sách cha -->
<li>HTML</li>
<li>CSS</li>
~~~

Sửa bằng cách thêm danh sách cha phù hợp:

~~~html
<ul>
  <li>HTML</li>
  <li>CSS</li>
</ul>
~~~

Tương tự, các phần tử khác như `<p>`, `<div>`, `<a>` không thay thế được một mục `<li>` làm con trực tiếp của `<ul>`/`<ol>`:

~~~html
<!-- Không phù hợp: p và a là con trực tiếp của ul. -->
<ul>
  <p>Mục HTML</p>
  <a href="/css">Mục CSS</a>
</ul>
~~~

Cách đúng:

~~~html
<ul>
  <li><p>Mục HTML</p></li>
  <li><a href="/css">Mục CSS</a></li>
</ul>
~~~

Một danh sách cũng có thể **không có mục** trong vài tình huống nội dung động, nhưng nếu đây là một phần thông tin quan trọng, hãy có trạng thái rỗng rõ ràng ở ngoài danh sách, chẳng hạn một đoạn `<p>` “Chưa có bài học”, thay vì tạo một `<li>` rỗng chỉ để hiện dấu đầu dòng.

### Vì sao quan hệ cha – con quan trọng?

Với HTML ngữ nghĩa đúng, trình duyệt và công nghệ hỗ trợ có thể hiểu rằng các mục cùng thuộc một danh sách. Khi trình đọc màn hình gặp danh sách, tùy phần mềm và chế độ sử dụng, nó có thể cung cấp thông tin về số lượng mục, thứ tự và cấu trúc lồng nhau. Nếu chỉ dùng các đoạn `<div>` rồi thêm dấu `•` bằng CSS hoặc ký tự văn bản, quan hệ danh sách có thể không được truyền đạt.

Một tài liệu HTML có cấu trúc đúng còn dễ bảo trì: khi thêm mục mới, người viết mã chỉ cần thêm `<li>` tại vị trí phù hợp mà không cần tự sửa các ký tự đánh số.

## 3. Quy tắc quan trọng nhất khi lồng danh sách: danh sách con nằm **trong `<li>`**

Giả sử chương trình học gồm “Nền tảng web” và “Công cụ”, trong đó “Nền tảng web” có ba chủ đề con. Có thể biểu diễn:

~~~html
<ul>
  <li>
    Nền tảng web
    <ul>
      <li>HTML</li>
      <li>CSS</li>
      <li>JavaScript</li>
    </ul>
  </li>
  <li>Công cụ phát triển</li>
</ul>
~~~

Cây cấu trúc tương ứng:

~~~text
ul                          (danh sách cấp 1)
├── li "Nền tảng web"
│   └── ul                  (danh sách cấp 2)
│       ├── li "HTML"
│       ├── li "CSS"
│       └── li "JavaScript"
└── li "Công cụ phát triển"
~~~

Lưu ý: `<ul>` cấp 2 được **đặt bên trong** phần tử `<li>` “Nền tảng web”. Đó là cách HTML diễn tả “HTML, CSS và JavaScript là các mục con của Nền tảng web”.

### 3.1. Cách viết sai: danh sách con đứng cạnh `<li>` cha

~~~html
<!-- Sai cấu trúc: ul cấp 2 là con trực tiếp của ul cấp 1. -->
<ul>
  <li>Nền tảng web</li>
  <ul>
    <li>HTML</li>
    <li>CSS</li>
  </ul>
  <li>Công cụ phát triển</li>
</ul>
~~~

Ở đây, `<ul>` con không thuộc về mục `<li>` “Nền tảng web” và là con trực tiếp không hợp lệ của danh sách ngoài. Trình duyệt có thể vẫn vẽ các dấu đầu dòng trông gần như mong muốn, nhưng điều đó **không làm mã đúng cấu trúc**.

Sửa bằng cách di chuyển danh sách con **vào trước thẻ đóng của mục cha**:

~~~html
<ul>
  <li>
    Nền tảng web
    <ul>
      <li>HTML</li>
      <li>CSS</li>
    </ul>
  </li>
  <li>Công cụ phát triển</li>
</ul>
~~~

Quy tắc này vẫn đúng nếu danh sách cấp dưới là `<ol>` hoặc một danh sách có cấp sâu hơn.

### 3.2. Trộn `<ul>` và `<ol>` theo quan hệ thực

Danh sách cha và danh sách con **không bắt buộc cùng loại**. Chẳng hạn, các chuyên đề là danh sách không có thứ tự, nhưng mỗi chuyên đề có các bước thực hành cần hoàn thành tuần tự:

~~~html
<ul>
  <li>
    Bài HTML đầu tiên
    <ol>
      <li>Tạo tệp index.html.</li>
      <li>Thêm phần tử h1.</li>
      <li>Mở trình duyệt kiểm tra.</li>
    </ol>
  </li>
  <li>
    Làm quen với CSS
    <ol>
      <li>Tạo tệp styles.css.</li>
      <li>Liên kết CSS từ HTML.</li>
      <li>Thử thay đổi màu chữ.</li>
    </ol>
  </li>
</ul>
~~~

Ở đây, **thứ tự chuyên đề không bắt buộc**, nhưng **thứ tự các bước trong từng chuyên đề là quan trọng**. Việc chọn `<ul>` và `<ol>` dựa vào ý nghĩa, không dựa vào kiểu dấu tròn hay số trên màn hình.

### 3.3. Danh sách ba cấp: đọc quan hệ như cây

~~~html
<ol>
  <li>
    Chuẩn bị dự án
    <ol>
      <li>Tạo thư mục dự án.</li>
      <li>
        Tạo các tệp
        <ul>
          <li>index.html</li>
          <li>styles.css</li>
        </ul>
      </li>
    </ol>
  </li>
  <li>Chạy thử trên trình duyệt.</li>
</ol>
~~~

Cấp 1 có **hai** mục: “Chuẩn bị dự án” và “Chạy thử trên trình duyệt”. Cấp 2 bên trong mục đầu tiên có **hai** bước: “Tạo thư mục” và “Tạo các tệp”. Cấp 3 bên trong bước “Tạo các tệp” có **hai tệp** không yêu cầu thứ tự.

**Mẹo tự kiểm tra:** với từng danh sách con, hỏi “Nó thuộc về mục nào?”. Nếu không chỉ ra được một phần tử `<li>` cha chứa danh sách đó, hãy xem lại cách lồng.

## 4. `<li>` có thể chứa nhiều hơn một dòng văn bản

Mô hình nội dung của `<li>` cho phép **flow content**: mục danh sách có thể chứa đoạn văn, liên kết, hình ảnh, mã, phần tử phân nhóm và thậm chí một danh sách con.

~~~html
<ol>
  <li>
    <p><strong>Chuẩn bị tài liệu.</strong></p>
    <p>Mở trình soạn thảo và tạo tệp index.html trong thư mục dự án.</p>
  </li>
  <li>
    <p><strong>Kiểm tra kết quả.</strong></p>
    <p>Mở tệp bằng trình duyệt để xem tiêu đề và nội dung.</p>
    <ul>
      <li>Kiểm tra thẻ tiêu đề.</li>
      <li>Kiểm tra thứ tự các đoạn văn.</li>
    </ul>
  </li>
</ol>
~~~

Mỗi `<li>` vẫn là **một mục** dù có hai đoạn `<p>` hoặc danh sách con. Đây là cách viết hợp lý cho một mục dài có nhiều lời giải thích.

### 4.1. Không đặt danh sách vào bên trong `<p>`

Sai:

~~~html
<!-- Sai: p không được chứa ul. -->
<li>
  <p>
    Kiểm tra các tệp:
    <ul>
      <li>index.html</li>
      <li>styles.css</li>
    </ul>
  </p>
</li>
~~~

Phần tử `<p>` chỉ nhận **phrasing content**, trong khi `<ul>` là nội dung dạng khối. Bộ phân tích HTML có thể tự kết thúc `<p>` trước danh sách, khiến DOM khác với điều bạn hình dung.

Đúng:

~~~html
<li>
  <p>Kiểm tra các tệp:</p>
  <ul>
    <li>index.html</li>
    <li>styles.css</li>
  </ul>
</li>
~~~

Ở đây `<p>` và `<ul>` là **hai con ngang hàng bên trong cùng một `<li>`**.

### 4.2. Liên kết hoặc nút trong mục danh sách

Nếu các mục là liên kết điều hướng:

~~~html
<nav aria-label="Điều hướng khóa học">
  <ul>
    <li><a href="/html">HTML</a></li>
    <li><a href="/css">CSS</a></li>
    <li><a href="/javascript">JavaScript</a></li>
  </ul>
</nav>
~~~

`<nav>` cho biết đây là vùng điều hướng; `<ul>` tổ chức các liên kết thành danh sách; `<li>` chứa từng liên kết. Không cần đặt `role="list"` hay `role="listitem"` để “bù ngữ nghĩa” cho các phần tử chuẩn trong trường hợp thông thường.

Khi một mục có nút thao tác, hãy dùng `<button>` đúng vai trò:

~~~html
<ul>
  <li>
    Tài liệu thực hành
    <button type="button">Đánh dấu đã đọc</button>
  </li>
</ul>
~~~

Nút trong ví dụ chỉ có hành vi khi ứng dụng gắn xử lý phù hợp; bản thân `<li>` không tạo chức năng “đánh dấu”. Với chức năng cốt lõi, cần có đường thao tác và xử lý lỗi rõ ràng khi JavaScript không chạy.

## 5. Thẻ đóng `</li>`: có thể bỏ trong một số trường hợp nhưng nên viết rõ

HTML có quy tắc cho phép **bỏ thẻ đóng của `<li>`** trong những ngữ cảnh nhất định: chẳng hạn khi ngay sau mục là một `<li>` mới hoặc khi mục ở cuối danh sách và phần tử cha đóng.

Ví dụ mã HTML có thể được trình phân tích chấp nhận:

~~~html
<ul>
  <li>HTML
  <li>CSS
  <li>JavaScript
</ul>
~~~

Nhưng khi học cách lồng danh sách, **nên viết đầy đủ thẻ đóng**:

~~~html
<ul>
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
~~~

Điều này đặc biệt hữu ích khi một mục có danh sách con:

~~~html
<ul>
  <li>
    HTML
    <ul>
      <li>Cấu trúc tài liệu</li>
      <li>Ngữ nghĩa</li>
    </ul>
  </li>
  <li>CSS</li>
</ul>
~~~

Không được **đóng mục cha trước danh sách con** nếu bạn muốn danh sách con thuộc mục đó. Vị trí `</li>` quyết định ranh giới của từng mục trong cấu trúc.

Thẻ đóng của `<li>` là **tùy chọn theo quy tắc HTML**, nhưng điều đó không có nghĩa mọi cách lồng sai đều hợp lệ. Nếu các phần tử không đúng mô hình nội dung, trình duyệt có thể sửa lỗi khi dựng DOM; mã nguồn vẫn cần được sửa.

## 6. Số thứ tự trong danh sách và thuộc tính `value` của `<li>`

Một số trường hợp cần bắt đầu đánh số ở vị trí khác hoặc thể hiện thứ tự đã có:

~~~html
<ol start="3">
  <li>Kiểm tra mã HTML.</li>
  <li>Kiểm tra khả năng truy cập.</li>
  <li>Gửi kết quả.</li>
</ol>
~~~

Danh sách ở ví dụ có các mục được đánh số từ **3**, vì thuộc tính `start="3"` trên `<ol>`.

`<li>` có thuộc tính `value` **chỉ hợp lệ khi nó là mục của `<ol>`**, dùng để đặt số thứ tự của mục đó:

~~~html
<ol>
  <li>Ôn tập HTML.</li>
  <li value="5">Bắt đầu mục số 5 của đề cương.</li>
  <li>Tiếp tục mục kế tiếp.</li>
</ol>
~~~

Ở đây phần tử có `value="5"` mang số thứ tự **5**, và mục sau tiếp tục tiến lên theo chuỗi đánh số thông thường. `value` nhận **số nguyên hợp lệ** theo cú pháp quy định, không phải bất kỳ chuỗi hay ký hiệu tùy ý nào.

Ví dụ sai ý định:

~~~html
<!-- Không có ý nghĩa li.value cho danh sách ul. -->
<ul>
  <li value="5">Một mục không có thứ tự</li>
</ul>
~~~

Nếu cần thay đổi **dáng ký hiệu** (số La Mã, chữ cái, dấu đầu dòng), hãy cân nhắc thuộc tính và CSS phù hợp; không đổi giữa `<ul>` và `<ol>` chỉ để lấy kiểu dấu bạn muốn. Thứ tự là ý nghĩa của dữ liệu, còn hình thức đánh số là trình bày.

### 6.1. `reversed` và đánh số ngược

Danh sách `<ol>` còn có thuộc tính `reversed` để biểu thị thứ tự đếm giảm:

~~~html
<ol reversed>
  <li>Hạng ba</li>
  <li>Hạng hai</li>
  <li>Hạng nhất</li>
</ol>
~~~

Các mục được đánh số giảm theo quy tắc của danh sách có thứ tự đảo chiều. `reversed` là một **thuộc tính boolean** trên `<ol>`: chỉ cần xuất hiện là có tác dụng. Dùng thuộc tính này khi thứ tự giảm mang ý nghĩa, thay vì cố thay nội dung bằng những ký tự số chèn thủ công.

## 7. Danh sách `<dl>` khác với `<ul>` và `<ol>`

Không phải mọi cấu trúc “nhiều dòng theo từng mục” đều dùng `<li>`. Với **danh sách mô tả** gồm tên và phần mô tả tương ứng, HTML có `<dl>`, `<dt>`, `<dd>`:

~~~html
<dl>
  <dt>HTML</dt>
  <dd>Ngôn ngữ đánh dấu cấu trúc và ý nghĩa nội dung web.</dd>

  <dt>CSS</dt>
  <dd>Ngôn ngữ mô tả cách trình bày nội dung.</dd>
</dl>
~~~

`<dt>` đánh dấu thuật ngữ/tên; `<dd>` cung cấp mô tả/giá trị. **Không đặt `<li>` trực tiếp trong `<dl>`**, vì mô hình nội dung của hai loại danh sách khác nhau.

So sánh:

- Các bước thực hiện **theo thứ tự** → `<ol><li>...`.
- Những kỹ năng **không cần thứ tự** → `<ul><li>...`.
- Các thuật ngữ cùng định nghĩa hoặc tên–giá trị → `<dl><dt>...<dd>...`.

Việc chọn đúng loại danh sách giúp nội dung rõ ràng và công nghệ hỗ trợ hiểu đúng quan hệ dữ liệu.

## 8. Tác động của cấu trúc danh sách đến khả năng tiếp cận

### 8.1. Danh sách đúng ngữ nghĩa hỗ trợ việc đọc và điều hướng

Khi trình duyệt tạo DOM từ `<ul>`/`<ol>` và các phần tử `<li>` hợp lệ, hệ thống khả năng tiếp cận có cơ sở nhận diện đây là danh sách và những mục thuộc danh sách đó. Tùy trình đọc màn hình và nền tảng, người dùng có thể nghe thông tin “danh sách có ba mục”, điều hướng từng mục hoặc nhận biết cấp lồng nhau.

Ví dụ mã chỉ vẽ dấu đầu dòng:

~~~html
<!-- Trông giống danh sách nhưng không có cấu trúc list/listitem chuẩn. -->
<div>• HTML</div>
<div>• CSS</div>
<div>• JavaScript</div>
~~~

Nên thay bằng:

~~~html
<ul>
  <li>HTML</li>
  <li>CSS</li>
  <li>JavaScript</li>
</ul>
~~~

Dấu đầu dòng có thể được CSS thay đổi hoặc ẩn đi, nhưng điều quan trọng là **quan hệ danh sách đã được khai báo trong HTML**.

### 8.2. Không tạo cấp lồng bằng CSS hoặc khoảng trắng

~~~html
<!-- Sai ý định: ba mục cùng cấp dù CSS có thể thụt lề mục thứ hai. -->
<ul>
  <li>Khóa học</li>
  <li class="thut-le">HTML</li>
  <li>Liên hệ</li>
</ul>
~~~

~~~css
.thut-le {
  margin-inline-start: 2rem;
}
~~~

Khoảng thụt lề chỉ tác động đến cách trình bày. Đối với DOM và quan hệ danh sách, “HTML” vẫn là **mục ngang hàng** với “Khóa học” và “Liên hệ”.

Muốn “HTML” là mục con của “Khóa học”, phải lồng:

~~~html
<ul>
  <li>
    Khóa học
    <ul>
      <li>HTML</li>
    </ul>
  </li>
  <li>Liên hệ</li>
</ul>
~~~

### 8.3. Cẩn thận khi loại bỏ kiểu danh sách

CSS có thể thay đổi ký hiệu mà không đổi loại danh sách:

~~~css
.danh-sach-khoa-hoc {
  list-style-type: square;
}
~~~

Tuy nhiên, một số tổ hợp trình duyệt và trình đọc màn hình có thể không công bố đầy đủ ngữ nghĩa danh sách khi CSS đặt `list-style: none`. Nếu cần bỏ dấu đầu dòng cho menu điều hướng, hãy **kiểm thử trên các công nghệ hỗ trợ mục tiêu**; tránh tự xóa phần tử danh sách để “đơn giản hóa giao diện”.

Không cần thêm `role="list"` và `role="listitem"` một cách máy móc vào `<ul>` và `<li>` vốn đã có ngữ nghĩa chuẩn. Nếu phát hiện vấn đề tương thích cụ thể, cân nhắc biện pháp khắc phục phù hợp với môi trường sản phẩm.

### 8.4. Danh sách vẫn đọc được nếu CSS hoặc JavaScript lỗi

Danh sách được viết sẵn trong HTML có:

- Thứ tự các mục nằm ngay trong DOM.
- Phân cấp danh sách được xác định bằng quan hệ phần tử cha–con.
- Nội dung từng mục đọc được trước khi CSS hoàn tất.
- Liên kết `<a href="...">` trong mục vẫn có thể điều hướng khi JavaScript không chạy.

Nếu danh sách chỉ được tạo từ API bằng JavaScript sau khi tải, người dùng có thể chưa thấy mục nào khi mạng chậm hoặc script lỗi. Với nội dung cốt lõi, nên gửi HTML chứa nội dung quan trọng từ máy chủ hoặc thiết kế trạng thái chờ, lỗi và đường dự phòng thích hợp.

## 9. Ví dụ thực tế: đề cương khóa học có hai cấp

Trang dưới đây hiển thị một đề cương. Danh sách ngoài là các **chủ đề không bắt buộc thứ tự**; bên trong từng chủ đề là các bước **thực hành tuần tự**. Mã HTML có ngữ nghĩa giúp trang vẫn dùng được khi CSS hoặc JavaScript không tải.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đề cương khóa HTML căn bản</title>
    <style>
      body {
        max-width: 48rem;
        margin: 2rem auto;
        padding: 1rem;
        line-height: 1.6;
      }

      li {
        margin-block: 0.4rem;
      }

      li > ol {
        margin-block-start: 0.5rem;
      }
    </style>
  </head>
  <body>
    <header>
      <p>Nền tảng học tập</p>
    </header>

    <main>
      <h1>Đề cương HTML căn bản</h1>
      <p>Chọn một chủ đề và thực hiện các bước để luyện tập.</p>

      <ul>
        <li>
          <h2>Cấu trúc tài liệu</h2>
          <p>Tạo một trang HTML có tiêu đề và phần nội dung chính.</p>
          <ol>
            <li>Tạo tệp index.html.</li>
            <li>Thêm phần tử html, head và body.</li>
            <li>Đặt tiêu đề h1 trong phần body.</li>
          </ol>
        </li>
        <li>
          <h2>Danh sách có ngữ nghĩa</h2>
          <p>Thực hành cách tạo danh sách hai cấp.</p>
          <ol>
            <li>Viết một ul có hai mục li.</li>
            <li>Lồng một ol trong mục li đầu tiên.</li>
            <li>Kiểm tra thứ tự và quan hệ cha – con bằng DevTools.</li>
          </ol>
        </li>
      </ul>
    </main>

    <footer>
      <p>Thông tin chung của khóa học.</p>
    </footer>
  </body>
</html>
~~~

Trong ví dụ này:

1. `<ul>` cấp ngoài có **hai `<li>` trực tiếp** — hai chủ đề.
2. Mỗi mục chứa tiêu đề `<h2>` và đoạn giải thích `<p>`, vì `<li>` được phép chứa những phần tử nội dung này.
3. Mỗi `<ol>` nằm **bên trong** đúng mục `<li>` của chủ đề, biểu thị các bước thuộc chủ đề đó.
4. CSS chỉ tăng khoảng cách và dễ đọc; nó không tạo ra cấu trúc lồng.
5. Trang không cần JavaScript để hiển thị đề cương, phù hợp mục tiêu tải nhanh và hoạt động khi tài nguyên bổ sung gặp lỗi.

**Lưu ý thiết kế:** Tiêu đề bên trong mỗi mục `<li>` hợp lý nếu mục đó là một phần nội dung đáng kể có tiêu đề riêng. Với danh sách các từ khóa ngắn, chỉ cần văn bản `<li>`; không cần biến mọi mục thành heading.

## 10. Debug danh sách trong trình duyệt

Một danh sách có thể **trông đúng** nhờ kiểu mặc định nhưng DOM lại không thể hiện quan hệ mong muốn. Khi kiểm tra:

1. Mở DevTools, xem cây **Elements** hoặc **DOM**.
2. Tìm `<ul>`/`<ol>` ngoài cùng và xem các nút con trực tiếp của nó.
3. Mỗi mục cần nằm trong một `<li>`; nếu có danh sách con, nó phải nằm trong **mục `<li>` cha** tương ứng.
4. Kiểm tra các thẻ `</li>` và `</p>`: đóng sai vị trí có thể khiến trình phân tích HTML sửa DOM.
5. Xem nội dung khi tắt CSS; thứ tự và nhóm mục có còn rõ không?
6. Thử zoom lớn và màn hình nhỏ để kiểm tra thụt lề và việc tràn ngang của danh sách nhiều cấp.
7. Nếu có công cụ hỗ trợ, kiểm tra số lượng và cấp lồng danh sách được công bố hợp lý.

Ví dụ kiểm tra bằng JavaScript trong Console:

~~~html
<ul id="de-cuong">
  <li>
    HTML
    <ol>
      <li>Tạo tài liệu</li>
      <li>Viết tiêu đề</li>
    </ol>
  </li>
  <li>CSS</li>
</ul>
~~~

~~~js
const danhSach = document.getElementById("de-cuong");
const cacMucCapMot = danhSach.querySelectorAll(":scope > li");

console.log(cacMucCapMot.length); // 2

const mucHtml = cacMucCapMot[0];
const danhSachCon = mucHtml.querySelector(":scope > ol");

console.log(danhSachCon !== null); // true
console.log(
  danhSachCon.querySelectorAll(":scope > li").length
); // 2
~~~

`:scope > li` chỉ chọn các mục **con trực tiếp** của danh sách đang xét. Nếu dùng `querySelectorAll("li")` không có điều kiện cấp, bạn có thể đếm lẫn các mục trong danh sách con.

## 11. Những lỗi thường gặp và cách sửa

### Lỗi A — Một `<li>` ngoài danh sách

~~~html
<!-- Sai -->
<h2>Các công nghệ</h2>
<li>HTML</li>
<li>CSS</li>
~~~

~~~html
<!-- Đúng -->
<h2>Các công nghệ</h2>
<ul>
  <li>HTML</li>
  <li>CSS</li>
</ul>
~~~

### Lỗi B — Danh sách con là con trực tiếp của danh sách ngoài

~~~html
<!-- Sai: ol không nằm trong li nào của ul ngoài. -->
<ul>
  <li>Chuẩn bị</li>
  <ol>
    <li>Tạo thư mục</li>
    <li>Tạo tệp</li>
  </ol>
</ul>
~~~

~~~html
<!-- Đúng -->
<ul>
  <li>
    Chuẩn bị
    <ol>
      <li>Tạo thư mục</li>
      <li>Tạo tệp</li>
    </ol>
  </li>
</ul>
~~~

### Lỗi C — Dùng `<p>` bao danh sách

~~~html
<!-- Sai -->
<p>
  Các bước:
  <ol>
    <li>Tạo tệp</li>
    <li>Mở trình duyệt</li>
  </ol>
</p>
~~~

~~~html
<!-- Đúng -->
<p>Các bước:</p>
<ol>
  <li>Tạo tệp</li>
  <li>Mở trình duyệt</li>
</ol>
~~~

### Lỗi D — Sử dụng dấu đầu dòng bằng ký tự văn bản

~~~html
<!-- Sai ý định khi đây thực sự là một danh sách -->
<p>• HTML</p>
<p>• CSS</p>
~~~

~~~html
<!-- Đúng -->
<ul>
  <li>HTML</li>
  <li>CSS</li>
</ul>
~~~

### Lỗi E — Dùng danh sách có thứ tự chỉ vì muốn dấu số

~~~html
<!-- Nếu đây chỉ là ba tài liệu độc lập, số thứ tự không mang nghĩa -->
<ol>
  <li>Hướng dẫn cài đặt</li>
  <li>Bảng thuật ngữ</li>
  <li>Câu hỏi thường gặp</li>
</ol>
~~~

Nếu thứ tự không quan trọng, dùng `<ul>` và để CSS xử lý kiểu ký hiệu. Nếu đó là danh sách các **bước thực hiện**, giữ `<ol>`.

## 12. Bài tập thực hành

### Bài A — Xác định cấu trúc

Cho đoạn HTML:

~~~html
<ul>
  <li>
    Tài liệu
    <ol>
      <li>Đọc hướng dẫn</li>
      <li>Làm bài tập</li>
    </ol>
  </li>
  <li>
    Công cụ
    <ul>
      <li>Trình duyệt</li>
      <li>Trình soạn thảo</li>
    </ul>
  </li>
</ul>
~~~

Hãy trả lời:

1. Danh sách cấp ngoài là loại nào? Có bao nhiêu mục trực tiếp?
2. Danh sách bên trong “Tài liệu” có bao nhiêu mục và thứ tự có ý nghĩa gì?
3. “Trình duyệt” có phải là mục cùng cấp với “Công cụ” không? Giải thích theo cây DOM.
4. Nếu xóa dấu đầu dòng trong CSS, quan hệ cha – con có biến mất không?

### Bài B — Sửa mã có lỗi

Mã sau cố biểu diễn “Frontend” có ba môn con, và mục “Backend” là một mục ngang hàng:

~~~html
<ul>
  <li>Frontend</li>
  <ul>
    <li>HTML</li>
    <li>CSS</li>
    <li>JavaScript</li>
  </ul>
  <li>Backend</li>
</ul>
~~~

Hãy sửa **ít nhất một vị trí thẻ đóng** để danh sách con thực sự nằm trong `<li>` “Frontend”, đồng thời giữ nguyên nội dung các mục.

### Bài C — Xây dựng đề cương

Viết một đoạn HTML đáp ứng:

- Có một `<h2>` với tên “Các phần thực hành”.
- Danh sách ngoài là `<ol>` gồm **hai bước**: “Tạo tài liệu HTML” và “Kiểm thử”.
- Trong bước “Tạo tài liệu HTML” có danh sách con `<ul>` gồm hai tệp: `index.html` và `styles.css`.
- Trong bước “Kiểm thử” có đoạn giải thích: “Mở tệp HTML trên hai kích thước màn hình”.
- Dùng thẻ đóng rõ ràng; không đặt danh sách trong `<p>`.

### Bài D — Chọn loại danh sách theo ngữ nghĩa

Chọn `<ol>`, `<ul>` hoặc `<dl>` cho ba tình huống:

1. Các bước gửi biểu mẫu theo thứ tự bắt buộc.
2. Các tài liệu tham khảo độc lập.
3. Các thuật ngữ và định nghĩa ngắn của từng thuật ngữ.

Giải thích vì sao không phải mọi kiểu danh sách đều chứa `<li>`.

### Tự đối chiếu sau khi làm

<details>
<summary>Mở đáp án tham khảo</summary>

**Bài A:** Danh sách cấp ngoài là `<ul>`, có **hai** mục trực tiếp: “Tài liệu” và “Công cụ”. Danh sách bên trong “Tài liệu” là `<ol>` với hai bước; thứ tự “Đọc hướng dẫn” rồi “Làm bài tập” có ý nghĩa. “Trình duyệt” là mục trong `<ul>` con của “Công cụ”, **không ngang cấp** với “Công cụ”. CSS không thay đổi quan hệ DOM giữa các mục.

**Bài B:** Đặt `</li>` đóng “Frontend” **sau** danh sách con:

~~~html
<ul>
  <li>
    Frontend
    <ul>
      <li>HTML</li>
      <li>CSS</li>
      <li>JavaScript</li>
    </ul>
  </li>
  <li>Backend</li>
</ul>
~~~

**Bài C — Một đáp án:**

~~~html
<h2>Các phần thực hành</h2>
<ol>
  <li>
    Tạo tài liệu HTML
    <ul>
      <li>index.html</li>
      <li>styles.css</li>
    </ul>
  </li>
  <li>
    Kiểm thử
    <p>Mở tệp HTML trên hai kích thước màn hình.</p>
  </li>
</ol>
~~~

**Bài D:** (1) `<ol>` với các mục `<li>`; (2) `<ul>` với các mục `<li>`; (3) `<dl>` với các cặp `<dt>` và `<dd>`, không dùng `<li>`.

</details>

## 13. Câu hỏi tự kiểm tra

1. `<li>` có được đặt trực tiếp trong `<div>`, bên ngoài mọi danh sách không?
2. Khác biệt ngữ nghĩa giữa `<ul>` và `<ol>` là gì?
3. Danh sách con thuộc về phần tử nào trong danh sách cha?
4. `<ul>` hoặc `<ol>` có thể đứng ngay trong một `<p>` không? Vì sao?
5. Một mục `<li>` có thể chứa hai `<p>` và một `<ul>` con không?
6. Khi nào nên dùng `value` trên `<li>`?
7. Danh sách `<dl>` dùng những phần tử nào để biểu diễn tên và mô tả?
8. CSS thụt lề một mục có biến nó thành mục con trong DOM không?
9. Vì sao nên viết rõ `</li>` khi có danh sách lồng nhau?
10. Khi JavaScript không chạy, danh sách HTML được viết sẵn có còn giữ thứ tự và cấp lồng không?

## 14. Ghi nhớ và checklist

**`<li>` là một mục thuộc danh sách**. Danh sách `<ul>`, `<ol>` hoặc `<menu>` chứa các mục `<li>`; khi muốn có danh sách nhiều cấp, luôn đặt **danh sách con bên trong `<li>` của mục cha**. `<li>` có thể chứa văn bản, `<p>`, liên kết và các khối nội dung khác khi thích hợp.

Trước khi hoàn thành một trang có danh sách, hãy tự kiểm tra:

- Mỗi `<li>` có cha là danh sách phù hợp không?
- Mỗi danh sách con có nằm **trong mục cha cần phân cấp** không?
- Có `<ul>`, `<ol>` nào bị đặt trực tiếp trong `<p>` hay làm con trực tiếp không hợp lệ của danh sách ngoài không?
- Thứ tự có quan trọng không? Nếu quan trọng, đã dùng `<ol>` chưa?
- Nội dung có thực sự là danh sách mô tả `<dl>` thay vì danh sách `<li>` không?
- Các thẻ đóng `</li>` đã đặt đúng ranh giới chưa?
- Khi tắt CSS, cấu trúc danh sách và liên kết trong từng mục vẫn rõ ràng, thao tác được không?

Viết danh sách đúng HTML ngữ nghĩa giúp người đọc, công nghệ hỗ trợ và mã JavaScript đều nhận ra **mục nào thuộc cấp nào**, đồng thời giúp nội dung bền vững hơn khi trang tải chậm hoặc gặp lỗi tài nguyên.

### Tài liệu tham khảo

- [HTML Living Standard — The `li` element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-li-element)
- [HTML Living Standard — The `ul` element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-ul-element)
- [HTML Living Standard — The `ol` element](https://html.spec.whatwg.org/multipage/grouping-content.html#the-ol-element)
- [MDN — `<li>`: The List Item element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/li)
- [MDN — `<ul>`: The Unordered List element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/ul)
- [MDN — `<ol>`: The Ordered List element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/ol)
