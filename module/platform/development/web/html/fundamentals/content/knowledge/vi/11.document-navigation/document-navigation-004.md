# Mục lục liên kết tới tiêu đề bằng `id` ổn định

**Chương:** Điều hướng tài liệu  
**Học phần:** WEB_HTML

Một trang tài liệu dài thường có các phần như “Giới thiệu”, “Cú pháp”, “Ví dụ” và “Bài tập”. Người đọc không cần cuộn qua toàn bộ trang để tìm phần mình muốn: **mục lục có liên kết nội trang** có thể đưa họ đến đúng tiêu đề. HTML hỗ trợ cơ chế này thông qua thuộc tính `id` trên đích và **fragment identifier** (đoạn nằm sau dấu `#`) trong URL của liên kết.

```html
<nav aria-label="Mục lục bài học">
  <a href="#cu-phap">Đến phần Cú pháp</a>
</nav>

<h2 id="cu-phap">Cú pháp</h2>
```

Khi người đọc kích hoạt liên kết, trình duyệt tìm phần tử có `id="cu-phap"` trong tài liệu rồi điều hướng đến phần đó. Cơ chế cơ bản hoạt động bằng HTML và URL, **không cần JavaScript**. Đây là một ví dụ của mục tiêu WEB_HTML: xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận, có cấu trúc trang và liên kết rõ ràng để trình duyệt phân tích thành DOM; nội dung vẫn đọc và điều hướng được khi CSS, JavaScript hoặc tài nguyên khác tải chậm hay gặp lỗi.

Sau bài này, bạn có thể:

- Viết mục lục bằng `<nav>`, danh sách `<ol>`/`<ul>` và liên kết `<a href="#...">`.
- Đặt `id` **duy nhất** cho tiêu đề; phân biệt văn bản heading với định danh của đích.
- Giữ `id` ổn định khi đổi tên, sắp xếp lại hoặc dịch nội dung để liên kết đã chia sẻ không gãy.
- Hiểu cách trình duyệt xử lý fragment trong URL và cách dùng mục lục bằng bàn phím.
- Khắc phục tình huống thiếu đích, trùng `id` hoặc tiêu đề bị thanh đầu trang cố định che khuất.
- Kiểm tra DOM và tự xây dựng một trang HTML có mục lục hoạt động không cần script.

## 1. Cơ chế liên kết nội trang

Một liên kết nội trang có hai thành phần tương ứng:

```html
<a href="#tai-nguyen">Tài nguyên</a>

<h2 id="tai-nguyen">Tài nguyên</h2>
```

| Thành phần | Vai trò |
| --- | --- |
| `<a>` | Phần tử liên kết có thể kích hoạt bằng chuột, bàn phím và công nghệ hỗ trợ. |
| `href="#tai-nguyen"` | URL chứa fragment `tai-nguyen`; dấu `#` phân định phần fragment. |
| `id="tai-nguyen"` | Định danh của phần tử đích, ở đây là heading `<h2>`. |
| `Tài nguyên` trong `<h2>` | Tên tiêu đề hiển thị; có thể đổi cách diễn đạt mà không cần đổi `id`. |

Đường đi:

```text
Người đọc kích hoạt <a href="#tai-nguyen">
                    |
                    v
          URL có fragment "tai-nguyen"
                    |
                    v
    Trình duyệt tìm id="tai-nguyen" trong DOM
                    |
                    v
          Điều hướng/cuộn tới đích
```

**`href` là URL của liên kết; `id` là định danh của phần tử trong tài liệu.** Chỉ ghi `#tai-nguyen` trong văn bản thường không tạo liên kết. Chỉ đặt `id` lên heading cũng chưa tạo mục lục; cần có một thẻ `<a>` trỏ tới nó.

### 1.1. Liên kết trong cùng trang và từ trang khác

**Trong cùng trang:**

```html
<a href="#vi-du">Xem ví dụ</a>
<h2 id="vi-du">Ví dụ</h2>
```

**Từ một trang khác:**

```html
<a href="/huong-dan/html.html#vi-du">
  Mở phần Ví dụ trong hướng dẫn HTML
</a>
```

Đường dẫn `/huong-dan/html.html` ở ví dụ thứ hai phải dẫn tới một trang thực có `id="vi-du"`. Người đọc có thể sao chép URL có fragment để đưa người khác đến **đúng phần nội dung**:

```text
https://example.org/huong-dan/html.html#vi-du
```

Đây là URL minh họa. Trong triển khai thực tế cần bảo đảm trang và đích tồn tại.

### 1.2. Điều hướng fragment có cần JavaScript?

**Không.** Trình duyệt có sẵn hành vi điều hướng fragment trong HTML. Nhờ đó, người dùng vẫn có thể mở mục lục khi script chưa tải hoặc gặp lỗi. JavaScript có thể bổ sung tạo mục lục tự động, hiệu ứng cuộn hay theo dõi mục đang đọc, nhưng không thay thế **liên kết thật bằng `href`**.

Một nút `<button onclick="...">` gọi hàm cuộn thủ công không tự mang khả năng sao chép địa chỉ tới heading và lịch sử URL giống một liên kết nội trang.

## 2. Quy tắc quan trọng của `id`

### 2.1. Mỗi `id` phải duy nhất

Trong cùng tài liệu, giá trị `id` phải **duy nhất**:

```html
<!-- Sai: cùng id cho hai đích -->
<h2 id="tong-quan">Tổng quan HTML</h2>
<h2 id="tong-quan">Tổng quan CSS</h2>
```

Liên kết `href="#tong-quan"` không thể thể hiện rõ muốn đến phần nào. Trình duyệt thường tìm đích đầu tiên khớp, nhưng không nên dựa vào hành vi sửa lỗi/giải quyết trùng tên để thiết kế mục lục.

Cách sửa:

```html
<h2 id="tong-quan-html">Tổng quan HTML</h2>
<h2 id="tong-quan-css">Tổng quan CSS</h2>

<nav aria-label="Mục lục">
  <ul>
    <li><a href="#tong-quan-html">Tổng quan HTML</a></li>
    <li><a href="#tong-quan-css">Tổng quan CSS</a></li>
  </ul>
</nav>
```

Ngoài mục lục, `id` còn tham gia liên kết nhãn biểu mẫu (`for`/`id`), `aria-labelledby`, CSS và JavaScript. Một `id` trùng có thể làm hỏng nhiều quan hệ ngữ nghĩa khác.

### 2.2. Quy ước đặt tên rõ ràng

Giá trị `id` trong HTML phải **không rỗng** và **không chứa khoảng trắng ASCII**. HTML cho phép nhiều ký tự Unicode và cho phép bắt đầu bằng chữ số; tuy nhiên, một quy ước đơn giản làm URL dễ chia sẻ và mã dễ bảo trì:

- Dùng chữ thường Latin không dấu và gạch ngang: `cau-truc-trang`, `bai-tap-2`.
- Chọn tên theo **chủ đề** thay vì vị trí tạm thời như `muc-1` hoặc `tieu-de-7`.
- Tên phải phân biệt được trong **toàn bộ tài liệu**.
- Tránh dựa vào chữ hoa/chữ thường để phân biệt hai mục rất giống nhau.
- Không đưa thẳng dữ liệu người dùng chưa kiểm tra vào hệ thống tạo `id` hoặc URL.

Ví dụ:

```html
<h2 id="cau-truc-tai-lieu">Cấu trúc tài liệu</h2>
<h2 id="lien-ket-noi-trang">Liên kết nội trang</h2>
<h2 id="kiem-tra-muc-luc">Kiểm tra mục lục</h2>
```

Chữ thường không dấu **là quy ước khuyến nghị**, không phải quy tắc bắt buộc của HTML. Nếu dùng Unicode trong `id`, URL fragment được chia sẻ có thể được mã hóa phần trăm; cần kiểm tra thêm cách hiển thị và xử lý đường dẫn.

### 2.3. Phải khớp chính xác chữ hoa/chữ thường

Đừng viết:

```html
<a href="#Ket-Luan">Đến kết luận</a>
<h2 id="ket-luan">Kết luận</h2>
```

`Ket-Luan` và `ket-luan` là hai chuỗi khác nhau. Hãy thống nhất:

```html
<a href="#ket-luan">Đến kết luận</a>
<h2 id="ket-luan">Kết luận</h2>
```

### 2.4. Đặt `id` trên heading khi mục lục dẫn tới heading

```html
<section>
  <h2 id="noi-dung-chinh">Nội dung chính</h2>
  <p>Giải thích phần nội dung này.</p>
</section>
```

Cách này làm đích dễ nhận biết trong HTML và DevTools. Không cần tạo thêm một `<a name="...">` theo kiểu cũ hoặc `<div>` rỗng chỉ làm neo nếu có thể đặt `id` trực tiếp trên tiêu đề.

Có thể đặt `id` trên phần tử khác khi đó mới là **đối tượng điều hướng thực sự**: ví dụ `<main id="noi-dung">` cho liên kết bỏ qua điều hướng.

## 3. Vì sao `id` phải ổn định?

Giả sử đã chia sẻ đường dẫn:

```text
https://example.org/hoc-html.html#cau-truc-trang
```

Sau đó nhóm biên soạn đổi tiêu đề từ “Cấu trúc trang” thành “Tổ chức nội dung trang web”. Nếu cũng đổi `id` thành `to-chuc-noi-dung-trang-web`, liên kết cũ có thể không còn đích.

### 3.1. Đổi tên tiêu đề nhưng giữ `id`

**Trước:**

```html
<h2 id="cau-truc-trang">Cấu trúc trang</h2>
```

**Sau:**

```html
<h2 id="cau-truc-trang">Tổ chức nội dung trang web</h2>
```

Trong mục lục cập nhật **văn bản liên kết** để khớp tiêu đề mới, nhưng giữ fragment:

```html
<a href="#cau-truc-trang">Tổ chức nội dung trang web</a>
```

`id` đóng vai trò **định danh ổn định**, còn nhãn hiển thị được phép thay đổi.

### 3.2. Tránh tự tạo lại `id` từ tiêu đề ở mỗi lần xuất bản

Một công cụ có thể sinh slug từ văn bản:

```text
"Cấu trúc trang" → cau-truc-trang
"Tổ chức nội dung trang web" → to-chuc-noi-dung-trang-web
```

Tính năng tạo slug tự động rất tiện lúc ban đầu, nhưng đổi tiêu đề sẽ khiến fragment thay đổi. Với tài liệu có các liên kết đã công bố, hãy lưu `id` như một trường độc lập trong nguồn hoặc quy định cách giữ lại `id` cũ.

Quy trình đề xuất:

1. Chọn `id` khi tạo phần nội dung lần đầu.
2. Giữ `id` qua các lần sửa câu chữ hoặc sắp xếp lại mục.
3. Khi thêm phần mới, chọn `id` khác và kiểm tra trùng.
4. Khi đổi ngôn ngữ của văn bản tiêu đề, không mặc định thay `id`.
5. Trước khi phát hành, kiểm tra các liên kết `href="#..."` và liên kết sâu đã chia sẻ.

Nếu thật sự buộc phải đổi `id`, cần cân nhắc duy trì một neo cũ **duy nhất** cạnh phần nội dung tương ứng hoặc cơ chế tương thích URL/fragment do ứng dụng triển khai. Không gắn hai thuộc tính `id` khác nhau lên cùng một phần tử và không sao chép `id` cũ sang nhiều đích.

### 3.3. Tài liệu nhiều ngôn ngữ

Tiêu đề “Ví dụ thực hành” có thể được dịch thành “Practical examples”. Hệ thống có thể giữ `id="vi-du-thuc-hanh"` nếu đó là định danh ổn định, hoặc chọn mã trung lập như `id="examples"` ngay từ đầu.

Điều cần đảm bảo là **tính ổn định của fragment trong mỗi URL đã xuất bản** và tính duy nhất của `id` trong từng trang. Nếu các bản ngôn ngữ dùng URL riêng, phải kiểm tra fragment trên đúng trang đích.

## 4. Tạo mục lục với `<nav>` và danh sách

Mục lục phục vụ **điều hướng**, vì vậy `<nav>` là phần tử có ngữ nghĩa phù hợp. Các mục nên được trình bày trong danh sách `<ol>` hoặc `<ul>`:

```html
<nav aria-label="Mục lục bài học">
  <ol>
    <li><a href="#gioi-thieu">Giới thiệu</a></li>
    <li><a href="#cau-truc-trang">Cấu trúc trang</a></li>
    <li><a href="#vi-du">Ví dụ</a></li>
    <li><a href="#bai-tap">Bài tập</a></li>
  </ol>
</nav>
```

`<nav>` thường có vai trò điều hướng ngầm định, không cần ghi thêm `role="navigation"`. `aria-label` giúp đặt tên “Mục lục bài học”, hữu ích khi trang còn có điều hướng chính hoặc điều hướng chân trang.

`<ol>` phù hợp khi muốn thể hiện thứ tự xuất hiện của các phần; `<ul>` cũng phù hợp nếu không cần trình bày như một chuỗi có thứ tự. Trong cả hai trường hợp, điều quan trọng là cặp `href`/`id` phải khớp.

### 4.1. Mục lục nhiều cấp

```html
<nav aria-label="Mục lục tài liệu">
  <ol>
    <li>
      <a href="#cau-truc-trang">Cấu trúc trang</a>
      <ol>
        <li><a href="#phan-dau-trang">Phần đầu trang</a></li>
        <li><a href="#noi-dung-chinh">Nội dung chính</a></li>
      </ol>
    </li>
    <li><a href="#lien-ket">Liên kết</a></li>
  </ol>
</nav>

<h2 id="cau-truc-trang">Cấu trúc trang</h2>
<h3 id="phan-dau-trang">Phần đầu trang</h3>
<h3 id="noi-dung-chinh">Nội dung chính</h3>
<h2 id="lien-ket">Liên kết</h2>
```

Danh sách con `<ol>` phải nằm **trong `<li>` của mục cha**. Cấp lồng trong mục lục nên phản ánh cấp heading thật; không tạo danh sách con chỉ để thụt lề cho đẹp.

### 4.2. Tên liên kết mô tả nội dung đích

```html
<!-- Tên không rõ nghĩa khi nghe riêng -->
<li><a href="#bieu-mau">Bấm vào đây</a></li>

<!-- Tên nói rõ nơi sẽ đến -->
<li><a href="#bieu-mau">Cách tạo biểu mẫu</a></li>
```

Người dùng trình đọc màn hình có thể duyệt danh sách liên kết riêng. Tên liên kết gần hoặc trùng heading đích giúp dự đoán nơi điều hướng.

Không nhất thiết liệt kê mọi heading nhỏ trong mục lục. Với trang dài, có thể chỉ liệt kê các `<h2>` và một số `<h3>` quan trọng, miễn thứ tự và cấp bậc nhất quán.

### 4.3. Liên kết quay về mục lục

```html
<nav aria-labelledby="muc-luc">
  <h2 id="muc-luc">Mục lục</h2>
  ...
</nav>
```

Khi đã có heading nhìn thấy, dùng `aria-labelledby="muc-luc"` để lấy chính heading đó làm tên vùng điều hướng. Cuối từng phần có thể thêm:

```html
<p><a href="#muc-luc">Trở về mục lục</a></p>
```

Không cần đồng thời thêm `aria-label` với nội dung trùng lặp.

## 5. Trang HTML hoàn chỉnh: mục lục không cần JavaScript

Lưu trang sau thành `dieu-huong.html` và mở trong trình duyệt. Kích hoạt các liên kết bằng chuột hoặc dùng `Tab` rồi `Enter`. Fragment thay đổi trên thanh địa chỉ. Tất cả đích đều có trong tệp nên thử được mà không cần kết nối mạng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Điều hướng trong tài liệu HTML</title>
  <style>
    [id] {
      scroll-margin-top: 6rem;
    }

    h2:target, h3:target {
      outline: 2px solid currentColor;
      outline-offset: 0.2rem;
    }

    a:focus-visible {
      outline: 2px solid currentColor;
      outline-offset: 0.2rem;
    }

    .dau-trang {
      position: sticky;
      top: 0;
      background: white;
      border-bottom: 1px solid #ccc;
      padding: 0.5rem;
    }
  </style>
</head>
<body>
  <a href="#noi-dung">Bỏ qua đầu trang, đến nội dung chính</a>

  <header class="dau-trang">
    <p><strong>Học HTML</strong></p>
  </header>

  <main id="noi-dung">
    <h1>Điều hướng trong một tài liệu dài</h1>
    <p>
      Mục lục liên kết đến các tiêu đề có định danh ổn định.
    </p>

    <nav aria-labelledby="muc-luc">
      <h2 id="muc-luc">Mục lục</h2>
      <ol>
        <li>
          <a href="#vi-sao-can-muc-luc">Vì sao cần mục lục?</a>
        </li>
        <li>
          <a href="#cach-dat-id">Cách đặt id ổn định</a>
          <ol>
            <li><a href="#id-duy-nhat">Mỗi id phải duy nhất</a></li>
          </ol>
        </li>
        <li>
          <a href="#kiem-tra-lien-ket">Kiểm tra liên kết</a>
        </li>
        <li><a href="#thuc-hanh">Thực hành</a></li>
      </ol>
    </nav>

    <section aria-labelledby="vi-sao-can-muc-luc">
      <h2 id="vi-sao-can-muc-luc">Vì sao cần mục lục?</h2>
      <p>
        Mục lục giúp người đọc đến ngay phần quan trọng
        và chia sẻ URL đến phần đó.
      </p>
      <p><a href="#muc-luc">Trở về mục lục</a></p>
    </section>

    <section aria-labelledby="cach-dat-id">
      <h2 id="cach-dat-id">Cách đặt id ổn định</h2>
      <p>
        Chọn định danh theo chủ đề và giữ nguyên khi thay đổi
        cách diễn đạt tiêu đề.
      </p>

      <h3 id="id-duy-nhat">Mỗi id phải duy nhất</h3>
      <p>
        Không đặt cùng một id trên hai phần tử trong tài liệu.
      </p>
      <p><a href="#muc-luc">Trở về mục lục</a></p>
    </section>

    <section aria-labelledby="kiem-tra-lien-ket">
      <h2 id="kiem-tra-lien-ket">Kiểm tra liên kết</h2>
      <p>
        Thử từng liên kết và kiểm tra fragment trên thanh địa chỉ.
      </p>
      <p><a href="#muc-luc">Trở về mục lục</a></p>
    </section>

    <section aria-labelledby="thuc-hanh">
      <h2 id="thuc-hanh">Thực hành</h2>
      <p>
        Thêm một heading mới, đặt id duy nhất và thêm
        mục liên kết tương ứng.
      </p>
      <p><a href="#muc-luc">Trở về mục lục</a></p>
    </section>
  </main>

  <footer>
    <p>Ví dụ về điều hướng bằng HTML có ngữ nghĩa.</p>
  </footer>
</body>
</html>
```

### 5.1. Những cặp `href`/`id` trong ví dụ

| Liên kết | Fragment | Phần tử đích |
| --- | --- | --- |
| Vì sao cần mục lục? | `#vi-sao-can-muc-luc` | `<h2 id="vi-sao-can-muc-luc">` |
| Cách đặt id ổn định | `#cach-dat-id` | `<h2 id="cach-dat-id">` |
| Mỗi id phải duy nhất | `#id-duy-nhat` | `<h3 id="id-duy-nhat">` |
| Kiểm tra liên kết | `#kiem-tra-lien-ket` | `<h2 id="kiem-tra-lien-ket">` |
| Thực hành | `#thuc-hanh` | `<h2 id="thuc-hanh">` |
| Trở về mục lục | `#muc-luc` | `<h2 id="muc-luc">` |
| Bỏ qua đầu trang | `#noi-dung` | `<main id="noi-dung">` |

Mục lục dùng `<nav aria-labelledby="muc-luc">`; heading `<h2 id="muc-luc">` vừa là tiêu đề nhìn thấy vừa cung cấp tên cho vùng điều hướng. `aria-labelledby` là **mối quan hệ ngữ nghĩa** khác dùng cùng `id`, không thay thế liên kết `href`.

### 5.2. Vì sao dùng `<section aria-labelledby="...">`?

```html
<section aria-labelledby="kiem-tra-lien-ket">
  <h2 id="kiem-tra-lien-ket">Kiểm tra liên kết</h2>
  <p>Nội dung của phần này.</p>
</section>
```

`<section>` nhóm nội dung theo chủ đề và nhận tên từ heading của nó. `id` trên heading vừa là đích của mục lục, vừa là nhãn của section. Một phần tử chỉ có **một `id`**, nhưng giá trị đó có thể được nhiều mối quan hệ hợp lệ tham chiếu.

Không cần bọc mọi đoạn văn bằng `<section>`; chọn cấu trúc theo ý nghĩa của phần nội dung.

### 5.3. Liên kết bỏ qua đầu trang khác với mục lục

```html
<a href="#noi-dung">Bỏ qua đầu trang, đến nội dung chính</a>
```

Liên kết này giúp đi đến `<main>` và bỏ qua đầu trang. Các liên kết trong mục lục đưa người đọc tới **từng heading** bên trong tài liệu. Hai cơ chế bổ sung cho nhau.

Một số giao diện chỉ cho thấy liên kết bỏ qua điều hướng khi nó nhận focus bàn phím. Ví dụ giữ liên kết hiển thị sẵn để người học dễ quan sát và không phụ thuộc CSS.

### 5.4. Nếu CSS hoặc JavaScript không tải?

Các liên kết vẫn hoạt động, bởi điều hướng fragment dựa trên URL và DOM. CSS trong ví dụ chỉ giúp:

- Bù khoảng cuộn với `scroll-margin-top`.
- Hiện viền heading đích qua `:target`.
- Hiện dấu focus qua `:focus-visible`.
- Trình bày phần đầu trang dính bằng `position: sticky`.

Khi CSS lỗi, danh sách liên kết và heading vẫn đọc được. Khi JavaScript lỗi, trang vẫn điều hướng vì **không cần script**.

## 6. Khi thanh đầu trang che tiêu đề đích

Một vấn đề phổ biến: thanh điều hướng cố định ở trên cùng, và khi mở `#vi-du`, tiêu đề cuộn lên sát mép trên rồi bị thanh đầu trang che một phần.

### 6.1. Sửa bằng `scroll-margin-top`

```css
h2[id],
h3[id] {
  scroll-margin-top: 5rem;
}
```

`scroll-margin-top` tạo khoảng cách dự kiến khi cuộn tới heading. Giá trị `5rem` chỉ là ví dụ; điều chỉnh theo chiều cao thực tế của thanh dính/cố định.

Bạn cũng có thể chọn giải pháp khác dùng `scroll-padding-top` trên vùng cuộn thích hợp:

```css
html {
  scroll-padding-top: 5rem;
}
```

Thông thường nên chọn **một chiến lược nhất quán** rồi kiểm thử trên nhiều màn hình. Cộng dồn nhiều khoảng bù có thể làm đích bị đẩy xuống quá xa.

### 6.2. Hạn chế chặn liên kết để tự cuộn bằng JavaScript

Một cách dễ mắc lỗi là gọi `preventDefault()` cho mọi liên kết nội trang và tính tọa độ cuộn thủ công. Điều đó có thể làm mất cập nhật fragment, lịch sử điều hướng hoặc khả năng dùng khi script lỗi.

Nếu chỉ cần bù khoảng cho thanh cố định, CSS thường đủ. Khi có nhu cầu đặc biệt phải viết script, cần kiểm thử URL, focus và bàn phím cẩn thận.

### 6.3. Cuộn mượt chỉ là hiệu ứng bổ sung

Nếu muốn cuộn mượt, nên tôn trọng cài đặt giảm chuyển động:

```css
@media (prefers-reduced-motion: no-preference) {
  html {
    scroll-behavior: smooth;
  }
}
```

Cuộn mượt **không phải** điều kiện để mục lục hoạt động, và không thay thế cặp `href`/`id` đúng.

## 7. Bàn phím và khả năng tiếp cận

### 7.1. Liên kết thật có hành vi bàn phím gốc

`<a href="#...">` là liên kết HTML:

1. Nhấn `Tab` để tới liên kết mục lục.
2. Nhấn `Enter` để kích hoạt.
3. Trình duyệt điều hướng đến đích và cập nhật fragment.
4. Tiếp tục dùng các cơ chế điều hướng heading hoặc lịch sử trình duyệt phù hợp.

Không cần thêm `role="link"`, `tabindex="0"` hoặc xử lý `keydown` vào một liên kết vốn có `href`. Thay bằng `<span onclick="...">` sẽ đánh mất các hành vi có sẵn của thẻ `<a>`.

### 7.2. Vị trí cuộn và focus là hai khái niệm

Khi điều hướng bằng fragment, trình duyệt xử lý vị trí đích; cách hiển thị focus và vị trí đọc của công nghệ hỗ trợ có thể khác tùy môi trường. Đừng mặc định **cuộn tới heading** luôn đồng nghĩa `document.activeElement` trở thành heading đó.

Nếu ứng dụng yêu cầu điều khiển focus riêng, phải kiểm tra trên các trình duyệt và trình đọc màn hình mục tiêu. Có thể dùng `tabindex="-1"` trên một heading để cho phép `.focus()` bằng script khi thật sự cần, nhưng **không cần** thêm nó chỉ để liên kết fragment hoạt động:

```html
<h2 id="ket-luan">Kết luận</h2>
```

### 7.3. Thứ bậc heading có nghĩa riêng

```html
<h1>Hướng dẫn HTML</h1>
<h2 id="phan-1">Phần 1: Cú pháp</h2>
<h3 id="phan-1-vi-du">Ví dụ cú pháp</h3>
<h2 id="phan-2">Phần 2: Biểu mẫu</h2>
```

Cấp heading phản ánh cấu trúc nội dung, không phải kích thước chữ. Người dùng công nghệ hỗ trợ có thể điều hướng theo heading ngay cả khi không dùng mục lục.

### 7.4. Không gắn trạng thái động nếu không duy trì

Mục lục tĩnh không bắt buộc có `aria-current`. Nếu ứng dụng muốn làm nổi bật mục đang đọc bằng `aria-current="location"` hoặc cơ chế tương tự, cần cập nhật trạng thái khi fragment/vùng đọc thay đổi. Gắn cứng vào một mục mà không theo dõi điều hướng có thể gây hiểu nhầm.

Ưu tiên tên liên kết rõ và đích đúng trước khi bổ sung trạng thái động.

### 7.5. Khi nội dung được tải động

Nếu script tải heading **sau khi** trang mở với fragment, đích có thể chưa tồn tại vào lúc trình duyệt cố điều hướng. Với tài liệu cần hoạt động chắc chắn khi mạng chậm, nên đặt heading và `id` chính ngay trong HTML nguồn hoặc thiết kế xử lý bổ sung đã được kiểm thử cho phần tải động.

Nội dung quan trọng không nên phụ thuộc hoàn toàn vào một script mới xuất hiện.

## 8. Kiểm tra mục lục trong DevTools

### 8.1. Kiểm tra bằng thao tác thực

Với trang ví dụ ở mục 5:

1. Mở tài liệu từ đầu.
2. Dùng `Tab` tới liên kết “Kiểm tra liên kết” và nhấn `Enter`.
3. Xác nhận URL có `#kiem-tra-lien-ket`.
4. Kiểm tra heading tương ứng xuất hiện và không bị thanh đầu trang che.
5. Nhấn “Trở về mục lục” và kiểm tra URL có `#muc-luc`.
6. Sao chép URL ở bước 3 sang tab mới và kiểm tra mở đúng phần.
7. Thử lại khi tắt CSS, hoặc trên màn hình nhỏ.

### 8.2. Tìm đích trong DOM

```js
const dich = document.getElementById("kiem-tra-lien-ket");

console.log(dich?.tagName);     // "H2" trong trang ví dụ
console.log(dich?.textContent); // "Kiểm tra liên kết"
```

Nếu `getElementById()` trả về `null`, không tìm thấy đích với định danh đó **tại thời điểm kiểm tra**.

Kiểm tra liên kết:

```js
const lienKet = document.querySelector(
  'a[href="#kiem-tra-lien-ket"]'
);

console.log(lienKet?.getAttribute("href"));
// "#kiem-tra-lien-ket"
```

### 8.3. Phát hiện `id` trùng nhau

```js
const tatCaId = [...document.querySelectorAll("[id]")]
  .map((phanTu) => phanTu.id);

const idTrung = [...new Set(
  tatCaId.filter((id, viTri) => tatCaId.indexOf(id) !== viTri)
)];

console.log("ID trùng:", idTrung);
```

Kết quả mong đợi ở trang ví dụ là `[]`. Nếu JavaScript thêm phần tử sau khi chạy kiểm tra, cần kiểm tra lại trên DOM mới.

### 8.4. Tìm liên kết fragment thiếu đích

```js
const lienKetNoiTrang = [
  ...document.querySelectorAll('a[href^="#"]')
];

const lienKetGay = lienKetNoiTrang.filter((a) => {
  const href = a.getAttribute("href");

  if (href === "#") return false;

  try {
    const idDich = decodeURIComponent(href.slice(1));
    return document.getElementById(idDich) === null;
  } catch {
    return true;
  }
});

console.log(
  "Liên kết thiếu đích:",
  lienKetGay.map((a) => a.getAttribute("href"))
);
```

Đoạn kiểm tra dành cho các liên kết có `href` bắt đầu bằng `#` trong trang hiện tại. Nó chưa kiểm tra liên kết dẫn đến trang khác có fragment. Dùng `decodeURIComponent()` để xử lý trường hợp fragment được mã hóa phần trăm; khi dùng quy ước ID không dấu đơn giản, việc đối chiếu sẽ dễ hơn.

Nếu phát hiện liên kết gãy, hãy sửa HTML hoặc quá trình tạo mục lục. Đừng dùng script vá DOM ngay khi tải trang để che đi nguyên nhân của lỗi nguồn.

## 9. Những lỗi thường gặp

| Tình huống | Vấn đề | Cách sửa |
| --- | --- | --- |
| `href="#gioi-thieu"` nhưng heading có `id="mo-dau"` | Fragment không khớp. | Đồng bộ `href` với `id`. |
| Hai heading đều có `id="vi-du"` | Đích không duy nhất; liên kết dễ đến sai phần. | Dùng định danh khác nhau. |
| `href="#Cau-Truc"` nhưng `id="cau-truc"` | Chuỗi khác chữ hoa/chữ thường. | Dùng giá trị khớp chính xác. |
| `<h2 id="cau truc">` | `id` chứa khoảng trắng ASCII. | Dùng `id="cau-truc"`. |
| Đổi `id` khi chỉ sửa câu chữ heading | Liên kết được chia sẻ có thể gãy. | Giữ `id`, cập nhật nhãn hiển thị. |
| `<span onclick="...">Đến ví dụ</span>` | Thiếu hành vi liên kết HTML gốc. | Dùng `<a href="#vi-du">Đến ví dụ</a>`. |
| Chỉ tạo mục lục bằng JavaScript | Khi script chậm/lỗi không còn mục lục. | Đặt liên kết và heading chính trong HTML nguồn. |
| Liên kết chỉ ghi “Ở đây” | Khó hiểu khi nghe riêng. | Viết “Cách đặt id ổn định” hoặc tên đích cụ thể. |
| `<ol>` con nằm trực tiếp dưới `<ol>` | Sai mô hình nội dung danh sách. | Đặt danh sách con trong `<li>` của mục cha. |
| Thanh cố định che heading sau khi nhấp | Đích đúng nhưng khó nhìn. | Dùng khoảng bù cuộn bằng CSS. |
| Thêm `role="navigation"` vào `<nav>` | Lặp vai trò đã có. | Dùng `<nav>` với tên khi cần. |
| JavaScript cuộn nhưng không cập nhật fragment | Khó sao chép liên kết sâu. | Giữ liên kết `href="#..."` gốc. |
| Đổi heading `h2` thành `h4` chỉ vì muốn chữ nhỏ | Cấu trúc heading bị sai ý nghĩa. | Giữ cấp heading và chỉnh CSS. |

## 10. Bài thực hành

### Bài 1 — Mục lục ba phần

Một trang có heading chính “Nhập môn HTML” và ba phần: **Giới thiệu**, **Cấu trúc trang**, **Bài tập**. Hãy viết `<nav>` chứa các liên kết đến ba heading `<h2>`, với `id` duy nhất, chữ thường không dấu và không cần JavaScript.

### Bài 2 — Sửa hai lỗi liên kết

```html
<nav aria-label="Mục lục">
  <ul>
    <li><a href="#gioi-thieu">Giới thiệu</a></li>
    <li><a href="#vi-du">Ví dụ</a></li>
  </ul>
</nav>

<h2 id="gioi-thieu">Giới thiệu</h2>
<h2 id="vi-du-1">Ví dụ thứ nhất</h2>
<h2 id="vi-du-1">Ví dụ thứ hai</h2>
```

Hãy chỉ ra liên kết thiếu đích, `id` trùng và viết lại mục lục có thể điều hướng riêng đến hai ví dụ.

### Bài 3 — Giữ URL cũ sau khi sửa tiêu đề

Một phần đã được chia sẻ qua `#cau-truc-trang`:

```html
<h2 id="cau-truc-trang">Cấu trúc trang</h2>
```

Biên tập viên muốn đổi tiêu đề thành “Tổ chức nội dung trang web”. Hãy viết lại heading và mục liên kết để địa chỉ cũ tiếp tục hoạt động.

### Bài 4 — Mục lục hai cấp

Có các heading theo thứ tự:

```html
<h2>Biểu mẫu</h2>
<h3>Nhãn nhập liệu</h3>
<h3>Nút gửi</h3>
<h2>Đa phương tiện</h2>
```

Chọn `id` và tạo `<nav>` có `<ol>` lồng nhau, phản ánh đúng hai mục cấp trên và hai mục con của “Biểu mẫu”.

### Bài 5 — Thanh đầu trang dính

Trang có thanh đầu trang cao khoảng `4rem`. Sau khi nhấn liên kết tới `<h2 id="bai-tap">`, heading bị che. Hãy nêu một quy tắc CSS để khắc phục và giải thích vì sao không cần thay liên kết thành nút JavaScript.

---

## 11. Đáp án tự đối chiếu

### Đáp án bài 1

```html
<main>
  <h1>Nhập môn HTML</h1>

  <nav aria-label="Mục lục bài học">
    <ol>
      <li><a href="#gioi-thieu">Giới thiệu</a></li>
      <li><a href="#cau-truc-trang">Cấu trúc trang</a></li>
      <li><a href="#bai-tap">Bài tập</a></li>
    </ol>
  </nav>

  <h2 id="gioi-thieu">Giới thiệu</h2>
  <p>Giới thiệu nội dung học.</p>

  <h2 id="cau-truc-trang">Cấu trúc trang</h2>
  <p>Giải thích các thành phần trang.</p>

  <h2 id="bai-tap">Bài tập</h2>
  <p>Thực hành tạo tài liệu.</p>
</main>
```

Mỗi liên kết trỏ đúng một heading có `id` duy nhất.

### Đáp án bài 2

Lỗi thứ nhất: `href="#vi-du"` không có phần tử `id="vi-du"`. Lỗi thứ hai: hai heading có cùng `id="vi-du-1"`.

Một cách sửa:

```html
<nav aria-label="Mục lục">
  <ul>
    <li><a href="#gioi-thieu">Giới thiệu</a></li>
    <li><a href="#vi-du-1">Ví dụ thứ nhất</a></li>
    <li><a href="#vi-du-2">Ví dụ thứ hai</a></li>
  </ul>
</nav>

<h2 id="gioi-thieu">Giới thiệu</h2>
<h2 id="vi-du-1">Ví dụ thứ nhất</h2>
<h2 id="vi-du-2">Ví dụ thứ hai</h2>
```

Nếu `#vi-du` là fragment đã được công bố ngoài bài tập, cần xem xét giữ đích cũ trên phần tương ứng thay vì xóa hoàn toàn.

### Đáp án bài 3

```html
<a href="#cau-truc-trang">Tổ chức nội dung trang web</a>
<h2 id="cau-truc-trang">Tổ chức nội dung trang web</h2>
```

Câu chữ đổi nhưng `id` không đổi, nên địa chỉ đã chia sẻ tiếp tục có đích.

### Đáp án bài 4

```html
<nav aria-label="Mục lục tài liệu">
  <ol>
    <li>
      <a href="#bieu-mau">Biểu mẫu</a>
      <ol>
        <li><a href="#nhan-nhap-lieu">Nhãn nhập liệu</a></li>
        <li><a href="#nut-gui">Nút gửi</a></li>
      </ol>
    </li>
    <li><a href="#da-phuong-tien">Đa phương tiện</a></li>
  </ol>
</nav>

<h2 id="bieu-mau">Biểu mẫu</h2>
<h3 id="nhan-nhap-lieu">Nhãn nhập liệu</h3>
<h3 id="nut-gui">Nút gửi</h3>
<h2 id="da-phuong-tien">Đa phương tiện</h2>
```

Danh sách con nằm trong `<li>` của “Biểu mẫu” và dẫn đến hai `<h3>` đúng cấp.

### Đáp án bài 5

```css
h2[id] {
  scroll-margin-top: 4.5rem;
}
```

Giá trị `4.5rem` chỉ là ví dụ, cần điều chỉnh theo chiều cao thanh đầu trang thực tế. Vẫn dùng liên kết gốc:

```html
<a href="#bai-tap">Đến bài tập</a>
<h2 id="bai-tap">Bài tập</h2>
```

Trình duyệt đã hỗ trợ điều hướng fragment và cập nhật URL; CSS chỉ bù khoảng cuộn khi đích bị che. Không cần viết nút JavaScript để thay thế hành vi đã có.

## 12. Ghi nhớ

- Một mục trong mục lục dùng **`<a href="#...">` trỏ đến `id` có thật** trong cùng tài liệu.
- Mỗi `id` phải duy nhất, không rỗng và không chứa khoảng trắng ASCII. Quy ước chữ thường không dấu, gạch ngang giúp dễ duy trì.
- Đặt `id` trực tiếp lên heading nếu mục lục dẫn đến heading đó; dùng cấp heading theo cấu trúc nội dung.
- Xem `id` đã công bố như **địa chỉ ổn định**: thay câu chữ heading thì giữ `id`, cập nhật tên liên kết.
- Dùng `<nav>` và danh sách có thứ bậc; tên liên kết cần mô tả đúng đích.
- Đừng phụ thuộc JavaScript cho điều hướng cơ bản; dùng CSS để điều chỉnh vị trí cuộn khi có thanh dính.
- Kiểm tra liên kết gãy, `id` trùng, thứ bậc heading và trải nghiệm bằng bàn phím trước khi phát hành.

Một mục lục tốt là hệ thống **địa chỉ bền vững cho nội dung**, không chỉ là những dòng chữ có thể nhấp. Khi HTML, URL fragment và cấu trúc heading khớp nhau, người đọc có thể đi thẳng đến phần cần đọc, chia sẻ đường dẫn và tiếp tục điều hướng ngay cả khi tài nguyên tải chậm hoặc gặp lỗi.
