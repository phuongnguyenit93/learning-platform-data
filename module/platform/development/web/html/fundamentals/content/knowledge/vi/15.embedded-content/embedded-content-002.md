# `title` cho `iframe` và mô tả nội dung được nhúng

Trong chương **Nội dung nhúng** của **WEB_HTML**, phần tử `<iframe>` cho phép hiển thị một tài liệu HTML khác bên trong trang hiện tại. Ví dụ thường gặp là video, bản đồ, biểu mẫu hoặc bảng điều khiển do một dịch vụ khác cung cấp. Nhưng người dùng không phải lúc nào cũng **nhìn thấy khung** hoặc đoán được nó chứa gì. Nếu trang có nhiều iframe không được đặt tên, người sử dụng trình đọc màn hình có thể phải đi vào từng khung để tìm đúng nội dung.

Thuộc tính `title` trên `<iframe>` cung cấp **tên mô tả mục đích hoặc chủ đề của khung nhúng**. Đây là một chi tiết nhỏ nhưng quan trọng để tài liệu HTML có ngữ nghĩa và dễ tiếp cận. Tuy nhiên, tên khung **không thay thế** tiêu đề tài liệu bên trong, phụ đề video, văn bản giải thích, khả năng điều khiển bằng bàn phím hay liên kết dự phòng khi nội dung không tải được.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích iframe là gì và vì sao nó cần tên có thể truy cập.
- Viết `title` ngắn gọn, cụ thể, khác biệt cho nhiều iframe trên cùng trang.
- Phân biệt thuộc tính `title` của iframe với phần tử `<title>` của tài liệu nhúng, heading bên ngoài và chú thích hiển thị.
- Tạo ví dụ nhúng video, bản đồ, biểu mẫu có lời giới thiệu và liên kết mở trực tiếp.
- Kiểm tra khung trong DOM/Accessibility Tree, thử bàn phím và quan sát hành vi khi mạng chậm hoặc iframe bị chặn.
- Nhận diện giới hạn của `title` và các yêu cầu bổ sung về quyền riêng tư, bảo mật, kích thước và nội dung bên trong.

## 2. Iframe là gì?

`<iframe>` (*inline frame*) đại diện cho một **ngữ cảnh duyệt lồng bên trong** trang hiện tại. Nó thường tải một tài liệu tại URL ở thuộc tính `src`, rồi hiển thị tài liệu đó trong một vùng hình chữ nhật của trang. Tài liệu nhúng có thể có DOM, CSS, JavaScript và điều khiển tương tác của riêng nó.

Ví dụ đơn giản:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Giới thiệu khóa học HTML</title>
</head>
<body>
  <main>
    <h1>Giới thiệu khóa học HTML</h1>
    <p>Video sau trình bày ba mục tiêu của khóa học.</p>

    <iframe
      src="https://video.example.org/embed/gioi-thieu-html"
      title="Video giới thiệu ba mục tiêu khóa học HTML"
      width="640"
      height="360">
    </iframe>

    <p>
      <a href="https://video.example.org/watch/gioi-thieu-html">
        Xem video giới thiệu trên trang nguồn
      </a>
    </p>
  </main>
</body>
</html>
```

Hai URL `video.example.org` chỉ để minh họa cú pháp. Khi triển khai, cần thay bằng URL thực sự hoạt động và được nhà cung cấp cho phép nhúng. Không phải mọi trang web đều cho phép xuất hiện trong iframe.

Các thuộc tính trong ví dụ:

| Thuộc tính | Tác dụng | Điều cần lưu ý |
|---|---|---|
| `src` | URL tài liệu được nhúng. | URL phải tồn tại và cho phép nhúng. |
| `title` | **Tên mô tả khung** cho người dùng, đặc biệt với công nghệ hỗ trợ. | Nêu chức năng/chủ đề cụ thể; không chỉ ghi “iframe”. |
| `width`, `height` | Gợi ý kích thước vùng hiển thị, tính theo CSS pixel. | Có thể kết hợp CSS thích ứng nhưng cần dự trù diện tích để giảm dịch chuyển bố cục. |
| `loading` | Gợi ý cách tải như `lazy` hay `eager`. | Không thay thế phương án dự phòng cho mạng chậm hoặc lỗi. |
| `allow`, `sandbox`, `referrerpolicy` | Kiểm soát một số quyền và chính sách liên quan đến nội dung nhúng. | Chỉ cấp quyền cần thiết, kiểm thử theo dịch vụ. |

`<iframe>` không giống `<img>`: nó chứa **một tài liệu có thể tương tác**, không chỉ là một tệp hình tĩnh. Vì vậy, thuộc tính `alt` của `<img>` **không được dùng** để đặt tên iframe; thay vào đó sử dụng `title` (hoặc cơ chế đặt tên truy cập phù hợp khi có lý do đặc biệt).

## 3. Vì sao iframe cần `title`?

Người dùng trình đọc màn hình có thể duyệt trang theo các **vùng/khung** và nghe tên của từng iframe trước khi quyết định có đi vào khung đó hay không. Tên rõ nghĩa giúp họ hiểu:

1. Khung này chứa **loại nội dung nào**: video, bản đồ, biểu mẫu, công cụ tra cứu…
2. Nội dung nói về **chủ đề hoặc đối tượng nào**: giới thiệu HTML, đường đến cơ sở A, biểu mẫu góp ý…
3. Khung này khác gì với **những khung khác** trên cùng một trang.

```html
<!-- Tên quá chung chung -->
<iframe src="/video/bai-1" title="Video"></iframe>
<iframe src="/video/bai-2" title="Video"></iframe>

<!-- Tên phân biệt rõ nội dung -->
<iframe
  src="/video/bai-1"
  title="Video bài 1: Cấu trúc tài liệu HTML">
</iframe>
<iframe
  src="/video/bai-2"
  title="Video bài 2: Liên kết và URL">
</iframe>
```

**Không nên chỉ ghi** `title="iframe"`, `title="Khung"`, `title="Nội dung"` hoặc lặp một tiêu đề cho mọi iframe. Những nhãn này không giúp người dùng phân biệt chức năng.

### 3.1. Công thức đặt tên hữu ích

Một cách thực dụng là:

**[Loại nội dung/chức năng] + [chủ đề hoặc đối tượng cụ thể]**

| Tình huống | Tên chưa tốt | Tên đề xuất |
|---|---|---|
| Video giải thích thẻ HTML | `Video` | `Video hướng dẫn phần tử article trong HTML` |
| Bản đồ tới một địa điểm | `Bản đồ` | `Bản đồ đường đến cơ sở học tập A` |
| Form khảo sát | `Biểu mẫu` | `Biểu mẫu góp ý sau khóa học HTML` |
| Công cụ thực hành trực tiếp | `Cửa sổ` | `Trình thực hành chỉnh sửa và xem trước HTML` |
| Hai bài giảng được nhúng | Cả hai dùng `Bài giảng` | `Bài giảng 1: Cấu trúc trang`, `Bài giảng 2: Văn bản ngữ nghĩa` |

Không cần đưa mọi chi tiết của nội dung vào `title`. Nếu một khung video dài 20 phút, `title` chỉ cần cho biết **đó là video gì**; phụ đề, bản ghi và mô tả đầy đủ nên được cung cấp bằng các phương tiện thích hợp khác.

### 3.2. Tên nên theo ngôn ngữ mà người đọc hiểu

Với trang chủ yếu bằng tiếng Việt, tên iframe bằng tiếng Việt thường giúp người đọc dễ nhận biết nội dung. Nếu phần tên bắt buộc chứa cụm ngoại ngữ, hãy viết nhãn đủ rõ trong ngữ cảnh.

```html
<iframe
  src="/nhung/huong-dan"
  title="Bài giảng về progressive enhancement trong HTML">
</iframe>
```

Thuộc tính `lang` của tài liệu và nội dung bên trong iframe vẫn cần khai báo riêng khi thích hợp. Tên khung viết bằng tiếng Việt **không tự thay đổi ngôn ngữ** của tài liệu nhúng.

## 4. Phân biệt `title` của iframe với các loại tiêu đề khác

Trên một trang có iframe, ta có thể thấy **nhiều thành phần đều mang ý nghĩa “tiêu đề”**, nhưng phục vụ các đối tượng khác nhau.

| Thành phần | Vị trí | Mục đích |
|---|---|---|
| `<iframe title="...">` | Thuộc tính trên iframe trong **trang cha** | Đặt tên **khung nhúng** để người dùng nhận diện và chuyển vào. |
| `<title>...</title>` | Trong `<head>` của **tài liệu bên trong iframe** | Đặt tiêu đề cho chính tài liệu đó khi nó được mở như một trang độc lập và phục vụ các cơ chế tiêu đề tài liệu. |
| `<h2>...</h2>` | Nội dung trang cha hoặc tài liệu bên trong | Tạo **tiêu đề có cấu trúc** cho một phần nội dung. |
| `<p>...</p>` | Nội dung hiển thị gần iframe | Giải thích chức năng, hướng dẫn hoặc cung cấp liên kết dự phòng. |
| `<figcaption>...</figcaption>` | Bên trong `<figure>` nếu iframe được nhóm như một minh họa | Chú thích **hiển thị** cho figure, không thay thế chắc chắn tên của iframe. |

Ví dụ trang cha:

```html
<section aria-labelledby="bai-thuc-hanh">
  <h2 id="bai-thuc-hanh">Bài thực hành số 3</h2>
  <p>Hãy nhập HTML vào trình soạn thảo được nhúng bên dưới.</p>
  <iframe
    src="/cong-cu/soan-thao-html"
    title="Trình soạn thảo HTML của bài thực hành số 3"
    width="700"
    height="420">
  </iframe>
</section>
```

Ngay cả khi đã có `<h2>Bài thực hành số 3</h2>`, iframe vẫn cần tên mô tả riêng để người dùng công nghệ hỗ trợ có thể nhận diện nó như một **khung tương tác cụ thể**. Ngược lại, đặt `title` trên iframe **không tạo ra heading** trong thứ bậc nội dung trang.

### Tên tài liệu bên trong có thay thế được tên iframe không?

Không nên dựa vào điều đó. Nếu bạn kiểm soát tài liệu nhúng, hãy cung cấp **cả hai**:

- Ở **trang cha**: `title` mô tả khung sẽ dùng để làm gì.
- Ở **tài liệu nhúng**: `<title>`, `lang`, các heading và nhãn điều khiển mô tả chính nội dung của tài liệu đó.

Một iframe có tên “Biểu mẫu góp ý sau khóa học” vẫn sẽ khó sử dụng nếu các ô nhập bên trong không có `<label>` hoặc nút gửi không có tên dễ hiểu. `title` là **điểm bắt đầu**, không phải chứng nhận toàn bộ nội dung nhúng đã đáp ứng yêu cầu truy cập.

## 5. Ba ví dụ thực tế

### 5.1. Nhúng video hướng dẫn

```html
<section aria-labelledby="video-title">
  <h2 id="video-title">Video: Giới thiệu DOM</h2>
  <p>
    Video mô tả cách trình duyệt biến tài liệu HTML thành
    cây Document Object Model.
  </p>
  <iframe
    src="https://video.example.org/embed/gioi-thieu-dom"
    title="Video giới thiệu cách trình duyệt tạo DOM từ HTML"
    width="640"
    height="360"
    loading="lazy">
  </iframe>
  <p>
    <a href="https://video.example.org/watch/gioi-thieu-dom">
      Mở video giới thiệu DOM tại trang nguồn
    </a>.
  </p>
  <p>
    Nội dung chính: trình duyệt nhận HTML, phân tích cú pháp
    và tạo các node trong DOM.
  </p>
</section>
```

Tên `title` cho biết khung chứa video nào; heading tạo cấu trúc cho trang; liên kết bên ngoài là đường dự phòng **nếu tài nguyên nguồn thực sự cho phép mở trực tiếp**. Để video dễ tiếp cận, nhà cung cấp còn cần hỗ trợ điều khiển bàn phím, phụ đề và/hoặc bản ghi phù hợp. Thêm `title` không tự tạo phụ đề cho video.

### 5.2. Nhúng bản đồ

```html
<section aria-labelledby="dia-diem">
  <h2 id="dia-diem">Địa điểm học tập</h2>
  <p>Cơ sở A nằm tại số 10, đường Ví Dụ, Thành phố Mẫu.</p>

  <iframe
    src="https://maps.example.org/embed/co-so-a"
    title="Bản đồ vị trí cơ sở A và các đường tiếp cận"
    width="640"
    height="400"
    loading="lazy">
  </iframe>

  <p>
    <a href="https://maps.example.org/place/co-so-a">
      Mở bản đồ cơ sở A trên trang nguồn
    </a>.
  </p>
</section>
```

Địa chỉ và vị trí ở đây là **dữ liệu giả định để học cú pháp**. Trên website thực, phải thay bằng địa chỉ và URL được kiểm chứng. Việc đưa **địa chỉ dạng văn bản** gần bản đồ giúp người không tương tác được với iframe vẫn có thông tin để tự tìm đường; liên kết mở trực tiếp là một lựa chọn bổ sung.

### 5.3. Nhúng biểu mẫu từ dịch vụ khác

```html
<section aria-labelledby="gop-y">
  <h2 id="gop-y">Góp ý cho khóa học</h2>
  <p>Bạn có thể điền biểu mẫu góp ý bên dưới.</p>

  <iframe
    src="https://forms.example.org/embed/khao-sat-html"
    title="Biểu mẫu góp ý sau khóa học HTML"
    width="640"
    height="520">
  </iframe>

  <p>
    Nếu biểu mẫu không hiển thị,
    <a href="https://forms.example.org/form/khao-sat-html">
      mở biểu mẫu góp ý tại trang nguồn
    </a>.
  </p>
</section>
```

Với biểu mẫu, cần kiểm tra **nhãn trường nhập, thông báo lỗi, thứ tự di chuyển bàn phím và cơ chế gửi** ngay bên trong tài liệu được nhúng. Trang cha không thể sửa các nhãn sai của một dịch vụ bên ngoài chỉ bằng việc đặt `title`.

## 6. Iframe, bàn phím và công nghệ hỗ trợ

Một iframe có thể là điểm người dùng bàn phím đi vào trước khi tương tác với điều khiển bên trong. Khi nội dung nhúng có liên kết, video player, trường nhập hoặc các thành phần tương tác khác, người dùng cần **vào được, thao tác được và thoát ra được** mà không mắc kẹt bàn phím.

Hãy tự kiểm tra các tình huống:

1. Dùng `Tab` từ phần nội dung phía trước iframe: bạn có thể đến iframe hoặc các điều khiển bên trong theo thứ tự hợp lý không?
2. Khi vào nội dung nhúng, `Tab`/`Shift+Tab` có cho phép di chuyển giữa các điều khiển và quay lại nội dung trang cha không?
3. Điều khiển bên trong có tên mô tả rõ không? Chẳng hạn “Phát video”, “Tạm dừng”, “Gửi góp ý”.
4. Có thao tác nào chỉ thực hiện được bằng chuột, ví dụ kéo thả trên bản đồ? Nếu có, có **phương án bàn phím hoặc thông tin thay thế** không?
5. Nếu khung có nội dung thay đổi động, người dùng có nhận được trạng thái hoặc phản hồi hợp lý không?

Tên iframe giúp nhận diện **điểm đến trong cấu trúc**, nhưng không giải quyết mọi yêu cầu trong danh sách trên. Với nội dung của bên thứ ba, có thể phải lựa chọn nhà cung cấp hỗ trợ accessibility tốt hơn, thay đổi cách nhúng, hoặc cung cấp cách sử dụng thay thế.

### 6.1. Không dùng ARIA như “bùa sửa lỗi”

`aria-label` hoặc `aria-labelledby` có thể là cơ chế đặt tên cho một số thành phần khi được hỗ trợ, nhưng trên iframe, **`title` có nội dung cụ thể là cách rõ ràng, phổ biến và dễ kiểm tra**. Không nên thêm nhiều cách đặt tên mâu thuẫn, ví dụ:

```html
<!-- Dễ gây khó hiểu: tên trong title và aria-label khác nhau -->
<iframe
  src="/nhung/soan-thao"
  title="Trình soạn thảo HTML"
  aria-label="Bản đồ địa điểm">
</iframe>
```

Tên có thể truy cập thực tế phụ thuộc quy tắc tính tên và môi trường công nghệ hỗ trợ; một thuộc tính có thể được ưu tiên hơn thuộc tính khác. Với ví dụ này, **nội dung mâu thuẫn** mới là lỗi cần sửa. Hãy giữ một tên thống nhất và kiểm tra Accessibility Tree của trình duyệt đang dùng.

### 6.2. Cẩn trọng với iframe “ẩn”

Nếu iframe có nội dung tương tác quan trọng, đừng tự đặt `aria-hidden="true"`, `tabindex="-1"` hoặc CSS ẩn tùy tiện chỉ để nó biến mất khỏi hành trình bàn phím. Điều này có thể làm một phần nội dung không thể tiếp cận. Khi iframe chỉ phục vụ cơ chế kỹ thuật không có nội dung cho người dùng, cần cân nhắc giải pháp triển khai và mức độ ẩn thích hợp theo đúng chức năng, không áp dụng cùng một quy tắc cho mọi khung.

## 7. Khi iframe tải chậm, lỗi hoặc bị chặn

`<iframe>` thường tải tài liệu riêng qua mạng. Nó có thể bị chậm, URL không tồn tại, lỗi máy chủ hoặc bị trang nguồn từ chối nhúng. Ví dụ một trang nguồn có thể cấm nhúng thông qua header `X-Frame-Options` hoặc chính sách `Content-Security-Policy: frame-ancestors`. Đổi `title` không thể vượt qua các hạn chế này.

### 7.1. Luôn có ngữ cảnh bằng HTML bên ngoài

Đặt heading, mô tả ngắn và đường dẫn mở trực tiếp **ngoài iframe**:

```html
<section aria-labelledby="bieu-do">
  <h2 id="bieu-do">Kết quả học tập</h2>
  <p>
    Báo cáo cho thấy số bài hoàn thành tăng qua ba tuần:
    tuần 1 là 12 bài, tuần 2 là 18 bài và tuần 3 là 24 bài.
  </p>

  <iframe
    src="/nhung/bieu-do-hoan-thanh"
    title="Biểu đồ số bài hoàn thành qua ba tuần"
    width="800"
    height="450"
    loading="lazy">
  </iframe>

  <p>
    <a href="/bao-cao/hoan-thanh">
      Mở báo cáo số bài hoàn thành
    </a>.
  </p>
</section>
```

Nếu iframe không tải, **thông tin số liệu chủ chốt vẫn ở trong HTML của trang cha** và người dùng còn URL tới báo cáo. Nội dung báo cáo và biểu đồ ở đường dẫn ví dụ phải được triển khai thật khi sử dụng.

Đặc biệt với biểu đồ nhiều dữ liệu, bảng dữ liệu hoặc phần giải thích có thể cần thiết; chỉ dùng `title="Biểu đồ"` không thể thay thế tất cả giá trị, trục hoặc kết luận.

### 7.2. Đừng dựa vào chữ bên trong thẻ iframe làm fallback chính

Không nên giả định phần văn bản được đặt **giữa thẻ mở và đóng iframe** sẽ được mọi trình duyệt hiện đại hiển thị một cách đáng tin cậy khi nguồn nhúng lỗi:

```html
<!-- Không nên dùng đoạn con này làm phương án dự phòng duy nhất -->
<iframe src="/nhung/video" title="Video giới thiệu bài học">
  Hãy nhấn vào đây để xem video.
</iframe>
```

Hãy đặt một liên kết `<a href="...">` và mô tả ngay trong trang cha thay vì phụ thuộc vào nội dung con của iframe. Ngoài ra, sự kiện `load` của iframe **không phải bằng chứng chắc chắn rằng tài liệu được nhúng hoạt động tốt**; trình duyệt có thể phát sự kiện này ngay cả khi nội dung không khả dụng. Vì lý do bảo mật, iframe không cung cấp `error` đáng tin cậy như một ảnh `<img>` để xác định mọi kiểu thất bại.

### 7.3. Dự trù kích thước và cân nhắc tải lười

```html
<iframe
  src="/nhung/ban-do"
  title="Bản đồ khu vực cơ sở A"
  width="800"
  height="450"
  loading="lazy">
</iframe>
```

`width` và `height` giúp dành sẵn vùng cho nội dung, giảm khả năng bố cục dịch chuyển khi iframe tải xong. `loading="lazy"` gợi ý trì hoãn tải iframe còn xa vùng nhìn thấy; phù hợp với tài nguyên nặng ở cuối trang, nhưng **không nên gắn cho nội dung cần xuất hiện ngay đầu trang mà không cân nhắc**. Việc tải theo cơ chế này có thể khác giữa trình duyệt và điều kiện sử dụng.

Ví dụ CSS cho vùng nhúng thích ứng:

```css
iframe.nhung-video {
  display: block;
  width: 100%;
  max-width: 800px;
  aspect-ratio: 16 / 9;
  height: auto;
  border: 0;
}
```

Khi bố cục có tỷ lệ đặc biệt, cần kiểm tra kết quả thực tế trên trình duyệt. Đừng đặt chiều cao quá nhỏ khiến điều khiển bên trong bị cắt hoặc phải cuộn ngang khó sử dụng. Nếu embed có tỷ lệ khác video 16:9, hãy chọn tỷ lệ phù hợp với nội dung đó.

## 8. Giới hạn và an toàn của nội dung nhúng

Đặt `title` tốt là một bước về **accessibility**, không phải cơ chế bảo mật. Khi nhúng tài liệu khác, cần cân nhắc:

| Thuộc tính/cơ chế | Ý nghĩa | Lưu ý |
|---|---|---|
| `sandbox` | Áp đặt các hạn chế lên tài liệu nhúng; có thể nới từng hạn chế bằng các từ khóa được phép. | Bắt đầu từ quyền tối thiểu và thử chức năng thật; một số embed sẽ không chạy dưới sandbox chặt. |
| `allow` | Chỉ định chính sách cho các tính năng như fullscreen trong iframe. | Chỉ cấp tính năng mà nội dung cần. |
| `referrerpolicy` | Kiểm soát thông tin `Referer` được gửi khi tải tài nguyên nhúng. | Cân nhắc quyền riêng tư và yêu cầu của dịch vụ. |
| `loading="lazy"` | Có thể trì hoãn tải tài nguyên ngoài vùng nhìn thấy. | Không thay cho thông tin dự phòng; kiểm thử khi cuộn và trên thiết bị thật. |
| `X-Frame-Options`, CSP `frame-ancestors` | Trang nguồn có thể dùng để hạn chế nơi được phép nhúng nó. | Trang cha không thể bỏ qua chính sách này bằng HTML. |

Ví dụ iframe hạn chế quyền:

```html
<iframe
  src="https://widgets.example.org/nhung/bang-thong-bao"
  title="Bảng thông báo công khai của khóa học"
  width="600"
  height="320"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer">
</iframe>
```

`sandbox="allow-scripts"` trong ví dụ cho phép script chạy nhưng vẫn để nhiều hạn chế sandbox khác có hiệu lực; dịch vụ thực tế **có thể không chạy** nếu cần quyền bổ sung. Trước khi cấp thêm quyền như `allow-same-origin`, hãy đánh giá kỹ nguồn nội dung và hậu quả bảo mật. Đặc biệt, kết hợp `allow-scripts` với `allow-same-origin` trên tài liệu **cùng nguồn** có thể làm suy yếu đáng kể cơ chế sandbox.

Khi nhúng dịch vụ của bên thứ ba, trình duyệt có thể gửi request đến dịch vụ đó và chia sẻ một số thông tin kết nối theo chính sách áp dụng. Với nội dung không thiết yếu hoặc nhạy cảm về quyền riêng tư, cân nhắc **ảnh xem trước và nút/đường dẫn người dùng chủ động mở**, thay vì tải iframe ngay lúc mở trang.

### Nội dung khác nguồn không thể tự ý đọc/sửa

Vì **same-origin policy**, JavaScript trên trang cha thường **không được đọc DOM** của iframe đến từ một origin khác. Không xây một giải pháp accessibility dựa trên giả định có thể tìm và sửa nhãn trường nhập của mọi iframe bên thứ ba qua `contentDocument`.

Nếu bạn quản lý cả hai tài liệu cùng nguồn, có thể chỉnh trực tiếp nội dung nhúng. Nếu khác nguồn, hãy lựa chọn tài nguyên có sẵn tiêu chuẩn tiếp cận tốt hoặc phối hợp với nhà cung cấp. Giao tiếp `postMessage` giữa các frame là một cơ chế riêng, phải kiểm tra origin, không phải cách tự động vượt mọi giới hạn bảo mật.

## 9. Kiểm tra iframe trong Developer Tools

### 9.1. Xem tên, nguồn và kích thước

Mở **Developer Tools → Elements**, chọn iframe trong trang. Kiểm tra `title`, `src`, `loading`, `width` và `height`. Tại Console:

```js
const frames = [...document.querySelectorAll("iframe")];

console.table(frames.map((frame, index) => ({
  soThuTu: index + 1,
  title: frame.getAttribute("title"),
  srcTrongHTML: frame.getAttribute("src"),
  srcDaPhanGiai: frame.src,
  rongHienThi: Math.round(frame.getBoundingClientRect().width),
  caoHienThi: Math.round(frame.getBoundingClientRect().height)
})));
```

Kết quả giúp phát hiện nhanh iframe thiếu `title`, tiêu đề quá chung chung, trùng nhau hoặc URL sai. Đoạn mã chỉ kiểm tra các thuộc tính từ **trang cha**, không tự kiểm định toàn bộ chức năng của tài liệu nhúng.

### 9.2. Xem Accessibility Tree

Nếu trình duyệt hỗ trợ, mở bảng **Accessibility** trong Developer Tools:

1. Chọn iframe ở cây DOM.
2. Kiểm tra vai trò và **accessible name** mà trình duyệt tính cho nó.
3. Xác nhận tên thể hiện đúng nội dung, ví dụ “Biểu mẫu góp ý sau khóa học HTML”.
4. Nếu nhiều iframe cùng tên, chỉnh chúng sao cho người dùng phân biệt được mục đích từng khung.
5. Kiểm tra bằng trình đọc màn hình khi có thể; cách công bố thực tế có thể khác giữa sản phẩm và cài đặt.

Đừng kết luận thành công chỉ vì có chuỗi `title` trong mã: cần kiểm tra tên **có nghĩa** và có được công nghệ hỗ trợ nhận biết đúng hay không.

### 9.3. Kiểm tra tài liệu cùng nguồn và khác nguồn

Ví dụ kiểm tra khi bạn kiểm soát tài liệu nhúng:

```js
const frame = document.querySelector("iframe");
try {
  const doc = frame.contentDocument;
  if (doc) {
    console.log("Tiêu đề tài liệu nhúng:", doc.title);
  } else {
    console.log("Không có quyền hoặc chưa có tài liệu để đọc.");
  }
} catch (error) {
  console.log("Không thể truy cập DOM của tài liệu nhúng:", error.name);
}
```

Nếu iframe khác nguồn hoặc bị sandbox hạn chế, `contentDocument` có thể trả `null` hoặc quyền truy cập có thể bị từ chối. Điều này **không chứng minh iframe bị lỗi tải**; nó có thể phản ánh giới hạn bảo mật đúng thiết kế. Để kiểm tra tải, xem **Network**, thông báo trong **Console** và thử URL nguồn trực tiếp khi được phép.

### 9.4. Kiểm thử khi tài nguyên gặp lỗi

- Thử URL nhúng không tồn tại trong môi trường thực hành và xác nhận **heading, mô tả, số liệu quan trọng, liên kết dự phòng** vẫn hiển thị.
- Giới hạn tốc độ mạng bằng công cụ giả lập và xem vùng iframe có giữ được bố cục không.
- Thử nhấn `Tab` và `Shift+Tab` khi iframe đã tải, nhất là với bản đồ hoặc biểu mẫu.
- Nếu có thể, dùng công nghệ hỗ trợ để chuyển qua các khung, kiểm tra tên và tương tác bên trong.
- Với nguồn bên thứ ba, mở chính URL đó để xác nhận chức năng riêng trước khi kết luận lỗi đến từ trang cha.

## 10. Ví dụ tổng hợp: trang học có video và bài thực hành nhúng

Ví dụ này dùng **hai iframe khác mục đích**, nên đặt tên khác nhau. Trang cũng có nội dung chữ và liên kết dự phòng độc lập với iframe; các URL là đường dẫn minh họa cần triển khai thật.

```html
<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học cách trình duyệt xử lý HTML</title>
  <style>
    .khung-nhung {
      display: block;
      width: 100%;
      max-width: 800px;
      border: 0;
    }
    .video { aspect-ratio: 16 / 9; }
    .thuc-hanh { height: 420px; }
    a:focus-visible { outline: 3px solid currentColor; }
  </style>
</head>
<body>
  <header>
    <h1>Học cách trình duyệt xử lý HTML</h1>
  </header>

  <main>
    <section aria-labelledby="video-heading">
      <h2 id="video-heading">Video: HTML thành DOM</h2>
      <p>
        Trình duyệt đọc HTML và tạo các node của Document Object Model.
        Video minh họa thứ tự xử lý một tài liệu đơn giản.
      </p>

      <iframe
        class="khung-nhung video"
        src="https://video.example.org/embed/html-dom"
        title="Video minh họa quá trình phân tích HTML và tạo DOM"
        width="800"
        height="450"
        loading="lazy">
      </iframe>

      <p>
        <a href="https://video.example.org/watch/html-dom">
          Mở video về DOM ở trang nguồn
        </a>.
      </p>
    </section>

    <section aria-labelledby="lab-heading">
      <h2 id="lab-heading">Thực hành: chỉnh sửa HTML</h2>
      <p>
        Hãy tạo một tiêu đề h1, một đoạn p và một liên kết a.
        Nếu công cụ nhúng không khả dụng, dùng trình soạn thảo
        riêng để tạo cùng các phần tử này.
      </p>

      <iframe
        class="khung-nhung thuc-hanh"
        src="/thuc-hanh/trinh-soan-thao"
        title="Trình soạn thảo và xem trước HTML cho bài thực hành"
        width="800"
        height="420">
      </iframe>

      <p>
        <a href="/thuc-hanh/trinh-soan-thao">
          Mở trình soạn thảo HTML ở trang riêng
        </a>.
      </p>
    </section>
  </main>
</body>
</html>
```

Phân tích:

- Hai iframe có `title` **phân biệt chức năng**. Người dùng biết một khung để xem video, khung kia để soạn thảo.
- Heading và đoạn văn giải thích nằm trong trang cha nên có thể đọc ngay cả khi iframe chưa tải.
- Liên kết `<a href>` dẫn tới URL thật, độc lập với chức năng bên trong iframe, giúp người đọc mở trang nguồn nếu phương thức nhúng không phù hợp.
- `loading="lazy"` dành cho video có thể nằm dưới vùng đầu trang; khung thực hành không trì hoãn tải chỉ vì nó là iframe. Cần kiểm tra vị trí và trải nghiệm thực tế.
- Khi dùng trong hệ thống thật, công cụ soạn thảo phải hỗ trợ bàn phím, nhãn điều khiển và thông báo lỗi. `title` không tự làm công cụ đó dễ tiếp cận.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Iframe thiếu `title` | Người sử dụng công nghệ hỗ trợ khó xác định khung chứa gì. | Thêm tên ngắn gọn mô tả chủ đề/chức năng. |
| `title="iframe"` hoặc `title="Nội dung"` | Có tên nhưng không có thông tin hữu ích. | Ghi “Video hướng dẫn …”, “Bản đồ …”, “Biểu mẫu …”. |
| Nhiều iframe dùng cùng `title="Video"` | Khó phân biệt các nguồn nhúng. | Gắn tên riêng theo bài học hoặc chức năng. |
| Chỉ đặt `<h2>` ngoài iframe và bỏ `title` | Heading của trang cha không tự động thành tên khung. | Giữ heading và đặt title riêng cho iframe. |
| Cho rằng `<title>` bên trong đủ để thay `title` ngoài | Nhầm tên tài liệu với tên iframe. | Đặt đúng cả hai khi quản lý được nội dung. |
| Dùng `alt` trên iframe như với img | Không phải cơ chế văn bản thay thế dành cho iframe. | Dùng `title` mô tả khung và văn bản ngoài khi cần. |
| Chỉ viết `title` rồi bỏ phụ đề video/bản đồ dữ liệu | Người không tương tác được với nội dung vẫn thiếu thông tin. | Bổ sung caption, transcript, địa chỉ, bảng dữ liệu hoặc mô tả phù hợp. |
| Dùng văn bản bên trong `<iframe>...` làm phương án dự phòng duy nhất | Không đáng tin cậy khi nhúng lỗi trong trình duyệt hiện đại. | Đặt liên kết và văn bản dự phòng ở **ngoài** iframe. |
| Ẩn iframe tương tác khỏi bàn phím/công nghệ hỗ trợ | Người dùng không điều khiển được nội dung cần thiết. | Giữ tương tác truy cập được; kiểm tra focus và thứ tự Tab. |
| Nhúng trang ngoài không cho phép xuất hiện trong iframe | Khung trống hoặc thông báo bị chặn. | Kiểm tra chính sách nguồn; cung cấp liên kết mở trực tiếp. |
| Tự động cấp mọi quyền cho iframe bên thứ ba | Tăng nguy cơ bảo mật/quyền riêng tư. | Dùng sandbox/allow/referrerpolicy theo yêu cầu tối thiểu. |
| Dùng `load` như bằng chứng iframe thành công | Sự kiện có thể không phản ánh khả năng sử dụng của nội dung. | Kiểm tra Network, chính sách nhúng và hành vi thực tế. |

## 12. Bài tập thực hành

### Bài 1 — Viết `title` phù hợp

Trang học HTML có ba iframe, với nguồn tương ứng:

1. `/nhung/video-doctype`: video giải thích DOCTYPE.
2. `/nhung/video-form`: video giải thích biểu mẫu HTML.
3. `/nhung/quiz-html`: bài trắc nghiệm tương tác về HTML.

Hãy viết ba thẻ iframe có `src` và `title` rõ nghĩa, **không trùng nhau**. Tự giải thích vì sao `title="Video"` cho cả ba trường hợp là chưa đủ.

### Bài 2 — Thiết kế phương án dự phòng

Một trang cơ sở đào tạo muốn nhúng bản đồ địa điểm tại `https://maps.example.org/embed/campus-b`. Thông tin quan trọng phải đọc được là: **Cơ sở B, số 25 đường Mẫu, Thành phố Ví Dụ**. Liên kết mở bản đồ độc lập là `https://maps.example.org/place/campus-b`.

Hãy viết `<section>` có heading, văn bản địa chỉ, iframe có `title`, kích thước và liên kết mở trực tiếp. Giải thích cách người dùng vẫn tìm thấy thông tin nếu bản đồ bị chặn.

### Bài 3 — Tìm và sửa lỗi

Xét đoạn sau:

```html
<h2>Khóa học của tôi</h2>
<iframe src="/nhung/bai-1" title="Video"></iframe>
<iframe src="/nhung/bai-2" title="Video"></iframe>
<iframe src="/nhung/bieu-mau" alt="Biểu mẫu"></iframe>
```

Hãy nêu ít nhất **bốn điểm cần cải thiện**, giả định hai iframe đầu là bài giảng **Giới thiệu HTML** và **Liên kết HTML**, khung cuối là **biểu mẫu đánh giá khóa học**.

### Bài 4 — Kiểm tra kỹ thuật

Tạo một trang với hai iframe từ bài 1. Mở Developer Tools và thử:

1. Dùng `document.querySelectorAll("iframe")` để lấy danh sách.
2. In `title` và `src` của từng iframe.
3. Kiểm tra Accessibility Tree để xem tên khung.
4. Thử bàn phím để di chuyển vào, qua và ra khỏi các điều khiển nhúng.
5. Đổi một `src` sang URL không tồn tại; xác nhận mô tả và liên kết dự phòng vẫn có ích.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Một đáp án hợp lý:

```html
<iframe
  src="/nhung/video-doctype"
  title="Video bài giảng: DOCTYPE trong HTML">
</iframe>
<iframe
  src="/nhung/video-form"
  title="Video bài giảng: Biểu mẫu HTML">
</iframe>
<iframe
  src="/nhung/quiz-html"
  title="Bài trắc nghiệm tương tác về HTML">
</iframe>
```

**Bài 2:** Ví dụ:

```html
<section aria-labelledby="co-so-b">
  <h2 id="co-so-b">Đường đến cơ sở B</h2>
  <p>Cơ sở B, số 25 đường Mẫu, Thành phố Ví Dụ.</p>
  <iframe
    src="https://maps.example.org/embed/campus-b"
    title="Bản đồ vị trí và đường đến cơ sở B"
    width="640"
    height="400"
    loading="lazy">
  </iframe>
  <p>
    <a href="https://maps.example.org/place/campus-b">
      Mở bản đồ cơ sở B tại trang nguồn
    </a>.
  </p>
</section>
```

Địa chỉ, tên cơ sở và liên kết nằm **ngoài iframe**, nên chúng không phụ thuộc vào việc bản đồ có tải thành công hay không.

**Bài 3:** (1) Hai iframe video thiếu tên phân biệt; (2) `title="Video"` quá chung; (3) iframe biểu mẫu dùng `alt` không phù hợp; (4) biểu mẫu cần `title` rõ nghĩa; (5) nên có mô tả/chỉ dẫn và liên kết mở trực tiếp; (6) cân nhắc chiều rộng/chiều cao và kiểm tra bằng bàn phím.

**Bài 4:** Nên thấy hai phần tử `iframe` trong DOM và hai accessible name khác nhau. Nếu URL không tồn tại, trang vẫn có heading, mô tả và liên kết dự phòng; cần kiểm tra URL có hoạt động thực sự khi triển khai.

</details>

## 13. Ghi nhớ và tài liệu tham khảo

- `<iframe title="...">` cung cấp **tên mô tả khung nhúng**, giúp người dùng nhận diện loại nội dung và chủ đề/chức năng.
- Tên tốt **ngắn, cụ thể, dễ phân biệt**, không chỉ là “iframe”, “Video” hay “Nội dung”.
- `title` trên iframe **khác** `<title>` của tài liệu nhúng, heading của trang và chú thích hiển thị. Các thành phần này **bổ sung nhau**.
- Đặt **văn bản mô tả quan trọng và liên kết mở trực tiếp ngoài iframe** để trang vẫn có ích khi tài nguyên tải chậm, lỗi hoặc bị chặn.
- `title` không tự bảo đảm accessibility của video, bản đồ hay form. Vẫn cần kiểm tra bàn phím, phụ đề/bản ghi, nhãn điều khiển, quyền riêng tư và chính sách nhúng.

Tài liệu tham khảo:

- [HTML Standard — The iframe element](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element)
- [MDN — `<iframe>`: The Inline Frame element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)
- [W3C WAI — Technique H64: Using the title attribute of iframe and frame elements](https://www.w3.org/WAI/WCAG21/Techniques/html/H64)
- [W3C WAI — Understanding Success Criterion 2.4.1: Bypass Blocks](https://www.w3.org/WAI/WCAG22/Understanding/bypass-blocks.html)
