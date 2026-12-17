# Thuộc tính `id`, tính duy nhất và liên kết tới vị trí trong tài liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `id` là thuộc tính HTML toàn cục và phân biệt `id` với `class` cũng như `name`.
- Đặt giá trị `id` hợp lệ, có ý nghĩa và **duy nhất trong một tài liệu**.
- Tạo liên kết `href="#..."` đến một vị trí trong cùng trang và liên kết từ trang khác đến đúng mục nội dung.
- Dùng `id` để kết nối phần tử với nhãn biểu mẫu, mô tả hỗ trợ và mã CSS/JavaScript khi thích hợp.
- Phát hiện tác hại của `id` trùng hoặc thay đổi tùy tiện đối với điều hướng, DOM và khả năng tiếp cận.
- Thiết kế liên kết đến nội dung hoạt động được khi CSS hoặc JavaScript chưa tải xong.

## 1. `id` là gì?

Trong HTML, `id` là một **thuộc tính toàn cục** (*global attribute*): có thể khai báo trên hầu hết các phần tử HTML, từ tiêu đề, đoạn văn, liên kết đến trường nhập liệu. Nó cung cấp một định danh cho **một phần tử cụ thể** trong tài liệu.

```html
<h2 id="gia-thue">Giá thuê</h2>
<p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
```

Ở đây, `gia-thue` là giá trị `id` của phần tử `h2`. Trình duyệt, liên kết trong URL, CSS, JavaScript và một số thuộc tính hỗ trợ tiếp cận có thể dùng giá trị này để tham chiếu đến phần tử.

Quy tắc nền tảng: **trong cùng một tài liệu, mỗi giá trị `id` chỉ nên xuất hiện trên một phần tử; theo yêu cầu HTML, giá trị đó phải duy nhất trong cây tài liệu**. Hai phần tử khác nhau không được cùng mang `id="gia-thue"`.

```html
<!-- Hợp lệ: hai phần tử có hai ID khác nhau -->
<h2 id="gia-thue">Giá thuê</h2>
<h2 id="tien-coc">Tiền cọc</h2>

<!-- Sai: hai phần tử dùng lại cùng một ID -->
<h2 id="gia-thue">Giá thuê</h2>
<h2 id="gia-thue">Tiền cọc</h2>
```

Tính duy nhất được xét **trong từng tài liệu HTML**. Một trang khác có thể dùng lại `id="gia-thue"` vì đó là tài liệu khác. Nếu giao diện dựng các thẻ phòng lặp lại trên **cùng trang**, mỗi thẻ phải có ID riêng, chẳng hạn `phong-101`, `phong-102`.

### Giá trị `id` hợp lệ và dễ bảo trì

Giá trị `id` phải không rỗng và không chứa **khoảng trắng ASCII** như dấu cách, tab hoặc xuống dòng. Giá trị có phân biệt chữ hoa và chữ thường: `id="Gia-Thue"` và `id="gia-thue"` là hai giá trị khác nhau.

```html
<section id="thong-tin-phong">...</section>  <!-- Nên dùng -->
<section id="room-101">...</section>        <!-- Nên dùng -->

<section id="thong tin phong">...</section>  <!-- Không hợp lệ: có dấu cách -->
<section id="">...</section>                 <!-- Không hợp lệ: rỗng -->
```

HTML cho phép nhiều ký tự khác ngoài khoảng trắng ASCII, kể cả chữ có dấu hoặc giá trị bắt đầu bằng chữ số. Tuy nhiên, một số giá trị cần được **escape** khi dùng trong bộ chọn CSS. Để dễ viết CSS, JavaScript và đường dẫn, trong các ví dụ thông thường nên chọn ID mô tả bằng chữ Latin không dấu, chữ số, dấu gạch nối (`-`) hoặc gạch dưới (`_`), bắt đầu bằng chữ cái; chẳng hạn `bang-gia-2026`.

Không cần gắn `id` lên mọi phần tử. Hãy thêm khi thực sự cần định danh phần tử để liên kết, gắn nhãn, tham chiếu hoặc thao tác.

## 2. `id` khác `class` và `name` như thế nào?

| Thuộc tính | Ý nghĩa chính | Có thể lặp cùng giá trị trên nhiều phần tử? | Ví dụ |
| --- | --- | --- | --- |
| `id` | Nhận diện một phần tử cụ thể trong tài liệu. | **Không.** | `<h2 id="tien-coc">...` |
| `class` | Nhóm các phần tử để áp dụng kiểu hoặc hành vi chung. | **Có.** | `<article class="the-phong">...` |
| `name` | Tên điều khiển biểu mẫu, thường dùng làm khóa khi gửi dữ liệu; còn có vai trò ở một số phần tử khác. | Tùy ngữ cảnh; nhiều trường biểu mẫu có thể cùng `name`. | `<input name="khu_vuc">` |

Ví dụ với danh sách phòng:

```html
<article id="phong-101" class="the-phong">
  <h2>Phòng 101</h2>
  <p>Giá: 5.000.000 đồng/tháng.</p>
</article>

<article id="phong-102" class="the-phong">
  <h2>Phòng 102</h2>
  <p>Giá: 5.500.000 đồng/tháng.</p>
</article>
```

Cả hai bài giới thiệu dùng chung `class="the-phong"` để nhận cùng kiểu hiển thị, nhưng mỗi bài có `id` riêng để người đọc có thể mở đường dẫn đến đúng phòng. Nếu chỉ cần trang trí hàng loạt thẻ giống nhau, `class` phù hợp hơn `id`.

Ở biểu mẫu, `id` giúp kết nối phần tử với nhãn, còn `name` xác định tên dữ liệu gửi đi:

```html
<form action="/tim-kiem" method="get">
  <label for="khu-vuc">Khu vực</label>
  <input id="khu-vuc" name="district" type="search">
  <button type="submit">Tìm phòng</button>
</form>
```

Khi gửi biểu mẫu này, khóa dữ liệu là `district`, **không phải** `khu-vuc`. Đổi `id` không tự đổi tên trường gửi về máy chủ.

## 3. Từ `id` đến liên kết vị trí bằng dấu `#`

Phần sau dấu `#` trong một URL gọi là **fragment** (đoạn định vị). Trên trang HTML, fragment thường được dùng để tham chiếu đến phần tử có `id` tương ứng, cho phép trình duyệt chuyển đến vị trí đó.

```html
<nav aria-label="Mục lục">
  <a href="#tong-quan">Tổng quan</a>
  <a href="#gia-thue">Giá thuê</a>
  <a href="#lien-he">Liên hệ</a>
</nav>

<main>
  <section aria-labelledby="tong-quan">
    <h2 id="tong-quan">Tổng quan</h2>
    <p>Thông tin chung về phòng.</p>
  </section>

  <section aria-labelledby="gia-thue">
    <h2 id="gia-thue">Giá thuê</h2>
    <p>Giá tham khảo: 5.000.000 đồng/tháng.</p>
  </section>

  <section aria-labelledby="lien-he">
    <h2 id="lien-he">Liên hệ</h2>
    <p>Liên hệ qua thông tin được cung cấp trên trang.</p>
  </section>
</main>
```

Khi người dùng chọn **Giá thuê**, liên kết `href="#gia-thue"` tham chiếu đến `<h2 id="gia-thue">`. Trình duyệt thường cuộn tới mục đó và cập nhật fragment của URL thành `#gia-thue`. Người dùng có thể sao chép URL chứa fragment để chia sẻ đúng mục nội dung; thao tác quay lại/tiến tới cũng có thể đi qua các trạng thái điều hướng này.

**Không cần đặt liên kết đích trên phần tử `<a>`.** Mọi phần tử HTML phù hợp có `id` đều có thể trở thành đích của fragment, như `h2`, `section`, `main`, `table` hoặc `figure`.

### Liên kết trong trang và từ trang khác

```html
<!-- Từ một vị trí đến một mục trong chính trang hiện tại -->
<a href="#cau-hoi-thuong-gap">Đến câu hỏi thường gặp</a>

<!-- Từ trang khác đến một mục của trang chi tiết -->
<a href="/phong/101#gia-thue">Xem giá thuê phòng 101</a>
```

Ví dụ thứ hai giả định đường dẫn `/phong/101` trả về trang HTML có phần tử `id="gia-thue"`. Khi mở trực tiếp URL `/phong/101#gia-thue`, trình duyệt tải trang rồi định vị đến mục nếu phần tử đích tồn tại trong tài liệu. **Fragment không được gửi trong yêu cầu HTTP đến máy chủ**; trình duyệt dùng nó ở phía người dùng.

Nếu `id` bị đổi thành `bang-gia` mà các liên kết vẫn trỏ `#gia-thue`, đường dẫn cũ không còn tìm đúng đích. Vì vậy, các ID đã được dùng trong URL chia sẻ hoặc tài liệu bên ngoài nên được xem như một phần của giao diện công khai, hạn chế đổi tùy tiện.

### Trường hợp đặc biệt

- `href="#"` không chỉ đến một phần tử có ID cụ thể; đừng dùng nó làm nút giả cho hành động JavaScript. Dùng `<button>` cho hành động trên trang.
- URL có fragment chứa ký tự đặc biệt hoặc tiếng Việt có dấu có thể được trình duyệt mã hóa trong thanh địa chỉ. Dùng ID đơn giản, ổn định sẽ dễ chia sẻ và kiểm tra hơn.
- Nếu phần tử đích chỉ được tạo **sau** khi JavaScript tải dữ liệu, điều hướng fragment có thể không tìm được vị trí ngay lúc mở trang. Với những mục nội dung quan trọng, nên có phần tử đích trong HTML tải ban đầu.

## 4. Ví dụ hoàn chỉnh: mục lục và điểm đến trong trang

Tài liệu sau sử dụng cấu trúc HTML có ngữ nghĩa và các liên kết nội bộ. Phần điều hướng đến mục vẫn hoạt động ngay cả khi CSS không tải hoặc JavaScript bị tắt.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hướng dẫn thuê phòng | Ví dụ</title>
    <style>
      /* Tạo khoảng trống cho mục được nhảy tới nếu có thanh đầu trang cố định. */
      :target {
        scroll-margin-top: 5rem;
        outline: 2px solid #165d9c;
        outline-offset: 0.25rem;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung-chinh">Bỏ qua điều hướng, đến nội dung chính</a>

    <header>
      <h1>Hướng dẫn thuê phòng</h1>
      <nav aria-label="Mục lục trang">
        <ul>
          <li><a href="#chuan-bi">Chuẩn bị</a></li>
          <li><a href="#chi-phi">Chi phí</a></li>
          <li><a href="#kiem-tra">Kiểm tra phòng</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <section aria-labelledby="chuan-bi">
        <h2 id="chuan-bi">Chuẩn bị</h2>
        <p>Liệt kê nhu cầu về diện tích, vị trí và ngân sách.</p>
      </section>

      <section aria-labelledby="chi-phi">
        <h2 id="chi-phi">Chi phí</h2>
        <p>Hỏi rõ giá thuê, tiền cọc và các khoản phí phát sinh.</p>
      </section>

      <section aria-labelledby="kiem-tra">
        <h2 id="kiem-tra">Kiểm tra phòng</h2>
        <p>Kiểm tra ánh sáng, thiết bị và điều kiện trong hợp đồng.</p>
      </section>
    </main>

    <footer>
      <a href="#noi-dung-chinh">Về nội dung chính</a>
    </footer>
  </body>
</html>
```

Điểm cần quan sát:

1. Mỗi `h2` mang một ID duy nhất: `chuan-bi`, `chi-phi`, `kiem-tra`.
2. Các giá trị sau dấu `#` trong `href` **khớp chính xác** với các giá trị `id`.
3. `main` có `id="noi-dung-chinh"`, cho phép liên kết **bỏ qua điều hướng** đưa người đọc nhanh đến nội dung chính. Đây là một hỗ trợ hữu ích cho người dùng bàn phím và công nghệ hỗ trợ; khi xây dựng sản phẩm thật, hãy kiểm tra cả cách trình duyệt xử lý vị trí focus.
4. `aria-labelledby` của từng `section` cũng tham chiếu đến ID của tiêu đề bên trong, giúp đặt tên vùng nội dung cho công nghệ hỗ trợ.
5. CSS `:target` chỉ là cải tiến về hiển thị. Cơ chế nhảy đến fragment là khả năng gốc của trình duyệt và **không phụ thuộc JavaScript**.

Nếu trang có thanh điều hướng `position: fixed` hoặc `position: sticky`, phần tử đích có thể bị thanh này che đi sau khi cuộn. Thuộc tính CSS `scroll-margin-top` trên đích, hoặc `scroll-padding-top` trên vùng cuộn, là cách dự phòng khoảng cách thích hợp. Điều chỉnh theo chiều cao thực tế của thanh đầu trang.

## 5. Tham chiếu `id` trong JavaScript và CSS

### JavaScript và DOM

JavaScript có thể tìm phần tử qua `id` bằng `document.getElementById`:

```html
<p id="trang-thai">Chưa chọn phòng.</p>
<button type="button" id="nut-chon-phong">Chọn phòng 101</button>

<script>
  const trangThai = document.getElementById('trang-thai');
  const nutChonPhong = document.getElementById('nut-chon-phong');

  if (trangThai && nutChonPhong) {
    nutChonPhong.addEventListener('click', () => {
      trangThai.textContent = 'Đã chọn phòng 101.';
    });
  }
</script>
```

`document.getElementById('trang-thai')` trả về phần tử tương ứng hoặc `null` nếu không có. Đoạn mã kiểm tra hai giá trị trước khi sử dụng để tránh lỗi nếu HTML đã thay đổi.

CSS cũng có thể dùng bộ chọn ID:

```css
#trang-thai {
  font-weight: 600;
}
```

Trong ví dụ đơn giản, `#trang-thai` nhắm đến phần tử có `id="trang-thai"`. Với kiểu dùng lại cho nhiều thành phần, thường nên chọn `class`:

```css
.thong-bao {
  font-weight: 600;
}
```

`getElementById()` nhận **giá trị ID thuần**, không nhận dấu `#`; ngược lại, `querySelector('#trang-thai')` nhận một bộ chọn CSS. Nếu ID có ký tự đặc biệt không hợp lệ trong bộ chọn CSS đơn giản (ví dụ bắt đầu bằng chữ số), cần escape giá trị khi dùng `querySelector`:

```js
const id = '101'; // Hợp lệ trong HTML nhưng không thể dùng trực tiếp như #101.
const phanTu = document.getElementById(id); // Dùng được.
const cungPhanTu = document.querySelector(`#${CSS.escape(id)}`);
```

Đừng dựa vào việc một `id` có thể xuất hiện thành thuộc tính tên tương ứng trên đối tượng `window` ở một số trường hợp. Cách đó dễ xung đột với API hay biến khác; hãy truy cập qua DOM rõ ràng.

### Trùng ID làm sai điều gì?

```html
<p id="ket-qua">Kết quả A</p>
<p id="ket-qua">Kết quả B</p>
```

Đây là HTML **không hợp lệ** vì hai phần tử có cùng ID. `document.getElementById('ket-qua')` sẽ trả về phần tử đầu tiên khớp trong thứ tự cây. Trong khi đó, bộ chọn CSS `#ket-qua` có thể áp dụng cho cả hai phần tử. Liên kết `#ket-qua` và các cơ chế gắn nhãn cũng không còn phân biệt được đích mong muốn một cách tin cậy.

Đừng dùng kết quả hiển thị có vẻ đúng như bằng chứng rằng ID trùng là an toàn: các API khác nhau có cách sử dụng và hậu quả khác nhau.

## 6. `id` giúp liên kết nhãn và mô tả để dễ tiếp cận

Không chỉ dùng cho URL, `id` còn là **điểm nối** giữa những phần tử có quan hệ ngữ nghĩa.

### Nhãn biểu mẫu với `for`

```html
<form action="/dang-ky" method="post">
  <label for="email-lien-he">Email liên hệ</label>
  <input id="email-lien-he" name="email" type="email" required
         aria-describedby="goi-y-email">
  <p id="goi-y-email">Chúng tôi sẽ gửi thông tin về lịch xem phòng qua email.</p>
  <button type="submit">Đăng ký</button>
</form>
```

`label for="email-lien-he"` liên kết với trường có `id="email-lien-he"`. Người dùng có thể nhấp vào nhãn để tương tác với trường; trình đọc màn hình có thể công bố nhãn theo quan hệ này. Thuộc tính `aria-describedby="goi-y-email"` tham chiếu đến đoạn mô tả bổ sung.

Nếu có hai trường `input` cùng ID, nhãn có thể gắn vào trường sai. Nếu sửa ID của trường nhưng quên sửa `for`, nhãn và trường không còn liên kết đúng.

### Đặt tên một vùng nội dung bằng `aria-labelledby`

```html
<section aria-labelledby="tieu-de-dieu-kien">
  <h2 id="tieu-de-dieu-kien">Điều kiện thuê</h2>
  <p>Đọc hợp đồng và xác nhận thời hạn thuê.</p>
</section>
```

`aria-labelledby` nhận ID của phần tử dùng làm nhãn. Một số thuộc tính tham chiếu ID có thể nhận **danh sách ID phân cách bằng khoảng trắng**, chẳng hạn `aria-labelledby="tieu-de mo-ta"`; mỗi ID trong danh sách phải tồn tại và trỏ đến đúng phần tử dự kiến. Đó là khoảng trắng **giữa các ID**, không phải khoảng trắng bên trong một ID.

Các mối liên hệ như `label[for]`, `aria-labelledby`, `aria-describedby` và một số tham chiếu cấu trúc bảng đều dựa vào ID chính xác. Đảm bảo tính duy nhất là yêu cầu của cả khả năng tiếp cận lẫn bảo trì mã.

## 7. Những lỗi phổ biến và cách phòng tránh

| Tình huống | Vì sao có vấn đề? | Cách sửa |
| --- | --- | --- |
| Lặp `id="phong"` cho 20 thẻ phòng. | Không thể chỉ đến chính xác từng thẻ; DOM và liên kết có thể nhắm sai. | Sinh ID ổn định theo từng phòng, ví dụ `phong-101`, `phong-102`. |
| Dùng `id="thong tin"`. | Có dấu cách ASCII, vi phạm quy tắc giá trị ID. | Dùng `id="thong-tin"`. |
| Viết `href="#Gia-Thue"` nhưng đích `id="gia-thue"`. | Giá trị phân biệt hoa/thường. | Đồng bộ ký tự và cách viết. |
| Đổi `id` của tiêu đề nhưng không cập nhật mục lục. | Các URL fragment cũ và liên kết nội bộ hỏng đích. | Giữ ID ổn định hoặc cập nhật đầy đủ nơi tham chiếu. |
| Dùng cùng `id` để tạo kiểu cho nhiều thẻ. | Mâu thuẫn yêu cầu duy nhất của ID. | Dùng `class` cho định dạng lặp lại. |
| Dùng `name` của input thay thế cho `id` khi kết nối `label for`. | `for` tìm điều khiển bằng ID, không lấy `name` làm khóa. | Khai báo `id` đúng và cho `for` khớp ID. |
| Chỉ render tiêu đề đích sau khi tải JavaScript. | Fragment có thể không tìm được đích khi người dùng mở URL trực tiếp. | Đưa các tiêu đề/đích quan trọng vào HTML ban đầu. |

Khi xây dựng giao diện bằng template hoặc component lặp lại, lỗi phổ biến là đặt cố định `id="tieu-de-the"` bên trong component. Mỗi bản sao sẽ trùng ID. Hãy sinh hoặc truyền ID riêng cho **từng phiên bản** và dùng cùng giá trị để tạo `aria-labelledby`, `for` hay `href` liên quan. Tránh tự tạo ID từ dữ liệu có thể trùng (ví dụ chỉ dùng tên phòng nếu nhiều phòng trùng tên).

### Danh sách kiểm tra trước khi hoàn thành

1. Mỗi giá trị `id` có được dùng đúng một lần trong tài liệu không?
2. Mọi `href="#..."`, `for="..."`, `aria-labelledby="..."` và `aria-describedby="..."` có trỏ đến phần tử tồn tại không?
3. Các ID đã chia sẻ trong URL có ổn định qua các lần chỉnh sửa nội dung không?
4. Liên kết trong trang có hoạt động khi tắt JavaScript không? Đích có bị thanh đầu trang che khuất không?
5. Các giá trị dùng với bộ chọn CSS có cần escape không? Đối với kiểu lặp lại, đã dùng `class` thay vì ID chưa?

Có thể kiểm tra phần tử và các thuộc tính trong tab **Elements** của DevTools. Để kiểm tra nhanh tình trạng ID trùng ngay trên trang đang mở, chạy đoạn sau ở **Console**:

```js
const tatCaId = [...document.querySelectorAll('[id]')]
  .map((phanTu) => phanTu.id);

const idTrung = [...new Set(
  tatCaId.filter((id, viTri) => tatCaId.indexOf(id) !== viTri)
)];

console.log('ID trùng:', idTrung);
```

Đây chỉ là kiểm tra nhanh trên DOM hiện tại, không thay thế việc rà soát những thuộc tính tham chiếu bị sai hoặc nội dung được thêm sau đó. Bản HTML thay đổi động cần được kiểm tra lại ở trạng thái thực tế.

## 8. Bài thực hành

Xét đoạn HTML sau của một trang cho thuê phòng:

```html
<nav>
  <a href="#gia-thue">Xem giá</a>
  <a href="#lien-he">Đến liên hệ</a>
</nav>

<h2 id="gia-thue">Giá thuê</h2>
<p>5.000.000 đồng/tháng</p>

<h2 id="gia-thue">Liên hệ</h2>
<form action="/lien-he" method="get">
  <label for="email">Email</label>
  <input id="dia-chi-email" name="email" type="email">
  <button type="submit">Gửi</button>
</form>
```

**Yêu cầu:**

1. Xác định các lỗi liên quan đến `id` và liên kết.
2. Sửa để cả hai liên kết trong mục lục đều nhảy đến đúng tiêu đề, không có ID trùng.
3. Sửa nhãn `Email` để khi nhấp vào nhãn, trình duyệt có thể đưa tương tác đến đúng ô nhập.
4. Giải thích tại sao vẫn nên giữ `name="email"` dù đã sửa `id` của ô nhập.

### Đáp án gợi ý để tự đối chiếu

```html
<nav aria-label="Mục lục trang">
  <a href="#gia-thue">Xem giá</a>
  <a href="#lien-he">Đến liên hệ</a>
</nav>

<h2 id="gia-thue">Giá thuê</h2>
<p>5.000.000 đồng/tháng</p>

<h2 id="lien-he">Liên hệ</h2>
<form action="/lien-he" method="get">
  <label for="dia-chi-email">Email</label>
  <input id="dia-chi-email" name="email" type="email">
  <button type="submit">Gửi</button>
</form>
```

Ban đầu hai tiêu đề trùng `id="gia-thue"`, vì vậy `href="#lien-he"` không có đích. Lời giải đổi ID của tiêu đề thứ hai thành `lien-he`, đồng thời đổi `label for` thành `dia-chi-email` để khớp với `input`. `name="email"` được giữ lại vì đây là tên trường dùng khi trình duyệt gửi dữ liệu biểu mẫu.

**Tự kiểm chứng:** Lưu mã đã sửa trong một tài liệu HTML có `<!doctype html>`, `html`, `head` và `body`. Mở trang, nhấp từng liên kết, kiểm tra fragment trên thanh địa chỉ và thử nhấp nhãn `Email`. Nếu muốn kiểm tra ảnh hưởng mạng chậm, tắt JavaScript rồi tải lại: cơ chế fragment và nhãn vẫn phải hoạt động mà không cần script.

## Ghi nhớ

- `id` là định danh **duy nhất** của một phần tử trong tài liệu; giá trị phải khác rỗng và không chứa khoảng trắng ASCII.
- `href="#id"` tạo liên kết đến vị trí có `id` tương ứng, kể cả từ một URL của trang khác. Đây là cơ chế HTML gốc, không cần JavaScript.
- `id` còn là điểm tham chiếu cho `label for`, `aria-labelledby`, `aria-describedby`, CSS và các API DOM.
- Dùng `class` khi muốn đánh dấu một nhóm phần tử, giữ ID ổn định để không phá các liên kết đã được chia sẻ.
- Một tài liệu HTML có cấu trúc đúng, với đích liên kết có sẵn trong nội dung ban đầu, giúp người dùng truy cập thông tin ngay cả khi tài nguyên tải chậm hoặc có lỗi.
