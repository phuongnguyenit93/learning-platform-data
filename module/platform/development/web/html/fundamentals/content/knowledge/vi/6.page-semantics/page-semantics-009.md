# div, span và các trường hợp cần vùng chứa không mang thêm ý nghĩa

Trong HTML, không phải nhóm nội dung nào cũng cần một ý nghĩa mới. Đôi khi ta chỉ muốn đặt hai khu vực cạnh nhau bằng CSS, gắn một lớp để định dạng một cụm chữ hoặc tìm một nút trong DOM để cập nhật giao diện. Khi đó, `div` và `span` là những **vùng chứa chung (generic containers)** phù hợp. Chúng giúp tổ chức mã mà không tuyên bố rằng nội dung bên trong là một bài viết, một danh sách, một vùng điều hướng hay một nút bấm.

Bài học thuộc chương **Ngữ nghĩa trang** của mô-đun **WEB_HTML**. Mục tiêu là sử dụng đúng phần tử HTML theo ý nghĩa của nội dung, rồi mới bổ sung vùng chứa trung tính khi cần. Cách làm này giữ trang dễ đọc, dễ tiếp cận, dễ bảo trì và vẫn sử dụng được khi CSS hoặc JavaScript tải chậm hay thất bại.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

- Giải thích `div` và `span` có tác dụng gì, khác nhau ở mô hình nội dung và cách trình duyệt thường hiển thị mặc định.
- Quyết định lúc nào cần vùng chứa trung tính, lúc nào phải ưu tiên phần tử có ngữ nghĩa như `nav`, `main`, `section`, `article`, `ul`, `button` hoặc `label`.
- Dùng `class`, `id` và `data-*` để phục vụ CSS hoặc JavaScript mà không làm thay đổi ý nghĩa của nội dung.
- Tránh lỗi lồng sai như đặt `div` bên trong `p`, đặt `span` bọc một `section` hoặc đặt `div` trực tiếp trong `ul`.
- Tạo một trang có bố cục linh hoạt và liên kết hoạt động được ngay cả khi không có CSS hay JavaScript.
- Kiểm tra DOM, thứ tự đọc và khả năng dùng bàn phím của giao diện.

## 2. div và span là gì?

### 2.1. div: vùng chứa chung cho nội dung dạng flow

`<div>` là phần tử dùng để nhóm các phần tử hoặc nội dung khi **không có phần tử mang ngữ nghĩa phù hợp hơn**. Nó thuộc nhóm *flow content* và có thể chứa nhiều loại nội dung HTML trong những ngữ cảnh cho phép.

~~~html
<div class="khung-bo-cuc">
  <section>
    <h2>Lịch sinh hoạt</h2>
    <p>Buổi đọc sách bắt đầu lúc 9 giờ.</p>
  </section>

  <aside>
    <h2>Thông tin thêm</h2>
    <p>Người tham gia không cần mang theo sách.</p>
  </aside>
</div>
~~~

`div` ở ngoài chỉ là nơi để áp dụng bố cục. Hai phần tử bên trong vẫn mang ý nghĩa riêng: `section` là một mục nội dung có chủ đề, còn `aside` là thông tin có liên quan nhưng bổ trợ cho nội dung chính. Không cần biến `div` thành `section` chỉ để CSS có phần tử bọc.

Trong CSS mặc định của hầu hết trình duyệt, `div` được trình bày như một phần tử dạng khối (`display: block`): nó thường bắt đầu dòng mới và có thể chiếm toàn bộ chiều ngang khả dụng. Đây là **cách trình bày mặc định**, không phải ngữ nghĩa “một mục nội dung”.

### 2.2. span: vùng chứa chung cho nội dung dạng phrasing

`<span>` dùng để nhóm một phần **nằm trong dòng văn bản**, thường để định dạng hoặc gắn dấu móc cho JavaScript. Nó thuộc nhóm *phrasing content* nên phù hợp với chữ, liên kết và các phần tử nội dòng khác.

~~~html
<p>
  Đăng ký tham gia: <span class="nhan-chi-phi">Miễn phí</span>.
</p>

<p>
  Số người đã đăng ký:
  <span id="so-nguoi">12</span>.
</p>
~~~

`span` không bổ sung ý nghĩa “quan trọng”, “cảnh báo” hoặc “số liệu” chỉ vì nó có một lớp CSS. Trong ví dụ, thông tin “Miễn phí” đã có nghĩa nhờ **văn bản**; `span` chỉ giúp tác động đến riêng phần chữ ấy.

Mặc định, `span` thường được trình bày dạng nội dòng (`display: inline`), nên không tự ngắt dòng. Nếu dùng CSS `display: block` cho `span`, cách trình bày có thể thay đổi nhưng **ngữ nghĩa HTML của nó vẫn là vùng chứa chung**.

### 2.3. Bảng đối chiếu

| Tiêu chí | `div` | `span` |
| --- | --- | --- |
| Vai trò | Nhóm nội dung chung, không gắn thêm ý nghĩa chuyên biệt. | Nhóm đoạn nội dung chung trong dòng, không gắn thêm ý nghĩa chuyên biệt. |
| Loại nội dung được phép chứa | *Flow content*, tùy giới hạn của phần tử cha. | *Phrasing content*. |
| Hiển thị mặc định thường gặp | Dạng khối (`block`). | Nội dòng (`inline`). |
| Có tự thành mốc điều hướng, bài viết hay tiêu đề không? | Không. | Không. |
| Tình huống điển hình | Khung bố cục, wrapper cho CSS grid/flex, điểm neo JavaScript. | Định dạng một cụm chữ, cập nhật một giá trị trong câu. |
| Có dùng `class`, `id`, `data-*` được không? | Có. | Có. |
| Có thay thế phần tử ngữ nghĩa được không? | Không nên. | Không nên. |

**Nguyên tắc:** chọn phần tử theo **vai trò của nội dung trước**, rồi chọn công cụ trình bày sau. “Trông như khối” hoặc “nằm trên một dòng” chưa đủ để quyết định dùng `div` hay `span`.

## 3. Khi nào thật sự cần vùng chứa trung tính?

### 3.1. Gom thành phần chỉ để tạo bố cục

Bạn muốn bố trí phần nội dung và thông tin phụ thành hai cột, nhưng mối quan hệ giữa chúng đã được mô tả bằng các phần tử con. Khi đó, thêm `div` làm khung để áp dụng CSS là hợp lý:

~~~html
<main>
  <h1>Chương trình thư viện</h1>

  <div class="bo-cuc-hai-cot">
    <section aria-labelledby="tieu-de-su-kien">
      <h2 id="tieu-de-su-kien">Sự kiện sắp tới</h2>
      <p>Buổi trao đổi sách diễn ra vào sáng thứ Bảy.</p>
    </section>

    <aside aria-labelledby="tieu-de-luu-y">
      <h2 id="tieu-de-luu-y">Lưu ý</h2>
      <p>Đến sớm để chọn chỗ ngồi.</p>
    </aside>
  </div>
</main>
~~~

~~~css
.bo-cuc-hai-cot {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(14rem, 1fr);
  gap: 1rem;
}
~~~

Nếu CSS không tải được, `section` và `aside` vẫn xuất hiện theo thứ tự có nghĩa và các đoạn văn vẫn đọc được. Nếu bỏ hoàn toàn thẻ `div` và bố cục vẫn đạt yêu cầu qua CSS áp dụng lên cha sẵn có, **không cần thêm wrapper**.

### 3.2. Định dạng riêng một đoạn chữ mà không thay đổi ý nghĩa

~~~html
<p>
  Khu vực nhận sách ở <span class="vi-tri">tầng một</span>.
</p>
~~~

~~~css
.vi-tri {
  text-decoration: underline;
}
~~~

Khi CSS vắng mặt, câu vẫn có nghĩa. Ngược lại, nếu muốn biểu thị **nhấn mạnh về ngữ nghĩa**, hãy dùng `em` hoặc `strong` theo ý định:

~~~html
<p><strong>Lưu ý:</strong> Vui lòng trả sách đúng hạn.</p>
<p>Tôi <em>rất</em> mong chờ buổi gặp mặt.</p>
~~~

Nếu dữ liệu là thời gian, dùng `time` khi phù hợp; nếu là đường dẫn có thể mở, dùng `a`; nếu là nhãn trường biểu mẫu, dùng `label`. Không thay các ý nghĩa đó bằng `span` chỉ vì CSS có thể làm chúng trông giống nhau.

### 3.3. Điểm móc cho JavaScript hoặc dữ liệu giao diện

~~~html
<p>
  Hiện có <span id="so-cho-trong" data-loai="cho-ngoi">8</span> chỗ trống.
</p>
~~~

`id` giúp JavaScript xác định đúng phần tử, còn `data-loai` là dữ liệu tùy chỉnh mà ứng dụng có thể đọc qua `dataset`. Chúng **không làm `span` có thêm ngữ nghĩa** về “chỗ ngồi”. Trong trường hợp giá trị do chương trình tính toán từ biểu mẫu, có thể cân nhắc phần tử `output` vì nó có ý nghĩa chuyên biệt hơn.

Chỉ tạo wrapper khi nó làm một công việc rõ ràng: phục vụ bố cục, phạm vi style, tìm phần tử trong DOM hoặc đánh dấu dữ liệu cần thiết. Quá nhiều `div` lồng nhau không giúp trang có ngữ nghĩa tốt hơn.

## 4. Khi phải ưu tiên phần tử mang ý nghĩa

Một `div` hoặc `span` có thể được trang trí rất giống phần tử ngữ nghĩa, nhưng trình duyệt và công nghệ hỗ trợ không suy ra ý nghĩa chỉ từ kiểu chữ hoặc màu sắc.

| Ý định của nội dung | Phần tử nên cân nhắc | Vì sao `div`/`span` chưa đủ? |
| --- | --- | --- |
| Vùng điều hướng chính | `nav`, thường kèm `ul`/`li` | Cung cấp một mốc điều hướng để người dùng tìm nhanh. |
| Nội dung chính của trang | `main` | Đánh dấu vùng nội dung chính. |
| Một mục có chủ đề và tiêu đề riêng | `section` với heading phù hợp | Biểu thị cấu trúc theo chủ đề. |
| Bài viết hoặc mục nội dung có thể đứng độc lập | `article` | Diễn đạt một đơn vị nội dung tự chứa. |
| Danh sách các mục cùng loại | `ul`/`ol` và `li` | Biểu thị quan hệ danh sách, số mục, thứ tự khi cần. |
| Tiêu đề từng cấp | `h1` đến `h6` | Tạo hệ thống tiêu đề để điều hướng và hiểu cấu trúc. |
| Một thao tác như Gửi, Xóa, Mở | `button` | Có tương tác, focus, hành vi bàn phím và ngữ nghĩa nút sẵn có. |
| Điều hướng đến URL khác | `a href="..."` | Cung cấp ngữ nghĩa liên kết và chức năng mặc định. |
| Nhãn của điều khiển biểu mẫu | `label` gắn với `input` | Tạo liên kết nhãn–điều khiển và vùng nhấp hữu ích. |
| Nhóm các điều khiển có câu hỏi chung | `fieldset` và `legend` | Thông báo mối quan hệ của nhóm trong biểu mẫu. |
| Chú thích dưới ảnh minh họa | `figure` và `figcaption` | Diễn đạt nội dung minh họa cùng chú thích. |
| Nhấn mạnh, quan trọng hoặc thời gian | `em`, `strong`, `time` | Cung cấp ý nghĩa mà một lớp CSS đơn thuần không nói lên. |

**Lưu ý về `section`:** đừng dùng nó như một `div` có tên khác. Một `section` phù hợp khi nội dung tạo thành một khu vực theo chủ đề, thông thường có tiêu đề. Nếu chỉ cần nhóm hai phần tử để căn lề, `div` sẽ đúng hơn.

Không phải cứ nhiều thẻ ngữ nghĩa là tốt hơn. Nếu không có ý nghĩa nào cần diễn đạt thêm và phần tử con đã mô tả đầy đủ cấu trúc, vùng chứa trung tính thường là lựa chọn chính xác.

## 5. Ví dụ lỗi: biến div thành giao diện giả

### 5.1. Nút bấm chỉ có hình thức

~~~html
<!-- Không nên: cần JavaScript và tự xử lý toàn bộ bàn phím -->
<div class="nut-gia" onclick="luuDuLieu()">Lưu</div>
~~~

Trình duyệt không tự hiểu `div` ở đây là nút bấm. Người dùng bàn phím thường không thể Tab đến và nhấn Enter/Space để kích hoạt như nút thật. Thêm `tabindex="0"` chỉ giúp nhận focus; nó **không tự bổ sung hành vi kích hoạt, trạng thái disabled hay ngữ nghĩa nút**.

Cách phù hợp hơn:

~~~html
<button type="button" id="nut-luu">Lưu</button>
~~~

`button` có ngữ nghĩa và hành vi tương tác chuẩn. JavaScript, nếu cần, chỉ phải triển khai nghiệp vụ lưu.

### 5.2. Tiêu đề và nhãn giả

~~~html
<!-- Không nên dùng div để thay cho hệ thống heading -->
<div class="tieu-de-lon">Câu hỏi thường gặp</div>

<!-- Không nên dùng span như một nhãn không liên kết -->
<span class="nhan">Địa chỉ email</span>
<input id="email" type="email" name="email">
~~~

Chỉnh lại:

~~~html
<h2>Câu hỏi thường gặp</h2>

<label for="email">Địa chỉ email</label>
<input id="email" type="email" name="email">
~~~

Trình đọc màn hình có thể dùng heading để di chuyển giữa các mục và nhận ra `label` gắn với trường nhập. Những khả năng này không tự xuất hiện chỉ nhờ `class="tieu-de-lon"` hay `class="nhan"`.

### 5.3. Danh sách dựng bằng các div liên tiếp

~~~html
<!-- Trông có thể giống danh sách sau khi thêm CSS, nhưng mất ngữ nghĩa list -->
<div class="dong">Đọc sách</div>
<div class="dong">Thảo luận nhóm</div>
<div class="dong">Trao đổi tài liệu</div>
~~~

Nếu ba mục tạo thành một danh sách, dùng:

~~~html
<ul class="danh-sach">
  <li>Đọc sách</li>
  <li>Thảo luận nhóm</li>
  <li>Trao đổi tài liệu</li>
</ul>
~~~

Bạn vẫn có thể đặt `div` **bên trong `li`** để làm khung thẻ nếu bố cục cần. Danh sách khi đó vẫn có ý nghĩa đối với công nghệ hỗ trợ.

## 6. Quy tắc lồng thẻ cần biết

`div` và `span` không thể đặt tùy tiện ở mọi vị trí. HTML có **mô hình nội dung (content model)** quy định con hợp lệ của mỗi phần tử.

### 6.1. Không đặt div bên trong p

Đoạn sau có lỗi cú pháp:

~~~html
<!-- SAI: p chỉ cho phép phrasing content, không cho chứa div -->
<p>
  Hôm nay có <div class="nhan">ưu đãi</div> dành cho thành viên.
</p>
~~~

Phần tử `p` chỉ chứa *phrasing content*. Khi bộ phân tích HTML gặp một `div` ở vị trí như trên, nó thường **tự đóng `p` trước `div`**; DOM thực tế có thể khác với cấu trúc người viết tưởng tượng. Việc giao diện “vẫn nhìn được” không chứng minh mã đúng.

Cách sửa khi chỉ muốn định dạng một cụm chữ:

~~~html
<p>
  Hôm nay có <span class="nhan">ưu đãi</span> dành cho thành viên.
</p>
~~~

Nếu thật sự cần hai khối độc lập, đóng `p` rồi mới mở `div` hoặc chọn phần tử có ngữ nghĩa tương ứng.

### 6.2. Không bọc section bằng span

~~~html
<!-- SAI: span chỉ chứa phrasing content -->
<span class="khung">
  <section>
    <h2>Chương trình</h2>
    <p>Lịch sinh hoạt của nhóm.</p>
  </section>
</span>
~~~

`section` là nội dung dạng *flow*, không phải *phrasing content*. Nếu cần một khung bố cục bao toàn bộ `section`, dùng `div` hoặc tạo bố cục trên phần tử cha vốn có:

~~~html
<div class="khung">
  <section>
    <h2>Chương trình</h2>
    <p>Lịch sinh hoạt của nhóm.</p>
  </section>
</div>
~~~

### 6.3. Không đặt div trực tiếp dưới ul thay cho li

~~~html
<!-- SAI: phần tử con danh sách không đúng mô hình nội dung -->
<ul>
  <div class="the-muc"><li>Hoạt động đọc sách</li></div>
</ul>
~~~

Đúng hơn:

~~~html
<ul>
  <li>
    <div class="the-muc">
      Hoạt động đọc sách
    </div>
  </li>
</ul>
~~~

`ul` chứa các `li` (và một số phần tử hỗ trợ đặc biệt trong những ngữ cảnh nhất định); khung trung tính thuộc **bên trong từng `li`** nếu chỉ phục vụ bố cục.

### 6.4. Một số lưu ý về DOM

- **DOM được xây từ quy tắc phân tích HTML**, nên cấu trúc trong công cụ Elements có thể khác mã nguồn khi thẻ lồng sai. Hãy xem cả mã nguồn lẫn DOM để tìm lỗi.
- **CSS không sửa mô hình nội dung.** Đổi `display` của `span` thành `block` không khiến `section` trở thành con hợp lệ của `span`.
- **Không cần thêm thẻ chỉ để đóng khung mọi đoạn văn.** Ví dụ một `p` đã có thể nhận `class` để CSS tác động, không cần bọc nó bằng `div` nếu không có lý do khác.
- **Chú thích HTML** không tạo vùng chứa và không thay được thẻ; nó chỉ giải thích mã nguồn.

## 7. Ví dụ hoàn chỉnh: trang lịch hoạt động có div và span đúng chỗ

Giả sử bạn xây một trang thông báo lịch hoạt động cho thư viện. Trang cần có tiêu đề, điều hướng, danh sách hoạt động và phần hướng dẫn tham gia. Ta dùng `div` cho bố cục hai cột và `span` để tạo điểm nhấn cho giá tham gia; các phần mang ý nghĩa vẫn dùng thẻ riêng.

Lưu mã dưới đây thành `index.html` với bộ mã UTF-8 rồi mở trực tiếp bằng trình duyệt. Ví dụ không tải ảnh, phông chữ hoặc JavaScript bên ngoài.

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta
      name="description"
      content="Lịch hoạt động và hướng dẫn tham gia tại thư viện cộng đồng."
    >
    <title>Lịch hoạt động - Thư viện cộng đồng</title>
    <style>
      body {
        max-width: 64rem;
        margin: 0 auto;
        padding: 1rem;
        font-family: system-ui, sans-serif;
        line-height: 1.6;
      }

      .bo-cuc {
        display: grid;
        grid-template-columns: minmax(0, 2fr) minmax(14rem, 1fr);
        gap: 1.25rem;
      }

      .nhan-phi {
        font-weight: 700;
        text-decoration: underline;
      }

      .danh-sach-hoat-dong {
        padding-left: 1.5rem;
      }

      .danh-sach-hoat-dong li {
        margin-bottom: 1rem;
      }

      :focus-visible {
        outline: 3px solid currentColor;
        outline-offset: 3px;
      }

      @media (max-width: 40rem) {
        .bo-cuc {
          grid-template-columns: 1fr;
        }
      }
    </style>
  </head>
  <body>
    <a href="#noi-dung-chinh">Đến nội dung chính</a>

    <header>
      <p><strong>Thư viện cộng đồng</strong></p>
      <nav aria-label="Điều hướng chính">
        <ul>
          <li><a href="#hoat-dong">Lịch hoạt động</a></li>
          <li><a href="#tham-gia">Hướng dẫn tham gia</a></li>
        </ul>
      </nav>
    </header>

    <main id="noi-dung-chinh">
      <h1>Hoạt động trong tuần</h1>
      <p>
        Mọi hoạt động đều <span class="nhan-phi">miễn phí</span>.
      </p>

      <!-- div phục vụ layout; không tạo thêm landmark. -->
      <div class="bo-cuc">
        <section id="hoat-dong" aria-labelledby="tieu-de-lich">
          <h2 id="tieu-de-lich">Lịch hoạt động</h2>
          <ul class="danh-sach-hoat-dong">
            <li>
              <article>
                <h3>Đọc sách cùng nhau</h3>
                <p>Thứ Bảy, <time datetime="09:00">9 giờ sáng</time>.</p>
              </article>
            </li>
            <li>
              <article>
                <h3>Trao đổi sách cũ</h3>
                <p>Chủ nhật, <time datetime="14:00">2 giờ chiều</time>.</p>
              </article>
            </li>
          </ul>
        </section>

        <aside id="tham-gia" aria-labelledby="tieu-de-tham-gia">
          <h2 id="tieu-de-tham-gia">Hướng dẫn tham gia</h2>
          <p>Đến thư viện trước giờ bắt đầu khoảng 15 phút.</p>
          <p>Không cần đăng ký trước.</p>
        </aside>
      </div>
    </main>

    <footer>
      <p>Nội dung minh họa phục vụ bài học về HTML ngữ nghĩa.</p>
    </footer>
  </body>
</html>
~~~

### Phân tích từng lựa chọn

| Đoạn trong ví dụ | Lý do chọn |
| --- | --- |
| `<main id="noi-dung-chinh">` | Đánh dấu khu vực chính và tạo đích cho liên kết bỏ qua điều hướng. |
| `<nav>` với danh sách `ul/li` | Biểu thị đúng một nhóm liên kết điều hướng. |
| `<div class="bo-cuc">` | Bọc `section` và `aside` chỉ để áp dụng CSS grid; bản thân khung không thêm mốc nội dung. |
| `<section>` có `h2` | Một khu vực nội dung có chủ đề và tên rõ ràng. |
| `<ul>`, `<li>`, `<article>` | Các hoạt động là danh sách; mỗi hoạt động có thông tin tương đối độc lập. |
| `<aside>` | Chứa hướng dẫn liên quan, bổ trợ lịch hoạt động. |
| `<span class="nhan-phi">` | Định dạng riêng từ “miễn phí”; không tạo ý nghĩa giả. |
| `<time datetime="09:00">` | Gắn biểu diễn thời gian máy đọc được với lời diễn đạt cho người dùng. |
| Liên kết `href="#..."` | Hoạt động bằng HTML thuần; không phụ thuộc JavaScript. |

Nếu CSS không tải hoặc bị tắt, các khu vực vẫn đọc được theo thứ tự: nhận diện trang, điều hướng, tiêu đề, danh sách hoạt động, hướng dẫn và chân trang. `div` không phải điều kiện để nội dung được hiểu; nó chỉ tiện cho bố cục khi có CSS. Nếu JavaScript không hoạt động, trang mẫu vẫn đọc và điều hướng bình thường.

### Nếu bỏ div thì có sao không?

Không phải mọi bố cục đều cần `div`. Nếu chỉ có một mục `section` bên trong `main`, bạn có thể áp dụng CSS trực tiếp cho `main` hoặc `section`. Trong ví dụ này, khung `bo-cuc` có nhiệm vụ cụ thể: tạo một container duy nhất cho grid gồm hai vùng con. Đó là một lý do rõ ràng để giữ `div`.

## 8. Tác động đến khả năng tiếp cận và tương tác

### 8.1. Vùng chứa chung không phải một landmark

Trong cây trợ năng, `div` và `span` không mang vai trò landmark chuyên biệt theo mặc định. Tuy nhiên, điều đó **không có nghĩa văn bản trong chúng biến mất**: người đọc màn hình vẫn có thể tiếp cận văn bản và các phần tử có nghĩa nằm bên trong.

~~~html
<div>
  <h2>Tài liệu tham khảo</h2>
  <p><a href="/tai-lieu">Mở tài liệu</a></p>
</div>
~~~

Người dùng vẫn có thể đi tới `h2` và liên kết `a`. Nếu đây thực sự là một khu vực có chủ đề cần mốc điều hướng, dùng `section` có tên thích hợp thay vì `div` chỉ để trình bày.

Đôi khi ứng dụng cần một nhóm có tên nhưng không có phần tử HTML chuyên biệt. Có thể cân nhắc `role="group"` với `aria-labelledby` trên `div`, ví dụ:

~~~html
<h2 id="tieu-de-cai-dat">Tùy chọn hiển thị</h2>
<div role="group" aria-labelledby="tieu-de-cai-dat">
  <button type="button">Cỡ chữ nhỏ</button>
  <button type="button">Cỡ chữ lớn</button>
</div>
~~~

Đây là một ví dụ về nhóm nút có tên; mã minh họa chưa gắn chức năng thay cỡ chữ cho các nút. Chỉ thêm ARIA khi có mục đích trợ năng thật. Nếu đang nhóm các trường biểu mẫu dưới một câu hỏi, ưu tiên `fieldset` và `legend` vì HTML đã có ngữ nghĩa tương ứng.

### 8.2. class không phải là vai trò

~~~html
<div class="button">Xác nhận</div>
<div class="navigation">Trang chủ - Giới thiệu</div>
~~~

Những tên lớp CSS như `button` và `navigation` **không làm trình duyệt hiểu** hai `div` lần lượt là nút và vùng điều hướng. Hãy dùng phần tử có chức năng thật:

~~~html
<button type="button">Xác nhận</button>

<nav aria-label="Điều hướng">
  <a href="/">Trang chủ</a>
  <a href="/gioi-thieu">Giới thiệu</a>
</nav>
~~~

Đối với nội dung cần tương tác, kiểm tra bằng **Tab, Enter và Space** khi thích hợp. Tránh dùng `onclick` trên `div` hoặc `span` như đường tắt để tạo điều khiển tùy biến.

### 8.3. Thứ tự DOM quan trọng hơn cách đặt cột

CSS grid hoặc flex có thể khiến một số vùng xuất hiện bên phải/trái hay ở vị trí khác nhau trên màn hình. Nhưng thứ tự đọc của nhiều công cụ hỗ trợ và thứ tự focus bàn phím thường dựa trên **thứ tự DOM**, không phải vị trí do CSS sắp xếp. Vì vậy:

- Viết HTML theo trình tự đọc tự nhiên từ trên xuống, ngay cả khi chưa có CSS.
- Dùng bố cục để cải thiện trình bày, tránh sắp xếp lại nội dung quan trọng theo thứ tự gây khó hiểu.
- Nếu thông báo trạng thái hoặc cập nhật động là quan trọng, hãy dùng ngữ nghĩa/thông báo trợ năng phù hợp; chỉ cập nhật một `span` không mặc nhiên bảo đảm trình đọc màn hình sẽ thông báo thay đổi.

### 8.4. Không dùng màu hoặc vị trí làm thông tin duy nhất

Ví dụ, nếu muốn thông báo sự kiện còn chỗ, câu “Còn 8 chỗ” trong HTML tốt hơn một chấm xanh duy nhất bọc trong `span`. Khi CSS không tải, khi người dùng không phân biệt màu hoặc khi trang được đọc bằng giọng nói, thông tin vẫn rõ ràng.

~~~html
<p>
  Trạng thái đăng ký:
  <span class="trang-thai">Còn 8 chỗ</span>.
</p>
~~~

Nếu cần báo trạng thái cập nhật theo thời gian thực, hãy đánh giá thêm `role="status"` hoặc phần tử `output` phù hợp; đây là chức năng bổ sung cần triển khai đúng với người dùng công nghệ hỗ trợ.

## 9. Lỗi thường gặp và cách xử lý

| Vấn đề | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `div` cho mọi thành phần, kể cả điều hướng và tiêu đề. | Trang thiếu mốc và cấu trúc có nghĩa. | Ưu tiên `nav`, `h1`–`h6`, `main`, `section`, `article` theo nội dung. |
| Dùng `span` như nút có `onclick`. | Không có hành vi bàn phím và ngữ nghĩa nút mặc định. | Dùng `button`. |
| Dùng `div` làm nhãn cho `input`. | Khó gắn nhãn có thể sử dụng bằng công nghệ hỗ trợ. | Dùng `label for="..."` tương ứng với `id`. |
| Đặt `div` bên trong `p`. | Bộ phân tích có thể tự đóng `p` và tạo DOM bất ngờ. | Dùng `span` cho cụm chữ trong câu hoặc tách các khối ra ngoài `p`. |
| Dùng `span` bao `section`, `div` hoặc `ul`. | Sai mô hình nội dung của `span`. | Dùng `div` nếu thật sự cần khung bố cục cho nội dung flow. |
| Đặt `div` trực tiếp trong `ul` để bao `li`. | Sai cấu trúc danh sách. | Giữ `li` là con trực tiếp phù hợp; đặt wrapper bên trong từng `li`. |
| Thêm nhiều `div` lồng nhau nhưng không có nhiệm vụ. | DOM phức tạp, khó đọc và khó CSS. | Bỏ wrapper không cần thiết; đặt `class` trên phần tử có sẵn. |
| Nghĩ `display: block` biến `span` thành `section`. | Hình thức thay đổi, ý nghĩa vẫn không có. | Chọn phần tử theo ngữ nghĩa, không theo kiểu hiển thị. |
| Dùng CSS ẩn chữ giải thích và chỉ giữ biểu tượng. | Người dùng có thể mất thông tin khi CSS không hoạt động hoặc biểu tượng không có nhãn. | Giữ nội dung quan trọng trong HTML; biểu tượng chỉ hỗ trợ thêm. |
| Di chuyển cột bằng CSS khiến thứ tự đọc khó hiểu. | Người dùng bàn phím và trình đọc màn hình có thể gặp nội dung sai trình tự kỳ vọng. | Sắp xếp DOM theo trình tự logic trước khi bố cục. |

## 10. Bài tập thực hành

### Bài A: Chọn phần tử phù hợp

Với các tình huống sau, hãy chọn `div`, `span` hoặc một phần tử mang ngữ nghĩa khác. Nêu lý do:

1. Cần một wrapper để tạo lưới hai cột chứa `section` và `aside`.
2. Cần tô đậm riêng cụm “còn 3 chỗ” giữa một câu, không biểu thị thêm ý nghĩa đặc biệt.
3. Cần nhóm ba liên kết dẫn đến các khu vực khác trong trang thành thanh điều hướng.
4. Cần một nút “Gửi yêu cầu” hoạt động bằng bàn phím.
5. Cần hiển thị ba điều kiện tham gia thành danh sách có dấu đầu dòng.
6. Cần viết một tiêu đề cấp hai có thể tìm bằng chức năng điều hướng theo heading.
7. Cần bọc một từ trong đoạn văn để JavaScript có thể cập nhật giá trị từ đó.
8. Cần nhóm các lựa chọn radio có cùng câu hỏi “Bạn muốn nhận thông báo theo cách nào?”.

### Bài B: Sửa mã HTML lồng sai

Đoạn sau có lỗi cú pháp và lựa chọn phần tử:

~~~html
<p>
  Đăng ký sớm để nhận
  <div class="uu-dai">ưu đãi</div>.
</p>

<ul>
  <div class="hang">
    <li>Thứ Bảy: đọc sách</li>
  </div>
</ul>

<span class="khung">
  <section>
    <h2>Hướng dẫn</h2>
    <p>Đến đúng giờ.</p>
  </section>
</span>
~~~

Yêu cầu:

1. Giữ cụm “ưu đãi” nằm trong câu đầu và định dạng riêng cụm chữ đó.
2. Giữ ngữ nghĩa danh sách; vẫn có thể dùng lớp `hang` để làm đẹp một mục.
3. Nếu cần một khung bao khu vực `section`, dùng phần tử được phép chứa nội dung flow.

### Bài C: Tự sửa ví dụ hoàn chỉnh

Mở `index.html` ở mục 7 và thực hiện:

1. Đổi chữ “miễn phí” thành “không thu phí”. Kiểm tra câu vẫn dễ hiểu khi tắt CSS.
2. Thêm mục thứ ba **Giới thiệu sách mới** trong danh sách, dùng `li` và `article`, có `h3` và một câu mô tả thực tế.
3. Bỏ tạm thẻ `div class="bo-cuc"` nhưng giữ nguyên các phần tử con; quan sát sự thay đổi khi có CSS và khi không có CSS. Sau đó khôi phục khung hoặc chọn một phần tử cha sẵn có để tạo bố cục.
4. Thử truy cập liên kết **Đến nội dung chính**, **Lịch hoạt động**, **Hướng dẫn tham gia** chỉ bằng Tab và Enter.
5. Dùng Developer Tools → Elements để quan sát cây DOM. Kiểm tra `section`, `aside`, `ul`, `li` và `span` đã lồng đúng, mỗi `id` đích là duy nhất.

### Gợi ý tự đối chiếu

**Bài A:** (1) `div` phù hợp cho bố cục trung tính; (2) `span` để định dạng cụm chữ; (3) `nav` kèm danh sách liên kết; (4) `button`; (5) `ul` và `li`; (6) `h2`; (7) `span` có `id` hoặc `data-*`; (8) `fieldset` và `legend` phù hợp với câu hỏi chung của nhóm radio.

**Bài B:** Một lời giải hợp lệ:

~~~html
<p>
  Đăng ký sớm để nhận
  <span class="uu-dai">ưu đãi</span>.
</p>

<ul>
  <li>
    <div class="hang">Thứ Bảy: đọc sách</div>
  </li>
</ul>

<div class="khung">
  <section>
    <h2>Hướng dẫn</h2>
    <p>Đến đúng giờ.</p>
  </section>
</div>
~~~

**Bài C:** Khi CSS bị tắt, toàn bộ thông tin quan trọng vẫn có mặt. Khi bỏ `div class="bo-cuc"`, quy tắc CSS cho lớp `.bo-cuc` không còn phần tử đích, nên bố cục hai cột của ví dụ sẽ mất. Điều đó chỉ làm thay đổi **cách trình bày**; ý nghĩa của `section`, `aside` và liên kết điều hướng vẫn nguyên vẹn.

## 11. Tự kiểm tra trước khi hoàn thành

- [ ] Mọi `div` và `span` đều có lý do hợp lý, như bố cục, phạm vi CSS hoặc điểm cập nhật DOM.
- [ ] Tôi không thay `nav`, `main`, heading, danh sách, `button` hoặc `label` bằng `div`/`span` chỉ vì dễ tạo style.
- [ ] Tôi dùng `span` bên trong câu và chỉ chứa nội dung phrasing hợp lệ.
- [ ] Tôi không lồng `div` vào `p` và không đặt wrapper trung tính sai vị trí trong `ul`.
- [ ] Tôi hiểu `display` thay đổi cách trình bày chứ không tự thêm ngữ nghĩa HTML.
- [ ] Tôi đã thử thứ tự đọc và điều hướng bằng bàn phím.
- [ ] Nội dung cốt lõi có thể đọc được khi CSS hoặc JavaScript không tải.
- [ ] Những nhãn và thông tin có nghĩa vẫn là văn bản HTML, không chỉ là hình dạng hay màu sắc.

**Điểm cần nhớ:** `div` và `span` rất hữu ích khi bạn **thật sự chỉ cần một vùng chứa**. Giá trị của chúng nằm ở việc không tự áp đặt ý nghĩa mới. Hãy dùng phần tử ngữ nghĩa cho nội dung và tương tác, rồi thêm vùng chứa trung tính khi có nhu cầu bố cục hoặc xử lý rõ ràng.
