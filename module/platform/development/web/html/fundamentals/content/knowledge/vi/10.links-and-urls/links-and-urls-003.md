# Fragment identifier và điều hướng trong cùng tài liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **fragment identifier** là phần sau dấu `#` của URL, và phân biệt phần này với đường dẫn hoặc truy vấn.
- Tạo liên kết HTML bằng `<a href="#...">` tới một phần tử có `id` trong chính tài liệu.
- Thiết kế mục lục, liên kết quay lại đầu trang và liên kết bỏ qua điều hướng (*skip link*) có ngữ nghĩa, dùng được bằng bàn phím.
- Dùng `:target` và `scroll-margin-top` để cải thiện trải nghiệm mà không phụ thuộc JavaScript.
- Phân tích hiện tượng liên kết không cuộn đúng đích do ID sai, trùng, khác chữ hoa/thường, mục tiêu được tạo quá muộn hoặc bị thanh cố định che.
- Kiểm tra điều hướng fragment, URL có thể chia sẻ, lịch sử duyệt và trạng thái trang khi CSS/JavaScript hoặc mạng gặp lỗi.

## 1. Fragment identifier trong URL là gì?

URL có thể chứa một **fragment** (đoạn định vị), thường nằm sau dấu `#`:

```text
https://example.org/cam-nang/thue-phong?lang=vi#tien-coc
└───────────── URL đến tài nguyên ─────────────┘└── fragment ──┘
```

Trong URL này:

| Thành phần | Giá trị | Vai trò |
| --- | --- | --- |
| Scheme | `https` | Cách truy cập tài nguyên. |
| Host | `example.org` | Máy chủ đích; đây là tên miền minh họa. |
| Path | `/cam-nang/thue-phong` | Đường dẫn tài liệu. |
| Query | `lang=vi` | Tham số của URL, đứng sau dấu `?`. |
| Fragment | `tien-coc` | Xác định phần bên trong tài nguyên, đứng sau dấu `#`. |

Với tài liệu HTML, fragment thường được dùng để **tìm phần tử có giá trị `id` tương ứng**. Khi tải hoặc điều hướng tới URL có fragment, trình duyệt có thể cuộn tới phần tử đích. Một liên kết kiểu này còn được gọi là liên kết neo (*anchor link*) hoặc liên kết sâu vào một phần nội dung (*deep link*).

Ví dụ:

```html
<h2 id="tien-coc">Tiền cọc</h2>
<p>Hỏi rõ điều kiện hoàn tiền cọc trước khi ký hợp đồng.</p>

<a href="#tien-coc">Đến mục Tiền cọc</a>
```

Khi người dùng kích hoạt liên kết, trình duyệt tìm phần tử có `id="tien-coc"` trong tài liệu đang mở và thường cuộn tới nó. Thanh địa chỉ được cập nhật để chứa `#tien-coc`. Người dùng có thể sao chép địa chỉ đó và gửi cho người khác để họ mở đúng mục.

### Fragment do trình duyệt xử lý

**Fragment không được gửi trong yêu cầu HTTP đến máy chủ.** Ví dụ, khi trình duyệt truy cập:

```text
https://example.org/cam-nang/thue-phong#tien-coc
```

phần yêu cầu tài nguyên gửi tới máy chủ nhắm vào `/cam-nang/thue-phong`; fragment `tien-coc` được trình duyệt xử lý để định vị phần trong tài liệu đã nhận. Do đó:

- Thay đổi fragment của URL trong cùng tài liệu thường **không làm tải lại toàn bộ HTML từ máy chủ**.
- Fragment không phải cách truyền tham số nghiệp vụ cần xử lý trên máy chủ; muốn gửi bộ lọc hoặc truy vấn cho máy chủ, thường dùng đường dẫn, query hay dữ liệu biểu mẫu.
- JavaScript phía trình duyệt có thể đọc trạng thái fragment nếu ứng dụng cần, nhưng liên kết tới phần tử HTML thông thường không cần JavaScript.

Fragment không phải lúc nào cũng là ID HTML: từng loại tài nguyên có thể quy định ý nghĩa fragment khác nhau. Trong bài này, chúng ta tập trung vào **fragment trỏ đến phần tử HTML bằng `id`**.

## 2. Cách tạo liên kết tới vị trí trong cùng trang

Liên kết cần có hai thành phần khớp nhau:

1. **Điểm đến:** một phần tử HTML với giá trị `id` không rỗng và duy nhất trong tài liệu.
2. **Điểm gọi:** một phần tử `a` có `href` chứa dấu `#` theo sau bởi giá trị ID đó.

```html
<nav aria-label="Mục lục bài viết">
  <ul>
    <li><a href="#tong-quan">Tổng quan</a></li>
    <li><a href="#gia-thue">Giá thuê</a></li>
    <li><a href="#tien-coc">Tiền cọc</a></li>
  </ul>
</nav>

<main>
  <section aria-labelledby="tong-quan">
    <h2 id="tong-quan">Tổng quan</h2>
    <p>Những thông tin cần biết trước khi thuê phòng.</p>
  </section>

  <section aria-labelledby="gia-thue">
    <h2 id="gia-thue">Giá thuê</h2>
    <p>Hỏi rõ giá thuê và các khoản phí mỗi tháng.</p>
  </section>

  <section aria-labelledby="tien-coc">
    <h2 id="tien-coc">Tiền cọc</h2>
    <p>Xác nhận mức cọc và điều kiện hoàn trả.</p>
  </section>
</main>
```

Đây là cấu trúc hoạt động ngay cả khi trang không có CSS hoặc JavaScript. `nav` xác định vùng điều hướng; `ul` nhóm các liên kết; `a href` cung cấp khả năng nhấp, mở trong tab mới hoặc kích hoạt bằng bàn phím; `h2` đặt tên mục nội dung để người đọc dễ hiểu.

Trong ví dụ, giá trị sau dấu `#` **khớp chính xác** với giá trị `id` tương ứng. Có thể đặt `id` trên `section` thay vì `h2` nếu muốn vùng đích là toàn bộ khu vực, nhưng nên nhất quán và bảo đảm mục được cuộn đến có tiêu đề rõ ràng.

### Vì sao cần `id` duy nhất?

`id` là thuộc tính toàn cục của HTML. Giá trị `id` phải không rỗng, không chứa khoảng trắng ASCII và phải **duy nhất trong cây tài liệu**. Giá trị phân biệt chữ hoa và chữ thường:

```html
<!-- Khớp nhau -->
<h2 id="chi-phi">Chi phí</h2>
<a href="#chi-phi">Đến Chi phí</a>

<!-- Không khớp: chữ hoa khác chữ thường -->
<h2 id="Luu-Y">Lưu ý</h2>
<a href="#luu-y">Đến Lưu ý</a>
```

Không khai báo hai mục khác nhau cùng một ID:

```html
<!-- Sai: trùng id, điểm đến trở nên mơ hồ -->
<h2 id="thong-tin">Thông tin giá</h2>
<h2 id="thong-tin">Thông tin liên hệ</h2>
```

Khi trùng ID, trình duyệt có thể tìm đến phần tử đầu tiên và liên kết không đi tới nơi dự định. Đồng thời, các API DOM và quan hệ tham chiếu của công nghệ hỗ trợ cũng có thể gặp lỗi. Hãy dùng `id="thong-tin-gia"` và `id="thong-tin-lien-he"` để phân biệt.

### Quy tắc đặt ID dễ bảo trì

Trong HTML hiện đại, nhiều ký tự ngoài khoảng trắng ASCII có thể được dùng trong ID; một số giá trị cần escape khi viết bộ chọn CSS. Với tài liệu cần chia sẻ URL, cách dễ bảo trì là sử dụng tên ngắn, mô tả đúng nội dung, ưu tiên chữ thường Latin không dấu, chữ số và dấu gạch nối:

```html
<h2 id="dieu-kien-hoan-coc">Điều kiện hoàn cọc</h2>
<a href="#dieu-kien-hoan-coc">Xem điều kiện hoàn cọc</a>
```

Khi một mục được nhiều người dẫn liên kết, hãy **giữ ID ổn định** kể cả khi sửa cách diễn đạt tiêu đề. Nếu đổi `id="dieu-kien-hoan-coc"` thành `id="hoan-coc"`, các liên kết đã gửi có fragment cũ sẽ không còn tìm thấy điểm đến.

## 3. Liên kết nội bộ, liên kết sang trang khác và URL có fragment

Fragment hoạt động với nhiều cách viết URL:

```html
<!-- Cùng tài liệu hiện tại -->
<a href="#cau-hoi">Câu hỏi thường gặp</a>

<!-- Trang khác, có fragment -->
<a href="/cam-nang/thue-phong#tien-coc">Đọc về tiền cọc</a>

<!-- URL tuyệt đối tới một mục của tài liệu -->
<a href="https://example.org/cam-nang/thue-phong#hop-dong">
  Đọc mục Hợp đồng
</a>

<!-- Trang khác với query và fragment -->
<a href="/cam-nang/thue-phong?lang=vi#chi-phi">Chi phí thuê phòng</a>
```

| Cách viết `href` | Điều hướng tới đâu? | Ghi nhớ |
| --- | --- | --- |
| `#tien-coc` | Phần `tien-coc` của tài liệu hiện tại, theo URL cơ sở được áp dụng. | Thường dùng làm mục lục trong trang. |
| `/cam-nang/thue-phong#tien-coc` | Trang tại đường dẫn đã chỉ định rồi đến mục `tien-coc`. | Trang đích phải có ID tương ứng. |
| `https://example.org/cam-nang/thue-phong#tien-coc` | URL tuyệt đối và điểm đến bên trong tài nguyên đó. | Hữu ích khi chia sẻ từ bên ngoài website. |
| `?lang=vi#tien-coc` | Tài liệu với query `lang=vi` và fragment `tien-coc`. | Query có thể ảnh hưởng dữ liệu trang; fragment xác định mục đích. |

Đối với `href="#tien-coc"`, trình duyệt giải quyết URL dựa trên **base URL** của tài liệu. Nếu trang có phần tử `<base href="...">`, một liên kết chỉ chứa fragment có thể được giải quyết thành URL của tài nguyên khác thay vì trang hiện tại. Do đó, khi dùng `base`, cần kiểm tra URL cuối cùng của liên kết; nếu cần chắc chắn giữ đúng đường dẫn trang, có thể dùng URL chứa đường dẫn tài liệu cụ thể.

### Phân biệt `#` và `?`

```text
/phong?district=3#mo-ta
      └── query ┘ └fragment┘
```

`district=3` là giá trị query; `mo-ta` là fragment. Nếu thêm dấu `#` trước query, phần sau sẽ bị hiểu là fragment thay vì tham số truy vấn. Thứ tự thông thường là **path → query → fragment**.

### Vì sao `href="#"` không phải liên kết rỗng vô hại?

```html
<!-- Không phù hợp làm nút giả -->
<a href="#" onclick="moHopThoai()">Mở bộ lọc</a>
```

`href="#"` tạo URL có fragment rỗng và trong nhiều trường hợp khiến trang cuộn lên đầu; nó không mô tả một điểm đến nội dung có ID cụ thể. Nếu mục đích là **thực hiện hành động** như mở bộ lọc, dùng `button`:

```html
<button type="button" id="nut-mo-bo-loc">Mở bộ lọc</button>
```

Nếu mục đích là điều hướng đến một mục, dùng liên kết thật với `href="#id-cua-muc"`. Với liên kết `<a>` không có `href`, phần tử không còn giữ đầy đủ hành vi của một siêu liên kết theo cách thông thường.

## 4. Ví dụ hoàn chỉnh: mục lục, điểm đến và liên kết trở lại

Tài liệu sau có ba phần nội dung, mục lục trong trang, liên kết tới phần cuối và đường dẫn quay lại đầu nội dung. Nó không cần JavaScript để điều hướng.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Cẩm nang xem phòng | Ví dụ</title>
    <style>
      html {
        scroll-padding-top: 1rem;
      }

      :target {
        scroll-margin-top: 1rem;
        outline: 2px solid #205b84;
        outline-offset: 0.2rem;
      }
    </style>
  </head>

  <body>
    <a href="#noi-dung-chinh">Bỏ qua điều hướng, đến nội dung chính</a>

    <header>
      <h1 id="dau-trang">Cẩm nang xem phòng</h1>
      <nav aria-label="Mục lục trang">
        <ul>
          <li><a href="#chuan-bi">Chuẩn bị</a></li>
          <li><a href="#kiem-tra">Kiểm tra hiện trạng</a></li>
          <li><a href="#chi-phi">Xác nhận chi phí</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <section aria-labelledby="chuan-bi">
        <h2 id="chuan-bi">Chuẩn bị</h2>
        <p>Ghi lại nhu cầu vị trí, ngân sách và lịch có thể đi xem.</p>
      </section>

      <section aria-labelledby="kiem-tra">
        <h2 id="kiem-tra">Kiểm tra hiện trạng</h2>
        <p>Kiểm tra khóa cửa, ánh sáng và các thiết bị được bàn giao.</p>
      </section>

      <section aria-labelledby="chi-phi">
        <h2 id="chi-phi">Xác nhận chi phí</h2>
        <p>Hỏi rõ tiền thuê, tiền cọc và phí dịch vụ trước khi ký.</p>
      </section>

      <p><a href="#dau-trang">Quay lại đầu trang</a></p>
    </main>

    <footer>
      <p>Ví dụ chỉ dùng để học cấu trúc HTML.</p>
    </footer>
  </body>
</html>
```

Hãy chú ý:

1. Mọi `href="#..."` đều có **ID đích tồn tại** trong cùng tài liệu.
2. `nav` có nhãn cho biết chức năng của vùng liên kết; `ul` thể hiện các lựa chọn điều hướng ngang hàng.
3. `main id="noi-dung-chinh"` là điểm đến của liên kết bỏ qua điều hướng.
4. Các `section` có tiêu đề `h2` rõ ràng và tham chiếu bằng `aria-labelledby` để giúp mô tả vùng nội dung.
5. `:target` chỉ hỗ trợ nổi bật phần tử đang được URL định vị; nếu CSS không tải, các liên kết vẫn dùng được.
6. Phần tử `h1 id="dau-trang"` cung cấp đích rõ ràng cho liên kết quay lại đầu trang, thay vì phụ thuộc `href="#"`.

## 5. Tính dễ tiếp cận: liên kết bỏ qua điều hướng

Người dùng bàn phím thường phải đi qua nhiều liên kết menu trước khi đến nội dung chính. Một **skip link** đặt gần đầu `body` giúp họ chuyển tới vùng nội dung quan trọng nhanh hơn.

```html
<a class="skip-link" href="#noi-dung">Bỏ qua menu, đến nội dung</a>

<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/phong">Danh sách phòng</a>
  </nav>
</header>

<main id="noi-dung" tabindex="-1">
  <h1>Danh sách phòng đang có</h1>
  <p>Nội dung chính của trang.</p>
</main>
```

`tabindex="-1"` cho phép vùng `main` nhận focus theo chương trình hoặc trong một số trường hợp từ cơ chế điều hướng, nhưng không thêm nó vào thứ tự Tab thông thường. **Cách trình duyệt chuyển focus sau điều hướng fragment có thể khác nhau**, vì vậy cần thử nghiệm bằng bàn phím và trình đọc màn hình trên các trình duyệt mục tiêu.

Có thể để liên kết luôn hiển thị hoặc dùng CSS đặt nó ngoài khung nhìn rồi hiển thị khi có focus:

```css
.skip-link {
  position: absolute;
  inset-block-start: 0.5rem;
  inset-inline-start: 0.5rem;
  padding: 0.5rem 0.75rem;
  background: #fff;
  color: #111;
  transform: translateY(-200%);
}

.skip-link:focus-visible {
  transform: none;
  outline: 3px solid #134f89;
}
```

Đừng dùng `display: none` hoặc `visibility: hidden` cho skip link rồi quên làm nó hiện khi focus. Người dùng cần **nhìn thấy vị trí đang được bàn phím chọn**. Nếu CSS không tải, liên kết trong ví dụ vẫn hiện ra ở đầu trang và dùng được.

### Chọn văn bản liên kết rõ nghĩa

Trình đọc màn hình có thể cung cấp danh sách liên kết để người dùng duyệt nhanh. Vì vậy:

```html
<!-- Cụ thể -->
<a href="#dieu-kien-hoan-coc">Đọc điều kiện hoàn tiền cọc</a>

<!-- Mơ hồ nếu tách khỏi ngữ cảnh -->
<a href="#dieu-kien-hoan-coc">Xem thêm</a>
```

Đặt văn bản liên kết theo nội dung đích, thay vì lặp nhiều nhãn “Xem thêm” không phân biệt được khi các liên kết đứng độc lập.

## 6. Hiển thị phần đích bằng CSS `:target`

`:target` là một pseudo-class của CSS có thể áp dụng kiểu cho phần tử hiện đang là **đích của fragment** trong URL.

```html
<a href="#chinh-sach-hoan-coc">Đến chính sách hoàn cọc</a>

<section id="chinh-sach-hoan-coc">
  <h2>Chính sách hoàn cọc</h2>
  <p>Các điều kiện cần được đọc trước khi xác nhận thuê.</p>
</section>
```

```css
#chinh-sach-hoan-coc:target {
  background-color: #fff6d5;
  outline: 2px solid #806000;
  outline-offset: 0.25rem;
}
```

Khi địa chỉ có `#chinh-sach-hoan-coc`, trình duyệt có thể áp dụng kiểu trên để người dùng nhận diện mục vừa đến. CSS **không tạo ra cơ chế điều hướng**; việc định vị dựa trên fragment và ID là hành vi HTML sẵn có.

### Thanh điều hướng cố định có thể che tiêu đề

Nếu trang có `header` cố định hoặc sticky, việc cuộn đúng tọa độ vẫn có thể khiến tiêu đề đích bị che sau thanh đầu trang. CSS `scroll-margin-top` trên phần tử đích giúp dành khoảng cách:

```css
html {
  scroll-padding-top: 5rem;
}

h2[id] {
  scroll-margin-top: 5rem;
}
```

Hãy chọn khoảng cách theo chiều cao thực tế của thanh điều hướng. Không cần đặt đồng thời cả hai thuộc tính trong mọi trường hợp; tùy cấu trúc cuộn và cách bố cục để chọn cách thích hợp. Người dùng vẫn có thể điều hướng tới ID khi CSS bị chặn, dù vị trí hiển thị có thể chưa tối ưu.

### Cuộn mượt và giảm chuyển động

CSS `scroll-behavior: smooth` có thể làm trang chuyển động mượt khi di chuyển giữa các mục, nhưng không phải mọi người đều thoải mái với chuyển động kéo dài. Nếu áp dụng, hãy tôn trọng thiết lập giảm chuyển động:

```css
@media (prefers-reduced-motion: no-preference) {
  html {
    scroll-behavior: smooth;
  }
}
```

Không nên điều khiển cuộn bằng script cho một liên kết thông thường nếu hành vi mặc định của HTML đã đáp ứng nhu cầu.

## 7. Trình duyệt tìm đích fragment như thế nào?

Với fragment thông thường chỉ tới một ID:

1. Trình duyệt phân tích URL, xác định phần trước `#` và fragment phía sau.
2. Tài liệu HTML được tải và phân tích thành **DOM** nếu cần.
3. Trình duyệt tìm phần tử đích phù hợp với fragment, thông thường theo giá trị `id`.
4. Nếu có đích, trình duyệt thực hiện định vị/cuộn phù hợp và có thể cập nhật cách xử lý focus theo hành vi của trình duyệt.
5. URL có fragment được giữ trên thanh địa chỉ để người dùng mở lại hoặc chia sẻ.

Không phải mọi loại tài nguyên dùng fragment theo cùng quy tắc. Các dạng fragment khác, chẳng hạn cơ chế **text fragment** được một số trình duyệt hỗ trợ, nằm ngoài mẫu `#id` thông thường của bài học.

### URL với ký tự đặc biệt

Fragment là một phần của URL, nên một số ký tự được mã hóa phần trăm (*percent-encoding*). Ví dụ một giá trị ID có ký tự tiếng Việt có thể xuất hiện ở thanh địa chỉ dưới dạng các byte URL đã mã hóa. Trình duyệt xử lý phần mã hóa này khi xác định đích. Dùng các giá trị ID đơn giản, ổn định như `muc-chi-phi` thường dễ kiểm tra và chia sẻ hơn.

Không tự thay dấu cách bằng `+` rồi cho rằng đó là ID hợp lệ. Giá trị thuộc tính HTML `id` không được chứa khoảng trắng ASCII. Nếu cần sinh ID từ tiêu đề, hãy áp dụng quy tắc sinh chuỗi phù hợp và kiểm tra tránh trùng khi có nhiều tiêu đề giống nhau.

### Lịch sử duyệt và sự kiện thay đổi fragment

Khi người dùng nhấp liên kết `#gia-thue` rồi `#tien-coc`, trình duyệt có thể tạo những mục lịch sử điều hướng tới fragment để nút Quay lại/Tiến tới đưa người dùng về vị trí trước. Đây là một lý do nên giữ hành vi liên kết nguyên bản thay vì tự xử lý cuộn rồi bỏ qua URL.

Nếu một ứng dụng thực sự cần biết fragment đã đổi, JavaScript có thể lắng nghe `hashchange`:

```js
window.addEventListener('hashchange', () => {
  console.log('Fragment hiện tại:', window.location.hash);
});
```

Không cần đoạn script này để mục lục HTML hoạt động. Sự kiện `hashchange` không tự phát sinh chỉ vì JavaScript gọi `history.pushState()` hoặc `history.replaceState()`; nếu ứng dụng dùng History API để quản lý điều hướng riêng, nó cần xác định cơ chế cập nhật giao diện phù hợp.

## 8. Khi nào liên kết tới fragment có thể thất bại?

| Tình huống | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| `href="#bang-gia"` nhưng không có `id="bang-gia"`. | URL thay đổi nhưng không đến đúng mục. | Tạo ID đích hoặc sửa `href` cho khớp. |
| `id="Gia-Thue"` nhưng liên kết dùng `#gia-thue`. | Không khớp chữ hoa/thường. | Dùng cùng một giá trị ID nhất quán. |
| Hai tiêu đề cùng `id="lien-he"`. | Liên kết có thể đến mục đầu, không phải mục mong muốn. | Dùng ID riêng cho mỗi phần tử. |
| Đích được tạo sau khi gọi API lâu hoặc thất bại. | Mở URL trực tiếp nhưng trang chưa có phần tử để cuộn. | Đưa tiêu đề/đích quan trọng vào HTML ban đầu nếu có thể; xử lý trạng thái tải rõ ràng. |
| Thanh đầu trang cố định che đích. | Đã cuộn nhưng tiêu đề không nhìn thấy. | Dùng `scroll-margin-top`/`scroll-padding-top` phù hợp và kiểm thử. |
| CSS đặt `display: none` cho vùng đích. | Đích tồn tại nhưng không có vị trí hiển thị phù hợp. | Không ẩn nội dung quan trọng, xem lại trạng thái mở/đóng và khả năng truy cập. |
| Trang đổi ID sau khi đã chia sẻ URL. | Liên kết cũ không đến mục nữa. | Giữ ID ổn định hoặc tạo cơ chế tương thích cho liên kết cũ. |
| Tài liệu dùng `<base href="...">` bất ngờ. | `href="#muc"` được giải quyết sang URL khác. | Kiểm tra base URL và dùng đường dẫn phù hợp. |
| Dùng `onclick` để cuộn mà không có `href`. | Không có URL chia sẻ; không dùng được khi JS lỗi. | Dùng liên kết `a href="#id"` thật. |

### Trường hợp nội dung tải động

Giả sử ứng dụng chỉ có:

```html
<main id="noi-dung">
  <p>Đang tải hướng dẫn thuê phòng...</p>
</main>
<script src="/tai-noi-dung.js" defer></script>
```

Nếu người dùng mở `/cam-nang#tien-coc` và script không tải, `id="tien-coc"` không tồn tại, nên liên kết sâu không thể hoạt động theo cách mong đợi.

Đối với nội dung chính đã biết khi trả trang, hãy cung cấp các tiêu đề và ID trong HTML:

```html
<main>
  <h1>Cẩm nang thuê phòng</h1>
  <section aria-labelledby="tien-coc">
    <h2 id="tien-coc">Tiền cọc</h2>
    <p>Hỏi rõ mức cọc, điều kiện hoàn và thời hạn hoàn.</p>
  </section>
</main>
```

Nếu dữ liệu thực sự phụ thuộc API, ứng dụng có thể cần định vị lại phần tử sau khi nội dung xuất hiện, đồng thời cung cấp trạng thái tải/lỗi. Cách làm này phức tạp hơn và phải được kiểm tra với việc mở trực tiếp URL có fragment, dùng nút Quay lại và các công nghệ hỗ trợ. Đừng bắt người đọc nhấp lại mục lục để sửa một lỗi điều hướng mà ứng dụng có thể xử lý.

## 9. Các bước kiểm tra trong DevTools và trình duyệt

1. **Kiểm tra đường dẫn**: mở `/cam-nang#tien-coc` trên một trang có thật, bảo đảm tài liệu được tải và `id="tien-coc"` tồn tại.
2. **Nhấp từng liên kết mục lục**: xem thanh địa chỉ có fragment đúng không và trang có cuộn tới tiêu đề tương ứng không.
3. **Mở trực tiếp URL**: sao chép URL có fragment vào tab mới; kiểm tra vị trí đích sau khi trang tải.
4. **Thử bằng bàn phím**: dùng Tab chọn liên kết, Enter kích hoạt; sau khi đến mục, kiểm tra thứ tự focus và khả năng tiếp tục đọc/di chuyển phù hợp.
5. **Dùng DevTools → Elements**: tìm `id` đang được liên kết; kiểm tra giá trị, trùng lặp và cấu trúc DOM.
6. **Tắt JavaScript và tải lại**: nội dung cùng mục lục HTML có hoạt động không? Nếu không, xác định phần nào đang phụ thuộc script.
7. **Tắt CSS hoặc thử bố cục nhỏ**: tiêu đề có bị che bởi thanh cố định, hoặc mất dấu focus không?
8. **Kiểm tra Quay lại/Tiến tới**: sau khi mở vài fragment khác nhau, thử History của trình duyệt.
9. **Nếu có trình đọc màn hình**: xem skip link, tiêu đề và các vùng điều hướng có được công bố dễ hiểu không.

Có thể dùng đoạn ngắn sau trong **Console** để kiểm tra xem những liên kết chỉ chứa fragment của trang có ID đích hay không:

```js
const fragmentLinks = [...document.querySelectorAll('a[href^="#"]')]
  .filter((link) => link.getAttribute('href').length > 1);

for (const link of fragmentLinks) {
  const href = link.getAttribute('href');
  const fragment = href.slice(1);
  let decoded;

  try {
    decoded = decodeURIComponent(fragment);
  } catch {
    console.warn('Fragment không giải mã được:', href);
    continue;
  }

  const target = document.getElementById(decoded);
  console.log(href, target ? 'Có đích' : 'Thiếu đích');
}
```

Đây chỉ là **kiểm tra nhanh cho liên kết `href="#..."` thông thường** trên DOM hiện tại. Nó không bao quát mọi quy tắc fragment, những trường hợp có `<base>`, fragment đặc biệt, tài liệu khác hoặc mục tiêu xuất hiện sau đó. Không xem đây là bộ xác thực toàn diện cho mọi URL.

### Phòng ngừa trùng ID

Nếu danh sách phòng được sinh từ dữ liệu, các thẻ có thể cùng tên hoặc cùng tiêu đề. Đừng tạo ID chỉ từ chuỗi tiêu đề nếu dễ trùng:

```html
<!-- Hai thẻ có thể cùng tên “Phòng đẹp” nhưng ID khác nhau -->
<article id="phong-101">
  <h2>Phòng đẹp</h2>
  <a href="#phong-102">Xem phòng tiếp theo</a>
</article>

<article id="phong-102">
  <h2>Phòng đẹp</h2>
  <p>Phòng thứ hai trong danh sách.</p>
</article>
```

Dùng khóa ổn định từ dữ liệu, chẳng hạn mã phòng, sẽ hạn chế xung đột khi dựng nhiều phần tử lặp lại. Mỗi đường dẫn `#phong-101` và `#phong-102` đi tới một mục khác nhau.

## 10. Bài thực hành: sửa mục lục không đến đúng vị trí

Trang sau có liên kết bị lỗi:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Điều cần biết khi thuê phòng</title>
  </head>
  <body>
    <h1>Điều cần biết khi thuê phòng</h1>

    <nav>
      <a href="#gia-thue">Giá thuê</a>
      <a href="#tien-coc">Tiền cọc</a>
      <a href="#">Liên hệ</a>
    </nav>

    <main>
      <h2 id="Gia-Thue">Giá thuê</h2>
      <p>Kiểm tra giá niêm yết và phí phát sinh.</p>

      <h2 id="gia-thue">Tiền cọc</h2>
      <p>Xác nhận điều kiện hoàn tiền cọc.</p>

      <h2 id="lien-he">Liên hệ</h2>
      <p>Liên hệ bên cho thuê để hẹn lịch xem phòng.</p>
    </main>
  </body>
</html>
```

**Yêu cầu:**

1. Xác định vì sao liên kết **Giá thuê** và **Tiền cọc** không đến đúng tiêu đề như dự kiến.
2. Sửa tất cả `href` và `id` để mỗi liên kết có một đích duy nhất.
3. Đổi liên kết “Liên hệ” để nhảy đến mục `Liên hệ`, không dùng `href="#"`.
4. Bổ sung liên kết bỏ qua điều hướng để người dùng bàn phím đến `main` nhanh hơn.
5. Thêm CSS để làm nổi bật tiêu đề đang được điều hướng đến bằng `:target`, đồng thời giữ trang hữu ích khi không có CSS.
6. Giải thích cách tự kiểm tra lời giải với JavaScript bị tắt.

### Lời giải gợi ý để tự đối chiếu

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Điều cần biết khi thuê phòng</title>
    <style>
      h2:target {
        outline: 2px solid #205b84;
        outline-offset: 0.25rem;
      }
      h2[id] {
        scroll-margin-top: 1.5rem;
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung-chinh">Bỏ qua điều hướng</a>
    <header>
      <h1>Điều cần biết khi thuê phòng</h1>
      <nav aria-label="Mục lục trang">
        <ul>
          <li><a href="#gia-thue">Giá thuê</a></li>
          <li><a href="#tien-coc">Tiền cọc</a></li>
          <li><a href="#lien-he">Liên hệ</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh" tabindex="-1">
      <h2 id="gia-thue">Giá thuê</h2>
      <p>Kiểm tra giá niêm yết và phí phát sinh.</p>

      <h2 id="tien-coc">Tiền cọc</h2>
      <p>Xác nhận điều kiện hoàn tiền cọc.</p>

      <h2 id="lien-he">Liên hệ</h2>
      <p>Liên hệ bên cho thuê để hẹn lịch xem phòng.</p>
    </main>
  </body>
</html>
```

**Giải thích:** Ban đầu `href="#gia-thue"` trỏ vào tiêu đề **Tiền cọc** vì đó mới là phần tử có ID viết thường `gia-thue`; tiêu đề **Giá thuê** có ID khác chữ hoa/thường. `href="#tien-coc"` thiếu đích, còn `href="#"` không trỏ cụ thể đến mục Liên hệ. Lời giải gắn ID riêng, khớp từng liên kết và thêm skip link đến `main`. CSS `:target` chỉ hỗ trợ hiển thị, không điều khiển việc cuộn.

**Tự kiểm tra:** lưu HTML vào tệp UTF-8, mở trong trình duyệt, nhấp cả ba mục, kiểm tra fragment ở thanh địa chỉ, sau đó thử dùng Tab/Enter. Tắt JavaScript, tải lại và thử lần nữa: mục lục vẫn hoạt động vì dùng hành vi liên kết có sẵn của trình duyệt. Tắt CSS để xác nhận nội dung và thứ tự đọc không mất.

## Ghi nhớ

- Fragment là phần sau dấu `#` của URL; trên trang HTML, `#id` thường xác định phần tử có `id` tương ứng.
- Điểm đến cần ID hợp lệ, **duy nhất và ổn định**; mọi `href="#..."` phải khớp với ID dự định.
- Liên kết `a href` hoạt động bằng cơ chế HTML gốc, giữ địa chỉ có thể chia sẻ và lịch sử điều hướng mà không cần script.
- `nav`, `ul`, tiêu đề rõ ràng và skip link giúp người đọc định hướng; kiểm tra focus và khả năng dùng bàn phím ở trình duyệt mục tiêu.
- `:target`, `scroll-margin-top` và các kiểu CSS khác chỉ cải thiện trải nghiệm hiển thị. Nội dung cốt lõi và các điểm đích nên có sẵn trong HTML để vẫn dùng được khi mạng chậm hoặc tài nguyên gặp lỗi.
