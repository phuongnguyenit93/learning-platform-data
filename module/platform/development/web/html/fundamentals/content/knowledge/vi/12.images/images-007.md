# `loading`, `decoding` và cân nhắc ảnh xuất hiện đầu trang

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **tải ảnh từ mạng**, **giải mã dữ liệu ảnh** và **vẽ ảnh lên màn hình** trong quá trình trình duyệt dựng trang.
- Giải thích hai giá trị `loading="eager"` và `loading="lazy"`; chọn cách tải dựa trên vị trí và vai trò của ảnh.
- Giải thích `decoding="auto"`, `decoding="async"`, `decoding="sync"` là các gợi ý về cách giải mã, không phải công tắc bật/tắt việc tải ảnh.
- Nhận biết ảnh xuất hiện ngay trong khung nhìn ban đầu (*above the fold*), đặc biệt là ảnh chính (*hero image*) có khả năng ảnh hưởng đến chỉ số **Largest Contentful Paint (LCP)**.
- Phối hợp `loading`, `decoding`, `fetchpriority`, `width`/`height` và `srcset`/`sizes` trong những trường hợp phù hợp.
- Giữ nội dung và bố cục hữu ích khi ảnh tải chậm, thất bại hoặc khi JavaScript/CSS không hoạt động; kiểm tra bằng DevTools.

## 1. Trình duyệt tải, giải mã và hiển thị ảnh như thế nào?

Khi gặp phần tử `<img>`, trình duyệt cần tìm được tài nguyên, nhận dữ liệu, giải mã định dạng ảnh (JPEG, PNG, WebP, AVIF, v.v.) rồi mới có thể vẽ các điểm ảnh lên trang. Những công việc này liên quan với nhau nhưng **không phải một bước duy nhất**.

```text
HTML đến trình duyệt
       │
       ▼
Phân tích HTML, tạo DOM và phát hiện <img>
       │
       ▼
Chọn tài nguyên ảnh (src / srcset / sizes)
       │
       ▼
Quyết định thời điểm và mức ưu tiên tải
       │
       ▼
Nhận dữ liệu ảnh từ bộ nhớ đệm hoặc mạng
       │
       ▼
Giải mã dữ liệu thành dạng dùng để hiển thị
       │
       ▼
Tính bố cục và vẽ ảnh lên màn hình
```

Trên thực tế, một số bước có thể diễn ra xen kẽ hoặc song song: trình duyệt có thể phát hiện tài nguyên khi vẫn đang phân tích HTML, tải một phần dữ liệu, dựng bố cục và cập nhật giao diện dần dần. Sơ đồ chỉ giúp phân biệt **những quyết định khác nhau**.

Ví dụ ảnh thông thường:

```html
<img
  src="/images/phong-101.jpg"
  alt="Phòng 101 có giường, bàn làm việc và cửa sổ"
  width="1200"
  height="800"
>
```

Nếu không khai báo gì thêm, trình duyệt tự quyết định thời điểm và cách tải/giải mã theo hành vi mặc định. Hai thuộc tính của bài này giúp đưa ra gợi ý:

- **`loading`** ảnh hưởng đến **thời điểm bắt đầu tải tài nguyên**.
- **`decoding`** ảnh hưởng đến **cách lên lịch giải mã để hiển thị** sau khi đã có dữ liệu phù hợp.

Ngoài ra, `fetchpriority` gợi ý **mức ưu tiên tương đối** của yêu cầu tải ảnh, còn `width`/`height` giúp trình duyệt tính tỉ lệ khung ảnh trước khi dữ liệu hoàn tất. Đây là các khía cạnh riêng: một ảnh có thể được tải sớm nhưng chưa giải mã xong, hoặc tải xong mà vẫn gây dịch chuyển bố cục nếu thiếu kích thước dự phòng.

## 2. `loading`: nên tải ảnh ngay hay trì hoãn?

Thuộc tính `loading` trên `img` có hai giá trị thông dụng:

| Giá trị | Ý nghĩa | Khi nào thường chọn |
| --- | --- | --- |
| `eager` | Tải theo cơ chế thông thường, không yêu cầu trì hoãn theo khoảng cách đến khung nhìn. | Ảnh cần xuất hiện ngay ở vùng đầu trang, logo quan trọng hoặc ảnh chính. |
| `lazy` | Cho phép trình duyệt trì hoãn việc tải ảnh cho đến khi ảnh ở gần vùng có thể nhìn thấy, tùy thuật toán của trình duyệt. | Ảnh của các mục ở sâu phía dưới, thư viện dài, danh sách dài. |

Nếu **không có** thuộc tính `loading`, hành vi mặc định tương đương `eager`. Vì vậy, không nhất thiết viết `loading="eager"` trên mọi ảnh; viết tường minh có ích khi muốn thể hiện rõ ảnh đầu trang không được tải lười.

### Tải theo cơ chế thông thường: `eager`

```html
<figure>
  <img
    src="/images/phong-101-chinh.jpg"
    alt="Toàn cảnh phòng 101 nhìn từ cửa ra vào"
    width="1200"
    height="800"
    loading="eager"
  >
  <figcaption>Ảnh tổng quan phòng 101.</figcaption>
</figure>
```

Khai báo này phù hợp nếu ảnh được hiển thị ngay khi người dùng mở trang. `eager` không bảo đảm ảnh sẽ hiển thị lập tức: mạng chậm, kích thước tệp lớn, ảnh định dạng khó giải mã hoặc trình duyệt bận vẫn có thể làm người đọc phải chờ. Nó cũng không có nghĩa ảnh sẽ luôn được tải với mức ưu tiên cao nhất.

### Tải trì hoãn: `lazy`

```html
<section aria-labelledby="anh-chi-tiet">
  <h2 id="anh-chi-tiet">Hình ảnh chi tiết</h2>

  <img
    src="/images/phong-101-goc-bep.jpg"
    alt="Khu bếp nhỏ có bồn rửa và tủ lưu trữ"
    width="900"
    height="600"
    loading="lazy"
  >

  <img
    src="/images/phong-101-ban-cong.jpg"
    alt="Ban công nhìn ra hàng cây bên ngoài"
    width="900"
    height="600"
    loading="lazy"
  >
</section>
```

Nếu những ảnh chi tiết nằm sâu dưới nội dung chính, trình duyệt có thể trì hoãn tải chúng để dành băng thông và tài nguyên cho nội dung đang cần. Khi người dùng cuộn đến gần ảnh, trình duyệt có thể bắt đầu tải trước khi ảnh đi vào khung nhìn.

**`lazy` không có nghĩa là “chỉ tải đúng lúc ảnh được nhìn thấy”.** Trình duyệt dùng ngưỡng khoảng cách và những điều kiện riêng, có thể thay đổi theo môi trường mạng, kích thước ảnh và cách triển khai. Một số ảnh ở dưới màn hình vẫn có thể được tải tương đối sớm. Cũng không nên dựa vào `lazy` như cơ chế bảo vệ dữ liệu hoặc ngăn request một cách chắc chắn.

Theo hành vi của HTML, cơ chế lazy loading tích hợp có những điều kiện liên quan đến trạng thái scripting của trình duyệt; không nên xem `loading="lazy"` như hợp đồng bảo đảm một thời điểm tải cố định trong mọi cấu hình. Điều quan trọng là nội dung cần thiết vẫn có **HTML đọc được** và không phụ thuộc vào việc ảnh tải hoàn tất.

### Đừng dùng `lazy` đại trà

Một cách viết dễ gây hại là:

```html
<!-- Không nên áp dụng máy móc cho ảnh chính đang hiện đầu trang -->
<img
  src="/images/anh-chinh-phong-101.jpg"
  alt="Toàn cảnh phòng 101"
  loading="lazy"
  width="1200"
  height="800"
>
```

Ảnh chính có thể bị trì hoãn không cần thiết. Trên màn hình có kích thước khác nhau, ảnh tưởng rằng nằm dưới vùng nhìn ban đầu ở desktop có thể xuất hiện ngay đầu trang trên điện thoại, hoặc ngược lại. Quyết định dựa trên **bố cục thực tế ở các kích thước màn hình**, không dựa vào vị trí dòng mã HTML đơn thuần.

## 3. `decoding`: gợi ý về cách giải mã ảnh

Sau khi dữ liệu ảnh sẵn sàng, trình duyệt phải giải mã nó thành dữ liệu điểm ảnh để hiển thị. Thuộc tính `decoding` đưa ra **gợi ý** về cách phối hợp công việc giải mã với lần vẽ giao diện.

| Giá trị | Ý nghĩa | Cân nhắc |
| --- | --- | --- |
| `auto` | Trình duyệt chọn cách giải mã. | Là mặc định; thường phù hợp nếu chưa có bằng chứng cần can thiệp. |
| `async` | Gợi ý giải mã không đồng bộ, để trình duyệt có thể tiếp tục vẽ nội dung khác trong khi ảnh đang được giải mã. | Thường hợp lý với nhiều ảnh nội dung, nhất là ảnh bổ sung hoặc ảnh tải động. |
| `sync` | Gợi ý đồng bộ hóa việc giải mã với lần trình bày ảnh. | Chỉ cân nhắc khi có lý do cụ thể và đã đo; có thể tạo áp lực lên thời gian phản hồi/vẽ. |

```html
<!-- Cho trình duyệt tự quyết định -->
<img src="/images/phong-101.jpg" alt="Toàn cảnh phòng 101"
     width="1200" height="800" decoding="auto">

<!-- Gợi ý giải mã không đồng bộ -->
<img src="/images/phong-101-chi-tiet.jpg" alt="Bàn làm việc cạnh cửa sổ"
     width="900" height="600" loading="lazy" decoding="async">
```

**Cả ba giá trị đều là gợi ý, không phải cam kết tuyệt đối** rằng trình duyệt sẽ giải mã theo một lịch cụ thể. Bối cảnh, loại ảnh, bộ nhớ đệm và cơ chế vẽ có thể ảnh hưởng đến hành vi thực tế.

Đặc biệt, không nên suy ra rằng `decoding="async"` *luôn* làm LCP nhanh hơn. Nó có thể giúp trình duyệt tránh chờ giải mã trước một số lần vẽ, nhưng thời điểm ảnh chính xuất hiện cũng có thể thay đổi. Với ảnh đầu trang quan trọng, `decoding="auto"` là lựa chọn an toàn để bắt đầu; chỉ thay đổi khi đo được lợi ích trong điều kiện sử dụng thực.

### `loading` và `decoding` không thay thế nhau

```html
<img
  src="/images/anh-phu.jpg"
  alt="Góc bàn làm việc"
  width="900"
  height="600"
  loading="lazy"
  decoding="async"
>
```

Trong ví dụ trên:

1. `loading="lazy"` gợi ý **chưa cần tải ảnh khi còn xa vùng nhìn thấy**.
2. `decoding="async"` gợi ý **cách xử lý giải mã khi dữ liệu đã sẵn sàng**.
3. `width` và `height` cung cấp **tỉ lệ khung ảnh**, giúp dành chỗ trong bố cục.

Một ảnh có `decoding="async"` nhưng không có `loading="lazy"` vẫn có thể bắt đầu tải theo cơ chế bình thường. Ngược lại, đặt `loading="lazy"` không tự quyết định cách ảnh được giải mã.

### Phân biệt thuộc tính `decoding` và phương thức JavaScript `decode()`

`decoding` là thuộc tính HTML, còn `HTMLImageElement.decode()` là **phương thức JavaScript trả về Promise**, có thể dùng khi ứng dụng muốn đợi ảnh giải mã xong trước khi đưa một ảnh mới vào giao diện. Đây là kỹ thuật bổ sung cho ảnh dựng động, không cần thiết đối với ảnh HTML tĩnh thông thường.

```js
async function thayAnhTrongKhung(url, moTa) {
  const khung = document.getElementById('khung-anh');
  if (!khung) return;

  const anh = new Image();
  anh.alt = moTa;
  anh.width = 900;
  anh.height = 600;
  anh.src = url;

  try {
    await anh.decode();
    khung.replaceChildren(anh);
  } catch {
    khung.textContent = 'Không thể hiển thị ảnh. Vui lòng thử lại.';
  }
}
```

Ví dụ này chỉ minh họa phương thức `decode()`; nội dung cốt lõi của trang vẫn nên có sẵn trong HTML ban đầu khi có thể. Đối với sản phẩm thật, cần kiểm soát đầu vào URL và trạng thái khi người dùng yêu cầu thay ảnh nhiều lần liên tiếp.

## 4. Ảnh đầu trang: tại sao cần cân nhắc kỹ?

**Vùng đầu trang** (*above the fold*) là phần người dùng thấy ngay trong khung nhìn ban đầu mà chưa cuộn. Vị trí này phụ thuộc vào chiều cao, chiều rộng thiết bị, mức phóng to và nội dung xuất hiện trước ảnh. Một ảnh chiếm diện tích lớn tại đây thường là **ảnh hero**.

Trình duyệt cần dựng nội dung đầu trang sớm để người dùng hiểu đang ở đâu. Một ảnh lớn xuất hiện chậm dễ khiến trang có cảm giác chưa sẵn sàng. Ảnh này cũng có thể trở thành phần tử được ghi nhận bởi chỉ số **Largest Contentful Paint (LCP)**. LCP phản ánh thời điểm phần tử nội dung lớn nhất trong vùng nhìn được vẽ, nhưng phần tử đó có thể là **ảnh hoặc khối văn bản**; không phải mọi ảnh hero đều chắc chắn là phần tử LCP trong mọi lần tải.

Ví dụ một trang chi tiết phòng:

```html
<main>
  <article>
    <h1>Phòng 101 – Căn hộ một phòng ngủ</h1>
    <p>Diện tích 28 m², có cửa sổ và khu bếp.</p>

    <figure>
      <img
        src="/images/phong-101-chinh-1200.jpg"
        alt="Toàn cảnh phòng 101, giường ngủ bên cạnh cửa sổ"
        width="1200"
        height="800"
        loading="eager"
        fetchpriority="high"
      >
      <figcaption>Không gian chính của phòng 101.</figcaption>
    </figure>

    <h2>Tiện ích</h2>
    <ul>
      <li>Wi-Fi</li>
      <li>Khu bếp nhỏ</li>
    </ul>
  </article>
</main>
```

Ở đây, giả định ảnh phòng xuất hiện trong vùng đầu trang trên những kích thước màn hình quan trọng và là ảnh lớn cần hiển thị sớm:

- `loading="eager"` thể hiện rõ ảnh **không cần trì hoãn kiểu lazy**.
- `fetchpriority="high"` gợi ý đây là yêu cầu tải ảnh đáng ưu tiên; cần kiểm tra thực tế, không áp dụng cho tất cả ảnh.
- Không cần chỉ định `decoding` nếu chưa có bằng chứng cho thấy thay mặc định có lợi.
- `width="1200" height="800"` giúp trình duyệt biết tỉ lệ ảnh là **3:2** trước khi tải xong (giả định tệp thực có tỉ lệ đó).
- `alt` mô tả thông tin chính của ảnh; `figcaption` cung cấp chú thích hiển thị, không bắt buộc lặp nguyên văn với `alt`.

Nếu ảnh chỉ để trang trí và không mang thông tin, cách viết `alt` cần khác; nội dung này sẽ được đề cập ở phần phương án lỗi và khả năng tiếp cận.

### `fetchpriority` là gợi ý ưu tiên, không phải công tắc tải ngay

`fetchpriority` trên `img` có các giá trị `high`, `low` và `auto`. Chúng là tín hiệu để trình duyệt cân nhắc **mức ưu tiên tương đối của request**, không phải lời hứa thứ tự tải chính xác. Mặc định `auto` để trình duyệt tự quyết định.

```html
<!-- Một ảnh chính được ưu tiên khi đo đạc cho thấy cần thiết -->
<img src="/images/anh-chinh.jpg" alt="Toàn cảnh phòng cho thuê"
     width="1200" height="800" loading="eager" fetchpriority="high">

<!-- Ảnh phụ ở sâu bên dưới -->
<img src="/images/anh-phu.jpg" alt="Khu vực bếp"
     width="900" height="600" loading="lazy" decoding="async">
```

Không nên gắn `fetchpriority="high"` cho mười hai ảnh trong một thư viện rồi coi tất cả là ưu tiên số một. Khi quá nhiều yêu cầu cùng được đánh dấu quan trọng, mức độ ưu tiên tương đối mất tác dụng và có thể tranh tài nguyên với CSS, phông chữ hoặc những dữ liệu khác.

**Lưu ý:** `fetchpriority="high"` không biến một ảnh `loading="lazy"` ở rất xa khung nhìn thành ảnh `eager`. Gợi ý ưu tiên chỉ tác động trong cơ chế sắp lịch tải của trình duyệt; nếu muốn ảnh đầu trang được cân nhắc tải sớm, không gắn `lazy` cho ảnh đó.

### Cần phát hiện ảnh quan trọng sớm trong HTML

Ảnh khai báo trực tiếp qua `<img src="...">` trong HTML ban đầu thường có thể được trình duyệt phát hiện sớm. Nếu ảnh đầu trang chỉ được thêm sau khi một tệp JavaScript lớn tải xong và gọi API, trình duyệt không thể yêu cầu ảnh đó trước khi có đủ thông tin.

Tương tự, ảnh hero được khai báo làm `background-image` trong stylesheet có thể bị phát hiện muộn hơn so với ảnh `img` nằm sẵn trong HTML, do phải chờ phát hiện và xử lý CSS liên quan. Khi ảnh mang nội dung thật, `img` với `alt` phù hợp cũng đem lại ngữ nghĩa tốt hơn so với việc coi toàn bộ nội dung ảnh là nền trang trí.

Nếu ứng dụng cần dùng ảnh nền hoặc ảnh quan trọng bị phát hiện muộn, có thể cân nhắc **preload** sau khi kiểm tra đường đi của tài nguyên:

```html
<!-- Minh họa khi chắc chắn /images/anh-chinh.jpg là ảnh cần cho đầu trang -->
<link rel="preload" as="image"
      href="/images/anh-chinh.jpg"
      fetchpriority="high">
```

Preload là yêu cầu cho trình duyệt biết một tài nguyên cần thiết sớm. **Không nên thêm preload cho mọi ảnh**: preload sai tài nguyên, sai kích thước responsive hoặc sai cấu hình tải có thể khiến trình duyệt tải dư và tranh băng thông. Nếu ảnh `img` đã có trong HTML đầu trang và được phát hiện kịp thời, preload có thể không đem lại lợi ích đáng kể.

## 5. Giữ bố cục ổn định với `width` và `height`

Giả sử trình duyệt đã dựng tiêu đề và đoạn văn nhưng ảnh lớn chưa tải xong. Nếu ảnh không có kích thước dự phòng, khi nó xuất hiện, những nội dung bên dưới có thể bị đẩy xuống. Đó là một dạng **dịch chuyển bố cục** (*layout shift*) làm người đọc khó theo dõi, đặc biệt khi đang chạm hoặc nhấp vào một liên kết.

```html
<!-- Tốt: khai báo kích thước nội tại tương ứng với tỉ lệ của ảnh -->
<img
  src="/images/phong-101-1200.jpg"
  alt="Góc phòng có cửa sổ và bàn làm việc"
  width="1200"
  height="800"
>
```

Với ảnh có kích thước nội tại 1200 × 800, hai thuộc tính trên cho trình duyệt biết **tỉ lệ 3:2**. CSS vẫn có thể làm ảnh co theo màn hình:

```css
.anh-phong {
  display: block;
  width: 100%;
  height: auto;
  max-width: 48rem;
}
```

Khi sử dụng lớp CSS:

```html
<img class="anh-phong"
     src="/images/phong-101-1200.jpg"
     alt="Góc phòng có cửa sổ và bàn làm việc"
     width="1200"
     height="800">
```

`width`/`height` của HTML mô tả kích thước gốc hoặc tỉ lệ dự phòng; không có nghĩa ảnh phải chiếm đúng 1200 × 800 pixel CSS trên mọi thiết bị. Nếu kích thước khai báo **không đúng tỉ lệ ảnh thực** và không có xử lý thích hợp, bố cục vẫn có thể bị thay đổi hoặc ảnh trông méo khi áp CSS.

Trong thiết kế có **khung cắt cố định**, có thể dùng `aspect-ratio` và `object-fit`, nhưng phần bị cắt là một quyết định thiết kế cần kiểm tra để nội dung quan trọng không biến mất:

```css
.anh-the-phong {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
}
```

Nếu người dùng nhìn thấy phần ảnh đã bị cắt, văn bản `alt` nên mô tả đúng nội dung có ý nghĩa mà trang muốn truyền tải; đừng dựa vào ảnh bị cắt để cung cấp thông tin không được diễn đạt bằng chữ.

## 6. Kết hợp `srcset`, `sizes` với quyết định tải ảnh

Ảnh đầu trang cần đủ rõ nhưng không nhất thiết tải cùng một tệp lớn cho mọi màn hình. `srcset` cho phép cung cấp nhiều tài nguyên, còn `sizes` mô tả kích thước dự kiến mà ảnh chiếm trong bố cục để trình duyệt chọn ứng viên phù hợp.

```html
<img
  src="/images/phong-101-1200.jpg"
  srcset="
    /images/phong-101-640.jpg 640w,
    /images/phong-101-960.jpg 960w,
    /images/phong-101-1200.jpg 1200w
  "
  sizes="(max-width: 700px) 100vw, 700px"
  alt="Toàn cảnh phòng 101 với cửa sổ và bàn làm việc"
  width="1200"
  height="800"
  loading="eager"
>
```

Ví dụ giả định cả ba ảnh có **cùng tỉ lệ 3:2** và kích thước theo tên tệp. Với `sizes` ở trên, tác giả dự kiến ảnh chiếm gần toàn bộ chiều ngang viewport khi viewport không vượt quá 700px, và tối đa khoảng 700px ở màn hình rộng hơn. Trình duyệt còn cân nhắc mật độ điểm ảnh để chọn ứng viên phù hợp; không nhất thiết luôn tải tệp có kích thước pixel bằng đúng chiều rộng hiển thị.

Trong CSS, bố cục cần tương ứng với `sizes`:

```css
.anh-chinh {
  display: block;
  width: 100%;
  max-width: 700px;
  height: auto;
}
```

Nếu thiết kế có padding hoặc cột khác làm chiều rộng thực tế khác đáng kể, cần sửa `sizes` cho khớp. Nếu `sizes` không phản ánh kích thước trình bày, trình duyệt có thể chọn tệp lớn hơn hoặc nhỏ hơn mức cần thiết.

### `picture` và ảnh khác nhau theo bối cảnh

`picture` hữu ích khi cần các định dạng thay thế hoặc những phiên bản cắt ảnh theo bố cục. **`loading` và `decoding` đặt ở phần tử `img`**, không đặt trên mỗi `source`:

```html
<picture>
  <source media="(max-width: 600px)"
          srcset="/images/phong-101-doc.jpg">
  <img
    src="/images/phong-101-ngang.jpg"
    alt="Toàn cảnh phòng 101 với giường và cửa sổ"
    width="1200"
    height="800"
    loading="eager"
  >
</picture>
```

Đây là ví dụ sử dụng phiên bản cắt khác cho màn hình hẹp. Nếu hai ảnh có **tỉ lệ khác nhau**, cần thiết kế vùng hiển thị dự phòng phù hợp và kiểm tra nguy cơ dịch chuyển bố cục ở từng kích thước màn hình. Không nên giả định tỉ lệ `width`/`height` của ảnh dự phòng luôn khớp mọi nguồn `source`.

## 7. Chiến lược theo vai trò của từng loại ảnh

Không có một cặp thuộc tính duy nhất tối ưu cho mọi ảnh. Bảng sau là điểm khởi đầu để quyết định, sau đó cần đo và kiểm tra:

| Vị trí / vai trò | `loading` | `decoding` | Ưu tiên khác |
| --- | --- | --- | --- |
| Ảnh hero lớn, đang nằm trong vùng nhìn đầu tiên | Mặc định hoặc `eager` | Thường `auto` trước khi đo | Cân nhắc `fetchpriority="high"` **cho một ảnh thật sự quan trọng**; HTML phát hiện sớm. |
| Ảnh minh họa ngay cạnh tiêu đề đầu trang | Mặc định hoặc `eager` | `auto` | Đúng kích thước, tỉ lệ và nội dung `alt`. |
| Ảnh trong danh sách dài, nằm sâu phía dưới | `lazy` | `async` hoặc `auto` | `width`/`height` để giữ chỗ; chọn nguồn có kích thước phù hợp. |
| Ảnh phụ trong thư viện nằm dưới phần thông tin chính | `lazy` | `async` hoặc `auto` | Có `alt` hoặc chú thích tùy vai trò. |
| Hình trang trí không mang thông tin | Tùy vị trí | `auto` thường đủ | `alt=""` nếu dùng `img` chỉ để trang trí; cân nhắc CSS cho trang trí thuần túy. |
| Hình ảnh trong thẻ đầu tiên của carousel đang nhìn thấy | Thường không `lazy` nếu hiện ngay | `auto` | Không mặc định lazy toàn bộ slide; các slide chưa xuất hiện có thể trì hoãn phù hợp. |

Những đề xuất này không thay cho quan sát thực tế: nếu ảnh “ở sâu phía dưới” lại xuất hiện ngay trong viewport do màn hình lớn hoặc bố cục thay đổi, có thể cần điều chỉnh.

### Ảnh nội dung và ảnh trang trí

Nếu ảnh truyền tải thông tin mà người đọc cần, `alt` nên mô tả **nội dung và mục đích** của ảnh trong ngữ cảnh:

```html
<img
  src="/images/phong-101.jpg"
  alt="Phòng 101 có giường đôi, bàn làm việc và cửa sổ lớn"
  width="1200"
  height="800"
>
```

Nếu ảnh chỉ là họa tiết trang trí cạnh một tiêu đề đã đầy đủ nội dung, dùng `alt=""` để công nghệ hỗ trợ có thể bỏ qua:

```html
<h2>
  <img src="/images/hoa-tiet.png" alt=""
       width="28" height="28">
  Tiện ích của phòng
</h2>
```

Đừng dùng `alt="ảnh"` hoặc tên tệp như `alt="image_101.jpg"` để thay cho mô tả có ích. Khi ảnh không tải, văn bản thay thế còn giúp người dùng hiểu phần nội dung bị thiếu. Nếu một ảnh là liên kết, văn bản thay thế cần phản ánh **mục đích của liên kết** theo ngữ cảnh.

## 8. Ví dụ hoàn chỉnh: ảnh chính tải sớm, ảnh phụ tải trì hoãn

Tài liệu sau minh họa trang chi tiết phòng với ảnh chính hiển thị đầu trang và hai ảnh chi tiết phía dưới. Đây là dữ liệu mô phỏng; đường dẫn ảnh chỉ hoạt động nếu ứng dụng cung cấp đúng các tệp tương ứng.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng 101 – Hình ảnh và tiện ích | Ví dụ</title>
    <style>
      .anh-chinh,
      .anh-chi-tiet {
        display: block;
        max-width: 100%;
        height: auto;
      }

      .anh-chinh {
        width: 700px;
      }

      .anh-chi-tiet {
        width: 450px;
      }

      figure {
        margin-inline: 0;
        margin-block: 1rem;
      }
    </style>
  </head>
  <body>
    <header>
      <h1>Phòng 101</h1>
      <p>Diện tích 28 m², có cửa sổ, bàn làm việc và khu bếp.</p>
    </header>

    <main>
      <article>
        <h2>Hình ảnh tổng quan</h2>
        <figure>
          <img
            class="anh-chinh"
            src="/images/phong-101-1200.jpg"
            srcset="/images/phong-101-640.jpg 640w,
                    /images/phong-101-960.jpg 960w,
                    /images/phong-101-1200.jpg 1200w"
            sizes="(max-width: 700px) 100vw, 700px"
            alt="Toàn cảnh phòng 101 với giường, bàn làm việc và cửa sổ"
            width="1200"
            height="800"
            loading="eager"
            fetchpriority="high"
          >
          <figcaption>Không gian chính của phòng 101.</figcaption>
        </figure>

        <h2>Thông tin cần biết</h2>
        <p>Giá thuê và các khoản phí cần được xác nhận trước khi đặt cọc.</p>
        <ul>
          <li>Wi-Fi</li>
          <li>Chỗ để xe</li>
          <li>Có khu bếp nhỏ</li>
        </ul>

        <section aria-labelledby="hinh-anh-chi-tiet">
          <h2 id="hinh-anh-chi-tiet">Hình ảnh chi tiết</h2>

          <figure>
            <img
              class="anh-chi-tiet"
              src="/images/phong-101-bep.jpg"
              alt="Bồn rửa và mặt bàn bếp trong phòng 101"
              width="900"
              height="600"
              loading="lazy"
              decoding="async"
            >
            <figcaption>Khu vực bếp.</figcaption>
          </figure>

          <figure>
            <img
              class="anh-chi-tiet"
              src="/images/phong-101-cua-so.jpg"
              alt="Cửa sổ phòng 101 nhìn ra hàng cây"
              width="900"
              height="600"
              loading="lazy"
              decoding="async"
            >
            <figcaption>Cửa sổ và ánh sáng tự nhiên.</figcaption>
          </figure>
        </section>

        <p><a href="/lien-he?phong=101">Liên hệ để xem phòng 101</a></p>
      </article>
    </main>

    <footer>
      <p>Thông tin và hình ảnh chỉ dùng để minh họa bài học HTML.</p>
    </footer>
  </body>
</html>
```

### Phân tích ví dụ

1. Ảnh chính là một ảnh nội dung được đặt **trực tiếp trong HTML**, nên trình duyệt có thể phát hiện request mà không chờ JavaScript.
2. Ảnh chính dùng `loading="eager"` và `fetchpriority="high"` với **giả định đã xác định nó là ảnh quan trọng ở vùng đầu trang**. Trong sản phẩm thật, cần đo để quyết định có nên duy trì ưu tiên cao.
3. `srcset`/`sizes` cho phép chọn tệp hợp lý theo màn hình; các nguồn minh họa phải tồn tại và có đúng kích thước/tỉ lệ như công bố.
4. Mỗi ảnh có `width`/`height` để giúp trình duyệt đặt trước tỉ lệ hiển thị, kể cả khi ảnh chưa tải xong.
5. Hai ảnh chi tiết `loading="lazy" decoding="async"` thích hợp **nếu chúng nằm dưới vùng nhìn ban đầu** trong thiết kế thực tế.
6. `alt` mô tả nội dung ảnh; `figcaption` cung cấp lời chú thích nhìn thấy. Giá, tiện ích và đường dẫn liên hệ đã có ở HTML, nên thông tin cốt lõi vẫn còn khi ảnh không tải.
7. `a href` là liên kết thật; nếu JavaScript bị tắt, trang vẫn có thể dùng theo hành vi trình duyệt khi các đường dẫn đích được ứng dụng cung cấp.

## 9. Khi ảnh tải lỗi hoặc mạng chậm: xử lý thế nào?

Một ảnh không tải được có thể do URL sai, máy chủ lỗi, mạng chậm, định dạng không hỗ trợ hoặc tài nguyên bị chặn. Cách thiết kế có khả năng chịu lỗi là **giữ nội dung quan trọng ngoài tấm ảnh** và trình bày rõ những gì người dùng vẫn có thể làm.

### Văn bản thay thế và nội dung kế bên

```html
<article>
  <h2>Phòng 101</h2>
  <p>Diện tích 28 m², có cửa sổ và khu bếp.</p>

  <img
    src="/images/phong-101.jpg"
    alt="Toàn cảnh phòng với giường và bàn làm việc cạnh cửa sổ"
    width="1200"
    height="800"
  >

  <p><a href="/phong/101">Xem thông tin chi tiết phòng 101</a></p>
</article>
```

Nếu ảnh lỗi, `alt` có thể được trình duyệt hoặc công nghệ hỗ trợ dùng thay thế. Nhưng `alt` **không bảo đảm mọi trình duyệt sẽ hiển thị cùng một giao diện lỗi**, và cũng không thể thay thế toàn bộ thông tin quan trọng mà chỉ có trong ảnh. Vì vậy, diện tích, giá, trạng thái và liên kết nên nằm ở dạng văn bản HTML khi đó là dữ liệu thiết yếu.

Nếu ảnh chứa biểu đồ hoặc sơ đồ có nhiều thông tin, cần một mô tả văn bản đầy đủ hoặc bảng dữ liệu tương đương; `alt` ngắn có thể không đủ. Đừng ẩn giá, số điện thoại liên hệ hoặc điều kiện thuê chỉ bên trong một ảnh.

### Phần giữ chỗ và trạng thái tải

`width`/`height` giúp dự phòng chỗ trống trong bố cục. Một nền màu hoặc khung giữ chỗ có thể làm trạng thái tải dễ nhìn hơn, nhưng cần tránh dùng khung giả như thể ảnh đã sẵn sàng. Đối với ảnh hiển thị bằng JavaScript, nên có cách báo lỗi:

```html
<figure>
  <img
    id="anh-chi-tiet"
    src="/images/phong-101-bep.jpg"
    alt="Khu bếp nhỏ với bồn rửa"
    width="900"
    height="600"
    loading="lazy"
  >
  <figcaption>Khu bếp của phòng 101.</figcaption>
  <p id="thong-bao-anh" role="status"></p>
</figure>

<script>
  const anh = document.getElementById('anh-chi-tiet');
  const thongBao = document.getElementById('thong-bao-anh');

  if (anh && thongBao) {
    anh.addEventListener('error', () => {
      thongBao.textContent =
        'Không thể tải ảnh khu bếp. Vui lòng xem mô tả và thử lại sau.';
    });
  }
</script>
```

Đây là ví dụ cải tiến bằng JavaScript. Nếu script bị tắt, nội dung `alt`, `figcaption` và các văn bản khác trong trang vẫn tồn tại. Với sản phẩm thật, cần tính đến lỗi xảy ra **trước khi listener được gắn**, cũng như quyết định có nên cung cấp nút thử tải lại hay liên kết tới nguồn ảnh thay thế. Không nên mặc định rằng chỉ gắn `error` listener đã bao quát mọi tình huống.

### Không tải trước mọi ảnh vì sợ mạng chậm

Khi mạng chậm, tải cùng lúc hàng chục ảnh ở sâu dưới trang thường tranh băng thông với nội dung đầu trang. `loading="lazy"` có thể giảm request chưa cần thiết, nhưng nên áp dụng có chọn lọc. Việc tăng ưu tiên cho tất cả ảnh cũng không giúp người dùng nhận được nội dung chính nhanh hơn. Cần cân bằng giữa **phát hiện sớm ảnh quan trọng**, **trì hoãn ảnh chưa cần**, **kích thước tệp hợp lý** và **nội dung dự phòng**.

## 10. Cách kiểm tra bằng DevTools

Không nên suy luận hiệu quả chỉ từ việc nhìn thấy thuộc tính trong mã nguồn. Hãy kiểm tra cả thời điểm ảnh được request, thời điểm xuất hiện và ảnh hưởng đến bố cục.

1. **Chuẩn bị trang thử:** có ít nhất một ảnh đầu trang và vài ảnh ở sâu dưới; đặt `width`/`height` đúng tỉ lệ, `alt` phù hợp.
2. **Mở DevTools → Network:** bật tính năng làm chậm mạng (throttling) và xem các yêu cầu ảnh bắt đầu khi nào. Tắt cache trong phiên thử nếu muốn quan sát lần tải không có bộ nhớ đệm.
3. **Tải lại ở đầu trang:** ảnh đầu trang có được request sớm không? Các ảnh `loading="lazy"` ở xa có thể được trì hoãn như mong đợi không? Kết quả tùy ngưỡng của trình duyệt.
4. **Cuộn gần các ảnh phía dưới:** quan sát thời điểm bắt đầu request và lúc ảnh hiện ra; thử trên màn hình nhỏ lẫn màn hình lớn.
5. **Dùng Performance hoặc công cụ đo Core Web Vitals:** tìm phần tử LCP thực tế. Nếu phần tử LCP là văn bản, đừng tự nhận mọi thay đổi ảnh đều cải thiện LCP.
6. **Quan sát dịch chuyển bố cục:** so sánh ảnh có kích thước dự phòng đúng với ảnh không có. Kiểm tra vùng bên dưới có bị đẩy khi ảnh xuất hiện không.
7. **Giả lập ảnh lỗi:** sửa tạm URL ảnh trong DevTools hoặc chặn request; xác nhận `alt`, chú thích và nội dung văn bản đủ giúp người đọc hiểu trang.
8. **Thử tắt JavaScript hoặc CSS:** trang còn tiêu đề, mô tả, liên kết và thứ tự đọc đúng không? Trải nghiệm có phụ thuộc hoàn toàn vào script để tạo nội dung hay không?

### Những tín hiệu nên ghi nhận

| Tín hiệu | Câu hỏi cần trả lời |
| --- | --- |
| Bắt đầu request của ảnh chính | Ảnh hero có được trình duyệt phát hiện và yêu cầu sớm không? |
| Kích thước tệp / ứng viên `srcset` được chọn | Thiết bị có đang tải ảnh quá lớn so với kích thước hiển thị không? |
| Phần tử LCP | Ảnh đang tối ưu có thật sự là phần tử LCP không? |
| Dịch chuyển bố cục | Có nội dung nào bị đẩy khi ảnh được tải hoặc thay thế không? |
| Trạng thái ảnh khi cuộn | Ảnh lazy có bắt đầu tải đủ sớm để người dùng không phải nhìn khung trống quá lâu không? |
| Khả năng đọc khi lỗi mạng | Người dùng có hiểu nội dung chính và vẫn tới được trang/biểu mẫu tiếp theo không? |

Chỉ số và hiệu quả có thể thay đổi theo cache, mạng, thiết bị, kích thước viewport và cách trang dựng. Nên kiểm tra nhiều bối cảnh thay vì dựa vào một lần tải duy nhất. Những phần thực hành này dùng DevTools để quan sát, **không thay thế vòng kiểm định hiệu năng chuyên sâu**.

## 11. Lỗi thường gặp

| Lỗi | Vì sao có vấn đề? | Cách cải thiện |
| --- | --- | --- |
| Gắn `loading="lazy"` cho toàn bộ ảnh, kể cả hero. | Có thể trì hoãn ảnh lớn được nhìn thấy ngay, làm người dùng chờ và ảnh hưởng LCP. | Để ảnh đầu trang theo `eager`/mặc định; lazy cho ảnh thật sự ở xa. |
| Dùng `decoding="async"` như thể đó là lazy loading. | Thuộc tính không quyết định thời điểm request. | Hiểu `decoding` là gợi ý giải mã; dùng `loading` cho quyết định trì hoãn tải. |
| Gắn `fetchpriority="high"` cho mọi ảnh. | Các ảnh cùng tranh ưu tiên; có thể ảnh hưởng tài nguyên quan trọng khác. | Chỉ cân nhắc cho ảnh chính có bằng chứng cần ưu tiên. |
| Dùng `loading="lazy" fetchpriority="high"` với kỳ vọng ảnh tải ngay. | Priority không bảo đảm vô hiệu hóa cơ chế tải lười. | Ảnh cần sớm thì không dùng `lazy`. |
| Thiếu `width`/`height` và không dự phòng tỉ lệ ảnh. | Dễ dịch chuyển bố cục khi ảnh xuất hiện. | Khai báo tỉ lệ đúng và CSS responsive. |
| Khai báo `width="1200" height="800"` cho ảnh thực tế 1200 × 600. | Tỉ lệ dự phòng sai; có thể tạo thay đổi bố cục hoặc biến dạng. | Đảm bảo tỉ lệ khớp tài nguyên hoặc bố cục cắt ảnh đã chủ ý. |
| Dùng tệp ảnh 4K cho cả thẻ nhỏ trên điện thoại. | Tốn byte tải và công giải mã hơn mức cần thiết. | Cung cấp kích thước phù hợp qua `srcset`/`sizes` hoặc nguồn tối ưu. |
| Dùng ảnh CSS background cho nội dung quan trọng, không có văn bản. | Thiếu văn bản thay thế; khi ảnh/CSS lỗi, thông tin mất. | Dùng `img` cho nội dung và viết văn bản HTML hỗ trợ. |
| Chèn ảnh đầu trang bằng script muộn, không có fallback. | Ảnh phát hiện muộn và biến mất khi script lỗi. | Đưa ảnh và nội dung cốt lõi vào HTML ban đầu khi có thể. |
| Viết `alt="image.jpg"` hoặc để thiếu `alt` trên ảnh thông tin. | Người dùng không nhận được mô tả có ích khi không thấy ảnh. | Viết `alt` theo chức năng và nội dung ảnh; `alt=""` cho ảnh trang trí. |
| Thêm preload cho cả thư viện nhưng không kiểm tra nguồn responsive. | Có thể tạo request thừa, tải sai tài nguyên và tranh băng thông. | Chỉ preload có mục đích, kiểm tra Network và hiệu quả thực. |

## 12. Thực hành: tối ưu ảnh chính và ảnh thư viện

Một trang minh họa phòng cho thuê có ba ảnh:

- **Ảnh A:** ảnh chính của phòng xuất hiện ngay dưới tiêu đề ở đầu trang; tệp thực có kích thước **1200 × 800**, là nội dung quan trọng cho người xem.
- **Ảnh B:** khu bếp nằm sâu phía dưới, tệp thực **900 × 600**.
- **Ảnh C:** ban công cũng nằm sâu phía dưới, tệp thực **900 × 600**.

Mã ban đầu:

```html
<main>
  <h1>Phòng 204</h1>
  <img src="/images/phong-204-chinh.jpg" loading="lazy">

  <h2>Thông tin phòng</h2>
  <p>Phòng có giường, bàn làm việc và khu bếp.</p>

  <h2>Ảnh chi tiết</h2>
  <img src="/images/phong-204-bep.jpg" fetchpriority="high">
  <img src="/images/phong-204-ban-cong.jpg" fetchpriority="high">
</main>
```

**Yêu cầu:**

1. Xác định vì sao `loading="lazy"` trên ảnh A có thể không phù hợp.
2. Thêm `width`/`height` đúng tỉ lệ và `alt` có ích cho cả ba ảnh.
3. Chọn `loading`/`decoding` phù hợp cho ảnh đầu trang và hai ảnh chi tiết ở xa.
4. Nếu có bằng chứng ảnh A là thành phần LCP cần ưu tiên, áp dụng `fetchpriority` cho **đúng ảnh**; giải thích vì sao hai ảnh chi tiết không nên tự động nhận ưu tiên cao.
5. Giải thích HTML và người dùng còn nhận được thông tin nào nếu ảnh A bị lỗi tải.
6. Mô tả cách dùng DevTools để kiểm tra thay đổi thay vì chỉ tin rằng thuộc tính sẽ luôn hoạt động như dự đoán.

### Đáp án gợi ý để tự đối chiếu

```html
<main>
  <article>
    <h1>Phòng 204</h1>
    <p>Phòng có giường, bàn làm việc và khu bếp.</p>

    <figure>
      <img
        src="/images/phong-204-chinh.jpg"
        alt="Toàn cảnh phòng 204 với giường và bàn làm việc"
        width="1200"
        height="800"
        loading="eager"
        fetchpriority="high"
      >
      <figcaption>Không gian chính của phòng 204.</figcaption>
    </figure>

    <section aria-labelledby="tieu-de-anh-chi-tiet">
      <h2 id="tieu-de-anh-chi-tiet">Ảnh chi tiết</h2>
      <figure>
        <img
          src="/images/phong-204-bep.jpg"
          alt="Khu bếp có bồn rửa và mặt bàn"
          width="900"
          height="600"
          loading="lazy"
          decoding="async"
        >
        <figcaption>Khu bếp.</figcaption>
      </figure>
      <figure>
        <img
          src="/images/phong-204-ban-cong.jpg"
          alt="Ban công với lan can và cây xanh"
          width="900"
          height="600"
          loading="lazy"
          decoding="async"
        >
        <figcaption>Ban công.</figcaption>
      </figure>
    </section>
  </article>
</main>
```

**Giải thích:** Ảnh A xuất hiện đầu trang nên không nên trì hoãn kiểu lazy. `fetchpriority="high"` trong lời giải dựa trên **giả định đã quan sát ảnh A thật sự quan trọng đối với tốc độ hiển thị**; nếu chưa đo, có thể bỏ thuộc tính và để trình duyệt tự sắp lịch. Hai ảnh B/C ở xa có thể dùng `lazy` và `decoding="async"`, nhưng cần xác nhận vị trí của chúng trên từng viewport. `width`/`height` phản ánh tỉ lệ thực; `alt` và `figcaption` cung cấp ngữ cảnh khi ảnh không hiển thị.

Nếu ảnh A bị lỗi, người dùng vẫn đọc được tiêu đề “Phòng 204”, đoạn mô tả và chú thích ảnh; văn bản `alt` còn mô tả hình ảnh dự kiến. Không nên coi điều này là đủ cho mọi website: nếu thông tin quan trọng chỉ xuất hiện bên trong ảnh, phải cung cấp bản văn bản hoặc mô tả thay thế phù hợp.

**Tự kiểm tra:** mở trang trên trình duyệt ở cả màn hình rộng và màn hình hẹp; bật Network throttling, tải lại từ trạng thái không dùng cache, xem request của ảnh A/B/C. Cuộn xuống để quan sát thời điểm B/C bắt đầu tải. Dùng công cụ Performance đo phần tử LCP và dịch chuyển bố cục; chặn URL của A và xác nhận các nội dung văn bản vẫn hiểu được. Tắt JavaScript để kiểm tra trang không phụ thuộc script chỉ để hiển thị ảnh và nội dung cơ bản.

## Ghi nhớ

- `loading` gợi ý **khi nào tải ảnh**; `decoding` gợi ý **cách lên lịch giải mã**. Đây là hai quyết định khác nhau.
- Ảnh đầu trang quan trọng thường **không nên dùng `loading="lazy"`**. `fetchpriority="high"` chỉ nên thêm có chọn lọc và có lý do rõ ràng.
- Ảnh ở sâu bên dưới có thể dùng `loading="lazy"`, kết hợp `decoding="async"` nếu thích hợp; trình duyệt quyết định thời điểm thực tế.
- `width`/`height` đúng tỉ lệ, `srcset`/`sizes` phù hợp và tài nguyên ảnh vừa đủ giúp hạn chế dịch chuyển bố cục và lượng dữ liệu tải không cần thiết.
- `alt`, chú thích, tiêu đề và thông tin HTML có ngữ nghĩa giúp trang tiếp tục hữu ích khi ảnh, CSS, JavaScript hoặc mạng gặp lỗi. Đo đạc thực tế để kiểm chứng hiệu quả thay vì xem các thuộc tính như cam kết tuyệt đối.
