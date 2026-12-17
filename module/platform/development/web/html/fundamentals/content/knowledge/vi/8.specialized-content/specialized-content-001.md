# blockquote, q và nguồn của nội dung trích dẫn

Một trang học liệu có thể dẫn lời chuyên gia, một bài báo có thể trích phát biểu trong cuộc phỏng vấn, còn trang giới thiệu sự kiện có thể dẫn lại nội dung từ một bản thông báo. Trong HTML, phần trích dẫn cần được **đánh dấu theo vai trò của nó** để người đọc và công nghệ hỗ trợ hiểu đâu là lời được dẫn lại, đâu là lời của tác giả trang, và nguồn của lời dẫn nằm ở đâu.

Bài học thuộc chương **Nội dung chuyên biệt** trong mô-đun **WEB_HTML**. Trọng tâm là hai phần tử `blockquote` và `q` cùng cách ghi nguồn bằng thuộc tính `cite`, phần tử `cite`, liên kết `a`, và chú thích `figcaption` khi phù hợp. Bài cũng chỉ ra các giới hạn của thông tin nguồn trong mã HTML, cách tổ chức nội dung dễ tiếp cận và cách giữ phần trích dẫn đọc được ngay cả khi CSS hoặc JavaScript không tải.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Chọn `<blockquote>` cho đoạn trích dài đứng riêng và `<q>` cho phần trích ngắn nằm ngay trong câu.
- Nhận diện thuộc tính `cite="URL"` trên `blockquote`/`q` và giải thích tại sao nó **không tự hiển thị một liên kết nguồn**.
- Dùng `<cite>` để đánh dấu **tên tác phẩm/tài liệu** được dẫn, phân biệt với tên người phát biểu hoặc đơn vị phát hành.
- Trình bày nguồn trực quan bằng `<a href="...">`, kết hợp `figure`/`figcaption` cho đoạn trích có chú thích.
- Phân biệt trích dẫn nguyên văn, diễn giải bằng lời của mình và chỉ đơn thuần nhấn mạnh một ý.
- Tránh lỗi lồng thẻ, dấu ngoặc kép trùng lặp, nguồn không kiểm chứng và các chỉ dẫn nguồn chỉ xuất hiện ở thuộc tính.
- Tự kiểm tra thứ tự đọc, liên kết nguồn, tính chính xác của phần được trích và khả năng sử dụng bằng bàn phím.

## 2. Hai hình thức trích dẫn trong HTML

### 2.1. blockquote: đoạn trích đứng riêng

`<blockquote>` biểu thị một đoạn nội dung **được trích từ nguồn khác**. Nó phù hợp khi lời trích đủ dài hoặc cần tách thành một khối độc lập với phần văn bản của tác giả.

~~~html
<p>Trong bản thông báo minh họa, ban tổ chức nêu rõ:</p>

<blockquote>
  <p>
    Mỗi buổi sinh hoạt đều dành thời gian để người tham dự
    chia sẻ một cuốn sách mình yêu thích.
  </p>
</blockquote>

<p>Nhờ đó, người mới tham gia có thể chuẩn bị trước.</p>
~~~

Đây là lời trích **hư cấu dùng để thực hành**; không gắn cho người thật hoặc tổ chức thật. Trong trình duyệt, `blockquote` thường được thụt lề theo stylesheet mặc định. Nhưng thụt lề chỉ là cách hiển thị: ý nghĩa của thẻ là **một đoạn trích dẫn độc lập**, dù CSS có thay đổi căn lề ra sao.

`blockquote` có thể chứa nhiều đoạn văn và cấu trúc HTML dạng *flow content* thích hợp:

~~~html
<blockquote>
  <p>Chúng tôi bắt đầu bằng việc cùng đọc.</p>
  <p>Sau đó mọi người tự do trao đổi và đặt câu hỏi.</p>
</blockquote>
~~~

Không bắt buộc mỗi `blockquote` chỉ có một `p`; số đoạn phụ thuộc cách tổ chức lời gốc. Tuy nhiên, không nên đặt nhận xét của người viết trang vào bên trong vùng trích mà không phân biệt rõ, vì người đọc có thể hiểu toàn bộ là lời của nguồn.

### 2.2. q: lời trích ngắn nằm trong một câu

`<q>` biểu thị phần **trích dẫn nội dòng** (inline quotation). Nó nằm trong câu hoặc đoạn văn đang diễn giải nội dung.

~~~html
<p>
  Bản thông báo gọi phần cuối buổi là
  <q>thời gian trao đổi tự do</q>,
  nơi người tham dự đặt câu hỏi.
</p>
~~~

Các trình duyệt thường tạo dấu ngoặc kép quanh nội dung `q` theo quy tắc hiển thị và ngôn ngữ. Bạn **không cần tự gõ thêm dấu ngoặc kép** bao quanh chữ nằm bên trong `q`.

~~~html
<!-- Không nên: dễ tạo hai lớp dấu ngoặc kép -->
<p>Ban tổ chức viết: "<q>Hãy mang theo sách.</q>"</p>

<!-- Nên -->
<p>Ban tổ chức viết: <q>Hãy mang theo sách.</q></p>
~~~

`q` chứa *phrasing content*, tức các phần tử phù hợp trong dòng như chữ, `em`, `strong` hoặc `a`. Không đặt `div`, `p`, `section` hoặc `blockquote` làm con trực tiếp của `q`.

### 2.3. Bảng đối chiếu nhanh

| Tiêu chí | `blockquote` | `q` |
| --- | --- | --- |
| Loại trích dẫn | Đoạn trích **độc lập**, thường nhiều câu hoặc đoạn. | Lời trích **nằm trong dòng văn bản**. |
| Mô hình nội dung | Chứa nội dung dạng *flow* trong phạm vi hợp lệ. | Chứa nội dung dạng *phrasing*. |
| Cách trình bày mặc định | Thường là khối và được thụt lề. | Thường nội dòng và có dấu ngoặc trích dẫn do trình duyệt thể hiện. |
| Có thuộc tính `cite`? | Có. | Có. |
| Có tự hiển thị URL nguồn? | Không. | Không. |
| Mục đích | Tách và diễn đạt ý nghĩa một trích đoạn riêng biệt. | Ghi rõ một cụm từ hoặc câu được dẫn ngay trong lời kể. |

**Quy tắc chọn:** nếu bạn đang viết “Người tổ chức nói rằng ...” rồi dẫn một cụm ngắn, dùng `q`. Nếu muốn trình bày cả một phát biểu ở một khối riêng, dùng `blockquote`. Không chọn hai thẻ chỉ vì bạn muốn chữ nghiêng hoặc thụt lề; những việc đó thuộc về CSS.

## 3. Nguồn của trích dẫn: ba cơ chế dễ bị nhầm

### 3.1. Thuộc tính cite trên blockquote và q

Cả `blockquote` và `q` đều có thể khai báo thuộc tính `cite` chứa **URL chỉ đến nguồn của phần trích**.

~~~html
<blockquote cite="https://example.org/tai-lieu/thong-bao.html">
  <p>Chúng tôi khuyến khích mọi người chia sẻ sách.</p>
</blockquote>

<p>
  Tài liệu có cụm từ
  <q cite="https://example.org/tai-lieu/thong-bao.html">
    chia sẻ sách
  </q>.
</p>
~~~

Ở đây, `https://example.org/tai-lieu/thong-bao.html` **chỉ là URL minh họa cú pháp**, không khẳng định có tài liệu thật tại địa chỉ đó. Khi xuất bản, thay nó bằng địa chỉ nguồn có thật và có thể kiểm chứng. Thuộc tính `cite` cũng có thể chứa URL tương đối, nếu được giải quyết đúng theo URL của tài liệu.

Những điểm cần nhớ:

- `cite` là **thuộc tính cung cấp metadata về nguồn**; nó không khiến URL tự xuất hiện trên màn hình.
- `cite` **không tạo liên kết có thể bấm**. Nếu người đọc cần truy cập nguồn, phải tạo liên kết `a` có nhãn rõ ràng.
- Nội dung của `cite` phải là một URL phù hợp; không đặt tên người, tên sách hoặc văn bản giải thích vào thuộc tính này.
- Không phải trình duyệt hoặc công nghệ hỗ trợ nào cũng cung cấp UI cho thông tin `cite`; luôn ưu tiên thông tin nguồn đọc được trong nội dung khi điều đó quan trọng.

Sai và đúng:

~~~html
<!-- Sai mục đích: cite yêu cầu URL, không phải tên tác giả -->
<blockquote cite="Người điều phối">
  <p>Chúng ta cùng thảo luận sau khi đọc.</p>
</blockquote>

<!-- Đúng kiểu dữ liệu: URL chỉ đến mục nguồn hiện có trong trang -->
<blockquote cite="#nguon-thong-bao">
  <p>Chúng ta cùng thảo luận sau khi đọc.</p>
</blockquote>
~~~

Đoạn dùng `#nguon-thong-bao` chỉ có ý nghĩa khi tài liệu thực sự chứa một phần tử có `id="nguon-thong-bao"` và phần tử ấy lưu thông tin nguồn phù hợp.

### 3.2. Phần tử cite: tên của tác phẩm, không phải URL ẩn

Phần tử `<cite>` có mục đích khác thuộc tính `cite`: nó biểu thị **tên một tác phẩm** được nhắc đến, chẳng hạn tên sách, bài báo, bài luận, bộ phim, trang tư liệu hay tài liệu tham khảo.

~~~html
<p>
  Tài liệu được nhắc đến là
  <cite>Sổ tay hoạt động thư viện</cite>.
</p>
~~~

`<cite>` thường được trình bày chữ nghiêng theo CSS mặc định, nhưng vai trò chính là đánh dấu tên tác phẩm. Nó **không tự tạo liên kết** và không đảm bảo máy đọc có thể tìm nguồn qua mạng. Muốn dẫn tới nguồn, kết hợp với `a`:

~~~html
<p>
  Xem tài liệu
  <a href="#nguon-thong-bao"><cite>Sổ tay hoạt động thư viện</cite></a>.
</p>
~~~

Đừng hiểu phần tử `cite` là nơi bắt buộc phải đặt **tên người nói**:

~~~html
<!-- Không nên dùng cite chỉ để đánh dấu tên một người -->
<p><cite>Nguyễn Văn A</cite> đã phát biểu trong buổi họp.</p>

<!-- Ghi người nói bằng văn bản thông thường -->
<p>Nguyễn Văn A đã phát biểu trong buổi họp.</p>
~~~

Nếu cần ghi cả người nói và tên tài liệu, dùng văn bản cho tên người rồi dùng `cite` cho **tên tác phẩm**:

~~~html
<p>
  Người điều phối phát biểu trong
  <cite>Bản ghi chương trình sinh hoạt</cite>.
</p>
~~~

Tên người và tên tài liệu trong ví dụ trên đều là dữ liệu giả định.

### 3.3. Liên kết a: nơi người đọc thực sự mở được nguồn

`<a href="...">` cung cấp liên kết có thể sử dụng bằng chuột, bàn phím và các công nghệ hỗ trợ. Để nguồn rõ ràng, nên ghi văn bản liên kết có nghĩa:

~~~html
<p>
  Nguồn: <a href="#nguon-thong-bao">Bản thông báo gốc trong trang</a>.
</p>
~~~

Ở ví dụ đầy đủ, phần tử có `id="nguon-thong-bao"` sẽ chứa văn bản gốc nên liên kết hoạt động được. Với tài liệu bên ngoài, dùng URL thật đến nguồn được kiểm tra; tránh nhãn mơ hồ như “bấm vào đây”. Nếu URL nguồn không còn hoạt động, người đọc nên vẫn có đủ thông tin để xác định tên tài liệu, tác giả hoặc đơn vị phát hành, ngày phát hành (nếu đã xác minh).

### 3.4. Bảng phân biệt tên trùng nhau

| Cú pháp | Mục đích | Có hiển thị nguồn hoặc mở URL tự động? |
| --- | --- | --- |
| `<blockquote cite="URL">...` | Khai báo URL nguồn của một trích đoạn độc lập. | Không. |
| `<q cite="URL">...` | Khai báo URL nguồn của lời trích nội dòng. | Không. |
| `<cite>Tên tác phẩm</cite>` | Đánh dấu tên tác phẩm được đề cập. | Hiển thị tên; không tự liên kết. |
| `<a href="URL">Mở nguồn</a>` | Tạo liên kết để người đọc mở nguồn. | Có, khi URL đích hợp lệ và truy cập được. |
| `<figcaption>...` | Gắn chú thích hoặc thông tin ghi nguồn cho một `figure`. | Hiển thị nội dung; chỉ mở URL nếu bên trong có `a`. |

Không có một thẻ duy nhất nào tự kiểm chứng rằng phần trích là đúng. **Trách nhiệm dẫn lời chính xác và ghi nguồn đáng tin cậy vẫn thuộc người biên soạn.**

## 4. blockquote kết hợp figure và figcaption

Trong nội dung dài, người biên soạn thường muốn hiển thị **cả trích đoạn và ghi nguồn**. Mẫu sau giúp phần trích và chú thích được nhóm thành một đơn vị:

~~~html
<figure>
  <blockquote cite="#nguon-thong-bao">
    <p>
      Mỗi buổi sinh hoạt đều dành thời gian để người tham dự
      chia sẻ một cuốn sách mình yêu thích.
    </p>
  </blockquote>

  <figcaption>
    Trích từ
    <a href="#nguon-thong-bao">
      <cite>Bản thông báo sinh hoạt thư viện</cite>
    </a>.
  </figcaption>
</figure>
~~~

Trong ví dụ:

1. `blockquote` đánh dấu **chính phần lời được trích**.
2. `cite="#nguon-thong-bao"` là URL tham chiếu đến nguồn trong tài liệu hiện tại.
3. `figcaption` trình bày ghi chú nguồn **bên ngoài `blockquote`** để không bị hiểu lẫn thành câu của nguồn.
4. `cite` là tên văn bản nguồn; `a` làm tên nguồn trở thành liên kết thực sự.

Không bắt buộc dùng `figure`/`figcaption` cho mọi `blockquote`. Khi chỉ có một câu giới thiệu ngắn và thông tin nguồn ở đoạn văn lân cận, cách trình bày đơn giản vẫn hợp lệ. Mẫu `figure` hữu ích nếu muốn gói nội dung trích và lời ghi nguồn như một đối tượng độc lập.

### Khi cần ghi tác giả hoặc người phát biểu

Giả sử người phát biểu là nhân vật giả định “Người điều phối” và nội dung có tên *Bản ghi buổi sinh hoạt*. Một cách trình bày dễ hiểu là:

~~~html
<figure>
  <blockquote>
    <p>Chúng tôi mong mỗi người mang đến một ý tưởng.</p>
  </blockquote>
  <figcaption>
    Người điều phối, trong
    <cite>Bản ghi buổi sinh hoạt</cite>.
  </figcaption>
</figure>
~~~

Tên người được viết thành văn bản thông thường, còn phần tử `cite` chứa tên tài liệu. Nếu có đường dẫn đến bản ghi thật, bổ sung `a` thay vì chỉ đặt tên nguồn không thể mở.

## 5. Dấu ngoặc kép, ngôn ngữ và trích dẫn lồng nhau

### 5.1. Không gõ thủ công dấu ngoặc bọc quanh q

~~~html
<p>Người đọc nói: <q>Tôi thích cuốn sách này.</q></p>
~~~

Trình duyệt thường thể hiện dấu ngoặc trích dẫn qua cơ chế CSS như `q::before` và `q::after`. Hình dáng dấu ngoặc có thể khác nhau giữa ngôn ngữ, trình duyệt và stylesheet, nên không nên khẳng định mọi thiết bị đều dùng cùng một kiểu ngoặc.

Nếu CSS bị tắt, nội dung của `q` vẫn có thể được đọc. Đừng đặt toàn bộ ý nghĩa câu vào cách hiển thị dấu ngoặc; văn bản xung quanh nên nói rõ đó là phần trích.

### 5.2. q có thể lồng nhau trong nội dung lời nói

~~~html
<p>
  Người dẫn chương trình kể:
  <q lang="vi">
    Một bạn đã nói <q>Em muốn đọc thêm sách khoa học</q>,
    và cả nhóm rất hào hứng.
  </q>
</p>
~~~

Hai lớp `q` diễn đạt **lời trích chứa một lời trích khác**. Trình duyệt có thể lựa chọn kiểu dấu ngoặc bên ngoài và bên trong khác nhau. Dùng cấu trúc này khi thực sự có hai tầng lời nói; không lồng `q` chỉ để thêm dấu ngoặc trang trí.

### 5.3. lang và dấu ngoặc theo ngôn ngữ

~~~html
<p>
  Người học ghi lại lời giới thiệu tiếng Anh:
  <q lang="en">Reading is a shared journey.</q>
</p>
~~~

Thuộc tính `lang` khai báo ngôn ngữ của nội dung. Nó có thể giúp công nghệ hỗ trợ chọn cách phát âm phù hợp và có thể ảnh hưởng đến quy tắc hiển thị dấu ngoặc trích dẫn. Nhưng kết quả cụ thể phụ thuộc trình duyệt, stylesheet và hỗ trợ ngôn ngữ.

Nếu nội dung bản gốc bằng ngôn ngữ khác, hãy giữ nguyên câu được trích và đặt `lang` đúng khi biết rõ ngôn ngữ. Có thể bổ sung một câu dịch ngoài phần trích để người đọc hiểu nội dung, nhưng cần phân biệt **bản dịch** với **nguyên văn**.

### 5.4. Bản dịch và phần lược bỏ

Khi cắt bớt hoặc dịch một phần trích, hãy nói rõ cách xử lý để tránh khiến người đọc tưởng là nguyên văn liên tục. Ví dụ:

~~~html
<p>Phần trích đã lược bỏ một câu ở giữa (ví dụ minh họa):</p>

<blockquote>
  <p>
    Chúng tôi bắt đầu lúc 9 giờ. […]
    Mọi người sẽ cùng chia sẻ sách đã đọc.
  </p>
</blockquote>
~~~

Dấu `[…]` chỉ có ý nghĩa khi bạn giải thích quy ước và nó phản ánh đúng cách lược bỏ của tài liệu đang biên tập. Không dùng dấu ba chấm để ghép hai câu xa nhau thành một phát biểu có nghĩa khác. Khi trích thông tin quan trọng hoặc tài liệu có yêu cầu trích dẫn chặt chẽ, hãy theo quy ước trích dẫn của tổ chức/ấn phẩm và kiểm tra lại văn bản gốc.

## 6. Ví dụ hoàn chỉnh: trang dẫn lại thông báo có nguồn kiểm tra được

Ví dụ sau là một tài liệu HTML tự chứa. Mọi nội dung về thư viện và bản thông báo là **tình huống hư cấu phục vụ học tập**. Nguồn nằm trong chính trang để các liên kết `#nguon-thong-bao` hoạt động ngay khi mở tệp `index.html`, kể cả khi không có mạng.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Ví dụ về blockquote, q và cách dẫn nguồn trong HTML."
    >
    <title>Trích dẫn có nguồn - Ví dụ học HTML</title>
  </head>
  <body>
    <a href="#noi-dung-chinh">Đến nội dung chính</a>

    <header>
      <p><strong>Thư viện minh họa</strong></p>
      <nav aria-label="Điều hướng trang">
        <ul>
          <li><a href="#trich-dan">Phần trích dẫn</a></li>
          <li><a href="#nguon-thong-bao">Văn bản nguồn</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <h1>Lời nhắn từ bản thông báo sinh hoạt</h1>
      <p>
        Bản thông báo đề cập đến việc
        <q cite="#nguon-thong-bao">
          chia sẻ một cuốn sách mình yêu thích
        </q>
        trong mỗi buổi gặp.
      </p>

      <section id="trich-dan" aria-labelledby="tieu-de-trich-dan">
        <h2 id="tieu-de-trich-dan">Đoạn trích nổi bật</h2>
        <figure>
          <blockquote cite="#nguon-thong-bao">
            <p>
              Mỗi buổi sinh hoạt đều dành thời gian để người tham dự
              chia sẻ một cuốn sách mình yêu thích.
            </p>
          </blockquote>

          <figcaption>
            Trích từ
            <a href="#nguon-thong-bao">
              <cite>Bản thông báo sinh hoạt thư viện</cite>
            </a>.
          </figcaption>
        </figure>
        <p>
          Người tham gia có thể chọn trước một cuốn sách
          và chuẩn bị vài ý muốn trao đổi.
        </p>
      </section>

      <section id="nguon-thong-bao" aria-labelledby="tieu-de-nguon">
        <h2 id="tieu-de-nguon">Bản thông báo gốc (minh họa)</h2>
        <p>
          Mỗi buổi sinh hoạt đều dành thời gian để người tham dự
          chia sẻ một cuốn sách mình yêu thích.
        </p>
        <p>
          Sau phần chia sẻ, mọi người có thể trao đổi và đặt câu hỏi.
        </p>
      </section>
    </main>

    <footer>
      <p>Trang học tập HTML; nội dung và nguồn đều là ví dụ giả định.</p>
    </footer>
  </body>
</html>
~~~

### Vì sao ví dụ này có thể sử dụng ngay?

- `h1`, `h2`, `main`, `nav`, `section` và `figure` giúp tài liệu có **cấu trúc có nghĩa**.
- `blockquote` và `q` diễn đạt hai dạng dẫn lời khác nhau; không dùng CSS làm tín hiệu duy nhất cho lời trích.
- Thuộc tính `cite="#nguon-thong-bao"` hướng đến nguồn, nhưng **người đọc không phải dựa vào thuộc tính ẩn**: họ có liên kết “Bản thông báo sinh hoạt thư viện” để bấm hoặc kích hoạt bằng bàn phím.
- `figcaption` ghi nguồn ngoài khối lời trích; `<cite>` đánh dấu tên tài liệu nguồn.
- Nội dung nguồn nằm dưới `id="nguon-thong-bao"`; vì vậy liên kết nội bộ thật sự có đích, không cần địa chỉ bên ngoài hoặc JavaScript.
- Nếu trình duyệt tải chậm, mất CSS, hoặc JavaScript bị tắt, văn bản và liên kết vẫn hoạt động do trang dùng HTML cơ bản.

**Kiểm tra thủ công:** nhấn Tab để di chuyển qua liên kết “Đến nội dung chính”, hai mục điều hướng và liên kết nguồn; nhấn Enter tại từng liên kết để xem trang cuộn đến đúng vùng. Bạn cũng có thể mở Developer Tools → Elements để đối chiếu phần tử `blockquote`, `q` và các giá trị `cite`.

## 7. Trích dẫn, diễn giải và nhấn mạnh không giống nhau

### 7.1. Lời trích nguyên văn

~~~html
<p>
  Bản thông báo viết:
  <q>chia sẻ một cuốn sách mình yêu thích</q>.
</p>
~~~

Nếu thực sự dẫn nguyên văn, nội dung trong `q` phải khớp với một đoạn tương ứng của nguồn. Người viết cần ghi đủ ngữ cảnh để tránh làm biến đổi ý nghĩa phát biểu.

### 7.2. Diễn giải bằng lời của người viết

~~~html
<p>
  Theo bản thông báo, buổi gặp có phần để mọi người giới thiệu
  những cuốn sách họ yêu thích.
</p>
~~~

Đây là một **câu diễn giải**, không phải phần trích nguyên văn. Không nên dùng `q` hoặc `blockquote` chỉ vì bạn dựa vào một tài liệu khác để viết lại ý. Nếu thông tin dựa trên nguồn ngoài, vẫn cần chỉ rõ nguồn phù hợp với quy tắc biên tập của dự án.

### 7.3. Nhấn mạnh, tiêu đề tài liệu và lời trích

~~~html
<p>
  <strong>Lưu ý:</strong> hãy xem lịch trước khi đến.
</p>

<p>
  Tài liệu được dẫn có tên
  <cite>Bản thông báo sinh hoạt thư viện</cite>.
</p>
~~~

`strong` diễn đạt mức độ quan trọng, `cite` đánh dấu tên tác phẩm, `q` diễn đạt lời trích nội dòng. Dù cả ba có thể được trình bày bằng kiểu chữ khác, chúng **không thay thế được cho nhau**.

### 7.4. Khi nào không cần blockquote hoặc q?

Nếu bạn chỉ viết tên một buổi hội thảo, tên sách, ký hiệu sản phẩm, từ lóng được nhắc đến, hoặc một câu do chính trang đang phát biểu, đừng tự động bao chúng trong `q`. Chọn thẻ phù hợp với ý nghĩa thực tế: `cite` cho tên tác phẩm, `code` cho đoạn mã, `em` cho nhấn giọng, văn bản bình thường cho câu thông báo. Dấu ngoặc kép trong văn viết cũng có nhiều chức năng ngoài trích dẫn, nên **không phải cặp ngoặc kép nào cũng cần thẻ `q`**.

## 8. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao là vấn đề? | Cách khắc phục |
| --- | --- | --- |
| Dùng `blockquote` để thụt lề một đoạn do chính mình viết. | Đánh dấu sai rằng nội dung được trích từ nguồn khác. | Dùng `p`, `div` hoặc phần tử có ngữ nghĩa phù hợp; trình bày thụt lề bằng CSS. |
| Dùng `q` rồi gõ thêm dấu ngoặc kép xung quanh nội dung. | Có thể xuất hiện hai lớp dấu ngoặc. | Để trình duyệt tạo dấu ngoặc cho `q`, kiểm tra trên trình duyệt mục tiêu. |
| Đưa cả `<p>` hoặc `<section>` vào trong `q`. | `q` chỉ cho phép nội dung dạng *phrasing*. | Với phần trích dạng khối, dùng `blockquote`. |
| Đặt tên người vào `blockquote cite="..."`. | Thuộc tính `cite` yêu cầu URL nguồn. | Đưa URL vào thuộc tính; ghi tên người bằng văn bản ở phần chú thích. |
| Cho rằng `cite="https://..."` tự sinh một liên kết. | Thuộc tính không tạo nội dung liên kết hiển thị. | Thêm `<a href="...">Tên nguồn</a>` trong nội dung trang. |
| Dùng `<cite>Người phát biểu</cite>` chỉ cho tên người. | Phần tử `cite` dành cho tên tác phẩm/tài liệu. | Viết tên người như văn bản thường; đánh dấu tên tác phẩm bằng `cite`. |
| Đặt lời bình của người biên tập trong `blockquote`. | Làm người đọc nhầm lời bình là lời từ nguồn. | Đưa bình luận ra ngoài khối trích, hoặc phân biệt rõ bằng cấu trúc thích hợp. |
| Ghi nguồn là URL mẫu, URL không tồn tại hoặc tài liệu không liên quan. | Người đọc không thể kiểm chứng. | Chỉ xuất bản URL nguồn đã kiểm tra, có tên mô tả rõ ràng. |
| Trích thiếu ngữ cảnh hoặc ghép đoạn xa nhau thành một câu liền mạch. | Có thể làm sai ý nguồn. | Đối chiếu nguyên văn, đánh dấu phần lược bỏ và giải thích nếu cần. |
| Chỉ để nguồn trong thuộc tính ẩn mà không có chữ hiển thị. | Người đọc, kể cả người dùng công nghệ hỗ trợ, khó tìm tài liệu gốc. | Ghi rõ nguồn cạnh lời trích bằng văn bản và liên kết khi có URL. |
| Chỉ dựa vào CSS để hiển thị dấu trích hoặc nguồn. | Khi CSS không tải, ngữ nghĩa hoặc thông tin có thể bị mất. | Giữ lời trích và thông tin nguồn trong HTML có cấu trúc. |

## 9. Thực hành tự kiểm tra

### Bài A: chọn đúng phần tử

Với mỗi trường hợp, chọn một trong các cách: `blockquote`, `q`, `cite`, `a`, `p` hoặc phối hợp khi cần. Giải thích lý do:

1. Bạn viết một đoạn văn thuật lại rằng thư viện dự kiến tổ chức hai hoạt động.
2. Bạn cần đưa một phát biểu gồm hai đoạn thành khối riêng, chỉ rõ nó là lời được dẫn từ tài liệu khác.
3. Bạn dẫn lại một cụm ba từ trong chính câu của mình.
4. Bạn chỉ cần viết tên cuốn sách vừa được nhắc tới.
5. Bạn cần cho người đọc mở một tài liệu nguồn trên cùng website.
6. Bạn cần thụt lề một đoạn hướng dẫn do mình tự viết nhưng **không** có lời trích.

### Bài B: sửa HTML không đúng ý nghĩa

Đọc mã dưới đây:

~~~html
<p>Người dẫn chương trình nói: "<q>Hãy đến đúng giờ.</q>"</p>

<blockquote cite="Ban tổ chức">
  <p>Chúng ta cùng thảo luận sau phần giới thiệu.</p>
  <p>Tôi nghĩ lịch này rất hợp lý.</p>
</blockquote>

<p>Nguồn: <cite>Người điều phối</cite></p>
~~~

Giả định “Tôi nghĩ lịch này rất hợp lý” là **ý kiến của người viết trang**, còn câu trích thứ hai lấy từ nguồn nội bộ có `id="nguon-hop"` trong tài liệu. Hãy sửa để:

- Không có dấu ngoặc trích dẫn bị lặp ở câu chứa `q`.
- Thuộc tính `cite` trỏ tới nguồn hợp lệ trong trang.
- Lời bình của tác giả nằm ngoài `blockquote`.
- Thông tin nguồn hiển thị rõ ràng và có liên kết đến `#nguon-hop`; không dùng `cite` để bọc tên người nếu chỉ muốn nói người phát biểu là ai.

### Bài C: mở rộng ví dụ hoàn chỉnh

Từ `index.html` ở mục 6:

1. Thêm một lời trích nội dòng thứ hai, lấy **đúng nguyên văn** cụm “mọi người có thể trao đổi và đặt câu hỏi” từ phần nguồn.
2. Đặt `cite="#nguon-thong-bao"` cho `q` mới.
3. Thêm một câu diễn giải do bạn tự viết và giữ nó bên ngoài `q`/`blockquote`.
4. Dùng Tab và Enter mở liên kết nguồn. Kiểm tra văn bản nguồn thực sự chứa đoạn được trích.
5. Bỏ qua CSS và JavaScript (ví dụ vốn không phụ thuộc các tệp này); xác nhận nội dung chính, thông tin nguồn và liên kết vẫn đọc, sử dụng được.

### Tự đối chiếu

**Bài A:** (1) `p` cho câu diễn giải; (2) `blockquote`, có thể gồm hai `p` và ghi nguồn ở ngoài; (3) `q`; (4) `cite` cho tên tác phẩm; (5) `a href` để mở nguồn, có thể bọc `cite` nếu chữ liên kết là tên tài liệu; (6) `p` hoặc khung trung tính cùng CSS, vì không có lời trích thì không nên dùng `blockquote`.

**Bài B:** Một cách sửa hợp lệ là:

~~~html
<p>Người dẫn chương trình nói: <q>Hãy đến đúng giờ.</q></p>

<figure>
  <blockquote cite="#nguon-hop">
    <p>Chúng ta cùng thảo luận sau phần giới thiệu.</p>
  </blockquote>
  <figcaption>
    Người điều phối, theo
    <a href="#nguon-hop"><cite>Biên bản cuộc họp</cite></a>.
  </figcaption>
</figure>

<p>Tôi nghĩ lịch này rất hợp lý.</p>

<section id="nguon-hop">
  <h2>Biên bản cuộc họp (minh họa)</h2>
  <p>Chúng ta cùng thảo luận sau phần giới thiệu.</p>
</section>
~~~

Trong đoạn sửa, `cite="#nguon-hop"` là một URL tham chiếu thực sự có đích; `<cite>Biên bản cuộc họp</cite>` chứa tên tài liệu, còn tên người nằm trong văn bản của `figcaption`. Tất cả thông tin minh họa này đều là giả định, không phải biên bản có thật.

**Bài C:** Một ví dụ đúng:

~~~html
<p>
  Phần cuối bản thông báo cho biết
  <q cite="#nguon-thong-bao">
    mọi người có thể trao đổi và đặt câu hỏi
  </q>.
</p>
<p>
  Điều này cho thấy buổi sinh hoạt có phần thảo luận chung.
</p>
~~~

Cụm trong `q` phải khớp với nội dung gốc; câu diễn giải phía sau là lời của người viết trang nên dùng `p` bình thường.

## 10. Danh sách tự rà soát

- [ ] `blockquote` chỉ chứa phần **thực sự được trích**, không phải wrapper tạo lề.
- [ ] `q` dùng cho lời trích nội dòng, không tự thêm cặp dấu ngoặc kép bao ngoài.
- [ ] Tôi đặt phần tử dạng khối vào `blockquote`, không lồng `div`/`p` trong `q`.
- [ ] Thuộc tính `cite` trên `blockquote`/`q` là URL nguồn hợp lệ, không phải tên người.
- [ ] Tôi biết `cite` **thuộc tính** khác `cite` **phần tử**: một bên chứa URL, một bên đánh dấu tên tác phẩm.
- [ ] Khi người dùng cần mở nguồn, tôi cung cấp `a href` với nhãn dễ hiểu và đích tồn tại.
- [ ] Phần ghi nguồn hoặc lời bình riêng được phân biệt với lời trích, ví dụ đặt trong `figcaption` ngoài `blockquote`.
- [ ] Tôi đối chiếu lại câu được trích, phần lược bỏ, ngôn ngữ và nguồn trước khi xuất bản.
- [ ] Cấu trúc và thông tin nguồn vẫn dễ đọc nếu CSS/JavaScript không tải; liên kết kiểm tra được bằng bàn phím.

**Ghi nhớ:** `blockquote` và `q` thể hiện **vai trò của lời trích**; thuộc tính `cite` ghi **URL nguồn** ở mức metadata; phần tử `cite` đặt **tên tác phẩm** trong nội dung; còn `a` là đường đi để người đọc **truy cập nguồn**. Kết hợp đúng những phần này giúp tài liệu HTML rõ ràng, có thể kiểm chứng và dễ tiếp cận.
