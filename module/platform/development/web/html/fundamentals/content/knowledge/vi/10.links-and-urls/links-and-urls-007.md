# download và các giới hạn phụ thuộc nguồn hoặc phản hồi

Khi tạo một trang cung cấp tài liệu học tập, người viết HTML thường muốn người dùng nhấp vào liên kết để **tải tệp** thay vì mở tệp ngay trong tab trình duyệt. Thuộc tính `download` trên `<a>` giúp **đề xuất** hành vi tải xuống, nhưng không phải mệnh lệnh tuyệt đối: kết quả còn phụ thuộc vào **nguồn của URL (origin)**, **header HTTP do máy chủ trả về**, định dạng tệp, cấu hình trình duyệt và chính sách an toàn.

Bài này thuộc chương **Liên kết và URL** trong module **WEB_HTML**. Module hướng tới xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, đồng thời hiểu trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn hữu ích khi mạng chậm hoặc xảy ra lỗi. Vì thế, mục tiêu của bài không chỉ là viết một thuộc tính, mà còn là thiết kế liên kết tải tài liệu rõ ràng, có hành vi dự phòng và phản hồi lỗi dễ hiểu.

Sau bài học, bạn có thể:

- Viết liên kết `<a href="..." download>` đúng cú pháp và phân biệt nó với liên kết điều hướng thông thường.
- Giải thích `download` có giá trị hay không có giá trị, và tại sao tên tệp được đề xuất không phải bảo đảm.
- Phân tích sự khác biệt giữa URL **cùng nguồn**, URL **khác nguồn**, URL `blob:` và `data:`.
- Hiểu tác động của `Content-Disposition`, `Content-Type`, mã trạng thái HTTP, redirect và quyền truy cập tệp.
- Kiểm tra việc tải xuống bằng Developer Tools, dùng liên kết rõ ràng với bàn phím, và xử lý trường hợp tài nguyên không tải được.

## 1. Liên kết điều hướng và liên kết đề xuất tải xuống

Một phần tử `<a>` có `href` tạo **siêu liên kết** tới URL. Nếu không có `download`, việc kích hoạt liên kết thường khiến trình duyệt **đi tới URL** hoặc xử lý nội dung theo loại tài nguyên và phản hồi máy chủ.

```html
<!-- Liên kết điều hướng: xem tài liệu tại URL. -->
<a href="/tai-lieu/huong-dan.html">
  Đọc hướng dẫn HTML trực tuyến
</a>

<!-- Liên kết tải xuống: đề xuất lưu tệp. -->
<a href="/tai-lieu/html-cheatsheet.pdf" download>
  Tải tài liệu HTML (PDF)
</a>
```

Với `download`, trình duyệt nhận được tín hiệu rằng **tài nguyên liên kết được dùng để tải xuống**. Tuy nhiên, trình duyệt vẫn phải xét những ràng buộc và thông tin phản hồi của máy chủ, nên không có cam kết rằng mọi lần nhấp đều dẫn đến một tệp được lưu trên máy.

### 1.1. Hai cách viết download

Thuộc tính có thể xuất hiện **không có giá trị** hoặc có **giá trị là tên tệp được đề xuất**:

```html
<!-- Trình duyệt quyết định tên tệp dựa trên URL, header và thông tin khác. -->
<a href="/files/bai-1.pdf" download>Tải Bài 1</a>

<!-- Đề xuất một tên tệp dễ hiểu. -->
<a href="/files/bai-1.pdf" download="bai-hoc-html-01.pdf">
  Tải Bài 1 – PDF
</a>
```

`download` là một **thuộc tính có giá trị tùy chọn** của `<a>`. Khi viết `download=""`, cũng hiểu là có download nhưng không đề xuất tên tệp cụ thể. Khi viết `download="bai-hoc-html-01.pdf"`, giá trị được xem như **tên tệp gợi ý**.

Điều đó **không** tạo ra tệp mang tên này trên máy chủ và **không** thay đổi URL nguồn. Trình duyệt có thể sửa tên tệp để loại ký tự không hợp lệ, thay dấu phân cách đường dẫn, xử lý trùng tên hoặc ưu tiên tên do máy chủ gửi trong response header.

### 1.2. Nội dung liên kết phải dễ hiểu

`download` không làm thay đổi yêu cầu về **tên liên kết có ý nghĩa**. Với người dùng bàn phím hoặc trình đọc màn hình, văn bản của liên kết vẫn phải nói rõ tải cái gì và, khi hữu ích, nêu định dạng/dung lượng.

```html
<a href="/files/huong-dan-form.pdf"
   download="huong-dan-bieu-mau-html.pdf"
   type="application/pdf">
  Tải hướng dẫn biểu mẫu HTML (PDF, 850 KB)
</a>
```

Chú ý:

- `type="application/pdf"` là **gợi ý loại MIME** của tài nguyên liên kết, không bảo đảm máy chủ thật sự gửi tệp PDF. Kiểm tra header `Content-Type` trong phản hồi.
- Chỉ hiển thị dung lượng `850 KB` nếu đã biết số liệu đúng; với nội dung thay đổi thường xuyên, cần lấy thông tin từ quy trình xuất bản hoặc máy chủ.
- Nếu muốn người dùng **đọc trực tuyến** và cũng có lựa chọn **tải**, cung cấp hai hành động có tên phân biệt được.
- Đừng dùng thẻ `<button>` cho thao tác đơn thuần đi tới URL của tài liệu; một liên kết thực có `href` dễ dùng bằng bàn phím, có thể sao chép địa chỉ và có đường dự phòng khi JavaScript không hoạt động.

## 2. Vì sao download không phải cam kết tải xuống?

HTML cung cấp thông tin để trình duyệt xử lý liên kết, nhưng một lần tải tệp thường đi qua nhiều lớp:

1. Người dùng kích hoạt `<a>` với `href` và có thể có `download`.
2. Trình duyệt giải quyết URL đích và xác định **origin** của URL đó.
3. Trình duyệt áp dụng quy tắc hỗ trợ thuộc tính, chính sách bảo mật và ngữ cảnh điều hướng.
4. Nếu gửi yêu cầu mạng, máy chủ trả **mã trạng thái**, **header** và dữ liệu.
5. Trình duyệt quyết định hiển thị, mở bằng ứng dụng hỗ trợ, hỏi nơi lưu hoặc tải xuống; các bước này có thể khác giữa trình duyệt, hệ điều hành và cấu hình của người dùng.

Vì vậy, thuộc tính `download` chỉ là **đầu vào cho quyết định**, không phải quyền ép trình duyệt thực thi tải về bất chấp phản hồi hoặc chính sách an toàn.

### 2.1. Origin là gì?

**Origin** thường được xác định bởi bộ ba:

```text
scheme (giao thức) + host (tên miền) + port (cổng)
```

Ví dụ, giả sử trang hiện tại là `https://hoc-html.example/bai-hoc/links.html`:

| URL đích | Quan hệ với trang hiện tại | Giải thích |
| --- | --- | --- |
| `/files/huong-dan.pdf` | Cùng origin | Giải quyết thành `https://hoc-html.example/files/huong-dan.pdf`. |
| `https://hoc-html.example/files/huong-dan.pdf` | Cùng origin | Cùng giao thức, host và cổng mặc định. |
| `http://hoc-html.example/files/huong-dan.pdf` | Khác origin | Giao thức `http` khác `https`. |
| `https://static.hoc-html.example/files/huong-dan.pdf` | Khác origin | Khác host vì có tên miền phụ `static`. |
| `https://hoc-html.example:8443/files/huong-dan.pdf` | Khác origin | Cổng `8443` khác cổng mặc định HTTPS. |

Những miền `.example` trong bài chỉ là địa chỉ minh họa; chúng không đại diện cho máy chủ thực sự có sẵn để tải tệp.

Khác origin không có nghĩa là không thể **điều hướng** tới địa chỉ đó. Nó có nghĩa là thuộc tính `download` chịu thêm giới hạn, đặc biệt khi máy chủ bên ngoài không chủ động báo rằng phản hồi là tệp đính kèm.

## 3. Download với tài nguyên cùng nguồn và khác nguồn

Đối với liên kết HTTP(S), một quy tắc thực hành quan trọng là `download` được hỗ trợ đáng tin cậy nhất khi URL **cùng origin** với tài liệu hiện tại. Với URL **khác origin**, không nên kỳ vọng thuộc tính này tự ép việc tải xuống hoặc đổi tên tệp.

### 3.1. Tài nguyên cùng origin

```html
<a href="/downloads/bang-thuoc-tinh-html.pdf"
   download="bang-thuoc-tinh-html.pdf">
  Tải bảng thuộc tính HTML (PDF)
</a>
```

Giả sử tệp được máy chủ cung cấp đúng URL và trình duyệt hỗ trợ `download`. Khi người dùng kích hoạt, trình duyệt thường xử lý theo hướng tải xuống. Nếu không đặt tên trong download, trình duyệt có thể suy tên từ header hoặc đường dẫn URL.

Nhưng vẫn có ngoại lệ: người dùng có thể chặn tải, trình duyệt có thể cảnh báo tệp không an toàn, tệp có thể trả 404/403 hoặc phản hồi có header ảnh hưởng đến hành vi.

### 3.2. URL khác origin: vì sao thuộc tính có thể bị bỏ qua?

```html
<!-- Trang đang ở https://hoc-html.example -->
<a href="https://static.hoc-html.example/files/tai-lieu.pdf"
   download="tai-lieu-cua-toi.pdf">
  Tải tài liệu từ máy chủ tĩnh
</a>
```

Do host khác, đây là **liên kết cross-origin**. Trình duyệt có thể bỏ qua đề xuất tải `download` và **điều hướng tới tài liệu**, hoặc xử lý theo header mà máy chủ `static.hoc-html.example` trả về.

Lý do của giới hạn này: một website không được tùy ý quyết định rằng tài nguyên từ website khác sẽ trở thành tệp tải xuống trên thiết bị người dùng, đặc biệt khi bên cung cấp tài nguyên không đồng ý.

**Cách đáng tin cậy hơn cho tài nguyên khác origin:** Máy chủ phục vụ tệp chủ động gửi `Content-Disposition: attachment`, thường kèm tên tệp. Khi đó việc tải xuống được quyết định từ phản hồi của **nguồn sở hữu tài nguyên**, chứ không chỉ từ HTML của trang liên kết.

### 3.3. Bảng tình huống thực hành

| URL/tình huống | Thuộc tính download | Phản hồi điển hình | Điều có thể xảy ra |
| --- | --- | --- | --- |
| Cùng origin, tệp PDF hợp lệ | Có | `200 OK`, `Content-Type: application/pdf` | Trình duyệt thường tải tệp, dù PDF có thể được hỗ trợ xem trực tiếp trong bối cảnh khác. |
| Cùng origin, không có download | Không | `200 OK`, PDF | Trình duyệt có thể mở trình xem PDF thay vì tải về. |
| Khác origin, tệp PDF | Có | Không có `Content-Disposition: attachment` | Không nên dựa vào download; trình duyệt có thể mở/điều hướng tới tệp. |
| Khác origin, máy chủ yêu cầu tải | Có hoặc không | `Content-Disposition: attachment` | Trình duyệt thường xử lý phản hồi như tệp đính kèm. |
| Cùng origin, tệp không tồn tại | Có | `404 Not Found` | Không có tệp mong muốn; có thể hiện trang lỗi hoặc tải nhầm nội dung phản hồi lỗi tùy server/browser. |
| Bất kỳ URL nào yêu cầu đăng nhập | Có | `302` tới đăng nhập hoặc `401/403` | Không tải được tài liệu mong muốn khi chưa có quyền. |
| URL `blob:` hoặc `data:` được tạo hợp lệ | Có | Không giống một phản hồi HTTP tệp thông thường | Có thể tải nội dung do trang tạo, tùy hỗ trợ và chính sách trình duyệt. |

Các hàng trên mô tả **xu hướng và ràng buộc**, không phải kết quả chắc chắn trên mọi phiên bản trình duyệt. Hãy kiểm tra trên môi trường sản phẩm cần hỗ trợ.

## 4. Máy chủ kiểm soát tải tệp với Content-Disposition

Header HTTP **`Content-Disposition`** cho biết nội dung phản hồi nên được hiển thị trực tiếp hay xử lý như tệp đính kèm.

Ví dụ phản hồi khi máy chủ muốn tải tệp:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="huong-dan-html.pdf"
Content-Length: 245760

...dữ liệu nhị phân của tệp PDF...
```

Ở đây:

- `Content-Type` mô tả kiểu dữ liệu trong phản hồi; ví dụ `application/pdf`.
- `Content-Disposition: attachment` yêu cầu xử lý dưới dạng **tệp đính kèm**. Đây là tín hiệu từ máy chủ, đặc biệt quan trọng đối với liên kết khác origin.
- `filename` đề xuất tên lưu tệp.
- `Content-Length` mô tả dung lượng phản hồi tính bằng byte khi biết trước; ví dụ 245.760 byte chỉ để minh họa, không phải yêu cầu phải khai báo trong mọi phản hồi. Phản hồi dạng truyền theo luồng có thể không có header này.

Máy chủ có thể dùng `Content-Disposition: inline` khi muốn trình duyệt hiển thị trực tiếp loại tài nguyên được hỗ trợ:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: inline; filename="huong-dan-html.pdf"
```

**Tương tác giữa inline và download phụ thuộc trình duyệt.** Các phiên bản Chrome/Firefox hiện đại có thể ưu tiên `download` đối với cách xử lý `inline` trên liên kết cùng origin; những trình duyệt/phiên bản khác có thể ưu tiên header. Không xây dựng tính năng quan trọng dựa trên giả định rằng mọi trình duyệt đều ưu tiên một chiều như nhau. Nếu máy chủ thực sự muốn một URL dùng để tải, hãy trả `attachment`.

### 4.1. Tên tệp được chọn như thế nào?

Giả sử HTML viết:

```html
<a href="/exports/chuong-1" download="bai-hoc.pdf">
  Tải bài học
</a>
```

Nhưng phản hồi máy chủ có:

```http
Content-Disposition: attachment; filename="tai-lieu-chuong-1.pdf"
```

Trình duyệt thông thường **ưu tiên tên tệp từ `Content-Disposition`** hơn tên do `download` đề xuất. Khi không có tên từ header, trình duyệt mới có thể xét giá trị download, phần cuối URL và những thông tin khác. Ký tự không hợp lệ với hệ thống tệp, dấu gạch chéo hoặc tên trùng có thể được sửa; chương trình không thể bảo đảm tuyệt đối tên lưu cuối cùng.

Với tên Unicode, máy chủ có thể sử dụng tham số `filename*` theo cú pháp RFC 5987/6266 để mã hóa UTF-8:

```http
Content-Disposition: attachment; filename="tai-lieu-html.pdf"; filename*=UTF-8''tai-lieu-ti%E1%BA%BFng-Vi%E1%BB%87t.pdf
```

Ở đây `filename` là tên ASCII dự phòng; `filename*` có thể cung cấp tên tiếng Việt được mã hóa percent-encoding. Nếu cả hai tham số hợp lệ, những trình duyệt hỗ trợ `filename*` thường ưu tiên tham số đó. Để tương thích, máy chủ nên tạo header chuẩn và không đưa trực tiếp tên tệp chưa lọc từ dữ liệu người dùng vào header.

### 4.2. Content-Type không tự quyết định tên hay tải xuống

Nếu máy chủ trả:

```http
Content-Type: application/pdf
```

trình duyệt **có thể mở PDF tại chỗ** bằng trình xem tích hợp. Kiểu MIME giúp trình duyệt biết cách xử lý nội dung nhưng không phải chỉ thị bắt buộc tải. `application/octet-stream` thường được dùng cho dữ liệu nhị phân không xác định/để xử lý như dữ liệu tải về, nhưng không thay thế sự rõ ràng của `Content-Disposition: attachment` khi thiết kế một endpoint download.

Cần tránh đặt `Content-Type: application/pdf` nếu nội dung thực chất là HTML trang lỗi hoặc ZIP. Sai MIME có thể làm trình duyệt xử lý sai hoặc gây khó khăn khi kiểm tra.

### 4.3. Trách nhiệm thuộc về ai?

| Thành phần | Có thể quyết định điều gì? | Không thể bảo đảm điều gì? |
| --- | --- | --- |
| HTML `<a href download>` | Địa chỉ nguồn, tên liên kết, đề xuất tải và tên tệp. | Buộc mọi origin/trình duyệt tải bất kể phản hồi. |
| HTTP server | Quyền truy cập, trạng thái, kiểu dữ liệu, `Content-Disposition`, tên tệp, cache. | Vượt qua toàn bộ chặn tải hoặc thiết lập bảo mật của người dùng/trình duyệt. |
| Trình duyệt | Thực thi quy tắc origin, chính sách an toàn, hiển thị/hỏi lưu/đặt tên cuối cùng. | Đảm bảo máy chủ có tệp hợp lệ hoặc dữ liệu không độc hại. |
| Hệ điều hành/người dùng | Quyết định ứng dụng mở tệp, thư mục tải, quyền và hành động đối với tệp. | Bù đắp một URL lỗi hoặc nội dung trả về sai. |

## 5. Các trường hợp URL đặc biệt: blob: và data:

`download` có thể dùng với URL `blob:` và `data:` trong những trình duyệt hỗ trợ. Đây là hai trường hợp khác với việc lấy tệp HTTP(S) từ một host bên ngoài.

### 5.1. URL blob: cho dữ liệu được tạo trong trang

Khi người dùng cần tải một nội dung **do chính trang tạo ra**, ví dụ ghi chú cá nhân bằng văn bản thuần, JavaScript có thể tạo `Blob` và `object URL`.

HTML nền:

```html
<section aria-labelledby="xuat-ghi-chu">
  <h2 id="xuat-ghi-chu">Xuất ghi chú</h2>
  <p id="thong-bao-xuat">
    Tính năng xuất nội dung tự tạo cần trình duyệt hỗ trợ JavaScript.
  </p>
  <div id="lien-ket-xuat"></div>
</section>
```

JavaScript minh họa:

```javascript
const noiDung = "Ghi chú học HTML\nPhần 1: Liên kết và URL\n";
const blob = new Blob([noiDung], {
  type: "text/plain;charset=utf-8"
});

const objectURL = URL.createObjectURL(blob);
const link = document.createElement("a");
link.href = objectURL;
link.download = "ghi-chu-html.txt";
link.textContent = "Tải ghi chú (TXT)";

document.querySelector("#lien-ket-xuat").append(link);

// Giải phóng object URL khi trang bị rời khỏi.
window.addEventListener("pagehide", () => {
  URL.revokeObjectURL(objectURL);
}, { once: true });
```

Điểm quan trọng:

- `Blob` là dữ liệu được tạo trong trình duyệt; `URL.createObjectURL` tạo URL tạm tham chiếu tới dữ liệu này.
- Đường dẫn `blob:` không tương đương một URL HTTP công khai có thể chia sẻ cho người khác.
- Cần giải phóng object URL bằng `URL.revokeObjectURL` khi không còn dùng; **không thu hồi ngay trước hoặc ngay khi người dùng sắp kích hoạt liên kết** vì có thể làm việc tải thất bại.
- Tệp lớn có thể tiêu tốn bộ nhớ. Với dữ liệu lớn hoặc tài liệu dùng chung, nên cung cấp endpoint tải từ máy chủ phù hợp.
- Ví dụ chỉ có liên kết sau khi JavaScript chạy. Nếu muốn tải **một tài liệu có sẵn trên máy chủ** kể cả khi JavaScript lỗi, hãy cung cấp `<a href="/files/...">` trực tiếp trong HTML.

### 5.2. URL data: cho nội dung rất nhỏ

Có thể dùng một data URL biểu thị chuỗi dữ liệu nhỏ:

```html
<a href="data:text/plain;charset=utf-8,Xin%20chao%20HTML"
   download="loi-chao.txt">
  Tải lời chào (TXT)
</a>
```

Đây là ví dụ để hiểu cơ chế. `data:` không phù hợp để nhúng một tệp lớn vào HTML vì làm tài liệu nặng và có thể bị giới hạn kích thước, chính sách điều hướng hoặc bảo mật. Với nội dung lấy từ đầu vào người dùng, phải mã hóa dữ liệu đúng cách; không nối chuỗi tùy tiện vào URL.

### 5.3. CORS có giúp ép tải tài nguyên cross-origin không?

**Không.** CORS và thuộc tính download giải quyết **hai vấn đề khác nhau**:

- **`download`**: đề xuất trình duyệt xử lý liên kết như tệp tải xuống, có giới hạn origin/chính sách.
- **CORS**: cơ chế để script của một origin được phép **đọc phản hồi** từ origin khác qua `fetch()` hoặc API tương tự.

Một liên kết điều hướng bình thường có thể đi tới URL khác origin **không cần cấu hình CORS**. Việc một máy chủ trả `Access-Control-Allow-Origin` không tự làm `<a download>` ép tải được tệp ở origin khác.

Đối với một ứng dụng **đã được phép** đọc tài nguyên khác origin bằng CORS, script có thể tải dữ liệu bằng `fetch()`, tạo Blob rồi xuất qua object URL. Nhưng cách này đòi hỏi máy chủ cho phép đọc phản hồi, cần xử lý trạng thái lỗi, có thể tiêu tốn bộ nhớ với tệp lớn và không thay thế một endpoint tải tệp do máy chủ sở hữu. Không dùng nó để cố vượt qua chính sách truy cập của tài nguyên.

## 6. URL, redirect và phản hồi lỗi

Một liên kết download luôn phụ thuộc vào **URL thực sự trả dữ liệu**, không chỉ tên đường dẫn trong mã HTML.

### 6.1. Đường dẫn tuyệt đối theo gốc và đường dẫn tương đối

Giả sử trang hiện tại ở `https://hoc-html.example/bai-hoc/links.html`:

```html
<!-- Tính từ gốc origin -->
<a href="/files/links.pdf" download>Tải tệp A</a>

<!-- Tính từ thư mục URL hiện tại -->
<a href="files/links.pdf" download>Tải tệp B</a>
```

URL thứ nhất là `https://hoc-html.example/files/links.pdf`, URL thứ hai là `https://hoc-html.example/bai-hoc/files/links.pdf`, nếu tài liệu không có `<base href>` thay đổi URL cơ sở.

Giá trị `download="links.pdf"` chỉ đề xuất **tên tệp**, không sửa đường dẫn `href` và không tạo đường dẫn đúng khi tệp chưa tồn tại.

### 6.2. Redirect có thể đưa sang origin khác

Một URL ban đầu cùng origin có thể trả:

```http
HTTP/1.1 302 Found
Location: https://storage.hoc-html.example/private/file.pdf
```

Sau chuyển hướng, trình duyệt nhận dữ liệu từ nguồn khác. Đừng suy ra rằng thuộc tính download sẽ vẫn có hành vi giống một tệp được phục vụ trực tiếp từ cùng origin. Việc tải hay mở tài nguyên còn tùy đích cuối, header `Content-Disposition`, quyền truy cập và cách trình duyệt áp dụng chính sách.

Đối với file từ CDN hoặc dịch vụ lưu trữ, nên kiểm tra **URL cuối và response header của đích cuối**. Nếu tổ chức có quyền cấu hình máy chủ chứa tệp, đặt `Content-Disposition: attachment` trên phản hồi phù hợp thay vì dựa toàn bộ vào thuộc tính download trong HTML.

### 6.3. Khi máy chủ trả nội dung lỗi

Một số lỗi thường gặp:

| Phản hồi | Ý nghĩa | Trải nghiệm nên có |
| --- | --- | --- |
| `404 Not Found` | Không có tệp tại URL | Liên kết không dẫn tới tài liệu; cập nhật URL hoặc tạo tệp thật. |
| `403 Forbidden` | Người dùng không được quyền truy cập | Giải thích quyền cần có hoặc hướng dẫn liên hệ hỗ trợ. |
| `401 Unauthorized` | Cần xác thực | Cho phép đăng nhập qua luồng phù hợp, không gắn thông tin bí mật vào URL. |
| `302/303/307/308` | Có chuyển hướng | Kiểm tra URL đích, quyền và header tại tài nguyên cuối. |
| `500/503` | Lỗi phía máy chủ/tạm không sẵn sàng | Cung cấp thông báo lỗi và cách thử lại phù hợp. |
| `200 OK` nhưng là trang đăng nhập HTML | URL không trả tệp mong muốn | Kiểm tra `Content-Type`, nội dung, redirect hoặc cơ chế xác thực. |

Một lỗi đáng chú ý là server trả `200 OK` với trang HTML lỗi và cả header `attachment`: người dùng có thể nhận một tệp có đuôi `.pdf` nhưng nội dung thực chất không phải PDF. Kiểm tra **status, loại nội dung và dữ liệu thực** sẽ giúp phát hiện lỗi này.

Nếu người dùng không tải được, không nên chỉ hiển thị “Đã tải xong” khi họ bấm liên kết. Trang HTML thông thường không luôn biết kết quả lưu tệp ở hệ điều hành; cần tránh khẳng định thành công khi chưa có tín hiệu đáng tin cậy.

## 7. Giới hạn từ trình duyệt và bối cảnh bảo mật

Bên cạnh origin và phản hồi server, trình duyệt có thể áp dụng các hạn chế khác:

- **Chặn tải nguy hiểm:** một số loại tệp hoặc tài nguyên bị xác định có rủi ro có thể bị cảnh báo/chặn, dù HTML có `download`.
- **Quy tắc với nhiều lần tải tự động:** kích hoạt hàng loạt tải tệp không có hành động rõ ràng từ người dùng có thể bị hạn chế.
- **iframe sandbox:** một tài liệu trong `<iframe sandbox>` có thể bị chặn tải xuống nếu thiếu quyền sandbox liên quan (ví dụ `allow-downloads`), tùy cách nhúng và hỗ trợ trình duyệt.
- **Chính sách doanh nghiệp/trình duyệt:** người dùng có thể phải xác nhận, chọn thư mục hoặc bị chặn bởi quản trị thiết bị.
- **Quyền truy cập tài nguyên:** cookie đăng nhập, phiên làm việc hết hạn, URL ký có thời hạn hoặc chính sách máy chủ có thể khiến yêu cầu không lấy được tệp.
- **Kiểu dữ liệu và độ an toàn:** tên tệp được đề xuất không chứng minh nội dung an toàn. Máy chủ nên xác định quyền, loại tệp và header phù hợp.

Đừng cố vượt qua các giới hạn bảo mật này bằng cách giả lập nhấp liên tục hoặc nhúng mã tải ẩn. Với ứng dụng thực tế, hãy thiết kế một hành động tải rõ ràng có chủ ý từ người dùng và phản hồi lỗi đúng.

### 7.1. target và rel có thay thế download không?

`target="_blank"` yêu cầu mở một ngữ cảnh duyệt mới khi điều hướng, còn `rel="noopener"` giúp hạn chế quyền truy cập từ trang đích về tab nguồn. Chúng **không** phải lệnh tải tệp.

```html
<!-- Mở tài liệu để xem ở tab mới khi trình duyệt hỗ trợ. -->
<a href="/files/huong-dan.pdf" target="_blank" rel="noopener">
  Xem hướng dẫn PDF ở tab mới
</a>

<!-- Đề xuất tải tệp. -->
<a href="/files/huong-dan.pdf" download="huong-dan.pdf">
  Tải hướng dẫn PDF
</a>
```

Không cần tự động ghép `target="_blank"` với mọi `download`. Khi tài nguyên được tải thành tệp, xử lý tab mới có thể không giống một lần điều hướng thông thường.

## 8. Cách kiểm tra trong Developer Tools

Đừng chỉ nhìn mã HTML và đoán kết quả. Hãy thử một lần tải thật trên các trình duyệt/nền tảng sản phẩm cần hỗ trợ.

### 8.1. Kiểm tra theo các bước

1. **Kiểm tra liên kết trong DOM:** mở tab Elements và xác minh `href`, `download`, tên văn bản liên kết và URL cơ sở. Một `href` sai không được sửa chỉ bằng download.
2. **Kiểm tra Network:** chọn Preserve log nếu dự kiến có điều hướng hoặc redirect; kích hoạt liên kết. Xem URL được yêu cầu, mã trạng thái HTTP, chuỗi redirect, `Content-Type`, `Content-Disposition` và kích thước phản hồi.
3. **Đối chiếu origin:** so sánh scheme, host, port của trang hiện tại với URL đích hoặc URL cuối sau redirect.
4. **Kiểm tra file nhận được:** nếu tải thành công, xác minh tên, định dạng và khả năng mở tệp. Một tệp mang đuôi PDF chưa chắc chứa dữ liệu PDF hợp lệ.
5. **Thử biến thể:** thử khi bỏ `download`, khi có `attachment`, khi server trả `inline` và khi tệp nằm ở CDN khác origin.
6. **Giả lập lỗi:** trong môi trường thử nghiệm, cho URL trả 404, 403 hoặc bị chặn mạng. Đánh giá thông báo và đường dự phòng.
7. **Kiểm tra bàn phím:** dùng Tab tới liên kết, Enter để kích hoạt; xác minh văn bản liên kết đủ hiểu khi không nhìn thấy ngữ cảnh hình ảnh.

Lưu ý: một số trình duyệt xử lý tải xuống bên ngoài luồng Network thông thường hoặc sử dụng cache, nên chi tiết yêu cầu có thể khó thấy; kiểm tra trực tiếp header bằng công cụ mạng của môi trường thử nghiệm nếu cần.

### 8.2. Các ca kiểm thử tối thiểu

| Ca | Đầu vào | Mục tiêu xác minh |
| --- | --- | --- |
| A | Cùng origin, PDF, có `download` | Có thể tải và nhận tên hợp lý. |
| B | Cùng origin, PDF, bỏ `download` | Phân biệt xem trực tiếp với tải xuống. |
| C | Khác origin, PDF, chỉ có `download` | Thuộc tính không được xem là bảo đảm. |
| D | Khác origin, server trả `attachment` | Vai trò quyết định của response header. |
| E | Header có `filename` khác `download` | Kiểm tra tên tệp thực tế theo trình duyệt. |
| F | File thiếu hoặc yêu cầu đăng nhập | Không ghi nhận nhầm thao tác bấm là đã tải thành công. |
| G | Tắt JavaScript | Liên kết tệp có sẵn trong HTML vẫn hoạt động khi server phục vụ đúng. |

## 9. Xây dựng một vùng tải tài liệu hữu ích khi mạng chậm hoặc lỗi

Ví dụ trang hoàn chỉnh, ưu tiên **liên kết HTTP thật** cho các tài liệu có sẵn:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Tài liệu tham khảo HTML có thể xem hoặc tải về.">
  <title>Tài liệu HTML – Xem và tải xuống</title>
</head>
<body>
  <a href="#noi-dung">Đến nội dung chính</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Tài liệu tham khảo HTML</h1>
    <p>
      Bạn có thể đọc trực tuyến hoặc tải tài liệu để dùng sau.
      Việc tải cần có kết nối mạng tới máy chủ cung cấp tệp.
    </p>

    <section aria-labelledby="muc-tai-lieu">
      <h2 id="muc-tai-lieu">Tài liệu cơ bản</h2>

      <article>
        <h3>Tham khảo các phần tử HTML</h3>
        <p>Bảng tổng hợp các phần tử ngữ nghĩa thông dụng.</p>
        <ul>
          <li>
            <a href="/tai-lieu/phan-tu-html.html">
              Đọc tham khảo HTML trực tuyến
            </a>
          </li>
          <li>
            <a href="/downloads/phan-tu-html.pdf"
               download="tham-khao-phan-tu-html.pdf"
               type="application/pdf">
              Tải tham khảo HTML (PDF)
            </a>
          </li>
        </ul>
      </article>
    </section>

    <section aria-labelledby="ho-tro-tai">
      <h2 id="ho-tro-tai">Khi không tải được tệp</h2>
      <p>
        Hãy thử mở tài liệu trực tuyến, kiểm tra kết nối,
        hoặc liên hệ bộ phận hỗ trợ qua trang
        <a href="/ho-tro">Hỗ trợ</a>.
      </p>
    </section>
  </main>
</body>
</html>
```

Để trang này **hoạt động thật**, máy chủ phải cung cấp các URL `/tai-lieu/phan-tu-html.html`, `/downloads/phan-tu-html.pdf` và `/ho-tro`. Với URL PDF, máy chủ nên trả file đúng định dạng; nếu muốn download ổn định trên nhiều bối cảnh, có thể trả `Content-Disposition: attachment`.

Khi trình duyệt phân tích HTML, liên kết đã có `href`, tên có nghĩa và thứ tự DOM rõ ràng; nó không cần JavaScript để trở thành phần tử có thể kích hoạt. Tuy nhiên, **một liên kết HTML đúng vẫn có thể thất bại** nếu mạng, quyền truy cập hoặc phản hồi máy chủ không đúng. Nội dung giải thích và đường đọc trực tuyến giúp người dùng có phương án khác khi một tệp tải lỗi.

## 10. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `download` luôn ép mọi URL thành file tải xuống | Liên kết cross-origin có thể mở tài liệu thay vì tải | Kiểm tra origin, cấu hình `Content-Disposition: attachment` ở nguồn cung cấp. |
| Dùng `download="ten.pdf"` để mong đổi URL hoặc định dạng | Tệp có thể vẫn là HTML/ZIP dù có đuôi PDF | Kiểm tra `href`, dữ liệu và MIME thực tế. |
| Tin rằng `Content-Type: application/pdf` đồng nghĩa bắt buộc tải | PDF có thể mở bằng trình xem trình duyệt | Dùng `Content-Disposition: attachment` nếu muốn tải từ server. |
| Không kiểm tra tên file ở server | Header `filename` có thể ưu tiên hơn giá trị download | Đồng bộ tên tệp trong response với mong đợi sản phẩm. |
| Nhầm CDN là cùng origin | Khác host vẫn là cross-origin | So sánh scheme, host và port. |
| Redirect sang login/CDN nhưng chỉ kiểm tra URL ban đầu | Hành vi tải phụ thuộc đích cuối và quyền truy cập | Kiểm tra redirect và header của response cuối. |
| Tệp trả 404 nhưng nút giao diện báo “Tải thành công” | Người dùng hiểu sai trạng thái | Không xác nhận hoàn tất chỉ dựa vào sự kiện nhấp. |
| Chỉ dùng JavaScript để tạo link cho tài liệu tĩnh | Không có link khi script lỗi | Đưa `<a href>` vào HTML gốc. |
| Dùng tên “Bấm vào đây” | Người dùng không biết tải gì | Viết tên có mục đích và định dạng. |
| Tải tài nguyên lớn qua fetch rồi Blob không có lý do | Tiêu tốn bộ nhớ, thêm xử lý lỗi/CORS | Ưu tiên URL tải trực tiếp từ máy chủ được cấu hình đúng. |

## 11. Bài thực hành: liên kết tài liệu và kiểm chứng phản hồi

**Bối cảnh:** Website học HTML tại `https://hoc-html.example` có trang `/bai-hoc/lien-ket.html`. Nhóm học liệu cung cấp PDF `/downloads/huong-dan-html.pdf` trên cùng origin, một bản trên CDN `https://static.hoc-html.example/files/huong-dan-html.pdf`, và một trang HTML `/tai-lieu/huong-dan-html.html` để đọc trực tuyến. Các URL và domain trong đề chỉ là **giả định để học**; nếu thực hành trên máy thật, cần cung cấp dữ liệu và máy chủ tương ứng.

**Yêu cầu thực hiện:**

1. Viết HTML có `<!doctype html>`, `<html lang="vi">`, `<title>`, `<main>` và tiêu đề `<h1>`.
2. Tạo liên kết đọc trực tuyến và liên kết tải PDF cùng origin. Link tải dùng `download="huong-dan-html.pdf"` và có tên diễn đạt rõ nội dung.
3. Tạo một liên kết tới bản CDN khác origin. Viết một đoạn giải thích ngắn trên trang hoặc trong tài liệu thử nghiệm về lý do `download` không thể bảo đảm hành vi với URL này.
4. Nếu có máy chủ thử nghiệm, cấu hình phiên bản URL CDN trả `Content-Disposition: attachment; filename="huong-dan-html-cdn.pdf"`. Kiểm tra kết quả với và không có thuộc tính download.
5. Thử cho URL tệp cùng origin trả 404 hoặc chuyển hướng tới trang đăng nhập. Ghi nhận hành vi thực tế, không đoán rằng file sẽ luôn tải.
6. Tắt JavaScript, thử thao tác bàn phím và bảo đảm vẫn có liên kết đọc trực tuyến trong HTML.
7. Dùng tab Network đối chiếu `Content-Type`, `Content-Disposition`, status code và URL cuối sau chuyển hướng.

### Câu hỏi tự kiểm tra

1. Thuộc tính `download` không có giá trị khác gì với `download="bai-1.pdf"`?
2. Trang `https://hoc-html.example` liên kết tới `https://static.hoc-html.example`. Đây có phải cùng origin không?
3. Header nào giúp máy chủ biểu thị rằng tệp nên được tải như attachment?
4. Nếu `download="a.pdf"` nhưng server trả `filename="b.pdf"`, tên tệp nào thường được ưu tiên?
5. Việc server bật CORS có tự bảo đảm rằng `<a download>` sẽ ép tải từ CDN không?
6. Tại sao không nên thông báo “Tải thành công” ngay khi sự kiện click xảy ra?
7. Tại sao link tải tệp có sẵn trong HTML sẽ vững hơn nút phụ thuộc JavaScript để dựng link sau khi trang tải?

### Gợi ý tự đối chiếu

1. Cả hai đều biểu thị đề xuất tải; bản có giá trị còn gợi ý tên tệp.
2. Không, tên host khác nhau tạo origin khác nhau.
3. `Content-Disposition: attachment`, kèm `filename` hoặc `filename*` khi phù hợp.
4. Thông thường tên từ `Content-Disposition` của server được ưu tiên, nhưng trình duyệt có thể sửa tên cho phù hợp hệ thống.
5. Không. CORS cấp quyền cho JavaScript đọc phản hồi cross-origin; không thay thế quy tắc xử lý `download`.
6. Nhấp link chỉ khởi đầu xử lý; tải có thể bị chặn, server có thể trả lỗi hoặc người dùng có thể hủy.
7. Khi JavaScript lỗi/chưa tải, thẻ `<a href>` vẫn có thể được trình duyệt phân tích, hiển thị và kích hoạt.

## 12. Tóm tắt kiến thức

Thuộc tính `download` trên liên kết HTML là cách **đề xuất tải xuống** và có thể đề xuất tên tệp. Kết quả chịu ảnh hưởng của **origin**, **phản hồi HTTP** (nhất là `Content-Disposition`), quyền truy cập, chính sách trình duyệt và lựa chọn của người dùng. Với tệp do máy chủ kiểm soát, một URL thật cùng phản hồi `attachment` phù hợp thường đáng tin cậy hơn việc chỉ dựa vào download ở HTML. Viết tên liên kết rõ ràng, giữ khả năng đọc trực tuyến hoặc thông báo lỗi thích hợp, và kiểm tra bằng dữ liệu mạng thực tế để trang học HTML vẫn hữu ích khi tài nguyên tải chậm hoặc gặp lỗi.

