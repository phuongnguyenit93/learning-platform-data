# width, height và việc dành chỗ trước khi ảnh tải xong

Một trang có nhiều hình ảnh thường được đọc ngay khi dữ liệu HTML bắt đầu đến trình duyệt. Nếu trình duyệt chưa biết một ảnh cần chiếm bao nhiêu không gian, đoạn văn hoặc nút ở dưới ảnh có thể **dịch chuyển đột ngột** sau khi tệp ảnh tải xong. Người dùng đang đọc có thể mất vị trí, hoặc vô tình bấm nhầm vào một điều khiển vừa bị đẩy sang chỗ khác.

Hai thuộc tính `width` và `height` của `<img>` giúp trình duyệt **biết trước tỷ lệ khung hình** và dự trù không gian phù hợp, ngay cả khi dữ liệu ảnh chưa tải về. Chúng là một phần quan trọng của HTML bền vững: nội dung có thể xuất hiện dần trong điều kiện mạng chậm mà bố cục vẫn ổn định hơn.

Bài học thuộc chương **Hình ảnh** của module **WEB_HTML**. Module tập trung vào xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện; đồng thời giúp hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên khi mạng chậm hoặc có lỗi. Trọng tâm của bài là **dành chỗ trước khi ảnh tải xong**, kết hợp HTML, CSS và cách trình duyệt tính bố cục.

Sau bài học, bạn có thể:

- Giải thích tác dụng của `width` và `height` trên `<img>` cùng quan hệ giữa kích thước và tỷ lệ ảnh.
- Viết ảnh responsive với kích thước được khai báo trong HTML và CSS `max-width: 100%; height: auto`.
- Phân biệt kích thước nội tại, kích thước hiển thị, tỷ lệ khung hình và vùng dành sẵn.
- Nhận diện nguyên nhân gây **layout shift** khi ảnh tải muộn và liên hệ với chỉ số **Cumulative Layout Shift (CLS)**.
- Đặt chỗ cho ảnh có kích thước thay đổi hoặc chưa biết trước, không làm biến dạng ảnh và vẫn có phương án khi tệp lỗi.
- Kiểm tra trong Developer Tools ở mạng chậm, màn hình hẹp và khi vô hiệu hóa việc tải ảnh.

## 1. Vì sao bố cục có thể bị xô lệch khi ảnh tải chậm?

Hãy tưởng tượng trang bài học hiển thị tiêu đề, một hình minh họa, rồi đến nút "Làm bài tập". Trong HTML có:

```html
<h1>Tìm hiểu cấu trúc DOM</h1>

<img src="/images/cay-dom.png"
     alt="Sơ đồ phần tử html, head, body và main">

<p>Quan sát sơ đồ để nhận biết quan hệ cha – con.</p>
<a href="/bai-tap/dom">Làm bài tập DOM</a>
```

Nếu không có CSS đặt kích thước hoặc tỷ lệ, ban đầu trình duyệt **có thể chưa biết chiều cao của ảnh**. Khi hình tải xong, nó biết kích thước tự nhiên và chèn ảnh vào bố cục. Đoạn văn và liên kết bên dưới có thể bị đẩy xuống.

Sơ đồ minh họa tình huống:

```text
Trước khi biết kích thước ảnh       Sau khi ảnh tải xong
┌──────────────────────┐            ┌──────────────────────┐
│ Tiêu đề              │            │ Tiêu đề              │
├──────────────────────┤            ├──────────────────────┤
│ (vùng ảnh chưa rõ)   │            │                      │
├──────────────────────┤            │    HÌNH MINH HỌA     │
│ Đoạn văn             │            │                      │
│ [Làm bài tập DOM]    │            ├──────────────────────┤
└──────────────────────┘            │ Đoạn văn             │
                                    │ [Làm bài tập DOM]    │
                                    └──────────────────────┘
```

Cách biểu diễn chỉ minh họa nguyên lý; trình duyệt có thể có cơ chế hiển thị ảnh lỗi hoặc ảnh chưa tải khác nhau. Vấn đề chung là **vùng hiển thị cần thêm chỗ sau thời điểm nội dung dưới nó đã được đặt vị trí**.

Layout shift là sự thay đổi vị trí ngoài dự kiến của phần tử đang hiển thị. CLS là chỉ số đánh giá **mức độ xê dịch bố cục không mong muốn** trong quá trình trải nghiệm trang. Không phải mọi thay đổi kích thước đều làm tăng CLS: chỉ số có quy tắc riêng về vùng nhìn thấy và những thay đổi sau tương tác, nhưng ảnh thiếu kích thước là một nguyên nhân rất phổ biến có thể phòng tránh.

Mục tiêu thực hành: để trình duyệt biết **khoảng không gian hợp lý của ảnh trước khi nhận dữ liệu ảnh**, giúp văn bản và điều khiển phía dưới ổn định hơn.

## 2. width và height của img có nghĩa gì?

`<img>` hỗ trợ hai thuộc tính số:

```html
<img src="/images/cay-dom.png"
     alt="Cây DOM với html là gốc, bên dưới có head và body"
     width="1200"
     height="675">
```

- `width="1200"`: khai báo chiều rộng nội tại mong đợi của ảnh bằng **pixel CSS**, thường tương ứng với chiều rộng ảnh gốc tính bằng pixel.
- `height="675"`: khai báo chiều cao nội tại mong đợi bằng **pixel CSS**.
- Hai giá trị cùng nhau cho trình duyệt một **tỷ lệ khung hình mong đợi**: `1200 / 675 = 16 / 9`.
- Đây là **thuộc tính HTML**, không phải CSS `width`/`height`; không viết đơn vị `px` vào giá trị thuộc tính HTML. Viết `width="1200"`, không phải `width="1200px"`.

Trong nhiều trình duyệt hiện đại, hai thuộc tính này được dùng như các gợi ý trình bày về **tỷ lệ khung hình** trước khi tệp ảnh tải xong, có thể hiểu gần giống `aspect-ratio: auto 1200 / 675`. Khi dữ liệu ảnh được đọc, tỷ lệ nội tại thực tế có thể được dùng để điều chỉnh. Vì vậy, **cần khai báo đúng tỷ lệ của tài nguyên thật** để tránh dịch chuyển khi tệp đã tải.

### 2.1. Kích thước nội tại khác kích thước hiển thị

Một ảnh gốc 1200 × 675 pixel không nhất thiết phải chiếm ngang 1200 pixel trên điện thoại. Có thể hiển thị nó trong vùng rộng 360 pixel nhưng vẫn giữ tỷ lệ 16:9:

```text
Rộng thực tế của vùng hiển thị = 360 CSS px
Tỷ lệ ảnh = 1200 / 675 = 16 / 9

Chiều cao dành chỗ = 360 × 675 / 1200
                   = 202,5 CSS px
```

Với vùng rộng 640 CSS pixel, chiều cao tương ứng là 360 CSS pixel. Trình duyệt có thể tính tỷ lệ để dành chỗ **sau khi biết độ rộng trình bày**, dù chưa tải nội dung ảnh.

Lưu ý phân biệt các đơn vị:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Kích thước tệp ảnh theo pixel | 1200 × 675 pixel | Số pixel của ảnh nguồn. |
| Thuộc tính HTML `width`, `height` | `width="1200" height="675"` | Gợi ý kích thước nội tại và tỷ lệ cho trình duyệt. |
| Kích thước hiển thị trong bố cục | 360 × 202,5 CSS px | Diện tích ảnh thực chiếm tại một viewport cụ thể. |
| Tỷ lệ khung hình | 16:9 | Quan hệ giữa chiều rộng và chiều cao, độc lập với kích thước tuyệt đối. |
| Độ phân giải màn hình | Device pixel ratio 2, chẳng hạn | Có thể ảnh hưởng lựa chọn ảnh sắc nét, nhưng không thay tỷ lệ dành chỗ. |

Không nên nhầm kích thước tệp (KB/MB) với kích thước pixel. Ảnh 1200 × 675 có thể nặng hoặc nhẹ tùy định dạng, chất lượng nén và nội dung.

## 3. Mẫu HTML + CSS được khuyến nghị cho ảnh responsive

Mẫu thường dùng:

```html
<figure class="hinh-minh-hoa">
  <img
    src="/images/so-do-dom.png"
    alt="Sơ đồ DOM: html chứa head và body; body chứa main"
    width="1200"
    height="675"
  >
  <figcaption>Hình 1. Cấu trúc DOM đơn giản.</figcaption>
</figure>
```

```css
.hinh-minh-hoa {
  margin: 1.25rem 0;
}

.hinh-minh-hoa img {
  display: block;
  max-width: 100%;
  height: auto;
}

.hinh-minh-hoa figcaption {
  margin-top: 0.5rem;
  line-height: 1.5;
}
```

Ý nghĩa:

1. `width` và `height` trong HTML cung cấp tỷ lệ ảnh để trình duyệt dự trù chỗ.
2. `max-width: 100%` giúp ảnh không vượt quá chiều ngang của phần tử chứa trên màn hình hẹp.
3. `height: auto` để chiều cao được tính theo tỷ lệ của ảnh thay vì cố định một chiều cao không phù hợp.
4. `display: block` bỏ khoảng trống dòng cơ sở thường thấy ở hình ảnh inline; không phải yếu tố bắt buộc để giữ tỷ lệ.
5. `<figure>` nhóm hình với chú thích, `<figcaption>` cung cấp nội dung chữ có thể đọc ngay cả khi ảnh gặp lỗi.
6. `alt` mô tả nội dung quan trọng của ảnh khi người dùng không nhìn thấy ảnh; chú thích không mặc nhiên thay thế `alt`.

Nếu bỏ CSS, trình duyệt vẫn có các giá trị HTML 1200 × 675 để diễn giải và có thể hiển thị ảnh ở kích thước khai báo. Điều này có thể vượt màn hình hẹp khi CSS không tải; vì thế cần kiểm tra cả tình huống CSS lỗi và cân nhắc kích thước ảnh phù hợp với sản phẩm. Về ngữ nghĩa, đoạn văn và chú thích vẫn được đọc.

### 3.1. Khi đặt width: 100% thay max-width: 100%

Nếu muốn ảnh luôn trải hết chiều ngang của vùng chứa, có thể dùng:

```css
.anh-tran-khung {
  display: block;
  width: 100%;
  height: auto;
}
```

`width: 100%` luôn cố gắng lấy chiều ngang phần tử chứa; nó có thể **phóng to** ảnh nhỏ, khiến ảnh mờ. Trong khi đó `max-width: 100%` cho phép ảnh giữ kích thước tự nhiên khi khung rộng hơn ảnh, rồi co nhỏ khi cần. Cả hai có thể giữ tỷ lệ nếu dùng `height: auto` và thông số ảnh phù hợp.

### 3.2. Điều cần tránh: đặt hai kích thước CSS không cùng tỷ lệ

```html
<img class="anh-sai-ti-le"
     src="/images/banner.png"
     alt="Minh họa khóa học"
     width="1200" height="675">
```

```css
.anh-sai-ti-le {
  width: 400px;
  height: 400px;
}
```

Ảnh 16:9 bị buộc vào hộp vuông 1:1, có thể bị **kéo méo** nếu không có quy tắc cắt/fit phù hợp. Hai thuộc tính HTML chính xác không tự vô hiệu hóa những quy tắc CSS như vậy.

Nếu **mục tiêu thực sự là một khung vuông**, dùng cơ chế crop có chủ ý (xem mục 5) thay vì bóp méo hình.

## 4. Chọn đúng giá trị để không tạo layout shift mới

Một lỗi thường gặp là điền `width`/`height` bằng các con số bất kỳ chỉ để “có đủ thuộc tính”.

Ví dụ tệp thật có kích thước **1200 × 800** (tỷ lệ 3:2), nhưng HTML lại ghi:

```html
<!-- SAI tỷ lệ nếu tệp thật là 1200 × 800. -->
<img src="/images/noi-dung.png"
     alt="Minh họa nội dung"
     width="1200"
     height="675">
```

Tỷ lệ gợi ý ban đầu 16:9 khác tỷ lệ ảnh thực 3:2. Khi tải xong, trình duyệt có thể cập nhật tỷ lệ nội tại, khiến chiều cao và phần tử phía dưới **dịch chuyển**.

Sửa:

```html
<img src="/images/noi-dung.png"
     alt="Minh họa nội dung"
     width="1200"
     height="800">
```

Nếu ảnh gốc được xuất lại với tỷ lệ mới, cập nhật HTML hoặc quá trình sinh trang để phản ánh tỷ lệ mới.

**Quy tắc:** Giá trị không nhất thiết phải bằng đúng số pixel nguồn trong mọi thiết kế, nhưng **tỷ lệ của hai giá trị phải tương ứng với tỷ lệ hiển thị dự kiến**. Cách ít nhầm nhất là dùng đúng chiều rộng và chiều cao của tệp nguồn và điều chỉnh kích thước trình bày bằng CSS.

### 4.1. Không chỉ có ảnh mới gây layout shift

Đặt chỗ cho ảnh giúp tránh một nguồn xê dịch thường gặp, nhưng không bảo đảm CLS bằng 0. Những yếu tố khác vẫn có thể làm bố cục dịch chuyển:

- Phông chữ web xuất hiện muộn làm độ rộng chữ và xuống dòng thay đổi.
- Quảng cáo, khối nhúng hoặc nội dung từ API được thêm vào nhưng không có chỗ dự phòng.
- Script chèn banner hoặc thông báo ở phía trên vùng đang đọc.
- Thành phần thay đổi kích thước mà không có chuyển động theo chủ ý.
- Tài nguyên hoặc ảnh có tỷ lệ thực khác tỷ lệ khai báo.

Do đó, cần đo trên trang thật thay vì suy ra “đã có width/height thì không thể còn CLS”.

## 5. Khi cần khung cố định: aspect-ratio và object-fit

Một số giao diện cần các ảnh có kích thước nguồn khác nhau nhưng vẫn xếp trong những **khung đồng đều**: ảnh bìa khóa học, ảnh đại diện, thẻ sản phẩm. Lúc này, cần phân biệt hai quyết định:

- **Khung có tỷ lệ bao nhiêu?** CSS `aspect-ratio` có thể giữ tỷ lệ của hộp trình bày.
- **Ảnh vừa khung theo cách nào?** CSS `object-fit` chọn co lọt, cắt phủ, kéo giãn, v.v.

Ví dụ ảnh nguồn có tỷ lệ 4:3 nhưng giao diện cần một **khung bìa 16:9**. Để kích thước của ảnh nguồn không làm thay đổi chiều cao khung, dùng phần tử chứa có `aspect-ratio` và đặt ảnh bên trong khung đó:

```css
.khung-bia {
  aspect-ratio: 16 / 9;
  position: relative;
  overflow: hidden;
}
.khung-bia img {
  position: absolute;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
```

HTML tương ứng:

```html
<article>
  <div class="khung-bia">
    <img src="/images/khoa-hoc-html.jpg"
         alt="Màn hình hiển thị mã HTML và bản xem trước của trang"
         width="1000" height="750">
  </div>
  <h2>HTML căn bản</h2>
  <p>Học cấu trúc và ngữ nghĩa trang.</p>
</article>
```

Ở đây `.khung-bia` dành chỗ 16:9 theo chiều rộng thực tế của khung; ảnh được định vị bên trong nên không quyết định chiều cao của phần tử chứa. `object-fit: cover` **cắt bớt** phần ngoài nếu tỷ lệ nguồn không khớp. Cách này phù hợp với ảnh bìa nhưng không phù hợp cho sơ đồ hoặc biểu đồ khi phần bị cắt có thể chứa thông tin quan trọng.

Để ảnh **hiện toàn bộ nội dung**, dùng `object-fit: contain`, chấp nhận khoảng trống trong khung hoặc điều chỉnh thiết kế. Nếu cần giới hạn kích thước cả khi CSS lỗi, bảo đảm ảnh vẫn có width/height và alt phù hợp trong HTML.

### 5.1. Có thể đặt chỗ bằng CSS mà không biết kích thước ảnh?

Nếu tệp ảnh được chọn động và chưa biết số pixel, nhưng ứng dụng **biết trước tỷ lệ hiển thị dự định**, có thể dự trù vùng bằng `aspect-ratio`:

```css
.anh-dong {
  width: 100%;
  aspect-ratio: 4 / 3;
  object-fit: cover;
}
```

Tuy nhiên, nếu ảnh gốc có tỷ lệ khác mà bạn không muốn crop, khung cố định này có thể không phù hợp. Trong hệ thống quản lý nội dung, giải pháp tốt hơn thường là lưu **chiều rộng/chiều cao của từng ảnh** cùng metadata khi tải lên, rồi xuất chúng vào `<img>`.

Nếu cả **tỷ lệ ảnh** lẫn **tỷ lệ khung** đều chưa biết, trình duyệt không thể dự đoán chính xác chiều cao cuối cùng. Cần thiết kế một khung tạm hợp lý hoặc chấp nhận thay đổi bố cục được kiểm soát, đồng thời tránh hiển thị các điều khiển quan trọng sát vùng có thể dịch chuyển.

## 6. width, height khác gì srcset và sizes?

Khi tối ưu ảnh responsive, người phát triển còn gặp `srcset` và `sizes`. Các thuộc tính này giải quyết **chọn tệp ảnh nào**, còn `width`/`height` hỗ trợ **tính kích thước/tỷ lệ phần tử**.

```html
<img
  src="/images/bai-hoc-800.jpg"
  srcset="/images/bai-hoc-400.jpg 400w,
          /images/bai-hoc-800.jpg 800w,
          /images/bai-hoc-1200.jpg 1200w"
  sizes="(max-width: 600px) 100vw, 600px"
  width="1200"
  height="800"
  alt="Học viên xem sơ đồ cấu trúc HTML trên màn hình">
```

Giải thích:

- `src` cung cấp ảnh mặc định và phương án cho ngữ cảnh không dùng ứng viên từ `srcset`.
- `srcset` liệt kê ảnh ứng viên cùng nội dung ở các độ rộng khác nhau, với mô tả `400w`, `800w`, `1200w`.
- `sizes` cho biết **độ rộng hiển thị dự kiến theo điều kiện viewport**, giúp trình duyệt chọn ảnh ứng viên; nó không phải thuộc tính chỉ định chiều cao cho bố cục.
- `width="1200" height="800"` cho biết tỷ lệ 3:2 của nhóm ảnh; trong ví dụ **mọi ứng viên phải có cùng tỷ lệ nội dung**.
- CSS responsive vẫn cần đảm bảo ảnh không tràn vùng chứa, chẳng hạn `max-width: 100%; height: auto`.

Một trường hợp cần cẩn thận: các ảnh trong `srcset` **khác tỷ lệ khung hình**. Khi trình duyệt chọn một ứng viên có tỷ lệ khác với `width`/`height` của `<img>`, kích thước có thể phải điều chỉnh khi tải xong. Nếu đó là **art direction** (một crop khác cho màn hình nhỏ), xem mục tiếp theo.

### 6.1. picture với các tỷ lệ hình khác nhau

`<picture>` có thể chọn nguồn theo điều kiện `media` hoặc `type`. Với ảnh được thiết kế khác tỷ lệ cho màn hình nhỏ và lớn, cần dự trù đúng tỷ lệ **tương ứng nguồn được chọn**.

Ví dụ:

```html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="/images/hero-mobile.jpg"
    width="600"
    height="800">
  <img
    src="/images/hero-desktop.jpg"
    alt="Giảng viên trình bày nội dung HTML trên màn chiếu"
    width="1200"
    height="600">
</picture>
```

Nguồn di động có tỷ lệ 3:4, nguồn desktop 2:1. Trình duyệt hỗ trợ khai báo `width`/`height` trên `<source>` trong `<picture>` có thể sử dụng thông tin từ nguồn được chọn để dự trù tỷ lệ, còn `<img>` cung cấp ảnh và kích thước dự phòng. Cần thử trên các trình duyệt mục tiêu vì mức hỗ trợ và cách xử lý có thể khác nhau.

**Không tự động áp dụng `width`/`height` trên `<source>` cho video/audio** như một quy tắc chung: ví dụ này liên quan tới `<picture>` và ảnh responsive.

Ngoài ra, hai phiên bản cần truyền tải cùng nội dung thiết yếu. Nếu crop trên di động loại bỏ một thông tin quan trọng của sơ đồ, cần điều chỉnh ảnh hoặc bổ sung nội dung văn bản tương đương.

## 7. loading="lazy" không thay thế việc dành chỗ

Thuộc tính `loading="lazy"` gợi ý trình duyệt **trì hoãn tải** ảnh chưa gần vùng nhìn thấy. Điều này có thể tiết kiệm dữ liệu, nhất là khi một bài viết có nhiều hình nằm sâu phía dưới.

```html
<img src="/images/vi-du-bang.png"
     alt="Bảng so sánh ba loại phần tử HTML"
     width="1000"
     height="625"
     loading="lazy">
```

Nếu có `loading="lazy"` mà không dành chỗ, trình duyệt có thể không biết vị trí thực của các ảnh phía dưới, làm bố cục xê dịch và đôi khi ảnh lười tải khó được kích hoạt đúng thời điểm. Vì vậy, **lazy loading càng cần kích thước hoặc tỷ lệ dự trù rõ ràng**.

Thực hành:

- Ảnh nội dung ở cuối bài: cân nhắc `loading="lazy"` cùng `width` và `height` chính xác.
- Ảnh quan trọng ngay đầu trang, thường là **LCP image**: thường nên để tải sớm; không mặc định thêm lazy.
- Không đặt `loading="lazy"` để “chữa” ảnh nặng gây chậm phần trên của trang. Cần chọn định dạng, độ phân giải và cách phân phối phù hợp.
- Thuộc tính `decoding="async"` chỉ là gợi ý về giải mã ảnh, không tự giải quyết việc dành chỗ hay đảm bảo ảnh xuất hiện nhanh hơn.
- `fetchpriority` (nếu dùng) ảnh hưởng gợi ý ưu tiên tải ở trình duyệt hỗ trợ, không thay thế `width` và `height`.

## 8. Ảnh lỗi hoặc không tải được vẫn cần nội dung thay thế

Đặt chỗ trước giúp giảm biến động bố cục, còn `alt` giúp người dùng tiếp cận **ý nghĩa hình** khi không nhìn thấy hoặc không tải được ảnh. Hai nhiệm vụ khác nhau.

```html
<figure>
  <img src="/images/dom-structure.svg"
       alt="Cây DOM: html có head và body; trong body là main và footer"
       width="960"
       height="540">
  <figcaption>Hình 2. Các phần tử chính trong cây DOM.</figcaption>
</figure>
```

Khi ảnh tải lỗi:

- `<figure>`, `<figcaption>` và văn bản chung vẫn tồn tại trong DOM, dù hình vẽ không xuất hiện.
- Trình duyệt có thể hiển thị biểu tượng ảnh lỗi, alt hoặc khoảng trống theo cách khác nhau. Không dựa vào một biểu hiện mặc định cụ thể của mọi trình duyệt.
- Với công nghệ hỗ trợ, `alt` mô tả thông tin chính của ảnh. Chú thích bổ sung tên/ngữ cảnh.
- Nếu ảnh là biểu đồ phức tạp, cần **bảng dữ liệu hoặc mô tả dài** gần ảnh, vì alt ngắn không chứa hết dữ liệu.
- Khi ảnh chỉ trang trí, dùng `alt=""` để không tạo lời đọc thừa.

Ví dụ một sơ đồ phức tạp vẫn có dữ liệu thay thế:

```html
<section aria-labelledby="thoi-luong">
  <h2 id="thoi-luong">Thời lượng học</h2>

  <figure>
    <img src="/images/bieu-do-phut.png"
         alt="Biểu đồ cột: phần Biểu mẫu dài nhất"
         width="800" height="500">
    <figcaption>
      Hình 3. Thời lượng từng chủ đề; số liệu cụ thể ở bảng dưới.
    </figcaption>
  </figure>

  <table>
    <caption>Số phút học theo chủ đề</caption>
    <thead>
      <tr><th scope="col">Chủ đề</th><th scope="col">Số phút</th></tr>
    </thead>
    <tbody>
      <tr><th scope="row">Cấu trúc trang</th><td>60</td></tr>
      <tr><th scope="row">Biểu mẫu</th><td>90</td></tr>
      <tr><th scope="row">Đa phương tiện</th><td>60</td></tr>
    </tbody>
  </table>
</section>
```

Đây là một ví dụ về **khả năng hoạt động cơ bản (graceful degradation)**: bảng HTML giữ dữ liệu ngay cả khi ảnh không tải. Việc bảng có sẵn cũng hỗ trợ người dùng cần thông tin dạng chữ.

### 8.1. Ảnh trong CSS background có gì khác?

Một ảnh được khai báo bằng CSS `background-image` không phải phần tử `<img>` trong HTML, nên không có `width`/`height` của img hay `alt`. CSS cần tự quy định không gian cho phần tử chứa, chẳng hạn `min-height` hoặc `aspect-ratio`.

Không dùng ảnh nền CSS để truyền đạt thông tin thiết yếu mà không có nội dung thay thế. Hình nền thích hợp cho yếu tố trang trí, trong khi ảnh mang thông tin nên được biểu đạt bằng HTML hoặc có nội dung tương đương rõ ràng.

## 9. Ví dụ trang hoàn chỉnh có ảnh ổn định

Trang sau có một ảnh ở đầu nội dung, ảnh phía dưới tải lazy, chú thích và liên kết tới bài học. CSS được đặt trong `<style>` để ví dụ có thể chạy độc lập; sau khi xuất bản, có thể chuyển sang stylesheet bên ngoài.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Học cách dành chỗ cho ảnh trong bố cục HTML.">
  <title>Hình ảnh ổn định trong HTML</title>
  <style>
    body {
      max-width: 52rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.5;
    }

    figure {
      margin: 1.5rem 0;
    }

    figure img {
      display: block;
      max-width: 100%;
      height: auto;
    }

    figcaption {
      margin-top: 0.5rem;
      color: #333;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung</a>

  <header>
    <p>Học HTML cơ bản</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Danh sách bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Ảnh trong bố cục HTML</h1>
    <p>
      Trình duyệt có thể đọc văn bản trong khi ảnh đang được tải.
      Kích thước chính xác giúp bố cục ổn định hơn.
    </p>

    <figure>
      <img src="/images/cau-truc-html.png"
           alt="html chứa head và body; body chứa main"
           width="1200"
           height="675">
      <figcaption>
        Hình 1. Các nhánh cơ bản của một tài liệu HTML.
      </figcaption>
    </figure>

    <section aria-labelledby="bai-tap-title">
      <h2 id="bai-tap-title">Thử nghiệm</h2>
      <p>Cuộn xuống để xem một ảnh được tải theo nhu cầu.</p>

      <figure>
        <img src="/images/cau-truc-dom-chi-tiet.png"
             alt="Sơ đồ cây DOM gồm các nút phần tử và nút văn bản"
             width="1000"
             height="700"
             loading="lazy">
        <figcaption>
          Hình 2. Cây DOM chi tiết của trang minh họa.
        </figcaption>
      </figure>
    </section>

    <p><a href="/bai-tap/anh">Làm bài tập về hình ảnh HTML</a></p>
  </main>
</body>
</html>
```

Những URL như `/images/cau-truc-html.png`, `/images/cau-truc-dom-chi-tiet.png` và `/bai-tap/anh` là đường dẫn minh họa. Muốn chạy trên máy chủ thật, cần có file ảnh đúng kích thước/tỷ lệ và trang đích tương ứng.

Khi tải trang, trình duyệt phân tích HTML để tạo DOM và có thể phát hiện các ảnh cần tải song song với việc xử lý tài liệu. Các thuộc tính kích thước được đọc từ HTML trước khi ảnh hoàn tất, cho phép **tính tỷ lệ vùng dành chỗ**. Chữ và liên kết vẫn nằm trong DOM khi JavaScript không chạy. Nếu CSS trong `<style>` bị vô hiệu hóa, ảnh không còn co theo viewport nhưng vẫn có các thuộc tính HTML và nội dung thay thế.

## 10. Cách kiểm tra trong trình duyệt

Kiểm tra không chỉ bằng cách nhìn trang lúc mạng nhanh. Với Developer Tools (tên mục có thể thay đổi theo trình duyệt), hãy thử các bước:

1. **Kiểm tra kích thước ảnh thật:** mở trực tiếp tệp ảnh hoặc xem thông tin `naturalWidth`/`naturalHeight` sau khi tệp đã tải. Tỷ lệ hai số cần khớp với cặp width/height HTML.
2. **Giả lập mạng chậm:** trong tab Network, chọn cấu hình mạng chậm phù hợp; bật chế độ tránh cache khi thử. Tải lại trang và quan sát xem nội dung dưới ảnh có bị đẩy xuống.
3. **Quan sát trước/sau tải:** thử ảnh có và không có kích thước trong một trang kiểm thử; đừng sửa ngẫu nhiên trang sản phẩm đang hoạt động để so sánh.
4. **Thử màn hình hẹp:** mở thiết bị giả lập hoặc thu nhỏ viewport; kiểm tra ảnh không tràn màn hình, không bị méo và vẫn giữ tỷ lệ.
5. **Kiểm tra khi tải lỗi:** chặn URL ảnh hoặc dùng URL không tồn tại trong môi trường thử nghiệm; xác nhận alt, figcaption và thông tin quan trọng khác vẫn đủ hiểu.
6. **Đo layout shifts:** dùng công cụ Performance hoặc các công cụ đo Web Vitals có hỗ trợ để tìm vùng dịch chuyển và xem hình có phải nguyên nhân. Chỉ số CLS cần đo theo định nghĩa, không suy ra từ cảm giác.
7. **Kiểm tra bàn phím và phóng to:** dùng Tab, Shift+Tab và phóng to trang. Các liên kết/phần tử bên dưới ảnh không nên bị che, và nội dung vẫn phải có thứ tự hợp lý.
8. **Thử lazy load:** cuộn đến vùng có ảnh `loading="lazy"` ở tốc độ khác nhau; xác minh không xuất hiện một khoảng trống vô lý hoặc xê dịch khi ảnh tải.

### 10.1. Đọc kích thước bằng JavaScript để chẩn đoán

Đoạn sau chỉ dùng để **kiểm tra** sau khi trang đã có ảnh, không bắt buộc cho chức năng trang:

```javascript
const anh = document.querySelector("img");

if (anh) {
  console.log({
    htmlWidth: anh.getAttribute("width"),
    htmlHeight: anh.getAttribute("height"),
    naturalWidth: anh.naturalWidth,
    naturalHeight: anh.naturalHeight,
    renderedWidth: anh.getBoundingClientRect().width,
    renderedHeight: anh.getBoundingClientRect().height
  });
}
```

- `getAttribute` đọc giá trị ghi trong HTML.
- `naturalWidth`/`naturalHeight` cho biết kích thước nội tại **được trình duyệt cung cấp** khi ảnh đã sẵn sàng; trước đó có thể bằng 0. Giá trị này đôi khi phản ánh xử lý tối ưu ảnh của trình duyệt, không phải bảo đảm luôn đúng số pixel tệp gốc.
- `getBoundingClientRect()` trả kích thước hộp hiển thị sau bố cục CSS tại thời điểm đo.

Nếu muốn kiểm tra ảnh đúng sau khi tải, hãy chờ sự kiện `load` hoặc dùng thuộc tính `complete` cùng kiểm tra `naturalWidth > 0` để phân biệt ảnh tải thành công và thất bại. Đây là công cụ chẩn đoán; **không cần JavaScript để đặt chỗ khi width/height HTML đã chính xác**.

## 11. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Bỏ `width`/`height` và không có quy tắc CSS dự trù vùng | Ảnh có thể đẩy nội dung xuống khi tải xong | Khai báo đúng kích thước/tỷ lệ HTML hoặc đặt chỗ bằng CSS. |
| Chép kích thước giả, không đúng tỷ lệ ảnh | Chiều cao dự trù có thể đổi khi ảnh tải | Lấy kích thước/tỷ lệ từ tệp thực tế hoặc metadata ảnh. |
| Ghi `width="1200px"` | Sai cách viết giá trị thuộc tính HTML | Dùng số nguyên không đơn vị: `width="1200"`. |
| CSS đặt `width: 400px; height: 400px` cho ảnh 16:9 | Ảnh méo hoặc mất tỷ lệ | Dùng `height: auto` hoặc khung/crop có chủ ý. |
| Chỉ có `max-width: 100%` nhưng ảnh không có tỷ lệ dự trù | Không luôn tránh được shift | Kết hợp width/height HTML chính xác. |
| Dùng `loading="lazy"` cho ảnh đầu trang quan trọng | Có thể làm chậm hiển thị ảnh lớn mà người dùng nhìn thấy ngay | Ưu tiên tải ảnh đầu trang phù hợp; lazy cho ảnh bên dưới. |
| Đặt mọi biến thể `srcset` có tỷ lệ khác nhưng chỉ một tỷ lệ gợi ý | Kích thước bố cục có thể thay đổi khi chọn nguồn | Dùng ảnh cùng tỷ lệ hoặc khai báo/tạo khung theo nguồn được chọn. |
| Dùng `object-fit: cover` cho biểu đồ nhiều nhãn | Mất dữ kiện bị cắt ở mép | Dùng contain, chỉnh thiết kế hoặc cung cấp dữ liệu đầy đủ bằng chữ. |
| Chỉ quan tâm đến bố cục, bỏ `alt` | Người không nhìn thấy ảnh mất thông tin | Viết alt theo mục đích hoặc alt rỗng cho ảnh trang trí. |
| Cho rằng ảnh có kích thước thì CLS chắc chắn bằng 0 | Bỏ qua phông chữ, quảng cáo, script và layout shift khác | Đo layout shift trên trang thật và xử lý từng nguồn. |
| Chỉ sinh ảnh bằng JavaScript sau khi nội dung xuất hiện | Trang có thể rỗng/chuyển động nhiều khi script chậm | Cho nội dung chính vào HTML và dự trù tỷ lệ vùng ảnh từ đầu. |

## 12. Bài thực hành: ảnh ổn định trong trang học HTML

**Tình huống:** Bạn xây dựng trang "Thư viện hình minh họa HTML" với hai ảnh: ảnh A là sơ đồ **1200 × 675** pixel ở đầu trang; ảnh B là ảnh chụp hoạt động học nhóm **900 × 600** pixel ở cuối trang. Mỗi ảnh có chú thích. Trên màn hình nhỏ, vùng nội dung rộng khoảng 360 CSS pixel. Bạn cần để người dùng đọc tiêu đề, chú thích và liên kết ngay khi tài nguyên ảnh chưa tải, không làm hình méo.

**Yêu cầu:**

1. Tạo trang HTML hợp lệ với `<!doctype html>`, `<html lang="vi">`, `<head>`, `<title>`, `<main>` và `<h1>`.
2. Thêm hai `<figure>` có `<img>` và `<figcaption>`. Ảnh A có `width="1200" height="675"`, ảnh B có `width="900" height="600"`. Viết `alt` phản ánh đúng ý nghĩa ảnh.
3. Thêm CSS để ảnh không tràn khỏi chiều rộng phần tử chứa và không bị biến dạng khi viewport hẹp. Nêu lý do chọn `max-width: 100%` và `height: auto`.
4. Đặt `loading="lazy"` cho ảnh B ở cuối trang; cân nhắc để ảnh A tải bình thường vì xuất hiện đầu trang.
5. Tính chiều cao dự trù của hai ảnh khi mỗi ảnh hiển thị ở chiều rộng **360 CSS pixel**. Giải thích công thức và đơn vị.
6. Giả lập mạng chậm, chặn ảnh A và tắt JavaScript; quan sát nội dung chữ và layout. Nếu có DevTools hỗ trợ, xem các layout shift được ghi nhận.
7. Thử thay sai `height="675"` của ảnh A thành `height="800"` trong **bản thử nghiệm**, rồi quan sát sự khác biệt khi nguồn thật vẫn là ảnh 1200 × 675.

### Tự đối chiếu kết quả tính toán

Công thức:

```text
Chiều cao hiển thị = Chiều rộng hiển thị
                   × (height HTML / width HTML)
```

- Ảnh A: `360 × (675 / 1200) = 202,5 CSS px`.
- Ảnh B: `360 × (600 / 900) = 240 CSS px`.

Nếu ảnh A bị khai báo thành 1200 × 800, trình duyệt có thể dự trù tỷ lệ 3:2, tức chiều cao **240 CSS px** ở chiều rộng 360, rồi điều chỉnh về tỷ lệ ảnh thực 16:9 khi tải xong. Mức lệch giữa hai chiều cao lý thuyết là **37,5 CSS px**; đây là chênh lệch kích thước hộp trong ví dụ, **không phải giá trị CLS**. CLS phải được xác định bằng công cụ đo phù hợp.

### Câu hỏi tự kiểm tra

1. Hai thuộc tính `width`/`height` giúp trình duyệt biết điều gì trước khi ảnh tải xong?
2. Vì sao một ảnh 1200 × 675 vẫn có thể hiển thị rộng 360 pixel mà không bị méo?
3. `sizes="(max-width: 600px) 100vw, 600px"` có thay thế cặp width/height không?
4. Khi nào `object-fit: cover` có thể làm mất nội dung quan trọng của ảnh?
5. `loading="lazy"` có sửa được việc không dành chỗ cho ảnh không?
6. Nếu ảnh lỗi 404, việc có alt và figcaption giúp gì cho người đọc?
7. Vì sao không thể khẳng định CLS bằng 0 chỉ dựa trên việc đã thêm width/height?

**Gợi ý:** (1) Kích thước/tỷ lệ mong đợi để dự trù bố cục. (2) CSS cho ảnh co theo khung với `height: auto`. (3) Không; `sizes` hỗ trợ chọn nguồn ảnh trong `srcset`. (4) Khi crop cắt nhãn, dữ liệu hoặc chi tiết cần hiểu. (5) Không; lazy chỉ gợi ý thời điểm tải. (6) Cung cấp nội dung thay thế và bối cảnh bằng chữ. (7) Vì những phần tử hoặc tài nguyên khác cũng có thể gây layout shift.

## 13. Ghi nhớ

- Với ảnh mang nội dung, **khai báo cặp `width` và `height` chính xác** để trình duyệt biết tỷ lệ trước khi ảnh tải xong.
- Kết hợp **CSS responsive** như `max-width: 100%; height: auto` để ảnh giữ tỷ lệ khi thay đổi độ rộng màn hình.
- Không dùng số kích thước tùy ý hoặc ép CSS vào tỷ lệ sai; cả hai có thể gây xô lệch hoặc biến dạng hình.
- `srcset`/`sizes` giúp lựa chọn tài nguyên, `loading="lazy"` gợi ý trì hoãn tải; **chúng không thay thế việc dành chỗ**.
- Dùng `alt`, chú thích và nội dung dữ liệu bằng chữ thích hợp để trang vẫn truyền đạt ý nghĩa khi ảnh tải chậm hoặc lỗi.
- Dự trù kích thước giúp giảm một nguyên nhân phổ biến của CLS; cần **kiểm tra trên thiết bị và mạng thực tế** để đánh giá bố cục hoàn chỉnh.

