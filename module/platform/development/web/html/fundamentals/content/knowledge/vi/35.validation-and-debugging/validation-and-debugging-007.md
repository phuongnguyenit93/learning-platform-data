# Đối chiếu FormData(form, submitter) với các trường lặp và giá trị nút gửi trong Network

Trong chương **Kiểm tra và gỡ lỗi** của học phần **WEB_HTML**, chúng ta xử lý một tình huống rất thường gặp: **biểu mẫu hiển thị đúng, người dùng đã chọn nhiều giá trị, nhưng dữ liệu quan sát được trong JavaScript lại không giống payload của request trong tab Network**.

Ví dụ: người dùng đánh dấu hai chủ đề HTML và Accessibility, chọn hai định dạng tài liệu, rồi bấm **Lưu nháp**. Trong console, `new FormData(form).get("chu-de")` chỉ trả về `"html"` và không có trường `hanh-dong`. Nhưng Network lại cho thấy hai mục `chu-de` và `hanh-dong=nhap`. Có phải trình duyệt gửi sai? Không: nhiều khả năng chúng ta đang so sánh **hai cách đọc dữ liệu khác nhau** và đã bỏ qua **submitter** — điều khiển thực sự kích hoạt lần gửi đó.

Chủ đề này gắn với mục tiêu **WEB_HTML**: dùng đúng ngữ nghĩa và hành vi native của `form`, `input`, `select` và `button`; hiểu cách trình duyệt phân tích DOM, xây dựng danh sách dữ liệu của biểu mẫu và gửi request; kiểm chứng bằng DevTools thay vì suy đoán từ giao diện. Kiểm tra đúng giúp form tiếp tục hoạt động khi JavaScript tải chậm hoặc lỗi, đồng thời giảm nguy cơ báo thành công khi server chưa nhận dữ liệu.

**Kết luận quan trọng ngay từ đầu:**

- `new FormData(form)` xây danh sách mục dữ liệu từ các điều khiển đủ điều kiện của form, **không tự chọn một nút submit cụ thể**.
- `new FormData(form, submitter)` thêm ngữ cảnh nút gửi đã chọn (khi submitter hợp lệ), vì vậy có thể có thêm **`name=value` của nút đó**.
- Nhiều điều khiển cùng `name` có thể tạo **nhiều mục trùng tên**. `get()` trả mục đầu; `getAll()` trả tất cả.
- Bản thân `FormData` **không gửi request** và **không quyết định endpoint** chỉ từ tham số `submitter`.
- Network ghi nhận **request thực sự gửi đi**, chịu ảnh hưởng của `action`, `method`, `enctype`, các thuộc tính override của nút gửi và code JavaScript có thể đã can thiệp.

Sau bài học, bạn có thể:

1. Dự đoán các mục được gửi từ checkbox trùng tên, radio, select multiple, textarea và nhiều nút submit.
2. Phân biệt `get()`, `getAll()`, `entries()`, `append()`, `set()` và chuyển đổi sang object.
3. Dùng `SubmitEvent.submitter` cùng `new FormData(form, submitter)` để quan sát đúng nút gửi.
4. Hiểu `formaction`, `formmethod`, `formenctype`, `formnovalidate` và `formtarget` ảnh hưởng tới request thế nào.
5. So sánh dữ liệu JavaScript với Network → Payload / Query String Parameters, kể cả trường hợp GET, POST, URL-encoded và multipart.
6. Nhận diện các trường bị loại vì không có `name`, không được chọn, bị disabled hoặc không thuộc form.
7. Dùng `requestSubmit()` đúng tình huống và tránh nhầm với `submit()`.
8. Gỡ lỗi khác biệt do script `preventDefault()`, `fetch()`, `FormData` bị sửa hoặc `formdata` event.
9. Kiểm thử khi JavaScript bị tắt, tránh ghi log dữ liệu riêng tư và xác minh backend nhận đúng payload.

## 1. Bốn lớp cần phân biệt trước khi gỡ lỗi

Trước khi mở DevTools, hãy phân biệt bốn khái niệm:

| Lớp | Quan sát ở đâu? | Ý nghĩa |
| --- | --- | --- |
| **HTML/DOM của form** | View Source hoặc DevTools → Elements | Những điều khiển, `name`, `value`, `checked`, `disabled` và submit button đang tồn tại. |
| **Danh sách mục FormData** | Console hoặc script gọi `new FormData(...)` | Một tập các cặp tên–giá trị hiện có tại lúc tạo FormData. Không phải request đã gửi. |
| **Request trên mạng** | DevTools → Network → request → Payload/Headers | URL, phương thức, header và dữ liệu browser/client thực sự gửi. |
| **Kết quả phía server** | Response và thông tin kiểm tra backend được phép truy cập | Server có nhận, phân tích, kiểm tra và xử lý dữ liệu hay không. |

Hành trình điển hình:

```text
Người dùng chọn/nhập dữ liệu
             |
             v
DOM form có trạng thái hiện tại
             |
             +--> new FormData(form)                  (chỉ đọc dữ liệu)
             |
             +--> Người dùng kích hoạt submitter
                              |
                              v
                      Constraint validation
                              |
                              v
                         submit event
                              |
                       Nếu không bị hủy
                              |
                              v
                        Tạo form data
                              |
                              v
                   Chọn action/method/enctype
                              |
                              v
                      Request ở Network
                              |
                              v
                        Server xử lý
```

Lưu ý đây là **sơ đồ khái niệm cho lần gửi native bình thường**, không mô tả toàn bộ thuật toán HTML với mọi biến thể. Một script có thể chủ động tạo FormData trước đó, sửa dữ liệu, chặn submit hoặc gửi fetch độc lập.

### Lỗi đầu tiên thường gặp

Người học chạy:

```js
const data = new FormData(document.querySelector("form"));
console.log(data);
```

Console có thể chỉ hiển thị một đối tượng `FormData` mà không hiện đầy đủ các mục; một số DevTools trình bày nó khác nhau. **Đừng kết luận FormData rỗng chỉ vì đối tượng không bung sẵn danh sách**. Hãy duyệt `entries()` hoặc dùng `getAll()`:

```js
const form = document.querySelector("form");
const data = new FormData(form);

console.table(Array.from(data.entries()));
console.log(data.getAll("chu-de"));
```

**Cảnh báo riêng tư:** chỉ log toàn bộ FormData bằng dữ liệu giả trong môi trường phát triển. Với form thật có email, mật khẩu, token hoặc tệp riêng tư, cần lọc những trường được phép quan sát thay vì ghi tất cả vào console/log.

## 2. Biểu mẫu mẫu: tên lặp, nhiều lựa chọn và hai nút gửi

Ta dùng một form đăng ký nhận tài liệu học HTML. Mục tiêu là tạo **payload có thể dự đoán chính xác** rồi so sánh với Network.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Thử FormData và submitter</title>
</head>
<body>
  <main>
    <h1>Đăng ký tài liệu học HTML</h1>

    <form id="dang-ky"
          action="/dang-ky/gui"
          method="post">
      <label for="ten">Tên hiển thị (bắt buộc)</label>
      <input id="ten"
             name="ten"
             value="Lan"
             required>

      <fieldset>
        <legend>Chủ đề quan tâm</legend>
        <label>
          <input type="checkbox" name="chu-de"
                 value="html" checked>
          HTML
        </label>
        <label>
          <input type="checkbox" name="chu-de"
                 value="a11y" checked>
          Khả năng tiếp cận
        </label>
        <label>
          <input type="checkbox" name="chu-de"
                 value="css">
          CSS
        </label>
      </fieldset>

      <label for="dinh-dang">
        Định dạng tài liệu (có thể chọn nhiều)
      </label>
      <select id="dinh-dang"
              name="dinh-dang"
              multiple
              size="3">
        <option value="web" selected>Đọc trên web</option>
        <option value="pdf" selected>PDF</option>
        <option value="epub">EPUB</option>
      </select>

      <fieldset>
        <legend>Mức độ</legend>
        <label>
          <input type="radio"
                 name="muc-do"
                 value="co-ban"
                 checked>
          Cơ bản
        </label>
        <label>
          <input type="radio"
                 name="muc-do"
                 value="nang-cao">
          Nâng cao
        </label>
      </fieldset>

      <label for="ghi-chu">Ghi chú</label>
      <textarea id="ghi-chu" name="ghi-chu">Học theo ví dụ</textarea>

      <label for="ma-phu">Mã nội bộ (không gửi)</label>
      <input id="ma-phu"
             name="ma-phu"
             value="TEST-ONLY"
             disabled>

      <button type="submit"
              name="hanh-dong"
              value="gui">
        Gửi đăng ký
      </button>

      <button type="submit"
              name="hanh-dong"
              value="nhap"
              formaction="/dang-ky/nhap"
              formnovalidate>
        Lưu nháp
      </button>
    </form>
  </main>
</body>
</html>
```

### Điều gì đã được đặt sẵn?

- `ten=Lan`.
- Hai checkbox `chu-de=html` và `chu-de=a11y` được chọn; `chu-de=css` **không được chọn**.
- Hai option `dinh-dang=web` và `dinh-dang=pdf` được chọn; `epub` không được chọn.
- Radio `muc-do=co-ban` được chọn.
- `ghi-chu=Học theo ví dụ`.
- `ma-phu` có tên và giá trị nhưng **bị disabled**, nên thông thường không tham gia dữ liệu gửi.
- Hai nút submit có cùng `name="hanh-dong"` nhưng giá trị khác: `gui` và `nhap`. **Chỉ nút thực sự làm submitter** mới đóng góp mục dữ liệu tương ứng trong lần gửi native.
- Nút Lưu nháp ghi đè đích gửi bằng `formaction` và bỏ qua constraint validation native của lần gửi đó bằng `formnovalidate`.

**Để chạy thử request:** server hoặc môi trường test phải xử lý `POST /dang-ky/gui` và `POST /dang-ky/nhap`. Nếu chỉ mở tệp HTML cục bộ, bạn vẫn có thể kiểm tra `FormData`, nhưng **không thể suy ra hai URL backend đã tồn tại**.

## 3. Dự đoán các cặp dữ liệu trước khi dùng DevTools

Khi chưa sửa trạng thái mặc định và **bấm Gửi đăng ký**, các mục dữ liệu theo thứ tự điều khiển hợp lệ là:

| Thứ tự | Tên | Giá trị | Nguồn |
| ---: | --- | --- | --- |
| 1 | `ten` | `Lan` | Input văn bản. |
| 2 | `chu-de` | `html` | Checkbox được chọn. |
| 3 | `chu-de` | `a11y` | Checkbox được chọn. |
| 4 | `dinh-dang` | `web` | Option được chọn. |
| 5 | `dinh-dang` | `pdf` | Option được chọn. |
| 6 | `muc-do` | `co-ban` | Radio được chọn. |
| 7 | `ghi-chu` | `Học theo ví dụ` | Textarea. |
| 8 | `hanh-dong` | `gui` | Submitter được chọn. |

`ma-phu` **không nằm trong bảng** vì nó disabled. Checkbox CSS, option EPUB và radio nâng cao **không góp mục dữ liệu** vì chưa được chọn. Nút Lưu nháp không góp `hanh-dong=nhap` khi người dùng bấm Gửi đăng ký.

Nếu bấm **Lưu nháp**, các mục 1–7 giữ nguyên (nếu chưa sửa form), nhưng mục cuối là:

```text
hanh-dong = nhap
```

Đồng thời endpoint native dự kiến chuyển từ `/dang-ky/gui` sang `/dang-ky/nhap`.

### Dữ liệu lặp không phải dữ liệu lỗi

Trong HTML:

```html
<input type="checkbox" name="chu-de" value="html" checked>
<input type="checkbox" name="chu-de" value="a11y" checked>
```

hai điều khiển cùng tên gửi **hai cặp tên–giá trị**. Điều đó hợp lệ và thường được dùng cho nhóm checkbox. Nó không có nghĩa mục thứ hai tự ghi đè mục thứ nhất.

Đối với backend, cách parse thành mảng hoặc giá trị đơn phụ thuộc framework và quy ước dự án. HTML bản thân **không ép server phải chọn giá trị đầu/cuối**; bạn phải kiểm tra hợp đồng dữ liệu của backend.

## 4. `FormData(form)`: biểu diễn nhiều mục cùng tên

Trên trang có form mẫu, mở Console và chạy:

```js
const form = document.querySelector("#dang-ky");
const data = new FormData(form);

console.table(Array.from(data.entries()));
```

Kết quả về mặt logic:

```text
ten         = Lan
chu-de      = html
chu-de      = a11y
dinh-dang   = web
dinh-dang   = pdf
muc-do      = co-ban
ghi-chu     = Học theo ví dụ
```

**Chưa có `hanh-dong`.** Tại thời điểm tạo `new FormData(form)`, ta chưa chỉ ra submitter nào cần đóng góp vào danh sách.

### Vì sao `get()` khiến người mới nghĩ dữ liệu mất?

```js
console.log(data.get("chu-de"));     // "html"
console.log(data.getAll("chu-de"));  // ["html", "a11y"]

console.log(data.get("dinh-dang"));  // "web"
console.log(data.getAll("dinh-dang")); // ["web", "pdf"]

console.log(data.get("hanh-dong"));  // null
```

- `get(name)` trả **giá trị đầu tiên** của tên đó, hoặc `null` nếu không có.
- `getAll(name)` trả **mảng toàn bộ giá trị** theo thứ tự mục dữ liệu hiện có; nếu không có là `[]`.
- `has(name)` kiểm tra tên có xuất hiện hay không.
- `entries()` duyệt đầy đủ các mục, bao gồm những tên xuất hiện nhiều lần.

Vì vậy **`data.get("chu-de") === "html"` không chứng minh rằng `a11y` đã mất**. Cần dùng `getAll()` hoặc duyệt `entries()`.

### Đừng ép FormData thành object đơn giản để kiểm tra mảng

```js
const obj = Object.fromEntries(data);
console.log(obj);
```

Một object JavaScript thông thường không thể lưu hai thuộc tính cùng key. Khi chuyển đổi kiểu này, **mục trùng tên có thể bị ghi đè bởi giá trị sau**, chẳng hạn `"chu-de": "a11y"`. Đây là **mất thông tin do phép chuyển đổi**, không phải browser đã bỏ một checkbox trong dữ liệu gốc.

Nếu cần quan sát toàn bộ:

```js
console.table(Array.from(data.entries()));
console.log(data.getAll("chu-de"));
```

Nếu muốn dựng object có mảng, cần thiết kế chuyển đổi có chủ đích theo schema, không dùng `Object.fromEntries` rồi mong tự suy ra mảng.

## 5. `FormData(form, submitter)`: thêm nút gửi thực sự được chọn

Constructor `FormData` hỗ trợ một tham số tùy chọn **`submitter`** để mô phỏng ngữ cảnh một lần gửi cụ thể:

```js
const form = document.querySelector("#dang-ky");
const sendButton = form.querySelector(
  'button[name="hanh-dong"][value="gui"]'
);

const withoutSubmitter = new FormData(form);
const withSubmitter = new FormData(form, sendButton);

console.log(withoutSubmitter.getAll("hanh-dong")); // []
console.log(withSubmitter.getAll("hanh-dong"));    // ["gui"]
```

Khi dùng đúng submitter **Gửi đăng ký**, FormData có mục `hanh-dong=gui`.

Với nút **Lưu nháp**:

```js
const draftButton = form.querySelector(
  'button[name="hanh-dong"][value="nhap"]'
);

const draftData = new FormData(form, draftButton);

console.log(draftData.get("hanh-dong")); // "nhap"
console.log(draftData.getAll("chu-de")); // ["html", "a11y"]
```

**Hai FormData được tạo độc lập từ cùng trạng thái form**, chỉ khác submitter được chỉ định.

### Điều `FormData(form, submitter)` KHÔNG thực hiện

- Không tự click nút.
- Không gửi HTTP request.
- Không điều hướng đến `formaction` của nút.
- Không tự thực hiện logic lưu nháp hoặc lưu chính thức trên server.
- Không bảo đảm backend chấp nhận giá trị `hanh-dong`.
- Không thay đổi `action` hay `method` của phần tử `form`.

Nó chỉ tạo **danh sách mục dữ liệu** theo ngữ cảnh submitter. Muốn đối chiếu endpoint và phương thức trong Network, bạn cần **thực hiện một lần gửi thật** hoặc kiểm tra logic fetch được thiết kế để gửi.

## 6. Submitter hợp lệ, `name`, `value` và nội dung nút

Submitter thường là nút phù hợp với form:

```html
<button type="submit" name="hanh-dong" value="gui">
  Gửi đăng ký
</button>
```

Với nút này:

| Thành phần | Giá trị | Vai trò |
| --- | --- | --- |
| `type="submit"` | Loại điều khiển | Cho phép nút tham gia quá trình gửi. |
| `name="hanh-dong"` | Tên mục | Key được gửi nếu nút là submitter và đủ điều kiện. |
| `value="gui"` | Giá trị mục | Value của submitter khi gửi. |
| Văn bản “Gửi đăng ký” | Nhãn hiển thị | **Không tự trở thành giá trị gửi** thay cho thuộc tính `value`. |

Nếu bỏ `name`:

```html
<button type="submit" value="gui">Gửi đăng ký</button>
```

nút vẫn có thể gửi form, nhưng **không đóng góp cặp `hanh-dong=gui`** vì nó không có tên mục dữ liệu.

Nếu cùng tên nhưng khác giá trị:

```html
<button type="submit" name="hanh-dong" value="gui">
  Gửi
</button>
<button type="submit" name="hanh-dong" value="nhap">
  Lưu nháp
</button>
```

lần gửi native thông thường chỉ dùng giá trị của **submitter đã kích hoạt**, không gửi đồng thời cả `gui` và `nhap`.

### Input type submit cũng là submitter

```html
<input type="submit"
       name="hanh-dong"
       value="gui">
```

Với `input type="submit"`, thuộc tính `value` thường cũng xác định nhãn nút nhìn thấy. Với `button`, nhãn nằm trong nội dung con, còn mục gửi dùng thuộc tính `value` (khi có tên phù hợp).

### Submitter phải thuộc form và là điều khiển thích hợp

```js
const form = document.querySelector("#dang-ky");
const randomInput = document.querySelector("#ten");

// Sai: input văn bản không phải submit button.
// new FormData(form, randomInput); // Có thể ném TypeError.
```

Nếu submitter được truyền không phải submit button, constructor có thể ném `TypeError`. Nếu nó là submit button nhưng **không thuộc form được truyền**, có thể ném `NotFoundError`. Vì vậy hãy dùng submitter lấy từ chính sự kiện gửi form hoặc tìm chính xác nút thuộc form.

## 7. `SubmitEvent.submitter`: biết người dùng bấm nút nào

Trong handler của sự kiện `submit`, dùng `event.submitter` để tìm điều khiển đã kích hoạt lần gửi:

```js
const form = document.querySelector("#dang-ky");

form.addEventListener("submit", (event) => {
  const submitter = event.submitter;

  console.log("Nút gửi:", submitter?.name, submitter?.value);

  const data = submitter
    ? new FormData(form, submitter)
    : new FormData(form);

  // Chỉ log trường dữ liệu giả, không chứa thông tin nhạy cảm.
  console.table(
    Array.from(data.entries()).filter(
      ([name]) => ["chu-de", "dinh-dang", "hanh-dong"].includes(name)
    )
  );

  // Không preventDefault: form vẫn được gửi native.
});
```

Khi bấm **Gửi đăng ký**:

```text
Nút gửi: hanh-dong gui
chu-de     html
chu-de     a11y
dinh-dang  web
dinh-dang  pdf
hanh-dong  gui
```

Khi bấm **Lưu nháp**:

```text
Nút gửi: hanh-dong nhap
chu-de     html
chu-de     a11y
dinh-dang  web
dinh-dang  pdf
hanh-dong  nhap
```

**Điểm quan trọng:** `event.submitter` có thể không phải nút trong một số đường gọi gửi. Handler phải xử lý trường hợp không có submitter cụ thể; đừng viết code luôn giả định `event.submitter.name` tồn tại.

### Đừng chỉ lắng nghe `click` trên từng nút

Form có thể được gửi bằng Enter theo cơ chế **implicit submission** trong những điều kiện thích hợp, hoặc bằng `requestSubmit()`. Một handler `click` trên nút chỉ mô tả một đường tương tác và dễ bỏ qua ngữ cảnh gửi từ bàn phím hoặc lời gọi code.

Sự kiện `submit` trên form là điểm quan sát thích hợp để biết **lần gửi hiện thời** và submitter tương ứng.

## 8. Tại sao `new FormData(form)` có thể khác Network dù không có bug?

Giả sử người dùng bấm nút:

```html
<button type="submit"
        name="hanh-dong"
        value="nhap"
        formaction="/dang-ky/nhap">
  Lưu nháp
</button>
```

Trong Console:

```js
const form = document.querySelector("#dang-ky");

console.log(new FormData(form).get("hanh-dong"));
// null
```

Trong Network, request gửi native khi nút Lưu nháp được kích hoạt có thể chứa:

```text
hanh-dong: nhap
```

**Không mâu thuẫn:** browser biết submitter của lần gửi thật, còn constructor `new FormData(form)` ở Console **không được truyền submitter**.

Đối chiếu công bằng:

```js
const draft = form.querySelector(
  'button[name="hanh-dong"][value="nhap"]'
);
const data = new FormData(form, draft);

console.log(data.get("hanh-dong")); // "nhap"
```

Kết luận: nếu Network có mục submitter mà FormData không có, hãy xem **đối tượng FormData được tạo với những tham số nào** trước khi cho rằng browser gửi thiếu hoặc thừa.

## 9. Dữ liệu lặp: `getAll()`, `append()` và `set()`

Hai phương thức thường bị dùng nhầm:

```js
const data = new FormData();
data.append("chu-de", "html");
data.append("chu-de", "a11y");

console.log(data.getAll("chu-de")); // ["html", "a11y"]
```

`append(name, value)` **thêm một mục** mới, kể cả khi tên đã có.

Nếu dùng:

```js
data.set("chu-de", "css");
console.log(data.getAll("chu-de")); // ["css"]
```

`set(name, value)` **ghi giá trị cho tên đó và bỏ các mục trùng còn lại** theo hành vi của API, khác với append. Đây là điểm hay gây mất dữ liệu nếu bạn muốn truyền nhiều checkbox.

### Không tự động chuyển tên thành mảng

```html
<input type="checkbox" name="chu-de[]" value="html" checked>
<input type="checkbox" name="chu-de[]" value="a11y" checked>
```

Trong HTML và FormData, tên thực sự là chuỗi **`"chu-de[]"`**:

```js
data.getAll("chu-de[]");
```

Dấu `[]` **không có chức năng đặc biệt trong chuẩn FormData**. Một số backend/framework diễn giải quy ước đó thành mảng; nhiều framework khác yêu cầu cách parse riêng. Với `name="chu-de"` và `name="chu-de[]"`, đó là **hai tên khác nhau**.

### Thứ tự mục có ý nghĩa trong gỡ lỗi

Danh sách FormData lưu các mục theo thứ tự được tạo. Với điều khiển form bình thường, thứ tự thường bám theo thứ tự các điều khiển hợp lệ trong cây tài liệu, và mỗi option được chọn cũng tạo mục theo thứ tự tương ứng.

Ví dụ:

```text
chu-de = html
chu-de = a11y
```

Đừng gán thứ tự đó cho một **object JSON** rồi kết luận FormData chỉ có một giá trị. Ngoài ra, nếu server dùng tên lặp, hãy xác định rõ nó hiểu **thứ tự** có ý nghĩa nghiệp vụ hay chỉ coi như một tập lựa chọn.

## 10. So sánh `get()`, `getAll()`, `entries()`, `has()` và `delete()`

| API | Kết quả với form mẫu | Dùng khi nào? |
| --- | --- | --- |
| `data.get("chu-de")` | `"html"` | Muốn mục đầu tiên của tên. |
| `data.getAll("chu-de")` | `["html", "a11y"]` | Muốn tất cả mục trùng tên. |
| `data.has("chu-de")` | `true` | Kiểm tra tên tồn tại. |
| `data.has("ma-phu")` | `false` | Kiểm tra mục disabled bị loại. |
| `Array.from(data.entries())` | Danh sách tất cả cặp | Đối chiếu với Payload ở Network. |
| `data.append("chu-de", "css")` | Thêm mục `css` | Cố ý thêm lựa chọn; cần tránh trùng ngoài ý muốn. |
| `data.set("chu-de", "css")` | Chỉ còn một mục của tên | Cố ý thay danh sách bằng một giá trị. |
| `data.delete("chu-de")` | Không còn mục tên đó | Cố ý bỏ tên khỏi danh sách. |

**Không dùng `get()` như phép đếm.** Muốn biết có bao nhiêu chủ đề được chọn:

```js
const selectedTopics = data.getAll("chu-de");
console.log(selectedTopics.length); // 2 trong trạng thái mẫu
```

Nhưng đây chỉ là độ dài tại **thời điểm FormData được tạo**. Nếu người dùng thay checkbox sau đó, đối tượng FormData cũ **không tự cập nhật** theo DOM.

## 11. Snapshot: FormData không tự thay đổi theo form

Khi tạo:

```js
const form = document.querySelector("#dang-ky");
const dataBefore = new FormData(form);
```

`dataBefore` giữ danh sách mục ở thời điểm tạo. Nếu người dùng sau đó bỏ chọn Accessibility và đánh dấu CSS, nó vẫn chứa:

```js
dataBefore.getAll("chu-de"); // ["html", "a11y"]
```

Để lấy trạng thái mới:

```js
const dataAfter = new FormData(form);
console.log(dataAfter.getAll("chu-de"));
// Ví dụ: ["html", "css"] sau khi người dùng đổi lựa chọn.
```

Điều này giải thích một số trường hợp:

- Console kiểm tra FormData **trước khi** sửa form.
- Người dùng đổi checkbox rồi bấm Gửi.
- Network phản ánh trạng thái **lúc gửi**, khác với snapshot Console cũ.

Trước khi kết luận dữ liệu sai, hãy bảo đảm **thời điểm lấy snapshot** và **trạng thái điều khiển** là cùng một thời điểm.

## 12. Nút gửi có thể đổi cả `action`, `method` và `enctype`

Với form mẫu, nút **Lưu nháp** có:

```html
<button type="submit"
        name="hanh-dong"
        value="nhap"
        formaction="/dang-ky/nhap"
        formnovalidate>
  Lưu nháp
</button>
```

Người học cần phân biệt:

1. **Dữ liệu submitter**: `hanh-dong=nhap` là một mục tên–giá trị trong payload.
2. **Thuộc tính override của submitter**: `formaction` đổi URL xử lý, không phải một trường dữ liệu.
3. **Constraint validation**: `formnovalidate` có thể cho lần gửi ấy bỏ qua kiểm tra ràng buộc native, **không tắt kiểm tra ở server**.

### Bảng các thuộc tính trên submitter

| Thuộc tính | Ảnh hưởng tới lần gửi | Có tự thành mục dữ liệu FormData? |
| --- | --- | --- |
| `name="hanh-dong" value="nhap"` | Định danh thao tác được chọn trong payload. | **Có**, khi nút là submitter và đủ điều kiện. |
| `formaction="/dang-ky/nhap"` | Ghi đè URL xử lý của form. | **Không**. |
| `formmethod="get"` | Ghi đè phương thức gửi của form khi áp dụng. | **Không**. |
| `formenctype="multipart/form-data"` | Ghi đè cách mã hóa dữ liệu của form khi áp dụng. | **Không**. |
| `formtarget="_blank"` | Ghi đè ngữ cảnh điều hướng/đích hiển thị khi áp dụng. | **Không**. |
| `formnovalidate` | Bỏ qua constraint validation native cho lần gửi ấy. | **Không**. |

Ví dụ thử ghi đè phương thức:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Từ khóa</label>
  <input id="q" name="q" value="HTML">

  <button type="submit" name="hanh-dong" value="tim">
    Tìm
  </button>

  <button type="submit"
          name="hanh-dong"
          value="luu"
          formaction="/tim-kiem/luu"
          formmethod="post">
    Lưu truy vấn
  </button>
</form>
```

Khi bấm **Tìm**, request native có thể là GET tới `/tim-kiem`, với query:

```text
q=HTML&hanh-dong=tim
```

Khi bấm **Lưu truy vấn**, request native có thể là POST tới `/tim-kiem/luu`, với:

```text
q=HTML
hanh-dong=luu
```

**Cả hai có thể cùng được đọc bằng `new FormData(form, submitter)`**, nhưng thuộc tính `formmethod` **không được gói bên trong chính FormData**. Để biết phương thức và URL thực tế, cần quan sát submitter/thuộc tính hiệu lực và **Network → Headers**.

## 13. Mở Network đúng cách trước khi gửi form

Quy trình cơ bản trong trình duyệt có DevTools:

1. Mở trang có form thử trên **một HTTP server**, không nhất thiết trang đã có backend xử lý thành công nhưng cần biết URL request đích.
2. Mở DevTools → **Network**.
3. Bật **Preserve log** hoặc chức năng giữ request sau khi điều hướng, vì form native thường tải trang mới.
4. Nếu cần, chọn bộ lọc **All** trước để không bỏ mất request tài liệu.
5. Chọn một trạng thái kiểm thử xác định: tên Lan, HTML + Accessibility, định dạng Web + PDF.
6. Bấm **Gửi đăng ký** và tìm request tới `/dang-ky/gui`.
7. Mở request, xem **Headers**: Request URL, Request Method, Status Code và Content-Type khi có.
8. Xem **Payload**: Form Data / Request Payload / Query String Parameters tùy phương thức và mã hóa.
9. Quay lại form, khôi phục trạng thái và bấm **Lưu nháp**, rồi kiểm tra request tới `/dang-ky/nhap`.
10. Đối chiếu chính xác các cặp tên–giá trị, nhất là **những tên lặp và `hanh-dong`**.

Tên tab và cách DevTools hiển thị có thể khác theo phiên bản trình duyệt. Trong Chromium, payload form thường được hiển thị theo cặp tên–giá trị và có lựa chọn xem nguồn/raw khi cần.

### Đừng suy diễn chỉ từ HTTP status

Nếu endpoint thử trả 404 do chưa có backend, request có thể **vẫn được gửi với payload đúng**. Trái lại, status 200 từ server cũng **chưa chứng minh hệ thống đã lưu dữ liệu đúng**: backend có thể trả trang HTML thành công cho một lỗi nghiệp vụ hoặc bỏ qua một trường trùng tên.

Phân biệt:

- **Request được tạo** và có dữ liệu.
- **Server trả HTTP response**.
- **Server chấp nhận, phân tích và xử lý nghiệp vụ**.

Đó là ba kiểm tra khác nhau.

## 14. Mục tiêu đối chiếu Network cho form mẫu

### Khi bấm “Gửi đăng ký”

Network → Headers dự kiến:

```text
Request Method: POST
Request URL: [origin đang dùng]/dang-ky/gui
```

Với mã hóa native mặc định của form POST `application/x-www-form-urlencoded`, các mục logic của body là:

```text
ten = Lan
chu-de = html
chu-de = a11y
dinh-dang = web
dinh-dang = pdf
muc-do = co-ban
ghi-chu = Học theo ví dụ
hanh-dong = gui
```

Biểu diễn URL-encoded có thể trông gần như:

```text
ten=Lan&chu-de=html&chu-de=a11y&dinh-dang=web&dinh-dang=pdf&muc-do=co-ban&ghi-chu=H%E1%BB%8Dc+theo+v%C3%AD+d%E1%BB%A5&hanh-dong=gui
```

**Lưu ý:** một số ký tự/giá trị có thể được browser chuẩn hóa hoặc encode theo quy tắc tương ứng; cách DevTools trình bày dạng decoded khác cách hiển thị raw. Hãy đối chiếu **tên và giá trị sau giải mã**, không chỉ chuỗi byte hiển thị.

### Khi bấm “Lưu nháp”

Network → Headers dự kiến:

```text
Request Method: POST
Request URL: [origin đang dùng]/dang-ky/nhap
```

Và cuối payload là:

```text
hanh-dong = nhap
```

Các trường khác giữ nguyên nếu người dùng chưa sửa trạng thái. Không xuất hiện `hanh-dong=gui` từ nút không được chọn.

### Ma trận đối chiếu

| Dấu hiệu | Gửi đăng ký | Lưu nháp | Nguồn kiểm chứng |
| --- | --- | --- | --- |
| Nút được chọn | `value="gui"` | `value="nhap"` | `event.submitter` hoặc hành động thật. |
| Trường `hanh-dong` | `gui` | `nhap` | FormData với submitter và Network payload. |
| URL đích | `/dang-ky/gui` | `/dang-ky/nhap` | Network Headers + `formaction`. |
| Phương thức | POST | POST | Network Headers + form/submitter. |
| Checkbox được chọn | `html`, `a11y` | `html`, `a11y` | `getAll("chu-de")` + Network. |
| Định dạng được chọn | `web`, `pdf` | `web`, `pdf` | `getAll("dinh-dang")` + Network. |
| Input disabled `ma-phu` | Không có | Không có | FormData + Network. |
| Kiểm tra `required` | Áp dụng | Bỏ qua native do `formnovalidate` | Thử gửi tên rỗng. |

**Đừng coi bảng là kết quả đo đã có.** Đây là **kết quả dự đoán** trên form mẫu ở trạng thái chỉ định; cần chạy test thực tế nếu muốn khẳng định môi trường đang triển khai đúng.

## 15. GET khác POST ở vị trí dữ liệu trong Network

Với form GET:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Tìm bài học</label>
  <input id="q" name="q" value="HTML & DOM">
  <button type="submit" name="nguon" value="form">
    Tìm kiếm
  </button>
</form>
```

Khi submit native, URL có thể có query:

```text
/tim-kiem?q=HTML+%26+DOM&nguon=form
```

Network thường cho thấy dữ liệu trong **Query String Parameters** hoặc URL, vì GET thông thường mã hóa danh sách dữ liệu vào query. Nếu ở Console gọi:

```js
const form = document.querySelector("form");
const button = form.querySelector('button[type="submit"]');
const data = new FormData(form, button);

console.log(data.get("q"));     // "HTML & DOM"
console.log(data.get("nguon")); // "form"
```

thì FormData chứa **giá trị đã giải mã**. Sự khác nhau giữa `"HTML & DOM"` và `HTML+%26+DOM` trong URL là chuyện **URL encoding**, không phải mất dữ liệu.

### Đừng dùng GET để thay đổi trạng thái nhạy cảm

GET thích hợp với tìm kiếm và truy xuất dữ liệu, nơi URL có thể chia sẻ/lưu lịch sử. POST thường dùng cho thao tác thay đổi trạng thái. Server cần xác thực, phân quyền, validation và CSRF protection tùy ngữ cảnh; **không tin dữ liệu chỉ vì browser gửi qua form**.

### Khi form có phương thức GET mà nút dùng `formmethod="post"`

Đích và nơi chứa dữ liệu có thể khác theo nút, mặc dù:

```js
new FormData(form, submitter)
```

vẫn trả về các mục tên–giá trị tương ứng. Hãy nhìn **Request Method** trước khi tìm payload ở body.

## 16. Native form POST và `fetch()` với FormData không nhất thiết cùng mã hóa

Giả sử:

```html
<form id="dang-ky"
      action="/dang-ky/gui"
      method="post">
  <!-- Các trường... -->
</form>
```

Nếu gửi theo cơ chế native bình thường, `enctype` mặc định trong POST là:

```text
application/x-www-form-urlencoded
```

Nhưng nếu dùng:

```js
const form = document.querySelector("#dang-ky");
const submitter = form.querySelector(
  'button[name="hanh-dong"][value="gui"]'
);
const data = new FormData(form, submitter);

await fetch("/dang-ky/gui", {
  method: "POST",
  body: data
});
```

thì browser thường gửi phần body với:

```text
Content-Type: multipart/form-data; boundary=...
```

Do đó **cùng danh sách tên–giá trị** có thể dẫn tới **body HTTP có cách mã hóa khác nhau**. Đừng so sánh hai request theo chuỗi raw rồi kết luận dữ liệu sai chỉ vì một bên URL-encoded và bên kia multipart.

### Đừng tự đặt Content-Type multipart khi dùng `fetch` với FormData

Không nên:

```js
await fetch("/dang-ky/gui", {
  method: "POST",
  headers: {
    "Content-Type": "multipart/form-data"
  },
  body: new FormData(form)
});
```

Khi `body` là FormData, trình duyệt cần tự thiết lập **boundary** phù hợp. Nếu tự ghi header `multipart/form-data` mà không có boundary tương ứng, server có thể không parse được nội dung.

Thường nên:

```js
await fetch("/dang-ky/gui", {
  method: "POST",
  body: new FormData(form, submitter)
});
```

**Nhưng đây vẫn chỉ là ví dụ gửi AJAX:** để chạy thật, cần có form/submitter hợp lệ, endpoint phù hợp, xử lý lỗi/đáp ứng, CSRF/authentication và các điều kiện nghiệp vụ. Không tự gắn `fetch()` vào mọi form khi native submit đã đủ.

### Nếu muốn gửi URL-encoded bằng fetch

Với **chỉ dữ liệu văn bản** và backend được thiết kế nhận URL-encoded:

```js
const data = new FormData(form, submitter);
const params = new URLSearchParams(data);

await fetch("/dang-ky/gui", {
  method: "POST",
  body: params
});
```

`URLSearchParams` giữ các tên lặp, nhưng **không phải lựa chọn chung cho file upload**: các mục kiểu `File` không được chuyển thành nội dung file thực tương đương multipart. Chỉ dùng kỹ thuật này khi hợp đồng API và kiểu dữ liệu cho phép.

## 17. `formdata` event có thể thay đổi danh sách trước khi gửi

HTML có sự kiện **`formdata`**, được phát khi danh sách dữ liệu form được xây dựng theo các điều kiện tương ứng, bao gồm việc tạo `new FormData(form)`.

Ví dụ:

```html
<form id="dang-ky"
      action="/dang-ky/gui"
      method="post">
  <input name="ten" value="Lan">
  <button type="submit" name="hanh-dong" value="gui">Gửi</button>
</form>
```

```js
const form = document.querySelector("#dang-ky");

form.addEventListener("formdata", (event) => {
  event.formData.append("nguon", "form-html");
});

const submitter = form.querySelector("button");
const data = new FormData(form, submitter);

console.log(data.get("nguon"));     // "form-html"
console.log(data.get("hanh-dong")); // "gui"
```

Ở đây `nguon` **không có input tương ứng trong HTML**, mà được listener bổ sung. Vì vậy trong form thực, nếu thấy **Network có mục không tìm thấy trong DOM**, hãy kiểm tra cả các handler `formdata` và đoạn mã xây body.

### Tránh đệ quy vô hạn trong listener

Không làm:

```js
form.addEventListener("formdata", (event) => {
  // Sai: tạo FormData khác có thể kích hoạt sự kiện formdata lặp lại.
  const again = new FormData(form);
});
```

Trong listener `formdata`, sử dụng **`event.formData` đã được truyền vào**:

```js
form.addEventListener("formdata", (event) => {
  event.formData.append("nguon", "form-html");
});
```

**Chú ý khi so sánh:** `new FormData(form)` cũng có thể kích hoạt listener này. Việc gọi FormData trong Console không nhất thiết là phép đo “không có code can thiệp” nếu trang đã đăng ký listener.

## 18. `submit` event khác `formdata` event và dữ liệu ở Network

| Thời điểm | Cách bắt | Bạn quan sát được gì? |
| --- | --- | --- |
| Người dùng cố gửi form hợp lệ | `form.addEventListener("submit", ...)` | `event.submitter`, trạng thái hiện tại, có thể quyết định chặn submit. |
| Khi danh sách dữ liệu được xây | `form.addEventListener("formdata", ...)` | `event.formData` để quan sát/chỉnh mục dữ liệu. |
| Khi browser/client thật sự gửi request | DevTools → Network | URL, method, content type và payload thực gửi. |
| Khi backend xử lý | Response/server-side kiểm tra | Server chấp nhận, từ chối hoặc xử lý thế nào. |

### Constraint validation có thể ngăn sự kiện `submit`

```html
<form action="/dang-ky" method="post">
  <label for="email">Email (bắt buộc)</label>
  <input id="email" name="email" type="email" required>
  <button type="submit">Gửi</button>
</form>
```

Nếu email trống, trình duyệt thường chặn lần gửi native vì ràng buộc `required`, và **handler `submit` có thể không được chạy**. Khi đó không có request ở Network tương ứng.

**Tuy nhiên,** bạn vẫn có thể chạy `new FormData(form)` trong Console để quan sát trạng thái dữ liệu (kể cả trường rỗng), vì constructor **không cần form vượt qua validation để tạo danh sách mục**.

### `formnovalidate` làm thay đổi đường kiểm tra

Trong form mẫu:

```html
<button type="submit"
        name="hanh-dong"
        value="nhap"
        formnovalidate>
  Lưu nháp
</button>
```

có thể kích hoạt lần gửi dù một trường `required` đang rỗng, vì validation native được bỏ qua cho submitter đó. **Backend vẫn phải kiểm tra** dữ liệu cho hành động lưu nháp theo quy tắc riêng.

### `preventDefault()` khiến Console có dữ liệu nhưng Network không có request

```js
form.addEventListener("submit", (event) => {
  event.preventDefault();
  const data = new FormData(form, event.submitter);
  console.table(Array.from(data.entries()));
});
```

Ở đây handler chủ động **ngăn điều hướng/gửi native**. Việc có dữ liệu trong Console **không chứng minh request đã rời trình duyệt**. Nếu script không gửi fetch riêng, tab Network không có request form.

## 19. `requestSubmit()` khác `submit()` khi gỡ lỗi

Hai API thường bị nhầm:

```js
const form = document.querySelector("#dang-ky");
const draftButton = form.querySelector(
  'button[name="hanh-dong"][value="nhap"]'
);

// Gửi thông qua luồng form với submitter cụ thể:
form.requestSubmit(draftButton);
```

So với:

```js
// Cơ chế submit trực tiếp truyền thống:
form.submit();
```

Khác biệt quan trọng:

- `form.requestSubmit(submitter)` kích hoạt luồng submit có **constraint validation khi áp dụng** và sự kiện `submit`. Với nút Lưu nháp, `formnovalidate` của submitter được xét.
- `form.requestSubmit()` không truyền nút cụ thể nên không nên kỳ vọng sẽ tự chọn nút Gửi hay Lưu nháp có `name=value` theo ý bạn.
- `form.submit()` truyền thống **bỏ qua tương tác constraint validation và không phát sự kiện `submit`** như một lần người dùng kích hoạt submitter.
- Lời gọi `requestSubmit(submitter)` với submitter không đúng loại hoặc không thuộc form có thể báo lỗi.

### Vì sao `form.submit()` khiến payload “mất” `hanh-dong`?

Vì bạn không kích hoạt **nút submit cụ thể**, nên không có lý do để gửi `name=value` của một trong hai nút như lần người dùng bấm nút đó.

Để tái hiện đúng một lần bấm **Lưu nháp**:

```js
form.requestSubmit(draftButton);
```

Hãy kiểm tra lại Network. **Không thay `requestSubmit()` bằng `submit()` chỉ để tránh validation**; sự khác nhau về semantics và sự kiện có thể làm lệch cả dữ liệu lẫn quy trình xử lý.

## 20. `disabled`, `readonly`, `fieldset` và trường “biến mất”

Những trường hiện trên màn hình nhưng không có trong payload thường gây bối rối.

### Điều khiển `disabled`

```html
<label for="ma">Mã nội bộ</label>
<input id="ma"
       name="ma"
       value="ABC"
       disabled>
```

Điều khiển disabled thường **không đóng góp mục dữ liệu** khi browser xây dữ liệu form.

### Điều khiển `readonly`

```html
<label for="ma-nguoi-dung">Mã tham chiếu</label>
<input id="ma-nguoi-dung"
       name="ma-tham-chieu"
       value="ABC"
       readonly>
```

Input văn bản readonly vẫn có thể được đưa vào dữ liệu gửi theo quy tắc phù hợp. Nhưng **readonly không phải bảo mật**: người dùng vẫn có thể sửa request thủ công. Backend không được tin giá trị vì UI khóa sửa.

### `fieldset disabled`

```html
<fieldset disabled>
  <legend>Thông tin phụ</legend>
  <label>
    Mã:
    <input name="ma-phu" value="ABC">
  </label>
</fieldset>
```

Input bên trong fieldset bị vô hiệu hóa hiệu dụng và thường không được gửi. **Ngoại lệ chuẩn:** một số điều khiển nằm bên trong **phần tử `legend` đầu tiên** của fieldset có thể không chịu trạng thái disabled do fieldset đó. Khi dữ liệu có vẻ bất thường, hãy xem cấu trúc DOM thật thay vì chỉ tìm thuộc tính `disabled` trên input.

### Bảng đối chiếu

| Trạng thái điều khiển | Có thể focus? | Thường được đưa vào form data? |
| --- | --- | --- |
| Input văn bản bình thường có `name` | Có | Có. |
| Input văn bản `readonly` có `name` | Thường có | Có. |
| Input `disabled` | Không theo cách focus thường | Không. |
| Input trong `fieldset disabled` (ngoài ngoại lệ legend) | Không theo cách thường | Không. |
| Input có `id` nhưng **không có `name`** | Có thể | Không tạo cặp tên–giá trị thông thường. |
| Checkbox không được chọn | Có thể | Không. |
| Radio không được chọn | Có thể | Không. |

## 21. Checkbox mặc định `"on"` nếu không có `value`

Ví dụ:

```html
<label>
  <input type="checkbox" name="dong-y" checked>
  Tôi đồng ý
</label>
```

Nếu checkbox này được gửi trong trạng thái checked và không có thuộc tính `value`, giá trị mặc định của nó thường là:

```text
dong-y = on
```

Nếu unchecked, nó **không tạo cặp `dong-y`**.

Vì vậy khi Network cho thấy `dong-y=on`, **không có nghĩa browser tự chuyển giá trị sang boolean `true`**. Đó là giá trị chuỗi theo quy tắc checkbox.

Nếu muốn ý nghĩa rõ:

```html
<label>
  <input type="checkbox"
         name="dong-y"
         value="co"
         required>
  Tôi đồng ý với điều khoản
</label>
```

Backend cần kiểm tra giá trị và điều kiện đồng ý theo nghiệp vụ thực, không chỉ coi việc một chuỗi được gửi là bằng chứng thỏa thuận hợp lệ trong mọi tình huống.

## 22. `select multiple` tạo các mục lặp như checkbox

```html
<label for="dinh-dang">Định dạng</label>
<select id="dinh-dang" name="dinh-dang" multiple>
  <option value="web" selected>Web</option>
  <option value="pdf" selected>PDF</option>
  <option value="epub">EPUB</option>
</select>
```

FormData cho:

```js
data.getAll("dinh-dang"); // ["web", "pdf"]
```

**Không tự đổi thành chuỗi `web,pdf`** trừ khi schema backend yêu cầu đúng cách đó. Với form native, mỗi option được chọn tạo một mục cùng tên theo cơ chế HTML.

### Nếu không chọn option nào?

Một select multiple **có thể không đóng góp mục nào** của tên đó khi không có option được chọn.

Khác với một trường text rỗng có thể tạo:

```text
ghi-chu =
```

một nhóm checkbox không chọn hay select multiple không chọn có thể khiến:

```js
data.getAll("dinh-dang"); // []
```

Không đồng nhất **không có key** với **key có value rỗng** trong backend. Hai trạng thái này có thể cần xử lý khác nhau.

## 23. Điều khiển thuộc form dù nằm ngoài thẻ `form`

HTML cho phép một số điều khiển liên kết với form thông qua thuộc tính `form`:

```html
<form id="dang-ky"
      action="/dang-ky/gui"
      method="post">
  <label for="ten">Tên</label>
  <input id="ten" name="ten" value="Lan">
</form>

<button type="submit"
        form="dang-ky"
        name="hanh-dong"
        value="ngoai-form">
  Gửi form ở trên
</button>
```

Nút nằm **ngoài phần tử form trong DOM**, nhưng thuộc về form có `id="dang-ky"` qua thuộc tính `form="dang-ky"`. Nó có thể là submitter hợp lệ cho form đó:

```js
const form = document.querySelector("#dang-ky");
const button = document.querySelector(
  'button[form="dang-ky"]'
);

const data = new FormData(form, button);
console.log(data.get("hanh-dong")); // "ngoai-form"
```

Do đó khi debug, **đừng chỉ tìm các nút là con của form** bằng `form.querySelectorAll("button")` rồi kết luận không có submitter. Hãy kiểm tra **form owner** thực của điều khiển; với DOM API, thuộc tính `button.form` có thể cho biết nó thuộc form nào.

### Trường ngoài form cũng có thể tham gia

```html
<form id="mau"></form>
<input form="mau" name="nguon" value="ngoai">
```

Input này có thể được tính vào FormData của form `mau` dù không nằm trong thẻ `form`. Điều đó giải thích trường hợp Network có tên mà nhìn vào riêng nội dung bên trong form chưa thấy.

## 24. `input type="image"`: submitter có thể tạo tọa độ thay vì `name=value`

Trường hợp nâng cao:

```html
<form action="/tim-kiem" method="get">
  <label for="q">Tìm</label>
  <input id="q" name="q">
  <input type="image"
         name="nut-tim"
         src="/images/tim.png"
         alt="Tìm kiếm"
         width="40"
         height="40">
</form>
```

Khi người dùng kích hoạt **image submit button**, trình duyệt có thể gửi dữ liệu vị trí click, chẳng hạn:

```text
nut-tim.x = 12
nut-tim.y = 15
```

Đây là hai tên dữ liệu có hậu tố tọa độ, **không giống** `hanh-dong=gui` của nút `button` thông thường. Giá trị tọa độ thực phụ thuộc vị trí kích hoạt; thao tác bàn phím hoặc submit theo API có thể cho tọa độ mặc định thích hợp.

Nếu chỉ muốn một nút submit đáng tin và dễ đọc, `<button type="submit">Tìm</button>` thường đơn giản hơn. Đừng coi ví dụ tọa độ là kết quả cố định của mọi client.

## 25. File input: giá trị trong FormData không nhất thiết là chuỗi

Nếu form có tệp:

```html
<form action="/nop-bai"
      method="post"
      enctype="multipart/form-data">
  <label for="bai-tap">Nộp bài tập HTML</label>
  <input id="bai-tap"
         type="file"
         name="tep-bai-tap"
         accept=".html,text/html">
  <button type="submit" name="hanh-dong" value="nop">
    Nộp bài
  </button>
</form>
```

Một mục FormData có thể mang **`File`** thay vì chuỗi:

```js
const form = document.querySelector("form");
const button = form.querySelector('button[type="submit"]');
const data = new FormData(form, button);
const file = data.get("tep-bai-tap");

if (file instanceof File) {
  console.log({
    fileName: file.name,
    size: file.size,
    type: file.type
  });
}
```

Đây là ví dụ kiểm tra **metadata** trong môi trường test. Không tự động log nội dung tệp hoặc tên tệp riêng tư trong môi trường sản xuất.

### Vì sao so sánh với Network có thể khó?

- Khi gửi multipart, Network có thể hiển thị tên phần, filename, Content-Type, boundary và nội dung từng phần theo cách của DevTools.
- `data.get("tep-bai-tap")` có thể là đối tượng `File`, nên in object không giống các trường text.
- Khi người dùng chưa chọn tệp, cần kiểm tra hành vi form/browser và quy tắc filename; đừng mặc định cứ có `input type=file` là server nhận tệp có nội dung thật.
- `URLSearchParams(new FormData(form))` không chuyển nội dung `File` thành multipart upload đúng nghĩa.

**Điểm học chính:** hãy so sánh **danh sách các mục và kiểu dữ liệu** chứ không chỉ so chuỗi JSON của toàn bộ FormData.

## 26. Backend có thể hiểu tên lặp khác cách Console hiển thị

Ví dụ request gửi:

```text
chu-de=html&chu-de=a11y&dinh-dang=web&dinh-dang=pdf
```

Trong browser, FormData cho:

```js
data.getAll("chu-de");    // ["html", "a11y"]
data.getAll("dinh-dang"); // ["web", "pdf"]
```

Nhưng backend có thể:

- Trả về **mảng** nếu framework/parser giữ tất cả giá trị trùng tên.
- Chỉ lấy **giá trị đầu** nếu code truy cập phần tử đầu tiên.
- Chỉ lấy **giá trị cuối** nếu parser hoặc logic đã chuyển thành map một giá trị.
- Yêu cầu tên dạng `chu-de[]` theo convention của framework.
- Từ chối request vì schema yêu cầu danh sách JSON thay cho form URL-encoded.

Vì vậy khi Network chứng minh **hai mục `chu-de` đã được gửi**, nhưng server chỉ lưu một giá trị, lỗi có thể nằm ở **bộ phân tích request hoặc code backend**, không phải ở checkbox HTML.

### Quy trình kiểm tra hai phía

1. Xác nhận input trên HTML có cùng `name`.
2. Xác nhận hai checkbox thực sự checked.
3. Xem `new FormData(form, submitter).getAll("chu-de")`.
4. Xác nhận Network có hai mục tên `chu-de`.
5. Xác nhận server đang dùng parser cho đúng `Content-Type`.
6. Xác nhận backend đọc **toàn bộ giá trị** chứ không vô tình gọi một API chỉ lấy một mục.
7. Đối chiếu schema hợp đồng: tên `chu-de`, `chu-de[]` hoặc một biểu diễn khác.
8. Kiểm tra validation để chắc giá trị ngoài danh sách cho phép bị từ chối.

**Không sửa HTML bằng cách tự thêm dấu `[]` trước khi biết backend yêu cầu gì.** Thay đổi tên có thể làm hợp đồng API đang hoạt động bị phá vỡ.

## 27. Phát hiện sự khác nhau do JavaScript sửa FormData

Xét một handler gửi AJAX:

```js
const form = document.querySelector("#dang-ky");

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const data = new FormData(form);
  data.set("chu-de", "html");

  await fetch("/dang-ky/gui", {
    method: "POST",
    body: data
  });
});
```

Nếu ban đầu hai checkbox HTML và Accessibility được chọn, câu lệnh:

```js
data.set("chu-de", "html");
```

sẽ làm danh sách FormData chỉ còn **một mục `chu-de=html`**. Đồng thời handler dùng `new FormData(form)` không truyền submitter, nên có thể thiếu `hanh-dong=gui`.

Network của request `fetch` lúc này không giống payload native.

### Hướng sửa nếu backend thực sự cần AJAX

```js
const form = document.querySelector("#dang-ky");

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submitter = event.submitter;

  const data = submitter
    ? new FormData(form, submitter)
    : new FormData(form);

  // Không dùng set() để gộp các tên vốn cần nhiều giá trị.
  // Cần chọn endpoint/method hiệu lực đúng với submitter,
  // đồng thời xử lý response, validation, bảo mật và lỗi mạng.
});
```

**Ví dụ trên dừng ở bước tạo dữ liệu.** Nó cố ý không tự gửi, vì đoạn code AJAX đúng phải xử lý cả `formaction`, `formmethod`, `formenctype`, submitter, validation, xác thực/CSRF, trạng thái chờ, lỗi và nguy cơ gửi trùng.

### Một giải pháp thường tốt hơn

Nếu form chỉ cần submit thông thường, **không chặn sự kiện submit** và dùng hành vi native:

```html
<form action="/dang-ky/gui" method="post">
  <!-- Các điều khiển có name và label -->
  <button type="submit" name="hanh-dong" value="gui">
    Gửi
  </button>
</form>
```

JavaScript lúc này có thể thêm tiện ích như hiển thị trạng thái hoặc kiểm tra hỗ trợ, nhưng **không phải điều kiện** để tạo request form.

## 28. Dữ liệu submitter không đủ để xác định thao tác có thành công

Giả sử Network có:

```text
hanh-dong = gui
```

Điều đó **chỉ nói client đã gửi một mục dữ liệu**. Backend cần:

- Xác nhận `hanh-dong` thuộc tập thao tác hợp lệ.
- Kiểm tra dữ liệu theo chế độ `gui` hoặc `nhap`.
- Kiểm tra quyền người dùng.
- Bảo vệ thao tác đổi trạng thái trước request giả/CSRF theo ngữ cảnh.
- Kiểm soát trùng request khi có hậu quả nghiệp vụ.
- Chỉ báo thành công sau khi xử lý thực sự hoàn tất.

Người dùng có thể **tự tạo request** với `hanh-dong=xoa-het` dù nút này không tồn tại trên UI. Do đó server không được tin giá trị submitter chỉ vì nó xuất hiện từ HTML.

### Một luồng trả kết quả HTML-native

```text
POST /dang-ky/gui
       |
       +--> Dữ liệu sai: trả HTML có lỗi và form để sửa
       |
       +--> Thành công: thực hiện nghiệp vụ
                         |
                         +--> 303 See Other
                               Location: /dang-ky/da-gui
                               |
                               v
                         GET trang xác nhận
```

Đây là mô hình **POST/Redirect/GET** phổ biến khi phù hợp; nó không tự loại bỏ hoàn toàn nguy cơ gửi trùng. **FormData và tab Network chỉ là một phần của quy trình xác minh**, không thay kiểm tra dữ liệu đã lưu ở server.

## 29. Bản ví dụ tối giản chỉ để kiểm tra FormData không gửi mạng

Nếu chưa có backend, bạn vẫn có thể mở một trang thử và kiểm tra hai submitter bằng **JavaScript thuần**, nhưng phải nói rõ rằng nó **không tạo request**.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Kiểm tra FormData không gửi HTTP</title>
</head>
<body>
  <main>
    <h1>Đối chiếu dữ liệu form</h1>

    <form id="mau" action="/vi-du" method="post">
      <fieldset>
        <legend>Chọn chủ đề</legend>
        <label>
          <input name="chu-de" type="checkbox"
                 value="html" checked>
          HTML
        </label>
        <label>
          <input name="chu-de" type="checkbox"
                 value="a11y" checked>
          Khả năng tiếp cận
        </label>
      </fieldset>

      <button type="submit"
              name="hanh-dong"
              value="gui">
        Gửi
      </button>
      <button type="submit"
              name="hanh-dong"
              value="nhap">
        Lưu nháp
      </button>
    </form>

    <h2>Danh sách mục dữ liệu</h2>
    <pre id="ket-qua">Chưa thử gửi.</pre>
    <p>
      Đây chỉ là bài thử trên trang:
      không có request HTTP tới máy chủ khi bấm nút.
    </p>
  </main>

  <script>
    const form = document.querySelector("#mau");
    const output = document.querySelector("#ket-qua");

    form.addEventListener("submit", (event) => {
      // Chặn gửi CHỈ trong bản thử không có backend này.
      event.preventDefault();

      const submitter = event.submitter;
      const data = submitter
        ? new FormData(form, submitter)
        : new FormData(form);

      const lines = Array.from(data.entries(), ([name, value]) => {
        return name + " = " + String(value);
      });
      output.textContent = lines.join("\n");
    });
  </script>
</body>
</html>
```

Khi bấm **Gửi** ở trạng thái mặc định, vùng kết quả hiển thị:

```text
chu-de = html
chu-de = a11y
hanh-dong = gui
```

Khi bấm **Lưu nháp**:

```text
chu-de = html
chu-de = a11y
hanh-dong = nhap
```

### Vì sao đây chưa phải kiểm tra Network?

Handler gọi `event.preventDefault()` để không gửi đi đâu. Vì vậy sẽ **không có request form native để xem trong Network**. Bản thử này phù hợp học cách tạo FormData và giá trị submitter; để kiểm tra **Network**, cần bỏ chặn native và gửi đến endpoint hoặc dùng môi trường test có server.

### Ghi chú về xuống dòng trong mã ví dụ

Đoạn `lines.join("\n")` ghép các mục bằng ký tự xuống dòng trong JavaScript. Phần tử `pre` giữ cách xuống dòng khi hiển thị văn bản, còn `textContent` đặt dữ liệu thành chữ thay vì diễn giải dữ liệu như HTML.

### Không dùng màn hình debug cho dữ liệu nhạy cảm

Trang thử chỉ chứa chủ đề và giá trị thao tác không nhạy cảm. Nếu bạn thêm mật khẩu, token hoặc dữ liệu riêng tư, **không hiển thị tất cả lên `pre` hoặc console**. Chỉ đưa vào những trường cần xác minh và dùng dữ liệu kiểm thử giả.

## 30. Mẫu đối chiếu Console với Network cho một lần gửi thật

Để ghi lại **chính xác submitter của lần gửi**, đặt một listener quan sát không hủy hành vi native:

```js
const form = document.querySelector("#dang-ky");

form.addEventListener("submit", (event) => {
  const submitter = event.submitter;
  const data = submitter
    ? new FormData(form, submitter)
    : new FormData(form);

  // Chỉ so sánh trường test không nhạy cảm.
  const allowedNames = new Set([
    "chu-de",
    "dinh-dang",
    "hanh-dong"
  ]);

  console.table(
    Array.from(data.entries())
      .filter(([name]) => allowedNames.has(name))
      .map(([name, value]) => ({ name, value }))
  );

  // Không gọi preventDefault(), request được gửi native.
});
```

Trong DevTools:

1. Bật **Preserve log** ở Network; nếu cần, giữ Console logs sau điều hướng.
2. Chọn hai checkbox và hai option như trạng thái mẫu.
3. Bấm Gửi hoặc Lưu nháp.
4. Xem dữ liệu log ngay trước lần gửi, sau đó mở request mới ở Network.
5. So sánh `chu-de`, `dinh-dang` và `hanh-dong`.
6. Kiểm tra endpoint/phương thức theo nút.

**Không nhất thiết mọi trình duyệt giữ log Console qua điều hướng theo cùng cách**. Nếu log biến mất, bật tùy chọn giữ log tương ứng hoặc thử trong môi trường test có trang phản hồi. Trong ứng dụng sản xuất, hãy bỏ instrumentation debug hoặc dùng cơ chế logging giới hạn dữ liệu.

### Cách xử lý nếu không thấy request

Hãy kiểm tra lần lượt:

- Form có bị chặn bởi constraint validation hay không?
- Có `event.preventDefault()` trong handler `submit` không?
- Có `formmethod="dialog"` trong ngữ cảnh dialog khiến hành vi không phải HTTP submit thông thường không?
- Nút được bấm có `type="button"` hoặc disabled không?
- Submitter có đúng form owner không?
- Có lỗi JavaScript trước khi gọi `fetch()` không?
- DevTools đang lọc bỏ loại request nào?
- Request có bị CSP, network hoặc navigation thay đổi không?

Không thấy request **không nhất thiết là Network panel lỗi**; có thể browser chưa được yêu cầu gửi dữ liệu.

## 31. Khác biệt do submit diễn ra khi nút bị disabled

Một bug điển hình:

```js
form.addEventListener("submit", (event) => {
  const button = event.submitter;
  if (button) button.disabled = true;

  const data = new FormData(form, button);
  console.log(data.get("hanh-dong"));
});
```

Khi bạn vô hiệu hóa submitter **trước khi tạo FormData**, trạng thái disabled có thể khiến dữ liệu của nút đó **không được đưa vào danh sách**. Nếu tiếp tục gửi request với dữ liệu được tạo sau khi khóa điều khiển, payload có thể thiếu `hanh-dong`.

### Thiết kế rõ thứ tự thao tác

Nếu buộc dùng AJAX:

```js
form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const submitter = event.submitter;
  const data = submitter
    ? new FormData(form, submitter)
    : new FormData(form);

  // Snapshot trước khi thay đổi trạng thái điều khiển.
  // Sau đó mới quyết định trạng thái chờ, URL và request.
});
```

**Nhưng không chỉ cần đổi vị trí dòng code:** bạn vẫn phải thiết kế việc vô hiệu hóa tạm thời, khôi phục khi lỗi, giữ focus/giá trị, và tránh báo thành công trước xác nhận backend. Đối với form cơ bản, gửi native sẽ đơn giản hơn.

### Khi dùng formdata event

Nếu trang có listener `formdata` thay đổi các mục, cần ghi nhận rằng snapshot do `new FormData()` có thể đã qua bước sửa trong listener. Đối chiếu payload cuối cùng ở Network thay vì chỉ xem DOM ban đầu.

## 32. Tên điều khiển có thể che khuất phương thức của form

Một form có điều khiển:

```html
<form id="mau">
  <input name="submit" value="ABC">
</form>
```

Trong một số tình huống DOM, việc truy cập:

```js
form.submit();
```

có thể gặp lỗi vì tên điều khiển `submit` che khuất phương thức `submit()` trên form khi được truy cập như thuộc tính. Đây là một dạng **named property collision**.

Hãy ưu tiên `name` rõ nghĩa như `ma-tham-chieu` hoặc `noi-dung`, tránh các tên dễ đụng với phương thức/properties của phần tử form.

**Điều này khác với tên `hanh-dong` bị lặp**: tên lặp là dữ liệu hợp lệ theo form, còn tên trùng với API của form là một nguy cơ khi viết JavaScript.

## 33. Từ Network tới kiểm thử phía backend

Network có thể chứng minh client đã tạo request chứa:

```text
chu-de = html
chu-de = a11y
hanh-dong = gui
```

Nhưng backend có thể chỉ lưu:

```text
chu-de = a11y
```

Hãy hỏi:

1. Server đã đọc đúng `Content-Type` chưa?
2. Parser có giữ **tất cả** giá trị trùng tên?
3. Schema có khai báo `chu-de` là mảng hay chuỗi?
4. Code xử lý có gọi API chỉ lấy một giá trị?
5. Form gửi tới endpoint tương ứng với submitter hay không?
6. Có middleware lọc giá trị hoặc đổi tên trường?
7. Validation có loại một giá trị vì không hợp lệ?
8. Có kiểm tra quyền và phản hồi lỗi rõ ràng?

**Đừng sửa payload bằng cách gửi hai chuỗi khác tên** chỉ để lách backend. Chọn một hợp đồng API rõ ràng, viết test cho tên lặp và test cả hai nút.

### Test xác nhận thật

Một endpoint test có thể nhận body rồi trả về cấu trúc đã parse, **sau khi loại dữ liệu nhạy cảm và chỉ trong môi trường được phép**. So sánh:

```text
FormData expected
        |
        v
Network request
        |
        v
Backend parsed data
        |
        v
Stored/validated result
```

Chỉ khi mọi lớp phù hợp mới có thể kết luận luồng đã hoạt động đúng. Một ảnh chụp Network không thay thế kiểm tra kết quả thực ở server.

## 34. Checklist gỡ lỗi theo thứ tự ngắn nhất

### Trên HTML và DOM

- [ ] Form có đúng `id`, `action` và `method`?
- [ ] Các control cần gửi đều có `name`?
- [ ] Nhóm checkbox cùng tên có đúng `value` và `checked`?
- [ ] Select `multiple` có những option nào đang selected?
- [ ] Radio cùng tên có đúng một lựa chọn được chọn?
- [ ] Có control `disabled` hoặc `fieldset disabled`?
- [ ] Có điều khiển ngoài form được liên kết bằng thuộc tính `form`?
- [ ] Hai nút submit có đúng `type="submit"`, `name` và `value` khác nhau?

### Trên FormData và JavaScript

- [ ] Đã dùng `getAll()` cho tên lặp, không chỉ `get()`?
- [ ] Có sử dụng `new FormData(form, event.submitter)` để quan sát đúng nút gửi?
- [ ] Snapshot được tạo tại đúng thời điểm trước khi thay trạng thái điều khiển?
- [ ] Có `set()` làm mất mục trùng, hoặc `Object.fromEntries()` làm phẳng dữ liệu?
- [ ] Có `formdata` event tự thêm/xóa mục?
- [ ] Có `preventDefault()` khiến browser không gửi native?
- [ ] Có gọi `form.submit()` thay vì `requestSubmit(submitter)`?
- [ ] Có phần tử `name="submit"` che API form không?

### Trên Network và server

- [ ] Bật Preserve log trước khi gửi form native?
- [ ] Kiểm tra Request Method và URL thật theo submitter?
- [ ] Kiểm tra query đối với GET, body đối với POST?
- [ ] Kiểm tra Content-Type và mã hóa URL-encoded/multipart?
- [ ] Có đủ mọi cặp tên lặp và giá trị submitter, không chỉ một object JSON?
- [ ] Backend có parse tất cả giá trị và xử lý đúng nút Gửi/Lưu nháp?
- [ ] Server validation, bảo mật và phản hồi thành công/lỗi đã được kiểm chứng?
- [ ] Không ghi log mật khẩu, token, file riêng tư hoặc dữ liệu cá nhân ngoài phạm vi được phép?

## 35. Những nhầm lẫn thường gặp khi đối chiếu

| Hiện tượng | Giải thích có thể xảy ra | Cách xác minh |
| --- | --- | --- |
| `get("chu-de")` chỉ trả một mục | `get()` lấy giá trị đầu. | `getAll("chu-de")` / `entries()`. |
| `Object.fromEntries(fd)` chỉ có `a11y` | Object làm mất key lặp. | So sánh mảng entries gốc. |
| FormData không có `hanh-dong` | Gọi constructor không có submitter. | Truyền `event.submitter`. |
| Network có `hanh-dong=nhap` nhưng Console không có | Native submission biết submitter. | Tạo `new FormData(form, draftButton)`. |
| Network tới URL Lưu nháp | `formaction` ghi đè action. | Headers + thuộc tính submitter. |
| Network là GET dù form ghi POST | Submitter có `formmethod="get"` hoặc script tự gửi. | Headers và mã thực. |
| FormData có hai `chu-de` nhưng server chỉ lưu một | Backend parse/map làm mất tên lặp. | Kiểm tra parser và schema. |
| Input `ma-phu` không có trong payload | Disabled. | Kiểm tra disabled/fieldset. |
| Checkbox gửi `on` | Thiếu thuộc tính `value`. | Elements và `getAll()`. |
| Không có request dù bấm submit | Validation chặn, `preventDefault()`, nút sai loại... | Kiểm tra handler và validity. |
| FormData test có dữ liệu nhưng Network trống | FormData không tự gửi. | Gửi native hoặc fetch thực. |
| POST native và fetch khác Content-Type | URL-encoded vs multipart. | Headers và decoded payload. |
| Tên `chu-de[]` xuất hiện nguyên dạng | `[]` là chuỗi name trong HTML. | Kiểm tra schema backend. |
| `FormData` có thêm `nguon` | Listener `formdata` hoặc script đã append. | Tìm handler ở code được phép kiểm tra. |
| FormData snapshot cũ khác request | Người dùng đã thay lựa chọn sau snapshot. | Tạo snapshot tại submit. |
| Nút submit đang disabled thì thiếu value | Disabled có thể bị loại khỏi entry list. | Tạo FormData trước khi khóa nút. |
| Bấm ảnh submit thấy `nut-tim.x` / `nut-tim.y` | Image submitter gửi tọa độ. | Kiểm tra loại input. |
| Upload hiện `File` thay vì chuỗi | File input tạo giá trị kiểu File. | Kiểm tra filename/size/type an toàn. |
| Browser báo 200 nhưng dữ liệu chưa lưu | Response HTTP không đồng nghĩa nghiệp vụ thành công. | Xác minh server. |

### Nguyên tắc tổng quát

**FormData là danh sách các mục, không phải object JSON có key duy nhất.** **Submitter là ngữ cảnh của lần gửi**, không chỉ là nút được tô màu. **Network là bằng chứng request**, không tự là bằng chứng backend đã chấp nhận và lưu thành công.

## 36. Bài thử có đối chứng: giữ một biến thay đổi mỗi lần

Khi kiểm tra một bug khó, đừng đồng thời thay checkbox, nút gửi, kiểu mã hóa và code backend. Tốt hơn là làm theo bảng thí nghiệm:

| Lần thử | Trạng thái form | Cách gửi | Điều cần so sánh |
| --- | --- | --- | --- |
| A | Mặc định: HTML + A11y, Web + PDF | Click **Gửi đăng ký** native | Network có `hanh-dong=gui`, POST `/dang-ky/gui`. |
| B | Giữ nguyên trạng thái | Click **Lưu nháp** native | Network có `hanh-dong=nhap`, POST `/dang-ky/nhap`. |
| C | Giữ nguyên trạng thái | `new FormData(form)` | Có tên lặp, **không có submitter**. |
| D | Giữ nguyên trạng thái | `new FormData(form, draftButton)` | Có tên lặp và `hanh-dong=nhap`, **không gửi HTTP**. |
| E | Bỏ A11y, chọn CSS | Click Gửi native | `chu-de=html` và `chu-de=css`. |
| F | Giữ trạng thái E | Chuyển FormData bằng `Object.fromEntries()` | Object chỉ còn một thuộc tính `chu-de`. |
| G | Giữ trạng thái E | Dùng `data.set("chu-de", "html")` | FormData đã bị thay: một mục `chu-de`. |
| H | Tên hiển thị rỗng | Click Gửi native | Có thể bị browser validation chặn, không có request. |
| I | Tên hiển thị rỗng | Click Lưu nháp native | Có thể gửi vì `formnovalidate`, backend vẫn kiểm tra. |

### Cách ghi kết quả

Trong môi trường kiểm thử, ghi:

```text
Lần thử:
Submitter:
URL / phương thức dự kiến:
Danh sách entries trong FormData:
URL / phương thức ở Network:
Payload ở Network:
HTTP response:
Kết quả backend (nếu được phép xác minh):
Kết luận:
```

Không cần đưa mật khẩu, token, giá trị tệp thật hoặc dữ liệu cá nhân vào báo cáo debug. Hãy dùng **dữ liệu giả**, chụp chỉ vùng cần thiết và xóa/tránh chia sẻ thông tin nhạy cảm.

## 37. Bài tập thực hành

Hãy làm bài trước khi mở phần tự đối chiếu. Trừ khi đề nói khác, sử dụng form ở **mục 2** với trạng thái mặc định: `ten=Lan`, checkbox HTML và A11y được chọn, select Web và PDF được chọn, radio Cơ bản được chọn, textarea chứa “Học theo ví dụ” và input mã phụ bị disabled. Mọi URL máy chủ trong bài là giả định; **không coi status 200, kết quả lưu hoặc việc endpoint tồn tại là dữ kiện đã biết**.

### Bài 1: Viết toàn bộ mục từ `FormData(form)`

Không bấm submitter, chạy:

```js
const form = document.querySelector("#dang-ky");
const data = new FormData(form);
```

Hãy liệt kê **tất cả cặp tên–giá trị**, giữ đúng thứ tự và chỉ ra mục nào không có. Vì sao hai nút gửi không đóng góp dữ liệu trong phép gọi này?

### Bài 2: So sánh `get()` với `getAll()`

Điền kết quả:

```js
data.get("chu-de");
data.getAll("chu-de");
data.get("dinh-dang");
data.getAll("dinh-dang");
data.has("ma-phu");
data.get("hanh-dong");
```

Giải thích tại sao kết quả `get()` không chứng minh một checkbox/option bị mất.

### Bài 3: Hai submitter, hai payload

Viết code lấy nút Gửi và nút Lưu nháp, sau đó tạo:

```js
const sendData = new FormData(form, sendButton);
const draftData = new FormData(form, draftButton);
```

Giải thích kết quả của `getAll("hanh-dong")` trong từng trường hợp và khẳng định xem hai dòng constructor có gửi HTTP request không.

### Bài 4: URL và phương thức trong Network

Với form ở mục 2, dự đoán **Request Method**, **Request URL** và **giá trị `hanh-dong`** khi:

1. Bấm Gửi đăng ký.
2. Bấm Lưu nháp.

Giải thích vì sao `FormData(form, draftButton)` **không tự đổi URL gửi**.

### Bài 5: Đổi lựa chọn, dự đoán tên lặp

Từ form mặc định:

- Bỏ chọn A11y.
- Đánh dấu CSS.
- Chọn thêm EPUB, giữ Web và PDF.

Hãy viết kết quả:

```js
new FormData(form).getAll("chu-de");
new FormData(form).getAll("dinh-dang");
```

Nêu vì sao thứ tự mục có thể hữu ích khi đối chiếu.

### Bài 6: `Object.fromEntries()` có làm mất thông tin không?

Với FormData có:

```text
chu-de = html
chu-de = a11y
```

Hãy giải thích kết quả:

```js
Object.fromEntries(data).["chu-de"];
```

Đoạn code có lỗi cú pháp không? Sửa biểu thức truy cập và giải thích giá trị được giữ trong object.

### Bài 7: `append()` so với `set()`

Cho:

```js
const data = new FormData();
data.append("chu-de", "html");
data.append("chu-de", "a11y");
```

Sau đó xét riêng:

1. `data.append("chu-de", "css")`.
2. `data.set("chu-de", "css")`.

Viết `getAll("chu-de")` tương ứng, giả định hai lần thử bắt đầu từ cùng trạng thái ban đầu.

### Bài 8: Checkbox thiếu `value` và dữ liệu không có key

```html
<form id="mau">
  <label>
    <input type="checkbox" name="dong-y" checked>
    Tôi đồng ý
  </label>
  <label>
    <input type="checkbox" name="nhan-tin">
    Nhận tin
  </label>
</form>
```

Hãy viết các mục FormData. Điều gì thay đổi khi bỏ chọn `dong-y`? Vì sao không nên hiểu chuỗi `"on"` là boolean tự nhiên từ API?

### Bài 9: `readonly` và `disabled`

```html
<form id="mau">
  <input name="ma-1" value="A" readonly>
  <input name="ma-2" value="B" disabled>
  <input id="ma-3" value="C">
</form>
```

Liệt kê các mục FormData. Vì sao `ma-3` không được gửi dù có ID và value? Nếu chuyển input `ma-2` từ disabled sang readonly, điều gì có thể thay đổi trong payload?

### Bài 10: GET với query và tên submitter

Cho:

```html
<form action="/tim-kiem" method="get">
  <input name="q" value="HTML & DOM">
  <button type="submit" name="nguon" value="form">
    Tìm
  </button>
</form>
```

Dự đoán URL query khi bấm Tìm. So sánh với:

```js
new FormData(form, button).get("q");
```

Tại sao dấu `&` trong giá trị không thể đưa thô vào query như dấu ngăn tham số?

### Bài 11: `formdata` event thêm trường

```js
form.addEventListener("formdata", (event) => {
  event.formData.append("nguon", "html-form");
});
```

Form ban đầu không có input `name="nguon"`. Hỏi:

1. `new FormData(form, submitter)` có thể có `nguon` không?
2. Network có thể có `nguon` không?
3. Vì sao không gọi `new FormData(form)` từ ngay trong listener?

### Bài 12: `requestSubmit()` và `submit()`

Trong form có hai nút Gửi/Lưu nháp, một script cần tái hiện chính xác thao tác Lưu nháp. Bạn chọn:

```js
form.requestSubmit(draftButton);
```

hay:

```js
form.submit();
```

Giải thích sự khác nhau về submitter, constraint validation và sự kiện `submit`.

### Bài 13: `fetch()` và `multipart/form-data`

Form native `method="post"` không khai báo enctype gửi dạng URL-encoded mặc định. Một script lại gửi:

```js
await fetch("/dang-ky/gui", {
  method: "POST",
  body: new FormData(form, submitter)
});
```

Vì sao Content-Type hai request có thể khác dù các tên–giá trị logic giống nhau? Nếu đặt thủ công header `Content-Type: multipart/form-data` mà thiếu boundary, rủi ro gì xảy ra?

### Bài 14: Mất submitter sau khi disable

```js
form.addEventListener("submit", (event) => {
  const submitter = event.submitter;
  submitter.disabled = true;
  const data = new FormData(form, submitter);
});
```

Hãy giải thích vì sao `hanh-dong` có thể không có trong `data`. Đề xuất thứ tự xử lý tốt hơn, đồng thời nói rõ giới hạn về focus và retry.

### Bài 15: Backend chỉ lưu một giá trị

Trong Network, bạn thấy:

```text
chu-de = html
chu-de = a11y
```

Nhưng dữ liệu đã lưu chỉ còn `a11y`. Hãy nêu ít nhất **năm chỗ cần kiểm tra**, và giải thích tại sao không nên kết luận ngay checkbox HTML sai.

### Bài 16: Submitter nằm ngoài form

```html
<form id="mau">
  <input name="ten" value="Lan">
</form>
<button type="submit"
        form="mau"
        name="hanh-dong"
        value="ngoai">
  Gửi
</button>
```

Button này có thể là submitter cho form không? Viết JavaScript tạo FormData với button đó. Vì sao `form.querySelector("button")` có thể trả `null`?

### Bài 17: Kịch bản đối chứng

Hãy đề xuất quy trình ít nhất 10 bước để kiểm tra trọn luồng một form có checkbox tên lặp, select multiple, hai submitter, form action riêng và backend:

- Có dữ liệu kiểm thử rõ.
- Có Console/FormData.
- Có Network/Preserve log.
- Có thử GET hoặc POST theo hợp đồng.
- Có thử JavaScript tắt.
- Có kiểm tra server parse tên lặp.
- Không log dữ liệu nhạy cảm.

### Bài 18: FormData có nghĩa là đã gửi thành công?

Một học viên chạy:

```js
const data = new FormData(form, sendButton);
console.log(data.get("hanh-dong")); // "gui"
```

rồi nói: **“Đã gửi đăng ký thành công vì FormData có `hanh-dong=gui`.”**

Hãy chỉ ra lỗi suy luận, và mô tả từng bằng chứng cần có từ DOM/FormData → Network → HTTP response → kết quả backend.

<details>
<summary>Gợi ý tự đối chiếu và lời giải</summary>

**Bài 1.** Các cặp tên–giá trị:

```text
ten = Lan
chu-de = html
chu-de = a11y
dinh-dang = web
dinh-dang = pdf
muc-do = co-ban
ghi-chu = Học theo ví dụ
```

Không có `ma-phu` vì disabled; không có `chu-de=css`, `dinh-dang=epub`, `muc-do=nang-cao` vì chưa được chọn; không có `hanh-dong` vì chưa truyền submitter.

**Bài 2.** `get("chu-de") → "html"`, `getAll("chu-de") → ["html", "a11y"]`, `get("dinh-dang") → "web"`, `getAll("dinh-dang") → ["web", "pdf"]`, `has("ma-phu") → false`, `get("hanh-dong") → null`. `get()` chỉ trả giá trị đầu.

**Bài 3.** Ví dụ:

```js
const sendButton = form.querySelector(
  'button[name="hanh-dong"][value="gui"]'
);
const draftButton = form.querySelector(
  'button[name="hanh-dong"][value="nhap"]'
);

const sendData = new FormData(form, sendButton);
const draftData = new FormData(form, draftButton);

console.log(sendData.getAll("hanh-dong"));  // ["gui"]
console.log(draftData.getAll("hanh-dong")); // ["nhap"]
```

Constructor không gửi HTTP, chỉ tạo danh sách dữ liệu.

**Bài 4.** Gửi đăng ký: POST tới `/dang-ky/gui` và `hanh-dong=gui`. Lưu nháp: POST tới `/dang-ky/nhap` và `hanh-dong=nhap`. `formaction` ảnh hưởng URL khi submit native; `new FormData(form, draftButton)` không tự yêu cầu browser điều hướng tới endpoint đó.

**Bài 5.** Sau khi thay lựa chọn:

```js
["html", "css"]          // getAll("chu-de")
["web", "pdf", "epub"]    // getAll("dinh-dang")
```

Danh sách giữ các mục lặp; thứ tự giúp xác định control/option nào góp mục khi kiểm tra Network. Nếu trình duyệt hoặc code khác đã sắp xếp dữ liệu, cần kiểm tra logic đó.

**Bài 6.** Biểu thức `Object.fromEntries(data).["chu-de"]` **sai cú pháp** do dấu chấm trước dấu ngoặc vuông. Sửa thành:

```js
Object.fromEntries(data)["chu-de"];
```

Object thường chỉ giữ **giá trị cuối** cho key lặp, ở trạng thái này là `"a11y"`. FormData gốc vẫn có cả hai mục nếu chưa bị sửa.

**Bài 7.** Từ danh sách ban đầu `["html", "a11y"]`: gọi `append("chu-de", "css")` tạo `["html", "a11y", "css"]`; gọi `set("chu-de", "css")` trên bản dữ liệu bắt đầu lại tạo `["css"]`.

**Bài 8.** Checked nhưng không có value: `dong-y=on`. Checkbox `nhan-tin` không chọn nên không góp key. Khi bỏ chọn `dong-y`, cũng không còn mục `dong-y`. `"on"` là **chuỗi** được gửi theo giá trị mặc định, không tự biến thành boolean thật.

**Bài 9.** Ban đầu có `ma-1=A`. Không có `ma-2` vì disabled; không có `ma-3` vì thiếu `name`. Chuyển `ma-2` sang readonly trên input văn bản có thể làm nó được gửi với `ma-2=B`; backend vẫn phải kiểm tra giá trị.

**Bài 10.** URL có thể là:

```text
/tim-kiem?q=HTML+%26+DOM&nguon=form
```

Trong FormData, `get("q")` vẫn là chuỗi `"HTML & DOM"`. Dấu `&` trong **giá trị** phải được percent-encode thành `%26`; dấu `&` để ngăn tham số có nghĩa khác.

**Bài 11.** Có thể có `nguon=html-form` trong FormData và Network vì listener `formdata` append mục. Nếu gọi `new FormData(form)` **ngay trong listener**, thao tác tạo FormData mới có thể kích hoạt sự kiện `formdata` lặp, dẫn đến đệ quy. Dùng `event.formData` được truyền vào.

**Bài 12.** Chọn `form.requestSubmit(draftButton)` để mô phỏng một lần gửi bằng submitter cụ thể, xét các ràng buộc native khi áp dụng và phát `submit`. `form.submit()` bỏ qua sự kiện submit và validation tương tác theo cách thông thường; không tự có giá trị của nút Lưu nháp.

**Bài 13.** Native POST với enctype mặc định là URL-encoded, còn fetch với body FormData thường dùng multipart. Tên–giá trị logic có thể giống nhưng byte encoding khác. Không tự đặt header multipart thiếu boundary vì server có thể không phân tích được body.

**Bài 14.** Submitter bị disabled trước khi tạo FormData có thể không đóng góp `hanh-dong`. Tạo snapshot trước:

```js
const submitter = event.submitter;
const data = submitter
  ? new FormData(form, submitter)
  : new FormData(form);

// Chỉ sau đó mới quản lý nút chờ/khóa lặp, nếu cần.
```

Vẫn phải có xử lý khôi phục nút khi lỗi, giữ focus, ngăn gửi trùng và xác nhận server. Không coi đổi thứ tự hai dòng là hoàn thành thiết kế AJAX.

**Bài 15.** Kiểm tra parser theo Content-Type; cách framework biểu diễn repeated keys; schema một giá trị hay mảng; middleware đổi tên/lọc; code lấy first/last; validation loại giá trị; endpoint theo submitter; dữ liệu lưu có bị ghi đè sau parse. Network đã cho thấy hai cặp nên chưa có cơ sở để kết luận checkbox HTML không gửi.

**Bài 16.** Button có `form="mau"` thuộc form đó dù ở ngoài DOM subtree, nên có thể là submitter:

```js
const form = document.querySelector("#mau");
const button = document.querySelector('button[form="mau"]');
const data = new FormData(form, button);

console.log(data.get("hanh-dong")); // "ngoai"
```

`form.querySelector("button")` có thể không thấy nó vì selector tìm **phần tử con của form**, không tìm mọi control có form owner là form này.

**Bài 17.** Một quy trình hợp lý: chuẩn bị dữ liệu giả; tải HTML từ server; kiểm tra label/name/checked; dùng getAll; quan sát FormData không submitter; quan sát FormData với từng submitter; bật Preserve log; gửi native từng nút; xác minh URL/method; đọc raw và decoded payload; kiểm tra tên lặp/submitter; thử validation; thử JS tắt + reload; xác minh backend parse thành danh sách; kiểm tra kết quả hoặc lỗi server; bảo đảm log không chứa thông tin nhạy cảm.

**Bài 18.** `new FormData(form, sendButton)` không gửi request. Cần xác minh form controls và submitter ở DOM, danh sách dữ liệu trong FormData, request thực tế ở Network, HTTP response và trạng thái xử lý nghiệp vụ ở backend. Không khẳng định thành công chỉ từ Console hoặc nút bấm.

</details>

## 38. Tài liệu tham khảo

- [WHATWG HTML Living Standard — Constructing the entry list](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list): thuật toán xây dựng danh sách mục dữ liệu của form.
- [WHATWG HTML Living Standard — Form submission](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm): quy tắc submitter, validation và chọn thông tin gửi.
- [WHATWG XMLHttpRequest Standard — FormData](https://xhr.spec.whatwg.org/#interface-formdata): constructor, `get()`, `getAll()`, `append()`, `set()` và danh sách mục.
- [MDN — FormData() constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData): tham số `form` và `submitter`.
- [MDN — FormData.getAll()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/getAll): lấy toàn bộ giá trị của một tên lặp.
- [MDN — FormData.entries()](https://developer.mozilla.org/en-US/docs/Web/API/FormData/entries): duyệt cặp tên–giá trị.
- [MDN — SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter): xác định nút làm phát sinh lần gửi form.
- [MDN — formdata event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/formdata_event): quan sát và thay đổi danh sách form data.
- [MDN — HTMLFormElement.requestSubmit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/requestSubmit): gửi với submitter theo quy trình form.
- [MDN — HTMLFormElement.submit()](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit): khác biệt với requestSubmit và sự kiện submit.
- [MDN — HTML form element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form): `action`, `method` và `enctype`.
- [MDN — HTML button element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button): `name`, `value`, `formaction`, `formmethod` và `formnovalidate`.
- [MDN — Using FormData Objects](https://developer.mozilla.org/en-US/docs/Web/API/XMLHttpRequest_API/Using_FormData_Objects): tạo và sử dụng FormData với request.
- [MDN — Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch): body FormData và xử lý HTTP response.
- [Chrome DevTools — Network features reference](https://developer.chrome.com/docs/devtools/network/reference/): xem request, headers và payload.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): nhãn, cấu trúc và kiểm tra lỗi biểu mẫu dễ tiếp cận.

## 39. Ghi nhớ

- **FormData là danh sách các cặp tên–giá trị có thể lặp tên.** Dùng `getAll()` hoặc `entries()` để đối chiếu đúng các checkbox và option của select multiple.
- **`new FormData(form)` không tự thêm giá trị nút gửi**, còn **`new FormData(form, submitter)`** có thể thêm mục của submitter hợp lệ.
- **`event.submitter` cho biết nút kích hoạt lần gửi** trong sự kiện `submit`; kiểm thử cả click, Enter và lời gọi `requestSubmit()` khi phù hợp.
- **Giá trị gửi của `button` đến từ `name/value`**, không phải chữ hiển thị trên mặt nút. Nút khác không được chọn không cùng gửi giá trị của nó.
- **`formaction`, `formmethod` và `formenctype` ảnh hưởng request native**, không tự trở thành mục trong FormData. Network → Headers mới cho biết URL/method/content type thật.
- **Tên lặp là hợp lệ**; `Object.fromEntries()`, `get()` hoặc `set()` có thể làm bạn chỉ thấy một giá trị, nhưng đó không chứng minh browser đã gửi thiếu.
- **Checkbox không chọn, radio không chọn, control không có name và control disabled** thường không đóng góp dữ liệu; `readonly` trên input văn bản không tương đương disabled.
- **`new FormData()` chỉ tạo dữ liệu, không gửi HTTP.** `preventDefault()` có thể chặn gửi native; fetch có kiểu body và xử lý khác.
- **Form POST native mặc định thường URL-encoded**, còn `fetch()` với body FormData dùng multipart; so sánh decoded entries, không chỉ so raw bytes.
- **Network chứng minh request đã được tạo/gửi ở client**, không bảo đảm backend đã parse và lưu đúng. Cần kiểm tra response và kết quả nghiệp vụ.
- **Gỡ lỗi có đối chứng**: giữ trạng thái form cố định, thay một yếu tố mỗi lần, dùng dữ liệu giả và tránh ghi log thông tin nhạy cảm.

Khi kiểm tra biểu mẫu của **WEB_HTML**, hãy đi theo thứ tự: **HTML/DOM → `FormData(form, submitter)` → Network → backend**. Cách đối chiếu này giúp phân biệt một cặp dữ liệu trùng tên hoàn toàn hợp lệ với lỗi do phương pháp đọc FormData, nút gửi được chọn, JavaScript chặn luồng native, cách mã hóa request hoặc xử lý ở máy chủ. Nhờ đó, bạn có thể sửa đúng nguyên nhân mà vẫn giữ biểu mẫu có ngữ nghĩa, hỗ trợ bàn phím và hoạt động đáng tin cậy khi JavaScript chưa sẵn sàng hoặc gặp lỗi.
