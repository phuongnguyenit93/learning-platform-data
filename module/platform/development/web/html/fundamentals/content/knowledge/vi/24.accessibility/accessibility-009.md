# Kiểm tra cấu trúc trang bằng trình đọc màn hình

Một trang web có thể trông rất rõ ràng khi nhìn bằng mắt: tiêu đề lớn ở trên, menu ở bên cạnh, nội dung chính ở giữa, bảng có hàng và cột, cuối trang có biểu mẫu phản hồi. Nhưng **cách trình duyệt vẽ giao diện không tự bảo đảm rằng công nghệ hỗ trợ nhận biết được cấu trúc đó**. Nếu tác giả chỉ tăng cỡ chữ thay cho thẻ tiêu đề, dùng `<div>` có sự kiện click thay cho nút, hoặc tô đậm dòng đầu của bảng thay cho `<th>`, người dùng trình đọc màn hình có thể không điều hướng hoặc hiểu đúng nội dung.

**Trình đọc màn hình (screen reader)** là công cụ quan trọng để kiểm tra những gì người dùng có thể nghe, duyệt và kích hoạt thông qua cấu trúc ngữ nghĩa của trang. Việc kiểm tra không chỉ là “bật phần mềm rồi nghe nó đọc từ đầu đến cuối”: cần đi qua **vùng trang (landmarks)**, **danh sách tiêu đề**, **liên kết**, **điều khiển biểu mẫu**, **bảng dữ liệu**, **thứ tự focus**, **thông báo cập nhật** và cả những tình huống tải chậm hoặc thiếu JavaScript.

Bài thuộc chương **Khả năng tiếp cận** của module **WEB_HTML**. Phạm vi module là xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận qua cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu, nội dung đa phương tiện; đồng thời hiểu cách trình duyệt phân tích tài liệu, tạo DOM và tải tài nguyên để trang vẫn sử dụng được khi tải chậm hoặc gặp lỗi. Trong bài này, chúng ta dùng **trình đọc màn hình như một công cụ kiểm chứng cấu trúc thực tế**, không chỉ làm một bản trình diễn đọc chữ.

Sau khi học, bạn có thể:

- Mô tả quan hệ giữa **HTML/DOM**, **cây khả năng tiếp cận (accessibility tree)**, trình duyệt và trình đọc màn hình.
- Thiết lập một phiên kiểm thử có ghi lại **trình duyệt, hệ điều hành, trình đọc màn hình và phương thức điều khiển**.
- Kiểm tra tên trang, ngôn ngữ, landmark, thứ tự tiêu đề, liên kết, danh sách và cấu trúc bảng bằng điều hướng theo ngữ nghĩa.
- Kiểm tra tên, vai trò, trạng thái, hướng dẫn và lỗi của các điều khiển biểu mẫu.
- Phân biệt **điều hướng bằng con trỏ đọc** với **Tab/focus bàn phím**, đồng thời kiểm tra cả hai.
- Kiểm tra nội dung được cập nhật động, hộp thoại, thay đổi focus và thông báo kết quả.
- Tìm lỗi HTML gây cản trở, sửa bằng phần tử native trước khi thêm ARIA và xác minh lại bằng trình đọc màn hình.
- Lập biên bản kiểm thử có bước tái hiện, kỳ vọng, kết quả thực tế và mức độ ảnh hưởng.

## 1. Vì sao phải kiểm tra bằng trình đọc màn hình?

Một trang có thể vượt qua nhiều phép kiểm tra tự động mà vẫn rất khó sử dụng bằng trình đọc màn hình. Công cụ tự động có thể phát hiện `<img>` thiếu `alt` hoặc `<input>` thiếu nhãn trong nhiều trường hợp, nhưng thường không biết liệu tiêu đề được đặt có giúp người dùng **hiểu bố cục**, liên kết có mô tả đúng đích, hay thông báo lỗi có đủ rõ để sửa dữ liệu hay không.

Ví dụ một “tiêu đề” chỉ được tạo bởi CSS:

```html
<div class="heading-large">Đăng ký học HTML</div>

<style>
  .heading-large {
    font-size: 2rem;
    font-weight: bold;
  }
</style>
```

Người nhìn thấy dòng chữ lớn và đậm. Nhưng đó vẫn là một `<div>`, không phải phần tử tiêu đề. Người dùng đang duyệt **danh sách headings** có thể không tìm thấy “Đăng ký học HTML”.

Cách viết ngữ nghĩa:

```html
<h1>Đăng ký học HTML</h1>
```

Phần tử `<h1>` diễn đạt **cấu trúc nội dung**; CSS vẫn có thể tùy chỉnh kiểu chữ. Khi trình đọc màn hình liệt kê hoặc chuyển tới tiêu đề, thông tin này được trình duyệt công bố theo cơ chế hỗ trợ.

### 1.1. Ba mục tiêu của kiểm thử

| Mục tiêu | Câu hỏi cần trả lời |
| --- | --- |
| **Nhận biết** | Người dùng có được nghe/nhận ra tên trang, tiêu đề, vùng trang và các điều khiển không? |
| **Điều hướng** | Có thể đi từ menu tới nội dung chính, nhảy giữa các heading, tới bảng hoặc biểu mẫu mà không phải nghe lại toàn bộ trang không? |
| **Hoàn thành tác vụ** | Có thể chọn đúng liên kết, điền form, hiểu lỗi, xem kết quả và thoát khỏi dialog bằng bàn phím/công nghệ hỗ trợ không? |

**Không coi việc nghe thấy văn bản là đủ.** Một đoạn thông báo có thể được đọc khi duyệt tuần tự nhưng không xuất hiện đúng lúc người dùng cần; một nút có thể được thông báo là “nút” nhưng không có tên; một vùng chính có thể tồn tại nhưng không có cấu trúc heading hữu ích.

### 1.2. Trình đọc màn hình không đại diện cho mọi người dùng

Người dùng có thể dùng trình phóng đại, bàn phím, điều khiển giọng nói, switch, chỉ chuột hoặc nhiều công cụ hỗ trợ khác. Kiểm tra bằng trình đọc màn hình **không thay thế** kiểm thử bàn phím độc lập, tương phản màu, phóng to nội dung, cảm ứng và đánh giá với người dùng thực.

## 2. Từ HTML đến điều người dùng nghe: mô hình cần hiểu

Trình duyệt không chỉ đọc văn bản nguyên xi từ tệp HTML. Nó **phân tích tài liệu thành DOM**, kết hợp ngữ nghĩa HTML, trạng thái và các thuộc tính liên quan để cung cấp thông tin qua **API khả năng tiếp cận của hệ điều hành**. Trình đọc màn hình nhận thông tin từ những cơ chế đó, kết hợp với phương thức duyệt và thiết lập riêng.

```text
Tài liệu HTML
    |
    v
Trình duyệt phân tích -> DOM
    |
    +-- HTML native: h1, nav, main, a, button, label, table...
    +-- ARIA phù hợp: tên, mô tả, trạng thái, quan hệ...
    +-- Trạng thái hiện tại: checked, expanded, invalid, hidden...
    +-- Một phần thông tin từ CSS/hiển thị và các quy tắc nền tảng
    |
    v
Thông tin/cây khả năng tiếp cận do trình duyệt cung cấp
    |
    v
Trình đọc màn hình + chế độ duyệt + thiết bị
    |
    v
Lời nói, braille hoặc cách trình bày khác cho người dùng
```

**Accessibility tree không phải bản sao một-một của DOM.** Trình duyệt có thể lược bỏ những nút thuần trình bày, gộp tên điều khiển, hoặc loại nội dung bị ẩn khỏi cây tiếp cận. Kết quả còn tùy ngữ cảnh và API nền tảng.

### 2.1. Native HTML, ARIA và CSS đảm nhiệm việc khác nhau

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| HTML ngữ nghĩa | `<nav>`, `<main>`, `<h2>` | Cung cấp vai trò và cấu trúc mặc định. |
| HTML cho tên điều khiển | `<label for="email">` | Đặt tên dễ thấy và dễ tiếp cận cho trường. |
| HTML cho quan hệ dữ liệu | `<th scope="col">` | Xác định tiêu đề của các ô trong bảng. |
| ARIA bổ sung | `aria-label`, `aria-describedby` | Làm rõ tên, mô tả hoặc quan hệ khi thích hợp. |
| CSS | `font-size`, `display` | Điều khiển trình bày; một số cách ẩn ảnh hưởng cây tiếp cận. |
| JavaScript | Thay `textContent`, cập nhật `aria-expanded` | Thay trạng thái và nội dung khi tương tác. |

**Nguyên tắc ưu tiên:** Dùng đúng phần tử HTML native trước. Đừng gắn `role="button"` lên `<div>` nếu chỉ cần dùng `<button>`.

### 2.2. Đừng phỏng đoán lời đọc chính xác từng từ

Cùng một `<h2>`, một trình đọc màn hình có thể thông báo “tiêu đề cấp hai” trước văn bản, phần mềm khác có thể đọc thông tin cấp độ theo thứ tự khác. Ngôn ngữ, giọng đọc, cấu hình, trình duyệt và phiên bản đều có thể thay đổi câu chữ.

Vì vậy, biên bản nên ghi **ý nghĩa được công bố**: “nhận biết đây là heading cấp 2 có tên ...”, thay vì yêu cầu chính xác từng dấu câu trong lời nói tổng hợp.

## 3. Chuẩn bị môi trường kiểm thử có thể tái hiện

Không cần mua tất cả thiết bị mới bắt đầu học. Chọn **một tổ hợp trình đọc màn hình và trình duyệt thật sự dùng được**, học các thao tác cơ bản rồi mở rộng theo phạm vi người dùng mục tiêu.

| Môi trường | Trình đọc màn hình thường dùng | Ghi chú khi thử |
| --- | --- | --- |
| Windows | **NVDA** với Firefox hoặc Chrome/Edge; **JAWS** khi có giấy phép/môi trường phù hợp | Điều hướng browse mode, headings, landmarks, form controls. |
| macOS | **VoiceOver** với Safari | Dùng tổ hợp phím VoiceOver và Web Rotor để duyệt cấu trúc. |
| iPhone/iPad | **VoiceOver** với Safari | Sử dụng cử chỉ, rotor và focus chạm; thao tác khác bàn phím desktop. |
| Android | **TalkBack** với Chrome | Dùng cử chỉ vuốt, điều khiển đọc và chế độ điều hướng theo loại phần tử. |

Không giả định một tổ hợp duy nhất đại diện cho mọi người. **Trình đọc màn hình + trình duyệt** phải được ghi cùng nhau, vì kết quả đến từ cả hai; một lỗi có thể xuất hiện trong tổ hợp A nhưng không xuất hiện trong B.

### 3.1. Thông tin cần ghi trước khi thử

- URL hoặc tệp mẫu đang kiểm tra và trạng thái phiên bản trang.
- Hệ điều hành, phiên bản trình duyệt, tên/phiên bản trình đọc màn hình.
- Ngôn ngữ nội dung, ngôn ngữ/giọng đọc của công cụ, mức zoom nếu ảnh hưởng tác vụ.
- Phương pháp: bàn phím + screen reader, cử chỉ cảm ứng + screen reader, hay bàn phím không bật screen reader.
- Trạng thái: có JavaScript, không có JavaScript, mạng chậm, CSS tải lỗi, dữ liệu form rỗng/đã điền...
- Tài khoản và nội dung **thử nghiệm**, không dùng dữ liệu riêng tư thật khi quay màn hình hoặc chia sẻ log.

### 3.2. Chế độ đọc và chế độ tương tác không giống nhau

Trên desktop, nhiều screen reader có một **chế độ duyệt/đọc trang (browse/virtual cursor)** và một **chế độ tương tác với điều khiển (focus/forms mode)**.

Trong chế độ duyệt, một phím chữ như `H` có thể chuyển tới heading tiếp theo. Nhưng khi focus nằm trong ô nhập và screen reader ở chế độ gõ văn bản, cùng phím `H` có thể **đi vào trường nhập** thay vì chuyển heading.

Do đó, nếu một phím tắt “không hoạt động”, hãy kiểm tra **chế độ hiện tại, focus và hướng dẫn của screen reader** trước khi kết luận trang HTML sai.

## 4. Bộ thao tác khởi đầu với trình đọc màn hình

Phím tắt và cử chỉ thay đổi theo phần mềm, phiên bản và bố cục bàn phím. Bảng sau mang tính **định hướng thực hành**; hãy đối chiếu hướng dẫn chính thức của công cụ đang dùng.

| Công cụ | Cách kiểm tra cấu trúc thường dùng | Lưu ý |
| --- | --- | --- |
| NVDA trên Windows | Trong browse mode: `H` tới heading tiếp theo, `Shift+H` lùi; `D` tới landmark tiếp theo; `NVDA+F7` mở Elements List ở những phiên bản hỗ trợ | Phím NVDA thường là Insert hoặc Caps Lock theo cấu hình. |
| NVDA trên Windows | `K` duyệt liên kết, `T` duyệt bảng trong browse mode; `Tab` di chuyển focus tới điều khiển/đối tượng focus được | Điều hướng nhanh bằng chữ không giống Tab. |
| VoiceOver trên macOS | **VO+U** mở Rotor để duyệt các nhóm như headings, landmarks hoặc links, tùy trang và phiên bản | **VO** là tổ hợp phím VoiceOver đã cấu hình (thường Control+Option hoặc Caps Lock). |
| VoiceOver trên iOS | Dùng **Rotor** để chọn loại điều hướng, sau đó vuốt tương ứng; dùng thao tác chạm/khám phá trên màn hình | Trình tự cử chỉ phụ thuộc cấu hình và phiên bản. |
| TalkBack trên Android | Chọn cách điều hướng phù hợp như headings hoặc controls khi có, rồi vuốt chuyển đối tượng | Tên mục và cử chỉ phụ thuộc phiên bản/cấu hình TalkBack. |

**Không cố bấm chữ H trên mọi nền tảng** và kỳ vọng nó có nghĩa chuyển heading. Mục tiêu là thao tác tương đương: **liệt kê hoặc nhảy qua các nhóm cấu trúc** chứ không học thuộc một chuỗi phím duy nhất.

### 4.1. Quy trình điều hướng tối thiểu

1. Mở trang, xác nhận công cụ đã bật và đang hoạt động trong đúng cửa sổ trình duyệt.
2. Nghe tên trang và thử liệt kê các **landmark/regions**.
3. Liệt kê hoặc duyệt các **headings** theo thứ bậc.
4. Liệt kê **liên kết** và hỏi liệu tên từng liên kết có đủ nghĩa khi đứng riêng.
5. Duyệt tới **form controls**, nghe nhãn, loại và trạng thái.
6. Duyệt **bảng** bằng lệnh theo hàng/cột của phần mềm nếu có.
7. Dùng **Tab/Shift+Tab** qua mọi điều khiển tương tác, kết hợp kích hoạt bằng Enter/Space.
8. Kiểm tra cập nhật nội dung, trạng thái mở/đóng, lỗi và thông báo kết quả.

### 4.2. Đừng chỉ dùng một luồng đọc từ đầu tới cuối

Đọc tuần tự có thể vẫn cho người dùng nghe được văn bản của một `<div>` giả heading, nhưng điều đó **không chứng minh heading navigation hoạt động**. Phải kiểm tra ít nhất hai kiểu: **đọc liên tục** và **chuyển theo cấu trúc**.

## 5. Bắt đầu từ tên tài liệu, ngôn ngữ và thứ tự đọc

Trước khi thử từng điều khiển, hãy kiểm tra trang có nói rõ **đây là trang gì, nội dung thuộc ngôn ngữ nào và phần nội dung chính ở đâu**.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký học HTML – Thư viện học tập</title>
</head>
<body>
  <main>
    <h1>Đăng ký học HTML</h1>
    <p>Chọn khóa học phù hợp và gửi thông tin.</p>
  </main>
</body>
</html>
```

### 5.1. Kiểm tra title và h1

- `<title>` mô tả tài liệu trong tab/trình duyệt và thường được công bố khi chuyển trang.
- `<h1>` mô tả nội dung chính hiển thị trong trang.
- Hai tên có thể liên quan nhưng **không phải bắt buộc trùng từng ký tự**; cả hai phải giúp người dùng biết đang ở đâu.

Một tab tên “Trang 1” nhưng heading “Đăng ký học HTML” gây mất định hướng khi người dùng chuyển qua lại nhiều tab. Ngược lại, `<title>` đầy đủ nhưng không có heading chính khiến người dùng khó nhảy tới nội dung.

### 5.2. Kiểm tra lang và nội dung đa ngôn ngữ

```html
<html lang="vi">
  <!-- Nội dung tiếng Việt. -->
</html>
```

`lang="vi"` khai báo ngôn ngữ chính của tài liệu. Khi một đoạn khác ngôn ngữ có ý nghĩa, có thể gắn `lang` tại đoạn đó:

```html
<p>
  Thuật ngữ <span lang="en">screen reader</span>
  chỉ công cụ hỗ trợ đọc nội dung giao diện.
</p>
```

Kiểm tra xem trình đọc màn hình có thể chọn phát âm phù hợp với thiết lập tiếng Việt/tiếng Anh hay không, nhưng **đừng giả định mọi thiết bị đều cài đủ giọng đọc**. Điều cần đánh giá là markup đã mô tả ngôn ngữ chính xác; kết quả âm thanh phụ thuộc cả phần mềm và giọng có sẵn.

### 5.3. Thứ tự đọc khác thứ tự nhìn thấy nếu CSS đổi bố cục

CSS Grid hoặc Flexbox có thể làm một mục nhìn ở bên phải nhưng nằm trước trong DOM. Trình đọc màn hình và bàn phím thường dựa nhiều vào **thứ tự DOM và focus**, không chỉ vị trí thị giác.

Trước khi đổi thứ tự bằng `order` hoặc cách bố cục khác, hãy kiểm tra liệu người dùng nhìn, người dùng nghe và người dùng Tab có cùng hiểu một luồng nội dung hay không. **Đừng dùng CSS để “sửa” một DOM được viết sai thứ tự đọc.**

## 6. Kiểm tra landmarks: vùng trang có tìm được không?

Landmarks giúp người dùng chuyển nhanh giữa các khu vực của tài liệu mà không cần đọc lại toàn bộ header, menu và sidebar.

Một cấu trúc cơ bản:

```html
<body>
  <a href="#noi-dung" class="skip-link">Bỏ qua menu, đến nội dung</a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/bai-hoc">Các bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Học HTML đúng ngữ nghĩa</h1>
    <p>Nội dung bài học nằm ở đây.</p>
  </main>

  <footer>
    <p>Thông tin liên hệ và hỗ trợ.</p>
  </footer>
</body>
```

Khi người dùng mở danh sách landmarks, có thể mong đợi các vùng như **banner**, **navigation**, **main** và **contentinfo** theo thông tin HTML/phạm vi ngữ nghĩa, nhưng **tên công bố cụ thể phụ thuộc trình đọc màn hình và ngữ cảnh**.

### 6.1. Bảng những vùng thường gặp

| HTML | Vai trò thường được công bố | Cách kiểm tra |
| --- | --- | --- |
| `<header>` ở cấp tài liệu thích hợp | Banner | Có vùng đầu trang và không lặp vô cớ? |
| `<nav>` | Navigation | Có nhận biết là menu không? Nếu nhiều nav, tên có phân biệt? |
| `<main>` | Main | Có một vùng nội dung chính dễ nhảy tới không? |
| `<aside>` trong bối cảnh phù hợp | Complementary | Nội dung bổ sung được đặt hợp lý? |
| `<footer>` ở cấp tài liệu thích hợp | Contentinfo | Có vùng thông tin cuối trang không? |
| `<section>` có tên truy cập | Region trong những điều kiện phù hợp | Vùng đó có đủ quan trọng để điều hướng riêng? |
| `<form>` có tên truy cập | Form landmark trong những ngữ cảnh phù hợp | Có tên mô tả mục đích biểu mẫu không? |

**Lưu ý:** Một `<header>` bên trong `<article>` hoặc `<section>` không nhất thiết được công bố là banner toàn trang. Vai trò phụ thuộc **vị trí trong cây ngữ nghĩa**, không chỉ tên thẻ.

### 6.2. Nhiều nav cần phân biệt bằng tên

```html
<nav aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
</nav>

<nav aria-label="Trong bài học">
  <a href="#muc-tieu">Mục tiêu</a>
  <a href="#thuc-hanh">Thực hành</a>
</nav>
```

Nếu cả hai chỉ được công bố “navigation” mà không có tên riêng, người dùng phải đoán menu nào đang được chọn. `aria-label` phù hợp khi không có nhãn hiển thị dành cho vùng; nếu có heading hiển thị, cân nhắc `aria-labelledby` để tránh tên riêng và tên nhìn thấy bất nhất.

### 6.3. Skip link giúp ai và cần thử như thế nào?

```html
<a href="#noi-dung">Bỏ qua điều hướng, tới nội dung chính</a>

<main id="noi-dung">
  <h1>Nội dung chính</h1>
</main>
```

Người dùng bàn phím có thể Tab tới liên kết bỏ qua. Khi kích hoạt, trình duyệt điều hướng tới fragment mục tiêu; cần thử **focus/bước Tab tiếp theo** trong trình duyệt thật để chắc luồng không quay ngược lại menu dài.

Khi đã có `<main>`, nhiều screen reader cũng có lệnh chuyển landmark; **skip link vẫn hữu ích cho người chỉ dùng bàn phím** và không nên bị bỏ chỉ vì landmark đã tồn tại.

### 6.4. Đừng biến mọi section thành landmark

Không phải mọi nhóm nội dung nhỏ đều cần `role="region"` hoặc `aria-label`. Quá nhiều vùng được công bố có thể làm danh sách landmarks dài và rối. Chỉ tạo vùng có tên khi nó là **mốc điều hướng có ích**.

## 7. Kiểm tra headings: thứ bậc nội dung có rõ không?

Người dùng trình đọc màn hình thường **nhảy theo heading** để xem nhanh cấu trúc trang giống như người nhìn lướt các tiêu đề.

Một cấu trúc dễ hiểu:

```html
<main>
  <h1>Hướng dẫn học HTML</h1>

  <section aria-labelledby="muc-tieu">
    <h2 id="muc-tieu">Mục tiêu bài học</h2>
    <p>Hiểu HTML ngữ nghĩa và khả năng tiếp cận.</p>
  </section>

  <section aria-labelledby="thuc-hanh">
    <h2 id="thuc-hanh">Thực hành</h2>

    <h3>Kiểm tra tiêu đề</h3>
    <p>Thử điều hướng lần lượt qua các heading.</p>

    <h3>Kiểm tra liên kết</h3>
    <p>Thử mở danh sách liên kết của trang.</p>
  </section>
</main>
```

Một kết quả có ý nghĩa khi liệt kê headings:

```text
H1  Hướng dẫn học HTML
H2    Mục tiêu bài học
H2    Thực hành
H3      Kiểm tra tiêu đề
H3      Kiểm tra liên kết
```

Các phần mềm có thể hiển thị danh sách dưới dạng cửa sổ hoặc công bố bằng lời nói theo cách khác nhau, nhưng **thứ bậc H1/H2/H3 và tên các mục phải có thể nhận biết**.

### 7.1. Những lỗi cần nghe và phát hiện

- Heading chỉ là `<div class="title">`, nên không xuất hiện trong điều hướng heading.
- Mọi heading đều dùng `<h1>` chỉ vì muốn chữ to, khiến cấu trúc khó theo dõi.
- Trang nhảy từ H1 thẳng tới H4 mà không có lý do cấu trúc, làm người dùng khó hiểu mục con thuộc phần nào.
- Một heading trống hoặc chỉ chứa icon không có tên hữu ích.
- Heading bị ẩn bằng CSS theo cách làm mất khỏi cây tiếp cận dù tác giả tưởng vẫn có thể duyệt.
- Heading nằm trong một vùng bị giấu khi giao diện chưa mở, nhưng bài kiểm thử lại kỳ vọng nó xuất hiện như nội dung đang hiển thị.

**Không có quy tắc đơn giản rằng mọi trang chỉ được phép có đúng một H1**, nhưng dùng một heading chính mô tả chủ đề trang thường giúp tổ chức và thử nghiệm dễ hơn. Điều quan trọng là **cấp bậc phản ánh quan hệ giữa các phần**.

### 7.2. Cỡ chữ không phải ngữ nghĩa heading

```html
<!-- Chưa đúng nếu đây là heading thực sự. -->
<p style="font-size: 24px; font-weight: bold;">Thực hành</p>

<!-- Đúng cấu trúc khi đây là heading cấp hai. -->
<h2>Thực hành</h2>
```

Kiểm tra bằng trình đọc màn hình giúp phát hiện khoảng cách giữa **kiểu nhìn thấy** và **vai trò được công bố** mà thử CSS bằng mắt có thể bỏ sót.

## 8. Liên kết và nút: tên phải đủ nghĩa khi đứng riêng

Người dùng có thể mở danh sách toàn bộ links và chọn một link mà không nghe đoạn văn xung quanh. Vì vậy, tên liên kết cần mô tả đích hoặc tác vụ.

```html
<!-- Khó hiểu khi tách khỏi ngữ cảnh. -->
<a href="/bai-hoc/html">Bấm vào đây</a>

<!-- Rõ đích hơn. -->
<a href="/bai-hoc/html">Đọc bài giới thiệu HTML</a>
```

### 8.1. Phân biệt link với button

| Mục đích | Thành phần phù hợp | Khi screen reader kiểm tra |
| --- | --- | --- |
| Chuyển tới một trang hoặc vị trí | `<a href="...">` | Được nhận biết như liên kết và có tên nói rõ đích. |
| Gửi biểu mẫu | `<button type="submit">` | Được nhận biết là nút gửi với tên rõ. |
| Mở/đóng một khu vực tương tác | `<button type="button">` + trạng thái phù hợp | Có vai trò button và trạng thái khi cần. |
| Kích hoạt tác vụ tại chỗ | `<button>` với type phù hợp | Tab đến được, Enter/Space kích hoạt theo native behavior. |

Không dùng `<a>` không có `href` rồi trông chờ nó hành xử như liên kết; cũng không dùng `<div onclick="...">` làm nút nếu có thể sử dụng `<button>`.

### 8.2. Nút chỉ có icon cần tên truy cập

```html
<!-- Icon thị giác nhưng không có tên đủ nghĩa. -->
<button type="button">
  <span aria-hidden="true">×</span>
</button>

<!-- Có tên rõ để đọc. -->
<button type="button" aria-label="Đóng cửa sổ hướng dẫn">
  <span aria-hidden="true">×</span>
</button>
```

Hoặc đơn giản hơn, nếu giao diện cho phép, dùng **văn bản nhìn thấy**:

```html
<button type="button">Đóng hướng dẫn</button>
```

Trong danh sách nút, cần nghe được tên thể hiện hành động. Tránh các nhãn “Nút 1”, “Click” hoặc chỉ một ký hiệu không có giải thích.

### 8.3. Tên tiếp cận và tên nhìn thấy cần nhất quán

Một nút có chữ “Lưu bản nháp” nhưng `aria-label="Gửi bài"` có thể gây nhầm lẫn giữa người nhìn thấy và người dùng screen reader. Khi không cần tên riêng, **để nội dung nút làm tên** thường là lựa chọn rõ ràng.

## 9. Danh sách, hình ảnh và nội dung có chú thích

Không phải tất cả cấu trúc đều là landmark hoặc heading. Các danh sách, hình minh họa và chú thích cũng cần HTML phù hợp.

### 9.1. Danh sách thực sự là danh sách

```html
<h2>Trình tự kiểm thử</h2>
<ol>
  <li>Kiểm tra tên trang và ngôn ngữ.</li>
  <li>Liệt kê landmarks và headings.</li>
  <li>Kiểm tra form và trạng thái lỗi.</li>
</ol>
```

Phần tử `<ol>` và `<li>` cung cấp cấu trúc danh sách. Screen reader có thể công bố có bao nhiêu mục, vị trí hoặc kiểu danh sách, tùy công cụ. Dùng dấu gạch ngang trong nhiều `<p>` riêng lẻ chỉ mô phỏng bằng mắt, không nhất thiết cung cấp ngữ nghĩa tương đương.

### 9.2. Hình ảnh có nội dung

```html
<figure>
  <img
    src="/images/dom-tree.png"
    width="640"
    height="360"
    alt="Sơ đồ DOM: html chứa head và body; body chứa header, main, footer.">
  <figcaption>Sơ đồ cây DOM đơn giản của một trang.</figcaption>
</figure>
```

`alt` diễn đạt thông tin người dùng cần biết từ hình. `figcaption` là chú thích cho figure, **không thay thế mọi yêu cầu về alt**. Với sơ đồ phức tạp, có thể cần mô tả dài hơn trong nội dung gần hình.

### 9.3. Hình trang trí

```html
<img src="/images/hoa-van.svg" alt="" width="32" height="32">
```

`alt=""` phù hợp khi hình **chỉ trang trí**, không mang thông tin. Không điền `alt="hình ảnh"` cho tất cả hình một cách máy móc.

Khi thử, người dùng screen reader không nên phải nghe hàng loạt tên tệp như “IMG_0987.svg” hoặc “image” không có ngữ cảnh. Nếu file ảnh không tải, văn bản thay thế và mô tả gần đó vẫn cần đủ để hiểu nội dung cốt lõi.

## 10. Bảng dữ liệu: điều hướng hàng/cột phải giữ ngữ cảnh

Một bảng dữ liệu không chỉ là các ô đặt trên lưới. Người dùng không nhìn thấy đường kẻ và màu nền cần biết **ô hiện tại thuộc hàng nào, cột nào**.

Ví dụ:

```html
<table>
  <caption>Tiến độ hoàn thành bài HTML</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Trạng thái</th>
      <th scope="col">Điểm</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc trang</th>
      <td>Hoàn thành</td>
      <td>9</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>Đang học</td>
      <td>Chưa chấm</td>
    </tr>
  </tbody>
</table>
```

Khi dùng lệnh duyệt bảng của screen reader, hãy kiểm tra:

1. Bảng có tên hoặc mô tả ngữ cảnh nhờ `<caption>` hay không?
2. Người dùng có nhận ra đang ở hàng “Cấu trúc trang” và cột “Điểm” khi di chuyển tới giá trị 9 không?
3. Hàng tiêu đề và cột tiêu đề có gắn quan hệ phù hợp nhờ `<th>` và `scope` không?
4. Các hàng có được duyệt theo trật tự hợp lý hay không?
5. Nếu bảng có gộp ô `rowspan`/`colspan`, việc công bố tiêu đề có còn chính xác không?

Với bảng phức tạp có nhiều tầng tiêu đề, có thể cần `id`/`headers` cho các ô dữ liệu. Một bảng chỉ dùng để bố cục hai cột nội dung **không nên được coi là bảng dữ liệu** nếu hoàn toàn không có quan hệ hàng/cột cần diễn đạt.

### 10.1. Bảng nhìn đúng chưa chắc được đọc đúng

```html
<!-- Không tốt: chỉ tô đậm, không tạo tiêu đề dữ liệu. -->
<tr>
  <td><strong>Bài học</strong></td>
  <td><strong>Trạng thái</strong></td>
</tr>
```

Màu nền hoặc `<strong>` không tự cung cấp quan hệ tiêu đề cột giống `<th scope="col">`. Trình đọc màn hình giúp kiểm tra **ngữ nghĩa bảng**, không chỉ khả năng nhìn đường kẻ.

## 11. Biểu mẫu: tên, vai trò, trạng thái và hướng dẫn

Biểu mẫu thường là nơi thử nghiệm screen reader phát hiện nhiều lỗi nhất: trường có hình thức nhưng thiếu label, radio không có tên nhóm, lỗi không liên kết hoặc nút không thể kích hoạt bằng bàn phím.

### 11.1. Một trường có label nhìn thấy

```html
<label for="email-contact">Email liên hệ</label>
<input
  id="email-contact"
  name="email"
  type="email"
  autocomplete="email"
  required>
```

Khi focus vào trường, kiểm tra xem công cụ có cung cấp:

- Tên **“Email liên hệ”**.
- Loại điều khiển hoặc vai trò tương ứng với ô nhập email.
- Trạng thái **bắt buộc** khi hỗ trợ.
- Giá trị hiện tại, nếu có, theo phương thức công bố thích hợp.

`id` phải khớp `for` của label. `name` lại là **khóa gửi dữ liệu**, không tự thay cho label.

### 11.2. Placeholder không phải nhãn

```html
<!-- Không khuyến nghị dùng như tên duy nhất. -->
<input type="email" name="email" placeholder="Email">

<!-- Nên có label bền vững. -->
<label for="email-2">Email liên hệ</label>
<input id="email-2" name="email" type="email"
       placeholder="ban@example.test">
```

Placeholder có thể biến mất khi người dùng nhập và không phải cơ chế thay thế label ổn định. Khi screen reader đọc một ô chỉ có placeholder, kết quả cũng có thể khác theo công cụ; không nên lấy việc nghe được placeholder trên một máy làm bằng chứng form đã có nhãn tốt.

### 11.3. Nhóm radio cần tên nhóm

```html
<fieldset>
  <legend>Cách nhận tài liệu</legend>

  <label>
    <input type="radio" name="delivery" value="online" checked>
    Bản điện tử
  </label>

  <label>
    <input type="radio" name="delivery" value="paper">
    Bản in
  </label>
</fieldset>
```

Kiểm tra:

- Có được công bố **nhóm “Cách nhận tài liệu”** hay không?
- Từng radio có tên “Bản điện tử”, “Bản in” không?
- Trạng thái được chọn có được nhận biết không?
- Phím Tab và phím mũi tên có điều khiển nhóm theo hành vi native phù hợp không?

`<fieldset>` và `<legend>` giúp diễn đạt quan hệ nhóm; một dòng `<p><strong>Cách nhận tài liệu</strong></p>` chỉ trông giống tên nhóm.

### 11.4. Hướng dẫn và lỗi qua aria-describedby

```html
<label for="user-message">Nội dung phản hồi</label>
<p id="message-help">
  Viết ít nhất 10 ký tự theo quy tắc của ví dụ.
</p>
<textarea
  id="user-message"
  name="message"
  minlength="10"
  aria-describedby="message-help"
  required></textarea>
```

Khi xác định lỗi, trang có thể hiển thị:

```html
<label for="message-error">Nội dung phản hồi</label>
<textarea
  id="message-error"
  name="message"
  aria-describedby="message-error-text"
  aria-invalid="true"
  required></textarea>
<p id="message-error-text">
  Bạn cần nhập nội dung phản hồi trước khi gửi.
</p>
```

`aria-invalid="true"` nên phản ánh **trạng thái đã xác định là lỗi**; không nhất thiết gắn lên mọi trường ngay khi trang mới tải. Kiểm tra sau khi server trả lỗi: người dùng có nghe được lỗi, biết trường nào cần sửa và chuyển focus tới nơi phù hợp không?

**Lưu ý:** screen reader và trình duyệt khác nhau về việc công bố các trường trong browse mode/focus mode. Kiểm tra cả khi dùng Tab để focus và khi dùng lệnh điều hướng theo form controls nếu có.

## 12. Sự kiện động: thông báo có được công bố đúng lúc không?

Một trang hiện đại có thể cập nhật thông báo sau khi người dùng nhấn nút, chọn bộ lọc hoặc gửi form bất đồng bộ. Nếu nội dung chỉ xuất hiện trong một `<div>` mới nhưng focus không thay đổi, người dùng có thể **không được thông báo** rằng trạng thái đã khác.

### 12.1. Status không khẩn cấp với role="status"

```html
<button type="button" id="mark-complete">
  Đánh dấu đã đọc trong trang
</button>

<p id="reading-status" role="status"></p>
```

```javascript
const markButton = document.getElementById("mark-complete");
const statusRegion = document.getElementById("reading-status");

markButton?.addEventListener("click", () => {
  if (statusRegion) {
    statusRegion.textContent =
      "Đã đánh dấu đã đọc trong giao diện hiện tại. Chưa lưu lên máy chủ.";
  }
});
```

Vai trò `status` là một vùng cập nhật phù hợp cho thông tin **không khẩn cấp**; nó thường có cơ chế live region lịch sự. Khi kiểm thử, hãy kích hoạt nút và nghe xem thay đổi có được công bố mà **không cắt ngang** một nội dung quan trọng khác hay không.

**Không thông báo “Đã lưu thành công” chỉ vì click xảy ra**. Ví dụ trên cố ý nói “trong giao diện hiện tại” vì không có request hoặc phản hồi server.

### 12.2. Lỗi khẩn và cảnh báo

Với lỗi cần chú ý ngay, đôi khi dùng `role="alert"` hoặc `aria-live="assertive"` ở vị trí phù hợp. Tuy nhiên, dùng chế độ assertive quá nhiều có thể **ngắt lời người dùng liên tục** và gây khó chịu.

Với lỗi biểu mẫu, thường cần đồng thời:

1. Một tóm tắt lỗi rõ ràng bằng chữ.
2. Thông báo cụ thể gần trường.
3. `aria-describedby` trỏ tới thông báo trường.
4. `aria-invalid` khi trường thực sự sai.
5. Quản lý focus hợp lý sau khi xác thực.

Không chỉ gắn `role="alert"` vào một đoạn HTML tĩnh rồi cho rằng mọi screen reader sẽ đọc ngay khi trang tải. Với trang được tải lại sau POST, cần thử cách công bố tiêu đề, focus và thông báo.

### 12.3. Live region không thay đổi vai trò của một đối tượng

Nếu script mở rộng một khu vực, việc thay văn bản “Đã mở” không đủ; nút điều khiển có thể cần `aria-expanded="true"` và tham chiếu `aria-controls` phù hợp. Với phần tử native `<details><summary>`, trình duyệt đã cung cấp một số trạng thái và hành vi mà bạn không cần tự tái tạo.

```html
<details>
  <summary>Giải thích thêm về HTML ngữ nghĩa</summary>
  <p>Ngữ nghĩa giúp trình duyệt và công nghệ hỗ trợ hiểu cấu trúc.</p>
</details>
```

Kiểm tra bằng bàn phím và screen reader: summary có tên, có trạng thái mở/đóng và phần nội dung bên trong chỉ được điều hướng khi phù hợp.

## 13. Dialog và quản lý focus: cấu trúc phải đúng trong trạng thái tương tác

Một hộp thoại modal có thể nhìn rất đẹp nhưng khiến người dùng screen reader mắc kẹt nếu không có tên, không quản lý focus hoặc không có nút Đóng.

```html
<button id="open-help" type="button" hidden>
  Mở hướng dẫn nộp bài
</button>

<dialog id="help-dialog" aria-labelledby="help-dialog-title">
  <h2 id="help-dialog-title">Hướng dẫn nộp bài</h2>
  <p>Kiểm tra nội dung và đính kèm tệp đúng yêu cầu.</p>

  <form method="dialog">
    <button type="submit">Đóng hướng dẫn</button>
  </form>
</dialog>
```

```javascript
const openHelp = document.getElementById("open-help");
const helpDialog = document.getElementById("help-dialog");

if (openHelp && helpDialog &&
    typeof helpDialog.showModal === "function") {
  openHelp.addEventListener("click", () => {
    if (!helpDialog.open) helpDialog.showModal();
  });

  openHelp.hidden = false;
}
```

Khi thử dialog, kiểm tra:

- Người dùng có nghe được **tên “Hướng dẫn nộp bài”** và biết đây là dialog không?
- Khi modal mở, focus có chuyển tới nội dung/điều khiển phù hợp không?
- Tab có di chuyển trong các điều khiển của modal thay vì chạy vào nền trang không?
- Có **nút Đóng bằng chữ** đủ rõ và kích hoạt bằng bàn phím không?
- Sau khi đóng, focus có trở lại nút mở hoặc vị trí hợp lý không?
- Esc hoặc thao tác đóng của nền tảng có hoạt động theo chính sách dialog không?
- Nếu JavaScript không chạy, nội dung hướng dẫn có **đường đọc độc lập** trên trang hay liên kết ngoài không?

Nút đóng qua `<form method="dialog">` không gửi dữ liệu lên server; nó chỉ đóng dialog theo cơ chế native. Nếu dialog chứa form nhập liệu, cần thiết kế rõ nút lưu/hủy và không lồng các `<form>` sai cấu trúc.

### 13.1. Đừng khóa focus bằng div giả modal

```html
<!-- Dễ sai nếu chỉ tô nền mà không quản lý vai trò/focus. -->
<div class="overlay">
  <div class="popup">Nội dung hộp thoại</div>
</div>
```

Một hộp nổi từ `<div>` không tự có hành vi modal. Nên ưu tiên `<dialog>` native với `showModal()` khi phù hợp, hoặc triển khai đầy đủ vai trò, trạng thái, focus, bàn phím và đường thoát nếu môi trường có yêu cầu riêng.

## 14. Trật tự Tab, con trỏ đọc và các vùng bị ẩn

**Con trỏ đọc của trình đọc màn hình không đồng nghĩa với focus bàn phím.** Khi một người dùng di chuyển bằng phím heading navigation, điểm đọc có thể thay đổi nhưng focus không nhất thiết chuyển tới một điều khiển. Ngược lại, Tab chuyển focus giữa các phần tử có thể focus, không ghé tất cả đoạn văn.

### 14.1. Hai vòng kiểm thử độc lập

**Vòng A — điều hướng cấu trúc:**

- Duyệt headings, landmarks, lists, links, tables.
- Đọc đoạn văn và kiểm tra ngữ cảnh.
- Xác minh các vùng bị ẩn không vô tình xuất hiện trong điều hướng.

**Vòng B — bàn phím/focus:**

- Tab và Shift+Tab qua liên kết, nút, ô nhập, select.
- Enter/Space kích hoạt theo hành vi native.
- Mở/đóng menu, details, dialog.
- Quan sát focus có nhìn thấy và theo thứ tự hợp lý không.

Một trang có thể vượt vòng A nhưng thất bại vòng B: ví dụ nút được screen reader đọc đúng tên nhưng bị script vô hiệu hóa sai hoặc bị một lớp phủ che không thể click/Tab.

### 14.2. CSS ẩn nội dung ảnh hưởng điều hướng

```html
<div hidden>Nội dung chưa được mở.</div>

<div style="display: none">Nội dung cũng bị ẩn.</div>

<div aria-hidden="true">Nội dung được loại khỏi cây tiếp cận.</div>
```

Ba cơ chế khác nhau và cần dùng đúng mục đích. Nội dung thực sự không được hiển thị/thao tác có thể dùng `hidden` hoặc CSS tương ứng. `aria-hidden="true"` chỉ tác động phần khả năng tiếp cận, **không tự ngăn focus hoặc click** trên các điều khiển bên trong.

Không để phần tử có thể focus nằm trong một nhánh `aria-hidden="true"` mà vẫn tham gia Tab; người dùng có thể focus tới một điều khiển mà screen reader không công bố đủ.

### 14.3. Nội dung chỉ ẩn bằng vị trí trên màn hình

Một phần tử được đẩy ra ngoài viewport bằng CSS có thể vẫn nằm trong accessibility tree, tùy cách thực hiện. Với nội dung **chỉ muốn ẩn khỏi mắt nhưng vẫn có cho screen reader**, dùng kỹ thuật visually-hidden đã được thử nghiệm thay vì đơn giản `display:none`.

Nếu đây là một heading hoặc nhãn quan trọng, thường tốt hơn là **để nó nhìn thấy** để mọi nhóm người dùng đều có cấu trúc rõ ràng.

## 15. Trang HTML mẫu hoàn chỉnh để kiểm tra cấu trúc

Trang mẫu sau có **skip link, header, hai vùng navigation, main, heading theo cấp, danh sách, bảng có caption, form có label/fieldset, footer, một status region** và script tùy chọn. Phần nội dung cốt lõi có sẵn trong HTML; nếu JavaScript không chạy, trang vẫn hiển thị và form vẫn có thể gửi tới endpoint được triển khai.

**Các URL như `/phan-hoi`, `/khoa-hoc` là đường dẫn minh họa.** Khi đưa vào ứng dụng thật, máy chủ phải triển khai và bảo vệ endpoint tương ứng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description"
        content="Trang mẫu kiểm thử cấu trúc HTML với trình đọc màn hình.">
  <title>Kiểm tra khả năng tiếp cận – WEB_HTML</title>

  <style>
    body {
      max-width: 52rem;
      margin: 0 auto;
      padding: 1rem;
      font-family: system-ui, sans-serif;
      line-height: 1.55;
    }
    .skip-link {
      position: absolute;
      left: 0.5rem;
      top: -5rem;
      background: white;
      padding: 0.5rem;
    }
    .skip-link:focus {
      top: 0.5rem;
    }
    a:focus-visible, button:focus-visible,
    input:focus-visible, textarea:focus-visible,
    select:focus-visible {
      outline: 3px solid #15599c;
      outline-offset: 3px;
    }
    label { display: block; margin-top: 0.75rem; }
    input, select, textarea, button { font: inherit; }
    input, select, textarea {
      box-sizing: border-box;
      max-width: 100%;
      width: 100%;
      padding: 0.5rem;
    }
    table {
      border-collapse: collapse;
      width: 100%;
    }
    th, td {
      border: 1px solid #888;
      padding: 0.45rem;
      text-align: left;
    }
    button { margin-top: 0.75rem; padding: 0.5rem 0.9rem; }
  </style>
</head>

<body>
  <a class="skip-link" href="#noi-dung">
    Bỏ qua điều hướng, đến nội dung chính
  </a>

  <header>
    <p>Thư viện học HTML</p>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/khoa-hoc">Danh sách khóa học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Kiểm tra cấu trúc trang</h1>
    <p>
      Trang này là mẫu để duyệt theo vùng,
      tiêu đề, bảng và điều khiển biểu mẫu.
    </p>

    <nav aria-label="Trong bài học">
      <a href="#muc-tieu">Mục tiêu</a>
      <a href="#tien-do">Tiến độ</a>
      <a href="#phan-hoi">Phản hồi</a>
    </nav>

    <section aria-labelledby="muc-tieu">
      <h2 id="muc-tieu">Mục tiêu</h2>
      <ol>
        <li>Nhận biết các landmarks và headings.</li>
        <li>Kiểm tra quan hệ tiêu đề bảng.</li>
        <li>Điền và gửi biểu mẫu có label.</li>
      </ol>

      <details>
        <summary>Giải thích thêm về điều hướng</summary>
        <p>
          Người dùng có thể duyệt bằng tiêu đề hoặc
          dùng Tab để chuyển giữa các điều khiển.
        </p>
      </details>
    </section>

    <section aria-labelledby="tien-do">
      <h2 id="tien-do">Tiến độ ví dụ</h2>
      <table>
        <caption>Bảng tiến độ hai bài học</caption>
        <thead>
          <tr>
            <th scope="col">Bài học</th>
            <th scope="col">Trạng thái</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Landmarks</th>
            <td>Đã học</td>
          </tr>
          <tr>
            <th scope="row">Biểu mẫu</th>
            <td>Đang học</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section aria-labelledby="phan-hoi">
      <h2 id="phan-hoi">Gửi phản hồi</h2>

      <form action="/phan-hoi" method="post">
        <fieldset>
          <legend>Thông tin phản hồi</legend>

          <label for="email">Email liên hệ</label>
          <input id="email"
                 name="email"
                 type="email"
                 autocomplete="email"
                 required>

          <label for="topic">Chủ đề</label>
          <select id="topic" name="topic" required>
            <option value="">Chọn chủ đề</option>
            <option value="headings">Tiêu đề</option>
            <option value="forms">Biểu mẫu</option>
          </select>

          <label for="message">Nội dung phản hồi</label>
          <p id="message-hint">
            Mô tả lỗi bạn gặp khi dùng bàn phím
            hoặc trình đọc màn hình.
          </p>
          <textarea id="message"
                    name="message"
                    rows="4"
                    aria-describedby="message-hint"
                    required></textarea>
        </fieldset>

        <button type="submit">Gửi phản hồi</button>
      </form>

      <button id="mark-read" type="button" hidden>
        Đánh dấu đã đọc trong trang
      </button>
      <p id="reading-status" role="status"></p>
    </section>
  </main>

  <footer>
    <p>Trang học thử nghiệm về HTML ngữ nghĩa.</p>
  </footer>

  <script>
    const markButton = document.getElementById("mark-read");
    const statusRegion = document.getElementById("reading-status");

    if (markButton && statusRegion) {
      markButton.addEventListener("click", () => {
        statusRegion.textContent =
          "Đã đánh dấu đã đọc trong giao diện này; " +
          "chưa lưu lên máy chủ.";
      });

      markButton.hidden = false;
    }
  </script>
</body>
</html>
```

### 15.1. Kỳ vọng khi kiểm tra mẫu

| Thao tác kiểm tra | Kết quả cần xác minh |
| --- | --- |
| Mở danh sách landmarks | Có thể định vị các vùng chính như banner, hai navigation có tên khác nhau, main, contentinfo theo khả năng hỗ trợ. |
| Mở danh sách headings | Có H1 “Kiểm tra cấu trúc trang”; H2 “Mục tiêu”, “Tiến độ ví dụ”, “Gửi phản hồi”. |
| Mở danh sách links | Các liên kết có tên mô tả đích/điểm đến, không chỉ “Bấm vào đây”. |
| Chuyển tới details | Summary có tên rõ và có thể nhận biết trạng thái mở/đóng. |
| Duyệt bảng bằng lệnh bảng | Có tên bảng, hàng/cột và quan hệ tiêu đề hợp lý. |
| Tab qua form | Email, chủ đề, textarea và nút gửi có tên/vai trò nhận biết được. |
| Chọn/nhấn nút đánh dấu đã đọc khi script có sẵn | Vùng status được cập nhật bằng thông báo không khẳng định đã lưu lên server. |
| Tắt JavaScript | Nút phụ trợ bị ẩn; trang, bảng, details và form HTML vẫn có chức năng nền tảng. |
| Tắt CSS | Nội dung vẫn có heading, label, bảng và nút native; skip link hiển thị theo quy tắc HTML. |
| Mạng lỗi khi gửi form | Không được giả định đã gửi thành công; endpoint cần trả kết quả hoặc lỗi phù hợp. |

**Kết quả lời đọc cụ thể khác nhau theo screen reader.** Ví dụ người dùng có thể nghe “main landmark” hoặc cụm tương đương ngôn ngữ khác; hãy ghi lại **vai trò và tên có đúng không**, không chỉ so khớp âm thanh từng từ.

## 16. Quy trình kiểm thử từng bước trên một trang thật

Khi đánh giá một bài học hoặc sản phẩm thực, nên dùng một kịch bản cố định để lần sau kiểm tra lại đúng vấn đề.

### Bước 1 — Bắt đầu ở đầu trang

- Mở trang mới hoặc tải lại bằng một trạng thái kiểm thử đã biết.
- Nghe tên trang, xác định ngôn ngữ và heading chính.
- Kiểm tra có nội dung/cảnh báo nào bật lên bất ngờ trước khi người dùng bắt đầu không.
- Nếu trang tự đổi focus ngay khi tải, ghi lại nguyên nhân và đánh giá ảnh hưởng.

### Bước 2 — Duyệt landmarks

- Mở danh sách hoặc di chuyển qua vùng landmark bằng công cụ.
- Tìm main, navigation, banner và contentinfo nếu phù hợp với cấu trúc trang.
- Xem các navigation có tên khác nhau khi cùng trang có nhiều menu không.
- Dùng skip link bằng bàn phím; xác nhận hoạt động điều hướng tới nội dung.

### Bước 3 — Duyệt headings

- Liệt kê mọi heading theo trình tự và cấp độ.
- Chỉ dùng danh sách headings, thử tự phác họa bố cục trang mà không nhìn giao diện.
- Xác định mục nào chỉ trông giống heading bằng CSS nhưng không hiện trong danh sách.
- Kiểm tra có heading rỗng, không có tên hoặc bị đặt sai cấp nghiêm trọng không.

### Bước 4 — Duyệt liên kết và nút

- Mở danh sách links nếu có.
- Đọc từng tên mà không dựa vào đoạn văn xung quanh.
- Dùng Tab qua các buttons và links; xác nhận tên, vai trò và khả năng kích hoạt.
- Kiểm tra icon button, link mở tab mới và link tải tệp có mô tả đủ cho người dùng không.

### Bước 5 — Duyệt nội dung dữ liệu

- Chọn một danh sách và nghe vai trò/các mục nếu công cụ hỗ trợ.
- Duyệt bảng dữ liệu theo ô, hàng, cột; đối chiếu caption và tiêu đề liên quan.
- Tới ảnh có nghĩa; xác nhận văn bản alt không chỉ là tên file.
- Nếu có video/audio, kiểm tra có caption/transcript hoặc cơ chế tiếp cận phù hợp theo loại nội dung, không chỉ nhìn nút play.

### Bước 6 — Hoàn thành biểu mẫu

- Tab tới từng trường; nghe label, loại, trạng thái và hướng dẫn.
- Thử gửi khi thiếu dữ liệu bắt buộc hoặc nhập sai một trường.
- Xác nhận thông báo lỗi chỉ ra vấn đề và cho biết cách sửa.
- Sửa lỗi rồi gửi lại; đánh giá phản hồi từ server hay giao diện.
- Không dùng thông tin nhận diện cá nhân thật để thử.

### Bước 7 — Kiểm tra tương tác và cập nhật

- Mở/đóng `<details>`, menu, accordion hoặc dialog có trong trang.
- Kiểm tra trạng thái `aria-expanded`/`aria-selected`/`aria-checked` khi thực sự áp dụng cho widget tương ứng.
- Quan sát focus trước và sau khi modal xuất hiện/đóng.
- Kích hoạt thông báo live region; xác nhận thông báo được công bố **đúng lúc** và không lặp gây quá tải.

### Bước 8 — Thử khi tài nguyên thiếu

- Tắt JavaScript và kiểm tra nội dung, điều hướng, form native còn sử dụng được theo yêu cầu sản phẩm.
- Chặn CSS hoặc chậm tải tài nguyên để kiểm tra nội dung vẫn đọc đúng thứ tự.
- Giả lập kết nối chậm hoặc phản hồi lỗi khi gửi form; không công bố thành công khi chưa có kết quả thật.
- Thử viewport hẹp/phóng to và kiểm tra Tab, không để điều khiển bị che.

### Bước 9 — Ghi nhận và sửa lỗi

- Ghi **bước tái hiện**, **kỳ vọng**, **kết quả nghe/điều hướng thực tế**.
- Xác định HTML, ARIA, CSS, script hoặc khả năng hỗ trợ phần mềm là nguyên nhân có thể.
- Sửa bằng ngữ nghĩa native khi có thể, chạy lại kịch bản cũ.
- Nếu chỉ xảy ra trên một tổ hợp browser/screen reader, ghi rõ phạm vi thay vì tuyên bố trang luôn lỗi hoặc luôn đúng.

## 17. Phân biệt lỗi markup với khác biệt của phần mềm

Khi nghe điều gì không mong đợi, không nên kết luận ngay rằng “NVDA sai” hoặc “HTML sai”. Hãy thu thập thêm bằng chứng.

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra tiếp |
| --- | --- | --- |
| Heading nhìn thấy nhưng không có trong headings list | Tác giả dùng div/p thay vì h1–h6; hoặc nội dung bị ẩn | Xem markup và accessibility tree trong DevTools. |
| Hai navigation không phân biệt | Cả hai nav thiếu tên riêng | Thêm nhãn phù hợp cho từng nav; thử lại. |
| Trường form chỉ được đọc là “edit” hoặc có tên không đúng | Label thiếu, `for`/`id` không khớp, aria-label sai | Kiểm tra accessible name trong DevTools và focus bằng Tab. |
| Nút icon không có tên | Chỉ có SVG/icon trang trí, không có text hoặc aria-label phù hợp | Dùng button với text/aria-label rõ. |
| Bảng đọc giá trị nhưng không có ngữ cảnh cột | Dùng td thay th, thiếu scope hoặc cấu trúc bảng phức tạp | Kiểm tra quan hệ header và dùng lệnh duyệt bảng. |
| Lỗi hiện bằng mắt nhưng không được công bố | Chỉ tô viền đỏ, lỗi không gắn trường; thiếu focus/live region | Thêm thông báo bằng chữ và quan hệ phù hợp. |
| Screen reader đọc nội dung đang được CSS ẩn theo cách bất ngờ | Dùng kỹ thuật off-screen, opacity hoặc aria-hidden không phù hợp | Xác định liệu nội dung có nằm trong cây tiếp cận và Tab order không. |
| Phím heading không hoạt động khi đang nhập | Screen reader đang ở focus/forms mode | Đổi về browse mode hoặc dùng thao tác tương ứng. |
| Lời đọc khác giữa hai screen reader | Khác API nền tảng, cấu hình/phiên bản hoặc cách diễn đạt | So sánh tên, vai trò, trạng thái và khả năng hoàn thành tác vụ. |
| Dialog đóng nhưng focus “mất” | Quản lý focus sai, nút kích hoạt đã bị xóa/ẩn | Thử quay lại focus và hành vi đóng/mở. |
| Nội dung cập nhật không được đọc đúng lúc | Live region được tạo quá muộn, cập nhật không phù hợp, hoặc thiếu thông báo | Kiểm tra vùng đã tồn tại, cập nhật và khả năng hỗ trợ. |

**Accessibility tree trong DevTools là công cụ chẩn đoán, không phải bằng chứng duy nhất.** Nó cho biết trình duyệt đang công bố thông tin theo một API/khung nhìn, nhưng **người dùng thật** còn tương tác thông qua trình đọc màn hình và chế độ điều khiển cụ thể.

### 17.1. Sửa ngữ nghĩa trước, thêm ARIA sau

Ví dụ nút giả:

```html
<!-- Sai khi dùng làm nút nếu thiếu nhiều xử lý. -->
<div onclick="submitForm()">Gửi phản hồi</div>

<!-- Tốt hơn: nút submit native. -->
<button type="submit">Gửi phản hồi</button>
```

Thêm `role="button"` vào div chỉ bổ sung vai trò được công bố, **không tự cấp mọi hành vi bàn phím, focus, biểu mẫu và trạng thái disabled** như button native. Nếu dùng native element được, nên dùng luôn.

## 18. Lập biên bản kiểm thử và ưu tiên sửa lỗi

Một biên bản hữu ích có thể được người khác làm lại để xác minh, thay vì chỉ viết “screen reader đọc chưa tốt”.

Mẫu ghi nhận:

| Trường | Ví dụ |
| --- | --- |
| Trang | `/khoa-hoc/html/dang-ky` |
| Kịch bản | Duyệt danh sách headings |
| Môi trường | Windows, NVDA + Firefox; ghi phiên bản thật khi kiểm thử |
| Bước tái hiện | Mở trang; chuyển browse mode; mở danh sách headings |
| Kỳ vọng | Có heading “Đăng ký học HTML” ở cấp 1 |
| Thực tế | Chữ tiêu đề nhìn thấy nhưng không nằm trong danh sách headings |
| Nguyên nhân nghi ngờ | Dùng `<div class="hero-title">` thay `<h1>` |
| Ảnh hưởng | Người dùng khó định vị nội dung chính và điều hướng theo heading |
| Sửa đề xuất | Dùng `<h1>` rồi kiểm tra lại danh sách |
| Trạng thái | Chưa sửa / Đã sửa và kiểm lại, kèm ngày/phiên bản |

### 18.1. Ưu tiên theo ảnh hưởng thực tế

Một vấn đề làm người dùng **không thể gửi form, không thể thoát dialog hoặc không thể tiếp cận nội dung chính** thường cần xử lý trước một khác biệt nhỏ về cách screen reader đọc dấu câu.

Không nên phân loại lỗi chỉ bằng việc công cụ tự động có báo đỏ hay không. Đánh giá **mức ảnh hưởng đến tác vụ**, số người bị ảnh hưởng, đường đi thay thế và mức độ rủi ro của tính năng.

### 18.2. Liên hệ các nhóm yêu cầu tiếp cận

Những kiểm tra trong bài liên quan đến các tiêu chí phổ biến của WCAG, chẳng hạn:

- **1.1.1 Non-text Content** – nội dung không phải văn bản có thay thế thích hợp.
- **1.3.1 Info and Relationships** – cấu trúc và quan hệ không chỉ biểu diễn bằng kiểu nhìn thấy.
- **2.1.1 Keyboard** – chức năng sử dụng được bằng bàn phím.
- **2.4.1 Bypass Blocks** – có cách bỏ qua khối lặp.
- **2.4.2 Page Titled** – trang có tiêu đề mô tả mục đích.
- **2.4.3 Focus Order** – thứ tự focus giữ được ý nghĩa và khả năng thao tác.
- **2.4.6 Headings and Labels** – heading và label mô tả mục đích.
- **3.1.1 Language of Page** – ngôn ngữ chính được xác định.
- **3.3.1 Error Identification** và **3.3.2 Labels or Instructions** – lỗi và hướng dẫn nhập có thể hiểu.
- **4.1.2 Name, Role, Value** – điều khiển có tên, vai trò, trạng thái phù hợp.
- **4.1.3 Status Messages** – thông báo trạng thái có thể được công bố thích hợp.

Đây là **bản đồ tham chiếu để đặt câu hỏi kiểm thử**, không phải khẳng định rằng chạy một screen reader là đã đánh giá đầy đủ tất cả tiêu chí WCAG.

## 19. Bài thực hành: kiểm tra và sửa trang đăng ký bài học

**Bối cảnh:** Một trang đăng ký khóa học HTML đang có bốn vấn đề:

- Tên khóa học trông giống H1 nhưng thực ra là `<div>`.
- Menu chính và menu trong bài học đều là `<nav>` nhưng không có tên phân biệt.
- Email chỉ có placeholder, không có `<label>`.
- Nút “Gửi” được tạo từ `<span>` có click handler, không có cơ chế submit native.

Đoạn mã ban đầu (cố ý có lỗi để sửa):

```html
<div class="big-title">Đăng ký học HTML</div>

<nav>
  <a href="/">Trang chủ</a>
  <a href="/bai-hoc">Bài học</a>
</nav>

<nav>
  <a href="#gioi-thieu">Giới thiệu</a>
  <a href="#dang-ky">Đăng ký</a>
</nav>

<section id="gioi-thieu">
  <div class="section-title">Giới thiệu</div>
  <p>Khóa học giúp bạn hiểu HTML ngữ nghĩa.</p>
</section>

<section id="dang-ky">
  <div class="section-title">Đăng ký</div>
  <form action="/dang-ky" method="post">
    <input type="email" name="email" placeholder="Email">
    <span onclick="sendRegistration()">Gửi</span>
  </form>
</section>
```

**Đề bài A — Sửa HTML:**

1. Tạo tài liệu hợp lệ với `<!doctype html>`, `<html lang="vi">`, `<head><title>` và `<main>`.
2. Đổi tiêu đề chính thành `<h1>Đăng ký học HTML</h1>`.
3. Dùng hai `<nav>` có tên **“Điều hướng chính”** và **“Trong bài học”**.
4. Đổi các tiêu đề phần thành `<h2>` và bảo đảm liên kết fragment đi tới đúng `id`.
5. Thêm một skip link tới `<main id="noi-dung">`.
6. Thêm `<label for="email-register">Email liên hệ</label>` và `id="email-register"` cho input; dùng `autocomplete="email"` nếu phù hợp.
7. Thay span click handler bằng `<button type="submit">Gửi đăng ký</button>`.
8. Thêm đoạn hướng dẫn nhập bằng chữ nếu cần và giữ cơ chế gửi form HTML khi JavaScript tắt.
9. Nếu dùng CSS để ẩn skip link trước khi focus, bảo đảm link **hiển thị khi focus**.

**Đề bài B — Thử bằng trình đọc màn hình:**

1. Mở danh sách landmarks, xác nhận có main và hai navigation phân biệt.
2. Mở danh sách headings, xác nhận có H1 cùng các H2 tương ứng.
3. Mở danh sách links, đọc tên từng liên kết và thử chuyển tới đoạn đích.
4. Tab tới ô email; ghi tên/vai trò/trạng thái được công bố.
5. Nhập email giả `learner@example.test`, Tab tới nút “Gửi đăng ký” và kích hoạt bằng bàn phím.
6. Thử email sai cú pháp; ghi lại thông báo native của trình duyệt và cách công cụ công bố.
7. Tắt JavaScript, tải lại, xác nhận vẫn có thể điền/gửi form nếu endpoint máy chủ được triển khai.
8. Tắt CSS và kiểm tra thứ tự nội dung, heading, nhãn.
9. Ghi rõ **trình duyệt và screen reader** đang dùng, không chỉ “đã thử bằng screen reader”.
10. Đối chiếu cùng tác vụ bằng bàn phím **không bật screen reader**, kiểm tra đường focus.

**Đề bài C — Kiểm tra lỗi động:**

Giả sử server trả kết quả: “Địa chỉ email chưa được chấp nhận; hãy kiểm tra và thử lại.” Hãy thiết kế HTML lỗi có:

- Một thông báo dễ nhìn bằng chữ.
- `aria-invalid="true"` trên trường đã bị xác định sai.
- `aria-describedby` nối tới đoạn lỗi.
- Không in lại mật khẩu, token hoặc dữ liệu bí mật.
- Một đường sửa và gửi lại bằng HTML.

**Đề bài D — Lập biên bản:**

Ghi tối thiểu bốn phát hiện, mỗi phát hiện có **bước tái hiện, kết quả mong đợi, kết quả thực tế, mức ảnh hưởng và cách sửa**. Phân loại rõ lỗi HTML với khác biệt do chế độ screen reader hoặc tổ hợp trình duyệt.

### Gợi ý cấu trúc sửa

```html
<a href="#noi-dung">Bỏ qua điều hướng, đến nội dung</a>

<header>
  <nav aria-label="Điều hướng chính">
    <a href="/">Trang chủ</a>
    <a href="/bai-hoc">Bài học</a>
  </nav>
</header>

<main id="noi-dung">
  <h1>Đăng ký học HTML</h1>

  <nav aria-label="Trong bài học">
    <a href="#gioi-thieu">Giới thiệu</a>
    <a href="#dang-ky">Đăng ký</a>
  </nav>

  <section aria-labelledby="gioi-thieu">
    <h2 id="gioi-thieu">Giới thiệu</h2>
    <p>Khóa học giúp bạn hiểu HTML ngữ nghĩa.</p>
  </section>

  <section aria-labelledby="dang-ky">
    <h2 id="dang-ky">Đăng ký</h2>
    <form action="/dang-ky" method="post">
      <label for="email-register">Email liên hệ</label>
      <input id="email-register"
             name="email"
             type="email"
             autocomplete="email"
             required>
      <button type="submit">Gửi đăng ký</button>
    </form>
  </section>
</main>
```

Đây là **đoạn body chính để tự đối chiếu**, không phải tài liệu HTML hoàn chỉnh. Đường `/dang-ky` là endpoint giả định; form chỉ xác nhận đăng ký thật khi máy chủ xử lý và trả kết quả đáng tin cậy.

### Câu hỏi tự kiểm tra

1. Vì sao nhìn thấy chữ to, đậm không chứng minh đó là heading?
2. Điều gì khác nhau giữa **điều hướng theo headings** và **Tab qua điều khiển**?
3. Vì sao cần kiểm tra landmarks khi trang có nhiều khu vực?
4. Hai `<nav>` trên cùng trang nên được phân biệt thế nào?
5. `<title>` khác `<h1>` ở vai trò gì?
6. Vì sao `placeholder` không nên thay nhãn của trường?
7. Khi screen reader đọc một radio, cần nhận biết những thông tin gì?
8. `<th scope="col">` hỗ trợ việc duyệt bảng ra sao?
9. `role="status"` phù hợp với loại cập nhật nào?
10. Khi form có lỗi, chỉ tô viền đỏ đã đủ chưa?
11. Tại sao `<button>` tốt hơn `<div onclick>` cho tác vụ nhấn?
12. Vì sao cần thử modal bằng bàn phím ngoài việc chỉ nghe tên dialog?
13. Nếu JS không chạy, trang mẫu nên còn nội dung và chức năng gì?
14. Một kết quả khác nhau giữa NVDA và VoiceOver có tự chứng minh HTML sai không?
15. Kiểm thử screen reader có thay thế đánh giá WCAG và thử nghiệm với người dùng thực không?

**Đối chiếu nhanh:** (1) CSS không tạo vai trò heading; dùng `h1–h6`. (2) Heading navigation theo cấu trúc; Tab chuyển focus tới phần tử tương tác. (3) Để tới nhanh vùng chính/menu/phụ trợ. (4) Đặt tên phù hợp, thường dùng `aria-label` hoặc heading liên kết. (5) Title định danh tài liệu/tab; H1 định danh nội dung chính. (6) Placeholder không bền vững và không thay accessible label đúng nghĩa. (7) Tên, vai trò radio, trạng thái chọn và tên nhóm. (8) Gắn quan hệ tiêu đề cho cột. (9) Thông tin trạng thái không khẩn cấp. (10) Chưa, cần thông báo bằng chữ và liên kết phù hợp. (11) Button có ngữ nghĩa và bàn phím native. (12) Vì focus, Tab và đường thoát có thể sai. (13) Heading, nội dung, điều hướng và form HTML cần thiết. (14) Không, cần kiểm tra môi trường, chế độ và markup. (15) Không.

## 20. Ghi nhớ và cách áp dụng

- Trình đọc màn hình là **công cụ kiểm chứng cấu trúc và khả năng hoàn thành tác vụ**, không chỉ công cụ đọc toàn văn trang.
- Luôn kiểm tra **landmarks**, **headings**, **links**, **lists**, **tables**, **forms**, **focus**, **dialog** và **status updates**, không chỉ lắng nghe đoạn đầu.
- **HTML ngữ nghĩa trước, ARIA bổ sung sau.** `<h1>`, `<main>`, `<nav>`, `<button>`, `<label>` và `<th>` mang thông tin mà CSS đơn thuần không diễn đạt.
- **Con trỏ đọc và focus bàn phím khác nhau.** Một trang phải vượt cả điều hướng theo cấu trúc lẫn tương tác Tab/Enter/Space.
- Tên, vai trò, trạng thái và thông báo phải có **ngữ cảnh rõ ràng**, nhưng câu chữ mà screen reader phát ra có thể khác nhau giữa phần mềm và phiên bản.
- Khi JavaScript/CSS, ảnh hoặc mạng gặp lỗi, **nội dung cốt lõi, cấu trúc và đường tương tác nền tảng vẫn cần dùng được** theo yêu cầu sản phẩm.
- Mỗi lỗi cần **bước tái hiện, tổ hợp browser–screen reader, kỳ vọng và kết quả thực tế**; sau sửa phải kiểm tra lại cùng kịch bản.
- Kiểm tra bằng trình đọc màn hình là **một phần** của đánh giá khả năng tiếp cận, không thay kiểm thử với người dùng thực hoặc các kỹ thuật kiểm tra khác.

### Tài liệu tham khảo

- [W3C WAI – Hướng dẫn đánh giá khả năng tiếp cận web](https://www.w3.org/WAI/test-evaluate/).
- [W3C WAI – Hướng dẫn và mẫu thiết kế tiếp cận](https://www.w3.org/WAI/tutorials/).
- [WCAG 2.2 – Web Content Accessibility Guidelines](https://www.w3.org/TR/WCAG22/).
- [NV Access – Hướng dẫn sử dụng NVDA](https://www.nvaccess.org/files/nvda/documentation/userGuide.html).
- [Apple – Hướng dẫn VoiceOver trên Mac](https://support.apple.com/guide/voiceover/welcome/mac).

Hãy bắt đầu bằng **một trang có tác vụ rõ ràng**, thử trọn vẹn từ điều hướng tới gửi biểu mẫu, ghi lại lỗi có thể tái hiện và sửa từ ngữ nghĩa HTML. Khi người dùng có thể **tìm đúng nơi, hiểu đúng nội dung và hoàn thành đúng tác vụ**, bài kiểm tra cấu trúc bằng trình đọc màn hình mới thực sự có giá trị.

