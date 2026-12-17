# Chuẩn bị nội dung thu gọn và giá trị biểu mẫu cho bản in

Khi đọc một trang web, người dùng có thể mở một mục “Chi tiết”, chọn tùy chọn trong biểu mẫu hoặc gõ một đoạn ghi chú rồi nhấn **In**. Bản in cần thể hiện **thông tin mà họ thực sự muốn mang theo**. Nhưng trình duyệt có thể chỉ in nội dung đang mở; các ô nhập dài có thể bị cắt; một số giá trị người dùng vừa sửa chỉ tồn tại trong trạng thái DOM mà chưa nằm trong HTML nguồn. Nếu không chuẩn bị, bản in có thể thiếu điều khoản, mất nội dung quan trọng hoặc hiện giá trị cũ.

Trong mô-đun **WEB_HTML**, chương **In và đọc ngoại tuyến** nối kiến thức HTML ngữ nghĩa, biểu mẫu và cách trình duyệt tạo DOM với nhu cầu dùng tài liệu khi rời màn hình hoặc mất mạng. Bài này tập trung vào hai việc: **đưa nội dung thu gọn cần thiết vào bản in** và **trình bày giá trị hiện tại của biểu mẫu dưới dạng văn bản rõ ràng**, đồng thời giữ trang sử dụng được khi CSS hoặc JavaScript gặp lỗi.

## 1. Bản in là một cách trình bày khác của cùng thông tin

Trang màn hình và trang giấy có mục đích khác nhau:

| Trên màn hình | Trên bản in |
| --- | --- |
| Người dùng có thể mở, đóng các mục theo nhu cầu | Không thể nhấp để mở phần bị thu gọn sau khi đã in |
| Biểu mẫu là các điều khiển có thể sửa | Cần thấy nhãn và **giá trị tại thời điểm in** |
| Nút, thanh điều hướng và thông báo tải có thể có ích | Thường chỉ gây nhiễu hoặc chiếm giấy |
| Liên kết có thể được nhấp trực tiếp | Địa chỉ hoặc tên đích quan trọng nên được thể hiện dễ hiểu |
| Bố cục có thể cuộn vô hạn | Nội dung phải có thứ tự đọc, ngắt trang và giới hạn khổ giấy |

Các nguyên tắc thực hiện:

1. **Xác định nội dung cần giữ lại:** tiêu đề, thông tin chính, hướng dẫn và điều khoản mà người nhận bản in cần đọc.
2. **Biểu diễn nội dung bằng HTML có ngữ nghĩa:** `<main>`, tiêu đề, đoạn văn, danh sách, nhãn trường, bảng dữ liệu đúng nghĩa. CSS dùng để đổi cách trình bày, không phải để tạo nội dung quan trọng từ hư không.
3. **Tạo lớp trình bày cho giấy:** quy tắc `@media print` chỉ định bố cục, khoảng trắng, các thành phần nên ẩn và ngắt trang.
4. **Chuẩn bị trạng thái động:** mục thu gọn và giá trị biểu mẫu có thể cần được chuyển thành cách hiển thị phù hợp với giấy trước khi in.
5. **Kiểm thử bằng Print Preview:** vì ứng dụng, trình duyệt, cỡ giấy, tỉ lệ in và thiết lập người dùng có thể ảnh hưởng kết quả.

**In được không đồng nghĩa với đọc ngoại tuyến hoàn toàn.** Khi bản in đã được tạo, giấy hoặc tệp PDF có thể đọc không cần mạng, nhưng URL đính kèm vẫn cần kết nối nếu muốn truy cập. Một trang HTML chưa được lưu đầy đủ tài nguyên cũng có thể không mở được ngoài mạng. Muốn có trang tương tác ngoại tuyến cần cơ chế riêng như đóng gói tài nguyên, lưu dữ liệu hoặc cache phù hợp.

## 2. Hiểu điều gì xảy ra với nội dung thu gọn

HTML cung cấp cặp phần tử `<details>` và `<summary>` cho vùng nội dung có thể mở/đóng:

~~~html
<details>
  <summary>Điều kiện tham gia</summary>
  <p>Vui lòng có mặt trước giờ bắt đầu 10 phút.</p>
  <p>Người tham gia cần mang theo máy tính cá nhân.</p>
</details>
~~~

Mặc định, `<details>` không có thuộc tính `open` nên chỉ phần tóm tắt `<summary>` được hiển thị; các đoạn bên trong không nằm trong phần đang nhìn thấy. Với bản in, điều này có thể khiến chỉ dòng “Điều kiện tham gia” xuất hiện và **mất hai thông tin quan trọng**.

~~~html
<details open>
  <summary>Điều kiện tham gia</summary>
  <p>Vui lòng có mặt trước giờ bắt đầu 10 phút.</p>
  <p>Người tham gia cần mang theo máy tính cá nhân.</p>
</details>
~~~

Thuộc tính `open` là thuộc tính Boolean: **có mặt** nghĩa là đang mở, dù giá trị được viết như `open="false"` vẫn là có mặt. Trong JavaScript, dùng thuộc tính DOM `details.open = true` hoặc `false` để thiết lập đúng trạng thái.

Đối với bản in, có ba cách thiết kế tùy yêu cầu:

| Tình huống | Cách tổ chức | Điều cần lưu ý |
| --- | --- | --- |
| Nội dung bắt buộc phải có trên giấy | Hiển thị đầy đủ ngay từ HTML hoặc mở các `<details>` trước khi in | Bản in không được phụ thuộc vào thao tác nhấp mở sau khi in |
| Nội dung bổ sung, không cần in | Giữ bản tóm tắt rõ nghĩa, ẩn nội dung phụ theo thiết kế | Tránh loại bỏ quy định, cảnh báo hoặc dữ liệu quan trọng |
| Ứng dụng có nhiều trạng thái và quy trình in thường xuyên | Cung cấp trang/bản xem in riêng do ứng dụng kết xuất đầy đủ | Cần giữ dữ liệu bản in đồng bộ với dữ liệu người dùng đang xem |

### Vì sao chỉ dùng CSS không phải lúc nào cũng đủ?

Quy tắc như:

~~~css
@media print {
  details {
    display: block;
  }
}
~~~

**Không bảo đảm** phần nội dung của `<details>` đang đóng sẽ xuất hiện. CSS trên phần tử ngoài không tương đương với đặt trạng thái `open`; các chi tiết hiển thị bên trong phần tử được trình duyệt xử lý riêng. Tương tự, việc đổi `display: block` cho một vùng đang bị ứng dụng loại khỏi DOM hoặc đang có thuộc tính `hidden` không tự khôi phục nội dung bị thiếu.

Nếu trang dùng accordion tự viết, các tab hoặc vùng phân trang, phải xem cấu trúc thực tế: nội dung đã tồn tại trong DOM và chỉ bị ẩn, hay chưa được tải/tạo ra? **Không thể in nội dung chưa có trong DOM hoặc chưa được kết xuất** chỉ bằng CSS.

## 3. Mở chi tiết trước khi in, khôi phục sau khi in

Trình duyệt thường phát các sự kiện `beforeprint` và `afterprint` khi chuẩn bị/bỏ giao diện in. Có thể dùng chúng để mở tất cả `<details>` quan trọng rồi khôi phục trạng thái khi người dùng trở lại trang.

~~~js
const printableDetails = Array.from(
  document.querySelectorAll("details[data-print-expand]")
);

// null nghĩa là chưa ghi nhận một đợt in.
let previousOpenStates = null;

function prepareDetailsForPrint() {
  if (previousOpenStates === null) {
    previousOpenStates = printableDetails.map(element => ({
      element,
      wasOpen: element.open
    }));
  }

  for (const element of printableDetails) {
    element.open = true;
  }
}

function restoreDetailsAfterPrint() {
  if (previousOpenStates === null) return;

  for (const record of previousOpenStates) {
    record.element.open = record.wasOpen;
  }

  previousOpenStates = null;
}

window.addEventListener("beforeprint", prepareDetailsForPrint);
window.addEventListener("afterprint", restoreDetailsAfterPrint);
~~~

Ví dụ này chủ ý **lưu trạng thái mở/đóng ban đầu** trước khi đổi. Việc lưu chỉ một lần giúp tránh trường hợp `beforeprint` được gọi lại trong cùng đợt xem trước làm mất trạng thái người dùng đã chọn. Các thành phần mới được thêm vào DOM sau lúc tạo danh sách `printableDetails` cần được đưa vào danh sách trước khi in.

Để tăng khả năng chịu lỗi, có thể để những `<details>` quan trọng ở trạng thái `open` trong HTML ban đầu, rồi JavaScript chỉ thu gọn chúng khi trang đã hoạt động. Như vậy, khi script không chạy, bản gốc vẫn chứa nội dung đã mở.

**Giới hạn:** thời điểm và sự hỗ trợ của các sự kiện in khác nhau giữa trình duyệt, đặc biệt với giao diện Print Preview hoặc xuất PDF. Không giả định `afterprint` luôn được gọi đúng khi người dùng hủy in. Với tài liệu bắt buộc đầy đủ, nên có **bản xem in riêng luôn mở toàn bộ nội dung** hoặc đường dẫn tải bản PDF được dựng từ dữ liệu đáng tin cậy. Người dùng cũng có thể in trực tiếp bằng phím tắt mà không nhấn nút In trong trang, vì vậy nên hỗ trợ sự kiện `beforeprint`, không chỉ xử lý ở một nút click.

## 4. Biểu mẫu trên trang và trạng thái được người dùng sửa

Một biểu mẫu có thể bắt đầu bằng:

~~~html
<label for="participant">Người tham gia</label>
<input id="participant" name="participant" value="Minh">

<label for="note">Ghi chú</label>
<textarea id="note" name="note">Đến lúc 09:00</textarea>
~~~

Người dùng sửa thành “Linh” và “Đến lúc 08:45”. Trình duyệt lưu giá trị đang dùng trong **thuộc tính DOM**, nhưng thuộc tính `value` trong HTML gốc hoặc nội dung ban đầu của `<textarea>` có thể chưa đổi theo. Nếu hệ thống chỉ đọc source HTML, nó có thể lấy lại giá trị cũ.

Một số phép đọc trạng thái đúng:

| Điều khiển | Đọc giá trị hiện tại | Lưu ý |
| --- | --- | --- |
| `<input type="text">`, `<input type="email">` | `input.value` | `getAttribute("value")` có thể là giá trị mặc định |
| `<textarea>` | `textarea.value` | `textarea.textContent` không bảo đảm phản ánh phần vừa gõ |
| `<select>` | `select.value` hoặc `selectedOptions` | Muốn in nhãn dễ hiểu, dùng text của `selectedOptions[0]` |
| `<input type="checkbox">` | `checkbox.checked` | `checkbox.value` thường là giá trị gửi đi, không phải đã chọn/chưa |
| `<input type="radio">` | Radio có `checked === true` trong nhóm | Nhóm không chọn có thể cần hiện “Chưa chọn” |
| `<input type="date">` | `input.value` | Giá trị chuẩn thường ở dạng `YYYY-MM-DD`; định dạng in cần phù hợp vùng/ngôn ngữ |
| `<input type="number">` | `input.value` hoặc `valueAsNumber` | Kiểm tra rỗng, không hợp lệ và đơn vị trước khi in |

**Không phụ thuộc vào việc client sẽ in nội dung bên trong điều khiển chính xác.** Ô nhập có thể bị cắt ở cuối, danh sách `select` chỉ hiện một phần hoặc bản in không làm rõ điều khiển đã chọn. Thay vào đó, tạo **bảng hoặc danh sách tóm tắt chỉ đọc** chứa các nhãn và giá trị hiện tại.

Đặc biệt chú ý **quyền riêng tư:** chỉ đưa vào bản in các trường người dùng chủ động cần mang theo. Không tự xuất mật khẩu, token, mã khôi phục, dữ liệu thanh toán hoặc các thông tin nhạy cảm khác. Nếu bản in có dữ liệu cá nhân, cần thông báo cho người dùng và cân nhắc môi trường máy in dùng chung.

## 5. Tạo bản tóm tắt để in thay vì sao chép HTML biểu mẫu

Mô hình thực hiện:

~~~text
Giá trị đang nhập trong DOM
          │
          ├── Người dùng tiếp tục chỉnh sửa trên màn hình
          │
          └── Hàm đọc .value / .checked / selectedOptions
                     │
                     ▼
              Vùng văn bản chỉ đọc
                     │
                     ▼
                 Bản in/PDF
~~~

Để đưa dữ liệu người dùng vào bản tóm tắt, dùng `textContent`; không ghép trực tiếp vào `innerHTML`:

~~~js
const nameInput = document.querySelector("#participant");
const printName = document.querySelector("#print-name");

function updatePrintName() {
  printName.textContent = nameInput.value.trim() || "Chưa điền";
}

nameInput.addEventListener("input", updatePrintName);
window.addEventListener("beforeprint", updatePrintName);
updatePrintName();
~~~

Nếu người dùng gõ `<b>An</b>`, phần in sẽ hiển thị nguyên văn chuỗi ký tự, không tạo thẻ HTML. Đây là cách giữ ranh giới giữa dữ liệu và cú pháp HTML, vừa giúp nội dung đúng vừa tránh tạo lỗ hổng từ dữ liệu nhập.

Đối với nhiều trường, tóm tắt nên có cấu trúc dễ đọc:

~~~html
<section aria-labelledby="print-info-title">
  <h2 id="print-info-title">Thông tin sẽ in</h2>
  <dl>
    <dt>Họ tên</dt>
    <dd id="print-name">Chưa điền</dd>
    <dt>Ca học</dt>
    <dd id="print-session">Chưa chọn</dd>
    <dt>Ghi chú</dt>
    <dd id="print-note">Không có</dd>
  </dl>
</section>
~~~

`<dl>`, `<dt>` và `<dd>` mô tả cặp nhãn–giá trị. Nếu bảng thông tin thực sự có hàng/cột cần so sánh, có thể dùng `<table>` với tiêu đề cột thích hợp. Không nên dùng bảng chỉ vì muốn căn chỉnh hai cột trên giấy nếu danh sách mô tả đã đủ rõ nghĩa.

### Thời điểm đồng bộ

- Khi nhập chữ, dùng sự kiện `input`.
- Khi đổi lựa chọn, dùng `change`; với các điều khiển thông thường có thể nghe cả hai sự kiện.
- Trước khi in, **đọc lại tất cả giá trị hiện tại** trong `beforeprint`, kể cả khi một thư viện vừa gán giá trị bằng mã nhưng không phát sự kiện.
- Nếu nội dung được lấy từ API, chỉ in bản tóm tắt khi đã có dữ liệu cần thiết; phải báo rõ trạng thái “Chưa tải được”, không âm thầm in trường trống như thể dữ liệu bằng không.
- Nếu có trạng thái “đang lưu” ở máy chủ, bản in phải giải thích liệu đây là **giá trị vừa nhập** hay **giá trị đã lưu thành công**. Đó là hai dữ kiện có thể khác nhau.

## 6. CSS dành riêng cho in ấn

CSS có thể thay đổi bố cục khi `print` media được kích hoạt:

~~~css
@media print {
  @page {
    margin: 16mm;
  }

  body {
    color: #000;
    background: #fff;
    font-family: Georgia, "Times New Roman", serif;
    font-size: 11pt;
    line-height: 1.4;
  }

  nav,
  .screen-only,
  .print-button {
    display: none !important;
  }

  h1,
  h2,
  h3 {
    break-after: avoid;
  }

  figure,
  table {
    break-inside: avoid;
  }

  img {
    max-width: 100%;
    height: auto;
  }

  a {
    color: inherit;
    text-decoration: underline;
  }
}
~~~

Các lưu ý quan trọng:

- `@media print` **không xóa nội dung DOM**; nó chỉ đổi cách trình bày trong môi trường in.
- `@page` có thể thiết lập lề/kích thước trang, nhưng hộp thoại in, máy in và trình duyệt có thể giới hạn hoặc ghi đè thiết lập.
- `break-inside: avoid` và `break-after: avoid` là yêu cầu ưu tiên; với khối quá lớn hoặc cách kết xuất đặc biệt, trình duyệt vẫn có thể ngắt trang.
- Ẩn thanh điều hướng và nút **chỉ khi** chúng không cung cấp thông tin bắt buộc trên giấy.
- Tránh chữ trắng trên nền màu mà máy in có thể bỏ qua. Một số trình duyệt không in nền theo mặc định, nên thông tin cần dựa trên **chữ và cấu trúc**, không chỉ màu.
- Văn bản dài nên có `overflow-wrap: anywhere` ở vùng cần thiết để địa chỉ, mã hoặc URL không tràn khỏi trang.
- Nếu dùng `position: sticky`, `fixed` hoặc chiều cao cố định cho giao diện màn hình, xem lại trên bản in để tránh phần tử che nhau hay bị cắt.

### Chỉ hiện bản tóm tắt khi in

Có thể cho vùng tóm tắt ẩn trên màn hình và hiện trên giấy:

~~~css
.print-summary {
  display: none;
}

@media print {
  .print-summary {
    display: block;
  }

  .entry-form {
    display: none;
  }
}
~~~

Mẫu trên **chỉ nên dùng khi bản tóm tắt luôn được tạo đúng**. Nếu nó phụ thuộc vào JavaScript và script không chạy, `entry-form` bị ẩn có thể khiến bản in không còn dữ liệu. Phần tiếp theo sử dụng một lớp `print-ready` được thêm **sau khi** chương trình tạo được bản tóm tắt. Nếu script thất bại, form gốc vẫn có cơ hội xuất hiện trong bản in.

## 7. Ví dụ hoàn chỉnh: phiếu tham gia có nội dung thu gọn và biểu mẫu

Ví dụ sau là một trang tự chứa: hướng dẫn nằm trong `<details>` và phần nhập liệu chứa tên, ca học, ghi chú. Khi in bằng nút hoặc phím tắt, script mở hướng dẫn và cập nhật phần tóm tắt giá trị hiện tại. Trang không cần API để đọc nội dung; khi JavaScript không chạy, hướng dẫn vẫn mở và biểu mẫu vẫn tồn tại.

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phiếu tham gia buổi học HTML</title>
  <style>
    * { box-sizing: border-box; }

    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.5 system-ui, sans-serif;
      color: #1f2937;
    }

    label { display: block; margin-top: 1rem; }
    input, select, textarea {
      display: block;
      width: 100%;
      max-width: 30rem;
      padding: 0.5rem;
      font: inherit;
    }
    textarea { min-height: 5rem; }
    details { margin: 1rem 0; }
    .print-summary { display: none; }
    .print-summary dd {
      margin: 0 0 0.75rem 0;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
    button { margin-top: 1rem; padding: 0.6rem 1rem; }

    @media print {
      @page { margin: 16mm; }
      body {
        max-width: none;
        margin: 0;
        padding: 0;
        color: #000;
        background: #fff;
        font: 11pt/1.4 Georgia, serif;
      }
      .screen-only { display: none !important; }
      h1, h2, h3 { break-after: avoid; }
      details { break-inside: avoid; }

      /* Chỉ ẩn form nếu bản tóm tắt đã tạo thành công. */
      html.print-ready .entry-form { display: none; }
      html.print-ready .print-summary { display: block; }
    }
  </style>
</head>
<body>
  <main>
    <h1>Phiếu tham gia buổi học HTML</h1>
    <p>Thứ Bảy, 09:00–11:00 tại phòng học số 2.</p>

    <section aria-labelledby="instructions-title">
      <h2 id="instructions-title">Hướng dẫn</h2>
      <!-- Mở sẵn trong HTML để dùng được khi script không chạy. -->
      <details id="instructions" data-print-expand open>
        <summary>Điều kiện tham gia</summary>
        <ul>
          <li>Có mặt trước giờ bắt đầu 10 phút.</li>
          <li>Mang theo máy tính cá nhân.</li>
        </ul>
      </details>
    </section>

    <section aria-labelledby="registration-title">
      <h2 id="registration-title">Thông tin đăng ký</h2>

      <form class="entry-form" id="entry-form">
        <label for="participant">Họ tên</label>
        <input id="participant" name="participant" type="text">

        <label for="session">Ca học</label>
        <select id="session" name="session">
          <option value="">Chọn ca học</option>
          <option value="morning">Buổi sáng</option>
          <option value="afternoon">Buổi chiều</option>
        </select>

        <label for="note">Ghi chú</label>
        <textarea id="note" name="note"></textarea>

        <p class="screen-only">
          <button id="print-button" type="button">
            In phiếu
          </button>
        </p>
      </form>

      <section class="print-summary" aria-labelledby="print-title">
        <h3 id="print-title">Thông tin đã nhập</h3>
        <dl>
          <dt>Họ tên</dt>
          <dd id="print-name">Chưa điền</dd>
          <dt>Ca học</dt>
          <dd id="print-session">Chưa chọn</dd>
          <dt>Ghi chú</dt>
          <dd id="print-note">Không có</dd>
        </dl>
      </section>
    </section>
  </main>

  <script>
    const form = document.querySelector("#entry-form");
    const nameInput = document.querySelector("#participant");
    const sessionSelect = document.querySelector("#session");
    const noteInput = document.querySelector("#note");

    function updatePrintSummary() {
      document.querySelector("#print-name").textContent =
        nameInput.value.trim() || "Chưa điền";

      document.querySelector("#print-session").textContent =
        sessionSelect.value
          ? sessionSelect.selectedOptions[0].textContent
          : "Chưa chọn";

      document.querySelector("#print-note").textContent =
        noteInput.value.trim() || "Không có";
    }

    // Chỉ bật bản tóm tắt in khi đã khởi tạo thành công.
    updatePrintSummary();
    document.documentElement.classList.add("print-ready");

    form.addEventListener("input", updatePrintSummary);
    form.addEventListener("change", updatePrintSummary);

    const details = Array.from(
      document.querySelectorAll("details[data-print-expand]")
    );
    let detailsBeforePrint = null;

    function preparePrint() {
      updatePrintSummary();

      if (detailsBeforePrint === null) {
        detailsBeforePrint = details.map(element => ({
          element,
          wasOpen: element.open
        }));
      }

      details.forEach(element => { element.open = true; });
    }

    function restoreAfterPrint() {
      if (detailsBeforePrint === null) return;
      detailsBeforePrint.forEach(({ element, wasOpen }) => {
        element.open = wasOpen;
      });
      detailsBeforePrint = null;
    }

    // Trên màn hình, cho phép thu gọn sau khi khởi tạo.
    details.forEach(element => { element.open = false; });

    window.addEventListener("beforeprint", preparePrint);
    window.addEventListener("afterprint", restoreAfterPrint);

    document.querySelector("#print-button").addEventListener(
      "click",
      () => {
        preparePrint();
        window.print();
      }
    );
  </script>
</body>
</html>
~~~

**Giải thích hành vi:**

1. Khi tải HTML mà không có JavaScript, `<details open>` vẫn chứa hướng dẫn, biểu mẫu và các nhãn trường. Bản tóm tắt bị ẩn, nhưng biểu mẫu gốc vẫn hiện khi in vì chưa có lớp `print-ready`.
2. Khi JavaScript chạy, chương trình lấy giá trị hiện tại từ `.value` và `selectedOptions`, đặt vào các nút bằng `textContent`, rồi mới bật `print-ready`.
3. Khi người dùng nhập hoặc đổi ca học, phần tóm tắt được cập nhật. Ngay trước khi in, `preparePrint()` đồng bộ thêm một lần và mở vùng hướng dẫn.
4. Trong chế độ in, biểu mẫu tương tác được thay bằng danh sách nhãn–giá trị để tránh ô nhập bị cắt hoặc thể hiện không rõ.
5. Sau khi in hoặc rời chế độ xem in, `restoreAfterPrint()` cố gắng khôi phục trạng thái thu gọn trước đó.

**Phạm vi của ví dụ:** trang minh họa cách chuẩn bị bản in ở phía trình duyệt; nó chưa gửi hoặc lưu phiếu đăng ký lên máy chủ. Nếu người dùng điền thông tin và muốn lưu lâu dài, cần một quy trình lưu riêng, thông báo rõ lưu thành công hay thất bại. Một số trình duyệt có thời điểm phát sự kiện in khác nhau; khi cần bản in bắt buộc nhất quán, hãy cung cấp thêm trang xem in riêng hoặc tạo PDF bằng luồng ứng dụng được kiểm thử.

## 8. Những trường hợp cần cân nhắc khi in giá trị biểu mẫu

### Nội dung dài và xuống dòng

`<textarea>` có thể chứa nhiều dòng. Nếu in nguyên điều khiển, chỉ phần nhìn thấy trong ô có thể được vẽ ra. Trong bản tóm tắt, hiển thị chuỗi bằng `textContent` và:

~~~css
@media print {
  .print-note {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
}
~~~

`white-space: pre-wrap` giữ dấu xuống dòng và cho phép xuống dòng khi cần; `overflow-wrap: anywhere` giảm tràn khi chuỗi dài không có khoảng trắng. Trong ví dụ hoàn chỉnh, quy tắc này được áp dụng cho các phần tử `dd`.

### Checkbox và radio

Không dùng `element.value` để suy ra checkbox đã được tick. Ví dụ:

~~~js
const consent = document.querySelector("#consent");
const printConsent = document.querySelector("#print-consent");
printConsent.textContent = consent.checked ? "Đã chọn" : "Chưa chọn";
~~~

Với radio, tìm phần tử `input[name="..."]:checked`, rồi ánh xạ giá trị sang nhãn dễ đọc. Nếu tất cả radio trong nhóm chưa chọn, in “Chưa chọn”. Với thông tin liên quan đến đồng ý/ủy quyền, không nên coi **bản in** thay thế bằng chứng xác nhận được lưu theo quy trình hợp lệ của ứng dụng.

### Ngày, số và đơn vị

Nếu `input[type="date"].value` trả `2026-12-16`, bản in có thể cần ghi “16/12/2026”. Hãy xử lý định dạng theo ngôn ngữ và miền dữ liệu; đừng dùng phép tách ngày không đáng tin cậy cho mọi giá trị ngày–giờ. Với con số, luôn có nhãn đơn vị như “3 người”, “120 phút”, “200.000 ₫” nếu thích hợp. Đừng cho một giá trị chưa nhập hiển thị như `0` nếu không có ý nghĩa “bằng không”.

### Dữ liệu chỉ tồn tại trong JavaScript hoặc API

Một bộ lọc tìm kiếm chỉ thay đổi danh sách trên màn hình có thể không được lưu ở server. Nếu in danh sách đã lọc, cần quyết định lấy **dữ liệu hiện thấy** hay **toàn bộ dữ liệu gốc**. Giải thích phạm vi ngay trong bản in: ví dụ “Danh sách 12 kết quả đang hiển thị lúc 14:30”. Nếu API chưa phản hồi, không in một bảng trống với tiêu đề gây hiểu nhầm rằng kết quả là rỗng.

### Nội dung bị ẩn có chủ ý

Không mở hoặc in mọi vùng bị ẩn một cách mù quáng. Một số phần ẩn là menu, modal chưa được kích hoạt, dữ liệu nội bộ hoặc mục không liên quan; những phần đó không cần in. Chỉ mở vùng được đánh dấu rõ ràng như `data-print-expand` sau khi xác định nó thuộc nội dung người dùng cần mang theo.

## 9. Kiểm thử bản in và trường hợp không có mạng

**Quy trình kiểm thử:**

1. **Trước khi nhập:** mở Print Preview; kiểm tra tiêu đề, hướng dẫn đầy đủ, thứ tự nội dung và các trường chưa điền có nhãn rõ ràng.
2. **Sau khi nhập:** gõ tên có dấu tiếng Việt và ký tự đặc biệt, chọn một ca học, nhập ghi chú hai–ba dòng; xem bản in có thể hiện đúng **giá trị hiện tại**.
3. **Thu gọn nội dung:** đóng `<details>` trên màn hình rồi in; nội dung bắt buộc phải xuất hiện trên giấy. Sau khi đóng Print Preview, kiểm tra trạng thái màn hình được khôi phục nếu trình duyệt hỗ trợ.
4. **Nội dung dài:** thử ghi chú nhiều dòng, chuỗi URL hoặc từ rất dài; kiểm tra không bị tràn lề hoặc cắt chữ.
5. **Không có JavaScript:** tạm chặn script và tải lại trang; kiểm tra hướng dẫn và form gốc vẫn đọc được. Ghi nhận giới hạn in điều khiển gốc thay vì khẳng định fallback hoàn hảo.
6. **Không có CSS:** tắt stylesheet nếu công cụ hỗ trợ; xác nhận HTML vẫn có thứ tự đọc và nhãn trường.
7. **Kích thước giấy:** thử A4, Letter, tỷ lệ phóng, lề trang và xuất PDF; không phụ thuộc tuyệt đối vào `@page`.
8. **Thiếu tài nguyên và ngoại tuyến:** chặn ảnh/font hoặc ngắt mạng sau khi trang đã tải; xác nhận thông tin cần thiết không mất. Nếu trang cần API để có dữ liệu, kiểm tra thông báo khi API thất bại.
9. **Khả năng tiếp cận:** nhãn `<label>` gắn đúng điều khiển, `<summary>` mô tả nội dung mở rộng; bản in có tiêu đề và nhãn–giá trị rõ ràng, không chỉ biểu diễn bằng màu.

Có thể dùng DevTools với chế độ **Rendering → Emulate CSS media type → print** (nếu trình duyệt cung cấp) để xem cách CSS áp dụng. Tuy nhiên, đây không thay thế Print Preview thực và thử xuất PDF, đặc biệt với phân trang, header/footer, tỷ lệ và cài đặt in.

### Checklist tự đánh giá

- [ ] Nội dung quan trọng không nằm duy nhất trong mục đang thu gọn.
- [ ] Bản in không mất các giá trị vừa sửa trong `input`, `textarea`, `select`, checkbox/radio.
- [ ] Tên trường và giá trị có thể hiểu khi đọc trên giấy mà không có giao diện màn hình.
- [ ] Không vô tình đưa thông tin nhạy cảm vào bản in.
- [ ] Nút, thanh điều hướng và tương tác không cần thiết được ẩn khi in.
- [ ] Văn bản dài có thể xuống dòng, trang không bị cắt nội dung.
- [ ] Tài liệu có fallback khi script hoặc tài nguyên mạng thất bại.
- [ ] Đã kiểm tra ít nhất một bản PDF và một trình duyệt/máy in mục tiêu.

## 10. Bài tập thực hành và tự đối chiếu

**Tình huống:** trang xác nhận đăng ký tham gia hoạt động tại thư viện có nội dung sau:

- Tiêu đề: “Phiếu tham gia hoạt động”.
- Mục `<details>` “Quy định tham gia”, ban đầu đóng; nội dung ghi “Có mặt trước giờ bắt đầu 15 phút” và “Mang theo thẻ thư viện”.
- `<input type="text" id="name">` có giá trị mặc định “An”.
- `<select id="slot">` có hai ca: “09:00–10:30”, “14:00–15:30”.
- `<textarea id="note">` để người tham gia ghi chú.
- Một nút “In phiếu”.

Người dùng sửa tên thành “Bình”, chọn ca “14:00–15:30”, nhập hai dòng ghi chú rồi nhấn In.

**Yêu cầu:**

1. Giải thích hai rủi ro có thể xảy ra nếu in trực tiếp trang khi `<details>` còn đóng và biểu mẫu chỉ dùng điều khiển nhập.
2. Đề xuất cấu trúc HTML cho bản tóm tắt in có nhãn “Họ tên”, “Ca tham gia”, “Ghi chú”; ghi rõ thuộc tính DOM nào cần đọc cho mỗi trường.
3. Viết đoạn JavaScript ngắn để mở `<details>` trước khi in và khôi phục trạng thái sau khi in.
4. Viết CSS `@media print` để ẩn nút, hiện bản tóm tắt và tránh văn bản ghi chú bị cắt.
5. Nêu cách tổ chức bản in khi JavaScript không chạy và cách kiểm tra bản PDF đầu ra.
6. Giải thích vì sao `document.querySelector("#name").getAttribute("value")` có thể vẫn là “An” sau khi người dùng gõ “Bình”.

### Gợi ý tự đối chiếu

- Khi `<details>` đóng, quy định có thể không xuất hiện trên bản in; khi in ô nhập, text dài và lựa chọn có thể bị cắt hoặc trình bày không rõ.
- Lấy tên bằng `nameInput.value`, nhãn ca bằng `slot.selectedOptions[0].textContent`, ghi chú bằng `note.value`. Hiển thị bằng `textContent`, không ghép vào `innerHTML`.
- Mở vùng cần thiết trong `beforeprint`, lưu trạng thái ban đầu và cố gắng khôi phục trong `afterprint`. Khi cần độ tin cậy cao hơn, dùng trang xem in riêng hoặc HTML chứa đầy đủ nội dung ngay từ đầu.
- Với `@media print`, ẩn `.screen-only`; vùng tóm tắt hiển thị và thay thế phần form sau khi đã khởi tạo thành công. Cho ghi chú `white-space: pre-wrap`, `overflow-wrap: anywhere`.
- `value` property phản ánh trạng thái người dùng đang nhập; `value` attribute có thể chỉ giữ giá trị khởi tạo từ HTML. Cần kiểm tra trên dữ liệu vừa chỉnh trong Print Preview/PDF, không chỉ mã nguồn.

## Ghi nhớ

Muốn in một trang HTML có nội dung thu gọn và biểu mẫu, hãy quyết định **thông tin nào phải xuất hiện trên giấy**, chuẩn bị trạng thái `<details>` hoặc cung cấp bản in riêng, đồng thời tạo **văn bản nhãn–giá trị** từ trạng thái hiện tại của các điều khiển. Dùng `@media print` để điều chỉnh bố cục và `textContent` để xuất dữ liệu an toàn, nhưng giữ HTML cơ bản có thể đọc được khi JavaScript hoặc mạng không hoạt động. Bản in đáng tin cậy là bản đã thử trên Print Preview/PDF với dữ liệu thật, nội dung dài và điều kiện lỗi.
