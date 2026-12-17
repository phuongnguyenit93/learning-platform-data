# Thông báo chờ, lỗi và cách thử lại mà người dùng có thể nhận biết

Trong chương **Trang chịu lỗi** của học phần **WEB_HTML**, chúng ta học cách trả lời ba câu hỏi rất cụ thể mà người dùng luôn cần biết: **Trang đang làm gì? Việc gì vừa xảy ra? Tôi có thể làm gì tiếp theo?**

Một màn hình chỉ có biểu tượng quay tròn không trả lời đầy đủ câu hỏi thứ nhất. Một nút bỗng biến mất sau khi bấm Gửi khiến người dùng không biết yêu cầu đang được xử lý hay đã thất bại. Một dòng màu đỏ chỉ ghi “Có lỗi” không chỉ ra việc cần sửa. Một nút **Thử lại** gửi lại giao dịch tạo dữ liệu có thể tạo bản ghi trùng nếu phản hồi trước đã bị mất. Đây đều là lỗi thiết kế trạng thái, không chỉ là lỗi giao diện.

Trong phạm vi **WEB_HTML**, chúng ta ưu tiên HTML đúng ngữ nghĩa và dễ tiếp cận, với nội dung cốt lõi đọc được từ tài liệu, liên kết và biểu mẫu có hành vi native. JavaScript có thể tăng cường trải nghiệm khi mạng và tài nguyên hoạt động tốt, nhưng một trang vẫn cần **thông báo có nghĩa và đường thao tác hợp lý** khi request chậm, API lỗi, ảnh không tải hoặc script không chạy.

Ví dụ: trang học HTML đã hiển thị nội dung bài và liên kết sang bài tiếp theo. Một nút phụ **“Kiểm tra cập nhật mới”** tải thông báo từ máy chủ. Khi bấm, nó nên hiện “Đang kiểm tra cập nhật”; nếu thành công, hiển thị dữ liệu và thời điểm nhận; nếu thất bại, giữ bài học, nói rõ chưa tải được thông tin và cho thử lại. Nếu không có JavaScript, người dùng vẫn có một **liên kết đến trang trạng thái trên máy chủ**.

Sau bài này, bạn có thể:

- Phân biệt **chưa bắt đầu**, **đang chờ**, **thành công**, **lỗi có thể thử lại**, **lỗi cần sửa dữ liệu** và **kết quả chưa rõ**.
- Viết thông báo có nội dung, thời điểm và hành động tiếp theo thay vì chỉ dùng màu hoặc spinner.
- Chọn `role="status"`, `role="alert"`, `aria-live` và `aria-atomic` đúng tình huống; tránh đọc lặp hoặc ngắt lời liên tục.
- Dùng `<progress>`, `aria-busy`, `disabled` và trạng thái chờ mà không giấu nội dung hay đánh mất focus.
- Trình bày lỗi từng trường trong form, liên kết tổng hợp lỗi và dữ liệu giữ lại khi server từ chối.
- Xử lý request bằng `fetch()`, phân biệt lỗi HTTP, lỗi mạng, lỗi dữ liệu và hủy yêu cầu.
- Thiết kế **Thử lại** an toàn cho GET và thận trọng với POST/giao dịch có tác dụng phụ.
- Tạo trang HTML hoàn chỉnh có nội dung sẵn, nút cập nhật nâng cấp bằng JavaScript, thông báo truy cập được và liên kết dự phòng.
- Kiểm thử trạng thái chờ, lỗi và thử lại bằng bàn phím, trình đọc màn hình, Network và môi trường giả lập mạng chậm.

## 1. “Người dùng có thể nhận biết” gồm những lớp nào?

Một thông báo tốt phải giúp người dùng hiểu được trạng thái, không phụ thuộc một kênh cảm nhận duy nhất.

| Lớp | Cần cung cấp | Không nên chỉ dựa vào |
| --- | --- | --- |
| **Văn bản nhìn thấy** | Câu ngắn nêu điều đang diễn ra và bước tiếp theo. | Màu vàng/đỏ/xanh không có chữ. |
| **Ngữ nghĩa và công nghệ hỗ trợ** | Khu vực trạng thái hoặc lỗi có vai trò phù hợp; label và mô tả liên kết với điều khiển. | Biểu tượng, chuyển động hoặc class CSS. |
| **Khả năng thao tác** | Nút thử lại, sửa trường, liên kết dự phòng hoặc hướng dẫn khác khi có thể. | Lời nhắc “Thử lại” nhưng không có đường để thực hiện. |
| **Tính xác thực** | Chỉ thông báo thành công khi có bằng chứng tương ứng. | Thông báo “Đã lưu” ngay khi người dùng bấm. |
| **Khả năng chịu lỗi** | Giữ nội dung và dữ liệu đã nhập; lỗi tính năng phụ không phá chức năng chính. | Xóa toàn bộ `main` rồi hiển thị spinner. |

Ví dụ thiếu thông tin:

```html
<p class="red">Lỗi!</p>
<button type="button">Thử lại</button>
```

Người dùng không biết thao tác nào lỗi và thử lại có an toàn không.

Một bản rõ hơn:

```html
<section aria-labelledby="loi-cap-nhat">
  <h2 id="loi-cap-nhat">Chưa tải được thông báo mới</h2>
  <p>
    Nội dung bài học vẫn có thể đọc bình thường.
    Bạn có thể kiểm tra lại kết nối và thử tải thông báo lần nữa.
  </p>
  <button type="button">Thử tải thông báo</button>
</section>
```

**Lưu ý:** nút trong đoạn này chỉ minh họa nhãn và cấu trúc; để bấm thật sự có tác dụng, cần gắn handler hoặc cung cấp một đường HTML native phù hợp. Bài sẽ xây cả hai dạng ở phần sau.

## 2. Xác định những trạng thái trước khi viết mã

Một thành phần tải dữ liệu phụ nên có mô hình rõ ràng:

```text
             +----------------+
             |  Chưa yêu cầu  |
             +----------------+
                     |
                 Bấm cập nhật
                     v
              +-------------+
              | Đang tải    |
              +-------------+
              /      |       \
             v       v        v
      +----------+ +----------+ +------------------+
      |Thành công| |Có lỗi    | |Hủy/hết thời gian|
      +----------+ +----------+ +------------------+
                         |              |
                    Thử lại có      Quyết định thử
                    điều kiện      lại nếu an toàn
                         \              /
                          +------> Đang tải
```

Khi thao tác là **gửi dữ liệu thay đổi trạng thái máy chủ**, còn một trạng thái quan trọng: **chưa xác định kết quả**. Nếu request có thể đã tới server nhưng response bị mất, phía trình duyệt không thể tự kết luận chắc chắn là thất bại.

### Bảng trạng thái và nội dung thông báo

| Trạng thái | Ví dụ thông báo | Hành động hợp lý |
| --- | --- | --- |
| Chưa yêu cầu | “Thông báo được cập nhật khi bạn chọn Kiểm tra.” | Nút Kiểm tra. |
| Đang tải | “Đang kiểm tra thông báo mới…” | Giữ nội dung cũ, ngăn gửi trùng nếu cần. |
| Thành công, có dữ liệu | “Đã tải thông báo mới.” | Hiển thị dữ liệu, thời điểm cập nhật. |
| Thành công, không có mục mới | “Không có thông báo mới.” | Cho phép kiểm tra lại về sau. |
| Lỗi mạng khi GET | “Không kết nối được để tải thông báo.” | Thử lại yêu cầu đọc dữ liệu. |
| HTTP lỗi dịch vụ | “Máy chủ tạm thời không cung cấp thông báo.” | Cân nhắc thử lại theo hướng dẫn/Retry-After. |
| Lỗi validation khi POST | “Có 2 trường cần sửa trước khi gửi.” | Đến trường lỗi và sửa. |
| Không rõ POST đã được lưu chưa | “Chưa xác nhận được kết quả gửi.” | Tra cứu trạng thái trước khi gửi lại nếu có thể. |

**Không gom mọi tình huống thành `error = true`.** Lỗi dữ liệu người dùng có cách xử lý khác lỗi mạng, và lỗi tải thông báo GET có mức rủi ro khác một giao dịch POST tạo đơn hàng.

## 3. Nội dung cốt lõi phải tồn tại trước khi trạng thái tải bắt đầu

Phản mẫu dễ gây màn hình trắng:

```html
<main id="app"></main>
<script type="module" src="/js/app.js"></script>
```

```js
const app = document.querySelector("#app");
app.textContent = "Đang tải...";
const response = await fetch("/api/bai-hoc");
const data = await response.json();
app.textContent = data.title;
```

Nếu API hoặc module gặp lỗi và không có xử lý, `main` có thể chỉ còn “Đang tải...” hoặc rỗng. Người dùng không đọc được bài, cũng không có đường đi tiếp.

Thay bằng HTML ban đầu:

```html
<main>
  <article>
    <h1>Học cấu trúc tài liệu HTML</h1>
    <p>HTML cung cấp tiêu đề, nội dung và liên kết.</p>
    <a href="/bai-hoc/102">Đọc bài tiếp theo</a>
  </article>

  <section aria-labelledby="cap-nhat-title">
    <h2 id="cap-nhat-title">Thông báo cập nhật</h2>
    <p>Chưa kiểm tra thông báo mới.</p>
    <a href="/thong-bao">Xem thông báo trên trang riêng</a>
  </section>
</main>
```

Khi JavaScript hoạt động, nó chỉ nâng cấp **phần thông báo phụ**. Nếu JavaScript không có, người dùng vẫn có văn bản bài học, đường tới bài sau và một liên kết HTML native đến trang thông báo, **với điều kiện máy chủ phục vụ được URL đó**.

### Khi nào cần một trạng thái tải ngay trong HTML?

Nếu HTML đã có dữ liệu chính thì không nên mặc định nói “Đang tải bài học” chỉ vì một tiện ích phụ còn chờ. Khi thật sự đang yêu cầu một phần thông tin chưa có, hãy đặt thông báo tại **đúng khu vực** đang tải và đừng che những phần đã sẵn.

Một thông báo “Đang tải” tĩnh mà không có script/server hoàn thành công việc có thể trở thành thông điệp sai vĩnh viễn. Vì vậy không đặt spinner toàn trang như một điều kiện để đọc nội dung đã có.

## 4. Trạng thái bằng chữ, không chỉ màu hoặc biểu tượng

Ví dụ dễ gây nhầm:

```html
<span class="spinner" aria-hidden="true"></span>
<span class="red-dot" aria-hidden="true"></span>
```

Nếu không có văn bản bên cạnh, người dùng có thể không biết:

- Spinner đang báo tải dữ liệu, gửi form, kiểm tra mạng hay một thao tác khác.
- Dấu đỏ biểu thị lỗi gì và phần nào bị ảnh hưởng.
- Nên đợi, sửa thông tin, quay lại hay thử lại.

Hãy cung cấp câu ngắn rõ nghĩa:

```html
<p role="status" id="trang-thai">
  Đang tải các gợi ý học tập mới…
</p>
```

Đối với lỗi:

```html
<p id="loi-tai-goi-y">
  Chưa tải được gợi ý. Bài học đang mở vẫn có thể sử dụng.
</p>
```

**Không dùng màu làm phương tiện duy nhất truyền thông tin.** CSS có thể phối hợp biểu tượng và màu để tăng tốc nhận biết, nhưng chữ cần đủ nghĩa khi CSS không tải, khi người dùng không phân biệt được màu hoặc khi trình đọc màn hình bỏ qua trình bày.

### Viết thông báo theo mẫu “việc gì — kết quả — bước tiếp”

- Đang chờ: **“Đang tải danh sách bài học…”**
- Lỗi có thể thử lại: **“Chưa tải được danh sách bài học. Chọn Thử lại để kiểm tra lần nữa.”**
- Lỗi cần sửa: **“Chưa gửi được phản hồi vì email không hợp lệ. Hãy sửa trường Email.”**
- Chưa rõ kết quả: **“Chưa xác nhận được phản hồi đã lưu. Hãy kiểm tra trạng thái trước khi gửi lại.”**
- Thành công: **“Đã nhận phản hồi của bạn.”** — chỉ khi server xác nhận phù hợp.

## 5. `role="status"` cho cập nhật không khẩn cấp

Khi một phần trang được cập nhật động mà người dùng không chuyển focus tới đó, một vùng trạng thái có thể giúp công nghệ hỗ trợ biết có thông tin mới:

```html
<p id="thong-bao" role="status" aria-atomic="true">
  Chưa kiểm tra dữ liệu mới.
</p>
```

```js
const status = document.querySelector("#thong-bao");

status.textContent = "Đang kiểm tra dữ liệu mới…";
// Sau khi có kết quả được xác nhận:
status.textContent = "Đã tải dữ liệu mới.";
```

`role="status"` có ngữ nghĩa **live region không khẩn cấp**, thường tương ứng với `aria-live="polite"` và `aria-atomic="true"` theo các đặc tính mặc định của role. Điều này gợi ý công nghệ hỗ trợ thông báo vào thời điểm thích hợp mà không ngắt lời như một cảnh báo khẩn cấp.

### Vì sao đặt vùng trạng thái trong HTML từ đầu?

Một chiến lược thường đáng tin cậy là **tạo sẵn phần tử vùng thông báo rỗng hoặc chứa lời mô tả ban đầu**, rồi cập nhật `textContent` khi trạng thái thay đổi:

```html
<p id="trang-thai-tai" role="status" aria-atomic="true"></p>
```

```js
const node = document.querySelector("#trang-thai-tai");
node.textContent = "Đang tải dữ liệu…";
```

Một số kết hợp trình duyệt/trình đọc màn hình có thể không thông báo đầy đủ khi **vừa chèn live region và nội dung của nó cùng lúc**. Vùng tồn tại trước khi cập nhật thường dễ kiểm thử hơn.

**Không có bảo đảm mọi trình đọc màn hình đọc chính xác từng thay đổi.** Cần kiểm tra trên các trình duyệt và công nghệ hỗ trợ mục tiêu, đồng thời luôn để thông báo **nhìn thấy** chứ không chỉ “đọc bằng aria”.

## 6. `role="alert"` chỉ cho thông tin cần chú ý ngay

`role="alert"` là một dạng vùng thông báo mang tính **khẩn/cần được chú ý ngay**, thường có tính chất tương tự `aria-live="assertive"`.

Ví dụ:

```html
<p id="canh-bao" role="alert"></p>
```

```js
const alert = document.querySelector("#canh-bao");
alert.textContent =
  "Không thể gửi biểu mẫu. Hãy kiểm tra lỗi trước khi tiếp tục.";
```

Tuy nhiên, **không phải mọi lỗi API đều cần alert**. Nếu cứ mỗi lần người dùng gõ ký tự mà phát một alert, trình đọc màn hình có thể bị ngắt lời liên tục.

| Tình huống | Cơ chế thường hợp lý |
| --- | --- |
| “Đang tải danh sách…” | Vùng `role="status"` / polite. |
| “Đã tải xong 5 mục.” | `role="status"` / polite. |
| “Còn 12 ký tự.” cập nhật liên tục | Có thể để văn bản nhìn thấy, chỉ thông báo theo ngưỡng quan trọng. |
| Lỗi nghiêm trọng chặn hoàn tất tác vụ hiện tại | Cân nhắc `role="alert"` hoặc chuyển focus hợp lý tới thông tin lỗi. |
| Lỗi trường nhập khi đang gõ | Hiển thị mô tả lỗi và dùng `aria-describedby`; không phát alert trên mỗi phím. |

**Tránh đặt cả `role="alert"` và `aria-live="assertive"` cùng lúc một cách vô cớ**, cũng không đặt cùng một thông điệp trong nhiều live region khiến nó có thể được đọc lặp.

## 7. `aria-atomic` và tần suất cập nhật thông báo

Khi nội dung trong live region có nhiều phần tử con, `aria-atomic="true"` gợi ý công nghệ hỗ trợ trình bày **toàn bộ nội dung vùng** khi thay đổi, thay vì chỉ một mảnh được sửa.

```html
<p id="status" role="status" aria-atomic="true">
  Chưa có kết quả.
</p>
```

Nếu cập nhật:

```js
status.textContent = "Đã tải 8 bài học mới.";
```

người dùng có thể nhận câu hoàn chỉnh hơn là chỉ nghe “8”.

### Không cập nhật mỗi vài mili giây

Giả sử một request tải dữ liệu phát tiến độ theo các bước rất nhỏ. Việc thay live region hàng trăm lần có thể tạo hàng thông báo dồn lại. Chỉ nên công bố **thay đổi có ích**, chẳng hạn:

- Bắt đầu tải.
- Đạt mốc tiến độ đáng kể khi công việc kéo dài.
- Hoàn tất hoặc thất bại.

Nếu cần bộ đếm liên tục để người nhìn thấy, có thể dùng nội dung thường và chỉ kích hoạt công bố khi đạt một ngưỡng thật sự hữu ích. **Không dùng assertive cho đồng hồ đếm tiến độ.**

## 8. `<progress>` cho tiến độ, không phải spinner giả

Khi biết tỷ lệ hoàn thành, HTML có phần tử **`progress`**:

```html
<label for="tien-do">Tiến độ tải tài liệu</label>
<progress id="tien-do" value="30" max="100">
  30%
</progress>
<p>Đã tải khoảng 30% tài liệu.</p>
```

Khi có số liệu thật:

```js
const progress = document.querySelector("#tien-do");
progress.value = 65;
```

**Không tự bịa phần trăm.** Nếu không đo được tổng dung lượng hoặc thời lượng, dùng trạng thái **không xác định**:

```html
<label for="tien-do-cho">Đang tải dữ liệu</label>
<progress id="tien-do-cho" max="100"></progress>
<p>Đang tải dữ liệu, chưa ước tính được thời gian hoàn thành.</p>
```

Với `progress` **không có thuộc tính `value`**, trình duyệt biểu diễn tiến độ bất định. Đặt `value="0"` lại mang nghĩa tiến độ xác định ở 0, không hoàn toàn giống trạng thái chưa biết.

### Chọn đúng thành phần

| Thành phần | Khi phù hợp |
| --- | --- |
| `<progress>` | Tiến trình một tác vụ đang thực hiện. |
| `<meter>` | Giá trị đo trong phạm vi có nghĩa, không phải tiến trình thực thi. |
| `<p role="status">` | Diễn tả tiến trình hoặc kết quả thành câu. |
| Spinner CSS có `aria-hidden="true"` | Trang trí phụ trợ; phải có thông báo chữ tương ứng. |

CSS animation có thể tạo cảm giác đang làm việc, nhưng **không làm cho một yêu cầu thực sự tiến triển**. Nếu dùng hiệu ứng nhấp nháy/quay, hãy cân nhắc `prefers-reduced-motion` và tránh chuyển động liên tục không cần thiết.

## 9. `aria-busy` đánh dấu vùng đang được cập nhật

Khi JavaScript đang cập nhật một vùng thông tin, `aria-busy` có thể báo cho công nghệ hỗ trợ rằng vùng này đang **trong quá trình thay đổi**.

```html
<section id="danh-sach" aria-busy="false"
         aria-labelledby="danh-sach-title">
  <h2 id="danh-sach-title">Bài học gợi ý</h2>
  <ul>
    <li><a href="/bai-hoc/101">Cấu trúc tài liệu</a></li>
  </ul>
</section>
<p role="status" id="trang-thai-goi-y"></p>
```

```js
const region = document.querySelector("#danh-sach");
const status = document.querySelector("#trang-thai-goi-y");

region.setAttribute("aria-busy", "true");
status.textContent = "Đang kiểm tra gợi ý mới…";

// Khi đã cập nhật xong hoặc đã xử lý lỗi:
region.setAttribute("aria-busy", "false");
status.textContent = "Đã hoàn tất kiểm tra.";
```

**`aria-busy="true"` không tự hiển thị spinner, không ngăn click và không thực hiện tải mạng.** Đây là trạng thái ngữ nghĩa cho vùng bị ảnh hưởng.

Đừng gán `aria-busy` lên toàn bộ `main` trong thời gian dài nếu chỉ một bảng nhỏ đang cập nhật: một số công nghệ hỗ trợ có thể trì hoãn thông báo về nội dung bên trong vùng busy. Chọn **vùng nhỏ nhất có ý nghĩa**, rồi trả `false` khi kết thúc **cả trường hợp thành công lẫn lỗi**.

## 10. Trạng thái chờ phải giữ được focus và dữ liệu

Người dùng bấm Gửi, nhưng request còn đang xử lý. Một phản ứng thường gặp là vô hiệu hóa toàn bộ form:

```js
for (const input of form.querySelectorAll("input, textarea, button")) {
  input.disabled = true;
}
```

Cách này có nhiều rủi ro:

- Người dùng có thể mất vị trí focus; điều khiển disabled không có hành vi focus như trước.
- Nếu dựa vào `FormData(form)` sau khi vô hiệu hóa, các trường disabled có thể **bị loại khỏi dữ liệu**.
- Nếu yêu cầu lỗi và code không bật lại điều khiển, form có thể bị khóa vĩnh viễn.
- Việc khóa cả form có thể ngăn người dùng đọc/sửa dữ liệu hoặc sử dụng liên kết hỗ trợ.

### Thiết kế theo mức cần thiết

Với nút chỉ dành để khởi tạo một request phụ:

```html
<button id="tai-goi-y" type="button">
  Tải gợi ý
</button>
<p id="trang-thai-tai" role="status" aria-atomic="true"></p>
```

```js
const button = document.querySelector("#tai-goi-y");
const status = document.querySelector("#trang-thai-tai");

button.disabled = true;
status.textContent = "Đang tải gợi ý…";

// Luôn mở lại sau khi request kết thúc, kể cả lỗi:
button.disabled = false;
```

Đoạn mã chỉ minh họa các **bước thay đổi trạng thái**, không chứa request thực. Với một nút đang có focus, `disabled` có thể làm trải nghiệm focus khác nhau giữa các trình duyệt; cần kiểm thử. Nếu giữ focus liên tục là ưu tiên, có thể giữ button enabled và **chặn thao tác lặp bằng cờ logic** trong handler, kèm trạng thái `aria-disabled` phù hợp nếu dùng; nhưng **`aria-disabled` không tự chặn click hoặc submit**.

**Không gọi `blur()` chỉ để “bỏ focus cho đẹp”.** Khi lỗi xảy ra, người dùng cần biết mình đang ở đâu và hành động tiếp theo là gì.

## 11. Lỗi ở từng trường nhập: tên trường, mô tả và cách sửa

Lỗi form không nên chỉ xuất hiện như một dòng “Có lỗi” ở cuối trang. Cần cho người dùng biết **trường nào bị sai** và **sửa ra sao**.

Ví dụ một form đã được server kiểm tra và trả HTML chứa lỗi:

```html
<form action="/dang-ky" method="post">
  <label for="email">Email liên hệ (bắt buộc)</label>
  <p id="email-loi">
    Lỗi: Email này không được chấp nhận. Hãy kiểm tra lại địa chỉ.
  </p>
  <input
    id="email"
    name="email"
    type="email"
    value="lan@example.test"
    required
    aria-invalid="true"
    aria-describedby="email-loi">

  <button type="submit">Gửi lại đăng ký</button>
</form>
```

Những điều cần chú ý:

- `label for="email"` giúp điều khiển có tên rõ ràng.
- Lỗi là **văn bản thật**, không chỉ biểu tượng đỏ.
- `aria-invalid="true"` được đặt **khi lỗi đã được xác định**.
- `aria-describedby="email-loi"` nối phần mô tả lỗi với input.
- Server có thể giữ dữ liệu không nhạy cảm đã nhập, nhưng phải **escape đúng ngữ cảnh khi render HTML**.
- Khi trường được chấp nhận, cần bỏ lỗi cũ và cập nhật `aria-invalid` cho nhất quán.

**Không thêm `aria-invalid="true"` vào mọi trường ngay khi form vừa mở.** Thông thường chỉ công bố trường không hợp lệ khi đã có kết quả kiểm tra hoặc quy tắc đánh giá thích hợp.

### Native constraint validation và lỗi server

`required`, `type="email"` và một số ràng buộc HTML có thể giúp trình duyệt từ chối gửi dữ liệu sai **trước khi request đến server**. Nhưng backend vẫn phải kiểm tra dữ liệu và quyền. Một email đúng định dạng có thể không được phép sử dụng vì quy tắc nghiệp vụ mà HTML không biết.

## 12. Tổng hợp lỗi: cho biết số lỗi và liên kết tới trường

Với form dài, người dùng có thể không nhìn thấy trường gây lỗi nếu chỉ có một dòng báo ở vị trí trường. Một **tổng hợp lỗi** có thể giúp họ biết cần sửa những gì.

```html
<main>
  <h1>Đăng ký học</h1>

  <section id="tong-hop-loi"
           aria-labelledby="loi-title"
           tabindex="-1">
    <h2 id="loi-title">Chưa thể gửi: có 2 thông tin cần sửa</h2>
    <ul>
      <li><a href="#email">Email chưa được chấp nhận.</a></li>
      <li><a href="#noi-dung">Nội dung phản hồi đang để trống.</a></li>
    </ul>
  </section>

  <form action="/dang-ky" method="post">
    <label for="email">Email</label>
    <p id="loi-email">Email chưa được chấp nhận.</p>
    <input id="email" name="email" type="email"
           aria-invalid="true" aria-describedby="loi-email">

    <label for="noi-dung">Nội dung phản hồi</label>
    <p id="loi-noi-dung">Vui lòng nhập phản hồi.</p>
    <textarea id="noi-dung" name="noi-dung"
              aria-invalid="true"
              aria-describedby="loi-noi-dung"></textarea>

    <button type="submit">Gửi lại</button>
  </form>
</main>
```

Phần tổng hợp:

- Có **heading** với ý nghĩa rõ ràng.
- Có liên kết fragment dẫn trực tiếp đến input sai.
- Không cần JavaScript để người dùng theo liên kết.
- Có thể được **focus bằng script** nhờ `tabindex="-1"` nếu thông báo xuất hiện động và cần đưa người dùng đến đó một lần.

### Khi nào di chuyển focus?

Nếu một form gửi bằng JavaScript mà không điều hướng trang, và sau đó phát hiện một tập lỗi, có thể hợp lý khi **focus vào tiêu đề/tổng hợp lỗi một lần**:

```js
const summary = document.querySelector("#tong-hop-loi");
summary?.focus();
```

Nhưng **không tự chuyển focus liên tục theo mỗi lần gõ**, không vừa focus tổng hợp vừa phát nhiều alert trùng nội dung. Với phản hồi tạo một trang HTML mới từ server, người dùng có thể bắt đầu đọc từ đầu trang theo quy tắc điều hướng; kiểm tra thực tế trước khi thêm script ép focus.

### Đếm lỗi phải đúng

Nếu chỉ có một trường sai, đừng giữ thông điệp “2 thông tin cần sửa”. Khi sửa xong, xóa hoặc cập nhật tổng hợp lỗi và `aria-invalid` phù hợp. Tính nhất quán là một phần của khả năng nhận biết.

## 13. Lỗi mạng, lỗi HTTP, lỗi dữ liệu và hủy request không giống nhau

Khi dùng `fetch()`:

```js
const response = await fetch("/api/goi-y");
```

Promise **không tự reject chỉ vì server trả status 404 hoặc 500**. Nó thường resolve với một `Response`; bạn phải kiểm tra `response.ok` hoặc `response.status` theo hợp đồng API.

```js
const response = await fetch("/api/goi-y");

if (!response.ok) {
  throw new Error("Máy chủ trả HTTP " + response.status);
}

const data = await response.json();
```

Các nhóm lỗi:

| Nhóm | Dấu hiệu có thể thấy | Hướng thông báo |
| --- | --- | --- |
| Mạng thất bại hoặc CORS | `fetch()` reject; nguyên nhân chi tiết có thể không được cung cấp cho JS. | “Không kết nối được để tải dữ liệu.” |
| HTTP 404 | `response.ok === false`, status 404. | “Không tìm thấy tài nguyên được yêu cầu.” |
| HTTP 429 | Server giới hạn tần suất yêu cầu. | Giải thích giới hạn; tôn trọng hướng dẫn thử lại nếu có. |
| HTTP 500/503 | Lỗi dịch vụ phía server. | “Dịch vụ tạm thời chưa sẵn sàng.” |
| JSON không hợp lệ | `response.json()` có thể throw. | “Dữ liệu nhận được chưa thể hiển thị.” |
| Cấu trúc dữ liệu không đúng | Parse xong nhưng thiếu trường/kiểu cần thiết. | Không giả vờ đã tải thành công. |
| Abort do người dùng/hết giờ | Có thể nhận `AbortError`. | Phân biệt đã hủy và hết thời gian chờ. |
| Lỗi validation form | Backend từ chối input, có chi tiết trường sai. | Cho sửa, không chỉ “Thử lại”. |

**Không hiển thị nguyên thông điệp nội bộ từ exception/server** nếu nó có đường dẫn máy chủ, stack trace, token hoặc chi tiết nhạy cảm. Ghi log kỹ thuật theo hệ thống phù hợp và trình bày thông điệp an toàn, dễ hiểu cho người dùng.

### Cần kiểm tra cấu trúc dữ liệu

Giả sử API trả:

```json
{
  "message": "Bài học tiếp theo đã được bổ sung.",
  "updatedAt": "2026-12-01T09:00:00Z"
}
```

Đó là **dữ liệu ví dụ** để học cấu trúc JSON, không phải trạng thái thời gian thực. Khi sử dụng thật, hãy xác nhận kiểu các trường trước khi đưa vào giao diện, dùng `textContent` để hiển thị dữ liệu dạng chữ và diễn đạt rõ thời điểm cập nhật nếu được cung cấp/đáng tin.

## 14. Hết thời gian chờ và yêu cầu bị hủy

Người dùng không nên bị kẹt mãi ở trạng thái “Đang tải”. Với tác vụ HTTP phía client, có thể thiết kế một khoảng chờ và cách xử lý hủy qua `AbortController`:

```js
async function readUpdates() {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 10000);

  try {
    const response = await fetch("/api/thong-bao", {
      signal: controller.signal
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }
    return await response.json();
  } finally {
    clearTimeout(timeoutId);
  }
}
```

Ở đây 10.000 ms là **giới hạn minh họa** cho thao tác đọc dữ liệu. Không có thời gian cố định luôn hợp lý với mọi người dùng, mạng hoặc yêu cầu tải lớn.

### Hủy trên client không xóa tác động đã xảy ra ở server

Rất quan trọng với POST: `AbortController.abort()` chỉ tác động tới quá trình request/response trong phạm vi trình duyệt. Nó **không bảo đảm server chưa nhận hoặc chưa xử lý request**.

Vì vậy với tác vụ tạo thanh toán/đơn hàng, nếu response mất hoặc người dùng hủy chờ, trạng thái đúng có thể là **“Chưa xác nhận kết quả”**, không phải “Chắc chắn chưa gửi”.

### Nếu dùng `setTimeout` để kiểm soát chờ

Luôn dọn timer khi request kết thúc; nếu không, một timer cũ có thể hủy nhầm thao tác khác trong thiết kế dùng chung controller. Nếu có nhiều yêu cầu liên tiếp, cần quản lý request hiện tại để phản hồi cũ **không ghi đè** thông báo của yêu cầu mới.

## 15. “Thử lại” phải có mục đích và điều kiện rõ ràng

Không phải mọi lỗi có cùng cách khôi phục.

| Loại thao tác | Có thể thử lại thế nào? | Chú ý |
| --- | --- | --- |
| GET đọc danh sách bài học | Thường có thể cho người dùng yêu cầu đọc lại. | Vẫn nên tránh lặp vô hạn và tải quá mức. |
| GET trang trạng thái | Link “Tải lại trang trạng thái” hoặc nút thử lại fetch GET. | Dữ liệu có thể cũ; nên công bố timestamp. |
| Form sai email | **Sửa trường**, sau đó gửi lại. | Không tự gửi lại y nguyên dữ liệu sai. |
| POST tạo phản hồi | Chỉ thử lại khi thiết kế backend xử lý trùng/biết trạng thái rõ. | Response mất không chứng minh POST chưa xử lý. |
| 429 Too Many Requests | Tuân thủ giới hạn và `Retry-After` khi có/áp dụng. | Đừng tạo nút auto-click dồn request. |
| Thiếu quyền truy cập (401/403) | Đăng nhập/xác minh quyền phù hợp. | Thử lại liên tục cùng request thường không giải quyết. |
| Lỗi 404 tài nguyên cố định | Sửa URL, tìm nguồn khác hoặc liên hệ hỗ trợ. | Lặp lại cùng URL chưa chắc có ích. |

### Nhãn nút nên gọi đúng việc

Không rõ:

```html
<button type="button">Thử lại</button>
```

Rõ hơn:

```html
<button type="button">Thử tải thông báo</button>
```

hoặc:

```html
<a href="/thong-bao">Mở trang thông báo để kiểm tra</a>
```

**Trong các đoạn độc lập, nút chỉ minh họa nội dung; phải có handler để thực sự thử lại.** Liên kết HTML tới trang đích có thể dùng ngay khi server phục vụ đường dẫn.

### Retry tự động có giới hạn

Một hệ thống có thể tự thử lại **tác vụ đọc dữ liệu an toàn** với backoff và jitter, nhưng không nên:

- Lặp vô hạn gây tải máy chủ và hao pin/dữ liệu.
- Bỏ qua `Retry-After` của API khi áp dụng.
- Tự gửi POST nhiều lần mà không có cơ chế idempotency phù hợp.
- Che thông báo lỗi quá lâu đến mức người dùng không biết có vấn đề.

Với trang học HTML, **nút thử lại có chủ đích và đường link dự phòng** thường dễ hiểu hơn một hệ thống retry phức tạp chỉ nhằm tải một tiện ích phụ.

## 16. Trường hợp đặc biệt: POST không rõ đã hoàn tất hay chưa

Xem một thao tác tạo phản hồi học tập:

```html
<form action="/phan-hoi" method="post">
  <label for="phan-hoi">Phản hồi</label>
  <textarea id="phan-hoi" name="phan-hoi" required></textarea>
  <button type="submit">Gửi phản hồi</button>
</form>
```

Nếu người dùng gửi và kết nối mất trước khi nhận response, có ít nhất hai khả năng:

1. Request **chưa đến server** và chưa có dữ liệu nào được lưu.
2. Server **đã nhận và lưu**, nhưng response xác nhận không đến được trình duyệt.

Chỉ nhìn lỗi mạng phía client **không thể phân biệt chắc chắn** hai trường hợp này. Vì thế một nút “Gửi lại” tự động có nguy cơ tạo hai phản hồi hoặc nhiều giao dịch.

### Thiết kế đường xác minh trước khi thử lại

Với nghiệp vụ có tác dụng phụ đáng kể:

- Server có thể phát hành một **mã tham chiếu** hoặc một cơ chế idempotency phù hợp.
- Người dùng có đường **kiểm tra trạng thái** request bằng một URL đọc dữ liệu được xác thực và phân quyền.
- Nếu trạng thái đã hoàn tất, hiển thị kết quả thật thay vì gửi lặp.
- Nếu server xác nhận chưa xử lý hoặc có cơ chế idempotency đáng tin, mới cho gửi lại phù hợp.

Đây là **trách nhiệm của thiết kế backend và hợp đồng API**, không phải điều HTML/ARIA tự giải quyết.

### Sau POST thành công

Server có thể dùng **POST/Redirect/GET**:

```http
HTTP/1.1 303 See Other
Location: /phan-hoi/da-gui
```

Trang xác nhận GET có thể cung cấp nội dung rõ ràng:

```html
<main>
  <h1>Đã nhận phản hồi</h1>
  <p>Máy chủ đã xác nhận tiếp nhận phản hồi của bạn.</p>
  <a href="/bai-hoc">Quay lại danh sách bài học</a>
</main>
```

**Không khẳng định đã lưu chỉ nhờ client kích hoạt sự kiện `submit`.** Đường xác nhận phải dựa trên việc server thực sự xử lý phù hợp.

## 17. Phản hồi HTTP, `Retry-After` và thông điệp thử lại

Một số phản hồi HTTP có hướng xử lý khác nhau:

| HTTP status | Trường hợp thường gặp | Thông điệp và hành động nên cân nhắc |
| --- | --- | --- |
| `400` | Request không hợp lệ. | Giải thích điều cần sửa, không retry y nguyên vô hạn. |
| `401` | Cần xác thực. | Cho đường đăng nhập/đăng nhập lại thích hợp. |
| `403` | Không có quyền. | Hướng dẫn liên hệ hoặc xem quyền, không giả vờ retry sẽ cấp quyền. |
| `404` | Không tìm thấy tài nguyên/đường đích. | Cung cấp liên kết tìm kiếm, quay lại hoặc báo lỗi đường dẫn. |
| `422` | Dữ liệu có nghĩa về cú pháp nhưng không được xử lý theo quy tắc nghiệp vụ (tùy API). | Hiển thị lỗi cụ thể, bảo toàn dữ liệu cho sửa. |
| `429` | Quá nhiều yêu cầu. | Giảm tần suất; tôn trọng hướng dẫn thử lại nếu có. |
| `500` | Lỗi nội bộ dịch vụ. | Cho biết chưa hoàn tất; cung cấp đường hỗ trợ khi phù hợp. |
| `503` | Dịch vụ tạm không sẵn sàng. | Cân nhắc hướng dẫn thử lại, bảo toàn dữ liệu và thời điểm chờ. |

Server có thể trả header:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
```

Header `Retry-After` có thể biểu diễn **số giây chờ** hoặc một ngày/giờ HTTP phù hợp. Trong ví dụ này `120` nghĩa là đề nghị chờ **120 giây**. Không nên hiển thị một con số cố định do client tự bịa khi server đã có hướng dẫn rõ ràng.

**Lưu ý:** không phải mọi lỗi 503 đều có `Retry-After`, và việc có header không buộc người dùng phải ngồi chờ một tiến trình nền của ứng dụng. Với form quan trọng, thông báo cần cho biết dữ liệu và kết quả hiện chưa được xác nhận thế nào.

## 18. Trang HTML hoàn chỉnh: nội dung đọc được, nút tải nâng cấp và đường dự phòng

Ta xây một trang bài học với:

- Tiêu đề, nội dung, liên kết bài tiếp theo **ngay trong HTML**.
- Liên kết **`/thong-bao`** để xem thông báo từ trang máy chủ khi JS không chạy.
- Nút **Kiểm tra thông báo mới** chỉ bật sau khi script gắn listener thành công.
- Thông báo chờ/thành công/lỗi bằng chữ trong vùng `role="status"` được tạo trước.
- Một `progress` bất định xuất hiện trong lúc request đang chạy.
- `aria-busy` trên **vùng dữ liệu được cập nhật**, không phải toàn bộ trang.
- Không làm mất thông báo đã hiển thị trước nếu lần tải mới thất bại.
- Biểu mẫu phản hồi `POST` **giữ nguyên native submit**, không bị mã fetch phụ chặn.

**Giả định để chạy thật:** máy chủ phải có `GET /api/thong-bao` trả JSON hợp lệ, trang `GET /thong-bao`, trang bài kế tiếp và endpoint `POST /phan-hoi`. Đoạn mã này là ví dụ tự chứa về giao diện, **không tự tạo backend**.

### Toàn bộ trang `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Thử trạng thái chờ, lỗi và thử lại với HTML có thể truy cập.">
  <title>Trang chịu lỗi — Thông báo và thử lại</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 54rem;
      margin: 0 auto;
      padding: 1rem;
      color: #222;
      background: #fff;
      font: 1rem/1.65 system-ui, sans-serif;
    }

    .bo-cuc {
      border: 1px solid #777;
      padding: 1rem;
      margin-block: 1.25rem;
    }

    button, textarea {
      font: inherit;
    }

    button {
      padding: 0.55rem 0.85rem;
    }

    textarea {
      display: block;
      width: 100%;
      min-height: 7rem;
      margin-block: 0.4rem 0.9rem;
    }

    :focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }

    progress {
      display: block;
      width: min(100%, 20rem);
      margin-block: 0.5rem;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Chuyển đến nội dung chính</a>

  <header>
    <p>Học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/bai-hoc">Các bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <article>
      <h1>Thông báo rõ ràng khi tài nguyên gặp lỗi</h1>
      <p>
        HTML chứa nội dung bài học và đường điều hướng.
        Việc kiểm tra thông báo mới chỉ là tính năng bổ sung.
      </p>
      <p>
        Khi JavaScript chưa sẵn sàng, bạn vẫn có thể
        <a href="/bai-hoc/102">đọc bài tiếp theo</a>.
      </p>
    </article>

    <section class="bo-cuc"
             aria-labelledby="thong-bao-title">
      <h2 id="thong-bao-title">Thông báo cập nhật</h2>
      <p>
        <a href="/thong-bao">
          Xem thông báo trên trang riêng
        </a>
        nếu chức năng cập nhật nhanh chưa khả dụng.
      </p>

      <div id="du-lieu-khung" aria-busy="false">
        <p id="du-lieu">
          Chưa tải thông báo mới từ API.
          Nội dung bài học phía trên vẫn đọc được.
        </p>
        <p id="thoi-diem"></p>
      </div>

      <button type="button"
              id="kiem-tra-thong-bao"
              disabled>
        Kiểm tra thông báo mới
      </button>

      <div id="tien-do-khung" hidden>
        <label for="tien-do">
          Đang kiểm tra thông báo
        </label>
        <progress id="tien-do"></progress>
      </div>

      <p id="trang-thai"
         role="status"
         aria-atomic="true">
        Chức năng cập nhật nhanh chưa được bật.
        Có thể dùng liên kết tới trang thông báo.
      </p>
    </section>

    <section class="bo-cuc" aria-labelledby="phan-hoi-title">
      <h2 id="phan-hoi-title">Phản hồi bài học</h2>
      <p>
        Form này dùng cơ chế gửi HTML,
        không phụ thuộc vào chức năng kiểm tra thông báo.
      </p>

      <form action="/phan-hoi" method="post">
        <label for="phan-hoi">
          Nội dung phản hồi (bắt buộc)
        </label>
        <textarea id="phan-hoi"
                  name="phan-hoi"
                  required
                  rows="5"></textarea>
        <button type="submit">Gửi phản hồi</button>
      </form>
    </section>
  </main>

  <footer>
    <p>
      Các liên kết và biểu mẫu có đường xử lý native
      khi máy chủ cung cấp endpoint tương ứng.
    </p>
  </footer>

  <script type="module">
    const button = document.querySelector("#kiem-tra-thong-bao");
    const status = document.querySelector("#trang-thai");
    const region = document.querySelector("#du-lieu-khung");
    const content = document.querySelector("#du-lieu");
    const time = document.querySelector("#thoi-diem");
    const progressRegion = document.querySelector("#tien-do-khung");

    if (button && status && region && content &&
        time && progressRegion) {
      let pending = false;

      async function checkUpdates() {
        if (pending) return;
        pending = true;

        button.disabled = true;
        region.setAttribute("aria-busy", "true");
        progressRegion.hidden = false;
        status.textContent = "Đang kiểm tra thông báo mới…";

        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 10000);

        try {
          const response = await fetch("/api/thong-bao", {
            signal: controller.signal,
            headers: { Accept: "application/json" }
          });

          if (!response.ok) {
            if (response.status === 429) {
              throw new Error("RATE_LIMIT");
            }
            if (response.status >= 500) {
              throw new Error("SERVER_ERROR");
            }
            throw new Error("HTTP_ERROR");
          }

          const data = await response.json();
          if (!data ||
              typeof data.message !== "string" ||
              !data.message.trim()) {
            throw new Error("INVALID_DATA");
          }

          // Dùng textContent: dữ liệu được hiển thị như văn bản.
          content.textContent = data.message;

          if (typeof data.updatedAt === "string") {
            const parsed = new Date(data.updatedAt);
            time.textContent = Number.isNaN(parsed.getTime())
              ? ""
              : "Thời điểm trong dữ liệu: " +
                parsed.toLocaleString("vi-VN");
          } else {
            time.textContent = "";
          }

          status.textContent = "Đã kiểm tra thông báo.";
        } catch (error) {
          // Giữ nội dung cũ của content; không gắn nhãn là mới.
          if (error?.name === "AbortError") {
            status.textContent =
              "Quá thời gian chờ. Chưa kiểm tra được thông báo mới. " +
              "Bạn có thể thử lại hoặc mở trang thông báo.";
          } else if (error?.message === "RATE_LIMIT") {
            status.textContent =
              "Máy chủ đang giới hạn yêu cầu. " +
              "Hãy thử lại sau hoặc dùng trang thông báo.";
          } else if (error?.message === "SERVER_ERROR") {
            status.textContent =
              "Dịch vụ thông báo đang gặp lỗi. " +
              "Nội dung bài học vẫn có thể sử dụng.";
          } else {
            status.textContent =
              "Chưa tải được thông báo mới. " +
              "Bạn có thể kiểm tra kết nối và thử lại.";
          }
        } finally {
          clearTimeout(timeoutId);
          progressRegion.hidden = true;
          region.setAttribute("aria-busy", "false");
          pending = false;
          button.disabled = false;
          button.textContent = "Kiểm tra lại thông báo";
        }
      }

      button.addEventListener("click", checkUpdates);
      button.disabled = false;
      status.textContent =
        "Có thể kiểm tra thông báo mới. " +
        "Bạn cũng có thể mở trang thông báo riêng.";
    }
  </script>
</body>
</html>
```

### Ví dụ hợp đồng phản hồi của API

Khi thành công, endpoint `GET /api/thong-bao` có thể trả JSON như sau:

```json
{
  "message": "Đã bổ sung nội dung về biểu mẫu HTML.",
  "updatedAt": "2026-12-01T09:00:00Z"
}
```

Đây là **dữ liệu giả định phục vụ bài học**. Ngày giờ không phải thông tin đang được xác minh tại thời điểm người học mở trang.

### Vì sao nút ban đầu là `disabled`?

Kiểm tra cập nhật qua API là tính năng **chỉ có JavaScript**. Nút chỉ được bật **sau khi handler đã gắn** và các phần tử cần thiết đã được tìm thấy. Nếu module không chạy, nút không giả vờ có chức năng; đường link `/thong-bao` vẫn ở đó.

### Vì sao không dùng `role="alert"` cho mọi lỗi?

Lần tải này chỉ liên quan **thông báo phụ**, trong khi nội dung bài học và đường gửi phản hồi vẫn hoạt động. Một vùng `role="status"` với thông điệp rõ ràng là lựa chọn phù hợp để tránh ngắt lời thái quá. Với lỗi nghiệp vụ quan trọng làm mất dữ liệu, cách thông báo có thể cần mức ưu tiên và quản lý focus khác.

### Vì sao giữ nội dung sau khi fetch thất bại?

Nếu lần trước đã lấy được thông báo, lần sau thất bại không nên tự xóa thông báo đó. Tuy nhiên, giao diện phải nói rõ **chưa kiểm tra được dữ liệu mới**; thông tin cũ có thể không còn là trạng thái hiện tại. Nếu ứng dụng cần mức độ cập nhật chính xác, hiển thị thời điểm của dữ liệu đã được xác minh.

### Giới hạn của đoạn demo

- Không cung cấp máy chủ hay API thật.
- Timeout 10 giây chỉ là lựa chọn minh họa.
- Thông báo 429 chưa phân tích `Retry-After`; trong sản phẩm cần xét hướng dẫn server.
- Nút bị disabled trong khi request chạy; việc focus có thể khác giữa các trình duyệt, phải kiểm thử bàn phím thực tế.
- Mỗi lần chỉ có một request do `pending` được dùng để chặn lặp.
- Script **không chặn submit** form `/phan-hoi`; dữ liệu được gửi native nếu server phục vụ endpoint.

## 19. Một bản thay thế khi không dùng JavaScript

Nếu việc tải thông báo cần thiết nhưng không muốn phụ thuộc JS, dùng **liên kết đến URL GET được server render**:

```html
<section aria-labelledby="status-title">
  <h2 id="status-title">Thông báo hệ thống</h2>
  <p>
    Dữ liệu trên trang này được hiển thị từ HTML do máy chủ trả về.
  </p>
  <a href="/thong-bao">Tải trang thông báo mới nhất</a>
</section>
```

Một đường khác là form GET:

```html
<form action="/thong-bao" method="get">
  <button type="submit">Kiểm tra thông báo</button>
</form>
```

Nếu máy chủ cung cấp HTML kết quả ở `GET /thong-bao`, người dùng có thể tải lại thông tin bằng cách điều hướng thông thường. **Không cần script để tạo request GET.**

Nếu server không thể truy cập qua mạng, link/form cũng không thể làm dữ liệu mới xuất hiện. Vì vậy thông báo vẫn phải **trung thực về khả năng kết nối**.

### Trang lỗi server cũng phải đọc được

Một trang HTML do server trả khi tạm gián đoạn:

```html
<main>
  <h1>Chưa tải được thông báo mới</h1>
  <p>
    Dịch vụ thông báo đang tạm thời không khả dụng.
    Bạn vẫn có thể đọc các bài học đã mở.
  </p>
  <a href="/bai-hoc">Quay lại danh sách bài học</a>
  <a href="/thong-bao">Kiểm tra thông báo lần nữa</a>
</main>
```

Đường `/bai-hoc` và `/thong-bao` phải được hosting/backend triển khai. Không gọi chúng là đường dự phòng có thật nếu chúng chỉ tồn tại trong ví dụ trên giấy.

## 20. Đang tải lâu: phản hồi có ích hơn spinner vô hạn

Khi request lâu, đừng để người dùng chỉ thấy một vòng quay:

```html
<!-- Không đủ thông tin nếu đây là tín hiệu duy nhất -->
<span class="spinner"></span>
```

Hãy thiết kế rõ:

1. **Việc gì đang được xử lý?** “Đang kiểm tra trạng thái đơn hàng.”
2. **Có thể tiếp tục việc gì khác?** “Bạn vẫn có thể xem hướng dẫn.”
3. **Khi nào có thể dừng chờ?** Một giới hạn thử nghiệm hợp lý hoặc cơ chế hủy, tùy tác vụ.
4. **Nếu không có kết quả thì sao?** Thông báo lỗi, đường kiểm tra trạng thái hoặc hỗ trợ.

### Không đưa ra ước tính không có cơ sở

Thông báo như “Còn 3 giây” nhưng không có số liệu tiến độ thật làm người dùng mất tin tưởng. Nếu không xác định được, nói **“Chưa ước tính được thời gian hoàn thành”**. Dùng `<progress>` bất định thay vì phần trăm giả.

### Có thể cho hủy không?

Với tác vụ đọc dữ liệu GET, hủy fetch client có thể phù hợp. Với một thao tác POST thay đổi trạng thái máy chủ, **hủy request phía trình duyệt không bảo đảm tác vụ server chưa diễn ra**. Nhãn nút phải diễn đạt chính xác: “Ngừng chờ kết quả” khác “Hủy giao dịch đã gửi”.

## 21. Mạng offline, kết quả cũ và thông tin về thời điểm

Một trang có thể biết tín hiệu kết nối qua:

```js
console.log(navigator.onLine);
```

Nhưng `navigator.onLine` **không phải phép kiểm tra chắc chắn rằng API cụ thể đang truy cập được**. Nó có thể phản ánh trạng thái mạng mà không bảo đảm DNS, proxy, VPN, máy chủ hoặc đường tới endpoint hoạt động.

Không nên:

```js
if (navigator.onLine) {
  status.textContent = "Máy chủ đang hoạt động bình thường.";
}
```

Một kết nối mạng có sẵn **không xác nhận dịch vụ server khỏe mạnh**. Chỉ nói “Máy chủ đang hoạt động” khi có căn cứ thực từ yêu cầu xác thực/trạng thái.

### Phân biệt dữ liệu hiện tại và dữ liệu cũ

Giả sử đã tải thông báo lúc 09:00, sau đó mạng bị gián đoạn:

```html
<section>
  <h2>Thông báo gần nhất đã nhận</h2>
  <p>Đã bổ sung bài học về liên kết HTML.</p>
  <p>
    Dữ liệu nhận từ máy chủ lúc 09:00.
    Chưa kiểm tra được thông báo mới hơn.
  </p>
</section>
```

Thông điệp này đáng tin hơn việc giữ nguyên nhãn **“Mới nhất”** khi chưa xác minh. Thời điểm 09:00 là ví dụ; ứng dụng thật phải lấy và hiển thị timestamp phù hợp.

**Offline không tự có chỉ vì HTML được viết tốt.** Nếu cần xem lại trang, gửi dữ liệu sau khi kết nối phục hồi hoặc đồng bộ nền, phải thiết kế cache/service worker/hàng đợi và xung đột dữ liệu riêng.

## 22. Quản lý focus, bàn phím và hành vi sau khi trạng thái thay đổi

Một trạng thái được nhìn thấy bằng mắt chưa chắc được người dùng bàn phím hoặc trình đọc màn hình nhận biết. Kiểm thử:

- Người dùng Tab đến nút tải và bấm Enter hoặc Space.
- Khi status thay đổi, thông báo có văn bản rõ, live region có được công bố ở mức phù hợp không?
- Nếu nút bị disabled trong lúc tải, focus chuyển đi đâu? Khi nút được bật lại, người dùng có định vị được tác vụ không?
- Khi lỗi xuất hiện dưới form, liên kết tổng hợp lỗi có dẫn tới đúng trường không?
- Nếu chuyển focus, có làm người dùng mất vị trí đang đọc hoặc bị kéo liên tục không?
- Khi người dùng chọn Thử lại, việc cập nhật thông báo có phân biệt **đang tải** với **đã tải** không?

### Không dùng `aria-live` thay quản lý focus trong mọi trường hợp

Live region phù hợp để **công bố thay đổi không yêu cầu di chuyển**. Với một tập lỗi form dài chặn tác vụ, có thể cần một tổng hợp lỗi có heading và focus thích hợp.

### Không dùng focus như phương pháp duy nhất báo lỗi

Nếu chỉ gọi `input.focus()` nhưng không có văn bản lỗi, người dùng vẫn chưa biết cần sửa gì. Trường sai phải có thông điệp và quan hệ `aria-describedby` / `aria-invalid` theo thiết kế.

## 23. Mối quan hệ giữa CSS, màu sắc và chuyển động

Màu sắc có thể giúp nhận biết nhanh:

```css
.status-loading { border-inline-start: 4px solid #6b7280; }
.status-success { border-inline-start: 4px solid #15803d; }
.status-error   { border-inline-start: 4px solid #b91c1c; }
```

Nhưng một người không phân biệt màu sắc cần **đọc được từ ngữ**: “Đang tải”, “Đã hoàn tất” hoặc “Chưa tải được”. Khi CSS lỗi, thông điệp vẫn phải đủ ý nghĩa.

Nếu spinner có animation:

```css
.spinner {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

@media (prefers-reduced-motion: reduce) {
  .spinner {
    animation: none;
  }
}
```

Nó chỉ là **lớp trình bày**; cần một thông báo chữ riêng. Không dùng spinner để báo “làm việc xong” hay tạo cảm giác có tiến độ nếu công việc đã bị lỗi.

## 24. Kiểm thử bằng DevTools: mô phỏng lỗi thật

Đừng chỉ bấm nút trong một môi trường mạng tốt rồi kết luận hoàn tất. Hãy kiểm tra các trạng thái một cách có chủ đích.

### Tải chậm

1. Mở DevTools → Network, chọn mô phỏng mạng chậm phù hợp.
2. Reload để bắt đầu từ HTML ban đầu.
3. Xác nhận nội dung bài học, link và form đã đọc/dùng được trước khi module phụ hoàn thành.
4. Bấm Kiểm tra thông báo.
5. Quan sát ngay chữ **“Đang kiểm tra…”**, `progress` và trạng thái của nút.
6. Quan sát kết quả hoặc timeout; không để pending vĩnh viễn.

### API trả lỗi HTTP

Khi có môi trường thử hoặc công cụ mô phỏng phản hồi:

- Trả 404 và kiểm tra thông báo không mô tả thành công.
- Trả 429/503 và kiểm tra hướng dẫn retry phù hợp; tôn trọng `Retry-After` khi triển khai thật.
- Trả 200 nhưng JSON sai hoặc thiếu `message` để kiểm tra validation phía client.
- Trả 200 với dữ liệu đúng để chắc chắn status chuyển sang thành công và nội dung hiển thị an toàn bằng `textContent`.

### Chặn JavaScript

1. Dùng request blocking với script nếu code đặt trong file ngoài, hoặc tắt JavaScript rồi reload nếu dùng module inline.
2. Xác nhận nút chỉ có JS **không giả vờ hoạt động**.
3. Xác nhận link `href` tới trang trạng thái và nội dung bài học vẫn sẵn.
4. Gửi form native trong môi trường có backend thật; nếu chưa có backend thì ghi rõ giới hạn.

### Kiểm tra người dùng thực

Khi có điều kiện, dùng trình đọc màn hình và bàn phím:

- Phát thông báo loading/success/error đúng một cách dễ hiểu?
- Có bị đọc lặp do nhiều live region hoặc thay đổi liên tục?
- Có ngắt lời bất ngờ do lạm dụng `role="alert"`?
- Có thể thử lại sau lỗi chỉ bằng bàn phím?
- Nội dung cũ có được công bố là **chưa kiểm tra mới** khi request thất bại?

## 25. Ma trận tình huống và kỳ vọng

| Kịch bản | Nội dung chính | Trạng thái hiển thị | Đường tiếp theo |
| --- | --- | --- | --- |
| JS chưa chạy | Bài học vẫn đọc được. | “Tính năng cập nhật nhanh chưa sẵn sàng.” | Link trang thông báo. |
| Bắt đầu GET | Bài học vẫn đọc được. | “Đang kiểm tra…” | Chờ hoặc thực hiện tác vụ khác. |
| GET thành công có mục | Cập nhật vùng phụ. | “Đã kiểm tra.” | Đọc thông tin, kiểm tra lại khi cần. |
| GET thành công không có mục mới | Không bịa mục mới. | “Không có thông báo mới.” theo hợp đồng API. | Tiếp tục bài học. |
| GET lỗi mạng | Không xóa bài học. | “Chưa tải được thông báo.” | Thử lại hoặc mở trang thông báo. |
| GET timeout | Không mắc kẹt pending. | “Quá thời gian chờ…” | Thử lại một cách chủ động. |
| GET 429 | Không gửi lặp vô hạn. | “Đang bị giới hạn yêu cầu…” | Đợi theo hướng dẫn server. |
| Form validation lỗi | Giữ dữ liệu có thể giữ lại. | Tổng hợp lỗi và mô tả từng trường. | Sửa trường và gửi lại. |
| POST đã được server xác nhận | Trang xác nhận đọc được. | Thông báo thành công có căn cứ. | Quay lại/tiếp tục. |
| POST response mất | Không nói chắc chưa gửi. | “Chưa xác nhận được kết quả.” | Kiểm tra trạng thái; tránh retry mù. |
| Chặn ảnh/CSS | Văn bản và điều khiển vẫn có nghĩa. | Không dựa vào biểu tượng/màu. | Link, form, hướng dẫn bằng chữ. |
| Server route 404 | Browser có thể điều hướng nhưng không có kết quả. | Trang lỗi HTML dễ hiểu nếu server cung cấp. | Quay lại/tìm kiếm/hỗ trợ. |

**Không thử một kịch bản bằng cách chỉ thay chữ hiển thị.** Để xác minh luồng thật, cần mô phỏng hoặc tạo đúng điều kiện lỗi request/response và kiểm tra hành vi của trang.

## 26. Các phản mẫu thường gặp

| Phản mẫu | Vì sao sai hoặc dễ hỏng? | Thay thế |
| --- | --- | --- |
| Spinner không có chữ | Không biết đang làm việc gì. | Thông báo chữ và progress phù hợp. |
| “Đang tải” vĩnh viễn | Không có đường thoát khi request lỗi. | Timeout, lỗi rõ và cách thử lại. |
| Lỗi chỉ có màu đỏ | Mất ý nghĩa khi không nhìn thấy màu. | Văn bản mô tả lỗi. |
| Lỗi chỉ nói “Something went wrong” | Không biết tác vụ và bước tiếp. | “Chưa tải được gợi ý; thử tải lại.” |
| `role="alert"` cho mọi cập nhật | Dễ ngắt lời liên tục. | `role="status"` cho thông báo không khẩn. |
| Vừa `alert` vừa `status` cùng nội dung | Có nguy cơ đọc lặp. | Một chiến lược công bố rõ ràng. |
| Thay live region mỗi phím | Dồn hàng thông báo. | Chỉ công bố thay đổi có ích. |
| `aria-busy="true"` không bao giờ bỏ | Vùng có thể bị coi đang cập nhật mãi. | Luôn đặt lại false khi hoàn tất/lỗi. |
| `aria-disabled="true"` nhưng không chặn handler | ARIA không vô hiệu hóa JavaScript. | Có logic chặn lặp hoặc dùng disabled phù hợp. |
| Disable mọi input trước `FormData` | Trường disabled có thể mất khỏi dữ liệu. | Dựng dữ liệu đúng trước, hạn chế khóa form. |
| Đóng form rồi xóa dữ liệu khi lỗi | Người dùng phải nhập lại. | Giữ input và thông báo lỗi tại trường. |
| Reset tự động khi request thất bại | Có thể xóa nội dung chưa được lưu. | Giữ dữ liệu; chỉ reset khi có quyết định rõ. |
| Báo “Đã lưu” khi bấm nút | Chưa có xác nhận server. | Chỉ thông báo thành công sau kết quả đáng tin. |
| Retry POST vô hạn | Có thể tạo dữ liệu/giao dịch trùng. | Idempotency và kiểm tra trạng thái. |
| Retry lại request 429 ngay lập tức | Vi phạm giới hạn, tăng tải. | Chờ theo hướng dẫn phù hợp. |
| Cho rằng `navigator.onLine` bảo đảm API sống | Mạng có tín hiệu nhưng server vẫn có thể lỗi. | Dựa trên kết quả request thật. |
| Đưa thông điệp server vào `innerHTML` | Có nguy cơ chèn markup không tin cậy. | Dùng `textContent` hoặc xử lý an toàn. |
| Chỉ dùng `noscript` cho lỗi JS | JS còn bật nhưng module 404 thì noscript không tự hiện. | HTML cốt lõi và đường dự phòng native. |

## 27. Checklist trước khi xuất bản

### Nội dung và trạng thái

- [ ] HTML ban đầu có heading, nội dung chính, link và biểu mẫu thiết yếu.
- [ ] Trạng thái chờ nói rõ tác vụ nào đang diễn ra.
- [ ] Thông báo kết quả dựa trên trạng thái thật, không dựa vào click.
- [ ] Lỗi có lý do ở mức người dùng cần biết và bước tiếp theo.
- [ ] Không chỉ dùng màu sắc, spinner hoặc icon.
- [ ] Dữ liệu cũ được đánh dấu đúng khi chưa xác minh dữ liệu mới.

### Khả năng tiếp cận

- [ ] Vùng trạng thái động có `role="status"` hoặc live region phù hợp.
- [ ] Chỉ dùng `role="alert"` khi có lý do đủ mạnh.
- [ ] Không có thông báo đọc lặp hoặc cập nhật quá dày.
- [ ] Form có label, `aria-describedby` và `aria-invalid` khi lỗi thích hợp.
- [ ] Tổng hợp lỗi có heading, link tới trường lỗi và focus được thiết kế đúng.
- [ ] Nút dùng được bằng bàn phím; focus không bị mất bất ngờ khi pending.
- [ ] Có nhãn cho `progress`; không hiển thị phần trăm không có cơ sở.

### Thử lại và chịu lỗi

- [ ] GET và POST được phân biệt theo tác dụng phụ.
- [ ] Không tự retry POST khi kết quả chưa rõ, trừ khi có hợp đồng idempotency phù hợp.
- [ ] Có cách thoát trạng thái chờ và khôi phục tương tác khi lỗi.
- [ ] Có xử lý response không OK, lỗi JSON, mất mạng, timeout.
- [ ] Có tôn trọng giới hạn tần suất/Retry-After khi cần.
- [ ] Không xóa nội dung form hoặc toàn bộ trang khi tải tính năng phụ thất bại.
- [ ] Có link/route dự phòng thực sự được server phục vụ.
- [ ] Đã thử tắt JavaScript + reload, chặn request, mạng chậm và bàn phím.

## 28. Bài tập thực hành

### Bài 1: Nhận diện thông báo chưa đủ

Cho:

```html
<div class="spinner"></div>
<p class="red">Lỗi!</p>
```

Nêu ít nhất bốn điều người dùng chưa biết. Viết lại hai thông báo có chữ rõ nghĩa cho tác vụ **tải gợi ý bài học**.

### Bài 2: Chọn role cho đúng mức ưu tiên

Phân loại: (a) đang tải danh sách, (b) tải thành công 4 mục, (c) lỗi khẩn chặn hoàn tất một biểu mẫu quan trọng, (d) bộ đếm tăng mỗi khi người dùng gõ. Trường hợp nào phù hợp `role="status"`, trường hợp nào có thể cân nhắc `role="alert"`, trường hợp nào không nên công bố trên từng phím?

### Bài 3: Vì sao tạo live region trước?

Giả sử script tạo một phần tử mới `p role="status"` và gán văn bản trong cùng lượt cập nhật. Vì sao một số công nghệ hỗ trợ có thể không công bố như mong muốn? Đề xuất markup và cách cập nhật khác.

### Bài 4: Progress biết và chưa biết

Viết hai ví dụ HTML:

1. Tác vụ đã hoàn thành 40 trên 100.
2. Tác vụ đang chạy nhưng chưa biết tỷ lệ.

Giải thích sự khác biệt giữa `value="0"` và không có thuộc tính `value`.

### Bài 5: Form báo lỗi email

Viết một field email có label, thông điệp lỗi bằng chữ, `aria-invalid="true"` và `aria-describedby` trỏ tới lỗi. Nêu điều cần làm khi email được sửa đúng.

### Bài 6: Tổng hợp lỗi

Một form có hai lỗi: email không hợp lệ và phản hồi quá ngắn. Viết tổng hợp lỗi có tiêu đề và hai link fragment đến input, rồi giải thích khi nào có thể focus vào tổng hợp lỗi.

### Bài 7: `fetch()` và HTTP 500

Cho:

```js
const response = await fetch("/api/thong-bao");
console.log("Thành công!");
```

Nếu server trả HTTP 500, log “Thành công!” có đáng tin không? Viết lại cách kiểm tra `response.ok` và thông báo lỗi phù hợp.

### Bài 8: Khôi phục tương tác sau lỗi

Một nút bị `disabled` khi bắt đầu tải API. Nếu request reject, nút vẫn disabled mãi. Hãy đề xuất code `try/catch/finally` để luôn trả lại trạng thái; nêu một vấn đề focus cần kiểm thử.

### Bài 9: Retry GET so với POST

Một request GET lấy danh sách bài học thất bại do mạng. Một request POST tạo đơn hàng thất bại theo cách browser không nhận được response. Vì sao cả hai không nên có cùng chiến lược “gửi lại tự động”? Nêu một cách bảo vệ backend cho POST.

### Bài 10: `Retry-After`

Máy chủ trả `429` với `Retry-After: 60`. Hãy diễn đạt thông báo người dùng có thể hiểu và nêu vì sao không nên tự động bấm yêu cầu liên tục.

### Bài 11: Dữ liệu cũ và đồng hồ

Trang hiển thị thông báo nhận lúc 09:00, nhưng lúc 10:00 request cập nhật thất bại. Có nên tiếp tục gắn chữ “Thông báo mới nhất” mà không giải thích không? Hãy viết thông điệp trung thực hơn.

### Bài 12: Thiết kế khi JavaScript không tải

Một trang HTML có `<main id="app"></main>` và nút `type="button"` để fetch thông báo. Đề xuất markup có `h1`, nội dung bài học, liên kết GET tới trang thông báo và nút chỉ có JS khởi đầu disabled. Giải thích giới hạn khi mạng hoàn toàn mất.

### Bài 13: Thử nghiệm với DevTools

Lập ít nhất mười bước thử: no JS/reload, JS 404, GET 200 hợp lệ, GET 500, GET 429, JSON sai, mạng offline, request chậm/timeout, bàn phím, trình đọc màn hình, nút retry và form native. Xác định rõ kết quả mong đợi.

### Bài 14: Phân biệt việc hủy request với việc hủy nghiệp vụ

Vì sao `AbortController.abort()` không bảo đảm một POST đã gửi chưa được server xử lý? Đề xuất thông điệp chính xác và đường kiểm tra trạng thái khi response bị mất.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Chưa biết đang tải gì, lỗi thuộc chức năng nào, có mất nội dung chính không và nên làm gì tiếp. Ví dụ: “Đang tải gợi ý bài học…”; “Chưa tải được gợi ý. Bài hiện tại vẫn đọc được; chọn Thử tải gợi ý để kiểm tra lại.” Nút retry phải có handler hoặc dùng link GET thực.

**Bài 2:** (a), (b) thường phù hợp `role="status"`/polite; (c) có thể cân nhắc `role="alert"` hoặc quản lý focus theo mức độ nghiêm trọng; (d) không nên phát live announcement mỗi lần gõ, chỉ khi có mốc hữu ích.

**Bài 3:** Một số tổ hợp trình duyệt/screen reader nhận thay đổi sau khi vùng live đã tồn tại dễ hơn trường hợp tạo mới và chèn chữ ngay. Đặt `<p role="status" id="status"></p>` trong HTML; script cập nhật `document.querySelector("#status").textContent`.

**Bài 4:**

```html
<label for="p1">Đã hoàn tất 40%</label>
<progress id="p1" value="40" max="100">40%</progress>

<label for="p2">Đang xử lý, chưa biết tỷ lệ</label>
<progress id="p2"></progress>
```

Có `value="0"` biểu thị tiến độ xác định bằng 0, còn không có `value` biểu thị tiến độ bất định.

**Bài 5:**

```html
<label for="email">Email</label>
<p id="email-error">Lỗi: địa chỉ email chưa hợp lệ.</p>
<input id="email" name="email" type="email"
       aria-invalid="true" aria-describedby="email-error">
```

Khi kiểm tra xác định đã hợp lệ, xóa hoặc cập nhật lỗi và bỏ trạng thái invalid; không giữ thông báo lỗi đã cũ.

**Bài 6:** Ví dụ tổng hợp:

```html
<section id="summary" tabindex="-1"
         aria-labelledby="error-title">
  <h2 id="error-title">Có 2 thông tin cần sửa</h2>
  <ul>
    <li><a href="#email">Email chưa hợp lệ</a></li>
    <li><a href="#phan-hoi">Phản hồi quá ngắn</a></li>
  </ul>
</section>
```

Input thật phải có ID `email` và `phan-hoi` và mô tả lỗi tương ứng. Với lỗi trả về động không điều hướng, có thể focus summary một lần; không ép focus liên tục.

**Bài 7:** Không. `fetch()` thường resolve với HTTP 500 nên phải kiểm tra status:

```js
try {
  const response = await fetch("/api/thong-bao");
  if (!response.ok) throw new Error("HTTP " + response.status);
  const data = await response.json();
  console.log("Đã nhận phản hồi hợp lệ để tiếp tục kiểm tra.");
} catch (error) {
  console.error(error);
  console.log("Chưa tải được thông báo. Có thể thử lại.");
}
```

Với sản phẩm thật, phải kiểm tra cả cấu trúc `data` trước khi báo đã hoàn tất.

**Bài 8:**

```js
button.disabled = true;
status.textContent = "Đang tải…";
try {
  const response = await fetch("/api/goi-y");
  if (!response.ok) throw new Error("HTTP " + response.status);
  status.textContent = "Đã nhận dữ liệu.";
} catch {
  status.textContent = "Chưa tải được. Hãy thử lại.";
} finally {
  button.disabled = false;
}
```

Kiểm thử việc button đang focus bị disabled có làm vị trí focus khó hiểu không; đồng thời nội dung dữ liệu chỉ nên được xem là hợp lệ sau kiểm tra phù hợp.

**Bài 9:** GET thường là tác vụ đọc, có thể retry có kiểm soát; POST tạo đơn hàng có tác dụng phụ và server có thể đã xử lý dù response mất. Backend có thể dùng idempotency key hoặc mã tham chiếu/trang tra cứu trạng thái.

**Bài 10:** “Máy chủ đang giới hạn số lượt kiểm tra. Vui lòng chờ khoảng 60 giây trước khi thử lại.” Tuân thủ server guidance, tránh gây thêm tải hoặc tiếp tục gặp 429.

**Bài 11:** “Thông báo gần nhất đã nhận lúc 09:00. Chưa kiểm tra được thông tin mới lúc 10:00; nội dung này có thể đã cũ.” Thời điểm cần đến từ nguồn phù hợp, không bịa.

**Bài 12:** HTML có h1 và đoạn bài học, `<a href="/thong-bao">Xem thông báo</a>`, `<button type="button" disabled>Kiểm tra nhanh</button>` cùng status nói tính năng chưa sẵn. Script chỉ bật sau khi khởi tạo. Nếu offline và chưa có cache/chiến lược offline, link không thể bảo đảm tải được dữ liệu mới.

**Bài 13:** Tải lại khi JS tắt, xác nhận bài/link/form; chặn JS và kiểm tra nút disabled; mô phỏng GET 200/500/429/JSON lỗi; thử offline; thử timeout; bấm retry bằng Enter/Space; quan sát live region và focus; kiểm tra status không nói thành công giả; xác minh form gửi native khi có backend. Không chỉ thay text bằng tay để coi như đã kiểm thử request thật.

**Bài 14:** Abort có thể dừng chờ ở client nhưng request đã đến server; trạng thái nghiệp vụ vẫn có thể được ghi. Thông báo “Chưa xác nhận kết quả gửi; hãy kiểm tra trạng thái trước khi gửi lại.” Server cần endpoint tra cứu/idempotency phù hợp.

</details>

## Tài liệu tham khảo

- [WHATWG HTML Living Standard — Forms](https://html.spec.whatwg.org/multipage/forms.html): biểu mẫu, kiểm tra ràng buộc, gửi dữ liệu và phản hồi.
- [WHATWG HTML Living Standard — The progress element](https://html.spec.whatwg.org/multipage/form-elements.html#the-progress-element): tiến độ xác định và bất định.
- [W3C WAI-ARIA — Status role](https://www.w3.org/TR/wai-aria-1.2/#status): trạng thái không khẩn cấp.
- [W3C WAI-ARIA — Alert role](https://www.w3.org/TR/wai-aria-1.2/#alert): thông điệp cần chú ý.
- [W3C WAI-ARIA — aria-busy](https://www.w3.org/TR/wai-aria-1.2/#aria-busy): vùng đang được cập nhật.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, hướng dẫn và thông báo lỗi.
- [W3C WAI — Form Validation](https://www.w3.org/WAI/tutorials/forms/validation/): phản hồi khi dữ liệu không hợp lệ.
- [MDN — ARIA live regions](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions): polite/assertive và cập nhật nội dung.
- [MDN — HTML progress element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/progress): biểu diễn tiến trình.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch): xử lý request, response, lỗi mạng và HTTP.
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController): dừng yêu cầu bất đồng bộ có hỗ trợ.
- [MDN — 429 Too Many Requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/429): giới hạn yêu cầu và retry.
- [MDN — Retry-After header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Retry-After): hướng dẫn thời điểm thử lại.
- [MDN — 303 See Other](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/303): chuyển hướng sau thao tác POST.
- [MDN — prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion): giảm chuyển động theo tùy chọn người dùng.

## Ghi nhớ

- **Thông báo trạng thái phải nói rõ việc gì xảy ra và bước tiếp theo**, không chỉ spinner, màu sắc hay chữ “Lỗi!”.
- **HTML ban đầu chứa nội dung cốt lõi, liên kết và form**, còn script chỉ nâng cấp những phần thật sự cần.
- **`role="status"`** phù hợp với thông báo cập nhật không khẩn; **`role="alert"`** chỉ nên dùng khi cần chú ý ngay, tránh đọc lặp và ngắt lời.
- **`<progress>`** mô tả tiến trình: có `value` khi biết mức hoàn thành, bỏ `value` khi tiến độ bất định.
- **`aria-busy`** báo một vùng đang cập nhật, không tạo spinner hay khóa tương tác và phải được bỏ khi kết thúc.
- **Lỗi form cần liên kết tới trường và cách sửa**, có `aria-invalid`/`aria-describedby` đúng lúc, không chỉ đổi màu.
- **`fetch()` cần kiểm tra `response.ok`**; HTTP lỗi thường không làm Promise tự reject, còn JSON có thể không hợp lệ.
- **Thử lại phải xét tính an toàn:** GET đọc dữ liệu thường dễ retry hơn POST thay đổi trạng thái; mất response POST không chứng minh chưa xử lý.
- **Không báo “Đã lưu” khi chưa có xác nhận**, không xóa nội dung cũ/dữ liệu nhập hoặc khóa form vĩnh viễn khi request thất bại.
- **Luôn có đường dự phòng và kiểm thử thực tế** bằng Network, chặn script, mạng chậm, bàn phím và công nghệ hỗ trợ khi có điều kiện.

Trong **WEB_HTML**, một trang chịu lỗi không phải trang không bao giờ gặp lỗi. Đó là trang **cho người dùng biết điều gì đang xảy ra, điều gì đã hoặc chưa được xác nhận và còn đường nào có thể đi tiếp**. Khi HTML cung cấp nội dung và hành động native, thông báo có ngữ nghĩa truy cập được, còn JavaScript xử lý chờ/lỗi/thử lại có giới hạn và trung thực, trải nghiệm vẫn hữu ích ngay cả khi CSS, API hoặc mạng không hoạt động như mong đợi.
