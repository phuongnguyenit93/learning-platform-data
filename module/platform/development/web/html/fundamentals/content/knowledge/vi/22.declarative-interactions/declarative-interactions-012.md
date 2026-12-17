# Tránh giấu thông tin bắt buộc sau cơ chế tương tác không hoạt động

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **thông tin bắt buộc để hiểu hoặc hoàn tất một tác vụ** với nội dung bổ sung có thể thu gọn.
- Giải thích vì sao nội dung đã có trong **DOM** chưa chắc người dùng có thể đọc hoặc thao tác nếu nó bị `hidden`, `display: none`, `inert` hay một cơ chế tương tác không hoạt động che đi.
- Chọn giải pháp HTML đúng ngữ nghĩa: `details`/`summary` cho nội dung bổ sung; `a href` cho điều hướng thực; `button` cho thao tác; `dialog` hoặc `popover` chỉ khi phù hợp.
- Thiết kế tương tác theo hướng **HTML-first / progressive enhancement** để thông tin quan trọng vẫn sử dụng được khi JavaScript tắt, tải chậm hoặc gặp lỗi.
- Nêu sự khác biệt giữa việc tiết lộ nội dung bằng HTML, CSS và JavaScript; hiểu giới hạn của `:hover`, `:focus`, `aria-expanded`, `aria-hidden` và `hidden`.
- Xử lý focus, bàn phím, trạng thái mở/đóng và nội dung thay thế mà không làm người dùng mất vị trí hoặc mất quyền truy cập thông tin.
- Nhận diện những tình huống đặc biệt quan trọng trong trang cho thuê: **giá, tiền cọc, điều kiện hủy, phí phát sinh, hạn chót và yêu cầu xác nhận**.
- Kiểm thử giao diện ở chế độ không có JavaScript/CSS, màn hình nhỏ, mạng chậm, dùng bàn phím, trình đọc màn hình và khi một phần tương tác không được hỗ trợ.

## 1. Vấn đề: một nút “Xem thêm” không hoạt động có thể làm mất thông tin

Giả sử trang giới thiệu phòng hiển thị:

```text
Phòng 201 — Giá thuê: 5.000.000 đồng/tháng

                    [Xem chi tiết chi phí]
                              │
                          (JavaScript)
                              │
                              ▼
                 Tiền cọc: 5.000.000 đồng
                 Điện, nước tính riêng
                 Điều kiện trả cọc: ...
```

Khi JavaScript chạy đúng, nút có thể mở một hộp thông tin. Nhưng nếu script bị chặn, chưa tải xong, lỗi lúc khởi tạo hoặc sự kiện nhấn nút không được gắn, người dùng có thể **không biết** rằng còn tiền cọc và những khoản phí khác.

Đó không chỉ là một nút bị hỏng. Nếu thông tin ẩn là điều kiện để đưa ra quyết định, người dùng có thể hiểu sai tổng chi phí hoặc không thể hoàn thành tác vụ.

Một ví dụ mã dễ mắc lỗi:

```html
<h2>Phòng 201</h2>
<p>Giá thuê: 5.000.000 đồng/tháng</p>

<button type="button" onclick="hienChiPhi()">
  Xem chi tiết chi phí
</button>

<div id="chi-phi" hidden>
  <p>Tiền cọc: 5.000.000 đồng.</p>
  <p>Điện, nước tính riêng.</p>
</div>
```

Trong đoạn này, `div` **đã bị ẩn ngay trong HTML**. Nếu hàm `hienChiPhi()` không tồn tại hoặc JavaScript không chạy, nút không thể mở vùng chứa. Nội dung vẫn có trong mã nguồn/DOM nhưng **không được trình bày theo cách thông thường**.

**Nguyên tắc cốt lõi:**

> Thông tin cần thiết để hiểu, quyết định hoặc hoàn thành tác vụ phải có **một đường tiếp cận đáng tin cậy** không phụ thuộc vào một hiệu ứng tương tác dễ hỏng. Nếu thông tin mang tính thiết yếu, ưu tiên hiển thị rõ ngay tại điểm người dùng cần nó.

“Đường tiếp cận đáng tin cậy” có thể là văn bản HTML luôn hiển thị hoặc một liên kết thực tới trang tài liệu có nội dung đầy đủ. Với những sự thật trực tiếp ảnh hưởng quyết định, như **giá và khoản cọc**, cách tốt nhất thường là **hiển thị trực tiếp**, không buộc người dùng mở lớp phủ.

## 2. Phân loại nội dung trước khi chọn cơ chế đóng/mở

Không phải tất cả thông tin đều cần có cùng mức độ hiển thị. Trước khi viết `details`, `dialog` hay script, hãy phân loại nội dung theo hậu quả nếu người dùng không xem được.

| Nội dung | Vai trò với tác vụ | Cách trình bày nên ưu tiên |
| --- | --- | --- |
| Giá thuê, chu kỳ thanh toán, tiền cọc | Quyết định chi phí | Văn bản/bảng HTML hiển thị ngay. |
| Phí điện, nước, quản lý, gửi xe nếu áp dụng | Ảnh hưởng tổng chi phí | Hiển thị công khai, không chỉ trong popover. |
| Điều kiện hoàn cọc/hủy, thời hạn thông báo trước | Điều kiện quan trọng của quyết định | Tóm tắt dễ thấy, kèm liên kết tới điều khoản đầy đủ. |
| Thời hạn đặt lịch, điều kiện đối tượng đủ tiêu chuẩn | Ảnh hưởng khả năng thực hiện | Văn bản/nhãn rõ gần tác vụ. |
| Nhãn trường, trường bắt buộc, hướng dẫn xử lý lỗi | Cần để hoàn tất biểu mẫu | Luôn đọc được tại bước tương ứng. |
| Định nghĩa từ chuyên môn, giải thích sâu hơn | Bổ sung | Có thể dùng `details`, popover hoặc liên kết. |
| Ảnh phụ, mẹo sắp xếp hành lý, thông tin tham khảo | Bổ sung | Có thể thu gọn hoặc tải theo yêu cầu. |
| Sơ đồ dài, tài liệu chính thức nhiều trang | Quan trọng tùy ngữ cảnh | Tóm tắt trọng yếu hiển thị + liên kết tài liệu gốc. |
| Trạng thái “đã gửi yêu cầu” | Kết quả của tác vụ | Chỉ khẳng định khi có phản hồi xử lý thực từ máy chủ. |

### Một câu hỏi kiểm tra nhanh

Hãy tự hỏi: **“Nếu người dùng không thể kích hoạt nút mở nội dung này, họ có mất một thông tin cần để quyết định hoặc thực hiện đúng thao tác không?”**

- **Có:** đưa thông tin ra HTML luôn đọc được hoặc cung cấp một đường tiếp cận độc lập, phù hợp tại điểm cần.
- **Không, chỉ mất giải thích phụ:** có thể đặt trong cơ chế thu gọn/tiết lộ, miễn là điều khiển đó có tên, thao tác được và được kiểm tra.
- **Chưa rõ:** xem lại hành trình người dùng và tính chất rủi ro. Với dữ liệu ảnh hưởng tiền bạc, thời hạn hoặc sự đồng ý, nên nghiêng về hiển thị rõ.

Không nên chỉ đánh giá theo sự thuận tiện của người phát triển hoặc độ gọn của giao diện. Một giao diện ngắn hơn chưa chắc khiến người dùng hoàn thành tác vụ tốt hơn.

## 3. “Có trong DOM” không có nghĩa là “người dùng nhìn thấy”

Trình duyệt phân tích HTML để tạo **DOM**. Sau đó CSS và trạng thái phần tử quyết định nội dung nào được trình bày, nhận focus và xuất hiện với công nghệ hỗ trợ.

```html
<div id="thong-tin" hidden>
  <p>Tiền cọc: 5.000.000 đồng.</p>
</div>
```

Bạn có thể thấy phần tử này trong DevTools → Elements. Tuy nhiên, với thuộc tính `hidden` thông thường, nội dung không được hiển thị và thường không tham gia cây tiếp cận. Người dùng không nên phải mở DevTools để đọc một thông tin thiết yếu.

So sánh các cơ chế:

| Cơ chế | Tác động chính | Điều phải cân nhắc |
| --- | --- | --- |
| `hidden` | Đánh dấu nội dung chưa có trạng thái trình bày thông thường. | Không giấu thông tin bắt buộc rồi chỉ trông chờ script bỏ `hidden`. |
| CSS `display: none` | Bỏ phần tử và các con khỏi bố cục hiển thị. | Nội dung thường cũng không có mặt trong cây tiếp cận thông thường. |
| CSS `visibility: hidden` | Ẩn nội dung theo cách hiển thị của CSS. | Không thể coi nội dung vẫn đọc được chỉ vì còn chỗ bố cục. |
| `inert` | Làm vùng nội dung không tương tác/focus theo cơ chế inert. | Không dùng để vô hiệu hóa vùng cần thao tác hay đọc ngay. |
| `aria-hidden="true"` | Yêu cầu ẩn vùng khỏi cây tiếp cận. | **Không tự làm nội dung biến mất về mặt thị giác**; tránh dùng trên vùng có phần tử tương tác đang focus. |
| `aria-expanded="false"` trên nút | Mô tả trạng thái mở/đóng của điều khiển. | **Không tự ẩn** nội dung và không tạo logic mở/đóng. |
| `opacity: 0` | Có thể khiến nội dung trong suốt. | Không mặc định rằng phần tử ngừng nhận focus hoặc ngừng xuất hiện với công nghệ hỗ trợ. |
| Đưa nội dung ra ngoài màn hình bằng CSS | Thay đổi vị trí hiển thị. | Có thể vẫn tạo thứ tự focus khó hiểu; không dùng như cơ chế khóa nội dung. |

Những cơ chế này **không hoán đổi cho nhau**. `aria-hidden` không thay cho CSS `display: none`, và `aria-expanded` không tự vận hành một menu hay panel.

### Đừng giấu một điều khiển có focus

Nếu người dùng đang ở trong vùng tương tác rồi script bất ngờ đặt `hidden` hoặc `inert` lên vùng đó, focus có thể trở nên khó hiểu hoặc bị chuyển theo cách không mong muốn.

Khi đóng một panel hoặc dialog, hãy bảo đảm focus chuyển về vị trí hợp lý, thường là **nút đã mở nội dung**. Điều khiển nhận focus nên có dấu focus nhìn thấy được.

### Ẩn trường bắt buộc trong form cũng có hệ quả

```html
<form action="/dang-ky" method="post">
  <label for="email">Email</label>
  <input id="email" name="email" type="email" required>

  <div hidden>
    <label for="ngay-xem">Ngày xem phòng</label>
    <input id="ngay-xem" name="ngay_xem" type="date" required>
  </div>

  <button type="submit">Gửi</button>
</form>
```

Nếu trường `ngay-xem` không được nhập nhưng vẫn là ứng viên của kiểm tra hợp lệ, trình duyệt có thể không focus được nó vì vùng cha bị ẩn; lỗi kiểu “invalid form control is not focusable” có thể xảy ra. **Ẩn một vùng không tự loại các điều khiển bên trong khỏi mọi quy tắc xác thực biểu mẫu.**

Với form nhiều bước, cần chiến lược riêng: hiển thị bước có lỗi trước khi yêu cầu sửa; không chỉ đặt `hidden` rồi hy vọng trình duyệt xử lý mọi thứ. Và máy chủ vẫn phải kiểm tra mọi dữ liệu được gửi.

## 4. `details` và `summary`: cơ chế thu gọn có sẵn của HTML

Khi nội dung **thật sự là phần bổ sung**, `details` và `summary` là lựa chọn quan trọng vì trình duyệt có thể mở/đóng theo ngữ nghĩa HTML mà **không cần JavaScript tự viết**.

```html
<details>
  <summary>Cách kiểm tra hệ thống điện trong phòng</summary>
  <p>
    Hỏi người quản lý về công tơ điện, thử công tắc và
    xác nhận tình trạng các ổ cắm trước khi nhận phòng.
  </p>
</details>
```

- `details` tạo vùng nội dung có thể mở/đóng.
- `summary` là tên/điều khiển hiển thị của vùng. Nên đặt `summary` làm phần tử `summary` đầu tiên ở bên trong `details`.
- Khi đóng, phần nội dung còn lại không hiển thị theo cách thông thường.
- Người dùng thường có thể kích hoạt `summary` bằng chuột, cảm ứng hoặc bàn phím theo hỗ trợ của trình duyệt.
- Trạng thái mở có thể được biểu thị bằng thuộc tính Boolean `open`.

Ví dụ mở sẵn:

```html
<details open>
  <summary>Thông tin cần biết khi xem phòng</summary>
  <p>Hỏi rõ phí điện, nước và điều kiện trả cọc.</p>
</details>
```

`open` làm nội dung bắt đầu ở trạng thái mở, nhưng người dùng **có thể đóng lại**. Vì vậy, nếu một khoản tiền cọc cần được đọc trước khi nhấn “Đặt lịch”, đừng chỉ đặt nó trong `details open` rồi coi là đã giải quyết mọi vấn đề. Dễ hiểu hơn là đưa thông tin đó vào đoạn/bảng **luôn hiển thị**, còn `details` chứa lời giải thích sâu hơn.

### Ví dụ dùng đúng: chi phí chính thấy ngay, giải thích nằm trong details

```html
<section aria-labelledby="chi-phi-phong">
  <h2 id="chi-phi-phong">Chi phí phòng 201</h2>

  <dl>
    <dt>Tiền thuê</dt>
    <dd>5.000.000 đồng/tháng</dd>

    <dt>Tiền cọc</dt>
    <dd>5.000.000 đồng</dd>

    <dt>Điện, nước</dt>
    <dd>Tính riêng theo điều kiện hợp đồng</dd>
  </dl>

  <details>
    <summary>Giải thích cách xác nhận phí điện, nước</summary>
    <p>
      Hỏi về đơn giá, cách đọc công tơ và thời điểm chốt
      chỉ số. Đề nghị đối chiếu các khoản phí trong hợp đồng.
    </p>
  </details>
</section>
```

Nếu `details` không được hỗ trợ theo cách mong muốn trên một trình duyệt cụ thể, phần **chi phí chính** vẫn nằm ngoài nó và không bị mất. Tài liệu học tập nên kiểm tra trạng thái mở/đóng và cách đọc bằng công nghệ hỗ trợ, thay vì suy đoán dựa trên ảnh giao diện.

### Khi nào không nên dùng `details`?

- Để giấu toàn bộ **giá, cọc và các loại phí** mà người dùng cần biết trước khi quyết định.
- Để giấu hướng dẫn bắt buộc nhập form mà không có cách xem thuận tiện tại trường.
- Để thay một liên kết điều hướng sang một trang khác.
- Để mô phỏng một menu phức tạp có các yêu cầu quản lý focus mà bạn chưa kiểm tra.
- Để chứa trường `required` theo một cách khiến trường bị ẩn vẫn làm form không gửi được mà người dùng không tìm thấy lỗi.

Một số nội dung có thể thu gọn hợp lý khi **chỉ là giải thích phụ**, không ảnh hưởng khả năng hiểu thông tin cơ bản.

## 5. `popover`: vùng nổi là tùy chọn, không phải nơi duy nhất chứa dữ liệu thiết yếu

HTML hỗ trợ cơ chế `popover` và những điều khiển khai báo như `popovertarget` trên các trình duyệt có hỗ trợ phù hợp. Nó có ích khi người dùng cần **giải thích ngắn**, ví dụ một chú giải bên cạnh thuật ngữ.

```html
<p>
  Tiền cọc: <strong>5.000.000 đồng</strong>.
  Điều kiện hoàn cọc được nêu trong hợp đồng.
</p>

<button
  type="button"
  popovertarget="chu-giai-coc"
>
  Giải thích thêm về tiền cọc
</button>

<div id="chu-giai-coc" popover>
  <p>
    Đây là khoản có thể được xử lý theo điều khoản hợp đồng.
    Hãy xem thời hạn, điều kiện khấu trừ và hoàn trả cụ thể.
  </p>
</div>

<p>
  <a href="/dieu-khoan-hoan-coc">
    Đọc điều khoản hoàn cọc đầy đủ
  </a>
</p>
```

**Lưu ý:** đường dẫn `/dieu-khoan-hoan-coc` là URL minh họa, chỉ hoạt động khi website thực sự cung cấp trang đích. Nội dung popover chỉ là giải thích bổ sung; thông tin tiền cọc và liên kết điều khoản **vẫn hiện trong HTML**.

Các điểm cần hiểu:

1. `popover` tạo một dạng nội dung có thể xuất hiện ở lớp trên của giao diện trên trình duyệt hỗ trợ.
2. `popovertarget` khai báo đích theo ID; `button type="button"` tránh gửi form khi chỉ cần mở chú giải.
3. Cơ chế khai báo có thể hoạt động **không cần JavaScript riêng**, nhưng mức độ hỗ trợ phụ thuộc trình duyệt/phiên bản và cách sử dụng.
4. Popover **không mặc định là dialog modal**, không tự đảm bảo người dùng phải xử lý nội dung trước khi quay lại trang.
5. Nội dung bắt buộc không nên chỉ xuất hiện trong popover. Nếu popover không bật được hoặc hành vi không phù hợp với thiết bị, người dùng vẫn cần cách đọc nội dung chính.
6. Nếu popover chứa điều khiển tương tác, cần thử vị trí focus, thứ tự Tab, thao tác đóng và khả năng đọc màn hình.

### Không nhầm popover với tooltip chỉ xuất hiện khi hover

Một tooltip phụ thuộc rê chuột có thể không mở được với màn hình cảm ứng hoặc bàn phím. Popover có nút kích hoạt rõ ràng có thể dễ thao tác hơn, nhưng **đừng biến popover thành nguồn duy nhất của một điều kiện quan trọng**.

Trước khi chọn popover, hãy hỏi: “Thông tin này có thể đặt thành một đoạn văn ngắn ngay trên trang không?”. Nhiều khi văn bản thường trực đơn giản và bền vững hơn.

## 6. `dialog`: không phải phương án an toàn để giấu thông tin bắt buộc

`dialog` là phần tử cho giao diện hộp thoại. Với hỗ trợ và logic phù hợp, JavaScript có thể gọi `showModal()` để mở hộp thoại modal hoặc `show()` để hiển thị dạng không modal.

```html
<dialog id="hop-thoai">
  <h2>Hướng dẫn bổ sung</h2>
  <p>Đọc các thông tin bổ sung khi kiểm tra phòng.</p>
  <form method="dialog">
    <button>Đóng</button>
  </form>
</dialog>
```

Khi chỉ có HTML như trên, một `dialog` không mang thuộc tính `open` thường **không hiển thị**. Nếu script mở dialog không chạy, nội dung bên trong có thể không tới được người dùng. Đặt tất cả điều khoản bắt buộc **chỉ trong dialog** sẽ có cùng rủi ro như một panel bị `hidden`.

**Cần phân biệt:**

- `dialog.showModal()` mở dialog dạng modal khi được hỗ trợ, với hành vi tập trung tương tác vào hộp thoại theo cơ chế trình duyệt.
- `dialog.show()` mở dạng không modal.
- Tự thêm thuộc tính `open` vào dialog **không tương đương** gọi `showModal()` để tạo một hộp thoại modal đúng nghĩa.
- `form method="dialog"` có thể hỗ trợ đóng dialog; nó **không phải** thao tác gửi dữ liệu thanh toán hoặc ghi nhận yêu cầu trên máy chủ.
- Dialog cần tên/tiêu đề rõ ràng, hành vi đóng phù hợp và quản lý focus được kiểm tra thực tế.

### Mẫu có đường dự phòng

```html
<p>
  Trước khi đặt lịch, đọc
  <a href="/dieu-khoan-thue">điều khoản thuê đầy đủ</a>.
</p>

<!-- Nút JS chỉ dùng để xem trước, không thay liên kết thật -->
<button type="button" id="mo-xem-truoc" hidden>
  Xem trước phần giải thích
</button>

<dialog id="xem-truoc">
  <h2>Giải thích điều khoản</h2>
  <p>
    Nội dung này giúp hiểu điều khoản;
    bản đầy đủ luôn nằm ở trang điều khoản.
  </p>
  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>

<script>
  const nutMo = document.getElementById('mo-xem-truoc');
  const hopThoai = document.getElementById('xem-truoc');

  if (nutMo && hopThoai &&
      typeof hopThoai.showModal === 'function') {
    nutMo.addEventListener('click', () => {
      hopThoai.showModal();
    });

    nutMo.hidden = false;
  }
</script>
```

Điểm đáng chú ý: **liên kết điều khoản luôn hiện**; nút mở dialog chỉ được hiển thị khi mã xử lý đã sẵn sàng và trình duyệt có phương thức cần thiết. Nếu JavaScript bị chặn, người dùng vẫn đọc được điều khoản qua liên kết thật.

Đối với dialog phức tạp, bạn còn phải thử trả focus về nút mở khi đóng, hành vi phím Escape, tiêu đề có thể đọc được và thứ tự tab. Không dựa vào một ví dụ ngắn để khẳng định mọi yêu cầu truy cập đều tự hoàn chỉnh.

## 7. Vì sao CSS `:hover` không thể giữ vai trò duy nhất?

Một số giao diện giấu hướng dẫn sau hành vi rê chuột:

```html
<div class="thuat-ngu">
  <span>Phí quản lý</span>
  <span class="giai-thich">
    Khoản phí này được tính riêng mỗi tháng.
  </span>
</div>
```

```css
.giai-thich {
  display: none;
}

.thuat-ngu:hover .giai-thich {
  display: inline;
}
```

Vấn đề:

- Người dùng bàn phím có thể **không kích hoạt `:hover`**.
- Trên thiết bị cảm ứng, “rê chuột” có thể không tồn tại hoặc hành vi không nhất quán.
- Một `span` chỉ là văn bản, không mặc nhiên là điều khiển có thể focus.
- Hướng dẫn bị ẩn theo CSS có thể không sẵn cho trình đọc màn hình trong trạng thái đóng.
- Nếu đây là phí bắt buộc, người dùng có thể không hề biết có khoản tiền đó.

Nếu thật sự là nội dung **bổ sung**, có thể dùng `details` hoặc một nút mở popover được hỗ trợ. Nếu là khoản phí quan trọng, hãy **hiển thị khoản phí đó trực tiếp** rồi mới bổ sung chú giải.

### `:focus-within` hữu ích nhưng không sửa hoàn toàn mô hình sai

CSS có thể bổ sung trạng thái focus:

```css
.nhom-giai-thich:hover .noi-dung-phu,
.nhom-giai-thich:focus-within .noi-dung-phu {
  display: block;
}
```

Quy tắc này có thể mở rộng cách hiển thị khi focus nằm trong nhóm, nhưng chỉ có ý nghĩa nếu nhóm thực sự chứa một điều khiển có thể focus. Nó không tự biến `span` thành nút đúng ngữ nghĩa, không cung cấp trạng thái mở/đóng rõ, và **không làm cho dữ liệu thiết yếu trở thành an toàn nếu toàn bộ nội dung vẫn bị ẩn theo mặc định**.

## 8. Liên kết thật đáng tin hơn một phần tử chỉ giả làm liên kết

Nếu hành động là **đi đến một trang chứa nội dung**, dùng `a href` thật:

```html
<p>
  <a href="/chinh-sach-hoan-coc">
    Đọc đầy đủ điều kiện hoàn tiền cọc
  </a>
</p>
```

Đừng thay bằng:

```html
<!-- Không nên: nếu script không chạy sẽ không đi đâu -->
<span onclick="moTrangDieuKhoan()">
  Đọc điều kiện hoàn tiền cọc
</span>

<!-- Không nên: href="#" không phải đích tài liệu cần đọc -->
<a href="#" onclick="moTrangDieuKhoan()">
  Đọc điều kiện hoàn tiền cọc
</a>
```

Những ví dụ sai có thể thiếu thao tác bàn phím, tên/đích điều hướng rõ ràng, khả năng mở bằng tab khác và tính hoạt động khi JavaScript hỏng.

**Quy tắc thực hành:** hành động **đi đến URL** → `a href`; hành động **thực hiện thao tác trong trang** → `button type="button"`, hoặc phần tử HTML khai báo đúng mục đích như `summary` bên trong `details`.

### Liên kết trong trang vẫn cần đích hiện hữu

```html
<a href="#chi-phi-chi-tiet">Đi đến phần chi phí</a>

<section id="chi-phi-chi-tiet" aria-labelledby="tieu-de-chi-phi">
  <h2 id="tieu-de-chi-phi">Chi phí cần xác nhận</h2>
  <p>Tiền cọc: 5.000.000 đồng.</p>
</section>
```

Liên kết fragment như trên có thể hoạt động với HTML gốc, không cần JavaScript. Nhưng nếu phần tử đích đang bị `hidden` hoặc `display: none`, điều hướng đến `#chi-phi-chi-tiet` **không tự bảo đảm nội dung ẩn sẽ mở**. Đừng dùng fragment làm “cơ chế dự phòng” nếu đích vẫn bị khóa bởi trạng thái hiển thị.

## 9. Progressive enhancement: HTML đọc được trước, tương tác bổ sung sau

*Mẫu thiết kế tăng cường dần* (*progressive enhancement*) bắt đầu từ nội dung và chức năng tối thiểu **đã có trong HTML**; sau đó CSS cải thiện trình bày, JavaScript bổ sung tương tác.

```text
HTML gốc
 ├─ Tiêu đề, chi phí, điều khoản tóm tắt: luôn có
 ├─ Liên kết đến trang chi tiết: có href thật
 └─ Biểu mẫu: có action/method và nút submit thật
             │
             ▼
CSS có hoặc không
 └─ Nội dung vẫn có nghĩa, không bị khóa trong hiệu ứng
             │
             ▼
JavaScript khởi tạo thành công
 └─ Có thể thêm chú giải mở/đóng, hỗ trợ tìm kiếm,
    xem trước hoặc cải thiện phản hồi
             │
             ▼
Máy chủ
 └─ Kiểm tra dữ liệu, quyền và trạng thái; phản hồi thật
```

### Mẫu lỗi: ẩn trước, hy vọng script mở sau

```html
<button type="button" id="nut-mo">Xem giải thích</button>
<div id="giai-thich" hidden>
  <p>Đây là thông tin cần thiết.</p>
</div>

<script src="/js/mo-giai-thich.js"></script>
```

Nếu tệp `/js/mo-giai-thich.js` không tải, không có listener; nội dung bị ẩn mãi. Nếu đây là điều kiện bắt buộc, hậu quả đặc biệt nghiêm trọng.

### Mẫu an toàn: nội dung hiện mặc định, chỉ thu gọn phần phụ khi mã đã sẵn sàng

```html
<section aria-labelledby="thong-tin-bo-sung">
  <h2 id="thong-tin-bo-sung">Lưu ý khi kiểm tra phòng</h2>

  <button
    id="nut-thu-gon"
    type="button"
    aria-controls="meo-kiem-tra"
    aria-expanded="true"
    hidden
  >
    Ẩn các mẹo bổ sung
  </button>

  <div id="meo-kiem-tra">
    <p>
      Hãy thử khóa cửa, kiểm tra áp lực nước và ghi nhận
      tình trạng thiết bị khi bàn giao phòng.
    </p>
  </div>
</section>

<script>
  const button = document.getElementById('nut-thu-gon');
  const panel = document.getElementById('meo-kiem-tra');

  if (button && panel) {
    button.addEventListener('click', () => {
      const willOpen = panel.hidden;
      panel.hidden = !willOpen;
      button.setAttribute('aria-expanded', String(willOpen));
      button.textContent = willOpen
        ? 'Ẩn các mẹo bổ sung'
        : 'Xem các mẹo bổ sung';
    });

    // Chỉ thu gọn nội dung phụ sau khi listener đã gắn.
    panel.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    button.textContent = 'Xem các mẹo bổ sung';
    button.hidden = false;
  }
</script>
```

**Điều kiện sử dụng:** `meo-kiem-tra` chứa **mẹo bổ sung**, không phải phí, điều khoản hay hướng dẫn bắt buộc. Nếu JavaScript không chạy, `button` vẫn ẩn nhưng `panel` **hiển thị bình thường**, nên người dùng không mất nội dung. Nếu script chạy, nó gắn listener rồi mới chuyển sang chế độ thu gọn và hiển thị nút.

`aria-controls="meo-kiem-tra"` cho biết nút điều khiển panel nào; `aria-expanded` phản ánh trạng thái mở/đóng. Hai thuộc tính ARIA **không tự ẩn/hiện panel**; hành vi do đoạn JavaScript thực hiện.

### Khi đóng panel, focus đang ở đâu?

Trong ví dụ, người dùng nhấn chính nút mở/đóng nên focus thường ở nút **nằm ngoài panel**. Nếu bạn thiết kế thêm nút đóng **bên trong panel**, đừng ẩn panel trong khi focus đang ở nút bên trong mà không chuyển focus. Hãy trả focus về điều khiển mở hoặc điểm hợp lý trước khi ẩn.

### Vì sao không ẩn nội dung bắt buộc bằng cùng mẫu này?

Mẫu trên có phương án không-JavaScript, nhưng khi JavaScript **đã chạy**, người dùng vẫn có thể đóng panel. Nếu thông tin là một điều kiện bắt buộc để quyết định, tốt hơn là **không thu gọn** ngay cả khi tương tác hoạt động. Progressive enhancement làm tăng độ bền, không biến việc giấu thông tin quan trọng thành quyết định thiết kế đúng.

## 10. Ví dụ hoàn chỉnh: trang giới thiệu phòng bền vững khi tương tác lỗi

Ví dụ này mô tả phòng giả định **P201**. Mục tiêu là người dùng luôn đọc được thông tin quyết định: giá thuê, tiền cọc, khoản phí phải xác nhận và điều khoản cơ bản. Các chi tiết giải thích sâu và mẹo kiểm tra có thể mở/đóng.

Dữ liệu tiền trong ví dụ chỉ dùng để học HTML, **không phải báo giá thật**.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Thông tin phòng P201 | Ví dụ HTML</title>
    <style>
      body {
        max-width: 48rem;
        margin: 0 auto;
        padding: 1rem;
        font: 1rem/1.55 system-ui, sans-serif;
      }

      .bang-chi-phi {
        border-collapse: collapse;
        width: 100%;
      }

      .bang-chi-phi th,
      .bang-chi-phi td {
        border: 1px solid #9da8b1;
        padding: 0.65rem;
        text-align: start;
        vertical-align: top;
      }

      .nhom-truong {
        margin-block: 1rem;
      }

      .nhom-truong label {
        display: block;
      }

      input,
      button {
        font: inherit;
        max-width: 100%;
      }

      :focus-visible {
        outline: 3px solid #1b5f8f;
        outline-offset: 3px;
      }

      [hidden] {
        display: none !important;
      }
    </style>
  </head>

  <body>
    <header>
      <h1>Phòng P201</h1>
      <p>
        Dữ liệu minh họa về chi phí và cách đăng ký xem phòng.
      </p>
    </header>

    <main>
      <section aria-labelledby="chi-phi">
        <h2 id="chi-phi">Chi phí cần biết trước khi đặt lịch</h2>

        <table class="bang-chi-phi">
          <caption>Các khoản chi phí minh họa của phòng P201</caption>
          <tbody>
            <tr>
              <th scope="row">Tiền thuê</th>
              <td>5.000.000 đồng/tháng</td>
            </tr>
            <tr>
              <th scope="row">Tiền cọc</th>
              <td>5.000.000 đồng</td>
            </tr>
            <tr>
              <th scope="row">Điện và nước</th>
              <td>Tính riêng; cần xác nhận đơn giá trước khi ký</td>
            </tr>
            <tr>
              <th scope="row">Phí gửi xe</th>
              <td>Chưa xác nhận; cần hỏi trước khi đặt cọc</td>
            </tr>
          </tbody>
        </table>

        <p>
          Điều kiện hoàn cọc, thời hạn thông báo trước và
          các chi phí áp dụng phải được kiểm tra trong hợp đồng.
          <a href="/dieu-khoan-thue">
            Đọc điều khoản thuê đầy đủ
          </a>.
        </p>
      </section>

      <section aria-labelledby="giai-thich-phi">
        <h2 id="giai-thich-phi">Giải thích bổ sung</h2>

        <details>
          <summary>Cách xác nhận phí điện, nước</summary>
          <p>
            Hỏi rõ đơn giá, cách đọc công tơ và chu kỳ thanh toán.
            Đối chiếu thông tin trên hợp đồng hoặc phụ lục.
          </p>
        </details>

        <details>
          <summary>Những câu hỏi nên hỏi khi xem phòng</summary>
          <ul>
            <li>Thiết bị nào đã bao gồm trong tiền thuê?</li>
            <li>Giờ giấc và quy định sử dụng khu chung như thế nào?</li>
            <li>Ai xử lý yêu cầu bảo trì hoặc sửa chữa?</li>
          </ul>
        </details>
      </section>

      <section aria-labelledby="meo">
        <h2 id="meo">Mẹo kiểm tra phòng</h2>

        <button
          id="nut-meo"
          type="button"
          aria-controls="noi-dung-meo"
          aria-expanded="true"
          hidden
        >
          Ẩn mẹo kiểm tra
        </button>

        <div id="noi-dung-meo">
          <p>
            Bạn có thể thử khóa cửa, kiểm tra ổ cắm và chụp
            ảnh hiện trạng phòng khi bàn giao, nếu được phép.
          </p>
        </div>
      </section>

      <section aria-labelledby="dang-ky">
        <h2 id="dang-ky">Đăng ký xem phòng</h2>
        <p>
          Vui lòng xác nhận chi phí và điều kiện trước khi
          quyết định thuê. Yêu cầu xem phòng chưa đồng nghĩa
          với việc ký hợp đồng hoặc thanh toán tiền cọc.
        </p>

        <form action="/yeu-cau-xem-phong" method="post">
          <!-- Máy chủ cần cơ chế CSRF phù hợp nếu dùng phiên cookie. -->

          <div class="nhom-truong">
            <label for="ho-ten">Họ tên (bắt buộc)</label>
            <input id="ho-ten" name="ho_ten"
                   type="text" autocomplete="name" required>
          </div>

          <div class="nhom-truong">
            <label for="email">Email liên hệ (bắt buộc)</label>
            <input id="email" name="email"
                   type="email" autocomplete="email" required>
          </div>

          <button type="submit">Gửi yêu cầu xem phòng</button>
        </form>
      </section>
    </main>

    <footer>
      <p>
        Các giá trị và đường dẫn trên chỉ để minh họa.
      </p>
    </footer>

    <script>
      const toggle = document.getElementById('nut-meo');
      const tips = document.getElementById('noi-dung-meo');

      if (toggle && tips) {
        toggle.addEventListener('click', () => {
          const open = tips.hidden;
          tips.hidden = !open;

          toggle.setAttribute('aria-expanded', String(open));
          toggle.textContent = open
            ? 'Ẩn mẹo kiểm tra'
            : 'Xem mẹo kiểm tra';
        });

        // JS đã sẵn sàng: chỉ thu gọn phần mẹo tùy chọn.
        tips.hidden = true;
        toggle.setAttribute('aria-expanded', 'false');
        toggle.textContent = 'Xem mẹo kiểm tra';
        toggle.hidden = false;
      }
    </script>
  </body>
</html>
```

### Phân tích theo từng trạng thái

**Khi mọi thứ chạy bình thường:**

- Người dùng nhìn thấy **toàn bộ bảng phí quan trọng**.
- Có thể mở `details` để đọc thêm cách kiểm tra công tơ và các câu hỏi phụ.
- JavaScript thu gọn phần mẹo sau khi gắn listener; nút mở/đóng cập nhật `aria-expanded`.
- Form sử dụng `label` và `input` có ngữ nghĩa, có nút gửi thật.

**Khi JavaScript bị tắt hoặc bị chặn:**

- Bảng phí, điều khoản tóm tắt, liên kết điều khoản và form vẫn hiện.
- `details` vẫn có cơ chế tương tác HTML trên trình duyệt hỗ trợ.
- Nút “Xem mẹo kiểm tra” vẫn ẩn, nhưng **mẹo hiện sẵn** trong HTML.
- Form vẫn có `action`/`method`; hoạt động gửi phụ thuộc endpoint thật.

**Khi CSS không tải:**

- Trình duyệt vẫn có `h1`, `h2`, bảng dữ liệu với `th scope="row"`, các `p`, liên kết và form.
- Kiểu bảng có thể không đẹp nhưng dữ liệu không bị khóa sau một hiệu ứng CSS.
- Nhãn và nội dung chi phí không phụ thuộc màu hoặc biểu tượng.

**Khi mạng chậm hoặc endpoint không hoạt động:**

- Thông tin chi phí trong HTML ban đầu vẫn đọc được nếu tài liệu đã tải.
- Người dùng chưa được thông báo “Đã gửi yêu cầu” nếu chưa có phản hồi xác nhận từ máy chủ.
- Website thật cần xử lý POST thành công/thất bại và cách kiểm tra trạng thái yêu cầu.

### Những giới hạn của ví dụ

- Hai đường dẫn `/dieu-khoan-thue` và `/yeu-cau-xem-phong` **chỉ là ví dụ**; khi triển khai, cần tạo trang tài liệu thực và endpoint nhận dữ liệu.
- Ví dụ không triển khai backend, kiểm tra quyền, CSRF, thông báo lỗi từ máy chủ hoặc cơ chế chống gửi trùng.
- Thông tin “phí gửi xe chưa xác nhận” là dữ kiện giả định trong bài, không phải mức phí cụ thể.
- Việc có `details` không bảo đảm nội dung quan trọng có thể bị giấu; vì thế chỉ **giải thích phụ** được thu gọn.
- Không cần JavaScript để hiển thị chi phí, điều kiện và biểu mẫu cơ bản. Đây là quyết định thiết kế chính.

## 11. Kiểm tra trường hợp mở/đóng không hoạt động

Có ít nhất bốn nhóm lỗi cần kiểm tra:

### A. JavaScript không sẵn sàng

Nguyên nhân có thể là:
- File script trả 404.
- CDN hoặc kết nối mạng không cung cấp được thư viện.
- CSP chặn script không phù hợp.
- Script lỗi trước khi gắn event listener.
- Người dùng tắt JavaScript.
- Mã được tải muộn, giao diện chưa khởi tạo.

**Kết quả mong đợi:** nội dung thiết yếu vẫn có sẵn, các liên kết thật vẫn điều hướng được, form HTML có phương án gửi và người dùng không cần đợi script để biết giá/cọc.

### B. CSS hoặc tương tác con trỏ không hoạt động

Nguyên nhân:
- CSS tải chậm hoặc bị chặn.
- Màn hình cảm ứng không có trạng thái rê chuột như desktop.
- Người dùng dùng bàn phím, switch control hoặc đọc màn hình.
- Chế độ tương phản cao làm mất dấu hiệu chỉ bằng màu.

**Kết quả mong đợi:** thông tin không chỉ xuất hiện khi `:hover`; mọi thao tác cần thiết có điều khiển ngữ nghĩa và có dấu hiệu focus. Nội dung có nghĩa ngay cả khi hiệu ứng không chạy.

### C. Trình duyệt không hỗ trợ một tính năng như mong đợi

Một số tính năng như popover khai báo, kiểu hiển thị mới hoặc hành vi mở dialog có khác biệt theo trình duyệt/phiên bản.

**Kết quả mong đợi:** không dùng tính năng đó làm **đường truy cập duy nhất** tới thông tin quyết định. Có văn bản hiển thị hoặc liên kết thật làm phương án chắc chắn hơn. Kiểm tra môi trường được ứng dụng hỗ trợ.

### D. Lỗi focus và trạng thái

Nguyên nhân:
- Panel bị ẩn trong khi focus vẫn ở điều khiển bên trong.
- Nút hiển thị `aria-expanded="true"` nhưng panel đang ẩn.
- Người dùng đóng dialog rồi focus không trở lại vị trí dễ hiểu.
- Một nút không có `type="button"` bên trong form vô tình gửi yêu cầu.
- Trình đọc màn hình không được cung cấp tên hoặc trạng thái có nghĩa.

**Kết quả mong đợi:** trạng thái ARIA khớp giao diện thật, focus có thể dự đoán, người dùng có thể mở/đóng bằng bàn phím và không bị mất đường đi đến nội dung.

## 12. Quy trình kiểm thử chủ động

Không chỉ thử “nhấp chuột thì mở được”. Hãy tạo các điều kiện khiến tương tác có khả năng thất bại.

| Ca kiểm thử | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| JavaScript tắt | Tắt JS rồi tải lại trang | Giá, cọc, phí, điều khoản tóm tắt và liên kết vẫn đọc được. |
| Script tải lỗi | Chặn request script trong DevTools | Nội dung bắt buộc không bị `hidden` khóa; không có nút giả không hoạt động điều khiển thông tin thiết yếu. |
| Script khởi tạo lỗi | Dùng bản thử nghiệm có lỗi JS được kiểm soát | Có đường đọc nội dung cơ bản và thao tác quan trọng. |
| CSS tắt | Vô hiệu stylesheet tùy biến | Thứ tự đọc, nhãn, liên kết và dữ liệu vẫn có nghĩa. |
| Mạng chậm | Giả lập mạng chậm trong Network | Người dùng không phải đợi JS phụ mới đọc được thông tin quan trọng. |
| Bàn phím | Dùng Tab, Shift+Tab, Enter, Space | `summary`/`button`/`a` phù hợp có thể sử dụng, focus nhìn thấy được. |
| Màn hình cảm ứng | Thử điện thoại hoặc thiết bị cảm ứng | Không phải rê chuột mới đọc được nội dung. |
| Trình đọc màn hình | Duyệt tiêu đề, bảng, các điều khiển và trạng thái | Thông tin chính đọc được; trạng thái mở/đóng và tên nút rõ ràng. |
| Phóng to / chữ lớn | Zoom khoảng 200–400% tùy bối cảnh kiểm thử | Nội dung không bị cắt không thể cuộn tới; dialog/panel không che mất điều khiển thiết yếu. |
| Nút trong form | Kích hoạt nút giải thích và nút gửi | Nút giải thích không submit ngoài ý muốn; nút gửi dùng endpoint đúng. |
| Đường dẫn điều khoản | Mở URL bằng chuột/bàn phím và tab mới | Tài liệu có thực, không chỉ là `href="#"`. |
| Hộp thoại mở/đóng | Thử mở, đóng, Escape và Tab nếu có dialog | Focus không mất, người dùng có thể đóng và tiếp tục. |
| Dữ liệu form sai | Bỏ trống trường `required` | Lỗi nằm tại trường có thể tiếp cận; server kiểm tra lại request. |

### Thử nhanh trong DevTools

Đoạn mã sau **chỉ kiểm tra trạng thái DOM**, không thay thế thử bàn phím và công nghệ hỗ trợ:

```js
// Chạy trên trang mẫu có các ID được dùng trong bài.
const button = document.getElementById('nut-meo');
const panel = document.getElementById('noi-dung-meo');

console.log({
  buttonVisibleInMarkup: button ? !button.hidden : null,
  panelHidden: panel ? panel.hidden : null,
  buttonExpanded: button
    ? button.getAttribute('aria-expanded')
    : null
});
```

Trạng thái phù hợp khi JavaScript đã kích hoạt và panel đang đóng:

```text
buttonVisibleInMarkup: true
panelHidden: true
buttonExpanded: "false"
```

Khi mở panel, `panelHidden` sẽ là `false` và `buttonExpanded` thành `"true"`. Nếu `aria-expanded` không khớp trạng thái, người dùng công nghệ hỗ trợ có thể nhận thông tin sai.

Đoạn kiểm tra không chứng minh rằng nút dùng được với bàn phím, nội dung đọc được hoặc listener không lỗi ở các trình duyệt khác. Vẫn cần thử các luồng sử dụng thật.

### Kiểm tra nội dung quan trọng ngay trong HTML ban đầu

Một phương pháp thực dụng: mở **View Page Source** hoặc tắt script rồi tải lại. Xem những thông tin giúp người dùng quyết định (giá, cọc, phí, chính sách) có ở những vùng HTML hiển thị hay không. Nếu chỉ có một khung rỗng chờ JavaScript tạo mọi thứ, cần thiết kế phương án ban đầu hoặc kết xuất từ máy chủ tốt hơn.

Lưu ý: nguồn HTML có thể chứa một đoạn văn bị `hidden`; việc “tìm thấy chữ trong View Source” **không đủ** để chứng minh người dùng đọc được. Hãy thử **trên trang đã kết xuất**.

## 13. Các lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Đặt phí và tiền cọc trong `div hidden` chỉ mở bằng JS | Script lỗi là mất thông tin quyết định. | Hiển thị trực tiếp khoản phí và điều kiện chính trong HTML. |
| Cho rằng dữ liệu nằm trong DOM là đủ | Nội dung ẩn có thể không được trình bày/truy cập. | Kiểm tra trạng thái hiển thị và luồng người dùng thật. |
| Dùng `details` để giấu mọi điều khoản quan trọng | Người dùng có thể không mở hoặc không nhận ra mức quan trọng. | Cho tóm tắt trọng yếu luôn hiện, details chỉ giải thích bổ sung. |
| Cho rằng `open` trên `details` giải quyết hoàn toàn | Người dùng có thể đóng hoặc bỏ qua. | Đừng phụ thuộc vào details để thông báo điều kiện thiết yếu. |
| Đặt toàn bộ quy định trong `dialog` không có đường dự phòng | JS lỗi, dialog không mở được. | Có văn bản tóm tắt và liên kết URL thật. |
| Chỉ dùng `popover` cho dữ liệu bắt buộc | Hỗ trợ/hành vi có thể khác nhau. | Đặt dữ liệu chính ngoài popover, popover chỉ bổ sung. |
| Nội dung chỉ hiện trên `:hover` | Không ổn định với bàn phím và cảm ứng. | Dùng HTML hiển thị hoặc điều khiển khai báo đúng ngữ nghĩa. |
| Dùng `span onclick` thay nút | Thiếu tương tác bàn phím gốc. | Dùng `button type="button"`. |
| Dùng `a href="#"` làm đường đến điều khoản | Không có đích đọc nội dung thật. | Dùng `href` trỏ tới trang tài liệu có thực. |
| Gắn `aria-expanded` nhưng không đổi trạng thái panel | Người dùng nhận trạng thái sai. | Đồng bộ ARIA với `hidden`/trạng thái hiển thị. |
| Cho rằng `aria-expanded` tự mở/đóng | ARIA mô tả, không thực thi hành vi. | Dùng `details` hoặc gắn logic đúng. |
| Dùng `aria-hidden="true"` như cách khóa việc xem thông tin | Có thể gây bất nhất giữa giao diện và công nghệ hỗ trợ. | Chọn cơ chế ẩn đúng mục đích, không giấu dữ liệu thiết yếu. |
| Ẩn panel khi focus đang nằm bên trong | Người dùng mất vị trí tương tác. | Quản lý focus về nút điều khiển trước/sau khi đóng. |
| Ẩn trường bắt buộc trong form mà không có quy trình mở lỗi | Trình duyệt có thể không focus được trường sai. | Kiểm tra theo bước, hiển thị trường lỗi rồi hướng dẫn sửa. |
| Nút giải thích nằm trong form nhưng thiếu `type="button"` | Có thể submit nhầm. | Khai báo rõ `type="button"`. |
| Tuyên bố gửi thành công khi nút animation hoàn tất | UI không chứng minh backend đã xử lý. | Dựa vào phản hồi thực của máy chủ. |
| Chỉ kiểm thử bằng chuột trên desktop | Bỏ sót cảm ứng, bàn phím và công nghệ hỗ trợ. | Kiểm thử nhiều phương thức và trường hợp hỏng. |

## 14. Bài thực hành: sửa trang phòng che mất điều khoản quan trọng

### Đề bài

Một ứng dụng cho thuê trình bày phòng giả định **P305**. Người dùng cần biết:

- **Giá thuê:** 6.000.000 đồng/tháng.
- **Tiền cọc:** 6.000.000 đồng.
- **Điện và nước:** tính riêng, phải xác nhận đơn giá trước khi ký.
- **Điều khoản hoàn cọc:** cần đọc bản đầy đủ tại URL minh họa `/hop-dong/hoan-coc`.
- **Mẹo chụp ảnh hiện trạng:** chỉ là nội dung bổ sung, có thể thu gọn.
- **Form liên hệ:** họ tên và email là các trường bắt buộc, gửi bằng POST tới `/yeu-cau-xem-phong`.

Mã ban đầu:

```html
<h1>Phòng P305</h1>
<p>Giá thuê: 6.000.000 đồng/tháng</p>

<span onclick="xemChiPhi()">Xem chi phí đầy đủ</span>
<div id="phi-an" style="display: none">
  <p>Tiền cọc: 6.000.000 đồng.</p>
  <p>Điện, nước tính riêng.</p>
</div>

<a href="#" onclick="xemDieuKhoan()">Điều khoản hoàn cọc</a>

<div class="meo" onmouseover="hienMeo()">
  Mẹo kiểm tra phòng
</div>
<div id="meo-an" hidden>
  <p>Chụp ảnh hiện trạng khi nhận phòng nếu được phép.</p>
</div>

<form action="/yeu-cau-xem-phong" method="post">
  <input name="ho_ten" placeholder="Họ tên" required>
  <input name="email" placeholder="Email" required>
  <button>Gửi</button>
</form>
```

**Yêu cầu:**

1. Nêu ít nhất **sáu vấn đề** về việc giấu thông tin, ngữ nghĩa điều khiển hoặc phương án khi JavaScript không chạy.
2. Đưa **giá thuê, tiền cọc và điện/nước** ra HTML luôn hiển thị.
3. Thay liên kết điều khoản giả bằng `a href` thật tới `/hop-dong/hoan-coc`.
4. Dùng `details` và `summary` hoặc một giải pháp progressive enhancement phù hợp cho **mẹo bổ sung**, không giấu phí quan trọng trong đó.
5. Tạo `label`/`id` đúng, dùng `type="email"` cho email và `button type="submit"` để gửi form.
6. Giải thích cách đáp án hoạt động khi **JavaScript tắt**, khi **CSS lỗi** và khi dùng **bàn phím**.
7. Mô tả cách kiểm tra endpoint phía máy chủ, đặc biệt việc không được coi một nút nhấn thành công là bằng chứng yêu cầu đã được ghi nhận.

### Đáp án gợi ý: HTML không cần JavaScript

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng P305 — Chi phí và đăng ký xem phòng</title>
  </head>
  <body>
    <main>
      <h1>Phòng P305</h1>

      <section aria-labelledby="thong-tin-chi-phi">
        <h2 id="thong-tin-chi-phi">Chi phí cần biết</h2>
        <dl>
          <dt>Giá thuê</dt>
          <dd>6.000.000 đồng/tháng</dd>
          <dt>Tiền cọc</dt>
          <dd>6.000.000 đồng</dd>
          <dt>Điện và nước</dt>
          <dd>
            Tính riêng; cần xác nhận đơn giá trước khi ký.
          </dd>
        </dl>
        <p>
          Điều kiện hoàn cọc phải được kiểm tra trước khi
          quyết định thuê.
          <a href="/hop-dong/hoan-coc">
            Đọc điều khoản hoàn cọc đầy đủ
          </a>.
        </p>
      </section>

      <section aria-labelledby="meo-bo-sung">
        <h2 id="meo-bo-sung">Thông tin bổ sung</h2>
        <details>
          <summary>Mẹo ghi nhận hiện trạng phòng</summary>
          <p>
            Chụp ảnh hiện trạng khi nhận phòng nếu được phép
            và xác nhận tình trạng thiết bị cùng người bàn giao.
          </p>
        </details>
      </section>

      <section aria-labelledby="dang-ky-xem">
        <h2 id="dang-ky-xem">Đăng ký xem phòng</h2>
        <p>
          Gửi yêu cầu xem phòng không đồng nghĩa
          với ký hợp đồng hoặc thanh toán tiền cọc.
        </p>

        <form action="/yeu-cau-xem-phong" method="post">
          <label for="ten-nguoi-xem">Họ và tên (bắt buộc)</label>
          <input
            id="ten-nguoi-xem"
            name="ho_ten"
            type="text"
            autocomplete="name"
            required
          >

          <label for="email-nguoi-xem">Email (bắt buộc)</label>
          <input
            id="email-nguoi-xem"
            name="email"
            type="email"
            autocomplete="email"
            required
          >

          <button type="submit">Gửi yêu cầu xem phòng</button>
        </form>
      </section>
    </main>
  </body>
</html>
```

### Vì sao đáp án tốt hơn?

1. **Mọi thông tin ảnh hưởng quyết định** (giá, cọc, phí điện/nước) nằm trong HTML hiển thị, không phụ thuộc JavaScript.
2. Liên kết `/hop-dong/hoan-coc` có `href` thật; người dùng có thể mở bằng bàn phím hoặc trong tab mới nếu trang tồn tại.
3. Mẹo chụp ảnh là nội dung bổ sung nên có thể thu gọn bằng `details`/`summary`. Trình duyệt hỗ trợ có thể vận hành nó mà không cần script.
4. Không dùng `span onclick` hoặc `href="#"` như điều khiển giả.
5. `label`/`id` giúp đặt tên trường; `type="email"` cho ngữ nghĩa phù hợp; `button type="submit"` diễn đạt việc gửi.
6. CSS không tải cũng không làm mất nội dung vì dữ liệu không bị giấu bằng CSS mặc định.
7. JavaScript tắt vẫn có đường đọc trang và gửi form; **endpoint phải được máy chủ triển khai thật**.
8. Nút Gửi chỉ phát sinh yêu cầu; website phải dựa trên phản hồi backend mới hiển thị trạng thái xác nhận.

### Lỗi của mẫu ban đầu

- Chỉ hiện tiền thuê, giấu **tiền cọc** trong vùng `display: none`.
- Giấu **điện/nước tính riêng** trong vùng chỉ có thể mở bằng hàm JS.
- Điều khiển `span onclick` không phải nút ngữ nghĩa và khó thao tác bàn phím.
- `href="#"` không phải đường dẫn tới hợp đồng thật.
- Mẹo chỉ mở khi `mouseover` nên thiết bị cảm ứng/bàn phím dễ bị bỏ sót.
- `div id="meo-an" hidden` không có cơ chế mở HTML khi JS không chạy.
- Hai `input` không có `label` và `id` liên kết.
- Email là input văn bản chung, không dùng `type="email"`.
- `button` không có `type="submit"` tường minh.
- Không có phương án rõ về lỗi backend, kiểm tra dữ liệu và thông báo kết quả.

### Tự kiểm chứng

1. Mở HTML trên trình duyệt: xem giá, cọc, điện/nước **mà không cần nhấn nút nào**.
2. Tắt JavaScript và tải lại: dữ liệu quan trọng vẫn hiển thị; mở được `details` trên trình duyệt hỗ trợ.
3. Vô hiệu CSS rồi tải lại: thông tin vẫn nằm đúng thứ tự đọc.
4. Chỉ dùng Tab, Shift+Tab, Enter/Space để đi đến link, `summary` và nút Gửi; kiểm tra dấu focus.
5. Kiểm tra `href="/hop-dong/hoan-coc"` trỏ tới nội dung có thật trên website đã triển khai, không phải trang 404.
6. Thử trang trên điện thoại: không có thông tin chỉ xuất hiện nếu rê chuột.
7. Thử bỏ trống họ tên hoặc nhập email sai; trình duyệt có phản hồi sớm, máy chủ vẫn phải từ chối request không hợp lệ.
8. Trong môi trường thử nghiệm có endpoint thật, gửi form và kiểm tra phản hồi; **chỉ hiện trạng thái thành công sau xác nhận của máy chủ**.
9. Giả lập mạng chậm và lỗi request; thông tin chi phí vẫn có thể đọc, đồng thời người dùng nhận hướng dẫn nếu chưa gửi được yêu cầu.
10. Nếu dùng trình đọc màn hình, duyệt các tiêu đề, tên trường, nội dung `details` và liên kết điều khoản để xác nhận thứ tự và ý nghĩa.

## Ghi nhớ

- **Thông tin cần để hiểu, quyết định hoặc hoàn tất tác vụ phải có đường tiếp cận tin cậy**, không phụ thuộc một nút mở nội dung dễ hỏng.
- HTML có trong DOM chưa chắc đã đọc được nếu bị `hidden`, CSS ẩn hoặc trạng thái tương tác khóa lại. **Tìm thấy chữ trong DevTools không đủ**.
- `details`/`summary` thích hợp cho phần giải thích bổ sung. `popover` và `dialog` có vai trò riêng, nhưng không nên là nơi duy nhất chứa giá, cọc, điều kiện quan trọng hoặc hướng dẫn bắt buộc.
- Dùng `a href` thật để điều hướng và `button` cho thao tác; đừng dựa duy nhất vào `:hover` hoặc `onclick` trên `span`.
- Với tương tác JavaScript, **nội dung bổ sung nên hiện trong HTML ban đầu**, chỉ được thu gọn sau khi mã và listener đã sẵn sàng. Khi đóng panel, trạng thái `aria-expanded` và vị trí focus phải phù hợp.
- Kiểm tra bằng cách **tắt JS, chặn script, tắt CSS, dùng bàn phím/cảm ứng, xem trên màn hình nhỏ và kiểm tra lỗi mạng**. Nếu thông tin quan trọng mất đi, thiết kế cần sửa ngay từ cấu trúc HTML.
- Biểu mẫu có thể gửi bằng HTML gốc vẫn cần backend kiểm tra mọi giá trị, quyền và trạng thái thực tế; không tuyên bố thành công trước khi máy chủ xác nhận.
