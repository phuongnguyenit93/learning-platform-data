# loading cho iframe và ảnh hưởng của nội dung ngoài trang

Một trang học HTML có thể nhúng video, bản đồ, tài liệu, biểu mẫu hoặc ứng dụng khác bằng `<iframe>`. Cách làm này tiện vì không cần tự xây dựng tất cả tính năng. Tuy nhiên, một iframe thường tạo ra **một ngữ cảnh duyệt riêng**: nội dung nhúng có thể tải HTML, CSS, JavaScript, ảnh, phông chữ, video và gọi nhiều dịch vụ khác. Vì vậy, nếu đặt iframe ở đầu trang hoặc tải đồng loạt nhiều iframe, người dùng có thể gặp tình trạng mạng chậm, bố cục thay đổi, tiêu tốn dữ liệu hoặc rủi ro về quyền riêng tư.

Thuộc tính `loading` trên `<iframe>` cho phép **gợi ý thời điểm trình duyệt bắt đầu tải tài liệu nhúng**. Giá trị `lazy` thường giúp trì hoãn iframe ở xa vùng nhìn thấy; `eager` yêu cầu tải ngay theo cơ chế thông thường. Nhưng lựa chọn này không thay thế cấu trúc HTML có ý nghĩa, kích thước dành sẵn, kiểm soát quyền nhúng và phương án truy cập nội dung nếu tài nguyên ngoài trang gặp lỗi.

Bài học thuộc chương **Nội dung nhúng** của module **WEB_HTML**. Module hướng tới tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, đa phương tiện; đồng thời giúp hiểu quá trình trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi kết nối chậm hoặc gặp lỗi. Trọng tâm bài này là **tối ưu thời điểm tải iframe và đánh giá sự phụ thuộc vào nội dung bên ngoài**.

Sau bài học, bạn có thể:

- Viết `<iframe loading="lazy">` và `<iframe loading="eager">` đúng cú pháp và chọn trường hợp sử dụng.
- Giải thích tại sao iframe có thể làm tăng số yêu cầu mạng, chi phí xử lý, rủi ro theo dõi và độ phụ thuộc vào một hệ thống khác.
- Kết hợp `width`, `height` và CSS `aspect-ratio` để tránh vùng nhúng xuất hiện đột ngột.
- Phân biệt `loading` với quyền truy cập, chính sách `sandbox`, `allow`, `referrerpolicy` và các chính sách nhúng của phía máy chủ.
- Đặt `title` có ý nghĩa, cung cấp liên kết mở nội dung trực tiếp và kiểm tra trải nghiệm bàn phím.
- Dùng Developer Tools để quan sát thời điểm tải, URL, redirect và cách trang hoạt động khi nhúng bị chặn.

## 1. iframe đưa một trang khác vào tài liệu hiện tại

Phần tử `<iframe>` tạo một **ngữ cảnh duyệt lồng nhau** bên trong trang hiện tại. URL ở `src` chỉ tài liệu sẽ được tải và hiển thị trong vùng khung đó.

```html
<main>
  <h1>Hướng dẫn biểu mẫu HTML</h1>
  <p>Quan sát ví dụ tương tác được nhúng bên dưới.</p>

  <iframe
    src="/vi-du/bieu-mau.html"
    title="Ví dụ biểu mẫu HTML có thể tương tác"
    width="800"
    height="450">
  </iframe>
</main>
```

Trong ví dụ, trang cha chứa heading và mô tả; iframe là một phần nội dung riêng. Đường dẫn `/vi-du/bieu-mau.html` là URL minh họa, cần tồn tại trên máy chủ khi triển khai thật.

Điều gì xảy ra ở mức trình duyệt?

1. Trình duyệt nhận HTML của trang cha, phân tích các thẻ và xây dựng DOM.
2. Khi gặp iframe, nó tạo một phần tử iframe trong DOM của trang cha và chuẩn bị một ngữ cảnh duyệt cho tài liệu được nhúng.
3. Tùy `loading`, vị trí iframe và chính sách trình duyệt, yêu cầu tới `src` có thể bắt đầu ngay hoặc được trì hoãn.
4. Nếu tài liệu nhúng được tải, nó có **DOM, stylesheet, script và các tài nguyên phụ thuộc** riêng. Các yêu cầu và công việc xử lý này có thể tốn mạng, CPU, bộ nhớ.
5. Việc mã HTML của iframe có thể được truy cập từ script của trang cha hay không phụ thuộc vào **cùng nguồn (same-origin)** và các chính sách bảo mật, chứ không phụ thuộc vào `loading`.

Một iframe không giống `<img>`: ảnh thường là một tài nguyên media, còn iframe có thể tải **cả một trang web** với nhiều tài nguyên và hành vi.

### 1.1. Nội dung nhúng có thể đến từ đâu?

| Loại nội dung | Ví dụ | Điều cần cân nhắc |
| --- | --- | --- |
| Trang nội bộ cùng origin | `/vi-du/ban-do-dom.html` | Tài nguyên vẫn có thể nặng; trang cha và trang nhúng có thể được tổ chức độc lập. |
| Trình phát video bên ngoài | `https://player.dich-vu.example/embed/bai-1` | Tải script, ảnh poster, media và có thể liên hệ máy chủ bên thứ ba. |
| Bản đồ của nhà cung cấp | URL nhúng do dịch vụ bản đồ cung cấp | Thường có nhiều tài nguyên và tương tác; cần đường xem địa chỉ hoặc hướng dẫn bằng chữ. |
| Biểu mẫu khảo sát bên ngoài | URL widget do đơn vị khảo sát cung cấp | Phải lưu ý quyền riêng tư, dữ liệu gửi đi, bàn phím và cách xử lý lỗi. |
| Báo cáo hoặc bảng điều khiển | URL dashboard cho phép nhúng | Quyền đăng nhập, kích thước, thời điểm cập nhật và chính sách chống nhúng có thể ảnh hưởng. |

Mọi địa chỉ `.example` trong bài chỉ là **tên miền minh họa**, không phải dịch vụ thật đã được kiểm chứng. Không chép URL minh họa vào sản phẩm mà kỳ vọng nội dung xuất hiện.

## 2. Thuộc tính loading: eager và lazy

`loading` là một thuộc tính trên iframe nhận những giá trị chính sau:

```html
<!-- Gợi ý tải ngay theo cơ chế bình thường. -->
<iframe
  src="/vi-du/bai-hoc.html"
  title="Bài học tương tác"
  width="800"
  height="450"
  loading="eager">
</iframe>

<!-- Gợi ý trì hoãn khi iframe đang xa vùng nhìn thấy. -->
<iframe
  src="/vi-du/bai-tap.html"
  title="Bài tập tương tác"
  width="800"
  height="450"
  loading="lazy">
</iframe>
```

- `loading="eager"`: trình duyệt tải tài liệu nhúng theo cách thông thường, không cố ý trì hoãn vì khoảng cách với vùng nhìn thấy theo gợi ý của thuộc tính này. Đây cũng là hành vi mặc định về ý định tải khi không khai báo `loading`.
- `loading="lazy"`: cho phép trình duyệt **hoãn việc tải** iframe nếu nó chưa gần vùng nhìn thấy.
- Trình duyệt quyết định thế nào là “gần” dựa trên nhiều yếu tố như khoảng cách, loại kết nối, chính sách và cấu hình. **Không có mốc pixel cố định để mọi trình duyệt bắt buộc áp dụng**.
- `loading` chỉ thay đổi **chiến lược tải tài liệu nhúng**, không chuyển URL, không giảm kích thước bản thân tài liệu bên ngoài và không hủy các yêu cầu sau khi nội dung đã được tải.
- Các giá trị không hợp lệ không tạo ra chế độ đặc biệt; nên chỉ dùng các giá trị được hỗ trợ và khai báo chính xác chữ.

### 2.1. Khi nào chọn eager?

Ưu tiên eager hoặc bỏ `loading` nếu iframe là nội dung **quan trọng ngay khi mở trang**, ví dụ bản hướng dẫn tương tác nằm trong vùng đầu màn hình và người dùng cần thao tác ngay.

```html
<section aria-labelledby="mo-dau-title">
  <h2 id="mo-dau-title">Bài thực hành trực tiếp</h2>
  <p>Thử nhập dữ liệu vào ví dụ ngay bên dưới.</p>

  <iframe
    src="/vi-du/form-tuc-thoi.html"
    title="Biểu mẫu thực hành cần dùng ngay"
    width="800"
    height="480"
    loading="eager">
  </iframe>
</section>
```

Nếu đặt `lazy` lên nội dung đầu trang, trình duyệt có thể vẫn tải nó khá sớm vì nó đang gần vùng nhìn thấy, nhưng việc này không chắc giúp giảm thời gian chờ. Khi đó lựa chọn cần dựa trên mục tiêu thực tế: nhanh xuất hiện nội dung quan trọng hay giảm chi phí tải ban đầu.

### 2.2. Khi nào chọn lazy?

Lazy thường hữu ích với iframe **ở phía dưới** một bài viết dài: video minh họa bổ sung, bản đồ đặt cuối trang hoặc bộ thực hành chỉ được dùng khi cuộn đến.

```html
<article>
  <h1>HTML và vùng nhập dữ liệu</h1>
  <p>Nội dung hướng dẫn và ví dụ bằng chữ xuất hiện trước.</p>

  <!-- Một số section của bài học nằm ở đây. -->

  <section aria-labelledby="video-bai-hoc">
    <h2 id="video-bai-hoc">Video minh họa</h2>
    <p>Video là tài liệu bổ sung sau phần giải thích bằng chữ.</p>

    <iframe
      src="https://player.dich-vu.example/embed/html-forms"
      title="Video minh họa cách tạo nhãn cho biểu mẫu"
      width="960"
      height="540"
      loading="lazy"
      referrerpolicy="strict-origin-when-cross-origin">
    </iframe>

    <p>
      <a href="/tai-lieu/html-forms-transcript.html">
        Đọc bản chép lời và mô tả thao tác
      </a>
    </p>
  </section>
</article>
```

Khi iframe còn xa vùng nhìn thấy, trình duyệt có thể chưa tải trang video bên ngoài; nội dung HTML chính vẫn được đọc và định vị. Khi người dùng cuộn lại gần, browser có thể bắt đầu tải tài nguyên nhúng.

**Không coi lazy là bảo đảm “chỉ tải khi người dùng nhấp”.** Iframe có thể được tải **trước khi nó thực sự xuất hiện** để tránh cảm giác chờ. Nếu muốn tải một dịch vụ bên thứ ba **chỉ sau một hành động rõ ràng** nhằm giảm dữ liệu gửi đi hoặc phục vụ lựa chọn quyền riêng tư, cần thiết kế một luồng thay thế bằng liên kết hoặc nút có chủ đích; lazy tự nó không cung cấp cơ chế đồng ý.

### 2.3. Lazy có hoạt động khi JavaScript bị tắt không?

Ở một số trình duyệt, việc hoãn tải iframe theo thuộc tính `loading="lazy"` được áp dụng **chỉ khi scripting được bật**, nhằm hạn chế cách dùng vị trí/tải iframe để theo dõi hành vi cuộn. Do đó, khi JavaScript bị vô hiệu hóa, iframe có thể được tải theo cơ chế thông thường thay vì trì hoãn.

Đây là một lý do khác để **không dùng lazy như biện pháp bảo vệ quyền riêng tư chắc chắn**. Hãy kiểm tra trên các trình duyệt mục tiêu, và áp dụng cơ chế cho phép người dùng quyết định trước khi tạo iframe nếu sản phẩm yêu cầu đồng ý rõ ràng.

## 3. Thời điểm tải iframe và thời gian hoàn tất của trang cha

Một iframe eager thường được xử lý trong quá trình tải trang. Với iframe lazy, trình duyệt có thể **trì hoãn yêu cầu tài liệu nhúng** và không để iframe chưa tải làm chậm sự kiện `load` của trang cha theo cách iframe eager có thể làm.

Tuy nhiên, cần phân biệt ba mốc:

1. **HTML chính có thể đọc được:** heading, đoạn văn, liên kết và nội dung có sẵn trong trang cha đã được phân tích và hiển thị phù hợp.
2. **Sự kiện `load` của tài liệu cha:** phụ thuộc những tài nguyên được tính vào quá trình tải ban đầu, không đồng nghĩa người dùng đã xem hết nội dung.
3. **Iframe lazy tải và phát hoạt động:** có thể xảy ra muộn hơn, khi iframe gần vùng nhìn thấy hoặc browser quyết định bắt đầu tải.

Ví dụ:

```html
<p>Đọc hướng dẫn trước khi mở công cụ minh họa.</p>

<iframe
  id="vi-du-ngoai"
  src="https://widget.dich-vu.example/demo"
  title="Công cụ minh họa HTML"
  width="800"
  height="450"
  loading="lazy">
</iframe>
```

Nếu trang cha đã phát sự kiện `load`, **không nên suy ra rằng widget trong iframe đã tải đầy đủ hoặc đã sử dụng được**. Việc widget hiển thị còn phụ thuộc mạng, máy chủ bên ngoài và các công việc JavaScript của chính widget.

### 3.1. Gắn listener load không chứng minh thành công

```javascript
const khung = document.querySelector("#vi-du-ngoai");

khung?.addEventListener("load", () => {
  console.log("Iframe đã phát sự kiện load.");
});
```

Sự kiện `load` ở iframe **không phải bộ xác nhận chắc chắn rằng nội dung bên trong hiển thị thành công hoặc người dùng có thể tương tác**. Trình duyệt có thể phát `load` ngay cả khi việc tải tài liệu gặp lỗi, và nội dung nhúng cũng có thể tải thêm dữ liệu sau sự kiện này. Sự kiện `error` của iframe không được triển khai như cơ chế báo lỗi mạng đáng tin cậy cho trang cha.

Vì vậy, nếu cần kiểm tra tính sẵn sàng của một ứng dụng nhúng do chính bạn kiểm soát, hãy thiết kế **giao thức báo trạng thái rõ ràng** qua `postMessage` hoặc cơ chế phù hợp, và luôn xác minh nguồn thông điệp. Với dịch vụ bên ngoài không có giao thức đó, nên dùng liên kết dự phòng, chỉ dẫn và kiểm thử thực tế; không báo “Đã tải thành công” chỉ vì iframe có sự kiện load.

## 4. Đặt chỗ trước: width, height và aspect-ratio

Lazy loading có thể khiến nội dung nhúng xuất hiện sau khi phần lớn văn bản đã được đọc. Nếu trang **không dành không gian** cho iframe từ đầu, người dùng có thể thấy một khối lớn đẩy đoạn văn, nút hoặc biểu mẫu xuống dưới khi tải hoặc khi CSS cập nhật kích thước.

Cặp thuộc tính `width` và `height` cho iframe cung cấp kích thước trình bày ban đầu bằng pixel CSS:

```html
<iframe
  src="/vi-du/so-do-dom.html"
  title="Sơ đồ DOM tương tác"
  loading="lazy"
  width="960"
  height="540">
</iframe>
```

Tỷ lệ dự định là 960:540, tương đương 16:9. Để giao diện co được trên màn hình hẹp, kết hợp CSS có chủ đích:

```css
.khung-video {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  height: auto;
  border: 0;
}
```

Tuy nhiên, để có chiều cao **theo tỷ lệ ổn định** trên nhiều viewport, cách rõ ràng hơn là đặt một **vùng chứa có tỷ lệ đã biết**, rồi cho iframe lấp đầy vùng:

```html
<div class="khung-nhung">
  <iframe
    src="/vi-du/so-do-dom.html"
    title="Sơ đồ DOM tương tác"
    width="960"
    height="540"
    loading="lazy">
  </iframe>
</div>
```

```css
.khung-nhung {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
}

.khung-nhung iframe {
  display: block;
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  border: 0;
}
```

Ở đây vùng `.khung-nhung` giữ tỷ lệ 16:9 theo chiều rộng có sẵn; iframe lấp đầy vùng đó. Kích thước iframe do CSS quyết định, không phụ thuộc vào thời điểm nội dung bên trong tải. Các thuộc tính `width`/`height` trong HTML còn cung cấp kích thước dự phòng khi CSS không hoạt động.

**Điều cần phân biệt:** Không thể chỉ đặt `width="960" height="540"` rồi mặc định mọi iframe sẽ co theo tỷ lệ 16:9 trên điện thoại. Iframe là phần tử được thay thế có kích thước bố cục; cần CSS responsive phù hợp. `aspect-ratio` giúp định nghĩa tỷ lệ của hộp, nhưng khi đồng thời đặt `width` và `height` cố định bằng CSS, tỷ lệ có thể không còn điều khiển kích thước như mong muốn. Mẫu vùng chứa tránh nhầm lẫn đó.

### 4.1. Đo phần không gian cần dành

Nếu vùng nhúng rộng **360 CSS px** và tỷ lệ là 16:9, chiều cao dự trù:

```text
Chiều cao = chiều rộng × (9 / 16)
          = 360 × 9 / 16
          = 202,5 CSS px
```

Ở viewport khác, vùng rộng 640 CSS px tương ứng chiều cao 360 CSS px. Con số trên là **kích thước hộp hiển thị**, không phải kích thước tệp video hoặc số pixel của trang nhúng.

Nếu widget thực sự cần vùng cao hơn 16:9 để không bị cuộn bên trong, phải chọn tỷ lệ hoặc chiều cao phù hợp **với nội dung thật**. Đừng ép mọi iframe thành 16:9: bản đồ, biểu mẫu, tài liệu đọc và widget trò chuyện có thể cần tỷ lệ rất khác nhau.

### 4.2. Layout shift và CLS

**Layout shift** xảy ra khi vị trí phần tử đang hiển thị thay đổi ngoài ý muốn. **Cumulative Layout Shift (CLS)** là chỉ số đánh giá mức dịch chuyển bố cục không mong muốn trong một trải nghiệm trang. Một iframe ban đầu có chiều cao nhỏ rồi sau đó được script tăng thành 600 pixel có thể đẩy nội dung phía dưới, làm phát sinh dịch chuyển.

Nhưng chỉ thêm `loading="lazy"` **không tự khắc phục CLS**. Cần dành không gian bằng kích thước hoặc khung tỷ lệ ổn định, đồng thời tránh để dịch vụ bên ngoài tự ý thay đổi kích thước vùng nhúng mà không kiểm soát bố cục.

Không thể kết luận CLS bằng 0 chỉ vì iframe đã có kích thước: phông chữ, hình ảnh, quảng cáo, thông báo hoặc các thay đổi khác trong trang cũng có thể làm dịch chuyển nội dung. Hãy đo trong môi trường thử nghiệm thực tế.

## 5. Ảnh hưởng hiệu năng của nội dung ngoài trang

Một iframe bên thứ ba có thể tải **rất nhiều tài nguyên** và thực hiện công việc riêng. Dù chỉ nhìn thấy một khung 400 × 300 pixel, bên trong vẫn có thể là một ứng dụng khá lớn.

Những chi phí có thể gặp:

| Chi phí | Ví dụ | Tác động tiềm năng |
| --- | --- | --- |
| Kết nối và yêu cầu HTTP | HTML nhúng, stylesheet, JavaScript, ảnh, API | Tăng số kết nối/yêu cầu, chậm khi mạng yếu. |
| CPU và luồng chính | Phân tích script, tính layout, xử lý sự kiện | Tác động tới độ phản hồi tương tác và pin thiết bị. |
| Bộ nhớ | DOM phụ, ảnh giải mã, bộ đệm video/bản đồ | Tăng mức dùng RAM, đặc biệt trên điện thoại. |
| Băng thông | Video, ảnh bản đồ, phông chữ, quảng cáo | Tốn dữ liệu của người dùng. |
| Độ ổn định | Máy chủ bên ngoài lỗi, API chậm, script bị chặn | Widget trống hoặc không dùng được dù HTML cha ổn. |
| Quyền riêng tư | Yêu cầu tới nhiều domain phụ, lưu trữ hoặc bộ nhận dạng | Có thể lộ thông tin mạng/thiết bị và chịu chính sách bên thứ ba. |

Hiệu quả của `loading="lazy"` là **có thể chuyển một phần chi phí tải xuống thời điểm muộn hơn**, khi người dùng có khả năng cần iframe. Nó **không làm trang nhúng nhẹ hơn** khi đã được tải.

### 5.1. So sánh ba lựa chọn

| Phương án | Khi nào phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Iframe eager | Nội dung phải có mặt ở đầu trang và quan trọng ngay | Có thể làm tăng tài nguyên khởi đầu. |
| Iframe lazy | Nội dung ở dưới trang, người dùng có thể không cuộn đến | Có thể có độ trễ khi đến gần nội dung; không phải sự đồng ý quyền riêng tư. |
| Ảnh xem trước + liên kết/nút để mở | Widget rất nặng hoặc cần người dùng quyết định trước khi kết nối bên thứ ba | Cần thiết kế hoạt động kích hoạt rõ ràng, bàn phím và phương án mở trực tiếp. |

Nếu nội dung **chỉ là một địa chỉ, trích dẫn, đoạn mã hoặc bảng dữ liệu**, nhiều khi không cần iframe. Viết nội dung bằng HTML thông thường sẽ nhẹ hơn, dễ truy cập hơn và ít phụ thuộc hơn.

### 5.2. Ví dụ giảm phụ thuộc bằng liên kết và hình xem trước

Thay vì tải bản đồ tương tác ngay cả khi người dùng chỉ cần địa chỉ:

```html
<section aria-labelledby="dia-diem-title">
  <h2 id="dia-diem-title">Địa điểm học thực hành</h2>
  <address>12 Đường Ví Dụ, Thành phố Minh Họa</address>
  <p>
    <a href="https://ban-do.dich-vu.example/?q=12-duong-vi-du">
      Mở địa điểm trong dịch vụ bản đồ
    </a>
  </p>
</section>
```

Ví dụ này không gửi yêu cầu tới dịch vụ bản đồ **chỉ vì HTML cha được tải**; yêu cầu tới đó xảy ra khi người dùng chủ động mở liên kết. Địa chỉ và tên liên kết vẫn đọc được khi JavaScript bị tắt.

Các địa chỉ ở đây hoàn toàn giả định. Trong sản phẩm thật, dùng địa chỉ và URL hợp lệ; nếu hiển thị ảnh xem trước, ảnh phải có văn bản thay thế phù hợp và không được dùng để thay thế chỉ dẫn địa điểm bằng chữ.

## 6. Quyền riêng tư: lazy khác với chặn kết nối bên thứ ba

Khi tài liệu nhúng đến từ origin bên ngoài, yêu cầu mạng có thể tiết lộ cho nhà cung cấp **địa chỉ IP**, các thông tin trong yêu cầu HTTP và thông tin trình duyệt tùy chính sách. Iframe cũng có thể tải thêm script hoặc tài nguyên từ các domain khác, dùng cookie/lưu trữ nếu được phép, hoặc thực hiện phân tích hành vi theo chính sách áp dụng.

`loading="lazy"` có thể **giảm số lần kết nối sớm** tới nội dung ở xa vùng nhìn thấy; nó không có nghĩa là nhà cung cấp bên ngoài sẽ không nhận dữ liệu. Iframe có thể bắt đầu tải trước lúc xuất hiện thực tế, và việc người dùng cuộn trang có thể làm nó tải.

### 6.1. referrerpolicy điều chỉnh dữ liệu Referer

`referrerpolicy` giúp lựa chọn lượng thông tin URL trang cha được gửi trong header `Referer` khi iframe tải:

```html
<iframe
  src="https://widget.dich-vu.example/embed"
  title="Bảng thực hành tương tác"
  width="800"
  height="450"
  loading="lazy"
  referrerpolicy="no-referrer">
</iframe>
```

Trong ví dụ, `referrerpolicy="no-referrer"` yêu cầu không gửi header Referer cho yêu cầu iframe. Có thể dùng các chính sách khác như `strict-origin-when-cross-origin`, tùy nhu cầu ứng dụng.

Điều này **không ẩn địa chỉ IP**, không ngăn các kết nối phụ và không thay cơ chế đồng ý xử lý dữ liệu cá nhân khi cần. Referrer policy cũng không tự cho phép iframe được nhúng nếu máy chủ bên ngoài chặn nhúng.

### 6.2. Nếu cần người dùng chủ động kích hoạt

Với nội dung nhúng đòi hỏi người dùng đồng ý trước khi kết nối, một thiết kế HTML đơn giản, vững chắc là **không đặt iframe trong trang ban đầu**, mà cung cấp liên kết mở dịch vụ sau khi người dùng chọn:

```html
<section aria-labelledby="ban-do-title">
  <h2 id="ban-do-title">Bản đồ địa điểm</h2>
  <p>
    Nội dung bản đồ do một dịch vụ bên ngoài cung cấp.
    Khi mở bản đồ, trình duyệt của bạn sẽ kết nối đến dịch vụ đó.
  </p>
  <a href="https://ban-do.dich-vu.example/vi-tri"
     rel="noopener"
     target="_blank">
    Mở bản đồ ở tab mới
  </a>
</section>
```

Một giao diện nâng cao có thể đưa nút "Tải bản đồ tương tác" và chỉ tạo iframe **sau sự kiện kích hoạt trực tiếp**, với thông báo rõ về dịch vụ. Khi đó phải bảo đảm nút hoạt động với bàn phím, có tên rõ ràng, quản lý focus thích hợp và có liên kết dự phòng; không cần triển khai phức tạp nếu một liên kết thông thường đã đáp ứng nhu cầu.

### 6.3. Có thể dùng iframe lazy để tuân thủ mọi quy định cookie?

**Không.** Lazy là gợi ý về thời điểm tải, không phải công cụ quản lý đồng ý hay thay thế chính sách quyền riêng tư. Quy định liên quan tới cookie/dữ liệu tùy quốc gia và loại dịch vụ. Nhóm phát triển cần tự đánh giá luồng xử lý dữ liệu, thông báo và cơ chế lựa chọn phù hợp, thay vì xem `loading` như bằng chứng đã tuân thủ.

## 7. Ranh giới bảo mật của iframe

Nội dung nhúng có thể là tài liệu do bên khác kiểm soát. Vì vậy, cùng với tối ưu tải, cần hiểu những cơ chế bảo vệ.

### 7.1. Same-origin policy

Hai tài liệu cùng origin khi có cùng **scheme, hostname và port**. Ví dụ:

- Trang cha `https://hoc-html.example/lesson`.
- Iframe `https://hoc-html.example/demo` → thường cùng origin nếu cổng tương ứng.
- Iframe `https://player.hoc-html.example/embed` → khác origin vì hostname khác.
- Iframe `http://hoc-html.example/demo` → khác origin vì giao thức khác.

Với iframe khác origin, JavaScript của trang cha **không được tùy ý đọc DOM hoặc cookie bên trong iframe**. Đây là hạn chế bảo mật thiết yếu. `loading="eager"` hay `loading="lazy"` không thay đổi ranh giới này.

Nếu cần giao tiếp giữa hai tài liệu khác origin mà cả hai bên đều hỗ trợ, có thể dùng `window.postMessage()` kèm xác minh `origin` và nguồn thông điệp. Không sử dụng `'*'` làm `targetOrigin` khi đã biết origin đích và thông điệp chứa dữ liệu nhạy cảm.

Ví dụ tối giản trang cha **chỉ nhận một thông điệp trạng thái không nhạy cảm** từ iframe đã tin cậy:

```javascript
const expectedOrigin = "https://widget.dich-vu.example";
const frame = document.querySelector("#widget-hoc-tap");

window.addEventListener("message", (event) => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== frame?.contentWindow) return;
  if (event.data?.type !== "widget-ready") return;

  console.log("Widget đã tự báo sẵn sàng.");
});
```

Mã này chỉ có ý nghĩa khi **widget thật sự triển khai giao thức gửi `widget-ready`**. Không sử dụng sự kiện hay thông điệp từ origin không tin cậy để đưa nội dung HTML chưa lọc vào trang cha.

### 7.2. sandbox hạn chế quyền của trang nhúng

Thuộc tính `sandbox` giúp áp một tập hạn chế lên ngữ cảnh iframe:

```html
<iframe
  src="/vi-du/noi-dung-tinh.html"
  title="Nội dung minh họa chỉ đọc"
  width="800"
  height="450"
  sandbox
  loading="lazy">
</iframe>
```

Khi `sandbox` có mặt **không kèm token cho phép**, nó bật một tập hạn chế khá nghiêm ngặt, chẳng hạn về script, form, điều hướng và quyền origin. Nhưng tính năng trong iframe có thể bị vô hiệu hóa; cần kiểm thử vì nhiều widget bên thứ ba không hoạt động được với sandbox chặt.

Có thể cấp lại **một số** quyền khi thật sự cần:

```html
<iframe
  src="https://widget.dich-vu.example/demo"
  title="Widget thực hành có script"
  width="800"
  height="450"
  loading="lazy"
  sandbox="allow-scripts allow-forms"
  referrerpolicy="no-referrer">
</iframe>
```

Các token `allow-scripts`, `allow-forms`, `allow-popups`, `allow-same-origin` và những token khác có ý nghĩa riêng. Nguyên tắc chung là **chỉ cấp quyền cần thiết**. `allow-same-origin` không có nghĩa là cho phép mọi origin; nó thay đổi việc áp origin đặc biệt của sandbox. Đặc biệt, việc kết hợp `allow-scripts` và `allow-same-origin` cho **nội dung cùng origin mà bạn không tin cậy** có thể làm suy yếu đáng kể hiệu quả sandbox, vì nội dung đó có thể tương tác để loại bỏ hạn chế và tải lại trong một số trường hợp. Không sao chép tổ hợp token này mà không đánh giá rủi ro.

`sandbox` không làm giảm kích thước video, không bảo đảm widget hoạt động và không thay thế việc xem xét nguồn nhúng.

### 7.3. allow cấp quyền cho các tính năng được kiểm soát

Một số nội dung nhúng cần các tính năng như fullscreen, microphone hoặc camera. Thuộc tính `allow` khai báo chính sách quyền tính năng cho iframe ở những trình duyệt hỗ trợ:

```html
<iframe
  src="https://player.dich-vu.example/embed/bai-1"
  title="Video bài học HTML"
  width="960"
  height="540"
  loading="lazy"
  allow="fullscreen">
</iframe>
```

`allow="fullscreen"` cho phép yêu cầu tính năng fullscreen theo chính sách áp dụng. Nó **không đồng nghĩa tự động phóng to iframe**, và quyền thực tế có thể còn phụ thuộc người dùng, sandbox, iframe cha hoặc chính sách của trang.

Không tự tiện cấp `camera`, `microphone`, `geolocation` cho iframe chỉ vì một template ví dụ dùng chúng. Nếu dịch vụ đòi hỏi quyền nhạy cảm, phải có lý do sản phẩm, thông báo phù hợp và kiểm tra riêng.

### 7.4. Chính sách của trang cha và máy chủ được nhúng

Các cơ chế khác nhau cần được phân biệt:

| Cơ chế | Bên kiểm soát | Vai trò |
| --- | --- | --- |
| `loading` trên iframe | Trang cha | Gợi ý thời điểm tải iframe. |
| `sandbox` trên iframe | Trang cha | Áp hạn chế lên tài liệu nhúng. |
| `allow` trên iframe | Trang cha | Khai báo quyền tính năng cho iframe. |
| `referrerpolicy` | Trang cha | Điều chỉnh dữ liệu Referer cho yêu cầu iframe. |
| CSP `frame-src` | Chính sách của trang cha | Giới hạn các nguồn mà trang cha được phép nhúng. |
| CSP `frame-ancestors` | Máy chủ của trang được nhúng | Quy định những nguồn nào được phép nhúng tài liệu đó. |
| `X-Frame-Options` | Máy chủ của trang được nhúng | Cơ chế cũ để hạn chế tài liệu bị nhúng trong khung. |

Nếu bên cung cấp nội dung trả chính sách **không cho phép nhúng**, thay `loading` từ lazy sang eager **không giải quyết được lỗi**. Cần dùng URL hoặc cách tích hợp chính thức cho phép nhúng, hoặc cung cấp liên kết tới tài liệu gốc. Không hướng dẫn người dùng tắt cơ chế bảo mật trình duyệt để ép nhúng.

## 8. Khả năng tiếp cận: title, thứ tự đọc và nội dung thay thế

Iframe tạo một ngữ cảnh duyệt bổ sung. Người dùng công nghệ hỗ trợ cần biết **khung này chứa gì** trước khi quyết định đi vào bên trong.

### 8.1. Luôn đặt title có ý nghĩa cho iframe chứa nội dung

```html
<iframe
  src="/vi-du/cau-truc-dom.html"
  title="Mô phỏng tương tác cây DOM của trang HTML"
  width="800"
  height="450"
  loading="lazy">
</iframe>
```

`title` là tên của iframe mà công nghệ hỗ trợ có thể công bố. Tránh các tên chung như "iframe", "widget" hoặc "nội dung nhúng". Nếu có hai iframe cùng một trang, mỗi khung cần tên giúp phân biệt:

```html
<iframe src="/vi-du/dau-vao.html"
        title="Ví dụ nhập dữ liệu và nhãn biểu mẫu"
        width="640" height="360" loading="lazy"></iframe>

<iframe src="/vi-du/ket-qua.html"
        title="Ví dụ hiển thị kết quả của biểu mẫu"
        width="640" height="360" loading="lazy"></iframe>
```

`title` **không phải chú thích hiển thị**. Nếu người dùng nhìn trang cũng cần hướng dẫn, đặt heading, đoạn văn hoặc `<figcaption>` khi dùng figure phù hợp.

### 8.2. Nội dung bên ngoài iframe phải có ích ngay cả khi nó lỗi

```html
<section aria-labelledby="ban-do-khu-vuc">
  <h2 id="ban-do-khu-vuc">Địa điểm học</h2>
  <p>Địa chỉ: 12 Đường Ví Dụ, Thành phố Minh Họa.</p>

  <iframe
    src="https://ban-do.dich-vu.example/embed/vi-tri"
    title="Bản đồ minh họa địa điểm học"
    width="800"
    height="500"
    loading="lazy">
  </iframe>

  <p>
    <a href="https://ban-do.dich-vu.example/vi-tri">
      Mở bản đồ trực tiếp
    </a>
  </p>
</section>
```

Nếu tài nguyên iframe lỗi, phần **địa chỉ bằng chữ** và **liên kết trực tiếp** vẫn ở trang cha. Nếu người dùng chỉ cần địa chỉ, họ không phải đợi widget. Nếu họ cần chỉ dẫn đường đi, có thể mở dịch vụ gốc, miễn dịch vụ đó còn hoạt động và cho phép truy cập.

Đừng đặt phương án dự phòng thiết yếu **chỉ** bên trong thẻ iframe và mong nó hiển thị khi tài liệu nhúng trả 404. Nội dung con trong iframe chủ yếu dành cho trường hợp trình duyệt không hỗ trợ phần tử iframe; với trình duyệt hiện đại có hỗ trợ iframe nhưng URL lỗi hoặc bị CSP chặn, văn bản đó **không phải cơ chế hiển thị lỗi đáng tin cậy**.

### 8.3. Thứ tự bàn phím và nội dung tương tác

Người dùng có thể Tab vào các điều khiển bên trong iframe nếu chúng được triển khai đúng. Nhưng từ góc nhìn trang cha, focus có thể **chuyển vào một ngữ cảnh duyệt khác**:

- Giữ thứ tự iframe hợp lý trong DOM và đặt nó gần đoạn văn giới thiệu.
- Kiểm tra Tab/Shift+Tab có thể vào và ra khỏi vùng nhúng, không bị kẹt focus.
- Không dùng CSS `order` để làm thứ tự nhìn thấy khác hẳn thứ tự DOM.
- Nếu bên ngoài có một nút kích hoạt tạo iframe, cần quản lý focus và cung cấp thông báo rõ ràng về nội dung mới xuất hiện.
- Không gắn `tabindex` dương chỉ để ép thứ tự focus.

Việc gắn `loading="lazy"` không làm cho các điều khiển **bên trong** widget trở nên dễ tiếp cận. Nếu widget của bên thứ ba có lỗi bàn phím, thiếu nhãn hoặc tương phản kém, trang cha không thể khắc phục hoàn toàn chỉ bằng HTML ở ngoài; cần chọn nhà cung cấp phù hợp hoặc tạo phương án thay thế.

## 9. Mẫu trang đầy đủ: nội dung trước, iframe ở cuối bài

Ví dụ sau mô phỏng một bài học có **nội dung chính hoàn toàn bằng HTML**, một iframe nội bộ và một iframe bên ngoài ở cuối trang. Kích thước cả hai được dành trước, iframe bên ngoài lazy-load, có title và đường thay thế.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Học HTML và xem ví dụ tương tác bằng iframe.">
  <title>HTML và nội dung nhúng – Bài thực hành</title>
  <style>
    body {
      max-width: 58rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.55;
    }

    .khung-nhung {
      position: relative;
      width: 100%;
      aspect-ratio: 16 / 9;
      margin: 1rem 0;
      background: #f1f4f6;
    }

    .khung-nhung iframe {
      position: absolute;
      inset: 0;
      display: block;
      width: 100%;
      height: 100%;
      border: 1px solid #889;
      box-sizing: border-box;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Bỏ qua điều hướng, đến nội dung chính</a>

  <header>
    <p>Học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Danh sách bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Nội dung nhúng trong HTML</h1>
    <p>
      Iframe cho phép xem một tài liệu khác trong trang.
      Nhưng nội dung thiết yếu của bài học vẫn là văn bản HTML.
    </p>

    <section aria-labelledby="muc-tieu">
      <h2 id="muc-tieu">Mục tiêu học tập</h2>
      <ul>
        <li>Hiểu iframe tạo ngữ cảnh duyệt lồng nhau.</li>
        <li>Chọn eager hoặc lazy theo vị trí và nhu cầu.</li>
        <li>Biết cách cung cấp đường mở nội dung dự phòng.</li>
      </ul>
    </section>

    <section aria-labelledby="vi-du-noi-bo">
      <h2 id="vi-du-noi-bo">Ví dụ nội bộ cần xem ngay</h2>
      <p>Khung đầu tiên mô tả cấu trúc cây DOM.</p>

      <div class="khung-nhung">
        <iframe
          src="/vi-du/dom.html"
          title="Ví dụ trực quan cây DOM"
          width="960"
          height="540"
          loading="eager"
          sandbox="allow-scripts">
        </iframe>
      </div>

      <p>
        <a href="/vi-du/dom.html">
          Mở ví dụ cây DOM trên trang riêng
        </a>
      </p>
    </section>

    <section aria-labelledby="video-bo-sung">
      <h2 id="video-bo-sung">Video bổ sung từ dịch vụ ngoài</h2>
      <p>
        Nội dung dưới đây do nhà cung cấp ngoài trang phục vụ
        và có thể cần kết nối mạng riêng.
      </p>

      <div class="khung-nhung">
        <iframe
          src="https://player.dich-vu.example/embed/html-intro"
          title="Video bổ sung: giới thiệu HTML ngữ nghĩa"
          width="960"
          height="540"
          loading="lazy"
          referrerpolicy="no-referrer"
          allow="fullscreen">
        </iframe>
      </div>

      <p>
        <a href="/tai-lieu/html-intro-transcript.html">
          Đọc bản chép lời và mô tả hình ảnh video
        </a>
      </p>
      <p>
        <a href="https://player.dich-vu.example/watch/html-intro">
          Mở video trên trang nhà cung cấp
        </a>
      </p>
    </section>
  </main>
</body>
</html>
```

Nhận xét:

1. `<h1>`, các `<h2>`, danh sách và liên kết có mặt trong HTML ngay từ đầu.
2. Khung đầu trang dùng `eager` vì người học được yêu cầu xem sớm; khung ở cuối dùng `lazy`.
3. Vùng `.khung-nhung` dành sẵn tỷ lệ 16:9 trước khi iframe thực sự tải.
4. `title` mô tả riêng từng khung để người dùng công nghệ hỗ trợ phân biệt.
5. `referrerpolicy` và `allow` là các lựa chọn chính sách độc lập với `loading`.
6. Iframe nội bộ có `sandbox="allow-scripts"`; **giới hạn này có thể khiến ứng dụng nội bộ không hoạt động** nếu ứng dụng cần cookie, quyền cùng nguồn, biểu mẫu hoặc quyền khác. Ví dụ chỉ minh họa sự cần thiết phải kiểm thử và cấp quyền tối thiểu.
7. Các đường dẫn `/vi-du/dom.html`, bản chép lời và các URL bên ngoài chỉ là ví dụ. Muốn dùng thật, cần cung cấp tài nguyên đúng, kiểm tra chính sách của bên nhúng và bảo đảm đường liên kết thay thế hoạt động.
8. Khi CSS bị tắt, kích thước HTML của iframe vẫn có tác dụng dự phòng, dù iframe có thể rộng hơn màn hình nhỏ. Khi JavaScript bị tắt, nội dung chữ, tiêu đề và các liên kết của trang cha vẫn đọc và kích hoạt được.

## 10. Phương án không nhúng và kích hoạt theo yêu cầu

Một số widget **không cần hiện trực tiếp** để người dùng hoàn thành mục tiêu. Ví dụ một bài viết chỉ cần hướng dẫn đọc tài liệu ngoài trang: liên kết thường là lựa chọn đủ tốt và bền vững hơn iframe.

### 10.1. Ưu tiên HTML và liên kết thông thường nếu có thể

```html
<section aria-labelledby="tai-lieu-bo-sung">
  <h2 id="tai-lieu-bo-sung">Tài liệu bổ sung</h2>
  <p>
    Tìm hiểu thêm về cấu trúc DOM trong hướng dẫn
    do đơn vị khác cung cấp.
  </p>
  <a href="https://tai-lieu.dich-vu.example/dom"
     rel="noopener">
    Đọc tài liệu DOM trên website nhà cung cấp
  </a>
</section>
```

Không có iframe nên khi người dùng chỉ đọc trang hiện tại, trình duyệt không cần tải toàn bộ website tài liệu ngoài đó chỉ để hiển thị trước.

### 10.2. Tạo iframe sau khi người dùng chủ động nhấn nút

Nếu sản phẩm cần hiển thị widget tại chỗ **nhưng chỉ sau khi người dùng chủ động yêu cầu**, có thể dùng JavaScript để tạo iframe. Quan trọng: **HTML nền vẫn phải có liên kết tới nguồn**, để khi script lỗi, người dùng vẫn truy cập được tài liệu trực tiếp.

```html
<section aria-labelledby="so-do-truc-tuyen">
  <h2 id="so-do-truc-tuyen">Công cụ sơ đồ trực tuyến</h2>
  <p>
    Công cụ do một website ngoài trang cung cấp.
    Chỉ kết nối khi bạn chọn mở nội dung.
  </p>

  <button id="mo-cong-cu" type="button">
    Tải công cụ sơ đồ trong trang này
  </button>

  <div id="vung-cong-cu"></div>

  <p>
    <a href="https://widget.dich-vu.example/dom">
      Mở công cụ sơ đồ tại website nhà cung cấp
    </a>
  </p>
</section>
```

```javascript
const nutMo = document.querySelector("#mo-cong-cu");
const vung = document.querySelector("#vung-cong-cu");

nutMo?.addEventListener("click", () => {
  if (!vung || vung.querySelector("iframe")) return;

  const frame = document.createElement("iframe");
  frame.src = "https://widget.dich-vu.example/dom";
  frame.title = "Công cụ sơ đồ DOM tương tác";
  frame.width = "800";
  frame.height = "450";
  frame.loading = "eager";
  frame.referrerPolicy = "no-referrer";

  vung.append(frame);
  nutMo.disabled = true;
});
```

Ở ví dụ này, yêu cầu đến bên thứ ba **không bắt đầu từ một iframe trong HTML ban đầu**; iframe chỉ được tạo khi người dùng bấm nút, miễn không có tài nguyên khác đã kết nối tới dịch vụ đó. Tuy nhiên, mẫu cần được hoàn thiện thêm nếu đưa vào sản phẩm: vùng hiển thị nên có CSS responsive, cần thông báo trạng thái cho người dùng công nghệ hỗ trợ, xử lý trường hợp nhúng bị chặn và duy trì focus hợp lý. Nút không nên bị vô hiệu hóa vĩnh viễn khi widget gặp lỗi mà không có cách thử lại. Liên kết dự phòng bên ngoài vẫn cần giữ.

Đừng dùng mã JavaScript phức tạp chỉ để tạo một iframe vốn có thể hoạt động tốt bằng HTML `loading="lazy"`. Hãy chọn thiết kế theo mục tiêu thực tế: **tối ưu tải**, **quyền chủ động của người dùng** hay **trải nghiệm thực hành**.

## 11. Kiểm tra iframe bằng Developer Tools

Đánh giá iframe đòi hỏi kiểm tra **cả trang cha và tài nguyên nhúng**.

### 11.1. Kế hoạch kiểm tra

1. **Xác minh HTML:** kiểm tra `src`, `title`, `loading`, kích thước và chính sách `sandbox`/`allow`/`referrerpolicy`. Bảo đảm URL thực tồn tại.
2. **Mạng chậm:** bật giả lập tốc độ mạng chậm trong Network và tải lại trang ở đầu trang. Xem các iframe eager/lazy có bắt đầu yêu cầu khác thời điểm không.
3. **Cuộn gần iframe lazy:** quan sát Network khi cuộn dần; iframe có thể được yêu cầu trước khi xuất hiện hoàn toàn. Không áp một ngưỡng pixel giả định cho mọi trình duyệt.
4. **Kiểm tra tài nguyên con:** xét số request, dung lượng, script, ảnh và các kết nối phụ mà tài liệu ngoài trang tạo ra.
5. **Đo hiệu năng:** dùng Performance hoặc công cụ Web Vitals khi có hỗ trợ; xem thời gian tải, các tác vụ dài và layout shift gần iframe.
6. **Thử lỗi:** chặn URL iframe, dùng URL không tồn tại, thử điều kiện offline hoặc CSP không cho phép nhúng. Xem HTML cha còn tiêu đề, liên kết trực tiếp và nội dung thay thế không.
7. **Thử chế độ tắt JavaScript:** quan sát hành vi lazy vì một số trình duyệt thay đổi cách trì hoãn khi scripting tắt. Dù iframe tải hay không, liên kết dự phòng vẫn phải có.
8. **Bàn phím và trình đọc màn hình:** Tab vào/ra iframe, đánh giá title có thể hiểu, kiểm tra điều khiển của dịch vụ nhúng và liên kết thay thế.
9. **Kiểm tra sandbox/chính sách:** thử các token tối thiểu cần thiết; đọc thông báo Console về `frame-ancestors`, `X-Frame-Options`, `frame-src` hoặc Permissions Policy.
10. **Thử màn hình hẹp:** kiểm tra iframe không tràn khung hoặc che nút, không có xê dịch lớn khi tải xong.

### 11.2. Ma trận kiểm thử tối thiểu

| Ca thử | Điều kiện | Kỳ vọng cần kiểm chứng |
| --- | --- | --- |
| A | Iframe đầu trang dùng `eager` | Tài liệu quan trọng bắt đầu được tải sớm trong môi trường hỗ trợ. |
| B | Iframe cuối trang dùng `lazy` | Có thể hoãn yêu cầu tới khi iframe gần vùng nhìn thấy. |
| C | Iframe lazy có CSS giữ tỷ lệ | Bố cục không bị đẩy mạnh khi tài liệu nhúng xuất hiện. |
| D | Tắt JavaScript | Nội dung cha và liên kết dự phòng vẫn dùng được; ghi nhận lazy có thể thay đổi hành vi. |
| E | URL bên ngoài trả 404 hoặc bị chặn nhúng | Không phụ thuộc vào nội dung con iframe để hiển thị lỗi; có đường truy cập khác. |
| F | Iframe ngoài trang dùng chính sách hạn chế | Widget có thể bị hạn chế tính năng; kiểm tra lý do và không cấp quyền thừa. |
| G | Người dùng chỉ dùng bàn phím | Có thể duyệt nội dung cha, vào/ra iframe và kích hoạt liên kết dự phòng. |
| H | Mạng yếu, iframe nặng ở cuối trang | Văn bản chính vẫn đọc được, tài nguyên bên ngoài không chặn mục tiêu học tập cơ bản. |

### 11.3. JavaScript hỗ trợ chẩn đoán, không thay kiểm tra thực tế

```javascript
const frame = document.querySelector("iframe");

if (frame) {
  console.log("URL khai báo:", frame.getAttribute("src"));
  console.log("Chế độ tải:", frame.loading);
  console.log("Tên khung:", frame.title);

  frame.addEventListener("load", () => {
    console.log("Có sự kiện load của iframe; chưa xác nhận widget dùng được.");
  });
}
```

Lưu ý rằng `frame.getAttribute("src")` là URL được khai báo, **không khẳng định** URL cuối sau redirect hoặc dịch vụ đã hiển thị thành công. Với iframe khác origin, trang cha không thể tùy ý đọc nội dung DOM phía trong để kiểm tra mọi thành phần. Dùng Network, Console và giao thức thông điệp được thiết kế hợp lệ khi cần.

## 12. Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Dùng `loading="lazy"` cho mọi iframe không phân biệt vị trí | Nội dung đầu trang quan trọng có thể bị chậm không cần thiết | Đánh giá vị trí, mục đích; dùng eager khi cần có ngay. |
| Xem lazy như cơ chế “chỉ tải khi nhấn” | Iframe có thể tải trước khi người dùng tương tác | Nếu cần kích hoạt theo yêu cầu, chưa tạo iframe cho đến khi người dùng chủ động. |
| Xem lazy như bằng chứng không gửi dữ liệu bên thứ ba | Cuộn trang hoặc chính sách browser vẫn có thể khiến kết nối xảy ra | Đánh giá luồng dữ liệu và cơ chế đồng ý riêng nếu cần. |
| Không có width/height hoặc vùng aspect-ratio | Nội dung có thể làm bố cục nhảy | Dành không gian hợp lý ngay từ đầu, thử trên màn hình hẹp. |
| Chỉ dùng `width="960"` mà không có CSS responsive | Iframe có thể tràn màn hình điện thoại | Dùng vùng chứa có tỷ lệ/kích thước phù hợp và iframe lấp đầy khung. |
| Chỉ ghi `title="iframe"` | Người dùng công nghệ hỗ trợ không biết iframe chứa gì | Đặt tên mô tả rõ nội dung và mục đích. |
| Dùng nội dung con của iframe làm thông báo lỗi 404 | Browser hiện đại vẫn hiểu iframe và có thể không hiển thị đoạn đó | Đặt giải thích và liên kết ngoài iframe trong trang cha. |
| Nghĩ iframe `load` chứng minh thành công | Có thể có sự kiện dù tài nguyên không dùng được | Kiểm tra trạng thái qua cơ chế đáng tin cậy và phương án dự phòng. |
| Thêm `allow-scripts allow-same-origin` không xem xét rủi ro | Có thể làm yếu sandbox, đặc biệt với nội dung cùng origin không tin cậy | Cấp token tối thiểu, tách origin khi phù hợp, kiểm thử bảo mật. |
| Cố đọc DOM iframe khác origin | Bị giới hạn bởi same-origin policy | Dùng API hoặc `postMessage` có xác minh origin nếu hai bên hỗ trợ. |
| Nhầm lỗi bị chặn nhúng là lỗi lazy | Đổi eager vẫn không vượt CSP/X-Frame-Options | Kiểm tra header, chính sách và cách nhúng chính thức. |
| Cho iframe bên thứ ba quyết định toàn bộ nội dung học | Khi dịch vụ lỗi, người dùng mất bài | Viết nội dung cơ bản bằng HTML, cung cấp transcript hoặc tài liệu độc lập. |
| Chỉ thử trên mạng nhanh và máy tính mạnh | Bỏ sót dữ liệu tải lớn, script nặng, timeout và layout shift | Thử mạng chậm, điện thoại, chặn tài nguyên và điều hướng bàn phím. |

## 13. Bài thực hành: tối ưu trang học có hai iframe

**Bối cảnh:** Trang `/bai-hoc/nhung-noi-dung.html` của website học HTML có ba phần: nội dung lý thuyết bằng chữ, một ví dụ tương tác nội bộ ở đầu trang và một video bên ngoài ở cuối trang. Ví dụ nội bộ nằm tại `/vi-du/dom.html`; video bên ngoài nằm tại `https://player.dich-vu.example/embed/dom`; bản chép lời nằm tại `/tai-lieu/dom-transcript.html`. Các URL là dữ kiện giả định để học; cần tạo tài nguyên thật nếu kiểm thử trên một máy chủ.

**Yêu cầu thực hiện:**

1. Viết tài liệu HTML đầy đủ với `<!doctype html>`, `<html lang="vi">`, `<head>`, `<title>`, `<main>`, `<h1>`, cùng hai `<section>` có tiêu đề `<h2>` rõ nghĩa.
2. Dùng iframe nội bộ ở phần đầu với `loading="eager"`, `src="/vi-du/dom.html"` và `title` mô tả ví dụ. Thêm một liên kết để người dùng mở tài liệu trên trang riêng.
3. Dùng iframe ngoài trang ở phần cuối với `loading="lazy"`, `src` tương ứng, `title` riêng, `referrerpolicy="no-referrer"`. Chỉ khai báo quyền trong `allow` nếu widget thực sự cần.
4. Tạo một lớp chứa cho mỗi iframe có `aspect-ratio: 16 / 9` và đặt iframe chiếm toàn bộ vùng; nêu cách tính chiều cao khi chiều rộng vùng là **400 CSS px**.
5. Đặt bên ngoài iframe video một đoạn giới thiệu bằng chữ và liên kết tới bản chép lời. Không dùng nội dung con của iframe làm fallback duy nhất.
6. Thử tải trang với Network chậm, quan sát thời điểm iframe cuối bắt đầu tải khi cuộn tới gần. Ghi lại việc browser có thể dùng ngưỡng khác nhau.
7. Thử tắt JavaScript và chặn URL video; xác nhận văn bản bài học, link bản chép lời và link xem nội dung gốc vẫn xuất hiện.
8. Kiểm tra tên iframe bằng công cụ tiếp cận nếu có, Tab tới phần nội bộ, ra khỏi iframe và tới các liên kết cuối trang.
9. Giải thích vì sao `loading="lazy"` không đủ để bảo đảm không tạo kết nối bên thứ ba trước khi người dùng chủ động nhấn.

### Gợi ý tự đối chiếu

Với vùng rộng **400 CSS px** và tỷ lệ **16:9**, chiều cao vùng dự trù là:

```text
Chiều cao = 400 × (9 / 16) = 225 CSS px
```

Một cấu trúc khung hợp lý:

```html
<div class="khung-nhung">
  <iframe
    src="https://player.dich-vu.example/embed/dom"
    title="Video bài học về cây DOM"
    loading="lazy"
    width="960"
    height="540"
    referrerpolicy="no-referrer">
  </iframe>
</div>

<p>
  <a href="/tai-lieu/dom-transcript.html">
    Đọc bản chép lời và mô tả thao tác video
  </a>
</p>
```

Phần tử chứa `.khung-nhung` dùng CSS tỷ lệ như ở mục 4; ví dụ HTML rút gọn này chưa tự có CSS đó. Văn bản và link ngoài iframe cung cấp giá trị ngay cả khi iframe không tải.

### Câu hỏi kiểm tra hiểu biết

1. Sự khác biệt giữa `loading="lazy"` và `loading="eager"` là gì? Giá trị nào là lựa chọn mặc định về ý định tải?
2. Vì sao `loading="lazy"` không bảo đảm iframe chỉ bắt đầu tải khi người dùng nhìn thấy hoàn toàn?
3. Iframe lazy có thể làm trang cha hoàn tất tải trước iframe không? Tại sao không nên dùng trang cha `load` để suy ra widget đã sẵn sàng?
4. Nếu iframe trống vì nhà cung cấp chặn `frame-ancestors`, đổi sang eager có sửa được không?
5. Vì sao `referrerpolicy="no-referrer"` không đồng nghĩa với việc nhà cung cấp không biết người dùng kết nối đến?
6. `sandbox` và `allow` có cùng nhiệm vụ với `loading` không?
7. Một iframe đang có nội dung quan trọng ở cuối trang không tải được: nội dung nào cần nằm **ngoài** iframe?
8. Cần kiểm tra điều gì khi Tab vào một widget bên ngoài và tiếp tục điều hướng?
9. Vì sao iframe có `title` vẫn có thể không dễ tiếp cận nếu bản thân widget thiếu nhãn điều khiển?
10. Nếu một khung có tỷ lệ 16:9 và rộng 320 CSS px, chiều cao dự trù là bao nhiêu?

**Đối chiếu nhanh:** (1) Eager tải thông thường; lazy cho phép trì hoãn khi xa viewport; eager là hành vi mặc định về ý định tải. (2) Trình duyệt tự chọn ngưỡng gần viewport, có thể tải sớm. (3) Có; tài liệu ngoài tải riêng và sự kiện trang cha không bảo đảm widget sẵn sàng. (4) Không; đó là chính sách máy chủ nhúng. (5) IP và các thông tin yêu cầu khác vẫn có thể được nhìn thấy. (6) Không; sandbox/allow về quyền và hạn chế, loading về thời điểm tải. (7) Heading, giải thích, tài liệu/bản chép lời, liên kết trực tiếp. (8) Focus không bị kẹt, thứ tự logic. (9) Title chỉ đặt tên khung, không sửa lỗi bên trong. (10) `320 × 9/16 = 180 CSS px`.

## 14. Ghi nhớ

- `<iframe>` nhúng **một tài liệu/ngữ cảnh duyệt khác**, có thể kéo theo nhiều yêu cầu mạng và công việc xử lý hơn một hình ảnh thông thường.
- `loading="lazy"` gợi ý **trì hoãn tải iframe ở xa viewport**; `loading="eager"` dành cho nội dung cần tải theo cách thông thường. Trình duyệt quyết định chi tiết và có thể tải trước lúc iframe xuất hiện.
- **Dành chỗ cho iframe** bằng kích thước hoặc vùng chứa có tỷ lệ phù hợp để hạn chế xê dịch bố cục; lazy không tự giảm CLS.
- Nội dung bên thứ ba còn tạo **phụ thuộc hiệu năng, quyền riêng tư, bảo mật, khả năng truy cập và độ tin cậy**. `referrerpolicy`, `sandbox`, `allow` và CSP là các cơ chế khác nhau, không thay thế loading.
- Mỗi iframe nên có `title` rõ ràng; **heading, liên kết trực tiếp, bản chép lời hoặc nội dung tương đương cần nằm trong HTML cha** để người dùng vẫn tiếp cận được mục tiêu của trang khi nguồn nhúng không tải hoặc bị chặn.
- Kiểm tra **trong môi trường thật**: network, lỗi URL/chính sách, trình duyệt, màn hình hẹp, bàn phím và JavaScript tắt. Tối ưu thời điểm tải không thay cho thiết kế nội dung bền vững.

