# `data` cho nội dung hiển thị gắn với giá trị máy đọc

Trên một trang sản phẩm, người dùng thường muốn nhìn thấy tên dễ hiểu và giá được định dạng theo ngôn ngữ của mình. Trong khi đó, chương trình lại cần một mã sản phẩm ổn định hoặc giá trị số ở dạng dễ xử lý. Phần tử HTML **`<data>`** giúp biểu diễn **cùng một thông tin ở hai dạng**: nội dung hiển thị cho người đọc và một giá trị tương ứng dành cho phần mềm.

```html
<p>
  Giá bán:
  <data value="125000">125.000 ₫</data>
</p>
```

Trong ví dụ, người dùng đọc được “125.000 ₫”, còn chương trình có thể lấy chuỗi `"125000"` từ thuộc tính `value` mà không cần đoán dấu phân cách hàng nghìn. Phần tử này không tự thực hiện phép tính và không tự quy định đơn vị tiền tệ; trang hoặc ứng dụng phải xác định ngữ cảnh của giá trị.

Đây là một phần của chương **Nội dung chuyên biệt** thuộc mô-đun **WEB_HTML**. Khi xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, ta ưu tiên giữ nội dung có ý nghĩa trong HTML gốc để trang vẫn sử dụng được nếu CSS, JavaScript hoặc các tài nguyên khác tải chậm hay bị lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của `<data>` và vai trò bắt buộc của thuộc tính `value`.
- Phân biệt **văn bản hiển thị** với **giá trị máy đọc**, đồng thời giữ hai dạng thống nhất về ý nghĩa.
- Chọn trường hợp dùng `<data>` phù hợp, như mã hàng, giá tiền, mã danh mục và số lượng được trình bày bằng chữ.
- Phân biệt `<data>` với `<time>`, `<output>`, `<meter>`, `<progress>`, `<span>` và thuộc tính `data-*`.
- Đọc, thay đổi `value` qua DOM mà không nhầm nó với dữ liệu được gửi từ biểu mẫu.
- Thiết kế ví dụ thực tế dễ truy cập, có cấu trúc rõ ràng và không phụ thuộc hoàn toàn vào JavaScript.

## 2. `<data>` là gì?

`<data>` là phần tử HTML dùng để **liên kết nội dung được hiển thị của nó với một dạng biểu diễn mà máy có thể đọc được**, thông qua thuộc tính `value`.

Cấu trúc điển hình:

```html
<data value="gia-tri-may-doc">Nội dung hiển thị</data>
```

Hai thành phần có vai trò riêng:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Văn bản giữa `<data>` và `</data>` | Nội dung người dùng nhìn thấy và đọc được | `125.000 ₫` |
| Thuộc tính `value` | Cách biểu diễn tương ứng để phần mềm sử dụng | `125000` |

Ví dụ khác:

```html
<ul>
  <li><data value="SKU-104">Sổ tay học HTML</data></li>
  <li><data value="SKU-105">Bộ thẻ ghi nhớ CSS</data></li>
</ul>
```

Người đọc thấy tên sản phẩm, còn mỗi `<data>` gắn tên sản phẩm đó với một mã hàng. Nếu mã hàng được dùng như định danh trong hệ thống, hãy bảo đảm mã được cập nhật từ cùng nguồn dữ liệu với tên sản phẩm.

### `value` cần thể hiện đúng nội dung hiển thị

Theo ngữ nghĩa của phần tử, giá trị trong `value` phải là **dạng biểu diễn của chính nội dung được bọc trong `<data>`**, không phải một thông tin tùy ý không liên quan. Ví dụ:

```html
<!-- Hợp lý: số được viết bằng chữ và dạng chữ số -->
<data value="42">bốn mươi hai</data>

<!-- Hợp lý khi hệ thống dùng SKU để định danh tên sản phẩm này -->
<data value="SKU-104">Sổ tay học HTML</data>

<!-- Sai về ý nghĩa: giá trị "42" không biểu diễn nhãn "Đang xử lý" -->
<data value="42">Đang xử lý</data>
```

Nếu muốn gắn một thông tin khác không phải dạng biểu diễn của văn bản, hãy chọn cấu trúc hoặc thuộc tính phù hợp thay vì ép mọi dữ liệu vào `value`.

### Không cần dùng `<data>` cho mọi đoạn văn

Các đoạn thông thường chỉ phục vụ đọc hiểu, như lời chào hoặc một đoạn giải thích, không cần bọc `<data>`. Chỉ dùng khi thực sự có **một giá trị tương đương hữu ích cho máy**.

```html
<!-- Thông thường không cần data -->
<p>Chào mừng bạn đến với khóa học HTML.</p>
```

## 3. Cú pháp HTML của `<data>`

`<data>` có thẻ mở và thẻ đóng; nội dung của nó là **phrasing content** (nội dung dạng văn bản/nội tuyến). Phần tử có thể đặt trong đoạn văn, ô bảng, mục danh sách hoặc tiêu đề khi cấu trúc của phần tử cha cho phép.

```html
<p>
  Mã sản phẩm:
  <data value="P-2048">P-2048</data>
</p>
```

Thuộc tính `value` là **bắt buộc theo yêu cầu của phần tử** và cần chứa một giá trị biểu diễn được nội dung của phần tử. Trình duyệt có thể vẫn hiển thị văn bản khi bạn quên `value`, nhưng việc hiển thị không có nghĩa là markup đã đúng và cung cấp đầy đủ thông tin máy đọc.

```html
<!-- Không đúng yêu cầu của data vì thiếu value -->
<p>Mã: <data>SP-001</data></p>

<!-- Đúng -->
<p>Mã: <data value="SP-001">SP-001</data></p>
```

`value` là **chuỗi**, không tự chuyển thành số hay một kiểu dữ liệu đặc biệt. Bạn có thể dùng một định dạng ổn định như số nguyên, mã SKU, mã danh mục hoặc mã định danh của hệ thống. Quy ước được chọn phải nhất quán và dễ giải thích.

### `<data>` không có kiểu hiển thị đặc biệt bắt buộc

Theo cách hiển thị thông thường, `<data>` nằm trong dòng văn bản; trình duyệt không tự dựng thẻ giá, biểu tượng hay màu sắc đặc biệt. Nếu muốn trình bày như nhãn hoặc mức giá, bạn có thể sử dụng CSS:

```html
<style>
  .gia {
    font-weight: 700;
  }
</style>

<p>
  Giá:
  <data class="gia" value="125000">125.000 ₫</data>
</p>
```

Khi CSS không tải, dòng “Giá: 125.000 ₫” vẫn có nghĩa và vẫn đọc được. Đây là lợi ích của việc đặt nội dung thực ngay trong HTML.

## 4. Ví dụ 1: mã sản phẩm và tên hiển thị

Một mã sản phẩm có thể khó nhớ, nhưng tên hiển thị thân thiện hơn. Ta có thể gắn mã vào chính tên đó:

```html
<article>
  <h2>
    <data value="SP-HTML-01">Sổ tay HTML cho người mới</data>
  </h2>

  <p>Tóm tắt những phần tử HTML quan trọng.</p>

  <a href="/san-pham/sp-html-01">Xem chi tiết sản phẩm</a>
</article>
```

Giải thích:

- `<article>` biểu diễn một khối nội dung có thể đứng tương đối độc lập trong trang.
- `<h2>` giữ đúng ngữ nghĩa tiêu đề trong mạch nội dung.
- `<data>` bọc tên sản phẩm và gắn với mã `SP-HTML-01`.
- `<a>` vẫn là liên kết điều hướng thực sự, hoạt động không cần JavaScript.

Không dùng `<data>` như một nút hoặc liên kết. Nó không tự có khả năng nhấp và không có hành vi gửi dữ liệu. Nếu người dùng cần mở trang sản phẩm, hãy dùng `<a href="...">`; nếu cần thực hiện một hành động, hãy dùng `<button>` phù hợp.

### Tại sao không chỉ dùng mã dưới dạng văn bản?

Nếu người dùng cần nhìn cả mã sản phẩm, bạn hoàn toàn có thể viết:

```html
<p>Mã sản phẩm: <data value="SP-HTML-01">SP-HTML-01</data></p>
```

Lúc này hai dạng giống nhau. `<data>` vẫn có thể làm rõ đây là một giá trị có định dạng ổn định, nhưng **nếu không có nhu cầu biểu diễn giá trị cho máy**, cách viết bình thường `<p>Mã sản phẩm: SP-HTML-01</p>` cũng hợp lệ và đơn giản hơn.

## 5. Ví dụ 2: giá bán hiển thị theo tiếng Việt

Giá tiền cho thấy sự khác biệt rõ giữa hai dạng biểu diễn.

```html
<article>
  <h2>Sổ tay học HTML</h2>

  <p>
    Giá bán:
    <data value="125000">125.000 ₫</data>
  </p>
</article>
```

Nếu phần mềm cần xử lý giá ở đơn vị đồng Việt Nam:

- Văn bản hiển thị: `125.000 ₫`, dễ đọc với nhiều người sử dụng tiếng Việt.
- Giá trị máy đọc: `"125000"`, chuỗi chữ số không kèm dấu phân cách hàng nghìn.
- **Đơn vị tiền tệ:** cần được xác định rõ theo ngữ cảnh, trong ví dụ là VND. Giá trị `125000` riêng lẻ chưa đủ cho một hệ thống đa tiền tệ.

Có thể ghi rõ bằng văn bản:

```html
<p>
  Giá (VND):
  <data value="125000">125.000 ₫</data>
</p>
```

Không nên đưa một chuỗi đã định dạng hiển thị như `"125.000 ₫"` vào `value` nếu chương trình dự kiến chuyển thẳng giá trị sang số bằng `Number()`. Hãy thống nhất quy ước giữa phía tạo HTML và phía đọc dữ liệu.

### Không dùng dữ liệu trình duyệt để thay xác nhận giá ở máy chủ

`<data>` mô tả thông tin trên trang. Người dùng có thể sửa DOM bằng DevTools hoặc mã JavaScript; vì vậy máy chủ **không được tin giá lấy từ trang** làm giá thanh toán cuối cùng. Hệ thống bán hàng cần dựa vào dữ liệu và quy tắc giá hợp lệ ở phía máy chủ.

## 6. Ví dụ 3: số lượng và cách viết bằng chữ

Khi nội dung hướng đến người đọc có thể dùng chữ thay cho chữ số, `value` cung cấp dạng xử lý đơn giản:

```html
<p>
  Số người tham gia:
  <data value="42">bốn mươi hai</data>
</p>
```

Tương tự, với một số lượng có đơn vị:

```html
<p>
  Khối lượng gói hàng:
  <data value="1500">1,5 kg</data>
</p>
```

Ở ví dụ thứ hai, `value="1500"` chỉ có ý nghĩa đầy đủ **nếu quy ước của hệ thống xác định đơn vị là gam**. Không có cơ chế tự động nào trong `<data>` báo cho mọi trình đọc biết rằng “1500” là gam.

Một cách trình bày rõ hơn khi cần trao đổi dữ liệu giữa các hệ thống:

```html
<p>
  Khối lượng (gam):
  <data value="1500">1,5 kg</data>
</p>
```

Nếu dữ liệu cần dùng chung giữa nhiều chương trình, bạn nên công bố hoặc tuân theo một quy ước chuẩn về **đơn vị, dấu thập phân và kiểu giá trị**. `<data>` cung cấp nơi chứa chuỗi có cấu trúc, nhưng không tự định nghĩa đơn vị đo.

## 7. Khi nào dùng `<time>` thay vì `<data>`?

**Đây là ngoại lệ quan trọng:** nếu nội dung có giá trị máy đọc là **ngày, giờ, thời điểm hoặc khoảng thời gian**, HTML có phần tử chuyên biệt **`<time>`** phù hợp hơn.

```html
<p>
  Ngày khai giảng:
  <time datetime="2026-12-20">20/12/2026</time>
</p>
```

`<time>` dùng `datetime` để cung cấp biểu diễn ngày/giờ có ý nghĩa theo cú pháp được HTML hỗ trợ. Nó thể hiện rõ đây là thời gian, thay vì chỉ là một chuỗi bất kỳ.

So sánh:

| Nhu cầu | Phần tử phù hợp | Ví dụ |
| --- | --- | --- |
| Tên sản phẩm gắn mã trong hệ thống | `data` | `<data value="SP-12">Sổ tay HTML</data>` |
| Giá bán gắn chuỗi số chuẩn hóa | `data` | `<data value="125000">125.000 ₫</data>` |
| Một ngày có biểu diễn chuẩn | `time` | `<time datetime="2026-12-20">20/12</time>` |
| Thời điểm đầy đủ có múi giờ | `time` | `<time datetime="2026-12-20T09:00:00+07:00">9 giờ</time>` |
| Khoảng thời gian có cú pháp hợp lệ theo HTML | `time` | `<time datetime="PT2H">2 giờ</time>` |

Không dùng `<data value="2026-12-20">20/12/2026</data>` khi mục đích chính là đánh dấu ngày; `<time>` cung cấp ngữ nghĩa chuyên biệt rõ hơn.

## 8. Phân biệt `<data>` với các phần tử và thuộc tính gần giống

Để chọn đúng HTML, cần hiểu **vai trò** thay vì chỉ so tên thẻ.

| Thành phần | Vai trò | Điểm khác với `<data>` |
| --- | --- | --- |
| `<data>` | Gắn nội dung hiển thị với giá trị máy đọc | Có `value` và nội dung tương đương |
| `<time>` | Biểu diễn thời gian, ngày, khoảng thời gian | Dùng `datetime` và cú pháp thời gian phù hợp |
| `<output>` | Hiển thị kết quả của phép tính hoặc hành động | Phù hợp với kết quả được tính trong biểu mẫu |
| `<meter>` | Biểu diễn một đại lượng trong khoảng đã biết | Dùng khi cần ngữ nghĩa đo lường trong một miền giá trị |
| `<progress>` | Cho biết tiến độ hoàn thành một tác vụ | Có ngữ nghĩa trạng thái tiến trình |
| `<span>` | Nhóm nội dung dạng dòng mà không tự mang ngữ nghĩa đặc biệt | Không tạo ánh xạ giá trị máy đọc |
| `<meta>` | Cung cấp metadata theo các quy tắc của phần tử | Không dùng thay `data` để bọc nội dung hiển thị |
| Thuộc tính `data-*` | Gắn dữ liệu tùy biến vào **bất kỳ phần tử HTML thích hợp** | Là thuộc tính, không phải phần tử `<data>` |

### `<output>`: kết quả tính toán

```html
<form>
  <label for="so-luong">Số lượng</label>
  <input id="so-luong" name="soLuong" type="number" min="1" value="2">

  <p>Tổng: <output id="tong">250.000 ₫</output></p>
</form>
```

`<output>` mang ngữ nghĩa kết quả tính toán hoặc hành động của người dùng. Khi cần tự tính lại tổng tiền, ứng dụng có thể cập nhật nội dung của `<output>`. Nếu mục đích chỉ là ghép một giá trị số đã biết với cách hiển thị cho người dùng, `<data>` phù hợp hơn.

### `<meter>`: giá trị nằm trong một khoảng

```html
<label for="muc-hoan-thanh">Mức đạt mục tiêu</label>
<meter id="muc-hoan-thanh" min="0" max="100" value="75">75%</meter>
```

`<meter>` có ngữ nghĩa đại lượng trong một khoảng, với các thuộc tính như `min`, `max`, `low`, `high`, `optimum`. Không thay nó bằng `<data value="75">75%</data>` nếu người dùng cần hiểu đây là mức đo trong khoảng.

### `<progress>`: tiến độ tác vụ

```html
<label for="tai-du-lieu">Đang tải bài học</label>
<progress id="tai-du-lieu" max="100" value="60">60%</progress>
```

`<progress>` thể hiện tiến trình, có vai trò khác `<data>`. Khi tiến độ thực sự thay đổi, chương trình nên cập nhật giá trị tiến trình thay vì chỉ ghi số dạng máy đọc.

## 9. Đừng nhầm phần tử `<data>` với thuộc tính `data-*`

Đây là một nhầm lẫn rất thường gặp khi học HTML và JavaScript.

`<data>` là **một phần tử HTML**:

```html
<p>
  Giá:
  <data value="125000">125.000 ₫</data>
</p>
```

`data-*` là **các thuộc tính dữ liệu tùy biến**, có thể đặt trên những phần tử HTML thích hợp và truy cập qua `dataset`:

```html
<button type="button"
        data-product-id="SP-HTML-01"
        data-action="them-gio">
  Thêm vào giỏ
</button>
```

```js
const nut = document.querySelector("button[data-product-id]");

console.log(nut.dataset.productId); // "SP-HTML-01"
console.log(nut.dataset.action);    // "them-gio"
```

Phân biệt các ý:

- `<data value="...">Nội dung</data>` nối **nội dung đang hiển thị** với một giá trị tương đương.
- `data-product-id="..."` là một thuộc tính tùy biến, thường phục vụ ứng dụng, và **không tự mang ngữ nghĩa như phần tử `<data>`**.
- `data-*` có thể xuất hiện trên `button`, `a`, `li` hoặc `data` nếu phù hợp. Tên có cùng chữ “data” không khiến hai cơ chế đồng nhất.
- Khi chọn giữa hai cách, hãy cân nhắc mình đang **mô tả nội dung** hay chỉ **lưu trạng thái hoặc định danh cho logic chương trình**.

Ví dụ có thể kết hợp:

```html
<li data-category="sach-hoc">
  <data value="SP-HTML-01">Sổ tay HTML</data>
</li>
```

Ở đây `data-category` hỗ trợ logic ứng dụng, còn phần tử `<data>` nối tên hiển thị với mã sản phẩm.

## 10. Trình duyệt xử lý `<data>` và DOM ra sao?

Trình duyệt phân tích HTML thành các phần tử trong DOM. Phần tử `<data>` được biểu diễn bằng giao diện DOM **`HTMLDataElement`**, có thuộc tính `value` phản ánh thuộc tính `value` trong markup.

```html
<p>
  Giá:
  <data id="gia-san-pham" value="125000">125.000 ₫</data>
</p>
```

```js
const gia = document.querySelector("#gia-san-pham");

console.log(gia.value);                         // "125000"
console.log(gia.getAttribute("value"));         // "125000"
console.log(gia.textContent);                   // "125.000 ₫"
console.log(typeof gia.value);                  // "string"
```

Điểm quan trọng:

- `gia.value` là **chuỗi**; trình duyệt không tự chuyển thành `number`.
- `gia.textContent` lấy văn bản đang nằm trong phần tử.
- Đổi `gia.value` sẽ thay đổi thuộc tính `value`, nhưng **không tự sửa văn bản hiển thị**.
- Đổi `gia.textContent` sẽ đổi văn bản, nhưng **không tự sửa `value`**.

### Hai dạng cần cập nhật cùng nhau

```js
const gia = document.querySelector("#gia-san-pham");

// Giả sử giá hợp lệ từ nguồn dữ liệu tin cậy là 150000 VND.
gia.value = "150000";
gia.textContent = "150.000 ₫";
```

Nếu chỉ sửa một phía, người dùng nhìn một giá nhưng chương trình đọc một giá khác. Cách an toàn hơn trong ứng dụng thực tế là tạo **cả hai dạng từ cùng một nguồn dữ liệu**, kèm đơn vị đã biết.

### Ví dụ định dạng từ số chuẩn hóa

Giả sử nguồn dữ liệu của ứng dụng đã thống nhất giá là **số nguyên VND**, có thể dùng JavaScript để hỗ trợ hiển thị:

```html
<p>
  Giá:
  <data id="gia-vi-du" value="125000">125.000 ₫</data>
</p>
```

```js
const gia = document.querySelector("#gia-vi-du");
const giaSo = Number(gia.value);

if (Number.isFinite(giaSo) && giaSo >= 0) {
  const dinhDang = new Intl.NumberFormat("vi-VN", {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 0
  });

  gia.textContent = dinhDang.format(giaSo);
}
```

Ví dụ dùng `Intl.NumberFormat` để hiển thị tiền theo quy tắc ngôn ngữ/vùng của trình duyệt. Ký hiệu và dấu cách có thể khác đôi chút giữa môi trường thực thi. Vì HTML gốc đã có “125.000 ₫”, nội dung **vẫn có nghĩa nếu JavaScript không chạy**.

**Đừng tự động chuyển tất cả giá trị của `<data>` thành số.** Giá trị cũng có thể là mã hàng như `SP-HTML-01`, mã ISBN hoặc khóa định danh có số 0 ở đầu; việc ép kiểu số có thể phá hỏng ý nghĩa của chúng.

## 11. `<data>` có tự gửi giá trị khi gửi biểu mẫu không?

**Không.** `<data>` không phải phần tử điều khiển biểu mẫu và không có cơ chế tự gửi `value` cùng biểu mẫu.

Ví dụ:

```html
<form action="/dat-hang" method="post">
  <p>
    Sản phẩm:
    <data value="SP-HTML-01">Sổ tay HTML</data>
  </p>

  <button type="submit">Đặt hàng</button>
</form>
```

Khi gửi biểu mẫu trên, trình duyệt **không tự thêm** trường `SP-HTML-01` vào dữ liệu gửi đi chỉ vì nó nằm trong `<data>`. Nếu biểu mẫu thực sự cần gửi mã sản phẩm, phải có điều khiển phù hợp với `name`:

```html
<form action="/dat-hang" method="post">
  <p>
    Sản phẩm:
    <data value="SP-HTML-01">Sổ tay HTML</data>
  </p>

  <input type="hidden" name="productId" value="SP-HTML-01">
  <button type="submit">Đặt hàng</button>
</form>
```

Ở ví dụ thứ hai, `input type="hidden"` mới là trường được gửi với tên `productId`. Giá trị này vẫn có thể bị người dùng thay đổi trên máy khách, nên máy chủ phải **xác thực mã sản phẩm, quyền đặt hàng và giá hiện hành**. Trong ứng dụng thật, mã hiển thị và mã gửi nên cùng được tạo từ một nguồn dữ liệu để tránh sai lệch.

### Không biến phần tử `<data>` thành điều khiển tương tác

```html
<!-- data không tự trở thành nút vì có id và value -->
<data id="san-pham" value="SP-HTML-01">Sổ tay HTML</data>

<!-- Khi cần mở chi tiết, dùng liên kết thực -->
<a href="/san-pham/sp-html-01">
  <data value="SP-HTML-01">Sổ tay HTML</data>
</a>
```

Liên kết ở ví dụ thứ hai hoạt động bằng `href` ngay cả khi JavaScript tắt. Dùng `<button>` nếu mục tiêu là kích hoạt hành động thay vì điều hướng.

## 12. Kết hợp `<data>` với microdata khi cần

Bản thân `<data>` chỉ cung cấp **nội dung và dạng biểu diễn máy đọc của nội dung**. Nó không nói rõ giá trị là `price`, `stock` hoặc `rating` theo một bộ từ vựng có cấu trúc.

Khi cần mô tả thực thể và thuộc tính, có thể kết hợp với **microdata** như `itemscope`, `itemtype` và `itemprop`:

```html
<article itemscope itemtype="https://schema.org/Product">
  <h2 itemprop="name">Sổ tay HTML</h2>

  <div itemprop="offers"
       itemscope
       itemtype="https://schema.org/Offer">
    <p>
      Giá bán:
      <data itemprop="price" value="125000">125.000 ₫</data>
    </p>
    <meta itemprop="priceCurrency" content="VND">
  </div>
</article>
```

Ở đây:

1. `itemscope` tạo một item `Product` và item con `Offer`.
2. `itemprop="price"` cho biết `<data>` chứa **giá** của `Offer`.
3. `value="125000"` là dạng biểu diễn giá cho máy.
4. `priceCurrency` cung cấp đơn vị tiền tệ `VND`.
5. Người đọc vẫn nhìn thấy tên sản phẩm và giá bình thường.

Không nhất thiết phải dùng microdata mỗi lần dùng `<data>`. Nếu mục tiêu chỉ là gắn mã với nhãn hoặc số với cách trình bày dễ hiểu trong HTML, `<data>` đã đủ theo nhu cầu đó. Việc một công cụ tìm kiếm hiển thị thông tin đặc biệt còn phụ thuộc nhiều điều kiện khác, không được bảo đảm chỉ bằng việc thêm hai thẻ.

## 13. Khả năng tiếp cận và tính nhất quán dữ liệu

`<data>` không tự biến văn bản thành nội dung có thể đọc bằng tiếng nói theo cách đặc biệt. Trong nhiều môi trường, công nghệ hỗ trợ chủ yếu trình bày **văn bản hiển thị và ngữ nghĩa xung quanh**; đừng mặc định rằng mọi trình đọc màn hình sẽ đọc giá trị `value` cho người dùng.

Vì vậy:

- Viết văn bản **đủ hiểu nếu chỉ đọc phần hiển thị**.
- Giữ đơn vị, chú thích và tên trường gần giá trị có liên quan.
- Dùng `<label>` cho trường nhập, `<th>` cho tiêu đề bảng, `<time>` cho ngày giờ, `alt` cho hình ảnh khi phù hợp; `<data>` không thay thế các yếu tố đó.
- Cung cấp hành động bằng `<a>` hoặc `<button>` có ý nghĩa thay vì gắn sự kiện lên `<data>`.
- Duy trì một nguồn dữ liệu đáng tin cậy để tạo đồng thời `value` và văn bản.

Một ví dụ dễ hiểu:

```html
<p>
  Điểm thưởng hiện có:
  <data value="1200">1.200 điểm</data>
</p>
```

Nếu trình đọc màn hình chỉ đọc câu “Điểm thưởng hiện có: 1.200 điểm”, người dùng vẫn hiểu chính xác thông tin. Giá trị `1200` bổ sung khả năng cho chương trình mà không phải điều kiện bắt buộc để người đọc hiểu.

### Trường hợp tài nguyên tải chậm

Văn bản trong `<data>` tồn tại trong HTML nguồn và được trình duyệt đưa vào DOM khi phân tích tài liệu. Nó không cần CSS, hình ảnh hay JavaScript để xuất hiện. Tuy nhiên, **nếu chính HTML được sinh động hoàn toàn bằng JavaScript**, nội dung sẽ vẫn phụ thuộc script; muốn có khả năng phục hồi tốt, nên để thông tin cốt lõi có mặt ngay trong HTML trả về khi kiến trúc cho phép.

## 14. Ví dụ hoàn chỉnh: danh sách sản phẩm có bảng dễ tiếp cận

Ví dụ sau tổng hợp `<data>`, cấu trúc bảng, liên kết và ngày tháng để mỗi loại dữ liệu được đánh dấu bằng phần tử thích hợp.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh sách tài liệu học HTML</title>
</head>
<body>
  <main>
    <h1>Tài liệu học HTML</h1>

    <table>
      <caption>
        Giá tham khảo của các tài liệu học tập
      </caption>

      <thead>
        <tr>
          <th scope="col">Tài liệu</th>
          <th scope="col">Giá (VND)</th>
          <th scope="col">Ngày cập nhật</th>
        </tr>
      </thead>

      <tbody>
        <tr>
          <th scope="row">
            <a href="/san-pham/sp-html-01">
              <data value="SP-HTML-01">Sổ tay HTML cơ bản</data>
            </a>
          </th>
          <td>
            <data value="125000">125.000 ₫</data>
          </td>
          <td>
            <time datetime="2026-12-15">15/12/2026</time>
          </td>
        </tr>

        <tr>
          <th scope="row">
            <a href="/san-pham/sp-html-02">
              <data value="SP-HTML-02">Thẻ ghi nhớ HTML</data>
            </a>
          </th>
          <td>
            <data value="89000">89.000 ₫</data>
          </td>
          <td>
            <time datetime="2026-12-16">16/12/2026</time>
          </td>
        </tr>
      </tbody>
    </table>

    <p>
      Giá có thể thay đổi. Vui lòng xem trang chi tiết sản phẩm
      để biết giá hiện hành.
    </p>
  </main>
</body>
</html>
```

Nhận xét:

1. `<caption>` giải thích mục đích của bảng.
2. `<th scope="col">` định danh tiêu đề cột; `<th scope="row">` gắn tên tài liệu với dòng.
3. `<data>` chứa mã hàng hoặc giá ở dạng thuận tiện cho chương trình.
4. `<time>` cung cấp ngày theo cách phù hợp với HTML.
5. Liên kết có `href` hoạt động khi script không chạy.
6. Không cần CSS để hiểu thứ tự và cấu trúc thông tin.
7. Giá ví dụ chỉ mang tính minh họa; trên hệ thống thật, dữ liệu hiển thị, giá trị `value` và giá máy chủ phải được đồng bộ.

## 15. Các lỗi thường gặp

### Lỗi 1: Quên `value`

```html
<!-- Thiếu dữ liệu máy đọc -->
<p>Giá: <data>125.000 ₫</data></p>

<!-- Đúng -->
<p>Giá: <data value="125000">125.000 ₫</data></p>
```

### Lỗi 2: Dùng giá trị máy đọc không tương ứng với nội dung

```html
<!-- Sai: người dùng thấy 125.000 ₫ nhưng value lại là 99000 -->
<data value="99000">125.000 ₫</data>

<!-- Đúng trong cùng đơn vị VND -->
<data value="125000">125.000 ₫</data>
```

### Lỗi 3: Cho rằng `value` tự biến thành số

```js
const gia = document.querySelector("data");

// gia.value là chuỗi, ngay cả khi chỉ có chữ số.
const chuoi = gia.value;

// Chỉ chuyển thành số khi quy ước dữ liệu cho phép.
const so = Number(chuoi);
```

Không dùng `Number()` với mã SKU hay định danh có thể chứa chữ cái, dấu gạch nối hoặc số 0 đầu.

### Lỗi 4: Dùng `<data>` thay `<time>` cho ngày

```html
<!-- Chưa tận dụng phần tử chuyên biệt về ngày -->
<data value="2026-12-20">20/12/2026</data>

<!-- Phù hợp hơn -->
<time datetime="2026-12-20">20/12/2026</time>
```

### Lỗi 5: Tưởng `<data>` tự gửi dữ liệu trong `<form>`

```html
<form action="/luu" method="post">
  <data value="SP-HTML-01">Sổ tay HTML</data>
  <button type="submit">Lưu</button>
</form>
```

Nếu form cần gửi mã hàng, phải có **một điều khiển biểu mẫu có `name`** hoặc một cơ chế gửi dữ liệu khác được thiết kế rõ ràng.

### Lỗi 6: Nhầm `<data>` với `data-*`

```html
<!-- Phần tử data mô tả nội dung -->
<data value="42">bốn mươi hai</data>

<!-- Thuộc tính data-* dùng lưu dữ liệu tùy biến -->
<p data-count="42">bốn mươi hai</p>
```

Hai cách viết có mục đích khác nhau. Chọn theo ý nghĩa dữ liệu thay vì dựa vào việc chúng cùng có chữ “data”.

### Lỗi 7: Đưa dữ liệu máy đọc vào nội dung mà người đọc không hiểu

```html
<!-- Khó hiểu vì nội dung người dùng thấy không có nhãn -->
<p><data value="1500">1,5</data></p>

<!-- Rõ nghĩa hơn nếu quy ước value tính bằng gam -->
<p>Khối lượng (gam): <data value="1500">1,5 kg</data></p>
```

Văn bản hiển thị và ngữ cảnh xung quanh vẫn phải giúp người dùng hiểu đầy đủ thông tin.

## 16. Thực hành: gắn giá trị máy đọc vào bảng tài liệu

**Bối cảnh:** Trang danh sách tài liệu học HTML đang hiển thị tên sản phẩm, giá và ngày cập nhật. Hệ thống dùng mã sản phẩm cố định và giá nguyên theo VND, nhưng bảng hiện chỉ có văn bản:

```html
<table>
  <caption>Giá tài liệu học HTML</caption>
  <thead>
    <tr>
      <th scope="col">Tài liệu</th>
      <th scope="col">Giá (VND)</th>
      <th scope="col">Ngày cập nhật</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Sổ tay HTML</th>
      <td>125.000 ₫</td>
      <td>15/12/2026</td>
    </tr>
    <tr>
      <th scope="row">Thẻ ghi nhớ HTML</th>
      <td>89.000 ₫</td>
      <td>16/12/2026</td>
    </tr>
  </tbody>
</table>
```

**Dữ liệu cần giữ nguyên:**

| Tên hiển thị | Mã sản phẩm | Giá (VND) | Ngày cập nhật theo ISO |
| --- | --- | ---: | --- |
| Sổ tay HTML | `SP-HTML-01` | `125000` | `2026-12-15` |
| Thẻ ghi nhớ HTML | `SP-HTML-02` | `89000` | `2026-12-16` |

**Yêu cầu:**

1. Bọc tên mỗi sản phẩm bằng `<data>` với `value` là mã sản phẩm tương ứng.
2. Bọc giá hiển thị bằng `<data>` với `value` là chuỗi số nguyên theo VND.
3. Dùng phần tử chuyên biệt phù hợp cho hai ngày cập nhật.
4. Không sửa tên sản phẩm, giá hiển thị, ngày hiển thị hoặc cấu trúc truy cập của bảng.
5. Giải thích tại sao chỉ dùng `data-price="..."` trên mỗi ô bảng không hoàn toàn mang cùng ý nghĩa với `<data value="...">…</data>`.

<details>
<summary>Đáp án tự đối chiếu</summary>

```html
<table>
  <caption>Giá tài liệu học HTML</caption>
  <thead>
    <tr>
      <th scope="col">Tài liệu</th>
      <th scope="col">Giá (VND)</th>
      <th scope="col">Ngày cập nhật</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">
        <data value="SP-HTML-01">Sổ tay HTML</data>
      </th>
      <td><data value="125000">125.000 ₫</data></td>
      <td><time datetime="2026-12-15">15/12/2026</time></td>
    </tr>
    <tr>
      <th scope="row">
        <data value="SP-HTML-02">Thẻ ghi nhớ HTML</data>
      </th>
      <td><data value="89000">89.000 ₫</data></td>
      <td><time datetime="2026-12-16">16/12/2026</time></td>
    </tr>
  </tbody>
</table>
```

**Tự kiểm tra:**

- `SP-HTML-01` và `SP-HTML-02` là giá trị máy đọc gắn với tên sản phẩm tương ứng.
- `125000` và `89000` là chuỗi số đã chuẩn hóa, còn văn bản hiển thị vẫn có dấu phân cách và ký hiệu tiền.
- `<time datetime="...">` dùng cho ngày vì thời gian có phần tử HTML chuyên biệt.
- `<caption>` và `<th scope>` được giữ nguyên để bảng có tên và mối quan hệ tiêu đề với dữ liệu.
- `data-price` chỉ là thuộc tính dữ liệu tùy biến để mã ứng dụng dùng; nó không tự biểu đạt cùng ngữ nghĩa của phần tử `<data>`.

</details>

## 17. Kiểm tra trong DevTools

Để kiểm tra một trang đã tạo:

1. Mở DevTools, chọn phần tử `<data>` trong mục Elements.
2. Xác nhận có thuộc tính `value` và giá trị phù hợp với văn bản.
3. Mở Console, tìm phần tử bằng selector và đọc `value`, `textContent`.
4. Nếu ứng dụng có mã cập nhật dữ liệu, thử thao tác và xem **cả hai dạng** có thay đổi nhất quán không.
5. Kiểm tra khi tắt CSS hoặc khi JavaScript không chạy: văn bản chính và các liên kết có còn sử dụng được không?
6. Với bảng, kiểm tra tiêu đề hàng/cột và thứ tự đọc trong trình đọc màn hình khi có điều kiện.

Ví dụ kiểm tra nhanh:

```js
const cacGia = document.querySelectorAll("td data[value]");

for (const muc of cacGia) {
  console.log({
    giaTriMayDoc: muc.value,
    noiDungHienThi: muc.textContent.trim()
  });
}
```

Selector `td data[value]` chỉ chọn các phần tử `<data>` có `value` nằm trong ô `<td>`, không tự phân biệt chúng là giá tiền hay số liệu khác. Với trang phức tạp, dùng lớp hoặc thuộc tính chọn phù hợp để xác định chính xác mục tiêu.

## 18. Ghi nhớ

- `<data>` liên kết **nội dung người dùng nhìn thấy** với **giá trị tương đương ở dạng máy đọc** qua thuộc tính bắt buộc `value`.
- `value` là **chuỗi**, không tự được hiểu là số, tiền, ngày giờ, đơn vị đo hoặc định danh theo một bộ từ vựng.
- Dùng `<time>` khi nội dung biểu diễn ngày/giờ hoặc khoảng thời gian; dùng `<output>` cho kết quả tính toán, `<meter>` cho mức đo và `<progress>` cho tiến độ tác vụ.
- Phần tử `<data>` khác hoàn toàn với các thuộc tính `data-*` phục vụ dữ liệu tùy biến.
- `<data>` không tự gửi dữ liệu khi gửi biểu mẫu và không phải cơ chế xác thực dữ liệu hay bảo mật.
- Trong DOM, `HTMLDataElement.value` phản ánh thuộc tính `value`, còn `textContent` chứa văn bản; ứng dụng phải giữ hai dạng nhất quán.
- Nội dung HTML nên dễ hiểu **ngay cả khi không có CSS/JavaScript**. `<data>` bổ sung ý nghĩa cho máy mà vẫn giữ văn bản dễ đọc và cấu trúc HTML dễ tiếp cận.

**Tài liệu tham khảo:** [HTML Living Standard – The `data` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-data-element), [MDN – HTML `<data>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/data), [HTML Living Standard – The `time` element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-time-element).
