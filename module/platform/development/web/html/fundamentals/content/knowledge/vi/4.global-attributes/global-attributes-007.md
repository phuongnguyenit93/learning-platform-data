# Cách trình duyệt hiện nội dung `hidden="until-found"` khi tìm chữ hoặc đi theo liên kết

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa trạng thái `hidden` thông thường và `hidden="until-found"`.
- Mô tả cách trình duyệt tìm văn bản trong vùng đang ẩn, xử lý liên kết có fragment (`#id`), phát sự kiện `beforematch` và bỏ thuộc tính `hidden` để hiện nội dung.
- Viết một trang HTML có mục lục liên kết tới nội dung `hidden="until-found"` mà không cần JavaScript để thực hiện cơ chế hiện nội dung khi trình duyệt hỗ trợ.
- Nhận biết ảnh hưởng của CSS `display`, hộp bố cục, khả năng tiếp cận và mức độ hỗ trợ giữa các trình duyệt.
- Chọn giải pháp dự phòng phù hợp để thông tin quan trọng vẫn sử dụng được khi tính năng chưa được hỗ trợ hoặc khi tải tài nguyên gặp lỗi.

## 1. Vì sao có `hidden="until-found"`?

Trong một trang web, đôi khi ta muốn giấu bớt phần giải thích dài nhưng vẫn cho phép người đọc **tìm thấy nó bằng chức năng tìm kiếm trong trang** hoặc mở trực tiếp bằng một liên kết đến vị trí cụ thể.

Ví dụ, trang hướng dẫn thuê phòng có phần giải thích về phí phát sinh. Nội dung này chưa cần xuất hiện ngay khi tải trang, nhưng người đọc có thể tìm từ “phí vệ sinh” bằng **Tìm trong trang** (thường dùng `Ctrl+F` hoặc `Cmd+F`) hoặc mở đường dẫn `/huong-dan#phi-phat-sinh` do người khác chia sẻ.

Thuộc tính HTML toàn cục `hidden` có hai trạng thái đáng chú ý:

```html
<!-- Trạng thái ẩn thông thường -->
<section hidden>
  <h2>Thông tin tạm thời chưa cần hiển thị</h2>
</section>

<!-- Trạng thái ẩn cho đến khi được tìm thấy -->
<section hidden="until-found">
  <h2>Giải thích phí phát sinh</h2>
</section>
```

Hai cách viết **không tương đương**. `hidden="until-found"` yêu cầu trình duyệt cho phép nội dung đủ điều kiện được tìm thấy khi tìm chữ trong trang hoặc khi điều hướng đến một phần tử bên trong bằng fragment. Nếu có hỗ trợ, trình duyệt sẽ tự hiện phần nội dung liên quan.

### Các cách khai báo và ý nghĩa

| Cách viết | Trạng thái theo HTML | Có được trình duyệt tự hiện khi tìm chữ/đi theo fragment? |
| --- | --- | --- |
| Không có thuộc tính `hidden` | Hiển thị bình thường theo các quy tắc khác của trang | Không cần cơ chế hiện từ trạng thái ẩn |
| `hidden`, `hidden=""` hoặc `hidden="hidden"` | Ẩn thông thường (*hidden state*) | Không có cơ chế tự mở của `until-found` |
| `hidden="until-found"` | Ẩn cho đến khi tìm thấy (*hidden until found state*) | Có, khi trình duyệt và cách bố cục hỗ trợ |
| `hidden="false"` hoặc giá trị không được định nghĩa | Vẫn là trạng thái ẩn thông thường | Không; chữ `false` không có nghĩa là tắt thuộc tính |

`hidden` là một thuộc tính có các giá trị định sẵn, **không phải thuộc tính Boolean** theo cách mà `hidden="false"` làm phần tử hiện ra. Muốn hiện một phần tử đang có `hidden`, hãy **xóa thuộc tính** hoặc thay đổi trạng thái bằng API phù hợp.

## 2. Trình duyệt hiện nội dung như thế nào?

Với một vùng `hidden="until-found"` hợp lệ và trình duyệt có hỗ trợ, chuỗi xử lý thường như sau:

1. Trình duyệt phân tích HTML và tạo DOM chứa vùng ẩn. Văn bản bên trong vẫn nằm trong tài liệu để trình duyệt có thể đối chiếu khi tìm trong trang.
2. Người đọc tìm cụm chữ xuất hiện trong vùng ẩn, **hoặc** điều hướng đến URL có fragment trỏ đến phần tử nằm trong vùng ẩn.
3. Trình duyệt xác định phần tử `hidden="until-found"` đang che nội dung đích.
4. Trước khi hiện nội dung, trình duyệt phát sự kiện **`beforematch`** trên phần tử cần được mở.
5. Trình duyệt bỏ thuộc tính `hidden` trên phần tử đó để nội dung hiện ra, rồi đưa vùng đích vào khung nhìn theo cơ chế điều hướng phù hợp.

```text
Tài liệu có vùng hidden="until-found"
                  │
       Người dùng Ctrl+F hoặc mở #id
                  │
         Trình duyệt tìm được đích
                  │
       Phát beforematch trên vùng ẩn
                  │
              Bỏ hidden
                  │
       Hiện nội dung và cuộn tới đích
```

**Điểm cốt lõi:** sự kiện `beforematch` là tín hiệu báo trước việc vùng ẩn sắp được hiện; JavaScript **không bắt buộc** để trình duyệt thực hiện quá trình này. Nếu mã JavaScript có lắng nghe sự kiện, mã đó có thể cập nhật giao diện liên quan trước khi nội dung được hiện.

Sau khi thuộc tính `hidden` bị bỏ, phần tử trở về trạng thái không ẩn theo HTML và thường tiếp tục hiện cho đến khi trang được tải lại hoặc ứng dụng chủ động thay đổi trạng thái. Không mặc định rằng vùng đó tự ẩn lại khi người dùng xóa từ khóa tìm kiếm.

### Hai hành động có thể kích hoạt

**Tìm chữ trong trang:** Người đọc nhập một cụm có trong nội dung `hidden="until-found"` vào thanh tìm kiếm của trình duyệt. Nếu trình duyệt hỗ trợ, nội dung phù hợp có thể được tìm thấy, mở và cuộn vào vùng nhìn thấy. Khả năng này khác với việc viết một hộp tìm kiếm riêng bằng JavaScript trong ứng dụng.

**Liên kết đến fragment:** Một liên kết như `<a href="#phi-phat-sinh">Xem phí phát sinh</a>` có thể trỏ tới phần tử `id="phi-phat-sinh"` nằm trong vùng ẩn. Khi người dùng nhấn liên kết, trình duyệt hỗ trợ sẽ hiện vùng ẩn rồi cuộn tới mục được trỏ. Cơ chế cũng có thể diễn ra khi người dùng mở trực tiếp URL đầy đủ chứa fragment từ một trang khác.

Phần sau dấu `#` là fragment của URL, được xử lý ở phía trình duyệt; nó không được gửi như một phần của đường dẫn yêu cầu HTTP đến máy chủ. Vì vậy, trang đích phải thực sự chứa phần tử có `id` phù hợp sau khi HTML được nạp.

## 3. Ví dụ HTML hoàn chỉnh

Ví dụ dưới đây có mục lục và phần phụ lục về chi phí. Khi tải trang, phụ lục ở trạng thái `until-found`. Người dùng có thể tìm cụm “phí vệ sinh” hoặc nhấp **Giải thích phí phát sinh** để trình duyệt hỗ trợ hiện phụ lục.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Hướng dẫn tìm phòng | Ví dụ HTML</title>
  </head>
  <body>
    <header>
      <h1>Hướng dẫn tìm phòng</h1>
      <nav aria-label="Mục lục">
        <a href="#thong-tin-chung">Thông tin chung</a>
        <a href="#phi-phat-sinh">Giải thích phí phát sinh</a>
      </nav>
    </header>

    <main>
      <section aria-labelledby="thong-tin-chung">
        <h2 id="thong-tin-chung">Thông tin chung</h2>
        <p>Hãy xác nhận giá thuê, điều kiện đặt cọc và thời hạn hợp đồng.</p>
      </section>

      <section id="phan-giai-thich-phi" hidden="until-found"
               aria-labelledby="phi-phat-sinh">
        <h2 id="phi-phat-sinh">Giải thích phí phát sinh</h2>
        <p>Hỏi rõ phí vệ sinh, phí giữ xe và các khoản dịch vụ nếu có.</p>
        <p>Yêu cầu ghi các khoản đã thỏa thuận vào hợp đồng.</p>
      </section>
    </main>
  </body>
</html>
```

Hãy quan sát sự khác biệt giữa các ID:

- `phan-giai-thich-phi` là ID của **vùng bị ẩn** (`section`).
- `phi-phat-sinh` là ID của **tiêu đề nằm trong vùng ẩn** (`h2`). Đây là đích của liên kết `href="#phi-phat-sinh"`.
- `aria-labelledby="phi-phat-sinh"` cũng tham chiếu tiêu đề để đặt tên cho vùng `section` khi vùng đó hiện ra.
- Mỗi ID là duy nhất trong tài liệu. Nếu viết sai `href="#phi-phat-sinh"` hoặc đổi ID của tiêu đề mà quên sửa liên kết, điều hướng sẽ không tìm đúng phần tử.

Bạn có thể lưu mã thành `vi-du.html` với UTF-8 và mở bằng trình duyệt. Tính năng `until-found` phụ thuộc trình duyệt; ví dụ được thiết kế để quan sát sự khác biệt đó, không bảo đảm mọi trình duyệt đều thực hiện giống nhau.

### Sự kiện `beforematch` (tùy chọn)

Nếu cần cập nhật một thành phần giao diện trước khi vùng ẩn được hiện, có thể đặt đoạn mã sau **sau phần `section`** trong `body` hoặc dùng script có lịch thực thi thích hợp:

```html
<script>
  const phanPhi = document.getElementById('phan-giai-thich-phi');

  phanPhi?.addEventListener('beforematch', () => {
    console.log('Trình duyệt chuẩn bị hiện phần giải thích phí.');
    console.log('Còn thuộc tính hidden:', phanPhi.hasAttribute('hidden'));
  });
</script>
```

Tại thời điểm `beforematch`, thuộc tính `hidden` vẫn còn để mã có thể chuẩn bị cho việc hiện nội dung. Sau sự kiện, trình duyệt tiếp tục bỏ thuộc tính và cuộn đến kết quả. Sự kiện này dành cho hành vi bổ sung, ví dụ đồng bộ trạng thái một giao diện phụ thuộc vào vùng ẩn. Không viết logic buộc người dùng phải có JavaScript mới được đi theo liên kết.

Một số trình duyệt không triển khai `beforematch` hoặc toàn bộ cơ chế `until-found`. Vì vậy, **không dùng sự kiện này làm cách duy nhất để cung cấp nội dung hay thao tác quan trọng**. Không tự suy rằng một sự kiện không xuất hiện đồng nghĩa mã JavaScript đã lỗi: trước hết hãy kiểm tra mức độ hỗ trợ của trình duyệt và thao tác kích hoạt.

## 4. Vì sao vùng `until-found` có thể vẫn chiếm chỗ?

Trạng thái ẩn thông thường và `until-found` sử dụng các cơ chế hiển thị khác nhau. Trong trình duyệt hỗ trợ, `hidden="until-found"` thường dựa trên CSS `content-visibility: hidden` để bỏ qua việc hiển thị **nội dung bên trong**, trong khi bản thân phần tử vẫn có **hộp bố cục**. Viền, nền, khoảng đệm (*padding*) hoặc khoảng cách ngoài (*margin*) trên phần tử có thể còn nhìn thấy.

```html
<section hidden="until-found" class="khung-phu-luc">
  <h2 id="phu-luc">Phụ lục</h2>
  <p>Nội dung giải thích sẽ hiện khi được tìm thấy.</p>
</section>
```

```css
.khung-phu-luc {
  border: 2px solid #888;
  padding: 1.5rem;
  margin-block: 1rem;
  background: #f8f8f8;
}
```

Với kiểu CSS này, người đọc **có thể nhìn thấy khung hoặc khoảng trống** trước khi nội dung được mở. Đừng hiểu `until-found` là lời hứa rằng toàn bộ vùng sẽ biến mất khỏi bố cục như `display: none`.

### Cẩn thận với `display`

Để trình duyệt có thể thực hiện cơ chế tìm và mở, phần tử `hidden="until-found"` cần một hộp bố cục hỗ trợ việc ẩn nội dung. Nếu bạn đặt `display: none`, `display: contents` hoặc `display: inline` trên chính phần tử `until-found`, nó có thể không được trình duyệt mở khi tìm chữ hoặc điều hướng fragment. Một tổ tiên bị `display: none` cũng có thể ngăn nội dung tiếp cận được.

```css
/* Không nên dùng quy tắc tổng quát này nếu trang có hidden="until-found": */
[hidden] {
  display: none !important;
}
```

Quy tắc trên ép mọi phần tử có `hidden`, kể cả `until-found`, thành `display: none`. Khi đó trình duyệt không thể mở vùng bằng cơ chế mong muốn. Nếu dự án có CSS chuẩn hóa như vậy, cần rà soát và tách rõ trạng thái ẩn thông thường khỏi `until-found`.

```css
/* Chỉ áp dụng cho các giá trị hidden ở trạng thái ẩn thông thường: */
[hidden]:not([hidden="until-found"]) {
  display: none;
}
```

Trong ví dụ, nên dùng `section`, `div` hoặc phần tử khối phù hợp cho vùng `until-found`; tránh đặt trực tiếp thuộc tính này lên `span` mặc định là phần tử nội tuyến. Hạn chế ghi đè `content-visibility` trên vùng `until-found`, vì có thể làm sai kỳ vọng hiển thị của trình duyệt.

## 5. Tác động đến DOM, khả năng tiếp cận và hành vi giao diện

**DOM vẫn chứa nội dung.** Vùng `hidden="until-found"` không bị xóa khỏi tài liệu. JavaScript vẫn có thể tìm phần tử bằng `document.getElementById()`, kiểm tra `hasAttribute('hidden')` và đọc `textContent` trong lúc vùng chưa hiện. Cần phân biệt “có trong DOM” với “được hiển thị và tương tác trên màn hình”.

**Nội dung chưa hiện không phải là một vùng giao diện tương tác bình thường.** Người dùng không nên phải tab vào nút, liên kết hoặc biểu mẫu nằm trong vùng ẩn để hoàn thành tác vụ chính. Khi vùng được mở, các thành phần bên trong mới có thể trở nên hữu ích trong luồng tương tác.

**Không thêm `aria-hidden="true"` chỉ vì đang dùng `hidden="until-found"`.** Thuộc tính `aria-hidden` có cơ chế riêng; nếu giữ `aria-hidden="true"` sau khi trình duyệt bỏ `hidden`, nội dung đã nhìn thấy vẫn có nguy cơ bị ẩn đối với công nghệ hỗ trợ. Tránh tạo hai trạng thái phải đồng bộ bằng tay khi HTML đã có sẵn `hidden`.

**Chú ý trạng thái của điều khiển mở/đóng.** Nếu có nút riêng ghi “Mở thêm” và `aria-expanded="false"`, trong khi trình duyệt có thể tự hiện vùng qua tìm kiếm hoặc fragment, giao diện có thể trở nên mâu thuẫn: nội dung đã mở nhưng nút vẫn báo đóng. Hãy chọn một mô hình điều khiển rõ ràng hoặc đồng bộ trạng thái khi `beforematch` được hỗ trợ. Với trường hợp chỉ muốn một người dùng chủ động bấm để mở nội dung, `details`/`summary` thường đơn giản hơn.

**Đừng dùng vùng ẩn cho thông tin sống còn.** Các điều khoản, giá, cảnh báo và thông tin quan trọng để quyết định thuê phòng nên dễ tiếp cận bằng đường đọc chính. `until-found` phù hợp hơn với chú thích, phần bổ sung dài hoặc thông tin phụ mà người đọc vẫn cần tìm lại được. Điều này đặc biệt quan trọng vì các trình duyệt có mức độ hỗ trợ khác nhau.

## 6. So sánh với `hidden` thông thường và `<details>`

Ba cách dưới đây phục vụ các mục đích khác nhau:

| Cách làm | Nội dung khi mới tải | Cách nội dung được hiện | Tình huống phù hợp |
| --- | --- | --- | --- |
| `hidden` hoặc `hidden="hidden"` | Ẩn thông thường | Ứng dụng chủ động xóa/đổi `hidden`, ví dụ bằng JavaScript | Nội dung chưa sẵn sàng hoặc chỉ xuất hiện sau một điều kiện của ứng dụng |
| `hidden="until-found"` | Ẩn nhưng có thể được tìm thấy trong trình duyệt hỗ trợ | Tìm chữ trong trang, điều hướng tới fragment; trình duyệt tự mở | Phụ lục, giải thích bổ sung cần có địa chỉ liên kết |
| `<details><summary>...</summary>...</details>` | Đóng nhưng có nhãn tóm tắt để người dùng nhận biết và mở | Nhấp hoặc kích hoạt `summary` bằng bàn phím; có thể mở bằng thuộc tính `open` | Nội dung thu gọn mà người dùng cần chủ động xem |

Ví dụ `details` không cần JavaScript để người dùng mở và đóng:

```html
<details>
  <summary>Giải thích phí phát sinh</summary>
  <p>Hỏi rõ phí vệ sinh và các khoản phí dịch vụ khác trước khi ký hợp đồng.</p>
</details>
```

Khác với `until-found`, `details` luôn cung cấp điều khiển `summary` nhìn thấy được khi tài liệu được hiển thị bình thường. Đây thường là lựa chọn an toàn hơn nếu người dùng cần **chủ động mở** phần nội dung ở nhiều trình duyệt. Không giả định việc tìm chữ hay đi đến fragment bên trong `details` luôn tự mở tương tự ở mọi trình duyệt; hành vi điều hướng cần được thử nghiệm riêng.

### Hỗ trợ trình duyệt và phương án dự phòng

`hidden="until-found"` là một khả năng HTML hiện đại, mức hỗ trợ không đồng đều theo trình duyệt và phiên bản. Trình duyệt không hiểu giá trị `until-found` có thể xử lý nó giống trạng thái `hidden` thông thường, khiến phần này **không tự hiện** khi tìm chữ hoặc mở `#id`.

Vì vậy:

1. Đặt thông tin thiết yếu trực tiếp trong HTML đang hiển thị, hoặc cung cấp cách tiếp cận rõ ràng như `<details>`.
2. Nếu dùng `until-found`, đảm bảo nội dung có sẵn trong HTML được phân tích ban đầu khi cần mở bằng URL fragment. Nội dung chỉ xuất hiện sau khi gọi API có thể khiến lượt điều hướng đầu tiên bỏ lỡ đích.
3. Thử trên những trình duyệt và phiên bản mà sản phẩm hỗ trợ; không lấy kết quả trên một trình duyệt làm bảo đảm cho mọi người dùng.
4. Không bắt trang phải chờ tải CSS/JavaScript mới có mục lục hoặc văn bản thiết yếu. Liên kết `<a href="#id">` hoạt động theo khả năng của trình duyệt khi vùng đích đã hiện hoặc khi `until-found` được hỗ trợ.

## 7. Các lỗi phổ biến và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và cách sửa |
| --- | --- | --- |
| Tìm chữ trong vùng ẩn nhưng không thấy kết quả | Trình duyệt không hỗ trợ `until-found`, hoặc phần tử bị CSS chặn | Kiểm tra trình duyệt, `display` và quy tắc `[hidden]` |
| Nhấp `#phi-phat-sinh` nhưng trang không tới đúng chỗ | Fragment không trùng ID, ID bị lặp hoặc phần tử đích chưa có trong DOM | Kiểm tra `href`, `id` và thời điểm tạo phần tử |
| Có khoảng trống hoặc viền dù nội dung đang ẩn | Vùng `until-found` vẫn có hộp bố cục | Kiểm tra `padding`, `margin`, `border`, `background` |
| Vùng được mở nhưng script không ghi log `beforematch` | Trình duyệt không hỗ trợ sự kiện, hoặc vùng đã hiện sẵn | Kiểm tra môi trường và trạng thái `hidden` trước khi thử |
| Vùng hiện ra nhưng phần đầu bị thanh điều hướng che | Có thanh điều hướng cố định/sticky | Cân nhắc `scroll-margin-top` trên đích và kiểm tra trên thiết bị thật |
| Dùng `hidden="false"` mà nội dung vẫn ẩn | `false` không phải giá trị tắt của thuộc tính | Xóa `hidden` khi muốn hiện bình thường |
| Nội dung hiện trên màn hình nhưng đọc màn hình bỏ qua | Có thể còn `aria-hidden="true"` hoặc cấu trúc không phù hợp | Tránh thêm `aria-hidden` không cần thiết và thử với công nghệ hỗ trợ |

Để hỗ trợ đích điều hướng khi có thanh tiêu đề cố định, bạn có thể dùng:

```css
#phi-phat-sinh {
  scroll-margin-top: 5rem;
}
```

CSS trên chỉ điều chỉnh vị trí khi cuộn; nó **không thay thế** cơ chế hiện nội dung `until-found`.

## 8. Bài thực hành: sửa trang có phụ lục ẩn

Xét đoạn HTML dưới đây. Người phát triển muốn người đọc bấm **Xem phí dịch vụ** hoặc tìm cụm “phí quản lý” để mở phụ lục:

```html
<style>
  [hidden] { display: none !important; }
</style>

<a href="#phi-dich-vu">Xem phí dịch vụ</a>

<section hidden="until-found" id="phu-luc-phi">
  <h2 id="phi-dich-vu-khac">Phí dịch vụ</h2>
  <p>Hỏi rõ phí quản lý và các khoản bổ sung trước khi thuê.</p>
</section>
```

**Yêu cầu:**

1. Chỉ ra ít nhất hai nguyên nhân khiến hành vi tìm và mở nội dung có thể không hoạt động như mong muốn.
2. Sửa HTML/CSS để liên kết có fragment đúng và CSS không vô hiệu hóa `until-found`.
3. Giải thích điều gì có thể xảy ra nếu mở trang đã sửa trong trình duyệt chưa hỗ trợ `until-found`.
4. Đề xuất cách trình bày khác khi phần thông tin này phải được tiếp cận rõ ràng trên nhiều trình duyệt.

### Đáp án tham khảo

```html
<style>
  [hidden]:not([hidden="until-found"]) {
    display: none;
  }
</style>

<a href="#phi-dich-vu">Xem phí dịch vụ</a>

<section hidden="until-found" id="phu-luc-phi">
  <h2 id="phi-dich-vu">Phí dịch vụ</h2>
  <p>Hỏi rõ phí quản lý và các khoản bổ sung trước khi thuê.</p>
</section>
```

Ban đầu, CSS ép **mọi** phần tử mang `hidden` thành `display: none`, khiến `until-found` không thể hoạt động như dự định; đồng thời `href="#phi-dich-vu"` không có phần tử đích vì `h2` mang ID khác. Lời giải giới hạn CSS cho trạng thái ẩn thông thường và đồng bộ ID của liên kết với tiêu đề.

Trình duyệt không hỗ trợ có thể vẫn giữ phần tử ở trạng thái ẩn thông thường, nên liên kết và tìm chữ không mở được phụ lục. Nếu nội dung bắt buộc phải tiếp cận, thay cấu trúc trên bằng một đoạn hiển thị bình thường hoặc dùng `<details>` có `<summary>` mô tả rõ ràng, ví dụ:

```html
<details>
  <summary>Phí dịch vụ</summary>
  <p>Hỏi rõ phí quản lý và các khoản bổ sung trước khi thuê.</p>
</details>
```

### Tự kiểm tra trên trình duyệt

1. Lưu một trang HTML hoàn chỉnh với `<!doctype html>`, `html lang="vi"`, `head`, `body`, phần liên kết và vùng ẩn đã sửa.
2. Mở trang **không có fragment**. Xác nhận văn bản ở phụ lục chưa hiển thị; nếu còn khung/viền thì xem lại quy tắc bố cục.
3. Dùng **Tìm trong trang** để tìm “phí quản lý”; kiểm tra nội dung có được hiện và cuộn đến đúng kết quả không.
4. Tải lại trang, sau đó nhấp liên kết `#phi-dich-vu`. Quan sát xem `hidden` có bị xóa khỏi `section` trong tab **Elements** của DevTools không.
5. Tải lại bằng URL đầy đủ có fragment, ví dụ `http://localhost:8000/vi-du.html#phi-dich-vu` khi đã phục vụ trang bằng máy chủ cục bộ, để kiểm tra trường hợp điều hướng trực tiếp.
6. Tắt JavaScript và thử lại: hành vi mở dựa vào tính năng gốc của trình duyệt, không cần script. Sau đó thử trên một trình duyệt khác để nhận diện khác biệt hỗ trợ.

## Ghi nhớ

- `hidden="until-found"` cho phép trình duyệt có hỗ trợ tìm và hiện nội dung ẩn khi người dùng **tìm chữ** hoặc điều hướng đến **fragment** nằm trong vùng đó.
- Trước khi vùng được hiện, trình duyệt phát `beforematch`; sau đó bỏ `hidden` và cuộn đến đích. JavaScript chỉ cần thiết nếu ứng dụng muốn xử lý bổ sung.
- `until-found` thường giữ hộp bố cục của phần tử. CSS `display: none`, `display: contents` hoặc `display: inline` trên vùng ẩn có thể ngăn cơ chế mở.
- Liên kết `href="#id"` cần một ID đúng, duy nhất và có sẵn trong tài liệu. Tránh `aria-hidden="true"` dư thừa hoặc trạng thái điều khiển không đồng bộ sau khi vùng tự mở.
- Vì mức hỗ trợ trình duyệt khác nhau, nội dung thiết yếu phải có lối tiếp cận đáng tin cậy; dùng phần tử hiển thị hoặc `<details>` khi muốn người dùng chủ động mở nội dung.
