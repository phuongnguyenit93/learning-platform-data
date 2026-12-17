# Phân trang và liên kết tới nhóm kết quả

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích mục đích của **phân trang** khi có nhiều kết quả và lý do mỗi trang kết quả nên có một URL có thể mở trực tiếp.
- Dùng `nav`, `ul`, `li` và `a href` để tạo điều hướng **Trang trước – các trang số – Trang sau** có ngữ nghĩa.
- Phân biệt tham số trang trong URL, chẳng hạn `?page=2`, với fragment `#ket-qua` để chuyển đến vùng kết quả.
- Tạo các liên kết trong cùng tài liệu đến **nhóm kết quả** bằng `id` duy nhất, đồng thời xác định khi nào một nhóm nằm ở trang khác.
- Bảo toàn bộ lọc, từ khóa và cách sắp xếp khi chuyển trang; trình bày rõ trang hiện tại và số kết quả.
- Kiểm tra khả năng sử dụng bằng bàn phím, trình đọc màn hình và hành vi khi CSS, JavaScript hoặc tài nguyên mạng gặp lỗi.

## 1. Khi nào cần phân trang?

Một trang tìm phòng có thể trả về vài chục hoặc vài nghìn kết quả. Hiển thị toàn bộ trong một lần tải có thể khiến trang dài, tốn tài nguyên và khó tìm lại vị trí. **Phân trang** (*pagination*) chia một tập kết quả thành các phần có thể truy cập tuần tự hoặc trực tiếp.

Ví dụ giả định: một phép tìm kiếm cho ra **23 phòng**, mỗi trang hiển thị tối đa **10 phòng**:

| Trang | Khoảng kết quả | Số kết quả trên trang |
| --- | --- | --- |
| 1 | 1–10 | 10 |
| 2 | 11–20 | 10 |
| 3 | 21–23 | 3 |

Với cách chia đó, người dùng cần biết họ đang ở trang nào, có thể chuyển sang trang khác và có đường dẫn quay lại trang kết quả đang xem. Trong ứng dụng thật, thứ tự kết quả và tổng số lượng phải lấy từ dữ liệu truy vấn hiện hành, không điền cứng những con số giả định.

Điều hướng phân trang có hai yêu cầu riêng:

1. **Chọn tập kết quả cần xem**: thường thể hiện bằng URL như `/tim-phong?page=2`. Máy chủ hoặc ứng dụng phải cung cấp đúng nhóm dữ liệu cho trang 2.
2. **Đưa người đọc đến vùng kết quả trong tài liệu**: có thể dùng fragment như `#ket-qua` để trình duyệt cuộn tới vị trí của phần tử đích sau khi trang được mở.

Hai cơ chế có thể kết hợp:

```text
/tim-phong?khu-vuc=quan-3&page=2#ket-qua
└──── Đường dẫn ────┘└──── Query ─────┘└ fragment ┘
```

Trong ví dụ, tham số `khu-vuc` và `page` xác định bộ lọc và phần dữ liệu cần trả về; `#ket-qua` xác định nơi người dùng muốn đến trong trang HTML. **Fragment không được gửi trong yêu cầu HTTP tới máy chủ.** Trình duyệt xử lý fragment ở phía người dùng.

## 2. Dùng liên kết thật để chuyển trang

Phân trang là **điều hướng giữa các URL/tập kết quả**, vì vậy phần tử phù hợp là `<a href="...">`. Bọc các liên kết trong `nav` giúp nhận diện vùng điều hướng; `ul` và `li` nhóm các lựa chọn ngang hàng.

Ví dụ người dùng đang ở **trang 2 trên 3 trang**:

```html
<nav aria-label="Phân trang kết quả tìm phòng">
  <ul>
    <li><a href="?page=1#ket-qua">Trang trước</a></li>
    <li><a href="?page=1#ket-qua" aria-label="Trang 1">1</a></li>
    <li>
      <a href="?page=2#ket-qua" aria-current="page"
         aria-label="Trang 2, trang hiện tại">2</a>
    </li>
    <li><a href="?page=3#ket-qua" aria-label="Trang 3">3</a></li>
    <li><a href="?page=3#ket-qua">Trang sau</a></li>
  </ul>
</nav>
```

Ở đây, `?page=1` là URL tương đối với **đường dẫn tài liệu hiện tại**. Đoạn mã chỉ minh họa một truy vấn không có bộ lọc khác. Nếu trang có tìm kiếm hoặc bộ lọc đang áp dụng, các liên kết còn phải giữ lại tham số tương ứng.

### Vai trò của từng phần tử và thuộc tính

| Thành phần | Vai trò |
| --- | --- |
| `nav` | Đánh dấu vùng điều hướng. Khi trang còn có menu chính, dùng tên dễ phân biệt như `aria-label="Phân trang kết quả tìm phòng"`. |
| `ul` và `li` | Cho biết các liên kết thuộc cùng một nhóm lựa chọn. |
| `a href` | Tạo đường dẫn thật, có thể nhấp, mở tab mới, sao chép và hoạt động khi JavaScript tắt. |
| `aria-current="page"` | Xác định liên kết biểu thị **trang hiện tại** trong tập liên kết. |
| `aria-label="Trang 3"` | Bổ sung tên dễ hiểu cho liên kết chỉ hiện chữ số `3`. |
| `#ket-qua` | Yêu cầu trình duyệt định vị tới phần tử có `id="ket-qua"` sau khi mở trang đích. |

Chỉ nên đánh dấu **một trang hiện tại** trong một bộ phân trang. `aria-current` cung cấp ý nghĩa trạng thái; CSS có thể dùng bộ chọn `[aria-current="page"]` để tạo kiểu nổi bật.

Nếu trang hiện tại không cần nhấp vào chính nó, có thể dùng một phần tử văn bản thay cho liên kết:

```html
<li><span aria-current="page">Trang 2, hiện tại</span></li>
```

Hai cách đều có thể phù hợp. Với liên kết hiện tại, người dùng còn có thể sao chép URL bằng các thao tác thông thường; với phần tử văn bản, họ không phải gặp một liên kết tự mở lại trang đang xem. Hãy chọn nhất quán với thiết kế.

### Trang đầu và trang cuối

Ở trang 1, không có trang trước; ở trang cuối, không có trang sau. **Bỏ liên kết không có đích hợp lệ** là cách đơn giản:

```html
<!-- Ví dụ ở trang 1 của một tập có ba trang -->
<nav aria-label="Phân trang">
  <ul>
    <li><span aria-current="page">Trang 1, hiện tại</span></li>
    <li><a href="?page=2#ket-qua">Trang 2</a></li>
    <li><a href="?page=3#ket-qua">Trang 3</a></li>
    <li><a href="?page=2#ket-qua">Trang sau</a></li>
  </ul>
</nav>
```

Đừng dùng `href="#"` làm “Trang trước” giả hoặc trỏ trang cuối tới số trang không tồn tại. Một liên kết có `href` vẫn là liên kết điều hướng, dù được làm mờ bằng CSS. Nếu cần hiển thị trạng thái không khả dụng, có thể dùng `span` diễn đạt rõ ràng hoặc bỏ mục đó.

## 3. Giữ nguyên bộ lọc và cách sắp xếp khi đổi trang

Khi người dùng đang xem kết quả cho khu vực Quận 3, sắp xếp theo giá tăng dần, chuyển sang trang 2 phải giữ nguyên các điều kiện này. Nếu liên kết chỉ ghi `?page=2`, các tham số query khác có thể bị mất.

Ví dụ URL hiện tại:

```text
/tim-phong?khu-vuc=quan-3&sap-xep=gia-tang&page=1#ket-qua
```

Liên kết phân trang phù hợp:

```html
<nav aria-label="Phân trang kết quả">
  <ul>
    <li><a href="?khu-vuc=quan-3&amp;sap-xep=gia-tang&amp;page=1#ket-qua"
           aria-current="page">Trang 1, hiện tại</a></li>
    <li><a href="?khu-vuc=quan-3&amp;sap-xep=gia-tang&amp;page=2#ket-qua">Trang 2</a></li>
    <li><a href="?khu-vuc=quan-3&amp;sap-xep=gia-tang&amp;page=3#ket-qua">Trang 3</a></li>
  </ul>
</nav>
```

Trong **thuộc tính HTML**, dấu `&` ngăn cách tham số query được viết thành `&amp;` trong mã nguồn. Trình duyệt diễn giải thực thể HTML này thành dấu `&` trong URL thật. Các ví dụ URL ở dạng văn bản thông thường không cần `&amp;`.

Điểm cần nhớ:

- `khu-vuc=quan-3` và `sap-xep=gia-tang` được **bảo toàn** khi đổi trang.
- `page` thay đổi theo đích điều hướng.
- `#ket-qua` có thể giữ người đọc gần đầu vùng kết quả sau khi mở trang khác, nếu trang đích có ID đó.
- Nếu người dùng **thay bộ lọc**, ứng dụng thường nên đưa họ về trang đầu của tập kết quả mới. Giữ nguyên `page=9` sau khi đổi sang bộ lọc chỉ có hai trang sẽ tạo trạng thái không hợp lệ.

### Sinh URL bằng JavaScript khi cần

Một ứng dụng tương tác có thể cần tự tạo liên kết từ URL hiện tại. API `URL` và `URLSearchParams` giúp tránh nối chuỗi thủ công:

```js
function taoUrlTrang(soTrang) {
  const url = new URL(window.location.href);
  url.searchParams.set('page', String(soTrang));
  url.hash = 'ket-qua';
  return url.pathname + url.search + url.hash;
}

console.log(taoUrlTrang(2));
```

Nếu URL hiện tại có `khu-vuc` và `sap-xep`, chúng vẫn ở lại trong `searchParams` trừ khi mã xóa hoặc thay đổi chúng. Đoạn mã trên chỉ minh họa cách tạo URL; các liên kết quan trọng nên được kết xuất sẵn bằng `href` khi có thể, để không phụ thuộc vào việc JavaScript đã chạy. Đầu vào `soTrang` cần được kiểm tra là số trang hợp lệ trước khi sinh liên kết.

Trong sản phẩm thật, máy chủ phải đọc và kiểm tra tham số query, áp dụng cùng bộ lọc và cách sắp xếp cho mọi trang. URL chỉ có ý nghĩa nếu dữ liệu trả về tương ứng với nó.

## 4. Liên kết đến nhóm kết quả bên trong cùng tài liệu

Một trang kết quả có thể chia thành nhóm như “Phòng đơn” và “Căn hộ nhỏ”. Nếu các nhóm **đang hiện diện trong tài liệu**, có thể tạo mục lục nhóm bằng fragment.

```html
<nav aria-label="Nhóm kết quả trên trang này">
  <ul>
    <li><a href="#nhom-phong-don">Đến nhóm Phòng đơn</a></li>
    <li><a href="#nhom-can-ho">Đến nhóm Căn hộ nhỏ</a></li>
  </ul>
</nav>

<main id="ket-qua">
  <h1>Kết quả tìm phòng</h1>

  <section id="nhom-phong-don" aria-labelledby="tieu-de-phong-don">
    <h2 id="tieu-de-phong-don">Phòng đơn</h2>
    <ul>
      <li><a href="/phong/104">Phòng 104</a></li>
      <li><a href="/phong/105">Phòng 105</a></li>
    </ul>
  </section>

  <section id="nhom-can-ho" aria-labelledby="tieu-de-can-ho">
    <h2 id="tieu-de-can-ho">Căn hộ nhỏ</h2>
    <ul>
      <li><a href="/phong/106">Căn hộ 106</a></li>
    </ul>
  </section>
</main>
```

Hai loại liên kết đang phục vụ những mục đích khác nhau:

| Liên kết | Tác dụng | Điều kiện |
| --- | --- | --- |
| `href="#nhom-phong-don"` | Đến nhóm đang có trong tài liệu hiện tại. | Phần tử đích có `id="nhom-phong-don"`. |
| `href="?page=3#ket-qua"` | Mở phần dữ liệu trang 3 và chuyển đến vùng kết quả. | Trang 3 tồn tại và có phần tử `id="ket-qua"`. |
| `href="/tim-phong?page=2#nhom-can-ho"` | Mở trang 2 rồi đến nhóm Căn hộ nhỏ ở **trang 2**. | Nhóm này thật sự tồn tại trong HTML của trang 2. |

**Không tạo liên kết fragment đến nhóm không xuất hiện trên trang đích.** Nếu nhóm “Căn hộ nhỏ” chỉ nằm ở trang 2, liên kết `#nhom-can-ho` từ trang 1 sẽ không tự chuyển tới trang 2. Cần đưa cả địa chỉ của trang 2 vào `href`, hoặc thiết kế một trang tổng hợp khác có nhóm đó.

### ID ổn định và duy nhất

`id` phải không rỗng, không chứa khoảng trắng ASCII và duy nhất trong một tài liệu. Phân biệt chữ hoa/chữ thường:

```html
<!-- Đúng -->
<a href="#nhom-phong-don">Phòng đơn</a>
<section id="nhom-phong-don">
  <h2>Phòng đơn</h2>
</section>

<!-- Sai: href khác ID -->
<a href="#Nhom-Can-Ho">Căn hộ nhỏ</a>
<section id="nhom-can-ho">
  <h2>Căn hộ nhỏ</h2>
</section>
```

Nếu tạo nhóm từ dữ liệu, tránh sinh ID trùng chỉ từ tên hiển thị khi nhiều nhóm có cùng tên. Một URL đã được chia sẻ với fragment `#nhom-phong-don` sẽ hỏng đích nếu trang đích đổi ID; nên giữ định danh ổn định qua các lần chỉnh sửa nội dung.

## 5. Ví dụ hoàn chỉnh: trang 2 của bộ kết quả

Giả sử bộ lọc “Quận 3” cho **8 kết quả**, chia **3 trang**, tối đa **3 kết quả mỗi trang**. Trang 2 hiển thị kết quả thứ **4–6**. Ba kết quả và các địa chỉ dưới đây là dữ liệu minh họa. Máy chủ của ứng dụng giả định có thể trả HTML tương ứng với `/tim-phong?khu-vuc=quan-3&page=2`.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Trang 2 – Kết quả tìm phòng Quận 3 | Ví dụ</title>
    <style>
      .phan-trang ul,
      .nhom-ket-qua ul {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem;
      }

      .phan-trang a[aria-current="page"] {
        font-weight: 700;
        text-decoration: underline;
      }

      :target {
        scroll-margin-top: 1.5rem;
        outline: 2px solid #245b82;
        outline-offset: 0.25rem;
      }
    </style>
  </head>
  <body>
    <a href="#ket-qua">Bỏ qua điều hướng, đến kết quả</a>

    <header>
      <h1>Tìm phòng ở Quận 3</h1>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/tim-phong">Tìm phòng</a>
      </nav>
    </header>

    <form action="/tim-phong" method="get">
      <label for="khu-vuc">Khu vực</label>
      <select id="khu-vuc" name="khu-vuc">
        <option value="quan-3" selected>Quận 3</option>
        <option value="quan-7">Quận 7</option>
      </select>
      <button type="submit">Tìm phòng</button>
    </form>

    <main id="ket-qua" tabindex="-1">
      <h2>Kết quả tìm phòng</h2>
      <p>Đang xem trang 2/3, kết quả 4–6 trong tổng số 8.</p>

      <nav class="nhom-ket-qua" aria-label="Nhóm kết quả trên trang 2">
        <ul>
          <li><a href="#nhom-phong-don">Phòng đơn</a></li>
          <li><a href="#nhom-can-ho">Căn hộ nhỏ</a></li>
        </ul>
      </nav>

      <section id="nhom-phong-don" aria-labelledby="tieu-de-phong-don">
        <h3 id="tieu-de-phong-don">Phòng đơn</h3>
        <ul>
          <li>
            <article>
              <h4><a href="/phong/104">Phòng 104</a></h4>
              <p>Diện tích 24 m²; có cửa sổ.</p>
            </article>
          </li>
          <li>
            <article>
              <h4><a href="/phong/105">Phòng 105</a></h4>
              <p>Diện tích 26 m²; có chỗ để xe.</p>
            </article>
          </li>
        </ul>
      </section>

      <section id="nhom-can-ho" aria-labelledby="tieu-de-can-ho">
        <h3 id="tieu-de-can-ho">Căn hộ nhỏ</h3>
        <ul>
          <li>
            <article>
              <h4><a href="/phong/106">Căn hộ 106</a></h4>
              <p>Diện tích 32 m²; có khu bếp.</p>
            </article>
          </li>
        </ul>
      </section>

      <nav class="phan-trang" aria-label="Phân trang kết quả tìm phòng">
        <ul>
          <li>
            <a href="?khu-vuc=quan-3&amp;page=1#ket-qua">Trang trước</a>
          </li>
          <li>
            <a href="?khu-vuc=quan-3&amp;page=1#ket-qua"
               aria-label="Trang 1">1</a>
          </li>
          <li>
            <a href="?khu-vuc=quan-3&amp;page=2#ket-qua"
               aria-current="page"
               aria-label="Trang 2, trang hiện tại">2</a>
          </li>
          <li>
            <a href="?khu-vuc=quan-3&amp;page=3#ket-qua"
               aria-label="Trang 3">3</a>
          </li>
          <li>
            <a href="?khu-vuc=quan-3&amp;page=3#ket-qua">Trang sau</a>
          </li>
        </ul>
      </nav>
    </main>

    <footer>
      <p>Thông tin phòng trong trang này chỉ dùng để học HTML.</p>
    </footer>
  </body>
</html>
```

### Vì sao ví dụ này hoạt động tốt?

1. Mỗi trang kết quả có URL với `page` nên có thể mở lại hoặc gửi cho người khác.
2. Bộ lọc `khu-vuc=quan-3` được giữ trong từng liên kết phân trang. Biểu mẫu `method="get"` dùng tên trường tương ứng, nên khi thay khu vực sẽ tạo truy vấn mới mà không giữ trang 2 một cách vô tình.
3. `main id="ket-qua"` tồn tại trong HTML ban đầu, là đích chung của liên kết bỏ qua điều hướng và liên kết phân trang.
4. Hai nhóm kết quả có ID riêng; mục lục nhóm chỉ trỏ đến những nhóm **thật sự có mặt trên trang 2**.
5. `aria-current="page"` đánh dấu trang 2. Tên các vùng `nav` khác nhau giúp phân biệt menu chính, nhóm kết quả và phân trang.
6. Các kết quả có liên kết `a href` tới trang chi tiết; các đường dẫn hoạt động theo trình duyệt nếu ứng dụng cung cấp trang đích.
7. Không có JavaScript bắt buộc để dùng danh sách, biểu mẫu GET, liên kết nhóm hay phân trang. CSS chỉ thay đổi cách trình bày.

Ví dụ trình bày ba kết quả bằng `ul` vì đây là một nhóm kết quả được liệt kê. Nếu danh sách thể hiện **thứ hạng** có ý nghĩa (ví dụ kết quả 4, 5, 6 theo một thứ tự xếp hạng rõ ràng), có thể cân nhắc `ol start="4"` với mỗi kết quả là một `li`, miễn là cách đánh số phản ánh đúng dữ liệu.

## 6. Khả năng tiếp cận của phân trang

Điều hướng phân trang xuất hiện lặp lại trên nhiều trang; những chi tiết nhỏ giúp người dùng nhận biết trạng thái nhanh hơn.

### Vùng điều hướng có tên rõ

Một website có thể có menu chính, breadcrumb, mục lục và phân trang. Dùng tên có ý nghĩa cho từng vùng:

```html
<nav aria-label="Điều hướng chính">...</nav>
<nav aria-label="Nhóm kết quả">...</nav>
<nav aria-label="Phân trang kết quả">...</nav>
```

Không cần tạo `role="navigation"` cho `nav` vì HTML đã cung cấp ngữ nghĩa đó. Nếu đặt hai bộ phân trang giống nhau ở đầu và cuối danh sách, nên dùng nhãn nhất quán và kiểm tra khả năng phân biệt khi người dùng duyệt danh sách landmark.

### Trạng thái trang hiện tại

Chỉ thay màu nút số 2 không đủ. `aria-current="page"` thể hiện bằng ngữ nghĩa rằng trang 2 đang được xem:

```html
<a href="?page=2#ket-qua" aria-current="page">Trang 2</a>
```

Có thể tạo kiểu từ chính trạng thái này:

```css
.phan-trang [aria-current="page"] {
  font-weight: bold;
  border-bottom: 0.2rem solid currentColor;
}
```

Với các số chỉ có `1`, `2`, `3`, nên cung cấp tên truy cập như `aria-label="Trang 3"`, hoặc hiển thị rõ “Trang 3” bằng văn bản. Không dùng `aria-selected` để thay `aria-current` trong bộ liên kết điều hướng thông thường; `aria-selected` dùng cho các mẫu thành phần có chọn lựa như tab, không phải trạng thái trang hiện tại của navigation.

### Bàn phím, focus và điểm đến

- Dùng `a href` thật để người dùng Tab tới liên kết rồi nhấn Enter. Không đặt toàn bộ điều hướng trong `span` có xử lý `onclick`.
- Không xóa dấu focus của trình duyệt bằng `outline: none` nếu không cung cấp kiểu thay thế đủ rõ.
- Mục tiêu `#ket-qua` nên là một vùng có tiêu đề. `tabindex="-1"` trên `main` có thể hỗ trợ focus theo chương trình mà không thêm vùng vào thứ tự Tab.
- Sau khi chuyển trang, trang đích nên có `title` và tiêu đề nội dung thể hiện bộ lọc/trang hiện tại. Hãy kiểm tra cách trình duyệt xử lý vị trí cuộn và focus vì hành vi cụ thể có thể khác nhau.
- Nếu dùng tải kết quả bằng AJAX mà không điều hướng tài liệu, cần quản lý focus, trạng thái tải và thông báo kết quả bằng cơ chế thích hợp; ví dụ một vùng trạng thái `role="status"` với thông điệp ngắn. Không cần dùng vùng thông báo sống cho toàn bộ danh sách kết quả.

## 7. Tải chậm, lỗi mạng và nội dung động

HTML có ngữ nghĩa và liên kết thật giúp phân trang hoạt động ngay cả khi JavaScript chưa chạy. Một số tình huống cần xem xét:

| Tình huống | Điều cần bảo đảm |
| --- | --- |
| JavaScript tải chậm hoặc lỗi | Các `a href` đã có URL hợp lệ; máy chủ trả được trang kết quả tương ứng. |
| CSS không tải | Trình duyệt vẫn hiển thị liên kết và các nhóm `ul`; thứ tự đọc vẫn hợp lý. |
| Ảnh của một kết quả không tải | Tiêu đề, mô tả, liên kết chi tiết vẫn có trong HTML; ảnh có `alt` thích hợp nếu mang thông tin. |
| URL trang 4 trong khi chỉ còn 3 trang | Ứng dụng xử lý trang vượt phạm vi rõ ràng, ví dụ hướng dẫn về trang hợp lệ hoặc thông báo không có dữ liệu. |
| Kết quả tìm kiếm bằng 0 | Hiển thị thông báo “Không tìm thấy kết quả” và cách đổi bộ lọc, không tạo phân trang vô nghĩa. |
| Bộ lọc thay đổi | Đặt lại trang bắt đầu thích hợp, cập nhật tổng số và URL. |
| Dữ liệu thay đổi giữa hai lần tải | Sắp xếp đủ ổn định để hạn chế lặp hoặc bỏ sót mục; không hứa số lượng cố định khi dữ liệu biến động. |

### Phân trang phía máy chủ và tải bằng JavaScript

Có hai hướng phổ biến:

- **Trang HTML theo URL:** mỗi `?page=n` trả về nội dung kết quả đã dựng. Người dùng có thể mở trang trực tiếp, bookmark và chuyển trang không cần mã JavaScript.
- **Giao diện cập nhật động:** khi chọn trang, JavaScript lấy dữ liệu mới rồi thay DOM. Cách này có thể mượt hơn nhưng cần xử lý tải, lỗi, lịch sử URL, focus và khả năng mở trực tiếp URL. Một cách nâng cao là giữ `href` thật làm phương án gốc, rồi JavaScript chỉ tăng cường trải nghiệm nếu chạy thành công.

Ví dụ không nên là điểm khởi đầu duy nhất nếu không có phương án dự phòng:

```html
<!-- Không có href: chỉ hoạt động nếu JS đã gắn xử lý -->
<span onclick="taiTrang(2)">Trang 2</span>
```

Thay vào đó:

```html
<a href="?page=2#ket-qua">Trang 2</a>
```

Nếu script có khả năng tải trang động, nó có thể bắt sự kiện chọn liên kết một cách cẩn thận, nhưng vẫn cần duy trì URL và xử lý các trường hợp mở tab mới, truy cập trực tiếp, nút Quay lại hoặc script bị lỗi. Không nên chặn mặc định hành vi liên kết nếu chưa thể bảo đảm điều hướng tương đương.

### Số trang và con trỏ dữ liệu

Phân trang đánh số như `?page=2` thích hợp khi ứng dụng có thể xác định các vị trí/trang trong danh sách. Một số nguồn dữ liệu lớn hoặc thay đổi liên tục dùng **cursor pagination**, ví dụ `?cursor=abc123`, để truy xuất phần kế tiếp. Cursor là dữ liệu ứng dụng cần xử lý trên máy chủ; không thể tự suy ra trang 5 chỉ từ cursor nếu backend không cung cấp ánh xạ đó.

Người dùng vẫn cần các liên kết có đích rõ như “Kết quả tiếp theo” hoặc “Kết quả trước”. Với cursor, chỉ hiển thị số trang khi ứng dụng thật sự có khái niệm số trang và biết URL tương ứng. Khi sắp xếp kết quả theo thời gian hoặc giá, nên có quy tắc thứ tự ổn định và tiêu chí phụ để giảm khả năng mục bị lặp hoặc mất giữa các lần phân trang.

## 8. Lỗi phổ biến và cách sửa

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `button` cho mọi số trang trong khi đích là URL khác. | Người dùng khó sao chép/mở tab mới, script có thể trở thành bắt buộc. | Dùng `a href` cho điều hướng đến trang kết quả. |
| Dùng `href="#"` cho “Trang sau”. | Có thể đưa người đọc lên đầu mà không tải kết quả mới. | Tạo URL trang kế tiếp thật hoặc bỏ mục khi không có trang sau. |
| Mọi liên kết đều trỏ `?page=1`. | Nhìn thấy nhiều lựa chọn nhưng dữ liệu không đổi. | Sinh `href` theo đúng trang đích và kiểm tra đầu ra. |
| Không giữ `khu-vuc` hoặc `sap-xep` khi đổi trang. | Người dùng bị mất bộ lọc hoặc thay thứ tự kết quả. | Bảo toàn tham số cần thiết khi tạo URL. |
| Chỉ dùng màu để báo trang hiện tại. | Người dùng có thể không nhận ra trạng thái khi không thấy màu. | Dùng `aria-current="page"` và kiểu phân biệt rõ. |
| Liên kết `#nhom-can-ho` khi nhóm nằm ở trang khác. | Không tìm được mục trong trang hiện tại. | Link đến URL đúng trang cộng fragment, hoặc đến một mục đang tồn tại. |
| Nhiều nhóm cùng `id="nhom-ket-qua"`. | Fragment có đích mơ hồ, các tham chiếu DOM/ARIA có thể sai. | Đặt ID khác nhau và ổn định cho từng nhóm. |
| Tải toàn bộ danh sách bằng JS nhưng không có trạng thái lỗi. | Trang trống khi script/API không hoạt động. | Cung cấp HTML ban đầu hoặc trạng thái tải/lỗi và liên kết dự phòng. |
| Để người dùng ở trang 7 sau khi đổi bộ lọc chỉ còn 2 trang. | Trang không có kết quả dù bộ lọc vẫn tìm thấy dữ liệu. | Đặt lại số trang phù hợp, thông báo rõ khi trang vượt phạm vi. |
| Chỉ có các nút « và » không có tên. | Khó hiểu đích với người đọc màn hình. | Viết “Trang trước”, “Trang sau” hoặc bổ sung tên truy cập tương đương. |

## 9. Thực hành: sửa bộ phân trang và liên kết nhóm

Giả sử website ví dụ có **12 kết quả cho bộ lọc Quận 3**, hiển thị **5 kết quả mỗi trang**, tức **3 trang**. Người dùng đang ở trang 2. Trang 2 có hai nhóm thực sự xuất hiện trong HTML: “Phòng đơn” và “Căn hộ nhỏ”.

Đoạn HTML sau đang có một số vấn đề:

```html
<h1>Kết quả phòng ở Quận 3</h1>

<div id="ket-qua">
  <h2>Danh sách kết quả</h2>
  <a href="#can-ho-nho">Xem căn hộ nhỏ</a>

  <section id="phong-don">
    <h3>Phòng đơn</h3>
    <p>Các kết quả phòng đơn trên trang 2.</p>
  </section>
  <section id="can-ho">
    <h3>Căn hộ nhỏ</h3>
    <p>Các kết quả căn hộ nhỏ trên trang 2.</p>
  </section>
</div>

<div class="pagination">
  <span onclick="taiTrang(1)">«</span>
  <a href="?page=1">1</a>
  <a href="?page=2">2</a>
  <a href="?page=3">3</a>
  <a href="#">»</a>
</div>
```

**Yêu cầu:**

1. Tạo vùng phân trang bằng `nav` có tên phù hợp, danh sách `ul`/`li` và liên kết `a href`.
2. Sửa các URL để giữ tham số `khu-vuc=quan-3`, có `page` đúng và fragment `#ket-qua`.
3. Đánh dấu trang 2 là trang hiện tại bằng `aria-current="page"`.
4. Sửa liên kết đến nhóm “Căn hộ nhỏ” để fragment khớp chính xác với ID đích.
5. Thay nút “«”/“»” bằng những liên kết có tên rõ “Trang trước”/“Trang sau”, dẫn đến trang 1 và 3.
6. Viết một câu cho người đọc biết họ đang xem kết quả số mấy trên tổng số 12; giữ nội dung và liên kết hoạt động khi tắt JavaScript.

### Đáp án gợi ý để tự đối chiếu

Trang 1 có kết quả 1–5, trang 2 có kết quả **6–10**, trang 3 có kết quả 11–12.

```html
<h1>Kết quả phòng ở Quận 3</h1>

<main id="ket-qua" tabindex="-1">
  <h2>Danh sách kết quả</h2>
  <p>Trang 2/3: hiển thị kết quả 6–10 trong tổng số 12.</p>

  <nav aria-label="Nhóm kết quả trên trang này">
    <ul>
      <li><a href="#phong-don">Đến nhóm Phòng đơn</a></li>
      <li><a href="#can-ho">Đến nhóm Căn hộ nhỏ</a></li>
    </ul>
  </nav>

  <section id="phong-don" aria-labelledby="tieu-de-phong-don">
    <h3 id="tieu-de-phong-don">Phòng đơn</h3>
    <p>Các kết quả phòng đơn trên trang 2.</p>
  </section>

  <section id="can-ho" aria-labelledby="tieu-de-can-ho">
    <h3 id="tieu-de-can-ho">Căn hộ nhỏ</h3>
    <p>Các kết quả căn hộ nhỏ trên trang 2.</p>
  </section>

  <nav aria-label="Phân trang kết quả">
    <ul>
      <li>
        <a href="?khu-vuc=quan-3&amp;page=1#ket-qua">Trang trước</a>
      </li>
      <li>
        <a href="?khu-vuc=quan-3&amp;page=1#ket-qua">Trang 1</a>
      </li>
      <li>
        <a href="?khu-vuc=quan-3&amp;page=2#ket-qua"
           aria-current="page">Trang 2, hiện tại</a>
      </li>
      <li>
        <a href="?khu-vuc=quan-3&amp;page=3#ket-qua">Trang 3</a>
      </li>
      <li>
        <a href="?khu-vuc=quan-3&amp;page=3#ket-qua">Trang sau</a>
      </li>
    </ul>
  </nav>
</main>
```

**Giải thích:** Trong mã ban đầu, `href="#can-ho-nho"` không khớp `id="can-ho"`. Bộ phân trang chưa có landmark, thiếu nhãn rõ, không giữ bộ lọc, không có trang hiện tại và dùng hành động JavaScript thay liên kết thật. Bản sửa cung cấp URL thật cho từng trang, các nhóm có ID riêng và câu trạng thái để người đọc biết phần kết quả mình đang xem. Máy chủ hoặc ứng dụng vẫn phải trả đúng dữ liệu trang 1/2/3 theo URL.

### Tự kiểm tra trong trình duyệt

1. Đưa đáp án vào một tài liệu HTML có `<!doctype html>`, `html lang="vi"`, `head` với `meta charset="utf-8"` và `body`. Mở trang bằng URL thích hợp; với các đường dẫn `?page=...`, cần có máy chủ hoặc ứng dụng thực sự xử lý query để quan sát thay đổi dữ liệu.
2. Trong **DevTools → Elements**, xác nhận `#ket-qua`, `#phong-don` và `#can-ho` đều có đích duy nhất.
3. Nhấp liên kết nhóm và quan sát fragment trên thanh địa chỉ. Thử bấm Tab/Enter trên từng liên kết để kiểm tra thao tác bàn phím.
4. Kiểm tra `href` của các trang bằng cách sao chép địa chỉ liên kết: phải chứa `khu-vuc=quan-3` và `page` tương ứng. Đảm bảo `aria-current="page"` chỉ áp dụng cho trang 2.
5. Tắt JavaScript và thử lại: liên kết nhóm phải vẫn cuộn được; phân trang phải điều hướng tới URL mới. Việc dữ liệu đổi theo trang cần có backend/bản HTML đúng.
6. Tắt CSS hoặc giả lập mạng chậm: tiêu đề, số kết quả và các liên kết vẫn đọc được. Khi CSS dùng thanh đầu trang sticky, kiểm tra mục đích có bị che khuất và cân nhắc `scroll-margin-top`.

## Ghi nhớ

Phân trang là **điều hướng đến những phần khác nhau của tập kết quả**. Dùng `nav` và các liên kết `a href` có URL thật, giữ bộ lọc/trạng thái sắp xếp, thể hiện trang hiện tại với `aria-current="page"` và thông báo khoảng kết quả đang xem. Fragment `#id` có vai trò khác: đưa người đọc tới **một vùng hoặc nhóm kết quả có mặt trong tài liệu đích**. Hãy đặt ID duy nhất, dùng ngữ nghĩa HTML và văn bản liên kết rõ ràng; nhờ đó, người dùng vẫn có đường đi hợp lý khi JavaScript, CSS hoặc kết nối mạng không hoạt động như mong đợi.
