# Tránh yêu cầu thao tác chỉ dựa vào chuột hoặc một đặc điểm cảm giác

Trong chương **Khả năng tiếp cận** của học phần **WEB_HTML**, chúng ta học cách viết nội dung và xây dựng tương tác để người dùng **không bị buộc phải nhìn thấy một màu sắc, nhận ra một hình dạng, nghe một âm thanh, rê chuột hay kéo thả** mới thực hiện được tác vụ.

Hãy tưởng tượng một biểu mẫu có hướng dẫn: “Nhấp vào nút màu xanh bên phải”, hoặc một bài học yêu cầu “Kéo thẻ ở cột trái sang vòng tròn phía trên” mà không có cách chọn đáp án nào khác. Những câu này có thể dễ hiểu với một số người nhìn thấy màn hình và dùng chuột, nhưng lại gây khó khăn cho người dùng bàn phím, công nghệ hỗ trợ, điều khiển bằng giọng nói, màn hình cảm ứng hoặc giao diện được phóng to.

Với **WEB_HTML**, giải pháp không chỉ là thêm một thuộc tính ARIA. Chúng ta nên **bắt đầu từ HTML đúng ngữ nghĩa**: liên kết để điều hướng, nút để thực hiện hành động, nhãn cho điều khiển biểu mẫu, thông báo lỗi bằng chữ, nội dung bổ sung có thể mở bằng `details` và thao tác thay thế cho kéo thả. Khi HTML cốt lõi đã dùng được, CSS và JavaScript chỉ cải thiện trải nghiệm. Cách tiếp cận này cũng giúp trang hoạt động tốt hơn nếu tài nguyên tải chậm, CSS lỗi hoặc script không được thực thi.

Sau bài học, bạn có thể:

- Nhận ra các hướng dẫn chỉ dựa vào **màu sắc, hình dạng, kích thước, vị trí, hướng hoặc âm thanh**.
- Viết lại hướng dẫn bằng **tên chức năng, nhãn văn bản và trạng thái rõ ràng** mà vẫn có thể nhắc tới hình ảnh để hỗ trợ thêm.
- Chọn `<button>`, `<a>`, `<label>`, `<fieldset>`, `<select>` và `<details>` phù hợp, thay vì làm mọi thứ bằng một `div onclick`.
- Kiểm tra luồng bàn phím: Tab, Shift+Tab, Enter, Space, phím mũi tên khi phù hợp, focus rõ và không mắc kẹt.
- Thiết kế cách thay thế cho **hover-only**, **drag-only**, double-click-only và các cử chỉ đa điểm khi có tác vụ tương đương.
- Tạo thông báo lỗi và trạng thái có ý nghĩa bằng chữ, không chỉ dựa vào viền đỏ, biểu tượng hoặc âm thanh.
- Thử giao diện ở những điều kiện khác nhau, gồm bàn phím, trình đọc màn hình, phóng to, cảm ứng và JavaScript bị tắt.

## 1. “Đặc điểm cảm giác” là gì?

Trong ngữ cảnh hướng dẫn dùng giao diện, **đặc điểm cảm giác** là những điều người dùng cần nhìn hoặc nghe để xác định đối tượng hay hành động, chẳng hạn:

- **Hình dạng:** “Chọn ô tròn”, “Nhấn biểu tượng hình tam giác”.
- **Màu sắc:** “Các mục màu đỏ là bắt buộc”, “Nhấn nút xanh”.
- **Kích thước:** “Mở ô lớn nhất”.
- **Vị trí thị giác:** “Nhấn nút bên phải”, “Đọc phần ở cột trái”.
- **Hướng:** “Kéo thanh lên trên”, “Chọn mũi tên hướng xuống”.
- **Âm thanh:** “Khi nghe tiếng bíp, hãy tiếp tục”.

Điểm cần tránh không phải là **cấm sử dụng màu, hình hay âm thanh**. Chúng vẫn có thể giúp người dùng nhận biết nhanh. Vấn đề xuất hiện khi **đó là thông tin duy nhất** để hiểu một yêu cầu hoặc điều khiển.

### Đối chiếu hướng dẫn chưa đủ và hướng dẫn tốt hơn

| Chỉ dẫn chỉ dựa vào cảm giác | Cách viết tốt hơn | Vì sao tốt hơn? |
| --- | --- | --- |
| “Nhấn nút màu xanh.” | “Chọn **Lưu thay đổi**.” | Nút có tên rõ ràng, màu chỉ hỗ trợ nhận biết. |
| “Nhấp vào biểu tượng hình thùng rác.” | “Chọn **Xóa bản nháp**.” | Nói rõ hành động và đối tượng. |
| “Điền các ô viền đỏ.” | “Điền **Email liên hệ** và **Mô tả sự cố**; cả hai đang thiếu dữ liệu.” | Xác định được từng trường ngay cả khi không nhìn màu. |
| “Bấm nút bên phải.” | “Chọn **Gửi phản hồi**.” | Không phụ thuộc bố cục trái/phải. |
| “Nhấn hình tam giác để xem thêm.” | “Chọn **Xem hướng dẫn bổ sung**.” | Có tên chức năng thay vì chỉ hình dạng. |
| “Kéo thẻ sang vòng tròn bên trên.” | “Chuyển **Bước kiểm tra** lên vị trí đầu bằng nút **Đưa lên**.” | Cung cấp cách thao tác khác ngoài kéo thả. |
| “Khi nghe tiếng bíp, hãy nhấn Tiếp tục.” | “Khi thấy thông báo **Đã hoàn tất**, chọn **Tiếp tục**; có thể phát âm báo bổ sung.” | Trạng thái có văn bản, âm thanh không phải nguồn duy nhất. |
| “Chọn mục lớn nhất.” | “Chọn **Gói học nâng cao**.” | Có tên lựa chọn ổn định dù giao diện đổi kích thước. |

Đối với tài liệu sử dụng trên màn hình lớn, điện thoại hoặc khi phóng to 400%, vị trí “bên phải” có thể trở thành “phía dưới”. Nhãn chức năng thường ổn định hơn vị trí thị giác.

## 2. Những yêu cầu liên quan của WCAG

Các nguyên tắc trong bài liên quan đến nhiều tiêu chí của **WCAG 2.2**. Mỗi tiêu chí giải quyết **một vấn đề khác nhau**; không nên nghĩ rằng chỉ sửa màu sắc là đã làm được mọi yêu cầu bàn phím.

| Tiêu chí | Ý chính liên quan tới bài học |
| --- | --- |
| **1.3.3 Sensory Characteristics** | Hướng dẫn để hiểu hoặc thao tác nội dung **không được chỉ dựa** vào hình dạng, màu, kích thước, vị trí, hướng hoặc âm thanh. |
| **1.4.1 Use of Color** | Màu sắc không phải phương tiện trực quan **duy nhất** để chuyển tải thông tin, yêu cầu hành động, nhắc phản hồi hoặc phân biệt phần tử. |
| **2.1.1 Keyboard** | Chức năng cần có khả năng vận hành qua giao diện bàn phím theo phạm vi tiêu chí, có ngoại lệ cho những chức năng bản chất phụ thuộc đường đi chuyển động. |
| **2.1.2 No Keyboard Trap** | Người dùng không bị mắc kẹt trong một thành phần khi di chuyển bằng bàn phím. |
| **2.4.7 Focus Visible** | Vị trí focus bàn phím cần có dấu hiệu nhìn thấy được. |
| **2.4.11 Focus Not Obscured (Minimum)** | Focus của thành phần không bị các lớp nội dung do tác giả tạo che khuất hoàn toàn theo phạm vi tiêu chí. |
| **2.5.1 Pointer Gestures** | Cử chỉ đa điểm hoặc theo đường đi cần phương án thao tác một con trỏ, trừ trường hợp thiết yếu theo tiêu chí. |
| **2.5.2 Pointer Cancellation** | Xử lý thao tác con trỏ sao cho người dùng có thể hạn chế hoặc hủy kích hoạt ngoài ý muốn theo các điều kiện của tiêu chí. |
| **2.5.3 Label in Name** | Với điều khiển có nhãn hiển thị, tên truy cập được cần chứa nội dung nhãn nhìn thấy theo yêu cầu tiêu chí. |
| **2.5.6 Concurrent Input Mechanisms** | Không hạn chế một phương thức nhập chỉ vì phương thức khác đang hoạt động, ngoài các ngoại lệ được phép. |
| **2.5.7 Dragging Movements** | Chức năng dùng kéo cần thực hiện được bằng một con trỏ mà **không phải kéo**, trừ ngoại lệ theo tiêu chí. |

Ngoài ra, **3.3.2 Labels or Instructions** rất quan trọng với biểu mẫu; **1.4.13 Content on Hover or Focus** liên quan đến nội dung bổ sung xuất hiện khi rê chuột hoặc focus; và **2.4.6 Headings and Labels** giúp các vùng và điều khiển có tên mô tả đúng chức năng.

**Lưu ý:** đây là bản diễn giải phục vụ học tập, không thay thế văn bản tiêu chí và phần giải thích chính thức của W3C. Một giao diện có nút nhận Tab vẫn có thể mắc lỗi về hướng dẫn cảm giác, focus, kéo thả hoặc điều khiển bằng giọng nói. Cần kiểm tra từng hành vi thực tế.

## 3. Đặt tên theo chức năng, không chỉ mô tả màu hoặc vị trí

Giả sử có một nhóm hành động:

```html
<!-- Chưa phù hợp: người dùng phải suy ra từ vị trí và màu -->
<p>Nhấn nút màu xanh bên phải để tiếp tục.</p>
<button type="button" class="nut-xanh">→</button>
```

Một cải thiện rõ ràng:

```html
<p>Để lưu công việc hiện tại, chọn nút Lưu bản nháp.</p>
<button type="button">
  Lưu bản nháp
</button>
```

Ở ví dụ này, tên nút và lời hướng dẫn cùng dùng cụm **“Lưu bản nháp”**. Trên màn hình nhỏ, nút có thể dịch chuyển nhưng chỉ dẫn vẫn đúng. Với người dùng điều khiển bằng giọng nói, một nhãn nhìn thấy khớp tên điều khiển cũng giúp việc gọi lệnh theo chữ dễ dự đoán hơn.

**Chú ý:** nút `type="button"` ở trên chỉ minh họa ngữ nghĩa nút; nó **chưa có chức năng lưu** vì chưa được nối với một quy trình xử lý. Trong biểu mẫu thật, dùng nút `type="submit"` nếu hành động cần gửi form; hoặc thêm JavaScript có xử lý và đường dự phòng phù hợp.

### Nút chỉ có biểu tượng

Một nút như:

```html
<button type="button" title="Xóa">
  🗑
</button>
```

có thể gây khó khăn vì ý nghĩa biểu tượng không được tất cả người dùng hiểu giống nhau; `title` cũng không phải giải pháp đáng tin cho nhãn nhìn thấy hoặc thao tác cảm ứng. Tốt hơn:

```html
<button type="button">
  <span aria-hidden="true">🗑</span>
  Xóa bản nháp
</button>
```

Ở đây văn bản **Xóa bản nháp** là tên nút rõ ràng. Biểu tượng chỉ bổ sung hình ảnh nên có thể ẩn khỏi cây truy cập bằng `aria-hidden="true"` để tránh đọc một ký tự biểu tượng không cần thiết.

Nếu thiết kế bắt buộc chỉ hiển thị biểu tượng trong một khu vực rất hẹp, cần cung cấp **tên truy cập được chính xác** (chẳng hạn `aria-label="Xóa bản nháp"`) và kiểm thử với điều khiển bằng giọng nói; khi có thể, **nhãn chữ nhìn thấy được** vẫn dễ hiểu hơn.

## 4. Dùng đúng phần tử HTML cho đúng hành động

HTML có các điều khiển gốc phục vụ nhiều phương thức nhập. Tận dụng chúng thường đáng tin cậy hơn việc làm một phần tử trình bày có vẻ “nhấp được”.

| Nhu cầu | Phần tử thường phù hợp | Hành vi sẵn có |
| --- | --- | --- |
| Đi tới trang khác, tài liệu khác, một vị trí trong trang | `<a href="...">` | Liên kết có tên, focus và thao tác Enter. |
| Gửi một biểu mẫu | `<button type="submit">` | Kích hoạt gửi form, tham gia hệ thống validation. |
| Thực hiện hành động trong trang | `<button type="button">` | Ngữ nghĩa nút; nhận focus và kích hoạt bằng bàn phím. |
| Chọn một trong nhiều phương án | Radio có `label` và `fieldset/legend` | Lựa chọn có ngữ nghĩa nhóm, dùng bàn phím. |
| Chọn một hoặc nhiều tùy chọn | Checkbox có `label` | Trạng thái chọn rõ ràng và có thể chuyển bằng bàn phím. |
| Chọn từ danh sách | `<select>` và `<option>` | Điều khiển native phù hợp với thiết bị và công nghệ hỗ trợ. |
| Mở/thu gọn phần giải thích trong luồng trang | `<details>` và `<summary>` | Cơ chế mở/đóng không cần JavaScript. |

### Sai lầm phổ biến: `div onclick` thay cho nút

```html
<!-- Không có ngữ nghĩa nút hoặc hành vi bàn phím mặc định -->
<div class="nut" onclick="luuBanNhap()">
  Lưu bản nháp
</div>
```

Người dùng có thể bấm chuột vào `div`, nhưng phần tử này **không tự nhận focus bằng Tab** và không tự kích hoạt với Enter/Space như một nút. Việc thêm `cursor: pointer` hay màu nền không khắc phục vấn đề.

Nếu đây là hành động trong trang:

```html
<button type="button" id="luu-ban-nhap">
  Lưu bản nháp
</button>
```

```js
const nutLuu = document.querySelector("#luu-ban-nhap");
nutLuu.addEventListener("click", () => {
  // Gọi quy trình lưu, hiển thị kết quả và xử lý lỗi phù hợp.
});
```

Sự kiện `click` trên nút native được kích hoạt cả bởi những thao tác bàn phím tương ứng, không chỉ nhấp chuột. **Không cần viết thêm listener `keydown` để mô phỏng nhấn Enter và Space** khi bạn đã dùng `button` đúng cách; làm vậy có thể vô tình gây kích hoạt hai lần.

Nếu lưu bản nháp là một thao tác gửi dữ liệu cơ bản, dạng có thể hoạt động không cần JS còn tốt hơn:

```html
<form action="/luu-ban-nhap" method="post">
  <label for="noi-dung-nhap">Nội dung bản nháp</label>
  <textarea id="noi-dung-nhap" name="noi-dung-nhap"></textarea>
  <button type="submit">Lưu bản nháp</button>
</form>
```

Đường dẫn `/luu-ban-nhap` là **ví dụ**, không phải một dịch vụ đã tồn tại. Máy chủ cần tiếp nhận và xử lý POST, xác thực quyền và bảo vệ yêu cầu theo chính sách ứng dụng.

### Đừng dùng nút khi mục tiêu là điều hướng

```html
<!-- Dùng liên kết cho đích điều hướng có thật -->
<a href="/bai-hoc/bieu-mau">
  Đọc bài học về biểu mẫu
</a>
```

Liên kết giữ được các hành vi hữu ích như mở tab mới, sao chép địa chỉ và hoạt động khi JavaScript lỗi. Chỉ dùng `button` rồi gọi `window.location` nếu có lý do cụ thể và đã cân nhắc hành vi thay thế.

## 5. Bàn phím: kiểm tra bằng hành vi chứ không chỉ thuộc tính

Một giao diện không phụ thuộc chuột phải cho phép người dùng **tìm, hiểu, kích hoạt và thoát khỏi tương tác** qua bàn phím khi chức năng nằm trong phạm vi yêu cầu.

### Các phím thông thường cần thử

| Phím | Hành vi thường gặp |
| --- | --- |
| **Tab** | Di chuyển focus tới thành phần tương tác tiếp theo. |
| **Shift + Tab** | Di chuyển focus ngược lại. |
| **Enter** | Kích hoạt liên kết và nút phù hợp; trong một số trường nhập có thể kích hoạt gửi form. |
| **Space** | Kích hoạt nút có focus hoặc bật/tắt checkbox theo hành vi native; trong văn bản nhập thì tạo dấu cách. |
| **Phím mũi tên** | Chuyển lựa chọn trong nhóm radio, `select` và một số điều khiển tùy môi trường. |
| **Escape** | Hủy/đóng một số hộp thoại hoặc popover theo cơ chế HTML và ứng dụng. |

Đây là các **quy ước thường gặp**, không phải lời hứa mọi phím hoạt động y hệt trên mọi hệ điều hành, trình duyệt hoặc thiết bị. Ví dụ, một số trình duyệt có chế độ điều hướng focus riêng; phím mũi tên của `select` phụ thuộc giao diện native.

### Kiểm tra tuần tự

1. Bắt đầu tại thanh địa chỉ hoặc đầu trang, nhấn **Tab** nhiều lần.
2. Xác nhận thứ tự focus phù hợp với **thứ tự đọc và tác vụ**.
3. Khi focus tới một điều khiển, phải thấy được **dấu hiệu focus**.
4. Dùng **Enter/Space** theo loại điều khiển để kích hoạt.
5. Tiếp tục Tab và Shift+Tab để chắc rằng **không mắc kẹt**.
6. Nếu có dialog, kiểm tra mở, đóng và **focus quay lại** hợp lý.
7. Lặp lại khi phóng to hoặc màn hình hẹp, vì nội dung có thể đổi bố cục.

Chỉ thấy một phần tử có `tabindex="0"` không đủ để kết luận nó truy cập được. Nếu phần tử là một `div` giả nút, bạn còn phải cung cấp đúng tên, vai trò, trạng thái, thao tác phím, focus và các trường hợp disabled. **Ưu tiên phần tử native thay vì tự cài đặt lại.**

## 6. Focus nhìn thấy được, không bị che và không đảo thứ tự

**Focus** cho biết thao tác bàn phím tiếp theo sẽ tác động vào đâu. Không nên làm mất chỉ báo focus chỉ để giao diện trông “sạch” hơn.

Ví dụ CSS có thể dùng:

```css
button:focus-visible,
a:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible,
summary:focus-visible {
  outline: 3px solid #005fcc;
  outline-offset: 3px;
}
```

CSS này chỉ **bổ sung cách thể hiện**; nếu không tải, trình duyệt vẫn có thể cung cấp focus mặc định. Đừng viết:

```css
/* Không nên xóa dấu hiệu focus mà không có thay thế tương đương */
*:focus {
  outline: none;
}
```

Một số điểm kiểm tra khác:

- **Không dùng `tabindex="1"`, `"2"`, `"3"` để dựng lại thứ tự focus** nếu có thể giải quyết bằng thứ tự HTML hợp lý. Giá trị dương dễ tạo thứ tự bất ngờ.
- Tránh đặt một thanh điều hướng cố định hoặc lớp phủ che kín phần tử vừa nhận focus; cần kiểm tra cuộn và hiển thị thực tế.
- Nếu dùng nút mở/đóng vùng, khi ẩn vùng ấy phải **không để focus nằm trong nội dung đã ẩn**.
- Khi mở modal thật, dùng cơ chế như `dialog.showModal()` để nền không tiếp tục nhận tương tác; không tự coi một `div` nền tối có `z-index` cao là modal.
- Không đặt `aria-hidden="true"` lên vùng còn chứa các điều khiển tương tác đang sử dụng.

### Liên kết bỏ qua phần điều hướng

Một trang có thanh điều hướng dài nên cân nhắc liên kết **“Bỏ qua điều hướng, tới nội dung chính”**:

```html
<a href="#noi-dung-chinh" class="bo-qua">
  Bỏ qua điều hướng, tới nội dung chính
</a>

<nav aria-label="Điều hướng bài học">
  <a href="/hoc">Trang học</a>
  <a href="/bai-hoc">Danh sách bài học</a>
</nav>

<main id="noi-dung-chinh" tabindex="-1">
  <h1>Ví dụ bài học</h1>
  <p>Nội dung chính.</p>
</main>
```

```css
.bo-qua {
  position: absolute;
  top: -5rem;
  left: 1rem;
}

.bo-qua:focus {
  top: 1rem;
  z-index: 10;
  background: white;
  padding: 0.5rem;
}
```

Đây là một phương án giúp người dùng bàn phím không phải Tab qua toàn bộ liên kết điều hướng trước khi đọc bài. Nhờ liên kết `href` thật, nó có ý nghĩa dù JavaScript không chạy.

## 7. Không dùng hover làm con đường duy nhất

Một mẫu thường gặp là hiển thị giải thích **chỉ khi rê chuột**:

```html
<!-- Chưa đủ: người dùng không có chuột có thể không mở được nội dung -->
<span class="chu-thich">Từ viết tắt</span>
<div class="tooltip">Đây là phần giải thích.</div>
```

```css
.tooltip { display: none; }
.chu-thich:hover + .tooltip { display: block; }
```

Điều này có nhiều vấn đề:

- Người dùng chỉ dùng bàn phím không có cơ chế focus trên `span`.
- Trên thiết bị cảm ứng, “hover” không phải một thao tác ổn định.
- Nội dung có thể biến mất khi người dùng di chuyển con trỏ sang chính vùng giải thích.
- Người dùng phóng to hoặc dùng công cụ hỗ trợ có thể cần thêm thời gian để đọc.

### Cải thiện bằng `details` và `summary`

```html
<details>
  <summary>Giải thích thuộc tính alt</summary>
  <p>
    Thuộc tính alt cung cấp văn bản thay thế cho ảnh
    khi ngữ cảnh cần thông tin tương đương.
  </p>
</details>
```

Người dùng có thể **mở nội dung bằng nút tóm tắt native**, dùng chuột hoặc bàn phím theo trình duyệt. Thông tin không phụ thuộc vào việc con trỏ nằm đúng một vùng nhỏ; không cần tự viết JavaScript để đóng/mở.

Với nội dung nổi thực sự, có thể dùng Popover API khi phù hợp:

```html
<button type="button" popovertarget="giai-thich-alt">
  Mở giải thích alt
</button>

<div id="giai-thich-alt" popover="auto">
  <p>
    Văn bản alt phụ thuộc vào mục đích của ảnh trong ngữ cảnh.
  </p>
  <button type="button"
          popovertarget="giai-thich-alt"
          popovertargetaction="hide">
    Đóng giải thích
  </button>
</div>
```

Trong trình duyệt hỗ trợ, nút khai báo có thể mở/đóng popover mà không cần listener riêng. Dù chọn phương án nào, hãy kiểm tra **mở được bằng bàn phím, đọc được nội dung, đóng được và không che khuất focus**. Popover không tự là modal; không dùng `aria-modal="true"` chỉ vì nội dung nổi lên.

### Khi nhất thiết dùng tooltip hover/focus

Nếu triển khai tooltip, cần kiểm tra các đặc tính phù hợp với **WCAG 1.4.13**: nội dung bổ sung không biến mất ngay khi di chuyển con trỏ từ đối tượng sang tooltip, có thể đóng mà không phải chuyển focus/con trỏ trong những tình huống áp dụng, và duy trì đủ lâu để đọc.

Không nên kết luận rằng chỉ thêm selector `:focus` cạnh `:hover` là tự động đáp ứng tất cả trường hợp. Với tài liệu giải thích kiến thức, **một đoạn văn hoặc `details` có thể đơn giản và bền vững hơn tooltip**.

## 8. Không buộc kéo thả để sắp xếp hoặc chọn đáp án

Kéo thả có thể thuận tiện với chuột, nhưng thao tác này khó với một số người dùng điều khiển bằng bàn phím, cảm ứng, công tắc hoặc công nghệ hỗ trợ vận động. Nếu **chức năng là thay đổi thứ tự một danh sách**, người dùng không nhất thiết phải kéo một phần tử qua một đường đi cụ thể.

### Mẫu chưa đầy đủ

```html
<p>Kéo những mục bên trái sang thứ tự đúng.</p>
<ul id="ds-buoc">
  <li draggable="true">Bước A</li>
  <li draggable="true">Bước B</li>
  <li draggable="true">Bước C</li>
</ul>
```

`draggable="true"` không tự tạo ra đầy đủ **cách thay đổi vị trí bằng bàn phím**, thông báo thứ tự và phương án không kéo. Ngoài ra, mô tả “bên trái” có thể sai khi layout đổi.

### Phương án có nút “Đưa lên” và “Đưa xuống”

Ví dụ hai mục cần sắp xếp, với biểu mẫu HTML gửi yêu cầu tới máy chủ:

```html
<section aria-labelledby="sap-xep-tieu-de">
  <h2 id="sap-xep-tieu-de">Thứ tự các bước</h2>
  <p>
    Để đổi vị trí, dùng nút Đưa lên hoặc Đưa xuống
    tại mục tương ứng. Không cần kéo thả.
  </p>

  <ol>
    <li>
      <strong>Bước mở tài liệu</strong>
      <form action="/sap-xep-buoc" method="post">
        <input type="hidden" name="muc" value="mo-tai-lieu">
        <button type="submit" name="huong" value="xuong">
          Đưa Bước mở tài liệu xuống
        </button>
      </form>
    </li>

    <li>
      <strong>Bước kiểm tra kết quả</strong>
      <form action="/sap-xep-buoc" method="post">
        <input type="hidden" name="muc" value="kiem-tra">
        <button type="submit" name="huong" value="len">
          Đưa Bước kiểm tra kết quả lên
        </button>
      </form>
    </li>
  </ol>
</section>
```

Các nút dùng văn bản thể hiện **hướng và đối tượng thao tác**. Người dùng có thể dùng Tab tới nút và Enter/Space để kích hoạt; người dùng chuột cũng có thể bấm nút. Form gửi hai loại thông tin:

- `muc` cho biết mục nào đang được yêu cầu di chuyển.
- `huong` là giá trị của **nút submit được kích hoạt**, `len` hoặc `xuong`.

**Quan trọng:** các biểu mẫu trên **chỉ mô tả yêu cầu**. Để danh sách thực sự đổi thứ tự, máy chủ phải có endpoint `/sap-xep-buoc`, xác thực quyền, kiểm tra giá trị, cập nhật thứ tự rồi trả lại danh sách mới và thông báo kết quả. Với thao tác thay đổi trạng thái, cần bảo vệ yêu cầu phù hợp, chẳng hạn chống CSRF tùy mô hình xác thực. Một trang HTML tĩnh **không tự sắp xếp lại** sau khi bấm nút.

Khi có JavaScript, có thể bổ sung cách kéo thả hoặc đổi thứ tự ngay trên trang cho nhanh, nhưng **không được loại bỏ nút thay thế** nếu chúng là đường đi truy cập được. Sau khi đổi thứ tự, cần thông báo vị trí mới bằng chữ (ví dụ “Đã chuyển Bước kiểm tra kết quả lên vị trí 1”), không chỉ cho người dùng thấy các thẻ dịch chuyển.

### Cử chỉ nhiều ngón, vuốt và nhấn giữ

Cùng một nguyên tắc áp dụng cho giao diện điều khiển bằng cử chỉ:

| Nếu giao diện có... | Nên cung cấp thêm... |
| --- | --- |
| Vuốt trái để xóa mục | Nút **Xóa mục** có tên rõ ràng, cùng cơ chế xác nhận thích hợp. |
| Chụm hai ngón để phóng to một đối tượng tương tác tùy chỉnh | Các nút hoặc điều khiển **Phóng to** / **Thu nhỏ** khi chức năng yêu cầu phương án thay thế theo tiêu chí áp dụng. |
| Kéo thẻ để đổi vị trí | Nút **Đưa lên/Đưa xuống**, lựa chọn vị trí hoặc điều khiển tương đương. |
| Nhấn giữ để mở tùy chọn | Nút **Tùy chọn** hoặc menu có nút mở rõ ràng. |
| Double-click để chỉnh sửa | Nút **Chỉnh sửa** hoặc thao tác đơn bằng nút rõ tên. |

Không nhất thiết phải tạo **cử chỉ y hệt** cho từng loại thiết bị; mục tiêu là cung cấp **cách đạt cùng kết quả công việc** và tránh yêu cầu đường đi hoặc phương thức nhập không cần thiết.

## 9. Kích hoạt trên thả nút thay vì gây hậu quả ngay khi nhấn xuống

Một điểm khác với khả năng dùng bàn phím là **tránh kích hoạt ngoài ý muốn** bằng con trỏ. Ví dụ xấu:

```html
<!-- Minh họa cách làm cần tránh -->
<div onpointerdown="xoaNgayLapTuc()">
  Xóa
</div>
```

Một hành động nguy hiểm được thực hiện ngay khi ngón tay hoặc nút chuột **vừa nhấn xuống** có thể khiến người dùng không còn cơ hội di chuyển ra khỏi đích để hủy. Phần tử `div` cũng không tự là nút cho bàn phím.

Tốt hơn là dùng một nút thật, kích hoạt theo sự kiện `click` bình thường (thường là kích hoạt hoàn thành khi nhả nút), và cân nhắc bước xác nhận cho thao tác mất dữ liệu:

```html
<form action="/xoa-ban-nhap" method="post">
  <button type="submit">
    Xóa bản nháp
  </button>
</form>
```

Trong ứng dụng thật, máy chủ phải xác thực quyền, bảo vệ POST và quyết định có cần trang/modal xác nhận. **Ví dụ chỉ mô tả ngữ nghĩa hành động**, không thực hiện xóa khi không có backend. Tránh xử lý cùng một thao tác ở cả `pointerdown` và `click` để không gây tác vụ hai lần.

## 10. Biểu mẫu: nhãn và lỗi không chỉ là dấu sao, màu đỏ hay vị trí

Một biểu mẫu có các trường bắt buộc nên **nói rõ điều kiện bằng chữ**:

```html
<label for="email">Email liên hệ (bắt buộc)</label>
<input id="email" name="email" type="email" required>
```

Không nên chỉ dùng dấu sao màu đỏ rồi ghi “Các trường màu đỏ phải điền”. Khi phóng to, dùng chế độ tương phản khác hoặc trình đọc màn hình, người dùng vẫn cần biết trường nào bắt buộc.

### Nhóm radio có `fieldset` và `legend`

```html
<fieldset>
  <legend>Hình thức học (bắt buộc)</legend>

  <label>
    <input type="radio"
           name="hinh-thuc"
           value="tu-hoc"
           required>
    Tự học
  </label>

  <label>
    <input type="radio"
           name="hinh-thuc"
           value="co-huong-dan">
    Có hướng dẫn
  </label>
</fieldset>
```

Người dùng không phải “chọn vòng tròn phía trên”: họ chọn phương án **Tự học** hoặc **Có hướng dẫn** theo nhãn. Cả chuột, bàn phím và công nghệ hỗ trợ đều có điểm tựa là cấu trúc câu hỏi.

### Thông báo lỗi bằng chữ

Giả sử máy chủ đã phát hiện địa chỉ email sai:

```html
<label for="email-loi">Email liên hệ (bắt buộc)</label>
<p id="goi-y-email">Ví dụ: ban@example.org</p>
<p id="loi-email">
  Lỗi: Hãy nhập địa chỉ email hợp lệ.
</p>
<input
  id="email-loi"
  name="email"
  type="email"
  value="khong-hop-le"
  required
  aria-invalid="true"
  aria-describedby="goi-y-email loi-email">
```

Người dùng có thể hiểu lỗi **không cần phân biệt màu viền**. `aria-invalid="true"` chỉ được dùng khi trường đang được xác định không hợp lệ; khi lỗi đã được sửa, giao diện phải cập nhật trạng thái và thông báo tương ứng.

Với form dài, có thể thêm **tổng hợp lỗi** có danh sách liên kết tới các trường sai. Nếu chỉ có lời “Xem lỗi màu đỏ ở bên phải”, người dùng không biết trường nào phải sửa hoặc cách điều hướng đến đó.

## 11. Hướng dẫn, thông báo và âm thanh cần có phương án văn bản

Âm thanh có thể bổ sung tín hiệu như:

- “Đã lưu thành công.”
- “Có lỗi khi tải tài liệu.”
- “Đã nhận đủ câu trả lời.”

Nhưng nếu trạng thái **chỉ được phát qua tiếng bíp**, người dùng không nghe được hoặc đang ở môi trường tắt tiếng sẽ không biết điều gì xảy ra. Hãy có **thông báo bằng chữ**:

```html
<p role="status" id="trang-thai-luu">
  Bản nháp đã được lưu thành công.
</p>
```

Nếu trạng thái thay đổi động qua JavaScript, phần tử trạng thái được thiết kế đúng có thể giúp công nghệ hỗ trợ nhận biết thông điệp mới. Đừng liên tục phát tất cả nội dung qua live region mỗi khi người dùng gõ; chỉ thông báo những thay đổi hữu ích.

**Không giả mạo kết quả:** chỉ hiển thị “Đã lưu thành công” sau khi nhận xác nhận đáng tin từ quy trình lưu thật. Một nút vừa được nhấn hoặc một thanh tiến độ đầy không phải bằng chứng dữ liệu đã được máy chủ lưu.

### Video hoặc âm thanh hướng dẫn thao tác

Nếu một video nói “Nhấn nút ở góc dưới bên phải” mà không cho tên nút, hãy bổ sung lời dẫn rõ trong **lời thuyết minh, phụ đề hoặc văn bản kèm theo**: “Chọn nút **Gửi câu trả lời**”. Những tài liệu đa phương tiện có thể cần phụ đề, bản phiên âm hoặc mô tả âm thanh theo loại nội dung và tiêu chí tương ứng.

Với hình minh họa, `alt` hữu ích cho ảnh mang thông tin; nhưng không nên đặt **toàn bộ hướng dẫn duy nhất trong ảnh** rồi mặc định mọi người đều đọc được. Các bước quan trọng nên có văn bản HTML chính thức để tìm kiếm, phóng to, dịch hoặc dùng trình đọc màn hình.

## 12. Đặc điểm cảm giác có thể là thông tin bổ sung, không phải nguồn duy nhất

Thiết kế không phụ thuộc cảm giác **không có nghĩa phải xóa hết màu, hình và bố cục**.

Ví dụ kết quả kiểm tra:

```html
<p class="ket-qua-dung">
  <strong>Đúng:</strong>
  Bạn đã chọn thẻ <code>&lt;label&gt;</code> để đặt tên điều khiển.
</p>

<p class="ket-qua-sai">
  <strong>Cần sửa:</strong>
  Hãy liên kết thuộc tính <code>for</code> với <code>id</code>.
</p>
```

CSS có thể làm dòng **Đúng** màu xanh và dòng **Cần sửa** màu đỏ, nhưng **chữ vẫn truyền đạt kết quả** khi người dùng không phân biệt màu.

Tương tự:

- Nút **Lưu** có thể màu xanh, miễn là nhãn của nó rõ ràng.
- Một bước có thể được đánh số **1, 2, 3** và đặt vị trí tương ứng, nhưng hướng dẫn nên nêu tên bước chứ không chỉ “ô thứ hai từ bên trái”.
- Một biểu đồ có thể dùng màu khác nhau; các nhóm dữ liệu cần cách phân biệt khác phù hợp (nhãn, đường nét, bảng dữ liệu hoặc giải thích).
- Có thể dùng biểu tượng cảnh báo bên cạnh lỗi, nhưng lỗi phải có chữ mô tả.

Điểm chính là **kết hợp nhiều dấu hiệu**, để người dùng không bị loại khỏi tác vụ khi thiếu một cách nhận biết.

## 13. Ví dụ HTML hoàn chỉnh: bài tập không phụ thuộc chuột

Ví dụ này minh họa một trang học tập có **liên kết bỏ qua điều hướng**, nội dung hướng dẫn rõ bằng chữ, một phần giải thích bằng `details`, một nhóm radio có nhãn và một nút gửi biểu mẫu gốc. Người dùng không cần kéo thả hoặc tìm nút theo màu/vị trí để hoàn thành.

Bạn có thể lưu thành `index.html` và mở trong trình duyệt để kiểm tra bàn phím. **Đường dẫn `/kiem-tra-cau-tra-loi` chỉ là endpoint minh họa**; trang HTML tĩnh không tự chấm điểm. Muốn nhận và chấm điểm, máy chủ phải thực hiện xử lý yêu cầu.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bài tập HTML dùng được không cần chuột</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 52rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }

    .bo-qua {
      position: absolute;
      top: -5rem;
      left: 1rem;
      padding: 0.5rem;
      background: white;
    }

    .bo-qua:focus {
      top: 1rem;
      z-index: 10;
    }

    nav a { margin-inline-end: 1rem; }

    fieldset {
      border: 1px solid #777;
      margin-block: 1rem;
      padding: 1rem;
    }

    fieldset label {
      display: block;
      margin-block: 0.6rem;
    }

    button {
      padding: 0.65rem 1rem;
      min-height: 2.75rem;
      font: inherit;
    }

    button:focus-visible,
    a:focus-visible,
    input:focus-visible,
    summary:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <a class="bo-qua" href="#noi-dung-chinh">
    Bỏ qua điều hướng, tới nội dung chính
  </a>

  <header>
    <h1>Bài tập: chọn phần tử HTML phù hợp</h1>
    <p>
      Bạn có thể làm bài bằng chuột, cảm ứng hoặc bàn phím.
      Không cần phân biệt màu hay kéo thả.
    </p>
    <nav aria-label="Điều hướng bài học">
      <a href="#huong-dan">Hướng dẫn</a>
      <a href="#cau-hoi">Câu hỏi</a>
      <a href="#tham-khao">Giải thích thêm</a>
    </nav>
  </header>

  <main id="noi-dung-chinh" tabindex="-1">
    <section aria-labelledby="huong-dan">
      <h2 id="huong-dan">Hướng dẫn</h2>
      <p>
        Đọc câu hỏi và chọn một đáp án có nhãn.
        Dùng Tab để tới các điều khiển; thao tác chọn
        radio theo hành vi bàn phím của trình duyệt.
        Sau đó chọn nút Gửi câu trả lời.
      </p>
    </section>

    <section id="cau-hoi" aria-labelledby="cau-hoi-title">
      <h2 id="cau-hoi-title">Câu hỏi</h2>

      <form action="/kiem-tra-cau-tra-loi" method="post">
        <fieldset>
          <legend>
            Phần tử nào dùng để thực hiện một hành động
            trong trang và có hỗ trợ bàn phím mặc định?
          </legend>

          <label>
            <input type="radio"
                   name="dap-an"
                   value="div"
                   required>
            div có onclick
          </label>

          <label>
            <input type="radio"
                   name="dap-an"
                   value="button">
            button
          </label>

          <label>
            <input type="radio"
                   name="dap-an"
                   value="span">
            span có cursor: pointer
          </label>
        </fieldset>

        <button type="submit">
          Gửi câu trả lời
        </button>
      </form>
    </section>

    <section id="tham-khao" aria-labelledby="tham-khao-title">
      <h2 id="tham-khao-title">Giải thích thêm</h2>
      <details>
        <summary>Vì sao nên dùng button?</summary>
        <p>
          Nút HTML gốc có ngữ nghĩa hành động, có thể
          nhận focus và được kích hoạt bằng bàn phím.
          Một div có onclick không tự có các hành vi đó.
        </p>
      </details>
    </section>

    <p>
      Đây là trang ví dụ. Việc chấm điểm và thông báo
      kết quả cần máy chủ tại đường dẫn đã khai báo.
    </p>
  </main>
</body>
</html>
```

### Phân tích trang mẫu

1. **Cấu trúc HTML rõ ràng:** `header`, `nav`, `main`, `section`, `h1`/`h2` diễn đạt các vùng nội dung.
2. **Không có lời “chọn ô tròn bên dưới màu xanh”:** câu hỏi và từng phương án có văn bản.
3. **Có `fieldset` và `legend`:** người dùng hiểu nhóm radio là một câu hỏi.
4. **Có `button type="submit"`:** hành động gửi dùng cơ chế HTML gốc, không cần một `div` giả nút.
5. **Có `required`:** form bình thường có thể chặn việc gửi khi chưa có lựa chọn.
6. **Có `details`/`summary`:** phần giải thích mở được mà không cần mã JavaScript.
7. **Có dấu hiệu focus:** CSS bổ sung outline; nếu CSS không tải, trình duyệt vẫn có hành vi native.
8. **Có liên kết bỏ qua điều hướng:** hỗ trợ người dùng bàn phím tới nội dung chính nhanh hơn.
9. **Không có backend giả:** người học vẫn kiểm thử được nhãn, Tab, radio, mở details và kiểm tra bắt buộc; chỉ việc lưu/chấm điểm cần triển khai máy chủ.

### Ba cách thử trực tiếp

**Thử 1 — Không dùng chuột:** mở trang, nhấn Tab/Shift+Tab để tìm liên kết, radio và nút gửi. Dùng phím thích hợp chọn **button**. Mở phần **Vì sao nên dùng button?** bằng bàn phím.

**Thử 2 — Tắt CSS:** nhãn và thứ tự đọc vẫn xuất hiện; radio và details vẫn có hành vi native. Không có bước nào bắt buộc phải phân biệt một màu để biết đáp án.

**Thử 3 — Tắt JavaScript:** vẫn có thể đọc nội dung, chọn đáp án, thao tác biểu mẫu và mở giải thích. Chức năng POST chỉ hoàn tất khi endpoint xử lý thật sự tồn tại; không được coi lỗi gửi mạng là lỗi khả năng truy cập của riêng radio.

## 14. Cải tiến bằng JavaScript: khi thật sự cần hành vi bổ sung

Không phải mọi tương tác đều có thể giải quyết bằng HTML khai báo. Có những chức năng cần JavaScript, chẳng hạn cập nhật tức thì thứ tự của một danh sách trên trang mà không điều hướng. Khi đó, hãy tiếp tục tuân thủ **mô hình thao tác không phụ thuộc chuột**.

Giả sử có một nút đổi trạng thái trợ giúp:

```html
<button type="button"
        id="bat-huong-dan"
        aria-expanded="false"
        aria-controls="huong-dan-phu">
  Hiện hướng dẫn phụ
</button>

<div id="huong-dan-phu" hidden>
  <p>
    Dùng Tab để tìm nút Gửi câu trả lời
    và kích hoạt bằng Enter hoặc Space.
  </p>
</div>
```

```js
const button = document.querySelector("#bat-huong-dan");
const panel = document.querySelector("#huong-dan-phu");

button.addEventListener("click", () => {
  const mo = panel.hidden;
  panel.hidden = !mo;
  button.setAttribute("aria-expanded", String(mo));
  button.textContent = mo
    ? "Ẩn hướng dẫn phụ"
    : "Hiện hướng dẫn phụ";
});
```

Mẫu này dùng **nút thật**, nên listener `click` hoạt động qua kích hoạt native bằng chuột lẫn bàn phím. `aria-expanded` được cập nhật đồng bộ với trạng thái `hidden`; văn bản nút cũng phản ánh hành động tiếp theo.

Tuy nhiên, nếu **hướng dẫn này quan trọng để dùng giao diện**, việc giấu toàn bộ trong một `div hidden` phụ thuộc JavaScript là lựa chọn yếu: khi script lỗi, người dùng không mở được. Trong trường hợp đó, **ưu tiên `details` hoặc để hướng dẫn hiển thị mặc định**. Mẫu JavaScript trên chỉ thích hợp cho nội dung **bổ sung**, không phải con đường duy nhất để hoàn thành tác vụ.

### Đừng tự tạo cạm bẫy bàn phím

Một widget dùng JavaScript có thể chiếm focus hoặc bắt mọi phím `keydown`. Nếu bạn chặn Tab, Escape hoặc các phím điều hướng mà không cung cấp cách thoát, người dùng có thể mắc kẹt. Hãy:

- Tránh `event.preventDefault()` trên mọi lần nhấn Tab.
- Không bắt Enter/Space trên `button` rồi đồng thời xử lý `click` gây thao tác kép.
- Giữ thứ tự DOM hợp lý; tránh gán `tabindex` dương để sửa lỗi bố cục.
- Dọn listener nếu component bị tháo khỏi DOM.
- Thử các trường hợp focus đang ở phần tử sắp bị ẩn, xóa hoặc cập nhật.

## 15. Trường hợp đặc biệt: điều khiển bằng giọng nói và công nghệ hỗ trợ

Khi một người dùng nói tên điều khiển để kích hoạt, **nhãn nhìn thấy** và **tên truy cập được** nên tương thích.

Ví dụ không nên:

```html
<!-- Nhãn người dùng nhìn thấy khác hẳn tên được công bố -->
<button type="button" aria-label="Bắt đầu quy trình">
  Lưu
</button>
```

Người nhìn thấy chữ “Lưu” nhưng công cụ điều khiển bằng giọng nói có thể tìm theo tên “Bắt đầu quy trình”. Tốt hơn là dùng:

```html
<button type="button">Lưu</button>
```

hoặc, nếu cần tên đầy đủ hơn nhưng vẫn khớp văn bản:

```html
<button type="button" aria-label="Lưu bản nháp">
  Lưu
</button>
```

Ở ví dụ thứ hai, tên truy cập được **chứa** nhãn nhìn thấy “Lưu”, giúp đồng bộ hơn. Tuy nhiên, nếu không có lý do đặc biệt, để văn bản nút tự tạo tên truy cập được thường đơn giản nhất.

Ngoài bàn phím và giọng nói, hãy cân nhắc **công tắc (switch devices)**, điều khiển cảm ứng với độ chính xác hạn chế và người dùng phóng to trang. Đích bấm quá nhỏ, các nút xếp sát nhau hoặc điều khiển chỉ xuất hiện khi hover có thể khó sử dụng. Kích thước đích chạm và khoảng cách giữa các đích cần được đánh giá theo tiêu chí áp dụng, không chỉ dựa vào việc giao diện vẫn “bấm được” bằng chuột.

## 16. Kịch bản kiểm thử khả năng tiếp cận

Một checklist cần kiểm tra cả **hướng dẫn lẫn thao tác thật**:

| Kịch bản | Câu hỏi cần trả lời |
| --- | --- |
| Không nhìn màu | Có thể biết trường lỗi, hành động chính và trạng thái chỉ bằng chữ hoặc dấu hiệu khác không? |
| Đọc nội dung tuyến tính | Hướng dẫn còn đúng khi không nhìn vị trí “trái”, “phải”, “trên”, “dưới” không? |
| Chỉ dùng bàn phím | Mọi điều khiển thiết yếu trong phạm vi yêu cầu đều tìm, kích hoạt và thoát được? |
| Focus hiển thị | Luôn nhìn thấy vị trí focus; nó có bị thanh cố định che hoàn toàn không? |
| Bàn phím với dialog | Mở/đóng được, không Tab vào nền inert, không mắc kẹt, focus trở lại hợp lý? |
| Không dùng hover | Giải thích, tùy chọn và menu quan trọng vẫn mở được? |
| Không thể kéo thả | Có nút hoặc phương án đạt cùng kết quả sắp xếp/chọn? |
| Chỉ chạm một ngón | Các thao tác cần cử chỉ phức tạp có lựa chọn đơn giản theo tiêu chí áp dụng? |
| Điều khiển bằng giọng nói | Tên truy cập được có khớp nhãn nhìn thấy không? |
| Không nghe âm thanh | Trạng thái hoàn tất, lỗi và bước tiếp theo có bằng chữ không? |
| Tắt CSS | HTML vẫn có cấu trúc, nhãn, liên kết và thông báo rõ? |
| Tắt JavaScript | Các chức năng cốt lõi có đường HTML/endpoint thay thế? |
| Thu phóng/màn hình nhỏ | Nội dung còn đọc được, các nút không che lẫn nhau, focus không bị mất? |
| Mạng chậm hoặc yêu cầu lỗi | Có thông báo thực tế về trạng thái, không báo thành công khi chưa được xác nhận? |

### Quy trình thử bàn phím gợi ý

1. Tải trang, **không chạm vào chuột**.
2. Nhấn Tab cho tới từng liên kết, nút, radio, checkbox, select, textarea và phần tử summary.
3. Đọc **tên** điều khiển, không cố tìm theo màu/hình dạng.
4. Kích hoạt bằng phím phù hợp, xác nhận nội dung hoặc trạng thái thay đổi.
5. Thử Tab và Shift+Tab để thoát; quan sát nơi focus đến.
6. Thử phần nội dung phụ có thể mở/đóng và kiểm tra khi focus quay lại.
7. Nếu có chức năng sắp xếp, hoàn thành bằng **nút thay thế**, không dùng kéo.
8. Thử ít nhất một trình đọc màn hình và một thiết bị cảm ứng phù hợp với đối tượng người dùng.

**Lưu ý:** kiểm tra bằng công cụ tự động có thể phát hiện thiếu nhãn hoặc tên truy cập được, nhưng không đủ để kết luận một hướng dẫn “bên trái” có thể hiểu được khi giao diện đổi bố cục, hoặc một thao tác kéo có lựa chọn tương đương. **Kiểm thử thủ công theo nhiệm vụ** vẫn rất quan trọng.

## 17. Các lỗi thường gặp và cách sửa

| Lỗi thường gặp | Tác động | Cách sửa |
| --- | --- | --- |
| “Nhấp nút đỏ bên phải” | Phụ thuộc màu và vị trí. | “Chọn **Gửi phản hồi**.” |
| “Chọn hình tam giác” | Phụ thuộc hình dạng. | Đặt tên chức năng, ví dụ “Mở giải thích”. |
| Thông báo lỗi chỉ có viền đỏ | Người không phân biệt màu hoặc không nhìn màn hình khó biết lỗi. | Có thông điệp chữ cạnh trường, liên kết với nhãn. |
| Kết quả chỉ qua âm thanh | Người tắt tiếng hoặc không nghe được không biết trạng thái. | Hiển thị trạng thái bằng văn bản, âm thanh là bổ sung. |
| Dùng `div onclick` làm nút | Không tự có Tab, Enter/Space, tên và vai trò nút. | Dùng `button` native. |
| Dùng nút giả để điều hướng | Mất chức năng liên kết gốc khi script lỗi. | Dùng `<a href>` cho điều hướng. |
| Dùng `cursor: pointer` và nghĩ đã hỗ trợ bàn phím | Chỉ thay con trỏ chuột. | Dùng phần tử tương tác native và kiểm tra focus. |
| Xóa mọi outline focus | Người dùng bàn phím không biết đang ở đâu. | Giữ hoặc thay bằng chỉ báo focus rõ ràng. |
| Đặt `tabindex` dương hàng loạt | Thứ tự focus khó dự đoán. | Sắp DOM theo thứ tự hợp lý. |
| Chỉ hiện nội dung khi `:hover` | Người dùng cảm ứng/bàn phím có thể không truy cập được. | Dùng `details` hoặc nút mở có trạng thái và khả năng đóng. |
| Sắp xếp chỉ bằng `draggable` | Không có đường thay thế không kéo. | Thêm nút Đưa lên/Đưa xuống hoặc chọn vị trí. |
| Xóa ngay ở `pointerdown` | Khó hủy thao tác nhầm. | Dùng nút thật, kích hoạt khi hoàn thành và xác nhận khi cần. |
| Một chữ cái tắt luôn chiếm phím nhập | Xung đột nhập liệu và công nghệ hỗ trợ. | Tránh hoặc thiết kế phím tắt theo quy tắc phù hợp, cho tắt/đổi khi cần. |
| `aria-label` khác hoàn toàn chữ trên nút | Gây khó cho điều khiển bằng giọng nói. | Để tên truy cập được chứa nhãn nhìn thấy. |
| Dùng `aria-modal` để giả lập modal | ARIA không tạo inert hoặc giữ focus. | Dùng hành vi modal thật như `dialog.showModal()`. |
| Hướng dẫn thiết yếu nằm trong `div hidden` chỉ mở bằng JS | Script lỗi làm mất đường tiếp cận. | Hiện sẵn hoặc dùng HTML khai báo như `details`. |
| Chỉ kiểm tra bằng chuột | Bỏ sót focus, phím, hover, drag và điều khiển thay thế. | Kiểm thử theo các kịch bản nhiều phương thức nhập. |

## 18. Bài tập thực hành

### Bài 1: Viết lại hướng dẫn

Một trang có ba câu:

1. “Nhấp vào nút xanh ở góc dưới bên phải.”
2. “Điền tất cả các ô có viền đỏ.”
3. “Khi nghe âm báo, nhấn nút có hình tam giác.”

Hãy viết lại bằng **tên hành động và tên trường**. Bạn có thể giả định nút lần lượt là **Lưu bản nháp** và **Tiếp tục**, hai trường lỗi là **Email** và **Mô tả sự cố**. Nêu vì sao câu mới vẫn đúng khi giao diện đổi bố cục.

### Bài 2: Chuyển từ `div onclick` sang HTML có ngữ nghĩa

Đoạn mã:

```html
<div onclick="moChiTiet()" class="nut">Mở chi tiết</div>
```

Hãy viết một cách triển khai bằng phần tử native. Nếu chỉ cần mở nội dung giải thích, hãy thử phương án **không cần JavaScript**. Nêu hai vấn đề bàn phím của phiên bản ban đầu.

### Bài 3: Kiểm tra bàn phím và focus

Một trang có liên kết, ô nhập, nút Gửi và nút Mở giải thích. CSS áp dụng `*:focus { outline: none; }`; nút Mở giải thích là `span onclick`. Hãy lập danh sách ít nhất năm thay đổi hoặc thử nghiệm để người dùng không cần chuột.

### Bài 4: Thiết kế phương án thay thế kéo thả

Một bài học yêu cầu sắp xếp ba bước **Mở tài liệu**, **Kiểm tra liên kết**, **Gửi kết quả** bằng thao tác kéo. Hãy đề xuất giao diện có các nút đưa mục lên/xuống hoặc một cách chọn vị trí. Nêu tên nút nên viết thế nào, cách thông báo kết quả và việc phải xử lý ở server nếu dùng HTML form.

### Bài 5: Nhãn cho nút biểu tượng

Một nút chỉ chứa ký tự `×` và có `title="Xóa"`. Hãy cải thiện để người dùng biết **đối tượng nào** sẽ bị xóa, không cần suy từ hình dạng hoặc vị trí. Giải thích vấn đề khi tên truy cập được khác hẳn nhãn nhìn thấy.

### Bài 6: Kiểm tra hướng dẫn biểu mẫu

Một form có hai radio nhưng không có `fieldset/legend` và hướng dẫn “Chọn hình tròn ở phía trên để học trực tuyến”. Hãy viết lại với nhãn **Trực tuyến**, **Trực tiếp**, tên nhóm **Hình thức học** và thuộc tính `required` thích hợp.

### Bài 7: Hover-only và JavaScript lỗi

Một đoạn giải thích chỉ được hiện khi `:hover` vào dấu hỏi. Hãy đề xuất hai lựa chọn HTML có thể dùng tốt hơn cho người dùng bàn phím/cảm ứng. Với lựa chọn có JavaScript, cần thiết kế fallback thế nào để nội dung quan trọng không biến mất?

### Bài 8: Phân biệt các nhóm tiêu chí WCAG

Trong từng trường hợp dưới đây, hãy nêu **vấn đề chính** và ít nhất một tiêu chí có liên quan:

1. Hướng dẫn chỉ nói “Nhấn nút màu đỏ bên phải”.
2. Một hộp công cụ không thể thao tác bằng bàn phím.
3. Người dùng có focus nhưng dấu hiệu focus bị CSS xóa.
4. Chức năng sắp xếp chỉ dùng kéo thả.
5. Thông báo “Lưu thành công” chỉ là tiếng bíp.

### Bài 9: Kiểm tra một trang hoàn chỉnh

Dùng ví dụ HTML ở phần 13. Hãy thực hiện các tác vụ sau:

1. Chỉ dùng bàn phím để tới nội dung chính.
2. Chọn phương án **button**.
3. Mở/đóng phần giải thích thêm.
4. Thử gửi khi chưa chọn phương án để xem native validation.
5. Tắt JavaScript, rồi tắt CSS để phân biệt hành vi cốt lõi với cách trình bày.

Ghi lại những thao tác vẫn hoạt động và chỉ ra đâu là phần cần **máy chủ** nếu muốn chấm điểm.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Có thể viết: (1) “Chọn **Lưu bản nháp**”; (2) “Nhập **Email** hợp lệ và bổ sung **Mô tả sự cố**”; (3) “Khi thông báo **Sẵn sàng tiếp tục** xuất hiện, chọn **Tiếp tục**”. Các hướng dẫn dựa vào tên và trạng thái bằng chữ, không phụ thuộc màu, vị trí hay âm thanh.

**Bài 2:** Nếu có hành động thực sự, dùng `<button type="button">Mở chi tiết</button>` với xử lý tương ứng. Nếu chỉ mở phần giải thích, dùng:

```html
<details>
  <summary>Mở chi tiết</summary>
  <p>Thông tin bổ sung...</p>
</details>
```

`div onclick` thiếu ngữ nghĩa nút và không tự có focus/Enter/Space.

**Bài 3:** Đổi `span onclick` thành `button`; bỏ CSS xóa outline hoặc tạo `:focus-visible` rõ; thử Tab/Shift+Tab và Enter/Space; đảm bảo thứ tự DOM hợp lý; kiểm tra nội dung giải thích mở/đóng và focus; thử với JavaScript tắt.

**Bài 4:** Dùng danh sách `ol` và nút **Đưa Bước kiểm tra liên kết lên**, **Đưa Bước kiểm tra liên kết xuống**... theo vị trí hợp lệ. Thông báo sau đổi: “Đã chuyển Bước kiểm tra liên kết lên vị trí 1”. Nếu dùng POST, server phải kiểm tra mục/hướng, cập nhật thứ tự, trả danh sách mới và xác nhận; các nút trong HTML tĩnh không tự thay đổi thứ tự.

**Bài 5:** Có thể dùng `<button type="button">Xóa bản nháp</button>` hoặc `<button type="button"><span aria-hidden="true">×</span> Xóa bản nháp</button>`. Khi chỉ có biểu tượng, phải có tên truy cập được rõ nghĩa và cần cân nhắc việc nhãn hiển thị không trùng tên cho điều khiển bằng giọng nói.

**Bài 6:** Ví dụ:

```html
<fieldset>
  <legend>Hình thức học (bắt buộc)</legend>
  <label>
    <input type="radio" name="hinh-thuc"
           value="truc-tuyen" required>
    Trực tuyến
  </label>
  <label>
    <input type="radio" name="hinh-thuc"
           value="truc-tiep">
    Trực tiếp
  </label>
</fieldset>
```

Nhóm có câu hỏi và nhãn lựa chọn, không cần “hình tròn phía trên”.

**Bài 7:** `details/summary` hoặc nút `button` mở popover khai báo (khi môi trường hỗ trợ), hoặc một vùng giải thích hiển thị ngay trong trang. Với JS, giữ nội dung thiết yếu trong HTML, tránh ẩn nó vĩnh viễn khi script chưa sẵn sàng.

**Bài 8:** (1) WCAG **1.3.3**, **1.4.1**; (2) **2.1.1**; (3) **2.4.7** (và đánh giá **2.4.11** nếu focus bị che); (4) **2.5.7**, đồng thời kiểm tra **2.1.1** đối với bàn phím; (5) **1.3.3** về hướng dẫn phụ thuộc âm thanh và yêu cầu thông báo truy cập được liên quan. Một trường hợp có thể liên quan nhiều tiêu chí, không nên gán chỉ một tiêu chí rồi bỏ qua hành vi khác.

**Bài 9:** Liên kết bỏ qua điều hướng, radio và `details` đều có hành vi native; nút Gửi có thể kích hoạt bằng bàn phím. `required` có thể chặn gửi khi chưa chọn radio. Không có JS, những hành vi này vẫn dùng được. Không có CSS, cấu trúc nội dung vẫn đọc được. Endpoint `/kiem-tra-cau-tra-loi` cần có máy chủ thật để tiếp nhận và chấm điểm.

</details>

## Tài liệu tham khảo

- [WCAG 2.2 — Sensory Characteristics (1.3.3)](https://www.w3.org/TR/WCAG22/#sensory-characteristics): hướng dẫn không chỉ dựa vào đặc điểm cảm giác.
- [W3C WAI — Understanding Sensory Characteristics](https://www.w3.org/WAI/WCAG22/Understanding/sensory-characteristics.html): cách diễn giải và ví dụ cho hướng dẫn.
- [WCAG 2.2 — Keyboard (2.1.1)](https://www.w3.org/TR/WCAG22/#keyboard): khả năng thao tác qua bàn phím.
- [WCAG 2.2 — Focus Visible (2.4.7)](https://www.w3.org/TR/WCAG22/#focus-visible): dấu hiệu focus.
- [WCAG 2.2 — Dragging Movements (2.5.7)](https://www.w3.org/TR/WCAG22/#dragging-movements): phương án thao tác không kéo.
- [WCAG 2.2 — Pointer Gestures (2.5.1)](https://www.w3.org/TR/WCAG22/#pointer-gestures): cử chỉ đa điểm và theo đường đi.
- [W3C WAI — Keyboard Compatibility](https://www.w3.org/WAI/perspective-videos/keyboard/): góc nhìn sử dụng bàn phím.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn và lỗi biểu mẫu.
- [MDN — `<button>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): hành vi nút native.
- [MDN — `<details>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details): nội dung mở rộng không cần JavaScript.

## Ghi nhớ

- **Không yêu cầu người dùng chỉ dựa vào màu, hình dạng, kích thước, vị trí, hướng hoặc âm thanh** để hiểu hướng dẫn hay thao tác.
- Hãy mô tả **tên chức năng và đối tượng**: “Chọn Gửi phản hồi” rõ ràng hơn “Nhấn nút xanh bên phải”.
- **Dùng HTML native:** `a href` cho điều hướng, `button` cho hành động, `label` và `fieldset/legend` cho biểu mẫu, `details/summary` cho phần giải thích có thể mở.
- **Bàn phím phải dùng được:** Tab/Shift+Tab, Enter/Space khi phù hợp, focus thấy rõ, không mắc kẹt hoặc bị lớp phủ che khuất.
- **Không làm hover, kéo thả, cử chỉ phức tạp hay âm thanh thành con đường duy nhất**; cung cấp phương án đạt cùng kết quả.
- **Lỗi và trạng thái phải có chữ**, không chỉ màu viền, biểu tượng hoặc tiếng bíp. Giữ tên truy cập được phù hợp nhãn hiển thị.
- **Kiểm tra ở nhiều điều kiện:** không chuột, phóng to, cảm ứng, trình đọc màn hình, CSS/JavaScript tắt và mạng chậm.
- **Progressive enhancement:** chức năng cốt lõi được thể hiện bằng HTML và endpoint phù hợp; JavaScript/CSS cải thiện trải nghiệm nhưng không được xóa đường đi cơ bản khi lỗi.

Trong **WEB_HTML**, khả năng tiếp cận không phải một lớp trang trí thêm sau khi viết xong giao diện. Nó bắt đầu từ việc **gọi đúng tên hành động, dùng đúng phần tử và cung cấp nhiều cách thao tác hợp lý**. Khi người dùng không buộc phải nhìn thấy một màu, rê chuột tới đúng vị trí hay thực hiện một cử chỉ phức tạp, tài liệu sẽ dễ dùng hơn với nhiều người và bền vững hơn trước các thay đổi về thiết bị, bố cục và tình trạng tải tài nguyên.
