# Đánh giá tính năng HTML mới bằng hành vi thực tế và phương án dự phòng

**Chương:** Tương thích HTML  
**Học phần:** WEB_HTML

Một nhóm xây trang học tập bằng các tính năng HTML hiện đại. Trình duyệt của người phát triển mở được một hộp thoại `<dialog>`, nút `popovertarget` hiện bảng trợ giúp, ô `type="date"` có bộ chọn lịch. Nhóm kiểm tra tài liệu tham khảo thấy tính năng “được hỗ trợ” rồi kết luận đã tương thích.

Nhưng trên một thiết bị khác:

- Nút mở hộp thoại được hiển thị nhưng bấm không có tác dụng.
- Ô ngày tháng trở thành ô văn bản thông thường; người dùng nhập ngày không đúng định dạng mà ứng dụng mong đợi.
- Một bảng thông tin có `popover` bị hiển thị như khối nội dung thông thường hoặc không xuất hiện đúng cách.
- Người dùng bàn phím mở được một lớp phủ nhưng không thoát ra được.
- Khi JavaScript hoặc một file polyfill tải lỗi, nội dung hướng dẫn biến mất.

Những lỗi trên cho thấy **“trình duyệt nhận biết cú pháp” chưa đủ để chứng minh một tính năng hoạt động đúng cho người dùng thật**.

Bài này đưa ra cách đánh giá tính năng HTML mới qua ba lớp bằng chứng:

1. **Hỗ trợ kỹ thuật:** tài liệu chuẩn, khả năng của môi trường đang chạy, API và thuộc tính.
2. **Hành vi thực tế:** người dùng có thể đọc, thao tác, nhập dữ liệu, gửi biểu mẫu, điều hướng và nhận phản hồi đúng không.
3. **Phương án dự phòng:** khi tính năng không được hỗ trợ hoặc tài nguyên bổ sung lỗi, tác vụ quan trọng còn một đường hoàn thành khác không.

Phạm vi gắn với **WEB_HTML**: viết tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận; tổ chức cấu trúc, liên kết, biểu mẫu và nội dung đa phương tiện; hiểu HTML parser, DOM và tải tài nguyên để trang không phụ thuộc mù quáng vào trình duyệt mới, mạng nhanh hoặc JavaScript luôn thành công.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tính hợp lệ theo chuẩn**, **hỗ trợ tính năng**, **hành vi quan sát được** và **khả năng hoàn thành tác vụ**.
2. Đọc thông tin tương thích từ tài liệu chuẩn/MDN/Can I Use mà không coi một dấu “Supported” là lời bảo đảm cho mọi nền tảng.
3. Chọn tính năng HTML dựa trên **nhu cầu người dùng**, rủi ro khi thiếu hỗ trợ và chi phí phương án dự phòng.
4. Sử dụng **feature detection** thích hợp hơn so với chỉ phân nhánh theo tên/phiên bản trình duyệt.
5. Phân biệt **kiểm tra sự tồn tại của API** với **kiểm tra hành vi**, đặc biệt cho biểu mẫu, focus và accessibility.
6. Đánh giá `<dialog>`, `<details>`, `popover`/`popovertarget`, `<input type="date">`, `loading="lazy"` và `inert` theo kịch bản.
7. Tổ chức **progressive enhancement**: nội dung/đường dùng cốt lõi có trước, tính năng nâng cao chỉ được kích hoạt khi đủ điều kiện.
8. Thiết kế **fallback**, cân nhắc polyfill và tránh tự tạo widget bàn phím khó dùng.
9. Dùng DevTools Elements/Console/Network, kiểm tra bằng chuột, bàn phím, công nghệ hỗ trợ và điều kiện tải chậm.
10. Xây dựng ma trận thử nghiệm, ghi bằng chứng và đặt tiêu chí chấp nhận thay vì kết luận chung chung “chạy được”.
11. Tạo một ví dụ HTML/CSS/JS chạy được, trong đó `<details>` là đường dùng cơ bản và `<dialog>` là cải tiến tùy khả năng.
12. Biết khi nào nên **không dùng tính năng mới** hoặc trì hoãn triển khai vì chưa có phương án dự phòng đủ tốt.

---

## 1. Tương thích HTML không phải một giá trị đúng/sai duy nhất

Trong thực tế, câu hỏi:

> “Trình duyệt X có hỗ trợ tính năng Y không?”

là **câu hỏi mở đầu**, chưa phải kết luận chất lượng.

Một tính năng có thể được hỗ trợ ở mức parser hoặc API nhưng vẫn có khác biệt về:

- Cách hiển thị.
- Tương tác chạm và chuột.
- Hành vi `Tab`, `Enter`, `Space`, `Escape`.
- Quản lý focus.
- Hiển thị lỗi validation.
- Mức độ công bố trong accessibility tree.
- Cách hoạt động khi JavaScript tắt hoặc một module lỗi.
- Cấu hình quyền riêng tư, chế độ tiết kiệm dữ liệu, phần mềm hỗ trợ.
- Phiên bản cũ trong một môi trường vẫn được người dùng sử dụng.

### 1.1. Bốn tầng cần đánh giá

| Tầng | Câu hỏi | Cách kiểm chứng |
| --- | --- | --- |
| **HTML conformance** | Markup có đúng quy tắc HTML không? | Validator, WHATWG HTML |
| **Khả năng nền tảng** | Trình duyệt có nhận API/thuộc tính không? | Tài liệu tương thích, feature detection |
| **Hành vi thực tế** | Tính năng hoạt động đúng luồng không? | Thử tương tác trên trình duyệt/thiết bị |
| **Khả năng sử dụng** | Người dùng bàn phím, công nghệ hỗ trợ, mạng yếu có hoàn thành tác vụ không? | Test hành vi, accessibility, fault injection |

Một trang có thể **hợp lệ** nhưng một API mới không được hỗ trợ trong môi trường người dùng. Ngược lại, trình duyệt có thể phục hồi HTML không hợp lệ và vẫn hiển thị, nhưng không có nghĩa markup đã đúng.

### 1.2. Ví dụ với thuộc tính HTML chưa được hỗ trợ

Giả sử trình duyệt gặp:

```html
<button
  type="button"
  popovertarget="help-panel"
>
  Mở trợ giúp
</button>

<div id="help-panel" popover>
  Nội dung trợ giúp.
</div>
```

Trong môi trường hỗ trợ Popover API tương ứng, đây có thể là một tương tác khai báo. Trong môi trường không hỗ trợ, trình duyệt có thể **bỏ qua ý nghĩa hành vi** của thuộc tính mà vẫn phân tích các phần tử HTML.

Hệ quả: **button vẫn tồn tại nhưng không có hành động như mong đợi**. Đây là một rủi ro UX cần kiểm thử và thiết kế fallback.

### 1.3. Tính năng mới không nhất thiết tốt hơn trong mọi tình huống

Một trang chỉ cần cho người đọc mở phần giải thích có thể dùng:

```html
<details>
  <summary>Giải thích thuộc tính href</summary>
  <p>href xác định đích của liên kết.</p>
</details>
```

Không cần modal phức tạp nếu nội dung đơn giản. Dùng tính năng mới có ích khi nó **giải quyết một nhu cầu cụ thể**, không chỉ để trang trông hiện đại.

---

## 2. Nguồn thông tin tương thích và giới hạn của chúng

Trước khi triển khai, có thể tham khảo:

- **WHATWG HTML Living Standard:** ngữ nghĩa và thuật toán theo chuẩn.
- **MDN Web Docs:** tài liệu phần tử/API, ví dụ, ghi chú compatibility.
- **Browser Compatibility Data (BCD):** thông tin hỗ trợ theo trình duyệt/phiên bản và phần tính năng.
- **Can I Use:** tra cứu khả năng hỗ trợ của các tính năng web.
- **Web Platform Tests (WPT):** các phép kiểm hành vi chuẩn giữa trình duyệt.
- **Tài liệu nhà cung cấp trình duyệt:** thay đổi triển khai và các giới hạn riêng.

### 2.1. Đọc bảng tương thích với câu hỏi đúng

Giả sử một tính năng được đánh dấu hỗ trợ từ một phiên bản nhất định. Vẫn cần biết:

1. **Phần nào** của tính năng được hỗ trợ: thuộc tính, phương thức, pseudo-class, event hay toàn bộ hành vi?
2. Mốc hỗ trợ áp dụng cho **desktop, mobile, webview** hay một engine cụ thể?
3. Có yêu cầu secure context, permission hoặc cài đặt đặc biệt không?
4. Dữ liệu có ghi hỗ trợ **một phần** hoặc lỗi đã biết không?
5. Người dùng của sản phẩm hiện nay thực sự chạy phiên bản nào?
6. Kết quả với **screen reader + browser** có đáp ứng tác vụ không?

Nếu không biết phân bố trình duyệt thực tế, đừng tự bịa tỷ lệ người dùng bị ảnh hưởng.

### 2.2. Một tên tính năng có thể bao gồm nhiều phần

Ví dụ Popover API liên quan đến:

- Thuộc tính HTML `popover`.
- Thuộc tính trên nút `popovertarget`.
- JavaScript methods `showPopover()`/`hidePopover()`/`togglePopover()`.
- CSS `:popover-open`.
- Focus, light dismiss, close request và top layer.
- Những hành vi accessibility liên quan tới invoker.

Trình duyệt hỗ trợ API chính không chứng minh **mọi mở rộng mới hơn** có mức hỗ trợ tương đương.

### 2.3. Không sao chép bảng hỗ trợ cố định vào thiết kế dài hạn

Các trình duyệt được cập nhật liên tục. Một bản ghi:

```text
Trình duyệt A: có
Trình duyệt B: không
```

nếu không có ngày kiểm tra, phạm vi tính năng và phiên bản thì rất dễ trở thành thông tin lỗi thời.

Hãy ghi:

```text
Tính năng: native dialog.showModal()
Nền tảng: trình duyệt/phiên bản được thử
Ngày thử: ngày thực tế
Kịch bản: mở, đóng, Escape, Tab, focus và không JS
Kết quả: PASS / PARTIAL / FAIL cùng bằng chứng
```

### 2.4. Chuẩn không thay phép thử sản phẩm

WHATWG mô tả **trình duyệt nên thực hiện gì**; phép thử thực tế cho biết **môi trường người dùng của sản phẩm đang thực hiện thế nào**.

Một widget đúng theo API có thể vẫn không phù hợp vì tương phản kém, label mơ hồ hoặc không có đường dự phòng khi tính năng bị vô hiệu hóa.

---

## 3. Quy trình quyết định trước khi dùng tính năng mới

Thay vì “có hỗ trợ thì dùng”, hãy đi theo một chuỗi câu hỏi.

### Bước 1 — Viết tác vụ của người dùng

Ví dụ:

> “Người học phải xem được hướng dẫn xác thực form và quay lại bài học.”

Tránh viết mục tiêu chỉ là:

> “Dùng `<dialog>`.”

Tính năng là **phương tiện**, không phải mục đích.

### Bước 2 — Xác định đường dùng cơ bản

Ví dụ:

```html
<section id="huong-dan">
  <h2>Hướng dẫn xác thực</h2>
  <p>Điền các trường bắt buộc trước khi gửi form.</p>
</section>
```

Đây là nội dung có thể đọc không phụ thuộc hộp thoại.

### Bước 3 — Xác định lợi ích của tính năng mới

Với `<dialog>`, lợi ích có thể gồm:

- Hành vi modal native khi dùng `showModal()`.
- Được đưa lên top layer.
- Cơ chế focus và đóng hộp thoại do nền tảng cung cấp.
- Hành vi tích hợp với `<form method="dialog">` trong các môi trường hỗ trợ.

Nhưng lợi ích phải được kiểm chứng trên đường dùng thật.

### Bước 4 — Đánh giá khi không có tính năng

Nếu thiếu `dialog.showModal()`, người dùng:

- Có còn đọc được hướng dẫn không?
- Có bị một nút “Mở hộp thoại” bấm vô dụng không?
- Có đường link hoặc phần nội dung thông thường thay thế không?

### Bước 5 — Chọn hình thức dự phòng

Các mức thường gặp:

1. **HTML native ít phụ thuộc hơn:** đoạn văn, link, `<details>`, form submit bình thường.
2. **Thay đổi UI theo feature detection:** chỉ hiển thị nút nâng cao khi API sẵn sàng.
3. **Polyfill đã kiểm chứng:** khi cần cùng hành vi và chấp nhận thêm JS.
4. **Không triển khai tính năng mới:** khi chi phí/khả năng tiếp cận của fallback vượt lợi ích.

### Bước 6 — Đặt tiêu chí chấp nhận

Ví dụ:

> Hướng dẫn phải đọc được khi JS bị chặn; nếu modal hiện ra, nút mở bằng bàn phím phải hoạt động; `Escape` hoặc nút Đóng đưa người dùng về giao diện chính; không mất focus hay dữ liệu form.

Tiêu chí này **đo được**, khác với “dialog hoạt động ổn”.

---

## 4. Feature detection: kiểm tra khả năng, đừng đoán trình duyệt

### 4.1. Không phụ thuộc cứng vào user agent

Một cách dễ sai:

```js
if (navigator.userAgent.includes("Chrome")) {
  // Mặc định có API
}
```

Tên/chuỗi user agent có thể bị thay đổi, rút gọn, giả lập hoặc không đại diện đầy đủ cho tính năng đang bật. Các trình duyệt cùng họ cũng có thể triển khai khác nhau theo phiên bản/thiết bị.

Cần ưu tiên **khả năng cụ thể mà code sắp dùng**.

### 4.2. Kiểm tra phương thức của `<dialog>`

```js
const probe = document.createElement("dialog");

const hasNativeModal =
  typeof probe.showModal === "function" &&
  typeof probe.close === "function";

console.log({ hasNativeModal });
```

Cách này ít gắn với tên trình duyệt hơn.

**Giới hạn:** Có phương thức không tự chứng minh mọi quy tắc focus, keyboard, CSS top layer và công nghệ hỗ trợ đều đạt yêu cầu.

### 4.3. Kiểm tra Popover API

```js
const supportsPopover =
  typeof HTMLElement !== "undefined" &&
  "popover" in HTMLElement.prototype &&
  typeof HTMLElement.prototype.showPopover === "function";

console.log({ supportsPopover });
```

Nếu bạn định dùng nút khai báo `popovertarget`, còn phải xét **hỗ trợ cơ chế invoker của nút**:

```js
const supportsInvoker =
  typeof HTMLButtonElement !== "undefined" &&
  "popoverTargetElement" in HTMLButtonElement.prototype;
```

Không suy rằng có phương thức JavaScript `showPopover()` luôn chứng minh **mọi** cú pháp invoker/ARIA state mới sẽ hoạt động như mong đợi.

### 4.4. Kiểm tra `type="date"` bằng giá trị được phản chiếu

```js
const probe = document.createElement("input");
probe.type = "date";

const recognizesDate = probe.type === "date";

console.log({ recognizesDate });
```

Trong môi trường không nhận giá trị `date`, `<input>` có thể rơi về hành vi giống `type="text"`.

Nhưng ngay cả khi `probe.type === "date"`, điều đó **không chứng minh** giao diện bộ chọn ngày giống nhau trên desktop/mobile, hay người dùng bàn phím có thao tác thuận tiện.

### 4.5. Kiểm tra `inert`

```js
const supportsInert =
  "inert" in HTMLElement.prototype;

console.log({ supportsInert });
```

Dù thuộc tính có sẵn, nếu đang xây giao diện modal, cần kiểm tra **focus management và khả năng tương tác**. Không chỉ gắn `aria-hidden="true"` để thay `inert`: hai cơ chế khác nhau.

### 4.6. Kiểm tra một HTML attribute bằng `getAttribute()` chưa đủ

```js
const el = document.createElement("div");
el.setAttribute("some-new-attribute", "");

console.log(el.hasAttribute("some-new-attribute"));
// true
```

Trình duyệt có thể giữ **thuộc tính bất kỳ** trên DOM ngay cả khi nó không có hành vi native tương ứng. Vì vậy, `hasAttribute()` đơn thuần không phải phép thử hỗ trợ tính năng.

### 4.7. Feature detection là điểm bắt đầu, không phải kết thúc

Một chương trình đạt:

```text
API có mặt: PASS
```

nhưng thử bàn phím thất bại:

```text
Mở được: PASS
Đóng bằng Escape: FAIL
Focus quay lại nút mở: FAIL
```

thì tính năng **chưa đạt tiêu chí của sản phẩm**, dù phép kiểm API thành công.

---

## 5. Ba loại phép thử cần phối hợp

### 5.1. Tĩnh: kiểm tra cú pháp và cấu trúc

Dùng validator để phát hiện:

- Thẻ lồng không hợp lệ.
- ID trùng.
- Thiếu `alt` ở ảnh.
- Thuộc tính dùng sai phần tử/giá trị.
- Form không có tên/label phù hợp.
- Các lỗi cú pháp có thể làm HTML parser sửa cấu trúc.

**Validator không kiểm tra hoàn chỉnh hành vi người dùng.**

### 5.2. Động: kiểm tra JavaScript/DOM

Ví dụ:

```js
const dialog = document.querySelector("#huong-dan-dialog");

console.log(dialog?.open);
console.log(document.activeElement);
```

Có thể dùng Elements kiểm tra attribute, Console kiểm tra API và Sources đặt breakpoint.

### 5.3. Theo tác vụ: kiểm tra trải nghiệm

Với một hộp thoại:

1. Dùng `Tab` tới nút mở.
2. Nhấn `Enter` hoặc `Space`.
3. Kiểm tra nội dung xuất hiện và có tên dễ hiểu.
4. Di chuyển bằng `Tab` qua những control thích hợp.
5. Nhấn `Escape` khi ngữ cảnh cho phép.
6. Kiểm tra focus sau khi đóng.
7. Thử chặn JS và reload: nội dung hướng dẫn còn đọc được không?
8. Thử mobile và công nghệ hỗ trợ.

Đây mới là đánh giá **tính tương thích theo hành vi**.

---

## 6. `<details>`: đường dùng đơn giản trước khi nâng cấp

Một phần giải thích ngắn thường phù hợp với `<details>` và `<summary>`.

```html
<details>
  <summary>Thế nào là HTML ngữ nghĩa?</summary>

  <p>
    HTML ngữ nghĩa dùng phần tử theo đúng vai trò nội dung,
    ví dụ heading, nav, main và button.
  </p>
</details>
```

### 6.1. Những điều cần thử

- Có nhìn thấy summary không?
- `Enter`/`Space` có mở đóng được không?
- Khi mở, nội dung có được đọc theo thứ tự đúng không?
- Khi JavaScript bị tắt, tương tác vẫn hoạt động không?
- Nếu trình duyệt cũ không có hành vi đóng/mở, **nội dung giải thích có còn hiển thị để đọc** không?
- CSS có vô tình ẩn summary hoặc outline focus không?

### 6.2. Một giới hạn của `<details>`

`<details>` là phần nội dung có thể thu gọn trong luồng trang. Nó không thay mọi chức năng modal, thông báo xác nhận quan trọng hoặc popup nhiều lựa chọn.

Hãy chọn **đúng ngữ nghĩa** cho tác vụ thay vì tự động dùng `<details>` như polyfill cho mọi trường hợp.

### 6.3. Đừng biến summary thành một nút thứ hai vô nghĩa

Nếu nội dung của `<summary>` đã là điều khiển mở/đóng, không cần thêm `<button>` lồng trong summary chỉ để tạo hành vi bấm. Các phần tử tương tác lồng nhau dễ gây khó hiểu khi kiểm tra bàn phím và accessible name.

---

## 7. `<dialog>`: hỗ trợ API chưa bảo đảm hành vi tốt

### 7.1. Mẫu modal native

```html
<button type="button" id="mo-hop-thoai">
  Xem hướng dẫn
</button>

<dialog id="hop-thoai" aria-labelledby="tieu-de-dialog">
  <h2 id="tieu-de-dialog">Hướng dẫn thao tác</h2>
  <p>Điền các trường bắt buộc trước khi gửi form.</p>

  <form method="dialog">
    <button type="submit">Đóng</button>
  </form>
</dialog>

<script>
  const nut = document.querySelector("#mo-hop-thoai");
  const hopThoai = document.querySelector("#hop-thoai");

  if (typeof hopThoai?.showModal === "function") {
    nut.addEventListener("click", () => {
      hopThoai.showModal();
    });
  }
</script>
```

Đây là ví dụ để hiểu API, **chưa có phương án dự phòng hoàn chỉnh** vì nút có thể hiển thị mà không hoạt động nếu môi trường không hỗ trợ hoặc script lỗi.

### 7.2. Tại sao phải dùng `showModal()` nếu thực sự cần modal?

`dialog.show()` và `dialog.showModal()` không cùng ngữ nghĩa:

- `show()` mở dialog **không modal**.
- `showModal()` mở dialog **modal** với hành vi top layer và hạn chế tương tác bên ngoài theo nền tảng.

Một `<div role="dialog">` tự xây **không tự có** toàn bộ hành vi modal native.

### 7.3. Kiểm tra focus và đóng

Một hộp thoại modal cần được thử:

- Focus đi tới vùng thích hợp sau khi mở.
- Người dùng bàn phím tìm được nút đóng.
- Không thể Tab tới các control bên ngoài như một trang bình thường khi modal đang mở.
- `Escape` hoạt động theo quy tắc trình duyệt/ứng dụng.
- Trạng thái sau khi đóng không làm mất focus hoặc dữ liệu đang nhập.
- Trình đọc màn hình nhận được tên dialog và các nội dung quan trọng.

Có thể có khác biệt thực tế giữa browser + assistive technology. Đừng chỉ dựa vào ảnh chụp hộp thoại đã mở.

### 7.4. Phương án dự phòng phù hợp

Nếu nội dung chỉ là **hướng dẫn**, bạn có thể đặt nó trong một `<details>` luôn tồn tại, còn modal chỉ là tiện ích thêm khi JavaScript và API hỗ trợ.

Nếu tác vụ là **xác nhận xóa dữ liệu thật**, không nên thay modal bằng một nút hành động nguy hiểm không có xác nhận hoặc tự động thực thi. Khi thiếu hỗ trợ, một **trang xác nhận thông thường** hoặc form server-side có thể phù hợp hơn.

### 7.5. Nút mở dialog nên xuất hiện khi đã sẵn sàng

```html
<button type="button" id="open-modal" hidden>
  Xem hướng dẫn dạng hộp thoại
</button>
```

Chỉ bỏ `hidden` khi API và listener đã được thiết lập thành công. Nếu script lỗi trước khi khởi tạo, nút nâng cao không làm người dùng hiểu nhầm rằng có chức năng không tồn tại.

---

## 8. Popover API: phát hiện và chọn fallback đúng tác vụ

### 8.1. Mẫu khai báo

```html
<button type="button" popovertarget="help">
  Trợ giúp
</button>

<div id="help" popover>
  <p>Đặt tên liên kết sao cho người đọc hiểu đích.</p>
</div>
```

Trong môi trường hỗ trợ, popover có cơ chế hiển thị/ẩn native. Với trạng thái `auto` thông thường, người dùng có thể đóng bằng cách tương tác bên ngoài hoặc cơ chế close request thích hợp.

### 8.2. Popover không mặc định là dialog modal

Một sai lầm là dùng `popover` rồi giả định:

- Nội dung ngoài popover tự trở thành inert.
- Focus luôn bị giữ trong popover.
- Trình đọc màn hình tự nhận mọi popover là `dialog`.

Popover tự thân **không cung cấp một role widget cụ thể** cho nội dung. Tác giả vẫn phải chọn phần tử ngữ nghĩa/ARIA phù hợp và kiểm tra focus.

Một bảng trợ giúp nhỏ thường khác với hộp thoại xác nhận giao dịch.

### 8.3. Trong trình duyệt không hỗ trợ, điều gì có thể xảy ra?

Phần tử có `popover` vẫn là phần tử HTML bình thường. Nếu browser không diễn giải thuộc tính, nội dung có thể **nằm trong luồng trang**, còn `popovertarget` không kích hoạt hành vi đặc biệt.

Nếu không thiết kế fallback, người dùng có thể gặp nút bấm vô dụng hoặc nội dung xuất hiện hai lần.

### 8.4. Fallback bằng nội dung thực trong trang

Một đường cơ bản đơn giản:

```html
<details>
  <summary>Trợ giúp viết liên kết</summary>

  <p>
    Dùng văn bản mô tả đích, ví dụ
    “Xem bài Biểu mẫu HTML”.
  </p>
</details>
```

Nếu cần thêm popover cho một thiết kế nâng cao, chỉ hiển thị điều khiển popover **sau khi xác nhận API và hành vi khởi tạo hợp lệ**. Không xóa đường `<details>` trước khi biết tính năng mới hoạt động.

### 8.5. Không gắn fallback bằng CSS đơn thuần khi tác vụ có trạng thái phức tạp

Một `div` được CSS làm nổi không tự có:

- Thứ tự focus hợp lý.
- Khả năng đóng bằng bàn phím.
- Quan hệ phù hợp giữa nút mở và nội dung.
- Hỗ trợ trình đọc màn hình.
- Hành vi top layer native.

Nếu không thể đáp ứng các yêu cầu tương ứng, hãy **giữ giải pháp đơn giản** thay vì tạo một polyfill thiếu ngữ nghĩa.

---

## 9. `<input type="date">`: được nhận diện chưa chắc nhập liệu tốt

### 9.1. HTML sử dụng date input

```html
<form action="/dang-ky" method="get">
  <label for="ngay-hoc">Ngày muốn học</label>

  <input
    id="ngay-hoc"
    name="ngay"
    type="date"
    min="2027-01-01"
    max="2027-12-31"
    required
  >

  <button type="submit">Gửi lựa chọn</button>
</form>
```

Trên môi trường hỗ trợ, giao diện chọn ngày có thể khác nhau theo browser, hệ điều hành và locale.

### 9.2. `value` không giống cách ngày được trình bày

Giá trị nội bộ và giá trị gửi của input ngày theo định dạng ngày chuẩn dạng:

```text
yyyy-mm-dd
```

Ví dụ:

```js
const ngay = document.querySelector("#ngay-hoc");
console.log(ngay?.value);
```

Nếu người dùng chọn ngày 20 tháng 3 năm 2027, `value` có thể là:

```text
2027-03-20
```

Trong khi UI có thể hiển thị theo định dạng ngày bản địa khác.

### 9.3. Môi trường không hỗ trợ có thể dùng text fallback

Một browser không nhận kiểu `date` có thể xử lý phần tử như một text input.

Điều này có thể là **dự phòng cấu trúc** hữu ích vì người dùng còn nhập được, nhưng cũng có rủi ro:

- Không có bộ chọn lịch native.
- `min`/`max` có thể không được áp dụng như validation của date input.
- Người dùng không biết định dạng máy chủ cần.
- Dữ liệu có thể không phải một ngày hợp lệ.

### 9.4. Có hướng dẫn độc lập với widget

```html
<label for="ngay-hoc">Ngày muốn học</label>

<p id="goi-y-ngay">
  Nếu nhập bằng bàn phím hoặc ô văn bản, dùng dạng
  YYYY-MM-DD, ví dụ 2027-03-20.
</p>

<input
  id="ngay-hoc"
  name="ngay"
  type="date"
  aria-describedby="goi-y-ngay"
  required
>
```

Dòng hướng dẫn này có thể giúp khi date input không được hỗ trợ; với native date control, người dùng vẫn thao tác theo UI bản địa, còn giá trị submit được chuẩn hóa.

### 9.5. Kiểm tra hành vi thật

- Có thể mở picker bằng bàn phím không?
- Có thể nhập hoặc chọn một ngày hợp lệ không?
- Value trả về có đúng định dạng không?
- `required`, `min`, `max` được thực thi thế nào?
- Lỗi được trình bày ra sao?
- Khi JS tắt, form còn gửi được không?
- Server có kiểm tra ngày không?

**Không dùng validation phía client làm bằng chứng duy nhất.** Server phải xác thực lại dữ liệu đầu vào theo quy tắc nghiệp vụ.

### 9.6. Feature detection mẫu

```js
const probe = document.createElement("input");
probe.type = "date";

const supported = probe.type === "date";
```

Đây là kiểm tra mức API; cần thêm test UX trên các trình duyệt mục tiêu. Đừng kết luận `supported === true` nghĩa date picker luôn phù hợp với mọi người dùng.

---

## 10. `inert`: hạn chế tương tác không giống ẩn nội dung

Thuộc tính `inert` dùng để chỉ định một vùng **không tương tác** theo cơ chế của nền tảng trong ngữ cảnh phù hợp.

Ví dụ:

```html
<div id="phan-phu" inert>
  <a href="/tai-lieu">Tài liệu phụ</a>
</div>
```

Khi inert được hỗ trợ, người dùng thường không tương tác/focus vào các hậu duệ phù hợp theo hành vi `inert`.

### 10.1. Không nhầm với `hidden`

- `hidden` thể hiện nội dung không cần được trình bày trong trạng thái hiện tại.
- `inert` nhắm vào việc **vô hiệu hóa tương tác và focus** với một vùng, không nhất thiết xóa/ẩn vùng đó trên màn hình.
- `aria-hidden` điều chỉnh cách nội dung được công bố cho công nghệ hỗ trợ, **không tự ngăn pointer/keyboard focus**.

Vì vậy, đặt `aria-hidden="true"` lên một vùng vẫn còn button có thể focus **không phải polyfill an toàn cho inert**.

### 10.2. Đánh giá theo hành vi

Nếu thiết kế dựa vào `inert`, hãy thử:

1. Tab có bỏ qua các control trong vùng không?
2. Pointer click có kích hoạt hành động trong vùng không?
3. Trình đọc màn hình có công bố vùng phù hợp không?
4. Khi bỏ `inert`, các control có hoạt động trở lại không?
5. Nếu API/thuộc tính không được hỗ trợ, trang có còn một cách an toàn để ngăn tác vụ không hợp lệ không?

Với modal phức tạp, ưu tiên dùng **native modal dialog** khi phù hợp thay vì tự kết hợp nhiều thủ thuật `inert`/ARIA thiếu kiểm chứng.

---

## 11. `loading="lazy"`: fallback có thể là tải sớm, không phải mất nội dung

Ví dụ ảnh ở cuối bài:

```html
<img
  src="/assets/vi-duoi-trang.webp"
  alt="Ảnh minh họa phần kết"
  loading="lazy"
  width="800"
  height="450"
>
```

Trong môi trường có lazy-loading native, trình duyệt có thể trì hoãn request cho tới khi điều kiện thích hợp.

Trong môi trường không hỗ trợ thuộc tính này, ảnh thường vẫn được xử lý như một `<img>` bình thường và **có thể tải sớm hơn**. Đó là sự suy giảm hiệu năng, nhưng nội dung không nhất thiết mất.

### 11.1. Điều cần kiểm tra

- Ảnh ở phần cuối trang có tải khi cuộn tới không?
- Khi JavaScript bị tắt, ảnh có thể xuất hiện theo thiết kế không?
- Ảnh có `alt`, width/height không?
- Ảnh quan trọng đầu trang có bị gắn `loading="lazy"` không?
- Có hiện tượng phần tử LCP bị tải muộn do lazy loading không?
- Trên kết nối chậm, nội dung văn bản có vẫn đọc được trước khi ảnh tới không?

### 11.2. Đừng dùng lazy cho mọi ảnh

Ảnh chủ đạo đầu trang thường không nên bị lazy-load mù quáng:

```html
<img
  src="/assets/hero.webp"
  alt="Minh họa cấu trúc HTML"
  width="1200"
  height="675"
  fetchpriority="high"
>
```

Cấu hình `fetchpriority="high"` cũng chỉ là một **gợi ý ưu tiên**; không tự bảo đảm LCP nhanh hơn.

### 11.3. Fallback đúng ở đây khác fallback của dialog

Nếu lazy loading không được hỗ trợ, ảnh có thể tải **sớm hơn** nhưng vẫn đọc được. Nếu dialog không được hỗ trợ, người dùng có thể **mất cách mở một tác vụ**. Mức độ rủi ro khác nhau, nên mức đầu tư fallback cũng khác nhau.

---

## 12. Progressive enhancement và graceful degradation

Hai khái niệm liên quan nhưng không hoàn toàn giống nhau.

### 12.1. Progressive enhancement: xây từ phần cơ bản

1. Viết HTML chứa nội dung và đường hành động chính.
2. Thêm CSS để cải thiện trình bày.
3. Thêm script/tính năng HTML mới để tăng trải nghiệm.
4. Chỉ bật tính năng mới khi điều kiện cần thiết đã đáp ứng.
5. Nếu lớp nâng cao hỏng, phần cơ bản vẫn có ích.

Ví dụ:

```html
<a href="/huong-dan">Xem hướng dẫn</a>
```

đã là một đường fallback tốt. Nếu JS thêm modal xem nhanh, **link gốc không nhất thiết phải bị loại bỏ**.

### 12.2. Graceful degradation: kiểm soát khi chức năng mất đi

Một ứng dụng đã có tính năng hiện đại có thể cần cách suy giảm:

- Popover không hỗ trợ → nội dung trợ giúp vẫn có trong luồng trang.
- Date picker không hỗ trợ → ô nhập văn bản kèm format help và kiểm tra ở server.
- Font web lỗi → font hệ thống.
- JS bundle lỗi → bài học HTML vẫn đọc được.
- Ảnh lỗi → `alt`/figcaption/đoạn mô tả.

### 12.3. Fallback không được đánh đổi bảo mật hoặc ý nghĩa nghiệp vụ

Ví dụ với nút xóa tài khoản, nếu thiếu modal xác nhận không nên **xóa ngay lập tức**.

Phương án dự phòng có thể là điều hướng tới **trang xác nhận riêng**, nơi server kiểm tra quyền và yêu cầu xác nhận rõ ràng.

Đường dự phòng phải **giữ nguyên tác vụ và mức an toàn**, không chỉ “có một nút hoạt động”.

### 12.4. Đường sử dụng chính nên tồn tại độc lập nếu khả thi

Một bài học HTML chỉ để đọc không cần chờ một component framework mới render toàn bộ nội dung. HTML server trả sẵn heading và link có thể bảo vệ khả năng tiếp cận khi JavaScript lỗi.

Điều này không loại bỏ SPA/framework; nó là yêu cầu thiết kế về **giá trị tối thiểu của trang**.

---

## 13. Fallback, polyfill và việc trì hoãn triển khai

### 13.1. Ba chiến lược lựa chọn

| Chiến lược | Khi phù hợp | Rủi ro chính |
| --- | --- | --- |
| HTML native đơn giản | Tác vụ có thể đáp ứng bằng link, form, details | Ít hiệu ứng nâng cao |
| Fallback có điều kiện | Tính năng mới chỉ là nâng cấp | Phải quản lý hai đường UX |
| Polyfill | Cần cùng API/hành vi trên môi trường cũ | Thêm JS, tải mạng, QA, bảo trì, security |

### 13.2. Polyfill không đồng nghĩa hỗ trợ native đầy đủ

Polyfill có thể bổ sung một API hoặc hành vi bằng JavaScript, nhưng phải kiểm thử:

- Accessibility name/role và keyboard.
- Focus và Escape.
- Top layer/stacking, scroll.
- Cấu trúc DOM được tạo/sửa.
- Cách xử lý nếu polyfill không tải.
- Tính an toàn khi cùng tồn tại với hỗ trợ native.
- Phiên bản và tính tin cậy của mã ngoài.

Đừng tải polyfill **vô điều kiện** nếu tính năng đã được trình duyệt hỗ trợ và việc làm đó gây xung đột.

### 13.3. Chỉ tải khi thiếu tính năng

Pseudocode:

```js
const dialogProbe = document.createElement("dialog");

if (typeof dialogProbe.showModal !== "function") {
  // Ứng dụng có thể chọn tải polyfill đã kiểm chứng.
  // Không tự bật UI mới trước khi tải/khởi tạo thành công.
}
```

Đây chỉ là hướng kiến trúc; chưa tạo ra một polyfill. Nếu không có polyfill đáng tin cậy, **giữ HTML fallback** là cách đúng.

### 13.4. Khi nào nên từ chối tính năng mới?

Cân nhắc không dùng khi:

- Không có lợi ích rõ với người dùng.
- Một tác vụ cốt lõi thất bại trong môi trường đang cần hỗ trợ.
- Polyfill nặng nhưng UX cải thiện ít.
- Không thể đáp ứng bàn phím/công nghệ hỗ trợ.
- Fallback làm thay đổi ý nghĩa nghiệp vụ.
- Môi trường webview đặc thù chưa thử được.
- Nguồn lực QA chưa đủ cho hai đường hành vi.

**Khả năng quyết định không dùng** cũng là một kỹ năng tương thích.

---

## 14. Thực hành ba tệp: nội dung cơ bản với `<details>`, modal là nâng cấp

Bài thực hành này tạo một trang có thể đọc **không cần JavaScript**. Nếu browser hỗ trợ `<dialog>` và file JS chạy thành công, người dùng có thêm cách xem hướng dẫn trong modal.

### 14.1. Cấu trúc

```text
demo-tuong-thich-html/
├── index.html
├── styles.css
└── enhance.js
```

Để thử tài nguyên qua Network, hãy dùng một HTTP server cục bộ phù hợp. Ví dụ không có backend; link fragment vẫn hoạt động trong cùng trang.

### 14.2. `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1"
  >
  <title>Đánh giá tương thích tính năng HTML</title>
  <meta
    name="description"
    content="Thực hành kiểm tra dialog và phương án dự phòng."
  >

  <link rel="stylesheet" href="./styles.css">
  <script src="./enhance.js" defer></script>
</head>

<body>
  <a class="skip-link" href="#noi-dung">
    Bỏ qua điều hướng
  </a>

  <header>
    <h1>Đánh giá tính năng HTML mới</h1>

    <nav aria-label="Điều hướng bài thực hành">
      <ul>
        <li><a href="#tieu-chi">Tiêu chí</a></li>
        <li><a href="#huong-dan">Hướng dẫn</a></li>
        <li><a href="#ngay-hoc">Ngày học</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung">
    <section id="tieu-chi">
      <h2>Tiêu chí lựa chọn</h2>

      <ol>
        <li>Tính năng phục vụ một tác vụ rõ ràng.</li>
        <li>Có kiểm tra hành vi, không chỉ API.</li>
        <li>Người dùng bàn phím thực hiện được.</li>
        <li>Khi không hỗ trợ, nội dung vẫn có đường đọc.</li>
      </ol>
    </section>

    <section id="huong-dan">
      <h2>Hướng dẫn</h2>

      <details id="huong-dan-co-ban">
        <summary>Đọc hướng dẫn ở ngay trong trang</summary>

        <p>
          Kiểm tra HTML hợp lệ, thử bàn phím,
          xác nhận API, quan sát DOM
          và chuẩn bị fallback.
        </p>

        <p>
          Không kết luận một tính năng đã hoạt động
          chỉ vì nút và thuộc tính xuất hiện.
        </p>
      </details>

      <p>
        Nếu trình duyệt hỗ trợ dialog và JavaScript
        khởi tạo thành công, nút dưới đây sẽ xuất hiện.
      </p>

      <button
        id="mo-dialog"
        type="button"
        hidden
      >
        Mở hướng dẫn dạng hộp thoại
      </button>

      <dialog
        id="dialog-huong-dan"
        aria-labelledby="dialog-title"
        hidden
      >
        <h2 id="dialog-title">Hướng dẫn kiểm tra HTML</h2>

        <p>
          Hãy thử Tab, Enter, Space, Escape,
          chuyển focus và điều kiện thiếu JavaScript.
        </p>

        <form method="dialog">
          <button type="submit">
            Đóng hộp thoại
          </button>
        </form>
      </dialog>

      <p id="trang-thai" role="status">
        Phần hướng dẫn trong trang luôn có sẵn.
      </p>

      <noscript>
        <p>
          JavaScript không hoạt động.
          Bạn vẫn đọc hướng dẫn trong phần mở rộng.
        </p>
      </noscript>
    </section>

    <section id="ngay-hoc">
      <h2>Thử ô chọn ngày</h2>

      <form action="#ket-qua" method="get">
        <label for="ngay">Ngày học</label>

        <p id="goi-y">
          Nếu phải nhập bằng văn bản, dùng
          YYYY-MM-DD, ví dụ 2027-03-20.
        </p>

        <input
          id="ngay"
          name="ngay"
          type="date"
          aria-describedby="goi-y"
          min="2027-01-01"
          max="2027-12-31"
          required
        >

        <button type="submit">Gửi ngày</button>
      </form>

      <p id="ket-qua">
        Đây là demo HTML. Trang không có backend
        để lưu hoặc xác nhận ngày đã đăng ký.
      </p>
    </section>

    <section>
      <h2>Ảnh minh họa cuối bài</h2>

      <img
        src="./assets/anh-minh-hoa.webp"
        alt="Minh họa cấu trúc trang HTML"
        loading="lazy"
        width="800"
        height="450"
      >

      <p>
        Nếu chưa chuẩn bị tệp ảnh ví dụ,
        liên kết ảnh sẽ lỗi tải. Điều này không
        làm mất các tiêu chí viết bằng văn bản.
      </p>
    </section>
  </main>

  <footer>
    <p>
      Bài thực hành ưu tiên nội dung và
      khả năng dùng được khi thiếu tính năng nâng cao.
    </p>
  </footer>
</body>
</html>
```

**Lưu ý:** `./assets/anh-minh-hoa.webp` là tệp **tùy chọn chưa được cung cấp** trong cấu trúc ba tệp. Nếu cần kiểm tra ảnh thực, hãy tự chuẩn bị file tại URL đó hoặc đổi sang URL của một tài nguyên bạn có. Không coi lỗi tải ảnh giả định là bằng chứng `loading="lazy"` không tương thích.

Form dùng `action="#ket-qua"` chỉ để minh họa thao tác HTML native: khi submit `GET`, trình duyệt có thể điều hướng cùng trang kèm query. **Nó không lưu đăng ký hay kiểm tra dữ liệu phía server.** Nếu dùng trong sản phẩm, phải thay bằng endpoint thích hợp và validation server.

### 14.3. `styles.css`

```css
body {
  font-family: system-ui, sans-serif;
  max-width: 52rem;
  margin: 1.5rem auto;
  padding: 0 1rem;
  line-height: 1.6;
}

nav ul {
  display: flex;
  flex-wrap: wrap;
  gap: 0.8rem;
  padding-inline-start: 1.25rem;
}

section {
  margin-block: 2rem;
}

details,
dialog {
  border: 1px solid #697c8a;
  padding: 1rem;
}

button,
input {
  font: inherit;
  padding: 0.45rem 0.6rem;
}

button {
  cursor: pointer;
}

img {
  max-width: 100%;
  height: auto;
}

:where(a, button, input, summary):focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

dialog::backdrop {
  background: rgb(0 0 0 / 0.6);
}
```

Không xóa focus outline của browser mà không tạo style thay thế; CSS trong bài có outline rõ. Nếu stylesheet không tải, HTML vẫn giữ heading, link, details và nội dung văn bản.

### 14.4. `enhance.js`

```js
const openButton = document.querySelector("#mo-dialog");
const dialog = document.querySelector("#dialog-huong-dan");
const statusText = document.querySelector("#trang-thai");

const dialogSupported =
  dialog !== null &&
  typeof dialog.showModal === "function" &&
  typeof dialog.close === "function";

if (dialogSupported && openButton && statusText) {
  openButton.addEventListener("click", () => {
    try {
      dialog.showModal();
      statusText.textContent = "Hộp thoại đã mở.";
    } catch (error) {
      console.error("Không mở được modal:", error);

      const fallback = document.querySelector(
        "#huong-dan-co-ban"
      );

      if (fallback) {
        fallback.open = true;
        fallback.querySelector("summary")?.focus();
      }

      statusText.textContent =
        "Đã mở hướng dẫn ngay trong trang.";
    }
  });

  dialog.addEventListener("close", () => {
    statusText.textContent = "Hộp thoại đã đóng.";
    openButton.focus();
  });

  // Gắn handler trước rồi mới bật phần nâng cao.
  dialog.hidden = false;
  openButton.hidden = false;
} else if (statusText) {
  statusText.textContent =
    "Dùng phần hướng dẫn có sẵn trong trang.";
}
```

### 14.5. Vì sao phải bỏ `hidden` ở dialog đúng lúc?

`<dialog hidden>` giữ nội dung modal **không xuất hiện** trong môi trường chưa hỗ trợ hoặc khi JavaScript không chạy. Chỉ sau khi xác định API tồn tại và gắn handler, script mới bỏ `hidden`.

Trong môi trường hỗ trợ native dialog, một `<dialog>` **không có `open`** thường không được hiển thị như hộp thoại, kể cả khi đã bỏ `hidden`; `showModal()` làm nó mở ở thời điểm người dùng yêu cầu.

Bài thực hành cố ý giữ `<details>` làm **đường đọc cơ bản**, không xóa nó để chuyển hết nội dung sang dialog.

### 14.6. Vì sao `close` listener phục hồi focus?

Một trải nghiệm modal tốt cần người dùng có thể tiếp tục ở vị trí hợp lý sau khi đóng. Code chủ động gọi `openButton.focus()` khi có sự kiện `close`.

Trên một số trình duyệt, native dialog có hành vi phục hồi focus. Việc xử lý rõ ràng giúp minh họa yêu cầu **kiểm tra trạng thái sau khi đóng**, nhưng trong ứng dụng thật còn phải xem liệu nút mở vẫn tồn tại và có phù hợp để focus hay không.

### 14.7. Một điểm cải tiến nếu dùng sản phẩm thật

Trong `catch`, code ghi lỗi và mở fallback `<details>`. Đây là đường xử lý minh họa. Với lỗi lặp lại, sản phẩm có thể cần **ẩn nút modal nâng cao**, để người dùng không tiếp tục bấm một tác vụ luôn thất bại, và dùng một thông báo dễ hiểu hơn.

Ngoài ra, nếu nội dung trong dialog có khác nội dung fallback, hai bản cần được duy trì **nhất quán về ý nghĩa**.

---

## 15. Tự kiểm tra bài thực hành theo kịch bản

### 15.1. Kịch bản A: trình duyệt hỗ trợ và JS chạy

1. Mở trang.
2. Đọc danh sách tiêu chí.
3. Mở `<details>`, đọc hướng dẫn.
4. Kiểm tra nút “Mở hướng dẫn dạng hộp thoại” xuất hiện.
5. Dùng Tab đến nút.
6. Nhấn Enter/Space.
7. Quan sát hộp thoại, tiêu đề và focus.
8. Tab tới nút “Đóng hộp thoại”.
9. Đóng bằng nút và thử `Escape`.
10. Kiểm tra focus về vị trí hợp lý.

**Kết luận cần:** Người đọc vẫn có `<details>`; modal là một lựa chọn khác, không phải con đường duy nhất.

### 15.2. Kịch bản B: Disable JavaScript

1. Dùng DevTools tắt JavaScript.
2. **Reload trang** để tái tạo trạng thái không JS.
3. Kiểm tra heading/link.
4. Mở `<details>` bằng bàn phím.
5. Xác nhận nút modal `hidden`.
6. Nhập ngày bằng ô được trình duyệt cung cấp.
7. Ghi những gì còn dùng được và điều gì không.

Không chỉ tắt JS sau khi trang đã chạy rồi kết luận fallback hoạt động; DOM đã được script thay đổi trước đó có thể vẫn còn.

### 15.3. Kịch bản C: chặn `enhance.js`

1. Bật lại JavaScript.
2. Dùng Request Blocking chặn đúng URL `enhance.js`.
3. Reload.
4. Đọc hướng dẫn trong `<details>`.
5. Xác nhận nút modal vẫn ẩn.
6. Xem Network và Console.

**Khác biệt quan trọng:** Khi file JS bị chặn nhưng JavaScript vẫn bật, `<noscript>` thường **không được hiển thị**. Fallback phải nằm ở HTML bình thường, không chỉ trong `<noscript>`.

### 15.4. Kịch bản D: chặn CSS

1. Chặn `styles.css`.
2. Reload.
3. Kiểm tra thứ tự heading, link và details.
4. Dùng Tab để xác nhận focus.
5. Nếu modal được mở, kiểm tra nó vẫn có tên, nội dung và nút đóng.

Nếu mất CSS làm một widget khó dùng, cần đánh giá lại cách phụ thuộc vào style; nhưng việc không đẹp không tự là bằng chứng HTML thiếu ngữ nghĩa.

### 15.5. Kịch bản E: date input khác nhau

Trên môi trường có UI chọn lịch:

- Thử chọn ngày.
- Thử nhập một giá trị nằm ngoài `min`/`max`.
- Kiểm tra validation.
- Kiểm tra `input.value`.

Trên môi trường `date` không được nhận:

- Kiểm tra phần tử còn cho nhập text không.
- Người đọc có thấy hướng dẫn YYYY-MM-DD không.
- Không kỳ vọng validation về ngày hoạt động như native date control.
- Kiểm tra server sẽ xử lý dữ liệu thế nào trong ứng dụng thật.

### 15.6. Kịch bản F: ảnh lỗi hoặc JS không sẵn sàng

Nếu URL ảnh không tồn tại, người đọc vẫn phải hiểu tiêu chí của bài từ văn bản. Với một ứng dụng thực có ảnh mang nội dung quan trọng, dùng `alt`, `<figcaption>` và mô tả riêng thích hợp.

Không coi việc một thẻ `<img>` có mặt trong DOM là bằng chứng file ảnh đã tải thành công.

---

## 16. Ma trận tương thích theo hành vi

Khi trình duyệt hoặc webview thực tế chưa được cung cấp, **không điền giả định PASS** cho chúng. Dưới đây là ma trận test cần thực hiện.

| Mã | Tình huống | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- | --- |
| COMP-01 | HTML hợp lệ | Validator | Không có lỗi cấu trúc ảnh hưởng chức năng |
| COMP-02 | `<details>` bình thường | Click summary | Nội dung mở/đóng |
| COMP-03 | `<details>` bằng bàn phím | Tab, Enter/Space | Có thể đọc phần hướng dẫn |
| COMP-04 | Không JavaScript | Disable JS, reload | Heading/link/details vẫn đọc và dùng được |
| COMP-05 | JS bị chặn | Block `enhance.js` | Nút modal vẫn ẩn; hướng dẫn cơ bản còn |
| COMP-06 | Dialog API detection | Console | Ghi đúng kết quả trên môi trường thử |
| COMP-07 | Mở dialog | Tab → Enter/Space | Modal xuất hiện khi được hỗ trợ |
| COMP-08 | Focus trong dialog | Tab/Shift+Tab | Focus hợp lý, không nhảy ra ngoài modal |
| COMP-09 | Đóng dialog | Nút Đóng, Escape | Đóng được theo hành vi mong đợi |
| COMP-10 | Focus sau đóng | Kiểm tra `activeElement` | Trở về nơi phù hợp |
| COMP-11 | Accessibility dialog | Accessibility pane/screen reader | Có tên, role và nội dung dễ hiểu |
| COMP-12 | Thiếu hỗ trợ dialog | Môi trường cũ/giả lập phù hợp | Đường `<details>` không biến mất |
| COMP-13 | Date input detected | Set `type`, đọc `.type` | Ghi kết quả của môi trường |
| COMP-14 | Date nhập ngày | Thao tác native/text fallback | Người dùng nhập được giá trị hợp lệ |
| COMP-15 | Date validation | Required, min/max, submit | Hiểu khác biệt môi trường; server vẫn xác thực |
| COMP-16 | Popover API | API detection | Ghi khả năng method/attribute |
| COMP-17 | Popover keyboard | Mở/đóng, focus, Escape | Không có nút bấm vô dụng |
| COMP-18 | Không popover | Fallback details/link | Nội dung trợ giúp vẫn có |
| COMP-19 | `inert` | Tab/pointer/a11y | Không cho tương tác vùng inert như dự kiến |
| COMP-20 | Lazy image | Cuộn và xem Network | Ảnh đến khi cần; không mất văn bản |
| COMP-21 | Mạng chậm | Network throttling | Nội dung cốt lõi có sớm, chức năng tăng cường đến sau |
| COMP-22 | CSS lỗi | Block stylesheet | Thứ tự đọc và native controls còn hợp lý |
| COMP-23 | JS runtime lỗi | Dùng breakpoint/test lỗi | Không làm mất toàn bộ nội dung HTML |
| COMP-24 | Màn hình hẹp | Responsive mode | Không tràn/che control |
| COMP-25 | Zoom và text scaling | Zoom 200%, thử phóng chữ | Nội dung và thao tác còn dùng được |
| COMP-26 | Trình đọc màn hình | Trải nghiệm với bộ đôi browser/AT | Tên, vai trò, trạng thái chính rõ |
| COMP-27 | Hai engine khác nhau | Chạy trên môi trường thực | So kết quả, ghi khác biệt |
| COMP-28 | Tệp ảnh lỗi | Chặn ảnh hoặc URL hỏng | Có alt/mô tả và không làm mất tác vụ |

### 16.1. Ghi kết quả có thể tái tạo

Mỗi ca kiểm thử cần:

```text
Tính năng: Native dialog showModal
Nhiệm vụ: Xem và đóng hướng dẫn
Browser/OS: ghi đúng môi trường
Phiên bản: ghi kết quả thực tế
Trạng thái JS: bật / tắt / file bị chặn
Mạng: bình thường / chậm / offline
Bước tái tạo: ...
Kết quả thực tế: ...
Kết quả mong đợi: ...
PASS/PARTIAL/FAIL: ...
Bằng chứng: Console, Network, ảnh chụp, ghi chú bàn phím
```

Đừng chỉ ghi “Safari lỗi” mà không nêu phiên bản, thiết bị và kịch bản.

### 16.2. PASS, PARTIAL, FAIL khác nhau

- **PASS:** tác vụ đúng và tiêu chí accessibility/keyboard quan trọng đạt.
- **PARTIAL:** tác vụ làm được nhưng thiếu hành vi nâng cao hoặc cần fallback; ghi rõ giới hạn.
- **FAIL:** người dùng không thể hoàn thành tác vụ trọng yếu hoặc gặp vấn đề an toàn, mất dữ liệu, mắc kẹt focus.

Một fallback hoạt động có thể giúp **tác vụ tổng thể PASS**, dù tính năng nâng cao được đánh dấu **không hỗ trợ** trong cùng môi trường.

---

## 17. Kiểm thử thực tế khác với “trình duyệt có API”

### 17.1. Thử DOM

```js
const details = document.querySelector("#huong-dan-co-ban");

console.log(details?.tagName);
console.log(details?.open);
```

Đây là chứng cứ về state DOM, không tự chứng minh trình đọc màn hình đã công bố đúng.

### 17.2. Thử bàn phím

Thực hiện **không dùng chuột**:

1. `Tab` tới link và nút.
2. `Shift+Tab` quay lại.
3. `Enter` hoặc `Space` kích hoạt đúng loại control.
4. `Escape` đóng modal/popover khi đó là hành vi cần có.
5. Kiểm tra focus sau thao tác.
6. Kiểm tra không cần một phím tắt bí mật mới hoàn thành được tác vụ.

### 17.3. Thử công nghệ hỗ trợ

Với trình đọc màn hình và browser mục tiêu:

- Heading có được điều hướng theo cấp hợp lý?
- `<summary>` có được nhận diện là điều khiển?
- Modal có tên phù hợp?
- Người đọc có nhận ra trạng thái mở/đóng?
- Có bỏ qua vùng không tương tác?
- Khi thông báo lỗi, nội dung lỗi có được công bố hợp lý?

Không kết luận từ **ARIA attributes có trong source** rằng accessibility đã hoàn hảo; phải quan sát accessibility tree và hành vi AT khi cần.

### 17.4. Thử điều kiện tải lỗi

- JS bị tắt.
- Script nâng cấp bị chặn.
- Script tải nhưng ném exception.
- Stylesheet không tải.
- Ảnh không tải.
- Mạng chậm.
- API dữ liệu không phản hồi nếu tính năng mới phụ thuộc dữ liệu.

Một fallback chỉ hoạt động khi JS **được tắt hoàn toàn** nhưng hỏng khi **JS vẫn bật và một file trả 404** vẫn cần cải tiến.

### 17.5. Thử môi trường nhúng

Một browser engine trong webview, ứng dụng có chính sách riêng hoặc trình duyệt bảo mật có thể khác desktop mặc định. Nếu sản phẩm phục vụ các môi trường đó, phải đưa chúng vào ma trận test.

Không dùng kết quả chạy desktop browser thay thế phép thử trên môi trường nhúng thực tế.

---

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách đánh giá đúng |
| --- | --- | --- |
| “Có trong WHATWG là dùng được mọi nơi” | Chuẩn và mức triển khai khác nhau | Tra tài liệu tương thích, thử môi trường thật |
| “MDN ghi Supported là xong” | Có thể có giới hạn phiên bản/hành vi | Kiểm tra từng phần và tác vụ |
| “Validator PASS nghĩa là modal hoạt động” | Validator kiểm tra conformance, không kiểm thử UX | Test API + bàn phím + focus |
| “Thẻ lạ được giữ trong DOM nên được hỗ trợ” | Parser có thể giữ phần tử/attribute chưa có hành vi | Test phản chiếu API và hành vi |
| “`hasAttribute()` chứng minh hỗ trợ” | Set attribute tùy ý vẫn tồn tại | Feature detection đúng API |
| “User agent nói Chrome tức là feature chắc có” | UA không mô tả đầy đủ capability | Feature detection |
| “Có `showModal()` là accessibility hoàn chỉnh” | Focus/role/name vẫn cần test | Kiểm thử thực tế và AT |
| “Popover chính là dialog modal” | Khác modal/inert/focus semantics | Chọn đúng thành phần |
| “`popover` tự có role” | Popover không tự đặt widget role phù hợp | Dùng semantics/ARIA thích hợp |
| “`aria-hidden` thay thế `inert`” | Không tự chặn focus/click | Dùng native inert hoặc thiết kế khác |
| “Date input luôn có UI giống nhau” | Khác OS/browser/locale | Test nhập, submit, value |
| “Date input hợp lệ là server khỏi kiểm tra” | Client validation có thể thiếu/bị bỏ qua | Validate ở server |
| “Fallback cần sao chép mọi hiệu ứng” | Tăng chi phí mà không tăng khả năng hoàn thành | Giữ chức năng cốt lõi |
| “Polyfill bằng `div` + click là đủ” | Thiếu keyboard/focus/a11y | Kiểm thử đầy đủ hoặc dùng native |
| “Cứ dùng polyfill cho tất cả” | JS nặng, xung đột, rủi ro bảo trì | Chỉ tải khi thật sự cần |
| “JS tắt thì `<noscript>` xử lý hết” | JS bật nhưng file lỗi không kích hoạt noscript | HTML fallback luôn có |
| “Tắt JS không reload là phép thử hợp lệ” | DOM đã thay đổi vẫn còn | Reload với JS tắt |
| “Nút nâng cao hiện trước rồi gắn handler sau cũng ổn” | Khi script lỗi, bấm vô dụng | Chỉ hiện sau khi khởi tạo |
| “CSS tạo nút là đủ semantics” | Style không tạo button native | Dùng `<button>`/`<a>` phù hợp |
| “Kiểm tra bằng chuột là đủ” | Người dùng keyboard có thể mắc kẹt | Tab/Enter/Space/Escape |
| “Screenshot chứng minh mọi thứ hoạt động” | Ảnh không thể hiện focus/URL/AT | Ghi các bước kiểm thử |
| “Unsupported luôn đồng nghĩa không đọc được nội dung” | Có thể fallback thành text/native HTML | Phân biệt mất hiệu ứng và mất tác vụ |
| “Mọi chức năng cần fallback phức tạp” | Có thể chọn thiết kế HTML đơn giản | Đánh giá chi phí/lợi ích |
| “Lazy image không hỗ trợ tức ảnh không tải” | Thường có thể tải eager | Kiểm tra Network và nội dung |
| “Tính năng hoạt động ở máy dev là production PASS” | Thiết bị và điều kiện khác | Ma trận môi trường thực |
| “Dùng tính năng mới đồng nghĩa luôn nhanh hơn” | Có thể thêm JS/CPU/request | Đo Network/Performance |

---

## 19. Bài tập thực hành

Hãy trả lời trước khi xem đáp án. Nếu cần kiểm thử, dùng dự án ở mục 14 hoặc một trang thử nghiệm riêng. Các URL và ngày trong bài chỉ là dữ liệu minh họa.

### Bài 1 — Conformance khác support thế nào?

Một file HTML được validator đánh giá hợp lệ, nhưng nút `popovertarget` không mở được bảng trợ giúp trên một browser cũ. Giải thích vì sao hai kết quả không mâu thuẫn.

### Bài 2 — Từ mục tiêu tới fallback

Mục tiêu là “người học đọc được giải thích về thuộc tính `href`”. Hãy đưa ra một giải pháp chỉ dùng HTML và một hướng nâng cấp tùy trình duyệt.

### Bài 3 — Feature detection cho dialog

Viết code tạo một phần tử `<dialog>` và xác minh môi trường có cả hai methods `showModal` và `close` không. Tại sao kết quả đó chưa đủ để kết luận dialog dùng tốt?

### Bài 4 — Tránh UA sniffing

Một đoạn code:

```js
if (navigator.userAgent.includes("Firefox")) {
  enableNewFeature();
}
```

Hãy nêu hai vấn đề và đề xuất cách kiểm tra phù hợp hơn.

### Bài 5 — Popover trong browser cũ

HTML:

```html
<button type="button" popovertarget="help">
  Trợ giúp
</button>

<div id="help" popover>
  Nội dung trợ giúp.
</div>
```

Nêu hai kiểu lỗi có thể xảy ra khi thiếu hỗ trợ. Viết phương án HTML cơ bản giúp người dùng đọc được thông tin.

### Bài 6 — Date input fallback

Một sản phẩm dùng:

```html
<input type="date" name="ngay" required>
```

Server mong đợi `YYYY-MM-DD`. Nếu trình duyệt không hỗ trợ `date`, điều gì có thể thay đổi? Hãy đề xuất hướng dẫn và kiểm tra phía server.

### Bài 7 — Phân biệt inert và aria-hidden

Một nhóm dùng:

```html
<div aria-hidden="true">
  <button type="button">Xóa dữ liệu</button>
</div>
```

và nghĩ rằng người dùng không thể nhấn button. Điều này có an toàn không? Vì sao?

### Bài 8 — Lazy loading không hỗ trợ

Nếu browser bỏ qua `loading="lazy"` của một ảnh cuối bài, nội dung có chắc biến mất không? Tác động có thể xảy ra là gì?

### Bài 9 — Chọn polyfill hay fallback

Ứng dụng cần một đoạn giải thích hai câu, hiện dưới nút Trợ giúp. Bạn có thể chọn một polyfill popover lớn hoặc `<details>`. Hãy nêu quyết định có lý do.

### Bài 10 — Khả năng dùng sau khi JS lỗi

Một trang có `<details>` với nội dung quan trọng, đồng thời có nút mở modal chỉ được tạo bằng JS. Khi chặn script, những thành phần nào phải còn, và những thành phần nào có thể mất?

### Bài 11 — Lập tiêu chí kiểm thử modal

Đưa ra ít nhất tám tiêu chí thực tế cho dialog modal: bàn phím, focus, ngữ nghĩa, đóng, không JS và tình huống tải lỗi.

### Bài 12 — Tìm vấn đề khi chỉ nhìn API

Browser trả:

```text
dialog.showModal: function
```

Nhưng khi mở, focus vẫn ở một control nền và người dùng Tab tới nút ngoài modal. Đây có phải PASS tổng thể không? Bạn cần ghi bug report như thế nào?

### Bài 13 — Kiểm tra form ngày trong nhiều môi trường

Hãy lập kế hoạch trên desktop và mobile để đánh giá `type=date`, định dạng `value`, `min/max`, keyboard, thông báo lỗi và đường fallback.

### Bài 14 — Bài thực hành ba tệp

Với demo ở mục 14:

1. Khi JS bị chặn, nội dung nào còn đọc được?
2. Tại sao nút modal có `hidden` từ đầu?
3. Phần nào thật sự mở modal?
4. Khi đóng, code chủ động làm gì với focus?
5. Có backend lưu ngày học chưa?
6. Nếu ảnh minh họa không có file, điều đó có chứng minh lazy loading không hoạt động không?

### Bài 15 — Đánh giá hỗ trợ một phần

Giả sử một browser có API `showPopover()`, nhưng phần invoker bạn định dùng không hoạt động như mong đợi. Nên đánh dấu “hỗ trợ” hay “không hỗ trợ”? Hãy đề xuất cách ghi chi tiết hơn và một hướng fallback.

### Bài 16 — Báo cáo quyết định dùng tính năng

Viết bản đề xuất ngắn cho nhóm phát triển: có nên dùng `<dialog>` cho hướng dẫn bài học không? Báo cáo phải nói tới nhiệm vụ người dùng, lợi ích, nhóm browser mục tiêu, feature detection, fallback, keyboard/a11y, điều kiện mạng và tiêu chí PASS.

---

## 20. Đáp án tự đối chiếu

### Đáp án bài 1

Validator đánh giá markup đúng cú pháp/quy tắc HTML. Browser cũ có thể chưa triển khai hành vi của `popovertarget`. Một tài liệu **hợp lệ** có thể chứa tính năng **chưa được môi trường hỗ trợ**. Cần test tương tác và fallback.

### Đáp án bài 2

HTML cơ bản:

```html
<details>
  <summary>Thuộc tính href là gì?</summary>
  <p>href chỉ đích của liên kết, ví dụ URL trang bài học.</p>
</details>
```

Nếu cần, có thể dùng popover/modal như một **nâng cấp** sau khi xác minh API, keyboard, focus và JS sẵn sàng. Không được làm biến mất nội dung gốc.

### Đáp án bài 3

```js
const probe = document.createElement("dialog");

const supported =
  typeof probe.showModal === "function" &&
  typeof probe.close === "function";
```

Đây là API detection. Vẫn phải kiểm tra mở/đóng, Tab/Shift+Tab, Escape, focus, accessibility và fallback khi script không chạy.

### Đáp án bài 4

User agent có thể không đáng tin để suy feature, và điều kiện theo tên browser không bảo đảm phiên bản hoặc API cụ thể. Hãy kiểm tra phương thức/thuộc tính thật, ví dụ `typeof dialog.showModal === "function"`, rồi kiểm tra hành vi cần thiết.

### Đáp án bài 5

Có thể gặp nút bấm không có hành động hoặc nội dung popover hiển thị khác mong đợi trong luồng trang. Fallback:

```html
<details>
  <summary>Trợ giúp</summary>
  <p>Nội dung trợ giúp.</p>
</details>
```

Chỉ bật UI popover bổ sung khi hỗ trợ đã được kiểm tra và việc khởi tạo hoàn tất.

### Đáp án bài 6

Nếu `date` không được nhận, input có thể thành text field, thiếu picker và những ràng buộc ngày native tương đương. Cần label, hướng dẫn YYYY-MM-DD, kiểm tra giá trị server-side là ngày thật và nằm trong phạm vi hợp lệ; không tin dữ liệu client chỉ vì có `required`.

### Đáp án bài 7

Không an toàn. `aria-hidden` điều chỉnh việc công bố accessibility nhưng không tự ngăn pointer click hoặc focus. Nếu vùng cần không tương tác, dùng cơ chế như `inert` có hỗ trợ hoặc thiết kế luồng an toàn khác; với tác vụ xóa, server vẫn phải xác nhận và kiểm tra quyền.

### Đáp án bài 8

Không. Ảnh thường vẫn có thể tải như một `<img>` thông thường, nhưng tải sớm hơn làm tăng chi phí mạng. Cần thử Network, điều kiện viewport, `alt` và kích thước ảnh. Không nhầm thiếu tối ưu hiệu năng với mất nội dung.

### Đáp án bài 9

Với hai câu giải thích, `<details>` thường đủ về ngữ nghĩa, keyboard và không cần JS/polyfill nặng. Chỉ chọn popover nếu nó giải quyết yêu cầu rõ như overlay không ảnh hưởng bố cục, và đã có fallback cùng kiểm thử phù hợp.

### Đáp án bài 10

Khi script bị chặn, phần `<details>` và nội dung cốt lõi vẫn phải ở đó; modal nâng cấp có thể không xuất hiện. Đừng để một nút modal hiển thị nhưng vô tác dụng. `<noscript>` không nhất thiết hiện khi JS vẫn bật mà chỉ một script bị chặn.

### Đáp án bài 11

Các tiêu chí:

1. Có nút mở ngữ nghĩa.
2. Có accessible name rõ cho dialog.
3. Tab tới nút mở được.
4. Enter/Space mở được.
5. Focus đi tới vị trí phù hợp.
6. Focus không đi vào các control ngoài modal trong khi modal.
7. Escape/nút Đóng hoạt động theo yêu cầu.
8. Sau đóng, focus quay về nơi hợp lý.
9. Không xóa dữ liệu đang nhập ngoài ý muốn.
10. JS tắt hoặc file lỗi thì đường HTML fallback còn.
11. CSS bị chặn không làm mất đường thoát.
12. Trình đọc màn hình nhận tên/role/nội dung.

### Đáp án bài 12

**Không phải PASS tổng thể**. API có mặt nhưng modal không giữ đúng phạm vi tương tác theo kỳ vọng. Báo cáo cần nêu browser/OS/phiên bản, đoạn markup, bước mở, kết quả `document.activeElement`, hành vi Tab, ảnh hưởng người dùng và kết quả mong đợi. Kiểm tra code có dùng `showModal()` hay chỉ `show()`, và có script/CSS nào can thiệp không.

### Đáp án bài 13

Kế hoạch:

- Ghi browser/OS/phiên bản trên desktop và mobile.
- Xác minh `input.type` sau khi set `date`.
- Chọn ngày qua UI hoặc nhập text khi cần.
- Đọc `value`, kiểm tra `yyyy-mm-dd`.
- Thử required, min/max.
- Kiểm tra thông báo lỗi trong cả hai môi trường.
- Dùng bàn phím và công nghệ hỗ trợ khi khả thi.
- Thử tắt JS.
- Kiểm tra server-side validation.
- Ghi trường hợp có picker nhưng thao tác kém thuận tiện thành PARTIAL, không tự PASS.

### Đáp án bài 14

1. Heading, link, danh sách, `<details>` và hướng dẫn text.
2. Để không hiển thị control JS-only khi tính năng chưa sẵn sàng.
3. `dialog.showModal()` trong click handler.
4. Lắng nghe `close` và đưa focus về nút mở.
5. Chưa. Form chỉ minh họa submit GET cùng trang.
6. Không. URL tệp ảnh giả định có thể không tồn tại. Muốn test lazy loading phải dùng ảnh thật và xem Network.

### Đáp án bài 15

Ghi tách:

```text
showPopover API: PASS
Declarative invoker: FAIL hoặc PARTIAL
Keyboard interaction: kết quả thực tế
Tác vụ trợ giúp tổng thể: PASS nếu HTML fallback dùng được
```

Không gộp mọi phần thành một chữ “Supported”. Có thể dùng `<details>`/link fallback; chỉ bật invoker nâng cao khi phần cần dùng được hỗ trợ đúng.

### Đáp án bài 16

Một đề xuất mẫu:

> Nhiệm vụ chính là đọc hướng dẫn, không bắt buộc phải dùng modal. Giữ `<details>` luôn có trong HTML để người đọc dùng khi JS tắt hoặc API không được hỗ trợ. Dùng `<dialog>` như một nâng cấp nếu người dùng hưởng lợi từ chế độ xem tập trung; kiểm tra `showModal`/`close` trước khi hiện nút mở. Thử trên các browser/thiết bị thực tế, có cả keyboard, Escape, focus, screen reader, JS blocked và mạng chậm. Chỉ coi tính năng đạt khi người dùng mở/đóng được và luôn có đường đọc cơ bản; nếu modal có lỗi focus, không bật modal cho môi trường đó cho tới khi sửa hoặc chọn giải pháp khác.

---

## 21. Checklist trước khi chấp nhận tính năng HTML mới

1. **Tác vụ người dùng là gì?** Không lấy tên API làm mục tiêu.
2. **Tính năng có thật sự cần không?** Có thể giải quyết bằng HTML native đơn giản hơn không?
3. **Markup có hợp lệ không?** Dùng validator và kiểm tra DOM parser tạo.
4. **Đã tra tài liệu chuẩn chưa?** Hiểu ngữ nghĩa và giới hạn API.
5. **Đã tra dữ liệu tương thích có ngày/phiên bản chưa?** Không dùng bảng hỗ trợ lỗi thời.
6. **Có xác định browser/OS/webview mục tiêu thực tế không?** Không đoán tỷ lệ người dùng.
7. **Đã feature-detect đúng phần API cần dùng chưa?** Không dùng UA sniffing làm bằng chứng chính.
8. **Có phân biệt API tồn tại với hành vi thật không?** Đã thử tương tác chưa?
9. **Nút nâng cao có bị ẩn trước khi sẵn sàng không?** Không để bấm vô dụng.
10. **Fallback có trong HTML bình thường không?** Không chỉ nằm ở `<noscript>`.
11. **Tắt JS rồi reload có còn nội dung không?** Thử đúng quy trình.
12. **Chặn script bổ sung có giữ đường dùng cơ bản không?** Thử Request Blocking.
13. **Thử lỗi runtime khi JS vẫn bật chưa?** Không chỉ thử no-JS.
14. **Có kiểm tra Tab, Shift+Tab, Enter, Space, Escape không?** Theo yêu cầu control.
15. **Focus được quản lý hợp lý không?** Trước, trong và sau modal/popover.
16. **Đã kiểm tra tên, vai trò, trạng thái trên accessibility tree chưa?** Không chỉ xem ARIA attributes.
17. **Có kiểm tra mobile/touch/zoom không?** Không lấy desktop làm đại diện.
18. **Input mới có fallback dữ liệu rõ ràng không?** Label, hint, định dạng, server validation.
19. **Tài nguyên tải chậm/lỗi có làm mất nội dung cốt lõi không?** Kiểm tra Network.
20. **Polyfill có được nạp theo điều kiện và kiểm chứng không?** Có phương án nếu tải polyfill thất bại không?
21. **Có tính đến bảo mật và mức độ quan trọng tác vụ không?** Không thay xác nhận nguy hiểm bằng thao tác một lần.
22. **Có ghi PASS/PARTIAL/FAIL theo từng hành vi không?** Không ghi “Supported” chung.
23. **Có ghi bằng chứng và cách tái tạo không?** Browser, phiên bản, bước, kết quả, lỗi.
24. **Đã thử lại sau khi sửa chưa?** Cùng các môi trường và kịch bản lỗi.
25. **Đã quyết định rõ khi nào không bật tính năng mới chưa?** Fallback có thể là lựa chọn sản phẩm chính thức.

---

## 22. Tài liệu tham khảo

- [WHATWG HTML Living Standard](https://html.spec.whatwg.org/multipage/): ngữ nghĩa HTML, parsing, dialog, popover, forms và thuật toán hành vi.
- [MDN – HTML elements reference](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements): phần tử HTML và hướng dẫn sử dụng.
- [MDN – `<dialog>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog): native dialog, modal và focus.
- [MDN – `<details>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/details): phần nội dung mở/đóng HTML native.
- [MDN – Popover API](https://developer.mozilla.org/en-US/docs/Web/API/Popover_API): hành vi popover, invoker, top layer và các API.
- [MDN – `HTMLElement.popover`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLElement/popover): property và feature detection.
- [MDN – `<input type="date">`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/date): giá trị ngày, UI, validation và fallback.
- [MDN – `inert` HTML global attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert): vùng không tương tác và những giới hạn.
- [MDN – Lazy loading](https://developer.mozilla.org/en-US/docs/Web/Performance/Guides/Lazy_loading): tải tài nguyên khi cần.
- [MDN – Progressive enhancement](https://developer.mozilla.org/en-US/docs/Glossary/Progressive_Enhancement): xây chức năng cơ bản trước.
- [MDN Browser Compatibility Data](https://github.com/mdn/browser-compat-data): dữ liệu tương thích nguồn mở.
- [Can I Use](https://caniuse.com/): tham khảo hỗ trợ theo môi trường.
- [Web Platform Tests](https://web-platform-tests.org/): bộ test nền tảng web có thể đối chiếu giữa các browser.
- [Nu Html Checker](https://validator.w3.org/nu/): kiểm tra HTML conformance.
- [W3C WAI – Accessibility testing](https://www.w3.org/WAI/test-evaluate/): đánh giá khả năng tiếp cận và kiểm thử hỗ trợ.

**Ghi nhớ cốt lõi:** **Đánh giá tính tương thích của một tính năng HTML mới phải dựa trên việc người dùng hoàn thành tác vụ, không chỉ dựa vào sự tồn tại của thuộc tính hoặc phương thức JavaScript.** Tra tài liệu chuẩn và dữ liệu hỗ trợ để chọn phạm vi; dùng feature detection để tránh giả định theo tên trình duyệt; thử bàn phím, focus, công nghệ hỗ trợ, màn hình hẹp và tình huống thiếu JavaScript. Hãy giữ một đường **HTML ngữ nghĩa có thể dùng được**, như liên kết, biểu mẫu hoặc `<details>`, rồi chỉ bổ sung dialog/popover khi chúng thật sự cải thiện trải nghiệm. Nếu chưa thể xây fallback an toàn và có thể kiểm chứng, không dùng tính năng mới cũng là một quyết định kỹ thuật đúng.
