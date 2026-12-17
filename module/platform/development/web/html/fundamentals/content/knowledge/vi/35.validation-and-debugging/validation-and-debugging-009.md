# Sử dụng công cụ tự động cùng kiểm tra thủ công theo hành trình

Một trang HTML có thể **vượt qua bộ kiểm tra cú pháp** nhưng vẫn khiến người dùng không tìm thấy nút đăng ký, không biết một trường biểu mẫu bị lỗi hoặc không thể mở video khi mạng chậm. Ngược lại, một người có thể hoàn thành thao tác trên máy tính của mình nhưng ứng dụng vẫn có lỗi cấu trúc mà công cụ phát hiện được rất sớm. Vì vậy, kiểm tra chất lượng trang web không nên là cuộc lựa chọn giữa **công cụ tự động** và **kiểm tra thủ công**: hai cách này cần bổ sung cho nhau trên **cùng những hành trình người dùng cụ thể**.

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu đúng ngữ nghĩa và dễ tiếp cận: từ cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu đến nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi mạng chậm hoặc có lỗi. Ở chương **Kiểm tra và gỡ lỗi**, bài **“Sử dụng công cụ tự động cùng kiểm tra thủ công theo hành trình”** hướng dẫn thiết lập **một quy trình kiểm thử có thể lặp lại**, đặt nhiệm vụ người dùng lên trước, sau đó chọn đúng công cụ và phép kiểm tra thủ công cho từng rủi ro.

> **Nguyên tắc trung tâm:** Công cụ giúp tìm **những dấu hiệu lỗi có thể mã hóa thành quy tắc hoặc phép đo**; người kiểm thử xác nhận **ý nghĩa, thứ tự thao tác, trải nghiệm và khả năng hoàn thành nhiệm vụ**. Một báo cáo tự động “không phát hiện lỗi” không có nghĩa trang đã đáp ứng mọi yêu cầu về HTML, trợ năng, hiệu năng, bảo mật hoặc tính hữu dụng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **xác thực cú pháp HTML**, **kiểm tra tĩnh**, **kiểm tra DOM/runtime**, **kiểm thử chức năng**, **kiểm thử trợ năng**, **đo hiệu năng** và **kiểm tra an toàn**.
2. Hiểu điểm mạnh, giới hạn và nguy cơ báo sai của các công cụ như **Nu HTML Checker**, **HTMLHint/html-validate**, **axe-core/axe DevTools**, **Lighthouse**, **DevTools Network/Elements/Console/Performance** và công cụ kiểm thử trình duyệt tự động.
3. Thiết kế **hành trình người dùng** có điểm bắt đầu, mục tiêu, thao tác, kết quả kỳ vọng và trạng thái lỗi để tránh kiểm tra rời rạc từng trang.
4. Kết hợp kiểm tra **HTML nguồn** với quan sát **DOM do parser và JavaScript tạo**.
5. Tự kiểm tra điều hướng bằng **bàn phím**, tên truy cập của điều khiển, thứ tự focus và thông báo lỗi biểu mẫu.
6. Kiểm tra hình ảnh, bảng, liên kết, landmark, tiêu đề và media theo **ngữ nghĩa** chứ không chỉ theo cảnh báo của công cụ.
7. Mô phỏng **mạng chậm, tài nguyên 404, JavaScript bị tắt, CSS không tải**, màn hình nhỏ và phóng to.
8. Tạo những phép kiểm tra hồi quy đơn giản trong automation/CI mà **không tuyên bố chúng thay thế kiểm thử thủ công**.
9. Ghi lỗi với bước tái hiện, bằng chứng, mức ảnh hưởng, nguyên nhân và cách kiểm tra lại.
10. Thực hành kiểm tra một trang khóa học WEB_HTML với dữ kiện đã cho, lập ma trận kiểm thử và đối chiếu lời giải.

## 2. Tại sao phải kết hợp tự động và thủ công?

Một website có nhiều **lớp chất lượng**:

| Lớp | Câu hỏi điển hình | Cách kiểm tra phù hợp |
| --- | --- | --- |
| **Cú pháp và cấu trúc HTML** | Có ID trùng, thẻ lồng không hợp lệ, thuộc tính sai không? | Validator/linter; xem HTML nguồn và DOM. |
| **Ngữ nghĩa và tên truy cập** | Link có tên rõ; form có label đúng; bảng có caption và heading không? | Validator + axe + kiểm tra DOM/accessibility tree + người thử. |
| **Tương tác thực** | Dùng Tab/Enter/Space có đăng ký được không? Focus có bị mất? | Kiểm thử thủ công; E2E automation cho bước xác định được. |
| **Thông báo và lỗi** | Thông báo lỗi có hiểu được, đọc được, sửa được không? | Tạo lỗi thật; quan sát màn hình, bàn phím và công nghệ hỗ trợ. |
| **Tải tài nguyên** | Ảnh, CSS, JS hoặc API bị lỗi thì người dùng có còn đường đi? | Network/Console + kiểm tra lại hành trình ở trạng thái lỗi. |
| **Hiệu năng** | Nội dung chính xuất hiện khi nào, thao tác có bị kẹt? | Performance/Lighthouse/dữ liệu thực + cảm nhận thao tác có kiểm soát. |
| **Quyền riêng tư/an toàn** | URL có chứa bí mật, script ngoài có quyền gì? | Review thiết kế, Network, kiểm tra server và kiểm thử bảo mật phù hợp. |
| **Nội dung và khả năng hiểu** | Hướng dẫn đúng, từ ngữ rõ, đáp ứng mục tiêu người dùng? | Người đọc/người dùng và kiểm tra thủ công theo nhiệm vụ. |

### 2.1. Ví dụ: nút có tên nhưng chức năng không hoạt động

```html
<button type="button" aria-label="Đăng ký">
  Đăng ký
</button>
```

Một số bộ kiểm tra tự động có thể thấy **phần tử button có tên truy cập hợp lệ**. Nhưng `type="button"` **không tự gửi biểu mẫu**, và không có handler trong ví dụ. Công cụ kiểm tra trợ năng không thể kết luận **nghiệp vụ đăng ký đã thành công**.

Nếu nhiệm vụ là gửi form, cấu trúc tốt hơn thường là:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
```

Đây là **đường gửi HTML thật** ngay cả khi JavaScript không hoạt động. Tuy nhiên, form chỉ hoàn tất nhiệm vụ khi **server có endpoint phù hợp**, kiểm tra dữ liệu và trả kết quả dễ hiểu.

### 2.2. Ví dụ: alt có mặt nhưng viết sai ý nghĩa

```html
<img src="/images/table-chart.webp" alt="Hình ảnh">
```

Automated checker có thể **không phát hiện thiếu `alt`** vì thuộc tính đã hiện diện. Nhưng “Hình ảnh” không cho người dùng biết hình truyền tải thông tin gì.

Nếu ảnh là biểu đồ số lượng đăng ký, hãy cung cấp **thông tin tương đương** qua mô tả và bảng dữ liệu:

```html
<figure>
  <img
    src="/images/table-chart.webp"
    alt="Biểu đồ số học viên tăng từ 80 lên 150 trong ba tháng">
  <figcaption>
    Số học viên đăng ký minh họa theo tháng.
  </figcaption>
</figure>

<table>
  <caption>Số học viên đăng ký</caption>
  <thead>
    <tr><th scope="col">Tháng</th><th scope="col">Học viên</th></tr>
  </thead>
  <tbody>
    <tr><th scope="row">1</th><td>80</td></tr>
    <tr><th scope="row">2</th><td>110</td></tr>
    <tr><th scope="row">3</th><td>150</td></tr>
  </tbody>
</table>
```

Độ **phù hợp của mô tả** là một đánh giá ngữ nghĩa cần người đọc/đối chiếu nội dung, không thể chỉ quyết định bằng việc thấy chuỗi `alt` khác rỗng.

### 2.3. Không dùng điểm công cụ làm chứng nhận tổng thể

Một phép đo Lighthouse có thể cho điểm cao trong một lượt tải. Một bộ quét axe có thể báo không có vi phạm tự động. Một validator có thể báo không có lỗi cú pháp. **Cả ba kết quả cộng lại vẫn không tự chứng minh**:

- Toàn bộ tiêu chí WCAG đều được đáp ứng.
- Mọi hành trình hoàn thành trên bàn phím hoặc trình đọc màn hình.
- Nội dung, nhãn, bản dịch và thông báo đều dễ hiểu.
- Backend nhận đúng biểu mẫu và bảo vệ dữ liệu.
- Trạng thái mạng chậm/lỗi tài nguyên vẫn dùng được.

Nên dùng những kết quả đó làm **bằng chứng cho một phạm vi kiểm tra đã xác định**, không gọi chúng là giấy chứng nhận chất lượng toàn bộ website.

## 3. Lập bản đồ hành trình trước khi mở công cụ

**Hành trình người dùng** là chuỗi hành động có mục đích, từ một điểm bắt đầu tới một kết quả người dùng cần. Nó không đồng nghĩa danh sách các URL hoặc danh sách component.

Ví dụ với cổng học WEB_HTML:

```text
Mở trang giới thiệu
    ↓
Đọc cấu trúc khóa học
    ↓
Mở bài học / đọc bảng và hình
    ↓
Tìm một chủ đề
    ↓
Đăng ký nhận tài liệu
    ↓
Sửa dữ liệu nếu bị báo lỗi
    ↓
Nhận xác nhận hoặc hướng xử lý nếu dịch vụ lỗi
```

Khi kiểm tra, cần đi qua **toàn bộ đường thực hiện mục tiêu**. Một nút “Gửi” hợp lệ về HTML nhưng trả về lỗi server không có thông báo vẫn làm hành trình thất bại.

### 3.1. Mẫu mô tả một hành trình

Một bản mô tả đủ để người khác tái hiện nên có:

| Mục | Ví dụ |
| --- | --- |
| **ID hành trình** | `J-REGISTER` |
| **Mục tiêu** | Nhận tài liệu HTML qua email. |
| **Bắt đầu** | Trang khóa học `/khoa-hoc/html`. |
| **Điều kiện** | Người dùng chưa đăng ký; server thử nghiệm có endpoint nhận dữ liệu. |
| **Thao tác** | Mở trang, đọc mô tả, tới form, nhập email, gửi. |
| **Kết quả đúng** | Form được gửi, thông báo xác nhận dễ hiểu; không mất focus vô cớ. |
| **Biến thể lỗi** | Email rỗng, sai định dạng, server trả lỗi 500, mạng mất kết nối. |
| **Cách truy cập** | Chuột/touch, chỉ bàn phím, công nghệ hỗ trợ. |
| **Khung nhìn** | Desktop và mobile; thử phóng to khi phù hợp. |

**Phải nêu trạng thái lỗi và điều kiện đầu vào**, không chỉ đường đi lý tưởng.

### 3.2. Hành trình khác với phép kiểm tra đơn lẻ

Một rule như “mọi input có label” kiểm tra **từng node**. Một hành trình “đăng ký email” kiểm tra:

1. Người dùng có tìm thấy form không?
2. Nhãn có nói rõ yêu cầu không?
3. Thứ tự Tab có theo luồng đọc hợp lý không?
4. Nút gửi có hoạt động bằng bàn phím không?
5. Email sai được báo và sửa dễ dàng không?
6. Kết quả server được công bố, có thể tiếp tục không?

Nhiều câu trong đó **không có một rule tự động duy nhất** giải quyết đầy đủ.

### 3.3. Ưu tiên hành trình theo rủi ro

Nếu thời gian kiểm tra có hạn, ưu tiên:

- **Tác vụ thiết yếu:** đăng ký, đăng nhập, thanh toán, tìm thông tin quan trọng, gửi yêu cầu.
- **Luồng có rủi ro mất dữ liệu:** form dài, upload, thao tác không thể hoàn tác.
- **Nội dung không có đường thay thế:** biểu đồ, video có chỉ dẫn duy nhất, màn hình chỉ được tạo bằng JS.
- **Phần có nhiều trạng thái:** validation, loading, empty, success, server error.
- **Điểm nối giữa hệ thống:** điều hướng ngoài origin, redirect, API bên thứ ba.

Các trang ít rủi ro vẫn cần kiểm tra; đây là cách **sắp xếp công sức**, không phải loại bỏ trách nhiệm.

## 4. Ma trận kiểm tra: công cụ nào phù hợp với hành trình nào?

| Hành trình hoặc rủi ro | Tự động hỗ trợ | Thủ công bắt buộc bổ sung |
| --- | --- | --- |
| Mở trang và đọc nội dung | Validator, link checker, kiểm tra heading/landmark qua axe. | Đọc đúng thứ tự, cấu trúc có ý nghĩa, không có nội dung thiết yếu bị thiếu. |
| Di chuyển bằng bàn phím | Axe có thể báo vài lỗi focus/ARIA; E2E test một số bước Tab. | Tab/Shift+Tab, Enter/Space, Escape, focus visible, không mắc kẹt. |
| Gửi biểu mẫu | Validator, kiểm tra label, test submit có kịch bản. | Nhãn rõ, thông báo lỗi có thể hiểu, thông tin đã nhập được giữ, trạng thái server. |
| Đọc bảng | Validator có thể báo một số markup sai; accessibility tree. | Caption, headers, quan hệ ô phù hợp với dữ liệu thực. |
| Xem hình và media | Kiểm tra `alt`, `track`, lỗi request. | Alt có đúng ý, caption/subtitle/transcript có đầy đủ/chính xác không. |
| Tải bằng mạng chậm | Network throttling, Performance, Lighthouse. | Nội dung hiển thị đủ, người dùng hiểu trạng thái, có thể thao tác. |
| Mất script/CSS/ảnh | Network request blocking, E2E tình huống, Console. | Trang còn đọc được, form/link cốt lõi hoạt động, không có nút giả. |
| Phóng to/màn hình nhỏ | Screenshot automation/viewport tests. | Reflow, không cắt nội dung, focus, vùng chạm, đọc và hoàn thành tác vụ. |
| URL hoặc link ngoài | Validator, link checker, Network. | Link có tên rõ, đích đúng mục đích, không truyền dữ liệu nhạy cảm. |
| Nội dung nhạy cảm | Công cụ bảo mật chuyên dụng và review code/server. | Phân tích dữ liệu/phân quyền/log/đồng ý của người dùng và luồng lỗi. |

### 4.1. Phạm vi nào đủ cho một lượt phát hành?

Nên mô tả rõ:

```text
Phạm vi kiểm thử: J-LEARN, J-SEARCH, J-REGISTER
Trình duyệt: hai trình duyệt mục tiêu của dự án
Viewport: desktop 1280x800, mobile 390x844 (mô phỏng)
Đầu vào: dữ liệu giả lập, không dùng thông tin cá nhân thật
Trạng thái: bình thường, invalid form, JS lỗi, ảnh lỗi, mạng chậm
Bằng chứng: output validator, báo cáo axe, Network, screenshots, ghi chú bàn phím
Giới hạn: chưa kiểm tra backend production hoặc thiết bị assistive technology ngoài danh sách
```

Kích thước và số trình duyệt trên là **dữ kiện minh họa**, không phải bộ chuẩn bắt buộc. Chọn theo đối tượng, hệ điều hành và yêu cầu dự án.

## 5. Trước khi kiểm tra: môi trường, dữ liệu và tiêu chí đạt

Một phép kiểm tra tốt cần **tái hiện được**. Nếu mỗi lần dữ liệu máy chủ, cache và quyền tài khoản khác nhau, rất khó biết lỗi đến từ HTML, tài nguyên hay môi trường.

### 5.1. Chuẩn bị tối thiểu

1. Có bản build/trang HTML xác định được phiên bản.
2. Có URL test và dữ liệu giả lập rõ ràng.
3. Có phương thức phục hồi dữ liệu sau các lần thử submit.
4. Ghi browser, phiên bản, thiết bị, kích thước viewport.
5. Phân biệt **HTML server gửi** với **DOM đã bị JavaScript sửa**.
6. Quy định mục tiêu kiểm tra: ví dụ tìm khóa, điền form, nhận thông báo.
7. Có đường ghi lỗi và người chịu trách nhiệm sửa.

### 5.2. Không thử bằng credential thật

Các ví dụ trong bài dùng:

```text
Tên tài khoản thử: learner-demo
Email thử: demo@example.test
Mã khóa: HTML-101
```

Đây chỉ là **dữ liệu mô phỏng**. Không chạy script tự động nhằm gửi form thật hoặc tạo tải lớn trên hệ thống không được phép. Với server có dữ liệu thật, cần môi trường/staging và quyền thử nghiệm phù hợp.

### 5.3. Viết tiêu chí đạt trước khi chạy

Ví dụ tiêu chí:

```text
Khi nhập email hợp lệ và nhấn Đăng ký:
- Trình duyệt cho phép submit.
- Request tới endpoint dự kiến.
- Server trả một kết quả thử nghiệm rõ ràng.
- Người dùng nghe/đọc được xác nhận hoặc thông báo lỗi.
- Có thể quay lại hoặc tiếp tục hành trình.

Khi nhập email sai:
- Có thông báo bằng chữ, không chỉ màu đỏ.
- Trường liên quan được xác định rõ.
- Người dùng có thể sửa và gửi lại.
```

**Chưa có backend không có nghĩa “form hoạt động thành công”.** Bạn chỉ có thể xác minh phần markup, form owner và đường gửi HTML, không khẳng định hệ thống xử lý đăng ký đầu cuối.

## 6. Dùng HTML validator: kiểm tra những gì parser được yêu cầu xử lý

**Nu HTML Checker** và các validator phù hợp giúp tìm lỗi trong markup **trước khi người dùng phải gặp chúng**. Chúng đặc biệt có ích với:

- Thiếu/đóng sai thẻ, cấu trúc lồng không phù hợp.
- ID trùng trong cùng tài liệu.
- Một số thuộc tính không hợp lệ hoặc giá trị không đúng.
- Quan hệ ngữ nghĩa sai theo mô hình nội dung HTML.
- Sử dụng phần tử đã lỗi thời hoặc không đúng ngữ cảnh.

Một trình duyệt cố gắng **phục hồi lỗi HTML** để hiển thị trang, nhưng DOM sau phục hồi có thể khác ý định tác giả. Vì thế việc “trông vẫn bình thường” không chứng minh HTML hợp lệ.

### 6.1. Ví dụ `p` bị đóng sớm

```html
<p>
  Giới thiệu khóa học
  <div class="note">Đăng ký trước cuối tuần.</div>
</p>
```

`div` không phải nội dung phù hợp để nằm trong `p`. Khi parser gặp thẻ mở `div` trong một paragraph, nó có thể **đóng `p` trước**, và thẻ `</p>` ở cuối có thể gây thêm một `p` rỗng do phục hồi.

**Không nên sửa bằng CSS** để che `p` rỗng. Viết rõ:

```html
<p>Giới thiệu khóa học.</p>
<div class="note">
  <p>Đăng ký trước cuối tuần.</p>
</div>
```

Kết hợp validator với **DevTools → Elements** sẽ thấy cả lỗi trong source lẫn cây DOM thực tế.

### 6.2. Ví dụ bảng cần kiểm tra ngữ nghĩa chứ không chỉ cú pháp

```html
<table>
  <tr><td>Tháng</td><td>Học viên</td></tr>
  <tr><td>1</td><td>80</td></tr>
</table>
```

Một checker có thể không phát hiện đầy đủ rằng **hàng đầu đang đóng vai trò tiêu đề**. Nội dung này cần đánh giá bằng con người: đâu là tiêu đề hàng/cột, có cần caption không, công nghệ hỗ trợ có đọc đúng quan hệ dữ liệu không?

Markup rõ hơn:

```html
<table>
  <caption>Số học viên đăng ký theo tháng</caption>
  <thead>
    <tr>
      <th scope="col">Tháng</th>
      <th scope="col">Học viên</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">1</th>
      <td>80</td>
    </tr>
  </tbody>
</table>
```

Đây là lý do **validator pass** không tự bằng **semantic review pass**.

### 6.3. Cách kiểm tra với Nu HTML Checker

Trong một môi trường mà bạn có quyền kiểm tra:

1. Xác định tài liệu HTML cần kiểm tra ở URL, bằng upload hoặc source.
2. Mở [Nu HTML Checker](https://validator.w3.org/nu/).
3. Chọn nguồn đầu vào phù hợp; không gửi HTML có dữ liệu cá nhân/credential thật tới công cụ ngoài khi chưa được phép.
4. Chạy kiểm tra và **ghi chính xác thông báo, vị trí source**.
5. Sửa lỗi cấu trúc từ source/template gốc, không chỉ từ DOM sau khi JS sửa.
6. Chạy lại validator và quan sát **Elements** sau khi reload.

**Giới hạn:** validator làm việc trên đầu vào mà bạn cung cấp. Nếu DOM được framework tạo sau khi tải, kiểm tra HTML response ban đầu **không tự phát hiện mọi lỗi DOM runtime**. Cần bổ sung browser-based audits hoặc kiểm tra phần DOM được render.

### 6.4. Cách dùng linter trong repo

Linter HTML như **HTMLHint** hoặc **html-validate** có thể chạy trên những file/template phù hợp theo luật đã cấu hình. Nó giúp phát hiện lỗi sớm trong quá trình viết và CI.

Tuy nhiên:

- Rule set của mỗi công cụ **không giống** WHATWG validator.
- Template engine có syntax riêng có thể làm linter HTML thuần báo sai nếu chưa tích hợp đúng.
- Một file `.html` hợp lệ vẫn có thể sinh HTML **không hợp lệ khi server render dữ liệu**.
- Quy tắc style như quy ước dấu nháy/khoảng trắng là vấn đề **chất lượng code**, không phải bằng chứng tác vụ người dùng dùng được.

Linter có giá trị lớn khi **lặp được và chạy sớm**, nhưng không thay việc xem **HTML phát ra thực tế**.

### 6.5. Phân loại cảnh báo của validator

| Nhóm phát hiện | Ví dụ | Hành động tiếp |
| --- | --- | --- |
| Lỗi cú pháp/mô hình nội dung | `div` lồng trong `p`. | Sửa template HTML và kiểm tra DOM sau parse. |
| ID không duy nhất | Hai input cùng `id="email"`. | Gán ID duy nhất; kiểm tra tất cả `label for`/`aria-describedby` liên quan. |
| Thuộc tính không phù hợp | Đặt một thuộc tính của form lên tag không hỗ trợ. | Chuyển đúng phần tử/thuộc tính theo đặc tả. |
| Lỗi từ syntax template chưa render | Dấu template không thuộc HTML thuần. | Dùng plugin phù hợp hoặc validate HTML **đầu ra**, không bỏ qua tùy tiện. |
| Cảnh báo về lối viết | Cấu trúc hợp lệ nhưng có phương án tốt hơn. | Đánh giá ngữ nghĩa và nhu cầu ứng dụng. |

**Không sửa tất cả cảnh báo bằng cách xóa phần tử đang phục vụ người dùng**. Cần giữ hành vi/tác dụng mong muốn và xác nhận lại toàn bộ hành trình.

## 7. So sánh HTML nguồn, DOM hiện tại và accessibility tree

Trong DevTools, có ít nhất ba lớp quan sát khác nhau:

1. **View Source/Network Response:** mã HTML mà server gửi hoặc nguồn tài liệu ban đầu theo bối cảnh.
2. **Elements:** cây DOM **hiện tại**, đã qua parser và có thể bị JavaScript thay đổi.
3. **Accessibility tree/panel:** cách browser phơi bày tên, role, state và quan hệ tới công nghệ hỗ trợ theo quy tắc nền tảng.

Ba lớp này **không đồng nhất**.

### 7.1. Tại sao phải xem DOM?

Ví dụ:

```html
<table id="summary">
  <tr><th>Chủ đề</th><th>Thời lượng</th></tr>
  <tr><td>HTML</td><td>4 giờ</td></tr>
</table>
```

Browser HTML parser thường **tạo `tbody` ngầm**:

```text
table#summary
└── tbody
    ├── tr
    └── tr
```

Vì thế:

```js
const table = document.querySelector("#summary");

console.log(table.tBodies.length); // Thường là 1.
console.log(table.querySelector(":scope > tr")); // null.
console.log(table.rows.length); // 2.
```

Nếu CSS/JS dựa vào `table > tr`, kết quả có thể khác dự đoán từ source. Khi kiểm tra, hãy **chỉ ra node thực**, không dựa vào cách thụt lề của markup.

### 7.2. Tại sao phải xem accessibility tree?

Ví dụ hai nút:

```html
<button type="button">
  <img src="/icons/search.svg" alt="">
</button>

<button type="submit">Tìm kiếm</button>
```

Nút thứ nhất có thể **không có tên truy cập** nếu không có nội dung tên khác. Nút thứ hai có tên từ text. Khi kiểm tra:

- Nhìn **role** và **accessible name** thực được browser tính toán.
- Kiểm tra **state** nếu đó là control mở/đóng, disabled, selected...
- Xác nhận tên phản ánh **hành động thật**, không chỉ tồn tại.

Cách sửa nút icon:

```html
<button type="submit" aria-label="Tìm kiếm">
  <img src="/icons/search.svg" alt="">
</button>
```

Không thêm `aria-label` bừa vào nút đã có text rõ ràng; nhãn aria có thể **ghi đè tên truy cập** của text hiển thị và gây lệch giữa tên nhìn thấy/tên được công bố.

### 7.3. Những đoạn Console hỗ trợ debug, không phải validator độc lập

```js
// Mọi phần tử có id, so sánh xem có trùng không.
const ids = [...document.querySelectorAll("[id]")]
  .map((element) => element.id);

const duplicates = ids.filter(
  (id, index) => ids.indexOf(id) !== index
);

console.log([...new Set(duplicates)]);
```

Đây là một phép kiểm tra **đơn giản trên DOM hiện tại**, giúp tìm ID trùng, nhưng không thay toàn bộ validation. Nó không đánh giá ý nghĩa nội dung, việc ID có bị sửa sau khi bạn chạy, hoặc lỗi trong trang khác.

Một cách kiểm tra form owner:

```js
const email = document.querySelector("#email");
const submit = document.querySelector("#register-button");

console.log(email?.form?.id ?? null);
console.log(submit?.form?.id ?? null);
```

Hai kết quả nên trỏ tới **form dự kiến**, không được suy chỉ từ vị trí hình ảnh của nút trên màn hình.

### 7.4. DOM bị JavaScript sửa khác lỗi parser

Nếu một nút ban đầu có label, nhưng sau khi mở modal ứng dụng xóa `aria-label`, **HTML response gốc có thể hợp lệ** trong khi DOM runtime có lỗi. Dùng **axe/DevTools sau khi tương tác**, không chỉ kiểm tra nguồn trước khi mở modal.

Ngược lại, browser có thể tự sửa source sai thành một DOM trông hợp lệ hơn; chỉ quét DOM có thể **không báo được lỗi source**. **Hai chiều kiểm tra** đều cần.

## 8. Kiểm tra trợ năng tự động: phát hiện có phạm vi

Những bộ kiểm tra như **axe-core**, phần mở rộng **axe DevTools** hoặc các bước accessibility audit trong Lighthouse có thể phát hiện nhiều vấn đề có quy tắc rõ: một số trường không có tên, ID/ARIA reference sai, tương phản trong điều kiện đo được, landmark/role không phù hợp, v.v.

### 8.1. Lượt chạy nên có trạng thái rõ

Một trang biểu mẫu thay đổi sau khi người dùng:

1. Chưa nhập gì.
2. Gửi email rỗng.
3. Nhập email sai định dạng.
4. Gửi thành công.
5. Gặp lỗi từ server.

Nếu chỉ quét trạng thái ban đầu, bạn **chưa kiểm tra DOM thông báo lỗi** xuất hiện sau submit. Vì vậy nên chạy quét tự động **sau khi tạo từng trạng thái quan trọng**, kết hợp người dùng đi theo hành trình.

### 8.2. Quy trình với một bộ quét

1. Mở đúng trang và trạng thái.
2. Chạy quét tự động trong trình duyệt mục tiêu.
3. Ghi quy tắc, mức độ, DOM selector/node được báo và cách tái hiện.
4. Xác minh cảnh báo với **markup và hành vi thực**.
5. Sửa ở nguồn tạo DOM.
6. Quét lại cả **trạng thái trước và sau tương tác**.
7. **Dùng bàn phím và công nghệ hỗ trợ** để phát hiện phần bộ quét không thể kết luận.

Kết quả quét có thể thay đổi theo version/ruleset và browser. Không so sánh hai báo cáo khác phiên bản như thể mọi khác biệt đều do code.

### 8.3. Những điều bộ quét khó kết luận

| Vấn đề | Vì sao cần người kiểm tra? |
| --- | --- |
| `alt` mô tả đúng biểu đồ hay không | Checker có thể biết alt tồn tại, không thể luôn hiểu dữ liệu biểu đồ và ngữ cảnh bài học. |
| Link “Xem thêm” có đủ nghĩa | Phải xét nội dung xung quanh, đích điều hướng và khả năng đọc danh sách link. |
| Thứ tự Tab hợp lý | Phụ thuộc luồng tác vụ, focus sau mở/đóng và bố cục. |
| Thông báo lỗi có chỉ cách sửa | Phải hiểu người dùng cần làm gì, không chỉ có text tồn tại. |
| Caption video có chính xác | Không thể chỉ xem có `track` để khẳng định nội dung phụ đề đúng. |
| Văn bản có dễ hiểu | Phụ thuộc trình độ, ngôn ngữ, nhiệm vụ người dùng. |
| Tên nút khớp chức năng | Code có thể đặt tên “Lưu” nhưng không thực hiện lưu. |
| Trang còn dùng khi server lỗi | Cần tạo lỗi thật, đọc phản hồi và tìm đường khôi phục. |

### 8.4. Tránh “sửa” bằng ARIA khiến vấn đề khác xuất hiện

Ví dụ:

```html
<div role="button" tabindex="0">Gửi đăng ký</div>
```

Một linter đơn giản có thể xem đây là phần tử có role và khả năng focus. Nhưng `div` không tự có **hành vi của button** với Enter/Space, không tự submit form, cũng không có các trạng thái native tương ứng.

Nếu đó là nút gửi, tốt hơn:

```html
<button type="submit">Gửi đăng ký</button>
```

Nguyên tắc: **ưu tiên HTML native trước ARIA mô phỏng**. Công cụ tự động không thay công việc hiểu hành vi của phần tử.

### 8.5. Không coi số vi phạm bằng 0 là “WCAG compliant”

Báo cáo “0 automated violations” chỉ nói rằng **với trạng thái trang, môi trường và ruleset được quét**, công cụ không phát hiện các lỗi mà nó có khả năng kiểm tra. Cần kiểm tra thủ công các tiêu chí khác; tuyên bố đạt một tiêu chuẩn trợ năng cần phạm vi, phương pháp và bằng chứng đầy đủ hơn.

## 9. Lighthouse và phép đo hiệu năng: đánh giá tương đối, không kết luận chỉ từ điểm

**Lighthouse** là công cụ audit có thể cung cấp dữ liệu/đề xuất về một số mặt của trang (tùy phiên bản), trong đó có performance và accessibility. Nó hữu ích để tìm **dấu hiệu cần điều tra**, nhưng một lần chạy không thay trải nghiệm thực tế của tất cả người dùng.

### 9.1. Các yếu tố gây biến động

- Cache nóng/lạnh và trạng thái Service Worker.
- Cấu hình network/CPU, máy thử và tải nền.
- Trình duyệt, phiên bản Lighthouse và thiết bị mô phỏng.
- Nội dung thử/đăng nhập/feature flags.
- Script bên thứ ba, quảng cáo/đo lường và A/B experiments.
- Tình trạng backend và CDN.

Vì vậy đừng ghi “Lighthouse tăng 5 điểm → người dùng chắc chắn nhanh hơn 5%”.

### 9.2. Những mốc nên hiểu đúng

| Mốc | Ý nghĩa khái quát | Điều không được suy |
| --- | --- | --- |
| FCP | Một nội dung phù hợp đầu tiên được vẽ. | Tất cả nội dung đã sẵn sàng. |
| LCP | Nội dung lớn nhất đủ điều kiện được trình bày theo phép đo. | Người dùng đã hoàn thành tác vụ. |
| CLS | Mức dịch chuyển bố cục không mong muốn theo phép đo. | Không có vấn đề focus/keyboard. |
| INP | Khả năng phản hồi tương tác được đo từ trải nghiệm phù hợp. | Mọi hành trình/tác vụ đều chính xác. |
| DOMContentLoaded | Parser và những điều kiện script liên quan hoàn tất. | Ảnh/video và toàn bộ dữ liệu ngoài đã tải. |
| Load | Một mốc tải tài nguyên theo quy tắc sự kiện. | Không có request/tác vụ tiếp theo hoặc ứng dụng đã đúng. |

Một ảnh LCP tải nhanh không tự bảo đảm biểu mẫu trong vùng nhìn thấy có nhãn rõ hoặc nút submit hoạt động.

### 9.3. Cách dùng Lighthouse trong hành trình

1. Đặt mục tiêu: ví dụ người dùng nhìn thấy heading/form trước khi quyết định đăng ký.
2. Chạy baseline ở một cấu hình đã ghi nhận.
3. Quan sát các cơ hội/hành vi bị cảnh báo.
4. Dùng Network/Performance để tìm request hoặc main-thread task gây chậm.
5. Chỉ sửa một nhóm nguyên nhân, rồi **chạy lại nhiều lần** trong điều kiện tương đương.
6. Sau tối ưu, thực hiện lại **hành trình thủ công**. Một thay đổi defer/lazy-loading có thể ảnh hưởng tương tác nếu dùng sai.

### 9.4. Ví dụ tối ưu hình nhưng làm mất nội dung

Một giải pháp kém:

```html
<main id="app"></main>
<script src="/assets/render-all.js"></script>
```

Để giảm một metric, nhóm có thể vô tình trì hoãn script và để người dùng thấy trang trống khi JS lỗi. Tốt hơn là **viết heading, đoạn văn, link, form cốt lõi bằng HTML**, rồi dùng JS tăng cường, đo cả khả năng tương tác và fallback.

## 10. DevTools Network và Console: kiểm tra khi tài nguyên tải chậm hoặc lỗi

Trong WEB_HTML, **độ bền của trang** là yêu cầu rõ ràng. Kiểm tra không dừng ở kết nối nhanh với mọi file thành công.

### 10.1. Những kịch bản thực tế cần mô phỏng

| Trạng thái | Cách tạo trong môi trường thử | Cần xác minh |
| --- | --- | --- |
| Ảnh 404 | Chặn request ảnh hoặc dùng URL test không tồn tại. | `alt`/văn bản tương đương; bố cục không phá; tác vụ tiếp tục. |
| CSS 404 | Request blocking đối với stylesheet. | Nội dung và thứ tự đọc vẫn hợp lý; link/form dùng được. |
| JS 404 | Chặn file JS tăng cường. | HTML gốc không trống; không có điều khiển giả. |
| API 500 | Mock response server hoặc staging cố ý trả lỗi. | Thông báo dễ hiểu, không mất dữ liệu vô cớ, có đường thử lại. |
| Mạng chậm | DevTools throttling. | Người dùng thấy trạng thái thích hợp, không chờ mãi không có thông tin. |
| Offline | Chế độ offline trên trang thử. | Thông báo phù hợp; không hứa đã gửi khi chưa có xác nhận. |
| Font ngoài lỗi | Chặn web font. | Font fallback đọc được, bố cục không mất chữ. |

**Chỉ thử trên hệ thống mà bạn có quyền**, dùng dữ liệu giả và không làm gián đoạn người dùng khác.

### 10.2. Tab Network đọc những gì?

Quan sát trên từng request:

- URL thực tế, method và status (200, 404, 500...).
- Initiator: request do parser HTML, CSS, script hay tải trước tạo ra.
- Timing, waterfall, số byte truyền và cache.
- Request headers/response headers khi cần debug chính sách.
- Thứ tự redirect, dùng **Preserve log** nếu hành trình đổi trang.
- Request có thật sự được gửi khi người dùng nhấn nút hay không.

Với form, **không chỉ nhìn nút đổi màu** rồi kết luận request thành công. Cần xác minh endpoint và dữ liệu thử đã được server xử lý theo tiêu chí đã xác định.

### 10.3. Console giúp biết lỗi, nhưng không thay tương tác

```js
const form = document.querySelector("#registration-form");
const button = document.querySelector("#register-button");

console.log({
  formExists: form !== null,
  buttonExists: button !== null,
  formOwner: button?.form?.id ?? null
});
```

Đây là kiểm tra **trạng thái DOM hiện tại**. Nếu một handler ném exception, Console có thể cho stack trace; nhưng một trang **không có lỗi Console** vẫn có thể chứa link sai đích, nút không có handler hoặc thông báo không được công bố qua trình đọc màn hình.

### 10.4. Không mặc định 200 nghĩa chức năng hoàn thành

Một API có thể trả HTTP 200 với JSON báo lỗi nghiệp vụ, hoặc trả dữ liệu thành công nhưng ứng dụng không hiển thị xác nhận. Khi kiểm tra hành trình:

1. Xác minh HTTP response.
2. Xác minh nội dung và điều kiện nghiệp vụ được đáp ứng.
3. Xác minh người dùng được **thông báo kết quả**.
4. Xác minh có đường tiếp tục, sửa dữ liệu hoặc thử lại.

Kết quả **đầu cuối** là một chuỗi, không chỉ một status code.

## 11. Kiểm tra thủ công bằng bàn phím theo hành trình

Kiểm tra bàn phím là một phần **không thể thay bằng việc đọc HTML source**. Phần tử có `tabindex` hoặc role phù hợp chưa đủ; người dùng phải **thực sự thao tác được**.

### 11.1. Một lượt đi theo thứ tự tự nhiên

Mở trang khóa học từ đầu, sau đó:

1. Đặt focus ở đầu trang theo cách trình duyệt hỗ trợ.
2. Nhấn **Tab** để chuyển qua những điều khiển có thể focus.
3. Dùng **Shift+Tab** đi lùi, xác nhận không bỏ sót/đi vòng kỳ lạ.
4. Nhấn **Enter** trên link để điều hướng.
5. Nhấn **Enter/Space** trên button theo hành vi tương ứng.
6. Nhập vào input/select, dùng phím mũi tên khi phù hợp.
7. Mở và đóng menu/dialog nếu có; kiểm tra **Escape** khi được thiết kế cho thao tác đó.
8. Quan sát nơi focus trở về sau khi đóng thành phần tương tác.
9. Hoàn thành hoặc cố ý tạo lỗi trong biểu mẫu.

**Ghi chú:** Trình duyệt/hệ điều hành có thể có cách tập trung điều khiển đặc thù. Hãy ghi môi trường test, không cho rằng một thao tác Tab luôn hoàn toàn giống nhau ở mọi nền tảng.

### 11.2. Một trang nên có focus nhìn thấy

```css
:where(a, button, input, select, textarea):focus-visible {
  outline: 3px solid #155e75;
  outline-offset: 3px;
}
```

Một số thiết kế xóa outline:

```css
/* Phản ví dụ: loại hoàn toàn dấu focus. */
button:focus {
  outline: none;
}
```

Nếu không thay bằng dấu chỉ focus đủ rõ, người dùng bàn phím có thể **không biết mình đang ở đâu**. Kiểm tra ở cả chế độ sáng/tối, trạng thái hover và nền màu khác nhau; **không chỉ nhìn ảnh chụp khi chưa focus**.

### 11.3. Đừng tự ý dùng tabindex dương để sắp thứ tự

```html
<!-- Không nên sắp thứ tự thủ công theo số dương. -->
<a href="/lesson" tabindex="3">Bài học</a>
<button tabindex="1">Gửi</button>
<input tabindex="2">
```

Giá trị `tabindex` dương dễ tạo thứ tự focus lệch khỏi thứ tự đọc và khó bảo trì. Tốt hơn là sắp markup theo **thứ tự nội dung hợp lý**, dùng những phần tử native có khả năng focus mặc định.

### 11.4. Chỉ dùng CSS giả lập link không tạo khả năng điều hướng

```html
<span class="fake-link">Xem hướng dẫn</span>
```

Nếu CSS biến span thành chữ xanh gạch chân, người dùng vẫn không có một link thật theo HTML. Validator có thể không báo vì `span` hợp lệ, nhưng **hành trình mở tài liệu thất bại** với bàn phím hoặc công nghệ hỗ trợ.

Sửa:

```html
<a href="/huong-dan">Xem hướng dẫn</a>
```

### 11.5. Những dấu hiệu cần ghi khi thử bàn phím

| Dấu hiệu | Tác động | Bằng chứng nên ghi |
| --- | --- | --- |
| Focus không nhìn thấy | Người dùng mất vị trí. | Element hiện focus, CSS áp dụng, ảnh chụp trạng thái. |
| Focus nhảy bất ngờ | Mất luồng thao tác. | Phím vừa nhấn, node trước/sau, trạng thái DOM. |
| Bị mắc trong thành phần | Không tới bước tiếp theo. | Chuỗi Tab/Shift+Tab/Escape, component, browser. |
| Nút không hoạt động bằng phím | Tác vụ bị chặn. | Phần tử thật, key, response/event, cách khôi phục. |
| Overlay che điều khiển đang focus | Không quan sát được điều khiển. | Viewport, scroll position, ảnh chụp. |
| Nội dung mở thêm nhưng focus không tới được | Người dùng không thấy/thông báo thay đổi. | Trigger, vùng mới, role/state, đường Tab. |

**Không kết luận “đã pass bàn phím” nếu chỉ bấm Tab qua ba nút đầu rồi dừng**. Phải đi đến **kết quả cuối hành trình** và thử ít nhất một trạng thái lỗi.

## 12. Hành trình biểu mẫu: label, validation, thông báo và khôi phục

Biểu mẫu đặc biệt cần cả kiểm tra tự động và thủ công vì cấu trúc đúng chỉ là bước đầu; **dữ liệu, lỗi và kết quả** mới quyết định người dùng có hoàn thành hay không.

### 12.1. Nhãn phải thực sự liên kết

```html
<!-- Lỗi: for không trỏ tới id tồn tại. -->
<label for="user-email">Email nhận tài liệu</label>
<input id="email" name="email" type="email">
```

Một bộ kiểm tra có thể phát hiện lỗi label, nhưng người kiểm thử vẫn cần hỏi **“Email nhận tài liệu” có đủ rõ mục đích trường không?**.

Sửa:

```html
<label for="user-email">Email nhận tài liệu</label>
<input
  id="user-email"
  name="email"
  type="email"
  autocomplete="email"
  required>
```

### 12.2. Mô tả bổ sung có quan hệ đúng

```html
<label for="registration-code">Mã đăng ký</label>
<p id="code-help">
  Mã gồm 6 ký tự chữ cái hoặc chữ số.
</p>
<input
  id="registration-code"
  name="code"
  type="text"
  minlength="6"
  maxlength="6"
  aria-describedby="code-help">
```

`aria-describedby` giúp nối input với phần giải thích. Nó **không thay `label`**. Nếu quy tắc thực sự chỉ cho phép chữ/số, hãy bổ sung kiểm tra phù hợp **trên server** và ràng buộc client khi cần; `minlength`/`maxlength` chỉ giới hạn độ dài, không tự đảm bảo loại ký tự.

### 12.3. Validation của browser chưa thay thông báo nghiệp vụ

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Đăng ký</button>
</form>
```

Browser có thể chặn submit khi input rỗng hoặc không phù hợp kiểu email, nhưng server vẫn phải:

- Kiểm tra dữ liệu đầu vào.
- Kiểm soát phiên/quyền theo nghiệp vụ.
- Xử lý email đã đăng ký, giới hạn tần suất và lỗi server.
- Trả thông báo rõ mà không tiết lộ dữ liệu nhạy cảm.

Hành trình thủ công cần thử **rỗng → định dạng sai → định dạng hợp lệ → lỗi từ server → thành công**, không chỉ nhập một email thành công.

### 12.4. Thông báo lỗi không được chỉ dùng màu

Phản ví dụ:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email" class="red-border">
```

Một viền đỏ có thể dễ thấy với một số người nhưng không đủ chỉ ra:

- Trường nào đang lỗi?
- Vì sao lỗi?
- Người dùng phải sửa gì?
- Thông báo lỗi được công bố với công nghệ hỗ trợ như thế nào?

Mẫu minh họa **trạng thái đã có lỗi** từ phía server:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email nhận tài liệu</label>
  <p id="email-help">Nhập địa chỉ email mà bạn có thể truy cập.</p>
  <input
    id="email"
    name="email"
    type="email"
    value="not-an-email"
    aria-invalid="true"
    aria-describedby="email-help email-error">
  <p id="email-error">
    Email chưa đúng định dạng. Ví dụ: hocvien@example.test.
  </p>
  <button type="submit">Gửi lại</button>
</form>
```

Đây chỉ là **một trạng thái lỗi tĩnh để minh họa**. Với luồng thực, app phải quản lý focus/summary, cập nhật trạng thái `aria-invalid` và liên kết mô tả đúng, đồng thời không in dữ liệu nhạy cảm vào HTML vượt nhu cầu. `aria-invalid` chỉ báo trạng thái, **không làm browser tự kiểm tra nghiệp vụ**.

### 12.5. Cách kiểm tra bằng bàn phím và công nghệ hỗ trợ

1. Tìm form từ nội dung/heading liên quan.
2. Tab tới input: kiểm tra tên “Email nhận tài liệu”.
3. Xác nhận hướng dẫn “Nhập địa chỉ email…” được liên kết khi đọc phù hợp.
4. Thử gửi sai: biết trường nào lỗi và có cách sửa không?
5. Kiểm tra thông báo hiển thị bằng chữ, không chỉ màu/icon.
6. Kiểm tra focus được chuyển/giữ **có chủ đích**, không làm mất vị trí.
7. Sửa dữ liệu và gửi lại.
8. Khi thành công, đọc được xác nhận và bước tiếp theo.
9. Khi server lỗi, dữ liệu hợp lý có được giữ/khôi phục không?
10. Tắt JS: form HTML cơ bản còn đường gửi và phản hồi server hay không?

**Không có một cách xử lý focus duy nhất cho mọi form.** Với form ngắn, giữ focus và mô tả lỗi có thể hợp lý; với form dài, chuyển focus tới error summary hoặc trường đầu lỗi có thể tốt hơn. Quyết định phải dựa trên luồng người dùng, đảm bảo không gây mất định hướng và kiểm tra thực tế.

### 12.6. Luồng xác nhận không nên chỉ thay đổi màu nút

Ví dụ nếu server xử lý xong:

```html
<main>
  <h1>Đăng ký thành công</h1>
  <p>
    Yêu cầu nhận tài liệu đã được ghi nhận.
    Vui lòng kiểm tra email trong hộp thư.
  </p>
  <a href="/khoa-hoc/html">Quay lại khóa HTML</a>
</main>
```

Kết quả có **heading, thông điệp và đường tiếp tục**, dùng được khi JS không chạy. Nếu ứng dụng giữ nguyên trang và cập nhật thông điệp động, cần kiểm tra cách thông điệp được **công bố** trong thời điểm cập nhật, không chỉ việc text có hiện trong DOM.

## 13. Công nghệ hỗ trợ: kiểm tra ý nghĩa khi đọc, không chỉ cây node

Kiểm tra trình đọc màn hình có ích nhưng cần thực hiện **có kịch bản và trên thiết bị/phần mềm thực phù hợp**, không chỉ dùng accessibility panel làm giả trình đọc.

### 13.1. Một lượt kiểm tra có cấu trúc

Với một trang khóa học:

1. Nghe/đọc **tiêu đề tài liệu** và ngôn ngữ.
2. Di chuyển qua danh sách **heading**, có tìm thấy h1 và các h2 mô tả nội dung không?
3. Di chuyển qua **landmark** như navigation và main.
4. Xem **danh sách liên kết**: những tên “Đọc giáo trình”, “Đăng ký” có đủ nghĩa không?
5. Di chuyển tới form: tên, loại điều khiển và mô tả được công bố thế nào?
6. Tới bảng: caption và header hàng/cột có giúp hiểu dữ liệu không?
7. Đọc hình: alt phản ánh ý nghĩa hay nhắc lại từ “ảnh” chung chung?
8. Tạo lỗi: thông báo có thể tìm/đọc và có giúp sửa không?
9. Kết thúc hành trình và xác nhận bước tiếp theo.

**Đây là kịch bản**, không phải lời hứa mỗi trình đọc màn hình dùng cùng tổ hợp phím. Hãy xem hướng dẫn của sản phẩm hỗ trợ được chọn, ghi lại browser/phiên bản/trình đọc màn hình trong báo cáo.

### 13.2. Vai trò và tên truy cập có thể đúng nhưng nội dung sai

```html
<nav aria-label="Điều hướng chính">
  <a href="/xoa-tai-khoan">Xem hồ sơ</a>
</nav>
```

Checker có thể thấy link có tên, nav có label. Nhưng nếu URL `/xoa-tai-khoan` thực sự thực hiện xóa tài khoản, đó là **lỗi nghiêm trọng về hành động và an toàn**. Kiểm tra thủ công phải xác minh **ý nghĩa đích và hệ quả**, không chỉ role/name.

### 13.3. Kiểm tra ngôn ngữ

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Khóa HTML</title>
  </head>
  <body>
    <main>
      <h1>Khóa HTML cơ bản</h1>
      <p>
        Hãy đọc mục
        <span lang="en">Getting Started</span>
        để bắt đầu.
      </p>
    </main>
  </body>
</html>
```

`lang="vi"` đặt ngôn ngữ chính, `lang="en"` cho đoạn tiếng Anh có thể giúp hệ thống phát âm/diễn giải phù hợp. Automated checker có thể kiểm tra sự tồn tại hoặc tính hợp lệ của thuộc tính, nhưng **không đánh giá đầy đủ chất lượng phát âm và mức dễ hiểu của nội dung**.

### 13.4. Không sửa lỗi bằng cách gắn role lặp

```html
<!-- Không cần role=main khi dùng phần tử main đúng chức năng. -->
<main role="main">
  <h1>Tài liệu</h1>
</main>
```

Trong nhiều trường hợp HTML native đã cung cấp role ngầm. Không có lợi ích đáng kể từ việc thêm role dư nếu không có nhu cầu tương thích cụ thể. Quan trọng hơn là **landmark chính có đúng phạm vi và không lặp vô lý**; mỗi vùng navigation nên có nhãn phân biệt khi có nhiều vùng cùng loại.

## 14. Kiểm tra responsive, zoom và chế độ tương phản

Trang có thể hợp lệ trên desktop nhưng không dùng được trên điện thoại do layout che button hoặc yêu cầu cuộn ngang quá mức.

### 14.1. Môi trường thử minh họa

```text
Desktop: 1280 x 800 CSS px
Mobile: 390 x 844 CSS px
Zoom: 200% và 400% ở môi trường phù hợp
Hướng: dọc và ngang nếu sản phẩm cần hỗ trợ
Tình huống: form hiện lỗi, menu đang mở, nội dung dài
```

Các kích thước trên chỉ là **ví dụ cho bài thực hành**. Khi kiểm tra thực tế, nên chọn thiết bị/browser theo người dùng và yêu cầu quy định áp dụng.

### 14.2. Không chỉ kiểm tra screenshot của màn đầu

Ở mỗi viewport:

1. Đọc heading/đoạn văn có bị cắt chữ không?
2. Có thành phần nào ép cuộn ngang và che nút không?
3. Form có label/trạng thái lỗi đầy đủ không?
4. Focus nhìn thấy sau khi Tab và tự cuộn tới node không?
5. Bảng rộng có phương án đọc/scroll được mà không làm mất mối quan hệ ô không?
6. Hình có giữ tỷ lệ và không đè text không?
7. Menu/dialog có mở, đóng và trả focus đúng không?

### 14.3. Mẫu hình responsive

```html
<img
  src="/images/course-960.webp"
  srcset="
    /images/course-480.webp 480w,
    /images/course-960.webp 960w"
  sizes="(max-width: 640px) 100vw, 960px"
  width="960"
  height="540"
  alt="Người học thực hành soạn tài liệu HTML">
```

```css
img {
  max-width: 100%;
  height: auto;
}
```

Automated audit có thể kiểm tra một số thuộc tính, nhưng người kiểm thử phải **quan sát ảnh ở mobile**, xem nội dung quan trọng có bị crop/cắt và alt có đúng khi ảnh khác được chọn theo `picture` hay không.

### 14.4. Không khóa khả năng phóng to

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

Đừng giới hạn zoom để “giữ bố cục đẹp”. Khi người dùng phóng to, layout phải thích ứng; nếu một lỗi chỉ xuất hiện ở 400%, cần ghi trạng thái/viewport và đánh giá theo yêu cầu áp dụng, không tùy tiện chặn zoom.

### 14.5. Tương phản màu là một phần, không phải tất cả

Một bộ đo có thể kiểm tra tương phản của text với nền trong điều kiện nhất định. Nhưng:

- Text đặt trên ảnh động hoặc gradient phức tạp khó đánh giá tự động.
- Trạng thái focus, hover, disabled và error có thể có tương phản khác.
- Màu đỏ/xanh không được là **tín hiệu duy nhất** cho trạng thái.
- Hệ thống màu của người dùng, forced colors/high contrast có thể làm CSS thay đổi.

Kiểm tra bằng mắt, bằng công cụ hỗ trợ và qua tình huống thực bên cạnh phép đo tự động.

## 15. Kiểm tra ảnh, media và tài nguyên phụ theo mục tiêu người đọc

Một trang tài liệu HTML thường có ảnh hướng dẫn, bảng dữ liệu, video hoặc iframe minh họa. Những tài nguyên này có thể tải chậm hoặc bị chặn.

### 15.1. Kiểm tra một ảnh có thông tin

```html
<figure>
  <img
    src="/images/dom-tree.webp"
    width="800"
    height="450"
    alt="Cây DOM gồm html, head và body; body chứa main">
  <figcaption>Cấu trúc cơ bản của cây DOM.</figcaption>
</figure>
```

Đối chiếu:

- URL ảnh có thành công không?
- Nội dung ảnh có thực sự khớp alt?
- Nếu ảnh không tải, người đọc còn hiểu ý chính từ alt/figcaption không?
- Nếu ảnh chứa quá nhiều chi tiết, có **mô tả HTML dài hoặc nội dung văn bản** tương đương không?
- Kích thước ảnh có khiến layout dịch chuyển không?

### 15.2. Kiểm tra ảnh trang trí

```html
<img
  src="/images/decorative-wave.svg"
  width="600"
  height="80"
  alt="">
```

Với hình hoàn toàn trang trí, `alt=""` là có chủ đích để tránh lặp thông tin vô ích. **Không phải mọi `alt=""` đều sai**; ý nghĩa ảnh cần được xác định bằng người kiểm tra trong ngữ cảnh thực.

### 15.3. Kiểm tra video và phụ đề

```html
<video controls preload="metadata" width="640">
  <source
    src="/media/html-lesson.mp4"
    type="video/mp4">
  <track
    kind="captions"
    src="/media/html-lesson.vi.vtt"
    srclang="vi"
    label="Tiếng Việt">
  Trình duyệt không hỗ trợ phát video ở đây.
</video>

<p>
  <a href="/transcript/html-lesson">
    Đọc bản chép nội dung video
  </a>.
</p>
```

Kiểm tra bằng cả công cụ và người:

- File video, VTT và transcript có tải được không?
- Phụ đề có **đúng lời nói/thời gian/thông tin âm thanh có ý nghĩa** không?
- Trình điều khiển có dùng được bằng bàn phím không?
- Khi không phát được video, thông tin cần thiết còn có ở transcript/HTML không?
- Nếu media có hình ảnh quan trọng không được nói thành lời, có hình thức mô tả phù hợp không?

Một tool có thể thấy tồn tại `track kind="captions"` nhưng không thể **chứng nhận chất lượng nội dung VTT** chỉ bằng việc có thuộc tính.

### 15.4. Kiểm tra iframe

```html
<iframe
  src="https://video.example.test/embed/html"
  title="Video minh họa HTML cơ bản"
  loading="lazy"></iframe>
```

`title` giúp định danh iframe, nhưng kiểm tra thủ công cần:

- Tài liệu nhúng có thực sự tải?
- Có bị chặn do CSP, sandbox, permission hoặc chính sách bên nhận không?
- Người dùng có thể vào/ra vùng tương tác bằng bàn phím không?
- Khi iframe lỗi, có **link/trang thay thế** không?
- Có rủi ro riêng tư hoặc cookie/điều hướng ngoài dự kiến không?

Nếu chỉ cần link tới video, một liên kết HTML có tên rõ đôi khi bền vững và dễ kiểm tra hơn iframe.

## 16. Quyền riêng tư và an toàn: kiểm tra theo hành trình, không chỉ một header

Bảo mật web là phạm vi rộng hơn HTML validation, và một bài gỡ lỗi HTML **không thay thế kiểm thử bảo mật chuyên sâu**. Tuy vậy, người tạo trang cần biết những rủi ro có thể nhận ra ngay trong source và Network.

### 16.1. Không đặt thông tin bí mật trong URL

```html
<!-- Phản ví dụ; giá trị chỉ là mô phỏng. -->
<a href="/hoc-vien?access_token=DEMO-SECRET">
  Mở trang học viên
</a>
```

URL có thể xuất hiện trong lịch sử, log, link chia sẻ hoặc referrer theo chính sách áp dụng. Phép kiểm tra cần hỏi **liệu dữ liệu có phải đưa vào URL không**, chứ không chỉ kiểm tra link có đúng cú pháp.

Ví dụ khác:

```html
<form action="/dang-nhap" method="get">
  <input name="password" type="password">
  <button type="submit">Đăng nhập</button>
</form>
```

Với GET, dữ liệu form có thể được biểu diễn trong query URL. **`type="password"` không thay cách gửi dữ liệu**. Form chứa credential nên được thiết kế dùng POST qua HTTPS, có xác thực và kiểm tra phía server, tránh ghi log dữ liệu nhạy cảm.

### 16.2. Chính sách referrer không làm URL đích an toàn

```html
<a
  href="https://help.example.test/?email=demo%40example.test"
  rel="noreferrer">
  Trợ giúp
</a>
```

`noreferrer` hạn chế URL nguồn đi trong header `Referer` của điều hướng; nó **không xóa email đã nằm trong URL đích**. Tự động kiểm tra `rel` có tồn tại không không đủ để biết dữ liệu có bị gửi sai nơi.

Khi kiểm tra hành trình mở link ngoài, cần xem **URL thực, request headers, redirect và dữ liệu nhạy cảm có thể bị lộ**.

### 16.3. Script bên thứ ba vẫn có quyền thực thi trong trang

```html
<script
  src="https://analytics.example.test/script.js"
  referrerpolicy="no-referrer"></script>
```

Thuộc tính `referrerpolicy` có thể hạn chế header khi **tải file**, nhưng sau khi script được phép chạy, nó có thể đọc những dữ liệu/DOM mà JavaScript trong trang được quyền đọc. Đừng nhầm request không có referrer với **script đã được sandbox**.

Khi thử, đặt câu hỏi:

- Có thật sự cần script bên thứ ba trên trang chứa dữ liệu nhạy cảm không?
- Nó được tải từ nguồn nào, kiểm soát phiên bản ra sao?
- Có CSP/SRI/cơ chế cô lập phù hợp khi áp dụng không?
- Nếu script lỗi/404, tác vụ chính có còn hoạt động không?

### 16.4. Không dùng `Referer` làm xác thực duy nhất

Một số backend cũ dựa vào header `Referer` để cho phép/không cho phép gửi form. Header có thể vắng mặt do chính sách, quyền riêng tư hoặc loại client. Cần có **xác thực, phân quyền, cơ chế phòng CSRF và kiểm tra dữ liệu** phù hợp.

Trong bài này, mục tiêu là nhận diện **điểm kiểm tra cần phối hợp với backend/security team**; không tự khẳng định scanner accessibility có thể xác minh an toàn hệ thống.

## 17. Tự động hóa kiểm thử theo hành trình trong dự án

Khi một hành trình được định nghĩa rõ, có thể đưa **những kỳ vọng xác định được** vào kiểm thử trình duyệt tự động. Công cụ phổ biến là Playwright hoặc giải pháp E2E phù hợp với dự án; lựa chọn phụ thuộc stack, phiên bản và hạ tầng kiểm thử.

Ví dụ dưới đây **chỉ là mẫu để học**, không phải khẳng định repo hiện tại đã cài công cụ. Bạn cần thiết lập môi trường, server và dependencies trước khi chạy.

### 17.1. Một E2E test kiểm tra cấu trúc và đường đi

Giả định server thử nghiệm chạy tại `http://localhost:4173` với trang `/khoa-hoc/html` có heading, link và form đúng như ví dụ:

```ts
import { test, expect } from "@playwright/test";

test("J-LEARN: đọc khóa học và tìm thấy form đăng ký", async ({
  page
}) => {
  await page.goto("http://localhost:4173/khoa-hoc/html");

  await expect(
    page.getByRole("heading", {
      level: 1,
      name: "Khóa HTML cơ bản"
    })
  ).toBeVisible();

  const guide = page.getByRole("link", {
    name: "Đọc giáo trình"
  });
  await expect(guide).toHaveAttribute(
    "href",
    "/khoa-hoc/html/chuong-trinh"
  );

  const email = page.getByRole("textbox", {
    name: "Email nhận tài liệu"
  });
  await expect(email).toBeVisible();

  await email.fill("hocvien@example.test");
  await expect(
    page.getByRole("button", { name: "Đăng ký" })
  ).toBeEnabled();
});
```

Test này có giá trị vì nó chọn phần tử theo **role/tên được công bố**, gần với cách người dùng và công nghệ hỗ trợ tìm điều khiển hơn là selector class trang trí. Nhưng nó **chưa kiểm tra submit thực** hoặc nội dung phản hồi server.

**Giới hạn:** Playwright role locator giúp phát hiện một số vấn đề tên/role nhưng không tự thay kiểm tra đầy đủ của trình đọc màn hình.

### 17.2. Test negative path với biểu mẫu native

Giả định form có email `required` và `type="email"`:

```ts
import { test, expect } from "@playwright/test";

test("J-REGISTER: email sai không vượt qua constraint validation", async ({
  page
}) => {
  await page.goto("http://localhost:4173/khoa-hoc/html");

  const email = page.getByRole("textbox", {
    name: "Email nhận tài liệu"
  });

  await email.fill("not-an-email");

  const validity = await email.evaluate(
    (input: HTMLInputElement) => ({
      valid: input.validity.valid,
      typeMismatch: input.validity.typeMismatch
    })
  );

  expect(validity.valid).toBe(false);
  expect(validity.typeMismatch).toBe(true);
});
```

Test xác định một **ràng buộc HTML**. Nhưng **thông báo có dễ hiểu và trình đọc màn hình có nghe được không?** Đó vẫn là một bước kiểm tra thủ công bổ sung.

### 17.3. Ví dụ kiểm tra axe trên DOM được render

Giả định dự án đã tích hợp `@axe-core/playwright` phù hợp với test runner:

```ts
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("J-LEARN: quét những vi phạm trợ năng có thể tự động phát hiện", async ({
  page
}) => {
  await page.goto("http://localhost:4173/khoa-hoc/html");

  const results = await new AxeBuilder({ page }).analyze();

  expect(results.violations).toEqual([]);
});
```

Kết quả pass chỉ có nghĩa **không có violation mà bộ quy tắc đã chạy phát hiện ở trạng thái đó**. Để kiểm tra trạng thái lỗi, automation cần **kích hoạt lỗi form/server trước**, rồi chạy lại quét. Đừng dừng ở lần load đầu.

### 17.4. Test chức năng phải có phản hồi server được kiểm soát

Khi muốn xác minh **đăng ký thành công**, cần test với backend thử nghiệm hoặc mock mô phỏng đúng hợp đồng response. Ví dụ kịch bản:

```text
Given: Trang đăng ký đã load, server thử nghiệm phản hồi thành công
When: Điền email hợp lệ và submit
Then:
  - Có request đúng endpoint/phương thức
  - Response được xử lý đúng
  - Có heading/thông báo xác nhận
  - Người dùng có link hoặc bước tiếp tục

Given: Server thử nghiệm trả lỗi
When: Submit lại
Then:
  - Không hiển thị thông báo thành công giả
  - Có thông báo lỗi bằng chữ
  - Người dùng có thể sửa hoặc thử lại
```

Không coi `await button.click()` là bằng chứng server đã xử lý đăng ký, vì nó chỉ xác nhận thao tác click được thực hiện trong test theo phạm vi.

### 17.5. Test ngắt tài nguyên trong môi trường thử

Trong Playwright, có thể chặn request JS phụ để kiểm tra HTML còn nội dung:

```ts
import { test, expect } from "@playwright/test";

test("J-LEARN: thiếu JavaScript phụ vẫn đọc được tài liệu", async ({
  page
}) => {
  await page.route("**/assets/optional-analytics.js", (route) =>
    route.abort()
  );

  await page.goto("http://localhost:4173/khoa-hoc/html");

  await expect(
    page.getByRole("heading", {
      name: "Khóa HTML cơ bản"
    })
  ).toBeVisible();

  await expect(
    page.getByRole("link", { name: "Đọc giáo trình" })
  ).toBeVisible();
});
```

Lưu ý: đây chỉ kiểm tra file **`optional-analytics.js`** không tải, không tương đương **tắt tất cả JavaScript**. Muốn kiểm tra no-JS, tạo context có cấu hình JavaScript disabled theo framework, và xác minh form/link thực.

### 17.6. Kiểm tra no-JS cần giữ tác vụ cốt lõi

Một test/kiểm tra thủ công riêng cần xác minh:

1. Trang có heading, mô tả, đường link và form trong HTML được server trả.
2. Nút submit thực sự gắn với form có `action`/`method` đúng.
3. Khi không có JS, submit tạo request và server trả trang kết quả phù hợp.
4. Nếu không có backend, ghi rõ chỉ kiểm tra được **giao diện gốc**, chưa thể kết luận end-to-end.

Không biến “script bị lỗi mà heading vẫn hiện” thành kết luận “mọi chức năng đều hoạt động”.

## 18. Đưa công cụ vào CI nhưng không tạo cảm giác an toàn giả

Một pipeline hợp lý có thể chia thành các cổng kiểm tra:

```mermaid
flowchart TD
  A["Thay đổi HTML/CSS/JS"] --> B["Lint/validate markup"]
  B --> C["Khởi chạy server test"]
  C --> D["E2E theo hành trình chính"]
  D --> E["Quét accessibility ở trạng thái cần thiết"]
  E --> F["Network/runtime checks"]
  F --> G["Báo cáo: lỗi, cảnh báo, giới hạn"]
  G --> H["Kiểm tra thủ công trước phát hành"]
  H --> I{"Đạt tiêu chí?"}
  I -->|Chưa| J["Sửa và kiểm tra lại"]
  J --> B
  I -->|Đạt| K["Sẵn sàng bàn giao theo quy trình dự án"]
```

### 18.1. Không phải mọi kết quả đều là điều kiện “build fail” giống nhau

| Loại phát hiện | Đề xuất xử lý |
| --- | --- |
| HTML không thể parse đúng khiến hành trình đổ vỡ | Nên là blocker trước phát hành. |
| ID trùng/label sai trên form chính | Ưu tiên cao; sửa và chạy hồi quy. |
| Phát hiện axe có tác động rõ trên tác vụ chính | Blocker hoặc ưu tiên cao theo tiêu chí dự án. |
| Cảnh báo tương phản có trường hợp đặc biệt | Xác minh thủ công trước khi quyết định. |
| Điểm Lighthouse dao động nhẹ một lượt | Không fail toàn bộ chỉ theo một số đơn lẻ; dùng ngưỡng và dữ liệu ổn định nếu có. |
| Tài nguyên bên ngoài lỗi thoáng qua | Điều tra phụ thuộc, có fallback; xác định SLA và ảnh hưởng. |
| Một tên link mơ hồ nhưng checker không báo | Ghi lỗi thủ công dựa trên hành trình. |

Quy tắc quyết định phải dựa trên **ảnh hưởng tới người dùng và khả năng tái hiện**, không chỉ nhãn “critical/serious/moderate” của một công cụ; các công cụ có hệ thống phân loại khác nhau.

### 18.2. Đừng chạy automation chỉ một môi trường duy nhất

Một E2E test có thể pass ở viewport desktop nhưng thất bại trên mobile vì menu bị che. Nên phân tầng:

- Kiểm tra nhanh ở mỗi thay đổi nhỏ.
- Kiểm tra hành trình chính ở cấu hình trình duyệt/viewport đã chọn.
- Kiểm tra chuyên sâu ở các mốc phát hành: keyboard, screen reader, zoom, network failure, media.
- Kiểm tra định kỳ các tích hợp ngoài và cập nhật công cụ.

Không nhất thiết chạy **mọi tổ hợp mọi lúc** nếu chi phí cao; quan trọng là có **kế hoạch bao phủ và lịch rõ ràng**, không để các hành trình rủi ro bị bỏ quên.

### 18.3. Báo cáo automation cần chỉ rõ test thực sự làm gì

Báo cáo “pass 100 tests” chưa đủ nếu 100 tests chỉ kiểm tra DOM tồn tại. Một báo cáo tốt có:

```text
Trang/commit/build: ...
Hành trình: J-REGISTER
Kiểm tra tự động:
  - HTML source pass validator đã chọn
  - role/name của input và submit xuất hiện
  - validation email sai được kích hoạt
  - server success/error được kiểm tra bằng test fixture
Kiểm tra thủ công:
  - chỉ bàn phím: pass
  - công nghệ hỗ trợ A + browser B: đã kiểm tra lỗi
  - 400% zoom: pass/issue
  - script lỗi: pass/issue
Giới hạn: chưa thử thiết bị C, chưa thử backend production
```

Tính **minh bạch phạm vi** giúp người tiếp nhận không hiểu nhầm kiểm thử đã bao phủ nhiều hơn thực tế.

## 19. Ví dụ tình huống đầy đủ: trang khóa học có nhiều lớp lỗi

Giả sử một trang giới thiệu khóa WEB_HTML phải giúp người dùng:

1. Đọc tiêu đề, mô tả và hai chuyên đề.
2. Mở giáo trình bằng liên kết.
3. Xem sơ đồ HTML hoặc hiểu nội dung của nó khi ảnh không tải.
4. Đăng ký nhận tài liệu bằng email.
5. Biết khi nào đăng ký thành công hoặc gặp lỗi.

Các URL `/khoa-hoc/html/chuong-trinh`, `/dang-ky`, `/images/dom.svg` và `/assets/analytics.js` là **route giả định**, không có server thật trong bài viết. Để kiểm tra submit end-to-end, cần backend test có kết quả được mô tả sau.

### 19.1. Phiên bản A có lỗi — đọc trước khi xem lời giải

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Khóa HTML cơ bản</title>

    <style>
      body {
        max-width: 50rem;
        margin: 1rem auto;
        padding: 0 1rem;
        font-family: system-ui, sans-serif;
      }
      .pseudo-link {
        color: blue;
        text-decoration: underline;
        cursor: pointer;
      }
      button:focus {
        outline: none;
      }
      .error {
        color: #c00;
      }
    </style>

    <script src="/assets/analytics.js"></script>
  </head>
  <body>
    <header>
      <nav aria-label="Điều hướng">
        <span
          class="pseudo-link"
          onclick="location.href='/khoa-hoc/html/chuong-trinh'">
          Đọc giáo trình
        </span>
      </nav>
    </header>

    <main>
      <h1>Khóa HTML cơ bản</h1>
      <p>Học cấu trúc trang và biểu mẫu HTML.</p>

      <section aria-labelledby="course-details">
        <h3 id="course-details">Nội dung khóa học</h3>
        <table>
          <tr>
            <td>Chủ đề</td>
            <td>Thời lượng</td>
          </tr>
          <tr>
            <td>Cấu trúc trang</td>
            <td>40 phút</td>
          </tr>
          <tr>
            <td>Biểu mẫu</td>
            <td>50 phút</td>
          </tr>
        </table>
      </section>

      <img
        src="/images/dom.svg"
        alt="Hình ảnh"
        width="640"
        height="360">

      <section aria-labelledby="registration">
        <h2 id="registration">Nhận tài liệu</h2>

        <form action="/dang-ky" method="get">
          <label for="user-email">Email</label>
          <input id="email" name="email" type="text">

          <button id="submit-button" type="button">
            Đăng ký
          </button>
        </form>

        <p id="status" class="error"></p>
      </section>
    </main>

    <script>
      document.querySelector("#submit-button")
        .addEventListener("click", () => {
          document.querySelector("#status").textContent =
            "Đăng ký thành công";
        });
    </script>
  </body>
</html>
```

### 19.2. Vì sao đoạn trên là một bài kiểm tra tốt?

Nó chứa **các lớp lỗi khác nhau**:

- Một số lỗi **không phải cú pháp HTML bất hợp lệ**: `span` vẫn hợp lệ nhưng không phải link tương tác native.
- Một số vấn đề **bộ quét có thể báo**: label `for` không khớp ID.
- Một số vấn đề **cần hiểu nội dung**: `alt="Hình ảnh"` thiếu ý nghĩa sơ đồ.
- Một số vấn đề **chỉ thể hiện khi thao tác**: nút giả đăng ký thành công mà không gửi request.
- Một số rủi ro **khi tài nguyên lỗi**: nội dung link phụ thuộc JavaScript.
- Một số vấn đề **nằm ngoài phạm vi browser**: endpoint đăng ký có xử lý và bảo vệ dữ liệu hay không.

Nhờ đó, người học không thể chỉ bấm “Run audit” rồi xem như xong.

### 19.3. Hợp đồng server thử nghiệm cho bài

Để làm phần E2E **có ý nghĩa**, giả định môi trường test triển khai:

```text
POST /dang-ky
Body: email=<gia-tri-email-thu>

Nếu email hợp lệ và server hoạt động:
  303 See Other
  Location: /dang-ky/hoan-tat

Trang /dang-ky/hoan-tat:
  <h1>Đăng ký thành công</h1>
  <p>Yêu cầu nhận tài liệu đã được ghi nhận.</p>

Nếu dịch vụ tạm lỗi:
  HTTP 503 Service Unavailable
  Trang HTML có <h1>Chưa gửi được đăng ký</h1>
  và hướng thử lại.
```

Đây là **dữ kiện hợp đồng giả định**, không phải response đã được gọi. Server thực tế phải xác thực/kiểm tra dữ liệu, quyền và bảo vệ request theo yêu cầu; **không** tin việc kiểm tra `type="email"` ở client là đủ.

## 20. Một phiên bản HTML đã sửa, vẫn dùng được khi JavaScript lỗi

Ví dụ sửa đặt hành vi cốt lõi trên native HTML; script analytics trở thành **tùy chọn**. Nội dung có thể đọc/điều hướng, và form có đường POST ngay cả khi script không tải. Đích URL vẫn cần server test thật nếu muốn kiểm chứng end-to-end.

### 20.1. Tài liệu hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Khóa HTML cơ bản — WEB_HTML</title>

    <style>
      body {
        max-width: 50rem;
        margin: 1rem auto;
        padding: 0 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }
      table {
        width: 100%;
        border-collapse: collapse;
      }
      th, td {
        border: 1px solid #777;
        padding: 0.5rem;
        text-align: left;
      }
      img {
        display: block;
        max-width: 100%;
        height: auto;
      }
      :where(a, input, button):focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
      .note {
        border-inline-start: 4px solid #155e75;
        padding-inline-start: 0.75rem;
      }
    </style>

    <!-- Không phải điều kiện hiển thị nội dung chính. -->
    <script
      async
      src="/assets/analytics.js"></script>
  </head>
  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/khoa-hoc/html/chuong-trinh">
          Đọc giáo trình
        </a>
      </nav>
    </header>

    <main id="main-content" tabindex="-1">
      <h1>Khóa HTML cơ bản</h1>
      <p>
        Học cấu trúc trang, bảng và biểu mẫu HTML
        có ngữ nghĩa, dễ tiếp cận.
      </p>

      <section aria-labelledby="course-details">
        <h2 id="course-details">Nội dung khóa học</h2>

        <table>
          <caption>Hai chuyên đề trong khóa HTML cơ bản</caption>
          <thead>
            <tr>
              <th scope="col">Chủ đề</th>
              <th scope="col">Thời lượng</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">Cấu trúc trang</th>
              <td>40 phút</td>
            </tr>
            <tr>
              <th scope="row">Biểu mẫu</th>
              <td>50 phút</td>
            </tr>
          </tbody>
        </table>
      </section>

      <figure>
        <img
          src="/images/dom.svg"
          alt="Cây DOM: html gồm head và body; body chứa main"
          width="640"
          height="360">
        <figcaption>
          Minh họa quan hệ cha–con cơ bản trong tài liệu HTML.
        </figcaption>
      </figure>

      <section aria-labelledby="registration-title">
        <h2 id="registration-title">Nhận tài liệu</h2>

        <p id="registration-help" class="note">
          Nhập email mà bạn có quyền truy cập để nhận tài liệu.
        </p>

        <form
          id="registration-form"
          action="/dang-ky"
          method="post">
          <label for="user-email">Email nhận tài liệu</label>
          <input
            id="user-email"
            name="email"
            type="email"
            autocomplete="email"
            aria-describedby="registration-help"
            required>

          <button id="register-button" type="submit">
            Đăng ký
          </button>
        </form>

        <p>
          Nếu gặp khó khăn, hãy
          <a href="/huong-dan/dang-ky">
            đọc hướng dẫn đăng ký
          </a>.
        </p>
      </section>
    </main>
  </body>
</html>
```

### 20.2. Những gì phiên bản sửa đã cải thiện

| Vấn đề phiên bản A | Thay đổi ở phiên bản B | Cần xác minh thêm |
| --- | --- | --- |
| `span onclick` giả link | `a href` có tên rõ. | Đích giáo trình hoạt động; Tab/Enter mở đúng. |
| Mất outline focus | Style `:focus-visible`. | Dấu focus nhìn thấy ở nhiều nền/viewport. |
| Heading `h3` nhảy cấp | `h2` cho section trực tiếp của main. | Cấu trúc heading theo nội dung có nghĩa. |
| Bảng toàn `td`, thiếu caption | `caption`, `thead`, `tbody`, `th scope`. | Quan hệ hàng/cột đọc đúng với công nghệ hỗ trợ. |
| Alt “Hình ảnh” | Alt mô tả cây DOM và figcaption. | Mô tả khớp ảnh thực. |
| `label for` sai ID | `for="user-email"` khớp `id`. | Tên truy cập/nhãn đúng. |
| Input `type=text` | `type=email` + `required` + autocomplete. | Ràng buộc client, nội dung thông báo và server validation. |
| Form GET chứa email | `method=post`. | Endpoint, HTTPS, CSRF, logging phù hợp. |
| Button không submit | `type=submit` trong form. | Request POST thực, kết quả server. |
| JS hiện “thành công” giả | Không tạo xác nhận giả ở client. | Server trả trang xác nhận như hợp đồng. |
| Analytics chặn parser | `async` cho script thực sự độc lập. | Analytics không cần DOM/thứ tự và khi lỗi không phá tác vụ. |

### 20.3. Một trang thành công do server trả

Sau **POST thành công** theo hợp đồng test, trình duyệt có thể nhận redirect tới một trang HTML đơn giản:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Đăng ký thành công</title>
  </head>
  <body>
    <main>
      <h1>Đăng ký thành công</h1>
      <p>Yêu cầu nhận tài liệu đã được ghi nhận.</p>
      <a href="/khoa-hoc/html">Quay lại khóa HTML cơ bản</a>
    </main>
  </body>
</html>
```

Đây là ví dụ **response có nghĩa đối với người dùng**; hệ thống thật vẫn cần kiểm tra dữ liệu và trả đúng kết quả.

### 20.4. Một trang lỗi do server trả

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Chưa gửi được đăng ký</title>
  </head>
  <body>
    <main>
      <h1>Chưa gửi được đăng ký</h1>
      <p>
        Dịch vụ tạm thời không xử lý được yêu cầu.
        Bạn có thể thử lại sau.
      </p>
      <a href="/khoa-hoc/html">Quay lại trang đăng ký</a>
    </main>
  </body>
</html>
```

Khi triển khai server, HTML này nên đi kèm status **503** đúng hoàn cảnh, không giả thành công. Một trang lỗi tĩnh không tự giữ nội dung form đã nhập; nếu UX cần phục hồi dữ liệu, phải thiết kế một luồng lưu/điền lại an toàn, cân nhắc quyền riêng tư và không hiện dữ liệu nhạy cảm không cần thiết.

### 20.5. Khi CSS hoặc JS bị chặn

Ở phiên bản B:

- HTML có heading, nội dung khóa học, bảng, hình và link gốc.
- Nếu CSS bị lỗi, các phần tử vẫn tồn tại, giữ ngữ nghĩa và thứ tự đọc.
- Nếu analytics JS bị lỗi, link giáo trình không cần `onclick` để hoạt động.
- Nút form native có đường POST khi không có JS; cần backend test.
- Nếu ảnh lỗi, alt và figcaption cung cấp bối cảnh; nếu sơ đồ phức tạp, cần mô tả dài hơn ngoài ảnh.

Điều này **không có nghĩa mọi môi trường lỗi đều được giải quyết**. Nếu server đăng ký không tồn tại, thao tác vẫn thất bại; nếu mạng offline, request POST có thể không đến server. Kiểm tra thủ công phải xác nhận trạng thái ấy, không ghi “pass” chỉ vì markup tốt.

## 21. Phương pháp chạy một vòng kiểm thử đầy đủ trên ví dụ

Đừng quét một lần rồi kết luận. Dùng **một vòng kiểm thử có trình tự**, nhằm giữ bằng chứng nhất quán:

1. **HTML nguồn:** Chạy validator trên phiên bản A và B, ghi lỗi/cảnh báo; kiểm tra DOM thực tế bằng Elements.

2. **Audit trợ năng:** Chạy quét DOM ở trạng thái trang mới tải; kiểm tra lại sau khi tạo trạng thái lỗi nếu app render thêm thông báo.

3. **Bàn phím:** Bắt đầu tại đầu trang, Tab tới link giáo trình, kích hoạt, quay lại, tới form, nhập email và gửi.

4. **Công nghệ hỗ trợ:** Kiểm tra heading, navigation/main, caption/headers bảng, tên email input và nút submit.

5. **Form sai:** Nhập `not-an-email`, thử submit, quan sát thông báo của browser và khả năng sửa.

6. **Form đúng:** Nhập `hocvien@example.test`, submit với backend thử nghiệm trả thành công, xác minh trang xác nhận.

7. **Server lỗi:** Cho backend test trả 503, xác minh trang lỗi và đường thử lại; không báo “thành công”.

8. **Tài nguyên lỗi:** Chặn analytics, ảnh và CSS từng thứ một; người dùng còn đọc và thao tác không?

9. **Màn hình nhỏ/zoom:** Lặp các thao tác quan trọng ở viewport mobile, phóng to và kiểm tra focus/overflow.

10. **Báo cáo:** Gắn từng kết quả với hành trình, tình huống, bằng chứng và trạng thái; sửa rồi **kiểm tra hồi quy** cả bước đã pass trước đó.

### 21.1. Bảng ghi kết quả mẫu (chưa phải kết quả chạy thật)

| ID | Trạng thái | Phép kiểm tra | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| `J-LEARN-01` | Bình thường | Đọc h1, h2, bảng. | Nội dung đúng, heading và caption có nghĩa. |
| `J-LEARN-02` | Chỉ bàn phím | Tab tới link giáo trình và Enter. | Điều hướng đến trang giáo trình. |
| `J-LEARN-03` | Ảnh lỗi | Chặn `dom.svg`. | Mô tả hình vẫn có thể hiểu. |
| `J-REGISTER-01` | Email sai | Điền `not-an-email` và submit. | Không gửi thành công; người dùng biết cần sửa. |
| `J-REGISTER-02` | Email hợp lệ | Gửi bằng backend thành công. | Trang xác nhận đúng. |
| `J-REGISTER-03` | Backend 503 | Gửi lại trên staging. | Thông báo lỗi có đường tiếp tục. |
| `J-REGISTER-04` | JS tắt | Sử dụng form native. | Tạo request POST và nhận response khi backend tồn tại. |
| `J-RESPONSIVE-01` | Mobile/zoom | Mở form, nhập, đọc lỗi. | Không bị che/cắt hoặc mất focus. |

Trong quá trình thực hành, ghi **PASS/FAIL/NOT TESTED** dựa trên thao tác thật của bạn; bảng hiện tại chỉ nêu **tiêu chí kỳ vọng**, không phải một lời khẳng định đã chạy các phép thử.

## 22. Bài thực hành: tự động kiểm tra và kiểm tra thủ công cùng một hành trình

### 22.1. Bối cảnh bài tập và dữ kiện bắt buộc

Bạn là người kiểm thử trang **Khóa HTML cơ bản**. Chỉ dùng **phiên bản A lỗi** ở mục 19 và **phiên bản B đã sửa** ở mục 20 làm dữ liệu của bài; không tự cộng dồn dữ liệu từ các tình huống khác.

Các dữ kiện cố định:

| Thuộc tính | Giá trị |
| --- | --- |
| Mã khóa học | `HTML-101` (dữ liệu minh họa). |
| Trang thử | `/khoa-hoc/html`. |
| Link giáo trình đúng | `/khoa-hoc/html/chuong-trinh`. |
| Chủ đề 1 | Cấu trúc trang — **40 phút**. |
| Chủ đề 2 | Biểu mẫu — **50 phút**. |
| Email hợp lệ dùng thử | `hocvien@example.test`. |
| Email sai dùng thử | `not-an-email`. |
| Endpoint đăng ký | `POST /dang-ky`. |
| Khi thành công | `303` tới `/dang-ky/hoan-tat`, có h1 “Đăng ký thành công”. |
| Khi server lỗi | `503`, h1 “Chưa gửi được đăng ký”, có hướng thử lại. |
| File ảnh minh họa | `/images/dom.svg`. |
| File JS phụ | `/assets/analytics.js`, được giả định không thiết yếu. |

Trang A và B là **mã minh họa**, không có server ngoài thực tế được gọi. Mọi thao tác truy cập Network/E2E là hướng dẫn cho môi trường do người học dựng hoặc được phép sử dụng. **Không ghi dữ liệu của người thật vào test hoặc screenshot.**

### 22.2. Phần A — Chọn công cụ và chẩn đoán

1. Với `span onclick` giả link ở A, nêu một cách phát hiện bằng **E2E role locator** và một cách kiểm tra **thủ công**.
2. Với `label for="user-email"` nhưng input `id="email"`, bộ kiểm tra tự động nào có thể cảnh báo? Vì sao phải xem DOM/accessibility tree sau đó?
3. Với `alt="Hình ảnh"`, vì sao “alt tồn tại” không đủ? Người kiểm tra cần đối chiếu thông tin gì?
4. Với bảng A toàn `td`, nêu vấn đề **ngữ nghĩa** và cách sửa, không chỉ thay CSS.
5. Với `h1` rồi `h3`, tại sao cần review cấu trúc heading theo nội dung?
6. Có thể dùng một điểm **Lighthouse 100** (giả định) để kết luận nút Đăng ký đã thật sự gửi server không?
7. Nêu ít nhất ba lớp kiểm tra **khác nhau** mà chỉ chạy Nu HTML Checker trên source ban đầu chưa bao phủ.
8. Nếu Validator báo HTML hợp lệ ở B nhưng E2E nhận lỗi HTTP 503, đây có phải mâu thuẫn không? Vì sao?

### 22.3. Phần B — Hành trình bàn phím và form

9. Trên phiên bản A, khi Tab từ đầu trang tới chữ “Đọc giáo trình”, điều gì có thể xảy ra và vì sao?
10. `button:focus { outline: none }` ở A gây rủi ro gì? Viết một quy tắc CSS đơn giản để cải thiện.
11. Ở A, nút `type="button"` có gửi form native không? Nếu JS hiện “Đăng ký thành công” thì kết quả đó chứng minh điều gì?
12. Với B, mô tả các bước để kiểm tra **submit bằng bàn phím** đến trang xác nhận theo hợp đồng server.
13. Với B, nhập `not-an-email`; trình duyệt có thể dùng ràng buộc HTML nào để ngăn submit?
14. Nếu email hợp lệ nhưng server trả 503, người dùng cần thấy gì? Có nên chỉ đổi màu nút đỏ không?
15. Nếu người dùng đã nhập email hợp lệ, nhấn submit rồi trình duyệt không có kết nối mạng, có thể hiển thị “Đăng ký thành công” ngay không?
16. Nêu một kiểm tra thủ công quan trọng mà một test chỉ xác nhận `button` được click **không thay thế được**.

### 22.4. Phần C — Khi tài nguyên chậm hoặc lỗi

17. Nếu `/assets/analytics.js` của A tải rất chậm, ảnh hưởng nào có thể xảy ra với việc parser tới `main`?
18. Với B có `async` cho analytics, tại sao vẫn cần kiểm tra script **không có tác dụng phụ** và không phá nội dung?
19. Khi chặn `/images/dom.svg`, điều gì phải được kiểm tra ở B ngoài việc URL trả lỗi?
20. Khi chặn CSS ở B, một trang vẫn có `h1`, link, bảng và form có nghĩa thì điều đó chứng minh **phần nào**, và phần nào chưa chứng minh?
21. Nếu script analytics 404 mà heading vẫn hiện, có thể kết luận **form đã hoạt động đầu cuối** không?
22. Mô tả một cách kiểm tra **no-JS** khác với chỉ chặn riêng một file JS.
23. Nếu Network cho thấy `POST /dang-ky` trả 200 nhưng nội dung response là lỗi nghiệp vụ, người kiểm thử phải ghi gì?

### 22.5. Phần D — Viết kiểm thử tự động có phạm vi rõ

24. Viết ý tưởng một E2E test kiểm tra heading `Khóa HTML cơ bản`, link `Đọc giáo trình` và input `Email nhận tài liệu` bằng role/name; không cần triển khai test runner thật.
25. Tạo một assert cho `typeMismatch` khi email là `not-an-email` bằng Constraint Validation API.
26. Nêu một bước setup test để **không dùng credential thật** và không gửi request vào production.
27. Tại sao cần quét axe ở **trạng thái form lỗi**, không chỉ khi mới load?
28. Với E2E test đăng ký thành công, nêu thêm **ba assert** ngoài “đã click nút”.
29. Một pipeline báo pass 100 test nhưng không có kiểm tra bàn phím/thông báo lỗi. Có thể công bố “WCAG hoàn toàn đạt” không?

### 22.6. Phần E — Báo cáo lỗi và kế hoạch kiểm lại

30. Viết một báo cáo lỗi ngắn cho nút Đăng ký ở A: bước tái hiện, kết quả thực, kết quả mong đợi, ảnh hưởng.
31. Chọn một lỗi nên ưu tiên sửa **trước phát hành**, nêu lý do bằng tác động tới hành trình.
32. Sau khi sửa label input, cần kiểm lại những gì, thay vì chỉ xác minh hết cảnh báo axe?
33. Trong Network, phân biệt **request HTTP thành công** với **tác vụ đăng ký thành công**.
34. Vì sao cần ghi browser, viewport, trạng thái cache/JS và dữ liệu đầu vào trong report?
35. Với màn mobile, nêu ba kiểm tra cần làm sau khi validator pass.
36. Nêu một tình huống mà công cụ tự động **không báo lỗi** nhưng người kiểm thử có cơ sở ghi issue.

### 22.7. Mẫu phiếu để người học tự điền

```text
ID kiểm tra: ...
Hành trình: J-LEARN / J-REGISTER / J-RESPONSIVE
Phiên bản: A (lỗi) / B (đã sửa)
Trạng thái: normal / invalid email / server 503 / JS fail / image fail
Trình duyệt + viewport: ...
Công cụ tự động chạy: ...
Bước thao tác thủ công: ...
Kết quả mong đợi: ...
Kết quả thực tế quan sát: ...
Mức ảnh hưởng tới nhiệm vụ: ...
Bằng chứng: ...
Giới hạn chưa kiểm tra: ...
Kết quả: PASS / FAIL / NOT TESTED
```

Nếu chưa có browser/server để chạy, người học có thể trả lời phần **dự đoán dựa trên HTML** nhưng phải ghi **“chưa kiểm chứng thực tế”** thay vì tự điền PASS.

## 23. Lời giải và cách tự đối chiếu bài thực hành

### 23.1. Đáp án phần A — Chẩn đoán

**Câu 1.** `getByRole("link", {name:"Đọc giáo trình"})` có thể **không tìm thấy** `span onclick` của A vì span không tự có semantics link. Thủ công dùng Tab: phần tử thường không nằm trong thứ tự focus native; Enter không tự điều hướng. Sửa thành `<a href>`.

**Câu 2.** Axe hoặc checker về label/accessible name có thể chỉ ra input không có tên liên kết đúng; validator HTML cũng có thể giúp kiểm tra ID reference. Xem DOM/accessibility tree để xác định **input đang có tên truy cập nào** sau parser/JS, không chỉ nhìn text label gần input.

**Câu 3.** Alt “Hình ảnh” không nói nội dung sơ đồ. Cần mở ảnh thật, đối chiếu các node `html`, `head`, `body`, `main` hoặc đặc điểm quan trọng, rồi viết alt/figcaption/mô tả phù hợp.

**Câu 4.** Hàng đầu là tiêu đề cột nhưng dùng `td`; bảng thiếu caption và `th scope`. Sửa như B với `caption`, `thead`/`tbody`, `th scope="col"` và `th scope="row"` cho cột chủ đề.

**Câu 5.** Từ h1 sang h3 có thể làm cấu trúc phân cấp khó hiểu; trong B, “Nội dung khóa học” là section ngang cấp với “Nhận tài liệu”, dùng h2 hợp lý. Cần review theo cấu trúc nội dung, không sửa số heading theo công thức mù quáng nếu tài liệu phức tạp.

**Câu 6.** Không. Lighthouse 100 giả định không xác nhận server đã xử lý nghiệp vụ, cũng không tự kiểm tra mọi thao tác.

**Câu 7.** Ví dụ: kiểm tra role/name sau JavaScript, Tab/focus, thử submit lỗi/thành công, kiểm thử màn mobile, no-JS/ảnh lỗi, thời gian tải, nội dung alt/caption và an toàn backend. Nu chỉ bao phủ **một phần cấu trúc markup**.

**Câu 8.** Không mâu thuẫn. Validator kiểm tra markup; HTTP 503 là kết quả từ endpoint backend trong hành trình. Hai lớp độc lập và cần ghi riêng.

### 23.2. Đáp án phần B — Thao tác bàn phím

**Câu 9.** `span onclick` ở A thường **không được Tab tới như link native** và không hỗ trợ Enter tự nhiên. Người dùng bàn phím có thể không mở được giáo trình. Cần `<a href>`.

**Câu 10.** Xóa outline mà không có dấu thay thế làm focus khó thấy. CSS:

```css
button:focus-visible {
  outline: 3px solid #155e75;
  outline-offset: 3px;
}
```

**Câu 11.** `type=button` không tự submit form. JS trong A chỉ viết một text “Đăng ký thành công”; **không chứng minh đã có request hoặc server chấp nhận**. Đây là lỗi chức năng/niềm tin người dùng rất nghiêm trọng.

**Câu 12.** Dùng Tab tới input, nhập `hocvien@example.test`, Tab tới button và Enter/Space theo hành vi nút; kiểm tra Network có `POST /dang-ky`, response 303, trang đích có h1 “Đăng ký thành công”, người dùng có đường quay lại. Test bằng server thử, không production.

**Câu 13.** `type=email` có thể tạo `ValidityState.typeMismatch` nếu input không đúng cú pháp email theo ràng buộc của browser; `required` chặn input rỗng.

**Câu 14.** Có thông báo bằng chữ như “Chưa gửi được đăng ký”, lý do/khả năng thử lại và đường điều hướng. Chỉ đổi màu nút không đủ. Không hiển thị thành công giả.

**Câu 15.** Không. Nếu request chưa tới server hoặc chưa có xác nhận, **không thể khẳng định đã đăng ký thành công**. Cần phản hồi trạng thái trung thực, cho đường thử lại khi phù hợp.

**Câu 16.** Ví dụ kiểm tra focus sau lỗi, thông báo lỗi có được đọc, người dùng có sửa/gửi lại được, server có ghi đúng đăng ký, hoặc form còn hoạt động khi JS tắt.

### 23.3. Đáp án phần C — Tài nguyên và mạng

**Câu 17.** `analytics.js` classic trong `head` không `async`/`defer` thường chặn parser cho đến khi tải/thực thi hoặc xử lý lỗi, có thể làm `main` phía sau được tạo muộn.

**Câu 18.** `async` không bảo đảm code analytics **vô hại**; script vẫn có thể chạy sớm và sửa DOM/đọc URL hoặc ném lỗi. Cần kiểm tra phụ thuộc, quyền và fallback. `async` chủ yếu đổi lịch tải/thực thi tương đối.

**Câu 19.** Kiểm tra alt, figcaption, không mất mô tả thông tin, bố cục không che phần khác, người dùng vẫn đăng ký/đọc được.

**Câu 20.** Chứng minh HTML gốc có nội dung/ngữ nghĩa và một số tác vụ không bị khóa bởi CSS. Chưa chứng minh đầy đủ **bố cục khi CSS chạy**, mức tương phản hay server thành công.

**Câu 21.** Không. Heading hiện chỉ chứng minh một phần HTML render; form có thể sai method/action, backend có thể lỗi, nút có thể không submit.

**Câu 22.** Tạo context mới với JavaScript **disabled** hoặc tắt JS trong browser rồi tải lại, kiểm tra link/form thật. Chặn `analytics.js` chỉ thử mất **một** file.

**Câu 23.** Ghi lỗi nghiệp vụ dù HTTP 200: response payload/HTML không đạt hợp đồng, thông báo nào người dùng thấy, tác vụ có được xử lý không; không lấy status code làm kết luận duy nhất.

### 23.4. Đáp án phần D — Automation

**Câu 24.** Mẫu locator:

```ts
await expect(
  page.getByRole("heading", {
    level: 1,
    name: "Khóa HTML cơ bản"
  })
).toBeVisible();

await expect(
  page.getByRole("link", {
    name: "Đọc giáo trình"
  })
).toHaveAttribute(
  "href",
  "/khoa-hoc/html/chuong-trinh"
);

await expect(
  page.getByRole("textbox", {
    name: "Email nhận tài liệu"
  })
).toBeVisible();
```

Đoạn này giả định có biến `page` của Playwright test và trang B đã được mở; nó **chưa phải test hoàn chỉnh riêng**.

**Câu 25.** Một phép kiểm tra giả định input có `type=email`:

```js
const email = document.querySelector("#user-email");
email.value = "not-an-email";

console.log(email.validity.typeMismatch); // true.
console.log(email.validity.valid); // false.
```

Đoạn thử trong browser chỉ đúng khi `#user-email` là `HTMLInputElement` có `type=email` và không có script khác can thiệp. Nếu dùng automation, có thể bọc trong `page.evaluate()`.

**Câu 26.** Dùng account/email thử `hocvien@example.test`, backend staging/mocked, cho phép thao tác và tự phục hồi dữ liệu; chặn lệnh gửi production hoặc cấu hình base URL riêng.

**Câu 27.** DOM trạng thái lỗi có thể thêm error summary, `aria-invalid`, `aria-describedby` và thông báo động; scan lúc mới tải không thấy những node/trạng thái đó.

**Câu 28.** Ít nhất ba assert: request đúng **POST /dang-ky**, server trả **303** tới route xác nhận (theo hợp đồng), và trang xác nhận có h1/text đúng; có thể thêm kiểm tra người dùng có đường tiếp tục.

**Câu 29.** Không. Số test pass không chứng minh mọi tiêu chí WCAG, đặc biệt khi không kiểm tra hành trình bàn phím, nội dung/tên và trạng thái động.

### 23.5. Đáp án phần E — Ghi lỗi và báo cáo

**Câu 30.** Một báo cáo mẫu:

```text
ID: WEBHTML-REGISTER-01
Hành trình: J-REGISTER
Phiên bản: A
Bước tái hiện:
  1. Mở /khoa-hoc/html trên môi trường thử.
  2. Nhập một email hợp lệ.
  3. Click nút "Đăng ký".
Kết quả thực trong mã ví dụ:
  - JS đặt text "Đăng ký thành công".
  - Không có thao tác submit form native từ nút type=button.
Kết quả mong đợi:
  - Gửi POST /dang-ky; chờ server xử lý.
  - Chỉ xác nhận thành công khi server trả kết quả hợp lệ.
Ảnh hưởng:
  - Người dùng có thể tin đã đăng ký dù dữ liệu chưa gửi.
Nguyên nhân sơ bộ:
  - Nút type=button và handler viết thông báo thành công giả.
Khắc phục:
  - Form POST, button type=submit, phản hồi server rõ ràng.
Kiểm tra lại:
  - Email sai, server thành công/503, bàn phím, no-JS.
```

Đây là **phân tích từ đoạn code đã cung cấp**, chưa phải một ticket có Network trace được thu thập từ hệ thống thật.

**Câu 31.** Ưu tiên lỗi đăng ký thành công giả: tác vụ chính không đạt nhưng người dùng nhận thông tin sai; ảnh hưởng lớn hơn một vấn đề trang trí. Lỗi bàn phím khiến không mở được giáo trình cũng cần ưu tiên cao vì chặn một nhóm người dùng hoàn thành mục tiêu.

**Câu 32.** Sau sửa label: chạy validator/axe lại, xem accessible name, click nhãn có focus input đúng không, Tab tới input, thử nhập/sửa lỗi và đảm bảo `aria-describedby`/ID references không bị lệch.

**Câu 33.** HTTP 200 chỉ cho biết response thành công theo tầng HTTP; nghiệp vụ có thể trả lỗi trong body. Ngược lại, một POST tạo đăng ký có thể trả 303 chuyển đến trang xác nhận. Cần đối chiếu hợp đồng server và kết quả người dùng thấy.

**Câu 34.** Browser/viewport/cache/JS/input ảnh hưởng khả năng tái hiện. Thiếu chúng, hai người thử có thể gặp DOM/timing/validation khác nhau và khó sửa đúng nguyên nhân.

**Câu 35.** Ví dụ: không cắt label/nút khi màn nhỏ, không cuộn ngang làm mất thao tác, focus nhìn thấy và tự cuộn đúng, thông báo lỗi vẫn đọc được, bảng có phương án đọc khi rộng.

**Câu 36.** Một link có tên “Xem hồ sơ” nhưng trỏ tới `/xoa-tai-khoan`; một alt tồn tại nhưng không mô tả hình; hoặc nút thông báo “Đăng ký thành công” khi không có request. Công cụ có thể không phát hiện logic/ngữ nghĩa ấy, người thử có cơ sở ghi issue.

## 24. Gỡ lỗi sau khi phát hiện: đừng chỉ sửa đúng cảnh báo

Một quy trình phát hiện lỗi hữu ích phải đưa tới **nguyên nhân, cách sửa và phép kiểm tra lại**, không kết thúc ở việc copy một dòng lỗi từ công cụ.

### 24.1. Chuỗi điều tra một vấn đề

```mermaid
flowchart TD
  A["Phát hiện từ tự động hoặc thủ công"] --> B["Gắn hành trình/trạng thái cụ thể"]
  B --> C["Tái hiện trong môi trường kiểm soát"]
  C --> D["Xem source, DOM, accessibility tree, Network"]
  D --> E{"Nguồn lỗi chính?"}
  E -->|HTML/semantics| F["Sửa markup hoặc template"]
  E -->|CSS/focus| G["Sửa style và kiểm tra reflow/focus"]
  E -->|JavaScript| H["Sửa handler/state/lifecycle"]
  E -->|Server/mạng| I["Sửa response, fallback, hợp đồng API"]
  F --> J["Quét và thử lại cả hành trình"]
  G --> J
  H --> J
  I --> J
  J --> K{"Vẫn tái hiện?"}
  K -->|Có| C
  K -->|Không| L["Ghi bằng chứng và đóng lỗi theo quy trình"]
```

### 24.2. Mẫu ticket có thể kiểm chứng

Một issue nên chứa:

| Trường | Nội dung cần ghi |
| --- | --- |
| **ID** | Mã lỗi duy nhất để theo dõi. |
| **Hành trình** | `J-LEARN`/`J-REGISTER` hoặc ID tương ứng. |
| **Môi trường** | Browser/version, OS, viewport, thiết bị, build/commit, trạng thái mạng/cache/JS. |
| **Bước tái hiện** | Từng bước ngắn, dữ liệu đầu vào giả lập đủ cụ thể. |
| **Kết quả thực** | Điều thực sự quan sát được, không chỉ nhận xét “hỏng”. |
| **Kết quả mong đợi** | Nhiệm vụ cần đạt, dựa trên tiêu chí đã xác định. |
| **Tác động** | Ai bị ảnh hưởng? Có chặn nhiệm vụ, mất dữ liệu hoặc gây hiểu lầm không? |
| **Bằng chứng** | Thông báo validator, DOM node, screenshot, video, Network request/response, log test. |
| **Nguyên nhân giả định** | Kết luận có căn cứ hoặc giả thuyết cần xác minh, không tự suy đoán. |
| **Cách sửa và hồi quy** | Phần nguồn cần sửa, các trạng thái/hành trình phải chạy lại. |

Không đưa credential, email người dùng thật, URL có token sống hoặc response chứa dữ liệu nhạy cảm vào ticket công khai.

### 24.3. Mức ưu tiên dựa trên tác vụ, không chỉ “điểm”

| Tình huống | Đánh giá ảnh hưởng thực tế |
| --- | --- |
| Không thể đăng ký và trang báo thành công giả | Chặn tác vụ và gây hiểu nhầm; thường cần sửa trước phát hành. |
| Nút chính không truy cập bằng bàn phím | Chặn nhóm người dùng thực hiện nhiệm vụ; ưu tiên cao. |
| Thông báo server lỗi không thể đọc | Người dùng không biết có cần thử lại; ảnh hưởng luồng xử lý. |
| Bảng thiếu caption nhưng dữ liệu vẫn có thể đọc | Cần sửa theo mức quan trọng của dữ liệu và nhu cầu người dùng. |
| Ảnh trang trí tải chậm | Có thể thấp hơn lỗi form, trừ khi gây vấn đề bố cục/người dùng nghiêm trọng. |
| Chỉ số LCP kém trong nhiều lượt đo | Cần phân tích phần tử LCP, môi trường người dùng và khả năng hành động. |

Không có một công thức độ nghiêm trọng duy nhất cho mọi dự án. Nhưng **báo thành công giả, chặn hành trình, mất dữ liệu và rò dữ liệu** thường đáng quan tâm hơn khác biệt trang trí nhỏ.

### 24.4. Khi sửa một lỗi, những gì có thể bị ảnh hưởng?

Ví dụ sửa `<span onclick>` thành `<a href>`:

- **Cải thiện:** Tab, Enter và ngữ nghĩa link native.
- **Cần kiểm tra lại:** CSS cũ có phụ thuộc class `.pseudo-link`? Link có đích đúng? Có được gắn sự kiện JS gây điều hướng hai lần? Vùng click/touch đủ rõ? Có mở tab mới ngoài ý định?

Ví dụ đổi form GET sang POST:

- **Cải thiện:** Dữ liệu form không tự động thành query chỉ vì dùng GET.
- **Cần kiểm tra lại:** Backend có chấp nhận POST? CSRF/session có đúng? Redirect sau submit? Browser báo lỗi? Dữ liệu người dùng có bị mất khi server lỗi?

Không coi “validator hết lỗi” là kiểm tra hồi quy đủ cho một thay đổi **đụng tới hành vi**.

### 24.5. Cách xử lý phát hiện không tái hiện được

Nếu một cảnh báo chỉ xuất hiện một lần:

1. Ghi lại build, browser, network/cache và dữ liệu.
2. Cố tái hiện từ cùng điều kiện.
3. Xem tool version/ruleset và nội dung DOM.
4. Thử trên browser hoặc trạng thái tương ứng khi có ý nghĩa.
5. Phân loại **chưa tái hiện/đang điều tra**, không tự điền PASS.

Không nên tắt toàn bộ rule chỉ vì một cảnh báo có vẻ phiền. Nếu là false positive có bằng chứng, ghi **lý do ngoại lệ, phạm vi và người phê duyệt** theo quy trình dự án.

## 25. Những ngộ nhận cần tránh khi kết hợp kiểm thử

| Ngộ nhận | Vì sao sai? | Cách tiếp cận đúng |
| --- | --- | --- |
| “Validator pass là HTML đáp ứng toàn bộ trợ năng.” | Cú pháp không tự chứng minh nội dung/luồng tương tác. | Kiểm tra DOM/a11y, bàn phím, screen reader và nhiệm vụ. |
| “Axe không báo lỗi nên người dùng dùng được.” | Rule tự động chỉ bao phủ một phần trạng thái/tiêu chí. | Kiểm tra thủ công theo hành trình, nhất là lỗi động. |
| “Lighthouse 100 nghĩa website hoàn hảo.” | Điểm phụ thuộc audit/phạm vi/môi trường. | Dùng như tín hiệu; đo và thử nhiệm vụ thực. |
| “Không có lỗi Console nghĩa mọi button hoạt động.” | Một button không có handler có thể không ném lỗi. | Kích hoạt, xem Network/response, xác minh kết quả. |
| “Chỉ cần test khi form thành công.” | Invalid/server error/mất mạng là trạng thái người dùng gặp. | Kiểm tra cả đường lỗi và hồi phục. |
| “Chỉ dùng chuột vẫn đủ.” | Bỏ sót focus/keyboard/AT. | Test Tab/Enter/Space và công nghệ hỗ trợ. |
| “Ảnh có alt là đủ.” | Alt có thể vô nghĩa hoặc sai ngữ cảnh. | Đối chiếu ảnh và thông tin tương đương. |
| “Có track caption thì video đã tiếp cận được.” | VTT có thể sai, thiếu hoặc không đồng bộ. | Kiểm thử video/caption/transcript thực tế. |
| “Có h1 là mọi heading đúng.” | Phân cấp và ý nghĩa có thể sai. | Di chuyển theo heading và đối chiếu nội dung. |
| “Network trả 200 thì nghiệp vụ thành công.” | Body có thể báo lỗi, app có thể không hiển thị phản hồi. | Kiểm tra hợp đồng server và kết quả người dùng. |
| “Chỉ chặn một script là đã thử no-JS.” | Những script khác vẫn chạy. | Test context JS disabled riêng. |
| “Tắt CSS không làm thay đổi gì ngoài màu.” | Layout, focus, ẩn/hiện và thứ tự trực quan có thể đổi. | Test tác vụ khi CSS tải bình thường và khi lỗi. |
| “DOM trong Elements giống HTML server gửi.” | Parser/JS có thể sửa DOM. | So sánh View Source/Network Response với Elements. |
| “Trình duyệt tự sửa HTML sai nên khỏi cần validator.” | DOM có thể khác ý định và thay hành vi. | Sửa source chuẩn, rồi thử lại. |
| “Không cần test mobile vì desktop pass.” | Viewport nhỏ có overlay/overflow khác. | Kiểm tra responsive và zoom trong hành trình. |
| “Dùng ARIA thay semantic HTML là tốt hơn.” | ARIA không tự cho native behavior. | Ưu tiên a/button/form/label/table native. |
| “Có role button nghĩa Enter/Space hoạt động.” | `div` role button cần hành vi do tác giả triển khai. | Dùng `button` hoặc test đầy đủ khi custom. |
| “Dùng GET cho mật khẩu rồi gắn no-referrer là đủ.” | Credential vẫn nằm trong URL đích, history/log. | POST qua HTTPS và bảo vệ server. |
| “Test pass trên staging đồng nghĩa backend production an toàn.” | Dữ liệu, cấu hình và tải khác nhau. | Phân biệt phạm vi; bảo mật/monitoring riêng. |
| “Một lần screenshot chứng minh keyboard pass.” | Screenshot không cho thấy điều hướng/focus theo thời gian. | Ghi chuỗi thao tác và kết quả. |
| “Quét trang đầu là đã quét mọi modal/error state.” | DOM động chỉ xuất hiện sau tương tác. | Tạo trạng thái rồi quét/test. |
| “Mọi cảnh báo tự động đều phải sửa đúng như công cụ gợi ý.” | Có thể có false positive/giải pháp không phù hợp nội dung. | Xác minh nguyên nhân, chọn cách sửa giữ hành vi. |
| “Có nhiều test hơn luôn có độ bao phủ tốt hơn.” | Test lặp hời hợt có thể bỏ hành trình rủi ro. | Đo bao phủ theo nhiệm vụ/trạng thái/chế độ truy cập. |
| “CI pass nghĩa không cần người kiểm thử.” | Không bao phủ đầy đủ ý nghĩa, trợ năng, lỗi dịch vụ thực. | CI sàng lọc sớm, manual review ở mốc phù hợp. |

## 26. Checklist một vòng kiểm thử phối hợp

Đây là checklist **có thể sao chép** để rà một bài học/trang WEB_HTML trước khi bàn giao.

### 26.1. Hành trình và phạm vi

```text
[ ] Đã xác định mục tiêu người dùng và điểm kết thúc.
[ ] Có ít nhất hành trình đọc/điều hướng và hành trình form nếu trang có form.
[ ] Có kịch bản dữ liệu hợp lệ, không hợp lệ và lỗi server/mạng.
[ ] Đã xác định trình duyệt, viewport, dữ liệu, quyền truy cập và build.
[ ] Không dùng credential hoặc thông tin cá nhân thật cho thử nghiệm.
[ ] Có tiêu chí PASS/FAIL/NOT TESTED rõ ràng.
```

### 26.2. Công cụ tự động

```text
[ ] HTML nguồn đã được validator/linter phù hợp kiểm tra.
[ ] Các lỗi parse, ID, nhãn và thuộc tính quan trọng được xử lý.
[ ] Đã xem DOM hiện tại khác nguồn ở đâu.
[ ] Axe/a11y audit được chạy trên các trạng thái cần thiết.
[ ] Kết quả audit có ruleset/version/phạm vi rõ.
[ ] Lighthouse/Performance được dùng đúng mục đích và có baseline.
[ ] Network được kiểm tra: request, status, redirect và lỗi tải.
[ ] Có E2E test cho các kỳ vọng xác định được của hành trình chính.
```

### 26.3. Kiểm tra thủ công

```text
[ ] Dùng Tab và Shift+Tab đi qua hành trình.
[ ] Link kích hoạt bằng Enter, button bằng phím phù hợp.
[ ] Focus luôn xác định được khi cần, không bị mắc kẹt.
[ ] Heading và landmark hỗ trợ tìm nội dung.
[ ] Tên điều khiển khớp nội dung nhìn thấy và chức năng thật.
[ ] Input có label, mô tả; validation và thông báo lỗi giúp sửa.
[ ] Bảng có caption/header phù hợp nội dung.
[ ] Alt, caption, transcript phản ánh thông tin thực của media.
[ ] Đã thử công nghệ hỗ trợ trên những hành trình ưu tiên.
[ ] Đã thử mobile, zoom và trạng thái focus/lỗi trên viewport nhỏ.
```

### 26.4. Tải tài nguyên và độ bền

```text
[ ] Ảnh 404 không làm biến mất thông tin quan trọng.
[ ] CSS lỗi không làm HTML không thể đọc hoặc link/form mất ngữ nghĩa.
[ ] JS phụ lỗi không làm trang rỗng hay button giả thành công.
[ ] Đã thử no-JS độc lập với chặn một file JS.
[ ] API/server lỗi cho người dùng thông báo đúng và đường tiếp tục.
[ ] Không báo thành công trước khi nhận được kết quả có căn cứ.
[ ] Network chậm không khiến trang kẹt vô thời hạn mà không có trạng thái.
[ ] Nội dung, link, bảng và form cốt lõi có trong HTML khi phù hợp.
```

### 26.5. Báo cáo, sửa và hồi quy

```text
[ ] Mỗi lỗi có hành trình, bước tái hiện và kết quả mong đợi.
[ ] Có ảnh/DOM/Network/log làm bằng chứng ở môi trường được phép.
[ ] Mức ưu tiên dựa trên tác động tới nhiệm vụ và người dùng.
[ ] Không đưa token hoặc thông tin cá nhân thật vào ticket.
[ ] Sửa tại nguồn HTML/CSS/JS/server gây lỗi, không chỉ che triệu chứng.
[ ] Chạy lại công cụ liên quan sau sửa.
[ ] Thử lại toàn bộ hành trình cùng đường lỗi, bàn phím và no-JS.
[ ] Nêu rõ các mục chưa kiểm tra trước khi bàn giao.
```

## 27. Tài liệu tra cứu

Những nguồn dưới đây có thể dùng để tìm hiểu thêm về **kỹ thuật kiểm tra**, nhưng hãy chọn quy trình, ruleset và công cụ theo hệ thống thực tế:

- [WHATWG HTML Living Standard](https://html.spec.whatwg.org/multipage/): cấu trúc HTML, ngữ nghĩa phần tử, biểu mẫu và HTML parser.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra HTML nguồn/markup được cung cấp.
- [HTMLHint](https://htmlhint.com/): một công cụ lint HTML có cấu hình luật.
- [html-validate](https://html-validate.org/): linter/validator hỗ trợ workflow tích hợp.
- [W3C WAI — Evaluating Web Accessibility Overview](https://www.w3.org/WAI/test-evaluate/): phương pháp đánh giá trợ năng, công cụ và người kiểm tra.
- [W3C WAI — Easy Checks](https://www.w3.org/WAI/test-evaluate/preliminary/): những kiểm tra thủ công sơ bộ như title, headings, alt, keyboard.
- [W3C WAI — WCAG 2 Overview](https://www.w3.org/WAI/standards-guidelines/wcag/): tiêu chuẩn và mức yêu cầu trợ năng.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn, validation và phản hồi lỗi.
- [W3C WAI — Tables Tutorial](https://www.w3.org/WAI/tutorials/tables/): caption, headers và cấu trúc bảng dữ liệu.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): văn bản thay thế theo mục đích hình.
- [W3C WAI — Media Accessibility User Requirements](https://www.w3.org/TR/media-accessibility-reqs/): nhu cầu tiếp cận media.
- [axe-core](https://github.com/dequelabs/axe-core): bộ quy tắc kiểm thử trợ năng tự động và phạm vi.
- [Playwright — Test](https://playwright.dev/docs/intro): tự động hóa tương tác trình duyệt theo hành trình.
- [Playwright — Locators](https://playwright.dev/docs/locators): chọn phần tử theo role/name và thuộc tính.
- [Lighthouse](https://developer.chrome.com/docs/lighthouse/overview/): audit hiệu năng, trợ năng và các mục kiểm tra khác tùy phiên bản.
- [Chrome DevTools — Network](https://developer.chrome.com/docs/devtools/network/): xem request, status, timing, headers, chặn request.
- [Chrome DevTools — Performance](https://developer.chrome.com/docs/devtools/performance/): quan sát timeline tải, scripting, layout, render.
- [MDN — Accessibility](https://developer.mozilla.org/en-US/docs/Web/Accessibility): HTML, ARIA và thực hành trợ năng.
- [MDN — Constraint validation](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Constraint_validation): kiểm tra dữ liệu biểu mẫu ở trình duyệt.
- [MDN — DOMContentLoaded](https://developer.mozilla.org/en-US/docs/Web/API/Document/DOMContentLoaded_event): thời điểm DOM đã được parse và những giới hạn cần hiểu.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): bối cảnh kiểm thử bảo mật rộng hơn HTML validation.

**Không công cụ nào trong danh sách này tự cấp chứng nhận website đạt mọi tiêu chí.** Hãy xem tài liệu của phiên bản công cụ bạn thực sự dùng và ghi rõ phương pháp thử.

## Ghi nhớ

Để **sử dụng công cụ tự động cùng kiểm tra thủ công theo hành trình**, trước tiên hãy xác định **người dùng cần làm gì, từ đâu đến đâu và điều gì có thể thất bại**. Sau đó kết hợp validator/linter để phát hiện lỗi HTML nguồn; axe/Lighthouse để tìm những dấu hiệu có thể tự động kiểm tra; DevTools để xem DOM hiện tại, accessibility tree, request, timing và lỗi thực thi; E2E automation để kiểm tra các điều kiện chức năng lặp lại. **Mỗi công cụ chỉ trả lời một tập câu hỏi có giới hạn**, không tự chứng minh nội dung đúng nghĩa hoặc người dùng hoàn thành tác vụ.

Phần kiểm tra **thủ công** phải đi cùng hành trình: đọc heading, link và bảng; dùng Tab/Enter/Space; kiểm tra focus; thử nhập sai và sửa biểu mẫu; đọc thông báo lỗi bằng công nghệ hỗ trợ; xem ảnh, video và tài liệu thay thế; phóng to và thử màn hình nhỏ. Đặc biệt, cần thử **JS/CSS/ảnh/API bị lỗi hoặc mạng chậm**, vì HTML có ngữ nghĩa và nội dung dự phòng giúp người dùng tiếp tục thay vì gặp trang trống hoặc thông báo thành công giả.

Khi phát hiện lỗi, **ghi bước tái hiện và bằng chứng**, xác định nguyên nhân trong HTML, CSS, JavaScript hoặc server, sửa ở đúng nguồn rồi chạy lại **cả phép kiểm tra tự động và hành trình thủ công**. Một trang tốt không chỉ có báo cáo xanh; nó phải **đọc được, thao tác được, phản hồi trung thực và bền vững trước những điều kiện thực tế**.
