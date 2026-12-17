# `<ol>` cho quy trình, xếp hạng và dữ liệu có thứ tự

Một trang học HTML có thể trình bày “Chuẩn bị tệp → Viết nội dung → Mở trình duyệt để kiểm tra”. Nếu đảo bước kiểm tra lên trước bước tạo tệp, hướng dẫn sẽ khó thực hiện. Tương tự, trong bảng xếp hạng, vị trí số 1 và số 3 mang ý nghĩa khác nhau. Đó là những trường hợp cần **danh sách có thứ tự** (*ordered list*), được đánh dấu bằng phần tử HTML `<ol>`.

Trong module **WEB_HTML**, dùng đúng `<ol>` là một phần của việc xây dựng tài liệu có ngữ nghĩa rõ ràng và dễ tiếp cận. Trình duyệt đọc mã HTML, tạo các phần tử trong DOM và hiển thị thứ tự ngay cả khi không có JavaScript. Người dùng có thể theo dõi quy trình hoặc vị trí xếp hạng khi trang tải chậm, CSS chưa tải hoặc một số tài nguyên bị lỗi.

Sau bài học, bạn có thể:

- Phân biệt khi nào sử dụng `<ol>`, `<ul>` và `<dl>`.
- Viết `<ol>` và `<li>` đúng cấu trúc để trình bày quy trình, xếp hạng và dữ liệu theo trình tự.
- Điều khiển số thứ tự bằng `start`, `reversed`, `type` và `value` khi có lý do thực tế.
- Lồng danh sách đúng cách, giữ thứ tự đọc phù hợp với công nghệ hỗ trợ.
- Tránh lỗi do dùng ký tự số, CSS hoặc JavaScript thay cho cấu trúc danh sách.

## 1. Danh sách có thứ tự là gì?

`<ol>` (*ordered list*) nhóm các mục **có thứ tự mang ý nghĩa**. Mỗi mục là một phần tử `<li>` (*list item*). Khi chưa tùy chỉnh, trình duyệt thường hiển thị các mục bằng số tăng dần: 1, 2, 3…

```html
<ol>
  <li>Tạo tệp index.html.</li>
  <li>Viết cấu trúc tài liệu HTML.</li>
  <li>Mở tệp trong trình duyệt để kiểm tra.</li>
</ol>
```

Người đọc nhìn thấy ba bước được đánh số. Trong DOM, trình duyệt tạo **một phần tử `ol` chứa ba phần tử `li`**. Cấu trúc này vẫn có ý nghĩa nếu trình duyệt thay đổi phông chữ hoặc CSS không tải được.

Điểm quan trọng: `<ol>` không có nghĩa “tôi muốn trang xuất hiện số cho đẹp”, mà là **thứ tự các mục quan trọng đối với nội dung**.

Ví dụ về các tình huống có thứ tự:

- Quy trình đăng ký: điền thông tin, xác nhận, hoàn tất.
- Bảng xếp hạng: hạng nhất, hạng nhì, hạng ba.
- Danh sách mốc thời gian: sự kiện từ cũ đến mới hoặc từ mới đến cũ.
- Các bước trong một hướng dẫn kỹ thuật: chuẩn bị, thao tác, kiểm tra kết quả.
- Chuỗi công việc cần thực hiện lần lượt: lấy dữ liệu, kiểm tra dữ liệu, lưu kết quả.

Nếu đổi vị trí hai mục mà **ý nghĩa không thay đổi**, có thể `<ul>` phù hợp hơn.

## 2. Phân biệt `<ol>`, `<ul>` và `<dl>`

| Phần tử | Ý nghĩa | Ví dụ phù hợp |
| --- | --- | --- |
| `<ol>` | Các mục theo **thứ tự có ý nghĩa**. | Các bước cài đặt, danh sách xếp hạng, trình tự thời gian. |
| `<ul>` | Nhóm các mục cùng loại; **thứ tự không thiết yếu**. | Danh sách công cụ cần chuẩn bị, ưu điểm của sản phẩm. |
| `<dl>` | Danh sách các nhóm thuật ngữ/tên và phần mô tả hoặc giá trị tương ứng. | Bảng giải thích thuật ngữ HTML, cặp tên và mô tả. |

Ví dụ, những vật dụng cần chuẩn bị trước khi thực hành HTML không nhất thiết có thứ tự:

```html
<h2>Cần chuẩn bị</h2>
<ul>
  <li>Trình duyệt web.</li>
  <li>Trình soạn thảo văn bản.</li>
  <li>Một thư mục lưu mã nguồn.</li>
</ul>
```

Nhưng trình tự thực hiện bài học cần `<ol>`:

```html
<h2>Các bước thực hành</h2>
<ol>
  <li>Tạo thư mục dự án.</li>
  <li>Tạo tệp index.html trong thư mục đó.</li>
  <li>Viết HTML và lưu tệp.</li>
  <li>Mở index.html bằng trình duyệt.</li>
</ol>
```

Các thuật ngữ và giải thích nên dùng `<dl>`:

```html
<h2>Thuật ngữ</h2>
<dl>
  <dt>ol</dt>
  <dd>Danh sách có thứ tự.</dd>
  <dt>li</dt>
  <dd>Một mục danh sách.</dd>
</dl>
```

Không chọn loại danh sách chỉ dựa trên hình thức chấm tròn hay con số. Hình thức có thể thay đổi bằng CSS; **loại phần tử quyết định ngữ nghĩa ban đầu của nội dung**.

## 3. Cấu trúc đúng của `<ol>`

Một danh sách cơ bản có dạng:

```html
<ol>
  <li>Mục thứ nhất</li>
  <li>Mục thứ hai</li>
  <li>Mục thứ ba</li>
</ol>
```

`<ol>` có thể nằm trong `<main>`, `<article>`, `<section>` hoặc các vùng nội dung phù hợp khác. Mỗi `<li>` có thể chứa văn bản, liên kết, đoạn văn, ảnh, mã ví dụ và cả danh sách con.

Các phần tử `<li>` phải là **con trực tiếp** của `<ol>` để được tính là các mục của danh sách. Phần tử hỗ trợ tạo mẫu `<script>` hoặc `<template>` cũng có thể xuất hiện tại những vị trí được HTML cho phép, nhưng chúng không thay cho `<li>`.

Cách viết sai ý định:

```html
<!-- Sai cấu trúc: p không phải mục của ol -->
<ol>
  <p>Bước 1: Tạo tệp.</p>
  <p>Bước 2: Mở trình duyệt.</p>
</ol>
```

Cách viết đúng:

```html
<ol>
  <li>
    <p>Tạo tệp HTML.</p>
  </li>
  <li>
    <p>Mở tệp bằng trình duyệt.</p>
  </li>
</ol>
```

Đối với nội dung ngắn, không bắt buộc phải bọc `<p>` bên trong từng `<li>`. Đối với mục dài có nhiều đoạn, bạn có thể dùng `<p>` hoặc heading bên trong `<li>` để phân chia nội dung rõ ràng.

### Ví dụ một trang HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quy trình tạo trang HTML | Học Web</title>
</head>
<body>
  <main>
    <h1>Quy trình tạo trang HTML đầu tiên</h1>
    <p>Thực hiện lần lượt các bước sau:</p>

    <ol>
      <li>Tạo tệp tên index.html.</li>
      <li>Thêm các phần tử html, head và body.</li>
      <li>Lưu tệp với mã hóa UTF-8.</li>
      <li>Mở tệp để kiểm tra nội dung trong trình duyệt.</li>
    </ol>
  </main>
</body>
</html>
```

Ở đây, heading cung cấp ngữ cảnh cho toàn bộ danh sách; từng mục có thể được hiểu riêng; trình duyệt vẫn hiển thị quy trình nếu không có JavaScript hoặc stylesheet.

## 4. `<ol>` cho quy trình và hướng dẫn từng bước

Quy trình thường có ba đặc điểm: mỗi bước là một hành động, thứ tự thực hiện có lý do và kết quả của bước trước có thể là đầu vào của bước sau.

Ví dụ một quy trình gửi biểu mẫu liên hệ:

```html
<section aria-labelledby="quy-trinh">
  <h2 id="quy-trinh">Cách gửi yêu cầu hỗ trợ</h2>
  <ol>
    <li>Điền họ tên và địa chỉ email vào biểu mẫu.</li>
    <li>Nhập nội dung câu hỏi.</li>
    <li>Kiểm tra lại thông tin.</li>
    <li>Nhấn nút Gửi yêu cầu.</li>
  </ol>
</section>
```

Không nên tự gõ “1.”, “2.”, “3.” vào đầu mỗi mục:

```html
<!-- Không nên: số là văn bản thủ công và bị lặp với marker tự động -->
<ol>
  <li>1. Điền email.</li>
  <li>2. Nhập câu hỏi.</li>
</ol>
```

Vì `<ol>` đã cung cấp cách đánh số, văn bản trong `<li>` chỉ cần trình bày nội dung mục. Đánh số thủ công khiến thứ tự dễ bị sai khi thêm, xóa hoặc di chuyển một bước.

### Mục có nhiều đoạn mô tả

Mỗi bước có thể chứa hành động chính, lời giải thích và ví dụ:

```html
<ol>
  <li>
    <h3>Chuẩn bị tệp</h3>
    <p>Tạo tệp index.html trong thư mục dự án.</p>
    <p>Đặt tệp ở nơi bạn có quyền chỉnh sửa.</p>
  </li>
  <li>
    <h3>Viết mã HTML</h3>
    <p>Thêm doctype, html, head và body.</p>
  </li>
  <li>
    <h3>Kiểm tra</h3>
    <p>Mở tệp bằng trình duyệt và xem kết quả.</p>
  </li>
</ol>
```

Đối với trang hướng dẫn dài, các heading giúp người dùng quét nội dung; `<ol>` diễn đạt quan hệ thứ tự giữa các phần. Không cần biến cả quy trình thành một hình ảnh vì hình ảnh không truyền đạt được cấu trúc danh sách cho mọi người dùng.

### Bước tùy chọn hoặc quy trình có nhánh

Một quy trình có thể có bước tùy chọn:

```html
<ol>
  <li>Tạo tệp HTML.</li>
  <li>
    Nếu cần, thêm một ảnh minh họa có thuộc tính alt mô tả phù hợp.
  </li>
  <li>Kiểm tra nội dung trên trình duyệt.</li>
</ol>
```

Hãy ghi rõ tính tùy chọn bằng văn bản. Nếu quy trình rẽ nhiều nhánh độc lập, có thể tách thành những nhóm bước riêng với heading và các `<ol>` tương ứng; không cố nhét mọi nhánh vào một dãy số liên tục gây hiểu nhầm rằng tất cả đều bắt buộc.

## 5. Danh sách xếp hạng và ý nghĩa của vị trí

Bảng xếp hạng là trường hợp mà thứ tự **chính là một phần của dữ liệu**. Vị trí đầu thường có ý nghĩa cao hơn vị trí sau nếu cách xếp hạng được công bố theo thứ tự giảm dần.

Ví dụ bảng xếp hạng những chủ đề được người học quan tâm trong một khảo sát giả định:

```html
<section aria-labelledby="xep-hang">
  <h2 id="xep-hang">Ba chủ đề được quan tâm nhất</h2>
  <p>Thứ hạng minh họa từ cuộc khảo sát lớp học.</p>
  <ol>
    <li>HTML ngữ nghĩa — 42 lượt chọn.</li>
    <li>Biểu mẫu HTML — 35 lượt chọn.</li>
    <li>Bảng trong HTML — 27 lượt chọn.</li>
  </ol>
</section>
```

Danh sách không chỉ cần số thứ tự: phần mô tả **phải nói rõ đang xếp hạng cái gì, theo tiêu chí nào và chiều sắp xếp ra sao**. Nếu không, “vị trí 1” có thể gây hiểu nhầm là tốt nhất, mới nhất hoặc phổ biến nhất.

Với bảng xếp hạng:

- Đặt tiêu đề và tiêu chí gần danh sách.
- Giữ thứ tự mục trong **mã nguồn DOM** khớp với thứ hạng thực.
- Nếu có điểm số hoặc lượt chọn, ghi rõ đơn vị và nguồn/ngữ cảnh dữ liệu khi cần.
- Nếu hai mục đồng hạng, không để cách đánh số tự động ngụ ý sai mức xếp hạng. Có thể dùng `value` để biểu diễn thứ hạng nhảy cóc hoặc giải thích đồng hạng bằng văn bản.

### Ví dụ có đồng hạng

Giả sử hai chủ đề cùng hạng 2, mục tiếp theo ở hạng 4 theo phương pháp xếp hạng cạnh tranh:

```html
<h2>Xếp hạng bài làm mẫu</h2>
<ol>
  <li value="1">Bài A — 95 điểm.</li>
  <li value="2">Bài B — 90 điểm (đồng hạng 2).</li>
  <li value="2">Bài C — 90 điểm (đồng hạng 2).</li>
  <li value="4">Bài D — 80 điểm.</li>
</ol>
```

`value` trên `<li>` ấn định số thứ tự của chính mục đó trong một `<ol>`. Khi có nhiều mục đồng hạng, phải bảo đảm **quy tắc xếp hạng được giải thích rõ**; không phải mọi bảng xếp hạng đều dùng cách nhảy từ 2 lên 4 như trên.

Đối với số liệu cần so sánh theo **nhiều cột**, ví dụ “tên, điểm, lượt đánh giá, thời gian”, một bảng `<table>` có thể biểu diễn quan hệ dữ liệu tốt hơn. `<ol>` phù hợp nhất khi điều chính yếu cần truyền tải là **thứ tự các mục**.

## 6. Danh sách cho các mốc thời gian hoặc dữ liệu có thứ tự

`<ol>` không chỉ dùng cho thao tác. Nó còn phù hợp khi người đọc cần đi theo trình tự thời gian hoặc trình tự câu chuyện.

Ví dụ timeline của một phiên học:

```html
<section aria-labelledby="lich-hoc">
  <h2 id="lich-hoc">Trình tự buổi học</h2>
  <ol>
    <li><time datetime="09:00">09:00</time> — Giới thiệu kiến thức.</li>
    <li><time datetime="09:30">09:30</time> — Thực hành HTML.</li>
    <li><time datetime="10:15">10:15</time> — Thảo luận và sửa lỗi.</li>
  </ol>
</section>
```

Thứ tự mã nguồn ở đây đi từ sớm đến muộn. `<time>` mô tả giá trị thời gian; `<ol>` mô tả thứ tự các mốc. Nếu hiển thị từ mới đến cũ, hãy ghi rõ “mới nhất trước” để người đọc không nhầm chiều sắp xếp.

Đối với nhật ký có hàng trăm bản ghi và nhiều thuộc tính phải lọc hoặc so sánh, có thể cần bảng, danh sách có phân trang hoặc cấu trúc khác. Chọn `<ol>` khi **mục đích đọc chính là theo dõi thứ tự** chứ không phải quan sát một ma trận số liệu.

## 7. Thuộc tính `start`: bắt đầu từ số khác 1

Mặc định, `<ol>` không đảo chiều bắt đầu đếm từ 1. Thuộc tính `start` cho phép chỉ định **giá trị thứ tự của mục đầu tiên**.

Ví dụ phần tiếp theo của quy trình gồm các bước 4–6:

```html
<h2>Phần tiếp: hoàn thiện trang</h2>
<ol start="4">
  <li>Thêm một liên kết sang trang khác.</li>
  <li>Kiểm tra nội dung trên màn hình nhỏ.</li>
  <li>Hoàn tất và lưu lại tệp.</li>
</ol>
```

Kết quả là danh sách được đánh số 4, 5, 6. Trình duyệt vẫn hiểu mỗi `<li>` là một mục danh sách. `start` chỉ đổi giá trị thứ tự bắt đầu, **không biến hai danh sách tách biệt thành một cấu trúc duy nhất trong DOM**.

Một số lưu ý:

- `start` nhận **số nguyên**, chẳng hạn `start="4"` hoặc `start="0"`.
- Không viết `start="4."`, `start="bốn"` hoặc `start="IV"`.
- Khi hiển thị bằng chữ cái hoặc số La Mã, `start` vẫn dùng **giá trị số** tương ứng. Ví dụ `type="A" start="3"` hiển thị mục đầu với ký hiệu C.
- Chỉ dùng số bắt đầu khác 1 khi có ý nghĩa như tiếp nối một danh sách hoặc thể hiện số thứ tự trong dữ liệu.

Việc tách một quy trình thành nhiều `<ol>` có thể hợp lý nếu các phần có heading riêng. Nếu thực chất chỉ là **một danh sách liên tục**, hãy cân nhắc giữ nó trong một `<ol>` để người dùng công nghệ hỗ trợ nhận ra số lượng và vị trí mục trong cùng nhóm.

## 8. Thuộc tính `reversed`: đánh số giảm dần

`reversed` là thuộc tính Boolean. Chỉ cần có mặt thuộc tính này là danh sách được đánh số **giảm dần**:

```html
<ol reversed>
  <li>Bản phát hành mới nhất.</li>
  <li>Bản phát hành trước đó.</li>
  <li>Bản phát hành cũ hơn.</li>
</ol>
```

Nếu không chỉ định `start`, trình duyệt thông thường bắt đầu từ **số phần tử `li` trong danh sách**. Với ba mục ở ví dụ trên, marker hiển thị lần lượt là 3, 2, 1.

Nếu muốn bắt đầu từ một con số cụ thể:

```html
<ol reversed start="10">
  <li>Vị trí 10.</li>
  <li>Vị trí 9.</li>
  <li>Vị trí 8.</li>
</ol>
```

Kết quả được đánh số 10, 9, 8.

**`reversed` chỉ đổi hướng đánh số, không đảo vị trí phần tử trong DOM.** Trình duyệt và công nghệ hỗ trợ vẫn đi theo thứ tự các `<li>` xuất hiện trong mã nguồn. Vì vậy, nếu cần hiển thị các sự kiện từ mới đến cũ, hãy **sắp xếp chính các mục** theo thứ tự từ mới đến cũ, rồi mới chọn cách đánh số phù hợp. Đừng kỳ vọng thêm `reversed` sẽ đổi thứ tự dữ liệu.

Một lỗi cú pháp đáng tránh:

```html
<!-- Sai kỳ vọng: Boolean attribute vẫn được coi là có mặt -->
<ol reversed="false">
  <li>Mục A</li>
  <li>Mục B</li>
</ol>

<!-- Muốn số tăng dần: bỏ hẳn reversed -->
<ol>
  <li>Mục A</li>
  <li>Mục B</li>
</ol>
```

Với thuộc tính Boolean, chuỗi `"false"` không tắt hành vi.

## 9. Thuộc tính `type`: kiểu ký hiệu thứ tự

`type` trên `<ol>` đổi kiểu marker được trình duyệt dùng để biểu thị thứ tự:

| Giá trị | Kiểu marker | Ví dụ các mục đầu |
| --- | --- | --- |
| `1` | Số thập phân | 1, 2, 3 |
| `a` | Chữ cái Latin thường | a, b, c |
| `A` | Chữ cái Latin hoa | A, B, C |
| `i` | Số La Mã thường | i, ii, iii |
| `I` | Số La Mã hoa | I, II, III |

Ví dụ đề cương có các phần chính đánh số La Mã:

```html
<h2>Nội dung đề cương</h2>
<ol type="I">
  <li>Giới thiệu.</li>
  <li>Kiến thức nền.</li>
  <li>Thực hành.</li>
</ol>
```

`type` thay đổi **cách biểu diễn số thứ tự**, không thay đổi số lượng mục, nội dung mục hay thứ tự DOM. Giá trị `start` và `value` vẫn là số nguyên khi kết hợp với `type`.

CSS cũng có thể điều khiển marker, ví dụ:

```css
ol.de-cuong {
  list-style-type: upper-roman;
}
```

```html
<ol class="de-cuong">
  <li>Giới thiệu.</li>
  <li>Thực hành.</li>
</ol>
```

Nên ưu tiên **CSS khi mục tiêu chỉ là thiết kế cách hiển thị**. Nếu ký hiệu chữ cái hoặc số La Mã là một phần của **hệ thống tham chiếu nội dung** (ví dụ các mục I, II, III của một văn bản), `type` có thể ghi lại chủ đích ngay trong HTML. Dù chọn cách nào, không dùng định dạng marker để che đi thứ tự thật.

## 10. Thuộc tính `value` của `<li>`: đặt số cho từng mục

`value` là thuộc tính trên `<li>` trong danh sách có thứ tự, dùng để đặt **giá trị thứ tự riêng cho mục đó**. Các mục phía sau tiếp tục đếm từ giá trị đã đặt, trừ khi có `value` mới.

Ví dụ một danh sách các mục được trích từ quy trình dài hơn:

```html
<ol>
  <li value="3">Kiểm tra mã HTML.</li>
  <li>Sửa lỗi trong bảng Console.</li>
  <li value="7">Gửi bài để nhận phản hồi.</li>
</ol>
```

Marker lần lượt là 3, 4, 7.

So sánh công dụng:

| Thuộc tính | Đặt trên | Tác dụng |
| --- | --- | --- |
| `start="5"` | `<ol>` | Đặt giá trị thứ tự **của mục đầu**. |
| `reversed` | `<ol>` | Đổi hướng đánh số tự động sang **giảm dần**. |
| `type="A"` | `<ol>` | Đổi **kiểu ký hiệu** của số thứ tự. |
| `value="8"` | `<li>` trong `<ol>` | Đặt giá trị thứ tự **tại một mục cụ thể**. |

Đừng dùng `value` trên mọi mục chỉ vì muốn lặp lại số thứ tự đang có sẵn. Càng nhiều giá trị thủ công, danh sách càng dễ lỗi khi thêm, xóa hoặc tái sắp xếp dữ liệu.

## 11. Danh sách lồng nhau: bước lớn và bước nhỏ

Một quy trình có thể gồm bước chính và các thao tác con. Khi đó, đặt **danh sách con bên trong chính `<li>` mà nó mô tả**.

```html
<h2>Quy trình tạo và kiểm tra tệp HTML</h2>
<ol>
  <li>
    Chuẩn bị thư mục:
    <ol type="a">
      <li>Tạo thư mục dự án.</li>
      <li>Đặt tên thư mục dễ hiểu.</li>
    </ol>
  </li>
  <li>
    Viết trang:
    <ol type="a">
      <li>Thêm doctype.</li>
      <li>Thêm html, head và body.</li>
      <li>Thêm nội dung có ý nghĩa trong body.</li>
    </ol>
  </li>
  <li>Mở trang trong trình duyệt.</li>
</ol>
```

Cấu trúc này tạo một `<ol>` cấp chính có ba mục. Mỗi danh sách con là thành phần nằm trong mục cấp chính tương ứng, nên trình đọc màn hình có thể nhận biết sự phân cấp danh sách.

Sai cấu trúc thường gặp:

```html
<!-- Sai ý định: ol con không nằm trong li cha -->
<ol>
  <li>Chuẩn bị thư mục.</li>
  <ol>
    <li>Tạo thư mục dự án.</li>
  </ol>
  <li>Viết trang.</li>
</ol>
```

Cách sửa là chuyển `<ol>` con vào bên trong `<li>` “Chuẩn bị thư mục”.

Không phải mọi bước có hai hành động đều cần danh sách con. Nếu phần mô tả chỉ là một câu ngắn, viết trực tiếp trong `<li>` sẽ dễ đọc hơn; lồng danh sách khi cần **phân cấp có ý nghĩa**.

## 12. `<ol>` và khả năng tiếp cận

Danh sách có thứ tự đúng ngữ nghĩa giúp công nghệ hỗ trợ nhận ra **đây là một danh sách** và có các mục liên quan. Nhiều trình đọc màn hình có thể thông báo danh sách và số lượng mục, nhưng cách chúng đọc từng marker, thuộc tính `start` hoặc `reversed` có thể khác nhau tùy hệ thống.

Để tài liệu dễ tiếp cận:

1. **Dùng thẻ thật**: `<ol>` và `<li>` thay cho các dòng văn bản bắt đầu bằng “1.”, “2.”.
2. **Thứ tự DOM đúng với thứ tự người đọc cần theo**. Đừng dùng CSS `order` hoặc `flex-direction: row-reverse` để tạo thứ tự thị giác khác với thứ tự đọc bàn phím và công nghệ hỗ trợ.
3. **Đặt heading hoặc lời dẫn trước danh sách**. Những câu như “Thực hiện theo trình tự sau” làm rõ vì sao thứ tự quan trọng.
4. **Viết nội dung mục có thể hiểu riêng**. Nếu một mục là liên kết, tên liên kết cần mô tả đích, tránh nhiều mục cùng tên “Xem thêm”.
5. **Giữ marker đủ dễ nhận thấy**. Nếu thiết kế xóa marker bằng `list-style: none`, người dùng thị giác có thể không còn phân biệt được các bước; ở một số tổ hợp trình duyệt và trình đọc màn hình, việc xóa kiểu marker cũng có thể ảnh hưởng cách nhận diện danh sách.
6. **Giữ cấu trúc khi thiếu CSS/JavaScript**. Danh sách HTML thuần vẫn có thể đọc, sao chép và tương tác với liên kết.

Ví dụ quy trình có đường dẫn rõ ràng:

```html
<h2>Lộ trình học HTML</h2>
<ol>
  <li><a href="/html/cau-truc/">Tìm hiểu cấu trúc tài liệu</a></li>
  <li><a href="/html/lien-ket/">Tạo liên kết trong HTML</a></li>
  <li><a href="/html/bieu-mau/">Tạo biểu mẫu HTML</a></li>
</ol>
```

Các liên kết hoạt động theo cách điều hướng chuẩn mà không cần JavaScript. Người dùng nhìn hoặc nghe tên từng bài đều có thể biết đích của liên kết.

### Trạng thái bước hiện tại

Với một giao diện quy trình nhiều bước, có thể đánh dấu bước hiện tại bằng `aria-current="step"` khi phù hợp:

```html
<h2>Các bước đăng ký</h2>
<ol>
  <li>Thông tin cá nhân</li>
  <li aria-current="step">Xác nhận email (đang thực hiện)</li>
  <li>Hoàn tất</li>
</ol>
```

`aria-current="step"` cho biết mục đang đại diện cho bước hiện tại; dòng chữ “đang thực hiện” giúp người dùng không dựa hoàn toàn vào ARIA hoặc màu sắc. Chỉ nên có **một bước hiện tại trong một chuỗi quy trình** tại một thời điểm.

`<ol>` không tự theo dõi trạng thái hoàn thành và cũng không xác thực quy trình. Nếu giao diện cần chuyển bước bằng JavaScript, logic ứng dụng phải duy trì thông tin trạng thái và cập nhật nội dung tương ứng.

## 13. Tạo kiểu cho marker bằng CSS

Trình duyệt có kiểu mặc định cho `<ol>`. CSS có thể điều chỉnh khoảng cách, cỡ chữ và kiểu marker mà không thay đổi HTML:

```html
<ol class="cac-buoc">
  <li>Chuẩn bị.</li>
  <li>Thực hiện.</li>
  <li>Kiểm tra.</li>
</ol>
```

```css
.cac-buoc {
  padding-inline-start: 1.75rem;
}

.cac-buoc li {
  margin-block: 0.5rem;
}

.cac-buoc li::marker {
  font-weight: 700;
}
```

`::marker` cho phép tạo kiểu một số thuộc tính được hỗ trợ của dấu số hoặc dấu đầu dòng. Việc thay đổi màu sắc/cỡ chữ không cần thay `<ol>` bằng các `<div>`.

Hãy lưu ý:

- Không dựa vào màu hoặc vị trí marker để truyền tải ý nghĩa “đã hoàn thành” hay “đang thực hiện”; thêm văn bản hoặc trạng thái có ngữ nghĩa.
- Không đưa một danh sách sang thứ tự thị giác khác bằng CSS rồi giữ thứ tự mã nguồn cũ, nếu điều đó khiến người dùng bàn phím hoặc trình đọc màn hình theo dõi sai trình tự.
- Nếu định dạng danh sách bị quá hẹp trên điện thoại, cho phép văn bản mục xuống dòng tự nhiên và giữ marker dễ thấy.
- CSS không làm thay đổi cách `start`, `value` và `reversed` quy định giá trị thứ tự trong cấu trúc HTML.

## 14. Danh sách cập nhật bằng JavaScript và DOM

Danh sách có thể được tạo từ dữ liệu động. Khi đó, hãy tạo phần tử `li` thực để giữ cấu trúc và dùng `textContent` cho dữ liệu dạng văn bản:

```html
<h2>Các bước kiểm tra</h2>
<ol id="buoc-kiem-tra">
  <li>Kiểm tra cấu trúc HTML.</li>
</ol>

<script>
  const danhSach = document.querySelector("#buoc-kiem-tra");
  const mucMoi = document.createElement("li");
  mucMoi.textContent = "Kiểm tra liên kết và ảnh.";
  danhSach.append(mucMoi);
</script>
```

Khi script chạy, DOM chứa hai phần tử `li`; trình duyệt đánh số theo cấu trúc danh sách. Nếu script không chạy, bước đầu tiên vẫn được hiển thị vì đã nằm trong HTML ban đầu.

Khi trang có dữ liệu từ API hoặc người dùng nhập:

- Dùng `textContent` hoặc API tạo nút thay vì đưa thẳng chuỗi không đáng tin vào `innerHTML`.
- Nếu xếp hạng thay đổi, **sắp xếp lại thứ tự các phần tử trong DOM** cho đúng dữ liệu, rồi để `<ol>` đánh số theo thứ tự mới.
- Nếu cần hiển thị điểm hoặc vị trí riêng, kiểm tra rằng marker và văn bản không mâu thuẫn.
- Với nội dung thiết yếu, cân nhắc tạo HTML ban đầu đủ dùng khi script lỗi hoặc tải chậm.

Ví dụ `querySelectorAll("ol > li")` có thể tìm các mục con trực tiếp của một danh sách, nhưng trong trang thực tế có nhiều `<ol>`, nên chọn chính xác phần tử theo `id` hoặc vùng chứa để tránh đếm nhầm các danh sách khác.

## 15. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Viết `1. Bước A`, `2. Bước B` trong các `<p>` riêng | Chỉ là văn bản đánh số, không có ngữ nghĩa danh sách. | Dùng `<ol>` và `<li>`. |
| Dùng `<ol>` cho những mục hoàn toàn không cần thứ tự | Ngụ ý thứ tự có ý nghĩa dù nội dung không yêu cầu. | Dùng `<ul>` nếu chỉ liệt kê các mục cùng nhóm. |
| Đặt `<p>` làm con trực tiếp của `<ol>` | Cấu trúc không đúng ngữ nghĩa danh sách. | Đặt `<p>` trong `<li>`. |
| Viết số “1.” bên trong `<li>` | Dễ hiện hai số hoặc sai khi thay đổi thứ tự. | Để trình duyệt tự tạo marker. |
| Đặt danh sách con sau `</li>` của mục cha | Phân cấp danh sách sai. | Lồng `<ol>` con vào trong `<li>` cha. |
| Cho rằng `reversed` đảo DOM | Người dùng đọc tuần tự vẫn gặp thứ tự cũ. | Sắp xếp dữ liệu và DOM thật sự đúng thứ tự mong muốn. |
| Viết `reversed="false"` để tắt | Thuộc tính Boolean vẫn có hiệu lực. | Bỏ hẳn `reversed`. |
| Dùng `start="A"` | `start` yêu cầu số nguyên. | Dùng `type="A" start="1"`. |
| Xóa marker bằng CSS mà không có dấu hiệu thay thế | Mất tín hiệu thị giác về thứ tự các bước. | Giữ marker, hoặc cung cấp chỉ báo đủ rõ và kiểm tra tiếp cận. |
| Dùng CSS `order` để đảo thứ hạng nhưng giữ thứ tự DOM | Thứ tự nhìn và thứ tự đọc khác nhau. | Đổi thứ tự mục trong DOM cho trùng dữ liệu. |

## 16. Thực hành: chọn đúng cấu trúc và thứ tự

Giả sử bạn đang xây dựng trang hướng dẫn HTML có ba khu vực độc lập.

**Bài A — Quy trình:** Người học phải lần lượt tạo tệp `index.html`, thêm cấu trúc HTML, lưu bằng UTF-8 và mở trong trình duyệt. Hãy viết heading và `<ol>` thể hiện bốn bước theo thứ tự.

**Bài B — Chuẩn bị:** Người học cần trình duyệt, trình soạn thảo và thư mục dự án. Thứ tự chuẩn bị không quan trọng. Chọn loại danh sách và giải thích lý do.

**Bài C — Thứ hạng:** Một bảng xếp hạng giả định công bố ba bài A (95 điểm), B (90 điểm), C (85 điểm). Hãy biểu diễn từ cao xuống thấp bằng HTML có ngữ nghĩa; không gõ số thứ tự bằng tay trong văn bản.

**Bài D — Tiếp nối:** Sau khi hoàn thành phần 1 đến 3, tài liệu chuyển sang phần thứ hai và cần đánh số bước 4, 5, 6. Hãy viết `<ol>` với thuộc tính thích hợp.

**Bài E — Phân cấp:** Bước 2 “Kiểm tra trang” cần các thao tác con (a) kiểm tra heading, (b) kiểm tra liên kết. Hãy đặt danh sách con đúng trong `<li>` của bước 2.

**Bài F — Dự đoán:** Marker của ba mục dưới đây sẽ là gì? Thuộc tính `reversed` có tự đảo thứ tự ba chuỗi văn bản không?

```html
<ol reversed start="8">
  <li>Bản C</li>
  <li value="5">Bản B</li>
  <li>Bản A</li>
</ol>
```

Hãy thử hoàn thành cả sáu bài trước khi xem phần tự đối chiếu.

### Đáp án tự đối chiếu

**Bài A:**

```html
<h2>Quy trình tạo trang HTML</h2>
<ol>
  <li>Tạo tệp index.html.</li>
  <li>Thêm cấu trúc HTML.</li>
  <li>Lưu tệp bằng UTF-8.</li>
  <li>Mở tệp bằng trình duyệt để kiểm tra.</li>
</ol>
```

**Bài B:** Dùng `<ul>` vì các vật dụng có thể chuẩn bị theo bất kỳ thứ tự nào:

```html
<ul>
  <li>Trình duyệt web.</li>
  <li>Trình soạn thảo văn bản.</li>
  <li>Thư mục dự án.</li>
</ul>
```

**Bài C:**

```html
<h2>Bảng xếp hạng bài làm</h2>
<p>Xếp theo điểm giảm dần trong ví dụ giả định.</p>
<ol>
  <li>Bài A — 95 điểm.</li>
  <li>Bài B — 90 điểm.</li>
  <li>Bài C — 85 điểm.</li>
</ol>
```

**Bài D:**

```html
<h2>Các bước tiếp theo</h2>
<ol start="4">
  <li>Thêm liên kết.</li>
  <li>Kiểm tra trên điện thoại.</li>
  <li>Hoàn tất.</li>
</ol>
```

**Bài E:**

```html
<ol>
  <li>Tạo tệp HTML.</li>
  <li>
    Kiểm tra trang:
    <ol type="a">
      <li>Kiểm tra heading.</li>
      <li>Kiểm tra liên kết.</li>
    </ol>
  </li>
  <li>Hoàn tất bài thực hành.</li>
</ol>
```

**Bài F:** Marker lần lượt là **8, 5, 4**. Mục đầu bắt đầu từ 8; mục thứ hai đặt lại thành 5 bằng `value`; mục thứ ba tiếp tục giảm còn 4. Thứ tự nội dung trong DOM vẫn là **Bản C → Bản B → Bản A**, vì `reversed` không tự đảo các mục.

## 17. Checklist trước khi hoàn tất tài liệu

- Mục đích của danh sách có thực sự cần **thứ tự** không? Nếu không, `<ul>` hoặc cấu trúc khác có thể hợp lý hơn.
- Mọi mục đã được đặt trong `<li>` là con trực tiếp của `<ol>` chưa?
- Thứ tự xuất hiện trong HTML có đúng quy trình, thứ hạng hoặc trình tự thời gian mà người đọc cần theo không?
- Nếu dùng `start`, `value`, `reversed` hoặc `type`, các giá trị đã đúng với quy tắc đánh số thực tế chưa?
- Danh sách con đã nằm trong `<li>` cha và chỉ dùng khi cần phân cấp chưa?
- Heading, mô tả tiêu chí xếp hạng và nhãn liên kết có đủ rõ ràng cho người sử dụng công nghệ hỗ trợ không?
- Nếu CSS hoặc JavaScript lỗi, nội dung vẫn đọc được theo thứ tự đúng và các liên kết HTML còn hoạt động chứ?
- Với danh sách động, thứ tự DOM có khớp với thứ tự thị giác, thứ hạng và dữ liệu thực tế không?
- Bạn đã mở trang trong trình duyệt, kiểm tra marker, số lượng mục, danh sách lồng nhau và thay đổi khi thu nhỏ cửa sổ chưa?

**Ghi nhớ:** `<ol>` diễn đạt **một dãy mục có thứ tự mang ý nghĩa**, còn `<li>` xác định từng mục trong dãy. Dùng `start` để bắt đầu ở số khác 1, `reversed` để đánh số giảm dần, `type` để chọn kiểu ký hiệu và `value` để đặt lại giá trị tại một mục. Hãy giữ thứ tự dữ liệu trong chính HTML và dùng CSS cho trình bày để quy trình, xếp hạng và các mốc thời gian dễ hiểu cả khi trang tải chậm hoặc thiếu tài nguyên.
