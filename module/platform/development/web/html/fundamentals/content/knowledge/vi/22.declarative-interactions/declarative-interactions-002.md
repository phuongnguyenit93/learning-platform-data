# Thiết kế `summary` có tên rõ ràng và thao tác bàn phím tự nhiên

Trong chương **Tương tác khai báo** của **WEB_HTML**, HTML cung cấp một cách **mở hoặc thu gọn nội dung mà không cần JavaScript**: đặt phần nội dung trong `<details>` và tạo nhãn điều khiển bằng `<summary>`. Khi người dùng kích hoạt summary, trình duyệt tự quản lý trạng thái mở/đóng, biểu tượng chỉ báo mặc định và cách tương tác cơ bản bằng bàn phím.

Tuy nhiên, chỉ dùng đúng tên thẻ chưa đủ để có trải nghiệm tốt. Một summary ghi “Xem thêm” xuất hiện mười lần trên trang vẫn gây khó hiểu, nhất là khi người dùng công nghệ hỗ trợ duyệt qua các điều khiển. Một summary được tô giống nút nhưng mất focus, hoặc yêu cầu nhấn chuột vào một biểu tượng tự vẽ, cũng khiến chức năng khó dùng. Bài học này tập trung vào **tên summary có ý nghĩa, ngữ nghĩa khai báo của HTML, hành vi bàn phím tự nhiên và kiểm thử khi trình duyệt tải chậm hoặc gặp lỗi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `<details>` và `<summary>` trong mẫu **disclosure** (hiện/ẩn thông tin bổ sung).
- Viết một summary **ngắn, cụ thể và hiểu được ngay cả khi tách khỏi ngữ cảnh**.
- Xác định vị trí hợp lệ của summary trong details và tránh các phần tử tương tác lồng ghép gây xung đột.
- Sử dụng thao tác `Tab`, `Shift+Tab`, `Enter` và `Space` để kiểm tra mở/đóng không cần chuột.
- Phân biệt thuộc tính Boolean `open`, thuộc tính DOM `details.open` và sự kiện `toggle`.
- Dùng CSS để thể hiện trạng thái và focus mà **không làm mất khả năng nhận biết điều khiển**.
- Kiểm tra tên truy cập, trạng thái mở/đóng, khả năng phục hồi và nội dung trên các thiết bị khác nhau.
- Nhận diện lúc nào **không nên** đặt nội dung vào disclosure.

## 2. Cấu trúc cơ bản của `<details>` và `<summary>`

Một ví dụ tối giản:

```html
<details>
  <summary>Cách kiểm tra cấu trúc HTML của trang</summary>
  <p>
    Mở Developer Tools, chọn bảng Elements và quan sát
    các phần tử trong cây DOM.
  </p>
</details>
```

Trong đoạn mã:

1. `<details>` là **vùng nội dung có trạng thái mở/đóng**.
2. `<summary>` là **phần điều khiển nhìn thấy được** và đặt tên cho nội dung sẽ hiện ra.
3. Đoạn `<p>` là **phần nội dung bổ sung**, thường chỉ hiển thị khi details được mở.
4. Trình duyệt tự thực hiện việc chuyển trạng thái khi người dùng kích hoạt summary.
5. Nếu CSS hoặc JavaScript không tải, cơ chế disclosure native vẫn có thể hoạt động trong trình duyệt hỗ trợ HTML hiện đại.

Đây là mẫu **tương tác khai báo**: mã HTML diễn đạt ý định và trình duyệt thực thi hành vi. Không cần viết một nút tự tạo, tự đặt `aria-expanded`, tự ẩn/hiện nội dung hay tự lắng nghe mọi phím bấm chỉ để có chức năng cơ bản.

### 2.1. Cấu trúc hợp lý

```text
details
├── summary           Nhãn/điều khiển mở hoặc thu gọn
└── Nội dung          Đoạn văn, danh sách, ví dụ, liên kết...
```

Một `<summary>` nên là **phần tử con summary đầu tiên** của `<details>`. Tránh viết các phần tử tùy ý đứng trước summary hoặc tạo nhiều summary cho cùng một details rồi nghĩ rằng mỗi summary sẽ mở một phần nội dung riêng.

Ví dụ chưa phù hợp:

```html
<!-- Tránh: có nội dung khác đặt trước summary và nhiều summary -->
<details>
  <p>Thông tin sơ bộ</p>
  <summary>Hướng dẫn thứ nhất</summary>
  <summary>Hướng dẫn thứ hai</summary>
  <p>Nội dung hướng dẫn.</p>
</details>
```

Cách sửa:

```html
<details>
  <summary>Hướng dẫn kiểm tra DOM</summary>
  <p>Thông tin sơ bộ về bài thực hành.</p>
  <ol>
    <li>Mở Developer Tools.</li>
    <li>Chọn phần tử cần kiểm tra.</li>
    <li>Đọc cấu trúc DOM trong Elements.</li>
  </ol>
</details>
```

Nếu thực sự có **hai hướng dẫn độc lập**, hãy tạo hai cặp details/summary riêng thay vì đặt hai summary trong một details.

### 2.2. Không bỏ summary

```html
<!-- Thiếu nhãn chủ động rõ nghĩa -->
<details>
  <p>Cách bật chế độ kiểm tra HTML...</p>
</details>
```

Khi không có summary, trình duyệt có thể tạo một nhãn mặc định do user agent quyết định. Người dùng sẽ không biết chủ đề là gì nếu nhãn chung chung hoặc bản địa hóa không khớp. **Luôn viết summary riêng có nội dung cụ thể** để người dùng có lý do rõ ràng trước khi mở.

## 3. Summary là tên của điều khiển, không phải phần trang trí

Một summary có hai nhiệm vụ đồng thời:

- **Diễn đạt nội dung sẽ xuất hiện** khi mở.
- Cung cấp **tên có thể truy cập** để người dùng bàn phím, trình đọc màn hình hoặc các công cụ điều khiển khác nhận diện đúng disclosure.

Ví dụ dễ hiểu:

```html
<details>
  <summary>Những loại tệp nào được phép tải lên?</summary>
  <p>Bạn có thể tải lên ảnh PNG, JPEG hoặc tệp PDF.</p>
</details>
```
```html
<!-- Kém rõ nghĩa: người dùng không biết mở ra sẽ đọc gì -->
<details>
  <summary>Xem thêm</summary>
  <p>Bạn có thể tải lên ảnh PNG, JPEG hoặc tệp PDF.</p>
</details>
```

Cụm **“Xem thêm”** không cho biết **thêm về điều gì**. Nếu trang có nhiều disclosure tên giống nhau, người sử dụng trình đọc màn hình có thể phải mở từng mục để phân biệt.

### 3.1. Mẫu đặt tên summary

Một số mẫu thường hiệu quả:

- **Câu hỏi cụ thể:** “Làm sao khôi phục mật khẩu tài khoản học tập?”
- **Chủ đề rõ ràng:** “Điều kiện nộp bài thực hành HTML”.
- **Hành động + đối tượng:** “Xem ví dụ sử dụng `<fieldset>` và `<legend>`”.
- **Đối tượng + loại thông tin:** “Chi tiết các mức phí của khóa học cơ bản”.

Hãy để tên trả lời câu hỏi: **“Nếu chỉ đọc dòng summary, người dùng có biết nội dung này là gì không?”**

### 3.2. Bảng so sánh tên chưa tốt và tên tốt hơn

| Tình huống | Tên chưa tốt | Tên rõ nghĩa hơn |
|---|---|---|
| Mục hỏi đáp về thời hạn | “Xem thêm” | “Hạn cuối nộp bài thực hành là khi nào?” |
| Hướng dẫn bàn phím | “Hướng dẫn” | “Cách dùng bàn phím để mở và đóng mục này” |
| Ví dụ code | “Mã” | “Ví dụ HTML tạo bảng dữ liệu có tiêu đề” |
| Chính sách hoàn tiền | “Thông tin” | “Điều kiện hoàn phí khóa học” |
| Đáp án bài học | “Đáp án” | “Gợi ý đáp án bài tập 2: Gắn nhãn cho ô email” |
| Mô tả biểu đồ | “Chi tiết” | “Chi tiết số lượt hoàn thành bài học theo tháng” |

Người dùng có thể hiểu nhãn theo **ngữ cảnh gần đó**, nhưng tên càng cụ thể thì càng dễ sử dụng khi duyệt riêng danh sách các điều khiển. Không cần viết cả đoạn văn dài trong summary: tên ngắn gọn, đủ phân biệt sẽ tốt hơn một nhãn rất dài và chứa nhiều quy tắc.

### 3.3. Nội dung summary cần là văn bản thật

```html
<details>
  <summary>Giải thích thuộc tính alt cho ảnh trang trí</summary>
  <p>
    Với ảnh hoàn toàn trang trí, có thể dùng alt rỗng
    để công nghệ hỗ trợ bỏ qua ảnh trong ngữ cảnh phù hợp.
  </p>
</details>
```

Không dựng **tên duy nhất** bằng một biểu tượng, ảnh không có thay thế văn bản hoặc ký tự lạ:

```html
<!-- Kém rõ: chỉ một ký hiệu không nói nội dung sẽ mở -->
<details>
  <summary>+</summary>
  <p>Thông tin về điều kiện đăng ký.</p>
</details>
```

Dấu `+` có thể là biểu tượng trang trí, nhưng người dùng không biết “mở cái gì?”. Nếu muốn thêm biểu tượng, hãy **giữ văn bản có nghĩa** trong summary; xem phần CSS.

### 3.4. Không tạo tên truy cập mâu thuẫn

```html
<!-- Không nên: nội dung nhìn thấy và tên ARIA mâu thuẫn -->
<details>
  <summary aria-label="Thông tin hoàn phí">
    Hướng dẫn làm bài tập
  </summary>
  <p>Đây là hướng dẫn về bài tập.</p>
</details>
```

Thuộc tính ARIA đặt tên có thể thay đổi tên truy cập mà trình đọc màn hình công bố, khiến người nhìn thấy và người dùng công nghệ hỗ trợ nhận hai tên khác nhau. Với summary có **chữ hiển thị rõ ràng**, thường không cần thêm `aria-label` hoặc `aria-labelledby` để đặt lại tên.

Dùng **chính văn bản của summary** làm nhãn; khi phải thêm ARIA vì một yêu cầu thật sự, kiểm tra tên cuối cùng trong Accessibility Tree và đảm bảo thống nhất với chữ người dùng nhìn thấy.

## 4. Thao tác bàn phím tự nhiên

Trong trình duyệt hỗ trợ HTML hiện đại, `<summary>` native là thành phần có thể được focus và kích hoạt bằng bàn phím.

| Thao tác | Mục đích | Kỳ vọng kiểm thử |
|---|---|---|
| `Tab` | Di chuyển đến summary trong thứ tự điều hướng. | Focus đến đúng summary, có dấu hiệu nhìn thấy. |
| `Shift+Tab` | Đi ngược qua các điểm focus. | Có thể trở về điều khiển trước đó, không kẹt. |
| `Enter` | Kích hoạt summary đang focus. | Details chuyển giữa mở và đóng. |
| `Space` | Kích hoạt summary đang focus. | Details chuyển giữa mở và đóng trong môi trường hỗ trợ hành vi native. |
| `Tab` khi details mở | Đi vào liên kết/nút/điều khiển có thể focus trong nội dung. | Thứ tự phù hợp với DOM, không mất focus. |
| `Tab` khi details đóng | Bỏ qua các điều khiển nằm trong phần nội dung đang đóng. | Không focus vào nội dung chưa hiển thị. |

**Quan trọng:** hành vi phím cụ thể và cách công nghệ hỗ trợ thông báo trạng thái có thể khác theo trình duyệt, hệ điều hành và chế độ của trình đọc màn hình. Hãy kiểm tra trên môi trường sử dụng thật, không viết lại logic phím chỉ vì một cách công bố khác với môi trường khác.

### 4.1. Ví dụ có liên kết trong phần nội dung mở rộng

```html
<p>Hãy đọc hướng dẫn cho bài thực hành HTML.</p>

<details>
  <summary>Cách chuẩn bị trước khi thực hành biểu mẫu HTML</summary>
  <ol>
    <li>Tạo tài liệu HTML có doctype và phần tử main.</li>
    <li>Gắn label cho từng điều khiển.</li>
    <li>Kiểm tra form bằng bàn phím trước khi gửi.</li>
  </ol>
  <p>
    <a href="/huong-dan/bieu-mau">
      Đọc hướng dẫn biểu mẫu đầy đủ
    </a>
  </p>
</details>
```

Quy trình kiểm tra:

1. Nhấn `Tab` đến summary.
2. Nhấn `Enter` để mở.
3. Nhấn `Tab`: con trỏ focus có thể đi vào liên kết **“Đọc hướng dẫn biểu mẫu đầy đủ”**.
4. Dùng `Shift+Tab` quay về summary.
5. Nhấn `Space` để đóng.
6. Nhấn `Tab` tiếp: liên kết bên trong phần đóng **không nằm trong hành trình focus thông thường**.

Liên kết `/huong-dan/bieu-mau` chỉ minh họa; website thật phải triển khai URL này để người dùng nhận được hướng dẫn.

### 4.2. Đừng chặn hành vi bàn phím mặc định

Một cách làm rườm rà và dễ lỗi:

```js
// Không cần cho details/summary native:
summary.addEventListener("keydown", event => {
  if (event.key === "Enter" || event.key === " ") {
    // Tự đổi aria-expanded, display, focus, v.v.
  }
});
```

Nếu vẫn để trình duyệt thực hiện hành vi mặc định **và** tự đổi trạng thái trong handler, một lần nhấn phím có thể gây **mở rồi đóng lại**, hoặc làm trạng thái DOM và ARIA lệch nhau. Trình duyệt đã quản lý toggling của `<summary>`.

Chỉ viết JavaScript nếu ứng dụng có hành vi bổ sung thực sự cần thiết. Khi đó, **đừng chặn sự kiện bàn phím hoặc click native một cách vô cớ**.

### 4.3. Không thêm `tabindex="0"` máy móc

`<summary>` native thường đã tham gia thứ tự focus. Việc thêm `tabindex="0"` để “sửa” chỉ là dư thừa trong các tình huống thông thường. Tránh `tabindex="-1"` trên summary quan trọng, vì có thể khiến nó không còn truy cập được bằng Tab.

Nếu ứng dụng tự sửa focus bằng JavaScript, cần kiểm tra thứ tự sau khi đóng phần đang mở. Đừng dùng giá trị `tabindex` dương để sắp thứ tự các summary vì nó có thể làm thứ tự Tab khác thứ tự đọc trên trang.

## 5. Trạng thái mở/đóng qua `open`

Một details **mặc định đóng** nếu không có `open`. Đặt thuộc tính `open` lên details để **hiển thị nội dung từ đầu**.

```html
<!-- Mặc định đóng -->
<details>
  <summary>Cách mở Developer Tools</summary>
  <p>Dùng menu công cụ của trình duyệt để mở Developer Tools.</p>
</details>

<!-- Mặc định mở -->
<details open>
  <summary>Những điều cần lưu ý trước khi gửi biểu mẫu</summary>
  <p>Kiểm tra dữ liệu đã nhập và tránh gửi thông tin nhạy cảm.</p>
</details>
```

`open` là **thuộc tính Boolean**. **Sự hiện diện** mới là điều quan trọng:

```html
<!-- Cả hai đều ở trạng thái mở -->
<details open>
  <summary>Ví dụ A</summary>
  <p>Nội dung A</p>
</details>

<details open="false">
  <summary>Ví dụ B</summary>
  <p>Nội dung B</p>
</details>
```

Không dùng `open="false"` để đóng; vì `open` vẫn tồn tại. Để tạo trạng thái đóng, **bỏ thuộc tính `open`** khỏi markup.

### 5.1. Đọc và thay đổi bằng DOM

```html
<details id="huong-dan-dom">
  <summary>Ví dụ JavaScript đọc trạng thái details</summary>
  <p>Nội dung được trình duyệt hiện/ẩn theo open.</p>
</details>
```
```js
const details = document.getElementById("huong-dan-dom");

console.log(details.open); // false ban đầu

details.open = true;       // Mở bằng API DOM
console.log(details.open); // true

details.open = false;      // Đóng bằng API DOM
```

Trình duyệt có thể cập nhật thuộc tính `open` trong DOM khi trạng thái đổi. Vì vậy **View Source** (mã HTML gốc) và **Elements** (DOM hiện tại) có thể thể hiện khác nhau sau khi người dùng đã thao tác.

Trong ứng dụng thông thường, người dùng **không cần JavaScript để mở/đóng**; đoạn trên chỉ minh họa cách kiểm tra trạng thái hoặc tích hợp với chức năng riêng.

### 5.2. Sự kiện `toggle` là để quan sát, không phải tạo hành vi cốt lõi

```js
const details = document.getElementById("huong-dan-dom");

details.addEventListener("toggle", () => {
  console.log(
    "Trạng thái details:",
    details.open ? "đang mở" : "đang đóng"
  );
});
```

Sự kiện `toggle` được phát khi trạng thái mở/đóng thay đổi. Nó có thể dùng để cập nhật thông tin phụ hoặc quan sát tương tác. **Không cần gọi `preventDefault()` và tự ẩn/hiện nội dung** để triển khai disclosure.

Nếu nhiều thay đổi trạng thái xảy ra liên tiếp trước khi sự kiện được xử lý, trình duyệt có thể gộp các lần thông báo; đừng dùng số lần `toggle` như một bộ đếm chính xác mọi thao tác của người dùng.

### 5.3. Trạng thái mở và tên điều khiển là hai khái niệm khác nhau

Một summary như “Cách kiểm tra nhãn của ô nhập” không cần đổi thành “Đóng cách kiểm tra nhãn…” khi mở. Trình duyệt và công nghệ hỗ trợ có thể công bố **trạng thái expanded/collapsed** riêng, còn tên điều khiển vẫn mô tả **chủ đề đang kiểm soát**. Việc tự sửa văn bản liên tục đôi khi tạo trải nghiệm khó theo dõi.

Không tự thêm `aria-expanded` vào summary chỉ để lặp lại trạng thái native. Nếu viết sai logic cập nhật, nó còn có thể công bố trạng thái mâu thuẫn. Hãy kiểm tra Accessibility Tree trước khi can thiệp.

## 6. Trình bày summary mà không làm mất khả năng nhận biết

Trình duyệt thường hiển thị một **dấu chỉ báo** trước summary cho biết đây là nội dung có thể mở/đóng. Dấu chỉ báo và cách trình bày mặc định giúp người dùng đoán được rằng summary là một điều khiển.

### 6.1. CSS nhẹ, giữ marker và focus

```html
<details class="faq">
  <summary>Hạn cuối nộp bài thực hành HTML là khi nào?</summary>
  <p>
    Hạn nộp được hiển thị trong trang bài tập.
    Hãy kiểm tra thời gian thực tế trước khi gửi.
  </p>
</details>
```
```css
.faq {
  border: 1px solid #8b95a5;
  border-radius: 0.5rem;
  padding: 0.75rem 1rem;
  max-width: 42rem;
}

.faq > summary {
  cursor: pointer;
  font-weight: 600;
}

.faq > summary:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 4px;
}

.faq[open] > summary {
  margin-bottom: 0.75rem;
}
```

Những quy tắc này thay đổi viền, khoảng cách và chữ, **không thay cấu trúc DOM, trạng thái native hay thứ tự Tab**. Dấu chỉ báo mặc định được giữ lại. Nếu CSS không tải, summary và nội dung vẫn được trình duyệt xử lý theo HTML.

### 6.2. Nếu đổi marker, đừng xóa tín hiệu mở/đóng

Có thể tùy chỉnh hình thức marker trong một số trình duyệt, nhưng khả năng hỗ trợ CSS cho marker và cách hiển thị summary khác nhau giữa môi trường.

Các lỗi thường gặp:

- Ẩn marker mặc định bằng `list-style: none` mà **không có chỉ báo rõ ràng thay thế**.
- Dùng một biểu tượng `+` không đổi khi mở, khiến trạng thái khó đoán.
- Dùng `display: none` cho summary để chỉ còn vùng click bí mật.
- Tạo marker bằng một ảnh bên ngoài rồi không có dự phòng khi ảnh chưa tải.
- Dùng `outline: none` mà không thay bằng chỉ báo focus rõ ràng.

Nếu muốn làm đẹp, hãy kiểm thử trong trình duyệt thật, ở mức zoom cao, với thiết lập giảm chuyển động nếu có hoạt ảnh, và khi tắt CSS. Mục tiêu là **điều khiển vẫn nhận biết được ngay cả khi kiểu trang trí không hoạt động**.

### 6.3. Không chỉ dùng màu để thể hiện trạng thái

```css
.faq[open] {
  background: #f4f7fb;
}
```

Màu nền có thể hỗ trợ phân biệt khi mở, nhưng không đủ cho mọi người dùng. Trạng thái thực phải đến từ HTML native, được trình duyệt quản lý và có thể kiểm tra bằng DOM/Accessibility Tree. Không cần tạo hai nhãn chỉ khác màu “đã mở/chưa mở” mà thiếu thông tin khác.

## 7. Không lồng điều khiển tương tác trong `<summary>`

Summary **đã là điều khiển mở/đóng**. Đặt thêm một nút, liên kết hoặc ô nhập bên trong nó dễ tạo ra hành vi mơ hồ: nhấn liên kết thì điều hướng hay mở details, phím Enter kích hoạt thành phần nào, focus đi theo thứ tự nào?

Ví dụ nên tránh:

```html
<details>
  <summary>
    Thông tin khóa học
    <button type="button">Đăng ký</button>
  </summary>
  <p>Khóa học có sáu buổi học.</p>
</details>
```

Cách sửa là **đặt nút trong nội dung mở rộng**, hoặc ngoài details nếu hành động phải luôn sẵn sàng:

```html
<details>
  <summary>Thông tin khóa học HTML cơ bản</summary>
  <p>Khóa học có sáu buổi học.</p>
  <p>
    <a href="/khoa-hoc/html-co-ban/dang-ky">
      Mở trang đăng ký khóa học HTML cơ bản
    </a>
  </p>
</details>
```

Trong ví dụ này, summary chỉ điều khiển mở/đóng; liên kết nằm trong nội dung đã mở và có mục đích **điều hướng**. URL là minh họa, không phải endpoint có sẵn.

Nếu cần một liên kết “Đăng ký” luôn hiện, hãy đặt nó **ngoài details**, bên cạnh một summary chỉ hiển thị/ẩn thông tin. Không dùng một liên kết `href="#"` để giả làm nút mở nội dung, hoặc một nút JavaScript để thay summary nếu `<details>` đã đáp ứng yêu cầu.

### 7.1. Nội dung bên trong details có thể tương tác

Bên trong vùng mở rộng (ngoài summary), HTML có thể có:

- Danh sách hướng dẫn.
- Liên kết sang bài liên quan.
- Bảng dữ liệu với `<caption>` và `<th>`.
- Hình minh họa có `alt` thích hợp.
- Một biểu mẫu ngắn với `<label>`, `<input>` và nút submit.

Nhưng **đừng ẩn các điều khiển quan trọng vào disclosure mà không có lý do**. Ví dụ ô xác nhận điều khoản bắt buộc trước khi mua hàng nên có thể tìm được rõ ràng trong luồng chính, thay vì bị giấu trong một mục “Chi tiết” không ai biết cần mở.

### 7.2. Có nên lồng `<details>` trong `<details>`?

HTML cho phép những cấu trúc nhiều tầng trong nội dung mở rộng, nhưng **lồng nhiều lớp disclosure thường khó nhận biết**. Người dùng có thể phải mở mục cha, rồi mục con, rồi mới tìm được thông tin quan trọng. Chỉ lồng khi cấu trúc có ý nghĩa rõ và kiểm tra bàn phím, trình đọc màn hình, thứ tự đọc cũng như khả năng tìm thông tin.

Đối với FAQ ngắn, **một cấp details** với các câu hỏi độc lập thường dễ sử dụng hơn.

## 8. Khi nào nên dùng và không nên dùng disclosure?

| Trường hợp | Dùng `<details>`/`<summary>`? | Lý do |
|---|---|---|
| FAQ có câu hỏi và câu trả lời độc lập | **Phù hợp**. | Summary là câu hỏi cụ thể; mở ra đọc lời giải. |
| Giải thích nâng cao cho đoạn nội dung cơ bản | **Phù hợp**. | Người mới đọc phần chính, người cần sâu hơn có thể mở. |
| Xem ví dụ mã bổ sung | **Phù hợp** khi không phải điều kiện bắt buộc để hoàn thành bài. | Giữ trang gọn mà vẫn cung cấp chi tiết. |
| Gợi ý đáp án bài tập | **Có thể phù hợp**. | Người học tự làm trước rồi mở để đối chiếu. |
| Thông báo lỗi bắt buộc sửa trước khi gửi form | **Không nên ẩn**. | Người dùng cần nhận biết lỗi ngay, không phải tự tìm disclosure. |
| Điều khoản quan trọng hoặc giá cuối cùng của giao dịch | **Không nên giấu**. | Thông tin quyết định phải dễ tiếp cận trước khi xác nhận. |
| Hộp thoại yêu cầu xác nhận một hành động | **Không thay thế dialog**. | Disclosure không cung cấp cơ chế hộp thoại modal, focus management của dialog. |
| Danh sách điều hướng toàn trang | **Cân nhắc thận trọng**. | Đóng/mở nội dung không đồng nghĩa cơ chế menu/điều hướng đầy đủ. |
| Tự động cập nhật trạng thái “đang gửi/đã lưu” | **Không phải lựa chọn chính**. | Nên dùng thông báo trạng thái phù hợp, không ẩn kết quả bên dưới mục người dùng phải tự mở. |

**Nguyên tắc ưu tiên:** nội dung cốt lõi của tác vụ phải dễ nhìn thấy, hiểu được và tương tác được. Disclosure phù hợp nhất với **thông tin bổ sung hoặc chi tiết mà người dùng chủ động quyết định xem**.

## 9. Nhiều disclosure trên một trang

### 9.1. FAQ độc lập

```html
<section aria-labelledby="faq-title">
  <h2 id="faq-title">Câu hỏi thường gặp về bài học HTML</h2>

  <details>
    <summary>Tại sao phần tử img cần văn bản alt?</summary>
    <p>
      Alt cung cấp phương án văn bản cho nội dung ảnh
      khi ảnh không hiển thị hoặc khi dùng công nghệ hỗ trợ,
      tùy mục đích của ảnh.
    </p>
  </details>

  <details>
    <summary>Khi nào nên dùng button thay cho a?</summary>
    <p>
      Dùng a có href để điều hướng đến URL hoặc fragment;
      dùng button cho hành động như gửi form hoặc mở giao diện.
    </p>
  </details>

  <details>
    <summary>Làm sao liên kết label với một ô nhập?</summary>
    <p>
      Dùng for trên label trùng với id duy nhất của điều khiển,
      hoặc đặt điều khiển phù hợp bên trong label.
    </p>
  </details>
</section>
```

Mỗi summary là một câu hỏi khác nhau, nên người dùng có thể phân biệt chúng ngay cả khi duyệt qua danh sách điều khiển. Các details ở ví dụ này **độc lập**: mở câu 1 không bắt buộc đóng câu 2. Điều đó thường hữu ích khi người đọc muốn so sánh hai câu trả lời.

### 9.2. Chỉ một mục mở ở cùng thời điểm với `name` khi phù hợp

HTML hiện đại hỗ trợ nhóm details có cùng thuộc tính `name` để tạo kiểu **accordion loại trừ nhau**: khi một mục trong nhóm được mở, mục còn mở khác trong cùng nhóm sẽ bị đóng theo cơ chế của trình duyệt.

```html
<section aria-labelledby="faq-nhom">
  <h2 id="faq-nhom">Thao tác trong trình duyệt</h2>

  <details name="faq-thao-tac">
    <summary>Cách xem mã HTML gốc</summary>
    <p>Mở chức năng View Page Source trong trình duyệt.</p>
  </details>

  <details name="faq-thao-tac">
    <summary>Cách xem cây DOM hiện tại</summary>
    <p>Mở Developer Tools và chọn Elements.</p>
  </details>

  <details name="faq-thao-tac">
    <summary>Cách kiểm tra tên truy cập</summary>
    <p>Chọn phần tử và mở bảng Accessibility nếu có.</p>
  </details>
</section>
```

Những lưu ý quan trọng:

- `name` của details **khác** `name` của trường biểu mẫu; ở đây nó được dùng để nhóm các disclosure có hành vi loại trừ nhau.
- Các details cùng tên có thể nằm ở những vị trí khác nhau trong cùng cây DOM; để tránh nhóm ngoài ý muốn, chọn tên nhóm có ý nghĩa và đủ phân biệt.
- **Kiểm tra hỗ trợ của các trình duyệt mục tiêu**. Nếu môi trường không hỗ trợ hành vi nhóm, các disclosure vẫn có thể hoạt động độc lập thay vì tự đóng mục khác.
- Người dùng có thể muốn so sánh hai phần nội dung cùng lúc; nếu vậy, **đừng dùng accordion loại trừ nhau** chỉ vì muốn trang gọn.
- Khi một mục tự đóng do mở mục khác, hãy kiểm tra focus và tính liên tục của việc đọc.

Không cần tự viết JavaScript quản lý `aria-expanded`, ẩn/hiện và phím Enter để tạo accordion nếu cấu trúc HTML gốc đáp ứng yêu cầu và hỗ trợ trình duyệt mục tiêu.

## 10. Ví dụ hoàn chỉnh: trang hướng dẫn có disclosure bền vững

Ví dụ tự chứa dưới đây minh họa **văn bản quan trọng luôn hiện**, còn phần giải thích nâng cao được đưa vào details. Không có JavaScript: trình duyệt quản lý trạng thái mở/đóng ngay cả khi script của hệ thống khác bị lỗi.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn thao tác HTML</title>
  <style>
    main {
      max-width: 44rem;
      margin-inline: auto;
      padding: 1rem;
    }

    details {
      border: 1px solid #8a94a5;
      border-radius: 0.5rem;
      padding: 0.75rem 1rem;
      margin-block: 1rem;
    }

    summary {
      cursor: pointer;
      font-weight: 600;
    }

    summary:focus-visible {
      outline: 3px solid currentColor;
      outline-offset: 4px;
    }

    details[open] > summary {
      margin-bottom: 0.75rem;
    }

    a:focus-visible {
      outline: 3px solid currentColor;
    }
  </style>
</head>
<body>
  <main>
    <h1>Hướng dẫn thực hành HTML</h1>

    <p>
      Trước khi gửi bài thực hành, hãy kiểm tra cấu trúc HTML,
      tên truy cập của điều khiển và các liên kết.
    </p>

    <h2>Các bước bắt buộc</h2>
    <ol>
      <li>Xác nhận tài liệu có doctype, html và main.</li>
      <li>Đảm bảo các ô nhập có label rõ nghĩa.</li>
      <li>Thử thao tác các liên kết và nút bằng bàn phím.</li>
    </ol>

    <h2>Giải thích bổ sung</h2>

    <details>
      <summary>Tại sao cần gắn label cho ô nhập?</summary>
      <p>
        Label tạo tên điều khiển dễ hiểu và có thể giúp người dùng
        nhấp vào nhãn để focus ô nhập tương ứng.
      </p>
      <p>
        Một placeholder chỉ là gợi ý, không thay thế nhãn độc lập.
      </p>
    </details>

    <details>
      <summary>Cách kiểm tra thứ tự focus bằng bàn phím</summary>
      <ol>
        <li>Không dùng chuột, nhấn Tab từ đầu đến cuối trang.</li>
        <li>Kiểm tra dấu focus xuất hiện trên điều khiển.</li>
        <li>Dùng Shift+Tab quay lại, xác nhận không bị kẹt.</li>
      </ol>
    </details>

    <details>
      <summary>Ví dụ mã HTML gắn nhãn cho trường email</summary>
      <pre><code>&lt;label for="email"&gt;Email liên hệ&lt;/label&gt;
&lt;input id="email" name="email" type="email"&gt;</code></pre>
    </details>

    <p>
      <a href="/bai-hoc/html-co-ban">
        Quay lại danh sách bài học HTML cơ bản
      </a>
    </p>
  </main>
</body>
</html>
```

### Vì sao ví dụ này bền vững?

- **Thông tin bắt buộc** được đặt trong `<h2>` và `<ol>` luôn hiển thị; người dùng không cần mở disclosure mới biết phải làm gì.
- Ba summary mang tên **khác biệt và đủ nghĩa**; mỗi mục có thể được hiểu riêng.
- `<details>` và `<summary>` hoạt động mà **không cần JavaScript**.
- Chỉ báo focus và marker mặc định được giữ; CSS chỉ thêm viền, khoảng cách.
- Đoạn mã trong `<pre><code>` được escape bằng `&lt;`/`&gt;`, nên hiển thị như ví dụ chứ không bị trình duyệt phân tích thành điều khiển bên trong.
- Liên kết cuối trang là **liên kết điều hướng thật**; URL minh họa cần được triển khai trong website thực.
- Nếu CSS tải chậm hoặc lỗi, văn bản, tiêu đề và disclosure vẫn có cấu trúc HTML hữu ích.

### Không nên giả định mọi dữ liệu “ẩn” đã được tải

`<details>` không tự tải dữ liệu từ API. Nếu chỉ đặt một vùng trống và chờ JavaScript chèn nội dung sau khi summary được mở, người dùng có thể thấy **mục mở nhưng không có nội dung** khi script lỗi hoặc mạng gián đoạn.

Đối với hướng dẫn quan trọng, hãy **cung cấp nội dung từ HTML do server trả về khi có thể**. Nếu cần tải dữ liệu bổ sung sau khi mở, hãy đưa ra trạng thái đang tải/lỗi, phương án dự phòng hoặc liên kết mở nội dung tại trang khác; không coi chính việc `details.open === true` là bằng chứng nội dung remote đã sẵn sàng.

## 11. Kiểm thử bằng trình duyệt và công nghệ hỗ trợ

### 11.1. Kiểm thử không dùng chuột

Với trang ở mục 10:

1. Dùng `Tab` từ trên xuống: summary đầu có nhận focus không?
2. Ở summary đầu, nhấn `Enter`; quan sát phần giải thích hiện ra.
3. Nhấn `Space` để đóng lại; kiểm tra không gây cuộn trang ngoài ý muốn do script tùy chỉnh.
4. Mở summary thứ hai, nhấn `Tab` để đi tới liên kết hoặc điều khiển trong phần mở nếu có.
5. Đóng summary, kiểm tra điều khiển trong phần đóng không còn nằm trong chu trình Tab.
6. Thử `Shift+Tab` để quay lại các summary trước đó.
7. Tăng zoom và đổi sang viewport hẹp; tên summary, marker và đường viền focus vẫn rõ ràng.

Trong ví dụ mục 10, phần nội dung mở rộng chủ yếu là văn bản và không có liên kết bên trong ba details. Để thực hiện kiểm thử **Tab vào nội dung mở**, hãy dùng thêm ví dụ có liên kết ở mục 4.1 hoặc bổ sung một liên kết hợp lệ vào một details.

### 11.2. Kiểm tra DOM qua Console

Thêm `id="hoi-dap-1"` vào một details rồi dùng:

```js
const disclosure = document.getElementById("hoi-dap-1");

console.log("Đang mở?", disclosure.open);
console.log("Có thuộc tính open?", disclosure.hasAttribute("open"));

const summary = disclosure.querySelector(":scope > summary");
console.log("Tên summary:", summary?.textContent.trim());
```

Lưu ý:

- `details.open` trả Boolean trạng thái hiện tại.
- `hasAttribute("open")` kiểm tra thuộc tính Boolean có hiện diện.
- `summary.textContent` là văn bản trong DOM, **không nhất thiết bằng toàn bộ accessible name cuối cùng** nếu có ARIA hoặc các cấu trúc phức tạp.
- Với summary đơn giản chỉ có chữ, đó là cách kiểm tra nhanh nội dung nhãn.

Để tìm các summary có tên rỗng hoặc chung chung:

```js
const summaries = [...document.querySelectorAll("details > summary")];

console.table(summaries.map((node, index) => ({
  thuTu: index + 1,
  ten: node.textContent.trim(),
  dangMo: node.parentElement.open
})));
```

Sau đó đánh giá **ý nghĩa** của từng tên bằng mắt và bằng công nghệ hỗ trợ; không phải mọi chuỗi không rỗng đều là nhãn tốt.

### 11.3. Kiểm tra Accessibility Tree và trình đọc màn hình

Trong **Developer Tools → Elements/Accessibility** (tùy trình duyệt):

1. Chọn phần tử summary.
2. Kiểm tra **accessible name**: ví dụ “Tại sao cần gắn label cho ô nhập?”.
3. Kiểm tra **role** và trạng thái **expanded/collapsed** mà trình duyệt công bố cho điều khiển.
4. Mở và đóng summary, xác nhận trạng thái được cập nhật.
5. Dùng trình đọc màn hình thực tế khi có điều kiện: điều khiển có được nhận biết là phần có thể mở/đóng, có nghe tên và trạng thái phù hợp không?
6. Khi mở, đi vào nội dung; khi đóng, kiểm tra nội dung được quản lý đúng theo trạng thái disclosure.

Cách gọi role hoặc từ ngữ công bố có thể khác giữa trình duyệt và trình đọc màn hình. **Đánh giá khả năng hiểu và thao tác**, không yêu cầu phần mềm phải phát âm y hệt một câu.

### 11.4. Tắt CSS/JavaScript và thử mạng chậm

- **Tắt JavaScript:** summary vẫn phải mở/đóng bằng cơ chế HTML native. Nếu không, kiểm tra xem giao diện có phụ thuộc vào script tự dựng không.
- **Tắt CSS:** văn bản tên, marker/chỉ báo mặc định và nội dung vẫn có cấu trúc có nghĩa.
- **Giới hạn mạng:** phần nội dung có sẵn trong HTML phải đọc được khi mở, kể cả ảnh hoặc tài nguyên bổ sung chưa tải.
- **Ảnh lỗi trong phần mở:** ảnh nên có `alt` phù hợp, nội dung quan trọng không chỉ nằm trong ảnh.
- **Liên kết bên trong:** khi mở disclosure, đường dẫn phải hợp lệ; nếu mục tiêu lỗi, người dùng cần có hướng tìm nội dung khác phù hợp.
- **Nhiều details:** tên phải phân biệt, khả năng mở/đóng độc lập hoặc theo nhóm `name` cần được thử theo đúng thiết kế.

Không đánh dấu “đạt accessibility” chỉ vì một công cụ tự động không báo lỗi. Cần thực sự dùng bàn phím và khi có thể, trình đọc màn hình.

## 12. Lỗi phổ biến và cách sửa

| Lỗi | Vì sao có vấn đề? | Cách khắc phục |
|---|---|---|
| Summary chỉ ghi “Xem thêm” ở nhiều vị trí | Người dùng không biết nội dung từng mục và khó phân biệt khi duyệt điều khiển. | Viết tên cụ thể theo chủ đề/câu hỏi của mỗi mục. |
| Bỏ `<summary>` | User agent có thể hiển thị nhãn chung, không mang thông tin bài học. | Luôn có summary đầu tiên, rõ nghĩa. |
| Đặt summary sau một đoạn văn bên trong details | Cấu trúc không theo mô hình summary mở đầu. | Đặt summary làm phần tử con đầu tiên. |
| Nhiều summary trong một details | Không tạo nhiều vùng điều khiển độc lập như mong muốn. | Mỗi details có một summary; tách nhiều mục khi cần. |
| Chỉ dùng dấu `+` làm tên | Tên điều khiển không nói rõ nội dung. | Giữ tên bằng chữ, thêm dấu trang trí nếu muốn. |
| Bọc nút hoặc liên kết trong summary | Tương tác lồng nhau có thể gây xung đột click/keyboard/focus. | Đặt điều khiển tương tác trong nội dung mở hoặc ngoài details. |
| Viết `open="false"` để mặc định đóng | `open` là Boolean; vẫn mở khi thuộc tính có mặt. | Bỏ hẳn thuộc tính open để đóng. |
| Tự thêm `aria-expanded` nhưng không đồng bộ | Trạng thái công nghệ hỗ trợ có thể mâu thuẫn DOM. | Để trình duyệt quản lý disclosure native. |
| Bắt keydown rồi tự đổi trạng thái song song native | Một lần nhấn phím có thể mở/đóng hai lần. | Không tự cài đặt Enter/Space cho summary native. |
| Dùng CSS loại bỏ focus outline | Người dùng bàn phím không nhận biết vị trí đang focus. | Giữ hoặc thay bằng chỉ báo focus nhìn rõ. |
| Ẩn marker mà không có dấu hiệu thay thế | Người dùng khó đoán summary có thể mở/đóng. | Giữ marker hoặc tạo chỉ báo trạng thái rõ, có fallback. |
| Dùng `display: none` cho summary | Mất điều khiển gốc để mở phần nội dung. | Giữ summary hiện diện và truy cập được. |
| Dùng CSS làm thay đổi thứ tự đọc | Thứ tự focus và thứ tự nhìn thấy không khớp. | Sắp xếp DOM theo thứ tự sử dụng mong muốn. |
| Đưa toàn bộ hướng dẫn bắt buộc vào details đóng | Người đọc có thể bỏ lỡ thông tin quan trọng. | Đặt thông tin cốt lõi ngoài disclosure. |
| Dùng details như hộp thoại modal | Thiếu tính chất modal/focus management cần thiết. | Dùng `<dialog>` hoặc mẫu phù hợp khi cần dialog. |
| Mở details nhưng nội dung chỉ được nạp bằng JS và mạng lỗi | Người dùng thấy vùng mở rỗng. | Cung cấp HTML nội dung dự phòng và trạng thái lỗi rõ. |
| Dùng mọi mục cùng `name` dù cần so sánh nội dung | Mở mục mới có thể đóng mục đang đọc, ngắt mạch so sánh. | Dùng details độc lập nếu cần mở đồng thời. |

## 13. Bài tập thực hành

### Bài 1 — Viết summary có tên rõ nghĩa

Một trang hướng dẫn HTML có ba phần thông tin:

1. Quy tắc dùng `alt` cho ảnh trang trí.
2. Cách gắn `<label>` cho ô email.
3. Cách kiểm tra nút gửi bằng bàn phím.

Hãy tạo **ba details độc lập** với summary là tên/câu hỏi có nghĩa, không lặp chuỗi “Xem thêm”. Mỗi phần có ít nhất một đoạn giải thích.

### Bài 2 — Kiểm tra bàn phím

Dùng mã:

```html
<details>
  <summary>Hướng dẫn tải tài liệu HTML</summary>
  <p>Chọn đường dẫn để mở tệp hướng dẫn.</p>
  <a href="/tai-lieu/html-co-ban.pdf">Tải tài liệu HTML cơ bản</a>
</details>
```

Yêu cầu:

1. Mô tả cách focus summary và mở bằng Enter.
2. Nêu cách dùng Space để đóng.
3. Khi mở, dùng Tab để đến liên kết; khi đóng, kiểm tra điều gì xảy ra với liên kết trong thứ tự Tab.
4. Tắt JavaScript rồi lặp lại.
5. Giải thích vì sao thêm `onclick` và `keydown` để tự điều khiển mọi trạng thái là không cần thiết.

Đường dẫn PDF chỉ minh họa; trang thật cần có tài nguyên ở URL tương ứng.

### Bài 3 — Sửa mã chưa phù hợp

```html
<details open="false">
  <p>Trợ giúp mở rộng</p>
  <summary>
    +
    <button type="button">Xem thông tin</button>
  </summary>
  <p>Nội dung cần đọc thêm về nhãn biểu mẫu.</p>
</details>
```

Hãy nêu ít nhất **bốn vấn đề** và sửa thành một details **mặc định đóng**, summary tên rõ ràng, không có điều khiển lồng trong summary.

### Bài 4 — So sánh details độc lập và nhóm `name`

Tạo một bộ ba câu hỏi FAQ:

- “Cách kiểm tra alt của ảnh?”
- “Cách kiểm tra label của ô nhập?”
- “Cách kiểm tra bảng có caption?”

Thử lần lượt:

1. Tạo ba details độc lập, mở hai mục cùng lúc.
2. Thêm cùng `name="faq-thuc-hanh"` cho cả ba; thử mở mục mới khi mục khác đang mở.
3. Ghi kết quả trên trình duyệt bạn dùng và lý giải khi nào mỗi thiết kế phù hợp.
4. Kiểm tra xem focus có bị mất hoặc người dùng khó tìm lại nội dung đang đọc không.

### Bài 5 — Kiểm tra accessibility

Với trang ở mục 10:

1. Dùng bàn phím duyệt từng summary.
2. Kiểm tra chỉ báo focus ở mức zoom lớn.
3. Trong Accessibility Tree, xem tên và trạng thái expanded/collapsed.
4. Thử trình đọc màn hình nếu có. Ghi rõ thiết bị, trình duyệt và kết quả quan sát.
5. Tắt CSS/JavaScript; xác nhận tên summary và nội dung vẫn hoạt động.
6. Viết ít nhất một nhận xét về việc **không đặt nội dung bắt buộc trong disclosure**.

### Bài 6 — Chọn cấu trúc đúng

Chọn **details/summary**, **button**, **a href** hoặc **dialog** cho từng tình huống:

- Mở câu trả lời FAQ ngay trong trang.
- Gửi biểu mẫu đã điền.
- Mở bài hướng dẫn ở URL khác.
- Yêu cầu xác nhận xóa tài liệu trong hộp thoại.
- Hiện lời giải nâng cao tùy chọn ngay bên dưới bài học.

Giải thích lựa chọn theo **ngữ nghĩa và tương tác**, không chỉ theo hình thức CSS.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Một cách viết:

```html
<details>
  <summary>Khi nào ảnh trang trí nên có alt rỗng?</summary>
  <p>
    Khi ảnh chỉ trang trí và không mang nội dung cần thông báo,
    có thể dùng alt="" trong ngữ cảnh phù hợp.
  </p>
</details>

<details>
  <summary>Cách liên kết label với ô email</summary>
  <p>Dùng for trên label khớp với id duy nhất của input.</p>
</details>

<details>
  <summary>Cách kiểm tra nút submit bằng bàn phím</summary>
  <p>Dùng Tab đến nút rồi thử Enter hoặc Space.</p>
</details>
```

**Bài 2:** Tab để focus summary, Enter/Space để toggle. Khi mở, liên kết trong nội dung tham gia thứ tự focus; khi đóng, nó không nằm trong hành trình Tab thông thường. Không cần JavaScript để có tương tác disclosure mặc định. Cần kiểm tra trên môi trường dùng thật.

**Bài 3:** Các lỗi gồm `open="false"` vẫn mở, summary không là con đầu tiên, tên chỉ bằng dấu `+`, nút nằm trong summary và hành vi kích hoạt mâu thuẫn. Ví dụ sửa:

```html
<details>
  <summary>Hướng dẫn mở rộng về nhãn biểu mẫu</summary>
  <p>Label giúp tên ô nhập được hiểu rõ và có thể truy cập.</p>
</details>
```

**Bài 4:** Với details độc lập, có thể mở nhiều câu trả lời cùng lúc. Với `name` chung trên môi trường hỗ trợ, mở một mục thường đóng mục cùng nhóm đang mở. Nếu cần so sánh, nên để độc lập.

**Bài 5:** Kết quả đạt khi tên summary rõ nghĩa, focus nhìn thấy, Enter/Space hoạt động, công nghệ hỗ trợ công bố trạng thái có thể hiểu được và việc tắt CSS/JS không làm mất cơ chế mở/đóng. Không dùng một bài kiểm tra DOM để thay toàn bộ kiểm tra trình đọc màn hình.

**Bài 6:** FAQ và lời giải bổ sung → `<details>/<summary>`; gửi biểu mẫu → `<button type="submit">`; điều hướng tới URL khác → `<a href>`; hộp thoại xác nhận → `<dialog>` với cơ chế mở/đóng và quản lý tương tác thích hợp. Tên và logic phải phù hợp từng mục đích.

</details>

## 14. Ghi nhớ và tài liệu tham khảo

- `<details>` là vùng nội dung disclosure; `<summary>` là **nhãn điều khiển mở/đóng**, nên đứng đầu details và có tên rõ nghĩa.
- Summary tốt phải cho biết **nội dung cụ thể** sẽ hiện ra, không lặp nhãn chung “Xem thêm” hoặc chỉ có một biểu tượng.
- Trình duyệt hỗ trợ **bàn phím, focus và trạng thái mở/đóng native**. Không cần tự cài đặt `keydown`, `aria-expanded` hoặc `tabindex="0"` chỉ để bắt chước summary.
- `open` là Boolean: `open="false"` vẫn là mở; bỏ thuộc tính để đóng. `details.open` và `toggle` hữu ích để quan sát trạng thái.
- Giữ dấu hiệu tương tác, chỉ báo focus và tên văn bản ngay cả khi CSS/ảnh bổ sung không tải.
- Không đặt button/link bên trong summary; đưa tương tác khác vào nội dung mở hoặc bên ngoài details. Không giấu thông tin bắt buộc, lỗi quan trọng hoặc hành động thiết yếu trong disclosure khó tìm.
- Nhiều details có thể độc lập; `name` cho phép nhóm dạng accordion loại trừ nhau trên trình duyệt hỗ trợ, nhưng không phải lúc nào cũng nên dùng.
- Kiểm thử bằng **Tab/Shift+Tab, Enter/Space, Accessibility Tree, trình đọc màn hình**, và cả trường hợp CSS/JavaScript bị vô hiệu hóa.

Tài liệu tham khảo:

- [HTML Standard — The details element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-details-element)
- [HTML Standard — The summary element](https://html.spec.whatwg.org/multipage/interactive-elements.html#the-summary-element)
- [MDN — `<details>`: The Details disclosure element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details)
- [MDN — `<summary>`: The Disclosure Summary element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/summary)
- [MDN — `HTMLElement`: toggle event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/toggle_event)
- [W3C WAI — Keyboard Accessibility](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html)
