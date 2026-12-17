# `target`, mở ngữ cảnh mới và thông báo rõ hành vi cho người dùng

Khi đọc một bài học trực tuyến, người dùng thường nhấn liên kết để xem tài liệu tham khảo, mở trang bài tiếp theo hoặc chuyển đến một mục khác. Một số liên kết mở ngay trong tab hiện tại; một số khác mở tab hoặc cửa sổ mới. **Thuộc tính `target` trong HTML cho trình duyệt biết ngữ cảnh duyệt nào sẽ nhận tài liệu đích**.

Sự khác biệt này tác động trực tiếp đến trải nghiệm. Một tab mới xuất hiện bất ngờ có thể khiến người dùng bối rối, đặc biệt khi dùng bàn phím, trình đọc màn hình hoặc đang làm việc với nhiều cửa sổ. Người dùng cũng có thể không biết cách quay về bài học trước đó. Vì vậy, khi chủ động mở ngữ cảnh mới, trang nên thông báo rõ hành vi ngay tại liên kết.

Bài học thuộc chương **Liên kết và URL** của module **WEB_HTML**. Mục tiêu là viết liên kết HTML đúng ngữ nghĩa và dễ tiếp cận; hiểu cách trình duyệt phân tích phần tử, tạo DOM và điều hướng bằng cơ chế chuẩn để trang vẫn hữu ích khi CSS hoặc JavaScript chậm, lỗi hoặc không tải được.

Sau bài học, bạn có thể:

- Phân biệt URL đích (`href`) với nơi mở URL đó (`target`).
- Dùng đúng `_self`, `_blank`, `_parent`, `_top` và tên ngữ cảnh.
- Chọn khi nào cần mở tab mới và thông báo hành vi theo cách dễ nhận biết.
- Kết hợp `target="_blank"` với `rel="noopener"` và hiểu sự khác biệt với `noreferrer`.
- Nhận diện tác động của `<base target>`, `<form target>` và `<iframe name>`.
- Kiểm tra liên kết bằng chuột, bàn phím và trình duyệt ngay cả khi JavaScript không hoạt động.

## 1. `href` xác định đích, `target` xác định ngữ cảnh mở

Một liên kết HTML cơ bản:

```html
<a href="/html/bai-02.html">Đọc bài tiếp theo</a>
```

Khi nhấn liên kết, trình duyệt thường điều hướng **trong ngữ cảnh duyệt hiện tại** (thường là tab đang mở). Đó là hành vi mặc định khi không có `target` riêng hoặc `<base target>` tác động.

Nếu viết:

```html
<a
  href="/html/bai-02.html"
  target="_blank"
  rel="noopener"
>
  Đọc bài tiếp theo (mở trong tab mới)
</a>
```

URL đích vẫn là `/html/bai-02.html`. Điểm thay đổi là trình duyệt được yêu cầu mở đích trong **ngữ cảnh duyệt mới**. Thông thường, ngữ cảnh mới là tab; nhưng việc hiện thành tab hay cửa sổ còn tùy trình duyệt, cài đặt và cách người dùng tương tác.

Nói cách khác:

| Thành phần | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| `href="/html/bai-02.html"` | **Đi đâu?** | Tới tài liệu ở URL `/html/bai-02.html`. |
| `target="_self"` | **Mở ở đâu?** | Ngữ cảnh hiện tại. |
| `target="_blank"` | **Mở ở đâu?** | Yêu cầu tạo ngữ cảnh mới. |
| `rel="noopener"` | **Quan hệ/bảo vệ gì giữa các trang?** | Hạn chế trang mới truy cập ngữ cảnh mở qua `window.opener`. |
| Văn bản liên kết | **Người dùng biết trước điều gì?** | Tên tài liệu và thông báo có mở ngữ cảnh mới. |

`target` **không biến một đoạn văn thành liên kết**. Liên kết điều hướng cần phần tử phù hợp, thông thường là `<a href="...">`. Nếu thiếu `href`, `<a>` không hoạt động như siêu liên kết điều hướng bình thường chỉ nhờ có `target`.

## 2. “Ngữ cảnh duyệt” là gì?

**Ngữ cảnh duyệt** (*browsing context*) là môi trường mà trình duyệt dùng để trình bày một tài liệu và xử lý điều hướng. Trong cách sử dụng thông thường, nó thường tương ứng với:

- Một tab đang mở.
- Một cửa sổ trình duyệt.
- Một vùng tài liệu được nhúng như `<iframe>`.

Một liên kết có thể điều hướng chính ngữ cảnh hiện tại, mở ngữ cảnh mới hoặc yêu cầu một ngữ cảnh đã được đặt tên nhận tài liệu đích.

Ví dụ mô hình đơn giản:

```text
Tab A: Trang bài học
  |
  | nhấn liên kết không có target
  v
Tab A: Trang đích thay cho trang bài học

Tab A: Trang bài học
  |
  | nhấn liên kết target="_blank"
  +----> Tab/cửa sổ B: Trang đích
         (Tab A vẫn tồn tại)
```

Đây là mô tả ý định điều hướng, **không phải cam kết trình duyệt sẽ luôn mở đúng một tab**. Người dùng có thể mở liên kết theo cách riêng, chẳng hạn dùng menu ngữ cảnh hoặc thao tác mở tab mới của trình duyệt. Các thiết lập bảo mật cũng có thể hạn chế một số hành vi.

## 3. Các giá trị `target` thông dụng

| Giá trị | Ý nghĩa | Tình huống |
| --- | --- | --- |
| `_self` | Điều hướng trong ngữ cảnh hiện tại. | Bài tiếp theo, trang chủ, trang hỗ trợ cùng luồng. |
| `_blank` | Mở tài liệu đích trong ngữ cảnh mới. | Tài liệu tham khảo cần xem song song với một bước đang thực hiện. |
| `_parent` | Điều hướng trong ngữ cảnh cha của ngữ cảnh hiện tại; nếu không có cha, thường giống `_self`. | Trang đang ở trong `<iframe>` muốn điều hướng vùng cha, khi điều kiện bảo mật cho phép. |
| `_top` | Điều hướng trong ngữ cảnh cấp cao nhất; nếu đã ở cấp cao nhất, tương tự `_self`. | Tài liệu nhúng muốn chuyển toàn bộ tab tới trang khác, khi được cho phép. |
| Tên tùy chọn, ví dụ `khungXemTruoc` | Nhắm đến ngữ cảnh có tên phù hợp, có thể là một `iframe`. | Khu vực xem trước được đặt tên. |

Ví dụ về cú pháp:

```html
<a href="/huong-dan/" target="_self">Hướng dẫn</a>

<a href="https://docs.example.org/html" target="_blank" rel="noopener">
  Tài liệu tham khảo (mở trong tab mới)
</a>
```

**Không có `target`** thường là lựa chọn tốt cho điều hướng thông thường. Giá trị mặc định cũng có thể bị thay đổi bởi `<base target>` ở trong `<head>`; phần sau sẽ giải thích chi tiết.

Các từ khóa bắt đầu bằng dấu gạch dưới mang ý nghĩa đặc biệt. Khi cần tên ngữ cảnh tùy chọn, hãy chọn tên rõ ràng như `khungXemTruoc` để tránh nhầm với những từ khóa dành riêng.

## 4. `target="_self"` và luồng điều hướng tự nhiên

Với liên kết nội bộ như “Bài kế tiếp”, người dùng thường mong đợi trang mới thay trang đang đọc:

```html
<nav aria-label="Điều hướng bài học">
  <a href="/html/bai-01.html">Bài trước</a>
  <a href="/html/bai-03.html">Bài tiếp theo</a>
</nav>
```

Khi không có `<base target>` can thiệp, hai liên kết này dùng ngữ cảnh hiện tại, tương tự:

```html
<a href="/html/bai-03.html" target="_self">Bài tiếp theo</a>
```

Điều hướng trong cùng tab thường thuận tiện vì:

1. Người dùng giữ được một luồng nội dung liên tục.
2. Nút **Back** của trình duyệt thường cho phép quay lại trang trước.
3. Không tạo thêm tab/cửa sổ mà người dùng phải quản lý.
4. Người dùng vẫn có quyền tự chọn mở liên kết trong tab mới qua chức năng của trình duyệt.

Không nên dùng `_blank` chỉ vì liên kết trỏ sang website khác. **Liên kết ngoài không đồng nghĩa bắt buộc mở tab mới**. Hãy xét tác vụ của người dùng và kỳ vọng đã được giao diện truyền đạt.

## 5. `target="_blank"`: khi nào nên mở ngữ cảnh mới?

Một số tác vụ có lý do thực tế để giữ nguyên trang hiện tại, chẳng hạn người học cần đối chiếu tài liệu tham khảo trong lúc điền biểu mẫu hoặc làm theo hướng dẫn nhiều bước.

Ví dụ:

```html
<p>
  Khi hoàn thành bài thực hành, bạn có thể
  <a
    href="https://docs.example.org/html"
    target="_blank"
    rel="noopener"
  >
    xem tài liệu tham khảo HTML (mở trong tab mới)
  </a>
  và quay lại trang bài tập để tiếp tục.
</p>
```

Lựa chọn này có thể hữu ích khi người dùng cần **xem hai tài liệu song song**. Tuy nhiên, mở ngữ cảnh mới cũng có những hệ quả:

- Trình duyệt có thể chuyển tiêu điểm sang ngữ cảnh vừa mở, hoặc xử lý theo cài đặt của người dùng.
- Nút Back trong ngữ cảnh mới không nhất thiết đưa người dùng về trang gốc; trang gốc thường vẫn nằm ở tab/cửa sổ trước.
- Người dùng trên thiết bị nhỏ có thể khó nhận biết rằng đang có thêm một tab.
- Nhiều liên kết `_blank` được mở liên tiếp có thể tạo quá nhiều tab.

Do đó, một nguyên tắc thực dụng là **ưu tiên điều hướng bình thường khi không có nhu cầu rõ ràng phải giữ trang gốc**. Khi thật sự dùng `_blank`, thông báo trước để người dùng không bất ngờ.

## 6. Thông báo rõ hành vi cho người dùng

Vì `target` là thuộc tính trong mã nguồn, người đọc thường **không nhìn thấy giá trị của nó**. Một liên kết ghi “Xem tài liệu” không cho biết liệu nó sẽ mở trong tab hiện tại, một tab mới hay vùng nhúng.

Cách đơn giản và hiệu quả là thêm thông báo trực tiếp vào **văn bản liên kết hiển thị**:

```html
<a
  href="https://docs.example.org/html"
  target="_blank"
  rel="noopener"
>
  Hướng dẫn HTML (mở trong tab mới)
</a>
```

Văn bản này có ba ưu điểm:

1. Người dùng nhìn thấy sự thay đổi dự kiến trước khi nhấn.
2. Người dùng dùng bàn phím và trình đọc màn hình có thể nhận biết thông báo cùng tên liên kết.
3. Nếu CSS hoặc biểu tượng không tải, thông tin vẫn có trong HTML.

### So sánh thông báo thiếu rõ ràng và thông báo tốt

| Cách viết | Vấn đề hoặc ưu điểm |
| --- | --- |
| `<a href="..." target="_blank">Xem thêm</a>` | Tên liên kết mơ hồ, không cho biết mở ngữ cảnh mới. |
| `<a href="..." target="_blank">Tài liệu HTML ↗</a>` | Biểu tượng có thể không được hiểu nhất quán; chỉ dựa vào mũi tên dễ gây nhầm. |
| `<a href="..." target="_blank">Tài liệu HTML (mở trong tab mới)</a>` | Nêu rõ đích và hành vi bằng chữ. |
| `<a href="...">Tài liệu HTML</a>` | Phù hợp cho điều hướng cùng ngữ cảnh khi không cần mở mới. |

Một biểu tượng mở ngoài có thể bổ trợ, nhưng **không nên là dấu hiệu duy nhất**. Nếu hiển thị biểu tượng, hãy bảo đảm phần chữ vẫn truyền tải ý nghĩa; đừng phụ thuộc vào cách trình đọc màn hình phát âm ký hiệu hoặc nội dung sinh từ CSS.

### Thông báo ngắn khi có nhiều liên kết

Một trang có thể có nhiều liên kết cùng yêu cầu mở trong tab mới. Có thể thông báo theo quy ước chung ở đầu nhóm, nhưng cần cân nhắc liệu người dùng có nhận ra quy ước khi điều hướng trực tiếp đến từng liên kết hay không.

```html
<section aria-labelledby="tai-lieu-tham-khao">
  <h2 id="tai-lieu-tham-khao">Tài liệu tham khảo</h2>
  <p>Các liên kết trong danh sách dưới đây mở trong tab mới.</p>
  <ul>
    <li>
      <a href="https://docs.example.org/html" target="_blank" rel="noopener">
        Hướng dẫn HTML
      </a>
    </li>
    <li>
      <a href="https://docs.example.org/accessibility" target="_blank" rel="noopener">
        Hướng dẫn tiếp cận web
      </a>
    </li>
  </ul>
</section>
```

Đối với danh sách dài hoặc khi người dùng duyệt từng liên kết bằng trình đọc màn hình, thêm thông báo ngắn ngay trong từng tên liên kết thường dễ nhận biết hơn. Hãy dùng mức lặp lại phù hợp với thiết kế và kiểm tra thực tế.

## 7. Thông báo bằng chữ, `aria-label` và tên liên kết

Một giải pháp dễ tiếp cận thường **không cần ARIA phức tạp**:

```html
<a href="https://docs.example.org/html" target="_blank" rel="noopener">
  Hướng dẫn HTML (mở trong tab mới)
</a>
```

Văn bản hiển thị đã là tên liên kết có ý nghĩa. Không cần thêm một `aria-label` trùng nội dung.

Cẩn thận với ví dụ sau:

```html
<!-- Không nên: aria-label thay thế tên liên kết có thể nhìn thấy -->
<a
  href="https://docs.example.org/html"
  target="_blank"
  rel="noopener"
  aria-label="Mở cửa sổ mới"
>
  Hướng dẫn HTML
</a>
```

Ở nhiều trình đọc màn hình, `aria-label` trở thành tên truy cập của liên kết. Khi đó, người dùng có thể nghe “Mở cửa sổ mới” mà **không biết đây là tài liệu HTML**. Tên truy cập cũng có thể không phù hợp với nhãn hiển thị.

Nếu có yêu cầu thiết kế không hiển thị toàn bộ thông báo bằng chữ, có thể dùng một đoạn chữ chỉ hiển thị với công nghệ hỗ trợ:

```html
<a href="https://docs.example.org/html" target="_blank" rel="noopener">
  Hướng dẫn HTML
  <span class="sr-only"> (mở trong tab mới)</span>
</a>
```

```css
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
```

Cách này cần stylesheet hoạt động và không giúp mọi người dùng nhìn thấy thông báo. **Ưu tiên thông báo nhìn thấy được khi có thể**, vì người dùng có khó khăn về nhận thức, người dùng phóng to trang hoặc người không dùng trình đọc màn hình cũng được hưởng lợi.

Tránh dùng thuộc tính `title` trên liên kết làm **cách thông báo duy nhất**. Tooltip phụ thuộc cách tương tác, không ổn định trên màn hình cảm ứng và có thể khó tiếp cận với bàn phím.

## 8. Bảo mật khi dùng `_blank`: `rel="noopener"`

Với `target="_blank"`, tài liệu mở trong ngữ cảnh mới có thể có quan hệ với trang đã mở nó thông qua `window.opener` nếu quan hệ này không bị chặn. Trong những tình huống nhất định, trang đích không đáng tin có thể lợi dụng quan hệ đó để tác động đến ngữ cảnh mở ban đầu, chẳng hạn tìm cách điều hướng trang gốc sang một địa chỉ lừa đảo.

`rel="noopener"` yêu cầu ngăn tài liệu đích truy cập ngữ cảnh mở thông qua `window.opener`:

```html
<a
  href="https://docs.example.org/html"
  target="_blank"
  rel="noopener"
>
  Xem tài liệu HTML (mở trong tab mới)
</a>
```

Trong các trình duyệt hiện đại, liên kết `target="_blank"` thường đã có hành vi `noopener` mặc định. Dù vậy, khai báo `rel="noopener"` tường minh giúp thể hiện chủ đích và dễ nhận biết khi rà soát mã.

`noopener` không xác nhận trang đích là an toàn, không kiểm tra nội dung URL và không quyết định tab sẽ nằm ở đâu trên màn hình. Nó xử lý **mối quan hệ giữa ngữ cảnh mở và ngữ cảnh được mở**.

### `noreferrer` khác `noopener` ra sao?

`rel="noreferrer"` yêu cầu không gửi thông tin nguồn tham chiếu qua header `Referer` khi điều hướng và đồng thời có tác dụng như `noopener`.

| Thuộc tính | Tác dụng chính | Điểm cần cân nhắc |
| --- | --- | --- |
| `rel="noopener"` | Không cấp quyền truy cập `window.opener` cho tài liệu đích. | Thường phù hợp khi mở ngữ cảnh mới. |
| `rel="noreferrer"` | Không gửi thông tin nguồn tham chiếu trong điều hướng; đồng thời ngăn quan hệ opener. | Có thể ảnh hưởng phân tích nguồn truy cập hoặc cơ chế dựa vào header Referer. |
| `rel="noopener noreferrer"` | Diễn đạt rõ cả hai mục tiêu. | Dùng khi cần đồng thời cách ly opener và không truyền referrer. |

Ví dụ:

```html
<a
  href="https://doi-tac.example.org/huong-dan"
  target="_blank"
  rel="noopener noreferrer"
>
  Hướng dẫn của đối tác (mở trong tab mới)
</a>
```

Không nhất thiết thêm `noreferrer` vào mọi liên kết nếu yêu cầu bảo vệ nguồn tham chiếu không tồn tại. Chọn thuộc tính theo nhu cầu và chính sách của ứng dụng.

### Lưu ý với `target` có tên

`rel="noopener"` cũng ảnh hưởng đến việc nhắm ngữ cảnh có **tên tùy chọn**: trong trường hợp này, tên có thể được xử lý như yêu cầu mở ngữ cảnh mới thay vì tái sử dụng ngữ cảnh có tên. Vì vậy, nếu cần điều hướng vào một `iframe` được đặt tên, hãy kiểm tra thiết kế trước khi thêm `noopener` theo thói quen vào mọi liên kết.

## 9. Mở vào một ngữ cảnh có tên

`target` không chỉ nhận các từ khóa `_blank`, `_self`, `_parent` và `_top`. Nó còn nhận **tên của một ngữ cảnh duyệt**. Một trường hợp dễ minh họa là `<iframe>` có thuộc tính `name`.

```html
<section aria-labelledby="vi-du-xem-truoc">
  <h2 id="vi-du-xem-truoc">Xem trước bài học</h2>

  <p>
    <a href="/html/vi-du-01.html" target="khungXemTruoc">
      Xem ví dụ 01 trong khung bên dưới
    </a>
  </p>

  <p>
    <a href="/html/vi-du-02.html" target="khungXemTruoc">
      Xem ví dụ 02 trong khung bên dưới
    </a>
  </p>

  <iframe
    name="khungXemTruoc"
    title="Nội dung xem trước bài HTML"
    src="/html/gioi-thieu.html"
    width="640"
    height="320"
  ></iframe>
</section>
```

Ở đây, hai liên kết đều nhắm đến `khungXemTruoc`. Nếu ngữ cảnh có tên này tồn tại và trình duyệt cho phép, nội dung đích được điều hướng **trong iframe**, không nhất thiết tạo tab mới.

Điều cần chú ý:

- `name` của `<iframe>` xác định tên ngữ cảnh, còn `title` mô tả nội dung iframe cho người dùng công nghệ hỗ trợ.
- Văn bản liên kết nên cho biết đích sẽ mở trong vùng xem trước, tránh gây bất ngờ.
- Một số website chặn bị nhúng bằng chính sách bảo mật như `X-Frame-Options` hoặc CSP `frame-ancestors`. Khi đó, khung có thể không hiển thị nội dung.
- Nếu dùng `sandbox` trên iframe, các hạn chế điều hướng và nội dung phải được xét riêng.
- Với bài học chính hoặc điều hướng tuyến tính, liên kết mở cùng tab thường đơn giản và dễ sử dụng hơn iframe.

Trong ví dụ này, các URL cùng website được giả định có thể hiển thị trong iframe. Không dùng ví dụ để suy ra mọi URL trên Internet đều cho phép nhúng.

## 10. `_parent` và `_top` trong tài liệu nhúng

Khi một tài liệu đang chạy bên trong iframe, có thể tồn tại **ngữ cảnh hiện tại**, **ngữ cảnh cha** và **ngữ cảnh cấp cao nhất**.

Hình dung:

```text
Tab trình duyệt (ngữ cảnh cấp cao nhất)
  └── iframe A (ngữ cảnh cha)
       └── iframe B (ngữ cảnh hiện tại)
```

Nếu một liên kết trong iframe B có:

- `target="_self"`: yêu cầu điều hướng iframe B.
- `target="_parent"`: yêu cầu điều hướng iframe A.
- `target="_top"`: yêu cầu điều hướng toàn bộ tab cấp cao nhất.
- `target="_blank"`: yêu cầu tạo ngữ cảnh mới.

Ví dụ tài liệu bên trong iframe:

```html
<a href="/trang-chu.html" target="_top">
  Mở trang chủ trong toàn bộ tab
</a>
```

**Các yêu cầu này có thể bị hạn chế bởi sandbox và các quy tắc điều hướng/bảo mật của trình duyệt.** Chúng không phải cách vượt qua mọi chính sách nhúng.

Nếu không có ngữ cảnh cha (trang đã ở cấp cao nhất), `_parent` và `_top` thường tương đương điều hướng chính trang đó.

Người mới học không cần sử dụng hai giá trị này trong mọi trang. Chúng chủ yếu hữu ích khi thiết kế ứng dụng có tài liệu nhúng và yêu cầu điều hướng rõ ràng giữa các ngữ cảnh.

## 11. `<base target>`: một thay đổi ảnh hưởng toàn trang

Phần tử `<base>` trong `<head>` có thể đặt **ngữ cảnh đích mặc định** cho các liên kết và biểu mẫu không khai báo `target` riêng:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Tài liệu tham khảo HTML</title>
  <base target="_blank">
</head>
<body>
  <main>
    <h1>Đường dẫn hữu ích</h1>

    <a href="https://docs.example.org/html">
      Hướng dẫn HTML
    </a>

    <a href="/html/bai-tiep.html" target="_self">
      Bài tiếp theo trong tab hiện tại
    </a>
  </main>
</body>
</html>
```

Trong ví dụ, liên kết “Hướng dẫn HTML” **kế thừa `target="_blank"`** từ `<base>`. Liên kết “Bài tiếp theo” có `target="_self"` riêng nên không kế thừa ngữ cảnh đích mặc định.

Một `<base target="_blank">` có thể khiến nhiều liên kết vốn được người dùng kỳ vọng mở trong cùng tab lại mở ngữ cảnh mới. Điều đó dễ làm trải nghiệm khó đoán, đặc biệt khi thiếu thông báo trên từng liên kết.

**Khuyến nghị:** Thông thường, đặt `target` trực tiếp trên những liên kết thực sự cần mở nơi khác sẽ dễ kiểm soát hơn. Chỉ dùng `<base target>` khi chủ đích điều hướng mặc định cho toàn tài liệu đã được xem xét kỹ và được thông báo phù hợp.

Lưu ý `<base href>` và `<base target>` có vai trò khác nhau: `href` thay đổi **URL cơ sở** cho các đường dẫn tương đối; `target` thay đổi **ngữ cảnh điều hướng mặc định**. Đừng nhầm hai thuộc tính này.

## 12. `target` trên biểu mẫu

Ngoài liên kết `<a>`, thuộc tính `target` cũng có trên `<form>`. Nó xác định nơi trình duyệt hiển thị **phản hồi sau khi gửi biểu mẫu**.

Ví dụ:

```html
<form action="/tra-cuu" method="get" target="_self">
  <label for="ma-bai">Mã bài học</label>
  <input id="ma-bai" name="ma-bai" required>
  <button type="submit">Tra cứu</button>
</form>
```

Phản hồi tra cứu hiển thị trong ngữ cảnh hiện tại. Nếu đổi thành:

```html
<form action="/tra-cuu" method="get" target="_blank">
  <label for="ma-bai-moi">Mã bài học</label>
  <input id="ma-bai-moi" name="ma-bai" required>
  <button type="submit">
    Tra cứu (mở kết quả trong tab mới)
  </button>
</form>
```

Trình duyệt sẽ yêu cầu mở phản hồi trong ngữ cảnh mới. Cách này có thể bất ngờ, vì người dùng thường mong **nhấn Gửi rồi xem kết quả ngay trong luồng hiện tại**.

Với biểu mẫu:

1. Chọn `target="_self"` hoặc bỏ `target` nếu muốn giữ luồng thông thường và không có `<base target>` can thiệp.
2. Nếu thực sự cần mở phản hồi trong ngữ cảnh mới, **thông báo trước khi người dùng gửi**, chẳng hạn trên nút hoặc lời giải thích gần nút.
3. Không dựa vào tab mới để bảo vệ dữ liệu nhạy cảm; phải xử lý xác thực, phân quyền, HTTPS và thông tin gửi theo cơ chế riêng.
4. Kiểm tra đích `action` và HTTP method phù hợp; `target` không thay đổi ý nghĩa `GET` hoặc `POST`.
5. Khi dữ liệu nhập cần xác thực, dùng nhãn `<label>` và các thuộc tính biểu mẫu phù hợp để người dùng hiểu các trường.

`target` trên biểu mẫu không phải yêu cầu tải tài nguyên nền hay cơ chế gửi API. Nó điều khiển **nơi điều hướng kết quả submit**.

## 13. Đừng nhầm `target` với các cơ chế khác

| Thành phần | Tác dụng | Có tự mở tab mới không? |
| --- | --- | --- |
| `href` | Chỉ định địa chỉ đích cho liên kết. | Không; còn phụ thuộc ngữ cảnh điều hướng và thao tác người dùng. |
| `target="_blank"` | Yêu cầu mở tài liệu trong ngữ cảnh mới. | Có yêu cầu, cách hiển thị thực tế do trình duyệt quyết định. |
| `rel="noopener"` | Ngăn truy cập từ trang mới qua `window.opener`. | Không phải cơ chế chọn nơi hiển thị. |
| `rel="external"` | Đánh dấu quan hệ rằng liên kết là tài nguyên bên ngoài trong các ngữ cảnh phù hợp. | Không. |
| `download` | Gợi ý trình duyệt tải tài nguyên xuống thay vì điều hướng, với các giới hạn và quy tắc áp dụng. | Không phải cơ chế mở tab mới. |
| `<base target>` | Đặt target mặc định cho liên kết và biểu mẫu. | Có thể khiến nhiều điều hướng mở mới nếu đặt `_blank`. |
| `window.open()` trong JavaScript | API lập trình để yêu cầu mở cửa sổ/ngữ cảnh. | Có thể, nhưng chịu chính sách trình duyệt và chặn cửa sổ bật lên. |

Không dùng JavaScript `window.open()` chỉ để thay thế một liên kết HTML đơn giản. Liên kết `<a href>` có thể được trình duyệt hỗ trợ bằng bàn phím, menu ngữ cảnh, chức năng sao chép địa chỉ và điều hướng khi JavaScript không tải.

Ví dụ nên dùng liên kết thật:

```html
<a href="/html/phan-tich-dom.html">
  Tìm hiểu cách trình duyệt tạo DOM
</a>
```

Một phần tử `<div>` có sự kiện click không tự có đầy đủ ngữ nghĩa và tương tác bàn phím như liên kết. Nếu mục đích là **đi đến URL khác**, dùng `<a href>`.

## 14. Liên kết tới cùng trang và phần `#fragment`

Một liên kết đến `id` trong cùng trang thường nên giữ ngữ cảnh hiện tại:

```html
<nav aria-label="Mục lục bài học">
  <a href="#bao-mat">Đến phần bảo mật</a>
</nav>

<section id="bao-mat">
  <h2>Bảo mật khi mở tab mới</h2>
  <p>Ví dụ về thuộc tính rel.</p>
</section>
```

Nếu không có URL cơ sở khác làm thay đổi đích, liên kết `href="#bao-mat"` yêu cầu điều hướng đến đoạn tương ứng trong chính tài liệu. Thêm `target="_blank"` sẽ yêu cầu mở URL chứa fragment trong ngữ cảnh khác, thường **trái với kỳ vọng của mục lục nội trang**.

Với `<base href>`, đường dẫn fragment tương đối cũng được phân giải theo URL cơ sở. Vì vậy, cần kiểm tra thêm URL thực tế nếu trang có `<base>`. Dù vậy, vấn đề chính vẫn là: mục lục nội trang thường phải đưa người dùng tới đúng heading mà **không làm họ mất ngữ cảnh đọc**.

## 15. Thực hành thiết kế liên kết dễ tiếp cận

Xét một trang học HTML có ba loại điều hướng:

1. Bài tiếp theo trên cùng website.
2. Tài liệu tham khảo cần đọc song song.
3. Liên kết tới một heading trong bài hiện tại.

Có thể viết:

```html
<main>
  <h1>Liên kết trong HTML</h1>

  <nav aria-label="Điều hướng bài học">
    <a href="/html/bai-06.html">Đọc bài tiếp theo</a>
  </nav>

  <p>
    Để đối chiếu khi thực hành, hãy xem
    <a
      href="https://docs.example.org/html"
      target="_blank"
      rel="noopener"
    >
      tài liệu tham khảo HTML (mở trong tab mới)
    </a>.
  </p>

  <p><a href="#ghi-nho">Đến phần ghi nhớ</a></p>

  <section id="ghi-nho" aria-labelledby="tieu-de-ghi-nho">
    <h2 id="tieu-de-ghi-nho">Ghi nhớ</h2>
    <p>Chọn target theo mục đích điều hướng.</p>
  </section>
</main>
```

Mỗi liên kết được đặt đúng vai trò:

- Liên kết sang bài tiếp theo đi cùng tab để giữ mạch học.
- Tài liệu tham khảo có lý do xem song song, được báo trước về tab mới và có `rel="noopener"`.
- Liên kết nội trang dùng fragment, không tạo ngữ cảnh mới.

Phần tử `<a>` được trình duyệt hiểu trực tiếp và vẫn hoạt động khi script không chạy. Chữ thông báo là nội dung HTML thật nên không phụ thuộc vào icon, CSS hoặc script.

## 16. Kiểm tra hành vi bằng trình duyệt và bàn phím

Sau khi tạo một tệp HTML thử nghiệm, hãy kiểm tra các tình huống sau:

| Thử nghiệm | Điều cần quan sát |
| --- | --- |
| Nhấn liên kết không có `target`, không có `<base target>`. | Điều hướng thường diễn ra trong ngữ cảnh hiện tại. |
| Nhấn liên kết có `target="_blank"`. | Trình duyệt yêu cầu ngữ cảnh mới; xác định nơi tab/cửa sổ xuất hiện. |
| Quay lại trang gốc sau liên kết `_blank`. | Có thể cần chuyển về tab/cửa sổ trước thay vì bấm Back ở ngữ cảnh mới. |
| Dùng Tab để di chuyển tiêu điểm qua các liên kết, Enter để kích hoạt. | Mọi liên kết thật đều sử dụng được bằng bàn phím; thông báo hành vi vẫn nhận biết được. |
| Tắt JavaScript hoặc mô phỏng tải JavaScript lỗi. | Các liên kết `<a href>` vẫn điều hướng theo cách chuẩn. |
| Dùng chức năng của trình duyệt để tự mở liên kết trong tab mới. | Người dùng vẫn kiểm soát cách mở khi muốn. |
| Kiểm tra liên kết trong `iframe` có `target` là tên khung. | Đích có được hiển thị trong khung như dự kiến không? |
| Kiểm tra trang có `<base target>`. | Các liên kết không khai báo `target` riêng có đang kế thừa giá trị mặc định không? |

Trong Developer Tools, bạn có thể quan sát phần tử thực trong DOM:

```html
<a
  id="lien-ket-mau"
  href="https://docs.example.org/html"
  target="_blank"
  rel="noopener"
>
  Tài liệu HTML (mở trong tab mới)
</a>
```

```javascript
const link = document.querySelector("#lien-ket-mau");

link.getAttribute("target");
// "_blank"

link.target;
// "_blank"

link.rel;
// "noopener"

link.href;
// URL đích đã được trình duyệt phân giải
```

Việc DOM có `target="_blank"` chứng minh ý định trong HTML, **không chứng minh trước trải nghiệm tab/cửa sổ của mọi người dùng**. Khi đánh giá khả năng tiếp cận, hãy kiểm tra hành vi thực tế trong những trình duyệt và công nghệ hỗ trợ mà sản phẩm dùng.

## 17. Lỗi thường gặp và cách sửa

| Lỗi | Tác động | Cách sửa |
| --- | --- | --- |
| Dùng `_blank` cho mọi liên kết bên ngoài. | Mở quá nhiều tab, làm người dùng mất ngữ cảnh. | Chọn mở mới theo nhu cầu thực tế của tác vụ. |
| Dùng `_blank` nhưng không thông báo trước. | Người dùng bất ngờ khi ngữ cảnh thay đổi. | Bổ sung “(mở trong tab mới)” ngay trong tên liên kết hoặc cách thông báo rõ tương đương. |
| Chỉ dùng icon mũi tên để báo mở tab mới. | Một số người dùng không hiểu hoặc không nhận biết icon. | Có thông báo bằng chữ dễ nhận thấy. |
| `aria-label="Mở tab mới"` thay thế tên đích có ý nghĩa. | Tên liên kết bị mất thông tin về nội dung đích. | Giữ cả tên đích và thông báo hành vi trong tên liên kết. |
| Thiếu `rel="noopener"` khi cố ý mở ngữ cảnh mới. | Chủ đích bảo vệ quan hệ opener kém rõ ràng, nhất là khi cần hỗ trợ môi trường khác nhau. | Thêm `rel="noopener"` tường minh. |
| Thêm `noreferrer` mà chưa hiểu tác dụng. | Có thể làm mất thông tin nguồn tham chiếu cần cho hệ thống phân tích. | Chỉ dùng khi cần chính sách không gửi referrer. |
| Đặt `<base target="_blank">` nhưng chỉ muốn vài liên kết mở mới. | Cả trang có nhiều chuyển hướng bất ngờ. | Đặt `target="_blank"` riêng trên liên kết phù hợp. |
| Cho rằng `target="khungXemTruoc"` luôn tạo tab mới. | Có thể điều hướng iframe hoặc ngữ cảnh có tên tương ứng. | Kiểm tra tên khung và nhu cầu thực tế. |
| Gắn `_blank` vào liên kết `#fragment` của mục lục. | Có thể mở thêm tab thay vì cuộn trong trang đang đọc. | Dùng liên kết fragment thông thường. |
| Tạo điều hướng chỉ bằng sự kiện click trên `<div>`. | Thiếu hành vi liên kết chuẩn và có thể khó dùng với bàn phím. | Dùng `<a href>` cho điều hướng. |

## 18. Bài thực hành

Giả sử bạn viết một trang bài tập HTML tại URL `https://hoc.example/html/lien-ket.html`. Trang có phần hướng dẫn, tài liệu tham khảo trên website khác và phần ghi chú nội trang.

**Bài A — Chọn `target`:** Viết một liên kết “Bài tiếp theo” đến `/html/bai-tiep.html` trong cùng tab. Có cần khai báo `target` không nếu tài liệu không có `<base target>`?

**Bài B — Thông báo rõ ràng:** Viết liên kết đến `https://docs.example.org/html` để người học mở tài liệu song song trong ngữ cảnh mới. Nêu tên tài liệu, thông báo tab mới và thuộc tính bảo vệ opener.

**Bài C — Điều hướng nội trang:** Viết liên kết đến heading `<h2 id="ket-luan">Kết luận</h2>` trong cùng trang. Có nên dùng `_blank` không?

**Bài D — Ngữ cảnh có tên:** Tạo một `<iframe>` có tên `khungViDu` và nhãn mô tả dễ hiểu. Tạo liên kết `/vi-du/trang-01.html` mở vào khung này.

**Bài E — Dự đoán hành vi:** Mã dưới đây khiến những liên kết nào mở ngữ cảnh mới theo mặc định? Liên kết nào có yêu cầu mở cùng ngữ cảnh hiện tại?

```html
<head>
  <base target="_blank">
</head>
<body>
  <a href="/a.html">Trang A</a>
  <a href="/b.html" target="_self">Trang B</a>
  <a href="/c.html">Trang C</a>
</body>
```

**Bài F — Phân tích sự cố:** Giải thích hai vấn đề trong đoạn sau và đề xuất cách sửa phù hợp:

```html
<a href="https://doi-tac.example.org/huong-dan"
   target="_blank"
   aria-label="Bấm vào đây">
  Hướng dẫn của đối tác
</a>
```

Hãy hoàn thành các bài trước khi xem phần tự đối chiếu.

### Đáp án tự đối chiếu

**Bài A:**

```html
<a href="/html/bai-tiep.html">Bài tiếp theo</a>
```

Nếu không có `<base target>` làm thay đổi mặc định, không cần ghi `target="_self"`.

**Bài B:**

```html
<a
  href="https://docs.example.org/html"
  target="_blank"
  rel="noopener"
>
  Tài liệu tham khảo HTML (mở trong tab mới)
</a>
```

**Bài C:**

```html
<a href="#ket-luan">Đến phần kết luận</a>
<h2 id="ket-luan">Kết luận</h2>
```

Không cần `_blank`; mục đích là điều hướng đến vị trí trong tài liệu hiện tại, nếu không có URL cơ sở khác làm thay đổi đích.

**Bài D:**

```html
<p>
  <a href="/vi-du/trang-01.html" target="khungViDu">
    Xem trang ví dụ trong khung bên dưới
  </a>
</p>

<iframe
  name="khungViDu"
  title="Khung xem trước trang ví dụ HTML"
  src="/vi-du/gioi-thieu.html"
  width="640"
  height="360"
></iframe>
```

Ví dụ giả định trang đích cùng website và được phép hiển thị trong iframe.

**Bài E:** `Trang A` và `Trang C` kế thừa `target="_blank"` từ `<base>`, do đó yêu cầu mở ngữ cảnh mới. `Trang B` khai báo riêng `target="_self"` nên điều hướng ngữ cảnh hiện tại.

**Bài F:** Liên kết mở ngữ cảnh mới nhưng chưa thông báo hành vi cho người dùng; `aria-label="Bấm vào đây"` còn thay thế tên liên kết có ý nghĩa. Có thể sửa:

```html
<a
  href="https://doi-tac.example.org/huong-dan"
  target="_blank"
  rel="noopener"
>
  Hướng dẫn của đối tác (mở trong tab mới)
</a>
```

Mã sửa giữ tên đích và thông báo hiển thị, đồng thời khai báo `noopener` rõ ràng.

## 19. Checklist trước khi xuất bản

- Liên kết có `href` hợp lệ và văn bản mô tả rõ **nội dung đích** không?
- Việc mở tab/cửa sổ mới có thực sự phục vụ tác vụ người dùng không?
- Nếu dùng `target="_blank"`, người dùng có được **thông báo trước** bằng văn bản dễ nhận biết không?
- Liên kết mở ngữ cảnh mới có `rel="noopener"` phù hợp không? `noreferrer` đã được chọn theo nhu cầu thực tế chưa?
- Có `<base target>` ảnh hưởng ngoài dự kiến đến toàn bộ liên kết và biểu mẫu không?
- Các liên kết `_parent`, `_top` hoặc target có tên đã được thử trong ngữ cảnh iframe thực tế chưa?
- Các liên kết `#fragment` nội trang có đưa người đọc đến đúng heading không?
- Người dùng có thể kích hoạt và hiểu liên kết bằng **bàn phím** và công nghệ hỗ trợ không?
- Khi JavaScript hoặc CSS không tải, liên kết HTML và thông báo hành vi có còn hữu ích không?
- Đã thử hành vi khi mở bằng chuột, bàn phím và chế độ mở tab mới của trình duyệt chưa?

**Ghi nhớ:** `href` nói **đi đâu**, `target` nói **đi trong ngữ cảnh nào**. Dùng `_self` hoặc bỏ `target` cho luồng điều hướng thông thường; chỉ dùng `_blank` khi có lý do giữ trang gốc và **thông báo rõ việc mở ngữ cảnh mới**. Khi mở mới, `rel="noopener"` giúp bảo vệ quan hệ giữa hai ngữ cảnh. Cách kết hợp liên kết HTML thật, tên đích dễ hiểu và thông báo sớm sẽ giúp trang dễ dùng cả khi tải chậm hoặc JavaScript gặp lỗi.
