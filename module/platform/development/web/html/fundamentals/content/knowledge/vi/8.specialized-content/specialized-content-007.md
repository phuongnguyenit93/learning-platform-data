# `address` và thông tin liên hệ phù hợp với ngữ cảnh

Trong chương **Nội dung chuyên biệt** của học phần **WEB_HTML**, phần tử `<address>` giúp biểu đạt **thông tin liên hệ** trong một tài liệu HTML. Tên phần tử dễ gây hiểu lầm: `address` không dành cho mọi chuỗi địa chỉ nhà, đường phố hay địa điểm. Ý nghĩa của nó phụ thuộc vào **người hoặc tổ chức có thể được liên hệ**, và đặc biệt phụ thuộc vào **vị trí phần tử trong cấu trúc tài liệu**.

Một tài liệu HTML tốt sử dụng phần tử theo ngữ nghĩa, liên kết hoạt động bằng bàn phím, có lời văn rõ ràng và không phụ thuộc hoàn toàn vào CSS hay JavaScript. Điều này đặc biệt quan trọng với thông tin liên hệ: người đọc cần biết đang liên hệ **tác giả bài viết**, **đơn vị quản lý trang** hay **một địa điểm khác được nhắc tới trong nội dung**.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của `<address>` và xác định phạm vi thông tin liên hệ theo phần tử `<article>` hoặc `<body>` gần nhất.
- Phân biệt thông tin liên hệ với địa chỉ địa lý, địa chỉ giao hàng hoặc địa chỉ được trích dẫn như dữ kiện.
- Kết hợp `address` với `<a href="mailto:...">`, `<a href="tel:...">`, liên kết web và văn bản có ý nghĩa.
- Viết HTML hợp lệ, có tiêu đề và thứ tự đọc phù hợp, không lồng những phần tử bị cấm vào `address`.
- Kiểm thử khả năng truy cập và tính hữu dụng khi CSS, JavaScript hoặc các dịch vụ bên ngoài không hoạt động.

## 1. `<address>` thực sự có nghĩa gì?

Trong HTML, `<address>` đại diện cho **thông tin liên hệ của phần tử `<article>` hoặc `<body>` gần nhất bao quanh nó**. Khi không có `article` tổ tiên, thông tin liên hệ áp dụng cho **toàn tài liệu**. Thông tin có thể là tên cá nhân/tổ chức, email, số điện thoại, URL liên hệ, địa chỉ bưu chính hoặc kênh liên hệ khác.

Ví dụ đơn giản ở chân trang:

```html
<footer>
  <address>
    Liên hệ nhóm biên soạn:
    <a href="mailto:bientap@example.org">bientap@example.org</a>
  </address>
</footer>
```

Vì `footer` này nằm trực tiếp trong `body`, không nằm trong một `article`, `address` đang cung cấp thông tin liên hệ cho **tài liệu/trang**. Địa chỉ `example.org` là dữ liệu minh họa; trong hệ thống thật phải thay bằng kênh liên hệ được quản lý và sử dụng thực tế.

So với một đoạn văn thuần:

```html
<p>
  Liên hệ nhóm biên soạn:
  <a href="mailto:bientap@example.org">bientap@example.org</a>
</p>
```

cả hai đều hiển thị nội dung và liên kết. Tuy nhiên, `address` cho biết khối thông tin này có **vai trò liên hệ đối với tài liệu hoặc bài viết**. Nó bổ sung ý nghĩa cho cấu trúc HTML; không tự gửi email và không tự tạo biểu mẫu liên hệ.

### Vì sao tên `address` không chỉ có nghĩa “địa chỉ bưu chính”?

Nếu một trang nêu: “Sự kiện diễn ra tại số 20 đường Minh Họa”, đó có thể chỉ là **địa điểm sự kiện**. Trừ khi địa điểm ấy được đưa ra với vai trò thông tin liên hệ của tác giả hoặc đơn vị chịu trách nhiệm cho tài liệu, không nên bọc nó trong `address`.

Ngược lại, một trang liên hệ doanh nghiệp có thể đưa cả địa chỉ văn phòng, email, điện thoại và website vào `address`, vì tất cả đều là **kênh liên lạc của đơn vị đứng sau trang**. Ngữ nghĩa ở đây là *liên hệ ai*, không phải *có xuất hiện tên đường hay không*.

## 2. Phạm vi ngữ nghĩa: `article` gần nhất hay `body`?

Điểm quan trọng nhất khi đọc `address` là lần theo cấu trúc tổ tiên trong DOM.

| Vị trí của `address` | Thông tin liên hệ dành cho ai? |
| --- | --- |
| Trong `<article>` | Đối tượng/tác giả chịu trách nhiệm cho **bài viết độc lập đó**. |
| Trong `<footer>` nằm bên trong một `<article>` | Vẫn thuộc **bài viết** vì tổ tiên `article` là gần nhất. |
| Trong `<footer>` của trang, ngoài mọi `<article>` | **Toàn tài liệu** vì tổ tiên phù hợp là `body`. |
| Trong `<section>` nhưng không nằm trong `article` | Vẫn hướng đến **toàn tài liệu**; bản thân `section` không tạo phạm vi liên hệ riêng cho `address`. |
| Trong `<aside>` nhưng không nằm trong `article` | Vẫn dựa trên `body`; `aside` không tự trở thành đối tượng liên hệ theo quy tắc này. |

### Ví dụ: hai khối liên hệ trên cùng một trang

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tìm hiểu cấu trúc HTML</title>
</head>
<body>
  <header>
    <h1>Thư viện bài học HTML</h1>
  </header>

  <main>
    <article aria-labelledby="ten-bai">
      <h2 id="ten-bai">Cấu trúc của một tài liệu</h2>
      <p>
        Một tài liệu HTML có cấu trúc giúp nội dung dễ đọc
        và dễ sử dụng với công nghệ hỗ trợ.
      </p>

      <footer>
        <address>
          Liên hệ tác giả bài này:
          <a href="mailto:tacgia@example.org">tacgia@example.org</a>.
        </address>
      </footer>
    </article>
  </main>

  <footer>
    <address>
      Liên hệ đơn vị vận hành trang:
      <a href="mailto:hotro@example.org">hotro@example.org</a>.
    </address>
  </footer>
</body>
</html>
```

Hai phần tử `address` ở đây không trùng vai trò:

1. `address` trong `article > footer` là kênh **liên hệ tác giả bài học**.
2. `address` trong `body > footer` là kênh **liên hệ đơn vị vận hành toàn trang**.

Thứ tự và vị trí trong DOM tạo ra sự khác biệt, chứ không phải kiểu chữ. Trình duyệt thường hiển thị `address` bằng chữ nghiêng, nhưng CSS có thể thay đổi giao diện mà không làm thay đổi phạm vi ngữ nghĩa. Với người dùng, lời nhãn “Liên hệ tác giả bài này” và “Liên hệ đơn vị vận hành trang” cũng giúp phân biệt hai địa chỉ, kể cả khi họ không biết quy tắc DOM.

### Trường hợp có `article` lồng nhau

Nếu một `article` nằm trong `article` khác, thông tin trong `address` được gắn với **`article` gần nhất**, không tự áp dụng cho tất cả bài viết phía ngoài. Vì vậy, khi viết trang có nhiều bài viết, phản hồi hoặc mục độc lập, hãy đặt kênh liên hệ ngay trong bài mà nó thuộc về.

```html
<article>
  <h2>Bài hướng dẫn chính</h2>
  <p>Nội dung bài viết.</p>

  <article>
    <h3>Phản hồi của biên tập viên</h3>
    <p>Đã bổ sung ví dụ thực tế.</p>
    <address>
      Liên hệ người viết phản hồi:
      <a href="mailto:phanhoi@example.org">phanhoi@example.org</a>
    </address>
  </article>
</article>
```

Trong ví dụ này, `address` nói về **người viết phản hồi**, vì `article` phản hồi là tổ tiên gần nhất. Đừng suy rằng nó cung cấp địa chỉ liên hệ của tác giả bài hướng dẫn chính.

## 3. Khi nào dùng và không dùng `address`?

Một câu hỏi thực hành: **“Thông tin này là cách liên lạc với người/tổ chức chịu trách nhiệm cho bài viết hoặc tài liệu đang chứa nó, hay chỉ là dữ kiện được nhắc tới?”**

| Tình huống | Nên dùng `address`? | Lý do |
| --- | --- | --- |
| Email tác giả nằm trong chân một bài `article` | Có | Đây là liên hệ của bài viết gần nhất. |
| Email hỗ trợ/website liên hệ của đơn vị vận hành nằm ở chân trang | Có | Đây là liên hệ cho toàn tài liệu. |
| Thông tin liên hệ của một tác giả trong bài tiểu sử độc lập | Có thể | Hợp lý nếu bài tiểu sử là `article` mô tả người đó và thông tin thực sự là kênh liên hệ của người/tổ chức liên quan. |
| Địa chỉ giao hàng khách nhập trong đơn mua hàng | Không | Đây là **dữ liệu của giao dịch**, không phải kênh liên hệ của tài liệu/bài viết. |
| Địa điểm tổ chức buổi học | Thường không | Đó là **địa điểm sự kiện**, không mặc nhiên là thông tin liên hệ của tài liệu. |
| Một địa chỉ xuất hiện trong câu trích dẫn lịch sử | Không | Nó là nội dung được trích dẫn hoặc mô tả, không phải cách liên hệ người chịu trách nhiệm trang. |
| Danh sách chi nhánh, mỗi chi nhánh chỉ ghi địa chỉ địa lý | Không tự động | Cần xác định liệu mỗi mục thực sự cung cấp **kênh liên hệ** trong phạm vi bài viết thích hợp hay chỉ liệt kê địa điểm. |
| Giờ mở cửa, bản đồ hoặc tọa độ điểm đến | Không tự động | Đây là dữ liệu địa điểm hoặc lịch trình; không vì có vị trí địa lý mà trở thành `address`. |

### Ví dụ không phù hợp: địa điểm buổi học

```html
<!-- Không nên dùng address chỉ vì có một địa chỉ đường phố -->
<p>
  Buổi học diễn ra tại:
  <address>Phòng 205, Tòa nhà Minh Họa.</address>
</p>
```

Ngoài việc dùng sai mục đích, mã trên còn không đúng mô hình nội dung vì phần tử `p` không được chứa `address` (đây là phần tử flow, không thuộc phrasing content); trình phân tích HTML có thể tự đóng `p` sớm hơn người viết nghĩ.

Cách viết dễ hiểu hơn:

```html
<section aria-labelledby="dia-diem">
  <h2 id="dia-diem">Địa điểm buổi học</h2>
  <p>Phòng 205, Tòa nhà Minh Họa.</p>
</section>
```

Nếu cần các thuộc tính riêng như giờ bắt đầu, tên địa điểm và hướng dẫn di chuyển, hãy trình bày bằng đoạn văn hoặc danh sách mô tả, và dùng `<time datetime="...">` cho ngày/giờ. Nếu người dùng cần mở đường đi, có thể cung cấp liên kết bản đồ thật với nhãn rõ ràng. **Chức năng bản đồ và ngữ nghĩa liên hệ là hai việc khác nhau**.

### Ví dụ đúng: liên hệ của đơn vị đứng sau trang

```html
<footer>
  <address>
    <p>Đơn vị vận hành: Trung tâm Ví dụ.</p>
    <p>
      Văn phòng: Tầng 3, Tòa nhà Minh Họa,
      Thành phố Hồ Chí Minh.
    </p>
    <p>
      Email:
      <a href="mailto:lienhe@example.org">lienhe@example.org</a>
    </p>
  </address>
</footer>
```

Trong trường hợp này, địa chỉ văn phòng là **một phần thông tin liên hệ của đơn vị vận hành trang**, nên đặt trong `address` là hợp lý. `<p>` giúp phân chia các mục thông tin mà không dùng nhiều `<br>` để tạo khoảng cách.

## 4. Viết nội dung bên trong `address` cho đúng HTML

`address` chứa **nội dung dạng flow** dùng để trình bày thông tin liên hệ, nhưng có các ràng buộc: không chứa trực tiếp hay gián tiếp một `<address>` khác, không chứa các phần tử heading (`h1`–`h6`, `hgroup`), không chứa các phần tử sectioning như `article`, `aside`, `nav`, `section`, và không chứa `header` hoặc `footer`.

Nên làm:

```html
<section aria-labelledby="lien-he">
  <h2 id="lien-he">Thông tin liên hệ</h2>
  <address>
    <p>Nhóm hỗ trợ tài liệu HTML</p>
    <p>Email: <a href="mailto:hotro@example.org">hotro@example.org</a></p>
    <p>Website: <a href="https://example.org">Trang hỗ trợ</a></p>
  </address>
</section>
```

Ở đây tiêu đề `h2` nằm **bên ngoài** `address`, dù cả hai cùng nằm trong `section`. Các đoạn văn `p` và liên kết `a` bên trong là hợp lệ.

Không nên làm:

```html
<!-- Sai: chứa heading và address lồng nhau -->
<address>
  <h2>Liên hệ</h2>
  <address>
    <a href="mailto:hotro@example.org">hotro@example.org</a>
  </address>
</address>
```

Nếu muốn tách thông tin của nhiều người hoặc nhiều đơn vị, hãy dùng nhiều mục có ngữ nghĩa phù hợp **bên ngoài `address`**, thay vì lồng `address` vào nhau. `address` không tạo phạm vi liên hệ mới cho mọi loại vùng nội dung; phạm vi gắn với `article` hoặc `body` như đã giải thích.

### Dùng `<br>` trong địa chỉ bưu chính khi cần

Địa chỉ bưu chính đôi khi cần giữ **các dòng có ý nghĩa** để dễ đọc:

```html
<address>
  Bộ phận chăm sóc khách hàng<br>
  Tầng 3, Tòa nhà Minh Họa<br>
  Thành phố Hồ Chí Minh<br>
  Email: <a href="mailto:hotro@example.org">hotro@example.org</a>
</address>
```

`<br>` thể hiện ngắt dòng trong cùng một nội dung, phù hợp khi cần giữ định dạng địa chỉ. Nó không phải cách tạo khoảng cách dọc: không dùng `<br><br><br>` để thay `margin`, `padding` hoặc `gap` của CSS. Nếu mỗi nhóm thông tin là một đoạn ý riêng, nhiều `<p>` thường rõ ràng hơn.

## 5. Email, điện thoại và liên kết liên hệ

Bên trong `address`, liên kết HTML vẫn sử dụng cú pháp `<a href="...">`. Chúng phải có **tên liên kết dễ hiểu** để người dùng bàn phím và trình đọc màn hình xác định mục đích.

| Cách liên hệ | Cú pháp ví dụ | Lưu ý |
| --- | --- | --- |
| Email | `<a href="mailto:hotro@example.org">hotro@example.org</a>` | `mailto:` yêu cầu ứng dụng email phù hợp; không bảo đảm thiết bị đã cấu hình ứng dụng đó. |
| Điện thoại | `<a href="tel:+12025550142">+1 202 555 0142</a>` | `tel:` có thể mở ứng dụng gọi điện khi được hỗ trợ; dùng số chuẩn cho URI, hiển thị số dễ đọc. Số trên chỉ để minh họa. |
| Website | `<a href="https://example.org/lien-he">Biểu mẫu liên hệ</a>` | Liên kết phải trỏ tới trang thật khi triển khai. |
| Hồ sơ công khai | `<a href="https://example.org/nhom-bien-tap">Hồ sơ nhóm biên tập</a>` | Nhãn mô tả rõ trang đích; không chỉ ghi “Bấm vào đây”. |

Một khối liên hệ có nhiều kênh:

```html
<address>
  <p>Nhóm hỗ trợ WEB_HTML</p>
  <ul>
    <li>
      Email:
      <a href="mailto:hotro@example.org">hotro@example.org</a>
    </li>
    <li>
      Điện thoại:
      <a href="tel:+12025550142">+1 202 555 0142 (số minh họa)</a>
    </li>
    <li>
      <a href="https://example.org/lien-he">Mở trang liên hệ</a>
    </li>
  </ul>
</address>
```

`<ul>` và `<li>` phù hợp khi trình bày **danh sách các phương thức liên hệ**; chúng vẫn rõ ràng khi tắt CSS. Nếu số điện thoại hoặc hộp thư chỉ là dữ liệu được nhắc tới trong một câu chuyện, không vì có `tel:` hay `mailto:` mà cả đoạn tự trở thành thông tin liên hệ của tác giả bài viết.

### `mailto:` với tiêu đề thư

Có thể cung cấp tiêu đề thư mặc định:

```html
<a href="mailto:hotro@example.org?subject=Hoi%20ve%20HTML">
  Gửi câu hỏi về HTML
</a>
```

Khoảng trắng trong giá trị tham số URL được mã hóa thành `%20`. Nếu đưa nhiều tham số như `subject` và `body` vào thuộc tính HTML, dấu `&` phân cách tham số cần viết thành `&amp;` trong mã nguồn:

```html
<a href="mailto:hotro@example.org?subject=Hoi%20ve%20HTML&amp;body=Xin%20chao">
  Soạn email
</a>
```

Nội dung mặc định trong liên kết `mailto:` chỉ là **gợi ý cho ứng dụng thư**, không bảo đảm email đã được gửi. Không đặt thông tin nhạy cảm hoặc dữ liệu người dùng vào URL liên hệ nếu không có lý do rõ ràng. Nếu ứng dụng email không có sẵn, địa chỉ email hiện dưới dạng chữ giúp người dùng chép hoặc sử dụng cách liên hệ khác.

### `href`, `target` và nhãn liên kết

Chỉ viết:

```html
<p>Liên hệ: hotro@example.org</p>
```

vẫn truyền tải được địa chỉ email. Thêm `<a href="mailto:...">` giúp người dùng kích hoạt hành động liên hệ bằng bàn phím hoặc thao tác chạm. Đừng thay liên kết thật bằng:

```html
<!-- Chưa có hành vi liên kết gốc -->
<span onclick="moEmail()">hotro@example.org</span>
```

`span` không có hành vi liên kết và điều hướng bàn phím như `a[href]`; nó còn phụ thuộc hoàn toàn vào JavaScript. Dùng phần tử gốc giúp trang vẫn sử dụng được khi JavaScript tải lỗi.

Nếu liên kết mở trang bên ngoài, thông thường không cần ép mở tab mới. Khi có lý do phải dùng `target="_blank"`, nên cân nhắc thông báo điều đó trong nhãn hoặc văn bản xung quanh để người dùng không bị bất ngờ.

## 6. Phân biệt `address`, địa chỉ giao hàng và metadata có cấu trúc

Trong một ứng dụng web, cùng cụm từ “địa chỉ” có thể chỉ nhiều thứ:

- **Thông tin liên hệ của chủ tài liệu:** sử dụng `address` nếu đúng phạm vi `article`/`body`.
- **Địa chỉ giao hàng của khách:** sử dụng biểu mẫu có `<label>`, `<input>`, `<fieldset>` khi phù hợp; `address` không phải phần tử bao mặc định của dữ liệu nhập.
- **Địa điểm một sự kiện:** trình bày bằng `<p>`, `<dl>`, `<time>` và liên kết bản đồ khi cần.
- **Dữ liệu máy đọc về địa chỉ:** có thể được mô tả bằng microdata, RDFa hoặc JSON-LD theo từ vựng thích hợp; đó là **mô hình dữ liệu có cấu trúc**, khác với ngữ nghĩa của phần tử HTML `address`.

Ví dụ biểu mẫu địa chỉ giao hàng:

```html
<form action="/dat-hang" method="post">
  <fieldset>
    <legend>Địa chỉ giao hàng</legend>

    <label for="nguoi-nhan">Tên người nhận</label>
    <input id="nguoi-nhan" name="nguoi-nhan"
           autocomplete="shipping name" required>

    <label for="duong">Địa chỉ đường phố</label>
    <input id="duong" name="duong"
           autocomplete="shipping street-address" required>

    <button type="submit">Tiếp tục</button>
  </fieldset>
</form>
```

Không cần bọc form bằng `address`: đây là thông tin người mua nhập cho đơn hàng, không phải **kênh liên hệ của tài liệu**. Giá trị `autocomplete` giúp trình duyệt gợi ý dữ liệu khi phù hợp; các trường `name` xác định dữ liệu gửi đi. Địa chỉ `/dat-hang` chỉ là endpoint minh họa, cần có máy chủ xử lý trong ứng dụng thật.

Tương tự, nếu hệ thống cần đánh dấu tổ chức có địa chỉ bưu chính theo Schema.org, thuộc tính `PostalAddress` là khái niệm dữ liệu khác với thẻ HTML `<address>`. Không suy rằng chỉ cần dùng thẻ `address` thì trình thu thập dữ liệu đã có đủ quốc gia, mã bưu chính hoặc cấu trúc địa chỉ theo Schema.org.

## 7. Thiết kế khối liên hệ dễ tiếp cận và bền vững

Một trang có thông tin liên hệ cần hoạt động tốt trên điện thoại, với bàn phím và trong điều kiện mạng không ổn định. Mẫu sau kết hợp **cấu trúc HTML rõ ràng**, **kênh liên hệ dùng liên kết gốc** và **CSS nhẹ**:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Liên hệ nhóm học HTML</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    .contact {
      padding: 1rem;
      border: 1px solid #999;
      border-radius: 0.5rem;
    }

    address { font-style: normal; }
    address ul { padding-inline-start: 1.5rem; }
    address a { overflow-wrap: anywhere; }
    a:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Tài liệu WEB_HTML</h1>
    <p>Học xây dựng trang có ngữ nghĩa và dễ tiếp cận.</p>
  </header>

  <main>
    <h2>Cần hỗ trợ?</h2>
    <p>
      Nếu gặp lỗi trong bài học, hãy liên hệ nhóm biên soạn
      và mô tả ngắn nội dung cần hỗ trợ.
    </p>
  </main>

  <footer class="contact">
    <h2>Liên hệ đơn vị vận hành</h2>
    <address>
      <p>Nhóm biên soạn WEB_HTML</p>
      <ul>
        <li>
          Email:
          <a href="mailto:hotro@example.org">hotro@example.org</a>
        </li>
        <li>
          <a href="https://example.org/lien-he">
            Trang gửi yêu cầu hỗ trợ
          </a>
        </li>
      </ul>
    </address>
  </footer>
</body>
</html>
```

Trong mẫu này:

1. `h1` và `h2` là tiêu đề thật, nằm ngoài `address`; `<main>` chứa nội dung chính của trang.
2. `footer` nằm trực tiếp trong `body`, nên `address` áp dụng cho toàn tài liệu.
3. Liên kết email và website có **nhãn dễ hiểu**, hoạt động được bằng `Tab`/`Enter` mà không cần mã JavaScript.
4. `font-style: normal` chỉ đổi cách vẽ chữ của `address`, không làm mất ngữ nghĩa liên hệ.
5. `overflow-wrap: anywhere` giảm nguy cơ địa chỉ email hoặc URL dài gây tràn màn hình hẹp.
6. Nếu CSS không tải, nội dung vẫn theo thứ tự HTML và trình duyệt vẫn nhận diện tiêu đề, danh sách và liên kết; nếu dịch vụ email hoặc website đích không mở được, người dùng vẫn nhìn thấy địa chỉ email dạng chữ.

Không nên đưa toàn bộ thông tin liên hệ thiết yếu vào ảnh hoặc một nút chỉ hoạt động khi script tải xong. Với biểu tượng điện thoại/email, cần tên liên kết bằng chữ hoặc tên truy cập được rõ ràng; hình ảnh chỉ mang tính trang trí có thể dùng `alt=""` khi đã có nhãn văn bản.

### `<address>` không thay thế tên liên kết và nhãn nội dung

Ví dụ này khó hiểu đối với người dùng không nhìn thấy biểu tượng:

```html
<!-- Tên liên kết không nói rõ kênh liên hệ -->
<address>
  <a href="mailto:hotro@example.org">Nhấn vào đây</a>
</address>
```

Nên viết:

```html
<address>
  <a href="mailto:hotro@example.org">
    Gửi email đến nhóm hỗ trợ
  </a>
</address>
```

Ngữ nghĩa `address` bổ sung bối cảnh, còn **nội dung liên kết** vẫn cần nói rõ người dùng sẽ làm gì. Khi có nhiều nhóm liên hệ khác nhau, viết nhãn đầy đủ như “Liên hệ tác giả bài viết” và “Liên hệ bộ phận hỗ trợ kỹ thuật”.

## 8. Đọc DOM và kiểm tra tính đúng đắn

Trình duyệt phân tích HTML thành **DOM**. Đối với `address`, mô hình DOM quyết định phần tử thuộc `article` nào hay thuộc `body`:

```text
body
├── header
├── main
│   └── article
│       ├── h2
│       └── footer
│           └── address  ← Liên hệ của bài article
└── footer
    └── address          ← Liên hệ của tài liệu
```

Nếu lồng `address` vào `p` sai mô hình nội dung, HTML parser có thể thay đổi cây DOM so với cách thụt lề trong mã nguồn. Vì vậy, đừng chỉ quan sát màn hình: hãy mở bảng Elements trong DevTools để kiểm tra cây phần tử thực sự, đặc biệt khi CSS khiến các khối trông giống nhau.

Khi tự kiểm thử:

1. **Xác định phạm vi:** từ từng `address`, đi ngược lên cha đến khi gặp `article` hoặc `body` đầu tiên. Địa chỉ có thực sự liên hệ với đối tượng đó không?
2. **Kiểm tra HTML hợp lệ:** bên trong `address` có `h1`–`h6`, `section`, `article`, `nav`, `aside`, `header`, `footer` hoặc `address` lồng nhau không?
3. **Thử bàn phím:** nhấn `Tab` và `Enter` với từng liên kết email, điện thoại, trang hỗ trợ; có focus rõ ràng và nhãn dễ hiểu không?
4. **Kiểm tra đích liên kết:** URI `mailto:`/`tel:` có đúng cú pháp và thông tin liên hệ đang dùng thật khi triển khai không? Đường dẫn web có tồn tại không?
5. **Tắt CSS hoặc làm chậm mạng:** người dùng vẫn đọc được tên đơn vị, email và hình thức hỗ trợ chứ? Có phụ thuộc ảnh biểu tượng, script hoặc API bên ngoài để biết cách liên hệ không?
6. **Màn hình nhỏ và phóng to:** email dài có tự ngắt hoặc cuộn hợp lý, liên kết có thể được chọn và không bị che bởi lớp phủ không?
7. **Kiểm tra ngữ nghĩa:** một địa chỉ địa lý chỉ làm nhiệm vụ mô tả địa điểm có đang bị gắn nhầm `address` không?

Trong DevTools, có thể kiểm tra tổ tiên `article` hoặc `body` gần nhất của một phần tử `address` bằng JavaScript:

```js
const diaChi = document.querySelector("address");
const phamVi = diaChi?.closest("article, body");
console.log(phamVi?.tagName);
```

Đây là mẹo **kiểm tra cấu trúc**, không phải yêu cầu phải viết JavaScript để phần tử `address` hoạt động. Nếu trang có nhiều `address`, duyệt qua từng phần tử và đối chiếu nội dung với phạm vi tương ứng. Tác dụng của `closest()` trong ví dụ là tìm phần tử phù hợp gần nhất trên đường đi lên trong DOM.

## 9. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `address` cho mọi địa chỉ đường phố trong bài viết | Dữ liệu địa điểm bị gắn nhầm thành liên hệ của bài hoặc trang. | Dùng đoạn văn, danh sách hoặc cấu trúc dữ liệu địa điểm phù hợp. |
| Đặt liên hệ tác giả ngoài `article` khi trang có nhiều bài | Có thể mang phạm vi toàn tài liệu, khó biết liên hệ thuộc bài nào. | Đặt `address` trong đúng `article`. |
| Đặt liên hệ đơn vị vận hành vào trong `article` chỉ vì muốn nó ở gần nội dung | Phạm vi ngữ nghĩa chuyển sang bài viết thay vì trang. | Đưa khối liên hệ của trang ra ngoài mọi `article`. |
| Cho `h2` hoặc `footer` vào bên trong `address` | Sai mô hình nội dung của phần tử. | Đặt tiêu đề/khối chân trang bên ngoài `address`. |
| Bọc `address` trực tiếp trong `p` | Sai mô hình nội dung; parser có thể đóng `p` trước vị trí mong đợi. | Đặt `address` là khối riêng. |
| Lồng nhiều `address` vào nhau | Sai ràng buộc nội dung; không tạo những phạm vi liên hệ đúng như kỳ vọng. | Dùng phần tử chứa khác và đặt `address` theo từng đối tượng thích hợp. |
| Đưa số điện thoại vào một `div` có `onclick` | Thiếu hành vi liên kết gốc khi dùng bàn phím hoặc khi JS lỗi. | Dùng `<a href="tel:...">`. |
| Dùng CSS để hiển thị biểu tượng liên hệ mà không có nhãn | Khi CSS/ảnh lỗi hoặc công nghệ hỗ trợ không nhận được biểu tượng, người dùng không biết cách liên hệ. | Luôn có nhãn văn bản hoặc tên truy cập được. |
| Nghĩ `address` tự xác minh email, số điện thoại hoặc vị trí trên bản đồ | HTML không thực hiện việc xác minh hay gửi yêu cầu. | Kiểm tra dữ liệu và các đích liên kết trong quy trình vận hành. |

## 10. Bài tập thực hành và tự đối chiếu

### Bài 1: Xác định phạm vi của `address`

Cho mã:

```html
<main>
  <article>
    <h2>Bài học về biểu mẫu</h2>
    <p>Nội dung bài học.</p>
    <footer>
      <address>
        Tác giả: <a href="mailto:an@example.org">an@example.org</a>
      </address>
    </footer>
  </article>
</main>

<footer>
  <address>
    Hỗ trợ trang: <a href="mailto:hotro@example.org">hotro@example.org</a>
  </address>
</footer>
```

Hỏi: `address` thứ nhất và thứ hai lần lượt mô tả liên hệ cho đối tượng nào? Nếu chuyển `address` thứ hai vào trong `article`, ý nghĩa sẽ thay đổi ra sao?

### Bài 2: Chọn phần tử phù hợp

Phân loại từng trường hợp thành **nên dùng `address`** hoặc **không nên dùng `address`**; giải thích lý do:

1. Email của nhóm chịu trách nhiệm biên soạn ở chân một bài viết độc lập.
2. Địa chỉ giao hàng khách nhập vào biểu mẫu đặt hàng.
3. Địa chỉ văn phòng, số điện thoại và email ở mục liên hệ của trang tổ chức.
4. Địa chỉ một phòng học được mô tả trong lịch sự kiện.

### Bài 3: Sửa HTML sai

```html
<p>
  <address>
    <h2>Liên hệ</h2>
    <span onclick="openMail()">hotro@example.org</span>
  </address>
</p>
```

Hãy viết lại để hợp lệ về HTML, có tiêu đề đúng vị trí và liên kết email có thể hoạt động mà không cần JavaScript.

### Bài 4: Kiểm tra khi mạng chậm

Một trang chỉ hiện biểu tượng email sau khi một script tải xong. Người dùng tắt JavaScript thì không biết cách liên hệ hỗ trợ. Hãy đề xuất cách viết **HTML ban đầu** để vẫn có tên đơn vị và địa chỉ email đọc được, sau đó mới bổ sung giao diện đẹp bằng CSS.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Khối đầu thuộc bài `article` về biểu mẫu; khối thứ hai thuộc `body`/toàn tài liệu. Chuyển khối thứ hai vào `article` sẽ khiến nó được diễn giải là liên hệ của bài viết gần nhất, dù văn bản của nó vẫn ghi “Hỗ trợ trang”.

**Bài 2:** (1) Có; (2) Không vì là dữ liệu giao hàng trong form; (3) Có nếu đây là thông tin liên hệ của đơn vị đứng sau toàn trang; (4) Không nếu chỉ là vị trí diễn ra sự kiện.

**Bài 3:** Một lời giải khi khối liên hệ thuộc toàn trang:

```html
<section aria-labelledby="tieu-de-lien-he">
  <h2 id="tieu-de-lien-he">Liên hệ</h2>
  <address>
    <a href="mailto:hotro@example.org">hotro@example.org</a>
  </address>
</section>
```

`section` được đặt **ngoài** `address`, `h2` cũng không nằm trong `address`; liên kết `a[href]` không cần `onclick`.

**Bài 4:** Có thể đưa đoạn sau vào HTML do máy chủ trả về:

```html
<footer>
  <address>
    <p>Nhóm hỗ trợ học tập</p>
    <p>
      Email:
      <a href="mailto:hotro@example.org">hotro@example.org</a>
    </p>
  </address>
</footer>
```

CSS chỉ làm thay đổi cách trình bày. Khi script lỗi, người dùng vẫn xem được địa chỉ và dùng liên kết email gốc.

</details>

## Ghi nhớ

- **`address` là thông tin liên hệ**, không phải thẻ cho mọi địa chỉ địa lý hoặc địa chỉ giao hàng.
- Phạm vi của nó được xác định bởi **`article` gần nhất**, hoặc bởi **`body`** nếu không có `article` tổ tiên.
- Có thể dùng đoạn văn, danh sách và liên kết bên trong; **không lồng heading, sectioning content, `header`, `footer` hoặc `address` khác** vào trong nó.
- Dùng `<a href="mailto:...">` và `<a href="tel:...">` cho kênh liên hệ phù hợp; đặt nhãn liên kết rõ nghĩa và xác minh đích khi triển khai.
- Nội dung liên hệ quan trọng nên hiện diện ngay trong HTML có ngữ nghĩa, để trang vẫn dùng được khi CSS, JavaScript hoặc dịch vụ ngoài gặp lỗi.

Chọn `address` dựa vào **quan hệ giữa thông tin liên hệ và tài liệu chứa nó**. Khi cấu trúc HTML khớp với ý nghĩa thực tế, người đọc dễ xác định đúng đối tượng cần liên hệ và tài liệu tiếp tục hữu ích trên nhiều thiết bị, với nhiều cách tương tác khác nhau.
