# Tiêu chuẩn HTML, tính năng theo môi trường và kiểm tra hỗ trợ

Trong mô-đun **WEB_HTML** thuộc chương **Nền tảng HTML**, chúng ta học cách xây dựng tài liệu có ngữ nghĩa, dễ tiếp cận: từ cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu đến nội dung đa phương tiện. Để các trang đó tiếp tục dùng được khi trình duyệt khác nhau, JavaScript bị tắt hoặc tài nguyên tải lỗi, người viết HTML cần hiểu **chuẩn quy định điều gì**, **môi trường thực sự làm được gì** và **cách kiểm chứng hai điều đó**.

## 1. Sau bài học, bạn làm được gì?

- Phân biệt HTML Living Standard với các tên phiên bản HTML trong tài liệu cũ; biết tìm nguồn quy định hành vi của phần tử và thuộc tính.
- Phân biệt tài liệu **hợp lệ theo chuẩn**, tính năng **được môi trường hỗ trợ** và trải nghiệm **thực sự sử dụng được**.
- Nhận diện các yếu tố môi trường làm thay đổi cách HTML được phân tích, tạo DOM, hiển thị và tương tác.
- Tra cứu khả năng tương thích, phát hiện tính năng khi cần và thiết kế phương án hoạt động tối thiểu khi tính năng thiếu hoặc tài nguyên lỗi.
- Kiểm tra trang bằng công cụ xác thực HTML, các trình duyệt mục tiêu, thao tác bàn phím và tình huống tải chậm.

## 2. Tiêu chuẩn HTML là gì?

Tiêu chuẩn là tập quy tắc chung để **tác giả tài liệu** và **phần mềm xử lý tài liệu** có thể phối hợp. Nó mô tả cú pháp đánh dấu, các phần tử và thuộc tính, cách trình duyệt phân tích chuỗi HTML thành DOM, cũng như hành vi gắn với nhiều tính năng như liên kết, biểu mẫu, bảng hoặc phần tử tương tác.

Ngày nay, tài liệu quy phạm trung tâm là **[HTML Living Standard của WHATWG](https://html.spec.whatwg.org/multipage/)**. “Living Standard” nghĩa là tài liệu được duy trì và cập nhật liên tục; vì vậy khi tra cứu tính năng mới, nên đọc nội dung hiện hành thay vì mặc định rằng nhãn “HTML5” trong một bài viết cũ mô tả toàn bộ chuẩn hiện tại. Các tài liệu mang tên “HTML5”, “HTML 5.1” hoặc danh mục phần tử được đóng dấu tại một thời điểm vẫn hữu ích để tìm hiểu lịch sử, nhưng có thể không phản ánh cập nhật gần đây.

Một số phần khác của nền tảng web có đặc tả riêng: giao diện DOM được mô tả trong DOM Standard; CSS chịu trách nhiệm trình bày; nhiều Web API có tiêu chuẩn riêng. Vì vậy, một giao diện trông như “tính năng HTML” có thể thực tế phụ thuộc vào **HTML + CSS + JavaScript + chính sách trình duyệt**. Khi tra cứu, cần xác định chính xác tính năng đang hỏi là phần tử, thuộc tính, phương thức DOM hay hành vi giao diện.

Ví dụ, một tài liệu tối thiểu có cấu trúc rõ ràng:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thông báo giao hàng</title>
  </head>
  <body>
    <main>
      <h1>Thông báo giao hàng</h1>
      <p>Đơn hàng sẽ được xác nhận qua email.</p>
      <a href="/tro-giup">Xem hướng dẫn</a>
    </main>
  </body>
</html>
```

`<!doctype html>` giúp trình duyệt dùng **chế độ tiêu chuẩn** (no-quirks mode) thay vì các chế độ tương thích với trang cũ; nó **không phải** khai báo phiên bản HTML cụ thể. `lang="vi"` cung cấp thông tin ngôn ngữ cho phần mềm hỗ trợ và các hệ thống xử lý văn bản. `meta charset` khai báo cách giải mã ký tự; `title` cung cấp tên tài liệu; `main`, `h1`, `p`, `a` diễn đạt cấu trúc và chức năng nội dung. Các thẻ này có ý nghĩa ngay cả khi CSS hoặc JavaScript không tải được.

### Chuẩn tác giả viết và chuẩn trình duyệt xử lý

Trình duyệt có thuật toán **phục hồi từ HTML sai cấu trúc** để các trang trên thực tế vẫn hiển thị. Điều đó không biến mã nguồn sai thành mã nguồn đúng. Chẳng hạn, khi phân tích hàng của một bảng, trình duyệt có thể tự tạo phần tử `tbody` trong DOM:

```html
<!-- Nên biểu đạt rõ cấu trúc muốn có -->
<table>
  <caption>Số đơn hàng</caption>
  <thead><tr><th scope="col">Ngày</th><th scope="col">Số đơn</th></tr></thead>
  <tbody><tr><td>12/12</td><td>18</td></tr></tbody>
</table>
```

Nếu bỏ `tbody` trong mã nguồn và viết truy vấn `document.querySelector('table > tr')`, kết quả có thể là `null` vì DOM thực tế chứa `tbody` ở giữa. Muốn biết trình duyệt **đã dựng cây gì**, hãy xem tab **Elements/Inspector** trong công cụ phát triển, thay vì chỉ nhìn View Source. Đây là một lý do quan trọng để viết HTML đúng cấu trúc và hiểu cách trình duyệt phân tích tài liệu.

## 3. Ba câu hỏi khác nhau: đúng chuẩn, được hỗ trợ, dùng được

| Câu hỏi | Nội dung cần kiểm chứng | Ví dụ |
| --- | --- | --- |
| **Đúng chuẩn (conformance)?** | Cú pháp, lồng thẻ, quan hệ phần tử và thuộc tính có tuân thủ đặc tả không? | `label` trỏ tới `id` của trường nhập; không đặt `div` bên trong `p`. |
| **Được hỗ trợ (compatibility)?** | Trình duyệt/phiên bản/môi trường có triển khai phần tử, thuộc tính hoặc API cần dùng không? | `input type="date"` có được nhận diện là kiểu `date` hay rơi về kiểu văn bản? |
| **Dùng được (usability/accessibility/resilience)?** | Người dùng có thực hiện được tác vụ với bàn phím, công nghệ hỗ trợ, mạng chậm hoặc khi script lỗi không? | Biểu mẫu vẫn gửi về máy chủ khi JavaScript không chạy. |

Ba điều kiện này **không thay thế cho nhau**. Một trang có thể vượt qua HTML validator nhưng dùng API chưa được môi trường mục tiêu hỗ trợ. Một trình duyệt có thể hiển thị đoạn mã sai chuẩn nhờ tự sửa cây DOM. Một tính năng có thể hoạt động bằng chuột nhưng thiếu nhãn hoặc thứ tự lấy nét khiến người dùng bàn phím gặp khó khăn.

Khi đánh giá một phần tử mới, hãy đặt bốn câu hỏi theo thứ tự: **ngữ nghĩa có phù hợp không → hỗ trợ ở đâu → thiếu hỗ trợ thì người dùng còn làm được gì → kiểm chứng bằng cách nào**.

## 4. HTML chạy trong những môi trường nào?

Không có một “trình duyệt duy nhất”. Cùng một tài liệu có thể được mở qua nhiều bộ máy và lớp ứng dụng khác nhau:

| Môi trường | Điều có thể thay đổi | Cách ứng xử khi phát triển |
| --- | --- | --- |
| Trình duyệt máy tính dùng các bộ máy như Blink, Gecko, WebKit | Mức hỗ trợ thuộc tính/API, giao diện điều khiển biểu mẫu, cách hiển thị mặc định | Kiểm thử trên các bộ máy thuộc tập người dùng mục tiêu. |
| Trình duyệt di động | Bàn phím ảo, hộp chọn ngày, viewport, cơ chế tải hoặc tiết kiệm dữ liệu | Kiểm tra thao tác chạm, phóng to và nhập liệu trên thiết bị thực khi có thể. |
| WebView hoặc trình duyệt nhúng trong ứng dụng | Phiên bản bộ máy, thiết lập JavaScript, điều hướng, quyền truy cập hoặc chính sách riêng | Kiểm tra ngay trong ứng dụng/phiên bản WebView mà sản phẩm sẽ dùng. |
| Tài liệu mở trong `iframe` | Quyền có thể bị hạn chế bởi `sandbox`, chính sách nhúng hoặc nguồn gốc (origin) | Kiểm tra quyền dùng form, script và điều hướng trong cấu hình nhúng thực tế. |
| Trình đọc màn hình, điều khiển bằng bàn phím, chế độ đọc | Việc diễn giải cấu trúc và tên truy cập; khả năng tiếp cận thành phần tương tác | Dùng HTML ngữ nghĩa, tên/nhãn rõ ràng và kiểm thử thao tác thực. |
| Công cụ tải trang, bộ tìm kiếm, trình tạo bản in hoặc ứng dụng email | Có thể chỉ phân tích một phần HTML, bỏ script, áp CSS khác hoặc bỏ thuộc tính | Xác định rõ mục tiêu: HTML cho trình duyệt web không mặc nhiên chạy giống HTML email hay PDF. |
| Mạng chậm, chặn tài nguyên, JavaScript lỗi | Hình ảnh, CSS, script hoặc font có thể không tải/không chạy | Đặt nội dung và đường dẫn quan trọng trong HTML; cung cấp nội dung thay thế và khả năng hoàn thành tác vụ không phụ thuộc script. |

Ngoài bộ máy và phiên bản, **ngữ cảnh bảo mật** cũng quan trọng. Một số Web API yêu cầu HTTPS hoặc quyền người dùng; Content Security Policy có thể chặn script/tài nguyên; iframe được sandbox có thể hạn chế gửi biểu mẫu. Đây là các ràng buộc của môi trường chạy, không có nghĩa cú pháp HTML tự nhiên trở thành sai chuẩn. Phân biệt nguyên nhân giúp chọn phương án xử lý đúng.

Đặc biệt, giao diện của điều khiển HTML gốc có thể khác nhau giữa hệ điều hành và trình duyệt. Ví dụ `input type="date"` có thể cung cấp hộp chọn ngày theo những cách khác nhau; hỗ trợ kiểu nhập không bảo đảm mọi người nhìn thấy cùng một lịch chọn ngày.

## 5. Một tính năng có thể “được hỗ trợ” ở nhiều mức

Khi đọc một bảng hỗ trợ trình duyệt, cần xem **đang kiểm tra lớp nào**:

1. **Nhận cú pháp:** Trình phân tích HTML nhận thuộc tính hoặc tên phần tử mà không báo lỗi cú pháp. Thuộc tính lạ cũng có thể bị bỏ qua nên riêng điều này chưa đủ.
2. **Có mô hình DOM/API:** Ví dụ phần tử có phương thức `showModal()` hay `showPopover()` phù hợp. Có phương thức không tự đảm bảo mọi hiệu ứng, thuộc tính và trạng thái đều tương đồng.
3. **Có hành vi người dùng cần:** Bàn phím, lấy nét, màn hình nhỏ, chính sách quyền và công nghệ hỗ trợ có cho phép hoàn thành tác vụ không?

Ví dụ về tình huống khi phần tử/thuộc tính không được hỗ trợ:

| Tính năng | Điều nên kiểm tra | Hướng dự phòng |
| --- | --- | --- |
| `<input type="date">` | Kiểu nhập có được nhận diện; giao diện và giá trị gửi đi có đáp ứng yêu cầu? | Trường văn bản có hướng dẫn định dạng rõ ràng; kiểm tra dữ liệu trên máy chủ. |
| `<dialog>` + `showModal()` | Có phương thức trên phần tử, xử lý mở/đóng và lấy nét phù hợp? | Cho phép truy cập cùng nội dung qua một trang hoặc vùng nội dung thông thường. |
| Thuộc tính `popover` | Có API hiển thị/ẩn và thao tác bằng bàn phím như mong đợi? | Hiển thị nội dung trong luồng tài liệu hoặc qua một liên kết đến vị trí nội dung. |
| `loading="lazy"` trên ảnh | Hành vi trì hoãn tải có hoạt động trong môi trường mục tiêu? | Ảnh vẫn có `src`, `alt`, kích thước hợp lý; nội dung vẫn có nghĩa khi ảnh không tải. |
| Các kiểu kiểm tra dữ liệu của form (`email`, `required`, ...) | Có cảnh báo/đánh dấu dữ liệu không hợp lệ và thông điệp phù hợp? | Thông báo yêu cầu trong văn bản, kiểm tra và báo lỗi tại máy chủ. |

**Lưu ý:** “Không hỗ trợ” không phải lúc nào cũng có nghĩa phần tử biến mất. Chẳng hạn, một trình duyệt không hỗ trợ kiểu `date` có thể dùng kiểu nhập văn bản thay thế. Cần quan sát **hành vi thực tế**, không suy đoán chỉ từ tên thẻ.

## 6. Quy trình tra cứu hỗ trợ trước khi dùng tính năng

Giả sử cần dùng `popover` cho phần giải thích một quy định. Một quy trình ngắn nhưng đáng tin cậy là:

1. **Mô tả yêu cầu hành vi**: người dùng mở được phần giải thích, đọc được bằng bàn phím và đóng được; nội dung này có bắt buộc để hoàn thành tác vụ không?
2. **Định danh đúng tính năng**: thuộc tính HTML `popover`, các phương thức `showPopover()`/`hidePopover()`/`togglePopover()` và những hành vi lấy nét liên quan.
3. **Đọc đặc tả/MDN** để hiểu trạng thái, ràng buộc và cách sử dụng; không chỉ sao chép đoạn mã minh họa.
4. **Xem dữ liệu tương thích** trên bảng Browser compatibility của MDN hoặc [Can I use](https://caniuse.com/). Đối chiếu *đúng tính năng*, *phiên bản trình duyệt*, *thiết bị/WebView mục tiêu* và các ghi chú “partial support”, flag hay giới hạn.
5. **Chọn phương án nền**: giữ nội dung giải thích có thể đọc được ngay trong trang; chỉ thêm chức năng bật/tắt tiện lợi ở môi trường có hỗ trợ.
6. **Thử nghiệm** trên những môi trường thật cần phục vụ, kể cả khi JavaScript không chạy, CSS bị vô hiệu hóa, thao tác bàn phím và kết nối chậm.

Các nguồn tra cứu hữu ích:

- **[WHATWG HTML Living Standard](https://html.spec.whatwg.org/multipage/)**: quy tắc và hành vi chuẩn tắc của HTML.
- **[MDN HTML](https://developer.mozilla.org/en-US/docs/Web/HTML)**: hướng dẫn sử dụng, ví dụ, ghi chú hỗ trợ và liên kết đến đặc tả.
- **[MDN Browser compatibility data](https://github.com/mdn/browser-compat-data)** và **[Can I use](https://caniuse.com/)**: dữ liệu tham khảo mức hỗ trợ trên từng nền tảng.
- **[web.dev Baseline](https://web.dev/baseline)**: thông tin hỗ trợ rộng trên nhóm trình duyệt chính, hữu ích để ưu tiên tính năng; vẫn phải đối chiếu thiết bị và yêu cầu cụ thể của sản phẩm.
- **[Nu HTML Checker](https://validator.w3.org/nu/)**: kiểm tra các vấn đề về cấu trúc và tính phù hợp của tài liệu HTML.

Các nguồn trên phục vụ **những câu hỏi khác nhau**. Validator không cho biết người dùng trên WebView cụ thể có tính năng hay không; một ô “supported” trong bảng tương thích cũng không chứng minh quy trình hoàn chỉnh đã tiếp cận được bằng bàn phím hoặc trình đọc màn hình. Vì dữ liệu hỗ trợ thay đổi theo thời gian, đừng chép một bảng phiên bản vào tài liệu nội bộ rồi coi là đúng mãi.

## 7. Phát hiện tính năng thay vì đoán từ tên trình duyệt

**Feature detection** là kiểm tra trực tiếp năng lực cần dùng trong môi trường hiện tại. Đây thường là điểm xuất phát tốt hơn so với đoán qua `navigator.userAgent`: cùng tên trình duyệt có thể có phiên bản, nền tảng và chính sách khác nhau; chuỗi user agent cũng không phải hợp đồng xác định năng lực.

Ví dụ kiểm tra khả năng nhận kiểu nhập ngày:

```js
const probe = document.createElement("input");
probe.type = "date";

const recognizesDateInput = probe.type === "date";
console.log({ recognizesDateInput });
```

Kết quả `true` cho biết trình duyệt **nhận kiểu `date`**, nhưng chưa chứng minh giao diện chọn ngày hữu ích trên mọi thiết bị. Cũng đừng kết luận từ `true` rằng không cần xử lý lỗi nhập liệu ở máy chủ.

Ví dụ kiểm tra API tương tác trên phần tử thực:

```js
const panel = document.querySelector("#chinh-sach");

if (panel && typeof panel.togglePopover === "function") {
  // Có thể thêm chức năng popover cho panel này.
} else {
  // Giữ panel như một phần nội dung thông thường của trang.
}
```

Một số lưu ý để tránh kết luận sai:

- Kiểm tra **đúng năng lực cần dùng**, không chỉ kiểm tra có đối tượng chung chung như `window.HTMLElement`.
- Với API phụ thuộc điều kiện bảo mật, quyền người dùng hoặc cấu hình nhúng, kiểm tra tồn tại là **chưa đủ**; khi thực hiện còn phải xử lý thất bại.
- Không coi một polyfill là giải pháp tự động cho mọi phần tử HTML: nhiều hành vi gốc như quản lý lấy nét, bàn phím hoặc phân tích cú pháp không thể tái tạo đầy đủ chỉ bằng vài dòng script.
- Tính năng không thiết yếu nên tăng cường dần; tác vụ chính cần có đường đi đáng tin cậy trước khi nâng cấp trải nghiệm.

## 8. Ví dụ hoàn chỉnh: trang đăng ký có phương án nền

Trang sau cần ba việc: đọc nội dung, gửi biểu mẫu, xem chính sách. HTML ban đầu đã có liên kết và biểu mẫu hoạt động theo giao thức web thông thường. JavaScript chỉ nâng cấp khu vực chính sách thành popover *nếu* môi trường cung cấp phương thức tương ứng.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Đăng ký nhận thông báo</title>
  </head>
  <body>
    <main>
      <h1>Đăng ký nhận thông báo</h1>
      <p>Điền email và ngày bạn muốn bắt đầu nhận thông báo.</p>

      <form action="/dang-ky" method="post">
        <p>
          <label for="email">Địa chỉ email</label>
          <input id="email" name="email" type="email" required>
        </p>
        <p>
          <label for="ngay">Ngày bắt đầu (YYYY-MM-DD)</label>
          <input id="ngay" name="ngay" type="date" required>
        </p>
        <button type="submit">Gửi đăng ký</button>
      </form>

      <p><a id="mo-chinh-sach" href="#chinh-sach">Xem chính sách dữ liệu</a></p>
      <section id="chinh-sach" aria-labelledby="tieu-de-chinh-sach">
        <h2 id="tieu-de-chinh-sach">Chính sách dữ liệu</h2>
        <p>Email chỉ dùng để gửi thông báo bạn đã đăng ký.</p>
      </section>
    </main>

    <script>
      const ngay = document.querySelector("#ngay");
      // Nếu không hỗ trợ type=date, input thường trở thành kiểu văn bản.
      if (ngay.type !== "date") {
        ngay.placeholder = "YYYY-MM-DD";
      }

      const link = document.querySelector("#mo-chinh-sach");
      const policy = document.querySelector("#chinh-sach");

      if (typeof policy.togglePopover === "function") {
        policy.setAttribute("popover", "auto");
        link.addEventListener("click", (event) => {
          event.preventDefault();
          policy.togglePopover();
        });
      }
    </script>
  </body>
</html>
```

**Đọc cách hoạt động theo tầng:**

- **Không có JavaScript**: `section` chứa chính sách hiển thị ngay trên trang, liên kết `#chinh-sach` đi tới phần đó; biểu mẫu gửi yêu cầu `POST /dang-ky` bằng cơ chế HTML. Ví dụ giả định **máy chủ đã triển khai** đường dẫn `/dang-ky`; nếu chưa có, biểu mẫu không tự có khả năng lưu đăng ký.
- **Có JavaScript nhưng thiếu popover**: mã không thêm thuộc tính `popover`; chính sách vẫn là nội dung thường và liên kết vẫn dùng được.
- **Có popover**: mã chỉ khi phát hiện `togglePopover()` mới bổ sung thuộc tính và hành vi mở/đóng; cần kiểm tra thao tác với bàn phím, di chuyển và trả lại điểm lấy nét trong bối cảnh sản phẩm thực tế.
- **Không hỗ trợ kiểu `date`**: trường thường rơi về kiểu văn bản, kèm gợi ý `YYYY-MM-DD`. Trình duyệt không thể thay máy chủ bảo đảm đó là một ngày hợp lệ; máy chủ phải kiểm tra định dạng, ngày thực và quy tắc nghiệp vụ rồi trả thông báo lỗi dễ hiểu.

Trong sản phẩm thực tế, đường dẫn `/dang-ky`, CSRF protection nếu có phiên đăng nhập, thông báo thành công/thất bại và cách lưu dữ liệu cần được thiết kế ở tầng ứng dụng. Các phần đó không phát sinh chỉ nhờ viết đúng HTML. Ví dụ này tập trung vào **đường đi cơ bản của tài liệu** và **tăng cường khi có năng lực**.

## 9. Khả năng chống lỗi bắt đầu từ HTML ngữ nghĩa

Một trang thường mất tính sử dụng không phải vì thiếu một tính năng lớn, mà vì tác vụ cơ bản chỉ tồn tại trong JavaScript. Hãy xem xét các lựa chọn nhỏ nhưng có tác dụng lớn:

| Nhu cầu | Nền HTML đáng tin cậy | Khi thêm tính năng nâng cao |
| --- | --- | --- |
| Điều hướng | `<a href="/don-hang">Đơn hàng</a>` | JavaScript có thể tăng tốc chuyển trang, nhưng `href` vẫn là đích thật. |
| Gửi dữ liệu | `<form action="/lien-he" method="post">` với `name` cho từng trường | AJAX có thể làm trải nghiệm mượt hơn, song xử lý máy chủ và phản hồi lỗi vẫn cần có. |
| Hình ảnh mang thông tin | `<img src="..." alt="..." width="..." height="...">` | Có thể dùng ảnh đáp ứng hoặc trì hoãn tải; `alt` mô tả thông tin, kích thước giúp giảm xê dịch bố cục. |
| Video/âm thanh có ý nghĩa | `<video controls>`, phụ đề qua `<track>` khi phù hợp, nội dung thay thế | Không giả định autoplay hoặc nguồn media nào cũng tải thành công; cung cấp bản chép lời khi cần. |
| Dữ liệu dạng bảng | `<table>` với `caption`, `th`, `scope` đúng quan hệ | CSS có thể thay đổi cách trình bày; quan hệ tiêu đề–ô dữ liệu vẫn có ý nghĩa. |
| Giải thích chi tiết | Đoạn văn, tiêu đề và liên kết phân mảnh (`#id`) | Có thể nâng cấp thành popover hoặc dialog nếu hành vi và khả năng truy cập đạt yêu cầu. |

Đừng nhầm **fallback** với việc phải tạo một giao diện giống hệt trên mọi trình duyệt. Fallback tốt giữ được **thông tin và kết quả tác vụ thiết yếu**; giao diện có thể khác nhau. Đây là nền tảng của *progressive enhancement* (tăng cường dần): bắt đầu bằng nội dung, liên kết và biểu mẫu có ý nghĩa, rồi thêm hành vi cho môi trường đủ khả năng.

## 10. Kiểm tra như thế nào để kết luận có căn cứ?

### Bước A — Kiểm tra HTML

Dùng [Nu HTML Checker](https://validator.w3.org/nu/) để kiểm tra mã nguồn hoặc URL. Đọc từng thông báo và sửa nguyên nhân: lồng phần tử sai, `id` trùng, thuộc tính đặt sai vị trí, quan hệ `label`–input không hợp lệ, thiếu thông tin quan trọng... Công cụ giúp phát hiện nhiều lỗi cấu trúc, nhưng **không có quyền bảo đảm** mọi tác vụ đều dùng được hoặc mọi nội dung đều chính xác về ngữ nghĩa.

### Bước B — Xem DOM thực tế và hành vi

Trong DevTools, mở **Elements/Inspector** để xem cây DOM sau khi trình duyệt phân tích HTML. Kiểm tra các thuộc tính, vùng nội dung, phần tử `tbody` được chèn tự động, trạng thái ẩn/hiện. Dùng **Console** để kiểm tra API mục tiêu và **Network** để quan sát các tài nguyên thất bại hoặc tải chậm. Nếu dựa vào sự kiện JavaScript, hãy thử khi file script bị chặn.

### Bước C — Kiểm thử trên tập môi trường mục tiêu

Chọn theo dữ liệu sử dụng và yêu cầu sản phẩm: ít nhất nên xét các bộ máy trình duyệt chính, di động và WebView nếu có nhúng. Kiểm tra đường đi thực tế, không chỉ trang chủ. Với biểu mẫu, thử nhập đúng/sai, gửi bằng Enter hoặc nút bấm, xác nhận giá trị thật sự tới máy chủ. Với thành phần tương tác, thử **Tab, Shift+Tab, Enter, Space, Escape** nếu phù hợp với loại điều khiển; theo dõi vị trí lấy nét và khả năng đọc tên/nội dung bằng công nghệ hỗ trợ.

### Bước D — Cố tình làm môi trường xấu đi

Thử tắt JavaScript, chặn CSS/ảnh, mô phỏng kết nối chậm hoặc mất mạng, thay kích thước viewport, phóng to văn bản. Không phải mọi tác vụ đều chạy được khi mất kết nối hoàn toàn; mục tiêu là đảm bảo lỗi xảy ra **có thể hiểu được** và thông tin quan trọng không bị mất chỉ vì một tài nguyên phụ lỗi.

Một bảng ghi nhận giúp kết luận rõ ràng hơn:

| Tình huống kiểm tra | Kết quả chấp nhận được | Dấu hiệu cần sửa |
| --- | --- | --- |
| JavaScript tắt | Đọc được chính sách, truy cập form và gửi tới máy chủ | Nút quan trọng không có đích hoặc nội dung hoàn toàn biến mất. |
| Trình duyệt không có popover | Chính sách vẫn thấy được và liên kết `#chinh-sach` hoạt động | Không thể mở/chạm tới nội dung chính sách. |
| Kiểu nhập ngày bị rơi về văn bản | Có hướng dẫn định dạng; máy chủ kiểm tra và báo lỗi rõ | Chấp nhận chuỗi vô nghĩa vì chỉ tin vào trình duyệt. |
| Dùng bàn phím | Đến được mọi hành động quan trọng, trạng thái và tiêu điểm rõ ràng | Mở được bằng chuột nhưng không thể mở/đóng bằng bàn phím. |
| Ảnh phụ bị lỗi | Văn bản và tác vụ chính còn hiểu được | Thông tin thiết yếu chỉ nằm trong ảnh không có `alt` phù hợp. |

## 11. Những ngộ nhận thường gặp

**“Chuẩn HTML có phần tử này thì mọi trình duyệt đều dùng được.”** Chuẩn mô tả cách triển khai và cách tác giả sử dụng; phiên bản, mức triển khai và điều kiện của từng môi trường vẫn khác nhau. Cần tra cứu dữ liệu hỗ trợ và thử nghiệm.

**“Validator không báo lỗi là đã xong.”** Validator kiểm tra tính phù hợp của tài liệu trong phạm vi của nó; vẫn cần kiểm tra giao diện, bàn phím, công nghệ hỗ trợ, nội dung và hoạt động máy chủ.

**“Dùng tên trình duyệt để bật tính năng là chắc chắn.”** Điều kiện từ user agent dễ sai khi phiên bản hoặc WebView thay đổi. Hãy phát hiện năng lực cụ thể và xử lý thất bại khi gọi API.

**“HTML hợp lệ thì không cần hiểu parser.”** Trình duyệt có thể sửa hoặc thêm nút DOM. Nếu mã nguồn có cấu trúc mơ hồ hoặc script giả định cây DOM khác với thực tế, tính năng sẽ lỗi ngay cả khi trang nhìn có vẻ bình thường.

**“Fallback phải có giao diện y hệt.”** Mục tiêu quan trọng hơn là người dùng vẫn tiếp cận nội dung và hoàn thành tác vụ cốt lõi. Khác biệt về hình thức điều khiển nhập ngày giữa các hệ điều hành thường là chấp nhận được nếu dữ liệu và quy trình đúng.

## 12. Thực hành: đánh giá tính tương thích cho một biểu mẫu

**Tình huống.** Một nhóm phát triển muốn làm trang đăng ký bằng HTML, có trường email, ngày bắt đầu và phần “Điều khoản”. Nhóm muốn dùng popover để xem điều khoản, nhưng sản phẩm còn chạy trong một WebView có phiên bản chưa xác định và cần tiếp tục dùng được khi script tải lỗi.

**Yêu cầu thực hiện:**

1. Viết tài liệu HTML có `lang`, `meta charset`, `title`, `main`, `h1`; tạo form với `action`, `method`, `label`, `name`, `required` và nút gửi.
2. Viết nội dung điều khoản trong một phần có `id` và tạo liên kết phân mảnh đến phần này. Sau đó chỉ bật popover khi phần tử có API cần thiết.
3. Kiểm tra trường `date` bằng JavaScript nhưng giữ hướng dẫn `YYYY-MM-DD` và quy tắc kiểm tra ở máy chủ.
4. Kiểm tra HTML bằng validator; kiểm tra DOM và Network trong DevTools; thử với JavaScript bị tắt và bằng bàn phím.
5. Lập bảng ngắn ghi **môi trường thử → tính năng → kết quả quan sát → phương án dự phòng → kết luận đạt/chưa đạt**. Đừng ghi “hỗ trợ” chỉ vì trang không báo lỗi console.

**Tự đối chiếu:** Một cách làm đạt yêu cầu sẽ cho phép đọc điều khoản qua liên kết và gửi biểu mẫu ngay cả khi popover không có; mỗi trường có nhãn, dữ liệu gửi có `name`, máy chủ nhận và kiểm tra dữ liệu thay vì phụ thuộc riêng vào kiểm tra phía trình duyệt. Nếu script lỗi làm mất toàn bộ nội dung điều khoản, hãy chuyển nội dung ấy về HTML ban đầu trước khi nâng cấp giao diện.

## Ghi nhớ

Tiêu chuẩn HTML trả lời **đánh dấu và hành vi nên được định nghĩa ra sao**; dữ liệu tương thích và kiểm thử trả lời **môi trường nào triển khai đến đâu**; kiểm thử khả năng tiếp cận và các đường dự phòng trả lời **người dùng có hoàn thành tác vụ thật hay không**. Viết tài liệu có ngữ nghĩa, dùng khả năng gốc của trình duyệt và tăng cường dần là cách nối ba câu hỏi này thành một quy trình phát triển nhất quán.
