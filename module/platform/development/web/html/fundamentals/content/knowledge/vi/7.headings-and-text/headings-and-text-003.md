# `strong`, `em` và phân biệt mức độ quan trọng với sự nhấn mạnh

Trong chương **Tiêu đề và văn bản** của học phần **WEB_HTML**, chúng ta học cách biểu đạt **ý nghĩa của nội dung** bằng HTML trước khi quyết định nội dung ấy trông như thế nào bằng CSS. Hai phần tử rất dễ bị nhầm lẫn là `<strong>` và `<em>`: trình duyệt thường hiển thị phần tử thứ nhất bằng **chữ đậm**, phần tử thứ hai bằng *chữ nghiêng*, nhưng kiểu chữ chỉ là cách trình bày mặc định.

Về ngữ nghĩa, **`<strong>` biểu thị mức độ quan trọng, nghiêm trọng hoặc khẩn cấp** của nội dung; còn **`<em>` biểu thị sự nhấn giọng** (*stress emphasis*) đối với một phần câu. Sự khác biệt này quan trọng khi viết hướng dẫn, cảnh báo, tài liệu kỹ thuật, thông báo trong biểu mẫu và nội dung dễ tiếp cận.

Sau bài học, bạn có thể:

- Chọn đúng `strong` khi nội dung cần được coi trọng và `em` khi muốn nhấn giọng một từ hoặc cụm từ.
- Phân biệt ngữ nghĩa HTML với kiểu chữ đậm/nghiêng mà CSS tạo ra.
- So sánh `strong` và `em` với `b`, `i`, `mark`, `span` và phần tử tiêu đề.
- Sử dụng hai phần tử trong cấu trúc HTML hợp lệ, có ý nghĩa ngay cả khi CSS hoặc JavaScript chưa tải.
- Kiểm tra nội dung nhấn mạnh bằng ngữ cảnh, không chỉ bằng việc nhìn màu sắc hoặc độ đậm của chữ.

## 1. Vì sao chữ đậm hoặc chữ nghiêng chưa nói lên ý nghĩa?

Đọc hai câu:

1. **Cảnh báo: Không được ngắt nguồn khi đang cập nhật.**
2. Tôi *không* nói rằng phải xóa dữ liệu.

Ở câu thứ nhất, tác giả muốn nhấn vào **mức độ nghiêm trọng của thông báo**. Ở câu thứ hai, người đọc cần nhấn giọng vào từ “không” để hiểu đúng sự phủ định; việc dời trọng âm sang từ khác có thể làm thông điệp thay đổi.

HTML có cách biểu đạt riêng cho hai mục đích:

```html
<p>
  <strong>Cảnh báo: Không được ngắt nguồn khi đang cập nhật.</strong>
</p>

<p>
  Tôi <em>không</em> nói rằng phải xóa dữ liệu.
</p>
```

Để chọn thẻ, hãy hỏi **“Tại sao đoạn này cần được làm nổi bật?”**, rồi đối chiếu:

| Câu hỏi | Chọn | Ý nghĩa |
| --- | --- | --- |
| Nếu bỏ cách làm nổi bật, người đọc có thể bỏ qua một cảnh báo, điều kiện quan trọng hay thông tin khẩn cấp? | `<strong>` | Tăng mức độ quan trọng, nghiêm trọng hoặc khẩn cấp của nội dung. |
| Có một từ/cụm từ cần được nhấn giọng để diễn đạt đúng điều tác giả muốn nói? | `<em>` | Thể hiện trọng âm trong lời nói hoặc trong cách đọc câu. |
| Chỉ muốn chữ trông đậm/nghiêng để tạo phong cách thiết kế? | CSS hoặc phần tử có ngữ nghĩa thích hợp khác | Độ đậm/nghiêng trực quan không mặc nhiên là mức độ quan trọng hay sự nhấn giọng. |

Hai phần tử đều thuộc nhóm **phrasing content** (nội dung ở cấp cụm từ) và thường được đặt bên trong `<p>`, `<li>`, `<h2>` hoặc phần tử văn bản phù hợp. Chúng không phải phần tử tạo đoạn văn mới, không tự trở thành tiêu đề, liên kết hay nút bấm.

## 2. `<strong>`: mức độ quan trọng, nghiêm trọng và khẩn cấp

Phần tử `<strong>` biểu đạt mức độ quan trọng, tính nghiêm trọng hoặc tính khẩn cấp lớn hơn so với nội dung xung quanh. Nó phù hợp với các thông báo cần được chú ý khi thực hiện một thao tác có hệ quả.

### Ví dụ 1: Cảnh báo trong hướng dẫn

```html
<section aria-labelledby="huong-dan">
  <h2 id="huong-dan">Cập nhật hệ thống</h2>
  <p>
    <strong>Cảnh báo:</strong>
    Không tắt thiết bị trong quá trình cập nhật.
  </p>
  <p>
    Bạn có thể tiếp tục sử dụng thiết bị sau khi quá trình hoàn tất.
  </p>
</section>
```

Ở đây, chữ **Cảnh báo:** thể hiện mức độ nghiêm trọng của thông tin đứng sau. Nếu cả câu đều là lời cảnh báo quan trọng, có thể đặt `strong` quanh toàn bộ câu. Điều cần giữ nguyên là **ý nghĩa cảnh báo**, không phải việc chữ phải đậm ở mọi trình duyệt.

### Ví dụ 2: Thời hạn quan trọng

```html
<p>
  Hạn gửi hồ sơ:
  <strong>17:00 ngày 25/12</strong>.
  Hồ sơ gửi sau thời hạn này sẽ không được xét.
</p>
```

Phần thời hạn được đánh dấu `strong` vì người đọc cần đặc biệt lưu ý. Nếu thời gian là dữ liệu cần máy đọc có cấu trúc, có thể kết hợp với phần tử `<time>`:

```html
<p>
  Hạn gửi hồ sơ:
  <strong>
    <time datetime="2026-12-25T17:00:00+07:00">17:00 ngày 25/12/2026</time>
  </strong>.
</p>
```

`strong` diễn đạt **tầm quan trọng**, trong khi `time` diễn đạt **giá trị ngày/giờ có cấu trúc**; chúng không thay thế nhau. Thời điểm trong ví dụ chỉ nhằm minh họa cú pháp, không phải thời hạn của một sự kiện thực tế.

### Ví dụ 3: Điều kiện phải tuân thủ trong biểu mẫu

```html
<form action="/nop-ho-so" method="post">
  <p id="luu-y">
    <strong>Quan trọng:</strong>
    Không gửi mật khẩu qua biểu mẫu này.
  </p>
  <label for="noi-dung">Nội dung liên hệ</label>
  <textarea id="noi-dung" name="noi-dung"
            aria-describedby="luu-y" required></textarea>
  <button type="submit">Gửi</button>
</form>
```

`aria-describedby` giúp liên kết lời lưu ý với trường nhập, còn `strong` biểu đạt tính quan trọng của từ “Quan trọng:”. Cả hai nhiệm vụ khác nhau. Địa chỉ `/nop-ho-so` là đường dẫn minh họa; muốn gửi dữ liệu thật, ứng dụng phải có chức năng tiếp nhận phù hợp.

### Khi không nên dùng `strong`

Đừng dùng `strong` để làm mọi đoạn văn hoặc mọi tên mục “trông đậm hơn”. Ví dụ, một tiêu đề phần cần `<h2>` chứ không phải chỉ một đoạn `<p><strong>...</strong></p>`. Khi mọi thứ đều được đánh dấu quan trọng, người đọc khó nhận ra thông tin nào thực sự cần ưu tiên.

## 3. `<em>`: nhấn giọng để làm rõ thông điệp

Phần tử `<em>` đánh dấu nội dung được nhấn giọng khi đọc. Nó có thể thay đổi điều được khẳng định, phủ định hoặc đối chiếu trong cùng một câu.

So sánh ba phiên bản:

```html
<p><em>Tôi</em> đã gửi báo cáo.</p>
<p>Tôi <em>đã</em> gửi báo cáo.</p>
<p>Tôi đã gửi <em>báo cáo</em>.</p>
```

| Vị trí nhấn giọng | Điều người đọc có thể hiểu |
| --- | --- |
| `<em>Tôi</em>` | Nhấn mạnh **ai** là người gửi, có thể đối chiếu với người khác. |
| `<em>đã</em>` | Nhấn mạnh việc gửi **đã xảy ra**, không còn là dự định. |
| `<em>báo cáo</em>` | Nhấn mạnh **đối tượng được gửi**, có thể đối chiếu với tài liệu khác. |

Đây là ba cách nhấn giọng trong cùng một cấu trúc câu. Không có cách nào mặc nhiên “quan trọng hơn” hai cách còn lại; ý nghĩa tùy ngữ cảnh người viết muốn truyền đạt.

### Ví dụ: Phủ định và sửa hiểu lầm

```html
<p>
  Tôi nói <em>không</em> được xóa tệp này.
</p>
```

Người viết nhấn giọng vào sự phủ định. Nếu dùng `<strong>không</strong>`, người đọc có thể vẫn thấy chữ đậm, nhưng metadata ngữ nghĩa sẽ nói về **tầm quan trọng** thay vì **cách nhấn giọng**. Khi mục đích là mô phỏng trọng âm trong lời nói, `em` phù hợp hơn.

### Ví dụ: Đối chiếu lựa chọn

```html
<p>
  Chọn <em>lưu bản nháp</em>, đừng chọn xóa bản nháp.
</p>
```

Người nói nhấn giọng vào lựa chọn cần thực hiện để sửa một hiểu lầm. Nếu tác giả muốn cảnh báo rằng xóa bản nháp gây mất dữ liệu nghiêm trọng, có thể bổ sung một câu cảnh báo riêng với `strong`.

### Khi không nên dùng `em`

Không nên gắn `em` vào mọi câu trích dẫn, mọi tên thuật ngữ hoặc mọi đoạn cần chữ nghiêng chỉ vì thiết kế yêu cầu. Nếu cần trình bày chữ nghiêng mà không muốn truyền đạt **trọng âm**, hãy dùng cách biểu đạt phù hợp với loại nội dung hoặc áp dụng CSS.

## 4. `strong` và `em` có thể lồng nhau không?

Có. Hai phần tử có thể xuất hiện cùng nhau nếu một cụm từ **vừa có tầm quan trọng đặc biệt, vừa cần nhấn giọng**:

```html
<p>
  <strong>
    Vui lòng <em>không</em> chia sẻ mã xác thực với bất kỳ ai.
  </strong>
</p>
```

Cả câu là một cảnh báo quan trọng; từ “không” được nhấn giọng để làm nổi bật sự phủ định. Hai lớp ngữ nghĩa bổ sung cho nhau.

HTML cũng cho phép lồng nhiều `strong` để thể hiện **mức độ quan trọng tăng dần**:

```html
<p>
  <strong>
    Kiểm tra dữ liệu trước khi tiếp tục.
    <strong>Thao tác xóa là không thể hoàn tác.</strong>
  </strong>
</p>
```

Với `em`, việc lồng cũng có thể thể hiện **mức độ nhấn giọng lớn hơn**. Tuy nhiên, đừng lồng nhiều tầng chỉ nhằm làm chữ ngày càng đậm hoặc nghiêng: kiểu trình bày thực tế còn phụ thuộc CSS, phông chữ và công cụ hỗ trợ.

`strong` không phải từ đồng nghĩa với `em`. Việc lồng `<strong><em>...</em></strong>` là hợp lý **chỉ khi cả hai ý nghĩa đều thực sự cần thiết**.

## 5. Đối chiếu với `b`, `i`, `mark`, `span` và phần tử tiêu đề

Trong HTML hiện đại, nhiều phần tử nội tuyến có mục đích riêng. Nắm được khác biệt giúp tránh biến mọi kiểu chữ thành `strong` hoặc `em`.

| Phần tử | Ngữ nghĩa chính | Ví dụ phù hợp |
| --- | --- | --- |
| `<strong>` | Mức độ quan trọng, nghiêm trọng hoặc khẩn cấp. | Cảnh báo mất dữ liệu; hạn chót quan trọng. |
| `<em>` | Nhấn giọng làm rõ ý muốn nói. | “Tôi <em>không</em> đồng ý.” |
| `<b>` | Thu hút sự chú ý vào một đoạn chữ mà **không** ngụ ý tăng tầm quan trọng hoặc đổi trọng âm. | Từ khóa ở phần tóm tắt, tên sản phẩm trong bài giới thiệu, khi không có thẻ chuyên biệt phù hợp hơn. |
| `<i>` | Một giọng điệu, thuật ngữ hoặc dạng diễn đạt khác với văn xuôi xung quanh. | Thuật ngữ chuyên ngành, tên loài theo cách viết quy ước, một suy nghĩ được phân biệt với lời kể. |
| `<mark>` | Nội dung được đánh dấu hoặc tô sáng vì **liên quan trong ngữ cảnh hiện tại**. | Cụm từ tìm kiếm xuất hiện trong một đoạn trích. |
| `<span>` | Nhóm nội dung nội tuyến **không có ngữ nghĩa đặc biệt**. | Gắn lớp CSS cho một đoạn chữ thuần để điều chỉnh bố cục/màu. |
| `<h1>`…`<h6>` | Tiêu đề theo cấp trong cấu trúc tài liệu. | Tên chương, tiêu đề mục và tiểu mục. |

Ví dụ so sánh:

```html
<article>
  <h2>Hướng dẫn an toàn dữ liệu</h2>

  <p>
    <strong>Quan trọng:</strong> Sao lưu dữ liệu trước khi cập nhật.
  </p>

  <p>
    Hãy sao lưu <em>trước</em> khi cập nhật, không phải sau đó.
  </p>

  <p>
    Từ khóa cần tìm: <b>sao lưu</b>.
  </p>

  <p>
    Trong thuật ngữ tiếng Anh, <i lang="en">backup</i>
    nghĩa là tạo bản sao dự phòng.
  </p>

  <p>
    Kết quả tìm kiếm: “Hãy <mark>sao lưu</mark> dữ liệu”.
  </p>
</article>
```

Giải thích:

- `h2` cho biết đây là **tiêu đề một mục**; không cần `strong` để làm tiêu đề.
- `strong` diễn đạt mức quan trọng của lời lưu ý.
- `em` đặt trọng âm vào **thời điểm** thực hiện hành động.
- `b` làm nổi bật từ khóa mà không khẳng định cảnh báo hay thay đổi trọng âm.
- `i` đánh dấu một thuật ngữ dùng trong ngữ cảnh khác; `lang="en"` xác định ngôn ngữ của từ tiếng Anh.
- `mark` cho biết đoạn chữ phù hợp với **ngữ cảnh tìm kiếm**.

Trong ứng dụng thực tế, hãy ưu tiên phần tử **chuyên biệt hơn** nếu nội dung có loại ngữ nghĩa rõ ràng: ví dụ `<code>` cho mã lệnh, `<dfn>` cho thuật ngữ đang được định nghĩa, `<cite>` cho tên tác phẩm. `b` và `i` có ngữ nghĩa riêng; chúng không hoàn toàn là thẻ “trình bày vô nghĩa”. Còn khi thật sự chỉ muốn thay đổi kiểu chữ, một `span` có CSS là cách diễn đạt trung tính.

## 6. HTML ngữ nghĩa và CSS trình bày là hai nhiệm vụ khác nhau

Trình duyệt thường có stylesheet mặc định gần với:

```css
strong {
  font-weight: bolder;
}

em {
  font-style: italic;
}
```

Đây là **cách trình bày thường gặp**, không phải điều kiện để các phần tử tồn tại hay có ý nghĩa. CSS của trang có thể thay đổi kiểu chữ mà không xóa ngữ nghĩa `strong`/`em`:

```html
<p>
  <strong class="canh-bao">Không chia sẻ mật khẩu.</strong>
</p>
<p>
  Chúng tôi cần kiểm tra <em>đúng tài khoản này</em>.
</p>
```

```css
.canh-bao {
  font-weight: 700;
  color: #8b0000;
}

em {
  font-style: normal;
  text-decoration: underline;
  text-underline-offset: 0.15em;
}
```

Trong ví dụ, `em` không còn nghiêng nữa nhưng vẫn mang ngữ nghĩa nhấn giọng. Nếu xóa toàn bộ CSS tùy chỉnh, văn bản và hai quan hệ ngữ nghĩa vẫn tồn tại.

Ngược lại, đoạn sau chỉ làm chữ đậm:

```html
<p class="nhan-dam">Tên người phụ trách: Mai Trần</p>
```

```css
.nhan-dam {
  font-weight: bold;
}
```

CSS `font-weight` **không biến đoạn văn thành `strong` trong DOM**. Điều đó không sai khi muốn tạo phong cách trình bày đơn thuần. Nhưng nếu câu thực sự là một cảnh báo quan trọng, hãy diễn đạt ngay trong HTML bằng `strong`.

Không dùng `<strong>` thay cho quy tắc CSS để làm toàn bộ giao diện đậm; cũng không dùng `<em>` thay cho `font-style: italic` khi mục tiêu chỉ là thiết kế.

## 7. Ví dụ HTML hoàn chỉnh: nội dung vẫn có nghĩa khi tải chậm

Tài liệu dưới đây thể hiện một hướng dẫn thao tác bằng phần tử có ngữ nghĩa. Bạn có thể lưu thành `index.html` và mở trực tiếp trong trình duyệt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn sao lưu tài liệu</title>
  <style>
    body {
      max-width: 46rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }
    .canh-bao {
      padding: 1rem;
      border-inline-start: 0.3rem solid #a12a18;
      background: #fff4ee;
    }
    strong { font-weight: 700; }
    a:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Sao lưu tài liệu trước khi cập nhật</h1>
    <p>Thực hiện lần lượt các bước để bảo vệ dữ liệu.</p>
  </header>

  <main>
    <section aria-labelledby="truoc-khi-bat-dau">
      <h2 id="truoc-khi-bat-dau">Trước khi bắt đầu</h2>
      <p class="canh-bao">
        <strong>Cảnh báo: Bản cập nhật có thể ghi đè dữ liệu cũ.</strong>
        Hãy kiểm tra bản sao lưu trước khi tiếp tục.
      </p>
      <p>
        Bạn cần hoàn tất sao lưu <em>trước</em> khi bấm nút cập nhật.
      </p>
    </section>

    <section aria-labelledby="cac-buoc">
      <h2 id="cac-buoc">Các bước thực hiện</h2>
      <ol>
        <li>Xuất dữ liệu ra một tệp sao lưu.</li>
        <li>Kiểm tra tệp sao lưu có thể mở được.</li>
        <li>Chỉ bắt đầu cập nhật sau khi kiểm tra thành công.</li>
      </ol>
      <p>
        Xem thêm <a href="#ghi-chu">ghi chú về bản sao lưu</a>.
      </p>
    </section>

    <aside id="ghi-chu" aria-labelledby="tieu-de-ghi-chu">
      <h2 id="tieu-de-ghi-chu">Ghi chú</h2>
      <p>
        <strong>Quan trọng:</strong> Giữ ít nhất một bản sao ở vị trí an toàn.
      </p>
    </aside>
  </main>
</body>
</html>
```

Các điểm cần quan sát:

1. `<h1>` và `<h2>` tạo **cấu trúc tiêu đề** của tài liệu; `strong` và `em` chỉ được dùng trong văn bản khi cần.
2. `<ol>` thể hiện **danh sách có thứ tự**; việc đánh số bằng CSS đơn thuần sẽ không thay thế ngữ nghĩa danh sách.
3. `<strong>` đánh dấu cảnh báo và lưu ý quan trọng; `<em>` cho biết từ “trước” cần được nhấn giọng để tránh hiểu sai trình tự.
4. `<a href="#ghi-chu">` là liên kết HTML có đích thực sự là `id="ghi-chu"`.
5. Nếu bỏ phần `<style>` hoặc CSS tải lỗi, trình duyệt vẫn có thể hiển thị **tiêu đề, đoạn, danh sách, liên kết và nội dung cảnh báo** bằng cách trình bày mặc định.

Với trang sử dụng JavaScript để nâng cao tương tác, cấu trúc và văn bản thiết yếu nên có sẵn trong HTML ban đầu khi có thể. Đừng chỉ đưa toàn bộ cảnh báo vào ảnh hoặc khởi tạo bằng script nếu người dùng cần nhìn thấy nó để thao tác an toàn.

## 8. Khả năng truy cập: ngữ nghĩa có ích nhưng không thay thế lời văn rõ ràng

Các phần tử `strong` và `em` tạo ra thông tin ngữ nghĩa cho tài liệu, nhưng **không thể giả định mọi trình đọc màn hình sẽ luôn đọc chúng bằng giọng mạnh hơn hoặc thông báo tên phần tử**. Cách phát âm phụ thuộc trình duyệt, công nghệ hỗ trợ, giọng đọc và cài đặt người dùng.

Vì vậy, khi nội dung có hậu quả quan trọng, hãy **viết rõ ý nghĩa trong chính câu văn**:

```html
<!-- Rõ nội dung ngay cả khi không có hiệu ứng nhấn giọng -->
<p>
  <strong>Cảnh báo:</strong>
  Xóa tài khoản sẽ xóa dữ liệu đã lưu và không thể hoàn tác.
</p>
```

Một câu chỉ có chữ “Xóa” bôi đậm thường không truyền đạt đầy đủ mức độ nguy hiểm. Việc thêm từ “Cảnh báo” và mô tả hậu quả giúp cả người đọc thông thường lẫn người dùng công nghệ hỗ trợ hiểu đúng.

Những nguyên tắc nên áp dụng:

- Dùng `strong` và `em` đúng ý nghĩa, nhưng **không truyền đạt thông tin quan trọng chỉ qua màu, độ đậm hoặc độ nghiêng**.
- Với hình ảnh chứa chữ cảnh báo, cần có nội dung văn bản tương đương; đừng để thông điệp phụ thuộc vào ảnh tải thành công.
- Đặt cảnh báo cạnh hành động liên quan, hoặc liên kết mô tả đến trường biểu mẫu bằng `aria-describedby` khi thích hợp; ngữ nghĩa `strong` không tự liên kết một cảnh báo với điều khiển.
- Hạn chế đánh dấu quá nhiều đoạn là quan trọng. Người dùng cần một thứ tự thông tin hợp lý và khả năng tìm ra điểm chính.
- Kiểm tra ở màn hình hẹp, khi tăng kích thước chữ, khi dùng bàn phím và khi bật trình đọc màn hình nếu có thể. Phần tử phải vẫn dễ đọc khi CSS tùy chỉnh không tải.

Ngôn ngữ của tài liệu cũng cần đúng: `<html lang="vi">` giúp công nghệ hỗ trợ biết ngôn ngữ chính. Khi lồng một từ hoặc cụm từ khác ngôn ngữ, có thể dùng `lang` trên phần tử chứa; điều này độc lập với việc đoạn chữ có `strong` hay `em` hay không.

### Đừng nhầm trọng âm văn bản với thay đổi âm lượng của trình đọc màn hình

`em` thể hiện **ngữ nghĩa nhấn giọng** trong văn bản HTML. Nó không phải lệnh bảo đảm giọng đọc cao hơn, chậm hơn hoặc lớn hơn. Tương tự, `strong` không tạo cơ chế cảnh báo tự động giống một thông báo động có vai trò thích hợp. Nếu ứng dụng cần thông báo khẩn cấp khi trạng thái thay đổi, phải thiết kế cơ chế thông báo và quản lý focus phù hợp; chỉ thêm `strong` vào một đoạn HTML mới không đủ để bảo đảm người dùng được thông báo.

## 9. Lỗi thường gặp và cách sửa

| Lỗi thường thấy | Vì sao chưa phù hợp | Gợi ý sửa |
| --- | --- | --- |
| Dùng `<strong>` cho mọi tiêu đề mục | Một cụm chữ quan trọng không trở thành tiêu đề theo cấu trúc tài liệu. | Dùng `h1`–`h6` theo cấp tiêu đề phù hợp. |
| Dùng `<em>` chỉ để tạo chữ nghiêng | “Chữ nghiêng” không luôn có nghĩa là nhấn giọng. | Chọn phần tử chuyên biệt hoặc dùng CSS nếu chỉ cần kiểu chữ. |
| Dùng `<b>` cho cảnh báo có hậu quả nghiêm trọng | `b` làm nổi bật bằng cách thu hút sự chú ý, không ngụ ý mức độ nghiêm trọng như `strong`. | Dùng `strong`, đồng thời viết rõ hậu quả trong lời văn. |
| Dùng `<strong>` để phân biệt từ “không” trong câu phủ định thông thường | Có thể làm lệch ý từ trọng âm sang tầm quan trọng. | Dùng `em` khi mục đích là nhấn giọng từ “không”. |
| Gắn `strong` lên toàn bộ trang để chữ đậm hơn | Mất phân cấp mức độ quan trọng, khó xác định nội dung cần chú ý. | Dùng stylesheet cho phong cách chung; chỉ dùng `strong` nơi thực sự cần. |
| Dùng `<em>` bao quanh `<p>` hoặc `<div>` để định dạng cả khối | `em` là phần tử phrasing content, không được chứa các phần tử khối như `p` hoặc `div` theo mô hình nội dung HTML. | Đặt `em` **bên trong** đoạn tại từ/cụm từ cần nhấn. |
| Tạo nút bằng `<strong onclick="...">` | Không có vai trò nút và hành vi bàn phím tự nhiên. | Dùng `<button>` cho hành động; có thể đặt văn bản quan trọng trong nội dung nếu cần. |
| Tin rằng trình đọc màn hình chắc chắn sẽ phát âm `em` khác thường | Cách đọc khác nhau tùy công cụ và thiết lập. | Viết câu rõ nghĩa ngay cả khi không có thay đổi giọng. |

Ví dụ sai cấu trúc:

```html
<!-- Sai mục đích và mô hình nội dung -->
<strong>
  <p>Cảnh báo quan trọng.</p>
</strong>
```

Cách viết phù hợp:

```html
<p>
  <strong>Cảnh báo quan trọng.</strong>
</p>
```

Nếu cần một khối cảnh báo gồm nhiều đoạn, dùng phần tử chứa hợp lệ như `<section>` hoặc `<div>` theo ngữ cảnh, rồi đặt `strong` bên trong đoạn văn thích hợp:

```html
<section aria-labelledby="canh-bao">
  <h2 id="canh-bao">Cảnh báo khi xóa dữ liệu</h2>
  <p><strong>Việc xóa không thể hoàn tác.</strong></p>
  <p>Hãy xuất bản sao dữ liệu trước khi tiếp tục.</p>
</section>
```

## 10. Bài tập tự kiểm tra

### Bài 1: Chọn `strong` hay `em`

Chọn thẻ thích hợp và giải thích:

1. Trong hướng dẫn cài đặt, câu “Không được rút nguồn điện khi đang cập nhật” cần nổi bật vì có thể gây mất dữ liệu.
2. Trong cuộc trao đổi, câu “Tôi đã gửi tệp” muốn nhấn rằng việc gửi **đã** xảy ra, không phải chỉ là dự định.
3. Một tiêu đề mục “Các bước kiểm tra” cần xuất hiện trong cấu trúc tài liệu.
4. Trong danh sách kết quả tìm kiếm, cụm từ trùng với từ khóa được tô sáng cho người đọc dễ nhận ra.

### Bài 2: Tìm và sửa sai ngữ nghĩa

Đoạn HTML sau có hai mục đích khác nhau nhưng đều dùng `strong`:

```html
<p>
  <strong>Chú ý: Tệp đã xóa không thể phục hồi.</strong>
</p>
<p>
  Tôi muốn <strong>đọc</strong> tài liệu, không phải xóa tài liệu.
</p>
```

Hãy giữ cách đánh dấu đúng cho câu cảnh báo và sửa câu thứ hai để nhấn giọng vào động từ “đọc”.

### Bài 3: Đọc trang khi CSS không hoạt động

Một nhóm phát triển muốn người dùng hiểu câu **“Không tiết lộ mã xác thực”** ngay cả khi tệp CSS bị lỗi. Họ đang dùng:

```html
<p class="chu-dam">Không tiết lộ mã xác thực.</p>
```

```css
.chu-dam { font-weight: 700; }
```

Hãy đề xuất HTML tốt hơn, giải thích phần thông tin nào cần nằm trong văn bản và điều gì vẫn giữ nguyên khi CSS không tải.

### Bài 4: Cả hai lớp ngữ nghĩa

Tạo một đoạn hướng dẫn trong đó **cả câu là cảnh báo quan trọng**, còn từ “không” cần được nhấn giọng vì một hiểu lầm thường gặp. Viết HTML hợp lệ và giải thích vì sao có thể dùng cả `strong` lẫn `em`.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **Bài 1:** (1) dùng `strong` vì lời cảnh báo có tính nghiêm trọng; (2) dùng `em` cho “đã” vì đó là trọng âm được diễn đạt; (3) dùng tiêu đề như `h2` hoặc `h3` đúng cấp, không thay bằng `strong`; (4) dùng `mark` vì cụm chữ liên quan đến ngữ cảnh tìm kiếm.
2. **Bài 2:** Giữ `<strong>Chú ý: Tệp đã xóa không thể phục hồi.</strong>`, sửa đoạn sau thành `Tôi muốn <em>đọc</em> tài liệu, không phải xóa tài liệu.`.
3. **Bài 3:** Có thể viết `<p><strong>Cảnh báo: Không tiết lộ mã xác thực.</strong></p>`. Lời cảnh báo và hệ quả cần được diễn đạt rõ trong câu văn thật, không chỉ bằng kiểu chữ. Nếu CSS không tải, các ký tự văn bản và ngữ nghĩa HTML vẫn có sẵn; trình duyệt có thể hiển thị `strong` theo stylesheet mặc định.
4. **Bài 4:** Ví dụ: `<p><strong>Cảnh báo: Tuyệt đối <em>không</em> chia sẻ mã xác thực.</strong></p>`. `strong` đánh dấu cảnh báo, `em` đặt trọng âm vào sự phủ định; hai mục đích bổ sung cho nhau.

</details>

## Ghi nhớ

- **`strong` = mức độ quan trọng, nghiêm trọng hoặc khẩn cấp.**
- **`em` = sự nhấn giọng** vào từ hoặc cụm từ nhằm diễn đạt đúng ý của câu.
- Chữ đậm và chữ nghiêng là **biểu hiện trực quan thường gặp**, không phải định nghĩa của hai phần tử.
- Dùng tiêu đề, đoạn văn, danh sách và điều khiển HTML theo đúng chức năng; đừng dùng `strong`/`em` thay thế chúng.
- Cảnh báo cần có **lời văn rõ nghĩa** để vẫn hiểu được khi CSS, JavaScript hoặc công nghệ hỗ trợ không thể hiện kiểu nhấn giọng.

Viết HTML theo ngữ nghĩa trước, sau đó dùng CSS để điều chỉnh cách trình bày. Nhờ đó, cùng một nội dung vẫn có cấu trúc rõ ràng và dễ tiếp cận trên nhiều thiết bị, kể cả khi quá trình tải tài nguyên không thuận lợi.
