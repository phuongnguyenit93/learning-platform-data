# `b`, `i`, `u` và lựa chọn theo ý nghĩa của nội dung

Trong chương **Tiêu đề và văn bản** của **WEB_HTML**, chúng ta học cách dùng các phần tử văn bản theo **ý nghĩa**, thay vì chỉ dựa vào hình thức mà trình duyệt hiển thị. Ba phần tử `<b>`, `<i>` và `<u>` thường trông như chữ **đậm**, *nghiêng* và <u>gạch chân</u>. Nhưng ý nghĩa HTML của chúng không đơn thuần là “làm chữ đậm/nghiêng/gạch chân”. Chọn đúng phần tử giúp tài liệu rõ ràng hơn khi đọc bằng trình duyệt, công nghệ hỗ trợ, trình đọc văn bản hoặc khi CSS không tải được.

Đây là một phần của mục tiêu xây dựng tài liệu HTML **đúng ngữ nghĩa, dễ tiếp cận và sử dụng được khi tải chậm hoặc gặp lỗi**. Chẳng hạn, nếu cần cảnh báo quan trọng, chỉ đổi màu hoặc in đậm bằng CSS có thể khiến người dùng không nhận ra mức độ nghiêm trọng khi giao diện không hiển thị như dự kiến.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ý nghĩa của `<b>`, `<i>` và `<u>` theo HTML hiện đại.
- Phân biệt ba phần tử này với `<strong>`, `<em>`, `<mark>`, `<ins>`, `<cite>` và `<span>`.
- Chọn HTML ngữ nghĩa trước, sau đó dùng CSS để điều chỉnh giao diện.
- Đánh dấu từ khóa, thuật ngữ ngoại ngữ, lỗi chính tả và cảnh báo theo cách phù hợp.
- Kiểm tra cấu trúc văn bản khi CSS/JavaScript không hoạt động và tránh những lối trình bày gây khó khăn cho người dùng công nghệ hỗ trợ.

## 2. Phân biệt hình thức và ý nghĩa

Trình duyệt thường áp dụng kiểu mặc định:

| Phần tử | Hình thức mặc định thường thấy | Ý nghĩa chính |
|---|---|---|
| `<b>` | Chữ đậm | Thu hút sự chú ý đến một đoạn văn bản **mà không làm tăng tầm quan trọng, mức độ khẩn cấp hoặc nhấn giọng**. |
| `<i>` | Chữ nghiêng | Đoạn văn bản có **giọng, tâm trạng hoặc tính chất khác** so với văn bản xung quanh. |
| `<u>` | Chữ gạch chân | Đoạn văn bản có **chú thích phi văn bản chưa được diễn đạt rõ trong dòng chữ**, chẳng hạn phần đánh dấu lỗi chính tả. |
| `<strong>` | Thường là chữ đậm | Nội dung có **tầm quan trọng, mức độ nghiêm trọng hoặc tính cấp thiết cao**. |
| `<em>` | Thường là chữ nghiêng | **Nhấn giọng** làm thay đổi sắc thái hoặc trọng tâm câu. |

Kiểu trình bày mặc định chỉ là một quy ước của trình duyệt. CSS có thể làm `<strong>` không đậm hoặc `<b>` trông như chữ thường mà **không đổi ý nghĩa HTML**. Vì vậy, không thể kết luận một phần tử là `<b>` hay `<strong>` chỉ bằng cách nhìn vào hình ảnh trang.

```html
<p><b>Từ khóa:</b> cấu trúc HTML, khả năng tiếp cận.</p>
<p><strong>Quan trọng:</strong> Không chia sẻ mã xác thực tài khoản.</p>
```

Hai nhãn trên có thể đều đậm, nhưng `<b>` chỉ thu hút mắt đọc đến một nhãn, còn `<strong>` truyền đạt mức độ quan trọng của lời cảnh báo. **Lựa chọn theo ý nghĩa trước, trình bày bằng CSS sau.**

## 3. Khi nào dùng `<b>`?

`<b>` biểu thị một đoạn văn bản mà ta muốn **thu hút sự chú ý** vì lý do thực dụng, nhưng **không gán thêm tầm quan trọng**, không đánh dấu nhấn giọng và không hàm ý một giọng khác. Các trường hợp thường gặp:

- **Từ khóa** trong phần tóm tắt của một bài viết.
- **Tên sản phẩm** trong một bài đánh giá, khi tên cần nổi bật để người đọc dò tìm.
- **Cụm mở đầu** của đoạn giới thiệu mà việc làm nổi bật giúp quét nhanh nội dung.

Ví dụ về từ khóa trong bản tóm tắt:

```html
<article>
  <h2>Những điểm cần nhớ về HTML</h2>
  <p>
    <b>Từ khóa: </b>
    ngữ nghĩa, tiêu đề, liên kết, văn bản thay thế.
  </p>
  <p>
    HTML mô tả cấu trúc và ý nghĩa nội dung;
    CSS quyết định phần lớn cách trình bày.
  </p>
</article>
```

Ở đây, `<b>` làm nhãn “Từ khóa” dễ tìm khi đọc lướt. Nhãn này không phải mệnh lệnh khẩn cấp, cảnh báo hay một câu cần nhấn giọng.

### Khi không nên dùng `<b>`

**Trường hợp 1 — Cảnh báo thực sự quan trọng:**

```html
<!-- Chưa diễn đạt rõ mức độ quan trọng -->
<p><b>Không gửi mật khẩu qua biểu mẫu công khai.</b></p>

<!-- Phù hợp hơn -->
<p><strong>Không gửi mật khẩu qua biểu mẫu công khai.</strong></p>
```

**Trường hợp 2 — Chỉ cần chữ đậm để tạo kiểu giao diện:**

```html
<p class="nhan-tieu-de">Thông tin đăng ký</p>
```

```css
.nhan-tieu-de {
  font-weight: 700;
}
```

Nếu đoạn văn có vai trò là **tiêu đề của một phần**, nên ưu tiên `<h2>` hoặc `<h3>` đúng cấp thay vì biến `<p>` hay `<b>` thành tiêu đề bằng CSS:

```html
<section>
  <h2>Thông tin đăng ký</h2>
  <p>Chuẩn bị địa chỉ email trước khi điền biểu mẫu.</p>
</section>
```

**Trường hợp 3 — Muốn đánh dấu kết quả tìm kiếm liên quan đến truy vấn:** thường nên cân nhắc `<mark>` thay vì `<b>`, vì `<mark>` biểu thị **sự liên quan trong ngữ cảnh đang xét**, không phải chỉ đơn thuần nổi bật.

## 4. Khi nào dùng `<i>`?

`<i>` biểu thị văn bản có **giọng, sắc thái hoặc tính chất khác** so với phần xung quanh. Trong nội dung thực tế, các trường hợp thường gặp là:

- Thuật ngữ kỹ thuật được nói đến như một thuật ngữ.
- Cụm từ bằng ngôn ngữ khác trong một câu.
- Tên khoa học theo danh pháp phân loại.
- Dòng suy nghĩ, giọng kể hoặc cách nói được tách khỏi văn bản thông thường.

Ví dụ với cụm tiếng Anh trong tài liệu tiếng Việt:

```html
<p>
  Cách thiết kế <i lang="en">progressive enhancement</i>
  ưu tiên nội dung và chức năng cốt lõi trước khi thêm cải tiến.
</p>
```

Ở đây, `<i>` biểu thị một cụm từ khác về tính chất ngôn ngữ, còn `lang="en"` cho biết **ngôn ngữ của cụm từ**. Thuộc tính `lang` giúp trình đọc màn hình và công cụ ngôn ngữ có thêm thông tin để phát âm hoặc xử lý văn bản phù hợp; bản thân chữ nghiêng không thay thế được `lang`.

Ví dụ danh pháp sinh học:

```html
<p>Tên khoa học của mèo nhà là <i>Felis catus</i>.</p>
```

Với tiêu đề **tác phẩm sáng tạo** như sách, bài hát, phim hay bài báo được dẫn tên, hãy xem xét `<cite>`:

```html
<p>Tôi đang đọc <cite>Truyện Kiều</cite>.</p>
```

`<cite>` mang ý nghĩa “tên của một tác phẩm được trích dẫn hoặc nhắc tới”; `<i>` mang ý nghĩa “giọng hoặc tính chất văn bản khác”. Dù cả hai thường hiển thị nghiêng, chúng phục vụ **hai mục đích ngữ nghĩa khác nhau**.

### Phân biệt `<i>` và `<em>`

`<em>` nhấn giọng vào một từ hoặc cụm từ, đặc biệt khi thay đổi vị trí nhấn sẽ **thay đổi ý được truyền đạt**.

```html
<p>Tôi <em>không</em> yêu cầu xóa bài viết.</p>
<p><em>Tôi</em> không yêu cầu xóa bài viết.</p>
```

Câu đầu nhấn vào sự phủ định; câu sau nhấn vào người thực hiện. Dùng `<i>` chỉ vì muốn nhìn thấy chữ nghiêng sẽ không thể hiện đúng ý **nhấn giọng** này.

Nếu một thuật ngữ đang được **định nghĩa ngay tại lần xuất hiện đó**, cân nhắc `<dfn>`:

```html
<p>
  <dfn>HTML</dfn> là ngôn ngữ đánh dấu dùng để mô tả
  cấu trúc và ý nghĩa của nội dung trên web.
</p>
```

Nếu đang nêu một phần tử hoặc một đoạn mã, `<code>` thường chính xác hơn `<i>`:

```html
<p>Dùng phần tử <code>&lt;main&gt;</code> cho nội dung chính của trang.</p>
```

Trong nội dung HTML, `&lt;` và `&gt;` giúp hiển thị ký tự dấu ngoặc nhọn như văn bản thay vì để trình duyệt hiểu là cú pháp thẻ.

## 5. Khi nào dùng `<u>`?

`<u>` đại diện cho một đoạn văn bản có **chú thích không được diễn đạt thành chữ trong dòng nội dung** (*unarticulated, non-textual annotation*). Ví dụ thường gặp là dấu hiệu đánh dấu **lỗi chính tả**, hoặc quy ước đánh dấu một số tên riêng trong văn bản tiếng Trung. Trình duyệt thường hiển thị nó bằng gạch chân, nhưng **gạch chân chỉ là cách trình bày mặc định**, không phải ý nghĩa đầy đủ của phần tử.

Ví dụ đánh dấu lỗi chính tả trong bản thảo cần sửa:

```html
<p>
  Bản thảo:
  <u class="loi-chinh-ta">ngôn nghữ</u>.
  <span>Gợi ý sửa: “ngôn ngữ”.</span>
</p>
```

```css
.loi-chinh-ta {
  text-decoration: underline wavy #b00020;
  text-underline-offset: 3px;
}
```

Gạch chân lượn sóng là gợi ý trực quan, còn dòng “Gợi ý sửa” **truyền đạt bằng chữ** nội dung của chú thích. Điều này có ích nếu người dùng không phân biệt được đường gạch chân, xem trang trong chế độ tương phản khác hoặc dùng trình đọc màn hình. `<u>` tự nó **không bảo đảm** công nghệ hỗ trợ sẽ đọc “lỗi chính tả”; vì thế đừng dựa duy nhất vào cách gạch chân để giải thích lỗi.

### Không dùng `<u>` như một thẻ liên kết

Liên kết điều hướng phải có phần tử `<a>` và thuộc tính `href`:

```html
<!-- Không phải liên kết: không thể điều hướng -->
<p>Xem <u>hướng dẫn HTML</u>.</p>

<!-- Liên kết thực sự -->
<p>Xem <a href="/huong-dan/html">hướng dẫn HTML</a>.</p>
```

Người đọc thường quen với việc **chữ gạch chân là liên kết có thể nhấn**. Vì vậy, dùng `<u>` chỉ để trang trí có thể gây nhầm lẫn. Trong giao diện, cũng không nên xóa mọi dấu hiệu nhận biết liên kết rồi chỉ phân biệt liên kết bằng màu sắc: một số người dùng khó nhận biết khác biệt màu, nhất là khi CSS hoặc màu sắc thay đổi.

### Không dùng `<u>` để biểu thị nội dung mới thêm vào

Nếu mục đích là cho biết **đoạn văn bản được chèn thêm khi chỉnh sửa tài liệu**, phần tử phù hợp thường là `<ins>`:

```html
<p>
  Hạn nộp hồ sơ:
  <del>ngày 10/12</del>
  <ins>ngày 15/12</ins>.
</p>
```

`<ins>` thể hiện nội dung đã **thêm**, `<del>` thể hiện nội dung đã **xóa** trong một quá trình chỉnh sửa. Mặc dù `<ins>` thường cũng được gạch chân, nó không đồng nghĩa với `<u>`. Khi cần, có thể thêm `datetime` hoặc `cite` để cung cấp thông tin về lần thay đổi, nhưng không bắt buộc cho ví dụ đơn giản này.

Nếu chỉ muốn gạch chân một tiêu đề do yêu cầu thiết kế mà **không có chú thích phi văn bản**, hãy dùng CSS `text-decoration` trên phần tử ngữ nghĩa phù hợp:

```html
<h2 class="tieu-de-co-duong-ke">Quy định tham gia</h2>
```

```css
.tieu-de-co-duong-ke {
  text-decoration: underline;
  text-underline-offset: 0.2em;
}
```

## 6. Bảng chọn phần tử theo mục đích

Khi chuẩn bị đánh dấu một đoạn văn bản, hãy tự hỏi **đoạn này cần diễn đạt điều gì**:

| Ý định của người viết | Phần tử/cách làm phù hợp | Vì sao? |
|---|---|---|
| Giúp từ khóa trong bản tóm tắt dễ tìm | `<b>` | Thu hút chú ý, không tăng độ quan trọng. |
| Cảnh báo hoặc nhấn mạnh độ nghiêm trọng | `<strong>` | Diễn đạt tầm quan trọng hoặc tính cấp thiết. |
| Nhấn giọng để đổi sắc thái câu | `<em>` | Thể hiện *stress emphasis*. |
| Đánh dấu cụm ngoại ngữ hoặc tên khoa học | `<i>`, thêm `lang` khi phù hợp | Diễn đạt giọng/tính chất khác của văn bản. |
| Dẫn tên một tác phẩm sáng tạo | `<cite>` | Xác định đó là tên tác phẩm. |
| Giới thiệu thuật ngữ đang được định nghĩa | `<dfn>` | Diễn đạt quan hệ định nghĩa. |
| Hiển thị tên phần tử, biến hoặc đoạn mã | `<code>` hoặc `<var>` tùy ngữ cảnh | Diễn đạt bản chất mã hoặc biến. |
| Đánh dấu vị trí lỗi chính tả | `<u>`, kèm chú thích đọc được khi cần | Chú thích phi văn bản; tránh chỉ dựa vào gạch chân. |
| Đánh dấu nội dung mới thêm khi sửa tài liệu | `<ins>` | Cho biết sự thay đổi tài liệu. |
| Đánh dấu nội dung bị xóa | `<del>` | Cho biết nội dung đã bị loại bỏ. |
| Làm nổi bật từ khớp truy vấn tìm kiếm | `<mark>` | Đoạn văn bản liên quan đến ngữ cảnh tra cứu. |
| Tạo liên kết để người dùng mở trang khác | `<a href="...">` | Cung cấp điểm điều hướng thực sự. |
| Chỉ muốn đổi màu, độ dày, độ nghiêng hay gạch chân | CSS với phần tử phù hợp; `<span>` nếu cần một wrapper nội dòng | Ý nghĩa không thay đổi chỉ vì kiểu hiển thị. |

Một đoạn văn có thể cần **nhiều lớp ý nghĩa**. Ví dụ một thông báo cấp thiết vừa có một từ cần nhấn giọng:

```html
<p>
  <strong>Đừng <em>bao giờ</em> gửi mật khẩu qua email.</strong>
</p>
```

`<strong>` thể hiện mức độ nghiêm trọng của cảnh báo; `<em>` chỉ ra từ được nhấn giọng. Chỉ lồng phần tử khi thực sự cần thể hiện đồng thời các ý nghĩa đó, tránh biến một câu thành quá nhiều lớp đánh dấu.

## 7. Ví dụ thực tế: trang hướng dẫn chỉnh sửa nội dung

Xét một trang nhỏ hướng dẫn học viên soạn bài viết. Mỗi phần tử nội dòng được chọn dựa trên mục đích của thông điệp:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn biên tập nội dung HTML</title>
  <style>
    .loi-chinh-ta {
      text-decoration: underline wavy #b00020;
      text-underline-offset: 0.2em;
    }
    a:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Hướng dẫn biên tập nội dung HTML</h1>
  </header>
  <main>
    <article aria-labelledby="bai-viet-title">
      <h2 id="bai-viet-title">Đọc và sửa bản thảo</h2>

      <p><b>Từ khóa:</b> cấu trúc, văn bản, ngữ nghĩa.</p>
      <p>
        Trong thiết kế web, cách tiếp cận
        <i lang="en">progressive enhancement</i>
        đặt nội dung cốt lõi lên trước.
      </p>
      <p>
        <strong>Chú ý:</strong>
        <em>Không</em> dùng màu sắc đơn lẻ để báo lỗi.
      </p>
      <p>
        Bản nháp ghi
        <u class="loi-chinh-ta">ngôn nghữ</u>
        (cần sửa thành “ngôn ngữ”).
      </p>
      <p>
        Chi tiết xem tại
        <a href="/huong-dan/dinh-dang-van-ban">hướng dẫn định dạng văn bản</a>.
      </p>
    </article>
  </main>
</body>
</html>
```

Điều cần quan sát:

1. `<h1>` và `<h2>` tạo **cấu trúc tiêu đề** chứ không dùng `<b>` để mô phỏng heading.
2. `<b>` làm nhãn từ khóa nổi bật; `<i lang="en">` đánh dấu cụm tiếng Anh.
3. `<strong>` biểu thị tầm quan trọng của cảnh báo, `<em>` nhấn từ “Không”.
4. `<u>` đánh dấu lỗi chính tả và có văn bản giải thích ngay sau đó.
5. `<a>` có `href`, nên liên kết có thể sử dụng ngay cả khi không chạy JavaScript.
6. Khi CSS tải chậm hoặc bị vô hiệu hóa, các phần tử và văn bản vẫn còn trong DOM, giữ nội dung để người dùng đọc; CSS chỉ thay đổi cách nhìn.

Trong hệ thống thực tế, `/huong-dan/dinh-dang-van-ban` phải là đường dẫn đang hoạt động. HTML chỉ tạo liên kết, không tự tạo trang đích.

## 8. Khả năng tiếp cận và kiểm tra trong trình duyệt

### Tránh đồng nhất vẻ ngoài với ý nghĩa

Không nên nghĩ rằng mọi trình đọc màn hình sẽ **tự động đọc** `<b>` là “đậm”, `<i>` là “nghiêng” hay `<u>` là “bị gạch chân”. Việc công nghệ hỗ trợ truyền đạt các định dạng và ngữ nghĩa nội dòng khác nhau theo sản phẩm, cấu hình, chế độ đọc và trình duyệt. Ngay cả với `<strong>` và `<em>`, cách thể hiện bằng âm thanh cũng không hoàn toàn giống nhau giữa các công cụ.

Vì vậy:

- Dùng câu chữ rõ nghĩa cho **thông tin quan trọng**; đừng giao toàn bộ thông điệp cho màu, độ đậm hay nét gạch.
- Với chú thích lỗi chính tả dùng `<u>`, cung cấp giải thích bằng văn bản khi cần, chẳng hạn “cần sửa thành ...”.
- Dùng `lang` cho cụm văn bản khác ngôn ngữ khi phù hợp để hỗ trợ phát âm và xử lý ngôn ngữ.
- Giữ liên kết có nhãn mô tả và dấu hiệu có thể nhấn; không dùng `<u>` làm liên kết giả.
- Dùng các phần tử heading `<h1>`–`<h6>` cho tiêu đề thật, thay vì một đoạn `<b>` được phóng to.

### Bốn bước kiểm tra

1. **Xem DOM:** mở Developer Tools → **Elements** và kiểm tra phần tử thực tế là `<b>`, `<i>`, `<u>`, `<strong>` hay `<em>`. Đừng suy đoán từ kiểu chữ.
2. **Thử không có CSS:** tắt stylesheet hoặc bỏ tạm thẻ `<style>`. Xác nhận văn bản và ý nghĩa câu vẫn hiểu được, nhãn cảnh báo không chỉ dựa vào kiểu trình bày.
3. **Thử bàn phím:** dùng `Tab` để đi đến liên kết; đường dẫn `<a>` phải có trạng thái focus dễ thấy. `<u>` không phải thành phần điều hướng.
4. **Kiểm tra với công nghệ hỗ trợ khi có thể:** nghe tiêu đề, văn bản cảnh báo, phần giải thích lỗi và cách đọc đoạn ngoại ngữ. Nếu ý quan trọng bị mất, điều chỉnh **nội dung/nhãn** thay vì chỉ chỉnh CSS.

Có thể dùng Console để kiểm tra số lượng phần tử trong ví dụ:

```js
const selectors = ['b', 'i', 'u', 'strong', 'em', 'a'];
for (const selector of selectors) {
  console.log(selector, document.querySelectorAll(selector).length);
}
```

Đây là phép kiểm tra **cấu trúc**, không phải thước đo tự động về chất lượng ngữ nghĩa. Ví dụ nhiều `<b>` không chứng minh trang sai; cần đọc nội dung và xác định mục đích từng chỗ.

## 9. Những lỗi phổ biến và cách sửa

| Cách làm chưa phù hợp | Vấn đề | Hướng sửa |
|---|---|---|
| Dùng `<b>` cho mọi lời cảnh báo quan trọng | Không thể hiện đúng mức độ nghiêm trọng bằng ngữ nghĩa. | Chọn `<strong>` khi cảnh báo thật sự quan trọng. |
| Dùng `<i>` cho từ cần nhấn giọng | Nhầm giọng/tính chất khác với nhấn mạnh. | Dùng `<em>` nếu thay đổi trọng âm làm đổi sắc thái câu. |
| Dùng `<u>` chỉ vì muốn tạo liên kết | Không có `href`, không thể điều hướng; có thể gây nhầm lẫn. | Dùng `<a href="...">`. |
| Dùng `<u>` cho nội dung mới bổ sung | Bỏ qua ý nghĩa thay đổi tài liệu. | Dùng `<ins>` nếu đang đánh dấu nội dung được thêm. |
| Dùng `<b>` làm tiêu đề cấp lớn | Không thể hiện cấu trúc heading. | Dùng `<h1>`–`<h6>` đúng cấp. |
| Chỉ dựa vào nét gạch chân để giải thích lỗi | Người dùng không thấy/không nghe được chú thích có thể thiếu thông tin. | Thêm giải thích bằng chữ hoặc nhãn liên quan. |
| Dùng `<i>` cho mọi tên tác phẩm | Bỏ lỡ ngữ nghĩa tên tác phẩm. | Dùng `<cite>` khi đề cập tên tác phẩm sáng tạo. |
| Đánh dấu mọi từ khóa bằng `<strong>` vì muốn chữ đậm | Phóng đại tầm quan trọng của văn bản. | Cân nhắc `<b>`, `<mark>` hoặc CSS tùy mục đích. |

## 10. Bài tập thực hành

### Bài 1 — Chọn phần tử phù hợp

Một trang hướng dẫn có năm tình huống:

1. Dòng “**Từ khóa:** HTML, DOM, CSS” trong phần tóm tắt; nhãn cần dễ nhìn nhưng không phải cảnh báo.
2. Câu “Bạn **phải** lưu tệp trước khi thoát”, trong đó người viết muốn nhấn giọng vào từ “phải”.
3. Cụm từ tiếng Anh `accessibility tree` xuất hiện giữa một câu tiếng Việt.
4. Một từ bị đánh máy sai “ngôn nghữ”; bên cạnh có lời nhắc “cần sửa thành ngôn ngữ”.
5. Một thông báo “Không công khai khóa API bí mật” có tính cấp thiết.

Hãy chọn trong các phần tử `<b>`, `<i>`, `<u>`, `<em>`, `<strong>` và giải thích lý do. Có tình huống nào cần thêm thuộc tính `lang` không?

### Bài 2 — Sửa HTML dựa trên ý nghĩa

Đoạn dưới đây sử dụng kiểu trình bày thay cho ngữ nghĩa cần thiết:

```html
<p><b>Thông báo bảo mật</b></p>
<p><i>Không</i> đăng mật khẩu lên diễn đàn.</p>
<p>Đọc <u>chính sách bảo mật</u> để biết thêm chi tiết.</p>
```

Hãy sửa sao cho:

- “Thông báo bảo mật” là tiêu đề thật của một phần trang (giả sử trang có `<h1>` rồi).
- Câu cảnh báo truyền đạt tính quan trọng và nhấn giọng vào từ “Không”.
- “Chính sách bảo mật” là liên kết tới `/chinh-sach/bao-mat`.

### Bài 3 — Thử nghiệm giao diện

Tạo một file HTML với một ví dụ cho từng phần tử `<b>`, `<i>`, `<u>`, `<strong>`, `<em>`. Thêm CSS để đổi màu hoặc bỏ chữ đậm/nghiêng; sau đó tắt CSS và tự trả lời:

- Ý nghĩa có thay đổi khi chỉ đổi CSS không?
- Cảnh báo có còn đủ rõ ràng nhờ câu chữ không?
- Chỗ gạch chân có dễ bị hiểu nhầm thành liên kết không?
- Nếu xóa JavaScript, liệu các liên kết thật dùng `<a href="...">` vẫn truy cập được không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) `<b>`; (2) `<em>`; (3) `<i lang="en">`; (4) `<u>` kèm lời giải thích bằng chữ; (5) `<strong>`. Không nên đánh đồng chữ nghiêng với nhấn giọng, hoặc chữ đậm với cảnh báo.

**Bài 2:** Có thể sửa thành:

```html
<section aria-labelledby="bao-mat-title">
  <h2 id="bao-mat-title">Thông báo bảo mật</h2>
  <p>
    <strong><em>Không</em> đăng mật khẩu lên diễn đàn.</strong>
  </p>
  <p>
    Đọc <a href="/chinh-sach/bao-mat">chính sách bảo mật</a>
    để biết thêm chi tiết.
  </p>
</section>
```

**Bài 3:** CSS thay đổi cách hiển thị nhưng không thay phần tử trong DOM. Cách trình đọc màn hình công bố ngữ nghĩa có thể khác nhau; vì vậy câu cảnh báo phải tự nói rõ hành động cần tránh, còn liên kết cần `href` và nhãn dễ hiểu.

</details>

## 11. Ghi nhớ và tài liệu tham khảo

- `<b>`: **thu hút chú ý** mà không tăng tầm quan trọng hoặc nhấn giọng.
- `<i>`: **giọng, sắc thái hoặc tính chất khác**; dùng `lang` cho đoạn khác ngôn ngữ khi phù hợp.
- `<u>`: **chú thích phi văn bản**, thường là dấu đánh dấu lỗi; không dùng làm liên kết giả hoặc chỉ vì muốn gạch chân trang trí.
- `<strong>` là tầm quan trọng; `<em>` là nhấn giọng; `<ins>` là nội dung được chèn; `<mark>` là phần liên quan trong ngữ cảnh.
- Dùng CSS để quyết định **hình thức**, các phần tử HTML để diễn đạt **ý nghĩa**. Luôn kiểm tra nội dung khi CSS/JavaScript bị tắt và khi người đọc không thể nhận biết định dạng thị giác.

Tài liệu tham khảo:

- [HTML Standard — Phần tử `b`](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-b-element)
- [HTML Standard — Phần tử `i`](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-i-element)
- [HTML Standard — Phần tử `u`](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-u-element)
- [MDN — HTML text elements](https://developer.mozilla.org/en-US/docs/Web/HTML/Element#inline_text_semantics)
