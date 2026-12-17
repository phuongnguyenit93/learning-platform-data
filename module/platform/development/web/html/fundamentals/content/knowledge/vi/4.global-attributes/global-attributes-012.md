# Gợi ý nhập văn bản bằng autocapitalize và autocorrect theo loại dữ liệu

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Phân biệt ý nghĩa của hai thuộc tính HTML toàn cục `autocapitalize` và `autocorrect`.
- Chọn giá trị phù hợp cho tên người, mô tả, nội dung nhắn tin, mã định danh, ô tìm kiếm và các trường nhập kỹ thuật.
- Hiểu giới hạn của hai thuộc tính khi dùng bàn phím vật lý, bộ gõ tiếng Việt, trình duyệt khác nhau và các kiểu `<input>` đặc biệt.
- Tổ chức biểu mẫu có `<label>`, `name` và `type` phù hợp, vẫn sử dụng được khi CSS hoặc JavaScript tải chậm hoặc không tải.
- Kiểm thử hành vi nhập liệu bằng bàn phím ảo và phân biệt gợi ý nhập với kiểm tra, chuẩn hóa dữ liệu thực sự.

Bài học thuộc chương **Thuộc tính toàn cục** của module **WEB_HTML**. Module tập trung vào tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, từ cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, đa phương tiện đến quá trình trình duyệt phân tích HTML, tạo DOM và tải tài nguyên. Ở đây, ta xét một phần nhỏ nhưng quan trọng của trải nghiệm biểu mẫu: **làm cho bàn phím và cơ chế nhập văn bản hỗ trợ người dùng đúng theo ý nghĩa dữ liệu**.

## 1. Vì sao phải chọn gợi ý nhập theo từng trường?

Cùng là `<input type="text">`, nhưng mục đích sử dụng có thể rất khác nhau:

- **Họ và tên:** người dùng nhập tên riêng; viết hoa chữ cái đầu của các từ có thể hữu ích, nhưng tên thật phải được tôn trọng.
- **Mã đơn hàng:** một ký tự bị tự sửa có thể làm mã trở nên sai hoàn toàn.
- **Tin nhắn:** người dùng thường gõ thành câu, nên viết hoa đầu câu và sửa lỗi gõ có thể hỗ trợ.
- **Từ khóa tìm kiếm:** có thể là tiếng Việt tự nhiên hoặc đoạn mã, từ khóa kỹ thuật; quyết định tự sửa phụ thuộc ngữ cảnh.
- **Email, URL, mật khẩu:** cần cơ chế nhập đúng với dạng dữ liệu, tránh thêm hoa hoặc sửa từ ngoài ý muốn.

Hai thuộc tính hỗ trợ đưa ra các gợi ý này trực tiếp trong HTML:

~~~html
<label for="full-name">Họ và tên</label>
<input
  id="full-name"
  name="fullName"
  type="text"
  autocomplete="name"
  autocapitalize="words"
  autocorrect="off">
~~~

Trình duyệt phân tích thuộc tính khi tạo DOM và trao đổi thông tin với hệ thống nhập liệu, thường là **bàn phím ảo** trên thiết bị di động. Thuộc tính không đòi hỏi JavaScript; nếu CSS không tải, phần tử và nhãn vẫn có ý nghĩa, vẫn có thể nhận dữ liệu.

**Điểm cốt lõi:** `autocapitalize` và `autocorrect` là **hướng dẫn hành vi nhập**, không phải bộ lọc bắt buộc, quy tắc xác thực hay phép biến đổi dữ liệu đã nhập.

## 2. `autocapitalize`: gợi ý cách viết hoa khi gõ

### 2.1. Các giá trị hợp lệ

`autocapitalize` là một thuộc tính HTML toàn cục có tập giá trị xác định (*enumerated attribute*). Nó cho biết phương thức nhập liệu nên đề xuất viết hoa theo cách nào.

| Giá trị | Ý nghĩa | Tình huống thường phù hợp |
| --- | --- | --- |
| `none` | Không tự gợi ý viết hoa. | Tên đăng nhập, từ khóa phân biệt hoa/thường, mã gốc. |
| `off` | Tương đương `none`. | Dùng khi muốn tránh viết hoa tự động. |
| `sentences` | Gợi ý viết hoa ký tự đầu của mỗi câu. | Ghi chú, nhận xét, tin nhắn, phần mô tả. |
| `on` | Tương đương `sentences`. | Khi nhập văn bản dạng câu. |
| `words` | Gợi ý viết hoa ký tự đầu của từng từ. | Một số biểu mẫu nhập tên hoặc tên địa điểm. |
| `characters` | Gợi ý nhập mọi chữ cái dưới dạng chữ hoa. | Mã gồm chữ cái hoa, nếu thật sự có quy ước đó. |

Ví dụ:

~~~html
<label for="comment">Nhận xét của bạn</label>
<textarea
  id="comment"
  name="comment"
  rows="4"
  autocapitalize="sentences"></textarea>

<label for="tag">Thẻ kỹ thuật (giữ nguyên chữ thường)</label>
<input
  id="tag"
  name="tag"
  type="text"
  autocapitalize="none">

<label for="campaign-code">Mã chiến dịch</label>
<input
  id="campaign-code"
  name="campaignCode"
  type="text"
  autocapitalize="characters">
~~~

Ở thiết bị có bàn phím ảo hỗ trợ, `characters` có thể khiến bàn phím ưu tiên nhập chữ hoa. Nhưng người dùng vẫn có thể dán nội dung hoặc nhập theo cách khác. Nếu yêu cầu mã có chữ hoa theo quy tắc nghiệp vụ, ứng dụng phải **kiểm tra hoặc chuẩn hóa riêng**.

### 2.2. Đây là gợi ý, không phải lệnh biến đổi chuỗi

Giả sử người dùng nhập `abc` vào trường `autocapitalize="characters"`:

- Bàn phím ảo có thể gợi ý hoặc tạo chữ hoa khi người dùng đang gõ.
- Khi dùng bàn phím vật lý, thuộc tính thường **không thay đổi** các phím được nhập.
- Văn bản được **dán** từ clipboard không được bảo đảm chuyển thành chữ hoa.
- Trình duyệt, bộ gõ và cài đặt người dùng có thể ưu tiên hành vi khác.
- Thuộc tính không chuyển một giá trị đã có sẵn trong `value` sang dạng viết hoa.

Vì vậy, đừng kết luận rằng ô nhập có `autocapitalize="characters"` thì dữ liệu máy chủ nhận được chắc chắn là chữ hoa. Tương tự, `autocapitalize="words"` không bảo đảm mọi tên người đều được chuẩn hóa theo quy tắc tiếng Việt.

Khi **không khai báo `autocapitalize`**, trình duyệt và phương thức nhập liệu tự quyết định hành vi mặc định. Không nên dựa vào một mặc định chung cho mọi trình duyệt.

### 2.3. Khi nào không nên viết hoa tự động?

Một vài trường hợp rất dễ gây khó chịu hoặc nhập sai dữ liệu:

- Tên người có cách viết riêng, chữ viết tắt hoặc ký tự không theo mẫu viết hoa từng từ: `McDonald`, `iPhone` hoặc tên mà chủ sở hữu cố tình dùng chữ thường.
- Từ khóa lập trình, đường dẫn, mã định danh, định danh tài khoản mà chữ hoa và chữ thường có thể mang nghĩa khác nhau.
- Đầu vào phục vụ tìm kiếm chính xác, đoạn mã hoặc ký hiệu chuyên môn.
- Ngôn ngữ có quy tắc viết hoa khác với các ngôn ngữ thường được bàn phím ảo tối ưu.

Gợi ý `words` có thể thuận tiện cho tên người, nhưng nếu biểu mẫu thường nhận tên nhiều ngôn ngữ hoặc dữ liệu cần giữ chính xác, hãy cân nhắc `none` và để người dùng tự chọn chữ hoa.

## 3. `autocorrect`: cho phép hoặc ngăn sửa lỗi tự động

### 3.1. Các giá trị hợp lệ

`autocorrect` là thuộc tính toàn cục điều khiển việc trình duyệt hoặc phương thức nhập liệu **được phép** tự sửa lỗi chính tả, đôi khi cả dấu câu, trong khi người dùng nhập văn bản.

| Giá trị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `on` | Cho phép phương thức nhập tự sửa nếu thiết bị có hỗ trợ. | Đoạn mô tả, lời nhắn thông thường. |
| `off` | Yêu cầu không tự sửa văn bản đang được nhập. | Mã sản phẩm, biệt danh, lệnh kỹ thuật. |
| `""` (giá trị rỗng) | Được hiểu là bật `on` theo HTML Standard. | Không cần dùng vì `on` rõ nghĩa hơn. |

~~~html
<label for="message">Lời nhắn</label>
<textarea
  id="message"
  name="message"
  autocorrect="on"
  autocapitalize="sentences"></textarea>

<label for="product-sku">Mã SKU</label>
<input
  id="product-sku"
  name="sku"
  type="text"
  autocorrect="off"
  autocapitalize="none">
~~~

`autocorrect="on"` **không buộc** trình duyệt phải sửa một từ cụ thể. Bộ từ điển, ngôn ngữ, phần mềm bàn phím và lựa chọn cá nhân quyết định cơ chế thực tế. Đặc biệt với tiếng Việt, bộ gõ dấu, phương thức nhập và từ điển của hệ điều hành có thể ảnh hưởng kết quả khác nhau.

Theo mô hình HTML hiện hành, trạng thái mặc định của `autocorrect` đối với vùng nhập có thể chỉnh sửa là **`on`** nếu không có giá trị khác được áp dụng. Tuy nhiên, hành vi tự sửa thực tế chỉ xuất hiện khi môi trường người dùng có tính năng tương ứng.

### 3.2. `autocorrect` không giống `spellcheck`

Hai thuộc tính thường bị nhầm lẫn:

~~~html
<label for="description">Mô tả</label>
<textarea
  id="description"
  name="description"
  spellcheck="true"
  autocorrect="off"></textarea>
~~~

- `spellcheck="true"` cho phép kiểm tra lỗi chính tả/ngữ pháp theo cách trình duyệt hỗ trợ, ví dụ gạch chân từ bị nghi ngờ sai.
- `autocorrect="off"` ngăn việc **tự sửa** văn bản trong khi nhập.
- Người dùng có thể được **gợi ý lỗi** nhưng vẫn giữ toàn quyền quyết định có sửa hay không.

Ngược lại, `spellcheck="false"` không nên được xem là cách thay thế hoàn toàn cho `autocorrect="off"`. Hai thuộc tính biểu đạt hai ý định khác nhau.

### 3.3. Đừng nhầm với `autocomplete` và `inputmode`

| Thuộc tính | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| `autocapitalize` | Nên gợi ý chữ hoa khi gõ như thế nào? | `words`, `sentences` |
| `autocorrect` | Có cho phép tự sửa lỗi nhập hay không? | `on`, `off` |
| `spellcheck` | Có kiểm tra và đánh dấu lỗi chính tả/ngữ pháp không? | `true`, `false` |
| `autocomplete` | Trình duyệt có thể giúp điền dữ liệu đã biết nào? | `name`, `email`, `street-address` |
| `inputmode` | Nên hiển thị kiểu bàn phím ảo nào? | `text`, `numeric`, `search` |
| `type` trên `<input>` | Trường nhập có loại và ngữ nghĩa gì? | `text`, `email`, `url`, `password` |

Ví dụ, `autocomplete="name"` là gợi ý điền họ tên đã lưu; nó **không** quy định viết hoa. `inputmode="numeric"` gợi ý bàn phím số; nó **không** xác minh người dùng chỉ nhập số.

## 4. Chọn giá trị dựa trên ngữ nghĩa dữ liệu

Không có cặp thuộc tính tốt nhất cho mọi trường. Bảng sau là **định hướng thiết kế**, không phải quy tắc cứng áp dụng bất kể ngôn ngữ và người dùng.

| Loại dữ liệu | Phần tử/kiểu nên ưu tiên | `autocapitalize` | `autocorrect` | Lý do |
| --- | --- | --- | --- | --- |
| Họ và tên | `<input type="text">` | `words` hoặc `none` | `off` | Có thể hỗ trợ viết hoa tên, nhưng tránh sửa sai tên riêng. |
| Ghi chú, nhận xét | `<textarea>` | `sentences` | `on` | Văn bản dạng câu, có thể hưởng lợi từ hỗ trợ viết và sửa lỗi. |
| Tin nhắn tự nhiên | `<textarea>` | `sentences` | `on` | Phù hợp với nội dung tự do, nếu người dùng muốn. |
| Biệt danh, username | `<input type="text">` | `none` | `off` | Giữ chính xác chuỗi định danh được chọn. |
| Mã SKU, mã vận đơn | `<input type="text">` | `none` hoặc `characters` | `off` | Ngăn sửa từ; chỉ chọn `characters` khi quy ước mã dùng chữ hoa. |
| Mã khuyến mại chữ hoa | `<input type="text">` | `characters` | `off` | Giúp nhập thuận tiện; máy chủ vẫn phải kiểm tra/chuẩn hóa nếu cần. |
| Truy vấn tìm kiếm tự nhiên | `<input type="search">` | `none` hoặc `sentences` | `on` theo ngữ cảnh | Tìm câu tự nhiên khác với tìm mã kỹ thuật. |
| Tìm từ khóa kỹ thuật | `<input type="search">` | `none` | `off` | Tránh tự sửa tên API, lệnh và chuỗi đặc biệt. |
| Email | `<input type="email">` | Không cần | Không cần | Kiểu `email` tự loại trừ tự viết hoa và tự sửa theo chuẩn. |
| Địa chỉ website | `<input type="url">` | Không cần | Không cần | Kiểu `url` tự loại trừ hai hành vi. |
| Mật khẩu | `<input type="password">` | Không cần | Không cần | Kiểu `password` tự loại trừ hai hành vi. |

Với **địa chỉ nhận hàng**, có thể chọn `autocapitalize="words"` và `autocorrect="off"` để giảm nguy cơ sửa sai tên đường hoặc địa danh. Tuy nhiên, địa chỉ có nhiều kiểu viết, nên cần kiểm thử với người dùng và không tự ý thay đổi cách viết họ nhập. Với **số điện thoại**, ưu tiên `type="tel"` để có bàn phím phù hợp; tự viết hoa không mang ý nghĩa thực tế.

### Tình huống tiếng Việt cần chú ý

- Tên riêng có dấu, cách viết hoa đặc thù hoặc chữ viết tắt; `words` không thể thay thế người dùng xác nhận tên đúng.
- Tự sửa theo từ điển khác ngôn ngữ có thể đổi một địa danh, họ tên hoặc thuật ngữ kỹ thuật thành từ không mong muốn.
- Bộ gõ tiếng Việt dùng Telex/VNI và bàn phím ảo có thể xử lý tổ hợp phím, dấu và việc viết hoa khác nhau.
- Có thể khai báo ngôn ngữ tài liệu bằng `<html lang="vi">` và ngôn ngữ vùng nhập khi cần bằng `lang="vi"`. Điều này giúp công nghệ hỗ trợ và một số cơ chế xử lý ngôn ngữ, nhưng **không bảo đảm** một từ điển hoặc bộ gõ cụ thể được sử dụng.

Nếu không có dữ liệu sử dụng đáng tin cậy, lựa chọn an toàn thường là **không can thiệp mạnh vào mã, tên riêng và chuỗi kỹ thuật**, đồng thời cho phép hỗ trợ nhập ở những vùng văn bản tự do.

## 5. Ví dụ hoàn chỉnh: biểu mẫu nhiều loại dữ liệu

Biểu mẫu sau có cấu trúc HTML ngữ nghĩa. Các thuộc tính nhập được chọn riêng cho từng trường để thể hiện đúng ý định.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký hỗ trợ sản phẩm</title>
  </head>
  <body>
    <main>
      <h1>Đăng ký hỗ trợ sản phẩm</h1>
      <p>
        Vui lòng nhập chính xác mã sản phẩm và thông tin liên hệ.
        Bạn có thể kiểm tra lại nội dung trước khi gửi.
      </p>

      <form action="/ho-tro" method="post">
        <fieldset>
          <legend>Thông tin liên hệ</legend>

          <p>
            <label for="contact-name">Họ và tên</label>
            <input
              id="contact-name"
              name="contactName"
              type="text"
              autocomplete="name"
              autocapitalize="words"
              autocorrect="off"
              required>
          </p>

          <p>
            <label for="contact-email">Email</label>
            <input
              id="contact-email"
              name="contactEmail"
              type="email"
              autocomplete="email"
              required>
          </p>
        </fieldset>

        <fieldset>
          <legend>Thông tin cần hỗ trợ</legend>

          <p>
            <label for="sku">Mã sản phẩm</label>
            <input
              id="sku"
              name="sku"
              type="text"
              autocapitalize="characters"
              autocorrect="off"
              spellcheck="false"
              aria-describedby="sku-help"
              required>
            <small id="sku-help">
              Ví dụ: AB12-CD34. Hãy giữ nguyên chữ và số trên nhãn.
            </small>
          </p>

          <p>
            <label for="issue">Mô tả vấn đề</label>
            <textarea
              id="issue"
              name="issue"
              rows="5"
              autocapitalize="sentences"
              autocorrect="on"
              spellcheck="true"
              required></textarea>
          </p>
        </fieldset>

        <button type="submit">Gửi yêu cầu</button>
      </form>
    </main>
  </body>
</html>
~~~

**Vì sao ví dụ này hợp lý?**

1. `<main>`, `<h1>`, `<fieldset>` và `<legend>` thể hiện cấu trúc nội dung, giúp các nhóm trường dễ hiểu hơn.
2. Mỗi điều khiển có `<label for>` liên kết với `id`. Người dùng có thể bấm vào nhãn; công nghệ hỗ trợ có tên truy cập cho điều khiển.
3. `name` định danh dữ liệu khi gửi biểu mẫu; `id` chủ yếu phục vụ liên kết nhãn và tham chiếu trong tài liệu. Hai thuộc tính có vai trò khác nhau.
4. `type="email"` chọn loại dữ liệu phù hợp và được trình duyệt hỗ trợ kiểm tra cú pháp cơ bản; không cần thêm `autocapitalize="none"` hay `autocorrect="off"` để thay đổi quy tắc riêng của kiểu email.
5. Mã sản phẩm dùng `autocorrect="off"` để hạn chế việc thay chữ bất ngờ. `autocapitalize="characters"` chỉ là gợi ý cho mã chữ hoa, **không xác minh** mẫu `AB12-CD34`.
6. Trường mô tả là văn bản dài nên dùng `<textarea>`, cho phép gợi ý viết hoa đầu câu và tự sửa chính tả nếu phương thức nhập hỗ trợ.
7. `aria-describedby` nối trường mã với phần hướng dẫn, giúp người dùng công nghệ hỗ trợ nhận được yêu cầu nhập.
8. Biểu mẫu vẫn có thể được trình duyệt gửi đi khi **không có JavaScript**. Đường dẫn `POST /ho-tro` chỉ là ví dụ; hệ thống thực tế phải triển khai máy chủ để nhận, kiểm tra và xử lý dữ liệu.

Không nên bổ sung JavaScript chỉ để viết hoa từng ký tự mỗi khi người dùng gõ nếu mục tiêu chỉ là **gợi ý trải nghiệm nhập liệu**. Những hàm tự sửa chuỗi trên sự kiện `input` có thể gây khó khăn cho bộ gõ dấu, vị trí con trỏ, thao tác hoàn tác và người dùng công nghệ hỗ trợ.

Nếu nghiệp vụ yêu cầu mã sản phẩm đúng một định dạng, hãy hướng dẫn rõ ràng trong HTML và xác minh dữ liệu ở nơi nhận biểu mẫu. Có thể thêm kiểm tra phía máy khách để phản hồi sớm, nhưng không dựa vào gợi ý bàn phím làm lớp bảo đảm.

## 6. Phạm vi áp dụng và hành vi kế thừa

### 6.1. Không phải phần tử nào cũng có nội dung nhập được

`autocapitalize` và `autocorrect` thuộc nhóm **thuộc tính toàn cục**, tức có thể xuất hiện trong cú pháp trên nhiều phần tử HTML. Tuy nhiên, hành vi hữu ích của chúng tập trung vào những nơi người dùng **thực sự nhập hoặc sửa văn bản**:

- `<input>` có kiểu cho phép nhập văn bản;
- `<textarea>`;
- vùng chỉnh sửa với `contenteditable`.

Đặt `autocorrect="off"` trên một đoạn văn tĩnh không tự biến đoạn văn thành ô nhập, cũng không làm nội dung hiển thị thay đổi.

Ba kiểu `<input type="email">`, `<input type="url">` và `<input type="password">` là ngoại lệ quan trọng: theo HTML Standard, chúng **không bật tự viết hoa hoặc tự sửa**, ngay cả khi gắn thuộc tính yêu cầu bật. Hãy chọn `type` đúng trước tiên.

### 6.2. Có thể đặt trên `<form>`

HTML cho phép đặt các gợi ý trên `<form>` để ảnh hưởng đến trạng thái mặc định của các điều khiển biểu mẫu liên quan:

~~~html
<form action="/gui-phan-hoi" method="post" autocorrect="off">
  <label for="search-code">Mã tra cứu</label>
  <input
    id="search-code"
    name="code"
    type="search"
    autocapitalize="none">

  <label for="feedback">Phản hồi bằng lời</label>
  <textarea
    id="feedback"
    name="feedback"
    autocapitalize="sentences"
    autocorrect="on"></textarea>

  <button type="submit">Gửi</button>
</form>
~~~

Trong ví dụ này, `autocorrect="off"` ở biểu mẫu cung cấp mặc định cho trường không khai báo riêng; `autocorrect="on"` trên `<textarea>` nêu rõ ngoại lệ. Quy tắc kế thừa và độ hỗ trợ `autocapitalize` có thể phức tạp theo cách điều khiển gắn với biểu mẫu. Để bài học dễ kiểm tra, **đặt `autocapitalize` trực tiếp trên từng trường khi các trường cần hành vi khác nhau**, rồi thử trên thiết bị mục tiêu.

Với vùng `contenteditable`, hãy gắn ý định lên **phần tử thực sự là vùng chỉnh sửa**. Ví dụ nhỏ:

~~~html
<div
  contenteditable="true"
  role="textbox"
  aria-label="Ghi chú ngắn"
  aria-multiline="true"
  autocapitalize="sentences"
  autocorrect="on">
</div>
~~~

Ví dụ cho thấy nơi hai thuộc tính có thể áp dụng. Tuy nhiên, `contenteditable` không tự cung cấp đầy đủ cơ chế gửi biểu mẫu, quản lý giá trị, thông báo lỗi hay tương tác truy cập như `<textarea>`. Với ghi chú văn bản thông thường trong biểu mẫu, **ưu tiên `<textarea>`**.

## 7. Kiểm thử đúng cách: thiết bị, bộ gõ và tình huống lỗi

Nếu chỉ chạy thử trên máy tính với bàn phím vật lý, bạn có thể kết luận sai rằng `autocapitalize` vô tác dụng. Hãy kiểm tra nơi nó được thiết kế để phát huy tác dụng.

### 7.1. Các bước thử nghiệm

1. Mở trang có các trường `autocapitalize="none"`, `"sentences"`, `"words"`, `"characters"` trên điện thoại hoặc trình giả lập hỗ trợ bàn phím ảo.
2. Nhập cùng một văn bản vào từng trường bằng **bàn phím ảo**, quan sát chế độ chữ hoa được gợi ý.
3. Thử nhập bằng **bàn phím vật lý** hoặc dán chuỗi đã chuẩn bị. Kiểm tra xem ký tự có giữ nguyên không.
4. So sánh hai trường `autocorrect="on"` và `"off"`, sử dụng từ mà từ điển đang dùng thường tự sửa. Kết quả có thể khác nhau theo hệ điều hành, ngôn ngữ và cài đặt.
5. Thử chuyển bàn phím sang tiếng Việt, gõ dấu bằng phương thức phổ biến trên thiết bị và kiểm tra xem có lỗi ngoài ý muốn với tên riêng hoặc thuật ngữ.
6. Thử các trường `type="email"`, `type="url"` và `type="password"` để xác nhận rằng trải nghiệm nhập tương ứng không bị áp quy tắc tự viết hoa/sửa từ.
7. Tắt hoặc chặn JavaScript tùy trường hợp, làm chậm mạng, rồi kiểm tra nhãn, hướng dẫn và khả năng gửi biểu mẫu HTML còn hoạt động.

Quan sát cả **giá trị cuối cùng** gửi đi hoặc đọc từ `value`, vì không phải bàn phím nào cũng biểu hiện gợi ý giống nhau. Khi kiểm tra tương tác bằng bàn phím, dùng phím Tab để chuyển trường và xác nhận nhãn hướng dẫn vẫn rõ ràng.

### 7.2. Bảng kiểm thiết kế

| Câu hỏi kiểm tra | Kết quả mong muốn |
| --- | --- |
| Trường này là tên riêng, văn bản thường hay mã chính xác? | Thuộc tính được chọn theo ngữ nghĩa dữ liệu. |
| Người dùng có được sửa chữ hoa và từ bị gợi ý sai? | Người dùng giữ quyền kiểm soát nội dung. |
| Dán dữ liệu hoặc dùng bàn phím vật lý có hoạt động? | Không phụ thuộc hành vi tự sửa/viết hoa. |
| Có dùng `type` và `autocomplete` đúng nghĩa? | Bàn phím, kiểm tra cú pháp và hỗ trợ điền biểu mẫu phù hợp. |
| Nhãn và hướng dẫn đọc được khi thiếu CSS/JS? | HTML giữ đầy đủ ý nghĩa và thao tác cơ bản. |
| Máy chủ có kiểm tra giá trị cần thiết? | Quy tắc nghiệp vụ được thực thi độc lập với gợi ý nhập liệu. |

**Về tương thích:** hai thuộc tính được đặc tả trong HTML Standard, nhưng khả năng triển khai không đồng nhất ở mọi phiên bản trình duyệt, bàn phím ảo hoặc phương thức nhập. `autocapitalize` đặc biệt phụ thuộc môi trường nhập; `autocorrect` cũng phụ thuộc từ điển và tùy chọn của người dùng. Thiết kế nên hoạt động đúng ngay cả khi gợi ý bị bỏ qua.

## 8. Sai lầm thường gặp

**Sai lầm 1 — Coi `autocapitalize="characters"` như một hàm chuyển toàn bộ chuỗi thành chữ hoa.** Nó là gợi ý trong lúc nhập, không thay đổi chắc chắn giá trị đã tồn tại hoặc nội dung được dán.

**Sai lầm 2 — Dùng `autocorrect="on"` để bảo đảm không có lỗi chính tả.** Trình duyệt được phép tự sửa, nhưng không có cam kết sẽ sửa đúng hay sửa mọi lỗi.

**Sai lầm 3 — Chọn `autocorrect="on"` cho mọi trường.** Mã định danh, tên tài khoản, thuật ngữ lập trình và tên riêng có thể bị sửa thành dữ liệu sai.

**Sai lầm 4 — Nhầm `autocorrect` với `spellcheck`.** Một thuộc tính điều khiển tự sửa khi nhập; thuộc tính kia điều khiển kiểm tra và gợi ý lỗi chính tả/ngữ pháp.

**Sai lầm 5 — Thêm `autocapitalize` cho `<input type="email">` rồi mong bàn phím tự viết hoa.** Kiểu email, URL và mật khẩu có quy tắc riêng, không bật hai hành vi này.

**Sai lầm 6 — Thay `<label>` bằng placeholder.** `placeholder` chỉ là gợi ý ngắn và biến mất khi gõ; nhãn vẫn cần thiết để biểu mẫu dễ sử dụng và dễ tiếp cận.

**Sai lầm 7 — Thay việc xác thực trên máy chủ bằng thuộc tính gợi ý nhập.** Mã, định danh và giá trị quan trọng phải được kiểm tra theo quy tắc nghiệp vụ tại nơi xử lý dữ liệu.

## 9. Thực hành và tự đối chiếu

### Bài 1 — Chọn thuộc tính cho biểu mẫu

Bạn đang thiết kế biểu mẫu phản hồi gồm bốn trường:

1. Họ tên đầy đủ, có thể có dấu và cách viết riêng.
2. Mã truy cập dạng chữ và số, phân biệt chữ hoa với chữ thường.
3. Nội dung phản hồi dài nhiều câu bằng tiếng Việt.
4. Địa chỉ email.

Hãy chọn `type`/phần tử và cặp `autocapitalize`, `autocorrect` phù hợp với từng trường. Giải thích vì sao không thể dùng chung một cặp cho cả biểu mẫu.

### Bài 2 — Phân tích lỗi hiểu nhầm

Một lập trình viên viết:

~~~html
<label for="ticket-code">Mã vé (phải là chữ hoa)</label>
<input
  id="ticket-code"
  name="ticketCode"
  type="text"
  autocapitalize="characters"
  autocorrect="off">
~~~

Lập trình viên kết luận: “Mọi mã vé gửi lên máy chủ đều là chữ hoa”. Hãy chỉ ra các tình huống khiến kết luận sai và nêu nơi cần thực thi quy tắc “mã phải là chữ hoa”.

### Bài 3 — So sánh hành vi

Thử hai ô sau trên một điện thoại:

~~~html
<label for="natural">Viết lời nhắn</label>
<input
  id="natural"
  name="natural"
  type="text"
  autocapitalize="sentences"
  autocorrect="on">

<label for="exact">Nhập chuỗi kỹ thuật</label>
<input
  id="exact"
  name="exact"
  type="text"
  autocapitalize="none"
  autocorrect="off">
~~~

Thử dùng bàn phím ảo, bộ gõ tiếng Việt, nhập một từ thường bị sửa, rồi dán một chuỗi. Ghi nhận thực tế, giải thích lý do có thể khác nhau giữa thiết bị.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Họ tên: `type="text"`, `autocorrect="off"`, `autocapitalize="words"` hoặc `"none"` tùy đối tượng; mã truy cập: `type="text"`, `autocapitalize="none"`, `autocorrect="off"`; phản hồi: `<textarea>`, `autocapitalize="sentences"`, `autocorrect="on"`; email: `type="email"`, không cần hai gợi ý. Quan trọng nhất là nêu được mục tiêu của từng trường.
- **Bài 2:** Bàn phím vật lý, thao tác dán, thiết bị không hỗ trợ hoặc người dùng ghi đè đều có thể giữ chữ thường. Cần kiểm tra/chuẩn hóa theo quy tắc chính thức ở máy chủ; JavaScript phía khách chỉ là hỗ trợ bổ sung.
- **Bài 3:** Ô lời nhắn có thể gợi ý chữ hoa đầu câu và sửa lỗi; ô kỹ thuật được yêu cầu không tự viết hoa/sửa từ. Không thể suy ra một kết quả tuyệt đối vì bộ gõ, thiết bị, phiên bản trình duyệt và lựa chọn người dùng khác nhau.

</details>

## Ghi nhớ

`autocapitalize` trả lời câu hỏi **“nên gợi ý viết hoa thế nào khi nhập?”**, còn `autocorrect` trả lời **“có được tự sửa lỗi nhập hay không?”**. Cả hai mang tính gợi ý cho trình duyệt và phương thức nhập. Hãy chọn theo **ý nghĩa dữ liệu**, kiểm tra trên thiết bị thực tế, giữ nguyên quyền kiểm soát của người dùng và luôn xác thực quy tắc nghiệp vụ độc lập với hành vi bàn phím.

## Tài liệu tham khảo

- [HTML Standard — Autocapitalization và Autocorrection (WHATWG)](https://html.spec.whatwg.org/multipage/interaction.html)
- [MDN — autocapitalize HTML global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/autocapitalize)
- [MDN — autocorrect HTML global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/autocorrect)
- [MDN — autocomplete HTML attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/autocomplete)

