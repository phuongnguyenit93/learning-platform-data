# Trình bày bảng dữ liệu có tiêu đề hàng cột rõ ràng

Một trang đào tạo cần công bố số lượt hoàn thành bài học HTML theo quý. Người đọc muốn trả lời nhanh: **Bài “Biểu mẫu” có bao nhiêu lượt hoàn thành ở Quý II?**; **Tổng số lượt hoàn thành hai quý là bao nhiêu?**; **Số liệu nào là tổng, số liệu nào thuộc từng bài?**

Nếu bảng chỉ có các ô `<td>` và dùng chữ đậm để giả làm tiêu đề, người dùng nhìn màn hình lớn có thể hiểu bằng mắt, nhưng trình đọc màn hình và các công cụ phân tích dữ liệu **không được cung cấp quan hệ tiêu đề–giá trị một cách rõ ràng**. Khi zoom lớn, mở trên điện thoại, tắt CSS hoặc in ra giấy, quan hệ ấy càng dễ bị mất.

Trong HTML, một **bảng dữ liệu** không chỉ là các hàng và ô được kẻ viền. Nó là cấu trúc ngữ nghĩa gồm:

- `<table>` chứa bảng dữ liệu thực sự có quan hệ hai chiều theo hàng/cột.
- `<caption>` đặt tên và ngữ cảnh cho toàn bộ bảng.
- `<tr>` đại diện cho một hàng trong mô hình bảng.
- `<th>` là ô **tiêu đề**, dùng chỉ hàng, cột hoặc nhóm.
- `<td>` là ô **dữ liệu**.
- `<thead>`, `<tbody>`, `<tfoot>` nhóm phần tiêu đề, thân và tổng kết.
- `scope` gắn rõ phạm vi của ô tiêu đề trong những trường hợp thông thường.
- `id` và `headers` giúp liên kết các ô với nhiều tiêu đề khi bảng phức tạp.
- CSS xử lý cách nhìn; JavaScript có thể thêm sắp xếp/lọc, **không thay thế quan hệ ngữ nghĩa HTML**.

Ví dụ tối thiểu:

```html
<table>
  <caption>Lượt hoàn thành bài học HTML, Quý II năm 2026</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Lượt hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Biểu mẫu</th>
      <td>31</td>
    </tr>
  </tbody>
</table>
```

Bài này thuộc chương **Mẫu trang và thực hành** trong mô-đun **WEB_HTML**. Mục tiêu không chỉ thuộc cú pháp bảng, mà còn hoàn thành một trang báo cáo **đọc được khi JavaScript chậm/lỗi, CSS chưa tải, thiết bị có màn hình hẹp hoặc người dùng cần công nghệ hỗ trợ**.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Quyết định lúc nào dữ liệu nên dùng `<table>` và lúc nào nên dùng danh sách, đoạn văn hoặc layout CSS.
2. Phân biệt ô tiêu đề `<th>` với ô dữ liệu `<td>`, tránh sử dụng chữ đậm/màu sắc thay thế ngữ nghĩa.
3. Viết `<caption>` mô tả rõ chủ đề, đơn vị, thời kỳ hoặc phạm vi của bảng.
4. Tổ chức bảng với `<thead>`, `<tbody>` và `<tfoot>` một cách hợp lý.
5. Dùng `scope="col"` cho tiêu đề cột, `scope="row"` cho tiêu đề hàng.
6. Nhận biết “ô góc” trống hoặc có nhãn và cách tránh tạo tiêu đề mơ hồ.
7. Thiết kế bảng có `rowspan` và `colspan` mà **các ô vẫn tương ứng đúng số cột**.
8. Hiểu khi nào cần `scope="colgroup"`/`"rowgroup"` với nhóm được xác định thật.
9. Dùng `id` và `headers` cho bảng có nhiều tầng hoặc các liên kết tiêu đề không đều.
10. Biết lúc nào cần **chia một bảng phức tạp thành các bảng đơn giản hơn**.
11. Căn phải số, định dạng đơn vị/số liệu nhất quán và trình bày giá trị thiếu mà không đánh lừa người đọc.
12. Tạo bảng có thể cuộn ngang trên màn hình hẹp nhưng vẫn giữ tên hàng/cột và thao tác bàn phím.
13. Chuẩn bị cách in không cắt mất cột hoặc mất tiêu đề.
14. Thêm sắp xếp bằng **nút thật**, trạng thái `aria-sort` và thông báo rõ, giữ bảng tĩnh hoạt động khi JS lỗi.
15. Tự kiểm tra quan hệ header–data bằng DevTools, trình đọc màn hình nếu có, zoom, bàn phím và không dùng CSS.
16. Hoàn thành một dự án bảng dữ liệu từ đề bài, đối chiếu số liệu và tự kiểm tra bằng đáp án.

## 2. Bài toán xuyên suốt: báo cáo số lượt hoàn thành bài học

Giả sử thư viện WEB_HTML muốn xuất bản báo cáo sau:

| Bài học | Quý I | Quý II | Cộng hai quý |
| --- | ---: | ---: | ---: |
| Cấu trúc tài liệu | 42 | 50 | 92 |
| Liên kết và điều hướng | 30 | 38 | 68 |
| Biểu mẫu HTML | 24 | 31 | 55 |
| **Tổng** | **96** | **119** | **215** |

**Tất cả số liệu trong bảng này là dữ kiện giả định dành cho thực hành, không phải thống kê của một sản phẩm thực.** Đơn vị là **lượt hoàn thành bài học**, không phải số người học duy nhất: một người có thể hoàn thành nhiều bài nên không thể suy trực tiếp ra số người.

Phép kiểm tra:

```text
Cấu trúc tài liệu:       42 + 50 = 92
Liên kết và điều hướng:  30 + 38 = 68
Biểu mẫu HTML:           24 + 31 = 55

Tổng Quý I:              42 + 30 + 24 = 96
Tổng Quý II:             50 + 38 + 31 = 119
Tổng hai quý:            92 + 68 + 55 = 215
Kiểm tra chéo:           96 + 119 = 215
```

Báo cáo khi chuyển thành HTML cần bảo toàn cả **giá trị** lẫn **cách đọc đúng ô**:

- Dòng “Biểu mẫu HTML” có Quý II bằng **31 lượt**.
- Dòng “Tổng” không phải bài học thứ tư.
- “Quý I”, “Quý II” là tiêu đề **cột**.
- Tên từng bài học là tiêu đề **hàng**.
- `215` là tổng tất cả lượt trong hai quý, không phải tổng số người học.

Dùng cùng bộ số liệu xuyên suốt ví dụ giúp người học kiểm tra được các tổng, thay vì phải đoán dữ kiện.

## 3. Khi nào dùng bảng dữ liệu, khi nào không?

**Dùng bảng dữ liệu** khi người đọc cần đối chiếu các bản ghi theo **nhiều thuộc tính/cột**, đặc biệt khi quan hệ giữa hàng và cột có ý nghĩa.

Phù hợp:

- Báo cáo lượt hoàn thành bài học theo quý.
- Danh sách khóa học gồm tên, cấp độ, thời lượng, trạng thái.
- Lịch mở lớp có ngày, giờ, địa điểm, số chỗ.
- Bảng so sánh yêu cầu của ba phiên bản một tài liệu.
- Kết quả xét nghiệm, số liệu tài chính hoặc thống kê nếu có cấu trúc hàng/cột rõ.

**Không nên dùng bảng chỉ để bố trí giao diện**:

```html
<!-- Sai mục đích: dùng bảng để đặt logo cạnh menu -->
<table>
  <tr>
    <td><img src="logo.svg" alt="Thư viện HTML"></td>
    <td><nav>...</nav></td>
  </tr>
</table>
```

Thay bằng ngữ nghĩa thích hợp:

```html
<header class="site-header">
  <a href="/" aria-label="Thư viện HTML – trang chủ">
    <img src="logo.svg" alt="">
  </a>
  <nav aria-label="Điều hướng chính">
    <a href="/tai-lieu">Tài liệu</a>
  </nav>
</header>
```

CSS Grid/Flexbox có thể đặt logo và menu thành hai cột mà không biến chúng thành một “bảng dữ liệu” giả.

### Không phải mọi thông tin dạng lặp đều cần bảng

Một danh sách ba link:

```html
<ul>
  <li><a href="/bai-hoc/cau-truc">Cấu trúc tài liệu</a></li>
  <li><a href="/bai-hoc/lien-ket">Liên kết HTML</a></li>
  <li><a href="/bai-hoc/bieu-mau">Biểu mẫu HTML</a></li>
</ul>
```

dễ hiểu hơn bảng chỉ có một cột khi người dùng cần **chọn bài**, không cần đối chiếu thuộc tính.

**Tiêu chí chọn:** nếu bỏ sự giao nhau giữa tiêu đề hàng và tiêu đề cột mà thông tin vẫn rõ, hãy cân nhắc cấu trúc đơn giản hơn.

## 4. Mô hình lưới: hàng, cột và ô không phải chỉ là đường kẻ

Một bảng HTML được hình thành từ các hàng `<tr>`. Mỗi hàng chứa các ô `<th>` hoặc `<td>`, và browser xây một **mô hình ô theo các vị trí hàng–cột**.

Ví dụ:

```text
                Cột 1                Cột 2           Cột 3
Hàng 1     [Bài học]             [Quý I]         [Quý II]
Hàng 2     [Cấu trúc tài liệu]   [42]            [50]
Hàng 3     [Liên kết]            [30]            [38]
Hàng 4     [Biểu mẫu]            [24]            [31]
```

**Mỗi ô số** được người đọc hiểu khi biết **hai điều**: hàng thuộc bài nào và cột thuộc quý nào.

Ví dụ `31` có nghĩa đầy đủ:

```text
Bài học = Biểu mẫu HTML
Thời kỳ = Quý II
Đơn vị  = lượt hoàn thành
Giá trị = 31
```

Nếu CSS kẻ bảng đẹp nhưng DOM chỉ chứa các `td` liên tiếp, thông tin “31 là của Biểu mẫu HTML ở Quý II” không được thể hiện bằng quan hệ tiêu đề một cách rõ ràng.

### Mô hình bảng không phụ thuộc vào CSS

`display: grid` hay `border-collapse` không làm xuất hiện quan hệ `th`–`td`. Ngược lại, bảng HTML viết đúng vẫn có ngữ nghĩa khi stylesheet tải chậm hoặc người dùng thay CSS.

## 5. Mẫu sai: toàn `td`, tiêu đề chỉ được làm đậm

Một mẫu thường gặp:

```html
<table>
  <tr>
    <td><b>Bài học</b></td>
    <td><b>Quý I</b></td>
    <td><b>Quý II</b></td>
  </tr>
  <tr>
    <td><b>Biểu mẫu HTML</b></td>
    <td>24</td>
    <td>31</td>
  </tr>
</table>
```

Khi CSS mặc định làm chữ đậm và kẻ viền, bảng trông như có tiêu đề. Nhưng:

- `b` biểu thị chú ý kiểu trình bày hoặc ý nghĩa ngôn ngữ theo ngữ cảnh; nó **không biến `td` thành ô header**.
- Không có `caption` nên bảng thiếu tên/ngữ cảnh.
- Không khai báo rõ đâu là **cột tiêu đề**, đâu là **hàng tiêu đề**.
- Người dùng trình đọc màn hình có thể khó biết số `31` thuộc bài/quý nào.
- Các công cụ trích xuất dữ liệu có thể không nhận ra cột heading.

Cách sửa **không phải** thêm `role="columnheader"` vào mọi `td`. Khi có phần tử HTML gốc `th`, nên dùng nó trước để nhận ngữ nghĩa chuẩn.

## 6. `<table>`, `<tr>`, `<th>` và `<td>` làm việc cùng nhau

Ví dụ sửa:

```html
<table>
  <caption>Lượt hoàn thành bài học HTML, năm 2026</caption>
  <tr>
    <th scope="col">Bài học</th>
    <th scope="col">Quý I</th>
    <th scope="col">Quý II</th>
  </tr>
  <tr>
    <th scope="row">Biểu mẫu HTML</th>
    <td>24</td>
    <td>31</td>
  </tr>
</table>
```

Ý nghĩa từng phần:

| Phần tử | Vai trò |
| --- | --- |
| `table` | Tập dữ liệu có quan hệ lưới |
| `caption` | Tiêu đề/nhận diện bảng |
| `tr` | Một hàng |
| `th` | Ô tiêu đề cho hàng, cột hoặc nhóm |
| `td` | Ô mang giá trị dữ liệu |
| `scope` | Xác định phạm vi ô tiêu đề hướng tới |

### Đừng nhầm phần tử `<th>` với thẻ tiêu đề `<h1>`–`<h6>`

`th` là **table header cell**, không phải heading cấp tài liệu.

- `<h2>`: phân chia các mục trong nội dung trang.
- `<th>`: nhãn hàng/cột trong mô hình bảng.

Một trang có thể dùng `h2` để mở mục “Báo cáo theo quý”, rồi bên trong có `table` với các `th`. Không dùng `h2` đặt trong ô chỉ để giả lập cấu trúc header cell.

## 7. `<caption>`: đặt tên bảng trước khi đi vào ô

Ví dụ:

```html
<table>
  <caption>
    Lượt hoàn thành các bài học HTML theo quý, năm 2026
  </caption>
  <!-- ...các hàng... -->
</table>
```

`caption` giúp người dùng biết **bảng này nói về điều gì** trước khi đọc hàng/cột. Trong nhiều tình huống trình đọc màn hình có thể thông báo caption khi người dùng chuyển tới bảng.

Một caption hữu ích thường có:

- **Chủ đề:** lượt hoàn thành bài học HTML.
- **Phạm vi:** ba bài học của báo cáo.
- **Thời kỳ:** Quý I và Quý II năm 2026.
- **Đơn vị:** lượt, %, VNĐ, giờ hoặc người nếu đơn vị có thể nhầm.

**Caption không cần nhồi tất cả thành một câu dài.** Có thể đưa một số thông tin vào mô tả ngay trước/sau bảng và liên kết bằng `aria-describedby` khi cần.

### `caption` phải nằm đúng vị trí

`caption` (nếu có) phải là **phần tử con đầu tiên** của `table`, trước `colgroup`, `thead`, `tbody` hoặc các hàng `tr`.

```html
<table>
  <caption>Báo cáo lượt hoàn thành, đơn vị: lượt</caption>
  <thead>...</thead>
  <tbody>...</tbody>
</table>
```

Không đặt `caption` sau khi đã có `thead` chỉ vì muốn trình bày nó ở cuối; hãy dùng CSS cho vị trí trình bày nếu thật sự cần.

### Không dùng `summary` cũ trên `table` làm cách chính

Thuộc tính HTML `summary` kiểu cũ của `table` đã lỗi thời. Thay bằng `caption` rõ ràng và đoạn mô tả ở gần bảng hoặc `aria-describedby` khi hướng dẫn cấu trúc phức tạp. Không xóa phần mô tả cần thiết chỉ để “tối giản mã”.

## 8. Phân chia phần đầu, thân và cuối: `thead`, `tbody`, `tfoot`

Bảng báo cáo thường có ba phần:

```html
<table>
  <caption>Lượt hoàn thành các bài HTML, Quý I–II 2026</caption>

  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Quý I</th>
      <th scope="col">Quý II</th>
      <th scope="col">Cộng hai quý</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Cấu trúc tài liệu</th>
      <td>42</td>
      <td>50</td>
      <td>92</td>
    </tr>
  </tbody>

  <tfoot>
    <tr>
      <th scope="row">Tổng</th>
      <td>96</td>
      <td>119</td>
      <td>215</td>
    </tr>
  </tfoot>
</table>
```

Ví dụ này **chỉ hiện một hàng trong thân** để minh họa cấu trúc; giá trị `96`, `119`, `215` thuộc **toàn bộ ba bài của bộ dữ liệu gốc** ở phần 2. **Không dùng bảng rút gọn này như một bảng hoàn chỉnh báo cáo một hàng**, vì tổng sẽ không khớp với hàng đang thấy. Phần sau cung cấp bản đầy đủ.

### Ngữ nghĩa của từng nhóm

- `thead`: nhóm hàng tiêu đề cột.
- `tbody`: các hàng dữ liệu thực tế; một bảng có thể có nhiều `tbody` khi chia nhóm hợp lý.
- `tfoot`: các hàng tổng hợp/chú thích dạng lưới, thường dùng cho tổng.

`thead` và `tfoot` không tự làm giá trị thành header. Trong `tfoot`, ô “Tổng” vẫn nên là `th scope="row"` nếu nó đặt tên cho hàng tổng.

### `tbody` có thể được parser chèn

HTML parser có thể tự tạo `tbody` trong DOM nếu source có `tr` trực tiếp trong `table`. Đó là hành vi chuẩn của parser, nhưng trong mã cần dễ bảo trì, **khai báo `tbody` rõ** giúp tách dữ liệu và thuận tiện khi thao tác DOM.

Đừng xem `tbody` mà DevTools hiển thị nhưng source không có là browser “tự thêm hàng dữ liệu”; nó chỉ bổ sung **phần tử nhóm** theo mô hình parsing.

## 9. `scope="col"`: ô tiêu đề dẫn tới cột nào?

Với bảng đơn giản:

```html
<thead>
  <tr>
    <th scope="col">Bài học</th>
    <th scope="col">Quý I</th>
    <th scope="col">Quý II</th>
    <th scope="col">Cộng hai quý</th>
  </tr>
</thead>
```

`scope="col"` nói rằng mỗi `th` mô tả **các ô thuộc cột tương ứng**. Như vậy, trong hàng “Biểu mẫu HTML”, ô `31` có thể được liên kết với tiêu đề cột “Quý II”.

Nếu không ghi `scope`, browser có thuật toán suy luận tiêu đề cho bảng đơn giản. Tuy nhiên, viết rõ `scope="col"` làm ý định dễ đọc và giảm mơ hồ khi bảng tăng độ phức tạp.

**`scope` không tạo tác dụng thị giác bắt buộc.** Nếu muốn căn giữa header hoặc đổi nền, dùng CSS. Ngữ nghĩa và style là hai lớp khác nhau.

## 10. `scope="row"`: tên bài học là tiêu đề của cả hàng

Trong `tbody`:

```html
<tr>
  <th scope="row">Biểu mẫu HTML</th>
  <td>24</td>
  <td>31</td>
  <td>55</td>
</tr>
```

`th scope="row"` nêu rằng “Biểu mẫu HTML” là nhãn cho **các ô dữ liệu cùng hàng**.

Khi duyệt tới ô `31`, quan hệ cần đọc là:

```text
Tên hàng: Biểu mẫu HTML
Tên cột:  Quý II
Giá trị:  31 lượt
```

**Không đặt tên bài ở `td` chỉ vì muốn nó có phông chữ bình thường.** Cấu trúc đúng là `th`, còn việc in đậm/căn trái được quyết định bằng CSS.

```css
tbody th[scope="row"] {
  text-align: left;
  font-weight: 600;
}
```

Nếu dòng “Tổng” là tổng cả ba bài, cũng có thể dùng `th scope="row"` làm nhãn cho hàng tổng.

## 11. Ô ở góc trên cùng: nhãn cần rõ, đừng để người đọc đoán

Bảng có hàng tiêu đề và cột tiêu đề thường có ô đầu góc trái.

Cách rõ ràng:

```html
<thead>
  <tr>
    <th scope="col">Bài học</th>
    <th scope="col">Quý I</th>
    <th scope="col">Quý II</th>
  </tr>
</thead>
```

Ô “Bài học” là tiêu đề cho cột đầu tiên, nơi chứa các header của hàng. Một số thiết kế phức tạp có ô góc thật sự trống; khi đó cần cân nhắc cách biểu diễn, tránh đặt một `<th>` không có tên rồi làm người dùng công nghệ hỗ trợ khó hiểu.

Nếu ô đầu chỉ là giao điểm của hai nhóm tiêu đề và không có nhãn có ý nghĩa, một ô trống được tổ chức đúng có thể phù hợp; nhưng **ưu tiên một nhãn giải thích được** nếu có thể, chẳng hạn “Bài học” hoặc “Khu vực”.

Đừng tự thêm “STT” ở góc nếu cột đầu thực ra chứa tên bài; nhãn sai làm dữ liệu khó hiểu hơn để trống.

## 12. Bộ dữ liệu nhất quán: kiểm tra tổng trước khi xuất bản

Bản báo cáo hoàn chỉnh gồm ba hàng:

```text
Bài                    Quý I    Quý II    Tổng
------------------------------------------------
Cấu trúc tài liệu       42        50       92
Liên kết và điều hướng  30        38       68
Biểu mẫu HTML           24        31       55
------------------------------------------------
Tổng                    96       119      215
```

Một quy trình kiểm số liệu đơn giản:

1. Xác định đơn vị “lượt hoàn thành”.
2. Tính tổng hàng từ hai quý.
3. Tính tổng cột từ ba bài.
4. Tính tổng chung theo cả hai cách.
5. Phân biệt **dữ liệu gốc** và **dữ liệu tổng hợp**.
6. Với trường thiếu, đặt quy tắc “không có dữ liệu” khác “giá trị bằng 0”.
7. Tránh tự ý làm tròn rồi cộng các số đã làm tròn nếu nghiệp vụ yêu cầu độ chính xác khác.

Mã HTML đúng ngữ nghĩa **không sửa phép cộng sai**. Trước khi nghĩ tới CSS và sắp xếp, phải xác minh nội dung.

## 13. Bảng hoàn chỉnh chỉ dùng HTML: bản nền tảng

Đây là phiên bản quan trọng nhất, hoạt động mà **không cần JavaScript**:

```html
<section aria-labelledby="report-title">
  <h2 id="report-title">Báo cáo lượt hoàn thành</h2>

  <p id="report-note">
    Dữ liệu minh họa cho ba bài học HTML.
    Đơn vị: lượt hoàn thành, không phải số người duy nhất.
  </p>

  <table aria-describedby="report-note">
    <caption>
      Lượt hoàn thành bài học HTML trong Quý I và II năm 2026
    </caption>
    <thead>
      <tr>
        <th scope="col">Bài học</th>
        <th scope="col">Quý I</th>
        <th scope="col">Quý II</th>
        <th scope="col">Cộng hai quý</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <th scope="row">Cấu trúc tài liệu</th>
        <td>42</td>
        <td>50</td>
        <td>92</td>
      </tr>
      <tr>
        <th scope="row">Liên kết và điều hướng</th>
        <td>30</td>
        <td>38</td>
        <td>68</td>
      </tr>
      <tr>
        <th scope="row">Biểu mẫu HTML</th>
        <td>24</td>
        <td>31</td>
        <td>55</td>
      </tr>
    </tbody>
    <tfoot>
      <tr>
        <th scope="row">Tổng</th>
        <td>96</td>
        <td>119</td>
        <td>215</td>
      </tr>
    </tfoot>
  </table>
</section>
```

### Vì sao kết hợp `h2` và `caption`?

- `h2` mở một **mục trong tài liệu**, có thể chứa biểu đồ, đoạn giải thích và nhiều bảng.
- `caption` **đặt tên riêng cho bảng**, giúp nhận diện đối tượng khi công nghệ hỗ trợ đi tới bảng.
- `aria-describedby="report-note"` liên kết một đoạn giải thích bổ sung, như đơn vị và lưu ý cách đếm.

Tránh lặp một đoạn văn dài y nguyên trong `h2`, `caption` và `aria-label`. Khi mỗi thành phần có nhiệm vụ riêng, người đọc ít bị nghe lặp.

### Thử tưởng tượng không có CSS

Ngay cả khi đường dẫn tới stylesheet bị lỗi, trình duyệt vẫn có cấu trúc hàng/cột và các liên hệ header rõ. Đó là lợi ích của **HTML trước, CSS sau**.

## 14. Lưu ý dữ liệu “0”, giá trị thiếu và ký hiệu “—”

Một bảng thực tế có thể có ba trạng thái khác nhau:

- **0:** đo được và không có lượt nào.
- **Không ghi nhận:** thiếu số liệu hoặc chưa có phép đo.
- **Không áp dụng:** phép đo không có nghĩa ở ô đó.

Không dùng dấu `-`/`—` rồi để người đọc tự hiểu:

```html
<p id="missing-note">
  “—” nghĩa là chưa có dữ liệu; 0 là số lượt đã ghi nhận bằng không.
</p>

<table aria-describedby="missing-note">
  <caption>Dữ liệu mẫu kiểm tra chất lượng</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Lượt hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Bài A</th>
      <td>0</td>
    </tr>
    <tr>
      <th scope="row">Bài B</th>
      <td>—</td>
    </tr>
  </tbody>
</table>
```

**Đừng cộng giá trị thiếu như 0 nếu nghiệp vụ không quy định như vậy.** Nếu bảng dùng phép cộng, cần ghi cách xử lý dữ liệu chưa có.

### Giá trị âm và tỷ lệ phần trăm

Một báo cáo tăng trưởng `-5%` là giá trị âm thật, không phải ký hiệu thiếu. Nếu các cột pha trộn số lượt, tỷ lệ phần trăm và số tiền, nên ghi **đơn vị ngay trong tiêu đề cột** hoặc mô tả rõ:

```html
<th scope="col">Tăng trưởng (%)</th>
<th scope="col">Doanh thu (triệu đồng)</th>
```

Tránh để “Quý II” là một cột vừa chứa lượt vừa chứa phần trăm theo từng dòng mà không chỉ ra đơn vị ở đâu.

## 15. Cách hiển thị số và thuật ngữ không gây hiểu lầm

Với số lớn, cách hiển thị theo ngôn ngữ có thể dùng ký hiệu tách nhóm:

```text
1.234 lượt (cách ghi thường gặp tại Việt Nam)
1,234 lượt (cách ghi thường gặp ở một số locale tiếng Anh)
```

Trong HTML, giá trị vẫn là **văn bản**; DOM không tự biết đơn vị hay kiểu số.

Một giải pháp phía JavaScript nếu cần định dạng đầu ra:

```js
const formatter = new Intl.NumberFormat("vi-VN", {
  maximumFractionDigits: 0
});

console.log(formatter.format(1234));
```

**Không nên sắp xếp số bằng chuỗi đã được format** nếu muốn thứ tự số học. Ví dụ `"100"` có thể đứng trước `"20"` theo kiểu so sánh chuỗi; hãy giữ số gốc trong dữ liệu hoặc thuộc tính `data-value` do ứng dụng kiểm soát.

### Đừng đặt đơn vị vào mọi ô nếu tiêu đề đã đủ

Nếu mọi ô thuộc một đơn vị “lượt”, caption/đoạn mô tả có thể nói rõ. Viết `42 lượt` ở từng ô cũng có thể được, nhưng bảng dài sẽ khó so sánh hơn. Chọn cách phù hợp với trình đọc màn hình và báo cáo thực tế, thử với người dùng nếu có thể.

### Bản địa hóa không chỉ là dấu phân tách số

Với ngày, `2026-03-01` và `01/03/2026` có thể cùng nói về một ngày nhưng trình bày cho đối tượng khác. Dữ liệu lưu ở dạng chuẩn hóa; hiển thị theo locale có ghi rõ ngày/tháng/năm khi mơ hồ.

## 16. `colspan` và `rowspan`: thay đổi mô hình ô, không chỉ kéo giãn hình

Hai thuộc tính:

- `colspan="N"`: một ô trải **N cột**.
- `rowspan="N"`: một ô trải **N hàng**.

Ví dụ một nhãn nhóm cột:

```html
<thead>
  <tr>
    <th rowspan="2" scope="col">Bài học</th>
    <th colspan="2" scope="colgroup">Năm 2026</th>
    <th rowspan="2" scope="col">Cộng</th>
  </tr>
  <tr>
    <th scope="col">Quý I</th>
    <th scope="col">Quý II</th>
  </tr>
</thead>
```

Các ô trong hàng thứ hai **không cần lặp “Bài học” và “Cộng”** vì hai header ấy đã trải qua hai hàng.

### Kiểm tra cấu trúc bằng ô lưới

```text
Hàng tiêu đề 1:
[Bài học ↕2] [Năm 2026 →2 cột] [Cộng ↕2]

Hàng tiêu đề 2:
               [Quý I] [Quý II]
```

Nếu bỏ `rowspan="2"` khỏi “Bài học” nhưng vẫn để hàng thứ hai chỉ có Quý I/II, browser có thể xếp các ô sang vị trí khác kỳ vọng. **Đừng đếm số phần tử `th` mỗi hàng và kết luận số cột của table khi có span**; phải tính diện tích ô chiếm dụng trong lưới.

### Không tạo span vì mục đích trang trí

`colspan` để gộp ô tiêu đề thật, không phải cách làm một dòng trống cho đẹp. Nếu giao diện chỉ muốn một thanh màu ngăn phần, dùng CSS hoặc một tiêu đề trong nội dung cạnh bảng.

## 17. `colgroup` và `scope="colgroup"`: nhóm cột có nghĩa

Khi một header bao phủ nhiều cột thật, có thể định nghĩa các nhóm cột:

```html
<table>
  <caption>Lượt hoàn thành theo quý, năm 2026</caption>

  <colgroup span="1"></colgroup>
  <colgroup span="2"></colgroup>
  <colgroup span="1"></colgroup>

  <thead>
    <tr>
      <th scope="col" rowspan="2">Bài học</th>
      <th scope="colgroup" colspan="2">Năm 2026</th>
      <th scope="col" rowspan="2">Cộng</th>
    </tr>
    <tr>
      <th scope="col">Quý I</th>
      <th scope="col">Quý II</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="row">Biểu mẫu HTML</th>
      <td>24</td>
      <td>31</td>
      <td>55</td>
    </tr>
  </tbody>
</table>
```

Ở đây:

- Cột bài học là một nhóm một cột.
- Quý I và Quý II thuộc **một nhóm hai cột**.
- Cột Cộng là một nhóm một cột.
- `scope="colgroup"` trên “Năm 2026” mô tả nhóm hai cột nằm bên dưới.

Đây là một ví dụ **bảng rút gọn một hàng** để học cấu trúc; không dùng nó thay báo cáo đầy đủ của ba bài trong phần 13.

### `colgroup` có ý nghĩa cấu trúc, không nhất thiết có nội dung hiển thị

`colgroup` không tạo một tiêu đề nhìn thấy. Muốn người đọc thấy “Năm 2026”, vẫn cần `th` trong `thead`. `colgroup` cung cấp **ranh giới nhóm cột** để header scope/format phù hợp.

Khi chỉ có một hàng tiêu đề đơn giản, không nhất thiết phải dùng `colgroup`. **Càng ít lớp không cần thiết, bảng càng dễ hiểu và kiểm thử.**

## 18. `rowgroup` với nhiều `tbody`: nhóm hàng đúng nghĩa

Bảng có thể chia thành các nhóm hàng, ví dụ theo khu vực học tập:

```html
<table>
  <caption>Lượt hoàn thành một số bài theo nhóm chủ đề</caption>

  <thead>
    <tr>
      <th scope="col">Nhóm</th>
      <th scope="col">Bài học</th>
      <th scope="col">Lượt</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Nền tảng</th>
      <th scope="row">Cấu trúc tài liệu</th>
      <td>42</td>
    </tr>
    <tr>
      <th scope="row">Liên kết</th>
      <td>30</td>
    </tr>
  </tbody>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Tương tác</th>
      <th scope="row">Biểu mẫu</th>
      <td>24</td>
    </tr>
    <tr>
      <th scope="row">Validation</th>
      <td>18</td>
    </tr>
  </tbody>
</table>
```

**Đây là bộ số liệu minh họa khác** dùng để giải thích `rowgroup`, không được cộng với báo cáo theo quý ở phần 2.

Mỗi `tbody` tạo ra một **row group**. `th scope="rowgroup" rowspan="2"` cho biết nhãn nhóm áp dụng cho hai hàng trong cùng `tbody`. Nếu hàng nhóm trải quá phạm vi nhóm thực, hoặc các hàng cùng nhóm lại nằm ở `tbody` khác, quan hệ có thể bị sai.

### Đừng tạo nhiều `tbody` chỉ để tô màu sọc

CSS có thể dùng `tbody tr:nth-child(even)` để phân biệt hàng mà không cần chia rowgroup. **Chỉ chia nhiều `tbody` nếu dữ liệu có nhóm hàng thật sự**.

## 19. `id` và `headers`: liên kết tường minh khi bảng có nhiều tầng

Khi một ô dữ liệu phụ thuộc nhiều tiêu đề không thể suy rõ chỉ bằng row/column scope, dùng **ID duy nhất** cho những `th` và `headers` trên ô `td`/`th` để chỉ ra các tiêu đề liên quan.

Ví dụ một bảng một dòng số liệu nhưng có **ba lớp ngữ cảnh**: nhóm năm, quý và bài học.

```html
<table>
  <caption>Lượt hoàn thành từng bài, hai quý đầu năm 2026</caption>
  <thead>
    <tr>
      <th id="col-lesson" rowspan="2" scope="col">Bài học</th>
      <th id="year-2026" colspan="2" scope="colgroup">Năm 2026</th>
    </tr>
    <tr>
      <th id="col-q1" scope="col">Quý I</th>
      <th id="col-q2" scope="col">Quý II</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th id="row-forms" scope="row">Biểu mẫu HTML</th>
      <td headers="year-2026 col-q1 row-forms">24</td>
      <td headers="year-2026 col-q2 row-forms">31</td>
    </tr>
  </tbody>
</table>
```

Trong bảng này, ô `31` được khai báo tường minh liên hệ tới:

- `year-2026` → Năm 2026;
- `col-q2` → Quý II;
- `row-forms` → Biểu mẫu HTML.

### Quy tắc quan trọng của `headers`

- Giá trị là **danh sách ID phân tách bằng khoảng trắng**, không phải CSS selector.
- ID phải trỏ tới **ô `th` trong cùng bảng** theo mô hình header association.
- Các ID phải duy nhất trong document.
- Thứ tự nhãn mà công nghệ hỗ trợ thông báo có thể khác giữa sản phẩm; không nên coi một bản đọc trong một trình đọc màn hình là hợp đồng tuyệt đối.
- Với bảng có mối quan hệ phức tạp, kiểm tra **toàn bộ ô dữ liệu** chứ không chỉ một ô mẫu.
- Không lạm dụng `headers` cho bảng hai chiều đơn giản nếu `scope` đã đủ.

### Giới hạn thực hành

HTML không tự kiểm tra nghiệp vụ rằng `headers="year-2026 col-q2 row-forms"` là **đúng ý nghĩa** của `31`. Browser có thể xác định các ID tồn tại, nhưng người viết phải bảo đảm chúng trỏ đúng tới header thực tế. Một ID copy nhầm là lỗi dữ liệu–ngữ nghĩa.

**Ưu tiên làm bảng đơn giản trước.** Khi thực sự cần nhiều tầng, xây một sơ đồ lưới và danh sách quan hệ header trước khi viết hàng trăm `headers`.

## 20. Khi nào nên chia bảng lớn thành các bảng nhỏ?

Một bảng có 16 cột, tiêu đề 4 tầng, nhiều ô `rowspan` và `colspan` có thể khó hiểu với **tất cả** người đọc, không chỉ người dùng trình đọc màn hình.

Trước khi thêm `headers` cho hàng trăm ô, hãy hỏi:

- Có thể chia theo **năm**, **nhóm bài học** hoặc **khu vực** thành các bảng độc lập không?
- Người dùng có cần so sánh tất cả nhóm **trong cùng một khung nhìn** không?
- Các nhóm có dùng cùng đơn vị và cùng loại số liệu không?
- Bảng có đang lặp quá nhiều tiêu đề chỉ vì cố gộp toàn bộ dữ liệu?
- Việc chia bảng có khiến mất phép so sánh liên nhóm quan trọng không?

Ví dụ một bảng tổng hợp nhiều năm có thể chia:

```html
<section aria-labelledby="y2025">
  <h2 id="y2025">Năm 2025</h2>
  <table>
    <caption>Lượt hoàn thành theo quý năm 2025</caption>
    <!-- Tiêu đề cột và các hàng của riêng năm 2025 -->
  </table>
</section>

<section aria-labelledby="y2026">
  <h2 id="y2026">Năm 2026</h2>
  <table>
    <caption>Lượt hoàn thành theo quý năm 2026</caption>
    <!-- Tiêu đề cột và các hàng của riêng năm 2026 -->
  </table>
</section>
```

Với bài toán dữ liệu đơn giản hơn, mỗi bảng có một hàng tiêu đề và các hàng dữ liệu, không cần liên kết header phức tạp.

**Nhưng:** không chia bảng nếu mục tiêu chính là so sánh trực tiếp 2025 với 2026 theo từng hàng. Khi ấy, chia bảng có thể làm người dùng phải chuyển qua lại nhiều lần. **Giải pháp đúng phụ thuộc nhiệm vụ của người đọc.**

## 21. Responsive: giữ quan hệ bảng khi màn hình hẹp

Một bảng 4–8 cột có thể rộng hơn viewport điện thoại. Có một số phương án:

| Phương án | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Cho vùng chứa cuộn ngang | Giữ nguyên mô hình bảng HTML | Người dùng cần nhận biết bảng có thể cuộn |
| Giảm padding/kích thước hiển thị có kiểm soát | Dễ thêm | Không được làm chữ quá nhỏ |
| Chia thành bảng đơn giản hơn theo nhu cầu | Giảm độ phức tạp | Có thể mất so sánh trực tiếp |
| Chuyển sang thẻ “card” với nhãn từng trường | Dễ xem một bản ghi | Cần tạo lại quan hệ nhãn–giá trị, tránh DOM nhân đôi sai |
| Ẩn bớt cột trên mobile | Giảm chiều rộng | **Có thể làm mất dữ liệu quan trọng** |

Giải pháp mặc định đáng cân nhắc: **bọc bảng trong vùng cuộn ngang**, giữ các phần tử `table`/`th`/`td` nguyên vẹn.

```html
<div class="table-scroll"
     role="region"
     aria-label="Bảng báo cáo có thể cuộn ngang"
     tabindex="0">
  <table>
    <caption>Lượt hoàn thành bài học theo quý</caption>
    <!-- ... -->
  </table>
</div>
```

```css
.table-scroll {
  max-width: 100%;
  overflow-x: auto;
  overscroll-behavior-inline: contain;
}

.table-scroll table {
  min-width: 40rem;
  width: 100%;
}
```

### Vì sao có `tabindex="0"`?

Một vùng cuộn ngang cần có thể được người dùng **bàn phím** khám phá và điều khiển trong những môi trường không tự focus được vùng cuộn. `tabindex="0"` cho phép focus vào wrapper. `role="region"` cùng **tên rõ ràng** giúp mô tả mục đích vùng.

**Đổi lại:** wrapper trở thành một tab stop bổ sung, ngay cả khi ở viewport rộng và không phải cuộn. Trong sản phẩm thật, có thể kiểm tra tình trạng overflow bằng JS để chỉ bổ sung focusability khi cần, nhưng bản nền tảng nên **có cách cuộn bằng bàn phím** ngay cả khi JS không tải.

Không gắn `tabindex="-1"` rồi tuyên bố đã hỗ trợ bàn phím; `-1` không đưa vùng vào thứ tự Tab thông thường.

### Cho người dùng biết có thể cuộn

Một dòng hướng dẫn ngắn cạnh bảng hữu ích hơn chỉ trông chờ vào thanh cuộn bị hệ điều hành tự ẩn:

```html
<p id="scroll-tip">
  Nếu bảng rộng hơn màn hình, hãy cuộn ngang trong vùng bảng.
</p>
```

Nếu cần, dùng `aria-describedby="scroll-tip"` trên vùng cuộn. Hãy tránh để một đoạn hướng dẫn quá dài được lặp mỗi lần người dùng chuyển ô.

## 22. CSS cơ bản: kẻ ranh giới nhưng không dùng màu làm tín hiệu duy nhất

Một lớp CSS dễ đọc:

```css
table {
  width: 100%;
  border-collapse: collapse;
  font: inherit;
}

caption {
  font-weight: 700;
  text-align: left;
  padding: 0.75rem 0;
}

th,
td {
  border: 1px solid #888;
  padding: 0.6rem 0.75rem;
  vertical-align: top;
}

thead th {
  background: #e6eef8;
  text-align: left;
}

tbody th[scope="row"] {
  text-align: left;
  font-weight: 600;
}

tbody tr:nth-child(even) {
  background: #f4f6f8;
}

tfoot th,
tfoot td {
  border-top: 3px solid #333;
  font-weight: 700;
}
```

Các đường viền, khoảng cách và chữ đậm giúp quan sát bảng, nhưng **quan hệ tiêu đề thực sự đến từ `th` và `scope`**, không đến từ màu.

### Tránh quy tắc làm mất tương phản

Nếu dùng xanh nhạt cho `thead`, phải bảo đảm màu chữ đủ tương phản. Không chỉ có sự khác biệt màu, nhãn “Tổng” và đường viền rõ giúp phân biệt hàng tổng khi in đen trắng hoặc người dùng không phân biệt được màu.

### Không dùng CSS để đảo ngược thứ tự đọc

Ví dụ sắp xếp cột bằng `order`/Grid chỉ ở mặt nhìn mà không thay DOM có thể làm thứ tự đọc bàn phím và công nghệ hỗ trợ lệch với bố cục. Với bảng dữ liệu, giữ thứ tự ngữ nghĩa HTML ổn định là cách dễ kiểm tra hơn.

## 23. Số liệu nên căn phải nhưng nhãn vẫn cần căn trái

Trong nhiều báo cáo, căn phải giúp người đọc đối chiếu chữ số theo vị trí, đặc biệt khi các giá trị có chiều dài khác nhau.

```html
<td class="num">119</td>
<td class="num">215</td>
```

```css
.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
```

`font-variant-numeric: tabular-nums` yêu cầu dạng chữ số có độ rộng đồng đều **nếu font hỗ trợ**, giúp các cột số gọn hơn. Nó không thay ý nghĩa số hay tự định dạng dấu phân cách.

Đừng căn giữa tất cả số chỉ để “đẹp đều”; dữ liệu lớn thường dễ so sánh hơn khi căn theo hàng đơn vị. Với dữ liệu ngắn và bộ chữ phù hợp, cách căn khác có thể vẫn chấp nhận, nhưng **phải nhất quán**.

### Dấu ngăn cách và số lẻ

Nếu báo cáo có số thập phân, cần quy định số chữ số sau dấu phân cách và cách làm tròn. Căn phải không thay được việc **đơn vị rõ và chính xác nghiệp vụ**.

### Khi một ô chứa cả văn bản lẫn số

```html
<td>31 lượt, tăng 7 lượt so với quý trước</td>
```

Một ô như vậy có thể dài và khó quét khi có hàng chục ô tương tự. Cân nhắc tách thành các cột “Lượt hoàn thành” và “Chênh lệch” nếu người dùng cần so sánh chênh lệch giữa các bài.

## 24. Sticky header: hỗ trợ khi cuộn nhưng không thay cấu trúc bảng

Với bảng dài, giữ tiêu đề cột khi cuộn dọc có thể hữu ích:

```css
.table-scroll thead th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: #e6eef8;
}
```

Nhưng cần kiểm thử:

- `position: sticky` chịu ảnh hưởng của **scroll container** và bố cục thực tế; không phải mọi cấu hình cuộn đều dính vào viewport như mong muốn.
- Header có thể che nội dung nếu cao quá lớn hoặc thiếu nền.
- Nhiều hàng header cần tính vị trí `top` riêng để không chồng lên nhau.
- Sticky không thay `scope`/`headers`. Người dùng screen reader vẫn cần quan hệ header–data.
- Trong bản in, sticky thường không có ý nghĩa; hãy tắt/điều chỉnh kiểu in.

### Sticky cột đầu

Giữ tên hàng ở cột đầu khi cuộn ngang có thể hữu ích cho bảng rất rộng, nhưng nó cũng có thể che phần số liệu. Nếu triển khai, phải kiểm tra `z-index`, nền, shadow và focus tại zoom lớn. **Đừng coi sticky là điều kiện bắt buộc để bảng dễ tiếp cận.**

## 25. In bảng: đừng để vùng cuộn làm mất cột

Wrapper cuộn ngang tốt cho màn hình nhưng có thể khiến bản in chỉ hiện phần đang nhìn nếu CSS in không xử lý.

Thử:

```css
@media print {
  body {
    margin: 0;
    color: #000;
    background: #fff;
  }

  .table-scroll {
    overflow: visible;
    max-width: none;
  }

  .table-scroll table {
    min-width: 0;
    width: 100%;
    font-size: 10pt;
  }

  thead th {
    position: static;
    background: #fff;
  }

  th,
  td {
    padding: 0.35rem;
    border-color: #333;
  }

  thead {
    display: table-header-group;
  }

  .screen-only {
    display: none;
  }
}
```

### Vì sao vẫn phải xem Print Preview?

- Một bảng có quá nhiều cột có thể vẫn vượt khổ giấy.
- Browser/print engine không bảo đảm mọi hỗ trợ lặp lại `thead` giống nhau.
- Có thể cần chọn hướng giấy hoặc chia báo cáo hợp lý.
- Màu nền có thể không được in theo tùy chọn người dùng.
- Một ô có nội dung dài hoặc URL dài có thể làm cột giãn rộng.
- PDF xuất từ browser cần kiểm tra riêng về thứ tự đọc và các liên kết.

### Không ẩn cột quan trọng trong bản in chỉ vì màn hình nhỏ

Mục tiêu bản in thường là **giữ đầy đủ thông tin**. Nếu buộc phải lược bớt, cần ghi rõ bản rút gọn và nơi tìm đầy đủ.

## 26. Link và nút bên trong bảng: giữ đúng loại thao tác

Một tên bài học có thể là **link điều hướng**:

```html
<tr>
  <th scope="row">
    <a href="./lessons/forms.html">Biểu mẫu HTML</a>
  </th>
  <td>24</td>
  <td>31</td>
  <td>55</td>
</tr>
```

`th` vẫn là header hàng, còn `a href` cho phép mở trang bài. Điều này có thể thuận tiện vì người dùng không cần thêm một cột “Xem” chỉ chứa cùng một nút ở mỗi hàng.

### Khi có thao tác thay đổi dữ liệu

Nếu bảng quản trị cho phép xóa một bản ghi, dùng **button thật** cho thao tác:

```html
<td>
  <button type="button" aria-label="Xóa bài học Biểu mẫu HTML">
    Xóa
  </button>
</td>
```

Nhưng một nút “Xóa” không có event handler/server thật **không phải tính năng hoàn chỉnh**. Trong dự án này chỉ trình bày số liệu, không thêm những hành động làm thay đổi hệ thống ngoài phạm vi.

### Tránh trộn hành động không liên quan vào hàng tổng

Dòng `tfoot` có chức năng báo cáo tổng. Không cần đặt link “Mở bài” hay nút “Xóa” ở dòng ấy nếu nó không đại diện một bản ghi.

### Tên truy cập

Nếu nhãn nút ở mỗi dòng đều là “Xóa”, công nghệ hỗ trợ có thể đọc nhiều nút giống nhau; hãy cung cấp tên chứa ngữ cảnh (“Xóa bài học Biểu mẫu HTML”) hoặc giữ nhãn có đủ ngữ cảnh. Không chèn một bảng icon không nhãn rồi coi tooltip chuột là đủ.

## 27. Lưu số gốc cho sắp xếp: `data-value` khác text hiển thị

Giả sử các giá trị hiển thị:

```html
<td data-value="1200" class="num">1.200</td>
<td data-value="75" class="num">75</td>
```

Ở đây:

- `textContent` là biểu diễn cho người dùng theo locale.
- `data-value` là số gốc do ứng dụng kiểm soát để so sánh.
- Cả hai cần **phản ánh cùng một giá trị**; nếu cập nhật một nhưng quên cái kia, bảng có thể sắp xếp sai.

`dataset` chỉ cung cấp **chuỗi**:

```js
const raw = cell.dataset.value; // "1200"
const number = Number(raw);     // 1200
```

Cần kiểm tra `Number.isFinite(number)` và quy định rõ cách xử lý giá trị trống/thiếu trong dữ liệu thực.

### Đừng sắp xếp chuỗi đã định dạng

```js
["2", "10", "100"].sort();
// Kết quả theo thứ tự chuỗi, không phải tăng dần số học.
```

Muốn sắp xếp số:

```js
[2, 10, 100].sort((a, b) => a - b);
```

Nếu cần sắp xếp tên bài học tiếng Việt, cân nhắc `Intl.Collator("vi")` và kiểm thử với bộ dữ liệu, thay vì so từng byte UTF-16 bằng toán tử chuỗi một cách tùy tiện.

## 28. Bảng có thể sắp xếp: `button` trong `th` và `aria-sort`

HTML table thuần **không tự có tính năng click để sort** chỉ vì header là `th`. Nếu cần, script có thể biến một header thành nút, thay đổi thứ tự hàng trong `tbody`.

### Trạng thái sắp xếp phải nằm trên header

Ví dụ khi bảng đã được sắp xếp giảm dần theo Quý II:

```html
<th scope="col" aria-sort="descending">
  <button type="button">Quý II</button>
</th>
```

`aria-sort` nên đặt trên **ô tiêu đề đang điều khiển chiều sắp xếp**, không đặt trên mỗi ô dữ liệu hoặc trên toàn bộ `table`.

Giá trị thường dùng:

- `ascending`: tăng dần;
- `descending`: giảm dần;
- `none`: không sắp xếp theo cột đó;
- `other`: quy tắc khác không phải tăng/giảm đơn giản.

**Chỉ một tiêu đề nên được coi là cột sắp xếp đang hoạt động tại một thời điểm** trong bảng sắp xếp theo một cột. Không đặt `aria-sort="ascending"` lên tất cả các tiêu đề.

### Khi JS lỗi

Nếu markup ngay từ đầu chứa một `button` nhưng JavaScript không tải, người dùng sẽ gặp nút **không hoạt động**. Hướng progressive enhancement:

1. Xuất **văn bản tiêu đề thuần** trong HTML.
2. Khi JavaScript có khả năng gắn handler, **tạo nút thật** trong `th`.
3. Chỉ thêm `aria-sort` sau khi thực sự sắp xếp hoặc thể hiện thứ tự đã xác lập.
4. Giữ hàng/tổng/heading/caption có sẵn trong HTML để trang vẫn đọc được.

## 29. Mã sắp xếp giảm/tăng dần theo Quý II

Giả sử HTML có:

```html
<table id="completion-table">
  <caption>Lượt hoàn thành, năm 2026</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Quý I</th>
      <th scope="col" data-sort-column="q2">Quý II</th>
      <th scope="col">Cộng hai quý</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row">Cấu trúc tài liệu</th>
      <td>42</td><td data-value="50">50</td><td>92</td>
    </tr>
    <tr>
      <th scope="row">Liên kết và điều hướng</th>
      <td>30</td><td data-value="38">38</td><td>68</td>
    </tr>
    <tr>
      <th scope="row">Biểu mẫu HTML</th>
      <td>24</td><td data-value="31">31</td><td>55</td>
    </tr>
  </tbody>
  <tfoot>
    <tr>
      <th scope="row">Tổng</th>
      <td>96</td><td>119</td><td>215</td>
    </tr>
  </tfoot>
</table>

<p id="sort-status" role="status"></p>
```

JavaScript:

```js
const table = document.querySelector("#completion-table");
const sortHeader = table?.querySelector(
  'thead th[data-sort-column="q2"]'
);
const body = table?.tBodies[0];
const status = document.querySelector("#sort-status");

if (sortHeader && body && status) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "Quý II";
  button.setAttribute(
    "aria-label",
    "Sắp xếp theo lượt hoàn thành Quý II"
  );

  button.addEventListener("click", () => {
    const current = sortHeader.getAttribute("aria-sort");
    const next =
      current === "descending" ? "ascending" : "descending";

    const rows = Array.from(body.rows).map((row, index) => ({
      row,
      index,
      value: Number(row.cells[2]?.dataset.value)
    }));

    // Dự án này bảo đảm mọi ô Quý II có data-value là số.
    rows.sort((a, b) => {
      const delta = next === "ascending"
        ? a.value - b.value
        : b.value - a.value;

      return delta || a.index - b.index;
    });

    body.append(...rows.map((entry) => entry.row));

    sortHeader.setAttribute("aria-sort", next);

    status.textContent = next === "ascending"
      ? "Đã sắp xếp lượt Quý II từ thấp đến cao."
      : "Đã sắp xếp lượt Quý II từ cao đến thấp.";
  });

  sortHeader.replaceChildren(button);
}
```

### Vì sao sửa `tbody` chứ không phải toàn bảng?

`tfoot` chứa số **tổng** nên không được kéo vào danh sách sắp xếp. Nếu sort cả `tr` trong `table`, có thể chuyển hàng tổng lên giữa các bài, làm sai ngữ nghĩa báo cáo.

### Vì sao dùng `body.append(...rows)`?

`append()` di chuyển **các node `tr` hiện có** theo thứ tự mới. Các `th scope="row"` vẫn ở trong mỗi hàng nên quan hệ hàng–ô tiếp tục đúng sau khi di chuyển. Trình duyệt sẽ cập nhật bảng/DOM theo thứ tự hàng mới.

### Giới hạn của ví dụ

Dự án dùng ba ô số nguyên hợp lệ, nên code có thể giả định `Number(...)` là hữu hạn. Một bảng thật có giá trị thiếu/`NaN` phải có quy tắc xếp đầu/cuối, đồng thời tránh sắp xếp dựa vào chuỗi hiển thị chứa dấu phân cách.

Ngoài ra, sắp xếp trên client không thay đổi thứ tự của dữ liệu nguồn trên server. Nếu danh sách được phân trang và chỉ tải một phần, người đọc cần được thông báo **đang sort các hàng hiện có** hay toàn bộ dữ liệu.

## 30. Sửa bảng động mà không biến dữ liệu thành HTML tùy ý

Nếu dữ liệu từ API có tên bài học:

```json
{
  "lesson": "Biểu mẫu <HTML>",
  "q1": 24,
  "q2": 31
}
```

Đừng viết:

```js
// Không an toàn khi lesson đến từ dữ liệu không tin cậy:
tbody.innerHTML +=
  "<tr><th>" + data.lesson + "</th><td>" + data.q1 + "</td></tr>";
```

Cách an toàn hơn cho bảng động:

```js
function makeReportRow(data) {
  const row = document.createElement("tr");

  const heading = document.createElement("th");
  heading.scope = "row";
  heading.textContent = String(data.lesson);

  const q1 = document.createElement("td");
  const q2 = document.createElement("td");
  const total = document.createElement("td");

  const n1 = Number(data.q1);
  const n2 = Number(data.q2);

  if (!Number.isFinite(n1) || !Number.isFinite(n2)) {
    throw new Error("Dữ liệu lượt hoàn thành không hợp lệ");
  }

  q1.textContent = String(n1);
  q2.textContent = String(n2);
  q2.dataset.value = String(n2);
  total.textContent = String(n1 + n2);

  q1.className = "num";
  q2.className = "num";
  total.className = "num";

  row.append(heading, q1, q2, total);
  return row;
}
```

**Ranh giới an toàn:** `textContent` giữ tên bài học ở dạng text, ngay cả khi chứa dấu `<`/`>`. Giá trị số được kiểm tra trước khi tạo ô; server vẫn phải bảo vệ quyền và tính toàn vẹn dữ liệu.

### Không xóa bản HTML có ích quá sớm

Nếu JS khởi tạo bằng `tbody.replaceChildren()` rồi gọi API, người dùng có thể nhìn bảng **trống** trong lúc mạng chậm và mất cả dữ liệu fallback. Một hướng tốt hơn là giữ bảng HTML ban đầu, chỉ cập nhật sau khi có phản hồi hợp lệ và đã dựng toàn bộ hàng mới.

## 31. Bảng trống, đang tải và lỗi dữ liệu: vẫn phải có nhãn

Trường hợp không có bản ghi:

```html
<table>
  <caption>Kết quả lọc bài học HTML</caption>
  <thead>
    <tr>
      <th scope="col">Bài học</th>
      <th scope="col">Lượt hoàn thành</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td colspan="2">Không có bài học khớp bộ lọc.</td>
    </tr>
  </tbody>
</table>
```

Đây là hàng **thông báo trạng thái**, không phải hàng dữ liệu thông thường. `colspan="2"` để thông báo trải toàn bộ hai cột. Không giả tạo một hàng `0` lượt chỉ để lấp chỗ.

Nếu thông báo có tính động, cân nhắc một `p role="status"` gần bảng để thông báo thay đổi mà không phải đưa `aria-live` lên mọi ô. Đối với dữ liệu chưa tải, ghi rõ “Đang tải dữ liệu”; khi thất bại, ghi rõ “Không tải được, thử lại hoặc xem báo cáo tĩnh” nếu có.

### Không dùng `aria-busy` một cách máy móc

`aria-busy="true"` có thể giúp công nghệ hỗ trợ hiểu vùng đang cập nhật, nhưng phải được đổi lại khi cập nhật hoàn tất hoặc lỗi. Nếu trạng thái không bao giờ được reset, người dùng có thể không nhận được thông báo đúng.

## 32. Dự án trang báo cáo hoàn chỉnh: yêu cầu đầu ra

Ta xây trang **“Báo cáo lượt hoàn thành bài học HTML”** gồm:

- `<!doctype html>`, `html lang="vi"`, `meta charset` và viewport.
- Một `header`, `nav`, `main`, `h1` và đoạn giải thích.
- Bảng có `caption`, `thead`/`tbody`/`tfoot`, `th scope` và tổng đúng.
- Một liên kết ở tên bài học để mở nội dung tương ứng (đường dẫn minh họa).
- Wrapper ngang có tên và focus, kèm mô tả cách cuộn.
- CSS căn số, giữ tương phản, thích ứng màn hình hẹp và in.
- JavaScript *tùy chọn* thêm nút sort Quý II sau khi tải.
- Thông báo khi sắp xếp dùng `role="status"`.
- Không phụ thuộc JSON từ API hoặc ứng dụng khởi tạo nặng để **đọc bảng ban đầu**.
- Khi CSS hỏng, tiêu đề hàng/cột vẫn có mặt trong HTML; khi JS lỗi, bảng vẫn có đầy đủ số liệu.

Số liệu giả định vẫn là **42/50/92**, **30/38/68**, **24/31/55**, tổng **96/119/215**.

Các tệp ở phần 33–35 là **mã để người học tự tạo**, không phải tệp đã được tạo trong workspace bởi bài học. Có thể dùng một HTTP server cục bộ để thử, hoặc mở HTML tĩnh trực tiếp để đọc bảng; tính năng sort dùng classic script external `defer` và không cần `fetch()`.

### Cây thư mục

```text
report-html/
├── index.html
├── styles/
│   └── report.css
├── scripts/
│   └── sort.js
└── lessons/
    ├── structure.html
    ├── navigation.html
    └── forms.html
```

Các trang `lessons/*.html` trong cây trên **chỉ là đích minh họa**. Để mọi link hoạt động trong bài thực hành, người học cần tạo những trang đó hoặc thay bằng các URL tài liệu thật có sẵn. Không tuyên bố các đường dẫn đã hoạt động khi chưa tạo tệp.

## 33. Tệp `index.html` của dự án

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Báo cáo lượt hoàn thành · WEB_HTML</title>

  <link rel="stylesheet" href="./styles/report.css">
  <script defer src="./scripts/sort.js"></script>
</head>
<body>
  <a class="skip-link" href="#noi-dung">
    Bỏ qua điều hướng
  </a>

  <header class="site-header">
    <p>Thư viện học WEB_HTML</p>

    <nav aria-label="Điều hướng chính">
      <a href="./index.html" aria-current="page">Báo cáo</a>
      <a href="./lessons/structure.html">Bài học</a>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Báo cáo lượt hoàn thành bài học HTML</h1>

    <p>
      Dữ liệu giả định dành cho bài thực hành,
      gồm Quý I và Quý II năm 2026.
    </p>

    <p id="report-note">
      Đơn vị: lượt hoàn thành, không phải số người duy nhất.
      Mỗi người có thể hoàn thành nhiều bài học.
    </p>

    <p id="scroll-tip" class="scroll-tip">
      Trên màn hình hẹp, bạn có thể cuộn ngang trong vùng bảng.
    </p>

    <div class="table-scroll"
         role="region"
         aria-label="Bảng báo cáo lượt hoàn thành có thể cuộn ngang"
         aria-describedby="scroll-tip"
         tabindex="0">
      <table id="completion-table"
             aria-describedby="report-note">
        <caption>
          Lượt hoàn thành ba bài học HTML,
          Quý I–II năm 2026
        </caption>

        <thead>
          <tr>
            <th scope="col">Bài học</th>
            <th scope="col" class="num">Quý I</th>
            <th scope="col"
                class="num"
                data-sort-column="q2">Quý II</th>
            <th scope="col" class="num">Cộng hai quý</th>
          </tr>
        </thead>

        <tbody>
          <tr>
            <th scope="row">
              <a href="./lessons/structure.html">
                Cấu trúc tài liệu
              </a>
            </th>
            <td class="num">42</td>
            <td class="num" data-value="50">50</td>
            <td class="num">92</td>
          </tr>

          <tr>
            <th scope="row">
              <a href="./lessons/navigation.html">
                Liên kết và điều hướng
              </a>
            </th>
            <td class="num">30</td>
            <td class="num" data-value="38">38</td>
            <td class="num">68</td>
          </tr>

          <tr>
            <th scope="row">
              <a href="./lessons/forms.html">
                Biểu mẫu HTML
              </a>
            </th>
            <td class="num">24</td>
            <td class="num" data-value="31">31</td>
            <td class="num">55</td>
          </tr>
        </tbody>

        <tfoot>
          <tr>
            <th scope="row">Tổng</th>
            <td class="num">96</td>
            <td class="num">119</td>
            <td class="num">215</td>
          </tr>
        </tfoot>
      </table>
    </div>

    <p id="sort-status" role="status"></p>

    <section aria-labelledby="explain-title">
      <h2 id="explain-title">Cách đọc bảng</h2>
      <p>
        Các hàng là từng bài học, các cột là từng quý.
        Hàng cuối tổng hợp cả ba bài, không phải
        một bài học riêng.
      </p>
    </section>
  </main>

  <footer>
    <p>Ví dụ thực hành HTML ngữ nghĩa và dễ tiếp cận.</p>
  </footer>
</body>
</html>
```

### Tại sao trang có đủ nội dung dù JavaScript không chạy?

Ngay trong HTML đã có:

- Tên báo cáo và đơn vị.
- Toàn bộ giá trị giả định, tổng số và ý nghĩa số liệu.
- `caption`/`th`/`scope`.
- Đường dẫn tới bài học, dù các file đích phải tồn tại.
- Hướng dẫn cách đọc bảng.

JavaScript chỉ bổ sung **sắp xếp Quý II**. Nó không chịu trách nhiệm tạo dữ liệu cốt lõi.

### Vì sao dùng `aria-current="page"` trong nav?

Nó giúp biểu thị đường dẫn đang ở trang hiện tại. Không dùng `aria-selected` trên link nav chỉ vì muốn làm đậm CSS; `aria-current` phù hợp hơn cho vị trí điều hướng hiện tại.

## 34. Tệp `styles/report.css` của dự án

```css
:root {
  color-scheme: light;
}

body {
  margin: 2rem auto;
  padding: 0 1rem;
  max-width: 68rem;
  font: 1rem/1.6 system-ui, sans-serif;
  color: #17212b;
  background: #fff;
}

.site-header {
  border-bottom: 1px solid #888;
  margin-bottom: 1.5rem;
}

nav {
  display: flex;
  gap: 1rem;
  flex-wrap: wrap;
}

a {
  color: #1557a0;
  text-decoration: underline;
  text-underline-offset: 0.15em;
}

a:focus-visible,
button:focus-visible,
.table-scroll:focus-visible {
  outline: 3px solid #b24b06;
  outline-offset: 3px;
}

.skip-link {
  position: absolute;
  left: -10000px;
  top: 0;
}

.skip-link:focus {
  left: 0.75rem;
  top: 0.75rem;
  z-index: 10;
  padding: 0.5rem;
  background: #fff;
}

.table-scroll {
  max-width: 100%;
  overflow-x: auto;
  border: 1px solid #777;
}

table {
  width: 100%;
  min-width: 42rem;
  border-collapse: collapse;
}

caption {
  text-align: left;
  font-weight: 700;
  font-size: 1.125rem;
  padding: 0.75rem;
}

th,
td {
  border: 1px solid #8b8b8b;
  padding: 0.6rem 0.75rem;
  vertical-align: top;
}

thead th {
  background: #e6eef8;
  text-align: left;
}

tbody th[scope="row"] {
  text-align: left;
  font-weight: 600;
}

tbody tr:nth-child(even) {
  background: #f3f6f9;
}

.num {
  text-align: right;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

thead th.num {
  text-align: right;
}

tfoot th,
tfoot td {
  border-top: 3px solid #333;
  font-weight: 700;
  background: #ededed;
}

th button {
  font: inherit;
  font-weight: 700;
  color: inherit;
  background: transparent;
  border: 1px solid currentColor;
  border-radius: 0.25rem;
  padding: 0.2rem 0.35rem;
  cursor: pointer;
}

#sort-status {
  min-height: 1.5em;
}

@media print {
  body {
    margin: 0;
    max-width: none;
    color: #000;
    background: #fff;
    font-size: 10pt;
  }

  .skip-link,
  .scroll-tip {
    display: none;
  }

  .table-scroll {
    overflow: visible;
    max-width: none;
    border: 0;
  }

  table {
    width: 100%;
    min-width: 0;
  }

  th,
  td {
    padding: 0.3rem 0.45rem;
    border-color: #333;
  }

  thead th {
    background: #fff;
  }

  thead {
    display: table-header-group;
  }

  tr {
    break-inside: avoid;
  }
}
```

### Đọc bản CSS theo mục đích

- `table-scroll` giữ toàn bộ cột nhưng cho phép cuộn ngang.
- `:focus-visible` giúp người dùng bàn phím nhận biết vị trí.
- `.num` căn số và giữ chúng trên một dòng.
- `thead` và `tfoot` được phân biệt bằng nền **lẫn viền/chữ đậm**.
- `@media print` gỡ overflow và min-width gây cắt cột khi in.
- CSS không ẩn bất kỳ ô dữ liệu nào trên điện thoại.
- `tr { break-inside: avoid; }` là một gợi ý phân trang; browser không bắt buộc tuân thủ hoàn hảo.

**Kiểm tra thực tế:** trên viewport nhỏ hoặc zoom 200–400%, người dùng phải cuộn được cả vùng bảng mà không mất cột Quý II và Cộng. Nếu không, thay đổi bố cục thay vì hy sinh dữ liệu.

## 35. Tệp `scripts/sort.js` của dự án

```js
"use strict";

const reportTable = document.querySelector("#completion-table");
const q2Heading = reportTable?.querySelector(
  'thead th[data-sort-column="q2"]'
);
const reportBody = reportTable?.tBodies[0];
const sortStatus = document.querySelector("#sort-status");

if (q2Heading && reportBody && sortStatus) {
  const sortButton = document.createElement("button");
  sortButton.type = "button";
  sortButton.textContent = "Quý II";
  sortButton.setAttribute(
    "aria-label",
    "Sắp xếp lượt hoàn thành Quý II"
  );

  sortButton.addEventListener("click", () => {
    const current = q2Heading.getAttribute("aria-sort");
    const direction =
      current === "descending" ? "ascending" : "descending";

    const rows = Array.from(reportBody.rows).map((row, index) => {
      const value = Number(row.cells[2]?.dataset.value);

      return { row, index, value };
    });

    // Tập dữ liệu minh họa có data-value hợp lệ ở mọi hàng.
    const allNumeric = rows.every(
      (entry) => Number.isFinite(entry.value)
    );

    if (!allNumeric) {
      sortStatus.textContent =
        "Không thể sắp xếp: dữ liệu Quý II không hợp lệ.";
      return;
    }

    rows.sort((a, b) => {
      const difference = direction === "ascending"
        ? a.value - b.value
        : b.value - a.value;

      return difference || a.index - b.index;
    });

    reportBody.append(...rows.map((item) => item.row));

    q2Heading.setAttribute("aria-sort", direction);

    sortStatus.textContent = direction === "ascending"
      ? "Đã sắp xếp Quý II theo lượt tăng dần."
      : "Đã sắp xếp Quý II theo lượt giảm dần.";

    sortButton.setAttribute(
      "aria-label",
      direction === "ascending"
        ? "Sắp xếp Quý II từ cao xuống thấp"
        : "Sắp xếp Quý II từ thấp lên cao"
    );
  });

  q2Heading.replaceChildren(sortButton);
}
```

### Các thuộc tính và bước được kiểm tra

- Script dùng `defer` nên DOM ban đầu đã được phân tích trước khi mã chạy, trong điều kiện classic external script được parser phát hiện.
- Chỉ tạo nút khi đã có table, `tbody` và vùng thông báo.
- Dùng `button` native để có **Tab**, **Enter**, **Space** và trạng thái focus.
- `aria-sort` nằm trên `th` chỉ sau khi một kiểu sắp xếp được xác lập.
- `role="status"` thông báo kết quả bằng văn bản cho người dùng cần hỗ trợ.
- `tfoot` không bị sort; số tổng giữ nguyên ở cuối.
- Mỗi hàng vẫn có `th scope="row"` sau khi di chuyển.
- `data-value` lưu số để so sánh số học.
- Khi JS không tải, nút không xuất hiện; nhãn Quý II vẫn là chữ trong `th` ban đầu.

### Một giới hạn tinh tế về in

Nếu người dùng đã sort rồi mới in, bản in có thể phản ánh **thứ tự đang được hiển thị**. Nếu báo cáo cần thứ tự gốc bắt buộc trong bản in, phải có quy trình riêng hoặc nút “Khôi phục thứ tự” và ghi rõ. **Không tự ý thay đổi DOM giữa lúc in** mà không báo người dùng.

## 36. Lỗi thường gặp khi xây bảng dữ liệu

### Lỗi 1: Dùng `<table>` làm bố cục trang

```html
<table>
  <tr>
    <td><nav>...</nav></td>
    <td><main>...</main></td>
  </tr>
</table>
```

**Sửa:** dùng CSS layout cho header/navigation/main. Chỉ dùng table khi **dữ liệu có quan hệ ô–hàng–cột**.

### Lỗi 2: Mọi ô đều là `<td>` và chữ đậm là “tiêu đề”

**Sửa:** dùng `th` thật cho header hàng/cột, `scope` khi cần. `strong`/`b` không biến data cell thành header cell.

### Lỗi 3: Có `<th>` nhưng không biết nó đặt tên cho gì

Một `th` không tự giải thích nó là nhãn hàng hay cột trong bảng nhiều chiều. **Sửa:** nêu rõ `scope="col"` hoặc `scope="row"` khi phù hợp; với trường hợp phức tạp dùng nhóm hoặc liên kết `headers`.

### Lỗi 4: Quên `<caption>` hoặc caption không có nội dung cụ thể

```html
<caption>Bảng số 1</caption>
```

Tên này ít giúp nhận biết. **Sửa:** `Lượt hoàn thành ba bài học HTML theo quý, năm 2026`, có thể bổ sung đơn vị ở caption hoặc đoạn mô tả.

### Lỗi 5: Đặt `caption` bên ngoài bảng như một `div` rồi coi tương đương

Một heading/đoạn văn đứng trước bảng vẫn hữu ích, nhưng nó không thay thế hoàn toàn vai trò **caption nội tại của bảng**.

**Sửa:** đặt `caption` làm phần tử con đầu tiên của `table`; thêm heading ngoài nếu mở một mục nội dung lớn.

### Lỗi 6: Hàng tổng được đưa vào `tbody` và bị sort như bài học

**Sửa:** nếu báo cáo có dòng tổng, dùng `tfoot` và chỉ sort `tbody`. Kiểm tra tổng bằng số liệu gốc sau mỗi cập nhật.

### Lỗi 7: Số cột bị lệch vì `colspan`/`rowspan` không đúng

Một header nhóm gộp hai cột nhưng hàng con lại khai báo ba cột có thể khiến browser phân bố ô khác kỳ vọng.

**Sửa:** vẽ sơ đồ các slot hàng/cột, kiểm tra tổng số slot mà mỗi hàng chiếm, không chỉ đếm thẻ.

### Lỗi 8: `scope="colgroup"` nhưng không định nghĩa nhóm cột đúng

**Sửa:** có `colgroup` tương ứng và số cột nhóm phù hợp. Với bảng chỉ hai cột đơn giản, `scope="col"` đủ.

### Lỗi 9: `scope="rowgroup"` nhưng các hàng lại nằm ở nhiều `tbody` sai nhóm

**Sửa:** dùng `tbody` thật để biểu thị row group; đặt header của nhóm trong phạm vi các hàng nhóm đó.

### Lỗi 10: Copy `headers` của hàng trước sang hàng sau mà không sửa ID

Ví dụ ô của “Biểu mẫu HTML” vẫn chứa `headers="row-links col-q2"`.

**Sửa:** mỗi ô dữ liệu phải tham chiếu đúng `th` thuộc hàng/cột/nhóm của nó. Kiểm tra ID tồn tại, duy nhất và nằm trong cùng bảng.

### Lỗi 11: Lặp ID trong hai bảng

HTML `id` phải duy nhất trong document; một ID như `id="q1"` dùng lại cho nhiều bảng có thể khiến quan hệ `headers` mơ hồ.

**Sửa:** dùng ID đủ phân biệt, ví dụ `report-a-q1`, `report-b-q1`.

### Lỗi 12: Dùng ô trống để nghĩa là số 0

**Sửa:** ghi `0` khi số liệu thực sự là zero, ghi “—”/“Chưa có dữ liệu” và giải thích khi thiếu, không ép dữ liệu thiếu thành 0 trước khi tính tổng.

### Lỗi 13: Dùng màu đỏ/xanh là cách duy nhất phân biệt giá trị

**Sửa:** ghi dấu `+`/`−`, từ “Tăng”/“Giảm” hoặc số chênh lệch và đơn vị; bảo đảm bảng vẫn hiểu được khi in đen trắng.

### Lỗi 14: Trộn đơn vị trong cùng cột mà không nói rõ

Một cột có hàng ghi lượt, hàng ghi phần trăm nhưng tiêu đề chỉ là “Kết quả”.

**Sửa:** tách cột hoặc biểu thị đơn vị rõ trong header/ô. Không để người đọc đoán từ số liệu.

### Lỗi 15: Ẩn cột trên mobile để bảng vừa màn hình

```css
@media (max-width: 500px) {
  td:nth-child(3),
  th:nth-child(3) {
    display: none;
  }
}
```

**Sửa:** ưu tiên cuộn ngang hoặc cấu trúc thay thế **giữ thông tin và quan hệ nhãn–giá trị**. Chỉ lược cột nếu thật sự là chế độ xem tóm tắt có tuyên bố rõ.

### Lỗi 16: Chuyển `table`, `tr`, `td` thành `display:block` mà không kiểm tra accessibility

CSS có thể làm bảng trông như các card, nhưng trong một số tổ hợp browser/công nghệ hỗ trợ, việc thay đổi display có thể ảnh hưởng cách truyền đạt vai trò bảng.

**Sửa:** nếu dùng “card view”, hãy kiểm thử đọc tên hàng/cột với công nghệ hỗ trợ. Không chỉ nhìn trên màn hình.

### Lỗi 17: Vùng cuộn ngang không điều khiển được bằng bàn phím

**Sửa:** kiểm tra khả năng focus và cuộn; wrapper `tabindex="0"` có focus style cùng tên vùng là một lựa chọn, với điều kiện chấp nhận thêm tab stop.

### Lỗi 18: Sticky header che mất dữ liệu hoặc nút

**Sửa:** kiểm tra scroll container, nền, stacking context, zoom và hàng tiêu đề nhiều tầng; sticky chỉ là tăng cường CSS.

### Lỗi 19: In trang bị cắt cột vì wrapper giữ `overflow-x:auto`

**Sửa:** cung cấp `@media print` gỡ overflow/min-width không phù hợp, rồi kiểm tra Print Preview ở khổ giấy dự kiến.

### Lỗi 20: Sắp xếp số bằng thứ tự chữ

```js
["100", "20", "3"].sort();
```

**Sửa:** dùng số gốc với comparator `a - b` và kiểm tra giá trị thiếu; không so chuỗi đã thêm dấu phân cách hàng nghìn.

### Lỗi 21: Sắp xếp nhưng không cập nhật `aria-sort`

Người nhìn thấy hàng đã đổi, nhưng người dùng công nghệ hỗ trợ không biết cột nào đang được dùng.

**Sửa:** đặt `aria-sort` trên header cột đang sort và thông báo ngắn qua vùng trạng thái khi cần.

### Lỗi 22: Tạo một `button` sort ngay trong HTML nhưng không có JavaScript

**Sửa:** nếu sort chỉ hoạt động khi script chạy, thêm nút bằng JS sau khi gắn listener; giữ chữ header tĩnh khi JS lỗi.

### Lỗi 23: Đặt `aria-sort` lên `table`, `tbody` hoặc tất cả `th`

**Sửa:** đặt trên **header cell của tiêu chí sort hiện tại**, không dùng nó như thuộc tính trang trí.

### Lỗi 24: Chỉ dùng click trên `th` mà không có nút

```js
heading.addEventListener("click", sortRows);
```

**Sửa:** tạo `button` thật để có ngữ nghĩa, thao tác bằng bàn phím và focus đúng; không phụ thuộc chuột.

### Lỗi 25: Cập nhật bảng từ API qua `innerHTML` với dữ liệu không tin cậy

**Sửa:** tạo node bằng `createElement`, gán `textContent`, kiểm tra số/URL. HTML parser không phải sanitizer.

### Lỗi 26: Đọc bảng bằng mắt một lần rồi kết luận “đã accessible”

**Sửa:** kiểm thử cấu trúc DOM, bàn phím, zoom, trình đọc màn hình nếu có; công cụ tự động không đủ phát hiện mọi lỗi liên kết header–data.

### Lỗi 27: Đổi tên hàng/cột nhưng không sửa dữ liệu hoặc mô tả

Nếu đổi nhãn “Quý II” thành “Quý III” mà số liệu vẫn thuộc quý cũ, markup hợp lệ nhưng báo cáo sai.

**Sửa:** kiểm tra ý nghĩa dữ liệu và tổng. Accessibility không chỉ là cú pháp, mà còn là **thông tin chính xác**.

### Lỗi 28: Cho rằng `thead` sẽ luôn lặp khi in sang trang thứ hai

**Sửa:** CSS `display: table-header-group` có thể hỗ trợ một số môi trường, nhưng hành vi in phụ thuộc engine. Phải kiểm tra bản in/PDF thực tế, đặc biệt khi bảng dài.

### Lỗi 29: Tạo một bảng trống rồi chỉ đổ dữ liệu sau `fetch()`

Khi API chậm/JS lỗi, người dùng không có thông tin.

**Sửa:** nếu có dữ liệu nền tảng, xuất nó trong HTML; dùng JS để nâng cấp. Nếu không thể, cung cấp trạng thái tải/lỗi và phương án khác rõ ràng.

### Lỗi 30: Tạo tiêu đề giả trong mỗi ô dữ liệu bằng CSS `::before`

```css
td::before {
  content: "Quý II: ";
}
```

CSS generated content **không thay được liên hệ `th`–`td` đáng tin cậy**. Nếu chuyển sang giao diện dạng danh sách/card, phải xây cấu trúc nhãn–giá trị thực, kiểm thử a11y và không giả định `::before` sẽ luôn được công nghệ hỗ trợ thông báo đúng.

## 37. Bài thực hành: xây bảng báo cáo từ dữ liệu và yêu cầu

**Bối cảnh:** bạn phụ trách một trang báo cáo nhỏ trong thư viện WEB_HTML. Trang phải cho phép người học xem lượt hoàn thành các bài học theo Quý I và Quý II năm 2026; ở màn hình hẹp vẫn đọc được, khi in không mất cột và khi JavaScript lỗi vẫn có số liệu.

Dữ liệu **giả định**:

| Bài học | Quý I | Quý II |
| --- | ---: | ---: |
| Cấu trúc tài liệu | 42 | 50 |
| Liên kết và điều hướng | 30 | 38 |
| Biểu mẫu HTML | 24 | 31 |

### Điều kiện sản phẩm

1. Trang có tiêu đề chính `h1` và mục báo cáo `h2`, không dùng bảng để bố trí header/nav.
2. Bảng có `caption` nêu rõ chủ đề/thời kỳ và một lời giải thích đơn vị “lượt hoàn thành”.
3. Hàng tiêu đề cột dùng `th scope="col"`, tên bài dùng `th scope="row"`.
4. Dữ liệu được nhóm trong `tbody`, tổng trong `tfoot`.
5. Có cột “Cộng hai quý”, tính theo từng bài, cùng dòng tổng chung.
6. Không dùng JavaScript để tạo những hàng số liệu ban đầu.
7. CSS căn phải các ô số, giữ chữ đủ đọc và có viền phân biệt.
8. Trên màn hình hẹp, bảng **không bị cắt mất cột**; người dùng bàn phím có thể tiếp cận vùng cuộn.
9. Có hướng dẫn cho người dùng biết cách cuộn ngang.
10. Có CSS in giảm nguy cơ cắt cột, nhưng vẫn phải thử Print Preview thực tế.
11. Tùy chọn: thêm nút sort theo Quý II bằng JS, điều khiển bằng Enter/Space.
12. Nếu có sort, đặt `aria-sort` đúng và thông báo hướng sắp xếp.
13. Không sort hàng “Tổng”.
14. Nếu CSS hoặc JS bị chặn, bảng còn đầy đủ `caption`, header hàng/cột và dữ liệu.
15. Nếu có link tới bài học, URL phải trỏ tới trang thật khi triển khai; dùng `a href`.
16. Số liệu và phép cộng phải được kiểm chứng trước khi xuất bản.

### Câu hỏi phân tích

1. Đâu là **tiêu đề cột** và đâu là **tiêu đề hàng**?
2. `42` và `50` cùng thuộc bài nào?
3. Cột tổng của “Cấu trúc tài liệu” là bao nhiêu?
4. Cột tổng của “Liên kết và điều hướng” là bao nhiêu?
5. Cột tổng của “Biểu mẫu HTML” là bao nhiêu?
6. Tổng Quý I, Quý II và cả hai quý lần lượt là bao nhiêu?
7. Vì sao hàng “Tổng” nên nằm trong `tfoot`?
8. `scope="row"` có làm tên bài tự căn trái không?
9. Nếu chỉ dùng `<b>Quý II</b>` trong `td`, điều gì thiếu?
10. Trong bảng bốn cột, nếu có hàng thông báo “Không có kết quả”, `colspan` cần bằng mấy?
11. Nếu một header “Năm 2026” trải Quý I và Quý II, cần `colspan` bao nhiêu?
12. Nếu dùng `scope="colgroup"`, cần cấu trúc nhóm cột nào?
13. Khi nào nên dùng `headers="..."` thay vì chỉ dựa vào `scope`?
14. Vì sao không nên ẩn cột Quý II trên mobile?
15. Khi sort Quý II giảm dần, thứ tự ba bài là gì?
16. Khi sort Quý II tăng dần, thứ tự là gì?
17. Nếu JS không tải, nút sort nên xuất hiện hay không?
18. Vì sao căn phải số giúp so sánh nhưng không tự tạo ngữ nghĩa?
19. Nếu một nguồn dữ liệu trả `"<strong>Biểu mẫu</strong>"` làm tên bài, nên gán bằng API nào?
20. Bảng có dữ liệu mô phỏng thì cần chú thích thế nào để không bị hiểu là thống kê thật?

### Thử nghiệm nâng cao: một bảng phức tạp khác

Dữ liệu mới (không cộng với báo cáo theo quý):

- Nhóm **Nền tảng** có hai bài: “Cấu trúc tài liệu” 42 lượt và “Liên kết” 30 lượt.
- Nhóm **Tương tác** có hai bài: “Biểu mẫu” 24 lượt và “Validation” 18 lượt.

Hãy dùng **hai `tbody`**, mỗi nhóm có `th scope="rowgroup" rowspan="2"`, trong mỗi hàng có `th scope="row"` tên bài và `td` giá trị. Sau đó giải thích tại sao nhóm hàng thật sự này khác trường hợp chỉ tô màu chẵn/lẻ.

**Không đọc đáp án ngay**. Tự tạo một tệp HTML, tắt CSS để xem cấu trúc, sau đó mới thêm CSS và JS.

## 38. Đáp án tham khảo và cách tự đối chiếu

<details>
<summary>Mở đáp án sau khi hoàn thành bài thực hành</summary>

### Câu 1–6: Quan hệ dữ liệu và phép cộng

- Tiêu đề cột: **Bài học**, **Quý I**, **Quý II**, **Cộng hai quý**.
- Tiêu đề hàng: **Cấu trúc tài liệu**, **Liên kết và điều hướng**, **Biểu mẫu HTML**; hàng tổng có header **Tổng**.
- `42` và `50` là của bài **Cấu trúc tài liệu**.
- Tổng hàng: `42 + 50 = 92`, `30 + 38 = 68`, `24 + 31 = 55`.
- Tổng Quý I: `42 + 30 + 24 = 96`.
- Tổng Quý II: `50 + 38 + 31 = 119`.
- Tổng hai quý: `92 + 68 + 55 = 215`.
- Kiểm tra chéo `96 + 119 = 215`.

### Câu 7–14: Ngữ nghĩa và responsive

- `tfoot` phù hợp cho hàng tổng, giúp code phân biệt phần kết quả tổng hợp với bản ghi học tập, đặc biệt khi sắp xếp `tbody`.
- `scope="row"` là **quan hệ ngữ nghĩa**, không bắt buộc căn trái; CSS xử lý căn.
- `<td><b>Quý II</b></td>` không đại diện header cell; nên dùng `<th scope="col">Quý II</th>`.
- Bảng bốn cột cần `colspan="4"` cho thông báo trải toàn hàng.
- Header “Năm 2026” trải hai quý dùng `colspan="2"`.
- Với `scope="colgroup"`, định nghĩa `colgroup` phù hợp cho Quý I/Quý II và bố cục các cột khác.
- `headers` dùng khi nhiều tầng/không đều và cần liên kết tường minh, thường với các ID `th` duy nhất.
- Ẩn Quý II trên mobile sẽ làm mất một chiều so sánh quan trọng. Wrapper cuộn ngang hoặc trình bày thay thế có nhãn đầy đủ hợp lý hơn.

### Câu 15–20: Sắp xếp và độ bền

- Quý II giảm dần: **Cấu trúc tài liệu (50)** → **Liên kết và điều hướng (38)** → **Biểu mẫu HTML (31)**.
- Quý II tăng dần: **Biểu mẫu HTML (31)** → **Liên kết và điều hướng (38)** → **Cấu trúc tài liệu (50)**.
- Nếu nút chỉ có chức năng nhờ JavaScript, **không để nút chết**: chỉ tạo/hiện khi script đã sẵn sàng.
- Căn phải là **trình bày CSS**, không thay `th`/`scope`.
- Tên bài học từ nguồn dữ liệu nên đi vào `textContent`, không `innerHTML`.
- Bảng cần ghi **“Dữ liệu giả định dành cho thực hành”**, không gợi đây là số liệu đo từ nền tảng thật.

### HTML tối thiểu hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Bảng lượt hoàn thành HTML</title>
  <style>
    .scroll {
      overflow-x: auto;
      max-width: 100%;
    }

    .scroll:focus-visible {
      outline: 3px solid #174ea6;
      outline-offset: 3px;
    }

    table {
      border-collapse: collapse;
      width: 100%;
      min-width: 36rem;
    }

    th,
    td {
      border: 1px solid #777;
      padding: 0.5rem;
    }

    th {
      text-align: left;
    }

    .num {
      text-align: right;
      font-variant-numeric: tabular-nums;
    }

    tfoot {
      font-weight: 700;
    }

    @media print {
      .scroll { overflow: visible; }
      table { min-width: 0; }
    }
  </style>
</head>
<body>
  <main>
    <h1>Thư viện HTML</h1>
    <section aria-labelledby="report-title">
      <h2 id="report-title">Báo cáo hai quý đầu 2026</h2>

      <p id="desc">
        Dữ liệu giả định, đơn vị: lượt hoàn thành,
        không phải số người duy nhất.
      </p>

      <p id="scroll-help">
        Nếu bảng rộng hơn màn hình, hãy cuộn ngang.
      </p>

      <div class="scroll"
           role="region"
           aria-label="Bảng lượt hoàn thành"
           aria-describedby="scroll-help"
           tabindex="0">
        <table aria-describedby="desc">
          <caption>
            Lượt hoàn thành ba bài HTML, Quý I–II 2026
          </caption>

          <thead>
            <tr>
              <th scope="col">Bài học</th>
              <th scope="col" class="num">Quý I</th>
              <th scope="col" class="num">Quý II</th>
              <th scope="col" class="num">Cộng hai quý</th>
            </tr>
          </thead>

          <tbody>
            <tr>
              <th scope="row">Cấu trúc tài liệu</th>
              <td class="num">42</td>
              <td class="num">50</td>
              <td class="num">92</td>
            </tr>
            <tr>
              <th scope="row">Liên kết và điều hướng</th>
              <td class="num">30</td>
              <td class="num">38</td>
              <td class="num">68</td>
            </tr>
            <tr>
              <th scope="row">Biểu mẫu HTML</th>
              <td class="num">24</td>
              <td class="num">31</td>
              <td class="num">55</td>
            </tr>
          </tbody>

          <tfoot>
            <tr>
              <th scope="row">Tổng</th>
              <td class="num">96</td>
              <td class="num">119</td>
              <td class="num">215</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </section>
  </main>
</body>
</html>
```

Bản HTML tối thiểu này **không có nút sắp xếp**, nhưng đáp ứng cấu trúc bảng có header rõ và đọc được khi không có JavaScript. Để triển khai nâng cao, có thể áp dụng đoạn script ở phần 35.

### Bài nâng cao: hai `tbody` có rowgroup

```html
<table>
  <caption>
    Lượt hoàn thành theo nhóm bài học
    (dữ liệu minh họa riêng)
  </caption>

  <thead>
    <tr>
      <th scope="col">Nhóm</th>
      <th scope="col">Bài học</th>
      <th scope="col">Lượt hoàn thành</th>
    </tr>
  </thead>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Nền tảng</th>
      <th scope="row">Cấu trúc tài liệu</th>
      <td>42</td>
    </tr>
    <tr>
      <th scope="row">Liên kết</th>
      <td>30</td>
    </tr>
  </tbody>

  <tbody>
    <tr>
      <th scope="rowgroup" rowspan="2">Tương tác</th>
      <th scope="row">Biểu mẫu</th>
      <td>24</td>
    </tr>
    <tr>
      <th scope="row">Validation</th>
      <td>18</td>
    </tr>
  </tbody>
</table>
```

Hai `tbody` thể hiện **hai nhóm hàng có ý nghĩa**. Nếu chỉ muốn tô màu xen kẽ, không cần tạo rowgroup như vậy.

### Kiểm tra thủ công sau khi sửa

1. Tắt JavaScript: dữ liệu, tổng, caption và tiêu đề vẫn đọc được.
2. Tắt CSS: cấu trúc bảng vẫn rõ trong DOM.
3. Zoom 200–400%, viewport hẹp: tất cả cột còn truy cập được.
4. Bấm Tab: vùng cuộn có focus nhìn thấy, các link/nút tương tác được.
5. Với script sort ở phần 35, Enter/Space thay chiều; chỉ `tbody` đổi thứ tự.
6. So các phép cộng trong đề và dưới bảng.
7. Xem Print Preview: không bị cắt cột.
8. Nếu có screen reader, thử chế độ điều hướng bảng để kiểm tra ngữ cảnh “Biểu mẫu HTML – Quý II – 31”.
9. Dùng HTML validator/a11y checker, sau đó **vẫn kiểm tra thủ công**.

</details>

## 39. Checklist trước khi xuất bản một bảng dữ liệu

- [ ] Dữ liệu thực sự có quan hệ hàng/cột, không phải một layout giả?
- [ ] `<table>` chứa đúng bảng; không lồng bảng chỉ để căn chỉnh?
- [ ] Có `<caption>` đặt tên rõ về chủ đề/phạm vi/thời kỳ?
- [ ] Caption là phần tử con đầu tiên của table?
- [ ] Đơn vị số liệu rõ, không nhầm “lượt” với “người”?
- [ ] Dữ liệu giả định được ghi rõ nếu không phải số thật?
- [ ] Hàng tiêu đề dùng `<th>`, không chỉ `<b>` trong `<td>`?
- [ ] Dữ liệu thường dùng `<td>`?
- [ ] Tiêu đề cột có `scope="col"` khi phù hợp?
- [ ] Tên bản ghi có `th scope="row"`?
- [ ] Ô góc có tên đúng, không bỏ trống vô cớ?
- [ ] `thead`, `tbody`, `tfoot` phản ánh đúng chức năng các hàng?
- [ ] Hàng tổng nằm ngoài `tbody` sẽ được sort nếu có sorting?
- [ ] Mọi hàng có số slot cột đúng khi xét `colspan`/`rowspan`?
- [ ] Không tạo ô chồng lấp hoặc header nhóm không đúng phạm vi?
- [ ] `colgroup`/`scope="colgroup"` chỉ dùng khi có nhóm cột thật?
- [ ] `scope="rowgroup"` liên hệ đúng nhóm `tbody`?
- [ ] `headers` trên bảng phức tạp trỏ tới đúng `id` của `th`?
- [ ] ID duy nhất trong document và không bị copy sai hàng?
- [ ] Đã cân nhắc chia bảng quá phức tạp thành các bảng đơn giản?
- [ ] Mỗi giá trị số có cột và hàng giải thích được?
- [ ] Tổng hàng/cột và tổng chéo đều chính xác?
- [ ] Phân biệt số 0 với dữ liệu thiếu/không áp dụng?
- [ ] Không trộn đơn vị khác nhau mà thiếu nhãn?
- [ ] Số liệu có cách định dạng nhất quán theo locale?
- [ ] Các giá trị được căn theo cách giúp so sánh, thường là phải cho số?
- [ ] Không dùng màu là phương tiện duy nhất thể hiện trạng thái?
- [ ] Tương phản chữ/nền đủ và focus nhìn thấy?
- [ ] Vùng cuộn ngang giữ mọi cột và có hướng dẫn ngắn?
- [ ] Vùng cuộn dùng bàn phím được, đặc biệt khi JS không tải?
- [ ] Không ẩn cột quan trọng bằng media query?
- [ ] Nếu dùng sticky header, đã kiểm tra che khuất và zoom?
- [ ] Print CSS không cắt cột do `overflow`/`min-width`?
- [ ] Đã thử Print Preview trên khổ giấy mục tiêu?
- [ ] Link trong header hàng có `href` thật và tên dễ hiểu?
- [ ] Nút hành động có type/name/focus và handler thật?
- [ ] Nếu sort động, nút chỉ xuất hiện khi JavaScript sẵn sàng?
- [ ] `aria-sort` đặt trên header cell đang sort, không rải khắp bảng?
- [ ] Sort dùng giá trị số thật, không so text đã định dạng?
- [ ] Sort chỉ di chuyển hàng dữ liệu, không di chuyển header/tổng?
- [ ] Sau sort, row headers vẫn đi cùng các ô số?
- [ ] Có thông báo thay đổi sort qua text/status khi cần?
- [ ] Không dùng `innerHTML` với tên bài/dữ liệu không tin cậy?
- [ ] Khi API không có dữ liệu, có thông báo rõ thay vì tạo giá trị 0 giả?
- [ ] Khi CSS/JS lỗi, bảng nền tảng vẫn có nội dung và header?
- [ ] Đã kiểm tra DOM bằng DevTools chứ không chỉ quan sát giao diện?
- [ ] Đã kiểm tra Tab, Enter, Space, zoom và kích thước màn hình hẹp?
- [ ] Đã thử bằng screen reader nếu môi trường cho phép?
- [ ] Đã chạy conformance checker hoặc a11y checker phù hợp, nhưng không phụ thuộc hoàn toàn vào tự động?
- [ ] Các đường dẫn bài học tồn tại thật trước khi công bố?

## 40. Ghi nhớ và tài liệu tham khảo

- **Bảng dữ liệu cần quan hệ header–data rõ ràng**, không chỉ đường viền và chữ đậm.
- **`<caption>` đặt tên bảng**; `<thead>`, `<tbody>`, `<tfoot>` nhóm header, dữ liệu và tổng kết.
- **`<th scope="col">` và `<th scope="row">`** giúp biểu đạt hướng của tiêu đề trong bảng thông thường.
- **`colspan`/`rowspan` thay mô hình ô**. Khi có nhóm thật, có thể dùng `scope="colgroup"`/`rowgroup"` cùng `colgroup`/`tbody` tương ứng.
- **`id` và `headers`** hữu ích khi một ô có nhiều tiêu đề không thể mô tả gọn bằng scope; bảo đảm ID đúng, duy nhất và thuộc cùng bảng.
- **Một bảng quá phức tạp có thể nên được chia nhỏ** nếu người dùng không cần so sánh tất cả nhóm cùng lúc.
- **Đơn vị và số liệu phải chính xác**. Bảng ngữ nghĩa vẫn có thể báo cáo sai nếu tổng hàng/cột không khớp hoặc nhầm 0 với dữ liệu thiếu.
- **Responsive không được đánh đổi việc mất dữ liệu**: cuộn ngang, focus bàn phím và CSS in là lựa chọn thực tế cần kiểm thử.
- **Sắp xếp là tính năng tăng cường**: dùng button thật, `aria-sort` trên header phù hợp, trạng thái thông báo, chỉ sort `tbody`.
- **HTML nền tảng phải dùng được khi JavaScript/CSS tải lỗi**: heading, caption, các hàng số liệu và link không phụ thuộc mã chạy sau.
- **Accessibility cần kiểm tra thực tế**, gồm cấu trúc DOM, trình đọc màn hình, bàn phím, zoom và bản in; không chỉ dựa vào ảnh chụp hoặc một điểm số tự động.

### Tài liệu tham khảo

- [W3C WAI – Tables Tutorial](https://www.w3.org/WAI/tutorials/tables/): quan hệ header/data, bảng một/two headers, irregular/multi-level và caption.
- [W3C WAI – Tables with One Header](https://www.w3.org/WAI/tutorials/tables/one-header/): `th` cho tiêu đề đơn.
- [W3C WAI – Tables with Two Headers](https://www.w3.org/WAI/tutorials/tables/two-headers/): `scope="row"`/`"col"`.
- [W3C WAI – Tables with Irregular Headers](https://www.w3.org/WAI/tutorials/tables/irregular/): `colgroup`/`rowgroup`, `colspan`/`rowspan`.
- [W3C WAI – Tables with Multi-Level Headers](https://www.w3.org/WAI/tutorials/tables/multi-level/): `id` và `headers`; cân nhắc chia bảng.
- [W3C WAI – Caption & Summary](https://www.w3.org/WAI/tutorials/tables/caption-summary/): tên bảng và mô tả bổ sung.
- [W3C WAI – Developer Curricula, Tables](https://www.w3.org/WAI/curricula/developer-modules/tables/): `aria-sort` và nút sắp xếp.
- [MDN – HTML table](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/table): cấu trúc bảng và ngữ nghĩa.
- [MDN – HTML th element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/th): `scope`, `headers`, span và tiêu đề.
- [MDN – HTML caption element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/caption): tên bảng.
- [MDN – HTML thead element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/thead): nhóm hàng tiêu đề.
- [MDN – HTML tbody element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/tbody): nhóm hàng dữ liệu và parser.
- [MDN – HTML tfoot element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/tfoot): nhóm hàng tổng kết.
- [MDN – HTML table accessibility](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Structuring_content/Table_accessibility): các kỹ thuật thực hành cho bảng đơn giản/phức tạp.
- [MDN – ARIA aria-sort](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-sort): trạng thái sắp xếp.
- [WHATWG HTML Living Standard – Tables](https://html.spec.whatwg.org/multipage/tables.html): mô hình bảng, cấu trúc và header association.
- [W3C WAI – WCAG 2.2 Understanding 1.3.1 Info and Relationships](https://www.w3.org/WAI/WCAG22/Understanding/info-and-relationships.html): liên hệ ngữ nghĩa và trình bày.
