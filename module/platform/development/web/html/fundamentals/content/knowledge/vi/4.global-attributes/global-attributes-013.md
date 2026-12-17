# Thuộc tính `draggable` và cách cung cấp thao tác thay thế cho kéo thả

**Chương:** Thuộc tính toàn cục  
**Học phần:** WEB_HTML

Trong WEB_HTML, chúng ta tạo tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, sử dụng cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện một cách phù hợp. Trình duyệt phân tích HTML thành DOM rồi tải các tài nguyên cần thiết để hiển thị và bổ sung hành vi. Vì vậy, một giao diện có thao tác **kéo thả** phải được thiết kế sao cho người dùng vẫn hiểu được cấu trúc và thực hiện được công việc bằng cách khác khi không thể kéo thả, khi thao tác bằng bàn phím hoặc khi tài nguyên tải chậm.

Ví dụ xuyên suốt: một trang hiển thị danh sách ba công việc. Người dùng muốn đổi thứ tự bằng cách kéo mục đến vị trí mới, nhưng cũng phải có cách đưa mục **lên** hoặc **xuống** bằng các nút thông thường.

Sau bài này, bạn có thể:

- Giải thích ý nghĩa của thuộc tính toàn cục `draggable` và các giá trị `true`, `false`, `auto`.
- Phân biệt việc đánh dấu một phần tử có thể kéo với việc triển khai đầy đủ hành vi kéo thả.
- Nắm được vòng đời sự kiện `dragstart` → `dragover` → `drop` → `dragend` và vai trò của `DataTransfer`.
- Thiết kế một thao tác tương đương bằng nút bấm dùng được với bàn phím và công nghệ hỗ trợ.
- Kiểm tra thứ tự DOM, trạng thái focus, thông báo sau thao tác, và trải nghiệm khi JavaScript không hoạt động.

## 1. `draggable` là gì?

`draggable` là một **thuộc tính toàn cục của HTML (global attribute)**. Thuộc tính này có thể xuất hiện trên các phần tử HTML và cho trình duyệt biết phần tử có được phép trở thành **nguồn của một thao tác kéo (drag source)** trong cơ chế HTML Drag and Drop hay không.

```html
<li draggable="true">Viết nội dung</li>
<li draggable="false">Kiểm tra chính tả</li>
```

Tuy nhiên, `draggable="true"` **không tự tạo chức năng đổi thứ tự danh sách**, không tự lưu dữ liệu và không tự chọn vị trí thả. Lập trình viên còn phải viết hành vi xử lý việc bắt đầu kéo, xác định nơi được thả và cập nhật nội dung khi thả thành công.

### 1.1. `draggable` không phải thuộc tính Boolean

Khác với `disabled` hay `required`, `draggable` là **thuộc tính liệt kê (enumerated attribute)**. Nó nhận các giá trị có ý nghĩa xác định:

| Cách viết | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| `draggable="true"` | Cho phép kéo | Phần tử được đánh dấu là có thể kéo bằng cơ chế HTML Drag and Drop. |
| `draggable="false"` | Không cho phép kéo phần tử theo cơ chế này | Có thể ngăn một phần tử trở thành nguồn kéo mặc định. |
| `draggable="auto"` | Theo hành vi mặc định | Trình duyệt tự quyết định theo loại nội dung/phần tử. |
| Không khai báo `draggable` | Mặc định là `auto` | Không nhất thiết tương đương với `"false"`. |
| `draggable` hoặc `draggable=""` | Giá trị rỗng không phải `true` | Không bật kéo theo kiểu Boolean; được xử lý theo trạng thái mặc định `auto`. |

Ví dụ quan trọng:

```html
<!-- disabled là thuộc tính Boolean: có mặt là vô hiệu hóa -->
<button type="button" disabled="false">Lưu</button>

<!-- draggable là thuộc tính liệt kê: chuỗi "false" có nghĩa -->
<div draggable="false">Không kéo vùng này</div>

<!-- Giá trị rõ ràng khi muốn tạo nguồn kéo -->
<div draggable="true">Có thể kéo vùng này</div>
```

Ở ví dụ đầu, nút vẫn **bị vô hiệu hóa** vì thuộc tính Boolean `disabled` đang hiện diện. Ở ví dụ thứ hai, chuỗi `"false"` thực sự có nghĩa là không cho phép kéo phần tử. Không nên áp dụng quy tắc Boolean của `disabled` cho `draggable`.

Với trạng thái `auto`, một số nội dung có hành vi kéo mặc định, ví dụ ảnh hoặc liên kết trong nhiều trình duyệt; còn một `<div>` thông thường không tự trở thành một mục kéo tùy chỉnh chỉ vì có mặt trên trang. Việc người dùng **bôi chọn văn bản** rồi kéo văn bản được chọn là một trường hợp cần phân biệt với kéo cả phần tử.

### 1.2. `draggable="false"` không có nghĩa là không tương tác

```html
<a href="/huong-dan" draggable="false">Đọc hướng dẫn</a>
```

Liên kết này vẫn là liên kết và vẫn có thể được kích hoạt bằng chuột hoặc bàn phím. Thuộc tính `draggable="false"` không vô hiệu hóa `href`, không ẩn phần tử khỏi công nghệ hỗ trợ và không ngăn mọi dạng sao chép hay chọn nội dung. Nếu muốn vô hiệu hóa một điều khiển, cần áp dụng đúng cơ chế của loại điều khiển đó thay vì dùng `draggable`.

## 2. Một thao tác kéo thả gồm những bước nào?

Giả sử có danh sách:

```html
<ol>
  <li draggable="true">Khảo sát yêu cầu</li>
  <li draggable="true">Soạn nội dung</li>
  <li draggable="true">Kiểm tra kết quả</li>
</ol>
```

Markup này chỉ khai báo các mục có thể được kéo. Để đổi thứ tự, JavaScript cần nghe các **sự kiện Drag and Drop**.

| Sự kiện | Thời điểm | Việc thường làm |
| --- | --- | --- |
| `dragstart` | Người dùng bắt đầu kéo phần tử | Ghi nhận mục nguồn, khai báo dữ liệu và loại thao tác được phép. |
| `dragenter` | Mục kéo đi vào một vùng đích | Có thể hiển thị dấu hiệu chỉ ra vùng có thể thả. |
| `dragover` | Mục kéo đang ở trên vùng đích | Kiểm tra đích và gọi `event.preventDefault()` nếu chấp nhận thả. |
| `dragleave` | Mục kéo rời vùng đích | Xóa trạng thái nhấn mạnh của vùng đích nếu có. |
| `drop` | Người dùng thả lên vùng đích hợp lệ | Đọc dữ liệu và thực hiện đổi thứ tự, nếu dữ liệu hợp lệ. |
| `dragend` | Tương tác kéo kết thúc ở phía nguồn | Dọn trạng thái tạm, kể cả khi kéo bị hủy. |

Sơ đồ:

```text
Bắt đầu kéo mục A
       |
       v
   dragstart ----> Ghi nhận mục A
       |
       v
   dragover ------> Đích B chấp nhận thả?
       |                     |
       |                     +-- Có: preventDefault()
       v
   drop ----------> Chuyển A đến vị trí mong muốn
       |
       v
   dragend -------> Xóa trạng thái kéo tạm
```

### 2.1. Tại sao cần `preventDefault()` trong `dragover`?

Theo cơ chế HTML Drag and Drop phổ biến, một vùng thường **không tự chấp nhận** một mục kéo tùy ý. Muốn cho phép thả tại một mục danh sách hợp lệ, cần hủy hành vi mặc định của sự kiện `dragover` tại vùng đó:

```js
danhSach.addEventListener("dragover", (event) => {
  const dich = event.target.closest("li");

  if (dich && danhSach.contains(dich)) {
    event.preventDefault(); // Báo rằng vùng này có thể nhận mục thả
  }
});
```

Trong ứng dụng thật, điều kiện còn phải kiểm tra **nguồn kéo có thuộc danh sách đang sắp xếp** hay không. Nếu gọi `preventDefault()` không điều kiện, giao diện có thể nhận những loại dữ liệu mà nó không xử lý được.

### 2.2. `DataTransfer` dùng để làm gì?

`DragEvent` cung cấp đối tượng `dataTransfer`, cho phép chứa dữ liệu kéo theo định dạng được khai báo. Trong ví dụ đổi thứ tự, chỉ cần truyền một mã nhận diện mục:

```js
// Trong dragstart
event.dataTransfer.setData("text/plain", "task-2");
event.dataTransfer.effectAllowed = "move";

// Trong drop
const maMuc = event.dataTransfer.getData("text/plain");
```

`"text/plain"` là định dạng văn bản; `"task-2"` là dữ liệu minh họa. Thuộc tính `effectAllowed = "move"` mô tả loại thao tác kéo được nguồn cho phép; tại đích, `dropEffect = "move"` thể hiện ý định di chuyển. Những giá trị này **không tự thay đổi DOM**.

Quy tắc thực hành: gán dữ liệu kéo trong `dragstart` và đọc trong `drop`, khi trình duyệt cho phép truy cập dữ liệu theo giai đoạn tương ứng. Đừng dựa vào việc đọc dữ liệu bằng `getData()` ở mọi thời điểm `dragover`. Không coi chuỗi nhận từ `DataTransfer` là dữ liệu đáng tin cậy: phải kiểm tra mã mục có tồn tại và thuộc phạm vi được phép thao tác trước khi thay đổi thứ tự.

## 3. Vì sao cần phương án thay thế cho kéo thả?

Kéo thả bằng chuột có thể rất trực quan, nhưng không phải ai cũng thao tác được bằng cơ chế đó:

- **Người dùng bàn phím** cần điều khiển có thể đi đến bằng phím `Tab` và kích hoạt bằng `Enter` hoặc `Space`.
- **Người dùng công nghệ hỗ trợ** cần biết mục đang được di chuyển, các lựa chọn thao tác và kết quả sau khi thực hiện.
- **Người dùng thiết bị cảm ứng** có thể gặp môi trường không hỗ trợ đầy đủ HTML Drag and Drop hoặc thao tác kéo khó chính xác.
- **Người dùng khó thực hiện cử động kéo liên tục** cần cách chọn mục và dịch chuyển bằng những lần bấm rời rạc.
- **Người dùng đang tải tài nguyên chậm** vẫn cần nhìn thấy danh sách ở cấu trúc HTML có ngữ nghĩa, ngay cả khi mã JavaScript chưa chạy.

Một giải pháp đơn giản cho **sắp xếp danh sách** là đặt hai nút trên mỗi mục:

- **Lên:** đổi vị trí với mục ngay trước.
- **Xuống:** đổi vị trí với mục ngay sau.

Cách này dùng được bằng chuột, bàn phím và thiết bị cảm ứng. Đặc biệt, nó **không đòi hỏi** người dùng phải tái tạo động tác kéo thả bằng bàn phím.

### 3.1. Dùng phần tử HTML gốc

```html
<ol aria-label="Thứ tự công việc">
  <li>
    Soạn nội dung
    <button type="button" aria-label="Chuyển Soạn nội dung lên">Lên</button>
    <button type="button" aria-label="Chuyển Soạn nội dung xuống">Xuống</button>
  </li>
</ol>
```

`<ol>` biểu diễn danh sách **có thứ tự**. `<li>` biểu diễn từng mục; các nút `<button type="button">` là điều khiển vốn có khả năng nhận focus và kích hoạt bằng bàn phím. `aria-label` giúp phân biệt các nút “Lên”, “Xuống” thuộc mục nào khi người dùng chỉ nghe tên điều khiển.

Đây mới là cấu trúc HTML; cần thêm JavaScript để hai nút thực hiện hành vi. Không thay nút bằng `<div onclick="...">` chỉ vì muốn dễ tạo kiểu. Một `<div>` không tự có khả năng kích hoạt chuẩn bằng bàn phím như `<button>`.

### 3.2. Thông báo kết quả sau khi sắp xếp

Sau khi một mục đổi thứ tự, người dùng cần biết điều gì đã xảy ra. Có thể đặt một vùng trạng thái:

```html
<p id="thong-bao" role="status" aria-atomic="true"></p>
```

`role="status"` tạo vùng thông báo không khẩn cấp để công nghệ hỗ trợ có thể đọc những thay đổi nội dung mà không cần chuyển focus. Khi thao tác hoàn tất, cập nhật ví dụ: “Soạn nội dung hiện ở vị trí 1 trong 3”.

`aria-atomic="true"` giúp thông báo toàn bộ nội dung trạng thái khi nó thay đổi. Không dùng những thông báo lặp liên tục khi con trỏ đang di chuyển; chỉ thông báo kết quả có ý nghĩa, ví dụ khi thả hoặc nhấn nút thành công.

### 3.3. Giữ focus có thể dự đoán

Nếu người dùng nhấn **Lên** trên mục thứ hai, hãy giữ focus ở nút vừa dùng sau khi mục di chuyển. Nếu đang ở mục đầu và nhấn Lên, giao diện nên cho biết “Mục này đã ở đầu danh sách”.

Có thể vô hiệu hóa nút ở ranh giới, nhưng nếu một nút đang có focus bị chuyển sang trạng thái `disabled` ngay sau thao tác, cần quản lý focus cẩn thận. Trong ví dụ dưới đây, các nút vẫn có thể kích hoạt; khi không thể di chuyển, giao diện **giải thích lý do** qua vùng trạng thái và không làm mất focus.

Không nên dùng các thuộc tính ARIA kéo thả đã lỗi thời như `aria-grabbed` hoặc `aria-dropeffect` để thay cho hành vi tương tác. ARIA cũng không tự làm một nút di chuyển mục.

## 4. Ví dụ hoàn chỉnh: kéo thả và nút Lên/Xuống cùng sửa một danh sách

Đây là tài liệu HTML độc lập. Lưu vào tệp `sap-xep.html` và mở bằng trình duyệt. Có thể thử kéo một mục bằng chuột; nếu không thể kéo, hãy dùng **Tab** để đến các nút rồi nhấn **Enter** hoặc **Space**.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sắp xếp công việc</title>
</head>
<body>
  <main>
    <h1>Sắp xếp thứ tự công việc</h1>
    <p>
      Kéo một mục đến mục khác để đổi vị trí.
      Bạn cũng có thể dùng nút Lên hoặc Xuống trên từng mục.
    </p>

    <ol id="cong-viec" aria-label="Danh sách công việc theo thứ tự">
      <li draggable="true" data-id="task-1">
        <span class="ten-viec">Khảo sát yêu cầu</span>
        <button
          type="button"
          data-buoc="-1"
          aria-label="Chuyển Khảo sát yêu cầu lên một vị trí"
        >Lên</button>
        <button
          type="button"
          data-buoc="1"
          aria-label="Chuyển Khảo sát yêu cầu xuống một vị trí"
        >Xuống</button>
      </li>
      <li draggable="true" data-id="task-2">
        <span class="ten-viec">Soạn nội dung</span>
        <button
          type="button"
          data-buoc="-1"
          aria-label="Chuyển Soạn nội dung lên một vị trí"
        >Lên</button>
        <button
          type="button"
          data-buoc="1"
          aria-label="Chuyển Soạn nội dung xuống một vị trí"
        >Xuống</button>
      </li>
      <li draggable="true" data-id="task-3">
        <span class="ten-viec">Kiểm tra kết quả</span>
        <button
          type="button"
          data-buoc="-1"
          aria-label="Chuyển Kiểm tra kết quả lên một vị trí"
        >Lên</button>
        <button
          type="button"
          data-buoc="1"
          aria-label="Chuyển Kiểm tra kết quả xuống một vị trí"
        >Xuống</button>
      </li>
    </ol>

    <p id="thong-bao" role="status" aria-atomic="true"></p>
  </main>

  <script>
    const danhSach = document.querySelector("#cong-viec");
    const thongBao = document.querySelector("#thong-bao");
    let maDangKeo = null;

    function layTen(muc) {
      return muc.querySelector(".ten-viec").textContent.trim();
    }

    function thongBaoViTri(muc) {
      const cacMuc = [...danhSach.children];
      const viTri = cacMuc.indexOf(muc) + 1;

      thongBao.textContent =
        `${layTen(muc)} hiện ở vị trí ${viTri} trong ${cacMuc.length}.`;
    }

    // Cách thay thế: bấm nút Lên / Xuống.
    danhSach.addEventListener("click", (event) => {
      const nut = event.target.closest("button[data-buoc]");
      if (!nut || !danhSach.contains(nut)) return;

      const muc = nut.closest("li[data-id]");
      const buoc = Number(nut.dataset.buoc);

      if (buoc === -1) {
        const mucTruoc = muc.previousElementSibling;
        if (!mucTruoc) {
          thongBao.textContent = `${layTen(muc)} đã ở đầu danh sách.`;
          return;
        }

        danhSach.insertBefore(muc, mucTruoc);
      } else if (buoc === 1) {
        const mucSau = muc.nextElementSibling;
        if (!mucSau) {
          thongBao.textContent = `${layTen(muc)} đã ở cuối danh sách.`;
          return;
        }

        danhSach.insertBefore(mucSau, muc);
      }

      nut.focus();
      thongBaoViTri(muc);
    });

    // Bắt đầu thao tác kéo.
    danhSach.addEventListener("dragstart", (event) => {
      const muc = event.target.closest("li[data-id]");
      if (!muc || !danhSach.contains(muc)) return;

      maDangKeo = muc.dataset.id;
      event.dataTransfer.setData("text/plain", maDangKeo);
      event.dataTransfer.effectAllowed = "move";
    });

    // Chỉ cho phép thả một mục được kéo từ chính danh sách.
    danhSach.addEventListener("dragover", (event) => {
      const dich = event.target.closest("li[data-id]");
      if (!maDangKeo || !dich || !danhSach.contains(dich)) return;

      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
    });

    danhSach.addEventListener("drop", (event) => {
      const dich = event.target.closest("li[data-id]");
      if (!maDangKeo || !dich || !danhSach.contains(dich)) return;

      event.preventDefault();

      const idTuDuLieu = event.dataTransfer.getData("text/plain");
      if (idTuDuLieu !== maDangKeo) return;

      const cacMuc = [...danhSach.children];
      const nguon = cacMuc.find((muc) => muc.dataset.id === maDangKeo);
      if (!nguon || nguon === dich) return;

      const viTriNguon = cacMuc.indexOf(nguon);
      const viTriDich = cacMuc.indexOf(dich);

      // Di chuyển nguồn đến vị trí cũ của mục đích.
      if (viTriNguon < viTriDich) {
        danhSach.insertBefore(nguon, dich.nextElementSibling);
      } else {
        danhSach.insertBefore(nguon, dich);
      }

      thongBaoViTri(nguon);
      maDangKeo = null;
    });

    // Dọn trạng thái kể cả khi người dùng hủy thao tác kéo.
    danhSach.addEventListener("dragend", () => {
      maDangKeo = null;
    });
  </script>
</body>
</html>
```

### 4.1. Phần HTML làm được gì?

- `lang="vi"` cho biết ngôn ngữ tài liệu, giúp trình đọc màn hình và các hệ thống xử lý ngôn ngữ.
- `<main>`, `<h1>`, `<p>` và `<ol>` cung cấp cấu trúc rõ ràng trước khi JavaScript chạy.
- `draggable="true"` chỉ định từng `<li>` là nguồn kéo.
- `data-id` là mã nhận diện ổn định của từng mục; tên hiển thị có thể thay đổi mà không ảnh hưởng đến việc tìm mục.
- Các nút có `type="button"` để không vô tình gửi biểu mẫu nếu sau này chúng được đặt trong `<form>`.
- `aria-label` giúp tên điều khiển gắn với mục cụ thể.
- Vùng trạng thái thông báo vị trí mới sau khi thao tác kết thúc.

Nếu JavaScript chưa tải hoặc gặp lỗi, danh sách **vẫn đọc được** theo đúng thứ tự ban đầu và các tên công việc vẫn xuất hiện trong HTML. Tuy nhiên, các nút và chức năng sắp xếp sẽ chưa hoạt động. Khi đổi thứ tự là nghiệp vụ bắt buộc kể cả khi JavaScript lỗi, cần bổ sung một **biểu mẫu HTML gửi lên máy chủ** để thực hiện thao tác tương đương; xem mục 6.

### 4.2. Cách nút Lên/Xuống đổi DOM

Ví dụ người dùng nhấn **Lên** ở mục “Soạn nội dung”. Ban đầu:

```text
1. Khảo sát yêu cầu
2. Soạn nội dung
3. Kiểm tra kết quả
```

JavaScript tìm phần tử `<li>` của “Soạn nội dung”, lấy `previousElementSibling` rồi dùng:

```js
danhSach.insertBefore(muc, mucTruoc);
```

DOM sau thao tác:

```text
1. Soạn nội dung
2. Khảo sát yêu cầu
3. Kiểm tra kết quả
```

Thao tác nhấn **Xuống** thực chất đổi chỗ với phần tử kế tiếp bằng:

```js
danhSach.insertBefore(mucSau, muc);
```

Trong cả hai trường hợp, `<li>` gốc được di chuyển trong DOM; mã không tạo một bản sao văn bản mới. Đoạn `nut.focus()` giúp giữ focus ở nút vừa dùng sau khi phần tử bị di chuyển. Vùng `role="status"` được cập nhật một lần để thông báo vị trí mới.

### 4.3. Cách kéo thả đổi DOM

Khi kéo “Khảo sát yêu cầu” đến “Kiểm tra kết quả”, chương trình giữ `maDangKeo` là `"task-1"`. Sự kiện `drop` xác nhận dữ liệu và tính vị trí của hai mục trong danh sách hiện tại. Vì nguồn đang đứng trước đích, chương trình chèn nguồn **sau đích**, đưa nguồn đến vị trí cũ của đích:

```text
1. Soạn nội dung
2. Kiểm tra kết quả
3. Khảo sát yêu cầu
```

Nếu nguồn đang đứng **sau** đích, chương trình chèn nguồn **trước đích**. Nhờ vậy, việc thả lên một mục chuyển nguồn đến vị trí mà mục đích vốn đang giữ. Đây là một quy ước cho ví dụ; sản phẩm thực tế cần làm rõ vùng thả, chỉ báo vị trí và thứ tự mong đợi.

Trình duyệt chỉ cung cấp các sự kiện và dữ liệu. Việc tính vị trí, thay đổi DOM, thông báo kết quả và lưu thứ tự đều do ứng dụng chịu trách nhiệm.

### 4.4. Giới hạn có chủ ý của ví dụ

Ví dụ sử dụng kéo trực tiếp trên toàn bộ `<li>` để tập trung vào kiến thức `draggable`. Trong sản phẩm thật, thường cần thiết kế **tay nắm kéo** trực quan, vùng thả rõ ràng và kiểm tra trải nghiệm trên thiết bị cảm ứng. Có thể điều chỉnh chi tiết tương tác theo môi trường, nhưng phương án điều khiển bằng nút phải tiếp tục thực hiện **cùng thay đổi thứ tự**.

Ví dụ chỉ cập nhật **DOM trong trang hiện tại**. Tải lại trang sẽ trở về thứ tự ban đầu; muốn lưu bền vững cần gửi danh sách mã theo thứ tự mới về máy chủ hoặc cơ chế lưu trữ phù hợp. Không được suy ra rằng `draggable` tự lưu thứ tự.

## 5. Tiếp cận được nghĩa là thao tác phải hoàn thành được

Chỉ thêm chữ “Kéo để sắp xếp” không đủ, vì người dùng không có thiết bị trỏ vẫn chưa có con đường hoàn thành thao tác. Cũng không đủ nếu cung cấp một nút bấm chỉ làm đổi màu mục nhưng không thay đổi vị trí thật.

Một thiết kế có thao tác thay thế tốt cần đáp ứng các điều kiện:

| Cần đạt | Cách thực hiện với danh sách |
| --- | --- |
| Có cách làm mà không kéo | Nút **Lên** và **Xuống** trên mỗi mục. |
| Điều khiển nhận bàn phím | Dùng `<button>` thật; có thể `Tab` đến và kích hoạt bằng `Enter`/`Space`. |
| Nút có tên rõ nghĩa | “Chuyển Soạn nội dung lên một vị trí”, thay vì chỉ có biểu tượng mũi tên không tên. |
| Biết kết quả thao tác | Thông báo “Soạn nội dung hiện ở vị trí 1 trong 3”. |
| Focus có thể theo dõi | Duy trì hoặc khôi phục focus ở điều khiển đã được kích hoạt. |
| Thứ tự dữ liệu và thứ tự DOM nhất quán | Di chuyển phần tử `<li>` thật, không chỉ dùng CSS `order`. |
| Chạm trên thiết bị di động | Nút có diện tích tương tác phù hợp; không buộc phải kéo bằng cử chỉ chính xác. |
| Khi thao tác không hợp lệ | Thông báo rõ “đã ở đầu/cuối danh sách”, tránh im lặng gây khó hiểu. |

### 5.1. Vì sao không chỉ đổi thứ tự bằng CSS?

Ví dụ:

```css
.muc-uu-tien {
  order: -1;
}
```

Thuộc tính `order` trong CSS flexbox/grid thay đổi **thứ tự hiển thị**, nhưng không nhất thiết thay đổi thứ tự phần tử trong DOM. Thứ tự đọc và thứ tự điều hướng bàn phím có thể vẫn đi theo DOM gốc, gây khó hiểu nếu chúng không khớp thứ tự mắt nhìn thấy. Với chức năng sắp xếp dữ liệu, nên cập nhật **thứ tự dữ liệu và DOM** theo thiết kế, đồng thời làm rõ kết quả cho người dùng.

### 5.2. Có nên cho `<li>` nhận focus qua `tabindex="0"`?

Không cần chỉ vì `<li>` có `draggable="true"`. Thêm `tabindex="0"` có thể đưa mỗi mục vào thứ tự Tab nhưng **không tự tạo thao tác kéo bằng bàn phím**. Trong ví dụ, các nút bên trong từng mục đã là những điều khiển phù hợp. Tránh thêm các điểm dừng bàn phím vô ích nếu không có hành vi được thiết kế rõ.

### 5.3. Nếu muốn tương tác kéo bằng bàn phím trực tiếp?

Một giao diện phức tạp có thể thiết kế thao tác kiểu **chọn mục → chọn vị trí đến → xác nhận**, kèm hướng dẫn phím và thông báo trạng thái. Điều đó đòi hỏi quy tắc quản lý focus, hủy thao tác, vị trí đích và kiểm thử kỹ hơn. Không nên chỉ gán `role="application"` hay một vài thuộc tính ARIA rồi coi như đã hỗ trợ kéo thả bằng bàn phím.

Trong nhiều giao diện sắp xếp danh sách, nút Lên/Xuống hoặc lệnh “Chuyển đến vị trí…” dễ sử dụng và dễ kiểm tra hơn.

## 6. Nếu JavaScript tải chậm hoặc bị lỗi thì sao?

`draggable` chỉ đánh dấu nguồn kéo và các nút HTML thuần không tự di chuyển mục. Khi JavaScript chưa chạy, **hành động đổi thứ tự trong ví dụ ở mục 4 chưa hoạt động**. Đây là giới hạn cần nêu rõ khi thiết kế một trang phải dùng được cả trong điều kiện tải tài nguyên không thuận lợi.

Nếu thao tác sắp xếp là chức năng thiết yếu, có thể cung cấp một **biểu mẫu HTML** xử lý phía máy chủ. Biểu mẫu này vẫn sử dụng được bằng bàn phím, chuột và cảm ứng; nó không phụ thuộc vào JavaScript để gửi yêu cầu.

```html
<details>
  <summary>Sắp xếp bằng biểu mẫu</summary>

  <form action="/sap-xep-cong-viec" method="post">
    <p>Chọn công việc cần chuyển và nơi muốn đặt công việc đó.</p>

    <label for="muc-can-chuyen">Công việc cần chuyển</label>
    <select id="muc-can-chuyen" name="muc">
      <option value="task-1">Khảo sát yêu cầu</option>
      <option value="task-2">Soạn nội dung</option>
      <option value="task-3">Kiểm tra kết quả</option>
    </select>

    <label for="dich">Đặt trước công việc</label>
    <select id="dich" name="truoc">
      <option value="task-1">Khảo sát yêu cầu</option>
      <option value="task-2">Soạn nội dung</option>
      <option value="task-3">Kiểm tra kết quả</option>
      <option value="end">Đặt ở cuối</option>
    </select>

    <button type="submit">Áp dụng thứ tự</button>
  </form>
</details>
```

Từng bước của phương án này:

1. Người dùng mở `<details>` qua `<summary>`, không cần script.
2. Chọn công việc và vị trí đích qua hai điều khiển `<select>` có nhãn `<label>`.
3. Bấm nút để gửi dữ liệu bằng `POST` đến `/sap-xep-cong-viec`.
4. Máy chủ kiểm tra mã mục, xử lý tình huống chọn mục làm đích của chính nó, áp dụng thứ tự mới và trả về trang HTML với danh sách đã được sắp xếp.

**Điều kiện:** Ví dụ chỉ định giao diện HTML, **chưa có mã máy chủ**. Đường dẫn `action` phải được triển khai thì nút gửi mới thực sự thay đổi thứ tự. Nếu sắp xếp được lưu cho nhiều người, máy chủ còn phải xác thực, phân quyền và kiểm tra dữ liệu trước khi lưu.

Để chịu được cả trường hợp trình duyệt có bật JavaScript nhưng tệp script **không tải được**, biểu mẫu dự phòng nên **luôn tồn tại trong HTML nguồn**. Không nên đặt toàn bộ khả năng dự phòng vào `<noscript>`, vì thẻ đó không hiển thị khi JavaScript được bật nhưng tệp script riêng bị lỗi mạng.

Cách này minh họa một nguyên tắc của WEB_HTML: **HTML có ngữ nghĩa cung cấp cấu trúc và đường tương tác cơ bản; JavaScript thêm cách tương tác thuận tiện hơn**, còn dịch vụ phía máy chủ quyết định dữ liệu được lưu bền vững như thế nào.

## 7. Những lỗi thường gặp

| Cách làm | Vấn đề | Cách sửa |
| --- | --- | --- |
| Viết `<li draggable>...</li>` và nghĩ rằng đã bật kéo chắc chắn | `draggable` là thuộc tính liệt kê, không phải Boolean; thiếu giá trị rõ ràng. | Dùng `draggable="true"`. |
| Viết `draggable="false"` và nghĩ phần tử bị vô hiệu hóa hoàn toàn | Chỉ liên quan đến khả năng làm nguồn kéo, không vô hiệu hóa liên kết/nút. | Chọn thuộc tính và hành vi phù hợp với chức năng muốn hạn chế. |
| Chỉ khai báo `draggable="true"` | Chưa có xử lý đích thả và cập nhật thứ tự. | Thêm xử lý `dragstart`, `dragover`, `drop`, `dragend`. |
| Chỉ cung cấp hướng dẫn “kéo để thay đổi” | Người không thể kéo không có cách hoàn thành công việc. | Thêm nút Lên/Xuống hoặc biểu mẫu chuyển vị trí. |
| Viết `<div onclick="...">↑</div>` | Không tự có hành vi bàn phím và tên điều khiển như nút. | Dùng `<button type="button">Lên</button>`. |
| Gọi `preventDefault()` cho mọi `dragover` | Có thể mở đích thả cho dữ liệu ngoài ý định. | Kiểm tra nguồn, loại dữ liệu và vùng đích hợp lệ. |
| Tin mọi giá trị đọc từ `DataTransfer` | Có thể có mã mục lạ hoặc không thuộc danh sách. | Đối chiếu mã với danh sách và quyền thao tác. |
| Chỉ sửa CSS `order` | Thứ tự hiển thị và DOM có thể khác nhau. | Cập nhật thứ tự DOM/dữ liệu thực sự. |
| Xóa rồi dựng lại toàn bộ danh sách sau mỗi lần bấm | Có thể mất focus, trạng thái và quan hệ đang dùng. | Di chuyển node hiện có, quản lý focus và thông báo. |
| Dựa vào `<noscript>` làm phương án duy nhất khi script lỗi | Script có thể lỗi tải khi JavaScript vẫn được bật. | Đặt biểu mẫu dự phòng thật trong HTML nguồn. |
| Không kiểm tra khi kéo bị hủy | Trạng thái nguồn kéo có thể còn tồn tại. | Dọn dữ liệu tạm ở `dragend`, và sau thao tác thả thành công. |

## 8. Quy trình kiểm thử thực tế

Dùng trang ví dụ ở mục 4 và kiểm tra theo thứ tự:

**Bước 1 — Nội dung ban đầu.** Chưa thao tác, phải đọc được danh sách:

```text
1. Khảo sát yêu cầu
2. Soạn nội dung
3. Kiểm tra kết quả
```

**Bước 2 — Chỉ dùng bàn phím.** Nhấn `Tab` đến nút Lên của “Soạn nội dung”, rồi `Enter`. Danh sách phải trở thành:

```text
1. Soạn nội dung
2. Khảo sát yêu cầu
3. Kiểm tra kết quả
```

Focus nên ở nút vừa dùng; vùng trạng thái cho biết “Soạn nội dung hiện ở vị trí 1 trong 3”.

**Bước 3 — Kiểm tra ranh giới.** Nhấn nút Lên của mục đầu tiên và nút Xuống của mục cuối cùng. Thứ tự không thay đổi; trạng thái giải thích tại sao.

**Bước 4 — Thử kéo bằng chuột.** Kéo mục đầu xuống mục cuối, thả. Kiểm tra mục đã đến vị trí mới và được thông báo. Hãy nhớ rằng mức hỗ trợ HTML Drag and Drop có thể khác trên thiết bị cảm ứng; nút bấm phải vẫn là phương án dùng được.

**Bước 5 — Quan sát DOM.** Mở DevTools → Elements, xác nhận thứ tự các `<li>` trong `<ol>` đổi thật. Có thể chạy:

```js
[...document.querySelectorAll("#cong-viec > li")].map(
  (muc) => muc.querySelector(".ten-viec").textContent.trim()
);
```

Giá trị trả về phải phản ánh đúng thứ tự đang hiển thị. Sử dụng `children` hay `querySelectorAll()` ở đây để quan sát **DOM thực**, không suy từ CSS.

**Bước 6 — Thử với công nghệ hỗ trợ.** Đi qua các nút bằng điều hướng bàn phím với trình đọc màn hình được dùng trong dự án; kiểm tra tên nút có nói rõ mục cần chuyển và thông báo mới được đọc sau khi sắp xếp.

**Bước 7 — Thử khi tài nguyên lỗi.** Vô hiệu hóa JavaScript hoặc làm tệp script không tải được: xác nhận nội dung danh sách vẫn đọc được. Với sản phẩm cần sắp xếp ngay cả khi script lỗi, kiểm tra biểu mẫu dự phòng cùng phản hồi từ máy chủ. Không khẳng định ứng dụng “hoạt động ngoại tuyến” nếu chưa triển khai cơ chế tương ứng.

## 9. Bài tập thực hành

### Bài 1 — Nhận diện giá trị

Cho các phần tử:

```html
<img src="/anh/minh-hoa.png" alt="Sơ đồ" draggable="false">
<div draggable="true">Mục có thể kéo</div>
<div draggable>Chưa chỉ định true/false rõ ràng</div>
<a href="/tai-lieu">Tài liệu</a>
```

Trả lời:

1. Phần tử nào khai báo cho phép kéo một cách tường minh?
2. Phần tử nào khai báo không cho kéo một cách tường minh?
3. `draggable` đứng một mình có tác dụng giống `disabled` đứng một mình không?
4. Liên kết cuối được đánh giá thế nào khi không có thuộc tính `draggable`?

### Bài 2 — Đề xuất thao tác thay thế

Một bảng điều khiển có bốn mục ưu tiên: “An toàn”, “Hiệu năng”, “Trải nghiệm”, “Báo cáo”. Nhà thiết kế muốn người dùng kéo các mục để thay thứ tự.

Hãy thiết kế phần HTML cho **một** mục “Hiệu năng” sao cho:

- Mục có thể trở thành nguồn kéo.
- Có hai nút điều khiển thay thế.
- Tên của từng nút cho biết hành động và tên mục.
- Các nút không vô tình gửi biểu mẫu.

Không cần triển khai JavaScript trong bài này; hãy mô tả sự kiện bạn sẽ bắt để nút thực hiện công việc.

### Bài 3 — Sửa lỗi kéo thả

Đọc đoạn mã:

```js
list.addEventListener("drop", (event) => {
  const id = event.dataTransfer.getData("text/plain");
  list.append(document.getElementById(id));
});
```

Nêu ít nhất ba vấn đề tiềm ẩn của cách viết này khi ghép với một danh sách có kéo thả. Đề xuất cách kiểm tra trước khi di chuyển.

### Bài 4 — Thiết kế khi JavaScript lỗi

Giả sử việc thay đổi thứ tự là bắt buộc để hoàn thành quy trình của người dùng. Nếu các nút Lên/Xuống và kéo thả đều dùng JavaScript, bạn sẽ thêm thành phần HTML nào để vẫn có một đường thao tác khi tệp script không tải? Dữ liệu nào cần được máy chủ kiểm tra?

---

## 10. Đáp án tự đối chiếu

### Đáp án bài 1

1. `<div draggable="true">` khai báo rõ nguồn kéo.
2. `<img draggable="false">` khai báo rõ không cho kéo ảnh theo cơ chế native drag của phần tử.
3. Không. `draggable` là thuộc tính liệt kê; khi không có giá trị `true`/`false` rõ ràng, trạng thái mặc định là `auto`. `disabled` là thuộc tính Boolean; có mặt là bật trạng thái vô hiệu hóa.
4. Liên kết không khai báo `draggable`, nên ở trạng thái `auto`; liên kết thường có hành vi kéo mặc định trong trình duyệt, nhưng không tự có hành vi sắp xếp danh sách.

### Đáp án bài 2

```html
<li draggable="true" data-id="hieu-nang">
  <span>Hiệu năng</span>

  <button
    type="button"
    aria-label="Chuyển Hiệu năng lên một vị trí"
  >Lên</button>

  <button
    type="button"
    aria-label="Chuyển Hiệu năng xuống một vị trí"
  >Xuống</button>
</li>
```

Gắn sự kiện `click` cho các nút (có thể dùng event delegation từ phần tử danh sách cha), xác định phần tử trước/sau và di chuyển `<li>` trong DOM. Với kéo thả, cần xử lý `dragstart`, `dragover`, `drop`, `dragend` và kiểm tra nguồn/đích như ví dụ chính. Sau thao tác nên thông báo vị trí mới, giữ focus ổn định.

### Đáp án bài 3

Ít nhất ba vấn đề:

- Chưa thấy vùng đích được cho phép thả bằng xử lý `dragover` với `preventDefault()`.
- Không kiểm tra mã `id` có tồn tại, có thuộc danh sách đang sắp xếp hoặc có được phép di chuyển hay không.
- `getElementById(id)` có thể trả về `null` hoặc một phần tử ngoài danh sách; đưa thẳng vào `append()` không phải hành vi an toàn/đúng ý định.
- Luôn `append()` vào cuối danh sách, chưa tính vị trí người dùng muốn thả.
- Chưa có thông báo kết quả, phương án bàn phím hoặc cách dọn trạng thái kéo.
- Không gọi `event.preventDefault()` trong `drop` khi cần chặn xử lý mặc định.

Hướng sửa: xác định mục nguồn hợp lệ qua mã ổn định, xác định mục đích hợp lệ, kiểm tra chúng thuộc cùng danh sách, xử lý `dragover`, tính vị trí mới, dùng `insertBefore()` theo vị trí và thông báo kết quả. Không tin dữ liệu kéo do bên ngoài cung cấp.

### Đáp án bài 4

Bổ sung biểu mẫu HTML có các `<label>`, `<select>` và `<button type="submit">` để chọn **mục cần chuyển** và **vị trí đích**, rồi gửi đến một endpoint xử lý phía máy chủ. Biểu mẫu phải có mặt trong HTML nguồn và người dùng có thể mở/sử dụng mà không phụ thuộc vào script. Máy chủ cần xác thực người dùng theo yêu cầu nghiệp vụ, kiểm tra quyền chỉnh sửa, mã mục, mã đích, trường hợp đích trùng nguồn, tính hợp lệ của thứ tự, rồi phản hồi bằng trang hoặc thông báo kết quả. Chỉ markup HTML thì chưa thể tự lưu thay đổi.

## 11. Ghi nhớ

- `draggable` là **thuộc tính toàn cục có giá trị liệt kê**; dùng rõ `draggable="true"` hoặc `draggable="false"`, không áp dụng cách hiểu của thuộc tính Boolean.
- `draggable="true"` chỉ tạo khả năng trở thành **nguồn kéo**; để thả và đổi thứ tự cần xử lý sự kiện, dữ liệu kéo và DOM.
- Trong giao diện sắp xếp, **kéo thả không nên là con đường duy nhất**. Nút Lên/Xuống hoặc thao tác chọn vị trí cho phép người dùng bàn phím và thiết bị khác hoàn thành cùng mục tiêu.
- Dùng phần tử `<button>`, danh sách có ngữ nghĩa, tên điều khiển rõ, quản lý focus và thông báo kết quả qua `role="status"`.
- Khi JavaScript chậm hoặc lỗi, HTML chuẩn giữ nội dung dễ đọc; nếu thao tác thiết yếu phải chạy được, cần đường xử lý dự phòng thật, chẳng hạn **biểu mẫu HTML với máy chủ**.

Tự hỏi trước khi hoàn thành một giao diện kéo thả: **“Nếu hôm nay tôi không dùng được chuột, tôi có thể hoàn thành đúng thao tác này bằng bàn phím không? Nếu tệp script lỗi, nội dung và đường thao tác tối thiểu còn gì?”** Câu trả lời quyết định chất lượng sử dụng thực tế của giải pháp.
