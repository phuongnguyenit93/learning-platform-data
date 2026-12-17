# Kiểm tra nhiều kích thước màn hình và trình duyệt mục tiêu

Một trang HTML có thể hiển thị đẹp trong cửa sổ trình duyệt của người viết nhưng gây khó sử dụng khi mở trên điện thoại, máy tính bảng, cửa sổ hẹp, trình duyệt khác hoặc thiết bị có chữ được phóng to. Vấn đề có thể xuất hiện dưới nhiều hình thức: thanh điều hướng bị tràn ngang, bảng che mất cột cuối, nút không nhận được focus bàn phím, ảnh bị kéo méo, biểu mẫu thiếu nhãn hoặc nội dung chỉ xuất hiện sau khi JavaScript tải thành công.

**Kiểm tra nhiều kích thước màn hình và trình duyệt mục tiêu** không phải là chụp một vài ảnh màn hình rồi xác nhận “giống thiết kế”. Đó là quá trình kiểm tra **nội dung có đúng nghĩa, thứ tự đọc có hợp lý, mọi chức năng thiết yếu có hoạt động và người dùng có thể hoàn thành nhiệm vụ** ở các môi trường đã chọn.

Bài nằm trong chương **Kiểm tra và gỡ lỗi** của mô-đun **WEB_HTML**. Bên cạnh tính tương thích trình bày, ta sẽ kiểm tra cách trình duyệt phân tích HTML, tạo DOM, áp dụng CSS, tải ảnh/script và phản ứng khi tài nguyên chậm hoặc lỗi. Mục tiêu là xây dựng tài liệu HTML ngữ nghĩa, dễ tiếp cận và có khả năng hoạt động bền vững thay vì phụ thuộc vào một trình duyệt hoặc một kích thước màn hình duy nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **kích thước vật lý của màn hình**, **CSS pixel**, **viewport**, **device pixel ratio** và **mức phóng to (zoom)**.
- Tạo ma trận kiểm thử có ưu tiên dựa trên người dùng, yêu cầu sản phẩm, trình duyệt và thiết bị mục tiêu.
- Viết HTML có `meta name="viewport"`, thứ tự heading/DOM đúng, ảnh thích ứng, bảng không làm tràn toàn trang và liên kết/điều khiển có nhãn.
- Thử bố cục theo chiều rộng **liên tục**, bao gồm điểm trước/sau breakpoint, thay vì chỉ dựa vào tên vài thiết bị.
- Dùng Developer Tools để kiểm tra viewport, Elements/Computed, Network, Console và tìm nguyên nhân của lỗi hiển thị.
- Phân biệt kiểm tra bằng chế độ giả lập thiết bị với kiểm tra trên **trình duyệt và phần cứng thật**.
- Kiểm tra bàn phím, focus, thu phóng, kích cỡ chữ, cảm ứng, xoay màn hình và tình huống không có hover.
- Kiểm tra trường hợp CSS, JavaScript, ảnh, font hoặc API không tải mà **nội dung chính vẫn hiểu được**.
- Ghi báo cáo lỗi có điều kiện tái hiện, mức độ ảnh hưởng và kết quả dự kiến để có thể sửa và kiểm tra lại.

## 2. Hiểu môi trường hiển thị trước khi chọn kích thước thử

### 2.1. Kích thước màn hình không đồng nghĩa với viewport

Một điện thoại có màn hình vật lý rộng hàng nghìn pixel vẫn có thể trình bày website ở một **viewport chỉ vài trăm CSS pixel**. Điều này phụ thuộc vào cơ chế quy đổi pixel, tỉ lệ hiển thị và thiết lập trình duyệt.

Các khái niệm cần tách:

| Khái niệm | Mô tả | Ý nghĩa khi kiểm thử |
| --- | --- | --- |
| Pixel vật lý | Điểm ảnh của tấm nền hiển thị. | Không phải đơn vị trực tiếp để chọn breakpoint CSS. |
| CSS pixel (`px`) | Đơn vị độ dài CSS dùng cho bố cục. | Thường là đơn vị quan trọng khi đo viewport và xử lý tràn. |
| Device pixel ratio (DPR) | Tỉ số giữa pixel vật lý và CSS pixel trong bối cảnh hiển thị; có thể chịu ảnh hưởng của zoom. | Hữu ích khi kiểm tra độ sắc nét ảnh, không thay thế kiểm thử bố cục. |
| Layout viewport | Vùng tham chiếu mà nhiều thuật toán bố cục dùng. | Các media query theo width thường dựa trên viewport phù hợp với môi trường hiển thị. |
| Visual viewport | Vùng đang quan sát được, có thể thay đổi do pinch zoom/bàn phím ảo. | Quan trọng với overlay, phần tử cố định và giao diện trên mobile. |
| Zoom/font scaling | Người dùng phóng to trang hoặc tăng cỡ chữ. | Có thể khiến nội dung không còn vừa chiều rộng, dù kích thước màn hình vật lý không đổi. |
| Viewport orientation | Bố trí ngang/dọc, không nhất thiết chỉ là chuyện thiết bị xoay. | Cần kiểm tra ở trạng thái hẹp, thấp và khi bàn phím ảo xuất hiện. |

**Không chọn breakpoint dựa trực tiếp trên độ phân giải phần cứng** như “màn hình 1080 pixel thì dùng media query 1080px”. Hãy dựa vào không gian CSS thực sự có cho nội dung.

### 2.2. Viewport meta là nền tảng quan trọng

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Trang học tập thích ứng</title>
  </head>
  <body>
    <main>
      <h1>Nội dung học tập</h1>
      <p>Trang tự điều chỉnh trong không gian hiển thị có sẵn.</p>
    </main>
  </body>
</html>
~~~

`width=device-width` yêu cầu trình duyệt sử dụng chiều rộng viewport tương ứng với thiết bị theo cơ chế dành cho trang mobile; `initial-scale=1` đặt mức tỉ lệ ban đầu. Đây là mẫu thông dụng để media query và bố cục đáp ứng hợp lý trên điện thoại.

Không nên thêm `user-scalable=no` hay `maximum-scale=1` để khóa khả năng phóng to chỉ nhằm giữ giao diện “đúng thiết kế”. Nhu cầu zoom là một khả năng tiếp cận quan trọng; cấu hình khóa zoom có thể làm trang khó sử dụng và một số trình duyệt còn bỏ qua hạn chế đó.

### 2.3. Breakpoint phục vụ nội dung, không phục vụ tên điện thoại

~~~css
.bo-cuc {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 18rem;
  gap: 1.5rem;
}

/* Khi không gian không còn đủ, chuyển về một cột. */
@media (max-width: 48rem) {
  .bo-cuc {
    grid-template-columns: 1fr;
  }
}
~~~

`48rem` trong ví dụ là một **ngưỡng thiết kế minh họa**, không phải ranh giới phổ quát giữa điện thoại và máy tính bảng. Nếu ở 50rem tiêu đề bị cắt, cần sửa bố cục hoặc breakpoint theo kết quả thực tế. Nếu ở 40rem trang vẫn hiển thị hợp lý bằng hai cột, có thể chọn điểm khác phù hợp nội dung.

Hãy kéo chiều rộng trình duyệt **liên tục qua breakpoint** để phát hiện lỗi tại 47.9rem, 48rem và 48.1rem, không chỉ thử hai kích thước ở xa nhau.

### 2.4. Một phần tử bị tràn có thể làm cả trang cuộn ngang

~~~css
/* Dễ gây tràn trong vùng nội dung hẹp */
.noi-dung {
  width: 900px;
}

/* Thường phù hợp hơn cho một vùng nội dung co giãn */
.noi-dung {
  width: min(100%, 56rem);
  margin-inline: auto;
}
~~~

Các nguyên nhân khác thường gặp:

- Ảnh có kích thước cố định, thiếu `max-width: 100%` hoặc bị ép cả width/height không giữ tỉ lệ.
- Phần tử flex/grid có giá trị `min-width` mặc định khiến chuỗi dài không thể co; có lúc cần `min-width: 0` trên cột nội dung.
- URL, mã định danh hoặc chuỗi liên tục rất dài thiếu điểm cho phép xuống dòng.
- Bảng nhiều cột không có cách cuộn trong **vùng bảng riêng**.
- Hộp thoại, menu hoặc thông báo `position: fixed` rộng hơn viewport.
- CSS `100vw` cộng thêm padding/border hoặc scrollbar trong các tình huống cụ thể.

**Không sửa lỗi tràn bằng cách áp dụng `body { overflow-x: hidden; }` ngay lập tức.** Cách đó có thể chỉ che phần nội dung bị cắt hoặc điều khiển không thể tiếp cận. Hãy tìm phần tử gây tràn, sửa kích thước hoặc cung cấp cơ chế cuộn riêng có thể dùng bằng bàn phím.

## 3. Chọn trình duyệt và kích thước mục tiêu theo rủi ro

### 3.1. “Mục tiêu” là một quyết định có căn cứ

Không thể thử mọi phiên bản trình duyệt trên mọi thiết bị. Nhóm phát triển cần lựa chọn dựa trên:

1. **Yêu cầu sản phẩm hoặc tổ chức:** môi trường được hỗ trợ, hệ điều hành, WebView hoặc trình duyệt bắt buộc.
2. **Người dùng thực tế:** thiết bị và trình duyệt được đo qua dữ liệu có quyền sử dụng, phản hồi hỗ trợ và nghiên cứu người dùng.
3. **Mức độ rủi ro:** đăng ký, thanh toán, tìm kiếm, xem bảng quan trọng, nội dung pháp lý thường cần kiểm tra kỹ hơn một hiệu ứng trang trí.
4. **Tính năng được dùng:** CSS mới, API trình duyệt, bộ chọn, media, upload tệp, biểu mẫu hoặc iframe có thể khác khả năng hỗ trợ.
5. **Điều kiện truy cập:** bàn phím, trình đọc màn hình, zoom, kết nối yếu, thiết bị cấu hình thấp.

Nếu chưa có dữ liệu thống kê, hãy **ghi rõ ma trận khởi đầu chỉ là giả định**. Sau khi có thông tin đáng tin cậy, cập nhật danh sách mục tiêu. Không tuyên bố “tương thích mọi trình duyệt” chỉ vì đã thử một thiết bị hiện có.

### 3.2. Ví dụ ma trận kiểm thử có ưu tiên

Đây là **một ví dụ để học cách tổ chức**, không phải cam kết những phiên bản sản phẩm hay thị phần thực tế:

| Mức ưu tiên | Môi trường thử | Viewport minh họa | Các rủi ro cần xem |
| --- | --- | --- | --- |
| P0 | Trình duyệt mobile dựa trên Chromium trên Android thật | Khoảng 360–412 CSS px | Điều hướng chạm, bàn phím ảo, nội dung tràn, font scaling. |
| P0 | Safari trên iPhone thật | Khoảng 375–430 CSS px | Bố cục khi thanh trình duyệt thay đổi, form, zoom, vị trí sticky/fixed. |
| P0 | Chrome hoặc Edge trên máy tính | 1280×800 rồi thu hẹp liên tục | Grid, bảng, keyboard focus, tải tài nguyên. |
| P1 | Firefox trên máy tính | 1024×768 và các điểm hẹp hơn | Khác biệt render, CSS, form và in. |
| P1 | Safari trên macOS (nếu sản phẩm hỗ trợ) | 1280×800 | Hành vi WebKit, font, điều khiển gốc. |
| P1 | Tablet ở chiều ngang/dọc | 768×1024 và đảo chiều | Chuyển breakpoint, mục lục, bảng và độ cao có sẵn. |
| P0 xuyên suốt | Bàn phím và zoom trong các môi trường ưu tiên | 200%/400% zoom hoặc viewport hiệu dụng hẹp | Reflow, focus, nội dung và điều khiển không bị mất. |

Các kích thước nêu trên là **điểm lấy mẫu**, không phải giá trị cố định của mọi thiết bị cùng loại. Một máy có thể có viewport khác do thanh công cụ, hệ số hiển thị, cấu hình accessibility hoặc phần mềm.

Đối với sản phẩm có người dùng chủ yếu trong môi trường WebView của một ứng dụng, phải đưa **WebView thực tế** vào ma trận; một tab Chrome bên ngoài không bảo đảm có cùng hành vi.

### 3.3. Kết hợp nhiều chiều kiểm thử mà không nổ số ca

Nếu có 6 trình duyệt × 8 kích thước × 4 trạng thái mạng × 3 mức zoom, ma trận đầy đủ đã có **576 tổ hợp** trước khi tính keyboard, ngôn ngữ, nội dung. Phần lớn dự án không thể kiểm thủ công tất cả trong một lượt.

Có thể phân tầng:

- **Kiểm tra khói (smoke):** mỗi trình duyệt mục tiêu mở được trang, thấy tiêu đề, menu, nội dung chính, form và liên kết quan trọng.
- **Kiểm tra chiều rộng:** quét viewport liên tục trên một hoặc hai engine phổ biến để phát hiện breakpoints và tràn.
- **Kiểm tra sâu theo rủi ro:** trên mobile thật, thử bàn phím ảo, thao tác chạm và quay màn hình; trên desktop, thử Tab/Shift+Tab, Enter/Space và zoom.
- **Kiểm tra chịu lỗi:** ít nhất trên các môi trường quan trọng, thử mạng chậm, ảnh lỗi, CSS/JS không tải, API lỗi.
- **Kiểm tra hồi quy:** lặp lại các trường hợp từng phát sinh lỗi sau khi sửa hoặc nâng cấp trình duyệt.

Ghi rõ phần nào được kiểm tra, phần nào chưa. Một kế hoạch kiểm thử đáng tin cậy ưu tiên **các luồng người dùng quan trọng và những khác biệt có thể gây mất dữ liệu**.

## 4. Kiểm tra kích thước theo một quy trình có thể lặp lại

### 4.1. Quét chiều rộng từ hẹp tới rộng

Bắt đầu từ viewport hẹp mà sản phẩm cần hỗ trợ, ví dụ khoảng **320 CSS px** cho nội dung mobile thông thường, rồi tăng dần:

1. Ở kích thước hẹp, đọc từ tiêu đề đến chân trang. Có chữ, biểu tượng hoặc nút nào bị cắt?
2. Kiểm tra trang có **cuộn ngang toàn bộ** ngoài ý muốn không. Một bảng có cuộn ngang **bên trong vùng bảng** có thể được chấp nhận nếu không mất tên cột và điều khiển cuộn.
3. Kéo rộng dần: tìm điểm bắt đầu xuất hiện hai cột, menu đổi hàng hoặc ảnh chuyển kích thước.
4. Tại mỗi breakpoint, thử ngay **hai phía của ngưỡng**.
5. Tiếp tục lên 768, 1024, 1280 CSS px hoặc các điểm phù hợp yêu cầu.
6. Trên màn hình rộng, kiểm tra độ dài dòng, khoảng trắng quá lớn và khả năng đọc; “không tràn” chưa đồng nghĩa “dễ đọc”.

Với chuỗi URL hoặc tên dài, thử nội dung thực tế dài nhất dự kiến. Dùng những dữ liệu chỉ có vài từ ngắn dễ che giấu lỗi bố cục.

### 4.2. Kiểm tra chiều cao, không chỉ chiều rộng

Một hộp thoại có thể vừa chiều ngang nhưng che nút **Xác nhận** khi chiều cao còn 500 CSS px hoặc bàn phím ảo mở.

Hãy thử:

- Viewport thấp: menu, hộp thoại, thanh cố định có che nội dung không?
- Mobile xoay ngang: phần tử cố định trên/dưới có chiếm gần hết chiều cao không?
- Khi focus vào input, bàn phím ảo có làm nút gửi không thể thấy hoặc chạm không?
- Khi thanh địa chỉ mobile mở/thu gọn, bố cục có nhảy bất thường không?
- Nội dung trong hộp thoại có cuộn được mà không khóa người dùng ngoài ý muốn không?

Với `100vh` trên mobile, sự khác nhau giữa vùng hiển thị và thanh UI trình duyệt có thể ảnh hưởng kết quả. Các đơn vị viewport mới hơn như `svh`, `lvh` hoặc `dvh` có thể hữu ích trên môi trường hỗ trợ, nhưng cần **fallback** và kiểm thử thực tế. Không cần dùng chúng cho một trang bài viết đơn giản.

### 4.3. Zoom và tăng cỡ chữ

Kiểm tra ít nhất các trạng thái:

- Trang mặc định, không phóng to.
- Zoom lên 200%.
- Zoom lên 400% hoặc môi trường tương đương với không gian hiển thị rất hẹp, theo yêu cầu tiếp cận của sản phẩm.
- Tăng kích cỡ chữ hoặc text scaling trong thiết bị/hệ điều hành.
- Phóng to nội dung bằng cử chỉ nếu thiết bị hỗ trợ.

Tại mỗi trạng thái, phải xác nhận **không mất thông tin, không yêu cầu cuộn hai chiều cho nội dung đọc thông thường**, các trường và nút không chồng nhau, focus vẫn nhìn thấy. Một số dữ liệu hai chiều như bảng lớn có thể cần cuộn trong vùng riêng; giải pháp phải giữ khả năng khám phá và điều khiển.

Tỉ lệ zoom không phải luôn tương đương chính xác giữa các trình duyệt. Hãy ghi **viewport hiệu dụng, mức zoom và trình duyệt** thay vì dùng một con số zoom làm toàn bộ kết luận.

### 4.4. Kiểm tra thao tác chạm và không có hover

Trên thiết bị chạm:

- Không yêu cầu người dùng **hover** mới thấy nút hoặc hướng dẫn quan trọng.
- Mục tiêu chạm cần đủ lớn, có khoảng cách hợp lý để tránh chọn nhầm.
- Menu mở/đóng, `details`, biểu mẫu và bảng cuộn ngang phải sử dụng được.
- Các cử chỉ đặc biệt (vuốt, kéo dài, nhấn giữ) cần có phương án thao tác khác khi chúng là con đường duy nhất.
- Không coi hover giả lập bằng chuột là minh chứng đầy đủ cho trải nghiệm cảm ứng.

Có thể kiểm tra các media feature `hover` và `pointer`, nhưng đây là mô tả **khả năng cơ chế đầu vào** của môi trường chứ không phải nhãn chắc chắn “đây là điện thoại”. Thiết bị có thể có cả chuột lẫn cảm ứng, và khả năng đầu vào có thể thay đổi.

## 5. HTML ngữ nghĩa là nền tảng tương thích tốt

### 5.1. Viết thứ tự đọc đúng trước khi thêm responsive CSS

~~~html
<main>
  <article>
    <h1>Hướng dẫn sử dụng thư viện</h1>
    <section aria-labelledby="tong-quan">
      <h2 id="tong-quan">Tổng quan</h2>
      <p>Thư viện có khu đọc sách và quầy hướng dẫn.</p>
    </section>
  </article>

  <aside aria-labelledby="ghi-chu">
    <h2 id="ghi-chu">Ghi chú</h2>
    <p>Giờ mở cửa có thể thay đổi vào ngày nghỉ.</p>
  </aside>
</main>
~~~

Nếu màn hình rộng muốn trình bày `article` và `aside` thành hai cột, có thể dùng grid. Nhưng đừng đặt `aside` lên trước trong DOM rồi dùng CSS `order: -1` hoặc định vị tuyệt đối để đưa `article` ra bên trái. Thứ tự DOM phải có nghĩa khi CSS không tải hoặc người dùng dùng trình đọc màn hình.

### 5.2. Ảnh giữ tỉ lệ và có alt

~~~html
<figure>
  <img
    src="images/phong-doc.jpg"
    alt="Phòng đọc có hai dãy bàn và lối đi ở giữa"
    width="960"
    height="640"
  >
  <figcaption>Hình minh họa không gian phòng đọc.</figcaption>
</figure>
~~~

~~~css
img {
  max-width: 100%;
  height: auto;
}
~~~

`width`/`height` khai báo tỉ lệ nội tại giúp dự trữ không gian; CSS cho phép co theo khung. Nếu chỉ đặt cả width và height theo giá trị cố định không phù hợp màn hình, ảnh có thể tràn hoặc bị méo. Nếu ảnh mang thông tin quan trọng và tệp lỗi, `alt` cần phù hợp; dữ liệu/giờ/địa chỉ thiết yếu còn nên có bằng chữ ở gần ảnh.

Với các kích thước hình khác nhau, `srcset` và `sizes` có thể giúp trình duyệt chọn tài nguyên thích hợp, nhưng **không** bảo đảm tự cứu một URL trả 404. Khi gỡ lỗi, kiểm tra URL được chọn thực tế, chẳng hạn `currentSrc`.

### 5.3. Biểu mẫu phải có nhãn và trạng thái rõ

~~~html
<form action="/tim-kiem" method="get">
  <label for="tu-khoa">Tìm bài học</label>
  <input id="tu-khoa" name="q" type="search" required>
  <button type="submit">Tìm kiếm</button>
</form>
~~~

Nút và input có ngữ nghĩa, dùng được bằng bàn phím. `/tim-kiem` chỉ là tuyến ví dụ; để biểu mẫu thực sự hoạt động khi không có JavaScript, máy chủ **phải triển khai endpoint này**. Không thay label bằng placeholder rồi giả định các trình duyệt hoặc trình đọc màn hình đều hiểu được ý nghĩa.

Khi thử ở mobile, mở bàn phím ảo và gửi biểu mẫu. Khi thử trên desktop, dùng Tab, Shift+Tab, Enter và Space theo hành vi của từng điều khiển; đừng chỉ nhấp bằng chuột.

### 5.4. Bảng dữ liệu có thể cần cuộn riêng

~~~html
<div
  class="bang-cuon"
  role="region"
  aria-label="Bảng số lượt tham gia, có thể cuộn ngang"
  tabindex="0"
>
  <table>
    <caption>Số lượt tham gia theo tháng</caption>
    <thead>
      <tr>
        <th scope="col">Tháng</th>
        <th scope="col">Sáng</th>
        <th scope="col">Chiều</th>
        <th scope="col">Tổng</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Tháng 1</th>
        <td>12</td>
        <td>8</td>
        <td>20</td>
      </tr>
    </tbody>
  </table>
</div>
~~~

~~~css
.bang-cuon {
  max-width: 100%;
  overflow-x: auto;
}

.bang-cuon table {
  min-width: 36rem;
  width: 100%;
  border-collapse: collapse;
}
~~~

Trên một viewport dưới 36rem, **chỉ vùng bảng** có thể cuộn ngang; phần còn lại của tài liệu không nhất thiết tràn. `role="region"` kèm tên và `tabindex="0"` có thể giúp người dùng bàn phím tìm và cuộn vùng đó. Tuy nhiên, đừng biến mọi hộp nhỏ thành region/focus stop; dùng phù hợp khi vùng thực sự cần thao tác cuộn và kiểm thử bằng công nghệ hỗ trợ mục tiêu.

Nếu dữ liệu không quá phức tạp, có thể trình bày lại thành các thẻ thông tin hoặc chia bảng hợp lý. Không hy sinh quan hệ `th`/`td` chỉ để có CSS gọn hơn.

## 6. Kiểm tra khác biệt giữa các trình duyệt mục tiêu

### 6.1. Khác nhau ở đâu?

Các trình duyệt có thể khác về:

- **Bộ máy bố cục và kết xuất**: font, khoảng cách, vị trí chữ, scrollbar, flex/grid và cách làm tròn pixel.
- **Điều khiển HTML gốc**: `select`, `input type="date"`, `details`, trình chọn tệp và giao diện lỗi xác thực.
- **Khả năng hỗ trợ tính năng CSS/JS**: một cú pháp mới có thể bị bỏ qua trong môi trường cũ hoặc WebView.
- **Quyền và chính sách**: autoplay media, camera, clipboard, pop-up, storage, cookie bên thứ ba.
- **Tối ưu và điều kiện thiết bị**: font hệ thống, tỉ lệ chữ, bàn phím ảo, touch/pointer và tiết kiệm dữ liệu.
- **In và xuất PDF**: cách chia trang, font, nhắc lại tiêu đề bảng và giữ liên kết.

Không nên giả định Chrome, Edge, Firefox, Safari và các WebView luôn có cùng hành vi chỉ vì đều hỗ trợ HTML chuẩn. Cũng không nên suy đoán một tính năng **hiện tại** chưa hỗ trợ nếu chưa thử trên đúng phiên bản mục tiêu; danh sách hỗ trợ thay đổi theo thời gian.

### 6.2. Kiểm thử tính năng, không “phát hiện tên trình duyệt” tùy tiện

Ví dụ nếu có một CSS mới, đặt khả năng dự phòng trước rồi dùng hỗ trợ có điều kiện:

~~~css
.the {
  display: block;
  border: 1px solid #777;
  padding: 1rem;
}

/* Chỉ dùng tính năng khi trình duyệt hiểu khai báo kiểm tra. */
@supports (display: grid) {
  .danh-sach-the {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr));
    gap: 1rem;
  }
}
~~~

`@supports` là cơ chế kiểm tra **khả năng hiểu cú pháp CSS** đã chỉ định; nó không kiểm tra toàn bộ trải nghiệm hoặc lỗi runtime. Khi cần API JavaScript tùy chọn, có thể kiểm tra tồn tại của API rồi chọn đường thay thế:

~~~js
if ("IntersectionObserver" in window) {
  // Có thể bổ sung theo dõi phần tử đi vào viewport.
} else {
  // Giữ nội dung sẵn trong HTML, không khóa khả năng đọc.
}
~~~

Không bắt buộc dùng `IntersectionObserver` chỉ để trang xuất hiện nội dung cơ bản. Nếu một tính năng không cần thiết cho mục tiêu người dùng, **bỏ phụ thuộc** thường đơn giản hơn xây một hệ thống fallback phức tạp.

### 6.3. Về polyfill và thư viện

Polyfill có thể bổ sung một số API trong môi trường không hỗ trợ, nhưng mang thêm tài nguyên tải và khả năng phát sinh lỗi. Một thư viện cũng không tự bảo đảm mọi trình duyệt được hỗ trợ; cần kiểm thử thực tế trong ma trận đã chọn.

Đối với HTML ngữ nghĩa cơ bản (`h1`, `nav`, `main`, `a`, `button`, `table`, `label`), thường không cần thêm JavaScript chỉ để tái tạo hành vi sẵn có. Với các điều khiển tùy biến nâng cao, kiểm thử bàn phím, screen reader và trạng thái là bắt buộc để tránh phát sinh vấn đề hơn bản HTML gốc.

### 6.4. Đừng chỉ đọc code nguồn khi nghi DOM bị khác

HTML sai lồng thẻ có thể được trình duyệt **sửa trong quá trình phân tích**. Vì vậy:

1. Xem **View Source/Network Response** để biết HTML được nhận.
2. Xem **Elements** để biết DOM đã tạo và thay đổi.
3. Kiểm tra script có thêm, xóa hoặc thay nội dung không.
4. Quan sát **Computed styles** nếu nội dung có trong DOM nhưng bị ẩn.
5. Tắt script để phân biệt lỗi HTML parser với lỗi client-side rendering.

Nếu trang hoạt động ở một engine nhưng không ở engine khác, cần **tạo ca tái hiện tối thiểu** và tìm nguyên nhân cụ thể thay vì thêm hàng loạt CSS “fix riêng trình duyệt” không có giải thích.

## 7. Công cụ kiểm thử: DevTools, giả lập và thiết bị thật

### 7.1. Responsive/Device Mode giúp tìm nhanh vấn đề

Các trình duyệt phát triển hiện đại thường có chế độ điều chỉnh viewport. Có thể:

- Chọn kích thước chiều rộng/chiều cao CSS tùy ý.
- Chuyển giữa một số cấu hình thiết bị giả lập.
- Mô phỏng độ phân giải, DPR, touch emulation hoặc mạng chậm ở những mức công cụ hỗ trợ.
- Quan sát khi media query hoặc container chuyển chế độ.
- Kiểm tra DOM, CSS, request ảnh/script và lỗi Console.

**Giới hạn:** chế độ giả lập trong một trình duyệt desktop **không biến bộ máy kết xuất của nó thành một engine trình duyệt khác**. Chọn tên một mẫu điện thoại trong DevTools không chứng minh rằng Safari trên iPhone thật sẽ hoạt động như vậy.

### 7.2. Dùng thiết bị thật cho điều kiện quan trọng

Thử trên thiết bị thật giúp quan sát:

- Bàn phím ảo và thay đổi vùng hiển thị khi focus.
- Cảm ứng, cuộn, nhấn giữ, hover không có và kích thước mục tiêu chạm.
- Font/rendering và khác biệt hệ điều hành.
- Hành vi với thanh địa chỉ, vùng khuyết (*notch*) hoặc UI hệ thống.
- Độ trễ thiết bị, trạng thái mạng di động và bộ nhớ hạn chế.
- Các WebView nằm trong ứng dụng có chính sách riêng.

Trường hợp không có phần cứng, có thể dùng dịch vụ remote device hoặc simulator/emulator **khi được phép và được thiết lập**, nhưng cần ghi rõ phương pháp và giới hạn của kết luận. Không ghi “đã test trên iPhone thật” nếu chỉ chạy viewport giả lập.

### 7.3. Một quy trình DevTools ngắn

1. Mở trang ở viewport mặc định, tải lại và ghi các lỗi trong **Console**.
2. Vào **Elements** để tìm phần tử bị cắt hoặc tràn; xem **Computed** của width, min-width, overflow, position và padding.
3. Dùng Responsive Mode đặt chiều rộng hẹp, rồi tăng dần qua breakpoint.
4. Mở **Network**, bật mô phỏng mạng chậm hoặc chặn thử một request không thiết yếu; quan sát phần nội dung còn hiển thị.
5. Mở **Accessibility** (nếu công cụ có) để xem tên, vai trò và trạng thái của những điều khiển quan trọng.
6. Kiểm tra Tab/Enter/Space trong trang thật, sau đó thử trên thiết bị thật ở nhóm ưu tiên.
7. Ghi lại kích thước, phiên bản trình duyệt, thao tác, kết quả và ảnh chụp nếu cần cho báo cáo.

Chỉ khi xác định được phần tử và quy tắc gây lỗi mới nên sửa. Tránh thay nhiều quy tắc cùng lúc vì sẽ khó biết thay đổi nào giải quyết đúng nguyên nhân.

## 8. Kiểm tra tải chậm và sự cố tài nguyên

Trong mô-đun WEB_HTML, một trang “thích ứng” nhưng **trắng khi script chưa tải** chưa thể gọi là bền vững.

### 8.1. HTML phải chứa phần thông tin thiết yếu

~~~html
<main>
  <h1>Hướng dẫn đăng ký</h1>
  <p>Đăng ký trực tiếp tại quầy hướng dẫn.</p>
  <p>Thời gian: 9 giờ sáng thứ Bảy.</p>

  <figure>
    <img
      src="images/quay-tiep-nhan.jpg"
      alt="Quầy hướng dẫn nằm ngay bên phải cửa chính"
      width="800"
      height="450"
    >
    <figcaption>Hình minh họa khu vực tiếp nhận.</figcaption>
  </figure>
</main>
~~~

Nếu ảnh lỗi, giờ đăng ký và cách tham gia vẫn còn. Nếu CSS bị chặn, các đoạn văn vẫn theo đúng thứ tự. Nếu JavaScript không thực thi, tiêu đề và hướng dẫn vẫn có mặt.

### 8.2. Ma trận chịu lỗi tối thiểu

| Tình huống | Cách thử | Dấu hiệu đạt |
| --- | --- | --- |
| Ảnh 404 hoặc tải chậm | Chặn một request ảnh trong Network. | Văn bản chính, alt phù hợp và chú thích không mất; bố cục không vỡ nghiêm trọng. |
| CSS ngoài không tải | Chặn stylesheet thử nghiệm. | Nội dung DOM theo thứ tự có nghĩa, liên kết/form vẫn nhận biết được. |
| JavaScript tắt | Tắt scripting rồi tải lại. | Nội dung thiết yếu và thao tác HTML căn bản vẫn hoạt động. |
| Script ngoài lỗi | Chặn file JS trong khi scripting vẫn bật. | Không xuất hiện điều khiển chưa gắn hành vi như thể đã sẵn sàng. |
| API trả lỗi | Mô phỏng endpoint lỗi theo cách kiểm thử phù hợp. | Có thông báo trạng thái, không xóa mất dữ liệu cốt lõi trước khi có bản thay. |
| Font ngoài không tải | Chặn request font. | Font dự phòng giữ chữ dễ đọc, không khiến nút/tiêu đề tràn. |
| Mạng chậm | Giới hạn băng thông/tăng độ trễ trong công cụ. | Nội dung quan trọng thấy được sớm; người dùng hiểu trang đang làm gì. |
| Offline | Mở bản self-contained hoặc thử cơ chế cache thực có triển khai. | Tính năng được công bố là offline thật sự dùng được; không nhầm cache ngẫu nhiên với bảo đảm offline. |

`<noscript>` chỉ phù hợp khi scripting không được thực thi theo chế độ môi trường; nó **không phải cơ chế phát hiện mọi file JS hoặc API lỗi**. Với các lỗi xảy ra khi scripting vẫn bật, giao diện cần thiết kế trạng thái và fallback riêng.

### 8.3. Responsive image không phải cơ chế sửa URL sai

~~~html
<img
  src="images/tai-lieu-640.jpg"
  srcset="
    images/tai-lieu-640.jpg 640w,
    images/tai-lieu-1280.jpg 1280w
  "
  sizes="(max-width: 42rem) 100vw, 42rem"
  alt="Hai người đọc sách tại bàn học nhóm"
  width="1280"
  height="800"
>
~~~

Trình duyệt có thể chọn tệp khác với `src` dựa trên `srcset` và `sizes`. Khi ảnh lỗi ở một kích thước/DPR mà ở kích thước khác không lỗi, hãy xem **URL thực sự đã chọn** qua Network hoặc thuộc tính `currentSrc`. Không kết luận cả bố cục responsive sai nếu lỗi chỉ do một biến thể ảnh chưa có trên máy chủ.

### 8.4. Tải trì hoãn và mất nội dung

Nếu ảnh hoặc iframe có `loading="lazy"`, request có thể chưa được tạo trước khi phần tử đến gần viewport. **Chưa tải** không nhất thiết là **tải lỗi**. Với nội dung quan trọng ở đầu trang, đừng thêm lazy loading chỉ theo thói quen; cần đo và kiểm tra.

Đồng thời, không đặt toàn bộ bảng, nội dung giới thiệu hoặc đường hướng dẫn chỉ trong một iframe/ảnh/API không có phương án thay thế. Việc trang có thể cuộn trong mobile không cứu được dữ liệu vốn chưa có trong HTML.

## 9. Ví dụ hoàn chỉnh: trang tự chứa để thử responsive và trình duyệt

Trang dưới đây chứa **HTML, CSS và SVG nội tuyến**, không cần tải file ngoài hay JavaScript. Nó có bố cục hai cột trên viewport rộng, một cột khi hẹp, menu có thể xuống hàng, vùng bảng cuộn ngang độc lập, một điều khiển `details` gốc và đường điều hướng nội bộ.

Dữ liệu số chỉ dùng cho bài thực hành. Lưu toàn bộ mã thành `index.html` UTF-8, mở trong trình duyệt rồi kiểm thử bằng ma trận ở mục 3. Trang hoạt động khi tắt JavaScript hoặc mất kết nối mạng; các liên kết có `href="#..."` trỏ tới `id` thực trong cùng tệp.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Ví dụ HTML responsive và kiểm thử nhiều kích thước màn hình."
    >
    <title>Thư viện học tập - Thực hành kiểm thử responsive</title>
    <style>
      *, *::before, *::after {
        box-sizing: border-box;
      }

      body {
        margin: 0;
        color: #171717;
        background: #fff;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }

      .khung {
        width: min(calc(100% - 2rem), 70rem);
        margin-inline: auto;
      }

      .bo-qua {
        position: absolute;
        left: 1rem;
        top: -10rem;
        padding: 0.5rem;
        background: #fff;
      }

      .bo-qua:focus {
        top: 0.5rem;
      }

      .dieu-huong {
        display: flex;
        flex-wrap: wrap;
        gap: 0.25rem 1rem;
        padding: 0;
        list-style: none;
      }

      .dieu-huong a {
        display: inline-block;
        padding: 0.35rem 0.25rem;
      }

      .bo-cuc {
        display: grid;
        grid-template-columns: minmax(0, 1fr) 16rem;
        gap: 1.5rem;
      }

      .bo-cuc > * {
        min-width: 0;
      }

      .anh-minh-hoa {
        display: block;
        max-width: 100%;
        height: auto;
      }

      figure {
        margin: 1rem 0;
      }

      .bang-cuon {
        width: 100%;
        overflow-x: auto;
        border: 1px solid #777;
      }

      table {
        min-width: 34rem;
        width: 100%;
        border-collapse: collapse;
      }

      caption {
        text-align: left;
        font-weight: bold;
        padding: 0.5rem;
      }

      th, td {
        border: 1px solid #777;
        padding: 0.4rem;
        text-align: left;
      }

      a, summary {
        overflow-wrap: anywhere;
      }

      :focus-visible {
        outline: 3px solid #0b57d0;
        outline-offset: 3px;
      }

      @media (max-width: 48rem) {
        .bo-cuc {
          grid-template-columns: minmax(0, 1fr);
        }
      }

      @media print {
        .bo-cuc {
          display: block;
        }
        .bang-cuon {
          overflow: visible;
        }
        table {
          min-width: 0;
        }
      }
    </style>
  </head>
  <body>
    <a class="bo-qua" href="#noi-dung">Bỏ qua điều hướng</a>

    <header class="khung">
      <p><strong>Thư viện học tập</strong></p>
      <nav aria-label="Điều hướng chính">
        <ul class="dieu-huong">
          <li><a href="#gioi-thieu">Giới thiệu</a></li>
          <li><a href="#so-lieu">Số liệu</a></li>
          <li><a href="#huong-dan">Cách tham gia</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung" class="khung">
      <h1>Hoạt động của thư viện</h1>

      <div class="bo-cuc">
        <article>
          <section id="gioi-thieu" aria-labelledby="ten-gioi-thieu">
            <h2 id="ten-gioi-thieu">Giới thiệu chương trình</h2>
            <p>
              Hoạt động tổ chức vào thứ Bảy và Chủ nhật,
              người tham dự đăng ký trực tiếp tại quầy.
              Thông tin này luôn nằm trong HTML.
            </p>

            <figure>
              <svg
                class="anh-minh-hoa"
                viewBox="0 0 320 120"
                role="img"
                aria-labelledby="ten-hinh mo-ta-hinh"
              >
                <title id="ten-hinh">Minh họa ba cuốn sách</title>
                <desc id="mo-ta-hinh">
                  Ba hình chữ nhật giống gáy sách đặt cạnh nhau.
                </desc>
                <rect x="35" y="22" width="65" height="78"
                  fill="#dbeafe" stroke="#222" />
                <rect x="122" y="12" width="65" height="88"
                  fill="#bfdbfe" stroke="#222" />
                <rect x="209" y="30" width="65" height="70"
                  fill="#93c5fd" stroke="#222" />
              </svg>
              <figcaption>
                Hình minh họa không gian học tập; nội dung chính
                không phụ thuộc hình.
              </figcaption>
            </figure>
          </section>

          <section id="so-lieu" aria-labelledby="ten-so-lieu">
            <h2 id="ten-so-lieu">Số lượt tham gia</h2>
            <p>
              Trên màn hình hẹp, bạn có thể cuộn ngang
              <strong>bên trong vùng bảng</strong> để xem đủ cột.
            </p>

            <div
              class="bang-cuon"
              role="region"
              aria-label="Bảng lượt tham gia, có thể cuộn ngang"
              tabindex="0"
            >
              <table>
                <caption>Số lượt tham gia (dữ liệu minh họa)</caption>
                <thead>
                  <tr>
                    <th scope="col">Tháng</th>
                    <th scope="col">Sáng</th>
                    <th scope="col">Chiều</th>
                    <th scope="col">Tổng</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <th scope="row">Tháng 1</th>
                    <td>12</td><td>8</td><td>20</td>
                  </tr>
                  <tr>
                    <th scope="row">Tháng 2</th>
                    <td>15</td><td>13</td><td>28</td>
                  </tr>
                  <tr>
                    <th scope="row">Tháng 3</th>
                    <td>19</td><td>16</td><td>35</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <section id="huong-dan" aria-labelledby="ten-huong-dan">
            <h2 id="ten-huong-dan">Cách tham gia</h2>
            <ol>
              <li>Đến quầy hướng dẫn trước giờ bắt đầu.</li>
              <li>Chọn hoạt động phù hợp.</li>
              <li>Nhận xác nhận trực tiếp từ nhân viên.</li>
            </ol>

            <details>
              <summary>Xem lưu ý dành cho người mới</summary>
              <p>
                Có thể mang theo một cuốn sách muốn giới thiệu.
                Không cần tạo tài khoản trực tuyến.
              </p>
            </details>
          </section>
        </article>

        <aside aria-labelledby="ten-ghi-chu">
          <h2 id="ten-ghi-chu">Ghi chú</h2>
          <p>
            Đây là trang minh họa. Không có chức năng
            đăng ký thật hoặc yêu cầu gửi dữ liệu.
          </p>
          <p>
            Hãy thử thu hẹp cửa sổ, tăng cỡ chữ
            và điều hướng bằng bàn phím.
          </p>
        </aside>
      </div>
    </main>

    <footer class="khung">
      <p>Bài thực hành HTML responsive và kiểm thử trình duyệt.</p>
    </footer>
  </body>
</html>
~~~

### 9.1. Kết quả mong đợi

| Tình huống | Kết quả hợp lý |
| --- | --- |
| Desktop rộng hơn 48rem | Vùng nội dung chính và ghi chú được trình bày hai cột. |
| Viewport hẹp dưới 48rem | Hai vùng chuyển về một cột, nội dung chính đứng trước ghi chú. |
| Bảng ở viewport hẹp | Bảng cuộn trong vùng riêng; toàn bộ trang không cần tràn ngang chỉ vì bảng. |
| Bấm Tab | Skip link xuất hiện khi focus; các liên kết, vùng bảng và `summary` nhận focus theo thứ tự đọc. |
| Bấm Enter/Space trên `summary` | Phần lưu ý mở/đóng theo hành vi HTML của trình duyệt. |
| Không có JavaScript | Tiêu đề, lịch minh họa, bảng, hướng dẫn và `details` vẫn hoạt động. |
| Mất mạng khi mở tệp cục bộ | HTML, CSS và SVG đều đã nội tuyến; không yêu cầu ảnh hoặc thư viện bên ngoài. |
| Tắt CSS | Nội dung còn trong DOM và đọc theo thứ tự `article` trước `aside`. |
| In trang | Bố cục về một cột; bảng có thể được điều chỉnh để không còn phải cuộn trong vùng nhỏ. |

### 9.2. Cách kiểm tra chính ví dụ

1. Lưu đúng một tệp `index.html`, mở bằng trình duyệt desktop.
2. Mở Responsive Mode và đặt chiều rộng khoảng 320 CSS px, 375 CSS px, 768 CSS px, 1024 CSS px và 1280 CSS px. Chúng là **mẫu thử**, không phải danh sách thiết bị.
3. Kéo thanh chiều rộng chậm qua điểm 48rem. Quan sát thay đổi hai cột → một cột có gây mất thông tin hay không.
4. Ở màn hình nhỏ, cuộn ngang **vùng bảng** và kiểm tra các cột “Sáng”, “Chiều”, “Tổng”.
5. Dùng Tab/Shift+Tab để tới menu, bảng và `details`. Xác nhận focus thấy được, không bị che.
6. Mở trên ít nhất một trình duyệt/engine khác trong ma trận được hỗ trợ; so sánh kiểu hiển thị, focus và vùng bảng.
7. Thử zoom, text scaling và chiều ngang/chiều dọc trên thiết bị phù hợp.
8. Mở Console để kiểm tra lỗi; không có mã JavaScript nên sẽ không có lỗi từ script của ví dụ.
9. Tắt CSS/JavaScript hoặc ngắt mạng để kiểm tra nội dung cốt lõi.
10. Nếu phát sinh lỗi, ghi viewport **thực**, trình duyệt và các bước tái hiện trước khi sửa.

### 9.3. Một số câu hỏi tự chẩn đoán

- Nếu bảng có cuộn ngang riêng, đó có phải lỗi không? **Không nhất thiết**; cần bảo đảm người dùng phát hiện và sử dụng được vùng cuộn.
- Nếu aside đứng dưới article trên mobile, có mất nghĩa không? **Không**, vì DOM vốn đã đặt ghi chú sau nội dung chính.
- Nếu chuyển sang hai cột ở 48rem nhưng ở 49rem tiêu đề bị ép, nên làm gì? **Điều chỉnh breakpoint hoặc cơ chế co giãn theo nội dung**, không gắn nhãn “tablet lỗi”.
- Nếu màu các hình SVG hơi khác giữa hai màn hình, đó có phải lỗi chức năng HTML? Thường không; kiểm tra nội dung, contrast và sự khác biệt nằm trong yêu cầu chấp nhận trước khi coi là blocker.
- Nếu `details` dùng được bằng chuột nhưng không dùng được bằng bàn phím trên một môi trường mục tiêu, cần ghi nhận là vấn đề tương tác nghiêm trọng và kiểm tra đúng thiết bị, phiên bản.

## 10. Kiểm tra tự động hỗ trợ, không thay thế con người

Một số hoạt động có thể tự động hóa trong môi trường dự án, ví dụ:

- Kiểm tra HTML có `meta viewport`, `lang="vi"`, tên trang và heading chính.
- Quét liên kết nội bộ `href="#id"` để tìm đích `id` thiếu hoặc trùng.
- Phát hiện ảnh thiếu `alt` và biểu mẫu thiếu nhãn rõ.
- Chạy smoke test tại nhiều viewport để tìm phần tử/cửa sổ bị tràn.
- Chụp ảnh màn hình hồi quy để phát hiện thay đổi bố cục bất thường.
- Chạy công cụ phân tích accessibility nhằm tìm lỗi có thể nhận biết bằng quy tắc.

Ví dụ một phép đo thủ công trong Console khi kiểm tra lỗi cuộn ngang toàn trang:

~~~js
const html = document.documentElement;

({
  viewportWidth: html.clientWidth,
  documentWidth: html.scrollWidth,
  mayHaveHorizontalOverflow: html.scrollWidth > html.clientWidth
});
~~~

Nếu `documentWidth > viewportWidth`, cần tìm phần tử làm tràn. Đây chỉ là **dấu hiệu sơ bộ**: scrollbar, transform, nội dung cố ý cuộn trong vùng riêng và cách trình duyệt tính kích thước có thể ảnh hưởng việc diễn giải. Đừng biến một phép so sánh thành kết luận chất lượng toàn trang.

Để tìm các phần tử đáng nghi:

~~~js
const rong = document.documentElement.clientWidth;

[...document.querySelectorAll("body *")]
  .filter((el) => {
    const rect = el.getBoundingClientRect();
    return rect.right > rong + 1 || rect.left < -1;
  })
  .slice(0, 20)
  .map((el) => ({
    tag: el.tagName.toLowerCase(),
    id: el.id,
    className: String(el.className),
    right: Math.round(el.getBoundingClientRect().right)
  }));
~~~

Phép đo này có thể báo cả phần tử **cố ý được dịch khỏi màn hình**, như skip link ẩn trước khi focus, hoặc phần tử trong một vùng cuộn riêng. Hãy xem lại từng phần tử trong **Elements/Computed** trước khi sửa; không xóa mọi phần tử có tọa độ ngoài viewport.

**Giới hạn của tự động hóa:** kiểm thử bằng máy khó đánh giá đầy đủ khả năng hiểu ngôn ngữ, chất lượng `alt` theo ngữ cảnh, mức dễ dùng của vùng cuộn, cảm giác chạm, hoặc luồng focus thực tế khi bàn phím ảo mở. Vẫn cần kiểm tra thủ công và người dùng mục tiêu khi phù hợp.

## 11. Ghi nhận lỗi và kiểm tra hồi quy

### 11.1. Một báo cáo lỗi có thể tái hiện

Một báo cáo hữu ích gồm:

| Trường | Ví dụ |
| --- | --- |
| Tiêu đề | “Bảng lượt tham gia làm trang cuộn ngang ở viewport 360 CSS px”. |
| Môi trường | Tên và phiên bản trình duyệt mục tiêu; hệ điều hành; máy thật hay giả lập. |
| Kích thước | Viewport 360×740 CSS px, zoom 100%, hướng dọc. |
| Tiền điều kiện | Trang đã tải xong; CSS đang bật; dữ liệu minh họa có đủ bốn cột. |
| Các bước | Mở trang → cuộn xuống phần Số liệu → thử cuộn ngang vùng bảng. |
| Kết quả thực tế | Toàn bộ trang bị tràn ngang, liên kết ở footer bị che. |
| Kết quả mong đợi | Chỉ vùng bảng cuộn ngang; footer và nội dung ngoài bảng giữ trong viewport. |
| Mức ảnh hưởng | Trung bình/cao tùy có mất chức năng hay thông tin cốt lõi. |
| Bằng chứng | Ảnh chụp hoặc video ngắn, DOM/CSS liên quan, lỗi Console/Network nếu có. |

Không cần ghi tên thiết bị thật nếu không cần thiết, nhưng cần đủ thông tin để một người khác **dựng lại cùng điều kiện**. Với lỗi chỉ xuất hiện khi nội dung là tiếng Việt hoặc khi chữ được phóng to, phải nêu dữ liệu và cài đặt đó.

### 11.2. Phân loại mức nghiêm trọng theo tác động

- **Nghiêm trọng:** người dùng không thể truy cập nội dung cốt lõi, không thể gửi biểu mẫu bắt buộc, điều khiển không nhận được focus, nội dung bị che kín hoặc lỗi script làm trang trắng.
- **Cần xử lý:** bảng phải cuộn cả trang, nút chạm quá sát nhau, tiêu đề/caption khó đọc, một trình duyệt mục tiêu có lỗi điều hướng.
- **Cải tiến:** sai khác nhỏ về khoảng cách, viền, sắc độ khi không ảnh hưởng khả năng đọc và chức năng.

Đây là ví dụ **mô hình phân loại**, không phải thang cố định cho mọi tổ chức. Mức ưu tiên cuối cùng còn phụ thuộc số người bị ảnh hưởng, tần suất và rủi ro nghiệp vụ.

### 11.3. Sau khi sửa phải thử cả vùng liên quan

Nếu sửa `overflow-x` của bảng, hãy kiểm tra lại:

1. Viewport hẹp từng lỗi.
2. Một viewport ngay trên breakpoint.
3. Bàn phím/focus vào vùng cuộn.
4. In hoặc chế độ CSS khác nếu có.
5. Trình duyệt mục tiêu từng bị lỗi.
6. Nội dung dài hơn và chữ phóng to.

Một sửa chữa ở mobile có thể làm mất đường viền hoặc cắt dữ liệu trên desktop; vì vậy kiểm thử hồi quy không chỉ xác nhận ca cũ đã hết lỗi.

## 12. Những lỗi thường gặp

| Nhận định hoặc cách làm sai | Vấn đề | Cách sửa |
| --- | --- | --- |
| Chỉ thử cửa sổ laptop của người viết. | Bỏ sót mobile, tablet, zoom và bàn phím ảo. | Tạo ma trận có ưu tiên và thử viewport liên tục. |
| Chọn breakpoint theo model điện thoại. | Model không mô tả chính xác CSS viewport và nội dung. | Chọn breakpoint theo độ rộng nội dung thực. |
| Nghĩ Device Mode trên desktop đã là thử Safari iPhone thật. | Engine và điều kiện phần cứng có thể khác. | Thử trình duyệt/thiết bị thực hoặc công cụ remote phù hợp. |
| Dùng viewport meta khóa zoom. | Làm giảm khả năng tiếp cận. | Dùng `width=device-width, initial-scale=1` và cho phép phóng to. |
| Dùng `width: 100vw` cộng padding rồi che tràn bằng `overflow-x: hidden`. | Nội dung có thể bị cắt mà không ai thấy. | Sửa box sizing/kích thước và phần tử gây tràn. |
| Thấy bảng cuộn ngang thì bỏ bớt cột dữ liệu quan trọng. | Mất số liệu. | Thiết kế vùng cuộn riêng, tên cột rõ và đường thao tác bằng bàn phím. |
| Đảo `order` CSS để hình thức đẹp dù DOM sai. | Screen reader/tab/CSS-off theo thứ tự khác. | Đặt DOM theo trình tự đọc đúng. |
| Dùng hiệu ứng hover để hiện liên kết quan trọng. | Thiết bị chạm và bàn phím khó truy cập. | Điều khiển luôn khám phá được, có focus/active rõ. |
| Chỉ xem ảnh chụp và bỏ qua nút/biểu mẫu. | Bố cục giống thiết kế nhưng chức năng hỏng. | Thực hiện các luồng bằng bàn phím, chuột và chạm. |
| Kết luận mọi ảnh lỗi là do CSS responsive. | Có thể `srcset` chọn URL khác bị 404. | Xem `currentSrc`, Network, status và dữ liệu thực tế. |
| Đợi `DOMContentLoaded` rồi coi mọi API và ảnh đã xong. | Dữ liệu bất đồng bộ và tài nguyên có thể còn tải. | Theo dõi trạng thái từng nguồn theo đúng vòng đời. |
| Dựa vào `noscript` để phát hiện file JS tải lỗi. | Scripting vẫn có thể đang bật. | Dùng HTML nền tảng và xử lý lỗi riêng khi script chạy thất bại. |
| Tắt `overflow` toàn trang để che popup quá rộng. | Nút hoặc thông báo có thể bị khuất không thể lấy lại. | Sửa popup và giới hạn chiều cao, kiểm thử viewport thấp. |
| Chỉ thử trên mạng nhanh và cache ấm. | Không phát hiện tài nguyên tải chậm/lỗi. | Thử mạng chậm, cache lạnh và chặn request có chủ đích. |
| Tuyên bố “mọi trình duyệt đều hỗ trợ” sau một lần chạy. | Kết luận vượt quá phạm vi thử nghiệm. | Báo đúng phiên bản, thiết bị, luồng và trạng thái đã kiểm chứng. |
| Sửa một ca nhưng không chạy hồi quy. | Dễ gây lỗi ở breakpoint hoặc engine khác. | Lặp ma trận thu gọn sau mỗi sửa liên quan. |

## 13. Bài tập thực hành

### Bài A — Chọn ma trận kiểm thử

Một cổng thông tin học tập có các yêu cầu:

- Người dùng thường đọc trên điện thoại và laptop; một số dùng tablet.
- Nhiệm vụ quan trọng là đọc bài, chuyển bài qua liên kết và tra cứu bảng tiến độ.
- Có bản mobile và desktop; hỗ trợ Android Chrome, Safari iPhone, Chrome/Edge và Firefox desktop.
- Nội dung có nhiều thuật ngữ dài và bảng 6 cột.
- Nhóm chỉ có thời gian thử sâu trên hai nhóm thiết bị, các môi trường khác dùng smoke test.

Hãy:

1. Đề xuất hai môi trường thử sâu theo tác động rủi ro.
2. Chọn tối thiểu bốn viewport mẫu và mô tả cách kiểm tra thêm quanh breakpoint.
3. Nêu ít nhất ba ca kiểm thử dùng bàn phím, zoom hoặc cảm ứng.
4. Nêu cách kiểm thử bảng 6 cột khi màn hình hẹp.
5. Trình bày cách ghi rõ giới hạn phạm vi kiểm thử mà không tuyên bố hỗ trợ toàn bộ thiết bị.

### Bài B — Tìm lỗi bố cục

~~~html
<main class="container">
  <h1>Hướng dẫn HTML</h1>
  <p>Đây là nội dung quan trọng của bài học.</p>
  <img src="images/so-do.png" alt="Sơ đồ các phần chính">
</main>
~~~

~~~css
.container {
  width: 960px;
  padding: 24px;
}
img {
  width: 900px;
  height: 400px;
}
body {
  overflow-x: hidden;
}
~~~

1. Giải thích vì sao trang dễ bị cắt ở viewport 375 CSS px.
2. Sửa CSS để container và ảnh có thể co mà không méo tỉ lệ.
3. Vì sao không nên dùng `overflow-x: hidden` trên body làm cách sửa chính?
4. Nếu ảnh không tải, thông tin quan trọng còn đọc được không? Cần thêm nội dung gì nếu sơ đồ chứa các bước mà đoạn văn chưa giải thích?
5. Thử một kích thước gần breakpoint và zoom để tìm lỗi mới.

### Bài C — Dự đoán kết quả trình duyệt và Network

Giả sử ảnh khai báo:

~~~html
<img
  src="images/so-do-640.jpg"
  srcset="images/so-do-640.jpg 640w, images/so-do-1280.jpg 1280w"
  sizes="(max-width: 42rem) 100vw, 42rem"
  alt="Sơ đồ ba bước đăng ký"
  width="1280"
  height="800"
>
~~~

Máy chủ có tệp 640w nhưng thiếu tệp 1280w.

1. Ở hai thiết bị có DPR/viewport khác nhau, trình duyệt có thể yêu cầu cùng một URL không?
2. Khi một máy nhận 404, kiểm tra `src` hay `currentSrc` hữu ích hơn để biết nguồn đã chọn?
3. `srcset` có bảo đảm tự thử file 640w nếu bản 1280w trả 404 không?
4. Giải thích vì sao nội dung ba bước cần có bằng chữ HTML ngoài `alt` nếu người dùng phải làm theo.
5. Viết mô tả bug report tối thiểu đủ để đội phát triển tái hiện.

### Bài D — Kiểm thử ví dụ hoàn chỉnh

Dùng `index.html` ở mục 9:

1. Xác nhận `meta viewport`, `lang="vi"`, `main`, `article`, `aside` và các đích liên kết.
2. Ở 320–375 CSS px, tìm vị trí bố cục một cột và thử cuộn bảng.
3. Ở 1024–1280 CSS px, xác nhận bố cục hai cột và ghi chú vẫn sau nội dung chính trong DOM.
4. Dùng bàn phím truy cập skip link, menu, vùng bảng và `summary`; có mất focus hay không?
5. Zoom 200%/400% và kiểm tra reflow, ngắt dòng, bảng và thao tác.
6. Tắt CSS, JavaScript và ngắt mạng; thông tin nào vẫn còn?
7. So sánh ít nhất hai engine/trình duyệt mục tiêu; ghi môi trường thực tế, không chỉ tên thiết bị giả lập.
8. Mở Print Preview để kiểm tra bảng và thứ tự nội dung khi in.

### Bài E — Triage và kiểm tra hồi quy

Trong thử nghiệm, nhóm ghi nhận:

- **Lỗi 1:** Ở viewport hẹp, menu che một phần `h1` nhưng người dùng vẫn có thể cuộn.
- **Lỗi 2:** Trên một trình duyệt mobile mục tiêu, nút “Gửi” của biểu mẫu bắt buộc nằm sau bàn phím ảo và không thể cuộn tới.
- **Lỗi 3:** Đường viền ở một card khác 1 px so với thiết kế nhưng nội dung và điều khiển vẫn dùng tốt.
- **Lỗi 4:** Khi API 500, danh sách tiến độ bị xóa sạch và không có thông báo; dữ liệu cơ bản vốn đã có trước lúc tải lại.

Hãy:

1. Ưu tiên các lỗi theo ảnh hưởng đến mục tiêu người dùng và giải thích.
2. Chọn chứng cứ cần ghi trong mỗi bug report.
3. Với lỗi 2, nêu ít nhất ba điều kiện tái hiện cần thử.
4. Với lỗi 4, đề xuất hành vi khi API thất bại mà nội dung cũ vẫn còn hợp lệ.
5. Sau khi sửa lỗi menu/bảng, đề xuất bộ kiểm thử hồi quy thu gọn.

### Gợi ý tự đối chiếu

**Bài A:** Có thể ưu tiên một mobile Android Chrome và một iPhone Safari để thử sâu khi người dùng chủ yếu đọc trên điện thoại; đồng thời smoke test trên Chrome/Edge/Firefox desktop và tablet. Nếu thống kê cho thấy laptop là môi trường có rủi ro lớn nhất cho bảng tiến độ, đổi thứ tự ưu tiên là hợp lý. Các viewport mẫu: 320, 375, 768 và 1280 CSS px; **quét thêm liên tục** quanh breakpoint thực của nội dung. Thử Tab/focus, text scaling/zoom, touch không hover và bảng cuộn riêng có thể thao tác bằng bàn phím. Báo đúng các môi trường đã thử.

**Bài B — CSS minh họa:**

~~~css
* {
  box-sizing: border-box;
}

.container {
  width: min(calc(100% - 2rem), 60rem);
  margin-inline: auto;
  padding: 1rem;
}

img {
  display: block;
  max-width: 100%;
  height: auto;
}
~~~

Không khóa body overflow chỉ để che lỗi. `alt` có ích cho người không thấy ảnh, nhưng nếu sơ đồ chứa các bước quan trọng, cần liệt kê các bước đó bằng HTML. Kiểm tra thêm URL tệp và trạng thái Network.

**Bài C:** URL được chọn có thể khác theo thiết bị, DPR, viewport và quyết định của trình duyệt. `currentSrc`/Network giúp xác định nguồn thực tế, không chỉ `src`. `srcset` không bảo đảm fallback sau 404, nên kiểm tra/triển khai tất cả biến thể đúng. Bug report cần URL được chọn, viewport, DPR, trình duyệt/phiên bản, status 404 và bước tái hiện.

**Bài D:** Ở khung hẹp, `.bo-cuc` chuyển về một cột; bảng có thể cuộn trong `.bang-cuon`; `article` luôn trước `aside` trong DOM. Trang tự chứa không cần mạng và không có script, do đó tắt JavaScript không làm mất nội dung. Các chức năng HTML gốc và đường `#id` vẫn cần hoạt động. Nếu môi trường nào không đáp ứng, ghi lại kết quả thực tế để sửa.

**Bài E:** Lỗi 2 và lỗi 4 thường cần ưu tiên cao do ngăn gửi biểu mẫu hoặc làm mất dữ liệu; lỗi 1 cần xử lý vì che nội dung; lỗi 3 thường là cải tiến nếu không ảnh hưởng đọc hoặc nhận diện. Với lỗi 2, thử viewport thấp, focus input, bàn phím mở, chuyển hướng dọc/ngang, scroll đến nút và zoom. Với lỗi 4, giữ dữ liệu cũ nếu còn hợp lệ, gắn trạng thái “Không cập nhật được, dữ liệu hiển thị có thể cũ” và cho thử lại nếu phù hợp; không trình bày dữ liệu như mới xác thực khi chưa cập nhật. Sau sửa, thử viewport hẹp/rộng, keyboard focus, bảng và trình duyệt bị lỗi.

## 14. Danh sách tự kiểm tra trước khi hoàn thành

- [ ] Tôi đã xác định môi trường trình duyệt/thiết bị mục tiêu bằng yêu cầu và rủi ro, không suy từ cảm tính.
- [ ] Tôi ghi rõ đâu là viewport mẫu, đâu là thiết bị/trình duyệt thật.
- [ ] HTML có `lang`, `title`, `meta viewport` và phân cấp heading đúng.
- [ ] Nội dung chính, menu, liên kết và biểu mẫu có ngữ nghĩa, thứ tự DOM dễ đọc.
- [ ] Tôi quét chiều rộng liên tục qua breakpoints thay vì chỉ thử vài mẫu điện thoại.
- [ ] Không có phần nội dung thiết yếu bị cắt ở viewport hẹp hoặc zoom lớn.
- [ ] Ảnh không méo, có `alt` phù hợp, dữ liệu quan trọng vẫn có chữ HTML.
- [ ] Bảng rộng có phương án đọc đủ cột và người dùng bàn phím có thể sử dụng vùng cuộn.
- [ ] Tôi đã thử chiều cao thấp, xoay màn hình và bàn phím ảo trên thiết bị phù hợp.
- [ ] Điều khiển không phụ thuộc hover, có focus rõ và thao tác chạm phù hợp.
- [ ] Tôi thử các trình duyệt/engine được hỗ trợ, không coi một chế độ giả lập là bằng chứng cho mọi nền tảng.
- [ ] Tôi kiểm tra Console, Network, Elements/Computed và tìm đúng nguyên nhân của lỗi.
- [ ] Nội dung cốt lõi có sẵn khi JS/CSS/ảnh/font/API lỗi hoặc mạng chậm.
- [ ] Tôi đã thử zoom, text scaling, bàn phím, ngắt mạng và Print Preview theo yêu cầu sản phẩm.
- [ ] Tôi ghi lỗi đủ bước tái hiện, môi trường, kết quả thực tế/kỳ vọng và bằng chứng.
- [ ] Sau khi sửa, tôi lặp lại các ca quan trọng để tránh hồi quy ở kích thước và trình duyệt khác.

**Ghi nhớ:** một trang “responsive” không phải là trang trông giống nhau trên mọi màn hình, mà là trang **giữ nguyên nội dung, chức năng và khả năng tiếp cận khi điều kiện hiển thị thay đổi**. Hãy bắt đầu từ HTML ngữ nghĩa, chọn ma trận trình duyệt có căn cứ, thử cả viewport hẹp/rộng, zoom, cảm ứng, bàn phím và trạng thái tài nguyên lỗi, rồi ghi lại kết quả có thể tái hiện thay vì tuyên bố tương thích chung chung.
