# Ảnh hưởng của dirname và wrap đến chiều chữ và xuống dòng trong dữ liệu gửi

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

1. Phân biệt **chiều văn bản** (trái sang phải hoặc phải sang trái), **hướng trình bày** trên màn hình và **giá trị dữ liệu** thực sự được gửi từ biểu mẫu.
2. Sử dụng thuộc tính `dirname` trên các điều khiển phù hợp để gửi **một cặp tên–giá trị bổ sung** mô tả chiều chữ của nội dung đã nhập.
3. Giải thích mối quan hệ giữa `dir="ltr"`, `dir="rtl"`, `dir="auto"` và `dirname="..."`, cũng như ý nghĩa hai giá trị `ltr`/`rtl` ở phía máy chủ.
4. Phân biệt `wrap="soft"` và `wrap="hard"` trên `<textarea>`; nhận ra sự khác nhau giữa **dòng nhìn thấy do tự ngắt khi hiển thị** và **ký tự xuống dòng nằm trong dữ liệu gửi**.
5. Hiểu vì sao `cols` quan trọng với `wrap="hard"`, nhưng CSS thay đổi chiều rộng hiển thị **không đồng nghĩa** thay đổi quy tắc gửi dữ liệu.
6. Kiểm tra các trường dữ liệu, định dạng xuống dòng và trạng thái lỗi bằng `FormData`, DevTools/Network và một trang HTML tự chứa.
7. Thiết kế biểu mẫu có nhãn rõ ràng, nội dung dự phòng và xử lý phía server đúng khi người dùng nhập tiếng Việt, tiếng Anh, tiếng Ả Rập, tiếng Hebrew hoặc nội dung pha trộn.

Đây là bài của chương **Thiết kế dữ liệu nhập** trong module **WEB_HTML**. Mục tiêu chung của module là tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận và hiểu cách trình duyệt phân tích HTML, tạo DOM, tải tài nguyên. Với biểu mẫu, điều quan trọng không chỉ là ô nhập nhìn đúng trên giao diện: **dữ liệu được gửi lên máy chủ cũng phải giữ được ý nghĩa** khi văn bản có chiều phải–trái hoặc nhiều dòng.

## 1. Vì sao chiều chữ và xuống dòng là hai vấn đề khác nhau?

Hãy tưởng tượng một trang tiếp nhận phản hồi của người học quốc tế:

- Người học A nhập: “Mình đã học xong bài HTML”.
- Người học B nhập một câu tiếng Ả Rập, ví dụ “مرحبا بكم”.
- Người học C nhập đoạn văn có cả tiếng Việt lẫn tiếng Ả Rập.
- Người học D nhập ghi chú dài; ô nhập tự ngắt thành nhiều dòng do cửa sổ nhỏ.

Các câu hỏi cần xử lý **khác nhau**:

| Câu hỏi | Thuộc nhóm nào? | HTML liên quan |
| --- | --- | --- |
| Đoạn văn đang đọc chủ yếu từ trái sang phải hay phải sang trái? | Chiều văn bản | `dir`, `dirname` |
| Có cần gửi chiều chữ để server hiển thị lại đúng không? | Dữ liệu bổ sung của form | `dirname` |
| Người dùng đã **nhấn Enter** để xuống dòng ở đâu? | Nội dung do người dùng nhập | Giá trị `<textarea>` |
| Vì ô hẹp nên trình duyệt **tự xuống dòng để hiển thị** ở đâu? | Trình bày trên màn hình | Bố cục, CSS, `wrap` |
| Khi submit, có tự thêm ngắt dòng theo độ rộng quy định không? | Chuẩn bị dữ liệu gửi | `wrap="soft"` / `wrap="hard"` |

**Không nhầm:** `dirname` không tạo dòng mới, và `wrap` không quyết định văn bản là `ltr` hay `rtl`. Hai thuộc tính giải quyết hai nhu cầu độc lập.

### Ba lớp cần nhớ

~~~text
Người dùng nhập văn bản
       │
       ├─ Nội dung ký tự: chữ, số, dấu câu, Enter
       │
       ├─ Chiều trình bày: trái→phải / phải→trái
       │          └─ dirname có thể gửi thêm ltr hoặc rtl
       │
       └─ Ngắt dòng hiển thị do ô hẹp
                  └─ wrap=soft: không thêm ngắt dòng tự động vào dữ liệu
                  └─ wrap=hard: thêm ngắt dòng theo quy tắc hard wrap
~~~

Nhìn vào màn hình thôi **không luôn đủ** để kết luận dữ liệu gửi có bao nhiêu ký tự xuống dòng hoặc server đã nhận thông tin chiều chữ hay chưa.

## 2. Nền tảng: `dir` và chiều văn bản trong HTML

Văn bản tiếng Việt và tiếng Anh thường đọc từ **trái sang phải** (left-to-right, viết tắt là **LTR**). Một số ngôn ngữ như tiếng Ả Rập và tiếng Hebrew thường đọc từ **phải sang trái** (right-to-left, **RTL**).

Thuộc tính toàn cục `dir` cho phép mô tả chiều cơ sở của nội dung:

~~~html
<p dir="ltr">Học HTML từ những ví dụ cơ bản.</p>
<p dir="rtl" lang="ar">مرحبا بكم</p>
~~~

Ba giá trị `dir` thường gặp:

| Giá trị | Ý nghĩa |
| --- | --- |
| `dir="ltr"` | Chỉ định chiều cơ sở trái sang phải. |
| `dir="rtl"` | Chỉ định chiều cơ sở phải sang trái. |
| `dir="auto"` | Để trình duyệt xác định chiều từ nội dung theo thuật toán tự động. |

`dir` tác động đến cách văn bản được trình bày và xử lý theo cơ chế văn bản hai chiều (bidirectional text). Nó **không dịch** tiếng Ả Rập sang tiếng Việt, không đảo ngược thứ tự lưu trữ ký tự và không tự gửi thêm một trường dữ liệu đến server.

### `lang` không thay thế `dir`

~~~html
<p lang="ar" dir="rtl">مرحبا بكم</p>
~~~

Hai thuộc tính mang hai loại thông tin:

- `lang="ar"` xác định ngôn ngữ nội dung.
- `dir="rtl"` xác định chiều cơ sở khi trình bày.

Một đoạn nội dung hỗn hợp có thể cần cả hai. Đừng giả định mọi chuỗi có ngôn ngữ được đánh dấu `ar` chắc chắn có cùng cách bố trí mọi ký tự; số, tên riêng, URL và từ tiếng Anh vẫn có quy tắc hiển thị riêng trong văn bản hai chiều.

### `dir="auto"` cho dữ liệu do người dùng tự nhập

Với ô nhập mà bạn chưa biết ngôn ngữ người dùng sẽ dùng, `dir="auto"` thường hữu ích:

~~~html
<label for="comment">Lời nhắn</label>
<textarea id="comment" name="comment" dir="auto"></textarea>
~~~

Khi giá trị có ký tự chữ mạnh đầu tiên theo quy tắc Unicode là chữ LTR, trình duyệt thường chọn chiều LTR; nếu là ký tự chữ mạnh RTL, nó có thể chọn RTL. Các ký tự như khoảng trắng, dấu câu và chữ số ở đầu **không luôn đủ để xác định chiều**.

Ví dụ minh họa:

| Giá trị người dùng nhập | Chiều cơ sở dự kiến với `dir="auto"` |
| --- | --- |
| `Xin chào` | LTR |
| `Welcome to HTML` | LTR |
| `مرحبا بكم` | RTL |
| `שלום` | RTL |
| `123 ... Xin chào` | Thường LTR do chữ mạnh đầu tiên là chữ LTR |
| `123 ... مرحبا` | Thường RTL do chữ mạnh đầu tiên là chữ RTL |

Đây là minh họa về **chiều cơ sở**, không phải bảo đảm cách đặt mọi dấu câu hoặc đoạn pha trộn sẽ giống nhau ở mọi trình duyệt, phông chữ và cấu hình. Luôn thử với nội dung thực tế của người dùng mục tiêu.

## 3. `dirname` là gì?

`dirname` là thuộc tính cho phép trình duyệt **gửi kèm thông tin về chiều văn bản của một điều khiển** dưới dạng cặp tên–giá trị bổ sung trong dữ liệu form.

Ví dụ tối thiểu:

~~~html
<form action="/feedback" method="post">
  <label for="message">Nội dung phản hồi</label>
  <textarea
    id="message"
    name="message"
    dir="auto"
    dirname="message.dir"></textarea>

  <button type="submit">Gửi phản hồi</button>
</form>
~~~

Khi submit theo quy trình thông thường, nếu người dùng nhập:

~~~text
مرحبا بكم
~~~

trình duyệt có thể tạo dữ liệu tương đương về **ý nghĩa** với:

~~~text
message     = مرحبا بكم
message.dir = rtl
~~~

Nếu người dùng nhập “Xin chào”, trường `message.dir` thường có giá trị `ltr` khi chiều cơ sở được xác định là LTR.

### Tại sao có hai tên trường?

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| `name` | `name="message"` | Tên trường chứa **nội dung người dùng nhập**. |
| `dirname` | `dirname="message.dir"` | Tên trường **bổ sung** chứa chiều chữ. |
| `dir` | `dir="auto"` | Hướng dẫn trình duyệt xác định/hiển thị chiều văn bản. |

Giá trị của `dirname` không phải `ltr` hoặc `rtl`. Nó là **tên trường** mà trình duyệt sẽ dùng để gửi một trong hai giá trị đó.

~~~html
<!-- Đúng: dirname là tên của trường thông tin chiều chữ -->
<textarea name="message" dirname="message.dir" dir="auto"></textarea>

<!-- Dễ nhầm: đặt tên trường bổ sung là "rtl" không tự ép chiều RTL -->
<textarea name="message" dirname="rtl" dir="auto"></textarea>
~~~

Đoạn thứ hai có thể tạo một trường **tên là `rtl`**, không phải “yêu cầu chiều RTL”. Muốn chỉ định chiều, dùng `dir="rtl"` trên điều khiển; muốn gửi thêm chiều đó, đặt `dirname` thành **tên trường hợp lý** như `message.dir`.

### `dirname` không tự tạo trường nhập nhìn thấy

Trang vẫn chỉ có một ô textarea. Trường `message.dir` là **dữ liệu bổ sung khi xây dựng form submission**, không phải một `<input>` mới trong DOM và không xuất hiện như một điều khiển mà người dùng đi tới bằng Tab.

Bạn cũng không cần tạo thủ công:

~~~html
<!-- Thường không cần nếu dirname đã đáp ứng yêu cầu -->
<input type="hidden" name="message.dir" value="ltr">
~~~

Một ô hidden với giá trị cố định có thể gửi **chiều sai** khi nội dung thật là RTL, đồng thời dẫn đến các khóa trùng tên nếu vẫn sử dụng `dirname`. Hãy để trình duyệt cung cấp thông tin qua thuộc tính có sẵn và kiểm tra payload thực tế.

## 4. Những phần tử nào dùng được `dirname`?

Trong HTML thông thường, `dirname` áp dụng cho `<textarea>` và một số trạng thái nhập văn bản của `<input>`.

| Phần tử/kiểu input | Có thể dùng `dirname`? | Ví dụ mục đích |
| --- | --- | --- |
| `<textarea>` | Có | Bình luận hoặc lời nhắn nhiều dòng. |
| `<input type="text">` | Có | Tên hiển thị hoặc câu trả lời ngắn. |
| `<input type="search">` | Có | Chuỗi tìm kiếm bằng nhiều ngôn ngữ. |
| `<input type="tel">` | Có trong các trạng thái hỗ trợ | Trường số điện thoại có chiều hiển thị. |
| `<input type="url">` | Có trong các trạng thái hỗ trợ | Trường URL, dù URL thường được trình bày LTR. |
| `<input type="email">` | Có trong các trạng thái hỗ trợ | Trường email, thường không cần gửi chiều chữ. |
| `<select>` | Không phải mục tiêu của thuộc tính này | Danh sách lựa chọn có thể hiển thị RTL nhưng không dùng `dirname` để gửi cặp chiều chữ. |
| `<button>` | Không | Nút không phải điều khiển nhập chuỗi văn bản cần thông tin chiều. |
| `<input type="checkbox">` | Không | Trạng thái chọn/bỏ chọn không phải nội dung text có chiều chữ. |

Tính năng có thể hữu ích nhất với **text** và **textarea** khi người dùng nhập tên, nhận xét hoặc mô tả có thể dùng ngôn ngữ RTL. Không cần gắn `dirname` cho tất cả điều khiển chỉ vì chúng hỗ trợ cú pháp: email hoặc URL có các quy tắc riêng và việc lưu chiều chữ của chúng thường không có giá trị nghiệp vụ.

Ví dụ cho hai trường:

~~~html
<form action="/profile" method="post">
  <label for="display-name">Tên hiển thị</label>
  <input
    id="display-name"
    type="text"
    name="displayName"
    dir="auto"
    dirname="displayName.dir">

  <label for="bio">Giới thiệu bản thân</label>
  <textarea
    id="bio"
    name="bio"
    dir="auto"
    dirname="bio.dir"></textarea>

  <button type="submit">Cập nhật hồ sơ</button>
</form>
~~~

Khi form được gửi, máy chủ có thể nhận **hai trường nội dung** và **hai trường chiều chữ** tương ứng:

~~~text
displayName
displayName.dir
bio
bio.dir
~~~

Không nhầm `dirname` với `form`: thuộc tính `form="profile-form"` xác định **biểu mẫu sở hữu điều khiển** khi điều khiển nằm ngoài `<form>`; `dirname="bio.dir"` xác định **tên của trường chiều chữ phụ** khi biểu mẫu được gửi.

## 5. `dir` và `dirname` phối hợp như thế nào?

### 5.1. Chỉ có `dir`

~~~html
<textarea name="note" dir="rtl"></textarea>
~~~

Trình duyệt được yêu cầu hiển thị nội dung trong chiều cơ sở RTL. Tuy nhiên, khi submit thông thường, **chỉ vì có `dir` không có nghĩa xuất hiện thêm trường `note.dir`**.

### 5.2. Có `dir` và `dirname`

~~~html
<textarea name="note" dir="rtl" dirname="note.dir"></textarea>
~~~

Khi submit, trình duyệt có thông tin để gửi nội dung `note` và trường bổ sung `note.dir` với giá trị chiều tương ứng, thông thường là `rtl`.

### 5.3. Sử dụng `dir="auto"`

~~~html
<textarea
  name="note"
  dir="auto"
  dirname="note.dir"></textarea>
~~~

Đây là mẫu phù hợp khi **không biết trước** người dùng sẽ nhập tiếng Việt, tiếng Anh hay một ngôn ngữ RTL. Chiều phụ được xác định theo cách trình duyệt xử lý nội dung và có thể thay đổi khi người dùng thay thế văn bản bằng một đoạn có chiều mạnh khác.

### 5.4. Không có `dir="auto"` thì sao?

Nếu điều khiển kế thừa chiều LTR từ tài liệu, thông tin chiều được gửi bởi `dirname` thường là LTR ngay cả khi nội dung chứa một vài từ RTL. Vì thế, chỉ thêm `dirname` **không luôn đủ** nếu mục tiêu là tự động phát hiện chiều của dữ liệu đa ngôn ngữ.

Một cách thiết kế chủ động là kết hợp `dir="auto"` với `dirname` và kiểm tra bằng những chuỗi đại diện cho người dùng mục tiêu. Nếu người dùng có công cụ đổi chiều văn bản (thông qua UI hoặc trình duyệt), cần kiểm tra chiều cuối cùng trước khi submit.

### 5.5. Khi nội dung gồm nhiều ngôn ngữ

Ví dụ:

~~~text
Học HTML và đọc chú thích: مرحبا بكم
~~~

Ở đây, chuỗi bắt đầu bằng chữ LTR nên chiều cơ sở tự động thường là LTR. Điều đó **không biến đoạn tiếng Ả Rập thành chữ LTR**; thuật toán Unicode Bidi vẫn xử lý các đoạn ký tự RTL ở bên trong.

Một cặp `message.dir=ltr` chỉ cho biết **chiều cơ sở**, không mô tả mọi vùng con có chiều khác. Nếu cần hiển thị nội dung do người dùng tạo trong một trang khác, hãy xem xét cơ chế cô lập chiều chữ phù hợp và tránh tự ý đảo ký tự.

## 6. Server dùng giá trị `dirname` như thế nào?

Giả sử backend tiếp nhận:

~~~text
comment     = مرحبا بكم
comment.dir = rtl
~~~

Máy chủ có thể lưu hai trường riêng:

| Trường | Kiểu dữ liệu gợi ý | Vai trò |
| --- | --- | --- |
| `comment` | Chuỗi Unicode | Nội dung người dùng nhập. |
| `comment.dir` | Giá trị được kiểm tra chỉ cho phép `ltr` hoặc `rtl` | Gợi ý chiều cơ sở khi hiển thị lại nội dung. |

Khi sinh HTML từ phía máy chủ, cách trình bày có thể là:

~~~html
<article>
  <h2>Phản hồi của người học</h2>
  <p dir="rtl">مرحبا بكم</p>
</article>
~~~

Trong ứng dụng thật, **không ghép trực tiếp** nội dung người dùng hoặc giá trị `dirname` vào HTML bằng nối chuỗi chưa escape. Cần escape/encode nội dung khi đưa vào HTML, kiểm tra giá trị `dir` trước khi sinh thuộc tính và sử dụng cơ chế template an toàn.

### Không tin giá trị từ client như một quyết định bảo mật

Người gửi có thể chỉnh sửa payload, kể cả `comment.dir`. Máy chủ cần:

1. Chỉ chấp nhận những giá trị chiều chữ dự kiến, chẳng hạn `ltr` và `rtl`.
2. Xác định giá trị mặc định phù hợp nếu trường chiều bị thiếu hoặc không hợp lệ.
3. Escape nội dung để tránh chèn HTML/script.
4. Không coi chiều chữ là dấu hiệu xác thực danh tính, ngôn ngữ chắc chắn hoặc quyền truy cập.
5. Bảo toàn văn bản Unicode gốc, không đảo thứ tự byte/ký tự để “sửa” RTL.

Giá trị `ltr`/`rtl` là **gợi ý hiển thị hữu ích**, không phải một phép kiểm tra ngôn ngữ đáng tin cậy. Nó cũng không cho biết người dùng viết bằng tiếng Ả Rập hay tiếng Hebrew: cả hai đều có thể tạo chiều RTL.

## 7. Chuyển sang `wrap`: xuống dòng nhìn thấy khác với xuống dòng được gửi

Một textarea thường đủ rộng để chứa một đoạn văn ngắn. Khi đoạn văn dài hơn chiều rộng khung, trình duyệt có thể **hiển thị nhiều dòng** mà người dùng không hề nhấn Enter.

Ví dụ:

~~~html
<label for="feedback">Nhận xét</label>
<textarea
  id="feedback"
  name="feedback"
  rows="5"
  cols="24"></textarea>
~~~

Hai loại xuống dòng cần phân biệt:

| Kiểu ngắt dòng | Nguồn gốc | Có nhất thiết là ký tự xuống dòng trong giá trị nhập? |
| --- | --- | --- |
| **Ngắt dòng do người dùng nhập** | Người dùng nhấn Enter hoặc dán văn bản có xuống dòng. | Có ký tự xuống dòng trong giá trị. |
| **Ngắt dòng tự động khi hiển thị** | Khung nhập hẹp, trình duyệt bọc chữ sang dòng kế tiếp. | **Không nhất thiết** có ký tự xuống dòng trong dữ liệu. |

Đây là khác biệt quan trọng đối với hệ thống:

- Lưu ghi chú có xuống dòng chính xác như người dùng nhập.
- So sánh bản nháp với bản chỉnh sửa.
- Đếm dòng hoặc xử lý văn bản theo từng dòng.
- Xuất nội dung sang tệp văn bản hoặc tạo email.

Thuộc tính `wrap` trên `<textarea>` liên quan đến **cách ngắt dòng mềm/cứng** trong quá trình xử lý và gửi dữ liệu.

## 8. `wrap="soft"`: giữ các ngắt dòng do người dùng tạo

Ví dụ:

~~~html
<form action="/feedback" method="post">
  <label for="review-soft">Nhận xét</label>
  <textarea
    id="review-soft"
    name="review"
    rows="4"
    cols="20"
    wrap="soft"></textarea>
  <button type="submit">Gửi nhận xét</button>
</form>
~~~

`wrap="soft"` là hành vi mặc định khi không khai báo `wrap`: dòng có thể **tự ngắt ở phần nhìn thấy** do giới hạn chiều rộng, nhưng trình duyệt **không thêm các ký tự xuống dòng chỉ vì tự bọc dòng** vào giá trị được gửi.

Ví dụ giả định người dùng nhập **một đoạn duy nhất**, không nhấn Enter:

~~~text
Mình học HTML để tạo tài liệu dễ tiếp cận
~~~

Với ô có chiều rộng hẹp, trình duyệt có thể hiển thị:

~~~text
Mình học HTML để
tạo tài liệu dễ
tiếp cận
~~~

Nhưng nội dung **về mặt ý nghĩa khi gửi với `wrap="soft"`** vẫn là **một dòng**:

~~~text
review = Mình học HTML để tạo tài liệu dễ tiếp cận
~~~

Các vị trí xuống dòng trên màn hình chỉ là **minh họa**. Chúng phụ thuộc chiều rộng thực tế, font, zoom và cách browser xử lý từ. Điểm quan trọng là: **ngắt dòng do khung hiển thị không được thêm vào payload như một Enter mới**.

### Nếu người dùng thực sự nhấn Enter thì sao?

Giả sử người dùng nhập:

~~~text
Học HTML
Học CSS
~~~

Ở đây có một ngắt dòng được người dùng tạo giữa hai dòng. `wrap="soft"` **không xóa** ngắt dòng thật đó; biểu mẫu vẫn chuyển nó thành dữ liệu xuống dòng theo các quy tắc chuẩn hóa của quá trình submit/encoding.

**Kết luận:** “Soft” không có nghĩa “gộp tất cả thành một dòng”; nó có nghĩa **không tạo thêm xuống dòng vì việc bọc dòng hiển thị**.

## 9. `wrap="hard"`: thêm ngắt dòng theo độ rộng khi gửi

Ví dụ:

~~~html
<form action="/feedback" method="post">
  <label for="review-hard">Nhận xét</label>
  <textarea
    id="review-hard"
    name="review"
    rows="5"
    cols="20"
    wrap="hard"></textarea>
  <button type="submit">Gửi nhận xét</button>
</form>
~~~

Với `wrap="hard"`, trình duyệt thực hiện quy tắc **hard wrapping** khi chuẩn bị giá trị textarea cho việc gửi: nó có thể **thêm các ngắt dòng** để dữ liệu gửi phản ánh giới hạn cột được khai báo.

### `cols` là một phần của yêu cầu cấu trúc

Khi khai báo `wrap="hard"`, tác giả phải khai báo `cols` là một số nguyên dương hợp lệ:

~~~html
<!-- Đúng về cấu trúc -->
<textarea name="note" cols="30" rows="5" wrap="hard"></textarea>

<!-- Không đúng yêu cầu cấu trúc cho hard wrap: thiếu cols -->
<textarea name="note" wrap="hard"></textarea>
~~~

`cols` mô tả độ rộng tính theo **số cột ký tự dự kiến**, không phải một cam kết khung sẽ có chính xác `cols` ký tự tiếng Việt hiển thị trên từng dòng dưới mọi CSS/font/thiết bị.

### Dữ liệu có thể khác dù người dùng nhập cùng một chuỗi

Giả sử một người dùng không nhấn Enter và nhập một câu dài. Hai textarea giống nhau ngoại trừ:

~~~html
<textarea name="softNote" cols="20" wrap="soft"></textarea>
<textarea name="hardNote" cols="20" wrap="hard"></textarea>
~~~

Ở chế độ soft, chuỗi gửi không có **ngắt dòng mới** do trình duyệt tự bọc chữ.

Ở chế độ hard, chuỗi gửi có thể xuất hiện **các ngắt dòng được thêm** theo quy tắc hard wrap và độ rộng khai báo. Tức là hai payload có thể **khác nhau** dù người dùng gõ cùng dãy ký tự, không nhấn Enter.

**Không nên học thuộc một vị trí chèn xuống dòng cố định cho mọi chuỗi**: việc hiển thị chữ tiếng Việt có dấu, chuỗi dài không có dấu cách hoặc các ký tự Unicode rộng có thể tạo khác biệt giữa môi trường. Hãy dùng thử nghiệm thực tế để quan sát chuỗi gửi.

### Hard wrap không phải tính năng cải thiện hiển thị đơn thuần

Nếu yêu cầu chỉ là **cho người dùng nhìn thấy đoạn văn vừa khung**, thường không cần `wrap="hard"`. Chế độ soft mặc định đã cho phép trình duyệt hiển thị văn bản nhiều dòng mà không thêm ngắt dòng tự động vào dữ liệu gửi.

Chỉ cân nhắc hard khi yêu cầu nghiệp vụ **thực sự muốn dữ liệu có ngắt dòng được chèn thêm theo độ rộng cột**, ví dụ tích hợp với một hệ thống văn bản cố định chiều rộng. Với bình luận, mô tả sản phẩm, tin nhắn hoặc bài viết dài lưu trên server, `wrap="soft"` thường dễ quản lý nội dung gốc hơn.

## 10. `wrap`, `cols`, `rows` và CSS: ai quyết định điều gì?

| Thuộc tính/quy tắc | Mục đích | Có tự tạo thêm ngắt dòng trong payload? |
| --- | --- | --- |
| `rows="5"` | Gợi ý số hàng nhìn thấy của textarea. | Không. |
| `cols="20"` | Gợi ý độ rộng theo cột; cần khai báo với `wrap="hard"`. | Không tự thêm nếu `wrap="soft"`. |
| `wrap="soft"` | Ngắt dòng mềm trong giao diện; không thêm ngắt dòng bọc tự động vào dữ liệu gửi. | Không. |
| `wrap="hard"` | Ngắt dòng cứng theo quy tắc của textarea khi gửi. | **Có thể có**, tùy giá trị. |
| `width: 100%` | Thay đổi chiều rộng hiển thị qua CSS. | Không tự quyết định hard wrap khi gửi. |
| `white-space` / `overflow-wrap` | Điều khiển trình bày và xuống dòng ở mức CSS trong ngữ cảnh áp dụng. | Không trực tiếp thay chế độ gửi `wrap` của textarea. |
| Người dùng nhấn **Enter** | Tạo ngắt dòng trong giá trị đầu vào. | Có, sau chuẩn hóa theo quy trình gửi. |

Ví dụ:

~~~html
<label for="memo">Ghi chú</label>
<textarea
  id="memo"
  name="memo"
  rows="4"
  cols="24"
  wrap="soft"></textarea>
~~~

~~~css
textarea {
  box-sizing: border-box;
  width: min(100%, 36rem);
  min-height: 7rem;
  resize: vertical;
}
~~~

CSS làm ô nhập co giãn theo màn hình, nhưng **không thay nghĩa của `wrap="soft"`**: ngắt dòng tự động để vừa chiều rộng thực tế vẫn chỉ là trình bày.

### Một lỗi thiết kế phổ biến với hard wrap và CSS responsive

Giả sử:

~~~html
<textarea
  name="message"
  cols="20"
  wrap="hard"></textarea>
~~~

~~~css
textarea { width: 100%; }
~~~

Trên điện thoại, khung có thể hẹp; trên desktop, khung có thể rất rộng. Nhưng `cols="20"` vẫn là dữ kiện **cấu trúc của hard wrapping**. Đừng suy ra rằng vì khung trên desktop chứa nhiều chữ hơn thì dữ liệu gửi chắc chắn không còn được hard wrap tại độ rộng đã khai báo.

Nếu sản phẩm cần lưu văn bản **độc lập kích thước cửa sổ**, ưu tiên `wrap="soft"`, lưu những Enter thực tế, rồi để CSS quyết định cách trình bày khi đọc lại.

## 11. Xuống dòng trong JavaScript, FormData và payload HTTP

### 11.1. Giá trị trong DOM có thể không giống byte được mã hóa qua mạng

Trong JavaScript:

~~~js
const textarea = document.querySelector("textarea");
console.log(textarea.value);
console.log(JSON.stringify(textarea.value));
~~~

`textarea.value` phản ánh **giá trị hiện tại của điều khiển**. Cơ chế truy cập DOM và cơ chế chuẩn bị dữ liệu gửi không hoàn toàn là một:

- Giá trị trên DOM thường sử dụng dạng xuống dòng được chuẩn hóa ở mức API.
- Khi xây dựng dữ liệu biểu mẫu và mã hóa qua HTTP, các ký tự xuống dòng có thể được chuẩn hóa theo quy tắc của định dạng gửi, thường gặp dạng **CRLF** (carriage return + line feed).
- Với `wrap="hard"`, các ngắt dòng bổ sung được tạo theo quy tắc hard wrap trong bước xử lý giá trị cho việc gửi; **đừng kết luận rằng mọi ngắt dòng được chèn thêm phải xuất hiện giống hệt trong `textarea.value`**.

Để đọc chính xác nội dung gửi, cần xem **FormData và payload thực tế**, không chỉ xem cách textarea hiển thị.

### 11.2. Quan sát bằng `FormData`

Giả sử trang có:

~~~html
<form id="entry-form">
  <label for="entry">Nội dung</label>
  <textarea
    id="entry"
    name="entry"
    dir="auto"
    dirname="entry.dir"
    rows="4"
    cols="20"
    wrap="soft"></textarea>
</form>
~~~

Sau khi nhập giá trị thử, chạy trong DevTools Console:

~~~js
const form = document.getElementById("entry-form");
const entries = [...new FormData(form).entries()];

console.table(entries.map(([name, value]) => ({
  name,
  shownValue: String(value),
  encodedPreview: JSON.stringify(String(value))
})));
~~~

Trong một môi trường hỗ trợ đúng cơ chế `dirname`, bạn sẽ thấy:

- Một trường `entry` chứa văn bản.
- Một trường `entry.dir` chứa `ltr` hoặc `rtl`.

Với một chuỗi nhiều dòng, `JSON.stringify` giúp nhận biết có ký tự xuống dòng trong chuỗi hay không, ví dụ trình bày `\n` hoặc `\r\n` ở dạng có ký tự thoát. Tuy nhiên, **dữ liệu trong FormData và chuỗi byte sau mã hóa HTTP không phải cùng một dạng biểu diễn**; khi cần đánh giá chuẩn hóa cuối cùng, hãy quan sát Network và server thử nghiệm.

### 11.3. Kiểm tra vị trí ký tự xuống dòng

Với một giá trị JavaScript lấy từ textarea:

~~~js
const field = document.getElementById("entry");
const text = field.value;

console.log("Số ký tự:", text.length);
console.log("Ký tự xuống dòng hiện có:", [...text].filter(
  (character) => character === "\n" || character === "\r"
).length);
console.log("Biểu diễn có escape:", JSON.stringify(text));
~~~

Đây chỉ là phép đọc **giá trị DOM hiện tại**, rất hữu ích để phân biệt người dùng nhấn Enter với dòng tự bọc khi nhìn trên màn hình ở chế độ soft. Để đánh giá `wrap="hard"`, tiếp tục kiểm tra **dữ liệu được xây để gửi**, không chỉ dựa vào `field.value`.

### 11.4. GET, POST và mã hóa dữ liệu

Với biểu mẫu GET:

~~~html
<form action="/search" method="get">
  <label for="query">Từ khóa</label>
  <input
    id="query"
    name="q"
    type="search"
    dir="auto"
    dirname="q.dir">
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Sau khi người dùng nhập, URL có thể chứa các tham số tương đương:

~~~text
q=...&q.dir=ltr
~~~

Các giá trị thực phải được URL-encode khi gửi qua URL. Với POST kiểu mặc định `application/x-www-form-urlencoded`, các cặp tên–giá trị nằm trong **phần thân yêu cầu** thay vì trong query string, trừ các tham số vốn đã có trong URL action.

Ký tự xuống dòng có thể được mã hóa, ví dụ CRLF thành chuỗi phần trăm `%0D%0A` trong biểu diễn form URL-encoded. Nếu dùng `multipart/form-data`, cấu trúc byte khác. Đừng so sánh payload bằng cách nhìn vào ảnh chụp giao diện rồi tự đoán byte.

## 12. Ví dụ tích hợp: phản hồi đa ngôn ngữ, có chiều chữ và nhiều dòng

Ví dụ dưới đây minh họa `dirname`, `dir="auto"`, `wrap="soft"`, nhãn biểu mẫu và cách quan sát dữ liệu **mà không gửi đi đến server**. Có thể lưu thành `index.html` để mở thử trong trình duyệt hiện đại.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thử nghiệm chiều chữ và xuống dòng</title>
  <meta name="description"
        content="Quan sát dirname và wrap trên biểu mẫu HTML đa ngôn ngữ.">
  <style>
    body {
      font-family: system-ui, sans-serif;
      max-width: 44rem;
      margin: 2rem auto;
      padding: 0 1rem;
      line-height: 1.5;
    }
    label { display: block; margin: 1rem 0 0.25rem; }
    textarea, input { box-sizing: border-box; max-width: 100%; }
    textarea { width: 100%; min-height: 7rem; }
    :focus-visible { outline: 3px solid #235a9f; outline-offset: 2px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <main>
    <h1>Gửi phản hồi bằng nhiều ngôn ngữ</h1>
    <p>
      Nhập tiếng Việt, tiếng Anh, tiếng Ả Rập hoặc tiếng Hebrew.
      Hãy thử gõ một đoạn dài và tự nhấn Enter ở giữa đoạn.
    </p>

    <form id="feedback-form" action="/feedback" method="post">
      <label for="subject">Tiêu đề phản hồi</label>
      <input
        id="subject"
        type="text"
        name="subject"
        dir="auto"
        dirname="subject.dir"
        required>

      <label for="message">Nội dung phản hồi</label>
      <textarea
        id="message"
        name="message"
        dir="auto"
        dirname="message.dir"
        rows="5"
        cols="30"
        wrap="soft"
        required></textarea>

      <p id="wrap-hint">
        Dòng tự ngắt vì ô hẹp không tạo thêm Enter khi dùng
        wrap="soft". Chỉ nhấn Enter khi bạn thật sự muốn xuống dòng.
      </p>

      <button type="submit">Xem dữ liệu sẽ gửi</button>
      <button type="reset">Nhập lại</button>
    </form>

    <h2>Kết quả kiểm tra tại trình duyệt</h2>
    <pre id="result" aria-live="polite">
      Chưa có dữ liệu thử nghiệm.
    </pre>
  </main>

  <script>
    const form = document.getElementById("feedback-form");
    const result = document.getElementById("result");

    form.addEventListener("submit", (event) => {
      event.preventDefault(); // Bản demo: không gửi tới /feedback.

      const entries = [...new FormData(form).entries()];
      result.textContent = entries.map(([name, value]) => {
        return name + " = " + JSON.stringify(String(value));
      }).join("\n");
    });

    form.addEventListener("reset", () => {
      result.textContent = "Đã yêu cầu khôi phục dữ liệu mặc định.";
    });
  </script>
</body>
</html>
~~~

### Cách thử ví dụ

1. Nhập tiêu đề tiếng Việt “Học HTML”.
2. Nhập lời nhắn “Xin chào, đây là bài thử” vào ô textarea.
3. Nhấn **Xem dữ liệu sẽ gửi** và kiểm tra `subject`, `subject.dir`, `message`, `message.dir` trong kết quả.
4. Thử thay nội dung bằng “مرحبا بكم” và kiểm tra cặp `message.dir` có phản ánh RTL trong môi trường hiện tại không.
5. Nhập một đoạn dài, làm hẹp cửa sổ rồi so sánh kết quả trước/sau. Với `wrap="soft"`, không nên xuất hiện thêm xuống dòng chỉ vì cửa sổ hẹp.
6. Nhấn Enter giữa hai câu, gửi thử lần nữa và tìm ký tự xuống dòng trong chuỗi JSON hiển thị.
7. Thử tắt JavaScript: nút submit vẫn theo cơ chế HTML gốc, nhưng `/feedback` là endpoint minh họa và chưa có server tiếp nhận. Dữ liệu không còn được in ra `<pre>` vì script thử nghiệm không chạy.
8. Tắt CSS: nhãn, trường nhập và nút vẫn được cung cấp theo thứ tự DOM; chiều văn bản và các thông tin form là tính năng HTML chứ không phụ thuộc vào kiểu trình bày.

**Chú ý:** Script demo tạo thông báo ngay trong trang để kiểm tra. Trong sản phẩm thật, không in nội dung nhạy cảm hoặc thông tin cá nhân vào Console/báo cáo. Khi cần gửi dữ liệu lên server, bỏ cơ chế chặn submit và triển khai endpoint, phản hồi và kiểm tra quyền phù hợp.

## 13. Thực hành so sánh `wrap="soft"` và `wrap="hard"`

Để học đúng sự khác biệt, hãy tạo một form chứa hai textarea:

~~~html
<form id="compare" action="/compare" method="post">
  <label for="soft">Soft wrap</label>
  <textarea
    id="soft"
    name="softText"
    rows="5"
    cols="20"
    wrap="soft"></textarea>

  <label for="hard">Hard wrap</label>
  <textarea
    id="hard"
    name="hardText"
    rows="5"
    cols="20"
    wrap="hard"></textarea>

  <button type="submit">Gửi để so sánh</button>
</form>
~~~

Các bước:

1. Dán **chính xác cùng một đoạn văn dài, không chứa Enter**, vào hai textarea.
2. Dùng DevTools → **Elements** kiểm tra `wrap` và `cols` thật sự nằm trên từng điều khiển.
3. Dùng Console đọc `.value` và thử `new FormData(form)` để so sánh các trường.
4. Nếu có server thử nghiệm, xem request payload trong **Network** và dữ liệu parser của server đã nhận.
5. Thu hẹp/giãn viewport rồi thực hiện lại; chú ý phân biệt thay đổi nhìn thấy với thay đổi dữ liệu gửi.
6. Thử nhập **Enter thật** vào cả hai textarea và xem kết quả khác gì so với chỉ tự bọc dòng.

### Điều cần dự đoán trước khi thử

| Tình huống | `wrap="soft"` | `wrap="hard"` |
| --- | --- | --- |
| Người dùng không nhấn Enter, ô hiển thị nhiều dòng do hẹp | Không thêm newline vì visual wrap. | Có thể thêm newline theo hard wrap khi gửi. |
| Người dùng nhấn Enter giữa hai câu | Giữ ngắt dòng do người dùng nhập. | Giữ ngắt dòng do người dùng nhập, đồng thời có thể có ngắt dòng hard wrap khác. |
| Thay `rows="5"` thành `rows="10"` | Thay chiều cao nhìn thấy, không đổi ý nghĩa gửi. | Không tự thay độ rộng cột để hard wrap. |
| CSS tăng `width` của textarea | Thay bố cục nhìn thấy. | Không nên giả định đổi quy tắc hard wrap dựa trên `cols`. |
| Không có CSS | Vẫn gửi dữ liệu soft theo HTML. | Vẫn có quy tắc hard wrap theo HTML nếu khai báo hợp lệ. |

Kết luận thực hành không nên là “hard tốt hơn soft” hay ngược lại. **Hãy chọn theo yêu cầu dữ liệu**: giữ nguyên nội dung người dùng nhập hay có chủ ý thêm các ngắt dòng theo độ rộng.

## 14. Khả năng tiếp cận và văn bản hai chiều

### Nhãn và hướng dẫn vẫn phải dễ hiểu

Ví dụ:

~~~html
<label for="feedback-text">Phản hồi của bạn</label>
<p id="feedback-help">
  Bạn có thể nhập tiếng Việt, tiếng Anh hoặc ngôn ngữ đọc từ phải sang trái.
</p>
<textarea
  id="feedback-text"
  name="feedback"
  dir="auto"
  dirname="feedback.dir"
  wrap="soft"
  aria-describedby="feedback-help"></textarea>
~~~

`<label>` xác định tên của điều khiển; `aria-describedby` kết nối nội dung hướng dẫn; `dir="auto"` giúp thích nghi chiều văn bản; `dirname` truyền thêm thông tin chiều chữ. Các vai trò **bổ sung nhau**, không thay thế nhau.

### Hiển thị lại nội dung chưa rõ chiều

Với tên, biệt danh và đoạn văn do người dùng nhập, đôi khi bạn không biết chiều trước khi hiển thị. Phần tử `<bdi>` có thể giúp **cô lập một đoạn văn bản hai chiều** khỏi ngữ cảnh xung quanh:

~~~html
<p>Tác giả: <bdi>مرحبا</bdi></p>
~~~

Điều này đặc biệt hữu ích trong danh sách có dấu câu, số thứ tự hoặc tên riêng xen lẫn. Nếu server đã lưu và kiểm tra chiều do `dirname` cung cấp, có thể cân nhắc dùng `dir="ltr"` hoặc `dir="rtl"` trên phần tử thích hợp khi hiển thị lại; không nhất thiết áp đặt chiều đó cho toàn bộ trang.

**Không tự đảo chuỗi ký tự để làm RTL.** Cơ chế Unicode Bidi và HTML/CSS xử lý trình bày; việc đảo chuỗi thường làm hỏng dữ liệu.

### Không phụ thuộc duy nhất vào tooltip hay placeholder

Giả sử người dùng cần biết form có thể nhận ngôn ngữ RTL. Hãy viết hướng dẫn **nhìn thấy được**, không chỉ dùng `title` hoặc `placeholder`. Trên thiết bị cảm ứng hoặc với công nghệ hỗ trợ, tooltip có thể không được công bố như bạn mong đợi, còn placeholder biến mất khi người dùng nhập.

### Tránh thay đổi chiều làm mất khả năng dùng bàn phím

Kiểm tra:

1. Focus vào textarea bằng **Tab**; nhãn có được đọc và hiển thị rõ không?
2. Di chuyển con trỏ bằng phím mũi tên trong văn bản RTL/LTR; hành vi có phù hợp với trình duyệt/thiết bị mục tiêu không?
3. Khi nhập hai ngôn ngữ, dấu câu và số có được hiển thị hợp lý không?
4. Khi gửi, server có giữ nguyên nội dung chữ, dấu và khoảng trắng không?
5. Khi xem lại phản hồi, thứ tự đọc của văn bản có còn đúng không?

## 15. Các lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách sửa |
| --- | --- | --- |
| Gán `dirname="rtl"` để yêu cầu chữ chạy từ phải sang trái | `dirname` nhận **tên trường**, không phải giá trị chiều chữ. | Dùng `dir="rtl"` để đặt chiều; dùng `dirname="message.dir"` để gửi chiều. |
| Có `dir="auto"` nhưng tưởng server tự nhận thêm trường `.dir` | `dir` không tự gửi cặp trường chiều chữ. | Khai báo `dirname` trên điều khiển hỗ trợ. |
| Có `dirname` nhưng cố định `dir="ltr"` cho mọi nội dung quốc tế | Server có thể nhận LTR ngay cả khi văn bản người dùng chủ yếu RTL. | Cân nhắc `dir="auto"` và thử dữ liệu đa ngôn ngữ. |
| Cố nhận diện ngôn ngữ chỉ từ `message.dir=rtl` | Chiều chữ không xác định chính xác ngôn ngữ. | Lưu riêng ngôn ngữ khi có nhu cầu; coi chiều là gợi ý trình bày. |
| Server ghép trực tiếp `.dir` từ client vào thuộc tính HTML | Dữ liệu từ client không đáng tin. | Kiểm tra danh sách giá trị cho phép và escape nội dung. |
| Viết `wrap="hard"` nhưng thiếu `cols` | Chưa đáp ứng yêu cầu cấu trúc khi hard wrapping. | Thêm `cols` dương hợp lệ. |
| Dùng `wrap="hard"` chỉ để textarea trông xuống dòng trong ô nhỏ | Dữ liệu gửi có thể chứa newline không được người dùng chủ ý nhập. | Dùng `wrap="soft"` khi muốn lưu đoạn nguyên gốc. |
| Nghĩ `wrap="soft"` xóa các Enter người dùng nhập | Soft chỉ không thêm ngắt dòng do **tự bọc nhìn thấy**. | Phân biệt Enter thật với visual wrap. |
| Nghĩ `rows="5"` có nghĩa tối đa năm dòng dữ liệu | `rows` là kích thước hiển thị, không phải giới hạn số dòng nhập. | Áp dụng kiểm tra dữ liệu riêng khi thật sự cần giới hạn. |
| CSS `width:100%` được coi là thay `cols` khi gửi hard wrap | Chiều rộng CSS và cấu trúc `cols` là hai khái niệm khác. | Tách yêu cầu giao diện với quy tắc chuẩn bị dữ liệu. |
| So sánh dữ liệu chỉ bằng hình ảnh của textarea | Nhiều dòng trên màn hình không chứng minh có newline trong payload. | Kiểm tra `.value`, FormData và Network/server. |
| Nghĩ `textarea.value` luôn trùng byte HTTP | Có bước chuẩn hóa dòng và mã hóa khi gửi. | Quan sát payload thực tế, không đoán từ API DOM. |
| Gắn `dirname` cho `<select>` hoặc `<button>` và chờ trường phụ | Không đúng nhóm điều khiển mà thuộc tính phục vụ. | Dùng cho input text phù hợp và textarea. |
| Dùng `placeholder` thay label | Người dùng có thể mất hướng dẫn sau khi nhập, trợ năng kém. | Dùng `<label>` và văn bản hướng dẫn hiển thị. |
| Tài liệu giải thích xuống dòng chỉ bằng JavaScript | Khi script lỗi, người học không biết cơ chế nhập dữ liệu. | Giữ hướng dẫn, label và cấu trúc form trong HTML ban đầu. |

## 16. Bài tập thực hành

### Bài 1: Thêm trường chiều chữ

Cho biểu mẫu:

~~~html
<form action="/comments" method="post">
  <label for="comment">Bình luận</label>
  <textarea id="comment" name="comment"></textarea>
  <button type="submit">Gửi</button>
</form>
~~~

**Yêu cầu:** Cho phép nội dung tiếng Việt hoặc tiếng Ả Rập tự xác định chiều chữ; gửi thêm trường `comment.dir` bên cạnh `comment`. Không cần JavaScript.

### Bài 2: Dự đoán kết quả `dirname`

Cho:

~~~html
<input
  name="displayName"
  type="text"
  dir="auto"
  dirname="displayName.dir">
~~~

**Yêu cầu:** Dự đoán giá trị `displayName.dir` khi nhập “Nguyễn Văn A” và khi nhập “مرحبا”. Giải thích vì sao trường này **không cho biết chắc chắn ngôn ngữ**.

### Bài 3: Soft wrap và Enter

Người dùng nhập nguyên đoạn sau **không nhấn Enter** vào textarea có chiều rộng nhỏ:

~~~text
Trang web cần giữ ngữ nghĩa và hỗ trợ người dùng tốt
~~~

**Yêu cầu:** Phân biệt số dòng hiển thị có thể thấy và số ký tự xuống dòng được thêm **chỉ do tự bọc dòng** khi `wrap="soft"`. Nếu người dùng chủ động nhấn Enter giữa “ngữ nghĩa” và “và”, kết quả thay đổi ra sao?

### Bài 4: Tìm lỗi hard wrap

~~~html
<textarea
  name="description"
  rows="5"
  wrap="hard"
  style="width: 100%"></textarea>
~~~

**Yêu cầu:** Chỉ ra thiếu thuộc tính nào để khai báo hard wrap hợp lệ. Giải thích tại sao CSS `width: 100%` không thể thay cho thuộc tính đó.

### Bài 5: Dữ liệu form và bảo mật

Giả sử server nhận:

~~~text
message = مرحبا
message.dir = rtl
~~~

**Yêu cầu:** Mô tả cách lưu và dùng hai trường này khi hiển thị lại nội dung. Server có nên tin mọi giá trị `message.dir` hoặc ghép thẳng nội dung người dùng vào HTML không? Vì sao?

### Bài 6: Kiểm thử bằng DevTools

Tạo trang từ ví dụ phần 12, sau đó:

1. Nhập phản hồi tiếng Việt và tiếng Ả Rập trong các lần thử độc lập.
2. Mở Console, xem `new FormData(form)` có những khóa nào.
3. Thu hẹp cửa sổ để textarea tự bọc dòng, nhưng không nhấn Enter; kiểm tra kết quả `wrap="soft"`.
4. Nhấn Enter thật rồi kiểm tra ký tự xuống dòng trong chuỗi giá trị.
5. Thay `wrap="soft"` thành `wrap="hard"` (giữ `cols="30"`), lặp lại thí nghiệm và so sánh dữ liệu.
6. Mô tả khác nhau giữa **giao diện hiển thị**, **DOM value** và **dữ liệu submit**.

### Bài 7: Chọn thuộc tính phù hợp

Đánh dấu đúng/sai và giải thích ngắn:

1. “`dirname` làm textarea hiển thị RTL.”
2. “`wrap="soft"` không thêm newline vì dòng tự bọc, nhưng giữ Enter thật.”
3. “`rows` quy định tối đa số dòng mà người dùng được nhập.”
4. “`wrap="hard"` có thể làm giá trị gửi khác giá trị được gõ, vì thêm newline.”
5. “`dir="auto"` và `dirname` luôn cho biết chính xác ngôn ngữ người dùng.”

## 17. Tự đối chiếu bài tập

**Bài 1:**

~~~html
<form action="/comments" method="post">
  <label for="comment">Bình luận</label>
  <textarea
    id="comment"
    name="comment"
    dir="auto"
    dirname="comment.dir"
    wrap="soft"></textarea>
  <button type="submit">Gửi</button>
</form>
~~~

Với dữ liệu có chiều cơ sở RTL, trường `comment.dir` có thể mang giá trị `rtl`; với dữ liệu LTR, nó thường mang `ltr`.

**Bài 2:** “Nguyễn Văn A” bắt đầu bằng ký tự chữ LTR nên thường tạo `displayName.dir=ltr`. “مرحبا” bắt đầu bằng ký tự chữ RTL nên thường tạo `displayName.dir=rtl`. Chiều chữ không phân biệt được mọi ngôn ngữ: nhiều ngôn ngữ dùng LTR, và nhiều ngôn ngữ dùng RTL.

**Bài 3:** Dòng hiển thị có thể bị bọc thành nhiều hàng khi ô hẹp, nhưng với `wrap="soft"`, số ngắt dòng **do tự bọc** được thêm vào dữ liệu gửi là **0**. Nếu người dùng nhấn Enter thật, dữ liệu có một ngắt dòng do người dùng nhập (sau đó có thể được chuẩn hóa trong quá trình gửi).

**Bài 4:** Cần thêm `cols`, ví dụ:

~~~html
<textarea
  name="description"
  rows="5"
  cols="30"
  wrap="hard"
  style="width: 100%"></textarea>
~~~

`cols` mô tả độ rộng theo cột ký tự dùng trong mô hình hard wrap; CSS `width` chỉ tác động cách trình bày khung.

**Bài 5:** Lưu nguyên nội dung Unicode ở trường `message`, đồng thời kiểm tra `message.dir` chỉ thuộc nhóm giá trị cho phép (ví dụ `ltr`/`rtl`). Khi xuất HTML, escape nội dung và dùng chiều đã kiểm tra trên phần tử phù hợp. Không coi giá trị từ client là đáng tin tuyệt đối.

**Bài 6:** Kết quả theo trình duyệt và tình huống nhập. Mục tiêu là xác minh **có trường `.dir`**, phân biệt Enter thật với dòng hiển thị và thấy rằng chế độ hard có thể thêm ngắt dòng khi gửi. Nếu chỉ quan sát hình thức textarea thì chưa hoàn thành bài tập.

**Bài 7:** (1) Sai: `dir` mới mô tả chiều; `dirname` tạo tên trường phụ. (2) Đúng. (3) Sai: `rows` là số hàng hiển thị dự kiến. (4) Đúng khi văn bản cần hard wrap. (5) Sai: hai thuộc tính chỉ liên quan chiều chữ, không suy ra ngôn ngữ chắc chắn.

## 18. Checklist trước khi xuất bản

- [ ] Điều khiển cần lưu chiều chữ là `<textarea>` hoặc kiểu `<input>` có hỗ trợ `dirname`.
- [ ] `name` định danh **nội dung**, còn `dirname` định danh **trường chiều chữ bổ sung**; hai tên không gây trùng ngoài ý định.
- [ ] Với dữ liệu đa ngôn ngữ chưa biết trước chiều, đã cân nhắc `dir="auto"` và kiểm tra bằng văn bản thực tế.
- [ ] Không nhầm `lang` với `dir` hoặc sử dụng `dirname` như giá trị `rtl`/`ltr`.
- [ ] Server chấp nhận chiều chữ như dữ liệu từ client cần kiểm tra, không phải quyền hay danh tính.
- [ ] Khi hiển thị lại, nội dung đã được escape và chiều chữ được áp dụng bằng cơ chế HTML an toàn.
- [ ] `wrap="soft"` được dùng khi muốn giữ các Enter thật mà không thêm newline vì tự bọc dòng.
- [ ] Nếu dùng `wrap="hard"`, có `cols` nguyên dương hợp lệ và thực sự có yêu cầu nghiệp vụ về hard wrapping.
- [ ] Không coi `rows`, `cols` hoặc CSS width là giới hạn nhập liệu hay bảo đảm vị trí ngắt dòng chính xác trên mọi màn hình.
- [ ] Đã kiểm tra sự khác nhau giữa giá trị DOM, các cặp FormData và payload Network/server.
- [ ] Bố cục hẹp và nội dung RTL/LTR pha trộn được thử bằng trình duyệt/thiết bị mục tiêu.
- [ ] Ô nhập có label và hướng dẫn rõ ràng, không dựa duy nhất vào placeholder hoặc tooltip.
- [ ] Form vẫn có cấu trúc, nhãn và nút gửi hoạt động khi CSS/JavaScript chưa tải; endpoint có thật khi triển khai.
- [ ] Nội dung được lưu bằng Unicode/UTF-8 phù hợp, không tự đảo chuỗi RTL hay thay Enter bằng thao tác đoán từ giao diện.

**Ghi nhớ:** `dir` cho biết **chiều cơ sở khi trình bày**, `dirname` cho phép **gửi thêm tên trường chứa chiều `ltr`/`rtl`**, còn `wrap` quyết định **có thêm ngắt dòng tự bọc vào dữ liệu textarea khi gửi hay không**. Tách rõ ba vai trò sẽ giúp biểu mẫu HTML đa ngôn ngữ giữ nội dung chính xác và dễ tiếp cận, ngay cả khi cửa sổ thay đổi kích thước hoặc tài nguyên tải chậm.
