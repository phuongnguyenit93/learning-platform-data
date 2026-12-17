# Kiểm tra khả năng hỗ trợ và cung cấp nội dung dự phòng cần thiết

Một trang học HTML có mục **Câu hỏi thường gặp** mở rộng khi bấm tiêu đề, một nút **Xem hướng dẫn nhanh** làm xuất hiện hộp nội dung và một hộp thoại **Xác nhận** trước hành động quan trọng. Với HTML hiện đại, nhiều tương tác như vậy có thể được mô tả bằng **thuộc tính và phần tử khai báo** thay vì phải viết mọi hành vi từ đầu bằng JavaScript.

Nhưng có một câu hỏi quan trọng hơn việc giao diện trông đẹp trên máy của người phát triển: **Điều gì xảy ra khi trình duyệt không hỗ trợ một tính năng, khi JavaScript không tải, khi CSS gặp lỗi, khi hình ảnh bị chặn hoặc khi người dùng thao tác bằng bàn phím và trình đọc màn hình?**

Bài thuộc chương **Tương tác khai báo** của học phần **WEB_HTML**. Trọng tâm là kiểm tra **khả năng hỗ trợ thực tế**, chọn tính năng HTML theo mục đích và cung cấp **nội dung hoặc đường thao tác dự phòng có ích**. Mục tiêu là tài liệu đúng ngữ nghĩa, dễ tiếp cận và vẫn hoàn thành nhiệm vụ cơ bản trong những điều kiện không lý tưởng.

> **Nguyên tắc xuyên suốt:** Nội dung quan trọng và đường hoàn thành nhiệm vụ phải tồn tại **trước** các hiệu ứng nâng cao. Một nút không mở được popover không phải “phương án dự phòng”; một liên kết thật dẫn tới cùng thông tin, hoặc nội dung đã có sẵn trong trang, mới là phương án có ý nghĩa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **tương tác khai báo** và phân biệt cú pháp HTML được chấp nhận với **hành vi thực sự được hỗ trợ**.
2. Nhận diện trường hợp phù hợp cho `details`/`summary`, `dialog`, thuộc tính `popover` và các nút kích hoạt khai báo.
3. Kiểm tra hỗ trợ qua **hành vi thực tế**, DOM API và các điều kiện trình duyệt; không dựa đơn thuần vào phiên bản hoặc sự tồn tại của thuộc tính trong mã.
4. Chọn **fallback nội dung**, **fallback chức năng** hoặc **progressive enhancement** tùy mức quan trọng của tác vụ.
5. Dùng HTML ngữ nghĩa để bảo đảm đọc được thông tin, điều hướng bằng bàn phím, nhìn thấy focus và biết cách đóng thành phần tương tác.
6. Thiết kế trang vẫn dùng được khi **JavaScript, CSS, ảnh, API hoặc mạng** không hoạt động như mong đợi.
7. Kiểm tra bằng DevTools, bàn phím, công nghệ hỗ trợ, màn hình nhỏ và tình huống tính năng không được triển khai.
8. Thực hiện bài tập về lựa chọn tính năng, dự phòng và sửa những mẫu giao diện dễ gây bế tắc.

## 2. “Tương tác khai báo” là gì?

Trong HTML, **khai báo** có nghĩa là mô tả hành vi mong muốn bằng **phần tử và thuộc tính** mà trình duyệt hiểu, thay vì tự lập trình mọi thứ bằng các sự kiện `click`, thuộc tính ARIA và thao tác DOM.

Ví dụ phần câu hỏi có thể mở/đóng:

```html
<details>
  <summary>Vì sao cần thẻ main?</summary>
  <p>
    Phần tử main xác định nội dung chính của tài liệu.
    Nó giúp người dùng công nghệ hỗ trợ nhận diện vùng chính.
  </p>
</details>
```

Với trình duyệt hỗ trợ, `summary` trở thành vùng có thể kích hoạt để mở/đóng phần nội dung của `details`. Không cần JavaScript chỉ để thay đổi trạng thái mở.

Ví dụ hiển thị nội dung nổi bằng thuộc tính popover:

```html
<button type="button" popovertarget="quick-help">
  Xem mẹo
</button>

<div id="quick-help" popover="auto">
  <p>Mẹo: Đặt nội dung quan trọng trong HTML từ đầu.</p>
</div>
```

Trong môi trường hỗ trợ, nút có thể điều khiển trạng thái hiển thị của phần tử mang `popover` mà không cần viết `onclick`.

Tuy nhiên, **khai báo không đồng nghĩa được hỗ trợ tuyệt đối**. Một trình duyệt có thể phân tích được thuộc tính `popovertarget` nhưng không thực thi hành vi tương ứng. Nếu “Xem mẹo” là con đường duy nhất đến một hướng dẫn quan trọng, trang có nguy cơ mất thông tin.

### 2.1. Ba lớp cần tách biệt

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Cú pháp và DOM | Trình duyệt có tạo được nút, thuộc tính này không? | Có `button` mang `popovertarget` |
| Hành vi | Nút có thực sự mở/đóng nội dung như mong muốn không? | Popover xuất hiện, có cách đóng |
| Trải nghiệm thực | Người dùng có hoàn thành nhiệm vụ bằng phương thức của họ không? | Dùng Tab, Enter, Escape và đọc được hướng dẫn |

**Chỉ có lớp 1 chưa đủ.** HTML cho phép tồn tại nhiều thuộc tính không được trình duyệt hiểu về mặt hành vi; vì vậy, kiểm tra `getAttribute("popovertarget")` có giá trị không chứng minh tính năng hoạt động.

### 2.2. Tính năng càng mới, càng cần kiểm thử

Nhóm tương tác khai báo có các mức độ phức tạp khác nhau:

- `details`/`summary`: dùng cho vùng nội dung có thể mở/đóng.
- `dialog`: phần tử hộp thoại; có khác biệt giữa chế độ **không modal** và **modal**.
- `popover` và `popovertarget`: hiển thị nội dung nổi, thường không mang tính modal.
- `command`/`commandfor` trên các nút trong những môi trường hỗ trợ: gắn lệnh khai báo như mở hộp thoại hoặc điều khiển popover.
- Kiểm tra ràng buộc form như `required`, `type="email"`: một ví dụ khác về hành vi gốc của trình duyệt.

Bài học không giả định rằng mọi trình duyệt hoặc công nghệ hỗ trợ có cùng mức triển khai. Với tính năng chưa được xác nhận trên môi trường mục tiêu, cần **dự phòng thật**, không chỉ có lời khẳng định “trình duyệt hiện đại đều hỗ trợ”.

## 3. Khi nào phải kiểm tra khả năng hỗ trợ?

Một tương tác tưởng nhỏ vẫn có thể mang ý nghĩa lớn tùy vị trí trên trang.

| Thành phần | Nếu không hoạt động, người dùng mất gì? | Mức ưu tiên của fallback |
| --- | --- | --- |
| Mở/đóng một chú giải bổ sung đã có bản văn thường | Chỉ mất cách trình bày tiện lợi | Có thể chấp nhận cách hiển thị đơn giản |
| Xem điều khoản bắt buộc để gửi đăng ký | Có thể không đọc được thông tin cần thiết | **Rất cao** |
| Mở hộp thoại xác nhận xóa tài khoản | Có thể không thể tiếp tục hoặc thao tác sai | **Rất cao** |
| Mở tooltip chỉ lặp lại thông tin đang có cạnh trường | Mất một tiện ích nhỏ | Thấp hơn, nếu thông tin vẫn đọc được |
| Chọn thời gian giao hàng qua một bảng nổi | Có thể không hoàn tất đặt hàng | **Rất cao** |
| Chỉ dẫn keyboard trong một popover duy nhất | Người dùng bàn phím không biết cách thao tác | **Rất cao** |

Đừng kiểm tra hỗ trợ chỉ khi một tính năng “mới” về kỹ thuật. Hãy đánh giá **hậu quả khi tính năng không hoạt động**.

### 3.1. Định nghĩa “dự phòng cần thiết”

Một fallback phù hợp phải bảo toàn ít nhất những điều sau, tùy nhiệm vụ:

1. **Thông tin:** người dùng vẫn đọc được nội dung quan trọng.
2. **Chức năng:** người dùng vẫn có cách đạt mục tiêu, không phải nhìn một nút vô hiệu.
3. **Ngữ nghĩa:** nhãn, tiêu đề, liên kết và biểu mẫu có vai trò rõ ràng.
4. **Khả năng thao tác:** hỗ trợ bàn phím và thiết bị đầu vào cần thiết.
5. **Tính trung thực:** không báo “Đã lưu” hoặc “Đã xóa” khi lệnh chưa thực hiện.
6. **An toàn:** không bỏ qua xác thực/quyền truy cập chỉ vì tính năng UI bị thiếu.

Fallback **không nhất thiết có giao diện giống hệt** tương tác nâng cao. Nó cần **giữ mục tiêu sử dụng**. Một trang “Đọc hướng dẫn đầy đủ” có thể thay hộp popover nếu nội dung và đường truy cập tương đương.

## 4. Mô hình thiết kế: nền tảng HTML trước, tăng cường sau

Một cách tư duy đáng tin cậy:

```text
BƯỚC 1 — Nội dung và đường thao tác có nghĩa
  Tiêu đề, đoạn văn, liên kết, form, nút chuẩn
                  │
                  ▼
BƯỚC 2 — Tương tác HTML khai báo
  details/summary, popover, dialog, lệnh khai báo
                  │
                  ▼
BƯỚC 3 — Kiểm tra tính năng
  DOM API + hành vi + keyboard/accessibility
                  │
           ┌──────┴───────┐
           │              │
      Được hỗ trợ     Không hỗ trợ
           │              │
           ▼              ▼
      Bật tiện ích     Giữ nội dung/
      nâng cao         đường thao tác gốc
```

Đây là **progressive enhancement**: trang có một nền tảng hoạt động được, rồi tận dụng khả năng của trình duyệt khi có.

### 4.1. Cách thường dễ gặp lỗi: nâng cao trước, nội dung sau

Ví dụ:

```html
<!-- Rủi ro: không có nội dung nếu script không chạy. -->
<div id="faq-container"></div>
<script src="/scripts/build-faq.js"></script>
```

Nếu tệp JavaScript tải lỗi, vùng nội dung rỗng. Ngay cả khi script chạy, người viết vẫn phải xây các trạng thái mở, đóng, focus và nội dung trợ năng.

Tốt hơn khi nội dung FAQ có sẵn trong HTML:

```html
<section aria-labelledby="faq-title">
  <h2 id="faq-title">Câu hỏi thường gặp</h2>

  <details>
    <summary>Tôi có thể gửi biểu mẫu khi JavaScript bị tắt không?</summary>
    <p>
      Có thể, nếu form có action, method phù hợp và
      máy chủ triển khai đường xử lý.
    </p>
  </details>
</section>
```

Trong trình duyệt hỗ trợ, tương tác mở/đóng hoạt động không cần JavaScript. Nếu cần điều hướng hoặc thông tin cốt lõi, cũng có thể thêm một đoạn tóm tắt **luôn hiển thị** bên ngoài.

### 4.2. Đừng dùng “fallback” chỉ để che một nút hỏng

Một nút có tên “Xem chi tiết” nhưng không phản ứng trong trình duyệt không hỗ trợ vẫn là một trải nghiệm bế tắc, dù bạn có đặt nội dung nào đó ở gần.

Hãy cân nhắc **ẩn nút tăng cường cho tới khi xác nhận hỗ trợ**, hoặc cung cấp một liên kết `a href` luôn hoạt động để người dùng đến đúng nội dung. Khi cả hai tồn tại, nhãn phải giúp người dùng phân biệt đường đi.

## 5. `details` và `summary`: mẫu dự phòng đầu tiên

`details` phù hợp khi người dùng có thể chủ động mở một khối thông tin phụ.

```html
<details>
  <summary>Điều kiện đăng ký</summary>
  <p>
    Người học cần có địa chỉ email để nhận xác nhận.
  </p>
  <p>
    Thông tin hỗ trợ: <a href="/ho-tro">Trung tâm hỗ trợ</a>.
  </p>
</details>
```

Điểm cần biết:

- `summary` là nhãn nhìn thấy, thường là **phần tử `summary` đầu tiên** của `details`.
- Phần còn lại là nội dung có thể mở/đóng.
- Khi mở, thuộc tính boolean `open` xuất hiện trên `details`.
- Không cần JavaScript chỉ để quản lý thao tác cơ bản.
- Liên kết trong nội dung vẫn là `a href` thật; chúng không phải các nút click giả.

### 5.1. Nếu nội dung là thiết yếu thì không nên giấu mọi thứ

Không nên buộc người dùng mở nhiều lần một chi tiết nhỏ mới biết điều kiện quan trọng trước khi gửi form.

Ví dụ một quy định cốt lõi có thể viết:

```html
<h2>Trước khi đăng ký</h2>
<p>
  Bạn cần có email đang sử dụng để nhận thông báo.
  Phí đăng ký được hiển thị ở bước xác nhận.
</p>

<details>
  <summary>Xem giải thích chi tiết về email xác nhận</summary>
  <p>
    Email được dùng để gửi biên nhận và hướng dẫn tiếp theo.
  </p>
</details>
```

Điều kiện chính **luôn hiện rõ**; phần mở rộng cung cấp giải thích.

### 5.2. Mở sẵn khi phù hợp

```html
<details open>
  <summary>Hướng dẫn quan trọng</summary>
  <p>Thông tin cần đọc trước khi thực hiện thao tác.</p>
</details>
```

`open` là thuộc tính boolean: chỉ cần có mặt để yêu cầu mở. Dùng khi muốn nội dung xuất hiện ngay từ đầu, đồng thời vẫn cho phép thu gọn nếu được hỗ trợ.

### 5.3. Những điều cần thử

1. Dùng Tab để đến `summary`.
2. Kích hoạt bằng bàn phím theo hành vi trình duyệt.
3. Kiểm tra nội dung xuất hiện và biến mất đúng.
4. Thử liên kết bên trong khi vùng đã mở.
5. Kiểm tra trạng thái mở/đóng trong accessibility tree.
6. Tắt CSS và JavaScript: thông tin quan trọng có còn sẵn và dễ tìm không?
7. Thử một trình duyệt không triển khai đầy đủ `details`: nếu nội dung hiển thị thẳng, nó có còn đọc được theo thứ tự không?

### 5.4. Nhóm `details` với thuộc tính `name`

Một số môi trường hỗ trợ nhóm `details` có cùng `name` để tạo hành vi chỉ mở một mục tại một thời điểm.

```html
<details name="lesson-questions">
  <summary>HTML là gì?</summary>
  <p>HTML mô tả cấu trúc và ngữ nghĩa của nội dung web.</p>
</details>

<details name="lesson-questions">
  <summary>CSS làm gì?</summary>
  <p>CSS điều khiển cách trình bày của nội dung.</p>
</details>
```

Hãy **kiểm tra hỗ trợ hành vi nhóm** trên môi trường mục tiêu. Nếu tính năng nhóm không hoạt động, người dùng có thể mở cả hai mục; trong nhiều tình huống FAQ, đó vẫn là trải nghiệm chấp nhận được. Đừng xây một nhiệm vụ mà **bắt buộc** chỉ có một mục mở nếu sản phẩm chưa xác minh hỗ trợ.

## 6. `dialog`: một phần tử không tự bảo đảm hộp thoại hoạt động

`dialog` biểu diễn nội dung dạng hộp thoại. Nó khác `details` ở cách sử dụng và hành vi mong đợi.

Ví dụ cấu trúc:

```html
<dialog id="policy-dialog" aria-labelledby="policy-title">
  <h2 id="policy-title">Thông tin đăng ký</h2>
  <p>
    Kiểm tra chi phí và điều kiện trước khi tiếp tục.
  </p>

  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>
```

Cần phân biệt:

- Chỉ viết `<dialog>` **không tự tạo nút mở hộp thoại**.
- `dialog.show()` mở một hộp thoại **không modal**.
- `dialog.showModal()` mở một hộp thoại **modal**, có cơ chế focus và hạn chế tương tác nền do trình duyệt quản lý.
- Thuộc tính `open` làm `dialog` xuất hiện ở trạng thái **không modal**; nó **không tương đương** gọi `showModal()`.
- `form method="dialog"` có thể đóng dialog khi form được gửi theo cơ chế này; nó **không gửi dữ liệu tới endpoint như một form POST thông thường**.

### 6.1. Một dự phòng đáng tin không thể chỉ nằm trong dialog

Đối với thông tin bắt buộc, không nên viết một nút mở dialog và cất **toàn bộ điều khoản** duy nhất bên trong dialog. Nếu việc mở dialog lỗi, người dùng không đọc được.

Có thể đưa nội dung chính ra trang và thêm liên kết đọc đầy đủ:

```html
<section aria-labelledby="policy-section-title">
  <h2 id="policy-section-title">Điều kiện sử dụng</h2>

  <p>
    Trước khi xác nhận, vui lòng kiểm tra chính sách
    sử dụng và dữ liệu được lưu.
  </p>

  <p>
    <a href="/chinh-sach">Đọc chính sách đầy đủ</a>.
  </p>
</section>
```

Sau đó mới bổ sung khả năng xem nhanh trong dialog nếu tính năng hoạt động.

### 6.2. Tăng cường bằng JavaScript sau khi kiểm tra API

Ví dụ có liên kết gốc và một nút chỉ hiện khi môi trường hỗ trợ:

```html
<p><a href="/chinh-sach">Đọc chính sách đầy đủ</a></p>

<button id="open-policy" type="button" hidden>
  Xem tóm tắt trong hộp thoại
</button>

<dialog id="policy-dialog" aria-labelledby="policy-title">
  <h2 id="policy-title">Tóm tắt chính sách</h2>
  <p>
    Bạn có thể đọc bản đầy đủ ở trang chính sách.
  </p>
  <p><a href="/chinh-sach">Đọc bản đầy đủ</a></p>

  <form method="dialog">
    <button type="submit">Đóng hộp thoại</button>
  </form>
</dialog>

<script>
  const openPolicy = document.querySelector("#open-policy");
  const policyDialog = document.querySelector("#policy-dialog");

  if (
    openPolicy &&
    policyDialog &&
    typeof policyDialog.showModal === "function" &&
    typeof policyDialog.close === "function"
  ) {
    openPolicy.hidden = false;

    openPolicy.addEventListener("click", () => {
      if (!policyDialog.open) {
        policyDialog.showModal();
      }
    });
  }
</script>
```

Đây là **progressive enhancement**:

1. Liên kết `a href` có trong HTML ngay từ đầu.
2. Nút tiện ích ban đầu `hidden`, nên không có nút mở dialog vô dụng khi script không chạy.
3. Mã chỉ hiện nút khi API `showModal()` và `close()` sẵn có trên đối tượng.
4. Dialog có tiêu đề, nội dung và nút đóng.
5. Ngay cả khi script có lỗi sau đó, liên kết bản đầy đủ vẫn tồn tại.

**Lưu ý:** việc API tồn tại chưa đủ để chứng minh mọi hành vi focus, Escape và trình đọc màn hình đều đúng. Cần kiểm thử thực tế. Đối với thao tác rất quan trọng, cần cơ chế xử lý lỗi khi `showModal()` không thể mở theo điều kiện DOM hiện tại; đường liên kết gốc vẫn là nơi người dùng có thể tiếp tục.

### 6.3. Không dùng `method="dialog"` để thực hiện hành động nguy hiểm

Một bẫy thường gặp:

```html
<dialog open>
  <p>Bạn có muốn xóa dữ liệu?</p>
  <form method="dialog">
    <button value="delete">Xóa</button>
  </form>
</dialog>
```

`method="dialog"` **chủ yếu hoàn thành việc đóng dialog và lưu giá trị trả về thích hợp**, không tự tạo yêu cầu xóa dữ liệu ở máy chủ. Nếu cần thao tác xóa, ứng dụng cần form `POST` thật hoặc một phương thức xử lý được xác nhận ở máy chủ, có quyền truy cập và bảo vệ cần thiết. Nút hiển thị “Xóa” không phải bằng chứng dữ liệu đã bị xóa.

### 6.4. Modal và không modal

| Cách mở | Tính chất chính | Hệ quả cần kiểm tra |
| --- | --- | --- |
| `show()` | Dialog không modal | Nền trang có thể vẫn tương tác |
| `showModal()` | Dialog modal | Focus và khả năng tương tác với phần còn lại của tài liệu được quản lý theo modal |
| `<dialog open>` | Trạng thái mở không modal qua thuộc tính | Không tự trở thành modal |
| Lệnh khai báo `command="show-modal"` trên nút được hỗ trợ | Có thể mở modal mà không phải tự gắn listener click | Cần kiểm tra mức triển khai cụ thể và fallback |

Nếu hành động cần một lựa chọn quyết định, dùng đúng hành vi modal khi mục đích yêu cầu; nhưng **đừng dùng modal để cản người dùng đọc một đoạn nội dung thông thường** nếu có thể hiển thị nó trực tiếp.

## 7. `popover`: nội dung nổi không phải lúc nào cũng cần modal

Thuộc tính `popover` giúp một phần tử có thể được hiển thị như nội dung nổi và điều khiển bằng `popovertarget` trong môi trường hỗ trợ.

```html
<button type="button" popovertarget="format-help">
  Xem ví dụ định dạng
</button>

<div id="format-help" popover="auto">
  <h2>Ví dụ</h2>
  <p>Nhập URL đầy đủ, chẳng hạn https://example.org.</p>
</div>
```

Đây là tương tác khác với `dialog.showModal()`:

- Popover thường dùng cho **mẹo, bảng tùy chọn nhỏ hoặc nội dung phụ**.
- `popover="auto"` có hành vi **light dismiss** trong môi trường hỗ trợ, ví dụ đóng khi người dùng thao tác ngoài popover hoặc nhấn Escape theo quy tắc áp dụng.
- `popover="manual"` không có toàn bộ cơ chế tự đóng của `auto`; giao diện phải có cách đóng rõ ràng.
- Popover **không tự là hộp thoại modal**, không mặc định khóa tương tác nền giống `showModal()`.
- `popovertarget` cần trỏ đến `id` đúng và duy nhất.

### 7.1. Rủi ro: nút còn đó nhưng không mở được gì

Nếu trình duyệt không hỗ trợ `popover` hoặc hành vi `popovertarget`, một đoạn như sau có thể tạo **nút không làm gì**:

```html
<button type="button" popovertarget="help">
  Xem trợ giúp
</button>

<div id="help" popover="auto">
  <p>Trợ giúp chỉ có trong phần tử này.</p>
</div>
```

Một số môi trường không hỗ trợ thuộc tính có thể hiển thị nội dung `div` như phần tử bình thường. Điều đó không nhất thiết là lỗi, nhưng **không đủ lý do để để một nút thừa không hoạt động**. Nếu nội dung thiết yếu, nên đưa bản hướng dẫn ra nơi dễ truy cập hoặc có đường liên kết gốc.

### 7.2. Một mẫu được bảo vệ bằng feature detection

HTML:

```html
<p>
  Nếu cần trợ giúp, hãy
  <a href="/huong-dan">đọc hướng dẫn đầy đủ</a>.
</p>

<button
  id="show-quick-help"
  type="button"
  popovertarget="quick-help"
  hidden>
  Xem mẹo nhanh
</button>

<div id="quick-help" popover="auto">
  <h2>Mẹo nhanh</h2>
  <p>
    Kiểm tra tên trường và dữ liệu nhập trước khi gửi.
  </p>
  <p><a href="/huong-dan">Hướng dẫn đầy đủ</a></p>
</div>
```

JavaScript:

```js
const trigger = document.querySelector("#show-quick-help");
const quickHelp = document.querySelector("#quick-help");

if (
  trigger &&
  quickHelp &&
  typeof quickHelp.showPopover === "function" &&
  typeof quickHelp.hidePopover === "function"
) {
  trigger.hidden = false;
}
```

Khi script chạy trong trình duyệt hỗ trợ, nút được hiện và **trình duyệt xử lý tương tác khai báo** qua `popovertarget`; script không cần tự viết logic mở/đóng. Nếu script không chạy, liên kết đến hướng dẫn vẫn hiện.

**Điểm cần phân biệt:** đây là phép kiểm tra một phần API popover. Nó không tự chứng minh `popovertarget` được liên kết đúng, hành vi đóng đúng hoặc công nghệ hỗ trợ công bố tên/nội dung như ý định. Vì vậy, nút chỉ nên được bật sau khi **đã kiểm thử mẫu hoàn chỉnh trong các trình duyệt mục tiêu**.

### 7.3. Không dùng popover để giấu nội dung không thể bỏ qua

Ví dụ chưa tốt:

```html
<!-- Nội dung rủi ro chỉ tồn tại trong popover. -->
<button type="button" popovertarget="payment-terms">
  Điều kiện thanh toán
</button>

<div id="payment-terms" popover="auto">
  <p>Thông tin quan trọng về phí và hoàn tiền.</p>
</div>
```

Nếu đây là thông tin bắt buộc trước khi thanh toán, cần hiển thị tóm tắt trên trang và cung cấp `a href` tới điều khoản đầy đủ. Popover có thể là **cách xem nhanh**, không nên là **con đường duy nhất**.

### 7.4. `auto` và `manual`

| Thuộc tính | Mục đích phổ biến | Điều phải kiểm tra |
| --- | --- | --- |
| `popover="auto"` | Mẹo/bảng nhỏ, có thể tự đóng qua thao tác ngoài hoặc Escape | Không đóng mất dữ liệu chưa lưu; nội dung dễ truy cập |
| `popover="manual"` | Giao diện cần chủ động đóng hoặc tự quản lý vòng đời | Có nút đóng rõ, không gây bế tắc |
| `popover="hint"` ở môi trường hỗ trợ | Nội dung gợi ý nhẹ theo cơ chế thích hợp | Cần đối chiếu hỗ trợ thực tế; không biến gợi ý thành nguồn thông tin duy nhất |

Không nên chọn `manual` chỉ vì muốn một nội dung “luôn ở phía trên”. Nếu dùng, cần nút hoặc hành động đóng phù hợp và phải thử bằng bàn phím. Mức hỗ trợ các chế độ có thể thay đổi theo trình duyệt; hãy kiểm tra trên môi trường thực thay vì chốt cứng một danh sách phiên bản trong tài liệu.

## 8. Lệnh khai báo `command` và `commandfor`: đừng đánh đồng cú pháp với hỗ trợ

HTML có các cơ chế nút lệnh khai báo trong những môi trường triển khai phù hợp. Chẳng hạn một nút có thể chỉ định mục tiêu và hành động để mở dialog:

```html
<button
  type="button"
  commandfor="instructions-dialog"
  command="show-modal">
  Xem hướng dẫn trong hộp thoại
</button>

<dialog id="instructions-dialog"
        aria-labelledby="instructions-title">
  <h2 id="instructions-title">Hướng dẫn</h2>
  <p>Nội dung hướng dẫn minh họa.</p>
  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>
```

Cần hiểu đây là **cú pháp cần kiểm tra mức triển khai**. Trình duyệt có thể vẫn giữ thuộc tính `command`/`commandfor` trong DOM mà không thực thi lệnh.

### 8.1. Không kiểm tra bằng sự tồn tại của thuộc tính

Sai cách suy luận:

```js
const button = document.querySelector("[commandfor]");

if (button?.getAttribute("command") === "show-modal") {
  console.log("Đã hỗ trợ mở modal");
}
```

Đoạn mã chỉ chứng minh **thuộc tính nằm trong markup**, không chứng minh lệnh đã được thực thi.

Nếu sản phẩm muốn dùng lệnh khai báo mới, hãy kiểm tra trong trình duyệt mục tiêu:

1. Nút có thực sự mở `dialog`?
2. Focus có chuyển vào dialog và trở lại đúng lúc đóng?
3. Nút đóng có hoạt động bằng bàn phím?
4. Nội dung phía nền có đúng hành vi modal?
5. Khi không hỗ trợ, có một **đường đi gốc** để đọc và thực hiện tác vụ?

### 8.2. Cung cấp đường dự phòng thật

Ví dụ:

```html
<p>
  <a href="/huong-dan">Đọc hướng dẫn trong một trang riêng</a>.
</p>

<button
  type="button"
  commandfor="guide-dialog"
  command="show-modal">
  Xem nhanh trong hộp thoại
</button>

<dialog id="guide-dialog" aria-labelledby="guide-title">
  <h2 id="guide-title">Hướng dẫn nhanh</h2>
  <p>Đây là nội dung tóm tắt.</p>
  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>
```

Liên kết vẫn có thể dùng nếu nút khai báo không hoạt động. Tuy nhiên, **nút không hoạt động vẫn gây phiền toái**; với ứng dụng yêu cầu chất lượng cao, nên chỉ hiện nút nâng cao sau khi có phép kiểm tra đáng tin cậy hoặc một lớp nâng cao được xác minh, như mẫu mở dialog bằng JavaScript ở phần trước.

### 8.3. Khi nào nên chọn lệnh khai báo mới?

Chỉ ưu tiên khi:

- Nó giảm đáng kể mã tự viết.
- Hành vi đã được kiểm tra trên **môi trường mà người dùng thực tế sử dụng**.
- Nội dung hoặc đường thao tác gốc vẫn sẵn có.
- Khi không hỗ trợ, không có nút vô hiệu hoặc trạng thái mơ hồ.
- Nhóm phát triển có kế hoạch kiểm thử sau khi nâng cấp trình duyệt/framework.

Đừng coi một thuộc tính có thể xuất hiện trong tài liệu chuẩn là bằng chứng mọi người dùng đã có thể sử dụng.

## 9. Ba loại fallback cần phân biệt

“Có fallback” không phải một trạng thái nhị phân. Hãy chọn đúng loại.

### 9.1. Fallback nội dung

Mục tiêu: người dùng **vẫn đọc được thông tin**.

```html
<p>
  Địa chỉ email phải có dạng đầy đủ như
  <strong>an@example.org</strong>.
</p>

<details>
  <summary>Giải thích thêm về cách viết email</summary>
  <p>
    Địa chỉ email thường có tên hộp thư, ký tự @
    và phần tên miền.
  </p>
</details>
```

Nếu hiệu ứng mở/đóng không dùng được, thông tin cốt lõi về định dạng vẫn có trong đoạn văn.

### 9.2. Fallback chức năng

Mục tiêu: người dùng **vẫn hoàn thành nhiệm vụ**.

```html
<p>
  <a href="/tai-khoan/bao-mat">
    Mở trang thiết lập bảo mật
  </a>
</p>
```

Nếu một modal chỉnh cài đặt chỉ là đường truy cập tiện lợi, liên kết tới trang thiết lập có thể giữ nguyên chức năng. Trang đích phải được triển khai và có cơ chế xác thực/quyền phù hợp.

### 9.3. Fallback trình bày

Mục tiêu: nội dung **vẫn có thể đọc và thao tác** khi hiệu ứng/trang trí thiếu.

Ví dụ:

```html
<nav aria-label="Hướng dẫn">
  <ul>
    <li><a href="/bat-dau">Bắt đầu</a></li>
    <li><a href="/faq">Câu hỏi thường gặp</a></li>
    <li><a href="/ho-tro">Hỗ trợ</a></li>
  </ul>
</nav>
```

Dù CSS không biến danh sách thành menu ngang, người dùng vẫn có nhóm liên kết thật. Đây là cách bố cục “rơi về” dạng HTML tự nhiên.

### 9.4. Fallback không nên làm thay đổi kết quả giao dịch

Nếu người dùng đang xóa tài khoản, fallback **không thể** là “bỏ qua bước xác nhận và xóa ngay”. Nếu một modal không mở, đường thay thế phải vẫn đưa đến **quy trình an toàn có xác nhận và kiểm tra quyền**.

Một phương án dự phòng tốt giữ **mục đích** mà không tự ý bỏ điều kiện an toàn.

## 10. Feature detection: kiểm tra thứ đang dùng, không đoán theo tên trình duyệt

**Feature detection** là kiểm tra API hoặc hành vi cần thiết, thay vì suy ra từ user agent như “trình duyệt X phiên bản Y chắc chắn hỗ trợ”.

### 10.1. Kiểm tra API `dialog`

```js
function supportsModalDialog() {
  return (
    typeof HTMLDialogElement !== "undefined" &&
    typeof HTMLDialogElement.prototype.showModal === "function" &&
    typeof HTMLDialogElement.prototype.close === "function"
  );
}

console.log("Có API modal dialog:", supportsModalDialog());
```

Đây là bước kiểm tra **sự tồn tại của API**, chưa kiểm tra:

- Tên truy cập của dialog.
- Trạng thái focus khi mở/đóng.
- Cách xử lý Escape.
- Hành vi với nội dung dài hoặc màn hình nhỏ.
- Tương tác với công nghệ hỗ trợ mục tiêu.

### 10.2. Kiểm tra API popover

```js
function supportsPopoverAPI() {
  return (
    typeof HTMLElement !== "undefined" &&
    typeof HTMLElement.prototype.showPopover === "function" &&
    typeof HTMLElement.prototype.hidePopover === "function"
  );
}

console.log("Có API popover:", supportsPopoverAPI());
```

Điều này hữu ích để quyết định có nên bật nút nâng cao, nhưng khi dùng **`popovertarget` khai báo**, phải kiểm tra thêm hành vi của nút trên trình duyệt thật.

### 10.3. Kiểm tra một tính năng CSS không đồng nghĩa kiểm tra hành vi HTML

Ví dụ:

```js
const hasOpenPopoverSelector =
  typeof CSS !== "undefined" &&
  typeof CSS.supports === "function" &&
  CSS.supports("selector(:popover-open)");

console.log(hasOpenPopoverSelector);
```

Kiểm tra trên chỉ nói về **khả năng nhận cú pháp selector CSS**. Nó không chứng minh mọi thao tác mở/đóng popover, focus, Escape và ánh xạ ARIA đều đúng. Nếu mục tiêu là hành vi HTML, hãy kiểm tra **API và tương tác thực tế**.

### 10.4. Tại sao không chỉ dựa vào trình duyệt và phiên bản?

Trong thực tế:

- Trình duyệt có thể bật/tắt một tính năng ở các cấu hình khác nhau.
- Phiên bản và nền tảng có thể khác nhau.
- Trình đọc màn hình có thể tương tác với tính năng khác cách người dùng chuột trải nghiệm.
- Một bản cập nhật có thể sửa hoặc làm thay đổi chi tiết hành vi.
- Browser engine và chính sách doanh nghiệp có thể ảnh hưởng triển khai.

Vì thế, **không chép một bảng hỗ trợ cố định rồi coi nó là kết luận vĩnh viễn**. Dùng tài liệu tương thích để định hướng, sau đó kiểm thử theo thiết bị thực mà sản phẩm hỗ trợ.

## 11. Kiểm tra DOM và accessibility tree

Khả năng thao tác không chỉ đến từ nút click được. DOM và accessibility tree cần phản ánh ý nghĩa.

### 11.1. Với `details`

```html
<details id="exercise-details">
  <summary>Xem đáp án mẫu</summary>
  <p>Đáp án có hướng dẫn từng bước.</p>
</details>
```

Trong Console:

```js
const details = document.querySelector("#exercise-details");

if (details) {
  console.log("Đang mở:", details.open);
  console.log("Nhãn:", details.querySelector("summary")?.textContent.trim());
}
```

Kiểm tra thêm trong accessibility tree xem tên của điều khiển và trạng thái mở/đóng được thể hiện đúng không.

### 11.2. Với `dialog`

```js
const dialog = document.querySelector("dialog");

if (dialog) {
  console.log("Có phương thức showModal:", typeof dialog.showModal);
  console.log("Đang mở:", dialog.open);
  console.log("Tên aria-labelledby:", dialog.getAttribute("aria-labelledby"));
}
```

Không nên chỉ thấy `dialog.open === true` rồi kết luận đó là **modal**: `dialog open` và `showModal()` có hành vi khác nhau.

### 11.3. Với popover

```js
const popover = document.querySelector('[popover="auto"]');

if (popover) {
  console.log("Có showPopover:", typeof popover.showPopover);
  console.log(
    "Có đang mở:",
    typeof popover.matches === "function"
      ? popover.matches(":popover-open")
      : false
  );
}
```

Lưu ý: việc gọi `matches(":popover-open")` trên một trình duyệt **không nhận selector** có thể ném lỗi cú pháp. Vì thế, đoạn kiểm tra này nên chạy **sau khi đã xác nhận hỗ trợ selector tương ứng** hoặc trong môi trường đã hỗ trợ tính năng. Bài học không khuyến nghị sao chép đoạn này vào mọi trang mà không kiểm tra.

### 11.4. Tên, vai trò, trạng thái và quan hệ

Khi kiểm tra Accessibility panel, hỏi:

- Điều khiển có được nhận diện là nút hoặc summary đúng nghĩa?
- Tên của nó có nói rõ chức năng, ví dụ “Xem cách nộp bài”?
- Trạng thái mở/đóng có được thể hiện?
- Nội dung được mở có thể đọc theo thứ tự hợp lý?
- Focus có bị mất, nhảy ra khỏi trang hoặc mắc kẹt?
- Nội dung ẩn có vô tình được công bố khi không nên, hay nội dung quan trọng lại biến mất?

Không dùng `aria-expanded` hoặc `aria-hidden` như “bùa sửa lỗi” khi bản thân HTML đã có trạng thái. ARIA phải phản ánh **trạng thái thực**, nếu thêm một trạng thái song song nhưng không cập nhật đúng sẽ gây mâu thuẫn.

## 12. Khi JavaScript không tải, lỗi hoặc bị tắt

Đây là tình huống nền tảng của progressive enhancement.

### 12.1. Đừng đặt nội dung chính chỉ trong script

Rủi ro:

```html
<h1>Hướng dẫn đăng ký</h1>
<div id="instructions"></div>
<script src="/scripts/instructions.js"></script>
```

Nếu script không tải, người dùng thấy tiêu đề nhưng không có hướng dẫn. Nếu nội dung là thiết yếu, hãy render nó trong HTML ngay từ đầu.

Tốt hơn:

```html
<h1>Hướng dẫn đăng ký</h1>
<p>
  Điền thông tin liên hệ, chọn buổi học và
  kiểm tra lại trước khi xác nhận.
</p>
<p>
  <a href="/huong-dan-dang-ky">Đọc hướng dẫn chi tiết</a>.
</p>
```

JavaScript có thể tạo thêm popover xem nhanh, nhưng không phải nguồn duy nhất của quy trình.

### 12.2. `noscript` chỉ xử lý một nhóm tình huống

```html
<noscript>
  <p>
    JavaScript đang bị tắt. Bạn vẫn có thể
    <a href="/huong-dan">đọc hướng dẫn trên trang riêng</a>.
  </p>
</noscript>
```

`noscript` có thể hữu ích khi scripting bị vô hiệu hóa, nhưng **không tự xử lý mọi lỗi JavaScript**. Ví dụ người dùng bật JS nhưng tệp script bị lỗi mạng hoặc ném exception: nội dung `noscript` không nhất thiết xuất hiện.

Vì vậy, **liên kết và nội dung nền tảng cần có bên ngoài `noscript`** nếu nhiệm vụ phải hoạt động trong cả trường hợp JS chạy lỗi.

### 12.3. Ẩn điều khiển nâng cao cho tới khi sẵn sàng

```html
<a href="/huong-dan">Đọc hướng dẫn</a>

<button id="advanced-help" type="button" hidden>
  Xem hướng dẫn nhanh
</button>
```

Chỉ bật nút sau khi kiểm tra được **tính năng và hành vi cần thiết**:

```js
const advancedHelp = document.querySelector("#advanced-help");

if (advancedHelp && supportsPopoverAPI()) {
  // Cần gắn mục tiêu popover và xác minh nội dung trước khi bật.
  // Chỉ hiển thị nút khi toàn bộ đường tương tác đã sẵn sàng.
  advancedHelp.hidden = false;
}
```

Đây là **pseudocode minh họa điều kiện bật nút**: hàm `supportsPopoverAPI()` được định nghĩa ở mục trước và chưa bao gồm mã gắn popover cho nút này. Trong trang thật, **không hiện nút ở mẫu này nếu chưa có mục tiêu popover và hành vi hoàn chỉnh**. Nguyên tắc là không đưa một nút vô dụng vào chuỗi Tab.

## 13. Khi CSS hoặc ảnh không tải

Không phải mọi rủi ro đều đến từ JavaScript.

### 13.1. CSS có thể điều khiển giao diện, không nên quyết định nội dung tồn tại

Ví dụ:

```html
<section>
  <h2>Chính sách dữ liệu</h2>
  <p>
    Thông tin được xử lý theo chính sách đã công bố.
  </p>
  <p><a href="/chinh-sach">Đọc chính sách đầy đủ</a></p>
</section>
```

Khi CSS lỗi, đoạn văn và liên kết vẫn đọc/nhấp được. Nếu giao diện dùng CSS để ẩn phần thông tin thiết yếu cho tới khi JavaScript thêm class, một lỗi tải có thể khiến người dùng mất nội dung.

### 13.2. Đừng dùng `display: none` làm phương án fallback mặc định

Một kiểu rủi ro:

```css
/* Rủi ro: nội dung cốt lõi bị ẩn ngay cả khi script lỗi. */
.important-instructions {
  display: none;
}
```

Nếu JavaScript chỉ có nhiệm vụ bật lại nội dung, khi script lỗi, nó sẽ **không bao giờ xuất hiện**. Hãy thiết kế trạng thái cơ bản **hiển thị có nghĩa**, rồi chỉ ẩn phần đã có đường tiếp cận tương đương.

### 13.3. Ảnh trang trí và nút thao tác

Không nên làm một nút hoàn toàn phụ thuộc ảnh:

```html
<button type="button" aria-label="Xem trợ giúp">
  <img src="/images/help-icon.svg" alt="">
</button>
```

Đoạn này có **tên truy cập** nhưng nếu ảnh lỗi, người nhìn màn hình có thể thấy nút khó nhận biết. Với hành động quan trọng, nên có chữ:

```html
<button type="button">
  <img src="/images/help-icon.svg" alt="">
  Xem trợ giúp
</button>
```

Nếu hình lỗi, chữ vẫn hiện. Với chức năng cần điều hướng, có thể còn tốt hơn khi dùng `a href` đến trang trợ giúp thật.

## 14. Hành vi bàn phím, focus và đóng thành phần

Một tương tác có thể mở bằng chuột nhưng vẫn không đạt mục tiêu tiếp cận.

### 14.1. Checklist bàn phím cho các thành phần phổ biến

| Thành phần | Thao tác cần thử | Rủi ro |
| --- | --- | --- |
| `summary` trong `details` | Tab đến, kích hoạt, kiểm tra mở/đóng | Không focus được hoặc không công bố trạng thái |
| Nút `popovertarget` | Tab đến, Enter/Space theo hành vi, đóng và tiếp tục | Popover mở nhưng người dùng không tìm thấy nội dung |
| `dialog` modal | Mở, đi qua các điều khiển, đóng, kiểm tra focus trở lại | Focus mắc kẹt hoặc nhảy ra nền không hợp lý |
| Nút đóng trong popover `manual` | Đến bằng bàn phím, kích hoạt được | Nội dung không thể đóng khi không có chuột |
| Liên kết fallback | Kích hoạt bằng bàn phím, đi đúng trang | URL đích sai hoặc nội dung không tương đương |
| Form trong hộp thoại | Nhập, kiểm tra, gửi, nhận kết quả | Đóng dialog mà chưa thực hiện giao dịch |

### 14.2. Dùng phần tử tương tác có sẵn

Một `button` thật có hành vi bàn phím mà một `div` thuần không tự có.

Không nên:

```html
<div onclick="openHelp()">Mở trợ giúp</div>
```

Vấn đề:

- Không phải phần tử tương tác có ý nghĩa.
- Không mặc định nhận focus bằng Tab.
- Không mặc định xử lý kích hoạt bằng bàn phím.
- Nếu script không chạy thì không có hành vi.

Ưu tiên:

```html
<button type="button">Mở trợ giúp</button>
```

Nhưng nếu nút chỉ dùng cho tính năng script, **đừng hiện nó trước khi hành vi đã sẵn sàng**. Nếu muốn mở một trang khác, dùng `a href` thay vì nút.

### 14.3. Đừng ép focus theo suy đoán

Khi modal mở bằng `showModal()`, trình duyệt có cơ chế quản lý focus và mức tương tác với nội dung nền. Người phát triển vẫn phải kiểm tra điểm focus ban đầu có phù hợp, nhất là khi hộp thoại dài hoặc chứa nhiều trường.

Khi dialog đóng, cần kiểm tra focus quay về một điều khiển có ý nghĩa. Nếu nút mở đã biến mất do thay trạng thái trang, có thể cần chiến lược focus thay thế.

Popover không tự giống modal; không nên dùng thuật ngữ “focus trap” cho mọi popover. Nếu thiết kế cần ngăn người dùng thao tác nền, cân nhắc dùng dialog modal đúng mục đích.

### 14.4. Escape không phải hành động đóng duy nhất cho mọi mẫu

Nhiều tương tác có thể hỗ trợ Escape tùy phần tử, chế độ và trình duyệt. Nhưng bạn không nên dựa vào Escape như **cách duy nhất** để đóng một hộp nội dung. Cung cấp nút “Đóng” có tên rõ ràng khi cần, đặc biệt với modal và popover thủ công, rồi kiểm tra hành vi của nút đó.

## 15. Ví dụ trang hoàn chỉnh: nội dung gốc và hai lớp tăng cường

Trang minh họa sau có ba loại thông tin:

1. FAQ dùng `details`.
2. Mẹo nhanh dùng popover **chỉ bật nút khi có API phù hợp**.
3. Tóm tắt chính sách trong `dialog`, còn trang chính sách đầy đủ luôn có liên kết.

Đây là ví dụ **không cần thư viện bên ngoài**. Đường dẫn `/huong-dan` và `/chinh-sach` là ví dụ minh họa; website thực tế phải triển khai chúng để đường fallback hoạt động.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trợ giúp đăng ký | WEB_HTML</title>
  <meta
    name="description"
    content="FAQ, hướng dẫn và thông tin chính sách có đường dự phòng.">

  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.5;
      max-width: 48rem;
      margin-inline: auto;
      padding: 1rem;
    }

    details {
      border: 1px solid #999;
      border-radius: 0.5rem;
      padding: 0.8rem;
      margin-block: 1rem;
    }

    summary {
      font-weight: 700;
      cursor: pointer;
    }

    button {
      font: inherit;
      padding: 0.55rem 0.8rem;
    }

    :focus-visible {
      outline: 3px solid #0753bc;
      outline-offset: 3px;
    }

    #quick-tip {
      max-width: min(90vw, 24rem);
      padding: 1rem;
      border: 1px solid #777;
      border-radius: 0.5rem;
    }

    #policy-dialog {
      max-width: min(90vw, 32rem);
      max-height: 85vh;
      overflow: auto;
      padding: 1.25rem;
    }
  </style>
</head>

<body>
  <main>
    <h1>Trợ giúp đăng ký</h1>

    <p>
      Để đăng ký, hãy chuẩn bị địa chỉ email còn sử dụng.
      Sau khi gửi form, kiểm tra thông tin phản hồi.
    </p>

    <section aria-labelledby="faq-heading">
      <h2 id="faq-heading">Câu hỏi thường gặp</h2>

      <details>
        <summary>Không nhận được email thì làm sao?</summary>
        <p>
          Kiểm tra hộp thư rác và xác nhận địa chỉ đã nhập.
        </p>
        <p>
          Nếu vẫn cần trợ giúp, hãy
          <a href="/huong-dan">đọc hướng dẫn đầy đủ</a>.
        </p>
      </details>

      <p>
        <a href="/huong-dan">Xem toàn bộ hướng dẫn đăng ký</a>.
      </p>
    </section>

    <section aria-labelledby="quick-heading">
      <h2 id="quick-heading">Hướng dẫn nhập liệu</h2>

      <p>
        Email cần có dạng đầy đủ, ví dụ an@example.org.
        Đây là thông tin cần thiết, được hiển thị ngay.
      </p>

      <button
        id="show-tip"
        type="button"
        popovertarget="quick-tip"
        hidden>
        Xem mẹo nhanh trong hộp nổi
      </button>

      <div id="quick-tip" popover="auto">
        <h3>Mẹo nhập email</h3>
        <p>
          Dùng email có thể nhận thư xác nhận và
          kiểm tra lại trước khi gửi.
        </p>
        <p><a href="/huong-dan">Hướng dẫn đầy đủ</a></p>
      </div>
    </section>

    <section aria-labelledby="policy-heading">
      <h2 id="policy-heading">Thông tin chính sách</h2>

      <p>
        Đọc chính sách trước khi cung cấp dữ liệu cá nhân.
        Trang có giải thích mục đích thu thập và thời hạn lưu.
      </p>

      <p>
        <a href="/chinh-sach">Đọc chính sách đầy đủ</a>.
      </p>

      <button id="show-policy" type="button" hidden>
        Xem tóm tắt chính sách trong hộp thoại
      </button>

      <dialog
        id="policy-dialog"
        aria-labelledby="policy-dialog-title">
        <h2 id="policy-dialog-title">Tóm tắt chính sách</h2>

        <p>
          Chỉ cung cấp thông tin cần thiết cho đăng ký.
          Bạn có thể đọc toàn văn tại trang chính sách.
        </p>

        <p><a href="/chinh-sach">Đọc chính sách đầy đủ</a></p>

        <form method="dialog">
          <button type="submit">Đóng</button>
        </form>
      </dialog>
    </section>
  </main>

  <script>
    const quickButton = document.querySelector("#show-tip");
    const quickTip = document.querySelector("#quick-tip");

    if (
      quickButton &&
      quickTip &&
      typeof quickTip.showPopover === "function" &&
      typeof quickTip.hidePopover === "function"
    ) {
      quickButton.hidden = false;
    }

    const dialogButton = document.querySelector("#show-policy");
    const dialog = document.querySelector("#policy-dialog");

    if (
      dialogButton &&
      dialog &&
      typeof dialog.showModal === "function" &&
      typeof dialog.close === "function"
    ) {
      dialogButton.addEventListener("click", () => {
        if (!dialog.open) {
          dialog.showModal();
        }
      });
      dialogButton.hidden = false;
    }
  </script>
</body>
</html>
```

### 15.1. Phân tích cách chịu lỗi

| Điều kiện | Điều còn dùng được |
| --- | --- |
| JavaScript hoạt động và tính năng hỗ trợ | FAQ, popover xem nhanh, dialog tóm tắt |
| JavaScript bị tắt | FAQ dựa trên HTML; đoạn hướng dẫn và liên kết vẫn hiện; nút JS nâng cao vẫn ẩn |
| JavaScript chạy lỗi | Thông tin chính và liên kết có sẵn; không phụ thuộc script để sinh nội dung thiết yếu |
| Không hỗ trợ popover | Nút chỉ được bật khi API phù hợp; nội dung hướng dẫn chính vẫn hiện |
| Không hỗ trợ dialog modal | Nút xem trong hộp thoại vẫn ẩn; có liên kết đọc chính sách |
| CSS bị chặn | Thứ tự heading/đoạn văn/liên kết vẫn có nghĩa; tính năng gốc giữ hành vi theo mức hỗ trợ |
| Mạng không tải được trang đích | Đoạn hướng dẫn tối thiểu vẫn có trên trang, nhưng chức năng đọc toàn văn cần dịch vụ hoạt động |

### 15.2. Những điều ví dụ **không bảo đảm**

- Kiểm tra API không chứng minh mọi hành vi bàn phím hay đọc màn hình đều đạt yêu cầu.
- Tệp HTML độc lập không triển khai được các đường dẫn `/huong-dan`, `/chinh-sach`.
- Nội dung popover có thể hiển thị theo cách khác ở trình duyệt không hỗ trợ; cần thử bố cục.
- Dialog chỉ là **tóm tắt**, không phải cơ chế xác nhận giao dịch hoặc lưu đồng ý.
- Nếu tính năng popover có API nhưng cơ chế `popovertarget` bị lỗi trong một môi trường cụ thể, nút có thể không hoạt động; điều này cần được phát hiện khi kiểm thử, không chỉ bằng feature detection.
- Hộp thoại có nội dung dài cần kiểm tra cuộn, focus và cách đóng trên thiết bị nhỏ.
- Một trang chính sách quan trọng nên có nội dung đáp ứng yêu cầu pháp lý/sản phẩm thực tế; ví dụ chỉ minh họa cấu trúc.

### 15.3. Tại sao không tự động ẩn liên kết khi tăng cường thành công?

Vì liên kết đến trang đầy đủ là **đường đi ổn định**, trong khi popover và dialog là tiện ích. Giữ cả hai có thể hữu ích nếu nhãn phân biệt “Xem nhanh” với “Đọc bản đầy đủ”.

Nếu sản phẩm muốn gọn giao diện, có thể điều chỉnh cách trình bày sau khi **kiểm tra** khả năng và bảo đảm vẫn có đường đến toàn văn. Đừng xóa fallback chỉ vì script vừa chạy được một lần.

## 16. Khi nào fallback là một trang riêng?

Một trang riêng với `a href` thường phù hợp khi:

- Nội dung có nhiều đoạn, bảng, hình hoặc liên kết.
- Người dùng cần lưu, in, trích dẫn hoặc chia sẻ URL.
- Thông tin phải được đọc ngay cả khi popover/dialog không hoạt động.
- Tác vụ có nhiều trường nhập cần xử lý lỗi ở máy chủ.
- Người dùng cần điều hướng trong tài liệu bằng heading và landmark.

Ví dụ:

```html
<p>
  <a href="/dang-ky">Đăng ký qua biểu mẫu đầy đủ</a>.
</p>
```

Một popup có thể làm bước đăng ký nhanh hơn trong môi trường hỗ trợ, nhưng đường `/dang-ky` vẫn là **lựa chọn đầy đủ** nếu popup không hoạt động hoặc không phù hợp với người dùng.

### 16.1. Khi trang riêng chưa đủ

Nếu đường dẫn dẫn đến một trang trống, HTTP lỗi hoặc nội dung **không tương đương**, nó không phải fallback thực sự. Cần kiểm tra cả:

1. Có truy cập được trang đích không?
2. Nội dung có đầy đủ để hoàn thành tác vụ không?
3. Tên trang và heading có rõ không?
4. Form có label, action, method và thông báo lỗi không?
5. Tác vụ bảo mật có giữ cùng yêu cầu xác thực/quyền không?
6. Người dùng có cách quay lại hay tiếp tục không?

**Sự tồn tại của `href` trong mã không chứng minh trang đích hoạt động.**

## 17. Nội dung từ máy chủ, form và bảo mật không bị thay bằng tương tác khai báo

Tương tác khai báo giải quyết **một phần giao diện**, không tự hoàn thành nghiệp vụ.

### 17.1. Biểu mẫu gửi dữ liệu vẫn cần endpoint

```html
<form action="/lien-he" method="post">
  <label for="contact-email">Địa chỉ email</label>
  <input
    id="contact-email"
    name="email"
    type="email"
    autocomplete="email"
    required>

  <button type="submit">Gửi liên hệ</button>
</form>
```

Form có thể gửi yêu cầu dựa trên hành vi HTML chuẩn. Nhưng endpoint `/lien-he` phải được máy chủ triển khai; HTML không tự tạo một email hoặc lưu liên hệ.

Nếu dự định đặt form trong dialog, hãy chắc chắn **phương thức gửi thực tế** đúng mục tiêu. `method="dialog"` là cơ chế đóng dialog, không thay cho gửi POST.

### 17.2. Hộp thoại xác nhận không thay kiểm tra máy chủ

Một giao diện có nút “Xóa” trong dialog không thể tự bảo vệ:

- Quyền xóa dữ liệu.
- Khả năng gửi lặp.
- Yêu cầu xác minh lại.
- Tính hợp lệ của đối tượng đang xóa.
- Bảo vệ chống gửi yêu cầu giả mạo.

Máy chủ vẫn cần kiểm tra những điều đó. Fallback có thể là trang xác nhận riêng, **không phải bỏ xác nhận hoặc xóa không cần kiểm tra**.

### 17.3. Không chèn HTML từ bên ngoài một cách tùy tiện

Nếu nội dung popover được tải động, tránh:

```js
// Không nên chèn chuỗi không tin cậy làm HTML.
container.innerHTML = userProvidedText;
```

Khi chỉ hiển thị văn bản:

```js
container.textContent = userProvidedText;
```

Nếu cần markup phong phú, hệ thống phải kiểm tra nguồn và dùng quy trình xử lý an toàn phù hợp. Tính năng khai báo không tự bảo vệ ứng dụng khỏi XSS hay dữ liệu không tin cậy.

## 18. Phương pháp kiểm thử đầy đủ

Một bài kiểm thử tốt cần có **đường thành công**, **đường thiếu hỗ trợ** và **đường lỗi tài nguyên**.

### 18.1. Ma trận kiểm thử

| Điều kiện | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| Trình duyệt mục tiêu | Mở từng tương tác với cấu hình dùng thật | Mở/đóng, tên và trạng thái đúng |
| Không JavaScript | Tắt JS hoặc chặn script trong môi trường thử | Nội dung gốc, link và form nền vẫn có ích |
| JavaScript ném lỗi | Mô phỏng script lỗi sau khi trang tải | Không mất nội dung thiết yếu; không còn nút vô hiệu |
| Không CSS | Tắt stylesheet tác giả | Heading, thứ tự nội dung và thao tác cơ bản vẫn rõ |
| Ảnh lỗi | Chặn tệp hình minh họa/nút ảnh | Chữ hành động và thông tin cần thiết còn hiện |
| Mạng chậm | Throttling trên DevTools | Nội dung chủ chốt xuất hiện trước khi hiệu ứng hoàn tất |
| Mạng không tải được trang đích | Mô phỏng URL fallback lỗi | Nhận biết phần chức năng còn thiếu, không gọi là thành công |
| Bàn phím | Tab, Shift+Tab, Enter/Space, Escape | Focus hợp lý, mở/đóng và quay lại được |
| Trình đọc màn hình | Dùng tổ hợp trình duyệt–trợ năng mục tiêu | Tên, vai trò, trạng thái và nội dung có nghĩa |
| Zoom lớn | 200%, 400% và màn hình hẹp khi phù hợp | Nội dung không bị che/cắt khiến không thao tác được |
| Tương phản cao | Chế độ tương phản của hệ thống | Không mất focus, nút và thông tin trạng thái |
| Thiết bị cảm ứng | Thử chạm, đóng nội dung nổi, cuộn | Không phụ thuộc hover để đọc nội dung cần thiết |

Không phải sản phẩm nào cũng có thể thử mọi tổ hợp. Hãy ưu tiên theo **người dùng và môi trường thực tế**, lưu lại giới hạn kiểm thử và không tuyên bố “hỗ trợ đầy đủ” khi chỉ mới dùng chuột trên một máy.

### 18.2. Checklist theo từng tính năng

**`details`:**

- `summary` có tên dễ hiểu?
- Nội dung mở đúng, đóng đúng?
- Có thể thao tác bằng bàn phím?
- Nội dung thiết yếu có sẵn ở nơi khác nếu cần?
- Nhóm `name` có bị phụ thuộc hỗ trợ quá mức?

**`dialog`:**

- Có cơ chế mở đáng tin và đường fallback?
- Tiêu đề dialog có được công bố?
- Modal và không modal có được phân biệt?
- Focus có ở nơi hợp lý khi mở/đóng?
- Có nút đóng?
- Nếu có form, phương thức gửi có đúng?
- Nếu dialog lỗi, người dùng vẫn đến được trang thực hiện chức năng?

**`popover`:**

- Nút có trỏ đúng ID?
- Có thể mở và đóng bằng bàn phím?
- `auto`/`manual` có đúng mục đích?
- Nội dung không bị che/cắt ngoài viewport?
- Có dùng popover để chứa thông tin không thể thiếu không?
- Nếu thiếu hỗ trợ, nút nâng cao có bị ẩn và đường đi gốc vẫn có?

### 18.3. Test theo hành vi, không chỉ theo thuộc tính

Một checklist chỉ có:

```text
[✓] Có <dialog>
[✓] Có popovertarget
[✓] Có aria-label
```

chưa chứng minh thành công. Cần ghi:

```text
[✓] Người dùng bàn phím mở được hộp thoại.
[✓] Nội dung được công bố theo tên đúng.
[✓] Người dùng đóng được và focus trở lại hợp lý.
[✓] Không có tính năng hỗ trợ, người dùng vẫn đọc/truy cập cùng nội dung.
[✓] Form thực hiện đúng hành động trên máy chủ.
```

**Kiểm thử theo mục tiêu người dùng** tốt hơn việc chỉ đếm thẻ HTML.

## 19. Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao có vấn đề | Cách xử lý |
| --- | --- | --- |
| Gắn `popovertarget` rồi cho rằng mọi trình duyệt hoạt động | Thuộc tính có thể tồn tại mà hành vi chưa được triển khai | Feature detection kết hợp kiểm thử hành vi và fallback |
| Cất toàn bộ hướng dẫn quan trọng trong popover | Thiếu hỗ trợ sẽ mất thông tin hoặc khó tiếp cận | Đặt thông tin chính trong HTML, thêm liên kết/trang đầy đủ |
| Dùng `<dialog open>` và gọi đó là modal | `open` không tương đương `showModal()` | Chọn cơ chế modal đúng và thử focus |
| Dùng `method="dialog"` để xóa dữ liệu | Nó không tự gửi yêu cầu POST nghiệp vụ | Dùng form/endpoint thực, kiểm tra quyền |
| Dùng `div onclick` thay `button` | Thiếu ngữ nghĩa và hành vi bàn phím mặc định | Dùng `button` hoặc `a href` đúng mục đích |
| Chỉ viết fallback trong `noscript` | Script tải lỗi khi vẫn được bật có thể không hiện `noscript` | Giữ nội dung và link gốc ngoài `noscript` |
| Ẩn nội dung mặc định bằng CSS rồi chờ JS mở | Script lỗi khiến nội dung biến mất vĩnh viễn | Hiển thị nền tảng trước, chỉ ẩn phần đã có đường khác |
| Hiện nút nâng cao trước khi kiểm tra | Nút chết nằm trong chuỗi Tab | Bắt đầu `hidden`, chỉ bật khi tính năng hoạt động |
| Nhầm hỗ trợ selector CSS với hỗ trợ popover | CSS selector và hành vi DOM là hai lớp khác nhau | Thử API và tương tác thực |
| Không có nút đóng | Người dùng không biết cách rời nội dung nổi/modal | Có nút đóng, kiểm tra Escape và focus |
| Phụ thuộc hover để thấy hướng dẫn | Bàn phím và cảm ứng có thể không đọc được | Hiển thị văn bản/nhãn, dùng tương tác có thể kích hoạt |
| Xóa link fallback khi JS khởi động | Lỗi về sau khiến người dùng mất lối thoát | Giữ đường đi gốc hoặc kiểm soát phục hồi đáng tin |
| Dùng nút ảnh không có chữ | Ảnh lỗi khiến hành động khó nhận biết | Thêm nhãn văn bản nhìn thấy |
| Chỉ có link fallback nhưng URL 404 | Không thật sự cung cấp chức năng thay thế | Kiểm tra trang đích và quy trình hoàn tất |
| Tuyên bố “hỗ trợ đầy đủ” từ một lần test chuột | Bỏ sót focus, trợ năng và điều kiện mạng | Thử nhiều phương thức và ghi giới hạn |

## 20. Bài tập thực hành

### Bài 1: Chọn phương án dự phòng

Một trang có ba tương tác:

1. FAQ hỏi “Cần chuẩn bị gì trước khi học?”.
2. Popover chứa **mẹo phụ** về cách nhập email.
3. Dialog là nơi **duy nhất** người dùng đọc điều khoản và bấm đồng ý trước thanh toán.

Với mỗi trường hợp, nêu phương án nền tảng HTML phù hợp, mức độ quan trọng của fallback và cách giữ mục tiêu khi tính năng không hỗ trợ.

### Bài 2: Phân biệt cú pháp và hành vi

Cho:

```html
<button type="button" popovertarget="help">Xem trợ giúp</button>
<div id="help" popover="auto">Nội dung trợ giúp</div>
```

Một lập trình viên nói: “Tôi đã thấy `popovertarget` trong DevTools nên chắc chắn trình duyệt hỗ trợ.” Hãy giải thích vì sao kết luận này chưa đủ và nêu **ba thao tác kiểm thử** cần làm.

### Bài 3: Sửa nút popover không có fallback

Đoạn hiện tại:

```html
<button type="button" popovertarget="instructions">
  Hướng dẫn bắt buộc
</button>
<div id="instructions" popover="auto">
  <p>Người học phải đọc quy tắc nộp bài trước khi gửi.</p>
</div>
```

Viết lại để thông tin bắt buộc **có trong HTML nền tảng**, có liên kết đọc thêm và nút xem nhanh **chỉ được bật khi API tương ứng sẵn có**.

### Bài 4: Khi nào nên dùng `details`?

Hãy viết một `details` với `summary` cho câu hỏi “Nếu tải tài liệu lỗi thì làm gì?”. Thêm nội dung trả lời có liên kết `a href` tới trung tâm hỗ trợ. Nêu cách kiểm tra bằng bàn phím và vì sao không nên đặt mọi quy định quan trọng chỉ trong vùng đóng.

### Bài 5: Sửa dialog bị hiểu sai

Một người viết:

```html
<dialog id="confirm" open>
  <h2>Xác nhận</h2>
  <p>Bạn có muốn xóa bản nháp?</p>
  <form method="dialog">
    <button value="delete">Xóa bản nháp</button>
  </form>
</dialog>
```

Hãy chỉ ra hai hiểu nhầm về `open` và `method="dialog"`. Đề xuất đường thao tác xóa an toàn bằng form và endpoint máy chủ, có fallback trang xác nhận riêng.

### Bài 6: Phân biệt `popover` và modal dialog

Một giao diện có:

1. Mẹo nhập liệu ngắn.
2. Hộp yêu cầu quyết định trước thao tác nguy hiểm.
3. Danh sách thuật ngữ có thể mở/đóng từng mục.

Chọn popover, dialog hoặc details phù hợp. Nêu một hành vi bàn phím/focus cần kiểm tra riêng cho từng loại.

### Bài 7: Tắt JavaScript

Một trang chỉ có `<div id="content"></div>` và script lấy toàn bộ hướng dẫn từ API, còn trong `noscript` có câu “Hãy bật JavaScript”.

Hãy nêu ít nhất **bốn cải tiến** để vẫn cung cấp được nội dung hoặc đường hoàn thành nhiệm vụ khi script không tải hoặc chạy lỗi.

### Bài 8: Viết kiểm tra API

Viết hàm JavaScript trả về `true` khi đối tượng `dialog` được chọn có phương thức `showModal`, và khi `HTMLElement.prototype` có phương thức `showPopover`. Giải thích vì sao kết quả `true` vẫn chưa chứng minh tính năng đạt yêu cầu trợ năng.

### Bài 9: Xem lại một nút “Đóng”

Một popover `manual` có nội dung và nút “Đóng” được dựng bằng:

```html
<div id="close-help" onclick="closeHelp()">Đóng</div>
```

Tại sao đoạn này chưa tốt? Hãy đề xuất một cấu trúc có `button` và cơ chế đóng phù hợp; chỉ bật nút tăng cường khi tính năng hoạt động.

### Bài 10: Tạo kịch bản kiểm thử

Tạo một ma trận kiểm thử gồm **ít nhất sáu điều kiện**: trình duyệt mục tiêu, JS bị tắt, script lỗi, CSS bị chặn, bàn phím và trình đọc màn hình. Với mỗi điều kiện, ghi **kết quả mong đợi cho nội dung, chức năng và focus**.

### Bài 11: Nhận diện fallback giả

Phân tích bốn ví dụ và cho biết cái nào **không đủ**:

1. Một liên kết `a href="/huong-dan"` đến trang hướng dẫn đầy đủ đã triển khai.
2. Một nút popover không hoạt động, nhưng tiêu đề của nút có `title="Mở hướng dẫn"`.
3. Một modal lỗi, ứng dụng bỏ qua xác nhận và thực hiện xóa ngay.
4. Một trang có đoạn văn hướng dẫn cơ bản, popover xem nhanh và link đầy đủ.

Với những ví dụ chưa đủ, nêu cách sửa.

## 21. Đáp án tham khảo

### Đáp án bài 1

1. FAQ: `details`/`summary` và nội dung văn bản; fallback thường có thể là nội dung hiển thị trực tiếp hoặc link đến FAQ đầy đủ.
2. Mẹo phụ: popover có thể là tiện ích; giá trị quan trọng như định dạng email phải có nhãn/hướng dẫn sẵn ngoài popover.
3. Điều khoản và đồng ý: **không nên chỉ ở dialog**; cần tóm tắt luôn hiện và đường đến trang điều khoản đầy đủ, kèm form xác nhận thực tế không bỏ qua kiểm tra máy chủ.

### Đáp án bài 2

Thuộc tính trong DOM không chứng minh trình duyệt thi hành. Cần thử:

- Bấm nút xem nội dung có xuất hiện không.
- Kích hoạt bằng Tab và Enter/Space, thử đóng bằng Escape hoặc điều khiển phù hợp.
- Kiểm tra accessibility tree và đường dự phòng khi không hỗ trợ.

Có thể dùng thêm kiểm tra API `showPopover` và `hidePopover`, nhưng vẫn cần kiểm tra hành vi.

### Đáp án bài 3

```html
<section>
  <h2>Quy tắc nộp bài</h2>
  <p>
    Trước khi nộp, người học cần kiểm tra tên tệp
    và hoàn tất tất cả trường bắt buộc.
  </p>
  <p>
    <a href="/huong-dan-nop-bai">Đọc hướng dẫn đầy đủ</a>.
  </p>

  <button
    id="show-guide"
    type="button"
    popovertarget="guide"
    hidden>
    Xem mẹo nhanh
  </button>

  <div id="guide" popover="auto">
    <p>Kiểm tra tên tệp và các trường trước khi nộp.</p>
  </div>
</section>
```

```js
const button = document.querySelector("#show-guide");
const guide = document.querySelector("#guide");

if (
  button &&
  guide &&
  typeof guide.showPopover === "function" &&
  typeof guide.hidePopover === "function"
) {
  button.hidden = false;
}
```

Nội dung và liên kết gốc không phụ thuộc popover. Khi sản phẩm triển khai, kiểm tra thêm `popovertarget` và thao tác bàn phím trên trình duyệt thực.

### Đáp án bài 4

```html
<details>
  <summary>Nếu tải tài liệu lỗi thì làm gì?</summary>
  <p>
    Hãy kiểm tra kết nối và thử tải lại. Nếu sự cố
    tiếp diễn, hãy
    <a href="/ho-tro">mở trung tâm hỗ trợ</a>.
  </p>
</details>
```

Dùng Tab để tới `summary`, kích hoạt, kiểm tra nội dung và liên kết, rồi đóng. Quy định thật sự thiết yếu nên có tóm tắt ngoài vùng đóng hoặc link rõ để không phụ thuộc hoàn toàn vào tương tác mở.

### Đáp án bài 5

`<dialog open>` là trạng thái mở không modal, không đồng nghĩa modal do `showModal()`. `method="dialog"` thường đóng dialog chứ không tự gửi POST xóa. Cần có endpoint xử lý được bảo vệ, ví dụ:

```html
<form action="/ban-nhap/confirm-delete" method="get">
  <button type="submit">Xem bước xác nhận xóa</button>
</form>
```

Trang `/ban-nhap/confirm-delete` cần cung cấp thông tin và form `POST` xóa thật sau khi kiểm tra quyền/bảo vệ phù hợp. Có thể dùng `a href` đến trang xác nhận thay form GET, và modal là cách tăng cường chứ không thay xác nhận server.

### Đáp án bài 6

1. Mẹo ngắn: popover, thử mở/đóng bằng bàn phím và đảm bảo có nội dung thay thế.
2. Quyết định nguy hiểm: modal dialog nếu cần, kiểm tra focus ban đầu/khi đóng và đường xác nhận an toàn.
3. Thuật ngữ mở/đóng: `details`/`summary`, thử Tab và kích hoạt summary bằng bàn phím.

Không có phần tử nào cho phép bỏ qua nội dung và nhãn rõ ràng.

### Đáp án bài 7

Các cải tiến:

- Render heading, đoạn hướng dẫn và đường dẫn cơ bản bằng HTML ban đầu.
- Đưa URL hoặc biểu mẫu xử lý máy chủ thật vào trang.
- Dùng `details` cho thông tin mở rộng thích hợp, không cần script.
- Đừng xem `noscript` là fallback duy nhất vì script có thể tải lỗi dù scripting vẫn bật.
- Chỉ bật nút mở dialog/popover sau khi tính năng sẵn sàng.
- Khi API dữ liệu lỗi, có thông báo trạng thái và cách đọc nội dung tối thiểu.

### Đáp án bài 8

```js
function hasModalAPI(dialog) {
  return (
    !!dialog &&
    typeof dialog.showModal === "function" &&
    typeof dialog.close === "function"
  );
}

function hasPopoverAPI() {
  return (
    typeof HTMLElement !== "undefined" &&
    typeof HTMLElement.prototype.showPopover === "function"
  );
}
```

Đây chỉ là phép kiểm tra API. Cần thử focus, mở/đóng, nội dung được công bố và fallback trên môi trường thực.

### Đáp án bài 9

`div onclick` không có hành vi nút chuẩn; khó nhận focus và kích hoạt bằng bàn phím. Nên dùng:

```html
<button
  type="button"
  id="close-help-button"
  hidden>
  Đóng trợ giúp
</button>
```

```js
const closeButton = document.querySelector("#close-help-button");
const help = document.querySelector("#help-popover");

if (
  closeButton &&
  help &&
  typeof help.hidePopover === "function"
) {
  closeButton.addEventListener("click", () => {
    help.hidePopover();
  });
  closeButton.hidden = false;
}
```

Trong triển khai thật, nút này phải nằm trong hoặc có quan hệ rõ với popover `id="help-popover"`, và còn cần **cách mở** popover được kiểm tra. Nếu tính năng không hỗ trợ, nội dung gốc vẫn có link/trang thay thế.

### Đáp án bài 10

| Điều kiện | Kết quả mong đợi |
| --- | --- |
| Trình duyệt mục tiêu | Thành phần mở/đóng được, nội dung và tên đúng |
| JavaScript bị tắt | Đoạn văn, liên kết và form nền vẫn dùng được |
| Script tải hoặc chạy lỗi | Không mất nội dung thiết yếu, không có nút nâng cao vô dụng |
| CSS bị chặn | Thứ tự tài liệu dễ đọc, liên kết và điều khiển vẫn nhận ra |
| Bàn phím | Tab, Enter/Space, Escape và nút Đóng có hành vi phù hợp |
| Trình đọc màn hình | Tên, vai trò, trạng thái mở/đóng và nội dung được công bố |
| Màn hình hẹp | Nội dung nổi không che nút đóng, cuộn đọc được |
| Mất API hoặc URL đích | Có trạng thái lỗi trung thực; không giả vờ nhiệm vụ đã hoàn tất |

### Đáp án bài 11

1. Có thể là fallback tốt **nếu trang đích thật sự hoạt động và có nội dung tương đương**.
2. Chưa đủ: `title` không làm nút popover hỗ trợ hành vi. Cần nội dung/link gốc và kiểm tra trước khi bật nút.
3. Không chấp nhận: không được bỏ qua bước xác nhận an toàn. Phải có trang xác nhận hoặc luồng máy chủ tương đương.
4. Thường phù hợp: thông tin chính có sẵn, popover là tiện ích, liên kết dẫn đến tài liệu đầy đủ; vẫn cần kiểm tra URL và khả năng sử dụng.

## 22. Checklist trước khi xuất bản

1. **Mục tiêu:** người dùng cần đọc thông tin, mở nội dung phụ hay thực hiện giao dịch?
2. **Phần tử:** `details`, `dialog`, `popover`, `button` và `a` đã được chọn đúng mục đích?
3. **HTML nền:** nội dung quan trọng có sẵn trước khi script chạy?
4. **Đường fallback:** nếu tính năng không hỗ trợ, có thể đọc hoặc hoàn thành tác vụ bằng cách khác?
5. **Cú pháp so với hành vi:** có kiểm tra mở/đóng thật, không chỉ nhìn thuộc tính trong DOM?
6. **Feature detection:** có kiểm tra API cần dùng và ghi nhận giới hạn của phép kiểm tra?
7. **Không nút chết:** điều khiển nâng cao chỉ hiện khi tính năng đã sẵn sàng?
8. **Liên kết thật:** `href` có dẫn đến tài nguyên đầy đủ và đang hoạt động?
9. **Ngữ nghĩa:** điều khiển có tên, vai trò và trạng thái đúng trong accessibility tree?
10. **Bàn phím:** có dùng Tab, Enter/Space và cách đóng phù hợp mà không cần chuột?
11. **Focus:** khi modal mở/đóng, focus có ở nơi có nghĩa và không bị mắc kẹt?
12. **Chế độ:** đã phân biệt dialog modal với không modal, popover `auto` với `manual`?
13. **Đóng:** có nút đóng rõ ràng và không phụ thuộc duy nhất vào hover/Escape?
14. **Nội dung dự phòng:** thông tin bắt buộc không chỉ được cất trong popover hoặc dialog?
15. **JavaScript:** đã thử cả JS bị tắt lẫn trường hợp script chạy lỗi?
16. **`noscript`:** có tránh dùng nó làm phương án duy nhất cho lỗi script?
17. **CSS/ảnh:** khi tài nguyên trình bày bị lỗi, nội dung và hành động vẫn nhận biết được?
18. **Mạng:** khi API hoặc trang đích lỗi, thông báo có trung thực và có lối phục hồi?
19. **Form:** hành động gửi và kiểm tra nghiệp vụ vẫn do endpoint máy chủ thực hiện?
20. **Bảo mật:** fallback có giữ quyền, xác thực và xác nhận an toàn?
21. **Tương thích:** đã thử trên các trình duyệt và công nghệ hỗ trợ mà sản phẩm thực sự phục vụ?
22. **Di động/zoom:** nội dung nổi có thể đọc/đóng ở viewport nhỏ, không bị cắt?
23. **Nội dung cập nhật:** thông báo động có tần suất và mức ưu tiên hợp lý?
24. **Tài liệu hóa:** đã ghi điều gì được hỗ trợ, điều gì chưa hỗ trợ và dự phòng tương ứng?

## 23. Tài liệu tham khảo để tự kiểm tra

- **WHATWG HTML Living Standard:** https://html.spec.whatwg.org/multipage/
- **MDN — `<details>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details
- **MDN — `<dialog>`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog
- **MDN — Popover API:** https://developer.mozilla.org/en-US/docs/Web/API/Popover_API
- **MDN — `popovertarget`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button#popovertarget
- **MDN — `command` và `commandfor`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button
- **W3C WAI — Web Content Accessibility Guidelines 2.2:** https://www.w3.org/TR/WCAG22/

Tài liệu tham khảo là nơi đối chiếu cú pháp và mức hỗ trợ. Do khả năng triển khai thay đổi theo trình duyệt và hệ điều hành, hãy kết hợp tra cứu với kiểm thử thực tế trước khi quyết định một thành phần đủ tin cậy cho đường đi quan trọng của sản phẩm.

**Ghi nhớ:** Tương tác khai báo giúp trình duyệt đảm nhiệm nhiều hành vi mà trước đây người phát triển phải tự lập trình. Nhưng **một cú pháp hợp lệ chưa bảo đảm tương tác hoạt động hoặc dễ tiếp cận**. Hãy giữ nội dung và đường thao tác cốt lõi trong HTML, kiểm tra tính năng và hành vi trên môi trường mục tiêu, chỉ bật lớp tăng cường khi sẵn sàng, rồi xác minh bằng bàn phím và công nghệ hỗ trợ. Khi một tính năng hoặc tài nguyên gặp lỗi, người dùng vẫn phải có cách **hiểu thông tin và hoàn thành nhiệm vụ**, chứ không chỉ nhìn thấy một giao diện từng hoạt động trong điều kiện lý tưởng.
