# Kiểm tra nguồn ảnh thực tế được trình duyệt chọn

Trong chương **Ảnh thích ứng** của **WEB_HTML**, một phần tử `<img>` có thể khai báo nhiều tệp ảnh để trình duyệt lựa chọn theo kích thước vùng hiển thị, mật độ điểm ảnh và khả năng hỗ trợ định dạng. Vì vậy, nhìn vào thuộc tính `src` trong mã HTML **chưa chắc cho biết tệp nào đang được chọn**. Để kiểm tra đúng, ta cần kết hợp thuộc tính `currentSrc` của phần tử ảnh, cấu hình `srcset`/`sizes` hoặc `<picture>`, cùng thông tin yêu cầu tải trong **Developer Tools → Network**.

Bài học hướng đến việc tạo trang HTML có ngữ nghĩa, dễ tiếp cận và vẫn cung cấp nội dung khi mạng chậm hoặc tài nguyên bị lỗi. Ảnh thích ứng giúp trình duyệt chọn nguồn phù hợp, nhưng lựa chọn đó không thay thế cho văn bản `alt`, kích thước dự trù, chú thích hoặc nội dung giải thích cần thiết.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `getAttribute("src")`, `img.src` và `img.currentSrc`.
- Giải thích cách `srcset`, `sizes` và `<picture><source>` tác động đến nguồn ảnh được chọn.
- Dùng Console và Network để kiểm tra URL, kích thước ảnh, trạng thái tải và tình huống cache.
- Thiết kế thí nghiệm thay đổi viewport, `devicePixelRatio` và điều kiện `media` mà không đoán cứng tên tệp sẽ được chọn.
- Chẩn đoán những sai lệch thường gặp giữa nguồn dự kiến, `currentSrc` và yêu cầu mạng thực tế.
- Viết ví dụ ảnh thích ứng có `alt` phù hợp và vẫn đọc được nội dung khi ảnh lỗi.

## 2. Câu hỏi cốt lõi: `src` có phải ảnh đang dùng không?

Xét một ảnh khai báo ba kích thước khác nhau:

```html
<img
  id="anh-bai-hoc"
  src="/images/bai-hoc-800.jpg"
  srcset="
    /images/bai-hoc-480.jpg 480w,
    /images/bai-hoc-800.jpg 800w,
    /images/bai-hoc-1600.jpg 1600w"
  sizes="(max-width: 600px) 100vw, 50vw"
  width="800"
  height="450"
  alt="Giảng viên hướng dẫn học viên kiểm tra mã HTML trên màn hình">
```

Mã này có bốn khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | Có phản ánh nguồn được chọn không? |
|---|---|---|
| Thuộc tính HTML `src` | URL nguồn dự phòng trong mã HTML; cũng là URL chính khi không có ứng viên thích hợp khác. | **Không nhất thiết**. |
| Thuộc tính `srcset` | Danh sách các tệp ứng viên kèm mô tả `w` hoặc `x`. | Chỉ **liệt kê lựa chọn**. |
| Thuộc tính `sizes` | Mô tả kích thước hiển thị dự kiến của ảnh trong bố cục, tính bằng đơn vị CSS. | Giúp trình duyệt **chọn ứng viên** khi `srcset` dùng `w`. |
| Thuộc tính JavaScript `img.currentSrc` | URL tuyệt đối của **ứng viên ảnh hiện đang được chọn** cho phần tử. | **Có**: đây là phép kiểm tra trực tiếp nhất. |

Nếu chỉ đọc `src="/images/bai-hoc-800.jpg"`, bạn không thể kết luận trình duyệt đã chọn tệp 800 px. Nó có thể chọn ứng viên 480, 800 hoặc 1600 tùy môi trường và thuật toán chọn ảnh.

### Ba cách đọc URL trong Console

```js
const img = document.querySelector("#anh-bai-hoc");

console.log("src viết trong HTML:", img.getAttribute("src"));
console.log("src đã phân giải:", img.src);
console.log("nguồn được chọn:", img.currentSrc);
```

Ví dụ về **sự khác nhau về bản chất**:

- `img.getAttribute("src")` có thể trả `/images/bai-hoc-800.jpg`, đúng chuỗi ghi trong HTML.
- `img.src` thường trả URL đã phân giải, chẳng hạn `https://example.org/images/bai-hoc-800.jpg`. Nó vẫn đại diện cho thuộc tính `src`.
- `img.currentSrc` có thể là `https://example.org/images/bai-hoc-1600.jpg` nếu ứng viên đó được chọn trong hoàn cảnh đang kiểm tra.

Tên miền `example.org` và kết quả 1600 px chỉ mang tính **minh họa**. Tệp được chọn thực tế phải được đọc từ trình duyệt; không nên dự đoán cứng chỉ dựa vào chiều rộng màn hình.

## 3. Trình duyệt chọn ảnh như thế nào?

Trình duyệt phân tích HTML và các ứng viên, xác định nguồn ảnh phù hợp với môi trường hiện tại. Ở mức khái quát:

```mermaid
flowchart TD
    A[Trình duyệt phân tích phần tử ảnh] --> B{Ảnh nằm trong picture?}
    B -->|Có| C[Đánh giá các source theo thứ tự media và type]
    B -->|Không| D[Dùng cấu hình img]
    C --> E[Chọn source phù hợp đầu tiên hoặc rơi về img]
    D --> F[Đọc srcset, sizes và src]
    E --> F
    F --> G[Xét viewport, kích thước slot, DPR và các yếu tố của trình duyệt]
    G --> H[Chọn một ứng viên cho currentSrc]
    H --> I[Yêu cầu ảnh hoặc dùng cache khi cần tải]
    I --> J[Giải mã và hiển thị ảnh nếu thành công]
```

Sơ đồ chỉ mô tả ý tưởng, không thay thế thuật toán trong HTML Standard. Trình duyệt được phép cân nhắc thêm các yếu tố như mạng, bộ nhớ, cache hoặc chính sách tiết kiệm dữ liệu. Vì vậy, **`sizes` và DPR giúp hiểu kỳ vọng**, nhưng không tạo một công thức bảo đảm mọi trình duyệt chọn cùng một tệp.

### 3.1. `srcset` dùng bộ mô tả chiều rộng `w`

```html
<img
  src="/images/minh-hoa-800.jpg"
  srcset="
    /images/minh-hoa-480.jpg 480w,
    /images/minh-hoa-800.jpg 800w,
    /images/minh-hoa-1600.jpg 1600w"
  sizes="(max-width: 600px) 100vw, 50vw"
  alt="Hai học viên trao đổi trước bảng ghi chú"
  width="800"
  height="450">
```

Các giá trị `480w`, `800w`, `1600w` phải phản ánh **chiều rộng nội tại thực tế của các tệp ảnh**, tính bằng pixel, không phải chiều rộng CSS mong muốn. Nếu ghi sai mô tả, trình duyệt có thể chọn tệp không phù hợp.

Với `sizes`:

- Ở viewport rộng **tối đa 600 CSS px**, kích thước slot dự kiến là `100vw`, xấp xỉ bề rộng viewport.
- Ở viewport lớn hơn, slot dự kiến là `50vw`.
- Trình duyệt dùng kích thước slot cùng mật độ điểm ảnh (*device pixel ratio*, DPR) để đánh giá độ phân giải ứng viên. Ví dụ slot khoảng 400 CSS px ở DPR 2 có mục tiêu độ nét xấp xỉ 800 pixel thiết bị; nhưng ứng viên chọn cuối cùng còn phụ thuộc trình duyệt và tập ứng viên.

**`sizes` không trực tiếp thay đổi chiều rộng hiển thị**. CSS mới là nơi áp dụng kích thước bố cục. Nếu CSS cho ảnh rộng 300 CSS px nhưng `sizes` khai báo `100vw` trên màn hình 1200 px, trình duyệt có thể tải ảnh lớn hơn mức cần thiết.

Ví dụ bố cục tương thích với khai báo `sizes` ở trên:

```css
.khung-anh {
  width: 100%;
}

.khung-anh img {
  display: block;
  width: 100%;
  height: auto;
}

@media (min-width: 601px) {
  .khung-anh {
    width: 50%;
  }
}
```

Các chiều rộng tính theo phần trăm thực tế còn tùy phần tử cha và khoảng đệm, trong khi `vw` tính theo viewport. Khi triển khai, cần chỉnh `sizes` khớp **kích thước slot thật** trong layout. Đừng sao chép nguyên `50vw` vào mọi dự án nếu phần tử cha có độ rộng khác viewport.

**Nếu bỏ `sizes`** trong trường hợp dùng `w` thông thường, trình duyệt có thể lấy mặc định `100vw`, dễ dẫn tới chọn ảnh lớn hơn nhu cầu khi bố cục thực tế chỉ chiếm một phần màn hình.

### 3.2. `srcset` dùng bộ mô tả mật độ `x`

Khi cùng một hình được hiển thị ở kích thước CSS tương đối cố định nhưng có phiên bản nét hơn:

```html
<img
  src="/images/bieu-tuong-100.png"
  srcset="
    /images/bieu-tuong-100.png 1x,
    /images/bieu-tuong-200.png 2x"
  width="100"
  height="100"
  alt="Biểu tượng ứng dụng học HTML">
```

`1x` và `2x` là **mật độ ứng viên**, không phải chiều rộng CSS. Trên thiết bị có DPR cao, trình duyệt có thể chọn bản 2x để hình rõ hơn. Việc `img.width` vẫn gần 100 CSS px không có nghĩa trình duyệt đã chọn ảnh 100 pixel thực.

Không trộn bộ mô tả `w` và `x` **trong cùng một `srcset`**, vì đây là hai cách mô tả ứng viên khác nhau. `sizes` chủ yếu phục vụ mô tả slot khi dùng `w`; ví dụ `1x`/`2x` không cần `sizes`.

## 4. Kiểm tra ảnh nằm trong `<picture>`

`<picture>` phù hợp khi cần *art direction* (các phiên bản **khác khung hình hoặc bố cục**) hoặc định dạng ảnh thay thế như AVIF/WebP/JPEG. Các phần tử `<source>` đưa ra các lựa chọn; `<img>` vẫn là phần tử ảnh cuối cùng, mang `alt`, `width`/`height` và nguồn dự phòng.

Ví dụ cắt cúp khác nhau theo kích thước màn hình:

```html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="
      /images/nhom-hoc-mobile-480.jpg 480w,
      /images/nhom-hoc-mobile-960.jpg 960w"
    sizes="100vw">

  <img
    id="anh-nhom-hoc"
    src="/images/nhom-hoc-desktop-960.jpg"
    srcset="
      /images/nhom-hoc-desktop-960.jpg 960w,
      /images/nhom-hoc-desktop-1600.jpg 1600w"
    sizes="(max-width: 960px) 100vw, 960px"
    width="960"
    height="540"
    alt="Nhóm học viên cùng thảo luận tại bàn">
</picture>
```

Ở viewport không quá 640 CSS px, `<source media="...">` phù hợp và các URL phiên bản mobile có thể được xét chọn. Ở viewport lớn hơn, trình duyệt sẽ xét các ứng viên trên `<img>`. **Hãy hỏi phần tử `img` về `currentSrc`**, không hỏi `<source>`: `<source>` là khai báo ứng viên, không phải đối tượng ảnh được vẽ ra màn hình.

Giả sử các tệp mobile và desktop **khác tỷ lệ khung hình**, cần cân nhắc `width` và `height` tương ứng trên nguồn khi được hỗ trợ hoặc giải pháp bố cục thích hợp, tránh khoảng trống hay dịch chuyển không mong muốn. Luôn đảm bảo tất cả phiên bản truyền đạt cùng **thông tin cốt lõi**; đừng cắt mất chi tiết quan trọng mà alt vẫn nói có trong ảnh.

### Ưu tiên định dạng với `type`

```html
<picture>
  <source
    type="image/avif"
    srcset="/images/lop-hoc.avif">
  <source
    type="image/webp"
    srcset="/images/lop-hoc.webp">
  <img
    id="anh-dinh-dang"
    src="/images/lop-hoc.jpg"
    width="800"
    height="450"
    alt="Giảng viên chỉ vào phần tử img trong ví dụ HTML">
</picture>
```

Trình duyệt thường xét các `<source>` **theo thứ tự**, lọc theo điều kiện `type`/`media`, rồi dùng nguồn tương ứng. Nếu không có `<source>` phù hợp, nó dùng `<img>`. Do đó, trên trình duyệt hỗ trợ AVIF, `currentSrc` có thể chứa `lop-hoc.avif` dù `img.src` vẫn là `lop-hoc.jpg`. Đây là minh họa có điều kiện, không phải kết quả bắt buộc trên mọi môi trường.

Lưu ý: thuộc tính `srcset` là bắt buộc để `<source>` trong `<picture>` cung cấp ứng viên ảnh; dùng riêng `src` trên `<source>` như với video sẽ không tạo ra lựa chọn ảnh tương đương. `alt` được đặt trên `<img>`, không đặt riêng trên từng `<source>`.

## 5. Đo trực tiếp trong Console bằng `currentSrc`

Ở trang có ảnh với `id="anh-bai-hoc"`, mở **Developer Tools → Console**:

```js
const img = document.querySelector("#anh-bai-hoc");

console.table([{
  srcTrongHTML: img.getAttribute("src"),
  srcDaPhanGiai: img.src,
  srcDangChon: img.currentSrc,
  srcset: img.getAttribute("srcset"),
  sizes: img.getAttribute("sizes"),
  viewportCSS: window.innerWidth,
  dpr: window.devicePixelRatio,
  rongHienThiCSS: img.getBoundingClientRect().width,
  rongTuNhienCSS: img.naturalWidth,
  caoTuNhienCSS: img.naturalHeight,
  daHoanTat: img.complete
}]);
```

Ý nghĩa những trường thường bị hiểu nhầm:

- `currentSrc`: **URL ứng viên hiện được chọn**; có thể rỗng nếu trình duyệt chưa chọn nguồn hoặc hình ở trạng thái đặc biệt.
- `naturalWidth`/`naturalHeight`: kích thước tự nhiên được trình duyệt công bố theo **CSS pixel**, có thể chịu ảnh hưởng của mật độ và xử lý ảnh; không nên coi chúng luôn bằng số pixel thô trong tên tệp.
- `img.getBoundingClientRect().width`: chiều rộng thực tế trên màn hình tính bằng CSS pixel; **khác** chiều rộng file ảnh.
- `complete`: cho biết trình duyệt coi quá trình tải hiện tại đã hoàn tất; **`true` không bảo đảm tải thành công**, vì ảnh lỗi cũng có thể có `complete === true`.
- `window.devicePixelRatio`: tỷ lệ giữa pixel thiết bị và CSS pixel, có thể thay đổi theo thiết bị, màn hình hoặc mức zoom.

Nếu cần xác nhận **đã tải và có dữ liệu hình** trong trường hợp ảnh thông thường, hãy xem thêm `naturalWidth > 0` và trạng thái yêu cầu ở Network. Đây là một chỉ dấu hữu ích, không phải tiêu chí toàn năng cho mọi định dạng hay mọi xử lý ảnh.

### Khi nào nên đọc `currentSrc`?

Để quan sát sau khi hình đã tải hoặc báo lỗi, có thể lắng nghe sự kiện:

```js
const image = document.querySelector("#anh-bai-hoc");

function inspectImage() {
  console.table([{
    currentSrc: image.currentSrc,
    src: image.src,
    complete: image.complete,
    naturalWidth: image.naturalWidth,
    displayedWidth: image.getBoundingClientRect().width
  }]);
}

image.addEventListener("load", inspectImage);
image.addEventListener("error", inspectImage);

// Ảnh có thể đã hoàn tất trước khi mã này được chạy.
if (image.complete) {
  inspectImage();
}
```

Nếu ảnh đặt `loading="lazy"` và còn xa viewport, yêu cầu tải có thể chưa bắt đầu; hãy cuộn tới gần ảnh trước khi kết luận. Một `currentSrc` khác rỗng **không chứng minh file đã tải thành công**. Kết quả cuối cần được đối chiếu với sự kiện `load`/`error`, `naturalWidth` và Network khi cần.

## 6. Xác nhận yêu cầu thực tế trong Network

`currentSrc` cho biết **nguồn đang được chọn của phần tử**. Tab **Network** giúp xác nhận trình duyệt đã yêu cầu nguồn đó như thế nào và nhận phản hồi gì.

Quy trình kiểm tra:

1. Mở Developer Tools, chọn **Network**, dùng bộ lọc **Img** hoặc tìm theo một phần tên tệp.
2. Bật **Preserve log** nếu muốn quan sát nhiều lần thay đổi nguồn trên cùng trang. Trong một lần kiểm tra đối chứng, có thể bật **Disable cache** khi Developer Tools đang mở.
3. Tải lại trang, rồi kiểm tra giá trị `document.querySelector("#anh-bai-hoc").currentSrc` trong Console.
4. Tìm request có URL tương ứng ở Network; xem **Status**, **Type**, **Size/Transferred**, **Timing**, tab **Headers** và **Preview** nếu có.
5. Đổi kích thước viewport hoặc chọn kích thước trong **Device Toolbar**, tải lại ở điều kiện mới và so sánh `currentSrc` cùng yêu cầu mạng.
6. Với ảnh lazy loading, cuộn đến ảnh hoặc kích hoạt phần trang chứa ảnh để quan sát khi yêu cầu bắt đầu.

**Diễn giải cẩn thận:** nếu một URL xuất hiện trong `currentSrc` nhưng không thấy request mới, chưa chắc có lỗi. Ảnh có thể đã nằm trong bộ nhớ đệm hoặc được preload; một số request có thể xảy ra trước khi mở Network. Ngược lại, một trang có thể đã tải **nhiều URL** sau nhiều lần đổi viewport hoặc cập nhật DOM, nhưng `currentSrc` chỉ chỉ ra ứng viên **hiện tại**, không phải lịch sử các tệp đã tải.

Không kết luận “trình duyệt dùng nguồn X” chỉ vì X là tệp duy nhất vừa nhìn thấy trong Network. Trước hết kiểm tra phần tử và `currentSrc`, sau đó đối chiếu hoạt động tải và cache.

### Phân biệt ba bằng chứng

| Bằng chứng | Trả lời câu hỏi nào? | Giới hạn |
|---|---|---|
| `img.currentSrc` | Ứng viên nào được chọn **ở thời điểm đang xem**? | Không xác nhận tải thành công hay danh sách tải trước đó. |
| `img.complete`, `naturalWidth`, sự kiện `load`/`error` | Ảnh đã hoàn tất và có vẻ hiển thị được không? | Cần diễn giải đúng, nhất là khi ảnh lỗi hoặc có cách xử lý đặc biệt. |
| Network | Trình duyệt đã yêu cầu URL nào, phản hồi thế nào, từ mạng hay cache? | Có thể không thấy request cũ, bị lọc hoặc đã phục vụ từ cache. |

## 7. Thí nghiệm có kiểm soát: viewport, DPR và định dạng

### 7.1. Thay đổi kích thước viewport

Với ảnh có `srcset` theo `w` và `sizes="(max-width: 600px) 100vw, 50vw"`:

1. Mở trang ở một viewport nhỏ, chẳng hạn **390 CSS px**. Ghi lại `currentSrc`, `window.innerWidth`, `window.devicePixelRatio` và chiều rộng hiển thị.
2. Mở viewport rộng hơn, chẳng hạn **1200 CSS px**. Tải lại rồi ghi bốn giá trị tương tự.
3. So sánh **kích thước slot dự kiến**: gần 390 CSS px ở trường hợp thứ nhất và gần 600 CSS px ở trường hợp thứ hai, nếu bố cục thực sự trùng với khai báo sizes.
4. So sánh URL đang được chọn. **Không yêu cầu** kết quả phải là một tên tệp cụ thể, vì thiết bị và chính sách chọn ứng viên có thể khác.

| Lần thử | Viewport dự kiến | Slot theo `sizes` | Cần ghi lại |
|---|---:|---:|---|
| A | 390 CSS px | Gần 390 CSS px | DPR, `currentSrc`, kích thước ảnh thật, request. |
| B | 1200 CSS px | Gần 600 CSS px | DPR, `currentSrc`, kích thước ảnh thật, request. |

Con số trong bảng là **giả định học tập**, không khẳng định kết quả tải của một trình duyệt cụ thể.

### 7.2. Hiểu DPR và zoom

Ở DPR 1, một slot 400 CSS px thường không cần nhiều pixel nguồn như ở DPR 2 để đạt cùng độ sắc nét. Tuy nhiên, **DPR không phải biến duy nhất**: trình duyệt có thể chọn nguồn khác do cache, điều kiện tải, hiệu suất hoặc chính sách riêng. Khi dùng công cụ giả lập thiết bị, xem giá trị `window.devicePixelRatio` thực tế thay vì giả định “mobile = 2x”.

Zoom của trình duyệt có thể ảnh hưởng đến DPR và cách bố trí; thay đổi mức zoom có thể khiến lựa chọn nguồn ảnh thay đổi. Nên ghi lại môi trường đo cùng kết quả, đặc biệt khi so sánh giữa hai máy.

### 7.3. Kiểm tra `<picture>` và hỗ trợ định dạng

Với ví dụ AVIF/WebP/JPEG ở mục 4:

- Mở ở trình duyệt hỗ trợ AVIF; quan sát xem `currentSrc` có trỏ tới AVIF hay không.
- Dùng một trình duyệt hoặc môi trường hỗ trợ định dạng khác để so sánh khi có điều kiện.
- Kiểm tra **URL thật và header `Content-Type`**, xác nhận các file được phục vụ đúng định dạng. Đổi phần mở rộng tệp mà không chuyển đổi dữ liệu không tạo ra file AVIF/WebP hợp lệ.
- Nếu một nguồn được khai báo nhưng server trả lỗi hoặc dữ liệu không đọc được, điều đó **không bảo đảm** trình duyệt sẽ tự thử mọi nguồn tiếp theo theo cách mong muốn. Cần kiểm tra phản hồi và cung cấp nguồn dự phòng đáng tin cậy.

## 8. Ví dụ hoàn chỉnh có phần kiểm tra nguồn được chọn

Ví dụ dưới đây là một tài liệu HTML tự chứa về mặt cấu trúc. Các tệp ảnh ở `/images/...` cần được tạo thật khi triển khai; nếu không, phép kiểm tra sẽ giúp phát hiện lỗi tải. Nội dung văn bản và liên kết trong trang vẫn đọc được ngay cả khi không có ảnh hoặc JavaScript.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kiểm tra ảnh thích ứng</title>
  <style>
    .khung-anh { width: 100%; margin: 1rem 0; }
    .khung-anh img { display: block; width: 100%; height: auto; }
    @media (min-width: 601px) {
      .khung-anh { width: 50%; }
    }
  </style>
</head>
<body>
  <main>
    <h1>Kiểm tra ảnh thích ứng</h1>
    <p>
      Ảnh minh họa một buổi học HTML. Có thể kiểm tra URL nguồn
      được trình duyệt chọn bằng thuộc tính currentSrc.
    </p>

    <figure class="khung-anh">
      <img
        id="anh-kiem-tra"
        src="/images/lop-hoc-800.jpg"
        srcset="
          /images/lop-hoc-480.jpg 480w,
          /images/lop-hoc-800.jpg 800w,
          /images/lop-hoc-1600.jpg 1600w"
        sizes="(max-width: 600px) 100vw, 50vw"
        width="800"
        height="450"
        alt="Giảng viên trình bày ví dụ HTML, học viên theo dõi trên màn hình">
      <figcaption>Hình 1. Minh họa một buổi học HTML.</figcaption>
    </figure>

    <p id="ket-qua">Bạn có thể xem nguồn ảnh trong Console.</p>
    <p><a href="/huong-dan/hinh-anh">Đọc hướng dẫn về hình ảnh HTML</a></p>
  </main>

  <script>
    const image = document.getElementById("anh-kiem-tra");
    const output = document.getElementById("ket-qua");

    function updateResult() {
      const source = image.currentSrc || "(chưa có nguồn được chọn)";
      const state = image.complete && image.naturalWidth > 0
        ? "Ảnh đã sẵn sàng"
        : image.complete
          ? "Ảnh chưa có dữ liệu hiển thị hoặc tải lỗi"
          : "Ảnh đang chờ hoặc đang tải";

      // textContent đưa URL và trạng thái vào dưới dạng văn bản an toàn.
      output.textContent = "Nguồn đã chọn: " + source + ". " + state + ".";
      console.table([{
        currentSrc: image.currentSrc,
        src: image.src,
        viewport: window.innerWidth,
        dpr: window.devicePixelRatio,
        naturalWidth: image.naturalWidth,
        complete: image.complete
      }]);
    }

    image.addEventListener("load", updateResult);
    image.addEventListener("error", updateResult);
    if (image.complete) updateResult();
  </script>
</body>
</html>
```

Khi dùng thử:

- Nếu ảnh tải thành công, Console ghi URL hiện tại và một số thông số. Không phải tất cả các biến đều là đơn vị “pixel tệp”; `naturalWidth` thuộc về kích thước tự nhiên trình duyệt công bố trong CSS pixel.
- Nếu URL nguồn bị lỗi, phần mở đầu, chú thích và liên kết hướng dẫn vẫn có mặt trong HTML. Đoạn thông báo JavaScript chỉ là **thông tin bổ sung**.
- Phần tử `<img>` luôn có `alt` diễn đạt hình, nên người đọc có phương án thay thế khi ảnh không thể sử dụng.
- Nếu muốn tự động cập nhật kết quả khi **resize**, có thể lắng nghe thêm sự kiện `resize` để gọi `updateResult`; nhưng thao tác resize không bảo đảm mỗi lần đều phát sinh tải lại một tệp hoặc sự kiện `load` mới. Khi cần khảo sát chính xác, hãy ghi kết quả sau khi môi trường ổn định và so sánh với Network.

## 9. Chẩn đoán các lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| `img.src` khác URL thấy trong Network | `srcset` hoặc `<picture>` chọn nguồn khác `src`. | Đọc `img.currentSrc` và xét ứng viên đang phù hợp. |
| Ảnh trên điện thoại tải bản rất lớn | `sizes` sai, thiếu `sizes`, DPR cao hoặc tập ứng viên chưa phù hợp. | So sánh slot CSS, `sizes`, DPR và `currentSrc`; tối ưu file nguồn. |
| `currentSrc` có URL nhưng không thấy request mới | Cache, preload, request đã xảy ra hoặc bộ lọc Network. | Mở Network trước khi reload; kiểm tra cache, lọc và lịch sử request. |
| `complete` là `true` nhưng không nhìn thấy ảnh | Ảnh lỗi hoặc không có dữ liệu ảnh hợp lệ. | Kiểm tra `naturalWidth`, sự kiện error, mã HTTP và preview. |
| `currentSrc` rỗng ngay khi trang bắt đầu | Chưa có nguồn được chọn hoặc ảnh chưa sẵn sàng ở thời điểm đo. | Kiểm tra sau load, sau khi cuộn tới ảnh lazy, và xem DOM. |
| `<picture>` luôn lấy ảnh desktop | Điều kiện `media` không khớp, thứ tự source sai hoặc khai báo nguồn chưa hợp lệ. | Kiểm tra media query, type, srcset và `currentSrc` trên `<img>`. |
| Chọn WebP/AVIF nhưng ảnh không xuất hiện | URL lỗi, phản hồi sai hoặc tệp không hợp lệ. | Kiểm tra Network: status, Content-Type và dữ liệu tệp; sửa nguồn server. |
| Không thấy khác biệt sau đổi viewport | Trình duyệt vẫn chọn ứng viên cũ, cache hoặc thuật toán không cần đổi; CSS/sizes chưa phản ánh thay đổi. | Thử reload trong môi trường mới, ghi `innerWidth`/`devicePixelRatio`, kiểm tra slot và `currentSrc`. |
| Ảnh bị méo hoặc bố cục dịch chuyển | Kích thước/tỷ lệ khai báo không khớp, CSS can thiệp hoặc ảnh art direction khác tỷ lệ. | Kiểm tra `width`, `height`, CSS và kích thước thật từng tệp. |
| Ảnh không tải làm mất toàn bộ hướng dẫn | Thông tin chính chỉ được vẽ trong hình. | Thêm `alt` phù hợp và nội dung HTML mô tả quy trình/dữ liệu cần thiết. |

**Đừng “sửa lỗi” bằng cách xóa `srcset` ngay lập tức.** Trước tiên xác định mong đợi của bố cục, nguồn đã chọn và điều kiện tải thực tế. Nếu các tệp khai báo chưa tồn tại, hãy tạo đúng tệp hoặc sửa URL; `currentSrc` chỉ giúp chẩn đoán chứ không tự khắc phục phản hồi 404.

## 10. Bài tập thực hành

### Bài 1 — Phân biệt `src` với `currentSrc`

Xét mã:

```html
<img id="thuc-hanh"
     src="/img/anh-800.jpg"
     srcset="/img/anh-400.jpg 400w,
             /img/anh-800.jpg 800w,
             /img/anh-1200.jpg 1200w"
     sizes="(max-width: 600px) 100vw, 50vw"
     alt="Bảng trắng có sơ đồ cấu trúc trang">
```

Yêu cầu:

1. Viết câu lệnh lấy chuỗi `src` trong HTML và URL nguồn đang được chọn.
2. Với viewport 400 CSS px và DPR 2, ước lượng số pixel nguồn cần để hình rõ theo slot dự kiến. Có thể **khẳng định** trình duyệt sẽ chọn `anh-800.jpg` không? Vì sao?
3. Nêu hai nguyên nhân khiến URL trong `currentSrc` khác `img.src`.

### Bài 2 — Kiểm tra ảnh trong `<picture>`

Viết HTML dùng `<picture>`: phiên bản dọc `/img/nhom-mobile.jpg` khi viewport tối đa 640 CSS px, và `/img/nhom-desktop.jpg` cho trường hợp còn lại. Hai ảnh đều diễn đạt nội dung “Nhóm học viên thảo luận về HTML”. Đặt `id` trên `<img>` để kiểm tra bằng Console. Sau đó nêu:

- Phần tử nào mang `alt`?
- Lấy URL ảnh hiện tại từ `<source>` hay `<img>`?
- Vì sao chỉ đọc thuộc tính `src` chưa đủ?

### Bài 3 — Quan sát khi thay đổi môi trường

Tạo một trang từ ví dụ mục 8, bổ sung các tệp ảnh thật ở những đường dẫn đã khai báo. Tiến hành ít nhất hai lượt đo: viewport khoảng 390 CSS px và viewport khoảng 1200 CSS px. Ghi vào bảng các cột **viewport, DPR, chiều rộng hiển thị, `src`, `currentSrc`, trạng thái HTTP, cache/transfer**. Nếu kết quả không đổi, hãy giải thích bằng quan sát kỹ thuật thay vì giả định trình duyệt bị lỗi.

### Bài 4 — Chẩn đoán tải lỗi

Giả sử Console cho thấy `currentSrc` trỏ tới `/img/anh-1200.jpg`, `complete === true`, nhưng `naturalWidth === 0` và Network trả 404. Hãy giải thích trạng thái và nêu cách sửa để nội dung trang vẫn đọc được ngay cả khi tệp ảnh chưa được khôi phục.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** 

```js
const image = document.querySelector("#thuc-hanh");
console.log(image.getAttribute("src")); // chuỗi HTML
console.log(image.src);                 // URL src được phân giải
console.log(image.currentSrc);          // nguồn đang được chọn
```

Ở viewport 400 CSS px, `sizes` gợi ý slot khoảng 400 CSS px; DPR 2 cho mục tiêu độ nét khoảng 800 pixel thiết bị. Tuy nhiên, **không thể khẳng định** ứng viên cuối vì trình duyệt có quyền cân nhắc điều kiện khác. `currentSrc` có thể khác `src` do `srcset`/`sizes` chọn tệp phù hợp hơn hoặc do `<picture>` có source được ưu tiên.

**Bài 2:**

```html
<picture>
  <source media="(max-width: 640px)"
          srcset="/img/nhom-mobile.jpg">
  <img id="anh-nhom"
       src="/img/nhom-desktop.jpg"
       alt="Nhóm học viên thảo luận về HTML">
</picture>
```

`alt` nằm trên `<img>`. Đọc `document.querySelector("#anh-nhom").currentSrc` để biết nguồn được chọn. `src` vẫn là URL desktop dù source mobile có thể đang được chọn.

**Bài 3:** Kết quả tùy trình duyệt, DPR, bố cục, cache và các tệp thực có sẵn. Điều cần đối chiếu là **URL đang được chọn**, **khả năng tải** và **kích thước hiển thị**. Không yêu cầu một bảng kết quả duy nhất đúng cho mọi máy.

**Bài 4:** `currentSrc` cho biết nguồn được chọn nhưng yêu cầu tới URL đó đã thất bại. `complete` có thể là true kể cả lúc lỗi; `naturalWidth` bằng 0 là dấu hiệu không có dữ liệu ảnh khả dụng trong trường hợp này. Cần tạo/sửa URL/tệp ở server và vẫn giữ `alt`, chú thích cùng phần hướng dẫn bằng văn bản HTML.

</details>

## 11. Ghi nhớ và tài liệu tham khảo

- **`img.currentSrc` là thuộc tính quan trọng nhất để kiểm tra ứng viên ảnh đang được chọn**; `img.src` chỉ phản ánh URL của thuộc tính `src`.
- `srcset` liệt kê các ứng viên; `sizes` mô tả slot dự kiến cho ứng viên `w`; `<picture>` cho phép nguồn phụ thuộc `media` và `type`.
- Việc lựa chọn còn phụ thuộc viewport, DPR và quyết định của trình duyệt. **Không suy ra chính xác một tệp chỉ từ tên file, kích thước cửa sổ hoặc DPR.**
- Kết hợp `currentSrc`, trạng thái ảnh và **Network** để phân biệt nguồn đã chọn với tài nguyên đã tải thành công hay được lấy từ cache.
- Giữ `alt` đúng mục đích, nội dung giải thích bằng HTML và kích thước dự trù hợp lý để tài liệu vẫn dùng được khi ảnh tải chậm hoặc lỗi.

Tài liệu tham khảo:

- [HTML Standard — Images: adaptive images](https://html.spec.whatwg.org/multipage/images.html#adaptive-images)
- [HTML Standard — `HTMLImageElement.currentSrc`](https://html.spec.whatwg.org/multipage/embedded-content.html#dom-img-currentsrc)
- [MDN — Responsive images](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Responsive_images)
- [MDN — `HTMLImageElement.currentSrc`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/currentSrc)
